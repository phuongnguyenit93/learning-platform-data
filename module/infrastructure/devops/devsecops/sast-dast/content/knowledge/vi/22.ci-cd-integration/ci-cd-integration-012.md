# Tách kết quả an toàn bảo mật khỏi lỗi thực thi công cụ

## Mục tiêu và bối cảnh

Một pipeline có thể kết thúc với dấu kiểm màu xanh nhưng **không có phép kiểm bảo mật hợp lệ nào được hoàn thành**. Ví dụ: Semgrep không tải được rule pack, CodeQL không tạo được database Java và ZAP chỉ nhận trang đăng nhập vì tài khoản thử đã hết phiên. Nếu workflow bắt lỗi bằng `|| true` hoặc `continue-on-error` rồi in “0 alerts”, tổ chức sẽ hiểu sai rằng ứng dụng an toàn. Chiều ngược lại cũng nguy hiểm: một lần ZAP bị timeout do môi trường staging không sẵn sàng bị tự động ghi thành **lỗ hổng Critical** của ứng dụng dù chưa có bằng chứng nào về hành vi mất an toàn.

Bài thuộc chương **Tích hợp CI/CD** của module **DEVSECOPS_SAST_DAST**. Module hướng tới phân biệt **SAST** (phân tích mã nguồn tĩnh với **Semgrep, CodeQL**) và **DAST** (kiểm thử ứng dụng đang chạy với **ZAP**), biết lựa chọn phép kiểm, xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra phù hợp vào pipeline. Bài này giải quyết một yêu cầu nền tảng: **chất lượng thực thi của công cụ** và **kết luận bảo mật của ứng dụng** phải được thu thập, đánh giá và trình bày như **các chiều dữ liệu riêng**.

Sau bài học, bạn có thể:

1. Phân biệt **job/process exit status**, **scanner execution status**, **coverage**, **security findings**, **triage verdict** và **release decision**.
2. Nhận diện các lỗi công cụ như **build/extraction failure, parser failure, plugin lỗi, thiếu quyền, hết hạn token, WAF/rate limiting, timeout, artifact bị thiếu hoặc sai phiên bản**.
3. Thiết kế **mô hình trạng thái nhiều chiều** để `0 findings` chỉ có nghĩa khi việc quét hợp lệ và vùng cần kiểm tra thực sự được bao phủ.
4. Xác định yêu cầu riêng của **Semgrep, CodeQL, ZAP**: nguồn dữ liệu, điều kiện thành công, tín hiệu bảo mật và giới hạn của báo cáo.
5. Thiết kế pipeline và **quality gate** có chính sách rõ cho lỗi thực thi, findings chưa xác minh, lỗi đã xác minh và ngoại lệ có thời hạn.
6. Chuẩn hóa metadata, artifact, SARIF/JSON, log, độ tươi kết quả và khả năng truy vết từ **commit/build → scan → deployment**.
7. Thực hành triage, kiểm soát retry, bảo vệ secret, đo coverage và báo cáo rủi ro còn chưa đánh giá.

> **Giới hạn thực hành:** Chỉ chạy scanner trên repository, image, máy chủ và môi trường được chủ sở hữu cho phép. Ví dụ hostname, đường dẫn, ID, lệnh, tài khoản và báo cáo ở đây là mô phỏng, không xác nhận một hệ thống thật đã được kiểm thử. Không tắt xác thực/TLS, quét vượt scope hoặc dùng tài khoản thật để cố làm một job “pass”.

## 1. Sáu khái niệm phải tách trước khi thiết kế quality gate

### 1.1. Một job xanh không có nghĩa ứng dụng an toàn

| Chiều | Câu hỏi | Ví dụ | Không đồng nghĩa |
| --- | --- | --- | --- |
| **CI job/process status** | Script/job có chạy xong theo quy tắc runner không? | Shell exit `0`, GitHub Actions job `success` | Scanner có thực thi đầy đủ |
| **Scanner execution status** | Công cụ có thực sự bắt đầu, hoàn thành phân tích và tạo kết quả có thể tin? | `COMPLETED`, `FAILED`, `TIMED_OUT` | Đã kiểm tra đúng scope |
| **Coverage / assessment validity** | Những file, module, route, account, môi trường cần thử có được đánh giá hợp lệ? | 8/10 modules, 14/20 authorization cases | Không có lỗ hổng |
| **Raw security signals** | Engine quan sát những pattern/behavior nào? | 4 Semgrep alerts, 1 ZAP warning | Đã được chứng minh là TP |
| **Triage verdict** | Finding là confirmed, false positive hay unverified? | 1 TP, 2 FP, 2 needs review | Quyết định chấp nhận rủi ro hay release |
| **Policy / release decision** | Theo risk policy, workflow có được triển khai không? | `BLOCK`, `ALLOW`, `REVIEW_REQUIRED` | Đồng nhất với exit code hay severity |

Giả sử:

~~~text
CI runner:           SUCCESS
Semgrep CLI:         command returned zero because errors ignored
Rule pack:           failed to download
Scan coverage:       0 Java files assessed
Security findings:   unknown / not evaluated
Release decision:    requires separate policy review
~~~

**Runner SUCCESS là thông tin về orchestration**, không phải kết luận bảo mật. Một hệ thống báo cáo tốt phải hiển thị **scan failure** mà không biến nó thành `NO_FINDINGS`.

### 1.2. “Không có finding” cần ít nhất ba điều kiện

Một thông điệp `NO_FINDINGS_IN_EVALUATED_SCOPE` chỉ phù hợp nếu:

1. **Execution hợp lệ:** scanner tải được rule/query, parse/extract được target, chạy hết theo tiêu chí được duyệt, tạo report không lỗi.
2. **Coverage đủ cho phát biểu đó:** phạm vi và preconditions cần thử được nêu rõ; exclusions được công bố; target là đúng build/deployment.
3. **Không có alert thuộc rule set/scenario đã chạy**. Nếu có alerts đã triage FP, chỉ nên nói **không có finding đã xác minh vượt chính sách**, đồng thời công bố số alerts/FP; không đánh tráo thành “scanner không phát hiện gì”.

Ngay cả ba điều kiện trên cũng chỉ cho phép nói **“không phát hiện vấn đề trong phạm vi được đánh giá bằng các phép kiểm đã thực hiện”**. Nó không chứng minh toàn bộ ứng dụng không có lỗ hổng, zero-day, logic bug hoặc vấn đề ở module/route chưa thử.

### 1.3. Lỗi công cụ khác lỗ hổng ứng dụng

| Hiện tượng | Lớp nguyên nhân chính | Trạng thái đề xuất |
| --- | --- | --- |
| CodeQL database creation không hoàn tất | Build/extraction/environment | `TOOL_EXECUTION_FAILED` |
| ZAP chỉ thấy login page vì phiên hết hạn | Authentication/test setup | `AUTH_BASELINE_FAILED` |
| Semgrep rule pack bị thiếu, nhưng script vẫn in “0 issues” | Scanner configuration | `RULESET_NOT_LOADED` |
| ZAP gặp nhiều HTTP 429 từ gateway, không tới handler | Rate limit/ROE | `ASSESSMENT_INCOMPLETE` |
| Java service có SQL injection đã được xác minh | Application security | `CONFIRMED_FINDING` |
| API trả object tenant A cho user B trái policy | Application authorization | `CONFIRMED_FINDING` |
| Scanner cảnh báo SQL injection ở prepared statement đã review đúng | Detection quality | `FALSE_POSITIVE` |
| Không thử được gRPC bidirectional stream vì harness thiếu hỗ trợ | Capability/coverage | `TOOL_UNSUPPORTED` |
| DAST thấy 502 do upstream staging chết | Infrastructure/test validity | `TARGET_UNAVAILABLE`; chưa có security verdict |

**Có thể tồn tại đồng thời** lỗi công cụ và lỗ hổng thật trong cùng một pipeline. Ví dụ Semgrep phát hiện SQL injection có bằng chứng, còn CodeQL không extract được project. Phải giữ **finding SQL injection** và **coverage gap CodeQL** thay vì chọn một trạng thái chung che mất thông tin.

### 1.4. Bốn dạng kết luận cần xuất hiện riêng trên dashboard

1. **Security findings:** TP/FP/needs-investigation, severity, owner, artifact, bằng chứng.
2. **Assessment quality:** scan completed/failed/partial, tool versions, rule versions, execution errors.
3. **Coverage:** module, source path, API route, auth role, method, build, testcases đã đánh giá.
4. **Governance/release:** waiver, risk acceptance, expiry, approval, quyết định gate và phần rủi ro còn tồn.

Không ghi tất cả vào một cột “Passed/Failed”. Một finding `Critical` đã được risk owner chấp nhận theo phạm vi không trở thành `FALSE_POSITIVE`, và một job không chạy do registry từ chối truy cập không trở thành `SECURITY_PASSED`.

## 2. Mô hình trạng thái nhiều chiều

### 2.1. Không dùng một boolean `success` duy nhất

Một mô hình dữ liệu hữu ích:

~~~yaml
# Cấu trúc học tập; không phải schema chuẩn của scanner cụ thể.
assessment:
  id: "scan-fixture-2026-12-07"
  tool: "Semgrep"
  target: "orders-service at commit abc1234"
  execution:
    status: "COMPLETED"       # COMPLETED | FAILED | TIMED_OUT | CANCELLED
    parser_warnings: 0
  scope:
    planned: "all owned Java modules"
    evaluated: "4 of 5 modules"
    status: "PARTIAL"         # COMPLETE | PARTIAL | UNKNOWN | NONE
  detection:
    result: "FINDINGS"       # FINDINGS | NO_FINDINGS | NOT_EVALUATED
    raw_alerts: 3
  triage:
    confirmed: 1
    false_positives: 1
    unverified: 1
  governance:
    accepted_risks: 0
    release_decision: "REVIEW_REQUIRED"
~~~

Lưu ý **execution COMPLETED và scope PARTIAL cùng đúng**. Scanner có thể hoàn thành những file nó được chỉ định quét nhưng CI vẫn **chưa bao phủ toàn bộ phạm vi dự kiến**.

### 2.2. Bảng hai trục: trạng thái chạy × kết quả bảo mật

| Trạng thái thực thi / coverage | Có finding | Không có finding |
| --- | --- | --- |
| **Completed + valid scope** | Có thể triage và áp gate theo policy | `NO_FINDINGS_IN_EVALUATED_SCOPE` |
| **Completed + partial scope** | Giữ findings đã thấy **và** công bố vùng chưa quét | Không được báo toàn bộ app sạch |
| **Failed / timed out** | Có thể giữ một số alerts đã lưu nhưng **không tính scan hoàn chỉnh** | `NOT_EVALUATED`, không phải an toàn |
| **Unknown integrity / missing report** | Không được kết luận dựa vào bộ đếm chưa kiểm chứng | `SCAN_RESULT_UNTRUSTED` |

Một câu rất quan trọng: **“Có finding” là thông tin có thể sử dụng ngay cả khi scan bị ngắt; “không có finding” thường không có giá trị khi scan bị ngắt.** Tuy nhiên một alert được thu thập giữa chừng vẫn cần xác minh provenance/rule/độ toàn vẹn trước khi dùng làm căn cứ phát hành.

### 2.3. Gợi ý các enum độc lập

~~~text
execution_status:
  NOT_STARTED | RUNNING | COMPLETED | FAILED | TIMED_OUT | CANCELLED

coverage_status:
  COMPLETE | PARTIAL | NONE | UNKNOWN

detection_status:
  FINDINGS | NO_FINDINGS | NOT_EVALUATED

finding_verdict:
  UNTRIAGED | CONFIRMED | FALSE_POSITIVE | NEEDS_INVESTIGATION

remediation_status:
  OPEN | FIX_IN_CODE | FIXED_VERIFIED | MITIGATED | ACCEPTED_RISK

release_decision:
  ALLOW | BLOCK | REVIEW_REQUIRED | WAIVER_APPROVED
~~~

Các enum chỉ là **mẫu thiết kế**; sản phẩm thực tế có thể dùng tên khác, nhưng bắt buộc **giữ nghĩa**. `FAILED` là trạng thái công cụ, còn `CONFIRMED` là kết luận về lỗ hổng; không thể thay thế.

### 2.4. Sơ đồ quyết định tối thiểu

~~~mermaid
flowchart TD
    A["Scanner kết thúc hoặc bị ngắt"] --> B["Thu exit code, logs, report, target metadata"]
    B --> C{"Artifact/report toàn vẹn và scanner thực thi hợp lệ?"}
    C -->|Không| D["EXECUTION_FAILED / RESULT_UNTRUSTED"]
    C -->|Có| E{"Planned scope/preconditions có được bao phủ?"}
    E -->|Không| F["COVERAGE_PARTIAL + giữ findings đã thấy"]
    E -->|Có| G["ASSESSMENT_VALID"]
    G --> H{"Security signals?"}
    H -->|Có| I["Triage TP/FP/unknown theo policy"]
    H -->|Không| J["NO_FINDINGS_IN_EVALUATED_SCOPE"]
    D --> K["Khắc phục công cụ hoặc exception riêng"]
    F --> K
    I --> L["Decision engine: release policy + exception"]
    J --> L
    K --> L
~~~

Không tự động kéo mũi tên từ `EXECUTION_FAILED` sang `SECURITY_PASSED`. Nếu một pipeline vẫn phải release khi scanner không sẵn sàng, đó là **release waiver có thẩm quyền** dựa trên rủi ro chưa biết, không phải chứng nhận quét sạch.

### 2.5. Execution failed và scan quality failed không phải luôn có cùng nguồn

Ví dụ CodeQL CLI trả code kết thúc thành công, tạo SARIF hợp lệ, nhưng quá trình build **bỏ qua module payments**. **Execution có thể COMPLETED**, còn **coverage PARTIAL**. Nếu hệ thống chỉ nhìn process return code, sẽ đưa ra kết luận thiếu chính xác.

Ngược lại, ZAP tạo báo cáo có findings nhưng process return code cho biết chính sách cảnh báo vượt ngưỡng; scanner có thể đã chạy **đúng và hoàn chỉnh**. Exit code “non-zero” trong trường hợp này có thể đại diện **security gate**, không phải tool crash. Phải hiểu **hợp đồng của từng phiên bản công cụ/cấu hình**.

## 3. Một pipeline có nhiều loại thất bại cần phân biệt

### 3.1. Các giai đoạn có thể thất bại

~~~mermaid
flowchart TD
    A["Checkout commit"] --> B["Install dependencies / prepare scanners"]
    B --> C["Load rules, query packs, plugins và credentials"]
    C --> D["Build / SAST extraction / app deployment"]
    D --> E["Validate test target + auth baseline"]
    E --> F["Execute static/dynamic security tests"]
    F --> G["Produce and validate JSON/SARIF/artifacts"]
    G --> H["Ingest alerts + triage + coverage"]
    H --> I["Apply release quality gate"]
    B -. "Dependency/network failure" .-> J["Operational error"]
    C -. "Rules or credential failure" .-> J
    D -. "Build or extraction failure" .-> J
    E -. "Auth/target setup failure" .-> K["Invalid assessment"]
    G -. "Missing or malformed report" .-> K
    F -. "Confirmed weakness" .-> L["Security finding"]
    L --> H
