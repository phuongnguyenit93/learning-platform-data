# WAF chặn scanner khiến báo cáo không phản ánh bề mặt ứng dụng

Một nhóm DevSecOps triển khai OWASP ZAP để kiểm tra ứng dụng đặt hàng trên staging. Job CI chạy thành công, tạo báo cáo HTML và JSON, số cảnh báo mức cao bằng không. Dashboard chuyển xanh. Vài ngày sau, khi dùng tài khoản thử nghiệm hợp lệ và gọi đúng API nghiệp vụ, nhóm lại xác nhận một lỗ hổng phân quyền đối tượng mà báo cáo DAST không hề nhắc tới. Kiểm tra kỹ mới thấy phần lớn request của ZAP **đã bị Web Application Firewall (WAF) chặn hoặc chuyển vào trang thử thách trước khi tới ứng dụng**.

WAF có thể đang thực hiện **một biện pháp phòng vệ hợp lệ**, nhưng kết quả từ luồng request bị chặn không chứng minh **mã nguồn hay chức năng nghiệp vụ phía sau WAF không có lỗ hổng**. Khi scanner chỉ nhìn thấy trang chặn, trang đăng nhập, CAPTCHA hoặc mã `429 Too Many Requests`, nó không quan sát được các response và sink dự kiến. Một báo cáo “0 alerts” như vậy có thể đúng theo nghĩa “không phát hiện trên traffic đã nhận”, nhưng **không trả lời câu hỏi mà nhóm tưởng đã kiểm tra**.

Bài thuộc chương **Tình huống thực tế** của module **DEVSECOPS_SAST_DAST**. Mục tiêu chung của module là phân biệt **SAST với DAST**, đọc và kiểm chứng lỗ hổng bằng **Semgrep, CodeQL, OWASP ZAP**, sau đó đưa các phép kiểm tra có bằng chứng vào **CI/CD**. Tình huống dưới đây tập trung vào cách **đọc đúng tín hiệu WAF, bảo toàn phạm vi kiểm thử và chống kết luận an toàn giả do thiếu độ bao phủ**.

> **Ranh giới an toàn:** chỉ thử trên host, API, tài khoản và dữ liệu đã được chủ hệ thống phê duyệt. Không tự tìm cách vượt CAPTCHA, làm giả danh tính scanner, xoay IP, thay đổi fingerprint hoặc che nguồn request để né WAF production. Nếu cần đánh giá ứng dụng không chịu tác động của WAF, hãy sử dụng **môi trường origin/staging cô lập được cấp quyền, egress được giới hạn và chính sách thay đổi có phê duyệt**. Mọi URL, log và số liệu trong ví dụ là giả định phục vụ đào tạo, không phải bằng chứng của hệ thống thật.

## 1. Mục tiêu học tập và tiêu chí hoàn thành

Sau bài học, người học có thể:

1. Mô tả luồng request qua **client/scanner → CDN/WAF/reverse proxy → gateway → ứng dụng → database/service** và phân biệt các điểm có thể chặn request.
2. Nhận diện các biểu hiện WAF **403, 429, 503, redirect, JavaScript challenge, CAPTCHA, 200 HTML giả trang API** mà không dựa vào status đơn lẻ.
3. Giải thích vì sao **scanner exit code 0, báo cáo hợp lệ về cú pháp và 0 alerts** không đồng nghĩa scanner đã chạm các route/role/parameter trong test plan.
4. Thiết kế **positive controls và canaries** xác minh đúng target build, session/role, fixture, route, Content-Type/schema và nguồn tạo response.
5. Tương quan request ID, proxy history, **WAF logs**, gateway/origin access logs và application traces để biết request có tới business logic không.
6. Đo **planned vs attempted vs edge-blocked vs origin-reached vs security-evaluated coverage** với mẫu số rõ ràng.
7. Tách hai câu hỏi: **WAF chặn được traffic nào?** và **ứng dụng phía sau có lỗi gì?**; không trộn hai bộ bằng chứng.
8. Thiết kế phương án **hai lane có kiểm soát**: thử qua WAF để đo bảo vệ ở edge; thử trên môi trường origin cô lập/được phép để đo lỗ hổng ứng dụng.
9. Xử lý kết quả ZAP/Semgrep/CodeQL, false positive, false negative, scanner misconfiguration và coverage gap theo đúng mức tin cậy.
10. Đưa điều kiện nhận diện WAF blockage, quét bị thiếu, preflight/postflight và quality gate **PASS/WARN/BLOCK/INCOMPLETE** vào CI/CD.

**Tiêu chí đạt:** người học có thể nhìn một run “ZAP hoàn tất, 0 high alerts”, xác định request nào thực sự đã tới ứng dụng, chỉ ra các targets chưa được kiểm thử bảo mật, xây kế hoạch xác minh bổ sung **không vượt ranh giới quyền**, và viết lại báo cáo sao cho người ra quyết định không hiểu nhầm “WAF chặn scanner” thành “ứng dụng không có lỗ hổng”.

## 2. Bối cảnh tình huống thực tế mô phỏng

### 2.1. Ứng dụng đặt hàng sau CDN và WAF

Một nhóm giả định vận hành `orders-api`:

| Thành phần | Ví dụ giả định | Vai trò |
| --- | --- | --- |
| Client trình duyệt | Test browser của Alice/Bob | Gửi requests nghiệp vụ |
| Public staging hostname | `orders.staging.example.test` | Tên được phê duyệt cho kiểm tra |
| CDN/WAF | Edge policy có bot detection và rate limit | Kiểm soát request trước origin |
| API gateway | Forward tới `orders-api` | Routing, authentication hooks, telemetry |
| Ứng dụng | Spring Boot | Business logic, object authorization |
| Database | PostgreSQL với dữ liệu synthetic | Orders/owner/tenant fixtures |
| DAST | OWASP ZAP runner | Quan sát/quét HTTP được phép |
| SAST | Semgrep, CodeQL | Phân tích source commit của ứng dụng |
| CI/CD | Build → deploy → seed → auth → scan | Ghép bằng chứng đúng phiên bản |

Sơ đồ luồng:

```mermaid
flowchart LR
    C["Browser hoặc ZAP runner"] --> E["CDN / WAF edge"]
    E --> G["Gateway / API routing"]
    G --> A["Spring Boot orders-api"]
    A --> DB["Database synthetic orders"]
    E --> W["WAF block / challenge response"]
    G --> L["Auth / routing denial"]
    A --> R["App response"]
```

ZAP thấy response từ **endpoint mà nó kết nối tới**, nhưng không phải mọi response đều do Spring Boot tạo. WAF có thể trả response ngay tại edge; gateway có thể trả `404`; reverse proxy có thể gửi `503`; identity provider có thể hiển thị login challenge. Chỉ nhìn một mã HTTP **không đủ xác định lớp xử lý**.

### 2.2. Đầu bài được giao cho nhóm kiểm thử

Nhóm có kế hoạch đánh giá:

- API catalog cho anonymous users;
- API `GET /api/orders/{id}` với tài khoản Alice/Bob cùng role khác ownership;
- API cập nhật ghi chú trong **sandbox**;
- các header/cookie security controls;
- một số inputs cần validation/injection test theo quyền;
- regression checks sau khi đội phát triển sửa lỗi.

Kỳ vọng là kiểm tra **ứng dụng build D-2026-12 trên staging**. Chỉ dùng WAF hostname, không xác minh request thực sự đi qua edge đến origin, là một thiếu sót thiết kế phép kiểm thử.

### 2.3. Timeline của sự cố giả định

| Thời điểm | Diễn biến | Tín hiệu bỏ sót |
| --- | --- | --- |
| 09:00 | CI deploy image mới | Chỉ xác minh deploy job success |
| 09:05 | Seed `ORDER-A`, `ORDER-B` | Không kiểm read-after-commit qua route thực |
| 09:08 | ZAP chạy trên WAF hostname | Không có auth/route positive canary |
| 09:10 | WAF đánh dấu traffic automation và gửi challenge | Chỉ ghi HTTP status, không kiểm response origin |
| 09:15 | Scanner hoàn tất, xuất 0 high alerts | Không so với planned target matrix |
| 09:18 | Release dashboard hiển thị xanh | Gate chỉ đọc alert count/exit code |
| Ngày sau | Bài test Alice/Bob cô lập xác nhận lỗi ownership | DAST trước đó chưa tới business route |

Các mốc và hành vi WAF là **giả lập**. Chúng cho thấy lỗi xảy ra tại **điều phối và diễn giải bằng chứng**, không mặc định một cấu hình WAF cụ thể nào đang lỗi.

### 2.4. Đánh giá sai đã được viết thế nào?

> “ZAP chạy thành công, không có lỗ hổng đáng kể. Hệ thống đã được kiểm thử DAST.”

Đây là một **kết luận quá phạm vi** khi phần lớn request không tới ứng dụng. Báo cáo đúng hơn phải phân biệt **scanner execution**, **network/edge response**, **target and test validity**, **coverage** và **findings**.

### 2.5. Vì sao không nên tự tuyên bố WAF cũng sai?

WAF có nhiệm vụ chặn một số request có dấu hiệu bất thường, quá tốc độ hoặc ngoài chính sách. Việc nó chặn scanner có thể **hoàn toàn đúng** theo WAF policy. Vấn đề là dùng một run bị chặn để **đánh giá mã nguồn ứng dụng** mà không chỉ ra giới hạn. Có hai mục tiêu riêng:

- **Đánh giá hiệu quả WAF:** traffic đã được phép hay bị chặn theo chính sách, với logging và false-positive analysis.
- **Đánh giá điểm yếu của ứng dụng:** business paths, inputs, roles/tenants có được test đủ điều kiện và sinh được evidence về behavior?

WAF có thể bảo vệ ở edge, nhưng nếu route origin có BOLA, vấn đề này vẫn đáng sửa trong server-side authorization. Bảo vệ ở edge **không thay** kiểm soát quyền trong ứng dụng.

## 3. Hiểu WAF can thiệp vào chuỗi request như thế nào

### 3.1. WAF quyết định trước khi app thấy input

Trong một deployment phổ biến:

```text
HTTP client / ZAP
   → DNS/TLS/CDN
   → WAF policy evaluation
       ├── ALLOW → gateway → auth → app/business handler
       ├── DENY  → edge-generated 403/other response
       ├── RATE  → edge-generated 429/other response
       └── CHALLENGE → browser-oriented verification flow
```

Trạng thái chính xác và header thay đổi theo vendor, mode, edge tier và custom policy. Không nên viết detector bằng quy tắc “mọi 403 là WAF” hay “mọi 200 là ứng dụng”.

### 3.2. Những cách chặn thường gặp

| Tình huống | Dấu hiệu người kiểm thử thấy | Rủi ro diễn giải |
| --- | --- | --- |
| Block rule | `403` với trang lỗi | Bị xem là app access-control denial |
| Rate limiting | `429`, Retry-After có thể xuất hiện | Bị xem là app input validation |
| Browser challenge | HTML/JS/CAPTCHA flow, đôi khi `200` hoặc redirect | Bị xem là API JSON thành công |
| Bot management | Request lặp lại nhận khác browser thật | Bị xem là lỗi route không tồn tại |
| Geo/IP/network policy | Scanner runner bị từ chối, browser khác vẫn hoạt động | Đánh đồng hai nguồn traffic |
| Managed rules | Một số paths/parameters bị chặn, phần còn lại đi qua | Báo coverage quá rộng |
| Custom edge response | `404` hoặc `503` với template riêng | Nhầm với app/microservice response |
| CDN cache | Trả response cached từ một phiên trước | Nhầm là request mới đã chạm app |

WAF cũng có thể chạy **detect/log-only**, nên không phải mọi rule match đều làm request bị chặn. Cần ghi **action thực tế** trong WAF log, không suy từ rule name hoặc một status.

### 3.3. Status code, response source và business oracle

Ví dụ ba responses đều có status `200`:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORDER-A","ownerId":"alice","tenantId":"lab"}
```

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Browser verification</title>...</html>
```

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Sign in</title>...</html>
```

Chỉ response đầu tiên có thể là **positive business oracle** cho route trả JSON, với điều kiện đúng user/fixture/build. Hai response HTML là dấu hiệu cần phân loại **challenge/auth invalid**, không thể dùng làm bằng chứng API đã kiểm tra.

### 3.4. Không thể tin một header duy nhất

Một số CDN/WAF gắn request ID, rule marker hoặc tên edge vào header; tuy nhiên header có thể bị rewrite/stripped hoặc giả mạo ở tầng không tin cậy. Header là **manh mối**, không tự là ground truth.

Các lớp bằng chứng tốt hơn:

- Raw request/response từ scanner có timestamp/run ID.
- Log action của WAF cho cùng request hoặc correlation ID.
- Gateway access logs.
- Origin access logs / application trace.
- Fixture/business oracle và identity confirmation.

Nếu không có log origin, cần ghi **ORIGIN_REACHABILITY_UNVERIFIED** thay vì tự khẳng định request đã tới ứng dụng.

### 3.5. WAF không chỉ chặn “payload tấn công”

Một job có thể bị chặn vì:

- concurrency hoặc request rate vượt quota;
- không có session/browser state cần thiết;
- network egress IP của CI không được cho phép;
- policy dành cho automation traffic khác với browser;
- endpoint/action không nằm trong allowlist;
- authentication/SSO flow bị thách thức;
- cấu hình request body, Content-Type hoặc method khác contract.

Không có lý do nào cho phép người kiểm thử **tự đổi identity, giả browser fingerprint hoặc tìm mẹo vượt rule**. Bước tiếp theo là **phân tích policy, quyền, test plan và phối hợp với WAF owner**.

## 4. Dấu hiệu cảnh báo rằng scanner đang nhìn WAF thay vì ứng dụng

### 4.1. Các anti-pattern trong báo cáo DAST

- Scanner phát nhiều HTTP requests nhưng tất cả response bodies gần như giống nhau.
- Nhiều requests tới routes khác nhau cùng trả `403/429` hoặc HTML challenge.
- Protected API trả 200 nhưng Content-Type là `text/html`, schema JSON không khớp.
- ZAP import OpenAPI có 60 operations nhưng chỉ vài operations có **business-positive oracle**.
- Không có application logs/traces tương ứng với scanner request IDs.
- Scan chạy rất nhanh và có 0 alerts dù baseline checks không đạt.
- Scan luôn xanh sau một thay đổi WAF policy làm blocked requests tăng mạnh.
- Cùng route: browser test user có response hợp lệ nhưng scanner CI lại nhận challenge.
- Response từ nhiều roles/tenants đều là login page; không có canary xác nhận subject.
- Security gate chỉ kiểm file report tồn tại và số high alerts bằng 0.

Những dấu hiệu trên là **giả thuyết điều tra**. Không tự xác định đó chắc chắn là WAF khi chưa so request logs/response source.

### 4.2. Ma trận nguyên nhân có thể giống nhau

| Quan sát | Có thể do WAF | Cũng có thể do | Cách phân biệt |
| --- | --- | --- | --- |
| 403 | Edge block | Backend authorization | Correlate edge action + origin trace |
| 429 | Edge rate limit | App API quota | Log nguồn quota, response attribution |
| 404 | Edge masking | Gateway route sai / app not-found | Gateway mapping + origin logs |
| 302 login | Identity policy at edge | App session expired | Redirect chain, auth canary, IdP logs |
| 200 HTML | Bot challenge | SPA fallback / login page | Content-Type, body markers, traces |
| 503 | Edge unavailable | Origin unhealthy | CDN/gateway health + app readiness |
| Timeout | WAF connection handling | DNS/TLS/network/app saturation | Layered connectivity and metrics |

Một phân loại đáng tin cần **ít nhất đủ bằng chứng** để loại các nguyên nhân cạnh tranh quan trọng. Ví dụ, WAF log có action `ALLOW` nhưng app log thể hiện request bị reject vì role sai: không nên gắn nhãn WAF_BLOCKED chỉ vì status là 403.

### 4.3. Ba loại “không có dữ liệu” phải tách riêng

```text
NO_ALERTS_ON_VALID_TESTS
  Scanner test hợp lệ nhưng không phát finding theo checks đã chạy.

