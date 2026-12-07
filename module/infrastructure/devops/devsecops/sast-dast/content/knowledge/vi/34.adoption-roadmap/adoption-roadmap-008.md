# Duy trì rà soát ngoại lệ, cập nhật công cụ và cải tiến định kỳ

## Mục tiêu bài học

Một đội DevSecOps có thể triển khai **Semgrep** và **CodeQL** vào pull request (PR), chạy **OWASP ZAP** trên staging, cấu hình Quality Gate rồi xem như đã hoàn thành. Nhưng quy tắc phát hiện thay đổi theo thời gian, framework và API phát triển, tài khoản thử nghiệm hết hạn, rule tạo false positive, scanner có bản vá mới, và những ngoại lệ từng hợp lý có thể không còn phù hợp sau một lần mở rộng phạm vi Internet. Nếu thiếu quy trình duy trì, trạng thái **CI xanh** ngày càng ít phản ánh chất lượng bảo mật thực.

Bài này thuộc chương **Lộ trình áp dụng** của module **DEVSECOPS_SAST_DAST**: phân biệt phân tích tĩnh **SAST** với kiểm thử động **DAST**, xác minh kết quả, sử dụng **Semgrep, CodeQL, OWASP ZAP** trong CI/CD và triển khai thực tế. Trọng tâm không phải cách bấm nút khởi chạy scanner lần đầu, mà là **vận hành chương trình kiểm thử bảo mật như một hệ thống có chủ sở hữu, bằng chứng, chu kỳ rà soát và khả năng cải tiến**.

Sau bài học, bạn có thể:

- Tách **false positive**, **accepted risk**, **suppression**, **ngoại lệ thời hạn khắc phục**, **ngoại lệ thiếu độ phủ** và **scan failure** thành những trạng thái không thể đánh đồng.
- Thiết kế sổ ngoại lệ có **phạm vi nhỏ nhất, owner, approver, bằng chứng, điều kiện hết hạn và trigger tái đánh giá**.
- Thiết lập cách rà soát ngoại lệ trong PR, release, kỳ định kỳ, khi thay đổi code/kiến trúc và khi phát hiện bằng chứng rủi ro mới.
- Lập kế hoạch **nâng phiên bản scanner, rule/query pack, add-on, runner và container images** có thể tái hiện và rollback.
- So sánh **cùng mã–khác công cụ** với **cùng công cụ–khác mã** để phân biệt findings mới được phát hiện với lỗi mới phát sinh.
- Xây Quality Gate **kiểm tra tính đầy đủ của lần chạy trước khi đánh giá findings**, tránh ghi “0 lỗi” khi scanner bị lỗi hay thiếu phạm vi.
- Đo hiệu quả bằng **độ phủ, thời gian xử lý, false-positive workload, exception expiry, runtime và kiểm thử hồi quy**, thay vì chỉ theo số cảnh báo.
- Xây nhịp vận hành liên tục và thực hành đưa ra quyết định từ dữ liệu giả định, không biến ngoại lệ thành phương tiện che rủi ro.

> **Phạm vi:** mọi công cụ, số liệu, tên dịch vụ, URL, ticket, tài khoản và quy trình ví dụ trong bài là minh họa. Khi áp dụng thực tế, tuân theo policy, quyền phê duyệt và phạm vi quét của tổ chức; không chạy DAST ngoài môi trường được cho phép.

## 1. Từ “đã cài scanner” sang “đang quản trị kiểm thử bảo mật”

Một chương trình trưởng thành có ít nhất **bốn vòng phản hồi**:

~~~mermaid
flowchart TD
    A["Thay đổi mã/kiến trúc và bề mặt chạy"] --> B["SAST/DAST với cấu hình có provenance"]
    B --> C["Kiểm tra scan completion và coverage"]
    C --> D["Triage findings và quyết định xử lý/ngoại lệ"]
    D --> E["Remediation + regression verification"]
    E --> F["Metrics, lessons learned, nâng rule/tool"]
    F --> A
    D --> G["Exception register + expiry/review triggers"]
    G --> F
~~~

Nếu chỉ có vòng **code → scanner → dashboard**, các vấn đề thường xuất hiện:

1. Một finding cũ được **suppress** vĩnh viễn vì “đã biết”.
2. Rule mới thêm vào khiến hàng trăm alerts xuất hiện, nhưng không ai phân loại.
3. Scanner được nâng và bớt alerts, trong khi thư mục bảo mật quan trọng đã bị exclude.
4. ZAP không login được nên chỉ quét bề mặt public; run vẫn có ít/no alerts.
5. CI báo PASS vì script tạo report rỗng khi process quét bị timeout.
6. Rủi ro từng chấp nhận ở mạng nội bộ vẫn được chấp nhận sau khi API trở thành public.

Do đó, **hoàn tất kỹ thuật một lần quét** và **có cơ sở chấp nhận rủi ro khi phát hành** là hai quyết định riêng. Muốn chúng liên hệ đáng tin, phải lưu bối cảnh và bằng chứng ở mỗi lần chạy.

## 2. Thuật ngữ: ngoại lệ nào được phép ghi nhận, ngoại lệ nào không?

| Nhãn vận hành | Bản chất | Ví dụ | Có được coi là đã sửa? |
| --- | --- | --- | --- |
| **False positive (FP)** | Công cụ báo một điều kiện không phải lỗ hổng thật theo rule contract và context đã kiểm chứng | Dữ liệu được bind nhưng rule chỉ match tên hàm query | **Không cần sửa lỗ hổng không tồn tại**, nhưng cần chứng cứ |
| **Accepted risk** | Điểm yếu thật, risk owner có thẩm quyền chấp nhận trong phạm vi/hạn | Legacy endpoint còn yếu điểm nhưng có kế hoạch thay và biện pháp bù trừ | **Không** |
| **Remediation deferral** | Cho thêm thời gian sửa một finding có thật | Phải chờ phát hành schema tương thích | **Không**, và không đồng nghĩa accepted risk vô thời hạn |
| **Suppression/ignore** | Cấu hình công cụ/pipeline không hiển thị hoặc không chặn một finding/rule trong phạm vi chọn | Ignore một alert đã được chứng minh FP | **Không tự động** |
| **Scope/coverage exception** | Một phần phải quét chưa được phân tích hoặc chưa thể quét | CodeQL thiếu module Kotlin; ZAP chưa vào API private | **Không**; kết quả vẫn **INCOMPLETE** |
| **Scanner failure** | Tool, build, auth, parser, report hoặc job lỗi | ZAP 401; CodeQL DB lỗi; Semgrep không tải rule | **Không phải ngoại lệ finding** |
| **Verified fixed** | Root cause được sửa, có test/scan/DAST retest đúng version | SQL được parameterize và test lại trên bản deploy | **Có, trong phạm vi chứng cứ** |

**Phân biệt trạng thái và thao tác:** một nút “Dismiss”, “Ignore”, một comment như **nosemgrep**, hoặc một baseline lọc alerts là **cơ chế kỹ thuật**. Nó không tự thay cho quyết định **false positive** hay **risk acceptance** có chủ sở hữu.

### Bốn câu hỏi trước khi ghi ngoại lệ

1. **Có lỗ hổng thật không?** Chưa rõ thì giữ **NEEDS_INFORMATION**, không đặt FP.
2. **Code/endpoint nào chịu ảnh hưởng?** Giới hạn theo finding, rule, symbol, file, API, principal, environment và release khi thích hợp.
3. **Ai có quyền quyết định?** Developer có thể cung cấp evidence; risk owner/AppSec và release owner có thể có các quyền riêng.
4. **Khi nào phải xem lại?** Ngày hết hạn, đổi độ phơi lộ, thay code, thêm exploit evidence, upgrade scanner/rule hoặc đổi business policy.

Nếu câu trả lời thiếu, trạng thái phù hợp có thể là **PENDING_REVIEW** hoặc **INCOMPLETE_EVIDENCE**; không được tự coi là chấp thuận.

## 3. Xác lập policy ngoại lệ trước khi có yêu cầu đầu tiên

Policy cần định nghĩa rõ **quyền quyết định, phạm vi và không thể vượt qua bằng ngoại lệ**:

| Chính sách | Điều cần quyết định |
| --- | --- |
| Eligibility | Loại finding/risk nào có thể xin ngoại lệ, loại nào bắt buộc xử lý? |
| Approval authority | Service owner, AppSec, risk owner, release approver có quyền khác nhau ra sao? |
| Required evidence | Source/HTTP proof, exploitability, compensating controls, impact, owner, scope |
| Duration | TTL tối đa theo loại rủi ro, quy trình gia hạn và auto-expire |
| Re-evaluation triggers | Internet exposure, data class, auth/tenant, scanner/ruleset version, dependency |
| Gate behavior | Exception ảnh hưởng findings gate nào, **không override scan completeness** |
| Audit | Ai tạo/sửa/phê duyệt, timestamp, lý do, bản trước/sau |
| Retention/privacy | Bảo vệ code snippets, request headers, identities, token, PII |

**Không có một TTL, severity threshold hoặc số approver phổ quát cho mọi tổ chức.** Các con số trong bài chỉ là ví dụ chính sách, không phải chuẩn bắt buộc.

### Bảng thẩm quyền gợi ý

| Vai trò | Đề xuất | Triage kỹ thuật | Chấp nhận rủi ro | Thay gate/rule |
| --- | --- | --- | --- | --- |
| Developer | Có | Cung cấp bằng chứng | Không tự phê duyệt | Không tự ý |
| Service owner | Có | Xác nhận behavior/exposure | Theo policy | Đề xuất |
| AppSec | Review | Chính | Review/challenge | Review bảo mật |
| Risk owner được ủy quyền | Review | Phối hợp | Phê duyệt đúng thẩm quyền | Theo governance |
| CI/platform owner | Phối hợp | Trạng thái tool/coverage | Không thay risk owner | Triển khai sau approval |
| Release approver | Phối hợp | Xác nhận gate | Theo thẩm quyền release | Quyết định phát hành theo policy |

Lý tưởng là không để một người **vừa tạo ngoại lệ vừa tự phê duyệt** cho các findings có tác động lớn. Khi tổ chức nhỏ, vẫn cần dấu vết kiểm soát thay thế và quản lý xung đột lợi ích.

## 4. Sổ ngoại lệ — một record đủ để người khác kiểm toán lại

Ví dụ **schema nội bộ do đội tự thiết kế**, không phải định dạng native của Semgrep, CodeQL hay ZAP:

~~~yaml
exception:
  id: "sec-exception-demo-017"
  kind: "accepted-risk"
  status: "approved"
  finding:
    canonical_id: "risk-root-cause-017"
    tool_observations: ["semgrep-observation-demo", "codeql-observation-demo"]
    weakness: "unsafe dynamic query construction"
    source_revision: "sample-commit-C1"
  scope:
    service: "synthetic-orders"
    module: "reports-api"
    endpoint: "GET /api/reports"
    environment: "isolated-staging-and-defined-release"
    affected_release: "candidate-v3"
  assessment:
    security_impact: "reviewed-example-high"
    exposure: "limited-by-approved-control"
    justification: "temporary migration constraint"
    compensating_controls:
      - "Server-owned allowlist in upstream gateway during migration"
      - "Restricted test/prod access by service policy"
    validation_evidence: "restricted://risk/demo-017/evidence"
  governance:
    requestor: "reports-team"
    technical_reviewer: "appsec-reviewer"
    risk_owner: "authorized-risk-owner"
    approved_on: "2026-12-07"
    expires_on: "2027-01-15"
    next_review_on: "2026-12-21"
    renewal_requires_new_review: true
  triggers:
    - "Service becomes publicly reachable"
    - "Authorization/tenant model changes"
    - "Scanner/query pack changes relevant to weakness"
    - "Evidence of active exploitation becomes available"
  remediation:
    ticket: "SEC-DEMO-017"
    target: "replace dynamic query with server-controlled mapping"
    retest_required: true
  audit:
    record_version: 1
    evidence_access: "restricted"
