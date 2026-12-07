# Mở rộng độ bao phủ và cổng kiểm soát theo mức trưởng thành

Một tổ chức quyết định bật cùng lúc Semgrep, CodeQL và OWASP ZAP trên 50 repository, rồi đặt mọi cảnh báo **High** thành điều kiện chặn merge. Sau hai tuần, đội ứng dụng phản ánh CI chậm, nhiều cảnh báo chưa được xác minh, ZAP không đăng nhập được vào ứng dụng staging, còn một số repository Java không được CodeQL trích xuất đầy đủ. Để giải quyết deadline, từng nhóm lần lượt thêm `continue-on-error`, bỏ qua thư mục chứa legacy code và tắt những rules gây nhiều alerts. Dashboard dần chuyển xanh, nhưng **khả năng phát hiện thực tế lại giảm**.

Vấn đề không nằm ở việc dùng SAST/DAST trong CI/CD. Vấn đề là tổ chức đã chuyển quá nhanh từ **“chưa hiểu mình đo gì”** sang **“dùng kết quả chưa đủ tin cậy để quyết định release”**. Lộ trình áp dụng bền vững cần tăng đồng thời **phạm vi được quan sát, chất lượng phép đo, trách nhiệm xử lý finding và độ mạnh của cổng kiểm soát**. Một quality gate nên trở nên nghiêm ngặt hơn **khi chứng cứ, test controls và đội vận hành đã trưởng thành**, chứ không chỉ khi đã cài thêm công cụ.

Bài **“Mở rộng độ bao phủ và cổng kiểm soát theo mức trưởng thành”** thuộc chương **Lộ trình áp dụng** của module **DEVSECOPS_SAST_DAST**. Bài trình bày cách triển khai SAST/DAST cho chương trình DevSecOps: phân biệt phân tích mã nguồn bằng **Semgrep và CodeQL** với kiểm thử ứng dụng chạy bằng **OWASP ZAP**, xác minh findings, xử lý false positives và phát triển từng bước **CI/CD quality gates**. Chủ đề là **quản trị việc mở rộng ở cấp nhiều nhóm/dịch vụ**, không phải tài liệu cài đặt một phiên bản tool duy nhất.

**Sau bài học, bạn có thể:**

1. Thiết kế lộ trình **M0 → M1 → M2 → M3 → M4**, với điều kiện vào/ra và bằng chứng thay vì chỉ gắn nhãn trưởng thành.
2. Chọn thứ tự mở rộng SAST/DAST theo **rủi ro dịch vụ, năng lực nhóm và mức bao phủ có thể xác minh**.
3. Định nghĩa **mẫu số coverage** độc lập với tập files/URLs mà scanner tự tìm thấy.
4. Đưa Semgrep, CodeQL và ZAP vào đúng giai đoạn, đúng tần suất và đúng môi trường.
5. Phân biệt **advisory, warning, soft gate, hard gate và release gate** theo tác động.
6. Không cho phép `0 alerts` hoặc tool exit 0 che **SCAN_INCOMPLETE** hay khoảng trống evidence.
7. Áp dụng baseline/new-code policy khi legacy backlog lớn mà không xóa nợ bảo mật.
8. Nâng dần coverage từ repository → module/language → source–sink rules → API operations/roles/states → threat scenarios.
9. Thiết kế exception/waiver có **owner, scope, rationale, expiry và compensating control**.
10. Đo health, coverage, triage, confirmed risk, MTTR và scan freshness theo một measurement contract.
11. Tổ chức phản hồi giữa AppSec, developer, platform, QA, service owner và release owner.
12. Vận hành canary rollout, rollback scanner/rules và quản trị cost/false-positive storm.
13. Áp dụng kế hoạch **30–60–90 ngày** và bài thực hành ra quyết định theo evidence.

> **Phạm vi an toàn:** Tất cả dịch vụ, tên tenant, tỷ lệ, findings, sơ đồ workflow và số liệu KPI trong bài đều **giả lập để hướng dẫn thiết kế**. Không dùng hướng dẫn này để quét active lên production hoặc các hệ thống ngoài quyền. Việc thực thi scanner, thay cổng bảo mật và phê duyệt release phải tuân theo chính sách từng tổ chức. Bài không xác nhận bất kỳ lệnh hoặc pipeline nào đã chạy trên workspace.

## 1. “Trưởng thành” phải là khả năng ra quyết định, không phải số lượng công cụ

Việc bật SAST/DAST trên nhiều repository có thể khiến tỷ lệ “tools enabled” tăng nhanh. Nhưng các câu hỏi quan trọng hơn là:

- **Cái gì** thuộc phạm vi cần kiểm?
- Có những **ngôn ngữ, modules, APIs, roles, object states** nào chưa quan sát?
- Scanner đã thực sự chạy đúng **rule/query pack** chưa?
- Các cảnh báo có được **xác minh** hay chỉ được gán “sẽ xem sau”?
- Những findings đã confirmed có được **sửa và kiểm chứng lại** không?
- Có thể phân biệt **không phát hiện** với **không kiểm được** không?
- Khi required job fail, CI có **dừng quyết định** hay im lặng trả xanh?
- Khi rules hoặc target thay, nhóm có giải thích được finding delta không?
- Có khả năng mở rộng ra nhóm mới mà không cần AppSec làm thủ công mọi việc không?

**Trưởng thành = khả năng tạo bằng chứng đúng, xử lý rủi ro đúng và mở rộng quy trình lặp lại được.** Số repository được bật scanner chỉ là một input metric.

### Các loại “mở rộng” khác nhau

| Chiều mở rộng | Câu hỏi | Ví dụ |
|---|---|---|
| **Breadth** | Bao nhiêu service/repository đã onboard? | 18/24 services |
| **Source depth** | Bao nhiêu modules/ngôn ngữ/queries quan trọng đã phân tích? | 9/11 Java modules |
| **Runtime surface** | API/route/role/state nào đã kiểm? | 30/42 required cases |
| **Threat coverage** | Invariant nào có test oracle? | SQLi, BOLA, XSS, session handling |
| **Finding verification** | Cảnh báo nào đã triage với evidence? | 25/32 eligible alerts |
| **Enforcement** | Điều gì thực sự chặn PR/release? | New confirmed high trên changed code |
| **Operational reliability** | Scans có khỏe, đủ mới, tái hiện được? | 96% required healthy runs |
| **Organizational reach** | Nhóm khác tự triển khai theo template được không? | 4/6 teams onboarded |

Không cộng các tỷ lệ này thành một “security coverage” tổng hợp tùy tiện: **mẫu số và ý nghĩa khác nhau**.

## 2. Mô hình trưởng thành M0–M4

Mô hình dưới đây là **khung thực hành của bài học**, không phải chứng nhận chính thức của OWASP SAMM, NIST SSDF hay một sản phẩm scanner.

| Mức | Tên giai đoạn | Phạm vi cốt lõi | Cổng kiểm soát thích hợp | Điều kiện chuyển mức |
|---|---|---|---|---|
| **M0** | Chưa quan sát được | Chưa có inventory/owners rõ | Không tuyên bố security PASS | Có service, source, runtime inventory |
| **M1** | Nhìn thấy và học | Pilot SAST + DAST passive, báo cáo | Advisory; không block findings tự động | Scan health, baseline, triage và owner hoạt động |
| **M2** | Lặp lại có bằng chứng | Required modules/routes/fixtures, CI ổn định | Gate scan integrity; một số soft policy | Positive/negative/failure controls, suppression governance, SLA |
| **M3** | Thực thi dựa trên rủi ro | Critical controls + confirmed new risks | Hard gate cho policy đã hiệu chuẩn; release review | Đủ coverage, FP cost chấp nhận, exceptions có phê duyệt |
| **M4** | Tối ưu và thích ứng | Nhiều services, policy-as-code, drift/freshness, feedback | Gates thích ứng theo risk tier, có guardrails | Có monitoring, rollback, audit và continuous improvement |

Không bắt buộc mọi dịch vụ cùng ở một mức. Ví dụ, một API thanh toán có thể ở **M3** với CodeQL và authZ regression, trong khi website giới thiệu mới ở **M1** với Semgrep pilot và ZAP passive. **Không được dùng mức thấp để miễn các yêu cầu an toàn bắt buộc theo pháp lý hoặc chính sách của tổ chức.**

### Quy tắc xuyên suốt

Một mức chỉ được ghi “đạt” khi có **evidence cho điều kiện ra của mức đó**. Không ghi M3 chỉ vì có file workflow tên `security-gate.yml`.

## 3. Mục tiêu ban đầu: ít rủi ro hơn, ít khoảng trống hơn và ít “xanh giả” hơn

Lộ trình không tối ưu riêng cho số alerts thấp. Nó phải giảm ba thứ:

1. **Known risk:** lỗ hổng đã confirmed còn mở và chưa được xử lý phù hợp.
2. **Unknown exposure:** phần source/role/route chưa có bằng chứng.
3. **Measurement failure:** scanner không chạy đúng nhưng được tính là PASS.

Ví dụ:

```text
M1 pilot:      3 confirmed high findings, 12 critical coverage gaps
M2 expansion:  6 confirmed high findings,  5 critical coverage gaps
M3 enforced:   2 confirmed high findings,  1 critical coverage gap

Ở M2, số finding tăng chưa chắc là xấu:
detectors/coverage tốt hơn có thể phát hiện thêm lỗi cũ.
```

Mục tiêu thực tế là **chứng minh được vì sao** các số thay đổi, xử lý risk/coverage tương xứng và giữ tốc độ delivery trong giới hạn vận hành hợp lý.

### Ba invariants không thỏa hiệp

- **Không có coverage thì không được gọi “không có lỗ hổng”.**
- **Không có permission thì không có active DAST** dù KPI yêu cầu bao phủ.
- **Không có reviewer/waiver hợp lệ thì không xóa một finding confirmed khỏi risk ledger.**

## 4. Hệ thống minh họa: một SaaS đa dịch vụ

Giả sử tổ chức vận hành **OrderHub** với bốn services:

| Service | Stack | Exposure | Đường nghiệp vụ đáng lưu ý | Rủi ro trọng tâm |
|---|---|---|---|---|
| `identity-api` | Java/Spring Boot | Internet | Login, refresh, password reset | Auth/session/token leaks |
| `orders-api` | Java/Spring Boot | Internet | List, detail, mutate, export orders | SQLi, BOLA, cross-tenant |
| `portal-web` | TypeScript/React SPA | Internet | Buyer/seller UI | DOM XSS, auth flows |
| `report-worker` | Java + queue | Internal | Async export/invoice | Authorization propagation, data leakage |

Có hai test tenants `T1`/`T2`, ba test identities `buyer-A1`, `buyer-A2`, `buyer-B1` và môi trường staging tách biệt, dùng synthetic fixtures.

**Độ ưu tiên giả định**: `identity-api` và `orders-api` cần phép kiểm nghiêm hơn `portal-web` về dữ liệu người dùng; `report-worker` dù internal vẫn có rủi ro đọc dữ liệu xuyên tenant. Business owner cần hiệu chỉnh risk tier theo thực tế.

### Phân loại tier theo rủi ro

| Tier | Ví dụ | Phạm vi phát triển trước tiên |
|---|---|---|
| **R1 – Critical** | Identity, payments, tenant-boundary API | Required SAST coverage, authorization tests, release gates sớm |
| **R2 – High** | Order exports, seller portal | SAST PR + authenticated DAST on staging, periodic full |
| **R3 – Standard** | Public catalog, static pages | SAST baseline, passive ZAP, relevant content tests |

**Tier không phải severity của một finding.** Nó là độ ưu tiên kiểm thử dịch vụ, dựa vào exposure, data class, blast radius và criticality.

## 5. Preflight chương trình: inventory trước khi bật scanner

Để lộ trình có mẫu số đáng tin, lập danh sách **độc lập** với thứ scanner tự tìm được.

### Inventory tối thiểu

| Lớp | Cần ghi |
|---|---|
| Business/service | Service ID, owner, tier, deployment |
| Source | Repositories, modules, languages, generated code, build system |
| Runtime | Hosts/origins có quyền, environments, gateway/CDN |
| API | Method + route template + actor + object + workflow state |
| Authentication | Test roles, synthetic accounts, session/token refresh |
| Data | Data classification, tenant boundaries, storage/queues |
| Control | Threat scenarios, critical invariants, approved detectors |
| CI/CD | PR/build/release stages, runner, budgets, artifact mapping |
| Governance | AppSec contact, security approver, escalation, waiver owner |
| Evidence | Restricted storage, retention, report schema, freshness |

