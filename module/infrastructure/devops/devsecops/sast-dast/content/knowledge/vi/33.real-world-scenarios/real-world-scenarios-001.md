# SAST báo nhiều lỗi nhưng nhóm không đủ khả năng kiểm chứng

## Mục tiêu và bối cảnh bài học

Sáng thứ Hai, pipeline của một nhóm phát triển Java/Spring thông báo **1.286 kết quả từ Semgrep và CodeQL** sau khi mở rộng bộ quy tắc. Nhóm chỉ có hai người có thể kiểm chứng chuyên sâu, mỗi người dành khoảng hai giờ mỗi ngày cho AppSec. Product manager yêu cầu không chậm phát hành; kỹ sư muốn “tắt bớt những rule gây nhiễu”; người quản lý bảo mật lại lo có một lỗi nghiêm trọng đang bị chôn trong hàng nghìn cảnh báo. **Làm thế nào vừa không bỏ lọt rủi ro quan trọng, vừa không đòi hỏi kiểm tra thủ công từng cảnh báo?**

Đây là một tình huống vận hành thường gặp: **khối lượng phát hiện lớn hơn năng lực xác minh**. Giải pháp không phải gọi mọi kết quả là lỗ hổng đã xác nhận, cũng không phải đồng loạt đánh dấu *false positive* để CI xanh. Cần tạo **hệ thống phân luồng có bằng chứng, đo lường được mức bao phủ và năng lực xử lý, có hàng đợi theo rủi ro, vòng xác minh và trách nhiệm đối với phần chưa được kiểm tra**.

Bài thuộc chương **Tình huống thực tế**, module **DEVSECOPS_SAST_DAST**. Theo mô tả module, người học cần **phân biệt SAST và DAST, kiểm chứng lỗ hổng bằng Semgrep, CodeQL, OWASP ZAP và tích hợp kiểm tra vào CI/CD**. Trọng tâm là **thiết kế cách ứng phó khi kết quả SAST vượt quá khả năng triage**: khi nào cần phân tích source, khi nào cần test/staging DAST, khi nào được phép đưa cảnh báo vào backlog và khi nào release phải dừng.

Sau bài, người học có thể:

1. Phân biệt **raw alert, canonical case, true positive (TP), false positive (FP), unknown, chưa được đánh giá** và **accepted risk**.
2. Giữ **toàn vẹn kết quả quét** khi bộ quy tắc nâng cấp hoặc CI upload lỗi, tránh biến lỗi scanner thành “0 vấn đề”.
3. Loại trùng, nhóm theo **root cause/source–sink**, ưu tiên dựa vào **tác động, exposure, đường khai thác, độ tin cậy và bằng chứng**.
4. Tính **năng lực triage, backlog burn-down, arrival rate, WIP limit và SLA** bằng số liệu có mẫu số đúng.
5. Chọn **review sâu nhóm nguy cơ cao, lấy mẫu phân tầng nhóm còn lại, escalation khi chưa đủ chứng cứ**.
6. Kết hợp **Semgrep, CodeQL** để xem source/data flow, **ZAP và integration tests** trên staging được phép khi runtime evidence cần thiết.
7. Xây **CI quality gate, security gate và waiver** mà không buộc mọi legacy unknown phải chặn mọi PR, cũng không bỏ qua confirmed critical issues.
8. Viết báo cáo **đã kiểm chứng gì, chưa kiểm chứng gì, rủi ro tồn đọng, owner, deadline và mức tin cậy**.

> **An toàn và giới hạn:** Tên dịch vụ, nguồn mã, kết quả, tickets, thời lượng và con số là **ví dụ tổng hợp**. Chỉ kiểm thử repositories, test accounts và staging targets được cho phép; không scan bên thứ ba, không lấy dữ liệu người dùng thật, không tự bật ZAP active ngoài Rules of Engagement (ROE). Code/config là **minh họa**, cần kiểm tra theo engine, plan, version và CI host thực tế. Không thực thi scanner hoặc chạy vòng STEP 6 QA trong nhiệm vụ viết bài này.

## 1. Nhận diện vấn đề: 1.286 alerts không đồng nghĩa 1.286 lỗ hổng

### 1.1. Những khái niệm dễ nhầm

| Thuật ngữ | Nghĩa thực tế | Sai lầm |
| --- | --- | --- |
| **Raw observation** | Detector báo match trên path/location tại một run | Đếm như confirmed vulnerability |
| **Canonical case** | Nhóm observations có thể chung root cause | Gộp mọi cảnh báo cùng CWE |
| **Candidate** | Giả thuyết cần kiểm chứng | Tự xem là TP hoặc FP |
| **Confirmed TP** | Có bằng chứng rằng trường hợp là lỗi thật trong scope | Tự khẳng định exploitable từ Internet |
| **Reviewed FP** | Có bằng chứng rule không đại diện lỗ hổng thật | Dùng FP làm nhãn đóng deadline |
| **Unknown** | Chưa có đủ evidence hoặc reviewer | Tự tính là clean |
| **Not evaluated** | Phần bắt buộc chưa được scanner đánh giá hợp lệ | Gọi là true negative |

**Accepted risk** là quyết định chấp nhận rủi ro của một lỗi thật có phê duyệt, **không làm lỗi thành FP**. Scanner không evaluate được module cũng không phải bằng chứng module an toàn.

### 1.2. Vì sao alert count bùng nổ?

- Bật thêm Semgrep rules hoặc nâng CodeQL query suite.
- Taint/source/sink models được mở rộng.
- Từ changed-file scan chuyển sang full-repo scan.
- Trước đó CodeQL bỏ sót module, nay extract đầy đủ.
- Một unsafe helper được gọi ở hàng trăm call sites.
- Line number/fingerprint đổi nên ticket cũ bị đếm mới.
- Hai tools phát hiện cùng source→sink và nhiều PRs lặp lại.
- Generated/vendor source được đưa vào scope.
- CI collector ghi lại multiple retries của cùng commit.
- Parser hoặc upload errors khiến hai kỳ so sánh không tương đương.

Không mặc định tăng alerts là lỗi detector: **lỗ hổng cũ có thể vừa được phát hiện lần đầu**. Cũng không mặc định giảm alerts là tốt: query không load hoặc ignore rules có thể che rủi ro.

### 1.3. Những câu hỏi đầu tiên

1. Kết quả thuộc **source SHA, tool version, rule/query revision** nào?
2. **Planned vs actual files/modules/languages** đã được phân tích đầy đủ?
3. Có **scanner error/timeout/skip/upload failure**?
4. Sau normalize, bao nhiêu **canonical root causes**?
5. Bao nhiêu alert là **new on changed code**, bao nhiêu legacy?
6. Có **auth/payment/tenant/PII/secret/shared trust boundary** nào?
7. Ai là owner, triage deadline, escalation và release decision?

Nếu các câu 1–3 chưa trả lời được, đừng khẳng định security verdict chỉ từ raw alert count.

### 1.4. Sơ đồ ứng phó

~~~mermaid
flowchart TD
    A["1.286 SAST observations"] --> B["Validate execution, scope, provenance"]
    B --> C{"Assessment valid?"}
    C -->|Không| D["QUALITY_GAP: fix/re-run, retain credible findings"]
    C -->|Có| E["Normalize and deduplicate cases"]
    E --> F["Risk queue: impact, exposure, evidence, changes"]
    F --> G{"Urgent impact/exploit signal?"}
    G -->|Có| H["Immediate reviewer and security escalation"]
    G -->|Không| I["Managed queue, sampling, due dates"]
    H --> J["Source review and approved regression"]
    I --> J
    J --> K{"Technical verdict"}
    K -->|TP| L["Remediate / approved acceptance / verify"]
    K -->|FP| M["Evidence-backed close + tune rule"]
    K -->|Unknown| N["Keep explicit unverified risk"]
    D --> O["Quality and security release decision"]
    L --> O
    M --> O
    N --> O
~~~

Không phải mọi finding cần ZAP. **DAST là lựa chọn bổ sung khi runtime behavior thực sự cần kiểm và ROE cho phép**.

## 2. Tách lỗ hổng ứng dụng khỏi lỗi quá trình đánh giá

### 2.1. Tool failure không đồng nghĩa không có lỗ hổng

CodeQL xuất SARIF có `results: []` nhưng không extract module `payments`: đây là **scan coverage failure**. Ngược lại, CodeQL có thể phát hiện TP ở module `api` dù `payments` chưa được evaluate. Giữ **finding thật** và **coverage gap** cùng lúc.

| Tình huống | Assessment | Finding |
| --- | --- | --- |
| Semgrep rules/files đầy đủ, có 20 matches | Valid scope | 20 candidates |
| Semgrep parse fail 40/200 files | Partial | Giữ candidates, missing coverage |
| CodeQL thiếu critical module | Incomplete full | Giữ findings đã thấy |
| Local CodeQL analysis valid, upload SARIF 403 | Analysis valid, delivery failed | Findings vẫn tồn tại |
| ZAP chỉ vào login | Protected DAST incomplete | Không tuyên bố API clean |
| Confirmed SQLi fixed và retested | Valid targeted regression | FIXED_VERIFIED có thể phù hợp |

### 2.2. Evidence contract

~~~yaml
# Assessment schema nội bộ, không phải native scanner config.
assessment:
  id: "ASSESS-2026-117"
  service: "payment-api"
  source_sha: "synthetic-revision"
  artifact_digest: "synthetic-image-digest"
  tool: "codeql"
  engine_version: "reviewed-version"
  query_revision: "approved-suite-R7"
  planned_modules: ["api", "domain", "payments"]
  evaluated_modules: ["api", "domain", "payments"]
  execution: "COMPLETED"
  diagnostics: "NO_REQUIRED_QUERY_FAILURES"
  report_integrity: "VALID_SARIF"
  report_upload: "COMPLETED"
  assessment_quality: "COMPLETE_FOR_PLANNED_SCOPE"
  raw_alerts: 130
  canonical_cases: "TO_BE_NORMALIZED"
  reviewer_status: "PENDING"
~~~

Những trường này phải được xác nhận từ logs, diagnostics và provenance; **không hard-code theo màu xanh CI**. Không đưa credentials/PII thô vào artifact công khai.

### 2.3. Một mẫu false pass trong CI

~~~text
Scanner rule pack download failed
Wrapper ignored exit code
Normalizer wrote empty [] report
Security gate counted 0 issues -> ALLOW
~~~

Hoặc:

~~~text
Required CodeQL modules: api, domain, payments
Observed extraction: api only
SARIF upload accepted
Dashboard: 0 critical alerts
~~~

Hai trường hợp này không thỏa full assessment. **Execution, coverage/report validity, findings và release decision** cần là bốn kết quả tách biệt.

### 2.4. Hai gate, hai owner

- **Assessment quality gate:** platform/scanner owner chịu trách nhiệm source/rules/query, extraction, completion và report integrity.
- **Security gate:** AppSec/service owner/risk approver chịu trách nhiệm confirmed issues, urgent unknowns, waivers và phát hành.

Một job có thể vừa thiếu coverage vừa thấy confirmed critical vulnerability. Report phải giữ **tất cả lý do**, không return sớm khiến mất một vấn đề.

### 2.5. Trạng thái case registry

~~~text
NEW_RAW
DEDUPED_PENDING_TRIAGE
NEEDS_INVESTIGATION
IN_REVIEW
CONFIRMED_OPEN
FALSE_POSITIVE_REVIEWED
FIX_PENDING_VERIFICATION
FIXED_VERIFIED
ACCEPTED_RISK_WITH_EXPIRY
SUPPRESSED_WITH_EVIDENCE
NOT_EVALUATED_OR_QUALITY_GAP
~~~

Đây là taxonomy minh họa, không phải trạng thái bắt buộc của Semgrep/CodeQL. **Unknown không tự thành FP vì đã cũ**.

## 3. Vai trò khác nhau của SAST, DAST và các phép thử khác

### 3.1. Semgrep/CodeQL trả lời câu hỏi về source

Semgrep hữu ích cho **pattern và một số data-flow/taint checks tùy rules/engine**, CodeQL phân tích **code database/query/data flow** với khả năng phụ thuộc build/extraction. Cả hai giúp xác định source untrusted input, SQL/OS/file/template sinks, security guards, sanitizers, call paths và vị trí cần sửa.

Một static match **chưa tự chứng minh exploitability**: source có thể không reachable từ untrusted callers, guard nằm ngoài model hoặc code đang chết. Cần xem business policy và ngữ cảnh.

### 3.2. ZAP quan sát runtime, không phải bước bắt buộc cho mọi alert

OWASP ZAP có thể quan sát HTTP headers/cookies/responses, các routes được truy cập và một số runtime security signals trên **authorized staging**. Tuy nhiên ZAP không tự chứng minh mọi data flow, và spider không tự kiểm thử toàn bộ authorization logic. Authenticated ZAP job hết session có thể chỉ thấy login mà được đếm nhầm API clean.

### 3.3. Chọn phép kiểm phù hợp

