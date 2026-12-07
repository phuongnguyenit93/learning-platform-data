# Nêu rõ giới hạn đo lường và phần rủi ro chưa có bằng chứng

Một dashboard DevSecOps ghi “**0 lỗ hổng nghiêm trọng**”, “**100% kiểm tra đã hoàn tất**” và “**Quality Gate: PASS**”. Những con số đó có thể phản ánh một quá trình bảo mật có kiểm soát, nhưng cũng có thể được tạo ra khi CodeQL bỏ sót module Java, Semgrep không tải được một tập rule, ZAP chỉ thấy trang đăng nhập, hoặc reviewer chưa xác minh bất kỳ cảnh báo nào. Không có thông tin về **phạm vi, mẫu số, điều kiện đo và chứng cứ**, ta không thể phân biệt các tình huống ấy.

Ví dụ, một ứng dụng có 40 API operations quan trọng, nhưng DAST chỉ truy cập được 12 operations ở vai trò anonymous. Trong 12 operations đã kiểm, scanner không ghi nhận alert. Câu đúng là **“không phát hiện cảnh báo thuộc các checks đã chạy trên 12 operations được quan sát, trong điều kiện đã ghi nhận”**. Câu **“ứng dụng có 0 lỗ hổng”** không có cơ sở, nhất là khi 28 operations còn lại chứa thanh toán, phân quyền tenant và chức năng thay đổi mật khẩu.

Bài **“Nêu rõ giới hạn đo lường và phần rủi ro chưa có bằng chứng”** thuộc chương **Đo lường hiệu quả** của module **DEVSECOPS_SAST_DAST**. Nội dung gắn với mục tiêu phân biệt **SAST** và **DAST**, kiểm chứng lỗ hổng bằng **Semgrep, CodeQL, OWASP ZAP**, xử lý cảnh báo sai và sử dụng kết quả một cách trung thực trong **CI/CD**.

Mục tiêu của bài không phải làm một dashboard thật nhiều màu hay bắt buộc mọi dự án có cùng một KPI. Mục tiêu là tạo được **khả năng truy xuất từ kết luận → metric → mẫu số → phép thử → bằng chứng → phạm vi và phần chưa biết** để developer, AppSec, QA, service owner và người phê duyệt release đều hiểu một báo cáo thực sự nói gì.

**Sau bài học, bạn có thể:**

1. Phân biệt **không phát hiện, chưa kiểm, kiểm không thành công, chưa đủ bằng chứng, xác nhận an toàn trong phạm vi hẹp** và **rủi ro đã được chấp nhận**.
2. Viết **measurement contract** cho KPI gồm câu hỏi, đối tượng, mẫu số, phương pháp thu thập, ngoại lệ và quy tắc diễn giải.
3. Đo coverage SAST theo **module/file/language/rule/query/source–sink**, không chỉ đếm số repository được bật scanner.
4. Đo coverage DAST theo **method + route template + actor + object + workflow state**, không chỉ số URL.
5. Phân biệt **scan health, detection signal, verified finding và risk outcome**.
6. Tính các chỉ số review, triage, remediation, SLA và false positives mà không dùng mẫu số sai.
7. Giải thích vì sao **precision/recall thực tế** khó suy trực tiếp từ findings chưa gán nhãn và test coverage chưa rõ.
8. Tạo **evidence gap register** để theo dõi vùng chưa có chứng cứ, owner, deadline và test bù.
9. Viết báo cáo có phạm vi kết luận, uncertainty, freshness, accepted risk và residual unknowns.
10. Thiết kế CI/CD quality gates có thể phân biệt **PASS_WITHIN_SCOPE, BLOCK_SECURITY, REVIEW_REQUIRED, SCAN_INCOMPLETE và EVIDENCE_GAP**.
11. Phân tích các tình huống “0 alert nhưng sai”, “100% đã review nhưng chưa fixed” và “dashboard cải thiện nhờ thay detector”.
12. Sử dụng ví dụ, case study, bài thực hành và checklist để kiểm toán một báo cáo SAST/DAST.

> **Lưu ý an toàn:** Bài chỉ dùng project, endpoints, tài khoản, số liệu và findings **giả lập**. Không gửi active DAST đến tài sản ngoài quyền; không tạo request thay đổi trạng thái hoặc đọc dữ liệu người dùng thật chỉ để đạt KPI. Báo cáo security phải giảm dữ liệu nhạy cảm; raw request/response, codeflow có secrets, session cookies và test credentials được giữ trong nơi có quyền phù hợp.

## 1. Kết quả đo khác kết luận về tính an toàn

Một hệ thống kiểm soát có thể đưa ra bốn loại thông tin:

| Loại thông tin | Ví dụ | Điều nó có thể chứng minh |
|---|---|---|
| **Execution fact** | CodeQL job exit 0; ZAP passive queue drained | Một bước kỹ thuật đã chạy theo điều kiện được ghi |
| **Coverage fact** | 18/20 required source modules được phân tích | Phạm vi quan sát đạt đến đâu |
| **Detection fact** | 7 alerts thuộc 4 rule IDs | Detector tạo những tín hiệu gì trên phần đã xem |
| **Verification fact** | 2 confirmed, 3 false positive, 2 pending | Con người/test oracle xác minh được gì |
| **Risk decision** | 1 confirmed critical được fix, 1 accepted risk còn hạn | Tổ chức xử lý rủi ro ra sao |
| **Unknown statement** | Chưa kiểm 2 tenant-scoped mutations | Có vùng quan trọng chưa đủ chứng cứ |

Không có bước nào tự suy ra bước sau. **“Scanner chạy thành công” ≠ “coverage đầy đủ” ≠ “không có alerts” ≠ “không có lỗ hổng” ≠ “được chấp thuận triển khai”.**

### Nguyên tắc diễn đạt theo mệnh đề kiểm chứng được

**Kém:** “Không có SQL injection.”

**Tốt hơn:** “Trong commit X, CodeQL suite P đã phân tích các module Java A/B/C; không ghi nhận alert SQL injection từ suite này. Module D chưa extraction đủ nên chưa có căn cứ kết luận cho D.”

**Kém:** “DAST an toàn 100%.”

**Tốt hơn:** “Trên staging digest Y, ZAP Baseline đã quan sát 24/30 operations thuộc inventory, passive rules hoàn tất trên các thông điệp thu được; 6 operations cần authenticated workflow chưa được kiểm.”

**Kém:** “Mọi cảnh báo đã được review, vậy không còn rủi ro.”

**Tốt hơn:** “100% issues trong backlog được gán trạng thái review; vẫn có hai confirmed findings chưa sửa và một exception chờ hết hạn.”

## 2. Sáu trạng thái tri thức: đừng gom vào một ô màu xanh

Trước khi tính KPI, nên thống nhất **ý nghĩa trạng thái** của phép kiểm, **không chỉ trạng thái của finding**.

| Trạng thái nội bộ minh họa | Nghĩa chính xác | Có thể kết luận gì? |
|---|---|---|
| `NOT_TESTED` | Chưa có phép kiểm trong phạm vi này | **Không có evidence**; không gọi Safe |
| `TEST_BLOCKED` | Đã dự định kiểm nhưng thiếu quyền, fixture, auth hoặc môi trường | Có blocker, không có kết luận bảo mật |
| `SCAN_FAILED` | Tool/job lỗi, kết quả không hợp lệ | Không dùng output rỗng làm bằng chứng |
| `SCAN_INCOMPLETE` | Tool chạy một phần nhưng thiếu nguồn/route/rule/identity bắt buộc | Chỉ kết luận ở phần thật sự quan sát |
| `INCONCLUSIVE` | Có quan sát nhưng không đủ phân biệt các giả thuyết | Cần test/source/context bổ sung |
| `NO_FINDING_WITHIN_SCOPE` | Phép kiểm hoàn tất ở phạm vi nêu rõ, không phát hiện theo detector | **Không phát hiện**, không phải chứng minh không có lỗ hổng |
| `CONFIRMED_ISSUE` | Có evidence vi phạm invariant trong điều kiện kiểm | Tạo/duy trì remediation hoặc risk handling |
| `SAFE_FOR_TESTED_INVARIANT` | Phép thử và kiểm soát chứng minh invariant cụ thể được giữ | Giới hạn theo route, actor, state, artifact, test |
| `ACCEPTED_RISK` | Rủi ro thật được cấp có thẩm quyền chấp thuận có thời hạn | Không phải Safe hoặc Fixed |
| `FIXED_VERIFIED` | Code/config sửa và hồi quy được xác minh trên artifact mới | Có thể đóng finding trong scope test |

Các mã trong bảng là **schema của bài học**, không phải status chuẩn mà Semgrep, CodeQL hoặc ZAP bắt buộc cung cấp. Mỗi đội cần mapping theo quy trình và giữ nhãn gốc của công cụ.

### Lỗ hổng trong cách báo “0”

```text
Case A: scanner trả 0 issues, chạy đủ checks và routes đã xác minh
  → NO_FINDING_WITHIN_SCOPE

Case B: scanner trả 0 issues vì không mở được browser
  → SCAN_FAILED

Case C: scanner trả 0 issues vì authenticated requests đều 401
  → SCAN_INCOMPLETE / AUTH_FAILURE

Case D: scanner trả 0 issues vì SQLi query bị disable
  → RULE_COVERAGE_GAP

Case E: scan có XSS alert nhưng chưa kiểm source/DOM context
  → DETECTED_UNVERIFIED, không tự CONFIRMED

Không case nào tự chứng minh toàn bộ ứng dụng "không có lỗ hổng".
```

## 3. Residual risk khác unmeasured risk thế nào?

Hai khái niệm dễ bị trộn lẫn:

- **Rủi ro còn lại (residual risk):** phần rủi ro tồn tại **sau khi đã nhận diện và tính đến các biện pháp kiểm soát**, trong một threat model và phạm vi nhất định.
- **Rủi ro chưa đo/chưa có bằng chứng (unmeasured/unknown risk):** phần bề mặt hoặc giả thuyết **chưa đủ quan sát, chưa kiểm hoặc chưa định lượng được**.

Một khoản **accepted residual risk** cần có một quyết định của người có quyền với căn cứ phù hợp; vùng **unmeasured** thường phải được đưa vào kế hoạch kiểm thử, chứ không tự chuyển thành “risk low”.

### Ví dụ

Ứng dụng có endpoint `POST /api/orders/{id}/approve` chỉ dành cho support. DAST staging chưa có tài khoản support nên **không kiểm phân quyền endpoint này**.

- Điều đúng: “Authorization invariant của operation này chưa có evidence.”
- Điều chưa thể nói: “Vì không có alert nên residual authorization risk là thấp.”
- Việc cần làm: tạo test identity support/tenant, kiểm ALLOW/DENY/side effects; nếu còn hạn chế, ghi owner và thời hạn.

**Không có bằng chứng rủi ro ≠ có bằng chứng không có rủi ro.**

### Accepted risk không che unknown

Một waiver cho finding “CORS policy của `/public/catalog` mở có kiểm soát” không phải waiver cho “chưa kiểm BOLA của `/api/orders`”. Waiver phải có **risk scope, tài sản, kiểm soát bù, approver, thời hạn và điều kiện đánh giá lại**.

## 4. Measurement contract: định nghĩa KPI trước khi vẽ biểu đồ

**Measurement contract** là một bản mô tả cho phép người khác trả lời: con số này đo điều gì, mẫu số ở đâu, khi nào hợp lệ, và không được dùng để suy ra điều gì?

### Mẫu

```yaml
# Schema nội bộ minh họa, không phải cấu hình Semgrep/CodeQL/ZAP.
metric_id: DAST_AUTHORIZED_OPERATION_COVERAGE
question: "Bao nhiêu required operations đã được kiểm đúng actor/state?"
asset_scope: orders-api
environment: isolated-staging
source_artifact: "approved-deployment-digest"
inventory_ref: "approved-required-operations-v2"
numerator_definition: "operations with authenticated valid test and evidence"
denominator_definition: "approved required operation x actor x state cases"
unit: percent
collection: "API test harness + ZAP traffic/health metadata"
validity_conditions:
  - same_deploy_digest
  - approved_scope
  - valid_test_sessions
  - fixtures_exist
  - no_critical_scan_errors
missing_data_policy: "UNKNOWN, never silently count as tested"
zero_denominator_policy: "N/A with explanation, not 100%"
refresh_cadence: per_release
owner: api-security-test-owner
evidence_retention: restricted
known_limitations:
  - "Only declared roles and workflows"
  - "Does not prove all business authorization invariants"
```

