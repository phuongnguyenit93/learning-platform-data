# Tạo định danh ổn định để theo dõi phát hiện qua nhiều lần quét

Một pipeline DevSecOps quét mã nguồn bằng **Semgrep** và **CodeQL**, sau đó quét ứng dụng đang chạy bằng **OWASP ZAP**. Ở lần quét thứ nhất, Semgrep báo một điểm nghi SQL injection tại `OrderService.java:86`. Sang lần quét thứ hai, nhóm thêm 30 dòng import và code dịch xuống dòng 116. Nếu hệ thống quản lý phát hiện dùng khóa `file:line`, nó có thể đánh dấu cảnh báo cũ là “đã sửa” và tạo một cảnh báo “mới”, dù **đường rủi ro vẫn giống hệt**. Một tình huống ngược lại cũng nguy hiểm: ZAP không báo lỗi trong lần quét sau vì mất phiên đăng nhập, nhưng dashboard tự đánh dấu phát hiện cũ là “fixed”.

Muốn theo dõi kết quả tin cậy, cần thiết kế **định danh ổn định** (*stable finding identity*) để nối những **lần quan sát khác nhau của cùng một vấn đề**, đồng thời không gộp nhầm hai đường có rủi ro riêng. Định danh này phải thích ứng với thay đổi dòng mã, rename file, cập nhật rule, môi trường quét và cách scanner định dạng kết quả; nó cũng phải thừa nhận những trường hợp **không thể xác định tương đương tự động**.

Bài thuộc chương **Đọc kết quả** của module **DEVSECOPS_SAST_DAST**. Người học sẽ xây tư duy phân biệt **alert instance, finding, risk path và root cause**; chuẩn hóa bằng chứng từ Semgrep/CodeQL/SARIF và ZAP; thiết kế fingerprint và khóa theo dõi; đối soát trạng thái qua nhiều lần quét; giữ lịch sử triage/false positive; và đưa cơ chế đó vào **CI/CD** với kiểm tra coverage, idempotency và khả năng audit.

> **Ranh giới an toàn:** Chỉ phân tích kết quả từ repository, môi trường ứng dụng và tài khoản kiểm thử được cấp quyền. Không gửi token, cookie, mật khẩu, PII hoặc request/response nhạy cảm nguyên văn vào khóa định danh, log hay dashboard. Tất cả tên miền, đường dẫn và mã băm rút gọn ở dưới đều là ví dụ minh họa, **không phải kết quả quét thật**.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Giải thích vì sao **scanner-native ID**, **rule ID**, **CWE**, **file:line** và **raw URL** không tự động là một định danh phát hiện ổn định.
2. Tách **danh tính của lần quét**, **bản ghi quan sát**, **phát hiện logic**, **đường khai thác/rủi ro** và **nguyên nhân gốc**.
3. Thiết kế các tầng khóa **asset → rule/weakness → source/sink hoặc endpoint/operation → risk path**.
4. Xây chuẩn hóa có phiên bản cho path, tên hàm, vị trí mã, URL template, HTTP method, parameter, tenant/role và nguồn scanner.
5. Đọc đúng các trường thông dụng của **Semgrep JSON**, **CodeQL SARIF** và **ZAP JSON**, không suy đoán một trường là bất biến qua mọi phiên bản.
6. Áp dụng quy trình **exact match → candidate matching → human review**, tránh lỗi dedup quá mức.
7. Theo dõi trạng thái **NEW, UNCHANGED, CHANGED, REOPENED, NOT_OBSERVED, FIXED** chỉ với bằng chứng phù hợp.
8. Bảo vệ nhận định “đã sửa” bằng **scan coverage, branch/build, authentication và scope verification**.
9. Ghi lịch sử triage, suppression, ownership và regression test mà không để thay đổi tool phá mất ngữ cảnh.
10. Đo chất lượng đối soát bằng các ca test và chỉ số trong CI/CD.

## 2. Năm thực thể không nên trộn làm một

Một vấn đề bảo mật có thể được báo nhiều lần vì nhiều công cụ, nhiều lần quét, hoặc nhiều đường source→sink dẫn tới cùng chỗ bị lỗi. Hãy phân biệt:

| Thực thể | Định nghĩa | Ví dụ |
|---|---|---|
| **Scan run** | Một lần chạy scanner với tool/version/config/commit/scope cụ thể | `semgrep-ci-427`, `zap-staging-427` |
| **Observation / alert instance** | Một bản ghi do scanner phát ra **trong một lần chạy** | Semgrep báo `OrderService.java:86` |
| **Logical finding** | Vấn đề được hệ thống theo dõi xuyên nhiều lần quét và có owner/trạng thái | `FIND-2841`: query trong service chưa dùng bind parameters |
| **Risk/exposure path** | Điều kiện/đường truyền dữ liệu hoặc hành vi tạo rủi ro cụ thể | User search parameter → SQL query sink |
| **Root cause / remediation group** | Lỗi thiết kế/mã/cấu hình có thể là nguyên nhân chung cho nhiều risk paths | Helper ghép chuỗi SQL được gọi từ nhiều API |

Một **logical finding** có thể có nhiều observation qua thời gian. Một **root cause** có thể liên kết nhiều finding cần xác minh theo từng risk path. Một finding cũng có thể được nhiều scanner mô tả với **nội dung cảnh báo khác nhau**.

### 2.1. Ví dụ hai cảnh báo không phải hai lỗ hổng mới

```text
Lần chạy R1:
  Semgrep rule = java.lang.security.audit.sql-injection
  path = src/main/java/example/OrderService.java
  line = 86
  risk path = query param → buildSql → JdbcTemplate.query

Lần chạy R2:
  Chỉ thêm import/comment ở đầu file
  path = src/main/java/example/OrderService.java
  line = 116
  risk path = query param → buildSql → JdbcTemplate.query

Nhận định:
  Hai observations, có thể cùng logical finding.
  Line change ≠ new vulnerability.
```

Ngược lại, nếu cùng dòng `JdbcTemplate.query` nhận dữ liệu từ **hai endpoint với điều kiện tin cậy khác nhau** mà cần **hai test/biện pháp sửa riêng**, không gộp tất cả vào một “đã xử lý” chỉ vì sink giống nhau.

### 2.2. Sơ đồ quan hệ

```mermaid
flowchart TD
    A["Scan R1: Semgrep"] --> O1["Observation O1"]
    B["Scan R2: Semgrep"] --> O2["Observation O2"]
    C["Scan R2: CodeQL"] --> O3["Observation O3"]
    O1 --> F["Logical Finding FIND-2841"]
    O2 --> F
    O3 -.->|"Evidence confirmed equivalence"| F
    F --> P1["Risk path P1: search input → SQL sink"]
    F --> RC["Root cause RC-77: unsafe SQL helper"]
    D["Another finding FIND-2874"] --> P2["Risk path P2: export input → SQL sink"]
    D --> RC
    E["Scan R3: ZAP"] --> O4["Observation O4"]
    O4 -.->|"Validated runtime linkage"| P1
```

Trong sơ đồ, liên kết ZAP với SAST là **tương quan được xác minh**, không phải tự động suy từ CWE. Kết quả DAST mô tả request/response runtime; SAST mô tả mã/luồng tĩnh, nên mức chắc chắn và đơn vị bằng chứng khác nhau.

## 3. Ba loại khóa: lần chạy, bản ghi và định danh lâu dài

### 3.1. `scanRunId`

Khóa cho **một lần quét**, chẳng hạn:

```text
scanRunId = ci-2026-12-07-build-427-semgrep
```

Cần gắn thêm metadata **tool/version, ruleset version, config hash, commit, branch, build artifact, scope, environment, authentication, thời gian, completion status**. Không lấy chỉ timestamp làm định danh duy nhất nếu cùng phút có hai jobs; dùng ID từ CI hoặc UUID.

### 3.2. `observationId`

Định danh một bản ghi trong run, ví dụ `sha256(run-id + scanner-result-index + raw-result-hash)`, hoặc UUID được hệ ingest sinh với khóa chống nhập trùng.

**Yêu cầu:** nhập lại cùng report sau retry không được tạo thêm nhiều observations tùy tiện. Có thể dùng tuple `(scanRunId, sourceReport, occurrenceIndex/nativeIdentity)` để idempotent nếu scanner có order ổn định, hoặc lấy content hash từ bản ghi chuẩn hóa trong run khi phù hợp. Không dùng index duy nhất nếu report reorder; không dùng raw hash duy nhất nếu output có timestamp thay đổi.

### 3.3. `findingId`

Định danh lâu dài của **vấn đề logic** trong tracker, ví dụ:

```text
findingId = FIND-2841
```

Nên được **cấp một lần và lưu bền vững** khi vấn đề được công nhận; không tái tính ID từ số dòng hoặc severity mỗi lần scan. `findingId` có thể là UUID/ULID hoặc khóa nội bộ, không chứa dữ liệu nhạy cảm.

### 3.4. `fingerprint` hoặc `candidateKey`

Khóa **tính được** từ thông tin ổn định đã chuẩn hóa để *gợi ý rằng observation mới thuộc finding cũ*.

```text
candidateKey = hash(
  fingerprintSchemaVersion,
  repository/application namespace,
  normalized rule/weakness class,
  stable code or endpoint anchor,
  risk-path discriminators
)
```

**Candidate fingerprint không nhất thiết bằng findingId.** Khóa có thể thay đổi do cải tiến thuật toán, refactor lớn hoặc tool đổi taxonomy. Khi đó giữ `findingId` cũ và lưu mapping/aliases thay vì đánh mất lịch sử.

### 3.5. Bốn nguyên tắc cần giữ đồng thời

1. **Stability:** thay đổi vô hại như số dòng dịch hoặc message đổi không sinh finding mới.
2. **Discrimination:** hai rủi ro độc lập không bị gộp vì cùng CWE/rule/sink.
3. **Auditability:** người review thấy được vì sao hệ thống match hai observations.
4. **Recoverability:** khi thuật toán đổi, có thể migrate key, sửa merge nhầm và khôi phục lineage.

Không có khóa nào hoàn hảo với mọi loại scanner/ứng dụng; cần thiết kế **mức tin cậy và quy trình review**.

