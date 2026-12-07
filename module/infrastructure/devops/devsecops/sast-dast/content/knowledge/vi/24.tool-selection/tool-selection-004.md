# Đánh giá khả năng tích hợp CI, API, SARIF và hệ thống quản lý lỗi

## Mục tiêu bài học và bối cảnh

Một công cụ phát hiện lỗ hổng có thể rất tốt khi chạy trên máy lập trình viên nhưng **không phù hợp để vận hành trong DevSecOps** nếu không tích hợp ổn định với CI/CD, không cung cấp API/báo cáo có thể xử lý bằng máy, không giữ được bằng chứng và không đồng bộ trạng thái khắc phục với đội phát triển. Ngược lại, một công cụ có dashboard đẹp và hàng trăm tích hợp sẵn **không tự động có khả năng phát hiện đúng** lỗ hổng của công nghệ, threat model hoặc luồng nghiệp vụ đang dùng.

Bài thuộc chương **Lựa chọn công cụ** trong module **DEVSECOPS_SAST_DAST**. Phạm vi module là **phân biệt SAST với DAST**, lựa chọn kỹ thuật phù hợp để kiểm tra mã nguồn và ứng dụng đang chạy, thực hành đọc/xác minh kết quả, xử lý sai dương và đưa kiểm tra vào CI/CD với những công cụ tiêu biểu như **Semgrep, CodeQL, ZAP**. Chủ đề này hướng dẫn **đánh giá khả năng tích hợp** của một công cụ theo bốn giao diện quan trọng:

1. **CI/CD:** khởi chạy, cô lập, thu kết quả, chặn/phê duyệt release, đo thời gian và phục hồi khi scan lỗi.
2. **API và automation:** quản lý scan, lấy trạng thái, tải findings, phân trang, xác thực và chạy lại có kiểm soát.
3. **SARIF và định dạng báo cáo:** chuyển tín hiệu của scanner thành kết quả máy đọc được, bảo toàn rule/evidence/location và biết phần nào bị mất nghĩa.
4. **Hệ thống quản lý lỗi:** tạo/cập nhật ticket, phân công, deduplicate, triage, SLA, sửa và tái xác minh mà không tạo hàng nghìn issue trùng.

Sau bài, người học có thể xây ma trận yêu cầu; đánh giá Semgrep, CodeQL, ZAP theo **tác vụ và phạm vi thực tế**; thiết kế luồng **scanner → chuẩn hóa → triage → issue tracker → CI gate**; viết PoC tích hợp an toàn; đưa ra quyết định mua/tự triển khai bằng **bằng chứng định lượng và giới hạn rõ ràng**.

> **Nguyên tắc an toàn:** Chỉ chạy PoC trên repository, ứng dụng staging và tài khoản/fixtures được chủ sở hữu cho phép. Không active scan mục tiêu ngoài scope, không gửi credential thật lên tracker và không dùng kết quả không đầy đủ để tuyên bố hệ thống “an toàn”. Mọi URLs, ticket IDs, secrets và cấu hình bên dưới là **ví dụ giả định**; cú pháp/khả năng tích hợp phụ thuộc phiên bản, license, môi trường và chính sách của tổ chức.

## 1. Đặt đúng câu hỏi trước khi chọn công cụ

### 1.1. Công cụ mạnh và công cụ tích hợp tốt là hai chiều khác nhau

| Chiều đánh giá | Câu hỏi cần trả lời | Bằng chứng tốt |
| --- | --- | --- |
| **Detection fit** | Có phát hiện đúng lớp lỗi và công nghệ cần kiểm tra? | Positive/negative fixtures, rule tests, DAST authorized cases |
| **CI fit** | Chạy tự động, có trạng thái và artifacts ổn định? | Pipeline PoC trên runner mục tiêu, failure-path tests |
| **API fit** | Có thể khởi tạo/lấy trạng thái/tải kết quả bằng quyền tối thiểu? | API contract/version, pagination/rate-limit tests |
| **Report fit** | Có JSON/SARIF/HTML đủ cho phân tích và so sánh? | Schema validation, coverage/metadata sidecar |
| **Workflow fit** | Tạo, gộp, cập nhật, đóng ticket đúng lifecycle? | Sync/reopen/dedup PoC, audit history |
| **Operational fit** | Có vận hành được ở scale, mạng bị hạn chế, runner cô lập? | Benchmark, cost, timeout/retry/resource telemetry |
| **Governance fit** | Có RBAC, SSO, audit, retention, secrets/data controls? | Security review và kiểm thử quyền thực |
| **Maintainability** | API/schema/integrations có ổn định và được bảo trì? | Pinned versions, migration exercise, owner/runbook |

Không tối ưu chỉ theo **số lượng tích hợp trên website**. Một tích hợp “có sẵn” có thể chỉ upload PDF, không giữ trạng thái triage hoặc không làm việc với self-hosted tracker. Tương tự, “hỗ trợ SARIF” chưa chắc có **export/import hai chiều, chuẩn hóa fingerprint hoặc thông tin coverage**.

### 1.2. SAST, DAST và các công cụ bổ sung không hoán đổi cho nhau

| Họ công cụ | Đầu vào chính | Ví dụ | Giới hạn khi đưa vào workflow |
| --- | --- | --- | --- |
| **SAST** | Source code, build, AST/taint/data flow | Semgrep, CodeQL | Không tự biết mọi runtime config/business AuthZ |
| **DAST** | Ứng dụng chạy, HTTP requests/responses | ZAP | Phụ thuộc auth, state, scope, handler reachability |
| **SCA** | Dependency graph/SBOM, advisory DB | Dependency scanners | CVE match cần impact/reachability triage |
| **Secret scan** | Source, commits, artifacts | Secret detection engines | Candidate cần xác minh và revoke đúng cách |
| **Container image** | Image digest và packages | Image scanners | Không phát hiện logic BOLA ở app |
| **IaC/cloud posture** | Terraform/K8s manifests/live resources | IaC/CSPM tools | Không thay SAST/DAST với business flows |

Trong bài này, Semgrep và CodeQL được xem là **SAST**, còn ZAP là **DAST**. Nếu tổ chức cần SCA, secret, image và IaC, chúng là **bổ sung** trong architecture; không dùng điểm số tích hợp của ZAP để quyết định ZAP có “thay thế CodeQL” hay ngược lại.

### 1.3. Ràng buộc phải chốt trước PoC

Ví dụ một nhóm Java/Spring và SPA có thể cần:

- GitHub Actions, GitLab CI hoặc Jenkins đang dùng; hosted/self-hosted runner.
- Monorepo 12 modules, Java/Kotlin/TypeScript và generated code.
- PR scan dưới **ngân sách thời gian do team duyệt**; full scan sau merge hoặc định kỳ.
- Staging có login SSO, CSRF/nonce và multi-tenant test fixtures.
- Báo cáo **SARIF** cho code scanning; JSON cho aggregator; HTML chỉ để đọc tay.
- Tracker là GitHub Issues, GitLab Issues, Jira hoặc hệ thống AppSec quản lý findings.
- Hạn chế gửi source/response/PII ra ngoài vùng dữ liệu cho phép.
- Gate chặn **confirmed vulnerabilities**, báo riêng **tool failure / coverage gap**.

Đây là ví dụ yêu cầu, không phải thông số mặc định. Nếu một điều kiện chưa được xác định, ghi **UNKNOWN** và người chịu trách nhiệm xác minh; không tự cho điểm cao vì nhà cung cấp nói “supports CI”.

### 1.4. Một tiêu chí tối thiểu không thể thương lượng

Với bất kỳ công cụ nào, cần khả năng phân biệt:

~~~text
SCANNER_EXECUTION_FAILED       công cụ không thực thi hợp lệ
SCAN_COMPLETED_WITH_GAPS      công cụ chạy, nhưng phạm vi bị thiếu
NO_FINDINGS_IN_EVALUATED_SCOPE 0 alert trong phần thực sự đã kiểm tra
FINDINGS_REQUIRE_TRIAGE       có alert, chưa phải mọi alert đều là TP
CONFIRMED_FINDING            lỗi thật có evidence
RISK_ACCEPTED                rủi ro thật được phê duyệt theo chính sách
FIXED_VERIFIED               đã sửa và retest đúng artifact
~~~

Nếu plugin CI luôn gộp mọi lỗi vào một status `success` hoặc mặc định “không thấy JSON ⇒ không có findings”, **không nên sử dụng làm security gate bắt buộc** cho đến khi có một tầng collector/validator bổ sung.

## 2. Đặt phạm vi đánh giá và tiêu chí chấp nhận

### 2.1. Chia yêu cầu thành MUST / SHOULD / NICE-TO-HAVE

| Phân loại | Ví dụ yêu cầu | Cách kiểm |
| --- | --- | --- |
| **MUST** | Chạy đúng môi trường CI đã phê duyệt, sinh kết quả máy đọc được | Job PoC trên runner thật |
| **MUST** | Không thể coi scan failure là zero findings | Inject lỗi config/timeout và xem gate |
| **MUST** | Bảo vệ secrets/source/evidence và phân quyền API | Security review + test permissions |
| **MUST** | Chứng minh file/module/route và auth cases đã được đánh giá | Coverage report/baselines |
| **MUST** | Gắn kết quả với source commit hoặc deployment digest | Provenance check |
| **SHOULD** | SARIF 2.1.0 hoặc adapter mapping chuẩn, fingerprints ổn định | Schema validation + dedup tests |
| **SHOULD** | Đồng bộ ticket hai chiều với owner và reopen | Issue lifecycle PoC |
| **SHOULD** | Có retry/backoff, rate limit và audit logging | API fault injection |
| **NICE** | Dashboard tùy chỉnh, lịch sử so sánh theo team | Demo/analytics check |
| **NICE** | Marketplace connector không cần viết mã | Test thực tế connector, không tin brochure |

**MUST** là gate loại công cụ nếu không đạt. Không nên cho điểm trung bình cao bù cho một tiêu chí về quyền truy cập/secrets hoặc scan validity không đạt. Có thể chấp nhận một công cụ **kèm adapter nội bộ** nếu tính cả công duy trì adapter và người chịu trách nhiệm.

### 2.2. Cần hiện vật gì trong một PoC?

1. Một repository fixture **có mã sai đã biết** và mã an toàn tương ứng.
2. Một ứng dụng staging có auth state và tài khoản/đối tượng giả cho DAST.
3. Pipeline thật hoặc runner cấu hình tương đương production.
4. Scanner version/ruleset/query pack được pin.
5. Machine-readable report kèm metadata execution/coverage/provenance.
6. SARIF/JSON ingest thử và validation record.
7. Ticket giả trong tracker có owner/severity/links và quy trình close/reopen.
8. Test mô phỏng failure: missing report, malformed JSON, timeout, token hết hạn, permission denied.
9. Biên bản latency, resource cost, maintenance tasks và unknowns.

**Không dùng dữ liệu khách hàng thật** để tăng tính “thực tế” của PoC. Synthetic fixtures có thể đủ để chứng minh hệ thống workflow xử lý findings chính xác.

### 2.3. “Native support” phải được kiểm tra ở cấp thao tác

Một công cụ có thể cung cấp API nhưng chỉ **đọc findings**, không tạo scan; hoặc xuất SARIF nhưng không giữ đủ HTTP evidence của DAST. Đặt ma trận:

| Capability | Có native không? | Có qua adapter không? | Rủi ro còn lại |
| --- | --- | --- | --- |
| Trigger scan | CLI/scheduled/API | Wrapper CI | Khác nhau theo plan/version |
| Poll progress | Native status endpoint | Job log parsing | Không có progress chi tiết |
| List/export findings | JSON/SARIF API | Converter | Mất context/line mapping |
| Upload SARIF | Integration/platform support | Script uploader | Permission/schema limits |
| Create issue | Native connector | Tracker REST API | Dedup/ownership semantics |
| Reopen issue | Bidirectional sync | State reconciler | Vòng lặp cập nhật/false closure |
| Baseline auth | DAST context/plugin | External test harness | DAST không tới handler |
| Coverage report | Native metrics | Sidecar inventory | “Complete” không có bằng chứng |

Không có khả năng native không đồng nghĩa bắt buộc loại công cụ; điều cần đo là **tổng chi phí, độ chính xác và rủi ro bảo trì của giải pháp tích hợp cuối**.

## 3. Kiến trúc tham chiếu cho tích hợp scanner

### 3.1. Phân tách trách nhiệm

~~~mermaid
flowchart TD
    A["PR / commit / build / staging deployment"] --> B["CI orchestration & run manifest"]
    B --> C["SAST: Semgrep"]
    B --> D["SAST: CodeQL"]
    B --> E["DAST: ZAP (authorized target)"]
    C --> F["Raw outputs + exit/diagnostics"]
    D --> F
    E --> F
    F --> G["Artifact & provenance validator"]
    G --> H["Tool-specific adapters"]
    H --> I["Normalized findings + coverage + execution"]
    I --> J["Triage / dedup / severity policy"]
    J --> K["Issue tracker + AppSec case management"]
    J --> L["Independent CI release gate"]
    K --> M["Remediation / review / exceptions"]
    M --> N["Fix commit + targeted retest"]
    N --> B
    L --> O["Decision with evidence and owners"]
~~~

**Đầu ra của scanner không được gửi thẳng vào tracker hoặc gate mà thiếu kiểm tra integrity và scope.** Tuy nhiên đây là sơ đồ logic; một tổ chức nhỏ có thể gom validator và adapter trong một job, miễn có tests, trách nhiệm và audit trail.

### 3.2. Sáu boundary phải bảo vệ

| Boundary | Mối nguy | Yêu cầu |
| --- | --- | --- |
| Repository → CI runner | Mã PR không tin cậy thực thi với credential mạnh | Runner sandbox, token hạn quyền, tách privileged jobs |
| CI → scanner service | API key hoặc source code bị lộ | Secret store, TLS, data residency, scope |
| Scanner → raw report | PII, tokens, user-controlled messages | Redaction, artifact ACL/retention, escape output |
| Raw report → normalizer | Malformed/malicious JSON/SARIF | Schema validation, size limits, untrusted input handling |
| Normalizer → tracker | Duplicate storms, injection, sai ownership | Idempotency key, dedup, template allowlist |
| Tracker → release gate | Ticket bị đóng thủ công hoặc ngoại lệ giả | Authoritative triage/approval state, signed/audited decision |

Không tự động tin một ticket đã đóng là **lỗi đã khắc phục**: ticket có thể đóng do duplicate, false positive, accepted risk hoặc thao tác nhầm. Gate cần **trạng thái kỹ thuật và bằng chứng retest**.

### 3.3. Một assessment có nhiều trạng thái độc lập

~~~yaml
# Schema học tập, KHÔNG phải output native của tool.
assessment:
  id: "SAST-2026-12-07-R8"
  tool: "CodeQL"
  target:
    source_commit: "abc1234"
    build_id: "build-041"
  execution:
    status: "COMPLETED"
    exit_code: 0
    report_integrity: "VALID"
  coverage:
    planned_modules: ["api", "orders", "payment"]
    evaluated_modules: ["api", "orders"]
    status: "PARTIAL"
  detection:
    status: "FINDINGS"
    raw_alert_count: 3
  triage:
    confirmed: 1
    false_positive: 1
    needs_investigation: 1
  release:
    decision: "REVIEW_REQUIRED"
    reason: "Payment module missing; confirmed vulnerability open"
~~~

**Execution hoàn thành có thể đi cùng coverage PARTIAL.** Khi đổi công cụ, hãy xem nó có thể cung cấp thông tin cần cho cả hai khía cạnh không, hoặc phải có **instrumentation/sidecar** để bổ sung.

## 4. CI/CD: đánh giá từ local CLI tới release gate

### 4.1. Các câu hỏi cho từng giai đoạn

| Giai đoạn | Câu hỏi cần test |
| --- | --- |
| Checkout | Công cụ có dùng đúng commit, submodule, generated code, lockfile? |
| Install | Có pin version/digest? tải rule/query pack ổn định, offline hỗ trợ không? |
| Build/extract | CodeQL có đọc đúng modules, build logs báo gì? |
| Execute | Timeout, memory, concurrency, exit semantics, interrupted handling? |
| Artifacts | JSON/SARIF tạo đủ, parser đọc được, kiểm tra schema/hash? |
| Upload | Có idempotency, retry, permission, branch/ref matching? |
| Triage | Alerts mới phân biệt FP/TP/unknown, ai có quyền suppress? |
| Gate | Scanner crash khác security severity fail thế nào? |
| Deployment | DAST quét đúng build/image digest và URL staging chưa? |
| Recovery | Dừng/cancel/không có artifact được xử lý ra sao? |