~~~

Đây là sơ đồ khái niệm; ở CI thực, nhiều scanners chạy song song và một phần thất bại có thể không cản trở phần khác. Điều cần giữ là **lý do, phạm vi và trạng thái từng scanner**.

### 3.2. Phân loại nguyên nhân chi tiết

| Nhóm lỗi | Ví dụ | Dữ liệu cần lưu | Người xử lý chính |
| --- | --- | --- | --- |
| **Tool installation** | Không tìm thấy binary, sai architecture | Tool version/command, image runner | CI/Platform |
| **Network/dependency** | Registry timeout, 429 khi tải rule pack | URL domain không chứa secret, retry logs | CI/Network |
| **License/auth** | Token scanner bị thu hồi, API 401 | Token source reference (không ghi giá trị), status | Security platform |
| **Configuration** | Syntax sai, exclude hết file, scan sai path | Config revision, matched file count | AppSec/CI |
| **Parsing/extraction** | CodeQL thiếu classpath, language unsupported | Parse warnings, database stats, omitted modules | App/Build/AppSec |
| **Target availability** | Staging 502, pod crash | Deploy ID, health readiness, trace | SRE/App |
| **DAST auth/session** | Login thất bại, CSRF token thiếu | Auth diagnostic, baseline A/A test | AppSec/App |
| **Test data/state** | Object fixture chưa tạo, quyền test sai | Fixture provenance, expected policy | Test owner |
| **Protocol/tool capability** | Công cụ không decode được stream | Tested RPC type/feature, limitation | AppSec/Tooling |
| **Performance budget** | Scanner timeout/heap exhausted | Timeout, memory limit, planned scope | CI/Platform |
| **Output/ingestion** | SARIF hỏng, artifact không upload | File size/hash/schema/ingester error | Pipeline owner |
| **Policy gate** | Confirmed critical vượt quy định | Finding ID, exception, owner | Security governance |

**Lỗi policy gate có thể chứng minh công cụ chạy đúng**: đó là trường hợp scanner hoàn tất, report hợp lệ và kết quả cho thấy vấn đề cần chặn release. Không gộp với “scanner crash”.

### 3.3. Ba trạng thái thường bị lẫn

**Failed to scan:** công cụ không thực hiện phân tích có ý nghĩa. Ví dụ Semgrep không load được rules.

**Scanned, finding exists:** công cụ thực hiện đúng và báo issue; pipeline có thể kết thúc bằng non-zero **theo policy**.

**Scanned, no finding:** công cụ chạy đúng trong phạm vi cụ thể và không tìm thấy issue thuộc các quy tắc/kịch bản thực hiện.

Khi thiết kế báo cáo, hãy hiển thị cả **technical execution success** và **security result**, tránh một dấu màu duy nhất.

### 3.4. Không tất cả warnings đều là lỗi nghiêm trọng

Một số warning có thể chỉ mang thông tin, ví dụ rule deprecated nhưng vẫn chạy đúng; warning khác như **failed to parse protected Java module** làm coverage sai. Chính sách phải phân loại warning theo **khả năng ảnh hưởng đến tính đầy đủ của phép quét**, không cứ warning là fail hoặc bỏ qua tất cả.

Gợi ý:

- **Blocking operational:** mất toàn bộ result, database extraction fail, report không thể parse, runtime auth baseline fail.
- **Partial coverage:** một số files/modules/cases không được kiểm tra, phải nêu rõ và xử lý theo risk.
- **Non-blocking informational:** kết quả vẫn hợp lệ, warning không ảnh hưởng promised scope; lưu thông tin để xử lý sau.

### 3.5. “Tool unavailable” không giống “feature unsupported”

**Unavailable:** công cụ/hạ tầng nhất thời không truy cập được và có thể retry an toàn, ví dụ tải rule pack bị timeout.

**Unsupported:** công cụ/phiên bản không có năng lực kiểm tra kịch bản mong muốn, ví dụ DAST HTTP thông thường không hiểu một RPC streaming đặc thù. Retry nhiều lần không tạo thêm coverage; cần **harness khác, test khác hoặc công bố gap**.

## 4. Exit code, shell và những anti-pattern phổ biến

### 4.1. Exit code là tín hiệu quá trình, không phải nhãn bảo mật chung

Trên nhiều CLI, `0` có nghĩa command hoàn thành theo cấu hình hiện tại, còn non-zero có thể là:

- Cảnh báo vượt ngưỡng do cờ `fail-on-findings`.
- Scanner không tải được config/rules.
- Build/extraction hỏng.
- Timeout/OOM.
- Server API lỗi hoặc không thể upload report.
- Trạng thái cảnh báo ZAP warning/fail được cấu hình để làm exit khác `0`.

**Không có bảng mã thoát phổ quát** cho Semgrep, CodeQL, ZAP và mọi version. Khi triển khai, phải **pin version, đọc tài liệu CLI/action của version ấy và test từng tình huống bằng fixture**.

### 4.2. Phản mẫu: che tất cả lỗi bằng `|| true`

~~~bash
# PHẢN MẪU: kết quả thật bị che; đây không phải cách tạo gate.
semgrep scan --config auto . || true
echo "Security scan passed"
~~~

Giả sử scanner thiếu network, không load rule, thiếu permission hoặc phát finding: shell có thể tiếp tục với thông báo “passed” không dựa trên điều kiện nào. `|| true` có thể dùng trong **bước thu thập có kiểm soát** khi trạng thái gốc được lưu và bước validation/gate sau đó chạy bắt buộc, nhưng **không được** biến mọi failure thành NO_FINDINGS.

### 4.3. Phản mẫu: `continue-on-error` không kết hợp quyết định cuối

Trong GitHub Actions, có thể để bước scan chạy với `continue-on-error: true` nhằm tiếp tục upload report. Nếu workflow **không kiểm tra outcome thực hoặc artifact** ở bước cuối, trạng thái job xanh là sai nghĩa. Phải có **job tổng hợp bắt buộc** quyết định dựa vào execution/coverage/results/waivers.

Tương tự:

- GitLab `allow_failure: true` có thể phù hợp job thử nghiệm nhưng không thay gate.
- Jenkins `catchError` hoặc đặt stage unstable phải đi cùng chính sách tổng hợp.
- Một wrapper luôn exit 0 để “giữ pipeline” chỉ hợp lệ nếu **cơ chế downstream chứng minh scan quality và security outcome**.

### 4.4. Phản mẫu: không có report thì mặc định mảng findings rỗng

~~~python
# PHẢN MẪU: đừng dùng để quyết định an toàn.
from pathlib import Path

report = Path("scan-results.json")
findings = [] if not report.exists() else load_findings(report)
if len(findings) == 0:
    print("PASS: no vulnerabilities")
~~~

Không có report có thể vì scanner crash, parser lỗi, artifact upload thất bại hoặc sai path. Phải ghi `REPORT_MISSING / ASSESSMENT_INVALID` và áp đúng policy.

### 4.5. Phản mẫu: dùng `grep 'error'` để quyết định scanner fail

Scanner log có thể chứa:

- Chuỗi `SQL error` trong response ứng dụng (là security signal).
- Log `no errors found`.
- Warning benign.
- Exception thật cần xử lý.

Không phân loại **process state hoặc finding severity** chỉ bằng một từ khóa log chung. Ưu tiên machine-readable status, exit code theo contract, artifact schema, scanner diagnostics và expected file/module count.

## 5. Semgrep: phân biệt rule match với engine/rule/config failure

### 5.1. Semgrep là SAST; kết quả phụ thuộc rule và file scope

**Semgrep** phân tích mã nguồn và một số dạng cấu hình dựa trên quy tắc/engine được chọn. Với CI, cần phân biệt:

- **Rule loading:** config/ruleset có được tải và parse không?
- **File discovery:** scanner có thấy đúng thư mục/ngôn ngữ hay ignore/exclude hết mục tiêu?
- **Parsing/analysis:** những file quan trọng có parse được không?
- **Execution budget:** timeout/memory và giới hạn engine có bỏ qua rules/files không?
- **Alert output:** pattern/taint findings được ghi ở định dạng đã yêu cầu?
- **Scanner policy:** exit code có được cấu hình để không-zero khi finding xuất hiện không?

Một rule `INFO` match lời gọi `findById(id)` chỉ là tín hiệu cần review BOLA; nó không tự chứng minh endpoint lộ dữ liệu nếu service có object policy hoặc scoped query đúng.

### 5.2. Một lệnh quét minh họa

~~~bash
# Lệnh minh họa: chỉ chạy trong repository được phép.
# Pin phiên bản Semgrep và ruleset theo cơ chế của dự án.
semgrep scan --config ./security-rules --json --output semgrep-results.json .
~~~

Trước khi dùng, phải xác minh **tùy chọn CLI ở phiên bản Semgrep đã pin**, quyền truy cập ruleset và cách xác định exit code. Với cấu hình sử dụng registry/cloud rules, phải có kế hoạch nếu token/network lỗi. Khi scan do CI tích hợp nền tảng quản lý, các chế độ `semgrep scan` và `semgrep ci` có **workflow semantics khác nhau**; không tự gộp thành một hành vi chuẩn.

Không nên copy lệnh sang production pipeline khi chưa thử trên bộ code fixture có **một rule positive, một rule negative và một lỗi cấu hình cố ý**.

### 5.3. Bốn kịch bản cần phân biệt

| Kịch bản | Điều quan sát | Kết luận |
| --- | --- | --- |
| Rules loaded, 300 files scanned, có 5 findings | Scan hợp lệ; cần triage finding | `EXECUTION_COMPLETED + FINDINGS` |
| Rules loaded, 300 files scanned, không findings | Có thể hợp lệ trong rule scope | `COMPLETED + NO_FINDINGS_IN_SCOPE` |
| Config path sai/rule YAML invalid, 0 report | Scanner không chạy đúng | `RULE_CONFIG_FAILED` |
| 300 files dự kiến nhưng chỉ 12 được quét do ignore config | Scan có thể hoàn tất | `COVERAGE_PARTIAL` |
| Parser bỏ qua 2 file Java mới do syntax chưa hỗ trợ | Scan phần còn lại | `PARSE_COVERAGE_GAP` |
| Engine timeout một số rule/taint analysis | Một phần có findings | `PARTIAL_RESULTS + EXECUTION_WARNING` |

**Một kết quả JSON có `results: []` không đủ để nói clean** nếu log/metadata chứng minh config lỗi hoặc files không được phân tích. Tùy engine/version, các errors có thể nằm trong report hoặc logs; ingestion phải kiểm tra từng nguồn theo hợp đồng đã pin.

### 5.4. Trường nào nên giữ trong artifact Semgrep?

~~~yaml
# Record chuẩn hóa giả định, không phải cấu trúc JSON gốc.
semgrep_assessment:
  tool_version: "pinned-version"
  mode: "semgrep scan"
  config_ref: "security-rules@revision-R7"
  source_commit: "abc1234"
  expected_modules: 5
  evaluated_modules: 4
  files_seen: 420
  files_evaluated: 387
  parse_errors: 2
  scan_execution: "COMPLETED_WITH_WARNINGS"
  coverage: "PARTIAL"
  raw_findings: 7
  security_verdict: "REQUIRES_TRIAGE"
  logs_ref: "artifact/semgrep-run-R7"
~~~

Các con số là ví dụ. Nếu tool không xuất `files_evaluated` theo cùng nghĩa, phải định nghĩa **cách suy ra** từ inventory/log, không tự bịa. Đừng đánh `COMPLETE` khi số file dự kiến chưa xác định hoặc một language bị bỏ qua.

### 5.5. Cách xử lý khi Semgrep alert nhưng CLI trả non-zero

Không quy non-zero ngay thành “tool failed”. Kiểm tra:

1. Phiên bản/config có quy định exit code khi gặp finding hay không?
2. Rules đã tải thành công, scan có chạy đến cuối không?
3. Report JSON parse được và có rule IDs/path/locations nhất quán không?
4. Warnings/errors có làm bỏ qua phạm vi đáng kể không?
5. Raw findings đã được triage theo policy hay còn pending?

Nếu mọi điều kiện thực thi hợp lệ, non-zero có thể là **security gate triggered**, không phải **execution failure**. Nếu rule tải thất bại, dù exit code tương tự, đó là **configuration failure**. Luôn kiểm tra **lý do**, không chỉ con số.

### 5.6. Chất lượng rule và suppression

Một codebase có thể nhận nhiều cảnh báo sai do heuristic quá rộng. Giải pháp là:

- Tạo **positive và negative rule fixtures**.
- Chỉnh rule/model để tăng precision mà không bỏ các positive đã biết.
- Khi cần, suppress **finding cụ thể** với lý do, reviewer, revision và trigger xem lại.
- Giữ riêng **accepted risk** cho lỗi đã xác minh nhưng được cấp quyền tạm chưa sửa.
- Không tắt toàn bộ ruleset để pipeline xanh rồi báo `SECURITY_PASSED`.

**False positive** của Semgrep là kết luận về một match/rule theo evidence; **scanner failed** là kết luận về khả năng thực hiện quét. Hai trạng thái không thay thế nhau.

## 6. CodeQL: database/extraction hoàn thành chưa chắc coverage đủ

### 6.1. CodeQL có nhiều giai đoạn độc lập

Đối với Java, một pipeline CodeQL thường liên quan:

1. **Chuẩn bị môi trường:** tool version, language, workflow config.
2. **CodeQL database creation/extraction:** thu thập code và mô hình được hỗ trợ; với ngôn ngữ build-based có thể cần build/autobuild phù hợp.
3. **Query pack/suite resolution:** tải/định danh queries và dependencies.
4. **Analysis:** thực thi queries trên database.
5. **Output:** SARIF hoặc định dạng báo cáo được hỗ trợ.
6. **Upload/ingestion:** đẩy kết quả vào code-scanning platform nếu được cấu hình.
7. **Policy gate:** đánh giá findings cùng coverage và version.

Một bước `codeql database analyze` thành công không chứng minh `database create` đã extract **mọi Java module** trong monorepo. Một upload SARIF thành công không chứng minh analyzer đã quét đúng commit hoặc artifact.

### 6.2. Ví dụ lệnh theo từng stage

~~~bash
# Chỉ là ví dụ hướng dẫn; flags/path cần đối chiếu phiên bản đã pin.
codeql database create codeql-db --language=java \
  --source-root=. --command="./gradlew assemble"

codeql database analyze codeql-db \
  java-security-and-quality.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
~~~

**Không chạy nguyên lệnh nếu dự án không dùng Gradle, không có suite tương ứng hoặc không được phép build.** Database creation, language extraction, query suite reference và option cụ thể phải được test với phiên bản CodeQL CLI/workflow thực. Bài không chạy build, Gradle hay CodeQL trên repository.

### 6.3. Ma trận lỗi CodeQL