## 4. Vì sao các khóa tưởng như đủ lại không ổn?

| Khóa dùng riêng lẻ | Vấn đề | Dùng hợp lý vào đâu |
|---|---|---|
| `ruleId` / `check_id` / ZAP `pluginId` | Một rule tìm nhiều instances khác nhau | Phân loại và candidate grouping |
| `CWE-89`, `CWE-79` | Một CWE có thể ứng với hàng trăm lỗi độc lập | Thống kê loại điểm yếu |
| `file:line` | Line dịch khi thêm comment/import; file rename | Hiển thị vị trí, secondary matching |
| `message` | Rule wording/locale/tool version thay đổi | Nội dung báo cáo, không làm primary key |
| `severity` / `risk` / `confidence` | Có thể thay theo policy/evidence | Prioritization, không phải identity |
| `source snippet hash` | Formatting hoặc refactor đổi; snippet giống nhau ở nhiều nơi | Một matching signal có trọng số |
| `scanner-native fingerprint` | Phụ thuộc tool/version/algorithm và trường đầu vào | Tín hiệu mạnh **trong cùng namespace** khi được xác minh |
| `raw request URL` | IDs, query values, tokens, host preview thay đổi | Evidence raw đã redact; không phải global key |
| `HTTP status` | Phụ thuộc auth, trạng thái app, error handling | Bằng chứng hành vi |
| `alert title` | Nhiều đường có cùng tên, dễ đổi phiên bản | Tên dễ đọc |
| `repository + CWE` | Gộp tất cả điểm yếu cùng lớp trong một repo | Nhóm dashboard, không dedup |
| `commit SHA` | Mỗi lần sửa code có commit mới | Định danh bản được scan, không phải finding |
| `timestamp` | Mỗi scan có thời gian khác nhau | Audit timeline |

**Nhiệm vụ thực chất không phải chọn một trường “ít đổi”, mà thiết kế một mô hình danh tính có bằng chứng và quy tắc ứng xử khi trường đó đổi.**

## 5. Mô hình dữ liệu có thể kiểm toán

Một bản ghi tracking tối thiểu nên tách metadata ổn định và metadata của lần quan sát.

### 5.1. Logical finding

```yaml
finding:
  findingId: FIND-2841
  namespace: my-company/document-service
  weaknessClass: sql-injection
  logicalRiskPath: search-user-input-to-order-query
  owner: team-orders
  state: OPEN
  firstSeenScanRun: semgrep-build-420
  lastConfirmedScanRun: semgrep-build-427
  fingerprintSchema: fpk-v3
  candidateKeys:
    - "fpk:v3:ILLUSTRATIVE_HASH_A"
  linkedRootCause: RC-77
  triage:
    verdict: CONFIRMED
    reason: "Source reaches a SQL construction sink without parameter binding"
    reviewedBy: security-reviewer
    reviewedAt: "2026-12-07"
```

Đây là **mẫu dữ liệu giả**. `FIND-2841` là stable ID lưu ở hệ thống tracking; `fpk:v3:...` là khóa phụ để gợi ý match. Việc lưu reviewer/timestamp phải tuân theo quy định dữ liệu nội bộ.

### 5.2. Observation

```yaml
observation:
  observationId: obs-9c27
  findingId: FIND-2841
  scanRunId: semgrep-build-427
  tool: Semgrep
  toolVersion: pinned-ci-version
  ruleId: java.lang.security.audit.sql-injection
  rawPath: src/main/java/example/OrderService.java
  rawStartLine: 116
  normalizedSymbol: example.OrderService.searchOrders
  normalizedSink: JdbcTemplate.query
  evidenceRef: redacted-artifacts/semgrep-427.json
  matching:
    method: matched-by-symbol-and-taint-path
    confidence: HIGH
    reviewed: true
```

**Không nhúng raw secrets vào evidenceRef hoặc key**. `evidenceRef` là con trỏ tới artifact được kiểm soát quyền, đã che dữ liệu nhạy cảm.

### 5.3. Scan run và scope

```yaml
scanRun:
  scanRunId: semgrep-build-427
  service: document-service
  repository: my-company/document-service
  commit: abc1234
  branch: main
  buildId: preview-427
  engine: Semgrep
  rulesetVersion: security-rules-v12
  scannerExitState: COMPLETED
  parseErrors: 0
  coverage:
    expectedSources: 340
    analyzedSources: 340
    excludedRelevantSources: 0
    verified: true
```

Một report không đủ metadata về **bản build và phạm vi** sẽ rất khó dùng để đóng finding. Nếu scan báo lỗi, bị timeout hoặc bỏ file chứa finding cũ, phải ghi sự thiếu vắng như **UNKNOWN/NOT_OBSERVED**, không tự chuyển sang FIXED.

## 6. Nhận dạng tài sản và namespace trước khi hash

Hai project khác nhau có thể cùng đường `src/app.js` và cùng rule `javascript.lang.security.audit.xss`. Nếu fingerprint chỉ dùng `ruleId + path`, cảnh báo ở hai repository bị gộp nhầm.

### 6.1. Tầng asset identity

| Asset dimension | Ví dụ | Vai trò |
|---|---|---|
| Organization / program | `my-company` | Tách dữ liệu nhóm quản lý |
| Repository stable key | `repo-6201` | Không phụ thuộc tên hiển thị đổi |
| Service/component key | `svc-document-api` | Tách các ứng dụng trong monorepo |
| Package/module | `backend/orders` | Phân vùng code khi cần |
| Deployed application key | `app-documents` | Tách runtime assets |
| Environment | `staging`, `production` | Tách evidence và scan permissions |
| Target origin | `https://staging.example.test` | DAST scoping và đường đi cụ thể |
| Branch/build | `main` / preview commit | Baseline comparison, **không** thường làm primary identity |

**Không đồng nhất repository path với service identity** nếu monorepo có nhiều service dùng cùng tên file. **Không dùng hostname preview ngẫu nhiên làm thành phần bắt buộc** của logical finding khi cùng ứng dụng được deploy nhiều lần; lưu origin ở scan evidence, liên kết về application key ổn định.

### 6.2. Asset migration phải có quy tắc

Nếu repository đổi tên hoặc chuyển từ `svc-orders-v1` sang `svc-orders-core`, không được suy tất cả findings biến mất rồi phát sinh mới. Cần mapping asset alias được phê duyệt:

```text
repo-old-alias → repo-6201
repo-new-name  → repo-6201

service-old-identifier → svc-orders
service-new-identifier → svc-orders
```

Chỉ ánh xạ khi đúng là **cùng tài sản logic**. Khi tách một monolith thành hai dịch vụ có trust boundary và triển khai khác nhau, có thể cần nhiều findings/paths, không gộp máy móc bằng alias.

## 7. Chuẩn hóa phát hiện SAST: theo vị trí mã và luồng

Một SAST finding thường có các thành phần:

```text
rule identity
source file / symbol / call site
source input (nếu là taint/dataflow finding)
sink operation
control/guard assumptions
relevant call/data-flow path
repository/module namespace
```

Không phải engine nào cũng cung cấp đầy đủ source/sink. **Pattern-based finding** có thể chỉ biết location và matched AST; **dataflow finding** có thể biết nhiều bước và vị trí luồng.

### 7.1. Anchors có độ bền khác nhau

| Tín hiệu | Độ bền kỳ vọng | Rủi ro |
|---|---|---|
| Stable repository/service ID | Cao khi quản trị mapping tốt | Tách/nhập service thực |
| Fully qualified class/function symbol | Tương đối cao | Rename/refactor/move method |
| Source–sink semantic path | Có ý nghĩa rủi ro cao | Phân tích không nhất quán giữa engine versions |
| File path tương đối repo | Trung bình | File move/rename |
| AST/callsite structural fingerprint | Trung bình–cao nếu được thiết kế kỹ | Code clone hoặc formatter/semantic refactor |
| Matched code snippet hash | Trung bình | Code gần giống/đổi whitespace |
| Line/column | Thấp | Mỗi lần thêm/xóa code |
| Message/severity | Rất thấp cho identity | Policy/rule version thay đổi |

**Không tồn tại thứ bậc cố định cho mọi ứng dụng.** Một function có 20 lời gọi cùng sink sẽ cần call-site discrimination; một code generator có hàng trăm đoạn giống hệt cần mapping về source template hoặc generated artifact identity.

### 7.2. Ví dụ sau khi thêm dòng

```java
// Build R1: OrderService.java, dòng 86
String sql = "SELECT * FROM orders WHERE name = '" + name + "'";
jdbcTemplate.query(sql, mapper);
```

Sau thêm import/comment, đoạn tương đương nằm ở dòng 116:

```java
// Build R2: OrderService.java, dòng 116
String sql = "SELECT * FROM orders WHERE name = '" + name + "'";
jdbcTemplate.query(sql, mapper);
```

Nếu `ruleId`, stable service, `OrderService.searchOrders`, source `name` và sink `JdbcTemplate.query` vẫn tương đương, **matching mạnh** hơn việc so `86 != 116`. Tuy nhiên đoạn trên là **mẫu mã cần sửa** (dùng SQL bind parameters theo ngữ cảnh), không phải code an toàn để áp dụng.

### 7.3. Moved code và renamed symbol

Nếu `OrderService.searchOrders` chuyển sang `OrderQueryService.search` nhưng vẫn nhận input và tạo cùng một query, fingerprint gắn quá chặt vào tên class sẽ đổi. Khi đó:

- So Git rename/move metadata nếu đã có trong pipeline hợp lệ.
- So AST/callsite structure và source/sink semantics.
- Xem lịch sử chỉnh sửa trong change set đã được cấp quyền.
- Xác nhận có **một** candidate tương đương, không phải nhiều bản sao.
- Duy trì `findingId` cũ và thêm fingerprint alias nếu review xác nhận.

**Không tự match** nếu source code được *copy* sang hai service và cả hai tiếp tục tồn tại; đó có thể là **hai risk paths** cần triage riêng.

## 8. Chuẩn hóa phát hiện DAST: endpoint, operation và điều kiện xác thực

DAST không có source line ổn định. Một ZAP alert thường liên quan đến:

- Đích ứng dụng/origin.
- URL/path và HTTP method.
- Tên tham số hoặc vị trí nhập liệu.
- Rule/plugin và CWE/loại weakness.
- Response evidence, attack/mutation (có thể thay theo lần quét).
- User/role/tenant/session và trạng thái app.
- Thời điểm, scanner policy và request đã được gửi thực tế.

### 8.1. Raw URL không phải khóa hợp lý

```text
https://staging.example.test/api/v1/orders/ord-a-101?view=full
https://preview-427.example.test/api/v1/orders/ord-a-102?view=full
```

Nếu hai URL đại diện cho **cùng service, route template và loại lỗi**, có thể thuộc cùng logical finding. Nhưng nếu bug chỉ xuất hiện với **một object/tenant đặc biệt**, không được xóa khác biệt đó khi chuẩn hóa.

Một DAST candidate anchor có thể là:

```text
applicationKey: app-orders
method: GET
routeTemplate: /api/v1/orders/{orderId}
parameterLocation: query
parameterName: view
weaknessClass: reflected-input-xss
identityScenario: viewer-alpha-to-own-order
```

**Dữ liệu quan trọng cho BOLA** thường là **quan hệ owner/tenant** chứ không phải concrete UUID. Vì thế ghi `callerTenant=Alpha, targetTenant=Beta` hoặc `callerOwner != objectOwner` ở risk path; không lưu ID người thật vào fingerprint.

### 8.2. URL template chỉ dùng khi đã xác minh route

Không thay mọi segment trông giống số/UUID bằng `{id}` một cách mù quáng:

```text
/api/v1/orders/1024   → /api/v1/orders/{orderId} (theo OpenAPI/router)
/api/v1/orders/2025   → có thể là cùng template

/api/v1/reports/2025  → "2025" có thể là giá trị năm literal
/api/v1/reports/latest→ route khác
/api/v1/admin/reset   → thao tác có rủi ro khác
```

Nguồn tốt để chuẩn hóa route là **OpenAPI/spec đang khớp build, router config hoặc API inventory được xác minh**, không phải một regex “bất kỳ số nào cũng thành ID”. GraphQL cần field/operation path chứ không chỉ `POST /graphql`.

### 8.3. HTTP method và param location là thành phần semantic

`GET /api/v1/orders/{id}` có thể chỉ đọc, trong khi `DELETE` trên cùng URL là hành động nhạy cảm và rủi ro khác. Tương tự `query.id`, `path.id` và `JSON body.customerId` có thể là các nguồn khác nhau. Đối với cross-site scripting, source query `q` và header `Referer` có thể tạo các đường kiểm riêng.

Không đưa **HTTP response status** hay payload tấn công ngẫu nhiên vào định danh chính; chúng là evidence, có thể đổi theo auth, proxy hoặc rule version.

### 8.4. DAST header findings cần quyết định mức granularity

Ví dụ `X-Content-Type-Options` thiếu trên 50 response:

- Nếu thiếu do **cấu hình header toàn site** cùng một lớp proxy, có thể có **một root cause**.
- Nếu API và static CDN có **hai điểm sửa độc lập**, không gộp thành một finding fixable duy nhất.
- Nếu chỉ thiếu ở **error pages** do reverse proxy sinh, cần asset/response-owner riêng.
- Vẫn giữ **từng URL/status evidence** để xác minh sau khi sửa.

Ngược lại, BOLA trên `/orders/{id}` và BOLA trên `/invoices/{id}` có thể cùng CWE nhưng **quyền đối tượng, entrypoint và remediation** riêng. Không dedup theo CWE chung.

## 9. Semgrep JSON: dùng trường nào, giới hạn nào?

Kết quả Semgrep JSON thường cung cấp những trường như `check_id`, `path`, `start`/`end` và `extra` (message/severity/metadata, đôi khi có fingerprint trong output/version tương ứng). **Cấu trúc và sự hiện diện của fingerprint tùy engine, option, phiên bản và định dạng report**. Luôn kiểm schema output thực đang ingest.

Ví dụ minh họa đã rút gọn:

```json
{
  "check_id": "java.lang.security.audit.sql-injection",
  "path": "src/main/java/example/OrderService.java",
  "start": {"line": 116, "col": 12},
  "end": {"line": 116, "col": 45},
  "extra": {
    "message": "Potential SQL injection",
    "severity": "ERROR",
    "fingerprint": "tool-generated-example-only"
  }
}
```

**Trường trong ví dụ không phải cam kết** rằng mọi bản Semgrep đều xuất `extra.fingerprint`. Nếu không có, hệ ingest có thể tự tạo candidate từ các trường được hỗ trợ, nhưng không nên giả mạo fingerprint của scanner.

### 9.1. Cách dùng thực tế

| Trường | Cách dùng | Không nên dùng |
|---|---|---|
| `check_id` | Rule identity và mapping taxonomy | Là toàn bộ finding identity |
| `path` | Location, repo-root normalization | Giữ absolute runner path trong key |
| `start/end` | Hiển thị đoạn mã, hỗ trợ diff | Primary stable key theo line |
| `extra.message` | Triage/report | Hash message để track xuyên rule version |
| `extra.severity` | Prioritize | Identity discriminator |
| `extra.fingerprint` khi tồn tại | Native signal, quan sát stability theo version | Giả định bất biến trên mọi version/refactor |
| `extra.metadata` | CWE/category/rule metadata nếu có | Giả định metadata luôn chuẩn và đủ |

### 9.2. Semgrep fingerprint có thể khác sau tool upgrade

Khi đổi Semgrep version/ruleset:

1. Ghi lại version ở `scanRun`.
2. Cho engine mới chạy trên **test fixtures không đổi**.
3. So những fingerprint native cũ/mới.
4. Nếu thuật toán hoặc rule IDs đổi, tạo **alias/crosswalk** có căn cứ.
5. Không tự đóng finding cũ vì native fingerprint đột nhiên biến mất.
6. Nếu tool đổi số lượng observations do rule logic tốt hơn, phải **triage lại granularity**.

Hệ theo dõi nên duy trì stable `findingId` độc lập với nội bộ Semgrep để không bị khóa vào một implementation.

## 10. CodeQL và SARIF: fingerprints là gợi ý, không phải bảo chứng

**SARIF 2.1.0** là định dạng trao đổi kết quả phân tích tĩnh, được nhiều công cụ và hệ thống code scanning sử dụng. Một result có thể có `ruleId`, `message`, `locations`, `codeFlows`/`relatedLocations`, `fingerprints`, `partialFingerprints` và metadata về rule/run.

Ví dụ SARIF rút gọn cho mục đích giảng giải:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [{"id": "java/sql-injection"}]
        }
      },
      "results": [
        {
          "ruleId": "java/sql-injection",
          "message": {"text": "Potential SQL injection"},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderService.java"
                },
                "region": {"startLine": 116}
              }
            }
          ],
          "partialFingerprints": {
            "example/primaryLocationHash": "illustrative-value"
          }
        }
      ]
    }
  ]
}
```

**Tên key `example/primaryLocationHash` trong mẫu là giả lập**; công cụ SARIF thực có thể xuất key khác, chẳng hạn một dạng `primaryLocationLineHash` hoặc fingerprint riêng. Hệ ingest phải đọc trường **đúng như tool cung cấp**, không tự gán nghĩa cho key giả.

### 10.1. Phân biệt `fingerprints` và `partialFingerprints`

- `fingerprints` có thể chứa giá trị do producer cung cấp để nhận diện kết quả.
- `partialFingerprints` là dữ liệu dấu vết một phần, hữu ích cho công cụ so khớp.
- Cả hai có thể **thiếu**, thay đổi theo tool/version, không mô tả toàn bộ business risk.
- Không được giả định một fingerprint luôn nối chính xác các kết quả khi code move, refactor hoặc rule thay đổi.
- Một `codeFlows` có thể cung cấp đường dataflow quan trọng để phân biệt hai instances ở cùng sink.
- `ruleId`/`result.locations` cần được đặt trong namespace của producer và repository.

### 10.2. `baselineState` trong SARIF

Một số SARIF result có thể sử dụng `baselineState` để mô tả trạng thái tương đối với baseline, ví dụ các giá trị như `new`, `unchanged` hoặc `updated` theo ngữ cảnh producer. **Đây là output/phán đoán tương quan của công cụ**, không thay cho chính sách của tracker về:

- Scan có bao phủ đúng code không?
- Baseline branch/build có tương đương không?
- Rule có bị disable/excluded không?
- Finding có thực sự được sửa và regression test đạt không?
- Có tình huống source/sink bị thay đổi làm tạo risk path mới không?

Nếu SARIF không có `baselineState`, hệ thống ingest không nên tự bịa giá trị. Nếu có, có thể **so sánh với bằng chứng nội bộ** thay vì chấp nhận không điều kiện.

### 10.3. SARIF location line hash không đủ cho mọi rủi ro

Đối với dataflow alert, một sink có thể được nhiều source/role chạm tới; nếu fingerprint chủ yếu phản ánh location, vẫn cần xem `codeFlows` và **ngữ cảnh risk path** trước khi gộp. Khi một rule rename hoặc bị chia thành hai rule mới, `ruleId` mapping cần được quản lý rõ.

## 11. OWASP ZAP: alert rule và request evidence không phải stable ID

Một ZAP alert có thể có các thông tin như `pluginId`, `alertRef`/`name`, `risk`, `confidence`, `url`, `method`, `param`, `attack`, `evidence`, `cweid` và danh sách `instances` tùy API/report/add-on/version.

Ví dụ **minh họa cấu trúc**:

```json
{
  "pluginId": "10020",
  "name": "Missing X-Content-Type-Options Header",
  "risk": "Low",
  "confidence": "Medium",
  "instances": [
    {
      "uri": "https://staging.example.test/api/v1/orders/ord-a-101",
      "method": "GET",
      "param": "",
      "evidence": ""
    }
  ]
}
```

**Không xem ví dụ này là output schema bất biến.** ZAP API và report formats có thể cấu trúc khác nhau; phải xác minh parser bằng một report thật của version được pin.

### 11.1. Tách rule, instance và asset

- `pluginId` là định danh loại kiểm tra của ZAP, **không phải findingId riêng của từng endpoint**.
- `name`, `risk`, `confidence` không phải khóa lâu dài.
- `uri` chứa host, path, ID cụ thể và query có thể biến thiên.
- `method`/`param` có giá trị phân biệt operation/đầu vào.
- `evidence`/`attack` có thể chứa nội dung phản hồi, đôi khi nhạy cảm; không đưa nguyên văn vào hash hay dashboard.
- Một alert có nhiều `instances` cần được quản lý theo **policy granularity**: instance riêng, logical finding theo route hoặc root-cause group.

### 11.2. ZAP alert 0 ở run sau chưa phải FIXED

Có thể do:

- ZAP chưa đăng nhập; API trả trang `/login`.
- URL nằm ngoài Context include hoặc bị exclude khỏi active scan.
- API route mới không được crawler/import nhận diện.
- Scanner rule bị disable hoặc thay policy.
- Host preview không trỏ tới đúng build.
- Endpoint trả `403` trước khi vào code được kiểm tra.
- Scan job timeout/lỗi hoặc report chưa hoàn tất.
- User/tenant/data fixture không tái hiện điều kiện đầu vào cũ.

Hệ thống phải biết các **coverage dimensions** trước khi gán trạng thái vắng mặt.

## 12. Chuẩn hóa đầu vào để tạo candidate fingerprint

### 12.1. Quy tắc chung

Một pipeline chuẩn hóa có thể có các bước:

1. **Namespace**: xác định organization, repo/service/app và tool/rule namespace.
2. **Extract**: parse report theo schema/version, lấy những trường có ý nghĩa.
3. **Classify**: xác định SAST, DAST, secret scan, dependency/asset finding nếu liên quan.
4. **Normalize**: path, symbol, route, method, parameter/weakness và risk context.
5. **Canonicalize**: serialize theo thứ tự khóa cố định, kiểu dữ liệu nhất quán.
6. **Hash**: tạo fingerprint có version và namespace.
7. **Match**: so fingerprint, native ID và tín hiệu khác với findings hiện có.
8. **Review & link**: xác nhận tương đương nếu confidence chưa đủ.
9. **Persist**: lưu findingId, observation, aliases, evidence và audit log.
10. **Reconcile**: cập nhật trạng thái chỉ sau khi scan coverage được xác minh.

Không dùng một bộ chuẩn hóa chung cưỡng ép cho mọi loại vấn đề. **SAST dataflow** khác **DAST HTTP header** hoặc **BOLA business authorization**.

### 12.2. Chuẩn hóa repo paths

Ví dụ runner Windows và Linux:

```text
D:\agent\work\document-service\src\main\java\example\OrderService.java
/home/ci/work/document-service/src/main/java/example/OrderService.java