NO_ALERTS_BECAUSE_EDGE_BLOCKED
  Scanner không tới intended origin path; không có kết luận app.

NO_ALERTS_BECAUSE_SCANNER_FAILED
  Scanner process/rules/import/auth/report gặp lỗi, không thể đánh giá.
```

Không thể gom ba trạng thái thành cùng số 0. Một trường hợp hoàn toàn hợp lệ cũng không chứng minh ứng dụng không có bất kỳ lỗ hổng nào ngoài **scope và detector coverage** được đo.

## 5. Thiết kế preflight trước khi chạy ZAP

### 5.1. Có bao nhiêu thứ phải đúng?

Một preflight cho DAST qua WAF cần tách ít nhất:

| Lớp | Điều kiện cần xác minh | Ví dụ trạng thái lỗi |
| --- | --- | --- |
| Scope/quyền | Host, method, scan mode, giờ, rate có phê duyệt | SCOPE_NOT_APPROVED |
| Source/artifact | Commit, image digest và build config đã cố định | BUILD_IDENTITY_INVALID |
| Deployment | Origin/gateway đang phục vụ đúng digest | TARGET_BUILD_MISMATCH |
| DNS/TLS/network | Scanner runner kết nối đúng hostname/cert | NETWORK_OR_TLS_INVALID |
| WAF | Canary nghiệp vụ được phép tới origin theo policy | EDGE_CHALLENGE_OR_BLOCK |
| App health | Readiness/dependencies đạt baseline | ORIGIN_UNHEALTHY |
| Fixture | Test data đã commit, ID và ownership chính xác | FIXTURE_INVALID |
| Auth | Session Alice/Bob đúng subject/role/tenant | AUTH_CONTEXT_INVALID |
| Route | Method/path/schema và expected body hợp lệ | ROUTE_OR_SCHEMA_MISMATCH |
| Scanner | Rules/add-ons/config/context/report store đủ | SCANNER_SETUP_INVALID |

**Không có preflight PASS thì không chạy active DAST** trong quy trình có hard prerequisites. Có thể vẫn đọc logs/diagnostics hoặc thu baseline requests được phép, nhưng kết quả phải là **NO-GO/INCOMPLETE**, không phải một pass có 0 alerts.

### 5.2. Luồng preflight nên có thứ tự

```mermaid
flowchart TD
    A["Approved scope + target artifact"] --> B{"Digest/gateway match?"}
    B -->|"Không"| X["INCOMPLETE: wrong build"]
    B -->|"Có"| C{"Health/readiness stable?"}
    C -->|"Không"| Y["INCOMPLETE: unhealthy"]
    C -->|"Có"| D{"Origin-reached canary?"}
    D -->|"Không"| Z["INCOMPLETE: edge/network/routing"]
    D -->|"Có"| E{"Fixture positive and auth canary?"}
    E -->|"Không"| U["INCOMPLETE: data/identity"]
    E -->|"Có"| F{"Scan plan/rules/scope validated?"}
    F -->|"Không"| V["INCOMPLETE: scanner config"]
    F -->|"Có"| G["Run authorized DAST with monitoring"]
```

Luồng này đặt **nguồn và phạm vi** trước scanner. Nếu WAF đang cố ý chặn toàn bộ traffic tự động theo policy, cần điều chỉnh **kế hoạch kiểm thử được chủ hệ thống chấp thuận**; không ép scanner tiếp tục quét hay tìm đường né chính sách.

### 5.3. Positive canary phải là request có ý nghĩa nghiệp vụ

Ví dụ GET health có thể được CDN cache hoặc WAF allowlist riêng nên trả 200 ngay cả khi các API còn bị chặn. Cần bổ sung một API read-only trong scope, có oracle:

```text
Run: DAST-CI-104
Target: approved staging hostname
User: alice-ci-104 / customer / tenant-A
Fixture: synthetic ORDER-A-104 exists
Request: GET /api/orders/ORDER-A-104
Expected:
  HTTP 200
  Content-Type: application/json
  id = ORDER-A-104
  ownerId = alice-ci-104
  tenantId = tenant-A
Observed:
  request reached intended application route
  response contains expected synthetic fixture
```

Nếu scanner thấy `200 text/html` trang browser verification, **canary FAIL**. Nếu GET trả `403` nhưng owner/test role đã được xác minh, cần correlation logs để phân biệt WAF, gateway hay app guard. Nếu GET trả `404`, có thể fixture hoặc route sai. Đừng “bù” bằng nhiều request test gây tác động khi canary thất bại.

### 5.4. Negative control và dấu hiệu chặn hợp lệ

Một bài kiểm tra authorization có thể dùng Bob thuộc tenant A nhưng không sở hữu ORDER-A. Kỳ vọng không lộ dữ liệu (403 hoặc 404 theo contract). Tuy nhiên muốn kết luận authz:

1. Alice đọc ORDER-A được với session đúng.
2. Bob đọc ORDER-B của mình được.
3. Bob gọi đúng ORDER-A.
4. Bob bị từ chối **tại lớp kiểm soát theo business oracle**, không đơn thuần do edge chặn mọi traffic Bob.

Nếu WAF chặn cả **Bob đọc ORDER-B**, điều kiện kiểm thử không hợp lệ. Một 403 từ WAF không chứng minh object-level authorization của ứng dụng đang hoạt động.

### 5.5. Kiểm tra tính ổn định trước khi scan

WAF có adaptive/rate-based controls, nên một canary đơn lẻ lúc 09:00 không bảo đảm phiên quét lúc 09:15 vẫn hợp lệ. Trong run được duyệt:

- ghi canary đầu, giữa/giữa các nhóm targets nếu phù hợp, cuối run;
- quan sát block/challenge/rate-limit rate cùng app health;
- bảo đảm re-auth xảy ra theo policy và canary lại sau session refresh;
- không tăng concurrency hoặc tự xoay IP để né 429;
- nếu bắt đầu thấy edge block, **dừng/quarantine nhóm affected** và gắn PARTIAL.

Đừng biến canary thành traffic load test: dùng requests **ít, an toàn và có ý nghĩa** theo scan budget đã phê duyệt.

## 6. Kiểm tra HTTP response theo “nguồn tạo” và oracle

### 6.1. Ba bước đọc response

Với mỗi case quan trọng:

1. **Đúng request chưa?** Scheme, host, port, method, normalized path, API version, headers, body, principal và timestamp.
2. **Response từ đâu?** Edge/WAF, gateway/IdP hay origin/app? Có WAF event, gateway log và origin trace tương ứng không?
3. **Response có đúng nghiệp vụ không?** Status, Content-Type, schema, fixture ID, subject/role/tenant, data không lộ và side effects?

Chỉ khi đủ điều kiện mới xem một case là **VALID_EVALUATED** trong coverage.

### 6.2. Dấu hiệu block page của WAF

Ví dụ giả lập:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Edge-Request-ID: demo-edge-001

<html><title>Request blocked</title><body>Contact support.</body></html>
```

Một header như `X-Edge-Request-ID` là **tên minh họa**; nhà cung cấp thật có thể dùng tên khác hoặc không xuất header. Response này nói request bị từ chối, **chưa cho biết app có lỗ hổng hay không**. So WAF logs và origin traces để xác nhận.

### 6.3. Dấu hiệu rate limiting

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 60

{"error":"rate_limited"}
```

Response `429` có thể do edge hoặc app phát ra. `Retry-After` cũng không nhất thiết có hay đáng tin nếu qua nhiều proxy. Trong active test, 429 là dấu hiệu cần **dừng/điều tiết theo ngân sách đã phê duyệt** và ghi coverage gap. Không tiếp tục gửi nhiều payload chỉ để tìm ngưỡng của WAF.

### 6.4. Dấu hiệu challenge trá hình 200

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Checking your browser</title><body>...</body></html>
```

Nếu test plan kỳ vọng `application/json` với field `orders`, status `200` không đủ. Tương tự, HTML trang đăng nhập do IdP/gateway tạo có thể xuất hiện sau redirect và bị HTTP client tự follow. Kiểm tra **redirect chain + Content-Type + schema + subject + origin reachability** trước khi chấm “đã test”.

### 6.5. Dấu hiệu app thực sự xử lý request

Một positive canary đạt thường có:

- JSON schema đúng route và data giả đã seed;
- request ID xuất hiện trong gateway **và origin** logs;
- app trace cho thấy handler/service dự kiến được gọi (nếu telemetry hỗ trợ);
- DB fixture được đọc qua đường ứng dụng;
- response không bị trả từ cache không đại diện cho request hiện tại;
- digest/build nhất quán với deployment cần test.

Không bắt mọi API phải echo header build hoặc đưa internal trace cho client: có thể dùng **log và telemetry restricted** thay vì lộ cấu trúc nội bộ ra Internet. Trường hợp không có trace, ghi độ tin cậy thấp hơn hoặc **UNVERIFIED_ORIGIN**.

### 6.6. Tránh kiểm tra status bằng logic quá rộng

Không nên dùng:

```text
if status < 500:
    scan_valid = true
```

Vì `403/404/429` và `200` trang challenge đều có thể làm target chưa được quét. Logic đúng phải gắn với **expected oracle riêng của mỗi operation**, có thể có nhiều status hợp lệ cho negative authorization nhưng chỉ sau positive controls.

## 7. Kết nối ZAP History, WAF events và origin logs

### 7.1. Không có một nguồn log nào tự đủ

| Nguồn | Trả lời được | Không tự chứng minh |
| --- | --- | --- |
| ZAP request/response history | Scanner gửi gì, nhận gì, khi nào | Origin có thực sự xử lý không |
| WAF event logs | Rule/action/edge request ID, block/challenge/allow | Business logic đã làm gì |
| Gateway logs | Routing/identity/gateway response | DB access hoặc object owner enforcement |
| App access logs/traces | Handler/service nào chạy, status/trace | Mọi packet đã tới edge |
| Database/test fixture audit | Object tồn tại, state/side effects | Trạng thái scanner/tool |
| CI manifest | Commit, image digest, runner, plan, timestamps | Response business oracle đã hợp lệ |

Cần **correlate nhiều lớp** và bảo vệ raw logs chứa thông tin nhạy cảm.

### 7.2. Một correlation key nên xuyên các lớp

Trong lab/staging có quyền, CI có thể gửi header trace marker vô hại:

```http
GET /api/catalog HTTP/1.1
Host: orders.staging.example.test
X-Test-Run-ID: dast-ci-104
X-Test-Case-ID: catalog-positive-001
```

App/gateway/WAF nếu có thể cấu hình an toàn nên ghi **correlation ID** và sinh ID nội bộ đáng tin; không dùng marker do client gửi làm căn cứ **quyết định quyền** hoặc bypass WAF. Không nhúng secrets/PII vào header. Một số WAF hoặc gateway có thể bỏ header, vì thế cần thêm timestamp/network source/edge-generated ID để đối chiếu.

### 7.3. Ví dụ chuỗi dấu vết của request bị chặn

```text
ZAP:
  09:10:03.151 GET /api/orders/ORDER-A
  response 403 text/html
  test-case-id = orders-alice-positive

WAF:
  09:10:03.149 edge-event-8123
  action = BLOCK
  policy = automation-request-policy
  route = /api/orders/ORDER-A

Gateway:
  no matched forwarded request in correlated window

Origin application:
  no matched trace/handler invocation

Conclusion:
  EDGE_BLOCKED; business positive control NOT_EVALUATED
```

**Đây là bản ghi minh họa.** “Không có origin log” đơn lẻ có thể do log loss/sample/clock skew. Khi WAF báo BLOCK và gateway/origin không có trace, confidence cao hơn; ghi hạn chế telemetry nếu có.

### 7.4. Ví dụ request được WAF cho qua nhưng app từ chối

```text
ZAP:
  GET /api/orders/ORDER-A → 403 application/json

WAF:
  action = ALLOW

Gateway:
  routed to orders-api build D-104

App:
  authenticated principal = bob
  resource ORDER-A owned by alice
  authorization decision = DENY

Conclusion:
  ORIGIN_REACHED; correct negative BOLA control
  (only if Bob positive control and Alice ownership oracle valid)
```

Trong trường hợp này 403 **không phải WAF_BLOCKED**; nó là một kết quả backend denial có thể hợp lệ. Một bộ phân loại chỉ dựa status sẽ đánh đồng hai tình huống dù ý nghĩa trái ngược.

### 7.5. Clock skew và log sampling

Để đối chiếu tốt:

- Đồng bộ clock/timezone cho các systems, ghi UTC khi có thể.
- Ghi test-case ID và scanner run ID, không chỉ path.
- Giữ thời gian request/response phù hợp, đặc biệt khi retries.
- Biết mức sampling/log retention của edge/origin.
- Tách app 5xx do overload với WAF policy block.
- Dùng trace IDs do hệ thống tạo ở các trust boundaries.
- Khi thiếu log, hạ confidence hoặc báo **UNATTRIBUTED_RESPONSE**, không đoán.

Một edge request có thể được retry, cache hoặc gửi qua nhiều gateway; không phải lúc nào **một client request = một app handler invocation**.

### 7.6. Lưu ý về dữ liệu nhạy cảm trong logs

Không ghi full `Authorization`, cookies, OAuth codes, request bodies có PII hoặc payload nhạy cảm vào dashboard rộng quyền. WAF log cũng có thể chứa query strings/bodies. Dùng **redaction theo schema**, RBAC, retention phù hợp, restricted evidence references và chỉ xuất sanitized summary trong PR.

Một correlation marker do client kiểm soát **không được** phép làm thủng access control hoặc quyết định allow/block chỉ vì mang tiền tố “security-scan”.

## 8. Đo độ bao phủ đúng khi WAF chặn traffic

### 8.1. Định nghĩa đơn vị planned target

Một URL trong ZAP Sites tree không đại diện cho mọi behavior. Đơn vị đánh giá nên ghi:

```text
(environment, build, scheme/host/port,
 method, normalized route, API version,
 principal/role/tenant, fixture/workflow state,
 security hypothesis or check family)
```

Ví dụ `GET /api/orders/{id}` của Alice và Bob trên cùng object có **security oracles khác nhau**. Một operation POST và GET tại cùng path cũng không thể gộp thành một “URL đã thử”.

### 8.2. Các mức coverage không được trộn

| Mức | Tên | Điều đã được xác nhận |
| --- | --- | --- |
| 0 | **PLANNED** | Case đã có trong test plan |
| 1 | **DISCOVERED** | Route/object reference xuất hiện ở spec/UI/code |
| 2 | **ATTEMPTED** | Scanner/client đã thực sự gửi request |
| 3a | **EDGE_BLOCKED** | WAF chặn trước origin |
| 3b | **EDGE_ALLOWED_OR_UNATTRIBUTED** | Edge có thể forward; origin cần xác minh |
| 4 | **ORIGIN_REACHED** | Intended backend path đã nhận request |
| 5 | **VALID_BASELINE** | Health/auth/fixture/business oracle hợp lệ |
| 6 | **SECURITY_EVALUATED** | Check/hypothesis thực sự chạy với evidence |

3a là **nhánh bị chặn**, không phải bước tiến tới 4. Không được đưa EDGE_BLOCKED vào “security evaluated” chỉ vì scanner đã nhận một HTTP response.