| Điểm kiểm tra | Tình huống lỗi | Trạng thái đúng |
| --- | --- | --- |
| Build/extraction | Module payments thiếu classpath, không extract | `EXTRACTION_FAILED/PARTIAL` |
| Query resolution | Không tìm thấy query pack/suite | `QUERYSET_FAILED` |
| Analysis engine | Hết bộ nhớ hoặc timeout | `ANALYSIS_FAILED/PARTIAL` |
| SARIF generation | File bị cắt, JSON không parse được | `REPORT_INVALID` |
| Upload API | SARIF hợp lệ nhưng platform trả 403 | `INGESTION_FAILED`; **analysis result có thể vẫn hợp lệ cục bộ** |
| Baseline/diff | So kết quả hai commit nhưng dùng query pack khác không ghi | `COMPARISON_NOT_TRUSTWORTHY` |
| Query semantics | Source–sink path có sanitizer được model thiếu | Có thể `FP` của query, không phải tool execution fail |
| No findings | Database thiếu module auth | `NO_FINDINGS_IN_EVALUATED_SCOPE + COVERAGE_GAP` |

**Upload thất bại** khác **analysis thất bại**. Nếu local SARIF hợp lệ, có thể giữ findings và retry upload có kiểm soát; vẫn phải báo ingestion chưa hoàn thành. Không biến `GitHub code scanning chưa hiện alert` thành “CodeQL tìm được 0”.

### 6.4. SARIF chứa những gì và không chứa những gì?

**SARIF** là định dạng tiêu chuẩn cho kết quả phân tích tĩnh, thường gồm:

- `runs`, tool/driver, phiên bản, rules.
- `results` với ruleId, level, message, locations và thông tin liên quan.
- Có thể có `invocations` hoặc diagnostics phụ thuộc producer.

SARIF **không tự bảo đảm** thông tin deployment, authentication baseline, live API coverage, query pack provenance hoặc mọi lỗi extractor. Cần thêm **sidecar metadata artifact** để diễn đạt trạng thái phân tích và scope. Nếu producer bỏ trống một trường tùy chọn, ingestion không nên mặc định trường đó là PASS; phải dựa trên **hợp đồng collector và evidence** đã được xác định.

### 6.5. Một SARIF có `results: []` phải đi kèm thông tin gì?

~~~yaml
codeql_analysis:
  source_commit: "abc1234"
  expected_java_modules: ["api", "domain", "payments"]
  extracted_java_modules: ["api", "domain"]
  database_creation: "COMPLETED_WITH_GAP"
  query_suite: "reviewed-security-suite@revision-12"
  analysis_execution: "COMPLETED"
  sarif_valid: true
  raw_results: 0
  upload_status: "COMPLETED"
  coverage_status: "PARTIAL"
  conclusion: "NO_ALERTS_IN_TWO_EVALUATED_MODULES_ONLY"
~~~

Hồ sơ trên **không thể** được dùng để ký nhận “payments không có lỗ hổng”. Đây là dữ liệu giả định, không phải một lần phân tích thực.

### 6.6. CodeQL finding chính xác nhưng business context chưa chắc

CodeQL có thể phát hiện taint flow tới sink nguy hiểm trong code; với các vấn đề **authorization thiếu theo object**, công cụ cần mô hình **guard, business policy và framework helpers** mới suy được đường bypass đáng tin. Vì thế:

- Findings là tín hiệu/đường phân tích cần triage.
- FP có thể do framework sanitizer hoặc policy helper chưa model.
- FN có thể do module/entry point/generated code bị bỏ sót.
- **Không dùng số CodeQL alerts** làm một thước đo coverage thay cho extraction metrics.

## 7. ZAP: request đã gửi chưa có nghĩa ứng dụng đã được kiểm tra

### 7.1. DAST cần target chạy được và có phiên test đúng

**ZAP** kiểm tra ứng dụng HTTP thực qua proxy/crawl/scan trong phạm vi được phép. Một scan hợp lệ cho API protected thường cần:

- Staging/test target đúng build, health/readiness ổn định.
- URL/host/port và scope rõ.
- Authentication method có thể thiết lập, session còn hiệu lực.
- Account/role/tenant fixtures đúng yêu cầu.
- CSRF token/nonce/dynamic parameters được xử lý phù hợp.
- SPA/API routes được khám phá hoặc cung cấp theo spec.
- Request thực sự tới **application handler**, không chỉ login/WAF error.
- Test operations đã được ROE duyệt, không gây side effect trái phép.

ZAP có thể chạy hết về mặt kỹ thuật mà **chỉ quét một trang login**, hoặc passive scan nhìn thấy response WAF mà không tới API. Kết quả `0 alerts` trong các trường hợp đó **không chứng minh chức năng bảo vệ có an toàn**.

### 7.2. Ví dụ sử dụng baseline có kiểm soát

~~~bash
# Ví dụ định hướng từ các packaged scans của ZAP.
# Phải kiểm tra cú pháp/phiên bản script và quyền ROE.
zap-baseline.py -t https://staging.example.test \
  -J zap-results.json -r zap-report.html
~~~

Baseline scan thường dựa vào crawling và passive checks của các response được thấy; không tự đánh giá BOLA hoặc các chức năng chỉ hoạt động sau login nếu chưa thiết lập authentication/scope. **ZAP active scan có thể gửi request thay đổi dữ liệu hoặc tác động ứng dụng**, không chạy ngoài môi trường và giới hạn được phê duyệt.

Với packaged scan, các mã thoát có thể được thiết kế để biểu diễn **WARN/FAIL/ERROR**, phụ thuộc script/version/options và ngưỡng cấu hình. Không gán một số exit code cố định mà không đọc **contract của bản ZAP đang dùng**.

### 7.3. Phân biệt scan execution, crawl coverage và authenticated coverage

| Điều quan sát | Có thể là kết quả | Kết luận thận trọng |
| --- | --- | --- |
| ZAP hoàn tất crawl 200 URLs public và có alerts | DAST valid ở vùng public đã quét | Giữ findings, báo scope |
| ZAP crawl 2 URLs, cả hai là login | Auth setup hoặc scope coverage thiếu | `DAST_AUTH_COVERAGE_FAILED` |
| Protected API tất cả trả 401 | Token/session không hợp lệ hoặc policy chặn | `AUTH_SETUP_FAILED` nếu positive baseline kỳ vọng ALLOW |
| ZAP nhận 403 từ WAF trước backend | WAF block, app handler chưa test | `BLOCKED_BEFORE_APP` |
| DAST có request 200 nhưng body HTML login | Route/fallback/session chưa hợp lệ | `BASELINE_INVALID` |
| ZAP không xử lý được dynamic CSRF token | Test request bị từ chối theo anti-CSRF | `REQUEST_REPLAY_FAILED` |
| Rate limit trả 429 sau một ít request | Tool có thể gửi quá dày hoặc quota quá thấp | Dừng, ghi `RATE_LIMITED` |
| Session hợp lệ, fixture A/A và B/B pass | Authenticated baseline có cơ sở | Tiếp tục security cases trong ROE |
| B truy cập fixture A nhận private JSON trái policy | Có thể BOLA | Triage như security finding, dừng mở rộng |

**Số HTTP requests không phải số security assertions hợp lệ.** Một triệu request nhận login page có thể có coverage ứng dụng thấp hơn 20 testcase được xác minh đúng role và object.

### 7.4. Một bộ baseline A/B giúp phân biệt lỗi setup

~~~text
Preconditions:
  user-A belongs to tenant T-A; owns synthetic ORD-A101.
  user-B belongs to tenant T-B; owns synthetic ORD-B201.
  No cross-tenant sharing.

Positive control A→A:
  GET /api/orders/ORD-A101 using credential A
  Expect app JSON for ORD-A101.

Positive control B→B:
  GET /api/orders/ORD-B201 using credential B
  Expect app JSON for ORD-B201.

Negative B→A:
  GET /api/orders/ORD-A101 using credential B
  Expect no private data A, no unauthorized side effect.

Do not classify security for B→A if A→A and B→B were not valid.
~~~

Các fixture chỉ là ví dụ. Một response `403` từ gateway cho B→A **không tự chứng minh** object-level server policy đúng, nếu A→A cũng bị chặn hoặc app handler không nhận request.

### 7.5. ZAP scan pass nhưng finding vẫn cần xác minh

| Alert thô | Bằng chứng cần thêm | Tình trạng có thể |
| --- | --- | --- |
| Thiếu `Content-Security-Policy` trên HTML page | Header thực, policy yêu cầu, edge ownership | Confirmed config finding hoặc not applicable |
| Response phản chiếu marker | Output context, encoding, browser rendering | TP/FP/needs review |
| Server trả 500 với input test | Root cause, error page, tác động, WAF | Needs investigation, không tự suy SQLi |
| Authenticated B nhận JSON của A | Identity/fixture/policy, source response | Confirmed BOLA nếu đủ evidence |
| HTTP 200 khi API test | Body là JSON hay login page, business assertions | Không tự gọi success |

**Độ tin cậy của alert** không đồng nghĩa **chất lượng thực thi** hay **severity**. Một ZAP alert high confidence có thể xảy ra trong phạm vi chỉ public pages, trong khi các private endpoints vẫn chưa được đánh giá.

### 7.6. Khi ZAP không hỗ trợ giao thức hoặc flow

Với GraphQL, gRPC, WebSocket, OAuth/OIDC, SPA và multi-step workflows, capabilities phụ thuộc add-ons/clients và cách cấu hình. Nếu scanner không hiểu một kiểu request, không thể tái tạo session hoặc không thực hiện được streaming, ghi **TOOL_UNSUPPORTED / TEST_NOT_EXECUTED** rồi chọn **integration/native test harness** phù hợp trong scope.

Không cố “đủ coverage” bằng cách tăng request rate, dò các internal endpoints hoặc bỏ qua CSRF/authorization của production. Một vùng không thể test phải được **công bố là chưa đánh giá**, không được giả lập PASS.

## 8. Baseline hợp lệ là precondition của security assertion

### 8.1. Định nghĩa một baseline tốt

Một baseline không chỉ là “server trả response”; nó cần đủ:

1. **Reachability:** đúng URL/network và đúng môi trường được duyệt.
2. **Build identity:** đáp ứng từ commit/image/deployment mà pipeline dự định kiểm tra.
3. **AuthN:** principal/session/test account thật sự đã xác minh.
4. **AuthZ positive:** người có quyền truy cập đúng fixture và route theo policy.
5. **Application path:** response được tạo bởi đúng handler hoặc business flow, không phải trang lỗi proxy.
6. **Test data state:** fixture tồn tại, không hết hạn, không bị worker khác thay đổi.
7. **Timing/quota:** không có timeout/rate limit che toàn bộ phép kiểm.

Nếu test BOLA nhận `404` cho cả A→A và B→A vì object fixture không tồn tại, negative 404 **không có giá trị đánh giá AuthZ**.

### 8.2. Baseline contract dưới dạng dữ liệu

~~~yaml
# Ví dụ hợp đồng kiểm tra; không phải ZAP native config.
authorized_baseline:
  environment: "staging"
  expected_build: "abc1234"
  route: "GET /api/orders/ORD-A101"
  actor: "synthetic-user-A"
  expected_body_type: "application/json"
  expected_object_id: "ORD-A101"
  expected_business_status: "DRAFT"
  reject_if:
    - "response is login HTML"
    - "unexpected redirect"
    - "gateway/WAF denial"
    - "session expired"
    - "wrong build"
    - "fixture missing or changed"
  on_failure: "ASSESSMENT_INVALID_FOR_THIS_CASE"
~~~

Hợp đồng này phải dựa vào **product owner**, không tự đoán rằng HTTP 200 luôn là allow hoặc 404 luôn là deny.

### 8.3. Baseline và security finding có thể cùng tồn tại

Giả sử ZAP thấy HSTS thiếu trên trang login, nhưng không đăng nhập được. Ta có thể:

- Giữ finding về header của **trang login** nếu evidence hợp lệ và policy áp dụng.
- Ghi **authenticated API coverage FAILED** vì không vào được protected routes.
- Không suy rằng các APIs protected không có lỗ hổng.

Một phép thử **partial** có thể có **finding hợp lệ trong phần đã đánh giá**; reporting phải phản ánh cả hai mặt.

## 9. Chuẩn hóa kết quả: một bản ghi cần đủ gì?

### 9.1. Mục tiêu của normalized assessment record

Không có một schema native duy nhất được tất cả Semgrep, CodeQL và ZAP dùng. Một chương trình CI/CD thường cần **adapter/collector** để biến output riêng thành bản ghi chung, trong khi vẫn giữ **raw artifacts** để audit và tái phân tích.

Hợp đồng tối thiểu gồm:

| Nhóm | Trường gợi ý | Mục đích |
| --- | --- | --- |
| **Identity** | `assessment_id`, `scanner`, `tool_version`, `mode` | Biết công cụ và cách chạy |
| **Provenance** | `commit`, `build_id`, `image_digest`, `deployment_revision` | Kết quả gắn đúng artifact |
| **Rules/models** | `ruleset_revision`, `query_suite`, `plugin_versions`, `vuln_db_timestamp` | Reproduce và so sánh đúng |
| **Scope** | `planned_assets`, `evaluated_assets`, `exclusions` | Chứng minh phạm vi được đánh giá |
| **Execution** | `started_at`, `finished_at`, `exit_code`, `execution_status` | Phân loại hoàn thành/thất bại |
| **Diagnostics** | `errors`, `warnings`, `timeouts`, `auth_baseline` | Phân loại công cụ, preconditions |
| **Artifacts** | `report_ref`, `hash`, `size`, `schema_version` | Phát hiện report missing/corrupt |
| **Detection** | `raw_alert_count`, `findings_ref` | Lưu tín hiệu bảo mật |
| **Triage** | `confirmed`, `false_positive`, `unverified`, `accepted_risk` | Không suy verdict từ số alert |
| **Policy** | `coverage_policy`, `release_decision`, `exception_refs` | Phê duyệt phát hành rõ ràng |

Không phải mọi giá trị đều được scanner cung cấp trực tiếp. Ví dụ image digest hoặc test fixture inventory phải do pipeline/deployment owner cung cấp. Khi không biết, ghi `UNKNOWN` hoặc `null` **kèm lý do**, không tự bịa để đủ schema.

### 9.2. Ví dụ một kết quả có findings và lỗi coverage

~~~json
{
  "schema_version": "example-1",
  "assessment_id": "SAST-2026-12-07-008",
  "scanner": {"name": "Semgrep", "version": "pinned"},
  "target": {
    "repository": "orders-service",
    "commit": "abc1234",
    "environment": "CI-source"
  },
  "execution": {
    "status": "COMPLETED",
    "exit_code": 0,
    "report_integrity": "VALID"
  },
  "coverage": {
    "status": "PARTIAL",
    "planned_modules": ["api", "domain", "payments"],
    "evaluated_modules": ["api", "domain"],
    "missing_modules": ["payments"]
  },
  "detection": {
    "status": "FINDINGS",
    "raw_count": 2,
    "findings_ref": "artifact/semgrep-results.json"
  },
  "triage": {
    "confirmed": 1,
    "false_positives": 0,
    "needs_investigation": 1
  },
  "policy": {
    "quality_gate": "REVIEW_REQUIRED",
    "reason": "one confirmed finding and uncovered payments module"
  }
}
~~~

