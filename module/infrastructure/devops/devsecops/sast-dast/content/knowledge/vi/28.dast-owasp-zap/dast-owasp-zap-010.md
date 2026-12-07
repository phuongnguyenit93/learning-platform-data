# Chẩn đoán thiếu độ bao phủ, mất phiên và cảnh báo sai

## 1. Tình huống: báo cáo ZAP không có High nhưng chưa chắc ứng dụng an toàn

Một nhóm vận hành dịch vụ Orders có ứng dụng SPA, REST API và gateway xác thực. Trong CI, **OWASP ZAP** chạy 20 phút, sinh báo cáo HTML có 0 cảnh báo High. Nhóm chuẩn bị cho phát hành. Tuy nhiên khi xem lại lưu lượng:

- Hơn nửa request đến `/api/orders/*` nhận `401 Unauthorized` vì access token của người dùng thử đã hết hạn.
- Một số request còn nhận `200 OK` nhưng body là HTML trang đăng nhập, không phải JSON của endpoint API.
- OpenAPI định nghĩa 42 operation, còn ZAP History chỉ ghi nhận 19 tổ hợp **method + path**.
- Một số request chạm tới route nội bộ nằm ngoài phạm vi được phê duyệt vì regex của Context quá rộng.
- Báo cáo có một alert “Cookie Without HttpOnly” trên cookie `ui-theme` chỉ chứa lựa chọn giao diện; trong khi một route quản trị thật lại chưa được quét.

Có thể kết luận “ZAP không phát hiện High” không? **Có, nhưng chỉ cho lưu lượng/rules đã thực sự chạy.** Có thể kết luận “API đã được kiểm thử bảo mật đầy đủ” không? **Không.** Mất xác thực, thiếu discovery và cảnh báo chưa xác minh là ba vấn đề khác nhau.

Bài thuộc chương **DAST với ZAP** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt **SAST** với **DAST**, phân tích mã nguồn và ứng dụng đang chạy, rồi dùng **Semgrep, CodeQL, ZAP** trong CI/CD. Bài này tập trung vào việc **chẩn đoán thiếu độ bao phủ, mất phiên và cảnh báo sai** để không biến “job xanh” hoặc “0 alerts” thành sự bảo đảm giả.

> **Phạm vi an toàn:** Chỉ kiểm thử ứng dụng và môi trường đã được chủ sở hữu cho phép, ưu tiên lab/staging dùng dữ liệu giả. Không chạy active scan lên production, endpoint thanh toán, gửi email, thay đổi tài khoản hoặc xóa dữ liệu khi chưa có kiểm soát và phê duyệt rõ. Mọi URL, tài khoản, tổ chức và log dưới đây đều là ví dụ.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **phạm vi được phép**, **khám phá được**, **thực sự gửi request**, **xác thực hợp lệ** và **đã được rule kiểm thử**.
2. Xây dựng ma trận coverage theo host, scheme, operation, role, tenant, trạng thái phiên và test case.
3. Chẩn đoán thiếu endpoint do **Context regex**, OpenAPI import, spider, Client Spider, browser state, proxy hoặc generated URLs.
4. Phân biệt mất phiên với **403 do phân quyền đúng**, redirect hợp lệ, chặn WAF, lỗi CSRF và lỗi ứng dụng.
5. Cấu hình mô hình **Context → Authentication → Session Management → Verification → Users** và xác nhận reauthentication.
6. Đọc **Risk**, **Confidence**, **Evidence**, **Attack**, HTTP request/response của ZAP alert; tái xác minh cảnh báo sai.
7. Phân biệt false positive với verified finding, risk acceptance, incomplete scan và **false negative do chưa bao phủ**.
8. Dùng Automation Framework, tests, passive-scan wait và exit status mà không biến scanner failure thành PASS.
9. Đưa **scan health, authenticated coverage, finding triage** thành cổng chất lượng riêng trong CI/CD.
10. Lập báo cáo có bằng chứng, giới hạn, owner và test hồi quy.

## 2. Ba trục chất lượng phải đánh giá độc lập

| Trục | Câu hỏi | Kết quả cần có |
|---|---|---|
| **Coverage** | Chúng ta đã đi qua những route, method, role, trạng thái và dữ liệu nào? | Inventory expected vs observed, những ô thiếu có lý do. |
| **Authentication/session health** | Request được gửi bằng đúng test principal và phiên còn hợp lệ không? | Positive controls, login detection, renewal metrics, backend evidence. |
| **Finding validity** | Alert có phản ánh vấn đề thực không? Phân loại confidence/impact đúng chưa? | HTTP evidence, reproduction, triage FP/TP/unknown. |

Một run có thể **0 verified finding** nhưng **coverage FAIL**. Một run có thể **coverage đạt** nhưng còn **finding High**. Cũng có thể có **alert FP hợp lý** và đồng thời **lỗ hổng thật chưa được test**; xóa FP không chữa được coverage.

### 2.1. Trạng thái báo cáo nội bộ đề xuất

```text
SCAN_READY
DISCOVERY_INCOMPLETE
AUTH_NOT_READY
SESSION_LOST
REQUIRED_COVERAGE_MISSING
SCANNER_OR_ADDON_ERROR
PASSIVE_SCAN_QUEUE_NOT_DRAINED
ACTIVE_SCAN_NOT_AUTHORIZED
FINDING_UNVERIFIED
VERIFIED_FINDING
FALSE_POSITIVE_CONFIRMED
SCAN_COMPLETED_WITH_LIMITATIONS
PASS_WITHIN_VERIFIED_SCOPE
```

Đây là **nhãn nội bộ minh họa**, không phải enum chính thức của ZAP. Khi chưa xác minh, dùng `UNKNOWN/REVIEW_REQUIRED` thay vì tự chọn PASS.

## 3. DAST của ZAP nhìn thấy điều gì?

**DAST** quan sát request/response và hành vi ứng dụng đã triển khai trong phạm vi được truy cập. ZAP có thể dùng:

- **Manual proxy:** developer duyệt web hoặc gọi API qua proxy.
- **Traditional Spider:** theo link và một số nguồn URL được hỗ trợ.
- **Client Spider:** hỗ trợ khám phá ứng dụng hiện đại có client-side state.
- **AJAX Spider:** công cụ crawl trình duyệt cũ, vẫn có nơi sử dụng.
- **OpenAPI/GraphQL import:** mang cấu trúc operation/schema vào danh sách mục tiêu.
- **Passive scanning:** phân tích traffic được quan sát, không tự thay đổi request.
- **Active scanning:** chủ động gửi các request kiểm thử, có thể có side effect.
- **Scripts/Authentication Helper/Automation Framework:** hỗ trợ login, session, context, sequencing và checks.

**Không phải mọi engine/add-on đều có sẵn trong mọi image ZAP.** Cần lưu core version, add-on ID/version, scan policy và actual job configuration.

### 3.1. Phân biệt “khám phá” và “kiểm thử”

```mermaid
flowchart LR
    A["API inventory / routes / roles"] --> B["Discover/import URLs"]
    B --> C["Request reaches intended backend"]
    C --> D["Correct authenticated principal"]
    D --> E["Relevant rule or assertion executed"]
    E --> F["Evidence / finding / coverage"]
```

OpenAPI có thể khai báo `DELETE /orders/{id}`, nhưng điều đó không có nghĩa ZAP đã gửi DELETE, có authenticated user, đi tới handler hoặc kiểm tra authorization. Một request `200` đến trang SPA cũng không xác minh business route của API.

## 4. Xác định hợp đồng phạm vi trước khi mở ZAP

Phạm vi hợp lệ phải được chủ hệ thống phê duyệt trước khi scan:

| Thành phần | Ví dụ lab | Lý do |
|---|---|---|
| Host/scheme/port | `https://staging.example.test` | Không scan production hoặc bên thứ ba. |
| Path allowlist | `/api/v1/orders/*`, `/health` | Bảo đảm scanner không mở rộng tùy tiện. |
| Path denylist | `/api/payments/charge`, `/admin/delete-all` | Tránh side effect nguy hiểm. |
| Methods | GET/HEAD passive; PATCH trên fixtures có cleanup | Phân biệt safe method và thao tác thay đổi. |
| Test identities | A, B và C là tài khoản riêng với quyền xác định | Kiểm thử auth và authz theo role. |
| Fixtures | Orders A-101, B-201, project P-01 | Biết expected ownership/state. |
| Rate limits | Budget theo service/gateway | Không làm quá tải. |
| Scan time window | Giờ được duyệt, có on-call | Có thể dừng khẩn cấp. |
| Logging/correlation | Header test-run-id, backend traces | Xác định request đã tới ứng dụng. |
| Cleanup | Reset DB test, token revocation | Không để dữ liệu giả kéo dài. |

**Được phép crawl không đồng nghĩa được phép active attack**. Active scan ZAP có thể gửi payload và thay đổi trạng thái ứng dụng; cần quyết định riêng và cơ chế dừng rõ.

## 5. Context và Scope: thiếu coverage do một biểu thức regex

**Context** của ZAP gom tập URL thuộc một ứng dụng. Theo tài liệu, **include/exclude regex được xét trên toàn bộ URL**, không chỉ path. Sai scheme, host, port hoặc anchor có thể làm không có endpoint nào vào scope.

Ví dụ minh họa một Context cho staging:

```yaml
# Ý tưởng cấu hình Context; validate bằng ZAP add-on/version thật.
env:
  contexts:
    - name: "orders-staging"
      urls:
        - "https://staging.example.test"
      includePaths:
        - "https://staging\\.example\\.test/api/v1/.*"
      excludePaths:
        - "https://staging\\.example\\.test/api/v1/payments/charge.*"
        - "https://staging\\.example\\.test/api/v1/admin/delete-all.*"
```

