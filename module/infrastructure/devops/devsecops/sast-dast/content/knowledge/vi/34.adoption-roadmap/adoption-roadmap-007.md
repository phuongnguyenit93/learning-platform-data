# Chuẩn hóa quy tắc, mẫu cấu hình và tài liệu vận hành dùng chung

## Mục tiêu bài học và vị trí trong lộ trình áp dụng

Một tổ chức có 12 đội phát triển, 35 repositories và ba cách tích hợp bảo mật khác nhau. Nhóm A dùng Semgrep với bộ quy tắc riêng, nhóm B bật CodeQL nhưng không quản lý query pack, nhóm C chạy OWASP ZAP trên staging. Sau một tháng, cùng một lỗi SQL injection được báo ở nhóm A nhưng không xuất hiện trong báo cáo nhóm B; một pipeline báo “pass” vì scanner không nạp được rule; một đợt ZAP chạy nhầm tài khoản và chỉ thấy trang đăng nhập. Mỗi nhóm lại dùng một tên severity và một cách suppress alert khác nhau.

**Vấn đề không chỉ là thiếu công cụ.** Tổ chức thiếu một **hợp đồng vận hành dùng chung**: dùng những quy tắc nào, versions nào, quét phạm vi nào, thế nào là một assessment hợp lệ, khi nào phải chặn phát hành, ai được phép đổi cấu hình và khi có sự cố phải làm gì. Không thể mở rộng DevSecOps bền vững bằng cách yêu cầu từng đội tự sao chép ba file YAML và hy vọng chúng luôn giống nhau.

Bài thuộc chương **Lộ trình áp dụng**, module **DEVSECOPS_SAST_DAST**. Theo phạm vi module, người học cần **phân biệt SAST với DAST, xác minh kết quả và vận dụng Semgrep, CodeQL, OWASP ZAP trong CI/CD và triển khai thực tế**. Trọng tâm bài này là thiết kế và quản trị **quy tắc (rules/queries), mẫu cấu hình (templates/profiles) và tài liệu vận hành (runbooks/playbooks) dùng chung** để nhiều nhóm áp dụng nhất quán mà vẫn tôn trọng khác biệt về ngôn ngữ, hệ thống, quyền kiểm thử và mức rủi ro.

Sau khi học, người đọc có thể:

1. Xác định **mẫu chuẩn tối thiểu** và **ngoại lệ có kiểm soát** khi áp dụng SAST/DAST cho nhiều đội.
2. Phân biệt **rule/query detection**, **tool configuration**, **risk/gating policy**, **CI workflow** và **operational procedure** để không trộn trách nhiệm.
3. Thiết kế **rule catalog và versioned policy-as-code** có owner, metadata, tests, changelog, approvals và rollback.
4. Chuẩn hóa tối thiểu một bộ **Semgrep rules + fixtures**, **CodeQL query/config profile**, **ZAP staging automation profile** với giới hạn phiên bản và bảo mật rõ ràng.
5. Xác định **bộ trường dữ liệu chung** cho scan quality, source/build/deployment provenance, normalized findings, reviewer verdict và exception.
6. Xây reusable CI checks cho **PR, main, release và approved staging**, không biến scanner outage thành zero findings.
7. Soạn **runbooks** cho onboarding, triage TP/FP/Unknown, scanner failure, authorized DAST, release risk decision và rollback.
8. Áp dụng **thử nghiệm có kiểm soát, shadow rollout, metrics, maturity gates và owner sign-off** để đưa chuẩn chung tới nhiều repos.
9. Giải thích vì sao **chuẩn hóa không đồng nghĩa một policy cứng cho mọi hệ thống**, và vì sao mọi ngoại lệ phải theo quy trình.

> **Phạm vi và nguyên tắc an toàn:** Tên dịch vụ, cấu hình, file tree, versions, chỉ số và số liệu trong bài là **minh họa**, không phải dữ liệu của một hệ thống thật. Các khối mang nhãn *internal schema/pseudocode* không được coi là cấu hình chạy trực tiếp của Semgrep, CodeQL, ZAP hoặc GitHub/GitLab CI. Với khối gần cú pháp sản phẩm, phải kiểm chứng **tool version, engine, add-ons, plan/license, API và runner environment**. DAST chỉ chạy trên tài sản được phép theo **Rules of Engagement (ROE)**, ưu tiên isolated staging/fixtures, không dùng tài khoản hoặc dữ liệu khách hàng thật. Không tự nâng scan depth, active payloads hoặc quyền CI chỉ vì mẫu cấu hình có sẵn.

## 1. Vì sao chuẩn hóa là điều kiện để nhân rộng DevSecOps?

### 1.1. Ba tình trạng của chương trình bảo mật

| Giai đoạn | Biểu hiện | Hạn chế |
| --- | --- | --- |
| **Tự phát** | Mỗi repo cài scanner và tự chọn rules | Không biết coverage, policy khác nhau, khó bảo trì |
| **Có mẫu nhưng sao chép** | Copy-paste workflow và ignore rules giữa repos | Drift khi một đội sửa, thiếu ownership/version |
| **Quản trị tập trung có mở rộng** | Approved templates/rulepacks, version pins, exceptions, evidence, runbooks | Cần governance và capacity để duy trì |

Đích đến là **một hệ thống có thể giải thích và tái tạo được quyết định**: vì sao một PR bị chặn, code nào được quét, rule/query nào chạy, kết quả đã được ai xác minh, và vì sao một ngoại lệ được chấp nhận.

### 1.2. Một “chuẩn chung” tốt có những đặc tính gì?

- **Đủ mạnh:** luôn có checks nền tảng cho trust boundaries và security-sensitive source.
- **Đủ rõ:** tool owners, service owners và risk approvers hiểu phải làm gì.
- **Đủ linh hoạt:** Java/Spring khác JavaScript SPA; API có authentication khác static site.
- **Có thể kiểm chứng:** mọi rule có fixtures, mọi scan có quality contract, mọi pipeline có failure tests.
- **Có thể bảo trì:** config có version, changelog, deprecation và rollback.
- **Có thể audit:** result gắn source revision, rule revision và decision owner.
- **An toàn:** quyền scan, CI tokens, report retention, DAST ROE đều nằm trong governance.

**Không phải** cứ cùng một YAML hoặc cùng một scan schedule cho mọi repo thì chương trình đã chuẩn hóa.

### 1.3. Tám anti-pattern phổ biến

1. “Copy file từ repo tốt nhất” nhưng không pin version hoặc quản lý cập nhật.
2. Một `.semgrepignore` được chia sẻ làm ẩn source nhạy cảm mà không review.
3. “Chỉ cần Semgrep exit 0” dù ruleset không nạp hoặc chưa scan hết source.
4. CodeQL database thiếu module nhưng alert count giảm và được gọi là tiến bộ.
5. ZAP baseline không đăng nhập được nhưng được báo “protected API clean”.
6. Severity mapping thay đồng thời với rulepack nhưng không ghi revision.
7. Suppressions có hiệu lực vô thời hạn, không có owner/reason.
8. Runbook chỉ có câu “hỏi nhóm security” khi scanner lỗi ngay trước release.

### 1.4. Chuẩn hóa đo được bằng gì?

Ví dụ các mục tiêu **nội bộ**: tỷ lệ repositories dùng reviewed baseline, tỷ lệ required scans hợp lệ, thời gian onboard một service, số config drifts không phê duyệt, tuổi của waiver, số critical TP regressions do rule upgrade, và thời gian khôi phục scanner. Những KPI này phải tính theo **planned obligations và scope**, không chỉ số runs đã thành công.

## 2. Tách năm lớp trách nhiệm để tránh một file YAML làm tất cả

### 2.1. Kiến trúc tham chiếu

~~~mermaid
flowchart TD
    A["Security standards and ownership"] --> B["Rule/query catalog"]
    A --> C["Profiles and tool configuration"]
    A --> D["Risk and release policies"]
    B --> E["Reusable CI checks / controlled runners"]
    C --> E
    D --> F["Quality and security gate evaluator"]
    E --> G["Versioned raw reports + diagnostics"]
    G --> H["Normalizer + finding registry"]
    H --> F
    F --> I["PR/release decision + audit"]
    G --> J["Operations runbooks + triage"]
    H --> J
    J --> K["Fix verification / rule tuning"]
    K --> B
~~~

### 2.2. Mỗi lớp trả lời một câu hỏi

| Lớp | Câu hỏi | Ví dụ artifact |
| --- | --- | --- |
| **Rule/query** | Tìm hành vi hoặc code pattern nào? | Semgrep rule, CodeQL query pack |
| **Tool profile** | Chạy ở mode/scope nào? | Language/build, ZAP context, scan budget |
| **Security/risk policy** | Findings nào cần review/block/accept? | Severity mapping, SLA, release gate |
| **Execution template** | Chạy khi nào, ai có quyền và lưu evidence ra sao? | CI workflow, runner image, SARIF export |
| **Runbook** | Khi cảnh báo, tool lỗi hay waiver hết hạn thì làm gì? | Triage, rollback, incident escalation |

Điều quan trọng: **đổi rule để giảm false positives** và **đổi severity threshold để tăng PR pass rate** là hai thay đổi hoàn toàn khác nhau; phải review/đo lường riêng.

### 2.3. Source of truth và nơi tiêu thụ

Mỗi rule/query/policy chỉ nên có **một nguồn chuẩn được quản trị** (canonical approved revision). Các repos tham chiếu version immutable/pinned, không tự fork tùy tiện. Một số dự án có đặc thù có thể dùng **đúng cơ chế extension và exception** đã định nghĩa.

Khái niệm:

~~~text
Approved central revisions
    ├── Semgrep catalog + tested rule packs
    ├── CodeQL config/query pack references
    ├── ZAP staging profiles + allowed ROE constraints
    ├── Gate/exception policy with schema and tests
    └── SOP/runbooks + ownership + change log
              ↓
Consumers: API repo / frontend repo / monorepo / release CI
              ↓
Version-pinned scan evidence and policy decision
~~~

Đây là **sơ đồ tham chiếu**, không phải yêu cầu tạo thêm những file nằm ngoài bài được giao.

### 2.4. Chuẩn hóa input, nhưng phân tách output

Không nhập mọi result thành một số `total_vulnerabilities`:

- Semgrep/CodeQL: source/code/build coverage và static candidates.
- ZAP: observed routes, authenticated context và runtime findings trong ROE.
- CI quality: scanner execution, completeness, report freshness.
- Reviewer: TP/FP/Unknown và canonical case.
- Governance: risk acceptance/waiver/expiry/release decision.

Một source finding có thể trùng root cause với runtime evidence, nhưng **không được double-count** remediation case hoặc giả vờ hai công cụ có cùng coverage.

## 3. Xây asset inventory và ma trận hỗ trợ trước khi phân phối template

### 3.1. Một catalog tài sản cần thông tin gì?

~~~yaml
# INTERNAL ASSET INVENTORY SCHEMA — ví dụ, không phải native scanner config.
asset:
  id: "checkout-api"
  team: "checkout"
  service_owner: "checkout-lead"
  security_contact: "appsec-owner"
  repo: "synthetic-checkout-repository"
  languages: ["java"]
  frameworks: ["spring-boot"]
  deployment_type: "containerized-api"
  business_criticality: "HIGH"
  exposure: "internet-facing"
  data_classification: "customer-data"
  security_surfaces:
    - "authN"
    - "object-authorization"
    - "payment"
  expected_sast_modules: ["api", "domain", "payment"]
  required_controls: ["semgrep-pr", "codeql-full", "staging-dast"]
  zap_roes_ref: "approved-staging-scope-id"
  policy_baseline: "security-baseline-v1"
~~~

Không lưu secrets hoặc real user credentials ở asset catalog. Một `zap_roes_ref` là tham chiếu đến quyết định cho phép có chủ sở hữu, **không tự cấp phép scan**.

### 3.2. Ma trận khả năng theo môi trường

| Khả năng | Java/Spring API | JS/SPA | Batch worker | Ghi chú |
| --- | --- | --- | --- | --- |
| Semgrep source rules | Thường có giá trị | Thường có giá trị | Tùy language | Xác minh engine/mode |
| CodeQL extraction/query | Build-specific | Build-specific | Tùy support | Cần language/build database |
| ZAP passive HTTP | Khi API reachable | Khi UI/HTTP reachable | Có thể không áp dụng | Không phải source scan |
| ZAP authenticated journey | Khi có ROE/test role | Khi có ROE/browser | Thường N/A | Scope và auth baselines |
| ZAP active | Chỉ theo ROE riêng | Chỉ theo ROE riêng | Thường N/A | Có side effects |
| Full CI quality contract | Required | Required | Required | Cần scope/provenance |

**N/A có lý do** khác **NOT_EVALUATED**. Một batch job không có HTTP surface không cần bị ép chạy ZAP chỉ để tất cả repos cùng số lượng tool.

### 3.3. Bốn trạng thái capability

~~~text
SUPPORTED             → đã thử trên version/runner hiện có
CONDITIONALLY_SUPPORTED → cần add-on/build/plan/config cụ thể
NOT_SUPPORTED         → chưa thể thực hiện với environment đó
NOT_TESTED            → chưa có evidence xác nhận
~~~

Đừng nói “CodeQL Java được phủ” nếu chỉ cài extension nhưng chưa extract được một module; đừng nói “ZAP API auth supported” khi runner chưa chạy được positive login baseline.

### 3.4. Chọn minimal, enhanced và specialized profiles

| Profile | Thành phần chuẩn | Khi dùng |
| --- | --- | --- |
| **Minimal** | SAST cơ bản, full periodic coverage, quality checks | Repo mới, rủi ro thấp/nhỏ |
| **Enhanced** | Expanded rules, CodeQL deep queries, risk gates | Public APIs, sensitive business logic |
| **Specialized** | Custom sources/sinks, API auth tests, targeted DAST | Custom auth, gRPC, multi-tenant, high-impact |

Profile **không thay risk ownership**. Nếu repository cần specialized checks nhưng chưa đủ capability, phải có **gap record và mitigation plan**, không gán nhãn minimal cho qua.

## 4. Rule catalog: metadata chuẩn cho mọi detection control

### 4.1. Vì sao rule ID thôi chưa đủ?

Để nhiều đội dùng chung, mỗi rule/query cần mô tả:

- **ID ổn định, duy nhất**, nhóm weakness/taxonomy và ngôn ngữ.
- Mục tiêu phát hiện, source/sink/guard assumptions.
- Applicable environments và known exclusions.
- Tool/mode/engine requirements.
- Default original severity vs organizational priority mapping.
- Rule owner và reviewer/approval authority.
- Positive/negative regression fixtures.
- Expected false-positive contexts, limitations/known FNs.
- Last validated revision, changelog, deprecation/rollback reference.
- Link runbook và evidence/triage questions.

### 4.2. Internal catalog entry

~~~yaml
# INTERNAL RULE CATALOG SCHEMA — không phải file Semgrep/CodeQL có thể chạy.
rule:
  canonical_id: "ORG-JAVA-SQL-001"
  title: "Review dynamic SQL construction"
  category: "injection"
  taxonomy: ["CWE-89"]
  tool: "semgrep"
  original_rule_id: "org.java.dynamic-sql-review"
  source_revision: "ruleset-v1.4.0"
  languages: ["java"]
  applicable_components: ["server-application"]
  detection_goal: "locate suspicious SQL construction"
  assumptions:
    - "untrusted data must be verified by reviewer"
    - "some safe constant queries can match"
  severity_in_tool: "WARNING"
  priority_mapping_policy: "risk-policy-v2"
  supported_engines: ["tested-mode-placeholder"]
  fixtures:
    positive: ["SQL-VULN-01", "SQL-VULN-02"]
    negative: ["SQL-SAFE-01", "SQL-SAFE-02"]
  owner: "detection-engineering"
  reviewer: "appsec-rule-reviewer"
  runbook_id: "RB-SQL-TRIAGE"
  suppression_requires: ["reason", "approver", "scope", "expiry"]
  last_validated_in: "approved-test-run-id"
~~~

Mọi IDs, modes và revisions ở đây đều là **ví dụ**, không khẳng định mode cụ thể đã được thử.

### 4.3. Naming convention và khả năng sửa tên

Một convention dễ hiểu:

~~~text
ORG-<LANG>-<CATEGORY>-<NUMBER>
ORG-JAVA-SQL-001
ORG-JAVA-AUTHZ-002
ORG-JS-XSS-003
~~~

Nếu rename original rule ID, normalizer cần mapping/migration để tránh reporting “new vulnerability” giả hoặc làm mất liên kết tickets. **Canonical ID** có thể ổn định dù native rule ID thay, nhưng chỉ khi semantic detection contract vẫn tương đương và được review.

### 4.4. Rule không phải release policy

Rule `org.java.dynamic-sql-review` có thể báo `WARNING` để tạo candidate. Việc một candidate có chặn release không phụ thuộc riêng native severity:

~~~text
Detector result:
  ruleId, source path, finding hypothesis, original severity

Review verdict:
  confirmed / reviewed FP / unknown

Policy decision:
  risk impact + exposure + SLA + exception + scope quality
  → ALLOW / BLOCK / REVIEW / INCOMPLETE
~~~

Đổi severity mapping phải version/review riêng, không sửa rule logic để làm CI xanh khi nguyên nhân là policy.

## 5. Versioning, dependencies và quyền ưu tiên cấu hình

### 5.1. Dùng version có thể tái tạo

Một release cần biết **exact revisions** của:

- Scanner binary/engine/container digest.
- Semgrep rule pack và tool config.
- CodeQL CLI/action/query pack/source-sink models.
- ZAP core/add-ons/browser và automation plan.
- Normalizer/SARIF parser và risk policy.
- CI workflow templates.
- Source SHA/build artifact/deployment digest.

Tên branch `main` hoặc tag mutable `latest` **không đủ** để replay một security decision. Dùng approved immutable commit/digest/lock khi công cụ hỗ trợ và biết cách cập nhật có kiểm soát.

### 5.2. SemVer là một chính sách nội bộ, không phải bằng chứng tương thích

Có thể định nghĩa `MAJOR.MINOR.PATCH` cho rulepack:

| Release | Chính sách ví dụ | Tác động cần đo |
| --- | --- | --- |
| Patch | Sửa message/FP nhỏ không đổi intended critical coverage | Positive/negative regression |
| Minor | Thêm rule hoặc expanded coverage | Newly detected TP/FP, resource load |
| Major | Thay behavior, exclusions, severity/gate-related contract | Full impact, migration, approval |

Đây là **quy ước của tổ chức**, không suy rằng mọi rulepack tuân thủ SemVer hoặc patch sẽ không tạo false negatives. **Mọi phiên bản mới vẫn phải test**.

### 5.3. Thứ tự áp dụng cấu hình

Một mô hình rõ ràng:

~~~text
1. Non-overridable safety and compliance constraints
2. Approved organization baseline
3. Approved service profile selected by asset taxonomy
4. Reviewed service-specific extensions
5. Time-limited scoped exceptions (with authority)
6. Runtime execution settings that cannot expand ROE
~~~

**Fail closed** với những conflict liên quan trust boundaries: service repo không được tự disable `required auth rule` hoặc mở rộng `ZAP target scope` bằng một override ít quyền hơn.

### 5.4. Cấm “wildcard overrides” ngoài governance

Ví dụ nguy hiểm:

~~~yaml
# Bad internal pseudo-config — KHÔNG dùng.
exceptions:
  - path: "**/*"
    reason: "Too many alerts"
    expires: null
~~~

Một exception đúng cần **rule ID, source/scope cụ thể, lý do, evidence, approver, expiry, review trigger**; với DAST còn phải ràng buộc target/role/method và ROE.

### 5.5. Compatibility matrix khi nâng cấp

| Thay đổi | Check bắt buộc |
| --- | --- |
| Semgrep engine upgrade | Parse/taint semantics, rule tests, output schema |
| New Semgrep rulepack | Known TP retention, FP load, PR latency |
| CodeQL CLI/query pack upgrade | Database compatibility, build extraction, query success |
| CodeQL source/sink model update | Positive/negative data-flow fixtures |
| ZAP image/add-on update | Automation jobs, browser/auth compatibility, safe stops |
| SARIF normalizer change | All relevant runs, fingerprints, no dropped results |
| Policy threshold change | Offline labeled gate decision replay |
| CI reusable workflow change | Fork permissions, source SHA, artifacts, required jobs |

Nếu combination engine/query/database không tương thích, ghi `NOT_COMPARABLE` và khôi phục compatibility trước khi tuyên bố hiệu quả.

## 6. Vòng đời của một rule dùng chung

### 6.1. Trạng thái lifecycle

~~~mermaid
flowchart TD
    A["PROPOSED: threat hypothesis"] --> B["DESIGNED: detection contract"]
    B --> C["TESTED: positive/negative fixtures"]
    C --> D{"Safety, false negatives and scan quality?"}
    D -->|Fail| B
    D -->|Pass| E["SHADOW: observe on real repositories"]
    E --> F{"Risk and operations guardrails?"}
    F -->|Fail| B
    F -->|Pass| G["APPROVED: pinned rulepack"]
    G --> H["MONITORED: FP/TP, coverage, cost"]
    H --> I{"Tune, deprecate or incident?"}
    I -->|Tune| B
    I -->|Retire| J["DEPRECATED with migration + rollback"]
    I -->|No| H
~~~

### 6.2. Một rule change request phải nêu

~~~yaml
# Internal change-request contract.
change:
  id: "RULE-CHANGE-042"
  owner: "detection-engineering"
  rationale: "capture missing unsafe SQL data flow"
  affected_rule_ids: ["ORG-JAVA-SQL-001"]
  baseline_revision: "ruleset-v1.3"
  candidate_revision: "ruleset-v1.4"
  target_cohort: "java-payment-fixtures"
  source_and_engine_pins: ["synthetic-commit", "reviewed-engine"]
  required_tests:
    - "known critical TP retention"
    - "negative fixtures for prepared statements"
    - "rule load and parser success"
    - "scan coverage and p95 review budget"
  rollout: ["fixtures", "shadow", "limited", "general"]
  rollback: "approved-v1.3-reference"
  approval: "appsec-rule-owner"
~~~

### 6.3. Definition of Done cho rule

Một rule không được coi “dùng chung được” nếu chỉ có file YAML syntax hợp lệ. Cần **threat explanation, fixtures, supported capabilities, false-positive limitations, owner, review/approval, docs, fail-mode tests và release notes**.

### 6.4. Trường hợp phải hoãn rollout

- Rule model mới bỏ sót confirmed high-impact TP.
- Required parser/engine không hỗ trợ một syntax quan trọng.
- Suppression che cả vùng sensitive source.
- New false-positive flood vượt review capacity và chưa có mitigation.
- PR scan latency/CPU cost vượt approved budget.
- CI output schema thay làm normalizer bỏ findings.

Hoãn rule mới **không có nghĩa xóa những newly detected genuine findings**; phải giữ evidence và triage chúng.

## 7. Chuẩn hóa mức nghiêm trọng, ưu tiên và quyết định release

### 7.1. Severity gốc không phải priority kinh doanh

| Trục | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Native severity | Nhãn của Semgrep/CodeQL/ZAP rule | WARNING, ERROR, High |
| Technical confidence | Mức chứng cứ detector/reviewer | Candidate, confirmed |
| Asset criticality | Tác động nếu hệ thống bị xâm phạm | Payment API vs docs site |
| Exposure | Đường tiếp cận thực | Public, partner, internal |
| Urgency/priority | Cần làm trước điều gì | P0–P3 theo chính sách |
| Release gate | Cho phép hay dừng build/release | ALLOW/BLOCK/REVIEW/INCOMPLETE |

Một Semgrep WARNING trong shared authorization code có thể ưu tiên cao hơn một rule ERROR trên unit-test dummy fixture. **Không sửa rule severity để đạt release threshold** mà phải dùng policy mapping có version và evidence.

### 7.2. Technical verdict và workflow disposition

~~~text
Technical verdict:
  CONFIRMED_TP / REVIEWED_FP / NEEDS_INVESTIGATION / NOT_EVALUATED

Workflow:
  NEW / IN_REVIEW / FIX_PENDING / FIXED_VERIFIED /
  RISK_ACCEPTED / SUPPRESSED_WITH_EVIDENCE / OVERDUE

Assessment quality:
  COMPLETE / PARTIAL / FAILED / SKIPPED / UNKNOWN
~~~

Các trạng thái ở ba trục khác nhau. Một `CONFIRMED_TP` có thể ở disposition `RISK_ACCEPTED` có thời hạn; nó **không biến thành FP**. Một `FAILED` assessment có thể vẫn có confirmed findings ở phần source đã quét hợp lệ.

### 7.3. Policy mapping có kiểm soát

~~~yaml
# INTERNAL POLICY EXAMPLE, không phải Semgrep/CodeQL/ZAP CLI config.
policy:
  id: "org-security-policy-v2"
  classification:
    critical_assets: ["payment", "identity"]
    public_exposure_requires_review: true
  dispositions:
    confirmed_blocking_issue: "BLOCK"
    new_high_impact_unknown: "REVIEW_REQUIRED"
    reviewed_fp: "DO_NOT_BLOCK_EXACT_CASE"
    valid_risk_acceptance: "REVIEW_SCOPE_EXPIRY_AND_CONTROLS"
  assessment_quality:
    required_scan_failed: "BLOCK_OR_APPROVED_ASSESSMENT_WAIVER"
    required_module_missing: "INCOMPLETE"
    report_current_sha_mismatch: "INCOMPLETE"
  ownership:
    gate_policy: "security-governance"
    exception_authority: "designated-risk-approver"
~~~

Một hồ sơ chuẩn phải **có policy tests** cho confirmed blocker, benign FP, urgent unknown, missing scan, expired waiver và valid clean result.

### 7.4. Tách severity mapping khỏi thay đổi detector

Giả sử một policy nâng toàn bộ Medium auth findings lên P1. P1 alert count tăng không có nghĩa rule mới tìm thêm vulnerabilities. Khi báo xu hướng, giữ **original native severity** và **mapped policy priority** riêng; mỗi observation cần rulepack và policy revision.

### 7.5. Gate failure không được đánh đồng với tool result

Một process có exit code 0 có thể là zero results hợp lệ hoặc chỉ một empty report do sai scope. Một process nonzero có thể do findings theo mode của tool hoặc do syntax/network error. Cần parse **result integrity, execution diagnostics, required scope, result payload, policy**; không chỉ if-exitcode-thì-pass.

## 8. Semgrep rulepack và style guide dùng chung

### 8.1. Quy tắc tổ chức bộ rules

Phân theo:

- Languages/frameworks (`java`, `javascript`, v.v.).
- Threat category (`injection`, `authz`, `secrets`, `misconfiguration`).
- Applicability (`api`, `worker`, `frontend`).
- Maturity (`experimental`, `reviewed`, `required`).
- Review owner, positives/negatives, known limitations.

Một rule experimental có thể chạy shadow, nhưng **không tự được đưa vào required CI blocking checks** chỉ vì nó đã có file YAML trong repository trung tâm.

### 8.2. Ví dụ Semgrep rule minh họa

~~~yaml
# Illustrative rule, verify against your pinned Semgrep engine/version.
rules:
  - id: org.java.runtime-exec-review
    languages: [java]
    severity: WARNING
    message: >-
      Review OS process execution and whether command data is untrusted.
    metadata:
      category: security
      technology: ["java"]
      owner: detection-engineering
      reference: "RB-OS-COMMAND-REVIEW"
    pattern: Runtime.getRuntime().exec($CMD)
~~~

Rule này cố ý là **heuristic**, phát hiện một API call cần review, **không chứng minh command injection**. Nó có thể báo các command được kiểm soát bởi application. Không gắn TP tự động; nếu muốn kết luận taint flow, phải dùng rule/data-flow model phù hợp engine và được thử nghiệm.

### 8.3. Style guide cho rule source

| Thuộc tính | Quy ước |
| --- | --- |
| Rule ID | Ổn định, unique, có tổ chức/language/category |
| Message | Nêu giả thuyết, risk và bước review; không khẳng định exploit |
| Severity | Theo rule semantics; không dùng để tự chặn mọi finding |
| Metadata | Owner, technology, reference/runbook |
| Language | Chỉ những languages đã test |
| Source/sink model | Mô tả untrusted source, sink, sanitizer assumptions |
| Exclusions | Narrow, reviewed, tránh ignore security critical code |
| Fixtures | Positive, negative, edge cases, regression |
| Documentation | Expected matching, limitations, FP patterns, fixes |

### 8.4. Test fixture và reviewer expectations

~~~java
class ExecFixture {
    void suspicious(String input) throws Exception {
        // ruleid: org.java.runtime-exec-review
        Runtime.getRuntime().exec(input);
    }

    void unrelated() {
        // ok: org.java.runtime-exec-review
        System.out.println("safe method with no process execution");
    }
}
~~~

Đây là **rule matching test**, không phải full vulnerability ground truth: một exec call sử dụng fixed allowlisted command vẫn cần semantic review. Tạo thêm negative/positive fixtures cho **actual injection risk** khi viết rule data-flow có khả năng phân loại an toàn, và giữ known vulnerable variants làm guardrail.

### 8.5. Không dùng global ignores để xử lý alert flood

~~~yaml
# BAD INTERNAL PSEUDOCONFIG — mô tả cấu hình cần tránh.
ignore_paths:
  - "src/**"
  - "payment/**"
because: "too many alerts"
~~~

Điều đó có thể làm scanner bỏ critical modules. Nếu nguồn generated code không có giá trị review, hãy tài liệu hóa **nguồn sinh, expected paths, source maps/coverage impact và code owner**, chỉ exempt sau khi quality/risk owner review. Một path excluded phải còn xuất hiện ở **coverage manifest và reason**.

### 8.6. Rule review có ba kết quả

1. **Approved required:** có tests, quality, maturity và gate policy đã review.
2. **Approved observe-only:** hữu ích để thu tín hiệu nhưng FP/latency chưa ổn.
3. **Rejected/deprecated:** không còn phù hợp hoặc gây regression; cần migration và giữ old evidence.

Phải có **owner**, không để rule experimental tồn tại vô thời hạn mà không ai chịu trách nhiệm.

## 9. CodeQL: chuẩn hóa query selection, extraction và results

### 9.1. Query pack không thay build contract

CodeQL phụ thuộc code database được tạo cho đúng languages/build/source revision. Cùng một query suite nhưng:

~~~text
Repo A: modules api + domain + payment extracted
Repo B: only api extracted because build failed
~~~

Không được so số findings của hai repos như cùng coverage. **CodeQL config baseline phải gắn với extraction diagnostics** và expected modules trong asset catalog.

### 9.2. CodeQL configuration minh họa

~~~yaml
# Illustrative GitHub CodeQL configuration style; verify actual
# action/CLI version, languages, query pack availability and path syntax.
name: "Reviewed Java security queries"
queries:
  - uses: security-extended
paths:
  - src/main
paths-ignore:
  - "**/generated/**"
~~~

Đây là **ví dụ cấu hình theo phong cách CodeQL**, không khẳng định mọi repo đều có `src/main` hoặc query suite/license/host hỗ trợ giống nhau. Việc ignore generated code phải có **approved evidence**; `paths`/`paths-ignore` cũng có thể bị giới hạn theo language/build workflow. Nếu một required module không được xét, phải ghi assessment gap.

### 9.3. Query pack và custom model governance

Custom CodeQL queries/models cần:

- Supported languages và CodeQL database version.
- Query ID, intended vulnerability class, severity rationale.
- Source/sink/sanitizer/guard definitions.
- Positive/negative code fixtures, interprocedural variants.
- Compilation/query pack dependency pins.
- Query result stability and performance budget.
- Reviewer/approver, release notes và rollback.

Đặc biệt, **marking a function as sanitizer** có thể tạo FN nếu nó không thực sự chặn exploit path. Model change phải giữ known vulnerable positives.

### 9.4. Chất lượng database và SARIF

Một assessment CodeQL hợp lệ cần kiểm:

~~~text
source SHA current?
database created successfully?
expected languages/modules extracted?
required queries executed without critical errors?
SARIF schema and all relevant runs parsed?
report locations mapped to correct commit?
upload/host ingestion outcome tracked separately?
~~~