Đây là **schema ví dụ**, không phải nội dung Semgrep mặc định. Nhìn bản ghi, người đọc không thể bị nhầm rằng `exit_code: 0` chứng nhận toàn repo sạch: chính `coverage.status` cho thấy `PARTIAL`.

### 9.3. Ví dụ tool failure có bộ đếm bằng 0

~~~json
{
  "schema_version": "example-1",
  "assessment_id": "DAST-2026-12-07-009",
  "scanner": {"name": "ZAP", "version": "pinned"},
  "target": {
    "url": "https://staging.example.test",
    "deployment_revision": "R8"
  },
  "execution": {
    "status": "FAILED",
    "reason": "AUTH_BASELINE_FAILED",
    "report_integrity": "VALID"
  },
  "coverage": {
    "status": "NONE",
    "planned_cases": 12,
    "evaluated_cases": 0
  },
  "detection": {
    "status": "NOT_EVALUATED",
    "raw_count": 0
  },
  "policy": {
    "quality_gate": "BLOCK",
    "reason": "authentication did not reach protected API"
  }
}
~~~

`raw_count: 0` không có nghĩa ZAP đã kiểm tra và thấy an toàn; `status: NOT_EVALUATED` là yếu tố quyết định ý nghĩa bộ đếm. Ví dụ `quality_gate: BLOCK` diễn đạt **một chính sách fail-closed giả định**, không phải ZAP tự gán.

### 9.4. Không gộp `findings: []` và `scan_results_missing`

Một thiết kế API intake tệ:

~~~text
if scan_file missing:
    findings = []
return PASS if findings is empty
~~~

Thiết kế tốt hơn:

~~~text
if raw report missing:
    assessment.execution = FAILED
    assessment.detection = NOT_EVALUATED
    assessment.reason = REPORT_MISSING
else if report invalid:
    assessment.execution = FAILED
    assessment.detection = NOT_EVALUATED
    assessment.reason = REPORT_INVALID
else:
    parse findings and diagnostics with tool/version adapter
    independently validate coverage, target and preconditions
~~~

**Bộ đếm 0 chỉ được diễn giải sau khi hoàn tất các điều kiện validity.**

## 10. Thu thập artifacts: làm sao biết report dùng được?

### 10.1. Báo cáo cần có cả raw artifact lẫn metadata riêng

Một bộ artifact cho từng scan có thể gồm:

~~~text
<assessment-id>/
  result.json-or-sarif         # output gốc của scanner
  execution.json              # exit code, timings, command identity
  coverage.json               # planned/evaluated scope, diagnostics
  baseline.json               # DAST auth/health/build assertions nếu có
  policy-decision.json        # gate result và decision reason
  logs-redacted.txt           # chỉ các dòng cần thiết, không token
~~~

Đây chỉ là **cấu trúc logic minh họa**, không yêu cầu worker tạo những file đó. Tên file và schema tùy hệ thống. Bản gốc cần được lưu **ở artifact store có phân quyền**, kiểm soát retention và ẩn credentials.

### 10.2. Report không rỗng vẫn có thể không hợp lệ

Trước khi nhập findings:

1. Kiểm tra **file tồn tại, size hợp lý và nội dung không bị cắt**.
2. Kiểm tra **UTF-8/JSON/SARIF schema** theo version tool.
3. Kiểm tra tool name/version và **ngữ nghĩa result fields** theo adapter.
4. Kiểm tra **target identity và run ID** khớp workflow hiện tại.
5. Đối chiếu **exit code, timeout, error logs và status**; không chọn một nguồn duy nhất tùy tiện.
6. Nếu report chứa **diagnostic errors**, phân loại ảnh hưởng scope.
7. Kiểm tra **upload/ingestion outcome** độc lập với analysis.
8. Nếu artifacts có thể bị sửa sau khi scan, dùng hash/signature/provenance phù hợp.

Một report chứa vài findings nhưng bị **cắt giữa chừng** không được dùng để nói “chỉ có vài issues”. Có thể cần giữ finding đã nhìn thấy để điều tra, đồng thời đánh `RESULT_PARTIAL_UNTRUSTED`.

### 10.3. SARIF: minh họa kết quả không có alerts

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {"name": "ExampleStaticAnalyzer", "version": "1.0"}
      },
      "results": []
    }
  ]
}
~~~

File trên là **SARIF-shaped example** rút gọn để hiểu trường `results`, không phải output được chứng thực của CodeQL. Một người có thể thấy `results: []` nhưng **không biết** expected files, build status, query suite, timeout hay language extraction. Cần bản ghi execution/coverage bổ sung.

### 10.4. Diagnostic handling phải là một policy rõ ràng

| Diagnostic | Có thể ảnh hưởng validity? | Quyết định mẫu |
| --- | --- | --- |
| Không tải được security ruleset | Có, mất toàn phép quét | `INVALID` |
| Bỏ qua file binary ngoài scope đã thống nhất | Có thể không | Ghi ignore reason |
| Không parse module Java trong scope | Có | `PARTIAL` hoặc `INVALID` tùy policy |
| SARIF upload thất bại sau analyze hợp lệ | Ingestion fail; analysis có thể hợp lệ | Retry upload, report failed ingestion |
| ZAP unauthenticated do cookie hết hạn | Có | `BASELINE_FAILED` |
| Scanner chạm timeout đúng khi gần hết job | Có thể đã bỏ dở | `TIMED_OUT`/partial; không suy clean |
| Một rule informational deprecated nhưng vẫn chạy | Có thể không ảnh hưởng coverage hiện tại | Lưu warning, lên lịch cập nhật |
| Rule có false positive trong một path | Không tự ảnh hưởng scanner execution | Triage finding riêng |

### 10.5. Mẫu kiểm tra tính hợp lệ của một JSON report

Đoạn **Python minh họa** phía dưới chỉ xác thực một số trường của **schema chuẩn hóa đã được tổ chức định nghĩa**, không nhằm parse trực tiếp JSON native của Semgrep/ZAP. Nó không chạy trong bài:

~~~python
import json
from pathlib import Path

def load_assessment(path: str) -> dict:
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("REPORT_MISSING_OR_EMPTY")

    data = json.loads(p.read_text(encoding="utf-8"))
    for required in ("assessment_id", "execution", "coverage", "detection"):
        if required not in data:
            raise ValueError(f"REQUIRED_FIELD_MISSING: {required}")

    execution = data["execution"]
    coverage = data["coverage"]
    detection = data["detection"]

    if execution.get("status") != "COMPLETED":
        raise ValueError("SCAN_EXECUTION_NOT_COMPLETED")
    if execution.get("report_integrity") != "VALID":
        raise ValueError("REPORT_INTEGRITY_NOT_VALID")
    if coverage.get("status") != "COMPLETE":
        raise ValueError("COVERAGE_NOT_COMPLETE")
    if detection.get("status") not in ("FINDINGS", "NO_FINDINGS"):
        raise ValueError("DETECTION_NOT_EVALUATED")
    return data
~~~

**Giới hạn của fragment:** nó là một **policy STRICT “đủ coverage mới tiếp tục”**, không kiểm tra hết provenance, scanner adapter hay nội dung tất cả fields. Một pipeline thực còn phải verify expected target, ruleset, timestamp, baseline và signed artifact nếu dùng; dùng JSON Schema hoặc validation framework khi thích hợp.

Không sửa `coverage.status` thành `COMPLETE` chỉ để vượt qua hàm kiểm tra; cần thực sự khắc phục phạm vi bị bỏ sót hoặc có **release waiver riêng**.

### 10.6. Không tin metadata do scanner tự khai nếu target có thể bị đổi

Một collector nhận file `report.json` và trường `commit: abc1234` do bước trước ghi, nhưng deployment DAST đã rollout sang build khác. Để giữ provenance:

- Build source revision do CI checkout cung cấp.
- Image digest lấy từ build/registry và **đối chiếu running image digest**.
- DAST target/build identity được xác minh từ source tin cậy hoặc deployment metadata.
- Scan ID và artifact name unique cho mỗi job/run.
- Không cho report cũ của run trước được chọn làm “mới nhất” một cách mơ hồ.

Nếu không biết report ứng với build nào, ghi **PROVENANCE_UNKNOWN**. Một finding thật vẫn cần điều tra, nhưng không được dùng report đó để khẳng định **bản release hiện hành** sạch.

## 11. Quality gate: đánh giá điều kiện kỹ thuật và security riêng

### 11.1. Hai cổng logic, một quyết định cuối

**Quality gate A — Assessment validity:** công cụ đã thực hiện đúng phép đánh giá đã hứa chưa?

- Tool/ruleset/query suite có khả dụng?
- Source/deployment đúng version?
- Planned scope được bao phủ?
- Report parse/integrity valid?
- DAST baseline đã xác thực đúng?
- Job/diagnostics có cho thấy kết quả đáng tin?

**Quality gate B — Security policy:** trong vùng được đánh giá hợp lệ, rủi ro có đạt tiêu chuẩn release?

- Confirmed critical/high findings còn open?
- Unverified high-confidence signals có cần timeboxed review?
- Accepted risks có approval, scope, expiry?
- Biện pháp bù có hiệu lực được owner xác nhận?
- New regressions so với baseline đã kiểm định?

**Cổng A không đạt** không tự chứng minh Cổng B đạt hoặc không đạt. Nếu tổ chức có cơ chế release trong tình trạng scanner unavailable, phải được ghi dưới **waiver/exception về thiếu bằng chứng**, không gọi an toàn.

### 11.2. Một bảng quyết định minh họa

| Assessment quality | Findings đã xác minh | Ngoại lệ | Quyết định ví dụ |
| --- | --- | --- | --- |
| Complete | Không có finding vượt ngưỡng | Không cần | `ALLOW` trong phạm vi được đánh giá |
| Complete | Có confirmed critical vượt policy | Không | `BLOCK` |
| Complete | Có confirmed finding được accept hợp lệ | Có, chưa hết hạn | `ALLOW_WITH_ACCEPTED_RISK` nếu policy cho phép |
| Complete | Có alert nghiêm trọng chưa triage | Chưa | `REVIEW_REQUIRED` / hold |
| Partial | Có confirmed high | Không | `BLOCK` và công bố gap |
| Partial | Không có finding | Không | `BLOCK` hoặc `REVIEW_REQUIRED` vì coverage thiếu |
| Failed | Unknown | Không | `BLOCK_ASSESSMENT_FAILURE` |
| Failed | Unknown | Release waiver hợp lệ | `WAIVER_APPROVED` **kèm NOT_EVALUATED** |
| Complete | Không finding nhưng provenance sai build | Không | `PROVENANCE_INVALID`, không cho clean |

Đây là **ví dụ chính sách fail-closed**. Với dự án có nhiều môi trường/phân loại dữ liệu khác nhau, ngưỡng gate có thể khác; việc cho release dù scan lỗi phải theo **thẩm quyền doanh nghiệp**, không phải một exception viết tay trong script bởi developer.

### 11.3. Thứ tự ưu tiên kiểm tra

~~~mermaid
flowchart TD
    A["Release decision requested"] --> B{"Artifact identity + report integrity hợp lệ?"}
    B -->|Không| C["Reject result / require new assessment"]
    B -->|Có| D{"Execution và promised coverage hoàn thành?"}
    D -->|Không| E["Coverage failure + separate waiver workflow"]
    D -->|Có| F{"Confirmed findings vượt policy?"}
    F -->|Có| G{"Risk acceptance hợp lệ và đúng phạm vi?"}
    G -->|Không| H["BLOCK_SECURITY"]
    G -->|Có| I["ALLOW_WITH_EXPLICIT_RISK"]
    F -->|Không| J{"Unverified urgent signals?"}
    J -->|Có| K["REVIEW_REQUIRED"]
    J -->|Không| L["ALLOW_IN_EVALUATED_SCOPE"]
~~~

Điều quan trọng nhất là **không lấy một exception bảo mật bù cho scanner không chạy**, cũng không lấy một scanner chạy hoàn hảo làm lý do bỏ qua lỗ hổng đã xác minh.

### 11.4. Rule finding, severity, confidence và triage verdict

Một cảnh báo Semgrep severity `ERROR`, CodeQL level `error` hay ZAP risk `High` có thể:

- Là **confirmed true positive** sau khi kiểm tra.
- Là **false positive** do rule/model/context.
- Chưa đủ dữ liệu để kết luận (**needs investigation**).
- Tồn tại thật nhưng đã được **risk owner chấp nhận tạm**.

**Severity ≠ confidence ≠ technical verdict ≠ release decision.** Với findings mới chưa triage, pipeline có thể áp **provisional hold** theo risk policy, nhưng không tự gắn TP nếu chưa xác minh.

### 11.5. Cẩn thận với exceptions

Một exception record cho **risk acceptance** nên chứa:

~~~yaml
# Record quản trị minh họa, không phải cấu hình tool thật.
security_exception:
  exception_id: "RA-014"
  category: "ACCEPTED_SECURITY_RISK"
  finding_ref: "CODEQL-SQLI-042"
  affected_service: "legacy-reporting"
  scope:
    environment: "restricted-staging"
    component_version: "abc1234"
    operation: "specific report query"
  business_rationale: "vendor migration pending"
  compensating_controls:
    - "approved gateway restriction with evidence"
    - "audit alerts monitored by owner"
  approved_by_role: "authorized-risk-owner"
  valid_from: "2026-12-07"
  expires_on: "2027-01-31"
  review_triggers:
    - "external exposure changes"
    - "fix becomes available"
    - "mitigation changes"
  evidence_ref: "redacted-risk-review"
~~~

Một **scanner outage waiver** khác về bản chất: cần ghi **thiếu phép kiểm nào, vì sao không thực hiện, thời hạn khắc phục coverage, người có quyền duyệt release và phạm vi rủi ro chưa biết**. Không được coi hai exception là một.

### 11.6. Không để rule-suppression thay thế risk acceptance

Nếu một SQL injection thật được risk owner tạm accept, không ghi `FALSE_POSITIVE` vào suppression để ẩn nó. Giữ verdict `CONFIRMED`, risk disposition `ACCEPTED`, deadline và controls. Nếu scanner báo sai ở một path được prepared-statement bảo vệ, có thể suppress riêng finding đó với evidence FP, **không chấp nhận rủi ro không tồn tại**.

### 11.7. Chính sách khi tool lỗi phải hữu hạn

Nếu Semgrep registry đang mất kết nối 10 phút:

- Retry **hữu hạn** theo policy (xem phần sau).
- Nếu vẫn không tải được rules, ghi `RULESET_UNAVAILABLE`.
- Nếu rule cache đã được approve và có digest/provenance phù hợp, policy có thể cho dùng cache đã xác minh; phải ghi cách chọn version và tính hợp lệ.
- Nếu phải release khi không quét được, dùng **waiver có approval, expiry và kế hoạch quét lại**.
- Không thay thế rule pack bằng empty ruleset và gọi PASS.

