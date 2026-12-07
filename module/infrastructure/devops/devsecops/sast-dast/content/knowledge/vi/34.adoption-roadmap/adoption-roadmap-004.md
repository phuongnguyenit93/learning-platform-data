# Bắt đầu từ quét có quan sát rồi tăng dần mức tự động hóa

Một nhóm phát triển vừa tiếp nhận hai dịch vụ Java/Spring Boot, một ứng dụng TypeScript SPA và một API được triển khai qua CI/CD. Họ muốn thêm **Semgrep**, **CodeQL** và **OWASP ZAP** ngay lập tức, sau đó đặt quy tắc “bất kỳ cảnh báo High nào cũng chặn merge”. Ngày đầu tiên, pipeline báo hàng trăm findings cũ, ZAP không đăng nhập được vào staging, CodeQL chưa trích xuất đầy đủ một module Java và một số báo cáo lặp cùng root cause. Hầu hết pull requests bị chặn nhưng nhóm bảo mật chưa thể xác định cảnh báo nào thực sự đáng sửa. Một vài người đề xuất **tắt rules, thêm ignore rộng hoặc loại job security** để công việc tiếp tục.

Vấn đề không phải nên hay không nên tự động hóa bảo mật. Vấn đề là **thứ tự trưởng thành**: trước khi biến output của scanner thành quyền quyết định merge/deploy, tổ chức cần biết **đã kiểm được gì, chưa kiểm được gì, kết quả nào đáng tin, ai nhận xử lý, trường hợp nào được chấp nhận rủi ro và khi nào một gate có thể chặn đúng sự kiện**.

Bài thuộc chương **Lộ trình áp dụng** của module **DEVSECOPS_SAST_DAST**. Mục tiêu xuyên suốt là **phân biệt SAST với DAST, xác minh kết quả, sử dụng Semgrep, CodeQL, OWASP ZAP trong CI/CD và triển khai thực tế**. Tư duy chính: **bắt đầu bằng những phép quét có khả năng quan sát và đối chiếu chứng cứ; chỉ tăng tự động hóa khi dữ liệu đủ chất lượng và có cơ chế xử lý sai lệch**. Tự động hóa không có nghĩa giao toàn quyền phán xét lỗ hổng cho scanner.

> **Lưu ý phạm vi:** Các repository, công ty, account, metrics, ngân sách và tình huống trong bài là **giả lập**. Mã/script/YAML dùng để minh họa thiết kế, không phải đã chạy trên hệ thống thực; các tùy chọn CLI, query suites, capabilities (bao gồm taint/interfile), licensing/edition và cú pháp automation phụ thuộc phiên bản. Cần xác minh tài liệu chính thức và công cụ được phê duyệt trước khi vận hành. DAST chỉ chạy trên endpoint, dữ liệu và tài khoản có quyền; không dùng quét chủ động với production, payment, email hoặc thao tác có side effects khi chưa có phê duyệt. Không đưa credentials, JWT, HTTP sessions hoặc source bí mật vào artifacts công khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao nên bắt đầu ở chế độ **observe/shadow** thay vì đưa mọi scanner findings vào blocking gate ngay ngày đầu.
2. Phân biệt **SAST trên source/dataflow**, **DAST trên ứng dụng đang chạy**, và cách các kết quả bổ sung thay vì phủ định nhau.
3. Xây **inventory** cho repositories, languages, build profiles, owners, critical risk paths và environments trước khi quét.
4. Thiết lập **baseline có provenance**: commit SHA, rulepack/query versions, effective scope, tool mode, build/deployment identity và report completeness.
5. Lập kế hoạch sử dụng Semgrep, CodeQL, ZAP ở phạm vi hợp lý với các giới hạn của từng tool.
6. Chuyển từ raw alerts thành **logical findings**, gắn owner, triage verdict, false-positive reason và bằng chứng.
7. Đo **precision/PPV trên tập đã xác minh**, known false negatives trên fixtures, scanner coverage và chi phí review mà không lạm dụng con số.
8. Thiết kế các **tầng maturity**: quan sát → cảnh báo có người nhận → gate với new findings → full/deep checks và DAST xác minh → governance tự động.
9. Định nghĩa **entry/exit criteria** cho từng tầng, không dùng deadline cứng như một lý do bỏ qua bằng chứng.
10. Viết quality gate phân biệt `SCAN_FAILED`, `INCONCLUSIVE_COVERAGE`, `REVIEW_REQUIRED`, `FAIL_SECURITY` và `PASS_WITH_DECLARED_SCOPE`.
11. Xử lý **legacy debt** bằng baseline/due dates mà vẫn chặn lỗ hổng nghiêm trọng mới.
12. Thiết kế positive/negative test fixtures chứng minh scanner/rules không âm thầm bị vô hiệu.
13. Bổ sung **DAST authenticated route/role coverage**, không xem “0 ZAP alerts” là an toàn.
14. Tổ chức risk exceptions có reason, approver, compensating controls và expiry.
15. Tăng quyền chặn của CI theo **risk, confidence, coverage và đội phụ trách**, đồng thời có rollback/incident response.
16. Đánh giá adoption theo cả kết quả an ninh và sức chịu tải của người review, không chỉ số alerts hoặc thời gian build.
17. Giao việc rõ cho AppSec, developer, platform, QA, product/risk owner và người quản lý chính sách.
18. Thiết lập chu kỳ cập nhật rule/query packs, scan suites, feature-flag changes và evidence retention.
19. Lập roadmap 0–30–60–90 ngày **có điều kiện**, tùy quy mô và rủi ro.
20. Trình bày kế hoạch áp dụng thực tế cho nhóm nhỏ, monorepo và nhiều đội sản phẩm.

## 2. Tại sao quét có quan sát là bước xuất phát đúng?

**“Có quan sát”** không chỉ là chạy job và lưu một bảng số lượng alerts. Nó có nghĩa nhóm biết:

- **Scanner nào** chạy, phiên bản/edition/mode nào?
- **Source hoặc app revision nào** được kiểm? Có trùng build triển khai không?
- **File, method, rule, query, route, role, tenant** nào được kiểm? Cái nào bị bỏ qua?
- **Job đã hoàn tất** chưa? Có parse/extraction errors, auth errors, timeout không?
- **Output nào** là raw alert, duplicate, logical finding, TP, FP, accepted risk, unknown?
- **Ai có quyền quyết định** và ai nhận remediation?
- **Chi phí kiểm chứng** là bao nhiêu và còn backlog không?
- **Scanner thực sự nhận được** những known-vulnerable positive fixtures quan trọng không?

Nếu không trả lời, bật `--error`/quality gate có thể biến **noise thành chặn giao hàng** và khiến nhóm tối ưu bằng cách tắt phép kiểm. Ngược lại, giữ observe mode mãi mà không có owner/triage/escalation sẽ chỉ là **thu thập dashboards**.

### 2.1. Observe mode không phải bỏ qua rủi ro

Trong giai đoạn đầu, CI job có thể chạy nhưng **không chặn mọi PR chỉ vì nhiều findings chưa triage**. Tuy vậy các sự kiện như **scanner không chạy, critical production exposure đã được xác nhận, secrets bị lộ, exploit trong môi trường thật, hoặc policy bắt buộc** vẫn cần kênh khẩn cấp riêng. Observe mode phải có SLA review, escalation và giới hạn thời gian; không phải cơ chế bỏ qua cảnh báo nguy hiểm.

### 2.2. Bốn câu hỏi trước khi tự động hóa

| Câu hỏi | Cần biết | Nếu chưa biết |
|---|---|---|
| **Chúng ta quét được gì?** | Input/rules/route coverage | Không dựng gate từ report rỗng |
| **Chúng ta tin loại finding nào?** | Rule claim, TP/FP sample, fixtures | Triage/manual before automatic block |
| **Ai sửa và khi nào?** | Owner, risk SLA, escalation | Đừng mở gate làm PR mắc kẹt vô chủ |
| **Làm sao chặn an toàn?** | Fail policy, exceptions, rollback | Giữ advisory với incident response trước |

### 2.3. SAST và DAST không có cùng ý nghĩa của “không phát hiện”

SAST như Semgrep/CodeQL đọc code/mô hình dataflow và có thể phát hiện đường source→sink trong một branch chưa chạy ở staging. DAST như ZAP chỉ quan sát những request mà nó thực gửi hoặc traffic qua proxy, trong target/version/auth scope đã khai báo. Vì vậy:

**CodeQL có SQLi path, ZAP không báo** chưa chứng minh CodeQL FP. **ZAP thấy cookie thiếu thuộc tính ở final ingress, Semgrep không báo** chưa chứng minh ZAP FP. Nhiệm vụ AppSec là hợp nhất chứng cứ đúng **risk path và deployment**, không ép tất cả công cụ trả cùng một kết quả.

## 3. Bản đồ trưởng thành: sáu mức, một đường đi có điều kiện

| Mức | Tên vận hành | Quyết định tự động | Kết quả tối thiểu |
|---|---|---|---|
| **M0** | Kiểm kê và an toàn | Chưa gate | Owner, scope, permissions, environments, source/build map |
| **M1** | Quét quan sát (shadow) | Thu evidence, không chặn theo alert count | Baseline chạy đủ, reports parse được, gaps hiện rõ |
| **M2** | Cảnh báo có điều phối (advisory) | Tạo issue/notify, người review phán đoán | Dedup, triage, SLA, FP/FN evidence |
| **M3** | Gate có giới hạn theo rủi ro | Chặn **đối tượng mới đã rõ** và lỗi execution/coverage quan trọng | Protected policy, positive fixtures, exception workflow |
| **M4** | Gate đa tầng và DAST xác minh | SAST fast/deep; authenticated API/DAST; release evidence | Risk-path coverage, run provenance và verified remediation |
| **M5** | Tối ưu liên tục, policy-as-code | Risk-aware enforcement + drift/config monitoring | Metrics bền vững, model tuning, SLO, audit/rollback |

**Không nhất thiết** mọi dự án dùng đủ sáu nhãn hoặc đi tuyến tính. Một dịch vụ xử lý thanh toán có thể cần M4 controls sớm, trong khi ứng dụng nội bộ vẫn ở M2 với một số rules bắt buộc. Maturity là **năng lực có bằng chứng**, không phải độ lớn của file YAML CI.

### 3.1. Điều kiện chuyển mức thay vì “đến ngày là bật”

```mermaid
flowchart TD
    A["M0: ownership and scope"] --> B["M1: observe/shadow"]
    B --> C{"Reports complete\ncoverage known?"}
    C -->|"No"| B
    C -->|"Yes"| D["M2: triage + advisory"]
    D --> E{"Rule confidence, owner,\nSLA, exception path?"}
    E -->|"No"| D
    E -->|"Yes"| F["M3: narrow security gate"]
    F --> G{"Fixtures and\nrisk-path verification?"}
    G -->|"No"| F
    G -->|"Yes"| H["M4: SAST + DAST release gate"]
    H --> I["M5: monitor, tune, audit, rollback"]
    I --> J{"Drift or regression?"}
    J -->|"Yes"| D
    J -->|"No"| I
```

**Regression có thể khiến một phần pipeline quay về advisory có kiểm soát**, nhưng không được lặng lẽ gỡ toàn bộ security gates. Đối với high-risk required controls, tổ chức phải chọn fail-closed hay manual hold, có người duyệt và trace.

## 4. Các vai trò và quyền quyết định tối thiểu

| Vai trò | Trách nhiệm | Điều không nên làm |
|---|---|---|
| **AppSec/security champion** | Rule claims, triage rubric, critical risk, training | Tự đổi TP thành FP để giảm backlog |
| **Platform/DevOps** | Runner, CI provenance, artifact ACL, scanner reliability | Xóa required jobs khi performance giảm |
| **Developer/service owner** | Source context, patch, regression tests, review evidence | Auto-ignore findings không lý do |
| **QA/API owner** | Fixture identities, contracts, authenticated DAST, test data | DAST vào production không được cấp phép |
| **Product/risk owner** | Business criticality, accept/deny risk, SLA | Thay bằng “scanner không báo” |
| **SRE/deployment owner** | Images, ingress, config drift, rollout, availability | Báo source fix khi chỉ đổi feature flag |
| **Security governance** | Exception approvals, separation of duties, expiry | Cho waiver không hạn và không scope |
| **Metrics steward** | Population, dedup, review effort, trend definitions | Báo PPV/recall trên denominator không hợp lệ |

### 4.1. Một ví dụ RACI thực tế

| Công việc | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Chọn scanner mode/rules | AppSec + platform | Security lead | Dev/QA | Risk owner |
| Phân loại finding | AppSec reviewer | Service security owner | Developer | Product |
| Sửa SQL injection | Developer | Service owner | AppSec | QA/Platform |
| Tạo ZAP staging account | QA/IdP | QA lead | AppSec | SRE |
| Bật merge gate | Platform | Engineering lead + security | Service owners | All developers |
| Chấp nhận High risk tạm thời | Risk owner | Authorized risk authority | AppSec/legal nếu cần | Platform |
| Gia hạn exception | Risk owner | Authorized approver | AppSec | Audit |
| Monitoring scan failures | Platform/SRE | Platform lead | AppSec | Service owners |

Đây là **mẫu đề xuất**, không phải cấu trúc bắt buộc. Quyền quyết định cần phù hợp chính sách tổ chức nhưng **tránh để cùng một người tạo finding, tự dismiss và tự phê duyệt exception** cho rủi ro cao.

## 5. Kiểm kê hệ thống: “repo nào” chưa đủ

Để lập thứ tự rollout, cần **bản đồ assets, repositories, builds và reachable risk paths**.

### 5.1. Inventory tối thiểu