### Tối thiểu phải có

1. **Câu hỏi quản trị:** con số hỗ trợ quyết định nào?
2. **Đối tượng và snapshot:** service, commit, artifact, environment, thời điểm.
3. **Mẫu số có owner:** danh sách modules, operations, rules hoặc findings đủ điều kiện.
4. **Tử số có oracle:** tiêu chí để được coi là đã đạt.
5. **Điều kiện hợp lệ:** scanner khỏe, auth đúng, không bỏ critical module, evidence parse được.
6. **Cách xử lý unknown/NA:** không ép rỗng thành 0 hay 100%.
7. **Freshness:** khi nào phải chạy lại hoặc vô hiệu hóa số cũ?
8. **Độ tin cậy/giới hạn:** detector chỉ nhận diện những loại vấn đề được mô hình hóa.
9. **Evidence lineage:** liên kết tới report/log/test refs hạn chế quyền.
10. **Owner và review trigger:** ai chịu trách nhiệm khi công cụ/quy tắc/kiến trúc đổi?

**Một KPI không có measurement contract thường chỉ là phép đếm.**

## 5. Mẫu số quan trọng hơn hình thức phần trăm

Hãy xét ba nhóm cùng báo “coverage 95%”:

| Nhóm | Tử số | Mẫu số | Vấn đề |
|---|---|---|---|
| A | 95 files scanner nhận diện | 100 files trong codebase | Không nói rule nào chạy hoặc file có security logic không |
| B | 19 API routes từng thấy | 20 URLs mà spider tìm được | Không biết inventory thực có 40 routes |
| C | 19 high-priority test cases đạt | 20 test cases được business owner duyệt | Có giá trị hơn cho các invariants đó, nhưng không chứng minh an toàn toàn app |

Trong B, denominator `20` do **scanner tự khám phá** tạo ra. Nếu scanner bỏ lỡ 20 routes thì dashboard vẫn có thể báo 95%, dù mức coverage so với inventory thực là 19/40.

### Công thức cơ bản

\[
C = \frac{N_{\text{verified}}}{N_{\text{required}}} \times 100\%
\]

Trong đó:

- `N_required` phải đến từ danh mục được phê duyệt **độc lập với việc scanner có tìm thấy gì**.
- `N_verified` chỉ gồm các đối tượng có evidence đáp ứng đúng kiểm tra.
- Nếu `N_required = 0`, trả **N/A hoặc NO_APPLICABLE_SURFACE với lý do**, không mặc định 100%.
- Các đối tượng ngoài inventory cần báo riêng, không biến thành mẫu số một cách tùy tiện.
- Nếu một đối tượng được kiểm 100 lần, nó **vẫn là một đối tượng** trong coverage này.

### Đếm trọng số là một lựa chọn, không phải chân lý

Có thể gán weight cho critical routes, nhưng cần công bố weights và lý do. Không dùng **weighted 97%** để che rằng route `POST /password/reset` chưa được kiểm. Một cách thực hành là kết hợp **ngưỡng tổng + hard requirement**: mọi critical cases phải có evidence, dù tỷ lệ chung đạt.

## 6. Đo cái gì: scan execution, coverage, discovery hay security outcome?

Bốn loại KPI phục vụ các câu hỏi khác nhau.

| Nhóm KPI | Ví dụ | Nó không trả lời được |
|---|---|---|
| **Operational health** | 99% scheduled jobs hoàn tất hợp lệ | Có phát hiện hết lỗ hổng không? |
| **Coverage** | 30/32 required route-role cases được kiểm | 30 trường hợp này có an toàn không? |
| **Detection/review** | 80% alerts đã triage với evidence | Các alerts chưa sinh ra có tồn tại không? |
| **Security outcome** | 3 confirmed high issues fixed verified | Những rủi ro chưa đo đã được xử lý chưa? |
| **Evidence governance** | 100% waivers có approver/expiry | Waiver có nghĩa sản phẩm an toàn không? |

### Một dashboard có thể đồng thời ghi:

```text
Scan jobs healthy:            100% (10/10)
Required SAST modules covered:  90% (9/10)
DAST route-role-state coverage: 75% (30/40)
Reported alerts reviewed:      80% (8/10)
Confirmed high findings open:   2
Risks with no evidence:         6 critical checks
Release decision:              REVIEW_REQUIRED / INCOMPLETE

Không có mâu thuẫn: từng metric đo một đối tượng khác.
```

Một số KPI có thể “đẹp” trong khi quyết định release vẫn **không đủ bằng chứng**.

## 7. Evidence lineage: một con số phải truy được tới phép thử

Tránh việc dashboard ghi “đã xác minh” nhưng không ai biết xác minh ở đâu.

```mermaid
flowchart TD
    A["Source commit + deployment artifact"] --> B["Approved inventory / threat model"]
    B --> C["Scanner + rule/plan versions"]
    C --> D["Execution health + coverage evidence"]
    D --> E["Raw restricted results"]
    E --> F["Triage, tests and reviewer decisions"]
    F --> G["Canonical finding + gap register"]
    G --> H["Metric contract / aggregation"]
    H --> I["Dashboard + CI/CD decision"]
    I --> J["Owner, action and expiry"]
```

### Bộ khóa truy xuất thực tiễn

- `service_id`, `repo/ref` và `commit_sha` hoặc image digest.
- `tool_version`, `ruleset/query_pack_version`, `scan_config_ref`.
- `run_id`, start/end timestamp, source/target environment.
- `inventory_ref`, required cases và observed cases.
- `health_status`: parser, extraction, auth, crawler, passive queue, report.
- `finding_id` hoặc `gap_id`, reviewer, decision và evidence refs.
- `exception_id`/expiry nếu có.
- `publication_classification` để tránh lộ raw request/response.

**Không dùng raw URL chứa token, cookie hoặc code snippet nhạy cảm làm metric key.** Normalize route templates, dùng IDs nội bộ và giữ chi tiết trong restricted evidence.

## 8. SAST coverage: ba lớp độc lập cần đo

Đối với **Semgrep và CodeQL**, “scan 100% files” cũng chưa nói đủ.

### Lớp 1 — Source coverage

- Repository/module/service nào thuộc scope?
- Ngôn ngữ/framework có được detector hỗ trợ không?
- File nào được include/exclude? Exclude có lý do và owner?
- Generated source, test source và libraries có vai trò gì?
- Có parser errors, missing build outputs hoặc size/time limits không?
- Có bỏ qua shared authorization/serialization wrappers không?

### Lớp 2 — Detector coverage

- Rules/query suites nào bật?
- CWE/threat scenarios quan trọng nào có rule phù hợp?
- Có false negatives do custom source/sink/sanitizer models không?
- Một rule chỉ match syntactic pattern hay có taint path?
- Query có chạy đến hết hay timeout?
- Severity và precision có thay đổi sau update không?

### Lớp 3 — Finding verification

- Alert có đúng code snapshot không?
- Source/input attacker-controlled hay trusted config?
- Sink reachable không, có sanitizer/authorization đúng không?
- Có test hoặc code review đủ để xác nhận?
- Finding đã fixed verified hay chỉ suppressed?
- Có duplicate root causes từ nhiều rules/tools không?

**File analyzed không đồng nghĩa security invariant verified.** SAST giỏi phát hiện lớp lỗi được model hóa, không thay business logic tests hay xác nhận runtime paths.

### Ví dụ

Ứng dụng có 6 modules. Semgrep phân tích đủ 6, nhưng ruleset chỉ chứa JS patterns trong khi 4 modules là Java. Metric `modules_seen = 6/6` vẫn có thể đạt 100%; metric **mandatory rules/language coverage** và **rule execution health** phải chỉ ra khoảng trống.

## 9. Semgrep: đọc “0 results” với source và rule inventory

Một kết quả Semgrep không có findings có thể đến từ:

- Source thực sự không match những rules đã chạy.
- Rules không được load hoặc config không đúng.
- File bị `.semgrepignore`/path exclusions hoặc giới hạn size bỏ qua.
- Parser không hỗ trợ syntax/extension của file cần thiết.
- Taint rule thiếu model của wrapper nội bộ.
- Scan CLI rút ngắn theo PR/new code và không quan sát baseline.
- Ruleset mới bỏ rule cũ hoặc đổi ID/scope.
- Findings bị suppression/ignore theo policy.

### Hồ sơ đo nên giữ

| Trường | Ví dụ | Câu hỏi |
|---|---|---|
| `target_inventory` | 20 expected source roots | Có đủ các modules bắt buộc? |
| `selected_targets` | 19 | Module thiếu ở đâu? |
| `ruleset_ref` | pinned local rules commit | Rule đúng revision? |
| `rules_executed` | approved list | Rule SQLi/unsafe log còn bật? |
| `parse_errors` | 0 hoặc số cụ thể | Parse có hoàn tất? |
| `skipped_targets` | file + reason | Tại sao bị bỏ? |
| `alerts` | count sau normalize | Đừng đồng nhất với confirmed TP |
| `report_schema` | exact version | Adapter có đọc đủ? |

### Minh họa lệnh kiểm trên lab được phép

```bash
# Repository, rule set và thư mục bên dưới chỉ là ví dụ.
semgrep --version
semgrep scan --config rules/security \
  --json --output restricted-semgrep.json \
  services/orders/src web/src
```

Không đủ bằng chứng chỉ từ một lệnh đã được gọi. Cần đọc **file targets/errors/skips/rule inventory** qua output và build/CI logs tương ứng. Nếu report không parse được, ghi `SCAN_FAILED` hoặc `REPORT_UNVERIFIED` chứ không trả zero findings.

## 10. CodeQL: database, build mode và query suite tạo giới hạn

**CodeQL** tạo database phân tích từ source/build, rồi chạy query suites. Vì vậy, một pipeline CodeQL có thể thành công ở cấp job nhưng vẫn thiếu generated code, custom language/framework support hoặc một module compile không được quan sát đúng.

### Những điểm cần ghi trong metric

1. **Languages supported/enabled:** ví dụ `java-kotlin` và `javascript-typescript`; không suy CodeQL hỗ trợ mọi ngôn ngữ của repo.
2. **Build mode:** `none`, `autobuild` hoặc `manual` nếu supported; phạm vi extracted source có thể khác.
3. **Module/classpath coverage:** với Java/Spring, kiểm những code paths và dependencies quan trọng.
4. **Source/generated handling:** build mode và configuration có thể không phân tích một số generated sources.
5. **Query suite:** `default` hoặc `security-extended` v.v. có thể sinh số findings khác.
6. **Custom dataflow models:** wrappers/internal APIs có được source/sink/sanitizer model hóa?
7. **Query execution:** có timeout, load lỗi hoặc suite bị thiếu không?
8. **SARIF schema:** Codeflow/result fingerprints có được đọc đúng sau nâng cấp?
9. **Fixed baseline:** cùng commit nhưng đổi query pack có thể xuất hiện findings **new-by-detector**.

### Một sai lầm hay gặp

```text
CodeQL run: exit 0
Generated Java sources: not included in selected build mode
Sensitive DTO/security wrapper: generated
Result: 0 alerts on path through wrapper

Kết luận hợp lệ:
  "Không có alert trong phần model đã được trích xuất."

Kết luận không hợp lệ:
  "Wrapper chắc chắn an toàn vì CodeQL không báo."
```

Tài liệu CodeQL về **build modes** và **query suites** là nguồn nên đối chiếu theo phiên bản. Mục tiêu đo lường không phải buộc mọi dự án dùng manual mode, mà **ghi rõ giới hạn của mode đã chọn** và có test bù cho những phần bị thiếu.

## 11. Detector coverage khác threat coverage

