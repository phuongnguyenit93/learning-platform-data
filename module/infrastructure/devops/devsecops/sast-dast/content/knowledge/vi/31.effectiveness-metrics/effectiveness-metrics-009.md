# Xây dựng báo cáo riêng cho nhóm phát triển, bảo mật và quản lý

## 1. Vì sao một báo cáo bảo mật không thể đáp ứng mọi đối tượng?

Một pipeline DevSecOps chạy **Semgrep**, **CodeQL** và **OWASP ZAP** có thể tạo ra hàng trăm cảnh báo, các trạng thái quét khác nhau và nhiều bằng chứng về phạm vi kiểm thử. Tuy nhiên, ba người đọc thường hỏi những câu rất khác:

- **Developer:** “Lỗi nào trong phần mã mình phụ trách, tái hiện ra sao, cần sửa ở đâu, test nào chứng minh đã sửa?”
- **AppSec/Security:** “Những rủi ro nào là thật, hệ thống nào chưa được kiểm đầy đủ, xu hướng phát hiện–xác minh–khắc phục ra sao?”
- **Engineering/Product/Business Management:** “Rủi ro đáng kể đang thay đổi thế nào, cam kết thời hạn sửa có được đáp ứng, cần phân bổ nguồn lực hoặc chấp nhận ngoại lệ nào?”

Gửi cùng một file SARIF hay danh sách ZAP alerts cho cả ba nhóm thường dẫn đến hai kết quả không tốt. Developer phải sàng lọc dữ liệu không liên quan mới tìm thấy việc cần làm; quản lý nhìn một biểu đồ “High alerts giảm 40%” nhưng không biết đó là **vì đã sửa lỗi, thay đổi ruleset, bỏ quét một module, hay vì ZAP mất đăng nhập**.

Bài **“Xây dựng báo cáo riêng cho nhóm phát triển, bảo mật và quản lý”** thuộc chương **Đo lường hiệu quả** của module `DEVSECOPS_SAST_DAST`. Theo mục tiêu module, người học cần phân biệt SAST và DAST, kiểm chứng lỗ hổng với Semgrep/CodeQL/ZAP và đưa các phép kiểm vào CI/CD. Nội dung tập trung vào thiết kế **báo cáo có thể hành động và có bằng chứng**, không phải chỉ tạo biểu đồ đẹp.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Thiết kế **một mô hình dữ liệu chung** cho scan runs, findings, triage, remediation và coverage.
2. Tạo **ba báo cáo chuyên biệt**: Developer Action Report, AppSec Risk & Quality Report, Management Decision Report.
3. Định nghĩa chỉ số bằng **tử số, mẫu số, đơn vị thời gian, thời điểm chụp và điều kiện loại trừ**.
4. Phân biệt raw tool alerts với **canonical findings** được deduplicate, triage và gắn owner.
5. Đọc đúng các chỉ số: confirmed risk, coverage, scanner health, độ trễ xử lý, vượt thời hạn, reopen và residual risk.
6. Xử lý trường hợp **0 findings nhưng scan không hoàn tất, session hết hạn, rule bị tắt hoặc tài sản ngoài scope**.
7. Gắn dữ liệu với source commit, image/build digest, scan policy, ruleset/query pack và thời gian quan sát để so sánh hợp lệ.
8. Tách vai trò xem báo cáo và giảm lộ source code, endpoint, token, thông tin người dùng.
9. Tích hợp các báo cáo vào CI/CD và quy trình xác minh bản sửa mà **không biến dashboard thành nguồn phát hành độc lập**.
10. Đề xuất hành động rõ owner, hạn, tiêu chí hoàn thành và bằng chứng retest cho mỗi nhóm.

## 2. Chọn báo cáo theo quyết định, không theo khả năng vẽ biểu đồ

### 2.1. Ma trận “ai cần biết điều gì?”

| Đối tượng | Câu hỏi ưu tiên | Độ chi tiết | Đầu ra cần có | Nhịp cập nhật |
| --- | --- | --- | --- | --- |
| **Developer/Tech Lead** | Làm gì ở commit nào để khắc phục vấn đề? | File/line, route, test, root cause, owner | Work queue theo repo/service và PR | Theo PR/build; hằng ngày khi có blocker |
| **AppSec/Security Engineer** | Lỗi nào đã xác minh, coverage có đủ, triage có nhất quán? | Finding lifecycle, risk, rule IDs, confidence, scanner health | Risk register, coverage gaps, triage backlog | Sau scan; review định kỳ |
| **Engineering/Security Management** | Rủi ro đang tăng/giảm, mức phơi nhiễm ở đâu, cần quyết định gì? | Tổng hợp theo asset criticality và thời hạn | Kết luận, xu hướng có thể so sánh, ngoại lệ và quyết định | Hằng tuần/tháng hoặc sự kiện nghiêm trọng |

Đây là **gợi ý theo nhịp vận hành**, không phải SLA có sẵn của một tổ chức. Khi hệ thống cần xử lý incident khẩn cấp, không chờ bản báo cáo định kỳ: kích hoạt kênh xử lý sự cố/phát hành theo quy trình riêng.

### 2.2. Mỗi báo cáo phải có câu trả lời hành động

| Báo cáo | Ví dụ kết luận tốt | Kết luận kém |
| --- | --- | --- |
| Developer | “Sửa thiếu kiểm tra owner trong SubmissionService, thêm A/B regression test, review PR trước gate release” | “Có 13 High alerts” |
| AppSec | “2 BOLA confirmed trong dịch vụ Critical; ZAP chỉ đạt 60% authenticated operation coverage; cần retest 8 scenarios” | “ZAP xanh” |
| Management | “Rủi ro truy cập dữ liệu lớp học còn tồn tại trên 2 dịch vụ trọng yếu; cần cấp một sprint và giải quyết 1 exception sắp hết hạn” | “Security score 83/100” không rõ cách tính |

Báo cáo **có thể hành động** cần: vấn đề, hệ thống/owner, bằng chứng, mức ưu tiên, hành động tiếp theo và cách xác nhận thành công.

### 2.3. Nguyên tắc: một dữ liệu gốc, ba lớp trình bày

```mermaid
flowchart TD
    A["Semgrep results"] --> N["Normalized evidence store"]
    B["CodeQL SARIF"] --> N
    C["ZAP reports / HTTP evidence"] --> N
    D["API & integration tests"] --> N
    E["Asset inventory + ownership"] --> N
    F["Triage, exception, fix and retest events"] --> N
    N --> V["Validation: provenance, coverage, dedup,<br/>classification and metric definitions"]
    V --> DEV["Developer action view"]
    V --> SEC["AppSec risk & scan-quality view"]
    V --> MGR["Management decision view"]
```

Ba view **không được tự bịa ba định nghĩa “Critical finding” khác nhau**. Chúng có thể khác mức chi tiết, cách sắp xếp và quyền truy cập, nhưng phải dùng cùng canonical finding IDs, risk policy, time window và trạng thái đã xác minh.

### 2.4. Báo cáo là ảnh chụp tại thời điểm xác định

Mỗi báo cáo cần tối thiểu:

- `generated_at` theo UTC và **as_of_at** dùng để chốt dữ liệu.
- Thời kỳ quan sát `window_start`/`window_end` với quy ước biên rõ ràng.
- Danh mục assets, loại triển khai và phạm vi product/team.
- Các phiên bản scan/config/rules và bất thường làm số liệu không so sánh được.
- Nguồn dữ liệu, tỷ lệ missing data, cờ quality/coverage.
- Đơn vị và định nghĩa đo của mỗi chỉ số.
- Owner/approver; version của định nghĩa metric và báo cáo.

Không xuất báo cáo “tháng 11” nhưng lấy một số liệu tồn kho ngày 1/12, số khác ngày 7/12 mà không ghi ranh giới. Khi dữ liệu đến muộn, cần thể hiện snapshot/version để lần tái tạo không thay đổi âm thầm.

## 3. Phân biệt các lớp dữ liệu trước khi tổng hợp

### 3.1. Raw alert, canonical finding, test result và coverage gap

| Lớp | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Raw tool alert** | Một kết quả do công cụ trả về theo rule/run | Semgrep rule X cảnh báo tại file A |
| **Canonical finding** | Một vấn đề/root cause được nhóm chuẩn hóa và theo dõi | BOLA do Repository thiếu tenant filter |
| **Candidate finding** | Cần triage, chưa xác nhận ảnh hưởng | ZAP báo reflected input tại một route |
| **Verified finding** | Đã xác nhận điều kiện và tác động đủ theo policy | User A xem dữ liệu B trên fixture hợp lệ |
| **False positive** | Rule/alert không phản ánh vấn đề trong bối cảnh đã xác minh | Pattern không reachable, có protection phù hợp |
| **Coverage gap** | Một kiểm soát/route/role chưa được thực hiện hoặc xác minh | ZAP chỉ thấy login, API private không được test |
| **Tool failure** | Engine/scan/query chạy lỗi hoặc không hoàn tất | CodeQL DB incomplete; ZAP timeout |
| **Exception/risk acceptance** | Quyết định có giới hạn cho rủi ro xác định | Chấp nhận tạm thời một finding đến ngày cụ thể |

Các lớp này **không thể gộp vào một số “vulnerabilities = 18”** mà không xác định nghĩa. Một finding có thể có **nhiều raw alerts** từ CodeQL, Semgrep và ZAP; một raw alert có thể chưa có đủ bằng chứng để trở thành finding đã xác minh.

### 3.2. Ví dụ dedup

```text
Semgrep:
  java.lang.security.sql-injection
  SubmissionRepository.java:88

CodeQL:
  java/sql-injection
  SubmissionRepository.java:88, flow from Controller

API test:
  Request to /api/submissions/search reproduces unsafe query

Triage:
  Canonical finding FIND-017
  Root cause: dynamic SQL concatenation in search repository
  Linked evidence: Semgrep alert A, CodeQL alert B, API test C
```

Không lấy `3 alerts` thành `3 independent vulnerabilities` nếu cả ba bằng chứng trỏ cùng root cause. Nhưng **không gộp hai lỗi khác nhau** chỉ vì cùng CWE hoặc cùng file; dedup cần reviewer, scope và root-cause criteria.

### 3.3. Các trạng thái finding

Một state machine nội bộ mẫu:

```mermaid
stateDiagram-v2
    [*] --> Candidate
    Candidate --> Confirmed
    Candidate --> FalsePositive
    Candidate --> NotApplicable
    Candidate --> NeedsEvidence
    NeedsEvidence --> Candidate
    Confirmed --> Assigned
    Assigned --> FixProposed
    FixProposed --> RetestPending
    RetestPending --> VerifiedFixed
    RetestPending --> Assigned: failed retest
    VerifiedFixed --> Reopened: observed again
    Reopened --> Assigned
    Confirmed --> AcceptedRisk
    AcceptedRisk --> Assigned: expired / revoked
```

Các nhãn chỉ là **workflow minh họa do tổ chức thiết kế**. Không có nghĩa Semgrep/CodeQL/ZAP tự sinh những trạng thái này. Tổ chức cần định nghĩa ai được chuyển trạng thái, evidence nào bắt buộc và cách lưu audit trail.

### 3.4. Một lỗ hổng có nhiều thời điểm

| Thời điểm | Ý nghĩa |
| --- | --- |
| `first_observed_at` | Công cụ hoặc con người lần đầu nhìn thấy tín hiệu |
| `triaged_at` | Reviewer đưa kết luận đầu tiên |
| `confirmed_at` | Đủ bằng chứng xác nhận rủi ro |
| `assigned_at` | Có owner sửa lỗi |
| `fix_merged_at` | Commit chứa fix được merge |
| `deployed_at` | Artifact đã sửa được triển khai tới môi trường đích |
| `retested_at` | Kiểm lại behavior trên artifact phù hợp |
| `verified_fixed_at` | Được đóng theo tiêu chí xác minh |
| `reopened_at` | Lỗi tái xuất hiện hoặc xác minh thất bại |

Không mặc định `fix_merged_at` bằng `verified_fixed_at`. Source đã đổi nhưng production vẫn chạy image cũ, hoặc scanner không auth được nên chưa retest, thì việc “đóng sau merge” có thể làm đẹp chỉ số mà không giảm rủi ro thực.

## 4. Mô hình dữ liệu chung cho cả ba nhóm

### 4.1. Các thực thể cốt lõi

| Thực thể | Khóa và trường cần có | Vì sao |
| --- | --- | --- |
| **Asset** | `asset_id`, service, owner team, environment, criticality | Định danh đúng hệ thống, tránh trộn staging/production |
| **Source/build** | Repository, commit SHA, tree SHA khi có, artifact digest | Chứng minh bản mã/quá trình triển khai được kiểm |
| **Scan run** | `run_id`, tool, version, scanner config, started/finished, execution state | Phân biệt scan hoàn tất với lỗi công cụ |
| **Scope snapshot** | Asset/route/method/role inventory, excludes, approval, revision | Mẫu số coverage và tính hợp lệ |
| **Raw alert** | `alert_id`, `run_id`, rule ID, location, severity, fingerprint, evidence ref | Giữ tín hiệu gốc |
| **Canonical finding** | `finding_id`, root-cause summary, category, affected asset, risk, owner | Thống nhất tracking giữa nhiều tools |
| **Triage event** | Previous/next state, reviewer, time, rationale, evidence | Audit trail, kiểm chất lượng phân loại |
| **Remediation event** | Fix PR/commit, deployed artifact, tests, verification | Đo “đã sửa thật” |
| **Exception** | Reason, approver, compensating control, expiry, affected scope | Theo dõi residual accepted risk |
| **Coverage evidence** | Scenario ID, route/method/identity, status, precondition, assertion | Chứng minh DAST đã thực sự kiểm |

Một raw alert hoặc finding có thể liên kết nhiều assets và test runs. Không xây mô hình “một row = một alert = một lỗ hổng = một PR” vì điều đó làm các số liệu sửa lỗi và tái xuất hiện sai.

### 4.2. Quan hệ một–nhiều

```mermaid
flowchart TD
    AS["Asset / product / team"] --> RUN["Scan runs"]
    AS --> FIN["Canonical findings"]
    RUN --> RAW["Raw alerts"]
    RUN --> COV["Coverage observations"]
    RAW --> MAP["Evidence-to-finding mapping"]
    MAP --> FIN
    FIN --> TRI["Triage and lifecycle events"]
    FIN --> FIX["Fix / deploy / retest evidence"]
    FIN --> EXC["Approved exceptions"]
    RUN --> SRC["Commit / build / tool provenance"]
```