| Trường | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| Asset/service | `orders-api` | Đơn vị ownership và risk |
| Repository + SHA policy | `team/orders` | Biết source nào cần quét |
| Language/framework | Java/Spring, TypeScript SPA | Chọn Semgrep/CodeQL queries |
| Build mode | Maven multi-module | CodeQL Java extraction |
| Runtime artifact | Image digest + config hash | Liên hệ SAST với DAST |
| Entrypoints | HTTP/API, queue, cron | DAST chỉ phủ một phần |
| High-value data | Orders, account records | Ưu tiên control paths |
| Trust boundary | Request/tenant→repository | Định nghĩa source/sink |
| Authorization policy | Same-role owner/tenant | Regression fixtures |
| Critical rules | SQLi, command, XSS, authz, secrets | Không bị loại khi tune |
| Environments | Dev/PR, staging, production | DAST scope/permissions |
| Critical dependencies | Auth library, API schema | Trigger deep scan |
| Scan schedule | PR, main, nightly, release | Coverage/freshness |
| Owner/SLAs | Team A, AppSec reviewer | Escalation khi lỗi |
| Test account/data | Synthetic roles, tenant fixtures | Authentication/behavior evidence |

### 5.2. Xếp thứ tự triển khai theo rủi ro

Một cách chọn pilot:

1. **Ứng dụng có owner tích cực**, build đáng tin, có test environment cô lập và data synthetic.
2. Một vài **risk paths quan trọng nhưng có thể kiểm**: SQLi Java, DOM XSS trong TS, authorization qua hai users, headers qua proxy.
3. Tránh pilot chỉ trên repo docs vô hại khiến mọi scanner “0 alerts”.
4. Tránh bắt đầu với production không có staging auth/fixtures: DAST evidence sẽ rỗng và dễ dẫn đến kết luận sai.
5. Đưa service critical cao vào roadmap ngay, nhưng cần controls/owners phù hợp chứ không chạy active scan tùy tiện.

### 5.3. Chính sách “không có file/route” phải minh bạch

Một repo không được CodeQL trích xuất Java vì build fail cần trạng thái `COVERAGE_GAP`, không phải `SAFE_NO_FINDINGS`. Một ZAP scan chỉ vào landing page và không login cần `AUTH_NOT_VERIFIED` hoặc `ROUTE_NOT_VISITED`. Hai trạng thái này nên hiện trên dashboard cùng số findings.

## 6. Quy ước data contract trước khi tích hợp ba scanner

### 6.1. Không cộng raw alerts thành vulnerabilities

| Đơn vị | Ví dụ | Dùng cho metric nào |
|---|---|---|
| Raw observation | ZAP header alert ở 20 URLs | Report volume |
| SAST path observation | CodeQL SQLi source→sink | Candidate evidence |
| Logical finding | Một SQLi root cause ở query builder | Triage/remediation |
| Risk path | HTTP q→service→SQL sink trên role/tenant | Security verification |
| Test case | User A truy cập object B | Ground truth có giới hạn |
| Scan run | Tool/version/commit/scope | Provenance/coverage |
| Review event | Reviewer làm 15 phút | Human verification cost |
| Risk exception | Waiver có owner/expiry | Governance |

Đếm **Semgrep+CodeQL+ZAP cùng SQLi path** là ba observations có thể thuộc **một logical issue**. Không gộp nhầm paths có identity/tenant/guard khác nhau; dedup cần root cause + source/sink + entrypoint + authorization context.

### 6.2. Taxonomy outcome

```yaml
findingLabels:
  - UNREVIEWED
  - TRUE_POSITIVE
  - FALSE_POSITIVE
  - INCONCLUSIVE
  - DUPLICATE_OBSERVATION

remediationStates:
  - OPEN
  - FIX_IN_PROGRESS
  - FIX_IMPLEMENTED
  - FIX_VERIFIED
  - RISK_ACCEPTED
  - REOPENED

scanStates:
  - NOT_RUN
  - COMPLETED_WITH_DECLARED_SCOPE
  - SCAN_FAILED
  - INCONCLUSIVE_COVERAGE
  - INVALID_PROVENANCE
  - AUTH_NOT_VERIFIED
  - ROUTE_NOT_VISITED
```

Các enums này là **mẫu data contract nội bộ**, không phải status native của Semgrep/CodeQL/ZAP. **TP được sửa vẫn là TP trong lịch sử detection**; `RISK_ACCEPTED` không tự đổi thành FP.

### 6.3. Provenance record mẫu

```yaml
scanRun:
  exampleOnly: true
  runId: lab-2026-001
  repository: sample/orders-api
  sourceSha: TO_FILL
  deployedImageDigest: NOT_APPLICABLE_TO_SAST
  scanner: Semgrep
  scannerVersion: TO_FILL
  engineMode: TO_FILL
  rulesetDigest: TO_FILL
  targetRoots: ["src/main/java"]
  requiredFiles: TO_FILL
  analyzedFiles: TO_FILL
  parserErrorCount: TO_FILL
  expectedPositiveFixtures: TO_FILL
  detectedPositiveFixtures: TO_FILL
  reportStatus: NOT_RUN
  owner: appsec-pilot
```

**Không điền expected thành actual**. Nếu source SHA, ruleset hoặc scope thiếu, scan report chưa đủ sức dùng làm blocking evidence.

## 7. Chọn công cụ: mục tiêu nào, bằng chứng nào?

| Công cụ | Thế mạnh | Giới hạn thường gặp | Giai đoạn phù hợp |
|---|---|---|---|
| **Semgrep** | Rules structural/taint tùy engine, chạy nhanh ở PR, custom patterns | Taint/cross-file phụ thuộc mode/edition; FP của structural heuristics | M1 baseline → M3 PR risk gate |
| **CodeQL** | Dataflow/taint, code paths, language queries | Build/extraction/query model, runtime reachability không tự biết | M1 source baseline → M4 deep/main/release |
| **OWASP ZAP** | HTTP proxy, passive/active rules, runtime headers/cookies/endpoints | Chỉ routes/requests/auth được quan sát; không hiểu business authorization tự động | M1–M2 passive staging → M4 authenticated DAST |
| **JUnit/API integration tests** | Ground-truth behavior theo test fixture | Chỉ biết các scenarios đã viết | M0 setup → mandatory M3/M4 |
| **Manual code/runtime review** | Hiểu policy, guard và root cause | Tốn effort, có reviewer bias | Toàn bộ maturity |
| **SBOM/SCA, secrets, IaC scans** | Các risk classes ngoài SAST/DAST | Không thay injection/authorization testing | Tùy scope module mở rộng |

Một mô hình tốt không cố thay **mọi thứ bằng một scanner**: Semgrep/CodeQL phát hiện code weaknesses, ZAP xác minh HTTP behaviors, còn business logic như BOLA cần targeted API tests với **hai tài khoản cùng role nhưng khác owner**.

### 7.1. Chọn first rules không phải chọn nhiều rules nhất

Với Java/Spring, bắt đầu từ:

- Untrusted input→raw SQL/command execution.
- Path traversal/file access.
- SSRF URL sinks với redirect/allowlist context.
- Unsafe deserialization/cipher use theo policy.
- Security configuration/authorization bypass candidate.
- Misuse của logging sensitive data.

Với TypeScript/SPA, ưu tiên DOM XSS source→sink và dangerous client patterns. **Không dùng alert count để chọn**: một SQLi có tác động lớn có thể quan trọng hơn 200 heuristic informational findings.

## 8. Semgrep trong giai đoạn quan sát

### 8.1. Mục tiêu M1

Xây một scan profile:

- Chỉ quét repositories đã có owner và đúng source roots.
- Ghi Semgrep CLI version, effective config, parser errors/skipped files.
- Lưu report JSON/SARIF ở nơi hạn chế quyền.
- Không chặn PR chỉ vì unreviewed findings trong giai đoạn calibration.
- Có 1–2 custom rule fixtures (unsafe/safe) để thử parser/matching.
- Có schedule full main scan khi PR scanning có limited scope.

### 8.2. Lệnh minh họa, chỉ khi có quyền trên repo

```bash
# Pilot on an authorized repository, after pinning Semgrep CLI version.
semgrep version

semgrep scan \
  --config security/semgrep-reviewed.yml \
  --json \
  --output evidence/semgrep-observe.json \
  src/main/java
```

File `security/semgrep-reviewed.yml` là **artifact giả định của một repo pilot**, không được tạo bởi bài này. Với tool/edition/CLI cụ thể, kiểm `semgrep scan --help`, defaults và các flags. Không dùng `|| true` trong production rồi coi scanner crash là thành công: có thể **không chặn finding** ở observe mode nhưng vẫn phải **ghi execution failure**.

### 8.3. Quy tắc rule review

Một rule structural phát hiện `String sql = $A + $B` có thể match SQL literal concatenation an toàn. Để đánh là SQLi TP, phải xem **untrusted input và execution sink** hoặc rule claim hẹp hơn. Khi rule có FP cao, viết safe negative fixture; giữ known-vulnerable positive fixture để tune không làm mất detection.

### 8.4. Transition sang blocking

Không tự đổi `--config auto`/rulepack mặc định sang `--error` cho mọi finding. Chọn một **reviewed mandatory rule subset** với scope rõ, người chịu trách nhiệm, known FP handling, baseline và scan-completeness guard. New critical findings chưa được review có thể là `REVIEW_REQUIRED` thay vì mặc định `FALSE_POSITIVE` hay PASS.

## 9. CodeQL trong giai đoạn quan sát

CodeQL có thể phát hiện những **luồng dữ liệu qua nhiều lớp Java/Spring** mà heuristic pattern đơn giản không nhận diện. Tuy nhiên một CodeQL database không đầy đủ sẽ tạo **bỏ sót giả**: scanner chạy xong nhưng những Java classes quan trọng không có trong input.

### 9.1. Đo chất lượng extraction trước số lượng findings

Với Java/Maven/Gradle:

1. Kiểm Java version/toolchain và build profile thực tế của repo.
2. Tạo database cho **đúng checkout revision**.
3. Quan sát extraction logs và source files/classes có trong database.
4. Xác nhận các entrypoints, services, repositories và security config được phân tích.
5. Chạy query suite đã phê duyệt có IDs/versions rõ.
6. Giữ SARIF có provenance, kiểm report completeness và security query coverage.
7. Thêm known vulnerable query fixture nếu có custom dataflow models.
8. Tránh kết luận “CodeQL 0 alerts” khi extraction/build thất bại.

### 9.2. CLI minh họa

```bash
# From approved, fixed source revision.
codeql version

codeql database create evidence/codeql-orders \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -B -DskipTests package"

# Check pack/suite availability and exact CLI version before executing.
codeql database analyze evidence/codeql-orders \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=evidence/codeql-observe.sarif
```

Đường dẫn query suite là **minh họa cần xác minh ở phiên bản cài đặt**; scanner/query versions thay đổi, không phải mọi setup dùng cùng pack specifier. Nếu build mode `none`/`autobuild` được hỗ trợ, cách dùng phụ thuộc language/CLI/repository. Không chọn mode rút gọn chỉ để bỏ qua lỗi build mà không kiểm missing source.

### 9.3. Đọc CodeQL SARIF không chỉ tìm count

| Trường/khía cạnh | Câu hỏi cần trả lời |
|---|---|
| Rule/query ID | Query claim chính xác là gì? |
| `results[].locations` | Sink/primary location là đâu? |
| `codeFlows` (nếu có) | Source→intermediate→sink có đúng mô hình? |
| `partialFingerprints` (nếu có) | Giúp stable identity qua line shifts thế nào? |
| Source revision | Kết quả có đúng PR/release SHA không? |
| Database extraction | Những methods critical có hiện diện không? |
| Query pack/model digest | Có bị đổi mà không được review không? |
| Report parser/ingestion | SARIF được đọc đầy đủ và đúng run không? |

Không tự vẽ path nếu query chỉ trả `problem` không có `codeFlows`. Hai CodeQL alerts tại cùng sink có thể phản ánh **hai nguồn/caller paths khác nhau**, nên grouping cần source+sink+guard context, không chỉ file:line.

### 9.4. Tách việc “query không báo” khỏi việc “không chạy”

Nếu một SQL injection fixture đã chứng minh raw SQL path nhưng CodeQL không báo, kiểm:

- Database có source/sink methods không?
- Query SQLi có trong active suite không?
- Có framework/custom library mà source/sink chưa được model?
- Query có local/global taint phù hợp?
- Có barrier model quá rộng làm mất flow?
- Finding có bị suppression, baseline hay report filter che không?

Nếu query chạy đúng input nhưng không nhận diện weakness thuộc claim, ghi **known FN** theo phạm vi đã kiểm. Nếu source không được extract, ghi **COVERAGE_GAP**. Phương án sửa tương ứng khác nhau.

## 10. ZAP trong giai đoạn quan sát: ưu tiên passive và known routes

**OWASP ZAP** đọc được HTTP requests/responses, cookies, headers, proxy/redirect behavior và các cảnh báo từ add-ons. Nó không tự hiểu mọi authorization rule theo owner, tenant hay customer relationship.

### 10.1. M1/M2 DAST scope

- Dùng **staging hoặc ephemeral environment được cấp phép**, không quét production tùy tiện.
- Biết target build/image digest; DAST trên revision khác SAST là evidence khác.
- Seed synthetic objects; tránh email/SMS/payment thật.
- Có test accounts theo role/tenant và verified login flow.
- Bắt đầu từ **HTTP proxy/passive observations** và một số API routes known-good.
- Lưu visited route/method inventory và request status, không chỉ alert count.
- Kiểm session expiry, `401`/`403`/`302`/HTML login body để biết scan có thật sự authenticated.
- Không bật active scan trước khi có policy, rate budget, side-effect controls và rollback.
- Giữ raw HTTP history restricted; report tổng hợp phải redact tokens/PII.

### 10.2. Phân biệt 3 loại “DAST 0 alerts”

| Tình huống | Thực chất | Dashboard |
|---|---|---|
| ZAP không truy cập được staging | Scanner chưa kiểm | `SCAN_FAILED`/`TARGET_UNAVAILABLE` |
| ZAP chỉ quét `/login` | Protected routes chưa được kiểm | `AUTH_NOT_VERIFIED`/`COVERAGE_GAP` |
| ZAP đã gửi requests qua đúng routes/principals, không rule nào cảnh báo | Không có alert trong *declared scope* | `COMPLETED_WITH_DECLARED_SCOPE`, không “ứng dụng an toàn” |

