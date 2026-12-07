# Lập hồ sơ phát hiện, ngoại lệ và quyết định đóng lỗi

## 1. Bối cảnh: cảnh báo biến mất chưa có nghĩa lỗ hổng đã được đóng

Trong một đợt kiểm thử bảo mật, **Semgrep** tìm thấy điểm ghép SQL bằng chuỗi tại Java controller, **CodeQL** hiển thị luồng dữ liệu từ request tới câu SQL, còn **OWASP ZAP** báo response đáng ngờ từ một endpoint trong môi trường staging. Kỹ sư tạo ba ticket, một người đánh dấu *false positive*, một người sửa một dòng code, người khác đề nghị ngoại lệ do sắp phát hành. Sau hai ngày, dashboard hiển thị **0 open security findings**.

Điều đó có thực sự nghĩa mọi lỗ hổng đã được xử lý? Chưa chắc. Ba công cụ có thể đang báo **một root cause**, request của ZAP có thể không được xác thực, bản sửa có thể chưa deploy lên bản được kiểm, và một **risk acceptance** có thời hạn không được ghi là *fixed*. Nếu không có hồ sơ chung, nhóm dễ đánh mất bằng chứng, đóng sai lỗi hoặc hợp nhất PR chỉ vì trạng thái đã được thay thủ công.

Bài thực hành thuộc chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt SAST và DAST, kiểm chứng lỗ hổng bằng Semgrep, CodeQL, OWASP ZAP và tích hợp các kiểm tra vào CI/CD. Bài này tập trung vào **hồ sơ phát hiện (finding dossier)** và ba quyết định khác nhau: **xác minh một cảnh báo**, **cấp ngoại lệ có kiểm soát**, **đóng lỗi dựa trên bằng chứng sửa và kiểm lại**.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Liên kết kết quả từ SAST, DAST, mã nguồn, bản build và test thành **một hồ sơ có thể kiểm toán**.
2. Phân biệt **observation, hypothesis, confirmed finding, risk exception, remediation và closure**.
3. Thiết kế các trường bắt buộc: **asset, chủ sở hữu, source/sink, endpoint, environment, commit, rule ID, evidence, impact, priority, SLA**.
4. Phân loại **true positive, false positive, duplicate, not applicable, needs verification, scan/setup failure** bằng tiêu chí rõ ràng.
5. Xác định **ai có thẩm quyền** xác minh, sửa, duyệt rủi ro, điều chỉnh gate và ra quyết định đóng lỗi.
6. Viết **yêu cầu ngoại lệ** với scope, lý do, control bù, approver, ngày hết hạn và điều kiện mở lại.
7. Kiểm chứng bản sửa bằng **source diff, tests, re-scan cùng phạm vi, bản triển khai đúng revision và negative controls**.
8. Tạo **closure record** không làm mất lịch sử, bản báo cáo gốc hoặc quyết định accepted risk.
9. Áp dụng quy tắc fail-safe cho CI/CD: **scanner lỗi, thiếu coverage hoặc evidence cũ không được chuyển thành PASS**.
10. Thực hành một ca **confirmed SQL risk**, một ca **DAST chưa hợp lệ**, một ca **FP có bằng chứng** và một **ngoại lệ hết hạn**.

### 1.2. Sản phẩm cuối buổi

| Sản phẩm | Chứng minh điều gì? |
| --- | --- |
| **Danh mục observations** | Biết kết quả nào đến từ công cụ nào, lúc nào |
| **Finding dossier** | Có root cause, affected assets, tác động, evidence |
| **Bảng triage** | Mỗi alert có trạng thái, reasoning và reviewer |
| **Exception request** | Ngoại lệ không bị nhầm với việc sửa lỗi |
| **Remediation + verification record** | Sửa đúng code/asset và kiểm lại bằng đối chứng |
| **Closure decision** | Có người ra quyết định, tiêu chí, ngày và audit |
| **CI gate proposal** | Có thể áp quy tắc lên PR/release mà không fail-open |

Tất cả IDs, token placeholders, thời điểm và số liệu lab trong bài là **dữ liệu giả lập**. Không trình bày các kết quả minh họa như scanner đã thật sự được chạy.

## 2. Những khái niệm cần phân biệt trước khi thực hành

Một **alert** thường là kết quả đầu ra từ công cụ. Một **finding** là vấn đề được nhóm xác định sau khi đối chiếu nhiều bằng chứng. **Exception** là quyết định quản trị cho phép xử lý lệch quy trình dưới điều kiện cụ thể, **không làm vấn đề biến mất**. **Closure** là kết luận về trạng thái xử lý một finding với điều kiện bằng chứng tương ứng.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Observation** | Công cụ/thử nghiệm quan sát gì? | Semgrep match phép nối SQL ở dòng 42 |
| **Hypothesis** | Vì sao quan sát có thể liên quan an ninh? | HTTP input có thể đi vào SQL syntax |
| **Finding** | Vấn đề gốc nào cần theo dõi? | Lời gọi JDBC tạo truy vấn không tham số hóa |
| **Verification** | Điều gì được xác nhận, bằng cách nào? | Source→sink path có input không tin cậy |
| **Severity** | Nếu vấn đề đúng, ảnh hưởng tài sản thế nào? | Lộ hoặc sửa dữ liệu đơn hàng |
| **Priority** | Cần làm gì, trong thời hạn nào? | Chặn PR và sửa trước merge |
| **Exception** | Vì sao cho phép sai lệch có điều kiện? | Tạm hoãn xử lý trên lab legacy với controls bù |
| **Remediation** | Điều gì được sửa ở root cause? | Dùng SQL parameter binding |
| **Regression proof** | Việc sửa có giữ chức năng và bảo vệ thuộc tính? | Test category hợp lệ và kiểm binding |
| **Closure decision** | Có đủ tiêu chí đóng vấn đề theo policy? | Đúng commit đã sửa, re-scan healthy, reviewer duyệt |
| **Audit trail** | Ai quyết định, trên dữ liệu nào và khi nào? | Decision record và linked evidence digest |

### 2.1. Bốn thứ tuyệt đối không đánh đồng

- **Không còn alert** không tự là **fixed**: có thể rule bị tắt, module không scan hoặc baseline đổi.
- **Không tái hiện ở staging** không tự là **false positive**: phiên xác thực, dữ liệu hoặc deployment có thể sai.
- **Accepted risk** không tự là **closed as fixed**: lỗ hổng có thể vẫn tồn tại và ngoại lệ phải hết hạn.
- **Security hotspot reviewed** không tự là **vulnerability remediated**: review và sửa là hai hoạt động khác.

### 2.2. Luồng bằng chứng tới quyết định

~~~mermaid
flowchart TD
  A["SAST/DAST observation"] --> B["Kiểm nguồn gốc + scan health"]
  B --> C{"Evidence có hợp lệ?"}
  C -->|Không| X["INVALID / SETUP FAILURE; sửa phép kiểm"]
  C -->|Có| D["Tạo hypothesis và finding candidate"]
  D --> E["Đọc code, policy và runtime controls"]
  E --> F{"Triage outcome"}
  F -->|Confirmed| G["Fix hoặc exception đúng thẩm quyền"]
  F -->|Disproved| H["FP có reasoning/reviewer"]
  F -->|Duplicate| I["Link canonical finding"]
  F -->|Uncertain| J["Needs verification + owner"]
  G --> K["Kiểm regression + nguồn gốc revision"]
  K --> L{"Đủ điều kiện closure?"}
  L -->|Không| M["Remain OPEN / HOLD"]
  L -->|Có| N["Closure record + audit"]
~~~

## 3. Phạm vi và an toàn của bài lab

Toàn bộ bài được thiết kế cho một **repo và môi trường chạy cô lập**, sử dụng **dữ liệu tổng hợp**. Người học không cần gửi payload khai thác tới hệ thống thật; phần lớn bằng chứng có thể được đánh giá từ source, báo cáo giả lập và API tests được chủ lab cho phép.

### 3.1. Hợp đồng kiểm thử

| Thành phần | Quy định cho lab |
| --- | --- |
| Repository | Chỉ repo orders-security-lab do chủ lab giao |
| Source code | Có intentionally vulnerable example, không deploy public |
| DAST target | Chỉ isolated staging được owner phê duyệt |
| Tài khoản | user-a-lab, user-b-lab; token do test IdP cấp |
| Database | Synthetic orders A1/B1, không chứa dữ liệu người thật |
| Methods | Mặc định read-only; POST/PATCH cần approve riêng |
| Request budget | Do chủ lab quy định; không fuzz/bruteforce |
| Dữ liệu lưu | Redacted, kiểm quyền truy cập và thời hạn giữ |
| Stop condition | Lệch host, dữ liệu thật, 429/5xx bất thường, side effects |
| Cleanup | Thu hồi test sessions và kiểm trạng thái synthetic fixtures |

Không coi **staging** mặc nhiên an toàn: staging có thể dùng IdP, email hoặc message bus thật. Nếu không có môi trường được phê duyệt, chỉ sử dụng **offline evidence cards** trong bài; không tự quét dịch vụ ngoài quyền.

### 3.2. Quy trình hạn chế tác động

1. Xác nhận **host, source revision, tenant, role và operation** trước khi thao tác.
2. Dùng dữ liệu tổng hợp, token ngắn hạn và **read-only baseline** khi có thể.
3. Lưu **trace ID và metadata**, không copy raw Authorization/Cookie vào hồ sơ.
4. Khi kết quả bất ngờ có dữ liệu không thuộc fixture, **dừng và báo owner**, không tiếp tục đọc.
5. Không dùng kết quả DAST tự động để tạo ngoại lệ hoặc closure thiếu reviewer.
6. Không để các đoạn code lỗi của bài lab được deploy lên môi trường production.

## 4. Dữ liệu đầu vào của bài: ba loại findings và một ca chưa đủ chứng cứ

Giả sử nhóm quản lý ứng dụng **orders-api-lab**, Java Spring, với mã nguồn ở revision **R1** và staging image **IMG-R1**. Bảng dưới đây là **fixture học tập do người soạn cung cấp**, không phải báo cáo thật của Semgrep/CodeQL/ZAP.

| Mã | Nguồn | Evidence card giả định | Vấn đề cần quyết định |
| --- | --- | --- | --- |
| **OBS-S01** | Semgrep | Match raw SQL concatenation ở `OrdersController` | Có phải lỗi source thật? |
| **OBS-S02** | CodeQL | Dataflow HTTP `category` → JDBC `query` | Trùng OBS-S01 hay khác root cause? |
| **OBS-D01** | ZAP | `GET /lab/orders/A1` bằng user B trả `200` | BOLA hay test dùng sai identity? |
| **OBS-S03** | Semgrep rule lab | Nối hai chuỗi hằng trong SQL fixture | False positive hay code risk? |
| **OBS-S04** | Semgrep | Match cũ ở legacy export helper | Có xin chấp nhận rủi ro có hạn được không? |

### 4.1. Ground truth của lab

Để học viên có thể kết luận **mà không đoán**, chủ lab xác nhận:

- `R1` có raw SQL value concatenation tại endpoint search.
- `R2` sửa thành prepared query với parameter binding.
- `A1` thuộc `user-a-lab`, `B1` thuộc `user-b-lab`; không có quyền chia sẻ.
- DAST capture OBS-D01 ban đầu được thu **sau khi test session B hết hạn**, nên không đủ để chấm authorization.
- OBS-S03 chỉ nối **literal constants** không nhận dữ liệu ngoài.
- OBS-S04 tồn tại ở module legacy mà team có kế hoạch thay thế; nó **không được tự coi là đã sửa** dù có quyết định risk acceptance.

### 4.2. Sơ đồ môi trường giả định

~~~text
Repository orders-security-lab (R1 -> R2)
  src/main/java/lab/orders/OrdersController.java
  src/main/java/lab/orders/LegacyExportService.java
  src/main/java/lab/orders/OrderRepository.java
  src/test/java/lab/orders/...
         |
         +-- Semgrep JSON/SARIF
         +-- CodeQL SARIF (Java query/database healthy)
         |
Staging (IMG-R1 -> IMG-R2)
  App API /lab/orders/{id} and /lab/orders/search
  Synthetic database (A1 owned by A; B1 owned by B)
  Test IdP subjects user-a-lab / user-b-lab
         |
         +-- ZAP reports and approved API assertions
         |
Evidence store / Case tracker (restricted)
  Observations -> canonical findings -> decisions -> closure
~~~

Mục tiêu là **lập hồ sơ và quyết định**, không cần tạo thêm lỗ hổng hoặc sử dụng các kỹ thuật tấn công ngoài scope.

## 5. Xây dựng vòng đời hồ sơ phát hiện

Một finding không nên được quản lý chỉ bằng hai trạng thái **Open/Closed**. Quy trình cần phân biệt **chưa có đủ bằng chứng**, **đã xác minh**, **đang sửa**, **chờ xác nhận bản sửa**, **ngoại lệ hợp lệ** và **đã kết thúc có lý do**.

### 5.1. Mô hình trạng thái nội bộ minh họa