Ví dụ **không hợp lệ**: mẫu số DAST = số URLs mà ZAP spider tự phát hiện. Khi spider bỏ lỡ `/api/orders/{id}/refund`, coverage có thể vẫn được báo 100% một cách giả.

### Manifest mẫu

```yaml
# Schema nội bộ cho workshop; không phải Semgrep/ZAP config.
program_id: ORDERHUB-ADOPTION
snapshot_ref: approved-inventory-v1
services:
  - id: orders-api
    risk_tier: R1
    owner: orders-team
    source:
      language: java-kotlin
      required_modules:
        - orders-controller
        - orders-service
        - orders-security
        - orders-export
    runtime:
      environment: isolated-staging
      required_cases_ref: approved-orders-matrix-v1
    required_threats:
      - SQL_INJECTION
      - OBJECT_AUTHORIZATION
      - SENSITIVE_LOGGING
    stage: M1
    owner_approved: false
```

Giá trị `owner_approved: false` có ý nghĩa: inventory vẫn là **dự thảo**, chưa được dùng để ép một gate có hậu quả release.

## 6. Xác định baseline: biết đang đứng ở đâu

Một assessment nên phân biệt **khả năng được bật** và **kết quả phép đo**:

- `Semgrep enabled` chưa chứng minh Java/TypeScript files đã được parse/scan đúng.
- `CodeQL enabled` chưa chứng minh query pack và Java modules đã được trích xuất đủ.
- `ZAP scan scheduled` chưa chứng minh authenticated routes được tiếp cận.
- `Findings = 0` chưa chứng minh không có lỗi.
- `Reviewed = 100%` chưa chứng minh đã fixed.
- `Exceptions = 0` chưa chứng minh không có residual risk; có thể chưa được quản lý.

### Phiếu baseline mẫu cho từng dịch vụ

```yaml
service: orders-api
assessment_date: "YYYY-MM-DD"
source_commit: NOT_RECORDED
deploy_digest: NOT_RECORDED
semgrep:
  configured: false
  required_source_coverage: UNKNOWN
  ruleset_ref: UNKNOWN
codeql:
  configured: false
  extraction_health: NOT_RUN
  query_suite_ref: UNKNOWN
zap:
  configured: false
  target_permission: NOT_APPROVED
  auth_coverage: NOT_TESTED
gates:
  pr_scanning: NONE
  release_policy: MANUAL_UNDOCUMENTED
known_findings: NOT_COUNTED
critical_evidence_gaps: TO_INVENTORY
owner: orders-team
status: M0_BASELINE_IN_PROGRESS
```

Không lấy một bài khảo sát chưa đủ làm cơ sở đánh dấu tất cả R1 services đạt M1. M0 tốt nhất cũng phải có **mức độ chưa biết rõ ràng**.

## 7. Chọn pilot: rủi ro cao nhưng có khả năng kiểm soát

Chọn pilot ngẫu nhiên có thể khiến tổ chức bật scanner cho một website tĩnh dễ nhất, báo thành công, rồi phát hiện quy trình không dùng được trên Java monorepo quan trọng.

### Tiêu chí chọn 1–3 pilot services

- Có business/security owner thực sự tham gia.
- Có staging/lab cô lập và dữ liệu giả.
- Có CI pipelines, source inventory và build tương đối ổn.
- Có rủi ro trọng tâm có thể viết **positive/negative test oracle**.
- Có developer sẵn sàng triage findings.
- Có representative code: Spring API + TypeScript SPA nếu chương trình dùng cả hai.
- Có thể giới hạn blast radius, runtime scan rate và artifact publication.
- Có deadline phản hồi cụ thể, không thử nghiệm vô thời hạn.

**Không nhất thiết chọn dịch vụ rủi ro thấp nhất.** Một pilot quá đơn giản có thể không bộc lộ vấn đề Java extraction, SPA auth hoặc cross-tenant authorization thực sự sẽ gặp khi mở rộng.

### Kết quả phải bàn giao ở cuối pilot

- Một mẫu repo và pipeline có thể lặp lại.
- Manifest scan/run và danh sách coverage gaps.
- Bộ fixture cho ít nhất một CWE/invariant ưu tiên.
- Quy trình triage false positives và root causes.
- Baseline findings có owner, không “xóa để xanh”.
- Quyết định rõ gate nào **chỉ cảnh báo**, gate nào được phép chặn.
- Báo cáo thời gian scan, cost và developer feedback.

## 8. Phân vai: ai phải hành động khi scanner báo?

Không thể mở rộng nếu mọi alert và mọi CI failure đều chờ một nhân sự AppSec duy nhất.

| Vai trò | Trách nhiệm chính | Quyền không nên tự có |
|---|---|---|
| **AppSec / Detection owner** | Quy tắc, query suites, trust models, threat mapping, triage standards | Đổi scope/production active DAST không approval |
| **Platform/DevOps** | Runner, images, toolchain digests, report integration, fail-closed health | Tự bỏ findings khỏi risk ledger |
| **Service owner** | Asset inventory, code ownership, remediation, risk context | Tự coi mọi High là FP không evidence |
| **QA/Security test owner** | Synthetic fixture, authorization matrix, browser/API journeys | Dùng production customer objects |
| **Product/Business owner** | Xác nhận policy, data class, business impact | Suy kỹ thuật “không alert” là an toàn |
| **Security approver** | Waiver/exception, active scan permission, tier policy | Chấp thuận mơ hồ không expiry |
| **Release owner** | Release decision, rollback, artifact/source correspondence | Bỏ qua mandatory gate không ghi record |
| **Developer** | Phân tích root cause, sửa và giữ regression | Blanket suppression chỉ để giảm noise |

### RACI đơn giản

```text
Activity                  Accountable       Responsible
Service inventory         Service owner     Dev lead + AppSec
Rule/query profiles       AppSec            Detection maintainers
Runner/tool upgrades      Platform owner    DevOps
AuthZ test matrix         Service owner     QA/AppSec
Confirmed finding fix     Service owner     Developer
Risk acceptance           Security approver Service owner + AppSec
Release gate policy       Security approver Platform + service owners
Canary/rollback           Release manager   Platform/DevOps
```

Các vai trò là ví dụ, cần map sang cấu trúc thật. Quan trọng nhất là **một vấn đề phải có owner, quyết định và thời hạn**.

## 9. M0 → M1: bật quan sát có kiểm soát, chưa chặn mọi finding

### Mục tiêu

Thu được **scan outputs đúng và phân loại được**, không tối đa hóa số alerts hay ràng buộc release ngay.

### Gói triển khai ban đầu

1. Phê duyệt source/target inventory và risk tier.
2. Bật Semgrep trên 1–3 pilot repos với ruleset được kiểm và scope xác định.
3. Bật CodeQL cho ngôn ngữ phù hợp nếu repository/platform đáp ứng điều kiện.
4. Tạo CodeQL extraction/database health record (đặc biệt compiled languages).
5. Chạy ZAP **Baseline/passive** trên lab/staging được phép; kiểm scope và request rate.
6. Thu scanner versions, rules/query packs, source/deployment refs.
7. Xuất findings ra nơi restricted; chỉ publish sanitized summary.
8. Có triage queue và phản hồi sớm cho developer.
9. Không yêu cầu “0 findings”; ưu tiên hiểu false positives và detector gaps.
10. Đặt lịch đánh giá lại pilot trước khi mở rộng.

### Cổng tại M1

**Advisory:** job xuất báo cáo và ghi những gì đã kiểm; findings không tự block PR vì chưa hiệu chuẩn. Tuy nhiên một **scope/privacy violation thật** vẫn phải được xử lý theo security/operational policy, không gọi “advisory” để cho phép hành vi nguy hiểm.

### Exit criteria M1

- Tool chạy đúng nguồn/phiên bản/target và output parse được.
- Scan health không bị biến thành findings count 0.
- Có baseline alert list và reviewer/owner.
- Đã xác nhận ít nhất một positive/negative detector fixture.
- Staging target và DAST permission rõ.
- Có scan cost/timing và hạn chế đã ghi.
- Không có raw tokens/secrets xuất public.
- Có runbook khi tool fail và plan chuyển sang M2.

**Chưa đạt M1** nếu chỉ thêm scanner dependency vào CI mà không có output và owner.

## 10. Semgrep tại M1–M2: phạm vi file, rules và kiểm chứng

Semgrep phù hợp làm một trong các detector sớm nhờ khả năng chạy rules theo source trong CI. Tuy nhiên, mỗi profile phải trả lời:

- Những ngôn ngữ/framework nào được parser/rules hỗ trợ?
- Rules được pin từ local revision hay dùng managed config thay đổi theo thời gian?
- Có exclude paths nào vô tình bỏ `security`/`controllers`/`shared wrappers`?
- Scan theo changed files/PR scope hay full source? Findings được hiển thị ở phạm vi nào?
- Có parse errors/skipped targets hoặc limits không?
- Rule đó là syntactic pattern hay có taint/dataflow modeling?
- False positive rate **trên các alerts đã xác minh** là bao nhiêu, có selection bias không?
- Rule IDs/canonical fingerprints ổn định để so before/after không?

### Quy trình onboarding Semgrep

```mermaid
flowchart TD
    A["Approved repo + source inventory"] --> B["Select pinned Semgrep profile"]
    B --> C["Run advisory full baseline"]
    C --> D["Verify required files and rule execution"]
    D --> E["Positive / negative / fail fixtures"]
    E --> F["Triage alerts and adjust rule model"]
    F --> G{"Precision and health acceptable?"}
    G -->|No| H["Refine rules or retain advisory"]
    G -->|Yes| I["PR scanning + candidate gate"]
```

**Không dùng số Semgrep alerts làm mẫu số coverage.** Một file được scan nhưng không có rule thích hợp cho SQLi/framework wrapper vẫn là detector gap.

### Ví dụ lệnh lab mang tính minh họa

```bash
# Chỉ chạy trong source repository được phép, có rules đã review.
semgrep --version
semgrep scan \
  --config ./rules/security \
  --json --output restricted-semgrep-summary.json \
  ./services/orders-api/src
```

Lệnh này không tự chứng minh output đã hợp lệ. Phải kiểm report schema, selected targets, skipped targets, rules loaded và job exit status. **Không nhầm `semgrep scan` với mọi tính năng enterprise-managed/differential scan**; thao tác cụ thể phụ thuộc sản phẩm, license, config và version.

## 11. CodeQL tại M1–M2: mặc định trước, tùy chỉnh khi thật sự cần

CodeQL có **default setup** và **advanced setup** trên các môi trường GitHub phù hợp, với khả năng chọn ngôn ngữ và query suites. Với compiled languages như Java/Kotlin, **build mode/extraction** có thể ảnh hưởng độ đầy đủ của source được phân tích.

### Cách triển khai theo năng lực

| Giai đoạn | Mục đích | Điều cần kiểm |
|---|---|---|
| M1 | Bật analysis cho ngôn ngữ được hỗ trợ, xem output | Supported languages, default queries, database health |
| M2 | Kiểm source inventory/build mode và query suites | Required modules, skipped/generated code, query execution |
| M3 | Bổ sung custom models/queries cho wrappers quan trọng | Source/sink/sanitizer correctness, fixture tests |
| M4 | Quản lý query packs và upgrades có kiểm chứng | Lockfile, provenance, detector drift, rollback |

### Mẫu đánh giá

```yaml
# Measurement manifest, không phải CodeQL workflow.
codeql:
  service: orders-api
  language: java-kotlin
  setup_type: TO_RECORD
  build_mode: TO_RECORD
  query_suite: TO_RECORD
  source_commit: TO_RECORD
  required_modules:
    - orders-controller
    - orders-service
    - orders-security
    - orders-export
  verified_modules: TO_VERIFY
  extraction_errors: TO_REVIEW
  executed_queries: TO_VERIFY
  result_format: SARIF
  status: NOT_EVALUATED
```

**Một job CodeQL exit 0 không đương nhiên chứng minh required Java modules có trong database.** Với risk tier cao, cần đối chiếu expected source/modules, query pack và extraction logs. Nếu muốn mở rộng từ `default` sang `security-extended`, hãy xem detector profile thay đổi, expected false positives/triage load và version trước khi nâng thành hard gate.

## 12. ZAP tại M1–M2: passive trước, authenticated coverage có approval

Theo tài liệu chính thức, **ZAP Baseline Scan** thường chạy spider rồi hoàn tất passive scanning và xuất cảnh báo. Nó **không thực hiện các active attack checks theo cách Full Scan**, nhưng spider vẫn tạo HTTP requests, có thể chạm routes có side effects nếu ứng dụng thiết kế không an toàn.

