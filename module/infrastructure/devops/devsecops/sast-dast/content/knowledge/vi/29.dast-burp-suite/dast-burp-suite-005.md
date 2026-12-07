# Cấu hình phiên, macro và hành trình nhiều bước khi cần

## Mục tiêu bài học

Một request được gửi thành công từ **Burp Repeater** chưa chắc sẽ tiếp tục thành công sau vài phút. Ứng dụng có thể xoay vòng session cookie, yêu cầu CSRF token mới, làm hết hạn phiên đăng nhập, hoặc chỉ chấp nhận thao tác khi người dùng đã hoàn thành một số bước trước đó. Trong những trường hợp này, gửi lặp một HTTP request **không còn phản ánh hành trình thực tế**: công cụ có thể nhận 302 về trang login, 403 do CSRF, 409 do sai trạng thái hoặc 404 do ID thử nghiệm không tồn tại. Nếu người kiểm thử không nhận ra sự khác biệt, kết quả DAST sẽ thiếu độ phủ và dễ có kết luận sai.

Bài thuộc chương **DAST với Burp Suite** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, người học phân biệt phân tích bảo mật tĩnh (SAST) với kiểm thử động (DAST), đọc và xác minh kết quả, rồi kết hợp **Semgrep, CodeQL, OWASP ZAP** với CI/CD. Trọng tâm ở đây là kỹ thuật **giữ đúng phiên (session), dùng session handling rule và macro khi cần, tái hiện một hành trình nhiều bước một cách an toàn và xác minh được kết quả**.

Bài hướng dẫn theo chức năng tài liệu Burp Suite Desktop, đặc biệt là **Settings → Sessions** (đối với các phiên bản giao diện đang sử dụng). Phải phân biệt **Burp Suite Community Edition, Professional, Burp Suite DAST**, chế độ quét **Scanner crawl-driven**, cấu hình **recorded login sequence** và **session handling macro**: chúng không phải những cơ chế có thể thay thế trực tiếp cho nhau. Tên giao diện/tính năng và quyền sử dụng cần kiểm tra ở phiên bản/edition được tổ chức cấp.

Sau bài học, bạn có thể:

- Phân biệt **authentication, session, CSRF token, authorization, object ownership và business workflow state**.
- Giải thích **cookie jar, session handling rules, macros** và hai trục **scope + actions**.
- Ghi và kiểm thử macro từ Proxy history, lấy token/parameter động từ response trước.
- Thiết lập quy tắc kiểm tra phiên còn hợp lệ, phục hồi phiên và làm mới cookie/token khi cần.
- Dựng **multi-step journey** an toàn bằng fixture tổng hợp, theo dõi biến ID và state transitions.
- Biết khi nào dùng **pre-request macro**, **post-request macro**, **recorded login sequence** hoặc test harness thay vì cố ép một macro.
- Tránh nhầm **Scanner tự quản lý session khi crawl** với những session rules áp dụng cho Repeater/Intruder.
- Xây **ma trận role/tenant/step**, kiểm tra expected–observed và bảo vệ dữ liệu nhạy cảm.
- Phát hiện **session expiry, CSRF failure, state mismatch, wrong principal, redirect và coverage gaps**; lập báo cáo trung thực trong CI/CD.

## 1. Tại sao session và hành trình nhiều bước làm DAST khó?

Nhiều công cụ DAST vận hành bằng cách gửi request, thay tham số rồi quan sát response. Điều đó phù hợp với **endpoint độc lập**, nhưng chưa đủ với luồng có nhiều điều kiện trước/sau. Ví dụ:

~~~text
GET  /login                 → lấy cookie ban đầu + login CSRF token
POST /login                 → đăng nhập bằng USER-QA
GET  /app/drafts/new        → lấy action-specific CSRF token
POST /api/v1/drafts         → tạo bản nháp thử nghiệm
GET  /app/drafts/{id}       → nhận draft ID/nonce/state
POST /api/v1/drafts/{id}/preview → xem trước kết quả
GET  /api/v1/drafts/{id}/status  → kiểm chứng state sau thao tác
~~~

Mọi endpoint/host trong bài đều là **hư cấu**, chỉ dùng trong staging hoặc lab có quyền. Không có thao tác thanh toán, gửi email thật, xóa dữ liệu hoặc thay đổi quyền sản xuất.

Khi gửi lại riêng **POST /preview** bằng Repeater, có thể gặp nhiều nguyên nhân không liên quan trực tiếp tới lỗ hổng:

| Biểu hiện | Khả năng nguyên nhân | Điều cần xác minh |
| --- | --- | --- |
| 302 tới /login | Session hết hạn | Cookie/identity hiện tại |
| 401 | Thiếu session/token hợp lệ | Login và Authorization header |
| 403 | CSRF token sai hoặc principal không có quyền | Token binding, scope, user |
| 404 | Draft ID không tồn tại hoặc không thuộc quyền | Fixture/ownership và route |
| 409 | Draft chưa ở trạng thái có thể preview | Bước trước chưa hoàn thành |
| 422 | Body thiếu required field | Request schema và business validation |
| 200 nhưng HTML login | Redirect được theo, không phải kết quả API | Final URL, Content-Type, body |

**Kết luận quan trọng:** một 403 có thể là **bảo vệ đúng** trong negative authorization test, nhưng lại là **lỗi chuẩn bị** nếu expected baseline cần thành công. Luôn đặt **expected outcome** trước khi diễn giải observed response.

~~~mermaid
flowchart TD
    A["Burp request muốn kiểm thử"] --> B{"Có session hợp lệ?"}
    B -->|Không| C["Login/restore session theo scope"]
    C --> D{"Có CSRF/nonce hợp lệ?"}
    B -->|Có| D
    D -->|Không| E["Lấy token mới từ response trước"]
    E --> F{"Business state đã đúng?"}
    D -->|Có| F
    F -->|Không| G["Seed/reset/tái hiện prerequisite steps"]
    G --> H["Gửi targeted request"]
    F -->|Có| H
    H --> I["So response + side effects với expected"]
    I --> J["Ghi evidence và cleanup"]
~~~

## 2. Sáu khái niệm cần tách biệt

| Khái niệm | Ví dụ | Chức năng | Không thay thế được |
| --- | --- | --- | --- |
| **Authentication** | Đăng nhập USER-QA | Xác định principal | Authorization của từng object |
| **Session** | Cookie SID hoặc bearer token | Duy trì trạng thái xác thực | CSRF protection và business state |
| **Session management** | Đổi cookie khi session cũ hết hạn | Giúp request mang thông tin phiên phù hợp | Khả năng truy cập trái quyền |
| **CSRF token / nonce** | Token gắn với form/action/session | Chống gửi yêu cầu không được phép, hoặc chống replay tùy thiết kế | Kiểm tra quyền truy cập object |
| **Authorization** | USER-A có quyền xem draft-A | Quyết định role, permission, tenant, object | Authentication đơn thuần |
| **Business workflow state** | draft → previewed → approved | Chỉ cho phép operation ở trạng thái hợp lệ | Cookie/token dù còn hạn |

Một **macro đăng nhập thành công** có thể khôi phục session nhưng vẫn không khiến **draft ID** trở nên hợp lệ; một **CSRF token đúng** không cấp quyền truy cập draft của người khác. Nếu tái tạo một điều kiện sai bằng cách dùng tài khoản ADMIN, bạn có thể làm mất luôn khả năng kiểm thử vấn đề của USER.

### Phân biệt token

- **Session cookie**: trình duyệt gửi theo domain/path/security attributes, thường đại diện trạng thái phiên.
- **Bearer access token**: có thể được API dùng để xác thực; thường có expiry/audience/scope.
- **CSRF token**: thường gắn với form hoặc session và có thể thay theo từng thao tác.
- **Idempotency key**: giúp ứng dụng nhận diện yêu cầu trùng đối với một số operations, **không phải** token phân quyền.
- **One-time nonce**: có thể tiêu thụ sau một lần dùng, khiến replay tự nhiên thất bại.
- **Draft/order ID**: là định danh tài nguyên, không tự là bằng chứng ownership.

Không đưa những giá trị này vào một biến duy nhất tên **token** rồi dùng thay nhau trong Burp.

## 3. Các thành phần Burp phù hợp với bài toán

| Thành phần | Vai trò | Cảnh báo khi dùng |
| --- | --- | --- |
| **Proxy / HTTP history** | Thu hành trình hợp lệ từ browser đã cấu hình proxy | Có thể chứa credentials, cookies và dữ liệu nhạy cảm |
| **Repeater** | Gửi/so sánh requests thủ công và quan sát response | Có thể dùng cookie/token cũ nếu rules không áp dụng đúng |
| **Intruder** | Thay input theo các vị trí được chọn | Cần request budget, tránh gửi nhiều thao tác có side effect |
| **Cookie jar** | Lưu cookie được quan sát và cung cấp cho session actions | Cookie có thể thuộc user khác hoặc không đúng path |
| **Session handling rules** | Điều kiện phạm vi + actions trước/sau request | Không phải mọi mode Scanner đều áp dụng rules |
| **Macros** | Chuỗi HTTP requests tái tạo login/token/state | Có thể tạo state mới/side effect khi chạy lặp |
| **Sessions tracer** | Theo dõi rules/actions đã thực thi | Có overhead; không bật thường trực |
| **Scanner (theo edition)** | Crawl/audit tự động | Authenticated crawl có cơ chế session riêng |
| **Recorded login sequence** | Ghi thao tác browser phục vụ login Scanner | Khác macro và có yêu cầu browser-powered scan |
| **Organizer/test notes** | Ghi evidence/decision thủ công nếu edition hỗ trợ | Không thay thế kiểm thử và provenance |

**Về edition:** Burp Suite Community Edition hỗ trợ các công cụ kiểm thử thủ công cơ bản nhưng **Burp Scanner tự động** là tính năng có hạn chế theo edition; Burp Suite Professional và Burp Suite DAST có chức năng scan phù hợp theo gói sản phẩm. Không hứa một thao tác Scanner hoặc automation chạy được trên mọi bản Burp.

### Hai cách điều khiển xác thực không nên nhầm

1. **Session handling rule + macro**: thường hữu ích khi thao tác bằng **Repeater, Intruder** hoặc các công cụ nhận loại rule đó. Ví dụ trước khi gửi request, lấy cookie/CSRF mới.
2. **Application login / recorded login sequence cho Scanner**: phục vụ **authenticated crawling**, quản lý login state trong quá trình Scanner khám phá và audit. Nó không đơn giản là “macro cũ nhưng đổi tên”.

Theo tài liệu **Sessions** của PortSwigger, **Scanner tự quản lý session khi crawling và crawl-driven auditing**, và trong chế độ này **không áp dụng phần lớn session handling rules**; ngoại lệ được ghi nhận cho rules chỉ chứa **Set a specific cookie or parameter value** và/hoặc **Invoke a Burp extension**. Đây là điểm cần hiểu khi một macro hoạt động trong Repeater nhưng Scanner vẫn bị logout.