Một rule về SQL injection không đại diện cho “đã kiểm mọi SQLi”; một CodeQL query pack nhiều rules không chứng minh toàn bộ CWE/threat scenarios đã được bao phủ.

### Mô hình threat-to-control mapping

| Threat scenario | SAST signal | DAST/runtime evidence | Phần cần kiểm riêng |
|---|---|---|---|
| SQL injection từ API input | Semgrep taint/raw SQL rule, CodeQL source-to-sink | Request/response fixture trên staging | Query có parameter bind, dataflow model và reachability |
| Cross-tenant BOLA | Custom authZ patterns, manual code review | User-A/B ALLOW/DENY on same object fixture | Ownership/business invariant |
| Reflected/DOM XSS | Unsafe HTML/DOM sink rules | Browser DOM marker ở đúng context | Encoding/sanitizer/source |
| Weak reset token | Crypto random/token lifecycle code | API behavior, TTL/one-time tests | Entropy/token storage/attempt limits |
| Sensitive logging | Semgrep/CodeQL logger sources | Synthetic canary trong restricted logs | Log pipeline access/retention |
| TLS trust bypass | Code/config patterns | Staging client rejects invalid cert | Runtime profile/certificate store |
| SSRF | URL input to HTTP client dataflow | Approved canary/egress test | Redirect/DNS/IP policy |
| Security headers | Reverse proxy/config checks | ZAP passive HTTP observations | Response class/browser context |

**“Threat coverage” chỉ đạt khi đã xác định được phép kiểm hợp lệ cho từng invariant**, không phải khi có ít nhất một tool name trong hàng. Công cụ có thể báo loại lỗi khác hoặc không có detector theo ruleset/version; cần ghi `NOT_COVERED_BY_TOOL` khi thích hợp.

## 12. DAST coverage: URL count không là API operation count

ZAP quan sát những HTTP requests/responses mà nó chạm tới. Các ứng dụng REST/SPA/GraphQL tạo bề mặt lớn hơn rất nhiều so với danh sách URL mà spider khám phá.

### Tách các chiều

| Chiều | Vì sao cần |
|---|---|
| **Host/origin** | Đúng nơi có quyền, không follow third-party redirect |
| **Method + route template** | `GET /orders/{id}` khác `PATCH /orders/{id}` |
| **Actor/role** | Anonymous khác buyer/support/admin |
| **Tenant/object ownership** | Own-object khác cross-tenant object |
| **Workflow state** | Draft/submitted/approved thay authorization |
| **Input parameter/context** | Query, JSON, header, file, GraphQL variable khác sinks |
| **Browser state** | Modal/error toast/lazy route chỉ xuất hiện sau interaction |
| **Security invariant** | AuthZ, CORS, CSRF, HTML output và cache policy là các câu hỏi khác |
| **Execution mode** | Passive scan khác active scan và API business test |

### Minh họa mẫu số có nghĩa

```text
GET /api/orders/{id}
  buyer-A + own order + draft        → ALLOW expected
  buyer-A + own order + submitted    → ALLOW expected
  buyer-B + order owned by A         → DENY expected
  support-S + order in tenant T1     → policy-specific ALLOW/DENY

Một route template có ít nhất 4 test cases khác nhau.
Đếm route "đã thấy" = 1 không chứng minh 4 cases đã kiểm.
```

### Vì sao cả phương pháp inventory cũng có giới hạn?

Một inventory được duyệt có thể **thiếu hidden routes, mới được deploy hoặc GraphQL fields**. Vì vậy, tách **inventory-based required coverage** và **discovery gap investigation**. Nếu DAST phát hiện routes ngoài inventory, không tự mở rộng quyền quét; báo owner cập nhật danh mục/permission trước.

## 13. ZAP Baseline/Passive, Full/Active và giá trị bằng chứng

Theo tài liệu ZAP, **Baseline Scan** chạy spider trong thời hạn nhất định rồi xử lý passive scanning. Passive rules phân tích traffic đã có; chúng **không tự tương đương** với active vulnerability checks. **Full/API scanning** có thể bao gồm active testing với khả năng tạo requests gây tác động, cần phê duyệt rõ và staging an toàn.

### Diễn giải đúng

| Mode | Có thể giúp đo | Không tự chứng minh |
|---|---|---|
| ZAP Baseline/Passive | HTTP headers, cookies, một số information disclosures và reflections trên traffic quan sát | Không có SQLi/BOLA/XSS ở mọi route |
| Traditional Spider | Links/forms/URLs phát hiện được | Tất cả SPA/JS paths và auth states |
| AJAX/Client Spider | Một số browser-driven navigation | Mọi workflows hoặc mutation an toàn |
| OpenAPI import | API operations/spec coverage theo setup | Auth roles/objects, valid fixtures, implementation parity |
| Active Scan được cấp phép | Một số behavior khi gửi active checks | Mọi business invariants hoặc lỗ hổng ngoài scope |
| API regression tests | ALLOW/DENY/state transitions có oracle | Tất cả các loại kỹ thuật scanner có thể phát hiện |

### Một giới hạn an toàn cần viết rõ

Mặc dù Baseline không dùng active attack payload rules theo cách packaged scan thông thường, **spider vẫn gửi requests thật**. Ở ứng dụng có GET gây side effect hoặc link logout/delete, ngay cả discovery cũng phải được xét tác động, network restrictions và scope. **Không đổi chương trình đo lường thành chương trình gây tác động chỉ để tăng phần trăm coverage.**

## 14. DAST scan health: chờ queue không chứng minh đã quét đủ

Một run có thể không có lỗi phát sinh trong passive processing, nhưng vẫn chỉ thấy trang login hoặc 1% target routes.

### Kiểm soát bắt buộc

- Target deployment digest và environment đúng.
- Scope/context include/exclude đúng host và path.
- User/session/authentication còn hợp lệ trong suốt test.
- ALLOW control vào protected route thành công.
- Required API operations/roles/states có requests hợp lệ.
- Crawler không chỉ thấy login/error/`404`/`429`/`503`.
- Passive scan đã xử lý hết messages cần thiết hoặc timeout được báo.
- Active scan (nếu có) được cấp phép, hoàn tất và nằm trong request budget.
- Không có redirect/outbound host ngoài quyền.
- Report format parse được, job status không bị `continue-on-error` che.
- Có provenance của image, add-ons, browser/driver và scan policy.
- Raw HTTP evidence không bị đưa vào public artifacts.

### Bảng health quyết định

| Quan sát | Kết luận về phép quét |
|---|---|
| `passiveScan-wait` complete | Passive queue processing hoàn tất theo setup |
| API test all-401 | `AUTH_FAILURE`; protected coverage không đạt |
| Browser launch fail | `SCAN_FAILED` hoặc `DISCOVERY_GAP` |
| ZAP rule pack thiếu | `DETECTOR_COVERAGE_GAP` |
| API spec không hợp version deploy | `TARGET_CONTRACT_MISMATCH` |
| 3 critical operations chưa tới | `CRITICAL_COVERAGE_GAP` |
| Report JSON không parse | `REPORT_UNVERIFIED` |
| Request ra outside scope | `SCOPE_VIOLATION`, dừng và điều tra |
| Không alert và mọi health/coverage đạt | `NO_FINDING_WITHIN_SCOPE`, không là chứng minh an toàn tuyệt đối |

Một status `COMPLETE` của scanner có thể chỉ là **technical completion**, không phải **test plan fulfilled**.

## 15. Đối chứng dương, âm và thất bại: đặt nền cho phép đo

Để biết một detector thực sự đo đúng, dùng ba nhóm **fixtures** có expected outcome rõ.

### Positive fixture

Một đường code lab cố ý chứa unsafe SQL concat được mô hình hóa cho Semgrep/CodeQL phải tạo finding theo rule tương ứng. Với DAST, một response fixture thiếu header có chủ đích phải được passive rule nhìn thấy **khi đúng URL đã được quan sát**.

### Negative fixture

Một Java query bind giá trị qua prepared statement **không** nên bị rule SQLi trong profile đó xác nhận là raw SQL injection, khi nguồn/đích được kiểm soát tương đương.

### Failure fixture

Giả lập một required Java module bị loại khỏi scan, hoặc authenticated DAST test chỉ nhận `401`. Pipeline phải báo **incomplete/fail**, không tự nhận 0 issues.

### Ma trận

| Fixture | Expected detection | Expected gate |
|---|---|---|
| `POS-SQL-01` unsafe concatenation | Rule tương ứng hit | Detector health PASS nếu match |
| `NEG-SQL-01` prepared binding | Không confirmed SQLi theo oracle | Precision test PASS |
| `POS-DOM-01` raw HTML in text-only sink | Unsafe behavior detected by controlled test | Finding triage |
| `NEG-DOM-01` escaped text | DOM marker không tạo element | Context test PASS |
| `FAIL-SOURCE-01` required module skipped | Scan inventory thiếu | `SCAN_INCOMPLETE` |
| `FAIL-AUTH-01` user token expired | All-401 | `AUTH_FAILURE` |
| `FAIL-REPORT-01` unknown schema | Parser không hiểu output | `REPORT_UNVERIFIED` |

Các fixtures là ví dụ thiết kế, **không phải kết quả test đã chạy**. Không dùng payload gây hại lên hệ thống thật để đạt positive control.

## 16. Confusion matrix: detector báo và sự thật được kiểm chứng

Trong đánh giá bộ phát hiện, có bốn trường hợp kinh điển. Điều khó nhất là **nhãn thực tế (ground truth)** phải được xác định độc lập và đủ tin cậy.

| | Lỗ hổng thực sự có trong fixture đã gán nhãn | Không có lỗ hổng đó trong fixture |
|---|---|---|
| **Detector báo positive** | True positive (TP) | False positive (FP) |
| **Detector không báo** | False negative (FN) | True negative (TN) |

**TP/FP/FN/TN là khái niệm cho một bài toán và một bộ mẫu đã biết nhãn.** Trong repository thật, những nơi scanner không báo thường **chưa được xác minh là TN**. Cần kiểm thử độc lập hoặc test fixtures đã gán nhãn mới biết có FN/TN.

### Ví dụ lab có nhãn

Một test corpus cố định gồm 40 fixture cases, được người đánh giá gán nhãn độc lập:

| Loại | Số trường hợp |
|---|---:|
| TP | 14 |
| FP | 4 |
| FN | 6 |
| TN | 16 |
| **Tổng** | **40** |

Vì fixture labels đã biết, có thể tính các metric:

\[
\text{Precision}=\frac{TP}{TP+FP}=\frac{14}{18}\approx77.8\%
\]

\[
\text{Recall}=\frac{TP}{TP+FN}=\frac{14}{20}=70\%
\]

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}=\frac{4}{20}=20\%
\]

\[
\text{Specificity}=\frac{TN}{TN+FP}=\frac{16}{20}=80\%
\]

Các số này chỉ mô tả **test corpus giả định**, không chứng minh Semgrep, CodeQL hay ZAP có những tỷ lệ ấy trên sản phẩm thực.

### Quy tắc mẫu số bằng 0

- Nếu `TP+FP=0`, precision **không xác định** (N/A), không tự cho 100%.
- Nếu `TP+FN=0`, recall **không xác định**, không tự cho 100%.
- Nếu `FP+TN=0`, false positive rate **không xác định**.
- Nếu fixture labels có chất lượng kém, kết quả sai dù công thức đúng.

## 17. “False positive rate” là cụm từ dễ dùng sai nhất

Trong báo cáo đời thường, có người nói:

> “20% các alerts chúng ta đã review là false positives.”

Tỷ lệ này thường được tính:

\[
\text{False Discovery Proportion on reviewed alerts}
=\frac{FP}{TP+FP}
\]

Nó **khác** với statistical false positive rate:

\[
FPR=\frac{FP}{FP+TN}
\]

**Vì sao khác?** Tử số đều là FP, nhưng mẫu số thứ nhất là **alerts đã được detector đưa ra** (trong tập đã xác minh); mẫu số thứ hai là **mọi trường hợp thực sự âm tính** trong bộ dữ liệu có nhãn.

### Ví dụ minh họa

Giả sử đã review 20 alerts: 14 TP, 4 FP, 2 chưa kết luận.

