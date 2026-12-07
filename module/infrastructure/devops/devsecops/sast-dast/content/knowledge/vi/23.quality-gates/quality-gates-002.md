# Áp dụng chính sách cho lỗi mới và kế hoạch giảm lỗi tồn đọng

Một nhóm đưa Semgrep vào pull request (PR) và phát hiện 180 cảnh báo từ mã nguồn cũ. Nếu cấu hình cổng chất lượng (**quality gate**) là “có bất kỳ cảnh báo nào thì chặn”, mọi PR có thể bị khóa dù chỉ sửa tài liệu. Nếu chuyển sang “không chặn cảnh báo nào” để tiếp tục giao hàng, một lỗi SQL injection mới có thể vào nhánh chính mà không ai nhận trách nhiệm. Cả hai cực đoan đều khiến SAST/DAST mất giá trị.

Cách giải quyết là **tách chính sách ngăn lỗi mới khỏi kế hoạch giảm lỗi tồn đọng**, nhưng dùng chung dữ liệu finding, phân loại mức rủi ro, quy trình xác minh và hệ thống theo dõi. Một PR có thể được đánh giá theo câu hỏi **“thay đổi này có đưa thêm rủi ro trái chính sách không?”**; đồng thời toàn bộ sản phẩm vẫn được quản trị theo câu hỏi **“những rủi ro đã biết sẽ được khắc phục vào lúc nào, do ai và có đang giảm không?”**

Bài thuộc chương **Cổng chất lượng**, module **DEVSECOPS_SAST_DAST**. Nó liên kết **SAST bằng Semgrep/CodeQL** với **DAST bằng OWASP ZAP**, quá trình đọc và xác minh finding, xử lý false positive, quản trị ngoại lệ và đưa security gates vào CI/CD.

**Sau bài học, bạn có thể:**

- Phân biệt **lỗi mới thực sự do thay đổi đưa vào**, **finding mới được scanner phát hiện**, **lỗi tồn đọng** và **lỗi xuất hiện lại sau sửa**.
- Thiết kế baseline có thể tái hiện theo commit, scanner/rule version, phạm vi, vai trò và môi trường.
- Xây dựng **chính sách kiểm tra chất lượng** theo severity, confidence, exploitability, trạng thái xác minh và mức tác động nghiệp vụ.
- Ngăn **nợ bảo mật mới** mà không tự động chặn mọi thay đổi vì finding cũ, đồng thời không bỏ qua lỗ hổng nghiêm trọng đã tồn tại.
- Lập backlog có owner, hạn khắc phục, chứng cứ và trạng thái; theo dõi **giảm nợ (burndown)** bằng kế hoạch theo đợt và ngân sách rủi ro.
- Định nghĩa quy trình **waiver/risk acceptance** có người phê duyệt, biện pháp bù và ngày hết hạn; phân biệt với false positive.
- Triển khai gate gồm **scan integrity**, **finding policy** và **publication safety** trong CI/CD, không coi lỗi scanner là “0 findings”.
- Xác minh một finding đã sửa bằng kiểm thử hồi quy SAST/DAST trên artifact mới và giám sát số liệu không bị thao túng bởi thay đổi rule/coverage.

> **Nguyên tắc an toàn:** Chỉ quét mã nguồn, dịch vụ và môi trường được phép. Với ZAP, smoke/passive scan có thể thực hiện trên staging được cấp quyền; active scan có khả năng tạo tác dụng phụ và cần phê duyệt riêng, staging cô lập, tài khoản giả, giới hạn tải và reset fixture. Không công khai raw SARIF, HTTP History, cookies hoặc bearer tokens trong PR comments và dashboards.

## 1. Quality gate là quyết định chính sách, không phải nút “scanner xanh/đỏ”

Một **quality gate** là cơ chế đưa ra quyết định **cho phép, chặn hoặc yêu cầu người có thẩm quyền xét duyệt** tại một điểm trong vòng đời phát triển. Ví dụ: trước merge PR, trước triển khai staging, trước promote production hoặc khi rà soát rủi ro mỗi tuần.

Gate thường nhận nhiều nguồn dữ liệu:

```mermaid
flowchart LR
    A["Semgrep / CodeQL SAST"] --> F["Normalize findings + provenance"]
    B["ZAP / API / browser DAST"] --> F
    C["Unit / integration / policy tests"] --> F
    D["Baseline + waivers + backlog"] --> G["Risk policy"]
    E["Scope / scanner health / artifacts"] --> H["Integrity policy"]
    F --> G
    G --> I{"Quality gate"}
    H --> I
    I -->|PASS| J["Tiếp tục theo quy trình"]
    I -->|BLOCK| K["Sửa / quét lại"]
    I -->|REVIEW| L["Owner phê duyệt có thời hạn"]
```

**Gate không chỉ xét severity.** Một pipeline có thể không có cảnh báo vì CodeQL chưa extract được module Java hoặc ZAP đang nhận toàn `401` do token hết hạn. Do đó, trước khi xét findings phải kiểm tra **tool đã chạy đúng, target/scope đúng và báo cáo đủ tin cậy**.

### Ba lớp kiểm soát nên tách biệt

| Lớp | Câu hỏi | Ví dụ quyết định |
|---|---|---|
| **Integrity gate** | Quét có thực sự hoàn thành phạm vi bắt buộc? | Block nếu thiếu module, parse report lỗi, ZAP mất auth |
| **Security finding gate** | Có lỗi mới, tái phát hoặc nợ cũ quá hạn trái chính sách? | Block PR nếu có SQLi mới đã xác minh; escalate critical tồn đọng |
| **Publication gate** | Có được phép chia sẻ bằng chứng/report này? | Block upload raw HAR chứa token; xuất summary đã sanitize |

Khi một lớp FAIL, không được dùng kết quả của lớp còn lại để che đi. Một lượt full SAST không đủ module **không tạo ra căn cứ** để tuyên bố nhánh mới an toàn, dù báo cáo hiện có không chứa findings.

## 2. Hai dòng công việc: chống thêm nợ mới và giảm nợ cũ

Giả sử một dịch vụ `orders-api` có 64 findings đã được ghi nhận trước khi áp dụng gate. PR mới đưa vào thêm một điểm nối SQL từ request vào truy vấn không tham số hóa.

**Dòng A — Chính sách lỗi mới:** PR phải sửa lỗi SQLi mới trước merge, hoặc có quyết định ngoại lệ nghiêm ngặt nếu chính sách tổ chức cho phép. Gate không bị vô hiệu vì đang có 64 findings cũ.

**Dòng B — Kế hoạch giảm lỗi tồn đọng:** 64 findings cũ có owner, mức rủi ro, phạm vi ảnh hưởng, hạn xử lý và lịch xác minh. Một phần có thể là false positive, một phần cần sửa, một phần có rủi ro được chấp nhận có hạn. Việc cho PR hợp lệ tiếp tục không có nghĩa bỏ 64 findings ấy.

### So sánh mục tiêu

| Nội dung | Gate lỗi mới | Kế hoạch nợ tồn đọng |
|---|---|---|
| Trigger | PR/commit, release candidate, regression | Full scan định kỳ, triage, SLA/risk review |
| Câu hỏi chính | Có làm xấu đi trạng thái bảo mật? | Đang giảm tổng rủi ro có kế hoạch không? |
| Baseline | Base commit hoặc snapshot tương thích | Backlog đã triage, có owner và hạn |
| Quyết định | PASS/BLOCK/REVIEW tại điểm giao hàng | Remediate, mitigate, accept, monitor, escalate |
| Người chịu trách nhiệm | Developer + code owner/AppSec | Service owner, AppSec, risk owner |
| Thành công | Không thêm vi phạm policy; coverage đạt | Giảm số và tuổi finding còn hiệu lực, xác minh sửa |
| Lỗi thường gặp | Chặn mọi PR vì nợ cũ; bỏ qua lỗi mới không nằm trong diff | Suppress hàng loạt; tăng “fixed” vì đổi rule/exclude |

### Chính sách “new code is clean” không đủ khi một lỗi cũ đặc biệt nguy hiểm

Một lỗi critical đang reachable từ Internet và gây rò dữ liệu khách hàng có thể cần **chặn release hoặc thay đổi liên quan**, ngay cả khi PR không tạo ra nó. Nợ cũ không phải **quyền miễn trừ tự động**. Cần chính sách riêng cho rủi ro đã xác minh vượt ngưỡng và quyền phê duyệt rõ ràng.

## 3. Định nghĩa “lỗi mới” đúng, tránh gán nhầm

Từ “mới” có thể biểu thị nhiều tình huống:

| Nhãn | Nghĩa | Cách xử lý |
|---|---|---|
| `NEWLY_INTRODUCED` | Thay đổi code/config thực sự đưa ra đường lỗi mới | Đánh giá gate PR theo policy |
| `NEWLY_REACHABLE` | Lỗi cũ có đường tiếp cận mới do route, role, flag hoặc deploy | Đánh giá như rủi ro phát sinh, dù sink ở dòng cũ |
| `NEWLY_DETECTED` | Scanner lần đầu nhìn thấy finding, chưa biết nguyên nhân | Triage provenance trước khi quy trách nhiệm |
| `NEW_BY_RULE` | Rule/query/model mới bắt được code tồn tại lâu | Đưa vào backlog và risk review, không tự đổ lỗi PR |
| `NEW_BY_SCOPE` | Lần quét mới bao gồm module/role trước đây bị bỏ | Xác định nợ đã tồn tại nhưng vừa được thấy |
| `REGRESSION` | Lỗi đã xác minh fixed xuất hiện lại | Gate nghiêm theo chính sách |
| `PERSISTING` | Vẫn có ở lần quét tương đương | Theo dõi owner/SLA |
| `NOT_REOBSERVED` | Không nhìn thấy ở lần quét gần nhất | Chưa mặc nhiên fixed |
| `FIXED_VERIFIED` | Root cause đã sửa, regression và phạm vi xác minh đạt | Đóng finding với bằng chứng |