**Map alert tới finding** có thể nhiều–nhiều trong một số tình huống: một alert path mô tả nhiều vấn đề cần tách; nhiều alerts cùng chỉ một vấn đề. Khi số liệu cần duy nhất, phải ghi **dedup policy** và cách đếm.

### 4.3. Schema JSON minh họa

```json
{
  "report_snapshot": {
    "as_of_at": "2026-12-07T12:00:00Z",
    "window_start": "2026-11-30T00:00:00Z",
    "window_end_exclusive": "2026-12-07T00:00:00Z",
    "metric_definition_version": "metrics-v1"
  },
  "asset": {
    "id": "learning-api",
    "owner_team": "backend-learning",
    "criticality": "high",
    "environment": "staging"
  },
  "scan_run": {
    "id": "RUN-042",
    "tool": "ZAP",
    "tool_version": "record-actual-version",
    "source_commit": "record-actual-commit",
    "artifact_digest": "record-actual-image-digest",
    "scope_revision": "scope-v3",
    "execution": "completed",
    "authenticated_identity_verified": true,
    "required_scenarios": 20,
    "verified_scenarios": 12
  },
  "canonical_finding": {
    "id": "FIND-017",
    "category": "Broken object-level authorization",
    "risk": "high",
    "state": "confirmed",
    "first_observed_at": "2026-12-01T09:00:00Z",
    "owner": "backend-learning",
    "evidence_ids": ["ALERT-031", "API-TEST-004"]
  }
}
```

Đây là **schema nội bộ ví dụ**. Các chuỗi `record-actual-...` bắt buộc thay bằng dữ liệu quan sát khi triển khai. Trong thực tế, mỗi entity nên có bảng/bộ sưu tập riêng thay vì một JSON duy nhất; không nhầm `authenticated_identity_verified=true` trong ví dụ với bằng chứng thật đã chạy.

### 4.4. Data contract cho scanner

Mỗi adapter Semgrep/CodeQL/ZAP nên tạo tối thiểu:

```text
run_id
asset_id
source_commit / artifact_digest where applicable
tool_name and tool_version
ruleset/query_pack/scan_policy_revision
scope_revision
start/end UTC
execution_state
tool_error_count and warning_count
raw_alerts with stable source references
coverage_evidence or explicit "not measured"
artifact checksum / evidence pointers
```

Không điền `coverage=100%` chỉ vì công cụ không cung cấp coverage. Đánh dấu **unknown/not measured** và lập phép đo riêng nếu required.

### 4.5. Những trường không nên đưa vào report phổ thông

Một raw SARIF hoặc HTTP archive có thể chứa source path, code snippets, auth headers, session cookies, parameter values và dữ liệu cá nhân. Báo cáo chung cần lưu **reference/ID có kiểm soát**, không nhúng toàn bộ raw evidence. Đặc biệt không đặt token thật vào một dashboard quản lý hay gửi qua email định kỳ.

## 5. Chuẩn hóa dữ liệu và bảo đảm khả năng so sánh

### 5.1. Một dòng cảnh báo phải có provenance

Semgrep và CodeQL kiểm **mã nguồn**; ZAP kiểm **ứng dụng đang chạy**. Muốn nói hai kết quả cùng thuộc một release, cần liên kết:

```text
Git source commit
    -> CI build record
    -> container/JAR digest
    -> staging deployment identity
    -> ZAP target origin and run

Git source commit
    -> Semgrep scanned files + ruleset
    -> CodeQL database + query pack/version
    -> SAST findings
```

Nếu ZAP đang quét image B nhưng Semgrep/CodeQL báo từ commit A, phải ghi rõ; không trộn thành “release B đã được kiểm cả SAST/DAST” nếu không có evidence phù hợp.

### 5.2. Khái niệm cohort

Một **cohort so sánh** là tập assets/runs được giữ theo định nghĩa và ranh giới tương đương. Ví dụ:

| Dimension | Baseline | Current | Có so trực tiếp? |
| --- | --- | --- | --- |
| Repo/module | learning-api | learning-api | Có |
| Tool | Semgrep | Semgrep | Có nếu version/rules được kiểm |
| Ruleset | security-v2 | security-v3 | Không nên so raw counts như source change |
| File coverage | 1.000 files | 650 files | Không |
| DAST auth coverage | 90% | 30% | Không |
| Environment | staging image A | staging image B | Có thể so nếu test scope/identity/data tương đương |

Thay đổi ruleset không làm số liệu vô dụng, nhưng dashboard phải hiển thị **change annotation** và có baseline phù hợp. Khi phải nâng cấp công cụ, có thể chạy song song baseline cũ/mới trên cùng snapshot nếu chi phí cho phép.

### 5.3. Không so số lượng tuyệt đối khi mẫu số thay đổi

Ví dụ:

```text
Week 1: 20 confirmed findings / 10 scanned services
Week 2: 15 confirmed findings / 5 scanned services
```

Số findings giảm từ 20 xuống 15 **không chứng minh rủi ro giảm**: số dịch vụ được kiểm cũng giảm một nửa. Cần xem danh mục tài sản cố định, coverage, risk severity và trạng thái thực tế. Ngược lại, phát hiện tăng do mở rộng quét có thể chứng minh năng lực phát hiện tốt hơn, không nhất thiết có nhiều lỗi mới sinh ra.

### 5.4. Ba dấu mốc thời gian của số liệu

- **Event time:** thời điểm sự kiện phát sinh trên hệ thống/tool.
- **Ingestion time:** thời điểm data pipeline nhận sự kiện.
- **Report as-of time:** thời điểm chốt dữ liệu để hiển thị.

Nếu scan hoàn tất 23:50 nhưng dữ liệu được nhập lúc 00:10 ngày hôm sau, báo cáo theo event time và theo ingestion time có thể khác nhau. Công bố định nghĩa sử dụng, watermark của nguồn và cách xử lý late-arriving events.

### 5.5. Tính nhất quán trạng thái trong lifecycle

Khi một finding vừa được triage là FP, một alert raw vẫn còn trong tool dashboard. **Canonical finding view** phải thể hiện kết luận đã review và không đếm nó là confirmed open. Tuy nhiên, không xóa raw alert khỏi audit record; khi rule/model mới hoặc tình trạng code thay đổi, reviewer cần có lịch sử.

### 5.6. Chính sách dedup và reopening

| Tình huống | Cách xử lý đề xuất |
| --- | --- |
| Semgrep và CodeQL báo cùng root cause | Link hai alerts tới một canonical finding |
| Cùng CWE nhưng ở hai service độc lập | Thường giữ hai findings/owners |
| Finding vẫn còn qua nhiều scans | Không tạo finding mới mỗi scan |
| Fix merged nhưng deployment chưa cập nhật | Chưa verified fixed tại môi trường đích |
| Finding tái xuất hiện sau khi verified fixed | Reopen hoặc tạo recurrence theo policy, giữ liên kết |
| Rule đổi tên ID | Duy trì mapping rule IDs/versions, không tự kết luận finding khác |
| Location đổi do refactor | Đánh giá fingerprint và root cause, không chỉ số dòng |

Nếu đội thay đổi dedup policy, phải ghi **metric version**. Không âm thầm hồi tố khiến dashboard tuần trước không thể tái tạo.

## 6. Bộ chỉ số chung: tính đúng trước khi chọn biểu đồ

### 6.1. Một metric cần được định nghĩa như một hợp đồng

Với mỗi chỉ số, ghi:

1. **Tên** và mục đích ra quyết định.
2. **Tử số**: đếm những đơn vị nào, theo điều kiện gì?
3. **Mẫu số**: quần thể nào đủ điều kiện và được đánh giá?
4. **Cửa sổ thời gian** và mốc event/as-of dùng để đếm.
5. **Đơn vị**: findings, assets, scenarios, days, runs, percent.
6. **Filter**: environment, severity, status, team, criticality.
7. **Nguồn** và điều kiện dữ liệu đủ tin cậy.
8. **Hạn chế**: metric có thể bị game hoặc sai lệch thế nào?
9. **Owner** và metric definition version.

Ví dụ, chỉ số “coverage 80%” không có ý nghĩa nếu không biết **80% route, 80% source files, 80% test scenarios hay 80% assets**, dưới identity và environment nào.

### 6.2. Độ bao phủ tài sản

**Asset scan coverage** trong một chu kỳ:

```text
Eligible critical assets = 10
Assets with qualifying scan evidence in window = 8

Asset scan coverage = 8 / 10 = 80%
```

Một qualifying scan cần đúng tool/scope và trạng thái thực thi theo policy. Nếu một asset có job chạy lỗi nhưng tạo report rỗng, không tự tính asset đó “đã scan”. Có thể báo riêng: 8 covered, 1 tool error, 1 not scheduled.

### 6.3. Độ bao phủ kịch bản DAST

**Verified scenario coverage**:

```text
Required scenarios for selected assets: 25
Scenarios with valid preconditions, right auth and assertions: 15

Verified scenario coverage = 15 / 25 = 60%
```

Một scenario có thể là một tổ hợp:

```text
route × HTTP method × role × tenant × resource state × assertion
```

Không đếm một route được import OpenAPI như đã verified. Đừng tự giảm mẫu số bằng cách exclude những test khó; approved N/A/exception cần được trình bày riêng và chịu chính sách.

### 6.4. Scanner execution completion

Định nghĩa:

```text
Planned qualifying scan runs: 10
Completed per required job/config: 8
Partial: 1
Tool error: 1

Execution completion rate = 8 / 10 = 80%
```

Metric này cho biết **độ tin cậy vận hành scanner**, không đo ứng dụng có ít lỗ hổng. Với ZAP có thể theo dõi cả crawl, authenticated checks và active/passive scan completion. Với CodeQL cần bảo đảm database/extraction và query execution hoàn tất. Với Semgrep cần kiểm lỗi parse, missing files và scan mode.

### 6.5. Authenticated DAST coverage

Ví dụ policy yêu cầu kiểm 20 scenarios bằng user test hợp lệ:

```text
Required authenticated scenarios: 20
Scenarios reached with verified identity: 12
Scenarios with completed assertions: 10

Auth reachability = 12 / 20 = 60%
Verified auth coverage = 10 / 20 = 50%
```

Nếu ZAP chỉ thấy trang login hoặc session hết hạn giữa scan, những request phía sau **không thể tính là đã kiểm authorization**. Báo completion và authenticated coverage riêng, không coi một status 200 trả trang login là bằng chứng login thành công.

### 6.6. Tỷ lệ triage hoàn tất

Trong cohort **raw alerts cần triage** của một kỳ:

```text
Alerts requiring a decision: 40
Alerts reviewed with documented outcome: 32

Triage completion = 32 / 40 = 80%
Pending = 8
```

Đừng gọi “32/40 là 80% lỗ hổng đã sửa”. Triage là quá trình **xác minh/phân loại**. Finding fix là một sự kiện khác.

### 6.7. False positive và precision: cần mẫu số rõ

Giả sử 25 raw alerts đã được reviewer kết luận:

```text
True positive alerts: 20
False positive alerts: 5
Unreviewed alerts: 15 (excluded from reviewed-cohort denominator)

Observed FP proportion among reviewed alerts = 5 / 25 = 20%
Observed precision among reviewed alerts   = 20 / 25 = 80%
```

**Đây không phải precision toàn bộ scanner** nếu 15 unreviewed alerts bị chọn lọc theo severity/rule hoặc team. Cần báo thêm review coverage và selection bias. Recall/false-negative rate yêu cầu tập ground truth đủ đại diện hoặc test cases được gán nhãn; không thể suy từ raw alerts hiện có.

### 6.8. Thời gian triage và khắc phục

Một số định nghĩa cần tách:

- **Time to triage:** `triaged_at - first_observed_at`.
- **Time to confirmation:** `confirmed_at - first_observed_at`.
- **Time to fix merged:** `fix_merged_at - confirmed_at`.
- **Time to verified remediation:** `verified_fixed_at - confirmed_at`.
- **Time to deployment:** `deployed_at - fix_merged_at`.
- **Open finding age:** `as_of_at - confirmed_at` đối với findings còn unresolved.

Không gọi tất cả là `MTTR`. Cần định nghĩa **điểm bắt đầu/kết thúc và quần thể được tính**. Dùng p50, p90/p95 hoặc phân phối theo risk/category khi đủ mẫu; trung bình đơn lẻ có thể bị vài giá trị cực đoan làm lệch. Những finding còn mở chưa có ngày kết thúc là **right-censored**: đừng bỏ qua chúng rồi công bố MTTR cải thiện mà không xem open-age backlog.

### 6.9. Tỷ lệ đáp ứng thời hạn sửa

Ví dụ một chính sách nội bộ đặt due date cho confirmed High findings:

```text
Confirmed High findings due by report cutoff: 10
Verified fixed by their own due_at: 7
Still open or verified after due_at: 3

On-time verified remediation = 7 / 10 = 70%
```

Đây chỉ là **ví dụ chính sách**, không phải SLA tiêu chuẩn của Semgrep/CodeQL/ZAP. Phải phân biệt exception/accepted risk với verified fix. Một finding được **chấp nhận rủi ro** vẫn có thể còn tồn tại; không đếm nó như đã sửa đúng hạn.

### 6.10. Reopen và recurrence

Ví dụ:

```text
Findings verified fixed in prior comparable cohort: 20
Of these, 2 reopened within defined observation window

Observed reopen rate = 2 / 20 = 10%
```

Cần nêu **cửa sổ quan sát**, ví dụ 90 ngày sau khi verified fixed. Nếu cohort mới chỉ được theo dõi 5 ngày, so trực tiếp với cohort đã theo dõi đủ 90 ngày dễ gây sai lệch. Không nhầm một issue tái phát với cùng rule xuất hiện ở một lỗi độc lập khác.

## 7. Chỉ số không nên dùng riêng để phán đoán hiệu quả

### 7.1. “Số alerts giảm” có thể có nhiều nguyên nhân

| Thay đổi quan sát | Các cách giải thích |
| --- | --- |
| 100 → 50 raw alerts | Đã sửa lỗi, đổi rules, giảm số file/route, suppressions, scanner lỗi |
| 5 → 20 confirmed findings | Mã mới lỗi hơn, hoặc tăng coverage/triage chất lượng |
| 0 DAST High | Có thể ít lỗ hổng, hoặc chỉ quét login |
| MTTR closed findings giảm | Sửa nhanh hơn, hoặc chỉ đóng easy findings |
| 100% scans completed | Không chứng minh authentication/fixture/coverage đạt |
| 95% tests passed | Cần biết có test security critical bị exclude hay không |

