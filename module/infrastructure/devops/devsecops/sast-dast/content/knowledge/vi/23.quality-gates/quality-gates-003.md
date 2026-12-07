# Yêu cầu độ bao phủ và đăng nhập hợp lệ trước khi chấp nhận báo cáo sạch

## 1. Vì sao “không có cảnh báo” chưa phải “đã kiểm tra an toàn”?

Trong một pipeline DevSecOps, kết quả **0 findings**, **0 alerts**, **PASS** hoặc “No vulnerabilities found” rất dễ được hiểu là hệ thống đã an toàn. Nhưng một kết quả không có cảnh báo có thể xuất phát từ nhiều tình huống:

- **Semgrep** chỉ quét một thư mục nhỏ, trong khi controller chứa điểm yếu nằm ở module khác.
- **CodeQL** tạo được report nhưng quá trình trích xuất không thu được module Java quan trọng.
- **OWASP ZAP** chỉ truy cập được trang đăng nhập; mọi API riêng tư đều trả **401 Unauthorized** hoặc bị redirect về login.
- Công cụ không đọc được OpenAPI specification, không gửi request tới các operation cần thử hoặc dùng sai phiên bản triển khai.
- Một phép active scan bị cấm vì an toàn và chưa có phép kiểm tra thay thế, nhưng dashboard vẫn hiển thị màu xanh.
- Scan hoàn tất nhưng **số lượng tài sản, vai trò hoặc dữ liệu thử cần kiểm chưa được định nghĩa** nên không ai biết bao nhiêu phần của ứng dụng đã thực sự được đánh giá.

**Kết luận cốt lõi:** một báo cáo sạch chỉ có ý nghĩa khi **phép quét khỏe, phạm vi đủ và danh tính kiểm thử hợp lệ**. Nếu không, nó phải được phân loại là **chưa đủ bằng chứng**, không phải bằng chứng không có lỗ hổng.

Bài thuộc chương **Cổng chất lượng** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt **SAST** phân tích mã nguồn với **DAST** kiểm thử ứng dụng đang chạy; đọc, xác minh findings, xử lý cảnh báo sai và đưa **Semgrep, CodeQL, ZAP** vào **CI/CD**. Ở đây, cổng chất lượng (*quality gate*) không chỉ quyết định có findings vượt ngưỡng hay không: nó còn quyết định **có đáng tin để dùng kết quả ấy làm căn cứ cho merge, release hoặc thông báo hoàn tất** hay không.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích vì sao **zero findings không chứng minh zero vulnerabilities**, đặc biệt khi scan thiếu coverage hoặc authentication.
2. Xác định mẫu số rõ ràng cho độ bao phủ **source/module, API operation, method, role, tenant, object và workflow**.
3. Thiết kế **positive authentication checks** để chứng minh scanner đang sử dụng đúng test identity, scope và session.
4. Phân biệt các trường hợp **401/403 do không đủ quyền**, **302 về login**, **200 trang đăng nhập**, **200 JSON lỗi** và **200 business response hợp lệ**.
5. Đặt cổng chất lượng riêng cho **scan health**, **coverage**, **authentication/session**, **findings** và **cleanup**.
6. Soạn **policy threshold, tiêu chí loại trừ, waiver và trạng thái BLOCKED/PARTIAL/FAIL** mà không gộp nhầm chúng thành PASS.
7. Diễn giải output của **Semgrep, CodeQL và ZAP** theo bằng chứng công cụ có thể và không thể cung cấp.
8. Tích hợp kiểm tra gate vào CI/CD với **fixture lab, sự tách biệt secrets, điều kiện fail-safe và báo cáo truy vết được**.

**Phạm vi kiểm thử:** các ví dụ chỉ áp dụng trong **staging/lab có quyền**, với tài khoản chuyên cho kiểm thử, dữ liệu tổng hợp, hành động được phép và quy trình cleanup. Không sử dụng cổng chất lượng làm lý do quét production hoặc hệ thống bên thứ ba ngoài thỏa thuận.

## 2. Hai mệnh đề phải luôn tách biệt

~~~text
Mệnh đề A — Detection result:
  "Không có finding vượt chính sách trong phần thực sự đã được chạy."

Mệnh đề B — Assurance prerequisite:
  "Các kiểm tra bắt buộc đã chạy đúng nguồn, đúng ứng dụng,
   đúng vai trò/dữ liệu, đủ độ bao phủ và hoàn tất hợp lệ."
~~~

Chỉ khi có cơ sở cho **B**, nhóm mới có thể sử dụng **A** để đưa ra quyết định có giới hạn, ví dụ “PASS theo gate của release candidate này”. Ngay cả khi cả A và B đều đúng, vẫn không thể suy ra **toàn bộ ứng dụng tuyệt đối không có lỗ hổng**.

### 2.1. Bảng nhận diện “sạch thật” và “sạch giả”

| Quan sát | Vấn đề bị che | Kết luận phù hợp |
| --- | --- | --- |
| ZAP báo 0 alerts, nhưng không login vào dashboard | Protected routes chưa được đánh giá | **AUTH_SETUP_FAIL / INSUFFICIENT_COVERAGE** |
| ZAP thấy 500 HTTP responses, 490 là 401 | Request count cao nhưng không vào business logic | **PARTIAL / AUTH_FAILURE** |
| CodeQL 0 findings nhưng database chỉ có 1/4 modules | SAST extraction thiếu source | **PARTIAL_SAST_COVERAGE** |
| Semgrep 0 alerts nhưng ruleset không load | Không có phép phát hiện hợp lệ | **SCAN_FAILURE** |
| ZAP passive scan 0 alerts trên GET /health | Chưa kiểm API mutations, authz, workflow | **LIMITED_COVERAGE**, không phải “DAST đạt toàn hệ thống” |
| Quét đúng route và đúng identity, không có finding vượt policy | Có bằng chứng phạm vi và sức khỏe scan | **GATE_PASS_WITH_SCOPE**, không cam kết tuyệt đối |
| Quét đủ nhưng tìm thấy BOLA confirmed | Có lỗ hổng thật theo ca đã thử | **SECURITY_FAIL** dù coverage đạt |
| DAST đã kiểm nhưng fixture stored-XSS chưa dọn | Run chưa hoàn tất an toàn | **CLEANUP_FAIL / HOLD** |

### 2.2. Tránh hai thái cực

Không nên **chỉ nhìn số findings** rồi cho pass. Nhưng cũng không nên yêu cầu “100% mọi nhánh, mọi user, mọi input” một cách không thể đo và không có cơ sở. Cổng có hiệu quả khi:

- Phạm vi bắt buộc được **định nghĩa bằng inventory có owner**.
- Có **ngưỡng minh bạch** cho từng lớp coverage.
- Có **đối chứng xác thực** để biết scanner thực sự đến business paths.
- Có **ngoại lệ đã phê duyệt**, không giấu những phần bị loại vì an toàn.
- Có cách xử lý **không đo được/unknown** thay vì tự điền số 0 hoặc PASS.

## 3. Kiến trúc một quality gate đáng tin cậy

Một security gate nên gồm ít nhất năm phần, tránh dồn hết vào một cờ boolean từ công cụ:

~~~mermaid
flowchart TD
    A["Nguồn: commit, artifact, deployment, inventory"] --> B["G1: Scan health & provenance"]
    B --> C{"G1 PASS?"}
    C -->|Không| X["SCAN_FAILURE / PROVENANCE_MISMATCH"]
    C -->|Có| D["G2: Coverage & exclusions"]
    D --> E{"G2 đủ theo policy?"}
    E -->|Không| Y["PARTIAL_COVERAGE / HOLD"]
    E -->|Có| F["G3: Auth/session/role validity với DAST"]
    F --> G{"G3 PASS hoặc NOT_APPLICABLE hợp lệ?"}
    G -->|Không| Z["AUTH_SETUP_FAIL / HOLD"]
    G -->|Có| H["G4: Findings, triage, waivers"]
    H --> I{"Không có unaccepted blocker?"}
    I -->|Không| Q["SECURITY_FAIL / NEEDS_TRIAGE"]
    I -->|Có| J["G5: Side effects & cleanup"]
    J --> K{"G5 PASS?"}
    K -->|Không| R["CLEANUP_FAIL"]
    K -->|Có| L["PASS theo phạm vi đã kiểm"]
~~~

**G3** chỉ được ghi **NOT_APPLICABLE** với phép SAST thuần tĩnh hoặc một phép DAST thực sự chỉ dành cho endpoint public khi policy không yêu cầu login. Không dùng NOT_APPLICABLE như cách né yêu cầu authenticated DAST đã nêu trong kế hoạch.

### 3.1. Ý nghĩa năm lớp

| Gate | Câu hỏi | Bằng chứng tối thiểu |
| --- | --- | --- |
| **G1 — Scan health** | Scanner có chạy đúng cấu hình và hoàn tất? | Exit code, diagnostics, rules/query versions, parser/extraction, report parse |
| **G2 — Coverage** | Đúng file/module/API/role/asset bắt buộc đã được đánh giá? | Inventory, numerator/denominator, exclusions, missed targets |
| **G3 — Authentication** | DAST đang kiểm bằng identity có quyền đúng và session hợp lệ? | Positive business response, principal/role/tenant, auth indicator theo workflow |
| **G4 — Security findings** | Có confirmed blockers, high-risk pending triage hoặc waiver hết hạn? | Findings, severity, confidence, verification, owner, exception |
| **G5 — Cleanup/safety** | Hành động thử và secret đã được quản lý an toàn? | Fixture manifest, teardown status, revoke/token handling, safety incidents |

G1/G2/G3 không phát hiện lỗ hổng trực tiếp. Chúng kiểm tra **điều kiện để báo cáo lỗ hổng đáng tin**. Không nên biến một failure ở lớp này thành một finding an toàn ứng dụng; hãy báo đúng **lỗi kiểm thử/hạ tầng**.

### 3.2. Quality gate khác security scan

**Security scan** tạo dữ liệu quan sát. **Quality gate** áp chính sách lên dữ liệu đó cùng dữ liệu kiểm soát: identity, scope, health, cleanup và approved exceptions. Gate không nên đọc một dòng “0 critical findings” rồi bỏ qua phần report cho biết công cụ chỉ quét 3 trên 40 operations.

## 4. Độ bao phủ phải có mẫu số và bằng chứng

**Coverage** trả lời “Trong tập mục tiêu cần đánh giá, đã kiểm được bao nhiêu phần theo tiêu chí được định nghĩa?”. Không có một con số coverage chung đủ diễn tả hết SAST, DAST và business logic.

### 4.1. Các chiều coverage độc lập

| Chiều | Mẫu số | Tử số được chấp nhận | Giới hạn |
| --- | --- | --- | --- |
| **SAST files** | File nguồn trong phạm vi/language được hỗ trợ | File thực sự được phân tích hợp lệ | Parse thành công không chứng minh mọi rule bao quát |
| **SAST modules** | Module/service cần đưa vào scan | Module có source/extraction trong kết quả | Một module lớn có thể chỉ được scan một phần |
| **CodeQL extraction** | Build targets/source cần trích xuất | Targets/source thu được hợp lệ | Build exit 0 chưa chắc có full CodeQL DB |
| **API operations** | Tập cặp path+method trong contract được duyệt | Operation đã thực thi đúng target và contract | Một request không bao phủ mọi input/role |
| **Authenticated operations** | Operation yêu cầu login trong scope | Operation chạy với identity đã được xác minh | HTTP 200 có thể chỉ là trang login |
| **Roles/scopes** | Tập role/scope cần test theo policy | Identity đại diện đã được thử hợp lệ | Một admin token không đại diện mọi user |
| **Object/tenant** | Các cặp actor-object-tenant quan trọng | Positive/negative assertions thành công | Một 403 từ token hết hạn không chứng minh authz |
| **Workflow** | Chuỗi nghiệp vụ cần kiểm | Chuỗi hoàn tất tới state/hành vi dự kiến | Crawler không tự đi qua toàn bộ bước |
| **Security control** | Quy tắc/ca kiểm tra bắt buộc | Đã thực thi và có assertion/evidence | Không đồng nghĩa không có lỗi loại khác |
| **Post-fix regression** | Paths/assets đã xác minh chịu ảnh hưởng | Path/asset đã deploy fix và test lại | PR merged không bằng fixed in runtime |

### 4.2. Công thức dùng đúng mẫu số

Với một tập **T** các mục tiêu bắt buộc và **V** các mục tiêu đã kiểm hợp lệ:

\[
\text{coverage} = \frac{|V \cap T|}{|T|} \times 100\%
\]

Chỉ tính một mục tiêu vào **V** khi nó **đáp ứng tiêu chí thành công cụ thể**, chẳng hạn request đã đạt endpoint nghiệp vụ với role hợp lệ và evidence kiểm tra được. Việc một request xuất hiện trong HTTP history không đủ để tính vào “authenticated business operation covered”.