~~~

**Bản ghi này chỉ để học cách mô hình hóa.** Không có risk acceptance thực nào được tạo; giá trị “approved” trong ví dụ **không cấp quyền** cho ai, và các biện pháp bù trừ giả định cần có bằng chứng kiểm chứng nếu áp dụng thực.

### Những trường không thể bỏ qua

- **Canonical finding/root cause:** tránh gộp hai lỗi cùng CWE hoặc tách một lỗi thành nhiều exceptions vì nhiều scanner cùng báo.
- **Source/deploy scope:** một exception của release cũ không tự áp cho release mới với exposure khác.
- **Business context:** dữ liệu nhạy cảm, quyền người gọi, tenant, impact và khả năng khai thác.
- **Evidence ref:** link tới bằng chứng đã redact và được phân quyền; không dán credential vào ticket.
- **Owner/approver/expiry:** nếu không còn ai chịu trách nhiệm hoặc quá hạn, exception phải chuyển sang **REVIEW_REQUIRED/EXPIRED**.
- **Compensating controls:** phải được xác minh thường xuyên, không ghi một tên control trên giấy rồi tin mãi.

## 5. Vòng đời một ngoại lệ

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> NEEDS_INFORMATION: Chưa đủ chứng cứ
    NEEDS_INFORMATION --> REQUESTED: Bổ sung chứng cứ
    REQUESTED --> REJECTED: Không đạt policy
    REQUESTED --> APPROVED: Người có thẩm quyền ký
    APPROVED --> REVIEW_DUE: Đến hạn / trigger thay đổi
    REVIEW_DUE --> RENEWED: Đánh giá lại + duyệt mới
    RENEWED --> REVIEW_DUE: Đến kỳ tiếp theo
    REVIEW_DUE --> EXPIRED: Không được gia hạn
    APPROVED --> CLOSED_FIXED: Có bằng chứng sửa + retest
    RENEWED --> CLOSED_FIXED: Có bằng chứng sửa + retest
    REJECTED --> [*]
    EXPIRED --> [*]
    CLOSED_FIXED --> [*]
~~~

### Quy tắc cho từng bước

1. **REQUESTED:** người đề xuất nêu root cause, ảnh hưởng, giới hạn phạm vi, bằng chứng và kế hoạch sửa.
2. **NEEDS_INFORMATION:** không dùng tình trạng “chờ ai đó trả lời” làm lý do mặc định bypass gate.
3. **APPROVED:** phải có người duyệt đúng quyền và quyết định dùng trong phạm vi xác định.
4. **REVIEW_DUE:** có trigger theo lịch hoặc do thay đổi risk/exposure; không tự gia hạn.
5. **EXPIRED:** nếu chưa có quyết định hợp lệ mới, gate/triage quay về chính sách thông thường.
6. **CLOSED_FIXED:** cần evidence sửa, tests, scan retest và đúng deploy; không đóng chỉ vì alert biến mất.

**Gia hạn không phải đổi ngày trong YAML.** Người duyệt phải xem lại mức rủi ro, đã thực hiện biện pháp bù trừ chưa, có phát hiện/khả năng khai thác mới không và tiến độ khắc phục.

## 6. Tách chế độ hiển thị khỏi quyết định bảo mật

Một issue có thể có trạng thái riêng ở **scanner**, **issue tracker** và **risk register**:

| Nguồn | Ví dụ trạng thái | Nó nói lên gì? |
| --- | --- | --- |
| Semgrep/CodeQL/SonarQube | Open, dismissed, suppressed, fixed theo chức năng/phiên bản | Cách tool/platform trình bày finding |
| ZAP | Alert, confidence, risk, rule/plugin ID | Observation trên HTTP responses/requests |
| AppSec triage | TP, FP, needs-information, duplicate | Kết luận phân tích kỹ thuật |
| Risk register | Accepted, rejected, due, expired | Quyết định chấp nhận rủi ro có thẩm quyền |
| CI/CD gate | PASS, BLOCK, REVIEW_REQUIRED, INCOMPLETE | Quyết định theo policy ở đúng commit/deploy |

**Không đồng bộ máy móc “dismissed = fixed” hoặc “suppressed = safe”.** Nếu Semgrep và CodeQL báo cùng một source–sink, sổ rủi ro có thể dùng **một canonical issue** nhưng vẫn lưu **hai tool observations** và fingerprint/version riêng; matching đa công cụ là công việc triage.

## 7. Rà soát false positive SAST phải kiểm tra đường dữ liệu

Giả sử Semgrep hoặc CodeQL báo **SQL injection** trong một Java/Spring service. Reviewer không nên gắn FP chỉ vì “service đã dùng JDBC” hoặc “đã có validation”.

### Ví dụ có ràng buộc giá trị

~~~java
// Ví dụ AN TOÀN với data values: SQL text là literal,
// dữ liệu đầu vào được truyền qua bind parameter.
@GetMapping("/search")
public List<Map<String, Object>> search(@RequestParam String name) {
    return jdbc.queryForList(
        "SELECT id, name FROM synthetic_items WHERE name = ?",
        name);
}
~~~

Nếu một rule quá rộng báo lỗi SQLi chỉ vì thấy **jdbc.queryForList**, reviewer cần xác minh **HTTP source**, SQL string, sự hiện diện của **bind parameter** và query semantics. Khi điều kiện rule không thỏa, có thể ghi **FP** kèm bằng chứng.

### Ví dụ vẫn không an toàn

~~~java
// CỐ Ý LỖI, chỉ minh họa tại sao "có bind param" chưa đủ.
String query =
    "SELECT id, name FROM synthetic_items ORDER BY " + sortBy;
return jdbc.queryForList(query);
~~~

Đối với **SQL identifiers** như tên cột ORDER BY, JDBC placeholder không thay được cấu trúc ngôn ngữ SQL. Cách sửa là **server-controlled mapping/allowlist**, không phải “escape vài ký tự” rồi tự dismiss cảnh báo.

### Bộ bằng chứng tối thiểu khi kết luận FP

- **Rule ID, version**, source revision và vị trí báo.
- Đường source–sink (nếu tool có path) và implementation thật.
- Vì sao giả thuyết rule không đúng với context, có guard/validation nào.
- **Positive/negative test** hoặc đoạn unit test khi phù hợp.
- Reviewer, ngày và **trigger review lại** nếu wrapper/framework hoặc query model thay đổi.

Một **false positive được xác minh trên C1** có thể không còn là FP trên C2 khi developer xóa validation hoặc đổi dataflow. Vì vậy không nên suppress mãi toàn bộ rule cho cả repo chỉ vì một observation sai.

## 8. Rà soát false positive DAST cần target, phiên và workflow đúng

Một alert ZAP mô tả hành vi trên **ứng dụng đang chạy**, nhưng có thể phụ thuộc **staging config, authentication state, role, reverse proxy, response headers hoặc fixture**.

| Dấu hiệu | Cần xác minh | Không nên kết luận vội |
| --- | --- | --- |
| ZAP báo header bảo mật bị thiếu | Response thuộc route, resource và deployment nào? Policy yêu cầu header ở đâu? | Mọi response đều có cùng tác động |
| ZAP thấy nội dung phản chiếu | HTML/JS/attribute context, encoding, content type, CSP? | Reflected XSS đã thực thi |
| ZAP thấy response 200 | Body là ứng dụng private hay trang đăng nhập? Principal là ai? | Authenticated scan thành công |
| API trả 403/404 | Request có token, role, fixture/state hợp lệ? | Authorization đã được xác minh |
| ZAP chỉ thấy public URLs | Login/crawl/allowlist còn hoạt động không? | Không có lỗ hổng private API |

### Ví dụ DAST false assurance

~~~text
R0:
  Scope: 14 required API operations
  Authenticated valid baselines: 12
  Security-tested: 10
  Findings: 6

R1:
  Scope: 14 required API operations
  Authenticated valid baselines: 3
  Security-tested: 2
  Findings: 0
  Evidence: token refresh failed, remaining endpoints returned 401
~~~

**R1 không phải “đã sạch”**; đó là **INCOMPLETE_DAST_AUTH/COVERAGE**. Không thể tạo một ngoại lệ “0 findings” để bỏ qua private APIs. Hãy phục hồi test identities, context, session handling, test fixtures và chạy lại đúng authorization/operation matrix.

### Khi một cảnh báo ZAP thật sự là FP

Giả sử rule báo một header không phù hợp với **API JSON thuần** theo chính sách do AppSec định nghĩa. Reviewer phải đọc **request/response cụ thể**, hiểu security property nào thực sự bị vi phạm, ghi policy reference và lý do **alert không áp dụng trong context**. Khi API chuyển sang phục vụ HTML, exception cần được **tái đánh giá**.

## 9. Khi chấp nhận rủi ro thật: đánh giá impact và biện pháp bù trừ

Một finding **true positive** nhưng chưa thể sửa trong release hiện tại cần quyết định có trách nhiệm, không chỉ một checkbox “won't fix”.

### Ma trận đánh giá gợi ý

| Chiều đánh giá | Câu hỏi |
| --- | --- |
| **Exposure** | Internet-facing hay nội bộ, có kiểm soát truy cập không? |
| **Data sensitivity** | PII, secrets, tài liệu nội bộ hay dữ liệu tổng hợp? |
| **Privilege** | Anonymous, user, admin hay service-to-service? |
| **Exploit preconditions** | Cần chức năng, role, state, timing nào? |
| **Impact** | Confidentiality/integrity/availability và business impact là gì? |
| **Evidence quality** | Static path hay dynamic proof, đã xác nhận root cause chưa? |
| **Compensating control** | Đang thực thi, có monitoring/effectiveness test và owner không? |
| **Time** | Khi nào fix, giới hạn thời gian ngoại lệ bao lâu? |
| **Change triggers** | Khi kiến trúc, auth, tool, attack evidence đổi thì xử lý thế nào? |

**CVSS, CWE và tool severity** hữu ích để phân loại, nhưng không thay việc đánh giá điều kiện khai thác và tác động nghiệp vụ. “High từ tool” không mặc định tương đương một mức rủi ro kinh doanh đã được phê duyệt.

### Hậu quả của việc suppress quá rộng

~~~yaml
# Minh họa một anti-pattern: KHÔNG áp dụng.
ignore:
  - "*"
reason: "too many security alerts this sprint"
expiry: "never"
~~~

Đây không phải cú pháp cấu hình chuẩn cho Semgrep/CodeQL/ZAP; nó chỉ diễn tả **tư duy sai**. Quy tắc đúng là **scope nhỏ nhất và có thể kiểm chứng**, ví dụ một finding canonical ID, file/symbol, ngữ cảnh release, lý do và hạn cụ thể. Nếu kỹ thuật suppress của tool không đủ chi tiết, ưu tiên **tracking/risk gate ở lớp governance** thay vì tắt toàn bộ detection.

## 10. Nhịp rà soát định kỳ: theo rủi ro và sự kiện, không chỉ lịch cố định