Mọi biểu đồ xu hướng nên kèm **scope coverage, scan health và policy/ruleset annotations**. Khi danh mục assets thay đổi, báo theo fixed cohort hoặc nêu điều chỉnh mẫu số.

### 7.2. CWE count không phải số rủi ro độc lập

Một finding có thể liên kết nhiều CWE; một CWE có thể bao gồm hàng trăm occurrences. Nếu báo tổng CWE occurrences, phải gọi đúng tên. Đừng dùng tổng CWE làm denominator “vulnerabilities fixed”.

### 7.3. CVSS không thay business impact

CVSS là một nguồn thông tin về mức nghiêm trọng kỹ thuật, nhưng quyết định ưu tiên còn cần:

- Khả năng khai thác trong bối cảnh cụ thể.
- Reachability từ attacker phù hợp.
- Mức nhạy cảm dữ liệu và asset criticality.
- Khả năng lan truyền giữa tenants/roles.
- Có compensating controls thực sự hiệu lực hay không.
- Phơi nhiễm production/deployment và trạng thái fix.

Đừng dùng điểm CVSS để tự suy ra “xác suất sự cố hàng tháng” nếu không có dữ liệu/ mô hình được chứng minh. Báo **risk category và rationale** thay vì một số “security score” mơ hồ.

### 7.4. Weighted score dễ che blocker

Ví dụ dashboard trung bình 90/100 nhưng vẫn có một BOLA Critical trên production. Một số trung bình cao **không xóa được hard blocker**. Nếu tổ chức dùng score, phải công bố trọng số, denominator, missing-data rule và quyết định nào **không được score bù trừ**.

### 7.5. Không xếp hạng team bằng raw finding counts

Một team có nhiều alerts có thể sở hữu phần code lớn hơn, bị quét kỹ hơn hoặc chủ động báo cáo tốt hơn. So sánh team cần chuẩn hóa theo asset criticality, coverage, quy mô phần mềm, code churn, risk exposure và các hạn chế phương pháp. Tránh dashboard biến thành công cụ gây áp lực làm ẩn findings.

### 7.6. Minh họa hiệu ứng Simpson

Nếu team A cải thiện một số module nhưng đồng thời bổ sung nhóm sản phẩm rủi ro cao vào scanner, tỷ lệ findings trên assets toàn team có thể tăng dù mỗi nhóm module riêng được cải thiện. Để phân tích, chia theo **cohort ổn định, asset criticality và scan coverage**, không kết luận từ tổng hợp duy nhất.

### 7.7. Báo cáo “không đủ dữ liệu” là một kết quả hợp lệ

Khi không thể xác nhận baseline, ruleset, authentication coverage hoặc tính đầy đủ của bộ dữ liệu, báo cáo cần:

```text
Trend: NOT COMPARABLE
Reason: DAST authenticated coverage changed from 90% to 25%
Action: Repair session handling and rerun required scenarios
Owner: AppSec / platform team
```

Không vẽ một mũi tên xanh đi xuống như thể đó là bằng chứng đã giảm rủi ro.

## 8. Báo cáo dành cho nhóm phát triển: “Tôi cần sửa gì?”

### 8.1. Mục tiêu và đơn vị theo dõi

Developer không cần đọc mọi cảnh báo của mọi team. **Developer Action Report** nên xuất theo repo/service/owner và ưu tiên:

1. Các canonical findings **confirmed** có trách nhiệm sửa.
2. Candidate findings cần developer cung cấp thông tin để triage.
3. Sự cố scanner/test ảnh hưởng PR, có hướng xử lý cụ thể.
4. Findings đã có fix PR nhưng thiếu verified retest.
5. Các vấn đề mới phát sinh do thay đổi hiện tại (khi baseline so sánh hợp lệ).

Một work queue thường phù hợp hơn biểu đồ. Mỗi dòng phải trả lời **ai sở hữu, nằm ở đâu, tại sao quan trọng, sửa thế nào và khi nào xong**.

### 8.2. Các trường bắt buộc

| Trường | Mục đích |
| --- | --- |
| Finding ID và link ticket | Không tạo issue trùng khi scanner chạy lại |
| Asset/service/repository | Developer tìm đúng codebase |
| Risk/priority và policy reason | Biết thứ tự xử lý, không chỉ tool severity |
| Affected commit/build | Không debug nhầm version |
| Source location hoặc API route | Điều hướng nhanh tới root cause |
| Evidence summary | Code flow/HTTP behavior, role/fixture có kiểm soát |
| Fix guidance | Đề xuất class/control, không chỉ báo “add validation” |
| Owner/team | Ai chịu trách nhiệm |
| Due date/status | Có cam kết và workflow |
| Retest acceptance criteria | Điều kiện đóng issue |
| Scan/coverage caveat | Biết thiếu bằng chứng chỗ nào |

### 8.3. Mẫu bảng công việc hằng ngày

Giả sử đang quản lý ứng dụng thử nghiệm `learning-api`:

| ID | Ưu tiên | Nơi cần sửa | Bằng chứng ngắn | Hành động | Owner | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| FIND-017 | High | `SubmissionService` / `SubmissionRepository` | Student A đọc submission B; test fixture valid | Ràng buộc owner/tenant, thêm A/B regression | Backend A | Confirmed |
| FIND-018 | Medium | `SearchRepository` | Semgrep và CodeQL liên kết cùng luồng SQL nối chuỗi | Parameter binding và test input | Backend B | Fix proposed |
| FIND-019 | Medium | Gateway response headers | ZAP thấy header thiếu ở staging ingress | Review edge config, xác minh response cuối | Platform | Needs triage |
| GAP-004 | Coverage | `/api/grades/{id}` | ZAP redirect login khi chạy dưới Teacher | Sửa login/session automation; chạy lại kịch bản | QA/AppSec | Inconclusive |

**Các dữ kiện trong bảng đều là minh họa.** Việc ZAP phát hiện một header thiếu ở staging không tự chứng minh production thiếu header; report phải nêu môi trường và expected contract.

### 8.4. Mẫu “finding detail” developer có thể dùng

```markdown
### FIND-017 — Object-level authorization missing

Asset: learning-api (staging build B)
Owner: backend-learning
Risk: High (confirmed in a controlled A/B fixture)
Status: Assigned

Root cause:
- Repository/service retrieves the submission by ID without
  applying the authenticated subject's ownership/tenant policy.

Evidence:
- Positive: Student B reads B -> permitted
- Positive: Student A reads A -> permitted
- Negative: Student A reads B -> unexpectedly permitted
- Exact test/build reference: EVID-028, DIGEST-B

Required change:
- Enforce object policy in service/repository boundary.
- Do not trust an owner/tenant ID supplied by the caller.
- Add both allowed and denied regression cases.

Definition of done:
- Fix reviewed and merged.
- Tests pass on fixed source.
- Deployed staging build is linked to fix commit.
- Negative API test denies A->B; positives still succeed.
- AppSec verifies closure in the specified environment.
```

Không gắn raw session cookie, token, PII hoặc thông tin học viên thật vào issue. Link evidence trong kho hạn chế truy cập; developer chỉ cần fixture và dấu vết tái hiện **trên sandbox được phép**.

### 8.5. Phân loại việc theo vòng đời

| Bucket | Câu hỏi / hành động |
| --- | --- |
| **New confirmed** | Bắt đầu sửa, ưu tiên theo risk và phạm vi ảnh hưởng |
| **Needs developer clarification** | Cần giải thích reachability, framework sanitization, business policy |
| **Fix in progress** | Liên kết PR và test plan |
| **Retest pending** | Mã đã sửa nhưng chưa xác minh trên artifact đúng |
| **Reopened** | Tìm vì sao regression hoặc release mismatch |
| **Overdue** | Cần xử lý/escalate hoặc ngoại lệ có approval |
| **Not actionable due to tool/setup** | Hướng dẫn sửa scan build/auth/scope; không gọi code bug |

Việc “đóng ticket” không đồng nghĩa “rủi ro đã được giảm” nếu pipeline đánh dấu completed khi chưa deploy/retest.

### 8.6. Mẫu báo cáo theo pull request

Một báo cáo PR ngắn nên có:

```text
PR: #123 / commit B
SAST:
  Semgrep: completed, required ruleset version R1
  CodeQL: completed, database from commit B, query pack Q1
DAST:
  Staging image digest: B
  ZAP execution: completed
  Required authenticated scenarios: 20
  Verified: 10 (50%)
  Gap: 10 (login/session handling)
Findings:
  Confirmed blockers: 1 (FIND-017)
Decision:
  FAIL (confirmed blocker) + coverage gap
Owner action:
  Backend fix owner check; QA fix DAST authentication
```

Một PR nhỏ không cần cột dashboard tài chính hay hàng trăm counters; đây là **bằng chứng thay đổi có thể hành động**. Nếu PR chạy chưa có deployment preview, không bịa kết quả DAST.

### 8.7. Dữ liệu nào nên ẩn khỏi developer khác team?

Developer team A có thể cần xem test case, source location của app A và đường dẫn bằng chứng A. Họ không mặc nhiên cần raw requests liên quan tenant/team khác, security exceptions toàn doanh nghiệp hoặc secrets từ scanner. Dùng RBAC/ABAC và object-level access checks cho nội dung báo cáo, không chỉ ẩn một cột UI.

## 9. Báo cáo dành cho AppSec: “Chúng ta có thấy đúng rủi ro không?”

### 9.1. Mục tiêu

**AppSec Risk & Scan-Quality Report** phải kết hợp **risk inventory** với **chất lượng nguồn phát hiện**. Một biểu đồ có thể giảm findings nhưng hệ thống trở nên kém an toàn khi scan coverage giảm; AppSec cần nhìn thấy cả hai.

Nội dung tối thiểu:

- Findings confirmed/needs triage/FP/accepted risk.
- Severity, exposure, affected critical assets và owner.
- Aging, SLA overdue, remediation retest, reopen.
- Scan completions, errors, partial/canceled, stale results.
- Source/build/tool/ruleset provenance và denominator changes.
- SAST source/module coverage; DAST route/method/role/authenticated coverage.
- Dedup mapping, precision/FP noise theo cohort đã review.
- Exceptions sắp hết hạn, compensating controls, risk acceptance.
- Các phép kiểm bắt buộc chưa có evidence và việc cần làm.

### 9.2. Mẫu bảng tình hình theo cohort

| Chỉ số (cùng snapshot) | Giá trị minh họa | Cần diễn giải |
| --- | ---: | --- |
| Critical assets trong danh mục | 10 | Mẫu số được duyệt |
| Critical assets có scan hợp lệ trong kỳ | 8 | 80% asset scan coverage |
| Planned scan runs | 10 | Plan/schedule gốc |
| Runs completed | 8 | 80% execution completion |
| Authenticated scenarios bắt buộc | 20 | Theo risk policy |
| Authenticated scenarios verified | 10 | 50% verified auth coverage |
| Raw alerts cần triage | 40 | Không phải 40 lỗ hổng |
| Raw alerts đã triage | 32 | 80% triage completion |
| Confirmed open canonical findings | 6 | Theo lifecycle as-of |
| Confirmed High quá hạn | 2 | Escalation cần chủ sở hữu |
| Exceptions sắp hết hạn | 1 | Cần tái xét quyết định |

Các số liệu trên dùng các **mẫu số khác nhau** vì đo **khác khái niệm**. Không cộng `8 completed runs + 10 verified scenarios` thành “18 security tests passed”.

### 9.3. Hiển thị backlog theo trạng thái

```text
Open confirmed findings: 6
  High:   2
  Medium: 3
  Low:    1

Candidates pending evidence: 4
False positive decisions in period: 5
Verified fixes in period: 3
Risk-accepted findings still unresolved: 1
```

Tập `risk-accepted` có thể **nằm trong open unresolved**, tùy policy quản lý trạng thái; cần định nghĩa rõ để tránh double-count trong tổng. Số candidates pending không được tính là confirmed open, nhưng vẫn là **triage workload**.

### 9.4. Một “scan quality scorecard” tốt hơn tổng alerts

| Trục | Metric đề nghị | Khi yếu cần làm gì? |
| --- | --- | --- |
| Tool health | Completed / planned; errors/partial | Sửa runner, build, config, timeout |
| SAST coverage | Modules/files bắt buộc đã được scan | Sửa include/exclude, build scope |
| DAST coverage | Verified scenarios / required | Thêm auth/fixtures/API routes |
| Triage | Reviewed alerts / review queue | Bổ sung reviewer/automated dedup |
| Finding quality | FP proportion of reviewed cohort | Tuning rules, suppression có giải thích |
| Remediation | Verified fixed by due date | Escalation, fix prioritization |
| Provenance | Runs có đủ commit/digest/rules/version | Sửa artifact metadata pipeline |
| Exceptions | Exception có owner/expiry/controls | Thu hồi hoặc renew có phê duyệt |

Không cần gộp các trục thành một điểm tổng hợp. Đưa từng chỉ số kèm confidence/coverage và giới hạn để người đọc biết **vì sao một con số thay đổi**.

### 9.5. Cách phân loại “0 findings”

| Trường hợp | AppSec ghi gì? |
| --- | --- |
| Full required scan, đúng scope/auth, không có findings | No findings observed within verified coverage |
| CodeQL database thiếu module | Inconclusive SAST coverage; fix extraction |
| Semgrep ruleset bị sửa để bỏ rules bắt buộc | Policy violation / coverage gap |
| ZAP session expired | Inconclusive authenticated DAST |
| ZAP scan canceled giữa chừng | Partial/canceled; không đủ bằng chứng |
| DAST chỉ quét trang public | Private/API controls not exercised |
| Mọi route nguy hiểm được exclude có approval | Explicit exclusions + alternative evidence/remaining risk |

**Không có finding ≠ không có lỗ hổng.** Đây là câu bắt buộc trong báo cáo AppSec nếu còn giới hạn phát hiện hoặc coverage.

### 9.6. Báo cáo các ngoại lệ

| Finding | Risk | Vì sao chưa sửa | Chủ sở hữu | Compensating control | Hết hạn |
| --- | --- | --- | --- | --- | --- |
| FIND-020 | Medium | Framework migration đang triển khai | Platform | Route restricted, additional monitoring | 2027-01-15 |

