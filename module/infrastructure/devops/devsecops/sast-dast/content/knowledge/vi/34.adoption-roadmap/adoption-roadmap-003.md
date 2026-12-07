# Thiết lập baseline, xử lý nhiễu và xác định chủ sở hữu

Đội phát triển bật **Semgrep**, **CodeQL** và **OWASP ZAP** cho lần đầu, rồi nhận hàng nghìn kết quả: source cảnh báo từ thư viện nội bộ đã sửa, lỗ hổng tồn tại từ nhiều năm trước, bản sao finding từ hai công cụ, hàng chục thông báo trên mã test, DAST cảnh báo header thiếu ở trang đăng nhập, cùng một lỗi phân quyền thật bị chìm giữa danh sách. Nếu bật chặn merge ngay lập tức theo “có High là fail”, nhóm có thể mất khả năng giao hàng; nếu chọn “bỏ qua toàn bộ backlog cũ”, tổ chức dễ biến nợ bảo mật thành vùng mù vĩnh viễn.

Cách tiếp cận đúng là tạo **baseline có bằng chứng**, đặt quy trình **triage giảm nhiễu có trách nhiệm**, và chỉ định **chủ sở hữu** cho từng tài sản, finding, quyết định rủi ro và phép kiểm. Khi nền tảng đo lường ổn định, đội ngũ mới có thể **chặn vấn đề mới đáng tin cậy** mà vẫn quản lý backlog hiện hữu theo ưu tiên.

Bài **“Thiết lập baseline, xử lý nhiễu và xác định chủ sở hữu”** thuộc chương **Lộ trình áp dụng** của mô-đun **DEVSECOPS_SAST_DAST**, với mục tiêu **phân biệt SAST và DAST, xác minh kết quả, dùng Semgrep, CodeQL, ZAP trong CI/CD và triển khai thực tế**. Bài là một tài liệu tự chứa để DevOps, AppSec, kiến trúc sư, developer và risk owner triển khai từ pilot đến vận hành nhiều nhóm.

**Sau bài học, người học có thể:**

1. Phân biệt **baseline inventory**, **baseline scan**, **existing findings**, **new findings** và **risk acceptance**, không coi baseline là lệnh bỏ qua nợ.
2. Thu một baseline đủ tái lập: commit, artifact, scanner versions, ruleset/query suite, ngôn ngữ, excluded files, target, test role, scope và scan health.
3. Chuẩn hóa định danh findings, tránh đếm trùng Semgrep/CodeQL/ZAP nhưng vẫn giữ nguồn evidence.
4. Triage **true positive, false positive, duplicate, mitigated, not reachable, needs investigation, accepted risk** với lý do và người phê duyệt.
5. Lập **RACI** cho code owner, service owner, AppSec, platform/DevOps, triage reviewer, remediator, security champion và risk acceptor.
6. Thiết kế **SLA theo mức rủi ro**, trạng thái ticket, exception có thời hạn và điều kiện mở lại.
7. Xây lộ trình **observability → annotate → selective blocking → scaled governance** mà không biến scan lỗi thành 0 vulnerabilities.
8. Đo các chỉ số **coverage, confirmed precision, time-to-triage, time-to-remediate, aged backlog, reopened, false positives, exceptions**.
9. Viết báo cáo baseline và quyết định release với **mẫu số minh bạch**, không báo cải thiện giả do giảm scope/rules.
10. Phân tích case study theo Semgrep, CodeQL và ZAP, kiểm tra CI policy và bàn giao thực thi.

> **Nguyên tắc an toàn:** Mọi số liệu, đội nhóm, repository, URL, ID và sự cố trong bài đều là **giả định**, dùng để huấn luyện. Chỉ chạy SAST trên code có quyền và DAST trên **staging/sandbox đã được ủy quyền**, với fake accounts/fixtures, rate budget, danh sách loại trừ và quy tắc dừng. Không coi license scanner là giấy phép scan production hoặc hệ thống bên thứ ba. Các lệnh/cấu hình minh họa **chưa được thực thi trong quá trình biên soạn bài**.

## 1. Vì sao adoption thất bại khi không có baseline và ownership?

Một nhóm API có thể đưa scanner vào CI rồi gặp chuỗi vấn đề:

~~~mermaid
flowchart TD
    START["Enable SAST/DAST in CI"] --> N["Hundreds of findings"]
    N --> WHO{"Clear owner?"}
    WHO -- "No" --> BACKLOG["Unassigned backlog"]
    WHO -- "Yes" --> TRIAGE{"Triage process?"}
    TRIAGE -- "No" --> NOISE["Unreviewed FP/duplicates"]
    TRIAGE -- "Yes" --> POLICY{"Phased gate?"}
    POLICY -- "No" --> BLOCK["All PRs blocked or rules disabled"]
    POLICY -- "Yes" --> LOOP["Evidence -> fix -> verify -> tune"]
    BACKLOG --> TRUST["Loss of trust"]
    NOISE --> TRUST
    BLOCK --> TRUST
~~~

### 1.1. Bốn sai lầm điển hình

- **Không có ảnh chụp ban đầu:** không biết scan 200 findings là tăng lỗ hổng hay chỉ vừa bật thêm rules.
- **Không phân biệt tồn tại trước với mới đưa vào:** mọi PR bị chặn vì code không liên quan.
- **Không ai chịu trách nhiệm:** alerts gắn vào dashboard chung, không có owner/triage SLA.
- **Giảm nhiễu bằng cách tắt scanner:** số alerts thấp đi nhưng cũng mất khả năng phát hiện.

### 1.2. Thành công của adoption phải đo bằng hành vi

Bật tool, có pipeline xanh hoặc mua license không phải mục tiêu cuối. Các dấu hiệu tiến bộ đáng tin hơn là: **code mới không tạo thêm vấn đề nghiêm trọng có độ tin cậy cao, lỗ hổng cũ có người xử lý và kế hoạch, false positives được giảm ở detector/fixture, coverage không thu hẹp âm thầm, và mọi exception có chủ sở hữu và ngày xem lại**.

## 2. Baseline là gì — và không phải là gì?

**Baseline** là một **đường tham chiếu có version và bằng chứng**, phản ánh tài sản, cấu hình, phép quét, các findings và trạng thái triage tại một thời điểm. Baseline dùng để so sánh sau đó, quản lý legacy risk và phân biệt signal mới so với nợ đã biết.

Không đồng nhất:

| Khái niệm | Có nghĩa | Không có nghĩa |
|---|---|---|
| **Asset baseline** | Danh mục repositories, modules, source languages, services, endpoints, roles | Mọi asset đã được quét |
| **Scan configuration baseline** | Tool/engine/query rules, scan modes, include/exclude, build settings | Rules không bao giờ cần đổi |
| **Finding baseline** | Tập findings đã ghi nhận, có evidence và trạng thái | Những findings này đều an toàn |
| **Accepted-risk register** | Những issues thực có quyền chấp nhận và thời hạn | Bất kỳ issue cũ nào cũng được bỏ |
| **Noise baseline** | FP/duplicate/misconfiguration patterns đã điều tra | Có quyền suppress hàng loạt |
| **Release baseline** | Source SHA, image digest, API scope, test identity/role và artifacts đã kiểm | Mọi environment khác cũng tương đương |
| **PR baseline** | Base commit để so diff/new findings | Full repository được phân tích mọi lần |
| **Business risk baseline** | Tài sản và mức rủi ro được owner đánh giá | Severity scanner luôn bằng business risk |

**Baseline không phải một ignore list.** Một finding tồn tại từ trước vẫn có thể phải sửa ngay nếu mới trở nên internet-facing, có exploit public, có dữ liệu nhạy cảm hoặc được threat intel xác nhận; cũ không đồng nghĩa rủi ro thấp.

### 2.1. Ba lát cắt không thể bỏ

~~~text
Baseline = {
  ASSET_SCOPE_AND_COVERAGE,
  SCAN_AND_RULE_CONFIGURATION,
  FINDINGS_AND_TRIAGE_DECISIONS
}
~~~

Thiếu asset scope, scanner có thể bỏ cả module và vẫn báo 100% của những gì nó nhìn thấy. Thiếu config, không biết 50 findings biến mất do code fix hay rule bị tắt. Thiếu triage, không biết findings hiện hữu có thật hay là nhiễu.

### 2.2. Phân biệt “đã thấy” và “đã chứng minh”

- Semgrep match mẫu mã nguồn không tự chứng minh khai thác thực tế.
- CodeQL path có thể là điều kiện để review nhưng không tự đánh giá compensating controls runtime.
- ZAP import OpenAPI hoặc spider đến một URL không tự chứng minh handler đã nhận request hợp lệ.
- CI job thành công không tự chứng minh scanner analysis complete.
- 0 critical alerts không có nghĩa 0 lỗ hổng tiềm ẩn.

**Baseline phải chỉ rõ mức evidence:** inventoried, analyzed/imported, exercised, validated, confirmed, accepted, fixed hay not tested.

## 3. Mục tiêu triển khai: lộ trình thay vì chuyển trạng thái bật/tắt

Một adoption roadmap có thể có năm giai đoạn:

| Giai đoạn | Mục tiêu | Cửa ra (exit criteria) |
|---|---|---|
| **0. Chuẩn bị** | Ownership, inventory, scope, risk criteria, quyền scan | Danh mục và RACI được duyệt |
| **1. Baseline/Observe** | Chạy SAST/DAST có dữ liệu đủ, không khóa toàn bộ PR | Reproducible runs + scan health |
| **2. Triage/Tune** | Kiểm TP/FP/duplicates, sửa detector, phân backlog | Triage SLA/owner đạt, FP có bằng chứng |
| **3. Selective enforce** | Chặn new high-confidence/high-risk issues | Policy thử nghiệm, rollback và exception |
| **4. Scale/improve** | Mở rộng services/roles/tools, đo xu hướng | Coverage bền vững, security outcomes cải thiện |

**Không nhất thiết đợi 100% backlog cũ được sửa mới chặn vấn đề mới.** Nhưng không chặn bừa khi false positives cao hoặc scanner không ổn định. Có thể áp **hard stop** ngay cho sự kiện thật khẩn cấp theo chính sách tổ chức, không bị ràng buộc bởi lịch pilot.

### 3.1. Quyết định lộ trình theo rủi ro

Hai nhóm cùng có 100 findings nhưng khác ưu tiên: service public auth/payment và batch reporting nội bộ. Tính **asset criticality, external exposure, data sensitivity, exploitability, reachability, compensating controls**, không chỉ số cảnh báo hay severity từ tool.

### 3.2. Bảo toàn vận hành

Rollout thành công phải có **phương án khôi phục** nếu rule pack mới báo sai hàng loạt: rollback hoặc tạm chuyển riêng rule nhiễu về **review-only** theo phê duyệt, không vô hiệu hóa toàn bộ SAST/DAST.

## 4. Bắt đầu bằng asset inventory có owner

Chọn pilot nhỏ nhưng đại diện, chẳng hạn ba ứng dụng: Java Spring API, TypeScript SPA và worker xử lý queue; một service có multi-tenant và authorization phức tạp để DAST kiểm đủ.

### 4.1. Asset inventory

| Tài sản | Key | Owner cần xác định | Rủi ro mẫu |
|---|---|---|---|
| Repository | org/repo + default branch | Engineering owner, CODEOWNERS | Source changes |
| Monorepo module | repo/path + deploy artifact | Module owner | Một repo nhiều teams |
| Shared library | package/version | Library maintainer + adopters | Một fix ảnh hưởng nhiều consumers |
| Runtime service | service ID + environment | Service owner/on-call | DAST target |
| API operation | service/method/route/version | API owner | Authz/validation/DAST |
| Identity/role | test realm + tenant/role | IAM & product owner | Scan auth matrix |
| Source language | repo/module/language | Build owner + AppSec | Parser/query support |
| Scanner policy | rule pack + version | AppSec | Detector accuracy |
| CI workflow | repo/environment | Platform/DevOps | Required quality gate |

**Không dựa Git blame hoặc người commit cuối làm owner mặc định.** Người sửa dòng cuối có thể là bot hoặc member đã rời team. Dùng service catalog/ownership mapping, CODEOWNERS, runtime on-call và business owner.

### 4.2. Những trạng thái inventory có thể dùng

~~~text
IN_SCOPE
OUT_OF_SCOPE_APPROVED
NOT_DEPLOYED_VERIFIED
UNKNOWN_OWNER
UNSUPPORTED_LANGUAGE
NOT_SCANNED
SCAN_INCOMPLETE
ANALYZED
VALIDATED
~~~

“Không rõ owner” là **vấn đề cần xử lý**, không phải lý do để bỏ finding khỏi backlog.

### 4.3. Mẫu asset baseline nội bộ

~~~yaml
# Internal data model; NOT a native Semgrep/CodeQL/ZAP config.
asset:
  id: "billing-api"
  repository: "demo-org/billing-api"
  module: "api"
  deployedArtifact: "billing-api:sha256:DEMO"
  languageGroups: [java, yaml]
  productionCriticality: HIGH
  dataClassification: SENSITIVE
  runtimeTarget: "https://billing-staging.example.test"
  authorizedScanScopeRef: "APPROVAL-DEMO"
  engineeringOwner: "billing-team"
  appSecReviewer: "appsec"
  riskOwner: "product-security-owner"
  escalation: "security-champion"
  inventoryVersion: "assets-v3"
  lastReviewed: "YYYY-MM-DD"
~~~

Các tên, địa chỉ và IDs đều giả lập. Không lưu access tokens/PII trong inventory.

## 5. Chỉ chụp baseline khi tool đủ sức khỏe

Một lần quét hoàn tất danh nghĩa nhưng bỏ qua toàn bộ Java source hoặc ZAP bị kẹt trang đăng nhập không nên được chọn làm **baseline bảo mật**.

### 5.1. SAST preflight

- Git checkout đúng commit/ref, modules và submodules cần thiết.
- Semgrep parser/rules, source paths, **.semgrepignore**, size/time budget hợp lệ.
- CodeQL database có đúng languages và build mode; Kotlin/compiled languages được trích xuất theo version.
- Ruleset/query suite bật đầy đủ controls bắt buộc.
- Không có critical parse/extraction errors bị ignore.
- Có source-file inventory độc lập và danh sách skipped/unsupported.
- Scanner version, edition, ruleset hash và report metadata được lưu.
- Unit rule fixtures/positive controls đạt đối với custom detection quan trọng.

### 5.2. DAST preflight

- Target environment/binary/image digest đúng bản muốn phát hành.
- Scan scope host/path/method và approval rõ; excluded destructive routes ghi riêng.
- ZAP Context/User và Authentication Tester/smoke đã kiểm.
- GET /me xác nhận đúng test identity/tenant; có own-resource positive controls.
- Crawler/Client Spider hoặc OpenAPI import phù hợp SPA/API.
- Role/tenant/resource ownership matrix có test fixtures.
- Runner không gặp 401/302 login loops, 415 do payload sai, 429/5xx hàng loạt.
- Có active scan authorization/rate/side-effect budget, nếu dùng.
- Job warnings/errors và report thuộc đúng scan ID.

### 5.3. Một tiêu chí đánh giá rõ ràng

~~~text
if toolRunFailed or fileScanIncomplete:
    BASELINE_STATUS = INVALID_OR_PARTIAL
elif authenticatedTargetRequired and authSmokeFailed:
    BASELINE_STATUS = INVALID_DAST_COVERAGE
elif importantInventoryUnitsMissing:
    BASELINE_STATUS = PARTIAL_WITH_EXPLICIT_GAPS
else:
    BASELINE_STATUS = VALID_FOR_RECORDED_SCOPE
~~~