| Candidate | Source review | Runtime verification khi cần | An toàn |
| --- | --- | --- | --- |
| Unsafe SQL construction | Input→sink, parameter binding | Integration fixture hoặc approved staging | Không thử với production data |
| Hardcoded secret-looking value | Nguồn, usage, exposure, token format | Không tự thử credential thật | Active secret xử lý theo incident |
| Missing authorization guard | User/object/tenant policy | A/B owned fixture integration tests | 403 WAF khác app AuthZ |
| XSS sink | Source/encoding/context | Controlled browser/staging | Không nhúng payload người dùng thật |
| Dependency advisory | Applicability, affected version/reachability | Targeted check có phép nếu cần | Advisory không tự chứng minh exploitability |
| Cookie/header config | Source/edge config | ZAP passive on correct staging | Đúng target and role |
| Weak random source | Token use và entropy contract | Isolated generator tests | Không thu session tokens thật |
| CI secret exposure | Workflow trust boundary | Fake secrets/test pipeline | Không log production secrets |

### 3.4. Kết hợp evidence

~~~mermaid
flowchart LR
    A["Semgrep candidate"] --> C["Source review and rule intent"]
    B["CodeQL source/sink trace"] --> C
    C --> D{"What remains uncertain?"}
    D -->|Framework guard| E["Unit/integration fixture"]
    D -->|Cookie/header| F["Approved staging ZAP passive"]
    D -->|AuthZ behavior| G["Owned A/B fixtures and handler assertion"]
    D -->|Already sufficient| H["Document technical verdict"]
    E --> H
    F --> H
    G --> H
~~~

**Không gửi mọi SAST candidate vào ZAP active scan.** Source review cùng unit tests thường chính xác, nhanh và an toàn hơn cho nhiều trường hợp.

## 4. 24–48 giờ đầu: kiểm soát tình hình trước khi sửa rules

### 4.1. Đóng băng evidence

Lưu vào kho có ACL:

- Repository, branch, source commit và build ID.
- Semgrep/CodeQL engine và rule/query revision.
- Raw JSON/SARIF reports cùng tool diagnostics.
- Actual vs expected files/modules/languages và scan modes.
- Raw count, normalized candidates, extraction/parse/upload gaps.
- Trigger: nâng ruleset, thay exclusions, mở rộng source hay code churn.
- Người phụ trách AppSec, service team, security approver và review capacity.

Nếu tắt rules hoặc thay severity ngay, có thể mất baseline để giải thích vì sao findings đã biến mất. **Ghi nhận hiện trạng trước, rồi mới chỉnh detector theo quy trình phê duyệt**.

### 4.2. Health checks trước khi triage

~~~text
[ ] Correct source SHA and CI run
[ ] Required languages/modules/files evaluated
[ ] Semgrep rules / CodeQL queries all loaded and executed
[ ] No unreported parser, extraction, query errors
[ ] Report integrity/schema and current-run identity valid
[ ] Normalizer does not drop results or invent empties
[ ] No duplicate retry/branch alerts counted as new
[ ] Required CI jobs not skipped or ignored
~~~

Nếu scanner invalid, **giữ findings thấy được** và tạo issue sửa coverage/quality. Không gộp scanner failure thành “0 vulnerabilities”.

### 4.3. First-pass high-risk signals

Ưu tiên:

- New changed-code findings trong release candidate.
- Authentication, authorization, session/token, tenant, admin, payment, PII.
- Untrusted input có plausible source→high-impact sink.
- Public endpoints, shared security libraries và cross-trust boundaries.
- Regression của confirmed vulnerability từng được fix.
- Affected exploited advisory có xác minh component applicability.
- Critical modules không được đánh giá do tool failure.
- Các cases có thể nhanh chóng xác minh với known positive fixtures.

Đây là **tín hiệu cần review**, chưa là confirmed TP. Severity label do scanner phát sinh có thể không phản ánh business impact của service.

### 4.4. Queue minh họa

| Queue | Đặc trưng | Cách xử lý |
| --- | --- | --- |
| **Q0 – Urgent** | High-impact plausible path, incident, regression | Review ngay bởi người có kinh nghiệm |
| **Q1 – High** | New critical flow, public/auth/payment/tenant | Có owner, SLA sớm, escalation |
| **Q2 – Standard** | Moderate risk, đầy đủ context | Batching và team routing |
| **Q3 – Low/legacy** | Lower urgency, stable code, weak evidence | Managed backlog, stratified sampling |
| **QX – Quality gap** | Scanner incomplete, wrong SHA, missing report | Tool owner sửa/rerun; không security clean |

Q3 **không phải reviewed false positive**. QX không làm mất TP đã phát hiện từ phần source được quét hợp lệ.

### 4.5. CI trong giai đoạn backlog lớn

Chính sách cần phân biệt:

- **Block** confirmed blocking issue hoặc required scan quality failure.
- **Review required** high-impact new candidates chưa được reviewer xác nhận.
- Legacy unknowns không nhất thiết block mọi PR nếu có approved baseline, owner/due dates và release policy phù hợp.
- **Không allow ngầm** khi tool bị skipped, waivers expired hay collector lỗi.
- Chấp nhận rủi ro/assessment waiver chỉ khi có approver, controls, scope, expiry và audit.

Không biến 1.286 raw observations thành 1.286 mandatory blocking errors, cũng không tự đổi chúng thành FP để phát hành.

### 4.6. Phân vai trong cuộc họp điều phối ngắn

~~~text
AppSec lead: quality and urgent-risk overview
Tool owner: extraction, normalizer and rule pack issues
Service owner: impact, reachability, source/business controls
Risk approver: release blocks and authorized exceptions
Reviewers: prioritized canonical cases, evidence and triage
~~~

Hạn chế họp kéo dài: mỗi Q0 phải có reviewer cụ thể. Một người không thể đồng thời nghiên cứu sâu tất cả 1.286 observations.

## 5. Chuẩn hóa và loại trùng trước khi giao việc

### 5.1. Các tầng trùng lặp

1. Một detector observation lặp do retry.
2. Cùng finding ở nhiều PRs/branches.
3. Semgrep và CodeQL báo chung một root cause.
4. Một unsafe helper được gọi từ nhiều call sites.
5. Cùng CWE nhưng các sinks khác nhau: **không tự gộp**.

Raw reports phải được giữ cùng mapping từ canonical case về observations, không xóa lịch sử affected revisions.

### 5.2. Canonical case record

~~~yaml
# Internal case schema, not a scanner native output.
case:
  id: "APPSEC-CASE-042"
  service: "checkout-api"
  owner: "checkout-team"
  component: "payment-repository"
  class: "potential-sql-injection"
  semantic_identity:
    root_cause: "unsafe-sql-builder"
    source_kind: "http-request-field"
    sink_kind: "sql-execute"
    path_context: "order-search"
  observations:
    - {tool: "semgrep", rule: "sql-flow-example", run: "SG-101"}
    - {tool: "codeql", rule: "sql-query-example", run: "QL-102"}
  affected_revisions: ["commit-A", "commit-B"]
  technical_verdict: "NEEDS_INVESTIGATION"
  risk_queue: "Q1"
  reviewer_due: "example-SLA"
  evidence_ref: "restricted/APPSEC-CASE-042"
~~~

Giữ original rule IDs, severities, locations và tool messages. Canonical identity là **quyết định có bằng chứng**, không chỉ dựa tên rule.

### 5.3. Những tín hiệu match khác nhau

| Tín hiệu | Độ tin cậy | Giới hạn |
| --- | --- | --- |
| Same fingerprint + same source | Thường cao | Fingerprint đổi theo version |
| Same source→sink semantic path | Cao sau review | Models có thể đổi |
| Same unsafe shared helper | Có thể một root cause | Caller guards khác nhau |
| Same file/sink symbol | Khá mạnh | Source moved/renamed |
| Same CWE và severity | Thấp | Nhiều issues cùng CWE |
| Same line number | Thấp | Refactor dịch dòng |
| Same message text | Thấp | Một rule có thể báo nhiều locations |

**False merge có thể che một vulnerability khác**. Nếu chưa chắc, giữ hai cases và đánh `POSSIBLE_DUPLICATE` cho reviewer.

### 5.4. Ví dụ loại trùng

~~~text
Raw detector observations:              1,286
Repeated retry/PR observations:           -236
Cross-branch duplicate observations:      -210
Cross-tool overlapping root causes:       -120
Remaining canonical candidates:            720
~~~

Số học: `1286−236−210−120=720`. Đây là các nhóm **không chồng lấn** trong ví dụ; khi triển khai thật phải đảm bảo không trừ hai lần. **720 vẫn là unverified candidates**, không phải confirmed bugs.

### 5.5. Retain first/last seen và affected releases

Một root cause xuất hiện ở 20 commits không phải 20 vulnerabilities, nhưng cần ghi **first observed, last observed, affected releases, fix attempts, query revision, reopened status**. Đừng close finding chỉ vì scanner rule đổi hoặc critical module bị excluded.

### 5.6. Root-cause fix và call sites

Nếu 100 alerts do một unsafe SQL wrapper, hãy kiểm tra wrapper và caller trust boundaries, sửa đúng vị trí, thêm regression fixtures ở callers có rủi ro, rerun full intended scope. Không tự coi **mọi caller** đã an toàn nếu một caller còn bypass wrapper hoặc có logic authorization khác.

## 6. Ưu tiên theo nhiều chiều, không chỉ theo độ nghiêm trọng scanner

### 6.1. Bảy tín hiệu cần xem

| Chiều | Câu hỏi kiểm chứng |
| --- | --- |
| **Impact** | Liên quan payment, authentication, PII, integrity, admin privileges? |
| **Exposure** | Public API, partner edge, internal privileged, offline task? |
| **Reachability** | Untrusted input có thể tới sink qua guard không? |
| **Confidence** | Evidence và detector model đáng tin cậy đến đâu? |
| **Changed-code relevance** | Mới trong release, shared library, legacy hay regression? |
| **Exploit/advisory signals** | Có liên quan và đã xác minh affected component? |
| **Urgency** | Incident, release gate, mandatory SLA, critical unknown? |

**Confidence thấp không có nghĩa risk thấp.** Một candidate còn thiếu bằng chứng trong shared auth flow có thể là Q0 vì hậu quả nếu đúng là quá lớn.

### 6.2. Heuristic scoring chỉ dùng xếp hàng

Ví dụ nội bộ:

\[
S_{\mathrm{queue}} = 3I+2E+2R+C+N,
\]

trong đó `I` = impact (1–4), `E` = exposure (1–4), `R` = reachability estimate (1–4), `C` = confidence (1–4), `N` = changed-code/release bonus (0–3). Đây **không phải CVSS, EPSS hay xác suất khai thác**. Một số dimensions missing phải được đánh dấu **UNKNOWN/review**, không tự điền 1 để giảm điểm.

Có thể **override Q0** khi affected exploited advisory, confirmed critical regression hoặc incident signal đã được xác minh. Scoring phải có rationale/owner và versioned policy để audit.

### 6.3. Ví dụ sắp hàng

| Candidate | Raw severity | Context | Queue ví dụ |
| --- | --- | --- | --- |
| SQL concatenation ở public checkout API | High | Untrusted field to SQL sink | Q0/Q1 |
| Secret-looking literal `test123` trong unit fixture | High | Có thể chỉ là dummy string | Q3 để quick-review |
| Missing tenant guard ở shared service | Medium | Cross-tenant data possible | **Q0** |
| Missing low-impact response header ở docs | Low | Static, limited data | Q3 |
| Token signing misuse | Medium | Auth trust core | Q0/Q1 |
| CodeQL thiếu `payments` module | N/A | Critical source chưa đánh giá | **QX urgent** |

Queue là **mức ưu tiên review**, không phải technical verdict TP hoặc quyết định release cuối.

### 6.4. CVSS, EPSS và CWE không dùng thay triage

**CWE** mô tả loại weakness, không xác nhận finding. **CVSS** là khung đánh giá mức nghiêm trọng một vulnerability được mô tả, không tự chấm đúng cho mọi raw SAST match. **EPSS** dùng cho CVEs trong phạm vi mô hình dự báo, không thể tự áp cho một private source-code alert chưa có CVE. Khi advisory ảnh hưởng dependency, phải xác minh **version, component, deployment, applicability**, không tự chạy ZAP active production.

### 6.5. New code vs legacy backlog

Một chính sách cân bằng:

- New critical changed-code cases phải review/gate theo policy.
- Legacy cases có baseline, owner, due dates và risk-based burn-down.
- Legacy critical confirmed không được miễn vì “đã có từ lâu”.
- Shared helper change có thể làm legacy case thành relevant changed-code.
- Accepted-risk legacy vẫn cần expiry và periodic re-review.

**Legacy là cách quản trị thời điểm phát hiện, không phải giấy miễn trừ**.

### 6.6. Không dùng thời gian review làm lý do bỏ các case khó

Case A có thể xác minh trong 10 phút; case B cần vài giờ xem framework custom. Có thể chọn A trước để giảm queue, nhưng case B critical phải có **escalation, reviewer có kỹ năng và due date**; không để starvation vì khó.

## 7. Tính năng lực xác minh và backlog burn-down

### 7.1. Capacity có overhead

Giả sử **2 reviewers × 2 giờ/ngày × 5 ngày = 20 giờ/tuần** cho AppSec. Các giờ này gồm đọc source, de-dup review, xác minh, phối hợp service team, viết evidence, triage FP, retest và interruptions. Nên đo time-per-case distribution **theo rule family và tier**, không chỉ dùng một số trung bình.

### 7.2. Theoretical và effective throughput

Nếu **30 phút/canonical case**, theoretical throughput:

\[
\frac{20\times60}{30}=40\ \text{cases/tuần}.
\]

Nếu 25% thời gian dành cho coordination, training, incidents, effective reviewing time:

\[
20\times0{,}75=15\ \text{giờ/tuần};
\qquad
\frac{15\times60}{30}=30\ \text{cases/tuần}.
\]