Các tên/ngày là ví dụ. AppSec phải kiểm thực tế compensating control và hiệu lực; một ngoại lệ hết hạn không tự biến finding thành fixed. Management có thể cần phê duyệt phần rủi ro còn lại; Developer cần biết action để loại bỏ ngoại lệ.

### 9.7. Kênh phản hồi vào rule engineering

Từ FP/FN và coverage, AppSec cần rút ra:

- Rule nào gây nhiễu trên framework nội bộ?
- Semgrep pattern nào cần semantic constraints hoặc test cases?
- CodeQL query/model nào thiếu source/sink hoặc nhầm sanitizer?
- ZAP scan nào không auth, bị WAF chặn, hoặc bỏ sót API routes?
- Có cần thêm positive/negative security regression fixtures?
- Có cần thay test method/permission/exception thay vì đổi rule?

Mọi tuning rule phải version-control và review. **Tắt rule để làm dashboard xanh** không phải cải thiện hiệu quả bảo mật.

## 10. Báo cáo dành cho quản lý: “Cần quyết định gì và vì sao?”

### 10.1. Tránh biến báo cáo thành bản dump kỹ thuật

Đối với quản lý, báo cáo hiệu quả nên vừa **ngắn**, vừa không bỏ những ràng buộc cần thiết:

1. **Kết luận và điều kiện:** mức rủi ro hiện tại, những gì đã kiểm và chưa kiểm.
2. **Thay đổi trong kỳ:** confirmed risk, coverage, tốc độ xử lý; chú thích khi không so được.
3. **Ảnh hưởng kinh doanh:** dịch vụ/hành trình nhạy cảm liên quan.
4. **Quyết định cần phê duyệt:** ưu tiên sprint, owner, exception hoặc chặn release.
5. **Khả năng kiểm chứng:** link đến AppSec evidence có phân quyền.

Không cần liệt kê mọi file/line. Tuy nhiên, không được lược bỏ một **blocker** hoặc che tình trạng coverage thấp chỉ để bảng trình bày gọn.

### 10.2. Một trang executive summary mẫu

```markdown
# Security effectiveness summary — Learning Platform

As of: 2026-12-07 12:00 UTC
Scope: 10 critical assets; staging+production exposure
       assessed only where deployment evidence is available
Evidence quality: PARTIAL

Risk statement:
- 6 confirmed unresolved findings across selected assets.
- 2 are High and past their approved due dates.
- One BOLA issue affects an application handling student data
  in a controlled test environment.
- Production exposure is NOT yet established by this report.

Control health:
- Asset scan coverage: 8/10 (80%).
- Required authenticated DAST verification: 10/20 (50%).
- Tool completion: 8/10 planned runs (80%).
- Trends versus previous period: not comparable for DAST
  until session/coverage issues are resolved.

Decisions requested:
1. Assign a backend owner to verified High authorization defects.
2. Allocate QA/AppSec time to restore DAST authenticated coverage.
3. Review exception EX-01 before its expiry.

Next review:
- Re-evaluate after retest on matching build and verified coverage.
```

Đây là **báo cáo giả định phục vụ giảng dạy**, không khẳng định một hệ thống thật có dữ liệu học viên bị lộ. Điểm quan trọng là **không đánh đồng lỗi được xác minh ở staging với tình trạng production** khi thiếu deployment/evidence tương ứng.

### 10.3. Dùng narrative thay vì chỉ tô đỏ/xanh

Ví dụ:

> “Tỷ lệ scan hoàn tất tăng trong kỳ, nhưng coverage DAST có xác thực chưa đạt điều kiện để kết luận xu hướng giảm lỗ hổng. Hai finding High đã xác minh còn quá hạn; ưu tiên khắc phục và retest trước quyết định phát hành. Cần đầu tư cải thiện test identities và session verification để phục hồi coverage.”

Một đoạn có **kết quả, mức độ chắc chắn và quyết định** có giá trị hơn một “security score = 93” không giải thích.

### 10.4. Nhóm chủ đề quản lý cần theo dõi

| Góc nhìn | Đo gì? | Quyết định thường gắn với |
| --- | --- | --- |
| Exposure | Confirmed unresolved risks trên critical assets | Ưu tiên remediation/mitigation |
| Responsiveness | Overdue và time to verified fix | Nguồn lực/sprint/ownership |
| Assurance | Asset + scenario coverage, scan health | Đầu tư QA/AppSec, tooling |
| Governance | Exceptions hết hạn, kiểm soát thay thế | Chấp thuận/không chấp thuận rủi ro |
| Change | Xu hướng risk trên cohort so được | Điều chỉnh ưu tiên sản phẩm |
| Confidence | Data completeness và coverage caveat | Có thể tin báo cáo để ra quyết định không? |

### 10.5. Phân biệt nguy cơ, xác suất và thiệt hại

Không tự quy `6 High findings` thành “60% khả năng mất dữ liệu” hoặc một con số tiền tổn thất. Nếu tổ chức có mô hình định lượng rủi ro riêng, các giả định và đầu vào phải được review. Khi chưa có mô hình, báo **mức ưu tiên tương đối và business impact category** với mức chắc chắn và bằng chứng phù hợp.

### 10.6. Một quyết định quản lý được ghi như thế nào?

```yaml
decision_record:
  id: "SEC-DEC-042"
  scope: "learning-api"
  requested_action: "Prioritize verified High authorization fix"
  rationale:
    - "Confirmed finding FIND-017"
    - "Asset business criticality: high"
    - "Remediation due date exceeded"
  owner: "engineering-lead"
  approver: "authorized-risk-owner"
  decision: "pending"
  target_review_date: "2026-12-14"
  evidence_refs:
    - "FIND-017"
    - "RISK-REPORT-042"
  limitations:
    - "Production exploitability requires separate verification"
```

Đây là schema minh họa. `decision: pending` không phải phê duyệt. Quyết định chấp nhận rủi ro phải tuân quyền quản trị của tổ chức, có hiệu lực và thời hạn rõ ràng, không được tự động thông qua khi người đọc mở dashboard.

### 10.7. Những gì quản lý không cần xem mặc định

Quản lý thường không cần raw exploit payloads, URL chứa access tokens, session cookies, source snippets nhạy cảm hoặc tên từng học viên test. Báo cáo chỉ nên đưa **mức rủi ro, ảnh hưởng, tiến độ, owners, quyết định và link có kiểm soát**. Nếu cần truy nguyên, truy cập qua hệ thống có quyền và audit.

## 11. Ba báo cáo cho một vấn đề: cùng sự thật, khác thông điệp

### 11.1. Ví dụ FIND-017: lỗi kiểm quyền đối tượng

Giả sử một integration test trong staging xác minh Student A đọc dữ liệu giả của Student B, trong khi policy cấm. Code review phát hiện `SubmissionService` tra cứu bản ghi bằng ID mà không áp owner scope.

**Developer view**:

```text
FIND-017 — owner check missing
Location: SubmissionService / Repository boundary
Root cause: resource lookup not scoped to authenticated user
Required fix: enforce owner/tenant policy; add A/B tests
Done when: fix merged, deployed to staging, retest passes
```

**AppSec view**:

```text
FIND-017 — Confirmed BOLA
Evidence: A/B positive and negative controls, staging artifact digest
Status: confirmed unresolved
Risk: High according to internal application/data policy
Coverage caveat: other API routes need authenticated retest
Verification owner: AppSec
```

**Management view**:

```text
Data-access control risk on a high-criticality application.
Confirmed in controlled staging; production exposure to verify.
Decision: prioritize fix and complete release-target verification.
Owner: Engineering lead; retest: AppSec.
```

**Cả ba phải cùng trỏ về FIND-017**, không tạo ba findings với ba severity không được giải thích.

### 11.2. Ví dụ GAP-004: ZAP mất phiên, không phải lỗ hổng

**Developer/QA:** “Sửa ZAP auth configuration, kiểm `/api/me` và chạy lại Teacher test.”

**AppSec:** “Authenticated coverage giảm; chưa đánh giá đầy đủ grade API. Cần retest, không ghi no findings.”

**Management:** “Assurance gap trên ứng dụng nhạy cảm; chưa đủ bằng chứng để kết luận kiểm soát truy cập đã đạt.”

Nếu thiếu mã nguồn/scope/provenance, một “gap” vẫn có owner và priority, nhưng không được tô thành confirmed vulnerability chỉ để tăng số findings.

### 11.3. Bảng chuyển ngữ một sự kiện

| Sự kiện gốc | Developer | Security | Management |
| --- | --- | --- | --- |
| CodeQL báo query SQL injection | File/flow, parameterized fix, test | Triage source/sink/reachability | Ảnh hưởng asset/độ ưu tiên nếu confirmed |
| Semgrep thay ruleset | Những rule mới nào ảnh hưởng PR | Trend không so được, FP/tuning | Lý do chỉ số tăng/giảm |
| ZAP scan chỉ thấy login | Sửa auth fixture/flow | Coverage INCONCLUSIVE | Mức chắc chắn của assurance thấp |
| Finding verified fixed | PR, test, release digest | Lifecycle closure, reopened risk | Tiến độ giảm residual risk |
| Exception sắp hết hạn | Fix plan/owner | Compensating control and review | Quyết định renew/reject |
| New critical asset onboarded | Module/team ownership | Tăng denominator, bổ sung scans | Tăng phạm vi kiểm soát; trend cần chú thích |

### 11.4. Dùng drill-down không trùng dữ liệu

Quản lý mở một con số aggregate → AppSec view hiển thị cohort/risk → Developer view hiển thị work item → evidence store quản lý raw artifacts. Mỗi bước cần **quyền truy cập được kiểm**; không để người chỉ xem executive report truy cập raw SARIF/HTTP captures bằng cách đoán URL của API.

## 12. Phân quyền và bảo mật dữ liệu báo cáo

### 12.1. Báo cáo bảo mật cũng là một bề mặt tấn công

Một hệ thống reporting tập trung có thể chứa:

- Những endpoint hoặc hành trình có lỗ hổng đã xác minh.
- Đường dẫn source, snippets và tên thành phần nội bộ.
- Bằng chứng về payload, request/response và trace.
- Raw cookies, tokens hoặc thông tin người dùng nếu scanner không redact.
- Danh sách rủi ro chưa sửa của hệ thống trọng yếu.
- Tên owners và kế hoạch remediation.

Vì vậy **reporting portal phải có access control và audit** không kém các hệ thống nội bộ khác. Không làm dashboard mở công khai chỉ vì biểu đồ trông như số liệu tổng hợp.

### 12.2. Phân quyền theo vai trò và đối tượng

| Vai trò | Quyền xem khuyến nghị | Không mặc định được xem |
| --- | --- | --- |
| Developer team A | Findings/assets thuộc team A, bằng chứng đã redact cần cho fix | Raw data của team B, all-org exceptions |
| Tech Lead | Work queue của các team phụ trách, due dates và PR links | Secrets, raw cross-tenant evidence |
| AppSec reviewer | Findings, triage, scanner gaps và evidence được cấp phép | Production secrets hay mọi PII mặc định |
| Security manager | Risk/coverage aggregates, exceptions, owners | Raw exploit payload/session tokens |
| Executive/business owner | Tóm tắt, residual risk, quyết định | Full source/HTTP captures |
| Security platform admin | Cấu hình pipeline, adapter và retention | Không tự có quyền xem mọi nội dung nếu chức năng không yêu cầu |

Đây là gợi ý **RBAC/ABAC**, không phải phân quyền mặc định của Semgrep/CodeQL/ZAP. Chính sách thực tế có thể cần theo tenant, service, data classification, environment và mục đích sử dụng.

### 12.3. Không chỉ che cột trên frontend

Nếu API nhận `GET /reports/findings/FIND-017`, phải xác minh **người dùng có quyền trên finding/asset tương ứng**. Ẩn link trong UI không ngăn request trực tiếp. Tương tự:

- `GET /assets/{assetId}/metrics` phải kiểm asset ownership/access.
- Export CSV/PDF phải áp cùng quyền như API và không chứa hidden fields.
- Drill-down phải xác minh quyền **ở mỗi bước**.
- Row-level security hoặc backend authorization có thể hỗ trợ nhưng phải được test.
- Cache key không được làm rò dữ liệu giữa users/tenants.
- Signed download URLs cần TTL và scope đúng; không ghi URL có token vào logs công khai.

Một bài test reporting portal cũng nên dùng positive/negative A/B tests giống khi kiểm BOLA: user A xem finding thuộc team A được, user B không được xem nếu không có quyền.

### 12.4. Redaction phải diễn ra trước khi phân phối

Quy tắc đề nghị:

| Dữ liệu | Report Developer | Report AppSec | Report Management |
| --- | --- | --- | --- |
| Finding ID | Có | Có | Có thể chỉ tổng hợp |
| Source path | Cần cho owner | Khi cần triage | Ẩn mặc định |
| Full code snippet | Theo quyền riêng | Theo quyền và mục đích | Không |
| Raw Authorization/Cookie | **Không** | **Không**, trừ quy trình đặc biệt | Không |
| Test fixture aliases | Có | Có | Không cần |
| Production PII | Tránh; chỉ evidence tối thiểu được duyệt | Hạn chế tối đa | Không |
| Exception approval | Owner-relevant | Đầy đủ trong quyền | Tóm tắt/decision |
| Risk trend | Có thể theo service | Theo asset/cohort | Tổng hợp có caveat |

Raw HTTP captures trong Burp/ZAP và SARIF có thể lưu thông tin nhạy cảm không dự kiến. Cần **redaction, encryption, retention, access logging và data deletion policy** trước khi gửi qua email/chat/third-party dashboard.

### 12.5. Báo cáo xuất ra bên ngoài

Trước khi chia sẻ:

1. Xác định người nhận và mục đích.
2. Kiểm không có links đến raw artifact không có auth.
3. Kiểm CSV/Excel exports không có credentials, PII hoặc formulas nguy hiểm.
4. Cân nhắc **CSV/Formula Injection** nếu report chứa nội dung nguồn không tin cậy: ô bắt đầu bằng `=`, `+`, `-`, `@` có thể bị spreadsheet app diễn giải, tùy ứng dụng/format; escape/sanitize theo export contract.
5. Áp watermark/classification và retention đúng policy.
6. Không chia sẻ nguyên tệp HAR/SARIF/DB source ngoài quyền.
7. Ghi audit về report ID, snapshot và người/nhóm được cấp.