Pseudocode chỉ minh họa. **Partial baseline vẫn có ích để biết khoảng trống**, nhưng không thể làm bằng chứng scan đầy đủ. Quan trọng là **giữ chữ PARTIAL** trong báo cáo và task remediation.

## 6. Chụp baseline tại một mốc có thể tái lập

Một **T0 baseline** nên gắn commit nguồn, build/runtime và scanner config rõ ràng. Nếu không, PR sau đó không thể biết finding mới thật hay baseline khác bề mặt kiểm.

### 6.1. Bộ khóa xác định T0

~~~yaml
# Internal baseline manifest example, not native scanner format.
baseline:
  id: "SAST-DAST-T0-2026-12-07"
  createdAt: "2026-12-07T00:00:00Z"
  inventoryVersion: "assets-v3"
  policyVersion: "security-policy-v2"
  scm:
    repo: "demo-org/billing-api"
    commit: "DEMO-SHA-A"
    sourceTreeHash: "DEMO-TREE-HASH"
    branch: "main"
  build:
    artifactDigest: "DEMO-IMAGE-DIGEST"
    profile: "production-like"
  scanners:
    semgrep:
      version: "RECORD"
      edition: "RECORD"
      rulesetHash: "RECORD"
    codeql:
      cliVersion: "RECORD"
      querySuite: "RECORD"
      databaseLanguages: [java]
    zap:
      version: "RECORD"
      automationPlanHash: "RECORD"
      target: "https://billing-staging.example.test"
      identityMatrixVersion: "roles-v3"
  evidence:
    sourceManifest: "restricted://baseline/source"
    scanReports: "restricted://baseline/reports"
    authProbe: "restricted://baseline/auth"
    triageDecisions: "restricted://baseline/triage"
~~~

Một finding bắt đầu từ **T0** không có nghĩa nó vừa được tạo tại ngày T0; đó chỉ là **lần đầu được đo trong chương trình**. Nếu scanner có lịch sử giới thiệu finding ở source commit trước, lưu thời điểm introduced riêng.

### 6.2. Chụp độc lập cho từng scanner

SAST code coverage và DAST API role coverage là **hai mẫu số khác nhau**. Có thể đồng bộ T0 theo release, nhưng không gộp 3.000 source files và 40 endpoint thành “3.040 assets scanned”.

### 6.3. Baseline khi đang có khẩn cấp

Nếu phát hiện một SQL injection reachable critical trong lúc pilot, xử lý theo incident/security SLA ngay, không để trong nhóm “bài sẽ triage sau 30 ngày” vì nó là legacy finding.

## 7. Chuẩn hóa cấu trúc một finding

Một kết quả gốc từ scanner thường có ID riêng, line/URL, severity, confidence và message. Để quản lý qua công cụ, cần một **normalized finding record** giữ cả native finding refs và thông tin tổ chức.

~~~yaml
# Internal example, not Semgrep/CodeQL/ZAP native JSON.
finding:
  trackingId: "SEC-2026-0017"
  canonicalGroup: "billing-api|CWE-89|invoice-search|unsafe-query"
  nativeRefs:
    - tool: semgrep
      ruleId: "java.sql-injection"
      resultId: "SEMGREP-DEMO-41"
    - tool: codeql
      ruleId: "java/sql-injection"
      resultId: "CODEQL-DEMO-5"
  asset:
    repository: "demo-org/billing-api"
    service: "billing-api"
    commit: "DEMO-SHA-A"
    path: "src/main/java/demo/InvoiceRepo.java"
  evidence:
    source: "request-search-input"
    sink: "raw-sql-execution"
    dataflowRef: "restricted://evidence/SEC-2026-0017"
    runtimeValidated: false
  classification: NEEDS_TRIAGE
  baselineRelation: EXISTING_AT_T0
  severityByTool: HIGH
  businessRisk: UNASSESSED
  owner:
    engineering: "billing-team"
    reviewer: "appsec"
    riskAccepting: "security-risk-owner"
  dueDate: "YYYY-MM-DD"
~~~

Phải bảo vệ source snippets có secrets, token, credentials và HTTP headers trước khi lưu evidence trong hệ thống thông thường.

### 7.1. Không coi native IDs là định danh bất biến toàn đời

Scanner có thể thay fingerprint sau đổi file path, formatter, source/sink location, ruleset hay version. Một root cause có thể tạo nhiều alert instances; ngược lại một alert tại một sink có thể liên quan nhiều sources. Giữ **canonical case ID** có reviewer xác nhận và **native references** để tái đối chiếu.

### 7.2. Tách severity, confidence, exploitability và priority

Một finding **HIGH severity** nhưng confidence thấp không tự đứng trước một **MEDIUM** đã được xác nhận và có data exposure thật. Priority cần **business context**; không chỉnh severity native trong dữ liệu gốc để thay quyết định risk.

## 8. Baseline finding lifecycle: cũ, mới, sửa, mở lại

Để phát hiện “new issues”, cần định nghĩa vòng đời, không chỉ so số cảnh báo hai lần.

~~~mermaid
flowchart TD
    DET["Finding observed"] --> TRI{"Triage"}
    TRI -- "Confirmed" --> OPEN["Open confirmed"]
    TRI -- "False positive" --> FP["Dismissed FP with evidence"]
    TRI -- "Duplicate" --> DUP["Linked to canonical case"]
    TRI -- "Unknown" --> REVIEW["Needs investigation"]
    OPEN --> FIX["Code/config fix"]
    FIX --> VERIFY{"Rerun and regression"}
    VERIFY -- "Pass" --> CLOSED["Fixed verified"]
    VERIFY -- "Fail" --> OPEN
    OPEN --> ACC["Time-bound risk acceptance"]
    ACC --> EXPIRE{"Expiry or material change"}
    EXPIRE -- "Due/changed" --> REVIEW
    CLOSED --> REAPPEAR["Reopened if resurfaced"]
    REAPPEAR --> OPEN
~~~

### 8.1. Những mối quan hệ với T0

| Nhãn | Khi nào sử dụng | Sai lầm cần tránh |
|---|---|---|
| **BASELINED_EXISTING** | Đã thấy tại T0, còn hiện hữu | Tự chuyển thành accepted |
| **NEW_AFTER_BASELINE** | Lần đầu có bằng chứng ở commit/scope mới sau T0 | Nhầm với rule vừa bật |
| **RESURFACED** | Đã fixed/closed, xuất hiện lại sau refactor | Xóa lịch sử cũ |
| **REIDENTIFIED** | Finding cũ có native ID thay do rename/rule | Đếm thành bug mới |
| **FIXED_VERIFIED** | Code sửa và scan/test xác nhận không còn behavior | Chỉ nhìn alert biến mất do ignore |
| **FALSE_POSITIVE_VERIFIED** | Source/sink/assertion của detector sai | Dùng thay accepted risk |
| **ACCEPTED_RISK** | Finding thật được risk owner chấp nhận có hạn | Coi là code đã sửa |
| **STALE** | Run khác SHA/scan config không so sánh được | Dùng làm release pass |
| **NOT_TESTED** | Thiếu evidence/coverage | Xem như không có issue |

### 8.2. Không gộp “đã đóng” với “đã sửa”

Ở GitHub code scanning, một alert có thể **được fix hoặc dismissed**. Dismiss có lý do và lịch sử, không nghĩa mã đã đổi. Trong vận hành nội bộ, nên báo **fixed_verified** và **dismissed_false_positive / accepted_risk** tách biệt.

### 8.3. Mở lại alert khi điều kiện thay đổi

Một risk từng chấp nhận dựa vào WAF/egress deny có thể trở nên nguy hiểm khi service chuyển ra internet, identity scope thay hoặc control ngừng hoạt động. Cần trigger **re-triage** theo material changes, không để decision cũ có hiệu lực vô hạn.

## 9. “New vs old” phải cùng mẫu số và cùng rule scope

Lỗi so sánh phổ biến:

~~~text
T0: Semgrep ruleset A, only Java backend, 200 findings
T1: Semgrep ruleset A+B, Java+TypeScript, 360 findings

Naive conclusion: +160 new vulnerabilities.
~~~

**Không đúng.** 160 có thể là findings từ **new detectors và expanded scope**, không phải lỗ hổng mới được đưa vào code sau T0.

### 9.1. Phân rã biến động

\[
\Delta \text{AlertCount} =
\Delta_{\text{code}}
+\Delta_{\text{scope}}
+\Delta_{\text{rules}}
+\Delta_{\text{engine}}
+\Delta_{\text{environment}}
+\Delta_{\text{fingerprint}}
+\Delta_{\text{triage}}
\]

Đây là **mô hình phân loại nguyên nhân**, không phải phép cộng độc lập có thể suy từ counts; các thành phần có thể tương tác, cần reconciliation theo evidence.

### 9.2. Tình huống có thể so sánh

| Biến động | Nhận định phù hợp |
|---|---|
| Chỉ source code đổi; tool/ruleset/scope cố định | Diff/new issues có ý nghĩa hơn |
| Code không đổi; nâng rule pack | Newly detected, không hẳn newly introduced |
| Tool scan thêm Kotlin | Expanded language coverage, không quy cho developer tạo bug |
| ZAP thêm admin role và OpenAPI | Newly exercised surface, không mặc định code regression |
| Path đổi do monorepo move | Reconcile fingerprint/root cause |
| Findings biến mất vì scanner lỗi | INCOMPLETE, không gọi Fixed |
| Triage chuyển 50 alerts thành duplicate | De-duplicated count giảm, không có 50 code fixes |

### 9.3. Ba thước đo công bằng

1. **Newly introduced by code** với cùng policy/scan coverage.
2. **Newly detected by expanded capabilities** với version change.
3. **Existing unresolved risk backlog** với owner và SLA riêng.

Đây là nền tảng để bảo vệ developer khỏi “kế thừa lỗi cũ bị chặn mọi PR”, đồng thời không cho người mới vô tình thêm issue có rủi ro cao.

## 10. Cách fingerprint findings để đối chiếu qua nhiều công cụ

Không thể dựa duy nhất **line number**: thêm import làm dòng 57 thành 61, nhưng bug không đổi.

### 10.1. Tầng matching gợi ý

| Tầng | Key | Rủi ro |
|---|---|---|
| Exact-native | Tool + rule ID + fingerprint | Đổi tool/rule tạo false new |
| Exact-location | Repo + SHA + path + line + rule | Rename/format gây drift |
| Semantic-group | CWE + source/sink + method/function + service | Có thể gộp sai instance |
| Root-cause-reviewed | Security ticket + code pattern và remediation owner | Cần review, không hoàn toàn auto |

**Quy tắc:** Có thể **auto dedupe confidence cao**, nhưng đừng tự gộp hai findings chỉ vì cùng CWE trong service. Hai SQL injections ở handlers khác nhau có thể cần hai fixes độc lập.

### 10.2. Pseudocode reconcile

~~~text
for result in current_scan_results:
    if exact_native_fingerprint_matches_existing:
        link_to_existing_case()
    else if strong_semantic_match_with_source_sink_context:
        queue_reviewer_confirmation()
    else:
        create_potential_new_case()

for old_case not seen_in_current_run:
    if scan_complete_for_original_scope_and_rule:
        queue_fix_or_rule_drift_verification()
    else:
        mark_unverified_due_to_coverage_or_tool_gap()
~~~

Không tự đóng finding vì không xuất hiện trong **một** run không hoàn chỉnh. SARIF chứa **results**, không phải inventory đầy đủ các file thực sự scanned.

## 11. Semgrep: baseline khi bắt đầu dùng thực tế

**Semgrep** có chế độ scan mã nguồn và các workflows/platform theo edition, version và entitlement. Trong adoption nên tách:

- **Baseline full scan:** chụp toàn bộ scope source hợp lệ, lưu raw results + tool diagnostics.
- **Diff-aware / PR scan:** kiểm vấn đề mới trên PR theo cấu hình sản phẩm đang dùng.
- **Triage decisions:** FP, acceptable risk, other với reviewer/evidence.
- **Ruleset change:** mỗi rule phải có tests và version được kiểm soát.
- **Policy enforcement:** mới đầu monitor/comment, sau đó block các rules có độ chính xác cao.

### 11.1. Lệnh tham khảo cho Semgrep CLI

~~~bash
# Chỉ chạy trong repository lab/được phép.
semgrep --version

# Full scope scan dùng config đã được team duyệt:
semgrep scan \
  --config ./security-rules \
  --json \
  --output semgrep-baseline.json \
  src

# Validate/test custom rules trước khi đưa vào policy:
semgrep validate --config ./security-rules
semgrep test ./security-rules
~~~

Không giả định mọi bản Semgrep có CLI syntax hoàn toàn giống nhau; kiểm **semgrep --help**/docs của phiên bản đang pin. Kết quả JSON có thể chứa source excerpts; lưu ở restricted CI artifact, không commit raw reports có secrets.

### 11.2. Diff-aware không thay full scan

Một PR scan có thể chỉ xét changed code và new findings (theo Semgrep Platform/CI hoặc workflow cụ thể). Không lấy tỷ lệ **new findings = 0** để khẳng định backlog hiện hữu đã hết. Chạy **nightly/release full scan** và giữ explicit T0.

### 11.3. Semgrep triage và ignore reasons

Semgrep Platform có các quy trình triage như **false positive**, **acceptable risk** và **other**. Nhưng cách hiển thị hoặc điều khiển cụ thể phụ thuộc version/product. Một issue đúng nhưng được hoãn vì business constraints là **acceptable risk**, không phải false positive. Giữ owner, justification và expiry.

### 11.4. Cẩn thận với nosemgrep/ignore globs

- Một **nosemgrep** hoặc ignore path làm giảm findings, không phải remediation.
- **.semgrepignore** có thể bỏ thư mục production quan trọng.
- Nếu baseline rule pack đổi, kết quả trước/sau có thể không so trực tiếp.
- “No finding” khi parser/scan bị skip là **INCOMPLETE**, không phải safe.
- Một rule quá rộng cần **giảm FP bằng test fixtures và pattern refinement**, không tắt toàn SAST.

## 12. CodeQL: code scanning alerts, dismissal và rule drift

**CodeQL** có thể chạy qua GitHub code scanning hoặc CLI/CI. Chất lượng baseline phụ thuộc database extraction, query suite, languages, build mode và kết quả upload.

### 12.1. Những đối chiếu bắt buộc

- Repo/branch/commit của result.
- CodeQL setup **default/advanced**, selected languages.
- Query suite/rule pack và versions.
- Database extraction status/compiled language build.
- Alert native ID, rule, path, severity/security severity.
- Alert state: open/fixed/dismissed, dismissal reason/comment.
- Default branch vs PR affected branches.
- Scan file/language health và parser diagnostics.

### 12.2. GitHub code scanning không có kết quả trong PR là gì?

Theo GitHub docs, PR annotations phụ thuộc vào vị trí lines liên quan trong **diff**. Một issue cũ nằm ngoài diff có thể không xuất hiện trên PR, dù vẫn có trong default-branch backlog. Vì vậy **PR check clean không chứng minh repository clean**. Ngoài ra default setup có thể được bật nhưng không scan khi không có language phù hợp/analysis thất bại; cần kiểm tool status và analysis jobs thực tế.

### 12.3. Dismissed không đồng nghĩa fixed

GitHub cho phép dismiss alert và lưu lý do, có thể reopen. Khi dùng GitHub làm nguồn baseline, phải xuất cả **state và dismissal reason**; không chỉ đọc “Open alerts count”. Phải giữ history về loại quyết định và người ra quyết định theo governance.

### 12.4. Một case thay đổi detector

~~~text
T0:
  CodeQL security-and-quality suite, 78 alerts.

T1:
  Query suite broadened; 93 alerts, same source SHA.

Likely classification:
  newly detected due to query scope/engine change,
  not 15 newly introduced code vulnerabilities.
