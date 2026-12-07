# Đánh giá lại baseline sau thay đổi lớn hoặc nâng cấp scanner

## Mục tiêu bài học

Một nhóm DevSecOps đã đưa SAST và DAST vào CI/CD, xây dashboard theo dõi cảnh báo và quy định chỉ chặn những vấn đề **mới**. Sau khi nâng Semgrep, CodeQL hoặc OWASP ZAP, số cảnh báo có thể tăng gấp đôi mặc dù không có commit ứng dụng mới. Ngược lại, số lượng có thể giảm mạnh khi quy tắc bị tắt, database CodeQL thiếu module, ZAP hết hạn session hoặc thư mục nguồn bị loại khỏi phạm vi. Nếu nhóm chỉ nhìn biểu đồ “tổng alerts”, họ có thể gán nhầm lỗi cho developer hoặc tuyên bố chất lượng đã cải thiện trong khi **mất khả năng phát hiện**.

Đây là vấn đề **đánh giá lại baseline**: xác định cái gì được so sánh, điều kiện nào đã thay đổi, có còn đủ độ phủ không, những findings nào thực sự mới được **đưa vào mã**, những findings nào chỉ **mới được scanner nhận ra**, và lúc nào được chấp nhận một baseline mới.

Bài thuộc chương **Tối ưu vận hành** của module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt **SAST với DAST**, đọc và xác minh lỗ hổng trong mã và ứng dụng đang chạy, đưa **Semgrep, CodeQL và OWASP ZAP** vào CI/CD. Nội dung ở đây tập trung vào tính **ổn định, tính so sánh được, bằng chứng triage và quản trị thay đổi** trong hoạt động bảo mật liên tục.

Sau bài học, bạn có thể:

- Phân biệt **finding baseline**, **comparison reference**, **new-code baseline**, **coverage baseline** và **risk backlog**.
- Nhận diện các sự kiện bắt buộc **re-baseline review**: nâng scanner/engine, rule pack, query library, framework, ngôn ngữ, kiến trúc, auth, API và phạm vi.
- Tạo **run manifest** gắn source revision, scanner versions, ruleset, scope, users, fixtures, coverage, status và provenance.
- Thiết kế so sánh **old-vs-new trên cùng mã**, **same scanner trên old-vs-new code**, tránh lẫn thay đổi công cụ với thay đổi sản phẩm.
- Phân loại **newly introduced**, **newly detected**, **persistent**, **resolved by fix**, **disappeared by detection change** và **inconclusive**.
- Xử lý **fingerprint, rule ID, file rename, source–sink path, duplicate và result format** khi so findings.
- Đo **coverage, precision, recall trên mẫu có nhãn, scan time, reviewer load và regression risk**.
- Phân biệt **false positive**, **accepted risk**, **suppressed finding** và **unverified disappearance**; bảo vệ lịch sử quyết định.
- Dùng **shadow → warn → enforce** để nâng scanner có kiểm soát mà không làm tê liệt phát hành.
- Thiết kế CI/CD gate **fail-safe khi scan thiếu, timeout, authentication hỏng hoặc evidence không khớp**.

## 1. “Baseline” có ít nhất năm nghĩa — phải ghi rõ đang nói loại nào

Từ **baseline** thường bị dùng chung cho nhiều thứ khác nhau. Đây là nguồn gốc của nhiều quyết định sai.

| Loại | Câu hỏi mà baseline trả lời | Ví dụ | Không đồng nghĩa |
| --- | --- | --- | --- |
| **Finding baseline** | Những findings nào đã được ghi nhận ở thời điểm tham chiếu? | Danh sách issues đã triage từ đợt quét trước | “Tất cả đều an toàn/được phép bỏ qua” |
| **Comparison reference** | Dùng commit/run/branch nào để so lần mới? | Commit C0, report R0 trên main | Ngày quét gần nhất bất kỳ |
| **New-code baseline** | Thế nào là mã mới theo sản phẩm/policy? | SonarQube reference branch, previous version | Cùng một thứ với risk backlog |
| **Coverage baseline** | Những module/role/endpoint/rules nào bắt buộc được kiểm tra? | Java + JS; USER-A + USER-B; 20 API operations | Số lượng cảnh báo |
| **Risk/exception baseline** | Những rủi ro tồn đọng nào đã có owner, quyết định và hạn? | Finding F12 accepted tới ngày phê duyệt hết hạn | Tự động suppression vĩnh viễn |

Ngoài ra còn **performance baseline**: thời gian scan, CPU/RAM, số request DAST, thời gian reviewer triage. Đây là chỉ số vận hành hữu ích nhưng **không được dùng thay baseline bảo mật**.

### Ví dụ cùng từ “baseline” nhưng hành động khác nhau

- “Chạy Semgrep diff từ **main**” nói về **comparison reference**.
- “Bỏ chặn 50 findings lịch sử đã review” nói về **finding/risk baseline**.
- “SonarQube New Code theo reference branch” nói về **new-code baseline** theo cách tính của SonarQube.
- “ZAP phải đăng nhập hai user và kiểm tra đủ 12 operations” nói về **coverage baseline**.

**Quy tắc làm việc:** mọi báo cáo phải ghi loại baseline, **version/ID** và chính sách đang dùng. “Đã cập nhật baseline” mà không nêu loại nào là một thay đổi khó kiểm toán.

## 2. Tại sao thay đổi lớn có thể khiến kết quả “trôi”?

Một finding xuất hiện trong báo cáo có thể phụ thuộc nhiều biến:

\[
\text{Observed findings} =
f(\text{source},\ \text{scanner},\ \text{rules},\
\text{configuration},\ \text{coverage},\
\text{runtime state},\ \text{normalization})
\]

Biểu thức trên mô tả quan hệ khái niệm, **không phải một công thức xác suất hay tính toán chuẩn**.

### Những yếu tố thường làm thay đổi kết quả

| Biến | Ví dụ thay đổi | Có thể gây gì? |
| --- | --- | --- |
| **Source revision** | Refactor controller, đổi query SQL | Có finding thật mới hoặc lỗi được sửa |
| **Scanner engine** | Nâng Semgrep/CodeQL/ZAP | Parser, dataflow, báo cáo và finding locations khác |
| **Rules/query suite** | Thêm rule, đổi severity/source/sink | New detections dù mã không đổi |
| **Framework/dependency** | Spring Security/ORM/API version đổi | Models hoặc hành vi thực thay |
| **Build/extraction** | CodeQL chuyển build mode, thiếu module | Missing/false-negative coverage |
| **Scope/exclusions** | Bỏ src/legacy khỏi scan | Alerts giảm giả |
| **Authentication/roles** | ZAP token USER-A hết hạn | Private API không được kiểm thử |
| **API/fixture state** | ID không tồn tại, staging mới seed | Request 404/409, mất valid baselines |
| **Report format/fingerprints** | SARIF khác schema/normalizer | Duplicate, “new alerts” giả |
| **Gate/baseline policy** | Đổi severity threshold/new-code definition | CI pass/fail thay dù findings giữ nguyên |

Một báo cáo **0 findings** sau nâng scanner chỉ đáng tin khi **required analysis đã hoàn tất**. Nếu scanner bị lỗi hoặc scope giảm, giá trị đúng có thể là **UNKNOWN / INCOMPLETE**, không phải **zero**.

## 3. Những sự kiện cần kích hoạt đánh giá lại baseline

Không phải mọi commit đều cần dự án re-baseline toàn bộ. Nhưng phải định nghĩa rõ **change triggers** và chủ sở hữu.

| Thay đổi | Mức xem xét đề xuất | Nội dung phải rà |
| --- | --- | --- |
| Nâng major/minor scanner engine | Đầy đủ | Parser, detection semantics, output, performance, duplicate |
| Đổi ruleset/query pack/Quality Profile | Đầy đủ nếu ảnh hưởng bảo mật | IDs, coverage, severity, dataflow, suppressions |
| Bật/tắt rule nhạy cảm | Security review bắt buộc | False negatives, owner, rollback |
| Thêm ngôn ngữ/framework | Mở rộng coverage baseline | Parser/extractor, new modules và test fixtures |
| Refactor lớn/chuyển monorepo | Đầy đủ theo scope tác động | File mapping, module inventory, build, source–sink |
| Đổi kiến trúc auth/gateway/tenants | Ưu tiên cao | Roles, login, session, object authorization, DAST fixtures |
| Thêm API/GraphQL schema/route | Mở rộng DAST inventory | Methods, parameters, role matrix, side effects |
| Di chuyển staging hoặc đổi image/container | Runtime preflight | Deployment identity, DNS/TLS, URLs, downstream mocks |
| Thay định nghĩa New Code/Quality Gate | Governance review | Baseline period, PR/branch scope, blockers, SLA |
| Chuyển GitHub CodeQL default↔advanced setup | Governance + technical review | Analysis origin, languages, suites và stale configurations |
| Đổi công cụ báo cáo/dedup | Review reconciliation | Fingerprints, issue mapping, duplicates và dispositions |
| Nhiều false positives hoặc runtime tăng đột ngột | Targeted evaluation | Precision/recall, resource budgets, parser/errors |

**Ngưỡng “major change”** không chỉ do số dòng diff. Một thay đổi vài dòng ở **authorization middleware** có thể đòi đánh giá lại ma trận quyền nhiều hơn refactor UI hàng nghìn dòng. Ngưỡng phải phản ánh **trust boundary và business impact**.

## 4. Nguyên tắc cốt lõi: tách “đổi mã” khỏi “đổi bộ phát hiện”

Để tìm nguyên nhân kết quả thay đổi, dùng hai chiều so sánh độc lập:

1. **Giữ mã không đổi, đổi scanner/ruleset**: đo ảnh hưởng của **công cụ**.
2. **Giữ scanner/ruleset không đổi, đổi mã**: đo ảnh hưởng của **code changes**.