Thông tin trong alert message, source comments, PR title hay HTTP response là **dữ liệu không tin cậy**, không phải chỉ thị hệ thống. Khi đưa vào báo cáo, hiển thị an toàn và không tự thực thi lệnh, HTML hoặc links độc hại.

### 12.6. Một mô hình kiểm soát quyền

```text
Request: viewer V reads report item I

Check:
  V is authenticated
  V has report entitlement for I.asset/team/tenant
  I's data classification is allowed for V.purpose
  fields are projected by access policy
  all linked evidence URLs also require authorization

Then:
  return only permitted projection + audit event
```

Không suy từ “viewer là manager” thành quyền xem mọi payload. Nguyên tắc **least privilege** vẫn áp dụng cho người có chức danh cao.

## 13. Luồng dữ liệu từ CI/CD đến báo cáo được xác minh

### 13.1. Pipeline đề nghị

```mermaid
flowchart TD
    A["CI source/build + asset inventory"] --> B["Semgrep / CodeQL jobs"]
    A --> C["Deploy isolated staging<br/>record digest"]
    C --> D["ZAP & authorized API test jobs"]
    B --> E["Ingest raw artifacts with digests"]
    D --> E
    E --> F["Validate schema, identity, scope,<br/>run completion, data quality"]
    F --> G{"Evidence valid?"}
    G -->|"No"| H["Data-quality / coverage gap records"]
    G -->|"Yes"| I["Normalize alerts and observations"]
    I --> J["Dedup + reviewer triage events"]
    J --> K["Canonical finding store"]
    H --> L["Versioned report snapshot"]
    K --> L
    L --> M["Developer report"]
    L --> N["AppSec report"]
    L --> O["Management report"]
```

Validation không làm thay reviewer triage; nó chỉ ngăn dữ liệu bị thiếu/trộn vào tính metric một cách vô tình.

### 13.2. Không để report chạy trước evidence

Một thứ tự hợp lý:

```text
Checkout source/build/deploy
  -> Record exact commit and artifact digest
  -> Run Semgrep/CodeQL and approved DAST checks
  -> Wait for required tool job completion
  -> Collect raw artifacts + per-run status
  -> Normalize and validate provenance/coverage
  -> Record triage/known exceptions
  -> Materialize report snapshot
  -> Enforce report RBAC and publish to intended audience
```

Nếu scan bị cancel, report phải có **cờ incomplete**. Nếu triage chưa hoàn tất, các candidates vẫn được hiển thị trong backlog, nhưng không bị tự đếm thành confirmed findings.

### 13.3. Báo cáo PR và báo cáo định kỳ là hai snapshot khác nhau

| Loại | Trigger | Mục tiêu |
| --- | --- | --- |
| **PR/commit report** | Sau relevant checks của commit | Developer quyết định merge/fix |
| **Daily operations** | Sau ingestion và triage watermark hằng ngày | Developer/AppSec xử lý tồn đọng |
| **Weekly risk review** | Chốt tuần theo UTC/policy | AppSec xác minh xu hướng/overdue |
| **Monthly leadership review** | Chốt cohort với caveats | Quản lý phân bổ nguồn lực/quản trị |
| **Incident/critical alert** | Theo sự kiện bảo mật | Escalation nhanh, không chờ kỳ báo cáo |

Không nên dùng một báo cáo tháng để quyết định merge PR cụ thể khi source/build đã thay đổi. Ngược lại, một PR report chỉ có module hiện tại không phải đại diện đầy đủ cho risk posture toàn doanh nghiệp.

### 13.4. Quy tắc về artifacts

- Lưu checksum/digest để phát hiện report bị thay đổi.
- Gắn run ID, commit, build digest, rule/config versions.
- Có clear execution states: completed, partial, canceled, tool_error.
- Đặt retention và quyền đọc phù hợp với classification.
- Giữ link đến raw evidence nhưng không nhúng secrets vào index.
- Không coi tệp SARIF tồn tại là bằng chứng CodeQL extraction/analysis hoàn tất.
- Không coi ZAP JSON alerts=0 là bằng chứng auth/scope verified.
- Có cơ chế retry ingestion idempotent để không nhân đôi alerts.

### 13.5. Idempotent ingestion

Nếu hệ thống nhập cùng một `run_id` hai lần do webhook retry, không được tạo gấp đôi số alerts/findings. Dùng uniqueness constraints theo source system, run ID và stable alert key khi có, cùng checksum/artifact identity.

Một cách khái niệm:

```text
raw_event_identity = (source_system, run_id, source_alert_id)

if identity already stored with same payload digest:
  no-op
else if same identity with conflicting payload:
  quarantine for review
else:
  insert event and preserve provenance
```

Fingerprint của scanner **không phải luôn là global unique key**; có thể thay khi code/query/engine thay đổi. Cần giữ mapping và kiểm root cause khi gộp.

### 13.6. Không cho PR tùy ý làm thay đổi “bài thi”

Nếu PR được quyền sửa required scanner policy, xóa module cần scan, giảm thời lượng ZAP hoặc đổi severity gate, dashboard có thể xanh nhưng control mất hiệu lực. Required checks cần dùng **protected policy/config**, review changes và sandbox egress. Các scan từ PR chưa tin cậy không có production credentials hoặc deploy rights.

### 13.7. Data-quality gate trước khi xuất bản

Ví dụ điều kiện:

```text
report_schema_valid
AND snapshot_as_of_defined
AND required_source_artifacts_accounted_for
AND tool_failure_states_preserved
AND metric_denominators_available
AND canonical_finding_mapping_consistent
AND no raw secrets/PII in distributed projections
```

Khi một điều kiện thiếu, báo cáo vẫn có thể được gửi với nhãn **PARTIAL/INCONCLUSIVE** nếu tổ chức cần thông tin sớm, nhưng không dùng nó làm bằng chứng rằng security requirements đã đạt.

## 14. Ví dụ SQL để tính chỉ số minh bạch

### 14.1. Lược đồ giả định

Giả sử hệ thống đã chuẩn hóa dữ liệu sang các bảng:

```sql
-- Illustrative reporting schema; not a schema from any scanner.
CREATE TABLE scan_runs (
    run_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    tool TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    execution_state TEXT NOT NULL,
    source_commit TEXT,
    artifact_digest TEXT,
    scan_policy_revision TEXT NOT NULL
);

CREATE TABLE canonical_findings (
    finding_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    risk TEXT NOT NULL,
    current_state TEXT NOT NULL,
    confirmed_at TIMESTAMPTZ,
    verified_fixed_at TIMESTAMPTZ,
    due_at TIMESTAMPTZ,
    owner_team TEXT
);

CREATE TABLE required_scenarios (
    policy_revision TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    PRIMARY KEY (policy_revision, asset_id, scenario_id)
);

CREATE TABLE scenario_evidence (
    run_id TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    identity_verified BOOLEAN NOT NULL,
    preconditions_verified BOOLEAN NOT NULL,
    assertions_verified BOOLEAN NOT NULL,
    PRIMARY KEY (run_id, scenario_id)
);
```

Đây chỉ là **schema mẫu PostgreSQL** để giải thích công thức. Hệ thống thật cần còn bảng assets, alerts, mapping, lifecycle events, exceptions, roles, immutable snapshots, versioning và authorization. Không triển khai schema này như một hệ thống báo cáo production hoàn chỉnh.

### 14.2. Tính tỷ lệ scan hoàn tất

```sql
SELECT
    COUNT(*) AS total_runs,
    COUNT(*) FILTER (
        WHERE execution_state = 'completed'
    ) AS completed_runs,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE execution_state = 'completed'
        ) / NULLIF(COUNT(*), 0),
        1
    ) AS completion_pct
FROM scan_runs
WHERE started_at >= TIMESTAMPTZ '2026-11-30 00:00:00+00'
  AND started_at <  TIMESTAMPTZ '2026-12-07 00:00:00+00';
```

Nếu `completion_pct` là `NULL` vì không có run, báo **N/A/no scheduled runs**, không thay bằng `100%`. Query chỉ đo `execution_state`; **không đo scan coverage** hay finding risk.

### 14.3. Tính verified scenarios theo một run

```sql
SELECT
    r.asset_id,
    r.policy_revision,
    COUNT(*) AS required_count,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM scenario_evidence e
            WHERE e.run_id = 'RUN-042'
              AND e.asset_id = r.asset_id
              AND e.scenario_id = r.scenario_id
              AND e.identity_verified
              AND e.preconditions_verified
              AND e.assertions_verified
        )
    ) AS verified_count
FROM required_scenarios r
WHERE r.policy_revision = 'scope-v3'
  AND r.asset_id = 'learning-api'
GROUP BY r.asset_id, r.policy_revision;
```

**Cảnh báo:** query giả định `RUN-042` thực sự thuộc asset/policy revision đã chọn và nguồn `scenario_evidence` đáng tin. Trong triển khai cần join với `scan_runs`, kiểm origin/environment, execution/completion, timeframe và anti-duplication; nếu không, một run cũ hoặc bị hủy có thể làm coverage bị phóng đại.

### 14.4. Tính số findings confirmed unresolved quá hạn

```sql
SELECT
    owner_team,
    risk,
    COUNT(*) AS overdue_confirmed_unresolved
FROM canonical_findings
WHERE confirmed_at IS NOT NULL
  AND current_state IN ('confirmed', 'assigned',
                        'fix_proposed', 'retest_pending',
                        'accepted_risk')
  AND due_at < TIMESTAMPTZ '2026-12-07 12:00:00+00'
  AND verified_fixed_at IS NULL
GROUP BY owner_team, risk
ORDER BY owner_team, risk;
```

Đây là một **snapshot đơn giản theo current state**, không phải thuật toán lịch sử as-of đúng tuyệt đối. Nếu bảng chứa state hiện tại và report muốn tái tạo quá khứ, phải dùng **state transitions/event log tính tới as-of**. Ngoại lệ có phê duyệt không nhất thiết đổi due date; phải hiển thị quyền chấp nhận, lý do và hiệu lực riêng.

### 14.5. Chống double-count từ nhiều scanners

Sai:

```sql
SELECT COUNT(*) FROM raw_alerts;
-- This counts raw alerts, not canonical security findings.
```

Đúng với mục tiêu đếm canonical findings:

```sql
SELECT COUNT(*)
FROM canonical_findings
WHERE confirmed_at IS NOT NULL
  AND current_state IN ('confirmed', 'assigned',
                        'fix_proposed', 'retest_pending',
                        'accepted_risk');
```

Điều kiện trạng thái cần đúng **workflow được tổ chức chọn**. Một finding reopened cần được tính nếu unresolved; một accepted risk có thể vẫn hiện trong open exposure, nhưng không nên tính là verified fixed. Nếu có phân quyền theo team, các query phải thêm access-control predicate, không cho người dùng tự bỏ filter.

### 14.6. Tại sao không nên tính p95 trên hai findings?

Percentile có thể dùng để mô tả phân phối, nhưng với mẫu rất nhỏ sẽ nhiễu. Khi p95/p90 được báo, cần ghi `n`, ngày bắt đầu/kết thúc, cách xử lý outliers và trường hợp chưa đóng. Ví dụ “p95 time to verified fix = 4 ngày” trên **2 findings** có thể gây hiểu nhầm mạnh; tốt hơn hiển thị hai quan sát cụ thể và open backlog.

## 15. Kiểm định số liệu và phát hiện báo cáo xanh giả

### 15.1. Bộ quy tắc data-quality

Một báo cáo có thể trông chính xác về mặt định dạng nhưng sai vì input. Trước khi phát hành, kiểm:

| Quy tắc | Trường hợp vi phạm | Cách xử lý |
| --- | --- | --- |
| Scan run có ID duy nhất | Một webhook retry tạo 2 run trùng ID | Dedupe/quarantine |
| Tool version và policy revision có giá trị | Không biết query pack nào chạy | Mark provenance gap |
| Scope tương ứng asset | ZAP report từ staging A gắn asset B | Quarantine và sửa mapping |
| Completion đúng job | Chỉ crawler completed, active scan bị cancel | Execution partial |
| Findings có mapping hợp lệ | Alert A được tính thành 2 canonical findings không có review | Reconcile mapping |
| Due date timezone xác định | Date chỉ có `12/07` | Không tính overdue trước khi chuẩn hóa |
| Verified fix có evidence | Ticket đóng khi PR merge, chưa deploy/retest | Retest pending |
| Coverage denominator có policy | Chỉ đếm URL tìm thấy | Coverage N/A/unknown |
| Test identity có evidence | ZAP 200 từ login page | Auth not verified |
| Risk acceptance có approver/expiry | “Accepted forever” không owner | Escalate |
| Snapshot reproducible | Chạy lại báo cáo hôm trước ra số khác | Pin event watermark/policy version |
| Access control đầy đủ | Link raw SARIF mở không cần quyền | Chặn publish và khắc phục |

### 15.2. Test các trường hợp biên của metric

Mỗi hàm tính chỉ số nên có unit tests cho:

1. **Mẫu số = 0:** trả `N/A`, không phải 0% hay 100% vô điều kiện.
2. Một finding có hai tool alerts nhưng chỉ đếm một canonical finding.
3. Một run bị canceled có file report: không tính completed.
4. ZAP có `200` nhưng identity là guest/login page: không tính authenticated verification.
5. Một finding verified fixed **sau** due date: không được tính on-time.
6. Một finding accepted risk: không được đếm như verified fixed.
7. Finding reopened: không làm mất lịch sử previous closure.
8. Run đến sau reporting watermark: phải xử lý kỳ sau hoặc tái phát hành có version.
9. Ngày bắt đầu/kết thúc cửa sổ: tránh đếm cùng event ở hai kỳ.
10. Scanner rule/version thay đổi: flag trend not comparable.
11. SAST file list bị giảm 30%: flag coverage.
12. Raw alerts chứa cùng fingerprint nhưng root cause khác: không dedup mù quáng.

### 15.3. Ví dụ kiểm tra tính toán bằng bảng

Đề bài:

| Run | Planned? | Execution | Auth valid? | Verified scenarios |
| --- | --- | --- | --- | ---: |
| R1 | Có | completed | Có | 8 |
| R2 | Có | completed | Không | 0 |
| R3 | Có | partial | Có ở nửa đầu | 3 |
| R4 | Có | tool_error | Không biết | 0 |

