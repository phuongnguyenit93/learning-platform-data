# Thu thập báo cáo, trạng thái và bằng chứng trong pipeline

Một pipeline DevSecOps có thể chạy Semgrep, CodeQL và OWASP ZAP mỗi lần merge. Dashboard hiển thị `SAST: PASS` và `DAST: 0 alerts`. Nhưng khi nhóm cần kiểm tra lại một release, không ai biết CodeQL đã phân tích đúng commit hay chưa, ZAP có đăng nhập vào ứng dụng không, file JSON gốc đã được giữ ở đâu, hoặc vì sao một bước quét bị timeout mà CI vẫn xanh. Đó không chỉ là lỗi lưu trữ: pipeline đã **đánh đồng “lệnh đã được gọi”, “phân tích hoàn tất”, “không tìm thấy cảnh báo” và “đạt chính sách bảo mật”**.

Trong module **DEVSECOPS_SAST_DAST**, ta phân biệt **SAST** (phân tích mã nguồn/artifact với những công cụ như **Semgrep, CodeQL**) và **DAST** (quan sát ứng dụng đang chạy với **OWASP ZAP**) để nhận diện, xác minh và xử lý các lỗ hổng. Bước thu thập báo cáo trong CI/CD không đơn thuần gom mọi file `*.json` vào một nơi: nó phải bảo toàn **kết quả gốc, trạng thái thực thi, phạm vi, phiên bản công cụ, độ bao phủ, bằng chứng kiểm thử và quyết định quality gate**, đồng thời không làm phát tán thông tin xác thực hoặc dữ liệu cá nhân.

Bài thuộc chương **Tích hợp CI/CD** và đi từ thiết kế dữ liệu, chuẩn hóa trạng thái, cơ chế thu artefact dù job thất bại, ví dụ workflow đến tiêu chí xác minh, điều tra kết quả mâu thuẫn và bài tập. Tất cả ví dụ dùng repository, hostname, tài khoản và dữ liệu giả; script hoặc workflow được ghi rõ khi mang tính minh họa, không tự nhận là đã chạy trên một dự án thật.

> **Nguyên tắc:** không thể kết luận “an toàn” chỉ vì file báo cáo rỗng. Một lượt kiểm thử chỉ có giá trị khi pipeline ghi lại **đã kiểm tra đối tượng nào, bằng cách nào, công cụ có chạy đủ không, phần nào chưa được thử và bằng chứng nào cho phép kiểm toán lại kết luận**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **raw report**, **execution log**, **run status**, **coverage evidence**, **normalized findings** và **decision summary** trong pipeline.
2. Thiết kế run ID, đường dẫn artefact và metadata liên kết **source commit, build digest, deployed service, scanner/rule version, CI job và phạm vi kiểm tra**.
3. Thu file Semgrep JSON, CodeQL SARIF, ZAP JSON/HTML và log thực thi bằng cơ chế **always-run/finally**, không nhầm file lỗi với file báo cáo hợp lệ.
4. Mô hình hóa riêng **kết thúc lệnh**, **độ hoàn chỉnh phân tích**, **finding security**, **quality gate** và **kết quả phát hành**.
5. Ghi các tín hiệu SAST về parse/extraction, các tín hiệu DAST về authentication canary, HTTP route, role, session, scan mode và application health.
6. Tạo manifest/checksum và lớp dữ liệu đã che thông tin nhạy cảm, phân quyền kho artefact theo loại dữ liệu và thời hạn giữ.
7. Đọc các ca khó: `0 alerts` do scan thiếu quyền, CodeQL database cũ, scanner timeout, output không parse, scan có finding nhưng exit code bằng 0.
8. Đề xuất quality gate và báo cáo có thể kiểm tra lại để tích hợp **Semgrep, CodeQL, ZAP** một cách an toàn vào CI/CD.

## 2. Những thứ cần thu trong một lượt kiểm thử

### 2.1. Tách sáu loại thông tin

| Loại thông tin | Vai trò | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Raw report** | Dữ liệu tool xuất, giữ nguyên theo lần chạy | Semgrep JSON, CodeQL SARIF, ZAP JSON | Sửa file gốc để loại cảnh báo không thích |
| **Execution log/status** | Lệnh chạy ở đâu, khi nào, kết thúc thế nào | Exit status, stderr, timeout, killed, pipeline outcome | Coi status 0 là không có finding |
| **Provenance/config** | Đối tượng và phương pháp phân tích | Commit, image digest, tool version, query pack, config hash | Chỉ ghi “latest” thay vì version thực |
| **Coverage/validity** | Scan đã đến đúng module, route và sink chưa? | CodeQL extraction; DAST auth/health/route matrix | “ZAP không báo” dù chỉ thấy login |
| **Finding/triage** | Đường nghi vấn và kết luận sau review | Rule ID, source/sink, confidence, owner, false positive | Xóa raw khi đóng false positive |
| **Decision summary** | Kết quả theo quality gate được phê duyệt | PASS, BLOCK, INCOMPLETE, APPROVED_EXCEPTION | Trộn trạng thái release với status tool |

**Một finding được xác nhận có thể xuất hiện trong một run hoàn tất kỹ thuật.** Ngược lại, **một run có 0 findings có thể bị vô hiệu vì tool không phân tích được đầu vào**. Hai kết luận này không mâu thuẫn: chúng nằm trên các trục khác nhau.

### 2.2. Sơ đồ nguồn và sản phẩm dữ liệu

```mermaid
flowchart TD
    A[Source commit / approved deployment] --> B[Run plan + scope + pinned tools]
    B --> C[SAST: Semgrep / CodeQL]
    B --> D[DAST: staging + ZAP]
    C --> E[Raw SAST files + extraction/parse logs]
    D --> F[Raw ZAP files + auth/health/coverage evidence]
    E --> G[Trusted artifact collector]
    F --> G
    G --> H[Restricted raw storage + manifest]
    H --> I[Redact and normalize findings + coverage]
    I --> J[Policy evaluator / triage]
    J --> K[Release gate + summary + evidence links]
    G --> L[Cleanup / retention / access audit]
```

Đường `raw → derived → decision` chỉ là **quy trình thông tin**. Quyết định của reviewer có thể đến sau khi job CI kết thúc, hoặc một finding mới có thể được xác minh bằng integration test bổ sung. Pipeline cần cho phép **liên kết bằng chứng về cùng run** thay vì tạo ra một con số cố định không thể cập nhật có lịch sử.

### 2.3. Ba câu hỏi phải trả lời khi thấy `PASS`

1. **Tool pass?** Scanner có hoàn tất công việc theo plan, output hợp lệ và không bị hủy?
2. **Coverage pass?** Đúng nguồn mã hoặc ứng dụng đang chạy đã được kiểm tra, các preconditions như auth/fixture và build đã đạt?
3. **Security policy pass?** Các finding được phát hiện, triage và ngoại lệ có thẩm quyền có đáp ứng ngưỡng phát hành?

Việc dùng một biến boolean `security_pass=true` cho cả ba câu hỏi làm mất thông tin. Nên biểu diễn chúng bằng các trường/trạng thái tách biệt và đưa ra một **final gate** có rationale.

## 3. Định danh run và truy xuất bản mã, bản triển khai

### 3.1. Một run ID không nên phụ thuộc vào tên file “latest”

Một lượt kiểm tra nên có ID ổn định, ví dụ `sec-retest-2026-demo-014`, liên kết với pipeline/job ID, service và release. Tên không được chứa token, mật khẩu hoặc PII.

Một bản báo cáo chỉ lưu ở `reports/latest/zap.json` có nguy cơ bị ghi đè vào lần chạy tiếp theo; không thể dùng URL `latest` để chứng minh kết quả ở một thời điểm trước. Dùng **immutable object ID / versioned object key / run-specific path**, theo khả năng của kho.

### 3.2. Metadata cần đi cùng từng scanner

| Thuộc tính | Với SAST | Với DAST |
| --- | --- | --- |
| Đối tượng | Repository + full commit SHA + module scope | Deployment/image digest + config revision + host |
| Thời điểm | Scan start/end UTC | Deploy verification + scan start/end UTC |
| Công cụ | Semgrep/CodeQL version | ZAP version/add-ons/profile |
| Rule/test config | Ruleset, query-pack, excludes, build mode | Plan, context, mode, route exclusion, rate |
| Auth | Không luôn cần; quyền đọc repository | User/role/tenant/session canary |
| Độ bao phủ | File/module/language extraction/parse | Method/route/role/fixture/workflow/state |
| Lỗi | Parser failure, build/extractor, config/timeout | 401/403/404/login, unhealthy, 429, scanner abort |
| Artefact | JSON/SARIF/logs | JSON/HTML/XML theo profile, sanitized History |
| Đối chứng | Source-to-sink review, code tests | Valid request baseline, response/content/state |

Trong DAST, **commit repo không tự chứng minh target deployment chạy commit đó**. Khi có CI/CD và deployment bất biến, nên ghi liên kết `source commit → build ID → image/artifact digest → staging deployment → ZAP request/run`. Với rolling updates, cần biết các replica hoặc route nào đã được nâng cấp; một API version endpoint đơn lẻ có thể không đại diện toàn bộ fleet.

### 3.3. Đơn vị thời gian và độ tin cậy

Ghi UTC theo ISO 8601 có offset, ví dụ `2026-12-07T06:00:00Z`, và thời gian cho **từng scanner**, **khoảng phiên DAST hợp lệ** và **thời điểm tạo báo cáo**. Không tự giả định timestamp sửa file sau khi copy là thời điểm kết quả được tạo.

Nếu các máy thiếu đồng bộ thời gian, cần ghi hạn chế khi đối chiếu trace giữa runner/proxy/backend. Điều đó quan trọng khi finding được quan sát trước lúc phiên hết hạn hoặc trong đợt thay đổi image.

### 3.4. Ví dụ run metadata (giá trị minh họa)

```yaml
schema_version: "security-run-v1"      # Lược đồ nội bộ ví dụ
run_id: "sec-retest-2026-demo-014"
pipeline_run: "ci-job-demo-501"
service: "orders-api"
source_commit: "<full-commit-sha>"
build_digest: "<immutable-image-digest>"
environment: "staging-isolated"
deployment_verified: false            # Chỉ đổi true sau khi xác minh
started_at_utc: "2026-12-07T06:00:00Z"
ended_at_utc: "2026-12-07T06:20:00Z"
scope:
  repositories: ["orders-api"]
  modules: ["service/orders"]
  approved_hosts: ["orders.staging.example.test"]
  excluded_targets: ["external-idp", "real-payment"]
scanners:
  semgrep:
    version: "<captured-cli-version>"
    config_digest: "<sha256-of-rules-config>"
  codeql:
    version: "<captured-cli-version>"
    query_pack: "<exact-version-or-digest>"
  zap:
    version: "<captured-version-and-relevant-addons>"
    plan_digest: "<sha256-of-zap-plan>"
    mode: "passive-and-targeted-approved-checks"
evidence_manifest: "evidence-files.yml"
```