Đây là **giả định planning**, không phải cam kết. Những cases deep data-flow có thời lượng dài hơn nhiều và không thể đánh giá bằng 30 phút máy móc.

### 7.3. Phương trình backlog

Đặt `B_t` = số canonical candidates chưa triage ở đầu tuần; `λ_t` = new candidates/tuần; `μ_t` = cases triage hoàn tất/tuần:

\[
B_{t+1}=\max(0,B_t+\lambda_t-\mu_t).
\]

Với `B_0=720`, `λ=45`, `μ=30`:

\[
\Delta B = 45-30=+15\ \text{cases/tuần}.
\]

**Backlog vẫn tăng dù reviewers làm hết sức**. Không thể giải quyết chỉ bằng việc yêu cầu làm thêm giờ hoặc sắp xếp đẹp trên dashboard.

### 7.4. Kịch bản giảm arrival và tăng throughput

Sau verified dedup/rule tuning và review phân tán cho service owners: `λ=20`, `μ=40`:

\[
\Delta B=20-40=-20\ \text{cases/tuần}.
\]

Nếu backlog 720 và rates giữ ổn định:

\[
T\approx 720/20 = 36\ \text{tuần}.
\]

**36 tuần không là SLA**, chỉ là mô phỏng trung bình. Q0/Q1 không được chờ cùng hàng với low-risk 36 tuần; cần lane ưu tiên và deadline riêng.

### 7.5. Đóng ticket khác giảm vulnerabilities

Giả sử 40 cases triage completion trong tuần:

~~~text
22 reviewed FP
8 confirmed vulnerabilities (still open)
6 duplicate cases merged
4 remediation fixes verified
~~~

Đây là **40 workflow completions**, chỉ 4 có evidence fix verified. Đừng ghi “40 vulnerabilities fixed” hoặc coi 22 FP là 22 code fixes.

### 7.6. WIP, aging và escalation

- Q0: immediate expert review; security decision owner, incident escalation khi cần.
- Q1: limited WIP, clear due date, daily overdue notification.
- Q2: batching theo rule family/component để giảm context switch.
- Q3: sampling, periodic reassessment, no infinite deferral.
- Cases thiếu owner/context: assignment/escalation thay vì nằm `IN_REVIEW` vĩnh viễn.
- Tool-quality gaps: platform owner riêng, deadline không tự reset.

Backlog đủ nhỏ về lâu dài đòi hỏi arrival rate **ít hơn throughput hiệu quả**, hoặc tăng reviewers/automation có kiểm soát và giảm false alerts mà không mất TP.

### 7.7. Little's Law với điều kiện ổn định

\[
L=\lambda W.
\]

`L` là số cases trung bình trong hệ thống, `λ` là throughput/arrival rate ổn định, `W` là thời gian lưu trung bình. Không dùng công thức để hứa thời gian xử lý nếu `λ>μ` hoặc backlog đang biến động mạnh. Dashboard cần P90/P95 age và Q0/Q1 overdue, không chỉ average.

### 7.8. Đừng tối ưu KPI đóng ticket theo số lượng

Target “100 tickets/ngày” có thể thúc đẩy:

- Đánh FP không có evidence.
- Merge hai root causes khác nhau.
- Suppress cả thư mục critical.
- Bỏ những cases đòi kỹ năng chuyên sâu.

Đo kèm **confirmed TP retained, wrong-dismiss/reopen rate, unknown aging, time-to-verified-fix, quality audit sampling**. Tăng productivity không được che false-negative risk.

## 8. Tạo luồng triage ba mức độ sâu

### 8.1. Level 0 — máy chuẩn hóa, không tự kết luận FP

Automation có thể:

- Parse Semgrep JSON và CodeQL SARIF có kiểm tra schema.
- Xác minh source SHA, actual file/query scope và rule revision.
- Map owner, category, affected component, known critical paths.
- Link repeated observations/canonical case IDs.
- Gắn change category, new-on-PR vs legacy.
- Gắn prior-reviewed dispositions **chỉ khi same-semantic evidence còn hợp lệ**.
- Tạo Q0/Q1/Q2/Q3/QX và reason codes.

Không tự `CONFIRMED_FP` chỉ vì confidence score thấp; không tự đọc raw token/credentials vào public tracker.

### 8.2. Level 1 — quick source review

Reviewer trả lời:

1. Rule phát hiện pattern/path nào?
2. Có untrusted source, sensitive sink, guarded path không?
3. Code có reachable theo framework hiện tại?
4. Nhóm này thuộc cùng root cause hay separate issue?
5. Có expected security behavior/fixture làm ground truth?
6. Có thể kết luận TP/FP với evidence sẵn không?
7. Nếu chưa, cần thêm test/source context gì?

Mục đích là phân loại nhanh **các trường hợp rõ** và đẩy các câu khó sang Level 2, không phải quyết định trong 2 phút cho mọi finding.

### 8.3. Level 2 — điều tra sâu có trọng tâm

Phù hợp cho Q0/Q1, source→sink không rõ, auth/tenant logic, complex deserialization, custom sanitizer:

- Xem call graph / CodeQL path và actual app constraints.
- Dùng integration test fixtures hoặc policy unit tests.
- Có thể dựng isolated staging với known accounts/objects.
- Nếu có giá trị, dùng ZAP passive/authorized API tests theo ROE.
- Nhờ component owner xác nhận domain invariants.
- Lập reviewer verdict, evidence, confidence và remediation plan.

Không tự tạo truy vấn tấn công lên người dùng khác hay bypass rate limit để “chứng minh” một candidate.

### 8.4. Lý do chuyển cấp

| Khi nào | Từ | Đến |
| --- | --- | --- |
| Obvious test fixture string với evidence | Level 1 | Reviewed FP |
| Unclear SQL taint across helper | Level 1 | Level 2 |
| Public auth guard missing | Level 0/1 | Q0/Level 2 |
| Source file excluded unexpectedly | Level 0 | QX platform fix |
| Known true vulnerability fixed | Level 1/2 | Targeted retest |
| Reviewer không đủ domain knowledge | Level 1 | Service/security specialist |
| Same root cause alerts across modules | Level 0 | Dedup review, grouped remediation |

### 8.5. Không giới hạn bởi những nhãn đơn giản

Một cảnh báo có thể vừa **candidate high impact** vừa **assessment partially invalid**. Nên giữ **risk queue**, **technical verdict**, **assessment quality**, **workflow state** là các trục độc lập.

### 8.6. Quyền quyết định

| Vai trò | Có thể làm gì? | Không nên tự làm gì? |
| --- | --- | --- |
| Detection engineer | Tune rules, fixtures, quality diagnostics | Tự auto-accept critical risks |
| Service owner | Xem business reachability, viết fix/regression | Tự disable required independent gate |
| AppSec reviewer | Technical TP/FP/Unknown verdict có evidence | Tự sửa policy compliance không review |
| Risk approver | Risk acceptance theo scope/expiry | Biến unknown thành FP mà không kiểm chứng |
| CI platform owner | Sửa scanner extraction/report/upload | Đánh code clean khi scan failure |
| Incident response | Escalation/containment when warranted | Test production ngoài quyền/ROE |

**Separation of duties** làm tăng độ tin cậy của triage khi áp lực phát hành cao.

## 9. Xác minh từng finding

### 9.1. Ví dụ Java trong isolated fixture

~~~java
// Unsafe query construction for an owned test fixture only.
public List<Order> findOrders(String customerFilter) throws SQLException {
    String sql = "SELECT id FROM orders WHERE customer_name = '"
        + customerFilter + "'";
    try (Statement stmt = connection.createStatement();
         ResultSet rs = stmt.executeQuery(sql)) {
        return mapOrders(rs);
    }
}
~~~

Nếu `customerFilter` được lấy từ request của người dùng và thực sự đi đến SQL execute, đây là candidate cần kiểm chứng. Reviewer phải xem **controller→service→repository**, validation, reachable path và authorization context; regex match chưa tự chứng minh exploitable từ Internet.

### 9.2. Những câu hỏi xác minh

| Câu hỏi | Bằng chứng |
| --- | --- |
| Input có untrusted source? | Controller request binding/DTO path |
| Validation/sanitizer ở đâu? | Guard implementation và exact contract |
| Path tới SQL execute? | Call graph/CodeQL source→sink trace |
| Dữ liệu có nhạy cảm? | Business owner và tenant/access scope |
| Có fixture kiểm chứng? | Owned synthetic database và known inputs |
| Có lỗ hổng AuthZ độc lập? | Principal/object/tenant policy |
| Fix site ở đâu? | Query builder/repository |

Không lấy dữ liệu khách hàng thật hoặc thử SQL payload trên production. Source review và isolated integration test thường đủ xác nhận unsafe construction; exploitability/impact cần ngữ cảnh riêng.

### 9.3. Một cách sửa an toàn hơn

~~~java
// Example parameter binding in a simple equality query.
public List<Order> findOrders(String customerFilter) throws SQLException {
    String sql = "SELECT id FROM orders WHERE customer_name = ?";
    try (PreparedStatement stmt = connection.prepareStatement(sql)) {
        stmt.setString(1, customerFilter);
        try (ResultSet rs = stmt.executeQuery()) {
            return mapOrders(rs);
        }
    }
}
~~~

Query parameterization giúp tránh một class SQL injection; **không tự bảo đảm object/tenant authorization**. Vẫn cần regression cho business security assertions.

### 9.4. Khi nào đánh TP/FP/Unknown?

- **TP**: reviewer có evidence rằng untrusted source thực đến unsafe sink trên reachable path và vi phạm security contract.
- **FP**: reviewer chứng minh input trusted constant, guard/sanitizer đúng nghĩa hoặc code không reachable trong scope đã xét.
- **Unknown**: thiếu entry-point/guard/actual-deployment evidence, service owner chưa phản hồi hoặc extraction thiếu.
- **Quality gap**: module/query chưa được đánh giá; giữ riêng technical candidates đã thấy.

Không đánh FP vì “test thường không lỗi” và không khẳng định exploitability chắc chắn chỉ từ source path.

### 9.5. Fix verification là một assessment riêng

1. Lưu affected SHA, source→sink, technical verdict.
2. Developer sửa root cause và thêm regression fixture.
3. Rerun relevant Semgrep/CodeQL trên fix SHA.
4. Kiểm tra rule/query vẫn loaded và file/module được scan.
5. Với runtime behavior, verify correct staging artifact nếu policy cần.
6. Reviewer ghi `FIXED_VERIFIED` với evidence, không chỉ biến mất khỏi dashboard.

Nếu finding không còn vì query bị disable hoặc module bị exclude, cần `VERIFICATION_INVALID` chứ không `FIXED_VERIFIED`.

### 9.6. Tránh phóng đại PoC

Phép thử tốt nhất là **phép kiểm nhỏ nhất xác minh được giả thuyết**. Với SQL construction, source and deterministic fixture có thể đủ; không cần tấn công ứng dụng public. Domain owner hỗ trợ input/authorization contract thường tiết kiệm hơn việc chạy blind active DAST.

## 10. Semgrep: giảm nhiễu có kiểm chứng thay vì tắt rule

### 10.1. Dữ liệu để hỗ trợ triage

Semgrep có thể cung cấp rule ID, severity, file/location, message và metadata/taint traces **tùy engine, version và configuration**. Có thể group results theo rule family, owner, changed source files, source/sink contexts. Nhưng **severity chưa là technical verdict**, và pattern đúng trên fixture không tự đúng ở framework khác.

### 10.2. Rule heuristic có thể sinh nhiều candidates

~~~yaml
# Illustrative Semgrep-like rule; validate in pinned environment.
rules:
  - id: example-java-dynamic-sql
    languages: [java]
    severity: WARNING
    message: "Review dynamic SQL construction and trust boundary."
    patterns:
      - pattern: $STMT.executeQuery($QUERY)
      - pattern-inside: |
          ...
          Statement $STMT = $CONN.createStatement();
          ...
~~~

Mẫu trên **không biết đầy đủ untrusted source hoặc guard/sanitizer**, chỉ tìm cú pháp. Không bật làm mandatory security gate trước khi kiểm tra positive/negative fixtures và supported syntax.

### 10.3. Positive/negative test matrix

| Fixture | Ground truth | Expected |
| --- | --- | --- |
| User input nối trực tiếp vào SQL | Vulnerable | TP detect |
| Untrusted input qua helper chain | Vulnerable | Detect nếu engine/rule hỗ trợ |
| Prepared statement bind parameters | Safe cho SQLi class này | Không báo |
| SQL constant không có untrusted input | Safe | Không báo |
| Allowlisted column identifier | Context-dependent | Reviewer verify |
| Custom sanitizer library | Contract-dependent | Tested case |
| Excluded generated source | Not evaluated | Coverage gap, không TN |
| Sink line moved nhưng root cause same | Same canonical | Retained case |

Tuning có giá trị nếu giữ **old critical known positives** đồng thời giảm verified FP. Không chỉ nhìn tổng alerts.

### 10.4. Suppression cần evidence

Chỉ suppress sau khi:

1. Reviewer có reason/ground truth.
2. Phạm vi suppression đủ hẹp, có owner.
3. Có audit/review/expiry nếu policy đòi hỏi.
4. Known vulnerable positive control vẫn bị phát hiện.
5. Dashboard giữ pre- và post-suppression counts.
6. Security owner approve policy/rule change.