### 5.1. Bốn lỗi regex phổ biến

1. **Quá hẹp:** chỉ cho `/api/v1/orders` nhưng không khớp `/api/v1/orders/123`.
2. **Quá rộng:** dùng `.*example.*` cho phép host `attacker-example.test` hoặc asset ngoài phạm vi.
3. **Sai scheme/port:** regex mong `http://` nhưng target dùng `https://`; port mặc định đôi khi không có trong URL canonical.
4. **Path chưa escape:** dấu chấm trong hostname là wildcard nếu thiếu `\\.`.

### 5.2. Test regex phải là một phần preflight

```text
ALLOW: https://staging.example.test/api/v1/orders/101
ALLOW: https://staging.example.test/api/v1/projects/1/tasks
DENY:  https://staging.example.test/api/v1/payments/charge
DENY:  https://production.example.test/api/v1/orders/101
DENY:  https://staging.example.test.evil.test/api/v1/orders
DENY:  https://auth.external-idp.test/admin
```

Hãy xác nhận allow/deny với giao diện Context/Sites Tree và lịch sử request, không chỉ nhìn YAML. Redirect đến identity provider có thể cần một **luồng đăng nhập được quản lý riêng**, nhưng không mặc định đưa toàn bộ IdP vào active scan.

## 6. Coverage phải có mẫu số từ inventory độc lập

Đếm URLs trong ZAP History chỉ cho biết **những gì từng xuất hiện**, không nói có đủ API được yêu cầu không. Hãy lập inventory từ:

- OpenAPI/spec đã kiểm tra khớp deployment.
- Route registry hoặc API gateway mapping do team sở hữu.
- Test cases và ma trận quyền từ service owner.
- SPA navigation/state flows được phê duyệt.
- WebSocket/GraphQL operations có trong scope.
- Async workflows và callback behaviors khi có test harness.
- Danh sách versioned routes, method, content type và role.

### 6.1. Ví dụ expected operation matrix

| Operation | Guest | User A | User B | Admin test | Required evidence |
|---|---|---|---|---|---|
| `GET /health` | 200 | N/A | N/A | N/A | Public endpoint. |
| `GET /orders/{idA}` | 401/403 | 200 own A | 403/404 theo policy | Theo policy | A→A positive, B→A negative. |
| `POST /orders` | 401 | 201 on fixture | 201 on fixture | N/A | Create + readback + cleanup. |
| `PATCH /orders/{idA}` | 401 | 200/204 | 403/404 | Theo policy | State mutation + backend audit. |
| `GET /projects/{pA}/tasks/{tA}` | 401 | 200 | 403/404 | Theo policy | Parent-child ownership. |
| `POST /payments/charge` | Out of active scope | Out | Out | Out | Tách test sandbox riêng. |

**HTTP code trong bảng là kỳ vọng giả định**; ứng dụng có thể che tài nguyên bằng 404 thay vì 403. Cần dùng policy thật, không tuyên bố mọi 404 là thiếu quyền.

### 6.2. Tính một tỷ lệ coverage có ý nghĩa

\[
Coverage_{required} =
\frac{\text{Số ô bắt buộc đã quan sát và xác minh}}{\text{Tổng số ô bắt buộc trong inventory}}
\]

Ví dụ có 50 ô operation×role×state, đã có evidence hợp lệ cho 32 ô:

\[
Coverage_{required}=32/50=64\%
\]

Đây là **tỷ lệ theo inventory của đội**, không phải metric được ZAP tính sẵn. Một request `401` do token hết hạn **không được tính** là đã kiểm tra logic phân quyền bên trong route.

## 7. Nhiều lớp coverage cần đo tách biệt

| Lớp | Mẫu số / bằng chứng | Lỗi thường gặp |
|---|---|---|
| **Host** | Approved host/port inventory | Quét nhầm host/cluster. |
| **Route** | Route templates | Chỉ thấy home page. |
| **HTTP method** | Method×path | Quên PATCH/DELETE. |
| **Content type** | JSON/form/multipart | Chỉ thử query params. |
| **Principal/role** | Guest/A/B/Admin test | Chỉ login bằng admin. |
| **Tenant/object** | A→A, B→A, tenant A/B | BOLA chưa được test. |
| **Workflow state** | Draft/approved/archived | Chỉ có một state fixture. |
| **Authentication validity** | Identity probe tại thời điểm request | Session đã hết hạn. |
| **Rule coverage** | Passive/active policy & add-ons | Nhiều rule tắt hoặc skipped. |
| **Scan health** | Jobs complete, errors, passive queue | Báo cáo sinh trước khi scan xong. |

### 7.1. Không cố có “100%” bằng cách giảm mẫu số

Một pipeline bỏ hết admin routes khỏi expected inventory sẽ tăng tỷ lệ nhưng làm xấu security assurance. Mọi thay đổi scope phải có owner, lý do và audit. Với operation không an toàn để active scan, để trạng thái **NOT_TESTED_BY_ACTIVE_SCAN** và ghi test thay thế thay vì xóa khỏi inventory.

## 8. OpenAPI import không đồng nghĩa API coverage

ZAP OpenAPI add-on có thể import operations từ tài liệu và Automation Framework có job `openapi`. Tuy nhiên:

- Spec có thể **lỗi thời** so với build staging.
- `servers` có thể trỏ production; phải override bằng staging target URL.
- Dynamic path parameters cần fixture ID hợp lệ.
- Optional request bodies/query params có thể chưa được xây.
- Auth context/user chưa được gắn với operation.
- Một số request tạo resource, chuyển trạng thái hoặc gọi third-party.
- Redirect, gateway và WAF có thể đưa request ra ngoài target.
- OpenAPI có thể mô tả route nhưng không sinh chuỗi nghiệp vụ cần để tới state.

### 8.1. Kiểm tra sau import

```text
OpenAPI spec:
  45 operations (GET/POST/PATCH/DELETE grouped)

ZAP imported:
  43 operation templates

ZAP actual requests hitting intended API:
  29 distinct method + route templates

Authenticated, expected JSON and correct user:
  21 combinations

Required negative authorization tests with verified readback:
  9 cases

=> Không được báo "45/45 endpoints tested" chỉ vì spec import.
```

### 8.2. Kế hoạch xử lý phần thiếu

1. So sánh operation IDs/methods giữa spec và ZAP Sites/History.
2. Xác minh spec version và targetUrl.
3. Cung cấp fixture IDs có thật, tránh 404 do id giả.
4. Chạy requestor/API tests có xác thực cho role liên quan.
5. Loại operation có side effect khỏi active scan nếu chưa được phép.
6. Ghi remaining gaps cùng owner và deadline.

## 9. Traditional Spider, Client Spider, AJAX Spider: chọn đúng mục tiêu

**Traditional Spider** nhanh nhưng khó khai phá những route cần JavaScript client-side. **Client Spider** là lựa chọn mới được ZAP khuyến nghị cho các web app hiện đại; **AJAX Spider** vẫn tồn tại và có thể dùng theo add-on/version.

| Kỹ thuật | Phù hợp | Giới hạn |
|---|---|---|
| Traditional Spider | HTML links, sitemap, URL patterns rõ. | Bỏ các state chỉ xuất hiện qua JS interactions. |
| Client Spider | SPA/browser navigation, client-side routes. | Tốn browser resources, không tự biết business preconditions. |
| AJAX Spider | Crawl bằng browser cho ứng dụng nhiều JS, trong hệ thống cũ. | Tốn thời gian, chưa phải lựa chọn ưu tiên mới theo docs. |
| OpenAPI import | REST operations có contract. | Có thể chưa gửi request hợp lệ, thiếu auth/fixture. |
| Manual proxy / scripted requests | Workflow nghiệp vụ có state. | Phụ thuộc script/fixtures và coverage design. |

### 9.1. Triệu chứng thiếu discovery

- ZAP chỉ có `/` và `/login` dù app có hàng chục trang.
- Client Spider chỉ thấy trang spinner vì API 401.
- Tab navigation có nhưng ZAP không proxy lưu lượng browser.
- Crawling bị khóa bởi robots/policy/anti-automation.
- SPA route được tạo sau user event mà spider chưa kích hoạt.
- Ứng dụng cần account state (order exists) mới mở nút hành động.
- OpenAPI import đi tới host staging sai base path.
- Browser worker không có CA trust/certificate hoặc bị CSP/SSO redirect lỗi.

**Cần xác định nguyên nhân cụ thể**, không tăng scan duration vô hạn để “đợi crawler tự thấy”.

## 10. Cấu trúc xác thực trong ZAP

Theo thiết kế chính thức, các thành phần có quan hệ:

```mermaid
flowchart TD
    C["Context + Scope"] --> A["Authentication Method"]
    C --> S["Session Management"]
    C --> V["Verification Strategy"]
    C --> U["Users + Credentials"]
    A --> L["Login / re-login"]
    U --> L
    L --> S
    S --> R["Authenticated HTTP request"]
    R --> V
    V -->|"logged out"| L
    V -->|"logged in"| T["Proceed with expected principal"]
```

- **Authentication Method:** cách đăng nhập/nhận token.
- **Session Management:** đưa cookie/header/session token hợp lệ vào request.
- **Verification:** xác định còn logged in hay đã logged out.
- **Users:** danh tính/thông tin đăng nhập của từng test principal.
- **Context:** giới hạn ứng dụng mà các cơ chế này áp dụng.

ZAP có thể tự đăng nhập lại khi **Verification Strategy nhận ra bị logout**; nếu không có indicator, công cụ có thể tiếp tục gửi token hết hạn và “quét” các trang lỗi.