Action:
  triage newly observed results, update baseline version.
~~~

Những con số là ví dụ; không mặc định mọi result khác thuộc cùng một root cause.

## 13. ZAP: DAST baseline là target, phiên đăng nhập và hành vi ứng dụng

DAST không có một “file baseline” theo source SHA duy nhất. Với ZAP, một baseline có ý nghĩa phải gắn **artifact đang deploy**, **cấu hình môi trường**, **đăng nhập/role**, **endpoint inventory**, **crawl/import mode**, **passive/active checks** và **độ bao phủ đã exercise**.

### 13.1. ZAP baseline có nhiều tầng

| Tầng | Câu hỏi | Bằng chứng |
|---|---|---|
| Environment | Ứng dụng đang chạy đúng release? | Image digest, config/flags |
| Authorized scope | Host/path/method nào được quét? | Context + written approval |
| Authentication | Session có đúng user/tenant và còn hiệu lực? | /me positive/expired negative |
| Discovery/import | Scanner biết bao nhiêu operation? | ZAP Sites + OpenAPI import |
| Execution | Operation nào được gọi đúng body/state? | Redacted HTTP History |
| Security validation | Business assertions nào đã pass/fail? | Role/object/state test harness |
| Scanner checks | Passive/active rules nào được bật? | AF plan/alerts/diagnostics |
| Safety | Egress/rate/destructive paths đúng policy? | Safeguards, incident log |

### 13.2. “ZAP Baseline Scan” và “T0 baseline” không đồng nghĩa

ZAP có một **baseline scan** workflow thiên về spider và **passive scan**, khác với “baseline” trong chương trình quản trị bảo mật (ảnh chụp tài sản/phát hiện/trạng thái triage). Một lần ZAP baseline scan không chứng minh đã chạy active attacks hay BOLA tests. Hãy ghi **scan mode** thay vì dùng tên “baseline” để tạo false assurance.

### 13.3. Cảnh báo trang login

~~~text
T0 run:
  OpenAPI operations inventoried: 24
  ZAP spider discovered public paths: 5
  Private operations exercised with test identity: 0
  Alerts: 0 high / 0 medium
  Auth /me smoke: FAIL

Proper T0 classification:
  AUTH_INCOMPLETE / DAST_COVERAGE_GAP
  NOT "baseline clean"
~~~

Có thể giữ run này để làm bằng chứng *scanner cấu hình sai*, nhưng không dùng làm baseline security assurance của private API.

### 13.4. Theo dõi noise của ZAP

- Cùng header thiếu có thể được báo trên nhiều URLs/roles.
- Passive alert confidence khác exploitability.
- Redirect/page login lặp có thể tạo nhiều kết quả ít giá trị.
- API import chỉ cho thấy route được biết, chưa đủ handler execution.
- Scan mode/token/login thay đổi làm tập findings biến động.
- Active checks phải được chủ ứng dụng phê duyệt và có request budget.
- “0 alerts” trong run incomplete là **bằng chứng thiếu**, không là kết quả triage sạch.

### 13.5. Dùng Automation Framework exitStatus đúng chỗ

Theo tài liệu ZAP, **exitStatus job** có thể thiết lập mã exit dựa trên mức alert (warnLevel/errorLevel) và nên đặt cuối plan. Tuy nhiên **exit code theo risk level không tự kiểm auth/endpoint coverage**. Thêm external gate kiểm authenticated execution, role scenarios, inventory gaps và scan freshness.

## 14. Gom findings trùng nhau mà không xóa bằng chứng

Một source→sink SQL injection có thể được báo bởi Semgrep và CodeQL, trong khi ZAP xác nhận unsafe behavior ở một API path. Không nên tạo ba ticket fix cùng dòng, nhưng cũng không xóa thông tin ba công cụ đã quan sát.

### 14.1. Nhận diện root cause trùng

~~~mermaid
flowchart LR
    S["Semgrep finding"] --> MATCH["Correlate root cause"]
    Q["CodeQL finding"] --> MATCH
    Z["ZAP runtime evidence"] --> MATCH
    MATCH --> TICKET["One canonical remediation ticket"]
    TICKET --> LINKS["Keep all native refs and paths"]
    TICKET --> TEST["Source + runtime regression evidence"]
~~~

### 14.2. Cẩn thận không gộp quá tay

| Hai findings | Có thể gộp? | Cần kiểm |
|---|---|---|
| Semgrep và CodeQL cùng query builder source→SQL sink | Có nếu chung fix | Same source/sink, method, root cause |
| ZAP SQLi ở /search và CodeQL báo same handler | Có thể | Traces/call chain và runtime confirmation |
| Hai SQLi ở hai services dùng cùng helper | Có thể nhiều instances | Shared library fix và consumers |
| BOLA GET invoice A/B và BFLA DELETE invoice | Không mặc định | Object-vs-function policy |
| Hai ZAP missing headers ở nhiều routes | Có thể config-level fix | Gateway/nginx/root cause |
| Một XSS và một CSRF cùng /profile | Không | Hai classes và fixes riêng |
| Same CWE but different sources | Không tự gộp | Remediation ownership khác |

**Dedupe là quyết định về quản lý remediation**, không phải phép xóa evidence. Ghi **duplicateOf** và danh sách native references; sau khi fix chung, xác minh tất cả affected paths.

### 14.3. Đếm đúng số liệu

~~~text
Raw tool findings at T0:
  Semgrep: 80
  CodeQL: 60
  ZAP: 20
  Raw total: 160

Reviewed duplicate overlaps: 30 instances
Canonical security cases: 130

Among 130:
  confirmed: 50
  needs investigation: 35
  false positive: 25
  accepted risk: 10
  not applicable/other: 10
~~~

Dữ liệu giả; không trừ 30 overlaps trước khi reviewer xác nhận. Báo rõ **raw alerts** và **canonical cases** để không lẫn.

## 15. Noise taxonomy: “nhiễu” không đồng nghĩa tất cả đều false positive

Một chương trình thất bại khi dùng duy nhất nhãn **ignore** cho mọi finding khó xử lý.

| Trạng thái | Định nghĩa | Cách xử lý |
|---|---|---|
| **TRUE_POSITIVE_CONFIRMED** | Detector chỉ đúng vấn đề theo threat model | Fix/mitigate/risk accept có thời hạn |
| **FALSE_POSITIVE** | Detector khẳng định flow/issue sai | Chứng minh, cải tiến rule và negative fixture |
| **DUPLICATE** | Cùng root cause với case khác | Link canonical ticket |
| **MITIGATED_EXTERNALLY** | Code path thật, có control runtime | Đánh residual risk/expiry, không coi FP |
| **NOT_REACHABLE_CURRENTLY** | Chưa reachable trong build/feature state | Có bằng chứng, review khi config đổi |
| **OUT_OF_SCOPE_APPROVED** | Đã loại khỏi program theo chính sách | Ghi alternative control và owner |
| **ACCEPTABLE_RISK** | Vấn đề có thật, risk owner chấp nhận | Time-boxed exception |
| **RULE_UNSUPPORTED** | Rule/engine chưa model được | Detector coverage gap |
| **SCAN_INCOMPLETE** | Parser/auth/tool/network thất bại | Fix scan và rerun |
| **NEEDS_INVESTIGATION** | Chưa đủ evidence | Triage deadline/owner |

### 15.1. Nhiễu bốn loại

- **Signal noise:** rule quá rộng, không kiểm taint/source–sink, FP nhiều.
- **Presentation noise:** một lỗi hiện hàng trăm dòng hoặc alerts trùng.
- **Operational noise:** scanner lỗi, report cũ, login-only, parse errors nhưng UI vẫn tạo alerts.
- **Governance noise:** alerts không owner, không severity policy, không triage reason, không expiry.

Sửa từng loại bằng biện pháp riêng. **Không giảm noise presentation bằng cách tắt một detector thật có giá trị**.

### 15.2. “Cần review” là trạng thái trung thực

Một finding có thể chưa xác nhận do thiếu credentials/staging/ownership; **NEEDS_INVESTIGATION** có SLA và owner tốt hơn gắn FP giả để làm dashboard sạch.

## 16. Phân loại đúng false positive và false negative

**False positive (FP)** là scanner báo điều kiện nguy hiểm trong khi giả thuyết detector sai theo scope/rule. **False negative (FN)** là một trường hợp nguy hiểm trong known test corpus bị scanner bỏ sót.

### 16.1. Những ví dụ cụ thể

| Phát hiện | Phân loại hợp lý |
|---|---|
| Rule nhận FakeCache.getForObject là HTTP call, nhưng không network | Có thể FP sau xác minh type |
| Code nhận URL tùy ý nhưng firewall chặn outbound | Dataflow đúng, có mitigating control; không tự FP |
| Header được echo trong HTML nhưng output encoded đúng | Có thể FP tùy rule/context |
| Code có authz check ở middleware mà rule chỉ nhìn controller | Needs context; có thể FP ở detector |
| Code có BOLA nhưng ZAP không có user tenant B | FN của test coverage/không tested, không nhất thiết engine |
| Source có SQL injection nhưng query rule disabled | Detector/coverage gap |
| Cảnh báo bị suppress bằng comment | Suppressed, không phải Fixed |
| Legacy vuln không có exploit public | Chưa chứng minh unreachable, không tự safe |

### 16.2. Từ một FP đến cải tiến detector

1. Lưu finding path/rule/version và full redacted context.
2. Xác minh actual receiver type/flow/guard.
3. Tạo **negative fixture** cho mẫu an toàn.
4. Bổ sung positive fixture đảm bảo không đánh mất detection.
5. Chỉnh rule/query/model ở protected rules repository.
6. Chạy test suite và full sample scan.
7. So FP rate, recall và performance.
8. Cập nhật triage reason/duplicate links.
9. Kiểm những suppressions tạm có còn cần thiết.
10. Không bỏ rule hoàn toàn khi có nhiều genuine cases.

### 16.3. Hạn chế của recall trong production

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}
\]

Chỉ tính recall trên **labeled fixtures/corpus có ground truth**; trong production, số lỗ hổng chưa biết **không quan sát được**. Không coi “0 false negatives được ghi nhận” thành 100% recall.

## 17. Triage playbook: xử lý một finding từ đầu đến quyết định

~~~mermaid
flowchart TD
    ALERT["New scanner alert"] --> HEALTH{"Run complete/within scope?"}
    HEALTH -- "No" --> INCOMPLETE["Fix scanner / mark incomplete"]
    HEALTH -- "Yes" --> ROOT{"Duplicate same root cause?"}
    ROOT -- "Yes" --> DUP["Link canonical issue"]
    ROOT -- "No" --> REAL{"Real vulnerable code or runtime behavior?"}
    REAL -- "No, proven" --> FP["False positive + fixture"]
    REAL -- "Unknown" --> REVIEW["Investigate with due date"]
    REAL -- "Yes" --> RISK{"Asset impact/exposure/controls"}
    RISK --> FIX["Fix and retest"]
    RISK --> MIT["Mitigated externally / residual risk"]
    RISK --> ACC["Risk acceptance with approval/expiry"]
    FIX --> VERIFY{"Retest code+runtime evidence"}
    VERIFY -- "Pass" --> CLOSED["Fixed verified"]
    VERIFY -- "Fail" --> FIX
~~~

### 17.1. Checklist cho reviewer

- Asset/service owner là ai, code có deploy không?
- Tool, rule, scan config, SHA/build và thời điểm nào?
- Source→sink/HTTP request thực sự có không?
- Nguy cơ thuộc authz, injection, SSRF, XSS, crypto, config hay dependency?
- Có data/tenant/role, network exposure, runtime context nào?
- Có local validations, policy guards, WAF, egress, feature flags?
- Có evidence cho FP hoặc duplicate, hay chỉ nhận xét cảm tính?
- Impact và exploit preconditions có được mô tả?
- Có đường fix với owner, PR, regression test?
- Có điều kiện cần rollback/risk acceptance nếu chưa thể fix?

### 17.2. Decision record nhỏ

~~~yaml
# Internal triage ledger, not native scanner alert status.
triage:
  trackingId: "SEC-2026-0017"
  decision: "TRUE_POSITIVE_CONFIRMED"
  reviewer: "appsec"
  owner: "billing-team"
  severityNative: HIGH
  riskTier: HIGH
  reachability: "VALIDATED_IN_ISOLATED_STAGING"
  dataSensitivity: SENSITIVE
  evidence: "restricted://triage/SEC-2026-0017"
  remediationTicket: "SEC-FIX-0017"
  dueDate: "YYYY-MM-DD"
  nextReviewDate: "YYYY-MM-DD"
  rationale: "Request parameter reaches raw SQL execution"
~~~

Không để **reviewer = owner = risk acceptor** trong các case nhạy cảm nếu policy yêu cầu separation of duties.

## 18. Ưu tiên rủi ro: severity scanner chỉ là đầu vào

Một ranking hợp lý có thể cân nhắc:

\[
\text{Priority} =
f(\text{TechnicalSeverity},
\text{Reachability},
\text{Exposure},
\text{DataImpact},
\text{BusinessCriticality},
\text{CompensatingControls})
\]

Không tạo một điểm số giả có vẻ chính xác nếu chưa thiết kế model và chuẩn hóa input.

### 18.1. Ví dụ ưu tiên

| Case | Tool severity | Điều kiện | Ưu tiên minh họa |
|---|---|---|---|
| SQLi public API, confirmed with fake data | High | Internet exposed, sensitive fields | P0/P1 |
| Potential SSRF in code path behind disabled feature | High | Not deployed, review evidence | Review then lower/keep |
| Missing security header on static public asset | Medium | Little impact after context | P3 |
| BOLA tenant invoice confirmed runtime | Medium by generic tool | Sensitive cross-tenant exposure | P0/P1 |
| Hardcoded test credential in fixture, non-deployed | High | No active secret, scope documented | FP/low risk per evidence |
| Reused secret in CI production repo | Medium by scanner | Live deployment credential | Urgent action |

**Priority business có thể khác tool severity** theo bằng chứng, nhưng đừng âm thầm overwrite native score; lưu hai giá trị tách biệt.

### 18.2. Cẩn trọng khi severity giảm nhờ control ngoại vi

Một WAF, feature flag, VPN, egress deny có thể giảm exposure, nhưng cấu hình đổi có thể làm issue reachable. Đặt **re-review trigger** theo asset/host/rule change, không kết luận permanent FP.

### 18.3. Khi nào escalate khẩn cấp?

Issue được xác nhận có **bypass auth, data exfiltration hoặc secret sống đang bị lộ**, exploit phổ biến hoặc ảnh hưởng asset quan trọng cần escalation theo chính sách emergency/incident ngay. Roadmap không thay quyền ưu tiên khẩn cấp.

## 19. Xử lý suppression/ignore đúng quản trị

Giảm nhiễu bằng suppression là cần thiết trong một số trường hợp, nhưng suppression sai có thể trở thành **lỗ hổng giám sát**.

### 19.1. Ba loại hành động khác nhau

| Hành động | Bản chất | Điều cần ghi |
|---|---|---|
| **Fix** | Sửa source/config để security property đạt | PR, test, scan verify |
| **False-positive dismissal** | Kết luận detector sai | Evidence, reviewer, rule regression |
| **Risk acceptance** | Vấn đề thật được cho phép tồn tại có hạn | Business risk owner, expiry, compensating controls |
| **Temporary suppression** | Giảm cảnh báo tạm | Scope hẹp, ticket, expiry, review |
| **Duplicate closure** | Tham chiếu root cause khác | Canonical tracking ID |
| **Out-of-scope exclusion** | Không thuộc phạm vi scan đã duyệt | Owner, alternative test, policy rationale |

### 19.2. Các tầng suppression