### Lộ trình DAST

1. **M1:** xác minh origin/scope, passive Baseline, HTTP security headers/cookies/response classes trên lab/staging.
2. **M2:** import API inventory/OpenAPI khi phù hợp, thêm guided browser journeys và test authentication health, theo dõi required route cases.
3. **M3:** có approved access-control/API invariants, dùng test accounts/objects, chạy DAST mở rộng hoặc active checks **chỉ trong cô lập và có phép**.
4. **M4:** scan schedules theo tier, policy-as-code cho allowed contexts, egress/rate monitoring, differential coverage và canary updates.

### Không tự tăng DAST scope để đạt KPI

| Hành động | Vì sao không làm tùy tiện |
|---|---|
| Bật active ZAP trên production | Có thể gây tải, side effects hoặc phá dữ liệu |
| Tăng spider depth vô hạn | Có thể gặp pagination/infinite paths |
| Dùng account thật | Có nguy cơ lộ customer data/credentials |
| Nhập mọi URL mà crawler tìm thấy | Có thể có third-party/out-of-scope redirects |
| Chạy lúc peak production | Có thể ảnh hưởng tính sẵn sàng |
| Log đầy đủ HTTP messages công khai | Dễ phát tán tokens/PII |

Nếu không thể mở rộng an toàn, **ghi coverage gap và kế hoạch test bù**. KPI không tạo quyền kiểm thử vượt phạm vi.

## 13. DAST coverage trưởng thành: route không đủ, phải có actor/state

Đếm 100 URLs không thay được câu hỏi “người dùng B có thể sửa object của A không?”.

### Mẫu số theo hợp đồng

Định nghĩa một test case là tổ hợp:

```text
environment + deployment artifact
+ HTTP method + route template
+ actor/role + active tenant
+ resource ownership/object class
+ workflow state
+ security invariant
```

Ví dụ `GET /api/orders/{id}`:

| Case | Actor | Object | State | Expected |
|---|---|---|---|---|
| `D-01` | buyer-A1/T1 | own 101 | DRAFT | ALLOW |
| `D-02` | buyer-A2/T1 | A1's 101 | DRAFT | DENY |
| `D-03` | buyer-B1/T2 | T1's 101 | DRAFT | DENY |
| `D-04` | anonymous | 101 | DRAFT | AUTH_REQUIRED |
| `D-05` | buyer-A1/T1 | own 101 | APPROVED | READ according to policy |

**ALWAYS test ALLOW health trước DENY.** Nếu cả A1/A2/B1 đều gặp 401 do test session hết hạn, kết quả “tất cả bị chặn” **không chứng minh authorization đúng**. Với mutations, so state/DB/async side effects, không chỉ HTTP status.

### Coverage khác pass rate

- **Coverage:** `verified-required-cases / approved-required-cases`.
- **Pass rate:** `cases satisfying expected security invariant / cases validly executed`.
- Một case **không chạy** không được coi PASS.
- Case ngoài approved inventory không được tự động thêm vào scope scan trước khi review.
- “0 alerts” từ ZAP passive không là bằng chứng BOLA/SQLi/XSS coverage toàn bộ.

## 14. Độ bao phủ và độ nghiêm của gate phải tiến cùng nhau

Một chiến lược phổ biến nhưng nguy hiểm là chặn mọi PR từ ngày đầu khi scanner chưa đủ coverage hoặc rule chưa được kiểm chứng.

```mermaid
flowchart LR
    A["M1: nhìn thấy findings"] --> B["M2: kiểm chứng coverage/health"]
    B --> C["M3: chặn rủi ro theo policy"]
    C --> D["M4: tối ưu theo tier và feedback"]
    E["Cảnh báo chưa được triage"] --> F["Không vội biến thành gate chặn"]
    G["Scanner/target thiếu"] --> H["Không gọi 0 alerts là PASS"]
```

**Bốn tình huống khác nhau:**

| Coverage | Enforcement | Nhận định |
|---|---|---|
| Thấp, chưa đo đủ | Advisory | Có thể phù hợp M1 nếu công khai gaps |
| Thấp, gate rất nghiêm | Hard block mọi severity | Dễ tạo false confidence, bypass và fatigue |
| Cao, chỉ advisory mãi | Không bao giờ block confirmed risks | Có thể để rủi ro thật trôi vào production |
| Cao và có quality checks | Risk-based enforcement | Đích triển khai khi đủ evidence |

Điều kiện mở gate không chỉ là có file workflow. Phải có **source/route inventory, detector fixtures, reviewer workflow, time budget, exception policy, ownership và rollback**.

## 15. M1 → M2: chuyển từ “scan được” sang “scan đáng tin”

### Việc bắt buộc để đạt tính lặp lại

1. Shared CI template hoặc reusable workflow với tool/ruleset versions được kiểm soát.
2. Mỗi service có source/module/language inventory và expected targets.
3. Semgrep rules và CodeQL query packs được quản lý theo code review.
4. Mỗi detector quan trọng có **positive, negative và failure fixtures**.
5. CodeQL extraction/build modes và mandatory query execution được xác minh.
6. ZAP Context/allowlist, passive queue, auth/session health được ghi.
7. API actor/role/state coverage dựa vào inventory độc lập với crawler.
8. Report schema, raw evidence privacy và sanitized summary ổn định.
9. Findings được normalize/dedupe, có owner/triage status.
10. Scanner outage có runbook, chứ không gắn `continue-on-error` để xanh giả.
11. Có hệ thống exception/waiver hẹp, có expiry và approver.
12. Có giám sát scan time, queue, memory và chi phí vận hành.

### Exit criteria M2 — bằng chứng mẫu

| Điều kiện | Bằng chứng |
|---|---|
| Repeatability | Hai runs cùng snapshot/rules không khác bất thường |
| SAST source health | Không bỏ required modules hoặc quan trọng được report là gap |
| Rule execution | Mandatory groups chạy và fixtures đạt |
| DAST health | Test sessions, discovery, passive queue, scopes có evidence |
| Findings | Alerts được phân loại TP/FP/inconclusive theo review |
| Privacy | Reports chứa HTTP/source details ở restricted storage |
| Operations | Time budgets, retry, escalation và ownership |
| Coverage gaps | Có gap ledger, owner, deadline, risk-tier mapping |

**“Tất cả jobs chạy xong” không tự là “M2 đạt”.** Một run chỉ thấy trang login hoặc chỉ parse 7/10 modules là scan incomplete, không thể dùng để đẩy maturity lên.

## 16. PR scan, full scan, periodic và fix verification phục vụ mục tiêu khác nhau

| Cách chạy | Thời điểm | Lợi ích | Phần cần bổ sung |
|---|---|---|---|
| PR SAST nhanh | PR | Phản hồi sớm, thời gian ngắn | Full source/mô hình ngoài diff |
| Full SAST | Lịch và release milestones | Thấy legacy/incremental coverage gaps | Baseline/triage load |
| DAST passive smoke | Sau staging deployment | Header/cookie/HTTP issues | Active security + business invariants |
| Authenticated API tests | Staging, PR preview phù hợp | ALLOW/DENY/role-state oracle | Other runtime classes |
| Approved active DAST | Staging cô lập, theo tier | Một số dynamic vulnerability classes | Không thay manual business authZ |
| Fix regression | Trên patched commit/artifact | Chứng minh root cause được sửa | Không thay full program coverage |

### Ba định nghĩa PR SAST dễ bị trộn

- **Changed lines:** chỉ những dòng thay đổi.
- **Changed files:** phân tích toàn file có thay đổi.
- **Full analysis + PR-scoped reporting:** detector phân tích rộng nhưng UI chỉ hiện relevant PR findings.

Không suy phạm vi phân tích từ số findings hiện trên PR. Đọc scanner manifest và mode đang dùng.

### Full scan nên được kích hoạt lại khi nào?

- Thay rule/query pack, parser/CLI/extractor.
- Có ngôn ngữ/module/shared wrapper mới.
- Nâng framework hoặc đổi source/sink model.
- Auth/session/crawler/browser journey thay.
- Phát hiện incident/false negative trong code cũ.
- Đã lâu không có healthy run trên đúng build.
- Muốn chuyển một service lên gate nghiêm hơn.

**PR scan nhanh và periodic full scan bổ sung cho nhau**, không phải hai cách gọi cùng một phép đo.

## 17. Dùng threat-to-control matrix để mở rộng chiều sâu

Không đánh dấu SQLi “covered” chỉ vì có một rule chung tên `sql-injection` hoặc ZAP passive chạy hết queue.

| Security invariant | SAST evidence | Runtime/DAST evidence | Giới hạn cần ghi |
|---|---|---|---|
| HTTP input không đổi SQL syntax | Semgrep taint/JDBC, CodeQL dataflow | Synthetic API test | Custom wrappers/sanitizers |
| Buyer-B không đọc object A | AuthZ helper/policy review | A1/A2/B1 ALLOW/DENY | Cache, export, background worker |
| Plain text không được HTML render | DOM sink rules | Browser marker test | SPA state/context |
| Token không xuất hiện trong logs | Logger models | Synthetic token canary | External sinks |
| Reset token hết hạn/one-time | Auth/token source code | State-machine tests | Identity provider |
| Sensitive headers/cookies | Config rules | ZAP passive HTTP observations | Browser context |
| File download scoped | Controller/storage policy | Own/other tenant file fixtures | Signed URLs/revocation |
| CSV export không rò cross-tenant | Repository/service source review | Async job/output verification | Queue identity |

Một hàng đạt **có chứng cứ** khi biết phép kiểm nào đã chạy, trên source/deploy artifact nào và oracle ra sao. Đừng cho mỗi tool một tick rồi cộng số tick thành phần trăm bảo mật.

### Thứ tự hợp lý

1. Áp các invariant rủi ro cao cho R1 services trước.
2. Thêm model/rule tùy framework và custom wrappers.
3. Mở rộng required API operations và roles/tenants.
4. Mở rộng workflow state, background jobs và file/GraphQL.
5. Thêm canary tests cho scanner/coverage drift.
6. Đưa những check đủ tin cậy vào hard gate, giữ experimental checks ở advisory.

## 18. Năm cấp enforcement: G0–G4

| Cấp | Ý nghĩa | Khi áp dụng | Quyết định |
|---|---|---|---|
| **G0 – Observe** | Thu kết quả có provenance | M0→M1 | Không block findings |
| **G1 – Advisory** | Findings summary + reviewer queue | M1/M2 | Cảnh báo, deadline triage |
| **G2 – Integrity gate** | Required scanner/test/coverage phải khỏe | M2 | Missing measurements không được PASS |
| **G3 – Scoped hard gate** | Chặn new confirmed policy violations | M3 | Fail trên phạm vi đã hiệu chuẩn |
| **G4 – Release assurance** | G3 + DAST + critical gaps + freshness + exceptions | M3/M4 R1 releases | Quyết định release theo policy |

Không có lộ trình “mọi code security alert đều ngay lập tức chặn”. Đặc biệt, **finding chưa xác minh không đồng nghĩa rủi ro đã confirmed**; nhưng nếu policy đòi review trước release, việc chờ triage có thể là `REVIEW_REQUIRED`.

### Tại sao G2 quan trọng?

Nếu hard gate chỉ kiểm `confirmedHighCount == 0`, một scanner không chạy sẽ có thể tạo report rỗng và làm gate xanh. G2 buộc phải có health/coverage/evidence; **thiếu phép đo không được mặc định là không có rủi ro**.

### Ngoại lệ của enforcement

- Khi organization không có DAST-applicable surface, cần reviewed `NOT_APPLICABLE`, không giả `PASS`.
- Một security hotfix có thể dùng expedited review, nhưng không bỏ supply-chain/scope/secrets controls.
- PR remediation có thể cần cơ chế merge có kiểm soát dù legacy findings còn mở; không bypass logging và approval.

## 19. Trạng thái gate phải có ngữ nghĩa rõ

| Trạng thái nội bộ minh họa | Khi nào | Hành động |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Required checks đạt, không có policy violation | Có thể đi tiếp trong phạm vi đó |
| `BLOCK_SECURITY` | Confirmed violation thuộc required policy | Chặn và tạo remediation |
| `REVIEW_REQUIRED` | Severity cần review, gap quan trọng hoặc waiver hết hạn | Chờ owner/approver |
| `SCAN_INCOMPLETE` | Tool fail/skip/module/route thiếu | Chạy lại, điều tra coverage |
| `AUTH_FAILURE` | DAST chỉ nhận 401/login loop | Sửa test session |
| `REPORT_UNVERIFIED` | Parser/schema/dedupe hỏng | Không sử dụng finding count |
| `SCOPE_VIOLATION` | DAST traffic ngoài authorized target | Dừng scan, báo sự cố |
| `PUBLICATION_BLOCKED` | Raw evidence có secret/PII | Hạn chế quyền/sanitize |
| `NOT_APPLICABLE` | Đã được owner duyệt không áp dụng | Giữ rationale |