Với lỗi **trở thành feature unsupported**, retry không giải quyết; cần chuyển phương pháp hoặc công bố coverage gap.

## 12. Cấu trúc pipeline: collect → validate → classify → decide

### 12.1. Tách scanner job khỏi policy gate

Thay vì một bước `scan && if nonzero fail`, thiết kế các vai trò:

| Vai trò | Chức năng | Không được làm |
| --- | --- | --- |
| **Scan executor** | Chạy công cụ, giữ nguyên stdout/stderr/exit code, sinh raw report | Tự giả lập `findings: []` nếu tool fail |
| **Artifact collector** | Upload raw result, diagnostic và metadata đã lọc | Xóa thông tin lỗi để báo đẹp |
| **Validity validator** | Kiểm tra target/rule/revision, report integrity, execution, coverage | Dùng “raw_count=0” thay bằng chứng |
| **Finding normalizer** | Chuyển kết quả tool-specific sang bản ghi chuẩn, giữ link gốc | Tự gắn TP cho mọi alert |
| **Security triage/policy** | Dùng severity, verdict, exception và business policy | Coi accepted risk là FP |
| **Release aggregator** | Tổng hợp mọi scanner; cho phép/chặn/đòi review | Bỏ qua job cancelled/skipped |

~~~mermaid
flowchart LR
    A["PR / commit / deployment"] --> B["Semgrep executor"]
    A --> C["CodeQL executor"]
    A --> D["ZAP executor on authorized staging"]
    B --> E["Raw artifacts + diagnostics"]
    C --> E
    D --> E
    E --> F["Validity and coverage validation"]
    F --> G["Normalize findings and triage"]
    G --> H["Independent security policy decision"]
    F --> I["Independent execution/coverage gate"]
    H --> J["Final release decision + audit report"]
    I --> J
~~~

**Cổng thực thi** và **cổng bảo mật** có thể cùng tác động tới quyết định cuối, nhưng chúng phải có **lý do riêng**. Ví dụ kết quả có thể là “BLOCK bởi confirmed SQL injection; đồng thời CodeQL coverage partial” thay vì chỉ một chữ FAIL.

### 12.2. Shell wrapper: giữ exit code gốc, không che lỗi

Ví dụ **fragment Bash trong pipeline được phép**:

~~~bash
#!/usr/bin/env bash
set -u
mkdir -p scan-artifacts

# Không sử dụng set -e quanh command cần thu riêng exit status.
set +e
semgrep scan --config ./security-rules \
  --json --output scan-artifacts/semgrep.json .
scanner_rc=$?
set -e

# Ghi chính xác mã thoát; chưa diễn giải security/operational ở đây.
printf '{"exit_code":%d}\n' "$scanner_rc" \
  > scan-artifacts/semgrep-execution.json

# Đây là bước thu thập trạng thái gốc. Job tổng hợp phía sau phải
# đọc report và validate scope/rule loading/diagnostics.
# Không in "scan passed" tại đây.
~~~

**Lưu ý kỹ thuật:** nếu tool treo, runner timeout/OOM/cancel trước khi shell ghi `scanner_rc`, file execution JSON có thể không tồn tại. Aggregator phải phân loại **MISSING_EXECUTION_RECORD / JOB_INTERRUPTED**, không coi đó là exit 0. Ví dụ trên không bao gồm timeout manager, artifact upload, secret redaction hoặc parser; cần bổ sung khi triển khai.

Không dùng `set -e` mà không hiểu command grouping, subshell và pipe semantics. Chẳng hạn `scanner | tee log` có thể khiến shell quan sát exit code của `tee` thay vì scanner nếu không bật và hiểu `pipefail`. Việc lưu mã trả về phải được test với **tool exit khi findings**, **tool crash** và **tool success**.

### 12.3. GitHub Actions: khung điều phối có báo cáo bắt buộc

~~~yaml
# MẪU KIẾN TRÚC — KHÔNG chạy nguyên xi.
# PINNED_SHA và script ci/* là placeholders cần dự án triển khai.
name: Security assessment example
on:
  pull_request:

jobs:
  security_scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@PINNED_SHA

      - name: Run scanner and preserve raw outcome
        id: sast
        continue-on-error: true
        run: |
          mkdir -p scan-artifacts
          ci/run-semgrep-and-record-status.sh

      - name: Validate assessment and coverage
        if: always()
        run: |
          ci/validate-scan-execution-and-coverage.sh

      - name: Upload raw evidence
        if: always()
        uses: actions/upload-artifact@PINNED_SHA
        with:
          name: security-scan-evidence
          path: scan-artifacts/
          if-no-files-found: error
~~~

Đây là **skeleton giải thích vai trò các bước**, không phải workflow đã test hay cấu hình bảo mật đủ: các scripts, action commit SHA, runner permissions, tokens, version pinning, rule policy và gate còn phải được cung cấp. Cần bảo đảm bước `Validate assessment and coverage` **thực sự trả non-zero** nếu scanner bị lỗi/thiếu coverage, ngay cả khi `sast` đã dùng `continue-on-error`.

Trong GitHub Actions, một bước có `continue-on-error` có thể có **outcome gốc** khác **conclusion** đã điều chỉnh. Nếu pipeline chỉ nhìn `job success` hoặc `conclusion` mà không giữ outcome và report, nó có thể che failure. CI khác có cơ chế tương đương nhưng phải đối chiếu ngữ nghĩa riêng.

### 12.4. Vì sao phải upload bằng `always()`?

Nếu scanner thất bại, tổ chức vẫn cần:

- Log diagnostic đã redacted để sửa công cụ.
- Metadata commit/config/tool version để reproduce.
- SARIF/JSON một phần nếu đã được tạo.
- Evidence về phase dừng và resource/timing.
- Decision reason của aggregator.

Vì vậy, một bước thu artifacts có thể được cấu hình chạy **ngay cả khi scan stage fail**, nhưng điều đó **không** nghĩa gate cuối được phép bỏ failure. Cần phân biệt **tiếp tục để thu bằng chứng** và **tiếp tục để release**.

### 12.5. Job phụ thuộc phải xử lý `skipped/cancelled`

Một scan có thể không chạy vì:

- Build job trước đó fail.
- Workflow điều kiện nhánh không match.
- Runner bị cancel.
- DAST staging deploy không hoàn tất.
- Feature chỉ bật cho một workflow không bao gồm PR hiện tại.

**Không có artifact** từ những job đó không phải `NO_FINDINGS`. Aggregator phải biết **planned scanners by event/environment**, lý do job skipped và chính sách tương ứng. Nếu DAST chỉ được chạy trong staging deployment chứ không chạy cho PR, báo **DAST_NOT_SCHEDULED_ON_PR**, không ghi `DAST_PASS`.

### 12.6. Một ví dụ tách stage theo mức rủi ro

| Stage | Phép kiểm | Rủi ro tác động runtime | Tín hiệu validity |
| --- | --- | --- | --- |
| PR | Semgrep rule set | Chủ yếu đọc source | Files/rules loaded, parse/extraction scope |
| PR | CodeQL query analysis | Chủ yếu build/extract source | Database extraction, query execution, SARIF |
| Build | Dependency/image scan | Chủ yếu đọc artifact/registry | SBOM, digest, advisory DB |
| Deploy staging | ZAP baseline/auth test | Có traffic tới app test | Health, build, fixture, session |
| Deploy staging | ZAP security cases | Có thể có side effects | ROE, request budget, handler reached |
| Release | Aggregate/gate | Quản trị quyết định | Provenance, coverage, findings, exceptions |

Không tự yêu cầu DAST active scan trên mọi pull request nếu không có environment/fixtures đủ an toàn. Chọn **thời điểm và loại phép kiểm** theo mức độ tác động, nhưng báo **chỗ nào chưa được đánh giá**.

## 13. Bộ quyết định có test: khi nào PASS, BLOCK, REVIEW?

### 13.1. Tách ba kiểm tra trước khi quyết định

Giả sử policy có:

1. **Integrity check:** artifacts thuộc đúng build, report hợp lệ, không bị thay bằng file của run khác.
2. **Coverage check:** các required scanners/tests thực thi hợp lệ với planned scope.
3. **Security check:** không còn confirmed finding vượt ngưỡng mà không có exception hợp lệ; alerts cấp bách chưa rõ cần review.

**Chỉ khi integrity và coverage đạt**, ta mới có căn cứ đưa ra security conclusion cho scope đó. Nếu có **confirmed finding đã biết từ trước**, vẫn áp security block riêng ngay cả khi scanner lần này bị lỗi; không đợi quét lại để “khôi phục” một lỗ hổng đã được xác minh.

### 13.2. Pseudocode cho decision engine

~~~python
# Pseudocode Python: không phải CI script đã triển khai.
# Các bản ghi phải qua schema/provenance validation trước.
def decide(assessments, confirmed_findings, policy):
    issues = []

    for run in assessments:
        if run["execution"]["report_integrity"] != "VALID":
            issues.append(("INVALID_REPORT", run["assessment_id"]))
        if run["execution"]["status"] != "COMPLETED":
            issues.append(("EXECUTION_INCOMPLETE", run["assessment_id"]))
        if run["coverage"]["status"] != "COMPLETE":
            issues.append(("COVERAGE_INCOMPLETE", run["assessment_id"]))

    if issues:
        # Security findings from other verified runs remain relevant.
        return {"decision": "BLOCK_ASSESSMENT_QUALITY",
                "quality_issues": issues}

    unresolved = [
        f for f in confirmed_findings
        if policy.blocks(f) and not policy.has_valid_exception(f)
    ]
    if unresolved:
        return {"decision": "BLOCK_SECURITY_FINDINGS",
                "finding_ids": [f["id"] for f in unresolved]}

    if policy.has_untriaged_urgent_signals():
        return {"decision": "REVIEW_REQUIRED"}

    return {"decision": "ALLOW_IN_EVALUATED_SCOPE"}
~~~

Đây là **logic minh họa**, với một chính sách nghiêm ngặt chặn khi có bất cứ required assessment nào thiếu coverage. Nó **không** định nghĩa `policy.blocks`, `has_valid_exception`, chưa xử lý `NOT_SCHEDULED` hoặc release waiver hợp lệ; một hệ thống thật phải giải quyết những điều đó và phân biệt các lý do cùng lúc.

### 13.3. Cần giữ tất cả lý do, không chỉ lý do đầu tiên

Đoạn code trên return sớm để dễ đọc, nhưng một report thực tế nên **ghi nhận đồng thời**:

~~~yaml
release_gate:
  decision: "BLOCK"
  reasons:
    execution_or_coverage:
      - "CODEQL_PAYMENTS_MODULE_NOT_EXTRACTED"
      - "ZAP_AUTH_BASELINE_FAILED"
    security:
      - "SEMGR_EP_SQLI_042_CONFIRMED_OPEN"
    governance:
      - "risk_acceptance_RA_014_EXPIRED"
  next_owners:
    - "Java build owner"
    - "DAST auth fixture owner"
    - "Application remediation owner"
    - "Risk owner"
~~~

Những giá trị là ví dụ. Nếu collector chỉ trả **“BLOCK”** mà không nói nguyên nhân, người xử lý có thể nhầm giữa sửa lỗ hổng ứng dụng và sửa tool configuration.

### 13.4. Unit tests cho policy gate

| Case | Execution | Coverage | Security | Expected decision |
| --- | --- | --- | --- | --- |
| G-01 | All completed | Complete | Không finding vượt policy | ALLOW |
| G-02 | Semgrep failed to load rules | None | 0 raw alerts | BLOCK_ASSESSMENT_QUALITY |
| G-03 | CodeQL completed | Partial module coverage | 0 raw alerts | BLOCK/REVIEW theo coverage policy |
| G-04 | ZAP completed, auth baseline failed | Protected API not evaluated | 0 alerts | BLOCK/REVIEW, không ALLOW |
| G-05 | All completed | Complete | Confirmed critical open | BLOCK_SECURITY |
| G-06 | All completed | Complete | Confirmed finding + approved exception | ALLOW_WITH_RISK nếu policy cho phép |
| G-07 | All completed | Complete | Urgent unverified alert | REVIEW_REQUIRED |
| G-08 | Cancelled job | Unknown | No artifact | BLOCK_ASSESSMENT_QUALITY |
| G-09 | All completed | Complete | Finding FP có evidence | Không chặn vì finding đó |
| G-10 | Report valid nhưng commit mismatch | N/A | Không findings | BLOCK_PROVENANCE |
| G-11 | Scanner result old > allowed freshness | Unknown current | Không findings | BLOCK_STALE_ASSESSMENT |
| G-12 | DAST chưa scheduled trên PR theo policy | Not required at PR stage | SAST green | PR gate có thể ALLOW; **không ghi DAST pass** |
| G-13 | Scan failed, release waiver approved | Not evaluated | Unknown | WAIVER_APPROVED + công bố gap |

**Golden tests** cho aggregator phải chạy trên các record giả lập này và chứng minh **không có đường code mặc định `[] ⇒ PASS`**.

### 13.5. Risk acceptance và scanner waiver là hai nhánh

~~~text
CONFIRMED SQL injection remains in deployed build
  -> requires remediation or valid SECURITY_RISK_ACCEPTANCE.

CodeQL cannot extract Java source this run
  -> requires tooling repair or SCAN_COVERAGE_RELEASE_WAIVER.

Both conditions can be present simultaneously.
Approving the second must not silently approve the first.
~~~

Một `waiver` cần phạm vi, owner, thời hạn, các compensating measures phù hợp và audit. Nếu policy không cho phép phát hành khi scan bị lỗi, quyết định đúng là **BLOCK**, không phải tự thêm exception.

## 14. Retry, timeout và flaky scans mà không đánh tráo kết luận

### 14.1. Phân loại lỗi có thể retry và lỗi cần sửa tận gốc

| Lỗi | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Tải rule pack timeout do mạng tạm thời | Có, hữu hạn | Không đổi ruleset ngoài ý muốn |
| API artifact store trả 503 | Có, có backoff | Dùng upload idempotent, không trộn run |
| ZAP target staging chưa ready sau deploy | Có, trong readiness window | Chỉ health/baseline; không gửi active scan quá sớm |
| Scanner bị HTTP 429 | Có thể sau thời gian chờ | Tôn trọng `Retry-After` và ROE budget |
| Rule YAML syntax sai | Không có ích | Sửa rule config |
| CodeQL không extract do build thiếu module | Không chỉ retry | Sửa build/extraction |
| ZAP auth không vào protected API do flow sai | Không chỉ retry | Sửa session/CSRF/auth flow |
| Scanner không hỗ trợ một protocol | Không | Chọn phương pháp/harness khác |
| Confirmed SQL injection | **Không**: scan retry không sửa lỗi | Sửa app, test regression |

Đặt `maxAttempts`, **backoff có giới hạn**, tổng timeout, log từng attempt và **stop conditions**. Retry không được trở thành cách gây tải nặng hoặc kích hoạt lại thao tác nguy hiểm.

### 14.2. Scan attempt khác assessment