Repo-root-relative normalized value:
  src/main/java/example/OrderService.java
```

- Cắt đúng **workspace/repo root đã xác minh**, không bỏ tùy tiện mọi prefix.
- Chuẩn hóa dấu phân cách để tạo key đa môi trường.
- Không lowercase tên tệp một cách mù quáng: filesystem có thể phân biệt hoa/thường.
- Không dùng path ngoài repository để tạo stable fingerprint.
- Nếu monorepo có nhiều module, thêm service/package namespace.

**Source path sau Git rename** có thể là anchor phụ, không bắt buộc tạo finding mới khi risk path vẫn như cũ.

### 12.3. Chuẩn hóa URLs

Ví dụ:

```text
Raw:
  https://preview-427.example.test:443/api/v1/orders/ord-a-101?view=full

Normalized:
  applicationKey = app-orders
  scheme = https
  effectivePort = 443
  method = GET
  route = /api/v1/orders/{orderId}
  paramNames = [view]
```

Chỉ bỏ preview hostname khi đã map về cùng deployed application key. **Không làm mất trust boundary** nếu `admin.example.test` và `public.example.test` là hai ứng dụng có policy riêng.

Giữ scheme/port nếu chúng là điều kiện gây lỗi (mixed content, TLS, cookie scope, SSRF hoặc header/security behavior). Không cố “chuẩn hóa” `http` và `https` thành một nếu sự khác nhau **chính là rủi ro**.

### 12.4. Query values và secret

Đối với một alert input-validation, tên tham số `q` và endpoint thường ổn định; giá trị payload ngẫu nhiên không nên nằm trong fingerprint. Nhưng với lỗi chỉ xảy ra ở **một giá trị cấu hình hoặc tenant policy**, cần lưu điều kiện đó trong risk context ở mức không tiết lộ dữ liệu.

**Không hash trực tiếp token hoặc user ID thật rồi coi là ẩn danh tuyệt đối.** Với giá trị có thể đoán (email, tenant ID, path nhỏ), hash SHA-256 không có khóa vẫn có thể bị dictionary attack. Nếu buộc cần đối chiếu riêng biệt, cân nhắc **HMAC với key quản lý an toàn**, hoặc sử dụng mã alias fixture không nhạy cảm; key HMAC cần chiến lược rotate và migration.

### 12.5. Unicode, case và canonical JSON

- Chuẩn hóa string về Unicode NFC **chỉ khi chính sách và ngữ nghĩa nguồn cho phép**; một số hệ có case-sensitive/path-sensitive identifiers.
- Không lower-case mọi symbol, parameter hay route vì có thể tạo collision.
- Phân biệt value `null`, missing field và chuỗi rỗng ở những trường có ý nghĩa.
- Mảng có ngữ nghĩa *set* (ví dụ danh sách parameter names) có thể sắp xếp; mảng là **đường source→sink có thứ tự** thì không được sắp xếp.
- Serialize JSON theo thứ tự key nhất quán để fingerprint không đổi vì object insertion order.
- Thêm phiên bản schema chuẩn hóa để thay đổi thuật toán có thể truy vết.

## 13. Mẫu tạo candidate key có version

Đây là **ví dụ Node.js** dùng dữ liệu đã chuẩn hóa. Nó minh họa tính quyết định của fingerprint, **không bao gồm logic parse SARIF/ZAP, matching thông minh hay quản lý secret production**.

```javascript
import { createHash } from "node:crypto";

// Chỉ chấp nhận JSON-compatible values (không undefined/NaN/cycle).
function canonicalJson(value) {
  if (Array.isArray(value)) {
    return "[" + value.map(canonicalJson).join(",") + "]";
  }

  if (value !== null && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return "{" + keys.map(
      key => JSON.stringify(key) + ":" + canonicalJson(value[key])
    ).join(",") + "}";
  }

  return JSON.stringify(value);
}

function candidateFingerprint(normalizedIdentity) {
  const schemaVersion = "v3";
  const canonical = canonicalJson(normalizedIdentity);
  const digest = createHash("sha256")
    .update("sast-dast-finding:" + schemaVersion + "\0", "utf8")
    .update(canonical, "utf8")
    .digest("hex");

  // Toàn bộ digest để giảm rủi ro collision; có thể hiển thị ngắn trong UI.
  return "fpk:" + schemaVersion + ":" + digest;
}

const identity = {
  asset: "repo-6201/svc-orders",
  kind: "sast-dataflow",
  weakness: "sql-injection",
  symbol: "example.OrderService.searchOrders",
  source: "request.query.name",
  sink: "JdbcTemplate.query",
  riskContext: "viewer-search"
};

console.log(candidateFingerprint(identity));
```

**Giải thích giới hạn:**

- `canonicalJson` chỉ xử lý **JSON-compatible primitive/object/array**. Cần validate input và loại các giá trị không tương thích trước khi dùng production; `undefined` hoặc cycle không được xử lý.
- Nếu field `symbol` đổi vì refactor, hash **đổi theo**. Đó là lý do phải có **candidate matching/aliases**; hash thuần không “tự hiểu semantic equivalence”.
- `sha256` ở đây dùng với **metadata không nhạy cảm** đã chuẩn hóa. Không đưa secrets/raw token/cookie hoặc PII vào `identity`.
- Nếu chọn rút ngắn digest cho UI, phải có chính sách kiểm collision; **không** xem vài ký tự đầu là đảm bảo duy nhất.
- `schemaVersion` là version của **normalization/fingerprint algorithm**, khác scanner version và ruleset version.
- `findingId` bền vững nằm trong tracker, không bằng `candidateFingerprint`.

### 13.1. Hai bản ghi giống nhau phải cho cùng candidate key

Nếu chạy lại với các key cùng giá trị nhưng khác thứ tự thuộc tính trong object, `canonicalJson` ở trên sắp xếp keys, nên kết quả không đổi. Đây là yêu cầu **idempotence ở tầng canonicalization**.

Nếu đổi `severity` từ HIGH sang MEDIUM, identity không nên thay vì severity **không có** trong dữ liệu hash. Nhưng nếu đổi `source` sang nguồn khác có ý nghĩa rủi ro thì fingerprint **có thể thay**; hệ matcher phải quyết định đó là risk path mới hay refactor tương đương.

### 13.2. Khi cần HMAC

Nếu nguồn nhận dạng buộc chứa một bí danh bí mật hoặc một ID có thể đoán, dùng HMAC với secret key được quản lý bảo mật:

```text
fingerprint = HMAC-SHA256(keyVersion + secretKey, canonicalIdentity)
```

Dòng trên là **mô tả khái niệm**, không phải công thức triển khai đúng chuẩn: thực tế HMAC nhận **key** và **message** riêng, nên triển khai theo API cryptographic library được duyệt, ví dụ message chứa version và canonical identity, key lấy từ secret store. Phải quản lý key rotation, namespace và khả năng so các bản ghi cũ; đừng ghi key vào report.

## 14. Matching qua nhiều lần quét: không chỉ là phép so hash

Thiết kế nên có **tầng quyết định** với mức chắc chắn khác nhau.

### 14.1. Matching 3 tầng

| Tầng | Điều kiện gợi ý | Hành động |
|---|---|---|
| **Exact deterministic** | Cùng namespace, fingerprint version tương ứng, candidate key khớp, không có xung đột | Có thể tự link khi invariant được kiểm chứng |
| **Strong candidate** | Native fingerprint hoặc source–sink/symbol/route khớp; location dịch/rename; chỉ một candidate hợp lý | Link nếu policy cho phép và có evidence; ghi confidence |
| **Ambiguous candidate** | Nhiều candidate giống nhau, code copy, cùng sink nhưng nhiều source, rule split | **HUMAN_REVIEW**, không tự gộp |
| **No match** | Không có candidate đủ phù hợp | Tạo finding mới hoặc đưa vào queue review theo chính sách |

### 14.2. Candidate scoring có ích nhưng cần giải thích

Một matcher có thể tính điểm:

```text
+ same stable asset/service
+ same weakness/rule family
+ same semantic source/sink
+ same function/callsite anchor
+ same method + route template + param
+ nearby code context / Git move evidence
- conflicting tenant/role boundary
- multiple distinct risk paths
- different service/authorization context
```

Không có trọng số phổ quát cho mọi dự án. Một ngưỡng “similarity 0.82” không có giá trị nếu không kiểm **precision/recall bằng fixtures**. Phải lưu:

- Những tín hiệu nào khớp.
- Những trường nào khác.
- Vì sao chọn candidate này.
- Có candidate nào khác cũng gần giống không.
- Ai/điều gì phê duyệt match.
- Thuật toán version và thời điểm quyết định.

### 14.3. Đừng làm “transitive merge” từ fuzzy matches

Giả sử:

```text
A ~ B vì cùng function và rule
B ~ C vì cùng sink và CWE
A và C thực ra thuộc hai source / roles khác nhau
```

**Quan hệ gần giống không nhất thiết có tính bắc cầu.** Không dùng connected components trên đồ thị similarity để gộp mọi cảnh báo. Một nhóm merge chỉ hợp lệ khi **từng phần tử** đáp ứng invariant identity của nhóm hoặc đã được review thủ công.

### 14.4. Khi rule split/merge qua version

Rule `java/sql-injection` có thể được tách thành rule riêng cho dynamic SQL và query construction. Nếu tool đổi ruleId:

- Lưu `oldRuleId → newRuleFamily` trong taxonomy migration.
- Chạy cả old/new rules trên một fixture chuẩn nếu có thể.
- Xem liệu **đơn vị finding** mới có chi tiết hơn không.
- Nếu hai rules mới phản ánh **hai risk paths** từng bị gộp, tách finding có lịch sử rõ.
- Không ép một mapping 1→1 khi semantics thực sự thay đổi.

## 15. Không gộp nhầm finding, path và remediation

### 15.1. Cùng sink nhưng hai đường rủi ro riêng

Một Java service có:

```text
GET /api/orders/search?q=...
  → OrderService.search
  → unsafeQueryHelper
  → JDBC sink