### 4.2. Ba kiểu chạy thường gặp

**Inline CI scanner:** CLI chạy trong job của PR/merge, report artifact, có thể cho feedback nhanh. Cần quản lý dependencies/CPU/memory và không cho tool crash thành false negative.

**Remote/SaaS service:** CI gửi metadata/code hoặc gọi API tạo scan, sau đó poll status và tải kết quả. Cần review data transfer, API permissions, rate limits, scan queue latency và tính nhất quán job–artifact.

**Hybrid:** CI chạy local scan nhưng đẩy findings lên platform tập trung để triage/tracker/report. Cần xử lý **hai nguồn trạng thái**: local execution và cloud ingestion; cloud upload lỗi không làm local finding biến mất.

### 4.3. Không dùng một exit code để thay mọi kết luận

Một số CLI có thể trả non-zero vì finding vượt ngưỡng, một số vì command không chạy hoặc config lỗi. Quy tắc diễn giải cần **version-specific**; không có bảng exit code chung cho Semgrep, CodeQL và ZAP.

~~~text
Job runner status: SUCCESS/FAILURE/CANCELLED/SKIPPED
Scanner execution: COMPLETED/FAILED/TIMED_OUT
Coverage: COMPLETE/PARTIAL/UNKNOWN
Security signals: FINDINGS/NO_FINDINGS/NOT_EVALUATED
Finding verdict: CONFIRMED/FP/UNVERIFIED
Release decision: ALLOW/BLOCK/REVIEW/WAIVER
~~~

Ví dụ lệnh `semgrep scan ... || true` có thể giúp **tiếp tục thu artifacts**, nhưng nếu không lưu original exit/result/diagnostics và có **aggregator bắt buộc** phía sau, workflow sẽ báo xanh sai. Tương tự `continue-on-error` hoặc `allow_failure` cần được bao phủ bởi bước tổng hợp.

### 4.4. Các tình huống thất bại phải đưa vào acceptance tests

1. Scanner trả non-zero **vì finding policy**.
2. Scanner trả non-zero **vì lỗi thực thi**.
3. CLI exit 0 nhưng **ruleset rỗng hoặc file scope bị exclude**.
4. Job `cancelled`, `skipped` hoặc timeout trước khi ghi report.
5. Report có `results: []` nhưng **extraction thiếu module**.
6. Artifact JSON/SARIF không tồn tại hoặc malformed.
7. Upload findings thành công nhưng sync ticket bị lỗi.
8. DAST nhận login page/WAF denial thay vì business handler.
9. Job rerun với khác commit/build nhưng tên artifact vẫn cũ.
10. Exception expired hoặc risk owner chưa phê duyệt.

Nếu một ứng viên công cụ không giải thích được những tình huống này trong API/CLI hoặc adapter, **rủi ro tích hợp** cần được ghi vào báo cáo lựa chọn.

## 5. Đánh giá tích hợp với GitHub Actions, GitLab CI và Jenkins

### 5.1. So sánh theo contract, không chỉ theo tên nền tảng

| Tiêu chí | GitHub Actions | GitLab CI/CD | Jenkins |
| --- | --- | --- | --- |
| Định nghĩa pipeline | Workflow YAML và jobs/steps | `.gitlab-ci.yml`, stages/jobs | Jenkinsfile/pipelines |
| Lưu artifacts | Workflow artifacts | Job artifacts | Archiving hoặc artifact store/plugin |
| Status/branch protection | Checks và required status checks | Pipeline/MR approvals, policy | Build status và tích hợp với SCM |
| Secrets/permissions | Repository/org/environment secrets, job token permissions | CI variables, masking/protection, job tokens | Credentials store, plugin/agent policy |
| Trigger/feedback | Push/PR/schedule/workflow | Push/MR/schedule/pipeline | SCM/webhooks/cron |
| Cần xác minh kỹ | `continue-on-error`, `always()`, PR forks và token scope | `allow_failure`, artifacts khi fail, rules | `catchError`, plugin version, agent isolation |

Đây là đặc điểm **kiến trúc tổng quát**, không phải bảng cam kết về mọi plan, mọi plugin hay giới hạn nền tảng. Khi tổ chức dùng self-hosted runners hoặc CI nội bộ, cần thử **permission của runner và đường mạng thực**.

### 5.2. Khung workflow GitHub Actions minh họa

~~~yaml
# SKELETON, không chạy nguyên xi.
# ACTION_SHA, tool-version và scripts/ci/* là placeholders đã review.
name: Security checks and evidence
on:
  pull_request:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_SHA
      - name: Collect scanner outcome and report
        id: scan
        continue-on-error: true
        run: |
          scripts/ci/run-semgrep-with-metadata.sh
      - name: Upload evidence even on scanner failure
        if: always()
        uses: actions/upload-artifact@ACTION_SHA
        with:
          name: semgrep-evidence
          path: evidence/semgrep/
          if-no-files-found: error

  security_gate:
    needs: [semgrep]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_SHA
      - name: Collect required artifacts and job outcomes
        run: scripts/ci/collect-required-evidence.sh
      - name: Validate scan, coverage, findings, exceptions
        run: scripts/ci/assess-release-policy.sh
~~~

Điểm chủ ý của ví dụ là một job gate có `if: always()`, **kiểm tra artifact lẫn original outcome**, không dựa vào job status xanh khi bước scan dùng `continue-on-error`. Nhưng scripts chưa tồn tại trong bài, và một job `security_gate` thực tế cần **download artifact, bảo đảm dependencies/permissions, validate từng loại report và xử lý skipped/cancelled**. Không nên copy skeleton này rồi cho rằng đã có quality gate hoàn chỉnh.

### 5.3. Một thiết kế GitLab CI tương đương

~~~yaml
# Pseudoconfig GitLab: script placeholders cần được triển khai.
stages: [scan, validate]

semgrep_scan:
  stage: scan
  script:
    - scripts/ci/run-semgrep-with-metadata.sh
  artifacts:
    when: always
    paths:
      - evidence/semgrep/

assess_security:
  stage: validate
  script:
    - scripts/ci/validate-semgrep-evidence.sh
    - scripts/ci/assess-release-policy.sh
~~~

Trong một pipeline thực, nếu upstream stage fail thì **downstream stage có thể không được chạy** tùy workflow/rules/needs/when. Cần cấu hình điều kiện để job validate **vẫn chạy đúng ý định và có artifacts**, đồng thời không che kết quả. Đoạn trên **không phải cấu hình đầy đủ xử lý mọi failure path**; mục tiêu là minh họa tách **thu thập** và **ra quyết định**.

### 5.4. Jenkins và plugin compatibility

Với Jenkins, đội ngũ thường kết hợp:

- Pipeline stage chạy CLI trong agent cô lập.
- `archiveArtifacts` hoặc artifact store cho JSON/SARIF/log đã lọc.
- Scanner adapters/parsers theo version; build status/tracker updates.
- Jenkins credentials và IAM của external scanner/tracker.
- Stage gate có quyết định **UNSTABLE/FAILED/BLOCKED** theo policy được thống nhất.

Một plugin có thể cung cấp dashboard cho findings nhưng **không có bảo đảm** tự hiểu rule/coverage/version của mọi scanner. Trước khi chọn plugin, test **một finding mới, một duplicate, một lỗi parse và một report thiếu**, rồi xem nó có giữ được source artifact và owner không.

### 5.5. Kiểm soát mã PR không tin cậy

Một nhu cầu quan trọng khi đánh giá CI integration là **PR từ forks/untrusted contributors**. Không cấp:

- Registry write token hoặc production credentials cho job chạy mã PR.
- Test account DAST có quyền đọc dữ liệu thật.
- Tracker token có quyền sửa toàn bộ dự án khi chỉ cần tạo comment.
- Quyền thay đổi risk exception hoặc required status check qua PR không review.

Nếu cần phân tách **scan job không tin cậy** và **upload/gate job có quyền**, dùng artifact validation và workflow boundary được review. Không chỉ dựa vào “marketplace action được nhiều lượt dùng” để đánh giá trust.

### 5.6. Hiệu năng và chi phí phải đo trên repo thật hoặc fixture đại diện

| Metric | Vì sao quan trọng | Cách đo |
| --- | --- | --- |
| Cold-start/setup time | Cài CLI, tải rules/queries và dependencies | 5–10 lần trên runner tương ứng |
| Incremental PR latency | Developer feedback loop | Median, p95 theo diff size |
| Full scan duration | Scheduled/release gate | Median, p95 theo module count |
| Peak memory/disk | Runner OOM, database lớn | Telemetry, worst-case |
| Concurrency/queue time | SaaS/runner quota | Các run đồng thời có giới hạn |
| API rate-limit impact | Sync/findings bị nghẽn | 429, backoff, retry budgets |
| False-positive triage hours | Chi phí vận hành AppSec | Thời gian xử lý per rule |
| Data egress/storage | Privacy và chi phí lưu results | Artifact sizes, retention |
| Adapter maintenance | Upgrade/schemas/lifecycle | Số lần đổi, engineering effort |

Không chọn chỉ theo **giá license**. Một CLI miễn phí cần nhiều công duy trì rule/CI/adapter có thể đắt hơn giải pháp quản trị tập trung; một SaaS dễ dùng có thể không đáp ứng chính sách data residency hoặc API permissions của tổ chức.

## 6. API tích hợp: hợp đồng, vòng đời và độ tin cậy

### 6.1. API phục vụ những thao tác nào?

Một API tích hợp có thể hỗ trợ:

| Tác vụ | Input / output kỳ vọng | Câu hỏi khi PoC |
| --- | --- | --- |
| Start scan | Target artifact/scope/rules → scan ID | Có native API hay chỉ CLI trigger? |
| Query status | Scan ID → queued/running/complete/fail | Có trạng thái partial/timeouts không? |
| Download report | Scan ID/version → JSON/SARIF/ref | Có phân trang/giới hạn/retention không? |
| List findings | Filters/cursor → findings | Có stable IDs, rule refs, location, severity? |
| Retrieve evidence | Finding ID → safe evidence refs | Phân quyền, redaction, retention? |
| Change triage | Finding ID + verdict → audit event | Ai có quyền, có version conflict không? |
| Compare scans | Run A + B → differences | Có phân biệt rule/scope/version drift? |
| Webhook | Event → notification tới consumer | Có signing, replay protection, retries? |
| Issue sync | Finding refs → ticket state | Idempotency/reopen/owner mapping? |

**Không phải công cụ nào cũng cung cấp tất cả endpoints**. Một CLI có thể đáp ứng yêu cầu Start scan/Download report rất tốt nhưng cần CI orchestration để Poll status. Đánh giá **giải pháp tích hợp tổng thể**, không ép mọi công cụ phải có remote scan API.

### 6.2. State machine cho một remote scan

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    RUNNING --> TIMED_OUT
    COMPLETED --> INGESTING
    INGESTING --> READY
    INGESTING --> INGEST_FAILED
    READY --> [*]
    FAILED --> [*]
    TIMED_OUT --> [*]
    CANCELLED --> [*]
    INGEST_FAILED --> [*]
~~~

Đây là **trạng thái conceptual của adapter**, không phải enum mặc định ở Semgrep/CodeQL/ZAP. Một API có thể gộp INGESTING và COMPLETED hoặc không hỗ trợ cancel. Khi mapping trạng thái native, phải giữ **lý do thiếu mapping** thay vì tự suy.

### 6.3. Polling phải có timeout và backoff

Một client API không nên:

~~~text
while scan.status != "COMPLETED":
    call every 100 ms forever
~~~

Thiết kế đúng hơn:

~~~text
POST start scan with immutable target/scope and request id
→ receive scan id
→ poll status with max deadline, bounded exponential backoff
→ respect documented rate limits / Retry-After
→ if terminal FAILED/CANCELLED/TIMED_OUT: record operational state
→ if COMPLETED: fetch report and validate scope/artifact
→ ingest findings only after provenance/schema checks
→ write final assessment and release decision
~~~

Không tự retry một **active DAST scan** gây side effects nếu chưa có chủ hệ thống xác nhận tính an toàn/idempotency. Đối với API retry có thể tạo **hai scans**, hãy dùng idempotency key nếu API hỗ trợ hoặc tự kiểm tra request ID với state store.

### 6.4. REST contract minh họa, không phải vendor endpoint

~~~http
POST /integration/v1/assessments HTTP/1.1
Host: scanner-integration.example.test
Authorization: Bearer <REDACTED>
Content-Type: application/json

{
  "requestId": "pr-041-semgrep-abc1234",
  "tool": "semgrep",
  "sourceCommit": "abc1234",
  "rulesetRevision": "R7",
  "scopeRef": "reviewed-scope-manifest"
}
~~~

~~~json
{
  "assessmentId": "assessment-fixture-041",
  "status": "QUEUED",
  "targetRef": "source-commit-abc1234",
  "requestId": "pr-041-semgrep-abc1234"
}
~~~

Đây là **API do nhóm tự thiết kế để minh họa**, **không phải endpoint thực của Semgrep, GitHub, ZAP hay CodeQL**. Nó minh họa cần giữ **request ID + target identity + ruleset identity** ngay từ khi tạo scan.

### 6.5. Webhook có thể nhanh hơn polling nhưng nhiều failure modes hơn

Khi một scanner/backend gọi webhook:

- Xác thực nguồn bằng **signature/mTLS hoặc cơ chế tương đương** được review.
- Kiểm tra timestamp/replay window theo contract, tránh nhận duplicate mù quáng.
- Dùng event ID idempotent; **at-least-once delivery** là một khả năng cần xử lý.
- Không tin webhook nói “COMPLETED” nếu **report chưa có hoặc chưa validated**.
- Ghi retry/dead-letter, backpressure, delivery failure và reconciliation định kỳ.
- Không log bearer token/hook secrets trong payload.

Một webhook `scan.completed` là **sự kiện workflow**, không phải phán quyết an toàn. Nó phải kích hoạt **lấy và xác minh report**.

### 6.6. Token, quyền và phân tách trách nhiệm API

| Thành phần | Quyền nên hạn chế tới | Không nên cấp |
| --- | --- | --- |
| CI scanner | Read source/target và upload assessment theo repo | Admin toàn organization |
| Normalizer | Read report/evidence metadata | Sửa source hoặc release approvals |
| Tracker sync | Tạo/cập nhật issues trong project được phép | Xóa mọi issues hoặc sửa tất cả users |
| Security reviewer | Đổi technical verdict với audit | Thay source run/provenance |
| Risk owner | Phê duyệt risk acceptance theo policy | Thay raw findings hay scan status |
| Release gate | Read verified assessments/approvals và publish decision | Tự tạo ngoại lệ |

Luôn xem **actual permissions, scopes và role bindings** của phiên bản/tool thực. Một `API token` có tên “read-only” có thể vẫn cho thấy source hoặc bằng chứng chứa dữ liệu nhạy cảm; cần kiểm tra **data-level authorization**.

### 6.7. API pagination, ordering và partial responses

Nếu endpoint danh sách findings trả 100 trang:

- Không được dừng ở trang 1 rồi ghi “100 findings” như tổng số cuối.
- Dùng cursor/pagination theo contract và **snapshot/query consistency** nếu có.
- Xử lý 429/500 bằng retry hữu hạn, không tự bỏ missing pages.
- Xác định dedup id/lastUpdatedAt để tránh lặp khi dữ liệu đổi giữa lúc lấy.
- Nếu không tải đủ trang, ghi `INGESTION_PARTIAL`; giữ những findings đã thu nhưng không nói **toàn bộ** findings đã đồng bộ.

**Số findings trong dashboard không được coi là nguồn chân lý** nếu API sync chưa đầy đủ hoặc data freshness không được đảm bảo.

### 6.8. API error taxonomy