**Địa chỉ finding không phải lúc nào là nguyên nhân.** PR thêm controller mới gọi một helper `unsafeQuery()` cũ. Scanner báo tại file helper không đổi, nhưng đường đi từ input đã thay đổi. Một gate chỉ đọc “dòng code mới” có thể bỏ lọt `NEWLY_REACHABLE`.

### Tránh định nghĩa “mới = có trong PR diff”

Một số công cụ phân tích full repository rồi chỉ hiển thị alerts liên quan changed lines, trong khi công cụ khác chỉ quét changed files. Cần ghi rõ hai khái niệm:

- **Analysis scope:** scanner đã đọc/phân tích những file, module và đường dữ liệu nào?
- **Reporting/gating scope:** những findings nào được hiển thị/chặn cho PR?

Một engine có thể có analysis scope rộng nhưng gate chỉ new alerts. Đừng suy luận engine chỉ xem diff vì UI chỉ hiển thị lỗi mới.

## 4. Baseline đáng tin cần so các phiên tương thích

Baseline là **mốc kỹ thuật để so sánh**; không phải giấy xác nhận mọi lỗi trong mốc đều được chấp nhận.

Một lần so finding cần ghi:

- Base commit và head commit của PR, hoặc snapshot trước/sau thay đổi theo chính sách.
- Build/deploy digest, branch và source modules.
- Scanner/engine version, Semgrep rule pack, CodeQL queries/library model, ZAP scan policy/add-ons.
- Authentication contexts, test fixtures, environment và những route/role đã thực sự chạm.
- Includes/excludes, parser/build/extraction errors và scan-health status.
- Thời điểm chạy, ID báo cáo và trạng thái validation.

### Ví dụ hai lượt không thể so trực tiếp

```text
PR scan:
  commit = A
  tool = Semgrep
  rules = rules-v1
  files analyzed = changed-files

Full scan:
  commit = B
  tool = Semgrep
  rules = rules-v2
  files analyzed = all-approved-modules
```

Nếu full scan tìm thêm 25 alerts, không thể nói PR đưa vào 25 lỗi. Phần chênh lệch có thể do **code, rule, scope hoặc artifact**.

### Quy trình baseline hợp lý

1. Chọn điểm mốc rõ: default branch commit, release snapshot hoặc lần full scan gần nhất có health PASS.
2. Quét và **xác nhận** đủ scope trước khi lưu làm baseline.
3. Ghi fingerprint + metadata đã giảm dữ liệu; không đưa raw secrets/SARIF/HAR lên repository.
4. Khi PR mở, so trên các cấu hình tương thích hoặc báo rằng comparison có giới hạn.
5. Phân loại finding chỉ có ở head thành **newly detected** trước, rồi xét đường đi để biết mới do code hay do detector.
6. Khi refactor/đổi rule, dùng quy trình **baseline migration** có review; không xóa hàng loạt findings khỏi dashboard.
7. Khi xác nhận fixed, chạy kiểm thử trên artifact mới và yêu cầu health/coverage còn đầy đủ.

**Không gắn trạng thái `FIXED` chỉ vì alert biến mất.** Có thể vì file bị loại khỏi scan, rule đổi, session ZAP hết hạn, CodeQL extraction thiếu module hoặc role không còn được kiểm thử.

## 5. Nhận diện finding ổn định, dedupe và tránh che mất vấn đề khác

Khi Semgrep và CodeQL cùng báo một SQLi, dashboard không nên tự động tính là **hai lỗ hổng độc lập** nếu cùng root cause. Tuy nhiên cũng không thể gộp mọi cảnh báo `CWE-89` thành một: có thể là nhiều source/sink khác nhau.

### Dữ liệu tạo fingerprint

| Trường | SAST | DAST |
|---|---|---|
| Công cụ và rule/query ID | Có | Có |
| Loại lỗi/CWE | Có | Có |
| Service/module | Có | Có |
| Vị trí hoặc symbol | File, function, source/sink signature | Route template, method, input class |
| Phạm vi dữ liệu | Dataflow/call path | Role, tenant, state/operation |
| Định danh hợp nhất | Canonical finding ID sau triage | Canonical finding ID sau triage |
| Biến động cần theo dõi | Refactor, line numbers, rule rename | URL IDs động, session/cursor, deployment |

**Không dùng URL thô, token, email hoặc hash trực tiếp secret** làm fingerprint. URL động làm tăng duplicate; fingerprint chứa dữ liệu nhạy cảm có thể tạo kênh rò rỉ hoặc theo dõi chéo.

### Ba khái niệm cần tách

- **Tool alert:** cảnh báo đơn lẻ do scanner xuất.
- **Canonical finding:** một vấn đề bảo mật sau normalize/dedupe, có bằng chứng và owner.
- **Remediation task:** công việc sửa lỗi, có thể giải quyết nhiều findings cùng nguyên nhân hoặc một finding cần nhiều tác vụ.

Một cặp tool alerts có thể là một canonical finding. Một patch có thể sửa nhiều canonical findings. **Đếm alert không tương đương đếm lỗ hổng, cũng không tương đương số giờ phải sửa.**

### Bảng tình huống

| Quan sát | Rủi ro khi dedupe sai | Cách xử lý |
|---|---|---|
| Semgrep và CodeQL cùng path source→SQL | Đếm trùng | Liên kết tool evidence vào cùng finding khi root cause khớp |
| Hai controller khác nhau gọi cùng helper SQL unsafe | Gộp mất hai đường khai thác | Ghi root cause chung và từng entry path/role |
| ZAP báo XSS trên hai query values của cùng route | Nhiều alert giống nhau | So input/sink/context, không gộp chỉ theo URL |
| Semgrep rule ID đổi tên | Tưởng mới hàng loạt | Map rule migration được review |
| Refactor làm line number đổi | Tưởng lỗi cũ đã fixed và tạo lỗi mới | Dùng symbol/dataflow signature và triage |
| Scanner thiếu module | Lầm missing alert là fixed | Giữ `SCAN_INCOMPLETE` |

## 6. Phân loại finding trước khi áp gate

Một gate đơn giản `severity >= HIGH` thường không đủ. Cần dùng **mức độ tin cậy và tác động thực** song song với severity do tool gợi ý.

### Các yếu tố đánh giá rủi ro

- **Tác động:** mất bí mật, thay đổi dữ liệu, vượt quyền, từ chối dịch vụ, ảnh hưởng đa tenant.
- **Độ phơi nhiễm:** public, nội bộ, admin-only, cần token hoặc cần điều kiện nghiệp vụ.
- **Khả năng attacker kiểm soát nguồn:** input trực tiếp, second-order input, only trusted constant.
- **Đường đi tới sink:** CodeQL/Semgrep có chứng cứ source-to-sink không? Runtime có thực đi tới sink?
- **Kiểm soát bù:** WAF, CSP, IP ACL, feature flag, nhưng không tự coi đó là sửa gốc.
- **Độ tin cậy:** high-confidence confirmed, needs verification hoặc heuristic inventory.
- **Phạm vi ảnh hưởng:** service, role, tenant, data class và blast radius.
- **Thời gian tồn tại:** mới xuất hiện, đã quá hạn, recurring regression.
- **Độ tươi bằng chứng:** build/version, trạng thái deploy và scan health.

**Một finding HIGH do scanner gán không tự là confirmed vulnerability.** Một finding MEDIUM nhưng có bằng chứng lộ object cross-tenant có thể cần ưu tiên cao hơn theo tổ chức. Severity cần được đánh giá dựa trên bối cảnh thực, không chỉ copy từ tool.

### Ma trận triage minh họa

| Tình huống | Nhãn | Phản ứng gợi ý |
|---|---|---|
| SQLi mới từ public API vào raw SQL, có test đối chứng | `CONFIRMED_HIGH_RISK` | Chặn merge/promote theo policy |
| Semgrep match `innerHTML` chứa trusted constant | `NEEDS_REVIEW`, có thể FP | Không tự chặn mọi PR; có SLA review |
| ZAP phản chiếu ký tự `<` nhưng HTML được escape đúng | `NOT_CONFIRMED` | Kiểm tra DOM context trước khi gán XSS |
| CodeQL finding ở branch chưa deploy | `NEEDS_VERIFICATION` | Xác minh code path trước khi kết luận runtime |
| API trả 403 nhưng đã ghi database trước authz | `CONFIRMED_SIDE_EFFECT` | Chặn, sửa thứ tự policy/transaction |
| Critical đã xác minh, tồn tại hơn hạn cho phép | `OVERDUE_CRITICAL` | Escalate/block release theo policy |
| ZAP chỉ thấy login page vì token lỗi | `SCAN_INCOMPLETE` | Sửa auth, quét lại; không cho pass |
| CodeQL không extract được module Java | `SCAN_FAILED/INCOMPLETE` | Sửa build/extraction, không tính zero alert |

### Trạng thái finding có vòng đời

```mermaid
stateDiagram-v2
    [*] --> Detected
    Detected --> NeedsVerification
    NeedsVerification --> Confirmed
    NeedsVerification --> FalsePositive
    Confirmed --> InRemediation
    Confirmed --> AcceptedRisk
    InRemediation --> FixedCandidate
    FixedCandidate --> FixedVerified
    FixedCandidate --> InRemediation: regression fail
    AcceptedRisk --> Confirmed: hết hạn / điều kiện đổi
    FixedVerified --> Reopened: regression
    Reopened --> InRemediation
```

Những trạng thái như `FalsePositive` và `AcceptedRisk` khác bản chất. **False positive** nói rằng alert không chứng minh lỗ hổng trong context đã xác minh. **Accepted risk** thừa nhận vẫn có rủi ro nhưng được chấp thuận chịu theo thời hạn/điều kiện.

## 7. Xây bảng chính sách lỗi mới có thể thực thi

Chính sách cần trả lời **trường hợp nào block, trường hợp nào review, trường hợp nào ghi backlog**. Không nên chỉ viết “mọi lỗi nghiêm trọng đều bị từ chối” rồi giao tool tự quyết exploitability.

### Ví dụ policy cho PR