GET /api/admin/orders/export?filter=...
  → ReportService.export
  → unsafeQueryHelper
  → JDBC sink
```

Nếu hai route khác auth/validation, dữ liệu và test coverage, có thể cần:

- **Một root cause**: `unsafeQueryHelper` ghép chuỗi SQL.
- **Hai risk paths**: ordinary-user search và admin export.
- **Hai regression tests**: search query và export filter.
- **Một hoặc nhiều logical findings** theo policy remediation: nhưng không bỏ risk path trong báo cáo.

Không dùng cùng `file:line` ở helper làm lý do đóng cả hai ngay khi chỉ test một route.

### 15.2. Cùng CWE nhưng khác bản sửa

`CWE-79` ở frontend `ProfilePreview.innerHTML` và ở admin rich text editor có thể cần sửa **hai component** khác nhau. Chúng phải được theo dõi độc lập dù cùng lớp CWE hoặc một ZAP/CodeQL rule family.

### 15.3. Cùng raw alert từ hai tools

Semgrep và CodeQL đều mô tả cùng SQL source→sink. Có thể gắn **hai observations** vào một logical finding sau khi xác nhận cùng code path. Nhưng nếu CodeQL có dataflow qua helper khác còn Semgrep chỉ thấy pattern gần sink, chưa chắc là cùng risk path. Tương quan liên công cụ cần **taxonomy mapping + evidence**, không match chỉ bằng severity/CWE.

### 15.4. DAST finding tương quan SAST nhưng không nhất thiết cùng identity

ZAP thấy query parameter `q` phản hồi khác thường; CodeQL thấy SQL query construction ở handler tương ứng. Liên kết hai finding có thể củng cố nhận định, nhưng phải kiểm route, method, session, runtime version và sink. Nên có quan hệ `corroborates` hoặc `evidenceFor` trước khi tự gộp hai observation formats vốn khác semantic granularity.

## 16. Trạng thái vòng đời finding

Tách **việc còn được quan sát** khỏi **nhận định remediation**.

### 16.1. Bộ trạng thái đề xuất

| State | Ý nghĩa |
|---|---|
| **NEW** | Observation mới không match finding cũ theo chính sách |
| **OPEN / UNCHANGED** | Finding còn tồn tại hoặc tiếp tục được quan sát theo điều kiện tương đương |
| **CHANGED / UPDATED** | Finding logic còn nhưng vị trí, evidence, severity hoặc điều kiện thay đổi |
| **REOPENED** | Finding đã được xác nhận đóng trước đây nhưng xuất hiện trở lại |
| **NOT_OBSERVED** | Lần quét hiện tại không thấy nhưng **chưa đủ điều kiện kết luận đã sửa** |
| **PENDING_VERIFICATION** | Có thay đổi được cho là fix; cần scan đúng scope/test hồi quy |
| **FIXED / CLOSED** | Có bằng chứng hợp lệ cho thấy điểm yếu đã được khắc phục theo policy |
| **FALSE_POSITIVE** | Báo cáo sai trong risk path đã kiểm chứng và có lý do lưu lại |
| **ACCEPTED_RISK / SUPPRESSED** | Rủi ro được chấp nhận hoặc cảnh báo được miễn theo quyết định có thời hạn |
| **INCONCLUSIVE** | Không đủ dữ liệu để kết luận tình trạng hiện tại |

Các tên trạng thái là **mô hình của hệ quản lý**, không phải một tập trạng thái cố định của Semgrep/ZAP/SARIF. Có thể dùng field riêng `triageVerdict`, `remediationState`, `observationState` để không ép những chiều độc lập vào một enum.

### 16.2. State machine minh họa

```mermaid
flowchart TD
    A["NEW"] --> B["OPEN / UNCHANGED"]
    B --> C["CHANGED / UPDATED"]
    C --> B
    B --> D["PENDING_VERIFICATION"]
    D --> E{"Coverage + fix evidence OK?"}
    E -->|"Có"| F["FIXED / CLOSED"]
    E -->|"Không"| G["NOT_OBSERVED / INCONCLUSIVE"]
    G --> B
    F --> H{"Reappears with validated match?"}
    H -->|"Có"| I["REOPENED"]
    I --> B
    B --> J["FALSE_POSITIVE\nwith rationale"]
    B --> K["ACCEPTED_RISK\nwith expiry"]
```

**Không nhất thiết phải đi qua mọi trạng thái**. Khi triage mới chứng minh code an toàn, có thể đóng false positive; khi rủi ro chấp nhận trong thời hạn thì vẫn còn observation. State transitions phải có audit trail.

### 16.3. “Không được nhìn thấy” không phải “đã được sửa”

Một finding SAST biến mất ở run R2 có thể do:

1. File đã được xóa **cùng chức năng**, thật sự không còn code path.
2. Scanner không phân tích folder vì config exclude mới.
3. Rule bị disable/renamed.
4. Build/branch khác baseline.
5. Scan timeout/parser error.
6. Kết quả không được upload do network error.
7. Normalizer/matcher không tìm lại được observation vì thuật toán đổi.

Chỉ tình huống đầu **có thể** là fix, còn phải xem code path thay thế, tests và deployment. Với DAST, thiếu login hoặc seed route là lý do rất phổ biến để **NOT_OBSERVED** thay vì FIXED.

## 17. Gate kết luận FIXED phải dựa trên coverage

### 17.1. Quy tắc bảo thủ

Một policy có thể yêu cầu:

```text
MayCloseAsFixed(finding, currentRun) only if:
  - scan run COMPLETED và report import thành công
  - đúng repository/service/build/branch baseline
  - rule family hoặc detection capability vẫn hoạt động
  - source paths/target endpoints liên quan đã được quét
  - scope/authentication/role/tenant đã được xác minh
  - finding không còn được quan sát trên risk path tương ứng
  - có bằng chứng sửa hoặc regression test phù hợp
  - không có unresolved matcher ambiguity
```

**Từng điều kiện tùy SAST/DAST**: không đòi authentication đối với một SAST scan thuần source; không đòi file analysis đối với DAST chỉ kiểm runtime. Nhưng nếu bất kỳ điều kiện **có liên quan** không đạt, hệ thống nên giữ OPEN/PENDING/UNKNOWN thay vì đóng tự động.

### 17.2. SAST coverage

Ghi:

- Source files/modules dự kiến và thực được phân tích.
- Language parser/extractor errors.
- Generated code/wrappers có được include theo policy không.
- Ruleset và analyzer version.
- Có thay đổi các rule exclusions/suppressions không.
- Branch và commit, có đúng baseline target không.
- Có mở rộng/thu hẹp scan paths bất ngờ không.

Nếu `OrderService.java` không còn trong scope scan, việc không thấy finding ở file đó **không phải fix evidence**.

### 17.3. DAST coverage

Ghi:

- Target origin/build/release thực.
- Context include/exclude, spider/API import.
- Route/method/parameter được thực sự thử.
- Auth verified? Có đúng role/tenant không?
- Dữ liệu fixture và object permissions có còn đúng không?
- Scan policy có rule kiểm lỗ hổng đó còn bật không?
- Có active/passive test tương ứng thực hiện không?
- Có app/proxy errors, redirects, timeouts hoặc WAF blocks không?

**Ví dụ:** ZAP không còn alert authorization ở `GET /api/orders/{id}` vì user bị logout. Đây là **auth/coverage gap**, không phải evidence rằng BOLA đã được sửa.

### 17.4. Một công thức kiểm soát

```text
EligibleForClosure =
    FindingNotObserved
    AND ComparableScope
    AND ScannerCapabilityVerified
    AND RequiredRegressionEvidence
    AND NoAmbiguousMatching