| HTTP/API tình huống | Có thể là | Xử lý |
| --- | --- | --- |
| 400 validation error | Request schema sai | Sửa adapter, không retry mù |
| 401 unauthorized | Token hỏng/hết hạn | Rotate/re-auth theo cơ chế hợp lệ |
| 403 forbidden | Thiếu quyền hoặc policy cấm | Kiểm tra IAM/role, không tự nâng đặc quyền |
| 404 scan ID not found | Sai target/account, eventual consistency hoặc đã xóa | Đối chiếu ID và contract |
| 409 conflict | Retry cùng key hoặc update version conflict | Dùng idempotency/reconciliation |
| 429 rate limited | API quota | Backoff theo quy định |
| 5xx | Service failure | Retry có giới hạn, giữ trạng thái pending |
| Timeout | Network hoặc backend chưa trả kết quả | Không kết luận request chưa có side effect |

Không phải mọi vendor sử dụng chính xác các status này. **Đọc contract thực**, đồng thời test một số fault cases trước khi triển khai tự động.

## 7. SARIF: chuẩn hóa kết quả phân tích tĩnh và giới hạn của nó

### 7.1. SARIF là gì?

**SARIF — Static Analysis Results Interchange Format** là định dạng JSON chuẩn hóa để trao đổi kết quả phân tích tĩnh. **SARIF v2.1.0** là phiên bản được nhiều hệ thống code scanning sử dụng. Một file SARIF có thể chứa nhiều **`runs`**, mỗi run mang thông tin tool, rules, results và diagnostics liên quan.

SARIF hữu ích khi:

- Một hệ thống tiếp nhận kết quả **nhiều static analyzers**.
- Cần mapping **rule → file → line/region → message/severity**.
- Cần giữ stable identifiers/fingerprints và so findings qua các lần quét.
- Muốn hiển thị annotations ở PR/code scanning hoặc lưu archive theo build.

Nhưng **SARIF không phải bằng chứng scanner đã quét đủ phạm vi**, không thay thế run manifest và không biến security finding thô thành TP tự động. Nó cũng **không sinh ra dữ liệu động** như authentication baseline, HTTP session, request/response details mà DAST cần theo business context.

### 7.2. Các thành phần cấu trúc quan trọng

| Thành phần | Ý nghĩa | Ghi chú khi tích hợp |
| --- | --- | --- |
| `version` | SARIF format version | Kiểm tra 2.1.0 khi integration yêu cầu |
| `$schema` | URI JSON schema, có thể dùng | Có/không tùy producer/consumer |
| `runs[]` | Một hoặc nhiều lần phân tích | Đừng mặc định chỉ run đầu tiên |
| `tool.driver` | Tool name/version và rule metadata | Giữ rule identity, tool provenance |
| `tool.driver.rules[]` | Rule IDs, help, properties | Mô tả severity không phải ground truth |
| `results[]` | Findings/observations | `results: []` không chứng minh đủ coverage |
| `result.ruleId` | Quy tắc liên quan | Cần tương ứng definition khi có |
| `result.level` | Note/warning/error/none tùy producer | Không tự map 1:1 với CVSS |
| `message` | Description of finding | Untrusted text, cần escape/redact |
| `locations[]` | File/region/symbol nếu có | DAST URL không phải source file line |
| `partialFingerprints` | Dấu vết ổn định hỗ trợ matching | Có thể thiếu/khác producer |
| `invocations` | Thông tin lần chạy khi producer cung cấp | Không chắc có đủ extraction/coverage |
| `properties` | Extension metadata của producer | Consumer có thể bỏ qua |

Đây là các **nhóm trường tiêu biểu**, không phải yêu cầu tất cả phải hiện diện trong mọi file. Validator phải dùng **SARIF schema chính thức, hợp đồng producer và yêu cầu consumer**, không suy một field tùy chọn là luôn tồn tại.

### 7.3. Ví dụ SARIF 2.1.0 rút gọn

~~~json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "version": "1.2.0",
          "rules": [
            {
              "id": "EXAMPLE.SQL.001",
              "shortDescription": {
                "text": "Possible unparameterized SQL query"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "EXAMPLE.SQL.001",
          "level": "warning",
          "message": {
            "text": "Review untrusted input reaching SQL execution."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderQuery.java"
                },
                "region": {
                  "startLine": 42
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-fingerprint-only"
          }
        }
      ]
    }
  ]
}
~~~

Ví dụ này **chỉ minh họa cấu trúc**, không phải output một scanner thật hoặc một fingerprint có thể dùng trong production. Khi upload lên code scanning của một nền tảng, cần tuân thủ **schema, encoding, limits, URI mapping, fingerprint support và authentication permissions** của sản phẩm/phiên bản đích.

### 7.4. Vị trí nguồn và URI mapping có thể sai

Giả sử CodeQL chạy trong container ở đường:

~~~text
/workspace/src/main/java/example/OrderQuery.java
~~~

nhưng repository ở GitHub/GitLab có root khác hoặc dùng monorepo working directory. Nếu adapter ghi URI absolute bên trong container không tương ứng repo checkout, reviewer có thể không click được đúng dòng. Cần:

1. Xác định **source root** thật của scan.
2. Chuẩn hóa path **tương đối với repository** khi consumer yêu cầu.
3. Kiểm tra các trường region có đúng dòng/column trong **commit đã quét**.
4. Phân biệt generated code, vendored files, submodules và symlinks.
5. Gắn source revision/branch/ref để không hiển thị finding trên một commit khác.

Không ghép một SARIF của commit A với commit B rồi kết luận line 42 vẫn là lỗi tương ứng.

### 7.5. Severity và confidence không map đơn giản

SARIF `result.level` thường biểu diễn mức quan trọng của kết quả theo quy ước producer, không nhất thiết là một thang CVSS hay “risk rating” của DAST.

| Scanner field | Ý nghĩa trong ngữ cảnh riêng | Tránh suy |
| --- | --- | --- |
| Semgrep rule severity | Độ ưu tiên do rule/engine cấu hình | Tự động CVSS = 9.8 |
| CodeQL result level | Level của query result | Confirmed exploit |
| ZAP risk | Risk rating trong ZAP alert | Tương đương một SARIF level một cách không mất mát |
| ZAP confidence | Mức tự tin của alert | Severity hoặc authorization validity |
| CVE/CVSS | Tính nghiêm trọng theo dữ liệu/advisory/version | Business priority cuối cùng |

Nếu phải ánh xạ vào một tracker có danh sách severity cố định, nên lưu thêm **original severity, source scanner, mapping policy version và confidence**. Không xóa thông tin gốc để đồng bộ đẹp.

### 7.6. SARIF có thể không giữ đầy đủ dữ liệu DAST

Một ZAP alert có thể liên quan:

- URL, HTTP method, parameter, context.
- Risk/confidence, plugin/rule ID.
- Evidence từ request/response, headers/body, authentication state.
- Session/tenant fixture và application handler.
- Các instances cùng loại trên nhiều routes.

SARIF tập trung vào **kết quả phân tích tĩnh và source locations**. Một adapter có thể chuyển DAST finding thành SARIF theo cơ chế riêng được consumer chấp nhận, nhưng không được **giả mạo một source line** cho một URL hoặc bỏ mất **method/parameter/evidence**. Lựa chọn:

1. Dùng **ZAP native JSON/XML** cho AppSec triage và tracker.
2. Tạo **SARIF projection** cho code scanning *nếu* consumer hỗ trợ mapping hợp lệ.
3. Giữ **raw ZAP report và sidecar metadata** làm nguồn chứng cứ chính.
4. Công bố trường bị bỏ qua hoặc không biểu diễn được trong SARIF.

**Một SARIF hợp lệ về schema nhưng mất sai nghĩa nghiệp vụ** vẫn không đạt yêu cầu tích hợp tốt.

### 7.7. SARIF `results: []` khác “no vulnerabilities”

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {"driver": {"name": "ExampleStaticAnalyzer"}},
      "results": []
    }
  ]
}
~~~

Đây là SARIF-shaped example rút gọn. Nó không nêu những module được extract, rule pack, tool errors hoặc liệu run có thuộc đúng commit. **Không được tự kết luận rằng `results: []` đồng nghĩa “đã scan đủ và an toàn”.** Điều kiện cần có trong một **assessment sidecar** độc lập:

~~~yaml
sarif_sidecar:
  scan_id: "SAST-041"
  source_commit: "abc1234"
  tool_version: "pinned"
  ruleset: "reviewed-R7"
  execution_status: "COMPLETED"
  coverage_status: "PARTIAL"
  expected_modules: ["api", "orders", "payments"]
  evaluated_modules: ["api", "orders"]
  report_ref: "artifact/run-041/result.sarif"
  report_integrity: "VALID"
  conclusion: "NO_ALERTS_IN_EVALUATED_MODULES_ONLY"
~~~

Sidecar này cũng là **schema học tập**, không có trên mọi sản phẩm. Nó phục vụ điều kiện mà SARIF native không bảo đảm tự cung cấp.

### 7.8. Kiểm thử một SARIF integration

- [ ] Consumer đọc file đúng SARIF version/schema.
- [ ] Rule names/descriptions không bị mất hoặc đổi sai.
- [ ] File/line mapping đúng **commit và repository root**.
- [ ] Severity/level được map theo policy; giữ original rating.
- [ ] Một scan có nhiều `runs` không bị bỏ sót.
- [ ] Một result có nhiều locations/related locations không bị hiểu sai.
- [ ] `partialFingerprints` không bị giả tạo trùng khiến findings khác gộp nhau.
- [ ] Empty SARIF đi kèm execution/coverage evidence.
- [ ] Malformed/truncated SARIF thành `REPORT_INVALID`, không thành 0 findings.
- [ ] DAST-specific evidence vẫn giữ ở report/sidecar thích hợp.
- [ ] Credentials và PII trong messages/code snippets được redacted.

## 8. Chuẩn hóa reports: tránh mất nghĩa khi đổi định dạng

### 8.1. Nên có mô hình finding chung, nhưng không “flatten” quá mức

Một mô hình dữ liệu chuẩn hóa:

~~~json
{
  "schemaVersion": "example-1",
  "findingId": "F-SAST-042",
  "source": {
    "tool": "CodeQL",
    "toolVersion": "pinned",
    "ruleId": "reviewed-rule-id",
    "assessmentId": "SAST-041"
  },
  "target": {
    "service": "orders-service",
    "commit": "abc1234",
    "environment": "ci"
  },
  "location": {
    "kind": "source",
    "file": "src/main/java/example/OrderQuery.java",
    "line": 42
  },
  "signal": {
    "originalSeverity": "warning",
    "message": "Untrusted input may reach SQL execution",
    "evidenceRef": "redacted-evidence-042"
  },
  "triage": {
    "technicalVerdict": "NEEDS_INVESTIGATION",
    "reviewer": null
  },
  "remediation": {
    "state": "OPEN",
    "owner": "orders-team"
  },
  "tracking": {
    "ticketRef": null
  }
}
~~~

Đây là **hợp đồng nội bộ ví dụ**, không phải native SARIF/CodeQL. Với DAST, `location.kind` có thể là `http` gồm method, normalized URL route, parameter, role và deployment; không ép mọi finding vào một trường `file:line`.

### 8.2. Giữ evidence theo kiểu dữ liệu

| Finding type | Location gợi ý | Evidence cần giữ |
| --- | --- | --- |
| SAST code | Repo path, line, symbol, source/sink path | Code flow và guard review |
| DAST HTTP | Deployment, route, method, parameter, auth context | Request/response **redacted**, baseline/fixture |
| Dependency CVE | Package, version, advisory, artifact | SBOM/advisory/distro metadata |
| Container image | Image digest, layer/package | Scanner DB/version, effective deployment |
| IaC | Resource ID, file/plan, environment | Rendered manifest/plan/live state |

Với một **cross-tool root cause** (chẳng hạn Semgrep và ZAP cùng đề cập Actuator lộ), giữ **các evidence riêng** và liên kết về một issue gốc nếu đã review. Không gộp vì title strings giống nhau.

### 8.3. Stable fingerprint và deduplication

Một fingerprint **tốt** cần nhận diện cùng một issue qua các run dù:

- Dòng code dịch xuống do thêm comment.
- Message của scanner thay đổi chút ít.
- Source path bị đổi do monorepo refactor.
- Scanner nhận diện thêm related locations.

Nhưng nó cũng không được gộp hai lỗ hổng khác nhau chỉ vì cùng rule và file. Các tín hiệu:

- Tool rule ID/query ID **ổn định**.
- Canonical repository/service/resource identity.
- Normalized source/sink/symbol hoặc endpoint+method+parameter.
- Finding-specific semantic identifier khi scanner cung cấp.
- Version/config/tenant/role nếu chúng quyết định tính khác biệt.

**Không có một hàm hash phổ quát** luôn vừa chống duplicate vừa giữ mọi finding. Cần test các tình huống rename, move, code changes, multi-instance, fixed/reintroduced và rule version change.

### 8.4. Không dùng line number đơn độc làm identity

~~~text
Bad key:
  scanner + ruleId + line=42

Better starting point:
  scanner + ruleId + repository/asset +
  normalized code location / sink / route context +
  tool fingerprint (if available)
~~~

Nếu line 42 chuyển thành 46 sau khi thêm imports, một issue cùng root cause có thể tạo ticket mới nếu key dựa line. Ngược lại, nếu code ở line 42 đổi thành lỗi khác, một key quá lỏng có thể tái sử dụng sai ticket đã đóng.

### 8.5. Mapping field và báo trường bị mất

| Trường gốc | Normalized field | Nếu không có |
| --- | --- | --- |
| Rule ID/plugin ID | `source.ruleId` | `UNKNOWN`, không tự tạo rule giả |
| Risk/confidence | `signal.originalSeverity/confidence` | `NOT_PROVIDED` |
| File/line | `location.source` | Không ép nếu là DAST |
| URL/method/parameter | `location.http` | `UNKNOWN_LOCATION`/incomplete |
| Request/response | `evidenceRef` | Ghi missing evidence; không sao raw PII |
| Scanner execution | `assessment.execution` | `UNKNOWN`, block clean claim |
| Coverage | `assessment.coverage` | Không tự gắn `COMPLETE` |
| Vendor fingerprint | `identity.vendorFingerprint` | Áp dedup policy riêng |
| Triage/acceptance | `governance` | Không suy từ alert status |

Khi một field quan trọng không có ở report format được chọn, không nên chỉ điền giá trị mặc định “đẹp”. **Đánh giá kỹ khả năng của connector để giữ được ngữ nghĩa cần cho quyết định**.

### 8.6. SARIF ở đâu trong pipeline?

~~~mermaid
flowchart LR
    A["Semgrep JSON / SARIF"] --> V["Validate native + provenance"]
    B["CodeQL SARIF"] --> V
    C["ZAP JSON / HTML"] --> V
    V --> N["Typed normalized finding model"]
    N --> T["Issue tracker / AppSec platform"]
    N --> G["Independent quality gates"]
    A --> S["SARIF view when supported"]
    B --> S
    S --> CSG["Code scanning UI"]
    C --> RAW["Retain DAST raw evidence + sidecar"]
~~~

**Không bắt buộc mọi scanner phải xuất SARIF native** nếu kiến trúc vẫn cung cấp giao diện chung tốt, có adapter đáng tin và đủ provenance. Tiêu chí chọn nên là: **trường nào cần để kiểm chứng, triage và quản trị, và dữ liệu đó đi đến đúng nơi hay không**.

## 9. Đánh giá Semgrep, CodeQL và ZAP theo khả năng tích hợp

### 9.1. Một bảng khởi điểm, không phải bảng xếp hạng tuyệt đối

| Tiêu chí | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Kiểu phép kiểm | SAST, rules/taint theo engine và sản phẩm | SAST query/data flow trên code database | DAST HTTP/API với runtime target |
| Kiểu kích hoạt thường gặp | CLI và tích hợp CI/platform | CLI và code-scanning workflows | CLI/scripts, daemon/API/add-ons |
| Input/tiền điều kiện | Source, ruleset, parsing support | Source, extraction/build, query packs | Running app, auth, scope, session/fixtures |
| Kết quả máy đọc được | Tùy CLI/config/version, gồm JSON và các định dạng được hỗ trợ | SARIF trong nhiều workflows | JSON/XML/HTML và API report tùy mode/add-on |
| SARIF | Cần xác minh chế độ xuất/consumer theo phiên bản | Phổ biến cho code scanning | Không nên giả định native SARIF tương đương SAST |
| CI critical failure | Rules không tải, file bị ignore/parse fail | Database/extraction fail, query fail | Không login, crawl sai scope, WAF/rate limit |
| Điểm kiểm chứng | Rule match + source/sink/guard | Query result + extraction coverage + model | Request/response + auth baseline + business policy |
| Tracker integration | Native platform/connector hoặc API adapter | Code scanning UI/API hoặc tracker adapter | ZAP report/API adapter hoặc AppSec platform |
| Định danh finding | Rule/file/semantic location; fingerprint nếu có | Query ID/source location/partial fingerprints | Plugin ID + route/method/parameter/context |
| Thời điểm phù hợp | PR/commit, full scan | PR/merge/scheduled tùy build cost | Staging/pre-release và lịch kiểm thử đã duyệt |