~~~mermaid
flowchart LR
    A["Code C0 + Scanner S0"] -->|"Đổi scanner, giữ code C0"| B["Code C0 + Scanner S1"]
    A -->|"Đổi code, giữ scanner S0"| C["Code C1 + Scanner S0"]
    B -->|"Đổi code, giữ scanner S1"| D["Code C1 + Scanner S1"]
    C -->|"Đổi scanner, giữ code C1"| D
~~~

| Lần chạy | Source | Tool/rules | Giải thích |
| --- | --- | --- | --- |
| **R00** | C0 | S0 | Baseline cũ |
| **R01** | C0 | S1 | Phát hiện thay đổi do scanner |
| **R10** | C1 | S0 | Phát hiện thay đổi do source theo scanner cũ |
| **R11** | C1 | S1 | Kết quả mục tiêu sau nâng cấp |

So **R00 → R01** giúp tìm **newly detected** khi mã cũ không đổi. So **R01 → R11** giúp đánh giá sự thay đổi mã dưới **cùng bộ phát hiện mới**. So **R00 → R10** cũng giúp truy vết regression dưới scanner cũ. Không buộc mọi tổ chức phải chạy đủ bốn ô cho mỗi PR; nhưng với **nâng cấp quan trọng** nên thử dual-run/quadrant để kết quả có thể giải thích.

### Giới hạn của phép so sánh

Ngay cả khi code không đổi, kết quả có thể khác do **không xác định nguồn tài nguyên, timeout, network, authentication, fixtures hoặc build cache**. Phải giữ các yếu tố này tương đương hoặc ghi khác biệt rõ ràng trước khi quy nguyên nhân cho scanner.

## 5. Trước khi so sánh, định nghĩa “tương đương” ở từng lớp

| Lớp | Điều phải khóa/đối chiếu | Nếu khác thì sao? |
| --- | --- | --- |
| **Repository** | Repo ID, commit SHA, branch, submodules, generated code | Không thể khẳng định code giống nhau |
| **Build** | JDK/Node, dependency lock, build mode, generated sources | AST/dataflow database khác nhau |
| **Scanner** | Product, edition, version, image digest | So sánh không còn một biến |
| **Rules** | Rule pack/query pack IDs, revisions, config, severity policy | Tập detection thay đổi |
| **Scan scope** | Include/exclude, paths, languages, files, modules | Finding count không có cùng mẫu số |
| **DAST target** | Host, artifact digest, API version, gateway, feature flags | Runtime behavior có thể khác |
| **DAST identity** | Principal, role, tenant, token lifecycle | Route coverage không đồng nhất |
| **DAST state** | Fixture dataset, object ownership, permitted methods, cleanup | Request hit business path khác |
| **Budgets** | Timeout, max requests, concurrency, rate | Scan có thể dừng sớm |
| **Result parser** | SARIF/JSON schema, normalization/dedup version | Số alerts thay do cách đếm |

**Không cố ép hai lần quét vốn không tương đương thành một “before/after improvement”.** Nếu một trường quan trọng thiếu hoặc khác ngoài ý định, đánh dấu **NOT_COMPARABLE** hoặc so ở lớp có thể đối chiếu rồi ghi limitations.

### Quy tắc rất thực tế

- SAST: ít nhất **same source, same scan root, same languages/modules**.
- DAST: ít nhất **same deployment/role/route/fixture states**, hoặc có bảng mapping được review khi chủ đích thay đổi.
- Báo cáo: phải biết **có bao nhiêu phần không được phân tích**, không chỉ bao nhiêu issues.

## 6. Baseline là ảnh chụp có provenance, không phải tập “bỏ qua mãi mãi”

Để tái hiện một baseline, cần lưu **artifact và chứng từ nguồn gốc**.

### Manifest nội bộ minh họa

~~~yaml
# Đây là schema của đội DevSecOps, KHÔNG phải config native Semgrep/CodeQL/ZAP.
baseline_snapshot:
  schema_version: "example-v1"
  baseline_id: "sec-baseline-demo-2026-12"
  scope_id: "orders-service-full"
  source_revision: "C0-example-commit"
  deployment_digest: "example-staging-image-42"
  created_by: "appsec-maintainer"
  approved_by: "security-approval-owner"

  sast:
    semgrep:
      tool_version: "semgrep-pinned-version"
      rule_pack_digest: "reviewed-semgrep-rules-digest"
      mode: "full-scan"
    codeql:
      cli_version: "codeql-pinned-version"
      query_pack_digest: "reviewed-codeql-pack-digest"
      database_build_mode: "approved-build"
      required_languages: ["java-kotlin"]
      required_modules: ["orders-api", "shared-auth"]

  dast:
    tool: "OWASP ZAP"
    tool_version: "zap-pinned-version"
    scan_profile: "approved-passive-profile"
    base_url: "https://staging.example.test"
    required_principals: ["qa-user-a", "qa-user-b"]
    fixture_version: "synthetic-orders-v3"
    required_operations: 12

  evidence:
    raw_reports: "restricted://security-baselines/demo/reports"
    scan_manifest: "restricted://security-baselines/demo/scan-status"
    triage_register: "restricted://security-baselines/demo/decisions"
    checksum_manifest: "restricted://security-baselines/demo/checksums"

  validity:
    created_after_successful_scans: true
    required_scope_complete: true
    review_expires_on: "example-defined-review-date"
~~~

Đây là **mẫu dữ liệu tổng hợp**, không phải báo cáo thật. Những giá trị như **example-defined-review-date** phải được thay bằng ngày/hạn hợp lệ nếu đội dùng trường đó trong schema thực.

### Cần lưu cùng manifest

- Scanner **raw JSON/SARIF/HTML** theo chính sách nội bộ, không chỉ screenshot dashboard.
- Thông tin **run ID, CI job, source revision, deployment version**.
- Rules/query suite/config, include/exclude, parser errors và skipped files.
- Findings đã được triage cùng **owner, căn cứ, timestamp và expiry**.
- Evidence **scan hoàn tất** và coverage; thông tin auth/fixtures đã redacted.
- Version của **normalizer/matcher** nếu dashboard có quy tắc dedup riêng.
- Quyền truy cập/retention của reports vì code snippets, URLs và token có thể nhạy cảm.

**Baseline không nên bị ghi đè khi tạo lần mới.** Hãy lưu R0 bất biến, tạo R1 riêng và ghi **transition decision** R0→R1. Việc “reset baseline” để làm biến mất cảnh báo lịch sử là sai mục tiêu quản trị.

## 7. Giai đoạn A — Đóng băng trạng thái cũ trước thay đổi

Trước khi nâng scanner hoặc merge thay đổi lớn:

1. Ghi **commit C0**, đường build/deploy và scan root.
2. Ghi **scanner S0**, phiên bản/edition, ruleset/query pack, config và các công cụ phát hiện liên quan.
3. Chạy **full scan hoặc profile đại diện** với coverage/timeout theo policy; không tự xem một PR diff-only scan là full baseline.
4. Xác minh **scanner status** và report có kết quả thực từ đúng CI run.
5. Chụp danh sách **files/modules/API operations/roles** trong scope.
6. Đóng băng **findings + dispositions + exception expiry + owner** ở R0.
7. Lưu công thức tính metrics, cách dedup, identity matching và phạm vi báo cáo.
8. Phân công reviewer/approver cho đợt đánh giá lại.

### Khi baseline cũ vốn đã không đủ coverage

Ví dụ source có 3 module nhưng CodeQL chỉ trích xuất 2 module, hoặc ZAP luôn 401 ở 4 API. Không được chữa bằng cách tuyên bố R0 **COMPLETE** rồi so R1. Ghi:

~~~text
R0 baseline status = INCOMPLETE
Known gap          = billing-adapter not extracted
Unknown findings   = not zero
Action             = fix coverage gap, preserve R0 as historical evidence
~~~

Có thể dùng R0 như **mốc lịch sử có hạn chế** trong một phép so cục bộ, nhưng không dùng nó để chứng nhận chất lượng toàn bộ scope.

## 8. Giai đoạn B — Chuẩn hóa kết quả thành “observation” có định danh

Các công cụ có nhiều cấu trúc dữ liệu:

- **Semgrep**: rule ID, file/start/end, message, metadata và kết quả/trace tùy rule.
- **CodeQL**: query ID, primary location và source–sink paths khi query dạng path-problem; SARIF có thể có fingerprints.
- **ZAP**: alert ID/plugin ID, method/URL/parameter, request/response và risk/confidence tùy report.
- **SonarQube**: project/branch, rule/issue identity, quality, review/false positive/accepted status và new-code context.

Muốn đối chiếu tổng quan, có thể chuyển về **một observation schema nội bộ**, nhưng **không xóa dữ liệu gốc**:

~~~yaml
normalized_observation:
  observation_id: "normalized-demo-0042"
  tool: "CodeQL"
  raw_tool_ref: "restricted://runs/R01/sarif/result-42"
  rule_id: "java/example/sql-flow"
  source_revision: "C0-example-commit"
  primary_location:
    file: "src/main/java/example/OrderController.java"
    line: 87
    symbol: "searchOrders"
  weakness_family: "CWE-89"
  source_sink:
    source_summary: "HTTP query parameter"
    sink_summary: "dynamic SQL execution"
  status:
    scanner_observed: true
    scan_completed: true
    triage_verdict: "needs-information"
  correlation:
    root_cause_candidate: "orders-search-dynamic-sql"
    match_confidence: "medium"
    human_review_required: true
~~~

Đây chỉ là **schema minh họa**, không phải output native. Trường **CWE-89** là nhãn họ lỗ hổng mô tả ví dụ SQL injection, **không khẳng định một kết quả CodeQL thật**. Muốn trace về bằng chứng, luôn giữ **raw_tool_ref** và original rule/version.

### Chuẩn hóa những gì và giữ nguyên những gì?