```

Không coi công thức là thuật toán hoàn chỉnh; phải định nghĩa cụ thể từng predicate trong policy của module. Với finding đã triage HIGH/CRITICAL, thường cần review và approval trước khi đóng.

## 18. Đối soát runs theo baseline có quy tắc

### 18.1. Baseline không nhất thiết là “run gần nhất”

Một PR scan có thể khác main branch, dùng test config hoặc dependencies khác. Nếu so với một run staging bị fail, kết quả delta sai. Có thể dùng:

- **Default branch baseline** cho đánh giá PR source.
- **Same asset/environment** cho DAST pre-release.
- **Last known-good completed scan** với scope comparable.
- **Release baseline** cho quản lý rủi ro giữa phiên bản đã deploy.

**Không so DAST từ production với scan của staging giả lập rồi kết luận production được fix.** Có thể liên kết tương quan, nhưng trạng thái theo deployment phải giữ riêng bằng chứng.

### 18.2. Reconciliation pseudocode

```text
for each observation in currentRun:
    normalize + fingerprint
    candidates = findExistingFindings(sameAssetAndWeakness)
    match = exactOrReviewedMatch(observation, candidates)

    if match is unique and strong:
        link observation to existing finding
        record change / reappearance / severity movement
    else if candidates are ambiguous:
        queue manual review, do not merge automatically
    else:
        create stable findingId and record NEW

for each existing finding not linked in currentRun:
    if relevant detection/coverage/identity comparability NOT verified:
        mark NOT_OBSERVED or INCONCLUSIVE
    else:
        evaluate FIXED only with required regression evidence/policy

persist all decisions with algorithmVersion + actor + evidence
```

**Quan trọng:** vòng thứ hai không nên duyệt mọi finding trên toàn tổ chức, mà chỉ những findings trong **asset/rule/scope** mà run có trách nhiệm bao phủ.

### 18.3. Tính idempotent và retry

Nếu CI gửi cùng report ba lần do mạng lỗi, hệ tracking phải:

- Nhận biết `scanRunId` và report identity.
- Không tạo ba findings mới.
- Không lặp ba lần transition `OPEN → REOPENED`.
- Không nhân ba metrics và SLA.
- Có transaction hoặc upsert ràng buộc uniqueness thích hợp.
- Giữ lịch sử import retries và lỗi parse nếu cần audit.

## 19. Lưu trữ có lịch sử: schema database tham khảo

Một thiết kế quan hệ tối giản:

```sql
CREATE TABLE findings (
  finding_id         VARCHAR(80) PRIMARY KEY,
  asset_id           VARCHAR(160) NOT NULL,
  weakness_class     VARCHAR(160) NOT NULL,
  remediation_state  VARCHAR(40) NOT NULL,
  triage_verdict     VARCHAR(40),
  first_seen_run_id  VARCHAR(120) NOT NULL,
  last_seen_run_id   VARCHAR(120)
);

CREATE TABLE scan_runs (
  run_id             VARCHAR(120) PRIMARY KEY,
  asset_id           VARCHAR(160) NOT NULL,
  engine             VARCHAR(60) NOT NULL,
  tool_version       VARCHAR(100),
  commit_id          VARCHAR(100),
  scope_digest       VARCHAR(128),
  completion_status  VARCHAR(40) NOT NULL,
  coverage_verified  BOOLEAN NOT NULL
);

CREATE TABLE observations (
  observation_id     VARCHAR(120) PRIMARY KEY,
  run_id             VARCHAR(120) NOT NULL,
  finding_id         VARCHAR(80),
  native_rule_id     VARCHAR(240),
  candidate_key      VARCHAR(240),
  redacted_evidence  VARCHAR(500),
  FOREIGN KEY (run_id) REFERENCES scan_runs(run_id),
  FOREIGN KEY (finding_id) REFERENCES findings(finding_id)
);

CREATE TABLE finding_fingerprint_aliases (
  finding_id         VARCHAR(80) NOT NULL,
  algorithm_version  VARCHAR(40) NOT NULL,
  fingerprint        VARCHAR(240) NOT NULL,
  review_status      VARCHAR(40) NOT NULL
);
```

**Đây là schema ý tưởng**, chưa đủ production: thiếu unique constraints, indexes, organizations/tenant isolation, asset mappings, reviewer audit, lifecycle transitions, root cause links, alias provenance, migration và policy truy cập.

### 19.1. Những bảng/quan hệ nên bổ sung

- `finding_risk_paths`: một hoặc nhiều đường rủi ro với policy scope.
- `finding_links`: `duplicate-of`, `caused-by`, `corroborated-by`, `supersedes`.
- `triage_decisions`: reviewer, verdict, reason, evidence, approval/expiry.
- `suppression_scopes`: rule/service/path/risk context/expiration.
- `coverage_snapshots`: files/routes/identity/scan policy theo từng run.
- `tool_rule_mappings`: namespace và mapping rule IDs giữa versions.
- `identity_migrations`: old fingerprint → new fingerprint / split/merge audit.
- `scanner_raw_artifacts`: con trỏ tới artifact đã bảo vệ, không lưu secrets vào queryable tables.
- `reconciliation_events`: event-sourcing hoặc log append-only để undo merge/close sai.

### 19.2. Privacy và access control

Một fingerprint có thể lộ cấu trúc dự án qua path/symbol/route nếu hiển thị công khai; bản ghi raw request có thể chứa thông tin nhạy cảm. Chỉ cho nhóm có quyền xem, **redact trước khi ingest**, giới hạn retention và không lưu plaintext secrets trong message/evidence.

## 20. Triage và suppression phải đi theo finding đúng phạm vi

### 20.1. False positive có evidence, không chỉ “ignore”

Ví dụ Semgrep báo SQL injection nhưng nguồn input thực tế là hằng do server tạo và helper dùng bind parameters sau một bước mà rule không hiểu. Reviewer cần ghi:

```text
findingId: FIND-2841
verdict: FALSE_POSITIVE
scope: risk path through OrderService.searchOrders only
evidence:
  - source mapping
  - parameterized query implementation
  - regression test
ruleVersion: security-rules-v12
reviewedAt: 2026-12-07
nextReview: after relevant code/rule change
```

Không xóa alert khỏi lịch sử, không suppress mọi `CWE-89` của toàn service. Khi source/sink path thay đổi hoặc rule được nâng version, có thể cần review lại suppression.

### 20.2. Suppression và stable identity không phải một thứ

**Suppression** nói “trong phạm vi này, kết quả không tạo alert/gate theo policy”. **Identity** nói “đây là cùng vấn đề nào”. Một suppression có thể áp theo:

- Logical finding ID.
- Rule + code anchor + business context.
- Tool-native result ID (phụ thuộc tool).
- File path/line (dễ sai sau refactor).
- Accepted risk với owner, reason và expiry.

**Suppression quá rộng làm mất coverage**, suppression quá hẹp bị vô hiệu sau line shift. Hệ tracking nên gắn reason, approval/expiry và kiểm tra các candidate paths mới thay vì silent ignore.

### 20.3. Khi finding được fix nhưng xuất hiện lại

Nếu `FIND-2841` đã FIXED với regression test, sau một merge khác lỗi tương đương quay lại ở **cùng logical risk path**, đánh `REOPENED` với observation và commit mới. Nếu xuất hiện ở một module độc lập do code copy, có thể tạo finding mới và liên kết `same-root-cause-pattern`; không tự coi là reopen để tránh làm sai ownership/SLA.

### 20.4. When one finding splits into two

Nếu phát hiện ban đầu quá rộng, review thấy hai risk paths độc lập, cần:

1. Giữ lịch sử và ghi quyết định split.
2. Chỉ định finding IDs cho hai issue riêng.
3. Chuyển observations/test cases tương ứng có căn cứ.
4. Không tự sao chép trạng thái `FIXED`/`FALSE_POSITIVE` sang cả hai nếu evidence chỉ chứng minh một.
5. Tạo `supersedes/split-from` links để metrics cũ có thể giải thích.
6. Đồng bộ owner/SLA theo từng issue.

**Không xóa lịch sử cũ để “làm sạch dashboard”**; audit của thay đổi định danh chính là điểm quan trọng.

## 21. Dashboard và metrics: không đếm raw alerts như số lỗ hổng

### 21.1. Chỉ số cần phân biệt

| Metric | Định nghĩa | Điều dễ hiểu sai |
|---|---|---|
| **Raw observations** | Tổng bản ghi scanner phát | Nhiều tools/runs có thể báo một issue |
| **Unique logical findings** | Số issues sau correlation theo policy | Độ chính xác phụ thuộc matcher |
| **Root cause groups** | Số cụm remediation | Một group có nhiều risk paths |
| **New findings** | Finding ID mới sau baseline matching | Rule upgrade có thể làm tăng giả |
| **Reopened findings** | Finding đã đóng nay được xác minh quay lại | Không gộp issue copy mới |
| **Fixed findings** | Issues đã qua closure gate | Không suy từ “không có alert” |
| **NOT_OBSERVED** | Không thấy nhưng thiếu điều kiện closure | Không đếm là fixed |
| **Coverage rate** | Tập file/operation/identity cần kiểm đã thực sự được kiểm | Không tính chỉ số một chiều cho mọi scanner |
| **Match precision** | Tỉ lệ auto-matches thực sự cùng issue khi audit mẫu | Merge sai là rủi ro nghiêm trọng |
| **Match recall** | Tỉ lệ observations tương đương được nối đúng | Match thiếu tạo alert mới giả |
| **Review queue rate** | Tỉ lệ ambiguous candidates cần người xử lý | Quá thấp có thể do auto-merge bừa |

### 21.2. Ví dụ: thay đổi số alert không đồng nghĩa thay đổi rủi ro

```text
Run R1:
  Semgrep 40 raw alerts
  CodeQL 25 raw alerts
  ZAP 15 raw alerts
  Sau dedup/review: 38 logical findings

Run R2:
  Semgrep 52 raw alerts (ruleset thêm checks)
  CodeQL 27 raw alerts (line/path drift)
  ZAP 10 raw alerts (một số endpoint mất auth)

Sai:
  "Rủi ro giảm vì ZAP chỉ còn 10."
  "Có 14 lỗ hổng mới vì Semgrep 40 → 52."

Đúng:
  Đối soát trên cùng scope/ruleset và identity,
  ghi additions/updates/reopens riêng,
  đánh những endpoint ZAP mất auth là coverage gap.