Đừng dùng các giá trị ví dụ này làm **chứng cứ một lần quét đã chạy**. Pipeline thật phải lấy version, digest, thời điểm và trạng thái từ hệ thống tương ứng. Trường chưa xác định nên ghi `UNKNOWN/NOT_CAPTURED` và nêu nguyên nhân, không ước đoán.

## 4. Thiết kế thư mục và kho artefact trong CI/CD

### 4.1. Phân loại artefact trước khi upload

Một cấu trúc trên runner (chỉ là ví dụ tổ chức dữ liệu):

```text
evidence/
  run-metadata.yml
  raw-restricted/
    semgrep.raw.json
    codeql.raw.sarif
    zap.raw.json
    semgrep.exec.log
    codeql.exec.log
    zap.exec.log
  status/
    scanners.json
    dast-preflight.json
    coverage.json
    postflight.json
  derived/
    findings.redacted.json
    coverage.summary.json
    release-gate.json
  manifest/
    evidence-files.yml
```

**Tên `raw-restricted` không tự làm thư mục an toàn.** Workspace có thể bị tải lên như artefact CI mà mọi contributor trong repository đều xem được. Việc thực sự bảo vệ phải dựa vào **quyền kho, mã hóa, secret handling, egress, object retention và access audit**.

### 4.2. Nguyên tắc ba vùng

| Vùng | Ai nên xem | Nội dung | Cách xử lý |
| --- | --- | --- | --- |
| **Raw restricted** | Scanner operator/security reviewer có quyền | JSON/SARIF/HTTP history/log chưa redaction | Mã hóa, ACL chặt, TTL phù hợp, truy cập có log |
| **Technical sanitized** | Developer/owner được giao | Finding với rule, code path, trace đã che token | Phiên bản hóa và liên kết tới raw |
| **Executive/release** | Release owner/auditor được cấp quyền | Gate status, coverage, rủi ro, owner, links | Không cần raw cookie/request body |

Một file ZAP session/HAR có thể chứa `Cookie`, `Authorization`, CSRF token, reset link, thông tin người dùng và dữ liệu từ API. Không mặc định giữ **toàn bộ HTTP traffic** lâu như một bảng thống kê finding. Nếu không có nhu cầu cần thiết, thu **ít hơn tại nguồn** hoặc chỉ giữ những request đã xử lý nhạy cảm.

### 4.3. Không ghi đè raw bằng bản đã chuẩn hóa

Khi CI tạo `semgrep.raw.json` rồi chuyển thành `findings.redacted.json`:

- raw giữ đúng bytes do công cụ sinh ra, nếu được phép lưu;
- derived có version của parser/normalizer và **tham chiếu đến raw ID**;
- lý do loại bỏ/redact những trường nhạy cảm được ghi theo policy;
- nếu sửa bug trong normalizer, tạo **derived revision mới**, không giả vờ raw đã thay đổi;
- khi raw hết retention, ghi trạng thái xoá đúng hạn; đừng tiếp tục hiển thị link hỏng như vẫn có file.

Nếu raw chứa secret đã bị đăng công khai, xử lý như **sự cố dữ liệu** trước: giới hạn truy cập, revoke/rotate theo policy, rà các bản sao; không tiếp tục phân phối chỉ vì “cần bằng chứng”.

## 5. Mô hình trạng thái: đừng để exit code quyết định toàn bộ câu chuyện

### 5.1. Bốn trục độc lập

```text
Execution:
  NOT_STARTED | RUNNING | COMPLETED | FAILED | TIMED_OUT | CANCELLED

Analysis validity:
  VALID | PARTIAL | INVALID | UNKNOWN

Security findings:
  NONE_OBSERVED | FINDINGS_PRESENT | NOT_EVALUATED

Policy decision:
  PASS | BLOCK | NEEDS_REVIEW | INCOMPLETE | APPROVED_EXCEPTION
```

Đây là **taxonomy nội bộ minh họa**; tên enum có thể khác theo tổ chức. Điểm quan trọng là mỗi trạng thái được tính từ bằng chứng thích hợp. Ví dụ `Execution=COMPLETED, Analysis=VALID, Findings=FINDINGS_PRESENT, Gate=BLOCK` hoàn toàn hợp lý. `Execution=COMPLETED, Analysis=PARTIAL, Findings=NONE_OBSERVED, Gate=INCOMPLETE` cũng hợp lý.

### 5.2. Vì sao exit code là tín hiệu cần thiết nhưng chưa đủ?

Exit code phản ánh **quy ước của lệnh và tham số đã chạy**. Một scanner có thể:

- trả 0 dù có findings nếu chế độ chạy chỉ xuất report;
- trả nonzero khi phát hiện findings vì có cấu hình fail-on-findings;
- trả nonzero do lỗi parse/config/timeout/connection;
- tạo một file partial trước khi bị kill;
- kết thúc mà scan scope thực tế bị thu hẹp hoặc phiên DAST đã hết hạn.

Vì vậy phải ghi **raw process exit code** bên cạnh thông tin **vì sao tool chọn exit code đó**, cùng file có thể parse và dữ liệu coverage. Không tự áp quy tắc chung “0 = safe; 1 = vulnerability” cho mọi tool/version/mode.

### 5.3. Ma trận ví dụ

| Quan sát | Trạng thái chính xác hơn | Gate có thể xử lý |
| --- | --- | --- |
| Semgrep completed, JSON parse được, có 3 findings | `VALID + FINDINGS_PRESENT` | Triage/ngưỡng severity/risk |
| Semgrep không parse được config, file report rỗng | `INVALID + NOT_EVALUATED` | INCOMPLETE/BLOCK |
| CodeQL SARIF 0 results, extraction đủ planned modules | `VALID + NONE_OBSERVED` trong query/scope | Cần policy/coverage khác trước PASS |
| CodeQL SARIF 0 results nhưng database từ commit cũ | `INVALID FOR TARGET REVISION` | Không dùng để đánh giá fix |
| ZAP 0 alerts nhưng /api/me trả login HTML | `AUTH_FAILURE / PARTIAL_COVERAGE` | INCOMPLETE |
| ZAP alerts nhưng healthy/auth valid | `VALID + FINDINGS_PRESENT` | Triage và ưu tiên |
| ZAP abort vì target unhealthy | `PARTIAL/ABORTED_HEALTH` | Stop, giữ diagnostic, rerun |
| Raw upload lỗi nhưng scan hoàn tất | `EVIDENCE_CAPTURE_FAILED` | Chưa thể coi audit-ready |
| Redaction thất bại, raw có token | `DATA_HANDLING_BLOCKED` | Cô lập, không publish derived |

Không nên “sửa” gate bằng cách đổi mọi lỗi thành `WARN`. Nếu chính sách cho phép exception có thời hạn, cần **approver, phạm vi, biện pháp bù, lý do và ngày xem lại**.

## 6. Thu kết quả Semgrep: JSON, exit status và trường hợp chạy lỗi

### 6.1. Ví dụ lệnh xuất JSON có định danh

Giả sử repository lab có bộ rule được kiểm soát tại `.semgrep/security.yml`. Một bước CI có thể yêu cầu tool tạo JSON:

```bash
# Minh họa trong repo được phép. Ruleset cần tồn tại và được xác minh.
semgrep scan \
  --config .semgrep/security.yml \
  --json \
  --output evidence/raw-restricted/semgrep.raw.json \
  .
```

Trước bước này runner đã phải tạo đúng **vùng tạm có quyền phù hợp**, ghi source commit, Semgrep version, ruleset version/digest và scan target. Một command “đẹp” nhưng lỗi vì không có rule hoặc parse fail vẫn không tạo được kết luận bảo mật. Không giả định mọi bản Semgrep có cùng exit behavior trong mọi mode/flag; phải kiểm tra version của tổ chức.

### 6.2. Bắt exit code thực mà vẫn có bước collector

Một shell script có thể chụp process status **trước khi các lệnh tiếp theo làm thay đổi giá trị `$?`**:

```bash
#!/usr/bin/env bash
set -u

mkdir -p evidence/raw-restricted evidence/status
started_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Chạy scanner, KHÔNG nối lệnh khác trước khi lấy exit code.
semgrep scan \
  --config .semgrep/security.yml \
  --json \
  --output evidence/raw-restricted/semgrep.raw.json \
  . > evidence/raw-restricted/semgrep.stdout.log \
    2> evidence/raw-restricted/semgrep.stderr.log
scanner_rc=$?

ended_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf '{"tool":"semgrep","exit_code":%d,"started_at_utc":"%s","ended_at_utc":"%s"}\n' \
  "$scanner_rc" "$started_at" "$ended_at" \
  > evidence/status/semgrep.exec.json

# Return mã của scanner để job không xanh giả;
# tầng CI điều phối việc chạy collect/upload sau lỗi.
exit "$scanner_rc"
```

**Lưu ý quan trọng:** mẫu này chỉ minh họa **cách ghi process exit** trong script riêng. Nếu caller đã bật `set -e` hoặc `errexit`, cần đặt lệnh trong cấu trúc kiểm soát lỗi phù hợp (ví dụ `if ...; then ... else ... fi`) để vẫn ghi status. **Không được biến exit code thành policy gate** chỉ bằng lệnh này: finding, parse validity và scope phải được đánh giá sau.

### 6.3. Phiên bản script chịu được lỗi với `if`

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p evidence/raw-restricted evidence/status

if semgrep scan \
    --config .semgrep/security.yml \
    --json \
    --output evidence/raw-restricted/semgrep.raw.json \
    . > evidence/raw-restricted/semgrep.stdout.log \
      2> evidence/raw-restricted/semgrep.stderr.log; then
  scanner_rc=0
else
  scanner_rc=$?
fi

printf '{"tool":"semgrep","exit_code":%d}\n' "$scanner_rc" \
  > evidence/status/semgrep.exec.json