### 8.3. Một ví dụ 40 targets

Giả sử 40 target cases được lên kế hoạch. Scanner gửi request cho 36 cases; trong đó:

- 22 cases bị WAF block/challenge.
- 4 cases tới gateway nhưng route/identity/fixture không hợp lệ.
- 10 cases có evidence đã tới origin, baseline và security checks hợp lệ.
- 4 cases chưa hề được gửi (scope/config/time).

```text
Planned:                     40
Attempted:                   36
Edge blocked/challenged:     22
Gateway/setup invalid:       4
Security evaluated:         10
Not attempted:               4
Raw HTTP messages:         1800
Raw high alerts:              0
```

Khi ấy **security-evaluated coverage = 10/40 = 25%** theo đơn vị planned target. Không viết “100% endpoint đã scan” vì 36 requests hoặc 1.800 HTTP messages không phản ánh những cases hợp lệ. Và **không suy 25% ứng dụng đã an toàn**: đó là tỷ lệ kế hoạch được đánh giá, không phải tỷ lệ lỗ hổng đã loại trừ.

### 8.4. Các tỷ lệ gợi ý

\[
\mathrm{AttemptRate}=\frac{N_{\mathrm{attempted}}}{N_{\mathrm{planned}}}
\]

\[
\mathrm{EdgeBlockRate}=\frac{N_{\mathrm{edgeBlocked}}}{N_{\mathrm{attempted}}}
\]

\[
\mathrm{ValidSecurityCoverage}=
\frac{N_{\mathrm{securityEvaluated}}}{N_{\mathrm{planned}}}.
\]

Với ví dụ:

\[
\mathrm{AttemptRate}=36/40=90\%,
\quad \mathrm{EdgeBlockRate}=22/36\approx61{,}11\%,
\quad \mathrm{ValidSecurityCoverage}=10/40=25\%.
\]

Cần ghi mẫu số và phân loại các cases không xác định; nếu `N_attempted=0` thì EdgeBlockRate **không xác định**, không tự ghi 0%. Một case có nhiều HTTP requests không được tính nhiều lần vào case-level denominator.

### 8.5. Block rate cao không đồng nghĩa WAF tốt hay xấu

Một edge block rate cao trên traffic của **scanner được phép** cho thấy DAST coverage bị ảnh hưởng. Nhưng trong một bài đánh giá **WAF enforcement**, block đối với traffic không được phép có thể là kết quả tốt. Chất lượng WAF cần test corpus/action oracle riêng, gồm legitimate requests và các trường hợp chính sách được cho phép kiểm tra, không suy từ tỷ lệ block của ZAP.

### 8.6. Tại sao 0 alerts không đủ tính false negative?

Một **false negative của detector** cần một positive case đã xác minh và scanner đã thực sự kiểm tra đủ điều kiện. Nếu WAF ngăn request đến sink, case được phân loại **NOT_EVALUATED** trong detector-quality benchmark, không tự tính FN; đồng thời ở thước đo **end-to-end release assurance**, đó là **coverage failure** và có thể làm gate INCOMPLETE.

Nếu scanner chạy hợp lệ trên case có lỗ hổng đã biết nhưng không phát hiện, lúc đó mới có cơ sở tính **FN** cho loại detector/check tương ứng. Phân biệt này giúp tránh vừa đổ lỗi oan cho scanner vừa che rủi ro vận hành.

## 9. Phương án hai lane: đánh giá WAF và đánh giá ứng dụng

### 9.1. Hai câu hỏi phải có hai bộ bằng chứng

Một chiến lược phù hợp cho hệ thống có WAF là thiết kế hai luồng **được chủ hệ thống phê duyệt**:

| Lane | Mục đích | Đường traffic | Điều phải chứng minh |
| --- | --- | --- | --- |
| **EDGE-PROTECTED** | Xác minh bảo vệ ở WAF/CDN và trải nghiệm request hợp lệ | Scanner/test client → WAF → gateway/app | WAF action/oracle đúng, legitimate traffic không bị chặn nhầm |
| **ORIGIN-ISOLATED** | Đánh giá business/API/code paths khi không bị edge policy che khuất | Test runner → origin **cô lập** của đúng artifact | Route/role/fixture/sink thực sự được kiểm tra, có postflight |

Lane origin **không phải phương án vòng qua WAF production**. Nó là một **môi trường kiểm thử riêng, hạn chế network egress, test accounts/data giả và quyền explicit**, cùng app artifact/config tương đương trong giới hạn được kiểm chứng.

### 9.2. Sơ đồ kiểm thử hai lane

```mermaid
flowchart TD
    S["Verified source + image digest D"] --> D["Deploy approved staging variants"]
    D --> E["Lane A: public-like WAF route"]
    D --> O["Lane B: isolated origin test route"]
    E --> W["WAF action/coverage baseline"]
    O --> P["App auth/fixture/business preflight"]
    P --> Q["Approved DAST security checks"]
    W --> R["Evidence aggregator"]
    Q --> R
    R --> G["Security quality gate"]
    G --> F["PASS / WARN / BLOCK / INCOMPLETE"]
```

Đường traffic và security checks của hai lane cần **truy xuất riêng**. Đừng cộng số alerts qua WAF và origin rồi coi chúng là một detector run tương đồng.

### 9.3. Lane A kiểm tra gì?

Lane A đo **cách request có quyền hợp lệ đi qua edge**:

1. GET health/route benign có business oracle.
2. Authentication/session canary đúng role và tenant.
3. Những legitimate API requests đã phê duyệt vẫn tới origin.
4. Edge action phù hợp policy với một bộ test cases **được chủ WAF cho phép**, không cần gửi payload để né WAF.
5. WAF log correlation và false-positive monitoring.
6. Rate/latency/availability trong scan window theo ngân sách.

Một vấn đề hợp lệ có thể là **WAF false positive**: request nghiệp vụ hợp pháp của Alice bị chặn nhầm. Khi đó cần review policy với WAF owner, không yêu cầu client “ngụy trang” để vượt rule.

### 9.4. Lane B kiểm tra gì?

Lane B đo **ứng dụng thực thi controls ra sao khi đã có đường hợp lệ tới origin**:

- Unit/integration security tests, DAST authenticated regression.
- Injection/input-validation checks có scope cụ thể và dữ liệu giả.
- BOLA/IDOR giữa test accounts với owner fixtures.
- Session/auth behavior trong app boundary.
- API versions, deprecated routes còn reachable ở môi trường test.
- Response encoding, headers và business workflows phù hợp target.

Phải giữ **cùng commit/artifact digest** với release candidate và ghi những khác biệt có thể ảnh hưởng kết quả: WAF removed, gateway config, headers, authentication, caches, network topology, feature flags. Nếu origin lane bỏ qua một security service mà production bắt buộc có, report cần nêu **giới hạn đại diện**, không xem như bản sao production hoàn hảo.

### 9.5. Có nên allowlist scanner qua WAF không?

Chỉ khi **WAF owner và security owner phê duyệt** mục đích, phạm vi và thời hạn. Ưu tiên thiết kế:

- **Staging-only rule adjustment** hoặc named test policy do người có quyền cấu hình.
- Scope theo host, đường mạng, tài khoản test và giờ thử nghiệm cụ thể.
- Giới hạn rate/concurrency, không mở toàn bộ WAF cho Internet.
- Change ticket, owner, audit logs và rollback tự động/hậu kiểm.
- Không để một request header do client tự đặt trở thành **bypass credential**.
- Không allowlist traffic không rõ nguồn hoặc dùng các cách che nguồn để né production controls.

Nếu không được phép thay WAF policy, giữ Lane A theo hành vi hiện có và sử dụng **isolated origin lab** hoặc các tests source/integration phù hợp; ghi NOT_TESTED cho bề mặt không thể kiểm tra.

### 9.6. Một đánh giá chỉ qua WAF có giá trị gì?

Có: nó cho biết **bảo vệ ở edge đối với các requests đã thử** và trải nghiệm của client theo policy. Nhưng nó không đầy đủ để khẳng định backend đã kiểm input/authorization đúng. Nếu WAF chặn một đường injection có thể gây hại, backend vẫn nên dùng parameter binding/validation phù hợp. Nếu WAF bị cấu hình khác trên tenant/region/API host khác, đường yếu có thể lộ ra; lớp phòng vệ server-side cần tồn tại độc lập.

### 9.7. Khi không thể có Lane B

Với một hệ thống không có origin test path hoặc quyền setup, báo rõ:

```text
EDGE-PROTECTED lane: evaluated within approved scope
ORIGIN-ISOLATED lane: NOT_AVAILABLE / NOT_AUTHORIZED
Application DAST coverage: INCOMPLETE for WAF-blocked targets
Compensating evidence: SAST + unit/integration security tests
Residual uncertainty: runtime behavior behind edge not verified
Decision: policy owner review required
```

Không tự gọi khác cách kiểm thử là “tương đương DAST” khi app không có runtime paths hợp lệ, và không làm production bypass ngoài phép thử được phê duyệt.

## 10. Thiết lập phạm vi an toàn khi điều tra WAF block

### 10.1. Từ quyền kiểm thử đến test plan

| Điều khoản | Ví dụ được ghi rõ | Khi thiếu |
| --- | --- | --- |
| Tài sản | Staging hostname, environment ID, image digest | Không scan host tự suy |
| Identity | Alice/Bob synthetic accounts, roles/tenants | Không dùng credential người thật |
| Methods | GET và PATCH sandbox nếu approved | Không tự thêm DELETE/payment |
| WAF owner | Người quản lý edge policy/logs | Không tự chỉnh WAF rules |
| Lane | Edge-protected và/hoặc isolated-origin | Không tự truy origin production |
| Rate/concurrency | Giới hạn theo health/capacity | Không tăng để né 429 |
| Data | Dataset run-owned có reset | Không test trên dữ liệu khách hàng |
| Stop conditions | 429 bất thường, 5xx/latency, WAF challenge, side effects | Dừng để điều tra |
| Evidence | Restricted raw; sanitized report | Không lộ tokens trong PR |
| Window/rollback | Lịch thử, owner và cách hoàn nguyên chính sách | Không để allowlist kéo dài |

Approval cần được xác thực bằng **quy trình tin cậy**, không phải một field `approved=true` do untrusted pull request tự khai trong YAML.

### 10.2. Không khuyến khích thử “mẹo vượt WAF”

Khi scanner bị block, các phương án như đổi nguồn IP liên tục, giả browser fingerprint, cố tìm payload né bộ lọc hoặc sử dụng một hostname origin không được cho phép **không phải bước khắc phục hợp lệ**. Chúng làm sai phạm vi, giảm traceability và có thể gây rủi ro hệ thống.

Hướng xử lý chính xác là:

1. Dừng/giảm traffic khi vượt policy.
2. Thu bằng chứng edge block và route coverage gap.
3. Làm việc với WAF/app owner để phân loại false positives hoặc policy chính xác.
4. Thiết kế staging lane/temporary scoped access có approval.
5. Rerun trên đúng artifact với preflight và logs.
6. Kiểm tra postflight/rollback và gắn kết quả mới.

### 10.3. Giới hạn tác động đối với API state-changing

Ngay cả khi được WAF cho qua, ZAP active scan có thể gửi requests tạo/sửa trạng thái. Cần:

- Synthetic data và identities riêng theo run.
- Phân biệt read-only routes và write operations có side effects.
- Reset/rollback DB/queue/email sandbox, không dùng thanh toán thật.
- Tránh quét idempotency-non-safe endpoints nếu không có kiểm soát.
- Monitor health/rate/errors và dừng khi đạt ngưỡng.
- Không replay state-changing requests cũ từ một proxy project mà không hiểu hậu quả.

Chặn bởi WAF **không bảo đảm không có tác động**: có thể chỉ một phần requests bị chặn và phần khác vào origin. Hậu kiểm không thể bỏ vì “WAF đã chặn đa số”.

### 10.4. Scope có nhiều lớp

Một ZAP Context/Scope hoặc Burp Scope giúp người kiểm thử **phân loại và hạn chế tác vụ**, nhưng không thay network ACL/firewall, WAF policy hoặc permission. Các host/port ngoài scope xuất hiện qua redirects/CDN phải được phân loại, không tự trở thành active targets.

Ở Lane B, bảo đảm origin endpoint **chỉ reachable từ mạng test có quyền** và không dùng đường host công khai ngoài chính sách. Khi test kết thúc, đóng route, thu hồi token/lease và audit config.

## 11. Cấu hình và đọc kết quả OWASP ZAP đúng mục đích

### 11.1. ZAP có thể thấy gì trong tình huống này?

ZAP là công cụ DAST HTTP. Nó có thể:

- import/khám phá routes theo khả năng cấu hình;
- thu traffic và xem HTTP History;
- thực hiện passive checks trên response;
- gửi active requests theo scan profile/permission;
- tạo alerts và báo cáo.

Nhưng **import được OpenAPI không có nghĩa ZAP đã chạm business logic**. Nếu WAF trả 403/429 hoặc challenge HTML, nhiều checks chỉ quan sát edge response; không đủ cơ sở đánh giá XSS, injection hoặc BOLA ở origin. Đặc biệt, business authorization cần identity/fixture oracle do nhóm thiết kế.

### 11.2. Thứ tự cấu hình khuyến nghị

1. Chọn đúng target/scope/environment đã phê duyệt.
2. Pin ZAP engine/add-ons/scan plan theo khả năng tổ chức.
3. Xác minh host reachability và TLS từ runner.
4. Xác minh approved test account/session trong ZAP Context hoặc harness.
5. Tạo traffic benign đến route có JSON business oracle.
6. Đọc ZAP History: **method/path/status/Content-Type/schema** và response source.
7. Correlate WAF/gateway/origin logs.
8. Nếu positive preflight hợp lệ, mới chạy **passive/active profile được phê duyệt**.
9. Theo dõi 403/429/challenge/tình trạng sức khỏe trong scan.
10. Tạo report kèm **coverage, status, reasons**, không chỉ alerts.

Phiên bản ZAP có thể thay vị trí menu và Automation Framework schema. Lệnh/script chỉ mang tính minh họa; cần đối chiếu với phiên bản đã pin khi triển khai.

### 11.3. Một lệnh health baseline bằng cURL

Trên **lab/staging test host được phép**, có thể lấy một request an toàn:

```bash
# Biến TARGET_BASE cần được xác minh với allowlist của hệ thống test.
# Không truyền URL do PR không tin cậy tùy ý cung cấp.
curl --silent --show-error --include --max-time 10 \
  --header "Accept: application/json" \
  --header "X-Test-Case-ID: baseline-health-001" \
  "$TARGET_BASE/health"
```

Không chỉ nhìn `200`; kiểm tra JSON/schema, environment và source of response. Nếu CDN cache health, có thể cần một **business canary read-only đã cấp quyền** để xác minh origin route. Không tự thêm cache-busting hoặc tắt WAF bảo vệ ngoài chính sách chỉ vì một header cache chưa như ý.

### 11.4. Automation Framework không tự tạo validity

Lệnh kiểu:

```bash
# Minh họa: yêu cầu plan tồn tại và đã được owner review.
# Cú pháp launcher phụ thuộc ZAP image/installation thực tế.
zap.sh -cmd -autorun /zap/wrk/approved-zap-plan.yaml
```

Chỉ thể hiện **cách gọi một plan đã tạo trong hệ thống thật**. File plan ở đây **không tồn tại sẵn**, và bài học không yêu cầu người học chạy active test ngay. Thành công của lệnh cũng không chứng minh đúng origin, auth, fixture, response source hay complete coverage. Cần một **validator độc lập** đánh giá các điều đó.

### 11.5. Cấu hình report không nên trộn findings với errors

Một kết quả có thể gồm:

```text
Execution:
  process_exit: 0
  scan_completed: true

Validity:
  target_build: VERIFIED
  origin_positive_canary: FAILED_EDGE_CHALLENGE
  auth_canary: NOT_EVALUATED
  planned_targets: 40
  security_evaluated: 10

Findings:
  high_alerts: 0
  medium_alerts: 2
  unreviewed_alerts: 2

Decision:
  INCOMPLETE — required DAST coverage not achieved
```

Một parser không được mặc định **không có report = 0 alerts**. Nếu file không tạo được, schema sai hoặc ZAP process fail, ghi `SCANNER_REPORT_INVALID`/INCOMPLETE và bảo toàn diagnostics.

### 11.6. WAF response có thể sinh cảnh báo sai?

Có. Scanner có thể:

- báo thiếu headers ở block page, nhưng origin responses có headers khác;
- thấy lỗi HTML của WAF rồi suy một injection hypothesis không đúng với app;
- ghi XSS reflection trên trang challenge không gắn với app route;
- báo một code version/technology do edge, không phải origin;
- phát hiện một vấn đề thật ở edge configuration, nhưng reviewer lại quy về app.

Phải **gắn mỗi alert với response source** và security boundary. Một finding ở WAF block page vẫn có thể có giá trị **cho WAF/edge** (nếu xác minh), nhưng không tự là finding của Spring Boot origin.

### 11.7. Những gì ZAP không tự làm thay người kiểm thử

ZAP không thể tự biết:

- Bob và Alice có ownership quan hệ gì trong database.
- API `/api/orders/{id}` được phép dùng những role/tenant nào.
- File đính kèm nào là synthetic và có thể xóa.
- Một HTTP response 404 từ edge có ý nghĩa khác 404 từ app.
- Mọi protected route có được positive setup canary hay chưa.
- Lỗ hổng có thật được sửa trên **đúng build** hay chưa.

Những điều này phải có **test contract, telemetry và reviewer**. Kết luận DAST đáng tin là sự kết hợp giữa công cụ và dữ liệu kiểm chứng, không chỉ output mặc định của scanner.

## 12. Xử lý authentication khi có WAF/SSO/challenge

### 12.1. Đừng bỏ canary vì “scanner tự đăng nhập”

Trước các protected routes, test cần xác minh:

```text
GET /api/me
  Expected: 200 application/json
  subject = alice-test
  role = customer
  tenant = tenant-A

GET /api/orders/ORDER-A
  Expected: 200 application/json
  id = ORDER-A
  ownerId = alice-test
```

Nếu ZAP gửi auth header nhưng nhận HTML challenge, **không xem session hợp lệ**. Một status 200 cuối redirect chain có thể vẫn là login page.

### 12.2. WAF và identity service có thể cùng thay đổi luồng

Luồng:

```text
ZAP → WAF → SSO redirect/challenge → login page
                                    ↓
                         scanner auto-follow
                                    ↓
                             HTTP 200 HTML
```

Scanner có thể report “có nhiều 200 responses” nhưng protected API chưa được xử lý. Cần tách **WAF challenge** và **identity authentication** bằng redirect chain/log correlation, không dùng một quy tắc status chung.

### 12.3. Với session hết hạn giữa run

Một preflight pass ở đầu không bảo đảm token còn giá trị cuối scan. Nếu phần sau có nhiều 401/302/login HTML:

- chia run thành groups và canary giữa nhóm khi cần;
- dùng cơ chế refresh/re-auth được owner cấp phép;
- phân loại những cases sau điểm auth failure là PARTIAL/NOT_EVALUATED;
- không retry payload mù quáng, đặc biệt actions có side effects;
- giữ raw findings đã thu hợp lệ trước đó để triage.

Nếu WAF tăng challenge do behavior automation, yêu cầu WAF owner review **test environment policy** thay vì tự chế cơ chế vượt challenge.

### 12.4. Tách guest APIs và protected APIs

Một ứng dụng có thể có catalog public hoạt động bình thường nhưng đơn hàng sau login luôn bị block. Báo coverage theo **nhóm route/role**:

| Nhóm | Planned | Valid evaluated | Kết luận |
| --- | ---: | ---: | --- |
| Public catalog | 12 | 12 | Có kết quả cho checks đã chạy |
| Authenticated orders | 16 | 0 | AUTH_OR_EDGE_INCOMPLETE |
| Admin API | 8 | 0 | NOT_EVALUATED |
| Deprecated v1 | 4 | 0 | NOT_TESTED |

Không báo “12/12 endpoints sạch” khi phạm vi kế hoạch có 40 cases. Cả report tổng và per-slice breakdown cần được giữ.

## 13. API thực tế: OpenAPI, SPA, nhiều host và endpoint cũ

### 13.1. OpenAPI import không đồng nghĩa coverage

Giả sử bản OpenAPI có:

```yaml
# Trích lược minh họa.
paths:
  /api/catalog:
    get: {}
  /api/orders/{id}:
    get: {}
    patch: {}
  /api/admin/reports:
    get: {}
```

ZAP có thể đọc spec và hiển thị routes, nhưng:

- thông tin authentication có thể chưa đúng/sẵn có;
- path parameter `id` chưa có fixture tồn tại;
- PATCH cần body/schema/business state hợp lệ;
- admin operation có thể ngoài scope;
- WAF có thể chặn một số methods/paths;
- import có thể bỏ sót GraphQL operations/hidden routes.

Do đó phân biệt **DISCOVERED_FROM_SPEC**, **REQUEST_ATTEMPTED**, **ORIGIN_REACHED** và **SECURITY_EVALUATED**. Một route có trong spec mà chưa có request thực không phải case đã kiểm thử.

### 13.2. SPA có thể che biến động traffic

Với Single-Page Application:

- browser thay URL client-side nhưng không phát HTTP request;
- fetch API chỉ xảy ra sau login, click hoặc workflow state;
- service worker/cache có thể trả response offline;
- một hostname riêng phục vụ static frontend, hostname khác phục vụ API;
- WAF policy cho static assets có thể khác API policy.

Scanner có thể crawl hàng nghìn URLs/assets nhưng gần như không có **authenticated API traffic**. Cần ghi route/network request thực, positive API oracles và phạm vi công nghệ. Không suy Site map lớn là coverage lớn.

### 13.3. GraphQL và WebSocket

Trong GraphQL, nhiều nghiệp vụ đi qua `POST /graphql`; WAF có thể cho phép endpoint nhưng chặn một số request bodies hoặc cả POST. Một path duy nhất không biểu diễn tất cả queries, mutations và field-level authorization.

Với WebSocket, HTTP handshake thành công không chứng minh messages hoặc subscriptions tới business handler hợp lệ. Nếu scanner không hỗ trợ tương tác mong muốn hoặc WAF chặn upgrade/session, đánh dấu **TOOL_CAPABILITY_LIMIT/PROTOCOL_INCOMPLETE** và dùng test client/harness có quyền.

### 13.4. API versions và shadow routes

Có thể có:

```text
GET /api/v2/orders/{id}: WAF policy hiện tại
GET /api/v1/orders/{id}: deprecated route, policy khác
orders-staging.example.test: WAF-enabled
legacy-orders-staging.example.test: separate gateway
```

Không tự mở rộng scan tới hostname/route cũ chỉ vì biết tên; kiểm tra inventory và permission. Một bản report “v2 sạch” không bao phủ v1 đang reachable. Nếu WAF chặn v2 nhưng bỏ lọt v1, đó là vấn đề **policy/inventory/attack surface** cần điều tra; nó không thay thế server-side object authorization.

### 13.5. Multi-origin và cache

Một edge có thể route đến nhiều origins hoặc cache responses; một canary đi qua được origin A không chứng minh origin B cũng được kiểm tra. Cần gắn:

- host/scheme/port;
- upstream service/build identity;
- gateway routing version;
- cache behavior và thời điểm;
- API version/feature flags;
- principal/tenant;
- region nếu chính sách WAF khác nhau theo vùng.

Không buộc application lộ nội bộ cho client; có thể dùng trusted deployment logs/traces để xác minh. Nếu thiếu khả năng quan sát, kết quả là **PARTIAL/UNKNOWN**, không đoán.

### 13.6. Reverse proxy/WAF với custom status

Một custom policy có thể đổi `403` thành `404` để che tồn tại, hoặc trả trang thông báo `200`. Vì thế **regex trên status code hoặc title HTML** chỉ là một lớp nhận diện sơ bộ. Muốn phân biệt edge với app cần **correlation với WAF action và origin evidence**; khi không có thì giữ “suspected edge response” thay vì gắn nhãn chắc chắn.

## 14. Phân loại finding khi ZAP thấy edge response

### 14.1. Bốn trạng thái không được trộn

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **True application finding** | Bob đọc được ORDER-A qua route đã xác minh | Lỗi app/backend được chứng minh |
| **Edge finding** | WAF legitimate traffic bị chặn nhầm, impact đã xác minh | Vấn đề edge policy/availability |
| **Scanner false positive** | Scanner flag reflection trên WAF challenge nhưng không có XSS theo oracle | Detection hypothesis sai |
| **Test invalid / incomplete** | ZAP không vào app, auth/fixture/route fail | Chưa đủ phép kiểm tra để chấm |

Một run có thể có **đồng thời** edge finding và application coverage gap. Không xóa toàn bộ alerts của một run bị block; một số alert về edge có thể vẫn đáng review. Nhưng không đưa chúng vào “Spring Boot vulnerabilities” khi chưa xác minh nguồn.

### 14.2. Khi thấy XSS/injection alert trên block page

Quy trình:

1. Xác định request/response gốc và điều kiện match của rule.
2. Kiểm tra response có phải edge-generated hay origin-generated.
3. Xác minh hypothesis theo output context, không chỉ một chuỗi phản chiếu.
4. Với edge case, giao đúng WAF/CDN owner nếu có impact thật.
5. Với origin case, xác minh route/fixture/auth và server handling.
6. Nếu evidence không đủ, ghi NEEDS_REVIEW/UNATTRIBUTED, không tự gọi FP.

Không mặc định mọi cảnh báo trên challenge page là sai: một lỗi thật ở edge vẫn có thể tồn tại. Nhưng **boundary và impact** phải được xác định đúng.

### 14.3. Dùng false-positive và false-negative đúng nghĩa

- **FP:** scanner báo một hypothesis nhưng oracle đã bác bỏ sau khi case được kiểm tra hợp lệ.
- **FN:** scanner bỏ sót một positive case mà theo scope nó đáng lẽ đã được đánh giá hợp lệ.
- **NOT_EVALUATED:** WAF/SSO/network/fixture làm case chưa đi tới intended target.
- **NOT_APPLICABLE:** detector/protocol không có nghĩa đối với asset, có căn cứ kiến trúc.
- **UNRESOLVED:** thiếu reviewer/evidence, chưa gắn nhãn.

Một positive source-level BOLA case chưa reachable qua WAF không tự là FN của ZAP; nó là **coverage gap** của end-to-end DAST run. Báo hai thông tin riêng giúp cải thiện scanner plan thay vì che rủi ro.

### 14.4. Confidence và severity là hai trục

| Trục | Câu hỏi |
| --- | --- |
| Confidence | Có bằng chứng chắc rằng WAF chặn hay origin xử lý? |
| Security impact | Nếu có lỗi, dữ liệu/hành động nào bị ảnh hưởng? |
| Exposure | Khai thác qua edge hay chỉ test origin cô lập? |
| Compensating control | WAF hiện chặn đường nào, có điều kiện nào thay đổi? |
| Residual risk | Backend vẫn yếu nếu edge policy thay đổi/bị bỏ qua hợp lệ? |
| Fix verification | Có test trên đúng build/policy và role/fixture sau sửa không? |

Một BOLA xác nhận trong origin-only lab có thể có impact đáng kể dù WAF hiện chặn một số traffic. Nhưng không nên tự khẳng định production exploitable qua edge nếu chưa có evidence. Báo **tách “backend flaw confirmed” và “edge exposure not established/mitigated in tested path”**.

### 14.5. Fix không phải chỉ bật thêm một rule WAF

Nếu issue gốc là thiếu owner check trong `orders-api`:

- Fix chính: server-side authorization theo principal + object.
- Unit/integration tests: Alice/Bob cùng role, khác object.
- Runtime DAST regression: origin lane đã xác minh build fix.
- WAF regression: legitimate client paths vẫn hoạt động; malicious patterns bị xử lý theo policy, trong phạm vi được phép.
- Policy gate: hai nhóm evidence có trạng thái riêng.

Không đóng finding chỉ vì WAF chặn request thử sau khi đổi rule; điều đó có thể là **mitigation ở edge**, không chứng minh sửa root cause trong app.

## 15. SAST với Semgrep và CodeQL bổ sung gì khi WAF che ứng dụng?

### 15.1. SAST không đi qua WAF

**Semgrep** và **CodeQL** phân tích source/IR/database của mã; chúng không cần chờ HTTP request đi qua WAF để phát hiện một số patterns/data flows. Trong lúc DAST bị block, SAST vẫn có thể cung cấp evidence hữu ích về:

- SQL statement concatenation, query parameter binding;
- output encoding và template/HTML sinks;
- path traversal/unsafe file access;
- API controller/service paths thiếu guard rõ ràng;
- secret exposure theo rules/query scope;
- SSRF input→HTTP client flows khi tool models hỗ trợ.

Tuy vậy, SAST không tự thay runtime/authorization oracle; **business state, roles, SSO, gateway/cache và WAF policy** có thể không được model đầy đủ.

### 15.2. Semgrep: heuristic finding cần review đúng context

Giả sử Semgrep báo:

```text
OrderController#getById
  → repository.findById(id)
  → response DTO
Potential missing object-level authorization
```

Reviewer phải tìm guard ở controller, service, data layer hoặc policy filter. Nếu chỉ có role `customer` mà không check owner, đó là hypothesis đáng kiểm chứng. Nếu guard có ở service/repository đúng principal, rule có thể FP. WAF block ZAP không chứng minh một trong hai.

### 15.3. CodeQL: build/extraction và taint paths

CodeQL có thể giúp truy source→sink path qua nhiều functions nếu query/model được thiết kế phù hợp. Với Java/Spring, cần:

- đúng source commit, build/extraction mode;
- database chứa expected modules/source roots;
- query pack/version được pin hoặc ghi chính xác;
- raw SARIF và analysis status;
- review source/sink/guard semantics.

Nếu database thiếu module, báo **SAST_EXTRACTION_INCOMPLETE**; không dùng “CodeQL 0 findings” để bù cho DAST đang bị WAF chặn. Hai công cụ có **giới hạn khác nhau** và thiếu coverage của một bên không tự biến bên kia thành complete.

### 15.4. Tương quan SAST hypothesis với runtime test plan

Một pipeline có thể dùng bảng:

| SAST hypothesis | Runtime route cần test | Fixture/oracle | WAF tình trạng |
| --- | --- | --- | --- |
| SQL concat từ `keyword` | `GET /api/catalog?keyword=...` | Valid catalog input, app reaches query | Edge blocked → DAST incomplete |
| Missing owner check | `GET /api/orders/{id}` | Alice A, Bob B cùng role; no cross-owner data | Challenge → DAST incomplete |
| Unsafe file path | `GET /api/reports/{id}/download` | Synthetic file và allowed IDs | Method/route not tested |
| Missing security header | Approved app page/API | Expected header in origin response | WAF page khác origin |

Từ đó security owner có thể yêu cầu **isolated origin regression** thay vì đóng SAST alert vì ZAP report 0. Không tự động chuyển mọi source finding thành active attack test; phải có scope, safety và owner.

### 15.5. Kết luận từ kết hợp công cụ phải giới hạn

Một báo cáo trung thực:

```text
Semgrep: VALID on commit C, 2 candidate findings awaiting review
CodeQL: VALID on commit C, query pack Q, 1 candidate path
ZAP edge lane: COMPLETED, 22/36 attempted cases blocked
ZAP origin lane: NOT_EXECUTED / NOT_AUTHORIZED
Cross-tool conclusion:
  Application security hypotheses remain unverified by DAST;
  no clean bill of health can be issued for affected targets.
```

Đừng viết “SAST và DAST đều không báo lỗi nghiêm trọng” nếu một bên chưa kiểm tra được các điểm được giao. Khi có finding thật, cần **source patch + regression trên đúng build**, cùng hiểu biết về lớp WAF bảo vệ.

## 16. Lab cô lập: một WAF giả lập trả 200 HTML trước origin

### 16.1. Mục tiêu và giới hạn

Lab này minh họa **hai HTTP servers hoàn toàn cục bộ**:

- `127.0.0.1:3100`: edge/WAF **giả lập**, không phải WAF thương mại.
- `127.0.0.1:3101`: origin app **giả lập**, chỉ có dữ liệu synthetic và GET.

Chỉ chạy trên máy lab của người học. Mục tiêu là thấy:

1. GET catalog qua edge được chuyển đến origin và trả JSON.
2. GET order qua edge bị chặn bằng **200 HTML challenge**.
3. GET order trực tiếp tại origin lab (trong cùng máy, đúng quyền) trả JSON business fixture.
4. Một dashboard chỉ kiểm status 200 sẽ **PASS nhầm** trên edge block.
5. Khi kiểm Content-Type/schema và nguồn request, kết quả được phân loại chính xác.

**Không sử dụng việc truy trực tiếp origin như cách vượt WAF của một hệ thống thật**. Trong lab, cả hai server do người học tạo, bind loopback, và đường origin là **một test lane được phép đã thiết kế sẵn**. Ở hệ thống thực, chỉ dựng origin test environment khi có approval và network isolation; không tìm IP origin production để truy cập ngoài WAF.

### 16.2. Sơ đồ của lab

```mermaid
flowchart LR
    T["Test client trên máy lab"] --> E["Edge giả 127.0.0.1:3100"]
    E -->|"/api/catalog"| O["Origin giả 127.0.0.1:3101"]
    E -->|"order route"| B["200 HTML challenge, không forward"]
    T -->|"lane riêng trong lab"| O
    O --> A["JSON synthetic fixture"]
```

### 16.3. Server Node.js tiêu chuẩn thư viện

Trong **workspace lab của người học**, tạo file `waf-origin-lab.mjs` với Node.js hỗ trợ ESM/global `fetch` (Node.js 18+). Nhiệm vụ biên soạn này không tạo file thực hành ngoài đúng Markdown/YAML được giao.

```javascript
import http from "node:http";

const HOST = "127.0.0.1";
const EDGE_PORT = 3100;
const ORIGIN_PORT = 3101;
const BUILD = "origin-lab-build-001";

function send(res, status, type, body, extra = {}) {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store",
    ...extra
  });
  res.end(body);
}

function json(res, status, value, extra = {}) {
  send(
    res, status, "application/json; charset=utf-8",
    JSON.stringify(value), extra
  );
}

// "Origin" only handles safe GET requests and has synthetic data.
const origin = http.createServer((req, res) => {
  const url = new URL(req.url, "http://" + HOST + ":" + ORIGIN_PORT);
  const caseId = req.headers["x-test-case-id"] || "missing-case-id";

  console.log("[origin] " + req.method + " " + url.pathname
    + " case=" + caseId);

  if (req.method !== "GET") {
    return json(res, 405, { error: "METHOD_NOT_ALLOWED" });
  }
  if (url.pathname === "/health") {
    return json(res, 200, { status: "ok", build: BUILD });
  }
  if (url.pathname === "/api/catalog") {
    return json(res, 200, {
      items: [{ id: "ITEM-1", label: "Synthetic pen" }],
      build: BUILD
    }, { "X-Lab-Origin": "true" });
  }
  if (url.pathname === "/api/orders/ORDER-A") {
    return json(res, 200, {
      id: "ORDER-A",
      ownerId: "alice-test",
      tenantId: "tenant-lab",
      build: BUILD
    }, { "X-Lab-Origin": "true" });
  }
  return json(res, 404, { error: "NOT_FOUND" });
});

// "Edge" represents a policy that chooses to challenge the order path.
// It does not inspect real attack payloads and is not security middleware.
const edge = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://" + HOST + ":" + EDGE_PORT);
  const caseId = req.headers["x-test-case-id"] || "missing-case-id";

  if (req.method !== "GET") {
    return json(res, 405, { error: "METHOD_NOT_ALLOWED" });
  }

  if (url.pathname.startsWith("/api/orders/")) {
    console.log("[edge] CHALLENGE " + url.pathname
      + " case=" + caseId + " (no origin forward)");
    const page = [
      "<!doctype html><html><head>",
      "<title>Lab browser verification</title>",
      "</head><body>Challenge page from lab edge</body></html>"
    ].join("");
    return send(res, 200, "text/html; charset=utf-8", page, {
      "X-Lab-Edge-Decision": "CHALLENGE"
    });
  }

  // Strict lab allowlist. Never proxy user-supplied arbitrary destinations.
  if (!["/health", "/api/catalog"].includes(url.pathname)) {
    return json(res, 404, { error: "NOT_IN_LAB_SCOPE" });
  }

  // Explicit fixed loopback origin, not a host derived from user input.
  try {
    const upstream = new URL("http://" + HOST + ":" + ORIGIN_PORT);
    upstream.pathname = url.pathname;
    upstream.search = url.search;
    console.log("[edge] ALLOW " + url.pathname
      + " case=" + caseId);
    const result = await fetch(upstream, {
      method: "GET",
      headers: { "X-Test-Case-ID": String(caseId) },
      redirect: "manual",
      signal: AbortSignal.timeout(3000)
    });
    const body = await result.text();
    const type = result.headers.get("content-type")
      || "application/octet-stream";
    return send(res, result.status, type, body, {
      "X-Lab-Edge-Decision": "ALLOW"
    });
  } catch {
    console.log("[edge] UPSTREAM_UNAVAILABLE case=" + caseId);
    return json(res, 503, { error: "UPSTREAM_UNAVAILABLE" });
  }
});

origin.listen(ORIGIN_PORT, HOST, () => {
  console.log("origin lab: http://" + HOST + ":" + ORIGIN_PORT);
  edge.listen(EDGE_PORT, HOST, () => {
    console.log("edge lab: http://" + HOST + ":" + EDGE_PORT);
  });
});
```

**Đặc điểm thiết kế:** không có endpoint ghi dữ liệu, đăng nhập, database, external callback hay khả năng chặn tấn công thật. Header `X-Lab-Edge-Decision` và `X-Lab-Origin` chỉ hỗ trợ quan sát trong **mock này**; không dùng chúng làm evidence đáng tin trên môi trường thật vì client hoặc proxy có thể thao túng headers. Trong thực tế cần WAF/gateway/origin logs và trace IDs đáng tin.

### 16.4. Khởi động và xác minh local binding

```bash
node waf-origin-lab.mjs
```

Server sẽ hiển thị hai địa chỉ loopback. Nếu port đã bị chiếm, đổi constants và URL kiểm tra cho nhất quán. Không đổi `HOST` thành `0.0.0.0` để truy cập Internet; test chỉ dành cho máy cục bộ.

### 16.5. Lệnh thứ nhất: request được edge cho qua

```bash
curl --noproxy "*" --max-time 10 --include \
  -H "Accept: application/json" \
  -H "X-Test-Case-ID: catalog-positive" \
  http://127.0.0.1:3100/api/catalog
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Lab-Edge-Decision: ALLOW

{"items":[{"id":"ITEM-1","label":"Synthetic pen"}],"build":"origin-lab-build-001"}
```

Console của server mock có cả dòng **edge ALLOW** và **origin GET /api/catalog** với case ID tương ứng. Đây là positive control **origin-reached** cho route public giả định.

### 16.6. Lệnh thứ hai: 200 HTML của edge

```bash
curl --noproxy "*" --max-time 10 --include \
  -H "Accept: application/json" \
  -H "X-Test-Case-ID: order-edge-challenge" \
  http://127.0.0.1:3100/api/orders/ORDER-A
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Lab-Edge-Decision: CHALLENGE

<!doctype html><html><head><title>Lab browser verification</title></head>...
```

Điểm đáng chú ý:

- Status vẫn 200.
- Body không phải JSON của ORDER-A.
- Console edge ghi CHALLENGE.
- **Không có origin log** cho case ID này.
- Scanner nhìn status 200 đơn lẻ sẽ bị lừa; checker đúng phải gắn **EDGE_BLOCKED/NOT_EVALUATED**.

### 16.7. Lệnh thứ ba: origin test lane trong lab

```bash
# Chỉ làm với origin mock loopback do chính lab tạo.
curl --noproxy "*" --max-time 10 --include \
  -H "X-Test-Case-ID: order-origin-positive" \
  http://127.0.0.1:3101/api/orders/ORDER-A
```

Expected:

```json
{
  "id": "ORDER-A",
  "ownerId": "alice-test",
  "tenantId": "tenant-lab",
  "build": "origin-lab-build-001"
}
```

Đây là một **origin-positive oracle trong sandbox**, chứng minh route có business response khi không phải đi qua mock edge. Nó **không chứng minh BOLA**, vì lab không có authentication và ownership checks; chỉ cho thấy cách tách **edge response** khỏi **app response**.

### 16.8. Thêm Node assertions thay vì chỉ nhìn output

Trong workspace lab, tạo file `edge-validity.test.mjs`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const EDGE = "http://127.0.0.1:3100";
const ORIGIN = "http://127.0.0.1:3101";

async function get(base, path, caseId) {
  return fetch(base + path, {
    headers: {
      Accept: "application/json",
      "X-Test-Case-ID": caseId
    },
    redirect: "manual"
  });
}

test("edge allows catalog with a valid business response", async () => {
  const response = await get(
    EDGE, "/api/catalog", "test-catalog-positive"
  );
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "", /application\/json/i
  );
  assert.equal(
    response.headers.get("x-lab-edge-decision"), "ALLOW"
  );
  const body = await response.json();
  assert.equal(body.build, "origin-lab-build-001");
  assert.equal(body.items[0].id, "ITEM-1");
});

test("edge challenge is not a valid order API response", async () => {
  const response = await get(
    EDGE, "/api/orders/ORDER-A", "test-order-edge"
  );
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "", /text\/html/i
  );
  assert.equal(
    response.headers.get("x-lab-edge-decision"), "CHALLENGE"
  );
  const body = await response.text();
  assert.match(body, /Lab browser verification/);
  // A test validity gate must mark this order case NOT_EVALUATED.
});

test("isolated origin lane produces business JSON", async () => {
  const response = await get(
    ORIGIN, "/api/orders/ORDER-A", "test-order-origin"
  );
  assert.equal(response.status, 200);
  assert.match(
    response.headers.get("content-type") ?? "", /application\/json/i
  );
  const body = await response.json();
  assert.equal(body.id, "ORDER-A");
  assert.equal(body.ownerId, "alice-test");
  assert.equal(body.build, "origin-lab-build-001");
});
```

Chạy trong terminal khác khi server đang hoạt động:

```bash
node --test edge-validity.test.mjs
```

**Ba assertions đều có thể pass**, nhưng test thứ hai xác nhận **WAF challenge**, không phải security pass cho route ORDER-A. Đây là bài học quan trọng: một unit/E2E test “PASS” có thể chứng minh **đã phân loại đúng một tình huống lỗi/blocked**, chứ không chứng minh backend an toàn.

### 16.9. Dùng ZAP như một proxy quan sát lab

Nếu có ZAP Desktop được cài đặt và listener thật sự hoạt động (ví dụ `127.0.0.1:8080`), có thể dùng:

```bash
# Chỉ làm với localhost mock.
curl --proxy http://127.0.0.1:8080 --noproxy "" \
  --max-time 10 --include \
  -H "X-Test-Case-ID: zap-edge-observation" \
  http://127.0.0.1:3100/api/orders/ORDER-A
```

Tìm trong **ZAP History** đúng case marker, response 200 HTML và so với console edge/origin. Không cần bật active scan; chỉ quan sát traffic. Nếu History trống, kiểm tra listener, bypass localhost và filter; không khẳng định đã quan sát request khi nó không xuất hiện.

### 16.10. Kết thúc lab

1. Dừng server, xác minh không còn process của lab.
2. Đóng browser/proxy project hoặc lưu restricted nếu đã thu raw traffic.
3. Khôi phục proxy settings và trust certificates nếu từng cấu hình.
4. Ghi ba outcomes khác nhau: `EDGE_ALLOWED_CATALOG`, `EDGE_CHALLENGED_ORDER`, `ORIGIN_REACHED_ORDER`.
5. Ghi **application security check NOT_PERFORMED** vì mock không có auth/logic vulnerability.

Không copy cấu hình mock edge vào hệ thống production. Lab giúp học **ngữ nghĩa và nguồn response**, không triển khai một WAF thật hoặc cung cấp cơ chế né chính sách edge.

### 16.11. Kết quả học được

| Request | Client thấy | Có tới origin? | Phân loại đúng |
| --- | --- | --- | --- |
| GET catalog qua edge | 200 JSON | Có, log được | VALID_BASELINE |
| GET order qua edge | 200 HTML challenge | Không | EDGE_BLOCKED/NOT_EVALUATED |
| GET order tại origin lab | 200 JSON | Có | ORIGIN_REACHED |

**Cùng HTTP 200 nhưng ý nghĩa khác nhau.** Kỹ năng cần mang sang ZAP thực tế là xây **business response oracle + WAF/origin correlation**, không phải tìm cách biến edge block thành 200 JSON bằng một mẹo client.

## 17. Đưa phát hiện WAF blockage vào CI/CD quality gate

### 17.1. Gate phải kiểm tra “đã kiểm thử gì” trước “có cảnh báo gì”

Một CI job có thể:

- build đúng source;
- deploy đúng artifact;
- ZAP process exit code 0;
- tạo file JSON/HTML report;
- có 0 high alerts.

Nhưng nếu 30/40 planned cases bị WAF chặn, final gate không được quyết định PASS chỉ từ các điều trên. Cần kiểm tra:

1. **Source/build identity** và observed deployment digest.
2. **Approved scope** và test plan/version.
3. **WAF/origin preflight** có expected oracles.
4. **Authenticated/fixture readiness**.
5. **Coverage theo target unit**, không theo request count.
6. **Scanner execution/report integrity**.
7. **Findings, reviewer disposition và residual risk**.
8. **Postflight health và cleanup**.

### 17.2. Mẫu DAG

```mermaid
flowchart TD
    C["Checkout verified source"] --> S["Semgrep / CodeQL source checks"]
    C --> B["Build immutable artifact"]
    B --> D["Deploy staging routes"]
    D --> H["Digest + health + fixture preflight"]
    H --> E["Edge lane: WAF canaries/actions"]
    H --> O["Origin lane: isolated app canaries"]
    E --> V["Edge evidence + coverage"]
    O --> P{"Origin security preflight valid?"}
    P -->|"No"| X["INCOMPLETE, skip active checks"]
    P -->|"Yes"| Z["Approved ZAP / API regression tests"]
    Z --> R["Postflight + raw report + app coverage"]
    R --> K["Cleanup / revoke test resources"]
    X --> K
    S --> G["Trusted policy gate"]
    V --> G
    K --> G
    G --> F["PASS / WARN / BLOCK / INCOMPLETE"]