Nếu policy có 12 scenarios bắt buộc, không được cộng `8+0+3=11` để nói verified coverage cho **một release** là `11/12` trừ khi các scenarios của R1/R3 là khác nhau, cùng source/build/policy và **evidence của R3 hợp lệ** đối với từng scenario. Cần một tập ID verified, không cộng số đếm giữa các attempts mù quáng. Execution completion trong bảng = `2/4 = 50%`, không liên quan trực tiếp tới security assurance.

### 15.4. Invariant về số lượng

Một số kiểm tra đơn giản:

```text
0 <= completed_runs <= planned_runs
0 <= verified_required_scenarios <= required_scenarios
0 <= reviewed_alerts <= alerts_requiring_review
0 <= on_time_verified_fixes <= due_findings_in_cohort

Every canonical finding:
  has exactly one lifecycle current state in a given snapshot
  has a stable finding ID
  has owner or explicit unassigned reason
  preserves raw evidence relationships
```

Những bất biến này **chưa đủ**: một denominator có thể nhỏ bất thường nhưng vẫn thỏa mọi inequality. Cần đối chiếu inventory/policy và trend annotations.

### 15.5. Số liệu đến muộn và báo cáo sửa lại

Ví dụ AppSec xác minh một finding vào ngày 8/12 nhưng request ban đầu thuộc kỳ kết thúc 7/12. Nếu báo cáo dùng:

- **Finding first-observed cohort:** nó liên quan kỳ trước.
- **Confirmed-in-period events:** nó thuộc kỳ sau.
- **Open confirmed snapshot as-of 7/12:** không thể hồi tố thành confirmed nếu lúc chốt chưa có kết luận, trừ khi quy trình cho phép restatement có version.

Chọn và công bố policy **as-observed**, **as-confirmed** và **as-of**. Khi tái phát hành, ghi `report_version` và lý do; không thay dashboard lịch sử âm thầm.

### 15.6. Cơ chế kiểm soát khi báo cáo thiếu nguồn

Không nhất thiết phải giữ bí mật trạng thái lỗi:

```text
Report status: PARTIAL
Missing source: CodeQL Java analysis on asset learning-admin
Cause: database extraction error
Affected metrics: confirmed findings trend, SAST coverage
Unaffected subset: reviewed findings on other assets
Owner: AppSec tooling
ETA: not asserted without an approved plan
```

Một report partial có thể giúp quản lý quyết định bổ sung nguồn lực, nhưng **không được xác nhận các kiểm soát bị thiếu là đạt**.

## 16. Thiết kế biểu đồ cho từng đối tượng

### 16.1. Dashboard không nên có quá nhiều biểu đồ giống nhau

| Đối tượng | Biểu đồ hữu ích | Tránh hiểu nhầm bằng cách |
| --- | --- | --- |
| Developer | Work queue theo due date và status | Link trực tiếp tới fix/PR/test |
| Developer | Age distribution của findings team | Đưa outliers và unresolved lên đầu |
| AppSec | Trend confirmed open vs verified fixed | Kèm scanner coverage và version changes |
| AppSec | Tool completion + auth coverage | Dùng trục/đơn vị riêng, không cộng |
| AppSec | Triage states và FP rate đã review | Công bố sample n và review coverage |
| Management | Critical asset exposure trend | Ghi as-of, cohort, hard blockers |
| Management | Overdue by priority/service | Gắn owner/decision |
| Management | Verified coverage và confidence | Chỉ rõ missing evidence |

Một biểu đồ đẹp nhưng không có **mẫu số, mốc thời gian, scope** có thể đánh lừa. Khi data quality kém, trình bày cờ **not comparable / incomplete** bằng chữ rõ ràng, thay vì chỉ dùng màu.

### 16.2. Ví dụ trend và chú thích

Giả sử cùng danh mục 10 assets:

| Tuần | Confirmed open | Verified fixed trong tuần | Asset coverage | Authenticated DAST coverage | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| W1 | 8 | 2 | 90% | 80% | Ruleset R1 |
| W2 | 6 | 3 | 90% | 80% | Ruleset R1; comparable |
| W3 | 4 | 1 | 60% | 35% | Runner/ZAP auth failure |

**Không kết luận W3 tốt nhất** chỉ vì confirmed open xuống 4; coverage giảm mạnh có thể khiến việc xác nhận findings trễ hoặc thiếu dữ liệu. Cần giải thích tại sao count thay đổi và liệu open findings có thực sự closed/accepted/truncated không.

### 16.3. Đừng gộp status bằng màu duy nhất

| Trạng thái | Hiển thị nội dung |
| --- | --- |
| PASS | Controls/coverage đạt trong scope, không blocker confirmed |
| FAIL | Có confirmed blocker theo release policy |
| INCONCLUSIVE | Scan không hoàn tất, auth/data/scope/evidence thiếu |
| NOT COMPARABLE | Baseline/ruleset/scope/cohort đổi |
| APPROVED EXCEPTION | Rủi ro còn tồn tại nhưng có quyết định hợp lệ và thời hạn |

Một exception không nên hiển thị giống **Verified fixed**. Một finding `accepted risk` không phải “được sửa”.

### 16.4. Drill-down từ tổng hợp đến chứng cứ

```text
Management card: 2 High overdue
    -> Security filtered list (exact same cohort/as-of)
       -> FIND-017, FIND-020
          -> Developer ticket, fix PR, retest criteria
             -> Authorized evidence references (redacted)
```

Trong mỗi cấp, tổng đếm phải **reconcile** với cấp trước sau khi áp cùng quyền/filter. Nếu manager xem toàn doanh nghiệp còn developer chỉ xem một service, tổng có thể khác, nhưng hệ thống phải giải thích đây là do **access scope** chứ không do số liệu tùy ý.

### 16.5. Báo dữ liệu bất định bằng chữ

Một ví dụ:

> “BOLA risk trend chưa so sánh được vì authenticated DAST coverage trong kỳ giảm từ 80% xuống 35%; cần hoàn thiện kiểm thử trước khi đánh giá liệu số findings giảm là thay đổi rủi ro thực.”

Đây là thông điệp quan trọng cho cả AppSec lẫn quản lý. Đừng suy diễn “security improved” từ một trend không đủ bằng chứng.

## 17. Case study tổng hợp: một tuần scan, ba báo cáo khác nhau

### 17.1. Dữ liệu giả định của kỳ báo cáo

Nhóm phát triển `Learning Platform` có 10 assets được xếp mức quan trọng theo inventory. Đợt kiểm tra bảy ngày kết thúc vào `2026-12-07T00:00:00Z`, chốt report tại `2026-12-07T12:00:00Z`.

Trong tuần:

- Có **10 planned scan runs**, **8 completed**, 1 partial và 1 tool error.
- Có **8/10 critical assets** có scan evidence đạt yêu cầu.
- Policy yêu cầu **20 authenticated DAST scenarios**, nhưng chỉ **10 verified** vì phiên ZAP không ổn định ở một số route.
- Công cụ đưa ra **15 raw alerts**: 6 Semgrep, 5 CodeQL, 4 ZAP.
- Reviewer đã đánh giá **13/15** alerts; 2 đang chờ review.
- Trong 13 alerts được review: 4 FP, 9 TP alert observations.
- Trong 9 TP alerts: 3 là **duplicated evidence** đã được map cùng root causes, còn **6 canonical confirmed findings**.
- Sáu findings confirmed đang unresolved: **2 High, 3 Medium, 1 Low**.
- Hai finding High đã vượt due date theo chính sách nội bộ giả định.
- Có một approved exception sắp hết hạn cần tái xét.

**Tất cả là số liệu mô phỏng.** Không thể coi chúng là thực trạng của repository hay ứng dụng ngoài bài tập.

### 17.2. Tính toán cẩn thận

| Metric | Phép tính | Giá trị |
| --- | --- | ---: |
| Scan execution completion | `8/10` | **80%** |
| Asset scan coverage | `8/10` | **80%** |
| Verified authenticated DAST coverage | `10/20` | **50%** |
| Raw-alert triage completion | `13/15` | **86,7%** |
| Observed FP proportion of reviewed alerts | `4/13` | **30,8%** |
| Observed precision of reviewed alerts | `9/13` | **69,2%** |
| Canonical confirmed unresolved findings | `9 TP alert observations - 3 mapped duplicates` | **6** |
| Confirmed High overdue | `2/2 High trong ví dụ` | **100% của nhóm High hiện tại**, không phải toàn bộ findings |

Phép tính `9 - 3 = 6` **chỉ đúng với dữ liệu ví dụ đã biết cách map duplicates**. Trong hệ thống thật, canonical count phải từ bảng mappings/root-cause review, không lấy phép trừ “alerts - duplicates” theo quy tắc đại trà.

### 17.3. View dành cho Developer

```text
Team: backend-learning
Build: staging artifact B

Action items:
  FIND-017 | High | Object ownership check missing
    Owner: Backend A
    Action: Add owner/tenant constraint and A/B tests
    Status: Assigned; overdue

  FIND-018 | Medium | Unsafe query concatenation
    Owner: Backend B
    Evidence: Semgrep + CodeQL mapped to one root cause
    Action: Parameterize query and add regression test
    Status: Fix proposed

  GAP-004 | Coverage | ZAP loses authenticated session
    Owner: QA + AppSec
    Action: Verify session control and rerun grade scenarios
    Status: Inconclusive
```

Ở view này, điều quan trọng nhất là **code/test/action**, không phải tỷ lệ FP toàn tổ chức.

### 17.4. View dành cho AppSec

```text
Risk:
  Confirmed open: 6 (2 High, 3 Medium, 1 Low)
  High overdue: 2
  Pending triage: 2 alerts
  Approved exceptions expiring soon: 1

Assurance:
  Asset coverage: 8/10 (80%)
  Scan completion: 8/10 (80%)
  Authenticated DAST verified: 10/20 (50%)
  Missing: 10 required authenticated scenarios

Detection quality (reviewed-alert cohort only):
  Triage completion: 13/15 (86.7%)
  FP proportion: 4/13 (30.8%)
  Canonical findings: 6 after dedup of 9 TP observations

Recommended AppSec actions:
  Verify outstanding BOLA fixes and due dates
  Repair DAST authentication and rerun missing scenarios
  Review pending alerts and expiring exception
  Validate tool/ruleset/source provenance before trends
```

Không dùng `69,2% observed precision` để nói “detector có recall 69,2%”. Recall cần ground truth riêng.

### 17.5. View dành cho Management

```text
Situation:
  Two confirmed High findings are overdue on assets
  considered important to the learning platform.

Assurance confidence:
  Incomplete. Half of required authenticated DAST scenarios
  have been verified in the reporting period.

Decisions:
  1. Prioritize owners to address overdue High findings.
  2. Reserve QA/AppSec capacity to restore missing API coverage.
  3. Review one risk exception before expiry.

Next evidence:
  Verified remediation on matching deployment artifact;
  updated coverage metrics from completed authorized runs.
```

Không khẳng định production đã bị tấn công hoặc dữ liệu thật bị lộ vì **dữ liệu giả định không hỗ trợ kết luận đó**. Báo cáo dùng kết quả staging để ưu tiên xác minh tiếp nếu cần.

### 17.6. Tại sao ba view không được tự chọn ba mẫu số?

Nếu Developer thấy 6 canonical findings còn AppSec nói 9 true-positive alerts, điều đó có thể **đúng** vì đơn vị khác nhau. Nhưng Management không được chọn “9 vulnerabilities” chỉ vì muốn nhấn mạnh mức độ nghiêm trọng: phải dùng số canonical confirmed findings và giải thích quan hệ với alerts. Mọi view phải thể hiện **label chính xác**.

### 17.7. Kỳ sau scanner giảm coverage

Giả sử kỳ sau raw High alerts giảm từ 5 xuống 2, nhưng ZAP authenticated coverage giảm từ 50% xuống 20% và CodeQL database không bao phủ một module. Câu hỏi “an toàn hơn chưa?” phải trả lời:

**Không đủ bằng chứng để so sánh.** Duy trì danh sách confirmed unresolved hiện tại, không tự đóng finding vắng mặt trong scan mới. Ưu tiên phục hồi coverage và chạy so sánh trên cohort tương đương.

### 17.8. Quyết định về ngoại lệ

Một finding Medium thuộc API chỉ dùng nội bộ có approved exception tới `2027-01-15`, kèm compensating control và owner. Trong Management report:

- Nêu decision needed trước khi hết hạn.
- Nêu mức rủi ro còn tồn tại, phạm vi và cách kiểm control.
- Không cộng ngoại lệ vào verified fixes.
- Nếu exception hết hạn hoặc điều kiện thay đổi, mở lại quy trình quyết định.

Trong Developer report, finding vẫn có owner và fix plan; không xóa vì đã tạm chấp nhận.

## 18. Bài tập thiết kế báo cáo và đáp án định hướng

### Bài 1 – Ba công cụ báo cùng một lỗ hổng

Semgrep, CodeQL và API test đều cho bằng chứng về cùng một root cause SQL injection tại một repository method.

**Yêu cầu:** Đếm raw alerts và canonical findings thế nào?

**Đáp án:** Có thể lưu 3 evidence observations nhưng chỉ **1 canonical finding** sau khi reviewer xác nhận cùng root cause. Link tất cả bằng chứng vào một ticket; không tự gộp nếu thực ra là các issues độc lập.

### Bài 2 – 0 findings sau khi ZAP mất auth

ZAP chạy hết lịch, nhưng `/api/me` trả trang login ở nửa cuối; không có alerts mới.

**Đáp án:** AppSec report phải ghi authenticated coverage thiếu, **INCONCLUSIVE** cho các scenarios chưa được xác minh. Management report nêu assurance gap; developer/QA có action sửa session flow. Không khẳng định ứng dụng sạch.

### Bài 3 – Mẫu số đổi

Tuần A có 12 confirmed findings trên 6 assets; tuần B có 10 findings trên 3 assets.

**Đáp án:** Không suy “giảm rủi ro”. Assets/mẫu số thay đổi; phân tích fixed cohort, severity, coverage, remediation status và tool version.

### Bài 4 – FP rate khi chưa review hết

Trong 100 alerts có 20 được reviewer đánh giá: 5 FP, 15 TP; 80 alerts chưa review.

**Đáp án:** FP proportion **trong 20 alerts đã review** = 25%, observed precision = 75%. Review coverage = 20%. Không khẳng định precision toàn bộ 100 alerts là 75% nếu có selection bias.