```

Con số giả minh họa, không phản ánh kết quả thực. Khi presentation metrics, cần phân biệt **tool drift**, **coverage drift**, **true risk drift**.

## 22. Tích hợp CI/CD: không đóng sai, không tạo mới giả

### 22.1. Pipeline đề xuất

```mermaid
flowchart TD
    A["PR / scheduled scan / release"] --> B["Ghi run metadata\ncommit + tool + ruleset + scope"]
    B --> C["Semgrep / CodeQL / ZAP\nđúng context"]
    C --> D["Validate report schema\ncompletion + parse errors"]
    D --> E["Normalize + candidate fingerprints\nalgorithm version"]
    E --> F["Match findings\nexact / candidate / review"]
    F --> G["Link observations vào finding IDs\nvà risk paths"]
    G --> H["Coverage gate\nfiles/routes/auth/rules"]
    H --> I{"Eligible for closure?"}
    I -->|"Không"| J["NOT_OBSERVED /\nINCONCLUSIVE giữ mở"]
    I -->|"Có"| K["FIXED theo policy\nvà regression evidence"]
    J --> L["Report delta + audit history"]
    K --> L
    L --> M["Security gate / notifications\nredacted artifacts"]
```

### 22.2. Chỉ báo “scan success” phải rõ

Một scan có thể:

- Chạy xong process exit code 0.
- Import report thành công.
- Nhưng chưa phân tích code quan trọng hoặc chưa login được.
- Và thậm chí không kích hoạt rule cần so baseline.

Do đó tách:

```text
executionStatus: COMPLETED
ingestionStatus: PARSED
coverageStatus: INCOMPLETE
securityConclusion: INCONCLUSIVE
```

Không đổi mọi thứ thành `PASS` chỉ vì pipeline xanh về mặt kỹ thuật.

### 22.3. New finding gate và existing finding gate

- **New finding gate:** chặn build nếu có finding mới với severity/policy tương ứng, sau khi loại false positive được review và xác minh không phải ID drift.
- **Existing finding gate:** theo dõi finding còn mở, SLA, owner, risk acceptance.
- **Closure gate:** chỉ đóng khi bằng chứng fix + coverage đạt; nếu chưa, giữ trạng thái.
- **Change gate:** rule upgrade/normalizer change làm số findings thay đổi bất thường thì yêu cầu điều tra, không tự coi là tiến bộ hoặc suy giảm bảo mật.
- **Review gate:** ambiguous matching vào queue; đặt giới hạn tùy mức độ rủi ro, không silently merge.

### 22.4. Thay đổi normalizer phải có canary/regression fixtures

Mỗi lần thay fingerprint algorithm (ví dụ v2 → v3):

1. Lấy corpus giả/đã redact có expected grouping.
2. Chạy song song normalizer cũ và mới trên cùng dữ liệu.
3. So tỉ lệ split/merge.
4. Kiểm riêng các case code line drift, rename file, cùng sink khác source và DAST route template.
5. Ghi alias migration có thể rollback.
6. Không đổi finding IDs hiện hữu chỉ vì candidate key thay.
7. Theo dõi match precision/recall sau triển khai.

## 23. Bộ kiểm thử cho thuật toán matching

Một hệ thống tạo định danh ổn định cần **tests của chính nó**, không chỉ tests lỗ hổng trong ứng dụng.

### 23.1. Unit fixtures

| Test | Thay đổi giữa R1/R2 | Expected |
|---|---|---|
| `ID-01` | Chỉ thay startLine/endLine | SAME finding |
| `ID-02` | Chỉ đổi message/severity | SAME finding, observation updated |
| `ID-03` | Thứ tự JSON keys khác | SAME candidate fingerprint |
| `ID-04` | Chạy trên Windows/Linux CI với repo relative path tương đương | SAME |
| `ID-05` | Rename/move file nhưng cùng function/taint path, evidence rõ | MATCH candidate + review theo policy |
| `ID-06` | Copy cùng snippet sang hai modules độc lập | TWO findings |
| `ID-07` | Cùng sink, source là user search vs admin export | KEEP separate risk paths |
| `ID-08` | Rule ID rename có mapping được duyệt | SAME finding với alias/review |
| `ID-09` | Rule split thành hai checks khác semantics | REVIEW/SPLIT, không tự merge |
| `ID-10` | ZAP raw URL đổi concrete object IDs nhưng cùng verified route/role scenario | SAME candidate |
| `ID-11` | Cùng URL nhưng GET vs DELETE | DIFFERENT operation/risk context |
| `ID-12` | Cùng route nhưng tenant A own vs A→B cross-tenant BOLA | DIFFERENT security scenario |
| `ID-13` | ZAP scan mất authentication | NOT_OBSERVED, không FIXED |
| `ID-14` | Semgrep exclude file chứa finding cũ | NOT_OBSERVED |
| `ID-15` | Report import retry hai lần | No duplicate finding/observation |
| `ID-16` | Finding FIXED được scan xác minh xuất hiện lại | REOPENED |
| `ID-17` | Hai close candidates cùng similarity | HUMAN_REVIEW |
| `ID-18` | Hash inputs có token thật | REJECT/REDACT before hashing |
| `ID-19` | Thay normalization algorithm version | Alias migration, stable findingId |
| `ID-20` | Service di chuyển sang repository mới đúng lineage | Review/migration, không tự đóng hàng loạt |

### 23.2. Kiểm thử thuộc tính (*property-based*) ở mức ý tưởng

```text
Property 1: deterministic
  same normalized identity ⇒ same fingerprint under same algorithmVersion

Property 2: canonical key order
  reordering JSON object keys ⇒ unchanged fingerprint

Property 3: severity independence
  changing only severity ⇒ unchanged candidate identity

Property 4: run independence
  changing scan timestamp/run ID ⇒ unchanged logical candidate

Property 5: scope discrimination
  changing service or security boundary ⇒ not silently merged

Property 6: coverage-safe closure
  incomplete scan ⇒ never auto-FIXED

Property 7: ingestion idempotence
  same run/report repeated ⇒ no duplicated durable observations