Một SARIF có `results: []` chỉ có nghĩa **không có result trong report đó**; không bảo đảm required modules hoặc queries đã chạy. Một upload failure không làm biến mất local findings đã xác minh.

### 9.5. Normalization across CodeQL revisions

Giữ native query IDs, original severity, source paths, codeFlows nếu có, query pack version và semantic canonical ID. Khi query renamed hoặc line dịch, dùng correlation có reviewer safeguards; không tự tạo một vulnerability mới mỗi khi fingerprint thay. Nếu result mất sau query update, so **same-source positive controls**, không gọi code fixed.

### 9.6. Performance và CI profile

PR fast feedback, main periodic full scan và release deep queries là **các nghĩa vụ khác nhau**. Nếu full CodeQL analysis dài, có thể chạy schedule/release stage nhưng phải định nghĩa **freshness required** và không tự tuyên bố PR scan nhanh đã thỏa full CodeQL. Tài nguyên/retention/timeouts phụ thuộc codebase và runner; đo theo **valid comparable runs**.

## 10. ZAP: profiles an toàn và tách quyền kiểm thử

### 10.1. DAST template cần ROE trước tool options

Không cho một “global ZAP default profile” tự quét bất kỳ URL nào được nhập. Mỗi service cần:

- Approved staging host(s), allowed paths/methods, excluded routes.
- Environment/target build identity.
- Permitted passive, spider, browser và active modes.
- Authentication test users, roles, owned fixtures.
- Request/time/rate budgets, stop/cleanup conditions.
- Authorized execution window, owner và contact.
- Sensitive report redaction/retention.

**Active scan và authenticated workflows có thể thay state hoặc gây tải**, nên chỉ chạy sau approval phù hợp. Không dùng user credential production trong shared template.

### 10.2. Khái niệm ZAP automation profile

~~~yaml
# INTERNAL ZAP PROFILE CONTRACT — không phải ZAP automation plan chạy trực tiếp.
zap_profile:
  profile_id: "api-staging-passive-v1"
  target:
    environment: "isolated-staging"
    build_digest: "reviewed-deployment-digest"
    roe_id: "approved-ROE-042"
    host_alias: "api-staging.example.invalid"
    allowed_methods: ["GET", "HEAD"]
  mode:
    proxy_observation: true
    passive_rules: "approved-passive-profile"
    spider: "conditional-on-ROE"
    active_scan: false
  authentication:
    test_users: "references-to-owned-fixtures-only"
    positive_baseline_required: true
  safety:
    max_requests: 250
    stop_on_repeated_429: true
    stop_on_unexpected_5xx: true
    stop_on_out_of_scope_redirect: true
  output:
    redact_sensitive_headers: true
    store_in: "restricted-evidence-artifacts"
~~~

Các con số và controls là **yêu cầu nội bộ ví dụ**, không phải mọi field được ZAP Automation Framework hiểu. Chuyển profile này thành tool-specific plan **sau khi kiểm tra add-ons/version** và có ROE thực.

### 10.3. ZAP passive không đồng nghĩa full DAST

Passive rules nhìn **traffic thực đã được quan sát**. Nếu scanner chỉ thấy trang login, không được báo protected API clean. Nếu AJAX Spider không được cài/browser không chạy, không suy toàn SPA unreachable là safe. Quality contract phải chứa **expected vs actually reached route/method/role**.

### 10.4. Các positive controls cho authenticated API

~~~text
Staging fixture A:
  GET /api/me -> identity A as expected
  GET /api/orders -> A-owned fixtures
Staging fixture B:
  GET /api/me -> identity B as expected
  GET /api/orders -> B-owned fixtures
Negative policy fixture:
  B cannot access object owned by A per app authorization rules
~~~

Không tính HTML login `200` là API handler reached; `403` do edge WAF không tự chứng minh application AuthZ. Test A/B chỉ dùng **synthetic owned objects** và không vượt ROE.

### 10.5. DAST stop/cleanup runbook

~~~text
If repeated 429 or sudden 5xx → stop and notify staging owner
If redirect leaves allowed host/path → do not follow
If auth session expired → protected scope not evaluated
If unexpected mutation occurs → stop and run approved cleanup
If request/time budget hit → partial safe stop, not success
If active job lacks ROE → do not launch it
~~~

Một partial DAST run vẫn có thể chứa valid observations, nhưng **không hoàn thành nghĩa vụ full protected scope**. Đừng tự nâng rate limits để làm dashboard đẹp.

### 10.6. DAST exceptions có governance chặt hơn

Một service không có HTTP endpoint nên có thể **N/A với lý do**; một service có API nhưng staging không đăng nhập được là **NOT_EVALUATED**. Không dùng exception “ZAP không chạy” để che critical runtime coverage gaps. Nếu cần tạm hoãn test, ghi owner/expiry/compensating controls và security decision phù hợp.

## 11. Xây reusable CI/CD profiles theo nghĩa vụ bảo mật

### 11.1. Bốn thời điểm kiểm thử không thể tráo đổi

| Sự kiện | Mục tiêu | Công cụ có thể phù hợp | Bằng chứng cần |
| --- | --- | --- | --- |
| **PR/merge request** | Phản hồi nhanh với changed-code security regressions | Semgrep fast reviewed rules; CodeQL nếu setup/SLA phù hợp | Exact PR SHA, ruleset, diff/full scope, current report |
| **Default branch** | Bảo vệ baseline source liên tục | Full Semgrep, CodeQL required queries | Full planned modules/files, extraction, findings |
| **Release candidate** | Quyết định rủi ro trên artifact định phát hành | Latest valid SAST, exact source/build identity; targeted retest | Scan freshness, known confirmed issues, waivers |
| **Approved staging deployment** | Runtime checks trên đúng app deployment | ZAP passive/authenticated/targeted tests tùy ROE | Target digest, user/role, handler/route coverage, stop state |
| **Periodic/scheduled** | Tìm drift, deep checks, expired exceptions | Deep SAST, CodeQL query packs, approved DAST | Due obligations, last valid, owner, trends |

Một PR fast scan **không thay thế** một full CodeQL database scan nếu policy yêu cầu; một full static scan **không thay thế** authenticated DAST; một ZAP report **không tự chứng minh** source code version đã đánh giá nếu không có source→build→deployment provenance.

### 11.2. Một baseline gồm required và optional controls

~~~yaml
# INTERNAL SCAN PROFILE, không phải native GitHub/GitLab/Jenkins config.
profile:
  id: "java-public-api-v1"
  applies_to:
    languages: ["java"]
    deployment: "http-api"
    exposure: "public"
  pr:
    required:
      - "semgrep-reviewed-fast"
      - "assessment-quality-gate"
    optional:
      - "codeql-on-pr-if-supported"
  main:
    required:
      - "semgrep-full"
      - "codeql-reviewed-security-suite"
  release:
    required:
      - "valid-and-fresh-full-sast-evidence"
      - "confirmed-risk-and-exception-review"
  staging:
    required_when_roe_approved:
      - "zap-passive-and-auth-baseline"
      - "approved-targeted-role-tests"
  evidence:
    require_source_sha: true
    require_rule_query_revision: true
    require_coverage_diagnostics: true
~~~

Các required controls và event scheduling là **mẫu giả định**; thực tế phải duyệt theo threat model, ứng dụng và CI budget. `required_when_roe_approved` không có nghĩa chưa được phép scan có thể tự cho qua một obligation: phải ghi **PENDING_APPROVAL/NOT_EVALUATED** và risk decision.

### 11.3. Ba yếu tố trong một runnable profile

Một reusable template cần:

1. **Trigger contract** — PR/main/release/authorized staging, tránh chạy active DAST cho untrusted PR.
2. **Execution contract** — tool image pinned, inputs checked, capability tested, least-privilege token, resource limits, safe flags.
3. **Evidence/decision contract** — diagnostics, actual coverage, source revision, normalized reports và gate decision không bị vô hiệu hóa bởi tool error.

Nếu chỉ có trigger và command `scan` mà không có tầng thứ ba, organization sẽ không biết scanner “xanh” vì đã quét đủ hay vì file report rỗng.

### 11.4. Trigger isolation và secrets

- Code từ fork/PR có thể không đáng tin: không cấp write token hoặc production secrets chỉ để scan code.
- Report upload có thể cần permissions khác analysis local; phải phân biệt outcome.
- DAST authenticated credentials chỉ cấp trong **approved staging security job** với scope và audit.
- Cache và artifacts có trust boundary; không restore untrusted executable/cache vào privileged runner.
- Reusable workflow phải pin trusted revision và protected policy, không lấy config required gate từ PR author không được review.
- Hạn chế artifact retention và redact source snippets/tokens theo policy.

**Không copy credential hoặc PAT vào mẫu cấu hình.** Mẫu chỉ chứa secret references tới vault/CI secret context được cấp phép.

## 12. Mẫu CI tham chiếu và hợp đồng kiểm tra kết quả

### 12.1. Pseudopipeline trung lập nền tảng

~~~yaml
# INTERNAL CI PSEUDOCONFIG — cố ý KHÔNG phải syntax của một CI provider.
pipeline:
  id: "secure-source-scan-v1"
  triggers: ["pull-request", "main", "release"]
  permissions:
    repository: "read-only"
    report_upload: "scoped-to-trusted-job"
  jobs:
    - name: "input-attestation"
      validate: ["source_sha", "baseline_revision", "tool_digests"]
    - name: "semgrep-reviewed"
      require: ["required_rules_loaded", "planned_files_evaluated"]
      outputs: ["raw_json", "execution_diagnostics"]
    - name: "codeql-full-if-due"
      require: ["expected_modules_extracted", "queries_completed"]
      outputs: ["sarif", "query_diagnostics", "database_metadata"]
    - name: "normalize-security-evidence"
      require: ["schema_valid", "all_required_results_parsed"]
      outputs: ["canonical_cases", "provenance", "quality_status"]
    - name: "security-and-quality-gate"
      inputs: ["quality_status", "cases", "policy", "waivers"]
      decisions: ["ALLOW", "BLOCK", "REVIEW", "INCOMPLETE"]
  failures:
    missing_report: "INCOMPLETE"
    wrong_source_sha: "INCOMPLETE"
    scanner_timeout: "INCOMPLETE"
    required_tool_skipped: "INCOMPLETE"
~~~

Các từ khóa `pipeline/jobs/require` mô tả logic **nội bộ**, phải chuyển đổi chính xác cho GitHub Actions, GitLab CI, Jenkins hoặc nền tảng đang dùng và kiểm thử trong trusted test pipeline.

### 12.2. Các lỗi cần phân biệt

| Hiện tượng | Trạng thái scan | Cách xử lý |
| --- | --- | --- |
| Rule loaded đầy đủ, 0 matches trong valid scope | COMPLETE, zero observed candidates | Có thể clean **trong scope**, không đảm bảo an toàn tuyệt đối |
| Semgrep rule download failed | FAILED | Quality gate không pass |
| CodeQL extraction thiếu payments module | PARTIAL | Rebuild/rerun, ghi gap |
| CodeQL query timeout | PARTIAL/FAILED theo obligation | Đừng gọi missing result là safe |
| SARIF schema invalid | Evidence invalid | Fix parser/report, retain raw |
| Host upload 403, local scan valid | Analysis complete; delivery failed | Feedback quality obligation có thể fail |
| ZAP chỉ thấy login page | Protected scope NOT_EVALUATED | Fix auth fixture/ROE, không clean |
| Staging 429/5xx stop | PARTIAL_SAFE_STOP | Giữ findings, thiếu coverage |
| Required job skipped do CI rules sai | NOT_EVALUATED | Fix CI, đánh obligation overdue |

Một host có thể hiển thị zero alerts khi ingest failed; **UI rỗng không thay thế bản ghi thực thi và raw artifact**.

### 12.3. Hai gate độc lập

**Quality gate** đánh giá source SHA/build identity, tool/rules/query execution, coverage và report integrity. **Security/risk gate** dùng verified/unknown cases, priority, exceptions và deadline để đánh giá release.

~~~mermaid
flowchart TD
    A["Required CI obligations"] --> B{"Tool execution and coverage valid?"}
    B -->|No| C["ASSESSMENT_QUALITY_GAP"]
    B -->|Yes| D["Normalized findings and triage evidence"]
    D --> E{"Confirmed blocking case?"}
    E -->|Yes| F["SECURITY_BLOCK / risk review"]
    E -->|No| G{"Urgent unresolved case or expired waiver?"}
    G -->|Yes| H["REVIEW_REQUIRED"]
    G -->|No| I["ALLOW for evaluated scope"]
    C --> J["Record all quality/security reasons"]
    F --> J
    H --> J
    I --> J
~~~

Trong real implementation, quality gap **không được xóa** confirmed issue đã quan sát. Report có thể có **nhiều blocking reasons** đồng thời, không return sớm rồi mất data.

### 12.4. Cơ chế kiểm thử gate bằng labeled fixtures

~~~text
Case A: valid scan + zero blocking cases   → ALLOW in exact scope
Case B: confirmed critical open           → BLOCK
Case C: reviewed FP only                  → no security block for that case
Case D: required scanner skipped          → INCOMPLETE/BLOCK per approved policy
Case E: SARIF current SHA mismatch        → INCOMPLETE
Case F: urgent unknown in auth code       → REVIEW_REQUIRED
Case G: expired risk acceptance           → REVIEW/BLOCK
Case H: partial scan + confirmed TP       → report BOTH quality and security reasons
~~~

Không cần chạy production để kiểm tra policy evaluator: dùng **synthetic normalized findings và fixture assessments**.

### 12.5. Evidence freshness và due obligations

Một full CodeQL report hôm trước có thể không còn hợp lệ cho release nếu source thay hoặc critical modules khác. Cần định nghĩa:

- Last attempt vs last **valid** assessment.
- Scan expiry/freshness window theo asset risk và event.
- Source SHA/branch/PR commit mapping.
- Rule/query/policy revision.
- Required scope và tool mode.
- Exception expiry và pending review status.

Không reset `last_valid_at` bằng một failed scanner run hoặc report rỗng do missing module.

### 12.6. Thống nhất exit semantics theo tool/version

Không có quy tắc chung “exit 0 nghĩa không có findings” cho mọi scanner/mode. CLI có thể dùng exit codes cho phát hiện theo policy, lỗi cấu hình, vấn đề mạng hoặc timeout. Wrapper phải **phân biệt** exit status, process diagnostics và result payload theo version được pin. Khi semantics không xác định, đánh `INCOMPLETE` thay vì đoán.
 
## 13. Hợp đồng dữ liệu chung cho kết quả Semgrep, CodeQL, ZAP

### 13.1. Những lớp entity phải có

~~~text
Asset: service/team/repository/criticality/exposure
Assessment obligation: required tool, due time, planned coverage
Assessment attempt: source/build/env, tool versions, execution
Raw observation: source location or HTTP request/response rule match
Canonical finding: semantic root cause and affected versions
Technical verdict: confirmed TP / reviewed FP / unknown
Workflow disposition: open / fixed verified / risk accepted / overdue
Release decision: allow / block / review / incomplete
~~~

Nếu chỉ giữ `findingCount` và `pipelineStatus`, không thể biết **đã quét gì, có chứng minh lỗi thật không, ai phê duyệt ngoại lệ, có cần retest không**.

### 13.2. Assessment schema trung lập scanner

~~~yaml
# INTERNAL NORMALIZED ASSESSMENT SCHEMA, not a native SARIF/ZAP format.
assessment:
  id: "ASSES-ORG-001"
  service_id: "checkout-api"
  obligation: "main-full-sast"
  attempt_id: "CI-RUN-104"
  source:
    repository: "synthetic-repo"
    commit: "approved-sha"
    build_digest: "approved-build-digest"
  execution:
    tool: "codeql"
    cli_version: "pinned-reviewed-version"
    rule_or_query_revision: "org-pack-v1.4"
    profile_revision: "java-api-v1"
    policy_revision: "org-risk-policy-v2"
  coverage:
    expected_modules: ["api", "domain", "payment"]
    observed_modules: ["api", "domain", "payment"]
    required_queries_executed: true
    completeness: "COMPLETE"
  report:
    format: "SARIF"
    schema_integrity: "VALID"
    report_ref: "restricted-artifact-id"
    upload_state: "NOT_REQUIRED_FOR_THIS_FIXTURE"
  results:
    raw_observations: 27
    canonical_candidates: 19
    reviewed_tp: 3
    reviewed_fp: 4
    unknown: 12
  assessment_quality: "VALID_FOR_PLANNED_SCOPE"