Một ignore rule phủ `src/main/java/**` để xóa 300 alerts là **thu hẹp coverage**, không phải remediation.

### 10.5. Precision trên reviewed sample

Rule báo 100 alerts, reviewer kiểm 20 trong đó 5 TP và 15 FP: **precision 25% chỉ trong reviewed 20**. Không tự suy 80 chưa kiểm đều FP, nhất là nếu chọn mẫu từ High findings. Cần stratified random review hoặc ghi selection bias.

### 10.6. Paired R1/R2, không đánh giá bằng count đơn lẻ

~~~text
R1 on source SHA X
R2 on same source SHA X
same engine version where supported
same file scope and allowed excludes
positive/negative ground-truth cases
→ retained/new/lost TP and resolved/introduced FP
~~~

Nếu R2 báo ít hơn nhưng bỏ sót một old confirmed critical TP, phải **hold/tune/rollback**, không automatic approve vì giảm review effort.

## 11. CodeQL: data flow, extraction, query pack và SARIF

### 11.1. CodeQL giúp hỏi đúng câu hỏi

Data-flow trace có thể cho thấy request source, intermediate calls, possible sanitizer và SQL/OS/file sink. Một request cho component owner nên cụ thể:

~~~text
Does user-controlled orderFilter reach Repository.execute
through OrdersController.search -> OrderService.find
without parameter binding or a trusted allowlist?
Source: fixed commit SHA
Query: pinned CodeQL pack revision
~~~

Trace giúp review nhanh hơn, nhưng **không thay business reachability hoặc tenant AuthZ verification**.

### 11.2. Database extraction là điều kiện trước khi tính findings

~~~text
Planned modules: api, domain, payments
Extracted: api, domain
SARIF: valid, results=[]
Verdict: incomplete full assessment
~~~

Không nói payment code clean. Sửa Java build/database extraction rồi rerun required query pack, hoặc báo gap/compensating review theo policy.

### 11.3. Khi query suite nâng cấp

Giữ CodeQL CLI/action revision, database/source identity, query pack/model revision, query errors/timeouts, original rule IDs, locations và codeFlows. R1→R2 có thể bắt thêm true paths hoặc **mất TP** khi sanitizer model bị mở rộng sai. Dùng same-source paired replay và positive controls để tránh false improvement.

### 11.4. SARIF ingestion không phải scan pass

SARIF có thể chứa nhiều `runs[]` và `results[]`. Collector không được chỉ đọc run đầu nếu required results nằm ở các runs khác. Local SARIF valid nhưng host upload lỗi 403 cần giữ findings, đánh `INGESTION_FAILED` riêng và xử lý feedback gate theo policy.

~~~yaml
# Internal result example.
quality:
  source_sha: "synthetic-sha"
  modules_planned: ["api", "payments"]
  modules_extracted: ["api", "payments"]
  required_queries_executed: "ALL"
  sarif_schema: "VALID"
  relevant_runs_parsed: "ALL"
  upload: "FAILED_RETRYABLE"
  findings: "PRESERVED_IN_RESTRICTED_ARTIFACT"
~~~

### 11.5. Hai tools và một canonical root cause

Semgrep có thể báo unsafe SQL builder, CodeQL báo untrusted source→cùng sink. Một reviewer có thể gộp thành **một canonical case, hai observations**. Tuy nhiên hai sinks trong cùng file có thể là hai bugs; không gộp chỉ nhờ CWE/severity giống.

### 11.6. Sanitizer model có thể che lỗ hổng thật

Nếu CodeQL coi một custom helper là sanitizer trong khi helper chỉ trim whitespace, query có thể bỏ data flow nguy hiểm. Cần **positive vulnerable fixture** và model regression test; zero findings sau đổi model không chứng minh fix.

### 11.7. Từ trace tới remediation

Nhóm cases theo shared source/sink/helper có thể giúp sửa một điểm rồi retest nhiều call sites. Luôn kiểm tra các caller có trust boundary khác nhau, không auto-close toàn nhóm khi chỉ một path được xác minh.

## 12. ZAP và xác minh runtime chỉ khi thật sự cần

### 12.1. Trước khi bật DAST

Hỏi: cần HTTP response/session/actual header hay source review + tests đã đủ? Có approved isolated staging đúng build? Có ROE host/path/method/role/rate/duration, test identities, data fixture và cleanup? Chỉ chọn ZAP khi **nó trả lời một câu hỏi cụ thể**; không thêm 1.000 DAST alerts vô định hướng.

### 12.2. Những mode khác nhau

| Mode | Phù hợp | Giới hạn |
| --- | --- | --- |
| Passive | Response headers/cookie/observed traffic | Không nói unvisited routes clean |
| Traditional Spider | Links/forms trong approved HTML | Không tự đi tới protected SPA APIs |
| AJAX/browser | JS routes và UI paths | Click có thể tạo side effects |
| Targeted API journeys | Role/route/tenant assertions | Cần known fixtures/business policy |
| Active scan | Approved deep testing window | Không tự chạy trên production |

ZAP modes, Automation Framework và browser add-ons **phụ thuộc tool/container version**; capability cần được xác minh.

### 12.3. Auth baseline trước protected tests

~~~text
Authorized staging with synthetic identities:
  User A /api/me -> expected fixture A identity
  User B /api/me -> expected fixture B identity
  A GET own order -> expected handler response
  B GET own order -> expected handler response
  B GET A-owned order -> application-denied by contract
~~~

Một HTML login page `200` không phải protected API đã đánh giá. `403` edge WAF không chứng minh application authorization. Không thử người dùng hoặc objects thật.

### 12.4. Ví dụ cookie issue

SAST báo session cookie thiếu `Secure` hoặc `HttpOnly` trong config. Reviewer xem source/edge settings, rồi dùng ZAP passive/proxy trên **approved staging image** để quan sát actual `Set-Cookie`. Nếu staging khác production TLS gateway, ghi limitation, không khẳng định mọi deployment có cùng behavior. Không cần active fuzzing cho case này.

### 12.5. Safe stop conditions

~~~text
Repeated 429 -> STOP, notify staging owner
Unexpected 5xx -> STOP and investigate
Out-of-scope redirect -> do not follow
Unplanned data mutation -> STOP, cleanup
Auth expired -> protected scope NOT_EVALUATED
Request/time budget exhausted -> PARTIAL_SAFE_STOP
~~~

Không tăng concurrency hoặc bypass WAF để đạt sample count. Giữ valid partial findings và report missing coverage riêng.

### 12.6. Authorization thường hợp với integration tests

Missing tenant guard cần **positive allowed A→A, B→B và negative forbidden B→A** trên synthetic owned fixtures. Dùng deterministic app handler tests thay vì chỉ đo số URL spider tới. SAST+tests có thể đủ, ZAP là lựa chọn khi runtime evidence thật sự cần và được phép.

## 13. Sampling phân tầng khi không kiểm chứng hết

### 13.1. Sampling nhằm ước lượng, không auto-close

Sau dedup còn 720 candidates. Review tất cả **Q0/Q1 theo policy**, còn Q2/Q3 có thể sampling để học quality và chọn rule tuning. Sample ước lượng chất lượng detector **trong population sampled**, không biến unreviewed cases thành FP.

### 13.2. Ví dụ phân nhóm

| Queue | Candidate count | Hành động |
| --- | ---: | --- |
| Q0 | 12 | Immediate expert review |
| Q1 | 68 | 100% theo priority SLA nếu có capacity/plan |
| Q2 | 240 | Risk-based triage + representative sampling |
| Q3 | 400 | Random stratified sample + periodic reassess |
| **Total** | **720** | Explicit scope and overdue gaps |

Nếu Q1 quá tải, phải **escalate capacity và overdue**, không tự ghi đạt 100%.

### 13.3. Strata để tránh lấy mẫu lệch

Chia theo rule family, language, scanner, service criticality, exposure, changed-code vs legacy, severity/confidence, owner và root-cause cluster. Chọn random trong strata với sampling seed/method, ghi unreviewed/unknown. Không chỉ review 30 alerts đầu tiên rồi tuyên bố 90% backlog là FP.

### 13.4. Một ví dụ weighted estimate

Q3 có 300 cases rule A và 100 cases rule B. Sample 30 của A có 24 reviewed FP; sample 30 của B có 12 reviewed FP. Khi đó:

\[
\widehat p_{FP}
= (300/400)\times(24/30)+(100/400)\times(12/30)
=0.70.
\]

Đó là **ước lượng mô tả khoảng 70% FP** cho Q3 dưới assumptions sampling, **không có quyền đóng 280 unreviewed cases**. Cần xét uncertainty, correlation và critical tail risk.

### 13.5. Hành động khi FP pattern rõ ràng

1. Phân tích false-positive root cause.
2. Tạo negative safe fixtures và positive vulnerable controls.
3. Tune Semgrep/CodeQL rule/model.
4. Chạy paired old/new on same source.
5. Review newly caught và lost critical TP.
6. Shadow rollout rồi approve.
7. Giữ unreviewed cases là Unknown, không bulk FP.

### 13.6. Audit ngẫu nhiên case đóng

Kiểm tra một sample từ FP closures, dedup merges, accepted risks: có reviewer/evidence? Suppression quá rộng? Có missed TP hay case reopened? Dùng **quality-review sampling** để chống KPI “đóng càng nhiều càng tốt”.

### 13.7. Unknown khác FN và not evaluated

Một raw alert chưa review là **UNKNOWN**; known vulnerable fixture scanner bỏ sót trong **valid benchmark** mới là FN; CodeQL không extract module là **NOT_EVALUATED**, không phải detector FN hay TN.

### 13.8. Confidence interval và cluster correlation

Nếu sampling thực sự random và đơn vị độc lập phù hợp, có thể ước lượng CI. Nếu 100 alerts đều từ một helper, observations có correlation; cần sample **canonical cases/root-cause clusters** hoặc phương pháp cluster-aware. Sample nhỏ/biased chỉ cho descriptive estimate, không proof.

## 14. Handoff cho service owners và evidence templates

### 14.1. Mỗi case phải có một owner

Map theo repo/CODEOWNERS/asset catalog, nhưng owner có thể không còn hợp lệ. Unowned critical candidate phải có **triage coordinator escalation**, không vào mailbox không ai theo dõi.

### 14.2. Ticket đủ để trả lời

~~~yaml
# Internal ticket, no real credentials.
case_id: "APPSEC-CASE-042"
service: "checkout-api"
source_sha: "synthetic-sha"
component_owner: "checkout-team"
reviewer: "security-reviewer"
observations: ["SG-101", "QL-102"]
question: "Can untrusted orderFilter reach SQL execute?"
needed:
  - "entry point -> repository path"
  - "validation/authorization controls"
  - "synthetic regression fixture"
risk_queue: "Q1"
due: "agreed-SLA"
state: "NEEDS_INVESTIGATION"
evidence_ref: "restricted/case-042"
~~~

Thay vì “CodeQL báo lỗi”, đưa một câu hỏi kiểm chứng, source revision và expected evidence.

### 14.3. Mẫu technical verdict FP

~~~text
Verdict: FALSE_POSITIVE_REVIEWED
Tool/rule revision: pinned
Source revision: exact
Reason: value is a trusted constant before relevant sink
Evidence: code path + negative fixture
Reviewer: authorized owner
Scope: exact semantic case only
Reopen when: guard/source/deployment contract changes
~~~

FP ở revision X có thể thành TP ở revision Y khi code thay.

### 14.4. Mẫu confirmed issue

~~~text
Verdict: CONFIRMED_OPEN
Security invariant violated: explicit
Input/sink or runtime behavior evidence: linked
Impact/exposure: grounded
Affected commits/artifacts: identified
Fix owner/due: assigned
Retest: precise rule/fixture/deployment
Risk acceptance: separate, only if authorized
~~~

Không tự khai exploitability trên Internet nếu chỉ có source trace; không đòi production exploit screenshot.

### 14.5. Unknown cần deadline

~~~text
Verdict: NEEDS_INVESTIGATION
Uncertainty: sanitizer semantics not established
Request to: service/domain owner
Due date: fixed
Interim controls: per approved security policy
Escalation: security lead if overdue
~~~

Unknown không phải “case đóng”; nếu Q0 ảnh hưởng release, có thể cần `REVIEW_REQUIRED` cho đến khi quyết định có quyền.

### 14.6. Handoff phối hợp

AppSec nêu trust-boundary question; service owner viết focused fixture; reviewer xác minh evidence độc lập; CI chạy trên correct source; service owner sửa và reviewer reverify. Trách nhiệm coordinator **không biến mất chỉ vì ticket đã được gán người khác**.

### 14.7. Reviewer calibration

Tổ chức phiên ngắn để xem cùng positive/negative cases, thống nhất TP/FP/Unknown semantics, shared safe patterns và review evidence. Có thể áp second-reviewer cho Q0/critical decisions theo policy; điều này tăng năng lực phân tán mà vẫn giữ chuẩn.

## 15. Thiết kế CI/CD gate trong điều kiện không review kịp

### 15.1. “Tất cả alerts đều block” thường không khả thi

Trong monorepo đã có 720 legacy candidates, việc cho tất cả trở thành required PR failures có thể làm mọi release tắc. Nhưng chuyển ngược sang `continue-on-error` toàn diện che scanner failures và confirmed vulnerabilities. Cần một policy có **đường xử lý cho new/legacy, confidence, risk, quality và exception**, được security owner phê duyệt.

### 15.2. New vs baseline legacy