**Positive control cực kỳ quan trọng**: nếu user A không đọc được object của chính mình vì credentials sai, test A→B bị deny **không** chứng minh authorization bảo vệ tốt.

### 10.3. ZAP Baseline phù hợp ở đâu?

Một ZAP Baseline Scan thường cung cấp các kiểm tra passive trên traffic đã quan sát. Nó hữu ích cho low-impact observation về headers/cookies/information disclosure, nhưng **không phải kiểm đầy đủ SQLi/BOLA của API protected**. Một số tính năng phụ thuộc add-on/version và target navigation; vì vậy không thể lấy **Baseline “0 alerts”** thay cho typed API tests, authenticated spider/route inventory hoặc manual verification.

### 10.4. Tăng dần DAST automation

| Mức | Đích | Cách triển khai an toàn |
|---|---|---|
| M1 | Manual/passthrough HTTP capture | QA gửi known safe requests qua local ZAP proxy |
| M2 | Passive scan với route manifest | Staging API smoke traffic + redacted report |
| M3 | Authenticated basic verification | Login health check, positive controls, no side effects |
| M4 | Scheduled/release targeted scan | OpenAPI import, role coverage, scan plans có budget, isolated staging |
| M5 | Continuous drift/replay | Detect missing routes/auth and freshness; custom business-risk checks |

### 10.5. API business logic phải có người định nghĩa expected

Với BOLA, sample test:

```text
An (VIEWER, tenant Alpha) owns docA
Binh (VIEWER, tenant Alpha) owns docB
Chi (VIEWER, tenant Beta) owns docC

An -> docA : ALLOW (positive control)
Binh -> docB : ALLOW (positive control)
An -> docB : DENY (horizontal authorization)
An -> docC : DENY (cross-tenant authorization)
An -> shared docB : ALLOW READ only if explicit grant
```

Generic ZAP rules không tự biết grant semantics; targeted integration/API tests mới là oracle cho policy ấy. Khi đưa vào CI, không chỉ kiểm HTTP status: response body, side effects và audit logs trong lab cũng cần phù hợp.

## 11. Quy tắc baseline: ghi những gì, không miễn trừ tất cả

Baseline là **ảnh chụp nợ tồn đọng + nguồn gốc + kế hoạch triage**, không phải “đánh mọi finding cũ là accepted risk”.

### 11.1. Baseline tại thời điểm T0

Lưu:

- `baselineSourceSha`, source roots/language set.
- `scannerVersion`, `engineMode`, `rulesetDigest`, CodeQL query pack/model versions.
- `scanSucceeded` và parser/extraction warnings.
- `rawObservationCount`, deduplicated logical findings.
- `riskCriticality`, severity, confidence, category/CWE.
- `firstSeenAt`, last seen, state of review.
- `owner` và target remediation date.
- `scopeExclusions`/rationale/approver/expiry.
- DAST target build, authenticated routes and identities.
- **Known missing coverage/uncertainties** and scheduled follow-up.
- Artifact access permissions và retention.

### 11.2. New-vs-existing là vấn đề identity, không chỉ line number

Khi một function bị di chuyển vài dòng hoặc rename file, một scanner có thể coi issue cũ là mới. Khi source/sink paths khác nhau nhưng sink cùng một dòng, chúng có thể là findings khác. Baseline matching nên dùng **logical root cause identity**, code location, rule ID, provenance, SARIF partial fingerprints khi có, và reviewer-confirmed split/merge links.

Không tự xác định “new vulnerability” chỉ bằng `startLine` hay “all alerts not in baseline” khi đổi tool/pack khiến IDs thay hàng loạt. Ghi `BASELINE_INCOMPATIBLE` để review hoặc chạy comparable scan.

### 11.3. Legacy debt có owner và giới hạn

Một ví dụ giả:

| Nhóm finding tồn đọng | Hành động ở M2 | Trước M3 |
|---|---|---|
| Confirmed Critical/High reachable | Sửa gấp/escalate | Không miễn trừ mặc định |
| Confirmed Medium | Sprint backlog có deadline | Theo risk SLA |
| Suspected High chưa đủ evidence | Giao reviewer, thu source/runtime context | `REVIEW_REQUIRED` |
| Confirmed FP | Reason, evidence, narrow rule tuning | Regression tests |
| Duplicate observation | Link logical finding | Không count nhiều lần |
| Accepted risk | Business owner, approval, expiry | Validate exception còn hạn |
| Coverage gap | Platform fix scanner/auth | Mandatory execution guard |
| Legacy findings lower risk | Baseline theo cohort, theo dõi trends | Không xóa khỏi visibility |

### 11.4. Tại sao phải giữ source and ruleset comparability?

Nếu ngày T0 quét 200 Java files với 100 rules, ngày T1 chỉ quét 40 changed files với 10 rules và báo 0 High, **không thể nói nợ đã giảm**. Số findings giảm có thể do giảm coverage. Luôn hiển thị `scannedRequiredFiles`/`enabledRequiredRules`/`fixtureDetections` cùng issue count.

## 12. Giai đoạn M0 — Chuẩn bị scope, permissions và test oracle

**Mục tiêu:** Có thể quét an toàn, biết phạm vi và có người chịu trách nhiệm. Chưa cần kết quả security từ scanner.

### 12.1. Công việc

1. Chọn 1–3 pilot services theo rủi ro và readiness.
2. Xác nhận owners, risk approvers, incident contacts.
3. Inventory source/build/deploy, languages, entrypoints, secrets handling.
4. Phê duyệt scope cho mỗi scanner; DAST chỉ ở staging/ephemeral target với synthetic data.
5. Thiết kế service accounts ít quyền, storage ACL/TTL, runner isolation.
6. Chọn minimal high-value security rules.
7. Thiết kế positive/negative fixtures ít nhất cho một risk path.
8. Viết cách tạo/nhận report, normalizing fields và owners.
9. Xác định quy tắc khi scanner/target unavailable.
10. Có rollback/kill switch cho DAST job nếu gây side effects.
11. Đặt SLO pilot về runtime/review effort.
12. Xác nhận đã có môi trường test có thể rebuild từ source SHA.

### 12.2. Exit criteria M0

- Có **inventory có owner**, source/deploy mapping cho pilot.
- Có ít nhất một **approved SAST rule profile** và DAST target/scope được phê duyệt.
- Có test accounts và synthetic data cho một authenticated risk path.
- Có CI permission model (untrusted PR không có production secrets).
- Có đường nhận triage và incident escalation.
- Có source/binary artifact provenance method.
- Những gaps đã biết được ghi; không tự coi gap là PASS.

### 12.3. Lỗi triển khai M0 phổ biến

- Lấy sample repo có thể compile nhưng không đại diện business.
- Không có staging data/identities, ZAP chỉ check public homepage.
- Mọi security decisions thuộc một người duy nhất không có backup.
- Không xác định ai phê duyệt exception.
- Không biết compiled classes nào CodeQL thực phân tích.
- Đưa scanner secret upload vào fork PR.
- Quét ngoài allowlist vì chọn wildcard host quá rộng.

## 13. Giai đoạn M1 — Shadow scan có nhật ký chất lượng

**Mục tiêu:** Quét thực trên các source/targets được phép, nhưng **chưa chặn merge chỉ vì raw findings**. M1 phải tạo evidence đủ để quyết định rule nào có thể đưa vào gate.

### 13.1. Thiết kế chạy shadow

- Semgrep ở PR/main, lưu JSON/SARIF với scan SHA.
- CodeQL deep scan trên main/scheduled hoặc PR selective theo policy, validate Java extraction.
- ZAP passive/targeted staging smoke ở build thật, có auth positive control.
- Ghi scanner success riêng và findings riêng.
- Normalize/reconcile duplicates, không cộng alerts từ tools thành vulnerabilities.
- AppSec review sample theo rule/severity/service, đặc biệt critical candidate.
- Log tool errors/parse skips/route gaps.
- Chọn 1–2 known-unsafe fixtures để bắt mất detection.
- Không hiển thị “Green Secure” khi job chỉ observe.

### 13.2. Một tuần kết quả M1 giả định

```yaml
shadowWeek:
  exampleOnly: true
  repositories: 3
  semgrepRuns: 85
  codeqlRuns: 8
  zapRuns: 5
  rawObservations: 280
  uniqueCandidateFindings: 90
  adjudicatedTP: 25
  adjudicatedFP: 30
  unresolved: 35
  codeqlRequiredFilesParsed: "180/200"
  zapProtectedRoutesVisited: "6/10"
  scannerExecutionErrors: 2
  aggregateReadiness: INCONCLUSIVE_COVERAGE
```

Không có scan nào thực được chạy khi soạn bài. Các số `25+30+35=90` nhất quán, nhưng PPV trên `25+30=55` adjudicated không đại diện toàn bộ 90 nếu việc chọn mẫu không ngẫu nhiên. `180/200` và `6/10` cho thấy **không sẵn sàng bật blocking gate toàn phần**, dù scanner trả kết quả.

### 13.3. Exit criteria M1

- Report artifacts đọc được, có exact source/target provenance.
- Required source/queries/route coverage được đo và có owner sửa gaps.
- Có ít nhất một vòng review findings, không phải report không ai đọc.
- False positives và duplicates được phân loại có lý do.
- Known unsafe positive fixtures không bị scanner bỏ qua.
- DAST auth/seed controls đã có evidence.
- Người dùng dashboard nhìn thấy `NOT_RUN/INCONCLUSIVE` rõ ràng.
- Có baseline T0 và defect backlog.

**Nếu scanner error rate cao hoặc CodeQL extraction thiếu critical classes, tiếp tục sửa M1**; đừng chặn merge hàng loạt chỉ vì lịch rollout đã tới.

## 14. Giai đoạn M2 — Advisory có người nhận và SLA

**Mục tiêu:** Mọi logical finding mới có owner và cơ chế review, không nằm mãi ở danh sách alert thô.

### 14.1. Flow từ observation tới quyết định

```mermaid
flowchart TD
    A["Semgrep / CodeQL / ZAP observations"] --> B["Normalize and deduplicate"]
    B --> C["Assign service and security owner"]
    C --> D["Review rule claim and actual evidence"]
    D --> E{"Conclusion?"}
    E -->|"TP"| F["Fix planning + risk priority"]
    E -->|"FP"| G["Reason + safe fixture + rule tuning"]
    E -->|"Unknown"| H["Evidence request + SLA"]
    E -->|"Duplicate"| I["Link to logical root cause"]
    F --> J["Regression tests + comparable retest"]
    G --> K["Rule/model pack review"]
    H --> D
    J --> L["Verified disposition"]
    K --> L
    I --> L
```

### 14.2. Triage rubric 6 bước

1. **Claim:** tool/rule thực nói gì (SQLi, unsafe API, header, authorization)?
2. **Source path:** input/entrypoint, propagation, sink, guards, sanitizers và reachable context?
3. **Execution context:** build/revision, configs, deployed target, auth, roles, tenants?
4. **Evidence:** CodeQL codeFlows nếu có, Semgrep exact pattern, ZAP request/response, reproducer safe?
5. **Decision:** TP/FP/UNKNOWN/INCONCLUSIVE theo **claim** và evidence level.
6. **Action:** Fix, rule tuning, exception có duyệt, rescan, reviewer owner/SLA.

### 14.3. Tại sao “không reproduce được” chưa là FP?

Một code-level SQLi path có thể không xuất hiện ở staging do feature flag tắt, API route chưa vào ZAP Context, thiếu session hoặc app deploy khác commit. Một lần DAST 404/401 không phủ nhận source weakness. Tình trạng hợp lý là `VALID_CODE_PATTERN_BUT_DEPLOYMENT_NOT_VERIFIED` hoặc `INCONCLUSIVE_REACHABILITY`, có owner đi thu evidence.

### 14.4. Lấy mẫu để đo rule quality

Nếu volume cao, ưu tiên review full Critical/High theo policy nhưng đồng thời lấy mẫu **Medium/Low** theo rule family/language để ước lượng PPV mà không bị selection bias. Tách:

- `PPV_reviewed=TP/(TP+FP)` trong những findings đã adjudicate.
- `unresolved_share=UNKNOWN/unique_candidates`.
- `fixture_recall=detected_known_vulnerable/(all_known_vulnerable_in_tested_scope)`.
- `FPR=FP/(FP+TN)` **chỉ khi có safe ground-truth corpus**.
- Reviewer minutes, time to first review và dedup cost.

Không suy **production recall** từ những FN chưa ai biết; không gọi `FP/(TP+FP)` là FPR.

### 14.5. Exit criteria M2

- New findings có owner và không vượt `time-to-first-review` SLO ở nhóm critical.
- Rules có high noise đã có safe negative tests và owner cải tiến.
- Có cơ chế second review cho severity cao hoặc disputed FP.
- Baseline legacy debt có due dates.
- Risk exceptions có approver/expiry.
- QA có input/identity fixtures để xác minh critical risk paths.
- Tài liệu “cách xử lý bị chặn sai” và escalation đã thử qua diễn tập.
- Nền tảng có thể bật **một nhóm gate nhỏ** mà không làm mất coverage.

## 15. Giai đoạn M3 — Từ advisory tới gate giới hạn

Đây là bước dễ gặp phản ứng nhất: **thay đổi quyền quyết định** từ “cảnh báo để xem” sang “cản trở merge/release”. Vì vậy không chuyển tất cả findings sang blocking cùng lúc.

### 15.1. Chọn các lớp rủi ro đáng tin trước

Một gate PR sớm có thể chặn:

- Confirmed new Critical/High findings chưa có exception hợp lệ.
- Required positive fixtures bỗng không detect (detector regression).
- Scanner fail/critical source extraction gap **theo policy đã công bố**.
- Thay security rules/exclusions không có review.
- Unreviewed critical candidates quá SLA cần manual approval.
- Secret exposure hoặc rủi ro đã xác nhận thuộc incident policy.

