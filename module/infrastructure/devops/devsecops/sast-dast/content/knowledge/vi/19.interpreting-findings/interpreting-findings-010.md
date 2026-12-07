# Lưu trữ báo cáo gốc, nhật ký và tóm tắt phục vụ kiểm toán

Một nhóm DevSecOps chạy **Semgrep**, **CodeQL** và **OWASP ZAP** trong CI/CD. Dashboard hiện “0 cảnh báo mới”, nhưng ba tháng sau kiểm toán viên hỏi: *Ứng dụng nào đã được kiểm tra, ở commit nào, công cụ và bộ quy tắc phiên bản nào, phần nào không quét được, bằng chứng gốc nằm ở đâu và ai đã quyết định đóng các cảnh báo?* Nếu nhóm chỉ còn ảnh chụp màn hình hoặc một bảng tổng hợp đã chỉnh sửa, rất khó trả lời đáng tin cậy.

Trong module **DEVSECOPS_SAST_DAST**, SAST phân tích mã nguồn hoặc artefact chương trình, còn DAST quan sát ứng dụng đang chạy. Cả hai có thể tạo **báo cáo, nhật ký thực thi, dữ liệu bao phủ và bằng chứng xác minh finding**, nhưng ý nghĩa các artefact khác nhau. Một báo cáo SARIF có `results: []` không tự chứng minh CodeQL đã phân tích hết repository; một tệp ZAP JSON không có alert không tự chứng minh scanner đã đăng nhập đúng user hoặc đi tới endpoint bảo vệ. Lưu trữ phục vụ kiểm toán phải giữ được **nguồn gốc, tính toàn vẹn, bối cảnh, giới hạn và diễn biến xử lý** của từng kết luận.

Bài thuộc chương **Đọc kết quả**, tập trung vào ba lớp hồ sơ: **bằng chứng gốc có kiểm soát truy cập**, **dữ liệu đã chuẩn hóa/che thông tin nhạy cảm**, và **tóm tắt có thể truy vết** cho người quản lý, reviewer và kiểm toán viên. Nội dung chỉ minh họa trên dự án và môi trường lab giả định; không giả vờ đã thực hiện scan, không đặt thời hạn lưu cố định thay chính sách tổ chức và không yêu cầu lưu dữ liệu cá nhân/secret nhiều hơn cần thiết.

> **Nguyên tắc xuyên suốt:** lưu được một file không đồng nghĩa lưu được **bằng chứng đáng tin**. Cần biết file đó đến từ đâu, gắn với lần chạy nào, có đầy đủ hay không, đã thay đổi chưa, ai được xem, ai sửa diễn giải và phần nào vẫn chưa được xác minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **raw report**, **execution log**, **supporting evidence**, **normalized findings**, **triage decisions** và **audit summary**.
2. Tạo hồ sơ lần chạy gồm build/commit, service, môi trường, phạm vi, scanner/ruleset/query-pack version, tài khoản thử nghiệm, timestamps và kết quả kiểm tra sức khỏe/độ bao phủ.
3. Hiểu những artefact thực tế của **Semgrep JSON**, **CodeQL SARIF**, **ZAP report/session/history** và các log CI/CD; biết những điều mỗi nguồn **không chứng minh**.
4. Tạo **manifest** và kiểm tra digest SHA-256 từ bytes thực của file; phân biệt integrity, authenticity và chuỗi bàn giao chứng cứ.
5. Xây chính sách **phân quyền, mã hóa, redaction, lưu giữ, xóa an toàn và ngoại lệ giữ hồ sơ** mà không tự công bố dữ liệu nhạy cảm.
6. Truy vết một finding từ báo cáo gốc tới bản vá, kiểm tra hồi quy và trạng thái đóng; phân biệt **false positive** với **accepted risk** và **scan incomplete**.
7. Viết báo cáo tóm tắt trung thực, nêu rõ **bao phủ, mức tin cậy, giới hạn, rủi ro còn mở và người chịu trách nhiệm**.
8. Tích hợp thu thập, xác minh và xuất bản artefact vào CI/CD, kể cả khi một job thất bại hoặc bị dừng vì lý do an toàn.

## 2. Vì sao kết quả scan cần một hồ sơ kiểm toán, không chỉ báo cáo đẹp?

Kiểm toán không đơn thuần kiểm tra có hay không một file PDF/HTML. Người đọc cần tái lập **chuỗi quyết định dựa trên bằng chứng**:

```mermaid
flowchart TD
    A[Source commit / deployed build] --> B[Scan plan + scope + config]
    B --> C[SAST/DAST execution]
    C --> D[Raw tool reports + execution logs]
    D --> E[Integrity manifest + protected storage]
    E --> F[Normalized findings + coverage review]
    F --> G[Human validation / triage / exception decision]
    G --> H[Fix, retest and reviewer approval]
    H --> I[Audit summary with stable evidence references]
    D -. Preserve original .-> I
    G -. Append decision trail .-> I
```

### 2.1. Sáu câu hỏi một hồ sơ phải trả lời

| Câu hỏi kiểm toán | Bằng chứng tối thiểu cần có | Nếu thiếu sẽ ra sao? |
| --- | --- | --- |
| **Cái gì đã được kiểm tra?** | Service, repo/commit hoặc container digest, API/deployment | Khó biết finding thuộc phiên bản nào |
| **Đã kiểm tra thế nào?** | Tool/version, ruleset, query pack, profile, scope, scan mode | Không tái hiện hoặc giải thích kết quả được |
| **Đã chạy thành công đến đâu?** | Start/end, exit status, extraction/preflight, auth canary, coverage và lỗi | “0 alerts” có thể là scan rỗng |
| **Đã tìm thấy gì?** | Raw findings, vị trí, rule ID, request/trace đã kiểm soát | Chỉ còn số tổng không đủ chứng minh nhận định |
| **Đã quyết định gì và vì sao?** | Reviewer, thời điểm, bằng chứng, false-positive rationale, risk acceptance | Không biết ai chịu trách nhiệm và kết luận có cơ sở không |
| **Sau đó thế nào?** | Fix commit, retest, trạng thái mới, ngoại lệ hết hạn, kế hoạch theo dõi | Không chứng minh công việc đã được xử lý |

Một dữ liệu đo đúng nhưng **không gắn thời điểm** có thể bị dùng để báo cáo cho release khác. Một kết luận đúng ở staging **không tự chứng minh** production đã có cùng artefact hoặc cấu hình. Vì vậy phải luôn ghi **phạm vi và đối tượng cụ thể**.

### 2.2. “Scan completed”, “scan healthy” và “no findings” là ba khái niệm

Ví dụ:

```text
ZAP process: exit status 0
Application readiness: PASS
Authenticated canary: FAIL (redirect to /login)
Protected routes tested: 0 / 12
ZAP alerts: 0
```

Kết luận đúng không phải “12 route không có lỗ hổng”, mà là **authenticated coverage incomplete**. Ngược lại, một lần quét có finding nghiêm trọng vẫn có thể hoàn tất kỹ thuật và có dữ liệu đủ tốt để triage. Hồ sơ kiểm toán phải tách **trạng thái công cụ**, **tình trạng đích**, **độ bao phủ** và **kết quả bảo mật**.

### 2.3. Không đánh đồng số lượng alert với rủi ro

Semgrep/CodeQL có thể báo nhiều vị trí của cùng một nguyên nhân mã nguồn; ZAP có thể tạo nhiều alert trên cùng endpoint với nhiều tham số; một rule có thể có false positive. Do đó, **100 alerts** không nhất thiết là 100 lỗ hổng độc lập, và **0 alerts** không chứng minh an toàn. Muốn tổng hợp phải giữ phương pháp **group/deduplicate**, nguồn finding và những nhận định do con người xác minh.

## 3. Sáu nhóm artefact: từ raw evidence tới tóm tắt

| Nhóm | Mục đích | Ví dụ | Có được ghi đè bản gốc không? |
| --- | --- | --- | --- |
| **Raw scanner output** | Giữ kết quả công cụ xuất tại thời điểm chạy | Semgrep JSON, CodeQL SARIF, ZAP JSON/XML/HTML tùy profile | **Không**, tạo phiên bản mới khi chạy lại |
| **Execution/health logs** | Giải thích công cụ chạy và đích phản hồi ra sao | Runner status, stdout/stderr đã phân loại, ZAP job log, auth/health canary | Không sửa log gốc tùy tiện |
| **Scope/config/provenance** | Chứng minh đối tượng, ruleset, mode, toolchain | Commit SHA, build digest, pinned config, query-pack ID | Giữ snapshot/identifier theo run |
| **Corroborating evidence** | Xác minh giả thuyết hoặc bác bỏ false positive | Code excerpt, test assertion, sanitized request ID, DB fixture result | Bảo vệ và liên kết nguồn |
| **Normalized findings & triage** | Đồng nhất dữ liệu cho workflow | Finding ID, status, owner, confidence, links | Có thể cập nhật **có lịch sử**; không thay raw |
| **Audit/management summary** | Giúp ra quyết định và đáp ứng câu hỏi kiểm toán | Scope, KPI, findings mở/đóng, gaps, sign-offs | Version hóa theo mốc báo cáo |

### 3.1. Bản gốc không đồng nghĩa phải công khai nguyên văn

**Bản gốc (raw)** là artefact **được scanner/runner tạo ra trước các biến đổi phục vụ báo cáo**. Nó có thể chứa URL có query nhạy cảm, `Cookie`/`Authorization`, stack trace, đoạn mã nội bộ, email hoặc response body. Bản raw phải được đưa vào vùng **truy cập hạn chế**, mã hóa và tuân chính sách retention ngay từ đầu; không gửi thẳng lên chat công khai, artifact web public, issue tracker mở hoặc email không kiểm soát.

Nếu chính sách không cho phép thu một loại dữ liệu nhạy cảm, hãy **giảm thu thập tại nguồn** hoặc điều chỉnh scanner trước khi chạy. Nếu phải giữ bản raw phục vụ điều tra, bảo đảm có căn cứ, mục đích, quyền truy cập và thời hạn. Không dùng khẩu hiệu “phục vụ kiểm toán” để giữ vô hạn mọi token hoặc dữ liệu người dùng.

### 3.2. Bản chuẩn hóa là sản phẩm phát sinh, không thay nguồn

Một lớp xử lý có thể chuyển:

```text
Semgrep JSON + CodeQL SARIF + ZAP JSON
       ↓ adapter, normalization, policy
Finding ID / tool / location / severity / confidence / status
       ↓ reviewer decision + source references
Audit summary
```

Trong quá trình chuẩn hóa, có thể **mất thông tin**: engine-specific property, code flow, partial fingerprint, scan coverage hoặc request details. Cần giữ **con trỏ tới bản raw**, adapter version và thông tin loại bỏ/redact. Đừng xóa raw rồi nói “mọi trường đều đã được chuẩn hóa”.

### 3.3. Báo cáo tóm tắt phải là một snapshot có định danh

Một dashboard động có thể thay đổi sau khi reviewer cập nhật trạng thái. Khi trình bày số liệu cho kiểm toán ở mốc release, hãy tạo snapshot/record có:

- ngày UTC và khoảng thời gian bao phủ;
- commit/deploy/run IDs tham gia tổng hợp;
- bộ lọc/taxonomy và quy tắc gộp finding;
- tình trạng scanner và những lần chạy thiếu;
- tỷ lệ coverage theo đơn vị đã định nghĩa;
- người review, quyết định và các evidence references;
- version của chính bản tóm tắt.

Không được dùng một bảng sống hôm nay làm bằng chứng **chính xác số liệu ở ba tháng trước** nếu không có lịch sử hoặc snapshot đã bảo toàn.