Tên trạng thái là **schema bài học**, không phải default exit code của Semgrep/CodeQL/ZAP.

### Giữ mọi lý do khi nhiều sự cố

Một scan có thể có **confirmed critical** và đồng thời thiếu CodeQL module. Không cho `BLOCK_SECURITY` che `SCAN_INCOMPLETE`; cả hai cần được lưu trong manifest và risk decision.

## 20. Gate pseudocode: unknown không bị hiểu thành zero

```javascript
// Educational pseudocode: use a trusted, schema-validated manifest.
function decideGate(m) {
  if (m === null || typeof m !== "object") {
    return { decision: "NOT_APPROVED", reasons: ["INVALID_MANIFEST"] };
  }

  const reasons = [];
  for (const key of [
    "confirmedPolicyViolations",
    "criticalEvidenceGaps",
    "reviewPendingHigh",
    "expiredWaivers"
  ]) {
    if (!Number.isInteger(m[key]) || m[key] < 0) {
      reasons.push("INVALID_OR_MISSING_METRIC:" + key);
    }
  }

  if (m.scopeApproved !== true) reasons.push("SCOPE_NOT_APPROVED");
  if (m.sanitizedSummary !== true) reasons.push("PUBLICATION_BLOCKED");
  if (m.requiredSastHealth !== "PASS" ||
      m.requiredDastHealth !== "PASS" ||
      m.requiredTestHealth !== "PASS") {
    reasons.push("SCAN_OR_TEST_INCOMPLETE");
  }
  if (m.artifactMatchesRelease !== true) {
    reasons.push("ARTIFACT_MISMATCH");
  }
  if (m.confirmedPolicyViolations > 0) {
    reasons.push("BLOCK_SECURITY");
  }
  if (m.criticalEvidenceGaps > 0 || m.reviewPendingHigh > 0 ||
      m.expiredWaivers > 0) {
    reasons.push("REVIEW_REQUIRED");
  }
  return {
    decision: reasons.length ? "NOT_APPROVED" : "PASS_WITHIN_SCOPE",
    reasons
  };
}
```

**Đây là mã mô phỏng, không phải policy engine production.** Input phải đến từ trusted scanner/test manifest, không được để người mở PR tự đặt `requiredSastHealth=PASS`. Với một loại check `N/A`, dùng quy tắc owner-approved applicability riêng. Timeout, missing report, null counters, schema mismatch hoặc unaudited waiver phải được xử lý **trước khi** có thể PASS.

### Cách xử lý scanner outage

Có thể thu diagnostics khi scanner fail, nhưng **final required gate không được xanh**. Nếu có emergency override, phải có actor được phân quyền, documented rationale, expiry, compensating controls và hậu kiểm; không áp `continue-on-error` như giải pháp thường xuyên.

## 21. Triage trước khi block: cần owner và trạng thái evidence

```mermaid
flowchart TD
    A["Scanner alert"] --> B["Check source/target/rules health"]
    B --> C["Dedupe into canonical root cause"]
    C --> D["Verify code path or runtime behavior"]
    D --> E{"Evidence đủ chưa?"}
    E -->|No| F["NEEDS_VERIFICATION + owner"]
    E -->|Yes| G{"Vi phạm policy?"}
    G -->|No| H["FALSE_POSITIVE + rationale"]
    G -->|Yes| I["CONFIRMED + severity/context"]
    I --> J["Fix / mitigate / approved acceptance"]
    J --> K["Retest and close with evidence"]
```

Finding record nên có: service + source/deployment digest; tool/rule/query ID; root cause; source/sink path; affected actor/route/state; evidence; owner; decision; severity/risk rationale; code fix/regression refs; exception nếu có; timestamp. **Không dùng severity tool làm xác suất khai thác**.

### Số lượng findings không phải mục tiêu duy nhất

Một rule mới có thể làm backlog tăng vì phát hiện lỗ hổng cũ. Điều cần hỏi là *new-by-detector hay new-by-code? Có thể xác minh không? Impact và remediation ra sao?* Tắt rule để số lượng giảm không chứng minh sản phẩm an toàn hơn.

## 22. False positives: giữ detection, giảm noise theo fixture

Nếu một rule gây nhiều alerts sai, quy trình nên là:

1. Chọn mẫu findings có provenance, ghi rule/query version.
2. Xác minh source/sink/trust boundary hoặc runtime behavior.
3. Tách **true positive, false positive, inconclusive**.
4. Bổ sung positive fixtures để không mất khả năng bắt lỗi thật.
5. Bổ sung negative fixtures để giảm matches sai.
6. Điều chỉnh custom model/sanitizer/wrapper rules có review.
7. Triển khai profile mới ở advisory/shadow trước.
8. Tính effort triage và so với baseline, có escalation/rollback khi nhiễu tăng.
9. Không blanket-ignore entire rule class chỉ vì deadline.
10. Nếu gặp confirmed issues, xử lý độc lập với việc tool rule cần cải thiện.

### Cẩn trọng với công thức

\[
\mathrm{FP\ share\ among\ verified\ alerts}=\frac{FP}{TP+FP}
\]

Khác với statistical `FPR = FP/(FP+TN)`, vốn cần bộ negative cases có nhãn. Recall `TP/(TP+FN)` không xác định khi không biết FN. **Đừng công bố 99% detector recall từ con số PR alerts.**

## 23. Baseline/new-code gate và legacy risks là hai luồng riêng

Chặn mọi legacy High trên mọi PR có thể khiến nhóm không merge được cả bản sửa bảo mật; chỉ gate new code thì nợ legacy vẫn tồn tại. Giải pháp là **tách sổ**:

| Sổ | Nội dung | Quyết định |
|---|---|---|
| New-code gate | Findings mới liên quan code/change theo policy | Có được merge PR không? |
| Legacy risk backlog | Confirmed existing issues, owner và SLA | Khi nào sửa/mitigate/accept? |
| Evidence gap register | Modules/routes/CWE chưa có phép đo hợp lệ | Khi nào thu evidence bổ sung? |

### Phân loại delta

- `NEW_BY_CODE`: root cause mới gắn với source change.
- `NEW_BY_DETECTOR`: query/rule mới tìm vấn đề cũ.
- `NEW_BY_COVERAGE`: scanner mới thấy module/route trước đây không đến.
- `CHANGED_CLASSIFICATION`: detector severity/ID thay.
- `NOT_REOBSERVED`: alert mất khỏi run mới, chưa rõ vì sao.
- `FIXED_VERIFIED`: root cause đã sửa, regression và scan health đạt.

**Không đóng finding cũ chỉ vì query suite đổi hoặc source root bị exclude.** Full scans theo lịch giúp kiểm soát những thay đổi mà PR-only gate không quan sát.

## 24. Exception và waiver phải giới hạn phạm vi và có ngày hết hạn

Một tổ chức ở M3/M4 cần cơ chế **quản lý rủi ro được chấp thuận**, thay vì áp quy tắc `ignore until forever` trong config.

### Record mẫu

```yaml
# Schema nội bộ minh họa; không phải waiver của tool cụ thể.
waiver_id: SEC-EXCEPTION-021
service: orders-api
finding_ref: SEC-ORDERS-044
environment_scope: production-service
affected_code_ref: approved-commit
reason: "Legacy issue awaiting remediation"
compensating_controls:
  - "Verified gateway restriction"
  - "Restricted output visibility"
risk_owner: orders-service-owner
security_approver: PENDING
created_at: "YYYY-MM-DD"
expires_at: "YYYY-MM-DD"
review_triggers:
  - "Affected route becomes public"
  - "New detector evidence"
  - "Compensating control changes"
decision: NOT_APPROVED
```

### Governance tối thiểu

- **Không** cho PR author cấp waiver của chính mình mà không có reviewer phù hợp.
- Scope theo finding/root cause, service, artifact và thời hạn.
- Compensating controls phải có **evidence**, không chỉ tên giải pháp.
- Khi waiver hết hạn, gate trả `EXCEPTION_REVIEW` hoặc block theo policy.
- Waiver một vulnerability **không thể thay** approval quét DAST trên một host mới.
- Waiver cho scanner outage là **operational/evidence exception** với quy trình khác, không gắn sai thành “rủi ro đã được chấp nhận”.
- History phải được lưu để audit và không xóa legacy risk khỏi risk ledger.

Một cổng không có waiver policy làm đội tìm cách bypass ngầm. Một cổng có waiver không giới hạn lại không có tác dụng quản trị. **Cả hai đều không đạt maturity.**

## 25. Khi bật SAST gate: điều kiện theo rule class và tier

### Bộ điều kiện để nâng một rule từ advisory thành blocking

1. Rule/query **đúng loại vulnerability** cần ngăn theo threat model.
2. Source targets và required languages không thiếu.
3. Positive fixture phát hiện lỗi thật đã biết.
4. Negative fixture không tạo false positives trọng yếu.
5. Failure control khiến lỗi parse/skip làm gate không PASS.
6. Results đã được triage trong pilot đủ để ước tính operational noise.
7. Có fix guidance cho developer, không chỉ thông báo `High`.
8. Có owner, issue route, SLA và rollback khi rule update.
9. Không thể sửa cùng lúc workflow, rule expectations và gate để tự tạo PASS mà không review.
10. Có baseline policy cho legacy findings và periodic full scans.

### Mẫu policy theo tier — số ngưỡng chỉ là ví dụ

| Mức | R1 critical service | R2 high service | R3 standard service |
|---|---|---|---|
| M1 | Semgrep+CodeQL advisory | Pilot Semgrep | Pilot phù hợp stack |
| M2 | Mandatory SAST health + weekly full | Required source health + scheduled full | Advisory + scan reliability |
| M3 | G3 với new confirmed High/Critical + security regressions | G2 và G3 ở rule classes đủ tin cậy | G2 hoặc G1 theo policy |
| M4 | G4 release assurance + drift review | Staged G3/G4 theo exposure | Adaptive cadence và validated exclusions |

Không dùng bảng này để mặc định tất cả R1 phải chạy **một suite duy nhất**; khả năng của CodeQL/Semgrep phụ thuộc ngôn ngữ, config và codebase. Cách mở rộng đúng là giữ mandatory threat invariants và chọn công cụ/check phù hợp từng service.

### Chọn CodeQL query suite

Query suites `default`, `security-extended` và các custom packs có mục đích khác nhau. Tăng breadth thường tăng lượng tín hiệu nhưng có thể làm review load tăng. Để nâng profile, chạy **canary/shadow**, so trên cùng source snapshot, phân loại new-by-detector trước khi nâng kết quả thành required gate.

## 26. Khi bật DAST gate: điều kiện rõ ràng cho target, session và scope

Một gate DAST đáng tin **không chỉ hỏi số alerts High**. Nó phải kiểm:

| Nhóm | Câu hỏi buộc trả lời |
|---|---|
| Permission | Host/origin/method/active mode đã được phê duyệt? |
| Deployment | Đúng staging digest, release candidate và config? |
| Authentication | Test identities có login thành công trên protected ALLOW routes? |
| Discovery | Required API methods/roles/states được tiếp cận? |
| Execution | Spider, active scan nếu có, passive queue hoàn tất? |
| Rate/side effects | Số request, response errors và mutations trong budget? |
| Report | Parser/schema valid, raw HTTP evidence restricted? |
| Invariants | ALLOW/DENY/DB side effects theo oracle nghiệp vụ? |
| Findings | Cảnh báo mới có được triage với source/runtime evidence? |
| Freshness | Run đủ mới cho artifact đang release? |

### Không nâng active DAST trên production chỉ để đạt maturity

Giai đoạn cao hơn có thể cần phép kiểm rộng hơn, nhưng **môi trường cô lập và permission** vẫn là yêu cầu. Một chương trình có authenticated API tests + ZAP passive khỏe trên staging thường đáng tin hơn chương trình active scan trên production nhưng không kiểm scope và không biết quyền người dùng.

### Phân biệt các kết luận