Không nên chặn **mọi raw low-confidence warning** ở pilot chưa calibration. Khi policy “new High” chưa có reliable baseline matching, tạm đưa `REVIEW_REQUIRED` để reviewer phân xử thay vì ép auto-fail không có đường xử lý.

### 15.2. Hộp công cụ xử lý false positives

- Review evidence và chứng minh claim sai.
- Narrow exception theo exact rule/finding/source scope nếu policy cho phép.
- Ghi `reason`, reviewer, approver, expiry (kể cả FP suppression nếu cần audit).
- Viết safe negative fixture.
- Bảo toàn unsafe positive fixture.
- Fix rule/model và kiểm lặp lại corpus.
- Không blanket disable toàn CWE-89/CWE-79 khi FP tăng.
- Tách detector claims khác nhau (structural policy vs taint exploitability).

### 15.3. Gate new-code không phải quét changed-files-only

Ba khái niệm khác nhau:

1. **Input-scoped:** scanner chỉ phân tích files thay đổi, có thể bỏ cross-file source/sink paths.
2. **Result-scoped/new findings:** scanner phân tích phạm vi đủ rộng nhưng chỉ chặn issue mới đối với baseline tương thích.
3. **Incremental computation:** engine tái sử dụng tính toán đúng cơ chế được hỗ trợ với provenance.

Không gọi cả ba là “incremental scan”. PR chỉ sửa `OrderController` nhưng sink ở `OrderRepository` không đổi: nếu tool quét changed-files-only, SQLi path có thể bị bỏ sót. M3 nên ưu tiên **gating new findings trên coverage hợp lệ**, với trigger deep/full scan khi shared libraries, security configs, rules/model packs, dependency/build files thay đổi.

### 15.4. Exit criteria M3

- Blocking ruleset được AppSec review, có positive/negative fixtures.
- CodeQL/Semgrep required sources được phân tích đúng SHA.
- New-vs-existing finding identity đủ ổn định hoặc có manual review.
- Gate errors có triage/playbook; branch protection không bỏ job required.
- Có risk exception workflow không cho self-approval critical.
- Có rollback với audit nếu new rule gây mass FP.
- DAST staging vẫn có owner, không bị bỏ vì “SAST xanh”.
- Developer feedback từ PR rõ ràng: **rule, evidence, owner, next action**.

## 16. Giai đoạn M4 — SAST đa tầng kết hợp DAST có xác thực

Một pipeline trưởng thành không chỉ thêm ZAP ở cuối. Nó phải **liên kết source, artifact, deployment và runtime evidence theo cùng risk path**, có các điều kiện kiểm độc lập.

### 16.1. Phân tầng PR, main, scheduled và release

| Thời điểm | Phép kiểm | Mục đích | Nếu thiếu coverage |
|---|---|---|---|
| **PR** | Semgrep reviewed rules, tests, CodeQL theo policy | Feedback sớm cho thay đổi | `REVIEW_REQUIRED` hoặc `INCONCLUSIVE_COVERAGE` |
| **Main** | Full relevant SAST, CodeQL deep, fixture regression | Tìm cross-file và legacy weaknesses | Issue owner + scan freshness |
| **Scheduled** | Full-codebase, model drift, authenticated ZAP | Tìm paths không liên quan PR | Monitor retry/escalation |
| **Pre-release** | Artifact-linked SAST + critical API/DAST checks | Chặn lỗi đã xác nhận trước phát hành | Hold/approved exception |
| **Post-deploy** | Safe HTTP smoke, headers, identity và drift | Kiểm ingress/config deployment thật | Response/incident policy |

Không bật destructive active DAST chỉ vì có release job. Với API có side effects, cần isolated synthetic namespace, giới hạn rate, cleanup, approval và rollback. Nếu chưa đủ điều kiện, dùng **targeted non-destructive assertions** và ghi limitations.

### 16.2. Luồng evidence end-to-end

```mermaid
flowchart LR
    A["PR source SHA"] --> B["Semgrep / CodeQL"]
    A --> C["Build test artifact"]
    C --> D["Staging deployment\nimage digest + config"]
    D --> E["Authenticated API tests\nZAP proxy evidence"]
    B --> F["Normalize findings"]
    E --> F
    F --> G["Execution + coverage + risk gate"]
    G --> H{"Release?"}
    H -->|"PASS"| I["Deploy with monitoring"]
    H -->|"FAIL / unknown"| J["Fix, review or hold"]
```

Nếu ZAP quét deployment digest khác build mà SAST vừa phân tích, hai reports **không phải một end-to-end verification**. Yêu cầu rerun đúng version, hoặc ghi `INVALID_PROVENANCE`.

### 16.3. Khắc phục phải có bằng chứng, không chỉ alert biến mất

Với SQL injection:

- **Trước sửa:** `@RequestParam q` ảnh hưởng SQL string tại `JdbcTemplate.query`; code review xác minh source→sink.
- **Patch:** Dùng JDBC prepared/bound values, không blacklist dấu nháy.
- **Regression tests:** Input đặc biệt được xử lý như data; normal query vẫn đúng.
- **SAST sau sửa:** Đúng new source SHA, required files/rules active, known-unsafe fixture vẫn detect.
- **DAST sau sửa:** Đúng deployed build, identity, method, data fixture; response không phá authorization/SQL semantics.
- **Verdict:** `FIX_VERIFIED` chỉ trong phạm vi được kiểm, khi các controls bắt buộc đạt.

Zero findings do rule bị xóa, database CodeQL cũ hoặc ZAP chưa đăng nhập **không phải fix verification**.

### 16.4. Business-policy tests bổ sung ZAP

Với BOLA, generic ZAP không biết quan hệ owner. Một API test tự viết mới là oracle:

```text
An   (VIEWER, tenant Alpha) owns docA
Binh (VIEWER, tenant Alpha) owns docB
Chi  (VIEWER, tenant Beta)  owns docC

An -> docA : ALLOW (positive control)
Binh -> docB : ALLOW
An -> docB : DENY (horizontal authz)
An -> docC : DENY (cross-tenant)
An -> shared docB: ALLOW READ only if grant exists
```

Nếu An không xem được chính docA do token hết hạn, việc An bị deny với docB **không chứng minh** owner check. Gate phải kiểm positive controls trước negative assertions.

### 16.5. Exit criteria M4

- Artifact digest/source SHA và DAST target linkage hợp lệ.
- Authenticated API routes/roles/tenants được kiểm với dữ liệu giả.
- Semgrep/CodeQL required rules/models có positive/negative fixtures.
- Critical fixes được xác nhận bằng comparable source and runtime evidence.
- Scanner errors/target outages không thể thành PASS.
- Full/deep scan freshness có SLA và escalation.
- Scan budgets và rollback/cleanup cho ZAP đã được diễn tập.

## 17. Giai đoạn M5 — Policy-as-code và cải tiến liên tục

M5 không phải “bật thêm 500 rules”. Đó là **năng lực thay tool/rule/model, tối ưu hiệu năng, duy trì coverage và bảo toàn quyết định rủi ro**.

### 17.1. Policy như sản phẩm có version

- Version control query packs, Semgrep rules, ZAP scan plans và thresholds.
- Reviewer/approver cho changes đến exclusions, source/sink/sanitizer models.
- Positive/negative fixtures chạy mỗi lần đổi engine/rule/model.
- Scanner container/binaries được pin và kiểm nguồn gốc.
- Monitoring full-scan freshness, auth/route coverage và error rate.
- Tách **bắt buộc về risk** khỏi **metric vận hành advisory**.
- Rollback khi mass false positives hoặc tool crash gây tắc CI.
- Exception approvals/expiries được audit, không chấp nhận waiver vĩnh viễn.
- SRE kiểm feature flags/config changes ngoài Git có thể tạo exposure mới.
- Developer feedback loop liên tục, không chỉ security reports hằng tháng.

### 17.2. Feedback loop

```mermaid
flowchart TD
    A["Confirmed finding or known FN"] --> B["Analyze root cause"]
    B --> C["Patch service"]
    B --> D["Tune rule/model"]
    C --> E["Positive and negative regression tests"]
    D --> E
    E --> F["Protected CI rollout"]
    F --> G["Metrics: TP, FP, fixture recall,\ncoverage, effort, freshness"]
    G --> H{"Detection quality stable?"}
    H -->|"Yes"| I["Expand to more services"]
    H -->|"No"| J["Roll back / investigate"]
    J --> B
```

### 17.3. “Ít alerts” chưa chắc tốt

Một rule tuning khiến 100 alerts giảm còn 20 có thể là cải thiện nếu **FP giảm, required TP/positive fixtures vẫn được detect** và coverage không đổi. Ngược lại, bỏ model custom sink có thể làm findings giảm nhưng known FNs tăng. Cần nhìn:

- Valid logical TP yield, severity và risk paths.
- False-positive review effort, not just counts.
- Known FN trên corpus đã gán ground truth, không đoán production recall.
- Required files/rules/queries/routes/identities và parse errors.
- Scanner job failures, p95 latency/runner cost.
- Time-to-adjudication, time-to-fix-verified, expired exceptions.
- Production escapes/verified incidents với interpretation thận trọng.

### 17.4. Đo tính bền vững

Một đội đạt M5 khi không cần “người hùng AppSec” đọc mọi alert một mình, nhưng **human review vẫn có chỗ** với ambiguous/high-risk findings. Có stable ownership, SOP, escalation, onboarding, developer security champions và metrics minh bạch. Cấu hình tự động không phải bằng chứng văn hóa secure engineering nếu teams vẫn thường xuyên bypass gates.

## 18. Roadmap 0–30–60–90 ngày theo điều kiện trưởng thành

Đây là **kịch bản giả lập** cho ba pilot services; thời gian có thể dài hơn hoặc ngắn hơn theo staffing/risk. **Exit criteria ưu tiên hơn ngày trên lịch.**

### 18.1. Ngày 0–14: M0, tạo điều kiện quét an toàn

| Công việc | Owner | Deliverable |
|---|---|---|
| Pilot assets + risk inventory | Engineering/AppSec | 3 services, owner, critical paths |
| Tool/rule profile | AppSec/Platform | Approved versions/modes |
| Source-to-image mapping | Dev/SRE | SHA, build/artifact digest |
| Synthetic test identities | QA/IdP | Two roles/tenant fixtures |
| Runner/artifact security | Platform | Least privilege, ACL and retention |
| Governance/exception policy | Security lead | SLA, approver, expiry |
| Rule fixtures | AppSec/Dev | Unsafe positive + safe negative |

Điểm ra: scope hợp lệ, biết artifact nào, owners đủ và có test oracles.

### 18.2. Ngày 15–30: M1, chạy shadow thực

| Công việc | Owner | Bằng chứng |
|---|---|---|
| Semgrep PR/main nonblocking findings | Platform | JSON + run completion |
| CodeQL Java extraction and queries | Platform/Dev | DB/query coverage and SARIF |
| ZAP safe passive traffic | QA/AppSec | Valid auth and route manifest |
| Normalized findings baseline | AppSec | Raw vs logical finding ledger |
| Scan/review metrics | Metrics/Platform | Coverage, failures, reviewer effort |
| First critical triage | AppSec/Service owners | Evidence + SLA |
| Known unsafe fixtures | AppSec | Detection and parser verification |

Điểm ra: không chấp nhận ZAP “0 alerts” khi chỉ thăm `/login`; không chấp nhận CodeQL 0 khi không thấy important Java classes.

### 18.3. Ngày 31–60: M2 rồi M3, advisory và narrow gates

| Công việc | Owner | Bằng chứng |
|---|---|---|
| Triage all blocking candidates | AppSec/Dev | TP/FP/UNKNOWN with evidence |
| Tune highest-cost FP rules | Rule owners | Safe negative + unsafe positive fixtures |
| Legacy debt with owner | Service owners | Due dates by risk |
| Risk exception governance | Risk owner | Approver, scope, expiry, controls |
| Advisory PR review annotations | Platform | Specific rule/evidence/action |
| Pilot narrow gate | Security + Engineering | Readiness review and rollback |
| Test scanner failure behavior | Platform | `SCAN_FAILED` never PASS |
| Developer appeal/playbook | Eng lead | Manual review and escalation tested |

Điểm ra: chỉ high-confidence required checks chặn lỗi mới; team không phải tắt scanner để làm việc.

### 18.4. Ngày 61–90: M3–M4, release evidence

| Công việc | Owner | Bằng chứng |
|---|---|---|
| Expand vetted blocking rules | AppSec/Platform | Protected branch required jobs |
| CodeQL deep/full scan triggers | Platform | Shared dependencies/rules changes covered |
| Authenticated DAST route coverage | QA | Routes/methods/roles/tenant matrix |
| Source+DAST fix verification | Dev/AppSec | Artifact-linked retests |
| Dashboard scan health & findings | Metrics/Platform | Coverage/freshness/unknowns |
| Config/feature flag change gates | SRE | Block unverified risky exposure |
| Risk owner audit | Governance | Waiver expiry and follow-ups |
| Pilot retrospective | All teams | Measured cost, false negatives and next cohort |

Điểm ra: declared critical risk paths covered, release checks đáng tin và khả năng rollback có thật.

### 18.5. Sau ngày 90: M5 và mở rộng có chọn lọc

Lấy cohort mới dựa trên business risk/readiness. Không áp nguyên xi Java CodeQL profiles cho Go/Python và không lặp staging credentials giữa teams. Với monorepo, shared auth library change cần reverse dependency triggers; với nhiều vùng/replicas cần effective config/deployment evidence. Mỗi cohort có baseline riêng và entry/exit gates, không phỏng đoán “đã mature” vì số jobs tăng.

### 18.6. Mẫu readiness scorecard