- Có thể báo: **14 TP, 4 FP, 2 INCONCLUSIVE trong 20 alerts**.
- Trong **18 alerts đã được phân loại TP/FP**, tỷ lệ FP quan sát là `4/18 ≈ 22,2%`.
- Không được gọi `4/18` là “FPR của toàn bộ ứng dụng” vì không biết số TN.
- Không được coi 2 inconclusive là FP hoặc TP để làm dashboard đẹp hơn.
- Nếu 18 alerts được chọn ưu tiên High/Internet-facing, mẫu đó **không đại diện** cho mọi alerts.

### Metric contract đề xuất

Sử dụng tên đủ rõ như:

- `verified_alert_false_discovery_share`.
- `alert_review_pending_share`.
- `false_positive_rate_on_labeled_fixture_set`.
- `manual_review_disagreement_rate`.

Không dùng một nhãn ngắn `FP Rate` với nhiều công thức khác nhau trong cùng báo cáo.

## 18. Vì sao không thể suy recall từ số alerts trong production?

**Recall** cần biết **TP và FN**. Scanner chỉ cung cấp tập **positive được phát hiện**, chứ không tự chỉ ra toàn bộ lỗ hổng mà nó **không nhận diện**.

### Ba nguồn bằng chứng độc lập có thể bổ sung

1. **Positive/negative fixture corpus:** phù hợp để phát hiện regression của rule/model đối với các CWE/case đã biết.
2. **Independent manual review / targeted test:** đánh giá mẫu source/routes được chọn theo kế hoạch để tìm missed issues.
3. **Cross-tool/incident comparison:** nhận diện lỗ hổng do CodeQL, Semgrep, ZAP, pentest hoặc incident phát hiện nhưng tool khác bỏ lỡ.

Tuy nhiên:

- Fixture set thường không đại diện cho mọi ứng dụng/threats.
- Manual review có thể bỏ sót, nên không phải ground truth tuyệt đối.
- Hai tools có thể cùng thiếu source/sink model hoặc bị cùng một auth/coverage gap.
- Incident history thiên lệch về loại lỗi đã bị khai thác/phát hiện.
- Độ bao phủ phụ thuộc **rule set/version, source, app artifact và môi trường**.

Vì vậy, nếu không có một bộ dữ liệu đủ nhãn và cách lấy mẫu thích hợp, **không công bố một số recall toàn ứng dụng như 99,8%**. Có thể báo “fixture recall 17/20 trên bộ cases được định nghĩa”, kèm giới hạn.

### Tránh suy luận từ giao nhau hai công cụ

Nếu Semgrep có 10 findings và CodeQL có 8, trong đó 4 findings trùng, không thể áp công thức đơn giản để suy tổng số lỗ hổng toàn hệ thống. Các detector **không độc lập thống kê** và khác phạm vi/CWE/model; việc suy số lỗ hổng ẩn từ giao nhau cần giả định mạnh không được chứng minh trong đa số pipeline.

## 19. Chọn mẫu review: có selection bias thì phải nói ra

Một tổ chức có thể ưu tiên review alerts High trước. Khi ấy, **tỷ lệ false positives trong mẫu High** không thể dùng làm tỷ lệ cho mọi alerts.

### Các phương pháp lấy mẫu

| Phương pháp | Phù hợp | Giới hạn |
|---|---|---|
| Full review các Critical/High | Quyết định rủi ro cần làm ngay | Không đại diện Low/Info |
| Random sample trong mỗi severity/rule | Ước lượng precision theo tầng | Cần sampling record và đủ mẫu |
| Risk-based review | Ưu tiên exposure/asset | Không phải unbiased sample |
| Recent PR sample | Đánh giá new-code workflow | Không bao phủ legacy/backlog |
| Regression fixture suite | Theo dõi detector drift | Chỉ đại diện fixtures |
| Incident-driven sample | Tìm root causes nguy hiểm | Có chọn lọc mạnh |

### Một câu kết luận đúng

> “Trong 30 alerts High của hai detector trên ba service được lựa chọn theo mức phơi nhiễm, có 21 confirmed, 5 FP và 4 pending. Mẫu này không đại diện cho toàn bộ chương trình và không thể dùng để ước lượng recall.”

Một câu như vậy hữu ích hơn “precision 70% toàn công ty” nếu mẫu không đáp ứng giả định thống kê.

### Mẫu nhỏ cần cảnh báo uncertainty

Nếu kiểm 5 alerts và 5 đều đúng, **observed precision 100%** không đồng nghĩa precision thực là 100%. Khi làm ước lượng, dùng confidence interval phù hợp với thiết kế mẫu và nêu rõ giả định. Với dữ liệu thiên lệch hoặc không đại diện, **confidence interval trên mẫu vẫn không sửa được selection bias**.

## 20. Evidence level: cấp độ chứng minh, không phải điểm trang trí

Một schema review có thể phân cấp **chất lượng bằng chứng** nhưng không dùng cấp cao để bỏ qua tính phù hợp với security invariant.

| Mức minh họa | Nội dung | Có thể kết luận |
|---|---|---|
| **E0 – Không có** | Chưa có test/source evidence | Unknown |
| **E1 – Tín hiệu** | Semgrep/CodeQL/ZAP alert, không có triage | Detected-unverified |
| **E2 – Context** | Source/sink, route, actor, data class, rules, health đã kiểm | Có thể triage ưu tiên |
| **E3 – Verified behavior** | Positive/negative/failure controls hoặc source proof đủ trong scope | Confirmed/false positive/safe-for-invariant |
| **E4 – Fix verification** | Patch + regression trên artifact mới + scan health | Fixed verified |
| **E5 – Monitoring/independent assurance** | Đánh giá lại/kiểm thử bổ sung ở bề mặt khác | Tăng assurance, không tuyệt đối |

**Không phải E4 luôn “mạnh hơn” E3 trong mọi câu hỏi.** E4 phục vụ xác minh **đã sửa**; E3 có thể đủ cho một kết luận rằng finding là FP hoặc risk đang tồn tại. Điều quan trọng là evidence **liên quan mệnh đề và cùng phiên bản/thời điểm**.

### Những bằng chứng yếu thường gặp

- “CI xanh” nhưng không có scan manifest.
- “0 alerts” nhưng required rules bị tắt.
- “HTTP 403” khi session hết hạn, không phải authorization logic.
- “Đã sửa” nhưng staging chạy image cũ.
- “CodeQL không thấy” nhưng database thiếu module.
- “Có WAF” nhưng chưa biết backend route bypass.
- “Safe” trong SonarQube mà không có rationale/controls.
- “Risk accepted” nhưng thiếu approver/expiry/scope.

### Dùng cấp độ cho workflow

Có thể yêu cầu E2 trước khi gán priority, E3 trước khi xác nhận finding hoặc FP, E4 trước khi đóng Fixed. Những thresholds này phải theo **risk policy**, không áp số E0–E5 như một tiêu chuẩn chính thức toàn ngành.

## 21. Tạo Evidence Gap Register độc lập với Vulnerability Backlog

Một lỗ hổng đã confirmed và một hoạt động kiểm thử còn thiếu là **hai loại công việc khác nhau**.

**Vulnerability backlog** quản lý vấn đề đã được nhận diện: root cause, ảnh hưởng, fix, owner, deadline.

**Evidence gap register** quản lý câu hỏi chưa được trả lời: chưa kiểm endpoint, thiếu account, thiếu tool model, scanner failed, report chưa được xác minh, hoặc hết hạn freshness.

### Mẫu gap record

```yaml
# Dữ liệu hoàn toàn giả; trường do tổ chức tự định nghĩa.
gap_id: GAP-ORDERS-042
service: orders-api
artifact_ref: "staging-image-approved-digest"
security_invariant: "Buyer B cannot read Buyer A order"
scope:
  operation: "GET /api/orders/{id}"
  actor: buyer-B
  object_class: order-owned-by-A
  workflow_state: submitted
gap_type: AUTHZ_TEST_NOT_EXECUTED
reason: "Buyer-B test identity expired during scan"
known_observations:
  - "ZAP saw HTTP 401 on the protected operation"
  - "Buyer-A own-object ALLOW control passed"
unknowns:
  - "Whether server-side object authorization denies buyer-B"
priority_basis:
  exposure: authenticated-internet
  data_class: customer-order
  business_criticality: high
assigned_owner: api-security-qa
target_date: "YYYY-MM-DD"
planned_evidence:
  - "Re-seed buyer-A and buyer-B synthetic identities"
  - "Verify both own-object ALLOW controls"
  - "Verify cross-owner DENY and no side effects"
status: OPEN
evidence_ref: restricted
```

**Không ghi `risk=LOW` chỉ vì chưa có exploit proof.** Có thể gán **ưu tiên đóng khoảng trống** cao theo exposure và asset, trong khi mức độ lỗ hổng vẫn unknown.

### Các loại gap nên theo dõi

| Gap type | Ví dụ | Việc làm |
|---|---|---|
| `SOURCE_NOT_ANALYZED` | Module Java thiếu database extraction | Fix CodeQL build/coverage |
| `RULE_NOT_EXECUTED` | SQLi rule bị disable | Review rule/profile và test |
| `ROUTE_NOT_REACHED` | API operation vắng trong ZAP traffic | Import spec/guided journey |
| `AUTH_FAILURE` | All-401/login loop | Repair session fixtures |
| `INVARIANT_NOT_TESTED` | BOLA cross-owner chưa có oracle | API ALLOW/DENY tests |
| `FINDING_UNVERIFIED` | High alert chưa triage | Assigned reviewer/evidence |
| `EVIDENCE_STALE` | Scan dựa trên old artifact | Rerun đúng release |
| `REPORT_INTEGRITY` | SARIF schema adapter lỗi | Fix parser, reprocess |
| `RISK_APPROVAL_MISSING` | Waiver không có approver | Escalate theo policy |
| `UNSUPPORTED_SURFACE` | GraphQL resolver không có harness | Manual/protocol-specific test |

### Gap đóng khi nào?

Chỉ đóng khi có **evidence trực tiếp** trả lời câu hỏi hoặc khi business owner thay phạm vi theo approval và ghi rationale. Một item **không còn hiện trong dashboard** sau khi exclude route không phải closure.

## 22. Ưu tiên những gì chưa biết mà không giả vờ định lượng CVSS

Không nên gán CVSS score cụ thể cho một lỗ hổng **chưa được xác minh** chỉ từ việc test bị thiếu. Nhưng vẫn cần ưu tiên gap closure.

### Ma trận ưu tiên gap minh họa

| Exposure | Tài sản | Giao diện chưa có evidence | Ưu tiên |
|---|---|---|---|
| Public Internet | Authentication/reset token | Token lifecycle chưa kiểm | Rất cao |
| Public Internet | Multi-tenant order data | BOLA cross-owner chưa kiểm | Rất cao |
| Authenticated internal | Export reports | Quyền download chưa kiểm | Cao tùy data |
| Private dev-only | Demo banner | PRNG dùng UI chưa review | Thấp hơn, vẫn có owner |
| Legacy critical service | CodeQL extractor skip module | Một lớp mã không quan sát | Cao |
| Public static assets | Cache headers chưa review | Tùy nội dung/contract | Theo bối cảnh |

**“Rất cao” ở bảng là ưu tiên xác minh**, không phải severity đã được xác nhận của một lỗ hổng. Cần phân biệt hai thứ ở UI và issue tracker.

### Một thuật toán ưu tiên mềm

Các yếu tố có thể cân nhắc:

- Internet reachability và auth prerequisite.
- Data classification và blast radius.
- Business criticality, role/tenant boundaries.
- Số lần phép đo bị lỗi/tái diễn.
- Thời gian gap mở và thời hạn release.
- Có kiểm soát bù được xác minh không?
- Khả năng đóng gap bằng test nhanh, an toàn.
- Incident/suspicious signals liên quan.

Nếu tạo điểm số nội bộ, ghi **weights, owner, version và hạn chế**; không trình bày như exploit probability khoa học nếu chưa hiệu chuẩn.