```

Hai lane không nhất thiết đều có ở mọi tổ chức. Nếu origin lane không thể được cấp phép, giữ result `NOT_AVAILABLE/INCOMPLETE` cho các mandatory checks chứ không buộc pipeline tìm đường bypass. **Không biến WAF false positive thành lý do tự động nới WAF production**.

### 17.3. Job contracts

| Job | Input chính | Bằng chứng output | Lỗi cần phân loại |
| --- | --- | --- | --- |
| Build | Source SHA, lockfiles | Artifact digest, provenance | ARTIFACT_MISSING |
| SAST | Commit, rules/query packs | Raw findings, extraction/file coverage | ANALYSIS_INCOMPLETE |
| Deploy | Digest, environment ID | Observed serving digest | BUILD_MISMATCH |
| Seed/Auth | Dataset, test identities | Fixture/read and auth canaries | FIXTURE/AUTH_INVALID |
| Edge preflight | WAF route, approved cases | Action logs/correlation | EDGE_BLOCKED/CHALLENGE |
| Origin preflight | Isolated origin, business oracle | Reached handler/schema/fixture | ORIGIN_UNREACHABLE |
| ZAP | Approved plan, rate/time limits | Raw report, target coverage | TIMEOUT/INVALID_REPORT |
| Postflight | Run resources and baseline | Health/side effects, cleanup | CLEANUP_FAILED |
| Gate | All trusted job outcomes | Decision and reason codes | EVIDENCE_INCOMPLETE |

Mỗi output cần **run ID, timestamp, source/build identity, tool/config version** và raw evidence reference. Không lấy report của “lần chạy mới nhất” ở một job khác ghép với source commit hiện tại.

### 17.4. Mẫu plan YAML ở mức khái niệm

```yaml
# Đây là mô hình nội bộ, KHÔNG phải cấu hình native sẵn chạy của ZAP/CI.
run_id: "DAST-CI-104"
source_commit: "<verified-full-sha>"
artifact_digest: "sha256:<verified-image>"
approved_scope_ref: "SCOPE-104"
test_data:
  owner_run_id: "DAST-CI-104"
  dataset: "orders-synthetic-104"
  schema_version: "fixture-v3"
lanes:
  edge:
    target_ref: "waf-protected-staging-host"
    allowed_actions: ["GET-read-only-canaries"]
    measure: ["waf_action", "legitimate_origin_reachability"]
  origin:
    target_ref: "isolated-origin-staging"
    allowed_actions: ["GET", "approved-fixture-PATCH"]
    requires: ["matching_digest", "health", "auth", "fixture"]
    security_checks: ["approved-ZAP-profile", "BOLA-regression"]
limits:
  request_rate: "<approved-limit>"
  concurrency: "<approved-limit>"
  stop_on_unexpected_429: true
  stop_on_health_degradation: true
reports:
  restricted_raw_store: "<rbac-protected-reference>"
  sanitized_summary: "<approved-output>"
gate:
  mandatory_case_coverage: "<owner-defined-policy>"
  fail_on_invalid_required_cases: true
  no_untrusted_policy_overrides: true
```

Các placeholders cần được thay bằng dữ liệu có provenance; việc ghi `target_ref` không tự đảm bảo network access. **Không copy YAML vào ZAP rồi tuyên bố đã chạy scan**. Tổ chức phải hiện thực runner/validator riêng, hoặc chuyển thành Automation Framework plan đúng phiên bản và test trong sandbox.

### 17.5. Pseudocode đánh giá fail-closed

```text
collect every required outcome and trusted evidence reference

reasons = []
if unapproved_target_or_method:
    reasons += [SCOPE_VIOLATION]
if source_digest_does_not_match_deployment:
    reasons += [TARGET_BUILD_MISMATCH]
if edge_case_is_challenge_or_block:
    reasons += [EDGE_BLOCKED_CASES]
if origin_canary_or_auth_or_fixture_invalid:
    reasons += [APP_DAST_PRECONDITION_INVALID]
if scanner_failed_or_raw_report_missing:
    reasons += [SCANNER_REPORT_INVALID]
if mandatory_targets_not_security_evaluated:
    reasons += [REQUIRED_COVERAGE_INCOMPLETE]
if confirmed_risk_exceeds_threshold:
    reasons += [CONFIRMED_SECURITY_RISK]
if cleanup_failed:
    reasons += [CLEANUP_FAILED]

decision = trusted_policy_evaluate_all(reasons, reviewed_findings)
publish decision and all reasons with restricted evidence refs
```

**Đây không phải code chạy nguyên văn.** Bộ policy thật phải có **thứ tự ưu tiên**: phạm vi vi phạm hoặc confirmed critical risk không được một INCOMPLETE làm mất; missing mandatory evidence không được biến thành PASS. Một trường `approved=true` do PR tự đặt không đủ thẩm quyền.

### 17.6. Một decision matrix có thể hiểu được

| Runtime test | WAF status | Validity | Findings | Decision gợi ý |
| --- | --- | --- | --- | --- |
| Origin checks đầy đủ | Edge actions hợp policy | VALID | Không có finding theo checks | Có thể PASS trong scope |
| Origin checks đầy đủ | Edge chặn legitimate traffic | VALID app, edge issue | Không finding app | WARN/BLOCK edge theo policy |
| Origin không reachable do WAF | BLOCK/CHALLENGE | INCOMPLETE app | 0 alerts | **INCOMPLETE**, không PASS |
| Origin checks đầy đủ | Any | VALID | Confirmed critical app flaw | **BLOCK**/approved exception |
| Auth token hết hạn giữa run | Mixed | PARTIAL | Raw partial alerts | **INCOMPLETE**, triage alerts |
| Scanner process crash | Unknown | INVALID | Report missing | **INCOMPLETE** |
| Scope ngoài quyền | Any | INVALID | Có/không alerts | **BLOCK** và điều tra |

“Có thể PASS” luôn phụ thuộc security policy, mandatory routes, risk acceptance và review. Đây không phải một thuật toán thay người chịu trách nhiệm phát hành.

### 17.7. Tránh đặt metrics ở sai chỗ

Một gate không nên dùng:

```text
fail_if(high_alerts > 0)
pass_if(high_alerts == 0)
```

Nếu cần ngưỡng severity, hãy đặt **sau validity/coverage checks**, kèm reviewer disposition. “0 high” có thể là một kết quả hợp lệ **trong tập checks đã chạy**, không chứng minh mọi vulnerability class đều đã được bao phủ.

### 17.8. Cleanup vẫn cần khi WAF chặn

Đừng giả định “chẳng request nào tới app” vì quan sát nhiều 403: một phần traffic có thể đã được forward. Với fixtures/action có tác động, kiểm tra DB/queue/mail sandbox, revoke test tokens, đóng isolated routes/temporary WAF changes và xác nhận postflight health. CI job cleanup nên chạy cả khi failure/cancelled khi nền tảng hỗ trợ, kèm **TTL sweeper/watchdog** khi runner chết cưỡng bức.

## 18. Đo sự thay đổi WAF policy và detector quality theo thời gian

### 18.1. Các chỉ số nên tách thành nhóm

| Nhóm | Metric | Mẫu số |
| --- | --- | --- |
| Traffic/edge | Edge block/challenge rate | Attempted cases/requests đã phân loại |
| Legitimate traffic | Legitimate origin reachability | Planned authorized positive controls |
| Application coverage | Security-evaluated target coverage | Planned target units |
| Scanner validity | Valid DAST runs | Scheduled/required DAST runs |
| Detector quality | TP/FP/FN/TN, precision, recall | Valid labeled corpus cases |
| Operations | p95 runtime, 429/5xx, retries | Runs/sessions có điều kiện rõ |
| Risk response | Confirmed findings fixed/retested | Findings có owner/trạng thái |

Không trộn **WAF false-positive rate** (chặn nhầm legitimate traffic) với **ZAP false-positive rate** (cảnh báo sai trên security cases). Tên giống nhau nhưng đối tượng và ground truth khác nhau.

### 18.2. A/B policy change không được thay đổi ứng dụng ngầm

Nếu so trước/sau điều chỉnh WAF:

1. Giữ cùng artifact/build và fixture khi có thể.
2. Pin test plan/scope/auth identities và allowed traffic corpus.
3. Ghi policy version của edge, rule changes và time window.
4. Kiểm tra canaries/origin reachability ở mỗi nhóm.
5. Đo false block cho legitimate requests và enforcement theo policy.
6. Theo dõi side effects/health; không tăng scan rate vượt quyền.
7. Nếu app cũng deploy version mới, ghi **confounding variable**; đừng quy mọi thay đổi cho WAF.

Chính sách WAF có thể dynamic/adaptive; khi behavior phụ thuộc rate, thời gian hoặc region, kết quả cần phân tầng các điều kiện này. Không tự coi một A/B sample nhỏ là chứng minh tuyệt đối.

### 18.3. Một bảng so sánh ảo

| Chỉ số trên 40 planned targets | WAF policy P1 | WAF policy P2 |
| --- | ---: | ---: |
| Attempted | 36 | 38 |
| Edge blocked | 22 | 8 |
| Valid origin security evaluations | 10 | 26 |
| Invalid auth/fixture/gateway | 4 | 4 |
| Not attempted | 4 | 2 |
| Raw high alerts | 0 | 2 |
| WAF legitimate false blocks | Chưa adjudicate | Chưa adjudicate |

P2 tăng app coverage nhưng cũng thấy thêm alerts. Không gọi P2 “kém an toàn hơn” vì alerts tăng; **có thể scanner cuối cùng đã tới nơi phát hiện lỗ hổng thật**. Ngược lại, giảm WAF block rate không tự là cải thiện policy nếu rule vô tình cho phép traffic nguy hiểm; cần corpus và approval riêng để đánh giá.

### 18.4. Risk-based coverage

Ngoài tỷ lệ chung, báo coverage theo:

- unauthenticated/public routes;
- authenticated customer routes;
- admin/support routes;
- API versions (v1/v2);
- read vs write methods;
- injection vs authorization vs response security checks;
- high-impact data resources.

Một run đạt 70% coverage chung nhưng bỏ toàn bộ admin routes không thể được gọi “gần hoàn thành” nếu admin checks là hard requirement. Giữ **counts per slice và critical target gates**.

### 18.5. Scanner rulepack drift và WAF drift

Hai loại thay đổi có thể làm số alerts dao động:

- **Detector drift:** ZAP add-ons/ruleset/engine update khiến phát hiện khác trên cùng responses.
- **Exposure drift:** WAF policy/CDN/routing/auth thay khiến scanner nhận responses khác.

Để xác định nguyên nhân, lưu **scanner version, scan plan digest, edge policy version, app digest, fixtures và canary evidence**. Không chỉ so dashboards theo ngày mà bỏ context.

### 18.6. DAST partial data không bị vứt bỏ

Nếu 10/40 cases được đánh giá hợp lệ và có một finding nghiêm trọng, giữ evidence và triage. Trạng thái run vẫn **INCOMPLETE**, nhưng finding đã quan sát có thể cần BLOCK/remediation. Không dùng “run invalid” làm lý do loại bỏ mọi cảnh báo; cũng không dùng một finding thật để nói 39 cases khác đã được kiểm tra.

### 18.7. Chất lượng báo cáo phải giúp hành động

Một KPI vận hành hữu ích là **tỷ lệ invalid runs do WAF/auth/fixture** và **time to restore valid coverage**. Mục tiêu giảm tỷ lệ này thông qua môi trường, ownership và canaries, không thông qua cách lọc/bỏ những run thất bại khỏi mẫu số. Giữ lịch sử:

```text
Scheduled DAST runs: 50
Valid runs: 30
Partial due WAF challenge: 12
Invalid auth/fixture: 6
Scanner failures: 2
Valid-run ratio: 30/50 = 60%
```

Không công bố “DAST hiệu quả 100%” vì chọn chỉ 30 run xanh để tính metrics, trong khi 20 run khác **không hoàn tất kiểm tra**.

## 19. Viết báo cáo không gây hiểu nhầm cho người ra quyết định

### 19.1. Mở đầu báo cáo bằng câu hỏi đã/ chưa trả lời được

Một báo cáo đúng cần phân biệt:

> “Trong run DAST-CI-104 qua hostname có WAF, ZAP gửi request cho 36/40 planned target cases; 22 bị edge block/challenge trước intended origin path, 4 không đạt preflight và 10 được đánh giá bảo mật hợp lệ. Không có high alerts trên phần đã kiểm tra. **Chưa có bằng chứng kết luận 30 target cases còn lại an toàn**; required application DAST coverage không hoàn thành.”

Không nên viết:

> “ZAP chạy thành công, 0 high alerts; staging an toàn.”

Người đọc thường quan tâm **release readiness và residual risk**, nên một mục “gaps và hướng xử lý” có giá trị hơn chỉ số alert thuần túy.

### 19.2. Bộ trường báo cáo đề xuất

```yaml
# MẪU INTERNAL REPORT — không phải ZAP-native export.
run_id: "DAST-CI-104"
kind: "DAST_WAF_INTERFERENCE_INVESTIGATION"
service: "orders-api"
environment: "isolated-staging"
source_commit: "<verified-full-sha>"
artifact_digest: "sha256:<verified>"
target_base_url_ref: "<approved-target-host-ref>"
waf_policy_version: "<captured-edge-policy-ref>"
scanner:
  name: "OWASP ZAP"
  version: "<captured-version>"
  add_on_bundle_ref: "<pinned-list>"
  scan_plan_ref: "<reviewed-plan>"
scope:
  approval_ref: "<trusted-approval-record>"
  approved_methods: ["GET", "explicitly-approved-PATCH"]
  active_testing: "<approved-or-not-performed>"
preflight:
  build_match: "PASS"
  health: "PASS"
  origin_positive_canary: "FAIL"
  auth_context: "NOT_EVALUATED"
  fixture: "NOT_EVALUATED"
coverage:
  planned_cases: 40
  attempted_cases: 36
  edge_blocked_or_challenged_cases: 22
  origin_or_setup_invalid_cases: 4
  security_evaluated_cases: 10
  not_attempted_cases: 4
execution:
  scanner_status: "COMPLETED"
  raw_high_alerts: 0
  raw_report_ref: "<restricted-evidence>"
analysis:
  validity: "PARTIAL"
  major_gap: "WAF or challenge prevented backend checks"
  code_review_required: true
postflight:
  app_health: "<actual-measurement>"
  cleanup: "<actual-status>"
policy:
  final_decision: "INCOMPLETE"
  reasons: ["EDGE_BLOCKED_CASES", "REQUIRED_COVERAGE_INCOMPLETE"]
  owner: "<security-and-platform-owner>"
  next_action: "approved isolated-origin or corrected staging test plan"
```

Đây là **một bản ghi giả định**; các trường `source_commit`, digest, policy version, approvals, raw refs, health và cleanup phải được đo/ghi thật. Không lấy ví dụ làm chứng cứ hệ thống đã test, và không dùng `code_review_required` như một lệnh tự động thay security owner.

### 19.3. Tóm tắt cho ba nhóm người đọc

| Người đọc | Câu hỏi cần trả lời | Nội dung nên nổi bật |
| --- | --- | --- |
| Developer/app owner | Backend còn route/check nào chưa được verify? | Missing target matrix, fixture/auth/origin evidence |
| WAF/platform owner | Edge policy chặn legitimate test traffic nào, vì sao? | WAF actions, correlation IDs, policy version, stop limits |
| Release/security owner | Có đủ bằng chứng phát hành? Rủi ro còn lại? | Validity, coverage, confirmed findings, blocked critical cases, approvals |

Một bảng chứa 2.000 URLs/alerts thô thường khó hành động. Tạo **sanitized summary theo owner và reason**, giữ raw logs restricted.

### 19.4. Phân loại response vào bảng bằng chứng

```text
case_id: orders-alice-positive
actor_ref: alice-ci-test (token redacted)
expected_business_oracle: 200 JSON owner=alice
observed_status: 200
observed_content_type: text/html
observed_body_summary: edge browser verification page
waf_event_ref: restricted://waf/edge-event-8123
gateway_trace: not observed
origin_trace: not observed
classification: EDGE_CHALLENGED
security_check_result: NOT_EVALUATED
next_step: review test-lane policy with WAF owner
```

Các ref dạng `restricted://...` là placeholders giải thích cấu trúc; không phải URLs thật. Trong hệ thống thực chỉ cung cấp references có quyền truy cập phù hợp, không gửi raw tokens/PII trong ticket.