| Chuẩn hóa để so | Vẫn phải lưu nguyên bản |
| --- | --- |
| Tên repository, đường dẫn đã chuẩn hóa | Raw relative/absolute paths |
| Tool/rule/query identifiers | Tool-specific metadata, confidence |
| Severity theo một taxonomy có version | Severity gốc của từng tool |
| Source/sink summary, method/path | Full path/trace và HTTP evidence |
| Issue/root-cause relationship | Original issue ID và review history |
| Scan completion/scope | Build/parser/auth warnings |

**Không ép hai tools có cùng CWE thành một issue.** Một API có thể có hai root causes cùng CWE, hoặc một root cause gây nhiều alerts/paths. Việc gộp là **kết luận triage**, không phải phép nối chuỗi CWE.

## 9. Giai đoạn C — Matching findings: đừng chỉ dựa vào file và dòng

Sau refactor hoặc nâng scanner:

- File **đổi tên** nhưng điểm yếu không đổi.
- AST parser đặt primary location ở **sink** thay vì source.
- Rule ID được đổi dù semantics tương đương.
- Một finding được tách thành **nhiều dataflow paths**.
- Một phiên bản mới có thể gộp nhiều paths thành **một alert**.
- HTTP endpoint đổi prefix nhưng xử lý cùng operation.
- ZAP có thể đổi alert rule/plugin ID hoặc reporting format.

Vì vậy fingerprint của từng tool **có ích nhưng không bảo đảm tương thích giữa phiên bản/cấu hình**.

### Chiến lược nhiều cấp

1. **Exact native match**: cùng tool/config/rule ID/fingerprint, cùng source/deploy context.
2. **Source location mapping**: hỗ trợ rename/move cùng symbol hoặc sink code.
3. **Semantic similarity**: source–sink pair, weakness family, API method/path, parameter.
4. **Root-cause review**: con người xác định đó là cùng nguyên nhân, split hay duplicate.
5. **Manual unresolved**: không tìm được tương quan đủ mạnh, giữ **UNMATCHED/NEEDS_REVIEW**, không tự gán new/fixed.

### Bảng ví dụ

| R0 | R1 | Match | Diễn giải đúng |
| --- | --- | --- | --- |
| SQL flow ở OrderController.java:80 | SQL flow ở OrderController.java:102 | Same source–sink/code sau thêm dòng | **Persistent** |
| Runtime.exec ở Runner.java | Không còn, code đã dùng API cố định | Có diff sửa + test | **Resolved by fix** sau xác minh |
| Không báo một sink ProcessBuilder | R1 có finding nhờ rule mới | C0 không đổi, S1 nâng rule | **Newly detected** |
| Issue F10 | Hai paths F10a/F10b cùng sink | Cùng root cause | **Split/deduplicated**, không gọi 2 lỗi mới |
| F12 biến mất | Directory bị exclude | Scope không bằng nhau | **Coverage loss**, không gọi fixed |
| API alert trên USER-A | R1 token là anonymous | Principal khác | **Not comparable** |

## 10. Giai đoạn D — Phân loại kết quả theo nguồn gốc, không theo màu UI

Một hệ thống nội bộ nên có các trạng thái phân loại:

| Nhãn | Điều kiện | Hành động |
| --- | --- | --- |
| **PERSISTENT** | Cùng root cause còn ở R0/R1 | Tiếp tục theo owner/SLA |
| **NEWLY_INTRODUCED** | Code/deploy mới tạo root cause, bằng chứng cùng detector | Fix theo gate |
| **NEWLY_DETECTED** | Root cause đã có ở C0, S1/rule mới phát hiện | Triage rủi ro tồn đọng, không đổ cho PR |
| **VERIFIED_FIXED** | Root cause được sửa và regression evidence xác nhận | Đóng với commit/test/deploy |
| **DISAPPEARED_UNVERIFIED** | R1 không còn alert nhưng chưa chứng minh sửa | Điều tra model/rule/scope/coverage |
| **RECLASSIFIED** | Severity/type/issue group đổi | Review chính sách, không đếm gộp |
| **SPLIT_OR_MERGED** | Một finding thành nhiều hoặc ngược lại | Mapping root causes và dedup |
| **NOT_COMPARABLE** | Code/scan scope/role/fixture khác không kiểm soát được | Re-run có điều kiện tương đương |
| **INCOMPLETE** | Parser/DB/auth/scan phase lỗi/timeout | Fail-safe, không gán 0 findings |

### Hai cụm từ phải dùng chính xác

- **Newly introduced** = có **thay đổi hệ thống** làm xuất hiện vấn đề, phải có evidence đối chiếu source/deployment.
- **Newly detected** = vấn đề có thể **đã tồn tại** nhưng đến nay mới bị scanner/rule mới nhận ra.

Một **issue mới trong UI** không tự chứng minh developer **mới đưa lỗi vào code**. Sự kiện nâng scanner có thể làm hàng trăm findings cũ xuất hiện ở một timestamp.

## 11. Ví dụ số học: chỉ xem “100 → 122 alerts” là chưa đủ

Giả sử cả hai lần chạy dùng **cùng C0, cùng module/languages và config đã kiểm chứng**, chỉ nâng một rule pack từ S0 sang S1.

~~~text
R00 (C0, S0): 100 raw findings
R01 (C0, S1): 122 raw findings

Sau matching và review:
  82 raw findings tương ứng cùng root cause cũ
  18 findings cũ mất vị trí hoặc thay cách nhóm
  40 findings mới trong output S1

Triage 40 output-new:
  26 true positives nằm trong code cũ (newly detected)
  9 false positives theo rule contract
  5 needs information
~~~

**Không tự kết luận** có **40 lỗ hổng mới do developer tạo**, vì code C0 không đổi. Cũng không tự kết luận **26 là 26 risk items độc lập** trước khi dedup root causes. Mười tám findings “mất” cần kiểm tra **fixed?** (không thể do source sửa vì source giữ nguyên), **rule disabled, matching changed, loss coverage** hoặc false positives được loại đúng.

### Chỉ số sau triage

Trong **40 output-new đã được phân loại**, precision quan sát trên **35 ca đã được kết luận** là:

\[
\text{Precision}_{\text{reviewed output-new}} =
\frac{26}{26+9} \approx 74.3\%
\]

Năm ca chưa rõ **không được tính TP hoặc FP**; phải công bố **reviewed denominator = 35/40**, không ghi precision toàn bộ scanner = 74,3%. Đây chỉ là dữ liệu giả định, không phản ánh chất lượng Semgrep/CodeQL thực tế.

## 12. Semgrep: so sau nâng engine, registry rules hoặc custom rule pack

Kết quả Semgrep chịu ảnh hưởng bởi **phiên bản engine**, **rule YAML/registry revision**, ngôn ngữ parser, khả năng taint analysis theo edition, ignore files và cách quét full/diff.

### Chuẩn bị hồ sơ kiểm tra

| Thành phần | Cần pin/ghi nhận |
| --- | --- |
| Scanner | Version và edition/engine |
| Rules | Config file(s), commit/digest của custom rules, registry ruleset nếu dùng |
| Modes | **scan** hay **ci**, full vs diff-aware, gating policy |
| Source | Commit SHA, repository root, submodules |
| Scope | Include/exclude, .semgrepignore, rule-specific path filters |
| Report | Raw JSON/SARIF, tool status, parse errors |
| Review | Rule intent, suppressed findings và expired exceptions |

### Quy trình A/B nâng rule

1. Chạy **S0** và **S1** trên **cùng C0** với scan scope tương đương.
2. Kiểm tra **tool errors và file coverage** trước khi so số alerts.
3. So rule IDs được bật/tắt, renamed, source/sink/sanitizer changes.
4. So output và triage **newly detected, FP, persistent, unverified disappearance**.
5. Chạy **positive/negative rule tests** cho custom rules; giữ fixtures cũ.
6. Đo **reviewer cost, runtime** và khả năng phát hiện những lỗ hổng đã biết.
7. Với changed source **C1**, so **S1(C0) vs S1(C1)** để gắn issue do code mới.

### Có thể dùng diff-aware scan, nhưng đừng đánh đồng với full scan

Ví dụ:

~~~bash
# Minh họa trên Git repo có đủ lịch sử và baseline commit hợp lệ.
# Tham số/behavior phụ thuộc Semgrep CLI đã pin.
semgrep scan --config ./security/semgrep-rules \
  --baseline-commit origin/main \
  --json --output semgrep-pr-diff.json

# So riêng một full scan có profile nhất quán.
semgrep scan --config ./security/semgrep-rules \
  --json --output semgrep-full.json
~~~

**Không chạy các lệnh này như kết quả thật của bài học**: chúng minh họa hai chế độ quan sát. Diff-aware phụ thuộc Git history/merge base, rule semantics và phiên bản. **Không sử dụng PR-only/diff-only report để tuyên bố module cũ được full-scan**; giữ một lịch deep/full scan theo policy.