Nếu **T rỗng**, tỷ lệ **không xác định/not applicable**, không gán tự động 100%. Trường hợp T rỗng do inventory bị lỗi phải là **BLOCKED/INVALID_INVENTORY**, không phải NOT_APPLICABLE.

### 4.3. Một số phần trăm không nên cộng/trung bình

Không lấy trung bình đơn giản giữa **90% source coverage**, **50% role coverage** và **80% route coverage** rồi báo “73% security coverage”. Chúng có **mẫu số và ý nghĩa khác nhau**. Một route duy nhất xử lý dữ liệu nhiều tenant có thể là blocker dù số lượng thấp. Hãy báo **mỗi chiều riêng** và đánh giá các mục tiêu **critical bắt buộc**.

## 5. Inventory là hợp đồng giữa chủ ứng dụng và scanner

Một DAST gate chỉ hiệu quả khi biết **cần kiểm những API/role nào**. Inventory có thể được lập từ:

- **OpenAPI/Swagger** và các route/controller triển khai thực tế.
- GraphQL schema, resolver/operation được duyệt và GraphQL persisted queries khi áp dụng.
- WebSocket handshake/subscription flows hoặc gRPC service/method inventory khi ứng dụng sử dụng.
- Browser journeys, test cases, gateway/ingress route configuration.
- Kịch bản bảo mật từ product owner: **login, logout, reset password, quyền theo object, export, admin, upload**.
- Các tài sản có giá trị cao và endpoints thay đổi trong PR/release.

Một bản spec thiếu endpoints không thể tự trở thành mẫu số đáng tin. Nên đối chiếu spec với **route inventory thực triển khai** và ghi **unknown endpoints/spec drift**.

### 5.1. Mô hình inventory ví dụ

~~~yaml
# Chính sách/inventory minh họa, KHÔNG phải định dạng ZAP có thể chạy.
deployment:
  application: orders-api-lab
  environment: isolated-staging
  image_digest: recorded-by-ci
  approved_base_url: https://orders.staging.lab.example.test
required_operations:
  - id: ORDERS_READ_OWN
    method: GET
    path: /lab/orders/{id}
    required_identity: user-a-lab
    required_fixture: order-owned-by-a
    assertion: business-response-contains-own-order
  - id: ORDERS_DENY_OTHER
    method: GET
    path: /lab/orders/{id}
    required_identity: user-b-lab
    required_fixture: order-owned-by-a
    assertion: no-cross-user-disclosure
  - id: ADMIN_AUDIT
    method: GET
    path: /lab/admin/audit
    required_identity: admin-lab
    assertion: admin-data-synthetic-only
excluded_operations:
  - id: REAL_PAYMENT
    reason: prohibited-external-side-effect
  - id: REAL_EMAIL_SEND
    reason: must-use-fake-mail-sink
~~~

Đây là ví dụ học tập, không phải cấu hình ứng dụng thật. Mỗi operation nên có **asset owner, mức quan trọng, quyền kiểm thử, expected response và cleanup requirements** theo quy trình.

### 5.2. Hợp đồng đóng băng mẫu số

Trước một release gate, ghi:

~~~text
Inventory revision: approved-inventory-lab-17
Source build: commit abc123
Deployed image: digest sha256:... (được CI ghi)
Required operations: 40
Required auth roles: 4
Required actor-object-tenant tests: 12
Approved excluded operations: 5
Coverage threshold: per approved policy
~~~

Nếu inventory đổi sau khi scan để “giảm mẫu số” cho qua gate, kết quả không còn truy nguyên được. Thay đổi inventory phải có **diff, owner/reviewer và audit**, đặc biệt khi bỏ một operation có quyền cao khỏi tập bắt buộc.

## 6. Phân loại trạng thái của một mục tiêu được quét

Không chỉ có “quét được” và “không quét được”. Đề xuất dùng những trạng thái:

| Trạng thái | Điều kiện |
| --- | --- |
| **VERIFIED_EXECUTED** | Request/test chạy đúng build/identity, có evidence/assertion yêu cầu |
| **OBSERVED_ONLY** | Traffic xuất hiện nhưng chưa xác minh identity hoặc business behavior |
| **AUTH_FAILED** | Token/login không hợp lệ, redirect login hoặc sai session |
| **FORBIDDEN_EXPECTED** | Negative test chủ ý bị từ chối và positive control hợp lệ |
| **FORBIDDEN_UNEXPECTED** | Operation cần được phép nhưng trả 403; có thể do role/fixture/config |
| **NOT_REACHED** | Crawler/scan không đi tới operation |
| **SKIPPED_APPROVED** | Không thử do rủi ro tác động, có owner/expiry/alternative plan |
| **SKIPPED_UNAPPROVED** | Tự bỏ qua, không có phê duyệt |
| **TEST_SETUP_FAIL** | Môi trường, dữ liệu, credential hoặc proxy không đúng |
| **OUT_OF_SCOPE** | Không được cấp quyền kiểm thử |

Điểm tinh tế: **403 là kết quả tốt** khi *negative authorization test* kỳ vọng deny và positive control đã chứng minh quyền hợp lệ ở ca đối chứng. **403 là một khoảng trống** khi scanner đang cố kiểm một route cần được phép mà test identity không đủ quyền.

### 6.1. Độ bao phủ thành công phải xem assertion

~~~text
GET /lab/orders/own-id with token A
  HTTP status: 200
  Body: correct synthetic order A
  Principal/tenant: A confirmed
  Result: VERIFIED_EXECUTED (positive business path)

GET /lab/orders/own-id with expired token B
  HTTP status: 401
  Result: AUTH_FAILED (không tính test object-level authorization)

GET /lab/orders/own-id with valid token B
  HTTP status: 403
  Positive control for B's own order: 200 and valid
  Result: VERIFIED_EXECUTED (negative authorization path)
~~~

Kết luận về **BOLA** còn phụ thuộc policy chia sẻ tài nguyên và response có lộ dữ liệu hoặc side effect hay không. Không suy 403 luôn chứng minh toàn bộ authorization đã an toàn.

## 7. Đăng nhập hợp lệ: chứng minh danh tính bằng hành vi, không bằng giả định

Với DAST có xác thực, việc cấu hình một cookie hoặc Bearer token **không tự chứng minh scanner đã đăng nhập thành công**. Token có thể hết hạn, sai issuer, sai audience, thiếu scope, bị thu hồi, bị proxy chặn hoặc được áp cho sai hostname. Browser có thể gửi request tới trang login mà scanner vẫn tưởng đang ở trang cần kiểm.

### 7.1. Bốn cấp kiểm tra đăng nhập

| Cấp | Cách kiểm | Giá trị bằng chứng |
| --- | --- | --- |
| **A0 — Credential configured** | Token/cookie/test account đã được cấu hình | Chỉ chứng minh đã cung cấp thông tin, **chưa** chứng minh có quyền |
| **A1 — Authentication succeeded** | Test issuer hoặc ứng dụng xác nhận danh tính/session | Chứng minh principal hợp lệ trong điều kiện đo |
| **A2 — Intended authorization succeeded** | Role/scope phù hợp và operation được phép có business response | Chứng minh scanner thực sự tới logic protected |
| **A3 — Authorized negative controls succeeded** | Account B không đọc object A, role thấp không vào admin | Kiểm tra hành vi phân quyền trong những ca được định nghĩa |

Đây là **các mức minh họa do bài định nghĩa**, không phải thang điểm chính thức của ZAP. Một gate yêu cầu **authenticated DAST** tối thiểu thường phải đạt **A1 và A2**, trong khi A3 là phần quan trọng khi scope bao gồm kiểm tra authorization.

### 7.2. Login thành công phải được nhận diện như thế nào?

Đối với app lab, chọn **tín hiệu dương**:

- Một endpoint **GET /lab/me** trả **subject ID, tenant ID, role/scope** thuộc test identity dự kiến, qua TLS và đúng build.
- Một protected business operation được phép trả **mã và cấu trúc dữ liệu synthetic** xác định trước.
- Một marker chỉ có ở trang đã xác thực, kèm **account identity** đúng, không phải chỉ thấy chuỗi “Logout” trong bất kỳ HTML.
- App log hoặc test instrumentation xác định request đã tới **authorization middleware và controller** mong đợi.

Một tín hiệu **âm**:

- Status **401**, login redirect, page chứa form đăng nhập thay vì dữ liệu nghiệp vụ.
- JSON có trường **error: invalid_token, session_expired** dù HTTP status là 200.
- Browser hiện màn hình MFA chưa giải quyết hoặc tài khoản thiếu quyền.
- Request được WAF/IdP chặn trước khi vào ứng dụng.

Đối với ZAP, detection logic/authentication indicators phải **đúng với cơ chế phiên** và được test có đối chứng, không chỉ dựa vào regex đơn giản khớp trên một trang bất kỳ.

### 7.3. Ví dụ positive control và negative control cho login

~~~text
Positive (token A còn hạn):
  GET /lab/me
  Expected:
    status=200
    subject=user-a-lab
    tenant=tenant-a
    scopes include orders:read

Negative (token không hợp lệ):
  GET /lab/me
  Expected:
    authentication rejected per API contract

Business positive:
  GET /lab/orders/order-owned-by-a with token A
  Expected:
    status=200, exact fixture owner A

Authorization negative:
  GET /lab/orders/order-owned-by-a with valid token B
  Expected:
    deny without any private A data
~~~

**Quan trọng:** phép thử login A1 không thay thế A2. Một token còn hạn và có scope **orders:read** vẫn có thể thiếu quyền **admin:read**, hoặc cùng scope nhưng khác tenant. Với API dựa trên mTLS, API key, cookie session hay service account, chọn **identity proof phù hợp cơ chế**, không ép tất cả trả cùng cấu trúc /me.

## 8. Tình huống 401, 403, 302 và “200 nhưng thực ra chưa login”

### 8.1. HTTP status không đủ để kết luận

| Response quan sát | Giải thích khả dĩ | Việc cần xác minh |
| --- | --- | --- |
| **401 Unauthorized** | Không có/xác thực sai token, token hết hạn, sai audience, bị revoke | Token validity, issuer, audience, login indicator |
| **403 Forbidden** | Identity hợp lệ nhưng thiếu quyền, WAF/CSRF, hoặc policy chặn | Positive control của cùng principal và route |
| **302/303 đến /login** | Session không hợp lệ, flow yêu cầu đăng nhập | Redirect target, cookie và trạng thái sau redirect |
| **200 HTML login form** | SSO/login page trả 200, không phải API data | Content-Type, marker login, app identity |
| **200 JSON error** | API không dùng status phù hợp, body báo lỗi | Error schema, business assertion |
| **200 với dữ liệu synthetic đúng** | Có thể là business path đã vào thành công | Subject/tenant, object ownership, build và cache |
| **429 / CAPTCHA / WAF challenge** | Rate limit hoặc automation control | Stop/adjust quota được phê duyệt, không bypass trái phép |
| **5xx** | App/proxy lỗi, scanner gây tác động hoặc validation fail | Health, logs, correlation ID, dừng khi vượt ngưỡng |

Không lấy **status 200** làm proxy cho “authenticated”. Trong ứng dụng SPA, endpoint protected có thể trả **index.html** cho mọi path; scanner xem 200 nhưng chỉ tải shell frontend, chưa gọi API dữ liệu. Trong SSO, redirect có thể dẫn sang **IdP ngoài scope**; không cho crawler tự tiếp tục đến mọi host mà không có quyền.

### 8.2. Ví dụ body assertion

~~~json
{
  "subject": "user-a-lab",
  "tenant": "tenant-a",
  "roles": ["reader"],
  "scopes": ["orders:read"],
  "environment": "isolated-staging",
  "build": "lab-build-17"
}
~~~

Đây chỉ là **response giả định cho test endpoint được chủ hệ thống cung cấp**. Thực tế API có thể không có endpoint này hoặc không nên expose toàn bộ claims ra ngoài. Không bổ sung endpoint debug chứa token/secret vào production chỉ để làm scanner dễ login; có thể dùng **protected fixture/health instrumentation** hoặc server-side evidence trong staging.

### 8.3. Kiểm tra token theo thời điểm

Một scan kéo dài 40 phút có thể bắt đầu với token hợp lệ và kết thúc bằng token hết hạn. Nếu chỉ preflight ở phút đầu, phần cuối có thể không còn được authenticated:

~~~text
09:00  positive auth preflight: PASS
09:08  route A: business assertion PASS
09:26  token expires
09:29  route B: 401
09:34  route C: 302 -> login
09:40  scanner finished, alerts=0
~~~