| Điều kiện | Gate PR | Ghi chú |
|---|---|---|
| Tool bắt buộc không chạy hoặc scan result sai schema | `BLOCK/SCAN_FAILED` | Không đồng nghĩa sạch |
| Scope SAST bị mất module bắt buộc | `BLOCK/SCAN_INCOMPLETE` | Cần sửa build/extraction |
| Newly introduced **confirmed** critical/high trái chính sách | `BLOCK` | Fix trước merge |
| New high-confidence probable injection, chưa xác minh | `REVIEW_REQUIRED`; có thể block theo risk policy | Owner phải triage có hạn |
| Newly introduced medium chưa đủ bằng chứng | `TRACK_AND_TRIAGE` hoặc review theo policy | Không tự ignore |
| Reopened finding đã fixed | `BLOCK` nếu vượt policy | Regression cần sửa |
| Existing critical đã xác minh và đang quá SLA | `ESCALATE/BLOCK_RELEASE` | Không miễn trừ vì ở baseline |
| Existing medium đúng hạn và có owner | `TRACK`, không chặn PR không liên quan | Backlog vẫn phải giảm |
| False positive đã có bằng chứng/suppression hẹp còn hạn | `PASS_WITH_RECORD` | Theo dõi khi rule/route đổi |
| Waiver được phê duyệt và còn hạn, scope khớp | `PASS_WITH_EXCEPTION` tùy policy | Không được bỏ scan |
| Waiver hết hạn hoặc owner mất hiệu lực | `REVIEW/BLOCK` | Không tự gia hạn |
| Scanner báo 0 nhưng thiếu config/coverage | `SCAN_INCOMPLETE` | Không pass |

Đây là **chính sách minh họa**, chưa phải quy định áp dụng cho mọi doanh nghiệp. Mức severity cụ thể, SLA và người có quyền phê duyệt phải do tổ chức quyết định.

### Phân biệt merge gate với release gate

**Merge gate** thường ưu tiên không thêm nợ mới vào codebase, chặn regression đã biết và bảo đảm test/rule chạy ổn.

**Release gate** có thể phải xem trạng thái **toàn sản phẩm**: confirmed critical/high chưa xử lý, ngoại lệ quá hạn, coverage full scan, authentication policy, dữ liệu production exposure và freshness.

Một PR không sửa đến module có lỗi cũ có thể merge theo policy, nhưng **release không nhất thiết được phép** nếu lỗi cũ đã vượt ngưỡng rủi ro.

## 8. Mô hình backlog của nợ bảo mật tồn đọng

Backlog là **sổ quản trị rủi ro có hành động**, không phải file CSV hàng trăm alerts không người phụ trách.

Mỗi mục nên có:

```yaml
finding_id: SEC-ORDER-017
service: orders-api
category: SQL_INJECTION
cwe: CWE-89
source_tool_ids:
  - semgrep:java.sql-concat-review
  - codeql:java/sql-injection
first_detected: "2026-10-05"
last_verified: "2026-11-19"
artifact_ref: "approved-build-digest"
source_sink_ref: "restricted-code-path"
runtime_route: "GET /api/orders/search"
exposure: authenticated-buyer
risk_tier: HIGH
confidence: CONFIRMED
state: IN_REMEDIATION
owner: orders-team
target_date: "2026-12-18"
verification:
  unit_test: pending
  sast: pending
  dast: pending
exception_id: null
restricted_evidence_ref: "EV-RESTRICTED-017"
```

Đây là **mẫu dữ liệu giả**. Trong sổ thật, dùng mã tài sản, phạm vi ảnh hưởng và ngày theo hồ sơ đã xác minh. Không copy raw HTTP credentials, code snippet chứa bí mật hoặc PII vào backlog.

### Trường tối thiểu để vận hành

| Trường | Vì sao cần |
|---|---|
| Canonical finding ID | Tránh duplicate và theo dõi lâu dài |
| Category/CWE + root cause | Chọn hướng sửa và thống kê |
| Service/module/owner | Có người chịu trách nhiệm |
| First seen / last verified | Đo tuổi và độ tươi |
| Severity/risk + confidence | Ưu tiên có bối cảnh |
| Reachability + actor/state | Tránh đánh giá severity mù |
| Artifact + scanner version | Tái hiện đúng điều kiện |
| Target date/SLA | Có hạn xử lý |
| Current state | Phân biệt detected, in progress, fixed, accepted |
| Suppression/exception info | Kiểm tra phạm vi và ngày hết hạn |
| Evidence reference | Người có quyền xác minh mà không phát tán raw secret |
| Regression tests | Đóng finding khi sửa thật |

Một finding không owner hoặc không hạn rất dễ tồn tại mãi. Nếu đội chưa biết owner, gán người chịu trách nhiệm **triage tìm owner** và một hạn ngắn; không để `UNKNOWN` vô thời hạn.

## 9. Kế hoạch giảm nợ: budget, burndown và “ratchet”

Một **ratchet policy** là cơ chế không cho tình trạng đã cải thiện trượt ngược lại. Nếu số lỗi HIGH cũ giảm từ 36 xuống 27 qua các tháng, chính sách có thể đặt **ngưỡng không tăng quá 27** trong các lượt full scan so sánh được, song song với yêu cầu **không phát sinh lỗi HIGH mới**.

### Ví dụ kế hoạch ba giai đoạn

Giả định sau khi triage bằng cùng rule profile và scope, backlog có:

| Nhóm | Ban đầu (số giả) | Mục tiêu 4 tuần | Mục tiêu 8 tuần | Mục tiêu 12 tuần |
|---|---:|---:|---:|---:|
| Confirmed Critical | 2 | 0 | 0 | 0 |
| Confirmed High | 36 | 27 | 18 | 9 |
| Confirmed Medium | 72 | 63 | 50 | 36 |
| Needs verification | 25 | 10 | 5 | 0 |
| False positive/accepted risk | Theo sổ riêng | Rà soát hạn | Rà soát hạn | Rà soát hạn |

Những con số là **ví dụ quản trị**, không phải SLA chuẩn. Với sản phẩm có confirmed critical đang khai thác được, có thể phải xử lý ngay và không chờ 4 tuần. Mục tiêu giảm phải tính theo **khả năng sửa và rủi ro** chứ không đơn thuần ép KPI.

### Hai loại ngân sách cần phân biệt

1. **Backlog remediation budget:** số lượng/risk-weighted debt còn được phép tồn tại theo lịch giảm. Không phải sự chấp nhận pháp lý/tổ chức cho từng lỗ hổng.
2. **Risk acceptance:** quyết định riêng cho một finding, có chủ sở hữu/phê duyệt, phạm vi, kiểm soát bù và hạn.

**Đừng nói “vì số HIGH dưới ngưỡng 27 nên mọi HIGH đều được chấp nhận”.** Budget chỉ là công cụ đo tiến độ, không tự hợp pháp hóa một lỗ hổng nguy hiểm.

### Ví dụ chỉ số nợ theo trọng số

Có thể dùng một chỉ số nội bộ để xếp ưu tiên:

\[
D = \sum_{i \in \text{confirmed open findings}} w(\text{risk tier}_i) \times e_i \times a_i
\]

Trong đó `w` là trọng số risk tier (do tổ chức định), `e_i` là hệ số phơi nhiễm, `a_i` là hệ số tuổi/quá hạn. **Không sử dụng công thức này như thang CVSS mới hay kết luận rủi ro tuyệt đối.** Chọn trọng số phải nhất quán, có thể giải thích và không làm che đi một critical ít về số lượng.

Chỉ số đơn giản hơn cũng hữu ích: số confirmed high đang mở, số quá hạn SLA, median age và tỷ lệ fix verified qua thời gian.

### Hiểu burndown đúng

```text
Open backlog cuối kỳ
  = Open backlog đầu kỳ
  + new confirmed findings
  + reopened findings
  + findings chuyển từ chưa phân loại sang confirmed
  - fixed verified
  - findings được xác nhận false positive
  - findings đóng theo quy trình risk acceptance riêng (nếu metric định nghĩa)
```

**Đừng trình bày một biểu đồ “burndown” giảm vì tool tắt rule, bỏ module, thay baseline hoặc chuyển hàng loạt sang accepted risk mà không có chú thích.** Cần báo cả số finding được xác minh, số bị loại do false positive, số accepted risk và coverage change.

## 10. Lập kế hoạch xử lý nợ theo nhóm nguyên nhân

Đếm 36 lỗi HIGH không giúp biết sẽ sửa bằng cách nào. Nhóm theo **root cause** và **độ lan tỏa của bản sửa**:

| Nhóm nguyên nhân | Ví dụ | Hành động ưu tiên |
|---|---|---|
| Query/data access | SQL nối string ở nhiều repository | Prepared statements, shared query helpers có review |
| Authorization | Thiếu owner/tenant check ở nhiều API | Centralized policy + unit/API ALLOW/DENY tests |
| Output handling | Dùng raw HTML/`innerHTML` nhiều nơi | Safe templating, text APIs, context-specific tests |
| Auth/session | Cookie flags, token scope, logout | Framework/config fixes + browser/API regression |
| Secrets | Hardcoded keys trong repo/logs | Rotation, secret manager, commit/history review |
| Configuration | Debug endpoints, proxy headers/cache | Hardening configs, staging and canary checks |
| Dependency/framework | Unsafe library usage hoặc model API cũ | Upgrade/change API, verify compatibility/security behavior |

### Sửa theo “hệ số nhân”

Nếu 12 alerts cùng đến từ một helper trả raw SQL query, sửa helper đúng cách và thêm regression tests có thể giảm nhiều cảnh báo cùng lúc. Nhưng cần xác minh **mọi call site** và tình huống query builder khác, không đóng hàng loạt chỉ vì một alert hết.

### Các nhóm thường tham gia

- **Feature developers:** sửa logic, DTO, templates, code paths.
- **Platform/DevOps:** chuẩn hóa pipeline, runner, secrets, proxy/cache, môi trường test.
- **AppSec:** xác minh finding, thiết kế detector/gate, hỗ trợ triage.
- **Service owner:** chốt ưu tiên, cam kết thời hạn, chịu trách nhiệm delivery.
- **Risk approver:** xét ngoại lệ có hạn, không thay người phát triển sửa lỗi.