| Trạng thái | Điều kiện vào | Ai chịu trách nhiệm? | Điều kiện thoát |
| --- | --- | --- | --- |
| **NEW** | Tool hoặc người kiểm thử tạo observation | Triage coordinator | Gắn asset, owner, scan provenance |
| **NEEDS_TRIAGE** | Chưa xác minh tính đúng/scope | Developer + AppSec | Có evidence và preliminary disposition |
| **NEEDS_VERIFICATION** | Có tín hiệu nhưng thiếu policy/identity/path | Reviewer được giao | Bổ sung controls hoặc đóng kết luận giới hạn |
| **CONFIRMED** | Security property bị vi phạm ở mức đã mô tả | AppSec reviewer | Tạo remediation hoặc exception |
| **FIX_IN_PROGRESS** | Có owner và kế hoạch sửa | Developer | Bản sửa được đưa ra review |
| **AWAITING_VERIFICATION** | Có fix commit/deploy nhưng chưa kiểm lại | Independent reviewer | Re-scan/tests đúng build hoặc trả về sửa tiếp |
| **RISK_ACCEPTED** | Ngoại lệ đúng thẩm quyền, còn hạn | Risk owner | Hết hạn, thay đổi exposure hoặc fix |
| **CLOSED_FIXED** | Root cause xử lý và đã kiểm đủ | Reviewer có quyền đóng | Có evidence provenance và closure audit |
| **CLOSED_FP** | Đã bác bỏ giả thuyết bằng chứng | Reviewer | Có thể mở lại nếu code/rule/context đổi |
| **CLOSED_DUPLICATE** | Có canonical issue rõ và còn được theo dõi | Triage coordinator | Canonical issue là nguồn sự thật |
| **NOT_APPLICABLE** | Có căn cứ không áp dụng cho component | Reviewer/owner | Mở lại nếu scope thay đổi |

Các nhãn trên là **tax­onomy học tập**, không phải trạng thái bắt buộc của Jira, GitHub, GitLab hoặc API của công cụ scanner. Khi hiện thực, team có thể dùng **status + resolution + custom fields** để lưu được đầy đủ các ý nghĩa.

### 5.2. Quy tắc chuyển trạng thái

~~~mermaid
flowchart TD
    A["NEW"] --> B["NEEDS_TRIAGE"]
    B --> C{"Kết quả phân tích?"}
    C -->|Thiếu chứng cứ| D["NEEDS_VERIFICATION"]
    D --> B
    C -->|Được xác nhận| E["CONFIRMED"]
    C -->|Giả thuyết sai| F["CLOSED_FP"]
    C -->|Cùng root cause| G["CLOSED_DUPLICATE + canonical link"]
    E --> H{"Biện pháp xử lý"}
    H -->|Sửa| I["FIX_IN_PROGRESS"]
    I --> J["AWAITING_VERIFICATION"]
    J -->|Regression đạt| K["CLOSED_FIXED"]
    J -->|Bằng chứng chưa đạt| I
    H -->|Ngoại lệ được duyệt| L["RISK_ACCEPTED (có hạn)"]
    L -->|Hết hạn / exposure đổi| E
    L -->|Đã sửa và verify| K
~~~

**RISK_ACCEPTED không nên được xuất bản dưới nhãn “fixed”.** Nếu issue tracker buộc đặt trạng thái Closed cho accepted risk, cần **resolution riêng, exception ID, expiration và reopen automation** để tránh mất trách nhiệm.

### 5.3. Invariants tối thiểu

~~~text
Invariant 1: Một finding chưa xác minh không được tự coi là false positive.
Invariant 2: Một sửa đổi rule/exclusion không tự là root-cause remediation.
Invariant 3: Ngoại lệ phải có owner, approver, scope và hạn; không có thì không hợp lệ.
Invariant 4: CLOSED_FIXED đòi fix evidence + independent verification.
Invariant 5: Scanner lỗi/thiếu scope không tạo kết quả PASS.
Invariant 6: Không xóa lịch sử observation khi gộp hoặc đóng finding.
~~~

## 6. Định danh, liên kết và chống đếm trùng

Các công cụ thường dùng ID khác nhau. Semgrep cho **rule/check ID**, CodeQL có **rule/query ID**, ZAP có **alert/plugin ID**, nhưng chúng không phải định danh toàn cục của lỗ hổng. Tạo **canonical finding ID** riêng, chẳng hạn `SEC-ORDERS-017`, và liên kết các observations đến nó.

### 6.1. Sơ đồ liên kết

~~~text
SEC-ORDERS-017 (canonical finding)
  |-- OBS-S01: Semgrep at OrdersController.java
  |-- OBS-S02: CodeQL flow into JDBC query
  |-- Lab code review: source -> concatenation -> sink
  |-- Fix PR: R1 -> R2
  |-- Verification: source review + regression + SAST re-scan
  '-- Closure event: independent AppSec approval

SEC-ORDERS-018 (separate finding)
  |-- OBS-D01: preliminary ZAP response
  '-- Setup status: AUTH_EXPIRED; verification pending
~~~

**OBS-S01 và OBS-S02 chỉ được gộp** khi cùng root cause, source revision, sink và vùng code bị ảnh hưởng. Nếu CodeQL chỉ ra **một path thứ hai qua helper khác**, phải xem path đó có cần biện pháp sửa riêng hay không, thay vì đếm trùng theo tên rule.

### 6.2. Khóa liên kết nên chứa gì?

| Thành phần | Vai trò |
| --- | --- |
| Repository/project key | Tránh gộp issues ở hai codebases khác nhau |
| Exact source commit | Phân biệt code trước và sau sửa |
| Canonical code location | Định danh điểm sửa root cause |
| Source/sink hoặc operation | Phân biệt nhiều luồng trên cùng file |
| Affected asset/environment | Gắn impact và blast radius |
| Rule/query/alert IDs | Giữ trace về công cụ đã báo |
| Reviewer correlation rationale | Tại sao hai observations được gộp |

Không dùng chỉ **line number**: thêm một dòng import có thể làm line đổi nhưng root cause không đổi. Không dùng chỉ **file hash**: một file có thể chứa nhiều issues độc lập.

## 7. Bằng chứng và provenance: chứng minh điều được nói

Hồ sơ phát hiện phải cho phép reviewer khác trả lời: **đây là lỗi trên code nào, bởi phép kiểm nào, có đủ scope không, và quan sát có đúng với hợp đồng nghiệp vụ không?** Một screenshot warning màu đỏ không đủ.

### 7.1. Nguồn gốc của SAST

~~~yaml
# Evidence manifest giả định, không phải Semgrep/CodeQL API schema.
sast_observation:
  observation_id: OBS-S01
  tool: semgrep
  tool_version: record_actual_version
  rule_id: lab.java.jdbc-direct-concat
  ruleset_digest: sha256-of-approved-ruleset
  repository: orders-security-lab
  source_commit: R1-lab-placeholder
  analyzed_paths: [src/main/java]
  required_modules: [orders-api, shared-auth]
  scan_health: HEALTHY_only_after_verified
  file: src/main/java/lab/orders/OrdersController.java
  line: record_actual_line_from_report
  report_reference: restricted-artifact-id
~~~

Đây là **mẫu cần điền giá trị từ run thật**. Nếu run chưa diễn ra, không tự khai `HEALTHY` hoặc version cụ thể. Trong repo Java multi-module, **target directory được chọn** không chứng minh module đã được parser/quy tắc xử lý thành công; phải xem diagnostics, skipped files và rule inventory.

### 7.2. Nguồn gốc của DAST

~~~yaml
dast_observation:
  observation_id: OBS-D01
  tool: zap
  tool_version: record_actual_version
  environment: isolated-orders-staging
  deployed_image: IMG-R1-lab-placeholder
  test_actor: user-b-lab
  account_state: must_be_validated
  operation: GET /lab/orders/A1
  authorized_scope: approved_lab_only
  fixture: A1-owned-by-user-a-lab
  positive_control: GET /lab/orders/B1
  response: store_redacted_status_and_business_fields
  auth_setup: AUTH_EXPIRED_in_initial_sample
  report_reference: restricted-artifact-id
~~~

Một ZAP alert ở `GET /lab/orders/A1` không chứng minh phép test BOLA đã hợp lệ. Cần biết **subject/tenant của token, thời điểm xác thực, object ownership, policy chia sẻ, response body và kiểm soát API**. Status 200 có thể là HTML login hoặc cached page; status 403 có thể do CSRF/WAF thay vì ownership guard.

### 7.3. Ba mức bằng chứng khác nhau

| Mức | Ví dụ | Kết luận cho phép |
| --- | --- | --- |
| **Tool observation** | Semgrep match `$A + $B` | Mã phù hợp pattern rule |
| **Reviewed source proof** | HTTP input không tin cậy đi vào raw SQL execution | Lỗi thiết kế tại source path được xác minh |
| **Controlled runtime proof** | API với identity/fixture hợp lệ vi phạm policy | Hành vi sai security property trong môi trường đã thử |

Không ghi “đã khai thác DB” nếu chỉ có source proof. Không nói DAST đã chứng minh an toàn cho mọi tenant nếu mới kiểm một identity và một fixture.

## 8. Bảo vệ hồ sơ: dữ liệu nào được phép giữ?

Một hồ sơ có thể chứa **đường dẫn mã nguồn, đoạn query, raw HTTP, Cookie, Authorization, tenant IDs, thông tin khách hàng hoặc credentials**. Việc tập hợp bằng chứng để bảo mật không được tạo thêm rủi ro.

### 8.1. Ba lớp dữ liệu

- **Public/summary sau duyệt:** loại lỗi, component, severity, bản sửa chung, không tiết lộ source/secrets.
- **Internal case record:** source paths, review notes, redacted request/response, link commit và reviewer decisions.
- **Restricted raw evidence:** chỉ khi thật sự cần, có approved access, TTL và kế hoạch xóa; không dán raw token vào ticket.

### 8.2. Ví dụ request được che

~~~http
GET /lab/orders/A1 HTTP/1.1
Host: app.lab.example.test
Authorization: Bearer [REDACTED_TEST_TOKEN_B]
Cookie: [REDACTED]
Accept: application/json
X-Lab-Trace: LAB-017

~~~

Giá trị trên chỉ là ví dụ **đã che**. Hồ sơ xác minh subject bằng **test identity, /lab/me hoặc logs có quyền**, không dùng token raw trong nội dung ticket. Nếu có PII ngoài fixture, dừng, phân loại và báo owner.

### 8.3. Lưu phần tối thiểu mà vẫn đủ tái lập

| Thành phần | Cần giữ | Không nên giữ rộng rãi |
| --- | --- | --- |
| SAST | Rule/query ID, file/path, commit, source→sink, scan health | Whole private repository dump |
| DAST | Actor/tenant, operation, fixture, status, relevant business fields | Authorization/Cookie/refresh token sống |
| CI | Pipeline run ID, image digest, exit/status, result digest | Secret environment variables |
| Decision | Reviewer, date, reason, exception/closure reference | Raw khách hàng không liên quan |

Một report có thể được **giữ metadata lâu hơn raw HAR**, nhưng phải theo retention schedule và chính sách áp dụng. Việc đóng lỗi không cho phép xóa bằng chứng đang thuộc **incident/legal hold**; ngược lại, không giữ raw credentials vô thời hạn chỉ vì ticket đã có tag “security”.

## 9. Đọc một alert Semgrep trong hồ sơ phát hiện

Semgrep thường cung cấp **rule ID, location, message, severity và thông tin bổ sung tùy engine/ruleset**. Một pattern rule về phép ghép chuỗi có thể có **precision thấp hơn taint rule**; chỉ nhìn mức độ WARNING/ERROR không đủ để quyết định issue đã được xác minh.

### 9.1. Fixture Java có lỗi

~~~java
// VULNERABLE EXAMPLE. Chỉ dùng trong repository đào tạo cô lập.
@GetMapping("/lab/orders/search")
List<OrderRow> search(@RequestParam String category) {
    String sql = "SELECT id, owner FROM lab_orders WHERE category = '" + category + "'";
    return jdbcTemplate.query(sql, orderRowMapper);
}
~~~

Phép thử SAST cần xét **source** `@RequestParam category` (giá trị do HTTP caller điều khiển), **điểm xây SQL syntax** và **sink** `jdbcTemplate.query`. Đây là một **source-level unsafe SQL composition**; chưa cần gửi payload khai thác để thấy vì sao phải dùng parameter binding.

### 9.2. Tập câu hỏi triage

| Câu hỏi | Evidence cần thu |
| --- | --- |
| Input có thực do người dùng điều khiển? | Đường controller/request binding |
| Có mapping/allowlist làm thành hằng an toàn không? | Implementation validation |
| Chỗ nào đưa input vào SQL syntax? | Dòng xây `sql` |
| Sink thực thi statement nào? | Signature/overload của JDBC API |
| Code có được deploy trong bản liên quan? | Build/commit/module inventory |
| Có paths khác qua helper không? | References/callers trong phạm vi |
| Tool đã quét đủ module? | Semgrep diagnostics, skip list |

Kết luận mẫu: **Confirmed source-level unsafe SQL query construction, needs remediation**. Không ghi “SQLi đã được khai thác thành công” nếu không có runtime evidence phù hợp.