## 4. Hồ sơ tối thiểu cho từng scan run

Mỗi lần chạy nên có **run ID ổn định và duy nhất** để liên kết artefact. Run ID có thể dùng ID CI job cộng project/release; không nên chứa mật khẩu, token hoặc thông tin cá nhân.

### 4.1. Scan provenance: những trường nên thu

| Trường | Ví dụ minh họa | Tác dụng |
| --- | --- | --- |
| `run_id` | `devsecops-2026-demo-042` | Liên kết các artefact cùng lượt |
| `service / owner` | `orders-api / security-review-team` | Biết ai chịu trách nhiệm |
| `source_commit` | `<full-commit-sha>` | Biết mã đã phân tích |
| `build / image digest` | `<artifact-id / immutable-digest>` | Gắn DAST vào bản triển khai |
| `environment` | `staging-isolated` | Tránh nhầm với production |
| `started_at / ended_at` | UTC theo ISO 8601 | Đối chiếu log và thời điểm thay đổi |
| `tool / version` | Semgrep, CodeQL, ZAP và bản đã cài | Tái hiện công cụ |
| `ruleset / query pack` | Version/pin/digest | Tái hiện logic phát hiện |
| `config / profile` | Đường dẫn và digest của bản cấu hình đã dùng | Biết exclusions, scope và scan mode |
| `scope / exclusions` | Repos, modules, hosts, methods, APIs | Giải thích điều đã/không được kiểm tra |
| `auth / roles` | Ký hiệu account test/role/tenant, **không lưu token** | Đánh giá coverage |
| `health / completeness` | PASS/FAIL + lý do | Tách scan thành công khỏi quét lỗi |
| `CI executor` | Pipeline/job ID, runner image ID | Truy vết hạ tầng chạy |
| `manifest_id` | ID hồ sơ cùng hashes | Kiểm tra nội dung artefact |

Không phải tool nào cũng xuất mọi trường. Nếu giá trị thiếu, ghi **UNKNOWN/NOT_CAPTURED** cùng nguyên nhân, đừng bịa phiên bản hoặc gán một scanner version mặc định.

### 4.2. Phân biệt đối tượng SAST và DAST

**Semgrep/CodeQL** thường phân tích source tại **một commit**, với tập file, ngôn ngữ, build/extractor, ruleset và path exclusions cụ thể. Một CodeQL database được tạo từ build khác commit mục tiêu có thể khiến kết quả không gắn đúng artefact.

**ZAP** tương tác với **deployed service** theo URL/host, role, cookies/session, workflow, state của fixture và cấu hình proxy. Mã commit trong repository chỉ mô tả dự định; nếu không xác minh container/image/deployment ID, **không thể tự khẳng định** ZAP đã quét đúng build từ commit đó.

### 4.3. Ví dụ manifest mô tả run (không phải file có thật)

```yaml
schema_version: "audit-bundle-v1"       # Quy ước nội bộ minh họa
run_id: "devsecops-2026-demo-042"
service: "orders-api"
environment: "staging-isolated"
source_commit: "<full-commit-sha>"
deployed_artifact: "<verified-image-digest>"
started_at_utc: "2026-12-07T01:10:00Z"
ended_at_utc: "2026-12-07T01:18:00Z"
scope:
  code_modules: ["service/orders"]
  approved_hosts: ["orders.staging.example.test"]
  api_roles: ["guest-test", "customer-a-test"]
  exclusions: ["external-idp", "real-payment"]
scanners:
  - name: "Semgrep"
    version: "<captured-version>"
    config_digest: "<sha256-from-actual-config>"
  - name: "CodeQL"
    version: "<captured-version>"
    query_pack_ref: "<exact-pack-version-or-digest>"
  - name: "OWASP ZAP"
    version: "<captured-version>"
    scan_profile_digest: "<sha256-from-actual-profile>"
completion:
  source_scan: "PASS"
  dast_auth_canary: "PASS"
  dast_protected_routes: "7/9"
  disposition: "PARTIAL_COVERAGE"
evidence_manifest: "manifest-of-files.yml"
```

Các timestamp, tỷ lệ, ID và kết quả trên đều **giả định để minh họa cấu trúc**, không phải bằng chứng rằng một job thực tế đã chạy. Manifest còn cần phân quyền, chữ ký/điểm neo xác thực khi chính sách yêu cầu và hash của **từng artefact gốc**.

### 4.4. Cần ghi dấu thời điểm nào?

Nên có **thời điểm bắt đầu/kết thúc toàn bộ pipeline**, **thời điểm chạy từng scanner**, **thời điểm ZAP thực sự gửi request**, **mốc xác thực mất/được làm mới**, **thời điểm tạo báo cáo** và **thời điểm reviewer ký quyết định**.

Ưu tiên UTC ISO 8601 có offset rõ ràng, đồng bộ đồng hồ runner/target theo hạ tầng cho phép. Timestamp của máy không đồng bộ hoặc file copy sang server khác có thể làm sai thứ tự sự kiện; **thời gian file modified trên đĩa không phải bằng chứng duy nhất của chuỗi lịch sử**.

## 5. Loại artefact nào của từng công cụ nên giữ?

### 5.1. Semgrep

| Artefact | Nội dung cần giữ | Điểm mù |
| --- | --- | --- |
| JSON gốc | Findings, rule IDs, paths/regions, messages và metadata theo schema phiên bản | Không chứng minh mọi rule/file đã được kiểm tra nếu thiếu run context |
| Scanner version + config/rules pin | Engine và rule semantics | Quy tắc tải từ remote có thể thay đổi nếu không pin |
| Execution summary/log | Exit code, parse errors, timeout, skipped files, config error | Log có thể chứa đường dẫn/chi tiết nhạy cảm |
| Source commit & scope | Code nào đã được phân tích, exclusions | Không nói gì về reachability runtime |

Ví dụ **lệnh minh họa** trên repository lab có bộ rule đã chuẩn bị:

```bash
# Ghi JSON vào vùng tạm được bảo vệ; không tự xuất công khai.
semgrep scan --config .semgrep/security.yml \
  --json --output semgrep.raw.json .
```

Đây không phải lệnh đã chạy trong bài. Cần ghi **phiên bản Semgrep, config và cách lấy exit status**. Một số pipeline cấu hình các ngưỡng fail riêng; không tự giả định exit code 0 là “không có finding” hoặc exit khác 0 luôn là lỗi hệ thống.

### 5.2. CodeQL

Một quy trình CodeQL có thể tạo SARIF sau khi database/source đã được trích xuất. Với CodeQL, nên lưu:

- tệp **SARIF gốc** như được engine xuất, không sửa finding trong file;
- CLI version, query pack version/lockfile, category, query suite;
- database/extraction metadata, ngôn ngữ, build mode và kết quả extraction;
- source commit, repo, build/runner image và exclusions;
- stdout/stderr/exit status đã xử lý nhạy cảm;
- nếu cần tái hiện, định danh database hoặc artefact build được giữ theo chính sách — **không mặc định lưu database chứa mã nguồn vô hạn**.

Ví dụ sử dụng một CodeQL database **đã được tạo đúng commit**, tham số hóa các giá trị theo dự án:

```bash
# Ví dụ minh họa; pack cần tồn tại và được pin đúng version.
codeql database analyze ./codeql-db \
  ./queries/security-suite.qls \
  --format=sarif-latest \
  --output=codeql.raw.sarif
```

Các tên `./codeql-db` và `./queries/security-suite.qls` chỉ là ví dụ. Không tự suy tệp SARIF có kết quả hợp lệ nếu lệnh database analyze thất bại, build thiếu code hoặc chỉ một phần module được trích xuất.

### 5.3. SARIF có gì và không có gì?

SARIF (Static Analysis Results Interchange Format) là một định dạng phổ biến để biểu diễn kết quả phân tích. Một document có thể chứa `runs`, `tool.driver`, `rules`, `results`, `locations`, `codeFlows` và metadata khác tùy công cụ/schema. Không phải mọi scanner đều điền đầy đủ cùng trường.

Ví dụ cấu trúc tối giản để đọc, **không dùng làm tệp SARIF hoàn chỉnh**:

```json
{
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Example Static Analyzer",
          "version": "captured-at-runtime"
        }
      },
      "results": [
        {
          "ruleId": "example/security-rule",
          "message": {
            "text": "Review the input-to-sink path"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/example/Example.java"
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

Khi phân tích SARIF, không suy rằng `result.level=error` bằng **khả năng khai thác cao**, hoặc `results: []` bằng “đã phân tích đầy đủ mọi code path”. Cần xem tool execution, extraction, query pack và phạm vi. Những field như fingerprint/flow chỉ có khi công cụ phát sinh.

### 5.4. OWASP ZAP

ZAP có thể xuất báo cáo ở nhiều định dạng theo phiên bản/add-on/profile (ví dụ HTML, JSON, XML), cùng History, Sites, alert metadata hoặc session artefact. Nên giữ tối thiểu:

- report gốc mà **job thực tế** đã tạo, cùng định dạng, template và version;
- scan plan/context/user/URL scope, exclusions, auth method, passive/active mode;
- job start/end, scanner health, lỗi API/crawler, rate/timeout/stop conditions;
- auth canary, response Content-Type và bằng chứng không rơi về login;
- coverage: host, method, route, role, tenant, trạng thái fixture được thử;
- dữ liệu triage đã **che URI/query/headers/body nhạy cảm**, chỉ lưu raw HTTP session khi có nhu cầu và quyền cụ thể.

**ZAP session/HAR có thể nguy hiểm hơn báo cáo tổng hợp** vì chứa request/response đầy đủ, cookies, bearer tokens, form fields hoặc dữ liệu người dùng. Không mặc định mọi phiên ZAP cần được giữ trong artifact store thông thường.

### 5.5. Nhật ký CI/CD và ứng dụng

Log CI cung cấp bước nào thành công/thất bại, điều kiện gate và runner version. Log ứng dụng/APM có thể chứng minh một request đã tới handler hoặc database. Khi đối chiếu hai nguồn, cần **run ID, request/trace ID, timestamp, môi trường và đường route**.

Không cần đổ toàn bộ access log production vào audit bundle. Nên lưu **tham chiếu tới dữ liệu đã được phân quyền** hoặc một đoạn trích tối thiểu đã xử lý nhạy cảm; giữ log gốc trong hệ thống vận hành với retention riêng.

## 6. Tổ chức kho lưu trữ: rõ nguồn, ít nhầm và khó sửa âm thầm

### 6.1. Bố cục thư mục minh họa

```text
security-evidence/
  orders-api/
    release-2026-12-demo/
      run-devsecops-042/
        provenance/
          run-metadata.yml
          scanner-versions.json
          approved-scope.yml
        raw-restricted/
          semgrep.raw.json
          codeql.raw.sarif
          zap.raw.json
          scanner-execution.log
        derived-redacted/
          normalized-findings.json
          coverage-summary.json
          selected-traces.redacted.json
        reviews/
          triage-decisions.jsonl
          exception-approvals.jsonl
        summary/
          release-security-summary.md
          evidence-index.json
        manifest-of-files.yml