## 11. Vì sao HTTP 200 không phải bằng chứng đã đăng nhập?

Nhiều ứng dụng trả `200 OK` ngay cả khi không có session hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html><body><form action="/login">...</form></body></html>
```

Một API thực sự đáng ra trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"A-101","owner":"user-A","tenant":"tenant-alpha"}
```

Hai response đều 200 nhưng **chỉ response JSON thứ hai** có khả năng chứng minh backend trả dữ liệu cho role mong đợi. Vẫn phải xác minh ID thuộc fixture, không tin một cặp string vô danh.

### 11.1. Authentication probe tốt hơn

```text
GET /api/v1/me
Expected with user A:
  HTTP 200
  Content-Type application/json
  body.userId == "user-A"
  body.tenantId == "tenant-alpha"

Expected without session:
  HTTP 401 (or application-specific denied response)
```

**Response code + content type + principal + tenant + backend trace** tốt hơn chỉ kiểm tra status 200. Một `200` từ API health/public endpoint không phải bằng chứng session hợp lệ.

## 12. Các Verification Strategies chính thức và cách chọn

ZAP có các chiến lược kiểm tra xác thực:

| Strategy | Cơ chế | Khi phù hợp |
|---|---|---|
| **Check every Response** | So logged-in/out regex trên mỗi response. | HTML app có nội dung phiên rõ. |
| **Check every Request** | So regex trên request headers/body. | Token/session state được gửi rõ trong request, nhưng không bảo đảm server vẫn chấp nhận. |
| **Check every Request or Response** | Dò trên cả request và response. | Flow có tín hiệu ở cả hai phía. |
| **Poll the Specified URL** | Gọi verification URL định kỳ, dùng response để xác định trạng thái. | API có `/me` hoặc endpoint tự chứng minh principal. |

**Không coi có header Authorization là đã authenticated.** Token cũ vẫn hiện diện trong request sau khi bị revoke; verification qua response của protected endpoint giúp phát hiện hiệu lực thật.

### 12.1. Regex logged-in/out có thể bị sai

Ví dụ logged-in indicator chỉ là từ `Welcome` có thể xuất hiện trên public page, khiến ZAP tưởng còn session. Regex logged-out `login` có thể match cả nội dung bài viết “how to login” trong trang đã đăng nhập. Cần **đánh giá regex bằng positive và negative responses**.

### 12.2. Poll endpoint cần kiểm soát

- Chọn endpoint read-only, không gây side effect.
- Trả principal/tenant nhất quán, không bị cache chung.
- Dùng chính cookie/token của user đang quét.
- Có tốc độ poll hợp lý, không làm quá tải.
- Nếu probe lỗi mạng/5xx/timeout, ghi **AUTH_UNKNOWN** và điều tra; không mặc định logged-in.
- Tránh gửi credentials ra host khác qua redirect.

## 13. Nhận diện mất phiên: năm kiểu response thường gặp

| Quan sát | Nguyên nhân khả dĩ | Việc phải kiểm tra |
|---|---|---|
| `401 Unauthorized` tăng sau 15 phút | Token hết hạn/refresh thất bại. | Issuer, expiry, verification, reauth logs. |
| `302 Location: /login` | Cookie/session mất hoặc gateway chuyển hướng. | Redirect chain, Set-Cookie, principal. |
| `200 text/html` ở API JSON | SPA/login fallback trả HTML. | Content-Type/body, upstream route. |
| `403 Forbidden` | Quyền không đủ **hoặc** CSRF/WAF/policy khác. | User role, CSRF token, WAF event, backend. |
| `429 Too Many Requests` | Rate limit chặn scanner. | Throttle, retry-after, traffic budget. |
| `5xx`/timeout | Backend/proxy overload hoặc dependency failure. | Logs, health, circuit breaker. |

**Không có quy tắc “mọi 403 = mất phiên” hoặc “mọi 401 = scanner lỗi”.** Một guest request 401 **có thể là positive security assertion**, nhưng một request user A đáng ra 200 mà lại 401 do token chết **là coverage failure**.

## 14. Các nguyên nhân session timeout/refresh cụ thể

- Access token có thời hạn ngắn hơn scan.
- Refresh token không được cập nhật sau rotation.
- Clock skew giữa runner, IdP và API.
- Cookie thiếu scope đúng `Domain`, `Path`, `Secure`, `SameSite` trong flow.
- Browser và ZAP không chia sẻ cookie jar/context như kỳ vọng.
- Login/IdP redirect đi qua host ngoài allowlist hoặc bị proxy chặn.
- CSRF token chỉ có giá trị một lần, nhưng scanner dùng lại.
- MFA/CAPTCHA/SSO cần quy trình test account cho phép, không có automation flow.
- WAF/session anomaly detection chặn user-agent/scan rate.
- Token bị revoke khi một phiên khác đăng nhập/làm logout.
- Multiple test users dùng chung một cookie/header state.
- OAuth audience/scope không phù hợp API.
- Gateway/BFF xác thực khác với service nội bộ; proxy bị cấu hình bỏ qua tầng cần kiểm thử.

### 14.1. Lập timeline khi có sự cố

```text
00:00 Login A succeeds -> /me returns user-A
00:03 Orders GET A-101 -> 200 JSON
00:14 /me -> 200 user-A
00:16 /me -> 401 token expired
00:17 ZAP continues 401 for 180 operations
00:20 Report generated, zero High

Root question:
  Did ZAP detect logout and reauthenticate?
  If not, how many required operations were never reached?
```

Đừng xem 180 request 401 là 180 lần kiểm thử business logic đã hoàn tất.

## 15. JWT/OAuth2: cần phân biệt token có và token hợp lệ

Một JWT được gửi trong `Authorization: Bearer ...` có thể tồn tại ngay cả khi:

- `exp` đã qua.
- Issuer/audience/scope không được API chấp nhận.
- Signing key/algorithms không phù hợp.
- Account bị khóa, session đã revoked.
- Gateway và backend có chính sách khác nhau.
- Request đến sai tenant/environment.

### 15.1. OAuth2 trong ZAP

ZAP có **OAuth2 Authentication** thông qua add-on hỗ trợ hiện hành, với khả năng dùng token và refresh token tùy grant type/config. Theo tài liệu ZAP, cơ chế OAuth2 **không chủ động theo dõi thời điểm access token hết hạn**; ZAP cần verification để nhận ra đã logged out và đăng nhập lại. Auto-detect có thể dựa vào `200`/`401`, nhưng để đánh giá đúng principal/tenant, nên có verification endpoint cụ thể khi cần.

**Không ghi client secret hoặc refresh token trực tiếp vào automation YAML được commit.** Dùng CI secrets/environment variable substitutions theo tính năng ZAP/runner đã xác minh và giới hạn scope của tài khoản test.

### 15.2. Phân biệt Authentication Method với Session Management

- **OAuth2/Bearer login:** cách nhận access token.
- **Header Based Session Management:** gửi Bearer token trên request.
- **Verification:** phát hiện 401/token invalid và quyết định re-login.
- **Application authorization:** user A/B có quyền đối với object hay không.

Một phần cấu hình đúng không tự chứng minh các phần còn lại đúng.

## 16. Hai người dùng A/B: xác thực đúng chưa đủ để kiểm thử phân quyền

Để đánh giá BOLA/IDOR, cần biết **đối tượng thuộc ai**.

```text
Tenant Alpha: user-A, order A-101, project PA-01, task TA-01
Tenant Beta:  user-B, order B-201, project PB-01, task TB-01

A -> GET order A-101   expect own data (positive control)
B -> GET order A-101   expect no data from A (negative control)
B -> GET order B-201   expect own data (positive control)
Guest -> GET order A-101 expect unauthenticated denial
```

### 16.1. Phân tích một response `403`

Nếu B truy cập A-101 và nhận 403, có thể policy đúng. Nhưng phải kiểm tra:

- B có thật sự logged in và `/me` trả `user-B` không?
- ID A-101 có tồn tại và A đọc được không?
- Request đi tới đúng backend handler hay bị WAF chặn tất cả?
- Response không rò dữ liệu qua body, headers hoặc async jobs?
- Policy dự kiến 403 hay 404 để không lộ object existence?

### 16.2. Vấn đề “relogin thành tài khoản khác”

Khi ZAP session/user context dùng chung header hoặc một script đặt token toàn cục, request gắn nhãn user B có thể thực sự dùng token A. Khi đó một phép thử B→A trả 200 **chưa đủ để kết luận BOLA**. Cần xác minh effective principal từ `/me` hoặc backend auth logs **ngay sát thời điểm request**.

## 17. Mất phiên không chỉ ảnh hưởng alerts, mà làm sai mẫu số coverage

Giả sử:

```text
Expected protected operation-role cases: 60
Requests sent: 60
Server returned:
  20 x 200 JSON from intended backend, correct role
  10 x expected 403/404 with valid wrong-owner identity
  25 x 401 due expired token on requests expected 200
   5 x 200 HTML login fallback

Eligible verified cases: 30 / 60 = 50%.
Missing/invalid: 30 / 60 = 50%.
```

Ở đây, 10 denied cases được tính vì có **valid authenticated negative control và policy evidence**. 25 expired-token 401 và 5 HTML fallbacks **không đủ** để tính coverage business logic. Tỷ lệ là ví dụ theo **case inventory**, không phải metric ZAP mặc định.

### 17.1. Cách xử lý đúng