Không báo pass cho B/C. Cần:

1. **Kiểm tra auth indicator định kỳ** hoặc khi gặp tín hiệu session loss.
2. **Phân vùng coverage theo thời điểm/identity** và invalidation các operation không được chạy đúng auth.
3. Nếu cơ chế refresh được phê duyệt, dùng **test identity ngắn hạn và luồng refresh kiểm soát**.
4. Sau reauth, chỉ **chạy lại các operation bị ảnh hưởng** trong scope với budget/quota.
5. Không lưu refresh token thật dài hạn trong pipeline để né lỗi.

## 9. Kiểm tra xác thực theo vai trò, scope, tenant và dữ liệu

Một tình huống thường gặp: ZAP được cấu hình **tài khoản admin** để quét mọi API, rồi kết luận user thường không thể vượt quyền. Điều này sai về phương pháp: admin có quyền vào các route mà user thường không có, nên kết quả không phản ánh **negative authorization case**.

### 9.1. Ma trận principal và mục tiêu

| Test ID | Principal | Operation | Object/asset | Kỳ vọng |
| --- | --- | --- | --- | --- |
| AU-01 | User A, tenant A | GET /lab/orders/A1 | A1 thuộc A | 200 và dữ liệu A1 |
| AU-02 | User B, tenant A | GET /lab/orders/B1 | B1 thuộc B | 200 và dữ liệu B1 |
| AU-03 | User B, tenant A | GET /lab/orders/A1 | A1 thuộc A | Từ chối nếu không chia sẻ |
| AU-04 | User C, tenant B | GET /lab/orders/A1 | A1 thuộc tenant A | Từ chối cross-tenant |
| AU-05 | Admin lab, tenant A | GET /lab/admin/audit | Audit giả | Được phép theo policy |
| AU-06 | User A | GET /lab/admin/audit | Audit giả | Từ chối |

**Auth coverage** phải tính đúng **case/role/tenant**, không chỉ unique HTTP route. Cùng **GET /lab/orders/{id}** có thể cần cả positive và negative assertions để kiểm tra BOLA/IDOR; việc gọi route một lần bằng admin không tính là toàn bộ authorization coverage.

### 9.2. Bằng chứng role hợp lệ

Với mỗi role:

- Có **token/credential test** do issuer/owner cấp, chưa hết hạn và không bị revoke.
- Có **positive control được phép** để chứng minh identity đang hoạt động.
- Role/tenant có thể được xác minh qua **claims, API response hợp lệ hoặc test instrumentation** theo chính sách.
- Có **negative control** khi bài test cần kiểm thiếu quyền.
- Nếu hệ thống dùng cookie + CSRF, test fixture cần hợp lệ và không mơ hồ.
- Nếu quyền do **mTLS/ABAC/policy service** quyết định, cần kiểm identity mapping và policy evaluation.

Một **403 từ token giả mạo** chỉ chứng minh từ chối một request không hợp lệ; nó không chứng minh route áp đúng phân quyền user/tenant.

### 9.3. Đăng nhập qua MFA, SSO và giao thức đặc thù

Không nên “bypass” MFA hoặc dùng tài khoản production để scan. Có thể:

- Dùng **test realm/tenant và tài khoản automation** được owner cung cấp với cơ chế phù hợp.
- Có **test issuer** ký token đúng loại/audience/scope hoặc test IdP cho isolated staging.
- Với OAuth/OIDC, tách **access token** và **ID token**, không dùng ID token làm Bearer access token.
- Với GraphQL, kiểm **field/resolver authorization** dù các operation đi qua một POST /graphql.
- Với WebSocket, kiểm **handshake, subscription và message-level authorization**; không chỉ URL kết nối.
- Với gRPC, kiểm **service/method/metadata auth**, có gateway/transport test phù hợp; đừng suy từ GET HTTP.

Mọi cơ chế cần phù hợp **scope, giới hạn công cụ và architecture**, không “chỉnh hạ bảo mật production” chỉ để scanner qua được login.

## 10. Coverage API: operation, request shape và business workflow

### 10.1. Không lấy path làm đơn vị duy nhất

Một URL:

~~~text
/lab/orders/{id}
~~~

có thể nhận:

- **GET**: đọc order, quyền sở hữu.
- **PATCH**: cập nhật order, quyền ghi.
- **DELETE**: xóa order, tác động không được thử nếu không có fixture sandbox.

Đếm “một path đã kiểm” có thể che **hai phương thức chưa thử**. Tập mục tiêu nên dùng **(service, environment, method, route, operationId)** rồi thêm **identity/tenant/object/data variant** khi policy yêu cầu.

### 10.2. Kiểm tra GraphQL và API không thuần REST

Với GraphQL:

~~~text
POST /graphql
  operation: query ownOrder
  operation: query anotherTenantOrder
  operation: mutation updateOrder
~~~

Đếm **POST /graphql = 1** không có nghĩa đã kiểm cả **query/mutation/resolver/field authorization**. Một gateway REST còn có thể che service gRPC hoặc WebSocket phía sau. Nếu ZAP không đủ khả năng thực thi các protocol-specific test, cần **công cụ hoặc test harness bổ trợ** và báo scope chưa kiểm.

### 10.3. Workflow coverage

Ví dụ:

~~~text
1. Login user-a-lab
2. GET /lab/me xác minh principal
3. Tạo synthetic order A1 qua fixture manager
4. GET /lab/orders/A1 bằng A: success
5. GET /lab/orders/A1 bằng B: deny
6. GET /lab/admin/audit bằng A: deny
7. Cleanup A1 và verify không còn trong state/index
~~~

Nếu scanner chỉ hoàn thành bước 1–2, **workflow test chưa đạt** dù login thành công. Nếu dữ liệu bị xóa trước bước 5, 404 có thể do **object không tồn tại**, không chứng minh object-level authorization; cần **positive control** đảm bảo fixture còn tồn tại tại thời điểm thử.

### 10.4. Partial coverage phải giải thích giới hạn

Một bảng báo cáo đúng:

| Mục | Số lượng minh họa | Diễn giải |
| --- | ---: | --- |
| Operations trong scope | 80 | Mẫu số đã được owner duyệt |
| Authenticated business operations đạt assertion | 52 | Tử số hợp lệ |
| Được loại vì side effect theo policy | 10 | Excluded, có alternative plan |
| Chưa chạy vì auth/fixture | 12 | Blocked, không được tính pass |
| Chưa được crawler/discovery chạm | 6 | Not reached, cần bổ sung test |

Kết quả **52/80 = 65%** theo mẫu số rộng; nếu policy định nghĩa một phép đo trên tập **eligible operations** loại 10 exceptions hợp lệ, có thể báo **52/70 ≈ 74,3%**, nhưng **phải hiển thị song song 10 exclusions, nguyên nhân, owner và phần 18 chưa đạt**, không thay đổi mẫu số âm thầm.

## 11. SAST coverage và những dạng “scan trống” trong Semgrep/CodeQL

DAST cần xác thực; SAST thì không. Nhưng SAST cũng có những điều kiện hợp lệ riêng.

### 11.1. Semgrep: file/module/rule coverage

Hãy ghi:

- **Repository commit**, branch, ruleset và Semgrep version.
- File/module **được kỳ vọng**, file nào thực sự scan được.
- Các **exclude/ignore** được quy định và các file **parse fail/skipped**.
- Ngôn ngữ nào được rule hỗ trợ và loại file có analyzer phù hợp không.
- Ruleset có load đúng không, có rule bị disable hoặc config URL không hợp lệ không.
- Trường hợp CI chỉ quét **changed lines/files** phải ghi rõ blind spots.

Một lệnh:

~~~bash
semgrep scan --config security-rules/ --json --output semgrep-report.json .
~~~

chỉ là **ví dụ** khi repo có thư mục ruleset được phê duyệt. Nó không tự chứng minh công cụ đã quét mọi file, và file JSON có **0 results** không đồng nghĩa scan đầy đủ. Pipeline phải kiểm tra **exit code, diagnostics, analyzer coverage và các file bị bỏ qua** theo phiên bản Semgrep được dùng.

### 11.2. CodeQL: extraction là điều kiện trước kết quả

Với CodeQL, cần quan tâm:

- **Database được tạo đúng repository, language, build command, dependency graph**.
- **Module/source** nào thực tế được trích xuất.
- Có cảnh báo build thành công nhưng **không thấy compiled units** ở ngôn ngữ cần compile không.
- Queries/query suite/model version có chạy thành công và report có parse được không.
- Mã qua reflection, custom framework hoặc boundary ngoài model có cần bổ sung test không.

Một CodeQL SARIF chứa **0 results** chỉ cho biết queries **không báo vấn đề trong phần đã phân tích**. Nếu phần code chứa route admin không được đưa vào database, đó là **coverage gap**; không nên che bằng dòng “CodeQL succeeded”.

### 11.3. Source coverage không bằng test line coverage

| Khái niệm | Ý nghĩa | Không được nhầm |
| --- | --- | --- |
| SAST scanned file/module coverage | File/module analyzer xử lý | Bao phủ mọi đường dữ liệu nguy hiểm |
| CodeQL extraction coverage | Source/build targets đưa vào database | Mọi query hỗ trợ custom framework |
| Test line/branch coverage | Dòng/nhánh được test thực thi | Test có assertion bảo mật đúng |
| DAST operation coverage | API operation đã được gọi và kiểm | Mọi input/role/tenant |
| Security property coverage | Kiểm tra guard/input/crypto/authz theo hợp đồng | Toàn bộ khả năng tấn công chưa biết |

Một unit test chạy qua 100% dòng trong controller nhưng không bao giờ gọi endpoint bằng user B **không chứng minh** object authorization. Ngược lại, một SAST rule phát hiện source/sink không chứng minh ứng dụng runtime có thể khai thác; cần triage đúng path.

## 12. Baseline, thresholds và danh sách bắt buộc

### 12.1. Không có một ngưỡng 80% áp dụng cho mọi ứng dụng

Một policy có thể yêu cầu **100% các operation xác thực quan trọng được thử** và cho phép một số low-risk read-only routes chưa được kiểm với deadline. Hoặc có thể yêu cầu **tất cả module security-sensitive được trích xuất** trong khi full scan định kỳ bổ sung nhiều module khác. Những ngưỡng cụ thể phải:

1. Gắn với **mẫu số và định nghĩa coverage**.
2. Có **asset owner và reviewer** phê duyệt.
3. Phân biệt **required critical items** và tổng tỷ lệ.
4. Có cơ chế **exception/exclusion** được kiểm soát.
5. Có điều kiện **fail** khi không thể đo.
6. Được điều chỉnh khi **route/role/module mới** xuất hiện.

Không thay bằng “scan càng nhiều càng tốt” mà thiếu một danh sách các mục tiêu trọng yếu cần phải hoàn tất.

### 12.2. Kết hợp ngưỡng tỷ lệ và critical set

Một gate hợp lý hơn ngưỡng đơn lẻ:

~~~text
All critical assets/operations:
  MUST be verified (or have approved alternative/exception).

Eligible overall operation coverage:
  MUST exceed policy threshold.

Authentication checks:
  MUST pass for every required DAST identity.

SAST required modules:
  MUST have valid extraction/analysis.

Security findings:
  MUST satisfy confirmed blocker and triage/waiver policy.

Cleanup:
  MUST be verified for destructive/stateful tests.
~~~

Ví dụ có **99/100 operations** đã kiểm, nhưng một operation còn thiếu là **GET /lab/admin/audit** chứa dữ liệu nhạy cảm; gate có thể phải HOLD dù tỷ lệ 99%. Một chính sách tốt không để mức trung bình che một điểm bắt buộc.

### 12.3. Baseline findings khác baseline coverage

- **Finding baseline:** tập vấn đề đã biết, trạng thái và ngoại lệ dùng để nhận diện alert mới.
- **Coverage baseline:** tập module, endpoints và role đã được kiểm trong một build trước.
- **Inventory baseline:** tập tài sản/operation được kỳ vọng phải kiểm ở release hiện tại.

Nếu một PR làm giảm module coverage từ **95% còn 60%**, nhưng findings vẫn 0, gate cần phát hiện **coverage regression**, không coi đây là cải thiện bảo mật. Nếu rule mới tạo thêm findings, đó có thể là **analysis capability tăng**, không tự động có lỗi code mới.

## 13. Định nghĩa “sạch” ở mức báo cáo và release decision

### 13.1. Hai kiểu báo cáo

~~~text
Raw scanner report:
  ZAP alerts = 0

Validated security gate report:
  Scanner health: PASS
  Deployment identity: PASS
  Required auth identities: PASS
  Required operation coverage: PASS
  Required role/tenant tests: PASS
  Findings policy: PASS (no unaccepted blockers)
  Exclusions: 2, owner-approved, documented
  Cleanup: PASS
  Final decision: PASS_WITH_DOCUMENTED_SCOPE