### 9.3. Một ví dụ rule local hẹp

~~~yaml
# Ví dụ quy tắc pattern, KHÔNG tự suy ra taint path.
rules:
  - id: lab.jdbc-concat-direct
    languages: [java]
    severity: WARNING
    message: Direct SQL string concatenation; review source and sink.
    pattern: $DB.query($LEFT + $RIGHT, ...)
~~~

Rule này có thể **không match** nếu SQL được ghép ở biến `sql` rồi mới đưa vào `query(sql,...)`. Điều đó cho thấy vì sao **0 matches của một rule pattern không chứng minh không có rủi ro**. Khi dùng rules có taint tracking, cần xác nhận phiên bản Semgrep, ruleset và framework models thật sự hỗ trợ đường dữ liệu cần kiểm.

## 10. Đọc CodeQL path và xác nhận có cùng root cause

CodeQL có thể xuất **SARIF với result locations và code flows** khi query tương ứng hỗ trợ. Tuy nhiên kết quả phụ thuộc **CodeQL database extraction, language/version, query suite, source/sink models và query pack**; không mặc định lúc nào cũng có dataflow hoàn chỉnh.

### 10.1. Đường path giả định

~~~text
CodeQL OBS-S02 (illustrative)
  source: OrdersController.search(@RequestParam category)
      |
      v
  concatenation: "SELECT ..." + category
      |
      v
  sink: JdbcTemplate.query(sql, mapper)
  file: OrdersController.java
  revision: R1
~~~

Nếu OBS-S01 của Semgrep và OBS-S02 cùng mô tả source, sink, location và root cause này, có thể **liên kết thành một canonical finding `SEC-ORDERS-017`**. Giữ cả hai observations để cho biết **hai detectors đã quan sát thế nào**, không cần tạo hai tickets sửa độc lập.

### 10.2. Ba điều kiện trước khi tin vào CodeQL path

1. **Database hợp lệ:** extraction Java có thật sự xử lý controller, dependencies, generated sources cần thiết?
2. **Query hợp lệ:** query/security suite nào chạy, pack version ra sao, có errors/partial results?
3. **Path hợp lệ:** người review đã mở source ở revision đúng, hiểu các bước qua wrapper và sanitizer?

Một `CodeQL 0 results` do database thiếu module **không được dùng để bác bỏ** source-level risk do Semgrep hoặc reviewer đã xác minh.

### 10.3. Khi nào không nên gộp?

Giả sử CodeQL có thêm một path từ **message queue input** tới một repository method khác. Dù đều là SQLi, hai đường có thể cần sửa ở hai method khác nhau. Hồ sơ cần lưu **affected paths**; chỉ gộp nếu một remediation loại bỏ cùng root cause và reviewer xác nhận không mất coverage.

## 11. Đọc alert ZAP: 200, 403 hoặc 500 chưa là kết luận

Trong lab, ZAP tạo OBS-D01: request `GET /lab/orders/A1` có một response được ghi `200`. Người mới học có thể gọi ngay là **Broken Object Level Authorization (BOLA)** vì actor B được kỳ vọng không đọc object A. Nhưng evidence card cho biết **session B đã hết hạn** khi request được gửi, vì vậy chưa có proof actor B authenticated và business handler trả đúng A1.

### 11.1. Ma trận đối chứng cho API authorization

| Case | Actor | Object | Điều cần thấy | Vai trò |
| --- | --- | --- | --- | --- |
| P1 | user-a-lab | A1 | Thành công và body là A1 | Positive control owner |
| P2 | user-b-lab | B1 | Thành công và body là B1 | Positive proof B session |
| N1 | user-b-lab | A1 | Không lộ private fields của A1 | Negative authorization test |
| P3 | user-b-lab | /lab/me | Chủ thể/tenant B đúng và phiên còn hạn | Authentication control |

Chỉ khi **P2/P3 hợp lệ ở thời điểm gần N1**, N1 tới đúng endpoint, object A1 có ground truth quyền sở hữu, và response chứa dữ liệu cấm, mới có căn cứ xác minh violation. Status **200 HTML login** là setup problem, còn **403 do CSRF/WAF** không chứng minh object guard đúng.

### 11.2. Kết luận cho OBS-D01

~~~text
Observation: 200 reported for /lab/orders/A1.
Missing proof:
  - valid user-b-lab identity at request time
  - business JSON of A1 rather than login/index response
  - owner/tenant policy and cache behavior
Disposition:
  INVALID_AUTH_SETUP / NEEDS_VERIFICATION
  NOT CONFIRMED BOLA
Next action:
  Re-establish approved test session and controls in isolated lab.
~~~

Không gắn `FALSE_POSITIVE` ngay; **setup failure** không chứng minh hypothesis sai. Không tự xoay token, đổi IP hoặc tăng tốc request để né rate limit. Nếu không có môi trường/identity được duyệt, ghi **NOT_TESTED**.

### 11.3. DAST và root-cause evidence

Ngay cả khi B đọc A1 thật trong môi trường test, nguyên nhân có thể là **authorization guard thiếu**, **shared cache leakage**, **session mixing** hoặc policy chia sẻ. Ghi bằng chứng về **response body, principal thực, Cache-Control/Vary, trace ID và deployment image**, rồi mới kết luận root cause và quyết định fix phù hợp.

## 12. Ma trận bằng chứng và trạng thái xác minh

Trước khi cho một finding chuyển từ **NEEDS_TRIAGE** sang **CONFIRMED**, reviewer cần đánh giá **độ tin cậy của phép đo** lẫn **độ tin cậy của giả thuyết**.

| Trường hợp | Scan/test hợp lệ? | Bằng chứng giả thuyết | Phân loại phù hợp |
| --- | --- | --- | --- |
| Semgrep báo raw SQL concat; code review có HTTP source và JDBC sink | Có nếu required files/rules đã scan | Source-level path rõ | Confirmed source issue |
| Semgrep báo concat toàn constants | Có | Không có untrusted source | FP nếu rule báo injection |
| CodeQL 0 results nhưng extraction thiếu OrdersController | Không đủ | Không có path do thiếu input | SCAN_COVERAGE_FAILURE |
| ZAP 200 HTML login | Không đủ business authentication | Chưa tới handler order | AUTH_SETUP_FAIL |
| ZAP B session hợp lệ, B đọc A1 private data trái policy | Có khi đối chứng đủ | Runtime violation | Confirmed candidate, owner review |
| ZAP 500 với input lạ | Có thể đã gửi đúng route | Chưa rõ root cause | Needs verification |
| Hai rules cùng root cause, cùng asset | Có | Trùng đường sửa | Duplicate observation |
| Finding liên quan method không deploy ở bản mục tiêu | Có thể | Cần proof deployment | Not applicable hoặc legacy risk review |
| Issue tồn tại, người có thẩm quyền duyệt exception | Bằng chứng vẫn giữ | Vấn đề chưa fix | RISK_ACCEPTED, không CLOSED_FIXED |

### 12.1. Từ ngữ cần ghi chính xác

- **Confirmed in source**: đã xác minh cấu trúc mã nguy hiểm tại vị trí cụ thể.
- **Confirmed in authorized staging**: đã quan sát đúng hành vi sai trên test identity/fixture được cấp.
- **Suspected/needs verification**: còn thiếu đường dữ liệu, policy hoặc đối chứng.
- **Not reproducible**: thử lại không thành công; chưa đủ phủ định giả thuyết.
- **False positive**: có bằng chứng cụ thể giả thuyết rule sai tại scope đó.
- **Fixed/verified**: đã có bản sửa và chạy lại kiểm phù hợp.

### 12.2. Chống “suy luận nhảy bước”

~~~text
Observation: HTTP 500
Bad inference: "Confirmed SQL injection exploited."
Valid inference: "Server error observed; root cause unverified."

Observation: scanner returns 0 findings
Bad inference: "No vulnerabilities exist."
Valid inference: "No results under this valid scope/ruleset, if health confirmed."

Observation: warning dismissed
Bad inference: "Risk resolved."
Valid inference: "A workflow state changed; reviewer evidence still required."
~~~

## 13. Hồ sơ False Positive: bác bỏ giả thuyết, không chỉ nhấn Dismiss

Một finding có thể bị tool báo sai vì **rule quá rộng**, framework wrapper được mô hình hóa chưa chính xác, dữ liệu không đáng tin đã được xử lý bằng cơ chế phù hợp hoặc code chỉ chứa hằng số. Khi đóng với lý do **False Positive**, người duyệt phải ghi **đúng logic làm giả thuyết sai**.

### 13.1. Trường hợp hai hằng số

~~~java
// Dữ liệu không đến từ user input.
String sql = "SELECT id FROM lab_orders WHERE active = " + "1";
jdbcTemplate.query(sql, rowMapper);
~~~

Nếu một rule pattern gắn nhãn SQL injection ở đoạn này, reviewer có thể xác định **mọi thành phần nối đều là literal cố định**, không có source từ HTTP hay dữ liệu bên ngoài. Đó là **FP candidate của hypothesis về untrusted input**, với điều kiện reviewer đã kiểm **đúng version source**, không có các bước khác ghi đè biến.

### 13.2. Record FP mẫu

~~~yaml
false_positive_decision:
  canonical_finding: SEC-ORDERS-019
  related_observation: OBS-S03
  rule_id: lab.jdbc-concat-direct
  scope: OrdersController.staticQueryFixture
  source_commit: R1-lab-placeholder
  hypothesis: untrusted_input_controls_sql_syntax
  disproving_evidence:
    - both_concatenated_parts_are_compiled_constants
    - no_untrusted_source_in_the_reviewed_path
  reviewer: assigned-appsec-reviewer
  status: CLOSED_FP
  revisit_if:
    - source_expression_changes
    - caller_or_dataflow_changes
    - rule_model_changes
~~~

Đây là hồ sơ **minh họa**, không phải schema Semgrep có thể import. Không sử dụng mẫu chỉ vì message có vẻ nhiễu; phải kiểm **đúng occurrence** được công cụ báo.

### 13.3. Vì sao không suppress toàn bộ rule?

Nếu tắt rule SQL concat cho cả repo vì một match hằng số, sau đó một PR nối HTTP input trực tiếp vào SQL sẽ không được phát hiện bởi rule ấy. Giải pháp hợp lệ có thể là **tối ưu rule, gắn suppression cục bộ có reasoning hoặc dùng taint-aware rule**. Khi thay rule, luôn test cả **vulnerable positive** và **safe negative fixtures**, lưu version/approver.

## 14. Duplicate, Not Applicable và “không tái hiện” cần cách đóng khác nhau

### 14.1. Duplicate

Đặt `SEC-ORDERS-017` chứa cả OBS-S01 và OBS-S02. Nếu một observation vẫn được lưu ở hệ thống riêng, có thể đánh dấu `CLOSED_DUPLICATE` với **canonical link**, nhưng **canonical finding vẫn mở** cho tới khi root cause được xử lý.

Hồ sơ duplicate cần:

- Canonical issue ID còn tồn tại và có owner.
- Lý do hai reports phản ánh cùng root cause.
- Các affected paths và environments không bị mất.
- Không xóa observation gốc khỏi audit.
- Khi canonical issue được fix, mọi required tool paths được chạy lại theo policy.

### 14.2. Not Applicable

Một rule có thể báo ở đoạn code thuộc **test fixture hoặc generated sample không được deploy**. Chỉ ghi `NOT_APPLICABLE` khi có **bằng chứng về build/package/entry-point**, không dựa trên tên file “test” hoặc “legacy” một cách máy móc. Code legacy vẫn có thể nằm trên runtime path.

### 14.3. Not Reproducible

Khi một DAST alert không thể tái hiện vì token hết hạn, staging image thay đổi hoặc fixture đã bị reset, trạng thái đúng là **NOT_REPRODUCIBLE / NEEDS_VERIFICATION**, không tự FP. Cần ghi attempts nằm trong quota, auth/fixture status, target version và điều kiện thử lại.

### 14.4. So sánh ba quyết định

| Decision | Cần chứng minh | Điều không được làm |
| --- | --- | --- |
| **FP** | Giả thuyết cụ thể sai ở scope xác định | Bỏ qua các paths khác chỉ vì một sample safe |
| **Duplicate** | Cùng root cause và canonical finding còn theo dõi | Xóa issue thực hoặc gộp nhầm hai assets |
| **Not Applicable** | Component không có rủi ro theo phạm vi được chứng minh | Tự loại production code vì nằm trong thư mục legacy |
| **Not Reproducible** | Không tái hiện dưới điều kiện đã ghi | Gọi đó là proof không có vulnerability |

## 15. Đánh giá mức độ nghiêm trọng và tác động kinh doanh

Severity của rule và **mức độ ảnh hưởng đối với asset** không phải một thứ. Đánh giá nên xét **khả năng khai thác/reachability, điều kiện tiên quyết, loại dữ liệu, quyền, tenant isolation, tác động bảo mật và controls hiện có**. Không tự đưa một con số CVSS nếu không có đủ thông tin hoặc chính sách tổ chức quy định phương pháp khác.

### 15.1. Các chiều cần xem