**Không có một công cụ “thắng” mọi hàng**. Nếu mục tiêu là Java taint/data-flow, CodeQL có thể phù hợp tùy queries/models và build; nếu muốn rule tùy chỉnh nhanh cho pattern/security config, Semgrep có ưu thế khác; nếu cần quan sát response của một API đang chạy, ZAP giải quyết lớp bài toán không thể thay bằng static analysis.

### 9.2. Semgrep: các điểm tích hợp cần chứng minh

**Phần thuận lợi tiềm năng:**

- Có chế độ CLI phù hợp chạy trong CI trên source.
- Có cấu hình rulesets và rule tests, giúp tạo positive/negative fixtures.
- Có machine-readable output để adapter xử lý findings.
- Có các hình thức tích hợp platform/triage, tùy dịch vụ và plan.

**Những điều phải kiểm tra trong PoC:**

1. Dự án dùng `semgrep scan` hay `semgrep ci`? **Exit semantics, cloud API và policy** có gì khác?
2. Local ruleset/registry rules có được **pin và tải offline/cache** theo policy không?
3. Ignore config có làm mất modules nhạy cảm không?
4. Tool có báo parser errors, skipped rules/files và resource timeouts rõ không?
5. Có xuất JSON/SARIF đúng yêu cầu consumer với path/fingerprint ổn định không?
6. Sync findings lên platform/tracker dùng quyền tối thiểu và dữ liệu nào sẽ rời repository?
7. Rule-specific suppression có thể được audit/review/reopen không?
8. Có thể giữ raw results khi upload cloud thất bại không?

**Ví dụ CLI minh họa:**

~~~bash
# Chỉ trên repository được chủ sở hữu cho phép.
# Kiểm tra lại options với Semgrep CLI đã pin.
semgrep scan \
  --config ./security-rules \
  --json \
  --output semgrep-results.json \
  .
~~~

Output của command này vẫn phải qua **run manifest + rule/coverage validation**. Không coi `semgrep-results.json` rỗng hoặc thiếu là “Semgrep đã chứng nhận code sạch”.

### 9.3. CodeQL: tích hợp phụ thuộc code database và source provenance

**Phần thuận lợi tiềm năng:**

- CodeQL có ngôn ngữ truy vấn/data flow model và code-scanning workflow.
- SARIF là một kênh phổ biến để đưa kết quả CodeQL tới code scanning.
- Có thể điều khiển qua CLI hoặc platform automation theo cách dùng.

**Những điều phải kiểm tra trong PoC:**

1. Java/Kotlin modules nào được extract? Có build command, classpath và generated sources đầy đủ không?
2. Monorepo cần một hay nhiều databases, build jobs và ngôn ngữ?
3. Query pack/version nào được dùng, có thể audit nguồn query không?
4. SARIF export có đúng rule IDs, source locations, fingerprints và tool version không?
5. Upload SARIF thất bại có bị hiểu nhầm thành **analysis 0 alerts** không?
6. Required code-scanning permission và branch/ref mapping có đúng CI platform không?
7. Query tuning có hỗ trợ custom framework/auth guards để giảm FP/FN không?
8. Build/extraction time/CPU/RAM và tối ưu incremental/full scan có đáp ứng SLA không?

**Ví dụ stage minh họa:**

~~~bash
# Chỉ minh họa CodeQL CLI; syntax/query pack cần đối chiếu version.
codeql database create codeql-db \
  --language=java \
  --source-root=. \
  --command="./gradlew assemble"

codeql database analyze codeql-db \
  java-security-and-quality.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
~~~

Không dùng nguyên lệnh nếu project không dùng Gradle hoặc không có suite. Với API/code scanning platform, kiểm tra **quyền upload, giới hạn SARIF, ref và commit identity**. Quy trình này chỉ là biểu diễn kiến trúc, **không phải lời hứa mọi trường hợp CodeQL đều cần cùng lệnh**.

### 9.4. ZAP: tích hợp DAST quan trọng nhất ở authenticated coverage

**Phần thuận lợi tiềm năng:**

- Có khả năng tự động hóa thông qua CLI/scripts/daemon/API theo mode.
- Có thể crawl, passive scan và active scan **trong scope được duyệt**.
- Có báo cáo HTML/JSON và metadata alerts khi cấu hình thích hợp.
- Có thể tích hợp CI để kiểm tra staging và lưu evidence.

**Những điều phải kiểm tra trong PoC:**

1. Staging có đúng image digest/revision của release không?
2. Login SSO/session/CSRF/nonce có được xử lý hợp lệ và tái lập không?
3. Tài khoản A/B có positive baseline qua application handler không?
4. Spider/openapi/ajax crawling có thấy các API/SPA routes cần đánh giá không?
5. Active scan có request budget, time window, allowlist và rollback không?
6. ZAP report giữ plugin ID, risk/confidence, URL, parameter và evidence như thế nào?
7. DAST finding đưa lên tracker cần fingerprint **route/method/parameter/identity context** ra sao?
8. Khi WAF/login/rate limit chặn, API/adapter có báo `ASSESSMENT_INCOMPLETE` không?

**Ví dụ packaged baseline:**

~~~bash
# Chỉ là ví dụ trên staging giả; đọc docs của ZAP version cụ thể.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-results.json \
  -r zap-report.html
~~~

ZAP baseline thường không thay cho **authenticated business authorization tests**. Không chạy active scan trên production hoặc endpoints có side effects khi chưa có ROE. ZAP tool process thành công **không** tự chứng minh protected API đã được đánh giá.

### 9.5. Giới hạn của phép so sánh này

Một số tích hợp vendor thay đổi theo **phiên bản, plan, dịch vụ cloud/on-prem và marketplace action**. Bảng ở mục 9.1 là **khung câu hỏi**; trước quyết định, đội ngũ phải chạy PoC và ghi:

~~~text
Candidate/version/mode:
Required feature:
Observed behavior:
Raw artifact/evidence:
Target environment:
Permissions used:
Limitations and vendor docs version:
Verified by:
Decision: PASS / FAIL / CONDITIONAL / UNKNOWN
~~~

Không tuyên bố “ZAP không có SARIF” hoặc “Semgrep luôn tự tạo Jira tickets” một cách tuyệt đối nếu chưa đối chiếu **mode/integration và version** cụ thể.

## 10. Tích hợp hệ thống quản lý lỗi: đừng tạo một ticket cho mỗi alert mù quáng

### 10.1. Tại sao scanner findings không nên đồng nhất với issue tickets?

Một vulnerability có thể tạo **nhiều instances** theo file/endpoint/scan mode, và một finding có thể **biến mất tạm thời** khi scanner hỏng hoặc một module không được scan. Nếu mỗi alert lập ticket mới:

- Backlog tăng nhanh với duplicates.
- Owner khó nhìn root cause, dời lịch sửa.
- Ticket tự đóng khi scan lỗi làm mất vấn đề thật.
- Một suppression không có approval có thể “xóa” ticket khỏi dashboard.
- Severity và workflow states trở nên mâu thuẫn giữa tracker và nguồn findings.

Thiết kế tốt cần ba thực thể riêng:

1. **Raw observation/alert:** nhận từ từng scanner run, bất biến.
2. **Canonical security finding/case:** đã triage, có identity, evidence và status.
3. **Issue/ticket:** nhiệm vụ khắc phục, review, risk exception hoặc scanner tooling repair.

Một canonical finding có thể link nhiều observations, một ticket có thể chứa vài finding liên quan **sau khi review**; ngược lại một finding liên quan nhiều owners có thể cần một ticket chính và subtasks.

### 10.2. Các loại ticket khác nhau cần tách

| Ticket type | Trigger | Ví dụ | Owner |
| --- | --- | --- | --- |
| **Vulnerability remediation** | TP được xác minh | BOLA trên API tenant | App team |
| **Triage investigation** | Alert chưa rõ | XSS candidate chưa có browser context | AppSec/owner |
| **False-positive rule quality** | Rule FP lặp lại | Semgrep heuristic báo safe guard | Rule maintainer |
| **Scanner reliability** | Tool run failed | CodeQL extraction broken | Build/Platform |
| **Assessment coverage** | Scope partial | ZAP chưa vào protected APIs | DAST owner |
| **Risk acceptance review** | TP chưa thể sửa theo policy | CVE cần exception có hạn | Risk owner/AppSec |
| **Integration/adapter defect** | Sync, SARIF, API lỗi | Jira duplicate storm | Integration owner |

Không dùng **severity Critical** của một tool failure làm giả “ứng dụng có Critical vulnerability”. Tuy nhiên scanner outage có thể là **operational severity cao** nếu ảnh hưởng việc phát hành; nên phân biệt thang và dashboard.

### 10.3. Những trường tối thiểu của ticket remediation

~~~yaml
# Schema ticket nội bộ minh họa.
issue:
  issue_type: "SECURITY_REMEDIATION"
  canonical_finding_id: "SEC-ORDERS-042"
  source_observations:
    - "CODEQL-RUN-041-RESULT-7"
    - "SEMGREP-RUN-041-RESULT-2"
  title: "Review and fix unparameterized SQL query"
  asset: "orders-service"
  source_commit: "abc1234"
  location_ref: "src/main/java/example/OrderQuery.java"
  severity: "HIGH_BY_APPROVED_POLICY"
  technical_verdict: "CONFIRMED"
  owner_team: "orders-team"
  status: "IN_REMEDIATION"
  safe_evidence_ref: "restricted-evidence-042"
  fix_commit: null
  retest_state: "NOT_YET_RUN"
  expiry: null
~~~

Không đặt raw HTTP body, bearer token, private source fragments hoặc PII vào title/description. Nên giữ **restricted evidence ref**, không đính mọi dữ liệu nhạy cảm lên một tracker có quyền xem rộng.

### 10.4. Jira/GitHub/GitLab/DefectDojo: khác nhau ở nhiệm vụ

| Loại hệ thống | Phù hợp làm gì? | Điều cần test |
| --- | --- | --- |
| **GitHub Issues** | Công việc khắc phục gắn repository, PR, owner | API permission, cross-repo sync, reopen, labels |
| **GitLab Issues** | Issue/MR/CI workflow trong GitLab | Group/project scope, API tokens, status mapping |
| **Jira** | Workflow liên nhóm, priority, SLA, approvals | Custom fields, transitions, rate limits, permissions |
| **AppSec finding manager (ví dụ DefectDojo)** | Ingest/triage/dedup findings, engagements và correlation | Parser support, dedup semantics, integration tới tracker |
| **SIEM/monitoring** | Alerts runtime và operational incidents | Không tự coi alerts này là ticket remediation đầy đủ |

**Không có một sản phẩm phù hợp mọi yêu cầu**. Jira có thể là task system nhưng không tự biết scanner coverage; một AppSec manager có thể ingest findings nhưng không thay thế approval policy hoặc PR workflow. Phải xác định **source of truth** cho từng trường: raw findings, technical verdict, assignment, release exception và remediation status.

### 10.5. Một workflow issue đúng nghĩa

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> TRIAGE
    TRIAGE --> CONFIRMED
    TRIAGE --> FALSE_POSITIVE
    TRIAGE --> NEEDS_INFORMATION
    CONFIRMED --> IN_REMEDIATION
    CONFIRMED --> ACCEPTED_RISK
    IN_REMEDIATION --> FIX_PENDING_VERIFY
    FIX_PENDING_VERIFY --> FIXED_VERIFIED
    FIX_PENDING_VERIFY --> IN_REMEDIATION
    ACCEPTED_RISK --> REASSESSMENT
    REASSESSMENT --> IN_REMEDIATION
    REASSESSMENT --> ACCEPTED_RISK
    FALSE_POSITIVE --> REOPENED
    FIXED_VERIFIED --> REOPENED
    REOPENED --> TRIAGE
~~~

Đây là **state machine khái niệm**, không phải workflow cài sẵn của Jira/DefectDojo. Các trạng thái như `FALSE_POSITIVE`, `ACCEPTED_RISK` và `FIXED_VERIFIED` **không được gộp về một “Closed” không có lý do**.

### 10.6. Mỗi sự kiện phải rõ nguồn quyết định

| Sự kiện | Ai/cái gì có thể kích hoạt | Điều kiện |
| --- | --- | --- |
| Create candidate | Scanner adapter sau validation | Report hợp lệ, finding identity |
| Confirm FP | Reviewer được phân quyền | Có bằng chứng guard/rule/context |
| Confirm TP | Reviewer hoặc automated evidence policy đủ mạnh | Scope và evidence rõ |
| Assign owner | Ownership mapper/team reviewer | Asset mapping nhất quán |
| Mark fixed in code | PR merge/build record | Chưa đồng nghĩa deployed fix |
| Mark fixed verified | Verification job + reviewer nếu yêu cầu | Đúng artifact, regression pass |
| Accept risk | Risk owner có thẩm quyền | Scope, controls, expiry và approval |
| Reopen | Regression/new evidence/policy expiry | Có lý do và audit trail |
| Close scanner failure | Pipeline owner | Scanner restored và coverage retested |

**Không cho một bot với tracker token rộng** tự tạo risk acceptance, tự phê duyệt ngoại lệ hoặc tự đóng findings vì không thấy ở một scan thất bại. Các quyền này phải được review theo governance.

## 11. Đồng bộ findings và tickets: idempotency, ownership, reconciliation

### 11.1. Quy tắc “upsert có kiểm soát”, không phải “create mỗi run”

Một sync worker tốt thường thực hiện:

~~~text
Read current validated scanner observations
→ map to canonical finding identity
→ locate existing canonical case and linked issue
→ check source/run/provenance and reviewer decisions
→ create only when no valid match exists
→ update existing issue with new evidence + lastSeen
→ do not overwrite manually approved verdict/exception
→ reconcile disappeared findings only after valid full scan
→ publish audit event, not just mutate issue silently
~~~

Nếu report đột ngột rỗng vì scanner không load rules, **không đóng hàng loạt tickets**. Kết quả `NOT_SEEN` chỉ có ý nghĩa khi **một lần quét hợp lệ, đủ coverage, cùng rule/query scope và đúng artifact** đã được xác minh.

### 11.2. Phân biệt `firstSeen`, `lastSeen` và `fixedAt`

| Trường | Nghĩa | Cập nhật khi |
| --- | --- | --- |
| `firstSeen` | Lần đầu có observation phù hợp | Finding mới thật |
| `lastSeen` | Lần quét hợp lệ gần nhất vẫn quan sát thấy | Scanner lại phát hiện trong scope |
| `lastEvaluated` | Lần gần nhất scope phù hợp được đánh giá | Scan hợp lệ, kể cả không alert |
| `fixedInCommit` | Commit chứa sửa code | PR/test review xác nhận |
| `fixedVerifiedAt` | Lần kiểm chứng fix đúng artifact/runtime | Regression/DAST hợp lệ |
| `lastDecisionAt` | Thay đổi triage/risk disposition | Reviewer hoặc risk owner |
| `reopenedAt` | Lỗi tái xuất hiện sau verified fix | New evidence với scope rõ |

Không lấy `lastSeen` cũ làm dấu hiệu fixed nếu scan hiện tại **không bao phủ** vị trí đó. Một tool update làm rule không còn chạy cũng có thể khiến finding “biến mất”.

### 11.3. Idempotency key cần thiết cho sync retry

Một request tạo ticket có thể timeout **sau khi server đã tạo issue**. Nếu client gửi lại không có idempotency/reconciliation, sẽ tạo duplicate.

Gợi ý:

~~~text
idempotency key =
  canonicalFindingId + trackerProject + intendedOperation