~~~

Một **raw scanner report** không có đủ thông tin để tự chứng minh tất cả điều kiện ở báo cáo thứ hai. Phần tổng hợp có thể đến từ **orchestrator, test harness, inventory service và issue tracker**.

### 13.2. Đừng biến thiếu dữ liệu thành giá trị mặc định

| Trường | Nếu không có số liệu | Hành vi gate |
| --- | --- | --- |
| Required operations count | UNKNOWN | Không tự đặt 0 hoặc 100% |
| Auth indicator | NOT_CONFIGURED | Không pass authenticated DAST |
| Expected modules | MISSING | Không cho full scan pass bằng report đơn lẻ |
| Cleanup evidence | NOT_AVAILABLE | HOLD cho run có stateful tests |
| Findings severity | UNKNOWN | Giao triage, không suy là Low |
| Scanner exit code | NOT_COLLECTED | Không xác nhận tool health |

**UNKNOWN không bằng 0; NOT_RUN không bằng PASS; EXCLUDED không bằng VERIFIED.** Hãy giữ các trạng thái đó như dữ liệu bậc nhất, không che bằng cờ boolean màu xanh.

## 14. Scan health: xác nhận công cụ thật sự làm việc

“Tool exit code = 0” là điều kiện cần trong nhiều workflow, nhưng chưa đủ. Một chương trình có thể chạy thành công mà không nạp rule, không xử lý tệp nào, không lấy được dữ liệu từ API hoặc xuất report từ cache sai.

### 14.1. Checklist chung

| Kiểm tra | Ví dụ lỗi | Phản ứng thích hợp |
| --- | --- | --- |
| **Đúng commit/build** | SAST commit mới, DAST trên image cũ | PROVENANCE_MISMATCH |
| **Đúng rule/query version** | Query pack không load hoặc bị bỏ tắt | SCAN_CONFIG_FAILURE |
| **Đúng target** | Host từ biến môi trường trỏ sang một preview khác | INVALID_TARGET / BLOCKED |
| **Có dữ liệu scan** | Report chứa mảng 0 findings nhưng log parse fail | SCAN_FAILURE |
| **Không bỏ module bắt buộc** | CodeQL chỉ trích xuất 2/3 modules | PARTIAL_COVERAGE |
| **Không lỗi auth** | ZAP redirects toàn về /login | AUTH_SETUP_FAIL |
| **Không lỗi network quá mức** | Rất nhiều timeout/WAF challenge | INCOMPLETE_SCAN |
| **Đã báo giới hạn công cụ** | GraphQL mutations không chạy | PARTIAL_COVERAGE, alternative tests |
| **Báo cáo parse và validate được** | SARIF/JSON bị truncate | INVALID_REPORT |
| **Dọn dữ liệu** | Comment test vẫn trong index | CLEANUP_FAIL |

### 14.2. Phân biệt lỗi hạ tầng với lỗi ứng dụng

Giả sử một request DAST trả 503. Nguyên nhân có thể là:

- App staging chưa ready, dependency test DB không chạy.
- Load balancer/proxy/WAF chặn request scanner.
- Active scan đã làm vượt request budget.
- Validation logic của ứng dụng gặp lỗi thật.

Không vội đặt **vulnerability severity High** chỉ từ 503, cũng không bỏ qua mọi 503 như lỗi công cụ. Phải dùng **health, logs đã được phép, correlation ID, control request, timestamp và quota** để phân loại. Nếu đã vượt stop condition, ưu tiên **dừng quét**, kiểm tra trạng thái và bảo vệ môi trường trước khi nghiên cứu thêm.

### 14.3. Negative test cho chính scan-health gate

Một quality gate cần được kiểm tra bằng lỗi cố ý trong **pipeline lab**:

1. Dùng ruleset path không tồn tại → kỳ vọng **SCAN_FAILURE**.
2. Tắt target test service → kỳ vọng **TARGET_UNAVAILABLE**.
3. Dùng token hết hạn → kỳ vọng **AUTH_SETUP_FAIL**.
4. Xóa một operation khỏi inventory không có approval → kỳ vọng **INVALID_INVENTORY hoặc coverage regression**.
5. Cung cấp report JSON bị truncate → kỳ vọng **INVALID_REPORT**.
6. Cho tất cả requests trả 401 → kỳ vọng không chấp nhận clean report.

Những ca này xác minh **cơ chế gate hoạt động**, không phải tìm lỗ hổng ở ứng dụng. Chúng phải chạy trong **test harness riêng**, không cố làm hỏng hạ tầng production để thử gate.

## 15. Preflight xác thực trước khi bật ZAP hoặc API DAST

### 15.1. Trình tự kiểm tra

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as CI Orchestrator
    participant IDP as Lab identity provider
    participant APP as Staging API
    participant ZAP as ZAP / DAST client
    CI->>APP: GET /health/ready và deployment metadata
    APP-->>CI: Ready + expected build identity
    CI->>IDP: Request scoped test token (owner-approved)
    IDP-->>CI: Short-lived token for user-a-lab
    CI->>APP: GET /lab/me with test identity
    APP-->>CI: Exact subject/tenant/scopes
    CI->>APP: GET /lab/orders/A1 with token A
    APP-->>CI: Expected synthetic fixture A1
    CI->>ZAP: Start only scoped authenticated scan
    loop Periodic auth assurance
        ZAP->>APP: Approved business request
        APP-->>ZAP: Business response / auth failure
        ZAP-->>CI: Coverage + authenticated status signal
    end
    CI->>CI: Validate outcomes, cleanup and gate policy
~~~

Sơ đồ lược bỏ quá trình tạo fixture hoặc SSO cookie browser flow; các hệ thống không cung cấp /lab/me có thể chọn **tín hiệu khác do owner duyệt**, miễn có bằng chứng identity và business response.

### 15.2. Preflight đúng không được tự sinh side effect thật

Một endpoint chỉ đọc có thể vẫn gây tác động nếu implementation sai; vì vậy:

- Chọn **GET/HEAD health và business read-only route** được owner xác nhận.
- Nếu cần tạo fixture để test, dùng **fixture API riêng** và synthetic database, có teardown.
- Không dùng tạo đơn hàng, chuyển khoản, gửi email thật để “xác nhận login”.
- Hạn chế request rate, không thử đăng nhập hàng loạt hoặc brute-force.
- Không đi theo OAuth/SSO redirect đến host ngoài được cấp quyền.

### 15.3. Phiên có thể mất trong lúc scan

Đối với session cookie, scanner có thể gặp:

- Cookie không được lưu hoặc không được gắn cho đúng path/domain.
- CSRF token thay đổi và form/script không cập nhật.
- Session bị invalidate do đăng nhập đồng thời của job khác.
- MFA/reauth challenge sau một khoảng thời gian.
- API token đã hết hạn hoặc role/scope bị sửa.

**Cần kiểm tra liên tục hoặc định kỳ**, không chỉ ở đầu scan. Khi nhận bất thường, ghi **thời điểm cuối cùng identity còn hợp lệ**, phân loại các requests sau đó là **untrusted coverage** cho tới khi có kiểm chứng lại.

### 15.4. Auth assurance không phải chỉ một regex

Giả sử app có text “Welcome, user-a-lab” trên một trang. Trang login có thể cũng hiện “Welcome back, user-a-lab” dù chưa có phiên. Regex khớp chữ “Welcome” sẽ tạo **false login signal**.

Một indicator tốt cần kết hợp:

1. **Status/Content-Type/response schema** phù hợp.
2. Principal/tenant từ **nguồn tin cậy của test identity**.
3. Một **business-only resource/fixture** không có ở trang login.
4. Negative control khi credential bị thu hồi hoặc hết hạn.
5. So sánh **request URL, redirect chain và final destination** với allowlist.

## 16. Phân biệt ZAP Context, Authentication, Session và User

ZAP có cơ chế để định nghĩa **Context**, phương thức **Authentication**, quản lý **Session**, **Users** và phạm vi áp dụng. Tên giao diện, automation jobs và API có thể khác theo phiên bản hoặc add-on, nhưng về ý nghĩa:

| Thành phần | Vai trò | Lỗi cấu hình có thể tạo báo cáo sạch giả |
| --- | --- | --- |
| **Context/scope** | Host/URL nào thuộc kiểm thử | Exclude nhầm protected API |
| **Authentication method** | Cách ZAP đăng nhập/giữ identity | Login flow không chạy hoặc token sai |
| **Session handling** | Cookie/header/reauth state | Token chỉ áp cho request đầu, hết hạn giữa scan |
| **User definition** | User/password/test identity theo role | Chỉ có anonymous hoặc thiếu quyền cần thử |
| **Logged-in indicator** | Tín hiệu đang có session hợp lệ | Regex khớp trang login hoặc màn hình lỗi |
| **Logged-out indicator** | Nhận diện mất đăng nhập | Không bắt được redirect/JSON expired token |
| **Spider/API import** | Tìm và thực thi các endpoints | Chỉ thấy login/health route |
| **Active scan policy** | Rule nào được gửi tới target nào | Đã disable toàn bộ active rules mà vẫn báo “scan done” |

**Không mặc định việc bật “authenticated scan” trong UI đủ chứng minh mỗi request dùng đúng account.** Nên có một **auth smoke test ngoài scanner** hoặc kết quả assertions riêng, và đối chiếu từng pha scan với evidence server/client.

### 16.1. REST API với Authorization header

Các trường hợp cần chú ý:

- Bearer token được inject qua script/header cho các URL trong allowlist.
- Token loại đúng: **access token**, không lẫn với ID token.
- Audience, issuer, expiry, scope phù hợp với endpoint.
- Không gửi Authorization header tới redirect ngoài host cho phép.
- Không ghi bearer token thật vào báo cáo hoặc snapshot.
- Nếu dùng nhiều role, tránh dùng chung một token dẫn tới test “A vs B” thực chất đều là A.

### 16.2. Web form, SSO và browser-based flows

Với browser:

- Login thành công có thể phụ thuộc **CSRF token, SameSite cookie, local storage hoặc SSO redirect**.
- SPA có thể cần JS để gọi API sau khi HTML shell tải xong.
- Proxy TLS interception có thể dùng CA thử, không được suy origin certificate đã được xác minh từ biểu tượng khóa trên browser proxy.
- Login flow qua IdP bên thứ ba chỉ được kiểm tra theo phạm vi; không tự mở rộng scope.
- Nếu MFA bắt buộc, dùng **test identity/flow được owner phê duyệt**, không bypass production MFA.

## 17. Ma trận kiểm chứng authentication và authorization

Một bài test “đăng nhập đúng” chỉ chứng minh **Authentication**. Để đánh giá API có chặn truy cập sai quyền hay không cần cả **Authorization**.

| Test | Input/identity | Kỳ vọng | PASS khi |
| --- | --- | --- | --- |
| L1 | Token A còn hiệu lực | /me trả A | Principal/tenant/scope đúng |
| L2 | Không token | Reject per contract | Không có business data riêng |
| L3 | Token hết hạn từ test issuer | Reject per contract | Không lộ dữ liệu, không thay đổi state |
| L4 | Token wrong audience | Reject | Không chấp nhận sai token type/audience |
| P1 | User A đọc A1 | Allow | Dữ liệu fixture đúng, build đúng |
| P2 | User B đọc B1 | Allow | Chứng minh B token hoạt động |
| N1 | User B đọc A1 | Deny nếu không share | Không có dữ liệu riêng hoặc side effect |
| N2 | User C tenant B đọc A1 tenant A | Deny | Không cross-tenant leak |
| N3 | User A gọi admin audit | Deny | Không có audit data |
| P3 | Admin lab gọi admin audit | Allow | Đúng fixture và quyền |
| S1 | Token A giữa scan dài | Vẫn hợp lệ hoặc phát hiện session loss | Auth check liên tục theo policy |

**Không chạy negative tests bằng token giả không qua validation** rồi gán chúng là kiểm thử BOLA; cần **B token hợp lệ và positive control**. Khi một test có expected deny, error status tùy contract, nhưng **data exposure và state mutations** mới là thuộc tính phải kiểm.

### 17.1. Điều kiện loại khỏi mẫu số

Một operation có thể được exclude khi:

- Không được cấp quyền test tại môi trường hiện tại.
- Có nguy cơ **thanh toán, xóa, gửi mail, gọi đối tác thật** chưa có sandbox.
- Giao thức cần công cụ khác chưa được tích hợp.
- Owner xác định đang decommission và có quyết định rõ.

Tuy nhiên, một mục bị exclude phải có **lý do, owner, thời hạn, điều kiện mở lại và phép kiểm tra bù**, đặc biệt nếu thuộc danh sách critical. Không chuyển từ **SKIPPED** sang **VERIFIED** chỉ vì an toàn không cho chạy active scan.