```

Đây chỉ là **ví dụ cấu trúc**, không phải các thư mục/tệp đã được tạo. Với object storage, nên dùng key tương ứng và quyền rõ ràng cho từng prefix/bucket. **Đừng dùng một đường dẫn “raw-restricted” làm biện pháp bảo vệ duy nhất**; ACL, encryption, access log và retention policy phải được cấu hình thực.

### 6.2. Nguyên tắc đặt tên và định danh

Một tên file nên nói được **tool, loại dữ liệu, run ID và tính chất raw/derived** nếu cần. Tránh tên `report-latest.json` làm đường tham chiếu kiểm toán vì nó có thể bị ghi đè sau khi chạy lại. Không đưa tên khách hàng thật, email, ticket chứa PII hoặc token vào file path.

Liên kết trong ticket/dashboard nên trỏ tới **immutable evidence object/version hoặc run ID**, không dựa vào đường dẫn thay đổi theo “latest”. Khi xuất một bản redacted, tạo object mới và ghi **derived_from** trỏ tới raw digest; không âm thầm sửa file raw.

### 6.3. Tách vùng dữ liệu theo mức độ nhạy cảm

| Vùng | Ai cần truy cập? | Nội dung điển hình |
| --- | --- | --- |
| **Raw restricted** | Nhóm vận hành scanner/điều tra được cấp quyền cụ thể | Raw SARIF, JSON, ZAP session, runner logs |
| **Sanitized technical evidence** | Developer, security reviewer, owner | Rule ID, code path, trace ID, request/response đã che secret |
| **Workflow/decision records** | Reviewer, người phê duyệt rủi ro, auditor | Trạng thái finding, lý do, approval, thời hạn |
| **Management summary** | Người quản lý, release owner, auditor phù hợp | Phạm vi, coverage, finding trends, quyết định và gaps |

Quyền truy cập phải theo **nhu cầu thực tế**, không phải cứ là nhân viên dự án thì xem được toàn bộ HTTP traffic hoặc database extraction. Việc một báo cáo thuộc nhóm “bảo mật” không tự làm nó an toàn để chia sẻ rộng.

## 7. Tính toàn vẹn artefact: hash, manifest và xác thực nguồn gốc

### 7.1. SHA-256 có ý nghĩa gì?

Một hash mật mã như **SHA-256** giúp kiểm tra xem **nội dung byte của tệp** có khớp với giá trị được ghi trước đó hay không. Chỉ cần sửa một byte trong một bản report, digest thông thường sẽ đổi.

Ví dụ trên hệ POSIX có `sha256sum`:

```bash
# Chỉ là ví dụ tại kho lab được phép.
sha256sum -- semgrep.raw.json
sha256sum -- codeql.raw.sarif
sha256sum -- zap.raw.json
```

Với PowerShell trên Windows:

```powershell
Get-FileHash -LiteralPath '.\semgrep.raw.json' -Algorithm SHA256
Get-FileHash -LiteralPath '.\codeql.raw.sarif' -Algorithm SHA256
Get-FileHash -LiteralPath '.\zap.raw.json' -Algorithm SHA256
```

Kết quả phải được lấy từ **bytes thực sự đã ghi** sau khi scanner hoàn tất, không copy một digest giả từ ví dụ. Cần tính lại sau khi truyền tệp đến kho nhận để xác minh dữ liệu không bị thay đổi ngoài ý muốn. Nếu hệ thống tự nén, đổi encoding hoặc đổi newline, **hash của bytes đã biến đổi sẽ khác**; phải ghi rõ hash của **bản nào**.

### 7.2. Digest không tự xác thực ai tạo file

**Một hash không phải chữ ký và không tự chứng minh nguồn gốc**. Nếu ai đó có quyền sửa cả report lẫn tệp hash, họ có thể thay cả hai cùng lúc. Muốn có bằng chứng mạnh hơn, cần:

- tính digest tại điểm thu thập được tin cậy;
- lưu manifest ở vùng có quyền chặt hơn hoặc **ký số manifest** theo chính sách;
- quản lý khóa ký bên ngoài repository/PR không tin cậy;
- dùng object versioning, immutable retention/Object Lock/WORM khi phù hợp;
- ghi lịch sử truy cập, ghi mới, thay đổi retention và người phê duyệt;
- kiểm tra lại signature/digest khi xuất hoặc bàn giao artefact.

Không được khẳng định “không thể sửa” chỉ vì bật một cờ immutability: quyền admin, cấu hình retention, khả năng thay đổi policy, loại storage và kiến trúc sao lưu đều ảnh hưởng bảo đảm thực tế. Kiểm toán cần hiểu **mô hình tin cậy**, không chỉ tên công nghệ.

### 7.3. Ví dụ manifest từng tệp

```yaml
schema_version: "evidence-files-v1"
run_id: "devsecops-2026-demo-042"
generated_at_utc: "2026-12-07T01:20:00Z"
files:
  - id: "raw-semgrep"
    relative_path: "raw-restricted/semgrep.raw.json"
    content_type: "application/json"
    size_bytes: "<actual-size-in-bytes>"
    sha256: "<digest-calculated-from-original-file>"
    producer: "semgrep-job"
    classification: "restricted"
  - id: "raw-codeql"
    relative_path: "raw-restricted/codeql.raw.sarif"
    content_type: "application/sarif+json"
    size_bytes: "<actual-size-in-bytes>"
    sha256: "<digest-calculated-from-original-file>"
    producer: "codeql-job"
    classification: "restricted"
  - id: "derived-findings"
    relative_path: "derived-redacted/normalized-findings.json"
    size_bytes: "<actual-size-in-bytes>"
    sha256: "<digest-calculated-from-derived-file>"
    derived_from: ["raw-semgrep", "raw-codeql"]
    transformer_version: "<normalizer-commit-or-version>"
    classification: "internal"
attestation:
  method: "<approved-signing-or-trusted-manifest-storage>"
  verification_reference: "<reference-not-a-secret>"
```

Đây là **cấu trúc mẫu nội bộ**: các trường và MIME type phải được xác minh với artefact thật và yêu cầu doanh nghiệp. Một manifest có trường `sha256: "<...>"` **chưa có giá trị kiểm tra** nếu chưa điền digest và chưa gắn nó với một nguồn đáng tin.

### 7.4. Khi nào tính hash?

Thứ tự điển hình:

1. Scanner hoàn tất hoặc đã dừng, **đóng file output** rồi xác định trạng thái run.
2. Quét kiểm soát dữ liệu nhạy cảm và xác định **raw file có được phép lưu** hay phải chuyển vùng cách ly.
3. Tính hash/size của raw bytes tại điểm thu thập.
4. Gửi raw vào vùng restricted, kiểm tra hash tại đích.
5. Tạo **bản derived/redacted riêng**, tính hash mới của nó và ghi `derived_from`.
6. Tạo/ký manifest hoặc đóng dấu attestation theo kiến trúc được duyệt.
7. Chuyển findings vào workflow; mọi thay đổi diễn giải được ghi bằng **event mới**.
8. Khi cần xuất bằng chứng, xác minh digest/signature và ghi ai đã truy cập, mục đích gì.

Nếu một raw file chứa secret bị lộ, **ưu tiên cô lập quyền và thu hồi secret theo quy trình sự cố**, không cố giữ file nguy hiểm ở nơi nhiều người truy cập chỉ để bảo toàn hash. Quy định giữ/chuyển/xóa trong tình huống này thuộc chính sách xử lý sự cố và dữ liệu nhạy cảm.

## 8. Chain of custody: lịch sử tạo, bàn giao và sử dụng chứng cứ

Một **chuỗi bàn giao chứng cứ (chain of custody)** không chỉ là “file chưa bị sửa”. Nó ghi **ai hoặc tiến trình nào** đã tạo/thu, chuyển, xem, xuất, phân tích và phê duyệt kết luận; mỗi hành động phải có định danh và thời điểm phù hợp.

### 8.1. Sơ đồ vận hành

```mermaid
sequenceDiagram
    participant C as CI Runner
    participant S as Scanner
    participant V as Evidence Collector
    participant O as Restricted Object Store
    participant R as Security Reviewer
    participant A as Auditor
    C->>S: Execute pinned scan on approved target
    S-->>V: Final raw output + exit state
    V->>V: Record version, scope, hash and size
    V->>O: Store restricted original + manifest
    O-->>V: Immutable/versioned object reference
    V-->>R: Redacted report + evidence refs
    R->>O: Read only when authorized
    R->>R: Append triage decision with rationale
    R-->>A: Point-in-time summary + references
    A->>O: Verify integrity and access trail if permitted