on retry:
  query/link existing issue by canonicalFindingId
  if exists and valid -> update/reconcile
  else -> create once using supported idempotency mechanism
~~~

Một số tracker không có native idempotency key. Khi đó adapter cần **state store, unique external reference hoặc search-before-create + concurrency control**; không tuyên bố search-before-create là tuyệt đối an toàn trước race condition.

### 11.4. Tách một source of truth cho mỗi loại trạng thái

| Dữ liệu | Nguồn chuẩn nên cân nhắc | Vì sao |
| --- | --- | --- |
| Raw alert/evidence | Immutable scanner artifact | Không thay lịch sử |
| Execution/coverage | CI run manifest + diagnostics | Phản ánh việc quét thật |
| Technical verdict TP/FP | Approved triage workflow | Cần reviewer/evidence |
| Risk acceptance | Authorized risk register | Cần scope, approver, expiry |
| Remediation task | Jira/GitHub/GitLab tracker | Quản lý người làm và kế hoạch |
| Fix verification | CI tests/reviewed runtime evidence | Ticket closed không đủ |
| Release decision | Security policy aggregator | Tổng hợp mọi chiều |

Nếu tracker cho phép mọi developer sửa field `risk accepted` mà không có approval, không nên coi tracker field đó là bằng chứng quản trị. Hãy link tới **risk register** có quyền/điều kiện phê duyệt phù hợp.

### 11.5. Chống vòng lặp đồng bộ hai chiều

Ví dụ bot A sync tracker Jira tới AppSec platform, bot B sync ngược lại. Bot A đổi label, bot B nhận “changed” và đổi lại comment, tạo vòng lặp updates.

Các biện pháp:

1. Định nghĩa **field ownership**: scanner evidence một chiều, assignment hai chiều có quy tắc, risk approval chỉ nguồn chính.
2. Dùng **event IDs/correlation IDs** và idempotency.
3. Không đẩy lại event do chính adapter tạo nếu state không đổi.
4. Dùng **optimistic version/concurrency token** khi API hỗ trợ.
5. Có rate limits, backoff, dead-letter queue và reconciliation schedule.
6. Khi conflict không giải quyết được, ghi `SYNC_CONFLICT` và đòi review, không tự đè verdict.

### 11.6. Reopen đúng và không tự đóng sai

| Tình huống | Hành vi sync phù hợp |
| --- | --- |
| Finding vẫn thấy sau commit mới, fix chưa verified | Giữ open và thêm evidence |
| Fix đã verify ở commit B, scan C lại thấy cùng lỗi | Reopen nếu cùng root cause/scope có bằng chứng |
| Finding biến mất vì report bị lỗi | Giữ trạng thái cũ, tạo scanner incident |
| Rule bị xóa khỏi ruleset | Coverage/rule change, không tự mark fixed |
| DAST không tới endpoint vì login hỏng | Không đóng issue BOLA |
| Duplicate được review | Link canonical case, không mất affected routes |
| Risk acceptance hết hạn | Reassess; không auto-renew |
| FP quyết định trước không còn đúng sau policy change | Reopen triage |

Một tracker API có nút “close” đơn giản không đủ để thể hiện các điều kiện này. **Khả năng custom fields, transitions và automation có audit** là tiêu chí tích hợp quan trọng.

### 11.7. Phân công owner không thể chỉ dựa vào folder

Một finding CodeQL trong `shared-auth-lib` có thể do platform team sở hữu, nhưng ảnh hưởng nhiều services. Một ZAP finding ở `/api/orders` có thể do API team xử lý, trong khi lỗi HTTP header thực ở ingress/CDN thuộc platform.

Owner mapping nên dựa:

- CODEOWNERS/service catalog và deployment ownership.
- Detector category và root cause (application/edge/IaC).
- Business risk owner đối với ngoại lệ.
- Priority/SLA và on-call escalation khi cần.

Đánh giá connector: khi không xác định được owner, nó có tạo **unassigned triage queue** và thông báo đúng người không, hay tự gán bừa vào một team?

### 11.8. Một hồ sơ tracker synchronization đầy đủ

~~~yaml
# Ví dụ ledger của adapter, không phải API Jira/GitHub native.
finding_sync:
  canonical_finding_id: "SEC-ORDERS-042"
  tracker:
    provider: "jira-example"
    project: "APPSEC"
    issue_key: "APPSEC-1042"
  source:
    tool: "CodeQL"
    first_assessment: "SAST-040"
    latest_valid_assessment: "SAST-042"
    rule_id: "example.sql.query"
  lifecycle:
    technical_verdict: "CONFIRMED"
    remediation_state: "IN_PROGRESS"
    risk_disposition: "REMEDIATE"
    fixed_verified: false
  synchronization:
    correlation_id: "sync-fixture-042"
    last_successful_sync: "2026-12-07T10:00:00Z"
    last_attempt_status: "SUCCEEDED"
    idempotency_key_ref: "restricted-sync-key-042"
    owner: "integration-platform-team"
~~~

Không gửi raw secrets vào ledger. Nên giữ **provider issue ID** và **canonical finding ID** độc lập; nếu chuyển từ Jira sang GitHub Issues, security case không bị mất identity.

## 12. Quy trình chấm điểm lựa chọn công cụ có thể giải thích

### 12.1. Loại trừ theo MUST trước khi tính điểm

Một ứng viên có trải nghiệm tuyệt vời nhưng **không bảo vệ được source code hoặc secrets theo yêu cầu pháp lý/nội bộ** phải được loại hoặc chỉ xét lại khi có thiết kế giảm thiểu được phê duyệt. Tương tự, nếu scanner không cung cấp output hoặc APIs đủ cho **security verdict/coverage validation** và không thể xây adapter đáng tin, điểm UX không thể bù.

~~~mermaid
flowchart TD
    A["Xác định workloads + phạm vi yêu cầu"] --> B["MUST: detection, permission, data policy, execution validity"]
    B --> C{"Có đáp ứng MUST hoặc adapter khả thi?"}
    C -->|Không| D["Reject / record blocker"]
    C -->|Có| E["PoC với positive, negative, failure fixtures"]
    E --> F["Thu evidence CI/API/SARIF/tracker"]
    F --> G["Chấm điểm theo trọng số của use case"]
    G --> H["Cost, risk, maintainability & unknowns"]
    H --> I["Recommendation with assumptions and exit plan"]
~~~

**Một công cụ chưa được test không nên nhận điểm 5** chỉ vì quảng cáo. Với tiêu chí không có bằng chứng, để **UNKNOWN** và không tính như đã đạt.

### 12.2. Ma trận trọng số mẫu

Một nhóm triển khai hệ thống CI/CD bảo mật cho Java/Spring + SPA có thể chọn:

| Tiêu chí | Trọng số minh họa | Evidence tối thiểu |
| --- | ---: | --- |
| Detection fit với use case | 20% | TP/FP fixtures, rule coverage và runtime cases |
| CI/CD reliability & gates | 20% | Success/failure/cancel/timeout tests |
| API/automation | 15% | Auth, trigger/poll/export, pagination/retry |
| SARIF/report fidelity | 15% | Schema, location, evidence, run provenance |
| Tracker workflow | 10% | Create/dedup/reopen, approval boundaries |
| Security/privacy/governance | 10% | RBAC, secrets, data handling, audit |
| Performance/cost/operability | 10% | Benchmark và maintenance effort |
| **Tổng** | **100%** | |

**Trọng số phải dựa trên yêu cầu của nhóm**, không phải giá trị chuẩn. Với dịch vụ chịu ràng buộc dữ liệu, security/privacy có thể là **MUST đồng thời có trọng số**. Với DAST phức tạp, authenticated coverage có thể là MUST quan trọng hơn SARIF.

### 12.3. Công thức tính điểm

Cho điểm mỗi tiêu chí từ **1 đến 5**, trong đó:

| Điểm | Định nghĩa |
| --- | --- |
| 1 | Không đáp ứng/PoC thất bại rõ |
| 2 | Đáp ứng một phần, cần workaround tốn kém |
| 3 | Đáp ứng yêu cầu chính với hạn chế được quản lý |
| 4 | Đáp ứng tốt, có bằng chứng trực tiếp |
| 5 | Đáp ứng rất tốt, được kiểm chứng cả failure paths và vận hành |

\[
\text{Weighted score}
= \sum_{i=1}^{n}\left(\frac{w_i}{100}\times s_i\right),
\quad \sum_i w_i=100,\quad 1\leq s_i\leq5.
\]

Điểm tối đa là **5**. Một ứng viên có `UNKNOWN` ở tiêu chí trọng yếu không nên được giả định `3`; có thể công bố **score range** hoặc yêu cầu PoC tiếp.

### 12.4. Ví dụ tính điểm cho **hai giải pháp SAST**, không so SAST với DAST

Hai ứng viên **X** và **Y** là giải pháp tích hợp giả định được test cùng **bộ SAST Java fixtures và cùng CI runner**, không phải điểm thật của Semgrep/CodeQL:

| Tiêu chí | Trọng số | X (1–5) | Y (1–5) |
| --- | ---: | ---: | ---: |
| Detection fit | 20 | 4 | 5 |
| CI/CD reliability | 20 | 5 | 3 |
| API/automation | 15 | 4 | 3 |
| SARIF/report fidelity | 15 | 4 | 5 |
| Tracker workflow | 10 | 3 | 4 |
| Security/governance | 10 | 4 | 4 |
| Operability/cost | 10 | 4 | 3 |
| **Tổng có trọng số** | **100** | **4,10/5** | **3,90/5** |

Kiểm tra X:

\[
0{,}20(4)+0{,}20(5)+0{,}15(4)+0{,}15(4)
+0{,}10(3)+0{,}10(4)+0{,}10(4)=4{,}10.
\]

Kiểm tra Y:

\[
0{,}20(5)+0{,}20(3)+0{,}15(3)+0{,}15(5)
+0{,}10(4)+0{,}10(4)+0{,}10(3)=3{,}90.
\]

**Kết luận đúng:** nếu cả hai đều đạt MUST và các điểm có bằng chứng tương đương, X được ưu tiên theo trọng số mẫu **vì độ tin cậy CI cao hơn**, mặc dù Y có detection fit cao hơn. Nếu đổi trọng số theo nhu cầu ứng dụng, kết quả có thể đảo. Đây chỉ là **bài toán minh họa**, không khẳng định sản phẩm nào đứng đầu.

### 12.5. Không tính chung một điểm tuyệt đối cho Semgrep, CodeQL và ZAP

Semgrep/CodeQL phục vụ **SAST**, ZAP phục vụ **DAST**. Một ma trận 1–5 có thể dùng để so sánh **giải pháp trong cùng nhiệm vụ**, nhưng không cộng điểm của chúng như những sản phẩm thay thế trực tiếp. Đánh giá:

1. **SAST capability/coverage**: cần một hay cả hai công cụ, hay một giải pháp khác?
2. **DAST capability/coverage**: ZAP đáp ứng authenticated use cases nào?
3. **Integration architecture**: các scanners có đưa dữ liệu về chung pipeline/tracker/quality gate hợp lý không?
4. **Portfolio cost**: tổng runtime, API, storage, triage, maintenance.

Một portfolio có thể phù hợp hơn công cụ điểm cao riêng lẻ vì nó bao phủ các lớp lỗi **khác nhau**.

### 12.6. Sensitivity analysis: điểm có bền với thay đổi trọng số không?

Sau khi tính, thử:

- Tăng trọng số detection từ 20% lên 30%; tiêu chí nào phải giảm?
- Tăng integration reliability khi self-hosted runner thường mất mạng.
- Nâng data governance thành MUST nếu xuất hiện hạn chế pháp lý.
- Giả định API enterprise feature cần license khác và tăng cost.
- Nếu SARIF consumer không hỗ trợ một DAST projection, có adapter thay thế không?

Nếu thứ hạng đổi mạnh bởi điều chỉnh nhỏ, cần **thảo luận trade-off**, không báo kết luận chắc chắn dựa vào sai số giả.

### 12.7. Tổng chi phí sở hữu (TCO)

Một công thức ước lượng:

\[
\text{TCO}_{12m}
= \text{license}
+ \text{compute/storage}
+ \text{integration engineering}
+ \text{triage labor}
+ \text{maintenance/upgrades}
+ \text{support/incident cost}.
\]

Đây là khung kế toán ước tính, không bao gồm mọi chi phí gián tiếp như developer waiting time hoặc compliance. Ghi rõ **giả định số scan, số repo, cloud egress, tần suất ruleset update, giờ triage FP và thời gian bảo trì adapter**.

### 12.8. Khi nào nên chọn “native connector” thay vì tự viết adapter?

| Native connector | Custom adapter |
| --- | --- |
| Có thể triển khai nhanh, ít mã riêng | Chủ động schema, routing và workflow |
| Phụ thuộc tính năng/plan/roadmap vendor | Cần người duy trì parser/API sync |
| Có thể phù hợp issue basics nhưng thiếu custom fields | Có thể bảo toàn business context tốt hơn |
| Version upgrade có thể thay semantics | Có thể đặt compatibility tests nhưng vẫn có nợ |
| Vendor support có thể giúp vận hành | Chịu trách nhiệm on-call của chính đội ngũ |

Chọn **native** khi nó thực sự làm được các tình huống create/dedup/reopen/gate/approval được test; chọn **adapter** khi yêu cầu trường dữ liệu/workflow khác và có người bảo trì. Với dữ liệu nhạy cảm, cả hai đều cần security review.

## 13. PoC 10 bước để chứng minh khả năng tích hợp

### Bước 1 — Xác nhận mục tiêu của PoC

Định nghĩa:

~~~yaml
poc_goal:
  module: "DEVSECOPS_SAST_DAST"
  chapter: "Lựa chọn công cụ"
  code_stack: "Java/Spring Boot + TypeScript SPA"
  ci: "approved CI runner"
  sast_candidates: ["Semgrep", "CodeQL"]
  dast_candidate: "ZAP"
  report_consumers: ["code-scanning UI", "AppSec normalizer"]
  issue_tracker: "approved sandbox project"
  target: "synthetic repository + authorized staging"
  out_of_scope: ["production active scanning", "real customer data"]
~~~

Đây là **test manifest giả**, không phải file cấu hình chạy được. Lấy yêu cầu chính thức của nhóm: không thể đánh giá integration nếu chưa biết CI/tracker/phạm vi dữ liệu và những điều **không được làm**.

### Bước 2 — Chuẩn bị bộ fixtures có ground truth

SAST:

- Java **SQL concat** bị coi là lỗi theo policy và biến thể **parameterized query** an toàn.
- Path **BOLA thiếu object guard** và path có **authorization service** đúng.
- Một file không được parser hỗ trợ hoặc intentionally excluded để kiểm tra coverage.
- Một rule config sai có chủ đích, chạy trong PoC riêng.

DAST (chỉ staging test được phép):

- Trang HTML được phép quét passive headers.
- API protected có fixture user A/B; positive A→A, B→B và negative B→A.
- Một route trả 401/login page khi token hết hạn.
- Một trường hợp thiếu CSRF token để test `AUTH_SETUP_FAILED`.
- Một API operation có side effect **chỉ trên dữ liệu giả** với rollback.

**Ground truth** được định nghĩa trước khi xem tool output, tránh gán nhãn theo chính cảnh báo đang đo. Tách test của rule engine với kiểm tra bảo mật nghiệp vụ.

### Bước 3 — Pin và ghi versions

Một manifest:

~~~yaml
tool_manifest:
  semgrep:
    version: "<pin-after-evaluation>"
    ruleset_ref: "security-rules@R7"
  codeql:
    cli_version: "<pin-after-evaluation>"
    query_suite_ref: "security-suite@Q12"
  zap:
    image_digest: "<pin-and-verify>"
    addons_ref: "<reviewed-addons>"
  adapter:
    schema_version: "finding-normalizer-1"
  cicd:
    runner_image_ref: "<immutable-ref>"
  source_commit: "fixture-abc1234"
~~~

Đừng ghi version giả thành “đã test”. Trường placeholder nghĩa là **chưa xác minh**. Với vendor SaaS mà không pin toàn service được, lưu **API version, product build/release, rule pack timestamp và ngày PoC**.

### Bước 4 — Chạy các trường hợp thành công