1. Đánh dấu các case thiếu là `AUTH_NOT_READY`.
2. Sửa verification/refresh/session propagation.
3. Chạy lại **chỉ các case bị thiếu** trên fixture mới hoặc idempotent state.
4. Ghi run ID/commit/role/endpoint và cleanup.
5. Không gộp kết quả trước/sau nếu build/tenant fixtures đã đổi mà không đối chiếu.

## 18. Authentication Statistics: dựa vào metrics thay vì cảm giác

ZAP Authentication Statistics add-on có các thống kê liên quan state theo Context/component, chẳng hạn:

- `stats.auth.component.state.loggedin`
- `stats.auth.component.state.loggedout`
- `stats.auth.component.state.unknown`
- `stats.auth.component.state.noindicator`
- `stats.auth.component.state.loggedinandout`

Các statistic keys và component có thể thay đổi theo add-on/version; kiểm tra inventory và docs đang dùng. Những thống kê này hữu ích để phát hiện:

- Nhiều response không được phân loại login/logout.
- Bất thường sau TTL của token.
- Không có logged-in indicator trong Context.
- Một scan “authenticated” nhưng phần lớn traffic logged out.

### 18.1. Không dùng counter như bằng chứng duy nhất

`loggedin` counter tăng không bảo đảm user đúng role/tenant. Cần kết hợp:

- Verification endpoint trả principal.
- Expected path/method in observed requests.
- HTTP status, content type và response shape.
- Backend trace/test-run correlation.
- Test fixture owner và state.

## 19. Runbook điều tra mất phiên theo thứ tự

```mermaid
flowchart TD
    A["Observed 401/302/login HTML or auth unknown"] --> B{"Target/scope đúng?"}
    B -- "Không" --> C["Fix Context, proxy, base URL"]
    B -- "Có" --> D{"Pre-scan /me của user A/B hợp lệ?"}
    D -- "Không" --> E["Fix login/session/token/IdP"]
    D -- "Có" --> F{"Logged-in verification hoạt động?"}
    F -- "Không" --> G["Fix indicators / poll URL"]
    F -- "Có" --> H{"Request mất phiên sau TTL?"}
    H -- "Có" --> I["Check token refresh/relogin/rotation"]
    H -- "Không" --> J["Check CSRF/WAF/role/clock/network"]
    E --> K["Retest login control"]
    G --> K
    I --> K
    J --> K
    K --> L{"Correct principal + backend reached?"}
    L -- "Không" --> M["AUTH_NOT_READY, keep gate"]
    L -- "Có" --> N["Retry missing case and update coverage"]
```

### 19.1. Gói bằng chứng chẩn đoán

- Timestamp và run ID.
- ZAP core/add-on versions và Context ID.
- Test user alias (không ghi password/token).
- Path/method, expected vs actual.
- Redacted request/response status, Content-Type, Location, auth headers được che.
- `/me` check và auth stats quanh thời điểm lỗi.
- Gateway/WAF/backend trace.
- Build digest và môi trường.
- Quyết định nguyên nhân gốc, bản sửa và test sau sửa.

## 20. Khi nào crawl đủ nhưng active scan vẫn không đủ?

Một operation đã **được discover và gửi request** chưa chắc được active scan hợp lệ:

- Rule policy không bật cho loại input/risk.
- Active scan job bị disabled hoặc timeout.
- Context user bị mất auth khi gửi mutated request.
- Endpoint trả HTML login thay vì business response.
- Parameter không được nhận diện (nested JSON/GraphQL/file).
- Route chỉ mở sau business precondition.
- WAF/rate-limit chặn payload trước backend.
- Active scan bị ngắt vì điều kiện an toàn (rate/CPU/side effects).
- Một số request có state mutation nên **không được phép active scan**.
- Add-on không hỗ trợ scanner phù hợp hoặc phiên bản khác.
- Áp threshold quá cao khiến alert ít đi mà không tăng detection.

### 20.1. Bốn nhãn khác nhau

```text
DISCOVERED_ONLY
REQUESTED_WITH_VALID_AUTH
ACTIVE_RULES_EXECUTED_WITHIN_ALLOWED_SCOPE
VERIFIED_SECURITY_TEST_RESULT
```

**Không gộp bốn trạng thái này thành TESTED chỉ vì endpoint xuất hiện trong Sites Tree.**

## 21. Passive Scan: quét traffic đã thấy, không tự tạo coverage

Theo ZAP, **Passive Scanner** quan sát các request/response đã đi qua ZAP và không sửa traffic. Nó hữu ích để xem response headers, cookies và lộ thông tin trong những response đã có. Nhưng:

- Không thể đánh giá response của một route chưa được gửi.
- Một request tới `/login` không đại diện cho route `/orders`.
- Một response `401` không cung cấp business data cần xem.
- Passive Scan chạy bất đồng bộ; report có thể được sinh trước khi hàng đợi xong.
- Cấu hình `scanOnlyInScope` ảnh hưởng request nào được xét.
- Passive rules/add-on version ảnh hưởng loại alert có thể phát sinh.

### 21.1. Chờ hàng đợi passive scan

Automation Framework có job `passiveScan-wait` để đợi queue; tài liệu đề nghị chạy **sau** spider/import/requestor. Nếu gửi thêm traffic sau job đó, queue có thể lại có việc. Vì vậy:

```text
discover/import and send safe traffic
 -> passiveScan-wait
 -> evaluate alerts + coverage
 -> generate reports
 -> exitStatus / trusted policy gate
```

Một report sinh khi queue còn nhiều messages phải ghi `PASSIVE_SCAN_INCOMPLETE` hoặc xử lý lại theo policy, không coi là full passive assessment.

## 22. Active Scan: quyền hạn và side effects quan trọng hơn coverage

**Active Scan** chủ động gửi request kiểm thử và có thể thay đổi dữ liệu. Chỉ thực hiện với target được cho phép, fixtures/cleanup, giới hạn tải và time window.

| Kiểm soát | Ví dụ |
|---|---|
| Allowlist | Chỉ `https://staging.example.test/api/v1/fixtures/*`. |
| Denylist | Không scan charge payment, delete-all, send bulk email. |
| User | Test user riêng, quyền thấp nhất cần. |
| Rate | Delay/threads phù hợp ngân sách target. |
| Duration | `maxScanDurationInMins`, job timeout. |
| Scanner rules | Chính sách rule đã review, không bật rule có destructive payload nếu không được phép. |
| Observation | WAF/gateway/backend logs và emergency stop. |
| Cleanup | Reset fixture state sau test. |
| Evidence | Những requests nào thực sự tới backend và vẫn logged-in. |

**Thêm scope để “tăng coverage” có thể vi phạm ủy quyền hoặc gây thiệt hại.** Nếu thiếu quyền test, ghi coverage gap và xin phê duyệt/thiết kế sandbox, không tự mở rộng.

## 23. Đọc đúng một ZAP Alert trước khi gọi là lỗ hổng

Theo ZAP, mỗi alert liên kết với một request và có các trường như:

| Trường | Ví dụ | Cách sử dụng |
|---|---|---|
| `Name / Plugin ID / Alert Reference` | Cookie flag issue / ID minh họa | Xác định rule/add-on version. |
| `Risk` | Info/Low/Medium/High | Mức độ nghiêm trọng do rule hoặc reviewer ghi. |
| `Confidence` | Low/Medium/High; có thể gán FP/Confirmed | Mức tin tưởng, **khác Risk**. |
| `URL / Method` | `GET /preferences` | Đúng origin/path/method không? |
| `Parameter` | `theme` | Đối tượng rule đánh giá. |
| `Attack` | Input value được gửi khi active scan | Không phải bằng chứng kết quả riêng. |
| `Evidence` | Header/body snippet | Kiểm tra response có thực sự chứa vấn đề. |
| `History Ref` | Một HTTP message cụ thể | Mở request/response đầy đủ đã redact. |
| `CWE / Reference / Solution` | Tài liệu risk và remediation | Hiểu ý nghĩa rule, không copy fix máy móc. |

### 23.1. Risk khác Confidence

- **Risk High, Confidence Low:** impact giả định cao nhưng bằng chứng chưa chắc.
- **Risk Medium, Confidence High:** tín hiệu tin cậy nhưng impact được chấm thấp hơn.
- **Confidence False Positive:** reviewer/filter xác định không phải vulnerability trong instance cụ thể.
- **Confidence Confirmed:** có xác minh, nhưng vẫn phải ghi bối cảnh ảnh hưởng/rủi ro.

ZAP không tự sinh alerts với Confidence `False Positive` hoặc `Confirmed`; đây là mức có thể được người dùng hoặc filter chỉnh. Không xem `High Risk` là “đã exploit thành công”.

## 24. Quy trình xác minh cảnh báo sai (false positive)

Một cảnh báo **FP** là tín hiệu của rule không phản ánh lỗ hổng trong **ngữ cảnh cụ thể**. Phân biệt FP với “issue thật nhưng chưa thể sửa”.

### 24.1. Quy trình 8 bước

1. Ghi alert ID, rule/add-on version, URL/method/parameter, risk/confidence.
2. Mở HTTP request và **response nguyên thủy**; xác minh target/role/version.
3. Đọc docs chính thức của scan rule, preconditions và case ngoại lệ.
4. Tái hiện **trên lab/staging được phép** bằng input an toàn, không ném payload phá hoại.
5. Kiểm tra proxy/gateway/cache/WAF/Content-Type đã biến đổi response chưa.
6. So sánh negative/positive control để xác minh policy thực.
7. Phân loại: `TRUE_POSITIVE`, `FALSE_POSITIVE`, `RISK_ACCEPTED` hoặc `NEEDS_MORE_EVIDENCE`.
8. Ghi decision, reviewer, evidence đã redact và test hồi quy; chỉ filter chính xác instance khi có phê duyệt.