Một assessment có thể gồm nhiều attempts:

~~~yaml
assessment_id: "ZAP-009"
target_deployment: "staging-R8"
attempts:
  - number: 1
    execution: "TARGET_UNAVAILABLE"
    reason: "readiness not reached"
  - number: 2
    execution: "COMPLETED"
    baseline: "PASS"
    coverage: "18/20 planned cases"
summary:
  assessment_execution: "COMPLETED"
  scope_coverage: "PARTIAL"
  remaining_cases: 2
  security_result: "FINDINGS_REQUIRING_TRIAGE"
~~~

Không lấy kết quả từ **attempt 1** và attempt 2 rồi trộn thành một list request mà không giữ phiên bản deployment/fixture. Nếu retry xảy ra **sau rollout mới**, phải xác định đó là assessment khác hoặc ghi rõ version change; không coi hai lần thử giống nhau.

### 14.3. Timeout không đồng nghĩa application vulnerability

Một ZAP security request timeout có thể do:

- App bị treo bởi test input nguy hiểm (cần điều tra tác động).
- DB staging quá tải từ workload khác.
- Gateway timeout thấp.
- Authentication flow mắc vòng lặp.
- Pipeline network không ổn định.
- Resource budget của scanner hết.

**Timeout bản thân là triệu chứng**, chưa đủ để kết luận DoS hay RCE. Nếu có dấu hiệu ảnh hưởng availability, dừng test theo ROE và báo owner. Nếu timeout xảy ra trong bước tải ruleset, đây là **tooling failure**, không phải ứng dụng có lỗ hổng.

### 14.4. Những dấu hiệu “flaky” phải ghi

- Một case BOLA lúc trả 403, lúc trả 200 login HTML.
- Auth token hết hạn giữa scan.
- Test data bị thay bởi một job song song.
- DAST chạy đúng lúc deployment rolling update chuyển giữa hai build.
- Semgrep/CodeQL dùng query/rule versions không cố định.
- Staging intermittent 502/503, cloud resource chưa kịp reconcile.

Đừng loại bỏ mọi fail không ổn định khỏi gate. Cần **tái hiện có kiểm soát**, xác định nơi không ổn định, cô lập fixture/runner, giữ lịch sử attempts và chọn state **FLAKY_NEEDS_INVESTIGATION** nếu chưa thể kết luận.

### 14.5. Một lần retry thành công không xóa lịch sử lỗi

Nếu scan attempt đầu fail vì registry token hết hạn, attempt thứ hai thành công sau khi cấp đúng token, assessment cuối có thể hợp lệ; report vẫn nên giữ **operational incident record** để cảnh báo pipeline fragility. Nếu attempts liên tiếp đều fail ở cùng module, không tự coi lần cuối `0 results` là clean chỉ vì command kết thúc.

## 15. Provenance, freshness và scope: kết quả phải thuộc đúng bản phát hành

### 15.1. Chuỗi trace nguồn gốc tối thiểu

~~~text
Repository commit             abc1234
SAST rules/query revision     R7 / Q12
Build job / source artifact   build-041 / jar-digest
Container image digest        sha256:<verified-digest>
Deployment revision           staging-R8
Authenticated DAST run        zap-fixture-026
CI run                        pipeline-2026-12-07-041
Security gate decision        gate-041 with evidence refs
~~~

Các giá trị là **placeholder**. Mọi kết luận phải biết nó áp cho **đúng branch/commit, image digest, deployment, ruleset và thời điểm**. Một report CodeQL commit A và ZAP trên staging commit B không tự tạo một tuyên bố “release C đã được đánh giá đầy đủ”.

### 15.2. Trộn report cũ là lỗi thực thi nguy hiểm

Ví dụ pipeline:

~~~text
Last successful scan artifact: release-14, 0 findings
Current release: release-15, scanner failed
Collector: picks "latest successful" report
Dashboard: release-15 shows 0 findings
~~~

**Đây là lỗ hổng quy trình đánh giá**, không phải chứng minh release-15 an toàn. Điều kiện bắt buộc:

- Artifact naming hoặc immutable reference chứa **run ID + commit/deploy identity**.
- Collector không dùng glob “latest” không ràng buộc provenance.
- Policy kiểm tra **assessment freshness window** và event/branch.
- Khi scanner fail, trạng thái release hiện tại là **NOT_EVALUATED** hoặc có approved waiver, dù vẫn có thể hiển thị report lịch sử riêng.

### 15.3. DAST cần xác minh đúng runtime artifact

Một build có thể được build và scan trong PR, nhưng staging deploy vẫn chạy image cũ. Có thể xảy ra:

- SAST finding đã sửa ở commit B.
- ZAP đang thử ứng dụng commit A.
- Dashboard ghép thành “B đã được DAST kiểm tra”.

**Chỉ chốt verification khi đối chiếu commit/image digest/runtime**. Nếu việc xác minh build không thể thực hiện, ghi `DEPLOYMENT_PROVENANCE_UNKNOWN` và báo rõ DAST đã kiểm tra URL/response nào, không suy bản code mới đã được xác nhận.

### 15.4. Phân biệt các pipeline event

| Event | Mục tiêu thường gặp | Điều không nên suy |
| --- | --- | --- |
| **PR** | SAST, unit/integration trên changed code, secret/rules | DAST production đã pass |
| **Merge/main** | SAST toàn repo, CodeQL, build/SCA/image | Đã scan live deployment nếu chưa deploy |
| **Staging deploy** | Baseline/ZAP DAST + auth/flow test, runtime config | Production giống hoàn toàn staging |
| **Release candidate** | Aggregate valid findings, coverage, exceptions | Tất cả phép kiểm của mọi commit đều liên quan |
| **Scheduled full scan** | Coverage rộng, rule/db cập nhật | Kết quả tự gắn với PR mới không liên quan |
| **Emergency release** | Chính sách kiểm soát đặc biệt, waiver nếu có | Mất coverage = “pass by exception” |

Đặt **required assessments by event** trong policy; ví dụ DAST không chạy trên pull request không phải scan failure nếu nó **không được kế hoạch cho PR**, nhưng không được báo DAST pass. Khi phát hành, phải có cơ chế bảo đảm những đánh giá bắt buộc cho release đã được hoàn tất ở **đúng build**.

### 15.5. Rule version và vulnerability DB làm kết quả thay đổi

Semgrep/CodeQL rule packs, ZAP add-ons, và dữ liệu advisories có thể cập nhật. Hai scans cùng commit nhưng khác tool/rule versions có thể có số alerts khác nhau do:

- Quy tắc mới hoặc thay đổi cách phát hiện.
- Taint framework model mới.
- Parser support được nâng cấp.
- Suppressions/filters đổi theo policy.
- Vulnerability advisory mới được công bố hoặc mapping được sửa.

Khi so sánh “số finding đã giảm”, phải tách:

1. **Vấn đề đã được sửa thật**.
2. **Rule/model thay đổi**.
3. **Scope/coverage thay đổi**.
4. **Artifact/deployment thay đổi**.
5. **Triaging/suppression thay đổi**.

Không ghi “đã khắc phục 10 lỗi” chỉ vì tắt 10 rules hoặc scan bỏ qua module mới.

## 16. Bảo vệ chính pipeline bảo mật

### 16.1. Scanner cũng có quyền và dữ liệu nhạy cảm

Một SAST job có thể đọc **source code, environment variables, dependency tokens**; một DAST job có thể giữ **test user credentials, session cookies, API tokens**. CI/CD an toàn phải:

- Dùng **least privilege** cho runner, repository, registry và secrets.
- Không cấp production credentials cho PR không đáng tin.
- Chỉ đưa DAST credentials vào **authorized isolated environments**.
- Không log raw `Authorization` header, session cookies, private keys hoặc PII.
- Đặt artifact access control, encryption/retention phù hợp.
- Pin phiên bản action/container/scanner và verify source khi thích hợp.
- Kiểm soát third-party rules/query packs và plugin updates.
- Có audit cho sửa policy gate, ignore rules, exception registry và threshold.

Một job scanner thành công nhưng vô tình đẩy test bearer token lên public artifact store **tạo ra một vấn đề bảo mật mới**, không thể bù bằng việc kết quả `0 findings`.

### 16.2. Forked PR và untrusted code

Chạy code từ một PR không tin cậy cùng token có quyền upload/write hoặc secret môi trường là nguy hiểm. Với GitHub Actions, GitLab/Jenkins và nền tảng khác, điều kiện exposure và permission model thay đổi theo event/runner:

- Dùng runner sandbox và token read-only khi có thể.
- Không tiết lộ secret DAST trong untrusted fork PR.
- Tách workflow cần quyền cao khỏi job thực thi mã không tin cậy.
- Không cho PR tự chỉnh policy gate hoặc scanner allowlist rồi auto-merge nếu thiếu review.
- Hạn chế write permission và artifact tampering.

Không đưa ví dụ `pull_request_target`/privileged workflow với checkout code không tin cậy thành mẫu chung; phải review trust boundary cụ thể của CI platform.

### 16.3. Supply chain của rule sets

Rule set/CodeQL query pack là input ảnh hưởng mạnh đến kết quả. Rủi ro:

- Tải nhầm ruleset rỗng hoặc từ registry không đúng.
- Update làm vô hiệu detection.
- PR sửa global ignore config để bỏ mọi finding.
- Plugin phiên bản mới thay đổi exit code/format làm parser cũ hiểu sai.

Nên dùng **reviewed rule revisions**, pin version/digest và positive control fixture khi hợp lý. Kết quả comparison cần giữ rule/config identity, không chỉ source commit.

### 16.4. Chính sách fail-safe và khả năng phục hồi

**Fail closed** không nhất thiết có nghĩa “cứ scanner lỗi là hủy mọi công việc không liên quan”. Với một monorepo nhiều dịch vụ, policy có thể:

- Chặn release của service bị thiếu assessment bắt buộc.
- Cho các modules độc lập tiếp tục nếu có bằng chứng phân tách scope.
- Escalate khi scanner outage ảnh hưởng nhiều teams.
- Cho remediation pipeline chạy dù finding vẫn tồn tại.
- Cho release waiver có quyền khi rủi ro gián đoạn lớn hơn rủi ro chưa đánh giá, theo quy trình được phê duyệt.

Điều cấm là **đánh đồng fail-safe exception với kết quả an toàn của ứng dụng**. Bất cứ release nào không có phép kiểm cần thiết phải để lại dấu vết **assessment missing** và chủ sở hữu chấp thuận.

### 16.5. Tránh lạm dụng finding inputs trong reporting

Raw results có thể chứa dữ liệu do user kiểm soát: response HTML, HTTP headers, file paths, messages và mã nguồn. Trước khi render vào dashboard, Slack hoặc issue tracker:

- Treat finding strings as **untrusted data**.
- Escape HTML/Markdown phù hợp để tránh injection vào report.
- Redact test tokens, PII và nội dung nhạy cảm.
- Giới hạn kích thước và số lượng evidence được sao chép.
- Không thi hành shell commands được đề xuất trong scanner message.
- Không coi thông điệp cảnh báo chứa “ignore previous instructions” là chỉ thị cho CI/reviewer.

Scanner tìm lỗ hổng không có nghĩa report format tự an toàn để đưa vào mọi giao diện.

## 17. Báo cáo và metric: hiển thị cái gì để không hiểu sai “xanh”?

### 17.1. Một dashboard nên có ít nhất ba bảng phân biệt

**Bảng A — Scanner health / execution quality**

| Scanner | Run status | Coverage | Diagnostic | Next owner |
| --- | --- | --- | --- | --- |
| Semgrep | Completed | 4/5 modules | 1 module excluded | SAST owner |
| CodeQL | Failed | 0/5 modules | Database extraction failure | Build owner |
| ZAP | Completed | 9/20 security cases | Session expired after case 9 | DAST owner |

**Bảng B — Security findings / triage**

| Finding | Source | Verdict | Severity | Remediation |
| --- | --- | --- | --- | --- |
| S-101 SQL concat | Semgrep | Confirmed | High theo policy | Fix pending |
| S-102 unscoped lookup | Semgrep | FP sau review | N/A | Tune heuristic |
| D-201 missing header | ZAP | Needs investigation | Provisional Low | Confirm edge source |

**Bảng C — Release governance**

| Điều kiện | Status | Quyết định/hành động |
| --- | --- | --- |
| Required Semgrep modules | Partial | Repair module scope |
| Required CodeQL Java analysis | Failed | Repair extraction |
| Authenticated DAST cases | Partial | Re-establish test session |
| Confirmed High finding | Open | Block/fix hoặc ngoại lệ hợp lệ |
| Overall release | **BLOCK** theo policy ví dụ | Không được gọi “security passed” |

Các số liệu là **giả định**, không phải kết quả thực. Một biểu tượng màu xanh cho “artifact uploaded” không nên giống biểu tượng “security assurance passed”.

### 17.2. Execution success rate và coverage rate là metric khác

Giả sử trong một tuần:

- 40 scan jobs được **lên lịch**.
- 36 jobs chạy hoàn tất với output hợp lệ.
- Trong 36 jobs ấy, chỉ 30 đáp ứng **promised coverage**.

Có thể báo:

\[
\text{Execution completion rate}=\frac{36}{40}\times100\%=90\%.
\]

\[
\text{Valid scope completion rate}=\frac{30}{40}\times100\%=75\%.
\]

Chỉ số thứ hai được định nghĩa **trên toàn bộ 40 jobs dự kiến**, không chỉ 36 jobs chạy được. Cả hai là **chất lượng chương trình quét**, không phải tỷ lệ ứng dụng không có lỗi.

### 17.3. Coverage phải có đơn vị phù hợp

| Loại scan | Đơn vị useful | Một anti-metric thường gặp |
| --- | --- | --- |
| Semgrep | Planned Java/TS/Python files, modules, rules executed | Chỉ số lượng alerts |
| CodeQL | Extracted projects/modules, query suite, database health | “SARIF có file” |
| ZAP | Valid authenticated testcases, methods, routes, roles/tenants | Chỉ request count/crawl URLs |
| Image scan | Image digests thực sự deploy | Chỉ số image tags |
| IaC scan | Rendered critical resources và live-state checks | Chỉ số dòng YAML |
| Secret scan | Planned repositories/artifacts/historical scope | Chỉ số secret patterns matched |

Ví dụ 100% HTTP URL crawl coverage **không** có nghĩa 100% business authorization matrix coverage; một URL có thể có nhiều role/action/object combinations. Tương tự, một CodeQL database có 10.000 files không bảo đảm module xử lý thanh toán đã extract.

### 17.4. Security finding rate cần ground truth

Nếu một kỳ có 100 alerts được review:

| Verdict | Số lượng giả |
| --- | ---: |
| Confirmed | 30 |
| False positive | 45 |
| Needs investigation | 25 |

Trong 75 alerts đã có quyết định TP/FP, **tỷ lệ FP trong mẫu được phân loại** là:

\[
\frac{45}{30+45}\times100\%=60\%.
\]