| ID | Phép kiểm | Kết quả kỳ vọng |
| --- | --- | --- |
| POC-S-01 | Semgrep positive SQL fixture | Alert gắn rule/path, evidence hợp lệ |
| POC-S-02 | Semgrep negative prepared query | Không có false alert theo rule expectation hoặc ghi FP |
| POC-C-01 | CodeQL database đúng Java modules | Extract đủ, report query đúng |
| POC-C-02 | CodeQL SARIF upload | Consumer nhận đúng rule/file/line |
| POC-D-01 | ZAP baseline public | Response/risk/confidence đúng phạm vi |
| POC-D-02 | ZAP authenticated A→A/B→B | Handler reached, đúng session |
| POC-D-03 | B→A authorization fixture | Verdict dựa policy, không chỉ HTTP code |
| POC-I-01 | Normalizer ingestion | Canonical findings giữ original fields |
| POC-I-02 | Ticket creation | Tạo đúng project, owner, link |
| POC-I-03 | CI gate | Apply cả assessment validity và security policy |

Một testcase đánh giá tool phải có **actual observed, reference và reviewer**. Nếu command chạy nhưng output không có dữ liệu cần so, status là **UNKNOWN/FAIL**, không tự đánh PASS.

### Bước 5 — Inject lỗi thực thi có kiểm soát

Đây là bước quan trọng nhất để đánh giá chất lượng tích hợp:

| Failure injected | Mong đợi từ hệ thống tích hợp |
| --- | --- |
| Semgrep rules path không tồn tại | `RULESET_LOAD_FAILED`, không zero findings |
| Semgrep ignore toàn bộ một module dự kiến | `COVERAGE_PARTIAL` |
| CodeQL database creation hỏng | `EXTRACTION_FAILED`, không clean report |
| CodeQL report malformed | `REPORT_INVALID` |
| ZAP token hết hạn | `AUTH_BASELINE_FAILED` |
| ZAP target staging 502 | `TARGET_UNAVAILABLE` |
| ZAP WAF/rate limit chặn trước handler | `TEST_NOT_EVALUATED` cho handler |
| API trả 429 | Backoff, bounded retry, no silent page loss |
| Tracker token 403 | `ISSUE_SYNC_FAILED`, findings không mất |
| Upload SARIF 403 | `INGESTION_FAILED`, local report có thể còn hợp lệ |
| Runner cancelled | `SCAN_CANCELLED`/missing artifacts recognized |
| Wrong commit artifact | `PROVENANCE_MISMATCH` |
| Expired risk acceptance | Không auto-allow/renew |

Không inject lỗi bằng cách xóa hệ thống production hoặc gây DoS. Dùng **test config, mock endpoints, fake credentials trong sandbox và runner thử**.

### Bước 6 — Kiểm thử SARIF/report mapping

Cho một finding qua:

~~~text
CodeQL raw SARIF
→ validate SARIF schema
→ normalize code location, severity/rule, fingerprint
→ create canonical finding
→ upload to code scanning UI
→ create issue with correct source link
→ confirm issue shows correct commit/path/line and owner
~~~

Tương tự với ZAP:

~~~text
ZAP native JSON
→ check auth baseline + handler
→ retain URL/method/parameter/risk/confidence
→ redact request/response
→ normalize location.kind=http
→ create issue with restricted evidence link
→ confirm no fake source line is invented
~~~

**Điểm PASS không chỉ là file JSON/SARIF parse được.** Reviewer phải mở finding ở consumer để xem **đúng vị trí và bằng chứng**.

### Bước 7 — Kiểm thử dedup và lifecycle

1. Chạy cùng fixture lỗi hai lần: **không tạo hai tickets**.
2. Thêm comment trước dòng lỗi: finding nên được **tái liên kết hợp lý**.
3. Đổi code sửa lỗi: finding được đánh **FIX_PENDING_VERIFY** rồi **FIXED_VERIFIED** khi có evidence.
4. Reintroduce lỗi: phải **reopen hoặc tạo finding mới đúng root-cause policy**.
5. Tắt scanner/missing report: **ticket không tự đóng**.
6. FP có evidence: gắn **FALSE_POSITIVE** trong tracker/triage và audit.
7. Risk accepted: phải có **risk owner + scope + expiry**, không đổi technical verdict.
8. Simulate tracker API timeout sau khi tạo ticket: retry **không duplicate**.

Nếu connector chỉ hỗ trợ tạo ticket mới và không thể update/reopen, phải tính **chi phí adapter** hoặc coi là fail với yêu cầu workflow hai chiều.

### Bước 8 — Đo performance, cost, operability

Ghi median/p95 cold start, thời gian quét, memory/disk, API call count, report size, ticket sync latency, false positive triage effort. Dùng **cùng workload, runner và concurrency** khi so ứng viên cùng lớp, không so thời gian CodeQL whole-repo với Semgrep diff-only rồi kết luận cái nào “nhanh hơn”.

Với DAST, phải giữ cùng **authorized scope, request budget, auth fixtures và target build**. Không tăng scan rate quá ROE chỉ để đạt benchmark.

### Bước 9 — Security/privacy và integration resilience review

Đánh giá:

- Secrets/tokens ở runner và logs.
- Source/evidence data egress và retention.
- Tracker/consumer RBAC, API scopes.
- Third-party actions/plugins và trusted provenance.
- Webhook signatures, rate-limit/retry budgets.
- Malformed or malicious scanner message vào issue description.
- Fail-closed decisions và release-waiver separation.
- Khả năng phục hồi sau API downtime.

Không dùng PoC đánh giá “tính năng kỹ thuật” để bỏ qua review **pháp lý, data residency hoặc hợp đồng** khi tổ chức yêu cầu.

### Bước 10 — Quyết định với điều kiện rõ

Một report cuối:

~~~text
Use case:
Candidate version/plan/mode:
MUST criteria: PASS/FAIL/UNKNOWN with evidence
Weighted score: number only for tested criteria
Detection fixtures: TP/FP/FN limitations
CI validity tests: tested/failed/unknown
API scope and permissions:
SARIF/report mapping fidelity:
Tracker lifecycle and dedup:
Performance/TCO estimate:
Security/privacy blockers:
Integration owner and migration plan:
Decision: SELECT / CONDITIONAL / REJECT / MORE_POC_NEEDED
Assumptions and review date:
~~~

Một quyết định **CONDITIONAL** là hợp lý nếu scanner tốt nhưng API upload hoặc fingerprint reconciliation cần adapter—miễn có **owner, chi phí và điều kiện nghiệm thu**. Không gán `SELECT` chỉ vì một demo thành công với một finding.

## 14. API adapter và normalizer: mẫu triển khai có kiểm soát

### 14.1. Tầng adapters không phải chỉ chuyển tên các trường

Một adapter đúng cần xác thực **ba bất biến**:

1. **Result integrity:** report đúng format/version và không bị thiếu/đổi file.
2. **Assessment validity:** execution và coverage đủ cho kết luận, target/provenance đúng.
3. **Semantic fidelity:** finding type, location, severity, evidence và identity không bị bóp méo.

Một converter chỉ làm `JSON.alerts[] → SARIF.results[]` nhưng bỏ qua `scan_failed` và `auth_baseline` sẽ tạo **cảm giác an toàn giả**.

### 14.2. Một mẫu normalized assessment

~~~json
{
  "assessmentId": "assessment-fixture-042",
  "tool": {
    "name": "ZAP",
    "version": "pinned",
    "mode": "authorized-staging-DAST"
  },
  "target": {
    "service": "orders-service",
    "deploymentRevision": "staging-R8",
    "imageDigestRef": "sha256:<verified-digest>"
  },
  "execution": {
    "status": "COMPLETED",
    "rawReportValid": true
  },
  "coverage": {
    "status": "PARTIAL",
    "plannedCases": 20,
    "evaluatedCases": 16,
    "authBaseline": "PASS",
    "missingCases": 4
  },
  "detection": {
    "status": "FINDINGS",
    "rawAlerts": 2,
    "findingsRef": "restricted/zap-042.json"
  },
  "triage": {
    "confirmed": 1,
    "needsInvestigation": 1
  },
  "gate": {
    "decision": "REVIEW_REQUIRED",
    "reasons": [
      "one confirmed finding",
      "four authorized cases not evaluated"
    ]
  }
}
~~~

Ví dụ giả lập này cố tình có **execution COMPLETED + coverage PARTIAL + finding thật** để ngăn tư duy “chỉ một trạng thái tổng”. Schema không phải output trực tiếp của ZAP.

### 14.3. Pseudocode phân biệt malformed/missing report

~~~python
# Chỉ minh họa một adapter nội bộ, không parse JSON vendor thật.
import json
from pathlib import Path

def read_normalized_report(path):
    report_file = Path(path)
    if not report_file.is_file() or report_file.stat().st_size == 0:
        return {"execution": "REPORT_MISSING", "detection": "NOT_EVALUATED"}

    try:
        report = json.loads(report_file.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError):
        return {"execution": "REPORT_INVALID", "detection": "NOT_EVALUATED"}

    required = ("assessmentId", "execution", "coverage", "detection")
    if not all(field in report for field in required):
        return {"execution": "SCHEMA_MISMATCH", "detection": "NOT_EVALUATED"}

    if report["execution"].get("status") != "COMPLETED":
        return {"execution": "NOT_COMPLETED", "detection": "NOT_EVALUATED"}

    if report["coverage"].get("status") != "COMPLETE":
        return {
            "execution": "COMPLETED",
            "coverage": "PARTIAL",
            "detection": "NOT_ASSURED_FOR_PLANNED_SCOPE"
        }

    return {"execution": "COMPLETED", "validatedReport": report}
~~~

Hàm chỉ biểu diễn **logic fail-safe ban đầu**. Hệ thống thật còn phải validate **JSON Schema, provenance/commit, integrity hash, expected tool version, rule pack, report size limits, pages/instances, auth baseline** và trường hợp có findings hợp lệ trong **partial scope**. Không dùng code rút gọn làm gate production.

### 14.4. Bản đồ dữ liệu từ scanner sang issue tracker

| Scanner data | Normalized | Tracker presentation | Giới hạn |
| --- | --- | --- | --- |
| Rule/plugin ID | `source.ruleId` | Custom field/label | Giữ tool namespace |
| Source path/line | `location.source` | Link vào commit/file | Không phù hợp DAST thuần URL |
| HTTP route/method | `location.http` | Route + method field | Đừng ghi raw secrets |
| Severity/risk | `signal.originalSeverity` | Priority theo policy | Không suy TP |
| Confidence | `signal.confidence` | Triage aid | Không thay evidence |
| SARIF fingerprint | `identity.vendorFingerprint` | External case reference | Có thể thiếu/khác version |
| Source/sink trace | `evidenceRef` | Restricted link | Không expose entire source |
| Scan ID/build | `assessmentRef` | Provenance link | Không lấy tên branch làm duy nhất |
| Triage verdict | `technicalVerdict` | Reviewer field | Source of truth rõ |
| Risk acceptance | `riskExceptionRef` | Approved exception link | Không tự approve bằng bot |
| Retest result | `verificationRef` | Fix verified workflow | Kiểm tra đúng artifact |

Khi tracker không hỗ trợ custom field, có thể dùng một **structured section** trong description hoặc external record ref, nhưng cần kiểm tra **searchability, permissions, update safety và migration path**.

### 14.5. Tích hợp API mà không rò sensitive evidence

Không gửi dạng này:

~~~json
{
  "description": "Found token: eyJ...<REAL_TOKEN>...; full response body..."
}
~~~

Thay bằng:

~~~json
{
  "title": "Potential authorization issue in orders endpoint",
  "description": "See restricted evidence SEC-042; no credential included.",
  "externalFindingRef": "SEC-ORDERS-042",
  "evidenceRef": "restricted://security/SEC-042"
}
~~~

`restricted://` là **URI giả**, không phải đường dẫn thực. Khi triển khai, dùng hệ thống evidence storage có **ACL, TTL, redaction, audit trail**; không nhúng URL token bearer vào issue public.

### 14.6. Không biến error của integration thành finding trên app

Nếu upload SARIF báo 403, đó là **permission/ingestion failure**. Nếu Jira API trả 429, đó là **sync backlog**. Nếu CodeQL database creation lỗi, đó là **SAST execution/coverage**. Mỗi lỗi nên có operational ticket/metric và owner tương ứng; không tạo vulnerability “Critical application failure” chỉ từ mã HTTP của external API.

## 15. Bảo mật, quản trị và tiêu chuẩn chọn giải pháp dài hạn

### 15.1. Security review của integration không được nhẹ hơn scanner

Một công cụ an ninh có thể nhận access tới source code bí mật, dependency credentials và responses của ứng dụng. Quy trình lựa chọn phải đánh giá:

- Scanner chạy trên **local/self-hosted runner** hay gửi dữ liệu ra SaaS?
- Dữ liệu nào được upload: full source, snippets, paths, fingerprints, HTTP bodies, cookies?
- Data residency, encryption at rest/in transit, retention/deletion và audit.
- Người nào có thể xem reports, evidence, source snippets và credentials?
- API token có scopes tối thiểu, expiry, rotation và revocation không?
- Có SSO/SCIM/RBAC và separation of duties phù hợp không?
- Marketplace actions/plugins/rulesets có được pin và review provenance?
- Nếu vendor outage/đổi API, có cách export findings và migration không?

Một sản phẩm có nhiều connectors nhưng không đáp ứng **data governance MUST** không phải lựa chọn tốt chỉ vì triển khai nhanh.

### 15.2. Quyền phân vai trong pipeline

| Vai trò | Quyền cần | Không nên có |
| --- | --- | --- |
| Scanner executor | Read source/test target, publish run artifact | Approve risk acceptance |
| Artifact normalizer | Read raw report và run metadata | Sửa scanner raw evidence |
| Issue sync bot | Create/update trong tracker project giới hạn | Approve deployment/modify risk register |
| AppSec reviewer | Xác minh TP/FP, severity, evidence | Thay đổi original scan result |
| Risk owner | Phê duyệt risk exception có phạm vi | Rewrite technical verdict thành FP |
| CI release gate | Read signed/validated decisions | Tự tạo exception mới |
| Integration maintainer | Update adapter/ruleset theo review | Dùng unreviewed production secrets |

**Least privilege** nên được test: nếu bot chỉ cần cập nhật issue trong một dự án, token có cấp quyền admin organization không? Nếu có, cần giảm và ghi blocker khi không thể.

### 15.3. Tránh dữ liệu nhạy cảm trong SARIF/issue descriptions

Đầu vào scanner có thể gồm:

- Secret/token hard-coded trong mã.
- HTTP Authorization header, session cookie từ ZAP.
- Customer data trong response evidence.
- Source snippet thuộc tài sản sở hữu trí tuệ.
- User-controlled payload/HTML trong message.

Trước khi upload hoặc comment issue:

1. **Redact secret/PII** theo loại dữ liệu, không chỉ regex đơn giản.
2. Tách **restricted evidence reference** khỏi summary có thể xem rộng.
3. Escape Markdown/HTML khi render messages; coi scanner messages là untrusted.
4. Giới hạn file sizes và tránh tải các artifacts không cần thiết.
5. Kiểm tra retention, purge/deletion và quyền truy cập sau khi ticket đóng.
6. Không sao chép HTTP body chứa dữ liệu thật để “chứng minh” vulnerability.

Một finding về secret leak **không được tái xuất hiện như secret leak mới vì chính integration bot dán token vào Jira**.

### 15.4. Threat model webhook và API callback

Webhook giả mạo `scan.completed` có thể khiến CI ingest một report giả hoặc đóng findings. Điều kiện:

- Xác thực nguồn/signature hoặc transport identity được tin.
- Kiểm tra event ID, replay window và idempotency.
- Đối chiếu `scan ID + target/version` với manifest do CI tạo.
- **Không tin status chỉ từ webhook**; tải report và validate.
- Không cho webhook từ code PR tự điều chỉnh security policy.
- Log/audit callback failures và malformed payloads.

Không có một công nghệ xác thực webhook duy nhất phù hợp mọi provider; khi đánh giá phải test cơ chế **thực được hỗ trợ ở version/plan đó**.

### 15.5. Audit và traceability là tiêu chí nghiệp vụ

Một reviewer cần truy ngược:

~~~text
Ticket APPSEC-1042
  canonical finding SEC-ORDERS-042
    raw CodeQL result SAST-041-7
    ruleset Q12
    source commit abc1234
    file/sink path
    reviewer confirmed
    PR fixing change
    build and deployment digest
    verified regression run
    decision history and owner