### Bài 5 – Developer và AppSec tranh luận về severity

CodeQL gắn label High; AppSec đánh giá asset staging nội bộ có compensating controls.

**Đáp án:** Tool severity là tín hiệu, **risk priority** theo policy phải xét impact, reachability, exposure và bằng chứng. Ghi reviewer/rationale, không tự hạ vì “nằm trong staging”; nếu deployment production khác cần kiểm riêng.

### Bài 6 – Tính tỷ lệ coverage

Có 30 scenarios bắt buộc. 18 đã import OpenAPI, 12 đã gửi request, 9 có auth/precondition/assertion hợp lệ.

**Đáp án:** Verified coverage = `9/30 = 30%`. Import coverage `18/30 = 60%`; reached coverage `12/30 = 40%` nếu các IDs duy nhất và định nghĩa rõ. Không gộp chúng thành “60% security coverage”.

### Bài 7 – Mẫu số bằng 0

Không có một scheduled qualifying run nào trong kỳ.

**Đáp án:** Completion rate `N/A`, kèm lý do không có planned runs. Không báo 100% hay tự gọi không có lỗ hổng.

### Bài 8 – Fix merge nhưng chưa deploy

Developer đã merge PR sửa BOLA; ZAP lại quét image cũ.

**Đáp án:** Developer ghi `Fix merged / Retest pending`; AppSec vẫn coi chưa verified fixed trên target; Management không cộng đã giảm rủi ro trên production nếu chưa có deploy/retest evidence.

### Bài 9 – Quá hạn sửa

10 High findings đến hạn trong kỳ, 7 verified fixed đúng hạn, 2 verified sau hạn, 1 vẫn open.

**Đáp án:** On-time verified remediation = `7/10 = 70%`. Một finding open và hai findings sửa trễ nằm trong 30% còn lại. Không đếm exception là fix.

### Bài 10 – Những finding còn mở và MTTR

Trong kỳ có 3 fixes rất nhanh, 12 High findings còn unresolved lâu.

**Đáp án:** Median time-to-fix của **3 đã đóng** chưa đại diện backlog còn mở; báo `n=3`, age buckets của 12 unresolved và overdue. Có thể dùng survival-analysis phù hợp nếu có dữ liệu/phương pháp.

### Bài 11 – CodeQL cập nhật query pack

Findings tăng 30% ngay sau nâng query pack, source không đổi.

**Đáp án:** Ghi rule/query change, so cùng source/database với pack cũ/mới nếu tương thích; không tự kết luận code quality xấu đi.

### Bài 12 – Report có cookie

Một raw ZAP request chứa `Cookie: session=...` và developer dashboard hiển thị cả header.

**Đáp án:** Ngăn xuất bản/chia sẻ, redact và kiểm audit/retention, hạn chế quyền evidence. Không đổ toàn bộ HTTP history vào báo cáo phổ thông.

### Bài 13 – Management muốn một security score duy nhất

Một hệ thống Critical có BOLA confirmed nhưng các KPI khác đều cao.

**Đáp án:** Không để score trung bình bù blocker. Báo hard decision trạng thái FAIL, verified coverage, exposure và remediation owner; score chỉ là chỉ báo phụ có định nghĩa công khai nếu dùng.

### Bài 14 – Hai reports chụp khác thời điểm

Developer báo finding đã verified fixed lúc 14:00, Management snapshot as-of 12:00 vẫn còn open.

**Đáp án:** Có thể đúng vì snapshot khác. Hiển thị as-of và event version, cập nhật theo nhịp hoặc điều hướng tới current lifecycle. Không sửa thầm lịch sử.

### Bài 15 – Một PR thay đổi scan policy

PR bỏ excludes của production hoặc loại toàn bộ module API khỏi Semgrep để giảm alerts.

**Đáp án:** Required policy phải là trusted/protected; coi là policy/scope integrity issue, không dùng scan “xanh” làm kết luận release.

### Bài 16 – Tại sao Management không cần raw payload?

Management muốn biết còn rủi ro gì và cần tài nguyên nào.

**Đáp án:** Cung cấp impact, confidence, coverage, owner, timeline và quyết định. Raw request/response hay exploit payload có thể lộ secrets; chỉ mở theo quyền khi thực sự cần.

### Bài 17 – Một run có report nhưng CodeQL extraction lỗi

Tool pipeline vẫn tạo một file SARIF rỗng và CI gọi job success.

**Đáp án:** Execution/provenance gap. Kiểm database extraction/query completion; asset coverage không được tính như scan hợp lệ, không đếm SARIF rỗng là “0 security findings verified”.

### Bài 18 – Reopen sau verified fix

Một finding verified fixed 45 ngày trước xuất hiện lại trên đúng root cause.

**Đáp án:** Link vào canonical finding như `reopened` hoặc recurrence theo policy; giữ lịch sử fix/retest và ghi ảnh hưởng đến reopen metric theo cohort/window. Không tạo một finding mới không liên hệ chỉ để giữ tỷ lệ reopen thấp.

### Bài 19 – API báo 403 với Student A truy cập tài nguyên B

Hồ sơ báo cáo nói “BOLA PASS”, nhưng không có chứng cứ B đọc B được.

**Đáp án:** Thiếu positive control; resource có thể không tồn tại hoặc session không hợp lệ. AppSec đánh gap; developer/QA seed fixture và retest trước khi kết luận.

### Bài 20 – Số findings giảm sau khi exclude

AppSec thêm exclusion cho thư mục chứa code cần kiểm, dashboards báo High giảm 50%.

**Đáp án:** Xu hướng not comparable/scope coverage giảm. Cần review rule coverage, lý do exclusion và alternative controls. Không gọi đây là remediation.

## 19. Triển khai hệ thống báo cáo theo từng mức trưởng thành

### 19.1. Giai đoạn 1 – Chuẩn hóa định nghĩa, chưa cần dashboard lớn

Trước khi chọn công cụ BI, nhóm nên thống nhất:

1. Danh mục assets và owner.
2. Một bộ workflow canonical finding và triage statuses.
3. Metric dictionary (tử/mẫu số, thời gian, loại dữ liệu).
4. Cách phân biệt completed, partial, canceled và tool error.
5. Các yêu cầu coverage bắt buộc theo asset, method/role.
6. Cách gắn source build và tool/ruleset/config versions.
7. Ba mẫu báo cáo dạng Markdown hoặc nội dung issue tracker.
8. Chính sách dữ liệu/redaction và người có quyền xem.

Nếu mỗi team vẫn gọi “closed” theo nghĩa khác nhau, mua dashboard mới chỉ làm **sai sót lan rộng nhanh hơn**.

### 19.2. Giai đoạn 2 – Tự động hóa ingestion có kiểm soát

Kết nối Semgrep, CodeQL và ZAP artifacts với một pipeline chuẩn hóa:

```text
tool artifact
  -> schema validation
  -> run identity / provenance validation
  -> source alert ingestion (idempotent)
  -> canonical finding mapping
  -> reviewer workflow
  -> versioned report snapshot
```

Lưu nguồn gốc raw artifact, nhưng không làm lộ nội dung nhạy cảm vào view phổ thông. Để tránh silent data loss, theo dõi artifact count, import errors, mapping failures và phiên bản parser.

### 19.3. Giai đoạn 3 – Đo coverage và verification

Khi pipeline ổn định:

- Định nghĩa route/method/role/scenario inventory cho critical services.
- Ghi identity, preconditions, assertions và artifact digest.
- Tách “found URL” khỏi “verified scenario”.
- Yêu cầu reviewer xác nhận finding closure dựa vào retest.
- Có per-service report cho Developer, AppSec/Management dashboard theo cohort.
- Kiểm quyền truy cập và export permissions.

### 19.4. Giai đoạn 4 – Điều hành theo rủi ro và hiệu lực

Chỉ khi dữ liệu đủ tin cậy, dùng xu hướng để:

- Phân tích backlog/risk exposure trên critical assets.
- Tối ưu thời gian từ confirmed đến verified fixed.
- Ưu tiên rule tuning theo chi phí triage/false-positive noise.
- Xác định control gaps tái diễn do auth/fixture/test environment.
- Phân bổ nguồn lực giữa fix, test coverage và tooling.
- Giám sát exceptions/waivers hết hạn.

Không đặt mục tiêu “giảm số lượng findings càng nhanh càng tốt”: điều này khuyến khích suppress alerts, tránh quét và đóng issue khi chưa retest.

### 19.5. Metric owner khác remediation owner

| Vai trò | Trách nhiệm |
| --- | --- |
| **Metric steward** | Bảo vệ định nghĩa, schema, cohort và quality checks |
| **Scan/tool owner** | Bảo đảm Semgrep/CodeQL/ZAP jobs đúng config và hoàn tất |
| **AppSec reviewer** | Triage, dedup, risk policy, evidence và closures |
| **Service owner** | Chấp nhận assignment và khắc phục root cause |
| **Platform/Data owner** | Ingestion, data quality, RBAC, retention |
| **Risk owner/approver** | Quyết định exception theo thẩm quyền, không tự sửa dữ liệu |
| **Report consumer** | Dùng đúng ý nghĩa và nêu quyết định còn thiếu |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ, nhưng trách nhiệm và quyền phê duyệt vẫn phải rõ. Đặc biệt **người yêu cầu miễn trừ** không mặc nhiên được tự phê duyệt miễn trừ cho mình.

### 19.6. Review metric định kỳ

Mỗi lần đổi metric:

1. Ghi lý do và câu hỏi kinh doanh.
2. Cập nhật định nghĩa/denominator và version.
3. Tạo test cases cho công thức mới.
4. Xem ảnh hưởng tới trend lịch sử, có backfill hay break annotation.
5. Review cùng Developer/AppSec/Management đại diện.
6. Công bố change note cho người đọc.

Không âm thầm thay một metric “verified fix” thành “merged PR” vì dữ liệu merge dễ lấy hơn. Hai sự kiện có độ tin cậy khác nhau.

## 20. Checklist xuất bản ba báo cáo

### 20.1. Kiểm đầu vào và mẫu số

- [ ] Danh sách assets và owner/team có nguồn được duyệt.
- [ ] Source commit, artifact digest và environment được ghi đúng.
- [ ] Tool versions và ruleset/query pack/scan policy revision đầy đủ.
- [ ] Chạy Semgrep/CodeQL/ZAP có trạng thái execution độc lập.
- [ ] Không coi tệp artifact tồn tại đồng nghĩa scan đã hoàn tất.
- [ ] Raw alerts và canonical findings có định danh khác nhau.
- [ ] Dedup mappings đã được reviewer kiểm hoặc có trạng thái pending rõ.
- [ ] Findings FP, confirmed, candidate và not applicable không bị trộn.
- [ ] Finding accepted risk chưa verified fixed không bị đếm như đã sửa.
- [ ] Asset cohort và eligibility criteria được cố định trong kỳ.
- [ ] DAST route/method/role/fixture scenarios có denominator được phê duyệt.
- [ ] Authentication/session và preconditions được kiểm đối với DAST.
- [ ] Không lấy 302 login hoặc 401 do token hết hạn thành authorization PASS.
- [ ] Scope exclusions có lý do, owner và alternative evidence khi cần.
- [ ] Các nguồn missing/late/stale có cờ và owner xử lý.
- [ ] Window start/end, timezone và as-of time được ghi rõ.
- [ ] Tất cả metrics có tên, đơn vị, tử/mẫu số, version và nguồn.

### 20.2. Kiểm riêng cho Developer report

- [ ] Chỉ hiển thị findings thuộc repository/service/team được cấp quyền.
- [ ] Có finding ID/ticket link duy nhất.
- [ ] Có risk priority, status, owner và due date.
- [ ] Có source location hoặc API route đủ cho triage.
- [ ] Có evidence summary, không lộ tokens/PII.
- [ ] Có root cause hypothesis, fix guidance và regression test.
- [ ] Có exact build/source version để tái hiện.
- [ ] Trạng thái fix merged khác retest pending/verified fixed.
- [ ] Tool failure/coverage gap được phân loại thành việc sửa tool/test riêng.
- [ ] Findings có cùng root cause không bị tạo trùng tickets.
- [ ] Có retest acceptance criteria và người xác minh.

### 20.3. Kiểm riêng cho AppSec report

- [ ] Có risk register theo asset criticality, severity, owner và status.
- [ ] Có candidate/FP/confirmed/accepted risk với cohort rõ.
- [ ] Có review coverage và observed FP/precision trên mẫu đã review.
- [ ] Không suy recall từ alert count thiếu ground truth.
- [ ] Có scan completion, partial, canceled, errors theo tool.
- [ ] Có SAST file/module và DAST authenticated scenario coverage.
- [ ] Có stale build/database/ruleset/scan policy checks.
- [ ] Có overdue, time to verified fix, unresolved age và reopen.
- [ ] Có exceptions sắp hết hạn và compensating control evidence.
- [ ] Có chú thích trend không so được do coverage/ruleset changes.
- [ ] Có backlog hoạt động tuning rules và cải thiện automation.
- [ ] Có cách tái tạo số liệu từ snapshot versioned.

### 20.4. Kiểm riêng cho Management report

- [ ] Nêu rủi ro hàng đầu và các critical assets liên quan.
- [ ] Phân biệt confirmed staging findings với production exposure.
- [ ] Có confidence/coverage limits và không che missing evidence.
- [ ] Có xu hướng trên cohort tương đương; khi không tương đương ghi rõ.
- [ ] Có tiến độ sửa lỗi được xác minh, không chỉ ticket closed.
- [ ] Không dùng score tổng để bù một hard blocker.
- [ ] Có decision request cụ thể, owner/approver và review date.
- [ ] Có ngoại lệ cần tái phê duyệt và residual risk.
- [ ] Không chứa raw payload, tokens hoặc dữ liệu cá nhân.
- [ ] Có link drill-down có phân quyền khi cần thêm chi tiết.

### 20.5. Kiểm an toàn và khả năng audit

- [ ] Mọi API báo cáo kiểm authentication và object/tenant authorization.
- [ ] Download/export áp cùng quyền như trang xem.
- [ ] Raw evidence lưu trong kho kiểm soát quyền, có TTL/retention.
- [ ] Cookie, Authorization và private keys được redact trước ingest/report.
- [ ] Có kiểm CSV formula injection và output encoding.
- [ ] Không cho untrusted alert text chạy như HTML/script/command.
- [ ] Có audit logs cho report access và quyết định risk acceptance.
- [ ] Không chấp nhận report đã bị thay đổi/trộn snapshot mà không version.
- [ ] Cập nhật report khi metadata hoặc lifecycle đổi theo quy trình rõ ràng.
- [ ] Có người chịu trách nhiệm chất lượng số liệu trước khi phân phối.