**Không gắn FP chỉ vì không tái hiện trong một môi trường khác**. Có thể do build, session, role, WAF hoặc request khác nhau.

## 25. Ví dụ FP: cookie giao diện và cookie phiên

Một response giả định:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: ui-theme=dark; Secure; SameSite=Lax; Path=/
Set-Cookie: __Host-session=<redacted>; Secure; HttpOnly; SameSite=Lax; Path=/
```

ZAP báo “Cookie Without HttpOnly” cho `ui-theme`.

### 25.1. Phân tích

- `ui-theme` chỉ lưu lựa chọn dark/light và frontend có thể cần đọc bằng JavaScript.
- Cookie `__Host-session` dùng cho đăng nhập đã có `HttpOnly`.
- Nếu `ui-theme` không chứa token/PII/chức năng bảo mật và policy cho phép, reviewer có thể coi alert đó là **không áp dụng như lỗ hổng bảo mật** trong instance này.
- Nhưng **không suppress mọi cookie của host**, vì session cookie mới có thể thực sự thiếu flag.
- Nếu một thời điểm `ui-theme` bị tái sử dụng lưu session ID, quyết định FP cũ không còn hợp lệ.

### 25.2. Bằng chứng cần ghi

```yaml
# Triage record minh họa, không phải ZAP native schema.
finding:
  tool: ZAP
  rule: "Cookie Without HttpOnly Flag"
  url: "https://staging.example.test/preferences"
  cookie: "ui-theme"
  classification: "FALSE_POSITIVE_REVIEWED"
  rationale: "non-sensitive UI preference; read by JS"
  session_cookie_separate: true
  reviewer: "security-reviewer"
  evidence_ref: "redacted-http-headers-017"
  recheck_if: ["cookie purpose changes", "session flow changes"]
```

## 26. Ví dụ cảnh báo cần xem ngữ cảnh: CSP và Content-Type

Một rule báo `Content Security Policy Header Not Set` trên:

- `GET /login` trả **HTML document**, có user input và scripts.
- `GET /api/orders` trả **JSON**, không render thành HTML theo contract.
- `GET /static/app.js` trả JavaScript asset qua CDN khác.

Không nên mặc định cả ba instance có impact giống nhau; cũng không nên tuyên bố “CSP không quan trọng” cho toàn host. Xác minh:

1. Content-Type thực và `X-Content-Type-Options`/sniffing behavior.
2. Response là top-level document hay subresource/API?
3. Browser có render/untrusted script từ response không?
4. Header được gateway/CDN inject hay bị route bypass?
5. Rule scope/path/scan policy có đúng?
6. Cảnh báo áp dụng security policy của tổ chức thế nào?

Kết quả có thể là **true issue trên HTML**, còn JSON cần thẩm định tác động cụ thể. **Đừng dùng ngoại lệ JSON để vô hiệu hóa CSP finding của login page.**

## 27. Vì sao không xác minh được XSS bằng một response là chưa đủ?

Ví dụ một alert phản chiếu dữ liệu vào JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"query":"<redacted-test-marker>"}
```

Phản chiếu string vào JSON chưa chắc là browser-executable XSS; cần xem:

- JSON có được parse an toàn hay được chèn vào DOM qua `innerHTML`?
- Content-Type có đúng, browser sniffing có khả năng đổi cách xử lý không?
- Response được tải dưới top-level navigation hay XHR/fetch?
- Có HTML template/DOM sink ở client không?
- Có CSP/sanitizer và framework escaping không?
- Request/response có thuộc authenticated business flow hợp lệ không?

ZAP DAST phát hiện signal ở runtime, nhưng **SAST Semgrep/CodeQL** có thể giúp kiểm tra data flow trong frontend/backend để bổ trợ. Không dùng một dấu hiệu thiếu khai thác trong một browser làm FP vĩnh viễn; và không dùng một reflected string để khẳng định XSS đã được xác minh.

## 28. False negative do không thấy mã/route khác false positive

| Trường hợp | Diễn giải |
|---|---|
| ZAP alert trên cookie UI không nhạy | Có thể FP sau khi triage. |
| Không có alert vì token hết hạn sau 10 phút | **False negative risk do AUTH_NOT_READY**, không phải app an toàn. |
| Không có alert vì OpenAPI spec bỏ route mới | **Coverage gap**. |
| Không có alert vì active rule bị disable | **Rule coverage gap**. |
| Không có alert vì scanner bị WAF chặn trước backend | **Limited runtime evidence**. |
| Không có alert dù test fixture known vulnerable đã tới sink | Cần xem **rule FN/threshold/config**. |
| Alert thật nhưng business quyết định chưa sửa | **Risk acceptance**, không phải FP. |

### 28.1. Precision và recall chỉ đo được khi có nhãn

\[
Precision=\frac{TP}{TP+FP}
\qquad
Recall=\frac{TP}{TP+FN}
\]

Chỉ tính trên **test corpus có ground truth và coverage thực**. Nếu không biết số lỗ hổng bị bỏ qua, không thể tự tạo recall từ “alerts=0”. Với DAST, phải báo rõ **môi trường, auth state, input types và scanner policy** được dùng.

## 29. Cấu hình Alert Filters đúng phạm vi

ZAP có **Alert Filters** để điều chỉnh Risk/đánh dấu False Positive cho alerts phù hợp. Theo tài liệu, có Context filters và Global filters; Automation Framework hỗ trợ job `alertFilter` với các điều kiện như:

- `ruleId`, `context`.
- `url` hoặc `urlRegex`.
- `parameter`, `attack`, `evidence`.
- `methods`.
- `newRisk` có thể nhận giá trị `False Positive` theo schema add-on.

### 29.1. Phản mẫu nguy hiểm

```yaml
# PHẢN MẪU KHÔNG ĐƯỢC ÁP DỤNG:
jobs:
  - type: alertFilter
    alertFilters:
      - ruleId: "<all-header-rules>"    # Không phải ruleId hợp lệ
        newRisk: False Positive
        # Không có URL/context/parameter scope.
```

Không suppress hàng loạt toàn host chỉ vì một rule có FP ở một cookie/endpoint.

### 29.2. Mẫu scope hẹp, vẫn cần review

```yaml
# Fragment minh họa cho một rule ID phải thay bằng rule ID thật.
# Chưa chạy/cấp phép: kiểm tra ID và semantics theo add-on version.
jobs:
  - type: alertFilter
    alertFilters:
      - ruleId: "<specific-rule-id>"
        newRisk: "False Positive"
        context: "orders-staging"
        url: "https://staging.example.test/preferences"
        parameter: "ui-theme"
        methods: ["GET"]
```

Không phải rule nào cũng điền `parameter` theo cookie name, và `url` có thể khác trong thực tế. **Test filter trên alert thật** và đối chiếu `History Ref`; nếu không match chính xác, không ép scanner phải sinh FP. Quyết định triage phải có audit/owner; config đã review không được sửa từ untrusted PR.

### 29.3. Thứ tự jobs quan trọng

Alert filters thường áp cho **alerts được tạo sau khi filter được cấu hình**. Vì vậy trong Automation Framework, đặt `alertFilter` **trước** passive/active scanning nếu mục tiêu là tác động lên alerts mới. Đặt sau rồi tưởng các alert cũ biến mất là lỗi vận hành.

## 30. Runbook triage FP/TP theo decision tree

```mermaid
flowchart TD
    A["ZAP alert raised"] --> B{"Request thuộc scope & correct build?"}
    B -- "Không" --> X["Fix scope/retest; do not classify vulnerability"]
    B -- "Có" --> C{"Request actually reached intended handler?"}
    C -- "Không" --> Y["Fix auth/WAF/network/coverage"]
    C -- "Có" --> D["Read Risk, Confidence, Evidence, Rule docs"]
    D --> E{"Can verify in safe staging fixture?"}
    E -- "Không" --> F["NEEDS_MORE_EVIDENCE"]
    E -- "Có" --> G{"Security property violated?"}
    G -- "Có" --> H["TRUE_POSITIVE -> fix/retest"]
    G -- "Không" --> I["FALSE_POSITIVE -> narrow filter + audit"]
    H --> J["Regression test and CI gate"]
    I --> J
```

### 30.1. Không đổi TP thành FP để vượt gate

Một verified authorization bypass vẫn là vấn đề dù WAF tạm giảm khả năng khai thác. Nếu cần release trước khi sửa, dùng **time-bound risk acceptance** có approval và mitigation theo chính sách riêng, không dùng ZAP filter làm mất dấu finding thật.

## 31. Automation Framework: thiết kế sequence để không có report trống

ZAP Automation Framework nhận kế hoạch YAML và chạy jobs **từ trên xuống**. Một thứ tự thường có ý nghĩa:

```text
1. Load scoped context + users + auth session/verification
2. Validate environment and safe test data
3. Import OpenAPI / crawl approved routes
4. Perform authenticated requestor smoke tests
5. Wait for passive scan queue
6. (Optional) approved active scan only on safe subset
7. Wait for any remaining passive work
8. Assert coverage / auth stats / job tests
9. Generate redacted report
10. exitStatus + trusted external quality gate
```

**Quan trọng:** các job/CLI ZAP có thể báo warning/error theo cấu hình, nhưng **một exit code 0 không chứng minh operation-role-state coverage**. Cần tests và inventory evaluator độc lập.

### 31.1. Cách chạy plan

```bash
# Ví dụ khi ZAP đã được cài và môi trường lab được phê duyệt.
# Không chạy trên production hoặc host ngoài allowlist.
./zap.sh -cmd -autorun ./zap-plan.yaml
```