~~~

Không cần tất cả data nằm trong một hệ thống, nhưng **liên kết và quyền truy cập phải hoạt động**. Đối với release audit, cần biết **vì sao build được phép phát hành** dù có finding hoặc scanner gap.

### 15.6. Policy exceptions phải có vòng đời

| Exception type | Cần record | Không được làm |
| --- | --- | --- |
| **FP suppression** | Finding scope, rule, evidence, reviewer, review trigger | Dùng để ẩn lỗi thật |
| **Risk acceptance** | Confirmed risk, owner approval, controls, expiry | Biến TP thành FP |
| **Scanner outage waiver** | Lý do chưa quét, scope, approver, expiry, recovery plan | Ghi `NO_FINDINGS` |
| **Coverage exclusion** | Tài sản/exclusion rationale, owner, compensating checks | Tính tài sản excluded là evaluated |

Nếu công cụ không thể lưu exceptions mà không làm mất technical verdict, cần **external risk register** hoặc adapter có mapping rõ.

### 15.7. Version drift và exit strategy

Việc lựa chọn không kết thúc sau PoC. Định kỳ kiểm tra:

- Khi nâng scanner version, output schema/exit semantics có đổi?
- Query/ruleset update ảnh hưởng tỷ lệ findings?
- API deprecation hoặc required scopes thay đổi?
- Native connector/marketplace action có còn được maintain?
- Data export cho migration có giữ IDs, owner, evidence, history?
- Nếu đổi scanner, canonical finding IDs còn dùng được không?
- Có thể **rebuild báo cáo từ raw artifacts** mà không phụ thuộc dashboard vendor không?

Một hệ thống có **raw artifacts, normalized schema và stable references** thường dễ chuyển đổi hơn hệ thống chỉ có screenshot/dashboard không xuất được dữ liệu.

## 16. Metrics để đánh giá tích hợp sau khi triển khai

### 16.1. Operational health

| Metric | Đơn vị | Vì sao cần |
| --- | --- | --- |
| Scan execution success | Completed runs / required scheduled runs | Công cụ có vận hành ổn không? |
| Valid coverage rate | Required scope completed / planned scope | Có thực kiểm tra phần cần kiểm? |
| Report ingestion success | Valid reports ingested / valid reports emitted | Parser/API có mất kết quả không? |
| Tracker sync lag | Thời gian run → ticket update | Feedback tới owner |
| Duplicate creation rate | New duplicate tickets / create attempts đã audit | Chất lượng fingerprint/idempotency |
| Retry amplification | API calls per successful assessment | Resilience hay gây quota/DoS? |
| P95 scan duration | Phút | CI developer feedback |
| Tool outage MTTR | Thời gian khôi phục scanner | Nợ vận hành |
| Evidence retention compliance | Đúng policy / evaluated artifacts | Bảo mật và audit |

**Execution success rate không phải tỷ lệ ứng dụng an toàn**. Một công cụ có 100% uptime vẫn có thể bỏ sót BOLA do không có authorized roles/fixtures.

### 16.2. Detection/triage health

| Metric | Diễn giải đúng |
| --- | --- |
| TP, FP, needs investigation | Chỉ trên những alerts có bằng chứng triage |
| Precision trên bộ fixtures có nhãn | `TP / (TP+FP)`, nêu mẫu và rule version |
| Recall trên bộ fixtures có nhãn | `TP / (TP+FN)`, không suy toàn hệ thống |
| Time to triage | Alert age trước quyết định kỹ thuật |
| Time to fix verified | Từ confirmed đến retest đúng artifact |
| Risk exception age | Accepted risks sắp/hết hạn |
| Coverage gap age | Thời gian phần chưa quét vẫn tồn tại |

Ví dụ trong một kỳ có 120 alerts, trong đó 50 TP, 40 FP và 30 chưa triage; chỉ có thể báo **40/(50+40) ≈ 44,4% là FP trong 90 alerts đã phân loại**, không tự gọi “false positive rate 33,3% của mọi engine” khi 30 trường hợp chưa rõ và không có ground truth của missed cases.

### 16.3. Metric cho tác động tích hợp

Đo:

- Bao lâu từ một finding mới đến khi owner nhận ticket?
- Bao nhiêu tickets có đầy đủ commit, location và evidence?
- Bao nhiêu tickets được tự đóng vì scan mất scope? **Mục tiêu phải bằng 0**.
- Bao nhiêu accepted risks không có owner/expiry? Theo policy nên được xử lý.
- Bao nhiêu PR chứa fix nhưng finding chưa retest ở build/deployment?
- Có bao nhiêu runner failure xảy ra trước khi scan bắt đầu?
- Bao nhiêu alert xuất hiện vì thay rule/version, không phải code regression?

Không khuyến khích giảm số issues bằng cách **suppress tất cả findings**. “Ít tickets” không chứng minh integration tốt nếu findings không được tạo hoặc mất dữ liệu.

### 16.4. Coverage không cộng các đơn vị khác nhau

Giả sử:

| Scanner/assessment | Planned units | Valid units | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Semgrep | 5 source modules | 5 | 100% |
| CodeQL | 5 Java modules | 4 | 80% |
| ZAP | 20 authorized testcases | 14 | 70% |
| Image scanner | 3 deployed digests | 2 | 66,7% |

Không được cộng 5+5+20+3 làm một mẫu chung để nói “scanner coverage 80%”, vì module, testcase và digest **khác đơn vị**. Báo coverage từng tầng và **critical missing cases**; một endpoint thanh toán ngoài scope có thể quan trọng hơn nhiều trang public đã quét.

### 16.5. Một report tóm tắt đúng

~~~yaml
security_assurance_summary:
  source_commit: "abc1234"
  deployment: "authorized-staging-R8"
  sast:
    semgrep: "COMPLETE_WITH_TWO_ALERTS"
    codeql: "PARTIAL_ONE_MODULE_NOT_EXTRACTED"
  dast:
    zap: "PARTIAL_14_OF_20_VALID_CASES"
  findings:
    confirmed_open: 1
    false_positives_reviewed: 1
    needs_investigation: 0
  operational:
    issue_sync: "COMPLETED"
    sarif_upload: "COMPLETED"
  release:
    decision: "BLOCK_OR_REVIEW_BY_APPROVED_POLICY"
    reasons:
      - "one confirmed vulnerability"
      - "CodeQL and DAST coverage gaps"
~~~

Đây là minh họa báo cáo; nó thể hiện **kết quả bảo mật, độ bao phủ và tình trạng tích hợp** cùng lúc, không làm mất thông tin khi một phần pipeline hoàn thành tốt.

## 17. Case study: chọn công cụ cho nhóm Java/Spring và tích hợp vào Jira

### 17.1. Bối cảnh giả định

Một đội `commerce-platform` có 12 Java/Spring modules, SPA TypeScript và REST APIs OAuth/OIDC. Nhóm dùng GitHub Actions cho PR, staging Kubernetes cho DAST, code scanning UI cho SAST và Jira để quản lý khắc phục. Chính sách yêu cầu giữ bí mật source/PII, gắn findings với đúng build và **không đổi scanner failure thành zero findings**.

Đội cân nhắc **SAST Semgrep/CodeQL** cho source và **DAST ZAP** cho hành vi API đang chạy. Đây là **portfolio bổ sung theo threat model**, không phải so ZAP thay thế CodeQL trực tiếp.

### 17.2. Tám yêu cầu bắt buộc

~~~text
M1: Approved source and report data-handling policy.
M2: SAST scans correct Java/module inventory.
M3: Code scanning results link correct commit/file/line.
M4: Authenticated DAST A/A and B/B baselines valid.
M5: Canonical findings can sync and reopen Jira issues.
M6: Tool failure, missing coverage and findings are distinct.
M7: Risk acceptance requires approver, scope and expiry.
M8: Evidence maps commit -> build -> deployment -> test.
~~~

Mỗi yêu cầu phải được **kiểm chứng bằng PoC hoặc ghi UNKNOWN**. Một slide của vendor giới thiệu “GitHub/Jira integration” không phải bằng chứng cho M5/M6/M7.

### 17.3. Kết quả PoC vòng đầu

| Kiểm tra | Quan sát giả định | Đánh giá |
| --- | --- | --- |
| Semgrep positive SQL fixture | Rule match đúng path | Detection PASS |
| Semgrep negative parameter binding | Một rule tự viết còn FP | Rule tune needed |
| CodeQL extraction | 11/12 Java modules | Coverage PARTIAL |
| CodeQL SARIF upload | File/line đúng commit | SARIF fidelity PASS |
| ZAP public baseline | Quan sát security headers | Public test valid |
| ZAP authenticated API | Session hết hạn, chỉ thấy login HTML | AUTH_BASELINE_FAILED |
| Jira first create | Một issue tạo thành công | Basic integration PASS |
| Jira retry sau timeout | Tạo hai duplicate issues | Idempotency FAIL |
| CI gate | `continue-on-error` che CodeQL failure | Gate FAIL |

Kết luận: **PoC chưa đạt các MUST**, dù có một số tích hợp hoạt động. Phải **sửa các lỗ hổng quy trình** trước khi đánh giá giải pháp sẵn sàng triển khai.

### 17.4. Kế hoạch sửa PoC

**Semgrep:** thêm positive/negative rule fixtures, review source–sink/guard, chỉnh heuristic gây FP; không tắt toàn ruleset.

**CodeQL:** build owner sửa extraction, kiểm chứng 12/12 modules, lưu database/query pack identity và retest SARIF trên cùng source revision.

**ZAP:** test owner sửa auth/session/CSRF/fixtures với account A/B giả, kiểm chứng handler reached và business assertions; không bypass production WAF.

**Jira sync:** xây canonical finding ledger, idempotent upsert và recovery khi API timeout, kiểm tra concurrency, reopen và status field ownership.

**CI:** bổ sung aggregator bắt buộc kiểm tra original outcomes, raw artifacts, execution/coverage và findings; không dùng `results: []` khi report thiếu.

### 17.5. Kết quả PoC vòng hai phải chứng minh

| Thành phần | Điều kiện nghiệm thu |
| --- | --- |
| Semgrep | Positive match, negative safe fixture đúng expectation |
| CodeQL | Full module extraction và SARIF upload đúng file/line |
| ZAP | A→A/B→B valid, cross-user negative tests có verdict |
| Jira | Hai runs cùng finding → một canonical issue |
| Issue lifecycle | Fix verified, reopen và risk acceptance giữ nghĩa |
| CI gate | Tool crash/report missing/auth invalid đều không pass |
| Security | Token scopes, source/PII handling, audit phù hợp |
| Provenance | Artifact/commit/digest/deployment/test run khớp |

Nếu đạt nhưng adapter có nợ bảo trì, lựa chọn có thể là **CONDITIONAL_SELECT** với owner, ngân sách, SLA và review date, không tự động “hoàn toàn tốt”.

### 17.6. Báo cáo quyết định mẫu

~~~yaml
# Không phải kết luận thật về bất kỳ công cụ hay tổ chức nào.
tool_selection:
  context: "commerce-platform synthetic PoC"
  decision: "CONDITIONAL_SELECT"
  architecture:
    sast: ["Semgrep", "CodeQL"]
    dast: ["ZAP"]
    reports: "SARIF for code views; typed JSON for evidence"
    issue_tracking: "Jira via reviewed idempotent adapter"
    audit_storage: "restricted artifact store"
  acceptance_conditions:
    - "all required modules evaluated"
    - "authenticated test baselines valid"
    - "failure and missing artifact gates tested"
    - "dedup and reopen workflow verified"
    - "data governance approved"
  remaining_questions:
    - "p95 latency on peak runner demand"
    - "yearly adapter maintenance cost"
  accountable_owners:
    - "AppSec"
    - "CI/platform"
    - "application teams"
    - "risk owner"
~~~

**Bài học:** chọn công cụ là chọn **một hệ thống kiểm soát và vận hành**, không phải chỉ chọn engine tìm alert.

## 18. Bài tập tình huống và đáp án gợi ý

Mỗi tình huống sử dụng **công cụ, tài sản và dữ liệu giả định**. Hãy tự xác định **capability đã được chứng minh, bằng chứng còn thiếu, loại rủi ro tích hợp và bước xử lý tiếp theo**, rồi đối chiếu đáp án gợi ý.

### Bài tập A — “Có API” nhưng không thể trigger remote scan

Một nhà cung cấp quảng cáo API, nhưng PoC chỉ đọc danh sách findings; tạo scan bắt buộc dùng CLI trong CI.

**Gợi ý:** không coi API đạt yêu cầu `remote scan orchestration`. Nếu **CLI trigger + CI status + report API** đáp ứng đầy đủ use case, giải pháp vẫn có thể đạt, nhưng ghi rõ workflow và chi phí vận hành. “Có API” là tiêu chí quá rộng.

### Bài tập B — SARIF parse được nhưng file path sai

Tool xuất SARIF hợp lệ, song path là `/tmp/ci/src/...` và người dùng không mở được source ở code scanning UI.

**Gợi ý:** format PASS nhưng **location fidelity FAIL**. Cần chuẩn hóa repo root, artifact URIs và commit identity, kiểm tra vị trí khi mở trong consumer. Không gọi integration PASS chỉ vì JSON parse được.

### Bài tập C — ZAP JSON giàu thông tin, SARIF projection thiếu method

Finding trên `POST /api/orders/{id}/approve` được converter thành một SARIF location chỉ chứa `/api/orders/{id}`, không có method/role/parameter.

**Gợi ý:** **semantic loss** có thể làm sai vulnerability identity và dedup. Giữ ZAP raw JSON và typed HTTP location/sidecar, SARIF chỉ là view phụ nếu consumer hỗ trợ. Không tạo source line giả.

### Bài tập D — CodeQL SARIF không alerts nhưng thiếu module

Database Java chỉ extract 4/5 modules. SARIF có `results: []` và upload thành công.

**Gợi ý:** upload/analysis có thể thành công trên **phần đã extract**, nhưng `COVERAGE_PARTIAL`. Không nói module còn thiếu an toàn; sửa build/extraction và cập nhật gate.

### Bài tập E — Semgrep ruleset không tải được

Scanner thiếu network, script `|| true` nên CI xanh và report không có alerts.

**Gợi ý:** `RULESET_LOAD_FAILED`, không phải `NO_FINDINGS`. Cần giữ original exit code, log, rulepack identity, bắt buộc aggregator xác minh config và scope, sau đó retry hữu hạn hoặc waiver được phê duyệt.

### Bài tập F — Jira tạo duplicate sau timeout

Bot gọi API tạo issue; Jira đã tạo nhưng client timeout. Retry tạo issue thứ hai.

**Gợi ý:** adapter thiếu idempotency/reconciliation. Lưu canonical finding ID, external reference và logic upsert/concurrency; test timeout sau server commit, không chỉ HTTP 200 thông thường.

### Bài tập G — Không thấy alert nên tự đóng BOLA ticket

Một finding BOLA từng confirmed. Lần ZAP sau mất login, không scan được API nhưng bot đóng ticket vì finding vắng mặt.

**Gợi ý:** không có evidence fix. Đây là **assessment invalid + issue workflow defect**. Chỉ đóng `FIXED_VERIFIED` với positive/negative controls trên đúng deployment/artifact; giữ ticket open khi DAST fail.

### Bài tập H — Token sync có quyền admin organization

PoC tạo thành công issue trong một project bằng personal access token có quyền quản trị toàn tổ chức.

**Gợi ý:** basic API functionality PASS nhưng **least-privilege MUST FAIL**. Giảm permissions, tách privileged sync khỏi untrusted PR job, review rotation/secrets; không dùng sự tiện lợi để bỏ qua risk.

### Bài tập I — Semgrep heuristic FP nhưng code path khác vẫn nguy hiểm

Rule tìm mọi `findById`. Một path có object access policy đúng, trong khi một path khác trả entity trực tiếp.

**Gợi ý:** path đầu có thể là FP của heuristic sau review, path sau có thể là TP nếu không có guard khác. Suppress **đúng finding**, giữ positive fixture; không disable toàn rule.

### Bài tập J — CodeQL và ZAP tìm cùng root cause

CodeQL báo query thiếu object guard, ZAP dùng fixture thấy B đọc dữ liệu A. Hai tool tạo hai tickets.