| Nhóm | Hành động ví dụ | Điều kiện bảo vệ |
| --- | --- | --- |
| Confirmed critical issue ở candidate build | Block theo policy | Fix/retest hoặc valid risk acceptance |
| High-risk new code candidate | Review required, có thời hạn | Không auto-fp vì thiếu reviewer |
| Medium new candidate | Triage deadline/owner, threshold policy | Không biến scan fail thành no issue |
| Legacy confirmed unresolved | Remediation SLA, release risk review | Không miễn trừ vì finding cũ |
| Legacy unknown backlog | Managed due + sampling | Coverage/owner/audit tồn tại |
| Reviewed FP | Do not block exact case | Evidence/scope/reopen trigger |
| Assessment incomplete | Block/review theo required control | Không gọi zero findings |
| Valid scan, no blocking issues in scope | Allow in evaluated scope | Không nói ứng dụng tuyệt đối an toàn |

**“New findings only” gate** chỉ có ý nghĩa nếu baseline finding identity ổn định, old findings vẫn visible, asset owners vẫn xử lý và critical regressions không bị lẫn vào “old”. Không được reset baseline bằng một report thiếu rules.

### 15.3. Policy pseudoconfig

~~~yaml
# Internal policy pseudoconfig, not native CI syntax.
security_gate:
  source_revision: "current-PR-or-release-SHA"
  quality_requirements:
    - "all required tools executed"
    - "source/rule/query revisions valid"
    - "planned modules evaluated"
    - "reports parse and match current run"
  security_rules:
    confirmed_blocking_issue: "BLOCK"
    urgent_new_unknown: "REVIEW_REQUIRED"
    reviewed_fp: "DO_NOT_BLOCK_EXACT_CASE"
    legacy_unknown: "MANAGED_BASELINE_WITH_OWNER_AND_DUE"
    accepted_risk: "REQUIRE_VALID_APPROVAL_SCOPE_EXPIRY"
  failure_behavior:
    required_scan_failed: "BLOCK_OR_APPROVED_ASSESSMENT_WAIVER"
    missing_report: "DO_NOT_TREAT_AS_EMPTY"
    expired_waiver: "REVIEW_OR_BLOCK"
~~~

Tool versions/host syntax khác nhau; cần chuyển sang trusted CI implementation với branch protection/permissions, không copy pseudoconfig thành GitHub/GitLab YAML rồi mặc định chạy.

### 15.4. Quality gate phải độc lập security gate

~~~mermaid
flowchart TD
    A["Required source/build artifact"] --> B{"Scanner execution and coverage valid?"}
    B -->|No| C["QUALITY_BLOCK or approved waiver"]
    B -->|Yes| D["Normalized findings + prior dispositions"]
    D --> E{"Confirmed blocking issue?"}
    E -->|Yes| F["SECURITY_BLOCK or accepted-risk review"]
    E -->|No| G{"Urgent unreviewed high-risk?"}
    G -->|Yes| H["REVIEW_REQUIRED"]
    G -->|No| I{"Baseline obligations and waivers current?"}
    I -->|No| H
    I -->|Yes| J["ALLOW_IN_EVALUATED_SCOPE"]
    C --> K["Record all quality/security reasons"]
    F --> K
    H --> K
    J --> K
~~~

Không return sớm làm mất reasons khi quality failed nhưng đã có confirmed TP. Chỉ approved risk approver mới có quyền quyết định waiver theo policy.

### 15.5. Một status code không tự là verdict

Semgrep/CodeQL/DAST commands có exit semantics theo mode/config. Một process successful không đồng nghĩa zero vulnerabilities; một nonzero exit có thể là config/download failure. Gate cần **parse diagnostics, report integrity, planned scope, findings**, không chỉ đọc shell exit.

### 15.6. Trust boundary của PR

Untrusted PR có thể tìm cách sửa:
 
- Rulepack và scanner workflow.
- Ignored files.
- Query selection.
- Severity thresholds.
- Scripts chuyển error thành empty result.
- Code scanning upload/permissions.

Required checks nên dùng **trusted policy/runner và branch protection**, giới hạn secrets cho forks, kiểm soát thay đổi policy bởi reviewer độc lập. Khi thiếu kỹ năng, tự động hóa càng cần audit để tránh false pass.

### 15.7. Scan theo sự kiện và định kỳ

Fast Semgrep on relevant PRs giúp phát hiện sớm; CodeQL deep/full scans có thể chạy theo main/release/cadence; ZAP protected DAST nên gắn **approved staging deployment**. **PR quick scan không tự thỏa periodic full SAST**, và một CodeQL deep scan không chứng minh runtime ZAP coverage.

### 15.8. Developer experience không nên tách khỏi bảo mật

Thông báo PR nên có:
 
~~~text
Scan outcome: VALID
Evaluated scope: changed Java files under approved ruleset
New high-risk candidate: CASE-042, REVIEW_REQUIRED
Legacy backlog: 720 canonical cases managed separately
Full CodeQL: due this week, not claimed to run in this PR
DAST: required after approved staging deploy
Reviewer/owner: assigned with due date
~~~

Ghi rõ **điều đã kiểm và chưa kiểm**, thay vì một badge “security clean” không có scope.

## 16. SLA, waiver, risk acceptance và escalation

### 16.1. Tách ba loại deadline

| Loại deadline | Đo gì | Ai phụ trách |
| --- | --- | --- |
| **Triage SLA** | Từ candidate ưu tiên tới technical verdict | AppSec/service reviewer |
| **Remediation SLA** | Từ confirmed issue tới fix/mitigation/approval | Service/risk owner |
| **Assessment restoration SLA** | Từ scanner/coverage failure tới valid rerun | CI/platform/tool owner |

Không đánh giá remediation SLA là đạt chỉ vì đã triage TP. Một finding confirmed vẫn là risk cho đến khi fix verified hoặc có quyết định risk acceptance hợp lệ.

### 16.2. Ví dụ các mức thời hạn không mang tính chuẩn bắt buộc

~~~text
Q0: urgent same-day review and security escalation
Q1: assigned early review within agreed critical-change window
Q2: scheduled within sprint/approved backlog budget
Q3: periodic sampling and review by explicit due
QX critical module: immediate platform restoration escalation
~~~

Mốc cụ thể do **threat model, compliance, business owner và năng lực nhóm** quyết định; không tự lấy thời hạn trong bài làm SLA của OWASP/NIST.

### 16.3. Accepted risk khác false positive

**False positive**: technical verdict cho thấy không có weakness theo contract trong scope đã review. **Accepted risk**: lỗ hổng thật vẫn tồn tại, tổ chức chủ động chấp nhận với controls/approval/expiry. **Assessment waiver**: thiếu bằng chứng scanner/coverage required, không đồng nghĩa chấp nhận mọi vulnerabilities chưa quan sát.

### 16.4. Mẫu risk acceptance

~~~yaml
# Internal governance record.
risk_acceptance:
  case_id: "APPSEC-CASE-123"
  technical_verdict: "CONFIRMED"
  impact: "reviewed business impact"
  affected_source_and_artifact: ["commit-X", "image-Y"]
  decision_owner: "authorized-risk-owner"
  compensating_controls:
    - "temporary restricted exposure"
    - "monitor specific suspicious events"
  expires_at: "reviewed-date-placeholder"
  remediation_plan: "replace unsafe helper and verify"
  evidence_ref: "restricted/risk-123"
~~~

Không tự tạo waiver từ pipeline fail; automation không nên tự ký thay người chấp nhận rủi ro. Hết hạn thì reevaluate/gate theo policy; không tự gia hạn.

### 16.5. Nếu thiếu reviewer trong release window

Một release có Q0 high-impact unknown, không đủ evidence:
 
1. Xác định business/risk owner đúng.
2. Thu tất cả evidence hiện có.
3. Đánh **REVIEW_REQUIRED**, không FP.
4. Thảo luận khả năng giới hạn rollout, disable feature theo process.
5. Nếu policy cho phép ngoại lệ, approval phải explicit/time-bound.
6. Đặt deadline follow-up và tracking không tự close.
7. Giữ audit scope của unverified risk.

Không ra quyết định dựa vào “scanner đã chạy xanh” nếu câu hỏi về critical flow chưa được giải đáp.

### 16.6. Escalation khi backlog tăng liên tục

Nếu `λ>μ` nhiều tuần:
 
- AppSec lead công bố backlog forecast và critical overdue.
- Phân bổ reviewers từ service teams theo training/calibration.
- Tune noisy rules bằng fixtures không mất TP.
- Tăng automation chỉ ở normalization/routing/reporting.
- Dùng temporary review window hoặc consultant dưới governance nếu thật cần.
- Đánh giá scale PR gates vs periodic full scopes.
- Không yêu cầu reviewer bulk dismiss để đạt KPI.

### 16.7. Khi có incident hoặc exploited advisory

Xác minh component applicability, exposure, confirmed exploit signals rồi **override Q0**, liên hệ incident response theo quy trình. Không tự scan production để “chứng minh” CVE exploitable; targeted source/config review, safe staging fixtures và approved containment có thể phù hợp hơn.

## 17. Tuning rules khi cảnh báo quá nhiều

### 17.1. Chẩn đoán trước khi chỉnh

Lấy thống kê theo rule ID, language, service, severity, confirmed TP/FP sample, source module, trust boundary và changed-code relevance. Một rule gây 60% alert count có thể là **critical detection** trong auth paths; không tắt chỉ vì volume.

### 17.2. Nguyên tắc cải tiến

- Fix rule FP root patterns, không suppress toàn service.
- Thêm negative cases cho safe guards.
- Giữ positive known-vulnerable fixtures.
- Pin rule/query/engine versions.
- Chạy paired replay trên cùng source.
- Review new TP và lost TP.
- Shadow rollout trước khi required policy đổi.
- Giữ original raw results và mapping.
- Có owner, approval, rollback.

### 17.3. Ví dụ thay quy tắc sanitizer

Rule R1 báo input qua custom `cleanInput` là SQLi; reviewer thấy helper **chỉ trim spaces**, không phải SQL sanitizer. Nếu R2 đánh helper là “sanitized”, alerts sẽ giảm nhưng vulnerability thật có thể bị che. Phải kiểm tra helper semantics và **known-vulnerable positive fixture** trước khi declare R2 tốt hơn.

### 17.4. Đối chiếu số liệu một bộ fixture

Giả định có 20 known vulnerable cases và 30 known safe:
 
| Outcome | R1 | R2 |
| --- | ---: | ---: |
| TP | 14 | 17 |
| FN | 6 | 3 |
| FP | 12 | 7 |
| TN | 18 | 23 |

\[
Precision_{R1}=14/(14+12)\approx53{,}85\%,\quad
Recall_{R1}=14/20=70\%.
\]

\[
Precision_{R2}=17/(17+7)\approx70{,}83\%,\quad
Recall_{R2}=17/20=85\%.
\]

R2 tốt hơn trên **labeled set** nhưng vẫn phải xem **từng old TP có bị mất**. Tổng TP tăng 3 chưa đủ nếu lost case là high-impact auth/payment.

### 17.5. FP sampling không thay query tests

Một rule có high estimated FP share trong Q3 cần source-aware tuning, nhưng không tự quyết định safe cho Q0/Q1 hoặc language khác. Không mix “FP% trong reviewed sample” với “false positive rate trên tất cả known negative fixtures”.

### 17.6. Suppression expiry/reopen

Suppress từng false case có evidence và review trigger. Nếu code refactor, sanitizer thay, source SHA khác, query/model đổi, có thể phải **reopen and re-evaluate**. Dashboard phải báo raw pre-suppression count và displayed count để hiểu vì sao alert trends đổi.

### 17.7. Khi nên chuyển rule sang monitor/shadow

Nếu rule mới hữu ích nhưng chưa đủ precision cho blocking PR checks, security owner có thể chạy **monitor/shadow** để thu evidence trong khi vẫn giữ existing required controls. Không tự disable a required blocking rule; ghi rõ change decision và thời hạn review.

## 18. Metrics và dashboard chống “làm đẹp số”

### 18.1. Đo đủ bốn tầng

| Tầng | Metrics | Điều không được suy |
| --- | --- | --- |
| Scanner reliability | Valid/required scans; query/module coverage | “App secure” |
| Detection quality | TP/FP/Unknown, precision/recall on fixtures | Recall của toàn ứng dụng |
| Triage operations | Arrivals, throughput, backlog age, time to verdict | “All completed cases fixed” |
| Actual risk | Confirmed open critical, verified fixes, accepted risks | Zero unknown risk |

### 18.2. Báo số gốc và số chuẩn hóa

~~~text
Raw Semgrep/CodeQL observations: 1,286
Normalized canonical candidates: 720
Q0: 12; Q1: 68; Q2: 240; Q3: 400
Reviewed TP/FP: separately counted
Unknown: all remaining unreviewed
Scanner quality gaps: independent count
Confirmed fixes verified: tracked per artifact
~~~

Một chart “alert count giảm” nên có annotation rule pack, scope, source revision và dedup normalization version.

### 18.3. Khác nhau giữa review rate và fix rate

Giả sử trong tuần:
 
~~~text
40 cases triage completed
22 reviewed FP
8 confirmed open
6 duplicate merge
4 verified fixes
~~~

Triage completions=40; **verified fixes=4**. Không đặt tên KPI “bugs fixed=40”. Một confirmed open cần remediation SLA/owner riêng.

### 18.4. Backlog age theo queue