```yaml
adoptionReadiness:
  exampleOnly: true
  pilotServices: 3
  currentLevel: M2
  proposedLevel: M3
  checks:
    criticalFilesCovered: UNKNOWN
    mandatoryRulesEnabled: UNKNOWN
    criticalFixtureDetection: NOT_RUN
    reviewersAssigned: true
    riskExceptionsWorkflow: true
    codeqlDbRevisionVerified: NOT_VERIFIED
    dastIdentityControls: NOT_RUN
  decision: DO_NOT_PROMOTE_UNTIL_EVIDENCE
```

Các số `true` ở ví dụ chỉ tượng trưng cho process readiness, không chứng minh scanner/DAST đã chạy. **Không tự điền tất cả checks true để mở gate**.

## 19. Định nghĩa rõ các quyết định trước khi bật gate

Một hệ thống trưởng thành tách **execution**, **coverage**, **finding adjudication**, **remediation** và **release policy**. Nếu dùng duy nhất cột `PASS/FAIL`, dễ để scanner crash trở thành “0 vulnerabilities”.

### 19.1. Bảng quyết định có hành động cụ thể

| State | Ý nghĩa | CI action ở required stage |
|---|---|---|
| `SCAN_FAILED` | Job crash, timeout, malformed/incomplete report | Retry/diagnose; không PASS |
| `INVALID_PROVENANCE` | SHA, artifact, query/ruleset mismatch | Rerun đúng source/config |
| `INCONCLUSIVE_COVERAGE` | Required file/rule/path/route/identity missing | Hold hoặc manual escalation |
| `NOT_APPLICABLE` | Policy phân loại không áp dụng với bằng chứng | Ghi rule/owner/lý do; không tự coi scan PASS |
| `REVIEW_REQUIRED` | Blocking candidate chưa gán nhãn đủ | Reviewer triage, SLA/manual hold |
| `FAIL_SECURITY` | Confirmed blocking risk không có waiver | Fix rồi retest |
| `DETECTOR_REGRESSION` | Known vulnerable fixture không detect | Fix engine/rule/model |
| `FAIL_POLICY` | Exception hết hạn, scope policy sai | Risk governance |
| `PASS_WITH_APPROVED_EXCEPTIONS` | Risk còn nhưng waiver được duyệt/giới hạn | Monitor expiry & compensating controls |
| `PASS_WITH_DECLARED_SCOPE` | Execution + coverage + risk gates đạt | Proceed theo stage |

### 19.2. Fail-closed có nghĩa gì ở chế độ observe?

**M1:** Một scan fail thì báo “scanner failed” rõ, mở incident/ticket và đưa owner sửa, nhưng policy có thể chưa yêu cầu nó chặn mọi PR. Không hiển thị tình trạng security “green”; status tổng có thể `OBSERVATION_INCOMPLETE`.

**M3/M4:** Khi control là required, thiếu evidence phải **không qua gate** cho đến khi có kết quả hoặc approval/manual disposition theo chính sách. Không dùng `continue-on-error` rồi không kiểm outcome. **Optional informational** scan có thể không block, nhưng phải hiển thị skip/failure minh bạch.

### 19.3. Gate pseudocode có provenance và exception checks

```javascript
// Illustrative policy logic; NOT a Semgrep, CodeQL, or ZAP API.
function evaluateDevSecOpsGate(run, policy) {
  if (!run.sourceShaValid || !run.artifactDigestValid ||
      !run.rulesetProvenanceValid) {
    return "INVALID_PROVENANCE";
  }
  if (!run.requiredJobsComplete || !run.requiredReportsParsed) {
    return "SCAN_FAILED";
  }
  if (!run.requiredSourceParsed || !run.requiredRulesExecuted ||
      !run.requiredScenariosExecuted || !run.requiredAuthRoutesCovered) {
    return "INCONCLUSIVE_COVERAGE";
  }
  if (!run.knownUnsafeFixturesDetected) {
    return "DETECTOR_REGRESSION";
  }
  if (run.expiredExceptions > 0) {
    return "FAIL_POLICY";
  }
  if (run.confirmedBlockingFindings > 0) {
    if (policy.allowApprovedExceptions &&
        run.allBlockingFindingsHaveValidApprovedExceptions) {
      return "PASS_WITH_APPROVED_EXCEPTIONS";
    }
    return "FAIL_SECURITY";
  }
  if (run.unreviewedBlockingCandidates > 0) {
    return "REVIEW_REQUIRED";
  }
  return "PASS_WITH_DECLARED_SCOPE";
}
```

**Không dùng `run.*` do PR author tự điền**. Required controls được chọn từ protected policy và trusted scanner/CI/test reports; `NOT_APPLICABLE` cần một nhánh độc lập có lý do thay vì default true. Check `artifactDigestValid` cũng phải theo stage: ở SAST-only PR chưa tạo deployable artifact, policy chỉ yêu cầu source checkout provenance, không đòi một digest giả.

### 19.4. Bảo vệ việc thay policy

Các thay đổi sau cần security review và positive fixtures:

- Sửa file Semgrep ignore, rule severity/IDs hoặc `nosemgrep`.
- Đổi CodeQL query suite, source/sink/sanitizer models.
- Giảm ZAP route scope, chuyển active→passive khi policy trước yêu cầu active.
- Tắt authentication/tenants trong API test fixtures.
- Đổi baseline SHA để “không còn new issue”.
- Tắt required job trong CI/branch protection.
- Đổi `fail-on` thresholds hay exception expiry rules.
- Bỏ các checks production artifact/config provenance.

Một PR sửa policy không được tự chạy theo policy giảm quyền kiểm của chính nó mà không có trusted approval.

## 20. Một pipeline CI minh họa theo giai đoạn

### 20.1. M1 skeleton: tách build test với scanner observation

```yaml
name: sast-observe-pilot

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  java-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - name: Run tests
        run: mvn -B --no-transfer-progress test

  semgrep-observe:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Observe stage placeholder
        run: |
          # STUB: install and pin a reviewed Semgrep CLI in real workflow.
          # Run a real approved ruleset, save JSON and inspect errors/skips.
          # Findings advisory in M1; missing scanner = NOT_RUN, never PASS.
          echo "NOT_RUN: replace this stub before claiming SAST coverage"
```

**Rất quan trọng:** `semgrep-observe` ở trên **chỉ là skeleton và không thực sự quét**. Đừng dùng nó làm bằng chứng M1 đã có Semgrep, hay nâng lên blocking gate mà không thay stub. Production nên pin action dependencies bằng verified commit digests, không tin tag `@v4` vô điều kiện.

### 20.2. Ví dụ lệnh Semgrep thật khi môi trường đã sẵn

```bash
# Run only in an approved repository with pinned CLI and reviewed rules.
semgrep version

semgrep scan \
  --config security/semgrep-reviewed.yml \
  --json \
  --output evidence/semgrep-pr.json \
  src/main/java
```

Một launcher CI thực cần xác minh tool exit code, JSON parse, required files, parser errors, skipped targets, ruleset digest và source SHA. “No findings” chỉ có nghĩa trong một scan đã hoàn tất đúng scope. Khi chuyển M3, có thể dùng `--error` phù hợp rule mode/CLI và protected aggregator; kiểm exit-code semantics phiên bản thực, không coi mọi nonzero exit là finding (có thể là scanner error).

### 20.3. CodeQL: PR versus main

CodeQL có GitHub code-scanning integration hoặc CLI tùy license/platform. Với Java, phải đảm bảo build/extraction phù hợp Maven/Gradle, security queries thật chạy và CodeQL database thuộc **đúng commit**. Đặt main/release full/deep queries nếu PR fast scope hạn chế; shared auth libraries, framework/dependency upgrades và model pack changes cần special deep triggers.

### 20.4. ZAP stage không thể chỉ là Docker command

Một DAST job đúng cần:

1. Deploy isolated environment từ artifact **có provenance**.
2. Ready/healthcheck và route inventory.
3. Seed synthetic users/tenants/data.
4. Xác nhận `/api/me` positive control.
5. Cho ZAP thu traffic/scan theo approved plan.
6. Kiểm route/method/identity/side effects.
7. Parse report và lưu redacted evidence.
8. Phân biệt findings với `AUTH_NOT_VERIFIED`/`SCAN_FAILED`.
9. Cleanup accounts, namespace, tokens và session files.
10. Publish verifiable gate report gắn run/source SHA.

Nếu chỉ gọi `zap-baseline.py -t ...` trên homepage rồi lưu 0 alerts, **không có bằng chứng** protected API đã được kiểm; nhất là khi SPA/API không được crawler khám phá.

### 20.5. M3/M4 required-job architecture

```text
build-and-tests
    -> test-security-fixtures

semgrep-required
    -> validate-rules-input-and-report

codeql-java
    -> validate-db-query-pack-and-sarif

deploy-isolated-staging
    -> authenticated-api-assertions
    -> zap-observation
    -> validate-dast-route-coverage

security-policy-gate
    <- all required outcomes and provenance
    -> PASS / FAIL / INCONCLUSIVE / REVIEW_REQUIRED
```

Không auto bỏ `codeql-java` vì job “quá chậm”, rồi gắn `PASS` cho aggregator. Nếu policy cho phép PR fast mode, phải có main/release full scan **với SLA freshness/owner**, và không coi PR fast alone là full security assessment.

## 21. Metrics nào chứng minh đã sẵn sàng tăng tự động hóa?

Một adoption dashboard nên hiển thị cùng lúc **phạm vi, chất lượng detection, reviewer effort và kết quả remediation**.

### 21.1. Một bộ metrics đủ ngữ cảnh

| Dimension | Metric | Câu hỏi |
|---|---|---|
| Coverage | `required_file_coverage` | Critical source thực đã được parse chưa? |
| Coverage | `required_rule_coverage` | SQLi/XSS/auth rules có chạy không? |
| Coverage | `authenticated_operation_coverage` | ZAP/API tests tới protected routes không? |
| Detection | `PPV_reviewed` | TP/(TP+FP) trên unique cases đã review |
| Detection | `fixture_recall` | Detected/(all known vulnerable fixtures) |
| Detection | `known_FN_count` | Những weak paths đã xác minh bị bỏ sót |
| Triage | `UNKNOWN_age_p95` | Reviewer có bỏ cases khó không? |
| Triage | `reviewer_minutes_per_TP` | Chi phí finding có giá trị |
| Remediation | `fix_verified_rate` | Fix đã retest thực chưa? |
| Risk | `unexpired_approved_exceptions` | Accepted risk còn hiệu lực? |
| Operations | `scan_error_rate` | Công cụ ổn định không? |
| Operations | `CI_p95_duration` | Độ trễ feedback |
| Operations | `full_scan_freshness` | Deep scan gần nhất bao lâu? |
| Governance | `policy_change_review_rate` | Rules/ignores có review không? |

**Không dùng `accuracy=(TP+TN)/total` nếu không có known TN universe**. Với production SAST, thường không biết toàn bộ vulnerabilities chưa được tìm ra, nên không công bố global recall/FPR như thể đã biết ground truth.

### 21.2. Ví dụ tính theo sample

Một tuần giả:

```text
Unique findings:              100
Adjudicated TP:                28
Adjudicated FP:                22
UNKNOWN/INCONCLUSIVE:          50

PPV_reviewed = 28/(28+22) = 56%
Reviewed share = 50/100 = 50%
Unresolved share = 50/100 = 50%

Fixture unsafe cases:          20
Detected:                       18
Known missed:                    2
Fixture recall = 18/20 = 90%
```

Số này **không chứng minh** 56% trong toàn population là true issues nếu chỉ review High trước. “Fixture recall 90%” chỉ đúng với **20 known-vulnerable scenarios** được test, không phải 90% lỗ hổng toàn production. Ghi sampling frame/uncertainty và missing coverage.

### 21.3. Cost: CI runtime và sức người khác nhau

Ví dụ giả 40 findings đã review:

- 12 TP × 40 phút review = 480 phút.
- 28 FP × 18 phút review = 504 phút.
- Tổng reviewer effort = **984 phút = 16,4 giờ**.
- Với đơn giá giả `600.000 VND/giờ`, cost reviewer = **9.840.000 VND**.
- Cost của FP review riêng = 8,4 giờ × 600.000 = **5.040.000 VND**.
- Review cost per TP = `9.840.000/12 = 820.000 VND`.

Đây là phép tính **chỉ cho reviewer effort của cases đã adjudicate**, chưa có remediation, CI compute, staging/account setup, backlog hoặc business risk cost. Không hạ mục tiêu known FN detection chỉ để giảm tiền review.

### 21.4. Dashboard cần thể hiện thay đổi quy ước

Khi đổi dedup policy, từ alert-level sang logical finding-level, hoặc Semgrep ruleset/CodeQL queries nâng version, timeseries có **break in series**. Lưu `metricDefinitionVersion`/`rulepackDigest`, annotate charts và backfill khi có cơ sở. Không quảng cáo “FP giảm 70%” nếu thực tế disable 70% rules.

## 22. Ngưỡng readiness: minh họa, không phải tiêu chuẩn chung

Một tổ chức có thể tự chọn ngưỡng thí điểm theo risk appetite, regulatory obligations và năng lực team. Các ngưỡng dưới **chỉ là ví dụ để học**, không phải chuẩn OWASP/NIST bắt buộc.

| Điều kiện ở một pilot | Ngưỡng minh họa | Điều cần chứng minh |
|---|---|---|
| Critical files parsed | **100% required inventory** | Config/CodeQL/Semgrep logs |
| Required rules active | **100% required rule IDs** | Effective ruleset manifest |
| Known unsafe fixture detection | **100% mandatory fixtures** | Actual test results |
| Critical auth/route controls | **100% declared mandatory scenarios** | Request/response evidence |
| Scanner report completeness | **100% required runs** | Exit + parsed artifacts |
| New Critical triaged | Within policy SLA | Reviewer/owner and evidence |
| FP reviewer cost | Within team budget | Hands-on minutes, not elapsed queue |
| Unknown High backlog | Below policy age threshold | Aged records, no silent dismiss |
| CI p95 latency | Within dev experience SLO | Comparable workload/runner class |
| Expired waiver count | **0 allowed on blocking paths** | Governance check |
| Full/deep scan age | Within declared freshness SLO | Source version and scheduler |