~~~

Số results phải nhất quán với định nghĩa canonical cases: `3+4+12=19`. Các numbers chỉ là minh họa; một assessment có thể chứa cases từng được review ở revision trước, nhưng chỉ reuse verdict nếu **semantic conditions và current source vẫn hợp lệ**.

### 13.3. Findings phải giữ original tool evidence

~~~yaml
# INTERNAL CANONICAL CASE SCHEMA.
finding:
  canonical_id: "CASE-SQL-042"
  service_id: "checkout-api"
  root_cause: "untrusted-input-to-sql-builder"
  observations:
    - {tool: "semgrep", rule_id: "org.java.dynamic-sql-review", run: "SG-101"}
    - {tool: "codeql", rule_id: "java/example-sql-query", run: "QL-102"}
  source_revision: "approved-sha"
  technical_verdict: "NEEDS_INVESTIGATION"
  risk_priority: "Q1"
  reviewer: "service-appsec-reviewer"
  due: "reviewed-date-placeholder"
  evidence_ref: "restricted/case-042"
~~~

Không tự gộp hai SQL sinks chỉ vì cùng file/CWE; reviewer cần semantic source/sink/root-cause correlation. Cũng không tạo một “vulnerability mới” khi line number/fingerprint đổi nhưng root cause vẫn thế.

### 13.4. Data contract quan trọng cho DAST

ZAP observation cần thêm:
 
- Target environment, deployed artifact digest, approved ROE reference.
- URL/route/method, test identity/role và **handler reachability**.
- Passive/active job mode, ZAP core/add-on version.
- Authentication positive controls (không chứa credentials).
- Status của 302/login/WAF/429/errors và safe-stop reason.
- Observed HTTP traffic coverage vs planned operations.
- Security alert ID, response evidence đã redact.

Một `403` do WAF ở edge không tự chứng minh application authorization. Nếu protected API chưa được chạm tới, `NOT_EVALUATED` chứ không phải TN.

### 13.5. Không đồng nhất các đơn vị đếm

| Metric | Đơn vị đúng |
| --- | --- |
| Raw alerts | Tool observations theo run/scope |
| Canonical findings | Verified semantic cases / root causes |
| TP/FP | Reviewed cases có evidence |
| Recall | TP/(TP+FN) **trong ground-truth benchmark** |
| Source coverage | Evaluated/planned files/modules/query obligations |
| DAST coverage | Valid handler–route–method–role cases |
| Completion rate | Valid assessments/required due obligations |
| Fix success | Fixed verified / confirmed issues due for retest |
| PR gate correctness | Labeled true block/allow/review cases |

Đừng gọi `reviewed FP/(reviewed TP+FP)` là false-positive rate trên toàn safe population; đây là share trong reviewed alerts. **Unreviewed ≠ FP**, **not evaluated ≠ TN**.

### 13.6. Minimal schema validation rules

~~~text
if report.source_sha != required.source_sha       -> INCOMPLETE
if required.ruleset_revision missing               -> INCOMPLETE
if required.modules not subset of actual.modules   -> INCOMPLETE
if scanner queries failed                          -> INCOMPLETE
if SARIF expected runs not parsed                  -> INCOMPLETE
if ZAP protected handler baseline failed           -> NOT_EVALUATED
if user-facing security verdict lacks evidence     -> NEEDS_REVIEW
if confirmed blocker and quality gap               -> preserve both reasons
~~~

Một normalize/parser failure không được ghi `[]` và tiếp tục như không phát hiện gì. Khi report invalid, cần sửa/rerun và giữ lại những credible observations đã có.

## 14. Bộ tài liệu vận hành dùng chung: cấu trúc và chuẩn chất lượng

### 14.1. Tài liệu tốt là thứ có thể dùng khi 2 giờ sáng

Runbook không nên dừng ở câu “kiểm tra logs” hoặc “hỏi đội security”. Với một tình huống thực, cần trả lời **điều kiện kích hoạt, dữ liệu cần thu, hành động được phép, điểm dừng/escalation, người quyết định và tiêu chí hoàn tất**. Tài liệu phải sống cùng rule/config revision, có owner và ngày review.

Một bộ vận hành tối thiểu gồm:

| Document | Ai cần | Khi dùng |
| --- | --- | --- |
| **Getting started** | Repo/service owner | Onboard một repository mới |
| **Rule/query reference** | Developer, reviewer | Hiểu tại sao rule match và cách fix |
| **CI scan quality runbook** | Platform/on-call | Scanner lỗi, missing report, timeout |
| **Finding triage playbook** | AppSec, service owner | TP/FP/Unknown, dedup, source-to-sink |
| **DAST staging ROE procedure** | DAST operator, staging owner | Auth, safe stops, cleanup |
| **Release risk decision SOP** | Approver, release lead | Block/allow/review/waiver |
| **Rule change and rollback** | Detection engineer | Update query/ignore/normalizer |
| **Metric/report dictionary** | Security leadership | Đọc xu hướng chính xác |

### 14.2. Mẫu runbook chuẩn

~~~yaml
# INTERNAL RUNBOOK HEADER CONTRACT, không phải executable config.
runbook:
  id: "RB-SCANNER-QUALITY-001"
  title: "Required scanner missing or incomplete"
  revision: "v1.2"
  trigger:
    - "required scan failed"
    - "source SHA mismatch"
    - "expected modules not evaluated"
  applies_to: ["semgrep", "codeql"]
  roles:
    initial_responder: "ci-platform"
    security_owner: "appsec"
    release_decision: "authorized-risk-approver"
  evidence:
    - "current CI attempt and source SHA"
    - "tool/rule/query version"
    - "execution diagnostics and coverage"
    - "raw report reference if any"
  safe_actions:
    - "stop false-success publication"
    - "retain credible partial findings"
    - "investigate and bounded rerun"
  prohibited:
    - "report failure as zero findings"
    - "disable security policy without approval"
  escalation: "security-oncall-if-critical-obligation"
  close_condition: "valid full required assessment or reviewed exception"
  review_cycle: "scheduled-owner-review"
~~~

Runbook body cần **decision tree, commands verified theo version, examples đầu vào/đầu ra và cleanup**. Không lưu access tokens thật bên trong docs.

### 14.3. Mỗi procedure cần “stop condition”

Ví dụ:

~~~text
Triage:
  STOP -> evidence/source identity invalid; fix assessment first.
ZAP:
  STOP -> out-of-scope redirect, repeated 429, unexpected 5xx.
Release:
  STOP/REVIEW -> confirmed blocker, unresolved urgent auth candidate.
Rule upgrade:
  HOLD -> previously detected critical TP lost on fixed fixture.
CI:
  FAIL -> required query set absent, report current SHA mismatch.
~~~

Nếu không viết stop condition, operator có thể cố chạy cho đủ dashboard metrics dù phép kiểm đang mất giá trị hoặc gây hại staging.

### 14.4. Mẫu “triage một finding” có thể áp dụng lặp lại

~~~text
1. Confirm scanner assessment is valid in intended scope.
2. Confirm source SHA and rule/query revision.
3. Identify input/source, sink, sanitizer, reachable caller.
4. Consult business security invariant (principal/tenant/asset).
5. Decide minimal safe verification method.
6. Record CONFIRMED / REVIEWED_FP / NEEDS_INVESTIGATION.
7. Assign owner, due date, risk controls and fix location.
8. For confirmed bug, verify remediation on correct artifact.
9. Keep original evidence and audit disposition changes.
~~~

Không yêu cầu ZAP cho mọi source finding. Một SQL source flow có thể xác minh bằng source review + isolated integration tests; một cookie/header issue có thể cần passive HTTP response; một BOLA candidate cần application authorization fixtures, không chỉ status code từ WAF.

### 14.5. Mẫu “scanner lỗi trước release”

~~~text
Trigger: required CodeQL Java full scan did not extract payment module.
Quality: INCOMPLETE, do not claim zero results.
Current evidence: preserve source findings from extracted modules.
Actions: inspect build mode, JDK, module inclusion and query diagnostics.
Retry: once dependencies are fixed; bounded retries, no endless loop.
Escalate: platform owner + security release approver.
Release: BLOCK/REVIEW or authorized assessment waiver per policy.
Close: validated scan of required modules with fresh source SHA.
~~~

Một scan failed và một confirmed vulnerability cùng lúc phải ghi **cả quality và security reason**, không triệt tiêu lẫn nhau.

### 14.6. Mẫu “DAST staging an toàn”

~~~text
Preflight:
  approved ROE, exact host/path/method/roles, change window
  target artifact digest, test fixtures, rollback/cleanup
  positive auth baseline and owned synthetic data
Execution:
  passive checks / scripted limited role checks by approved plan
  request/time budget and real-time target health monitoring
Stop:
  repeated 429, unexpected 5xx, out-of-scope, session lost
After:
  cleanup, redact sensitive headers, compare planned/observed coverage
Decision:
  COMPLETE / PARTIAL_SAFE_STOP / NOT_EVALUATED and review required
~~~

Mọi auth/role test phải dùng principals và objects có phép. Không chuyển sang active scan hay production chỉ vì staging chưa cho đủ dữ liệu.

### 14.7. “Documentation as code” nhưng không biến docs thành authority duy nhất

Docs nên cùng review process với rulepack, có version/references/owners, changelog và broken-link checks. Tuy nhiên một runbook được merge **không cấp quyền DAST**, **không thay risk approval** và **không đảm bảo tool runtime đã hoạt động**. Capability phải được kiểm thực và approvals là records độc lập.

## 15. Quy trình exception, suppression và risk acceptance

### 15.1. Bốn quyết định khác nhau

| Trường hợp | Đúng cách | Không đúng |
| --- | --- | --- |
| Reviewed FP tại exact source | Suppression có evidence hoặc rule fix | Gọi mọi alert cùng rule là FP |
| TP thật đã sửa | Fixed verified trên đúng artifact | Finding biến mất do disable rule |
| TP thật chưa sửa nhưng có approval | Risk acceptance với scope/expiry | Đánh technical verdict thành FP |
| Scanner tạm chưa chạy được | Assessment waiver có điều kiện, deadline | Coi báo cáo rỗng là pass |

**Waiver** không tự biến technical candidate hay security risk thành safe. Nó chỉ ghi một quyết định có trách nhiệm trong giới hạn được phê duyệt.

### 15.2. Record ngoại lệ chuẩn

~~~yaml
# INTERNAL GOVERNANCE RECORD, không phải config scanner tự nhận.
exception:
  id: "EXC-042"
  type: "SCOPE_LIMITED_FALSE_POSITIVE_SUPPRESSION"
  service_id: "checkout-api"
  canonical_case_id: "CASE-042"
  affected_rule_id: "org.java.dynamic-sql-review"
  source_scope: "src/main/java/example/ConstantQuery.java"
  justification: "reviewed trusted constant, no untrusted source"
  technical_verdict: "REVIEWED_FP"
  evidence_ref: "restricted/triage-review-042"
  requested_by: "checkout-owner"
  approved_by: "appsec-rule-reviewer"
  expires_at: "example-reviewed-expiry-date"
  recheck_on:
    - "source/path or guard changes"
    - "rule/model semantics change"
  audit_revision: "exception-revision-2"
~~~

Dữ liệu minh họa. **Đường dẫn và rule scope hẹp**; nếu gắn cả một thư mục sensitive hoặc một root cause chưa rõ, exception phải bị review/từ chối. Một token/password không bao giờ nằm trong justification thô.

### 15.3. Khi ngoại lệ hết hạn

~~~text
At expiry:
  1. Stop automatic renewal.
  2. Verify current source/artifact and rule revision.
  3. Determine still FP / confirmed risk / unknown.
  4. Require updated evidence and owner approval.
  5. If unapproved, policy decides REVIEW/BLOCK.
  6. Preserve history and effective dates.
~~~

Không tự đếm expired accepted risk là fixed; không giữ suppression vĩnh viễn vì “không ai từng mở lại ticket”.

### 15.4. Supression đúng phải được kiểm bằng negative và positive controls

Một rule tạo FP ở prepared statement: bổ sung negative fixture cho safe bound query; đồng thời giữ positive SQLi fixture. Nếu thay rule để giảm FP nhưng không còn bắt positive critical case, **phải hold/rollback**, không gọi tăng precision chỉ vì raw count giảm.

### 15.5. Tách exception dữ liệu và exception CI

Suppression liên quan detector/alert interpretation; assessment waiver liên quan **thiếu required validation**. Quyền phê duyệt có thể khác. Một service owner không tự tạo file ignore để bỏ quality gate rồi gọi là “approved risk acceptance”. **Policy engine phải phân biệt** technical dispositions với execution obligations.

### 15.6. Dashboard exception debt

Theo dõi:

- Active exemptions theo service/rule/category.
- Expired/revoked exemptions.
- Missing approvers/evidence/expiry.
- Critical confirmed risk acceptances.
- Suppression blast radius: files/rules/cases bị ảnh hưởng.
- Events yêu cầu re-review (source SHA, rule/model change, new incident).
- Waivers cho missing scans và days since last valid assessment.

“Không có new findings” trong service với hàng chục suppressions chưa review có thể là **blind spot**, không phải maturity.

## 16. Code review và phê duyệt thay đổi chuẩn chung

### 16.1. Change classes và quyền phê duyệt

| Thay đổi | Bắt buộc review |
| --- | --- |
| New Semgrep rule / tuning taint | Detection engineer + AppSec reviewer |
| New CodeQL query/source-sink model | Query maintainer + AppSec |
| Change exclusions/ignore paths | Code owner + security coverage owner |
| Change severity/priority mapping | Security risk/governance approver |
| Change ZAP host/scope/mode | Staging owner + ROE approver |
| Change CI token permissions | CI platform/security reviewer |
| Change normalizer/SARIF parser | Tool owner + regression test owner |
| Change waiver schema or validity | Governance/security approver |

Đây là **mô hình phân quyền tham khảo**. Một người có thể giữ nhiều vai ở tổ chức nhỏ nhưng quyết định high-risk nên có **independent review** và audit, nhất là when rule change can affect release gate.

### 16.2. Change request template

~~~yaml
# INTERNAL change request.
change:
  id: "SEC-STANDARD-2026-042"
  title: "Add reviewed Java command-execution detection rule"
  requester: "detection-maintainer"
  baseline_profile: "java-public-api-v1.2"
  candidate_profile: "java-public-api-v1.3"
  affected_components:
    - "semgrep-rulepack"
    - "ci-review-budget"
  explicit_non_changes:
    - "no release threshold change"
    - "no ZAP ROE change"
  evidence:
    - "positive and negative fixture results"
    - "same-source comparison old vs new"
    - "PR p95 scan latency and FP review estimate"
    - "previously confirmed critical TP retention"
  rollout: ["test", "shadow", "canary", "general"]
  rollback: "approved-baseline-v1.2"
  approvals: ["appsec", "ci-platform"]
~~~

Một thay đổi config vừa mở rộng DAST scope, vừa hạ CI threshold, vừa thêm rule Semgrep **khó đo attribution**; tách change requests khi có thể.

### 16.3. Definition of Done cho một thay đổi policy-as-code

- [ ] Rõ *vì sao* cần đổi, threat model hoặc operational issue.
- [ ] Biết baseline/candidate revisions, affected services.
- [ ] Có positive/negative regression tests.
- [ ] Có tests cho scanner failures/zero-result handling.
- [ ] Có performance, cost và reviewer impact estimates.
- [ ] Có security non-regression guardrails.
- [ ] Có explicit reviewer/approver và audit.
- [ ] Có migration plan, docs, changelog, rollback.
- [ ] Sau rollout có owner giám sát metrics và expiry của thử nghiệm.

Một rule chứa đúng YAML nhưng làm scanner timeout trong 30% repos **không đáp ứng Definition of Done**.

### 16.4. Tách rule evaluation và policy evaluation

Nếu muốn tăng detection bằng rule R2 và giảm false blocking bằng policy P2:

~~~text
Paired detector evaluation:
  R1 vs R2 on same source/engine/scope
  → TP/FP/FN, old confirmed TP retention, performance

Independent decision replay:
  P1 vs P2 on same labeled findings and valid scan states
  → false allow/block, review outcomes

Operational rollout:
  observe CI and triage workload by versioned profiles
~~~

Không được lấy số PR xanh tăng làm bằng chứng rule chính xác hơn. Một policy có thể “cải thiện throughput” bằng cách cho lọt confirmed blocking issue; **false-allow guardrail** phải được test riêng.

### 16.5. Không sửa required baseline từ untrusted PR

CI workflows, rulesets, suppression lists và policy configs có thể là đường tấn công lên **hệ thống đo**. Dùng protected references, reviewer independence, least-privilege checkout, untrusted-fork constraints và signed/immutable approved revisions khi phù hợp. Nếu PR có thể tự tắt required scanner rồi tự pass, toàn bộ dashboard là không đáng tin.

## 17. Runbook sự cố: sửa scanner mà không tạo “0 finding” giả

### 17.1. Phân loại tầng lỗi
| Tầng | Dấu hiệu | Hành động |
| --- | --- | --- |
| Invocation | CI job skipped, permissions, runner | Quality gap, kiểm trigger/trust boundary |
| Acquisition | Rulepack/query dependencies không tải được | Kiểm pinned sources, network và lock |
| Extraction | CodeQL thiếu Java module | Kiểm build/database, không coi clean |
| Analysis | Syntax/parser/query timeout | Review engine, rule/query support |
| Runtime | ZAP auth hết hạn, WAF, 429/5xx | Stop theo ROE, protected scope NOT_EVALUATED |
| Output | SARIF/JSON hỏng hoặc thiếu runs | Preserve raw, sửa parser |
| Ingestion | Host upload bị từ chối | Giữ local TP, sửa report delivery |
| Policy | Gate cho phép report missing | False-allow regression, review gate |
| Governance | Waiver expired, ignore rule rộng | Escalate approver, revert nếu cần |

Tách các lỗi này giúp runbook chỉ rõ owner và tránh retry vô nghĩa. Một lỗi **SARIF upload** không làm những TP đã xác nhận trong local analysis biến mất; một **CodeQL extraction failure** làm mất phạm vi phân tích dù upload thành công.

### 17.2. Trình tự khôi phục chuẩn
~~~text
1. Record affected service(s), source SHA, versions, obligations.
2. Preserve raw reports and diagnostics with restricted access.
3. Classify invocation/acquisition/build/analysis/output/ingestion failure.
4. Preserve credible partial findings and any confirmed critical case.
5. Mark required obligations INCOMPLETE if source/scope not valid.
6. Stop any unsafe ZAP job and notify staging owner.
7. Assign owner, root cause and bounded retry plan.
8. Escalate release decision to authorized risk approver.
9. Rerun on approved source/target after fixing root cause.
10. Validate required coverage, current source and report integrity.
~~~

Đừng “tạm sửa” bằng `continue-on-error` và tạo empty report `[]` để CI xanh. Một assessment waiver có thể tồn tại theo policy, nhưng phải ghi **owner, reason, expiry, compensating controls, risk decision** chứ không giả scanner pass.

### 17.3. Acceptance criteria khôi phục
- Correct scanner engine/ruleset/query versions loaded.
- Expected source/build/deployment identity verified.
- Required modules/files/route-role cases actually evaluated.
- No unreported critical parser/query/auth errors.
- Raw artifacts intact and current-run identifiers match.
- Report parsed into normalized cases without dropping results.
- CI feedback and security gate restored.
- Previously confirmed findings still tracked.
- Any remaining gaps explicitly owned and overdue-aware.

Một valid targeted test **không tự hoàn tất** full periodic obligation. Nếu scanner hồi phục một phần, ghi `PARTIAL` và làm tiếp theo SLA.

### 17.4. Postmortem cập nhật chuẩn chung
Một sự cố ảnh hưởng nhiều repositories cần trả lời **vì sao blast radius lớn**, thiếu fixtures gì, canary có đủ đại diện không, vì sao validator không phát hiện missing modules, liệu runbook có rõ không, và cần test failure-mode nào trong template. Mục tiêu là cải tiến **guardrails, provenance và instructions**, không phải “nhắc mọi người cẩn thận”.

## 18. Rollout và rollback có giai đoạn

### 18.1. Bốn làn triển khai
~~~mermaid
flowchart LR
    A["Proposal and threat rationale"] --> B["Fixtures + schema/failure tests"]
    B --> C["Same-source paired replay / A-A stability"]
    C --> D["Shadow on selected repos"]
    D --> E{"TP retention, quality, cost guardrails"}
    E -->|Fail| F["Hold, tune, rollback"]
    E -->|Pass| G["Canary approved services"]
    G --> H["Waves across compatible profiles"]
    H --> I["Metrics, exceptions and audit"]
    I --> J{"Regression?"}
    J -->|Yes| F
    J -->|No| I
~~~

### 18.2. Shadow không thay required gate
Trong shadow, old reviewed R1 và policy P1 vẫn quyết định merge/release; candidate R2 chạy **trên cùng SHA** và xuất riêng artifacts. Phân tích new/lost TP, introduced FP, tool validity, p95 latency và reviewer load. Một TP thật do R2 phát hiện vẫn cần triage, dù scanner ở chế độ observe-only.

### 18.3. Chọn canary có đại diện
Chọn có chủ đích các ngôn ngữ/build modes, small/large repos, critical APIs, frontend, CI runners, và một profile DAST có ROE nếu liên quan. Không chỉ chọn repo nhỏ ít warnings; như vậy sẽ bỏ qua CodeQL extraction regression ở Java monorepo hoặc ZAP auth failure ở protected APIs.

### 18.4. Guardrails before general rollout
| Điều kiện | Pass khi | Fail thì |
| --- | --- | --- |
| Previously confirmed critical TP | Không bị lost | Hold/revert |
| Tool/rule/query execution | Required parts complete | Quality fail |
| Source/route coverage | Đúng expected scope | Fix/rerun |
| Reviewed FP burden | Trong ngân sách được duyệt | Tune/shadow |
| p95 feedback/CPU | Trong SLO/capacity | Optimize/schedule |
| CI gate false allow | Không cho qua must-block fixture | Reject policy |
| ZAP ROE/safety | Không vượt approved scope | Stop/incident |
| Report parser | All intended results retained | Rollback converter |
| Recovery | Old revision restoreable | Chưa scale |

Những ngưỡng này **do tổ chức định trước**, không phải số chuẩn bắt buộc từ Semgrep, OWASP hay NIST.

### 18.5. Migration khi rule đổi tên hoặc deprecate
~~~text
old native rule ID -> reviewed new rule mapping if semantically equivalent
old findings fingerprints -> canonical case lineage
old suppressions -> reevaluate against new detection semantics
old policy revision -> replay labeled decisions
old runbook reference -> updated supported successor
repository version pins -> staged update wave
~~~

Đừng auto-transfer suppression khi source/sink model khác. **Rollback detector không xóa genuine findings mới** mà candidate đã phát hiện; giữ evidence và remediation cases.

### 18.6. Đừng rollout “tất cả hoặc không gì”
Nếu một Semgrep rule mới làm parser fail, có thể rollback riêng rulepack để restored required baseline, đồng thời giữ confirmed issues; nếu ZAP plan vượt ROE, stop DAST ngay nhưng SAST độc lập vẫn tiếp tục. Release playbook cần phân định blast radius và dependencies giữa các profiles.

### 18.7. Tài liệu cập nhật cùng wave
Mỗi wave có baseline/candidate refs, migration notes, service-owner onboarding checklist, new FP limitations, help contact, rollout date, stop criteria và rollback plan. Nếu đổi rulepack nhưng quên sửa runbook, nhiều teams có thể xử lý khác nhau dù dùng chung scanner.

## 19. RACI và quyền quyết định cho nhiều nhóm

### 19.1. Các vai trò
- **Security program:** baseline controls, governance, risk owner coordination.
- **Detection engineering:** Semgrep/CodeQL rules, fixtures, query packs, FP tuning.
- **CI/platform:** runners, reusable workflow, permissions, artifacts, cache integrity.
- **DAST/staging:** target ROE, ZAP plan, auth fixtures, safe stop/cleanup.
- **Service owner:** business invariants, remediation, regression evidence.
- **AppSec reviewer:** TP/FP/Unknown technical verdict, critical case review.
- **Risk approver:** time-limited exceptions và release decisions.
- **Program analytics:** trustworthy metrics, coverage and drift reporting.

Một cá nhân có thể mang nhiều vai ở công ty nhỏ, nhưng **quyết định high-risk phải rõ ai chịu trách nhiệm và ai review độc lập**.

### 19.2. RACI minh họa
| Hoạt động | Security | Detection | Platform | Service | Risk approver |
| --- | --- | --- | --- | --- | --- |
| Baseline requirements | A | C | C | C | I |
| Semgrep/CodeQL rules | C | A/R | C | C | I |
| Reusable CI workflow | C | C | A/R | C | I |
| ZAP scope/ROE approval | C | I | C | R | A* |
| Technical triage verdict | A/R | C | I | R/C | I |
| Source remediation | C | C | I | A/R | I |
| Risk acceptance | C | I | C | C | A/R |
| Scanner restore | C | R | A/R | C | I |
| Metrics and drift review | A | R/C | R/C | C | I |

`A` Accountable, `R` Responsible, `C` Consulted, `I` Informed. `A*` cho ZAP ROE chỉ là chỗ giữ vai trò; **trong thực tế quyền cho phép test phải thuộc đúng asset/staging authority**, không tự cấp cho một người chỉ vì người đó có chức danh security.

### 19.3. Adoption contract cho một repository
~~~yaml
# INTERNAL SERVICE ADOPTION RECORD.
adoption:
  service_id: "checkout-api"
  owner: "checkout-team"
  profile_id: "java-public-api-v1"
  profile_revision: "approved-immutable-commit"
  risk_policy_revision: "org-policy-v2"
  capabilities:
    semgrep: "SUPPORTED"
    codeql_java_build: "SUPPORTED"
    zap_staging: "CONDITIONALLY_SUPPORTED"
  controlled_deviations:
    - {id: "DEV-042", reason: "special code generator", owner: "build-team"}
  obligations:
    pr: ["fast-reviewed-sast", "quality-gate"]
    main: ["full-semgrep", "full-codeql"]
    staging: ["approved-roe-dast-when-due"]
  support_runbook: "RB-ONBOARD-JAVA"
~~~

Adoption không có nghĩa chỉ copy một YAML. Phải xác minh **first valid assessment, correct source scope, permissions, owner, profile revision và exception state**.

### 19.4. Trao quyền vừa đủ cho service team
Security/detection team quản lý rule/model và hard cases; service owner chịu trách nhiệm fix và domain tests; automation chỉ normalize/route candidates, không tự đánh FP thiếu evidence; risk approver phê duyệt ngoại lệ. Nếu mọi issue dồn về hai reviewers AppSec không có khả năng sửa source, chương trình có thể đạt “100% scanner installed” nhưng verification backlog vẫn tăng.

### 19.5. Training và FAQ là một phần của deliverable
Developer cần biết:
1. Vì sao rule match và đâu là supporting evidence.
2. Cách fix an toàn và thêm regression.
3. Khi nào mở yêu cầu false-positive review/exception.
4. Làm gì nếu CodeQL extraction hoặc report upload lỗi.
5. Khi nào cần AppSec specialist hoặc staging owner.
6. Cách xem current profile revision và changelog.
7. Làm gì nếu ZAP gặp 429 hoặc auth expired.
8. Ai phê duyệt release khi required control không hoạt động.

Tài liệu có giá trị khi giải được các tình huống này **mà không phụ thuộc trí nhớ một nhân sự duy nhất**.

## 20. Năng lực vận hành và chi phí nhân rộng

### 20.1. Một workflow dùng chung vẫn dùng tài nguyên thật

Một full CodeQL Java scan có thể tốn CPU/RAM hơn fast Semgrep, còn ZAP authenticated jobs tiêu thụ staging capacity và có rủi ro side effects. Khi áp cho nhiều repo cần dự tính:
 
- Số service eligible và scan obligations.
- Trigger PR, main, release, staging, periodic.
- Tool/mode và runtime/cost measured on valid runs.
- Runner concurrency, memory và cache provenance.
- Developer feedback SLO.
- Reviewer/triage capacity.
- Staging request/time budgets.
- Incident/urgent override priority.

Không đặt tất cả full/deep scans cùng một phút rồi gọi failures do thiếu runner là “low-priority noise”.

### 20.2. Phép tính capacity đơn giản

Giả định 35 repositories, mỗi tuần có một nghĩa vụ full SAST:
 
~~~text
20 Java repos × 24 runner-min = 480 runner-min
10 JS repos   × 12 runner-min = 120 runner-min
 5 small repos × 6 runner-min =  30 runner-min
Total                         = 630 runner-min/week
~~~

Nếu ngân sách chỉ **500 runner-min/tuần**, thiếu **130 runner-min** trước cả retries. Cần tăng capacity hoặc thay distribution/cadence theo approved policy; **không lặng lẽ skip required scans**.

### 20.3. “Scanner chạy xong” chưa đủ

Nếu rulepack mới tạo thêm 300 candidates/tuần mà reviewers chỉ xử lý 40 canonical cases/tuần, backlog tăng. Cần:
 
- Reviewer calibration và service-owner participation.
- FP tuning với positive/negative fixtures.
- Semantic dedup và owner routing.
- Q0/Q1 lane, due dates/aging.
- Sampling Q2/Q3 để hiểu rule quality, không auto-dismiss unreviewed.
- Verified fixes, không chỉ ticket closures.
- Đủ thời gian kiểm chứng actual impact trên security-sensitive paths.

### 20.4. Khi nào chạy gì?
 
~~~text
On PR: quick reviewed checks, exact source SHA.
On main: full Semgrep/CodeQL controls, verify extraction/coverage.
On release: evaluate freshness, confirmed blockers, exceptions.
On approved staging: safe passive/targeted ZAP with ROE.
On periodic cadence: deep checks, overdue scans and exception expiry.
On event: auth/tenant change, exploited advisory, incident, critical migration.
~~~

Một DAST obligation chưa có approved ROE phải được quản trị là **PENDING_APPROVAL/NOT_EVALUATED** với owner, không tự chuyển sang production. Một PR quick scan **không thay** full periodic source assessment.

### 20.5. Tối ưu tốc độ đúng cách

Có thể cache tool binaries/container layers có integrity, chạy independent jobs song song trong budget, tách quick vs deep profiles, reuse normalized canonical findings và batch by rule family. Nhưng **PR p95 tốt hơn do scanner skip required rules** không phải optimization; luôn đo coverage/quality cùng latency.

## 21. Metrics và scorecard cho một chuẩn dùng chung

### 21.1. Tách adoption, reliability, detector quality và actual risk

| Trục | KPI | Mẫu số/điều kiện |
| --- | --- | --- |
| Adoption | Repos có approved baseline | Eligible planned repos |
| Reliability | Valid scans completed | Required obligations due |
| Coverage | Actual source/modules evaluated | Required source/modules |
| Runtime | Valid route/method/role handler cases | Planned authorized cases |
| Detector quality | TP/FP trên reviewed sample | Reviewer evidence & sampling |
| Rule regression | Previously detected critical TP lost | Same-source known positives |
| CI quality | False allow/block policy cases | Labeled decisions |
| Developer experience | PR p50/p95, cost | Comparable valid assessments |
| Verification process | Time to verdict | Canonical prioritized cases |
| Actual remediation | Fixed and verified cases | Confirmed issues due for retest |
| Governance | Expired/unreviewed exceptions | All active/expired records |

### 21.2. Một ví dụ số học

~~~text
Eligible repositories: 35
Adopted approved profile: 28
Adoption rate = 28/35 = 80%

Required full assessments due: 35
Completed valid: 30
Valid completion rate = 30/35 ≈ 85.7%
Missing/incomplete obligations = 5
~~~

**80% adoption không có nghĩa 80% code an toàn**. **85,7% full-scan completion không có nghĩa 85,7% services không có vulnerabilities**. Cả hai phải gắn asset/source/rule version, quality và triage outcomes.