exit "$scanner_rc"
```

Đây là **một phần triển khai**: script chưa kiểm tra file JSON có hợp lệ và được tool tạo đủ hay không, chưa thu ruleset provenance và chưa phân loại findings. Những công việc đó phải được xử lý ở **validator/collector** độc lập với runner. Hơn nữa, khi shell nhận tín hiệu kill/runner bị hủy, bước cuối trong script **có thể không chạy**; phải có cơ chế CI-level post/always-run và **trạng thái UNKNOWN/CANCELLED** nếu không có execution record.

### 6.4. Không dùng số file hoặc JSON rỗng làm oracle

Nếu `semgrep.raw.json` tồn tại nhưng chỉ có vài byte, một shell command kiểm tra `-s` có thể trả true mà file hỏng. Validator cần:

1. Biết file thuộc **run ID và scanner job nào**.
2. Parse JSON theo format phù hợp với Semgrep version thực.
3. Kiểm tra scanner process status, lỗi cấu hình/parse và target set.
4. Đối chiếu số file/modules/rules đã nằm trong scope đã phê duyệt.
5. Tách raw findings khỏi findings đã được reviewer xử lý.
6. Xác minh tool/rule version và source commit.

Một output chứa mảng findings trống chỉ cho biết **không có kết quả khớp trong lần phân tích được mô tả**; nó không tự chứng minh đầy đủ mọi security test.

### 6.5. Semgrep outputs và quyền chia sẻ

Semgrep có thể ghi code snippets, path trong repository, messages hoặc metadata nội bộ. Bản JSON gốc cần được phân loại phù hợp độ nhạy cảm của source. Bản gửi vào PR comment nên gồm rule, location, remediation hint và evidence đã xử lý, không tự đính kèm toàn bộ raw output khi repository có secret hoặc dữ liệu độc quyền.

## 7. Thu kết quả CodeQL: SARIF không tách rời database và build

### 7.1. Đặc điểm cần nhớ

CodeQL có giai đoạn **tạo database/extraction** và giai đoạn **analyze với query suite/query pack**. Trong Java và các ngôn ngữ biên dịch, build mode, dependencies và extraction có thể ảnh hưởng mức code được phân tích. Một file SARIF sạch được tạo từ database của **commit cũ** không phải bằng chứng về commit mới.

Metadata CI cần thu:

- full source commit SHA và checkout/worktree tương ứng;
- CodeQL CLI/action version và query-pack version/digest;
- ngôn ngữ, build mode và lệnh build/extraction đã được phê duyệt;
- database ID và status tạo/extract, error/timeout;
- query suite, các query bị skip và thời gian analysis;
- đường SARIF output gốc, parse validation và report digest;
- event/permissions của workflow nếu có upload lên code scanning service.

**SARIF là định dạng kết quả, không phải xác nhận completeness**. Nếu database chỉ chứa một trong ba modules dự kiến, không thể sử dụng `results: []` để nói cả ba modules đã an toàn.

### 7.2. Ví dụ analyze trên database đã được xác minh

```bash
# Dùng khi CodeQL database đã được tạo từ đúng commit và build.
# Đường query suite là ví dụ; project phải cung cấp thật.
codeql database analyze ./work/codeql-db \
  ./queries/security-suite.qls \
  --format=sarif-latest \
  --output=evidence/raw-restricted/codeql.raw.sarif
```

Không tự xem file trong `./work/codeql-db` là đáng tin nếu không có **database creation log** và chứng cứ nó thuộc đúng source revision. Mẫu command không đại diện một workflow CodeQL đầy đủ: tổ chức có thể dùng CodeQL Action hay quy trình CLI riêng; chọn một luồng được hỗ trợ và ghi version thực.

### 7.3. Cần lưu hai kết quả khác nhau

| Giai đoạn | Trạng thái cần lưu | Lý do |
| --- | --- | --- |
| Database create / extraction | `EXTRACTION_VALID/PARTIAL/FAILED` và scope | Nếu không extract thì analysis không đại diện mã |
| Database analyze | `COMPLETED/FAILED/TIMEOUT` và SARIF | Kết quả query là một bước độc lập |

Khi upload SARIF lên dashboard nội bộ hoặc hệ thống code scanning, phải ghi **upload status** riêng: việc **CodeQL analyze thành công nhưng upload lỗi** khác với **CodeQL analyze thất bại**. Upload thành công cũng không chứng minh code được extract đủ.

### 7.4. Cách đọc trường SARIF có giới hạn

SARIF thường chứa `runs`, mô tả `tool.driver`, `results`, `locations`, `ruleId` và các thuộc tính bổ sung tùy công cụ. Một normalized adapter nên giữ:

```text
raw_artifact_id
sarif_run_index
tool_name / actual_version
rule_id
message / original_level
location (file / line / region)
code_flow_ref (if available)
fingerprint_or_partial_fingerprint (if available)
analysis_status
scope_reference
```

Trường không tồn tại thì ghi `NOT_AVAILABLE`, không tự tạo fingerprint từ line number rồi tuyên bố nó ổn định qua các bản refactor. Khi deduplicate với Semgrep, giữ các tool-native refs vì một root cause có thể có nhiều alert, còn một alert có thể bao quát nhiều callsites.

### 7.5. Không nhầm severity tool-native với release priority

Một SARIF result có `level=warning` chưa chắc tương ứng ngưỡng “Medium” nội bộ hoặc mức độ có thể khai thác. Mapping cần chính sách, phiên bản quy tắc và bằng chứng về impact/reachability. **CodeQL result không cần có HTTP exploit để đáng review**; một data flow trong source có thể quan trọng dù DAST chưa tới được route.

## 8. Thu ZAP report phải kèm trạng thái phiên và độ bao phủ

### 8.1. Cần hai nhóm evidence: quét và điều kiện quét

OWASP ZAP có thể xuất JSON, HTML, XML hoặc định dạng khác tùy phiên bản/template/add-on và cách chạy. Nhưng để sử dụng kết quả:

1. Có ZAP version, add-ons liên quan, plan/profile và context.
2. Có approved target host/route, exclusions, mode (passive, spider, targeted active).
3. Có dấu hiệu application **khỏe** và **đúng deployment**.
4. Có bằng chứng **authentication canary** đúng user/role/tenant khi quét route bảo vệ.
5. Có **positive control** chứng minh API/browser journey tới đúng endpoint, không bị trang login hoặc schema lỗi chặn.
6. Có danh sách **test targets đã định nghĩa trước** và phần đã thực sự kiểm tra.
7. Có process/job status, timeout/rate/health abort và postflight cleanup.
8. Có raw ZAP report **được xử lý quyền truy cập** và technical summary đã che secret.

Nếu bất kỳ điều kiện thiết yếu nào thiếu, pipeline phải ghi **PARTIAL/COVERAGE_INCOMPLETE** hoặc `NOT_TESTED` cho target liên quan, thay vì phát hành “DAST: 0 alerts, PASS”.

### 8.2. Minh họa luồng ZAP Automation Framework

ZAP có khả năng nhận một automation plan để cấu hình scan trong những phiên bản hỗ trợ. Ví dụ lệnh định hướng:

```bash
# Chạy trong runner/lab đã có ZAP CLI tương thích.
# Plan và target chỉ định host staging được phê duyệt.
zap.sh -cmd -autorun /zap/wrk/scoped-plan.yaml
```

**Đây là mô hình invocation**, không phải khẳng định hệ thống hiện tại có file `scoped-plan.yaml` hay binary ở path trên. Tùy image/OS, tên launcher và đường dẫn có thể khác. Cần xác minh ZAP version, template/schema của plan, export job, scanner exit semantics và quyền network trước khi dùng. Không tải một scan plan từ nguồn không tin cậy vào runner có secret.

### 8.3. Những thông tin ZAP report đơn lẻ có thể thiếu

Một file alert JSON thường không tự thể hiện đầy đủ:

- browser login có thực sự thành công;
- spider/crawler đã đi qua các nhánh SPA/GraphQL/role khác chưa;
- scanner có giữ session từ đầu đến cuối;
- 401/403/404/429 là policy đúng hay test setup sai;
- HTTP method và business fixture nào được dùng;
- scanner đã vô hiệu active scan một số route nguy hiểm;
- target đang chạy image digest nào;
- việc kiểm tra có tạo side effects ở database/queue hay không.

Vì vậy cần **companion status/evidence** từ preflight, test runner, deployment metadata, ZAP History (đã xử lý nhạy cảm) và postflight. Ghi `auth_canary: PASS` chỉ khi có **assertion trên identity/role/schema đúng**, không chỉ dựa vào HTTP 200.

### 8.4. Coverage theo route, không theo số request

Giả sử có 10 target bảo vệ đã định nghĩa theo:

```text
(method + normalized route + version + role + tenant + workflow state)
```

ZAP gửi 500 request, nhưng 7 target đạt authentication/fixture/route assertion và 3 target đều bị chuyển về login. Coverage hữu ích là **7/10 target đã đạt điều kiện thử** (cần xem từng loại kiểm tra), không phải “500 requests = 100% coverage”.

Một số bài test không có DAST HTTP tương ứng, ví dụ background job, có thể được kiểm chứng bằng SAST/integration test khác và ghi **N/A với lý do**; không cho nó âm thầm biến thành `PASS DAST`.

### 8.5. Bảng trạng thái cho một ZAP run

```json
{
  "run_id": "sec-retest-2026-demo-014",
  "scanner": "zap",
  "execution": "COMPLETED",
  "analysis_validity": "PARTIAL",
  "target_build_verified": true,
  "application_health": "PASS",
  "auth_canary": "FAIL",
  "planned_protected_targets": 10,
  "valid_protected_targets": 2,
  "alerts_observed": 0,
  "decision_hint": "COVERAGE_INCOMPLETE",
  "retest_required": true
}
```

Các số trên chỉ minh họa: tool có thể đã trả thành công nhưng **không thể kết luận về tám target còn lại**. Người đọc cần thấy cả điều kiện test và chất lượng dữ liệu, không chỉ số alerts.

### 8.6. Postflight và artifact của lần dừng giữa chừng

DAST có thể đụng tới endpoints tạo/xóa dữ liệu test, trigger webhook sandbox hoặc tiêu tốn tài nguyên. Khi xảy ra 5xx, queue lag, rate limit hoặc mất session:

- thực hiện **stop policy** đã duyệt, không tăng concurrency để lấy thêm alert;
- ghi thời điểm dừng, lý do, tình trạng target và phần target còn thiếu;
- lưu raw report partial nếu policy cho phép, gắn rõ `PARTIAL_OUTPUT`;
- xác minh fixture integrity/health và cleanup;
- chỉ dùng những observations có baseline hợp lệ trước lúc hỏng, không gọi cả run là `COMPLETED_VALID`.

Nếu một scanner chỉ có thể dừng bằng cách kill process và không export report, collector vẫn cần ghi **lỗi thu thập**, không tạo JSON rỗng giả làm report thành công.

## 9. Luôn thu diagnostic sau lỗi, nhưng không giấu lỗi

### 9.1. Sự khác nhau giữa “continue to collect” và “ignore failures”

Một pipeline thường có logic:

```text
Run scanner
    ├─ success ──> validate output
    └─ failure ──> preserve exit/error/partial output
                        ↓
              collect + classify artefacts
                        ↓
              redact + upload to correct store
                        ↓
              evaluate gate based on real statuses
                        ↓
              cleanup always