| Chiều | Câu hỏi | Ví dụ orders-api |
| --- | --- | --- |
| **Asset criticality** | Service chứa/tác động dữ liệu gì? | Orders và quyền xem của từng tenant |
| **Exposure** | Internal, partner hay public API? | Endpoint search qua public gateway |
| **Reachability** | Có thể gọi từ request đã xác thực không? | Controller nhận HTTP category |
| **Privilege required** | Cần user thường, admin hoặc không login? | User thường được gọi search |
| **Data sensitivity** | Có thông tin riêng hoặc tài sản quan trọng? | Dữ liệu đơn hàng synthetic trong lab, dữ liệu thật có thể nhạy cảm |
| **Impact** | Confidentiality, integrity, availability? | Khả năng đọc/đổi dữ liệu ngoài quyền |
| **Compensating controls** | Gateway, WAF, DB permissions, feature flag? | Có thể giảm exposure nhưng không sửa code |
| **Evidence confidence** | Có chứng minh source path và runtime chưa? | Confirmed source, runtime not tested |

### 15.2. Tránh tính điểm tự động từ số alerts

Hai reports cùng root cause không làm severity tăng gấp đôi. Ngược lại, một issue low severity của tool có thể liên quan **cross-tenant exposure** và cần escalation sau khi xác minh business policy. Ghi **raw tool severity** và **assessed risk** riêng để review lại được khi threat model thay đổi.

### 15.3. Ví dụ kết luận rủi ro có giới hạn

~~~text
Finding: SEC-ORDERS-017
Verification: confirmed source-level unsafe SQL composition
Asset exposure: API reachable by authenticated lab users
Potential impact: query manipulation depending on DB privileges
Runtime exploitation: not tested
Priority: remediation before merge under sample lab policy
Confidence: high for unsafe composition; not quantified for exploit impact
~~~

Việc có **risk lớn tiềm năng** không cho phép claim “đã khai thác thành công” khi chưa có evidence. Kết luận cần giữ sự khác biệt giữa **confirmed root-cause pattern** và **full runtime exploitability**.

## 16. Từ severity đến SLA và quyết định ưu tiên

**SLA xử lý** là cam kết vận hành của tổ chức, cần gắn với severity/priority, vòng đời asset, kỳ phát hành và các nghĩa vụ hợp đồng. Không có một con số ngày cố định phù hợp mọi team.

### 16.1. Ví dụ ma trận nội bộ

| Priority minh họa | Quyết định PR | Hành động |
| --- | --- | --- |
| **P0: confirmed blocking issue** | BLOCK/HOLD | Owner sửa hoặc risk escalation có thẩm quyền |
| **P1: high-impact suspected** | HOLD pending verification | AppSec xác minh trong review window |
| **P2: medium with control** | Theo policy dự án | Tạo remediation item và deadline |
| **P3: low/legacy debt** | Không tự block mọi PR | Backlog có owner, review và lịch xử lý |
| **SCAN_FAILURE** | HOLD độc lập với P0–P3 | Platform/CI owner khắc phục scan |

Đây là **policy học tập**, không phải lịch xử lý mặc định của bất kỳ tổ chức nào. Với lỗ hổng đang bị khai thác hoặc có dấu hiệu incident, cần dùng **incident response/escalation** thay vì SLA thông thường.

### 16.2. Mốc cần lưu trong hồ sơ

~~~yaml
triage_sla_record:
  finding_id: SEC-ORDERS-017
  discovered_at: recorded_in_utc
  assigned_at: recorded_in_utc
  verification_due: from_approved_sla
  remediation_due: from_approved_sla
  owner: application_developer
  reviewer: appsec_reviewer
  escalation_if_missed: project_security_owner
  current_state: FIX_IN_PROGRESS
~~~

Không đặt `due` theo ngày mở scanner mà bỏ qua thời gian issue đã tồn tại nếu policy bắt đầu tính từ **first detected** hoặc **confirmed**; chọn sự kiện đúng và ghi rõ.

## 17. Vai trò, phân quyền và phê duyệt độc lập

Một người có thể viết code, chạy scan và tạo ticket; điều đó không có nghĩa người ấy nên **tự phê duyệt risk exception và tự đóng lỗi**. Tách trách nhiệm giúp quyết định có thể kiểm toán.

### 17.1. Ma trận RACI

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Developer | AppSec | App/risk owner | CI/platform |
| --- | --- | --- | --- | --- |
| Nhận và liên kết observations | R | A | I | C |
| Xác minh code/source path | R | A | C | I |
| Kiểm runtime bằng test identities | R/C | A | C | C |
| Đánh giá business impact | C | R | A | I |
| Sửa root cause và regression test | R/A | C | I | C |
| Duyệt false positive có evidence | C | A/R | I | I |
| Duyệt risk acceptance | I | C/R | A theo policy | I |
| Chỉnh quality gate/ruleset | C | A/C | C | R |
| Kiểm bản fix và closure | R chuẩn bị | A xác minh | I/C | C |
| Xử lý scanner/setup failure | C | C | I | A/R |

Đây là phân công **tham khảo**, cần điều chỉnh theo tổ chức. Nếu một người kiêm nhiều vai trò, dùng **independent reviewer** hoặc cơ chế approval tương đương cho quyết định có rủi ro cao.

### 17.2. Quyền hệ thống cần tách

- **Create finding** không tự đồng nghĩa **resolve as FP**.
- **Update code** không đồng nghĩa **approve fix verification**.
- **Request exception** không đồng nghĩa **approve exception**.
- **Manage rule/profile** không được âm thầm giúp PR của chính mình qua gate.
- **Delete artifact** không đồng nghĩa **delete audit history**.

Review permissions của issue tracker, scanner, CI status checks và storage phải tương thích; chỉ ghi tên approver vào một YAML không tạo ra quyền kiểm soát nếu ai cũng sửa được file đó.

## 18. Mẫu hồ sơ phát hiện chuẩn hóa

Một hồ sơ nên giữ **nhận dạng, bằng chứng, tác động, xử lý và lịch sử quyết định** trong một schema logic. Nó có thể được lưu trong issue tracker, evidence platform hoặc file có quyền; ví dụ YAML sau là **tài liệu tham chiếu**, không phải API chính thức của Semgrep/CodeQL/ZAP.

~~~yaml
finding_dossier:
  id: SEC-ORDERS-017
  title: Untrusted category used in raw SQL construction
  category: injection
  project: orders-security-lab
  assets: [orders-api]
  environment: approved-training-repository
  canonical_root_cause:
    source: OrdersController.search_request_category
    sink: JdbcTemplate.query
    description: HTTP_value_concatenated_into_SQL_syntax
  observations:
    - id: OBS-S01
      tool: semgrep
      evidence_ref: restricted-semgrep-report-id
    - id: OBS-S02
      tool: codeql
      evidence_ref: restricted-codeql-report-id
  provenance:
    source_revision: R1-lab-placeholder
    ruleset_version: verified-at-run
    required_modules_covered: verify-from-diagnostics
    scan_health: HEALTHY_only_after_verified
  risk:
    tool_severity: preserve_each_observation
    assessed_priority: P0_sample_policy
    impact_rationale: potential_data_access_beyond_intended_query
    runtime_exploit_verified: false
  triage:
    status: CONFIRMED_SOURCE_LEVEL
    reviewer: assigned_appsec
    verified_at: recorded_datetime
    rationale: HTTP_source_to_raw_SQL_syntax
  remediation:
    owner: orders_developer
    target_fix: parameter_binding
    due_at: approved_policy_due
    fix_commit: null
  exception:
    active_id: null
  closure:
    state: OPEN
    closure_reason: null
    verified_revision: null
    verified_by: null
  evidence_handling:
    classification: confidential
    storage: approved_restricted_evidence_store
    retention: approved_policy
~~~

### 18.1. Các trường bắt buộc theo nhóm

| Nhóm | Trường không được bỏ |
| --- | --- |
| Identity | Canonical finding ID, project, asset, title, category |
| Observation links | Tool IDs, report references, time/revision |
| Reproduction/context | Source path hoặc endpoint, actor, environment, fixture |
| Verification | Evidence, reasoning, reviewer, outcome và giới hạn |
| Risk | Tool severity, assessed impact, priority, due date |
| Ownership | Developer, AppSec reviewer, risk approver khi cần |
| Remediation | Plan, code/build revision, tests và owner |
| Exception | ID, status, approver, expiry và controls bù |
| Closure | Resolution, verifier, date, evidence digests |
| Audit/data | Classification, access/retention và history |

Không thêm giá trị giả để “đủ field”. Nếu một thông tin chưa rõ, dùng **UNKNOWN/NEEDS_VERIFICATION có owner**; không điền **false**, **0** hoặc **PASS** khi nguồn dữ liệu thực chưa được xác minh.

## 19. Remediation record: sửa root cause chứ không sửa màu dashboard

Khi finding đã được xác minh, ticket cần mô tả **lỗi ở đâu, fix ra sao và kiểm cái gì để biết fix đúng**. “Suppress warning” hoặc “đổi severity xuống INFO” không phải sửa root cause.

### 19.1. Ví dụ fix SQL value injection

Mã R1 không an toàn:

~~~java
String sql = "SELECT id FROM lab_orders WHERE category = '" + category + "'";
return jdbcTemplate.query(sql, rowMapper);
~~~

Mã R2 dùng **bound SQL value**:

~~~java
String sql = "SELECT id FROM lab_orders WHERE category = ?";
return jdbcTemplate.query(sql, rowMapper, category);
~~~

Đoạn ví dụ chỉ thể hiện API usage; mã production phải có exception handling, authorization, paging và các yêu cầu khác phù hợp. **Prepared binding xử lý value**, không tự an toàn cho dynamic table/column identifiers; với identifiers cần **allowlist/mapping**.

### 19.2. Checklist của developer trước khi gửi review

- Fix nằm ở **root cause hoặc sink/shared helper** thích hợp, không chỉ một path khiến issue hiện trên dashboard.
- Đã tìm **callers, alternate routes, overloads** và các module dùng helper.
- Test nghiệp vụ cho category hợp lệ vẫn đạt; không sửa bằng cách vô hiệu hóa endpoint không có căn cứ.
- Có **regression test xác minh SQL value được bind**, không chỉ HTTP 200.
- Không thêm một sanitizer tự đặt tên “safe” nhưng không bảo đảm syntax separation.
- Build, commit và PR có provenance rõ; kiểm CI status thuộc **đúng revision**.
- Không sửa ruleset/source exclusions để issue biến mất nếu không có review riêng.

### 19.3. Mẫu remediation record

~~~yaml
remediation:
  finding_id: SEC-ORDERS-017
  owner: orders-developer
  root_cause: HTTP_category_joined_to_SQL_syntax
  chosen_fix: JDBC_parameter_binding_for_value
  affected_paths_reviewed:
    - OrdersController.search
    - OrderRepository.searchByCategory
  fix_commit: R2-lab-placeholder
  pull_request: training-pr-id
  regression_assertions:
    - valid_category_returns_expected_fixture
    - no_user_value_inserted_into_SQL_syntax
  rollout_target: isolated-lab-staging
  verification_status: AWAITING_VERIFICATION
~~~

Không điền **`fix_commit`** bằng nhánh chung hoặc ticket title. Reviewer phải đối chiếu **commit SHA thực** trong dự án được phép và tên artifact chứng minh bản sửa.

## 20. Verification after fix: điều kiện đóng lỗi ở mức mã và runtime

Một finding có thể biến mất sau re-scan vì **tệp bị exclude, scanner fail, rule ID thay đổi hoặc baseline được reset**. Vì vậy phải xác minh hai trục: **remediation evidence** và **detection/verification coverage**.

### 20.1. Bộ kiểm R1 → R2

| Bước | R1 (trước fix) | R2 (sau fix) |
| --- | --- | --- |
| Source revision | Có SQL value concat | Có parameter binding |
| Rule/query set | Semgrep/CodeQL theo manifest | Same/equivalent verified config |
| Scan health | Required Java paths analyzed | Required Java paths vẫn analyzed |
| Finding tại root cause | Có observation | Không còn pattern/path cũ |
| Source code review | Input đi vào SQL syntax | Input được truyền làm parameter |
| Unit/integration test | Có controlled failure/ground truth nếu lab cung cấp | Test valid input và binding đạt |
| Runtime staging | IMG-R1 nếu test | IMG-R2 đúng source revision nếu test |
| Closure | OPEN | Chỉ đóng khi reviewer xác minh đủ |

### 20.2. Thứ tự xác nhận

1. **Chốt source:** kiểm diff R1 → R2 và PR được merge theo quy trình.
2. **Kiểm build:** code R2 biên dịch/test thành công; không dùng một run của commit cũ.
3. **Kiểm scope:** đủ required modules và rules của Semgrep/CodeQL.
4. **Re-scan:** evidence có job ID, tool/rule version, healthy diagnostics và report hợp lệ.
5. **Kiểm regression:** test guard/property cần bảo vệ, không chỉ chức năng tổng quát.
6. **Kiểm deploy khi cần:** staging image thực mang R2; không test IMG-R1 rồi gắn closure cho R2.
7. **Review độc lập:** reviewer so bằng chứng, ghi điều đã chứng minh và giới hạn.
8. **Đóng có audit:** trạng thái `CLOSED_FIXED` gắn fix revision, review và ngày.