## 23. Time-to-triage, time-to-fix và time-to-verify: ba đồng hồ khác nhau

Những metric thời gian phổ biến:

- **TTT – Time to Triage:** từ lúc finding được ghi nhận đến khi có quyết định review có căn cứ.
- **TTF – Time to Fix:** từ lúc đã xác nhận/nhận xử lý đến khi patch được tạo hoặc deployed, tùy contract.
- **TTV – Time to Verify:** từ lúc patch/deploy có sẵn đến khi kiểm chứng fix trên đúng artifact.
- **Time to Remediate/Resolve:** cần định nghĩa rõ mốc đầu/cuối; nếu dùng một tên chung dễ bị hiểu nhầm.
- **Age of Open Findings:** thời gian từ mốc ghi nhận đến thời điểm snapshot, không phải thời gian sửa đã hoàn tất.

### Ví dụ timeline

```text
Ngày 01  Issue do scanner phát hiện
Ngày 03  Reviewer confirmed
Ngày 06  Developer gửi patch
Ngày 08  Deploy staging
Ngày 10  QA verify fixes on staging
Ngày 12  Production rollout completed

TTT (01→03)                  = 2 ngày
Time confirmed→patch (03→06) = 3 ngày
TTV (08→10)                  = 2 ngày
Production completion         = ngày 12
```

Đây là giả lập. Tổ chức phải quy định múi giờ, cách tính ngày, xử lý ngày nghỉ, mốc issue reopen và partial remediations.

### Tránh reporting bias

Một báo cáo chỉ tính **những issues đã đóng** có thể bỏ qua các vấn đề nghiêm trọng mở lâu ngày (right censoring). Nếu 9 issues dễ đã đóng nhanh còn 1 critical vẫn mở 180 ngày, median time-to-fix trên issues đã đóng có thể “đẹp” nhưng không phản ánh backlog rủi ro.

Nên công bố cùng: **median/p90 trên cohort đã đóng**, **tuổi của issues đang mở**, số quá SLA, và số unknown/gaps. Không trộn cohort cũ/mới mà không báo.

## 24. SLA compliance và aging: mẫu số cần cả những item quá hạn

### Ví dụ metric

\[
\text{Open items past SLA ratio} =
\frac{\text{open items with due date passed}}
{\text{all open items subject to SLA}}
\]

Với các vấn đề vừa đóng hoặc reopened, cần chính sách rõ để tính `SLA met` hay `SLA breached`:

- Tính theo thời điểm phát hiện hay confirmed?
- Deadline chạy trong ngày thường hay calendar days?
- Risk accepted có tạm dừng clock không và có được phê duyệt?
- Reopened issue có phục hồi timer cũ?
- Có “critical” do detector, verified risk hay business impact?
- FP có được loại khỏi SLA của vulnerabilities nhưng vẫn theo dõi triage backlog không?
- Gaps có SLA đóng evidence riêng không?

### Sai lầm cần tránh

- Chỉ tính các finding đã xác minh mà bỏ qua high-priority `NEEDS_VERIFICATION`.
- Đánh dấu `Accepted Risk` tự động để dừng clock mà không có approver.
- Đặt SLA quá dài cho unknown critical surfaces để dashboard đỡ đỏ.
- Bỏ qua open critical findings bằng cách chỉ hiển thị “MTTR fixed issues”.
- Không ghi accepted risk expiry.
- Dùng severity từ Semgrep/CodeQL/ZAP như priority cuối mà chưa xác minh impact.

**Có hai loại deadline**: deadline khắc phục rủi ro đã xác nhận và deadline **thu thập chứng cứ cho vấn đề còn chưa biết**.

## 25. Tỷ lệ review không là tỷ lệ remediation

Giả sử có 10 issues trong scope:

| Trạng thái review | Số lượng |
|---|---:|
| Confirmed, fixed verified | 2 |
| Confirmed, vẫn open | 2 |
| False positive với bằng chứng | 3 |
| Accepted risk có hạn | 1 |
| Needs verification | 2 |
| **Tổng** | **10** |

Có thể tính:

- **Triage complete**: 8/10 = **80%**, nếu bốn loại đầu được coi đã có quyết định review và hai pending chưa có.
- **Confirmed issues count**: 4 (2 fixed + 2 open), không tính accepted risk nếu chưa xác định accepted risk thuộc cùng tập confirmed hay cách định nghĩa khác.
- **Fixed verified among confirmed**: `2/4 = 50%` theo giả định “accepted risk” không nằm trong tập bốn này.
- **Rủi ro còn tồn tại**: ít nhất 2 confirmed open + 1 accepted risk; cần xem loại finding và phạm vi overlap để tránh double count.
- **Unverified**: 2 pending; không chuyển thành “0 risk”.

### Nếu accepted risk cũng là confirmed?

Khi accepted risk là trạng thái xử lý **của một confirmed issue**, nên lưu hai trục độc lập:

```text
Verification:  CONFIRMED | FALSE_POSITIVE | UNVERIFIED
Treatment:     OPEN | FIXED_VERIFIED | ACCEPTED_RISK | MITIGATED
```

Lúc đó count “confirmed” bao gồm accepted risk và tính mẫu số lại. **Không xây bảng đếm trùng** vì một finding có thể vừa confirmed vừa accepted risk.

### Mẫu biểu đồ nên dùng

- Review coverage (đã ra quyết định / eligible issues).
- Remediation status của confirmed findings.
- Open risks by severity, owner và age.
- Evidence gaps by criticality.
- Waiver expiry.
- Scan integrity/coverage/freshness.

Báo cùng nhau sẽ khó bị hiểu sai hơn một badge “All Reviewed”.

## 26. Baseline, new code và detector drift

Một chương trình có thể yêu cầu **không đưa vulnerabilities mới vào PR** nhưng chưa xử lý hết legacy findings. Việc đó có thể hợp lý về vận hành, **nếu không tự xóa nợ và vùng unknown**.

### Những nguồn thay đổi findings

| Loại delta | Có nghĩa gì? |
|---|---|
| `NEW_BY_CODE` | Source thay và một vấn đề mới có thể xuất hiện |
| `NEW_BY_DETECTOR` | Rule/query engine mới nhận diện lỗi đã tồn tại |
| `NEW_BY_COVERAGE` | Scanner mới tới module/route mà trước đây bỏ lỡ |
| `CHANGED_CLASSIFICATION` | Rule ID/severity/confidence đổi |
| `NOT_REOBSERVED` | Cảnh báo cũ không thấy trong run mới; nguyên nhân chưa rõ |
| `FIXED_VERIFIED` | Root cause sửa và regression đã xác minh |

### Ví dụ

Semgrep ruleset R0 không có rule logger của hệ thống. R1 thêm model và báo 3 đường ghi sensitive token trên source commit không đổi.

- Không gọi 3 issues là “PR X tạo ra”.
- Cũng **không** bỏ qua vì đây là code cũ.
- Triage rule/model và remediation theo exposure.
- Báo **NEW_BY_DETECTOR** cùng scan evidence.
- Cập nhật trend chart để tránh số liệu trước/sau được hiểu là cùng detector coverage.

### Khi threshold có vẻ “cải thiện”

Nếu team tắt một nhóm rule hoặc đổi CodeQL `security-extended` sang `default`, số alerts có thể giảm. Điều đó có thể giảm noise, nhưng cũng **thay đổi phạm vi detector**. Báo release notes và impact, không ghi “security risk giảm 40%” từ delta alerts đơn thuần.

## 27. So sánh SAST và DAST: không cộng phần trăm phủ

Một báo cáo có thể viết:

```text
SAST coverage: 90%
DAST coverage: 80%
Total security coverage: 170%
```

Phép tính này **vô nghĩa**, vì hai mẫu số thuộc hai không gian khác nhau.

- SAST file/module/rule coverage nói về **mã và detector logic**.
- DAST route/actor/state coverage nói về **ứng dụng đang chạy và requests**.
- Hai loại có thể chứng minh **những bất biến khác nhau**.
- Cùng CWE có thể được kiểm bằng cả hai, nhưng hai kết quả không độc lập hoàn toàn.
- Một code path có thể không reachable; một runtime issue có thể nằm trong gateway hoặc library không thuộc source quét.

### Cách báo liên kết

Dùng một **threat/invariant matrix**:

| Security invariant | SAST evidence | DAST evidence | Kết luận |
|---|---|---|---|
| Query values được bind | CodeQL/Semgrep + source review | Synthetic API test | Verified in tested path |
| Buyer-B không đọc object A | Code review một phần | Chưa có buyer-B fixture | **Evidence gap** |
| Browser không parse plain text thành HTML | Semgrep DOM sink rule | Browser marker test | Verified in tested UI state |
| TLS client xác minh hostname | Source/config review | Chưa có negative certificate test | Partial evidence |
| Sensitive token không nằm trong log | Logger dataflow checked | Synthetic canary log test | Verified in lab profile |
| CSRF trên mutation | Framework config review | Chưa test cookie/session flow | **Evidence gap** |

Một ô “PASS” chỉ nói được security invariant đã được kiểm **ở phạm vi cụ thể**, không phải mọi cách tấn công thuộc CWE.

## 28. Báo cáo phần còn chưa biết: cách viết trung thực cho stakeholders

Người ra quyết định thường cần một tóm tắt dễ hiểu, nhưng việc nén quá mức có thể xóa mất uncertainty.

### Mẫu tóm tắt nên có

1. **What was tested:** commit/deploy, services, roles, APIs, ruleset, công cụ.
2. **What was observed:** alerts, confirmed findings, regressions, fixed verified.
3. **Where measurement is credible:** coverage/health đủ theo contract.
4. **What remains unknown:** modules/routes/states/CWE classes chưa có evidence.
5. **Known residual risks:** confirmed open, accepted risk còn hạn, controls.
6. **Confidence/limitations:** scanner modes, FP sampling, stale evidence, exclusions.
7. **Action/owner/deadline:** cách thu hẹp uncertainty và xử lý findings.
8. **Decision:** PASS_WITHIN_SCOPE, REVIEW_REQUIRED, BLOCK, INCOMPLETE.
9. **Freshness:** ngày scan, artifact correspondence và retest triggers.
10. **Data handling:** báo cáo đã giảm dữ liệu; raw evidence restricted.

### Câu mẫu có giá trị

> “Đối với release candidate R1, chúng tôi đã kiểm 18/20 required Java modules và 26/34 API role-state cases trên staging đúng digest. Ba confirmed medium issues còn mở; hai evidence gaps trọng yếu là CodeQL thiếu module shared-security và ZAP chưa có session hỗ trợ role. Vì vậy **chưa đủ chứng cứ để chấp thuận theo policy**, dù số critical alerts của công cụ là 0. Owners và thời hạn đã được ghi.”

### Những câu nên tránh

- “Không có lỗ hổng nào” nếu chỉ quét một phần.
- “100% SAST/DAST coverage” khi không biết denominator.
- “Không có high-risk issue” nếu tất cả high alerts còn pending.
- “Risk low” chỉ vì scanner không chạy đúng.
- “All green” nếu công cụ fail nhưng wrapper `continue-on-error`.
- “Waiver approved” nếu thiếu approver/expiry.
- “Fixed” vì alert biến mất sau khi rule bị tắt.
- “Precision của hệ thống là 99%” từ vài fixtures đã chọn.

## 29. Đánh dấu mức độ chắc chắn mà không tạo sự chính xác giả

Các nhãn confidence cần có ý nghĩa cụ thể.

### Hai thứ confidence khác nhau

- **Tool confidence:** detector tự đánh giá mức tin cậy của tín hiệu, theo semantics riêng của ZAP/CodeQL/Semgrep.
- **Evidence confidence:** reviewer đánh giá chứng cứ cho một kết luận cụ thể như source-to-sink reachability, browser behavior hoặc authZ control.

Không tự map `High tool confidence` thành `99% exploit probability`. Những mức confidence của scanner thường **không phải xác suất được hiệu chuẩn thống kê**.

### Một rubric đơn giản