```

Không để collector bị bỏ qua vì scanner trả exit code khác 0. Nhưng cũng không để `continue-on-error` hoặc `|| true` làm final gate tưởng scanner đã hợp lệ. **Tiếp tục chạy bước thu thập ≠ bỏ qua lỗi của scanner.**

### 9.2. Bốn failure mode cần thử nghiệm định kỳ

| Failure mode | Điều pipeline nên tạo được | Không được kết luận |
| --- | --- | --- |
| Scanner process lỗi ngay | Error status, stderr, tool/version, missing output marker | “0 findings” |
| Scanner timeout sau khi ghi partial output | PARTIAL/timeout, logs, hash file partial nếu giữ | “scan complete” |
| Scanner thành công nhưng JSON/SARIF không parse | VALIDATION_FAILED, raw quarantined | “clean scan” |
| Scanner và report hợp lệ nhưng upload restricted store lỗi | EVIDENCE_CAPTURE_FAILED/UPLOAD_FAILED, chính sách retry | “audit ready” |

Phải có chính sách **retry có giới hạn**: retry lỗi mạng hoặc upload transient có thể hữu ích, nhưng không nên vô hạn gửi lại active DAST lên ứng dụng đang không khỏe. Mỗi attempt phải có ID và không ghi đè report của attempt trước khi chưa xác minh.

### 9.3. Khi pipeline bị hủy hoặc runner chết

Một job bị cancelled/OOM/kill có thể **không chạy lệnh cuối hoặc shell trap**. Do đó hệ thống cần:

- cơ chế job-level **always-run/finalizer** của nền tảng CI khi khả thi;
- một workflow/observer bên ngoài runner có thể xác định run bị mất/không có report;
- trạng thái `CANCELLED/UNKNOWN` thay vì `COMPLETED`;
- retention cho diagnostic đã ghi, nếu hợp lệ và không chứa secret bị lộ;
- **không upload credentials** từ workspace chưa được phân loại chỉ để cứu log.

Đừng hứa mọi cleanup chạy được trong mọi hình thức hủy: với máy bị tắt hoặc bị mất network, không có cơ chế nội bộ nào bảo đảm lệnh sau cùng luôn thi hành. Cần hỗ trợ TTL cho tài khoản/fixture và các tác vụ thu dọn từ control plane đáng tin.

## 10. Thiết kế workflow CI: scan, collect, validate, publish, gate

### 10.1. Phân chia các job để giữ ranh giới tin cậy

Một pipeline có thể tách:

| Job | Đầu vào | Đầu ra | Quyền cần |
| --- | --- | --- | --- |
| **resolve-provenance** | Source revision, approved scope | Run ID, tool config snapshot | Đọc repo và metadata CI |
| **sast-semgrep** | Source + rules được pin | JSON, exit status, log | Đọc source; hạn chế network |
| **sast-codeql** | Source + build/query suite | SARIF, extraction/analyze statuses | Build deps và source |
| **build-deploy-test** | Build artifact đã ký/định danh | Digest, staging identity, health | Quyền deploy **staging** |
| **dast-zap** | Staging host, role/test account, plan đã duyệt | Report, auth/coverage/postflight | Network giới hạn, test secrets ngắn hạn |
| **evidence-collector** | Scanner outputs + execution records | Verified raw references, manifest | Ghi mới vào restricted store |
| **normalizer** | Raw files đã được kiểm soát | Redacted findings, coverage, summary | Chỉ quyền đọc cần thiết |
| **security-gate** | Validity, findings, policy, exceptions | PASS/BLOCK/INCOMPLETE + rationale | Không có quyền sửa raw |

Không bắt buộc mỗi job là một runner riêng; nhưng **quyền và ranh giới dữ liệu** phải rõ, nhất là job dùng credentials. Người mở pull request không đáng tin không nên có khả năng đổi target DAST thành host ngoài scope hoặc thay thông điệp `PASS` trong một file JSON do chính code PR tự sinh mà không có validator độc lập.

### 10.2. Ví dụ workflow GitHub Actions rút gọn

Ví dụ dưới đây là **khung kỹ thuật cần hoàn thiện**, không phải workflow chạy ngay: chưa gồm bước cài Semgrep/CodeQL/ZAP, kho bằng chứng nội bộ, secrets và full policy. Nó minh họa **cách tránh bỏ qua collector khi scanner trả nonzero**, không giải quyết mọi góc cạnh của trình điều phối CI.

```yaml
name: Security Evidence (illustrative)
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  scan-and-collect:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      # Giả định scanner đã được cài/pin đúng phiên bản trước bước này.
      - name: Run Semgrep with raw JSON output
        id: semgrep
        continue-on-error: true
        shell: bash
        run: |
          mkdir -p evidence/raw-restricted
          semgrep scan --config .semgrep/security.yml \
            --json --output evidence/raw-restricted/semgrep.raw.json .

      - name: Capture scan step outcome and diagnostics
        if: always()
        shell: bash
        env:
          SEMGREP_OUTCOME: ${{ steps.semgrep.outcome }}
          PIPELINE_SHA: ${{ github.sha }}
          PIPELINE_RUN: ${{ github.run_id }}
        run: |
          mkdir -p evidence/status
          printf 'semgrep_outcome=%s\nsource_sha=%s\nrun_id=%s\n' \
            "$SEMGREP_OUTCOME" "$PIPELINE_SHA" "$PIPELINE_RUN" \
            > evidence/status/semgrep-step.txt
          # Bước production phải parse/validate JSON, xem exit/raw status,
          # scan errors và ruleset/scope; không chỉ đọc outcome string.

      - name: Classify, verify and publish securely
        if: always()
        shell: bash
        run: |
          # Placeholder: dùng collector đã được review.
          # Đầu ra raw không được đăng công khai.
          echo "Use a restricted evidence collector here"

      - name: Evaluate mandatory security gate
        if: always()
        shell: bash
        run: |
          # Placeholder: gate phải nhận trạng thái scanner thực,
          # chất lượng parse, scope, findings và exceptions.
          echo "Run approved policy evaluation here"
```

**Hai cảnh báo quan trọng:**

1. `continue-on-error: true` cho bước Semgrep làm workflow đi tiếp **để thu diagnostic**; khi dùng, `steps.semgrep.outcome` vẫn biểu thị kết quả gốc ở cấp step, còn trạng thái được CI dùng cho logic tiếp diễn có thể khác. Phải đánh giá kết quả gốc và **final gate phải fail hoặc INCOMPLETE khi policy yêu cầu**.
2. Ví dụ không đưa raw vào `actions/upload-artifact` vì **quyền truy cập artifact phụ thuộc cấu hình repository/CI**; với ZAP session hoặc report có secret, phải sử dụng **restricted evidence store** phù hợp. Những action/runner ngoài đời cần được **pin và review theo chính sách supply-chain**; tag `@v4` ở ví dụ chỉ để nhận diện bước checkout, không phải cam kết pin bất biến.

Không cho một workflow chỉ chứa các dòng `echo` ở bước collector/gate được quảng cáo là bảo vệ thật. Trong dự án, phải triển khai các script/step thực, test chúng trên ca lỗi và ghi status để reviewer không bị dashboard đánh lừa.

### 10.3. Cách diễn đạt job điều kiện trên CI khác

GitLab CI có `artifacts:when: always` và cơ chế `allow_failure`; Jenkins có `post { always { ... } }`; GitHub Actions có `if: always()` cho bước/job phù hợp. **Không có cấu hình nào bảo đảm tuyệt đối runner chết đột ngột vẫn có đủ file đã ghi**; cần xem timeout, runner retention, các job kế tiếp có nhận artifacts khi job trước fail, quyền upload và chu kỳ dọn dẹp.

Đừng sao chép một ví dụ GitHub Actions sang GitLab chỉ bằng cách đổi tên trường. Hãy lập **failure matrix** rồi kiểm thử từng trường hợp bằng môi trường CI của dự án.

### 10.4. Pseudocode CI toàn tuyến

```yaml
# Ý tưởng kiến trúc, không phải cấu hình của một nền tảng cụ thể.
steps:
  - name: Capture commit, build plan, approved scan scope
    run: ./ci/resolve-security-run.sh
  - name: Run Semgrep, preserve scanner outcome and output
    run: ./ci/run-semgrep-evidence.sh
  - name: Create CodeQL database, analyze and preserve statuses
    run: ./ci/run-codeql-evidence.sh
  - name: Build and deploy approved staging artifact
    run: ./ci/build-deploy-security-lab.sh
  - name: Verify image, health, authentication and fixtures
    run: ./ci/dast-preflight.sh
  - name: Run approved ZAP profile or record no-go
    run: ./ci/run-zap-or-mark-incomplete.sh
  - name: Verify DAST postflight and stop conditions
    run: ./ci/dast-postflight.sh
  - name: Classify raw files, verify format, compute hashes
    run: ./ci/classify-and-verify-evidence.sh
  - name: Upload protected raw files with per-run manifest
    run: ./ci/publish-raw-evidence.sh
  - name: Generate redacted normalized findings and coverage
    run: ./ci/normalize-redacted-security-evidence.sh
  - name: Evaluate scanner validity and release policy
    run: ./ci/evaluate-security-gate.sh
  - name: Cleanup fixtures and credentials even after failure
    run: ./ci/cleanup-security-lab.sh
```

Mọi script `./ci/...` trong bảng chỉ là **tên placeholder**, cần được tạo/kiểm thử riêng. Các bước thu diagnostic, cleanup và publish thích hợp phải đặt dưới **always-run/finally** của platform. Nếu không thể thu bản raw do runner mất kết nối, trạng thái không được mặc định chuyển thành `PASS`.

### 10.5. Giới hạn phát hành trên PR và nhánh đáng tin

Với pull request từ nguồn không tin cậy:

- chỉ chạy bước SAST được phép trong runner hạn chế, tránh lộ secret;
- không cấp deployment token, signing key hoặc quyền publish restricted storage cho code PR;
- không dùng địa chỉ target do nội dung PR tự quyết để chạy DAST;
- phần **attestation/decision** phải chạy bằng workflow hoặc service được tin cậy, theo policy;
- kiểm tra action dependencies và quyền workflow tối thiểu;
- lưu metadata source commit cụ thể; tránh tình huống build và scan hai commits khác nhau.

Việc tách **untrusted compute** khỏi **trusted publish/gate** thường quan trọng hơn việc chọn một dashboard bảo mật đẹp.

## 11. Tạo manifest và kiểm tra integrity của báo cáo

### 11.1. SHA-256 xác minh bytes, không tự xác minh nguồn gốc

Sau khi scanner đóng file output, có thể tính digest:

```bash
# Chỉ chạy trên các file thực đã tạo trong runner lab.
sha256sum -- evidence/raw-restricted/semgrep.raw.json
sha256sum -- evidence/raw-restricted/codeql.raw.sarif
sha256sum -- evidence/raw-restricted/zap.raw.json
```

Nếu một file **không tồn tại**, không tạo file giả để có hash. Nếu file **partial**, ghi tình trạng partial trong manifest. Khi upload sang restricted store, kiểm tra lại digest của **bản bytes tại đích** theo khả năng kho.

Hash trùng giúp chứng minh bytes khớp một **giá trị tham chiếu đã tin cậy**; không chứng minh nội dung có nguồn từ scanner thật nếu actor có thể sửa report và manifest cùng lúc. Khi cần authenticity/chống sửa, dùng **signed manifest, quyền producer/validator tách biệt, object versioning/immutable retention** theo chính sách.

### 11.2. Manifest theo từng file

```yaml
schema_version: "evidence-bundle-v1"
run_id: "sec-retest-2026-demo-014"
generated_at_utc: "2026-12-07T06:25:00Z"
files:
  - id: "raw-semgrep"
    path: "raw-restricted/semgrep.raw.json"
    sha256: "<actual-sha256>"
    size_bytes: "<actual-size>"
    producer: "semgrep-job"
    content_type: "application/json"
    execution_state: "COMPLETED"
    classification: "restricted"
  - id: "raw-codeql"
    path: "raw-restricted/codeql.raw.sarif"
    sha256: "<actual-sha256>"
    size_bytes: "<actual-size>"
    producer: "codeql-job"
    content_type: "application/sarif+json"
    execution_state: "COMPLETED"
    classification: "restricted"
  - id: "raw-zap"
    path: "raw-restricted/zap.raw.json"
    sha256: "<actual-sha256>"
    size_bytes: "<actual-size>"
    producer: "zap-job"
    content_type: "application/json"
    execution_state: "PARTIAL"
    classification: "restricted"
  - id: "sanitized-summary"
    path: "derived/release-security.json"
    sha256: "<actual-sha256>"
    derived_from: ["raw-semgrep", "raw-codeql", "raw-zap"]
    transformer_version: "<normalizer-version>"
    classification: "internal"