Một chương trình duy trì cần **hai loại trigger**: *cadence* và *event-based*. Bảng dưới là **ví dụ lịch vận hành**, đội có thể thay theo risk tier và nguồn lực:

| Khi nào | Hoạt động | Deliverable và owner |
| --- | --- | --- |
| **Mỗi PR** | Xác minh required checks, diff findings, các suppression mới/sửa | PR evidence; developer + CI/AppSec policy |
| **Mỗi release** | Rà accepted risks ảnh hưởng build/deploy, valid DAST baseline và scope | Release risk summary; service/release owner |
| **Hằng tuần** | Triage queue, exceptions đến hạn, scanner failures, false-positive clusters | Triage board, overdue list; AppSec |
| **Hằng tháng** | Review rule/config drift, phân tích FP trends, DAST auth/fixture coverage | Coverage & tuning report; AppSec + platform |
| **Hằng quý** | Đánh giá tool versions, rule suites, risk trends, backlog và maturity roadmap | Quarterly improvement plan; security steering |
| **Ngay khi có thay đổi lớn** | Re-baseline sau framework migration, API/auth architecture, major scanner update | Comparison report và approval |
| **Ngay khi có tín hiệu mới** | Advisory, exploit evidence, security incident, critical exposure change | Reassessment ticket; risk owner |

**Không coi nhịp hằng tuần/tháng/quý là SLA bắt buộc**. Với hệ thống có exposure cao, event-trigger có thể yêu cầu hành động ngay; với nhóm nhỏ, cadence cần đủ thực tế để không tồn đọng ngoại lệ ngoài kiểm soát.

### Rà soát ngoại lệ theo “đến hạn” và “đổi bối cảnh”

Một exception được duyệt tới **15/01/2027** không có nghĩa không được xem lại trước đó. Nếu ngày **20/12/2026** dịch vụ chuyển từ private sang public, trigger **exposure changed** phải mở review ngay, dù chưa đến hạn. Nếu risk owner rời nhóm, phải **chuyển quyền sở hữu và duyệt lại theo policy**, không để owner vô danh.

## 11. Tự động phát hiện ngoại lệ sắp hết hạn

Đội có thể xây một job kiểm tra exception register:

~~~text
Daily exception-review job (pseudocode):
  read versioned exception register
  validate schema and approval provenance
  for each approved/renewed record:
      if owner missing or approver invalid:
          mark REVIEW_REQUIRED and notify owners
      else if risk/exposure trigger fired:
          mark REVIEW_DUE and notify risk owner
      else if expiry date passed:
          mark EXPIRED and apply risk gate policy
      else if expiry within review lead-time:
          create/refresh review ticket
  publish summary without secrets
  preserve immutable audit history
~~~

Một automation nên **cảnh báo và hỗ trợ quyết định**, không tự **gia hạn**. Giờ/hạn phải có timezone rõ và dữ liệu ngày chuẩn hóa, đặc biệt nếu nhiều đội ở các khu vực khác nhau.

### Đầu ra nên có

- Tổng exception đang **APPROVED, REVIEW_DUE, EXPIRED**, phân loại theo owner/risk tier.
- Danh sách đang **không có owner hoặc evidence**, không chỉ số lượng.
- Các trường hợp **đã tự động suppress** nhưng không tìm thấy quyết định hợp lệ.
- Những ngoại lệ không còn khớp **finding fingerprint/root cause/source version** sau nâng scanner.
- Việc cần làm cho từng owner; dashboard không hiển thị raw credential, HTTP tokens hoặc dữ liệu người dùng.

**Không gộp exception chưa hết hạn với tình trạng “vulnerability fixed”** trong dashboard. Có thể hiển thị backlog *known accepted* riêng để tránh nhà quản lý hiểu sai chất lượng.

## 12. “Cập nhật công cụ” gồm nhiều lớp hơn thay một số phiên bản

Trong môi trường DevSecOps, scanner không phải một binary đơn độc. Các phần có thể thay riêng:

| Lớp | Ví dụ Semgrep | Ví dụ CodeQL | Ví dụ ZAP |
| --- | --- | --- | --- |
| **Engine/CLI** | Semgrep CLI/engine version | CodeQL CLI/extractor | ZAP core version |
| **Detection content** | Registry/custom rule YAML, taint rules | Query packs/libraries/suites | Passive/active scan rules, add-ons |
| **Analysis context** | Languages, ignore, path filters, diff/full | Build mode, database, source mapping | Context, users, session/auth, API spec |
| **Execution environment** | Image/runner, Git checkout | JDK/compiler, build cache | Staging target, proxy/network, resource limits |
| **Reporting** | JSON/SARIF schema, fingerprints | SARIF and analysis categories | JSON/HTML/alerts, normalization |
| **Gate/policy** | Rule severity/CI blocking | Code scanning alert configuration | Risk/confidence thresholds, automation jobs |

Một bản nâng cấp engine **có thể** cải thiện parsing hoặc dataflow, nhưng cũng có thể đổi fingerprint/location, tiêu tốn nhiều tài nguyên hoặc gây false-positive spike. Một lần nâng add-on ZAP có thể làm thêm loại request nếu scan profile không được giữ ổn định.

### Version pinning cần đúng cấp

- Lưu **tool version** và, nơi có thể, **container image digest**.
- Lưu **rule/query pack revision/digest**, không chỉ nói “default”.
- Lưu **CI action version**, runner/JDK/build profile và các tham số ảnh hưởng analysis.
- Với ZAP, lưu **core/add-on versions**, profile, context, authentication, APIs/fixtures và budgets.
- Lưu **source commit/deployment digest** của đối tượng đang phân tích.
- Lưu **normalizer/dedup policy version**, nếu kết quả đi qua aggregator.

**Pin versions** giúp tái hiện, nhưng không có nghĩa cứ giữ mãi là an toàn. Tổ chức cần cập nhật theo advisory và kiểm tra tương thích, đặc biệt scanner/runner có quyền đọc source và HTTP traffic nhạy cảm.

## 13. Quy trình nâng cấp an toàn theo bảy giai đoạn

~~~mermaid
flowchart TD
    A["1. Discover & approve change"] --> B["2. Pin old S0 / candidate S1"]
    B --> C["3. Golden tests + representative projects"]
    C --> D["4. Shadow dual-run on same code"]
    D --> E["5. Diff findings, coverage, runtime, errors"]
    E --> F{"Acceptance criteria satisfied?"}
    F -->|Không| G["Tune / defer / rollback candidate"]
    G --> C
    F -->|Có| H["6. Warn rollout + triage"]
    H --> I["7. Enforce + monitor drift"]
~~~

### Bước 1 — Đề xuất thay đổi

Lý do nâng có thể là **security advisory, support lifecycle, rule enhancement, framework compatibility, scanning performance** hoặc kết quả coverage regression. Ghi owner, scope, thay đổi dự kiến và việc nào **không nằm trong scope** để tránh đổi nhiều biến cùng lúc.

### Bước 2 — Đóng băng mốc cũ

Lưu report **R0**, scanner **S0**, ruleset **Q0**, commit/deploy **C0**, scan root, languages, policy, source/build/DAST credentials được quản lý và artifact checksum. Nếu baseline cũ đã **INCOMPLETE**, ghi rõ thiếu chỗ nào, không tô lại thành đủ.

### Bước 3 — Chạy tập regression có nhãn

Chuẩn bị **positive** và **negative fixtures** độc lập cho các bug patterns quan trọng. Với ZAP, dùng **synthetic HTTP flows** trên staging được cho phép, không phát payload vào production.

### Bước 4 — Shadow dual-run trên cùng đầu vào

Giữ **source C0** và runtime staging/fixtures đồng nhất:

~~~text
R00 = C0 + Scanner S0 + Rules Q0
R01 = C0 + Scanner S1 + Rules Q1

R00 → R01 = detector/config/engine delta
KHÔNG phải mặc định code-introduced regression
~~~

Nếu muốn đo thay đổi mã mới, thêm **C1** với cùng scanner/rules:

~~~text
R11 = C1 + Scanner S1 + Rules Q1
R01 → R11 = code/deployment delta dưới cùng detector
~~~

Trên DAST, phải đối chiếu **base URL, deployment digest, role/tenant, endpoint inventory, fixture state, scanner session validity và request budgets**. Nếu target khác, đánh dấu **NOT_COMPARABLE** trước khi nhìn số alerts.

### Bước 5 — Đánh giá delta

Xác minh **coverage, query/rule execution, parser/build/auth failures, performance, duplicate matching, FP rate và confirmed TPs**. Một rule được đổi severity có thể làm gate thay mà không tạo finding mới; một rule mới phát hiện lỗi có từ lâu là **newly detected**.

### Bước 6 — Rollout cảnh báo

Dùng **shadow hoặc warn** với phạm vi/thời hạn rõ, gắn owner triage; không suppress hàng loạt chỉ để CI xanh. **High-impact TP** phát hiện trong shadow vẫn phải xử lý theo risk policy.

### Bước 7 — Enforce và theo dõi

Sau acceptance và approval, bật **required checks**, ghi transition record, tiếp tục theo dõi runtime, coverage và exceptions. Có **rollback plan**, nhưng rollback scanner không xóa nghĩa vụ xử lý các lỗ hổng đã được nó phát hiện.

## 14. Kiểm soát thay đổi Semgrep

Semgrep có thể được dùng qua **scan**, **ci** và các cấu hình policies theo cách tổ chức triển khai. Chúng không được mặc định giống nhau về **số lượng findings, blocking verdict hay diff-aware presentation**.

### Checklist kỹ thuật Semgrep khi cập nhật

1. Ghi **Semgrep CLI version/engine** trước–sau và nguồn cài đặt.
2. Pin **rule YAML/registry pack revision**; đánh dấu rules được thêm, xóa, rename và đổi severity.
3. Đối chiếu CLI **--config, include/exclude, .semgrepignore/.gitignore và paths trong rule**.
4. Kiểm tra đầy đủ **Java, TypeScript hoặc các ngôn ngữ được yêu cầu**; không suy “scanner installed” = mọi language covered.
5. Với custom rules, chạy **Semgrep rule tests** cho positive/negative fixtures.
6. Xem **parser errors, skipped files** và scan root/working directory.
7. Triage alerts thay đổi do **source/sink/sanitizer semantics**, không chỉ so line numbers.
8. Nếu đổi từ full sang PR/diff mode, ghi rõ **coverage policy của mã lịch sử** và lịch full scan.

### Ví dụ CLI tham khảo

~~~bash
# Trên source GIẢ ĐỊNH có rules đã được review; chỉ để minh họa.
# Pin Semgrep CLI và cấu hình ở CI thực, không dùng "latest" mơ hồ.
semgrep --version
semgrep scan \
  --config ./security/semgrep-policy.yml \
  --json \
  --output semgrep-full.json \
  ./services ./apps
~~~

Lệnh chỉ cho thấy cấu trúc **full target scan được chỉ định**; việc thực sự đạt required coverage phụ thuộc **ignore rules, languages, parsing, resource limits và execution status**. **semgrep-full.json** có thể chỉ chứa findings và metadata, không phải bản đồ đầy đủ mọi file đã quét; cần thêm target/skip diagnostics.

### Tuning để giảm false positives mà không tạo false negatives

Nếu rule mới báo quá rộng, trước khi tắt:

- Chọn các **TP/FP được reviewer kết luận** ở nhiều projects/context.
- Viết **negative fixtures** cho đoạn mã không vi phạm và **positive fixtures** cho đường nguy hiểm.
- Thu hẹp match hoặc cải thiện taint modeling theo **nguồn và sink thực**, không đơn giản thêm **services/** vào ignore.
- So lại trên **holdout set chưa dùng để tune rule**; kiểm tra coverage không giảm.
- Lưu quyết định **rule version + reason + reviewers + trigger re-review**.

**Rule tuning là thay đổi detector**, nên các findings biến mất cần được phân loại là **resolved by detector change** hoặc **verified FP**, không tự chuyển sang **verified fixed in code**.

## 15. Kiểm soát thay đổi CodeQL

CodeQL chịu ảnh hưởng từ **CLI/extractor, database build mode, JDK/build tools, dependency graph, query packs/libraries và SARIF upload**.

### Năm rủi ro phổ biến

| Thay đổi | Rủi ro | Kiểm chứng |
| --- | --- | --- |
| CLI/extractor mới | AST/dataflow hoặc fingerprint khác | Same-code dual-run, regression queries |
| Query suite/pack mới | Rule/model thêm hoặc bỏ đường source–sink | Positive/negative fixture + root-cause mapping |
| Build command đổi | Database không có modules quan trọng | Build logs, source archive và extraction diagnostics |
| Build mode đổi | Java/Kotlin có mức hỗ trợ khác nhau | Kiểm tra language-specific support và coverage |
| SARIF/upload config đổi | Duplicate/stale analysis hoặc alerts hiển thị khác | Analysis origin/category/branch/source SHA |

### Lưu ý Java/Kotlin

Trong chế độ **build-mode none**, CodeQL có thể phân tích **Java** nhưng không phân tích **Kotlin** theo tài liệu build options. Khi Kotlin thuộc phạm vi bắt buộc, chọn **autobuild hoặc manual** với build phù hợp và kiểm chứng database source coverage. Không áp cùng suy luận cho **javascript-typescript**, vốn có profile/phương pháp extraction riêng.

### Regression query suite minh họa

~~~text
Given known Java/Spring SQL path:
  HTTP request parameter → helper → dynamic SQL sink

Old CodeQL Q0:
  verified detection = true

Candidate CodeQL Q1:
  no finding

Decision:
  DO NOT call issue fixed.
  Confirm code/source revision and database extracted source.
  Check query pack models and suppression.
  Investigate detection regression before enforcing Q1.
~~~

Một **CodeQL path-problem** là đường đi dữ liệu tĩnh theo model, **không phải HTTP trace hoặc bằng chứng exploit**. Nếu cần xác minh thực tế, dùng review/test harness được cấp quyền và DAST phù hợp.

Nguồn tra cứu chính thức: [CodeQL CLI documentation](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual), [CodeQL build modes](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) và [CodeQL query packs](https://codeql.github.com/docs/codeql-cli/using-codeql-packs/).

## 16. Kiểm soát thay đổi OWASP ZAP

ZAP có **core**, **add-ons/scan rules**, **contexts**, **users/authentication**, **automation jobs** và **scan policies**. Nâng một phần có thể tác động cả độ phủ và tải thực tế trên staging.

### Những yếu tố cần ghi trước–sau

- **ZAP core version**, các add-on versions quan trọng, report template/schema.
- Scope include/exclude, **target base URL**, redirects, egress allowlist.
- Cách khám phá bề mặt: **manual Proxy History, Spider, Ajax/Client Spider, OpenAPI import**, nếu dùng.
- **Passive rules** và **active rules**, policy rule IDs, threshold, confidence, maximum requests.
- Tài khoản test, principal/role/tenant, session refresh, CSRF tokens, fixtures và API methods.
- **RPS/concurrency, spider depth/duration, overall timeout, 429/5xx stop criteria**.
- Recorded run evidence, redacted HTTP observations và danh sách operations đã kiểm thử.

### Passive scan không phải active scan

ZAP **Baseline Scan** là tên một packaged workflow có spider và passive analysis; nó không tương đương Full Scan/Active Scan. **Spider vẫn gửi HTTP requests**, nên phải được phê duyệt và giới hạn khi endpoint có side effects hoặc dữ liệu nhạy cảm.

Một phiên bản add-on mới có thể báo nhiều passive alerts hơn mà không có thay đổi mã. **Newly detected** lúc đó cần triage; không quy cho developer tạo lỗi mới. Ngược lại, alert count giảm khi session hết hạn là **coverage regression**, không phải cải thiện rủi ro.

### Trình tự kiểm chứng sau upgrade

1. Triển khai target **staging cô lập cùng deployment digest** với dữ liệu tổng hợp.
2. Kiểm tra **/health** và ít nhất một endpoint private read-only theo principal đúng.
3. So **API operations discovered** và những operation **valid baseline** với lần trước.
4. So rule/plugin IDs được bật/tắt và phát sinh request ngoài phạm vi.
5. Chạy **passive observation** trước; chỉ thực hiện active profile đã duyệt nếu cần.
6. Giới hạn rate/concurrency và dừng khi login loop, 429, 5xx/tải bất thường hoặc side effects.
7. Triage output-new và output-disappeared, đối chiếu cùng role/fixture/state.
8. Xác minh cleanup, report đã redact và quyết định version rollout.