Sửa nợ bảo mật nên có **capacity được đặt trước**, ví dụ dành một tỷ lệ sprint hoặc một remediation milestone trước release. Không coi nó là việc “làm khi rảnh” nếu deadline và rủi ro đã biết.

## 11. Chuyển finding qua các trạng thái có điều kiện rõ

Một finding được “sửa” phải có bằng chứng nhiều hơn một commit.

| Trạng thái | Điều kiện vào | Điều kiện thoát |
|---|---|---|
| `DETECTED` | Scanner có alert | Triaged: source, sink, scope, asset |
| `NEEDS_VERIFICATION` | Bằng chứng chưa đủ | Test/code review xác nhận FP hoặc vulnerability |
| `CONFIRMED` | Vi phạm invariant được chứng minh | Owner + kế hoạch sửa/acceptance được phân công |
| `IN_REMEDIATION` | Đã có task/PR sửa | Code/config fix và regression test |
| `FIX_CANDIDATE` | Patch đã merge/deploy | Verify đúng artifact, tool health PASS |
| `FIXED_VERIFIED` | Root cause và regression tests đạt | Theo dõi tái phát |
| `FALSE_POSITIVE` | Có bằng chứng alert không phải lỗi trong scope | Review khi source/rule/context đổi |
| `ACCEPTED_RISK` | Có phê duyệt có thời hạn | Hết hạn, điều kiện đổi hoặc được sửa |
| `REOPENED` | Finding đã fixed xuất hiện lại | Ưu tiên như regression, triage lại |

### Bằng chứng xác nhận fixed

1. Code/config change trực tiếp sửa nguyên nhân.
2. Unit/integration test chứng minh invariant đúng.
3. Với DAST, request hợp lệ tới đúng endpoint và output context; không chỉ nhận `401/404` vì setup hỏng.
4. Với SAST, scanner vẫn phân tích module/rule tương đương và không còn đúng đường source-to-sink, hoặc có bằng chứng rule FP được xét.
5. Staging/deployment digest khớp artifact cần kiểm tra.
6. Không phá hành vi hợp lệ (ví dụ không xóa mọi ký tự `<` để “fix XSS”).
7. Finding ID/backlog được cập nhật với link tới kết quả đã giảm dữ liệu và người xác minh.

**Một finding không còn trong report có thể là `NOT_REOBSERVED`, chưa phải `FIXED_VERIFIED`.**

## 12. Ngoại lệ, false positive và suppression có kiểm soát

### Ba quyết định khác nhau

**False positive:** Tool match nhưng không có lỗ hổng trong ngữ cảnh đã xác minh. Ví dụ Semgrep thấy `innerHTML` với hằng markup tĩnh đã review, không nhận input untrusted.

**Accepted risk:** Có lỗi/rủi ro thật, được chấp thuận duy trì tạm thời với lý do và điều kiện cụ thể. Ví dụ nâng thư viện cần migration lớn nhưng endpoint tạm bị tắt và network boundary được kiểm soát; vẫn cần hạn sửa.

**Suppression/ignore:** Quy tắc kỹ thuật để scanner hoặc dashboard không tiếp tục chặn một alert cụ thể. Suppression **không phải** bằng chứng false positive hoặc văn bản risk acceptance. Nó phải tham chiếu **quyết định tương ứng**.

### Hồ sơ ngoại lệ tối thiểu

```yaml
exception_id: WAIVER-SEC-017
finding_id: SEC-ORDER-017
service: orders-api
scope:
  code_path: "approved-function-and-route"
  environments: [staging, production]
reason: "Temporary mitigation while replacing legacy data access"
risk_summary: "Known query construction risk; no public exposure under current control"
compensating_controls:
  - "Restricted endpoint access"
  - "Server-side parameter allowlist as temporary control"
requested_by: orders-team
approved_by: authorized-risk-owner
issued_at: "2026-12-01"
expires_at: "2026-12-31"
review_trigger:
  - "New public route"
  - "Authentication or network boundary change"
  - "New evidence of exploitation"
remediation_ticket: SEC-REMEDIATION-017
state: APPROVED_WITH_EXPIRY
```

Đây là **mẫu giả**, không phải ngoại lệ được phê duyệt trong hệ thống thật. Một biện pháp bù như allowlist **không thay** prepared statement cho root-cause SQLi, và nếu rủi ro quá nghiêm trọng có thể không được phê duyệt waiver dù có controls.

### Tránh suppress hàng loạt

- Không tắt toàn bộ `CWE-79` chỉ vì nhiều false positives.
- Nếu suppress theo rule/file, nêu lý do cụ thể, scope nhỏ và hạn review.
- Nếu scanner/rule được nâng version hoặc route trở nên public, phải đánh giá lại.
- Không cho chính người viết lỗ hổng tự cấp waiver không có kiểm soát độc lập theo policy.
- Waiver hết hạn phải làm gate **REVIEW/BLOCK** theo mức rủi ro, không tự gia hạn.
- Giữ lịch sử ai đổi suppression, lúc nào, lý do và bằng chứng.

**Thành công của chương trình không đo bằng việc giảm số alert hiển thị do ignore.** Đo findings **đã xác minh và thực sự khắc phục**.

## 13. Đưa chính sách thành dữ liệu có phiên bản (policy-as-code)

Một quality gate chỉ công bằng khi quyết định **có thể giải thích, tái hiện và review**. Thay vì quy tắc nằm trong trí nhớ của một reviewer, lưu **policy schema** và version trong hệ thống có quyền phù hợp.

### Ví dụ policy minh họa

```yaml
# security-gate-policy.yml - định dạng khái niệm,
# không phải file cấu hình trực tiếp của Semgrep/CodeQL/ZAP.
version: security-gate-v1
applies_to:
  pr: true
  release: true

integrity:
  require_approved_commit: true
  require_comparable_baseline: true
  require_scanner_success: true
  require_required_modules: true
  require_report_schema_validation: true
  require_safe_report_publication: true
  on_missing_or_unknown: BLOCK

pr:
  new_confirmed:
    CRITICAL: BLOCK
    HIGH: BLOCK
    MEDIUM: REVIEW
    LOW: TRACK
  new_unverified:
    CRITICAL: REVIEW_BLOCK_UNTIL_TRIAGED
    HIGH: REVIEW_BLOCK_UNTIL_TRIAGED
    MEDIUM: TRIAGE_WITH_DEADLINE
    LOW: TRACK
  regression:
    CRITICAL: BLOCK
    HIGH: BLOCK
    MEDIUM: REVIEW
  existing_within_sla: TRACK

release:
  existing_confirmed_critical: BLOCK_OR_RISK_APPROVER_DECISION
  overdue_confirmed_high: ESCALATE
  stale_full_scan: BLOCK_OR_RISK_APPROVER_DECISION
  expired_waiver: BLOCK

exceptions:
  require_finding_id: true
  require_risk_owner_approval: true
  require_scope: true
  require_expiry: true
  validate_on_every_gate_run: true
```

**Đây là bản đặc tả khái niệm**, không phải cú pháp có sẵn của một nền tảng CI. Đội triển khai cần chuyển thành code/engine policy phù hợp, bổ sung mapping mức risk, quyền duyệt và kiểm thử nhánh. Một trạng thái `BLOCK_OR_RISK_APPROVER_DECISION` **không có nghĩa developer có quyền nhấn bỏ qua**; approval phải đi qua quy trình được kiểm soát.

### Quy tắc thứ tự ưu tiên

Trong một gate có nhiều nguồn, nên ưu tiên:

1. **Không đủ quyền hoặc phạm vi cho phép** → không chạy test ngoài scope; BLOCK môi trường chưa sẵn sàng.
2. **Integrity thất bại** → `SCAN_FAILED/INCOMPLETE`; không phát biểu kết luận về finding count.
3. **Publication safety thất bại** → không upload report thô.
4. **Waiver không hợp lệ/hết hạn** → coi finding như chưa có ngoại lệ.
5. **Rủi ro critical/high mới đã xác minh hoặc regression** → xử lý theo security gate.
6. **Cần review** → không tự động đổi thành PASS.
7. **Các findings cũ có owner và còn hạn** → cho phép công việc không liên quan tiếp tục nếu policy cho phép, song vẫn duy trì backlog.

**Gate không nên tự động “đóng mắt” trước unknown fields:** khi scanner nâng phiên bản hoặc normalized schema đổi, đánh dấu `REPORT_UNVERIFIED` hoặc `POLICY_ERROR` và fail closed.

## 14. Ví dụ bộ đánh giá gate bằng Python trên dữ liệu chuẩn hóa

Ví dụ sau dùng **standard library**, chỉ đọc một JSON report đã được **sanitize** và không liên hệ scanner hoặc mạng. Mục tiêu là minh họa nguyên tắc **scan health trước severity**, phân biệt lỗi mới và tồn đọng, kiểm tra waiver có hạn và trả về lý do cho quyết định.

### Schema JSON tối thiểu của ví dụ

```json
{
  "run_id": "pr-security-017",
  "policy_version": "security-gate-v1",
  "mode": "pr",
  "as_of_date": "2026-12-07",
  "source_commit": "approved-test-commit",
  "baseline": "COMPATIBLE",
  "coverage": "PASS",
  "publication": "SANITIZED",
  "required_scanners": ["semgrep", "codeql"],
  "scanner_health": {
    "semgrep": "PASS",
    "codeql": "PASS"
  },
  "findings": [
    {
      "id": "SEC-ORDER-017",
      "classification": "NEWLY_INTRODUCED",
      "verification": "CONFIRMED",
      "risk": "HIGH",
      "exception": null
    },
    {
      "id": "SEC-COMMENT-003",
      "classification": "PERSISTING",
      "verification": "CONFIRMED",
      "risk": "MEDIUM",
      "exception": null
    }
  ]
}
```

Báo cáo này **dùng dữ liệu giả**. `as_of_date` được ghi trong input để test chính sách lặp lại có thể tái hiện; khi vận hành CI, ngày đó phải đến từ **thời gian đánh giá đáng tin**, không do author PR tự tùy ý lùi ngày để tránh hết hạn waiver.