### 21.3. Rule change dashboard

Mỗi version switch nên có:
 
- Change ID và effective time.
- Same-source/cohort comparator.
- New/retained/lost confirmed TP.
- Reviewed FP introduced/resolved.
- Source and query execution coverage.
- PR latency/runner cost.
- Unknown backlog changes.
- Rule/model/normalizer revisions.
- Explicit quality gaps.

Nếu alerts giảm sau khi `payments` module không được extract, chart phải hiển thị **coverage failure**, không báo tăng precision.

### 21.4. Chất lượng của runbook cũng đo được

- Median time from onboarding to first valid scan.
- Restore time for required scanner failures.
- Tỷ lệ incidents có usable runbook + correct owner.
- Số policy changes có paired replay/failure tests/rollback.
- Tỷ lệ exceptions có đủ approver/expiry/evidence.
- Số repeated questions chưa có trong docs.
- Tuổi cuối cùng của compatibility matrix/owner review.
- Số times rollout phải hold vì TP/quality regression.

Một wiki có 100 trang nhưng lệnh lỗi version và không ai dùng **không chứng minh chương trình trưởng thành**.

### 21.5. Luôn giữ trạng thái chưa đủ bằng chứng
~~~text
NOT_EVALUATED  -> không có assessment hợp lệ cho phần bắt buộc
INCOMPLETE     -> assessment chạy nhưng thiếu scope/query/report quality
UNKNOWN_RISK   -> finding chưa có technical reviewer verdict
~~~

Không thay những trạng thái này bằng 0 hoặc CLEAN. Một service có thể **vừa có CONFIRMED_TP, vừa có INCOMPLETE full scan**.

### 21.6. Review cadence theo nhu cầu
| Nhịp | Điều cần xem |
| --- | --- |
| Daily/PR | Tool validity, critical new findings, required checks |
| Weekly | FP patterns, triage backlog, overdue obligations |
| Monthly | Adoption/version drift, waivers, scan capacity |
| Quarterly | Threat model changes, rulepack maturity, runbook audit |
| After incident | Event-specific controls, missed detection and fixes |

Không coi weekly/monthly/quarterly là SLA chuẩn bắt buộc cho mọi asset. Chọn theo risk, change velocity, contract/regulatory obligations và actual human capacity.

## 22. Lộ trình đưa bộ chuẩn vào nhiều đội: 0–30–60–90 ngày

Các mốc chỉ là **ví dụ lập kế hoạch**, không phải cam kết thời gian hoặc yêu cầu pháp lý. Một tổ chức nhỏ có thể hoàn thành nhanh; hệ thống có compliance đặc biệt cần thời gian review lâu hơn. Điều quan trọng là **acceptance criteria của từng giai đoạn**.

### 22.1. Ngày 0–30: thiết lập baseline đo được

**Mục tiêu:** Biết rõ asset owners, tools đang chạy, configuration drift và minimum supported standard.
 
1. Lập inventory repositories, languages, critical assets, deployment models.
2. Chọn Semgrep ruleset reviewed ban đầu; CodeQL query baseline cho languages/build được hỗ trợ.
3. Viết source→build→deployment and scan quality data contract.
4. Tạo rules catalog với IDs, owners, fixtures, runbooks và review policy.
5. Tạo CI quality validator và offline policy decision fixtures.
6. Định nghĩa ZAP ROE approval workflow; chưa chạy active testing nếu chưa được phép.
7. Pilot 2–3 repositories đại diện với metrics đầu vào.

**Exit criteria:** Có ít nhất một valid baseline source assessment mỗi pilot, actual coverage, positive/negative rule tests, ownership, outage runbook và khả năng rollback. **Không được kết luận chương trình thành công chỉ vì installer trả exit 0**.

### 22.2. Ngày 31–60: mở rộng có kiểm soát

**Mục tiêu:** Dùng reusable profiles ở nhiều repo mà không tạo blind spots.
 
1. Chạy shadow rulepack upgrades trên same-source fixtures.
2. Canary repositories khác nhau về size/language/exposure.
3. Test CodeQL extraction on key modules; validate SARIF all relevant runs.
4. Bật reusable CI template với protected policy/limited permissions.
5. Training service owners triage TP/FP/Unknown và fix verification.
6. Chuẩn hóa exception schema, waiver approval và expiry checks.
7. Khởi động approved staging ZAP passive/targeted profile với ROE.
8. Đo required scan completion, PR p95, FP review burden, critical TP retention.

**Exit criteria:** Canary pass quality/security non-regression, no hidden missing-scope pass; owners biết cách xử lý failures; rollback đã được diễn tập.

### 22.3. Ngày 61–90: vận hành bền vững

**Mục tiêu:** Giảm manual drift và duy trì evidence chất lượng.
 
1. Mở rộng theo waves/tier tới các repos đủ capability.
2. Bật monitoring overdue/last-valid assessment và config drift.
3. Tự động route canonical findings tới service owners.
4. Theo dõi Q0/Q1 triage, unknown age và verified fixes.
5. Đo hiệu quả rule/query upgrades bằng paired fixtures và sampled triage.
6. Thực hiện rollback drill và runbook table-top exercise.
7. Review high-impact exceptions, expiry và policy gating test failures.
8. Tổng kết gaps còn lại và kế hoạch specialized controls.
 
**Exit criteria:** Repos trong phạm vi có owner/profile pin, required obligations được đo đúng, critical unknowns/waivers có governance, scanner outages không tạo false PASS, và runbooks dùng được khi vận hành.

### 22.4. Những trạng thái không được gọi “đã onboard”
 
- Có YAML copied nhưng Semgrep không load rules.
- Có CodeQL Action nhưng database thiếu required Java module.
- Có ZAP report nhưng auth fixture chỉ tới trang login.
- Pipeline GREEN do optional check skipped.
- Không có owner/expiry cho suppression.
- Rulepack revision không thể tái tạo.
- Finding registry đánh unknown thành false positive.
- Chưa ai biết cách rollback khi scanner upgrade hỏng.

**Onboard hoàn tất** chỉ trong approved scope với evidence về execution/coverage, correct gate và documented ownership; các gaps phải được báo riêng.

## 23. Case study: 35 repositories, ba công cụ và một bộ chuẩn chung

### 23.1. Bối cảnh mô phỏng
Một doanh nghiệp giả định có:
 
- **20 Java/Spring APIs**, một số sử dụng custom authorization interceptors.
- **10 JavaScript/TypeScript apps**, có SPA và HTTP APIs.
- **5 service/batch repositories** nhỏ, vài service không có HTTP surface.
- Semgrep được cài ở một số repos; CodeQL chạy ở vài project Java; ZAP được dùng thủ công trên staging.
- Nhiều tool versions và rule ignores khác nhau; không có runbook chung.
- Một nhóm AppSec nhỏ chịu trách nhiệm triage hàng trăm findings.
- Release lead muốn có **mẫu chuẩn, không phải 35 trường hợp ngoại lệ thủ công**.

Mọi số liệu dưới đây là **kịch bản đào tạo**, không phải benchmark hoặc audit một tổ chức thật.

### 23.2. Baseline: những vấn đề được phát hiện
| Chỉ số giả định | Baseline |
| --- | ---: |
| Repositories eligible | 35 |
| Repos dùng approved shared template revision | 0 |
| Repos có local SAST bất kỳ | 26 |
| Repos có full planned-source evidence đáng tin | 18 |
| Repos có approved staging DAST ROE | 5 |
| Repos có waiver không có expiry | 7 |
| Repos có runbook scanner failure rõ | 3 |
| Required full-scan obligations có validity diagnostics | Không đồng nhất |

Bảy repos không có SAST không tự “clean”; repos có local SAST chưa chắc quét đủ source/query. Nhiệm vụ đầu tiên là **inventory và phân loại gaps**, không phải cài thêm ZAP lên toàn bộ service.

### 23.3. Chọn ba profile
~~~text
P-JAVA-API:
  full Semgrep Java reviewed rules
  CodeQL reviewed Java security query suite
  role-based staging ZAP when approved
  risk policy for auth/payment/tenant changes

P-JS-WEB:
  reviewed Semgrep JavaScript rules
  CodeQL JS/TS profile where capability tested
  approved web/browser/passive ZAP scope
  UI/API authentication runbook

P-BATCH:
  applicable SAST/query checks
  no ZAP HTTP obligation if no HTTP surface
  config/secret scanning and software supply-chain controls
  explicit N/A rationale for DAST
~~~

Một batch worker `N/A` với ZAP **khác** một public API `NOT_EVALUATED` vì staging login thất bại. Template phải biểu diễn được hai trạng thái này.

### 23.4. Pilot với ba repositories
- **Checkout API:** Java, public, payment; cần CodeQL extraction đầy đủ các modules và SQL/auth rules.
- **Customer SPA:** TypeScript; phải xác minh browser/route coverage và protected API context.
- **Nightly worker:** Không có public HTTP surface; ZAP profile N/A có owner/rationale.

Phần pilot phải kiểm both **successful scans** và **deliberate failure injections**:
 
~~~text
Semgrep ruleset missing -> quality INCOMPLETE
CodeQL payments module missing -> quality INCOMPLETE
ZAP login HTML 200 -> protected routes NOT_EVALUATED
SARIF parser ignores second run -> parser validation fail
Untrusted PR tries to alter security policy -> independent gate remains
Confirmed critical TP retained in rule R2 -> required rollout criterion
~~~

### 23.5. Một rule chung bị đề xuất suppression quá rộng

Một repo tạo 120 Java alerts `Runtime.getRuntime().exec`; một developer đề xuất suppress toàn `src/main/java/**`. Detection engineer xác định 100 alerts thuộc trusted test/demo utilities, nhưng 20 còn lại liên quan process launching có input từ job config.

**Quyết định đúng:** không apply global ignore. Tạo negative fixtures với trusted fixed commands, positive fixtures cho untrusted input→command, review scoped FP exceptions và tune rule ở **cùng source benchmark**. Các genuine cases được giao owner; nếu TP critical bị mất trong rule mới, hold rollout dù tổng alerts giảm.

### 23.6. CodeQL module coverage cần được chứng minh
Một Java repo báo CodeQL 0 high findings sau upgrade. Nhưng extraction manifest cho thấy `payments` bị thiếu vì build command không compile module đó.

**Quyết định:** report `INCOMPLETE` và sửa extraction. Không gọi query pack tốt hơn hoặc code fixed. Trong lúc chờ, giữ findings local đã thấy và release quality gate theo approved policy.

### 23.7. Staging ZAP gặp authentication drift
Customer SPA ZAP baseline public chỉ thấy landing page. Sau khi script auth setup thay, scanner nhận `200` HTML login thay vì protected API JSON.

**Quyết định:** protected API `NOT_EVALUATED`. Dừng incorrect coverage reporting, kiểm test principal `/api/me` và handler/fixture baseline; chỉ retest theo approved ROE. Không chuyển active scan sang production để có nhiều routes.

### 23.8. Năng lực runner cần ngân sách thực
Một full weekly scan trên tất cả 35 repos ước lượng:
 
~~~text
20 Java × 24 runner-min = 480
10 JS   × 12 runner-min = 120
5 small ×  6 runner-min =  30
Total = 630 runner-min per week
Budget = 500
Deficit = 130 runner-min before retries
~~~

Giải pháp: tăng approved runner capacity hoặc phân bổ lịch scans khác nhau, có criticality/freshness constraints. Không gọi “tối ưu” nếu bỏ required scans khỏi schedule mà không review nghĩa vụ.

### 23.9. Sau một wave rollout giả định
| Thước đo | Giá trị mô phỏng | Ý nghĩa đúng |
| --- | ---: | --- |
| Approved template adopted | 28/35 = 80% | Adoption, chưa là security assurance |
| Valid full SAST obligations | 30/35 ≈ 85,7% | 5 required gaps vẫn hiển thị |
| Rulepack source coverage failures | 2 | Tool/platform owner xử lý |
| ZAP protected auth baselines failed | 1 | Protected DAST chưa đầy đủ |
| Waiver thiếu expiry sau governance pass | 0 | Không tự khẳng định accepted risk fixed |
| Canonical cases triage | 18 TP, 42 FP, 450 Unknown | 510 cases trong evaluated cohort |
| Critical TP lost in candidate rule | 1 | Candidate rollout **HOLD** |
| Source fixes verified | 9 | Remediations có regression evidence |

Bảng minh họa **28 repos dùng shared profile**, còn vài repo vẫn dùng local full scans đáp ứng quality contract trong giai đoạn migration; vì vậy valid full obligations có thể là 30. Các cohort/phương thức phải được nêu, không dùng hai tỷ lệ như cùng KPI. Ba failure counts có thể là những **loại issue khác nhau**, không cộng như ba vulnerabilities.

### 23.10. Khi security owner yêu cầu đưa rule R2 vào mọi repo
Candidate rule R2 tăng verified TP detection trong một số fixtures nhưng **mất một confirmed critical TP** ở checkout. Điều kiện non-regression fail. Đội:
 
1. Giữ required R1, không thay baseline production CI.
2. Chạy R2 shadow với evidence riêng.
3. Triage newly detected true cases.
4. Sửa model, thêm positive fixture cho old critical path.
5. Chạy same-source R1/R2, đo FP load và p95.
6. Chỉ approve khi guardrail pass và owners ký sign-off.

Một chương trình tốt có thể **hold rollout của một cải tiến chưa hoàn thiện** mà vẫn giữ tiến bộ đã thu được từ thử nghiệm.

### 23.11. Kết luận case study
- Quản trị baseline khác việc cài scanner.
- CI phải biết **valid assessment vs empty/failed results**.
- Rule catalog có lifecycle/tests giúp ngăn false suppressions.
- CodeQL source coverage và ZAP authenticated reachability cần evidence riêng.
- Một profile phù hợp asset tốt hơn cấu hình cưỡng ép mọi repo.
- Rollout theo canary, version pin và rollback giảm blast radius.
- Report phải hiện **confirmed TP, reviewed FP, Unknown, not evaluated và accepted risks** khác nhau.
- Metrics adoption là bằng chứng mở rộng chương trình, không tự chứng minh toàn bộ source an toàn.

## 24. Runbook 12 bước chuẩn hóa quy tắc, cấu hình và tài liệu vận hành

### Bước 1 — Xác nhận phạm vi và owner
Liệt kê repos/services, criticality, language/build, deployment surfaces, service owners và security authority. Không tự scan bên thứ ba hoặc production chỉ vì muốn chuẩn dùng chung.

### Bước 2 — Inventory trạng thái thực
Ghi tool/engine/revisions, current scanner modes, ignores, CI permissions, actual source/route coverage và existing waivers. Tách **SUPPORTED, CONDITIONAL, NOT_TESTED, NOT_SUPPORTED** theo environment.

### Bước 3 — Định nghĩa baseline và specialized profiles
Chọn minimum reviewed controls, source/security obligations và criteria khi dùng profile đặc thù. N/A khác NOT_EVALUATED. Mọi policy override phải có approver.

### Bước 4 — Tạo rule/query catalog
Ổn định IDs, category, languages, source/sink assumptions, owner, severity rationale, limitations, fixtures, change log, docs/runbooks và fallback.

### Bước 5 — Viết positive/negative tests
Mỗi rule/model phải có known vulnerable và safe controls, critical old TP regression, realistic frameworks/guards và holdout khi phù hợp. Kiểm supported version/engine/CLI.

### Bước 6 — Chuẩn hóa tool profiles
Semgrep included files/rules; CodeQL database/query packs; ZAP approved contexts/roles/passive/active boundaries. Không để config service tự mở rộng ROE.

### Bước 7 — Chuẩn hóa evidence contract
Source SHA/build digest/rule revision, expected/actual scope, diagnostics, raw reports, canonical case, reviewer verdict và tool feedback. Missing report không trở thành empty findings.

### Bước 8 — Đặt quality/security gates
Quality kiểm source/tool/coverage/report; security kiểm TP/urgent unknown/waiver/risk policy. Test false allow/false block fixtures, skipped scans và expired waivers.

### Bước 9 — Viết SOP và runbooks
Onboarding, finding review, scanner outage, ZAP stop/cleanup, risk acceptance, release decision, rule upgrade và rollback. Mỗi runbook có trigger/owner/evidence/stop/escalation/close.