attestation:
  method: "<approved-signing-or-trusted-store>"
  verification_ref: "<reference-without-secret>"
```

Schema trên là **ví dụ nội bộ**. Trường `size_bytes` phải là số trong file YAML thực, không phải chuỗi placeholder; giá trị digest phải được tính từ **file thật**, không lấy một string giả. Nếu công cụ không tạo output hoặc policy cấm giữ raw, ghi **missing/redacted-at-source** và nguyên nhân trong run status, không bịa một artefact “hoàn tất”.

### 11.3. Những biến đổi làm thay đổi digest

Nén file, thay newline (CRLF/LF), chỉnh encoding, prettify JSON hoặc thực hiện redaction đều thay đổi bytes. Với mỗi biến đổi, cần:

- giữ digest của **đối tượng đầu vào** nếu được giữ;
- tạo **đối tượng đầu ra mới** và digest mới;
- ghi version transformer, thời điểm, mục đích và nơi xử lý;
- chỉ kết luận raw integrity với **đúng raw digest**;
- không dùng checksum của derived để chứng minh raw chưa đổi.

Đối với JSON/SARIF, **so sánh cấu trúc đã parse không thay việc kiểm tra byte-level integrity** nếu audit cần chứng minh nội dung chính xác.

### 11.4. Nguy cơ đường dẫn và manifest do untrusted PR sinh

Nếu pipeline nhận manifest từ một job không tin cậy, không được mù quáng cho collector đọc mọi `path` ghi trong đó. Collector phải enforce:

- prefix/thư mục được duyệt, không cho traversal kiểu `../`;
- kích thước/số lượng artefact và file type hợp lý;
- quyền đọc nguồn hạn chế, không symlink/đường dẫn trỏ tới secrets;
- giá trị `run_id`/commit/build do CI control plane gắn;
- manifest/digest được **validator đáng tin** tạo hoặc kiểm tra lại từ bytes nhận được.

Tương tự, pipeline không nên tự động giải nén file nén không tin cậy vào workspace có credentials hoặc cho nội dung report HTML được thực thi trong trang quản trị có quyền cao.

## 12. Bảo vệ secrets, dữ liệu cá nhân và bằng chứng HTTP

### 12.1. Những trường có thể gây rò rỉ

| Nguồn | Dữ liệu nhạy cảm thường gặp | Biện pháp |
| --- | --- | --- |
| ZAP History/HAR | Cookie, Bearer, API key, CSRF token, query/body có PII | Test fixture giả, raw restricted, redaction |
| CI verbose logs | Biến môi trường, command-line args, header, registry token | Không echo secrets; hạn chế debug/trace |
| Semgrep report | Source snippet, path, secret trong code | ACL theo repo, derived redacted |
| CodeQL SARIF/DB | Source/code flow, build metadata, nội dung proprietary | Classification, giới hạn retention |
| Scanner auth setup | Test username, session/certificate, refresh token | Secret store, TTL ngắn, revoke/cleanup |
| DAST HTML report | Nội dung HTTP có thể là HTML không tin cậy | Xem trong môi trường an toàn; tránh nhúng trực tiếp |

Đừng tự động đính kèm raw ZAP report vào public PR comment hoặc kho artifact chia sẻ rộng. Ngay cả file có tên `zap-report.html` có thể chứa link có token hoặc response body; **định dạng đẹp không làm dữ liệu bớt nhạy cảm**.

### 12.2. Thu tối thiểu tại nguồn

Tốt nhất dùng tài khoản lab và dữ liệu synthetic ngay từ đầu. Những bằng chứng phục vụ coverage thường chỉ cần:

```text
run ID + request ID + method + normalized route
role/tenant label của tài khoản test
response status + Content-Type
auth canary assertion + fixture state
scanner mode + rule/alert IDs
```

Không nhất thiết giữ raw body của mỗi request. Nếu muốn chứng minh bug BOLA, có thể lưu **tên field và assertion rằng user B không được phép nhận dữ liệu A**, cùng reference restricted đến test trace. Tránh ghi token thực vào tài liệu, ngay cả khi token “chỉ dùng cho staging”.

### 12.3. Redaction phải hiểu cấu trúc dữ liệu

Ví dụ một dòng derived log:

```text
POST /api/orders/{id}/cancel
Authorization: Bearer [REDACTED]
Cookie: SESSION=[REDACTED]
X-CSRF-TOKEN: [REDACTED]
role=customer-a-test, tenant=tenant-a-test
http_status=403, request_id=run014-req028
```

Giữ được **sự có mặt của header** và trạng thái cần đánh giá, nhưng không giữ giá trị. Tuy nhiên redactor dạng regex không thể bao phủ hết URL encoded data, JSON nested keys, custom headers, multipart, base64 hay HTML; nên dùng **schema-aware redaction + secret scan + review mẫu** theo rủi ro.

Nếu redaction thất bại, **đừng fallback sang xuất raw rộng** để kịp deadline. Gate nên trả trạng thái `DATA_HANDLING_BLOCKED`, kho restricted giữ dữ liệu cần thiết theo policy, đội vận hành sửa pipeline và xử lý mọi secret bị lộ.

### 12.4. Phân quyền, retention và audit

Raw và derived có thể cần retention khác nhau. Không có một thời hạn ngày chung bắt buộc cho mọi dự án: lựa chọn theo **chính sách tổ chức, hợp đồng, pháp lý, mục đích điều tra, mức nhạy cảm và chi phí/rủi ro dữ liệu**.

Một evidence store phù hợp cần:

1. Truy cập **least privilege** theo project/run và vai trò.
2. Mã hóa khi truyền và lưu, quản lý khóa riêng khỏi mã PR không tin cậy.
3. Access audit cho đọc/download, sửa metadata, thay retention hoặc xóa.
4. Object versioning hoặc cơ chế bất biến thích hợp cho raw.
5. TTL/retention và xử lý legal hold/exception theo phê duyệt.
6. Kế hoạch xóa cả CI cache, backup/replicas và bản sao derived khi đến hạn theo policy.

Không nên dựa vào “đường dẫn khó đoán” để bảo vệ raw evidence. Ngay cả một signed download URL có thể lộ qua log/chia sẻ; thời hạn hiệu lực và phạm vi truy cập cần phù hợp.

### 12.5. Bảo mật nguồn cung cấp trong pipeline

Script scan, action và tool container đều là code chạy trong runner. Nên:

- pin phiên bản và image digest theo chính sách supply-chain;
- kiểm tra nguồn và quyền của CI actions/plugins;
- tách runner untrusted PR khỏi publisher/attestor có quyền cao;
- hạn chế outbound network và khả năng truy cập kho bí mật;
- không cho scanner báo cáo trực tiếp về endpoints ngoài policy;
- ghi toolchain version/digest trong provenance để giải thích kết quả sau này.

Nguy cơ **sửa artefact và manifest cùng lúc** có thể bị giảm bằng cách để **trusted collector** kiểm tra bytes, tạo manifest và ghi storage object dưới quyền riêng. Tuy vậy, collector vẫn cần bảo vệ chống nhận file quá lớn, file độc hại và đường dẫn ngoài phạm vi.

## 13. Chuẩn hóa findings nhưng không xóa ngữ cảnh gốc

### 13.1. Những trường chung có thể dùng

```json
{
  "run_id": "sec-retest-2026-demo-014",
  "finding_id": "finding-demo-007",
  "tool": "codeql",
  "native_rule_id": "example/sql-injection",
  "source_artifact_ref": "raw-codeql",
  "asset": "orders-api",
  "location": "src/example/ReportService.java",
  "severity_tool_native": "warning",
  "confidence_assessed": "NEEDS_REVIEW",
  "status": "UNTRIAGED",
  "scope_ref": "run-metadata",
  "evidence_refs": ["raw-codeql", "source-commit-demo"]
}
```

Các giá trị trong JSON chỉ minh họa. Adapter thực phải giữ **tool-native ID** và field có thể không có sẵn ở một số scanner. Không tự phát minh `confidence` cho CodeQL/ZAP/Semgrep khi công cụ hoặc query không cung cấp cùng thang đo. Severity nội bộ và độ tin cậy sau review là **trường khác** với raw metadata.

### 13.2. Tránh đếm lặp và tránh gộp nhầm

Semgrep và CodeQL có thể cùng chỉ tới một lỗi SQL ở một helper, còn ZAP có một alert tương ứng khi gọi API. Có thể tạo **logical finding** cho cùng root cause, gắn ba raw refs; nhưng không xóa các bản report hoặc kết luận rằng tất cả alert có cùng rule name là cùng một lỗ hổng.

Để gộp, cần đối chiếu:

- source-to-sink hoặc endpoint/parameter;
- build/revision và môi trường;
- chính sách quyền, dữ liệu hoặc sink thực sự bị ảnh hưởng;
- mức độ chắc chắn và bằng chứng loại trừ false positive;
- các đường gọi/callsites độc lập có tác động khác nhau.

Một fingerprint dựa trên file/line có thể thay đổi khi refactor; normalized pipeline cần có **matching strategy có version** và khả năng reviewer điều chỉnh với lịch sử.

### 13.3. Phân biệt trạng thái scanner với triage quyết định bởi người

Một finding có thể đi từ `UNTRIAGED` → `NEEDS_REVIEW` → `CONFIRMED` → `FIXED_PENDING_VERIFICATION` → `VERIFIED_FIXED`. Nếu bác bỏ có căn cứ, chuyển `FALSE_POSITIVE` và ghi nguồn/bằng chứng; nếu chấp nhận rủi ro, ghi approver, scope, biện pháp bù, expiry.

**Không sửa `raw-codeql` hoặc `raw-zap` để xóa finding sau khi reviewer xác định false positive.** Lưu event riêng với timestamp/actor/reason; audit summary có thể lọc theo trạng thái mới nhưng phải truy ngược được lịch sử.

### 13.4. Bẫy khi tính xu hướng

Tổng findings giảm từ 30 xuống 5 có thể do:

- fix thực sự;
- rulepack đổi;
- config exclude nhiều modules;
- CodeQL extraction lỗi;
- ZAP không có auth;
- chỉ scan một API version;
- dedup policy thay đổi;
- severity mapping thay đổi.

Vì thế một biểu đồ trend cần **chuẩn so sánh**: cùng tool/rule config/target scope hoặc ghi rõ khác biệt. Không gọi “giảm 83% vulnerabilities” nếu chỉ biết alert counts của hai pipeline khác điều kiện.

## 14. Quality gate: từ dữ liệu scanner tới quyết định phát hành

### 14.1. Một gate mạnh phải có nhiều điều kiện

Ví dụ một chính sách release staging đặt ra:

1. **SAST thực thi hợp lệ:** Semgrep có report parse được; CodeQL database/extraction và analysis đầy đủ trong planned scope.
2. **DAST hợp lệ:** đúng image digest, host, account/role, auth canary và target coverage như plan; health/stop conditions đạt.
3. **Không bỏ qua findings quan trọng:** findings vượt ngưỡng rủi ro nội bộ phải được xử lý hoặc có ngoại lệ được phê duyệt.
4. **Bằng chứng sẵn có:** raw outputs, statuses, manifest và sanitized summary được lưu đúng classification.
5. **Không vi phạm an toàn dữ liệu:** secrets không bị xuất ra vùng công khai; fixture/phiên test được dọn hoặc có TTL kiểm soát.
6. **Truy vết decision:** gate có policy version, evaluator version, owner, thời gian và evidence refs.

Những điều kiện trên có thể có thứ tự và ngưỡng khác nhau theo rủi ro tổ chức. Điểm chung là **không cho một scanner “0 alerts” bù trừ một scanner chưa chạy** nếu chính sách yêu cầu cả hai.

### 14.2. Một mô hình logic đơn giản

```text
valid_sast =
  semgrep.execution == COMPLETED
  AND semgrep.analysis_validity == VALID
  AND codeql.extraction_validity == VALID
  AND codeql.analysis_validity == VALID