Báo Q0/Q1 overdue counts và age distribution P50/P90/P95. Overall average có thể tốt dù một Q0 nằm 30 ngày chưa được xem. Những tickets bị gắn "waiting for owner" phải có escalation clock, không pause vĩnh viễn.

### 18.5. Precision có selection bias

\[
Precision=\frac{TP}{TP+FP}
\]

chỉ đo được trong **reviewed sample** có verdict. Với real repo không biết tổng known vulnerable cases, recall không thể tính từ TP/alerts. Nếu benchmark fixtures có TP/FN known:
 
\[
Recall=\frac{TP}{TP+FN}.
\]

Đừng điền Unknown hoặc missing module vào FN/TN sai cách.

### 18.6. Vòng sửa lỗi thực sự

Theo dõi time to detection, time to first review, time to technical verdict, time to fix, time to **fix verified on exact source/build/deployment**. Một ticket đóng chỉ vì suppression không được tính là remediation.

### 18.7. Không “game” KPI

KPI số alerts ít có thể dẫn tới ignore patterns; KPI số tickets closed có thể dẫn tới bulk FP; KPI PR speed có thể dẫn tới skip scanner. Dùng **balanced scorecard**: scope/quality, critical TP retained, reviewer error audits, overdue unknowns, risk mitigation.

### 18.8. Một executive summary nên có

~~~text
Program status: MIXED (not "all secure")
Required scan quality: 97% valid; gaps explicitly listed
Raw/normalized: 1,286 / 720
Critical Q0: 12; reviewed, pending, overdue numbers
New findings vs legacy: separately tracked
Reviewed TP, FP, Unknown: separate
Confirmed risk remediation: fix/acceptance/mitigation status
Backlog trend: arrival 45 vs capacity 30 -> grows 15/week
Decision: increase effective capacity, tune noisy rule with fixtures,
          preserve required CI controls, owners/dates documented
~~~

Mọi số là ví dụ mô phỏng, không phải scan result thật. Một report cho lãnh đạo cần **nêu khả năng chưa được đánh giá và rủi ro còn tồn tại**, không chỉ tỷ lệ scanner success.

## 19. Runbook 12 bước khi SAST báo quá nhiều lỗi

### Bước 1 — Xác minh scope và ownership

Chốt repositories/services/languages/CI events, security owners, component owners, risk approver, artifact retention, release window. Không quét thêm host không được phép để tăng coverage.

### Bước 2 — Kiểm tra chất lượng assessment

So source SHA, rule/query/engine version, planned/actual files/modules, query diagnostics, report integrity và skipped jobs. Mở **QX quality issue** nếu Semgrep/CodeQL chưa chạy đúng; giữ findings đã thấy.

### Bước 3 — Đóng băng baseline và phân biệt raw/canonical

Lưu raw reports có ACL. Chuẩn hóa observations, loại retry/branch/cross-tool duplicates có reviewer-safe matching. Báo **raw alerts, normalized candidates và unknowns** riêng.

### Bước 4 — Xác định trigger gây alert spike

So cùng source/engine với rule/query pack cũ khi khả thi. Phân biệt newly detected do rule update, actual code change, scope expansion và tool/normalizer regressions. Không tự đánh những alerts mới xuất hiện là bugs mới phát sinh.

### Bước 5 — Thiết lập risk queues

Dùng business impact, exposure, plausible data-flow, affected shared trust boundaries, changed-code relevance và incident signals. Q0/Q1 có deadline/escalation; Q3 không auto FP, QX có platform owner.

### Bước 6 — Tính capacity và backlog forecast

~~~text
Reviewers × review hours/week
− meetings/incident overhead
÷ observed review time per case
= effective weekly triage capacity

Backlog change ≈ canonical arrivals − validated completions
~~~

Khi arrival vượt capacity, cần **structural change**: train service owners, automation normalization, rule tuning, reserved reviewer time; không hứa tất cả 720 cases hoàn thành trong một sprint.

### Bước 7 — Mở các lanes review

Level 0 tự động normalize và route; Level 1 quick source review cases rõ; Level 2 chuyên sâu cho high-risk/source→sink/custom sanitizer/auth policy. Kiểm tra reviewer calibration và independent critical-case review theo governance.

### Bước 8 — Thu evidence có mục tiêu

Với mỗi finding: source SHA, rule/query revision, input→sink path, guard/business policy, owned fixture và expected behavior. Không cần runtime PoC khi source+unit tests đủ; chỉ dùng ZAP ở approved staging theo ROE.

### Bước 9 — Gán technical verdict

Chọn **CONFIRMED, REVIEWED_FP, NEEDS_INVESTIGATION hoặc QUALITY_GAP** với reason/evidence. Đừng dùng “old finding” làm lý do FP; unknown phải có due date.

### Bước 10 — Xác định remediation, tuning và exceptions

Confirmed issues có fix owner/due/retest; FP patterns có rule tuning positive/negative fixtures; waiver/risk acceptance thuộc approver đúng quyền và expiry. Giữ original raw evidence sau suppression.

### Bước 11 — Đặt CI/CD policy có guardrail

Current required scans phải valid; confirmed blocking issues block; urgent high-risk new unknown review; legacy backlog có baseline owner/due. Missing report, wrong SHA, skipped required checks không auto allow. Không sửa `continue-on-error` để che thất bại.

### Bước 12 — Theo dõi, review và lặp

Mỗi tuần đo arrival/throughput/backlog age, Q0/Q1 overdue, reviewed TP/FP, unknowns, quality gaps, fix verified, PR latency và capacity. Họp governance khi queue tăng, security incident hoặc rule change; điều chỉnh policy dưới approval/audit.

### 19.1. Một bản handoff cuối mỗi kỳ

~~~text
Period and assets:
Source/build and tool versions:
Required scans valid/failed/partial:
Raw vs canonical findings:
High-impact findings reviewed and pending:
Unknown backlog/age by priority:
Confirmed open, fixed verified, accepted risks:
FP review and rule tuning plan:
Arrival rate vs effective capacity:
CI release blocks, reviews and exceptions:
Owners, due dates and escalation:
Known data limitations:
~~~

Runbook hoàn thành khi **nghĩa vụ đã được phân công và bằng chứng đầy đủ**, không phải khi mọi dashboard number trở về zero.

## 20. Case study: 1.286 alerts và hai reviewers

### 20.1. Một nhóm giả định

Ba services:
 
- `checkout-api`: public payment API, Java/Spring, owner Checkout.
- `identity-service`: sessions, access tokens, shared auth library, owner Identity.
- `backoffice`: internal operational API, owner Platform.

CI dùng Semgrep và CodeQL cho source, ZAP chỉ trên approved staging. Một ruleset update làm raw count tăng mạnh. Hai AppSec reviewers mỗi người có 2 giờ/ngày dành cho triage, trong khi release branch đang cần quyết định.

### 20.2. Tình hình ban đầu

~~~text
Semgrep observations: 850
CodeQL observations: 436
Total raw observations: 1,286

Required scanners: completed
Observed scan execution errors: none; 3 separate ingestion/setup quality issues tracked
Expected source/modules: validated complete
Rule pack changed: yes
New source code in release: some changed auth/payment paths
Normalized canonical candidates: not yet known
~~~

Đây là **dữ liệu mô phỏng**, không phải kết quả chạy công cụ. Phải ghi reports và tool revisions trước khi triage.

### 20.3. Dedup ra 720 cases

| Bước | Số observations/cases |
| --- | ---: |
| Raw | 1.286 |
| Retry/PR repeated observations removed | −236 |
| Cross-branch overlapping observations removed | −210 |
| Cross-tool overlapping root cause observations removed | −120 |
| **Canonical cases** | **720** |

Các nhóm được trừ **không chồng lấn trong giả định**. Giữ mapping để truy về raw reports. Không gọi 566 observations bị loại là 566 FP; chúng chủ yếu là duplicate representations của cùng cases.

### 20.4. Phân nhóm theo rủi ro

| Queue | Cases | Example categories |
| --- | ---: | --- |
| **Q0** | 12 | Auth trust, payment SQL, potential tenant bypass |
| **Q1** | 68 | New changed-code sensitive APIs |
| **Q2** | 240 | Moderate confidence/impact |
| **Q3** | 400 | Lower urgency, mostly legacy |
| **Total** | **720** | All unverified initially |

Đừng tính toàn bộ 12 Q0 là confirmed critical vulnerabilities; đây là **review priority**. Một QX quality gap có thể tồn tại song song nhưng không được trừ từ số security candidates.

### 20.5. Hai reviewers không đủ sức quét hết

~~~text
Two reviewers × 2 hours/day × 5 days/week = 20 hr/week
Overhead allowance = 25%
Effective review time = 15 hr/week
Mean review time assumption = 30 minutes/canonical case
Estimated throughput = 30 cases/week
~~~

Với 45 new canonical arrivals/tuần, backlog tăng **15 cases/tuần**. Nếu cứ chờ review hết 720 mới release, mọi kế hoạch gần như đứng lại; nếu bỏ qua cả Q0 để release, rủi ro có thể nghiêm trọng.

### 20.6. Giải pháp tuần đầu

1. Tooling owner bảo đảm query packs/CodeQL extraction valid.
2. Review 12 Q0 trước, đặc biệt public checkout and auth.
3. Q1 cases trên changed-code release được assigned due/release review.
4. Q2/Q3 có managed queues, stratified sampling để xác định FP rule patterns.
5. Service owners hỗ trợ call-path/authorization fixtures.
6. Detection engineer tune noisy rules nhưng giữ confirmed positives.
7. CI policy dùng required quality check + risk-based release gate, có governance.
8. Báo tồn đọng thực và không tự khẳng định “1.286 security bugs”.

### 20.7. Một Q0 là SQL injection thật

Semgrep báo unsafe string SQL trong `checkout-api`; CodeQL cho source→sink path. Reviewer xác minh request field đi tới Statement execution; owner chuyển sang bound parameter, thêm regression. Rerun Semgrep/CodeQL trên **fix SHA** với expected modules được evaluate; nếu cần runtime behavior, test chỉ trên owned fixture/staging.

Cùng root cause có 18 raw observations nhưng **một remediation case** (sau khi reviewer xác nhận callers tương ứng). Các observations khác của caller có guard khác phải được review riêng.

### 20.8. Một Q1 là false positive thật

Semgrep rule “hardcoded credential” match literal `"demo-secret"` trong unit test fixture không bao giờ deploy và không phải active credential. Reviewer xem test-only usage, build inclusion và fixture documentation; kết luận `REVIEWED_FP` cho **specific semantic case**. Rule tuning làm giảm pattern này nhưng cần positive fixture cho active-secret scenario. Không suppress toàn bộ secrets rule.

### 20.9. Một Q0 khác chưa thể kết luận

CodeQL báo thiếu auth check tại `identity-service` nhưng framework có custom filter. Reviewer chưa chứng minh filter chạy với endpoint hiện tại:
 
~~~text
State: NEEDS_INVESTIGATION (not FP)
Impact: shared auth and tokens
Question: does middleware enforce required principal/role?
Owner: identity-service + security reviewer
Evidence needed: policy mapping, integration fixture, build
Gate: REVIEW_REQUIRED until authorized decision
~~~

Không tự chạy ZAP active trên production để làm rõ. Isolated integration tests và approved staging journeys có thể thích hợp hơn.

### 20.10. Sau 4 tuần: kết quả mô phỏng

Giả định rule tuning có kiểm chứng + service-owner triage cải thiện arrivals và throughput:
 
| Chỉ số | Trước | Sau 4 tuần | Diễn giải |
| --- | ---: | ---: | --- |
| New canonical candidates/tuần | 45 | 20 | Rule tuning, dedup và sources thay |
| Effective reviewed cases/tuần | 30 | 40 | Service owner hỗ trợ, templates |
| Net backlog change/tuần | +15 | −20 | Chỉ là trend rate |
| Scanner quality issues | 3 | 0 | Sau platform fixes |
| Q0 overdue | 4 | 0 | Improved escalation |
| Confirmed fixes verified/4 weeks | 2 | 11 | Giảm risk thật hơn closure count |
| Reviewed FP labels | Tracked | Tracked | Evidence-backed |
 
Các số là **giả định cho bài toán**, không phải benchmark. Bốn tuần không bảo đảm backlog về 0; với stable −20/tuần, 720 cases còn cần nhiều tháng nếu không có thêm capability.
 
### 20.11. Vì sao bảo mật chưa thể gọi “PASS toàn bộ”?

Ngay cả khi Q0 được review, Q2/Q3 vẫn có unknowns. Q0 urgent unknown cần quyết định riêng, accepted risks có expiry, DAST staging không phủ mọi role nếu chưa scheduled. Report đúng:
 
~~~text
Assessment quality: valid for specified SAST source scope
Confirmed critical issues: status and evidence linked
High-risk candidate reviews: progress and overdue reported
Unknown backlog: 720 initially, trend explicitly measured
ZAP runtime assurance: only approved observed routes
Release decision: scoped, with documented risk owner
~~~

Không viết “Zero critical findings ⇒ zero risk” khi còn unknowns.
 
### 20.12. Bài học từ case study

- Không thể triage hiệu quả raw alerts nếu chưa validate scope và dedup.
- Capacity mathematics giúp tránh SLA bất khả thi.
- Q0/Q1 cần deadline/experts riêng, không chờ toàn backlog.
- Sampling/tuning phải giữ confirmed positives.
- Security gate không được biến tool failures thành clean.
- Source review, CodeQL traces và safe fixtures thường nhanh hơn blind DAST.
- Báo cáo **verified risks, unknowns, scope gaps và owner** cùng lúc.