| Evidence confidence | Đủ điều kiện khi | Không thể nói |
|---|---|---|
| Low | Chỉ có một signal, ít context | Confirmed |
| Medium | Có context/call path nhưng runtime/oracle chưa đủ | Exploitability hoàn toàn rõ |
| High trong scope | Có controls, positive/negative/failure và artifact đúng | Không có mọi lỗ hổng |
| Unknown | Tool/scan unavailable, chưa kiểm | Low risk |

**“High confidence trong phạm vi kiểm” khác “100% an toàn”.** Ghi scope, version và thời điểm để phân biệt.

## 30. Freshness: bằng chứng cũ có thể đúng mà không còn đủ cho release mới

Một phép quét có evidence tốt trên build X không tự bảo đảm build Y an toàn nếu code, deployment, routing hoặc roles đã thay.

### Các yếu tố làm bằng chứng stale

- Source commit mới sửa authentication, input parsing hoặc logging.
- Nâng framework, container image hoặc security headers/proxy.
- Route/operation hoặc API version mới.
- Feature flag/tier/tenant business flow thay đổi.
- Scanner rules/query packs đổi, có coverage mới hoặc rule mất.
- Cấu hình WAF/CDN/session/cookies thay.
- Test identity hết hạn, fixture schema đổi.
- Incident mới cho thấy threat model ban đầu chưa đầy đủ.
- Một exception hết hạn hoặc control bù đã bị gỡ.

### Hai cách đo freshness

1. **Time freshness:** `as_of_date - last_healthy_scan_date`, nếu policy thực sự dựa vào thời gian.
2. **Artifact relevance:** last healthy scan có tương ứng commit/digest/config/trust boundary hiện tại không?

**Artifact relevance thường quan trọng hơn tuổi số ngày đơn lẻ**. Một scan hôm qua trên deployment cũ có thể kém giá trị hơn một scan tuần trước trên artifact đang được giữ nguyên, tuy vẫn phải xét policy cadence.

### Không cập nhật timestamp thành công khi scan mới thất bại

```yaml
# Schema báo cáo giả.
service: orders-api
last_healthy_scan:
  completed_at: "2026-11-30T03:00:00Z"
  artifact_ref: approved-digest-X
latest_attempt:
  completed_at: "2026-12-07T03:00:00Z"
  artifact_ref: candidate-digest-Y
  outcome: SCAN_INCOMPLETE
  reason: AUTH_FAILURE
freshness_for_candidate_Y: NOT_ESTABLISHED
```

Dữ liệu giả. Không lấy `latest_attempt` làm `last_healthy_scan` chỉ vì nó chạy gần đây hơn.

## 31. Thiết kế dashboard: hiển thị phần chưa biết ngay bên cạnh phần đã biết

Một dashboard đáng tin phải tránh ấn tượng rằng mọi số không màu đỏ đều “an toàn”. Hãy tách các nhóm thành phần:

```mermaid
flowchart LR
    A["Scanner health"] --> E["Release evidence summary"]
    B["Source + route/state coverage"] --> E
    C["Confirmed findings + remediation"] --> E
    D["Unknowns + evidence gaps"] --> E
    E --> F{"Enough evidence for policy?"}
    F -->|Yes| G["PASS_WITHIN_SCOPE"]
    F -->|Security violation| H["BLOCK_SECURITY"]
    F -->|Incomplete/unknown| I["REVIEW_REQUIRED / SCAN_INCOMPLETE"]
```

### Mẫu bảng quản trị

| Nhóm | Metric | Giá trị giả | Diễn giải đúng |
|---|---|---:|---|
| SAST health | Required languages analyzed | 2/2 | Language configuration đạt trong scope |
| SAST coverage | Required modules fully covered | 9/10 | Còn 1 module chưa có evidence |
| SAST detections | Confirmed vulnerabilities open | 3 | Những vấn đề đã được xác minh chưa xử lý |
| DAST health | Healthy runs | 7/8 | Một run bị lỗi, cần điều tra |
| DAST coverage | Required actor-state cases | 31/40 | Chưa kiểm 9 cases |
| Findings triage | Classified alerts | 16/20 | 4 alerts còn pending |
| Remediation | Fixed verified among confirmed | 6/9 | 3 chưa verified theo định nghĩa |
| Evidence gaps | Critical missing cases | 2 | Chưa đủ chứng cứ cho phần quan trọng |
| Risk treatment | Valid accepted risks | 1 | Một rủi ro đã chấp thuận có thời hạn |
| Freshness | Last healthy scan for release | Old digest | Không dùng làm release evidence |

**Dữ liệu giả.** Giá trị `9/10` và `31/40` không tự thể hiện độ nghiêm trọng; hai gaps trọng yếu có thể làm release không đủ chứng cứ dù tổng đạt cao.

### Ba nguyên tắc thiết kế

1. Hiển thị **tử số/mẫu số** bên cạnh phần trăm, tên scope và thời điểm.
2. Tách **confirmed findings**, **unverified alerts** và **unknown surface** thành nhóm độc lập.
3. Không dùng màu xanh của `pipeline job success` để thay cho trạng thái **đủ bằng chứng cho security policy**.

### Khi không có dữ liệu

Nếu denominator chưa được tạo hoặc status thiếu, hiển thị **UNKNOWN/N/A với nguyên nhân**. Không dùng dấu gạch ngang mà người xem dễ hiểu là 0.

## 32. Quality gates CI/CD: chặn cả “sai vì không đo được”

Một quality gate trưởng thành không chỉ hỏi “có High alert không?”. Nó phải hỏi **liệu phép đo có đáng tin cho quyết định đang định thực hiện không**.

### Tầng 0 — Scope và dữ liệu an toàn

- Có được quyền scan đúng target/actor/operation không?
- Không có request ngoài scope, active scan trái phê duyệt hoặc side effects trái contract?
- Secrets, report raw và artifact outputs có quyền/retention an toàn?
- Nếu không, **dừng và phân loại SCOPE_VIOLATION/PUBLICATION_BLOCKED**, không tiếp tục tuyên bố PASS.

### Tầng 1 — Measurement integrity

- Tool binary/rule/query versions đã được xác định?
- Semgrep/CodeQL đã phân tích required language/module và mandatory rules?
- ZAP target, auth, discovery, passive queue và report đã hoàn tất?
- Critical actor-state cases đã tới và có đúng expected baseline?
- Có detector/scope/report schema incompatibility?
- Evidence có đúng artifact/commit/time window?
- Nếu fail, **SCAN_FAILED/SCAN_INCOMPLETE/REPORT_UNVERIFIED**.

### Tầng 2 — Finding/risk policy

- Có confirmed new critical/high violating policy không?
- Có confirmed issue quá SLA hoặc bị reopened?
- Có high alert pending mà policy yêu cầu review?
- Waiver có đúng scope/approver/expiry?
- Những critical gaps nào chưa có evidence?
- Có accepted residual risk chưa được cập nhật theo artifact mới?
- Nếu thiếu căn cứ, **REVIEW_REQUIRED** chứ không tự pass.

### Quy tắc ưu tiên trạng thái

Khi nhiều vấn đề cùng xuất hiện, không nên lấy **chỉ trạng thái cuối cùng của một job**. Nên lưu một tập reasons và hiển thị **priority + action**.

| Điều kiện | Primary decision | Reason giữ lại |
|---|---|---|
| Out-of-scope active request | `SCOPE_VIOLATION` | Các findings khác vẫn cần được lưu |
| Report có bearer token | `PUBLICATION_BLOCKED` | Không publish raw dù scan thành công |
| Required CodeQL module missing | `SCAN_INCOMPLETE` | Không tuyên bố 0 issues |
| ZAP all-401 | `SCAN_INCOMPLETE` | DAST protected coverage unknown |
| Confirmed critical issue | `BLOCK_SECURITY` | Cần remediation/risk decision |
| High alert pending | `REVIEW_REQUIRED` | Reviewer và deadline |
| Critical evidence gap | `REVIEW_REQUIRED` hoặc `BLOCK` theo policy | Không suy rủi ro thấp |
| Mọi điều kiện bắt buộc đạt | `PASS_WITHIN_SCOPE` | Vẫn có known limitations |

**Lưu ý:** nếu scan incomplete *và* có confirmed critical, cả hai lý do phải tồn tại. Một status chính không được khiến người đọc quên lý do còn lại.

## 33. Pseudocode cho evidence-aware gate

Mục tiêu là làm rõ tính **fail-closed**, không áp đặt một API cụ thể của Semgrep, CodeQL hay ZAP.

```javascript
// Educational pseudocode, not a production-ready policy engine.
// Every field must come from a trusted, schema-validated scan manifest.
function evaluateReleaseEvidence(input) {
  if (input === null || typeof input !== "object") {
    return { decision: "NOT_APPROVED", reasons: ["INVALID_METRICS_SCHEMA"] };
  }
  const reasons = [];

  // Unknown counts must never be interpreted as zero violations.
  const requiredCounts = [
    "confirmedPolicyViolations",
    "criticalEvidenceGaps",
    "highAlertsPendingReview",
    "expiredExceptions"
  ];
  for (const key of requiredCounts) {
    if (!Number.isInteger(input[key]) || input[key] < 0) {
      reasons.push("INVALID_OR_MISSING_METRIC:" + key);
    }
  }

  if (input.scopeViolation !== false) {
    reasons.push("SCOPE_VIOLATION_OR_UNKNOWN");
  }
  if (input.reportSanitized !== true) {
    reasons.push("PUBLICATION_BLOCKED");
  }
  if (input.scannerHealth !== "PASS" ||
      input.sastRequiredCoverage !== "PASS" ||
      input.dastRequiredCoverage !== "PASS") {
    reasons.push("SCAN_INCOMPLETE");
  }
  if (input.artifactMatchesRelease !== true) {
    reasons.push("EVIDENCE_STALE_OR_MISMATCHED");
  }
  if (input.confirmedPolicyViolations > 0) {
    reasons.push("BLOCK_SECURITY");
  }
  if (input.criticalEvidenceGaps > 0 ||
      input.highAlertsPendingReview > 0 ||
      input.expiredExceptions > 0) {
    reasons.push("REVIEW_REQUIRED");
  }

  if (reasons.length === 0) {
    return { decision: "PASS_WITHIN_SCOPE", reasons: [] };
  }
  return { decision: "NOT_APPROVED", reasons };
}
```

### Giới hạn cố ý của ví dụ

- `input` phải đến từ nguồn **được CI tin cậy**, không để PR author tự đặt `scannerHealth=PASS`.
- Cần schema validation cho kiểu dữ liệu, không dùng `undefined` làm 0 ngầm.
- Không thể phân loại severity/risk bằng một số alerts gốc chưa triage.
- `sastRequiredCoverage` và `dastRequiredCoverage` phải được tính từ inventory độc lập, không tự điền thủ công.
- Những exceptions có scope/expiry cần kiểm ở bước trước.
- Một dự án không có DAST-applicable surface phải có **reviewed N/A policy**, không tùy tiện PASS.
- Cần xác định trạng thái cho hệ thống mất kết nối, partial upload và report parser errors.
- **Không dùng sample code này nguyên xi làm compliance gate**; nó chỉ thể hiện nguyên tắc tích lũy reasons.

### Không đánh mất diagnostic trong CI

Nếu scanner fail nhưng vẫn cần thu báo cáo partial, orchestrator có thể tiếp tục **thu log hạn chế quyền**. Tuy nhiên required check cuối phải phản ánh `SCAN_INCOMPLETE`, không dùng `|| true`/`continue-on-error` để làm pipeline xanh giả.

## 34. Mẫu báo cáo release có trường “unknowns” bắt buộc

