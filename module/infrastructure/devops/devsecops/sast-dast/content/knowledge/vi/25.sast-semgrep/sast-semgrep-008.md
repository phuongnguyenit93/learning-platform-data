# Tích hợp phản hồi pull request và xuất báo cáo khi được hỗ trợ

## Mục tiêu và phạm vi bài học

Một lần chạy **Semgrep** trên terminal giúp phát hiện đoạn mã có khả năng không an toàn, nhưng chưa đủ để biến SAST thành thói quen của đội phát triển. Khi có pull request (PR), người viết code cần biết **cảnh báo nào liên quan thay đổi**, **rule nào phát hiện**, **vị trí nào cần xem**, **cách xác minh cảnh báo sai**, **cách sửa** và **vì sao pipeline cho qua hoặc chặn**. Nhóm AppSec cần thêm **báo cáo có thể xử lý bằng máy** để theo dõi, triage, so sánh và chứng minh những phần đã được kiểm tra.

Bài này thuộc chương **SAST với Semgrep** của module **DEVSECOPS_SAST_DAST**. Phạm vi module là hiểu sự khác nhau giữa **SAST** và **DAST**, tìm/xác minh lỗ hổng trong mã nguồn và ứng dụng chạy thật, kiểm soát cảnh báo sai và tích hợp kiểm thử vào **CI/CD** với các công cụ như **Semgrep, CodeQL và ZAP**. Trọng tâm của bài là **Semgrep khi một thay đổi mã nguồn được gửi để review** và **xuất báo cáo khi công cụ, phiên bản, chế độ vận hành và nền tảng đích hỗ trợ**.

Kết thúc bài, người học có thể:

1. Mô tả đường đi của một finding từ **rule Semgrep → file/dòng → PR feedback → triage → sửa mã → scan xác minh**.
2. Phân biệt **Semgrep local CLI**, lệnh `semgrep scan`, workflow `semgrep ci` và các **tích hợp nền tảng/PR**; không mặc định mọi chức năng có ở mọi plan hoặc version.
3. Thiết kế PR checks có **quyền truy cập tối thiểu**, runner phù hợp, rule/config cố định, log được redacted và artifact được lưu an toàn.
4. Lựa chọn và kiểm thử kênh phản hồi: **CI job log**, **PR comment**, **review annotation**, **code-scanning alerts**, hoặc **dashboard Semgrep** khi thực sự có hỗ trợ.
5. Xuất, đọc và kiểm tra **JSON**, **SARIF** và những định dạng báo cáo khác **nếu phiên bản/chế độ đã chọn có hỗ trợ**; nhận diện sai khác giữa format, schema và consumer.
6. Phân biệt **scanner thực thi thành công**, **phạm vi phân tích hợp lệ**, **phát hiện thô**, **TP/FP** và **quyết định quality gate**.
7. Thực hành triage, xử lý duplicate/suppression, đo coverage, đánh giá hiệu năng và lỗi thường gặp khi tích hợp pull request.

> **Giới hạn thực hành:** Chỉ chạy trên source/repository thuộc quyền và CI/test environment được phép. Các tên repository, commit, credentials, quy tắc, file, URLs và workflows trong bài đều là ví dụ giả định. Chúng **không chứng minh** một Semgrep App/plan hoặc bản CLI bất kỳ đang hỗ trợ một tính năng. Trước khi triển khai, phải đối chiếu **tài liệu của version/plan đang dùng**, thử trên repository fixture và xem xét rủi ro lộ source/secret trong PR comment hoặc artifact.

## 1. Phản hồi bảo mật trong PR cần trả lời điều gì?

### 1.1. Trải nghiệm tốt không chỉ là “PR đỏ”

Một developer mở PR sửa API có thể nhận:

~~~text
Pull request: #142 — Refactor OrderQuery
CI security check: ACTION_REQUIRED
Semgrep execution: COMPLETED
Changed-file coverage: 3/3 target files evaluated
New candidate findings: 1
Rule: java.sql.unparameterized-query
Location: src/main/java/example/OrderQuery.java:42
Verdict: NEEDS_REVIEW
Suggested next step: inspect data flow and parameterize SQL
Evidence: restricted scan artifact, commit abc1234
~~~

Đây là **phản hồi ví dụ do pipeline/adapter có thể tạo**, không phải giao diện mặc định của Semgrep. Nó tốt hơn câu `Security scan failed` vì tách **kết quả công cụ**, **phạm vi**, **vị trí** và **hành động xử lý**.

Không phải mọi finding mới đều là lỗ hổng thật. Một pattern Semgrep match có thể đúng cú pháp nhưng có guard ở service khác hoặc dữ liệu không do user kiểm soát; cần xác minh bằng source review, tests hoặc thêm DAST theo use case.

### 1.2. Bốn nhóm người đọc PR feedback

| Người dùng | Cần biết | Nên thấy ở đâu |
| --- | --- | --- |
| **Author** | File/dòng, rule, cách tái hiện, remediation hint, mức ưu tiên | PR check/annotation/portal được phép |
| **Reviewer** | Tác động thay đổi, đã xác minh hay chỉ candidate, FP rationale | PR discussion và report |
| **AppSec** | Rule/engine/version, evidence, lịch sử TP/FP, coverage/exclusions | Scanner platform hoặc internal triage |
| **Release owner** | Tool đã chạy đúng chưa, findings vượt policy không, ngoại lệ có hợp lệ không | Required security gate summary |

Đừng đẩy toàn bộ request/response, secrets hoặc source nhạy cảm vào **comment PR có quyền xem rộng**. Có thể công bố summary và **restricted evidence reference**.

### 1.3. Ba cách hiểu “phản hồi PR”

| Cách phản hồi | Có thể cung cấp | Không đồng nghĩa |
| --- | --- | --- |
| **CI status/check** | Pass/fail/required review, link job | Inline comment trên dòng code |
| **PR comment hoặc annotation** | Vị trí và thông điệp ở diff | Finding được triage TP/FP |
| **Code scanning UI hoặc Semgrep platform** | Alert list, history, workflow, filters | Đã bao phủ mọi business flow |

Một repository chỉ có thể hiển thị **CI check status** mà vẫn đáp ứng yêu cầu phản hồi tối thiểu. **Inline comments, annotations, SARIF upload và cloud dashboard** là những khả năng riêng cần kiểm chứng qua **version, permissions, subscription và integration setup**.

### 1.4. “Không có cảnh báo mới” không đồng nghĩa toàn bộ hệ thống an toàn

Hai phạm vi rất khác nhau:

- **PR/diff-oriented:** tập trung tìm những issues liên quan mã mới hoặc phần thay đổi, hữu ích cho feedback nhanh và tránh chặn mọi PR bởi legacy debt.
- **Full-repository:** xem các issues trên phạm vi source đầy đủ theo ruleset được áp dụng.

Khi baseline bị sai, branch được so sánh không đúng, generated code hoặc một module bị ignore, một kết quả `0 new findings` **không chứng minh zero vulnerabilities**. Chính sách nên dùng câu **“không phát hiện cảnh báo mới trong phạm vi và ruleset đã đánh giá”**.

## 2. Hiểu đúng các chế độ Semgrep trước khi tích hợp

### 2.1. `semgrep scan`: CLI phù hợp local và automation tự quản

`semgrep scan` thường được dùng để quét mã theo config/rule được chọn và xuất output qua CLI. Một nhóm có thể dùng:

~~~bash
# Chỉ chạy trong repository thử được cấp quyền.
# Kiểm tra lại options trên phiên bản Semgrep CLI đã pin.
semgrep scan --config ./security-rules .
~~~

Ưu điểm: dễ chạy local, tương thích nhiều CI, chủ động kiểm soát ruleset/output. Nhưng tự chạy CLI **không tự tạo inline PR comment**, không tự duy trì triage state trên tracker và **không bảo đảm diff-aware policy** nếu không xây thêm integration.

### 2.2. `semgrep ci`: workflow CI có semantics khác

`semgrep ci` là một chế độ hướng tới automation/CI và có thể tích hợp với hệ sinh thái Semgrep tùy cấu hình, authentication và plan. Trước khi chọn, cần xác minh:

- Liệu cần **Semgrep App/platform token** cho mode cụ thể?
- CI provider, repository và branch/PR metadata được nhận diện ra sao?
- Rule policy lấy từ local config hay platform deployment?
- New findings/baseline/ignore/suppression được xác định theo điều kiện nào?
- Exit code khi có blocking finding khác với **configuration/execution error** ra sao?
- Có output file/format như JSON, SARIF hay chỉ cloud findings trong mode đã chọn?
- PR comments/checks xuất hiện từ **CLI**, **Semgrep App integration** hay **một bot/adapter bên ngoài**?

**Không xem `semgrep scan` và `semgrep ci` như hai bí danh**. Chúng có thể khác về ruleset, metadata, triage handling, exit policy và nhu cầu kết nối mạng, tùy phiên bản/sản phẩm.

### 2.3. Các loại integration

| Mô hình | Ai chạy scan? | Ai đưa feedback? | Điểm phải xác minh |
| --- | --- | --- | --- |
| Local CLI trong CI | Runner chạy `semgrep scan` | CI checks/log hoặc script nội bộ | Files/rules, exit, artifact, permission |
| CI mode có Semgrep platform | Runner và/hoặc dịch vụ theo workflow | Tích hợp sản phẩm khi có hỗ trợ | Token, repo binding, plan, data transfer |
| SARIF → code scanning | Semgrep xuất report qua option hỗ trợ | Host code-scanning UI | SARIF schema, upload permission, path/commit |
| JSON → custom PR bot | Runner + adapter | Bot/Checks API | Inline location, idempotency, escaping, token |
| JSON → AppSec/tracker | Runner + normalizer | Issue tracker/dashboard | Dedup, FP/TP, owner, replay, evidence |

Các mô hình có thể kết hợp, nhưng tránh **hai bot cùng đăng comment cho một finding** hoặc hai status checks chặn release vì những nguyên tắc không đồng nhất.

### 2.4. Pin phiên bản và khả năng thay đổi

Khi chọn mode, ghi:

~~~yaml
# Manifest mô phỏng; không phải config native Semgrep.
semgrep_integration:
  cli_version: "pinned-and-verified"
  scan_mode: "scan"
  ruleset_ref: "security-rules@reviewed-R7"
  engine_features: "features actually enabled"
  ci_provider: "GitHub Actions"
  report_formats_required: ["json", "sarif-if-supported"]
  pr_feedback: "CI checks; SARIF upload if validated"
  app_platform_connection: "not_assumed"
  owner: "security-tooling-team"
~~~

Một yêu cầu **SARIF bắt buộc** phải được test trên **chính bản Semgrep, mode và runner**. Nếu mode đã chọn không hỗ trợ định dạng đó, đừng tạo `.sarif` bằng cách đổi tên JSON; cần **converter được kiểm thử** hoặc đổi kiến trúc.

## 3. Sơ đồ đường đi của finding từ code tới PR

~~~mermaid
flowchart TD
    A["Developer mở/cập nhật PR"] --> B["CI checkout đúng head/base ref"]
    B --> C["Setup Semgrep version + reviewed ruleset"]
    C --> D["Scan source trong authorized runner"]
    D --> E["Thu original exit, errors, JSON/SARIF khi hỗ trợ"]
    E --> F{"Execution/report/scope valid?"}
    F -->|Không| G["SCAN_INVALID / COVERAGE_GAP"]
    F -->|Có| H["Normalize candidates + map commit/file/line"]
    H --> I["Decide new vs existing, TP/FP/unverified"]
    I --> J["CI status / PR annotations / code scanning"]
    I --> K["AppSec tracker and retained evidence"]
    G --> L["Independent quality gate"]
    I --> L
    L --> M["Release policy with explicit reasons"]
    J --> N["Author sửa code + thêm tests"]
    N --> A
~~~

**Điểm quan trọng:** Nếu scanner bị lỗi, pipeline vẫn cần **feedback về lỗi thực thi**; nó không được nói “0 vulnerabilities”. Nếu Semgrep phát finding, cần phân biệt **raw candidate** với TP đã xác minh. Nếu PR được sửa, finding được đánh đã sửa **khi test/re-scan đủ scope và đúng commit**, không chỉ vì comment biến mất.

### 3.1. Những định danh phải đi xuyên qua hệ thống

| Định danh | Ví dụ | Mục đích |
| --- | --- | --- |
| Repository | `org/orders-service` | Đúng source project |
| Pull request number | `142` | Gắn feedback với review |
| Head commit SHA | `abc1234` | File/line và artifact đúng revision |
| Base ref/merge base | `main/merge-base` | Xác định new findings theo policy |
| CI run/attempt ID | `ci-041-attempt-2` | Không nhầm reports của lần chạy trước |
| Semgrep version/mode | `pinned-cli/scan` | Chẩn đoán format/engine |
| Ruleset revision | `security-rules@R7` | Chứng minh rule identity |
| Finding identity | `rule+semantic-location+context` | Dedup/reopen |
| Scanner report reference | `restricted-artifact/041` | Truy ngược evidence |

Một comment trên PR #142 có thể đang nói về commit cũ khi author vừa push thêm thay đổi. Bot cần **đánh dấu/điều chỉnh feedback đã lỗi thời** hoặc gắn rõ commit và scan attempt, không để hai kết quả mâu thuẫn.

### 3.2. Trạng thái tối thiểu cần độc lập

~~~text
job_status:       SUCCESS | FAILURE | CANCELLED | SKIPPED
scan_execution:   COMPLETED | FAILED | TIMED_OUT | UNKNOWN
coverage:         COMPLETE | PARTIAL | NONE | UNKNOWN
detection:        FINDINGS | NO_FINDINGS | NOT_EVALUATED
triage:           CONFIRMED | FALSE_POSITIVE | NEEDS_REVIEW
release_decision: ALLOW | BLOCK | REVIEW_REQUIRED | WAIVER_APPROVED
~~~

Ví dụ `job_status=SUCCESS` nhưng `coverage=PARTIAL` có thể xảy ra nếu config bỏ qua một module quan trọng. Tương tự, một CLI trả non-zero do **chính sách finding** không có nghĩa scanner crash. Không có bảng exit code thống nhất cho mọi phiên bản/mode.

## 4. Chuẩn bị repository và ruleset để phản hồi hữu ích

### 4.1. Xác định trước những lỗ hổng muốn kiểm tra