```text
ZAP process exit 0 + passive queue complete
  ⇒ passive processing hoàn tất trên traffic đã thấy

ZAP process exit 0 + only /login discovered
  ⇒ DAST authenticated coverage chưa đạt

Authorized active scan finds High alert
  ⇒ DETECTED_UNVERIFIED, cần xác minh context

API A1/A2/B1 tests with valid sessions + expected DENY
  ⇒ evidence cho invariant trong đúng actor/object/state

No alerts + no critical coverage gaps + approved detector profile
  ⇒ NO_FINDING_WITHIN_SCOPE, không là "không có lỗ hổng"
```

Mọi gate dùng raw ZAP report cần kiểm privacy: cookies, tokens và sensitive query values có thể nằm trong HTTP evidence.

## 27. Phân tầng pipeline để feedback nhanh và release vẫn có evidence

```mermaid
flowchart TD
    A["Pull request"] --> B["Fast tests + PR SAST"]
    B --> C{"PR gates?"}
    C -->|Fail| X["Fix / review"]
    C -->|Pass| D["Merge + full SAST when required"]
    D --> E["Build artifact + isolated staging"]
    E --> F["Auth/role/API/browser contract tests"]
    F --> G["ZAP passive / approved active plan"]
    G --> H["Normalize + compare findings"]
    H --> I{"Release evidence and policy?"}
    I -->|No| Y["REVIEW / BLOCK / INCOMPLETE"]
    I -->|Yes| J["Release approval"]
    J --> K["Periodic full scans + drift monitoring"]
```

### Contract của từng tầng

| Tầng | Input | Output | Không được suy |
|---|---|---|---|
| PR SAST | PR commit, approved rules | Code findings + source health | Full legacy coverage |
| Full SAST | Merged/release source | Comprehensive supported source analysis | Runtime accessibility |
| Staging deploy | Signed artifact/config | Running candidate | Auth/roles hoạt động |
| Auth/contract | Test users/fixtures | ALLOW/DENY/state evidence | Mọi CWE được kiểm |
| ZAP | Authorized target/context | HTTP alerts + scan health | Business oracle hoàn chỉnh |
| Evidence normalizer | Trusted outputs | Canonical findings + gaps | “0” khi input lỗi |
| Release gate | Artifact + policy/waivers | PASS/BLOCK/REVIEW | An toàn ngoài tested scope |

**Không đồng nhất một job kiểm thử CI với quyết định release.** PR stage có thể PASS_WITHIN_SCOPE nhưng release stage thiếu authenticated DAST, lúc đó release vẫn `REVIEW_REQUIRED`.

### Mẫu pipeline dạng khai báo

```yaml
# Conceptual orchestration, không phải GitHub/GitLab CI syntax.
pipeline:
  pull_request:
    required:
      - compile_and_unit_tests
      - mandatory_source_inventory
      - semgrep_approved_profile
      - codeql_if_applicable
      - pr_evidence_normalizer
    advisory:
      - candidate_rules_shadow_scan
  merge_or_schedule:
    required:
      - full_source_inventory
      - full_sast_scan
      - detector_drift_comparison
  staging:
    required_for_R1:
      - approved_deployment_digest
      - synthetic_auth_and_state_controls
      - zap_passive_safe_scope
      - required_api_matrix
  release:
    required:
      - trusted_manifest_integrity
      - confirmed_risk_policy
      - critical_gap_policy
      - signed_waiver_check
      - report_privacy_check
```

Pipeline trên mô tả **quyết định kiến trúc**, không thể copy làm một workflow runnable. Tên scanner jobs, tool versions, token permissions và audit integration phải được triển khai thực trong CI đã được duyệt.

## 28. Một ví dụ GitHub Actions tối thiểu — chỉ cho M1/M2 lab

Một workflow chỉ chạy Semgrep local rules và unit tests có thể là điểm khởi đầu. Ví dụ **chủ ý không khẳng định triển khai đầy đủ CodeQL/ZAP**:

```yaml
# SKELETON for a lab repository, NOT a production security gate.
name: security-pilot

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  pilot:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Show required toolchain
        run: |
          java -version
          semgrep --version
          # Scanner must be provisioned from an approved/pinned runner image.
          # The command above fails if Semgrep is not installed.

      - name: Test application
        run: |
          ./mvnw -B test

      - name: Run approved local Semgrep rules
        run: |
          semgrep scan --config ./rules/security \
            --json --output restricted-semgrep.json ./src/main/java

      - name: Do not claim release assurance
        run: |
          echo "SAST pilot only: CodeQL, DAST and release gates separate"
```

### Trước khi dùng thật, cần gì?

- **Provision Semgrep CLI** theo runner image/package lock; ví dụ không có bước install.
- Project phải có Maven Wrapper và Java version tương thích.
- GitHub Actions `uses: ...@v4` trong ví dụ chưa pin SHA; tổ chức có thể yêu cầu immutable refs.
- Có `rules/security` đã review, test fixtures và approved source inventory.
- Cần scanner health/target verification; **JSON có tồn tại không chứng minh đầy đủ**.
- Không upload `restricted-semgrep.json` công khai khi chưa sanitize.
- Thêm CodeQL theo cách cấu hình GitHub phù hợp (default/advanced setup), kiểm language/build/query health.
- Tách ZAP sang staging job có network scope, synthetic identities và permission.
- Cài policy gate độc lập để xử lý `SCAN_INCOMPLETE`/`REPORT_UNVERIFIED`.
- CI chạy code từ PR không đáng tin thì không đưa privileged credentials vào runner.
- Không dùng một job pilot làm bằng chứng rằng R1 release đã qua G4.

## 29. M2 → M3: điều kiện thực tế trước khi chuyển findings thành hard gate

Một quyết định promote gate nên là **sự kiện có người phê duyệt**, kèm thông số trước–sau:

### Phiếu sẵn sàng

| Câu hỏi | Evidence cần |
|---|---|
| Required source/language modules có đầy đủ? | Scan manifests, extraction/parsing logs |
| Detector này thực sự tìm được CWE mục tiêu? | Positive fixture trên vulnerable lab case |
| Detector không báo sai trường hợp an toàn đại diện? | Negative fixture, FP triage |
| Failures làm gate fail-closed? | Missing module, parser/schema failure controls |
| Độ nhiễu có trong ngưỡng xử lý của nhóm? | Review minutes/case, open queue age |
| Developer biết sửa không? | Runbook/fix patterns, contact owner |
| Baseline legacy và new-code policy đã rõ? | Canonical backlog + gate policy |
| Trường hợp exception có cơ chế hợp lệ? | Approver, expiry, audit |
| Có rollback khi rule/query pack update? | Pinned old versions, canary |
| CI latency đủ tốt? | P50/P90 durations, failure budgets |
| Có review độc lập trước khi promote? | Release/AppSec approval record |

### Quyết định mẫu

```yaml
# Internal approval record.
gate_id: R1-SAST-NEW-CODE-HIGH
candidate_policy_revision: policy-003
service_tier: R1
scope: new-code
mandatory_detectors:
  - semgrep-pinned-profile
  - codeql-approved-suite
evidence:
  positive_negative_fixtures: PASS_IN_LAB
  source_coverage: TO_VERIFY
  report_schema: TO_VERIFY
  triage_capacity: TO_REVIEW
  rollback_ref: approved-baseline-profile
approvals:
  appsec: PENDING
  platform: PENDING
  service_owner: PENDING
decision: NOT_APPROVED
```

**Nhãn `PASS_IN_LAB` là dữ liệu ví dụ, không phải phép kiểm đã thực hiện trong nhiệm vụ soạn tài liệu.**

## 30. M3 → M4: từ gate tĩnh sang vòng lặp học hỏi liên tục

M4 không chỉ có thêm rules và thêm job. Nó cần kiểm soát các thay đổi trong **bản thân năng lực quan sát**:

- Detector/query upgrades có **canary/rollback**.
- Source/module/route inventories thay đổi được phát hiện.
- Auth/SPA browser journeys được theo dõi về coverage, không chỉ status.
- Service-level risk tier quyết định cadence mà không làm mất mandatory critical invariants.
- Findings delta được phân loại **new-by-code/detector/coverage**, không nhìn raw count.
- Tự động tạo ticket/gap khi mandatory test chưa chạy.
- Suppressions/waivers được nhắc review trước expiry.
- DAST requests/rate/egress được giám sát để không vượt permission.
- Incident và false negatives sinh thêm **regression fixtures**.
- Developer feedback làm thay đổi rule/model, không chỉ tắt tool.
- Có audit cho mọi lần gate override và release decision.
- Tổ chức đo **khả năng phát hiện và xử lý thật**, không tối ưu cosmetic pass rate.

### M4 có cần automation 100%?

Không. Một số business authorization/cryptography/incident decisions phải có human review. Maturity nằm ở việc **biết chỗ nào tự động hóa đáng tin và chỗ nào cần con người**, với nguồn bằng chứng và thời hạn rõ.

## 31. Rollout canary, shadow và rollback cho chính quality gate

Chuyển một rule ở M1/G1 sang M3/G3 ngay trên toàn bộ monorepo có thể gây **false-positive storm**, làm tắc CI.

### Kế hoạch staged rollout

```mermaid
flowchart TD
    A["New detector/gate candidate"] --> B["Offline fixtures + source snapshot"]
    B --> C{"Positive/negative/failure tests PASS?"}
    C -->|No| D["Refine or reject"]
    C -->|Yes| E["Shadow scan 1 pilot service"]
    E --> F{"Triage + time/coverage acceptable?"}
    F -->|No| D
    F -->|Yes| G["Canary required on 1 R1 repo"]
    G --> H{"Stable outcomes and no privacy/scope issue?"}
    H -->|No| I["Rollback gate profile, retain findings"]
    H -->|Yes| J["Expand group by group"]
    J --> K["Review drift after rollout"]
```

### Rollback không đồng nghĩa xóa phát hiện thật

Nếu một rule mới tìm ra genuine token leak, rồi nhóm phải rollback rule vì performance/FP issue, **finding đã confirmed vẫn phải ở risk backlog**. Rollback tool/profile không sửa được lỗi ứng dụng.

### Một canary tối thiểu nên ghi

- Candidate và baseline immutable versions/digests.
- Source snapshot, rule/query pack revision.
- Required target/source/route coverage.
- Positive/negative fixture outcomes.
- Tool runtime, memory, timeout.
- FP share trên sample được triage.
- Scope/privileged access/privacy.
- Owner approval, stop criteria và rollback command/reference.
- Outcome cuối và action items.

## 32. Kế hoạch 30–60–90 ngày cho một tổ chức bắt đầu từ M0/M1

Các mốc dưới đây là **một ví dụ**, không phải SLA hoặc bảo đảm mọi đội sẽ lên M3 trong 90 ngày. Tổ chức có nhiều legacy monorepos, regulated data hay môi trường phức tạp có thể cần nhiều vòng.

### Ngày 1–30: Inventories và pilot

| Công việc | Người giữ trách nhiệm | Bằng chứng cần |
|---|---|---|
| Chọn R1/R2/R3 tiers | Security + service owners | Approved tier criteria |
| Chụp source/API/role inventory | Dev lead + QA | Manifest và known gaps |
| Chọn 1–3 pilot services | AppSec + platform | Scope và approvals |
| Bật Semgrep rules pilot | AppSec | Ruleset ref + output health |
| Bật CodeQL nếu đủ điều kiện | Platform + AppSec | Language/query/build manifest |
| ZAP passive lab/staging | QA/AppSec | Target/scope/queue/HTTP health |
| Tạo triage queue/canonical IDs | Security operations | First reviewed findings |
| Đo CI time/cost | DevOps | Baseline p50/p90 timing |
| Kiểm raw artifact privacy | Security | Sanitized reporting design |

**Exit để bước sang 31–60:** M1 đạt ở pilot; không chỉ có scanner configured mà có run logs, owners, scan manifests và approved target inventory.

### Ngày 31–60: Chuẩn hóa và mở rộng có kiểm chứng

| Công việc | Điều kiện |
|---|---|
| Tạo shared templates/version pins | Không nâng scanner ngầm mỗi run |
| Source/route health checker | Detect skipped modules và all-login DAST |
| Security detector fixtures | Positive/negative/failure controls cho CWE trọng yếu |
| API test matrix A1/A2/B1 | Synthetic authZ oracle có ALLOW + DENY |
| Baseline + legacy backlog | Không xóa existing confirmed risks |
| Policy for soft/integrity gate | Required evidence errors không PASS giả |
| Triage guidelines | TP/FP/inconclusive, ownership, deadline |
| Documentation/onboarding | Developer tự nhận report và sửa được |
| Canary 1–2 new services | Chỉ promote sau review coverage/cost |

**Exit:** M2 ở pilot và có thể onboard thêm service bằng cùng quy trình, thiếu coverage được phát hiện tự động hoặc qua checklist reviewer.