### Bộ đánh giá tối giản

```python
# security_gate_demo.py
# Ví dụ giáo dục: chỉ đánh giá normalized JSON đã sanitize.
# Không trực tiếp chạy scanner hoặc publish raw evidence.

import json
import sys
from datetime import date

RISK_LEVELS = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
CLASSIFICATIONS = {
    "NEWLY_INTRODUCED", "NEWLY_REACHABLE",
    "NEW_BY_RULE", "NEW_BY_SCOPE",
    "REGRESSION", "PERSISTING",
}
VERIFICATION_STATES = {
    "CONFIRMED", "NEEDS_VERIFICATION",
    "FALSE_POSITIVE", "FIXED_VERIFIED",
    "ACCEPTED_RISK",
}

def valid_exception(finding, today):
    waiver = finding.get("exception")
    if not isinstance(waiver, dict):
        return False

    if waiver.get("finding_id") != finding.get("id"):
        return False
    if waiver.get("approved") is not True:
        return False
    if not waiver.get("authorized_risk_owner"):
        return False
    if not waiver.get("scope_matches"):
        return False

    try:
        expiry = date.fromisoformat(waiver["expires_on"])
    except (KeyError, TypeError, ValueError):
        return False

    return today <= expiry

def evaluate(report, trusted_today):
    reasons = []
    blockers = []

    if report.get("mode") not in {"pr", "release"}:
        return "BLOCK", ["unknown gate mode"]
    if not report.get("source_commit"):
        return "BLOCK", ["missing source commit"]
    if report.get("policy_version") != "security-gate-v1":
        return "BLOCK", ["unknown policy version"]

    if report.get("baseline") != "COMPATIBLE":
        blockers.append("baseline comparison is not trustworthy")
    if report.get("coverage") != "PASS":
        blockers.append("required coverage is incomplete")
    if report.get("publication") != "SANITIZED":
        blockers.append("report is not approved for publication")

    required = report.get("required_scanners")
    health = report.get("scanner_health")
    if not isinstance(required, list) or not required:
        blockers.append("required scanner list missing")
    elif not isinstance(health, dict):
        blockers.append("scanner health missing")
    else:
        for scanner in required:
            if not isinstance(scanner, str):
                blockers.append("invalid scanner name")
            elif health.get(scanner) != "PASS":
                blockers.append("scanner not healthy: " + scanner)

    findings = report.get("findings")
    if not isinstance(findings, list):
        blockers.append("findings list invalid")

    if blockers:
        return "BLOCK", blockers

    needs_review = False
    seen_ids = set()

    for finding in findings:
        if not isinstance(finding, dict):
            return "BLOCK", ["invalid finding structure"]
        finding_id = finding.get("id")
        kind = finding.get("classification")
        state = finding.get("verification")
        risk = finding.get("risk")

        if (
            not isinstance(finding_id, str)
            or not finding_id
            or finding_id in seen_ids
            or kind not in CLASSIFICATIONS
            or state not in VERIFICATION_STATES
            or risk not in RISK_LEVELS
        ):
            return "BLOCK", ["invalid or duplicate finding"]
        seen_ids.add(finding_id)

        if state == "FALSE_POSITIVE" or state == "FIXED_VERIFIED":
            # Trong hệ thống thật phải có bằng chứng review tương ứng.
            continue

        if valid_exception(finding, trusted_today):
            reasons.append(finding_id + ": active approved exception")
            continue

        if state == "ACCEPTED_RISK":
            # Nhãn alone không đủ; không có waiver hợp lệ thì block.
            return "BLOCK", [finding_id + ": invalid or expired waiver"]

        if kind in {"NEWLY_INTRODUCED", "NEWLY_REACHABLE", "REGRESSION"}:
            if risk in {"CRITICAL", "HIGH"}:
                if state == "CONFIRMED":
                    blockers.append(finding_id + ": new high-risk violation")
                else:
                    needs_review = True
                    reasons.append(finding_id + ": triage required before merge")
            elif risk == "MEDIUM":
                needs_review = True
                reasons.append(finding_id + ": medium-risk review")
            else:
                reasons.append(finding_id + ": track as new low-risk finding")

        elif kind in {"NEW_BY_RULE", "NEW_BY_SCOPE"}:
            needs_review = True
            reasons.append(finding_id + ": new detection needs attribution")

        else:
            # Existing findings vẫn cần owner/SLA evaluation riêng.
            reasons.append(finding_id + ": existing backlog policy applies")

    if blockers:
        return "BLOCK", blockers + reasons
    if needs_review:
        return "REVIEW_REQUIRED", reasons
    return "PASS_WITHIN_SCOPE", reasons

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: security_gate_demo.py REPORT.json")

    with open(sys.argv[1], encoding="utf-8") as stream:
        report = json.load(stream)

    # CI thật phải lấy ngày từ nguồn tin cậy, không từ PR payload.
    decision, reasons = evaluate(report, date.today())

    print("decision:", decision)
    for reason in reasons:
        print("reason:", reason)

    # Mọi trạng thái không phải PASS đều không auto-merge.
    if decision != "PASS_WITHIN_SCOPE":
        raise SystemExit(1)

if __name__ == "__main__":
    main()
```

**Ý nghĩa:** Với input minh họa ở trên và scanner health đạt, `SEC-ORDER-017` là finding mới, confirmed và HIGH nên gate trả `BLOCK`. Finding MEDIUM tồn đọng không tự chặn PR không liên quan.

### Giới hạn quan trọng của mã mẫu

- Chỉ thể hiện một **tập con** của policy. Chưa triển khai SLA, release-specific critical debt gate, baseline migration, waiver cryptographic provenance hoặc security attribution.
- Báo cáo đầu vào phải được sinh từ **CI đáng tin**, không để người gửi PR tự sửa `scanner_health`, `classification`, `approved` hoặc `scope_matches`.
- Trong thực tế, `FALSE_POSITIVE` và `FIXED_VERIFIED` phải có **bằng chứng và chữ ký/phê duyệt** chứ không chỉ nhãn JSON.
- Việc `PERSISTING` không block ở đây **không đồng nghĩa accepted risk**; một release gate thật phải kiểm tra confirmed critical, SLA, waivers và freshness.
- Lệnh exit 1 cho `REVIEW_REQUIRED` là để **không auto-merge** trước triage; CI/branch protection có thể hiển thị trạng thái review riêng.
- Lý do in ra chỉ chứa **finding ID/nhãn chung**, không print raw source snippets, tokens hay HTTP exchanges.
- `date.today()` chạy ở môi trường CI; dùng UTC và semantics timezone nhất quán nếu hạn waiver có giờ/phút.
- Mã minh họa chưa kiểm tra JSON Schema đầy đủ; muốn production-ready cần validate schema, provenance, signed approvals và kiểm thử các nhánh.

## 15. Kiểm thử chính policy gate, không chỉ ứng dụng

Quality gate cũng là **mã logic dễ có lỗi**. Một thay đổi sơ suất như `verification != "CONFIRMED" => PASS` có thể làm mọi finding chưa xác minh biến thành trắng.

### Ma trận kiểm thử tối thiểu

| Case | Đầu vào | Expected gate |
|---|---|---|
| `GATE-01` | Mới, confirmed HIGH, tool health PASS | `BLOCK` |
| `GATE-02` | Mới, confirmed LOW, policy track | `PASS_WITHIN_SCOPE` và backlog |
| `GATE-03` | Mới, unverified HIGH | `REVIEW_REQUIRED`, không auto-merge |
| `GATE-04` | Chỉ có existing MEDIUM đúng SLA | PR có thể PASS, backlog vẫn open |
| `GATE-05` | Finding `ACCEPTED_RISK` không có waiver hợp lệ | `BLOCK` |
| `GATE-06` | Waiver hết hạn một ngày | `BLOCK` hoặc review theo policy |
| `GATE-07` | Waiver còn hạn nhưng khác route/tenant | Không được áp dụng |
| `GATE-08` | Semgrep hoặc CodeQL FAIL | `SCAN_FAILED/BLOCK` |
| `GATE-09` | CodeQL thiếu một module | `SCAN_INCOMPLETE/BLOCK` |
| `GATE-10` | Report có unknown enum/field policy quan trọng | `POLICY_ERROR/BLOCK` |
| `GATE-11` | Không có findings và coverage PASS | `PASS_WITHIN_SCOPE` |
| `GATE-12` | 0 findings nhưng ZAP chỉ tới login | `SCAN_INCOMPLETE` |
| `GATE-13` | 1 finding có hai tool alerts | Dedupe theo canonical finding |
| `GATE-14` | Rule pack đổi làm 20 finding code cũ xuất hiện | `NEW_BY_RULE`, review attribution |
| `GATE-15` | Finding biến mất vì disable rule | Không `FIXED_VERIFIED` |
| `GATE-16` | Regression của finding đã fixed | Gate theo chính sách regression |
| `GATE-17` | Full scan stale quá hạn | Release gate escalate/block |
| `GATE-18` | Sanitizer không hiểu SARIF schema | `REPORT_UNVERIFIED/BLOCK` |

### Thử với fixture policy giả

Có thể tạo bản sao JSON minh họa cho từng case (không dùng secrets), chạy một bộ test offline và assert decision. Với một policy phức tạp có owner approval và SLA, cần integration test giữa **issue tracker, waiver store, CI status check và reporter**, không chỉ unit test của hàm `evaluate()`.

### Invariant của policy phải tồn tại qua các phiên

- Thay đổi version tool không tự biến confirmed HIGH thành PASS.
- Tắt một required scanner không làm gate pass.
- Waiver hết hạn không được auto-renew.
- Một finding duy nhất có nhiều alerts không làm KPI nợ bị tăng vô lý.
- Một issue được di chuyển source line không tự tạo “fixed” giả.
- PR author không được tự cấp waiver hay sửa trạng thái đã xác minh.
- Report sanitizer lỗi không được tự upload raw artifacts.
- Chính sách đã review mới được áp dụng lên protected branch.

## 16. Gắn Semgrep vào gate lỗi mới và nợ cũ