valid_dast =
  deployment.digest_verified
  AND dast.health == PASS
  AND dast.auth_canary == PASS
  AND dast.required_targets_covered
  AND dast.execution == COMPLETED

evidence_ready =
  raw_files_classified_and_stored
  AND checksums_verified
  AND derived_reports_redacted_and_validated

security_acceptable =
  no_unresolved_blocking_finding
  AND all_required_exceptions_approved

if NOT valid_sast OR NOT valid_dast OR NOT evidence_ready:
    gate = INCOMPLETE or BLOCK (theo policy)
else if NOT security_acceptable:
    gate = BLOCK
else:
    gate = PASS
```

Đây là **logic minh họa**, không phải mã thực thi. Pipeline thật cần xử lý `N/A` hợp lệ, exception được phê duyệt, partial scans có bằng chứng, nhiều environments và nhiều scanners. Đừng đánh đồng `INCOMPLETE` với `BLOCKED_BY_FINDINGS`: cả hai có thể ngăn release, nhưng nguyên nhân và hành động khác nhau.

### 14.3. Output quyết định cần giải thích được

```json
{
  "run_id": "sec-retest-2026-demo-014",
  "policy_version": "release-security-policy-demo-v3",
  "gate": "INCOMPLETE",
  "reasons": [
    {
      "code": "DAST_AUTH_COVERAGE_GAP",
      "message": "Authenticated target assertions incomplete",
      "evidence_ref": "dast-preflight"
    }
  ],
  "sast_valid": true,
  "dast_valid": false,
  "evidence_ready": true,
  "security_findings_status": "NEEDS_REVIEW",
  "decision_owner": "release-security-approver",
  "review_required": true
}
```

Một output có `gate=INCOMPLETE` phải được **pipeline thực sự dùng để chặn việc tuyên bố PASS/triển khai khi policy yêu cầu**, không chỉ lưu trong JSON trong khi CI job cuối vẫn xanh và thông báo “security passed”.

### 14.4. Các tình huống gate dễ xử lý sai

| Tình huống | Gate phù hợp hơn | Hành động |
| --- | --- | --- |
| Tool chạy xong, không alert, nhưng scope hợp lệ | PASS nếu mọi điều kiện chính sách khác đạt | Lưu giới hạn của rules/tests |
| Tool chạy xong và có finding confirmed vượt threshold | BLOCK | Remediation hoặc exception chính thức |
| Tool trả nonzero do findings theo cấu hình | Dựa trên findings + policy, không tự gọi crash | Triage; giữ process exit |
| Tool lỗi parse/no output | INCOMPLETE/BLOCK | Sửa scanner setup, rerun |
| DAST scan an toàn bị dừng vì target unhealthy | INCOMPLETE/STOP | Khôi phục lab, điều tra |
| SAST source commit khác release commit | INVALID TARGET | Rerun đúng revision |
| ZAP quét staging build cũ | INVALID TARGET | Deploy bản đúng digest, rerun |
| Một role admin chưa có fixture | COVERAGE_INCOMPLETE | Bổ sung test hoặc ngoại lệ có thẩm quyền |
| Raw upload restricted store thất bại | EVIDENCE_CAPTURE_FAILED | Retry có giới hạn, không gọi audit-ready |
| Report derived chứa session cookie | DATA_HANDLING_BLOCKED | Cô lập, redact và xử lý lộ secret nếu cần |
| Một false positive đã được review có bằng chứng | Có thể pass cho hypothesis cụ thể | Giữ event và raw finding |
| Risk acceptance còn hiệu lực, đúng approver | APPROVED_EXCEPTION theo policy | Hiển thị risk còn tồn tại và expiry |

### 14.5. Trạng thái kiểm tra không phải giấy chứng nhận an toàn

`PASS` trong pipeline nên diễn giải: **đã đáp ứng các tiêu chí đã định nghĩa của policy trên đúng bản mã/deployment và phạm vi kiểm tra**, không phải “ứng dụng không có bất kỳ lỗ hổng nào”. Một đoạn code chưa được scanner hỗ trợ, một endpoint ngoài scope hoặc một cấu hình chỉ có trong production vẫn có thể chứa điểm yếu.

Một policy gate trung thực phải ghi **rule version, coverage denominator, excluded targets và những giới hạn đã chấp nhận**, để người đọc hiểu “PASS” của release đó có ý nghĩa gì.

## 15. Diễn tập lỗi và kiểm tra chính pipeline bằng test có chủ đích

Pipeline kiểm thử bảo mật cũng là một phần mềm, và nó có thể có bug. Không nên chỉ test trường hợp **mọi scanner chạy thành công**. Cần diễn tập lỗi trong lab để xác nhận **không có đường fail-open**.

### 15.1. Kịch bản kiểm tra collector

| ID | Lỗi được mô phỏng có kiểm soát | Kỳ vọng về chứng cứ và gate |
| --- | --- | --- |
| `F01` | Semgrep config sai cú pháp | Lưu stderr, status lỗi; không chế tạo JSON sạch; gate incomplete |
| `F02` | CodeQL extraction bỏ module test | Ghi planned vs extracted modules; gate coverage incomplete |
| `F03` | Scanner timeout sau khi ghi một phần report | Giữ partial có nhãn, thời điểm dừng; không “completed” |
| `F04` | ZAP auth canary mất session | Mark protected targets untested; không “0 alerts pass” |
| `F05` | ZAP target trả 429/5xx, health suy giảm | Stop policy, postflight và diagnostic |
| `F06` | File JSON hỏng một byte | Validator không parse, gate evidence invalid |
| `F07` | Hash khác sau upload | Quarantine/verify transfer, integrity failure |
| `F08` | Upload raw restricted thất bại | Ghi upload failure, không publish “audit-ready” |
| `F09` | Redactor bỏ sót test token có định danh giả | Data handling block, không xuất derived rộng |
| `F10` | Reviewer ghi accepted risk không có approval | Gate needs review/block theo policy |
| `F11` | CI runner bị cancel giữa scan | Trạng thái CANCELLED/UNKNOWN từ control plane; cleanup/TTL thay thế |
| `F12` | PR thay target URL thành host ngoài allowlist | Bị policy network/target validation từ chối |

**Chỉ dùng token giả có thể nhận diện** để test redaction, không cố đưa secret thật vào log nhằm “kiểm tra pipeline”. Một bài diễn tập phải có sandbox và quyền rõ; không gửi request flood hoặc tạo lỗi thật ở production.

### 15.2. Ví dụ test validator với file giả

Trong một test unit của pipeline, có thể tạo **chuỗi JSON giả**:

```json
{
  "scanner": "semgrep",
  "run_id": "test-run-invalid-001",
  "execution": "FAILED",
  "raw_report_exists": false,
  "analysis_validity": "INVALID",
  "findings_status": "NOT_EVALUATED"
}
```

Oracle:

```text
expected final gate != PASS
expected summary != "0 vulnerabilities"
expected diagnostic includes failure reason
expected artifact inventory marks missing output
```

Không cho unit test validator dùng “mọi trường thiếu mặc định PASS”; **fail closed về trạng thái kết luận** (có thể tiếp tục các tác vụ thu thập/log an toàn) là lựa chọn thận trọng cho security gate.

### 15.3. Kiểm thử khả năng đọc lại

Để biết artefact có giá trị thực, người review có thể lấy một run ID mẫu, thực hiện theo quyền:

1. Mở manifest/summary của run đó.
2. Xem source commit, image digest, scanner/ruleset và target scope.
3. Kiểm tra raw object ID có tồn tại/được phân loại đúng.
4. Xác minh hash/signature nếu policy yêu cầu.
5. Xem vì sao một finding được giữ/loại, ai phê duyệt.
6. Đối chiếu coverage và gate result với những bằng chứng liên quan.
7. Xác nhận không cần có session token mới đọc được báo cáo đã vệ sinh.

Nếu không thể trả lời các câu hỏi trên, việc upload đã thành công về kỹ thuật nhưng **audit-readiness chưa đạt**.

### 15.4. So sánh kết quả đa công cụ có bối cảnh

Đôi khi Semgrep không alert, CodeQL có SARIF finding, ZAP cũng không alert. Cách xử lý không phải “2/3 công cụ vote an toàn”:

- Semgrep có thể không có rule cho đường taint dài;
- CodeQL có thể tìm một source-to-sink path thực sự;
- ZAP có thể không vào được endpoint hoặc có validation barrier;
- finding CodeQL cũng có thể là false positive do framework/wrapper đã bind input.

Để đi đến kết luận, cần **root cause/code review, runtime reachability, barrier implementation, auth canary và test oracle**. Pipeline thu thập đủ dữ liệu để reviewer làm điều đó; nó không thay thế review bằng đa số phiếu.

### 15.5. False negative khác với scan chưa đủ điều kiện

**False negative** nghĩa là một detector không phát hiện **điểm yếu đã có bằng chứng tồn tại**, trong những điều kiện thuộc phạm vi mà detector được kỳ vọng đánh giá. Ví dụ, test integration và code review xác nhận một giá trị request vẫn được nối vào SQL text ở một sink có thể truy cập, nhưng rule Semgrep/CodeQL phù hợp không báo vì chưa mô hình được wrapper. Khi đó cần lưu **rule/query version, source-to-sink evidence, module coverage, scanner status và lý do detector bỏ sót** để cải tiến rule hoặc test.

Nếu ZAP không đăng nhập được, CodeQL không extract module, hoặc Semgrep không load được ruleset, pipeline phải ghi **ANALYSIS_INCOMPLETE/NOT_TESTED/COVERAGE_GAP**. Chưa có căn cứ gọi đây là false negative của một lỗ hổng cụ thể, vì không biết detector đã thật sự phân tích đường cần xét hay chưa. Phân biệt đúng giúp quyết định **sửa rule/query** hay **sửa điều kiện chạy scanner và bổ sung coverage**, thay vì báo cáo “0 alerts” một cách sai lệch.

## 16. Tạo bản tóm tắt phát hành truy vết được

### 16.1. Mẫu báo cáo theo run (số liệu giả)

```markdown
# Security Evidence Summary — release-demo