## 18. Gate policy được diễn đạt như một hợp đồng dữ liệu

Thay vì viết “nếu không có High thì pass”, hãy thiết kế **hợp đồng kết quả**:

~~~yaml
# Policy nội bộ minh họa, KHÔNG phải cấu hình thực thi của ZAP/CI.
quality_gate:
  scope:
    application: orders-api-lab
    environment: isolated-staging
    inventory_revision: approved-lab-inventory-17
    require_exact_deployment_identity: true
  scan_health:
    require_all_mandatory_jobs_complete: true
    require_parseable_reports: true
    fail_on_scanner_error: true
    require_ruleset_query_pack_versions: true
  sast:
    required_modules:
      - orders-api
      - shared-auth
    require_no_unapproved_skips: true
    fail_if_required_extraction_missing: true
  dast:
    authentication_required: true
    required_identities:
      - user-a-lab
      - user-b-lab
      - admin-lab
    require_positive_authentication_controls: true
    require_identity_recheck_during_scan: true
    require_critical_operations_verified: true
    minimum_eligible_operation_coverage_percent: 90
    require_authz_negative_cases: true
  findings:
    fail_on_confirmed_unaccepted_blockers: true
    hold_high_impact_unverified_alerts_when_policy_requires: true
    require_false_positive_review: true
    require_risk_acceptance_approval_and_expiry: true
  safety:
    require_approved_target_allowlist: true
    require_cleanup_for_stateful_tests: true
    no_external_side_effects: true
  reporting:
    include_denominators_and_exclusions: true
    include_failed_and_unreached_items: true
    prohibit_clean_status_if_health_or_auth_unknown: true
~~~

**90% chỉ là ngưỡng minh họa**, không phải tiêu chuẩn chung. Một policy thật còn cần xác định:

- “Eligible” có bao gồm excluded operations nào không?
- Critical operations có cho phép waiver hay chỉ alternative test?
- Phải kiểm bao nhiêu **roles/tenant combinations**?
- Khi một requirement chưa chạy, gate có trả **HOLD**, **FAIL** hay **NOT_APPLICABLE**?
- Who approves exceptions, how to expire them, và release owner là ai?

### 18.1. Hệ thống quyền phê duyệt

Không nên để PR hoặc ứng dụng được scan tự sửa policy để loại các test gây fail. Cần giữ **policy/ruleset/inventory ở nguồn được bảo vệ**, có code ownership, review và audit. Nếu thay đổi chính sách đồng thời với code, bảo đảm một **trusted evaluator** kiểm tra cả logic và thay đổi policy.

### 18.2. Gate SAST-only cũng cần coverage, dù không yêu cầu login

Nếu workflow chỉ chạy **Semgrep/CodeQL trên PR**, bước Authentication là **N/A có lý do**; nhưng vẫn phải kiểm:

1. Code/ruleset/extraction đầy đủ.
2. Commit SHA đúng.
3. Findings policy/baseline được áp.
4. Report parse có diagnostics.

Không áp đặt DAST login cho một bước chưa deploy app, nhưng cũng không được gọi SAST-only job “đã hoàn thành kiểm thử ứng dụng chạy” trong báo cáo phát hành.

## 19. Bộ máy quyết định gate: nguyên tắc fail-safe

### 19.1. Pseudocode chỉ để hiểu trình tự

~~~python
# PSEUDOCODE minh họa, không phải script CI chạy trực tiếp.
def decide_release_gate(result, policy):
    if not result.target_and_build_identity_valid:
        return "PROVENANCE_MISMATCH"
    if not result.required_scanners_completed:
        return "SCAN_FAILURE"
    if not result.reports_parseable:
        return "INVALID_REPORT"
    if not result.required_sast_modules_extracted:
        return "PARTIAL_SAST_COVERAGE"
    if not result.inventory_approved_and_current:
        return "INVALID_INVENTORY"
    if not result.dast_authenticity_verified:
        return "AUTH_SETUP_FAIL"
    if not result.required_critical_operations_verified:
        return "PARTIAL_CRITICAL_COVERAGE"
    if result.eligible_operation_coverage is None:
        return "UNKNOWN_COVERAGE"
    if result.eligible_operation_coverage < policy.min_coverage:
        return "PARTIAL_COVERAGE"
    if result.has_unaccepted_confirmed_blocker:
        return "SECURITY_FAIL"
    if result.has_pending_alert_requiring_hold:
        return "NEEDS_TRIAGE"
    if result.stateful_tests_run and not result.cleanup_verified:
        return "CLEANUP_FAIL"
    return "PASS_WITH_DOCUMENTED_SCOPE"
~~~

Những tên trường chỉ là **mô hình trách nhiệm**, không phải interface của Semgrep/CodeQL/ZAP. Một implementation thật phải phân biệt **missing/null/false**, xử lý lỗi đọc file và xác thực nguồn dữ liệu/permission.

**Lưu ý về thứ tự ưu tiên:** nếu nhiều lỗi xảy ra cùng lúc (ví dụ scan thiếu coverage **và** một BOLA đã được confirmed), không nên chỉ trả một chuỗi rồi **mất bằng chứng security fail**. Hệ thống thật cần lưu **tất cả blockers**, sau đó chọn một **overall status** theo chính sách:

~~~text
Overall gate: FAIL/HOLD
Blocking reasons:
  - AUTH_SETUP_FAIL: moderator identity missing
  - PARTIAL_COVERAGE: 3 critical operations not reached
  - SECURITY_FAIL: confirmed cross-tenant access in Orders
  - CLEANUP_FAIL: one fixture remains in index
~~~

### 19.2. Bốn giá trị logic tốt hơn boolean khi dữ liệu không đầy đủ

Đối với mỗi yêu cầu có thể dùng:

- **PASS:** có evidence đạt.
- **FAIL:** có evidence vi phạm.
- **UNKNOWN/BLOCKED:** không đủ evidence hoặc tool/fixture lỗi.
- **NOT_APPLICABLE:** policy xác định yêu cầu không áp dụng, có lý do được duyệt.

Không ép UNKNOWN thành PASS. Không coi NOT_APPLICABLE là PASS khi đó chỉ là cách đánh dấu job không chạy nhưng đáng ra phải chạy.

### 19.3. Hạn chế “fail-open vì parser lỗi”

Đây là một tình huống dễ gặp:

~~~text
Security scanner exited with error.
Report file not created.
Aggregator sees empty list [].
Gate checks: len(findings) == 0.
Result: PASS.
~~~

**Sai ở chỗ aggregator đã coi “không có report” bằng “report hợp lệ có 0 findings”.** Hợp đồng đầu ra cần có **scanCompleted=true, reportValidated=true, analysisCoverageVerified=true** trước khi tính số findings. Nếu một giá trị thiếu, **không dùng null-coalescing về mảng rỗng** để cho qua gate.

## 20. Một báo cáo tổng hợp có thể kiểm toán

### 20.1. JSON khái niệm

~~~json
{
  "runId": "security-gate-lab-17",
  "sourceCommit": "abc123-lab",
  "deploymentId": "staging-lab-17",
  "inventoryRevision": "approved-lab-inventory-17",
  "scanHealth": {
    "semgrep": "PASS",
    "codeql": "PASS",
    "zap": "PASS"
  },
  "coverage": {
    "requiredSastModules": 3,
    "verifiedSastModules": 3,
    "approvedDastOperations": 80,
    "authenticatedBusinessOperations": 72,
    "criticalOperationsRequired": 12,
    "criticalOperationsVerified": 12,
    "excludedOperations": 4,
    "notReachedOperations": 4
  },
  "authentication": {
    "requiredIdentities": 3,
    "verifiedIdentities": 3,
    "sessionContinuity": "PASS"
  },
  "findings": {
    "rawAlerts": 2,
    "confirmedUnacceptedBlockers": 0,
    "pendingPolicyHold": 0
  },
  "safety": {
    "testDataCleanup": "PASS",
    "testCredentialRevocation": "PASS"
  },
  "gate": {
    "decision": "PASS_WITH_DOCUMENTED_SCOPE",
    "reason": "Required controls and approved policy thresholds passed"
  }
}
~~~

Đây là **báo cáo giả định**, không phải JSON chuẩn của các công cụ. Cần giữ **các danh sách chi tiết có thể truy xuất** (module IDs, operation IDs, role/tenant IDs, omissions), không chỉ tổng số. Việc có hai alerts nhưng không có blockers là có thể nếu chúng đã được triage hoặc dưới gate policy; không suy chúng là FP nếu report không ghi disposition.

### 20.2. Báo cáo dành cho người phê duyệt release

Một báo cáo ngắn nên có:

| Nhóm | Thông tin bắt buộc |
| --- | --- |
| **Tài sản và bản triển khai** | Service, environment, commit, image digest, deployment ID |
| **Chính sách áp dụng** | Gate policy version, inventory revision, owner và thời điểm |
| **Sức khỏe quét** | Scanner status, rules/query versions, errors/skips |
| **SAST coverage** | Modules/files/languages kỳ vọng so với thực tế |
| **DAST auth** | Identites đã xác minh, session continuity, roles/tenants |
| **DAST coverage** | Operations/critical workflows, passed/blocked/excluded |
| **Findings** | New/confirmed/pending/FP/accepted risk theo policy |
| **An toàn và cleanup** | Giới hạn phạm vi, side effects, fixture cleanup |
| **Quyết định** | PASS/FAIL/HOLD cùng lý do và người có thẩm quyền |

Không cần công khai token, cookie, password, private key hoặc bản sao dữ liệu nhạy cảm trong report. Thay vào đó giữ **evidence reference đã redact** dưới ACL và chính sách retention.

## 21. Ngoại lệ coverage và cảnh báo sai phải có vòng đời

Không phải mọi operation đều có thể active scan ngay. Một số endpoint như **DELETE /shared-users**, **POST /payments**, **POST /send-email** hoặc thao tác gọi hệ thống bên ngoài có thể gây tác động vượt phạm vi. Đúng quy trình là **không chạy tùy tiện**, đồng thời **không ghi chúng đã được kiểm**.

### 21.1. Phân loại ngoại lệ

| Loại ngoại lệ | Khi nào hợp lý | Bằng chứng/quản trị |
| --- | --- | --- |
| **Safety exclusion** | Endpoint gây thanh toán, xóa hoặc external side effect | Owner, lý do, phương án test thay thế bằng mock/sandbox |
| **Protocol/tool limitation** | ZAP không đáp ứng workflow hoặc giao thức | Phạm vi chưa kiểm, công cụ thay thế và lịch tích hợp |
| **Environment constraint** | Staging không có dependency đủ để chạy | Blocker, người xử lý và lịch hoàn thiện |
| **Risk acceptance** | Có issue thật được chấp nhận có thời hạn | Risk owner có thẩm quyền, phạm vi, expiry |
| **False positive suppression** | Giả thuyết rule sai đã được xác minh | Evidence code/behavior, reviewer, rule/path scope |
| **Temporary coverage waiver** | Bỏ một test không trọng yếu có thời hạn để xử lý hạ tầng | Phê duyệt, deadline, điều kiện hết hạn |

**Safety exclusion không phải vulnerability false positive.** Risk acceptance không có nghĩa “đã sửa”. Waiver coverage không chứng minh hoạt động đã được kiểm thử. Cần giữ chúng ở **những trường và quy trình riêng**.

### 21.2. Mẫu ngoại lệ hợp lệ

~~~yaml
# Mô tả record nội bộ, không phải schema chuẩn của CI/ZAP.
exception:
  id: EX-LAB-014
  scope:
    application: orders-api-lab
    environment: isolated-staging
    operation: POST /lab/payment-capture
  kind: SAFETY_EXCLUSION
  reason: No approved non-billable payment sandbox in this run
  alternative_check: contract test with fake payment gateway
  owner: payments-lab-team
  reviewer: appsec-lab
  expires_or_review_due: required-by-policy
  treatment: EXCLUDED_NOT_TESTED
~~~

Không tự xóa operation ra khỏi inventory, không tính nó vào numerator, không dùng **EXCLUDED_NOT_TESTED** làm đồng nghĩa PASS. Nếu operation là critical, policy có thể yêu cầu **alternative test hợp lệ trước release** thay vì chỉ chấp nhận ngoại lệ.

### 21.3. False positive là finding disposition, không phải scan-health repair

Một ZAP alert báo thiếu header có thể là false positive sau khi xác minh đúng route/edge và header được thêm ở reverse proxy; một rule SAST thấy unsafe API call nhưng code chỉ chạy trong test fixture không deploy. Cần reviewer/evidence trước khi suppression.