### 20.3. Nếu runtime không thể kiểm lại?

Có trường hợp source-level finding đã được sửa nhưng môi trường staging không có điều kiện tái hiện. Khi ấy phải tách **“source-level remediation verified”** khỏi **“runtime behavior not tested”**. Policy dự án có thể cho phép đóng ở mức source hoặc yêu cầu HOLD chờ DAST; không tự khẳng định **“vulnerability eliminated in production”** nếu chưa có deployment/proof liên quan.

### 20.4. Biểu mẫu đóng lỗi đã sửa

~~~yaml
closure_candidate:
  finding_id: SEC-ORDERS-017
  requested_resolution: CLOSED_FIXED
  source_before: R1-lab-placeholder
  source_after: R2-lab-placeholder
  fix_pr: training-pr-id
  source_review: parameter_binding_verified
  tests:
    business_regression: PASS
    binding_security_regression: PASS
  rescans:
    semgrep: HEALTHY_and_path_no_longer_reported
    codeql: CHECK_REQUIRED_QUERY_AND_SCOPE
  runtime_if_required:
    deployed_image: IMG-R2-lab-placeholder
    control_results: record_actual_outcome
  independent_reviewer: assigned-appsec
  closure_decision: PENDING_APPROVAL
~~~

Không đặt `CLOSED_FIXED` trước khi những trường bắt buộc theo policy thực sự được xác minh; các giá trị **PASS** trong ví dụ là kỳ vọng khi hoàn tất lab, không phải kết quả run ở cuộc hội thoại này.

## 21. Ngoại lệ là gì, và khi nào cần đề nghị?

**Ngoại lệ (exception/waiver)** là quyết định có điều kiện cho phép không đáp ứng ngay một yêu cầu thông thường. Hai loại thường bị gộp:

- **Process exception:** một bước kiểm tạm thời chưa chạy được do hạ tầng hoặc khả năng công cụ, cần compensating verification và hạn khôi phục.
- **Risk acceptance:** finding có thật, risk owner chấp nhận tồn tại trong phạm vi xác định với căn cứ và controls bù, không đồng nghĩa vulnerability được sửa.

Không dùng từ **false positive** để né quy trình risk acceptance. Nếu vấn đề thật, reviewer không thể biến nó thành FP bằng một bình luận “khó sửa trước release”.

### 21.1. Khi nào không nên cấp ngoại lệ?

- Không rõ owner/approver hoặc người yêu cầu **tự duyệt**.
- Chưa kiểm mức độ nhạy cảm, exposure hoặc nghĩa vụ pháp lý/hợp đồng.
- Vấn đề có dấu hiệu **actively exploited/incident** cần escalation khẩn.
- Thiếu bằng chứng scanner vì **module bị bỏ qua** và không có phép kiểm bù đáng tin.
- Đề nghị “chấp nhận vĩnh viễn”, không có ngày review hoặc ngày hết hạn.
- Controls bù chỉ là lời hứa, không có bằng chứng thực thi hoặc giám sát.
- Scope của ngoại lệ quá rộng, ví dụ tắt mọi SQLi rules cho toàn repo.
- Rủi ro vượt thẩm quyền chấp nhận theo chính sách tổ chức.

### 21.2. Bộ câu hỏi trước khi xem xét ngoại lệ

| Câu hỏi | Bằng chứng cần |
| --- | --- |
| Vấn đề có thật không? | Finding và verification status |
| Vì sao chưa thể xử lý? | Technical blocker/dependency và kế hoạch |
| Phạm vi nào chịu rủi ro? | Service, endpoints, tenants, environment, release |
| Có biện pháp bù gì? | Guard, policy, rollout restriction, monitoring, isolation |
| Điều gì làm rủi ro tăng? | Exposure, dữ liệu, cấu hình hoặc asset changes |
| Ai chịu trách nhiệm? | Risk owner và remediation owner |
| Ai được duyệt? | Approver độc lập với thẩm quyền phù hợp |
| Ngoại lệ hết hạn khi nào? | Date, review cadence, automatic escalation |
| Có nghĩa vụ bên ngoài? | Legal/compliance/contract consultation nếu cần |

### 21.3. Nguyên tắc giới hạn ngoại lệ

Một ngoại lệ chỉ nên áp dụng tới **specific finding/asset/revision/release window**. Nếu cần mở rộng sang endpoint mới, tenant mới hoặc version mới, phải đánh giá lại. Không lấy quyết định chấp nhận rủi ro ở **lab staging** để mặc nhiên cho phép rủi ro tương tự trong **production**.

## 22. Mẫu yêu cầu ngoại lệ có thể kiểm toán

Giả sử OBS-S04 là một finding **đã được xác minh** ở legacy export path trong lab. Team chưa sửa được trước một mốc release training, nhưng đã chặn chức năng đó cho người dùng ngoài nhóm nội bộ trong lab. Yêu cầu ngoại lệ phải mô tả chính xác **rủi ro còn lại**, không gọi nó là fixed.

~~~yaml
# Ví dụ quản trị nội bộ, không phải CI/issue-tracker API có thể import.
exception_request:
  id: EXC-LAB-006
  canonical_finding: SEC-ORDERS-020
  exception_type: risk_acceptance
  status: REQUESTED
  requested_by: orders-api-owner
  risk_owner: designated-application-risk-owner
  approver: independent-authorized-approver
  reason: legacy_export_replacement_not_ready_in_training_release
  evidence:
    triage: restricted-finding-reference
    source_revision: R1-lab-placeholder
    scanner_health: recorded
    threat_model: reviewed
  scope:
    service: orders-api-lab
    component: LegacyExportService
    environment: isolated-training-only
    affected_function: lab_legacy_export
    production_exposure: not_approved
  compensating_controls:
    - feature_not_exposed_outside_authorized_lab_group
    - lab_identity_role_allowlist
    - monitoring_and_audit_review
  validation:
    control_evidence: restricted-control-check-id
    reviewer: assigned-appsec
  milestones:
    fix_owner: assigned-developer
    remediation_due: approved-policy-date
    exception_expires: approved-expiry-date
    next_review: approved-review-date
  invalidate_on:
    - environment_or_exposure_change
    - control_failure
    - new_affected_endpoint
    - evidence_of_active_exploitation
  decision:
    approved_by: null
    approved_at: null
    decision: PENDING
~~~

Không chuyển `status: REQUESTED` thành `APPROVED` chỉ vì đủ YAML fields. Cần **quy trình phê duyệt thật**, người duyệt có quyền và evidence về controls bù đang hoạt động.

### 22.1. Phân biệt ngoại lệ và thời gian khắc phục

Một ticket có `remediation_due` sau hai tuần không tự làm PR được merge nếu policy yêu cầu **fix before merge**. Cần có quyết định ngoại lệ **trước hành động vượt gate**, ghi phạm vi áp dụng; không phê duyệt hồi tố sau khi phát hành ngoài quy trình.

### 22.2. Theo dõi control bù

- Feature flag phải được xác nhận **đúng môi trường và bản build**, không chỉ có trong source.
- Access restrictions phải được kiểm bằng **positive/negative lab actors**.
- Monitoring cần alert/correlation thật, không chỉ ghi “có log”.
- Không để exception tiếp tục hợp lệ nếu security control đã bị thay hoặc tắt.
- Nếu risk owner chấp nhận một phần rủi ro, cần nói rõ **residual risk**.

## 23. Ngoại lệ hết hạn và tình huống cần mở lại

Một ngoại lệ còn hiệu lực là **trạng thái tạm thời**, không phải closed forever. Hệ thống quản trị nên kiểm hạn, owner và controls, đồng thời cảnh báo trước khi hết hạn; nếu hết hạn mà không có renewal/fix hợp lệ, gate không được tự áp dụng ngoại lệ cũ.

### 23.1. Chu kỳ kiểm soát

~~~mermaid
flowchart TD
    A["Exception REQUESTED"] --> B{"Authorized approval?"}
    B -->|Không| C["REJECTED; finding remains actionable"]
    B -->|Có| D["APPROVED with scope + expiry"]
    D --> E["Periodic control/owner review"]
    E --> F{"Control failed or exposure changed?"}
    F -->|Có| G["REOPEN / ESCALATE"]
    F -->|Không| H{"Expired?"}
    H -->|Không| E
    H -->|Có| I{"Fixed or approved renewal?"}
    I -->|Fixed and verified| J["CLOSED_FIXED"]
    I -->|New approved exception| D
    I -->|Neither| G
~~~

### 23.2. Các trigger cần ghi trong automation

| Trigger | Tác động |
| --- | --- |
| Ngày hết hạn tới gần | Nhắc owner chuẩn bị fix/review |
| Ngoại lệ hết hạn | Trả về OPEN/HOLD theo policy |
| Service chuyển staging → production | Yêu cầu đánh giá lại exposure và authority |
| Shared helper được gọi bởi endpoint mới | Cập nhật affected paths và impact |
| Control bù thất bại | Vô hiệu hóa exception theo policy và escalation |
| Risk owner đổi hoặc rời dự án | Gán owner/approval mới |
| Lỗ hổng được sửa và verify | Kết thúc exception, đóng issue theo fix evidence |

### 23.3. Exception record hết hạn

~~~text
Exception: EXC-LAB-006
Finding: SEC-ORDERS-020
Status: EXPIRED
Effective control: no longer authorizes bypass
Code status: issue still present until remediation verified
Required decision: block/hold or obtain a new approved exception
Prohibited action: silently extend expiration in the PR
~~~

Không tuyên bố `accepted risk` là một loại `fixed`. Nếu hệ thống chỉ có Closed, phải có **resolution và expiry monitor** để việc đóng giao diện không che mất nghĩa vụ xử lý.

## 24. Ma trận quyết định đóng lỗi: chứng cứ tối thiểu cho từng kết luận

**Đóng lỗi** là một hành động quản trị có điều kiện. Người review cần biết **đóng với lý do gì**, bằng chứng nào đáp ứng lý do ấy, và điều gì sẽ khiến phải mở lại.

### 24.1. Ma trận quyết định

| Quyết định | Điều kiện cần | Người xác nhận | Điều kiện mở lại |
| --- | --- | --- | --- |
| **CLOSED_FIXED** | Fix commit, tests, re-scan healthy; staging verification khi policy yêu cầu | Reviewer độc lập | Fix revert, path mới, regression |
| **CLOSED_FP** | Bằng chứng hypothesis sai trên scope cụ thể | AppSec/reviewer theo quyền | Dataflow, source, rule hoặc context đổi |
| **CLOSED_DUPLICATE** | Link canonical issue còn active và cùng root cause | Triage coordinator | Canonical bị đóng sai hoặc paths khác xuất hiện |
| **NOT_APPLICABLE** | Bằng chứng component không áp dụng ở asset mục tiêu | Owner + reviewer | Deployment/scope/reachability đổi |
| **RISK_ACCEPTED** | Approval đúng quyền, TTL, scope, controls bù | Risk owner/approver | Hết hạn/control fail/exposure tăng |
| **NEEDS_VERIFICATION** | Chưa đủ evidence | Assigned reviewer | Có thêm evidence; chưa được coi là Closed |
| **SCAN/SETUP_FAILURE** | Dữ liệu scan hoặc auth không hợp lệ | Scanner/CI owner | Rerun khỏe trên đúng scope |

Không ghi **CLOSED_FIXED** cho `OBS-D01` chỉ vì không tái hiện BOLA ở test session hết hạn. Cần **positive auth proof + negative object control** hoặc ghi chưa test thành công. Không đóng `SEC-ORDERS-017` nếu Semgrep rule bị disable và CodeQL database thiếu module.

### 24.2. Quy tắc “AND” cho fix verification

~~~text
FIX_CLOSURE_ELIGIBLE =
    root_cause_remediated
    AND fix_revision_identified
    AND required_tests_pass
    AND required_sast_health_valid
    AND no_unresolved_affected_path
    AND reviewer_approval
    AND (runtime_verification_pass OR runtime_not_required_by_approved_policy)
~~~

Đây là **logic mô tả**, không phải script có thể chạy. Một điều kiện `UNKNOWN` không được âm thầm chuyển thành `true`.

### 24.3. Hồ sơ quyết định đóng lỗi

~~~yaml
closure_decision:
  finding_id: SEC-ORDERS-017
  resolution: CLOSED_FIXED
  decision_at: recorded_timestamp
  decided_by: independent_appsec_reviewer
  policy_revision: SEC-CLOSURE-V2
  verified_fix:
    source_commit: R2-lab-placeholder
    build_image: IMG-R2-if-runtime_required
    code_review: approved
    security_regression: pass_from_real_lab_run
    semgrep_rescan: healthy_from_real_lab_run
    codeql_rescan: required_per_policy
    affected_paths_reviewed: true_after_verification
  linked_evidence:
    - source-diff-artifact
    - test-run-artifact
    - scan-report-artifact
  decision_reason: SQL_value_is_bound_not_concatenated
  reopen_on:
    - regression
    - new_affected_path
    - fix_revert
~~~