**Semgrep** có thể sử dụng rule packs của tổ chức và tạo JSON/SARIF output phục vụ normalization. Cách engine phân tích changed files, taint propagation hoặc interfile flows phụ thuộc phiên bản/edition/configuration; không gộp tất cả chế độ thành “Semgrep scan diff”.

### Vòng PR

1. Checkout đúng PR head và xác định base commit.
2. Chạy rule high-signal phù hợp ngôn ngữ/service.
3. Xác nhận scanner chạy được toàn required scope (hoặc ghi rõ phạm vi diff).
4. Normalize rule ID, file/symbol và dữ liệu taint khi có.
5. Phân loại finding mới so baseline **tương thích**.
6. Triage new critical/high và đánh giá gate; không copy raw code snippet vào PR.
7. Tạo/ghép backlog task cho medium/low theo policy.

Ví dụ lệnh **mang tính hướng dẫn**:

```bash
# Project phải có ruleset được phê duyệt và CLI version đã pin.
semgrep scan --config rules/security --json \
  --output restricted-semgrep-results.json .
```

**Không coi exit code 0 là “zero vulnerabilities”.** CLI có thể có cách trả exit status khác tùy lệnh/flags; cần đọc JSON output, tool diagnostics và thiết kế gate riêng. File JSON có thể giữ đoạn code chứa bí mật; chỉ xuất **sanitized summary**.

### Vòng full scan

- Chạy toàn modules được duyệt và rule profile rộng hơn nếu phù hợp.
- Đếm parser errors, config errors và excluded paths; không để skips tăng mà dashboard không biết.
- Dedupe kết quả với PR và các lần full scan, đánh giá `NEW_BY_RULE`.
- Ưu tiên giảm nợ ở reusable helpers hoặc thư viện nội bộ gây nhiều findings.
- Không dùng số alerts giảm khi bật ignore toàn file làm thành tích.
- Nếu updated Semgrep rule cho 100 alerts mới trên code cũ, tổ chức cần **đợt triage/migration** thay vì gán toàn bộ là lỗi của PR gần nhất.

### Những false positive thường gặp

- `getHeader("X-Forwarded-Host")` chỉ dùng để ghi metadata không nhạy cảm sau proxy overwrite đáng tin.
- `innerHTML` nhận hằng markup cố định, không nhận input user.
- `findById` có policy owner/tenant ở service trước khi trả response.
- Input đã đi qua sanitizer chính xác nhưng rule không model được wrapper.

Khi suppress, ghi **lý do, scope và test**; không tắt rule toàn repository chỉ vì vài match đúng mong muốn.

## 17. Gắn CodeQL vào gate bằng query/dataflow và extraction health

**CodeQL** giúp tìm một số đường dữ liệu phức tạp hơn pattern matching, nhưng phụ thuộc extraction và modeling. Mỗi ngôn ngữ/build cần setup phù hợp.

### Hai tầng của CodeQL gate

**Tầng extraction/query health:**

- Đúng commit và build configuration.
- Tất cả module/ngôn ngữ bắt buộc đã được extract.
- Không bỏ qua extractor errors hoặc unsupported framework model quan trọng.
- Query packs/versions và suite được lưu trong manifest.
- SARIF valid và diagnostics có thể đọc được.
- Không xuất raw SARIF snippets/dataflow ra người không cần quyền.

**Tầng finding policy:**

- Normalize results theo query ID + source/sink signature.
- Gắn finding mới với code path và evidence, không chỉ line number.
- Phân biệt query mới bắt code cũ với thay đổi thực tạo reachability mới.
- Nếu query phát hiện taint path thật, đánh giá validation, context và runtime.
- Đưa confirmed high/critical vào gate theo policy; nợ cũ vào backlog/SLA.

### Tình huống model thay đổi

CodeQL phiên bản mới hiểu một Spring controller annotation hoặc custom sanitizer khác. Kết quả có thể:

- Thêm finding mà code không đổi.
- Bớt false positive vì model hiểu sanitize.
- Thay đường codeflow nhưng root cause vẫn vậy.
- Tách/gộp findings do query migration.

Khi đó **so sánh có nhãn detector migration**, không dùng diff cảnh báo đơn giản để đánh giá chất lượng một PR.

### Trạng thái thường bị nhầm

Một job CodeQL tạo SARIF rỗng vì **database không có source đúng** có thể trông như “0 alerts”. Scan integrity phải FAIL nếu modules chưa extract. Tương tự một SARIF không upload được hoặc reporter bị lỗi không có nghĩa engine đã phân tích an toàn.

## 18. Gắn ZAP vào gate bằng bằng chứng DAST theo role, state và route

ZAP tạo bằng chứng ở ứng dụng đã triển khai, vì vậy **mốc so sánh của DAST không chỉ là commit**. Cần biết staging deployment digest, auth identities, fixtures, route discovery, request budgets và scanner policy.

### Ví dụ phân quyền trên API đơn hàng giả

```text
Baseline ALLOW:
    buyer-A tạo order test thuộc tenant T1
    buyer-A GET /api/orders/{id} -> 200

Negative:
    buyer-B, cùng tenant nhưng khác owner
    GET đúng {id} -> expected DENY

Nếu buyer-B nhận object fields -> có thể là BOLA.
Nếu mọi request nhận 401 -> auth setup fail, không phải BOLA fixed.
Nếu {id} không tồn tại -> 404 không chứng minh policy đúng.
```

Một finding BOLA đã confirmed và xuất hiện lại sau khi từng fixed là **regression**, cần được đối xử nghiêm theo policy dù không thấy code diff trực tiếp ở controller.

### DAST findings không nên so bằng raw URL

Ví dụ `/api/orders/ord-test-101` và `/api/orders/ord-test-202` có thể cùng route và cùng vấn đề. Dùng **route template, method, input parameter class, actor/tenant/state và issue type** khi chuẩn hóa.

### Một số cảnh báo ZAP cần manual verification

- Reflected XSS: kiểm tra browser context, HTML text/attribute/DOM và auto-escaping; reflection không tự là script execution.
- Cookie flags: xác minh `Set-Cookie` thật, domain/path, scheme và chính sách.
- Missing security headers: xác định response type và ứng dụng có cần header đó không.
- SQLi: xác minh bằng dữ liệu giả và oracle có đối chứng; không dùng scanner alert đơn lẻ làm confirmed.
- Authentication/authorization: ZAP tổng quát không thay ma trận quyền theo user/tenant/object.

### Tách lịch DAST

**PR/post-deploy:** smoke, API contract/security regression, passive scan phù hợp.

**Scheduled:** discovery và nhiều role/state hơn, có thể active scan ở staging cô lập **nếu được phê duyệt**.

Một quality gate không nên đòi active scan trên production để đạt “100%”. Những điểm không thể kiểm chứng an toàn phải được ghi **COVERAGE_GAP** và có kế hoạch/kiểm soát bù, không biến thành pass giả.

## 19. Gộp hai vòng quét: new findings, old debt và fixed verification

Có thể tạo bảng tóm tắt chung cho một release candidate:

| Canonical finding | Nguồn | Trạng thái trước | Trạng thái hiện tại | Quyết định |
|---|---|---|---|---|
| `SEC-001` | Semgrep + CodeQL | Không có | Newly introduced, confirmed high | Block PR |
| `SEC-002` | ZAP + API test | Fixed verified | Reopened, confirmed high | Block release/PR liên quan |
| `SEC-003` | Semgrep | Existing | In remediation, medium, chưa quá hạn | Track backlog |
| `SEC-004` | CodeQL | Không có trong scan cũ | New by query version | Review attribution |
| `SEC-005` | ZAP | Existing confirmed | Not reobserved, auth scan incomplete | Không đóng fixed |
| `SEC-006` | Semgrep | Existing | False positive có bằng chứng còn hợp lệ | Suppress hẹp/review khi đổi context |
| `SEC-007` | CodeQL | Existing confirmed | Approved waiver còn hạn, scope khớp | Pass with exception theo policy |
| `SEC-008` | ZAP | Existing confirmed | Waiver hết hạn | Block/escalate |

### Điều kiện để release được tiếp tục

Một bản release có thể có **nợ cũ còn tồn tại**, nhưng phải đáp ứng policy:

- Không có unwaived newly introduced high/critical hoặc regression bị cấm.
- Không có confirmed critical/high tồn đọng quá hạn thuộc nhóm phải chặn release.
- Ngoại lệ còn hiệu lực, có owner và phạm vi khớp artifact/route.
- SAST/DAST integrity đủ phạm vi bắt buộc và kết quả còn tươi.
- Đã có kế hoạch remediation được thực hiện, không chỉ ghi vào backlog.
- Tất cả report/phần chứng cứ chia sẻ qua kênh phù hợp.

Nếu cần emergency fix mà full DAST chưa chạy kịp, tổ chức có thể có **quy trình release ngoại lệ khẩn** với phê duyệt và kiểm soát bù. Điều đó khác với tự sửa gate để luôn PASS.

## 20. Đưa gate vào CI/CD bằng ba nhóm job

Một pipeline minh bạch nên chia:

```mermaid
flowchart TD
    A["PR / merge / release candidate"] --> B["SAST: Semgrep / CodeQL"]
    A --> C["Tests: unit/integration/security regression"]
    C --> D["Staging có fixture và scope"]
    D --> E["DAST: ZAP/passive/guided"]
    B --> F["Tool health + normalize findings"]
    E --> F
    F --> G["Baseline + policy + waiver validation"]
    G --> H["Sanitized security summary"]
    H --> I{"Integrity + security + publication gates"}
    I -->|PASS| J["Required status check đạt"]
    I -->|BLOCK| K["Không promote; sửa và quét lại"]
    I -->|REVIEW| L["Có owner và approval workflow"]
```

### Job A — Collect

- Checkout đúng SHA, giới hạn quyền đọc source.
- Chạy Semgrep/CodeQL với versions/rulesets đã duyệt.
- Với ZAP, dùng staging isolated, test identities và scope được phép.
- Lưu diagnostic và dữ liệu thô trong vùng restricted nếu có lý do.
- Ghi provenance và health, kể cả error/timeout.