```yaml
# Schema nội bộ minh họa, KHÔNG phải output mặc định của scanners.
report_id: SEC-EFFECTIVENESS-RELEASE-010
service: orders-platform
release_ref: release-candidate-R1
source_commit: approved-commit-X
deploy_digest: approved-staging-digest-Y
as_of: "YYYY-MM-DDTHH:MM:SSZ"
scanners:
  semgrep:
    version_ref: pinned-version
    rules_ref: approved-rules-revision
    scan_health: PASS
    required_modules: 10
    verified_modules: 9
    rule_coverage_health: PASS
  codeql:
    version_ref: pinned-version
    query_suite_ref: approved-suite-revision
    database_build_health: PARTIAL
    missing_modules:
      - shared-security
  zap:
    image_ref: pinned-image-digest
    scan_mode: baseline-passive
    environment: isolated-staging
    scan_health: PASS
    auth_health: PARTIAL
    required_actor_state_cases: 40
    verified_cases: 31
    active_scan: NOT_AUTHORIZED
findings:
  detected_alerts: 20
  confirmed_open: 3
  fixed_verified: 6
  false_positive_verified: 7
  needs_verification: 4
evidence_gaps:
  - id: GAP-001
    title: "CodeQL shared-security module not fully extracted"
    owner: backend-security
    deadline: "YYYY-MM-DD"
  - id: GAP-002
    title: "Buyer-B cross-owner order tests not executed"
    owner: api-security-qa
    deadline: "YYYY-MM-DD"
risk_register:
  accepted_risks_valid: 1
  expired_exceptions: 0
publication:
  raw_evidence: restricted
  sanitized_summary: READY
release_decision:
  state: NOT_APPROVED
  reasons:
    - SCAN_INCOMPLETE
    - CRITICAL_EVIDENCE_GAPS
```

Tất cả dữ liệu là **giả lập**. Không giả rằng các trường như `rule_coverage_health` hoặc `verified_cases` là chỉ số tự động do công cụ nào đó xuất ra. Đây là **kết quả tổng hợp có owner và contract riêng**.

### Kiểm tra consistency trước khi công bố

- Tập findings có thể có nhiều trục trạng thái; các count phải cùng nghĩa và tránh double count.
- `confirmed_open`, `fixed_verified`, `false_positive_verified`, `needs_verification` trong ví dụ được thiết kế thành những nhóm disjoint để minh họa; thực tế cần mô hình hóa canonical records.
- Health `PASS` của Semgrep không làm CodeQL `PARTIAL` trở thành PASS.
- DAST `scan_health: PASS` có thể cùng tồn tại với `auth_health: PARTIAL`; release **vẫn không được coi đủ evidence**.
- `active_scan: NOT_AUTHORIZED` không tự là fail nếu passive-only profile được phê duyệt; phải nêu những kỹ thuật **chưa được kiểm do active không chạy**.
- `NOT_APPROVED` là quyết định do policy ví dụ, không phải release state mặc định của các tools.

## 35. Case study A — “0 Critical alerts” trong khi quét bỏ sót module

### Bối cảnh giả lập

Một service Java/Spring có 8 modules. CodeQL được chạy với query suite đã được duyệt; báo cáo kết luận không có critical alerts.

**Khi đối chiếu metadata:**

```text
Required modules: 8
Modules properly extracted: 7
Missing module: shared-security
CodeQL queries executed: yes, on extracted database
Alert count: 0 critical
Source commit: X
Tool job exit: 0
```

### Vì sao dashboard có thể gây hiểu nhầm?

- `job exit 0` nói rằng lệnh đã hoàn tất, không đảm bảo database có mọi module.
- Query chỉ có thể báo theo model/scope mà nó nhìn thấy.
- Module `shared-security` có thể chứa wrappers cho auth, validation, logging, token generation.
- Nếu scanner dùng build mode không quan sát generated source, một đường logic có thể vắng.
- Việc thiếu module không chứng minh có lỗ hổng; nó chứng minh **chưa đủ evidence**.

### Kết luận đúng

> “CodeQL không báo critical trong bảy module đã phân tích theo suite P. Module shared-security chưa được trích xuất đúng, nên hiện chưa có CodeQL evidence cho các flows qua module đó. Tạo GAP-001, owner backend-security, yêu cầu sửa database build/extraction và kiểm regression fixtures trước khi dùng kết quả cho release.”

### Bài học

**Cảnh báo bằng 0 và phạm vi đủ hai chiều khác nhau.** Không gọi module thiếu “false positive”, cũng không gán một CVSS severity cho lỗ hổng chưa xác định.

## 36. Case study B — ZAP 0 alerts vì chỉ truy cập được trang đăng nhập

### Bối cảnh giả

Staging có 32 role-state cases quan trọng. ZAP Baseline chạy thành công, passive queue drained, xuất report không alerts High.

```text
Target artifact: correct
ZAP process: success
Passive scan queue: drained
Authenticated login: failure
Required role-state cases reached: 2/32
Observed pages: /login, /public/catalog
High alerts: 0
```

### Phân tích

Một run có thể **healthy ở mức process** nhưng **incomplete về nhiệm vụ kiểm chứng**.

- Có đúng target không? Có.
- Có gửi HTTP traffic không? Có.
- Có quan sát private endpoints theo buyer/support roles không? Không.
- Có bằng chứng rằng BOLA/CSRF/session policies được bảo vệ không? Không.
- Có thể kết luận thiếu vài header trên public catalog nếu được quan sát đúng không? Có, theo scope.
- Có được tuyên bố “DAST PASS toàn ứng dụng” không? Không.

### Hành động

1. Khôi phục account/credential fixtures mà không lộ secret.
2. Test own-object ALLOW để chứng minh session hoạt động.
3. Kiểm actor/object/state inventory có test oracle.
4. Chạy lại passive scan trên staging được phép, không bật active mặc định.
5. Đo `verified_cases` từ valid requests, không chỉ ZAP URL count.
6. Chốt `SCAN_INCOMPLETE + AUTH_FAILURE` cho run cũ, giữ evidence và run ID.
7. Nêu rõ active-specific risk classes vẫn **không được thử** trong passive-only profile.

### Bài học

**Một passive queue rỗng có thể chỉ chứng minh không còn message chờ xử lý; nó không chứng minh bề mặt đáng kiểm đã được tiếp cận.**

## 37. Case study C — “100% đã review” nhưng còn hai confirmed risks

### Dữ liệu giả

Một service có 12 alerts được ghi trong backlog; 12 alerts đều đã có reviewer.

| Nhóm kết luận | Số |
|---|---:|
| False positive có bằng chứng | 5 |
| Fixed verified | 3 |
| Confirmed open | 2 |
| Accepted risk còn hạn | 2 |
| **Tổng** | **12** |

### Báo cáo trung thực

- `review coverage = 12/12 = 100%` nếu đây là tất cả eligible alerts.
- `fixed verified = 3/12` không phải “remediation 25%” theo nghĩa đúng cho mọi rủi ro, vì 5 alerts là FP, 2 accepted risks và còn 2 confirmed open.
- Những **confirmed open** chưa được sửa.
- Những **accepted risks** vẫn có tác động có thể xảy ra và cần theo dõi expiry.
- Tất cả tỉ lệ chỉ nói về **12 alerts đã được ghi**, không biết vùng scanner chưa kiểm.
- Nếu dashboard không cho biết accepted risk và open, “100% Reviewed” dễ khiến stakeholder suy sai.

### Nên hiển thị

```text
Alerts eligible for review: 12
Review decisions recorded:  12 / 12 (100%)
Verified false positives:     5
Fixed and independently verified: 3
Confirmed and open:           2
Accepted residual risks:      2
Coverage/evidence gaps:       tracked separately
Release:                      based on risk policy, not review %
```

### Bài học

**Review completion là metric về quy trình ra quyết định, không phải metric về việc mọi rủi ro đã biến mất.**

## 38. Bài thực hành: biến dashboard “100% xanh” thành báo cáo có căn cứ

**Bối cảnh giả:** Hệ thống `orders-platform` gồm backend Spring Java, frontend React, REST API và hai tenants. Semgrep/CodeQL chạy trong CI, ZAP Baseline chạy trên staging. Dữ liệu được cung cấp là giả định, không phải kết quả từ repo thực.

### Nhiệm vụ 1 — Lập inventory

| Phạm vi | Required | Verified |
|---|---:|---:|
| Source modules | 10 | 9 |
| Mandatory SAST rule/query groups | 12 | 11 |
| DAST method-route-actor-state cases | 40 | 31 |
| Protected ALLOW controls | 8 | 6 |
| Report adapters | 3 | 3 |

Viết **mẫu số có nguồn** cho mỗi hàng. Không tự gọi coverage 90% của source là coverage 90% của mọi vulnerabilities.

### Nhiệm vụ 2 — Tính và diễn giải metric

- Source coverage: `9/10 = 90%`.
- Mandatory detector group execution: `11/12 ≈ 91,7%`.
- DAST required cases: `31/40 = 77,5%`.
- Protected ALLOW controls: `6/8 = 75%`.
- Report adapters: `3/3 = 100%`, nhưng không đồng nghĩa report không lộ secrets nếu chưa sanitize.

Ghi rõ **phần chưa đủ** và lý do số đó không chứng minh security.

### Nhiệm vụ 3 — Phân loại alerts

Giả sử Semgrep/CodeQL/ZAP tạo 20 canonical alerts:

| Trạng thái | Số |
|---|---:|
| Confirmed | 8 |
| False positive đã xác minh | 7 |
| Inconclusive/needs review | 5 |
| **Tổng** | **20** |

Hãy trả lời:

1. Có thể tính review completion không? Nếu `confirmed`/`FP` đã được review: `(8+7)/20=75%`.
2. Có thể gọi `7/20=35%` là overall false positive rate không? **Không**.
3. Trong 15 alerts đã phân loại, tỷ lệ observed FP share? `7/15≈46,7%`; phải ghi mẫu và selection bias.
4. Có thể tính recall? **Không**, vì chưa có FN/TN trên tập có nhãn đầy đủ.
5. Năm inconclusive được cho là “không nguy hiểm” chưa? **Không**.

### Nhiệm vụ 4 — Viết evidence gaps

Tạo ít nhất bốn records:

- Module `shared-security` chưa được CodeQL extraction.
- Required query group về sensitive logging không chạy.
- ZAP chưa kiểm buyer-B cross-tenant object.
- Một trong hai auth ALLOW control không hoạt động.

Với mỗi gap, ghi **security invariant, scope, reason, owner, action, deadline, evidence ref và recheck trigger**.

### Nhiệm vụ 5 — Viết release decision

Chọn trạng thái theo policy giả định:

- `PASS_WITHIN_SCOPE` chỉ khi mandatory source/rule/routes/controls đạt và findings policy không vi phạm.
- `SCAN_INCOMPLETE` nếu required module/role-state chưa có evidence.
- `REVIEW_REQUIRED` nếu critical gaps hoặc high alerts pending.
- `BLOCK_SECURITY` nếu confirmed new risk vi phạm policy.
- Không tự thêm active ZAP để tăng coverage khi chưa có phép.

Với dữ liệu hiện tại, báo `SCAN_INCOMPLETE / REVIEW_REQUIRED`, không PASS.

### Nhiệm vụ 6 — Lập summary không chứa secrets

```yaml
exercise_id: EFFECTIVENESS-METRICS-010
state: DESIGN_ONLY
source_artifact: approved-lab-snapshot
health:
  semgrep: TO_VERIFY
  codeql: PARTIAL
  zap: PARTIAL
coverage:
  sast_source_modules:
    verified: 9
    required: 10
  mandatory_rule_groups:
    verified: 11
    required: 12
  dast_actor_state_cases:
    verified: 31
    required: 40
findings:
  confirmed: 8
  verified_false_positive: 7
  inconclusive: 5
known_risks: REQUIRES_OWNER_REVIEW
evidence_gaps:
  - gap-id-to-create-1
  - gap-id-to-create-2
  - gap-id-to-create-3
  - gap-id-to-create-4
release_decision: NOT_APPROVED
raw_evidence: restricted
```

**`DESIGN_ONLY` không có nghĩa các tool đã chạy.** Tài liệu nộp cần câu diễn đạt **không kết luận vượt phạm vi** và một kế hoạch đóng gaps có người chịu trách nhiệm.

## 39. Câu hỏi tự kiểm tra