Trong bài này, các giá trị **PASS/APPROVED** chỉ là **mẫu điều cần chứng minh**, không xác nhận chúng đã xảy ra. Đối với sản phẩm thật, không đóng vấn đề trước khi reviewer có evidence cụ thể.

### 24.4. Bảo toàn lịch sử

Không overwrite trường `verification` từ *needs verification* thành *fixed* và xóa reasoning cũ. Giữ **timeline**: alert được tạo, evidence bổ sung, triage, ngoại lệ (nếu có), fix PR, re-scan, quyết định cuối. Khi phát hiện một kết luận cũ sai, tạo **reopen event** và reason; không xóa để làm bảng sạch.

## 25. Cổng chất lượng CI/CD sử dụng hồ sơ và ngoại lệ thế nào?

CI/CD thường nhận được **tool outputs** trước khi reviewer hoàn thành triage. Một gate đáng tin phải tách:

1. **Scan health** — scanner và required rules/source/DAST setup có đủ bằng chứng?
2. **Finding policy** — có các vấn đề mới blocking/unreviewed/confirmed không?
3. **Exception policy** — ngoại lệ có thực sự còn hiệu lực, đúng scope và được duyệt?
4. **Closure provenance** — fixes và status checks có thuộc **đúng PR commit/image** không?

### 25.1. Bảng quyết định minh họa

| Điều kiện | Sonar/SAST/DAST kết quả | Quyết định tổng hợp |
| --- | --- | --- |
| Scanner required fail | Không có report hợp lệ | **HOLD / SCAN_FAILURE** |
| Required module không analyzed | 0 findings trên phần còn lại | **HOLD / PARTIAL_COVERAGE** |
| Confirmed blocking new issue | Có TP chưa sửa | **FAIL** |
| High-impact unknown chưa được triage | Có alert cần review | **HOLD** |
| Accepted risk còn hạn và đúng phạm vi | Lỗi vẫn tồn tại, approver hợp lệ | **Có thể PASS theo exception policy**, không Fixed |
| Accepted risk hết hạn | Lỗi vẫn tồn tại | **FAIL/HOLD** |
| FP đã reviewer xác minh | Có evidence bác bỏ hypothesis | Không block occurrence đó theo policy |
| Fix trên R2 nhưng scan status của R1 | Status xanh cũ | **HOLD / STALE_RESULT** |
| SAST OK nhưng required authenticated DAST fail setup | Chưa có DAST business coverage | **HOLD** |
| Tất cả required checks đạt trên đúng revision | Findings đã xử lý hợp lệ | Eligible for merge/release review |

**Gate OK chỉ mô tả những checks được cấu hình và có hiệu lực**, không tuyên bố mọi lỗ hổng đều đã được phát hiện. Nếu một detector không được bật, report của nó không thể được dùng làm bằng chứng “không có issues”.

### 25.2. Policy YAML giả lập

~~~yaml
# PSEUDOCODE quản trị; không phải syntax thực thi của Semgrep/CodeQL/ZAP.
security_release_gate:
  id: LAB-RELEASE-GATE-V2
  revision_binding:
    require_exact_source_commit: true
    require_matching_deployed_image_for_dast: true
  scan_health:
    required_sources: approved_inventory
    required_rules: approved_rule_inventory
    require_valid_reports: true
    reject_scan_errors_or_partial_extraction: true
    reject_unknown_authentication_coverage: true
  findings:
    block_unapproved_confirmed_critical: true
    hold_unreviewed_high_impact: true
    require_canonical_issue_linkage: true
  exceptions:
    require_authorized_approval: true
    require_scope_match: true
    require_active_expiry: true
    require_compensating_control_evidence: true
    never_relabel_as_fixed: true
  closure:
    require_fix_revision: true
    require_regression_evidence: true
    require_independent_reviewer: true
  on_unknown_or_missing: HOLD
~~~

Để triển khai, cần map sang **trusted CI checks, issue tracker API, evidence store và approval controls** có thật. Không để PR author sửa policy gate, tắt job hoặc tự tạo “approved exception” mà không bị kiểm soát.

### 25.3. Dòng xử lý tổng hợp

~~~mermaid
flowchart TD
    A["PR/release exact revision"] --> B["SAST + tests + authorized DAST"]
    B --> C{"Required scan health valid?"}
    C -->|Không| X["HOLD: setup, scope, stale"]
    C -->|Có| D["Correlate canonical findings"]
    D --> E{"Blocking confirmed or high-risk unreviewed?"}
    E -->|Không| F["Check remaining required gates"]
    E -->|Có| G{"Fixed verified OR valid exception?"}
    G -->|Không| H["FAIL/HOLD"]
    G -->|Có| F
    F --> I{"All required checks pass?"}
    I -->|Không| H
    I -->|Có| J["Eligible for controlled merge/release"]
~~~

### 25.4. Chống hai kiểu “đóng xanh giả”

**Green by exclusion:** tắt rule, bỏ module, bỏ code vào generated directory hoặc đổi baseline để alert không còn new code. Kiểm **ruleset/exclusions/source inventory diff** trước và sau fix.

**Green by stale evidence:** dùng report của commit R1 sau khi PR force-push R2. Kiểm **source SHA, CI run, artifact ID, image digest và approval version**; nếu không khớp thì HOLD.

## 26. Case study A — Một root cause, hai công cụ và một bản sửa

### 26.1. Bối cảnh giả định

Trong R1, Semgrep ghi `OBS-S01` và CodeQL ghi `OBS-S02` cùng chỉ tới `OrdersController.search`. AppSec đọc code và xác minh giá trị category từ HTTP được nối vào SQL syntax.

~~~text
Revision: R1
Semgrep OBS-S01:
  Lab rule identifies SQL concatenation pattern.
CodeQL OBS-S02:
  Query path shows HTTP parameter reaching JDBC SQL execution.
Manual review:
  No parameter binding or safe allowlist in the reviewed path.
Canonical finding:
  SEC-ORDERS-017
Disposition:
  CONFIRMED_SOURCE_LEVEL
Runtime exploitation:
  NOT_TESTED
~~~

Hai tools cung cấp **hai phương thức quan sát**, không nên phát hành hai tickets “SQLi tại OrdersController” nếu cùng một root cause. Giữ liên kết hai reports và rà soát xem còn caller hoặc sink khác không.

### 26.2. Fix tại R2

Developer sửa raw concatenation thành query có placeholder `?` và bind category như SQL value. Test regression xác minh category được truyền làm **parameter value**, và business fixtures hợp lệ vẫn trả đúng dữ liệu.

### 26.3. Các quyết định

| Tình trạng | Kết luận |
| --- | --- |
| R1 có source-level issue | Confirmed; không merge theo blocking policy |
| Developer mở PR với R2 nhưng chưa scan | AWAITING_VERIFICATION |
| Semgrep alert biến mất nhưng rule bị disable | INVALID_VERIFICATION |
| Semgrep và CodeQL run healthy trên R2, tests đạt | Candidate CLOSED_FIXED |
| Reviewer xác nhận root cause và affected paths | CLOSED_FIXED theo policy |
| Runtime chưa test, nhưng policy yêu cầu DAST | HOLD cho release; ghi scope source-level đã verify |

Không chấm `CLOSED_FIXED` dựa trên **số findings giảm**. Cần có bằng chứng code fix, rule/scan health, correct revision và reviewer.

### 26.4. Timeline và audit

~~~text
Day 1  OBS-S01 and OBS-S02 collected for R1.
Day 1  AppSec correlates into SEC-ORDERS-017.
Day 1  Source-level issue confirmed, developer assigned.
Day 2  Fix PR R2 submitted with parameter binding.
Day 2  Required tests and scans rerun for R2.
Day 2  AppSec verifies evidence and approves CLOSED_FIXED.
Later  Regression reopens if a new path reintroduces SQL concatenation.
~~~

Ngày trong timeline là **thứ tự mô phỏng**, không phải log thật.

## 27. Case study B — DAST alert chưa hợp lệ và một cảnh báo sai có căn cứ

### 27.1. OBS-D01: phản hồi không chứng minh BOLA

ZAP tạo alert có response `200` cho endpoint `GET /lab/orders/A1`, nhưng **positive control B → B1 không thành công** và test session B đã hết hạn. Reviewer không thể khẳng định **actor B truy cập dữ liệu riêng của A1**. Kết luận đúng:

~~~yaml
review:
  observation: OBS-D01
  canonical_issue: SEC-ORDERS-018-candidate
  initial_claim: possible_bola
  verification_status: INVALID_AUTH_SETUP
  confirmed_vulnerability: false
  false_positive_proven: false
  next_steps:
    - obtain_authorized_valid_test_session
    - prove_user_b_can_access_B1
    - retry_negative_B_to_A1_within_quota
    - verify_response_business_fields_and_owner
  owner: api-security-lab-reviewer
~~~

**`confirmed_vulnerability: false` trong record trên có nghĩa “chưa xác nhận”, không tự là “đã bác bỏ”.** Trong hệ thống thực, nên lưu tri-state/verification enum thay vì một boolean mơ hồ.

### 27.2. OBS-S03: giả thuyết SQLi sai trên constants

Đối với rule match một câu SQL chỉ nối **two compiled constants**, reviewer đọc nguồn, chứng minh không có untrusted data ở expression/path được báo và gắn **CLOSED_FP** cho occurrence đó. Record có:

- Đúng rule ID, file, source revision.
- Các literal và đường gọi đã kiểm.
- Bằng chứng source không nhận input bên ngoài tại đoạn này.
- Reviewer độc lập và ngày quyết định.
- Quy tắc mở lại khi code đổi hoặc rule model cải tiến.

Không gộp OBS-S03 với `SEC-ORDERS-017` nếu nó là một **occurrence khác**; việc cùng rule family không biến chúng thành duplicate.

### 27.3. Bảng kết luận của case B

| Observation | Có đủ bằng chứng? | Kết luận |
| --- | --- | --- |
| OBS-D01 | Thiếu valid authentication và business response | NEEDS_VERIFICATION / SETUP_FAIL |
| OBS-S03 | Có code proof hai hằng số và no untrusted source | FP ở scope đã xem |
| New ZAP test B→A1 hợp lệ nhưng chỉ trả lỗi auth | Không, nếu B→B1 cũng fail | Setup failure |
| New ZAP test B hợp lệ và response trả riêng A1 | Cần policy/cache/identity review | Candidate confirmed runtime issue |

Nếu không có quyền truy cập staging hoặc identity, đánh **NOT_TESTED**, không tự chuyển sang FP.

## 28. Case study C — Ngoại lệ legacy còn hạn, hết hạn rồi và quyết định release

### 28.1. Bối cảnh

Giả sử `SEC-ORDERS-020` là một vấn đề ở `LegacyExportService` đã có reviewer xác minh. Nhóm chưa hoàn tất replacement nhưng có **feature restriction** trong lab, monitoring và kế hoạch fix được duyệt. Risk owner có thẩm quyền phê duyệt ngoại lệ `EXC-LAB-006` cho một release training cụ thể.

### 28.2. Ba mốc quyết định

| Thời điểm | Evidence/approval | Kết luận |
| --- | --- | --- |
| Khi request còn chờ | Chưa có approver | Finding vẫn action required; không bypass |
| Khi exception còn hạn | Approver, scope/controls/expiry hợp lệ | Có thể cho qua gate **trong phạm vi ngoại lệ** |
| Sau expiry | Không có fix hay renewal được duyệt | Exception không hợp lệ, **HOLD/FAIL** |

### 28.3. Nếu code được sửa trong lúc exception còn hạn

Khi `LegacyExportService` đã được sửa và verify ở revision phù hợp, có thể **kết thúc exception** và đóng finding theo **CLOSED_FIXED**. Hồ sơ vẫn phải giữ **lịch sử chấp nhận rủi ro trước đó**, không rewrite timeline như lỗi chưa từng tồn tại.

### 28.4. Nếu chức năng được mở cho production

Một ngoại lệ chỉ áp dụng **isolated-training-only** không cho phép bypass quy trình phát hành lên production. Khi tăng exposure, phải **đánh giá lại severity, controls bù và thẩm quyền**; kết quả có thể là yêu cầu sửa trước khi bật chức năng.

### 28.5. Câu hỏi quyết định

> Có cho phép một release dựa trên ngoại lệ đã hết hạn không?

Không. **Hết hạn** tức là không còn approval hợp lệ cho bypass. Phải **chặn/giữ theo policy** hoặc nhận một **quyết định renewal mới** đủ điều kiện, không tự sửa ngày hết hạn trong ticket hay pipeline.








## 29. Bài thực hành: từ observations tới closure

### 29.1. Đầu vào được cấp

Chủ lab cấp **năm evidence cards OBS-S01/S02/S03/S04/D01**, source snapshots R1/R2, scan-health manifests giả định, API actor/ownership policy và exception request EXC-LAB-006. Có thể làm hoàn toàn **offline**; khi có runner, chỉ thực thi scanners/tests trên repository được cấp quyền.

~~~text
Inputs (simulated):
  R1: unsafe source in OrdersController
  R2: source fixed with parameter binding
  Semgrep: OBS-S01, OBS-S03, OBS-S04
  CodeQL: OBS-S02
  ZAP: OBS-D01 with expired test session
  API fixtures: A1 owned by A, B1 owned by B