### Job B — Normalize và evaluate

- Parse schema đúng tool version; reject unknown format thay vì copy raw text.
- Sanitize source snippets, cookies và HTTP messages.
- Dedupe bằng canonical finding ID; so baseline tương thích.
- Đọc waiver/issue state **từ nguồn tin cậy**, không từ file JSON do PR author tự gửi.
- Đánh giá policy version, scan integrity, new/regression, overdue debt và publication.
- Xuất **một status check có lý do** chứ không chỉ một con số.

### Job C — Publish và enforce

- Chỉ công bố summary được phép xem.
- Branch protection yêu cầu các checks bắt buộc đạt.
- Với `REVIEW_REQUIRED`, cần approver có quyền theo chính sách; không đổi check sang PASS nếu thiếu quyết định.
- Trước release, chạy thêm **release-level policy** về full scan freshness, debt SLA và waiver expiry.
- Khi một job lỗi hoặc scan thiếu scope, hiển thị `SCAN_FAILED/INCOMPLETE` và không coi như không có finding.

### GitHub Actions: skeleton minh họa

```yaml
name: security-quality-gate

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Run approved scanners
        run: |
          # Thay bằng các bước Semgrep + CodeQL đã cấu hình
          # và version-pinned của project.
          echo "Implement approved SAST steps"

  security-gate:
    needs: [sast]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Evaluate approved normalized report
        run: |
          # Report phải được sinh từ nguồn scan đáng tin, có
          # schema, provenance và waiver store đã kiểm chứng.
          # Không dùng raw SARIF/HAR trực tiếp làm PR comment.
          echo "Implement normalized report evaluation"
```

**Quan trọng:** Đây chỉ là **skeleton luồng job**, không phải workflow security-ready. `echo` không thực hiện scan/gate, vì vậy chạy nguyên ví dụ và nhận màu xanh **không được xem là có bảo vệ bảo mật**.

Để triển khai thật phải bổ sung:

- Actions/tool versions pin theo chính sách supply chain.
- Scanners bắt buộc với đúng config và quyền.
- Chỗ tạo, truyền và validate report từ trusted CI runner.
- Baseline/waiver service có quyền truy cập tách biệt và audit.
- Logic gate fail closed, status check được branch protection yêu cầu.
- Vùng artifact restricted và sanitized report publication.
- Full scan/release gating theo lịch, tránh thiếu coverage.
- Unit/integration tests cho chính policy engine.

Không dùng `continue-on-error: true` hoặc `if: always()` rồi tự coi job quét đã PASS; nếu cần thu diagnostic khi FAIL, phải giữ trạng thái lỗi và điều kiện đánh giá rõ.

## 21. Đo tiến độ giảm nợ mà không tạo động cơ gian lận

Nếu KPI chỉ là “số alerts càng ít càng tốt”, người ta có thể tắt rule, bỏ module hoặc suppress hàng loạt. Nên đo **cả chất lượng quét và chất lượng sửa**.

### Bộ chỉ số gợi ý

| Chỉ số | Ý nghĩa | Lưu ý mẫu số |
|---|---|---|
| New violations blocked | Số confirmed new high/critical bị gate ngăn | Theo finding, không theo tool alert |
| Existing confirmed open | Số canonical findings tồn đọng | Loại duplicate; báo accepted risk riêng |
| Fixed verified rate | Findings xác minh fixed / findings đưa vào khắc phục | Phải có test và artifact tương ứng |
| Overdue count | Số finding đã qua SLA còn mở | Theo risk tier và owner |
| Aging distribution | Tuổi 0–30, 31–60, 61–90, >90 ngày | Tính từ first confirmed/first seen theo policy |
| Net new debt | New confirmed + reopened − fixed verified | Không suy từ scanner-only diffs |
| Risk-weighted debt | Điểm nợ theo risk/exposure/age | Chỉ là thước đo nội bộ, có kiểm soát |
| Triage throughput | Findings được phân loại có bằng chứng / kỳ | Không biến FP chưa xác minh thành FP |
| False positive rate | FP có bằng chứng / alerts đã triage | Nếu nhiều untriaged, tỷ lệ có thể gây hiểu sai |
| Scan integrity | Jobs đủ module/rules/roles / jobs phải chạy | Tách scan FAIL/INCOMPLETE |
| Coverage drift | Phạm vi thêm/bớt theo repository/routes | Không coi missing finding là fixed |
| Waiver expiry health | Waivers hết hạn/chưa review | Không auto gia hạn |
| Regression count | Verified fixed findings xuất hiện lại | Gate theo policy |
| Release gate freshness | Thời gian từ lần full scan đạt cuối | Không cập nhật trên scan lỗi |

### Biểu đồ burndown cần có chú thích

```text
Tuần       0    2    4    6    8
Open High  36   34   30   27   22
Fixed     —    2    4    5    5
New High  —    0    0    2    0
Scope     v1   v1   v1   v1   v1
```

Các số là **giả lập**, và `Fixed` trong bảng minh họa được hiểu là số verified fixes của mỗi khoảng thời gian, không cộng ngang bằng với thay đổi total vì có thể có reopen, chuyển loại và triage; một báo cáo thật phải có **bảng hòa giải (reconciliation)** cho tất cả thay đổi.

Nếu rule version hoặc số module thay đổi giữa tuần 6–8, báo biểu đồ có mốc thay đổi detector/scope, hoặc tái tạo chuỗi số liệu trên cùng cấu hình khi khả thi. Không “chữa” biểu đồ bằng cách giấu sự thay đổi.

### Lead indicators và lag indicators

**Lead:** tỷ lệ PR có check đầy đủ, tuổi của finding chưa triage, coverage, tỷ lệ waiver sắp hết hạn, thời gian review.

**Lag:** số confirmed open, số quá hạn, số regression và số incidents. Để quản trị tốt cần cả hai: một dashboard giảm alert nhưng tăng scanner failures là tín hiệu xấu.

## 22. Thay đổi rule, scope hoặc baseline: phải có quản trị chuyển đổi

Khi bật thêm bộ query CodeQL hay Semgrep, nhiều alerts mới có thể xuất hiện. Nếu gate tức thời chặn tất cả như “newly introduced”, developer sẽ coi policy không công bằng. Nếu miễn toàn bộ, chương trình bỏ lỡ lỗ hổng thật.

### Quy trình migration có kiểm soát

1. **Thông báo thay đổi detector:** ruleset version, query pack, model, service/language scope.
2. Chạy song song/so sánh trên **một commit được chọn** nếu công cụ cho phép.
3. Gắn nhãn `NEW_BY_RULE` hoặc `NEW_BY_SCOPE` cho findings xuất hiện do mở khả năng phát hiện.
4. Triage theo risk, không tự cho tất cả là legacy debt hoặc false positive.
5. Với confirmed high/critical reachable, xử lý khẩn theo policy, dù code cũ.
6. Tạo backlog với owner và hạn cho phần đã xác minh, lên lộ trình giảm.
7. Update fingerprints/baseline mapping có audit, không xóa lịch sử.
8. Sau migration, tiếp tục gate chặt cho **newly introduced** theo profile mới.
9. Theo dõi coverage/rule count để biết việc migration có vô tình giảm chất lượng không.

**Không yêu cầu phân loại new-by-rule trước khi evidence xác nhận:** có thể đồng thời có code thay đổi, route mới hoặc policy đổi. Nếu chưa đủ dữ liệu, ghi `ATTRIBUTION_PENDING` và review.

### Chuyển từ report-only sang blocking

Một đội mới triển khai SAST có thể chọn:

- **Observation window:** nhận alerts, triage FP, đo performance và coverage.
- **Warning gate:** phát sinh status/ticket nhưng chưa block một số nhóm theo policy có thời hạn.
- **Enforced gate:** chặn confirmed new high/critical, regression và scan integrity failures.
- **Debt ratchet:** áp ngưỡng giảm dần cho confirmed backlog sau khi đã có inventory/owner.
- **Release risk gate:** kiểm soát critical/overdue/high-risk waivers và full scan freshness.

Đây là lộ trình quản trị, không phải giấy phép bỏ qua confirmed vulnerability nguy hiểm trong giai đoạn thử nghiệm.

## 23. Tình huống thực hành: áp gate cho dịch vụ Java/Spring + SPA

**Hệ thống giả định:** `orders-api` có Spring Boot backend, React frontend, 24 REST operations, ba vai trò `anonymous`, `buyer`, `support`. DAST sử dụng staging cô lập và hai buyer giả thuộc cùng tenant. Repository đã chạy Semgrep trên PR và CodeQL full theo lịch; ZAP passive/guided DAST sau deploy.

### Snapshot ban đầu

| Trạng thái backlog | Số lượng giả |
|---|---:|
| Confirmed Critical | 1 |
| Confirmed High | 18 |
| Confirmed Medium | 42 |
| Needs verification | 11 |
| False positive được phê duyệt | 7 |
| Accepted risk còn hạn | 2 |

**Nhiệm vụ 1 — Chốt policy hai tầng.** Viết bảng PR gate: new confirmed high/critical BLOCK, high unverified review trước merge, existing medium đúng SLA không chặn PR không liên quan. Viết release gate: confirmed critical quá hạn hoặc waiver hết hạn phải escalate/block theo policy, full scan stale không pass.

**Nhiệm vụ 2 — Chuẩn hóa dữ liệu và baseline.** Ghi base/head SHA, ruleset, modules, tool versions, auth role/state và artifact. Giải thích vì sao không thể gọi 11 needs verification là confirmed.

**Nhiệm vụ 3 — Xử lý năm sự kiện.**

| Sự kiện | Quyết định mong đợi |
|---|---|
| PR thêm controller gọi legacy SQL concat | `NEWLY_REACHABLE`, cần đánh giá source-to-sink, chặn khi high confirmed |
| CodeQL query mới bắt code cũ | `NEW_BY_RULE`, triage và quản lý backlog |
| ZAP chỉ thấy 401 sau khi token hết hạn | `SCAN_INCOMPLETE`, không đóng findings |
| Semgrep `innerHTML` nhận constant đã review | Có thể FP; suppression hẹp kèm evidence |
| Finding high từng fixed lại xuất hiện sau refactor | `REGRESSION`, xử lý theo gate |