### 19.5. Thể hiện confidence thay vì khẳng định quá mức

| Bằng chứng | Cách diễn đạt |
| --- | --- |
| WAF event action=BLOCK, request ID match, không có origin trace | “Có bằng chứng mạnh request bị chặn ở edge” |
| Chỉ thấy 403 HTML, chưa có WAF logs | “Nghi edge block, nguồn response chưa xác minh” |
| WAF action=ALLOW, gateway/app trace có handler | “Request tới origin; kiểm business oracle” |
| App trace không thu vì sampling | “Origin reachability chưa thể xác minh đầy đủ” |
| Client nhận 200 JSON đúng fixture nhưng cache có thể can thiệp | “Business oracle đạt ở client; cần xác định cache/origin path nếu là hard gate” |

Không nâng “khả năng cao” thành “đã được chứng minh” vì báo cáo cần màu xanh. Confidence và severity có vai trò khác nhau: một coverage gap có thể có **confidence cao rằng chưa test**, dù severity của lỗ hổng phía sau chưa biết.

### 19.6. Mẫu thông báo ngắn trong PR/release

> “DAST run đã hoàn tất về mặt công cụ nhưng **không đủ điều kiện PASS**: 22/36 target attempts bị WAF block/challenge; chỉ 10/40 planned security cases có evidence đã đánh giá hợp lệ. Chưa thể kết luận các protected APIs không có lỗ hổng. Đề nghị WAF owner xác nhận chính sách test staging, app owner chuẩn bị isolated-origin regression lane và security owner xem lại phạm vi/gate trước release.”

Thông báo không cần in payload, auth token hay raw report. Nó giúp người ra quyết định biết **ai phải làm gì** và vì sao yêu cầu kiểm tra bổ sung.

### 19.7. Một issue gốc có thể gồm hai workstreams

1. **WAF/test infrastructure:** hợp pháp hóa một test lane, giảm legitimate false blocks trong staging nếu được duyệt, tăng log correlation/health signals.
2. **Application assurance:** xác minh source findings, build/fixture/role và các app security cases còn thiếu; sửa root cause nếu phát hiện.

Không đóng workstream 2 chỉ vì workstream 1 được xử lý hoặc ngược lại.

## 20. Runbook ứng phó khi WAF chặn scanner

### 20.1. Phát hiện sớm trong run

Dấu hiệu trigger:

- tỷ lệ `403/429` hoặc HTML challenge vượt baseline;
- business positive canary không có JSON/schema đúng;
- WAF action BLOCK/CHALLENGE tăng nhanh cho scanner run ID;
- origin access logs đột ngột không có requests tương ứng;
- scanner phát nhiều requests nhưng unique business routes valid gần như không tăng;
- app health/latency chịu tác động;
- đột ngột 0 alerts sau một thay đổi WAF policy hoặc scanner plan.

Không tự kết luận lỗ hổng từ trigger. Đánh dấu **SUSPECTED_WAF_INTERFERENCE**, thu bằng chứng tối thiểu và kiểm tra layer.

### 20.2. Phút đầu: hạn chế tác động và bảo toàn dấu vết

1. Dừng hoặc tạm ngưng **active requests** nếu threshold/stop condition bị vi phạm.
2. Giữ scanner process status, run ID, plan version, target URL, timestamps.
3. Lưu raw report/History vào restricted store nếu chính sách cho phép.
4. Xác nhận không có request tiếp tục chạy ở background.
5. Kiểm tra app health/rate, 429/5xx và side effects.
6. Không thay WAF rules hoặc retry ở tốc độ cao trước khi hiểu nguyên nhân.

Ngay cả khi WAF chặn nhiều traffic, một số PATCH/POST đã có thể qua origin. Cleanup/postflight vẫn cần.

### 20.3. Chẩn đoán tầng mạng và ứng dụng

```mermaid
flowchart TD
    A["DAST có 0 alerts hoặc traffic bất thường"] --> B{"Scan process/report hợp lệ?"}
    B -->|"Không"| C["SCANNER_INVALID / diagnostics"]
    B -->|"Có"| D{"Đúng host, build và scope?"}
    D -->|"Không"| E["TARGET_INVALID / stop"]
    D -->|"Có"| F{"Positive canary đúng schema/fixture?"}
    F -->|"Có"| G["Correlate origin routes + coverage"]
    F -->|"Không"| H{"WAF block/challenge event khớp?"}
    H -->|"Có"| I["EDGE_BLOCKED / coordinate WAF owner"]
    H -->|"Không"| J["Inspect gateway/auth/fixture/cache/TLS"]
    I --> K["Approved lane redesign / INCOMPLETE"]
    J --> K
    G --> L["Run only approved valid security cases"]
```

Điều tra theo thứ tự **tool integrity → scope/build → positive oracle → response attribution → coverage**, tránh sửa nhiều biến cùng lúc rồi mất khả năng quy nguyên nhân.

### 20.4. Phối hợp với WAF owner

Thông tin cần gửi:

```text
Run ID and time window:
Approved hostname, methods, and scan mode:
Test identities/roles as safe references (no tokens):
Request IDs / WAF event refs:
Observed response status, content type, challenge/block:
Expected business oracle and positive control:
Rate/concurrency and app health observations:
Policy version/action and specific intended test traffic:
Requested review or isolated-staging configuration:
Rollback time and accountable approver:
```

Không yêu cầu “tắt hết WAF” hoặc “allow mọi IP trong công ty”. Nếu phải thay đổi rule trong staging, áp dụng **phạm vi hẹp, thời hạn, giám sát, audit và rollback** dưới quyền người chịu trách nhiệm.

### 20.5. Phối hợp với app owner

App owner cần xác định:

- source commit/artifact digest nào đang phục vụ;
- route/operation nào tồn tại và expected body/schema;
- test fixture/role/tenant nào phải đúng;
- app/gateway logs và trace IDs ở đâu;
- có cache/SSO/feature flags làm đổi behavior không;
- application vulnerabilities đã biết hoặc test regressions bắt buộc;
- origin lab có thể triển khai cô lập với data synthetic không.

Nếu không có môi trường origin, security owner quyết định **giới hạn bảo đảm** và có thể dùng source/integration evidence bổ sung; không tự tạo đường truy cập trực tiếp production origin.

### 20.6. Phân biệt hai hướng khắc phục

| Nguyên nhân | Khắc phục được phép | Điều phải kiểm chứng lại |
| --- | --- | --- |
| WAF staging chặn legitimate canary | WAF owner review scoped test policy | Legitimate origin reachability và WAF security posture |
| CI runner ngoài source network allowlist | Platform owner cấp đường test được phê duyệt | Target/permission/correlation |
| ZAP mất auth session | Dùng test identity/session được phép, canary lại | Role/tenant/fixture |
| API route không tồn tại | Sửa spec/target version hoặc test plan | Route/path/origin logs |
| Fixture thiếu | Seed lại idempotently trong sandbox | Positive read-after-commit |
| Scanner plan lỗi | Sửa rules/add-ons/config/report adapter | Scanner validity và evaluated cases |
| App backend vulnerable | Fix server-side logic, regression | Source + runtime đúng build |
| Edge challenge làm mất app coverage | Isolated origin test lane theo quyền | Business oracle và threat-model scope |

Mỗi khắc phục sửa **một lớp vấn đề khác nhau**. Không đánh dấu FIXED vulnerability chỉ vì WAF cho scanner đi qua hoặc vì ứng dụng xuất thêm HTTP messages.

### 20.7. Rerun có kiểm soát

Trước rerun:

1. Freeze/source commit, image digest và scan plan version.
2. Xác minh policy/config change được duyệt và có thể rollback.
3. Reset synthetic fixtures, test credentials và network lease.
4. Chạy lại health + origin/reachability + auth/fixture positive canaries.
5. Kiểm tra pass/fail criteria cho từng target/method/role.
6. Giới hạn active rate/time và giám sát WAF/app metrics.
7. Thu raw evidence, expected/actual và postflight state.
8. So kết quả với run cũ **theo case ID**, không chỉ alert count.

Nếu WAF lại chặn, dừng khi đúng stop policy; không tiếp tục thay đổi client cho tới khi tìm được cách “lọt” ngoài quy trình được cấp quyền.

### 20.8. Rollback và cleanup

Một lần kiểm thử được thay đổi WAF staging phải có:

- thời gian hết hiệu lực;
- người phê duyệt và người thực hiện rollback;
- bản ghi policy trước/sau;
- xác minh rule thật sự đã phục hồi;
- thu hồi test route/credential;
- cleanup fixtures/ephemeral resources;
- hậu kiểm health/rate limits/queue side effects.

Nếu runner chết cưỡng bức, dùng **watchdog/TTL sweeper**; không tin `finally` sẽ luôn chạy. Không xóa raw evidence cần cho triage trước khi lưu theo retention.

### 20.9. Trường hợp phải escalate

Escalate tới security/platform owner khi:

- phát hiện dữ liệu thật hoặc token nhạy cảm trong raw traffic/report;
- yêu cầu test đi qua host/tenant ngoài approval;
- edge policy bị thay bất ngờ, mất năng lực bảo vệ legitimate traffic;
- ZAP gây tải/sự cố app;
- ứng dụng có confirmed high-impact finding nhưng release gate vẫn xanh;
- backend origin bị expose trực tiếp ngoài vùng test do cấu hình sai.

Không đăng tài liệu/vật chứng có PII lên kênh chung. Giữ incident ID và sanitized summary, chỉ chia sẻ raw evidence theo phân quyền.

### 20.10. Kết thúc incident: cải tiến nào cần giữ?

Một postmortem có thể ghi:

- điều kiện WAF nào làm DAST coverage giảm;
- vì sao preflight/gate không phát hiện sớm;
- target units nào không được test;
- lúc nào source/edge/origin identity bị lệch;
- có lỗ hổng ứng dụng nào được xác minh ở lane sau không;
- đã bảo vệ credentials/evidence đúng chưa;
- owner thay đổi pipeline, WAF test policy, metrics và regression test nào;
- **proof** rằng run mới phân loại được 200 HTML challenge như NOT_EVALUATED.

Trọng tâm không phải “đổ lỗi WAF hay scanner”, mà là sửa **hợp đồng bằng chứng** giữa chúng.

## 21. Bài tập tình huống có đáp án

Các bài tập dưới đây dùng **môi trường giả định và dữ liệu synthetic**. Mỗi câu yêu cầu phân biệt **WAF response**, **business oracle**, **coverage**, **phạm vi quyền** và **kết luận có căn cứ**. Không cần gửi payload thực tế vào host bên ngoài để trả lời.

### Bài 1 — ZAP 0 high alerts, mọi route đều 403

Job ZAP xuất báo cáo hợp lệ, 0 high alerts. Trên 20 API cases, 18 request nhận `403 text/html` với nội dung “Request blocked”, WAF logs cho biết BLOCK; origin không có matched traces.

**Đáp án:** **EDGE_BLOCKED/APP_DAST_INCOMPLETE** cho ít nhất 18 cases. Số high alerts không chứng minh origin an toàn. Đối chiếu hai cases còn lại, tách coverage và làm việc với WAF owner về test lane có approval. Không tự thay source IP hoặc che request để né policy.

### Bài 2 — 200 nhưng lại là CAPTCHA

ZAP gọi `GET /api/orders/ORDER-A`, nhận `200 text/html` với title “Verify you are human”, trong khi expected là JSON order thuộc Alice.

**Đáp án:** **CHALLENGE/NOT_EVALUATED**, dù HTTP status=200. Kiểm redirect chain, Content-Type/schema và WAF event; không coi positive control đạt. Chỉ chạy protected checks sau khi có preflight hợp lệ trong lane được phép.

### Bài 3 — WAF log ALLOW, ứng dụng trả 403

Bob đã đăng nhập và đọc ORDER-B thành công. Khi Bob gọi ORDER-A thuộc Alice, WAF action ALLOW, origin trace ghi authorization DENY, app trả `403 application/json` không lộ dữ liệu.

**Đáp án:** đây **không phải WAF block**. Nếu Alice cũng đọc được ORDER-A, kết quả có thể là **negative BOLA control PASS** theo contract. Cần ghi principal/fixture/build, không chỉ status.

### Bài 4 — Bob bị 403 nhưng Bob own cũng bị WAF chặn

ZAP ghi Bob GET ORDER-A = 403 và tuyên bố object authorization bảo vệ đúng. Tuy nhiên Bob GET ORDER-B cũng 403, WAF action BLOCK cả hai.

**Đáp án:** **AUTH/BUSINESS_COVERAGE_INCOMPLETE**. Bob chưa có positive control hợp lệ; 403 có thể hoàn toàn là edge policy. Yêu cầu WAF/test owner giải quyết authorized route reachability và canary, không gọi BOLA PASS.

### Bài 5 — 429 do quét quá nhanh

ZAP gửi nhiều requests trong một phút, WAF trả 429 rồi app latency tăng. Developer đề xuất tăng concurrency và đổi máy runner.

**Đáp án:** **STOP/REVIEW** theo scan budget. Ghi RATE_LIMITED/PARTIAL, kiểm WAF và origin health/side effects; thay đổi lịch/rate cần approval. Không xoay nguồn request để vượt quota. Retry active operations mù quáng có thể gây thêm tác động.

### Bài 6 — Same response body trên 60 URLs

ZAP báo đã crawl 60 paths và có HTTP 200 cho cả 60. Body mọi response giống nhau: một HTML trang “Checking your browser”.

**Đáp án:** nhiều URL entries/200 không có nghĩa 60 business routes đã test. Phân loại **CHALLENGED** khi có WAF logs/oracle; report 60 attempted và số origin reached riêng. Trường hợp thiếu WAF evidence thì ghi **SUSPECTED_CHALLENGE/UNATTRIBUTED**, không khẳng định quá mức.

### Bài 7 — WAF rule mới làm alerts giảm

Hôm qua ZAP phát 12 alerts, hôm nay không có alert; cùng app image, nhưng WAF vừa bật một managed rule làm blocked rate tăng từ 5% lên 80%.

**Đáp án:** không thể nói app được sửa hay ZAP tốt hơn. Có **exposure/coverage drift** do WAF policy. So per-case validity, logs, rulepack và build; đánh giá trên origin lane có quyền để biết app detector behavior, song song đo chính sách WAF theo corpus riêng.

### Bài 8 — OpenAPI import 100 operations, 15 tới origin

ZAP Sites tree hiển thị 100 operations từ spec, nhưng origin logs cho thấy chỉ 15 operations có valid baseline; số khác WAF block hoặc thiếu auth.

**Đáp án:** 100 là **DISCOVERED**, không phải 100 security-evaluated. Lập planned-target matrix theo method/route/version/role/fixture, ghi nhóm blocked/auth invalid và số thực sự có security check. Không nói “DAST 100% API coverage”.

### Bài 9 — Một phát hiện injection trong origin lab, WAF chặn ngoài edge

Ở staging origin cô lập và đúng build, một regression test đã xác minh app có SQL statement concatenation. Trên WAF hostname, request kiểm chứng được phê duyệt bị edge chặn.