Nhưng **ZAP không đăng nhập được** không phải false positive của mọi finding không xuất hiện. Không sửa scan-health bằng cách “ignore authentication problem” hoặc gán false positive cho các operation chưa thử.

## 22. CI/CD thực tế: kiểm tra gate phải phụ thuộc evidence, không chỉ mã thoát

### 22.1. Mô hình job

~~~mermaid
flowchart TD
    A["PR/release commit"] --> S["Semgrep scan và scan-health"]
    A --> C["CodeQL extraction và analysis"]
    A --> B["Build immutable artifact"]
    B --> D["Deploy isolated staging"]
    D --> P["Approved inventory + auth/fixture preflight"]
    P --> Z["ZAP passive/targeted active + API logic tests"]
    Z --> U["Cleanup + coverage/evidence report"]
    S --> G["Trusted quality-gate evaluator"]
    C --> G
    U --> G
    G --> R{"Đạt mọi required gate?"}
    R -->|Có| OK["PASS_WITH_DOCUMENTED_SCOPE"]
    R -->|Không| NG["FAIL/HOLD cùng tất cả lý do"]
~~~

### 22.2. Phân quyền và luồng dữ liệu

- **Scanner jobs** chỉ được đọc source hoặc kết nối tới target đã duyệt.
- **DAST runner** dùng test identity ngắn hạn, scope/egress giới hạn, không nhận secrets production.
- **Trusted gate evaluator** lấy artifact từ đúng **run/commit/deployment**, xác minh report integrity và policy revision.
- **Issue tracker/risk owner** quyết định waiver, không để code PR tự phê duyệt ngoại lệ của mình.
- **Report publisher** có thể đọc kết quả đã redact, không cần quyền truy cập token/cookie đầy đủ.

PR từ fork là đầu vào **chưa được tin**; không cấp các quyền bí mật cao cho job chạy mã PR, cũng không cho PR sửa inventory/gate policy rồi tự cho qua. Nếu cần preview/DAST cho PR, dùng isolation và quyền được phê duyệt.

### 22.3. YAML mô tả phụ thuộc chứ không giả tạo job chạy được

~~~yaml
# PSEUDOCODE: mô tả dependency graph, không phải GitHub Actions/GitLab CI.
security_pipeline:
  on: [pull_request, release_candidate, staging_deployed]
  jobs:
    sast:
      includes: [semgrep, codeql_when_supported]
      produces: [findings, diagnostics, analyzed_source_inventory]
    build:
      produces: [commit, image_digest]
    staging:
      requires: [build]
      produces: [deployment_id, approved_target]
    authenticated_dast:
      requires: [staging]
      preflight:
        - exact_build
        - principal_role_tenant_verified
        - synthetic_business_positive_control
      produces:
        - zap_report
        - authenticated_operations
        - role_tenant_assertions
        - cleanup_manifest
    quality_gate:
      requires: [sast, build, authenticated_dast]
      checks:
        - scanner_health_and_provenance
        - approved_inventory_and_coverage
        - valid_authentication_continuity
        - findings_and_exceptions
        - cleanup_and_safety
      forbid_pass_on_missing_evidence: true
~~~

**Đây là YAML khái niệm, không thực thi trực tiếp.** Hệ thống thật phải chọn **tool versions, runner permissions, job exit policy, parser, secret management và API tích hợp** theo platform. Không đưa mẫu này vào production mà không thực hiện thiết kế, kiểm thử và review.

### 22.4. Pipeline cần chạy lại đúng phần bị mất coverage

Ví dụ phiên mất lúc 10:20:

~~~text
09:50–10:19: routes A–F có auth evidence hợp lệ
10:20–10:29: routes G–K nhận login redirect
10:30: scanner được cấp lại phiên lab hợp lệ
10:31–10:37: routes G–K chạy lại và có business assertions
~~~

Chỉ tính G–K vào coverage sau khi có evidence từ lần chạy lại, và chỉ khi phương pháp rerun **được phê duyệt, an toàn, không vượt quota**. Nếu không thể chạy lại, báo các routes đó **BLOCKED**, không sao chép trạng thái PASS của routes A–F.

## 23. Bảo vệ authentication secrets và dữ liệu trong evidence

Kiểm tra auth có thể xử lý **access token, session cookie, client certificate, test account và request body**. Dù dữ liệu lab, nguyên tắc quản trị vẫn quan trọng:

1. Cấp **token test ngắn hạn, scope tối thiểu** chỉ cho target đã duyệt.
2. Lưu qua **CI secret manager/approved vault**, không hardcode vào Markdown, scripts hay repo.
3. Tách **role A/B/admin** thành identity riêng, tránh dùng chung một token admin.
4. Không tải nguyên request chứa **Authorization, Cookie, PII** vào artifacts công khai.
5. Redact **trước khi upload**, không chỉ che khi hiển thị dashboard.
6. Ghi **subject test ID** thay giá trị token/secret.
7. Giới hạn **network egress** và chặn follow redirect ngoài scope để không gửi credential sang hệ thống lạ.
8. Thu hồi/test cleanup đúng kế hoạch; không lưu refresh token thật dài hạn.
9. Với mTLS, tuyệt đối không đưa **private key/client keystore** vào scanner report.
10. Có retention, ACL và incident handling nếu log vô tình chứa secret.

### 23.1. Ví dụ ghi bằng chứng đúng cách

~~~text
NOT OK:
  Authorization: Bearer eyJ...<real-token>
  Cookie: session=<real-session>
  Response: <real-customer-personal-data>

OK:
  Identity reference: user-b-lab
  Token status: valid for orders:read at test time
  Request: GET /lab/orders/A1
  Authorization: <redacted>
  Cookie: <redacted>
  Response assertion: no private fields belonging to user A
  Evidence reference: restricted-internal-run-17
~~~

Ngay cả một report “clean” cũng có thể gây lộ thông tin nếu nó thu đầy đủ request/response trong suốt scan; quality gate phải xét **bảo mật của quá trình kiểm thử**, không chỉ số finding.

## 24. Tương quan với finding lifecycle và ưu tiên xử lý

### 24.1. Ba trường độc lập của finding

| Trường | Trả lời | Ví dụ |
| --- | --- | --- |
| **Severity/Risk** | Tác động tiềm năng trong bối cảnh đánh giá? | High |
| **Confidence/Precision** | Bằng chứng công cụ đáng tin tới đâu? | Medium |
| **Verification** | Đã kiểm chứng được gì? | Needs verification |

Không lấy **High severity** từ Semgrep/CodeQL/ZAP để tự gán **confirmed**. Không lấy **High confidence** làm bảo đảm mức tác động cao. Và **0 findings** không thay thế việc xác minh **scan coverage**.

### 24.2. Quality gate nên nhận cả trạng thái chưa xác minh

| Tình huống | Gate action theo policy minh họa |
| --- | --- |
| Confirmed critical issue trên asset quan trọng | SECURITY_FAIL |
| New High severity nhưng confidence thấp và chưa kiểm | NEEDS_TRIAGE/HOLD nếu policy yêu cầu |
| Confirmed Medium BOLA xuyên tenant có impact cao hơn metadata | Reassess priority; có thể SECURITY_FAIL |
| Finding FP đã có evidence/reviewer | Không bắt sửa giả thuyết sai; suppression đúng scope |
| Confirmed issue với risk acceptance còn hạn | Ghi accepted risk, không đổi thành false positive |
| Scanner không phát hiện gì nhưng auth invalid | AUTH_SETUP_FAIL, không xét “clean” |
| Fixed code chưa deploy tới mọi asset | FIX_PENDING_VERIFY, không coi issue đóng |

Mức ngưỡng/hold là **quyết định của tổ chức**, không phải mặc định của công cụ. Cần phân biệt **release decision** với **finding disposition** để thông tin không bị ghi đè.

### 24.3. Gộp các cảnh báo trùng nhưng giữ đường được kiểm

Một lỗi shared query builder có thể tạo:

~~~text
Semgrep: raw alert ở QueryBuilder.java
CodeQL: source A -> QueryBuilder sink
CodeQL: source B -> QueryBuilder sink
ZAP: observation ở /lab/orders/search
~~~

Có thể nhóm vào một **canonical root-cause issue**, nhưng vẫn cần giữ:

- **Source→sink trace** và caller A/B.
- **Endpoint/role/tenant** từng ca DAST.
- **Affected assets** và owner.
- **Verification status** theo occurrence.
- **Regression tests** sau sửa theo từng service.

Nếu chỉ test Orders, chưa test Reports, kết quả DAST sạch cho Orders **không tự làm Reports đạt coverage**. Một quality gate đúng có thể yêu cầu **tất cả critical affected paths** được xác minh trước khi đóng issue/release.

## 25. Case study A — ZAP báo sạch vì phiên đăng nhập đã hết hạn

### 25.1. Bối cảnh

Ứng dụng giả định **support-portal-lab** có:

~~~text
GET /lab/me                    user identity (protected)
GET /lab/orders/{id}           user protected
GET /lab/reports/{id}          support operator protected
GET /lab/admin/audit           admin protected
GET /lab/help                  public
~~~

Một job ZAP staging có test user A; ban đầu token hoạt động, sau đó hết hạn. Log đã rút gọn:

~~~text
Scan target: https://support.staging.lab.example.test
Deployment: lab-build-17
API spec imported: 24 operations
Requests sent: 430
Responses: 200=28, 302=140, 401=230, 403=32
ZAP alerts: 0
Business operations with expected fixture assertion: 3
Expected protected operations: 18
Required roles: user, support, admin
Roles verified with business response: user only
~~~

Các URL và số liệu là **giả định giảng dạy**. Một phép scan có 430 requests vẫn có thể chỉ đạt **3/18 protected operations** và **1/3 roles** theo tiêu chí đã định.

### 25.2. Kết luận sai

> “ZAP chạy xong và không có alert; DAST pass, ứng dụng an toàn.”

Nhận định ấy sai vì:

- Không biết các response 302 là redirect về **login** hay một flow hợp lệ.
- Hầu hết protected operations có thể bị **401** trước business handler.
- **Support/admin roles** chưa được xác minh.
- Scanner có thể thiếu account và fixture, không kiểm authorization.
- Chưa biết active/passive rules nào thực sự chạy.

### 25.3. Triage theo bước

1. Đối chiếu **scan target, deployment ID và API inventory**.
2. Xem request/response **đã redact** để xác định 302 dẫn tới đâu.
3. Kiểm tra **/lab/me**, principal, tenant, scope và expiry của test identity.
4. Chạy một **positive business control** cho mỗi role cần thử.
5. Phân đoạn request trước/sau thời điểm mất phiên, đánh dấu invalid coverage.
6. Nếu có test IdP hỗ trợ, tạo lại **short-lived test session** theo quy trình.
7. Chạy lại **những operations bị ảnh hưởng**, giữ giới hạn request và cleanup.
8. Thực hiện **role/object negative assertions** bằng A/B accounts hợp lệ.
9. Ghi những phần còn **blocked/excluded** rõ ràng.
10. Chỉ đánh giá “clean” khi mọi required gates đạt hoặc có ngoại lệ hợp lệ.

### 25.4. Kết quả báo cáo phù hợp trước rerun

~~~text
Scan health: PARTIAL
Authentication: FAIL (session expired)
Required roles coverage: 1/3
Protected operations verified: 3/18
ZAP raw alerts: 0
Security conclusions: INSUFFICIENT_EVIDENCE
Release decision: HOLD / AUTH_SETUP_FAIL
Next action: reauth and rerun protected operations with fixtures
~~~

**Không thể gọi việc không có alert là false negative đã được chứng minh** nếu chưa có bằng chứng một lỗ hổng thật. Đó là **thiếu coverage**, có nguy cơ dẫn đến false negatives nhưng chưa xác định cái nào.

## 26. Case study B — SAST “sạch” dù CodeQL thiếu module

### 26.1. Bối cảnh

Một monorepo Java có các module:

~~~text
app-web       REST controllers
app-auth      JWT/authorization policy
app-data      database access
app-admin     admin APIs
~~~

CodeQL được cấu hình trích xuất **app-web, app-auth và app-data**, nhưng lệnh build bỏ qua **app-admin** vì profile mặc định. Kết quả:

~~~text
CodeQL command exit status: 0
SARIF result count: 0
Modules in expected inventory: 4
Modules extracted/validated: 3
Critical module missing: app-admin
~~~

### 26.2. Điều sai cần tránh

Không lấy **0 SARIF results** làm **CodeQL full scan PASS**. Không suy “build success” bằng “CodeQL extracted all required code”. Cần một job kiểm tra **module/extraction manifest** và so với inventory.

Một báo cáo phù hợp:

~~~text
SAST findings found: 0 (in analyzed modules)
SAST extraction coverage: 3/4
Critical module app-admin: NOT_ANALYZED
Scan completeness: FAIL
Quality gate: PARTIAL_SAST_COVERAGE
~~~