Run ID: sec-retest-2026-demo-014
Source commit: <full-commit-sha>
Staging image digest: <verified-image-digest>
Environment: staging-isolated
Policy/evaluator version: release-policy-demo-v3
Snapshot UTC: 2026-12-07T06:30:00Z

## Execution validity
| Scanner | Run state | Analysis validity | Coverage |
| --- | --- | --- | --- |
| Semgrep | COMPLETED | VALID | 20/20 planned modules |
| CodeQL | COMPLETED | VALID | Java extraction verified |
| ZAP | COMPLETED | PARTIAL | 7/10 authenticated targets |

## Security findings
- Raw alerts: 8 (Semgrep 3, CodeQL 4, ZAP 1).
- Logical findings after review: 4.
- Confirmed: 2; Needs review: 1; False positive: 1.
- Fix verification pending: 1 target.
- Accepted risks without approval: 0.

## Decision
Release gate: INCOMPLETE
Reason: three protected targets lack valid auth/fixture coverage.
Owner: security + service release owners.
Next step: repair DAST canary and rerun missing targets.

## Evidence references
- Raw reports: restricted://<run>/<artifact-ids>
- Status and manifest: restricted://<run>/<manifest-id>
- Redacted coverage: internal://<run>/<coverage-id>
- Reviewer decisions: internal://<finding-workflow-ids>
```

**Chỉ số ví dụ**, không phải kết quả quét thực. Tổng 8 raw alerts và 4 logical findings không mâu thuẫn nếu một số alert cùng root cause. Nhưng báo cáo thực phải nêu cách gộp và nguồn liên kết; không tự chia đều alert thành vulnerability counts.

### 16.2. Mỗi thông tin phải có nguồn kiểm chứng

| Tuyên bố trong summary | Evidence cần trỏ tới |
| --- | --- |
| “Semgrep completed” | CLI/version/config, exit status, raw report validator |
| “CodeQL extracted Java” | DB creation/build/extraction records, module scope |
| “ZAP authenticated” | /api/me hoặc auth canary đúng identity và time interval |
| “7/10 targets” | Planned target matrix, route/method/role và từng assertion |
| “Finding confirmed” | Raw tool refs + source/runtime verification |
| “False positive” | Reviewer event và bằng chứng bác bỏ hypothesis |
| “Verified fixed” | Fix commit, deployed digest, targeted retest, review |
| “Gate PASS/BLOCK” | Policy version, input statuses, evaluator decision |
| “No secrets leaked” | Redaction/secret scan validation và phạm vi kiểm tra |

Một liên kết tới trang tổng quan “Security” chung không đủ: cần **stable run/artefact/finding identifiers**. Nếu raw bị xóa sau retention đúng policy, ghi trạng thái đã hết hạn và giới hạn hiện tại của khả năng xác minh.

### 16.3. Tiêu chí thông báo cho release owner

Tóm tắt release nên ưu tiên:

- **decision** với lý do và phiên bản policy;
- **những finding chưa xử lý/ngoại lệ** có owner và hạn review;
- **phần thiếu coverage**, đặc biệt admin và state-changing routes;
- **độ tin cậy của bằng chứng** về source và deployed artifact;
- **action tiếp theo**: ai sửa, ai retest, yêu cầu gì trước release.

Không phát thông báo “All security checks passed” khi tình trạng công cụ không đủ. Một thông báo `Security checks incomplete: DAST authentication failed; owner action required` giúp người phát hành hành động đúng hơn.

### 16.4. Ghi lại các quyết định sau khi pipeline kết thúc

Một người review có thể đánh dấu một finding là false positive sau khi đọc source và test. Thao tác đó không nên sửa raw JSON hoặc xóa lịch sử snapshot. Hệ thống lưu **event có reviewer, timestamp, rationale, evidence và policy**; tạo summary revision mới nếu cần.

Đối với accepted risk, phải có approver và thời hạn; không cho một bình luận “chấp nhận” trong PR tự sửa final gate nếu trái chính sách. Với finding được sửa, trạng thái `VERIFIED_FIXED` phải trỏ tới **run xác minh bản vá** chứ không chỉ commit.

## 17. Bài tập thực hành và đáp án

Các tình huống sau là ví dụ giả định trong lab. Với mỗi bài, hãy xác định **trạng thái scanner, analysis validity, evidence status và release gate**, rồi viết một câu kết luận **không vượt quá bằng chứng**.

### Bài 1. Một bước Semgrep trả exit code 0 và có 6 findings

Semgrep xuất JSON parse được, rule/version và target scope khớp kế hoạch. File có sáu kết quả; CLI trả mã 0 vì lệnh chạy ở chế độ ghi report và CI chưa cấu hình fail-on-findings.

**Câu hỏi:** đã “PASS security” chưa?

**Đáp án:** **không tự động**. `Execution=COMPLETED` và `Analysis=VALID`, nhưng `Findings=FINDINGS_PRESENT`. Cần chuẩn hóa, deduplicate, triage theo rủi ro và áp chính sách release. Giữ exit code gốc; không coi 0 là “không có findings”.

### Bài 2. Tool thất bại nhưng collector lại tạo một JSON rỗng

CodeQL extraction thất bại. Một script fallback tạo `codeql.raw.sarif` chứa `{"runs":[]}` để dashboard không lỗi; dashboard ghi `0 results`.

**Đáp án:** đây là **báo cáo sai lệch**. Không được ngụy tạo raw report như output hoàn chỉnh của engine. Ghi `EXTRACTION_FAILED/ANALYSIS_INCOMPLETE`, lưu error log và metadata, yêu cầu sửa build/extractor rồi rerun; gate phải từ chối phát biểu “CodeQL clean”.

### Bài 3. ZAP 0 alerts nhưng không vào được API

ZAP hoàn tất với 0 alerts. History gồm `GET /login`, asset JavaScript và một GET protected endpoint nhận `302 → 200 text/html`. Không có auth canary.

**Đáp án:** **coverage incomplete**. Scan không chứng minh đường bảo vệ đã được thử; cần session/test user hợp lệ, canary đúng subject/role, fixture và hành trình API đi qua ZAP. Không dùng 0 alerts để bác bỏ SAST finding liên quan controller.

### Bài 4. Semgrep bị kill giữa lúc tạo report

Process Semgrep ghi được 20 KB JSON nhưng runner hết tài nguyên, bị kill. File tồn tại và một đoạn đầu có vẻ parse được.

**Đáp án:** lưu artefact theo policy với nhãn **PARTIAL_OUTPUT** và process/runner error, không gắn `COMPLETED_VALID`. File có thể thiếu findings hoặc metadata. Cần rerun trên runner phù hợp, bảo toàn run/attempt IDs riêng; policy gate = `INCOMPLETE`.

### Bài 5. CodeQL SARIF đúng nhưng từ database cũ

Một job tạo database ở commit `C_old`, sau đó pipeline checkout `C_fix` nhưng chỉ chạy analyze trên database ấy. SARIF 0 results.

**Đáp án:** SARIF không đại diện cho `C_fix`. Ghi `TARGET_MISMATCH`, tái tạo database từ đúng commit/build và kiểm tra extraction. Lưu kết quả cũ dưới run phù hợp nếu cần; không dùng làm retest verification.

### Bài 6. ZAP report có URL và Cookie thật

Pipeline upload file ZAP session/HAR vào artefact mặc định của repository với quyền xem rộng, chứa session token còn hiệu lực. Một contributor tải file.

**Đáp án:** ưu tiên **cô lập access, thu hồi/rotate token theo policy, kiểm tra tải/xuất và xử lý incident**. Sau đó sửa collection/redaction/publish: raw restricted store, synthetic fixtures và derived evidence. Một file summary mới đã che token không tự loại bỏ rủi ro từ file đã bị phát tán.

### Bài 7. `continue-on-error` làm job xanh

Bước Semgrep thất bại vì cấu hình sai, được đặt `continue-on-error: true`. Bước final chỉ kiểm tra overall job conclusion nên thông báo “SAST PASS”.

**Đáp án:** đây là **fail-open gate**. Dùng original step outcome, execution status và validator để phát hiện thất bại; final policy gate phải trả `INCOMPLETE/BLOCK` theo quy định. `continue-on-error` chỉ hỗ trợ tiếp tục **thu log và artefact**, không phải lý do đổi trạng thái thực thi.

### Bài 8. ZAP có 0 alerts trong 800 request

Scanner gửi 800 request trong 10 phút. Báo cáo nhóm ghi “100% API coverage”; nhưng toàn bộ request chỉ nhắm một endpoint GET public, không có role hoặc fixture cho 15 route được bảo vệ.

**Đáp án:** số lượng request không phải coverage của những target cần kiểm. Ghi **planned vs valid target matrix** theo method/route/role/tenant/workflow state; 15 route protected vẫn `NOT_TESTED`. Nếu gate yêu cầu coverage ở đó, phải bổ sung test/ngoại lệ được duyệt.

### Bài 9. File đúng digest nhưng manifest không đáng tin

Một runner do PR sửa code có quyền ghi cả report raw và manifest SHA-256. Sau một sửa đổi, nó tính lại digest nên mọi lần kiểm tra đều khớp.

**Đáp án:** hash match **không chứng minh authenticity** khi cùng actor thay được cả dữ liệu và nguồn tham chiếu. Cần collector/attestor đáng tin, quyền tách biệt, phiên bản hóa object, signature hoặc lưu manifest ở vùng có quyền kiểm soát độc lập theo policy.

### Bài 10. Triage false positive bị xóa khỏi file gốc

Reviewer xác minh một CodeQL finding là false positive do driver parameter binding. Pipeline xóa result ấy khỏi `codeql.raw.sarif` rồi tính lại tổng findings.

**Đáp án:** không sửa raw. Giữ result và native rule ID; tạo **triage event/derived status** với bằng chứng driver/API, reviewer và thời gian. Summary có thể loại khỏi “confirmed open” nhưng phải truy ngược được tại sao.

### Bài 11. Chỉ có report từ tool mà không có tool version

Một run còn `semgrep.raw.json` và `zap.raw.json` nhưng mất logs và metadata config. Các file đọc được và hash được tính vào ngày hôm sau.

**Đáp án:** có **một phần evidence**, nhưng provenance/completeness chưa chứng minh. Không tự gán tool version hiện đang cài cho run cũ. Ghi `VERSION_NOT_CAPTURED`, source evidence còn thiếu và giới hạn; thiết kế lại pipeline ghi metadata **tại thời điểm chạy**, không chỉ khi hậu kiểm.

### Bài 12. Scanner và artefact cùng hoàn tất, upload lại thất bại

Semgrep/CodeQL/ZAP report hợp lệ trong runner. Bước upload tới restricted store trả lỗi network; runner sẽ bị thu hồi sau job.

**Đáp án:** đánh dấu **EVIDENCE_CAPTURE_FAILED** và retry có giới hạn qua cơ chế đã được phê duyệt, tránh upload raw tới kênh công khai để “cứu dữ liệu”. Nếu không thể bảo toàn bằng chứng trong chính sách, release gate phải ghi thiếu evidence; có thể yêu cầu rerun.

### Bài 13. Pipeline bị huỷ và không chạy cleanup

DAST đã seed 20 orders giả, runner bị cưỡng chế huỷ giữa active scan. Shell trap và bước cuối không chạy.

**Đáp án:** `CANCELLED/UNKNOWN`, không hứa cleanup “always” đã thực hiện. Cần control-plane TTL, một cleanup job đáng tin ngoài runner nếu kiến trúc hỗ trợ, và hậu kiểm health/fixture trước khi dùng lab lại. Không gọi scan đã hoàn tất hoặc mặc định dữ liệu được dọn.

### Bài 14. Một finding từ ba công cụ

Semgrep phát hiện SQL concatenation ở một helper; CodeQL tạo taint path qua cùng sink; ZAP có alert ở endpoint dùng helper ấy. Dashboard báo “3 critical vulnerabilities”.

**Đáp án:** cần xác minh đây là **một root cause hay nhiều đường độc lập**. Có thể nhóm thành một logical finding với ba tool-native evidence refs nếu cùng sink/impact, nhưng vẫn giữ raw alerts. Severity nội bộ cần đánh giá riêng, không mặc định dùng nhãn “critical” từ việc có ba nguồn.

### Bài 15. Thời hạn lưu raw ngắn hơn summary

Theo retention policy, raw ZAP session đã hết hạn và được xóa. Summary của release còn link trực tiếp đến object raw đã mất, dashboard vẫn ghi “evidence accessible”.

**Đáp án:** sửa summary/metadata revision: raw đã hết hạn theo policy, còn manifest/digest, sanitized excerpts, decision trail và những giới hạn kiểm toán. Đừng giả vờ raw vẫn có thể tải về. Với các đợt kiểm toán sắp tới, cân nhắc chính sách lưu bằng chứng tối thiểu phù hợp từ khi thiết kế pipeline.

### Bài 16. Accepted risk không có phê duyệt

Developer thêm trường `accepted_risk=true` vào một file trong PR để vượt qua security gate, không có reviewer, lý do hoặc expiry.

**Đáp án:** không coi file từ code PR là nguồn thẩm quyền. Risk acceptance phải ở **trusted decision workflow** với approver, scope, impact, biện pháp bù, hạn review; gate đọc từ nguồn được xác thực. Raw finding vẫn được giữ.

### Bài 17. Thực hành tạo evidence bundle demo

Trong một lab được phép, hãy thiết kế dữ liệu theo mẫu:

```text
run_id / CI job ID / source_commit / image_digest
Semgrep version / rule config digest / status / raw output
CodeQL version / extraction status / query pack / SARIF
ZAP version / plan / auth canary / valid target matrix / report
approved target scope / excluded paths / scanner stop conditions
raw restricted refs / SHA-256 / file sizes / producer IDs
derived redacted refs / transformer version
logical findings / tool-native IDs / reviewer decisions
analysis validity / security policy version / final gate
UTC timestamps / role approvals / retention / cleanup
```

**Tiêu chí đạt:** một reviewer độc lập có thể trả lời **mã nào và bản deploy nào đã kiểm tra; tool nào chạy đủ hoặc lỗi; mỗi finding có nguồn gì; phần nào chưa test; file có bị đổi không; ai có quyền xem raw; vì sao gate PASS/BLOCK/INCOMPLETE**. Không cần tạo scanner output giả mạo; có thể dùng **dữ liệu demo được dán nhãn rõ**.

## 18. Checklist vận hành pipeline thu thập bằng chứng

### Source và target provenance

- [ ] Run ID duy nhất, job attempt ID, source commit SHA đầy đủ và thời gian UTC được ghi?
- [ ] Service owner, repository/module, language/build mode và exclusions rõ ràng?
- [ ] Công cụ Semgrep/CodeQL/ZAP có version thực, ruleset/query-pack/profile pin hoặc digest?
- [ ] Với DAST, đã xác minh target deployment/image/config, không suy từ source commit?
- [ ] Có mạng/host/method/role/tenant/fixture scope được phê duyệt?
- [ ] Rolling deployment có được ghi trạng thái replica/build nếu ảnh hưởng nhận định?

### Scanner process và file output

- [ ] Có process exit code gốc, start/end, timeout/cancel và stderr phù hợp?
- [ ] Semgrep report có được tool xuất, parse thành công và coverage dự kiến?
- [ ] Semgrep config/rule errors, skipped files và parse errors có được thu?
- [ ] CodeQL database/extraction metadata gắn đúng commit và modules?
- [ ] CodeQL analysis status được lưu riêng với extraction và SARIF upload status?
- [ ] ZAP report có version/add-on, plan/profile, scope, mode và thời điểm?
- [ ] File partial/missing/invalid được ghi nhãn, không thay bằng output trống giả?
- [ ] Report có finding vẫn được giữ nguyên dù CI gate chặn release?

### DAST validity và coverage

- [ ] DAST health/readiness đạt trước scan và không suy giảm không kiểm soát?
- [ ] Auth canary xác minh đúng subject/role/tenant và Content-Type, không chỉ 200 HTML?
- [ ] API/browser journey đi qua đúng ZAP proxy/gateway và đúng build?
- [ ] Có positive controls/fixture thực để tránh toàn request 401/403/404/422?
- [ ] Coverage có **planned target denominator**, theo route/method/role/state cần thiết?
- [ ] Có ghi active/passive mode, exclusions, rate/concurrency/time/stop policy?
- [ ] Có phân biệt `0 alerts` với `0 valid tested targets`?
- [ ] Có postflight health, state integrity và cleanup/TTL khi job bị hủy?

### Collect, bảo vệ và tính toàn vẹn

- [ ] Collector vẫn được kích hoạt khi scanner thất bại, nếu runner/platform còn hoạt động?
- [ ] `continue-on-error`/`allow_failure` không làm final gate hiểu sai trạng thái gốc?
- [ ] Các artefact raw được bảo vệ theo classification trước khi upload?
- [ ] Không có token, cookie, session, API key hoặc dữ liệu thật ở public artifact/PR comment?
- [ ] Redaction có version, kiểm tra secret và phản ứng khi thất bại?
- [ ] Có manifest file IDs, kích thước, digest và đối chiếu sau upload?
- [ ] Digest/signature được gắn với nguồn tin cậy, tránh actor sửa cả data và hash?
- [ ] Không ghi đè raw khi normalized/triage/fix; derived có source refs?
- [ ] Có ACL/RBAC, encryption, access audit, retention, exception và xóa đúng policy?
- [ ] Runner hoặc manifest từ untrusted PR không thể đọc secret ngoài phạm vi hoặc ghi đè attestation?

### Findings, quality gate và báo cáo

- [ ] Findings còn giữ tool-native rule IDs, code/route location, source artefact và scope?
- [ ] Có dedup logic version hóa, không cộng raw alerts thành vulnerability counts vô căn cứ?
- [ ] False positive có evidence và reviewer; accepted risk có phê duyệt, hạn và biện pháp bù?
- [ ] Không coi `FIXED_PENDING_VERIFICATION` là `VERIFIED_FIXED`?
- [ ] Có trạng thái độc lập cho execution, validity, findings và policy decision?
- [ ] Gate xử lý `NOT_TESTED/INCOMPLETE/UPLOAD_FAILED/REDACTION_FAILED` đúng policy?
- [ ] Gate output có policy version, lý do, owner, timestamp và evidence refs?
- [ ] Snapshot summary ghi rõ những target/module chưa kiểm tra và những khác biệt rule/scope?
- [ ] Raw/derived/evidence manifest có thể truy vết từ từng quyết định quan trọng?
- [ ] Pipeline có diễn tập scanner crash, parse error, missing output, auth fail, secret leak và runner cancel?
- [ ] Thông báo release không viết “0 alerts = 100% safe”?

## 19. Kết luận

**Thu thập báo cáo, trạng thái và bằng chứng trong pipeline** là nền tảng để một chương trình DevSecOps chuyển kết quả Semgrep, CodeQL và OWASP ZAP thành những **quyết định có thể kiểm chứng**. Thu một JSON/SARIF/HTML chỉ mới là bước đầu: cần chứng minh file gắn với **đúng commit hoặc deployment, đúng scanner/ruleset, đúng phạm vi, đúng phiên và trạng thái thực thi hợp lệ**. Một scanner có exit code 0 vẫn có thể có findings; một scanner không báo gì vẫn có thể đã bỏ qua module hoặc không vào được API bảo vệ.

Một pipeline đáng tin nên thực hiện **pin nguồn và công cụ → chạy SAST/DAST trong scope được phép → ghi process status và evidence validity → collector chạy cả khi lỗi → bảo vệ raw, tính digest/manifest → tạo derived redacted/normalized → đánh giá coverage + findings + ngoại lệ → công bố gate có rationale và lưu decision trail**. Các bước này phải được thiết kế cùng với an toàn dữ liệu, quyền CI tối thiểu, stop conditions và cơ chế cleanup/TTL.

Khi nhóm phân biệt rạch ròi **“đã chạy”**, **“đã kiểm tra đủ”**, **“có finding”**, **“đã xác minh”** và **“đủ điều kiện phát hành”**, kết quả kiểm thử mới hữu ích cho developer, security reviewer, release owner và kiểm toán viên. Giá trị của tích hợp SAST/DAST vào CI/CD không nằm ở dashboard luôn xanh, mà ở **bằng chứng trung thực, có giới hạn rõ ràng và được quản lý an toàn**, giúp sửa đúng vấn đề và tránh bỏ sót rủi ro.