```

### 8.2. Một sự kiện audit trail nên có gì?

```json
{
  "event_id": "evt-demo-001",
  "run_id": "devsecops-2026-demo-042",
  "timestamp_utc": "2026-12-07T02:00:00Z",
  "actor_type": "human-reviewer",
  "actor_ref": "reviewer-role-01",
  "action": "finding.triage",
  "finding_id": "finding-demo-007",
  "previous_status": "NEEDS_REVIEW",
  "new_status": "CONFIRMED",
  "reason_ref": "review-note-demo-007",
  "evidence_refs": [
    "raw-codeql",
    "source-commit-example",
    "integration-test-example"
  ]
}
```

Đây là **sự kiện giả định**, không phải bản ghi thực. Một hệ thống audit trail tốt cần cơ chế **append-only hoặc lịch sử phiên bản**, kiểm soát quyền ghi, khả năng phát hiện thay đổi và đồng bộ định danh actor. Field `actor_ref` trong báo cáo chia sẻ có thể được giảm mức định danh theo chính sách; bản gốc nội bộ vẫn phải đủ truy trách nhiệm.

### 8.3. Không sửa lịch sử khi kết luận thay đổi

Reviewer có thể chuyển một finding từ `NEEDS_REVIEW` sang `FALSE_POSITIVE` sau khi thấy parameter binding đúng, hoặc từ `FALSE_POSITIVE` sang `CONFIRMED` khi phát hiện wrapper khác. **Không xóa event cũ để chỉ giữ trạng thái cuối**.

Ví dụ:

```text
T1: Scanner reported SQL injection hypothesis
T2: Reviewer marked NEEDS_REVIEW; sink not reached in DAST
T3: Source review found dynamic SQL concatenation -> CONFIRMED
T4: Fix commit merged
T5: SAST + authorized regression tests passed -> VERIFIED_FIXED
```

Các mốc T1–T5 tạo ra **câu chuyện có thể kiểm tra**, trong khi một ô spreadsheet “Fixed” đơn lẻ không đủ giải thích cách đi đến kết luận.

### 8.4. Tính độc lập giữa producer và reviewer

Nếu chính scanner/CI job vừa sinh report vừa có quyền **xóa sửa mọi artefact và ký xác nhận thay cho reviewer**, khả năng chống sửa đổi yếu. Nên tách:

- **producer:** ghi mới vào vùng ingest;
- **evidence service:** hash, phiên bản hóa và lưu an toàn;
- **reviewer:** đọc dữ liệu cần thiết, tạo decision event;
- **approver:** phê duyệt rủi ro/ngoại lệ khi có thẩm quyền;
- **auditor:** read-only theo phạm vi kiểm toán.

Ở tổ chức nhỏ có thể kiêm nhiệm, nhưng vẫn cần **role, audit log và phê duyệt độc lập ở các quyết định rủi ro đáng kể**. Không nhất thiết mọi xem báo cáo đều phải do hai người ký; áp dụng phù hợp mức rủi ro và chính sách.

## 9. Bảo vệ dữ liệu nhạy cảm trước khi lưu và chia sẻ

### 9.1. Những loại dữ liệu có thể vô tình vào report

| Dữ liệu | Nguồn điển hình | Rủi ro nếu phát tán |
| --- | --- | --- |
| Cookie phiên, JWT, API key | ZAP History, HAR, curl verbose, pipeline env dump | Truy cập trái phép nếu còn hiệu lực |
| Password/OTP/reset token | Request body, query string, email test, stack trace | Chiếm hoặc thay đổi tài khoản trong phạm vi token |
| Thông tin cá nhân | Response JSON, DB fixture, screenshot | Vi phạm privacy/policy |
| Mã nguồn nhạy cảm | SARIF snippet, CodeQL DB, Semgrep excerpt | Lộ logic nội bộ, secret nhúng trong code |
| Tên server/đường dẫn nội bộ | Error log, HTTP headers, APM | Rò kiến trúc, thông tin vận hành |
| Nội dung HTML/JavaScript | ZAP HTML report hoặc request/response | Nguy cơ thực thi nội dung không tin cậy khi mở báo cáo |
| Dữ liệu doanh nghiệp | Log SQL, file upload, API result | Lộ tài sản hoặc thông tin bí mật |

Đừng để toàn bộ ZAP session/HAR thành **file đính kèm mặc định của mọi pull request**, nhất là PR công khai hoặc repository có người đóng góp không tin cậy.

### 9.2. Ưu tiên giảm thu thập từ nguồn

Quy trình an toàn hơn:

1. Dùng **staging và dữ liệu giả**; không thu traffic người dùng thật nếu không có cơ sở và quyền rõ.
2. Giới hạn route, HTTP methods và account test để giảm response nhạy cảm.
3. Không bật chế độ verbose/dump mọi environment variable chỉ để debug.
4. Không truyền secret qua command-line arguments hoặc URL khi có cơ chế secret store an toàn hơn.
5. Khi có thể, cho client/report chỉ ghi **request ID, method, normalized route, status, rule ID**, không ghi body.
6. Nếu cần request/response đầy đủ để triage, thu vào **vùng restricted** với vòng đời ngắn và kiểm soát riêng.

**Giảm thu tại nguồn khác với xóa dấu vết kiểm toán.** Cần giữ đủ metadata và bằng chứng phù hợp, nhưng chọn cách ít xâm phạm nhất để chứng minh giả thuyết.

### 9.3. Redaction là biến đổi dữ liệu có kiểm tra

Với bản phát hành nội bộ rộng hơn, có thể che:

```text
Authorization: Bearer [REDACTED]
Cookie: SESSION=[REDACTED]
Set-Cookie: SESSION=[REDACTED]; Secure; HttpOnly
GET /api/orders/{test-id}?token=[REDACTED]
Test actor: customer-a-test
Finding: rule/sql-injection-example
Evidence ref: restricted://run-042/artifact-017
```

Giữ **những thuộc tính không nhạy cảm cần cho lập luận** như có/không có cookie, `SameSite`, `Secure`, `HttpOnly`, status, field name và loại token; che **giá trị**. Tuy nhiên, đôi khi ngay cả hostname/path/query key hoặc tên người dùng cũng là dữ liệu nhạy cảm và cần mức hạn chế riêng.

Không chỉ dùng một regex “xóa chữ password” rồi coi mọi report đã sạch. Secret có thể nằm trong URL percent-encoded, JSON nested field, base64, multipart, HTML, log exception, environment dump, header custom hoặc body response. Nên kết hợp **schema-aware redaction, secret scanning, kiểm tra mẫu và review** cho những artefact nhiều rủi ro.

### 9.4. Cách giữ bằng chứng khi phải che nội dung

Nên lưu:

- **raw digest** và object ID trong vùng restricted;
- **derived digest**, cách redaction, mã phiên bản transformer và timestamp;
- bản redacted có thể chia sẻ theo role;
- request/trace ID hoặc synthetic fixture ID để đối chiếu;
- quy trình cho người có thẩm quyền **kiểm tra raw** khi cần, không đưa raw vào mọi ticket.

Một bản redacted thường **không còn đủ dữ liệu để người ngoài tái hiện chính xác request**. Đó là chủ ý bảo vệ; audit nên có cơ chế kiểm chứng restricted qua người có quyền, không cố công khai token để mọi người tự chạy lại.

### 9.5. Nếu phát hiện secret đã rò trong artefact

Ưu tiên **cô lập artefact, chặn quyền truy cập không cần thiết, thu hồi/rotate secret khi thích hợp và theo quy trình ứng phó sự cố**. Kiểm tra các bản sao ở artifact store, CI log, ticket, thông báo chat và bản backup theo chính sách.

Không chỉ “thay token bằng [REDACTED] trong report mới” rồi quên bản raw hoặc log đã phát tán. Cũng không tự ý xóa toàn bộ dấu vết có thể phải giữ cho sự cố; quyết định giữ/xóa/cách ly phải theo chính sách bảo mật, privacy và pháp lý hiện hành của tổ chức.

## 10. Quyền truy cập, mã hóa, retention và tiêu hủy

### 10.1. Quyền tối thiểu và access audit

| Vai trò | Nhu cầu thông thường | Quyền nên giới hạn |
| --- | --- | --- |
| Scanner runner | Ghi artefact cho run của mình | Không được đọc raw từ mọi project hoặc xóa lịch sử |
| Developer | Đọc finding/code evidence liên quan để sửa | Không tự xem token/HTTP session raw không cần thiết |
| Security reviewer | Xem bằng chứng kỹ thuật, triage | Raw access có log và lý do khi cần |
| Risk approver | Xem scope, impact, risk/exception rationale | Không cần quyền chỉnh raw |
| Auditor | Xem snapshot, manifest và bằng chứng trong phạm vi | Read-only; truy cập raw chỉ theo phê duyệt |
| Retention operator | Thực hiện lifecycle theo chính sách | Không tự sửa nội dung/kết luận |

Mỗi lần truy cập raw nhạy cảm có thể cần log **ai, khi nào, object nào, mục đích/phiên duyệt nào**. Bảo vệ cả access log vì bản thân nó có thể chứa định danh cá nhân hoặc thông tin nhạy cảm.

### 10.2. Encryption in transit và at rest

Artefact nên được truyền qua kênh được bảo vệ (HTTPS/TLS hoặc cơ chế nội bộ tương đương) và **mã hóa khi lưu** theo chuẩn tổ chức. Khóa mã hóa cần quản lý ngoài nguồn không tin cậy, có chính sách rotation, backup/recovery và phân quyền.

Mã hóa không thay RBAC hoặc kiểm tra nội dung: một người đã có quyền decrypt quá rộng vẫn có thể tải toàn bộ HAR chứa session. Ngược lại, một manifest được ký số **không tự mã hóa** dữ liệu. Integrity, authenticity, confidentiality và availability là các mục tiêu khác nhau.

### 10.3. Retention theo loại dữ liệu và mục đích

Không có một con số “giữ SARIF/ZAP bao nhiêu ngày” áp dụng bắt buộc cho mọi hệ thống. Thời hạn phải dựa trên **chính sách doanh nghiệp, hợp đồng, nghĩa vụ pháp lý có hiệu lực, loại dữ liệu, nhu cầu audit và chi phí/rủi ro lưu giữ**.

| Loại dữ liệu | Cách xác định retention | Lưu ý |
| --- | --- | --- |
| Raw HTTP traffic/ZAP session | Nhu cầu điều tra cụ thể, mức nhạy cảm cao | Thường phải hạn chế mạnh và không lưu lâu hơn cần |
| Semgrep/CodeQL report gốc | Release/audit history, nguồn code và mức độ bí mật | Có thể chứa source snippets/paths |
| Metadata/manifest/digest | Nhu cầu truy xuất mốc kiểm toán | Có thể giữ lâu hơn raw nếu policy cho phép |
| Triage decisions/exception approvals | Vòng đời finding và thời hạn trách nhiệm | Cần lịch sử phê duyệt, lý do và expiry |
| Aggregate summary | Kỳ báo cáo và yêu cầu kiểm toán | Ưu tiên dữ liệu đã giảm độ nhạy cảm |
| CI runner logs | Nhu cầu debug, forensic và privacy | Không mặc định mirror vô hạn |

Ví dụ một **policy mẫu không có tính quy định** có thể quyết định raw request lưu ngắn hơn manifest và tóm tắt; khi raw bị xóa đúng hạn, audit summary phải ghi **evidence raw đã hết retention theo policy nào**, không tiếp tục trỏ đến link hỏng như thể raw vẫn còn.

### 10.4. Legal hold, sự cố và ngoại lệ giữ dữ liệu

Khi có tranh chấp, điều tra hoặc nghĩa vụ khác, tổ chức có thể phải **tạm dừng xóa** một số hồ sơ theo quyền/phê duyệt thích hợp. Điều này phải được quản lý bằng case ID, người quyết định, scope, thời hạn xem xét và quyền truy cập. Không cho một người dùng tùy ý bật “giữ mãi” mà không có lý do/phê duyệt.

Ngược lại, privacy/data minimization có thể yêu cầu xóa sớm những dữ liệu không cần thiết. Cần quy trình giải quyết xung đột giữa retention thông thường, legal hold và yêu cầu xóa, không đặt “immutability” thành lý do chung để không bao giờ thực hiện quyền dữ liệu phù hợp.

### 10.5. Đảm bảo lifecycle xóa thật sự có hiệu lực

Một policy TTL chỉ có ý nghĩa nếu biết nó áp dụng cho:

- object versions và bản copy/replica;
- backup/snapshot;
- CI artifact cache và runner workspace;
- log và search index;
- ticket attachments/email exports;
- các bản derived chứa dữ liệu có thể liên kết ngược.

Khi tiêu hủy, ghi **tên chính sách, batch/run IDs, thời điểm, trạng thái và người/hệ thống thực hiện**. Nếu storage có immutable retention, cần xử lý đúng vòng đời đã đặt, không cố bypass hoặc tự xóa khi không có quyền.

## 11. Lưu quá trình triage mà không làm biến dạng kết quả gốc

### 11.1. Phân biệt trạng thái scanner và trạng thái finding

**Trạng thái run** có thể là `COMPLETED`, `PARTIAL`, `FAILED`, `ABORTED_HEALTH` hoặc `NOT_EXECUTED`. **Trạng thái finding** có thể là `UNTRIAGED`, `NEEDS_REVIEW`, `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `ACCEPTED_RISK`, `FIXED_PENDING_VERIFICATION` hoặc `VERIFIED_FIXED`.

Không gộp “scan không chạy được” thành một finding false positive. **Accepted risk** là quyết định biết rủi ro và chấp nhận có điều kiện/thẩm quyền; không đồng nghĩa lỗ hổng không có thật. **Fixed** là tuyên bố đã thay đổi mã/config; **verified fixed** cần bằng chứng kiểm chứng trên phiên bản tương ứng.

### 11.2. Workflow có thể kiểm toán

```mermaid
flowchart TD
    A[Raw finding from run] --> B[Stable finding ID + source reference]
    B --> C[UNTRIAGED]
    C --> D{Reviewer xác minh hypothesis?}
    D -->|Thiếu bằng chứng| R[NEEDS_REVIEW + gap/owner]
    D -->|Bác bỏ có căn cứ| FP[FALSE_POSITIVE + evidence]
    D -->|Không áp dụng có căn cứ| NA[NOT_APPLICABLE + scope reason]
    D -->|Xác nhận| E[CONFIRMED]
    E --> F{Xử lý thế nào?}
    F -->|Sửa| G[FIXED_PENDING_VERIFICATION]
    F -->|Ngoại lệ được duyệt| H[ACCEPTED_RISK + expiry]
    G --> I[Retest on exact build/scope]
    I -->|PASS| J[VERIFIED_FIXED + evidence]
    I -->|FAIL/incomplete| R
    H --> K[Review / expiry monitoring]
```

Workflow là **quy ước minh họa**. Mỗi tổ chức có thể dùng tên trạng thái khác, nhưng phải giữ các quyết định và thời điểm cùng bằng chứng nguồn để kiểm toán viên phân biệt **đã xử lý**, **đang chờ** và **được chấp nhận**.

### 11.3. Hồ sơ finding: liên kết nhiều lần chạy

Một finding nên có:

```yaml
finding_id: "finding-demo-007"
first_seen_run: "devsecops-2026-demo-042"
source_references:
  - artifact_id: "raw-codeql"
    rule_id: "example/sql-injection-rule"
    location: "src/example/Example.java"
  - artifact_id: "raw-zap"
    alert_reference: "<reference-if-present>"
scope:
  affected_service: "orders-api"
  build_or_commit: "<verified-target>"
status: "CONFIRMED"
confidence: "HIGH"
severity: "to-be-reviewed-separately"
decision:
  reviewer_ref: "reviewer-role-01"
  rationale_ref: "review-note-demo-007"
  decided_at_utc: "2026-12-07T02:00:00Z"
remediation:
  owner: "orders-team"
  change_ref: "<fix-commit>"
  retest_ref: "<retest-run-id>"
```

Đây là bản tóm tắt giả định, không thay thế nguồn gốc **rule/line/flow/request** trong raw. `confidence: HIGH` ở đây chỉ là **thang nội bộ do tổ chức định nghĩa**; không được gán nó cho scanner nếu công cụ không cung cấp cùng khái niệm.

### 11.4. Quyết định false positive cần ghi đủ để người khác kiểm tra

Một kết luận **false positive** nên nêu:

1. Rule/hypothesis cụ thể là gì?
2. Source→sink hoặc request→backend đi qua những bước nào?
3. Barrier nào bác bỏ giả thuyết (ví dụ SQL bind parameter, output encoding, authorization), đã kiểm tra **implementation** hay chỉ tên hàm?
4. Bằng chứng code/test nào, commit/ruleset nào và phạm vi kết luận?
5. Người review/thời điểm, điều kiện sẽ mở lại finding khi code/policy thay đổi?

Ví dụ “Semgrep báo SQL injection nhưng code tại sink dùng placeholder và driver bind đúng kiểu giá trị” có thể là một false positive có căn cứ. “ZAP không phát hiện nên Semgrep sai” **không đủ**, nhất là khi ZAP thiếu session hoặc fixture.

### 11.5. Accepted risk cần phê duyệt, thời hạn và biện pháp bù

Không lưu `ACCEPTED_RISK` như một nhãn tùy ý do người tạo code gắn. Hồ sơ nên nêu **scope, finding, impact, lý do chưa sửa, control bù, người có thẩm quyền, ngày phê duyệt, ngày xem lại/expiry và trigger mở lại**. Nếu chính sách yêu cầu tách người tạo và người phê duyệt, phải thực hiện trên workflow thực.

Khi ngoại lệ hết hạn hoặc scope thay đổi, review lại; không biến nó thành lý do suppress vĩnh viễn mọi finding cùng rule ID.

## 12. Baseline, deduplication và lịch sử xu hướng

### 12.1. So sánh các lần chạy phải cùng bối cảnh

Muốn ghi “số finding giảm”, trước tiên kiểm tra hai run có cùng:

- repository/module và commit hoặc mức độ thay đổi code;
- scanner version, rulepack/query suite hoặc thay đổi config;
- scan mode, exclusions và ngôn ngữ trích xuất;
- DAST host/build, user/role/tenant, fixture và auth canary;
- cùng cách tính severity, fingerprint và gộp finding.

Nếu run A quét 100 modules nhưng run B chỉ quét 40, “giảm 60% alerts” có thể chỉ phản ánh **giảm coverage**, không phải cải thiện chất lượng mã. Summary phải ghi các khác biệt phương pháp.

### 12.2. Một finding có thể xuất hiện trong nhiều công cụ

Một route SQL nguy hiểm có thể bị Semgrep và CodeQL cùng báo, ZAP cũng có một alert gợi ý cùng nguyên nhân. Ba alert **không tự là ba lỗ hổng độc lập**. Khi gộp, cần xem **root cause/sink, source location, affected build và evidence runtime**.

Không xóa ba bản ghi gốc; thay vào đó tạo **một finding logical** có nhiều nguồn dẫn, và bảo toàn từng tool-native ID. Nếu dùng fingerprint riêng của scanner, phải hiểu nó có thể thay đổi khi rename file, đổi line hoặc cập nhật rule; tránh coi fingerprint là khóa bất biến tuyệt đối.

### 12.3. Phân loại biến động

| Loại biến động | Ý nghĩa | Bằng chứng cần |
| --- | --- | --- |
| **New** | Finding xuất hiện trong run sau mà không match baseline theo policy | Cùng coverage, rule set hoặc ghi rõ thay đổi |
| **Unchanged/open** | Finding còn được quan sát | Link lần chạy mới và version code |
| **No longer detected** | Rule không còn báo | **Chưa đủ** để gọi verified fixed nếu scanner/coverage đổi |
| **Fixed and verified** | Có thay đổi và kiểm thử thích hợp chứng minh đã sửa | Fix commit + retest và control |
| **Suppressed with rationale** | Không hiển thị ở gate theo policy | Người duyệt, lý do, scope và expiry |
| **Lost coverage** | Chạy lại không đi vào đường cũ hoặc bỏ rule/module | Run incomplete/gap; không dùng để giảm risk |

“Không còn thấy” khác “đã sửa” và “đã chứng minh an toàn”. Đây là một phân biệt quan trọng nhất khi audit xu hướng security posture.

### 12.4. Chất lượng tổng hợp phụ thuộc taxonomy

Không tự cộng mức severity của Semgrep, CodeQL và ZAP thành một điểm số duy nhất khi chúng dùng thang và cách phân loại khác nhau. Có thể xây **mapping chính sách nội bộ**, nhưng phải version hóa mapping và giữ **severity/priority tool-native** để người đọc truy ngược. Cùng một cảnh báo có thể có **confidence cao nhưng severity thấp**, hoặc rủi ro lớn nhưng cần thêm runtime evidence.

### 12.5. False negative khác với kiểm thử thiếu độ bao phủ

**False negative** là trường hợp có điểm yếu đã được xác minh nhưng một phương pháp phát hiện không nhận diện nó trong điều kiện đáng lẽ cần đánh giá. Chẳng hạn, integration test và code review xác nhận dữ liệu đầu vào đi vào SQL text ở một nhánh có thể tiếp cận, nhưng quy tắc SAST được kỳ vọng nhận diện loại đường ấy lại không báo; khi đó cần lưu **rule version, scope, source-to-sink evidence, parser/extraction status và điều kiện so sánh** để phân tích false negative của detector.

Ngược lại, nếu CodeQL không trích xuất được module hoặc ZAP bị chuyển về login trước khi tới nhánh SQL, kết luận trước mắt là **ANALYSIS_INCOMPLETE/COVERAGE_GAP**, chưa phải bằng chứng một lỗ hổng cụ thể đã bị công cụ bỏ sót. Trong hồ sơ kiểm toán, phân biệt hai loại này giúp đội bảo mật biết lúc nào cần **cải thiện rule/query/test oracle**, và lúc nào cần **sửa cấu hình, phiên, fixture hoặc phạm vi quét**.

## 13. Viết tóm tắt kiểm toán có bằng chứng và giới hạn rõ ràng

Một tóm tắt tốt phải giúp người đọc quyết định **nên chấp nhận release, trì hoãn, sửa lỗi hay chấp nhận rủi ro có điều kiện**, đồng thời có thể truy xuống raw artifact mà không yêu cầu người quản lý đọc hàng nghìn dòng JSON.

### 13.1. Cấu trúc tóm tắt gợi ý

| Phần | Câu hỏi phải trả lời | Không nên làm |
| --- | --- | --- |
| **Executive summary** | Có phát hiện quan trọng nào và quyết định cần ai phê duyệt? | Viết “app secure” dựa trên 0 alerts |
| **Scope & provenance** | Build, commit, môi trường, phiên bản tool, ruleset và exclusions nào? | Gộp staging/prod hoặc nhiều commits không ghi rõ |
| **Scan validity** | Mọi tool thực sự chạy đúng? Có lỗi extraction/auth/health? | Lấy exit code scanner làm toàn bộ tiêu chí PASS |
| **Coverage** | Các module, endpoints/roles/sinks trong kế hoạch đã tới chưa? | Báo phần trăm không nêu mẫu số |
| **Findings** | Confirmed/open, needs review, false positive, accepted risk, verified fixed? | Đếm alert trùng thành các rủi ro độc lập |
| **Changes** | Điều gì khác baseline trước, bằng chứng có so sánh được không? | Tuyên bố tiến bộ khi ruleset/scoped scan nhỏ hơn |
| **Remediation & exceptions** | Owner, hạn sửa, ngoại lệ, người phê duyệt, ngày xem lại? | Dùng “accepted” để che finding mà không có approval |
| **Evidence index** | Raw/derived/manifest/approval references ở đâu, ai được xem? | Đính kèm raw token/cookie vào PDF hoặc email |
| **Residual uncertainty** | Phần nào chưa quét, chưa xác minh, chưa khôi phục? | Đẩy mọi thiếu sót vào cuối phụ lục khó thấy |

### 13.2. Báo cáo ví dụ cho một release giả định

**Lưu ý:** Mọi chỉ số dưới đây là dữ liệu dựng để học, không phải kết quả quét có thật.

```markdown
# DevSecOps Security Evidence Summary

Report snapshot: release-demo-2026-12 / revision 1
Prepared at (UTC): 2026-12-07T04:00:00Z
Service: orders-api
Source commit: <full-commit-sha>
DAST deployment: <verified-image-digest>
Environment: staging-isolated
Approved test scope: service/orders + two staging API hosts

## Scanner execution
| Tool | Technical status | Security result | Coverage note |
| --- | --- | --- | --- |
| Semgrep | Completed | 4 raw alerts | 1 module excluded by policy |
| CodeQL | Completed | 3 raw alerts | Java build extraction verified |
| ZAP | Partial | 1 raw alert | 7/9 protected routes verified |

## Triage snapshot
- 2 logical findings confirmed; review and fix assigned.
- 1 finding needs review; evidence collection in progress.
- 1 false positive with code/driver justification.
- 0 accepted risks without documented approval.
- 2 protected routes not tested (authentication context failure).

## Decision
Release status: NEEDS_SECURITY_REVIEW
Not a statement that the application is vulnerability-free.
Decision owner: <designated-approver>
Next checkpoint: <approved-date>

## Evidence references
- Raw scans: restricted://<run-id>/<artifact-IDs>
- Manifest and verification: restricted://<run-id>/manifest
- Triage decisions: internal://<finding-workflow-reference>
- Redacted technical evidence: internal://<sanitized-evidence-index>
```

Trong bản thực, cần ghi rõ **4 raw Semgrep alerts + 3 raw CodeQL alerts + 1 raw ZAP alert** đã được nhóm thành **bao nhiêu logical findings**, cách gộp và phạm vi. Số liệu tổng hợp phải tái tính được từ raw + triage events tại snapshot date.

### 13.3. Đưa coverage gaps lên cùng hàng với findings

Một report có hai finding confirmed và hai route chưa kiểm thử không nên giấu hai route ở ghi chú mờ. Cần thể hiện **phần được xác minh, phần chưa xác minh và kế hoạch xử lý**, đặc biệt khi các route thiếu thuộc login, admin, payment sandbox hoặc các thao tác thay đổi dữ liệu.

Chẳng hạn:

```text
Security findings confirmed: 2
DAST protected target coverage: 7/9 (role/state defined)
Missing: POST /orders/{id}/cancel as support-test
         GET /reports/{id} as customer-b-test
Reason: auth canary failed after session rotation
Action: fix session handling; rerun scoped tests before claiming coverage
```

**7/9 không có nghĩa ứng dụng an toàn 77,8%.** Đây là tỷ lệ những **test targets định nghĩa trước** được tiếp cận đúng; nó phải đi kèm bằng chứng response/business state/sink nếu cần.