```

**Một property test không thể tự chứng minh semantic equivalence** giữa hai code paths; phải kết hợp corpus được review bởi con người. Nếu có nhiều tool versions, corpus phải lưu version input/output riêng.

### 23.3. Vấn đề collisions

Dù dùng SHA-256, hệ thống vẫn nên:

- Không coi hash trùng là bằng chứng semantic equivalence tuyệt đối.
- Xác nhận asset namespace và identity attributes quan trọng.
- Tránh rút ngắn digest quá mức rồi dùng làm primary DB key.
- Lưu canonical identity fields (đã redact) để có thể giải thích match.
- Có cơ chế tách hai findings bị merge nhầm.
- Không để nội dung độc hại từ scanner report thành chỉ thị sửa dữ liệu.

## 24. Các tình huống thực tế cần triage

### Tình huống A — Chỉ đổi số dòng

**R1:** CodeQL báo injection ở `OrderService.java:86`. **R2:** cùng code path ở dòng 116 sau thêm import.

**Xử lý:** So asset, rule family, symbol, source/sink path và code context. Nếu tương đương, link observation R2 vào `FIND-2841`; không tạo `NEW` hay đóng issue cũ.

### Tình huống B — Copy code sang service mới

**R1:** XSS ở `profile-web`. **R2:** một component tương tự xuất hiện ở `admin-web`, bản cũ vẫn còn.

**Xử lý:** Hai assets và exposure contexts khác nhau. Không gộp chỉ vì code hash và CWE-79 giống nhau. Có thể liên kết cùng remediation pattern nhưng giữ hai findings nếu hai nơi cần fix/test riêng.

### Tình huống C — ZAP không còn alert vì bị logout

**R1:** ZAP test authenticated API thấy header thiếu. **R2:** scanner nhận trang login `200`, API không được gọi.

**Xử lý:** `AUTH_NOT_VERIFIED` hoặc `COVERAGE_GAP`; không đánh fixed. Sửa login/session config, seed đúng endpoint, chạy lại và đối chiếu response thật.

### Tình huống D — Same CWE, two independent sources

Semgrep và CodeQL báo cùng SQL sink; dataflow cho thấy hai source: query `search` của user và filter `export` của admin.

**Xử lý:** Có thể chung helper root cause nhưng không xóa một đường risk path. Nếu tracker quản lý một remediation ticket, phải giữ hai test cases và conditions cho closure.

### Tình huống E — Rule nâng version, ID đổi

Rule `audit/sql-concat` được thay bằng `java/sql-query-construction`, message và severity cũng đổi; vị trí/logic không thay.

**Xử lý:** Dùng mapping rule-family được duyệt và evidence so sánh; giữ findingId, lưu alias fingerprint và version. Không coi toàn bộ alert như findings mới.

### Tình huống F — Code move và clone

Một hàm được chuyển từ `OrderService` sang `OrderQueryService`. Nhưng developer cũng giữ bản sao trong service cũ.

**Xử lý:** Không đủ cơ sở match 1→1 bằng snippet hash. Có thể có hai findings; yêu cầu review Git change context/call sites và các paths thực thi. Tránh transitive merge.

### Tình huống G — ZAP URL chứa ID mới mỗi run

`/orders/ord-a-101` ở R1, `/orders/ord-a-402` ở R2 cùng role/scenario và cùng route template.

**Xử lý:** Nếu API inventory xác nhận `/orders/{orderId}` và cùng chính sách/risk condition, có thể match. Nếu lần R2 là cross-tenant trong khi R1 là own-object, giữ scenario phân biệt.

### Tình huống H — Finding biến mất vì rule bị tắt

R1 CodeQL rule `java/sql-injection` bật; R2 ruleset không còn query này và report 0.

**Xử lý:** Capability gap; `NOT_OBSERVED`, không FIXED. Ghi ruleset diff và yêu cầu chạy lại tương đương hoặc xác minh fix bằng test khác.

### Tình huống I — False positive bị tái sinh sau refactor

Reviewer đã đánh `FALSE_POSITIVE` cho một finding, sau đó refactor đổi symbol khiến fingerprint mới. Tool báo lại như NEW.

**Xử lý:** Xem chính xác đường risk path, guard và code mới. Nếu vẫn cùng finding/giả định, nối alias và giữ verdict có căn cứ; nếu refactor làm thay đổi guard hoặc input, yêu cầu **triage lại** thay vì tự duy trì suppression vĩnh viễn.

## 25. Bài tập thực hành

### Bài 1 — Tách bốn định danh

Một report có `scanRunId=R427`, `ruleId=java/sql-injection`, `path=src/OrderService.java`, `line=42`.

**Yêu cầu:** đề xuất `observationId`, `findingId` và `candidateKey`; giải thích loại nào nên thay theo run và loại nào lưu lâu dài.

**Đáp án định hướng:** observation gắn R427, findingId do tracker cấp bền vững, candidateKey từ normalized identity + version; ruleId không đủ làm findingId.

### Bài 2 — Thêm 30 dòng code

Finding R1 ở dòng 86; R2 ở 116, cùng symbol/source/sink.

**Câu hỏi:** NEW hay UNCHANGED? Cần kiểm gì trước khi auto-match?

**Gợi ý:** Có thể UNCHANGED; xác minh asset, rule family, đường dữ liệu, không có call site thứ hai gây ambiguity.

### Bài 3 — Một sink, hai source

`search(q)` và `export(filter)` cùng gọi `unsafeQueryHelper`.

**Yêu cầu:** xác định root cause group, risk paths và regression tests. Có nên gộp cả hai observations thành một duy nhất không?

**Gợi ý:** Root cause có thể chung nhưng hai risk paths/permissions khác; không mất mỗi test. Granularity finding theo policy nhưng phải giữ exposure riêng.

### Bài 4 — SARIF fingerprint thay đổi

CodeQL SARIF từ R1 và R2 có `ruleId`, `locations` tương đương nhưng `partialFingerprints` khác do tool upgrade.

**Câu hỏi:** Có được tạo NEW ngay không?

**Gợi ý:** Không. Cần xem version, symbol/flow, result semantics và migration; native partial fingerprint là signal chứ không phải sole identity.

### Bài 5 — ZAP không đăng nhập

Run R1 thấy một finding trên endpoint private; run R2 chỉ thấy login page và báo không có alerts.

**Yêu cầu:** gán state và liệt kê tối thiểu bốn điều kiện cần sửa trước closure.

**Gợi ý:** NOT_OBSERVED/AUTH_NOT_VERIFIED; xác minh login, endpoint, method/param, scan policy, build/coverage và regression evidence.

### Bài 6 — URL template và scenario

R1 ZAP alert ở `GET /api/orders/ord-a-101`, R2 ở `GET /api/orders/ord-b-999`. Route template đều `/api/orders/{id}`; R1 caller là owner, R2 caller khác tenant.

**Câu hỏi:** Dùng cùng fingerprint được không?

**Gợi ý:** Không mặc nhiên; security scenario khác có thể là rủi ro độc lập. Giữ caller–target ownership/tenant relationship trong identity hoặc risk path.

### Bài 7 — Idempotent import

CI gửi cùng file SARIF ba lần do retry. Hệ thống hiện tạo ba findings.

**Yêu cầu:** đề xuất unique keys/upsert và evidence cần lưu.

**Gợi ý:** scanRunId/report identity/observation identity, fingerprint và finding matching logic; retry không tạo state transitions lặp.

### Bài 8 — Suppression theo line

Developer suppress cảnh báo tại `src/File.java:20`. Sau thêm comment dòng đó thành 33, suppression hết hiệu lực.

**Câu hỏi:** làm sao ổn định mà không suppress cả file?

**Gợi ý:** gắn suppression với findingId/risk-path anchor/rule và expiry; xác minh refactor có còn cùng path không; không silence rule toàn bộ.

### Bài 9 — So version thuật toán

Normalizer v2 dùng file+line; v3 dùng symbol+source+sink. Cùng corpus có 100 observations, v3 gộp 12 pairs v2 coi khác.

**Yêu cầu:** xây bộ review để biết đâu là đúng, sai và mapping findingId.

**Gợi ý:** manual gold set, precision/recall, xem clone/multi-source; aliases và audit splits/merges, không thay findingId hàng loạt.

### Bài 10 — Thiết kế quality gate

R1 có 20 logical findings. R2 có 16 observations, nhưng Semgrep bỏ 3 files và ZAP thiếu API auth. Một dashboard báo “4 fixed”.

**Câu hỏi:** Sai ở đâu? Đề xuất trạng thái/các phép kiểm bắt buộc.

**Gợi ý:** 4 missing không nhất thiết fixed; kiểm comparable coverage, native rule set, paths/endpoints, auth và regression evidence. Không tự đóng khi scope thiếu.

### Bài 11 — Dashboard số alert tăng

Sau nâng ruleset Semgrep raw alerts tăng từ 30 lên 45. Chỉ 5 logical findings mới được xác nhận; 10 alerts là thay đổi rule/fingerprint.

**Yêu cầu:** trình bày metrics thế nào để không báo “tăng 50% lỗ hổng”?

**Gợi ý:** raw alerts, unique findings, new/updated/reopened, rule coverage drift, auto-match confidence và review queue.

### Bài 12 — HMAC và dữ liệu nhạy cảm

Đội muốn cho email khách hàng và bearer token vào `candidateKey` rồi băm SHA-256.

**Câu hỏi:** Vấn đề gì và phương án an toàn hơn?

**Gợi ý:** tránh secrets/PII trong identity; dùng metadata nghiệp vụ không nhạy cảm, alias, hoặc HMAC khi thực sự cần theo dõi giá trị có thể đoán; key/rotation/audit cần được quản lý.

## 26. Checklist khi tạo và vận hành định danh ổn định

- [ ] Đã phân biệt scan run, observation, logical finding, risk path và root cause.
- [ ] Finding ID do tracker cấp và lưu bền vững, không phụ thuộc số dòng.
- [ ] Candidate fingerprint có schema/algorithm version.
- [ ] Có asset namespace ổn định: org/repo/service/app theo đúng ownership.
- [ ] Không dùng CWE/ruleId/message/severity đơn lẻ làm finding identity.
- [ ] SAST anchor có đủ source/sink/symbol/location khi tool hỗ trợ.
- [ ] DAST anchor có đúng app/route template/method/param và auth scenario.
- [ ] Không lẫn finding production và staging, hoặc giữa hai service khác nhau.
- [ ] Normalization path có test Windows/Linux và Git rename/copy.
- [ ] URL normalization dựa route inventory, không xóa trust boundary.
- [ ] Query values/tokens/cookies/PII không đi vào fingerprint hoặc artifacts.
- [ ] Có canonical serialization, hash algorithm và collision policy rõ.
- [ ] Có namespace cho native fingerprints của Semgrep, CodeQL/SARIF, ZAP.
- [ ] Không giả định tool-native fingerprint bất biến sau upgrade/refactor.
- [ ] Có rule taxonomy mappings và migrations khi rule rename/split/merge.
- [ ] Matching có exact/strong/ambiguous tiers và lý do quyết định.
- [ ] Không transitive-merge dựa chỉ vào similarity.
- [ ] Không gộp hai risk paths độc lập chỉ vì cùng sink hoặc CWE.
- [ ] Cross-tool correlation dùng evidence, không chỉ title/severity.
- [ ] Có audit cho merges/splits và khả năng rollback identity mapping sai.
- [ ] Triage/false-positive/suppression có owner, evidence và expiry.
- [ ] Scan runs ghi tool version, ruleset, commit/build, branch, config và scope.
- [ ] Scan ingestion phải idempotent với retries/duplicates.
- [ ] Closure gate đòi comparable coverage và regression evidence.
- [ ] SAST coverage xác minh relevant files và rules được phân tích.
- [ ] DAST coverage xác minh endpoints/method/roles/tenant/auth.
- [ ] `NOT_OBSERVED` không được tự chuyển thành `FIXED`.
- [ ] `INCONCLUSIVE` và ambiguity đi vào review queue.
- [ ] Finding FIXED quay lại cùng logical path được xét REOPENED có evidence.
- [ ] Metrics tách raw observations, logical findings, root causes và coverage.
- [ ] Fingerprint algorithm được kiểm bằng gold fixtures và precision/recall.
- [ ] CI/CD không dùng “exit code 0” thay cho hoàn tất coverage.
- [ ] Artifact/evidence được redact, phân quyền và giữ theo retention policy.

**Kết luận:** Định danh ổn định không chỉ là một hàm băm; nó là **hợp đồng dữ liệu và quy trình so khớp có phiên bản** giữa SAST, DAST, mã nguồn, asset, ranh giới bảo mật và lịch sử triage. `findingId` phải đủ bền để giữ owner/SLA/quyết định, trong khi `fingerprint` là **tín hiệu có thể thay đổi** để nối observation vào đúng vấn đề. Muốn biết một cảnh báo **mới, vẫn còn, tái xuất hiện hay đã sửa**, cần chứng minh cả **tương đương semantic** lẫn **coverage của lần quét so sánh**. Khi kết hợp normalization có kiểm thử, matcher có review, audit trail, dữ liệu đã redact và CI/CD gate bảo thủ, dashboard mới phản ánh tiến độ bảo mật thật thay vì biến động số dòng, tool version hoặc phạm vi scanner.

## Tài liệu tham khảo

- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — cấu trúc run/result, locations, fingerprints, partialFingerprints, codeFlows và baseline state.
- [GitHub Docs — SARIF support for code scanning](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/sarif-support-for-code-scanning) — những field SARIF phục vụ code scanning và alert tracking.
- [Semgrep Documentation](https://semgrep.dev/docs/) — JSON output, rules, dataflow và triage; kiểm schema/version đang dùng.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow/path queries và cách diễn giải findings.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — alert APIs/reports, Context, authentication, scan policy và interpretation.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu kiểm tra bảo mật và phạm vi chứng minh.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm chứng phát hiện và coverage trên ứng dụng thực.
- [MITRE CWE](https://cwe.mitre.org/) — phân loại weakness; CWE không phải định danh từng instance.
- [NIST SSDF](https://csrc.nist.gov/Projects/ssdf) — quản lý thực hành phát triển phần mềm an toàn, kiểm chứng và theo dõi vấn đề.