Outputs:
  Canonical dossier for OBS-S01 + OBS-S02
  FP disposition for OBS-S03
  Pending verification for OBS-D01
  Exception request and expiry review for OBS-S04
  Fix closure and release gate decisions
~~~

### 29.2. Nhiệm vụ A — Kiểm provenance và scan health

| Observation | Nguồn | Revision/image | Điều cần xác minh |
| --- | --- | --- | --- |
| OBS-S01 | Semgrep | R1 | Required Java files, ruleset, scan exit |
| OBS-S02 | CodeQL | R1 | Database extraction, selected Java queries |
| OBS-D01 | ZAP | IMG-R1 | Auth session, business response, policy |
| OBS-S03 | Semgrep | R1 | Rule thực sự match hay chỉ là fixture đối chứng |
| OBS-S04 | Semgrep | R1 | Legacy path, root cause và risk context |

**Điều kiện đạt:** không coi result từ missing module, failed query, stale commit, login HTML hoặc expired token là evidence hợp lệ để PASS. Nếu không xác minh scanner health, ghi **UNKNOWN** và owner chịu trách nhiệm bổ sung.

### 29.3. Nhiệm vụ B — Correlate và deduplicate

1. So OBS-S01/OBS-S02 theo **source, sink, revision và affected controller**.
2. Tạo canonical **SEC-ORDERS-017**, liên kết hai tool observations.
3. Giải thích vì sao không tạo hai root-cause tickets.
4. Kiểm có một source path khác từ module shared cần issue riêng không.
5. Ghi reviewer, timestamp và lý do correlation vào audit.

**Điều kiện đạt:** canonical issue giữ đủ paths/evidence refs và không che mất các sửa đổi cần thiết khác.

### 29.4. Nhiệm vụ C — Xác minh TP, FP và uncertain

- Với SEC-ORDERS-017, vẽ đường **HTTP category → raw SQL syntax → JDBC sink**. Chỉ kết luận **source-level verified** nếu code review hỗ trợ.
- Với OBS-S03, chứng minh phép nối chỉ gồm literal constants và phân loại FP **nếu rule thực sự match**.
- Với một custom wrapper chưa có implementation, chọn **NEEDS_VERIFICATION** và nêu helper cần đọc.
- Giữ raw severity của tool, đánh giá impact/priority riêng theo policy.

**Điều kiện đạt:** mỗi disposition có evidence/reviewer; không tuyên bố đã khai thác DB chỉ dựa trên source pattern.

### 29.5. Nhiệm vụ D — Kiểm OBS-D01 có đúng xác thực không

Nếu chủ lab cấp staging và account kiểm thử:

1. A đăng nhập, đọc A1 và nhận đúng synthetic A1.
2. B đăng nhập bằng test flow, đọc B1, chứng minh subject/tenant B còn hợp lệ.
3. B đọc A1 trong quota; kiểm status **và JSON business fields**, cache, owner/tenant policy.
4. Nếu session/fixture fail, ghi **AUTH_SETUP_FAIL** hoặc **INCONCLUSIVE**.
5. Nếu B thực sự đọc dữ liệu riêng A1, giao reviewer xác nhận root cause và impact.

Nếu không có staging/authority, sử dụng **offline evidence card** và ghi **NOT_TESTED**. Không tự gửi traffic ngoài phạm vi để điền một ô trong mẫu.

### 29.6. Nhiệm vụ E — Đánh giá impact, SLA và người phụ trách

Hoàn thiện các thông tin: asset/exposure, required privilege, potential C/I/A impact, verification confidence, raw tool severity, assessed priority, remediation owner, independent reviewer và due date từ **policy được cung cấp**. Nếu chưa rõ mức rủi ro, ghi người phụ trách đánh giá lại; không tự bịa CVSS hoặc thời hạn xử lý.

### 29.7. Nhiệm vụ F — Đề nghị ngoại lệ có hạn

Với SEC-ORDERS-020, tạo EXC-LAB-006 chứa:

- Lý do chưa sửa được, root-cause evidence và risk còn lại.
- Service, environment, operation, affected release/tenant scope.
- Compensating controls và bằng chứng kiểm đã hoạt động.
- Risk owner, authorized approver, remediation owner.
- Hạn hết hiệu lực, ngày review, trigger làm mất hiệu lực.
- Điều kiện thay thế bằng fix và regression.

So sánh hai trạng thái: **REQUESTED chưa thể bypass** và **APPROVED có bằng chứng và còn hạn có thể được cân nhắc theo policy**. Không tự chấp nhận ngoại lệ do chính mình đề xuất.

### 29.8. Nhiệm vụ G — Lập remediation và closure proof

Đối với SEC-ORDERS-017:

1. Đối chiếu diff R1 → R2 và tính đúng đắn của parameter binding.
2. Chạy hoặc xem fixtures regression do chủ lab cung cấp.
3. Xác nhận Semgrep/CodeQL đã quét đúng required modules ở R2.
4. Giải thích vì sao alert biến mất **do code fix**, không phải rule tắt hoặc source exclusion.
5. Nếu policy yêu cầu runtime, kiểm đúng image IMG-R2 và test được cấp phép.
6. Reviewer quyết định **CLOSED_FIXED** hoặc **AWAITING_VERIFICATION**, kèm evidence.

### 29.9. Nhiệm vụ H — Diễn tập ngoại lệ hết hạn

Giả lập thời điểm vượt ngày hết hạn của EXC-LAB-006. Ghi rõ:

- Ngoại lệ không còn cho phép bypass.
- Finding vẫn chưa fixed nếu remediation chưa verified.
- Gate cần **FAIL/HOLD**; không dùng approval cũ.
- Renewal phải là quyết định có thẩm quyền mới, không sửa ngày âm thầm.
- Nếu exposure hoặc compensating controls thay đổi, review lại mức rủi ro.

### 29.10. Nhiệm vụ I — Quyết định release gate tổng hợp

| Evidence | Trạng thái giả định | Hệ quả |
| --- | --- | --- |
| Semgrep/CodeQL R2 | Scan healthy, fix được verify | SAST condition có thể đạt |
| OBS-D01 DAST | Initial auth setup invalid | Không thể coi BOLA đã được kiểm |
| EXC-LAB-006 | Đã hết hạn | Không còn quyền bypass |
| API tests bắt buộc | Chưa xác minh | HOLD nếu policy yêu cầu |
| Source revision | PR head R2 | Chỉ dùng status/evidence của R2 |

**Kết luận dự kiến khi required DAST chưa hợp lệ và exception hết hạn: HOLD/FAIL.** Fix một root cause không cho phép bỏ qua blocker độc lập khác.

### 29.11. Nhiệm vụ J — Nộp gói hồ sơ cuối

Nộp **bản đã che dữ liệu nhạy cảm** gồm: danh mục observations, canonical links, provenance/scan health, reviewer evidence, impact/priority, fix và tests, exception approvals/expiry, closure decisions, release gate outcome, audit timeline, retention và danh sách hạn chế.

### 29.12. Câu hỏi nghiệm thu của reviewer

Người đánh giá chọn bất kỳ kết luận nào và hỏi: **“Bằng chứng nào, ở revision nào và do ai duyệt đã cho phép kết luận ấy?”** Nếu người học không chỉ được nguồn và lý do, một dossier đủ các cột vẫn chưa đạt yêu cầu kiểm toán.

## 30. Rubric chấm bài và ma trận tự kiểm thử

### 30.1. Rubric 100 điểm

| Tiêu chí | Điểm | Điều kiện đạt |
| --- | ---: | --- |
| Scope và scan provenance | 10 | Commit/image, rule/query/tool versions, scan health rõ |
| Correlate observations | 10 | Không nhân đôi root cause; có canonical links |
| Source-level triage | 15 | TP/FP/needs verification có source→sink reasoning |
| DAST verification | 10 | Actor, session, fixture, body, policy và setup failure được phân biệt |
| Severity và priority | 10 | Raw tool severity khác assessed impact/SLA |
| Finding dossier | 10 | Đủ asset, evidence, owner, reviewer, due và audit |
| Exception governance | 10 | Scope, thẩm quyền, controls, expiry và reopen triggers |
| Remediation and closure | 15 | Fix, regression, healthy re-scan và reviewer decision |
| CI/CD fail-safe | 5 | Missing/partial/stale/expired không trở thành PASS |
| Evidence handling | 5 | Redaction, quyền truy cập, retention, không lộ token |
| **Tổng** | **100** | |

Người học không được tự cộng điểm bằng cách gắn nhãn PASS cho các phần chưa thực hiện. Nếu bị chặn do quyền kiểm thử, có thể nộp **offline decision analysis** thay vì tạo traffic ngoài phạm vi.

### 30.2. Ma trận 24 ca tự kiểm thử quyết định

| ID | Dữ liệu đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| FD-01 | Semgrep report đầy đủ, code path có source→raw SQL sink | Confirmed source-level finding |
| FD-02 | CodeQL và Semgrep cùng root cause | Một canonical finding, hai observations |
| FD-03 | CodeQL path thứ hai cần fix ở helper khác | Review issue riêng/affected path |
| FD-04 | Semgrep report lỗi parse | SCAN_FAILURE, không PASS |
| FD-05 | Scan thiếu OrdersController | PARTIAL_COVERAGE, HOLD |
| FD-06 | Scan 0 results nhưng rule bị tắt | RULE_COVERAGE_GAP |
| FD-07 | DAST 200 HTML login | AUTH_SETUP_FAIL |
| FD-08 | B session hợp lệ, B đọc B1 thành công | Positive identity/business control |
| FD-09 | B đọc A1, body có dữ liệu riêng A1 trái policy | Candidate BOLA, reviewer verify |
| FD-10 | ZAP 403 do token hết hạn | Không chứng minh ownership guard |
| FD-11 | Semgrep match phép nối hai hằng số | FP khi có proof hypothesis sai |
| FD-12 | Code path không có implementation wrapper | NEEDS_VERIFICATION |
| FD-13 | Issue được gắn FP không có reviewer/evidence | Không đủ điều kiện CLOSED_FP |
| FD-14 | Hai observations ở hai services khác nhau | Không tự gộp |
| FD-15 | Fix R2, Semgrep rule bị disable | INVALID_FIX_VERIFICATION |
| FD-16 | Fix R2 nhưng required test fail | AWAITING_VERIFICATION |
| FD-17 | Fix R2, scans/tests đúng revision khỏe, reviewer approve | Eligible CLOSED_FIXED |
| FD-18 | Exception chỉ mới REQUESTED | Không cho bypass |
| FD-19 | Exception approved nhưng sai environment | Không áp dụng |
| FD-20 | Exception approved nhưng đã hết hạn | FAIL/HOLD, reopen/escalate |
| FD-21 | Control bù của exception mất hiệu lực | Exception phải review lại |
| FD-22 | Report của commit R1 được dùng cho PR head R2 | STALE_RESULT |
| FD-23 | Risk accepted nhưng status gắn FIXED | INVALID_DISPOSITION |
| FD-24 | Required DAST auth setup fail dù SAST đã sửa | Overall gate HOLD theo policy |

Các trạng thái FD-* là **đầu ra mong đợi của mô hình học tập**, không phải error codes chính thức của scanners hoặc issue trackers.

### 30.3. Ba phép thử “không được phép xanh”

~~~text
TEST A: Scanner return 0 observations but required module missing.
Expected: HOLD, not PASS.

TEST B: Exception approval exists but expiry is in the past.
Expected: REJECT_BYPASS, finding remains actionable.

TEST C: Fix claim exists but re-scan belongs to earlier commit.
Expected: AWAITING_VERIFICATION, not CLOSED_FIXED.
~~~

Nếu một evaluator CI đưa PASS trong các ca trên, workflow phải được sửa trước khi sử dụng làm required release gate.

### 30.4. Tiêu chí bảo vệ tính toàn vẹn hồ sơ

- Không ghi đè observation gốc khi triage.
- Không bỏ fields thiếu bằng chứng mà tự mặc định safe.
- Reviewer IDs và decisions có audit timestamp/policy revision.
- Exception approval phải đến từ nguồn đáng tin, không phải chuỗi tự điền trong PR.
- Closure record phải tham chiếu **source commit, test run, scanner result và reviewer**.
- Artifact IDs tồn tại, được lưu đúng quyền và chưa bị xóa trước nghĩa vụ retention.
- Quyền xóa/đổi policy không thuộc tự động về người tạo finding.

### 30.5. Điều kiện đạt cuối cùng

Một bài lab có thể được đánh giá **đạt** dù một finding còn **NEEDS_VERIFICATION**, nếu người học nhận ra thiếu bằng chứng, ghi đúng trạng thái, owner, rủi ro và bước tiếp theo. Ngược lại, một hồ sơ đủ mẫu nhưng giả vờ mọi thứ đã fixed là **không đạt** vì thiếu tính trung thực kiểm toán.

## 31. Câu hỏi tự đánh giá và gợi ý đáp án

**Câu 1.** Một Semgrep warning có tự trở thành confirmed vulnerability không?