1. **Scanner báo 0 findings có chứng minh không có lỗ hổng?** Không; chỉ là không phát hiện theo detector và phạm vi đã thực hiện.
2. **Job exit 0 khác coverage PASS ở đâu?** Một cái là hoàn tất kỹ thuật, cái kia phải xác minh mẫu số đối tượng cần kiểm.
3. **`NO_FINDING_WITHIN_SCOPE` khác `SAFE_FOR_TESTED_INVARIANT`?** Một bên không phát hiện, bên kia có bằng chứng kiểm một invariant cụ thể.
4. **Một test nhận 401 vì token hết hạn có chứng minh BOLA an toàn?** Không; auth setup chưa hợp lệ.
5. **Residual risk là gì?** Rủi ro còn lại sau khi xem xét kiểm soát trong một threat model/scope.
6. **Unknown risk có thể tự được gán Low vì chưa có alert?** Không.
7. **Measurement contract phải nêu gì?** Câu hỏi, scope, numerator, denominator, thu thập, validity, unknown, owner, freshness.
8. **Mẫu số từ spider-discovered URLs có luôn đủ?** Không; spider có thể bỏ routes.
9. **Khi mẫu số bằng 0, có nên hiển thị 100% coverage?** Không; N/A hoặc reviewed not-applicable với giải thích.
10. **Một route có bao nhiêu cases?** Có thể nhiều: method, actor, tenant, state và input.
11. **Semgrep quét đủ files nhưng ruleset sai language có nghĩa đủ bảo mật?** Không.
12. **CodeQL build/extraction missing module gây kết quả gì?** Coverage gap, không là bằng chứng module an toàn.
13. **Query suite đổi có thể làm alert count khác dù code không đổi?** Có.
14. **ZAP Baseline không active có chứng minh không có SQLi/BOLA?** Không.
15. **Passive queue drained có đồng nghĩa route inventory đủ?** Không.
16. **Spider/DAST discovery có gửi request thật?** Có; cần scope/safety.
17. **TP là gì?** Detector báo positive và ground truth của fixture xác nhận issue.
18. **FN có thể suy trực tiếp từ 0 findings không?** Không; cần test độc lập/nhãn thực.
19. **Precision tính thế nào trên bộ có nhãn?** `TP/(TP+FP)` khi mẫu số khác 0.
20. **Recall tính thế nào?** `TP/(TP+FN)` khi biết FN.
21. **FPR có cùng nghĩa FP share trong alerts?** Không; `FP/(FP+TN)` khác `FP/(TP+FP)`.
22. **Một mẫu chỉ chọn High alerts có đại diện toàn bộ alerts?** Không chắc; có selection bias.
23. **Quan sát 5/5 đúng có chứng minh precision 100% trên toàn sản phẩm?** Không.
24. **Một số recall từ positive fixtures có đại diện toàn production?** Không, chỉ cho suite đó.
25. **Hai scanner cùng tìm 4 findings có thể tính số lỗ hổng ẩn bằng phép cộng trừ đơn giản?** Không; tính độc lập và coverage không được chứng minh.
26. **E1/E2/E3 có là tiêu chuẩn chính thức của tất cả công cụ?** Không; đó là rubric nội bộ để đánh giá evidence.
27. **Evidence gap có giống vulnerability confirmed?** Không; một bên là thiếu phép đo, bên kia là vấn đề đã xác minh.
28. **Gap priority cao có đồng nghĩa lỗ hổng Critical đã xác nhận?** Không.
29. **Một accepted-risk waiver có che vùng authZ chưa được kiểm?** Không nếu ngoài scope.
30. **TTT, TTF và TTV có cùng đồng hồ?** Không; milestones khác nhau.
31. **Chỉ đo time-to-fix trên các issues đã đóng có rủi ro gì?** Bỏ quên open issues lớn tuổi, selection/censoring bias.
32. **100% review nghĩa 100% fixed?** Không; accepted risk và confirmed open vẫn có thể tồn tại.
33. **Alert biến mất sau khi tắt rule có phải fixed verified?** Không.
34. **New-by-detector có thể là lỗi thật trong code cũ?** Có; vẫn cần triage/remediate.
35. **Có thể cộng 90% SAST và 80% DAST thành coverage 170%?** Không; mẫu số khác nhau.
36. **Tool confidence High có nghĩa 99% exploit probability?** Không mặc định.
37. **Một scan hôm qua trên artifact cũ có hợp lệ cho release hôm nay không?** Không nếu không tương ứng artifact/contract.
38. **Khi raw report parser lỗi, có nên trả 0 findings?** Không; `REPORT_UNVERIFIED`.
39. **Nếu scan incomplete và có confirmed critical, nên giữ lý do nào?** Cả hai: coverage thiếu và critical policy violation.
40. **Dashboard an toàn cần hiển thị gì ngoài alerts?** Health, coverage, findings verified, accepted risks, gaps, freshness, provenance.
41. **Cách viết tốt về rủi ro chưa có bằng chứng?** Nêu cụ thể invariant, phạm vi, điều chưa biết, reason, owner, deadline, test tiếp.
42. **Mục tiêu của bài này là gì?** Báo cáo đúng những gì đã kiểm, chưa kiểm và chưa thể kết luận để quyết định dựa trên evidence.

## 40. Checklist kiểm toán báo cáo hiệu quả SAST/DAST

- [ ] Có measurement contract cho từng KPI đang ảnh hưởng release.
- [ ] Mỗi KPI có câu hỏi quản trị và ý nghĩa quyết định rõ.
- [ ] Có nguồn/phê duyệt inventory dùng làm mẫu số độc lập với scanner discovery.
- [ ] Tử số chỉ tính các đối tượng có evidence đúng điều kiện.
- [ ] Mẫu số bằng 0 được hiển thị N/A/reviewed not-applicable, không tự là 100%.
- [ ] Có commit, image digest, environment và time window tương ứng phép quét.
- [ ] Có tool version, Semgrep ruleset, CodeQL query suite, ZAP plan/add-ons.
- [ ] Có scan health về parser, extraction, authentication, discovery và reporting.
- [ ] Các source modules/languages quan trọng có bằng chứng được phân tích.
- [ ] CodeQL build modes và generated-source limitations được ghi nếu liên quan.
- [ ] Mandatory detectors/rules/queries được bật và chạy hết.
- [ ] Mọi skipped source/query hoặc timeout được báo là coverage gap.
- [ ] SAST file/module coverage không bị suy thành vulnerability coverage.
- [ ] DAST inventory theo method-route-actor-object-state được quản lý bởi owner.
- [ ] Có test ALLOW hợp lệ trước các DENY authorization assertions.
- [ ] Auth failure/all-401 không bị tính thành protected-route security PASS.
- [ ] ZAP Baseline/passive khác active; lớp chưa kiểm phải được ghi rõ.
- [ ] Discovery gửi requests nằm trong approved scope và rate budget.
- [ ] Passive queue completion không bị hiểu nhầm là all-route coverage.
- [ ] Không suy mọi loại SQLi/XSS/BOLA đều được generic scanner phát hiện.
- [ ] Có positive/negative/failure controls cho detectors/security invariants ưu tiên.
- [ ] Test fixtures dùng dữ liệu giả và không gây side effects ngoài phạm vi.
- [ ] Có phân loại TP/FP/FN/TN chỉ khi ground truth/corpus hợp lệ.
- [ ] FP share trong reviewed alerts không bị gọi nhầm statistical FPR.
- [ ] Recall không được công bố nếu chưa có FN/ground truth đủ.
- [ ] Sample selection và selection bias được nêu rõ.
- [ ] Không gán confidence của tool thành exploit probability không có căn cứ.
- [ ] Có phân loại CONFIRMED/FP/INCONCLUSIVE/NOT_TESTED/SCAN_INCOMPLETE rõ.
- [ ] Review coverage và remediation outcomes được tách trên dashboard.
- [ ] Confirmed findings, accepted risks và unknowns không bị đếm trùng.
- [ ] Có evidence gap register độc lập với vulnerability backlog.
- [ ] Gaps chứa invariant, scope, reason, owner, deadline và bằng chứng cần thu.
- [ ] Priorities của gap không bị trình bày như CVSS đã xác minh.
- [ ] Accepted risks có scope, approver, compensating controls và expiry.
- [ ] Các SLA/TTT/TTF/TTV có định nghĩa mốc thời gian rõ và tính cả open items.
- [ ] Không đóng fixed vì alert biến mất do scope/query/rule thay đổi.
- [ ] New-by-code, new-by-detector và new-by-coverage được tách.
- [ ] Không cộng phần trăm SAST với DAST thành một tỷ lệ vô nghĩa.
- [ ] Báo cáo có as-of time, scan freshness và artifact relevance.
- [ ] CI gate phân biệt security violation, pending review và incomplete evidence.
- [ ] Có lý do khi nhiều gate violations cùng tồn tại; không xóa reason phụ.
- [ ] Unknown/unsupported schema không tạo số findings bằng 0 giả.
- [ ] Dashboard hiển thị mẫu số, N/A, unknown, owner và action next.
- [ ] Raw SAST/DAST reports chứa source/HTTP details được lưu restricted.
- [ ] Sanitized summaries chỉ giữ safe allowlist fields và references.
- [ ] Đã xử lý secrets/PII nếu vô tình xuất hiện trong logs/artifacts.
- [ ] Mỗi kết luận được nối về tool output, testcase và reviewer quyết định.
- [ ] Người phê duyệt có thể phân biệt “không có alerts” với “chưa có evidence”.
- [ ] Kết luận không vượt quá service/commit/role/state/threat model đã kiểm.
- [ ] Có lịch review lại khi route/rule/build/browser/authorization đổi.
- [ ] Chưa thực hiện Content QA chuyên môn STEP 6; bài không thay policy AppSec nội bộ.

## 41. Tài liệu tham khảo và giới hạn khi vận dụng

Các tài liệu chính thức sau cung cấp nền tảng để người học **kiểm tra hành vi công cụ đang dùng**. Không xem các ví dụ trong bài là thông số mới nhất của một phiên bản bất kỳ:

- **CodeQL scanning, supported languages và mô hình phân tích:** https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-code-scanning
- **CodeQL query suites (default, security-extended):** https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-query-suites
- **CodeQL build modes cho compiled languages:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages
- **Semgrep rules, source selection và CLI:** https://semgrep.dev/docs/
- **Semgrep rule testing:** https://semgrep.dev/docs/writing-rules/testing-rules/
- **OWASP ZAP Baseline Scan, passive mode và exit codes:** https://www.zaproxy.org/docs/docker/baseline-scan/
- **ZAP automation và packaged scans:** https://www.zaproxy.org/docs/docker/ và https://www.zaproxy.org/docs/automate/automation-framework/
- **OWASP Web Security Testing Guide:** https://owasp.org/www-project-web-security-testing-guide/
- **OWASP Application Security Verification Standard:** https://owasp.org/www-project-application-security-verification-standard/
- **OWASP SAMM (mô hình bảo mật phần mềm ở cấp tổ chức):** https://owaspsamm.org/

Các quy ước như `PASS_WITHIN_SCOPE`, `EVIDENCE_GAP`, `E0–E5`, `Measurement Contract` và sơ đồ dashboard trong bài là **cách tổ chức đo lường để thực hành**, không phải enum/status thống nhất được Semgrep/CodeQL/ZAP xuất ra. Đội cần đối chiếu phiên bản, scope, detector limitations và quy định kiểm thử của mình trước khi triển khai.

**Kết luận:** Chất lượng đo lường DevSecOps không nằm ở việc cố có **0 cảnh báo** hay **100% màu xanh**, mà ở khả năng nói chính xác **công cụ đã kiểm gì, bằng phương pháp nào, trên artifact/actor/state nào, phát hiện gì, đã xác minh gì và còn phần nào chưa có chứng cứ**. SAST với **Semgrep/CodeQL** giúp phân tích code và mô hình source–sink; DAST với **ZAP** bổ sung HTTP/runtime behavior. Cả hai chỉ có ý nghĩa khi gắn với **mẫu số độc lập, scan health, expected/observed controls, evidence lineage và risk ownership**. Một báo cáo nêu rõ giới hạn, unknowns và kế hoạch thu hẹp chúng sẽ hữu ích hơn một bảng điểm tuyệt đối nhưng không thể kiểm chứng; đó cũng là nền tảng để CI/CD ra quyết định release trung thực, có trách nhiệm và có thể kiểm toán.