Nguồn chính thức: [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/), [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) và [ZAP Scan Policy](https://www.zaproxy.org/docs/desktop/addons/active-scan/).

## 17. Không thể đánh giá ZAP bằng số alert nếu không đo authenticated coverage

Một API có 10 operations có thể cần 20 hay nhiều test cases vì mỗi operation phải kiểm tra **anonymous, USER-A, USER-B, owner-A/owner-B, CREATED/EXPIRED**. Chỉ đếm URLs sẽ bỏ sót logic quyền.

### Ví dụ ma trận bắt buộc

| Case | Principal | Resource owner | State | Expected |
| --- | --- | --- | --- | --- |
| GET /orders/A | USER-A | A | ACTIVE | 200 đúng dữ liệu A |
| GET /orders/B | USER-A | B | ACTIVE | 403/404, không lộ dữ liệu B |
| GET /orders/B | USER-B | B | ACTIVE | 200 đúng dữ liệu B |
| GET /orders/A | Anonymous | A | ACTIVE | 401 |
| POST /orders/A/preview | USER-A | A | CREATED | Thành công theo contract/nonce |
| POST /orders/A/preview | USER-A | A | EXPIRED | Từ chối, không side effect |

Khi nâng ZAP, **valid-baseline case** phải chứng minh request đã qua authentication/schema/fixture và tới điều kiện nghiệp vụ cần thử; sau đó mới đo **security-tested case**. Một case trả **401** vì scanner mất token thường **không phải kết quả của authorization test** dự định.

### Tại sao phải theo dõi fixture và session?

~~~text
R0: USER-A + order-A + ACTIVE state
R1: anonymous + order-A + EXPIRED state

R0 alert = 2
R1 alert = 0

Conclusion: NOT_COMPARABLE.
Action: restore identity/fixture/state, rerun with same profile.
~~~

Nếu ứng dụng có workflow nhiều bước, cần xác minh **CSRF/nonce/state**; macro hoặc test harness phục hồi fixture không được âm thầm thay user/role, và không gửi các thao tác chuyển tiền/xóa dữ liệu thật để kiểm thử.

## 18. Backward compatibility và tính ổn định của báo cáo

Một bản upgrade có thể đổi **fingerprint, location, dedup hoặc severity label** mà root cause không thay. Vì vậy không dùng phép so **raw count** làm bằng chứng duy nhất:

| R0 | R1 | Khả năng | Hành động |
| --- | --- | --- | --- |
| Rule ID A trên file X:75 | Rule ID B trên file X:102 | Rule rename + thêm dòng | So semantics/source–sink |
| Một query path | Ba query paths cùng sink | Split/dedup thay | Review root-cause count |
| Five ZAP alerts | One ZAP alert | Scanner profile/role đổi | Check operations và rules |
| Finding biến mất | Scanner loại thư mục | Coverage loss | Không đóng fixed |
| Finding biến mất | Code sửa guard và tests PASS | Có thể fixed | Retest đủ source/deploy |
| FP bị dismiss trên C0 | Finding trở lại sau rule update | Fingerprint/logic đổi | Re-review context, không auto-suppress |

### Quy tắc cho hệ thống aggregation

- Giữ **raw tool report** và link tới canonical issue, không chỉ một count đã normalize.
- Lưu **normalizer/matcher version** và confidence của các mapping.
- Không lấy **CWE** hoặc severity làm unique identifier của finding.
- Khi source đổi tên, xem **symbol, source–sink path, API context và fix diff**.
- Khi không đủ match confidence, giữ **UNMATCHED/NEEDS_REVIEW** chứ không tự gán issue mới hay đã sửa.

## 19. Tiêu chí chấp nhận hoặc rollback bản nâng cấp

| Trạng thái | Điều kiện ví dụ | Quyết định |
| --- | --- | --- |
| **APPROVE** | Đủ required scope, golden tests, output delta quan trọng được triage | Enforce theo policy |
| **SHADOW_ONLY** | Tăng coverage nhưng FP cần tuning có owner/hạn | Quan sát; xử lý TPs ngay |
| **REVIEW_REQUIRED** | Fingerprint đổi hàng loạt, chưa map được risk | Review trước enforcement |
| **REJECT/ROLLBACK** | Mất required module hoặc regression bỏ sót known TP | Khôi phục phiên bản đã được kiểm chứng |
| **INCOMPLETE** | Scanner/build/auth lỗi, mất source/archive, artifacts thiếu | Chạy lại; không kết luận |
| **STOPPED_FOR_SAFETY** | DAST vượt scope, login loop, 429/5xx hay side effect | Dừng và điều tra |

### Rollback không giải quyết rủi ro đã phát hiện

Nếu CodeQL query pack S1 phát hiện một command injection có thật trong C0 rồi phải rollback do parser bug, finding đó vẫn là **rủi ro đã biết**. Giữ ticket và bằng chứng; sử dụng S0 cho continuity không có nghĩa S1 findings biến thành false positives.

### Có cần giữ bản cũ lâu không?

Giữ **artifact và cấu hình tái hiện trong khoảng thời gian policy yêu cầu**, cùng rollback plan nhưng không để scanner lỗi thời **vô hạn** chỉ vì sợ alert flood. Nếu công cụ cũ có advisory bảo mật hoặc không hỗ trợ ngôn ngữ mới, cần phương án cô lập/rule migration thay vì tiếp tục dùng với giả định đầy đủ.

## 20. Trường hợp nào phải re-review ngoại lệ ngay sau nâng cấp?

Không phải mọi exception đều cần duyệt lại từ đầu trong từng patch upgrade. Nhưng phải phát hiện những ngoại lệ chịu tác động:

1. **Finding fingerprint/rule ID đổi** làm mapping không chắc chắn.
2. **Severity hoặc source–sink model đổi** cho cùng vấn đề.
3. Rule previously ignored nay phát hiện thêm **path/sink** khác.
4. Đổi framework làm **guard/validation giả định trước đây không còn đúng**.
5. ZAP bắt đầu quét role/route mới, gây thay đổi **exposure**.
6. Exception từng giới hạn **internal network** nhưng dịch vụ nay Internet-facing.
7. **Biện pháp bù trừ** bị gỡ, sai phạm vi, mất owner hoặc fail effectiveness check.
8. **Thời hạn** sắp hết, không có remediation progress hoặc tình hình khai thác thay đổi.

### Ví dụ tác động của rule mới

~~~text
Original FP decision:
  Query Q0 reported SQL injection on fixed literal SQL;
  human review confirmed all dynamic values use bind parameters.

New query Q1:
  Identifies a different flow into ORDER BY identifier expression.

DO NOT:
  Reuse Q0 dismissal blindly because both are "SQL injection".

DO:
  Review Q1 source–sink and identifier mapping,
  classify as TP/FP/NEEDS_INFORMATION,
  update canonical issue linkage and decision.
~~~

**Re-review phải dựa trên thay đổi semantics và risk context**, không chỉ việc alert xuất hiện cùng ngày tool upgrade.

## 21. Quality Gate: hoàn tất lần quét trước, đánh giá rủi ro sau

Một gate đáng tin phải phân biệt **process outcome**, **coverage outcome** và **security verdict**.

~~~mermaid
flowchart TD
    A["CI security run"] --> B{"Đúng commit/deploy, version, report?"}
    B -->|Không| X["INCOMPLETE: fix execution/evidence"]
    B -->|Có| C{"Required files, languages, API roles/states đã kiểm thử?"}
    C -->|Không| X
    C -->|Có| D{"Scanner/parser/build/auth errors?"}
    D -->|Có| X
    D -->|Không| E["Normalize + triage observations"]
    E --> F{"Exceptions valid, scoped, not expired?"}
    F -->|Không| G["REVIEW_REQUIRED / BLOCK"]
    F -->|Có| H{"Blocking risk theo policy?"}
    H -->|Có| G
    H -->|Không| I["PASS within documented scope"]
~~~

### Ma trận kết quả bắt buộc

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | Scanner hoàn tất trong scope đã định, không có findings theo rules | Có thể PASS **theo policy, không bảo đảm tuyệt đối** |
| **COMPLETED_WITH_FINDINGS** | Scanner hoàn tất, có observations | Triage và áp risk gate |
| **REVIEW_REQUIRED** | Có issue/exception chưa đủ review | Owner và deadline; thường blocking khi required |
| **INCOMPLETE_SCANNER** | Tool crash, config sai, report không đọc được | Không tự điền empty report |
| **INCOMPLETE_COVERAGE** | Thiếu file/module/rule/operation/role/fixture | Phục hồi coverage hoặc exception có thẩm quyền, vẫn nêu gap |
| **TIMED_OUT** | Scan chưa hoàn tất | Điều tra budgets/performance, không ghi clean |
| **STOPPED_FOR_SAFETY** | DAST có tác động bất thường hoặc ngoài scope | Dừng ngay, thông báo owner |
| **BLOCKING_RISK** | Có issue thuộc chính sách chặn, không có ngoại lệ hợp lệ | Chặn/mitigate theo policy |

**0 findings trong raw JSON** có thể là kết quả hợp lệ **hoặc** vì scanner không chạy đúng thứ. CI phải chứng minh scan/source/coverage trước khi xử lý con số 0.

### Quy tắc riêng cho exception

**Exception không được đổi INCOMPLETE_SCANNER thành COMPLETED_NO_FINDINGS.** Một coverage exception có thể cho phép release theo một quy trình risk review của tổ chức, nhưng **chứng từ kiểm thử vẫn phải công bố phần chưa kiểm tra**. Risk owner chấp thuận rủi ro của việc thiếu evidence, không tạo ra evidence.

## 22. Pseudocode gate kiểm tra ngoại lệ và thời hạn

~~~text
function decide(securityRun, requiredScope, register, policy):
    if securityRun.safetyStop:
        return STOPPED_FOR_SAFETY
    if not securityRun.matchesSourceAndDeployment:
        return INCOMPLETE
    if not securityRun.scannersCompleted or not securityRun.reportsReadable:
        return INCOMPLETE
    if not securityRun.covers(requiredScope):
        return INCOMPLETE_COVERAGE

    findings = reviewAndCorrelate(securityRun.observations)
    for finding in findings:
        exception = register.findApplicableException(finding)
        if exception exists:
            if not exception.hasValidApproval:
                return REVIEW_REQUIRED
            if exception.isExpired or exception.contextChanged:
                return REVIEW_REQUIRED
            if not exception.scopeContains(finding, securityRun):
                return REVIEW_REQUIRED
        else if policy.isBlocking(finding):
            return BLOCKING_RISK

    if findings.anyCriticalUnknownUnderBlockingPolicy:
        return REVIEW_REQUIRED

    return PASS_WITH_DOCUMENTED_SCOPE
~~~

**Pseudocode không tự triển khai** việc kiểm tra root-cause match, approver authority hay build coverage. Các chức năng đó phải có **schema, tests và source of truth được review**. Với chính sách cần chặn ngay critical unknown, trả **BLOCK** thay vì REVIEW_REQUIRED. Không dùng exception register trong repository do PR chưa tin cậy tự sửa để vô hiệu hóa gate trên chính PR đó.

## 23. Workflow CI/CD minh họa cho việc duy trì liên tục

Lựa chọn triển khai tùy môi trường. Một khung GitHub Actions nhằm thể hiện **trách nhiệm tách biệt**:

~~~yaml
# VÍ DỤ KIẾN TRÚC, KHÔNG PHẢI WORKFLOW CHẠY SẴN:
# các scripts bên dưới cần do đội triển khai và kiểm thử.
name: devsecops-maintenance

on:
  workflow_dispatch:
  pull_request:
  schedule:
    - cron: "17 3 * * 1"

permissions:
  contents: read

jobs:
  scan-and-evaluate:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@v4
      - name: Verify approved scanner/ruleset manifests
        run: ./ci/security/verify-toolchain-and-source.sh
      - name: Run approved SAST profiles
        run: ./ci/security/run-pinned-sast.sh
      - name: Check required source/rule execution evidence
        if: always()
        run: ./ci/security/verify-sast-completeness.sh
      - name: Check exception approvals and expiry
        if: always()
        run: ./ci/security/verify-exception-register.sh
      - name: Evaluate and publish redacted gate results
        if: always()
        run: ./ci/security/evaluate-and-publish.sh
~~~

Đây là **sơ đồ workflow**, chưa có scripts **./ci/security/**, chưa cài Semgrep/CodeQL và chưa có hệ thống approvals. Trong CI thực, pin actions theo **reviewed SHA** thay vì tag trôi, kiểm tra quyền và trust boundary của PR. Một script bị gọi sau thất bại phải **phân biệt missing artifact và empty valid findings**, không tự tạo empty JSON để gate xanh.

### Vì sao không ghép active ZAP vào tất cả PR?

DAST cần **deployment đang chạy, target authorization, test identities, fixtures, network policy và resource budgets**. Một job PR build source không đảm bảo có môi trường an toàn cho active scan. DAST có thể chạy ở **release candidate/scheduled staging** theo policy; kết quả phải tham chiếu **deployment digest**, không chỉ commit.

### Hai cấp kiểm soát

- **Local/PR feedback:** chạy rules có chi phí hợp lý, phát hiện sớm, triage findings mới, verify scanner status.
- **Scheduled/release assurance:** full/deep analysis, role/state DAST, coverage/exception expiry review và dashboard improvement.

Không mặc định deep scan có ít findings hơn là an toàn hơn; có thể đơn giản vì **authorization hỏng hoặc scope giảm**. Chỉ dùng kết quả đã xác minh độ phủ.

### Hạn chế của if: always()

Một step **if: always()** có thể giúp xuất báo cáo sau lỗi của bước trước, nhưng **không bảo đảm thực thi khi runner crash, bị cancel, timeout hoặc mất kết nối**. Chứng từ thiếu phải dẫn đến **INCOMPLETE** ở required check bên ngoài, không tự coi bước đó thành PASS. Với dữ liệu staging, còn cần **TTL/cleanup độc lập** phòng trường hợp job bị dừng đột ngột.

## 24. Mẫu chứng từ của một lần nâng tool

~~~yaml
# Schema NỘI BỘ MINH HỌA, không phải Semgrep/CodeQL/ZAP report.
scanner_change:
  change_id: "sec-tool-upgrade-demo-024"
  reason: "Update CodeQL query suite and ZAP passive add-ons"
  scope: "synthetic-orders-service"
  owner: "appsec-tooling"
  old_baseline: "security-run-R00"
  candidate_run: "security-run-R01"

  source:
    revision: "same-source-C0"
    staging_deployment: "same-approved-image-D0"
    required_modules: ["api", "auth"]
    required_api_cases: 12

  toolchain:
    codeql_old: "Q0-with-pinned-version"
    codeql_candidate: "Q1-with-pinned-version"
    zap_old: "Z0-with-pinned-addons"
    zap_candidate: "Z1-with-pinned-addons"

  validation:
    sast_completed: true
    analyzed_modules_before: 2
    analyzed_modules_after: 2
    dast_auth_valid_baselines_before: 12
    dast_auth_valid_baselines_after: 12
    parser_or_build_errors: false
    scan_safety_stop: false
    regression_fixtures: "reviewed-fixture-run"

  findings:
    newly_detected_candidates: 8
    confirmed_true_positives: 3
    false_positives: 2
    needs_information: 3
    mapping_evidence: "restricted://demo-024/mapping"

  exceptions:
    register_snapshot: "restricted://demo-024/exceptions"
    affected_records_re_reviewed: "record-actual-reviewed-count"

  decision:
    status: "SHADOW_ONLY"
    reason: "Three candidates await technical review"
    proposed_enforcement: "after-required-triage"
    authorized_reviewer: "appsec-lead"
  evidence:
    reports: "restricted://demo-024/raw-reports"
    run_manifest: "restricted://demo-024/manifest"
    hashes: "restricted://demo-024/checksums"
~~~

**Mọi số là giả định.** Trạng thái **SHADOW_ONLY** không phải cho phép bỏ qua 3 TP đã xác minh; chúng vẫn theo risk policy. Trong hồ sơ thật, không đặt URL/raw HTTP có token trực tiếp vào chứng từ rộng quyền; dùng references kiểm soát truy cập và thông tin đã redact.

## 25. Metrics cải tiến: đo chất lượng, tốc độ và chi phí cùng lúc

Một dashboard chỉ có số lượng alerts có thể tạo động lực sai: đội sẽ tắt rule để biểu đồ giảm. Metrics nên phản ánh **coverage, correctness, thời gian xử lý và vận hành**.

| Chỉ số | Định nghĩa | Cạm bẫy |
| --- | --- | --- |
| **Required SAST coverage** | Units/phần source bắt buộc được phân tích hợp lệ | Một file được hai tools quét không tính hai lần |
| **DAST valid-baseline coverage** | Required operations/roles/states có request hợp lệ | 401 do login lỗi không phải valid baseline |
| **Security-tested coverage** | Cases hoàn tất phép thử bảo mật phù hợp / required | Không đồng nghĩa URL spidered |
| **Triaged findings ratio** | Findings cần review đã có verdict / findings cần review | Không gán unknown vào FP |
| **FP rate on reviewed sample** | FP/(TP+FP) trong tập đã xét | Không suy toàn scanner nếu mẫu lệch |
| **Exception expiry compliance** | Records quá hạn được xử lý đúng hạn | Không tự gia hạn để làm đẹp số |
| **Median/p95 triage time** | Thời gian từ observation đến verdict | High-risk priority phải nhìn riêng |
| **Fix verification time** | Từ fix đến retest trên đúng deploy | Không đóng vì alert biến mất |
| **Scanner failure rate** | Runs lỗi/không đủ trong các runs bắt buộc | Không loại failed runs khỏi mẫu số |
| **Ruleset drift** | Tool/rules/config khác phiên bản đã duyệt | “Latest” có thể đổi âm thầm |
| **Scanner runtime/cost** | CPU, RAM, phút CI, request budget DAST | Không tối ưu bằng mất coverage |
| **Risk backlog by age** | Verified open issues theo tuổi, exposure và priority | Không trộn accepted risk với fixed |

### Tính coverage có mẫu số rõ

Giả sử dự án yêu cầu **30 kịch bản DAST**; 27 có request đạt valid baseline, trong đó 21 đã hoàn tất security assertion:

\[
\text{Valid-baseline coverage}=\frac{27}{30}=90\%
\]

\[
\text{Security-tested coverage}=\frac{21}{30}=70\%
\]

Vì vậy thông báo “100% ZAP jobs thành công” chưa đủ; cần công bố **21/30 security-tested**, ba case thiếu valid baseline và sáu case khác chưa được security-tested. Các số trên chỉ là **bài tập tính toán**, không phải KPI thực tế.

### Precision cần nhãn độc lập

Trên một **sample có đánh giá TP/FP**, có thể tính:

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

Muốn tính **recall** cần biết **FN** từ tập có ground truth độc lập:

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

**Không thể ước lượng recall chỉ từ findings của scanner**: các vấn đề mà scanner không báo sẽ không xuất hiện trong danh sách ấy. Nếu sample chỉ chọn alerts đã xuất hiện, công bố chính xác đó là **precision trên reviewed alerts**, không suy toàn bộ bộ phát hiện. Khi mẫu số bằng 0, metric **không xác định**, không tự ghi 100%.

## 26. Vòng cải tiến dựa trên bằng chứng

Mỗi kỳ review nên đưa ra **một backlog cải tiến nhỏ, có owner, thời hạn và acceptance criteria**, không chỉ một slide KPI.

### Ví dụ action review

| Observation | Câu hỏi nguyên nhân | Hành động | Điều kiện nghiệm thu |
| --- | --- | --- | --- |
| FP Java query rule tăng | Model nhầm JDBC binding? | Rule test + negative fixtures | TP fixtures giữ, FP sample giảm |
| CodeQL thiếu Kotlin | Build mode/extractor? | Dùng build phù hợp + kiểm tra DB | Required Kotlin source xuất hiện trong DB |
| ZAP private case coverage giảm | Token/fixture/state? | Sửa authenticated test harness | Required cases đúng principal và response |
| 10 exception sắp hết hạn | Owner có xử lý kịp? | Triage/renew/fix với approval | Không có exception quá hạn thiếu quyết định |
| SAST runtime tăng gấp đôi | Rule pack mới, cache/build? | Profiling và giới hạn tài nguyên | Giảm runtime **không mất coverage/TP** |
| Scanner image có advisory | Dependency/cơ chế quyền | Upgrade + dual-run + pin | Version mới được duyệt, artifacts hợp lệ |

### A3/PDSA giản lược cho DevSecOps

1. **Problem:** định nghĩa bằng số liệu có mẫu số và bối cảnh.
2. **Cause hypothesis:** liên kết tool config, workflow, source changes, coverage.
3. **Experiment:** đổi một biến có kiểm soát, dùng same-code tests và fixtures.
4. **Evidence:** trước/sau có raw outputs, run manifests, status, reviewers.
5. **Decision:** áp dụng, điều chỉnh hoặc rollback theo criteria đã đặt.
6. **Standardize:** cập nhật SOP, required checks, onboarding templates và metrics.

**Không biến mọi cuộc họp thành đổi policy.** Nếu chưa có evidence, giữ giả thuyết và tạo test. Khi ảnh hưởng security-critical, ưu tiên phục hồi scanner/authorization coverage hơn tối ưu thời gian job.

## 27. Bảo mật hệ thống vận hành scanner cũng là một phần roadmap

SAST tool thường đọc **mã nguồn và đôi khi build code**; DAST tool quan sát **HTTP requests, cookies, tokens và dữ liệu ứng dụng**. Chúng trở thành một phần của supply chain và trust boundary.

### Rủi ro cần xem xét định kỳ

- CI checkout/build từ **PR chưa tin cậy** không được truy cập production secrets hoặc mạng đặc quyền.
- CodeQL/manual build có thể **thực thi script** từ repo; runner phải hạn quyền.
- Semgrep/CodeQL remote analysis, SaaS integration hoặc extensions có thể truyền code/metadata; xác minh policy tổ chức.
- ZAP scanner credentials chỉ có **quyền tối thiểu** cho staging và được rotate/revoke đúng lifecycle.
- DAST scope có **allowlist host, methods, paths, RPS/concurrency, timeout, redirect controls**.
- Không lưu raw **Authorization, Cookie, Set-Cookie, session tokens, reset links hoặc PII** vào artifact công khai.
- Tool images/actions nên có **provenance, version pin, advisory review** và rollback.
- Exception register/Quality Gate policy phải chống sửa trái phép và giữ **audit trail**.
- Log/report retention phù hợp rủi ro; source code trong SARIF/CodeQL archive có thể nhạy cảm.

### Một sai lầm nguy hiểm khi “tối ưu”

Cho phép scanner có quyền admin, tắt TLS checks, mở DAST target ra Internet hoặc tắt MFA/CSRF trên production **không phải giải pháp hợp lệ** để tăng scan success. Nếu automation gặp khó, dùng **test identities, staging isolate, mocks hoặc API test harness được review**, báo phần chưa test nếu vẫn không thể hoàn thành.

## 28. Tình huống vận hành tổng hợp: ba dấu hiệu cùng xảy ra

Giả sử một sprint cuối quý có dữ liệu:

~~~text
SERVICE: synthetic-orders-api
EVENT A:
  Risk exception E-17 expires in 5 days.
  Original exposure: internal only.
  New release exposes reporting API through public gateway.

EVENT B:
  Semgrep S1 candidate introduces 18 raw alerts on unchanged source C0.
  Reviewed so far: 7 TP, 6 FP, 5 needs-information.
  Scanner S1 target coverage matches S0.

EVENT C:
  ZAP Z1 candidate reports 0 alerts (old Z0 reported 4).
  Valid authenticated cases: Z0=11/12, Z1=3/12.
  Cause: token refresh fails on private APIs.

RELEASE: candidate R3 is awaiting gate decision.
~~~

### Quyết định theo từng sự kiện

| Sự kiện | Nhận định | Việc phải làm |
| --- | --- | --- |
| **E-17** | Public exposure đổi risk context, cần review **trước expiry** | Mở REASSESSMENT ngay, owner kiểm tra bù trừ/permission |
| **18 Semgrep alerts** | Same source nhưng detector mới; không phải 18 code-new bugs | Triage 7 TP theo risk, 6 FP có chứng cứ, 5 unknown |
| **ZAP 0 alerts** | Auth coverage tụt, **không so được** với Z0 | Sửa auth/fixture, rerun; không ghi private surface sạch |
| **Release R3** | Có exception thay exposure, unknowns và DAST gap | BLOCK/REVIEW_REQUIRED theo policy, không tự pass |

### Điều gì có thể tiếp diễn sau đó?

1. Service owner xác minh E-17 còn hợp lệ với **public exposure** hay phải fix trước release.
2. AppSec map 7 TPs vào root causes và xác định blocking risks; không dùng FP rate làm lý do bỏ qua TPs.
3. Platform team sửa ZAP token refresh và chạy lại đúng 12 cases.
4. Khi coverage tương đương, đánh giá **Z0 → Z1** trên cùng staging version.
5. Hội đồng được ủy quyền duyệt tool rollout và ngoại lệ; giữ audit của quyết định cũ.

**Đây là dữ liệu giả lập.** Không có tài khoản, website hay ứng dụng thật được truy cập; ví dụ được thiết kế để rèn **phân loại trạng thái và quyết định vận hành**, không phải khai thác lỗ hổng.

## 29. Bài thực hành 1 — Phân loại trạng thái ngoại lệ

### Đề bài

Bảng sau gồm sáu yêu cầu cùng vào hệ thống trong một kỳ rà soát:

| Ticket | Mô tả |
| --- | --- |
| A | CodeQL báo SQL injection, nhưng reviewer xác minh giá trị được bind và query không chứa input trong cú pháp SQL |
| B | Endpoint có BOLA thật; chủ dịch vụ muốn giữ tới sau đợt migration |
| C | ZAP chỉ quét public API vì phiên USER-A hết hạn; reviewer muốn ghi 0 alerts |
| D | Semgrep báo issue cũ tại file X; code đã sửa, test sau fix và rescan đúng revision đều đạt |
| E | Một finding được suppress theo ticket có approval nhưng đã quá hạn |
| F | CodeQL extraction bỏ module auth; engineer muốn ghi false positive cho toàn module |

### Câu hỏi

1. Phân loại A–F thành FP, accepted risk request, incomplete, verified fixed hoặc expired.
2. Những ticket nào có thể được **đóng như đã sửa**?
3. Với B, cần những trường bổ sung nào trước khi phê duyệt?
4. Với C và F, việc dùng ngoại lệ có thay được evidence còn thiếu không?
5. Ticket E phải đi qua quy trình gì?

### Đáp án tham khảo

**A:** Có thể là **FP** sau khi lưu rule/version, source–sink evidence, guard/binding và reviewer; không tự suy chỉ vì mã dùng JDBC.

**B:** **Accepted-risk/deferral request**, chưa được phê duyệt. Cần impact/exposure, object policy, compensating controls đã kiểm chứng, owner, approver, expiry, remediation ticket và trigger.

**C:** **INCOMPLETE_DAST_AUTH/COVERAGE**. Không coi 0 alerts là không có vấn đề; cần test identity/fixture và chạy lại.

**D:** **VERIFIED_FIXED** nếu test và scanner đều tham chiếu đúng code/deploy và root cause. Đây là trường hợp có thể đóng như đã sửa.

**E:** **EXPIRED/REVIEW_REQUIRED**; không tự gia hạn. Phải đánh giá lại evidence, exposure, hiệu quả bù trừ và phê duyệt mới hoặc xử lý finding.

**F:** **INCOMPLETE_SAST_COVERAGE**. False positive là verdict cho một **observation cụ thể**, không dành cho phần code tool chưa phân tích. Với C/F, ngoại lệ chỉ có thể ghi nhận **quyết định quản trị về khoảng trống**, không tạo ra coverage đã thiếu.

## 30. Bài thực hành 2 — Tính metrics và không làm đẹp số

### Đề bài

Trong tháng, nhóm có:

~~~text
Total required SAST runs: 40
Runs completed with required scope: 35
Runs incomplete (scanner/coverage): 5

Triaged candidate findings on a reviewed sample:
  True positives: 18
  False positives: 12
  Needs information: 5

DAST scenarios:
  Required: 30
  Valid baseline: 27
  Security-tested: 21

Approved exception register:
  Total active/overdue records in review scope: 16
  Approved and still valid: 13
  Expired: 2
  Missing risk owner: 1
~~~

### Câu hỏi

1. Tính tỷ lệ **required SAST runs hoàn tất**.
2. Tính **precision trên sample đã kết luận TP/FP**, có được gọi precision toàn bộ scanner không?
3. Tính tỷ lệ DAST valid baseline và security-tested.
4. Có bao nhiêu exception phải được xử lý ngay theo trạng thái?
5. Có được loại năm lần SAST incomplete khỏi mẫu số để ghi 100% success không?

### Đáp án

**1.** 35/40 = **87,5%**. Năm lần incomplete vẫn nằm trong mẫu số.

**2.** 18/(18+12) = **60%** trên **30 cases đã có verdict TP/FP**. Năm unknown **không được ép vào FP/TP**, và kết quả không tự đại diện cho mọi rule/ngôn ngữ/project.

**3.** DAST valid baseline = 27/30 = **90%**; security-tested = 21/30 = **70%**.

**4.** **3 records** có vấn đề hiện tại: hai expired và một thiếu owner. Ngoài ra 13 records hợp lệ vẫn phải được review khi có event trigger.

**5.** Không. Báo cáo 35 completed và 5 incomplete; không loại bỏ những runs thất bại chỉ vì “không có dữ liệu”.

### Một câu mô tả KPI tốt

> “Trong kỳ này, 87,5% lần chạy SAST bắt buộc hoàn tất đầy đủ phạm vi; DAST security-tested coverage đạt 70%; ba exception cần xử lý. Chỉ số precision 60% dựa trên 30 observations đã được kết luận.”

Thông điệp đó cụ thể hơn “security scans pass 100%” và giúp xác định công việc tiếp theo.

## 31. Bài thực hành 3 — Chọn phương án nâng CodeQL

### Đề bài

CodeQL query pack **Q1** được thử trên cùng commit với **Q0**:

~~~text
Q0:
  Required modules analyzed: 5/5
  Golden positive fixtures detected: 14/15
  Golden negative fixture false alarms: 3
  Runtime: 12 minutes

Q1:
  Required modules analyzed: 4/5
  Golden positive fixtures detected: 15/15 in analyzed modules
  Golden negative fixture false alarms: 5
  Runtime: 10 minutes
  Missing module: shared-auth
~~~

### Câu hỏi

1. Q1 có thể được enforce ngay vì nó phát hiện 15/15 positives không?
2. Tại sao 10 phút runtime không chứng minh optimization thành công?
3. Những nguyên nhân kỹ thuật cần kiểm tra cho module shared-auth?
4. Nên ưu tiên sửa scanner/config hay suppress findings?
5. Khi nào có thể approve Q1?

### Đáp án

**1.** Không. **Required coverage 4/5**; so golden detection chưa cùng mẫu số, và shared-auth là module bảo mật quan trọng.

**2.** Thời gian giảm có thể do **không phân tích module**. Phải đo runtime trên scope tương đương.

**3.** Build task, CodeQL extractor, database source archive, build mode, compiler/JDK, cache, generated code và working directory; xem errors/warnings.

**4.** **Phục hồi coverage**, không suppress để gate xanh; sau đó triage các FP mới và test false negatives.

**5.** Khi 5/5 modules có verified analysis, regression fixtures/quality được review, issue deltas trọng yếu đã triage, runtime/resource budgets đạt và người có thẩm quyền duyệt rollout/rollback plan.

## 32. Bài thực hành 4 — ZAP nâng add-on nhưng session hết hạn

### Đề bài

Một lần nâng ZAP cho ra:

| Chỉ số | Z0 | Z1 |
| --- | ---: | ---: |
| Required operations | 12 | 12 |
| Valid authenticated cases | 11 | 3 |
| Security-tested cases | 9 | 2 |
| Raw alerts | 4 | 0 |
| Scanner process result | Success | Success |

Z1 request history cho thấy private endpoints trả 401 sau token refresh lỗi.

### Câu hỏi

1. Có được kết luận Z1 ít false positives hơn Z0 không?
2. Điều gì phải sửa trước khi so sự khác biệt security findings?
3. Có nên bật Active Scan để vượt 401 không?
4. Nên gắn trạng thái nào cho Z1 và có phải tất cả alerts Z0 đã fixed không?
5. Có thể dùng **0 alerts** làm lý do gia hạn một exception private API không?

### Đáp án

**1.** Chưa. Hai scans **không tương đương** vì authenticated coverage giảm.

**2.** Test identity, session refresh, context, fixtures và request authorization; xác minh valid baseline dưới đúng principal rồi chạy lại với scope/rate budget phù hợp.

**3.** Không. Active Scan không tự khắc phục authentication và có thể tăng tải/tác động.

**4.** **INCOMPLETE_DAST_AUTH/COVERAGE**. Giữ những findings Z0 như observations/risk backlog cho tới khi có bằng chứng fix hoặc review độc lập.

**5.** Không. Điều kiện gia hạn phải dựa risk/exposure/compensating controls hợp lệ và approval, không dựa report thiếu coverage.

## 33. Bài thực hành 5 — Quyết định trước một release quan trọng

### Đề bài

Một nhóm chuẩn bị đưa report API lên public gateway. Có ba điểm:

- **E1:** accepted risk được phê duyệt khi API chỉ internal; expiry còn 20 ngày.
- **F1:** Semgrep nâng rule và phát hiện một query injection trên source cũ, đã được reviewer xác minh TP.
- **DAST:** ZAP Scanner job thành công nhưng chỉ 6/10 required private cases được kiểm tra vì session lỗi.

Product owner đề nghị “release trước, bổ sung risk approval và scanner fixes sau”.

### Câu hỏi

1. E1 có còn tự áp dụng khi exposure đổi không?
2. F1 được gắn newly detected hay newly introduced? Từ đó có được miễn xử lý không?
3. DAST run có thể dùng làm chứng nhận private routes sạch không?
4. Release decision phù hợp theo mô hình governance trong bài?
5. Sau khi khắc phục, cần loại bằng chứng nào để xem lại quyết định?

### Đáp án

**1.** Không tự động. Exposure thay đổi là **event-trigger**, cần risk owner và AppSec review lại trước khi dựa vào E1.

**2.** F1 là **newly detected** nếu đã chứng minh có từ source trước và rule mới nhận ra. Nhãn đó **không giảm mức rủi ro**; vẫn phải triage/fix theo impact.

**3.** Không. Chỉ 6/10 cases, cần phục hồi session và rerun đúng identity/fixtures.

**4.** **BLOCK/REVIEW_REQUIRED theo policy** vì risk context thay đổi, có TP và DAST coverage thiếu; không tự pass vì hạn E1 chưa hết. Nếu tổ chức có đường risk-based release exception, nó phải được người có thẩm quyền quyết định minh bạch và **ghi rõ coverage gap**, không sửa status thành PASS giả.

**5.** Approval mới đúng exposure, plan/compensating controls, source/deploy fix evidence cho F1, Semgrep/CodeQL retest, authenticated ZAP coverage đủ, reports đã redact và CI gate traceable.

## 34. Bài thực hành 6 — Thiết kế một kỳ cải tiến nhỏ có thể đo

### Đề bài

Nhóm có 6 giờ kỹ thuật cải tiến trong một sprint. Ba đề xuất:

1. **A:** chỉnh màu dashboard, không làm đổi dữ liệu hiển thị.
2. **B:** sửa kiểm tra CodeQL build/source coverage vì 20% runs thiếu module.
3. **C:** bổ sung negative fixtures cho rule Semgrep có 40% FP trên sample đã review.

### Câu hỏi

1. Chọn thứ tự ưu tiên nào khi required coverage đang thiếu?
2. Đặt acceptance criteria cho B không dựa vào “job xanh” thế nào?
3. Đặt acceptance criteria cho C để không giảm khả năng phát hiện ra sao?
4. Nếu không đủ 6 giờ cho cả B và C, nhóm phải ghi gì?

### Đáp án tham khảo

**1.** Ưu tiên **B trước C**, vì thiếu required coverage khiến findings gate mất giá trị; C tiếp theo để giảm chi phí triage nhưng phải giữ TP. A sau hoặc ngoài sprint.

**2.** Giảm incomplete runs, bắt buộc source archive/build evidence cho module; test trên một case cố tình thiếu module phải **fail-safe**, không PASS.

**3.** Positive fixtures **vẫn được phát hiện**, negative fixtures không còn báo sai; kiểm tra trên holdout sample và đo reviewer effort/FP có mẫu số.

**4.** Ghi **deferred improvement ticket, owner, priority, risk impact và review date**. Không tuyên bố “đã tối ưu” khi chưa nghiệm thu.

## 35. Lộ trình áp dụng cho một đội mới vận hành SAST/DAST

Bên cạnh nhịp review lâu dài, đội nên có một **lộ trình triển khai theo mức trưởng thành**. Những mốc 30/60/90 ngày là **ví dụ lập kế hoạch**, không phải thời hạn bắt buộc:

| Giai đoạn | Mục tiêu | Công việc | Bằng chứng hoàn tất |
| --- | --- | --- | --- |
| **Ngày 1–30: Có kiểm soát** | Biết tool đang quét gì, exception nào tồn tại | Kiểm kê services/roles, tạo scope contracts, chuẩn hóa statuses, owner và source revision; gom exceptions đang có | Inventory được review, có register, scanner status/coverage visible |
| **Ngày 31–60: Có khả năng duy trì** | Dừng fail-open và ngoại lệ vô hạn | CI checks validate completeness, expiry alerts, PR review suppressions, positive/negative ruleset fixtures, staging DAST preflight | Missing artifact/module/expired exception tạo required action |
| **Ngày 61–90: Có thể nâng cấp an toàn** | Dual-run, đo hiệu quả, rollback | Pin versions, golden tests, candidate scanner shadow/warn, baseline manifests, drill rollback, KPI review | Có signed transition record và owner của findings/gaps |
| **Sau ngày 90: Cải tiến liên tục** | Chu kỳ release/scheduled hoạt động ổn định | Periodic full scans, review exposure changes, tool advisories, false-negative fixtures và risk backlog | Audit trail, issue SLA, coverage/risk trend và cải tiến đã nghiệm thu |

### Các mức trưởng thành

**Mức 0 — Có công cụ:** pipeline có lệnh quét nhưng không rõ scope, status hay người quản trị.

**Mức 1 — Đo được:** biết required files/modules/operations và scanner có quét đủ không; findings được triage.

**Mức 2 — Quản trị được:** exception register có owner/expiry, gate fail-safe, DAST auth/fixture controls và report traceable.

**Mức 3 — Nâng cấp được:** version pin, positive/negative fixtures, same-source comparisons, shadow/warn/enforce và rollback.

**Mức 4 — Cải tiến được:** metrics có mẫu số, động lực giảm FP không mất TP, rà soát event-trigger, audit có kết quả và training/onboarding tích hợp.

Đây là **rubric học thuật**, không phải chứng chỉ hay maturity standard của một cơ quan. Một đội có thể trưởng thành hơn ở SAST so với DAST; nên chấm từng capability thay vì tự gán một điểm tổng tùy ý.

### Lộ trình không được trở thành “vì chưa tới ngày 90 nên bỏ qua lỗi critical”

Việc xây quy trình từng bước không trì hoãn **xử lý vấn đề thật có tác động cao**. Nếu hệ thống đang chịu một lỗ hổng nghiêm trọng hoặc scanner làm rò credential, thực hiện **incident/security response** ngay, không chờ kỳ review kế tiếp.

## 36. Những sai lầm hay gặp khi duy trì chương trình

| Sai lầm | Vì sao nguy hiểm | Cách điều chỉnh |
| --- | --- | --- |
| Dismissed trong tool = đã fix | Một finding thật có thể bị che | Giữ triage và fix verification tách nhau |
| “No alerts” từ scanner lỗi | False assurance | Gate phải validate completion/coverage |
| Suppress cả thư mục vì FP nhiều | Mất các lỗi thật khác | Thu hẹp scope; sửa rule và test negative fixtures |
| Accepted risk không có expiry | Lỗi bị bỏ quên | Owner, TTL và event-trigger review |
| Owner nghỉ việc nhưng exception vẫn active | Không ai chịu trách nhiệm | Reassign và review authority |
| Đổi exposure mà không review exception | Điều kiện chấp nhận cũ không còn | Mở REASSESSMENT trước release |
| Tự gia hạn bằng automation | Không còn kiểm soát rủi ro | Automation chỉ cảnh báo, owner phê duyệt |
| Gia hạn FP như accepted risk | Trộn verdict sai | FP theo technical evidence, risk acceptance cho TP |
| Một CWE = một issue | Gộp nhiều root causes | Mapping theo source–sink/context và human review |
| Dùng raw alert count để đo hiệu quả | Dễ “cải thiện” bằng tắt rules | Coverage + precision + validated risk |
| Không pin rule pack khi nâng CLI | Không tái hiện được delta | Pin engine/rules/images/config và manifests |
| Không review Semgrep ignore | Missing source | Log selected/skipped paths và inventory |
| CodeQL none cho Kotlin bắt buộc | Kotlin không được phân tích | Build mode phù hợp, verify DB source |
| CodeQL build xanh = source đầy đủ | Manual build có thể bỏ module | Check extraction/source archive |
| ZAP authenticated scan chỉ là trang login | Private APIs chưa được quét | Principal/status check + valid baselines |
| Dùng active ZAP trên production để debug | Rủi ro tải và side effects | Authorized staging + budgets + mocks |
| So S0 và S1 trên source/deploy khác | Delta không quy được nguyên nhân | Same-code dual-run, note NOT_COMPARABLE |
| Rule mới phát hiện bug cũ = developer vừa tạo lỗi | Gán sai lịch sử | Newly detected vs newly introduced |
| Rule mới không báo bug cũ = bug fixed | Che detection regression | Golden fixtures và source review |
| Tăng pass rate bằng xóa failed scans khỏi KPI | Che hỏng scanner | Giữ toàn bộ required runs trong mẫu số |
| Test parser canary một lần = 100% coverage | Canary không chứng minh mọi path | Inventory + analyzed files + rule coverage |
| Quên runtime/CI cost khi nâng | Quét quá chậm, bị tắt ngầm | Profiling với coverage tương đương |
| Rollback tool và xóa finding mới | Quên risk đã biết | Bảo lưu TP/triage backlog |
| Dùng report artifacts công khai | Lộ source, URL, tokens | RBAC/redaction/retention |
| PR được phép sửa gate/exceptions của chính nó | Dễ bypass policy | Separate authority và protected configs |
| Tự động cập nhật latest scanner trong prod | Không kiểm soát semantics/version | Candidate → compare → approve → enforce |
| QA chỉ đánh giá tool integration một lần | Drift tích lũy | Event triggers + periodic regression |

**Kiểm soát quan trọng nhất không phải một con số severity**, mà là biết **đã kiểm tra đúng đối tượng chưa, bằng chứng có đủ không và ai đã chấp nhận phần rủi ro còn lại**.

## 37. Checklist định kỳ cho service owner, AppSec và CI/platform

**Quản trị exceptions và findings**

- [ ] Phân biệt FP, TP, accepted risk, suppression, deferral, coverage gap và scanner failure.
- [ ] Có **canonical finding/root cause ID**, không gộp theo mỗi CWE hoặc raw alert.
- [ ] Mỗi exception có **requestor, reviewer, approver đúng quyền, owner, scope, justification và evidence**.
- [ ] Mỗi exception có **expires_on** và **event-driven re-review triggers**.
- [ ] Các records **expired, ownerless hoặc approval invalid** được xử lý theo gate policy.
- [ ] Một risk acceptance của internal service được xem lại nếu service thành public.
- [ ] Kiểm tra **compensating controls** vẫn hiệu quả; không chỉ có tên trong ticket.
- [ ] Không có **suppression toàn repo/toàn rule** trái policy chỉ để giảm alerts.
- [ ] Không dùng FP label cho module/endpoint **chưa từng được quét**.
- [ ] Khi query/fingerprint đổi, các suppressions bị tác động có review riêng.
- [ ] Exceptions không được tự động gia hạn bằng scheduled job.
- [ ] Các findings đã sửa có **code diff, regression tests và retest** đúng source/deploy.

**Cập nhật Semgrep**

- [ ] Semgrep CLI/engine version, image digest và rule pack revision được ghi.
- [ ] Scan roots, working directory, include/exclude và **.semgrepignore/.gitignore** được rà.
- [ ] Có evidence **selected/parsed/skipped**, không lấy raw findings làm scanned-file inventory.
- [ ] Rules hoạt động với ngôn ngữ/framework trong required scope.
- [ ] Custom rules có **positive/negative/holdout tests**, kiểm tra FP và FN.
- [ ] Diff-aware/PR checks không bị quảng cáo thành full scan của toàn codebase.
- [ ] Findings mới khi nâng rules được phân biệt **newly detected** với code-new.

**Cập nhật CodeQL**

- [ ] CLI/extractor/query suite/pack/library versions được pin hoặc ghi digest.
- [ ] Build mode phù hợp Java/Kotlin và các dependencies/generated sources.
- [ ] CodeQL database **thực sự chứa modules bắt buộc**, không chỉ build exit 0.
- [ ] Có extraction logs/DB source evidence cho đường code nhạy cảm.
- [ ] Query fixtures xác nhận detection cũ không biến mất âm thầm.
- [ ] SARIF/results gắn đúng commit/branch/analysis configuration.
- [ ] Không đếm duplicate/stale alerts thành newly introduced root causes.

**Cập nhật ZAP/DAST**

- [ ] ZAP core/add-on/rule versions, scan policy/context và report schema được ghi.
- [ ] Target là **staging được phê duyệt** và có egress/scope guard.
- [ ] Test identities, role/tenant, session/CSRF, fixture/state được xác minh.
- [ ] Required API operations và **valid baseline/security-tested cases** có mẫu số.
- [ ] Không coi spider/URL inventory là bằng chứng đã hoàn tất authorization testing.
- [ ] Passive/active scan được phân biệt; active profile có RPS/concurrency/time budget.
- [ ] Stop criteria gồm **out-of-scope requests, 429/5xx bất thường, login loop, side effects**.
- [ ] HTTP artifacts/redacted evidence có retention và quyền truy cập phù hợp.
- [ ] So before/after trên cùng deployment/roles/states hoặc ghi NOT_COMPARABLE.

**CI/CD và governance**

- [ ] Scanner/report/source revision đúng run ID trước khi xét risk policy.
- [ ] Missing build/scan/parsing/auth/coverage trả **INCOMPLETE**, không fail-open.
- [ ] Findings thật trong giai đoạn shadow vẫn theo risk SLA.
- [ ] Có owner/approver cho scanner changes, exception renewals và gate changes.
- [ ] Candidate scanner đã được dual-run/representative golden tests khi phù hợp.
- [ ] Có **rollback plan** và giữ findings đã phát hiện bởi version mới.
- [ ] Protected CI policy/exception register không do PR chưa tin cậy tự bypass.
- [ ] CI runner không được cấp production secrets/privileged egress không cần thiết.
- [ ] Metrics công bố mẫu số và phân biệt incomplete, unknown, accepted risk, fixed.
- [ ] Có action backlog sau mỗi review, với acceptance criteria và thời hạn.
- [ ] Báo cáo lưu dấu **R0/R1 immutable**, trạng thái approval và changes/decisions.

### Điều kiện kết thúc một kỳ rà soát

Một cuộc rà soát được xem là hữu ích khi người chủ trì có thể trả lời bằng **bằng chứng**:

1. Những ngoại lệ nào **đã hết hạn, thiếu owner hoặc đổi risk context**?
2. Những scanner/ruleset/DAST profile nào **thay đổi**, ai duyệt và đã so trên cùng đầu vào chưa?
3. Những source/roles/operations nào **chưa được kiểm thử đầy đủ**?
4. Những findings mới là **do code mới** hay **do detection/coverage mới**?
5. Những rủi ro thật nào cần **fix, mitigate, accept có hạn hoặc block release**?
6. Thay đổi nào có thể **tăng coverage, giảm FP cost hoặc giảm scan failure** trong kỳ kế?

Nếu không trả lời được một câu, không ghi cho phần đó là PASS; tạo **NEEDS_INFORMATION, INCOMPLETE hoặc action ticket** phù hợp.

## 38. Ghi nhớ và nguồn tham khảo

**Duy trì DevSecOps không phải là giữ dashboard màu xanh.** Một chương trình SAST/DAST bền vững cần **đánh giá lại ngoại lệ có thời hạn và chủ sở hữu**, nâng Semgrep/CodeQL/ZAP bằng **version pinning và dual-run có kiểm soát**, ghi bằng chứng **source/deployment/coverage**, và kiểm tra **scan completeness trước findings policy**. Ngoại lệ được duyệt **không làm lỗ hổng biến mất**; scanner ít cảnh báo hơn **không đồng nghĩa code an toàn hơn** nếu mất rule, language, role hoặc runtime state. Mỗi kỳ cải tiến phải có **số đo có mẫu số, hành động cụ thể, owner, acceptance criteria** và khả năng rollback khi phát hiện regression.

Sự khác biệt giữa **SAST** và **DAST** vẫn phải được giữ rõ: SAST lập luận trên mã và mô hình dữ liệu tĩnh; DAST quan sát ứng dụng **đang chạy** ở một bối cảnh xác thực và trạng thái cụ thể. **Semgrep**, **CodeQL** và **OWASP ZAP** hỗ trợ những góc nhìn khác nhau; không công cụ nào miễn trách nhiệm đọc evidence, xác minh root cause, sửa mã và kiểm tra lại trên đúng bản triển khai.

### Nguồn tài liệu chính thức để kiểm tra theo phiên bản

- [Semgrep — Documentation](https://semgrep.dev/docs/): configuration, CI và phân tích kết quả.
- [Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code): quy tắc chọn/bỏ qua tệp và suppression.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference): tùy chọn scan/ci và output.
- [CodeQL — Documentation](https://codeql.github.com/docs/): query language, packs, tests và dataflow.
- [GitHub — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts): alerts và review trong code scanning.
- [GitHub — CodeQL build options](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages): none, autobuild, manual và ngôn ngữ compile.
- [GitHub — CodeQL CLI manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual): quản lý database và analysis.
- [ZAP — Documentation](https://www.zaproxy.org/docs/): Proxy, Context, scanning, alerts và automation.
- [ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/): điều phối profiles và jobs.
- [ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/): scope của packaged baseline/passive scan.
- [OWASP SAMM](https://owaspsamm.org/): khung tham khảo để xây khả năng và đo chương trình bảo mật ứng dụng.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): khung yêu cầu/kiểm chứng bảo mật ứng dụng.

**Tất cả snippets, tickets, dữ liệu người dùng, ngày, kết quả tool và số liệu trong bài đều là ví dụ tổng hợp.** Không có Semgrep, CodeQL, ZAP hay môi trường đích nào được chạy khi viết tài liệu. Khi đưa vào hệ thống thật, đội phải kiểm chứng tool/version/edition, quyền quét, quy trình risk approval và retention theo chính sách tổ chức; không đưa secret, dữ liệu khách hàng hoặc payload có tác động vào môi trường chưa được cho phép.