- **Finding-level**: triage một issue cụ thể trên platform.
- **Line/local**: nosemgrep hoặc annotation tương ứng với lý do.
- **Path-level**: ignore files/folders trong scanner config.
- **Rule-level**: tắt rule cho một nhóm repo hoặc toàn organization.
- **Global policy**: bỏ một category security khỏi gates.

Mức scope càng rộng, rủi ro **che findings tương lai** càng lớn. Ưu tiên **fix detector** hoặc targeted triage hơn suppression ở mức toàn hệ thống.

### 19.3. Bốn điều kiện cần

1. Có **lý do cụ thể** (FP, accepted, duplicate, prohibited target) và evidence.
2. Có **chủ sở hữu** cùng reviewer/approver thích hợp.
3. Có **thời hạn hoặc change trigger** để xem lại.
4. Có **scope chính xác** và kiểm không làm mất positive security fixtures.

### 19.4. Ví dụ quyết định đúng

~~~text
Issue: SEC-2026-0017 (SQLi pattern)
Disposition: TRUE_POSITIVE
Decision: Fix in two sprints under approved SLA
Temporary mitigation: disable unsafe search filter behind flag
Risk owner approval: required
Suppression: NO global disable of java.sql-injection rule
Review trigger: deploy/config/rule change, or waiver expiry
~~~

Một finding bị đóng trên GitHub vì dismissed có thể **không xuất hiện như open alert ở scan sau**, nhưng security ticket/accepted-risk ledger vẫn phải còn nếu issue thật chưa sửa.

## 20. Code owners không đồng nghĩa finding owners

**CODEOWNERS** định hướng người review path trong repository; trong monorepo, một file có thể dùng chung bởi nhiều services. Một finding DAST có thể ở gateway hoặc runtime config chứ không ở một path mã nguồn. Vì vậy cần **mapping nhiều chiều**.

### 20.1. Bốn vai trò trách nhiệm riêng

- **Asset/service owner:** chịu trách nhiệm lâu dài cho thành phần.
- **Finding triage owner:** xác nhận signal, phân loại rủi ro và mở ticket.
- **Remediation owner:** thực hiện code/config fix và regression.
- **Risk acceptance owner:** người có thẩm quyền quyết định chấp nhận rủi ro còn tồn tại.

Có thể cùng một cá nhân đảm nhiệm nhiều trách nhiệm ở team nhỏ, nhưng high-risk acceptance nên có approval độc lập.

### 20.2. Owner routing rule gợi ý

~~~text
if finding has repository/module mapping:
    primaryRemediationOwner = serviceCatalog.owner(repo, module)
elif finding is gateway/WAF/ingress config:
    primaryRemediationOwner = platformServiceOwner
elif finding is runtime endpoint and API owner known:
    primaryRemediationOwner = apiOwner(operation)
elif finding is shared library used by many services:
    remediationOwner = libraryMaintainer
    affectedServiceOwners = allDeployedConsumers
else:
    owner = appsecTriageQueue
    status = UNASSIGNED_NEEDS_ROUTING
    routeDue = nextBusinessDay()
~~~

**Không để triage queue là owner vĩnh viễn**. AppSec phối hợp, nhưng team có quyền sửa asset phải được giao remediation. Một case có thể có **primary owner** và nhiều affected owners.

### 20.3. Ranh giới owner khi có nhiều teams

| Finding | Team nhận đầu tiên | Các bên cần phối hợp |
|---|---|---|
| SQLi trong backend billing | Billing dev | AppSec, database owner |
| Cookie attributes từ API gateway | Platform gateway | IAM, app team |
| BOLA invoice access | Billing API owner | Product authz owner, AppSec |
| Webhook SSRF trong shared lib | Library maintainer | Tất cả consuming services |
| CodeQL database không extract Kotlin | Platform/build owner | Kotlin team, AppSec |
| ZAP không login SPA | DAST operator/platform | IAM, frontend team |
| Exception chấp nhận 60 ngày | Designated risk owner | AppSec, engineering owner |

## 21. RACI: ai làm gì ở mỗi bước?

Một mô hình tham khảo:

| Hoạt động | AppSec | Dev/Service owner | Platform/DevOps | Product/API owner | Risk owner |
|---|---|---|---|---|---|
| Chọn pilot và service inventory | C | A/R | C | C | I |
| Chọn security rules/query suite | A/R | C | R | I | I |
| Chạy/tối ưu scanner và CI | C | R | A/R | I | I |
| Cấu hình DAST auth/role scope | A/R | R | R | C | I |
| Xác nhận finding có thật | A/R | R | C | C | I |
| Phân loại FP/duplicate | A/R | C | I | I | I |
| Sửa source và regression | C | A/R | C | C | I |
| Sửa gateway/CI config | C | C | A/R | I | I |
| Tính business impact | C | R | I | A/R | C |
| Chấp nhận residual risk | C | C | I | C | A/R |
| Theo dõi aged backlog | A/R | R | C | C | I |
| Đặt release gate và exceptions | A | R | R | C | C |

**R** thực hiện, **A** chịu trách nhiệm cuối, **C** tham vấn, **I** được thông báo. Đây là cấu hình mẫu; phải điều chỉnh theo cơ cấu tổ chức thực tế và tránh trạng thái không ai accountable. Không để “mọi người đều R” che mất một **primary ticket owner**.

### 21.1. Security champion không phải AppSec thay thế

Security champion trong nhóm dev giúp giải thích finding, tổ chức rule tests, phối hợp fix và nhận feedback; **không tự có quyền accept High risk** chỉ vì biết security.

### 21.2. Khi owner nghỉ việc hoặc service đổi team

Một ticket cần gắn **service catalog key**, không chỉ email cá nhân. Khi ownership chuyển, tự reassign từ on-call/manager mapping và giữ audit trail. Unassigned tickets phải có SLA ngắn để routing.

## 22. SLA và deadline: không dùng một số ngày cho mọi tình huống

**SLA minh họa** có thể chia hai trục:

1. **Time to triage:** từ khi finding có bằng chứng hợp lệ đến khi phân loại và gán owner.
2. **Time to remediate:** từ khi rủi ro xác nhận đến khi fix/mitigation và verification.

### 22.1. Bảng ví dụ (không phải chuẩn bắt buộc)

| Risk level | Triage target | Remediation target | Điều kiện |
|---|---|---|---|
| **Critical validated** | Trong 1 ngày làm việc hoặc khẩn hơn | 48–72 giờ hoặc theo incident process | Exposure thực |
| **High validated** | 2 ngày làm việc | 14 ngày lịch | Ưu tiên trong sprint |
| **Medium validated** | 5 ngày làm việc | 30–60 ngày lịch | Theo owner/risk |
| **Low validated** | 10 ngày làm việc | 90 ngày lịch | Theo backlog |
| **Unverified FP/duplicate** | 5 ngày làm việc | Không có fixed SLA cho code | Cần triage evidence |
| **Scanner incomplete** | Trong ngày nhận tín hiệu nếu release gate | Rerun theo release SLA | Không coi 0 issues |
| **Unassigned** | 1 ngày làm việc | — | Ownership escalation |

Các ngưỡng này chỉ là **gợi ý để người học thực hành**; không phải quy định OWASP, CodeQL hay Semgrep. Tổ chức phải dựa vào contractual obligations, vulnerability exposure, risk appetite, capacity và quy định pháp lý ngành.

### 22.2. SLA bắt đầu lúc nào?

Định nghĩa rõ **detection time, triage completion, risk confirmation, ticket owner acknowledgment, fix merged, fix deployed, verification pass**. Không thay ngày phát hiện theo mỗi lần scanner re-reports để “reset clock”.

### 22.3. Escalation

- Finding confirmed critical và reachable → bảo mật trực/on-call.
- Owner không nhận ticket theo triage SLA → service manager.
- Exception hết hạn → risk owner + AppSec review, tránh auto-extend.
- Scanner mandatory incomplete trước release → pipeline policy gate, platform owner.
- Aged backlog không đổi 2 kỳ review → portfolio risk review.

## 23. Ticket chất lượng: đủ context để developer sửa được

Một finding ticket thiếu source/sink, reproduction và expected behavior thường bị trả về AppSec nhiều lần. Ticket tốt nên ngắn nhưng **actionable**.

~~~yaml
# Generic issue schema; not native GitHub/Semgrep/ZAP format.
ticket:
  id: "SEC-FIX-0017"
  title: "Potential SQL injection in invoice search filter"
  primaryOwner: "billing-team"
  appSecReviewer: "appsec-reviewer"
  businessRiskOwner: "billing-product-risk-owner"
  assetId: "billing-api"
  sourceCommit: "DEMO-SHA-A"
  deployedBuild: "DEMO-IMAGE"
  sources:
    - tool: "semgrep"
      findingRef: "SEMGREP-DEMO-41"
    - tool: "codeql"
      findingRef: "CODEQL-DEMO-5"
  severity: HIGH
  businessRisk: HIGH
  status: CONFIRMED_PENDING_FIX
  summary: "User input reaches raw SQL construction"
  evidence: "restricted://SEC-FIX-0017"
  expectedBehavior: "All query parameters are bound, ownership enforced"
  remediationProposal: "Use parameter binding and approved query API"
  acceptanceTests:
    - "Safe fixture input does not alter SQL structure"
    - "Authorization response excludes other-tenant rows"
  ownerAcknowledged: false
  dueDate: "YYYY-MM-DD"
  exceptionId: null
~~~

### 23.1. Các thông tin không nên đưa vào ticket công khai

- Production credentials, unredacted JWT/cookies.
- PII hoặc khách hàng thật trong HTTP response.
- Exploit payload cần truy cập dữ liệu ngoài scope.
- Full DB dumps hoặc private certificates.
- Chi tiết hệ thống bên thứ ba không liên quan.

Dùng **restricted evidence refs** và test fixtures; report một bằng chứng đủ để developer sửa mà không phát tán secrets.

### 23.2. Acceptance criteria của một ticket

- Có code/config change review bởi owner.
- Unit/integration tests cho security property.
- SAST rule/query match đã biến mất vì fix thật, không vì ignore.
- DAST retest nếu vấn đề là runtime/authz.
- Trên đúng commit/build/deploy artifact.
- Không tạo regression nghiệp vụ/bảo mật.
- Ticket được đóng **FIXED_VERIFIED** sau validation, không chỉ sau merge.

## 24. Ownership hoạt động xuyên suốt vòng đời một finding

~~~mermaid
flowchart LR
    DETECT["Scanner produces evidence"] --> QUEUE["AppSec triage queue"]
    QUEUE --> ROUTE["Service catalog / CODEOWNERS routing"]
    ROUTE --> ACK["Engineering owner acknowledges"]
    ACK --> TRIAGE["TP/FP/duplicate/risk assessment"]
    TRIAGE --> FIX["Fix or approved mitigation"]
    FIX --> RETEST["Re-scan + security regression"]
    RETEST --> CLOSE["Close verified or reopen"]
    TRIAGE --> ACCEPT["Risk owner signs time-bound exception"]
    ACCEPT --> REVIEW["Expiry and material-change review"]
~~~

### 24.1. Bốn mốc trách nhiệm

| Mốc | Cần ai ký/đánh dấu? |
|---|---|
| **Finding received** | Pipeline/importer xác nhận đủ metadata |
| **Owner assigned** | Service owner hoặc manager nhận trách nhiệm |
| **Triage decision** | AppSec reviewer + team evidence |
| **Risk accepted / fixed verified** | Risk owner với accepted; AppSec/QA với fixed |

### 24.2. Tránh bẫy “owner nào cũng đúng”

Một alert **CORS** ở API có thể xuất phát từ gateway config, service middleware hoặc CDN. Routing sơ bộ đến API owner là hợp lý, nhưng sau root-cause analysis có thể chuyển remediation cho platform. Giữ **primary ticket owner** đến khi team mới xác nhận nhận việc; tránh vòng chuyển ticket vô tận.

## 25. Developer workflow: từ PR annotation đến verified fix

Developer cần nhận **đúng evidence, đúng người và đúng mức ưu tiên**, không chỉ 200 cảnh báo chung chung.

~~~mermaid
flowchart TD
    PR["Developer opens PR"] --> SCAN["CI scan+health+scope"]
    SCAN --> NEW{"New blocking candidate?"}
    NEW -- "No" --> NORMAL["Normal review, track legacy debt"]
    NEW -- "Yes" --> ANN["PR annotation: rule/flow/fix/owner"]
    ANN --> ANSWER{"Developer response"}
    ANSWER -- "Fix" --> RETEST["Patch and rerun tests"]
    ANSWER -- "Possible FP" --> APPS["AppSec review evidence"]
    ANSWER -- "Risk exception" --> RISK["Risk-owner approval"]
    RETEST --> NEW
    APPS --> NEW
    RISK --> NEW
~~~

### 25.1. Một luồng phản hồi hợp lệ

- **Fix:** có PR code/config, security test và scan verify.
- **FP claim:** chứng minh source/sink, receiver type, guard hoặc response khác rule giả định.
- **Duplicate:** chỉ ra canonical ticket, root cause chung.
- **Accepted risk:** có business impact, compensating controls, approver, expiry.
- **Not reachable:** có deploy/feature/config evidence; không chỉ ý kiến.
- **Scanner issue:** parser error, file skips, rule/engine version và reproducibility.
- **Wrong owner:** cập nhật service-catalog routing, giữ tracking.

Một developer có thể phản hồi finding nhưng **không tự cấp quyền suppress High risk không có reviewer**. Security policy và CODEOWNERS cần bảo vệ khỏi thay đổi làm bypass scan.

### 25.2. Ba tầng feedback

| Tầng | Vai trò |
|---|---|
| IDE/local | Developer feedback sớm, không nhất thiết là gate |
| PR comment/annotation | New candidate có source/sink và cách xử lý |
| Portfolio/release review | Legacy backlog, SLA, risk exceptions và trends |

## 26. Rollout gate theo nấc: observe → comment → selective block

| Nấc | Cách vận hành | Cửa ra |
|---|---|---|
| **Observe** | Full baseline, monitor-only, measure FP/coverage | Scan health + T0 evidence |
| **Comment** | Annotate high-signal new findings, chưa chặn đại trà | Developer feedback và triage SLA |
| **Selective block** | Block rules high-confidence/high-risk được duyệt | Stable precision, exception workflow |
| **Scale** | Thêm services/languages/roles, full nightly scans | Coverage và ownership bền vững |

### 26.1. Observe không là “bỏ qua”

Ngay ở giai đoạn monitor, **confirmed critical reachable issue** vẫn phải xử lý theo incident/security policy. Baseline legacy debt có remediation owner và SLA. Không dùng “pilot” để trì hoãn lỗ hổng nghiêm trọng.

### 26.2. Chọn rules để block

- Ưu tiên source→sink rõ, remediation cụ thể và ít FP.
- Có **positive/negative test fixtures**, engine/version pin.
- Được triage trên representative corpus trước.
- Đã phân biệt newly introduced với newly detected vì đổi rule pack.
- DAST business assertions có controls, không chỉ generic alert count.
- Có quy trình reviewer/waiver và rollback rule regression.

### 26.3. Khi rule mới làm CI ồn ào

Không tắt toàn SAST. Có thể đưa **riêng rule** về review-only sau phê duyệt, thêm fixtures, kiểm missed TPs, sửa source/sink modeling rồi rollout lại. Lưu audit trail.

## 27. CI quality gate theo lớp thay vì một ngưỡng alerts