Thay launcher theo image/OS; `-cmd` là chạy không hiển thị GUI, `-autorun` thực thi plan. Cần pin core/add-on versions; không tải image latest tùy ý cho CI blocking gate.

## 32. Ví dụ Automation Framework cho passive scan có kiểm soát

Ví dụ tối giản dưới đây **chỉ dùng request an toàn để minh họa cấu trúc**, không có tài khoản login và không active scan. Host `staging.example.test` là tên minh họa; muốn chạy phải thay bằng môi trường được phép và cài add-ons tương ứng.

```yaml
env:
  contexts:
    - name: "orders-staging"
      urls:
        - "https://staging.example.test"
      includePaths:
        - "https://staging\\.example\\.test/api/v1/.*"
      excludePaths:
        - "https://staging\\.example\\.test/api/v1/payments/charge.*"
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: requestor
    requests:
      - name: "Public health baseline"
        url: "https://staging.example.test/api/v1/health"
        method: "GET"
        responseCode: 200
    tests:
      - name: "Health API JSON not login HTML"
        type: url
        url: "https://staging.example.test/api/v1/health"
        responseBodyRegex: '"status"'
        onFail: error

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: exitStatus
    parameters:
      errorLevel: High
      warnLevel: Medium
```

### 32.1. Điều ví dụ làm được

- Xác định một Context hẹp cho host/path.
- Gửi một GET health được định nghĩa.
- Đưa response vào hàng đợi passive scanner.
- Chờ passive scanner hoàn tất trong ngân sách thời gian.
- Có một URL test để phân biệt response JSON với HTML login fallback.
- Thiết lập exit status theo mức alert trong kế hoạch.

### 32.2. Điều ví dụ **không** làm được

- Không cấu hình authenticated user A/B.
- Không kiểm thử protected operations, BOLA, GraphQL hoặc SPA.
- Không đảm bảo tất cả JSON endpoints có trong history.
- Không xác minh response đã tới backend expected service.
- Không kiểm soát trọn các side effects nếu sau này thêm jobs.
- Không thay thế regression corpus, coverage ledger hoặc chính sách release.
- Không thay thế việc kiểm tra automation YAML/add-on versions bằng `-autocheck`/validation thích hợp theo bản ZAP.

**Tránh dùng exit status alert threshold làm điều kiện duy nhất cho “DAST done”.** Error từ scanner, missing coverage và auth failure cần được xử lý riêng.

## 33. OpenAPI import trong plan: kiểm soát target URL

Một fragment minh họa:

```yaml
jobs:
  - type: openapi
    parameters:
      apiFile: "./contracts/orders-openapi.yaml"
      targetUrl: "https://staging.example.test"
      context: "orders-staging"
      maxMessages: 50
```

Tên file/host và maxMessages chỉ là giả định; **nếu file spec có sẵn** cần pin đúng build, và `targetUrl` phải là môi trường được phê duyệt. Theo docs, `maxMessages` là **soft limit** do redirect có thể tăng tổng; không dùng nó như chốt an toàn duy nhất. Import không bao đảm từng method được gửi với user và dữ liệu đúng.

### 33.1. Những điểm cần verify sau import

- `servers` target được override đúng.
- Base path version `/api/v1` không bị nhân đôi.
- Path params có fixture IDs.
- Request bodies hợp lệ và không gây side effect ngoài phạm vi.
- User context/credentials được gắn nếu có auth.
- Unexpected redirects không mang token ra host khác.
- HTTP History có những methods/response types mong đợi.

## 34. Requestor job và URL tests: bước đệm cho health checks

ZAP Automation Framework hỗ trợ `requestor` gửi HTTP request đã định nghĩa với `responseCode` mong đợi. Ngoài ra **Job Tests** có thể so các pattern trên URL/request/response, hoặc kiểm tra thống kê.

### 34.1. Kỳ vọng không nên quá yếu

```yaml
# Fragment minh họa trên API không nhạy, đã có tài khoản test.
- type: requestor
  parameters:
    user: "user-A"
  requests:
    - name: "A reads own fixture"
      url: "https://staging.example.test/api/v1/orders/A-101"
      method: "GET"
      responseCode: 200
  tests:
    - name: "Expected owner present"
      type: url
      url: "https://staging.example.test/api/v1/orders/A-101"
      responseBodyRegex: '"owner":"user-A"'
      onFail: error
```

Đây là **fragment**, không phải standalone plan. `user-A` phải được định nghĩa trong Context và xác thực đã được kiểm chứng; JSON thực tế có thể có whitespace/field formatting khác nên regex cần điều chỉnh. Dù test match, vẫn phải biết upstream/backend đã trả dữ liệu của đúng fixture.

### 34.2. Negative authorization cases

Requestor tests có thể hỗ trợ một phần kiểm tra status/response nhưng **không thay thế integration test assertions có owner readback và backend identity**. Với B→A, chỉ thấy 403 không đủ nếu user B đã bị logout. Cần positive B→B, negative B→A, token/tenant verification và log tương quan.

## 35. Job Tests và exitStatus: các “cửa ngõ” cần hiểu

Theo tài liệu Automation Framework:

- **URL presence tests:** kiểm tra URL và regex request/response.
- **Stats tests:** kiểm tra các thống kê ZAP.
- **Alert tests:** kiểm tra loại alert có/không.
- **Monitor tests:** dừng hoặc kiểm soát jobs dựa trên statistics.

Job `exitStatus` có `warnLevel`/`errorLevel` và các mã thoát cấu hình được. Khi chạy với `-cmd -autorun`, docs mô tả mặc định error → 1, warning → 2, OK → 0 trong cấu hình tương ứng.

### 35.1. Phân biệt scan status với coverage status

| Tín hiệu | Có thể kết luận |
|---|---|
| `exitStatus=0` | Plan không báo lỗi/warning theo cấu hình. |
| `alerts High=0` | Không có High alerts trong traffic/rules đã xử lý. |
| `passiveScan-wait` xong | Queue hiện tại đã được xử lý (nếu job hoàn tất). |
| `stats loggedin > 0` | Có một số message được đánh dấu authenticated. |
| `/me` trả đúng A ngay trước test | Phiên A có thể hợp lệ tại thời điểm probe. |
| Coverage ledger đạt + auth smoke + assertions | Có bằng chứng các case bắt buộc đã kiểm thử. |

**Không dòng nào đơn lẻ chứng minh full coverage.** Kết hợp các thông tin, không thay thế lẫn nhau.

## 36. CI/CD: health gate phải đi trước finding gate

Một flow đề xuất:

```mermaid
flowchart TD
    A["Approved build and staging target"] --> B["Context/scope allowlist validation"]
    B --> C["Authentication smoke for A/B"]
    C --> D{"Correct principal + response type?"}
    D -- "Không" --> X["BLOCK_AUTH_NOT_READY"]
    D -- "Có" --> E["ZAP safe jobs / passive active as approved"]
    E --> F{"Scanner and jobs completed?"}
    F -- "Không" --> Y["BLOCK_SCAN_ERROR"]
    F -- "Có" --> G["Evaluate expected operation-role coverage"]
    G --> H{"Coverage obligations met?"}
    H -- "Không" --> Z["BLOCK_REQUIRED_COVERAGE_MISSING"]
    H -- "Có" --> I["Triage alerts + risk policy"]
    I --> J{"Unwaived verified blockers?"}
    J -- "Có" --> K["BLOCK_VERIFIED_FINDINGS"]
    J -- "Không" --> L["PASS_WITHIN_VERIFIED_SCOPE"]
```

### 36.1. Vì sao không đặt `continue-on-error: true` cho DAST gate?

Cấu hình bỏ qua exit status có thể khiến ZAP không chạy, auth test lỗi, passive queue chưa xử lý nhưng pipeline vẫn xanh. Nếu muốn thu thập report dù scan fail, hãy tách **collect artifacts** và **trusted evaluator**; raw exit status, health và coverage phải được giữ nguyên, không chuyển thành zero findings.

## 37. Mẫu hồ sơ kết quả có thể đọc bằng máy

```yaml
# Schema báo cáo NỘI BỘ minh họa; không phải output ZAP chuẩn.
dast_run:
  run_id: "DAST-ZAP-010"
  build_digest: "<approved-staging-build>"
  target: "https://staging.example.test"
  scope_review: "PASS"
  zap:
    core_version: "<captured-from-run>"
    addons_digest: "<approved-inventory-id>"
    automation_status: "COMPLETED"
    passive_queue: "DRAINED"
  authentication:
    user_A: "VERIFIED_AT_TEST_TIME"
    user_B: "VERIFIED_AT_TEST_TIME"
    expired_session_cases: 0
  coverage:
    expected_cases: 50
    verified_cases: 41
    missing_cases: 9
    state: "REQUIRED_COVERAGE_MISSING"
  findings:
    verified_blocking: 0
    triage_pending: 2
    false_positive_reviewed: 1
  decision: "BLOCK_REQUIRED_COVERAGE_MISSING"
  owner: "team-appsec"
  evidence_link: "<restricted-artifact>"
```

Dù `verified_blocking: 0`, decision vẫn phải **BLOCK** nếu còn 9 cases bắt buộc chưa đủ evidence. Những con số này là dữ liệu bài tập, không phải kết quả thực tế.

## 38. Bảo mật artifacts và logs khi debug ZAP

HTTP History, ZAP session, HAR, authenticated requests và HTML reports có thể chứa:

- Access/refresh token, cookie, CSRF token.
- Thông tin cá nhân, email, địa chỉ hoặc dữ liệu test gần dữ liệu thật.
- Authorization headers và internal endpoints.
- Request bodies, file upload contents và IDs.
- WAF/server trace IDs và metadata hạ tầng.
- Session management scripts, credential placeholders hoặc secret references.