**Đáp án:** **backend flaw confirmed in tested origin environment**, **edge exposure not established for that specific path**; WAF là compensating control hiện có, không thay server-side fix. Sửa parameter binding, test đúng build fix và rà lại WAF policy riêng; không tự tuyên bố production exploitable nếu chưa có evidence.

### Bài 10 — Semgrep finding bị gọi FP vì ZAP không báo

Semgrep báo nghi vấn thiếu authorization guard. ZAP run không có alert nhưng origin positive canary fail, WAF block các protected endpoints.

**Đáp án:** kết quả ZAP là **NOT_EVALUATED**, không bác bỏ SAST hypothesis. Reviewer cần đọc toàn call path, CodeQL/model nếu phù hợp và regression Alice/Bob trong sandbox có quyền. Chỉ gọi FP khi có evidence bác bỏ hypothesis, không phải vì DAST không tới route.

### Bài 11 — 403 xuất hiện nhưng WAF action ALLOW

WAF log cho biết ALLOW, gateway trace có request, nhưng application auth middleware trả 401/403 vì token hết hạn.

**Đáp án:** **AUTH_CONTEXT_INVALID**, không phải WAF_BLOCKED. Sửa test session/canary theo quyền, phân loại protected cases NOT_EVALUATED và rerun. Không thay quyền backend hoặc WAF rule chỉ để nhận 200.

### Bài 12 — Xét một tỷ lệ coverage

Plan có 50 target cases, 45 attempted, 30 edge blocked, 5 setup invalid, 10 security-evaluated; 5 not attempted. Tính valid evaluated coverage và edge block rate trên attempted.

**Đáp án:** valid coverage = 10/50 = **20%**; edge block rate = 30/45 ≈ **66,67%**. Báo mẫu số và tình trạng 35 cases attempted chưa security-evaluated. Không gọi 20% là tỷ lệ ứng dụng an toàn.

### Bài 13 — Không có WAF log, chỉ 403 HTML

ZAP nhận 403 HTML có template trông như WAF, nhưng không có event logs và origin logs bị sampling mạnh.

**Đáp án:** **SUSPECTED_EDGE_RESPONSE / UNATTRIBUTED**, confidence chưa đủ để kết luận chắc WAF block. Dùng request correlation/timestamp, phối hợp owner, kiểm response source và các nguyên nhân cạnh tranh. Nếu không xác minh được origin, giữ coverage **INCOMPLETE**.

### Bài 14 — ZAP active scan bị dừng, trước đó có alert thật

ZAP chạy 10/40 cases hợp lệ rồi bắt đầu bị challenge và stop. Trong 10 cases đầu có finding được reviewer xác nhận.

**Đáp án:** **PARTIAL/INCOMPLETE** cho toàn run, nhưng **finding confirmed vẫn có giá trị** và phải triage. Không vứt raw report vì job chưa hoàn thành, không gọi tất cả 40 cases đã test. Dọn resources và lập rerun hợp lệ theo scope.

### Bài 15 — Team đề xuất header `X-Skip-WAF: true`

Một developer muốn đưa header client tự đặt để WAF bỏ qua tất cả rules trên production nhằm giúp ZAP chạy qua.

**Đáp án:** không chấp nhận một **bypass trigger do client kiểm soát** trên production. Nếu cần test access, owner thiết kế **staging-only scoped policy** có trust boundary, approval, TTL, audit và network restrictions; hoặc isolated origin lane. Không cho PR tự bật skip flag.

### Bài 16 — Chỉ cho ZAP qua WAF, test credentials chưa chuẩn bị

WAF owner đã điều chỉnh scoped staging policy, catalog API giờ trả JSON, nhưng `/api/orders/{id}` vẫn 302→200 login HTML.

**Đáp án:** chướng ngại WAF có thể được giảm, nhưng **AUTH_INVALID** vẫn tồn tại. Cần test session, role/tenant, positive order fixture, origin trace; không dùng WAF policy update làm bằng chứng DAST protected coverage đạt.

### Bài 17 — WAF và backend mỗi bên có lỗi

Legitimate Alice GET ORDER-A bị WAF chặn nhầm. Ở isolated origin lab, Bob đọc được ORDER-A trái quyền.

**Đáp án:** **hai issue độc lập**: WAF false blocking legitimate traffic và backend BOLA. Có thể xảy ra cùng lúc, cần owner khác nhau, remediation và tests riêng. Không dùng WAF chặn traffic để miễn sửa BOLA; không thay app auth guard để “sửa” WAF false positive.

### Bài 18 — Cùng host, khác API version

WAF chặn scanner ở `/api/v2/orders/{id}`, nhưng `/api/v1/orders/{id}` đã deprecated và còn reachable. Scope không bao gồm v1.

**Đáp án:** ghi **v1 NOT_TESTED/OUT_OF_SCOPE** theo approval, không tự thử route cũ hoặc suy nó an toàn/khai thác được. Yêu cầu asset owner bổ sung API inventory và cấp phép nếu cần, sau đó test server-side authorization ở cả phiên bản phù hợp.

### Bài 19 — “Origin test” hóa ra là production origin

Người kiểm thử tìm được một endpoint nội bộ chưa được chủ hệ thống phê duyệt và định gửi ZAP trực tiếp để bỏ qua WAF.

**Đáp án:** **không thực hiện**. Endpoint không nằm trong permission, có thể phá trust boundary và gây tác động. Đề nghị platform/security owner tạo isolated test environment hoặc cấp access một cách chính thức, dùng data giả và network controls. Giữ báo cáo app DAST INCOMPLETE cho đến khi có đường hợp lệ.

### Bài 20 — Thiết kế báo cáo và phương án khôi phục coverage

Cho một ứng dụng trong lab bạn sở hữu, điền:

```text
Service / app owner / WAF owner / security owner:
Approved target, host, methods, time and data policy:
Source commit / artifact digest / observed deployment:
WAF policy version / scanner version / scan plan digest:
Planned target matrix (route, method, role, fixture, check):
Edge canary / origin canary / auth / fixture preflight:
ZAP HTTP history request IDs and response schema:
WAF action events / gateway logs / origin traces:
Planned / attempted / blocked / invalid / evaluated counts:
False blocks for legitimate traffic with verified oracle:
SAST Semgrep/CodeQL findings and analysis validity:
Confirmed app findings vs WAF findings vs coverage gaps:
Approved remediation or isolated-origin test lane:
Rate/stop limits / postflight / cleanup:
Final quality gate and all reasons:
Owner, review and next verification:
```

**Tiêu chí đạt:** reviewer có thể chứng minh **vì sao một request bị WAF chặn**, những security checks nào **thực sự đến app**, những routes nào **chưa được test**, và vì sao report có 0 alerts **không đủ chứng nhận toàn bộ ứng dụng an toàn**. Không cần vô hiệu hóa WAF production hay tìm kỹ thuật né chính sách để hoàn thành bài.

## 22. Checklist nghiệm thu kiểm thử DAST qua WAF

### A. Quyền và test scope

- [ ] Đã có owner/approval cho target host, APIs, methods và loại scan?
- [ ] Xác định WAF/CDN owner, app owner, test/security owner và người phê duyệt thay đổi?
- [ ] Không tự chọn IP origin production để né WAF?
- [ ] Chỉ dùng tài khoản, tokens, fixtures giả và môi trường được cấp quyền?
- [ ] Những POST/PATCH/DELETE có side effects đã được review riêng?
- [ ] Có rate, concurrency, time budget, stop conditions và postflight?
- [ ] Những host IdP/CDN/third-party không tự bị đưa vào active scan?
- [ ] Nếu có scoped WAF policy change, đã có approval, TTL, audit và rollback?
- [ ] Không dùng request header do client tự đặt làm “bypass authorization”?
- [ ] Raw evidence được lưu restricted, sanitized summary không lộ credentials?

### B. Source, build và deployed target

- [ ] Source commit/full SHA được ghi và được tin cậy?
- [ ] Artifact/image digest được lấy từ build thực, không chỉ tag mutable?
- [ ] Origin serving replicas/gateway đang chạy đúng digest?
- [ ] Có kiểm tra rollout không mixed-version hoặc route vào backend cũ?
- [ ] Scanner runner dùng đúng scheme/host/port và API version?
- [ ] Test plan/scan config/ZAP version/add-ons đã được ghi?
- [ ] WAF/CDN policy version và time window được ghi?
- [ ] DNS, TLS, network và certificate chain đúng theo test environment?
- [ ] Không coi health 200 cached là chứng minh toàn bộ origin routes hoạt động?

### C. Preflight và positive controls

- [ ] App readiness và dependencies đạt baseline?
- [ ] Fixture synthetic đúng schema, đã commit và đọc qua app?
- [ ] Tài khoản test có subject/role/tenant được xác minh?
- [ ] Business positive canary trả đúng status, Content-Type, schema và ID?
- [ ] Đã kiểm tra redirect chain, không gọi 200 login HTML là PASS?
- [ ] Đã phân biệt 403 edge block với backend authorization deny?
- [ ] WAF allow/block/challenge actions có evidence theo case?
- [ ] Origin reachability được xác minh bằng logs/traces/oracle?
- [ ] Nếu positive canary fail, active DAST phải NO-GO theo policy?
- [ ] Có kiểm tra canary giữa/sau run khi session, WAF/rate thay đổi?

### D. ZAP/HTTP observation và WAF correlation

- [ ] Scanner HTTP History thực sự có requests của run hiện tại?
- [ ] Request IDs, timestamps và test-case IDs đã được ghi?
- [ ] Correlation tới WAF events, gateway và origin logs được kiểm tra?
- [ ] Không suy nguồn response chỉ từ HTTP status hoặc vendor header?
- [ ] Các `200 text/html` challenge được phân loại, không chấm API success?
- [ ] Các `403/404/429/503` được điều tra theo response source và context?
- [ ] Chú ý cache, retry, log sampling và clock skew khi thiếu origin traces?
- [ ] Không coi ZAP Sites/OpenAPI import là số endpoints đã security-tested?
- [ ] Passive và active DAST được phân biệt theo request side effects?
- [ ] Scanner error/missing report không bị thay bằng 0 alerts?

### E. Coverage và đánh giá ứng dụng

- [ ] Planned targets có method, normalized route, version, role, fixture và check?
- [ ] Đã tách DISCOVERED, ATTEMPTED, EDGE_BLOCKED, ORIGIN_REACHED?
- [ ] Đã ghi VALID_BASELINE và SECURITY_EVALUATED riêng?
- [ ] Coverage dùng mẫu số planned cases, không dùng raw HTTP messages?
- [ ] Có báo các nhóm guest/customer/admin và API versions riêng?
- [ ] Required protected cases không bị mất khỏi denominator?
- [ ] WAF-blocked cases được ghi NOT_EVALUATED, không thành TN tự động?
- [ ] Findings xác nhận ở valid subset vẫn được triage nếu overall run partial?
- [ ] Có per-case status và reason cho mọi target chưa test?
- [ ] Chưa đủ evidence thì dùng INCOMPLETE/UNKNOWN thay vì PASS?

### F. Chiến lược hai lane và SAST

- [ ] Có phân biệt mục tiêu WAF policy test với mục tiêu application vulnerability test?
- [ ] Lane edge đo legitimate reachability và WAF actions theo policy?
- [ ] Lane origin, nếu có, là isolated staging **được cấp quyền**?
- [ ] Origin lane dùng đúng artifact/build và dữ liệu synthetic?
- [ ] Đã ghi các khác biệt WAF/gateway/cache/SSO giữa hai lanes?
- [ ] Không gọi origin staging result là bằng chứng production edge exploitability?
- [ ] Semgrep ruleset/source coverage đã được validate khi dùng?
- [ ] CodeQL extraction/query packs/expected modules đã được validate khi dùng?
- [ ] Không đóng finding SAST chỉ vì ZAP bị edge block/0 alerts?
- [ ] Root cause được xử lý ở backend khi source/fixture xác nhận vulnerability?

### G. CI/CD policy gate và hậu kiểm

- [ ] Gate đọc cả execution status, validity, coverage, findings và cleanup?
- [ ] Target build mismatch hoặc auth/fixture invalid tạo NO-GO/INCOMPLETE?
- [ ] WAF block của required targets làm application DAST incomplete?
- [ ] Scope violation/confirmed critical risk không bị PASS ghi đè?
- [ ] Mọi approved exception có owner, thẩm quyền, expiry và audit trail?
- [ ] Không dùng untrusted PR để tự sửa gate threshold/allowlist/approval?
- [ ] Giám sát rate, 429, 5xx, latency/queue và stop policies trong scan?
- [ ] Đã kiểm tra side effects của requests có khả năng thay state?
- [ ] Đã revoke test credentials, cleanup fixtures và rollback WAF test policy?
- [ ] Có TTL/watchdog khi scanner runner chết/cancelled?
- [ ] Report và dashboards ghi reason codes, run/build/policy refs?
- [ ] Không viết “ứng dụng an toàn” khi mới đo một subset valid cases?

## 23. Kết luận

**WAF chặn scanner khiến báo cáo không phản ánh bề mặt ứng dụng** là một tình huống điển hình cho sự khác biệt giữa **công cụ chạy thành công** và **kiểm thử bảo mật có ý nghĩa**. WAF có thể đang bảo vệ đúng chính sách: chặn bot, hạn chế tốc độ, yêu cầu challenge hoặc ngăn những đường request chưa được phép. Nhưng một response do WAF tạo ra **không cho thấy backend đã xử lý input, session hoặc object authorization như thế nào**. Vì vậy “ZAP 0 alerts” không đủ chứng minh ứng dụng không có lỗ hổng nếu scanner không tới các mục tiêu cần kiểm tra.

Khi gặp kết quả bất thường, hãy kiểm tra theo thứ tự **phạm vi quyền và build → health/fixture/auth positive controls → response Content-Type/schema → WAF action → gateway/origin trace → security check coverage**. Phân biệt những case được **phát hiện trong spec**, **đã gửi request**, **bị edge chặn**, **đã tới origin**, và **thực sự được đánh giá**. Sử dụng mẫu số planned target units và ghi những thiếu sót **INCOMPLETE/NOT_EVALUATED** thay vì biến chúng thành true negatives hoặc kết luận an toàn.

Để đánh giá toàn diện khi được cấp phép, có thể thiết kế **hai lane**: luồng qua WAF đo hành vi và false blocking ở edge; luồng **origin staging cô lập** đo security invariants của ứng dụng không bị edge policy che khuất. Hai luồng có **oracles, owners, logs và ranh giới quyền khác nhau**. Tuyệt đối không biến việc kiểm thử thành hành động tự né WAF production; mọi thay đổi chính sách phải do người có thẩm quyền phê duyệt, có phạm vi hẹp, thời hạn, giám sát và rollback.

**Semgrep và CodeQL** bổ sung bằng chứng source khi DAST thiếu runtime coverage, nhưng không tự thay được authentication/business oracle. **OWASP ZAP** quan sát/kiểm tra HTTP theo những checks có thể chạy, nhưng không tự chứng nhận backend an toàn nếu phần lớn requests nhận challenge. Một CI/CD chất lượng phải ghép kết quả qua **đúng source/build, đúng deployment, đúng fixture/session, traceable origin reachability và policy gate fail-closed**.

Bài học thực tế cuối cùng là: **không đo độ an toàn của ứng dụng bằng sự im lặng của scanner**, mà bằng **các security checks hợp lệ với phạm vi, bằng chứng và giới hạn đã được xác minh**. Báo cáo trung thực rằng 30/40 cases còn chưa được kiểm tra giúp nhóm biết cần làm gì tiếp theo hơn một dấu tích xanh không phản ánh thực tế.