~~~mermaid
flowchart TD
    SHA["Checkout expected commit"] --> INV["Asset inventory and required controls"]
    INV --> TOOL["SAST and authorized DAST"]
    TOOL --> HEALTH{"Scan/report healthy?"}
    HEALTH -- "No" --> INCOMP["INCOMPLETE"]
    HEALTH -- "Yes" --> COVER{"Required coverage?"}
    COVER -- "No" --> GAP["COVERAGE_GAP"]
    COVER -- "Yes" --> BLOCK{"Blocking new risk / expired waiver?"}
    BLOCK -- "Yes" --> FAIL["FAIL or POLICY_BLOCK"]
    BLOCK -- "No" --> PASS["PASS for tested scope"]
~~~

### 27.1. Bốn trụ cột

1. **Tool health:** scanner chạy hết, output parse được, query/rule enabled, artifact đúng SHA.
2. **Coverage:** repository/source/language và authenticated DAST operation/role được kiểm.
3. **Security findings:** các confirmed/new high-risk cases theo policy, cùng old debt holds.
4. **Governance:** suppressions, waivers, CODEOWNERS và approval có hiệu lực.

### 27.2. Pseudocode gate

~~~text
function decide(run, baseline, policy):
    if run.sourceSha != expectedSha:
        return STALE_RESULT
    if run.requiredScannerFailed or run.reportMissing:
        return INCOMPLETE
    if run.rulesetNotApproved:
        return POLICY_REVIEW
    if run.mandatoryLanguageOrSourceGap:
        return COVERAGE_GAP
    if run.dastRequired and not run.identityVerified:
        return AUTH_INCOMPLETE
    if run.dastRequired and run.operationCoverage < policy.floor:
        return COVERAGE_GAP
    if run.highRiskAuthorizationGap > policy.maxGap:
        return COVERAGE_GAP
    if run.confirmedBlockingNewIssue or run.expiredRiskException:
        return FAIL
    return PASS_FOR_TESTED_SCOPE
~~~

**Pseudocode** là thiết kế nội bộ, không phải API gốc của scanner. Khi SCAN_INCOMPLETE, 0 findings không được chuyển thành PASS. Các floors phải được service/risk owners duyệt, không sao chép ngưỡng từ ví dụ.

## 28. Mẫu GitHub Actions cho pilot Semgrep

Đây là một **ví dụ workflow chưa chạy**, chỉ dạy thứ tự validation → rule fixtures → scan. Muốn dùng production cần sửa/pin dependencies và thêm coverage gate.

~~~yaml
# .github/workflows/security-pilot.yml -- educational example
name: SAST observe pilot

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep-observe:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Install Semgrep
        run: |
          python -m pip install semgrep
          semgrep --version
      - name: Validate custom rules
        run: |
          semgrep validate --config ./security-rules
      - name: Unit-test rule fixtures
        run: |
          semgrep test ./security-rules
      - name: Scan selected source
        run: |
          semgrep scan \
            --config ./security-rules \
            --json --output semgrep-results.json \
            src
      - name: Save redacted findings for triage
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-observe
          path: semgrep-results.json
          if-no-files-found: warn
          retention-days: 7
~~~

### 28.1. Trước khi áp dụng thật

- Pin **full action commit SHA** và Semgrep version/container digest.
- Nâng chất lượng report: source SHA, rule pack hash, parse/skip diagnostics.
- Không đưa real secrets vào logs hoặc PR fork job.
- Không tính fixture intentionally vulnerable là production finding.
- Bổ sung CodeQL setup riêng đúng build mode và entitlement.
- Chạy ZAP ở authorized staging có identity/endpoint coverage gate.
- Bảo vệ rules, ignores và workflow bằng CODEOWNERS/branch rules.
- Dùng scoped artifact permissions và retention/redaction.
- Chỉ block new high-confidence findings sau pilot.
- Không coi artifact upload hoặc exit 0 là scanner complete.

## 29. ZAP Automation Framework: exitStatus không chứng minh DAST coverage

Một fragment theo **exitStatus job** của ZAP (nên đặt cuối jobs array):

~~~yaml
# Fragment to append to an approved ZAP AF plan, not a complete plan.
- type: exitStatus
  parameters:
    errorLevel: High
    warnLevel: Medium
    okExitValue: 0
    errorExitValue: 1
    warnExitValue: 2
~~~

Theo ZAP docs, AF CLI có exits mặc định **0 khi không report issue, 1 khi error, 2 khi warning**, và exitStatus có thể tùy biến. Nhưng những mã ấy **không chứng minh scanner đã login hay chạm private endpoint**.

### 29.1. External DAST gate

~~~text
target digest = expected release digest?
ZAP Context/user and authorized scope verified?
GET /me returns correct synthetic identity/tenant?
own A/B positive controls valid?
required private route-methods exercised?
role/object/state security scenarios validated?
no missing high-risk operations?
scan errors/warnings/report freshness checked?
active scan only if explicitly approved?
~~~

Nếu **/me 401 và 0 alerts** → **AUTH_INCOMPLETE**, không clean. Nếu scanner import đủ OpenAPI mà toàn requests 401 → discovery có thể đủ, execution vẫn 0. Phải giữ **imported, exercised, validated** tách biệt.

### 29.2. Admin crawl không thay role matrix

Một tài khoản admin thấy mọi API không chứng minh viewer bị chặn BOLA/BFLA. Đặt ma trận **role × operation × tenant/owner × state**, kiểm positive controls và no-side-effects. ZAP có thể quan sát traffic, integration tests mới có business assertions.

## 30. Lộ trình 30–60–90 ngày: người phụ trách và đầu ra

Đây là lộ trình mẫu để biến T0 thành quy trình hoạt động, **không phải SLA áp đặt**. Đội nhỏ có thể kết hợp vai trò, doanh nghiệp lớn có thể cần nhiều kỳ release.

### 30.1. Ngày 0–30: chuẩn bị và đo đường gốc

| Tuần | Hoạt động | Owner chính | Đầu ra |
|---|---|---|---|
| 1 | Chọn pilot services, data tiers và scan scope | AppSec + service owners | Asset inventory, authorization |
| 1 | Chốt repository/module/API/role inventory | API/engineering owners | Versioned manifest |
| 2 | Thiết lập Semgrep/CodeQL/ZAP runners | Platform | Tool health logs, config |
| 2 | Kiểm language extraction và auth smoke | Build + IAM | Source and runtime evidence |
| 3 | Chạy full T0 scans và lưu reports | AppSec/platform | Baseline manifest |
| 3 | Dedupe findings, triage high-risk first | AppSec/owners | Canonical backlog |
| 4 | Tune top noisy rules, thêm fixtures | AppSec/security champions | Rule regression suite |
| 4 | Duyệt RACI, SLA, exceptions | Service/risk owners | Signed process |

**Tiêu chí ra khỏi giai đoạn 1:** biết tài sản nào đã và chưa được quét, lần quét có thể lặp lại, các issues quan trọng có chủ sở hữu, không có khoảng trống scanner nguy hiểm bị che.

### 30.2. Ngày 31–60: đưa feedback vào developer workflow

| Tuần | Hoạt động | Owner chính | Đầu ra |
|---|---|---|---|
| 5 | Bật PR comments cho high-signal rules | Platform/AppSec | Feedback log |
| 5 | Review FP và duplicates hàng tuần | AppSec + dev | Triage cases |
| 6 | Fix top confirmed High/critical backlog | Service teams | PRs + retests |
| 6 | Khắc phục DAST auth/role/endpoint gaps | API/IAM/platform | Coverage evidence |
| 7 | Reconcile ruleset changes so với T0 | AppSec | Change record |
| 7 | Thiết kế selective blocking + exceptions | AppSec/risk | Approved policy |
| 8 | Pilot block một vài rule categories | Platform/champions | Merge impact metrics |
| 8 | Diễn tập incident/risk escalation | Team leads | Tabletop findings |

**Tiêu chí ra khỏi giai đoạn 2:** người phát triển biết cách xử lý alerts; detector noise được đo và giảm; có quy trình chặn vài loại high-confidence findings mà không tê liệt pipeline.

### 30.3. Ngày 61–90: mở rộng và quản lý danh mục rủi ro

| Tuần | Hoạt động | Owner chính | Đầu ra |
|---|---|---|---|
| 9 | Onboard 2–3 services tiếp theo | Service owners | Onboarding packets |
| 9 | Tự động route tickets theo service catalog | Platform | Routing tests |
| 10 | Bổ sung release coverage/exception gates | DevOps/AppSec | Gate test logs |
| 10 | Kiểm full SAST/nightly DAST consistency | Platform/IAM | Trend by run/SHA/role |
| 11 | Review overdue High và accepted risks | Risk owners | Portfolio decisions |
| 11 | Review languages/private endpoints chưa covered | AppSec | Coverage gap ledger |
| 12 | Audit process và ownership handoffs | All owners | Improvements |
| 13 | Chụp T90/rebaseline có kiểm soát | AppSec/platform | T0–T90 retrospective |

**Tiêu chí ra khỏi giai đoạn 3:** một chương trình có owner/SLAs và coverage evidence, blockers chính xác, không nhận scan incomplete là PASS, và backlog cũ được triage/lập kế hoạch.

### 30.4. Không ép cùng roadmap cho mọi service

SaaS multi-tenant cần ưu tiên authz role/object DAST; monorepo JVM cần build/extraction; worker queue cần message flow/source modeling; public marketing site có inventory khác. **Asset risk quyết định thứ tự**, không phải tỷ lệ scanner findings.

## 31. Service onboarding packet: áp cho nhóm mới không cần làm lại từ đầu

~~~yaml
# Internal onboarding schema; all identifiers are illustrative.
service:
  id: "billing-api"
  engineeringOwner: "billing-team"
  businessOwner: "billing-product"
  securityChampion: "billing-security-champion"
  riskAcceptanceOwner: "authorized-risk-owner"
  repository: "demo-org/billing-api"
  languages: [java, yaml]
  mandatoryControls: [semgrep, codeql, zap]
  stagingTarget: "https://billing-staging.example.test"
  authorizedScopeRef: "approval-demo"
  testIdentitiesRef: "secret-manager://demo-only"
  authzMatrixVersion: "roles-v3"
  routeInventoryVersion: "api-v2"
  baselineId: "T0-BILLING-DEMO"
  securityPolicyVersion: "policy-v2"
  firstTriageMeeting: "YYYY-MM-DD"
  escalationGroup: "billing-oncall"
~~~

### 31.1. Một bộ tài liệu đủ để tiếp nhận

1. Asset catalog/owner mapping được duyệt.
2. Source language/build instructions và list required scanners.
3. Ruleset, queries, protected CI config.
4. DAST staging scope, role fixtures, HTTP client auth method.
5. Baseline run ID, SHA và known coverage gaps.
6. Ticket/triage/status conventions.
7. SLA và risk acceptance workflow.
8. Security champion/on-call escalation.
9. Dashboard với numerator/denominator.
10. Plan tiếp nhận scanner errors và detector regressions.

### 31.2. Quyền đọc code và kết quả

Scanner có thể xem private source/secrets/HTTP traffic. Dùng least privilege, audit log, retention và mã hóa trong storage theo chính sách. Một tool được kết nối với CI không mặc định được phép lấy dữ liệu khách hàng production.

## 32. Metrics có ý nghĩa: coverage, accuracy, triage và remediation

Báo cáo phải có **mẫu số, đơn vị, scope, thời điểm**.

### 32.1. Coverage metrics