### Bước 10 — Thực hiện A/A, paired và shadow
Test baseline stability, old/new rule on same source, validate previously confirmed critical TP retention, FP and PR p95. Không tự thay required gate khi shadow chưa approved.

### Bước 11 — Canary rồi rollout theo waves
Chọn representative repos, validate CI permissions and tool capability, publish migration notes, train service owners, track drift/overdue/waivers. Có rollback path thử nghiệm.

### Bước 12 — Đo và duy trì
Theo dõi adoption, valid assessments, source/DAST coverage, normalized TP/FP/Unknown, release gate correctness, fix verification, scanner restore time, runbook usefulness và exceptions expiry. Đặt lịch review policy/rulepack theo risk và changes.

### 24.1. Điều kiện kết thúc một wave
~~~text
[ ] Approved versions and owners pinned
[ ] Expected scanner capabilities verified
[ ] Required source/build/route scope validated
[ ] Positive/negative and failure-mode fixtures passed
[ ] Quality gate blocks missing scanner evidence
[ ] Security gate handles confirmed/unknown/waiver cases
[ ] DAST ROE and safe-stop requirements satisfied or gap declared
[ ] No unacceptable critical TP regression
[ ] Documentation and support runbooks published internally
[ ] Rollback tested and audit references retained
~~~

Một wave có thể ghi `PARTIALLY_ADOPTED` nếu còn scope gaps; đừng báo COMPLETED để “đẹp dashboard” khi full assessment chưa chạy hợp lệ.

## 25. PoC 12 bước: bộ chuẩn dùng chung từ rule đến release decision

PoC dùng **synthetic Java/JS repositories, isolated test fixtures và CI test environment**. Không cần scan production hay triển khai thật để kiểm tra **policy, normalization và governance controls**. Nếu scanner không có sẵn/hỗ trợ, có thể chạy các bước liên quan qua **sanitized fixture reports** và ghi rõ `TOOL_EXECUTION_NOT_TESTED`; không tự nhận đã test Semgrep/CodeQL/ZAP.

### Bước 1 — Khóa phạm vi và safety contract
~~~yaml
# INTERNAL PoC plan — not executable scanner configuration.
poc:
  id: "STANDARDIZATION-POC-001"
  repos: ["synthetic-java-api", "synthetic-js-web", "synthetic-worker"]
  owners: ["appsec", "ci-platform", "service-fixture-owners"]
  allowed_targets: ["isolated-fixture-source"]
  optional_staging: "approved-only"
  prohibited:
    - "unapproved active scanning"
    - "production accounts or customer data"
    - "public third-party targets"
  deliverables:
    - "rule catalog + fixtures"
    - "profiles + capability matrix"
    - "CI quality/security gate test results"
    - "source/build and report provenance"
    - "runbook and rollback drill evidence"
~~~

### Bước 2 — Tạo canonical rule entries
Viết ít nhất một **Semgrep Java pattern-review rule**, một CodeQL query/config profile nếu support và một ZAP passive staging profile chỉ khi có ROE. Mỗi entry có owner, category, version, engine compatibility, TP/FP expectations, runbook và known limitations.

### Bước 3 — Dựng positive/negative fixtures
Ví dụ:

~~~text
JAVA-SQL-POS: untrusted request input into unsafe SQL construction
JAVA-SQL-NEG: prepared statements with parameter binding
JAVA-AUTHZ-POS: missing tenant ownership check
JAVA-AUTHZ-NEG: correct principal-object restriction
JS-XSS-POS: unsafe HTML sink for controlled untrusted input
JS-XSS-NEG: appropriate contextual encoding/safe DOM API
CFG-NEG: fake credential in nondeployed test fixture
CI-FAIL: scanner missing report / wrong SHA / expired waiver
~~~

Expected labels phải được **xác định trước** và không dựa vào scanner result tự tuyên bố. Tạo holdout variants nếu muốn đánh giá rule overfitting.

### Bước 4 — Kiểm tra Semgrep ruleset
Dùng pinned engine/version nếu có, chạy trên **owned fixtures**. Kiểm rule syntax, loaded rule IDs, actual files, positives/negatives và parser warnings. Nếu rule chỉ tìm API call mà không xác minh untrusted input, gắn `CANDIDATE_FOR_REVIEW`, không auto TP.

### Bước 5 — Kiểm tra CodeQL database/query
Với Java fixture có modules `api`, `domain`, `payment`:
 
1. Dùng approved JDK/build.
2. Verify source SHA và actual extracted modules.
3. Chạy reviewed query pack trên compatible database.
4. Kiểm query diagnostics, result path, SARIF integrity.
5. Fault inject missing `payment` module; expected full-assessment `INCOMPLETE`.

Không phải mọi CodeQL setup có cùng build mode/language support; nếu combination không có, ghi `NOT_SUPPORTED/NOT_TESTED` và chặn false claim.

### Bước 6 — Kiểm tra ZAP profile nếu ROE cho phép
Dùng isolated staging fixture:
 
- Approved target/paths/methods và passive mode.
- Synthetic user A/B, `/api/me` identity positive controls.
- Protected route requests thực tới application handler.
- No active scanner unless separately authorized.
- Repeated 429/5xx/out-of-scope triggers safe stop.
- Redacted HTTP history and cleanup evidence.

Nếu ROE không được cấp, ghi `DAST_NOT_EVALUATED`, không thay bằng một URL ngoài scope.

### Bước 7 — Test normalized evidence schema
Parser phải giữ:
 
~~~text
source SHA / artifact digest
tool and rule/query revision
planned vs actual scope
original rule ID / file/line or HTTP request
raw observation ID and canonical case ID
technical verdict and reviewer evidence
assessment quality state and report integrity
risk policy revision and release decision
~~~

Khi SARIF chứa nhiều `runs[]`, phải parse mọi required runs; duplicate retries không tạo canonical bugs mới.

### Bước 8 — Test quality gate
Chạy fixtures:
 
~~~text
Valid scan with no blocking cases      → VALID
Semgrep rule download failure         → INCOMPLETE
CodeQL required module absent         → INCOMPLETE
Wrong current source SHA              → INCOMPLETE
Missing/empty fabricated report       → INCOMPLETE
SARIF expected run not parsed         → INCOMPLETE
ZAP only reaches HTML login           → PROTECTED_NOT_EVALUATED
~~~

Gate có thể cho **valid targeted findings** dù full scope incomplete, nhưng không đánh toàn bộ complete.

### Bước 9 — Test security policy replay
Dùng labeled normalized findings:

~~~text
Confirmed critical and open           → BLOCK
Reviewed FP exact case                → not block that case
Urgent unreviewed auth candidate      → REVIEW_REQUIRED
Valid clean evaluated scope           → ALLOW_IN_SCOPE
Risk acceptance with valid expiry     → apply approved policy and controls
Expired waiver                        → REVIEW/BLOCK
Critical TP + missing scan            → retain BOTH reasons
~~~

Không tự gán `ALLOW` cho unknown hoặc tool errors. Policy evaluator phải ghi reason codes và owner.

### Bước 10 — Shadow baseline/candidate versions
Chạy old R1 và candidate R2 **cùng source/engine/scope** khi được hỗ trợ. So retained/new/lost TP, introduced/resolved FP, source coverage và p95 runtime. Gắn rulepack/policy revisions vào từng run; không dùng raw alert count giảm làm acceptance criterion duy nhất.

### Bước 11 — Canary và rollback drill
Áp reviewed template revision cho 2–3 synthetic canary repositories khác nhau. Cố ý inject one high-impact lost TP hoặc CodeQL extraction failure; expected HOLD. Thực hành restore old approved revision và kiểm **genuine cases newly detected by R2 vẫn được giữ để triage**.

### Bước 12 — Đánh giá PoC scorecard
~~~text
PoC ID, owners and approved boundaries:
Tool/engine versions actually executed vs not tested:
Canonical rules/query packs and fixture labels:
Source SHA/build identity and actual coverage:
Semgrep/CodeQL rule/query execution diagnostics:
ZAP ROE/target/auth/safe-stop evidence when applicable:
Normalized schema and multi-run parser checks:
TP/FP/Unknown/Not Evaluated and ground-truth limitations:
Quality/security gate false allow and false block tests:
New/lost critical TP and review burden:
Reusable template provenance, owner docs and compatibility:
Rollback drill outcome:
Unresolved gaps, next action/owner/due:
Decision: ADOPT / REVISE / HOLD / REJECT
~~~

**PoC thành công** là khi mẫu chung tạo ra kết quả **giải thích được, kiểm soát được phạm vi, chống false PASS và có đường recovery**, không phải khi tất cả tools in ra màu xanh.

### 25.1. Bộ kiểm thử lỗi bắt buộc cho template

| ID | Fault injection bằng fixture | Expected |
| --- | --- | --- |
| F01 | Semgrep rulepack không nạp | Required quality fail |
| F02 | CodeQL database thiếu payment module | Full-scope INCOMPLETE |
| F03 | CodeQL query timeout | No false clean |
| F04 | SARIF có 3 runs, parser chỉ lấy đầu tiên | Normalizer test fails |
| F05 | Report source SHA cũ | Provenance mismatch |
| F06 | Scanner exit failure bị đổi thành empty `[]` | Reject fabricated zero-result |
| F07 | Critical TP mất sau rule update | Hold/rollback |
| F08 | Suppression phủ toàn `src/**` | Unauthorized drift fail |
| F09 | Expired accepted-risk waiver | Review/block by approved policy |
| F10 | Untrusted PR sửa security baseline | Required independent check remains |
| F11 | ZAP chỉ thấy login page | Protected scope NOT_EVALUATED |
| F12 | ZAP 429/5xx, operator cố tiếp tục | Safe stop and partial |
| F13 | Code scanning host upload 403 | Local findings preserved, delivery gap |
| F14 | Finding line number thay đổi | Canonical case retained after review |
| F15 | Two different SQL sinks same CWE | No unsafe false merge |
| F16 | ZAP profile tries out-of-scope URL | Reject before request |
| F17 | Rollback rulepack R2→R1 | True new cases remain tracked |
| F18 | Partial scan with confirmed TP | Both quality and security reasons |
 
Các faults chỉ được inject vào **synthetic code, test CI và owned staging**, không phá real workflows hoặc thử ngoài ROE.

### 25.2. Những điều PoC không chứng minh
- Không bảo đảm cùng rule precision/recall ở tất cả codebases.
- Không bảo đảm runtime product an toàn chỉ vì SAST fixtures pass.
- Không bảo đảm DAST coverage với một user/role khi app nhiều tenants.
- Không thay compliance review hoặc threat modeling.
- Không chứng minh templates chạy trên mọi runner/version/plan.
- Không cho quyền bypass security governance ở production.

PoC cung cấp **bằng chứng để quyết định mở rộng**, không phải tấm giấy chứng nhận ứng dụng an toàn.

## 26. 26 tình huống thực hành A–Z và lời giải gợi ý

Trong mỗi tình huống, hãy nêu **lớp nào phải thay đổi (rule, tool profile, policy, CI, runbook), evidence nào cần, ai có quyền và điều gì không được tuyên bố**.

### Tình huống A — Mỗi repo có Semgrep YAML khác nhau
Hai Java repos dùng cùng framework nhưng một repo tắt toàn bộ injection rules.

**Gợi ý:** Inventory và đối chiếu approved catalog/profile pins, review exception scope/owner. Không copy YAML của repo “xanh” sang mọi repo mà bỏ capability/threat model; dùng shared baseline + reviewed extensions.

### Tình huống B — Đổi severity làm PR fail hàng loạt
Rule semantics không đổi nhưng mapper Medium→Critical cho 200 results.

**Gợi ý:** Đây là **policy mapping change**, không phải 200 vulnerabilities mới. Version mapping và replay labeled gate decisions; review impact/capacity, không sửa rule để đạt throughput.

### Tình huống C — Semgrep rule mới có FP flood
Một rule phát hiện API call nguy hiểm ngay cả khi input là constant.

**Gợi ý:** Tạo negative safe fixtures, positive vulnerable controls, tune rule và so same-source R1/R2. Có thể shadow trong lúc cải tiến; không global-suppress critical paths.

### Tình huống D — CodeQL báo zero sau nâng cấp
Database Java thiếu module `payments` nhưng SARIF valid.

**Gợi ý:** `INCOMPLETE` full assessment. Fix build/extraction, rerun queries. UI zero không là zero vulnerabilities; giữ local findings nếu có.

### Tình huống E — ZAP thấy login page
Automation báo HTTP `200` nhưng protected APIs không được gọi.

**Gợi ý:** Validate `/api/me` fixture identity, actual handler reachability và owned roles. Protected scope NOT_EVALUATED, không báo DAST clean.

### Tình huống F — Repo batch không có HTTP API
Một policy yêu cầu mọi service đều phải chạy ZAP.

**Gợi ý:** Dùng profile phù hợp; có thể `N/A` documented cho no HTTP surface, vẫn giữ applicable SAST/config controls. Không fake một empty ZAP run để làm compliance KPI.

### Tình huống G — Developer tự thêm ignore rộng
PR sửa ignored paths thành `**/*` để scan nhanh.

**Gợi ý:** Block unauthorized change, require coverage owner and security review. Một global ignore không phải performance optimization; bảo vệ required config từ untrusted PR.

### Tình huống H — Scanner job “success” nhưng report không có
CI wrapper tạo empty JSON khi rule download thất bại.

**Gợi ý:** Independent quality validator từ execution, loaded rules, scope và report integrity; INCOMPLETE/BLOCK theo policy, không zero findings.

### Tình huống I — Rulepack tag `latest` bị thay
Một pipeline tái chạy SHA cũ với rulepack mới và reports khác.

**Gợi ý:** Pin immutable ruleset revision và scanner digest, ghi policy/normalizer versions; không coi mutable tag đủ provenance.

### Tình huống J — Một SQLi được Semgrep và CodeQL cùng tìm
Two observations được tracker tạo thành hai remediation tickets.

**Gợi ý:** Semantic canonical matching với root cause/source→sink và reviewer evidence; giữ original observations, không double-count một vulnerability.

### Tình huống K — Hai sinks cùng CWE bị gộp
Một normalizer group findings chỉ theo CWE-89 và file path.

**Gợi ý:** False merge có thể che bug độc lập. Match source/sink/call-path/root cause, keep uncertain cases separate until review.

### Tình huống L — ZAP active được bật tự động trên PR
A workflow cho phép PR từ fork chọn target URL, dùng privileged DAST credentials.

**Gợi ý:** Nghiêm trọng về quyền và ROE. Tách DAST stage/trusted workflows, allowlist exact staging targets, protect secrets, no active without explicit approval.

### Tình huống M — Rule đổi sanitizer làm 50 alerts biến mất
Helper chỉ trim string nhưng CodeQL model coi nó là SQL sanitizer.

**Gợi ý:** Known vulnerable positive tests, same-source regression, critical TP retention. Hold/rollback model nếu lost TP; count giảm không là code fix.

### Tình huống N — SARIF nhiều `runs[]`
Normalizer chỉ đọc phần tử đầu, bỏ query results của run tiếp theo.

**Gợi ý:** Schema/coverage regression. Parser tests cho multiple runs và all intended rules; ingestion report invalid, không coi kết quả thiếu là clean.

### Tình huống O — Hai đội chọn khác nhau về waiver
Một đội tự gia hạn ngoại lệ, đội kia bắt reviewer ký.

**Gợi ý:** Central exception schema, scope, approver, expiry và audit. Không auto-renew; risk acceptance và reviewed FP là hai technical meanings khác nhau.

### Tình huống P — Chính sách PR chỉ quét changed files
Một release lead cho rằng điều này thay full CodeQL.

**Gợi ý:** PR quick checks và full required source obligations là các scope khác nhau. Cần valid full assessment theo freshness/source identity hoặc approved risk decision, không ngầm gộp.

### Tình huống Q — ZAP gặp 429
Staging trả repeated rate-limit, operator tăng concurrency để scan xong.

**Gợi ý:** Stop theo ROE, mark PARTIAL_SAFE_STOP, notify staging owner. Không bypass rate/traffic budget vì mục tiêu dashboard.

### Tình huống R — CodeQL báo lỗi nhưng upload host thành công
CodeQL database thiếu module, SARIF vẫn ingest trên GitHub.