### Ngày 61–90: Risk-based enforcement

| Công việc | Điều kiện |
|---|---|
| Canaried G2 required integrity | Health/coverage/report parser không bị bypass |
| Shadow G3 candidate rules | FP cost và positive/negative fixtures đủ |
| Chọn policy risk thresholds | Business/AppSec approval và clear exceptions |
| Enable G3 ở limited R1 scope | Chỉ confirmed/policy-eligible risk |
| Release staging G4 trial | Authenticated tests, passive ZAP, artifact match |
| Incident/false-negative feedback | Thêm regression, không giấu fail |
| Reviewer dashboard | Confirmed issues + gaps + accepted risks |
| Quarterly follow-up planning | Residual backlog, adoption to next teams |

**Exit:** Không phải “mọi service đã M3”, mà là **ít nhất một service eligible đã có một gate enforceable đủ bằng chứng**, và có playbook mở rộng không tạo false confidence. Nếu chưa đủ, tiếp tục M2; không gắn nhãn M3 để kịp ngày.

## 33. Ưu tiên rollout theo risk và năng lực vận hành

Một score để xếp service ưu tiên có thể dựa trên:

- **External exposure:** public API vs internal-only.
- **Data sensitivity:** identity, payment, cross-tenant records.
- **Business criticality:** downtime/recovery impact.
- **Change velocity:** số PR/releases, nhu cầu feedback nhanh.
- **Current blind spots:** chưa có CodeQL extraction, thiếu authenticated DAST.
- **Exploit/security history:** findings/incident patterns thực tế.
- **Owner readiness:** có test fixtures, staging, reviewer hay chưa.
- **Tool compatibility:** languages, runner/build requirements.
- **Expected onboarding cost:** CI runtime/triage load.
- **Compliance/contractual obligations:** các yêu cầu không được miễn chỉ vì score thấp.

### Ma trận ưu tiên minh họa

| Service | Risk tier | Gaps hiện tại | Đề xuất |
|---|---|---|---|
| Identity API | R1 | Chưa có token lifecycle regression | Ưu tiên contract tests + SAST |
| Orders API | R1 | Thiếu cross-tenant DAST cases | Ưu tiên A1/A2/B1 tests trước active scanning |
| Report Worker | R2 | CodeQL job không include worker module | Sửa extractor/source inventory |
| Public Catalog | R3 | HTTP headers chưa quan sát | ZAP passive pilot |
| Static docs | R3 | Không có application API | Review applicability/N/A, SAST phù hợp source |

Không dùng điểm số tùy tiện để **tự suy xác suất bị khai thác**. Nếu có weighted prioritization, công bố định nghĩa và owner, không giả đây là CVSS hoặc công thức chuẩn toàn ngành.

## 34. Ngân sách latency, CPU và request rate là một phần của maturity

Một chương trình cần chạy được **mỗi tuần**, không chỉ trình diễn thành công một lần.

### Chi phí ở các tầng

| Nguồn chi phí | Dấu hiệu | Điều chỉnh an toàn |
|---|---|---|
| PR SAST | Chờ lâu trước review | PR-scoped reporting + full scan định kỳ |
| CodeQL extraction | Compile/DB quá lâu, OOM | Tune build/runner/shard đúng module |
| DAST crawling | Infinite routes, high 429/503 | Scope limits, budget, seed representative paths |
| Browser SPA | Headless browser fail/timing flakiness | Browser/driver lock, deterministic fixtures |
| False-positive triage | Alerts tăng nhưng ít verified | Tune rules/models + sampling |
| Raw artifact storage | Reports lớn/chứa nhạy cảm | Sanitize, restricted retention |
| Gate outage | External service/registry down | Retry bound, fallback governance, fail-closed |

### Budget contract mẫu

```yaml
# Numbers are illustrative and must be approved per team.
budgets:
  pr_sast_p90_minutes_target: 12
  full_sast_p90_minutes_target: 45
  staging_dast_max_requests: 1500
  staging_dast_max_rps: 3
  staging_dast_timeout_minutes: 40
  manual_triage_hours_per_week: 8
health:
  failed_scans_policy: INCOMPLETE_NOT_PASS
  429_503_spike_policy: STOP_AND_REVIEW
  out_of_scope_request_policy: STOP_IMMEDIATELY
owner: platform-and-appsec
approval: PENDING
```

**Không xem các con số này là mức an toàn phổ quát.** Với một API nhạy cảm, 3 requests/s có thể vẫn quá nhiều; với staging cô lập khác, có thể chấp nhận cao hơn. Phải đo service capacity và tác động thực tế.

## 35. Metric scorecard: báo tiến bộ mà không tạo số an toàn giả

Một chương trình không nên chỉ hiển thị “số High findings giảm”. Chỉ số đó thay đổi theo detector version, rule coverage, repo scope và triage backlog.

### Các loại metric cần được tách

| Nhóm | Metric | Tử số/mẫu số | Giới hạn |
|---|---|---|---|
| Adoption breadth | Services onboarded | Onboarded / eligible services | Không nói source coverage |
| SAST source | Required modules analyzed | Verified / approved modules | Không nói đã kiểm mọi vulnerability |
| Detector health | Mandatory rule/query groups executed | Healthy / required | Rules có thể chưa model đúng framework |
| DAST runtime | Required actor-state cases covered | Verified / approved cases | Không là threat recall toàn app |
| Scan reliability | Healthy mandatory runs | Healthy / scheduled eligible runs | Không chứng minh không có issues |
| Findings verification | Alerts triaged | Classified / eligible alerts | Không có nghĩa đã sửa |
| Remediation | Verified fixed among confirmed | Fixed verified / confirmed eligible | Không tính unknown vulnerabilities |
| Backlog age | Open confirmed issues past SLA | Overdue / open eligible | Cần định nghĩa SLA và severity |
| Evidence gaps | Critical untested cases | Count và tuổi/owner | Đây là thiếu evidence, không phải severity đã chứng minh |
| Developer impact | P90 gate latency | P90 của runs cùng profile | Không đại diện khi sampling thiếu |
| Exception health | Expired waivers | Count/eligible waivers | Waiver không tự là risk fixed |
| Freshness | Last healthy scan relevant to release | Age + artifact match | Run gần đây nhưng sai digest vô giá trị |

### Công thức coverage có định nghĩa

\[
C_{\text{required}} =
\frac{N_{\text{required cases with valid evidence}}}
     {N_{\text{approved required cases}}}
\times 100\%
\]

Nếu mẫu số bằng 0, cần kết quả **N/A hoặc reviewed no-applicable-surface**. Không tự cho 100%. Nếu một case test bị all-401, nó **không được tính vào tử số** cho object authorization, dù ZAP đã gửi request.

### Đừng trộn fixed rate với review rate

Một chương trình có 20 alerts, 15 đã review (8 confirmed, 7 FP), 5 pending. `Review coverage = 15/20`. Nếu chỉ 3/8 confirmed đã fixed verified, không thể nói “75% vulnerabilities resolved” từ 15/20. Phải tách triage, confirmed, fixed, accepted risk và unverified.

### Kết quả cải thiện có thể làm alerts tăng

Sau khi mở rộng CodeQL query suite, số alerts tăng từ 6 lên 12 trên source không đổi. Nếu 4 alerts mới confirmed và hai alerts FP, chương trình **có thể đã cải thiện khả năng phát hiện**, nhưng phát sinh triage/remediation load. Đánh giá đồng thời threat coverage, error rates, true findings và cost.

## 36. Dashboard maturity: một ví dụ có thể kiểm toán

Một dashboard theo service nên trình bày **mức maturity, lý do và owner**, không chỉ phần trăm tổng.

### Scorecard giả lập

| Service | Current/target | Source | DAST required cases | Review | Gate | Điều còn thiếu |
|---|---|---|---|---|---|---|
| Identity API | M2 → M3 | 8/8 modules | 18/24 | 12/15 alerts | G2 | Session reset/auth failure tests |
| Orders API | M2 → M3 | 10/11 modules | 31/42 | 20/25 alerts | G2 | Shared auth module, buyer-B tests |
| Portal Web | M1 → M2 | 5/6 modules | 7/16 SPA journeys | 6/10 alerts | G1 | Authenticated route instrumentation |
| Report Worker | M1 → M2 | 3/4 modules | N/A direct HTTP | 4/7 alerts | G1 | Worker/queue isolation controls |

**Tất cả số liệu giả.** R1 Orders API chưa thể lên G3 toàn diện khi thiếu module auth quan trọng và role-state cases; đừng dùng nguồn động của scanner làm mẫu số để làm sạch dashboard.

### Tóm tắt quyết định

```yaml
# Hypothetical service scorecard for a review meeting.
service: orders-api
as_of: "YYYY-MM-DD"
current_maturity: M2
target_maturity: M3
eligible_for_hard_gate: false
reasons:
  - "Required source coverage 10/11"
  - "Authenticated route-state coverage 31/42"
  - "Five alerts awaiting review"
owner: orders-team
next_actions:
  - "Fix CodeQL extraction for shared-security"
  - "Seed synthetic buyer-B access cases"
  - "Triage pending high-severity alerts"
review_on: "YYYY-MM-DD"
```

Một dashboard tốt phải cho biết **cái gì còn thiếu để lên mức tiếp theo**, thay vì thưởng xanh cho những team có ít findings nhất.

## 37. Scan freshness, detector drift và liên hệ với release artifact

Một kết quả hôm nay chưa chắc có giá trị cho release hôm nay nếu nó chạy trên **old commit**, sai image digest hoặc khác environment.

### Cần phân biệt

- **Latest attempted scan:** lần chạy gần nhất, có thể thất bại.
- **Last healthy scan:** lần chạy gần nhất đạt các điều kiện health.
- **Last relevant scan:** lần chạy khỏe tương ứng đúng artifact và threat scope của release.
- **Detector freshness:** versions/rules/queries/scan plans có còn phù hợp với policy hiện tại?
- **Evidence freshness:** routes/roles/fixtures có còn đại diện sau thay đổi?
- **Waiver freshness:** exception chưa hết hạn và controls vẫn còn hiệu lực.

### Ví dụ

```text
Candidate release: image digest R2
CodeQL last healthy: source digest R1
CodeQL latest attempt: digest R2, extraction failed
ZAP last healthy: staging digest R1
ZAP latest attempt: digest R2, authenticated route 401

Không thể kết luận release R2 đạt yêu cầu chỉ vì
dashboard hiển thị last healthy scans (R1) màu xanh.
```

### Trigger chạy lại

- Thay shared authentication, tenant ownership, cache policies.
- Thay major framework, source/sink wrappers, API gateway.
- Đổi rule/query pack hoặc Semgrep/CodeQL engine.
- Thêm GraphQL resolvers, API routes, background exports.
- Thay browser/driver, ZAP add-ons, login flows.
- Phát hiện incident/false negative hoặc accepted-risk control mất hiệu lực.
- Trước release theo risk tier và policy freshness.

**M4 là hệ thống nhận biết khi phép đo đã cũ và tự yêu cầu re-evidence**, không phải hệ thống cho phép số liệu cũ tồn tại mãi.

## 38. Case study: hard gate bị tắt vì false-positive storm

### Bối cảnh giả định

Một tổ chức ở M1 quyết định nâng toàn bộ Semgrep ruleset lên chế độ chặn mọi `ERROR` trên 30 repositories. Rule mới về sensitive logging báo 900 alerts, nhiều từ wrapper `SafeAuditLogger` đã được redaction theo thiết kế. Developer mất nhiều thời gian triage, rồi từng team thêm `noqa` hoặc loại trừ `src/main/java/shared`.

### Vì sao thất bại?

1. Không có positive/negative fixtures cho wrapper nội bộ.
2. Detector model chưa phân biệt sanitized/unsanitized paths.
3. Không có triage owner hay SLA thực tế.
4. Chặn cả legacy findings, không tách new-code scope.
5. Không đo false positives theo verified sample.
6. Không có shadow/canary rollout.
7. Áp gate trên diện rộng trước khi chứng minh precision.
8. Sửa bằng `ignore` làm mất source coverage.
9. Dashboard xanh nhưng rủi ro thật từ logger khác chưa được kiểm.
10. Không có rollback profile hoặc evidence ledger.

### Quy trình khắc phục