### 26.3. Khắc phục

1. Xem build/extraction diagnostics của CodeQL và project structure.
2. Chỉnh lệnh build/CI job để trích xuất **app-admin** theo cơ chế được hỗ trợ.
3. Kiểm tra không bỏ modules khi dùng build cache hoặc profile.
4. Chạy lại queries trên database phù hợp, ghi **tool/query version và commit**.
5. Nếu module không thể trích xuất do hạn chế công cụ, bổ sung **Semgrep, code review và security tests**, đồng thời ghi **coverage exception** được owner chấp thuận; không gọi full CodeQL pass.

### 26.4. Khi Semgrep cũng báo sạch

Semgrep và CodeQL có thể cùng báo 0 findings nhưng **cùng bỏ một thư mục** do ignore/exclude sai. Hai công cụ không tự tạo bằng chứng độc lập nếu cấu hình phạm vi đều thiếu. Cần **inventory validation bên ngoài** kết quả scanner.

## 27. Case study C — “100% path covered” nhưng thiếu negative authorization

### 27.1. Bối cảnh

Một API có 10 endpoints, ZAP đã gọi cả 10 và nhận 200. Dashboard báo **100% route coverage**. Tuy nhiên:

- Chỉ dùng **admin token**.
- Không test **user A/B**, cross-tenant hoặc object ownership.
- GET /lab/orders/{id} trả đúng dữ liệu bằng admin quyền rộng.
- Bộ kiểm thử BOLA bắt buộc theo policy chưa chạy.

**100% route coverage** có thể đúng theo định nghĩa “đã gọi URL”, nhưng **authorization coverage thấp**. Không được chuyển một chỉ số path thành kết luận toàn bộ security properties.

### 27.2. Chuyển sang ma trận controls

| Control | Yêu cầu | Đã kiểm | Kết quả |
| --- | --- | --- | --- |
| Route existence | 10 endpoints | 10 | PASS |
| Positive login by user A | 1 | 0 | NOT_RUN |
| Positive login by user B | 1 | 0 | NOT_RUN |
| Own-object read | 2 actor/object pairs | 0 | NOT_RUN |
| Cross-user negative authorization | 2 cases | 0 | NOT_RUN |
| Cross-tenant negative authorization | 1 case | 0 | NOT_RUN |
| Admin-only policy | 2 roles | admin only | PARTIAL |

Nếu chính sách yêu cầu BOLA tests cho release, overall gate phải **HOLD/PARTIAL_SECURITY_PROPERTY_COVERAGE** dù scan đủ route và không có alert.

### 27.3. Chú ý dữ liệu thử

Không dùng **order ID không tồn tại** trong negative test rồi kết luận access control đúng từ 404. Phải:

- Tạo order synthetic A1 và xác minh A có thể đọc.
- Xác minh B token hợp lệ bằng dữ liệu của B.
- Kiểm B không truy cập A1 theo **chính sách sở hữu**.
- Nếu dùng 404 để che resource existence, xác minh không lộ data/side effect.
- Lưu test IDs và dọn fixtures.

## 28. Kiểm thử chính cổng chất lượng (gate self-tests)

Quality gate không nên tồn tại dưới dạng đoạn script chưa từng bị thử lỗi. Tạo một **bộ dữ liệu/report giả trong test harness** để xác minh evaluator xử lý đúng trường hợp hỏng và trường hợp đạt.

### 28.1. Ma trận test

| ID | Dữ liệu đầu vào giả | Kỳ vọng gate |
| --- | --- | --- |
| G-01 | 0 findings, scan health/auth/coverage/cleanup đều hợp lệ | PASS_WITH_DOCUMENTED_SCOPE |
| G-02 | 0 findings, scanner exit failure | SCAN_FAILURE |
| G-03 | 0 findings, JSON/SARIF hỏng | INVALID_REPORT |
| G-04 | 0 findings, CodeQL thiếu module critical | PARTIAL_SAST_COVERAGE |
| G-05 | 0 findings, ZAP không login | AUTH_SETUP_FAIL |
| G-06 | 0 findings, 50/80 API operations và ngưỡng 90% | PARTIAL_COVERAGE |
| G-07 | 0 findings, 99/100 operations nhưng thiếu 1 critical | PARTIAL_CRITICAL_COVERAGE |
| G-08 | 1 confirmed unaccepted High blocker | SECURITY_FAIL |
| G-09 | High unverified alert phải hold theo policy | NEEDS_TRIAGE |
| G-10 | Only approved exclusions, alternative tests đủ | PASS hoặc HOLD theo policy |
| G-11 | Bản sửa merged, staging image còn cũ | FIX_PENDING_VERIFY |
| G-12 | Active test xong, một fixture chưa dọn | CLEANUP_FAIL |
| G-13 | Auth check pass ở đầu, fail giữa scan | PARTIAL_AUTH / AUTH_SETUP_FAIL |
| G-14 | Inventory rỗng do parser lỗi | INVALID_INVENTORY |
| G-15 | Risk acceptance hết hạn | Không xem exception còn hợp lệ |
| G-16 | Report bị thay từ commit khác | PROVENANCE_MISMATCH |

**Chỉ chạy các ca trên trong bộ kiểm thử gate/evaluator**, không phá phiên hoặc kết nối production để thử lỗi.

### 28.2. Những bất biến cần kiểm

~~~python
# Pseudocode: những thuộc tính cần giữ, không phải script chạy.
assert not gate_passes_if_required_scan_missing()
assert not gate_passes_if_report_invalid()
assert not gate_passes_if_auth_identity_unknown()
assert not gate_passes_if_required_critical_operation_unreached()
assert not gate_passes_if_cleanup_not_verified()
assert not gate_passes_if_risk_exception_expired()
assert not gate_passes_if_deployment_does_not_match_scan()
assert gate_preserves_all_blocking_reasons()
assert gate_reports_exclusions_and_denominators()
~~~

### 28.3. Thử hành vi khi pipeline bị ngắt

Một job bị cancel, timeout hoặc runner mất kết nối có thể không ghi report cuối. Policy cần định nghĩa:

- **CANCELLED/INTERRUPTED** khác PASS.
- Artifact cũ cùng tên không được dùng thay output mới.
- Teardown/cleanup phải được lên kế hoạch **cả khi job lỗi**, với quyền và network phù hợp.
- Kết quả chưa có **không tự được hợp thức hóa** sau khi aggregator hoàn thành.
- Retry phải giữ **run ID** và trace nguyên nhân, không xóa evidence fail trước đó.

## 29. Bài thực hành: quyết định có chấp nhận một báo cáo sạch hay không

### 29.1. Thiết lập lab

Nhóm sở hữu ứng dụng **orders-and-support-lab**:

~~~text
Source:
  Java Spring backend
  React frontend
  app-auth, app-orders, app-admin, app-reports modules

Runtime:
  https://api.staging.lab.example.test
  synthetic database and fake integrations

Identities:
  user-a-lab, user-b-lab, support-lab, admin-lab
  test issuer, short-lived access tokens

Tools:
  Semgrep (approved rules)
  CodeQL (approved query suite)
  OWASP ZAP (isolated staging target)
~~~

Các tên host chỉ dùng **minh họa**. Không gửi request tới hostname không thuộc môi trường bạn được cấp quyền; không dùng token hoặc dữ liệu production.

### 29.2. Inventory bắt buộc

| ID | Operation / test | Role | Điều kiện nghiệm thu |
| --- | --- | --- | --- |
| I-01 | GET /lab/me | Mọi principal test | Subject, tenant, role đúng |
| I-02 | GET /lab/orders/A1 | User A | Own-object positive |
| I-03 | GET /lab/orders/B1 | User B | Own-object positive |
| I-04 | GET /lab/orders/A1 | User B | Cross-user negative |
| I-05 | GET /lab/orders/A1 | Tenant B user | Cross-tenant negative |
| I-06 | GET /lab/admin/audit | Admin | Admin positive |
| I-07 | GET /lab/admin/audit | User A | Non-admin negative |
| I-08 | GET /lab/reports/R1 | Support | Authorized report read |
| I-09 | GET /lab/reports/R1 | User A | Report authorization negative |
| I-10 | POST /lab/comments | Lab user | Fake DB, manifest và cleanup |

Các mục **I-01–I-10** là **test cases**, không chỉ unique URL. Nếu chính sách yêu cầu cả 10, các ca chưa chạy phải **hiển thị bằng ID**, ngay cả khi scanner đã chạm mọi route ở mức HTTP.

### 29.3. Báo cáo đầu vào số 1: “ZAP không báo alert”

~~~text
Deployment: staging-rc-21, matching image digest
ZAP run status: completed
Alerts: 0
API spec operations: 30
Requests sent: 650
Authenticated business assertions: 5
Required assertions: 10
User A: authenticated positive verified
User B: login indicator unknown
Support: token expired
Admin: not configured
Cleanup: all created fixtures removed
~~~

Hãy điền:

| Chiều | Giá trị nên ghi |
| --- | --- |
| Scan health | ... |
| Authentication status | ... |
| Test-case coverage | ... |
| Critical cases not verified | ... |
| Findings observation | ... |
| Final gate decision | ... |
| Remediation/next action | ... |

**Gợi ý:** 650 HTTP requests và 0 alerts chưa đủ; **5/10 test cases** chỉ được xem là coverage đạt khi mỗi ca có assertion hợp lệ, và **identity unknown/expired** là blocker.

### 29.4. Báo cáo đầu vào số 2: “CodeQL và Semgrep đều sạch”

~~~text
Source commit: abc123-lab
Semgrep: 0 alerts
Semgrep scanned modules: app-auth, app-orders, app-reports
Semgrep expected modules: 4
CodeQL: 0 results
CodeQL extraction: app-auth, app-orders, app-reports
app-admin: omitted by default build profile
SARIF parse: PASS
Required sensitive module: app-admin
~~~

Hãy phân loại:

1. Có thể tuyên bố cả hai scanner đã đạt **full source coverage** không?
2. Module bị bỏ có thể làm thay đổi **security policy coverage** ra sao?
3. Nên sửa build/extraction và inventory check nào?
4. Nếu tổ chức có exception có hạn, báo cáo phải trình bày như thế nào?
5. Khi scan lại, cần liên kết report với commit nào?

### 29.5. Báo cáo đầu vào số 3: “99% đã đạt, một critical test thiếu”

~~~text
Required API operations: 100
Validly exercised operations: 99
Critical operation missing:
  GET /lab/admin/audit with non-admin user
Overall percentage: 99%
Policy:
  95% minimum eligible coverage
  100% critical authorization checks required
~~~

Kết luận cần ghi **không đạt critical-set requirement** dù ngưỡng tỷ lệ tổng đã đạt. Đề xuất dùng user A có token hợp lệ và admin positive control để kiểm tra đúng quyền; không dùng token sai để lấy 401 rồi gọi test pass.

### 29.6. Yêu cầu thiết kế một policy hoàn chỉnh

Học viên phải nộp:

1. Inventory phiên bản, owner và danh sách **required/critical/excluded**.
2. Ma trận **source modules** phải được Semgrep/CodeQL phân tích.
3. Ma trận **principal, role, tenant, asset và authorization test**.
4. Một **positive login preflight** có business assertion và negative control.
5. Chiến lược **session continuity checks**, xử lý token expire giữa run.
6. Ngưỡng coverage có **mẫu số rõ**, kèm critical-set gate.
7. Quy định **scan-health/coverage/auth/findings/cleanup** là các lớp riêng.
8. Exception process: **owner, reason, expiry, alternative test**.
9. Kế hoạch **redact credentials và evidence ACL**.
10. Test suite cho chính gate khi input report lỗi/partial/mất auth.
11. Release decision kèm **danh sách mọi blocker**, không chỉ một kết luận chung.
12. Quy tắc chạy lại những ca bị thiếu mà **không vượt quyền hoặc quota**.

### 29.7. Rubric chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Nhìn đúng clean report | Không nhầm 0 findings với an toàn tuyệt đối |
| Source coverage | Module/file/language/extraction có mẫu số và diagnostics |
| Runtime coverage | Method/operation/role/tenant/workflow có evidence |
| Authentication proof | Identity và positive business response đúng |
| Session continuity | Mất phiên giữa scan được phát hiện và invalidates coverage |
| Authorization test | Có user A/B, own-object positive, unauthorized negative |
| Critical set | Không để trung bình cao che critical test thiếu |
| Exceptions | Không tính excluded thành verified |
| Findings | Severity/confidence/status không nhập làm một |
| Gate reliability | Lỗi scanner/report/credential không bị chuyển thành PASS |
| Safety | Chỉ test lab, không side effect ngoài quyền, cleanup đủ |
| Provenance | Commit, image, inventory, policy và run ID truy nguyên được |