### 13.4. Kiểm tra mối liên hệ từ summary về nguồn

Mỗi con số hoặc kết luận trọng yếu cần trỏ đến một **evidence ID/run ID hoặc truy vấn thống kê có version**, ví dụ:

- “Semgrep completed” → execution record và file JSON;
- “CodeQL Java extraction verified” → extraction/build record;
- “7/9 protected routes” → danh mục planned targets và positive/auth canary;
- “False positive” → finding ID, source code, barrier, reviewer event;
- “Verified fixed” → fix commit, retest run, test assertion;
- “Accepted risk” → approval, policy reference, expiry.

Không đủ để bản tóm tắt có một hyperlink tổng quát trỏ vào trang chủ hệ thống scan; link cần tới **artefact hoặc record cụ thể**, còn giá trị hash/signature bảo vệ nội dung tại thời điểm đó.

### 13.5. Khách đọc khác nhau cần độ chi tiết khác nhau

**Developer** cần file, line, rule, code flow, reproduction/test fixture và cách sửa. **Security reviewer** cần hypothesis, barrier, confidence, severity và evidence. **Release owner** cần tình trạng gate, risk còn lại và trách nhiệm. **Auditor** cần provenance, retention/access policy, chain of custody, decision trail và khả năng tái kiểm tra.

Có thể cung cấp nhiều view từ **cùng một mô hình dữ liệu**, nhưng không làm các view mâu thuẫn. Nếu bản executive summary nói “resolved” mà workflow chỉ có `FIXED_PENDING_VERIFICATION`, đây là một lỗi báo cáo cần sửa trước khi phát hành.

## 14. Tích hợp thu thập và xuất bản artefact vào CI/CD

### 14.1. Các cổng kiểm tra trước khi báo cáo thành công

Một CI quality gate nên xét **hai lớp**:

- **Chất lượng chạy/artefact:** scanner có được thực thi, output đầy đủ/có thể parse, scope/ruleset/build đã ghi, raw hash được kiểm tra, không có dữ liệu nhạy cảm bị xuất sai kênh, cleanup hoàn tất?
- **Kết quả bảo mật:** finding đã triage/ưu tiên thế nào, policy chặn loại rủi ro nào, có exception hợp lệ, coverage gap nào chưa chấp nhận?

Không cho một lệnh tự xử lý `|| true` biến lỗi scanner thành “PASS” chỉ để CI xanh. Một tool báo lỗi parse, timeout hoặc missing DB phải tạo trạng thái **ANALYSIS_INCOMPLETE** chứ không được biến thành `results: []`.

### 14.2. Luồng pipeline đề xuất

```mermaid
flowchart TD
    A[Commit / source revision] --> B[Run Semgrep and CodeQL on pinned scope]
    A --> C[Build + deploy isolated test artifact]
    C --> D[DAST preflight auth, health and fixture]
    D --> E{Preflight valid?}
    E -->|No| X[Skip active ZAP; record why]
    E -->|Yes| F[ZAP scan within approved scope and limits]
    B --> G[Collect raw outputs and execution status]
    X --> G
    F --> G
    G --> H[Classify secrets and store originals restricted]
    H --> I[Digest, manifest, verify object identity]
    I --> J[Redact / normalize with transformer version]
    J --> K[Coverage + findings + decision workflow]
    K --> L[Snapshot summary and evidence index]
    L --> M{Integrity + security policy gate}
    M -->|Pass| N[Publish protected reports]
    M -->|Fail/incomplete| O[Block claimed PASS; owner action]
```

Một pipeline có thể cho phép public-route passive checks khi auth preflight của protected routes thất bại, nhưng report phải ghi **phần nào hợp lệ**. Không được lấy một lỗi auth làm lý do giữ job active scan tiếp tục gửi request vô nghĩa.

### 14.3. Pseudocode CI có cổng bảo toàn bằng chứng

Ví dụ dưới đây là **bản thiết kế**, không phải YAML chạy ngay ở GitHub Actions/GitLab/Jenkins. Các script `./ci/...` **chưa phải file tồn tại** trong dự án:

```yaml
steps:
  - name: Resolve source/build and pin scanner versions
    run: ./ci/capture-build-and-tool-provenance.sh
  - name: Run Semgrep and store raw output in protected runner area
    run: ./ci/run-semgrep-audited.sh
  - name: Run CodeQL and store SARIF with extraction summary
    run: ./ci/run-codeql-audited.sh
  - name: Deploy authorized staging with synthetic fixtures
    run: ./ci/prepare-dast-fixtures.sh
  - name: Check DAST scope, health, roles and auth canaries
    run: ./ci/dast-preflight.sh
  - name: Run scoped ZAP profile or record explicit NO-GO
    run: ./ci/run-approved-zap-or-skip.sh
  - name: Collect scanner statuses and closed raw outputs
    run: ./ci/collect-evidence-raw.sh
  - name: Scan artifacts for sensitive data and classify
    run: ./ci/classify-security-evidence.sh
  - name: Verify hashes and upload to restricted evidence store
    run: ./ci/store-and-attest-evidence.sh
  - name: Produce sanitized findings, coverage and audit summary
    run: ./ci/generate-audit-summary.sh
  - name: Verify evidence references, integrity and security gate
    run: ./ci/verify-evidence-and-gate.sh
  - name: Cleanup credentials, fixtures and runner workspace
    run: ./ci/cleanup-security-test.sh
```

**Quan trọng:** trong CI thật, bước **collect diagnostics, secure raw upload và cleanup** phải được chạy theo cơ chế `always()/finally/post` có kiểm soát, kể cả khi scanner fail. Nhưng **không upload file partial như raw hoàn chỉnh**: đánh dấu loại `PARTIAL_OUTPUT`, giữ log lỗi và bảo vệ dữ liệu. Nếu không thể thu/giữ artefact theo policy, ghi trạng thái **EVIDENCE_CAPTURE_FAILED**; đừng tuyên bố audit-ready.

### 14.4. Không upload raw vào artefact chia sẻ công khai

Nhiều nền tảng CI có chức năng “upload artifact” tiện lợi; không có nghĩa vùng artifact đó đã phù hợp với **classification của ZAP session hoặc CodeQL DB**. Cần xác minh:

- ai xem/download được (bao gồm external collaborators/PR authors);
- artefact có mã hóa và thời hạn lưu đúng policy không;
- URL tải có lộ qua job log/issue không;
- object versioning/immutability có thực chất không;
- ai được phép xóa/chỉnh retention;
- có audit log truy cập/download;
- secret detection và review đã thực hiện trước khi publish derived.

Nếu dùng PR từ nguồn không tin cậy, không cung cấp secret khóa ký/định danh restricted storage cho code PR có thể thực thi. Phân tách **scan/build trên runner cách ly** với **attestation/publish ở bước tin cậy**, dùng quyền/định danh ngắn hạn và giới hạn egress.

### 14.5. Đảm bảo artefact hợp lệ kể cả khi tool báo 0 findings

Một quality gate có thể yêu cầu:

| Kiểm tra kỹ thuật | PASS khi | Không được làm |
| --- | --- | --- |
| Output tồn tại | File được tạo bởi job tương ứng, có định danh | Tự tạo file JSON trống thay output lỗi |
| Có thể parse | JSON/SARIF đúng schema tối thiểu phù hợp | Chỉ kiểm tra file không rỗng |
| Version/source captured | Tool, rules, commit/build đã ghi | Gán version “latest” không biết chính xác |
| Run completeness | Extraction/preflight/canary và scan completion được đánh giá | Coi exit code 0 là đủ |
| Hash/manifest | Raw bytes match digest đã lưu và manifest có nguồn tin cậy | Cho runner không tin cậy tự sửa cả report và proof |
| Secret-handling | Raw vào đúng restricted store, derived đã kiểm soát | Đẩy HAR/cookie/token lên log artifact rộng |
| Decision records | Có owner/rationale với mọi suppression/acceptance | Xóa alert gốc khi đánh dấu false positive |
| Retention/cleanup | Policy áp dụng đúng nơi, account/test data được dọn | Giữ session/token vô hạn “để audit” |

### 14.6. Bảo toàn log khi job thất bại

Ví dụ ZAP dừng do authentication canary fail sau 20 phút. Không nên xóa luôn 20 phút dữ liệu đã thu nếu chính sách cho phép giữ, cũng không nên công bố “complete”. Có thể lưu:

```text
Run: devsecops-042
Scan mode: authenticated active DAST
Run state: ABORTED_AUTH
Start/stop time: captured in UTC
Valid coverage interval: T0–T1
Invalid/incomplete interval: T1–Tstop
Reason: /api/me returned unauthenticated response
Findings observed before T1: retained for review
Protected routes after T1: NOT_TESTED / INCOMPLETE
Artifact state: partial, securely stored with manifest
```

Một finding quan sát trước khi phiên mất vẫn có thể hợp lệ nếu có bằng chứng riêng. Nhưng **không suy ngược** rằng những route chạy sau khi mất phiên đã được kiểm tra an toàn.

## 15. Xác minh bundle trước khi bàn giao cho kiểm toán

Một bundle audit có thể “trông đủ” nhưng chứa file không thể parse, manifest thiếu digest, ticket link hỏng hoặc dữ liệu nhạy cảm lộ. Cần một vòng kiểm tra **kỹ thuật và nghiệp vụ** trước khi bàn giao.

### 15.1. Các lớp kiểm tra

1. **Inventory:** có danh mục artefact và số lượng đã công bố, không thiếu tool/run theo scope.
2. **Format:** JSON/SARIF hợp lệ; HTML/PDF report mở được trong vùng an toàn; đường dẫn relative và schema được hiểu đúng.
3. **Completeness:** scanner run state, errors, coverage, auth canary và source/build metadata đầy đủ; file partial được gắn nhãn.
4. **Integrity:** hash của object khớp manifest; signature/attestation được kiểm tra theo trust root nếu có.
5. **Provenance:** tool/ruleset/query-pack version, commit, deploy artefact và profile khớp những gì job thực sự dùng.
6. **Privacy:** đúng classification, không lộ secret trong derived summary, link trỏ raw chỉ mở cho người có quyền.
7. **Decision trail:** finding status, reviewer/approver, lý do, expiry và retest đều có reference.
8. **Retention:** object TTL, exceptions/legal hold và access logging hoạt động theo policy.
9. **Presentation:** executive summary không phóng đại kết luận, số liệu và denominators khớp raw/taxonomy.

### 15.2. Kiểm tra SHA-256 khi nhận bundle

Ví dụ đối chiếu một file raw sau khi được tải **bằng kênh có thẩm quyền**:

```bash
# Giá trị so sánh phải lấy từ manifest đã xác thực, không copy từ file nghi ngờ.
sha256sum -- codeql.raw.sarif
```

So digest do lệnh tính ra với digest của **cùng đối tượng** trong manifest. Nếu mismatch:

- không sửa file raw ngay để “cho khớp”;
- xác định có phải nhầm phiên bản, newline/encoding, nén/chuyển đổi hoặc download hỏng;
- giữ bản bị lệch ở vùng cách ly nếu cần điều tra;
- kiểm tra provenance và nguồn manifest;
- báo owner, phân loại **INTEGRITY_VERIFICATION_FAILED**, không tiếp tục dùng file này như bằng chứng không bị thay đổi.

Nếu hash **khớp**, chỉ chứng minh bytes khớp với digest tin cậy ở điểm được ghi; nó không chứng minh tool đã quét đúng commit, user hay scope. Do đó phải kiểm tra **provenance và completeness** độc lập.

### 15.3. Xử lý HTML và định dạng có nội dung hoạt động