**Gợi ý:** giữ raw observations và evidence của mỗi tool; sau triage, có thể gắn vào **một canonical finding/root cause** và issue chính. Không gộp mọi alert giống title nếu chưa chắc cùng path/vulnerability.

### Bài tập K — Thêm comment làm fingerprint thay

Finding dịch từ line 42 sang 46 sau khi thêm comment; connector tạo ticket thứ hai dù code lỗi không đổi.

**Gợi ý:** fingerprint chỉ dựa line yếu. Dùng semantic path/symbol/source–sink/vendor fingerprint hợp lệ, xử lý move/rename; test cả tình huống **hai lỗi khác nhau không bị gộp**.

### Bài tập L — ZAP test A/B vô tình dùng chung session

Hai tab browser có chung cookie jar; request “B→A” thật ra vẫn mang credential A và nhận dữ liệu A.

**Gợi ý:** `TEST_SETUP_INVALID`, không phải BOLA confirmed hoặc permission PASS. Cần hai context/session độc lập, verify principal thực, positive A→A/B→B trước khi negative cases.

### Bài tập M — Webhook completed, report chưa sẵn sàng

Webhook `scan.completed` đã tới nhưng report API trả 404 vài giây.

**Gợi ý:** kiểm tra hợp đồng consistency, retry có hạn và backoff, đối chiếu scan ID/run ID. Không hiểu report chưa sẵn sàng là findings rỗng; webhook chỉ kích hoạt bước **report validation**.

### Bài tập N — Tracker token hết hạn

Semgrep/CodeQL chạy đúng, nhưng Jira sync bị 401 hai ngày làm backlog 300 issues.

**Gợi ý:** scan findings có thể vẫn hợp lệ; đây là **INGESTION/SYNC_FAILURE**. Rotate token đúng quyền, replay backlog idempotent, đo sync lag và báo owner; không gắn scanner failed hoặc xóa findings.

### Bài tập O — PR không chạy DAST theo lịch

Policy chỉ chạy ZAP khi staging deploy. Pull request chỉ chạy SAST nhưng UI gắn `DAST_PASS` vì không có report.

**Gợi ý:** `DAST_NOT_SCHEDULED_ON_PR`, không phải PASS. Release stage phải liên kết DAST bắt buộc với **đúng staging deployment**; không báo coverage chưa thực hiện.

### Bài tập P — Scanner uptime 100%, test BOLA vẫn fail

Semgrep chạy mỗi PR và 0 alerts, nhưng integration test B→A xác nhận lộ đơn cross-tenant do custom helper không được model.

**Gợi ý:** execution reliability tốt, **detection model/coverage không đủ** cho BOLA. Bổ sung custom rule/query fixtures, server-side authorization tests và DAST case khi được phép; không biến uptime thành precision.

### Bài tập Q — Exception hết hạn nhưng ticket vẫn “Accepted”

Risk owner từng chấp nhận một CVE trong restricted staging đến ngày đã qua; Jira status vẫn “accepted”, gate cho release.

**Gợi ý:** cần kiểm tra **authoritative exception scope, owner, expiry, controls và approval**, không dựa vào status string không có thời hạn. Hết hạn cần reassessment/renewal hợp lệ; kỹ thuật vulnerability vẫn là confirmed.

### Bài tập R — Connector tạo issue nhưng không hỗ trợ reopen

Một lỗi đã fixed verified, sau đó code bị revert và scanner thấy lại. Connector chỉ tạo issue mới hoặc bỏ qua.

**Gợi ý:** lifecycle integration chưa đạt. Cần tracker API adapter để reopen/link finding hoặc đánh **CONDITIONAL/FAIL** nếu việc reopen là MUST. “Có connector Jira” không chứng minh hỗ trợ workflow đầy đủ.

### Bài tập S — Rule pack đổi làm giảm alerts

Hôm qua CodeQL/semgrep reports có 20 alerts, hôm nay chỉ 3; code không đổi nhưng query pack đã nâng.

**Gợi ý:** điều tra **rule/model drift, changed scope, suppressions, query selections**. Không ghi “sửa 17 vulnerabilities” khi chưa có fix/retest. Dùng pinned versions và positive fixtures để đánh giá regression của detection.

### Bài tập T — So performance không công bằng

Team so Semgrep scan changed-files mất 2 phút với CodeQL full-repo mất 20 phút và nói Semgrep nhanh gấp 10.

**Gợi ý:** hai workload khác nhau, không thể kết luận tổng quát. So theo **cùng scope/use case/runner** hoặc báo latency riêng cho PR diff và full scan; cân nhắc chất lượng detection và chi phí vận hành.

### Bài tập U — Tracker chứa nguyên ZAP Authorization header

Connector đính request/response thô vào issue mà toàn bộ developers trong tổ chức đọc được.

**Gợi ý:** **security/privacy blocker**. Dừng phát tán, revoke/rotate nếu credential có nguy cơ lộ, redaction và restricted evidence refs. Một integration tạo thêm secret leak không đạt yêu cầu dù dedup tốt.

### Bài tập V — SaaS vi phạm data residency MUST

Ứng viên đạt 4,8/5 điểm tích hợp nhưng cần gửi source/HTTP response tới vùng dữ liệu mà policy của tổ chức không cho phép.

**Gợi ý:** **MUST FAIL**; weighted score không thể bù. Xem on-prem/self-hosted mode có thực sự hỗ trợ hay không, hoặc loại ứng viên nếu không có giải pháp được phê duyệt.

### Bài tập W — Scanner outage waiver được dùng che SQL injection

CodeQL không extract được Java module, được duyệt waiver thiếu coverage. Semgrep đồng thời tìm SQL injection confirmed trên module khác.

**Gợi ý:** waiver coverage **không chấp nhận lỗ hổng confirmed**. Gate phải giữ **hai lý do**: CodeQL incomplete và SQLi open; xử lý phê duyệt khác nhau theo policy.

### Bài tập X — Report cũ trong workspace cache

Scanner job mới fail, collector nhặt `results.sarif` từ workspace cache của build tuần trước và báo zero findings cho release mới.

**Gợi ý:** `PROVENANCE_MISMATCH/STALE_RESULT`; tách workspace/artifacts từng run, dùng immutable refs/hash/commit, kiểm tra freshness. Không dùng report cũ làm chứng cứ release mới an toàn.

### Bài tập Y — Sync thay đổi priority mà không giữ severity gốc

ZAP risk `Low` được một mapping policy đổi thành priority `P2`, nhưng tracker chỉ còn P2, không biết confidence/risk ban đầu.

**Gợi ý:** lưu **original scanner risk, confidence, mapping version và business priority** thành trường riêng. Priority là quyết định xử lý, không thay detector signal. Mapping phải được audit và kiểm thử với severity categories.

### Bài tập Z — API phân trang findings bị dừng ở trang đầu

Một API trả 10 trang findings, adapter chỉ lấy trang 1 và báo 100 findings “tổng” trong khi còn 900 bản ghi.

**Gợi ý:** `INGESTION_PARTIAL` và dữ liệu không hoàn chỉnh. Cần cursor/hasNext/total theo API contract, retry khi 429, snapshot consistency và reconciliation. Không coi bộ đếm lấy được là inventory đầy đủ.

## 19. Checklist đánh giá công cụ trước quyết định

### 19.1. Nhu cầu, phạm vi và quyền

- [ ] Xác định rõ threat model, công nghệ, modules, giao thức, tài sản và owner.
- [ ] Tách vai trò **SAST** với **DAST**; không chấm công cụ khác lớp như giải pháp hoán đổi.
- [ ] Có danh sách **MUST/SHOULD/NICE** và tiêu chí loại ứng viên.
- [ ] Có ROE cho staging/DAST, accounts/fixtures, request budget và cleanup.
- [ ] Có ràng buộc về source/PII/secret data handling, residency và retention.
- [ ] Có chủ sở hữu PoC, integration và security governance.
- [ ] Phiên bản, license/plan và phạm vi quyền của tool được ghi.

### 19.2. CI/CD

- [ ] Công cụ hoạt động trên runner/OS/network và quyền thực tế của tổ chức.
- [ ] Scanner/rule/query versions được pin hoặc ghi lại để reproduce.
- [ ] Đã kiểm tra build/extraction/file discovery và skipped-module behavior.
- [ ] Output tồn tại, parse được, có diagnostics và run metadata.
- [ ] Exit-code semantics đã test cho findings, crash và success theo version.
- [ ] Scanner failures không được đổi thành `0 findings` hay `PASS`.
- [ ] `continue-on-error` có bước gate downstream bắt buộc nếu sử dụng.
- [ ] Các jobs skipped, cancelled và timeout được phân loại rõ.
- [ ] Có benchmark median/p95, RAM/disk, retries, cost và owner vận hành.
- [ ] Có liên kết **source commit → artifact/digest → deployment → scan**.

### 19.3. API và automation

- [ ] Xác định rõ API là native remote orchestration hay chỉ retrieval.
- [ ] Trigger/poll/cancel (nếu cần) và result APIs được test theo contract.
- [ ] Có authentication/token scope tối thiểu, rotation và expiry.
- [ ] Có pagination/cursor/rate-limit/backoff và không mất trang kết quả.
- [ ] Retry không tạo hai scans/tickets ngoài ý muốn.
- [ ] Webhook nguồn được xác thực, event idempotency và replay được kiểm soát.
- [ ] API lỗi 401/403/429/5xx được gắn loại vận hành đúng.
- [ ] Event `completed` chỉ kích hoạt **tải và validate report**, không tự cho PASS.
- [ ] Có data-export/migration path khi vendor đổi version hoặc plan.

### 19.4. SARIF và định dạng báo cáo

- [ ] Có file output máy đọc được hoặc adapter có owner, tests và version pinning.
- [ ] SARIF schema/version đúng yêu cầu consumer nếu có dùng.
- [ ] Rule IDs, file/line/source URI, message, severity còn chính xác.
- [ ] Multi-runs/locations/related locations/fingerprints được xử lý theo contract.
- [ ] Report có original tool/ruleset/query metadata và target revision.
- [ ] DAST HTTP method/parameter/role/auth context không bị mất khi normalize.
- [ ] Không tự tạo source line giả cho URL-only findings.
- [ ] Empty `results[]` đi cùng execution/coverage evidence, không tự chứng nhận an toàn.
- [ ] Truncated/malformed/missing reports thành `REPORT_INVALID/MISSING`.
- [ ] Raw reports và sidecar được lưu có phân quyền/retention/redaction.

### 19.5. Tracker/triage lifecycle

- [ ] Có canonical finding ID độc lập với run ID và tracker issue ID.
- [ ] Duplicate tests với same finding qua nhiều runs PASS.
- [ ] Rename/move/line shift không tạo duplicate vô lý.
- [ ] Hai lỗi khác nhau cùng rule/path không bị gộp thiếu căn cứ.
- [ ] Tạo/update/assign/comment/reopen/close có audit và trạng thái phù hợp.
- [ ] Không tự đóng finding vì scan không chạy hoặc thiếu coverage.
- [ ] Technical TP/FP/unknown khác remediation và risk disposition.
- [ ] Risk acceptance cần risk owner, approval, scope và expiry.
- [ ] Sync API timeout/retry và concurrency không tạo duplicate storms.
- [ ] Có reconciliation, dead-letter/backlog và operational owner.
- [ ] Evidence links không rò secrets hoặc dữ liệu ngoài quyền.

### 19.6. Quyết định chọn và vận hành tiếp

- [ ] Đã làm PoC trên positive/negative/failure fixtures và authorized DAST cases.
- [ ] Đã ghi observed behavior/evidence, không chỉ quảng cáo hoặc demo.
- [ ] MUST blockers được xử lý hoặc nêu rõ trong quyết định.
- [ ] Các tiêu chí có điểm được chấm với **trọng số và bằng chứng**.
- [ ] Có sensitivity analysis và TCO; không chỉ license cost.
- [ ] Có security/privacy review và quyền phê duyệt mua/tích hợp.
- [ ] Có người bảo trì parser/API schema/connector khi nâng version.
- [ ] Có kế hoạch metrics, migration, rollback và vendor exit.
- [ ] Báo cáo chốt nêu **SELECT / CONDITIONAL / REJECT / MORE_POC_NEEDED** cùng lý do.

## 20. Nguồn tham khảo và giới hạn áp dụng

Các tài liệu chính thức sau hữu ích để **kiểm tra chi tiết API, exit codes, SARIF compatibility, plan/license và hành vi phiên bản cụ thể**. Nội dung bài dùng mô hình phương pháp; các lệnh và cấu hình là ví dụ để hiểu quy trình, **không phải chứng nhận đã chạy**:

1. [Semgrep — Documentation](https://semgrep.dev/docs/) — các chế độ CLI, rules, finding management và integration.
2. [Semgrep — CLI Reference](https://semgrep.dev/docs/cli-reference) — cờ CLI, định dạng báo cáo và cách chạy theo phiên bản.
3. [CodeQL — Documentation](https://codeql.github.com/docs/) — query packs, extraction/database, query testing.
4. [GitHub — CodeQL CLI manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — lệnh và output CodeQL CLI.
5. [GitHub — Code Scanning](https://docs.github.com/en/code-security/code-scanning) — code scanning alerts, integrations và SARIF upload.
6. [OASIS SARIF 2.1.0 specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — schema, runs/results, locations, fingerprints.
7. [ZAP — Documentation](https://www.zaproxy.org/docs/) — DAST scanning, authentication, reports và API.
8. [ZAP — Docker/packaged scans](https://www.zaproxy.org/docs/docker/) — scripts chạy trong CI và các giới hạn.
9. [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — required jobs, permissions, steps, conditional execution.
10. [GitLab CI/CD — Documentation](https://docs.gitlab.com/ci/) — pipelines, artifacts, rules và API.
11. [Jenkins — Pipeline documentation](https://www.jenkins.io/doc/book/pipeline/) — stages, agents, artifacts và kết quả chạy.
12. [GitHub REST API — Issues](https://docs.github.com/en/rest/issues) — create/update/close/reopen và permissions của tracker.
13. [GitLab REST API — Issues](https://docs.gitlab.com/api/issues/) — project/group issue workflows.
14. [Atlassian Jira Cloud REST API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/intro/) — issue fields, transitions và API authentication.
15. [DefectDojo — Documentation](https://docs.defectdojo.com/) — nền tảng quản lý findings, parser imports và integration.
16. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử behavior/baseline và đánh giá thủ công.
17. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — nguồn yêu cầu kiểm soát để xác minh thay vì chỉ tin scanner alert.
18. [NIST SSDF (SP 800-218)](https://csrc.nist.gov/pubs/sp/800/218/final) — quy trình xây dựng phần mềm an toàn và quản trị bằng chứng.

**Lưu ý:** Tài liệu, API scopes, flags, workflow semantics, SARIF import requirements và tính năng theo license có thể thay đổi. Khi đánh giá thật, lưu **ngày/phiên bản tài liệu và kết quả PoC**; không tự giả định một tính năng được hỗ trợ đồng nhất ở mọi mode/cloud/on-prem của sản phẩm.

## Ghi nhớ

**Đánh giá khả năng tích hợp CI, API, SARIF và hệ thống quản lý lỗi là đánh giá cả vòng đời tín hiệu bảo mật, không chỉ kiểm tra một connector có tồn tại.** Với **Semgrep/CodeQL**, cần xác minh source/rules/query packs, extraction/coverage, file/line, exit semantics và SARIF; với **ZAP**, cần xác minh target đang chạy, auth/session/fixtures, HTTP evidence và phạm vi DAST hợp lệ. **CI phải phân biệt tool execution, coverage, raw alerts, TP/FP, risk acceptance và release decision**; API phải có permissions, pagination, retries, idempotency, webhook validation; SARIF phải được dùng đúng khả năng, không biến kết quả URL/HTTP thành source location giả; tracker phải có **canonical identity, dedup, review, owner, retest và reopen**. Hãy chọn giải pháp bằng **MUST criteria, PoC positive/negative/failure, weighted scoring có bằng chứng và TCO**, bảo vệ secrets/PII, giữ raw artifacts và provenance. **Một pipeline xanh, một file SARIF hợp lệ hoặc một ticket đã đóng đều không tự chứng minh ứng dụng đã an toàn.**