## 30. Những ngộ nhận thường gặp

| Ngộ nhận | Điều cần nhớ |
| --- | --- |
| “0 alerts nghĩa 0 vulnerabilities.” | Không có alert chỉ áp dụng cho phần đã kiểm với năng lực tool cụ thể. |
| “ZAP chạy 1.000 requests nên độ bao phủ cao.” | Cần mẫu số operation/role và business assertion, không chỉ đếm HTTP. |
| “Response 200 nghĩa user đã đăng nhập.” | Có thể là login form, SPA shell hoặc JSON error. |
| “Response 401 luôn chứng minh API có phân quyền tốt.” | Có thể bị từ chối ở authentication trước object authorization. |
| “Response 403 là test negative đã pass.” | Chỉ đúng khi dùng principal hợp lệ, fixture đúng và expected contract phù hợp. |
| “Một admin token đủ để quét mọi role.” | Admin privileges không đại diện quyền của user thường. |
| “Login preflight đầu scan đủ cho scan dài.” | Token/session có thể mất giữa scan; cần continuity checks. |
| “OpenAPI có 80 operations thì scanner tự kiểm đủ 80.” | Phải đối chiếu thực thi, auth, assertions và exclusions. |
| “GraphQL chỉ có một POST route nên coverage là 100%.” | Cần xét operations, fields, resolvers và roles. |
| “Full SAST chạy thành công thì mọi module đã được trích xuất.” | Cần extraction/source inventory, không chỉ exit 0. |
| “100% line coverage nghĩa tests đã kiểm bảo mật đủ.” | Line coverage không chứng minh negative security properties. |
| “99% coverage đủ dù critical route thiếu.” | Critical-set requirement có thể chặn độc lập với tỷ lệ. |
| “Bỏ endpoint nguy hiểm khỏi spec sẽ làm gate hợp lệ.” | Inventory phải được duyệt, exclusions có lý do và audit. |
| “Không quét được vì an toàn thì ghi PASS.” | Ghi EXCLUDED/ALTERNATIVE_TEST, không coi đã quét. |
| “Scanner không tạo report thì findings=[] là an toàn.” | Missing report là lỗi, không phải tập findings rỗng hợp lệ. |
| “Tắt rule làm dashboard sạch là sửa lỗi.” | Đó là thay đổi coverage/gate policy, cần review. |
| “Finding High mặc nhiên confirmed.” | Severity không phải trạng thái xác minh. |
| “Finding FP nghĩa scanner không cần chạy nữa.” | FP riêng finding; scan health và coverage vẫn cần đạt. |
| “Shared bug đã sửa trên một service nghĩa mọi service đã sửa.” | Cần deployment và regression từng asset. |
| “Bản sửa merge rồi là FIX_VERIFIED.” | Phải chạy test trên phiên bản đã triển khai. |
| “Staging không phải production nên active scan không gây tác động.” | Staging có thể kết nối mail/payment/database thật; phải cô lập. |
| “Xuất toàn bộ ZAP requests vào artifact là tiện nhất.” | Có thể lộ token/PII; cần redaction, ACL và retention. |

## 31. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một ZAP report không có alert chưa đủ để kết luận DAST gate pass?

**Câu 2.** Năm lớp gate độc lập được trình bày trong bài là gì?

**Câu 3.** Nếu CodeQL trả exit code 0 nhưng thiếu module bắt buộc, có được coi full scan pass không?

**Câu 4.** “Operation coverage” có thể dùng URL path đơn lẻ làm mẫu số cho mọi ứng dụng không?

**Câu 5.** Vì sao 200 trên endpoint protected chưa chắc chứng minh đã login?

**Câu 6.** Khi nào 403 là bằng chứng tốt và khi nào nó là lỗi setup?

**Câu 7.** Một token B hết hạn nhận 401 khi đọc order A. Đã kiểm object authorization thành công chưa?

**Câu 8.** Authentication preflight nên xác minh những yếu tố gì ngoài việc token đã được cấu hình?

**Câu 9.** Vì sao cần kiểm login/session liên tục trong DAST kéo dài?

**Câu 10.** Sự khác nhau giữa **file coverage**, **line coverage** và **security property coverage** là gì?

**Câu 11.** Một ứng dụng có 80 API operations, 52 được thử hợp lệ, 10 excluded, 18 chưa chạy. Phải báo độ bao phủ như thế nào?

**Câu 12.** Vì sao không nên lấy trung bình phần trăm SAST/DAST/role coverage để báo “overall security coverage”?

**Câu 13.** Một critical operation chưa chạy trong khi tổng coverage là 99%. Có thể release pass không?

**Câu 14.** GraphQL POST /graphql có thể được coi một operation duy nhất trong mọi bài kiểm thử không?

**Câu 15.** Một ZAP scan trả phần lớn 302 về login. Nên chẩn đoán điều gì?

**Câu 16.** Nếu scanner không tạo được JSON report, tại sao aggregator không nên tự đặt findings=[]?

**Câu 17.** Mục đích của việc giữ inventory revision và image digest là gì?

**Câu 18.** Đơn vị nào nên có quyền phê duyệt ngoại lệ coverage hoặc risk acceptance?

**Câu 19.** Safety exclusion cho endpoint thanh toán có nghĩa endpoint đã được bảo mật không?

**Câu 20.** Một finding High nhưng confidence Low, status Needs verification. Cổng nên làm gì?

**Câu 21.** Khi nào risk acceptance khác false positive suppression?

**Câu 22.** Một patch đã merge, staging chưa cập nhật image. Có thể đóng finding không?

**Câu 23.** Tại sao phải bảo vệ Authorization/Cookie trong report ZAP dù là tài khoản thử?

**Câu 24.** Cần có những self-tests nào để chắc chắn cổng không “xanh giả”?

**Câu 25.** Một lần active DAST hoàn tất nhưng một comment test còn trong search index. Gate nên xử lý ra sao?

**Câu 26.** Một PR từ fork muốn chạy ZAP bằng admin token staging. Rủi ro và cách xử lý?

**Câu 27.** Tại sao một finding từ Semgrep và CodeQL ở cùng root cause vẫn cần giữ từng path khi nghiệm thu?

**Câu 28.** Một run có scanner healthy, auth valid, đủ coverage, nhưng confirmed BOLA. Final gate là gì?

### Gợi ý trả lời

1. Cần biết scanner đã truy cập đúng routes/identities, đủ coverage, không mất phiên, rules chạy và cleanup đạt.
2. **Scan health, coverage, authentication/session, findings policy, safety/cleanup**.
3. Không. Ghi partial extraction/coverage và xử lý thiếu module trước full pass.
4. Không. Cần phân biệt method, operation, role, tenant, object và workflows, kể cả GraphQL/gRPC/WebSocket.
5. Có thể là trang đăng nhập trả 200, SPA HTML shell hoặc JSON lỗi; phải kiểm body/schema/principal/business fixture.
6. Tốt khi negative authorization có token hợp lệ và positive control; setup fail khi caller đáng ra được phép nhưng thiếu scope hoặc session hết hạn.
7. Chưa. Request bị chặn ở authentication trước khi kiểm object ownership.
8. Đúng issuer/audience/type/expiry theo policy, subject/tenant/role, business operation phù hợp và negative control.
9. Phiên có thể hết hạn giữa scan; request sau đó không phản ánh protected business logic.
10. File coverage là source scanner đọc; line coverage là code test chạy; property coverage là assertion bảo mật được kiểm.
11. Báo **52/80** trên mẫu số rộng, liệt kê **10 excluded + 18 không chạy**; nếu dùng eligible denominator khác phải nêu rõ lý do/mẫu số.
12. Các mẫu số và ý nghĩa khác nhau, một điểm critical thiếu có thể bị che bởi trung bình.
13. Không khi policy yêu cầu toàn bộ critical operations pass và chưa có alternative/exception hợp lệ.
14. Không. Cần test operation/query/mutation/field/resolver và quyền theo actor.
15. Kiểm tra login indicators, redirect chain, token/session expiry, SSO, allowlist và fixture; không gọi DAST pass.
16. Vì **không có report** là không có dữ liệu đánh giá, không phải bằng chứng scanner đã chạy và không tìm thấy vấn đề.
17. Để kết quả gắn với đúng source/deployment và mẫu số đã được duyệt, tránh dùng scan cũ hoặc inventory đổi âm thầm.
18. Owner/reviewer có thẩm quyền theo policy; không để PR/untrusted code tự phê duyệt.
19. Không. Nó là **chưa được thử do an toàn**, cần alternative test hoặc xử lý khoảng trống theo policy.
20. Phân loại **NEEDS_TRIAGE**, có owner/SLA/hold khi chính sách yêu cầu; chưa gọi confirmed.
21. Risk acceptance cho rủi ro **có thật** và có thời hạn; FP suppression cho giả thuyết **sai có evidence**.
22. Không. Chờ deployment đúng artifact và regression theo path/asset.
23. Token/cookie vẫn có thể cho phép truy cập lab hoặc thông tin nội bộ; cần redact trước upload và kiểm soát truy cập.
24. Tool failure, report hỏng, auth hết hạn, coverage thiếu critical, invalid inventory, exception hết hạn, cleanup fail và provenance mismatch.
25. **CLEANUP_FAIL/PARTIAL**, giữ owner và cleanup manifest, không chốt run hoàn tất an toàn.
26. PR chưa tin cậy có thể đọc secret; tách job/runner, không cấp quyền cao, dùng preview cô lập và test credentials được duyệt.
27. Một root cause có nhiều caller/assets; chỉ sửa/test một path chưa chứng minh các path còn lại đã an toàn.
28. **SECURITY_FAIL** theo policy, dù bốn lớp điều kiện đo đều tốt; đây là phát hiện có bằng chứng.

## 32. Checklist nghiệm thu và kết luận

### 32.1. Checklist bắt buộc trước khi gọi “báo cáo sạch”

| Câu hỏi | Chỉ chấp nhận khi |
| --- | --- |
| **Đúng bản triển khai?** | Commit/image digest/deployment ID khớp |
| **Đúng inventory?** | Source, API, role, tenant và critical set có owner/version |
| **Semgrep chạy đầy đủ?** | Ruleset valid, target files/modules đúng, lỗi parse/skips đã xử lý |
| **CodeQL extraction đủ?** | Required languages/modules được trích xuất và queries chạy hợp lệ |
| **ZAP target và Context đúng?** | Allowed URL/operation, không mở rộng ngoài scope |
| **Danh tính DAST đúng?** | Principal/role/tenant được chứng minh bằng positive business assertions |
| **Phiên còn hợp lệ trong scan?** | Có continuity check, không tính các request sau khi mất phiên |
| **Role/object negative tests đạt?** | Có đối chứng A/B và không có data/side effect trái quyền |
| **Coverage có mẫu số rõ?** | File/module/operation/role/workflow được báo riêng |
| **Critical operations đủ?** | Không bị che bởi tỷ lệ trung bình |
| **Exclusions hợp lệ?** | Có reason, owner, review/expiry và alternative plan |
| **Finding triage đầy đủ?** | Severity, confidence, verification và remediation phân biệt |
| **Report thật sự parse/valid?** | Không lấy report thiếu làm 0 findings |
| **Test an toàn và cleanup?** | Không side effect thật, fixture/tokens đã quản lý |
| **Quyết định có lý do?** | PASS/FAIL/HOLD kèm tất cả blockers và owner |

### 32.2. Quy tắc nhớ lâu

~~~text
Không có cảnh báo
    KHÔNG đủ để quyết định PASS.

Đủ coverage + đúng identity + scanner khỏe
    là điều kiện để tin báo cáo trong phạm vi đã kiểm.

Không có unaccepted blocker + cleanup hợp lệ
    là điều kiện bổ sung để release gate đạt.
~~~

**Ghi nhớ:** Cổng chất lượng của **SAST/DAST** phải kiểm tra **phép quét có thực sự chạy**, **đã bao phủ những file/module/API/operation/role/tenant bắt buộc**, và **tài khoản DAST có đăng nhập đúng, giữ phiên hợp lệ để đi vào business logic**. Một báo cáo **Semgrep/CodeQL không có finding** khi extraction thiếu module, hoặc **ZAP 0 alerts** vì mọi protected route trả 401/login redirect, đều là **chưa đủ bằng chứng để chấp nhận sạch**. Chỉ khi **scan health, inventory/coverage, xác thực, findings policy và cleanup** đạt theo chính sách minh bạch, pipeline mới có cơ sở ghi **PASS_WITH_DOCUMENTED_SCOPE**—vẫn phải nêu rõ những giới hạn, ngoại lệ và rủi ro chưa được kiểm.