Một report HTML có thể bao gồm nội dung được lấy từ HTTP response hoặc text do source code cung cấp. Khi đưa vào portal nội bộ, cần xem nó là **đầu vào có thể không tin cậy**, mở qua cách được tổ chức phê duyệt (sandbox/isolation, CSP và kiểm tra HTML phù hợp), tránh cho script trong report chạy với quyền của ứng dụng quản trị.

Không tự động nhúng toàn bộ raw HTML report vào dashboard có phiên quyền cao. Nếu chỉ cần số liệu, xuất **derived JSON/summary** đã xử lý nhạy cảm thường an toàn và dễ kiểm soát hơn.

### 15.4. Chứng minh retest đúng bản đã sửa

Một ticket ghi “fix deployed” cần gắn:

- source fix commit;
- build/container digest tương ứng;
- môi trường và thời điểm deployment;
- retest run ID với cùng testcase quan trọng;
- test dương/âm và oracle xác minh tình trạng;
- kết quả cuối, reviewer, exception nếu còn;
- xem có regression liên quan scope khác không.

Nếu DAST retest quét một build **trước fix** hoặc authentication setup lỗi, “0 alerts” không đủ để đóng finding; phải có bằng chứng đúng artefact và route reachability.

## 16. Tình huống xuyên suốt: từ báo cáo “0 alerts” đến hồ sơ audit-ready

### 16.1. Bối cảnh giả định

Đội quản lý một service đặt hàng Java/Spring Boot, chạy Semgrep và CodeQL trên pull request, ZAP trên staging. Staging có user `customer-a-test`, `customer-b-test` và hai đơn hàng giả. CI ban đầu chỉ lưu một dashboard với dòng:

```text
SAST: OK
DAST: 0 alerts
Release security: PASS
```

Đây là **tình huống học tập giả định**, không phải dữ liệu từ một dự án thật.

### 16.2. Điều tra lại bằng log và metadata

Reviewer truy xuất được các record còn lại:

| Nguồn | Quan sát trong ví dụ | Hệ quả |
| --- | --- | --- |
| Semgrep process | JSON có 2 alerts; file không đính kèm dashboard | “SAST OK” chưa thể nghĩa không có vấn đề |
| CodeQL | Có SARIF, build extraction chỉ bao phủ 1 module của 2 module dự kiến | Kết quả thiếu coverage |
| ZAP History | Sau redirect `/login` scanner liên tục nhận 200 HTML | Route protected chưa được kiểm thử |
| Authentication canary | `GET /api/me` trả 401 trong scan | Phải phân đoạn run theo thời gian hợp lệ |
| Summary ban đầu | Không ghi tool/ruleset/commit/role/scan mode | Không thể dùng làm hồ sơ kiểm toán đầy đủ |

Trước hết phải **sửa cách diễn giải**: “PASS” cũ là một tóm tắt sai/thiếu căn cứ, không phải bằng chứng chính thức rằng toàn bộ ứng dụng không có lỗ hổng. Giữ bản snapshot cũ và tạo **addendum có lịch sử**, không xóa nó khỏi record để che việc đánh giá ban đầu.

### 16.3. Khôi phục hồ sơ và phân loại

Nhóm tiến hành trong môi trường có quyền:

1. **Đóng băng run IDs và các artefact còn lại**; không thay raw JSON/SARIF/ZAP records.
2. Tạo manifest cho những file còn tồn tại, ghi rõ **artefact thiếu/không được thu**.
3. Xác minh commit của Semgrep/CodeQL và build staging của ZAP.
4. Ghi vấn đề CodeQL extraction 1/2 modules vào **ANALYSIS_INCOMPLETE**.
5. Ghi ZAP thiếu authenticated coverage; không coi `0 alerts` là kết quả của protected routes.
6. Triage 2 Semgrep alerts, xác định source→sink/barrier và bằng chứng hỗ trợ.
7. Tạo tóm tắt revision mới với **ngày UTC, owner, khuyến nghị retest và các giới hạn**.
8. Sửa pipeline để từ lần sau thu metadata, artifacts và quality gate trước khi tuyên bố PASS.

Đối với phần raw đã mất, **không tạo lại file để giả vờ đó là raw của lần chạy trước**. Có thể chạy lại trên cùng commit/build/fixture nếu khả thi và được phép, nhưng đó là **một run mới** với timestamp, tool version và môi trường thực của nó.

### 16.4. Lượt retest được thiết kế đúng

Sau khi sửa build/extractor và ZAP authentication:

```text
Run ID: devsecops-2026-demo-043 (new run)
Source commit: <same-or-new-commit-recorded-explicitly>
CodeQL extraction: verified both planned modules
Semgrep: completed with pinned local ruleset
DAST auth canary: PASS, expected subject/role/tenant
DAST protected route coverage: 9/9 planned, each with valid fixture
Findings: retained raw outputs; triage as separate workflow
Health and cleanup: PASS under stated policy
Evidence: manifest, digest verification and protected links
```

Ngay cả khi retest `043` có **0 DAST alerts**, báo cáo chỉ được phép nói **“không có alert khớp trong target/scope và phép kiểm tra cấu hình ở lần chạy này”**. Không khẳng định toàn bộ API “không thể bị khai thác”.

### 16.5. Điều gì khiến hồ sơ mới đáng tin cậy hơn?

Không phải vì số lượng file lớn hơn, mà vì:

- biết chính xác **đối tượng, công cụ, rule và môi trường**;
- có **bằng chứng tool/extraction/auth/health thực sự chạy**;
- có **giới hạn được công bố** thay vì che các route/module không được kiểm tra;
- bảo toàn **bản raw cùng digest**, không cho triage làm thay đổi nguồn;
- có **reviewer events, fix/retest evidence và lịch sử phiên bản summary**;
- dữ liệu nhạy cảm chỉ xuất hiện trong vùng có quyền và vòng đời phù hợp.

Một tóm tắt ngắn nhưng có đủ những mối liên hệ này có thể hữu dụng hơn một kho hàng gigabyte không có manifest hoặc quyền truy cập.

## 17. Bài tập thực hành và đáp án tham khảo

Tất cả tình huống dưới đây sử dụng **dữ liệu giả** và không yêu cầu chạy scanner trên hệ thống ngoài quyền. Khi làm bài, mỗi kết luận nên nêu **bằng chứng đã có, phần chưa biết, phân loại và hành động tiếp theo**.

### Bài 1. “0 alerts” nhưng thiếu bằng chứng chạy

Một pipeline tạo file `codeql.raw.sarif` có `"results": []`. Không có log database creation hoặc extraction, file không ghi query-pack version và job gặp timeout trước khi bước upload report.

**Câu hỏi:** có thể ghi CodeQL PASS và “no vulnerabilities” không?

**Đáp án:** **không**. Không đủ bằng chứng CodeQL đã phân tích đúng build/modules, file output có thể không phản ánh run hoàn chỉnh. Phân loại **ANALYSIS_INCOMPLETE/EVIDENCE_CAPTURE_INCOMPLETE**, giữ artefact hiện có dưới trạng thái `partial/unknown`, xác minh CLI/database/extraction/query pack và chạy lại theo kế hoạch. Một mảng result trống không tự chứng minh coverage.

### Bài 2. SARIF bị sửa sau khi lưu

Bạn có tệp SARIF gốc được đưa vào object store, manifest ghi digest SHA-256 từ lúc thu. Sau một lần tải để giao kiểm toán, hash của tệp tải về **không khớp** digest đã xác thực.

**Câu hỏi:** có nên mở file và sửa một số ký tự để hash giống? Kết luận gì?

**Đáp án:** không sửa file để “cho khớp”. Đánh dấu **INTEGRITY_VERIFICATION_FAILED**, kiểm tra có lấy nhầm phiên bản, lỗi truyền, giải nén, thay đổi newline/encoding hay sửa đổi trái phép; giữ dữ liệu hiện có ở vùng cách ly nếu cần, phối hợp owner. Chỉ dùng file làm raw evidence sau khi xác định phiên bản/nguồn và kiểm tra digest phù hợp.

### Bài 3. Hash khớp nhưng manifest cùng quyền ghi

CI job không tin cậy có quyền ghi đè cả `zap.raw.json` và `manifest.yml`, sau đó tính lại SHA-256 và ghi hash mới. Lần kiểm tra sau đều khớp.

**Câu hỏi:** có thể nói “không thể sửa chứng cứ” không?

**Đáp án:** không. Digest chỉ kiểm tra file **khớp giá trị tham chiếu**, không chứng minh ai sinh giá trị tham chiếu. Cần điểm neo tin cậy hơn: tách quyền producer/storage/attestation, ký manifest bằng key không nằm trong PR runner, object versioning/immutable retention thích hợp và access audit. “Hash match” không thay provenance và authenticity.

### Bài 4. Semgrep và CodeQL cùng báo một đường SQL

Semgrep báo ba alert tại cùng helper; CodeQL báo một path từ HTTP input tới helper đó. Reviewer xác minh một nguyên nhân: nối chuỗi đầu vào vào SQL text.

**Câu hỏi:** tổng kết có bốn vulnerabilities không?

**Đáp án:** không nên tự động đếm bốn. Tạo **một logical finding** nếu các alert thực sự cùng root cause/sink/phiên bản, giữ **bốn source references** và giải thích quy tắc gộp. Nếu Semgrep chỉ ra ba callsite độc lập có ảnh hưởng khác nhau, cần phân loại phù hợp thay vì ép gộp; kết luận dựa vào mã thực, không chỉ số tool reports.

### Bài 5. DAST “không thấy lỗi” vì hết phiên

ZAP xuất JSON có 0 alerts. ZAP History cho thấy sau một thời điểm, `GET /api/orders` chuyển sang `302 /login → 200 HTML`. Canary xác thực trong report thiếu.

**Câu hỏi:** phải ghi trạng thái nào?

**Đáp án:** **AUTH_FAILURE/PARTIAL_COVERAGE**. Phân đoạn thời gian request trước/sau khi mất phiên, xác minh protected routes nào đã thực sự được kiểm tra. Không dùng 0 alerts để bác bỏ SAST finding ở API bảo vệ. Sửa flow session/Context và chạy lại phần còn thiếu với fixture, role phù hợp.

### Bài 6. Báo cáo raw chứa session cookie

Một HAR/ZAP session trong artifact store nội bộ có cookie đăng nhập test còn hiệu lực; đường tải có thể xem bởi mọi contributor và đã được dán vào một ticket.

**Câu hỏi:** chỉ cần tạo bản PDF redacted mới là đủ chưa?

**Đáp án:** chưa. Cần **hạn chế ngay quyền truy cập vào raw/đường tải**, kiểm tra bản sao và truy cập, thu hồi/rotate session theo policy, xử lý sự cố nếu có và bảo vệ artefact gốc thích hợp. Bản redacted có thể phát hành sau khi kiểm tra, nhưng **không xóa được rủi ro từ bản cũ đã phát tán**.

### Bài 7. Finding được đánh dấu “accepted risk”

Một lập trình viên chuyển finding từ `CONFIRMED` sang `ACCEPTED_RISK`, không có lý do, owner hay thời hạn. Báo cáo sau đó tính finding này là “resolved”.

**Câu hỏi:** chấp nhận quy trình được không?

**Đáp án:** không đủ bằng chứng chấp nhận rủi ro. Yêu cầu **người phê duyệt có thẩm quyền, scope, tác động, biện pháp bù, lý do, expiry và ngày xem lại**; ghi event thay vì xóa finding gốc. Khi tạo summary, **accepted risk là rủi ro còn tồn tại theo ngoại lệ**, không mặc nhiên “verified fixed”.

### Bài 8. Số cảnh báo giảm sau thay ruleset