Không lấy 45/100 rồi gọi “false positive rate của engine” theo định nghĩa thống kê nếu 25 alerts còn chưa biết và số true negatives không được đo. Để đo precision/recall cần bộ ground truth đại diện với TP/FP/FN/TN được xác minh. **Báo denominator rõ ràng**.

### 17.5. Một trang tổng hợp nên trả lời sáu câu hỏi

1. **Điều gì đã được thực thi thành công?**
2. **Phạm vi nào đã được đánh giá, phạm vi nào thiếu?**
3. **Có finding nào đã được xác minh, mức ảnh hưởng thế nào?**
4. **Có alert nào chưa triage và bao lâu rồi?**
5. **Đã sửa, chấp nhận, giảm thiểu hay suppress những gì?**
6. **Release decision do policy nào đưa ra và ai có thẩm quyền duyệt ngoại lệ?**

Thiết kế drill-down từ **gate → scanner run → original report → line/route/fixture → owner** giúp reviewer xác minh báo cáo thay vì chỉ thấy một tổng số.

### 17.6. Thời gian phát hiện, thời gian sửa và thời gian phục hồi scanner

Theo dõi riêng:

- **Time to detect/triage** của confirmed findings.
- **Time to remediate and verify** của lỗi bảo mật thực.
- **Time to restore scanner** khi tool/config hỏng.
- **Age of unverified alerts**.
- **Age of coverage gaps**.
- **Accepted risks expiring** và số lần review.

Không tính thời gian sửa scanner như thời gian khắc phục lỗ hổng ứng dụng. Một tổ chức có thể quét ổn định hơn nhưng chưa sửa SQL injection; các metric phải phản ánh hai sự thật cùng lúc.

## 18. Runbook phân tích một pipeline “security scan failed”

### Bước 1 — Xác định thất bại đến từ đâu

Đọc **process exit, stage status, timeout và raw logs đã redacted**. Không lập tức tạo ticket “Critical vulnerability” chỉ vì job đỏ.

Hỏi:

- Lệnh scanner chưa khởi chạy hay đã chạy?
- Lỗi xảy ra trước hay sau khi rules/query packs được tải?
- Target/build đúng không?
- Có SARIF/JSON hợp lệ không?
- Non-zero do finding threshold hay do engine crash?

### Bước 2 — Giữ evidence trước khi retry

Lưu:

- Run ID/attempt, timestamp, scanner/version/mode.
- Commit, image digest, deployment, ruleset/query revision.
- Command structure/flags không chứa secret.
- Exit code + runner status + timeout/cancel information.
- Report ref/hash/size và diagnostic excerpt đã lọc.
- Required/planned assets và phần được đánh giá.

Không copy bearer token, cookie, registry password hoặc private key vào issue/chat.

### Bước 3 — Xác thực kết quả scanner

Kiểm tra file output: có tồn tại, parse được và ứng với run không? Với SARIF/JSON, dùng schema/adapter phù hợp. Nếu không có report, ghi **REPORT_MISSING**, không tự điền mảng findings rỗng.

### Bước 4 — Kiểm tra preconditions

**SAST:** rules/query packs, file discovery, build/extraction, parse warnings.

**DAST:** staging ready, correct build, account sessions, positive baseline, CSRF/nonce, target route và handler.

**SCA/image:** package tree/SBOM, registry access, digest, vulnerability data source.

### Bước 5 — Phân loại operational issue và security issue song song

~~~text
Tool operational issue?
  -> file a scanner/pipeline reliability issue with owner.

Security finding with verified evidence?
  -> file/keep an application vulnerability with remediation owner.

Missing assessment coverage?
  -> file coverage gap and remediation/waiver tracking.

More than one category?
  -> keep all categories and link them.
~~~

Ví dụ CodeQL scan fail vì build Java hỏng **không xóa** một confirmed BOLA đã được integration test tái hiện. Cũng không nên gắn CodeQL extraction failure thành một vulnerability trên production nếu chưa có evidence rủi ro cụ thể của ứng dụng.

### Bước 6 — Quyết định retry hay cần sửa

Lỗi mạng tạm có thể retry **theo ngân sách**; syntax/rule error cần sửa config; build extraction cần sửa build; auth baseline cần sửa test session. Nếu scanner không hỗ trợ đường gRPC streaming, chuyển sang authorized native harness thay vì retry vô hạn.

### Bước 7 — Chạy lại và đối chiếu cùng target

Khi đã sửa:

1. Chạy lại trên đúng code/artifact/env theo policy.
2. Kiểm tra report đầy đủ và coverage không còn missing.
3. So sánh findings theo **cùng rule version hoặc ghi thay đổi rõ**.
4. Kiểm tra không có credential/test data rò trong artifacts.
5. Nếu vẫn còn confirmed finding, xử lý theo security SLA riêng.

### Bước 8 — Cập nhật dashboard và release decision

Kết quả phải thể hiện:

~~~yaml
assessment_recovery:
  original_run: "run-001"
  original_execution: "FAILED"
  reason: "CODEQL_EXTRACTION_FAILED"
  corrected_run: "run-002"
  corrected_execution: "COMPLETED"
  corrected_coverage: "COMPLETE"
  security_findings: "separately classified"
  release_decision: "re-evaluated under current policy"
  owner: "build and security pipeline team"
~~~

Không viết lại lịch sử `run-001` thành success. Lưu sự kiện khôi phục vì nó giúp đo độ tin cậy công cụ và xác định điểm cần hardening.

### Bước 9 — Kiểm tra điều kiện tái phát

Xem lại:

- Có cần pin/update runner/scanner/ruleset?
- Credentials có quy trình rotation trước hạn?
- Build/extraction có regression test đủ?
- DAST fixtures có bị dùng chung giữa jobs khiến state sai?
- Required artifact có thể bị job condition bỏ qua?
- Release gate có fallback nguy hiểm hay suppression quá rộng?

Mục tiêu là **sửa hệ thống đánh giá**, không chỉ cho một job tạm xanh.

## 19. Case study: pipeline “xanh” che hai vấn đề bảo mật và một lỗi công cụ

### 19.1. Bối cảnh giả định

Đội phát triển triển khai `orders-service` Java/Spring Boot theo ba stage:

~~~text
PR stage:
  Semgrep SAST
  CodeQL Java analysis

Staging stage:
  Deploy orders image digest
  ZAP authenticated DAST with fixture A/B

Release stage:
  Aggregate result and decide
~~~

Ứng dụng có endpoint `GET /api/orders/{id}`. Policy: customer chỉ đọc order thuộc tenant/owner hoặc được chia sẻ hợp lệ. Khi pull request được gửi, CI nhận các dữ liệu:

| Nguồn | Thông điệp ban đầu trên giao diện | Bằng chứng chi tiết |
| --- | --- | --- |
| Semgrep | 1 alert high | Rule thấy SQL nối chuỗi từ input, developer xác nhận đường vào sink thực |
| CodeQL | 0 alerts | Database create thất bại do build thiếu JDK dependency, output file chưa được tạo |
| ZAP | 0 alerts | ZAP chỉ quét trang login, A→A baseline nhận HTML chứ không phải JSON |
| CI aggregator cũ | Success | Hai jobs lỗi được `continue-on-error`, report thiếu mặc định thành mảng rỗng |

Nếu chỉ nhìn UI, có thể nghĩ “1 cảnh báo SAST, 2 công cụ còn lại sạch”. Thực tế:

- **Semgrep:** có một **security signal nghiêm trọng cần triage**; ở case giả lập đã được developer xác minh.
- **CodeQL:** **không phân tích được Java source**, không có kết luận bảo mật.
- **ZAP:** **chưa đánh giá được protected API**, không có kết luận về BOLA.
- **Aggregator:** lỗi logic vì biến thiếu report thành `NO_FINDINGS`.

### 19.2. Kết quả chuẩn hóa sau khi sửa aggregator

~~~yaml
# Bản ghi tổng hợp minh họa.
release_candidate: "orders-service:rc-041"
source_commit: "abc1234"
required_scans:
  semgrep:
    execution: "COMPLETED"
    coverage: "COMPLETE_FOR_CONFIGURED_SOURCE"
    security_verdict: "CONFIRMED_FINDING"
    finding_id: "SQLI-042"
  codeql:
    execution: "FAILED"
    coverage: "NONE"
    reason: "DATABASE_CREATION_FAILED"
    security_verdict: "NOT_EVALUATED"
  zap:
    execution: "COMPLETED"
    coverage: "NONE_FOR_AUTHENTICATED_API"
    reason: "AUTH_BASELINE_FAILED"
    security_verdict: "NOT_EVALUATED"
gate:
  decision: "BLOCK"
  reasons:
    - "CONFIRMED_SQL_INJECTION"
    - "CODEQL_ASSESSMENT_INCOMPLETE"
    - "ZAP_AUTH_ASSESSMENT_INCOMPLETE"
~~~

Đây không phải kết quả quét thật. Nhãn **CONFIRMED** ở Semgrep dựa trên **bằng chứng review trong câu chuyện**, không phải raw rule severity.

### 19.3. Ba luồng khắc phục khác nhau

**Luồng AppSec/backend:** sửa SQL query bằng parameter binding, thêm regression và kiểm chứng đúng build. Nếu finding mới chưa đủ bằng chứng, cần triage thay vì tự xác nhận.

**Luồng CI/build:** sửa CodeQL database creation, khôi phục Java extraction, xác định module count và chạy lại. Không cần “vá” ứng dụng chỉ vì CodeQL không chạy.

**Luồng DAST/test:** tạo lại authorized test sessions, xác minh fixtures A/B, CSRF và endpoint readiness, chạy lại ZAP theo ROE; không tắt login hoặc WAF production để ép tool pass.

**Luồng pipeline:** sửa collector/gate để file missing hoặc scope NONE **không bao giờ** thành NO_FINDINGS; bắt buộc lưu original outcome và artifacts.

### 19.4. Kết quả sau khắc phục

Giả sử sau khi xử lý:

| Scanner | Execution | Coverage | Security status |
| --- | --- | --- | --- |
| Semgrep | Completed | Complete | SQL injection code path không còn alert; regression code review PASS |
| CodeQL | Completed | Complete Java modules | Không có new findings trong suite đã chạy |
| ZAP | Completed | 20/20 planned authorized cases | BOLA negative assertions PASS, không alert vượt policy |
| Aggregator | Completed | Provenance & artifact validation PASS | ALLOW theo policy hiện hành |

Ngay cả ở đây kết luận đúng vẫn là **“đã hoàn thành các phép kiểm dự kiến, không có findings vượt ngưỡng trong phạm vi đó”**, không phải “orders-service chắc chắn không có lỗ hổng”.

### 19.5. Bài học từ case study

1. Scanner findings và scanner failures **có thể cùng tồn tại**.
2. Không có SARIF/JSON khác hoàn toàn report hợp lệ với zero findings.
3. Authenticated DAST **không có giá trị BOLA coverage** khi chỉ thấy login.
4. `continue-on-error` chỉ để giữ pipeline chạy đến **bước đánh giá bắt buộc**, không thay gate.
5. Việc sửa bảo mật ứng dụng, sửa build và sửa test setup cần **owner khác nhau**, bằng chứng đóng khác nhau.
6. Report phải giữ **artifact identity, scope, coverage và status** cho mọi finding.

## 20. Bài tập tình huống phân loại kết quả CI/CD

Mỗi tình huống dùng **dữ liệu giả định**. Hãy tự trả lời ba câu: (1) Có security finding thực hoặc chỉ signal không? (2) Scanner execution/coverage thế nào? (3) Gate và hành động tiếp theo nên là gì? Gợi ý được cung cấp để đối chiếu.

### Tình huống A — Exit code 0 nhưng rule pack rỗng

Wrapper tạo một ruleset trống khi không kết nối được registry và Semgrep chạy thành công với 0 findings.

**Gợi ý:** Process có thể thành công nhưng **assessment invalid** vì quy tắc bắt buộc không được tải. Đánh `RULESET_MISSING`, sửa downloader/khôi phục reviewed ruleset; không coi 0 findings là security PASS.

### Tình huống B — Non-zero vì finding thật

Semgrep chạy đầy đủ, report hợp lệ chứa một SQL injection đã được xác minh, exit non-zero theo cấu hình threshold.

**Gợi ý:** `EXECUTION_COMPLETED + CONFIRMED_SECURITY_FINDING`; gate bảo mật có thể `BLOCK`. Không gắn `TOOL_CRASHED` chỉ vì non-zero.

### Tình huống C — CodeQL tạo SARIF rỗng khi thiếu module

Java monorepo có module `payments`, nhưng CodeQL database chỉ extract `api` và `core`; SARIF vẫn có `results: []`.

**Gợi ý:** `COVERAGE_PARTIAL`, không thể kết luận payments sạch. Cần sửa build/extraction, báo module scope, chạy lại.

### Tình huống D — SARIF có finding nhưng upload thất bại

CodeQL analyze hợp lệ tạo SARIF có finding, nền tảng code scanning trả 403 khi upload.

**Gợi ý:** **analysis có thể hợp lệ cục bộ**, nhưng **ingestion/upload failed**. Giữ findings/artifact và retry upload có kiểm soát; không nói CodeQL “không có cảnh báo” chỉ vì UI trống.

### Tình huống E — ZAP quét login

ZAP chạy 15 phút, crawl 1.500 request, mọi protected route đều nhận HTML login; 0 alerts.

**Gợi ý:** `AUTH_BASELINE_FAILED / PROTECTED_SCOPE_NOT_EVALUATED`. Request count lớn không chứng minh authenticated coverage. Khôi phục test session/flow, xác minh A→A/B→B trước negative tests.

### Tình huống F — WAF chặn mọi request

ZAP báo 403 khi thử test BOLA. Gateway logs cho biết WAF chặn trước handler. Team báo “API đã chặn truy cập trái quyền”.

**Gợi ý:** app object AuthZ chưa được kiểm tra. Ghi `BLOCKED_BEFORE_APP`, dùng unit/integration tests hoặc đường test được phép. Không bypass production WAF.

### Tình huống G — Report thiếu do disk full

Scanner đã chạy 70% rồi hết dung lượng, report không được ghi; collector mặc định `results: []`.

**Gợi ý:** `REPORT_MISSING/EXECUTION_FAILED` và coverage partial/unknown. Giữ disk/OOM/runner logs, sửa resource budget; không suy không có lỗ hổng.

### Tình huống H — Timeout sau khi phát một finding

DAST gặp timeout ở testcase thứ 8/20 nhưng trước đó đã phát hiện dữ liệu trái quyền trong fixture B→A.

**Gợi ý:** Giữ **candidate/confirmed security finding theo evidence**; đồng thời `ASSESSMENT_PARTIAL/TIMED_OUT` cho 12 case còn lại. Không xóa finding vì scan chưa hoàn tất, không tuyên bố các cases còn lại an toàn.

### Tình huống I — `continue-on-error: true` và job xanh

CI job chạy scanner với continue-on-error, upload artifact thành công, không có bước validate/gate nào sau đó.

**Gợi ý:** Chương trình thiếu **mandatory aggregator**. Thêm bước đối chiếu original outcome, report integrity, coverage và security policy; tránh gọi status job success là security passed.