Nguồn: [PortSwigger — Sessions settings](https://portswigger.net/burp/documentation/desktop/settings/sessions).

## 4. Phạm vi và an toàn phải được thiết lập trước khi ghi macro

Macro không chỉ ghi nhớ một chuỗi HTTP: **Test macro cũng gửi lại các requests**. Nếu bạn vô tình ghi một hành trình **đặt hàng, xóa tài khoản, gửi email hoặc chuyển tiền**, mỗi lần thử macro có thể phát sinh giao dịch mới.

### Hợp đồng phạm vi lab

~~~yaml
# Mô tả quy định nội bộ, KHÔNG phải file cấu hình Burp native.
test_scope:
  environment: "isolated-staging"
  allowed_host: "https://staging.example.test"
  allowed_paths:
    - "/login"
    - "/app/drafts/*"
    - "/api/v1/drafts/*"
    - "/api/v1/me"
  principals: ["user-qa-a", "user-qa-b"]
  fixture_namespace: "qa-run-042"
  active_testing: "requires-explicit-approval"
  prohibited_actions:
    - "real-payment"
    - "external-email"
    - "destructive-delete"
    - "production-account-change"
  limits:
    requests_per_second: "owner-approved-value"
    concurrency: 1
    stop_on_out_of_scope_redirect: true
    stop_on_unexpected_side_effect: true
  cleanup_owner: "staging-service-owner"
~~~

Các đường dẫn, tài khoản và giá trị đều là **tổng hợp**. Không dùng cấu hình này như Burp project file; người thực hiện phải áp dụng **suite target scope**, các giới hạn request của công cụ, network egress và chính sách hệ thống độc lập.

### Preflight an toàn

1. Xác nhận **owner/được phép kiểm thử**, host, base path, tài khoản, thời gian, loại request và thao tác bị cấm.
2. Tách **staging + synthetic fixtures** khỏi production.
3. Kiểm tra redirect, SSO/IdP, subdomain và callback URL có thể vượt scope.
4. Thiết lập giới hạn tốc độ/concurrency, stop conditions và recovery.
5. Ghi rõ các step có thể tạo record, gửi notification hoặc tiêu thụ one-time token.
6. Chọn bộ user **quyền tối thiểu** cho từng luồng và không chia sẻ session giữa roles.
7. Bảo vệ Burp project/history vì chúng có thể chứa token và dữ liệu người dùng.
8. Không làm yếu TLS, xác thực, CSRF hoặc chống bot trên hệ thống thật chỉ để scan dễ hơn.

## 5. Case study xuyên suốt: bản nháp xem trước trong staging

Ta mô hình một ứng dụng giả định có chức năng soạn bản nháp **không gửi/không thanh toán**:

~~~mermaid
flowchart LR
    A["Anonymous"] --> B["POST /login"]
    B --> C["Authenticated USER-QA"]
    C --> D["GET /app/drafts/new"]
    D --> E["POST /api/v1/drafts"]
    E --> F["Draft CREATED + draftId"]
    F --> G["GET /app/drafts/{id}"]
    G --> H["Token/nonce cho preview"]
    H --> I["POST /api/v1/drafts/{id}/preview"]
    I --> J["Draft PREVIEWED"]
    J --> K["GET /api/v1/drafts/{id}/status"]
~~~

**Giả định của lab:** mọi nội dung, user, draft ID và phản hồi đều là giả lập; **preview không gửi email, không đặt hàng, không thay quyền và không sinh giao dịch thật**. Khi áp dụng cho service thực, phải xác minh implementation và được owner đồng ý trước khi tự động lặp workflow.

### Ma trận đầu vào

| Bước | Request | Điều kiện trước | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| 1 | GET /login | Anonymous | Trang/form có login CSRF token |
| 2 | POST /login | Form token + test credentials | Cookie SID cho USER-QA |
| 3 | GET /api/v1/me | Session hợp lệ | 200 + identity USER-QA |
| 4 | GET /app/drafts/new | USER-QA | Form/action token mới |
| 5 | POST /api/v1/drafts | Session + token + body hợp lệ | 201, trả draftId |
| 6 | GET /app/drafts/{id} | draftId thuộc USER-QA | 200, trả preview nonce/token |
| 7 | POST /api/v1/drafts/{id}/preview | Trạng thái CREATED và nonce hợp lệ | 200, trạng thái PREVIEWED |
| 8 | GET /api/v1/drafts/{id}/status | Đúng owner | 200, trạng thái PREVIEWED |

### Vì sao không cứ ghi cả 8 bước thành một macro và lặp vô hạn?

- Bước **POST /login** có thể tạo session mới, vô hiệu session cũ.
- Bước **POST /drafts** tạo record mỗi lần; test sẽ sinh rác và tăng tải.
- Nonce preview có thể **chỉ dùng một lần**.
- Draft ID có thể thay theo mỗi run.
- Nếu luồng thất bại, tự động lặp không phân biệt nguyên nhân sẽ che lỗi.
- Nếu session action áp trên URL quá rộng, macro có thể **gọi lồng macro** hoặc dùng nhầm dữ liệu của user khác.

Khi thiết kế, hãy tách **“duy trì phiên”**, **“lấy token”** và **“tái tạo business state”** thành các trách nhiệm riêng; dùng macro chỉ cho những đoạn cần thiết và an toàn để phát lại.

## 6. Đọc một chuỗi HTTP và xác định thứ gì phải đổi theo từng lần

Các ví dụ sau là **bản tin HTTP minh họa đã thay thế toàn bộ secrets**, không phải lưu lượng thật. Những trường trong dấu ngoặc nhọn là placeholder của **test harness**, không phải tính năng nội suy tự động của Burp.

### 6.1. Nhận form đăng nhập

~~~http
GET /login HTTP/1.1
Host: staging.example.test
Accept: text/html
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: pre_sid=<REDACTED_PRE_SESSION>; Secure; HttpOnly; SameSite=Lax

<form action="/login" method="post">
  <input name="username">
  <input name="password" type="password">
  <input name="csrf" value="QA_LOGIN_TOKEN_SAMPLE">
</form>
~~~

**QA_LOGIN_TOKEN_SAMPLE** là giá trị *giả* để nhìn cấu trúc; trong phiên thật, token thường thay theo session/request. Không copy một token cố định vào rule và kết luận macro tự làm mới CSRF.

### 6.2. Gửi thông tin đăng nhập fixture

~~~http
POST /login HTTP/1.1
Host: staging.example.test
Cookie: pre_sid=<REDACTED_PRE_SESSION>
Content-Type: application/x-www-form-urlencoded

username=<QA_USER>&password=<TEST_PASSWORD>&csrf=<FRESH_LOGIN_CSRF>
~~~

~~~http
HTTP/1.1 302 Found
Location: /app
Set-Cookie: sid=<REDACTED_AUTH_SESSION>; Secure; HttpOnly; SameSite=Lax
~~~

Một response 302 **chưa đủ chứng minh login thành công**: 302 về trang báo lỗi hoặc sang IdP có thể không dẫn đến phiên hợp lệ. Sau login, gửi một request đọc chỉ định danh như **GET /api/v1/me** và kiểm tra **principal USER-QA**.

### 6.3. Lấy token hành động

~~~http
GET /app/drafts/new HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED_AUTH_SESSION>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<form id="draft-form" action="/api/v1/drafts" method="post">
  <input type="hidden" name="csrf" value="QA_DRAFT_CSRF_SAMPLE">
</form>
~~~

### 6.4. Gửi request tạo bản nháp test

~~~http
POST /api/v1/drafts HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED_AUTH_SESSION>
Content-Type: application/x-www-form-urlencoded

title=QA-DRAFT-ONLY&csrf=<FRESH_DRAFT_CSRF>
~~~

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/drafts/draft-qa-0042

{"id":"draft-qa-0042","owner":"user-qa-a","state":"CREATED"}
~~~

Tại đây có **hai giá trị mới**: ID của draft trong response body/Location và session cookie có thể vẫn giữ nguyên hoặc tiếp tục xoay. Nếu macro chỉ tái dùng **draft-qa-0042** bất kể run, lần sau có thể nhận 404/409 hoặc — nguy hiểm hơn — sửa một fixture không thuộc run hiện tại.

### 6.5. Gửi preview theo state

~~~http
POST /api/v1/drafts/draft-qa-0042/preview HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED_AUTH_SESSION>
X-CSRF-Token: <FRESH_PREVIEW_NONCE>
Content-Type: application/json

{"format":"html"}
~~~

Response thành công **chỉ có ý nghĩa** khi draft đúng owner, trạng thái trước là CREATED, nonce hợp lệ và không tạo side effect ngoài policy.

### Lập bảng biến động

| Giá trị | Lấy từ đâu? | Được phép reuse? | Kiểm tra |
| --- | --- | --- | --- |
| **sid** | Set-Cookie khi login/refresh | Cho tới khi hết hạn/rotate | Cookie scope + principal |
| **login CSRF** | HTML form/endpoint login | Theo lifecycle mà app định nghĩa | Tương ứng pre-session/form |
| **draft CSRF** | GET form new draft | Có thể chỉ dùng một lần | Đúng action/session |
| **draftId** | POST tạo draft / seed fixture | Theo tuổi thọ record | Owner, tenant, state |
| **preview nonce** | Trang/endpoint draft detail | Thường có thể ngắn hạn/one-time | Gắn đúng draft/operation |
| **test password** | CI secret manager/vault lab | Không đưa vào macro export/report | Test identity only |

## 7. Cookie jar: đồng bộ cookie, không đồng bộ quyền

Theo PortSwigger, Burp có **session handling cookie jar** dùng chung trong nhiều công cụ. Cookie có thể được cập nhật từ **Proxy** và những nguồn đã được chọn như Repeater, Intruder hoặc các tools khác. Cookie jar tuân thủ **domain và path scope**, nhưng không có nghĩa nó tự biết **đây là USER-A hay USER-B**, cũng không tự quản lý mọi bearer token, header CSRF hoặc object ID. Nguồn: [Sessions settings](https://portswigger.net/burp/documentation/desktop/settings/sessions).

### Khi cookie jar có ích

Giả sử:

1. Browser login bằng USER-QA, nhận **Set-Cookie: sid=...**.
2. Burp Proxy quan sát response, lưu cookie vào jar nếu cấu hình phù hợp.
3. Repeater gửi request cùng site và session handling rule thêm cookie từ jar.
4. Backend thấy session mới thay vì cookie hết hạn trong request mẫu.

Điều này chỉ giải quyết **cookie freshness**. Các giá trị khác — CSRF token, anti-replay nonce, draft ID và authorization — cần xử lý riêng.

### Rủi ro dùng chung jar

~~~text
Session A: USER-A → sid=AAAA (tenant-A)
Session B: USER-B → sid=BBBB (tenant-B)

Rule "add all cookies from jar" + chạy hai roles đồng thời
  → request USER-A có thể mang sid của USER-B
  → kết luận kiểm thử quyền sai
~~~

Để kiểm tra BOLA/IDOR hay vertical privilege escalation, nên **cô lập dự án/session/cookie context cho từng principal**, tránh bật một rule dùng chung cho mọi host và mọi user. Khi role thay đổi, phải xác minh identity thực **trên server**, không chỉ nhìn Cookie header.

### Những kiểm tra kỹ thuật cần nhớ

- Cookie **HttpOnly** ngăn truy cập từ JavaScript browser, **không ngăn Burp nhìn HTTP traffic** tại proxy hợp lệ.
- Cookie **Secure** yêu cầu transport phù hợp; không nên tắt HTTPS chỉ để kiểm thử.
- **SameSite** là thuộc tính cookie trình duyệt; nó **không thay kiểm tra CSRF và authorization ở server**.
- Cookie jar không tự đồng bộ tất cả token trong **localStorage**, custom headers hoặc JSON.
- Một lần login mới có thể làm cũ session của phiên khác, khiến test song song sai.

## 8. Session handling rule: phạm vi + hành động

Trong Burp Suite Desktop, vào **Settings → Sessions → Session handling rules** và chọn **Add** hoặc **Edit**. Theo tài liệu PortSwigger (cập nhật 02/12/2026), editor có hai phần chính:

- **Details:** mô tả rule và chuỗi **Rule actions**.
- **Scope:** tools, URL và **parameter** mà rule được áp dụng.

Mỗi outgoing request thuộc phạm vi sẽ kích hoạt các actions theo thứ tự cấu hình. Một action có thể kết thúc việc xử lý các actions/rules còn lại, vì vậy **thứ tự thực thi** cũng là một phần của test.

Nguồn: [Session handling rule editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules).

### Ví dụ rule chỉ dùng với Repeater ở staging

~~~yaml
# PSEUDOCODE TRÌNH BÀY THIẾT KẾ; không phải export/native Burp settings.
session_rule:
  name: "QA Repeater: keep USER-A authenticated"
  scope:
    tools: ["Repeater"]
    urls:
      host: "staging.example.test"
      path_prefix: "/api/v1/drafts/"
    parameters: "only when relevant"
  actions:
    - "Add scoped cookies from cookie jar"
    - "Check whether session is valid using read-only identity request"
    - "If invalid, use approved login macro and update scoped cookies"
  failure_policy:
    - "Do not issue target request if identity remains wrong"
    - "Report INCOMPLETE_AUTH"
~~~

Nội dung trên là **sơ đồ tư duy**, Burp không tự đọc schema YAML này. Khi cấu hình thực tế dùng GUI và phải test request/response cụ thể.

### Các actions có thể dùng

| Action trong rule | Chức năng | Cạm bẫy |
| --- | --- | --- |
| **Add cookies from cookie jar** | Thêm/sửa cookies phù hợp | Dùng nhầm session của principal khác |
| **Set a specific cookie or parameter** | Đặt giá trị có phạm vi | Hard-code token sẽ hết hạn |
| **Check whether current session is valid** | Kiểm chứng state và quyết định phục hồi | Chọn indicator sai tạo giả login thành công |
| **Prompt for in-browser session recovery** | Yêu cầu người test đăng nhập lại bằng browser | Không phù hợp job CI hoàn toàn tự động |
| **Run a macro** | Gửi chuỗi request prerequisite | Có thể gây side effect/loop |
| **Run a post-request macro** | Chạy bước tiếp theo sau targeted request | Có thể thay response mà tool nhận |
| **Invoke a Burp extension** | Dùng extension có handler đã đăng ký | Cần review quyền và mã extension |
| **Set a specific header value** | Làm mới header được chỉ định | Có nguy cơ lộ bearer token |
| **Replace matching part of the request** | Thay chuỗi/regex trong request | Có thể thay cả chỗ không mong muốn |

**Không bật “All URLs”** chỉ vì muốn tiết kiệm cấu hình. Scope rộng có thể khiến Burp gửi cookie/Authorization header đến bên ngoài phạm vi hoặc làm hỏng test authentication/CSRF mà người kiểm thử đang cố quan sát.

## 9. Cách xác định Scope đúng khi có nhiều công cụ

Burp session rules hỗ trợ lọc theo **Tool scope, URL scope, Parameter scope**. Một cấu hình cẩn thận:

1. **Tool:** chỉ Repeater để thử thủ công trước, sau mới cân nhắc Intruder theo quyền.
2. **URL:** host và các paths staging được phê duyệt.
3. **Parameter:** chỉ những requests mang trường **csrf** hoặc **nonce** cần cập nhật.
4. **Action:** chọn macro riêng cho mục tiêu; đừng dùng một macro login cho mọi host.
5. **Tần suất:** kiểm tra session theo mức hợp lý, không login lại mỗi request nếu không cần.
6. **Thứ tự:** cookie trước, kiểm tra session, làm mới token, sau đó targeted request.
7. **Kiểm tra lại:** dùng **Sessions tracer** và đối chiếu HTTP History/Repeater.

### Một rule có thể phá bài test bảo mật

Ví dụ đang kiểm thử **session fixation** hoặc behavior khi cookie sai mà session rule tự động **thay mọi Cookie header bằng giá trị hợp lệ**, thì input cố ý gửi để kiểm thử bị sửa mất. Với Intruder, PortSwigger có ghi ngoại lệ khi công cụ chủ động fuzz một tham số/cookie bị session action ảnh hưởng: action có thể không được áp lên request đó để tránh can thiệp. Vì vậy **phải xác minh request cuối đã thực sự được gửi**, đừng dựa vào giả định rằng rule luôn thay hoặc luôn giữ nguyên field.

Khi cần kiểm tra **unauthenticated/invalid-session behavior**, hãy dùng **request/session/tool scope riêng không tự refresh**. Một luồng test “không cookie” mà Burp tự chèn cookie hợp lệ sẽ cho kết quả vô nghĩa.

## 10. Tạo macro từ Proxy history

**Macro** là một chuỗi **một hoặc nhiều HTTP requests** được Burp lưu để tái phát khi cần. Macro có thể:

- Kiểm tra session còn hợp lệ bằng một trang read-only.
- Đăng nhập lại để nhận session mới.
- Lấy CSRF token mới từ một form.
- Tái tạo prerequisites của một hành trình nhiều bước.
- Tiếp tục các bước **sau targeted request** nếu dùng post-request macro.

Theo tài liệu PortSwigger, từ **Settings → Sessions → Macros → Add**, Burp mở Macro Recorder; chọn requests từ **Proxy history**, sắp xếp và chỉnh từng macro item. Nếu ghi request mới bằng Burp browser trong lúc Proxy intercept bật, recorder có thể không nhận được traffic; cần tắt intercept trong recorder trước khi ghi. Nguồn: [Macro editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/macros).

### Ghi một macro login an toàn

1. Tạo **USER-A test** chỉ có quyền tối thiểu ở staging.
2. Tắt/bỏ active session rules có thể làm thay đổi quá trình ghi; giữ scope chặt.
3. Mở Burp browser qua Proxy và **xóa dữ liệu phiên cũ phù hợp** trước khi ghi.
4. Gửi **GET /login**, quan sát cookie ban đầu và form token.
5. Gửi **POST /login** với credentials thử nghiệm và CSRF mới.
6. Gửi **GET /api/v1/me** để xác minh đúng USER-A.
7. Trong **Macros → Add**, chọn đúng các requests đã ghi từ history; sắp theo thứ tự.
8. Xem từng macro item: cookies, parameters, token dependencies và body.
9. Bảo đảm không chứa logout, delete, payment hoặc request ngoài scope.
10. Chạy **Test macro** và kiểm tra cả identity, cookie mới và không có unexpected side effects.

**Không đưa mật khẩu thật vào macro/project file**. Trong lab có thể dùng tài khoản test bị giới hạn, token có thời hạn và secret storage phù hợp. Nếu quy trình cần credentials, phải có chính sách quản lý, lưu trữ và xuất Burp project không lộ dữ liệu.

## 11. Configure Macro Item: lấy parameter động thay vì dùng số cứng

Macro có thể chứa **preset parameter values** hoặc **derive from prior response**. Với CSRF token nằm trong HTML form, Burp có thể suy quan hệ giữa **parameter name** và **form action/URL**. Trường hợp token nằm ở JavaScript/JSON hoặc cấu trúc phức tạp, có thể cần **Custom parameter locations in response** và quy tắc extraction phù hợp.

### Token gắn với form

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<form action="/api/v1/drafts" method="post">
  <input type="hidden" name="csrf" value="FRESH_QA_CSRF_0042">
</form>
~~~

Macro gửi:

~~~http
POST /api/v1/drafts HTTP/1.1
Host: staging.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: sid=<REDACTED>

title=QA-DRAFT&csrf=<VALUE_DERIVED_FROM_PREVIOUS_RESPONSE>
~~~

Vùng **<VALUE_DERIVED_FROM_PREVIOUS_RESPONSE>** chỉ là placeholder trình bày; **Burp không tự hiểu cú pháp dấu ngoặc góc**. Người học phải cấu hình **Configure item → Parameter handling → Derive from prior response**, rồi dùng **Test macro** để xác nhận request cuối có token mới thực.

### Khi parser không tìm được token

- HTML form action URL có thể không khớp request URL do base path khác.
- Token nằm ở JSON response/JavaScript không thuộc form hoặc link thông thường.
- Frontend lấy token qua fetch/XHR rồi lưu trong DOM/localStorage.
- Một token chỉ hợp lệ đối với **một user/session/action**.
- URL encoding làm token trông khác, ví dụ dấu + hoặc % trong giá trị.

Burp hỗ trợ **Custom parameter locations** để chỉ chính xác nguồn token trong response và tên parameter ở request sau. Không được đặt một regex quá rộng dễ lấy nhầm dữ liệu hoặc đọc token từ response thuộc **USER-B** rồi gắn vào request USER-A.

### Sai lầm: dùng regex để “đoán” token

Nếu token thực phải lấy từ response, **không tạo chuỗi ngẫu nhiên rồi coi là CSRF token hợp lệ**; backend có thể ràng buộc nó với session, action và thời gian. Dùng cơ chế extraction đáng tin hoặc một test harness biết cách gọi endpoint cấp token hợp lệ.

## 12. Test macro: quan sát từng request, từng response, từng giá trị

PortSwigger cung cấp **Test macro** trong Macro Editor để chạy chuỗi requests và xem:

- HTTP requests/responses đã được gửi.
- Cookie nhận được trong từng bước.
- Những parameters Burp cố lấy từ response trước.

Một lần **macro chạy mà không hiện lỗi UI** chưa phải là bằng chứng đủ; cần assertion:

| Bước | Điều cần kiểm tra | Ví dụ dấu hiệu sai |
| --- | --- | --- |
| GET /login | 200 + HTML form đúng | 200 trang error/maintenance |
| POST /login | 302/200 theo contract + Set-Cookie | 302 về login-error |
| GET /api/v1/me | JSON principal = USER-A | 200 HTML login; principal = USER-B |
| GET /app/drafts/new | Form CSRF mới | Token rỗng hoặc lấy từ cache stale |
| POST /drafts (nếu test riêng) | 201 + draftId mới, record thuộc USER-A | 409/401 hoặc tạo nhiều draft không dọn |

### Test hai lần liên tiếp

Một phương pháp mạnh:

1. Chạy macro lần 1, ghi **tình trạng session/token** ở mức metadata đã redact.
2. Chạy lại sau khi một token đã bị tiêu thụ hoặc session được reset trong lab.
3. Xác minh Burp không tái dùng token cũ.
4. Xác nhận side effect vẫn trong ngân sách được duyệt.
5. Nếu macro bị lỗi do one-time nonce, quyết định **đổi quy trình tạo fixture** thay vì bypass anti-replay.

**Test macro là request thực**, không phải lint tĩnh. Không thử macro có destructive steps trên production để kiểm tra “cho chắc”.

## 13. Kiểm tra session validity trước khi tự login lại

Một rule kiểu **Check whether current session is valid** có thể yêu cầu Burp:

1. Gửi **request hiện tại** hoặc **một macro read-only** để kiểm tra.
2. Đọc **response headers, body hoặc redirect URL**.
3. So một **literal/regex** để quyết định session hợp lệ.
4. Nếu không hợp lệ, thực hiện bước **run a macro** hoặc **prompt for in-browser session recovery**.
5. Nếu macro tạo cookie mới, cập nhật **request đang chờ** từ cookie jar hoặc lấy parameters tương ứng.

Tài liệu PortSwigger lưu ý: nếu rule dùng chính **current request** để kiểm tra và nó đã được gửi, thì khi session hợp lệ, Burp **không thể tiếp tục thực hiện các actions bổ sung trên cùng request**. Vì vậy, với **POST có side effect**, thường an toàn hơn khi chọn **một verification request đọc, idempotent và không thay đổi state** thay vì gửi POST chỉ để kiểm tra session.

Nguồn: [Session handling rule editor — Check session is valid](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules).

### Thiết kế validity probe

~~~http
GET /api/v1/me HTTP/1.1
Host: staging.example.test
Cookie: sid=<REDACTED>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"principal":"user-qa-a","tenant":"tenant-qa-a","authenticated":true}
~~~

**/api/v1/me là endpoint giả định**. Nếu ứng dụng không có endpoint này, chọn một request read-only phù hợp hoặc bổ sung fixture/test endpoint trong lab có sự đồng ý của owner; không giả định mọi ứng dụng phải có nó.

Một regex tìm duy nhất chữ **Welcome** là quá rộng nếu trang login cũng hiển thị Welcome. Tốt hơn là kiểm tra dấu hiệu chỉ xuất hiện **sau login và thuộc đúng principal**, ví dụ cấu trúc identity/specific header do ứng dụng tạo trong môi trường test.

### Kiểm tra đúng principal

~~~text
Validation expected: principal == "user-qa-a"
Observed response : principal == "user-qa-b"
Naive verdict     : HTTP 200 → valid
Correct verdict   : WRONG_PRINCIPAL, stop request
~~~

Burp validity rules cơ bản có thể kiểm tra mẫu response; để xác minh **identity cụ thể và policy nhiều trường**, có thể cần assertion/test harness hoặc extension đã được review. Không khẳng định một regex đơn lẻ bảo đảm toàn bộ authorization correctness.

## 14. Chọn cách phục hồi session: macro hay in-browser recovery?

| Tình huống | Cơ chế phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Session cookie chỉ cần cập nhật từ traffic browser | Cookie jar + scoped rule | Đúng user, domain/path và expiry |
| Login form đơn giản, có thể phát lại an toàn | Login macro khi tool/mode hỗ trợ | CSRF login, cookie rotation, identity |
| SSO với browser redirects/WebAuthn/TOTP | **Recorded login** cho Scanner hoặc in-browser recovery | Version, browser support, người dùng, MFA policy |
| CSRF token đổi theo từng form | Token-fetch macro + parameter derivation | Đúng form/action/session |
| CSRF token chỉ hiện trong XHR/JS | Custom extraction hoặc script/test harness phù hợp | Không lấy nhầm token |
| API token được CI cấp theo OAuth2 flow | Credential bootstrap/test harness theo quyền | Issuer/audience/scopes/expiry |
| Phiên có CAPTCHA | Không tự bypass cơ chế trên hệ thống thật | Mock/test flow được phê duyệt hoặc manual testing |

**Không xây một macro gửi lại password liên tục** nếu identity service có rate limit, lockout hoặc chống bot. Dùng tài khoản staging, ngân sách login thấp và cơ chế phục hồi được chủ hệ thống đồng ý.

### Quy tắc phục hồi cần điều kiện dừng

Nếu login macro thất bại:

~~~text
Session invalid → login macro attempt 1 → identity still invalid
     ↓
Stop / needs-information

KHÔNG:
  loop login macro mãi
  dùng ADMIN credential để vượt kiểm tra
  tắt CSRF/MFA/TLS trên production
~~~

Một lần không login được **không phải** bằng chứng endpoint private an toàn. Hãy ghi **INCOMPLETE_AUTHENTICATION** và phần scope chưa kiểm thử.

## 15. Rule lấy CSRF token: giới hạn đúng URL và đúng thao tác

Giả sử một ứng dụng phát **csrf** trong GET /app/drafts/new rồi yêu cầu field đó ở **POST /api/v1/drafts**. Hành trình an toàn:

~~~mermaid
sequenceDiagram
    participant R as Burp Repeater
    participant SH as Session handling rule
    participant M as Token-fetch macro
    participant A as Authorized staging API
    R->>SH: POST /api/v1/drafts (request đang chờ)
    SH->>M: Run macro (đúng scope)
    M->>A: GET /app/drafts/new
    A-->>M: HTML + csrf mới
    M-->>SH: Trích xuất csrf
    SH->>A: POST /api/v1/drafts + csrf mới
    A-->>R: Response theo business contract
~~~

**Trình tự này chỉ là sơ đồ mục tiêu**. Cần cấu hình macro extraction, session rule và cookie jar cụ thể để Burp thực hiện được; không mặc nhiên nó sẽ hiểu biến trong JSON/JS hoặc tự áp mọi flow.

### Cấu hình khái niệm

1. **Macro M-TOKEN:** một request **GET /app/drafts/new** và extraction giá trị **csrf** từ form.
2. **Rule R-TOKEN:** chỉ áp dụng với **Repeater** và **POST /api/v1/drafts** có parameter csrf; action **Run a macro**, cập nhật parameter từ macro response.
3. **Rule R-SESSION:** thêm cookie đúng role và kiểm tra identity bằng GET /api/v1/me.
4. Đảm bảo **R-TOKEN không áp lại lên request GET của chính M-TOKEN**, tránh recursion.
5. Kiểm tra request cuối của Repeater chứa **csrf của phiên hiện tại**, không phải token từ phiên ghi macro ban đầu.
6. Chạy test khi token cũ hết hạn/đã tiêu thụ để xác minh behavior.

### Về URL mismatch

Burp có tùy chọn **Tolerate URL mismatch when matching parameters** trong session rule, hữu ích khi token **không phụ thuộc URL** và một nơi phát token có thể dùng cho nhiều endpoints. Nhưng chỉ bật khi có bằng chứng **token thực sự URL-agnostic**. Nếu CSRF token gắn với action, dùng tùy chọn này sai có thể khiến scanner luôn gửi token không hợp lệ.

### Khi token nằm trong JSON

~~~json
{
  "action": "preview",
  "csrfToken": "QA-PREVIEW-NONCE-EXAMPLE",
  "expiresInSeconds": 60
}
~~~

Nếu token là trường JSON được trả bởi API, Burp **không nhất thiết tự suy** nó giống hidden form field. Có thể cần **custom parameter location**, extension hoặc harness để lấy trường chính xác, encode đúng và đặt vào **X-CSRF-Token** header. Đừng viết regex match một dãy ký tự ngẫu nhiên trong toàn response rồi tự nhận đã lấy đúng token.

## 16. Macro tiền xử lý: đưa tài nguyên về trạng thái hợp lệ

Khi muốn kiểm thử **POST /api/v1/drafts/{id}/preview**, prerequisite có thể là **tạo draft**. Nếu chỉ gửi lại preview với ID từ hôm trước, nhận 404/409. Có thể tạo một chuỗi:

~~~text
PREREQUISITE MACRO
  A. Verify USER-A session
  B. GET create form → draft CSRF
  C. POST create synthetic draft → draft ID
  D. GET draft detail → preview nonce

TARGETED REQUEST
  E. POST /api/v1/drafts/{id}/preview
     ID và nonce lấy từ A-D

ASSERTIONS
  F. Response correct principal/state
  G. No unexpected side effects
~~~

### Điều kiện để một macro prereq phù hợp

- Tất cả requests đã được chủ ứng dụng **duyệt để lặp lại**.
- Mỗi run có **namespace và cleanup** cho records riêng.
- Có giới hạn số draft tạo, rate, concurrency và stop conditions.
- Trích xuất **ID, nonce, cookies** từ responses đúng, không hard-code values của run trước.
- Đảm bảo **USER-A vẫn là USER-A** sau login/refresh.
- Ghi rõ targeted request nào phải chạy **sau** macro.
- Không cho macro tạo state mới khi đang kiểm thử hành vi **state tampering** của endpoint khác.

Nếu mỗi lần preview đều tạo một draft mới, macro có thể phù hợp **với quy mô nhỏ và dọn rác**, nhưng không thích hợp cho một Intruder job hàng nghìn requests. Khi complexity cao, dùng **API integration test harness** để seed state và Burp để quan sát/kiểm tra đoạn targeted là lựa chọn dễ kiểm soát hơn.

## 17. Post-request macro: kiểm tra tác động ở bước sau

Một số hệ thống không hiển thị outcome ở response ngay sau action, mà ở trang/trạng thái tiếp theo. PortSwigger hỗ trợ **Run a post-request macro**: Burp gửi **targeted request trước**, sau đó thực hiện macro tiếp theo. Cơ chế có thể chuyển dữ liệu từ response của targeted request sang request đầu của macro và lựa chọn response nào trả về cho tool.

Nguồn: [Session handling rule editor — Run a post-request macro](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules).

### Ví dụ

~~~text
TARGET:
  POST /api/v1/drafts/{id}/preview
  → 202 Accepted, asynchronous preview job ID

POST-REQUEST MACRO:
  GET /api/v1/preview-jobs/{jobId}
  → 200 {"status":"COMPLETED","draftId":"..."}

PURPOSE:
  Xác minh outcome thật sau khi targeted request được chấp nhận
~~~

**Đây là API giả định bổ sung**, không thuộc lab spec bắt buộc. Để dùng thực tế cần model đúng jobId và giới hạn polling. Một response **202** chỉ nói request đã được nhận, không đảm bảo job hoàn tất.

### Hai cách trả response

Khi cấu hình post-request macro, có thể chọn để công cụ gọi nhận:

- Response của **targeted request**.
- Response **cuối cùng của post-request macro**.

Điều này quan trọng khi phân tích alerts: nếu Repeater/Intruder hiển thị response ở bước cuối, bạn có thể nhầm **response của job status** thành response trực tiếp của endpoint bị thử. Ghi rõ bạn đang so **điểm quan sát nào** và giữ cả chuỗi raw traffic để điều tra.

### Không biến post-request macro thành thao tác không kiểm soát

Không tự động dùng nó để bấm **confirm, submit, transfer hoặc delete** trên môi trường thật. Nếu test business flow cần đi tiếp để quan sát tác động, **mock downstream** và dùng dataset/reset phù hợp. Post-request macro có thể gửi nhiều requests **ngoài số request mà người mới chỉ thấy trong Repeater**.

## 18. Khi không nên dùng macro mà nên dùng test harness

Macro rất hữu ích cho **chuỗi requests ổn định**. Nhưng một số workflow cần điều khiển phức tạp hơn:

| Điều kiện | Macro có thể đủ? | Lựa chọn hợp lý |
| --- | --- | --- |
| Đọc một form để lấy CSRF | Thường có | Macro + parameter derivation |
| Login cookie đơn giản | Có thể | Macro hoặc recorded login cho Scanner |
| Tạo record test với ID động đơn giản | Có thể nếu dependency hỗ trợ | Macro + fixture cleanup |
| Nhiều bước phụ thuộc JSON array/complex branching | Có giới hạn | API test harness/script có review |
| Chờ async job hoàn tất với backoff và timeout | Hạn chế | Test harness có bounded polling |
| MFA/SSO browser flows | Không nên ép HTTP macro nếu không phù hợp | Recorded login/browser auth |
| Workflow có giao dịch tài chính thật | Không | Lab/mocks/manual authorization |
| Nhiều principals và tenants cùng lúc | Dễ nhầm session/ID | Session isolation + assertion harness |

**Không sử dụng “một extension không rõ nguồn” chỉ để vượt giới hạn macro**. Extensions chạy trong môi trường công cụ có thể thấy request/response, cookies và credentials; phải review nguồn mã, phiên bản, quyền và kênh xuất dữ liệu trước khi cài.

## 19. Recorded login sequence khác session macro ở đâu?

Với **authenticated scanning**, Burp Scanner có cơ chế **application logins**. Theo tài liệu PortSwigger cập nhật 02/12/2026:

- **Login credentials:** username/password cho login form đơn giản, một bước.
- **Recorded login sequence:** chuỗi chỉ dẫn để Scanner dùng browser đăng nhập qua **SSO, nhiều màn hình, các bước bổ sung, TOTP/WebAuthn** trong phạm vi hỗ trợ.
- Khi cấu hình cả hai cho cùng một scan, **recorded login được ưu tiên**, simple credentials bị bỏ qua.
- **Recorded login** hỗ trợ **status check** để giúp kiểm tra vẫn còn đăng nhập; trên Burp Suite DAST còn có **pre-scan authentication check**.
- Các recorded login chỉ tương thích với **browser-powered scans**; các cơ chế như CAPTCHA vẫn có giới hạn. Nếu browser/sequence không chạy, scan có thể tiếp tục nhưng **authenticated coverage không đạt**.

Nguồn: [Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences) và [Best practice for recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice).

### Bảng so sánh

| Tiêu chí | Session macro | Recorded login sequence |
| --- | --- | --- |
| Mục đích | Gửi chuỗi HTTP khi session rule gọi | Dạy **Burp Scanner** đăng nhập vào web app |
| Nguồn ghi | Proxy history / Macro Editor | Login Recorder và các chức năng được edition hỗ trợ |
| Điều kiện | Có các HTTP requests/parameters phù hợp | Browser-powered login flow |
| Dùng để lấy CSRF của một request | Rất phù hợp khi response extraction được hỗ trợ | Không phải mục tiêu chính |
| Dùng cho SSO nhiều trang | Có thể khó/không phù hợp | Thiết kế cho complex login flows |
| Scanner crawling mặc định dùng rules macro? | **Không**, xem ngoại lệ ở mục 20 | Scanner dùng cấu hình application login |
| Khi test Repeater/Intruder | Có thể áp session handling rules đúng scope | Không mặc nhiên áp dụng recorded login |

### Thực hành recorded login đúng cách

1. Tạo test account hợp lệ, quyền tối thiểu, không dùng production credentials.
2. Ghi login từ trang đầu tiên tới **trang xác nhận logged-in đúng scope**.
3. Tránh ghi logout hoặc điều hướng không liên quan sau login.
4. Chọn **status-check indicator chỉ xuất hiện khi đã login**; kiểm tra principal.
5. Nếu dùng TOTP/WebAuthn, kiểm tra edition/version và cách thiết lập hợp lệ; không bypass MFA.
6. Chạy **preflight/scan authentication test** trước khi coi private surface đã được quét.
7. Xem event logs nếu login thất bại; scan có thể vẫn chạy phần anonymous.

**Không gọi một scan anonymous là authenticated scan chỉ vì đã tải lên recorded login script.** Phải chứng minh Scanner đã đăng nhập thành công và kiểm tra đúng private routes.

## 20. Cạm bẫy quan trọng: Scanner không áp mọi session rules khi crawl

Đây là điểm thường gây hiểu lầm trong DAST với Burp:

> **Session handling rules** hữu ích với các công cụ thực hiện requests theo scope được cấu hình, nhưng **Burp Scanner tự xử lý phiên trong crawling/crawl-driven auditing**. Phần lớn session handling rules **không được áp dụng trong chế độ này**; chỉ một số loại action đặc thù được tài liệu nêu là ngoại lệ.

Ví dụ:

~~~text
Repeater:
  R-SESSION rule → login macro → cookie mới → 200 OK
  => Hoạt động đúng trong Repeater.

Scanner crawl-driven:
  App login chưa được cấu hình hoặc recorded login thất bại.
  Requests private → 302 login / 401.
  => Không thể suy "macro Repeater đã giúp Scanner đăng nhập".
~~~

### Cách xử lý

- Nếu mục tiêu là **Repeater/Intruder**, kiểm tra session rule tool scope và tracer.
- Nếu mục tiêu là **Scanner authenticated crawl**, cấu hình **application login/recorded login**, verify status check và event logs.
- Với những thao tác **audit selected items** không crawl, tài liệu Burp cũng phân biệt rằng không cấu hình application logins như crawl scan. Đừng tự giả định một recorded login sẽ làm mới session ở mọi mode.
- Nếu cần test quyền USER-A/USER-B, chạy **mỗi principal trong trạng thái riêng** và đối chiếu identity.
- Báo riêng **mode/edition/tool** trong test evidence, không chỉ “Burp Suite scan”.

Nguồn: [Sessions settings — session rules in Burp's tools](https://portswigger.net/burp/documentation/desktop/settings/sessions) và [Configuring application logins](https://portswigger.net/burp/documentation/desktop/running-scans/configuring-app-logins).

## 21. Cô lập session theo user/role/tenant khi kiểm thử authorization

Nếu mục tiêu là xác minh **USER-A không truy cập được draft của USER-B**, việc macro luôn refresh session cho **USER-A** sẽ phá bài test nếu request đang định gửi dưới **USER-B**. Một cấu hình session helper “quá thông minh” có thể làm test negative không còn thực sự test negative.

### Ma trận fixture

~~~yaml
# Nội bộ minh họa, không phải định dạng cấu hình Burp.
fixtures:
  environment: "isolated-staging"
  dataset: "qa-run-042"
  user_a:
    principal: "user-qa-a"
    tenant: "tenant-qa-a"
    draft: "draft-a-0042"
  user_b:
    principal: "user-qa-b"
    tenant: "tenant-qa-b"
    draft: "draft-b-0042"
  admin:
    principal: "admin-qa"
    scope: "review-only"
  cleanup: "reset all synthetic drafts after run"
  credentials: "secret-store-only"
~~~

### Ma trận expected

| Principal đang authenticated | Object đích | Kỳ vọng | Kiểm tra thêm |
| --- | --- | --- | --- |
| USER-A | draft-A | Được phép xem/preview nếu state hợp lệ | Đúng owner/tenant và không side effect bất ngờ |
| USER-A | draft-B | Từ chối theo policy | Không lộ nội dung B ở body, header hoặc metadata |
| USER-B | draft-B | Được phép | Response thực là dữ liệu của B |
| USER-B | draft-A | Từ chối | Không có thao tác ngoài quyền |
| Anonymous | draft-A | Từ chối | Không nhận dữ liệu A dù redirect |
| ADMIN-QA | draft-A | Chỉ các thao tác được grant | Không mặc định được phép confirm/delete |

Mã từ chối có thể là **403 hoặc 404** theo thiết kế API. Một test quyền phải xác minh **body, object ID, side effect và principal** chứ không chỉ so status.

### Trình tự test một tình huống

1. Xác minh USER-A, lấy session A và draft-A.
2. Lưu baseline được phép của A trên draft-A (request/response đã redact).
3. Chuyển sang **session USER-B cô lập**, kiểm tra /me trả B.
4. Gửi đúng **draft-A ID** với credential B và các CSRF/nonce **thuộc B** theo contract.
5. Kiểm tra expected denial, nội dung không lộ và không có state changes.
6. Trả về USER-A riêng, xác nhận draft-A vẫn nguyên trạng.

**Không dùng CSRF token của A chung với cookie của B rồi tuyên bố “authorization đã chặn”**: request có thể bị từ chối sớm do CSRF mismatch, chưa chạm tới kiểm tra quyền object. Cần thiết kế negative authorization test có **request hợp lệ về cú pháp và cơ chế CSRF đối với principal đang thử**.

## 22. Multi-step journey như một máy trạng thái hữu hạn

Một cách giảm nhầm lẫn trong workflow DAST là coi nghiệp vụ như **finite-state machine** thay vì chuỗi URL rời rạc.

~~~mermaid
stateDiagram-v2
    [*] --> NONE
    NONE --> CREATED: POST create (authorized)
    CREATED --> PREVIEWED: POST preview (nonce valid)
    PREVIEWED --> APPROVED: Mock approval (outside default scan)
    CREATED --> EXPIRED: Fixture TTL
    PREVIEWED --> EXPIRED: Fixture TTL
    EXPIRED --> [*]
~~~

**APPROVED là trạng thái minh họa cho domain model**, không phải thao tác được phép quét tự động. Nếu approval có tác động thực tế, phải để **ngoài scope của macro/active test mặc định**.

### Ma trận điều kiện

| Operation | State trước | Token/role | State sau | Kỳ vọng |
| --- | --- | --- | --- | --- |
| POST create | NONE | USER-A + draft CSRF | CREATED | 201 + draftId |
| GET detail | CREATED | Owner USER-A | CREATED | 200 + nonce |
| POST preview | CREATED | Owner + nonce | PREVIEWED | 200/202 theo contract |
| POST preview lặp | PREVIEWED | Owner + nonce đã tiêu thụ | Không thay đổi | 409/403 theo policy |
| POST preview | CREATED | USER-B đối với draft-A | CREATED | Từ chối, không side effect |
| GET detail | EXPIRED | Owner | EXPIRED | 404/410 theo policy |

Một macro có thể giúp **đưa fixture vào state CREATED** trước khi kiểm thử preview. Nhưng muốn xác nhận **“không được preview hai lần”**, không nên để macro **tạo một draft mới** ngay giữa hai lần gửi, vì làm mất điều kiện “cùng một draft cùng nonce”.

### Test negative cũng cần state đúng

Nếu muốn kiểm thử **nonce sai**, cần:

1. Draft ở state CREATED.
2. Session USER-A hợp lệ.
3. Draft ID đúng owner.
4. Chỉ nonce là giá trị cố ý sai.

Nếu cả CSRF, session và draft ID đều sai đồng thời, một 403/404 không chỉ ra kiểm soát nào đang hoạt động.

## 23. Repeater: điều tra một request nhiều bước trước khi mở rộng

**Repeater** là nơi phù hợp để nhìn và so sánh một request đã kiểm soát. Quy trình:

1. Dùng Proxy/browser hoặc test harness tạo **đúng state fixture**.
2. Chọn targeted request từ **Proxy history**, gửi sang Repeater.
3. Ghi **request gốc**, xác định token/cookie/ID động.
4. Bật các session rules **chỉ cho Repeater và host/path cần thiết**.
5. Gửi một lần, kiểm tra **request cuối đã được Burp sửa** theo rule như kỳ vọng.
6. Xác nhận **principal và state** trước khi phân tích response.
7. Thử một thay đổi có kiểm soát, không đồng thời đổi session/CSRF/object.
8. So expected–observed và cleanup nếu có tạo record.

### Ví dụ bảng so sánh

| Biến | Baseline A | Negative test B | Thay đổi chủ đích? |
| --- | --- | --- | --- |
| Principal | USER-A | USER-B | **Có** |
| Draft ID | draft-A | draft-A | Không |
| Session cookie | Cookie của A | Cookie của B | Bắt buộc theo principal |
| CSRF token | Token hợp lệ của A | Token hợp lệ của B | Bắt buộc theo session |
| Business state | CREATED | CREATED | Không |
| Method/path | POST /preview | POST /preview | Không |

Đây là bài **kiểm tra authorization**, không phải bài kiểm tra CSRF; token phải phù hợp với session B để tránh false assurance.

## 24. Intruder: request budget phải tính cả macro requests

Một job Intruder có thể gửi **N targeted requests**. Nếu session rule chạy **một macro gồm M requests trước mỗi target**, tải thực tế có thể lớn hơn:

\[
R_{\text{ước lượng}} = N \times (1 + M) + R_{\text{preflight/validation}}
\]

Đây là **ước lượng tối giản**, không bao gồm retry, redirects, post-request macro, session-refresh bổ sung hoặc request từ extension. Không dùng công thức này làm bộ giới hạn cứng.

### Ví dụ

Giả sử có 40 candidate values và mỗi lần chạy macro gồm 3 requests:

- Targeted requests: **40**.
- Macro prerequisites: **40 × 3 = 120**.
- Tổng tối thiểu: **160 requests**, chưa kể login/redirect/retry.

Nếu macro **POST tạo bản nháp** một lần mỗi target, job có thể tạo **40 draft**, không chỉ một. Điều này ảnh hưởng dữ liệu staging, tài nguyên và yêu cầu cleanup.

### Điều kiện trước khi chạy Intruder

- Cân nhắc **tập dữ liệu nhỏ, tốc độ thấp, một session độc lập**, không fuzz ngoài scope.
- Tính **macro overhead** vào request/rate budget.
- Không chạy nhiều phiên USER-A/USER-B song song trên cookie jar chia sẻ.
- Đảm bảo không vô tình fuzz **session cookie/CSRF** mà rule âm thầm sửa.
- Dừng khi target 429/5xx, latency tăng, login loop hoặc state bất thường.
- Kiểm tra số records tạo và dọn sau run.

**Không sử dụng bài học để hướng dẫn password brute force hoặc tấn công dịch vụ bên ngoài**. Ví dụ Intruder ở đây dành cho một tập **giá trị đầu vào vô hại, có giới hạn** trên hệ thống thử nghiệm được duyệt.

## 25. Sessions tracer: tìm rule nào đã sửa request

Trong **Settings → Sessions**, có công cụ **Sessions tracer** giúp hiển thị requests được session handling xử lý, chuỗi rules/actions đã chạy và cách request thay đổi qua từng bước.

Khi Repeater gửi một request:

~~~text
Original request:
  POST /api/v1/drafts/{id}/preview
  Cookie: sid=OLD
  X-CSRF-Token: OLD

Tracer (ví dụ diễn giải):
  Rule R-SESSION → cookie jar: SID refreshed
  Rule R-TOKEN   → macro GET detail: nonce obtained
  Set parameter/header: nonce replaced

Final request:
  Cookie: sid=NEW (USER-A)
  X-CSRF-Token: CURRENT_NONCE
~~~

Đây là **sơ đồ kết quả kỳ vọng**, không phải log thật được Burp xuất. Hãy đối chiếu trực tiếp phần thay đổi trong tracer với **HTTP request cuối và identity response**.

### Hai vấn đề tracer giúp phát hiện

1. **Rule không kích hoạt:** tool scope hoặc URL/parameter scope không khớp.
2. **Rule kích hoạt sai:** refresh session của USER-B khi request muốn dùng USER-A, chạy macro trước/sau nhầm thứ tự hoặc thay một header ngoài ý định.

**Sessions tracer có overhead về xử lý và lưu trữ**; tài liệu PortSwigger khuyến nghị chỉ bật để điều tra. Không để tracer chứa raw tokens trong artifact CI hoặc chụp màn hình phát tán rộng.

Nguồn: [PortSwigger — Sessions settings, Sessions tracer](https://portswigger.net/burp/documentation/desktop/settings/sessions).

## 26. Bảng chẩn đoán lỗi nhiều bước

| Biểu hiện | Nguyên nhân có thể | Bước kiểm tra | Trạng thái vận hành |
| --- | --- | --- | --- |
| Macro test trả 302 về login | Credentials/CSRF sai, SSO loop, cookie không lưu | Xem redirect chain và /me | AUTH_FAILURE |
| Macro test 200 HTML login | Redirect đã theo | Xem final URL, Content-Type | INVALID_BASELINE |
| Repeater chạy được, Scanner crawl bị 401 | Scanner login riêng chưa được cấu hình | Kiểm tra application login/status check | INCOMPLETE_AUTH |
| Session rule không chạy | Tool/URL/parameter scope lệch | Sessions tracer | RULE_SCOPE_MISMATCH |
| Rule chạy nhưng Cookie không đổi | Jar thiếu cookie, path/domain khác | Cookie jar + response Set-Cookie | COOKIE_JAR_MISMATCH |
| CSRF luôn sai | Parameter derivation không lấy token mới | Test macro và request thực | TOKEN_EXTRACTION_FAILURE |
| Token đúng nhưng gửi 403 | Authorization policy/CSRF binding | Identity, permission, token context | NEEDS_INFORMATION |
| Draft ID thành literal {id} | Không thay ID động | Compare create response → target path | INVALID_FIXTURE |
| Preview trả 409 | Draft state chưa CREATED hoặc nonce consumed | GET status/read-only probe | WORKFLOW_STATE_MISMATCH |
| Target 429 | Macro/intruder vượt rate budget | Đếm tổng requests và stop | STOP_RATE_LIMIT |
| Target 5xx | Bug, backend down hoặc quá tải | Health/correlation logs có redaction | TARGET_ERROR |
| USER-A request hiển thị dữ liệu B | Sai session hoặc authz issue | Verify principal rồi triage ownership | SECURITY_REVIEW |
| Macro tạo nhiều draft | Rule lặp precondition ngoài dự kiến | Đếm records và macro count | UNEXPECTED_SIDE_EFFECT |
| Scanner hoàn tất nhưng chỉ quét trang công khai | Recorded login không replay/không có session | Crawl event logs và private route coverage | INCOMPLETE_COVERAGE |
| Result biến mất sau thay rule | Scanner scope/session bị đổi | Diff config/version/target requests | NOT_VERIFIED_FIXED |

### Thứ tự debug tiết kiệm thời gian

1. **Có gửi đúng host, path, method không?** Dừng nếu ngoài scope.
2. **Principal đúng không?** Xác minh identity trước khi xem token.
3. **Session cookie/token còn hạn không?**
4. **CSRF/nonce đúng với principal và action không?**
5. **Fixture ID/state còn hợp lệ không?**
6. **Session rule nào đã chạy?** Mở tracer, so scope và actions.
7. **Có request khác do macro gửi không?** Đếm cả prerequisite/post.
8. **Response có đúng loại dữ liệu không?** Đừng tin status 200 đơn lẻ.
9. **Có side effect hay request ngoài scope không?** Dừng và báo owner.
10. **Triage security finding** chỉ sau khi biết request đã đi tới điều kiện cần kiểm thử.

## 27. Đo độ phủ theo phiên và workflow, không chỉ số URL

Một ứng dụng có thể chứa 20 URLs, nhưng mỗi URL cần nhiều roles/states. Vì vậy một con số **“crawled URLs = 20”** không chứng minh các luồng nghiệp vụ đã được kiểm thử.

### Đơn vị coverage gợi ý

| Tầng | Đơn vị | Ví dụ |
| --- | --- | --- |
| **Route** | URL + method | POST /drafts/{id}/preview |
| **Authentication** | Route + principal | USER-A, USER-B, anonymous |
| **State** | Route + state/fixture | CREATED, PREVIEWED, EXPIRED |
| **Valid baseline** | Route + principal + state có expected success | USER-A preview CREATED draft |
| **Negative control** | Kịch bản phải từ chối | USER-B xem draft-A |
| **Security-tested** | Kịch bản có kiểm tra bảo mật được phép + evidence | CSRF, BOLA hoặc replay kiểm thử đúng scope |

### Một bảng tổng hợp

~~~text
Required workflow cases           : 12
Recorded in proxy                : 12
Valid-session requests           : 10
Correct-principal requests       : 9
Valid-state baselines            : 8
Security-tested cases            : 6
Incomplete:
  - 2 sessions expired while testing
  - 1 test sent under wrong principal
  - 1 draft fixture expired before target request
  - 2 remaining cases not yet security-tested
~~~

\[
\text{Valid-state baseline coverage} = 8/12 \approx 66.7\%
\]

\[
\text{Security-tested coverage} = 6/12 = 50\%
\]

Đây là **metrics nội bộ theo ma trận kịch bản**, không phải các chỉ số Burp tự công bố. Một run có **0 alerts nhưng chỉ 50% security-tested coverage** không thể chứng nhận toàn bộ workflow đã an toàn.

## 28. Bảo vệ credential, cookies, macros và Burp project

Burp history/session data có thể chứa:

- Cookies/Authorization headers.
- Usernames/passwords của test identities.
- CSRF tokens, nonces, reset links.
- IDs của tài nguyên và đường nội bộ.
- JSON/HTML responses chứa PII hoặc source snippets.
- Credentials hard-coded trong macro items nếu ghi không cẩn thận.

### Nguyên tắc

1. **Không sử dụng tài khoản production** hoặc tài khoản ADMIN nếu không bắt buộc.
2. **Đánh dấu và phân quyền** Burp project/session file như artifacts nhạy cảm.
3. Không export/chia sẻ raw history có **Cookie, Authorization, Set-Cookie, password, reset token**.
4. Với báo cáo, **redact trước khi lưu**, đồng thời giữ bản cần điều tra trong kho hạn chế truy cập nếu policy cho phép.
5. Nếu dùng extensions, review publisher/source, quyền đọc traffic và kết nối outbound.
6. Không để một macro chứa token cũ trở thành “source of truth” cho mọi run.
7. Dùng **các principal và browser profiles/sessions tách biệt** cho BOLA tests.
8. Giới hạn retry/login rate, bảo vệ IdP khỏi repeated authentication.
9. Tắt/giới hạn sessions tracer sau khi debug, áp retention phù hợp.
10. Sau test, revoke credentials thử nghiệm nếu đã hết mục đích và cleanup synthetic records.

**Không chặn certificate validation hoặc vô hiệu hóa MFA/CSRF trên môi trường thật** để làm automation dễ hơn. Nếu cần môi trường hỗ trợ kiểm thử, hãy dùng staging được owner phê duyệt, cấu hình test identities và mock downstream phù hợp.

## 29. Từ Burp Desktop tới CI/CD: đừng hứa macro thủ công tự chạy trong pipeline

Một session macro trong **Burp Desktop** là cấu hình gắn với project và hành vi công cụ tương ứng. Điều đó **không có nghĩa** một workflow CI dùng Burp Suite DAST hoặc Burp Scanner sẽ tự áp macro của Repeater. Với automated authenticated crawling, cần cấu hình **application logins/recorded login sequence** phù hợp với edition. Khi yêu cầu nghiệp vụ phức tạp, một **API test harness** có thể seed state rồi đưa traffic vào một DAST step được kiểm soát.

### Khuyến nghị kiến trúc

~~~mermaid
flowchart TD
    A["Build + deploy isolated staging"] --> B["Seed synthetic fixtures"]
    B --> C["Identity/role/session preflight"]
    C --> D{"Đúng principal và state?"}
    D -->|Không| E["BLOCK: INCOMPLETE_AUTH/STATE"]
    D -->|Có| F["Burp DAST/approved scanner profile"]
    F --> G["Check authenticated route + state coverage"]
    G --> H{"Required tests completed?"}
    H -->|Không| E
    H -->|Có| I["Triage alerts + compare policy"]
    I --> J["Redacted evidence + cleanup + gate"]
~~~

### Ví dụ workflow GitHub Actions khung

~~~yaml
# KHUNG Ý TƯỞNG — chưa chạy nếu thiếu scripts, Burp DAST integration
# được cấp phép, secrets, fixture setup và scope guard.
name: workflow-dast-staging

on:
  workflow_dispatch:
  schedule:
    - cron: "31 2 * * 5"

permissions:
  contents: read

jobs:
  workflow-dast:
    runs-on: ubuntu-latest
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@v4
      - name: Check scope and prepare synthetic fixture
        run: ./ci/security/prepare-workflow-fixtures.sh
      - name: Verify identity, cookies and business state
        run: ./ci/security/verify-session-and-state.sh
      - name: Run approved DAST profile
        run: ./ci/security/run-approved-dast.sh
      - name: Evaluate coverage, findings and cleanup
        if: always()
        run: ./ci/security/evaluate-and-cleanup.sh
~~~

Những script **chưa được cung cấp** trong bài và không có lệnh gốc chung cho mọi Burp edition; cần triển khai theo **integration/API/runner chính thức được tổ chức cấp**, không giả định một lệnh **burp scan** sẽ tồn tại trên mọi bản. Với CI thực, pin actions và runner images theo phiên bản/digest được review, có quyền tối thiểu và **không cấp secrets cho PR chưa tin cậy**.

**if: always() không bảo đảm cleanup sau runner crash/cancel/timeout**. Cần TTL dữ liệu, reset job độc lập hoặc cleanup có xác nhận bên server.

## 30. Gate cần hai phần: scan hợp lệ và security verdict

| Kết quả | Thực trạng | Quyết định phù hợp |
| --- | --- | --- |
| Phần bắt buộc đã kiểm thử, không có findings | COMPLETE_NO_FINDINGS | PASS **trong phạm vi policy** |
| Phần bắt buộc đã kiểm thử, có finding | COMPLETE_WITH_FINDINGS | Triage/risk gate |
| Login sequence lỗi; scanner chỉ crawl anonymous | INCOMPLETE_AUTH | Không chứng nhận private surface |
| Session macro thất bại, token cũ | INCOMPLETE_SESSION | Sửa flow rồi chạy lại |
| Fixture ID sai, targeted requests luôn 404 | INCOMPLETE_WORKFLOW | Sửa/seed fixtures |
| Wrong principal do cookie jar lẫn | INVALID_AUTHZ_TEST | Hủy verdict test quyền, cô lập session |
| Scanner/runner timeout | TIMED_OUT | Không diễn giải 0 alerts là an toàn |
| Request ra ngoài scope hoặc side effect bất thường | STOPPED_FOR_SAFETY | Dừng, báo owner, điều tra trước retry |
| Deep scan chưa được PR policy yêu cầu | NOT_SCHEDULED_BY_POLICY | Không hiển thị như đã hoàn tất |

### Bản tổng hợp evidence minh họa

~~~yaml
# Schema do đội thiết kế, KHÔNG phải JSON/native report của Burp.
dast_run:
  run_id: "qa-workflow-042"
  source_revision: "example-commit-042"
  deployment_digest: "example-image-042"
  tool: "Burp Suite Professional / approved DAST edition"
  tool_version: "pinned-version"
  scanner_mode: "manual-repeater-with-session-rules"
  target: "https://staging.example.test"
  ruleset_reference: "restricted://burp/qa-session-config"
  fixtures:
    dataset: "qa-run-042"
    expected_principals: ["user-qa-a", "user-qa-b"]
    verified_principals: ["user-qa-a"]
  workflow:
    required_cases: 12
    valid_state_cases: 8
    security_tested_cases: 6
  session_checks:
    user_a: "PASS"
    user_b: "INCOMPLETE_AUTH"
  findings:
    observed: 1
    triaged: 0
  safety:
    unexpected_side_effects: false
    out_of_scope_requests: false
  gate:
    decision: "BLOCK"
    reason: "Required USER-B/session and workflow cases incomplete"
    owner: "appsec-dast"
    next_action: "Repair USER-B flow and rerun on same deployment"
~~~

**Đây là manifest giả định**, không phải tính năng hay định dạng Burp Suite có sẵn. Báo cáo thật phải phân biệt rõ **manual Repeater testing** với **Scanner audit**, không đặt nhãn “scanner completed” nếu chỉ thao tác trong Repeater.

### Không xóa findings của phần đã chạy khi phần khác thiếu

Nếu phần USER-A phát hiện một vấn đề thực sự nhưng USER-B login lỗi, báo cáo đúng phải lưu **cả finding USER-A** và **INCOMPLETE_AUTH USER-B**. Không bỏ finding vì job incomplete, cũng không tuyên bố USER-B được kiểm tra sạch.

## 31. Bài thực hành 1 — Macro làm mới CSRF token

### Đề bài

Ứng dụng lab có một form:

~~~http
GET /app/profile/edit HTTP/1.1
Host: staging.example.test
Cookie: sid=<QA_USER_A_SESSION>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<form method="post" action="/api/v1/profile">
  <input name="displayName" value="QA User A">
  <input type="hidden" name="csrf" value="CSRF_QA_042">
</form>
~~~

Thao tác update yêu cầu token mới từ form:

~~~http
POST /api/v1/profile HTTP/1.1
Host: staging.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: sid=<QA_USER_A_SESSION>

displayName=QA+User+A&csrf=<FRESH_CSRF>
~~~

### Câu hỏi

1. Nên ghi **macro** gồm request nào để lấy CSRF nếu chỉ cần token trước targeted POST?
2. Macro parameter **csrf** nên lấy từ đâu?
3. Scope của session handling rule nên giới hạn ở tool/path nào?
4. Nếu Repeater trả 403 khi gửi token lấy từ phiên cũ, đó có phải là bằng chứng authorization đúng không?
5. Sau khi mở rộng macro sang Intruder với 100 requests, phải tính thêm tải thế nào?
6. Khi muốn test behavior **CSRF token thiếu**, bạn cần thay đổi session rule ra sao?

### Đáp án tham khảo

**1.** Macro đọc **GET /app/profile/edit** để nhận form/token; có thể không cần đưa POST update vào macro, vì POST là **targeted request** và có side effect cập nhật profile. Đây là thao tác có tác động, dù là lab, cần fixture và reset.

**2.** Cấu hình **derive from prior response** ở form field **csrf** hoặc custom extraction đúng vị trí. Token phải thuộc **session/USER-A hiện tại**.

**3.** Ban đầu chỉ **Repeater** + host staging + **POST /api/v1/profile** có csrf, không chọn mọi URLs/tool. Sau khi chứng minh đúng mới cân nhắc Intruder.

**4.** Chưa. 403 có thể chỉ do **CSRF mismatch**, chưa kiểm tra authorization. Muốn test quyền, phải chuẩn bị token hợp lệ của principal đang dùng.

**5.** Nếu macro có một GET được chạy trước mỗi request, tối thiểu có **100 macro GET + 100 targeted POST**, chưa kể session probes/redirects. Vì POST cập nhật profile, phải bảo đảm input vô hại và cleanup.

**6.** Tắt hoặc giới hạn **rule tự chèn CSRF** đối với request cố ý thiếu token. Nếu để rule lặng lẽ thêm token, bài test CSRF negative bị vô hiệu.

## 32. Bài thực hành 2 — Phân tích sai trạng thái trong hành trình nhiều bước

### Đề bài

Một tester thử:

~~~text
1. Login USER-A                   -> 200 identity USER-A
2. POST /api/v1/drafts            -> 201 {"id":"draft-17","state":"CREATED"}
3. GET /api/v1/drafts/draft-17    -> 200, previewNonce="N1"
4. POST /drafts/draft-17/preview  -> 200, state="PREVIEWED"
5. POST /drafts/draft-17/preview  -> 409
~~~

Tester kết luận: **“Endpoint có lỗ hổng session management vì lần thứ hai bị 409.”**

### Câu hỏi

1. 409 ở bước 5 có thể là hành vi hợp lệ không?
2. Những yếu tố nào phải giữ cố định nếu muốn kiểm tra **replay protection**?
3. Việc pre-request macro tạo một draft mới trước bước 5 sẽ làm test sai thế nào?
4. Nếu chỉ muốn đo session expiry, có cần lặp POST preview không?
5. Khi nào ghi security finding và khi nào ghi expected business denial?

### Đáp án tham khảo

**1.** Có. Nếu policy chỉ cho phép preview từ trạng thái **CREATED**, lần thứ hai trên **PREVIEWED** có thể bị từ chối hợp lệ.

**2.** Cùng **draft ID, USER-A, session hợp lệ**, business state và nonce theo kịch bản muốn kiểm tra; không thay hai biến cùng lúc rồi suy một nguyên nhân.

**3.** Nó có thể tạo **draft-18** ở state CREATED, khiến request thứ hai không còn là replay trên cùng draft. Test mất ý nghĩa.

**4.** Không. Có thể dùng một **GET identity read-only** trước/sau khoảng timeout được owner duyệt để xác minh phiên và cookie rotation, tránh thao tác có side effect.

**5.** Chỉ ghi finding khi có **bằng chứng điều kiện trái security/business policy**, ví dụ request replay gây side effect mà contract cấm, không dựa vào status 409 một mình.

## 33. Bài thực hành 3 — Session rules không giúp Scanner login như kỳ vọng

### Đề bài

Người kiểm thử cấu hình:

~~~text
Desktop:
  - Session rule for Repeater:
      Check session valid → if invalid, run login macro.
  - Repeater private API: 200 JSON authenticated.

Scanner:
  - Crawl-driven scan with no application login.
  - Private API requests: 302 to /login or 401.
  - Public endpoints: scanned.
  - Result dashboard: "0 high-risk findings".
~~~

### Câu hỏi

1. Vì sao Repeater thành công nhưng Scanner không đăng nhập?
2. Nên cấu hình gì để Scanner có authenticated crawl?
3. Nếu ứng dụng dùng nhiều bước SSO, chọn simple username/password hay recorded login?
4. Thế nào là bằng chứng Scanner **đã đăng nhập**, không chỉ có script?
5. Gate nên làm gì nếu private routes là bắt buộc?

### Đáp án tham khảo

**1.** Vì **session handling rules trong Scanner crawl-driven** không được áp như trong Repeater, trừ nhóm action đặc thù được tài liệu nêu. Scanner quản lý session theo logic crawl riêng.

**2.** Cấu hình **application logins** cho Scanner, đảm bảo đúng principal/scope và status check; kiểm tra phiên bản/edition.

**3.** **Recorded login sequence** phục vụ complex browser login/SSO trong phạm vi hỗ trợ, có thể ghi qua Login Recorder rồi test replay; simple credentials phù hợp login đơn giản nhưng tài liệu PortSwigger cũng khuyến nghị recorded login khi có thể.

**4.** Có evidence **identity response**, authenticated route coverage, login/status-check event logs hoặc pre-scan check thành công, không chỉ URL login có trong history.

**5.** **INCOMPLETE_AUTH / INCOMPLETE_COVERAGE**, không kết luận private APIs an toàn vì scanner chỉ kiểm tra public surface.

## 34. Bài thực hành 4 — Tính ngân sách và phát hiện sai principal

### Đề bài

Một nhóm được phép tối đa **250 HTTP requests** trên staging trong một phiên kiểm thử. Họ chuẩn bị Intruder với **50 targeted requests** và một **pre-request macro có 3 requests**; ngoài ra mỗi 10 targeted requests, Burp có thể chạy một **identity verification request**.

Trong quá trình chạy, một response JSON hiển thị:

~~~json
{
  "principal": "user-qa-b",
  "tenant": "tenant-qa-b",
  "status": "authenticated"
}
~~~

Trong khi case đang được ghi là **USER-A**.

### Câu hỏi

1. Ước lượng tối thiểu số requests với các điều kiện trên.
2. Ngân sách 250 đã chắc chắn an toàn chưa?
3. Kết quả của case USER-A có đáng tin khi thấy principal B không?
4. Vì sao tăng thêm rules mà không test session isolation có thể nguy hiểm?
5. Bước tiếp theo phù hợp là gì?

### Đáp án tham khảo

**1.** Targeted requests **50** + macro requests **50 × 3 = 150** + verification requests **5** (mỗi 10 target một lần) = **205 requests** theo mô hình giả định.

**2.** **Chưa chắc chắn**, vì redirects, login retry, post-request macro, proxy interactions và các thao tác phụ có thể tăng số request. Cần giới hạn thực tế và dừng trước khi vượt budget.

**3.** Không. Nếu expected principal USER-A mà observed principal USER-B, **INVALID_AUTHZ_TEST/WRONG_PRINCIPAL**; không dùng response để kết luận cho USER-A.

**4.** Nếu cookie jar dùng chung hoặc rules áp dụng sai tool/URL, có thể thay session A bằng B trước mỗi targeted request, che lỗi quyền và làm kết quả không tái hiện được.

**5.** Dừng batch, xem **Sessions tracer**, cookie jar, rule scope, account session isolation và identity verification; sửa cấu hình, reset fixtures, rồi chạy lại với ngân sách phù hợp.

## 35. Sai lầm thường gặp khi cấu hình session và macro

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ session cookie là toàn bộ authentication | Bỏ bearer/localStorage/CSRF | Xác định loại token thật và lifecycle |
| Session rule áp dụng **All URLs** | Rò cookie/header ngoài scope | Giới hạn host/path/tool/parameter |
| Dùng một cookie jar cho USER-A và USER-B | Sai principal khi test BOLA | Cô lập session và verify identity |
| Ghi macro chứa password thật | Rò credentials qua project/history | Test accounts, secret management, hạn quyền |
| Macro có thao tác DELETE/checkout | Side effect khi test/retry | Loại bỏ hoặc mock trong lab |
| Không test macro sau khi edit | Token/ID extraction hỏng | Test macro, xem từng request/response |
| Hard-code CSRF token từ một capture | Token hết hạn/khác session | Derive from prior response |
| Giả một regex lấy chuỗi bất kỳ là CSRF | Có thể trích sai token | Custom parameter location, verify |
| Chỉ kiểm tra HTTP 200 | Có thể là HTML login page | So Content-Type/body/identity |
| Chỉ kiểm tra 302 khi login | Có thể redirect login-error | GET /me hoặc validation probe |
| Dùng current **POST** để check session | Có nguy cơ gửi operation sớm/hai lần | Dùng GET read-only validity macro |
| Test CSRF nhưng rule tự chèn token hợp lệ | Negative test bị biến thành positive | Tắt/bypass rule đúng scope khi test |
| Test authz nhưng gửi CSRF của user khác | Từ chối vì CSRF, không phải authz | Token hợp lệ của principal đang thử |
| Macro tạo record mới khi kiểm tra replay | Không còn cùng business state | Giữ fixture/state cố định |
| Dùng post-request macro mà không phân biệt response | Nhầm final status với target response | Ghi response origin và raw sequence |
| Scanner crawl mà không cấu hình application login | Chỉ có anonymous coverage | Recorded login + auth preflight |
| Nghĩ macro Repeater tự áp vào Scanner crawl | Private paths không được quét | Hiểu ngoại lệ Scanner và mode |
| Recorded login script tồn tại thì coi đã auth | Script có thể replay thất bại | Identity/status check và event logs |
| Chạy Intruder 50 requests, không tính macro | Vượt budget, sinh nhiều records | Tính tổng phát sinh và cleanup |
| Bật Sessions tracer thường trực | Overhead và log nhạy cảm | Bật khi debug, hạn retention |
| Tự động retry POST khi mất response | Tạo side effect trùng | Kiểm tra state/idempotency trước |
| DAST không có finding thì coi app an toàn | Độ phủ có thể thiếu | Báo valid-state/security-tested coverage |
| Coi CodeQL path là runtime trace | Sai loại bằng chứng | Kết hợp source evidence và observed HTTP |
| Export Burp project thô trong CI | Lộ token/cookie/PII | Redact, RBAC, artifact retention |

## 36. Checklist trước khi tin vào kết quả kiểm thử nhiều bước

**Phạm vi và dữ liệu**

- [ ] Có quyền thử nghiệm host, paths, roles, methods và thời gian.
- [ ] Dùng staging cô lập với synthetic fixtures, không dùng dữ liệu thật.
- [ ] Có request/RPS/concurrency budget và điểm dừng khẩn cấp.
- [ ] Phân loại các bước read-only, tạo state, confirm và destructive.
- [ ] Chọn đúng test user và tách biệt session theo role/tenant.
- [ ] Có seed/reset/cleanup, giới hạn retry và xác nhận side effects.

**Session và macro**

- [ ] Biết session nằm trong cookie, header, browser storage hay kết hợp.
- [ ] Cookie jar có scope đúng, không lẫn users.
- [ ] Session handling rule có scope cụ thể **tool + URL + parameter**.
- [ ] Action order và session validity probe đúng; tránh gửi POST chỉ để kiểm tra phiên.
- [ ] Macro chọn đúng HTTP requests từ Proxy history theo thứ tự.
- [ ] Token/nonce được lấy động từ response trước, không hard-code.
- [ ] Đã dùng **Test macro** và kiểm tra từng request/response, parameters, cookies.
- [ ] Không có login recursion, tự lặp vô hạn hoặc state creation ngoài dự kiến.
- [ ] Nếu dùng post-request macro, biết tool đang hiển thị response nào.
- [ ] Sessions tracer được dùng khi debug và tắt khi không cần.

**Identity và state**

- [ ] Validity indicator chứng minh đúng principal/tenant, không chỉ status 200.
- [ ] CSRF token hợp lệ với session/action đang thử.
- [ ] Draft/object IDs thuộc fixture hiện hành, không dùng ID cũ hoặc production.
- [ ] Business state trước targeted request đúng hợp đồng.
- [ ] Negative authorization tests không bị từ chối sớm do CSRF/schema sai.
- [ ] One-time token/nonce và replay condition được kiểm tra độc lập.
- [ ] Wrong-principal, expired-session và unexpected-side-effect đều dừng batch.

**Scanner và CI/CD**

- [ ] Đã xác định edition và mode: Repeater/Intruder hay Scanner crawl-driven.
- [ ] Không mặc định session macros áp cho Scanner crawling.
- [ ] Nếu dùng Scanner authenticated, có application login/recorded login và status check.
- [ ] Có bằng chứng private routes được truy cập dưới đúng user.
- [ ] Không coi “0 findings” khi auth, fixture hoặc workflow chưa hoàn tất là PASS.
- [ ] Báo đúng tool/version, source revision, deploy digest, run ID và role/state coverage.
- [ ] Report/HTTP traffic được redact, lưu theo RBAC/retention.
- [ ] CI runner/test scripts không có secrets đặc quyền với PR không tin cậy.
- [ ] Có owner của findings, blockers, exceptions và kế hoạch retest.

## Ghi nhớ

**Cấu hình phiên trong Burp Suite chỉ có giá trị khi giữ được đúng trạng thái bảo mật và nghiệp vụ của request đang kiểm thử.** Session handling rules dùng **scope + actions** để cập nhật cookie/parameters, kiểm tra validity và gọi macro; **macro** tái phát chuỗi requests để lấy token mới hoặc chuẩn bị trạng thái; **post-request macro** hỗ trợ quan sát kết quả ở bước sau. Nhưng **session hợp lệ không chứng minh authorization**, **CSRF đúng không chứng minh object ownership**, và **hành trình chạy được một lần không chứng minh khả năng tự động hóa an toàn**. Đặc biệt, **Burp Scanner khi crawling có cơ chế session riêng**; cần **application login/recorded login sequence** thay vì mặc định macro Repeater sẽ được áp dụng. Luôn dùng **staging được phép, synthetic fixtures, từng principal cô lập, request budget, expected–observed assertions**, và báo **INCOMPLETE_AUTH/WORKFLOW/COVERAGE** khi các điều kiện chưa đạt. Kết hợp **Semgrep/CodeQL** để giải thích mã nguồn và **Burp/ZAP** để quan sát runtime, rồi xác minh bản sửa trên đúng revision/deployment trước khi cho CI/CD gate đạt.

## Tài liệu tham khảo

Các trang sau là tài liệu chính thức của PortSwigger để đối chiếu **version, edition và hành vi hiện hành**:

- [Sessions settings](https://portswigger.net/burp/documentation/desktop/settings/sessions): cookie jar, macros, session rules, tracer và ngoại lệ Scanner.
- [Session handling rule editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/session-handling-rules): Scope, Actions, check validity và post-request macro.
- [Macro editor](https://portswigger.net/burp/documentation/desktop/settings/sessions/macros): record, configure item, derive from prior response và Test macro.
- [Authenticated scanning](https://portswigger.net/burp/documentation/scanner/authenticated-scanning): application login và Scanner.
- [Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences): login nhiều bước, SSO và browser.
- [Best practice for recording login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice): scope, status checker, MFA và các giới hạn.
- [Configuring application logins](https://portswigger.net/burp/documentation/desktop/running-scans/configuring-app-logins): cơ chế login cho crawl-driven scan và mode.

**Toàn bộ hostname, account, cookie, ID, request/response và các con số trong bài đều là ví dụ tổng hợp.** Không sử dụng trực tiếp với một hệ thống ngoài phạm vi được phê duyệt; không tự thay đổi quyền, gửi email, giao dịch tài chính hoặc ghi dữ liệu production để thử nghiệm macro.