**Nhiệm vụ 4 — Lập kế hoạch giảm nợ.** Với 18 confirmed high, đề xuất milestones giảm xuống 12 sau 4 tuần, 6 sau 8 tuần và 0/ngoại lệ được phê duyệt rõ sau 12 tuần, theo khả năng thực. Chọn nhóm root cause cho remediation batch: SQL parameterization, centralized authorization, DOM text sinks. Ghi owner, capacity và regression test.

**Nhiệm vụ 5 — Kiểm thử policy logic.** Tạo test cases cho new high, existing medium, expired waiver, missing CodeQL module, ZAP auth failure và parser lỗi. Mọi case có expected `PASS/BLOCK/REVIEW` và reason code; không dùng report chứa token thật.

**Nhiệm vụ 6 — Trường hợp ngoại lệ.** Một service phụ có rủi ro đã xác minh chưa thể sửa ngay. Viết waiver có owner phê duyệt, tác động, scope, biện pháp bù, hạn và trigger review. Nêu vì sao “nhấn dismiss alert” không thay waiver.

**Nhiệm vụ 7 — Báo cáo cuối.** Ghi số findings mới, persisting, fixed verified, reopened, accepted risk, scan integrity, coverage và tiến độ burndown. Gửi summary an toàn qua CI; raw ZAP/SARIF giữ restricted nếu có lý do.

### Mẫu bảng nộp

```yaml
exercise: QUALITY-GATES-002
service: orders-api
environment: isolated-staging
policy_version: security-gate-v1
baseline:
  commit: approved-base-commit
  scanner_versions: to-be-verified
  scope: approved-modules-and-routes
pr_gate:
  new_confirmed_high: BLOCK
  new_unverified_high: REVIEW_REQUIRED
  existing_medium_within_sla: TRACK
release_gate:
  overdue_confirmed_critical: ESCALATE_OR_BLOCK
  scanner_health_failure: BLOCK
backlog:
  high_initial: 18
  high_target_week4: 12
  high_target_week8: 6
  high_target_week12: 0
  owner: service-and-appsec-owners
validation: DESIGN_ONLY
```

Đây là **bài tập thiết kế**; `DESIGN_ONLY` không có nghĩa gate đã chạy thành công hay policy đã được chấp thuận.

## 24. Câu hỏi tự kiểm tra

1. **Tại sao không chặn mọi PR vì tất cả 180 alerts cũ?** Vì gate lỗi mới và backlog management có mục tiêu khác nhau; cần xử lý nợ cũ theo owner/SLA, không vô hiệu quy trình giao hàng.
2. **“Không chặn lỗi cũ” có nghĩa “đã chấp nhận rủi ro” không?** Không. Risk acceptance là quyết định riêng có thẩm quyền, scope và hạn.
3. **Finding chỉ xuất hiện khi CodeQL rule pack đổi có phải PR tạo ra?** Không mặc định; cần phân loại `NEW_BY_RULE` và triage.
4. **Vì sao line number không đủ làm fingerprint?** Refactor có thể đổi dòng mà root cause vẫn còn; cũng có nhiều đường khai thác khác nhau.
5. **Semgrep và CodeQL đều báo một SQLi thì đếm mấy findings?** Phụ thuộc root cause và đường ảnh hưởng; canonical dedupe cần bằng chứng, không đếm cứng theo tool alerts.
6. **Severity HIGH từ scanner có phải confirmed?** Không. Cần nguồn, sink, reachability và điều kiện kiểm chứng.
7. **ZAP trả 401 cho toàn bộ API protected thì gate có pass vì không có alerts?** Không; `SCAN_INCOMPLETE`.
8. **Finding biến mất khỏi report sau khi exclude file có được đánh dấu fixed?** Không; đó là coverage regression.
9. **False positive có giống accepted risk?** Không. FP là alert không đúng trong scope đã xác minh; accepted risk thừa nhận vẫn có rủi ro.
10. **Có thể suppress cả rule để hết nợ nhanh?** Không nên; suppression phải hẹp, có lý do, bằng chứng và review.
11. **Waiver hết hạn có tự gia hạn khi chưa sửa?** Không; phải review/approval theo policy.
12. **SLA của nợ cũ và gate lỗi mới có độc lập hoàn toàn không?** Không. Confirmed critical quá hạn có thể chặn release dù không do PR mới.
13. **Backlog giảm từ 36 còn 20 chỉ vì đổi rule có phải cải thiện thật?** Không thể kết luận nếu scope/detector thay đổi.
14. **Ratchet dùng để làm gì?** Đặt ngưỡng không để chỉ số nợ đã giảm quay tăng, song song với việc xử lý risk theo từng finding.
15. **Một PR author có được tự chỉnh `verification=FALSE_POSITIVE` trong input gate?** Không. Trạng thái/approval phải lấy từ nguồn tin cậy và có audit.
16. **Tại sao phải có gate integrity trước finding count?** Vì tool fail hoặc thiếu scope có thể tạo 0 alert giả.
17. **Một critical được mitigated bằng CSP có tự là fixed XSS không?** Không nếu unsafe output sink vẫn tồn tại; cần sửa root cause.
18. **Một release có thể pass dù còn medium debt?** Có thể theo policy nếu được quản lý đúng hạn và không có vi phạm ngưỡng release.
19. **Số findings mới trong full scan có bằng số lỗ hổng do tuần đó tạo?** Không; có thể do rule/scope/deploy thay đổi.
20. **Bao giờ đánh dấu `FIXED_VERIFIED`?** Sau khi sửa nguyên nhân và xác minh lại trên artifact đúng với scanner/test coverage đầy đủ.
21. **Một waiver `scope_matches=true` do PR tự khai báo có đáng tin không?** Không; phải được tính/kiểm chứng từ hệ thống có quyền và hồ sơ được phê duyệt.
22. **Một báo cáo HAR chứa cookie có nên đưa vào PR comment để thuyết phục reviewer?** Không; dùng summary đã sanitize và restricted reference.
23. **Quality gate xanh chứng minh ứng dụng không có lỗ hổng?** Không; chỉ đạt chính sách trong scope, tools và thời điểm đã kiểm.
24. **Cần đo tiến độ giảm nợ bằng gì?** Confirmed open/overdue, fixed verified, tuổi nợ, risk tier, scanner coverage và changes provenance.

## 25. Checklist triển khai cổng chất lượng và kế hoạch giảm nợ

- [ ] Phân biệt PR/new-code gate với release/full-product risk gate.
- [ ] Định nghĩa rõ `NEWLY_INTRODUCED`, `NEWLY_REACHABLE`, `NEW_BY_RULE`, `REGRESSION` và `PERSISTING`.
- [ ] Baseline có source commit, rule/query versions, tool versions, scope và scanner health.
- [ ] Phân biệt analysis scope với reporting/gating scope.
- [ ] Có schema canonical findings và dedupe được review; không dùng token/PII làm fingerprint.
- [ ] Mỗi finding có risk tier, confidence, root cause, asset, owner, deadline và evidence reference.
- [ ] Critical/high new confirmed và regression bị gate theo policy; high unverified được review có hạn.
- [ ] Existing findings không tự được coi accepted risk vì nằm trong baseline.
- [ ] Confirmed critical/high quá SLA có escalation và có thể block release.
- [ ] False positive có bằng chứng, suppression hẹp và điểm kiểm lại.
- [ ] Waiver có approver được ủy quyền, phạm vi, kiểm soát bù, hạn và trigger review.
- [ ] Waiver hết hạn không tự gia hạn; PR author không tự cấp ngoại lệ.
- [ ] Có kế hoạch giảm backlog theo root cause, capacity, owner và milestones.
- [ ] Ratchet/burndown không giảm giả vì disable rule, mất scope hoặc đổi detector.
- [ ] Semgrep và CodeQL được kiểm tra scan/extraction/query health trước khi quyết định gate.
- [ ] ZAP/DAST có staging cô lập, auth đúng, route/role/state coverage và giới hạn tác động.
- [ ] Scanner thất bại, missing modules, bad baseline hoặc parser lỗi không biến thành PASS.
- [ ] Report chỉ chứa metadata an toàn; raw SARIF/HAR/credentials nằm trong vùng restricted nếu cần.
- [ ] Gate policy được version hóa và có unit/integration tests cho PASS/BLOCK/REVIEW.
- [ ] Branch protection/release pipeline thực sự yêu cầu status check, không chỉ hiển thị dashboard.
- [ ] Finding biến mất không được tự đóng nếu chưa xác minh root cause và artifact mới.
- [ ] Có đo open debt, overdue, verified fixes, regression, false positives và scan freshness.
- [ ] Rule pack/scope migration có review và mapping để không gán nhầm lỗi mới.
- [ ] Báo cáo và dashboard giải thích **vì sao gate ra quyết định**, không chỉ xanh/đỏ.
- [ ] Nội dung đã viết còn chờ QA học thuật riêng; chưa coi tài liệu là chính sách tổ chức đã được phê duyệt.

**Kết luận:** Một cổng chất lượng DevSecOps có giá trị phải thực hiện hai lời hứa cùng lúc: **ngăn đưa thêm rủi ro mới** và **buộc những rủi ro tồn đọng đi theo một kế hoạch giảm thực chất**. Baseline giúp so sánh chứ không cấp quyền bỏ qua; false positive khác accepted risk; và một finding biến mất không đủ để tuyên bố fixed. **Semgrep và CodeQL** giúp tìm và liên kết đường mã nguồn, **ZAP/DAST** giúp xác minh hành vi ở môi trường đang chạy, còn CI/CD đóng vai trò **kiểm tra độ đầy đủ của scan, áp policy, quản lý ngoại lệ và yêu cầu bằng chứng khắc phục**. Khi mỗi finding có owner, thời hạn và kiểm thử hồi quy, hệ thống mới có thể duy trì delivery mà không dùng tốc độ như lý do tích lũy nợ bảo mật vô hạn.