### 38.1. Quy tắc lưu giữ

1. Ưu tiên dữ liệu giả và tài khoản test.
2. Redact headers/cookies/password trước khi đính report.
3. Artifact ACL theo nhóm có quyền; retention ngắn.
4. Không commit raw ZAP session/HAR vào Git.
5. Không paste payload có token vào issue công khai.
6. Không bật debug verbose cho CI production nếu có nguy cơ lộ secret.
7. Tách credentials users A/B, reset/revoke sau test.
8. Dùng đường link và case ID thay vì sao chép response chứa dữ liệu nhạy.

**Sửa scanner auth bằng cách tăng log verbosity quá mức có thể biến lỗi vận hành thành sự cố lộ dữ liệu.**

## 39. Chẩn đoán lỗi proxy, gateway và WAF

Một response không tới ứng dụng có thể do:

| Triệu chứng | Khả năng | Bằng chứng nên xem |
|---|---|---|
| TLS handshake fail | CA/cert/proxy mismatch. | Cert chain/SNI/proxy config, không tắt TLS. |
| Request không hiện trong backend logs | Gateway/WAF/route mismatch. | Edge traces và X-Request-ID. |
| 403 ngay ở edge | WAF/role/gateway policy. | WAF rule ID, principal, upstream flag. |
| 429 tăng mạnh | Throttle/rate limit. | Gateway counters, Retry-After. |
| 200 HTML SPA cho API | Catch-all route/redirect. | Content-Type, response body, gateway route. |
| Host lạ trong redirect | IdP/SSO/untrusted redirect. | Location chain và authorization scope. |
| ZAP sees only localhost | Browser proxy not configured. | Proxy settings, PAC/no_proxy, requests in History. |
| WebSocket missing | Add-on/protocol/client discovery gap. | Actual WS handshake/messages, supported scanner. |

### 39.1. Không coi WAF 403 là “đã xác minh SQLi không thể xảy ra”

WAF có thể là **compensating control** có giá trị, nhưng nó chỉ chứng minh yêu cầu thử đó bị chặn ở edge. Chưa chứng minh backend sink đã được sửa hoặc path khác không bypass WAF. Kết hợp SAST CodeQL/Semgrep và kiểm thử runtime trong sandbox theo risk policy.

## 40. Case study 1 — 70% requests bị 401 sau 15 phút

### 40.1. Bối cảnh

ZAP Automation Framework có user A, đọc OpenAPI 40 operations. Token A sống 15 phút; scan cần 35 phút. Sau 15 phút, `401` chiếm 70% traffic. Report không có High.

### 40.2. Cách điều tra đúng

1. So thời gian login/expiry với timeline ZAP.
2. Trước/giữa scan, probe `/me` để xác minh A.
3. Kiểm tra Verification Strategy có logged-out indicator hay poll URL chưa.
4. Kiểm tra Session Management có gửi/đổi token sau re-login không.
5. Xem refresh token rotation và IdP audit.
6. Khởi chạy lại trong sandbox với session test hợp lệ, hoặc chia scan thành cửa sổ đủ ngắn.
7. Đối chiếu expected operations được kiểm tra trước/sau.
8. Giữ findings cũ có bằng chứng nhưng đánh dấu **coverage còn thiếu**.
9. Cập nhật CI gate không PASS khi auth probe fail.

### 40.3. Kết luận

Không phải “DAST đã pass với 0 High”; phải báo **AUTH_NOT_READY + REQUIRED_COVERAGE_MISSING** cho phần sau token expiry. Nếu không thể refresh do hạn chế IdP, lên kế hoạch test thay thế có owner thay vì suppress error.

## 41. Case study 2 — SPA có 200 nhưng chỉ thấy trang đăng nhập

Một browser crawler ghé `/orders`, server trả `200 text/html` với SPA shell; JS request đến `/api/v1/orders` bị `302` về `/login`. ZAP Sites Tree có hai paths, nên nhóm nghĩ đã khám phá Orders.

**Chẩn đoán:**

- Kiểm tra HTTP History từng request API, không chỉ pages.
- Theo dõi redirect chain và cookie/session.
- Probe `/api/v1/me` để xác minh user A.
- Kiểm tra client-side navigation/Browser-based Auth và CSRF.
- Sử dụng Client Spider có tài khoản test đúng, nếu phù hợp version và được phép.
- Nếu browser không đi qua ZAP proxy, sửa network/CA và kiểm tra traffic.
- Đưa API endpoint vào coverage chỉ khi nó trả expected JSON/denial đúng policy.

Không tự động đổi `302` thành PASS vì “đã thấy login page”.

## 42. Case study 3 — báo FP cookie nhưng có vấn đề session thật

Báo cáo có:

```text
Alert 1: ui-theme cookie without HttpOnly
Alert 2: session cookie missing Secure flag on a legacy HTTP path
```

Reviewer chứng minh cookie `ui-theme` không nhạy và JS cần đọc, nhưng `session` là token đăng nhập thật có nguy cơ bị gửi qua HTTP.

**Quyết định đúng:**

- Alert 1 có thể là FP/policy exception có scope cụ thể sau review.
- Alert 2 là finding cần sửa theo risk/context, không kế thừa FP của Alert 1.
- Không dùng Global Alert Filter cho mọi cookie flags.
- Kiểm tra `Set-Cookie` trên public origin và reverse proxy, không chỉ app server.
- Sau remediation, test HTTP→HTTPS redirect/secure cookie và session flows trong staging.
- Giữ coverage/scan health độc lập.

## 43. Case study 4 — OpenAPI 60 routes, ZAP chỉ thấy 25

Giả sử OpenAPI có 60 method×path, sau import ZAP Sites Tree có 58 templates, nhưng History chỉ ghi nhận 25 valid API responses. 18 còn lại bị 404 vì path IDs không tồn tại và 15 thiếu vì flow chưa có authentication.

### 43.1. Câu hỏi cần trả lời

1. Spec khớp build hiện tại không?
2. `targetUrl` trỏ staging đúng chưa?
3. Path IDs có fixture có thật chưa?
4. 404 là expected negative test hay input sai?
5. Có những operation stateful cần tạo resource trước không?
6. Phép thử nào được phép active, phép thử nào chỉ dùng test thay thế?
7. Auth context có reset giữa roles không?
8. Missing routes có nằm ngoài Context regex không?

### 43.2. Kết luận

Không báo 58/60 tested. Chỉ báo **25 valid observed operations** cộng danh sách gaps 35 cases với lý do, owner và remediation. Sau khi sửa fixtures/auth, chạy lại subset có kiểm soát.

## 44. Bài thực hành A — phân loại triệu chứng

| ID | Hiện tượng | Hãy phân loại |
|---|---|---|
| A01 | User A đọc A-101 thành công, B đọc A-101 bị 403 với principal B hợp lệ. | Positive/negative control đúng theo policy. |
| A02 | User A đọc A-101 nhưng `/me` cùng phiên trả 401. | Mất phiên / auth health failure. |
| A03 | API trả `200` và HTML login fallback. | Không xác minh business route. |
| A04 | Cookie `ui-theme` thiếu HttpOnly, chỉ lưu UI preference. | Có thể FP sau review. |
| A05 | Admin route không có trong OpenAPI/spec. | Inventory/discovery gap. |
| A06 | ZAP báo High trên route mà WAF chặn trước backend. | Cần xác minh impact/risk; không tự FP. |
| A07 | Passive scan queue chưa xong nhưng report được xuất. | Scan incomplete. |
| A08 | Request body bị ZAP mutate dẫn tới charge sandbox giả nhưng cleanup fail. | Side-effect/safety incident. |
| A09 | Alert thật về session flag nhưng developer gọi FP vì deadline. | Không phải FP; remediation hoặc risk acceptance. |
| A10 | Cùng một rule bị lọc toàn domain vì FP trên một param. | Overbroad suppression, cần thu hẹp. |

### 44.1. Đáp án định hướng

A01 là coverage evidence cho denial nếu policy/fixture đúng. A02/A03 là auth health/coverage gap. A04 cần chứng cứ trước FP. A05 là thiếu discovery. A06 cần backend/WAF/SAST correlation. A07 là passive queue incomplete. A08 phải dừng/cleanup theo kế hoạch và xem xét sự cố. A09 là risk finding thật. A10 là lỗi quản trị filters.

## 45. Bài thực hành B — lập runbook mất phiên

### Đề bài

Một scan có 50 operation-role cases bắt buộc. Chỉ 20 cases có correct authenticated JSON; 15 cases trả `401` bất ngờ, 10 cases trả `302 /login`, 5 cases chưa được gửi. Người dùng thử A/B có refresh token riêng.

**Nhiệm vụ:**

1. Tính tỷ lệ verified cases.
2. Đặt trạng thái tổng hợp.
3. Liệt kê năm kiểm tra phân biệt lỗi token, Context, proxy, CSRF và WAF.
4. Tạo timeline auth probe trước/giữa/sau scan.
5. Mô tả cách chứng minh effective principal A/B.
6. Xây test case cho refresh token rotation, không lộ refresh token trong logs.
7. Định nghĩa đủ điều kiện chạy lại missing 30 cases.
8. Chọn phương pháp kiểm tra auto reauthentication.
9. Nếu chỉ test GET được phép, với PATCH/DELETE xử lý coverage ra sao?
10. Đưa quyết định release phù hợp.

### Gợi ý lời giải

\[
Coverage=20/50=40\%
\]