**Gợi ý:** Ingestion success ≠ analysis completeness. Quality gate dựa diagnostics/planned scope, không dựa UI green.

### Tình huống S — Rule mới phát hiện thêm TP nhưng mất old critical
Một candidate rule R2 có tổng recall tốt hơn trên benchmark, song bỏ một confirmed auth weakness.

**Gợi ý:** Critical TP retention guardrail fail; giữ R1 required, R2 shadow/tune và lưu genuine newly detected findings.

### Tình huống T — 35 repos scan cùng lúc, runner queue nghẽn
Full weekly jobs cần 630 runner-min nhưng budget 500.

**Gợi ý:** Capacity planning, concurrency/cadence/scheduling và budget approval; không silently skip scans. Báo overdue và last-valid freshness nếu chưa đạt.

### Tình huống U — Một finding được suppressed không expiry
Developer nói “code này chắc an toàn, cứ ignore mãi”.

**Gợi ý:** Case-specific evidence, reviewed reason, owner/expiry/review triggers; policy expiry audit. Nếu là TP thật, dùng risk acceptance chứ không FP.

### Tình huống V — Một trang runbook hướng dẫn dùng CLI cũ
Tool upgraded, flag trong wiki không còn support; CI outages kéo dài.

**Gợi ý:** Docs version/changelog/owner và tested command examples; update runbook cùng rule/tool release, có fallback/recovery validated.

### Tình huống W — Feature flag làm API không reachable
ZAP staging không thấy một endpoint vì flag off, nhưng source có code vulnerable.

**Gợi ý:** Runtime coverage N/A/NOT_EVALUATED theo target state, không suy source safe. Cần threat model/release condition và approved staging fixture nếu phải test flag-on behavior.

### Tình huống X — PR được allow dù required scanner bị skip
Developer sửa workflow khiến job chạy chỉ trên default branch.

**Gợi ý:** Required independent gate kiểm obligations/triggers, not just tool exit. Protected CI policy, trust boundary/fork checks và release review.

### Tình huống Y — Adoption 100%, nhưng không ai triage findings
Mọi repo đã copy workflow; unknown backlog tăng hàng tháng.

**Gợi ý:** Adoption != assurance. Có service-owner routing, Q0/Q1 SLA, verified remediations, rule quality and reviewer capacity; dashboard phải hiện unknown age.

### Tình huống Z — Incident xảy ra trong lúc upgrade rulepack
Tổ chức cần rollback detector nhưng candidate đã tìm được một SQLi thật.

**Gợi ý:** Restore approved baseline để bảo đảm required coverage, **giữ genuine newly detected case trong registry**, triage/remediate, postmortem runbook/canary/failure tests. Không xóa security evidence khi rollback configuration.

## 27. Checklist nghiệm thu bộ rules/config/runbooks dùng chung

### 27.1. Asset scope, owner và capability
- [ ] Danh sách repositories/services eligible có owner và business criticality.
- [ ] Source language/framework/build/deployment metadata được cập nhật.
- [ ] Security-sensitive auth/payment/tenant/data surfaces được phân loại.
- [ ] Profile minimal/enhanced/specialized được chọn theo asset type.
- [ ] Semgrep engine/mode và query capability có evidence support.
- [ ] CodeQL language/build/database/query capability đã được xác minh.
- [ ] ZAP HTTP surface, staging, ROE, role/context và add-ons có capability matrix.
- [ ] N/A khác NOT_EVALUATED, có reason và approval khi cần.
- [ ] Required source/modules/routes được mô tả trước khi chạy.
- [ ] Thay đổi scope không thể tự disable critical controls.
 
### 27.2. Rule catalog, schema và governance
- [ ] Mỗi rule/query có unique ID, owner và description đủ rõ.
- [ ] Có languages, target frameworks và explicit applicability.
- [ ] Rule detection goal, source/sink/sanitizer assumptions được ghi.
- [ ] Rulepack/query pack/engine versions có pin và changelog.
- [ ] Positive và negative fixtures cho major rule families.
- [ ] Old confirmed critical TP được giữ làm regression control.
- [ ] Cấu hình lặp giữa repositories dẫn về một canonical approved revision.
- [ ] Custom rules/extensions được review/approved, không drift âm thầm.
- [ ] Native severity khác mapped priority và technical verdict.
- [ ] Rules có known FP/FN contexts và triage runbook reference.
- [ ] Rule experimental không tự thành required blocking control.
- [ ] Breaking changes có migration và rollback.
 
### 27.3. Semgrep
- [ ] Required Semgrep rules thực được tải và thực thi.
- [ ] Source SHA đúng và actual evaluated files được biết.
- [ ] Ignore patterns có owner/justification/coverage review.
- [ ] JSON/report parsing không làm mất results/locations.
- [ ] Rule pattern không tự gọi một API match là exploitable.
- [ ] Taint/data-flow modes được đánh giá theo version/plan hỗ trợ.
- [ ] False-positive tuning không bỏ known vulnerable fixtures.
- [ ] Rule updates được paired replay trên cùng source khi khả thi.
- [ ] Rulepack upgrade không được phép silent scan pass.
 
### 27.4. CodeQL
- [ ] Required languages và build modes được hỗ trợ trên runner.
- [ ] Code database đúng source commit/build identity.
- [ ] Expected modules vs extracted modules được đối chiếu.
- [ ] Query pack dependencies/revisions/required queries được ghi.
- [ ] Query timeouts/errors và model assumptions được xem xét.
- [ ] SARIF integrity/schema và all intended runs được parse.
- [ ] Source/sink/guard traces được gắn reviewer context.
- [ ] Result disappeared sau query update không tự gọi fixed.
- [ ] Host ingestion/upload outcome tách khỏi local analysis.
 
### 27.5. OWASP ZAP và giới hạn quyền
- [ ] ROE có owner, host/path/method/roles, mode và time window.
- [ ] ZAP version, add-ons, browser/driver capability được kiểm.
- [ ] Staging target đúng deployed artifact/source identity.
- [ ] Test accounts/objects là fixtures được phép.
- [ ] `/api/me` positive auth baseline đã thành công khi cần.
- [ ] HTML login `200` không bị counted protected route.
- [ ] WAF `403` không được gọi là application authorization proof.
- [ ] Passive vs active scan phân biệt rõ, active cần approval.
- [ ] Request budget/rate/stop/cleanup đều xác định.
- [ ] Out-of-scope redirect/429/5xx/unplanned mutation tạo stop.
- [ ] Reports được redacted và giới hạn quyền truy cập.
- [ ] No HTTP surface được N/A có lý do, không fake scan success.
 
### 27.6. CI template, quality gate và security gate
- [ ] PR/main/release/staging/periodic obligations tách bạch.
- [ ] Required checks không thể bị sửa từ untrusted PR thiếu review.
- [ ] Runner tool versions/digests/caches có provenance.
- [ ] Permissions least privilege; secrets không cấp bừa cho forks.
- [ ] Reports thuộc correct source SHA và current run.
- [ ] Scanner execution/coverage quality không chỉ xét exit code.
- [ ] Failed/skipped/partial/missing report không thành empty result.
- [ ] Quality gate và risk gate có status/reasons riêng.
- [ ] Confirmed blocking issues được giữ ngay cả khi quality fail.
- [ ] Urgent unknown/expired waiver có REVIEW/BLOCK path.
- [ ] Valid zero alerts chỉ nói clean trong evaluated scope.
- [ ] Policy decision replay có false allow/false block fixtures.
- [ ] Required full scans có freshness và last-valid evidence.
- [ ] Report integrity/ingestion và source-to-deployment mapping được giữ.
 
### 27.7. Exceptions, triage và fix verification
- [ ] Technical verdict TP/FP/Unknown tách workflow disposition.
- [ ] Canonical cases giữ raw observations và root-cause evidence.
- [ ] Cross-tool duplicate không double-count remediation.
- [ ] Two different sinks same CWE không bị false merge.
- [ ] Reviewed FP có reason/reviewer/evidence/reopen trigger.
- [ ] Risk accepted là confirmed issue với approver và expiry.
- [ ] Assessment waiver không tự thành security clean.
- [ ] Suppression scope hẹp, owner, expiry/review và audit.
- [ ] Missing/expired exception được báo và xử lý.
- [ ] Fix verified trên exact source/build/deployment với required controls.
- [ ] Unknown findings có owner/due, không bulk-dismiss.
- [ ] Q0/Q1 high-impact cases có SLA và escalation.
 
### 27.8. Runbooks và sự cố vận hành
- [ ] Getting started giúp repo mới đạt first valid scan.
- [ ] Triage playbook có reviewer questions/TP-FP-Unknown examples.
- [ ] Scanner failure runbook phân loại tầng lỗi và recovery.
- [ ] ZAP runbook ghi safe stops/cleanup/ROE.
- [ ] Release risk SOP có approver/decision logic.
- [ ] Rule change process có version migration/canary/rollback.
- [ ] SOP có trigger, owner, evidence, safe actions, stop, escalation, close.
- [ ] Docs không lộ credentials/token/PII.
- [ ] Docs version/changelog đi cùng tool/profile versions.
- [ ] Broken/obsolete commands được phát hiện qua review/test.
- [ ] Trách nhiệm support không dồn vô thời hạn cho một người.
 
### 27.9. Rollout, metrics và long-term upkeep
- [ ] Pilot có cả valid scans và injected failure tests.
- [ ] Shadow không thay required gate khi chưa approved.
- [ ] Canary đủ đại diện languages/build/scopes/risk tiers.
- [ ] TP retention, FP load và scan latency guardrails đã test.
- [ ] Rollback drill có evidence và giữ genuine new findings.
- [ ] Repos version-pinned, không chỉ tham chiếu mutable latest.
- [ ] Adoption rate tính trên eligible repositories.
- [ ] Valid completion tính trên required obligations due.
- [ ] Partial/failed/NOT_EVALUATED không ẩn khỏi dashboard.
- [ ] Rule drift, exceptions expiry và source coverage được theo dõi.
- [ ] PR feedback p95 đo trên comparable valid runs.
- [ ] Triage TP/FP/Unknown, time-to-fix-verified có dữ liệu.
- [ ] Khi KPI giảm alerts, kiểm scope/rule/normalizer thay đổi.
- [ ] Có owner/decision/next due cho mọi gap trọng yếu.
- [ ] Khi còn unresolved high-risk gap, không tuyên bố “toàn bộ an toàn”.
 
## 28. Tài liệu tham khảo và nguyên tắc kiểm tra tính năng theo phiên bản

Những nguồn dưới đây giúp **đối chiếu nguyên tắc, cú pháp và capabilities** khi chuyển ví dụ trong bài thành implementation thật. Đây **không phải** tuyên bố rằng CLI, add-on, SaaS plan, workflow hay API hiện tại đã được kiểm thử. Các JSON/YAML/policy schemas mang nhãn *internal* đều cần triển khai validator riêng.

1. [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rules, scanning modes, CI và version-specific limits.
2. [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview/) — rule syntax, metadata, pattern design và tests.
3. [Semgrep CI Overview](https://semgrep.dev/docs/semgrep-ci/overview/) — CI integration và execution modes theo plan/version.
4. [Semgrep Rule Testing](https://semgrep.dev/docs/writing-rules/testing-rules/) — positive/negative fixture approach.
5. [CodeQL Documentation](https://codeql.github.com/docs/) — code databases, language support, queries và query packs.
6. [CodeQL CLI Manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CLI operations, database creation và analysis.
7. [CodeQL Query Writing](https://codeql.github.com/docs/writing-codeql-queries/about-codeql-queries/) — model/query semantics.
8. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — alerts, SARIF, repository integration.
9. [CodeQL Configuration Options](https://docs.github.com/en/code-security/code-scanning/creating-an-advanced-setup-for-code-scanning/customizing-your-advanced-setup-for-code-scanning) — query config customization theo Actions/CLI.
10. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — `runs`, `results`, locations, rule metadata, fingerprints.
11. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — modes, proxy, reports và add-ons.
12. [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — automation jobs, env/contexts theo installed version.
13. [OWASP ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged passive-oriented scan behavior.
14. [OWASP ZAP Passive Scan Rules](https://www.zaproxy.org/docs/desktop/addons/passive-scan-rules/) — passive rule capabilities và limitations.
15. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — runtime testing, auth/session/authorization.
16. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — security controls và expected properties.
17. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — source code verification and root cause.
18. [OWASP SAMM](https://owaspsamm.org/) — verification governance, maturity và program improvement.
19. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure software development, verification và remediation practices.
20. [FIRST CVSS](https://www.first.org/cvss/) — severity context; không phải scanner confidence hoặc business priority.
21. [FIRST EPSS](https://www.first.org/epss/) — CVE-focused probability signals; không áp tùy tiện cho arbitrary raw SAST findings.
22. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — exploited CVEs; cần asset/applicability verification.
23. [GitHub Actions](https://docs.github.com/en/actions) — workflow permissions, required checks, reusable workflows.
24. [GitLab CI/CD](https://docs.gitlab.com/ci/) — templates, pipelines, artifacts, permissions và scheduling.
25. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — Jenkins shared libraries, pipeline checks và failure handling.
26. [SLSA](https://slsa.dev/) — provenance, build integrity và supply-chain practices.
27. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/) — sampling và experimental comparisons khi đánh giá detectors.

### 28.1. Thử nghiệm nào phải thực hiện tại tổ chức thật?
 
- Semgrep version/engine supports required rule syntax, taint modes, metadata và output schema.
- CodeQL language/build query packs compile và database actual coverage.
- SARIF parser/host ingest all intended runs và report current SHA.
- ZAP core/add-ons/driver hỗ trợ chosen passive/authentication/crawler jobs.
- ZAP target/ROE/methods/roles được approved, staging health và cleanup có owner.
- CI platform permissions/required checks/secret restrictions phù hợp forks và branch protection.
- Policy-as-code evaluator có false-allow/false-block regression tests.
- Runbook commands đúng tool CLI version và documented recovery.
- Rulepack/candidate update giữ known critical positives.
- Reports/HTTP histories chứa sensitive data được redact và ACL/retention đúng policy.

### 28.2. Không xem tài liệu này là chứng nhận tuân thủ
 
Dùng standard references để chọn controls và review technical requirements. **Không** lấy thời hạn 0–30–60–90 ngày, rule severity, CI gate conditions, request budgets hoặc sample percentages trong bài thành yêu cầu bắt buộc của NIST/OWASP/SARIF. Chúng là **số liệu, hợp đồng và giả định minh họa**, phải điều chỉnh theo threat model, pháp lý, contracts, risk owners và tool versions.
 
## 29. Ghi nhớ
 
**Chuẩn hóa quy tắc, mẫu cấu hình và tài liệu vận hành dùng chung không phải sao chép một file YAML sang nhiều repositories.** Đó là việc thiết kế **một hợp đồng có thể tái tạo và kiểm toán**: asset inventory và capability matrix; **rule/query catalog** có owner, stable IDs, positive/negative fixtures, version, limitations và rollback; **Semgrep và CodeQL** được đánh giá đúng source/build/query scope; **ZAP** chỉ trên authorized staging theo ROE và có positive authentication baseline; **CI templates** có tool permissions, provenance và dữ liệu kết quả chuẩn hóa; **assessment quality gate** tách **security/risk gate**; **suppression/waiver** có bằng chứng, authority, scope và expiry; **runbook** nêu trigger, safe action, stop, escalation và recovery; rollout bằng **A/A, paired replay, shadow, canary, metrics và rollback drill**. Mỗi repo có profile pin và owner nhưng có thể chọn specialized profile theo threat model; **N/A có lý do khác NOT_EVALUATED**. Rule mới giảm alerts không tự có nghĩa code an toàn hơn; scanner fail không được trở thành zero findings; accepted risk không phải FP; report ZAP chỉ thấy login không phải API clean; rollback scanner không xóa genuine findings. Kết quả thành công của lộ trình áp dụng là **các đội cùng hiểu và thực hiện đúng việc phát hiện, kiểm chứng, xử lý, ghi nhận rủi ro và khôi phục khi công cụ lỗi**, trên những tài sản và phạm vi đã được phép — chứ không phải mọi pipeline đều hiện một biểu tượng màu xanh.