Nguồn tham khảo cho cơ chế Semgrep CI/diff-aware và versioning: [Semgrep CI documentation](https://semgrep.dev/docs/semgrep-ci/overview) và [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference).

## 13. CodeQL: database, extractor, query pack và source–sink models

Sau nâng CodeQL, số findings có thể đổi vì:

- **CodeQL CLI/extractor** trích xuất AST/bytecode khác.
- **Query pack/suite** thêm hoặc thay rules, library dataflow.
- Mô hình **source/sink/sanitizer** mới tăng khả năng thấy đường liên hàm.
- Build mode hoặc dependencies khác làm **CodeQL database** khác.
- Module/language không được phân tích, build failed/partial.
- Query metadata, path location hoặc SARIF fingerprints thay đổi.

### Phân biệt ba loại thay đổi

1. **Detection improvement:** S1 nhận ra đường source–sink vốn có ở C0.
2. **Detection regression:** S1 không còn nhận ra ca đã xác minh trên C0.
3. **Report presentation change:** cùng root cause nhưng location/path/duplicate đổi.

### Ví dụ

~~~text
Code C0:
  request.getParameter("name")
     → customValidationHelper(name)
     → SQL execution wrapper

CodeQL Q0:
  Không có model cho wrapper, no finding

CodeQL Q1:
  Bổ sung model source/sink/flow step
  Báo dataflow path ở đúng C0

Kết luận:
  NEWLY_DETECTED ở code cũ.
  Không đủ cơ sở gán NEWLY_INTRODUCED.
~~~

**Cần kiểm tra đường đi và wrapper implementation**: một flow do model mới tạo vẫn có thể là false positive. Nếu query mới báo rộng vì mô hình coi mọi helper là source, đừng mặc định mọi finding là TP.

### Những kiểm tra bắt buộc sau nâng CodeQL

- Database chứa **tất cả modules/languages** và build outputs yêu cầu.
- Queries compile và **query tests** đạt trên bộ fixtures có nhãn.
- Query **path-problem** có source–sink steps đủ cho review khi có.
- Không có parser/extractor failures bị ẩn trong exit code/dashboard.
- Nếu nhiều configurations upload SARIF vào GitHub, không đếm **alerts trùng hoặc stale** thành issue mới.
- Đọc đúng **source branch/commit** và analysis origin; không gán alert UI đã cũ thành issue của code mới.

Tham khảo: [GitHub Docs — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) và [Troubleshooting different results](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/results-different-than-expected).

## 14. OWASP ZAP: baseline cảnh báo và baseline độ phủ là hai thứ khác nhau

Trong ZAP, cụm **Baseline Scan** còn là tên một **packaged scan** cụ thể. Theo tài liệu chính thức, **zap-baseline.py** sẽ **spider target trong một khoảng thời gian** rồi xử lý **passive scanning** trên các messages đã thu thập; nó **không chạy Active Scan** theo cách của Full Scan. Nhưng spider/import **vẫn tạo HTTP traffic**, có thể gây tải hoặc side effects nếu ứng dụng có GET sai semantics. Vì thế, ngay cả Baseline Scan cũng **phải có quyền kiểm thử và scope**.

Phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **ZAP Baseline Scan** | Tên một workflow/script dùng spider + passive observations |
| **Finding baseline của ZAP** | Những alerts đã được lưu/triage từ một lần chạy |
| **DAST coverage baseline** | Những routes/methods/roles/fixtures bắt buộc đạt requests hợp lệ |
| **Change baseline cho release** | Deployment/spec/identity phiên bản nào làm đối tượng so |

Một lần **ZAP Baseline Scan 0 alerts** không có nghĩa “không còn lỗ hổng”, càng không chứng minh active checks đã được thực hiện.

### Những biến cần giữ khi so ZAP R0/R1

- ZAP version, add-on versions, passive/active scan rules và scan policy.
- Context include/exclude, Sites Tree, base URL, redirects, scope.
- Cách khám phá: Spider, Ajax Spider, Client Spider, OpenAPI import, API-test proxy traffic.
- Credentials, login method, session refresh, principal/role và tenant.
- Dataset/fixture IDs, API schema, valid-baseline behavior, feature flags.
- Request/time/rate budgets, 429/5xx/timeout, unexpected side effects.
- Report format, alert IDs, severity/confidence và false-positive filters.

### Ví dụ cảnh báo giảm vì mất authentication

~~~text
R0 ZAP (USER-A authenticated):
  12 API operations required
  12 valid baseline operations
  8 security-tested operations
  7 alerts

R1 ZAP sau nâng tool:
  12 API operations imported
  4 valid baseline operations
  3 security-tested operations
  1 alert
  Authentication logs: token expired, private API 401

Sai: "Đã giảm 6 alerts — phiên bản ZAP mới tốt hơn."
Đúng: "INCOMPLETE_AUTH/COVERAGE. Chưa so sánh tương đương."
~~~

Độ phủ không chỉ là **số URLs**. Với API bảo vệ theo quyền, đơn vị hợp lý có thể là **operation × principal × resource ownership × state**.

### Lệnh tham khảo với Baseline Scan, chỉ ở target đã duyệt

~~~bash
# Ví dụ Linux shell, hostname hư cấu, chỉ sử dụng trong môi trường thử nghiệm.
# ZAP tạo traffic spider dù không chạy Active Scan.
docker run --rm \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test
~~~

Đây **không phải lệnh đã chạy trong bài** và tag **stable** có thể trôi giữa các runs; ở CI thật pin image **digest đã review**, cấu hình context/auth/egress, time budget và artifacts. Không giả định mọi API chịu được spider hoặc không có side effect. Với automated scans phức tạp, **ZAP Automation Framework** cho phép mô tả jobs và điều kiện thực thi rõ hơn.

Tham khảo: [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/), [ZAP Docker scans](https://www.zaproxy.org/docs/docker/) và [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/).

## 15. Nâng ZAP Active Scan: so ruleset chưa đủ nếu requests không tương đương

**Active Scan** có thể thay input và thực hiện requests với tác động lớn hơn passive analysis. Khi nâng add-on/rule pack:

1. Không chạy trước trên production chỉ để “lấy baseline mới”.
2. Dùng **staging cô lập, synthetic fixtures, network allowlist và scope được ký duyệt**.
3. Xác minh **operation inventory** và requests nền hợp lệ trước khi active.
4. So scan rule IDs, alert threshold, active scan policy, configuration và phiên bản add-ons.
5. Giới hạn **RPS, concurrency, max requests/time, stop on 429/5xx**.
6. Chỉ chạy với operations **an toàn để thử lặp**, xác định destructive exclusions và cleanup.
7. Kiểm tra scanner không tự chuyển sang principal khác, mất auth hoặc redirect ngoài host.
8. So kết quả trên **cùng target image, cùng identity/fixture**, nếu không thì ghi **NOT_COMPARABLE**.

### Hệ quả khi thay cách xác thực

Nếu lần cũ dùng cookie USER-A và lần mới dùng token ADMIN, hai lần scan không cùng quyền. Một finding vốn chỉ reachable bởi ADMIN có thể xuất hiện ở R1 nhưng không vì scanner mới mạnh hơn. Ngược lại, thiếu token USER-A có thể khiến private routes đều bị 401.

**Auth success phải được xác minh bằng principal/role và valid response**, không chỉ một status 200 có thể là HTML login page.

## 16. Burp Suite/DAST khác: session macro, recorded login và workflow state

Nếu đội dùng Burp Suite để bổ sung ZAP, baseline phải phản ánh **mode và trạng thái phiên**:

- **Repeater/Intruder:** session handling rules, cookie jar và macros có thể thay request trong phạm vi đã cấu hình.
- **Scanner crawl-driven:** dùng application login/recorded login theo edition/mode; không mặc định macro Repeater sẽ chạy giống nhau khi scanner crawl.
- **Multi-step workflow:** draft/order phải ở trạng thái đúng; token/nonce phải thuộc đúng session/operation.
- **Role/tenant tests:** USER-A và USER-B cần dữ liệu sở hữu khác nhau, không dùng chung session.

Một thay đổi login flow (SSO, MFA, CSRF rotation) là một **coverage-impacting change** dù không sửa scanner. Khi đánh giá lại baseline, phải test **authenticated paths** và xác định request đã tới business handler, không chỉ thấy sites/crawl count.

### Ví dụ hai lần quét không tương đương

| R0 | R1 | Kết luận |
| --- | --- | --- |
| USER-A, draft CREATED, nonce hợp lệ | USER-A, draft PREVIEWED, nonce đã tiêu thụ | Khác business state; không so security behavior |
| Scanner có recorded login thành công | Scanner chỉ anonymous | Coverage loss |
| Repeater tự refresh cookie | Scanner crawl không có app login | Khác mode; không suy cùng session logic |

## 17. SonarQube New Code baseline không phải finding allowlist

SonarQube dùng **New Code definition** để xác định phần mã nào được coi là mới hoặc được sửa và áp dụng **Quality Gate** theo cấu hình. Các lựa chọn có thể gồm **previous version, number of days, specific analysis, reference branch**, tùy sản phẩm/phiên bản/edition.

**Đừng nhầm:**

- **SonarQube New Code definition**: cách xác định “new code” cho báo cáo/gate.
- **Finding baseline** của đội AppSec: sổ issues và dispositions.
- **Risk acceptance**: quyết định chấp nhận rủi ro có thẩm quyền/hạn.

### Vì sao đổi New Code definition ảnh hưởng baseline?

Giả sử một project trước dùng **reference branch main**, sau chuyển sang **previous version** khi release. Những issue được coi là “new code” có thể thay đổi dù source vẫn như cũ, kéo theo Quality Gate khác. Đây là **policy change**, không được mô tả là nhiều vulnerability vừa được sửa hoặc thêm.

### Khi cần thay đổi

1. Ghi **giá trị New Code definition trước/sau** và lý do.
2. Kiểm tra **project/branch/PR scope** và SCM data.
3. Xem delta Quality Gate là do rule, source hay baseline period.
4. Giữ **overall-code backlog** và issues chưa sửa.
5. Review/approve ở cấp owner theo chính sách, không rebaseline âm thầm để gate xanh.

Nguồn: [SonarQube — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code).

## 18. So sánh metrics công bằng: luôn công bố mẫu số và tình trạng scan

Một report hợp lệ cần **mẫu số**. Với SAST, có thể là source files/modules/languages và rules expected. Với DAST là operation × principal × fixture được kiểm tra.

### Các metric khuyến nghị

| Chỉ số | Cách tính/ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **Required scope coverage** | Đã phân tích hợp lệ / bắt buộc | Mẫu số phải được phê duyệt và giữ được |
| **Rule execution coverage** | Rules bắt buộc chạy xong / rules bắt buộc | Rule bị disable không tính “pass” |
| **DAST valid baseline** | Kịch bản có request hợp lệ / kịch bản phải có | Không đồng nghĩa security-tested |
| **Security-tested coverage** | Kịch bản hoàn tất kiểm tra bảo mật / required | Tùy loại tests và expected behavior |
| **TP/FP/FN/TN** | Dựa trên bộ nhãn độc lập với công cụ | Không dùng những alerts chưa review làm TN |
| **Precision** | TP/(TP+FP) | Không xác định khi mẫu số = 0 |
| **Recall** | TP/(TP+FN) | Không biết FN nếu không có ground truth |
| **Duplicate rate** | Raw alerts trùng root cause / raw alerts | Phải định nghĩa root cause |
| **Runtime** | Thời gian scan khi phạm vi tương đương | Không dùng tối ưu bằng mất coverage |
| **Reviewer effort** | Thời gian người xác minh và quyết định | Cần cùng quy tắc lấy mẫu |
| **New risk backlog** | Issues được xác minh còn mở theo policy | Không gộp vào false positives |

### Một ví dụ so sai vì mẫu số

~~~text
R0:
  80 findings / 400 scanned files
  0 parser errors

R1:
  40 findings / 180 scanned files
  220 files skipped after exclusions changed

Sai:
  Security issues giảm 50%.

Đúng:
  Cùng code nhưng scan scope đã giảm 55%.
  Chưa thể kết luận rủi ro giảm.
~~~

**Tỷ lệ findings per file** cũng không thay thế triage: các file có độ phức tạp và exposure khác nhau. Mẫu số giúp phát hiện méo số liệu, nhưng chất lượng kết luận phụ thuộc root cause và evidence.

## 19. Đánh giá precision/recall không chỉ trên outputs của scanner

Để đánh giá một bản nâng cấp, cần **golden/holdout set có ground truth độc lập**:

- **Positive fixtures**: những điều kiện lỗ hổng/rule contract thật sự cần báo.
- **Negative fixtures**: cách triển khai hợp lệ không nên báo.
- **Edge cases**: framework aliases, wrappers, nested flows, helper khác file, config biến thể.
- **Holdout set**: ví dụ chưa dùng để tinh chỉnh rules, tránh tối ưu “học thuộc” fixtures.

| | Thực sự vi phạm rule contract | Không vi phạm |
| --- | ---: | ---: |
| **Scanner báo** | TP | FP |
| **Scanner không báo** | FN | TN |

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

Ví dụ trên bộ **50 ca độc lập** gồm 20 positive và 30 negative:

| Loại | Scanner S0 | Scanner S1 |
| --- | ---: | ---: |
| TP | 13 | 17 |
| FN | 7 | 3 |
| FP | 6 | 8 |
| TN | 24 | 22 |

- **S0 precision** = 13/(13+6) ≈ **68,4%**; **recall** = 13/20 = **65%**.
- **S1 precision** = 17/(17+8) = **68%**; **recall** = 17/20 = **85%**.

S1 cải thiện recall trên mẫu nhưng tạo thêm FP, không phải **“tốt hơn mọi mặt”**. Nếu các FN của S0 nằm ở **high-impact sink**, cải thiện recall có thể đáng giá; nếu các FP mới phá khả năng review, cần thêm tuning/phân tầng enforcement.

**Đừng tính precision/recall chỉ từ danh sách findings của scanner**: các cases không được scanner báo chưa hề được kiểm chứng, nên không biết FN/TN. Parser failures và scope không quét được phải báo **UNKNOWN**, không tự tính vào TN.

## 20. Từ delta alerts đến quyết định rủi ro và ưu tiên

Một bảng triage thực tế nên phân biệt **mức rủi ro thật** và **chi phí xử lý cảnh báo**:

| Nhóm | Ví dụ | Ưu tiên xử lý |
| --- | --- | --- |
| **High-confidence newly introduced issue** | PR mới nối request vào SQL | Fix/hold theo release policy |
| **High-impact newly detected old issue** | Query mới thấy remote input tới OS command sink | Triage khẩn theo impact, không mặc định miễn vì là nợ cũ |
| **Low-confidence newly detected issue** | Rule mới quá rộng, match constant | Review/tune, không gọi vulnerability verified |
| **Disappeared by scope loss** | Thư mục auth bị exclude | Restore coverage, không đóng issue |
| **Accepted risk sắp hết hạn** | Exception có ngày hết hiệu lực | Re-review/renew có thẩm quyền hoặc fix |
| **Rule semantic change, severity đổi** | Medium thành High | Review mapping/risk, không coi “thêm lỗi” |
| **DAST coverage lost** | Private routes từ 200 chuyển 401 | Block required lane / sửa auth |

**Newly detected không có nghĩa được bỏ qua vô thời hạn vì “lỗi cũ”.** Nếu đó là lỗ hổng thực với tác động cao, vẫn phải có chủ sở hữu và SLA. Cách ghi nhãn chỉ giúp truy đúng nguồn gốc, **không miễn trách nhiệm xử lý rủi ro**.

## 21. False positive, accepted risk, suppression và “gone” là bốn khái niệm khác

Một nguyên tắc quản trị là **không tự xóa verdict lịch sử khi nâng scanner**. Mỗi nhãn có lý do khác:

| Tình trạng | Ý nghĩa | Bằng chứng cần giữ |
| --- | --- | --- |
| **False positive** | Finding không mô tả đúng điều kiện rủi ro theo rule contract/context | Review source/sink, guard, rule model và người duyệt |
| **Accepted risk** | Điểm yếu thật nhưng được chấp nhận trong phạm vi/hạn | Risk owner có thẩm quyền, lý do, compensating controls, expiry |
| **Suppression/ignore** | Công cụ được hướng dẫn không báo/block finding hoặc rule | ID/path, scope nhỏ nhất, justification, owner, expiry |
| **Not detected in R1** | Không còn output trong một lần phân tích | Chưa kết luận là fixed; phải điều tra coverage/tool/code |
| **Verified fixed** | Root cause đã sửa, test lại trên đúng bản | Code diff, regression test, full scan/run context |

### Một accepted risk có thể vẫn tạo finding

Ví dụ:

~~~yaml
risk_exception:
  id: "risk-demo-017"
  finding_ref: "restricted://triage/finding-017"
  verdict: "accepted-risk"
  affected_release: "example-release-candidate"
  risk_owner: "authorized-service-owner"
  accepted_on: "2026-12-01"
  expires_on: "2027-01-15"
  compensating_control: "approved limited staging/prod scope per ticket"
  review_trigger:
    - "Internet exposure increases"
    - "Authorization model changes"
    - "New exploit evidence becomes available"
~~~

Đây là **schema minh họa**, không phải risk acceptance thật. Trường **accepted-risk** không khiến điểm yếu thành **safe** và không tự loại khỏi mọi báo cáo tương lai. Khi scanner/rule được nâng, kiểm tra suppression còn áp dụng đúng root cause, đúng release và **chưa hết hạn**.

### Hai cách baseline bị lạm dụng

1. **Mass accept** mọi finding vừa xuất hiện sau upgrade để Quality Gate xanh, không triage.
2. **Reset reference** ngay sang commit hôm nay để issue mới không còn được coi là mới.

Cả hai che tín hiệu bảo mật. Nếu cần rollout mềm, hãy dùng **shadow/warn policy có hạn và owner** thay vì khai gian trạng thái findings.

## 22. Khi nào được chính thức công nhận baseline mới?

Một đợt re-baseline không phải thao tác bấm nút “reset”. Cần **acceptance criteria**.

### Tiêu chí tối thiểu

- **Scope approved:** không mất module/language/route/role bắt buộc.
- **Toolchain pinned:** scanner, ruleset/query suite, model, image đã xác định version.
- **Runs complete:** parser/build/scan/auth/timing kết thúc hợp lệ, đúng commit/deploy.
- **Mapping reviewed:** những khác biệt trọng yếu đã được phân loại.
- **Critical/high findings triaged:** có quyết định theo risk policy; không chấp nhận hàng loạt không có review.
- **False-positive tuning tested:** có positive/negative fixtures, không tạo false negatives mới.
- **Exceptions reviewed:** suppression/risk acceptance có scope/hạn/approver.
- **Gate evaluated:** CI policy kiểm tra status, coverage và findings.
- **Rollback possible:** có cách chạy lại S0/config cũ, tái lập R0.
- **Signed decision:** AppSec + service owner (và risk owner khi cần) chấp thuận chuyển R0→R1.

### Quyết định có thể có

| Decision | Tình huống | Ý nghĩa |
| --- | --- | --- |
| **APPROVE** | Đủ coverage, các delta trọng yếu đã triage | Dùng R1 theo policy mới |
| **APPROVE_WITH_TRACKED_EXCEPTIONS** | Rủi ro tồn đọng đã có owner, scope/hạn cụ thể | R1 hợp lệ nhưng backlog vẫn mở |
| **SHADOW_ONLY** | Detection mạnh hơn nhưng false positives nhiều | Không chặn PR theo rule mới ngay |
| **REJECT_AND_ROLLBACK** | Detection regression, mất coverage, lỗi CI | Khôi phục config cũ, mở ticket sửa |
| **INCONCLUSIVE** | Thiếu sample, token lỗi, timeout hoặc thiếu artifacts | Chưa có cơ sở chọn baseline |

**Không gọi APPROVE_WITH_TRACKED_EXCEPTIONS là “mọi finding đã được sửa”.** Đó chỉ là quyết định vận hành kiểm soát rủi ro.

## 23. Rollout an toàn: shadow → warn → enforce

Nâng scanner rất dễ tạo **alert flood**. Cách giảm gián đoạn là rollout có giai đoạn nhưng giữ an toàn:

~~~mermaid
flowchart LR
    A["Pilot / compare R0–R1"] --> B["SHADOW: quan sát, không đổi gate"]
    B --> C["WARN: comment/report, owner triage"]
    C --> D{"Quality + coverage đạt?"}
    D -->|Không| E["Tuning + regression tests + re-evaluate"]
    E --> B
    D -->|Có| F["ENFORCE: required checks theo policy"]
    F --> G["Monitor drift + periodic re-baseline"]
~~~

### Mỗi giai đoạn phải có yêu cầu

| Giai đoạn | Cách chạy | Kiểm soát quan trọng |
| --- | --- | --- |
| **Pilot** | Cùng commit, old/new scanners, fixture golden set | Không đưa payload vào production |
| **Shadow** | S1 chạy và lưu report riêng | Bảo vệ dữ liệu; **scanner failure vẫn phải nhìn thấy** |
| **Warn** | Findings mới được hiển thị, AppSec triage | Có owner, response SLA và kế hoạch kết thúc |
| **Enforce** | Rule/quality gate trở thành required | Coverage/tool failures không được fail-open |
| **Monitor** | Theo dõi regression/FP/latency sau rollout | Trigger review lại khi anomalies |

Nếu một quy tắc mới phát hiện **lỗ hổng xác minh có tác động cao** trong giai đoạn shadow, không đợi đến khi enforce mới xử lý. **Chính sách kiểm soát rủi ro vẫn áp dụng**.

### Tránh hai cực đoan

- **Chặn toàn bộ repo ngay** khi S1 sinh 200 alerts chưa triage làm developer tìm cách tắt scanner.
- **Không bao giờ chuyển sang enforce** vì liên tục kéo dài shadow mà không có owner/exit criteria.

Cần đặt rõ **ngưỡng, deadline đánh giá, ai phê duyệt rollout và điều kiện rollback**.

## 24. Quality Gate phải kiểm tra completeness trước severity

Một quality gate có thể được mô hình hóa:

~~~text
STEP 1 — VALIDATE RUN
  Source revision và config đúng?
  Scanner/report/analyzer hoàn tất?
  Coverage của required modules/roles/operations đạt?
  Không có out-of-scope test hoặc safety stop?

STEP 2 — CLASSIFY RESULTS
  Same root cause? New code issue hay newly detected old issue?
  Triage status/owner và risk acceptance còn hiệu lực?

STEP 3 — APPLY RISK POLICY
  Chặn verified high-impact new issues theo policy
  Chặn/review unknown critical findings theo policy
  Giữ exceptions đúng scope/hạn, không tự bỏ issue cũ

STEP 4 — OUTPUT
  PASS / BLOCK / REVIEW_REQUIRED / INCOMPLETE / STOPPED_FOR_SAFETY
~~~

### Vì sao thiếu completeness là lỗi nghiêm trọng?

~~~text
R1 scanner:
  exit_code=0
  raw_findings=0
  required_modules=5
  analyzed_modules=3

Wrong gate:
  0 findings => PASS

Right gate:
  INCOMPLETE_SCOPE => BLOCK/REVIEW_REQUIRED theo policy
~~~

Một số công cụ có thể trả **exit 0 dù không có findings hoặc các tùy chọn không coi findings là lỗi**; một số có exit khác vì finding/policy chứ không phải hỏng scanner. CI phải phân tích **tool-specific status, errors, artifacts và coverage**, không chỉ exit code.

### Phân loại failure

| Nhãn | Ví dụ | Phản ứng |
| --- | --- | --- |
| **SCANNER_FAILURE** | Process crash, invalid config, missing query pack | Sửa toolchain; không ghi clean |
| **PARSER_OR_BUILD_FAILURE** | CodeQL extractor bỏ module | Restore build; chạy lại |
| **COVERAGE_REGRESSION** | Semgrep exclude auth code, DAST mất private endpoints | Block required scope |
| **AUTHENTICATION_FAILURE** | ZAP 401, wrong principal | Sửa session, test identity |
| **TIMED_OUT** | Rule dài không hoàn tất | Tối ưu với tests, không ghi 0 |
| **STOPPED_FOR_SAFETY** | 429, unexpected side effect, ngoài allowlist | Dừng và thông báo owner |
| **COMPLETED_WITH_FINDINGS** | Tool chạy đúng và có issues | Triage/gate theo risk |
| **COMPLETED_NO_FINDINGS** | Tool chạy đúng trong scope, không phát hiện | Pass có giới hạn, không “guaranteed safe” |

## 25. CI/CD workflow mẫu tách kiểm tra tính đầy đủ và chính sách

Đây là **workflow skeleton**, các scripts là **giả định cần được đội triển khai**, không phải lệnh sẵn có của Semgrep/CodeQL/ZAP:

~~~yaml
name: security-scanner-baseline-evaluation

on:
  workflow_dispatch:
  pull_request:

permissions:
  contents: read

jobs:
  baseline-evaluation:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
      - name: Verify pinned toolchain and expected scope
        run: ./ci/security/verify-baseline-context.sh
      - name: Run approved SAST profile
        run: ./ci/security/run-sast-profile.sh
      - name: Check SAST execution, coverage, and raw reports
        if: always()
        run: ./ci/security/verify-sast-completeness.sh
      - name: Evaluate finding deltas against immutable R0
        if: always()
        run: ./ci/security/compare-security-baselines.sh
      - name: Publish redacted report and decide policy gate
        if: always()
        run: ./ci/security/evaluate-security-policy.sh
~~~

Workflow này **không chạy DAST mặc định trên PR**, vì DAST phải có staging được duyệt, secrets và request budgets. Với release/scheduled workflow, tạo một lane **DAST riêng** bảo đảm đúng target và side effects. Các script trên phải được kiểm thử với **thiếu artifact, scanner lỗi, timeout, missing coverage và dữ liệu delta rỗng**.

### Cảnh báo thực thi

- **if: always()** cho phép một số bước report chạy sau thất bại trước đó, nhưng **không đảm bảo chạy khi runner chết, timeout/cancel hoặc mất kết nối**.
- Nếu lệnh SAST thất bại và bước compare không nhận được report, nó phải phát **INCOMPLETE**, không tạo file **0 findings** thay thế.
- Khi baseline R0 không tồn tại/không đáng tin, không tự chọn report gần nhất của dự án khác.
- Với CodeQL/Java và một số toolchains, build scripts của PR có thể **thực thi code không tin cậy**; không cấp production secrets hoặc network đặc quyền cho runner.
- Ở CI production, nên **pin actions/tool images theo reviewed commit SHA/digest** thay vì phụ thuộc tag trôi.

### Pseudocode quality gate

~~~text
function decide(run, baseline, policy):
    if run.safety_stop:
        return STOPPED_FOR_SAFETY
    if not run.scanner_completed or not run.report_valid:
        return INCOMPLETE
    if not run.required_scope_covered:
        return INCOMPLETE
    if not run.source_revision_verified:
        return INCOMPLETE
    if not baseline.provenance_valid:
        return REVIEW_REQUIRED

    delta = match_and_review(run.findings, baseline.findings)
    if delta.has_unresolved_critical_or_unknown_mapping:
        return REVIEW_REQUIRED
    if policy.has_blocking_confirmed_risk(delta):
        return BLOCK
    if delta.is_pilot_only:
        return SHADOW_COMPLETE
    return PASS_WITH_DOCUMENTED_SCOPE
~~~

Đây là **pseudocode**, không có thư viện, trạng thái hay runner tự động tương ứng. Tùy rủi ro, chính sách có thể yêu cầu **BLOCK** thay vì **REVIEW_REQUIRED** với phát hiện critical chưa rõ; điều quan trọng là **không fail-open** và có quyết định nhất quán.

## 26. Phê duyệt baseline mới qua hồ sơ chuyển đổi

Sau so sánh, tạo **transition record** từ R0 sang R1 thay vì ghi đè snapshot gốc. Hồ sơ phải nêu source revisions, scanner/rule versions, phạm vi, findings đã triage, unknowns, owner, quyết định và hạn review. Nếu thiếu module bắt buộc, kết quả là **INCOMPLETE**, không phải APPROVE.

### Mẫu transition record minh họa

~~~yaml
# Schema nội bộ, không phải định dạng của scanner.
baseline_transition:
  transition_id: "baseline-transition-demo-018"
  from_baseline: "sec-baseline-demo-R0"
  to_baseline: "sec-baseline-demo-R1"
  reference_runs: ["R00", "R01", "R10", "R11"]
  reason: "CodeQL query pack and Java framework upgrade"
  source:
    old_revision: "C0-example"
    new_revision: "C1-example"
    expected_modules: ["orders-api", "shared-auth", "billing-adapter"]
  toolchain:
    old_codeql_pack: "reviewed-pack-Q0"
    new_codeql_pack: "reviewed-pack-Q1"
  comparison:
    status: "COMPARABLE"
    required_scope_complete: true
    newly_detected_confirmed: 12
    newly_introduced_confirmed: 2
    unresolved_candidates: 3
  decision:
    status: "SHADOW_ONLY"
    reason: "Unresolved candidates require triage before enforcement"
    service_owner: "orders-service-lead"
    security_owner: "appsec-reviewer"
    approver: "authorized-release-owner"
    next_review: "example-review-date"
  evidence:
    raw_reports: "restricted://baseline-demo-018/reports"
    matching_register: "restricted://baseline-demo-018/mapping"
~~~

Đây là **số liệu giả định**. Nếu module billing-adapter chưa được trích xuất, phải thay **status** thành **INCOMPLETE** và không chấp nhận required_scope_complete=true. Phải kiểm chứng số liệu bằng raw artifacts trước khi ký quyết định.

### Hồ sơ có giá trị khi nào?

- Liên kết được source/deployment với scanner/query/ruleset versions.
- Có kết quả so theo root cause, không chỉ tổng raw alerts.
- Lưu tất cả exceptions, false positives, needs-information và owner.
- Có quyết định **APPROVE / SHADOW_ONLY / REJECT / INCONCLUSIVE** và điều kiện nâng/rollback.
- Không xoá lịch sử R0 hoặc tắt rule để làm xanh Quality Gate.

## 27. Duy trì baseline sau rollout

Baseline phải được theo dõi chứ không chỉ tạo một lần:

| Sự kiện | Cần kiểm tra |
| --- | --- |
| PR theo chính sách | Required checks, scanner status, new findings và source commit |
| Merge/release | Branch/release target, deploy mapping và risk backlog |
| Scheduled deep scan | Full SAST/DAST, auth/coverage và performance |
| Nâng rule/query/engine | Parallel evaluation trên cùng source |
| Đổi auth/tenant/API | Revalidate users, fixtures và workflow states |
| Suppression hết hạn | Review scope, evidence, risk owner |
| Số alerts giảm bất thường | Exclusions, parser failures, rule activation và scan completeness |
| Analysis origin cũ ngừng chạy | Xử lý stale config, vẫn giữ lịch sử audit |

Mỗi trigger cần một **owner, thời hạn và bằng chứng hoàn tất**. Không có một chu kỳ phù hợp mọi service; cadence phải theo mức rủi ro, yêu cầu nội bộ và chi phí.

## 28. Khi nào nên rollback bản nâng cấp scanner?

Rollback toolchain là quyết định vận hành, **không phải cách sửa lỗ hổng mã nguồn**. Cân nhắc khi:

- Mất **modules/languages bắt buộc**, parser/extractor không chạy với framework mới.
- Rule/query version mới bỏ sót **true positives đã biết** trong golden/holdout set.
- Scanner gây timeout diện rộng, tài nguyên cạn kiệt hoặc DAST gửi request gây side effect bất thường.
- Report/SARIF format không được pipeline đọc chính xác, dẫn tới gate fail-open.
- Bản mới tạo nhiều false positives tới mức không thể vận hành, nhưng cần **tách riêng TPs có tác động cao**.
- Runner phải cấp secrets hoặc network quyền cao trái chính sách mới chạy được.

### Quy trình rollback an toàn

~~~mermaid
flowchart TD
    A["Detection regression / lỗi toolchain"] --> B["Phân loại rủi ro + coverage"]
    B --> C{"Required scope/safety bị ảnh hưởng?"}
    C -->|Có| D["Stop hoặc rollback S1 có phê duyệt"]
    C -->|Không| E["Shadow/warn có owner và thời hạn"]
    D --> F["Chạy lại S0 trên cùng source"]
    E --> F
    F --> G["Bảo lưu TPs mà S1 đã phát hiện"]
    G --> H["Sửa S1, thêm regression fixtures"]
    H --> I["So sánh lại R0/R1"]
~~~

**Rollback S1 không làm findings thật của S1 biến mất về mặt rủi ro.** Lưu chúng vào backlog, triage và xử lý theo SLA. Với ngôn ngữ/framework mới, **S0 có thể không còn parse được**, nên rollback toàn bộ cũng có thể mất coverage. Khi đó cân nhắc profile theo language, tool bổ sung hoặc review có thẩm quyền.

## 29. Ai phê duyệt một baseline mới?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Developer/service owner** | Giải thích code/architecture changes, module và API scope |
| **AppSec reviewer** | Xác minh root causes, FP/FN, delta rule/query, risk severity |
| **CI/platform owner** | Xác minh build/scan health, report integrity và rollback |
| **QA/DAST owner** | Kiểm tra staging, principal, fixtures, API operations và side effects |
| **Risk owner** | Quyết định accepted risks có điều kiện/hạn và biện pháp bù trừ |
| **Release approver** | Chọn gate/release outcome theo policy đã phê duyệt |

Một yêu cầu phê duyệt phải có **lý do thay đổi, source/tool IDs, before/after comparisons, scope, các findings nổi bật, review còn mở, test regressions, runtime cost và rollback plan**.

Nếu baseline mới ảnh hưởng audit/compliance, lưu **R0 và R1 riêng** với attribution rõ người tạo/người duyệt. Không xóa record cũ vì UI không còn hiển thị finding.

## 30. Bảo vệ dữ liệu và tính toàn vẹn của bản ghi

Raw SAST/DAST reports có thể chứa source code, file paths, source–sink traces, internal URLs, cookies/Authorization headers và dữ liệu nhạy cảm từ HTTP responses. Cần:

1. **RBAC, encryption, retention và audit trail** cho kho artifacts.
2. Redact tokens, credentials, Cookie, Set-Cookie, PII trước khi chia sẻ.
3. Gắn **run ID, content hash, source revision, scanner/rule version** để truy nguồn.
4. Bảo đảm quyền sửa **reference baseline, ruleset, suppressions, quality gates** được phân tách.
5. DAST giới hạn staging/scope, không đưa raw credentials của production vào fixture.
6. Với managed remote scanning, kiểm tra hợp đồng truyền/giữ source và quyền truy cập.
7. Không cho PR không tin cậy chạy build/scan với secrets hoặc egress nội bộ đặc quyền.
8. Không tự tạo bản copy raw report vào nhiều issue công khai; lưu link tới artifacts đã kiểm soát.

Một baseline đáng tin nên là **immutable artifact hoặc có checksum/signature và audit history**. Nếu ai đó có thể sửa R0 sau khi gate chặn, họ có thể làm một finding mới trông giống finding đã được chấp nhận từ trước.

## 31. Bài thực hành 1 — Một scanner mới tạo ra 25 alerts trên cùng commit

### Đề bài

Nhóm DevSecOps chuẩn bị nâng CodeQL query pack. Mã nguồn giữ nguyên ở commit **C0**, build mode và module scope đã được xác minh:

~~~text
R00 (C0, CodeQL Q0):
  60 raw findings; scan complete

R01 (C0, CodeQL Q1):
  85 raw findings; scan complete

Trong 25 output-new:
  15 root causes được xác minh là lỗ hổng có từ C0
  6 rule false positives
  4 findings chưa đủ thông tin để triage
~~~

### Câu hỏi

1. Có bao nhiêu **newly introduced vulnerabilities** có thể quy cho thay đổi code giữa hai runs?
2. 15 root causes đã xác minh thuộc nhóm nào?
3. Có thể tính “precision của Q1” bằng 15/25 không?
4. Với 4 findings chưa rõ, policy gate nên quyết định gì?
5. Nếu 10 findings cũ không còn báo trong Q1, điều đó có chứng minh code được sửa?

### Đáp án

**1.** Không thể quy findings nào là do **code mới giữa hai runs**, vì **source C0 không đổi**. Tuy nhiên không thể suy codebase không có điểm yếu thật.

**2.** **NEWLY_DETECTED** (existing weaknesses mới được query pack Q1 nhận diện), cần triage/risk owners theo tác động.

**3.** Không. 15/25 trộn 4 unknown vào mẫu số và không đo recall. Chỉ với 21 ca đã kết luận, **observed precision của output-new đã review** là **15/(15+6) ≈ 71,4%**. Không được gọi đây là precision toàn bộ Q1.

**4.** Ghi **REVIEW_REQUIRED** hoặc **BLOCK** tùy policy/severity, không tự chấp nhận hoặc đặt thành FP. Gắn owner và deadline.

**5.** Không. Source C0 không đổi, nên **không thể gọi verified fixed do code change**; cần kiểm tra query semantics, matching/fingerprint, coverage và whether findings được gộp/tắt.

## 32. Bài thực hành 2 — Cảnh báo ZAP giảm nhưng không còn đăng nhập

### Đề bài

Một nhóm dùng ZAP để kiểm tra API staging:

| Chỉ số | R0 | R1 sau upgrade |
| --- | ---: | ---: |
| API operations bắt buộc | 20 | 20 |
| Imported operations | 20 | 20 |
| Valid authenticated baselines | 18 | 7 |
| Security-tested operations | 15 | 6 |
| Alerts | 12 | 4 |
| Token verification | PASS | 401 trên 11 private operations |

### Câu hỏi

1. Có được báo “số lỗ hổng đã giảm 66,7%” không?
2. Tính tỷ lệ valid baseline của R0 và R1.
3. Vấn đề cần sửa đầu tiên là gì?
4. Có được xóa 12 alerts lịch sử R0 khi R1 chỉ báo 4?
5. Nếu release policy yêu cầu 15 authenticated operations, gate nên là gì?

### Đáp án

**1.** Không. Hai runs **không có độ phủ tương đương**, nên tỷ lệ giảm raw alerts không phản ánh lỗ hổng giảm.

**2.** R0 = 18/20 = **90%**; R1 = 7/20 = **35%**.

**3.** Kiểm tra token expiry, issuer/audience/role, ZAP Context/Users, login/session refresh và request history để phục hồi authenticated coverage trước khi so alerts.

**4.** Không. Các alerts R0 vẫn phải tồn tại trong hồ sơ triage cho tới khi có **verified fixed** hoặc quyết định phù hợp.

**5.** **INCOMPLETE_AUTH/INCOMPLETE_COVERAGE**, không full PASS. Phải rerun đúng principal và operation/fixtures, không dùng ADMIN token để “lấp” gap của USER.

## 33. Bài thực hành 3 — Chọn quyết định rollout

### Đề bài

Một Semgrep custom ruleset S1 thay cho S0. Trên bộ **60 fixtures có nhãn độc lập**:

~~~text
S0: TP=18, FN=12, FP=4, TN=26
S1: TP=26, FN=4,  FP=11, TN=19

Production pilot:
  New high-impact TP confirmed: 2
  Additional raw alerts: 95
  Reviewer queue: 1 week of estimated manual work
  Parser/build status: complete
~~~

### Câu hỏi

1. Tính precision và recall của S0, S1.
2. S1 tốt hơn ở khía cạnh nào, tệ hơn ở khía cạnh nào?
3. Có nên **mass accept** 95 alerts mới để CI xanh không?
4. Một chiến lược rollout khả thi là gì?
5. Hai high-impact TPs nên được xử lý khi nào?

### Đáp án

**1.** S0 precision = 18/(18+4) ≈ **81,8%**, recall = 18/(18+12) = **60%**. S1 precision = 26/(26+11) ≈ **70,3%**, recall = 26/(26+4) ≈ **86,7%**.

**2.** S1 **tăng recall**, giảm bỏ sót trên golden set nhưng **precision giảm**, đòi thêm review. Đây không phải phép đánh giá đầy đủ trên production; vẫn cần holdout, runtime và root-cause mapping.

**3.** Không. Mass accept sẽ che TPs, tạo baseline giả và làm mất audit trail.

**4.** Dùng **shadow/warn có thời hạn**, ưu tiên triage theo severity/impact, thêm negative fixtures để giảm FP và giữ positive regressions. Khi chất lượng đạt policy, bật enforce có phê duyệt.

**5.** **Xử lý ngay theo risk policy**, không đợi chuyển enforce; gắn service owner, impact, SLA và remediation/mitigation rõ.

## 34. Bài thực hành 4 — Cùng source, hai nguyên nhân đổi Quality Gate

### Đề bài

Một nhóm đang dùng SonarQube để theo dõi security và maintainability. Trong một tuần, họ đồng thời:

- Chuyển New Code definition từ **reference branch** sang **previous version**.
- Nâng Quality Profile với các rules mới.
- Di chuyển một module vào thư mục khác và thêm exclude không được review.
- Thấy new-code gate chuyển từ PASS sang FAIL và **overall findings** giảm.

### Câu hỏi

1. Có thể khẳng định những issue trong gate FAIL đều do commit mới gây ra không?
2. Vì sao overall findings giảm không tự chứng minh cải thiện?
3. Cần tách tối thiểu ba loại thay đổi nào để debug?
4. Có được đặt lại baseline về hôm nay để làm PASS không?
5. Kết luận vận hành nên ghi như thế nào?

### Đáp án

**1.** Không. Việc đổi New Code definition có thể làm thay **khoảng mã được xem là mới**. Ruleset mới có thể phát hiện thêm vấn đề đã tồn tại.

**2.** Module bị exclude có thể làm thiếu findings trong overall. Cần đối chiếu **required scope** và exclude rules; không gán fixed.

**3.** Tách **source/scope**, **rule/profile**, **new-code baseline/gate definition** (có thể thêm analyzer version, scanner origin và build context).

**4.** Không. Đây là hành vi che báo cáo. Đổi policy phải có owner/approval, history, lý do và kiểm thử.

**5.** Ghi **NOT_COMPARABLE/REVIEW_REQUIRED** cho chênh lệch hiện tại, phục hồi phạm vi và tiến hành so các run được kiểm soát. Giữ backlog chưa sửa, không tự đóng issues.

## 35. Những sai lầm phổ biến khi đánh giá lại baseline

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| “Baseline = những thứ được phép bỏ qua” | Bỏ quên backlog thật | Tách comparison, finding baseline và risk exceptions |
| Gộp scanner changes và code changes | Gán sai nguyên nhân | R00/R01/R10/R11 khi có thể |
| Chỉ so raw alert counts | Nhầm duplicates/split/merge | Root cause matching và provenance |
| Chỉ so file + line | Refactor làm findings trông mới | Symbol/source–sink/semantic review |
| Dùng cùng CWE làm khóa duy nhất | Gộp những lỗi khác nhau | Có matching confidence, human review |
| Nâng query pack không test negative fixtures | FP tăng diện rộng | Golden/holdout tests |
| Chỉ test trên những findings tool đã báo | Không biết FN/TN | Ground truth có positive và negative |
| Đặt parser/build error = không có finding | False assurance | INCOMPLETE thay vì zero |
| Exclude module để giảm alerts | Mất độ phủ | Scope checklist và approval |
| Scanner UI xanh từ report cũ | CI cho qua sai revision | Run ID, commit, processing status |
| ZAP hết auth, alerts giảm | So DAST không tương đương | Valid-baseline/principal coverage |
| Chạy ZAP active trên production để so nhanh | Rủi ro thay đổi dữ liệu/tải | Staging, fixtures, rate/side-effect limits |
| Coi SAST path là exploit runtime | Kết luận vượt bằng chứng | Tách static findings và DAST evidence |
| Gọi newly detected là newly introduced | Đổ lỗi sai cho PR/developer | Giữ C0 khi đổi scanner |
| Gọi disappearing alert là verified fixed | Lỗi thật vẫn tồn tại | Source diff + regression + full scope |
| Gộp false positive và accepted risk | Che điểm yếu chưa sửa | Review statuses riêng, có thẩm quyền |
| Suppress mọi rule mới để giữ CI xanh | Bỏ qua high-impact TPs | Shadow/warn có hạn và triage |
| Rebaseline âm thầm | Mất audit trail | Immutable R0 và transition record |
| Dùng risk acceptance đã hết hạn | Chấp nhận rủi ro ngoài phạm vi | Expiry, owner và re-review |
| Dùng PR diff-only làm full coverage proof | Thiếu nợ lịch sử, đường liên hàm | PR checks + scheduled deep scans |
| Chỉ dựa exit code 0 | Có thể missing modules/artifacts | Check completeness trước findings |
| Rollback S1 rồi xóa TPs của S1 | Lộ rủi ro đã biết | Bảo lưu findings vào backlog |
| Export raw HTTP/SARIF công khai | Lộ source/token/PII | RBAC, redaction, retention |
| Chọn fingerprint tool làm identity vĩnh viễn | Upgrade gây alert churn | Semantic matching + human review |
| Không đo scan runtime và reviewer load | Pipeline kẹt hoặc triage quá tải | Monitor cost và rollout theo lớp |

## 36. Checklist nghiệm thu một đợt re-baseline

**Định nghĩa và phạm vi**

- [ ] Biết baseline loại nào: comparison, finding, new code, coverage hay risk.
- [ ] Có trigger, owner, mục tiêu thay đổi và phạm vi bị tác động.
- [ ] R0 bất biến và có provenance/source commit tương ứng.
- [ ] R1 có tool/engine/version, rule pack/query suite/config rõ.
- [ ] Required modules, languages, API operations, principals và fixtures được đối chiếu.
- [ ] Build/parser/auth/timeout/scan phase errors không bị tính là 0 findings.

**So sánh**

- [ ] Có ít nhất **same code vs new scanner** cho scanner upgrade quan trọng.
- [ ] Có **same scanner vs changed code** để xem issues do PR.
- [ ] Có raw reports và logic matching/fingerprint/dedup có version.
- [ ] Đã phân loại persistent, newly introduced, newly detected, fixed, disappeared, reclassified, unknown.
- [ ] Không gộp cross-tool findings chỉ theo CWE/severity.
- [ ] Có positive/negative/holdout tests, công bố sample size và unknowns.
- [ ] Đã đo precision/recall theo đúng ground truth khi khả thi.
- [ ] So hiệu năng với phạm vi tương đương và không tối ưu bằng excludes sai.

**Governance**

- [ ] High-impact findings từ scanner mới có owner/SLA ngay cả khi ở shadow.
- [ ] False positive có reasoning và evidence; accepted risk có approver và expiry.
- [ ] Suppressions không quá rộng, không làm mất regression coverage.
- [ ] Có transition record, decision, approver, rollout và rollback plan.
- [ ] Không chỉnh New Code definition/quality gate lặng lẽ để ẩn blockers.
- [ ] Không xóa backlog cũ khi đổi baseline hoặc toolchain.

**CI/CD, DAST và an toàn dữ liệu**

- [ ] CI phân biệt PASS, BLOCK, INCOMPLETE, REVIEW_REQUIRED và safety stop.
- [ ] Scanner status/reports/processing được gắn đúng run ID/revision.
- [ ] DAST staging đúng image/host/role/tenant, operation/fixture/state hợp lệ.
- [ ] DAST active chỉ chạy trong scope đã duyệt, có giới hạn và cleanup.
- [ ] Artifacts được redacted, có RBAC/retention, digest hoặc signature kiểm chứng.
- [ ] Runner PR không tin cậy không có secrets/egress quyền cao.
- [ ] Có scheduled/deep scan để theo dõi code/surface ngoài PR gate.

## Ghi nhớ

**Đánh giá lại baseline sau thay đổi lớn hoặc nâng cấp scanner là một phép đối chiếu có kiểm soát, không phải thao tác reset cảnh báo.** Trước hết phải tách **baseline so sánh, baseline findings, New Code, coverage và risk exceptions**; sau đó giữ nguồn mã hoặc bộ phát hiện ổn định để biết chênh lệch đến từ đâu. Một finding xuất hiện lần đầu sau nâng rule có thể là **newly detected trên code cũ**, còn một alert biến mất có thể do **mất độ phủ**, không phải đã sửa. Hãy lưu R0 bất biến, chạy **parallel old/new khi cần**, kiểm tra source/module/role/fixture và trạng thái scan, review semantic matching cùng TP/FP/FN, rồi chuyển **shadow → warn → enforce** với owner, phê duyệt và rollback. CI/CD chỉ được PASS khi **required checks hoàn tất và policy đạt trong phạm vi được nêu rõ**. Kết hợp Semgrep, CodeQL và ZAP để duy trì phát hiện trên mã nguồn lẫn ứng dụng đang chạy, nhưng không bao giờ suy **0 findings = an toàn tuyệt đối**.

## Tài liệu tham khảo

Các nguồn chính thức sau giúp kiểm tra hành vi theo **phiên bản và edition đang dùng**:

- [Semgrep — Add Semgrep to CI](https://semgrep.dev/docs/semgrep-ci/overview): cấu hình CI, diff-aware scanning và blocking policy.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference): lệnh scan/ci, baseline commit, output và exit status.
- [GitHub — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts): branch, dataflow results, multiple analysis configurations và stale alerts.
- [GitHub — Results are different than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/results-different-than-expected): chẩn đoán default/advanced setup và outdated configurations.
- [SonarQube — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code): new-code definitions, rules/profile và Quality Gate.
- [ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/): spider + passive scanning, reports/exit codes.
- [ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/): điều phối jobs, scan policies, report và automation.

**Toàn bộ commits, hostnames, run IDs, số liệu và risk records trong bài là ví dụ tổng hợp.** Các quyết định baseline thật phải dựa trên raw artifacts, scope được phép, dữ liệu thực đã được bảo vệ và phê duyệt của chủ dịch vụ/nhóm bảo mật.