Trạng thái là **AUTH_NOT_READY + REQUIRED_COVERAGE_MISSING**; không có cơ sở PASS. Đối với request chưa gửi, cần bổ sung discovery/test fixtures. Đối với 401/302, sửa verification/refresh/network và chạy lại với principal có bằng chứng. PATCH/DELETE thiếu quyền scan cần **quy trình kiểm thử an toàn hoặc coverage waiver riêng**, không tự đếm là đã test.

## 46. Bài thực hành C — đánh giá một cảnh báo nghi FP

Một finding ZAP giả định:

```text
Rule: Cookie Without HttpOnly Flag
URL: https://staging.example.test/preferences
Cookie: ui-theme=light
Risk: Low
Confidence: Medium
Evidence: Set-Cookie header
Owner comment: "False positive, ignore all cookie rules"
```

**Yêu cầu:**

1. Chứng minh mục đích cookie qua code/traffic mà không đọc dữ liệu thật.
2. Kiểm tra session cookie có nằm cùng response không.
3. Phân biệt Risk và Confidence.
4. Đọc request/response và xác minh Content-Type, origin.
5. Viết quyết định FP có evidence/approver.
6. Thiết kế filter hẹp theo rule, context, URL, parameter.
7. Nêu điều kiện phải re-review.
8. Giải thích vì sao “ignore all cookie rules” không được chấp nhận.
9. Kiểm tra alert mới trên cookie `session` vẫn xuất hiện sau filter.
10. Liên kết với gate trong CI mà không xóa findings.

**Đáp án chính:** Nếu chỉ là cookie UI và policy cho phép, có thể xác nhận FP cụ thể; filter phải bảo toàn mọi alerts session cookies khác. Nếu cookie chứa token auth/PII thì không coi FP. Triaging không được làm mất health/coverage evidence.

## 47. Bài thực hành D — thiết kế CI gate không bị “xanh giả”

Một nhóm đề xuất:

```yaml
# PHẢN MẪU: pipeline có thể xanh dù scanner/auth thất bại.
zap:
  allow_failure: true
  script:
    - zap.sh -cmd -autorun zap-plan.yaml
```

**Nhiệm vụ:**

1. Phân biệt exit code ZAP với coverage.
2. Đề xuất các CI jobs: `prepare-fixtures`, `auth-smoke`, `zap-scan`, `coverage-evaluator`, `triage-gate`.
3. Quy định điều kiện thành công mỗi job.
4. Bảo đảm job không được bỏ qua vì MR/branch trigger thiếu.
5. Lưu artifacts đã redact và kiểm tra tool/add-on versions.
6. Chặn release khi user B bị logout.
7. Chặn khi thiếu 10 operation-role cases bắt buộc.
8. Khi 1 alert FP có audit và 1 finding High thật, quyết định gì?
9. Cho phép scan nhẹ trên PR và scan đầy đủ staging nightly thế nào mà không tuyên bố coverage sai?
10. Tạo test regression bắt buộc negative control.

### Gợi ý

Một thiết kế hợp lý:

```text
approved build + fixtures
    -> auth smoke for A and B
    -> ZAP safe passive/approved active scans
    -> read scan health + passive queue + traffic
    -> compare operation-role inventory
    -> verify findings and exceptions
    -> protected release gate
```

Nếu **auth smoke fail** hoặc **coverage required thiếu**, kết quả là **BLOCK/REVIEW_REQUIRED**, cho dù `High alerts=0`. Nếu có verified High không có approved exception phù hợp, block theo policy.

## 48. Checklist nghiệm thu ZAP trước khi tin kết quả

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Authorization** | Có văn bản/phạm vi quét được phép, target/staging đúng? |
| **Host/Context** | Include/exclude regex đã test allow/deny và full URL? |
| **Build version** | App image/commit và API spec phiên bản nào? |
| **Discovery** | OpenAPI/Spider/Client Spider có đủ routes cần thiết? |
| **Operation coverage** | Method×route×role×state inventory được đối chiếu? |
| **Fixtures** | IDs/tài nguyên A/B hợp lệ và reset/cleanup được? |
| **Positive auth** | A→A và B→B hoạt động đúng principal tại thời điểm test? |
| **Negative authz** | B→A bị từ chối theo policy, không phải B logout? |
| **Auth Method** | Login/IdP/header/session flow đúng? |
| **Verification** | Logged in/out indicators và poll URL có test âm/dương? |
| **Refresh/re-login** | Token expiry/rotation/reauth được kiểm tra? |
| **Status/Content type** | Không nhầm 200 HTML login thành 200 API JSON? |
| **Gateway/WAF** | Request đã tới backend hay bị edge chặn? |
| **Session isolation** | A/B không dùng chung cookie/header state? |
| **Rate/scope safety** | Active scan có limit, stop switch, denylist? |
| **Scanner core/add-ons** | Versions, enabled rules, policy và hỗ trợ job được pin? |
| **Passive wait** | Passive queue đã drain trước report? |
| **Active scan** | Chỉ chạy trên phần đã được phép, không side effects ngoài scope? |
| **Alerts** | Risk/Confidence/Evidence/HistoryRef đã xem? |
| **False positive** | Có reproduction, reviewer, filter scope hẹp? |
| **Risk acceptance** | Finding thật không bị đổi thành FP để qua gate? |
| **Coverage gaps** | Missing cases có owner, lý do, retest/waiver riêng? |
| **Report integrity** | ZAP run ID, app build, user aliases, timestamps và evidence khớp? |
| **Secrets** | HTTP history/credentials được redact, ACL/retention phù hợp? |
| **CI failure** | Scanner error, auth fail, not covered không biến thành PASS? |
| **Regression** | Known positive/negative controls và rerun sau fix? |
| **SAST complement** | Semgrep/CodeQL findings được correlate nhưng không thay DAST coverage? |

## 49. Những nguồn ZAP chính thức nên kiểm tra theo phiên bản

Dưới đây là các nguồn kỹ thuật chính thức để đối chiếu hành vi ZAP/add-ons trong dự án thật:

| Nguồn | Nội dung nên đối chiếu |
|---|---|
| [ZAP Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) | Include/exclude regex, full URL matching. |
| [ZAP Scope](https://www.zaproxy.org/docs/desktop/start/features/scope/) | Phạm vi và protected mode. |
| [ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | Context, authentication method, verification, users. |
| [Authentication Verification Strategies](https://www.zaproxy.org/docs/desktop/start/features/authstrategies/) | Check request/response và poll URL. |
| [Session Handling](https://www.zaproxy.org/docs/authentication/session-handling/) | Cookie/header/browser sessions. |
| [ZAP OAuth2 Authentication](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/oauth2-auth/) | Token/session/refresh và verification limits. |
| [ZAP Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) | loggedin/loggedout/unknown counters. |
| [ZAP Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) | Risk, Confidence, Evidence, Attack. |
| [ZAP False Positive FAQ](https://www.zaproxy.org/faq/how-do-i-handle-a-false-positive/) | Triage và báo cáo FP. |
| [ZAP Alert Filters](https://www.zaproxy.org/docs/desktop/addons/alert-filters/automation/) | Context-specific alertFilter schema. |
| [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Jobs order, config, CLI. |
| [OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) | `openapi` job/targetUrl/maxMessages. |
| [ZAP Requestor Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-requestor/) | HTTP smoke requests và expected status. |
| [ZAP URL Tests](https://www.zaproxy.org/docs/desktop/addons/automation-framework/test-url/) | Request/response pattern assertions. |
| [PassiveScan Wait](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/job-pscanwait/) | Đợi xử lý hàng đợi passive. |
| [Automation exitStatus](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) | Alert thresholds và exit codes. |
| [Client Spider](https://www.zaproxy.org/docs/desktop/addons/client-side-integration/automation/) | Khám phá app client-side hiện đại. |
| [AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) | Crawling browser legacy và giới hạn. |

**Lưu ý:** ZAP core và các add-on thường được cập nhật độc lập. Cú pháp/job names/methods và scanner capabilities cần xác nhận theo **installed versions**; bài không tuyên bố đã chạy các YAML fragments hay kiểm chứng trên một target thật.

## 50. Tổng kết

**Chẩn đoán ZAP không bắt đầu bằng số lượng alerts; nó bắt đầu bằng câu hỏi scanner đã thực sự tới đâu, với danh tính nào và có đủ bằng chứng không.** Một run có 0 High nhưng phần lớn request `401` do token hết hạn hoặc `200 HTML` login fallback thì **chưa kiểm tra được protected application logic**. OpenAPI import, spider hoặc Sites Tree chứa nhiều URL cũng không chứng minh các tổ hợp method×role×tenant×state đã được thực thi và kiểm tra đúng.

Ba nguyên tắc then chốt: **(1)** tách **coverage**, **authentication/session health** và **finding validity**; **(2)** dùng Context/Auth/Session/Verification/Users cùng positive/negative controls để phân biệt logout với denial hợp lệ; **(3)** đọc Risk, Confidence, Evidence và request/response trước khi đánh dấu false positive, rồi chỉ filter đúng instance có phê duyệt.

Đối với module **DEVSECOPS_SAST_DAST**, kết hợp **ZAP DAST** cho HTTP/runtime với **Semgrep, CodeQL** cho source/data-flow. Trong CI/CD, **scan health và required coverage phải đạt trước khi diễn giải findings gate**. Scanner errors, expired sessions, out-of-scope tests, passive queue chưa xong hoặc cảnh báo chưa kiểm chứng cần được ghi đúng bản chất, có owner và kế hoạch xử lý; không biến thành “không có lỗ hổng”. Khi đó báo cáo ZAP mới thực sự hỗ trợ một quyết định bảo mật dựa trên **bằng chứng, giới hạn rõ ràng và khả năng tái kiểm chứng**.