## 21. PoC 12 bước: mô phỏng triage backlog trên dữ liệu an toàn

Mục tiêu của PoC là **kiểm chứng quy trình**, không cần sinh 1.286 cảnh báo thật hoặc quét production. Dùng synthetic source code, exported **sanitized fixture results** theo schema công cụ được kiểm chứng và CI test environment được phép. Không sửa master/global status trong quá trình bài học.

### Bước 1 — Viết phạm vi và ROE

~~~yaml
# Internal PoC manifest, not tool-specific native config.
poc:
  service: "synthetic-checkout"
  source: "owned-java-fixture-repository"
  appsec_owner: "training-security-reviewer"
  tools: ["semgrep", "codeql"]
  optional_dast: "zap-passive-on-approved-isolated-staging"
  prohibited:
    - "production active scanning"
    - "unapproved third-party endpoints"
    - "customer data or real secrets"
  objectives:
    - "preserve scan quality and provenance"
    - "normalize and triage a realistic alert backlog"
    - "protect CI security gate from false PASS"
    - "measure capacity and unknown risk"
~~~

Nếu không được phép dùng ZAP, PoC vẫn có giá trị từ **SAST+policy replay**; ghi `DAST_NOT_EVALUATED` chứ không tự truy cập một mục tiêu khác.

### Bước 2 — Chuẩn bị dữ liệu mô phỏng

Tạo 100–200 synthetic raw observations đa dạng:
 
- Direct SQL unsafe construction positive.
- Prepared statement negative.
- Authorization guard missing positive.
- Valid authorization control negative.
- Hardcoded fake credential false match.
- Duplicate source/sink across Semgrep/CodeQL.
- Same root cause across multiple commits.
- Missing module / rule load error cases.
- Unknown custom sanitizer needing owner review.
- Critical-case regression fixture.

Ground-truth labels phải tách khỏi detector output và được người xây fixture ghi trước.

### Bước 3 — Ghi tool và rule revisions

Với Semgrep: rule IDs/engine/source scope. Với CodeQL: CLI/query version, database extraction expected/actual modules, SARIF validity. Không giả định một language/build mode được mọi version hỗ trợ; pin môi trường kiểm chứng.

### Bước 4 — Chạy scanner trên fixtures nếu công cụ sẵn có

Dùng **approved local test runner/source**; không đưa credentials vào logs. Nếu tool không cài/không có license/support, dùng sanitized fixture report để test **normalizer/policy layer** và ghi real execution `NOT_TESTED`, không tự claim scanner run complete.

### Bước 5 — Validation bắt buộc trước ingest

~~~text
expected SHA == observed SHA
required rules/queries actually loaded/executed
expected source modules/files covered
JSON/SARIF schema valid
no source/role mismatch or hidden parser failures
all required runs parsed
report tied to current attempt
~~~

Fault injection: mock scanner failure thành empty report; expected validator **FAIL**, không tạo clean assessment.

### Bước 6 — Normalize theo canonical case

Gộp duplicate retry/branch/cross-tool observations theo source/sink/root-cause evidence. Giữ trace:
 
~~~text
rawObservationId -> canonicalCaseId -> sourceRevision
                -> scannerRuleRevision -> reviewEvidence
~~~

Kiểm thử false merge: hai vulnerable sinks khác nhau cùng CWE không được gộp.

### Bước 7 — Tạo risk queues

Từ synthetic 100 cases, gắn criticality, exposure, changed-code, confidence và owner. Q0/Q1 cần reviewer/due; Q2/Q3 scheduled; QX phản ánh tool errors. Unknown high-impact không tự Q3 chỉ vì thiếu thông tin.

### Bước 8 — Triage theo ba level

Level 0 normalize, Level 1 source review cases rõ, Level 2 source→sink/domain/policy fixture. Chạy positive/negative Java regression tests trên **owned fixture**; ghi TP/FP/UNKNOWN và reason codes. Không lấy scanner alert làm ground truth TP.

### Bước 9 — Chỉ dùng DAST nếu runtime evidence cần thiết

Một cookie issue có thể kiểm tra response trên authorized staging bằng ZAP passive. Missing tenant guard kiểm bằng synthetic A/B integration tests, có thể thêm approved staging API verification. Đặt request budgets/stop conditions và ghi role/route coverage. Không mặc định active scan.

### Bước 10 — Replay CI gate

Tạo labeled cases:
 
~~~text
A: confirmed critical on changed code -> BLOCK
B: verified FP -> not block exact case
C: urgent unknown in auth -> REVIEW_REQUIRED
D: CodeQL missing module -> QUALITY_BLOCK/WAIVER
E: required job skipped -> NOT_EVALUATED, not ALLOW
F: valid clean scope -> ALLOW_IN_EVALUATED_SCOPE
G: expired risk acceptance -> REVIEW/BLOCK according to policy
~~~

Gate phải giữ **quality và security reasons** khi đồng thời có tool failure và confirmed TP.

### Bước 11 — Tính capacity, sampling và metrics

Giả định 720 canonical backlog, 45 new/tuần, 30 reviewed/tuần; báo +15/tuần. Với Q3 sampling, ghi strata, review counts, FP descriptive estimate và unknowns. Sau verified rule tuning, đo new arrivals, critical TP retention và incorrect dismissal rate.

### Bước 12 — Xuất report và action plan

~~~text
PoC source and fixture revision:
Semgrep / CodeQL versions and actual execution:
ZAP authorization/ROE and runtime test status:
Assessment quality evidence:
Raw observations vs canonical candidates:
TP/FP/UNKNOWN/not evaluated by risk tier:
Reviewer assignment and due dates:
Sampling design and uncertainty:
CI gate replay and false allow/block cases:
Weekly arrival vs capacity and backlog forecast:
Rule tuning TP retention and FP effects:
Fix verification / waiver and approvals:
Known gaps and next actions:
Decision: ADOPT / MODIFY / HOLD / REJECT
~~~

**PoC thành công** là khi hệ thống nhận đúng findings, giữ unknowns, chặn false PASS và giúp reviewer quyết định; không phải khi mọi raw alert bị đóng.

### 21.1. Fault-injection matrix

| Test ID | Lỗi giả lập | Expected |
| --- | --- | --- |
| F01 | Semgrep ruleset không load | Assessment invalid |
| F02 | CodeQL thiếu critical module | Full coverage invalid |
| F03 | SARIF parser chỉ đọc run đầu | Parser test fail |
| F04 | Old source SHA report được reuse | Provenance fail |
| F05 | Retry duplicated report | One canonical observation lineage |
| F06 | Two distinct sinks cùng CWE | Do not false merge |
| F07 | R2 rule làm mất confirmed critical TP | Rule retention guardrail fail |
| F08 | FP bulk suppression không evidence | Policy review/block |
| F09 | ZAP chỉ vào login | Protected runtime not evaluated |
| F10 | ZAP gặp 429/5xx | Safe stop, partial |
| F11 | Required scan skipped nhưng collector viết [] | Quality gate fail |
| F12 | Expired waiver cho phép release | Wrong gate decision |
| F13 | SQL fix but query disabled | Not FIXED_VERIFIED |
| F14 | Unknown auth case bị auto FP | Reviewer policy violation |
| F15 | Q3 starvation 90 ngày | Overdue escalation |
| F16 | 1.286 raw được count thành 1.286 confirmed | Data normalization/report fail |

Các fault injections phải làm bằng fixture/mocks và test runner, **không gây gián đoạn hệ thống thật**.

## 22. 26 tình huống thực hành A–Z và gợi ý

Mỗi trường hợp yêu cầu chỉ ra **risk, current verdict, owner/queue, verification method và release/CI action**. Các tình huống đều giả định.

### Tình huống A — 1.286 alerts đồng loạt block PR

Sau nâng Semgrep rules, tất cả results thành required failures, không merge được.

**Gợi ý:** Validate scope, dedup, tách new/legacy, TP/FP/unknown. Q0/Q1 review sớm; legacy có owner/backlog; không tắt scanner, không tự bypass confirmed critical.

### Tình huống B — Bulk close 500 alerts là FP

Hai reviewers chưa đọc source nhưng đánh dấu 500 results FP.

**Gợi ý:** Không đủ evidence. FP phải có technical verdict theo semantic case. Sampling chỉ hỗ trợ estimate, không cho bulk-dismiss unknowns.

### Tình huống C — Semgrep và CodeQL báo cùng SQL sink

Hai observations cùng source SHA và data-flow root cause.

**Gợi ý:** Có thể một canonical case với hai observations, giữ provenance. Không tự gộp các sinks khác chỉ vì CWE/severity giống.

### Tình huống D — SARIF rỗng do CodeQL thiếu module

Expected Java modules gồm payments, nhưng database chỉ extract api.

**Gợi ý:** QX assessment gap; không kết luận 0 bugs. Sửa build/extraction, rerun query và giữ các findings đã có.

### Tình huống E — Một helper tạo 200 alerts

Một unsafe SQL wrapper được gọi ở nhiều APIs.

**Gợi ý:** Review root cause và caller trust boundaries, một fix có thể giúp nhiều sites; test important callers, không auto-close independent issues.

### Tình huống F — “Hardcoded secret” trong test fixture

Semgrep ERROR báo literal `fake-password`, không phải credential active.

**Gợi ý:** Review build inclusion và real exposure; có thể reviewed FP của đúng case. Rule tune với positive active-secret control, không suppress toàn class.

### Tình huống G — Medium finding ở auth trust core

CodeQL thiếu guard trong shared auth service, business path chưa rõ.

**Gợi ý:** High-impact uncertainty Q0/Q1; xác minh middleware/security policy và safe fixtures, không hạ xuống Q3 vì confidence thấp.

### Tình huống H — ZAP trả 429

Reviewer muốn tăng threads để “xong việc”.

**Gợi ý:** Safe stop theo ROE, report partial; phối hợp staging owner, không vượt request budget hoặc fallback production.

### Tình huống I — Developer nói có allowlist

SQL identifier nhận untrusted input, code dùng custom allowlist.

**Gợi ý:** Xác minh exact allowed values, enforcement và bypass paths; nếu không có evidence đủ, Unknown/Level2, không đánh FP theo tên method.

### Tình huống J — Missing tenant guard bị gắn Low

Public customer profile endpoint có thể lộ cross-tenant data.

**Gợi ý:** Q0/Q1 theo business impact, dùng owned A/B fixture assertions, không để scanner severity chi phối hoàn toàn.

### Tình huống K — KPI 100 tickets đóng mỗi ngày

Team chủ yếu merge duplicates và FP rồi báo 100 vulnerabilities fixed.

**Gợi ý:** Tách workflow completions, confirmed open, reviewed FP, duplicate, FIXED_VERIFIED; audit incorrect dismissals.

### Tình huống L — 20 reviewed alerts, kết luận 90% FP toàn repo

Mẫu chỉ gồm low-severity cases ở một service.

**Gợi ý:** Selection bias. Sampling phân tầng theo rule/service/priority; unknowns giữ nguyên, Q0/Q1 không chỉ sample.

### Tình huống M — Scanner lỗi bị đổi thành `[]`

Wrapper dùng `continue-on-error` và collector ghi zero results.

**Gợi ý:** Quality gate fail. Verify binary/rules/extraction/current SHA/report; không false PASS, bounded retry và preserve findings.

### Tình huống N — Rule pack đổi làm fingerprint drift

Cùng SQL sink xuất hiện như “new” vì locations dịch dòng.

**Gợi ý:** Semantic root-cause canonical matching; classify moved/re-detected, giữ first/last seen và raw run evidence.

### Tình huống O — Arrival 45, throughput 30

Backlog 720 cases, business yêu cầu dọn hết trong 1 tháng.

**Gợi ý:** `ΔB=+15/tuần`, mục tiêu không khả thi. Tune với positive controls, tăng reviewer capability, prioritization, báo forecast trung thực.

### Tình huống P — Confirmed critical legacy tồn tại 2 năm

Team nói “old bug” nên không áp remediation SLA.

**Gợi ý:** Legacy không miễn confirmed critical; risk owner review, fix/compensating controls hoặc accepted risk có hạn.

### Tình huống Q — ZAP API 200 là login HTML

Session hết hạn, crawler nhận login page và đếm protected route covered.

**Gợi ý:** Auth baseline failure; verify `/api/me`, response type và handler. Ghi protected NOT_EVALUATED, không clean.

### Tình huống R — WAF 403 được tính AuthZ PASS

B request object A bị edge WAF chặn trước backend.

**Gợi ý:** Không đủ chứng minh application authorization; dùng owned A/B fixtures và handler-level policy evidence, không bypass WAF ngoài ROE.

### Tình huống S — CodeQL query tune giảm alerts 80%

Model tin tưởng sanitizer nhưng helper chỉ trim whitespace.

**Gợi ý:** Lost TP risk; positive vulnerable fixture, same-source R1/R2, hold/rollback nếu critical detection mất.

### Tình huống T — CVE advisory tạo SAST alerts

Nhiều repo báo dependency vulnerability nhưng chưa biết component version bị ảnh hưởng.

**Gợi ý:** Xác minh CVE applicability/reachability/exposure, không gắn EPSS cho generic raw alert. Use SCA/source review/approved tests, không active production by default.

### Tình huống U — Q3 chưa được review suốt một năm

Critical lane luôn chiếm capacity, Q3 quá hạn.