Đối với Java/Spring và SPA, một bộ thử có thể tập trung:

- Untrusted input đi tới SQL query nối chuỗi (**SQL injection candidate**).
- Nguy cơ command/template/code execution theo source/sink.
- Weak crypto, insecure randomness, hardcoded secrets.
- Path traversal/unsafe file operations, SSRF.
- Unsafe deserialization, unsafe logging hoặc cấu hình security không an toàn.
- Authentication/authorization checks bị thiếu ở một số code patterns **khi rule có mô hình đúng**.
- TypeScript unsafe DOM sinks và user-controlled HTML.

**Semgrep không tự suy mọi policy nghiệp vụ**: đối tượng `ORD-A101` thuộc tenant nào, ai có quyền approve, CSRF/session behavior và WAF có thể cần **unit/integration tests, CodeQL models và ZAP DAST** bổ sung.

### 4.2. Rule identity và message phải dùng được trong review

Một rule Semgrep đơn giản:

~~~yaml
# Ví dụ học tập: heuristic để tìm chỗ cần review, không chứng minh SQLi.
rules:
  - id: java-dynamic-sql-review
    languages: [java]
    severity: WARNING
    message: >-
      Review dynamic SQL concatenation and parameterize untrusted input.
    patterns:
      - pattern: |
          $STMT.executeQuery($SQL + $INPUT)
~~~

Rule này có thể phát hiện một pattern nhất định nhưng **bỏ sót nhiều API/biến thể** và có FP khi `$INPUT` là constant an toàn. Vì vậy trước khi đưa vào blocking gate:

1. Viết **positive fixture** theo API/vulnerability mẫu.
2. Viết **negative fixture** với query parameterization.
3. Thử rule trên codebase đại diện và review FP/FN.
4. Gắn rule ID stable, severity theo policy và message có hành động cụ thể.
5. Phân loại rule nào **review-only**, rule nào **eligible for gating** sau kiểm định.

Đây là **rule minh họa**, không phải Semgrep rule pack production đã được xác nhận.

### 4.3. Một mẫu mã lỗi và bản sửa

~~~java
// Giả định input do client kiểm soát và database API đúng như minh họa.
String sql = "SELECT * FROM orders WHERE customer_id = '" +
    customerId + "'";
ResultSet rs = statement.executeQuery(sql);
~~~

**Khắc phục đúng hướng** khi dùng JDBC:

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        // Process results with appropriate authorization checks.
    }
}
~~~

Prepared statement giảm rủi ro SQL injection trong ví dụ, **không tự đảm bảo user có quyền xem dữ liệu**; repository/service còn phải scope theo verified principal/tenant.

### 4.4. Tránh rule noise phá trải nghiệm developer

Rule có 10.000 findings trên legacy code nhưng mọi PR đều bị chặn có thể khiến developer tắt CI hoặc dùng suppression rộng. Phương án:

- Tách **full inventory** khỏi **new issue policy** theo baseline rõ.
- Chỉ gate những classes/rules đã xác minh có khả năng hành động.
- Giữ issue cũ trong tracker với owner và SLA.
- Review false positives, cập nhật negative fixtures và policy.
- Gắn severity/priority hợp lý, không đánh mọi match là Critical.
- Không xóa findings chỉ để giữ PR xanh.

**Cảnh báo giảm do suppression không đồng nghĩa lỗi đã được sửa.** Mọi suppression/risk acceptance cần lý do, phạm vi, reviewer và điều kiện xem lại.

## 5. Chạy Semgrep có thể tái lập trong CI

### 5.1. Đặc tả một lần quét trước khi chọn YAML của CI

Một manifest là căn cứ đối chiếu:

~~~yaml
# Mô hình dữ liệu nội bộ, không phải .semgrep.yml hoặc CI native.
assessment_contract:
  project: "orders-service"
  pull_request: 142
  head_commit: "abc1234"
  base_commit: "def5678"
  scanner: "Semgrep"
  mode: "semgrep scan"
  cli_version: "pinned"
  ruleset_revision: "security-rules@R7"
  expected_languages: ["java", "typescript"]
  expected_modules: ["api", "domain", "web"]
  security_policy:
    block_on: "reviewed new findings exceeding threshold"
    on_tool_failure: "BLOCK_OR_AUTHORIZED_WAIVER"
    on_coverage_gap: "REPORT_AND_REVIEW"
  output:
    raw_json: "restricted CI artifact"
    sarif: "if supported and validated"
    pr_feedback: "check summary + optional code-scanning UI"
~~~

**Không tự động lấy mọi file đếm được là được phân tích đầy đủ.** Cần chú ý files ignored, unsupported syntax/languages, timeout, rule errors và generated code.

### 5.2. Chạy local trước khi đưa vào CI

~~~bash
# Thư mục thử thuộc quyền người học; cần có reviewed ruleset.
semgrep scan --config ./security-rules .
~~~

Sau đó thử xuất JSON, **nếu CLI đã pin hỗ trợ đúng các option**:

~~~bash
mkdir -p reports
semgrep scan \
  --config ./security-rules \
  --json \
  --output reports/semgrep.json \
  .
~~~

Đừng mặc định một lần chạy với `--json` đã sinh SARIF. Khi cần cả hai, đánh giá liệu phiên bản/đường tích hợp hỗ trợ nhiều output trong một run không; nếu phải **quét lại hai lần**, phải lưu **hai run IDs, versions, config, file inventory** và biết kết quả có thể lệch vì source/rule thay đổi hoặc execution environment khác.

### 5.3. Runner và quyền đọc source

Một scanner PR cần:

- Checkout đúng source revision và rule/config version.
- Tool dependencies khả dụng và pin version/container digest đã review.
- Read-only access vào source nếu không cần sửa file.
- Nếu ruleset từ registry/cloud, token tối thiểu và network egress được phê duyệt.
- Không lưu secret thô vào logs, comments hoặc artifacts.
- Có timeout/memory limits theo workload; giữ diagnostic khi bị dừng.
- Phân quyền PR từ fork khác trusted branch: **không giao secret cấp cao cho untrusted workflow**.

Nếu công cụ chạy trong container với root/source volume, cần bảo đảm **filesystem paths trong findings map lại đúng repository**. Nếu source nằm ở `/worktree/pr142` nhưng consumer tìm path đó trên GitHub, annotations sẽ sai.

### 5.4. Cấu hình ignore và scope không phải chi tiết phụ

Semgrep có thể áp ignore/include/exclude patterns và mặc định khác nhau theo phiên bản/cấu hình. Khi bổ sung `.semgrepignore` hoặc cờ exclude:

~~~text
Expected:
  api/src/**               SAST in-scope
  domain/src/**            SAST in-scope
  web/src/**               SAST in-scope

Explicit exclusions:
  generated/**             declared, reviewed
  vendor/**                reviewed

Unexpected:
  api/src/security/**      silently ignored -> COVERAGE_GAP
~~~

**Không dùng ignore để che finding chưa sửa**. Nếu một thư mục generated bỏ qua theo policy, ghi rõ source tương ứng và kiểm tra nơi khác nếu nó vẫn có nguy cơ.

### 5.5. Scope PR và full-repository khác nhau

Hai câu hỏi độc lập:

1. **Tool đã phân tích các file nào?**
2. **Feedback chỉ hiển thị những alerts nào liên quan đến PR?**

Ví dụ một pipeline quét toàn bộ repo nhưng **chỉ tạo PR comment cho alerts mới**: scan scope là full, feedback scope là diff. Không được suy từ việc comment ít thành Semgrep chỉ quét vài dòng.

Ngược lại, pipeline chỉ scan changed files mà dashboard nói “full repository clean” là **sai**. Cần chọn ngôn ngữ báo cáo chính xác và lưu full-scan schedule riêng nếu chính sách cần.

### 5.6. Branch, head commit và merge base

PR có thể được kiểm tra theo:

- Head commit của feature branch.
- Synthetic merge commit do CI platform tạo.
- Merge base với default branch.
- Diff sau khi rebase.

Những nguồn này **không nhất thiết giống nhau**. Khi tạo code annotations hoặc so findings mới:

- Ghi **commit SHA đã thực sự checkout**.
- Xác định **base SHA** theo baseline policy.
- Kiểm tra rule/config version của baseline và PR có tương thích không.
- Xem branch vừa cập nhật làm findings line mapping thay đổi thế nào.
- Không dùng kết quả của PR attempt cũ để chặn/cho qua commit mới.

Một finding “new” có thể là lỗi cũ được rule mới phát hiện; audit nên phân biệt **newly introduced code issue** và **newly detected by rule update**.

## 6. GitHub Actions: kiểm tra PR và lưu báo cáo

### 6.1. Tách bốn việc

Trong GitHub Actions, một triển khai đáng tin thường có:

1. **Scan job:** chạy Semgrep, giữ original command outcome.
2. **Evidence job/step:** lưu raw JSON/SARIF (nếu hỗ trợ) và diagnostics dù scanner báo lỗi.
3. **Feedback:** check summary hoặc upload kết quả tới code scanning nếu quyền/định dạng cho phép.
4. **Required gate:** xác minh scanner execution, coverage, findings/exception theo policy, trả status cuối.

Không nên cho job “upload artifacts” pass làm bằng chứng scan hợp lệ. Một artifact rỗng hoặc SARIF lỗi vẫn có thể được upload thành công.

### 6.2. GitHub Actions skeleton

~~~yaml
# KIẾN TRÚC MINH HỌA, KHÔNG COPY CHẠY NGUYÊN XI.
# ACTION_PINNED_SHA và scripts/ci/* phải do dự án cung cấp/review.
name: Semgrep PR security
on:
  pull_request:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_PINNED_SHA

      - name: Run Semgrep and preserve exit status
        id: scan
        continue-on-error: true
        run: |
          scripts/ci/run-semgrep-with-execution-record.sh

      - name: Upload restricted scan evidence
        if: always()
        uses: actions/upload-artifact@ACTION_PINNED_SHA
        with:
          name: semgrep-pr-evidence
          path: reports/semgrep/
          if-no-files-found: error

  semgrep_gate:
    needs: [semgrep]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_PINNED_SHA
      - name: Download evidence and read original outcomes
        run: scripts/ci/fetch-semgrep-run-evidence.sh
      - name: Validate scanner, coverage and findings
        run: scripts/ci/evaluate-semgrep-security-gate.sh
~~~

Các scripts là **placeholders**. Workflow trên chỉ minh họa **boundary** và **need for a mandatory gate**; để thực thi, cần chọn action SHA hợp lệ, download artifacts, phân quyền, rule/config, environment, kiểm tra original step outcome và xử lý job cancelled/skipped. Đặc biệt `continue-on-error` giúp tiếp tục thu kết quả, **không được** khiến required gate luôn pass.

### 6.3. Lưu exit code riêng, không dùng `|| true` để giả thành công

Một shell fragment minh họa:

~~~bash
#!/usr/bin/env bash
set -u
mkdir -p reports/semgrep

# Không để set -e chặn việc ghi trạng thái. Tool được chạy một lần.
set +e
semgrep scan --config ./security-rules \
  --json --output reports/semgrep/findings.json .
rc=$?
set -e

printf '{"scannerExitCode": %s}\n' "$rc" \
  > reports/semgrep/process.json

# Đây chỉ là bước thu raw outcome, không tự in "security passed".
# Gate downstream phải kiểm tra CLI exit semantics theo version.
~~~

**Lưu ý:** Nếu runner bị kill/timeout trước khi `printf`, file `process.json` có thể mất. Một gate đúng phải coi **missing execution record** là lỗi assessment, không thay bằng `0`. Fragment này chưa kiểm tra parse errors, matched files, commit identity, SARIF và CI permissions; không dùng nguyên dạng cho production.

### 6.4. `if: always()` và original outcome

Trong CI, có ít nhất ba trạng thái khác nhau:

~~~text
scan command outcome         nonzero due to finding or tool error
step/job conclusion          may be adjusted by continue-on-error
security gate decision       interpreted from execution/coverage/findings
~~~

Nếu một bước quét có `continue-on-error: true`, job có thể **xanh**. Nhưng gate phải kiểm tra **original outcome** (hoặc execution record độc lập), report integrity, file/rule scope và policy. Nếu gate chỉ đọc `job.result == success`, khả năng che lỗi rất cao.

### 6.5. Khi nào nên dùng code scanning SARIF upload?

Nếu Semgrep bản/mode đã chọn **xuất được SARIF 2.1.0 tương thích**, và repository có quyền/chính sách phù hợp, một workflow có thể upload kết quả qua tính năng code scanning của host.

~~~yaml
# FRAGMENT HƯỚNG DẪN, KHÔNG PHẢI WORKFLOW ĐỘC LẬP.
# Chỉ chạy nếu report SARIF đã được tạo, xác thực và đúng commit.
# Version/permissions của action upload phải được review.
permissions:
  contents: read
  security-events: write

steps:
  - uses: github/codeql-action/upload-sarif@PINNED_SHA
    with:
      sarif_file: reports/semgrep/findings.sarif
~~~

**Điều kiện bắt buộc:** đường file, schema, repository SHA/refs, scope của token, policy fork PR và tính năng code scanning phải được kiểm tra **trên platform/plan thực**. `security-events: write` là quyền nhạy cảm; không tự đưa nó vào untrusted PR job hoặc bật workflow đặc quyền chỉ để upload alert. Khi thiếu quyền, cần một cơ chế upload cách ly được review hoặc chọn CI artifact + triage bên ngoài.

**Quan trọng:** `upload-sarif` là một **khâu ingestion/hiển thị**, không phải phép quét hoặc xác minh coverage. Nó có thể thất bại ngay cả khi raw Semgrep JSON/SARIF hợp lệ; báo `SARIF_UPLOAD_FAILED` riêng thay vì kết luận Semgrep không thấy findings.

### 6.6. Code scanning alerts và PR review comments là khác nhau

Một kết quả SARIF có thể trở thành **code scanning alert hoặc annotation** tùy cách host hỗ trợ và mapping source location. Điều đó không đồng nghĩa một bot đã **đăng inline review comment** vào PR. Nếu yêu cầu là “mỗi finding phải có comment tại dòng code”, cần xác minh một trong các con đường:

- Tính năng PR feedback của Semgrep platform/App **khi có hỗ trợ**.
- Host code-scanning annotation **khi result thuộc diff và location khớp**.
- Custom bot tạo comment/review annotation qua API có quyền tối thiểu.

Không khẳng định một sản phẩm hoặc một action tự động làm cả ba việc. Nhiều tổ chức cố ý **không comment mọi alert** để tránh PR spam, chỉ dùng summary + link an toàn.

### 6.7. Kiểm tra sự kiện PR từ fork

Một pull request từ fork hoặc mã của contributor chưa tin cậy có thể khiến:

- Pipeline không có cloud token cho Semgrep mode nhất định.
- SARIF upload bị hạn chế bởi permission model.
- Bot thiếu quyền comment/check.
- Workflow code checkout có thể chạy mã không tin cậy.

Khi đó ghi `INTEGRATION_NOT_AVAILABLE_FOR_EVENT` hoặc dùng đường feedback phù hợp, **không cấp production/organization secret để vượt hạn chế**. Nếu required security assessment không chạy được, policy cần cách xử lý review/waiver rõ ràng.

## 7. GitLab CI/CD, Jenkins và hệ thống PR khác

### 7.1. GitLab merge request pipeline

GitLab gọi PR tương đương là **merge request (MR)**. Những điểm cần test:

- Pipeline chạy trên đúng source/target ref.
- Semgrep CLI chạy với ruleset/config được review.
- Machine-readable report được upload thành **job artifact**.
- Nếu muốn GitLab **Security Report UI**, dữ liệu phải đúng **schema report mà GitLab yêu cầu**, không chỉ đặt tên file là `gl-sast-report.json`.
- MR feedback/approval/gate dựa trên policy có kiểm tra tool errors.

Ví dụ skeleton:

~~~yaml
# SKELETON: scripts/ci/* chưa được triển khai.
stages: [scan, validate]

semgrep_scan:
  stage: scan
  script:
    - scripts/ci/run-semgrep-with-execution-record.sh
  artifacts:
    when: always
    paths:
      - reports/semgrep/

semgrep_gate:
  stage: validate
  script:
    - scripts/ci/validate-semgrep-run.sh
    - scripts/ci/evaluate-release-policy.sh
~~~

Tùy GitLab `when`, `needs` và upstream failure, một job validate **có thể không chạy**; người triển khai phải cấu hình để gate/collector hoạt động đúng với các tình huống failure/cancel. **`artifacts:reports:sast` không có nghĩa chấp nhận Semgrep JSON tùy ý**; cần importer/converter theo schema GitLab, hoặc lưu như generic artifact.

### 7.2. Jenkins

Trong Jenkins, có thể:

1. Checkout đúng commit cho PR build.
2. Chạy Semgrep CLI ở agent sandbox.
3. Thu JSON và diagnostics qua artifact archive.
4. Dùng plugin/adapter tạo summary hoặc đồng bộ tracker.
5. Đặt stage quyết định cuối theo validation + release policy.

`catchError` hoặc `UNSTABLE` có ích để thu bằng chứng, nhưng **không được** tự xem chúng là security passed. Plugin parser có thể yêu cầu format/version nhất định; phải thử với **valid report, empty valid report, malformed report và missing report**.

### 7.3. Các nền tảng khác vẫn dùng chung contract

Bitbucket Pipelines, Azure DevOps và các CI khác có cách lưu artifacts, đăng review status, tạo comment, phân quyền khác nhau. Đừng sao chép YAML GitHub Actions sang hệ thống khác và nghĩ semantics giống nhau. Những kiểm tra không đổi:

- **Source identity và PR/MR correlation**.
- **Versioned scanner/ruleset**.
- **Machine-readable output khi hỗ trợ**.
- **Tool/coverage vs security verdict**.
- **Feedback channel và permission**.
- **Safe ticket/exception workflow**.

### 7.4. Kết hợp nhiều CI không nên nhân bản cảnh báo

Một repository có thể chạy Semgrep trong GitHub Actions và một Jenkins job định kỳ. Nếu cả hai cùng đăng comment/tạo ticket từ cùng code/rule, cần:

- Ghi `assessment_id` riêng nhưng liên kết cùng code revision.
- Chọn **canonical finding ID** cho mỗi issue.
- Chỉ một **authoritative publisher** cho PR feedback hoặc dedup rõ.
- Giữ scan provenance từ cả hai để audit.
- Đánh dấu periodic full scan và PR diff scan **khác loại scope**.

**Một issue có hai observations** không tự động là hai vulnerabilities độc lập.

## 8. Thiết kế phản hồi PR: check, annotation, comment và dashboard

### 8.1. Chọn kênh phản hồi theo mục đích

| Kênh | Hiển thị thế nào | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **CI job logs** | Thông điệp trong job | Debug scan và developer chủ động xem | Dễ trôi, có thể lộ code/secret |
| **CI check summary** | Một kết luận kèm thống kê và link report | Required PR gate và định hướng | Nếu chỉ đỏ/xanh sẽ mất nghĩa |
| **Check annotations** | Cảnh báo ở file/dòng nếu host hỗ trợ | Feedback gần dòng sửa | Giới hạn quota, path/line mismatch |
| **PR comment** | Bình luận tổng hoặc inline | Hướng dẫn remediation rõ | Spam, comment cũ, quyền bot |
| **Code scanning alert** | Finding trong giao diện security | Quản lý static findings liên commit | SARIF/permissions/schema cần phù hợp |
| **Semgrep platform/App** | Portal và feedback theo tích hợp sản phẩm | Triaging và policy tập trung | Cần account/plan/connection; không mặc định |
| **Issue tracker** | Ticket assign, priority, SLA | Remediation dài hạn và audit | Dễ tạo duplicates nếu sync kém |

Một chính sách thực tế có thể yêu cầu **CI check summary bắt buộc** và dùng code scanning/PR annotation khi có thể. Không nhất thiết gửi **một comment cho mỗi instance** nếu làm nhiễu reviewer.

### 8.2. Nội dung một finding có ích cho người sửa

Một phản hồi tốt có các yếu tố:

~~~yaml
# Mẫu phản hồi nội bộ giả định; không phải Semgrep native event.
pr_feedback:
  pr: 142
  commit: "abc1234"
  rule_id: "java-dynamic-sql-review"
  category: "SQL injection candidate"
  file: "src/main/java/example/OrderQuery.java"
  line: 42
  severity_from_rule: "WARNING"
  state: "NEEDS_REVIEW"
  evidence_ref: "restricted/pr142/scan041/result7"
  reason: "Dynamic SQL concatenation matched reviewed rule"
  remediation_hint: "Use parameterized queries; verify user input flow"
  source_scanner: "Semgrep"
  scanner_version: "pinned"
  ruleset_revision: "R7"
  scope: "PR head abc1234, known evaluated Java files"
~~~

Nên có **rule ID** và vị trí, nhưng không paste dữ liệu nhạy cảm hoặc toàn code path vào comment khi repository có người xem không phù hợp. Nếu message gồm đoạn code do contributor kiểm soát, phải **escape/untrusted content handling** trước khi render trên Markdown/HTML.

### 8.3. Tại sao filename/line mapping hay bị sai?

Ví dụ:

~~~text
CI filesystem:
  /workspace/orders-service/src/main/java/example/OrderQuery.java:42

Repository root:
  src/main/java/example/OrderQuery.java

PR diff:
  commit abc1234 changed lines 40-51
~~~

Một bot gửi absolute path của runner có thể không gắn annotation vào repository. Nếu rule trỏ tới dòng 42 nhưng PR **không thay dòng đó**, một API có thể không chấp nhận inline comment ở diff hoặc host hiển thị nó ngoài diff.

Giải pháp:

1. Chuẩn hóa path tương đối với **repository root**.
2. Xác minh file tồn tại trong **head commit thực sự quét**.
3. Biết **diff line vs source file line** theo API host.
4. Kiểm tra file rename/move, symlink, submodule, generated path.
5. Với vị trí không thuộc diff, dùng **summary/link alert** thay vì ép inline comment.
6. Đừng chuyển line number bằng phép cộng offset thủ công nếu không nắm hunks/rename semantics.

Một kết quả “không tạo được inline annotation” **không nhất thiết** là không có finding. Ghi `PR_ANNOTATION_UNAVAILABLE` và giữ raw result.

### 8.4. Comment spam và cập nhật PR nhiều lần

Một PR được push 7 commit; nếu mỗi run tạo 10 comments giống nhau, reviewer phải đọc 70 nhận xét. Nên:

- Dùng **stable finding identity** theo rule + semantic location/asset.
- Dùng **bot marker/correlation ID** để update comment summary hoặc gắn thread cũ.
- Ghi **scan commit + run ID**, phân biệt latest/stale.
- Hủy hoặc đánh dấu stale feedback của commit cũ khi source đã đổi.
- Nếu issue đã triage FP hoặc được risk accepted, xử lý theo policy chứ không spam lại.
- Không tự đóng security case chỉ vì scanner không chạy được ở lần sau.

Trước khi dùng một integration native, PoC phải thử **rerun same commit, push new commit, rename file, fix finding và reintroduce**. Đó mới là kiểm tra vòng đời, không chỉ “comment đầu tiên hiện lên”.

### 8.5. Một check summary có đủ thông tin

~~~text
SAST Semgrep — PR #142 — HEAD abc1234
Execution: COMPLETE (scanner/ruleset verified)
Coverage: 3/3 planned changed source files evaluated
Findings:
  1 new candidate, 0 newly confirmed in this run
  2 pre-existing alerts tracked separately
Review:
  java-dynamic-sql-review: OrderQuery.java:42 — needs validation
Artifacts:
  restricted JSON report + optional validated SARIF
Gate:
  REVIEW_REQUIRED under policy R3
Unknowns:
  business authorization not tested by this SAST rule
~~~

Đây là ví dụ **nội dung tự thiết kế**, không phải default output của Semgrep. Phần `Unknowns` hữu ích vì tránh việc PR status đẹp bị hiểu là phép thử mọi rủi ro bảo mật.

### 8.6. Trả về status nhất quán với findings

| Điều kiện | Check summary | Quyết định gợi ý |
| --- | --- | --- |
| Scanner/ruleset hợp lệ, không findings mới trong scope | “No new candidates in evaluated scope” | `ALLOW` nếu đáp ứng policy |
| Scanner hợp lệ, 1 rule review-only match | “1 candidate needs review” | `REVIEW_REQUIRED` hoặc non-blocking theo policy |
| Scanner hợp lệ, confirmed high new issue | “Confirmed finding exceeds threshold” | `BLOCK_SECURITY` |
| Ruleset không tải, không report | “Scanner configuration failed” | `BLOCK_ASSESSMENT_QUALITY` |
| Parser bỏ qua một module bắt buộc | “Coverage incomplete” | `BLOCK/REVIEW` theo policy |
| SARIF upload failed, JSON hợp lệ | “Code-scanning ingestion failed; local scan preserved” | Sửa upload/feedback, không xóa finding |
| Scanner không chạy vì PR fork thiếu quyền | “Required analysis not evaluated” | Theo event policy, review/waiver nếu cần |

PR feedback là **một bản tóm tắt bằng chứng có điều kiện**, không phải cách thay đổi severity để phù hợp mong muốn release.

## 9. Xuất JSON của Semgrep và đọc dữ liệu đúng nghĩa

### 9.1. Khi nào dùng JSON?

JSON thường là định dạng thuận tiện cho:

- Lưu kết quả nguyên bản ở CI artifact store.
- Xây **normalizer** chuyển finding sang mô hình nội bộ.
- Tổng hợp finding counts/rule IDs/location.
- Đồng bộ tracker và triage, dedup.
- Phát hiện errors/diagnostics trong report nếu producer cung cấp.
- Xây code-scanning/SARIF adapter **khi được test**.

JSON của Semgrep **không tự phải là SARIF**, cũng không tự phải là schema của GitLab SAST. Một consumer chỉ nhận đúng schema của nó; phải kiểm tra format/phiên bản.

### 9.2. Lệnh xuất JSON minh họa

~~~bash
# Kiểm tra option --json/--output trên CLI version đã pin.
mkdir -p reports
semgrep scan \
  --config ./security-rules \
  --json \
  --output reports/semgrep-results.json \
  .
~~~

Khi chạy trong CI thực, cần ghi **original exit status** và **errors**. Lệnh sinh `.json` không chứng minh scan đủ modules hay không bị timeout.

### 9.3. Các trường có thể gặp trong output Semgrep

Ví dụ cấu trúc **được đơn giản hóa** theo các nhóm trường thường thấy; keys cụ thể phụ thuộc version/engine/mode:

~~~json
{
  "results": [
    {
      "check_id": "java-dynamic-sql-review",
      "path": "src/main/java/example/OrderQuery.java",
      "start": {"line": 42, "col": 5},
      "end": {"line": 42, "col": 60},
      "extra": {
        "message": "Review dynamic SQL concatenation.",
        "severity": "WARNING"
      }
    }
  ],
  "errors": []
}
~~~

Đây là **ví dụ giáo dục, không phải bản sao output đã thực thi**. Một phiên bản khác có thể bổ sung `extra.metadata`, fingerprints, code snippets, dataflow/taint traces hoặc thay đổi một số trường. **Đừng viết parser chỉ dựa vào ví dụ này**; hãy dùng sample reports và contract của version đã chọn.

### 9.4. Ý nghĩa của `results` và `errors`

| Trường | Câu hỏi | Không được suy |
| --- | --- | --- |
| `results[]` | Có những rule matches nào đã được ghi? | Tất cả đều là vulnerabilities TP |
| `check_id` | Rule ID nào báo? | Tất cả findings cùng rule là cùng root cause |
| `path` và `start/end` | Vị trí match ở source revision nào? | Dòng này tự động thuộc PR diff |
| `extra.message` | Giải thích của rule/producer | Có thể thi hành lời khuyên tự động |
| `extra.severity` | Level do rule cung cấp | Bằng CVSS/impact cuối |
| `errors[]` | Có diagnostics/analysis errors nào? | Empty là bảo đảm 100% code coverage |

Một report có `results: []` nhưng một module bị bỏ qua vì ignore config hoặc parser không hỗ trợ vẫn phải ghi **partial assessment** trong sidecar.

### 9.5. Đi kèm JSON cần metadata về run và phạm vi

~~~json
{
  "schemaVersion": "example-1",
  "assessmentId": "semgrep-pr142-run041",
  "sourceCommit": "abc1234",
  "baseCommit": "def5678",
  "tool": "Semgrep",
  "toolVersion": "pinned",
  "mode": "scan",
  "rulesetRevision": "R7",
  "execution": {
    "status": "COMPLETED",
    "exitCode": 0,
    "rawReportIntegrity": "VALID"
  },
  "coverage": {
    "status": "PARTIAL",
    "plannedModules": ["api", "domain", "web"],
    "evaluatedModules": ["api", "domain"],
    "reason": "web module intentionally not analyzed"
  },
  "reportRef": "restricted/semgrep-pr142/run041/results.json",
  "rawFindings": 0,
  "securityConclusion": "NO_ALERTS_IN_EVALUATED_SCOPE_ONLY"
}
~~~

Đây là **sidecar schema tự xây**, không phải native Semgrep JSON. Nó minh họa **execution COMPLETED + zero alert + coverage PARTIAL**: **không được tuyên bố toàn repository an toàn**.

### 9.6. Mã giả đọc JSON không giả định mọi run hợp lệ

~~~python
# Pseudocode để giải thích validation, không phải parser Semgrep production.
import json
from pathlib import Path

def load_semgrep_raw(path: str) -> dict:
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("SEMGREP_REPORT_MISSING")

    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("UNEXPECTED_ROOT_TYPE")
    if not isinstance(data.get("results"), list):
        raise ValueError("RESULTS_NOT_ARRAY")
    if "errors" in data and not isinstance(data["errors"], list):
        raise ValueError("ERRORS_NOT_ARRAY")
    return data

def assessment_is_usable(raw: dict, sidecar: dict) -> bool:
    e = sidecar.get("execution", {})
    c = sidecar.get("coverage", {})
    return (
        e.get("status") == "COMPLETED"
        and e.get("rawReportIntegrity") == "VALID"
        and c.get("status") == "COMPLETE"
        and len(raw.get("errors", [])) == 0
    )
~~~

Hàm `assessment_is_usable` minh họa **strict policy**, không kiểm tra đầy đủ provenance, scope inventory, rules loaded, scanner exit semantics hoặc JSON Schema. Một error warning có thể không ảnh hưởng toàn run; ngược lại `errors: []` không chứng minh mọi file đã parse. Vì vậy adapter thực phải dùng **diagnostic classification + expected inventory**, không chỉ một boolean.

### 9.7. JSON là bằng chứng về findings, không phải proof của toàn security

Semgrep không quan sát trực tiếp **request thật và server authorization decision** trong nhiều trường hợp. Nếu output cho thấy `findById`, phải kiểm tra access policy/DAO/service. Nếu không có pattern về BOLA, vẫn cần **integration/DAST** với verified identities/fixtures để xác minh quyền truy cập.

Khi so với **CodeQL** hoặc **ZAP**, đừng lấy `raw results count` như thước đo “ai tốt hơn” vì rulesets, languages, entry points và runtime coverage có thể khác nhau.

## 10. Xuất SARIF khi Semgrep và nền tảng hỗ trợ

### 10.1. SARIF phục vụ vấn đề gì?

**SARIF — Static Analysis Results Interchange Format** là một chuẩn JSON để trao đổi kết quả phân tích tĩnh, thường dùng cho **code scanning interfaces**. SARIF v2.1.0 có `runs`, `tool.driver`, `rules`, `results`, `locations` và metadata tùy producer.

Lợi ích:

- Code scanning có thể liên kết rule tới source locations.
- Dễ tích hợp với nền tảng đọc SARIF đã hỗ trợ.
- Lưu kết quả từ Semgrep và các công cụ SAST khác theo **một giao diện hiển thị chung**.
- Có thể có fingerprints hỗ trợ matching theo lần quét.

**Giới hạn:** SARIF không tự chứa mọi thông tin về **ruleset loaded, source modules được phân tích, DAST authentication hoặc release risk acceptance**. Vẫn cần sidecar và process execution diagnostics.

### 10.2. Lệnh minh họa tạo SARIF khi có hỗ trợ

~~~bash
# Chỉ sử dụng nếu version/mode đã được PoC xác nhận có --sarif.
mkdir -p reports
semgrep scan \
  --config ./security-rules \
  --sarif \
  --output reports/semgrep-results.sarif \
  .
~~~

Không khẳng định mọi bản Semgrep CLI, mọi subcommand hoặc mọi plan hỗ trợ cùng options. Trong một workflow thực, kiểm tra **CLI help/docs của bản pin, generate report trên fixture và validate SARIF trong consumer**. Nếu không hỗ trợ SARIF trực tiếp:

- Giữ **native JSON**.
- Dùng converter/adapter đã test và bảo toàn schema/field mapping.
- Nếu không thể chuyển không mất nghĩa hoặc consumer không nhận, chọn **check summary/JSON artifacts** thay vì giả định SARIF có thể dùng.

### 10.3. Cấu trúc SARIF rút gọn

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Semgrep",
          "rules": [
            {"id": "java-dynamic-sql-review"}
          ]
        }
      },
      "results": [
        {
          "ruleId": "java-dynamic-sql-review",
          "level": "warning",
          "message": {
            "text": "Review dynamic SQL concatenation."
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
          ]
        }
      ]
    }
  ]
}
~~~

Đây là **SARIF-shaped example rút gọn**, không phải bytes từ Semgrep; schema validation phải dùng bản **SARIF 2.1.0** và các yêu cầu của host. Nó minh họa cách một rule có thể gắn vào file/line trên code scanning.

### 10.4. JSON và SARIF không nhất thiết đồng nhất mọi field

| Dữ liệu | JSON Semgrep (tùy version) | SARIF (tùy export) | Khi kiểm tra |
| --- | --- | --- | --- |
| Rule identity | `check_id` | `ruleId` | Rule IDs phải khớp |
| Source file | `path` | `artifactLocation.uri` | Relative path đúng repository |
| Start/end | `start/end` | `region` | Mapping cùng commit/dòng |
| Message | `extra.message` | `message.text` | Không mất remediation context |
| Severity | `extra.severity` | `result.level` và properties | Có thể là ánh xạ, không CVSS |
| Taint/code flow | Extra fields nếu được cung cấp | CodeFlows/related data nếu export có | Không mặc định giữ mọi trace |
| Scanner errors | `errors`/logs | Invocations/diagnostics nếu producer ghi | Không chỉ dựa vào SARIF |
| Scope/ignore | Phụ thuộc tool/CLI logs | Không mặc định đầy đủ | Cần sidecar inventory |
| Finding fingerprint | Phụ thuộc output | `partialFingerprints` nếu có | Không tự tạo identity trùng |

Một exporter có thể tạo SARIF **hợp lệ về cú pháp** nhưng bỏ mất một số metadata hữu ích cho triage. Đánh giá **semantic fidelity**, không chỉ “file upload thành công”.

### 10.5. Kiểm tra SARIF theo năm điều kiện

1. **Format:** JSON hợp lệ và schema/`version` đúng yêu cầu.
2. **Rule mapping:** rule IDs, levels/messages và source categories được bảo toàn.
3. **Location:** file, line, URI/base path và commit đúng.
4. **Provenance:** report thuộc đúng scanner run, repo/branch/source revision.
5. **Assessment validity:** expected rules/modules đã chạy, không timeout/errors làm thiếu scope.

Nếu điều kiện 1–4 đúng mà 5 sai, code scanning UI vẫn có thể hiển thị alert; **không được báo full scan complete**.

### 10.6. GitHub code scanning hoặc một SARIF consumer là nơi hiển thị

Khi upload report:

- Xác minh host hỗ trợ format/version và quyền upload ở event đó.
- Không xem upload thành công là scanner execution success.
- Ghi upload status riêng để retry nếu cần, không xóa findings khi API 403/429/5xx.
- Với multi-run, hiểu consumer có hỗ trợ/giới hạn ra sao.
- Kiểm tra rules/locations từ một fixture có finding ở source file thật.
- Không tạo **hai alert độc lập không tương quan** nếu cùng report được upload bởi hai nguồn khác nhau.

Mục tiêu là **phản hồi đúng file, đúng commit và đúng run**, không chỉ một dòng “SARIF processed”.

### 10.7. Nếu cần HTML, Markdown, CSV hoặc PDF?

Các yêu cầu report người đọc có thể gồm:

- **HTML:** dễ xem bằng browser, phù hợp review thủ công.
- **Markdown:** PR summary hoặc mô tả ticket.
- **CSV:** thống kê và nhập dữ liệu đơn giản, dễ mất nested traces.
- **PDF:** báo cáo lưu trữ/phê duyệt, không phù hợp làm source of truth cho triage.
- **JSON/SARIF:** phù hợp máy đọc và automation.

**Chỉ sử dụng định dạng mà CLI/mode đã pin thực sự hỗ trợ**, hoặc sinh từ **normalized report đã validated** bằng một công cụ tự xây. Không quảng bá Semgrep **native PDF/CSV/HTML** nếu chưa kiểm chứng version. Khi render:

- Escape những messages hoặc code snippets không tin cậy.
- Redact secrets, PII, Authorization headers và source nhạy cảm.
- Giữ scan ID, commit, rule revision, execution/coverage status.
- Tránh mất finding paths hoặc tách parent-child relationships sai.

Một PDF đẹp nhưng không còn biết scan nào thất bại, file nào bị skip thì **không đạt chuẩn audit**.

## 11. Kiểm soát lỗi khi xuất và gửi báo cáo

### 11.1. Báo cáo rỗng và báo cáo không tồn tại là hai sự kiện

~~~text
Case A:
  Semgrep completed; rules loaded; planned files evaluated;
  report valid; results=[].
  → NO_FINDINGS_IN_EVALUATED_SCOPE

Case B:
  Semgrep could not load config; report missing;
  collector defaults results=[].
  → SCAN_EXECUTION_FAILED / NOT_EVALUATED

Case C:
  Semgrep completed on 2/3 required modules;
  report valid; results=[].
  → NO_FINDINGS_IN_PARTIAL_SCOPE; COVERAGE_GAP
~~~

Không dùng số lượng `results` để quyết định trước khi kiểm tra **execution, report integrity và coverage**.

### 11.2. Lỗi phổ biến theo từng stage

| Stage | Biểu hiện | Phân loại |
| --- | --- | --- |
| Install CLI | Không tải binary/container image | `TOOL_SETUP_FAILED` |
| Load rules | Config path sai hoặc rule parse error | `RULESET_FAILED` |
| File discovery | Ignore toàn bộ thư mục cần quét | `COVERAGE_INCOMPLETE` |
| Analyze | Parser/engine timeout | `ANALYSIS_FAILED_OR_PARTIAL` |
| Write JSON | Disk full, quyền ghi thiếu | `REPORT_WRITE_FAILED` |
| Convert SARIF | Converter crash, mapping invalid | `REPORT_CONVERSION_FAILED` |
| Upload SARIF | Code scanning API 403/429/5xx | `REPORT_INGESTION_FAILED` |
| Post PR comment | API thiếu quyền hoặc line ngoài diff | `PR_FEEDBACK_FAILED` |
| Issue sync | Token expired, pagination error | `TRACKER_SYNC_INCOMPLETE` |
| Gate | Policy engine hỏng hoặc thiếu exception metadata | `RELEASE_DECISION_UNKNOWN` |

**Lỗi feedback không đồng nghĩa scanner không chạy**, và **lỗi scanner không đồng nghĩa ứng dụng có lỗ hổng**. Một pipeline có thể có finding TP đồng thời upload SARIF thất bại; cần giữ cả hai thông tin.

### 11.3. Guardrail ngăn report của commit cũ bị dùng lại

~~~text
Expected:
  PR 142, head abc1234, CI run 041, Semgrep rules R7

Received:
  artifact from PR 142, head 9999999, CI run 039

Result:
  STALE_REPORT / PROVENANCE_MISMATCH
  DO NOT PUBLISH "security passed" FOR abc1234
~~~

Giải pháp: **immutable artifact name**, per-run workspace isolation, report hash, source revision check, tool/rule manifest và freshness policy. Không dùng `latest-successful-findings.json` làm report hiện tại khi lần quét mới thất bại.

### 11.4. Error count zero không chứng minh parser hiểu mọi code

Một phiên bản Semgrep có thể:

- Không hỗ trợ cú pháp mới của một language.
- Bỏ qua generated sources theo config.
- Không tải được rule yêu cầu một engine capability chưa bật.
- Chạy theo scope changed files, không đánh giá dependencies.
- Có warnings thể hiện partial analysis mà collector không hiểu.

Vì vậy **semgrep errors list trống chỉ là một tín hiệu**, không thay thế đối chiếu **expected file/module/rule inventory**. Phải ghi những vùng thực sự chưa đánh giá.

### 11.5. Khi một phần report có finding nhưng scan bị gián đoạn

Một scanner có thể đã phát finding ở module A rồi bị timeout trước module B. Hành động đúng:

- Giữ observation ở module A với provenance và mức độ tin cậy đã xác minh.
- Đánh scan `PARTIAL/TIMED_OUT`.
- Không kết luận module B “clean”.
- Tạo **scanner reliability/coverage issue** riêng.
- Khi scan lại, so findings theo same ruleset và source revision.

Không xóa finding thật chỉ vì scan dừng; cũng không giả định report incomplete chỉ có từng đó alerts.

## 12. Đọc findings, xác minh TP/FP và phản hồi chính xác

### 12.1. Semgrep rule match là ứng viên, không phải phán quyết

Khi Semgrep phát một match:

1. Xác minh **source revision** và rule ID.
2. Đọc mã quanh vị trí báo; xem **source of input**, transformations, guards và sink.
3. Kiểm tra framework/context: prepared statements, escaping, typed APIs, authorization services.
4. Xem route/call path có được thực thi trong build/profile thực không.
5. Đối chiếu với **mô tả mục tiêu rule** và positive/negative fixtures.
6. Với runtime behavior, dùng **unit/integration/DAST** trên môi trường được phép.
7. Ghi verdict và evidence: `CONFIRMED`, `FALSE_POSITIVE` hoặc `NEEDS_INVESTIGATION`.

Một `INFO` rule vẫn có thể gợi ý điểm quan trọng, một `ERROR` match vẫn có thể FP. **Severity, confidence, rule quality và exploitability** là những khái niệm khác nhau.

### 12.2. Bốn loại xử lý thường gặp

| Trường hợp | Evidence | Cách phản hồi PR |
| --- | --- | --- |
| **Confirmed vulnerability** | Data reaches unsafe sink under relevant conditions | Require remediation/regression theo policy |
| **False positive của rule** | Guard/sanitizer/precondition được chứng minh | Ghi FP rationale, tune rule hoặc scoped suppression |
| **Legitimate risk accepted** | Lỗi thật, risk owner có approval/expiry/controls | Vẫn ghi confirmed + accepted risk; release theo policy |
| **Unverified** | Thiếu dữ liệu về taint/guard/framework | Needs review, không khẳng định TP hay FP |

Không đánh dấu `false positive` chỉ vì PR deadline gấp hoặc scanner báo quá nhiều. Tương tự, khi fix một lỗi, trạng thái nên là `FIXED_VERIFIED` **sau khi đã test đúng artifact**, không phải vì một comment PR biến mất.

### 12.3. Mẫu triage có thể gắn vào issue

~~~yaml
# Case record minh họa, không phải schema native Semgrep.
finding:
  canonical_id: "SEC-ORDERS-SQL-042"
  rule_id: "java-dynamic-sql-review"
  first_seen_commit: "abc1234"
  source_file: "src/main/java/example/OrderQuery.java"
  observed_line: 42
  technical_verdict: "CONFIRMED"
  confidence: "REVIEWED_WITH_SOURCE_DATAFLOW"
  severity_by_policy: "HIGH"
  remediation:
    strategy: "prepared statement with validated binding"
    owner: "orders-team"
    fix_commit: "fix-commit-placeholder"
  verification:
    static_rule_retest: "PENDING"
    integration_regression: "PENDING"
    target_artifact: "build-digest-placeholder"
  evidence_ref: "restricted/SEC-ORDERS-SQL-042"
~~~

Nếu một case được accept risk, giữ **technical verdict CONFIRMED**, thêm **risk disposition/exception reference** thay vì sửa severity/message cho scanner “xanh”.

### 12.4. Suppression có kiểm soát

Semgrep và hệ sinh thái của nó có thể cung cấp nhiều cơ chế ignore/suppression theo mode và version, chẳng hạn **comment trên source**, rule exclusion hoặc quản trị finding trên platform. Một ví dụ **khái niệm**:

~~~java
// Example only: Semgrep inline ignore syntax is version/config-specific.
// A reviewer may approve narrow suppression for a demonstrated FP,
// using the documented nosemgrep mechanism with a precise rule ID.
safeOperation();
~~~

Không sao chép comment này và xem nó là ignore thực; muốn dùng cơ chế `nosemgrep`, hãy xác minh **cú pháp/line placement và config behavior của Semgrep version cụ thể**. Chính sách tốt:

- Suppress **đúng rule/finding** thay vì tắt cả file/ruleset.
- Có lý do và người review.
- Có link tới negative test fixture hoặc evidence về guard.
- Có trigger review khi rule, framework hoặc code path thay đổi.
- Không áp suppression lên confirmed vulnerability để giả thành FP.
- Kiểm tra **suppression có xuất hiện/biến mất thế nào trong JSON/SARIF/platform**, tránh hiểu sai counts.

### 12.5. Sửa rule để giảm false positives

Giả sử heuristic tìm mọi `$REPO.findById($ID)` là “BOLA”:

~~~java
// Cần review: policy không thấy trong snippet.
Order order = repository.findById(id).orElseThrow();
return mapper.toResponse(order);
~~~

Một path khác:

~~~java
// Có thể an toàn nếu canRead() kiểm tra policy thực ở service.
Order order = repository.findById(id).orElseThrow();
orderPolicy.requireCanRead(currentVerifiedActor, order);
return mapper.toResponse(order);
~~~

Rule pattern đơn giản có thể báo **cả hai**. Để giảm FP:

1. Tạo negative fixture cho guard hợp lệ và positive fixture cho bypass.
2. Nếu rule không thể model guard/call graph, chuyển thành **review-only**.
3. Kết hợp **Semgrep taint/interprocedural capability** nếu product/version thực sự hỗ trợ và phù hợp; không mặc định có ở mọi engine.
4. Dùng CodeQL data-flow/custom query hoặc service-level integration tests khi cần ngữ nghĩa sâu hơn.
5. Dùng DAST/ZAP với fixtures A/B để kiểm tra behavior của API sống trong ROE.

**Không coi thêm một pattern `authorize()` vào rule là đủ** nếu framework có nhiều helper, self-invocation hay policy nằm ở repository/RLS. Rule confidence cần được đo bằng fixtures và real code review.

### 12.6. Phản hồi cho người dùng khi finding FP

Một comment hữu ích:

~~~text
Semgrep finding java-dynamic-sql-review: FALSE_POSITIVE for this path
Reason: all values are bound via reviewed PreparedStatement API
Evidence: negative fixture RULE-SQL-N03 and code review reference
Rule action: narrow fix/suppression proposed; owner AppSec
Scope: only this rule and call path, not an exemption for all SQL rules
~~~

Đừng comment “Semgrep sai, ignore hết”. FP decision phải **tái kiểm chứng được**, tránh tạo điểm mù lâu dài.

## 13. Policy gate: phản hồi PR và quyết định merge phải tách nhau

### 13.1. Chạy hợp lệ rồi mới quyết định lỗ hổng

Một gate có hai chiều:

- **Assessment quality:** phiên bản/ruleset load đúng, phạm vi đủ, report hợp lệ, errors/timeout xử lý, artifact đúng commit.
- **Security risk:** có confirmed finding vượt policy không, alerts cấp bách chưa triage, suppression/exception hợp lệ không.

~~~mermaid
flowchart TD
    A["Semgrep PR result"] --> B{"Tool and report valid for expected scope?"}
    B -->|Không| C["ASSESSMENT_INVALID / COVERAGE_INCOMPLETE"]
    B -->|Có| D{"Security finding candidates?"}
    D -->|Không| E["NO_FINDINGS_IN_EVALUATED_SCOPE"]
    D -->|Có| F["Triage: confirmed, FP, unknown"]
    F --> G{"Confirmed finding blocks policy?"}
    G -->|Có| H["BLOCK_SECURITY or reviewed risk exception"]
    G -->|Không| I["ALLOW / REVIEW according to policy"]
    C --> J["BLOCK_QUALITY or explicit waiver"]
    H --> K["Gate output with separate reasons"]
    I --> K
    J --> K
    E --> K
~~~

Không biến **waiver cho scanner unavailable** thành **risk acceptance cho vulnerability thật**. Hai thẩm quyền và rủi ro khác nhau.

### 13.2. Decision table mẫu

| Semgrep quality | Finding/triage | Chính sách giả định | PR gate |
| --- | --- | --- | --- |
| Complete | No new findings in scope | Không có rule blocking | `ALLOW` |
| Complete | One new confirmed high | High blocks merge | `BLOCK_SECURITY` |
| Complete | One review-only heuristic | Review required | `REVIEW_REQUIRED` |
| Complete | One confirmed risk accepted correctly | Exception within scope/expiry | `ALLOW_WITH_RISK` |
| Complete | Finding FP đã review | Không tính FP là lỗi thật | `ALLOW` nếu không còn blocker |
| Partial | Không findings | Required module missing | `BLOCK_QUALITY/REVIEW` |
| Failed | Report missing | Scan chưa chạy | `BLOCK_ASSESSMENT` |
| Complete | No findings but wrong commit | Provenance invalid | `BLOCK_PROVENANCE` |
| Not scheduled | Không report | PR không yêu cầu scanner này | Không báo `Semgrep PASS` |

Đây là ví dụ policy **không áp bắt buộc cho mọi tổ chức**. Một team có thể dùng threshold/severity khác nhau cho PR/staging, nhưng phải **ghi rõ** và test các nhánh lỗi.

### 13.3. Một schema cho kết luận gate

~~~json
{
  "pr": 142,
  "headCommit": "abc1234",
  "assessmentQuality": {
    "execution": "COMPLETED",
    "coverage": "COMPLETE",
    "reportIntegrity": "VALID"
  },
  "detection": {
    "rawAlerts": 2,
    "newCandidateAlerts": 1
  },
  "triage": {
    "confirmedBlocking": 1,
    "falsePositiveReviewed": 1
  },
  "decision": "BLOCK_SECURITY",
  "reasons": [
    "CONFIRMED_NEW_SQL_INJECTION"
  ]
}
~~~

Đây là **mô hình tổng hợp nội bộ**, không phải định dạng Semgrep native. Report nên công bố findings **chưa triage** riêng thay vì bỏ khỏi count để tạo ấn tượng “0 security issues”.

### 13.4. Không dùng một mã thoát để gộp quality và security

Một cờ CLI có thể khiến Semgrep trả non-zero khi phát hiện finding; cũng có thể trả non-zero vì rule/config lỗi. Cách xử lý:

1. Đọc **documented exit semantics** cho phiên bản/mode.
2. Lưu original process outcome và runner status.
3. Kiểm tra report/diagnostics/rules/coverage.
4. Xác định result valid và findings nếu có.
5. Cho **policy engine** quyết định merge.

Chỉ dùng `if command exit != 0 then scanner crashed` hoặc `if command exit == 0 then code secure` đều sai.

### 13.5. Pseudocode của một gate có nhiều lý do

~~~python
# Ví dụ mô tả policy, không phải script production hoàn chỉnh.
def evaluate_semgrep_assessment(run, findings, policy):
    quality_reasons = []
    security_reasons = []

    if run["execution"] != "COMPLETED":
        quality_reasons.append("SCANNER_NOT_COMPLETED")
    if run["report_integrity"] != "VALID":
        quality_reasons.append("REPORT_INVALID")
    if run["coverage"] != "COMPLETE":
        quality_reasons.append("REQUIRED_SCOPE_NOT_COVERED")
    if run["source_commit"] != run["expected_commit"]:
        quality_reasons.append("WRONG_SOURCE_REVISION")

    for finding in findings:
        if (finding["technical_verdict"] == "CONFIRMED"
                and policy.blocks(finding)
                and not policy.has_valid_risk_exception(finding)):
            security_reasons.append(finding["canonical_id"])

    if quality_reasons or security_reasons:
        return {
            "decision": "BLOCK",
            "quality_reasons": quality_reasons,
            "security_reasons": security_reasons
        }
    if policy.has_urgent_unreviewed_candidates(findings):
        return {"decision": "REVIEW_REQUIRED"}
    return {"decision": "ALLOW_IN_EVALUATED_SCOPE"}
~~~

Các hàm `policy.*` chưa được triển khai, và ví dụ chưa kiểm tra report signatures, ruleset, waiver hoặc coverage từng language. Ý tưởng quan trọng: **không return sớm làm mất một vulnerability đang có chỉ vì một scanner khác vừa fail**; report final nên ghi mọi lý do cần xử lý.

### 13.6. “Fix verified” cần nhiều hơn việc finding biến mất

Finding có thể không xuất hiện trong PR sau sửa vì:

- Code thật sự đã được sửa.
- Rule bị đổi/tắt.
- File bị exclude.
- Scanner không phân tích được code.
- Branch/commit sai.
- Finding bị suppression.
- Exporter không ghi results.

Muốn gọi `FIXED_VERIFIED`:

1. Fix commit đúng và changes được review.
2. Rule/scan scope phù hợp đã chạy hợp lệ.
3. Positive vulnerable fixture **vẫn được rule nhận ra** để chứng minh rule không bị vô hiệu.
4. Negative safe fixture không còn alert theo expectation.
5. Nếu là lỗ hổng business/runtime, có integration/DAST tests phù hợp.
6. Artifact/deployment cần xác minh khi kết luận về ứng dụng đã triển khai.

**Không đóng ticket chỉ dựa vào một lần SARIF `results: []`**.

## 14. So finding mới và finding tồn tại khi PR thay đổi

### 14.1. “New issue” là kết quả một phép so sánh có điều kiện

Để phân biệt issue mới với nợ bảo mật cũ, cần:

~~~text
PR head source revision
  + base/merge-base source revision
  + rule pack/query revision
  + scanner engine/version
  + scope/exclusions
  + finding identity and matching policy
  -> new / existing / changed / resolved candidate
~~~

Nếu một yếu tố đổi, kết quả so sánh có thể không ổn định. Một rule được thêm hôm nay sẽ phát hiện issue đã tồn tại từ tháng trước; cần báo **newly detected** chứ không nhất thiết blame PR author.

### 14.2. Không quy một finding cho author chỉ theo dòng báo

Một issue có thể gồm:

- Tainted source ở controller (file mới).
- Dangerous sink trong utility (file cũ).
- Missing sanitizer/policy ở service (file khác).

Semgrep match tại utility line 80 không đồng nghĩa PR này tạo sink, và PR chỉ thêm path mới để tới sink cũng có thể làm issue thực sự mới. **Root cause và change attribution** cần xem data flow/call graph, không chỉ file/line.

### 14.3. Các trường hợp ảnh hưởng fingerprint

| Thay đổi | Rủi ro | Hành động |
| --- | --- | --- |
| Thêm comment trước match | Dòng thay đổi | Dùng semantic/vendor fingerprint nếu có |
| Rename file | Path thay đổi | Theo dõi rename và source history |
| Rule ID đổi | Match identity đổi | Migration mapping theo review |
| Rule message đổi | Message thay đổi | Không hash toàn message làm identity duy nhất |
| Two same sinks in one file | Có hai issues riêng | Không gộp chỉ vì cùng rule/file |
| Finding chuyển file khi refactor | Root cause có thể cùng | Reconcile có evidence |
| Scanner config loại file | Alert biến mất giả | Ghi coverage gap, không mark fixed |
| PR rebase | Base commit thay | Recompute baseline/diff |

Một mã hash duy nhất không thể giải quyết mọi trường hợp. Có thể dùng **vendor fingerprints** nếu Semgrep/consumer cung cấp, kết hợp code location, rule identity và chính sách triage.

### 14.4. Tránh duplicate comments/tickets

Một integration nên có:

~~~text
observationId = scanId + resultIndex
canonicalFindingId = normalized rule + asset + semantic location
prFeedbackId = repository + PR + canonicalFindingId
trackerIssueId = link from canonical finding ledger
~~~

Đây là **định nghĩa khái niệm**, không phải thuật toán hash đủ tin cậy. Mỗi attempt có observations mới, nhưng **canonical issue** không nên bị nhân đôi. Khi bot retry sau HTTP timeout, nó cần **idempotent upsert/concurrency control**, không tạo comment mới vô hạn.

### 14.5. Khi một rule bị đổi, so sánh số alert dễ sai

~~~text
Run A:
  Semgrep ruleset R7, 12 alerts

Run B:
  Same code, ruleset R8, 3 alerts

Invalid conclusion:
  "9 vulnerabilities fixed."

Possible explanations:
  changed rule logic, new ignore, different scan scope,
  parser behavior, result filtering or actual remediation.
~~~

Chỉ tính **fixed** khi có code change và verification có căn cứ. Lưu rule set version là bắt buộc cho báo cáo về trend.

## 15. An toàn dữ liệu và quyền truy cập khi phản hồi PR

### 15.1. PR từ fork có trust boundary khác

PR từ bên ngoài có thể chứa mã do người không tin cậy kiểm soát. Tình huống cần xem xét:

- Scanner chạy code PR trong build/test scripts.
- Ruleset hoặc CI YAML bị thay theo PR.
- Bot có credential `security-events: write` hoặc `issues: write`.
- Semgrep platform token có thể truy cập nhiều repos.
- Rule message/snippet có thể chứa secret hoặc nội dung điều khiển report.

Không dùng một **privileged workflow checkout rồi execute untrusted PR source** mà chưa review trust boundary. Tách các bước với quyền đọc và quyền publish, dùng artifact integrity checks và approval theo yêu cầu nền tảng.

### 15.2. Quyền tối thiểu cho từng thành phần

| Thành phần | Cần tối thiểu | Tránh |
| --- | --- | --- |
| Semgrep CLI job | Read checkout và rules, quyền gửi result nếu workflow yêu cầu | Organization admin token |
| SARIF uploader | Quyền code scanning upload ở repository được phép | Secrets cho untrusted fork |
| PR comment bot | Quyền đăng phản hồi đúng repository/PR | Quyền sửa code, risk acceptance |
| Issue sync bot | Create/update trong project giới hạn | Admin toàn tracker |
| Ruleset maintainer | Review/update rule pack có kiểm soát | Sửa release waiver không audit |
| Risk owner | Approve scoped/expiring accepted risk | Xóa raw findings |
| CI gate | Read validated run/exception state | Tự tạo exception để pass |

Một token có tên “read-only” vẫn có thể **đọc source bí mật**. Kiểm tra permissions theo **dữ liệu và hành động thực**.

### 15.3. Những nơi thường vô tình rò secrets

- CI stdout/stderr khi bật verbose debug hoặc print env.
- SARIF/JSON message/code snippet chứa API key hard-coded.
- PR comment public trên repository không đủ private.
- Artifacts được upload không có retention/ACL phù hợp.
- Issue tracker gắn raw finding với nội dung source/PII.
- Webhook payload forward sang chat bot/notification service.

Để giảm rủi ro:

1. Redact secrets/PII theo chính sách, đặc biệt **secrets scanner detected**.
2. Giữ **restricted evidence refs** thay vì dán toàn nội dung.
3. Escape untrusted code snippets/HTML/Markdown khi render.
4. Áp retention, encryption, access review và audit.
5. Không log scanner cloud/platform token hay session cookie.
6. Test một fixture chứa **giả secret** xem nó có bị publish ra comment hay không.

**Không dùng secret thật trong fixture** để test redaction.

### 15.4. Chống sửa ruleset/CI để bypass gate

Một PR có thể cố ý:

- Xóa ruleset hoặc để config rỗng.
- Thêm toàn source vào ignore.
- Đổi `--error`/threshold hoặc tiếp tục bằng `|| true`.
- Vô hiệu job qua workflow conditions.
- Thay script report parser thành luôn trả `results: []`.
- Sửa issue/exception mapping để tự allow.

Review CI/ruleset changes với CODEOWNERS/branch protection hoặc policy tương đương. Nếu artifact/ruleset lấy từ **PR branch chưa đáng tin**, quy định rõ trust model và required checks bên ngoài PR changes. Kết quả một scan mất ruleset phải là **scan invalid**, không phải “clean”.

### 15.5. Authenticated DAST không được ghép vào PR scanner một cách nguy hiểm

Một số teams muốn chạy ZAP sau Semgrep. Phân biệt:

- **PR SAST:** đọc source, thường có thể chạy trong runner cô lập không cấp runtime credentials.
- **Staging DAST:** cần app đang chạy, auth/session/CSRF và dữ liệu test; active scan có side effects.

Không đưa **production credentials, customer data hay active scan vượt ROE** vào mọi PR job chỉ vì muốn “security complete”. DAST có thể chạy ở staging có kiểm soát, sau đó liên kết findings với đúng build/revision. CodeQL và Semgrep cũng không tự thay thế các phép thử dynamic business authorization.

## 16. Hiệu năng, reliability và chất lượng phản hồi PR

### 16.1. Phản hồi nhanh không đồng nghĩa quét đủ

Một nhóm muốn PR feedback nhanh có thể áp dụng:

- Local Semgrep checks trước khi push.
- PR scan giới hạn vào **new code/diff scope** với policy rõ.
- Full repository scan định kỳ hoặc sau merge.
- Rule tuning để giảm FP, batch alerts trong một check summary.
- DAST/integration tests ở staging khi cần runtime fixtures.

**Không được báo “full SAST clean”** nếu CI chỉ đánh giá các file vừa sửa. Đánh đổi latency/coverage phải được trình bày như **hai chỉ số riêng**.

### 16.2. Chỉ số vận hành cần theo dõi

| Metric | Định nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **Scan execution success rate** | Completed runs / required scheduled runs | Scanner có hoạt động ổn không? |
| **Valid assessment coverage** | Planned files/modules/rules actually evaluated | Có đánh giá đúng phần cần không? |
| **P50/P95 scan latency** | Thời gian bắt đầu → hoàn thành | Feedback loop developer |
| **PR feedback delivery rate** | Valid result runs được phản hồi tới PR | Có mất annotations/comments không? |
| **SARIF ingestion rate** | Accepted SARIF uploads / valid SARIF outputs | Code-scanning integration có ổn không? |
| **Report integrity failures** | Missing/corrupt/wrong-commit reports | Ngăn “false clean” |
| **False positive per triaged sample** | FP / (TP+FP) trên mẫu đã review | Chất lượng rule theo mẫu |
| **Deduplication quality** | Duplicate tickets/comments đã xác minh | Tránh PR spam và backlog |
| **Time to triage** | Từ alert đến review verdict | Feedback chậm ảnh hưởng merge |
| **Time to fix verified** | Từ confirmed đến regression verified | Hiệu quả remediation |

Scanner thành công 100% **không** chứng minh phát hiện 100% lỗ hổng. Ngược lại, rule có độ chính xác cao nhưng scanner fail 50% các PR là **chất lượng integration chưa đủ**.

### 16.3. Đo tỷ lệ không đánh tráo mẫu số

Giả sử một sprint có:

- **50** PR Semgrep runs bắt buộc.
- **46** runs hoàn tất về kỹ thuật.
- **42** runs hoàn tất đúng source/ruleset/coverage.
- **40** runs tạo được check summary hoặc code scanning feedback theo policy.

Các chỉ số riêng:

\[
\text{Execution completion}=\frac{46}{50}\times100\%=92\%.
\]

\[
\text{Valid assessment coverage rate}=\frac{42}{50}\times100\%=84\%.
\]

\[
\text{Feedback delivered for required runs}
=\frac{40}{50}\times100\%=80\%.
\]

Đây là **số giả định** và **không phải tỷ lệ “mã an toàn”**. Nếu 4 runs thiếu ruleset, cần remediation cho tool; nếu 2 valid runs không có PR feedback, cần sửa uploader/bot chứ không lặp lại scanner liên tục.

### 16.4. Bật incremental/diff không có nghĩa có thể bỏ full scan

Với monorepo lớn, việc giới hạn phạm vi có thể giúp p95 PR latency. Tuy nhiên:

- Một code change có thể làm code cũ trở nên exploitable.
- Một rule mới phát hiện issue cũ ngoài diff.
- Generated files/config có thể thay đổi do dependency/builder.
- Authorization/taint flows có thể đi qua files không đổi.

Hãy đặt **full scan cadence và coverage SLA** riêng, đồng thời báo rõ “PR new findings” là một subset của bằng chứng.

### 16.5. Diagnostic taxonomy để xử lý đúng team

| Vấn đề | Điều kiểm tra | Owner thường gặp |
| --- | --- | --- |
| CLI install fail | Runner image, binary version/digest | CI/Platform |
| Registry token 401 | Secret rotation/scope | Security tooling |
| Ruleset parse fail | Rule YAML/tests | Rule maintainer |
| File/module bị skip | Ignore/include, parser, source root | AppSec + app team |
| Scanner timeout/OOM | Concurrency, memory, performance | CI/Platform |
| JSON invalid | Disk/process interruption, writer | CI/tooling |
| SARIF bị host từ chối | Schema, permissions, ref | Integrations owner |
| Annotation ngoài diff | PR API/location mapping | PR bot owner |
| Dashboard duplicates | Fingerprint, rerun/rebase | Normalizer/tracker owner |
| Code thật có finding | Root cause và fix/retest | Application team |

Không gửi tất cả lỗi tới AppSec như “vulnerability Critical”; scanner maintenance và application remediation là **hai hàng công việc khác nhau**.

### 16.6. Retry có hạn và kết quả nhất quán

Một lỗi API upload HTTP 503 có thể retry **không cần quét lại**, vì raw report đã tồn tại. Một Semgrep registry timeout có thể retry tải rule pack, nhưng cần **pin revision**. Nếu rule lỗi syntax, retry không giải quyết. Nếu PR vừa push commit mới, lần retry phải gắn **đúng SHA** và đánh dấu attempt cũ stale.

~~~text
Run 041, commit abc1234:
  attempt 1 → rule registry timeout
  attempt 2 → successful scan with pinned R7
  report → PR feedback on abc1234

Run 042, commit fedcba9:
  separate assessment, not reuse run 041 status/results
~~~

Không retry vô hạn hoặc tăng concurrency/rate không có giới hạn để “đẩy nhanh” PR, đặc biệt khi cùng pipeline còn chạy DAST staging.

## 17. PoC Semgrep PR feedback và báo cáo: 10 bước thực hành

### Bước 1 — Xác định use case, quyền và phạm vi

Tài liệu PoC nên có:

~~~yaml
# Manifest mô tả test, không phải executable config.
poc:
  objective: "Semgrep PR feedback + machine-readable reports"
  repository: "synthetic Java/TypeScript fixture"
  target_ci: "approved GitHub Actions/GitLab/Jenkins"
  branch: "test-pr-security-142"
  source_commit: "abc1234"
  rule_config: "reviewed local ruleset R7"
  output_required:
    - "JSON artifact"
    - "SARIF when supported by tested CLI and host"
    - "PR check status"
  optional_feedback:
    - "inline annotation or comment if integration supports"
  out_of_scope:
    - "production DAST active scanning"
    - "real secrets/customer data"
~~~

Định nghĩa **MUST/SHOULD** trước khi thử. Nếu SARIF bắt buộc nhưng version không hỗ trợ, đó là **requirement gap** chứ không phải tự sửa đuôi file.

### Bước 2 — Pin Semgrep, CI runtime và ruleset

Ghi tool version, command mode, rule pack revision/digest, host CI event, runner image, permissions. Không dùng `latest` trôi khi muốn so hai candidate outputs; nếu cố ý đánh giá auto-upgrade, phải ghi cụ thể version ở từng attempt.

### Bước 3 — Tạo positive và negative fixtures

Ví dụ:

| Fixture | Ý định | Kỳ vọng |
| --- | --- | --- |
| `SQL-P01` | JDBC nối chuỗi với untrusted input | Rule SQL positive match nếu được thiết kế phù hợp |
| `SQL-N01` | JDBC PreparedStatement | Rule SQL negative |
| `AUTH-P01` | Unscoped object lookup (heuristic) | Candidate review, không tự TP |
| `AUTH-N01` | Object policy guard và scoped query | Negative/review-only tùy rule |
| `JS-P01` | Untrusted value tới unsafe DOM sink | Positive nếu rule hỗ trợ |
| `JS-N01` | Safe textContent/encoding phù hợp | Negative nếu rule hỗ trợ |

Không dùng dữ liệu thật hoặc cố khai thác mục tiêu ngoài quyền. Các fixtures cần **expected labels** độc lập với scanner output để có thể đo FP/FN.

### Bước 4 — Chạy local CLI và xác minh output

~~~bash
# Dùng ruleset và repository fixture được chủ sở hữu cho phép.
mkdir -p reports
semgrep scan --config ./security-rules .
semgrep scan --config ./security-rules \
  --json --output reports/semgrep.json .
~~~

**Hai lệnh là hai scans**, có thể có run characteristics khác nhau. Đối với PoC, lưu version, rule/config, file inventory và số findings ở mỗi scan. Nếu chỉ cần JSON, chạy một lần để tránh trùng workload.

### Bước 5 — Tạo PR và chạy CI trên đúng SHA

Kiểm chứng:

- Trigger có chạy khi mở PR và khi push commit mới không?
- Source checked out là head hoặc merge commit nào?
- Ruleset được lấy từ đâu; PR có thể tự thay nó để bypass không?
- Có chạy trên fork mà không lộ secrets không?
- Có giới hạn thời gian, memory, logs redaction không?

Lưu PR number, head/base SHAs, CI run/attempt ID và scanner mode trong artifact manifest.

### Bước 6 — Kiểm tra kênh feedback thật

| Test ID | Thao tác | Expected |
| --- | --- | --- |
| PR-01 | PR có 1 rule match | Check summary chỉ đúng file/rule/commit |
| PR-02 | PR không match trên valid scan | “No findings in evaluated scope” |
| PR-03 | Match trên changed line | Annotation/comment nếu kênh hỗ trợ |
| PR-04 | Match ngoài diff | Summary/link, không ép invalid inline |
| PR-05 | Push commit sửa lỗi | Feedback cập nhật, không stale comment |
| PR-06 | Rerun cùng commit | Không tạo duplicate flood |
| PR-07 | Rule severity INFO review-only | Không auto Critical |
| PR-08 | PR fork thiếu publish permissions | Report lack of feedback; no privileged secret leak |

Nếu chỉ có check status và summary, báo đúng **đã kiểm chứng check feedback**; không tự đánh “inline PR review integration PASS”.

### Bước 7 — Kiểm chứng JSON và SARIF khi được hỗ trợ

- JSON parse được và có rule IDs, file paths, messages và diagnostics cần thiết.
- SARIF (nếu xuất) qua JSON/schema validator và đúng version consumer.
- Cùng finding từ fixture xuất hiện đúng **file/line** trong code scanning.
- Empty results không bị coi clean nếu scanner/ruleset/coverage fail.
- Taint trace/nested metadata có bị mất khi convert không?
- Report/sidecar có run ID, commit, ruleset, execution, coverage và checksum?

**Không coi upload response 2xx là đủ**: mở actual code scanning alert để xác nhận mapping.

### Bước 8 — Inject controlled failures

| Test ID | Failure injection | Expected |
| --- | --- | --- |
| FAIL-01 | Ruleset path không tồn tại | `RULESET_FAILED` |
| FAIL-02 | Không thể tải registry rules | `CONFIG_DOWNLOAD_FAILED` |
| FAIL-03 | Ignore nhầm module cần quét | `COVERAGE_GAP` |
| FAIL-04 | JSON bị cắt/malformed | `REPORT_INVALID` |
| FAIL-05 | SARIF upload token 403 | `INGESTION_FAILED` |
| FAIL-06 | Scanner bị timeout/cancel | `ASSESSMENT_INCOMPLETE` |
| FAIL-07 | PR source SHA đổi trước publish | `STALE_RESULT` |
| FAIL-08 | Bot API 429 | Bounded retry, không nhân comments |
| FAIL-09 | Bot post comment với code snippet không tin cậy | Escape và redact |
| FAIL-10 | Ruleset update làm detection đổi | Rule drift ghi riêng |

**Không tạo lỗi thật trên production**; dùng test runner, mock API responses, sandbox repo và controlled timeouts.

### Bước 9 — Test triage và remediation vòng khép kín

1. Một finding mới được ghi `NEEDS_REVIEW`.
2. Reviewer xác nhận TP bằng evidence trong code/fixture.
3. Developer sửa và thêm regression.
4. PR rerun trên **commit có fix**.
5. Rule positive control vẫn hoạt động, finding trên fix path không còn.
6. Finding được mark `FIXED_VERIFIED` theo policy.
7. Reintroduce code sai trong fixture → finding được phát lại.
8. Một FP được ghi evidence, suppression scope hẹp và có review trigger.

**Tái quét không phát alert chưa đủ** nếu rule bị tắt hoặc file bị exclude. Verification cần biết run đã thực hiện đúng phép kiểm.

### Bước 10 — Chốt PoC bằng báo cáo có giới hạn

~~~text
Tool/mode/version:
Ruleset/config revision:
CI provider/event:
Repository fixture + HEAD/base:
Target languages/modules:
PR check feedback: PASS / FAIL / UNKNOWN
Inline annotation/comment: PASS / FAIL / NOT_SUPPORTED / NOT_TESTED
JSON export: PASS / FAIL / NOT_SUPPORTED
SARIF export: PASS / FAIL / NOT_SUPPORTED
SARIF consumer mapping: PASS / FAIL / NOT_TESTED
Failure handling: PASS / FAIL (with test IDs)
Source/secret permissions: PASS / FAIL / NEEDS_REVIEW
FP/TP workflow: verified cases and gaps
Performance: median/p95, workload scope
Decision: SELECT / CONDITIONAL / MORE_POC / REJECT
Owner and next actions:
~~~

Một PoC thành công cần **thử cả điều kiện thất bại**, không chỉ một lần “finding xuất hiện trên PR”. Các mục `NOT_SUPPORTED`/`NOT_TESTED` không được đổi thành PASS.

## 18. Case study: từ một PR có SQL injection candidate đến CI gate tin cậy

### 18.1. Hệ thống giả định

`orders-service` là dự án Java/Spring:

- Một developer mở PR #142 thay đổi `OrderQuery.java`.
- Semgrep chạy trong CI bằng ruleset `R7`.
- CI host có code scanning theo chính sách.
- Issue tracker có một project AppSec và owner mapping tới service.
- Requirement: **new confirmed high finding phải block**, rule review-only không tự block; Semgrep execution/coverage failure phải được báo riêng.

**Không có repository hay scan thật được thực thi trong ví dụ này.**

### 18.2. Phát hiện ban đầu

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = '" +
    customerId + "'";
ResultSet rs = statement.executeQuery(sql);
~~~

Semgrep heuristic báo candidate ở line 42. Reviewer kiểm tra `customerId` đến từ request và không có parameter binding/sanitization phù hợp ở đường này, sau đó xác nhận lỗi thật trên **test fixture**.

Một feedback đã triage:

~~~text
Rule: java-dynamic-sql-review
Finding: SEC-ORDERS-SQL-042
Source: OrderQuery.java:42 at commit abc1234
Raw detector signal: WARNING
Security verdict: CONFIRMED by AppSec review
Priority: HIGH under current project policy
Suggested fix: use prepared statements and add regression
Gate: BLOCK_SECURITY for PR #142
~~~

Không xem reviewer confirmation là thuộc tính mặc định của rule. Nếu chưa có review, phải là `NEEDS_INVESTIGATION` và gate áp policy provisional.

### 18.3. Người viết code sửa đúng

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        // Application authorization still required separately.
    }
}
~~~

Developer thêm test để xác minh query không được nối với untrusted input theo pattern này, đồng thời service test về tenant/owner nếu endpoint đọc dữ liệu nhạy cảm. **Sửa SQLi không tự sửa BOLA**.

### 18.4. Rerun trên commit mới

~~~text
Run A: commit abc1234
  Semgrep R7: completed, correct scope, 1 SQL candidate
  Triage: confirmed high
  Gate: BLOCK

Run B: commit bcd2345
  Semgrep R7: completed, correct scope, SQL candidate absent
  Positive rule fixture: still matches vulnerable example
  Negative fixture: safe query not flagged
  Unit/integration tests: pass
  Gate: ALLOW within evaluated policy scope
~~~

Không thay report Run A bằng Run B; giữ lịch sử. Nếu Run B thiếu report hoặc CLI không tải được R7, không thể dùng `0 findings` để đóng issue. Nếu PR chỉ đổi suppression, cần review **liệu root cause đã sửa hay chỉ bị ẩn**.

### 18.5. Sự cố integration bổ sung

Giả sử sau đó:

~~~text
Run C on commit cde3456:
  Semgrep analysis: VALID, raw JSON contains 2 findings
  SARIF export: VALID
  Upload to code scanning: HTTP 403 (permission denied)
  PR comment bot: HTTP 429 (rate limited)
~~~

Kết luận đúng:

- **Semgrep đã thực hiện phân tích hợp lệ** nếu execution/coverage evidence xác nhận.
- Hai findings **không mất**: nằm ở raw artifact.
- **SARIF ingestion failed** và **PR feedback delayed** là **lỗi tích hợp**.
- Gate bảo mật vẫn phải quyết định theo report hợp lệ và policy, không lấy “UI không thấy alert” làm clean.
- Upload có thể retry bằng credential/quyền hợp lệ, bot phải backoff theo API contract; không yêu cầu chạy lại scanner chỉ để chữa permission.

### 18.6. Sự cố báo cáo rỗng nguy hiểm

Giả sử Run D không tải được ruleset R7, nhưng script:

~~~bash
# PHẢN MẪU: đừng dùng để tạo security pass.
semgrep scan --config ./security-rules . || true
echo "No new security issues"
~~~

Kết luận đúng là **RULESET_NOT_LOADED / ASSESSMENT_INVALID**. Hệ thống phải giữ exit/log, không đưa empty findings vào dashboard, đặt required gate `BLOCK_QUALITY` hoặc quy trình waiver có thẩm quyền. Đây là lỗi **quy trình CI**, không phải finding trên source application.

### 18.7. Bảng chứng minh bản sửa và tích hợp hoạt động

| Case | Expected | Artifact cần giữ |
| --- | --- | --- |
| Vulnerable SQL fixture | Candidate match | Raw JSON, rule ID, file/line |
| Safe prepared query | Không match theo rule expectation | Negative fixture test |
| Full PR head scan đúng SHA | Tool/coverage valid | Run manifest và logs |
| SARIF upload được phép | Code scanning hiện đúng location | SARIF + consumer validation |
| PR push thêm commit | Feedback không stale/duplicate | PR/bot event record |
| Rule loading failure | Gate không pass | Diagnostics/execution record |
| Confirmed high finding | Security gate block | Reviewed case + policy decision |
| Fix commit scanned | Case fixed theo đúng scope | New report + tests |
| SARIF API outage | Findings vẫn còn raw, upload retry | Artifact và API sync ledger |
| FP được review | Narrow suppression hoặc rule tuning | FP evidence + reviewer |

### 18.8. Bài học chính

Một pipeline “tích hợp Semgrep tốt” không chỉ **biết chạy lệnh và in cảnh báo**. Nó phải đảm bảo **feedback đúng PR/revision**, **dữ liệu không bị rò**, **report máy đọc được khi được hỗ trợ**, **lỗi công cụ không thành false clean**, **FP/TP được quản lý riêng** và **việc sửa được tái xác minh trong build phù hợp**.

## 19. Bài tập tình huống và lời giải gợi ý

Các tình huống đều dùng **source/test accounts và hệ thống giả định**. Với mỗi tình huống, hãy trả lời: **(1) Semgrep có thực thi hợp lệ không? (2) PR/report feedback có đúng nghĩa không? (3) Nên xử lý kỹ thuật hoặc quy trình thế nào?** 

### Tình huống A — PR xanh vì scanner không được cài

Runner báo `semgrep: command not found`, nhưng script có `|| true`; PR status “Security passed”.

**Gợi ý:** `TOOL_SETUP_FAILED`, không có kết luận bảo mật. Lưu original exit/diagnostics, pin CLI version và required gate; sửa runner, chạy lại. Không để thiếu scanner thành zero findings.

### Tình huống B — Lệnh `semgrep ci` cần token chưa có

PR từ fork không có Semgrep platform token; CI mode không thể hoàn tất.

**Gợi ý:** Kiểm tra event, plan, authentication và fallback **được phê duyệt** như local scan với ruleset tương đương khi phù hợp. Không cấp cloud token mạnh vào untrusted fork. Báo rõ **khác nhau về coverage/policy** giữa hai mode.

### Tình huống C — JSON có `results: []` nhưng rule pack invalid

Collector thấy mảng rỗng, còn stderr cho thấy syntax error trong ruleset.

**Gợi ý:** `RULESET_FAILED/ASSESSMENT_INVALID`. Không coi rỗng là clean. Rule maintainer sửa config, test positive rule fixture, rồi chạy lại với đúng revision.

### Tình huống D — Semgrep trả non-zero vì cảnh báo theo policy

CLI báo finding tại file đang sửa và exit khác zero theo cấu hình. Bot gửi issue “Semgrep crashed”.

**Gợi ý:** Phải đọc documented exit semantics của version/mode. Nếu scan hoàn tất và non-zero do finding, đây là **security policy signal**, không phải engine crash. Triage candidate và gate theo policy.

### Tình huống E — Rule thông tin làm mọi PR bị chặn

Một heuristic `INFO` chỉ tìm `findById` nhưng pipeline đánh tất cả thành Critical.

**Gợi ý:** Sai mapping severity/verdict. Chia **review-only** và **blocking verified rules**, bổ sung negative fixtures, theo dõi FP. Một match pattern chưa chứng minh BOLA.

### Tình huống F — SARIF có tên file nhưng sai đường dẫn

`results.sarif` dùng `/workspace/pr142/src/X.java`; code scanning không thể mở file.

**Gợi ý:** SARIF parse success không bằng location fidelity. Dùng **repo-relative artifact URI** theo host contract, gắn đúng commit, test một finding trên changed line thực.

### Tình huống G — JSON được đổi đuôi thành SARIF

Pipeline tải Semgrep JSON rồi rename `semgrep.json` → `semgrep.sarif` để upload.

**Gợi ý:** Đổi tên không chuyển schema. Cần native `--sarif` **nếu được hỗ trợ ở phiên bản/mode** hoặc converter chuẩn đã test; không giả mạo `runs/results`.

### Tình huống H — Không có inline PR comment

Semgrep JSON có finding, check job pass execution nhưng không có comment ở PR. Team kết luận scanner không phát hiện gì.

**Gợi ý:** Phân biệt **scanner result** với **feedback delivery**. Kiểm tra connector/app/plan, bot token, path/diff, upload SARIF. Có thể dùng check summary nếu inline comment không có; không xóa finding.

### Tình huống I — Code scanning UI trống vì SARIF upload 403

Scanner chạy đúng và raw JSON có hai findings; upload action không đủ quyền.

**Gợi ý:** `REPORT_INGESTION_FAILED`, không phải “Semgrep sạch”. Kiểm tra token/`security-events`, trust boundary của fork, artifact storage và retry có kiểm soát. Không nâng quyền vô điều kiện.

### Tình huống J — Comment nằm ngoài PR diff

Rule match line 120 trong file không thay đổi, PR host từ chối inline comment.

**Gợi ý:** Không suy finding invalid; chọn **summary/link** hoặc code scanning alert nếu phù hợp. Không tự đổi line thành một dòng khác để ép comment. Ghi `ANNOTATION_UNAVAILABLE_FOR_LOCATION`.

### Tình huống K — Rebase tạo 20 comment trùng

Author rebase PR; Semgrep lại phát 5 findings với line numbers đổi. Bot tạo 5 comments mới mỗi lần.

**Gợi ý:** Dùng canonical fingerprint/semantic location và PR feedback idempotency; update/stale old comments. Test rename, line shift, rerun, rebase. Không dùng `path:line` làm identity duy nhất.

### Tình huống L — Scanner rớt module Java mới

Project thêm `payments`, nhưng config chỉ quét `api` và `domain`. Semgrep báo zero new alerts.

**Gợi ý:** `COVERAGE_PARTIAL`; đừng ghi “repository safe”. So module inventory và matched files; cập nhật config/scopes rồi rerun.

### Tình huống M — PR diff-only bị trình bày là full scan

Semgrep được cấu hình quét changed files, check summary ghi “No vulnerabilities in repository”.

**Gợi ý:** Sai phạm vi phát biểu. Chỉ nói `NO_NEW_ALERTS_IN_EVALUATED_CHANGED_FILES`; full scan hoặc tests khác có lịch/gate riêng.

### Tình huống N — Issue biến mất vì ruleset thay đổi

Run A với ruleset R7 báo 8 issues; Run B với R8 báo 3. Không có code fix.

**Gợi ý:** Rule drift, coverage hoặc suppressions có thể thay; không mark 5 findings fixed. So rule IDs/config, positive fixtures và reports theo source revision.

### Tình huống O — Suppression rộng thay vì sửa lỗi

Developer bỏ toàn file vào ignore để tránh một SQL injection confirmed trong PR.

**Gợi ý:** Không phải khắc phục. Review ignore/rule policy, kiểm tra coverage regression, enforce CODEOWNERS/required security checks; sửa SQL và retest.

### Tình huống P — Một `nosemgrep` comment không có reviewer

PR thêm inline suppression cạnh một pattern command execution candidate, message “false positive” mà không evidence.

**Gợi ý:** Kiểm tra syntax/semantics theo Semgrep version, yêu cầu FP rationale + reviewer + scope. Không để comment tự biến một finding thật thành accepted risk.

### Tình huống Q — Rule FP trên prepared statement

Semgrep heuristic báo `Statement.executeQuery` ở code dùng parameter binding trong một wrapper đúng.

**Gợi ý:** Có thể FP của rule sau source review. Tạo negative fixture, tune pattern/taint modeling và narrow suppression nếu cần; không tắt mọi SQL injection rules.

### Tình huống R — Rule không phát hiện BOLA nhưng integration test thấy lỗi

Semgrep không báo `findById` vì custom repository wrapper; API test cho B đọc dữ liệu A.

**Gợi ý:** Semgrep có **false negative/model gap** đối với use case. Confirm runtime issue theo fixture; cập nhật rule coverage, phối hợp CodeQL/integration/DAST. Không gọi “Semgrep pass” là security proof.

### Tình huống S — Report mới bị ghi đè bởi artifact cũ

PR #142 có run 051 fail; collector lấy `results.json` từ cache run 048 trước đó rồi báo 0 alerts.

**Gợi ý:** `STALE_REPORT / PROVENANCE_MISMATCH`. Gắn run ID/commit hash, isolate workspace, validate output checksum và timestamp. Chặn gate khi thiếu report đúng run.

### Tình huống T — Bot bị rate limit khi đăng bình luận

Semgrep có 100 candidates ở một PR; bot đăng 100 comments ngay và nhận HTTP 429.

**Gợi ý:** Dùng summary/batching, backoff theo API, retry hữu hạn/idempotent, tránh spam. Raw findings vẫn còn; `PR_FEEDBACK_DELAYED` khác `SCAN_FAILED`.

### Tình huống U — Token bị lộ trong finding message

Semgrep phát hiện hardcoded credential; bot đưa nguyên line chứa token vào public PR comment.

**Gợi ý:** Đây là lỗi integration về **data handling**. Redact evidence, giới hạn quyền artifact/comment và tiến hành revoke/rotate credential theo quy trình nếu thật. Đừng lặp lại secret trong tracker.

### Tình huống V — PR từ fork được cấp token admin

Một workflow chạy code PR từ fork và có token upload code scanning/issue write quyền rộng.

**Gợi ý:** Vi phạm trust boundary. Tách untrusted scan và privileged publisher, giảm permissions, review workflow event và artifact integrity. Không cấp token mạnh chỉ để “chạy đúng mọi PR”.

### Tình huống W — Scanner không hỗ trợ syntax mới

Một file Java dùng cú pháp mới bị parser bỏ qua; JSON không có finding và `errors` có warning.

**Gợi ý:** `PARTIAL_ANALYSIS`, kiểm tra tool/language version support, rule/engine updates và inventory. Không suy file đó sạch; công bố gap.

### Tình huống X — Commit chứa fix nhưng scanner không quét đúng SHA

PR đã push bản sửa, CI retest trên synthetic merge commit cũ và báo issue biến mất.

**Gợi ý:** Cần provenance/expected head/merge identities, xác nhận checkout và report đúng artifact; không gọi `FIXED_VERIFIED` khi scan không khớp.

### Tình huống Y — Semgrep finding và CodeQL finding giống title

Hai công cụ cùng nhắc SQL injection ở `OrderQuery`, bot tự gộp không kiểm tra source/sink.

**Gợi ý:** Giữ two raw observations và related locations; hợp nhất **canonical finding** chỉ sau root-cause review. Không gộp mọi alert có cùng rule category.

### Tình huống Z — PR check “successful” nhưng gate không đọc artifact

CI step chạy Semgrep với `continue-on-error`, upload artifact thành công và required job đánh SUCCESS, nhưng không kiểm tra JSON/ruleset.

**Gợi ý:** Đây là **security assurance workflow defect**. Thêm mandatory gate đọc **original outcome, valid report, scope và findings policy**. Một `success` của CI không phải security verdict.

## 20. Checklist tích hợp Semgrep PR và xuất báo cáo

### 20.1. Chuẩn bị và threat model

- [ ] Xác định repository, languages, modules và rule coverage dự kiến.
- [ ] Có chủ sở hữu scanner/ruleset, CI workflows và quy trình triage.
- [ ] Phân biệt `semgrep scan` với `semgrep ci` theo mode/version/plan thực.
- [ ] Chốt kênh feedback bắt buộc: **CI check, annotations, comments, code scanning hay portal**.
- [ ] Có danh sách **MUST/SHOULD** cho JSON/SARIF và issue tracking.
- [ ] Có cấu hình ruleset được review, stable IDs và positive/negative fixtures.
- [ ] Ghi phương án cho source code, secrets, artifacts, retention và PR forks.
- [ ] Không dựa trên thông tin quảng cáo để khẳng định tính năng đã hỗ trợ.

### 20.2. CI runner và nguồn dữ liệu

- [ ] CLI/container version và rulepack revision được pin/ghi nhận.
- [ ] CI checkout đúng head/base/merge commit theo policy.
- [ ] Runner có quyền tối thiểu, không expose secret mạnh cho PR không tin cậy.
- [ ] Expected file/module/language inventory được ghi và đối chiếu.
- [ ] `.semgrepignore`/include/exclude patterns được review.
- [ ] Config/rule load failures và parser warnings được xử lý đúng.
- [ ] Có timeout, memory budget và chẩn đoán cancelled/skipped jobs.
- [ ] Process exit status được lưu **trước** khi tiếp tục thu artifacts.
- [ ] Không có logic `scanner failed ⇒ results=[] ⇒ PASS`.
- [ ] Required gate cuối không bị vô hiệu bởi `continue-on-error`.

### 20.3. PR feedback

- [ ] Check summary ghi scanner, version, ruleset, commit, coverage và findings.
- [ ] New findings được phân biệt với pre-existing alerts theo baseline xác thực.
- [ ] Rule/file/line được map vào **đúng source revision**.
- [ ] Nếu inline comment không hỗ trợ/không thuộc diff, dùng summary/link.
- [ ] PR update/rebase/rerun không tạo duplicate comments.
- [ ] Feedback stale của commit cũ được đánh dấu/giải quyết.
- [ ] Có phân biệt raw candidate, confirmed TP, FP và needs investigation.
- [ ] Severity của rule không bị tự chuyển thành CVSS/priority cuối.
- [ ] Suppression có evidence/reviewer và không tắt toàn rule ngoài chủ ý.
- [ ] Bot xử lý API permission/429/timeout và không đăng secrets.

### 20.4. JSON/SARIF và artifact integrity

- [ ] Xác minh format native mà version/mode thực sự hỗ trợ.
- [ ] JSON report tồn tại, parse được và có schema/keys phù hợp.
- [ ] Nếu cần SARIF, producer/adapter xuất đúng **SARIF 2.1.0** cho consumer.
- [ ] Không đổi đuôi JSON thành `.sarif` mà không chuyển schema.
- [ ] Rule IDs, locations, messages, severity và paths được bảo toàn khi chuyển.
- [ ] Consumer/code scanning hiển thị đúng file/dòng của test fixture.
- [ ] SARIF upload status độc lập với Semgrep scan status.
- [ ] Report thuộc đúng CI run/source commit, không lấy workspace cache cũ.
- [ ] Có run manifest/sidecar cho execution, coverage, ruleset và exclusions.
- [ ] Empty `results: []` chỉ được gọi no findings sau validity checks.
- [ ] Report bị cắt/missing/malformed được báo `REPORT_INVALID/MISSING`.
- [ ] Taint/codeflow/evidence thiếu khi convert được ghi là limitation.
- [ ] Report/PR comments không tiết lộ secret, private code hoặc PII.

### 20.5. Gate và vòng đời findings

- [ ] Assessment quality gate độc lập với security severity gate.
- [ ] CLI non-zero do findings khác tool crash được phân biệt.
- [ ] Có policy rõ khi scan failed, partial, complete, not scheduled.
- [ ] Có policy cho review-only findings và untriaged urgent signals.
- [ ] Confirmed vulnerabilities được giữ dù SARIF upload thất bại.
- [ ] FP không đồng nghĩa risk accepted; accepted risk không đồng nghĩa fixed.
- [ ] Risk acceptance có risk owner, scope, controls, expiry và approval.
- [ ] Scanner outage waiver không thay cho risk acceptance của lỗi thật.
- [ ] Canonical finding ID không chỉ dựa `file:line`.
- [ ] Không auto-close issue vì scanner không quét được lần sau.
- [ ] Rerun đúng fix commit/ruleset/coverage và regression trước `FIXED_VERIFIED`.
- [ ] Có escalation owner khi issue hoặc scanner outage vượt SLA.

### 20.6. Reliability và vận hành

- [ ] Đo median/p95 scan latency với workload thực/fixture đại diện.
- [ ] Đo scanner completion và valid coverage riêng.
- [ ] Đo SARIF upload success và PR feedback delivery riêng.
- [ ] Có retry/backoff hữu hạn cho API/rule downloads khi phù hợp.
- [ ] Không nhân đôi scan/comments/tickets khi retry.
- [ ] Có kiểm thử failure-path và incident/runbook cho lỗi scanner.
- [ ] Có review khi Semgrep CLI/engine/config/schema được nâng phiên bản.
- [ ] Có lịch full scan nếu PR scan theo diff không bao phủ hết.
- [ ] Có dữ liệu để xác định rule FP/FN và coverage gaps.
- [ ] Có khả năng export/migration findings khi đổi platform.

## 21. Tài liệu tham khảo và lưu ý theo phiên bản

Các nguồn sau dùng để xác minh **chi tiết câu lệnh và tính năng** trong quá trình triển khai. Phải đọc bản tài liệu phù hợp **phiên bản, chế độ, license/plan và CI platform thực tế**. Không có scan hoặc thao tác trên repository thật nào được thực hiện khi soạn bài:

1. [Semgrep Documentation](https://semgrep.dev/docs/) — kiến trúc sản phẩm, rule authoring, running scans, integrations.
2. [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) — kiểm tra flags `--config`, `--json`, `--sarif`, `--output` và exit semantics theo bản pin.
3. [Semgrep — Running scans](https://semgrep.dev/docs/running-rules) — đọc cách dùng rules/modes, nơi cần xác minh syntax theo phiên bản.
4. [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — định nghĩa rule IDs, patterns, severities.
5. [Semgrep — Rule testing](https://semgrep.dev/docs/writing-rules/testing-rules) — positive/negative fixtures và kiểm tra rule quality.
6. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — jobs/steps, conditions, permissions, artifacts.
7. [GitHub — Uploading SARIF to Code Scanning](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github) — tiêu chí SARIF ingestion, repository/commit và permissions.
8. [GitHub — Code scanning](https://docs.github.com/en/code-security/code-scanning) — alerts, code-scanning UI, automation và quy trình review.
9. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — chuẩn dữ liệu `runs`, `rules`, `results`, `locations`, fingerprints.
10. [GitLab CI/CD](https://docs.gitlab.com/ci/) — pipelines, jobs, artifacts, merge requests.
11. [GitLab security scanner integration](https://docs.gitlab.com/development/integrations/secure/) — các ràng buộc về report schema (cần xác minh theo phiên bản GitLab).
12. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — stage, agents, artifact archive và build status.
13. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — cơ sở để review root cause và xác minh findings SAST.
14. [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — ground truth yêu cầu bảo mật, nhất là logic quyền và input validation.
15. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — bổ sung DAST và kiểm chứng behavior trên môi trường được phép.
16. [NIST Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) — kiểm soát phát triển phần mềm an toàn, quản trị bằng chứng và khắc phục.

**Ghi chú quan trọng về tài liệu:** API/CLI options, support cho JSON/SARIF, PR comments/annotations, diff-aware findings, cloud integrations và việc xử lý suppressions có thể khác theo version, mode, subscription và host. **“Khi được hỗ trợ” là điều kiện phải kiểm chứng bằng PoC**, không phải bảo đảm mặc định cho mọi cách cài Semgrep. Những workflow snippets có `PINNED_SHA` hoặc script placeholders chỉ trình bày kiến trúc và **không chạy độc lập**.

## Ghi nhớ

**Tích hợp Semgrep vào pull request là đưa một tín hiệu SAST có thể xác minh đến đúng developer, đúng commit và đúng lúc.** Trước tiên chọn rõ chế độ **`semgrep scan` hoặc `semgrep ci`**, phiên bản/engine, ruleset, scope, quyền CI và kênh phản hồi cần có. Kết quả có thể hiển thị qua **CI check summary, code-scanning annotation/SARIF, PR comment, Semgrep platform hoặc tracker** tùy khả năng tích hợp đã kiểm chứng—**không tự mặc định có tất cả**. Khi được hỗ trợ, hãy xuất **JSON/SARIF**, giữ **raw artifacts và sidecar metadata**, đối chiếu rule ID, file/line, source revision và bảo vệ secrets. **Một rule match chưa phải TP; một file `results: []` chưa phải bằng chứng an toàn; một PR check xanh chưa bảo đảm scanner đã chạy hợp lệ.** CI gate phải tách **scanner execution, coverage, security finding, FP/TP, risk acceptance và release decision**, không che tool errors, không tự đóng finding khi scan thiếu, và chỉ gọi **FIXED_VERIFIED** khi bản sửa được kiểm tra lại bằng phép thử phù hợp trên đúng source/artifact.