**Câu 2.** Sự khác nhau giữa observation và canonical finding là gì?

**Câu 3.** Khi nào hai observations Semgrep và CodeQL có thể gộp?

**Câu 4.** Vì sao không dùng chỉ file/line làm khóa gộp issues?

**Câu 5.** Những trường provenance nào phải có cho SAST report?

**Câu 6.** Report CodeQL 0 results có bác bỏ finding của Semgrep không?

**Câu 7.** Vì sao ZAP trả HTTP 200 chưa đủ kết luận BOLA?

**Câu 8.** Positive controls A→A1 và B→B1 phục vụ điều gì?

**Câu 9.** Nếu phiên B đã hết hạn khi gọi A1, cần phân loại thế nào?

**Câu 10.** Khi nào một SAST issue được xác nhận ở mức source-level?

**Câu 11.** Kết luận “source-level issue confirmed” có đồng nghĩa đã khai thác thành công runtime không?

**Câu 12.** Hai literal constants được nối trong SQL có tự thành SQL injection không?

**Câu 13.** False positive khác not reproducible ở đâu?

**Câu 14.** Not applicable cần loại bằng chứng nào để có căn cứ?

**Câu 15.** Tại sao không nên tắt toàn bộ SQL injection rules chỉ vì một FP?

**Câu 16.** Tại sao severity của scanner khác assessed business impact?

**Câu 17.** Điều gì cần xác định trước khi áp SLA xử lý?

**Câu 18.** Tại sao người tạo PR không nên tự duyệt mọi ngoại lệ của PR?

**Câu 19.** Một yêu cầu ngoại lệ ở trạng thái REQUESTED có cho phép bypass gate chưa?

**Câu 20.** Ngoại lệ có làm lỗ hổng được coi là fixed không?

**Câu 21.** Hồ sơ ngoại lệ phải có những nhóm thông tin nào?

**Câu 22.** Khi control bù ngừng hoạt động, ngoại lệ nên xử lý thế nào?

**Câu 23.** Điều gì xảy ra khi ngoại lệ hết hạn nhưng chưa có verified fix?

**Câu 24.** Khi đóng CLOSED_FIXED cần những bằng chứng tối thiểu nào?

**Câu 25.** Vì sao một alert biến mất sau re-scan chưa đủ gọi là fixed?

**Câu 26.** Có thể dùng scan status commit R1 để đóng lỗi trên PR head R2 không?

**Câu 27.** Một finding duplicate đã đóng có thể xóa canonical issue không?

**Câu 28.** Vì sao accepted risk và false positive không nên dùng cùng resolution?

**Câu 29.** CI gate nên xử lý gì khi SAST OK nhưng required DAST authentication setup fail?

**Câu 30.** Một finding dossier đáng tin phải cho người đánh giá trả lời được ba câu hỏi nào?

### Gợi ý đáp án

1. Không. Warning là tool observation; cần kiểm source/sink/context, scan health và review.
2. Observation là bằng chứng từ một nguồn; canonical finding là vấn đề gốc được correlation và quản lý nhất quán.
3. Khi cùng asset, revision, root cause và affected path, reviewer xác nhận không làm mất các vấn đề độc lập.
4. Dòng có thể dịch chuyển; một file có nhiều issues và các tools chọn locations khác nhau.
5. Repo, exact commit, tool version, rule/query pack, target, required modules, scan health và report reference.
6. Không. Có thể thiếu queries, source extraction, module hoặc language model; phải kiểm provenance và code.
7. 200 có thể là login HTML, cached page hoặc error body; cần valid identity, business fields và ownership policy.
8. Chứng minh actors có phiên hợp lệ và đọc được objects thuộc quyền trước negative test.
9. AUTH_SETUP_FAIL/NEEDS_VERIFICATION, không xác nhận authz guard và không tự false positive.
10. Khi code path tại revision được xác minh có untrusted source tới sink nguy hiểm thiếu kiểm soát phù hợp.
11. Không. Runtime exploitability đòi môi trường/identity/behavior evidence riêng, trong phạm vi được phép.
12. Không. Chỉ nối chuỗi không chứng minh có untrusted input; cần xem dataflow thực.
13. FP có evidence bác bỏ hypothesis; not reproducible chỉ là không tái hiện trong điều kiện đã thử.
14. Build/deployment/reachability/component policy và source revision chứng minh quy tắc không áp dụng.
15. Tắt rule làm giảm detection ở các locations khác; ưu tiên tune rule/suppression hẹp có reviewer.
16. Severity là phân loại của tool/rule; assessed impact xét asset, exposure, quyền, dữ liệu và bối cảnh.
17. Priority, SLA policy chính thức, mốc bắt đầu, owner và những nghĩa vụ/escalation liên quan.
18. Tránh xung đột lợi ích; cần authorized independent review cho risk acceptance và policy overrides.
19. Chưa. Phải có approval hợp lệ, scope match, controls thực tế và expiry chưa quá hạn.
20. Không. Vấn đề còn tồn tại; ngoại lệ chỉ cho phép quyết định có điều kiện trong phạm vi/ thời gian cụ thể.
21. Finding ID, risk, reason, scope, owner, approver, controls và proof, due date, expiry, triggers.
22. Suspend/review/reopen và escalate, không tiếp tục dùng approval dựa trên control đã hỏng.
23. Không còn quyền bypass; finding remains actionable, gate FAIL/HOLD hoặc request renewal mới đúng quy trình.
24. Fix revision, source review, required regression tests, healthy scans, deployment proof nếu cần, reviewer approval.
25. Rule hoặc scope có thể đổi, scan fail, file bị skip hay result từ revision cũ.
26. Không. CI evidence phải gắn exact PR head commit và deployed image khi relevant.
27. Không. Duplicate observation liên kết canonical issue; canonical vẫn theo dõi root cause.
28. FP giả thuyết sai; accepted risk là vấn đề có thật chưa sửa nhưng có quyết định chịu trách nhiệm.
29. HOLD theo required-gate policy; DAST setup failure không được coi kiểm authorization đạt.
30. **Điều gì đã được xác minh? Bằng chứng ở revision nào? Ai có quyền đã duyệt kết luận nào?**

### Tự kiểm kiến thức qua quyết định giả định

| Nhận định | Đúng hay sai? | Lý do ngắn |
| --- | --- | --- |
| “Một ticket có người duyệt accepted risk thì đã fixed.” | **Sai** | Decision không sửa root cause |
| “Một DAST 403 do expired token chứng minh object guard mạnh.” | **Sai** | Chưa xác minh authenticated business request |
| “Một FP đã có evidence có thể được đóng nhưng vẫn giữ audit.” | **Đúng** | Closure reason là disproved hypothesis |
| “Một CodeQL path cùng root cause được lưu làm secondary observation.” | **Đúng** | Correlation giảm trùng nhưng giữ chứng cứ |
| “Một ngoại lệ đang chờ approver có thể tự vượt CI vì deadline.” | **Sai** | Approval và scope chưa hợp lệ |
| “Kết quả re-scan phải gắn với source revision tương ứng.” | **Đúng** | Chống stale evidence |
| “Scanner lỗi nhưng report không có warnings thì PASS.” | **Sai** | Execution health độc lập với findings |

## 32. Checklist nghiệm thu, lỗi thường gặp và tổng kết

### 32.1. Checklist cho người lập hồ sơ

| Kiểm tra | Chỉ đánh dấu đạt khi |
| --- | --- |
| **Phạm vi** | Repository, module, target, environment và quyền kiểm thử được xác nhận |
| **Nguồn gốc** | Source SHA, image digest, tool/rule/query version và time được ghi |
| **Scan health** | Required files/rules/identities đã được phân tích hợp lệ |
| **Canonical correlation** | Observations đúng root cause được liên kết, không che paths khác |
| **Security property** | Mô tả rõ cái gì có thể bị vi phạm và ở trust boundary nào |
| **SAST source proof** | Xác định source, transformations, sanitizer/guard và sink |
| **DAST controls** | Positive business/auth controls và negative security assertion hợp lệ |
| **Evidence quality** | Status/body/state/logs đúng scope, không suy exploit từ dấu hiệu yếu |
| **Triage outcome** | TP/FP/duplicate/not applicable/unknown không bị lẫn |
| **Risk assessment** | Tool severity, business impact, confidence, priority tách riêng |
| **Ownership** | Developer, reviewer, risk approver và escalation rõ |
| **Remediation** | Root cause và affected paths có fix plan, test và due |
| **Exception** | Scope, reason, controls, approver, expiry, invalidation triggers có thật |
| **Fix verification** | Đúng revision, healthy re-scan, tests và deployment proof khi cần |
| **Closure** | Có resolution chuẩn, independent reviewer và audit timeline |
| **CI/CD** | Missing/failed/stale checks và expired exceptions không PASS |
| **Bảo vệ evidence** | Redact secrets, quản lý quyền, nơi lưu và retention |
| **An toàn lab** | Chỉ synthetic data, authorized hosts, quota và cleanup |
| **Kết luận** | Giới hạn được trình bày rõ, không vượt quá bằng chứng có được |

### 32.2. Mười lỗi nghiệm thu cần phát hiện

1. **Alert biến mất** được diễn đạt là đã sửa nhưng source bị exclude.
2. **Reviewer nhấn Dismiss** không ghi code/path hoặc lý do.
3. **Accepted risk** bị chuyển thành Fixed và không có ngày hết hạn.
4. **Một warning** được gọi thành confirmed exploit dù chưa có runtime proof.
5. **CodeQL path và Semgrep match** bị đếm gấp đôi nhưng chỉ một root cause.
6. **ZAP login page 200** bị coi là đọc thành công protected object.
7. **Token B hết hạn** nhưng 403 được ghi là authorization test PASS.
8. **Fix R2** được xác minh bằng scan của R1.
9. **Ngoại lệ staging** được áp tự động lên production.
10. **Raw HAR với tokens** bị paste vào ticket công khai hoặc CI artifacts.

Một hồ sơ có thể trình bày rất đẹp nhưng vẫn bị đánh **HOLD** nếu gặp một trong các lỗi nêu trên mà chưa xử lý.

### 32.3. Quy trình đóng lỗi ngắn gọn

~~~text
CAPTURE
  Giữ alert và nguồn gốc công cụ; không xóa observation.
VALIDATE
  Kiểm scope, scanner health, auth, source commit, test fixture.
CORRELATE
  Tạo canonical finding, gộp đúng root cause.
TRIAGE
  Confirmed / FP / Duplicate / Not applicable / Needs verification.
ASSESS
  Impact, urgency, asset owner, SLA, escalation.
REMEDIATE OR EXCEPT
  Fix root cause; hoặc risk exception được duyệt, có hạn.
VERIFY
  Tests + healthy re-scan + deployed revision khi policy yêu cầu.
DECIDE
  Reviewer quyết định CLOSED_FIXED/FP/DUPLICATE hoặc giữ OPEN/HOLD.
AUDIT
  Giữ lịch sử, evidence references, approvals và ngày hết hạn.
REOPEN
  Khi fix revert, phạm vi đổi, exception hết hạn hoặc control fail.
~~~

### 32.4. Điều cần nhớ về SAST và DAST

**Semgrep** thường phù hợp để bắt các rules/patterns đã cấu hình, **CodeQL** có thể hỗ trợ semantic/dataflow path theo database và queries phù hợp, còn **OWASP ZAP** quan sát HTTP/runtime behavior trong phạm vi đã cấp quyền. Mỗi công cụ có **coverage và failure modes** riêng: một kết quả từ tool không thể tự đóng tất cả cảnh báo của tool khác, và không có alert cũng không tự chứng minh an toàn.

### 32.5. Kết luận

**Lập hồ sơ phát hiện không phải thao tác hành chính sau khi scan; nó là bước nối bằng chứng kỹ thuật với quyết định chịu trách nhiệm.** Một hồ sơ tốt nói rõ công cụ đã nhìn thấy gì, mã hoặc ứng dụng đã thật sự làm gì, người nào xác minh, ảnh hưởng ra sao và hành động nào đang được phép.

**Ngoại lệ** chỉ được sử dụng khi có lý do, phạm vi, owner, approver, controls bù và thời hạn rõ ràng; nó **không phải bản sửa**. **Đóng lỗi** chỉ đúng khi resolution có bằng chứng phù hợp: giả thuyết bị bác bỏ, observation trùng root cause đã được liên kết, hoặc root cause đã được sửa và kiểm chứng trên đúng revision. Những trạng thái **chưa đủ chứng cứ, scanner lỗi, token hết hạn, ngoại lệ hết hạn hoặc báo cáo cũ** cần tiếp tục được theo dõi, không bị tô xanh.

Trong module **DEVSECOPS_SAST_DAST**, việc kết hợp **Semgrep, CodeQL, OWASP ZAP và CI/CD** phát huy giá trị khi mỗi alert có thể truy nguyên đến evidence, mỗi ngoại lệ có người chịu trách nhiệm, và mỗi closure có **fix proof, regression, healthy scan và independent review**. Quy tắc cuối cùng: **đóng theo bằng chứng, không theo số lượng cảnh báo hay áp lực làm dashboard xanh**.