**Không chuyển M3/M4 chỉ vì một con số PPV đẹp** nếu required files/route coverage thiếu. Tương tự, một pilot gặp một FP nghiêm trọng có thể cần rule tuning, chứ không nhất thiết tắt toàn bộ chương trình.

### 22.1. Đề phòng Goodhart’s law

Khi thưởng cho “ít false positives” mà không xem false negatives, nhóm có động cơ disable rules. Khi thưởng “PR latency thấp” mà không xem deep scan freshness, nhóm có thể bỏ kiểm cross-file. Khi thưởng “0 critical findings” mà không xem scanner errors, nhóm có thể tạo CI reports rỗng. **Mỗi speed/cost metric cần đối chiếu coverage và detection evidence.**

### 22.2. Mỗi readiness review phải có người phản biện

Một chuyển mức nên có ít nhất Platform, AppSec, Service owner và QA (nếu DAST). Nêu rủi ro còn lại, expected workload, rollback condition, incident process và ưu tiên thực hiện ngay. **Hạ scope đáng kể** sau khi đã blocking phải được xem là policy change có review, không là “tối ưu CI bình thường”.

## 23. Ngoại lệ bảo mật: đặt ở đúng trục trạng thái

**Suppression/dismissal** chỉ thay đổi cách hiển thị hoặc gate có xét một alert. **False positive** là claim bị chứng minh sai. **Risk acceptance** là một rủi ro thật được chấp nhận tạm thời. **Verified fix** là root cause đã sửa và được kiểm. Bốn khái niệm không thay thế nhau.

### 23.1. Mẫu exception chuẩn

```yaml
riskException:
  exampleOnly: true
  logicalFindingId: HIGH-LEGACY-SQLI-007
  decision: ACCEPT_TEMPORARILY
  reason: "Verified feature disabled in declared staging deployment"
  scope:
    service: orders-api
    environment: staging
    route: "/api/legacy/search"
    ruleFamily: sql-injection
  evidenceRef: restricted-evidence-abc
  residualRisk: "Enablement or alternate caller could expose code"
  compensatingControls:
    - block-legacy-feature-enable-until-fix
    - route-and-configuration-drift-alert
  owner: orders-risk-owner
  approver: authorized-security-reviewer
  validFrom: "2026-12-07T00:00:00Z"
  expiresAt: "2026-12-21T00:00:00Z"
  reviewTriggers:
    - source-or-artifact-changed
    - feature-reenabled
    - deployment-scope-expanded
  scannerLabel: TRUE_POSITIVE
  remediationState: RISK_ACCEPTED
```

Đây là **record giả lập**; ngày ISO chỉ làm ví dụ. Không dùng trong production hay tự suy một waiver có hiệu lực. Một exception phải gắn **specific path/asset/role/tenant**, không tắt cả rule family toàn công ty vì một finding khó.

### 23.2. Separation of duties

Với Critical/High, người viết code có thể đề nghị waiver, nhưng risk owner có thẩm quyền và security reviewer xác nhận evidence. **Không self-approve**. Có audit, expiry và trigger review khi actual exposure đổi. Nếu waiver hết hạn, gate dùng `FAIL_POLICY`/manual hold theo policy, không tự gia hạn.

### 23.3. Legacy baseline không thay exception

Một finding có trong T0 baseline **không đồng nghĩa** tất cả deployment đã chấp nhận rủi ro ấy. Baseline chỉ là định danh nợ cũ, có owner và SLA; việc release với confirmed critical có thể vẫn bị policy chặn ngay cả khi finding “existing”.

## 24. Bảo mật chính pipeline và kết quả quét

Scanner thường có quyền đọc source, dependency manifests, đôi khi build secrets và HTTP traffic. Nếu thiết kế lỏng, chính chương trình bảo mật tạo ra risk mới.

### 24.1. Những ranh giới tin cậy quan trọng

- **Untrusted PR code:** Build scripts, dependencies và tests có thể chạy lệnh ngoài dự kiến; không mount production credentials hoặc privileged Docker socket.
- **CI tokens:** Dùng least privileges và short-lived scoped credentials; không in vào logs.
- **Cache:** Dependency caches có thể reuse có kiểm; không cho fork PR write poisoning cache mà protected branch sẽ tin.
- **CodeQL/Semgrep artifacts:** Chứa source paths/traces có thể proprietary; storage ACL/TTL.
- **ZAP session/history:** Có thể chứa Authorization/cookies/PII; redact, restricted access và disposal.
- **Network:** DAST allowlist exact origins; không spider external redirects ngoài scope.
- **Tools and rules:** Pin approved binaries/containers, review downloaded rulepacks, xác minh update provenance.
- **SARIF ingestion:** Dữ liệu scanner có thể chứa snippets; validate schema và không thực thi content được report.
- **Manual overrides:** Audit actor, reason, expiry và scope.
- **Metrics:** Không xuất thông tin chi tiết lỗ hổng chưa sửa vào public dashboard.

### 24.2. Tách review runner và deployment credentials

Một workflow trên untrusted fork chỉ cần scan source có thể dùng runner với `contents: read`, không cần quyền deploy staging hoặc write vulnerabilities vào global dashboard. Authenticated DAST job nên chạy sau khi build trusted artifact trong private staging, với QA test credentials scoped, tách secrets khỏi untrusted PR context. Không tự chạy `pull_request_target` với code từ fork kèm privileged token mà chưa threat model.

### 24.3. Report retention thực tế

Lưu đủ evidence cho triage/forensics theo policy nhưng tránh tích lũy raw HTTP sessions vô hạn. Giữ structured findings, hashes, source revisions và links tới restricted artifacts. PII/secrets phải được xử lý theo data classification; người dùng dashboard không mặc nhiên được xem full traces.

## 25. Lựa chọn rollout theo quy mô và đặc trưng sản phẩm

Không có một pipeline mẫu phù hợp mọi đội. **Đường đi trưởng thành giống nhau về bằng chứng**, nhưng lịch, tools, owner và scope phải tương thích thực tế.

### 25.1. Nhóm nhỏ: một Spring Boot API, một owner

**Bối cảnh giả:** 5 developers, một API Java/Spring, Maven, staging có H2/DB synthetic, CI ổn định, chưa có AppSec toàn thời gian.

Roadmap ưu tiên:

1. Chọn 10–20 critical risk paths (SQLi, auth/owner checks, file access).
2. Bắt đầu Semgrep reviewed rules trong PR theo M1; app champion triage hằng tuần.
3. Chạy CodeQL scheduled/main trước, kiểm database extraction.
4. Thêm HTTP integration tests hai principals/one tenant, ZAP passive staging.
5. Chỉ gate new confirmed Critical/High và test regression quan trọng khi triage đã ổn.
6. Dùng security champion + external AppSec review cho high-risk cases, không cần dựng SOC phức tạp.
7. Làm dashboard tối giản: coverage, new findings, unknowns, time-to-review, fixture detection.
8. Mỗi tháng review rule noise và open risk debt.

**Bẫy:** Một người duy nhất vừa viết rule, vừa đánh FP, vừa approve risk waiver; thiếu separation of duties và khó bảo vệ quyết định.

### 25.2. Monorepo Java/TypeScript nhiều modules

**Bối cảnh giả:** 20 services chung auth-common, một SPA TS, nhiều Maven packages và shared CI.

Ưu tiên:

- Inventory reverse dependencies của shared security libraries.
- Đặt base/full SAST scan khi shared authorization, SQL helpers, scanner models thay đổi.
- Fast PR scan có thể tiết kiệm thời gian nhưng không coi changed-files-only là full taint coverage.
- CodeQL database/extraction per relevant build target, không reuse DB của SHA khác.
- Semgrep rule roots theo ngôn ngữ, nhưng critical entrypoints/sinks phải covered.
- ZAP/API tests theo service deployment/route inventory, tránh scan một ingress rồi suy đủ 20 services.
- Gộp duplicates theo logical root cause nhưng giữ source/tenant context.
- Tính p50/p95 và runner minutes cùng reviewer cost khi tăng parallelism.

**Bẫy:** Có 100% changed files được scan nhưng cross-file dataflow từ shared library tới sink ở service khác bị mất.

### 25.3. Nhiều teams và compliance

**Bối cảnh giả:** 15 product teams, regulated data, vùng triển khai khác nhau, phải có documented release controls.

Ưu tiên:

- Central policy baseline về required checks, evidence schema và exception governance.
- Teams tự tạo business authorization tests theo sản phẩm, không chờ một generic DAST scanner hiểu toàn bộ policy.
- Controlled rulepack/model updates với test corpus chung và owner mỗi rule family.
- Service onboarding checklist và maturity scorecard riêng.
- Protected branch/release gates, signed/traceable artifacts, source-to-deployment attestation.
- Security dashboards có drilldown nhưng dữ liệu nhạy cảm theo ACL.
- Monitoring configs/features ngoài Git và waiver expiry theo các environments.
- Review readiness định kỳ, không đánh tất cả teams bằng một độ phủ ảo.

**Bẫy:** Central mandate “Semgrep 0 High = PASS” khiến teams giấu legacy debt hoặc disable rules, trong khi ZAP chưa login và CodeQL extraction không đủ.

### 25.4. Hệ thống legacy thiếu test environment

**Bối cảnh giả:** Java 8/older framework, build không deterministic, staging phụ thuộc DB khách hàng, không có safe DAST target.

**Không nên:** Bật ZAP active scan vào production để tạo số đo, rồi đặt release gate từ kết quả đó. Thay vào đó:

1. Bắt đầu read-only source inventory và Semgrep rules có người review.
2. Xác định build/tool compatibility, ghi coverage gaps minh bạch.
3. Tạo synthetic fixture hoặc isolated test replica, tránh sao chép raw customer DB.
4. Ưu tiên manual review critical paths trong khi chuẩn hóa CI.
5. Xây minimal integration tests cho top risks; không đợi test suite hoàn hảo mới sửa confirmed vulnerabilities.
6. Khi có staging giả lập, mới đưa targeted ZAP/API checks.
7. Đặt project cải tiến build/extraction với owner/SLA.
8. Không gọi team “M4” chỉ vì có dashboard SAST; maturity phải dựa evidence.

### 25.5. Mobile client, API và third-party SaaS

Nếu client mobile hay external SaaS, SAST của code nội bộ không bao phủ server của bên thứ ba. DAST chỉ được quét target theo **scope hợp đồng/giấy phép**. Có thể dùng contract tests, API security requirements, SBOM/SCA và vendor assurance bổ sung, không tự quét SaaS không có quyền. Nếu feature phụ thuộc external auth/IdP, QA phải có sanctioned test tenants và credentials.

## 26. Runbook: khi tự động hóa thất bại hoặc tạo tác động phụ

### 26.1. Scanner mới khiến CI treo

**Triệu chứng:** CodeQL global queries chạy quá thời gian, PR queues tăng, mọi merge phải chờ.

**Đáp ứng có trách nhiệm:**

1. Xác định lỗi ở queue, build extraction, query runtime, RAM/IO hay report upload.
2. Đo p50/p95 với comparable workload và runner class.
3. Giữ required security risk controls; điều chỉnh resource allocation, split modules và caching dependencies/tools.
4. Chạy scheduled deep scan với SLA/owner nếu PR mode được policy cho phép.
5. Có manual hold/approved fallback nếu release required deep evidence chưa có.
6. Không tắt SQLi query suite hoặc reuse stale DB chỉ để giảm latency.
7. Lưu incident record và người phê duyệt thay gate policy.

### 26.2. Rule mới gây hàng trăm false positives

**Triệu chứng:** Sau update Semgrep rulepack, số High alerts tăng 10 lần trên code không đổi.

**Điều tra:** So old/new ruleset digests, matched source claims, engine versions, input scopes và reviewer samples. Chạy unsafe/safe fixtures; xác định rule family gây noise.

**Rollback hợp lệ:** Đưa **riêng rule update** về phiên bản trước đã kiểm, ghi change record, giữ coverage của critical mandatory rules, tạo issue rule-tuning. Không đặt blanket `ignore all high`. Với những phát hiện mới thật sự Critical, xử lý riêng trước rollback nếu policy yêu cầu.

### 26.3. ZAP vô tình tạo side effects trong staging

**Triệu chứng:** Staging DB phát sinh hàng loạt records, email giả không được sandbox, rate limits kích hoạt hoặc job gây load cao.

**Đáp ứng:**

1. Dừng ZAP job/scan policy ngay theo kill switch.
2. Giới hạn/khóa test credentials và route permissions.
3. Triage side effects, xác nhận không đụng production.
4. Làm sạch **đúng namespace/fixture IDs**, tránh xóa resources không liên quan.
5. Review automation scan plan, API definitions, exclusions, rate/concurrency limits.
6. Thêm dry-run/safe request corpus, rollback và approval trước khi bật lại.
7. Báo security finding evidence riêng với incident vận hành; không xóa audit.

### 26.4. ZAP báo 0 vì authentication thất bại

**Triệu chứng:** ZAP target `/api/me` trả `401` nhưng report vẫn ghi 0 alerts.

**Hành động:** Đánh `AUTH_NOT_VERIFIED`; sửa session/token injection, role, tenant data, redirects/CSRF và readiness; không báo `PASS`. Tạo positive control chạy trước các negative authz tests, lưu identity assertion redacted.

### 26.5. CodeQL không thấy Java classes sau dependency change

**Triệu chứng:** Database vẫn tạo được nhưng generated Spring handlers hoặc repositories không có.

**Hành động:** Kiểm source roots, build profiles, annotation processors, query suite và extraction logs. Mark `INCONCLUSIVE_COVERAGE`, sửa extractor và rerun. Không coi sự biến mất SQLi findings là remediation.

### 26.6. Baseline mismatch làm mọi issue trông “new”