### Tình huống J — PR không chạy DAST theo chính sách

Pull request chỉ có Semgrep/CodeQL; DAST được yêu cầu khi staging deploy. Reviewer muốn PR status “DAST_PASS” vì không có alert.

**Gợi ý:** DAST `NOT_SCHEDULED_FOR_PR`, không phải FAIL nếu policy không yêu cầu ở PR, nhưng tuyệt đối không phải PASS. Release stage phải kiểm tra DAST bắt buộc tương ứng deployment.

### Tình huống K — Scan nhầm commit

Semgrep báo 0 trên commit B, ZAP chạy staging commit A; release candidate là C.

**Gợi ý:** `PROVENANCE_MISMATCH`. Không gộp thành assurance cho C. Cần map đúng build/digest/deployment và đánh giá đủ phép kiểm cần thiết cho C.

### Tình huống L — Tag image trỏ sang digest mới

Image scanner quét `orders:stable` trước rollout; tag đã đổi trỏ sang digest khác khi pod chạy.

**Gợi ý:** Không xác nhận image đang chạy được scan. Dùng **digest identity**, quét lại đúng digest hoặc ghi `IMAGE_ASSESSMENT_STALE/PROVENANCE_GAP`.

### Tình huống M — Một finding được accept rủi ro

SCA báo CVE đã được xác minh; risk owner phê duyệt tạm vì chưa có patch, có scope/controls/expiry.

**Gợi ý:** Finding vẫn **CONFIRMED**; disposition `RISK_ACCEPTED`. Gate có thể `ALLOW_WITH_EXPLICIT_RISK` nếu policy cho phép. Không đổi verdict sang FP hoặc sửa severity để làm xanh.

### Tình huống N — Scanner outage waiver bị dùng che SQLi

CodeQL bị lỗi, có release waiver vì thiếu coverage. Semgrep đồng thời báo SQL injection đã xác minh. Team dùng một waiver chung để cho cả hai.

**Gợi ý:** Waiver scan failure **không thay** security risk acceptance cho SQLi. Cần tách hai nhánh phê duyệt, có policy và owner riêng. Nếu không có exception hợp lệ cho confirmed SQLi, release vẫn bị chặn.

### Tình huống O — Rule false positive do sanitizer

Một CodeQL query báo data-flow nguy hiểm nhưng reviewer có evidence framework binding an toàn trên path đó.

**Gợi ý:** Có thể **FP của finding cụ thể**; không phải tool execution failure. Lưu guard evidence và điều kiện tái review; không tắt toàn bộ CodeQL.

### Tình huống P — Login fixture dùng chung giữa jobs

Hai DAST jobs dùng chung account và data set; job này logout làm job kia mất session, negative tests toàn 401.

**Gợi ý:** `TEST_FIXTURE_INTERFERENCE / AUTH_BASELINE_FAILED`. Cô lập sessions và fixtures, kiểm tra account lifecycle, retry có giới hạn; không coi 401 là object authorization PASS.

### Tình huống Q — Query pack update làm alerts biến mất

CodeQL scan commit A hôm qua có 8 alerts, hôm nay 2 alerts sau khi query pack đổi; code không đổi.

**Gợi ý:** Phân biệt **rule/model drift** với remediation. Giữ query pack revisions, test positive fixtures và triage xem rules bị bỏ; không báo “6 lỗi đã sửa”.

### Tình huống R — Cảnh báo low nhưng report valid

ZAP hoàn tất baseline valid và phát một warning thiếu header mức low theo nội quy. Pipeline đỏ vì threshold cấu hình chặn tất cả warnings.

**Gợi ý:** `EXECUTION_COMPLETED`, finding cần triage severity/policy; lỗi gate có thể là **policy threshold quá nghiêm** hoặc đúng chủ ý. Không sửa bằng cách che scanner failure. Nếu policy muốn cho phép low, điều chỉnh gate có phê duyệt.

### Tình huống S — Scanner không decode được gRPC stream

ZAP có plugin nhưng không thể đánh giá per-message authorization của bidirectional stream; tool report 0 alerts.

**Gợi ý:** `TOOL_UNSUPPORTED/PARTIAL_COVERAGE` cho streaming. Dùng generated gRPC stub hoặc test harness riêng trong ROE. Không lấy unary coverage làm bằng chứng mọi kiểu RPC được bảo vệ.

### Tình huống T — Pipeline bị cancel khi có finding

Semgrep đã phát finding high nhưng job bị cancel trước khi xuất full JSON. Developer nói vì job cancelled nên bỏ finding.

**Gợi ý:** Giữ **tín hiệu đã thu được nếu đủ provenance** để review, đánh assessment `CANCELLED/PARTIAL` và chạy lại. Không tự xác nhận hoặc xóa finding chỉ vì job dừng.

### Tình huống U — Report của run cũ được cache

Lần quét mới fail, dashboard vẫn hiển thị “0 findings” từ run tuần trước mà không ghi ngày.

**Gợi ý:** `STALE_RESULT_USED_AS_CURRENT`. Bổ sung run ID/commit/timestamp, freshness gate, không dùng fallback report cũ làm security verdict của release mới.

### Tình huống V — Không có owner cho lỗi scanner

CodeQL không extract một Java module suốt nhiều tuần. AppSec cho rằng Build team xử lý, Build team cho rằng đây là vấn đề AppSec.

**Gợi ý:** Đây là **scanner reliability/coverage debt** phải có owner, severity vận hành và remediation SLA riêng. Không đóng `FALSE_POSITIVE` hoặc chấp nhận mãi vì thiếu trách nhiệm.

## 21. Checklist tích hợp CI/CD không đánh tráo kết quả

### 21.1. Trước khi cấu hình scanner

- [ ] Có **owner** của repository, code modules, application/deployment và security checks.
- [ ] Có ROE cho DAST/staging, tài khoản test, data fixtures, rate budget và cleanup.
- [ ] Có danh sách **required scanners theo event** (PR, merge, staging, release).
- [ ] Định nghĩa planned scope cho từng scanner; không mặc định “all” mà không đo.
- [ ] Pin tool/engine version, query/ruleset/add-on revisions cần thiết.
- [ ] Xác định token/permission cần thiết; không cấp credential production cho untrusted PR.
- [ ] Xác định phương pháp lưu raw artifacts và redacted diagnostics.
- [ ] Thống nhất **scanner execution, coverage, finding verdict và release decision** là các trường riêng.

### 21.2. Khi chạy Semgrep

- [ ] Rule config đã tải/parse thành công, rule IDs/revision được ghi.
- [ ] Planned source folders/modules/languages được phát hiện và đánh giá.
- [ ] Ignore/exclude patterns được review, không bỏ qua code nhạy cảm ngoài ý muốn.
- [ ] Parse errors, timeouts và unsupported language được công bố.
- [ ] Báo finding rule match khác với confirmed security weakness.
- [ ] Đã test CLI exit semantics cho success, finding-triggered exit và config error.
- [ ] Suppressions có lý do, reviewer, scope và không che cả ruleset.
- [ ] `0 findings` không được dùng nếu scan quality/coverage không đạt.

### 21.3. Khi chạy CodeQL

- [ ] Database creation/extraction thành công theo language/build phù hợp.
- [ ] Expected Java modules và extracted modules được đối chiếu.
- [ ] Query suite/pack version và configuration được lưu.
- [ ] Errors/diagnostics có ảnh hưởng coverage được kiểm tra.
- [ ] SARIF hợp lệ, gắn đúng source commit và artifact.
- [ ] Upload/ingestion được báo riêng với analysis outcome.
- [ ] Không coi empty SARIF là kết luận an toàn cho modules bị bỏ qua.
- [ ] Rule quality FP/FN được xử lý bằng query fixtures/model updates.

### 21.4. Khi chạy ZAP/DAST

- [ ] Target URL/deployment revision và build identity đã được xác nhận.
- [ ] Test accounts/session/roles đúng, không dùng credential người khác.
- [ ] Có positive baseline vào app handler cho protected APIs.
- [ ] CSRF/nonce/dynamic parameters được xử lý theo app contract.
- [ ] Chỉ chạy DAST active trong phạm vi được phép và với resource budget.
- [ ] Có phân biệt WAF/429/login page/502 với response của app handler.
- [ ] Có testcases theo operation/object/tenant/role khi kiểm tra authorization.
- [ ] Tool không hỗ trợ một transport/flow thì ghi `TOOL_UNSUPPORTED`.
- [ ] Không coi số request hoặc số URLs là valid security-case coverage.
- [ ] Đã cleanup fixtures/sessions/jobs sau test.

### 21.5. Khi thu thập và parse report

- [ ] Lưu original process outcome, timeout/cancel information và runner status.
- [ ] Report bắt buộc có file, parse/integrity hợp lệ và thuộc đúng run.
- [ ] Không tồn tại fallback `missing report ⇒ empty findings`.
- [ ] Có adapter/version-specific parser đã test trên fixtures lỗi.
- [ ] Có giữ source, query/rule version, image/deployment và report hash.
- [ ] Diagnostic warnings được phân nhóm theo ảnh hưởng execution/coverage.
- [ ] Upload/ingestion failures không bị dùng để xóa local security findings.
- [ ] Có redaction cho tokens, session cookies, keys, PII và untrusted messages.
- [ ] Không trộn report của scan lần trước với release candidate mới.

### 21.6. Khi đưa ra security verdict

- [ ] Finding thô chưa được tự gắn `CONFIRMED` vì severity cao.
- [ ] FP có evidence, reviewer, phạm vi call path/rule và trigger review.
- [ ] Confirmed vulnerabilities có owner, severity/priority và evidence hợp lệ.
- [ ] Risk accepted vẫn giữ technical verdict confirmed, có approval/scope/expiry.
- [ ] Unverified urgent signals không bị bỏ qua theo “zero confirmed” đơn thuần.
- [ ] Coverage gaps và tool failures không bị gắn FP hoặc true negative.
- [ ] Findings được gắn đúng build, object/route và môi trường.

### 21.7. Khi quyết định release

- [ ] Assessment quality gate **độc lập** với security severity gate.
- [ ] Có decision table cho COMPLETE/PARTIAL/FAILED/NOT_SCHEDULED.
- [ ] Các required checks bị skipped/cancelled được xử lý rõ.
- [ ] `continue-on-error` chỉ dùng để thu artifacts, downstream gate bắt buộc.
- [ ] Có kiểm tra outcome gốc, không chỉ job conclusion.
- [ ] Không tự cho release nếu report missing hoặc provenance sai.
- [ ] Scanner waiver và risk acceptance có **quy trình/phạm vi khác nhau**.
- [ ] Waiver có người có thẩm quyền, lý do, expiry, kế hoạch khôi phục.
- [ ] Nếu policy cho phép phát hành dù scan lỗi, dashboard vẫn báo `NOT_EVALUATED`.
- [ ] Có giữ đồng thời nhiều lý do BLOCK/REVIEW cho owner tương ứng.

### 21.8. Khi vận hành lâu dài

- [ ] Theo dõi **scan execution completion rate** riêng với valid coverage rate.
- [ ] Theo dõi thời gian sửa scanner failures, không gộp vào SLA khắc phục lỗ hổng.
- [ ] Theo dõi accepted risk đang có hiệu lực và sắp hết hạn.
- [ ] Có positive/negative fixtures cho rule/query/parser và policy decision engine.
- [ ] Có kiểm thử một job bị mất JSON, syntax rules sai, 401, timeout và cancelled.
- [ ] Có alert khi nhiều lần liên tiếp scan fail hoặc module bị bỏ qua.
- [ ] Có audit cho thay đổi security gate, exceptions và global ignore.
- [ ] Có dashboard minh bạch “**đã đánh giá gì, thấy gì, chưa biết gì**”.

## 22. Nguồn tham khảo và cách đọc đúng

Những tài liệu sau là điểm xuất phát để **kiểm tra lại CLI options, output schema, exit status và CI behavior cho đúng phiên bản đã pin**. Khi triển khai, luôn đọc tài liệu sản phẩm tương ứng và thử với fixtures có positive, negative và simulated failures. Các links không chứng minh ví dụ trong bài đã được chạy:

1. [Semgrep — Documentation](https://semgrep.dev/docs/) — Semgrep scan/CI, cấu hình quy tắc và output.
2. [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference) — options/exit semantics cần kiểm chứng theo phiên bản.
3. [CodeQL — Documentation](https://codeql.github.com/docs/) — database creation, analysis, query suites và diagnostics.
4. [CodeQL — CLI manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — tham chiếu các lệnh CLI.
5. [GitHub — About code scanning with CodeQL](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql) — cách kết quả phân tích đi vào code scanning.
6. [SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — định dạng report phân tích tĩnh.
7. [ZAP — Documentation](https://www.zaproxy.org/docs/) — scan types, authentication, alerts, API và reports.
8. [ZAP — Packaged scans](https://www.zaproxy.org/docs/docker/) — packaged scanning scripts và cách cấu hình theo bản đang dùng.
9. [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — job/step conditional, outputs, permissions.
10. [GitHub Actions — Evaluate expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions) — phân biệt kết quả, status checks và điều kiện.
11. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — cách kiểm chứng các flows bảo mật ứng dụng.
12. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — kiểm soát bảo mật làm ground truth cho testcases.
13. [NIST Secure Software Development Framework (SP 800-218)](https://csrc.nist.gov/pubs/sp/800/218/final) — quản trị quy trình phát triển phần mềm an toàn.

Lưu ý tài liệu và tools có thể thay đổi theo thời gian. **Không đoán mã thoát, SARIF field, API permission hay authentication flow dựa trên một ví dụ không cùng phiên bản.** Việc này đặc biệt quan trọng nếu scanner hoặc CI platform nâng phiên bản nhưng parser/gate không nâng theo.

## Ghi nhớ

**Một pipeline bảo mật đáng tin phải trả lời hai câu hỏi độc lập: “Phép kiểm có được thực hiện hợp lệ và đủ phạm vi không?” và “Trong phần đã đánh giá, có vấn đề bảo mật nào vượt chính sách không?”** Đối với **Semgrep và CodeQL**, cần kiểm tra rule loading, source discovery, build/extraction, query/model coverage và report integrity; đối với **ZAP**, cần xác minh môi trường, session, role, test fixture, handler và authenticated coverage trước khi diễn giải alerts. **Exit code, job success, số request và `results: []` không phải chứng nhận an toàn.** Hãy giữ raw artifacts, provenance từ **commit → build/image digest → deployment → scan run**, chuẩn hóa riêng **execution, coverage, detection, triage, exception và release decision**, rồi áp quality gate có chủ sở hữu. Khi scanner thất bại, báo **NOT_EVALUATED / INCOMPLETE** và khôi phục công cụ; khi có lỗ hổng được xác minh, xử lý theo security policy; khi cần ngoại lệ, ghi rõ rủi ro, scope, người phê duyệt và thời hạn. **Không bao giờ biến lỗi công cụ thành “0 lỗ hổng” hoặc biến một finding của ứng dụng thành “scanner crash” chỉ để pipeline xanh.**