## 21. Những sai lầm hay gặp và cách sửa

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Gửi nguyên SARIF cho quản lý | Quá chi tiết, dễ hiểu sai, lộ thông tin | Executive narrative và drill-down có quyền |
| Gửi chỉ một security score cho Developer | Không biết sửa ở đâu | Work queue với root cause/test |
| Đếm cả Semgrep và CodeQL trùng thành 2 lỗi | Phồng backlog, lệch SLA | Canonical findings và mappings |
| Tắt rule để “giảm High” | Che rủi ro, mất comparability | Review tuning có version/evidence |
| Đếm findings chưa triage thành confirmed | Phóng đại rủi ro đã xác minh | Tách candidate và confirmed |
| Đếm accepted risk như fixed | Tuyên bố giảm rủi ro sai | Giữ residual exposure riêng |
| Đóng khi PR merge, không retest | Có thể chưa deploy hoặc fix fail | Verified closure trên artifact |
| Sử dụng số 0 khi không có dữ liệu | Dashboard xanh giả | N/A, incomplete hoặc INCONCLUSIVE |
| Gộp assets mới vào trend cũ | Simpson/cohort bias | Fixed cohort hoặc annotation |
| Chỉ đo closed MTTR | Bỏ qua findings mở lâu | Open age, overdue và cohort analysis |
| Quét chỉ trang login | Không kiểm authz business | Authenticated scenario matrix |
| Không ghi version của query pack | Không giải thích finding drift | Pin/report ruleset version |
| Không kiểm quyền link bằng chứng | Lộ source, tokens hoặc PII | End-to-end authorization |
| Báo cáo chứa raw scanner HTML | XSS/prompt injection trong portal | Treat as untrusted data, encode |
| Thay đổi denominator âm thầm | Không tái tạo được KPI | Metric version, changelog, snapshot |
| Trộn staging và production evidence | Kết luận exposure sai | Deployment identity rõ |
| Chỉ đo số scans chạy | Không biết controls verified | Coverage + execution + findings |
| Chỉ báo màu mà không nêu action | Quyết định đình trệ | Owner, deadline, next evidence |

Một tổ chức có thể bắt đầu với một file Markdown được cập nhật từ dữ liệu đã chuẩn hóa thay vì xây dashboard phức tạp. **Giá trị chính là khả năng đưa ra quyết định có căn cứ**, không phải công cụ trình bày.


## 22. Workshop: tự xây ba báo cáo từ cùng một bộ dữ liệu

### 22.1. Dữ liệu thực hành

Dùng **dữ liệu mô phỏng** sau, không coi đây là kết quả từ ứng dụng hay scanner thực tế:

```yaml
reporting_exercise:
  window_start: "2026-11-30T00:00:00Z"
  window_end_exclusive: "2026-12-07T00:00:00Z"
  as_of_at: "2026-12-07T12:00:00Z"
  metrics_version: "metrics-v1"
  assets:
    critical_eligible: 10
    with_qualifying_scan_evidence: 8
  runs:
    planned: 10
    completed: 8
    partial: 1
    tool_error: 1
  dast:
    required_authenticated_scenarios: 20
    verified_authenticated_scenarios: 10
  raw_alerts:
    total: 15
    reviewed: 13
    false_positive_in_reviewed: 4
    true_positive_observations_in_reviewed: 9
    mapped_duplicate_tp_observations: 3
  confirmed_open_findings:
    total: 6
    high: 2
    medium: 3
    low: 1
    high_overdue: 2
  risk_exceptions:
    expiring_soon: 1
```

### 22.2. Nhiệm vụ A – Tính các chỉ số

Hãy tính **asset scan coverage**, **scan execution completion**, **authenticated scenario coverage**, **triage completion**, tỷ lệ FP và precision **trong nhóm đã review**, cùng canonical confirmed findings.

| Chỉ số | Phép tính | Kết quả |
| --- | --- | --- |
| Asset coverage | `8/10` | **80%** |
| Execution completion | `8/10` | **80%** |
| Authenticated verified coverage | `10/20` | **50%** |
| Raw-alert triage completion | `13/15` | **86,7%** |
| Observed FP proportion (reviewed only) | `4/13` | **30,8%** |
| Observed precision (reviewed only) | `9/13` | **69,2%** |
| Confirmed canonical findings | Map 9 TP observations trừ 3 duplicates theo evidence | **6** |

**Giải thích:** Phép trừ `9-3` chỉ đúng với bảng mapping giả định có 3 repeated observations; hệ thống thật cần lưu bản đồ raw-alert → root-cause. Không suy recall từ số cảnh báo đã review.

### 22.3. Nhiệm vụ B – Developer Action Report

Viết bảng việc làm có các cột `finding_id`, `repo/service`, `source location`, `risk`, `owner`, `status`, `due_at`, `action`, `retest criteria`. Ít nhất một dòng phải minh họa trường hợp hai công cụ Semgrep/CodeQL báo **cùng root cause** nên chỉ có một ticket.

**Điều kiện đạt:** mỗi dòng có quyết định sửa cụ thể, link evidence an toàn và bằng chứng cần có để đánh dấu verified fixed. Candidate hoặc tool error không được tự chuyển thành confirmed finding.

### 22.4. Nhiệm vụ C – AppSec Risk & Quality Report

Lập phần tổng hợp gồm:
- 6 confirmed open theo risk và asset criticality.
- 2 High overdue cùng owner.
- 8/10 scan completed; 1 partial; 1 tool error.
- 10/20 authenticated DAST scenarios verified.
- 13/15 raw alerts đã triage; 2 pending.
- 4 FP/13 reviewed, 9 TP observations và 6 canonical confirmed.
- 1 exception sắp hết hạn.
- Coverage gaps, scanner limitations và risk owner phải follow up.

**Điều kiện đạt:** không cộng `8 completed runs` với `10 verified scenarios` thành một “tổng kiểm tra”. Không diễn giải precision reviewed subset thành scanner recall.

### 22.5. Nhiệm vụ D – Management Decision Report

Giới hạn một trang:
1. Nêu 2 confirmed High overdue và phạm vi dữ liệu đã xác minh.
2. Nêu confidence limitation: authenticated coverage chỉ 50%.
3. Yêu cầu quyết định: phân bổ người sửa, phục hồi coverage, tái xét exception.
4. Gắn owner, review date và tiêu chí xác minh của quyết định.
5. Không đưa raw payload, token, source dump hoặc dữ liệu người dùng thật.

**Điều kiện đạt:** quản lý biết **phải quyết định gì**, nhưng không bị dẫn tới kết luận quá mức rằng production bị tấn công khi chỉ có staging evidence.

### 22.6. Nhiệm vụ E – Giả lập nguồn báo cáo bị lỗi

Kỳ sau, ZAP report `0 High alerts` nhưng `GET /api/me` trong scan trả `302 /auth/login`. Hãy điền ba báo cáo:

| View | Kết luận |
| --- | --- |
| Developer/QA | Điều tra auth/session, rerun đúng kịch bản |
| AppSec | Authenticated coverage **INCONCLUSIVE**; không coi 0 alerts là sạch |
| Management | Assurance gap cần bổ sung bằng chứng trước quyết định |

Nếu finding High cũ chưa verified fixed, nó vẫn tồn tại trong canonical finding backlog.

### 22.7. Nhiệm vụ F – Kiểm quyền xem báo cáo

Thiết lập hai người dùng thử của hệ thống reporting:
- Developer A có quyền xem findings team A.
- Developer B không có quyền xem restricted evidence team A.

Kiểm cả item API, aggregate API, CSV/PDF export và raw artifact link. Việc frontend ẩn một hàng không đủ; server phải thực thi object-level authorization. Chỉ dùng users/data thử trong hệ thống được phép.

### 22.8. Rubric tổng kết

| Tiêu chí | Mức đạt |
| --- | --- |
| Metric definitions | Tử/mẫu số, time window và cohort đúng |
| Canonical dedup | Alert trùng không bị đếm thành nhiều lỗi |
| Developer view | Có action, root cause, owner, retest |
| AppSec view | Có risk, scanner health, coverage, triage gaps |
| Management view | Có confidence, business impact, quyết định |
| Provenance | Commit/digest/tool/ruleset/as-of có căn cứ |
| Privacy/security | Không lộ tokens, PII, source/HTTP ngoài quyền |
| Truthfulness | Không biến 0 alerts/partial scan thành PASS |

Bài tập không đạt nếu báo cáo không có mẫu số hoặc bỏ qua một confirmed blocker chỉ vì tổng dashboard đang xanh.

## 23. Thuật ngữ, tài liệu tham khảo và tổng kết

### 23.1. Bảng thuật ngữ

| Thuật ngữ | Giải thích |
| --- | --- |
| **Raw alert** | Tín hiệu/cảnh báo gốc do công cụ tạo |
| **Canonical finding** | Vấn đề chuẩn hóa theo root cause, có ID và lifecycle |
| **Triage** | Xác minh, phân loại, đánh giá ưu tiên và ghi bằng chứng |
| **Deduplication** | Nhận diện nhiều evidence cho cùng vấn đề theo policy |
| **True positive / false positive** | Kết luận sau khi đánh giá một alert trong bối cảnh được xác minh |
| **Precision** | `TP/(TP+FP)` trong cohort có labels đáng tin |
| **Recall** | `TP/(TP+FN)`, cần ground truth đầy đủ hoặc mẫu đo xác định |
| **Asset coverage** | Phần tài sản đủ điều kiện được kiểm theo policy |
| **Scenario coverage** | Phần kịch bản bắt buộc thực sự được kiểm chứng |
| **Authenticated coverage** | Phần kiểm thử động có xác minh đúng phiên/identity |
| **Execution completion** | Tỷ lệ scan jobs hoàn tất theo hợp đồng thực thi |
| **Provenance** | Bằng chứng về nguồn gốc source/build/tool/rules/report |
| **Cohort** | Nhóm quan sát với tiêu chí đủ điều kiện và phạm vi so sánh |
| **As-of** | Thời điểm chốt trạng thái dùng trong snapshot |
| **Data watermark** | Mốc dữ liệu đã được nhập/xử lý đáng tin |
| **Right-censoring** | Quan sát chưa có sự kiện kết thúc trong kỳ đo |
| **MTTR** | Một loại thời gian xử lý; phải ghi mốc đầu và cuối cụ thể |
| **Reopen** | Mở lại một finding đã đóng sau khi có bằng chứng cần sửa |
| **Accepted risk** | Rủi ro còn tồn tại được phê duyệt tạm thời hoặc có điều kiện |
| **Compensating control** | Biện pháp giảm rủi ro thay thế trong khi chưa sửa root cause |
| **Hard blocker** | Điều kiện bảo mật không thể bị điểm trung bình bù trừ |
| **INCONCLUSIVE** | Chưa đủ bằng chứng để kết luận PASS hoặc FAIL |
| **Drill-down** | Đi từ metric tổng hợp tới findings và evidence có kiểm soát |
| **Snapshot version** | Bản báo cáo có thể tái tạo và kiểm toán |
| **Exposure** | Phạm vi/tình trạng rủi ro đối với tài sản trong bối cảnh xác định |
| **Rule/query version** | Phiên bản nội dung detector ảnh hưởng tới kết quả so sánh |

### 23.2. Tài liệu nền tham khảo

Các nguồn sau có ích để kiểm định định dạng kết quả, quy trình quét và phương pháp kiểm chứng. Khi triển khai, đối chiếu với **version công cụ thực tế**:

1. [Semgrep Documentation](https://semgrep.dev/docs/) – rules, finding/triage workflow và cấu hình quét.
2. [CodeQL Documentation](https://codeql.github.com/docs/) – database, query packs, phân tích và output.
3. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) – Context, Scope, Authentication, Automation Framework, scan reports.
4. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) – cấu trúc tiêu chuẩn kết quả phân tích tĩnh.
5. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) – phương pháp lập kịch bản, kiểm thử và bằng chứng.
6. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) – lựa chọn các yêu cầu kiểm chứng web application.
7. [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) – định hướng hoạt động phát triển phần mềm an toàn.

Những tài liệu này **không đặt cùng một thời hạn sửa lỗi, thang risk weight, hay metric KPI bắt buộc cho mọi tổ chức**. Các ví dụ số trong bài phục vụ giảng dạy và phải được thay bằng data contract, threat model, policies cùng bằng chứng có thể audit tại đơn vị triển khai.

### 23.3. Năm câu hỏi trước khi gửi một báo cáo

1. **Đang báo về cái gì?** Raw alert, canonical finding, scan run, asset hay scenario?
2. **Mẫu số là gì?** Đã cố định cohort, window, eligibility và coverage chưa?
3. **Bằng chứng có đáng tin?** Đúng source/build, scanner version, authentication, completeness và triage chưa?
4. **Người đọc cần làm gì?** Developer sửa/test, AppSec triage/bù coverage, hay quản lý phê duyệt nguồn lực/ngoại lệ?
5. **Họ có quyền xem dữ liệu này không?** Đã redact secrets và kiểm quyền ở API/export/evidence link chưa?

### 23.4. Ghi nhớ

**Một hệ thống báo cáo bảo mật tốt không tạo ba sự thật cho ba đối tượng.** Nó lấy **một nguồn bằng chứng có provenance**, chuẩn hóa alerts thành findings có vòng đời, đo coverage và chất lượng quét, rồi trình bày đúng hành động cho **Developer**, năng lực kiểm chứng/rủi ro cho **AppSec**, và quyết định/độ chắc chắn cho **quản lý**.

Khi số findings giảm nhưng phạm vi quét giảm, ghi **NOT COMPARABLE**. Khi scan lỗi, mất auth hoặc thiếu test, ghi **INCONCLUSIVE** chứ không biến thành “0 vulnerabilities”. Khi finding được xác minh, giữ quy trình xử lý cho tới khi có **fix, deployment phù hợp và retest**. Khi rủi ro được chấp nhận, nó **không tự biến thành verified fixed**. Giá trị của báo cáo nằm ở việc giúp người đọc **quyết định đúng, biết ai chịu trách nhiệm, cần bằng chứng gì và có thể kiểm chứng lại**, chứ không phải làm cho các con số đẹp hơn.