**Triệu chứng:** Rename files, đổi PR base SHA hay rule IDs làm gate chặn hàng loạt findings cũ.

**Hành động:** Kiểm trusted merge-base, source revision, fingerprints/identity grouping và ruleset compatibility. Mark `BASELINE_INCOMPATIBLE`, dùng reviewer-controlled exception/manual hold trong khi restore comparable mapping. Không tự đổi base SHA tới một commit tùy ý làm hết issues.

### 26.7. Accepted-risk exception hết hạn

**Triệu chứng:** Một SQLi thật trước đó chỉ được chấp nhận vì feature flag disabled, nay config dashboard bật feature.

**Hành động:** Policy chặn enablement/release, notify risk owner, xác minh current exposure, sửa root cause và retest trước khi mở. Không auto renew waiver hoặc gọi false positive. Nếu đã exposed, theo incident process.

### 26.8. Tool outage dài ngày

Nếu scanner vendor/service không sẵn sàng, đừng giả mọi security gates đạt. Chọn rõ một trong các **governed fallback**: trusted local scanner version đã được duyệt, manual critical review có logs và risk signoff, hoặc hold release. Mọi fallback có expiry, impacted assets và owner, không có quyền bỏ qua policy vĩnh viễn.

## 27. Case study: từ 240 alerts đến gate có thể tin

### 27.1. Bối cảnh giả định

Ba services:

- `orders-api` Java/Spring có SQLi code path.
- `frontend-spa` TypeScript có DOM sink heuristic.
- `document-api` cần same-role owner/tenant authorization.
- Staging có H2/test DB synthetic, ZAP theo HTTP proxy.
- Developers từng bỏ qua báo cáo vì quá nhiều duplicates.

M1 shadow scan tuần đầu trả:

| Chỉ số | Giá trị giả | Ý nghĩa |
|---|---:|---|
| Raw observations | 240 | Có duplicate |
| Unique logical candidates | 90 | Triage population |
| Adjudicated TP | 25 | Đã chứng minh claim |
| Adjudicated FP | 30 | Claim sai |
| UNKNOWN/INCONCLUSIVE | 35 | Chưa review đủ |
| PPV among reviewed | 45.5% | `25/(25+30)` |
| Known unsafe fixtures | 12 | Corpus bounded |
| Detected unsafe fixtures | 10 | Fixture recall 83.3% |
| CodeQL critical Java files | 180/200 | Extraction gap |
| Authenticated ZAP routes | 8/10 | DAST gap |

**Kết luận:** Chưa thể nói “scanner readiness PASS”. Cần sửa 20 critical missing files, 2 ZAP routes và known FN trước khi mở full blocking gate. Việc có 25 TP giúp chọn rules có giá trị; 30 FP chỉ ra tuning cần làm. Cả ba số TP/FP/UNKNOWN bằng 90, không biến raw 240 thành 240 vulnerabilities.

### 27.2. Hành động M1→M2

- Review top High/Critical candidates, không auto đánh những 35 UNKNOWN thành FP.
- Phân nhóm FP theo Semgrep structural/CodeQL taint/ZAP passive.
- Chỉnh syntax/rule models, thêm negative fixtures mà giữ 12 positive scenarios.
- Sửa CodeQL build/extraction tới required Java methods.
- Sửa ZAP auth/session/route manifest, kiểm positive controls A→A/B→B.
- Tạo owner, risk priority, remediation due date và risk exceptions có duyệt.
- Review weekly triage effort và backlog age.
- Lưu scanner/source/target provenance.

### 27.3. Trial M3: gate một nhóm risk nhỏ

Nhóm chọn **SQLi to raw JDBC sink** đã có reliable source/sink tests và một authorization regression case. Gate chỉ blocking new confirmed/critical candidate theo policy, không tự disable old scanner results. Semgrep/CodeQL vẫn scan required source, fixture positive pass, JUnit/DAST controls pass trước khi merge high-risk changes. Những user-facing errors có message và owner thay vì chỉ dấu `red X`.

### 27.4. Kết quả sau một đợt tuning — giả định

Giả sử sau 4 tuần:

| Metric | Before | After | Có được gọi cải thiện không? |
|---|---:|---:|---|
| Raw observations | 240 | 150 | Cần kiểm duplicates/scope |
| PPV reviewed | 45.5% | 66% | Chỉ hợp lệ với comparable sample |
| Fixture unsafe detected | 10/12 | 12/12 | Có, nếu cùng corpus/tool claim |
| CodeQL required files | 180/200 | 200/200 | Có, nếu parser/extractor proof |
| Authenticated ZAP routes | 8/10 | 10/10 | Có, nếu positive controls |
| Reviewer time per TP | 75 min | 48 min | Có, nếu cùng case mix và boundary |
| Critical unresolved beyond SLA | 8 | 1 | Có ích nhưng vẫn còn 1 |
| Expired risk waivers | 0 | 0 | Governance đạt nhưng không nói hết risk |

Dữ liệu after **giả định**, không phải kết quả chạy. Số raw giảm chưa đủ để chứng minh detector tốt hơn. Đánh giá readiness dựa **tính toàn vẹn của coverage, fixture detection, ownership, gate behavior và risk acceptance**, không chỉ PPV tăng.

### 27.5. Tình huống phản biện trong case study

Một reviewer thấy SQLi High từ CodeQL, nhưng ZAP không phát hiện. Developer bảo “false positive”. Kiểm tra phát hiện ZAP chỉ gọi homepage không login. Verdict đúng là **CodeQL candidate cần source review, ZAP AUTH/ROUTE coverage gap**, không phải CodeQL FP. Khi QA xây synthetic authenticated test, có thể xác nhận runtime behavior hoặc ít nhất xác định relevant route không có trong staging; nếu deployment khác/feature flags, ghi reachability limitations.

## 28. Bài tập thực hành về roadmap và quyết định tự động hóa

### Bài 1 — Phân biệt maturity levels

Đội có Semgrep job nhưng output không lưu source SHA, không ai review và mặc định bỏ qua exit code. Đội đang ở M1 thực sự chưa? Chỉ ra điều kiện còn thiếu.

### Bài 2 — Chọn pilot

Bạn có ba dự án: docs-only repo, API thanh toán không có staging, Spring API có H2 synthetic và owner tích cực. Đề xuất thứ tự pilot và các risk controls không được trì hoãn.

### Bài 3 — Alert count vs vulnerability count

Semgrep 50, CodeQL 30, ZAP 20 observations; dedup thành 12 root causes. Báo những con số nào trong dashboard, phân biệt report volume với logical findings.

### Bài 4 — SAST/DAST disagreement

CodeQL source→sink path cho SQLi nhưng ZAP 0 alerts và API chưa login. Viết ba câu kết luận không dismiss SAST/không phóng đại DAST.

### Bài 5 — Rule structural FP

Semgrep match `String sql = "SELECT..." + "WHERE..."` nhưng query bind values. Xác định rule claim, tạo safe negative fixture và tránh tắt toàn SQLi ruleset.

### Bài 6 — Cross-file FN

PR chỉ sửa controller, SQL sink nằm ở service file không đổi. Vì sao changed-files-only có thể miss, và khi nào trigger full/deep scan?

### Bài 7 — CodeQL extraction

Database thiếu generated Spring endpoint classes nhưng report có zero alerts. Chọn `INCONCLUSIVE_COVERAGE` và bằng chứng nào cần sửa.

### Bài 8 — ZAP auth positive controls

ZAP nhìn thấy `401` ở mọi protected API. Vì sao không tính negative BOLA tests là PASS? Thiết kế positive controls cho hai same-role users.

### Bài 9 — Legacy baseline

Có 100 High findings cũ, trong đó 5 Critical confirmed reachable. Có thể miễn toàn bộ vì “baseline”? Viết SLA/owner/exception choices.

### Bài 10 — New Code semantics

So input-scoped changed files, result-scoped new findings và actual incremental computation. Hệ quả của từng cách với taint/cross-file.

### Bài 11 — Quality gate decision

Scanner timeout nhưng output parser tạo `results: []`. Chọn `SCAN_FAILED`, không PASS; đề xuất trusted completion check.

### Bài 12 — Detector regression

Sau update rulepack, unsafe SQLi positive fixture không detect. Dù FP giảm 80%, readiness M3 có đạt không?

### Bài 13 — PPV đúng mẫu số

Có 20 TP, 10 FP trong reviewed findings và 30 UNKNOWN. Tính PPV reviewed = `20/30≈66.7%`, reviewed share = `30/60=50%`. Vì sao không suy 66.7% của mọi findings?

### Bài 14 — FPR nhầm lẫn

Một dashboard dùng `FP/(TP+FP)` nhưng gọi “FPR”. Nêu công thức FPR trên safe corpus, giải thích TN universe cần có.

### Bài 15 — Cost-to-review

12 TP × 40 phút, 28 FP × 18 phút, rate 600.000 VND/h. Tính 16.4 giờ, 9.840.000 VND tổng reviewer cost và 5.040.000 VND effort FP.

### Bài 16 — Exception đúng governance

Risk owner muốn hoãn SQLi 14 ngày khi feature flag đã tắt. Thiết kế evidence, approval, expiry, scope và block-on-enable.

### Bài 17 — Active DAST side effects

Staging có endpoint gửi SMS thật. Có nên chạy ZAP active toàn API không? Đề xuất isolate/mock, excluded methods, approval và rollback.

### Bài 18 — Runtime artifact mismatch

SAST kiểm SHA A nhưng ZAP test image của SHA B. Khi nào có thể gọi end-to-end FIX_VERIFIED?

### Bài 19 — CI failure mode

`continue-on-error: true` giúp PR xanh dù Semgrep không cài được. Thiết kế cách observe mode phân biệt scanner execution failure với finding advisory.

### Bài 20 — Review readiness

Tool coverage 100% nhưng không có reviewer/exception owner. Có nên nâng M2→M3 không? Đề xuất người chịu trách nhiệm và escalation.

### Bài 21 — PR trust boundary

Fork PR chạy Docker build scripts có thể độc hại; workflow dùng token write và production registry secret. Đề xuất least-privileged workflow architecture.

### Bài 22 — Metrics gaming

Team giảm High alerts từ 60 còn 4 bằng cách tắt 90% rules. Liệt kê metrics bắt buộc đi kèm trước khi gọi cải thiện.

### Bài 23 — Baseline mismatch

Một file rename và đổi query pack khiến 100 old alerts trông mới. Cần xử lý finding identity, trusted merge-base và comparability thế nào?

### Bài 24 — Governance changed outside Git

SRE bật feature trên config dashboard mà không có PR. M3 PR gate có đủ không? Đề xuất admission/change controls và monitoring.

### Bài 25 — DAST coverage matrix

Bạn có 10 protected API operations nhưng ZAP chỉ visit 7, session của user B hết hạn. Chọn status và steps để đạt M4 readiness.

### Bài 26 — Maturity cho legacy service

Java older framework không compile trong scanner runner, staging có dữ liệu khách hàng. Xây lộ trình M0→M2 an toàn trước khi DAST.

### Bài 27 — Compare two rule versions

R1 detects 23/25 unsafe fixtures, FP 12/40 safe; R2 detects 24/25 unsafe, FP 5/40 safe. Tính fixture recall, FPR, PPV trong cùng corpus và nêu limitation production.

### Bài 28 — Release exception expiry

Waiver hết hạn nhưng branch gate vẫn PASS do parser bỏ qua ngày. Thiết kế tests cho expiry UTC/time-zone, approver và manual hold.

### Bài 29 — 90-day roadmap

Chọn một service tưởng tượng. Viết deliverable mỗi mốc 0–14, 15–30, 31–60, 61–90, kèm exit criteria và điều kiện quay về mức thấp hơn.

### Bài 30 — Báo cáo go/no-go

Viết một bản readiness memo tối đa 12 câu chứa: scan mode, exact SHA, critical coverage, known FNs, FP backlog, reviewer cost, DAST identity/routes, risk exceptions, gate behavior, owner và đề xuất **GO/HOLD/INCONCLUSIVE**. Không điền kết quả giả thành actual.

## 29. Checklist bàn giao: tăng tự động hóa mà không mất khả năng phát hiện

### 29.1. Trước khi bật scanner

- [ ] Đã xác định owner cho từng repository/service và risk authority.
- [ ] Đã kiểm languages, frameworks, build/extraction profiles và generated code.
- [ ] Đã xác định high-value source→sink risk paths.
- [ ] Đã inventory HTTP routes, API methods, roles, tenants và non-HTTP entrypoints.
- [ ] Đã chọn environment DAST có quyền, synthetic fixtures và safe reset.
- [ ] DAST allowlist/rate/side-effect budget được phê duyệt.
- [ ] Không có production/customer credentials trong untrusted PR workflows.
- [ ] Scanner tool binaries/rulesets đã được review/pin.
- [ ] Có nơi lưu report restricted và dữ liệu retention policy.
- [ ] Có source SHA/build digest mapping để đối chiếu SAST–DAST.
- [ ] Có negative/positive controls cho ít nhất các risk paths ưu tiên.
- [ ] Có đường liên lạc AppSec/Dev/QA/Platform và incident escalation.

### 29.2. M1 — shadow observation chất lượng

- [ ] Semgrep scan thực đã chạy trên đúng source roots.
- [ ] Semgrep effective rules/engine/mode/version được ghi.
- [ ] Parser warnings/skips/ignored files không bị ẩn.
- [ ] CodeQL database thuộc đúng commit và build settings.
- [ ] Critical Java classes/methods được trích xuất.
- [ ] CodeQL query suite/model pack đã load và execute theo policy.
- [ ] SARIF/JSON results được parse đầy đủ, không dùng output stale.
- [ ] ZAP đã thấy đúng app build và known API routes.
- [ ] ZAP user session/identity positive control PASS hoặc ghi gap.
- [ ] ZAP passive/active distinction được ghi rõ.
- [ ] Không dùng “0 alerts” để gọi “ứng dụng an toàn”.
- [ ] Có ledger raw observations → logical findings.
- [ ] Duplicate không tự được gán FP.
- [ ] Có scanner error state độc lập với finding count.
- [ ] Kết quả expected trong lab không bị copy thành actual.
- [ ] Coverage gaps được đưa vào dashboard với owner và SLA.