Tháng trước Semgrep quét 50 modules với 180 alerts. Tháng này 60 alerts, nhưng profile mới chỉ quét 20 modules; một số rule bị tắt và CodeQL extraction còn lỗi.

**Câu hỏi:** báo cáo “giảm 67% lỗ hổng” có đáng tin?

**Đáp án:** không. Không cùng scope/ruleset/coverage và alert count không bằng số lỗ hổng độc lập. Cần phân tích trong **tập rule/module có thể so sánh**, ghi loại trừ và lỗi extraction, đồng thời báo riêng rủi ro/độ bao phủ. Những đường mất coverage phải được xử lý, không biến thành cải thiện giả.

### Bài 9. File raw hết retention nhưng báo cáo vẫn cần kiểm toán

Theo chính sách đã được duyệt, raw HTTP session phải xóa sau vòng đời ngắn. Một báo cáo quý cũ vẫn trỏ tới URI raw đã bị xóa, trong khi digest, metadata và bản tóm tắt đã được giữ hợp lệ.

**Câu hỏi:** báo cáo quý cần thể hiện gì?

**Đáp án:** ghi rõ **raw đã hết hạn lưu đúng chính sách**, bằng chứng còn lại là metadata, manifest/digest, sanitized findings và decision trail với giới hạn xác minh hiện tại. Đừng mô tả link raw là còn truy cập. Cần kiểm tra khả năng chứng minh phù hợp mục đích kiểm toán khi thiết kế retention ban đầu; không tự giữ dữ liệu nhạy cảm vô hạn chỉ vì sợ câu hỏi tương lai.

### Bài 10. Quyết định false positive không có bằng chứng

Semgrep báo SQL injection trong controller; reviewer đóng `FALSE_POSITIVE` vì “DAST ZAP 0 alerts”, nhưng ZAP chạy guest và không có fixture để tới query.

**Câu hỏi:** nên xử lý quyết định này như thế nào?

**Đáp án:** mở lại **NEEDS_REVIEW**, không xóa event false positive cũ. Kiểm tra đường dữ liệu source→sink, có parameter binding/barrier thực sự hay không, và khả năng truy cập runtime. Nếu code nối dữ liệu vào SQL text ở sink thật, đây là vấn đề code cần xử lý dù DAST thiếu coverage. Ghi lý do đổi quyết định và người chịu trách nhiệm.

### Bài 11. Kiểm toán viên muốn bản gốc có mật khẩu

Người kiểm toán cần kiểm tra một phát hiện về thiếu bảo vệ HTTP header. Nhóm có bản raw chứa test token, session và request body nhưng người kiểm toán chỉ cần hiểu response headers và rule.

**Câu hỏi:** nên cung cấp toàn bộ raw không?

**Đáp án:** áp dụng **quyền tối thiểu**: cung cấp derived evidence với header liên quan, method/status, fixture ID, rule và digest/ref đến raw; nếu việc kiểm tra bắt buộc phải thấy raw, thực hiện qua **quy trình restricted access có audit log** và phê duyệt thích hợp. Không truyền token hoặc mật khẩu qua email/ticket chỉ vì yêu cầu “bản gốc”.

### Bài 12. Tạo hồ sơ cho một lần quét demo

Hãy tạo **trên giấy hoặc trong lab được phép** một hồ sơ với các trường:

```text
RUN_ID / SERVICE / OWNER:
SOURCE_COMMIT / DEPLOYED_ARTIFACT:
ENVIRONMENT / HOSTS / REPOS / EXCLUSIONS:
TOOL_VERSIONS / RULESET / QUERY_PACK / ZAP_PROFILE:
STARTED_AT_UTC / ENDED_AT_UTC / EXECUTION_STATES:
DAST_AUTH_CANARY / HEALTH / COVERAGE:

RAW_ARTIFACTS + DIGESTS + CLASSIFICATION:
DERIVED_REDACTED_ARTIFACTS + TRANSFORMER_VERSION:
MANIFEST_ATTESTATION / STORAGE_REFERENCE / RETENTION:

FINDING_ID / TOOL_NATIVE_REFS / RULE_ID:
HYPOTHESIS / CONFIRMED_EVIDENCE / GAPS:
CONFIDENCE / SEVERITY / OWNER:
TRIAGE_DECISIONS / APPROVAL / EXPIRY:
FIX_COMMIT / RETEST_RUN / RESULT:

AUDIT_SUMMARY_SNAPSHOT / REVIEWER / RELEASE_DECISION:
```

**Tiêu chí đạt:** người khác có thể dùng các reference có quyền để giải thích **đã kiểm tra gì, công cụ nào chạy đến đâu, một kết luận được hình thành ra sao, file có còn nguyên vẹn không, ai đã quyết định và dữ liệu được lưu/xóa theo policy nào**. Không đạt nếu chỉ có một file ảnh chụp “0 critical”.

## 18. Checklist lưu trữ báo cáo và kiểm toán trước khi phát hành

### Hồ sơ chạy và nguồn gốc

- [ ] Đã ghi **run ID duy nhất**, service/owner, source commit và deployed artefact nếu có DAST?
- [ ] Có version của Semgrep, CodeQL, ZAP và config/ruleset/query pack đã dùng?
- [ ] Có thời gian UTC cho run/tool start/end, metadata về runner và build?
- [ ] Ghi rõ scope, exclusions, ngôn ngữ/module, host, method, role, tenant và workflow state cần thiết?
- [ ] Có chứng minh CodeQL database/extraction thành công trên đúng mã dự kiến?
- [ ] Có xác minh Semgrep không bỏ qua file/rule vì parse/config error ngoài kế hoạch?
- [ ] Có ZAP auth canary, health checks, session status và evidence đúng protected endpoints?
- [ ] Có phân biệt completed, partial, aborted, failed và not executed?

### Raw output và integrity

- [ ] Các artefact raw được tạo đúng engine và **đã đóng file trước khi hash**?
- [ ] Không tự tạo report JSON rỗng để che thất bại của scanner?
- [ ] Có danh mục file với **size, digest SHA-256 thực, producer, run ID**?
- [ ] Digest được kiểm tra sau khi upload/copy tới kho evidence?
- [ ] Manifest có nguồn tin cậy, quyền ghi tách biệt hoặc signature/attestation khi policy yêu cầu?
- [ ] Có object versioning/retention và access logs phù hợp?
- [ ] Raw file được giữ không ghi đè; mỗi run mới có ID mới?
- [ ] File partial hoặc corrupt được đánh dấu đúng, không dùng làm bằng chứng complete?

### Bảo vệ dữ liệu và quyền truy cập

- [ ] Raw SARIF/JSON/HAR/ZAP session được phân loại và không mặc định công khai?
- [ ] Đã xem xét cookie, bearer, CSRF token, mật khẩu, PII, URL query, stack trace và source snippets?
- [ ] Có giảm thu thập ở nguồn, sử dụng synthetic fixtures và account test quyền tối thiểu?
- [ ] Derived reports được redact và **không thay raw**?
- [ ] Có mối liên hệ `derived_from` và version của normalizer/redactor?
- [ ] Có quyền truy cập theo role/need-to-know, audit của việc tải raw và chính sách cấp quyền?
- [ ] Có mã hóa truyền/lưu, khóa không nằm trong untrusted PR runner?
- [ ] Có policy retention, expiry, legal hold/exception và tiêu hủy bản sao/backup phù hợp?
- [ ] Nếu secret rò trong artifact, đã xử lý theo quy trình sự cố và thu hồi secret cần thiết?

### Triage và lịch sử xử lý

- [ ] Mỗi logical finding truy được về tool-native result/rule/URI/line hoặc runtime request evidence?
- [ ] Có ghi reviewer, timestamp, rationale và từng lần đổi trạng thái?
- [ ] False positive dựa trên **bằng chứng bác bỏ hypothesis**, không dựa “0 DAST alerts”?
- [ ] Accepted risk có owner/approver, lý do, biện pháp bù và expiry?
- [ ] Không nhầm `FIXED_PENDING_VERIFICATION` với `VERIFIED_FIXED`?
- [ ] Retest có đúng fix commit, deployed build, scope, role và test oracle?
- [ ] Có chính sách dedup giữ tất cả source refs nhưng tránh đếm alert lặp như finding độc lập?
- [ ] Severity, confidence, exploitability và coverage không bị gộp thành một chỉ số mơ hồ?

### Tóm tắt phục vụ kiểm toán

- [ ] Snapshot có revision/timestamp, mục đích, phạm vi và người tạo/review?
- [ ] Có số finding theo trạng thái, owner và hành động tiếp theo?
- [ ] Có **mẫu số coverage** và các gaps quan trọng, đặc biệt auth/DB/route?
- [ ] Có giải thích thay đổi tool/ruleset/scan scope trước khi so sánh trend?
- [ ] Mỗi kết luận trọng yếu có stable evidence reference đến bản raw/decision nếu có quyền?
- [ ] Report không gọi “0 alerts” là “không có lỗ hổng”?
- [ ] Có ghi những raw objects đã hết retention và giới hạn kiểm chứng còn lại?
- [ ] Không có ticket hoặc attachment chứa secret, JWT, password hay response người dùng thật?

### CI/CD và bàn giao

- [ ] Pipeline thu log/error/status kể cả khi scanner fail, và cleanup luôn chạy?
- [ ] Không có bước `|| true` hoặc ngoại lệ khiến scan incomplete được coi PASS âm thầm?
- [ ] Attestation/publish không để code PR không tin cậy tự sửa cả report và manifest?
- [ ] Quality gate kiểm tra integrity, privacy, provenance, completeness **và** chính sách security?
- [ ] Artefact có thể parse/đọc theo định dạng đã công bố, snapshot references còn hiệu lực?
- [ ] Có runbook bàn giao evidence cho auditor với quyền tối thiểu và access audit?
- [ ] Có người chịu trách nhiệm cho những artefact thiếu, finding chưa xử lý và exception cần tái xem xét?

## 19. Kết luận

**Lưu trữ báo cáo gốc, nhật ký và tóm tắt phục vụ kiểm toán** không phải hành động “copy file vào một thư mục rồi đóng ticket”. Đó là một quy trình bảo toàn **đối tượng kiểm thử, phương pháp thực thi, output gốc, bằng chứng bổ trợ, lịch sử kết luận và trách nhiệm xử lý**. Với Semgrep/CodeQL, cần bảo toàn source commit, engine/ruleset/query pack và tình trạng phân tích; với ZAP, phải gắn kết quả với đúng deployed build, môi trường, phiên, phạm vi, health và dữ liệu giả. Mọi kết luận bảo mật phải chỉ ra **đã quan sát gì và chưa kiểm tra được gì**.

Một mô hình đáng tin cậy gồm **raw artefact được bảo vệ → manifest/digest và chuỗi bàn giao → bản redacted/normalized có liên kết nguồn → triage events không xóa lịch sử → tóm tắt có snapshot, coverage và owner → CI/CD quality gate + retest**. Hash giúp phát hiện thay đổi bytes nhưng không thay chữ ký và kiểm soát quyền; redaction giúp chia sẻ an toàn nhưng không thay bản gốc; retention phục vụ mục đích chính đáng nhưng không phải lý do giữ token/PII vô thời hạn.

Khi phân biệt rõ **“scanner đã chạy”**, **“độ bao phủ đủ để kết luận”**, **“finding đã được xác minh”** và **“rủi ro đã được xử lý”**, nhóm DevSecOps có thể cung cấp bằng chứng kiểm toán vừa chính xác, vừa có thể truy vết và vừa tôn trọng nguyên tắc bảo vệ dữ liệu. Đây chính là giá trị của việc đọc kết quả SAST/DAST như một **quy trình ra quyết định có trách nhiệm**, không phải một con số cảnh báo trên dashboard.