- **Không** xóa confirmed token leak findings dù rollback rule.
- Khôi phục source coverage, hạn chế blanket ignores.
- Tạm đưa **candidate rule** về advisory/shadow theo approval, giữ mandatory stable checks.
- Xây positive fixture với unredacted token và negative fixture với `SafeAuditLogger`.
- Review dataflow, sanitizer model và false-positive cases.
- Chạy lại cùng source snapshot, đo new-by-detector findings.
- Gắn owners/triage capacity, tạo hướng dẫn fix.
- Canary một repo, rồi mở theo team/tier với stop criteria.
- Hard gate chỉ áp khi detector readiness review PASS.

### Câu hỏi tự đánh giá

**“Một rule có quá nhiều FP thì tắt hẳn là đạt maturity?”** Không. Maturity là khả năng **tinh chỉnh detector mà vẫn giữ được positive detections**, kèm rollback và risk ledger độc lập.

## 39. Case study: ZAP báo 0 alerts sau khi đổi login flow

### Bối cảnh giả

OrderHub nâng SPA auth flow. ZAP Baseline/DAST job trước đây đọc 26 authenticated cases, sau nâng chỉ thấy `/login` và `/public`, nhưng report hiển thị `0 High`.

```text
Before:
  deployment: staging digest X
  test session A1: PASS
  required cases reached: 26/30
  passive scanner: complete
  verified findings: 2

After:
  deployment: staging digest Y
  test session A1: FAIL / login loop
  required cases reached: 2/30
  passive scanner: complete
  alert count: 0
```

### Kết luận đúng

- App deployment hoặc auth harness đã thay, phải điều tra.
- Passive queue complete **không đồng nghĩa** coverage 30/30.
- `0 alerts` không là bằng chứng remediation cho hai findings cũ.
- Run mới là `AUTH_FAILURE + SCAN_INCOMPLETE` đối với protected scope.
- Giữ findings cũ trong backlog; không đánh dấu Fixed.
- Fix login/session fixtures và positive ALLOW controls.
- Chạy lại theo same actor/object/state matrix.
- Nêu nếu DAST active checks không được thực hiện do policy.

### Điều cần bổ sung ở M2/M3

Bắt buộc health gate: **authenticated ALLOW route phải thành công** trước khi một DAST protected-surface run được coi hợp lệ. Đây thường có giá trị hơn việc nâng số rules trong lúc scanner không thấy ứng dụng.

## 40. Case study: mở rộng 50 repos nhưng bỏ một service quan trọng

### Bối cảnh giả định

Program dashboard báo “50/50 repositories SAST enabled”. Một service xử lý export dữ liệu khách hàng chạy bằng Java queue worker nằm chung repo với backend, nhưng CodeQL manual build command chỉ compile `orders-api`, không compile `report-worker`. Mọi scanner jobs đều exit 0.

### Vấn đề nằm ở đâu?

- Mẫu số **repo enabled** đúng nhưng không đo **module analyzed**.
- CodeQL database có thể thiếu worker source/model quan trọng.
- Worker không có HTTP endpoint nên ZAP không thể trực tiếp spider các job handlers.
- Authorization từ API enqueue sang worker chưa có integration tests.
- 0 critical alerts từ code scanning không chứng minh worker an toàn.
- Maturity ở cấp repo không thể che **critical service blind spot**.

### Bước khắc phục

1. Thêm `report-worker` vào approved source/module inventory.
2. Kiểm CodeQL extraction trên commit X, sửa build mode/commands theo version.
3. Bổ sung Semgrep/code review cho worker auth/delegation/query paths.
4. Dùng synthetic queue/export fixture kiểm tenant/object permissions.
5. Ghi source coverage before/after theo cùng risk tier.
6. Mở evidence gap có owner/deadline nếu chưa kiểm được.
7. Chỉ sau khi module/async invariant được kiểm mới tăng maturity của service, không dựa vào số repo.

### Bài học

**Breadth của công cụ không phải depth của evidence.** Một module critical chưa thấy có thể quan trọng hơn 49 repos static đã xanh.

## 41. Bài thực hành: xây lộ trình cho bốn services

### Dữ liệu workshop giả định

| Service | Tier | SAST state | DAST/contract state | Gate |
|---|---|---|---|---|
| identity-api | R1 | 8/8 modules; queries healthy | 18/24 cases; token expiry missing | G2 |
| orders-api | R1 | 10/11 modules; shared-security missing | 31/42; cross-tenant gaps | G2 |
| portal-web | R2 | 5/6 modules | 7/16 SPA auth journeys | G1 |
| report-worker | R2 | 3/4 modules | Worker export permissions untested | G1 |

Các số là **đầu vào bài tập**, không phải kết quả từ một hệ thống đang chạy.

### Nhiệm vụ A — Xác định mức trưởng thành

Chọn M0–M4 cho từng service và **giải thích evidence**. Không tự cho M3 chỉ vì đã có G2. Ghi source/route denominator độc lập với scanner.

### Nhiệm vụ B — Xếp thứ tự mở rộng

Ưu tiên những gaps có blast radius/identity/tenant impact rõ. Ví dụ cần cân nhắc **shared-security module**, `buyer-B cross-owner access` và `report-worker export` trước khi tăng ZAP spider depth ở portal.

### Nhiệm vụ C — Chọn một gate candidate

Chọn `R1-SAST-NEW-CODE-HIGH` hoặc `R1-DAST-AUTH-COVERAGE`, ghi:

- Allowed scope và target artifact.
- Mandatory source/route/rule inventory.
- Positive/negative/failure fixtures.
- Triage owner và false-positive workflow.
- Baseline/new-code distinction.
- Gate expected statuses (`PASS_WITHIN_SCOPE`, `INCOMPLETE`, `REVIEW_REQUIRED`, `BLOCK`).
- Exceptions/waiver policy.
- Canary/rollback.
- Developer/Platform support và latency budget.

### Nhiệm vụ D — Failure controls

Trong **lab được phép**, mô phỏng:

1. CodeQL không phân tích `shared-security`.
2. Semgrep rulepack không load SQLi rule.
3. ZAP authentication bị 401.
4. Report parser nhận schema khác.
5. Expired waiver tồn tại.
6. Raw evidence chứa test token giả.

Expected: final gate phải **NOT_APPROVED/INCOMPLETE/REVIEW**, không tự biến thành PASS. Không phá pipeline thật để diễn tập.

### Nhiệm vụ E — Soạn kế hoạch 30–60–90 ngày

Điền owner, evidence, gate type, stop criteria và output cho từng tháng. Ghi rõ lý do không mở hard gate nếu critical source/DAST cases chưa đủ.

### Mẫu phiếu nộp

```yaml
exercise_id: ADOPTION-ROADMAP-005
state: DESIGN_ONLY
inventory_ref: approved-workshop-manifest
services:
  - id: orders-api
    current_maturity: TO_ASSESS
    target_maturity: TO_JUSTIFY
    required_source_modules: 11
    verified_source_modules: 10
    required_actor_state_cases: 42
    verified_actor_state_cases: 31
planned_gate:
  id: R1-AUTHZ-COVERAGE
  mode: CANDIDATE_ADVISORY
  criteria_ref: TO_DESIGN
  positive_negative_fixtures: NOT_RUN
  failure_controls: NOT_RUN
  owner: PENDING
  approver: PENDING
  canary: NOT_STARTED
  rollback: TO_DEFINE
milestones:
  day_30: INVENTORY_AND_PILOT
  day_60: VERIFIED_REPEATABILITY
  day_90: CONDITIONAL_ENFORCEMENT
decision: NOT_EVALUATED
```

**`DESIGN_ONLY` không có nghĩa đã triển khai.** Người học chỉ thay `NOT_RUN` bằng thực tế khi có output/authorization. Điểm của bài nằm ở việc **ra quyết định có căn cứ và giới hạn**, không phải khoe tỷ lệ xanh.

## 42. Câu hỏi tự kiểm tra

1. **Bật Semgrep trên mọi repo có nghĩa đã đạt M3?** Không; cần source/rule coverage, triage, fixtures và enforceable gate có evidence.
2. **M0 có thể báo “0 Critical” như kết luận an toàn?** Không; có thể chưa có phép đo hợp lệ.
3. **M1 khác M2 ở điểm nào?** M1 nhìn thấy kết quả; M2 có scans lặp lại, inventories, health và review process.
4. **M2 khác M3?** M3 dùng results đủ tin cậy để chặn risk theo policy và có waiver governance.
5. **M4 có nghĩa mọi quyết định tự động 100%?** Không; human review vẫn cần cho business risk/exception/incident.
6. **Trưởng thành có bằng số lượng scanner tools không?** Không; phải chứng minh detection, verification, remediation và coverage.
7. **Vì sao mẫu số API không lấy từ crawler-discovered URLs?** Crawler có thể bỏ routes không được liên kết.
8. **Vì sao SAST file coverage khác threat coverage?** File được parse không bảo đảm rules mô hình hóa mọi sink/business invariant.
9. **CodeQL exit 0 có chứng minh database chứa mọi module?** Không; cần extraction/source inventory.
10. **CodeQL default và advanced setup có phải luôn cho cùng coverage?** Không; ngôn ngữ/query/build config có thể khác.
11. **Semgrep rule direct pattern có đủ biết mọi SQL injection?** Không; có thể thiếu dataflow/framework models và có FP/FN.
12. **ZAP Baseline có thay active SQLi testing không?** Không; chủ yếu spider + passive analysis.
13. **Spider gửi HTTP requests thật nên cần gì?** Scope, permission và side-effect controls.
14. **Một DAST run chỉ thấy /login mà có 0 alerts là gì?** Auth/discovery gap, không là ứng dụng an toàn.
15. **Cần test gì trước DENY cross-tenant?** Own-object ALLOW controls để chứng minh session/fixture khỏe.
16. **Ở M1 có nên chặn mọi severity High tự động?** Không khi chưa hiệu chuẩn detector và owner workflow.
17. **G0 và G1 khác nhau?** G0 quan sát; G1 công bố advisory/triage nhưng chưa chặn findings.
18. **G2 chặn điều gì?** Missing/invalid mandatory scans, coverage và report integrity.
19. **G3 có thể chặn những findings nào?** Những findings eligible theo policy, thường đã verified hoặc đáp ứng tiêu chí hiệu chuẩn.
20. **G4 khác G3?** Có thêm release artifact correspondence, DAST, critical gaps, freshness/waivers.
21. **Scanner fail nhưng wrapper trả 0 findings có được PASS?** Không; phải `SCAN_INCOMPLETE`/`REPORT_UNVERIFIED`.
22. **Có thể trả PASS khi denominator = 0 không?** Chỉ sau reviewed not-applicable rule nếu đúng, không mặc định 100%.
23. **PR changed-lines, changed-files và full analysis/PR reporting giống nhau?** Không.
24. **Vì sao vẫn cần full SAST định kỳ?** Legacy/changed detector coverage, inter-file paths và missed source roots.
25. **Tại sao không cộng SAST 90% với DAST 80%?** Mẫu số khác nhau, kết quả không có ý nghĩa.
26. **Rule mới khiến findings tăng có chắc security xấu đi?** Không; có thể new-by-detector coverage tốt hơn.
27. **New-by-detector có phải new-by-code?** Không.
28. **Finding biến mất khi rule bị tắt có thể đóng Fixed không?** Không; cần root-cause remediation và hồi quy.
29. **FP share của reviewed alerts có là statistical FPR không?** Không; mẫu số khác.
30. **Có thể suy recall bằng alerts tìm được không?** Không nếu chưa có FN trên corpus có nhãn.
31. **Dùng accepted risk để che scanner outage được không?** Không; đó là measurement failure riêng.
32. **Waiver hợp lệ cần gì?** Scope, risk, controls, owner, approver, expiry, review trigger.
33. **Vì sao cần time budget?** Giữ scans vận hành bền, tránh queue/OOM/429/503 và bypass do CI quá chậm.
34. **Shadow scan khác required gate?** Shadow cho review tác động, chưa tự chặn release theo new policy.
35. **Canary giúp gì?** Phát hiện performance, FP, coverage và privacy regressions trước rollout rộng.
36. **Rollback detector có xóa finding confirmed mới không?** Không; vulnerability vẫn cần xử lý.
37. **Một full scan hôm qua trên image cũ có hợp lệ cho release mới?** Không nếu artifact/source/conditions không tương ứng.
38. **Tại sao test fixture phải có positive, negative và failure cases?** Để kiểm detection, precision và fail-closed behavior.
39. **Nâng maturity theo lịch 90 ngày dù gaps critical còn tồn tại có đúng?** Không; exit criteria dựa evidence, lịch chỉ là kế hoạch.
40. **KPI nào cần cạnh coverage?** Scan health, triage, confirmed risks, remediation, age, gaps, freshness, cost.
41. **Tại sao cần đồng bộ AppSec, QA, DevOps và service owner?** Tool configuration, business oracle, CI integrity và risk handling thuộc nhiều chủ thể.
42. **Mục tiêu cốt lõi của roadmap?** Tăng khả năng phát hiện và hành động có bằng chứng, không chỉ tăng số tools/gates.