### 29.3. M2 — triage và điều phối

- [ ] Mỗi logical finding có owner/trạng thái/next action.
- [ ] Rule claim rõ trước khi quyết định TP/FP.
- [ ] CodeQL paths được kiểm nếu thực có trong SARIF.
- [ ] SAST code weakness và DAST runtime proof không bị gộp thành một mệnh đề.
- [ ] FP có reason/evidence và reviewers phù hợp.
- [ ] UNKNOWN/INCONCLUSIVE không tự biến thành False Positive.
- [ ] Critical unreviewed findings có time-to-first-review SLA.
- [ ] Known FN được ghi từ fixtures/manual evidence độc lập.
- [ ] Không gọi zero known FNs với zero tests là recall 100%.
- [ ] Review sample theo rule/severity để giảm selection bias.
- [ ] Legacy backlog có risk class, owner và due date.
- [ ] Risk acceptance khác suppression/fix/FP.
- [ ] Accepted-risk exceptions có approver, expiry và scope cụ thể.
- [ ] Triage playbook bao gồm CodeQL extraction, Semgrep FP và ZAP auth gap.
- [ ] Metrics reviewer effort tách queue latency và runner cost.

### 29.4. M3 — narrow blocking gate

- [ ] Chỉ chọn vetted blocking rules và severity/risk policy rõ.
- [ ] Required rules/models có unsafe positive fixtures và safe negatives.
- [ ] Changed-files-only không được quảng cáo là full taint coverage.
- [ ] Deep/full scan trigger cho shared auth/dependency/build changes.
- [ ] New finding matching dùng compatible baseline và logic root cause.
- [ ] Tool/ruleset/source SHA có provenance tin cậy.
- [ ] Scanner error, parse failure và report corruption không thành PASS.
- [ ] Branch protection thực yêu cầu mandatory jobs và không cho skip.
- [ ] Có reviewer/manual hold cho disputed blocking candidates.
- [ ] Exception được duyệt bởi người có thẩm quyền, không self-approve.
- [ ] Có rollback plan nếu rule pack gây mass FP.
- [ ] Developer feedback nêu exact rule/evidence/owner/remediation link.
- [ ] Tắt security check là policy change có audit và review.
- [ ] Không disable whole CWE/rule family chỉ vì vài FP.
- [ ] Critical risk vẫn được escalate khi pipeline đang advisory.

### 29.5. M4 — DAST/CI/CD release evidence

- [ ] Test artifact/image digest khớp source SHA được SAST kiểm.
- [ ] Staging deployment dùng config/flag state được ghi.
- [ ] ZAP đã gửi required requests, không chỉ spider landing page.
- [ ] Authentication positive controls bảo đảm identity hợp lệ.
- [ ] BOLA tests có same-role cross-owner/tenant negative controls.
- [ ] API HTTP 200 có response semantics đúng; GraphQL `errors` không bị bỏ qua.
- [ ] Không chạy active scan lên production hoặc endpoints có side effects trái policy.
- [ ] DAST timeout/target inaccessible/auth error không thành security PASS.
- [ ] SQLi patch dùng prepared/bound values, regression tests và comparable rescans.
- [ ] Zero Semgrep/CodeQL findings không vì required files/rules bị ignore.
- [ ] Known vulnerable fixture vẫn detect sau patch/rule update.
- [ ] Production/staging config drift và canary exposure được kiểm trong phạm vi.
- [ ] Fix-verified trạng thái chỉ khi có code + test + runtime evidence cần thiết.
- [ ] Có runbook để hold release khi required evidence thiếu.
- [ ] ZAP sessions, credentials và synthetic namespaces được cleanup.

### 29.6. M5 — vận hành và phản hồi

- [ ] Theo dõi PPV reviewed với numerator/denominator và sampling scheme.
- [ ] Known FN/fixture recall có corpus version và capability scope.
- [ ] FPR chỉ được dùng khi có TN ground truth, không gọi FP share là FPR.
- [ ] Required file/rule/route coverage được đo và chống giảm âm thầm.
- [ ] Có scanner error rate, full-scan freshness và job p95 duration.
- [ ] Reviewer hands-on minutes và cost per verified TP có cost boundary rõ.
- [ ] Risk exception expiry/config change triggers được tự động kiểm.
- [ ] Rulepack/QL model/ZAP add-on changes có change control và test fixtures.
- [ ] Dashboard có thể drilldown findings mà không lộ secrets/PII.
- [ ] Có retro trên verified production escapes/false-negative cases.
- [ ] Có kế hoạch capacity cho AppSec reviewer và QA test identities.
- [ ] SRE/platform có thể rollback một rule update mà không vô hiệu toàn bộ required gates.
- [ ] Mỗi service mới có readiness checklist và owner.
- [ ] Không quảng cáo “secure by default” chỉ vì CI đã có nhiều security jobs.
- [ ] Coverage, quality, review cost và developer latency luôn được nhìn cùng nhau.

## 30. Thang tự đánh giá độ sẵn sàng và mẫu quyết định

### 30.1. Chấm điểm readiness 100 điểm

| Nhóm | Tối đa | Chứng cứ cần |
|---|---:|---|
| Asset ownership/critical paths | 10 | Inventory, owners, risk ranking |
| Safe environments/credentials | 10 | DAST scope, test account and data controls |
| SAST execution/provenance | 15 | Semgrep/CodeQL versions, SHA, source coverage |
| Detection fixtures/model quality | 10 | Unsafe/safe expected-vs-actual tests |
| DAST/auth/API route coverage | 10 | Positive controls, HTTP/role/tenant matrix |
| Finding triage/legacy baseline | 10 | TP/FP/UNKNOWN, dedup, SLAs |
| Risk exceptions/governance | 10 | Owner/approver/expiry/rollback |
| CI policy/branch protection | 10 | Gate test, fail-closed execution |
| Metrics/effort/freshness | 10 | PPV denominator, known FN, p95, costs |
| Documentation/change management | 5 | Playbooks, review and training |
| **Tổng** | **100** | **Bằng chứng thật, không phải checkboxes tự khai** |

Điểm cao **không được bù** cho thiếu một required security control cốt lõi. Ví dụ 92/100 nhưng CodeQL critical files không được extract hoặc ZAP required auth controls không chạy thì không thể gọi readiness M4 PASS. Các cột “đạt” phải được xác minh bởi reviewer từ actual CI logs/evidence.

### 30.2. Các câu hỏi go/no-go

1. Scanner source target có cùng SHA với PR?
2. Tool versions/rulesets/query packs đã biết và approved chưa?
3. Các required sources/rules/queries có thực được phân tích?
4. Positive vulnerable fixtures vẫn detect?
5. Các FP blocking đã được review có lý do chưa?
6. Các UNKNOWN high-risk còn tồn đọng quá SLA không?
7. CodeQL DB/extractor có đủ Spring components?
8. DAST chạy trên deployed artifact chính xác hay build khác?
9. Session/user/tenant của DAST có positive control?
10. Required API operations có được visit/test?
11. Có critical confirmed risk chưa sửa hoặc waiver hết hạn?
12. Có accepted risk owner/approver/expiry/compensating controls?
13. Scanner job failure có bị coi PASS ở stage nào không?
14. Người bị chặn PR biết ai nhận review và cách phản hồi không?
15. Khi nâng tool/rules, có rollback và drift monitors?
16. Nếu bật feature flag ngoài Git, ai chặn exposure chưa được verify?
17. Tác động đến CI latency và human review có trong ngân sách không?
18. Evidence chứa token/PII được bảo vệ và dọn đúng policy?

### 30.3. Mẫu readiness/go-live memo

```yaml
devSecOpsPromotionDecision:
  exampleOnly: true
  service: orders-api
  sourceRevision: TO_FILL
  proposedMaturity: M3
  assessmentDate: TO_FILL
  required:
    semgrepExecution: NOT_RUN
    codeqlExecution: NOT_RUN
    criticalSourceCoverage: NOT_VERIFIED
    knownVulnerableFixtures: NOT_RUN
    falsePositiveTriage: NOT_VERIFIED
    unreviewedHighCases: UNKNOWN
    artifactProvenance: NOT_VERIFIED
    dastRequiredAtThisStage: TO_DEFINE_BY_POLICY
    branchProtectionGate: NOT_VERIFIED
    approvedExceptions: []
  human:
    appsecOwner: TO_ASSIGN
    platformOwner: TO_ASSIGN
    serviceOwner: TO_ASSIGN
    riskApprover: TO_ASSIGN
  measurement:
    reviewerMinutes: NOT_MEASURED
    ciP95Minutes: NOT_MEASURED
    fixtureRecall: NOT_ESTIMABLE
    ppvReviewed: NOT_ESTIMABLE
  decision: HOLD_UNTIL_EVIDENCE
  reason: "No completed scanner or coverage evidence in this example"
```

**Không sao chép record mẫu rồi thay `decision: GO` mà không có chứng cứ.** Metadata này chỉ giúp học viên tự ghi quyết định có thể kiểm toán; mỗi công cụ tạo output riêng, cần adapter và trusted reporting process.

### 30.4. Bốn điều kiện cho phép mở rộng thêm services

- **Tính đúng:** Controls/rules/fixtures đúng risk claims.
- **Tính đầy đủ có ranh giới:** Required files/routes/roles được kiểm và gaps nêu rõ.
- **Tính xử lý được:** Có owners/SLA, trật tự ưu tiên và exception governance.
- **Tính bền vững:** Runtime/reviewer cost trong sức chịu tải, có rollback và metrics.

Nếu một yếu tố giảm mạnh khi mở rộng, nên giảm **tốc độ mở rộng** và sửa chất lượng, không tự giảm security detection coverage để đạt KPI số lượng services onboard.

## 31. Kết luận: từ có thể quan sát đến tự động hóa có thể tin

**Lộ trình áp dụng DevSecOps SAST/DAST không bắt đầu từ nút “Block merge on any High”.** Nó bắt đầu từ việc **biết scanner đã làm gì**, phân biệt source-code weakness với runtime exposure, giữ record cho missing coverage, và có người xác minh kết quả. Từ nền tảng ấy, tổ chức mới có thể tăng mức tự động hóa một cách đáng tin:

```text
M0  INVENTORY + SAFE TEST ENVIRONMENT
      ↓
M1  OBSERVE SCANS, SOURCE/ROUTE COVERAGE, BASELINE
      ↓
M2  TRIAGE, OWNERS, EVIDENCE, FP/FN QUALITY, SLAs
      ↓
M3  REVIEWED NEW-RISK GATES + FAIL-CLOSED REQUIRED CHECKS
      ↓
M4  DEEP SAST + AUTHENTICATED DAST + ARTIFACT-LINKED FIX VERIFICATION
      ↓
M5  METRICS, CHANGE CONTROL, AUDIT, DRIFT MONITORING, ROLLBACK
```

**Semgrep** phù hợp tạo feedback nhanh và thực hành rules, nhưng structural alert cần được hiểu theo claim. **CodeQL** giúp truy source→sink/dataflow nhưng phải có database/extraction/query provenance. **OWASP ZAP** quan sát HTTP behavior của ứng dụng chạy nhưng cần đúng target, route, identity và scan plan. **JUnit/API security assertions** giúp bổ sung business policies mà generic scanners không tự biết. Trong **CI/CD**, job chỉ có quyền chặn khi đã chứng minh execution, coverage và risk decision; report rỗng, thiếu credentials hoặc stale scan không phải security PASS.

Một đội mạnh không phải đội tuyên bố “0 vulnerabilities” mỗi ngày, mà là đội **biết những gì đã kiểm và chưa kiểm, phát hiện được những lỗi cần phát hiện, xử lý cảnh báo sai đúng cách, sửa root cause và giữ khả năng tự động hóa qua các lần nâng cấp**. Khi dữ liệu chưa đủ, trạng thái trung thực là **`REVIEW_REQUIRED`/`INCONCLUSIVE`**; khi đã đủ, tự động hóa mới có quyền nói **`PASS_WITH_DECLARED_SCOPE`**.

## Tài liệu tham khảo

- [OWASP DevSecOps Guideline](https://owasp.org/www-project-devsecops-guideline/) — các phép kiểm an toàn theo SDLC và delivery pipelines.
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — baseline controls và yêu cầu xác minh theo rủi ro.
- [OWASP Web Security Testing Guide (WSTG)](https://owasp.org/www-project-web-security-testing-guide/) — xác minh runtime, evidence, auth và DAST test scope.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — BOLA/BOPLA/BFLA và business-policy API tests.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — query binding và code-level remediation.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — quy trình secure development, discovery, response và governance.
- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI scanning, rules, taint, CI workflows và coverage caveats.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — cấu hình và test structural rules.
- [CodeQL Documentation](https://codeql.github.com/docs/) — database extraction, dataflow, queries, packs và tests.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — sources, sinks, propagation và barriers.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — tạo/analyze database, SARIF và query suite syntax.
- [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — code scanning analysis, alert workflows và SARIF.
- [GitHub Actions Security Hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — trust boundaries, tokens, untrusted code và workflow hardening.
- [GitHub Actions Dependency Caching Reference](https://docs.github.com/en/actions/reference/dependency-caching-reference) — dependency cache và permissions/cross-branch reuse.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — HTTP proxy, passive/active scans, contexts, API import và automation.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — scan plans/jobs, tests và reports.
- [SonarQube Server Documentation](https://docs.sonarsource.com/sonarqube-server/) — nếu tổ chức dùng thêm Quality Gate/New Code/Security Hotspots.
- [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — rule/result/location/fingerprint/flow reporting.
- [FIRST Common Vulnerability Scoring System](https://www.first.org/cvss/) — severity/risk context và scoring assumptions.