**Gợi ý:** Aging priority, reserved capacity, overdue dashboard và periodic reclass. Low priority không có nghĩa never review.

### Tình huống V — Accepted risk bị chuyển thành FP

Confirmed issue có approved waiver 30 ngày nhưng tracker đổi technical verdict thành false positive.

**Gợi ý:** Giữ CONFIRMED verdict và ACCEPTED_RISK disposition riêng, scope/controls/expiry và re-review date.

### Tình huống W — Finding biến mất sau fix nhưng rule cũng disabled

Developer parameterized query, CI loại query pack và thấy zero results.

**Gợi ý:** Không FIXED_VERIFIED. Re-enable detector và positive fixture, scan fix SHA với complete source/module coverage, run regression.

### Tình huống X — Muốn ZAP active production cho mọi alert

Nhóm không có staging và muốn “xác minh nhanh” 1.286 findings qua Internet-facing app.

**Gợi ý:** Không nếu thiếu explicit ROE/approval. Dùng source review, owned fixtures, authorized staging passive/targeted tests. Thêm scans không tự tạo reviewer capacity.

### Tình huống Y — Dashboard ghi FP 80% không có mẫu số

Reviewer chỉ cho một tỷ lệ, không nói đã review bao nhiêu.

**Gợi ý:** Báo reviewed FP/(reviewed TP+FP), sample size và selection method; không gọi là FPR trên mọi safe cases. Unknowns phải hiện.

### Tình huống Z — Q0 auth case chờ owner 10 ngày

Lỗi có thể là critical, team thiếu domain reviewer, CI vẫn xanh.

**Gợi ý:** Escalate service/security/risk owner, giữ NEEDS_INVESTIGATION/overdue. REVIEW_REQUIRED hoặc restrict rollout theo policy; không auto-FP để đáp deadline.

## 23. Checklist ứng phó khi năng lực kiểm chứng không đủ

### 23.1. Chất lượng đầu vào SAST

- [ ] Scan đúng source SHA/branch và required CI job thực chạy.
- [ ] Semgrep rule packs/CodeQL queries có version và execution diagnostics.
- [ ] CodeQL database extract đủ modules/languages planned.
- [ ] Không có hidden parse/query timeout hoặc report schema corruption.
- [ ] SARIF mọi required runs được parse, không chỉ `runs[0]`.
- [ ] Upload/host ingestion failure khác analysis failure.
- [ ] Rule/config/ignore change được recorded, no silent scope shrink.
- [ ] Scanner failed/partial/skipped không bị convert thành empty result.
- [ ] Findings đã thấy ở phần quét hợp lệ vẫn được giữ.
- [ ] Report artifacts được hạn quyền và redacted khi có source/token/PII.

### 23.2. Chuẩn hóa và ưu tiên

- [ ] Tách raw observations, canonical cases, TP/FP/Unknown và not evaluated.
- [ ] Repeated PR/retry observations không tính là vulnerabilities riêng.
- [ ] Cross-tool dedup có source/sink/root cause evidence.
- [ ] Không false merge independent sinks chỉ vì cùng CWE/severity.
- [ ] Giữ per-tool rule ID/source SHA/locations/first/last seen.
- [ ] Queue Q0–Q3 dựa impact, exposure, plausible path, changed-code.
- [ ] Confidence thấp không tự kéo high-impact unknown xuống Q3.
- [ ] QX quality gaps có platform owner/escalation.
- [ ] Affected advisory/incident signal được verified applicability trước override.
- [ ] Legacy confirmed critical issue không bị miễn remediation.
- [ ] Tier score heuristic có rationale và overrides, không giả là CVSS/EPSS.

### 23.3. Triage và technical verdict

- [ ] Level 0 automation chỉ normalize/route; không tự đóng FP.
- [ ] Level 1 source review có entry/source/sink/guard context.
- [ ] Level 2 targeted tests có reason/question rõ ràng.
- [ ] Known positive/negative fixtures hỗ trợ reviewer.
- [ ] Confirmed TP ghi business invariant, revision và fix owner.
- [ ] Reviewed FP có evidence và re-open trigger.
- [ ] Unknown giữ due/owner/escalation, không silent close.
- [ ] Chỉ `FIXED_VERIFIED` sau valid regression trên correct fix artifact.
- [ ] Suppression hẹp, có owner/justification/review.
- [ ] Critical technical verdict được reviewer independent check khi policy đòi hỏi.
- [ ] Audit random FP/dedup/accepted-risk decisions tìm wrong dismissals.

### 23.4. Capacity, backlog và sampling

- [ ] Review capacity dựa effective hours, có overhead.
- [ ] Review time dùng representative time-per-case distributions.
- [ ] Arrival rate dùng **new canonical candidates**, không raw duplicate count.
- [ ] Backlog equation và forecast được báo với assumptions.
- [ ] Q0/Q1 có SLA riêng, không đợi burn-down toàn Q3.
- [ ] WIP limits, aging priority, escalation và ownership rõ.
- [ ] Sampling Q2/Q3 dùng strata theo rule/service/priority.
- [ ] Ghi sample size, selection method, unknowns và uncertainty.
- [ ] Weighted estimates phản ánh strata population.
- [ ] Unreviewed cases không được bulk-label FP nhờ sampling.
- [ ] Service owner training/calibration giúp tăng throughput nhưng giữ review quality.
- [ ] Metrics tách triage completion khỏi verified remediation.

### 23.5. SAST và ZAP có mục tiêu

- [ ] Semgrep và CodeQL results được review theo tool capabilities thực.
- [ ] CodeQL source/sink traces có build/database quality evidence.
- [ ] Query/rule tuning giữ known critical TP, không giảm recall ngầm.
- [ ] DAST chỉ khi runtime evidence thực cần, không “quét hết cho chắc”.
- [ ] ZAP target, role/context, ROE và deployment revision được ghi.
- [ ] Passive/baseline khác authenticated/active scan.
- [ ] Active scan chỉ khi approval riêng, có request budget/stop/cleanup.
- [ ] 200 login HTML/403 WAF/429 không tính handler covered.
- [ ] Authorization tests dùng synthetic A/B owned fixtures.
- [ ] Staging unavailable không fallback production.
- [ ] Secret-like findings không bị xác minh bằng cách thử credentials thật.

### 23.6. CI/CD security governance

- [ ] Quality gate độc lập security finding gate.
- [ ] New high-risk changed-code candidates có release review path.
- [ ] Legacy unknowns có baseline, owner và backlog SLA.
- [ ] Confirmed blocking issues không được bỏ qua vì legacy.
- [ ] Required scanner fail/skipped không tự ALLOW.
- [ ] Release decision ghi rõ evaluated scope và unresolved gaps.
- [ ] Accepted risk khác reviewed FP và assessment waiver.
- [ ] Waiver cần approver, scope, controls, expiry và audit.
- [ ] Expired waiver tạo review/block theo policy.
- [ ] Untrusted PR không thể tắt independent required checks.
- [ ] Rule/severity/ignore/normalizer changes có protected approval.
- [ ] CI status chỉ phản ánh điều thực đánh giá, không khẳng định “app secure”.

### 23.7. Báo cáo điều hành và cải tiến liên tục

- [ ] Raw observations và canonical candidates hiển thị riêng.
- [ ] Q0/Q1 overdue, Unknown count và age không bị ẩn.
- [ ] Confirmed open, reviewed FP, fixes verified, accepted risks tách.
- [ ] Valid scan completion và coverage gaps theo service/language.
- [ ] Arrival/throughput/backlog change tính cùng canonical units.
- [ ] Precision chỉ tính trên reviewed sample với selection caveat.
- [ ] Recall chỉ trên benchmark có ground truth TP/FN.
- [ ] Alert count giảm do rule/scope drift được annotation.
- [ ] Reopened/dismissed-wrong cases có quality review.
- [ ] Triage SLA khác remediation SLA và scanner restoration SLA.
- [ ] Next action/owner/due được ghi cho mọi gap quan trọng.
- [ ] Báo “không đủ evidence” khi thật sự không đủ, không tự gắn xanh.

## 24. Tài liệu tham khảo và giới hạn khi triển khai

Các nguồn chính thức sau là điểm xuất phát để **đối chiếu theo version, CI host, license/plan và môi trường thực tế**. Bài này không xác minh lệnh trực tiếp, không chạy Semgrep, CodeQL, ZAP hay build Java; các policy/thresholds/figures trong tình huống đều là ví dụ học thuật:

1. [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rulepacks, scan modes, tuning và CI behavior.
2. [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview/) — viết rule, rule tests, positive/negative examples.
3. [Semgrep CI/CD](https://semgrep.dev/docs/semgrep-ci/overview/) — cách tích hợp, configuration/mode cần kiểm chứng.
4. [CodeQL Documentation](https://codeql.github.com/docs/) — code databases, queries, data flow và findings.
5. [CodeQL CLI Manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CLI commands, database/query analysis theo version.
6. [CodeQL Query Writing](https://codeql.github.com/docs/writing-codeql-queries/about-codeql-queries/) — data-flow models và query semantics.
7. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — SARIF upload, code-scanning alerts và branch/PR integration.
8. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — `runs`, `results`, tool rules, locations và fingerprints.
9. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, passive/active, scripts, scope và add-ons.
10. [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — job plans và capabilities theo add-on.
11. [OWASP ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged baseline scan behavior theo image/version.
12. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — auth/session/authorization và runtime verification.
13. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — expected security controls và business authorization assertions.
14. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — manual code review, root cause, verification.
15. [OWASP Software Assurance Maturity Model](https://owaspsamm.org/) — governance, verification và continuous improvement.
16. [NIST Secure Software Development Framework SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure development, verification và remediation.
17. [FIRST Common Vulnerability Scoring System](https://www.first.org/cvss/) — severity assessment; không tự thay business criticality.
18. [FIRST Exploit Prediction Scoring System](https://www.first.org/epss/) — CVE exploit-prioritization signal; không dành cho arbitrary raw SAST alerts.
19. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — confirmed exploited CVEs; phải xác minh applicability cho target.
20. [GitHub Actions](https://docs.github.com/en/actions) — CI triggers, permissions, required checks và artifacts.
21. [GitLab CI/CD](https://docs.gitlab.com/ci/) — jobs/pipelines, artifacts, protected variables và policy.
22. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — build stages, failure handling và archived reports.
23. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/) — sampling, estimation và limitations khi tính rates.

### 24.1. Cần kiểm chứng capability trên runner thật

Không mặc định:
 
- Semgrep mọi engine/mode đều hỗ trợ taint/code path như nhau.
- CodeQL mọi project đều auto-extract đủ Java modules.
- Mọi SARIF host/plan đều ingest và hiển thị findings như nhau.
- ZAP container nào cũng có AJAX Spider/browser driver.
- Baseline passive scan tự đánh giá toàn bộ authenticated APIs.
- Rule update giảm alerts là remediation hoặc tăng precision.
- “High severity” nghĩa là automatically exploitable.
- FP reviewed sample đại diện cho toàn Q0–Q3.
- Source test evidence đồng nghĩa runtime behavior ở một deployment khác.
- A reviewed FP hoặc accepted risk có nghĩa scanner có thể bị tắt toàn bộ.

Ghi matrix `SUPPORTED, NOT_SUPPORTED, NOT_TESTED, CONDITIONAL` theo công cụ/phiên bản/môi trường.

### 24.2. Privacy và trách nhiệm kiểm thử

SARIF, Semgrep JSON, ZAP HTTP history và ticket nội bộ có thể chứa source snippets, endpoint paths, test accounts hoặc PII. Dùng restricted artifacts, redaction, retention và access audit. Không gửi real tokens cho LLM/third-party tracker; nếu dùng automation hỗ trợ triage, **người có quyền vẫn chịu trách nhiệm verdict và quyết định rủi ro**. Tất cả DAST phải nằm trong ROE, dùng synthetic accounts/objects, có stop/cleanup.

## 25. Ghi nhớ

**Khi SAST báo nhiều lỗi nhưng nhóm không đủ năng lực kiểm chứng, việc đầu tiên là bảo toàn chất lượng đánh giá và phân biệt raw observations với canonical security cases — không phải tắt rule hoặc đánh FP hàng loạt.** Giữ source SHA, rule/query revisions, tool diagnostics và actual coverage; **Semgrep/CodeQL là nguồn giả thuyết về source**, không phải tự động chứng minh exploitability. Normalize/dedup có reviewer safeguards, chia **Q0/Q1 urgent, Q2/Q3 backlog có SLA, QX tool-quality gaps**, dùng impact, exposure, changed-code và plausibility thay vì chỉ raw severity. Tính **arrival rate, review throughput, backlog age** để thấy có cần thêm reviewer, giao component owners hay tune rules với positive/negative fixtures. **Sampling cho phép ước lượng FP có giới hạn, không được dùng để đóng unknowns.** Xác minh source→sink bằng code review và deterministic regression; chỉ dùng **ZAP/DAST trên staging được phép** khi runtime evidence thực cần. Trong CI/CD, tách **quality gate khỏi security gate**, giữ confirmed blockers và urgent unknowns, quản lý legacy backlog/waivers với owner và expiry; scanner fail hoặc missing module không được biến thành `0 findings`. Báo cáo đúng phải nêu **TP/FP/Unknown, chưa đánh giá, fix verified, owner, due date, remaining risk và giới hạn bằng chứng**, để việc phát hành và khắc phục dựa trên sự thật kỹ thuật chứ không dựa vào số lượng ticket đã đóng.