## 43. Checklist phê duyệt từng mức trưởng thành

### M0 → M1: có thể bắt đầu quan sát

- [ ] Đã xác định service owner, code owners và risk tier.
- [ ] Có source/language/module inventory theo đúng services.
- [ ] Có môi trường DAST lab/staging và quyền quét được duyệt.
- [ ] Không dùng production customer identities/objects làm fixtures.
- [ ] Có initial SAST/DAST profiles và owners cho outputs.
- [ ] Scanner version/rules/query pack được ghi vào manifest.
- [ ] Không coi `0 alerts` là security safe verdict.
- [ ] Có cơ chế lưu raw evidence restricted.
- [ ] Có first triage backlog và known evidence gaps.
- [ ] Có stop criteria cho scope/security issues.

### M1 → M2: scans đáng tin và lặp lại được

- [ ] Có source coverage denominator độc lập với scanner selected targets.
- [ ] Required languages/modules thực sự được parse/extract.
- [ ] Mandatory Semgrep rules/CodeQL query suites chạy đúng profile.
- [ ] Detector priority classes có positive/negative/failure fixtures.
- [ ] CodeQL extraction/build mode và generated source limitations được ghi.
- [ ] DAST Context/allowed origins, browser/session health xác minh được.
- [ ] DAST required method-route-actor-state inventory do owner duyệt.
- [ ] Passive queue/report completion không bị nhầm là full vulnerability coverage.
- [ ] Có expected và observed kết quả cho auth ALLOW/DENY.
- [ ] Có source-to-sink/root cause verification thay vì chỉ alert count.
- [ ] Report schema invalid/missing scanner không biến thành PASS.
- [ ] Có canonical finding IDs và dedupe workflow.
- [ ] Có người chịu trách nhiệm review, false positives và remediation.
- [ ] Có baseline/legacy backlog và evidence gap register riêng.
- [ ] Có dashboard hiển thị health/coverage/gaps/freshness.
- [ ] Có CI latency/runner/DAST budget theo service.
- [ ] Có runbook để sửa scanner job failures.

### M2 → M3: gate chặn có căn cứ

- [ ] Gate candidate có version/revision và policy owner.
- [ ] Rule/query đã được thử trên source snapshot và fixtures.
- [ ] False-positive review cost được đo và trong ngân sách xử lý.
- [ ] G2 required scan integrity chạy ổn qua canary.
- [ ] G3 scope rõ: new-code vs full baseline, tier, severity và verification state.
- [ ] Có triage criteria để phân biệt confirmed và unverified.
- [ ] Confirmed risk không bị bỏ qua do code path khác hoặc rule drift.
- [ ] Waiver có approver, scope, expiry và compensating controls có evidence.
- [ ] Không cho người sửa PR tự phê duyệt waiver hoặc sửa gate expectations để pass.
- [ ] DAST active (nếu dùng) có scope/authorization và isolated environment.
- [ ] Required actor/tenant/state tests có positive ALLOW controls.
- [ ] Side effects của denied mutations được kiểm.
- [ ] Release gate đối chiếu source/deploy artifact, không dùng stale results.
- [ ] Có rollback cho tool/rule/query/gate profile và giữ confirmed findings.
- [ ] Có người phê duyệt promote theo security policy.

### M3 → M4: mở rộng và tự thích ứng

- [ ] Maturity được đo theo từng service/tier, không chỉ team/repo.
- [ ] Gate policy/manifest có version và audit history.
- [ ] New-by-code/detector/coverage được phân loại trong reporting.
- [ ] Scanner versions/digests/rulesets được pin và nâng theo review.
- [ ] Rule/CodeQL pack/ZAP add-on/browser upgrades có canary.
- [ ] Scan freshness được đánh giá theo artifact và threat scope.
- [ ] Service/repo/module/route additions có workflow thêm tests.
- [ ] High-risk incidents và false negatives tạo regression fixtures.
- [ ] Exceptions hết hạn có notification/escalation theo policy.
- [ ] SAST full scans bổ sung cho PR-scope scans.
- [ ] DAST schedule theo risk tier nhưng vẫn có critical invariants.
- [ ] Gaps và stale evidence có owners/deadlines, không biến mất khỏi dashboard.
- [ ] Cost/review bottlenecks được cải tiến mà không tắt kiểm soát âm thầm.
- [ ] Audit và access controls đối với raw reports luôn được giữ.
- [ ] Một security gate outage có escalation/override quản trị và hậu kiểm.
- [ ] Có retrospective định kỳ với service owners và AppSec.

### Checklist chung khi viết kết luận “ready”

- [ ] Mẫu số, tử số và định nghĩa metrics thống nhất.
- [ ] Không dùng cùng một biểu đồ để trộn SAST vs DAST coverage.
- [ ] Không khẳng định recall của production khi không có ground truth.
- [ ] Không gán detector severity thành exploit probability tuyệt đối.
- [ ] Không dùng “all reviewed” thay “all fixed”.
- [ ] Không gán accepted risk thành Fixed.
- [ ] Không đóng những evidence gaps chưa được kiểm lại.
- [ ] Không publish tokens/PII/source snippets nhạy cảm.
- [ ] Không chạy active DAST production ngoài permission.
- [ ] Có approval, artifact, time window và decision record.
- [ ] Nếu scanner unavailable, ghi `NOT_RUN/SCAN_INCOMPLETE`.
- [ ] Nếu threshold đang được thử nghiệm, ghi rõ `ADVISORY`.
- [ ] Nếu gate hard block, có documentation và support owner.
- [ ] Đã xác minh Markdown của bài là tài liệu hướng dẫn; **chưa chạy STEP 6 Content QA học thuật**.

## 44. Runbook một trang: có nên nâng gate cho một service ngay không?

### Bước 1 — Kiểm bắt buộc

```text
A. Approved service inventory / risk tier?
B. Required source and runtime case denominators known?
C. Tool versions, rules and query packs pinned/recorded?
D. SAST source/extraction and DAST auth/scope health verified?
E. Positive/negative/failure controls pass in test fixtures?
F. Findings have owners and triage policy?
G. Verified new risks have remediation and waiver path?
H. Scan duration and privacy/safety within budget?
I. Baseline/full scan and release artifact freshness defined?
J. Canary and rollback ready?

If any mandatory item fails:
  Do not promote to stricter required gate.
  Keep current safe control and log gap/owner/deadline.
```

### Bước 2 — Chọn hành động

| Kết quả | Hành động |
|---|---|
| Không có inventory hoặc owner | Ở M0, hoàn thiện baseline |
| Pilot có outputs nhưng chưa đủ review/fixtures | M1/G1, cải thiện detector |
| Health/coverage có test chứng minh | M2/G2 canary |
| Detector có precision, cases/waivers đủ | M3/G3 từng service |
| Có release assurance + drift/retest/rollback | M3/G4 hoặc M4 |
| Tool/target mất integrity sau nâng | Rollback candidate, giữ risk records |
| Một finding confirmed Critical | Xử lý rủi ro ngay theo policy, bất kể maturity labels |
| Không có đủ permission active DAST | Dừng active, dùng staging/lab/other evidence |
| DAST 0 alerts nhưng auth fail | `SCAN_INCOMPLETE`, không gọi PASS |

### Bước 3 — Họp review và ghi quyết định

Hồ sơ tối thiểu:

```yaml
# Internal maturity review result template.
review_id: ADOPTION-GATE-REVIEW-005
service: orders-api
current_maturity: M2
proposed_maturity: M3
gate_candidate: R1-NEW-CODE-HIGH
source_snapshot: TO_RECORD
target_artifact: TO_RECORD
coverage:
  required_modules: TO_RECORD
  analyzed_modules: TO_VERIFY
  required_api_cases: TO_RECORD
  valid_api_cases: TO_VERIFY
controls:
  positive_negative: NOT_RUN
  failure_tests: NOT_RUN
  reporter_integrity: NOT_VERIFIED
operations:
  p90_minutes: NOT_MEASURED
  report_privacy: NOT_VERIFIED
governance:
  backlog_owner: PENDING
  waiver_approver: PENDING
  rollback_profile: PENDING
decision: NOT_APPROVED
next_review: "YYYY-MM-DD"
```

Chỉ chuyển `NOT_APPROVED` sang `APPROVED` khi **đúng người có quyền** đã đọc evidence và các bắt buộc đạt. Đây là cách chuyển từ “muốn tăng số gate” sang “có thể chứng minh gate sẽ đưa ra quyết định có trách nhiệm”.

## 45. Tài liệu chính thức và giới hạn khi sử dụng

Danh sách dưới đây được chọn để tham khảo khi **thiết kế quy trình triển khai theo maturity**, không nhằm khẳng định bất kỳ phiên bản scanner nào “mới nhất” hoặc tương thích mọi môi trường.

- **Semgrep documentation, rules, CI workflows:** https://semgrep.dev/docs/
- **Semgrep viết và kiểm thử rules:** https://semgrep.dev/docs/writing-rules/overview và https://semgrep.dev/docs/writing-rules/testing-rules/
- **GitHub CodeQL default setup:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning
- **GitHub CodeQL advanced setup:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configuring-advanced-setup-for-code-scanning
- **CodeQL query suites (`default`, `security-extended`):** https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-query-suites
- **CodeQL compiled-language build modes:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages
- **ZAP Baseline Scan và passive behavior:** https://www.zaproxy.org/docs/docker/baseline-scan/
- **ZAP Automation Framework và scans:** https://www.zaproxy.org/docs/automate/automation-framework/
- **ZAP Full Scan (active checks):** https://www.zaproxy.org/docs/docker/full-scan/
- **OWASP SAMM (mô hình chương trình bảo mật phần mềm):** https://owaspsamm.org/
- **OWASP ASVS (bộ yêu cầu/kiểm chứng bảo mật ứng dụng):** https://owasp.org/www-project-application-security-verification-standard/
- **OWASP Web Security Testing Guide:** https://owasp.org/www-project-web-security-testing-guide/
- **NIST SSDF SP 800-218 (software development security practices):** https://csrc.nist.gov/pubs/sp/800/218/final

**Lưu ý về thời điểm:** Thiết lập CodeQL default/advanced, quyền dùng GitHub Code Security, build modes, query packs, ZAP add-ons và Semgrep products có thể thay đổi theo phiên bản, hệ thống lưu trữ và điều kiện license. Trước khi thiết lập thật, kiểm tài liệu chính thức, compliance requirements, version đã pin, permission và capabilities của môi trường tại thời điểm triển khai.

**Lưu ý về mô hình:** M0–M4 và G0–G4 là **khung dạy học thực tiễn do bài này định nghĩa**, không phải chứng nhận OWASP SAMM hoặc cấp bậc bắt buộc từ NIST. Những con số `p90=12 phút`, `42 test cases`, `1500 requests` và deadline 90 ngày đều **minh họa**, không phải thresholds phổ quát. Chúng chỉ hữu ích khi được thay bằng measurement contract và quyết định của tổ chức.

**Kết luận:** Lộ trình DevSecOps trưởng thành không phải là “đưa nhiều tool hơn vào CI và chặn nhiều PR hơn”, mà là xây một vòng lặp **biết phạm vi → quét được → xác minh được → sửa được → đo được khoảng trống → cưỡng chế có căn cứ → tối ưu liên tục**. Với **Semgrep/CodeQL**, độ sâu đến từ source/rule/query coverage và dataflow/fixture verification; với **OWASP ZAP**, độ sâu đến từ runtime scope, authenticated roles, API/state journeys và an toàn của requests. Ở mỗi bước, **health của phép đo phải độc lập với số findings**, false positives phải có quy trình, các rủi ro được xác minh phải có owner và những vùng chưa có bằng chứng không được gọi là an toàn.

Một tổ chức chỉ nên nâng từ **advisory** lên **hard gate** khi chính gate đó đã được kiểm bằng positive/negative/failure controls, có source/runtime coverage đủ theo tier, có thể giải thích được quyết định PASS/BLOCK/REVIEW, và có canary/rollback an toàn. Việc ghi rõ **nguyên nhân chưa đủ điều kiện nâng mức** cũng là một kết quả trưởng thành: nó bảo vệ độ tin cậy của CI/CD và giúp chương trình SAST/DAST mở rộng theo năng lực thực, không theo màu sắc của dashboard.