\[
C_{\text{repo}}=\frac{\#\text{repos required scans complete}}{\#\text{eligible repos}}
\]

\[
C_{\text{file}}=\frac{\#\text{eligible files fully analyzed}}{\#\text{eligible source files}}
\]

\[
C_{\text{authz}}=\frac{\#\text{required authz scenarios validated}}{\#\text{required authz scenarios}}
\]

Đừng dùng SonarQube unit-test line coverage thay file coverage của SAST; hoặc ZAP OpenAPI import thay authenticated handler execution.

### 32.2. Ownership và triage

\[
C_{\text{owner}}=\frac{\#\text{open canonical cases with primary owner}}{\#\text{open canonical cases}}
\]

\[
C_{\text{triageSLA}}=\frac{\#\text{eligible cases triaged within SLA}}{\#\text{eligible cases due for triage}}
\]

\[
\operatorname{ConfirmedPrecision}=\frac{TP}{TP+FP}
\]

**Precision trên corpus triage có selection bias**; nếu chỉ review High, không tự suy precision của mọi Low findings.

### 32.3. Remediation measures

- Median/P90 time-to-triage.
- Median/P90 time-to-remediate theo risk.
- Open confirmed backlog theo aging buckets (0–7, 8–30, 31–90, >90 ngày).
- Overdue High/Critical.
- Reopened after verified fixes.
- Accepted risk, waiver expiry và review triggers.
- New blocking issues fixed before merge.
- DAST auth/coverage incomplete rate.
- Parser/extraction failures và skipped files.
- Developer appeals/FP reversal rate.
- Owner acknowledgment time.

### 32.4. Số alerts giảm không chứng minh security cải thiện

Nếu 200→20 findings vì tắt 80% rules, đó là **giảm detector coverage**. Dashboard phải hiển thị **ruleset hash/version, source/endpoint denominator, scan mode, exclusions** cùng số findings.

### 32.5. Ví dụ ownership sau bốn tuần

~~~text
T0:
  canonical open cases: 120
  assigned primary owner: 75
  ownership coverage = 75/120 = 62.5%

T4:
  open cases: 100
  assigned primary owner: 98
  ownership coverage = 98/100 = 98%
  fixed verified since T0: 15
  time-bound accepted: 5

Improvement:
  ownership improved,
  but count decrease requires separate fix/FP/duplicate/exclusion evidence.
~~~

## 33. Dashboard nên cho thấy hành động tiếp theo, không chỉ màu sắc

| KPI | Giá trị giả | Quyết định |
|---|---:|---|
| Repositories with all required SAST | 9/12 | 3 repo gaps: platform + dev owners |
| Kotlin CodeQL extraction complete | 0/2 modules | Fix build/extractor |
| Authenticated DAST operations | 31/50 | API/IAM route + session work |
| Canonical cases assigned | 98/100 | Route 2 unassigned |
| High confirmed overdue | 3 | Risk owner escalation |
| Unreviewed baseline | 24 | Triage allocation |
| Expired exceptions | 2 | Re-review |
| PR FP appeal rate | 12% | Tune 2 rule families |
| Scanner incomplete jobs | 4/30 | Stabilize runner |
| Newly validated Critical | 1 | Emergency response |

**Các số là giả.** Giữ drill-down tới exact file/route, owner, scan ID, waiver và evidence.

### 33.1. Mẫu số thay đổi qua tuần

~~~text
Week    Eligible repos   Complete scans   Coverage
T0      10               7                70%
T1      12               9                75%
T2      12               11               91.7%
~~~

T0→T1 coverage tăng 5 điểm nhưng có thêm 2 repos trong inventory; phải phân tích source/denominator delta, không đơn thuần gọi “scanner tốt hơn”.

### 33.2. Cách metrics bị làm đẹp sai

- Giảm mẫu số bằng cách loại high-risk services.
- Dismiss hàng loạt mà không có evidence.
- Tắt noisy detectors trước chụp report.
- Dời dueDate để thoát overdue.
- Đánh findings không liên quan là duplicates.
- Dùng N/A cho scan thất bại.
- Gọi PR changed-files scan là full baseline.
- Đếm một login-only DAST run là 100% DAST pass.

**Audit log và duyệt scope change** bảo vệ dashboard khỏi phản ánh sai tình hình.

## 34. Rebaseline có kiểm soát và không xóa lịch sử T0

**Rebaseline** nghĩa là thêm một snapshot T1/T2 với lý do và mapping, không reset nợ hoặc xóa accepted risks.

### 34.1. Triggers cần rebaseline

- Semgrep/CodeQL engine, edition hoặc ruleset/query suite đổi đáng kể.
- Repo đổi ngôn ngữ, monorepo tách modules, build mode thay.
- ZAP mở rộng từ passive sang authorized active hoặc thêm test roles.
- API version/route/inventory thay; ứng dụng chuyển SPA/API host.
- File ignore patterns và exclusions thay.
- DAST target build hoặc feature flags không còn tương đương.
- Scanner fingerprint convention đổi gây alert churn.
- Team/service owner thay sau reorganize.

### 34.2. Quy trình T0→T1

1. Đóng băng T0 asset scope, raw reports, triage và exceptions.
2. Duyệt change request về rule/engine/scope/owner.
3. Chạy common subset để so apples-to-apples nếu khả thi.
4. Phân biệt newly detected do rule expansion với newly introduced in code.
5. Map native fingerprints và canonical cases có reviewer.
6. Giữ open confirmed tickets/accepted risks khi tool im lặng.
7. Chạy positive/negative rule fixtures sau upgrade.
8. Re-review excluded source/operations và waivers.
9. Chụp T1 manifest với version/date/owners.
10. Gửi báo cáo chênh lệch và lý do tới stakeholders.

### 34.3. Mẫu rebaseline record

~~~yaml
rebaseline:
  from: "T0-BILLING-DEMO"
  to: "T1-BILLING-DEMO"
  reason: "Add TypeScript analysis and viewer role DAST"
  sourceShaSame: true
  ruleChanges:
    added: ["typescript-security-pack"]
    removed: []
  inventoryChanges:
    addedLanguageModules: ["frontend:typescript"]
    addedRoles: ["viewer-B"]
  newlyDetected: 22
  newlyIntroducedByCode: 0
  possibleFingerprintDrift: 3
  approvedBy: ["appsec", "service-owner"]
  evidence: "restricted://rebaseline/T1"
~~~

Chỉ ghi **newlyIntroducedByCode: 0** sau khi có bằng chứng source không đổi, không do assumptions. Khi cùng lúc đổi code và rule, có thể đánh **classification pending** cho tới khi so matched config/scope.

## 35. Case study: chương trình bật scanner lần đầu nhận hàng trăm cảnh báo

### 35.1. Nền tảng giả lập

~~~text
billing-api         Java/Spring, multi-tenant REST
identity-service    Java/Kotlin, authentication
billing-ui          TypeScript SPA
export-worker       Kotlin, background queue jobs
shared-http-client  Java, shared across three services
infra-platform      Terraform/Kubernetes/CI YAML

Tools: Semgrep, CodeQL, OWASP ZAP
CI: PR, nightly, release
Test environment: isolated staging with fake tenant A/B
~~~

**Không có target thực bị kiểm.** Tất cả số liệu là minh họa.

### 35.2. Trạng thái T0

| Metric | Value | Ý nghĩa |
|---|---:|---|
| Eligible production repos | 6 | Source inventory |
| Repos đủ SAST required controls | 4 | 4/6 = 66,7% |
| CodeQL Kotlin extraction | 0/2 modules | Language gap |
| REST operations in-scope | 25 | API inventory |
| Authenticated operations exercised | 18 | 18/25 = 72% |
| Required authz scenarios validated | 12/30 | 40% |
| Semgrep raw findings | 150 | Native count |
| CodeQL raw findings | 120 | Native count |
| ZAP raw alerts | 50 | Native count |
| **Raw total** | **320** | Chưa dedupe |
| Reviewed duplicate instances | 60 | Overlap đã xác minh |
| **Canonical cases** | **260** | 320−60 |
| Canonical cases assigned owner | 198 | 198/260 = 76,2% |

T0 là **partial baseline có coverage gaps**, không thể gọi “mọi asset đã được scan”. Đặc biệt CodeQL Kotlin 0/2 và DAST authz 12/30 là nhiệm vụ cần owner.

### 35.3. Phân loại 260 cases sau một vòng triage

| Nhóm | Số cases | Hành động |
|---|---:|---|
| Confirmed true positive | 85 | Fix/mitigate/accepted with approval |
| False positive verified | 70 | Rule tuning + negative fixtures |
| Risk accepted time-bound | 20 | Re-review at expiry |
| Needs investigation | 65 | Assign reviewer and due date |
| Not deployed/not applicable verified | 20 | Evidence and change trigger |
| **Tổng** | **260** | Không đếm duplicates lần nữa |

Không cộng **accepted risk** vào số **fixed verified**. Chúng vẫn là residual risk.

### 35.4. Ba nút thắt được phân công

**Rule noise:** Một custom Semgrep rule báo dynamic URL nhưng không kiểm thực sự network sink. 35 FP cùng rule → AppSec thêm positive/negative tests, chuyển taint/typed pattern nếu phù hợp; monitor-only trước block.

**SAST coverage:** CodeQL Java/Kotlin build mode đang không extract Kotlin. Platform/build owner sửa, kiểm source manifest và parser diagnostics, chụp T1 khi language coverage tăng.

**DAST authz coverage:** ZAP có admin session nhưng thiếu viewer-A→invoice-B1 negative tests. API owner tạo fake tenant fixtures và authz matrix; AppSec kiểm security oracles, không xem admin crawl là đủ.

### 35.5. Sau 60 ngày (số giả)

~~~text
T0:
  canonical open cases = 260
  with primary owner = 198 (76.2%)
  SAST repos fully covered = 4/6
  DAST authz validated = 12/30

T60:
  canonical open cases = 205
  with primary owner = 200 (97.6%)
  fixed verified since T0 = 30
  FP decisions now backed by regression fixtures = 55
  SAST repos fully covered = 6/6
  DAST authz validated = 24/30
~~~

Giảm **260→205** không tự là **55 fixes**. Có thể do reclassification, duplicates, accepted exceptions, newly detected findings hoặc scope drift. Cần reconciliation ledger. Việc 30 fixes được ghi phải có **source/deploy retest evidence**.

### 35.6. Một PR mới có SQL injection

Semgrep và CodeQL cùng báo source→sink ở một Spring handler. AppSec xác nhận root cause, tạo **một canonical ticket** giữ cả tool refs. PR bị chặn bởi rule high-confidence đã duyệt. Developer dùng prepared statement/bound parameter, bổ sung tests, rerun source analysis và integration tests; đóng **FIXED_VERIFIED** sau deploy/version verification.

Legacy findings không liên quan PR vẫn có owner/SLA; một Critical legacy reachable có thể gây release hold riêng theo policy.

### 35.7. Kết quả đẹp vẫn có residual gap

Authz 24/30 nghĩa còn 6 kịch bản chưa validated. Nếu hai kịch bản là cross-tenant export high risk, release có thể vẫn bị policy block dù repo coverage 100%, ownership 97,6% và alerts mới bằng 0.

## 36. Ma trận 48 ca kiểm thử baseline, noise, ownership và CI

Ma trận sau là **test plan cho policy và scanner workflow trong lab**, không phải log đã chạy.

| ID | Tình huống | Expected |
|---|---|---|
| B01 | Repo production ngoài asset inventory | Inventory gap |
| B02 | Archived no-deploy repo có phê duyệt | Approved exclusion |
| B03 | Baseline scan sai SHA | STALE_RESULT |
| B04 | CodeQL Kotlin missing extraction | Language INCOMPLETE |
| B05 | Semgrep skip 50 source files, 0 alerts | COVERAGE_GAP |
| B06 | PR diff scans all changed files | PR-only coverage, not full |
| B07 | T1 thêm ruleset A+B, T0 chỉ A | Newly detected by expanded rules |
| B08 | Rename file đổi native fingerprint | Root cause reconciliation |
| B09 | T0/T1 same source, query suite changed | Controlled rebaseline |
| B10 | ZAP spider chỉ thấy login | AUTH_INCOMPLETE |
| B11 | OpenAPI imported, all requests 401 | Discovered, not exercised |
| B12 | Baseline thiếu scan ID/time/owner | Not auditable |
| N01 | Semgrep/CodeQL cùng SQL sink | Canonical dedupe, retain refs |
| N02 | Two unrelated issues same CWE | Do not merge |
| N03 | FakeCache getForObject flagged as HTTP | FP investigation and fixture |
| N04 | Real SSRF code mitigated by firewall | Mitigated, not automatically FP |
| N05 | Disabled feature has unsafe path | Not reachable with evidence/review trigger |
| N06 | Dynamic string not reaching network | Rule negative fixture |
| N07 | Alert disappears because rule disabled | Detector coverage regression |
| N08 | Header issue repeated across 100 URLs | Consider config-root dedupe |
| N09 | Unreviewed nosemgrep suppresses alert | Governance violation |
| N10 | Dismissed FP changes behavior later | Reopen/re-triage |
| N11 | Risk accepted mislabeled FP | Correct reason and approval |
| N12 | Mass dismiss noisy rule without tests | Governance failure |
| O01 | Vulnerability in shared library | Library owner and consuming teams |
| O02 | CODEOWNERS differs from service owner | Select primary remediation owner |
| O03 | Gateway security header issue | Platform/gateway owner |
| O04 | Tenant invoice BOLA confirmed | API + product authz owner |
| O05 | Security champion self-accepts Critical | Require authorized risk owner |
| O06 | Service ownership changed | Reassign and audit handoff |
| O07 | Ticket unassigned beyond SLA | Escalate routing |
| O08 | Similar alerts across services | Check shared root cause before merge |
| O09 | Dev team never acknowledged | Ownership SLA breach |
| O10 | Accepted risk waiver expired | Re-review/block by policy |
| O11 | PR merged but no security retest | Not FIXED_VERIFIED |
| O12 | New team takes over service | Ownership transition with audit |
| C01 | CI exit 0 when scanner skipped | INCOMPLETE |
| C02 | New confirmed high-risk issue | Selective policy block |
| C03 | Old High outside PR | Legacy process or emergency release hold |
| C04 | Report from previous build | STALE_RESULT |
| C05 | New noisy rule yields 50% FPs | Monitor/tune before block |
| C06 | PR changes rules and expected fixtures | Protected review |
| C07 | ZAP exitStatus 0 but /me 401 | AUTH_INCOMPLETE |
| C08 | DAST active scan hits out-of-scope target | Stop and safety incident |
| C09 | Rule positive fixture missed | RULE_REGRESSION |
| C10 | Ownership KPI improved as denominator shrank | Reconcile denominator |
| C11 | Confirmed Critical during baseline pilot | Emergency handling |
| C12 | Nightly full scan okay, PR scan path empty | PR scope gap |

### 36.1. Trạng thái phiếu test

~~~text
PASS
FAIL_SECURITY_ASSERTION
INCOMPLETE_TOOL
COVERAGE_GAP
FALSE_POSITIVE_VERIFIED
DUPLICATE_CONFIRMED
RISK_ACCEPTED_WITH_EXPIRY
NOT_TESTED
OUT_OF_SCOPE_APPROVED
STALE_EVIDENCE
POLICY_REVIEW_REQUIRED
~~~

Một **NOT_TESTED** không thể tự pass. Một scanner job lỗi không mặc định là vulnerability, nhưng có thể là release blocker theo security policy.

## 37. Hai mươi bốn bài tập áp dụng và hướng giải

### Bài 1 — Bật SAST lần đầu có 200 findings

**Tình huống:** Team muốn đưa toàn bộ findings vào risk-accepted list để PR không bị chặn.

**Hướng giải:** Baseline là snapshot, không phải blanket acceptance. Triage theo risk, xác minh scan coverage, gán owner/SLA; chỉ accept những rủi ro thực có approval/expiry.

### Bài 2 — Baseline thiếu SHA

**Tình huống:** T0 có ngày nhưng không có source commit hoặc build digest.

**Hướng giải:** Tạo manifest có SHA, artifact, scanner versions, query/ruleset, scope và scan health. Không so T0/T1 như thể cùng code khi chưa định danh artifact.

### Bài 3 — Findings tăng sau nâng ruleset

**Tình huống:** T0 100 findings, T1 160, code không đổi, ruleset thêm 20 rules.

**Hướng giải:** Phân loại 60 potentially newly detected do capability, không tự quy thành newly introduced. Rebaseline có version và triage.

### Bài 4 — CodeQL PR không hiện legacy issue

**Tình huống:** PR không có alert nhưng default branch có một High cũ.

**Hướng giải:** PR annotation phụ thuộc diff/scan setup. Legacy issue vẫn ở backlog, có owner/SLA; PR clean không đồng nghĩa repository clean.

### Bài 5 — Semgrep bỏ qua source

**Tình huống:** Scanner trả 0 findings do ignore glob loại src/main.

**Hướng giải:** COVERAGE_GAP/INCOMPLETE, sửa path và rerun. Alert 0 không là PASS.

### Bài 6 — ZAP bị kẹt login

**Tình huống:** Job completed, 0 Medium/High nhưng /me trả 401.

**Hướng giải:** AUTH_INCOMPLETE, kiểm Context/User/auth verification và protected API execution; không dùng làm DAST security baseline.

### Bài 7 — Semgrep và CodeQL báo cùng lỗi

**Tình huống:** Hai alerts cùng source→SQL sink.

**Hướng giải:** Xác minh shared root cause, một canonical ticket giữ hai native refs; không đếm hai fixes nếu chỉ có một remediation.

### Bài 8 — Hai alerts cùng CWE nhưng khác service

**Tình huống:** Hai SQL injections ở service khác nhau.

**Hướng giải:** Không tự dedupe theo CWE. Tách owner/path/impact nếu cần fixes độc lập.

### Bài 9 — Firewall giảm nguy cơ SSRF

**Tình huống:** Source→sink thật nhưng egress rule đang block.

**Hướng giải:** Không mặc định FP; ghi compensating control, residual risk, monitoring và review trigger khi network config đổi.

### Bài 10 — FakeCache bị báo như HTTP client

**Tình huống:** Custom Semgrep rule match một method tên getForObject không network.

**Hướng giải:** Xác minh receiver type, ghi FP có evidence, thêm negative fixture, cải tiến rule và giữ positive controls.

### Bài 11 — Suppression không sửa code

**Tình huống:** Developer thêm nosemgrep cho một SQLi candidate.

**Hướng giải:** Yêu cầu rationale/approval/expiry, xét code fix. Suppression không thể gọi FIXED_VERIFIED.

### Bài 12 — Ticket không owner hai tuần

**Tình huống:** Finding nằm trong AppSec shared queue, không ai nhận.

**Hướng giải:** Routing SLA breach; gán owner theo service catalog và escalate manager, không để AppSec queue giữ trách nhiệm fix vô thời hạn.

### Bài 13 — Shared library đã sửa nhưng consumers chưa cập nhật

**Tình huống:** Maintainer merge fix, ba services vẫn deploy thư viện cũ.

**Hướng giải:** Theo dõi affected versions/consumers, gán action cho mỗi service owner, xác minh deployed artifact mới trước close.

### Bài 14 — Security champion tự chấp nhận Critical

**Tình huống:** Champion approve bỏ một confirmed Critical vì deadline.

**Hướng giải:** Không đủ thẩm quyền trừ khi policy nêu rõ. Chuyển tới risk acceptance owner, AppSec đánh impact và time-bound mitigation.

### Bài 15 — Closed alerts được coi là fixed

**Tình huống:** Dashboard báo 80 alerts closed = 80 vulnerabilities fixed.

**Hướng giải:** Phân biệt fixed, dismissed FP, duplicates, accepted risks. Chỉ fixed_verified khi có code/runtime retest.

### Bài 16 — Rule mới có nhiều false positives

**Tình huống:** Một nhóm rules báo 50% FP trong representative corpus.

**Hướng giải:** Giữ monitor-only, thêm fixtures, refine source/sink; không block PR ngay hoặc tắt cả Semgrep.

### Bài 17 — Findings giảm nhờ tắt language

**Tình huống:** Report giảm 200→50 sau khi bỏ TS khỏi scan.

**Hướng giải:** Đây là detector coverage regression. Khôi phục required languages và ghi scope drift, không gọi security improvement.

### Bài 18 — Legacy High cản mọi PR

**Tình huống:** Một bug tồn tại trước baseline ở module không chạm PR.

**Hướng giải:** New-issue gate cho PR + legacy remediation SLA riêng. Nếu risk khẩn cấp, áp global release hold có quy định và lý do.

### Bài 19 — SLA tốt lên vì dời deadline

**Tình huống:** Owner sửa due dates liên tục.

**Hướng giải:** Ghi detection/confirmation clock bất biến, track original+revised deadline và approval. Không reset SLA vô căn cứ.

### Bài 20 — Owner coverage 100% nhưng owner là email cũ

**Tình huống:** Service đổi team, field owner không null nhưng không ai trả lời.

**Hướng giải:** Kiểm acknowledgment, on-call và service catalog; metric chỉ đếm owner active/confirmed theo policy.

### Bài 21 — Kotlin không được CodeQL extract

**Tình huống:** Project có Kotlin nhưng database chỉ Java.

**Hướng giải:** Fix build/extraction phù hợp version, kiểm files analyzed, rerun; T1 baseline cần ghi language expansion.

### Bài 22 — Accepted risk quá hạn

**Tình huống:** Waiver hết hạn, release mới vẫn muốn dựa vào waiver đó.

**Hướng giải:** Re-review exposure/controls, xin approval mới hoặc sửa lỗi; không auto-extend.

### Bài 23 — OpenAPI imported đầy đủ nhưng auth fail

**Tình huống:** ZAP biết 100% API routes, mọi request 401.

**Hướng giải:** Discovery có thể 100%, authenticated execution = 0. Sửa auth/role fixtures, không tuyên bố DAST complete.

### Bài 24 — Thêm TypeScript sau T0 Java-only

**Tình huống:** T1 có 30 alerts TS mới, backend không đổi.

**Hướng giải:** Phân loại newly detected after expanded scope. Giữ T0, chụp T1 scope version, triage TS cases, không quy toàn bộ cho backend regression.

## 38. Ba mươi câu hỏi tự đánh giá và đáp án

**Câu 1.** Baseline trong DevSecOps gồm những phần nào?

**Đáp án:** Asset/coverage inventory, scan+ruleset configuration, results, triage decisions, owner, versions và evidence.

**Câu 2.** Baseline có đồng nghĩa ignored findings không?

**Đáp án:** Không. Nó là ảnh chụp có trách nhiệm, legacy issues vẫn cần triage, remediation hoặc risk acceptance có thẩm quyền.

**Câu 3.** Vì sao cần SHA và artifact digest?

**Đáp án:** Để so evidence với đúng code/build, tránh dùng report cũ cho release mới.

**Câu 4.** New alert có nghĩa new code vulnerability?

**Đáp án:** Không luôn; có thể do ruleset, language coverage, engine, scanner config hoặc fingerprint drift.

**Câu 5.** CodeQL PR clean có nghĩa default-branch backlog sạch?

**Đáp án:** Không. PR annotations/checks có phạm vi và diff semantics riêng.

**Câu 6.** File coverage lấy mẫu số từ đâu?

**Đáp án:** Source/build inventory độc lập, không chỉ từ files có findings.

**Câu 7.** 0 findings khi scanner parser fail có nghĩa gì?

**Đáp án:** INCOMPLETE/COVERAGE_GAP, không phải no vulnerabilities.

**Câu 8.** DAST import OpenAPI là mức bằng chứng nào?

**Đáp án:** Discovered/imported operations, chưa tự là authenticated execution hay validated security.

**Câu 9.** Vì sao cần role/tenant matrix khi ZAP quét bằng admin?

**Đáp án:** Admin crawl không chứng minh viewer/editor không truy cập trái phép object hoặc function.

**Câu 10.** Một finding có thể được báo bởi cả Semgrep và CodeQL?

**Đáp án:** Có; giữ hai native refs, cân nhắc một canonical case nếu root cause/fix giống nhau.

**Câu 11.** Vì sao không dedupe chỉ theo CWE?

**Đáp án:** CWE là loại weakness; hai root causes khác nhau cùng CWE có thể cần fixes khác.

**Câu 12.** Khác biệt TP và FP?

**Đáp án:** TP là detector chỉ đúng vấn đề; FP là kết luận detector sai trong scope được xác minh.

**Câu 13.** Một issue được WAF mitigated có là FP?

**Đáp án:** Không tự động. Có thể dataflow đúng nhưng exploitability thấp hơn; vẫn cần residual risk review.

**Câu 14.** False negative được tính recall thế nào?

**Đáp án:** TP/(TP+FN) trên labeled fixtures/corpus; không tự suy recall production từ alerts.

**Câu 15.** Dismissed alert có phải fixed?

**Đáp án:** Không. Dismiss là quyết định đóng alert theo lý do; fixed_verified cần sửa và retest.

**Câu 16.** Suppression nào có rủi ro cao nhất?

**Đáp án:** Global rule/category disable hoặc path exclude rộng có thể che findings tương lai.

**Câu 17.** Risk acceptance cần những thành phần nào?

**Đáp án:** Finding/risk rõ, rationale, compensating controls, authorized approver, expiry và review triggers.

**Câu 18.** Ai là primary remediation owner?

**Đáp án:** Team có quyền sửa code/config của asset, xác định theo service catalog; AppSec hỗ trợ triage.

**Câu 19.** Security champion được tự accept mọi rủi ro?

**Đáp án:** Không. Quyền chấp nhận rủi ro do governance xác định.

**Câu 20.** Một service có CODEOWNERS thì DAST owner luôn là họ?

**Đáp án:** Không chắc; runtime issue có thể ở gateway, IAM, CDN hoặc shared library.

**Câu 21.** SLA triage và SLA remediation khác nhau?

**Đáp án:** Triage là phân loại/gán owner; remediation là sửa/mitigate và xác minh hoàn tất.

**Câu 22.** Dời due date có reset tuổi finding?

**Đáp án:** Không tự. Phải giữ detection/confirmation timestamps và audit approval.

**Câu 23.** Vì sao nên bắt đầu monitor/comment?

**Đáp án:** Có thời gian đo FP/coverage, tune rules và tạo developer trust trước selective blocking.

**Câu 24.** New issue blocking policy nên chọn gì?

**Đáp án:** High-confidence/high-risk issues có remediation rõ, được risk/AppSec duyệt và có exception process.

**Câu 25.** CI exit 0 có đủ để PASS?

**Đáp án:** Không. Cần scanner health, file/operation coverage, correct SHA và security oracles.

**Câu 26.** ZAP exitStatus kiểm được auth/role coverage không?

**Đáp án:** Không tự. Nó quyết định exit theo plan/alert thresholds; phải thêm external identity/coverage gate.

**Câu 27.** Vì sao không tắt rule vì một FP?

**Đáp án:** Có thể che các TPs. Nên thêm fixture, tune source/sink hoặc dùng scoped exception có review.

**Câu 28.** Khi nào rebaseline?

**Đáp án:** Khi asset inventory, ruleset/engine, language, scan mode, API/roles hoặc fingerprint conventions thay đáng kể.

**Câu 29.** Tại sao không xóa T0 khi có T1?

**Đáp án:** Cần đối chiếu trend, ownership/triage decisions và giải thích phạm vi mới–cũ cho audit.

**Câu 30.** Thành công adoption nên đo thế nào?

**Đáp án:** Coverage có evidence, precise findings, fast triage/fixes, ownership/SLA, low noise, managed exceptions, stable CI và ít vấn đề mới có thể chặn trước merge.

## 39. Checklist vận hành baseline, xử lý nhiễu và ownership

Checklist dùng ở workshop/onboarding/security review. Mỗi ô chỉ được đánh dấu khi có evidence; “chưa áp dụng” phải được owner duyệt, không tự tính là PASS.

### A. Asset và scope

- [ ] Có danh mục repository/module/service/endpoint cần quét.
- [ ] Production, archived, vendor, generated và test code được phân loại.
- [ ] Có owner cho mỗi service và critical module.
- [ ] Asset criticality/data sensitivity được business owner xác nhận.
- [ ] Source languages và framework versions được kiểm kê.
- [ ] Có required scanner controls theo asset type.
- [ ] DAST chỉ có targets/identities được phê duyệt.
- [ ] Có API route–method inventory độc lập với crawler.
- [ ] Có role–tenant–object–state matrix cho business-sensitive flows.
- [ ] Out-of-scope và destructive exclusions có approval và alternative controls.
- [ ] Không loại repo hoặc endpoint chưa kiểm chỉ để tăng coverage.
- [ ] Submodules, IaC, CI scripts và shared libs có người phụ trách.
- [ ] Có inventory version, change log và review schedule.

### B. Baseline T0 và scan health

- [ ] T0 ghi source SHA/branch và tree/digest.
- [ ] Target build/container digest đồng bộ với code.
- [ ] Semgrep version/edition/rule pack hash được ghi.
- [ ] CodeQL setup/build mode/query suite/lang database được ghi.
- [ ] ZAP version/add-ons/Automation plan hash được ghi.
- [ ] Source file/LOC manifest độc lập đã được chụp.
- [ ] Scanner parse/extract logs được kiểm, có skipped/unsupported counts.
- [ ] Required SAST rule positive controls đạt.
- [ ] DAST auth /me smoke cho đúng role/tenant đạt.
- [ ] DAST crawl/import, authenticated execution và validated scenarios tách biệt.
- [ ] ZAP không bị login-only loop hoặc 401/415 hàng loạt.
- [ ] Run errors/timeouts/report failures không bị silent.
- [ ] Reports có scan ID, timestamp, tool config và retained evidence.
- [ ] Report access kiểm PII/credentials/secrets.
- [ ] Có trạng thái VALID/PARTIAL/INCOMPLETE cho baseline.
- [ ] T0 reports và triage decisions được lưu immutable/auditable.
- [ ] Không coi 0 findings là bằng chứng scanner cover toàn assets.
- [ ] Có asset/coverage gap ledger với owner/due date.

### C. Finding normalization và deduplication

- [ ] Mỗi finding có tool native refs và canonical tracking ID.
- [ ] Có rule ID/CWE, source/sink hoặc HTTP method/route.
- [ ] Source location/fingerprint được version hóa.
- [ ] Dedupe theo root cause, không chỉ CWE/severity/line.
- [ ] Findings cross-tool trùng nhau vẫn giữ provenance.
- [ ] Shared-library issues có affected consumers.
- [ ] Không auto-close vì scanner run sau bỏ finding khi scan incomplete.
- [ ] Có mapping khi path rename/refactor làm drift fingerprint.
- [ ] New/reappeared/existing được phân biệt.
- [ ] Newly detected vì rules/scope mới khác newly introduced code.
- [ ] Một case nhiều impacts không bị gộp mất tình trạng bảo mật.
- [ ] Có reviewer xác minh các semantic match không rõ.
- [ ] Raw alerts và canonical cases được báo riêng.

### D. Triage và xử lý nhiễu

- [ ] Có định nghĩa TP, FP, duplicate, needs investigation, accepted risk.
- [ ] Evidence FP đủ để reviewer kiểm lại detector assumptions.
- [ ] FP phổ biến có negative fixtures/regression tests.
- [ ] High-confidence positive fixtures không bị mất sau rule tuning.
- [ ] Mitigated-externally không bị lạm dụng như false positive.
- [ ] Not-reachable có deployment/feature evidence và review trigger.
- [ ] Scan incomplete không được ghi thành not-applicable.
- [ ] Findings ngoài scope có policy owner/approval.
- [ ] Suppressions có lý do, owner, scope hẹp, expiry.
- [ ] GitHub dismissed alerts được tách fixed vs risk-accepted.
- [ ] Semgrep ignored triage reason không bị coi là code fix.
- [ ] Không mass-dismiss chỉ vì số alerts nhiều.
- [ ] Trạng thái needs investigation có SLA và reviewer.
- [ ] Rủi ro thật cao được escalate trước khi hết vòng pilot.
- [ ] Những false negatives có ground truth được ghi detector gap.
- [ ] Precision trên labeled fixtures không bị suy thành production recall.

### E. Ownership, SLA và exceptions

- [ ] Service catalog map repo/module/API operation tới owner.
- [ ] CODEOWNERS được xem như tín hiệu, không là nguồn duy nhất.
- [ ] Mỗi canonical open case có primary remediation owner.
- [ ] Có AppSec triage reviewer và risk owner tách biệt khi cần.
- [ ] Có rõ security champion và escalation contact.
- [ ] Shared library issue giao đúng maintainer và consumers.
- [ ] Gateway/IAM/config issues có platform owner tương ứng.
- [ ] Owner đã acknowledge ticket, không chỉ field tồn tại.
- [ ] Unassigned queue có routing SLA.
- [ ] Triage và remediation SLA tách biệt.
- [ ] SLA detection/confirmation clock không bị reset tùy tiện.
- [ ] Critical reachable issues theo emergency process.
- [ ] Waiver yêu cầu owner, rationale, compensating controls, expiry.
- [ ] Accepted-risk không bị tính là fixed.
- [ ] Expired waivers được cảnh báo và review trước release.
- [ ] Owner nghỉ hoặc chuyển team có handoff audit trail.
- [ ] Aged backlog/overdue được review theo lịch.
- [ ] Kế hoạch fix gắn với sprint/PR và deploy verification.
- [ ] Ticket có acceptance tests và restricted evidence refs.

### F. CI/CD và adoption

- [ ] Giai đoạn observe/comment/block có tiêu chí chuyển rõ.
- [ ] PR policy phân biệt new vs legacy findings.
- [ ] Scanner errors/skip không bị continue-on-error che.
- [ ] Required scanner configuration được bảo vệ bởi reviewers.
- [ ] Source SHA, ruleset and scan scope khớp baseline comparison.
- [ ] Rule/test fixtures được chạy sau ruleset update.
- [ ] PR annotations cung cấp actionable fix guidance.
- [ ] Developer có cách phản hồi FP và request risk acceptance.
- [ ] High-confidence gates được pilot trên representative repos.
- [ ] Rollback một noisy rule có approval, không tắt toàn bộ scanning.
- [ ] ZAP active scan chỉ chạy scope/rate/mode được phê duyệt.
- [ ] ZAP exitStatus được bổ sung auth/coverage external gates.
- [ ] Scan artifacts có ACL, redaction, retention.
- [ ] PR fork/untrusted jobs không nhận privileged secrets.
- [ ] Nightly full scans không bị nhầm với PR diff scans.
- [ ] Release sign-off có review high-risk gaps và expired waivers.
- [ ] Lộ trình 30/60/90 ngày có owner/exit criteria.
- [ ] Onboarding service mới có packet và identity/route inventory.
- [ ] Dashboard cho xem raw alerts, canonical cases, coverage, owner.
- [ ] Báo cáo khác biệt T0/T1 giải thích rule/engine/scope drift.
- [ ] Rebaseline không xóa lịch sử accepted risks hoặc ticket cũ.
- [ ] Có retrospective về developer friction và triage capacity.
- [ ] Không coi số alerts giảm là KPI duy nhất.

### G. Bằng chứng đóng một issue

- [ ] Code/config remediation đã merge đúng branch.
- [ ] Artifact deploy chứa fix, không chỉ PR đóng.
- [ ] Scanner retest đúng SHA, rule/engine tương ứng.
- [ ] Regression test kiểm expected security property.
- [ ] Authorization issue kiểm role/tenant/owner và side effects.
- [ ] False-positive dismissal có reviewer evidence.
- [ ] Duplicate issue link canonical root cause ticket.
- [ ] Risk acceptance có expiry, không gắn Fixed.
- [ ] Finding bị reopen khi behavior mới tái xuất hiện.
- [ ] Affected shared-library consumer versions được cập nhật.
- [ ] Reviewer sign-off và closed timestamp có audit trail.

## 40. Tiêu chí đánh giá bài học theo thang 100 điểm

Đây là **rubric thực hành đề xuất**; tổ chức điều chỉnh theo thực tế, không phải chuẩn bắt buộc của công cụ.

| Thành phần | Điểm | Điều cần có |
|---|---:|---|
| Asset inventory & baseline design | 20 | SHA/build/tool config, scope, evidence |
| Triage/noise accuracy | 20 | TP/FP/duplicate/accepted/incomplete đúng |
| Ownership/RACI/SLA | 20 | Primary owner, approver, escalation, expiry |
| CI staged rollout & gates | 20 | Observe→block, fail-closed, PR vs legacy |
| Metrics/rebaseline/reporting | 10 | Numerators/denominators, drift reconciliation |
| Safety and handoff | 10 | Authorized scope, no secrets, templates |
| **Tổng** | **100** | Evidence trên lab, không bịa scan results |

### 40.1. Tiêu chí chi tiết

**Baseline (20):** 5 điểm asset catalog/owner, 5 điểm scan/tool health, 5 điểm T0 manifest versioned, 5 điểm expected gaps/exclusions.

**Triage (20):** 5 điểm phân biệt TP/FP, 5 điểm duplicate provenance, 5 điểm accepted risk/suppression đúng, 5 điểm one rule regression fixture.

**Ownership (20):** 5 điểm mapping service/module, 5 điểm RACI, 5 điểm SLA/escalation, 5 điểm exception expiry/handoff.

**CI (20):** 5 điểm observe/comment/block roadmap, 5 điểm new/old separation, 5 điểm failure=INCOMPLETE, 5 điểm coverage/auth safety gates.

**Metrics (10):** 5 điểm đo mẫu số, 5 điểm T0→T1 change record.

**Safety (10):** 5 điểm scope/dummy data/secret handling, 5 điểm report evidence/limitations.

### 40.2. Mức hoàn thành gợi ý

| Mức | Điểm | Nhận xét |
|---|---:|---|
| Cần bổ sung | Dưới 60 | Thiếu baseline/evidence hoặc owner |
| Đạt | 60–74 | Có T0 và quy trình triage cơ bản |
| Tốt | 75–89 | Gắn SLA/CI gates và có feedback loop |
| Rất tốt | 90–100 | Risk governance + coverage + rebaseline vững |

### 40.3. Các vi phạm làm bài không đạt dù điểm cao

- Làm giả scanner results hoặc đóng trạng thái fixed khi chưa có verification.
- Quét target/IdP/network không được chủ hệ thống cho phép.
- Đưa production secrets/PII vào báo cáo công khai.
- Ghi legacy findings được chấp nhận mặc định mà không có risk owner.
- Tắt required security controls để làm đẹp số alerts, không có approval.
- Đưa scan incomplete/DAST login-only thành release PASS.
- Không gắn owner cho findings quan trọng sau escalation.

**Rubric đo cách vận hành, không thay kết luận chuyên môn của AppSec/risk owner** về một lỗ hổng thực tế.

## 41. Mẫu báo cáo bàn giao: baseline, noise, ownership và kế hoạch 90 ngày

Bản mẫu dưới đây dành cho một service giả. Nó **không phải output của Semgrep, CodeQL hoặc ZAP**; cần điền kết quả thực sau khi các phép kiểm được chủ hệ thống cho phép chạy. Những giá trị **NOT_EXECUTED** và **UNKNOWN** là chủ đích để tránh giả tạo một scanner PASS.

~~~yaml
# Internal DEVSECOPS adoption assessment template.
assessment:
  id: "DEVSECOPS-ADOPTION-BILLING-DEMO"
  date: "2026-12-07"
  chapter: "Lộ trình áp dụng"
  lesson: "Thiết lập baseline, xử lý nhiễu và xác định chủ sở hữu"
  serviceName: "DEVSECOPS_SAST_DAST"
  objective: "SAST/DAST signal, triage and ownership before CI block"
  preparedBy: "security-program-team"
  status: "INCOMPLETE_UNTIL_REAL_SCANS"

scope:
  repository: "demo-org/billing-api"
  sourceSha: "RECORD_ACTUAL_SHA"
  sourceTreeDigest: "RECORD_ACTUAL_TREE"
  buildDigest: "RECORD_ACTUAL_BUILD"
  stagingTarget: "https://billing-staging.example.test"
  authorizedScanScopeRef: "restricted://authorization/demo"
  inventoryVersion: "assets-v3"
  apiInventoryVersion: "api-v2"
  authzMatrixVersion: "roles-v3"
  testData: "SYNTHETIC_TENANT_A_B"

ownership:
  businessOwner: "billing-product"
  engineeringOwner: "billing-team"
  primaryTriageOwner: "appsec"
  platformScannerOwner: "platform"
  securityChampion: "billing-champion"
  riskAcceptanceOwner: "authorized-risk-owner"
  escalationGroup: "billing-oncall"
  acknowledged: false

baseline:
  id: "T0-BILLING-DEMO"
  snapshotStatus: "NOT_EXECUTED"
  scanConfigHash: "RECORD"
  rulePolicyVersion: "security-policy-v2"
  sourceEligibleFileCount: "RECORD"
  sourceFullyAnalyzedCount: "RECORD"
  requiredLanguageGroups: [java, yaml]
  scannerHealth: "NOT_VERIFIED"
  evidenceRef: "restricted://baseline/T0"

scanners:
  semgrep:
    version: "RECORD"
    edition: "RECORD"
    rulesetHash: "RECORD"
    scanStatus: "NOT_EXECUTED"
    reportRef: "restricted://sast/semgrep"
  codeql:
    version: "RECORD"
    buildMode: "RECORD"
    querySuite: "RECORD"
    requiredDatabaseLanguages: [java]
    extractionStatus: "NOT_EXECUTED"
    reportRef: "restricted://sast/codeql"
  zap:
    version: "RECORD"
    automationPlanHash: "RECORD"
    scanMode: "PASSIVE_FIRST"
    authSmokeStatus: "NOT_EXECUTED"
    testUser: "viewer-A"
    operationsInScope: "RECORD"
    authenticatedExercised: "RECORD"
    authzScenariosValidated: "RECORD"
    activeScanApproval: false
    reportRef: "restricted://dast/zap"

findings:
  rawScannerAlerts: "RECORD"
  reviewedDuplicates: "RECORD"
  canonicalCases: "RECORD"
  confirmedTruePositive: "RECORD"
  falsePositiveVerified: "RECORD"
  acceptedRiskWithExpiry: "RECORD"
  needsInvestigation: "RECORD"
  fixedVerified: "RECORD"
  reopened: "RECORD"
  unassigned: "RECORD"
  overdueConfirmedHighCritical: "RECORD"

qualityGates:
  currentStage: "OBSERVE"
  policyVersion: "policy-v2"
  newHighConfidenceBlockingEnabled: false
  scannerHealthGate: "NOT_EXECUTED"
  coverageGate: "NOT_EXECUTED"
  authzGate: "NOT_EXECUTED"
  exceptionGate: "NOT_EXECUTED"
  releaseVerdict: "INCOMPLETE"

roadmap:
  day30:
    - "Approve asset scope and ownership RACI"
    - "Capture valid T0 and triage initial priority"
    - "Identify top noisy rules and coverage gaps"
  day60:
    - "Pilot PR comments and selected blocking rules"
    - "Reduce false positives with regression fixtures"
    - "Assign backlog and fix confirmed High"
  day90:
    - "Expand to additional services"
    - "Track SLA/exception expiry and rebaseline"
    - "Audit gates, scanner health and risk trend"

exceptions:
  policy: "Approval, rationale, scope, expiry, re-review required"
  activeExceptions: "RECORD_LIST"
  expiredExceptions: "RECORD_LIST"

handoff:
  nextOwner: "service-owner"
  appSecReviewer: "RECORD"
  requiredEvidence:
    - "Source and route inventory"
    - "Scanner versions, report and diagnostics"
    - "Canonical triage ledger and FP fixtures"
    - "Owner/SLA and risk exception register"
    - "CI gate test results and rebaseline log"
  reviewDate: "YYYY-MM-DD"
  conclusion: "Do not claim security pass without valid scope and scan evidence"
~~~

### 41.1. Mẫu một finding quyết định risk

~~~yaml
riskDecision:
  canonicalCaseId: "SEC-2026-0017"
  affectedAsset: "billing-api"
  nativeToolReferences: ["SEMGREP-DEMO-41", "CODEQL-DEMO-5"]
  description: "Untrusted input reaches raw SQL construction"
  technicalSeverity: HIGH
  businessImpact: "Sensitive tenant data"
  classification: TRUE_POSITIVE_CONFIRMED
  evidence: "restricted://triage/SEC-2026-0017"
  remediationOwner: "billing-team"
  appSecReviewer: "appsec"
  riskAcceptanceOwner: "authorized-risk-owner"
  action: "FIX"
  mitigatingControls: []
  acceptanceExpires: null
  fixCommitSha: "NOT_YET_AVAILABLE"
  verification: "NOT_EXECUTED"
  dueDate: "YYYY-MM-DD"
~~~

### 41.2. Mẫu dashboard tuần

~~~text
Week ending: YYYY-MM-DD
Asset scope revision: assets-v3
Scanner policy revision: policy-v2
Full-scan coverage: X/Y repos and X/Y files
DAST authorized execution: X/Y route-method operations
Authz validations: X/Y required scenarios
Scanner incomplete runs: N
New confirmed critical/high: N
Existing confirmed unresolved: N
Unassigned canonical cases: N
Triage SLA met: X/Y
Remediation SLA met: X/Y
False-positive confirmations: N (with fixtures)
Risk accepted active / expired: N / N
Ruleset/denominator changes: describe
Top 3 owner actions: list
Security decision: PASS / FAIL / REVIEW / INCOMPLETE / COVERAGE_GAP
~~~

### 41.3. Checklist bàn giao cho Prime/team leader

Bài học này chỉ tạo **nội dung kiến thức**. Khi người học triển khai thực tế, báo cáo nghiệm thu cần:

1. Chỉ rõ tất cả **assets và quyền scan**.
2. Xuất baseline đủ **SHA/target/ruleset/versions**.
3. Ghi scanner health, source/API coverage và known gaps.
4. Đối chiếu raw findings → canonical cases.
5. Ghi rõ TP/FP/duplicate/mitigated/accepted/unknown.
6. Gắn **primary engineering owner**, AppSec reviewer và risk acceptor.
7. Áp **SLA và expiry** với accepted risks.
8. Chạy **rule fixtures** và remediation regression tests.
9. Kiểm PR gates, scanner failure, stale reports.
10. Có **T0→T1** rebaseline/denominator change log.
11. Chỉ chuyển **blocking policy** khi reviewer/risk owner duyệt.
12. Không quảng bá “0 alerts = an toàn” hoặc “baseline = mọi issue cũ bỏ qua”.

## 42. Tài liệu tham khảo chính thức và hướng đọc tiếp

Những liên kết dưới đây dùng để đối chiếu **khái niệm, tính năng và API/CLI theo phiên bản thực tế**. Bài không sao chép nguyên văn hoặc giả định một tổ chức đã áp dụng các thresholds minh họa.

### Chu trình quản lý và rủi ro

- [OWASP — Vulnerability Management Guide](https://owasp.org/projects/vulnerability-management-guide) — chuẩn bị, nhận diện, báo cáo, remediation và chu trình quản lý vulnerability lặp lại.
- [OWASP — Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) — impact, likelihood và các đầu vào đánh giá risk.
- [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu kiểm bảo mật làm cơ sở tạo test oracles.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — test scope, authn/authz và bằng chứng.
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — BOLA/BFLA và API-specific risks.

### Semgrep: quét, kiểm rule, điều chỉnh nhiễu

- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rule workflows, deployment và product scope.
- [Semgrep — Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules/) — positive/negative fixtures cho custom detection.
- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — source, propagation, sink, sanitizer và modeling.
- [Semgrep — CI scanning](https://semgrep.dev/docs/deployment/core-deployment) — CI setup theo edition và workflow.
- [Semgrep — Preventing Vulnerable Code From Merging Without Blocking Developers](https://semgrep.dev/blog/2026/preventing-vulnerable-code-from-merging-without-blocking-developers/) — lộ trình observe/comment/selective block có cân nhắc noise.
- [Semgrep — Product Updates](https://semgrep.dev/products/product-updates/) — tham chiếu version cụ thể cho workflow triage và features.

### CodeQL/GitHub: alerts và trạng thái xử lý

- [GitHub — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) — alert details, severity và PR scope.
- [GitHub — Resolving code scanning alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) — fixed vs dismissed, reasons và reopen.
- [GitHub — Triaging code scanning alerts in pull requests](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/triage-alerts-in-pull-requests) — PR checks và triage.
- [GitHub — Code scanning setup types](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types) — default vs advanced setup.
- [GitHub — Configuring code scanning](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning) — setup và language selection.
- [CodeQL Documentation](https://codeql.github.com/docs/) — database extraction, queries, custom test models.
- [GitHub — About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) — CODEOWNERS review mapping, khác với service/risk ownership.

### ZAP: scan mode và automation gates

- [ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — plan jobs, error/warning exit behavior.
- [ZAP — exitStatus Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) — quyết định exit theo alert risk levels.
- [ZAP — Authentication](https://www.zaproxy.org/docs/authentication/) — phương thức cấu hình authenticated scans.
- [ZAP — Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — Context/User/verification.
- [ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — logged-in/out indicators.
- [ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — API discovery và import.
- [ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — API-oriented workflow trong phạm vi được phép.
- [ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — baseline/passive workflow, không đồng nghĩa toàn chương trình risk baseline.

### Gợi ý đọc theo vai trò

- **Developer:** Semgrep rule tests, CodeQL PR alerts, các trường hợp FP và remediation examples.
- **AppSec:** OWASP VMG/risk methods, tool-specific triage/dismissals, source/sink evidence, detector regression.
- **DevOps/Platform:** Scanner health, CI permissions, build extraction, ZAP AF/auth coverage, fail-closed gates.
- **Service/API owner:** Inventory, BOLA role matrix, ticket remediation, release impact.
- **Risk owner:** Confirmed risks, compensating controls, time-bound acceptance, SLA/escalation và exception re-review.

**Kết luận:** Đưa Semgrep, CodeQL và ZAP vào CI/CD chỉ là bước đầu. Một chương trình **DEVSECOPS_SAST_DAST** hiệu quả cần **baseline có thể tái lập, mẫu số coverage độc lập, phân loại nhiễu dựa bằng chứng, finding lifecycle rõ, owner chịu trách nhiệm, SLA/waiver có hạn và gate được triển khai theo giai đoạn**. Những tín hiệu tăng hoặc giảm của scanner chỉ có ý nghĩa khi biết **scan đã kiểm gì, bằng phiên bản nào, trên commit/build nào, ai đã xác minh và ai sẽ sửa**. Hãy coi baseline là **điểm khởi đầu để giảm rủi ro có hệ thống**, không là danh sách bỏ qua các vấn đề tồn tại.

### 36.2. Phiếu từng ca

~~~yaml
# Internal test record, not native scanner result.
caseId: N03
scenario: "FakeCache method wrongly flagged by HTTP sink rule"
expected: "Investigate type, classify FP if no network"
actual: NOT_RUN
status: NOT_TESTED
ruleVersion: RECORD
evidence: "restricted://lab/N03"
owner: appsec
reviewDate: "YYYY-MM-DD"
~~~
