# Đo độ bao phủ kho mã, ngôn ngữ, endpoint và vai trò

Một pipeline báo **“SAST: PASS, DAST: PASS, 0 cảnh báo Critical”** có thể khiến nhóm tin rằng ứng dụng đã được kiểm tra toàn diện. Nhưng nếu CodeQL chỉ phân tích backend Java mà bỏ frontend TypeScript, Semgrep vô tình bỏ qua một module quan trọng, ZAP chỉ đăng nhập được vào trang public, hoặc scanner sử dụng đúng một tài khoản admin thay vì các vai trò người dùng, kết luận đó **không có cơ sở**. Điều cần đo không chỉ là **số lỗi phát hiện**, mà trước hết là **phạm vi nào đã thực sự được công cụ xử lý và bằng chứng nào đã được kiểm chứng**.

Bài học **“Đo độ bao phủ kho mã, ngôn ngữ, endpoint và vai trò”** thuộc chương **Đo lường hiệu quả** trong mô-đun **DEVSECOPS_SAST_DAST**. Mục tiêu của mô-đun là **phân biệt SAST và DAST; đọc, xác minh lỗ hổng và tích hợp Semgrep, CodeQL, OWASP ZAP với CI/CD**. Bài này xây dựng hệ đo lường có thể kiểm toán từ inventory độc lập, kết quả scanner và security test, giúp nhóm không nhầm **công cụ chạy thành công** với **các tài sản quan trọng đã được bảo vệ**.

**Sau bài học, bạn có thể:**

- Xác định các tập **in-scope**, **eligible**, **excluded-by-policy**, **unsupported**, **not-scanned**, **analyzed**, **validated** cho repository, file, LOC, ngôn ngữ, endpoint và identity/role.
- Tính và diễn giải **repository coverage, source-file coverage, analyzed-LOC coverage, language coverage, route-method coverage, authenticated execution coverage, role/scenario coverage**.
- Phân biệt **SAST analysis coverage**, **unit-test line/branch coverage**, **DAST crawling/discovery**, **API schema import**, **successful request execution** và **security oracle validation**.
- Đối chiếu Semgrep, CodeQL, SonarQube và ZAP mà không cộng trùng mẫu số hoặc biến lỗ hổng chưa được phát hiện thành “đã kiểm”.
- Lập ma trận **role × operation × resource owner × state × tenant** để kiểm quyền truy cập API, BOLA/IDOR và BFLA.
- Ghi nhận các lý do **not covered** do scanner không hỗ trợ, quyền truy cập thiếu, xác thực thất bại, parser lỗi, license/CI config, dữ liệu test chưa có, time budget hoặc chủ đích loại trừ có phê duyệt.
- Đặt quality gates phản ánh **scanner health, coverage floor, risk weighting, discovered/exercised/validated** và vòng đời exception.
- Theo dõi xu hướng coverage có cùng baseline, giải thích biến động sau đổi build, rule pack, API inventory, scope hoặc phiên bản scanner.

> **An toàn:** Mọi thử nghiệm DAST/authorization phải ở ứng dụng staging được cho phép, có tài khoản và dữ liệu giả, giới hạn tốc độ, không gây tác động đến hệ thống khác. Không lấy quyền scanner/license để suy ra được phép quét production hay tài nguyên bên thứ ba. Tài liệu trình bày quy trình và ví dụ, **không thực hiện quét thực tế** trên bất kỳ target nào.

## 1. Coverage là gì và không phải là gì?

**Coverage (độ bao phủ)** trả lời câu hỏi: **bao nhiêu đơn vị trong phạm vi cần kiểm đã được một phép kiểm xác định xử lý theo tiêu chí có thể quan sát?**

Định nghĩa tổng quát:

\[
\text{Coverage} = \frac{\text{Số đơn vị đạt mức bằng chứng yêu cầu}}{\text{Tổng số đơn vị cần đạt mức bằng chứng đó}}
\times 100\%
\]

Phải ghi cả **tử số**, **mẫu số**, **đơn vị**, **scope**, **mức bằng chứng**, **tool/run/build** và **thời điểm**. Nếu thiếu mẫu số độc lập, một tỷ lệ 100% có thể hoàn toàn vô nghĩa.

### 1.1. Bốn phạm vi trọng tâm

| Trục đo | Đơn vị cơ bản | Nguồn mẫu số độc lập | Ví dụ |
|---|---|---|---|
| **Kho mã** | Repository, module, source file, analyzed LOC | SCM inventory + build/deploy manifest | 7/8 repo production có SAST scan hợp lệ |
| **Ngôn ngữ** | Language–repository, language–module, file theo ngôn ngữ | File classification + build metadata | Java được phân tích, Kotlin bị thiếu build extraction |
| **Endpoint** | Route template + HTTP method, hoặc API operation | OpenAPI + route map + gateway + runtime inventory | GET /invoices/{id} khác PATCH cùng path |
| **Vai trò** | Role × operation × owner/tenant × state × action | Authorization matrix do owner duyệt | Viewer A bị từ chối đọc hóa đơn B |

Các trục này liên quan nhưng **không thay thế cho nhau**: một kho mã Java được quét có thể chứa endpoint không có DAST; một API endpoint được crawler thấy có thể chưa từng được thử bằng tài khoản viewer.

### 1.2. Coverage khác số lượng findings

| Số liệu | Trả lời câu hỏi | Không chứng minh |
|---|---|---|
| **Finding count** | Tool báo bao nhiêu kết quả? | Tool đã thấy mọi tài sản |
| **Severity count** | Tool xếp bao nhiêu vấn đề nghiêm trọng? | Tất cả issues đều đúng, không còn false negatives |
| **Repository/file coverage** | Phạm vi source nào đã xử lý? | Mọi đường dataflow được nhận diện |
| **Language coverage** | Ngôn ngữ nào có analyzer hợp lệ? | Mọi framework/sink có rule tương ứng |
| **Endpoint discovery** | Scanner biết các operation nào? | Đã gửi request hợp lệ hoặc kiểm bảo mật |
| **Authenticated execution** | Handler được gọi bằng identity hợp lệ? | Response tuân thủ quyền ở mọi role |
| **Security validation** | Những assertions nào có expected/observed evidence? | Mọi vulnerabilities đều được tìm thấy |
| **Unit-test line coverage** | Unit tests chạy qua bao nhiêu dòng có thể chạy? | SAST hay security testing được thực hiện |

Đặc biệt, **SonarQube metric coverage** là **test coverage** theo báo cáo unit/integration tests, không phải chỉ số “SonarQube SAST đã phân tích bao nhiêu source”. Cần dùng tên khác cho hai khái niệm.

### 1.3. Một báo cáo hợp lệ phải nêu giới hạn

Thay vì:

~~~text
DAST API coverage: 100%
~~~

Hãy viết:

~~~text
Target: billing-api staging, build SHA=DEMO-7E2
Inventory: 24 in-scope REST route-method operations
Imported/discovered: 22/24 (91.7%)
Exercised with valid test auth and request shape: 18/24 (75.0%)
Scenarios with verified security oracle: 15/36 (41.7%)
Authenticated roles tested: viewer-A, editor-A, admin-A
Untested roles: viewer-B, support
Excluded by policy: DELETE /payments (alternative test pending)
Scanner: ZAP AF, profile=v3, run=2026-12-07-demo
Result: PARTIAL / COVERAGE_GAP, not a universal security PASS
~~~

Số liệu **giả định**. Lưu ý **15/36** có đơn vị **scenario**, không phải operations; không so trực tiếp 41,7% với 75% như thể cùng mẫu số.

## 2. Mô hình đo nhiều tầng: từ inventory tới assurance

~~~mermaid
flowchart LR
    I["Independent inventory"] --> D["Discovered or selected"]
    D --> S["Scanned or executed successfully"]
    S --> V["Validated with checks"]
    V --> R["Risk-based evidence + decision"]
    I --> X["Excluded/unsupported/not-tested ledger"]
    X --> R
~~~

**SAST:**

~~~text
Repository known
  -> repository checked out and scan configured
  -> eligible source enumerated
  -> language parser/extractor succeeds
  -> relevant security rules and paths executed
  -> findings triaged and representative fixtures verified
~~~

**DAST:**

~~~text
API operation known
  -> discovered by crawler or imported schema
  -> valid request reaches handler under test identity
  -> expected security property asserted
  -> evidence recorded and regression retained
~~~

Ở hai chuỗi, **mức sau chặt hơn mức trước**. Không được đổi nghĩa các nhãn hoặc gọi imported/parsed thành validated.

### 2.1. Nguồn mẫu số cần độc lập với scanner

Nếu lấy mẫu số bằng số file scanner tự tìm thấy, công cụ có thể bỏ toàn bộ thư mục mà vẫn báo **100%**. Nếu lấy danh sách endpoint từ ZAP spider để tính ZAP discovery coverage, những endpoint spider không thấy **biến mất khỏi mẫu số**. Cách đúng là tạo **inventory ngoài scanner**, rồi so sánh với scanner evidence.

### 2.2. Không có công cụ nào tự tạo “bằng chứng bao phủ toàn cục”

Semgrep có thể đọc source nhưng thiếu model interprocedural theo engine; CodeQL có thể trích xuất không đầy đủ nếu build thiếu; ZAP có thể import OpenAPI nhưng thiếu auth; SonarQube có thể hiển thị test line coverage cao nhưng bỏ qua code generated. Vì vậy kết luận cuối phải gắn với **phép đo cụ thể và hạn chế được ghi nhận**.

## 3. Khóa định danh một lượt đo coverage

Một lượt đo độc lập phải được mô tả bằng khóa:

~~~yaml
# Data model nội bộ, KHÔNG phải schema gốc của Semgrep/CodeQL/ZAP.
assessment:
  id: "COV-2026-12-07-BILLING-STAGE"
  scopeVersion: "scope-v8"
  inventoryVersion: "inventory-v23"
  repository:
    org: "demo-org"
    name: "billing-api"
    commitSha: "DEMO-SHA-7E2"
    treeDigest: "DEMO-TREE-DIGEST"
    buildProfile: "production"
  target:
    environment: "isolated-staging"
    deploymentDigest: "DEMO-CONTAINER-DIGEST"
    apiSpecVersion: "openapi-v23"
  identity:
    roleMatrixVersion: "authz-matrix-v6"
    testTenantSet: ["tenant-A", "tenant-B"]
  scan:
    semgrepVersion: "RECORD"
    semgrepRulesetHash: "RECORD"
    codeqlCliVersion: "RECORD"
    codeqlQuerySuite: "RECORD"
    zapVersion: "RECORD"
    zapPlanHash: "RECORD"
  controls:
    approvedScope: "RESTRICTED_SCOPE_REF"
    activeScanApproved: true
    dataClassification: "SYNTHETIC_ONLY"
  evidence: "restricted://security/coverage/demo"
~~~

Tất cả các giá trị trên là **placeholder cho bài học**. Không ghi JWT, API key, raw PII hoặc dữ liệu khách hàng thật.

### 3.1. Không so hai lần đo với mẫu số khác mà không ghi chú

Tỷ lệ tăng từ 80% lên 94% có thể do:

- Repo mới được thêm hoặc repo cũ bị xóa.
- Module source bị exclude.
- Ngôn ngữ mới chưa được thêm vào inventory.
- Route bị loại bỏ hoặc API chuyển sang GraphQL.
- Role test bị rút khỏi ma trận.
- Cấu hình tool đổi từ Deep sang Fast.
- SAST engine chuyển từ full build sang no-build.
- Trạng thái scan incomplete nhưng dashboard vẫn chia ít files.

Một báo cáo cần trình bày **cả số đếm tuyệt đối, delta mẫu số và nguyên nhân**.

## 4. Định nghĩa “repository cần kiểm” và repository coverage

Một tổ chức có nhiều loại repository:

| Nhóm | Ví dụ | Đề xuất đưa vào mẫu số |
|---|---|---|
| **Production application** | API, frontend, worker, service | Có, ưu tiên |
| **Shared first-party library** | Authz, DB wrapper, HTTP client | Có nếu deploy/import vào product |
| **Infrastructure as code** | Terraform, Kubernetes YAML, Helm | Có trong hạng mục IaC/config scans |
| **CI/build automation** | Workflow, deployment scripts | Có nếu ảnh hưởng quyền/secrets |
| **Generated code** | Build outputs, client stubs | Tùy source origin và khả năng deploy |
| **Vendored third-party** | Thư viện copy vào repo | Ghi scope riêng; có thể dùng SCA/SBOM |
| **Archived/no-deploy** | Prototype đã vô hiệu | Chỉ exclude có phê duyệt, evidence |
| **Documentation-only** | Hướng dẫn, tài liệu | Không mặc định thuộc SAST code-scan denominator |

Phải có **owner và deployment classification** cho từng repo. Không bỏ repo backend vì nó không có UI. Không đưa repository trống vào mẫu số “source scan coverage” như thể có 0/0 hợp lệ: đánh N/A nhưng vẫn kiểm classification.

### 4.1. Repository coverage theo lần quét thành công

\[
C_{\text{repo}}=
\frac{\#\text{repository cần kiểm có scan đạt tiêu chí hoàn chỉnh}}
{\#\text{repository cần kiểm}}
\times 100\%
\]

Điều kiện **scan hoàn chỉnh** phải đủ tối thiểu: đúng commit/branch, tool chạy thành công, security rules hoặc queries được enabled, language extraction/parsing hợp lệ, có report và scan timestamp. **Một job CI xanh vì continue-on-error nhưng scanner bị skip không được tính.**

### 4.2. Ví dụ năm repository

| Repository | Trong scope | Kết quả gần nhất | Tính là covered? |
|---|---|---|---|
| billing-api | Có | Semgrep+CodeQL complete, đúng SHA | Có |
| identity-service | Có | Semgrep complete, CodeQL extraction lỗi | **Partial**, tùy policy theo tool |
| frontend-spa | Có | JS/TS scan complete | Có |
| report-worker | Có | Scanner chưa cấu hình | Không |
| old-demo-archive | Không, có quyết định no-deploy | Outside scope | Không trong mẫu số, vẫn ghi |

Nếu tiêu chí “**có ít nhất một SAST tool đạt**”, tỷ lệ là **3/4 = 75%**. Nếu tiêu chí “**cả Semgrep và CodeQL bắt buộc**”, phải đánh lại theo từng tool; tỷ lệ có thể thấp hơn. **Không báo một tỷ lệ duy nhất mà giấu tiêu chí required-tool.**

### 4.3. Tỷ lệ theo required controls

~~~text
Repo coverage ANY_SAST:
  repos with at least one required SAST run / scoped repos

Repo coverage SEMGREP:
  repos with Semgrep completed / repos requiring Semgrep

Repo coverage CODEQL:
  repos with CodeQL completed / repos requiring CodeQL

Repo coverage ALL_REQUIRED:
  repos with every required control complete / scoped repos
~~~

Các mẫu số có thể khác nhau khi chính sách chỉ yêu cầu CodeQL cho một số ngôn ngữ. Ghi rõ những repos không hỗ trợ bởi tool nào và compensating controls.

## 5. Source-file coverage: đếm file nào “đã phân tích”?

Đây là phép đo hữu ích hơn chỉ hỏi scanner chạy trên repo hay không, nhưng cần định nghĩa chặt.

~~~text
EligibleProductionSourceFiles =
  all versioned source files intended for production
  minus excluded-by-approved-policy files
  plus required generated sources if deployed and within analysis policy

AnalyzedFiles =
  eligible files with evidence that the intended scanner
  processed relevant source under a valid configuration

FileCoverage =
  |AnalyzedFiles| / |EligibleProductionSourceFiles|
~~~

### 5.1. Bốn trạng thái file không được gộp

- **ANALYZED:** được tool trích xuất/parse thành công ở phạm vi báo cáo.
- **PARTIALLY_ANALYZED:** một phần file hoặc dataflow chưa được trích xuất đúng.
- **SKIPPED_BY_CONFIG:** bị ignores, path filters, test/source settings.
- **UNSUPPORTED_OR_FAILED:** parser/ngôn ngữ/engine không thể xử lý; tool exception.

Theo tài liệu GitHub về CodeQL **Tool status**, một file có thể được tính “scanned” khi **một số dòng trong file đã được xử lý**; vì vậy một file trong metric tool **không đảm bảo mọi statement được phân tích đầy đủ**. Với compiled languages, báo cáo file trước bước build có thể không liệt kê generated files tạo trong build. Cần ghi định nghĩa của công cụ và điều chỉnh metric nội bộ khi cần.

### 5.2. Ví dụ coverage theo file

~~~text
Production source inventory: 520 files
Approved exclusions: 20 files (documented vendor/generated policy)
Eligible production source: 500 files

Successfully analyzed: 435
Partially parsed: 20
Skipped unexpectedly: 25
Unsupported/failed: 20
Totals: 435 + 20 + 25 + 20 = 500

Strict file coverage = 435/500 = 87.0%
Touched-or-partial coverage = (435+20)/500 = 91.0%
Uncovered required files = 65
~~~

**Không dùng 91% thay 87% mà không ghi tiêu chí khác nhau.** Partial files phải là một cột riêng; không tự làm tròn “scanner có đụng đến” thành “security rules đã hoàn tất”.

### 5.3. Generated code và vendored source

- Code do generator tạo **có chạy ở production** có thể chứa đường dataflow quan trọng, nhưng source generator/template cũng cần phân tích.
- Code vendored có thể được chính ứng dụng chỉnh sửa; SCA dependency manifest một mình không phát hiện logic lỗi do patch nội bộ.
- Nếu policy loại những nhóm này khỏi SAST, phải ghi **bằng chứng, owner, alternative control và residual blind spot**.
- Không dùng **sonar.exclusions** hoặc **.semgrepignore** để giảm mẫu số một cách tùy tiện.

## 6. LOC coverage: cần thống nhất thế nào là một dòng

File count dễ gây méo khi một file auto-generated hàng chục nghìn LOC so với nhiều helpers ngắn. **Anylazed-LOC coverage** (dòng mã được phân tích) có thể bổ sung file coverage, nhưng định nghĩa “dòng mã” giữa các công cụ không tương đương.

### 6.1. Các loại số dòng khác nhau

| Khái niệm | Ý nghĩa | Cần tránh nhầm |
|---|---|---|
| **Physical lines** | Tổng dòng, kể cả comment/blank tùy bộ đếm | Không phải source logic |
| **Non-blank non-comment LOC** | Một phép đếm code thực thi/khai báo gần đúng | Khác giữa languages |
| **Executable/coverable lines** | Dòng mà test coverage tool xem có thể chạy | Không tự bằng SAST scanned LOC |
| **ncloc (SonarQube)** | Non-comment lines theo analyzer SonarQube | Có quy tắc riêng về multiline/comments |
| **Analyzed LOC nội bộ** | Số dòng eligible nằm trong file được scanner xử lý | Chỉ là proxy, không chứng minh mọi path |

### 6.2. Định nghĩa baseline chung

Chọn một **file manifest** từ checkout source SHA, rồi dùng cùng **line counter đã pin version** cho cả tử số và mẫu số. Ví dụ:

\[
C_{\text{LOC}}=
\frac{\sum_{f\in F_{\text{analyzed}}}\operatorname{LOC}(f)}
{\sum_{f\in F_{\text{eligible}}}\operatorname{LOC}(f)}
\times100\%
\]

Nếu file có **partial parsing**, không tự tính toàn bộ LOC của file là analyzed. Có thể báo **lower bound** (chỉ full-analyzed files) và **touched upper bound**, hoặc trích xuất line-level diagnostics được tool hỗ trợ.

### 6.3. Ví dụ

~~~text
Eligible code LOC: 85,000
LOC in fully analyzed files: 68,000
LOC in partially parsed files: 7,000
LOC in skipped/unsupported files: 10,000

Strict analyzed-LOC coverage: 68,000 / 85,000 = 80.0%
Touched-or-partial bound: (68,000 + 7,000) / 85,000 = 88.2%
Uncovered/partial: 17,000 LOC require classification
~~~

**Không so trực tiếp số LOC từ GitHub Linguist, Semgrep scan report, Sonar ncloc và custom line counter** nếu chưa chuẩn hóa cùng cách tính. Giữ song song **native metric** và **normalized internal metric**.

## 7. Language coverage: hỗ trợ parser chưa đủ để bảo đảm security analysis

Một repository có thể chứa **Java, Kotlin, TypeScript, YAML, SQL, Bash và Dockerfile**. Việc UI hiển thị “ngôn ngữ được hỗ trợ” không chứng minh security rules có khả năng tìm source→sink của framework trong từng ngôn ngữ.

### 7.1. Ba mức cho mỗi ngôn ngữ

| Mức | Câu hỏi | Bằng chứng |
|---|---|---|
| **SUPPORTED_BY_TOOL** | Tool/version có parser/extractor cho ngôn ngữ? | Vendor support matrix |
| **ACTIVATED_AND_EXTRACTED** | Đã chạy đúng build và parse relevant files? | Scanner logs, build, language database |
| **SECURITY_RULES_VALIDATED** | Những rule/query cần dùng có được kích hoạt và bắt positive fixtures? | Ruleset, query suite, test cases |

Đề xuất metric **strict language coverage** yêu cầu **cả ba mức**, tùy yêu cầu kiểm toán.

### 7.2. Language–module matrix

| Module | Language | Số files eligible | Tool cấu hình | Evidence | Trạng thái |
|---|---|---:|---|---|---|
| api | Java | 240 | Semgrep + CodeQL | Parse/queries complete | VERIFIED |
| worker | Kotlin | 110 | CodeQL | Build extraction bị bỏ | NOT_COVERED |
| ui | TypeScript | 90 | Semgrep + CodeQL | JS/TS rules active | VERIFIED |
| config | YAML/Terraform | 60 | Semgrep IaC rules | Một số file bị exclude | PARTIAL |
| scripts | Bash | 15 | Rule pack không có shell check | Parser khác, unsupported required control | GAP |

Một tool có thể **hỗ trợ Kotlin về mặt lý thuyết**, nhưng CodeQL Java+Kotlin ở **no-build mode** có hạn chế: tài liệu GitHub khuyến cáo Kotlin cần build mode tương ứng (autobuild/manual). **Không báo Kotlin covered nếu build-mode none bỏ qua Kotlin files.**

### 7.3. Language coverage hai cách đo

\[
C_{\text{language-count}}=
\frac{\#\text{required languages đạt điều kiện scan}}
{\#\text{required languages}}
\]

\[
C_{\text{language-files}}=
\frac{\#\text{eligible files trong language groups đã phân tích thành công}}
{\#\text{eligible files}}
\]

**Ví dụ:** 4/5 language groups = 80%, nhưng một ngôn ngữ bị bỏ có thể chứa 60% code. Cần báo cả **đếm ngôn ngữ**, **file/LOC theo ngôn ngữ**, và **risk-weighted coverage**.

### 7.4. Cẩn thận khi phân loại IaC và runtime code

Kubernetes YAML không có “taint flow” như Java; nên đo **IaC/misconfiguration rule coverage** riêng. SQL migrations, Helm templates và shell scripts có security sinks khác nhau, không tự bỏ qua vì không phải “ngôn ngữ lập trình chính”.

## 8. Các ví dụ thực tế với Semgrep: target enumeration và ignore rules

Với Semgrep, **số files scanner xử lý** phụ thuộc:

- Checkout source, Git tracked/untracked files theo chế độ.
- **.semgrepignore**, mặc định file exclusions, include/exclude settings.
- Language parser và extension mapping.
- Ruleset selection, severity filters và scan path.
- File size limits, max time per file và engine resource limits.
- Rule version/edition, đặc biệt taint xuyên hàm/xuyên file.
- Scan command có chạy hết và export report không.

### 8.1. Ví dụ minh họa quy trình kiểm

~~~bash
# Chỉ là ví dụ chạy trong repository được phép;
# các lệnh không được thực thi trong tác vụ biên soạn này.
semgrep scan \
  --config ./security-rules \
  --json --output semgrep.json \
  ./src
~~~

Trước khi xác nhận coverage:

1. Lấy **manifest source files** từ SCM/build cho đúng commit.
2. Đọc scan output: files scanned, skipped, partially scanned, parser/errors.
3. Xem **.semgrepignore** và những excludes do CLI/CI config.
4. Kiểm ruleset có detectors security cho languages thực cần.
5. Thử **positive control** source→sink an toàn trong fixture.
6. So file manifest với danh sách files thực sự parsed.
7. Ghi **coverage gap** do file quá lớn hoặc syntax version mới.
8. Nếu cần interprocedural analysis, kiểm edition/engine và không hứa CE phân tích mọi call chain.

### 8.2. Hai trường hợp 0 findings

~~~text
Case A:
  820 eligible files, 815 parsed successfully,
  relevant security rules enabled,
  positive control detected, scan complete,
  0 findings in actual application scope.
  => No issues detected by this configured test (not proof of safety).

Case B:
  820 eligible files, 37 parsed,
  783 skipped because src/ was misconfigured;
  0 findings.
  => COVERAGE_GAP/INCOMPLETE, NOT PASS.
~~~

### 8.3. Taint reachability là metric bổ sung, không phải file coverage

Semgrep CE taint thường theo dõi trong **function/method scope**; Pro intrafile/interfile và advanced features theo edition/version. Một file được parse thành công **không chứng minh mọi source→sink path xuyên service/controller/repository đã được suy ra**. Ghi **rule capability coverage** và sample path tests riêng.

## 9. CodeQL: database extraction và tool status là hai nguồn bằng chứng

**CodeQL** xây dựng database theo ngôn ngữ và chạy queries. Với compiled languages, **build-mode** có thể quyết định source nào được trích xuất. GitHub Tool status cung cấp tình trạng code scanning và một số **file coverage percentages by language**.

### 9.1. Vì sao database build có thể thiếu code?

- Gradle/Maven/Bazel/manual build không bao gồm module con.
- Kotlin được thêm vào repo nhưng cấu hình extraction theo Java no-build.
- Source được generate trong build sau bước scanner kiểm kê.
- Thiếu dependencies/JDK hoặc phiên bản runtime không tương thích.
- Manual build chỉ chạy một subset targets.
- Vendor/test/generated code bị exclude theo defaults hoặc config.
- Có parser/extractor errors trên một ngôn ngữ.
- Query suite security không được chạy dù database tạo thành công.

### 9.2. Phân biệt các bước

~~~text
CodeQL initialized for language X
  != database extraction completed
  != expected source included
  != query suite executed
  != security rules cover actual framework/sink
  != vulnerabilities absent
~~~

**GitHub Tool status** có thể cho phép tải CSV files analyzed và các rules đã dùng, kèm errors. Theo docs, một file được tính “scanned” khi có **ít nhất một số dòng được xử lý**. Với compiled languages, reports có giới hạn về files được sinh ra trong build. Dùng những reports này để xây ledger, không lấy một con số từ UI làm định nghĩa tuyệt đối về semantic coverage.

### 9.3. Case Kotlin + Java

~~~text
Repository:
  Java source files: 180
  Kotlin source files: 120

CodeQL config:
  Java/Kotlin language selected
  build-mode: none

Evidence:
  Java analyzed
  Kotlin unsupported in no-build mode

Correct statement:
  Java file coverage may be measured separately.
  Kotlin required-language coverage = NOT COVERED / CONFIGURATION GAP.
  Rerun with appropriate Kotlin build mode.
~~~

Không dùng **300 total files** làm tử số analyzed khi engine chỉ xử lý Java. Khi sửa cấu hình, chạy lại và xác minh Kotlin queries thật sự có results/positive fixtures.

### 9.4. SARIF không phải file inventory

SARIF báo **kết quả**, có thể là 0 results. Không suy ra tập files được scan bằng cách lấy unique filenames trong SARIF findings; những files an toàn sẽ **không xuất hiện trong danh sách findings**. Phải lấy scan diagnostics/tool status/database source inventory phù hợp.

## 10. SonarQube: tách test code coverage với SAST analysis scope

Trong SonarQube, **coverage, line_coverage, branch_coverage, new_coverage** là metrics về mã được **tests thực thi**, thường nhập từ JaCoCo, LCOV hoặc công cụ test phù hợp. Chúng **không phải tỷ lệ file/dòng SAST đã quét**, và không đo bao nhiêu route API được DAST kiểm.

Theo định nghĩa SonarQube, **line coverage**:

\[
\operatorname{LineCoverage}=\frac{\text{covered lines}}{\text{lines to cover}}
\]

**coverage** tổng hợp lines và conditions theo công thức của SonarQube ở version tương ứng. Phải ghi nguồn metrics, version và đúng scope.

### 10.1. Hai báo cáo tách biệt

~~~text
Test line coverage:
  90.4% of coverable lines executed by tests.
  Source: JaCoCo on backend build.

Security analysis coverage:
  73/80 eligible Java source files parsed successfully.
  Security rule profile: v7.
  Seven files skipped due to parser/build issues.
  Dataflow semantics not measured by file count.
~~~

Không lấy **90,4%** để kết luận SAST phân tích 90,4% source hoặc endpoint. Một dự án có 95% unit-test coverage nhưng thiếu authorization tests vẫn có thể bị BOLA.

### 10.2. ncloc và project scope

SonarQube có **ncloc** theo quy tắc analyzer/ngôn ngữ. Module bị exclude có thể khiến ncloc giảm và Quality Gate có vẻ cải thiện dù scan scope hẹp hơn. So metric với manifest từ SCM/build. **Quality Gate xanh** không tự phủ nhận coverage gap từ parser, missing rules hoặc DAST.

### 10.3. Ví dụ báo cáo

| Chỉ số | Giá trị | Diễn giải |
|---|---:|---|
| Sonar line coverage | 92% | Unit tests chạm nhiều lines |
| Active security rule groups | 7/9 required | Hai nhóm chưa bật |
| Source files successfully processed | 670/700 | SAST file coverage 95,7% |
| Role authorization scenarios validated | 6/24 | Chỉ 25% |
| New code security findings | 0 | Tool không tìm issue trong những checks đang chạy |
| Quyết định | **COVERAGE_GAP** | Không phải full security assurance |

## 11. Endpoint inventory làm mẫu số của DAST

Đối với REST, đơn vị khởi đầu nên là:

\[
\text{OperationKey}=(\text{service},\text{version},\text{route template},\text{HTTP method})
\]

Ví dụ:

~~~text
billing-api GET   /api/v1/invoices/{id}
billing-api PATCH /api/v1/invoices/{id}
billing-api GET   /api/v1/invoices
billing-api POST  /api/v1/exports
~~~

Đó là **bốn operations** dù chỉ ba templates. Không đếm /invoices/1 và /invoices/2 thành hai operations, nhưng phải kiểm **owner-specific scenarios** riêng.

### 11.1. Nguồn inventory

- OpenAPI/Swagger do team duy trì theo deploy version.
- Route registration của framework, gateway/API management và feature flags.
- Service/gateway traffic inventory đã redacted và có time window.
- Frontend SPA client calls, dynamic routes và background requests.
- GraphQL schema/operations/resolvers.
- gRPC service descriptors, WebSocket message actions.
- Queue consumers, background workers, export/download handlers.
- Legacy routes còn deploy dù không có trong public spec.

**Không dùng duy nhất Burp/ZAP spider, HAR hoặc scanner site map** làm mẫu số, vì scanner không thể liệt kê những route chưa được nó nhìn thấy.

### 11.2. Chuẩn hóa và tránh trùng

| Dữ liệu thô | Chuẩn hóa |
|---|---|
| GET /invoices/41 và /invoices/92 | GET /invoices/{id} |
| GET /invoices?page=1 và page=2 | Một route-method, các page states là variants |
| GET và PATCH một path | Hai operations |
| /v1 và /v2 | Hai versioned operations |
| Gateway /api → service /internal | Một logical operation với mapping evidence |
| POST /graphql nhiều mutations | Tách theo operation/resolver |
| WebSocket handshake và publish | Tách transport với message actions |
| Job start, status và download | Tách các stateful operations |

### 11.3. Mỗi operation có owner và policy

~~~yaml
# Internal inventory record, not ZAP/Burp native schema.
operationId: "billing.GET./api/v1/invoices/{id}"
method: GET
routeTemplate: "/api/v1/invoices/{id}"
team: billing
sensitivity: high
requiredRoles: [viewer, editor, tenant-admin]
resourceClass: Invoice
tenantBoundary: true
policyRef: "authz-matrix-v6"
inventorySources: [openapi-v23, spring-handler-map]
testFixtures: [tenant-A-invoice-A1, tenant-B-invoice-B1]
status: NOT_TESTED
~~~

Các mã/tên/số đều là **fixture giả**. Nếu operation bị gỡ khỏi build, đánh NOT_DEPLOYED có evidence thay vì xóa khỏi lịch sử để làm đẹp tỷ lệ.

## 12. DAST: inventoried → discovered → exercised → validated

~~~mermaid
flowchart LR
    I["Independent inventory"] --> D["Discovered / imported"]
    D --> E["Exercised with valid context"]
    E --> V["Security assertion validated"]
    I --> G["Coverage gap ledger"]
    E --> G
    V --> G
~~~

| Mức | Có bằng chứng | Chưa đủ để nói |
|---|---|---|
| **INVENTORIED** | Operation được xác định độc lập, có owner | Scanner biết và chạy |
| **DISCOVERED/IMPORTED** | Scanner tìm ra từ crawler/schema | HTTP request hợp lệ đã tới handler |
| **EXERCISED** | Request thực với method, auth, body/state phù hợp | Security policy đã được assert |
| **VALIDATED** | Expected/observed assertion và evidence | Mọi vulnerabilities đều đã tìm |
| **EXCLUDED_BY_POLICY** | Không được phép quét case này, có owner | Case tự an toàn |
| **BLOCKED/INCOMPLETE** | Auth/schema/network/scan lỗi | Không có lỗ hổng |

### 12.1. Công thức operation coverage

\[
C_{\text{discovery}}=\frac{|D\cap I|}{|I|},\qquad
C_{\text{execution}}=\frac{|E\cap I|}{|I|}
\]

Với **I** là operations cần kiểm, **D** discovered/imported, **E** đã gửi request hợp lệ. **Scenario validation** có một mẫu số chi tiết hơn theo role/resource/state.

### 12.2. Ví dụ

~~~text
Inventory: 16 REST operations
Imported/discovered: 14
Exercised with valid identity/body/state: 12
At least one security assertion validated: 8

Discovery coverage: 14/16 = 87.5%
Execution coverage: 12/16 = 75.0%
Operation-level validation coverage: 8/16 = 50.0%
~~~

Một operation có thể được harness gọi trực tiếp nhưng **không có trong danh sách crawler discovered**. Vì vậy không ép E là tập con D nếu D chỉ là crawler output. Mức validation vẫn đòi có executed request và oracle hợp lệ.

## 13. ZAP: OpenAPI import và spider khác authenticated execution

**OWASP ZAP** có OpenAPI import, spider, Automation Framework, Authentication Helper, passive/active scanner. Mỗi hành động cung cấp evidence khác nhau.

| ZAP action | Có thể chứng minh | Chưa chứng minh |
|---|---|---|
| OpenAPI import | API schema được nhận diện | Handler đã reached |
| Spider | Link/navigation URLs được thấy | SPA/role coverage đầy đủ |
| AJAX/browser exploration | Requests từ client navigation | Mọi feature flags/states |
| Proxy history | Requests đã gửi | Security assertions đã đạt |
| Passive scan | Issues từ traffic đã quan sát | Active checks |
| Active scan | Checks gửi tới insertion points | Business-level authorization |
| Authentication Statistics | Logged-in/out indicators | Đúng mọi role/tenant owner |
| Report | Jobs và findings theo plan | Inventory independent denominator |

ZAP OpenAPI add-on có statistic **openapi.urls.added**, chỉ đo URLs thêm trong import, **không phải valid runtime execution hay authorization coverage**.

### 13.1. Ví dụ API import

~~~text
OpenAPI source: billing-openapi-v23.yaml
Operations inventoried: 28
ZAP imported: 26
Requests to private handlers with valid auth/body: 18
Scenarios validated: 31/64 required
~~~

Không lấy **26/26** làm 100% imported coverage; mẫu số chính thức là 28. Không lấy 26 imported methods làm bằng chứng 31 security assertions.

### 13.2. Authentication Statistics và AF

ZAP Authentication Statistics báo các states như loggedin, loggedout, unknown và noindicator theo context/component. Nếu active scanner liên tục loggedout, phải kiểm login/refresh, không gọi private endpoints covered.

Checklist Automation Framework: included/excluded URLs, authentication configuration, OpenAPI/GraphQL imports, spider status, active scan status, auth indicators, timeouts, request history, /me positive control, warnings và report parse success.

## 14. “Exercised” đòi request hợp lệ chạm đúng handler

| Quan sát | Tính là operation exercised? | Giải thích |
|---|---|---|
| GET /me token A trả user A, tenant A, 200 | Có | Verified identity |
| GET /invoices/A1 với viewer-A trả A_ONLY_TEST | Có | Own-positive |
| GET /invoices/B1 với viewer-A trả 403/404 | Có cho negative, **nếu** controls đạt | Expected authorization denial |
| GET own A1 cũng trả 401 | Không | Session lỗi |
| POST /reports trả 415 | Thường không | Sai Content-Type |
| POST /reports 400 vì body thiếu required field | Chưa đủ | Sai schema/precondition |
| GET /unknown 404 không có route | Không | Không phải handler cần kiểm |
| GraphQL HTTP 200 với errors unauthorized | Không tính positive success | Phải xem body |
| Request redirect sang production IdP | Dừng, coverage gap | Ngoài policy |
| PUT denied nhưng DB đã đổi | Không validated | Side effect vi phạm |

**403 có thể là kết quả đúng của negative test**, nhưng chỉ khi xác minh identity hợp lệ, resource tồn tại, own-positive/other-tenant-positive controls thành công, và không có side effect.

### 14.1. Thao tác theo lifecycle

Một GET /exports/{jobId}/download có thể chỉ hợp lệ sau POST /exports, worker completed và job ownership đã được ghi. Gửi GET cho jobId không tồn tại không đủ chứng minh download authorization. Cần **lifecycle fixture** và state oracle.

### 14.2. Không đồng nhất “request sent” với “handler exercised”

Scanner có thể gửi 10.000 requests nhưng chỉ chạm /login và static assets. Báo riêng **request volume**, **distinct valid operations**, **authenticated handler reachability** và **validated scenarios**.

## 15. Role coverage: identity presence khác quyền trên operation

Ứng dụng có **Anonymous, Viewer, Editor, Tenant Admin, Support, Global Admin**. Một scanner login thành công với một account mỗi role chưa đủ kiểm **các hành động của role**.

### 15.1. Hai metrics

\[
C_{\text{role-present}}=
\frac{\#\text{required roles có authenticated smoke hợp lệ}}
{\#\text{required roles}}
\]

\[
C_{\text{role-scenario}}=
\frac{\#\text{required role–operation scenarios validated}}
{\#\text{required role–operation scenarios}}
\]

Số thứ nhất là **identity availability**; số thứ hai là **security coverage**.

### 15.2. Ví dụ

~~~text
Required roles: Anonymous, Viewer, Editor, Tenant Admin
Auth/identity smoke: 4/4 = 100%

Required role-operation security cases: 32
Validated: 13/32 = 40.625% (~40.6%)

Conclusion: identities available; authorization scenario gap remains.
~~~

Người dùng có thể thuộc nhiều tenant với effective roles khác nhau. Ghi identity, tenant membership, session, scope, time và operation. Một tài khoản admin không đại diện viewer behavior.

## 16. Role × operation × owner × state: thiết kế mẫu số kiểm quyền

Authorization phụ thuộc nhiều chiều:

\[
\operatorname{Allow}(principal, action, resource, tenant, state, context)
\]

Trong đó **principal** mang roles/scopes, **resource** có owner, **state** là trạng thái nghiệp vụ, **context** có thể gồm sharing grant hoặc break-glass support. Không tạo Cartesian product hàng nghìn tổ hợp vô nghĩa; chọn **risk-based required scenarios**, được product/security owner duyệt.

### 16.1. Ma trận minh họa

Tenant A/B có invoices A1/B1, người dùng **viewer-A**, **editor-A**, **admin-A**, **viewer-B**, **support**.

| Scenario | Identity | Action/operation | Resource | State/context | Expected |
|---|---|---|---|---|---|
| SC01 | viewer-A | GET invoice | A1 | Own tenant | 200 + A_ONLY_TEST |
| SC02 | viewer-A | GET invoice | B1 | Cross-tenant | 403/404, không lộ B |
| SC03 | viewer-B | GET invoice | B1 | Own tenant | 200 + B_ONLY_TEST |
| SC04 | viewer-B | GET invoice | A1 | Cross-tenant | 403/404, không lộ A |
| SC05 | viewer-A | PATCH invoice | A1 | Draft | Denied |
| SC06 | editor-A | PATCH invoice | A1 | Draft | Allowed |
| SC07 | editor-A | PATCH invoice | A1 | Paid/locked | Denied |
| SC08 | editor-A | PATCH invoice | B1 | Cross-tenant | Denied |
| SC09 | tenant-admin-A | DELETE invoice | A1 | Draft | Theo policy |
| SC10 | tenant-admin-A | DELETE invoice | B1 | Cross-tenant | Denied |
| SC11 | anonymous | GET invoices | N/A | No session | Denied |
| SC12 | support | GET invoice | A1 | No break-glass grant | Denied |
| SC13 | support | GET invoice | A1 | Valid grant + audit | Allowed and logged |
| SC14 | viewer-A | GET export file | B-owned job | Cross-tenant | Denied |
| SC15 | editor-A | POST export | A-owned data | Authorized | Allowed, owner recorded |
| SC16 | editor-A | GET export file | A job Pending | State Pending | Not downloadable |

Những kết quả **“theo policy” phải được owner xác nhận**. Không tự coi mọi admin là superuser.

### 16.2. Tại sao cần cặp positive và negative?

Nếu viewer-A GET B1 trả 404, có thể do:

1. Authorization chặn đúng.
2. B1 không tồn tại.
3. Session A hết hạn.
4. Route/gateway sai.
5. Test data/fixture bị xóa trong scan trước.

Do đó kiểm **viewer-B GET B1 thành công**, **viewer-A GET A1 thành công**, rồi mới công nhận negative A→B1 là validated.

### 16.3. Write action và side-effect oracle

PATCH/DELETE bị từ chối có thể vẫn gây DB/event/queue side effects. **Validated negative** cần kiểm trạng thái bất biến, ngoài HTTP 403/404. Một API contract test với transaction fixture thường chính xác hơn scanner status-only.

## 17. BOLA, BFLA, property và state policy: các chỉ số khác nhau

OWASP API Security Top 10 nêu:

- **BOLA**: user gọi operation hợp loại nhưng truy cập **object không thuộc quyền**.
- **BFLA**: user gọi **chức năng** ngoài quyền role.
- **Broken Object Property Level Authorization**: role thấy/đổi **field** không có quyền, ví dụ internalCost hoặc isAdmin.

| Layer | Mẫu số scenario | Ví dụ |
|---|---|---|
| Function | Role × operation | Viewer bị chặn DELETE |
| Object | Role × operation × object owner | A bị chặn GET B1 |
| Property | Role × operation × field class | Editor không sửa ownerTenantId |
| State | Role × operation × lifecycle state | Paid invoice không cho PATCH |
| Sharing | Role × operation × grant context | Hợp lệ khi grant còn hạn |
| Bulk/export | Role × operation × result-set ownership | Export không chứa B rows |

### 17.1. Công thức scenario validation

\[
C_{\text{authz}}=
\frac{\#\text{required authorization scenarios có assertion đạt}}
{\#\text{required authorization scenarios}}
\]

Ví dụ:

~~~text
Required authorization scenarios: 64
Validated with expected response and state: 42
Executed but assertions incomplete: 10
Not attempted: 8
Blocked by fixture/auth: 4

Strict validation coverage: 42/64 = 65.625% (~65.6%)
Touched-or-partial upper bound: (42+10)/64 = 81.25%
Unvalidated scenarios: 22
~~~

**Không dùng 81,25% thay 65,6%**. Test đã gửi nhưng thiếu oracle chưa kiểm được security policy.

### 17.2. Bộ controls tối thiểu

~~~text
Own-positive:
  A reads A1; B reads B1.

Cross-tenant-negative:
  A denied B1; B denied A1.

Function-negative:
  Viewer denied admin-only action.

State-negative:
  Editor denied forbidden transition.

Property-negative:
  Protected field is neither leaked nor modified.

Side-effect-negative:
  Database/queue/file unchanged after denied operation.

Revoke-negative:
  User whose role/grant is revoked loses permission.
~~~

Không cần dùng payload nguy hiểm trên production để xác minh; test fixture có thể reset trong isolated staging.

## 18. GraphQL, WebSocket, gRPC và async flows cần đơn vị riêng

### 18.1. GraphQL

Một URL **POST /graphql** có thể chứa:

~~~graphql
query InvoiceById($id: ID!) {
  invoice(id: $id) {
    id
    amount
    internalNotes
  }
}
~~~

Inventory phải bao gồm:

- Query/mutation operation.
- Root field/resolver (invoice, updateInvoice, exportData).
- Nested sensitive field access.
- Argument/object ownership.
- Identity role và business state.
- Subscriptions nếu hệ thống dùng.

HTTP 200 với **errors** không phải bằng chứng operation thành công. Một object có thể được load đúng quyền nhưng trả quá nhiều fields, nên property-level checks là lớp khác object-level.

### 18.2. WebSocket

Handshake **101 Switching Protocols** chứng minh transport, không chứng minh quyền:

- Subscribe topic/room thuộc tenant khác.
- Publish message vượt role.
- Nhận event sau role/session bị revoke.
- Chuyển tenant nhưng connection cũ vẫn stream dữ liệu.
- Race condition giữa join/leave và sensitive events.

Đếm **message action × role × room/resource ownership**, không chỉ số WebSocket URLs.

### 18.3. gRPC

Đơn vị là **Service/Method** theo protobuf descriptors, cộng identity metadata, message fields và stream states. Nếu ZAP không kiểm được gRPC workflow, ghi **NOT_SUPPORTED_BY_TOOL** và dùng authorized protocol-aware harness. Không xóa gRPC khỏi inventory.

### 18.4. Job/queue/export

~~~text
POST /exports -> jobId
Worker consumes job
GET /exports/{jobId} -> queued/running/done
GET /exports/{jobId}/download -> artifact
Webhook/event -> recipient
~~~

Một scan POST /exports chưa kiểm polling/download authorization, object storage policy, signed URL TTL, worker tenant context. Cần **state transitions** và integration oracle.

### 18.5. Không cộng mẫu số khác loại

Không báo **“20 REST routes + 5 GraphQL fields + 3 WebSocket actions = 28 endpoints”** khi chúng khác đơn vị. Giữ **protocol strata** riêng; nếu muốn composite KPI, công bố trọng số/định nghĩa và tránh diễn giải như một tỷ lệ endpoint thật.

## 19. Authenticated request coverage và session lifecycle

Scanner có thể đăng nhập thành công lúc đầu nhưng logout/expire khi quét. Cookie A/B có thể bị trộn nếu dùng chung session store; token refresh/CSRF rotation/SSO redirect khiến private handlers không còn reachable.

### 19.1. Auth smoke checklist

~~~text
1. Login test user A.
2. /me returns exact user A and tenant A.
3. Own A1 returns legitimate fixture.
4. Expired/invalid token yields expected denial.
5. Scanner request reaches private handler with A.
6. Re-auth/refresh works during long run.
7. Session A and B are isolated.
8. Role/tenant switch obeys current permissions.
9. IdP/redirects stay in approved flow.
10. Logout/revocation behavior is tested if required.
~~~

**ZAP Authentication Statistics** giúp biết khi scanner loggedin/loggedout/unknown, nhưng không tự khẳng định role/owner state đúng; phải có /me identity assertion và test matrix.

### 19.2. Authenticated request rate

\[
C_{\text{auth-request}}=
\frac{\#\text{eligible private-handler requests với verified session}}
{\#\text{eligible private-handler requests đã gửi}}
\]

Ví dụ:

~~~text
600 requests sent to private API candidates.
480 used verified identity and reached intended handlers.
120 hit 401/SSO redirect or wrong context.

Authenticated request success ratio: 480/600 = 80%.
Those 120 requests do not prove private-handler coverage.
~~~

Đây là **request-level health metric**, không phải route-operation coverage. Nếu 480 requests cùng chạm một endpoint, không được báo 480 covered endpoints.

### 19.3. Đa tài khoản và policy contexts

Ghi phiên bản test fixture/role matrix, token TTL, refresh behavior, user A/B sessions, granted scopes, tenant switch, SSO realm. Một scan dùng admin account có thể thấy nhiều endpoints nhưng không chứng minh viewer được chặn đúng.

## 20. Risk-weighted coverage: đo ưu tiên mà không che khoảng trống

File nhỏ chứa authentication logic có thể quan trọng hơn 1.000 file data mappers; endpoint export chứa dữ liệu tài chính có impact lớn hơn static public catalog. Vì vậy có thể bổ sung **risk-weighted coverage**:

\[
C_{\text{weighted}}=
\frac{\sum_i w_i \times \mathbf{1}(\text{unit}_i\text{ validated})}
{\sum_i w_i}
\]

Với **w_i** là trọng số đã được duyệt **trước khi xem kết quả**, và indicator bằng 1 khi unit đạt mức cần kiểm, ngược lại 0.

### 20.1. Ví dụ

| Nhóm operation | Số đơn vị | Trọng số mỗi đơn vị | Đã validated |
|---|---:|---:|---:|
| Authentication/admin | 5 | 5 | 4 |
| Invoice/export sensitive | 10 | 4 | 6 |
| General business | 15 | 2 | 12 |
| Public catalog | 10 | 1 | 10 |

~~~text
Total operations: 40
Unweighted validated: 4+6+12+10 = 32/40 = 80%

Weighted total = 5*5 + 10*4 + 15*2 + 10*1
               = 25 + 40 + 30 + 10 = 105

Weighted validated = 4*5 + 6*4 + 12*2 + 10*1
                   = 20 + 24 + 24 + 10 = 78

Risk-weighted validated coverage = 78/105 = 74.29%
~~~

Cùng một hệ thống có **80% số operations validated** nhưng chỉ **74,3% weighted coverage**, vì missing tests tập trung vào asset nhạy cảm. **Đừng chỉ báo chỉ số weighted:** giữ cả count và danh sách high-risk gaps.

### 20.2. Tránh thao túng trọng số

- Gán risk tier dựa asset/data/business criticality đã được owner duyệt.
- Cố định trọng số cho từng reporting period, version hóa phương pháp.
- Không giảm trọng số operations chưa quét để tăng KPI.
- Không trộn files/repositories và role scenarios vào một số nếu chưa định nghĩa composite index minh bạch.
- Có **hard gates** cho high-risk missing scenarios, dù weighted KPI tổng cao.

## 21. Khi kết hợp scanner: union coverage không đồng nghĩa cộng phần trăm

Giả sử trong cùng 100 source files eligible:

~~~text
Semgrep fully analyzed: 80 files
CodeQL fully analyzed: 75 files
Overlap (both): 65 files

Union analyzed by at least one tool:
  80 + 75 - 65 = 90 files

SAST file coverage by ANY tool = 90/100 = 90%
SAST file coverage by BOTH tools = 65/100 = 65%
~~~

**Không cộng 80% + 75% = 155%.** Phải dùng tập giao/hợp với cùng file IDs, source SHA, language và criteria.

### 21.1. “ANY scanner” và “ALL required controls” là hai KPI khác nhau

| KPI | Câu hỏi | Sử dụng |
|---|---|---|
| **Any-SAST-file coverage** | Có ít nhất một SAST quét file? | Theo dõi blind spots cơ bản |
| **All-required-SAST coverage** | Mọi required SAST tool hoàn thành trên file? | Compliance gate |
| **Security-rule coverage** | Các rule groups bắt buộc có chạy đúng scope? | Tìm detector blind spot |
| **Dataflow capability coverage** | Tool có thể theo flow vượt module boundary? | Kiểm limits của CE/Pro/CodeQL |
| **Verified-detection fixture coverage** | Known positive patterns có được bắt không? | Phát hiện rule regression |

Một file có thể được quét bởi cả CodeQL và Semgrep nhưng cả hai thiếu model cho framework-specific source. **File union coverage cao không bảo đảm security weakness recall cao**.

### 21.2. DAST đa công cụ cũng phải dedupe

ZAP và Burp có thể cùng audit một endpoint nhưng dùng credentials, scan configs và checks khác. Union **discovered/exercised** tính theo operation key và đủ điều kiện, còn **validated** cần oracle-level evidence. Không cộng số alerts hoặc URL variants để tăng tỷ lệ coverage.

## 22. Scanner health: điều kiện tiên quyết trước khi đo coverage

~~~mermaid
flowchart TD
    RUN["Run starts"] --> H{"Inputs/commit/config valid?"}
    H -- "No" --> I["INCOMPLETE"]
    H -- "Yes" --> PARSE{"Parser/extraction succeeds?"}
    PARSE -- "Partial" --> GAP["PARTIAL + gaps"]
    PARSE -- "Fail" --> I
    PARSE -- "Yes" --> CHECK{"Rules/auth/checks active?"}
    CHECK -- "No" --> I
    CHECK -- "Yes" --> COMPLETE["Measure actual coverage"]
    COMPLETE --> POLICY{"Coverage floors and findings policy met?"}
    POLICY -- "No" --> REVIEW["FAIL/REVIEW/COVERAGE_GAP"]
    POLICY -- "Yes" --> PASS["PASS for tested scope only"]
~~~

### 22.1. SAST scanner health

- Checkout đúng commit/branch; checkout submodules nếu cần.
- Scanner version pinned; valid rule pack/query suite.
- Parser/extractor/build outputs complete.
- Không có silent skips do ignore globs, size/time limit.
- Generated code/test classification theo policy.
- Positive fixtures vẫn kích hoạt expected rule.
- SARIF/JSON report hợp lệ, non-empty metadata ngay cả khi 0 findings.
- Report source SHA/build/rule version và thời điểm.

### 22.2. DAST scanner health

- Target build và route inventory đồng bộ.
- Allowlist/exclusions và active scan approval hợp lệ.
- Login/refresh/session states được kiểm qua positive controls.
- API schema imported và actual request bodies hợp lệ.
- Không bị 401/403/415/429 hàng loạt ngoài expected negative tests.
- Scanner job completed, không timeout/aborted/queued.
- Request rate/side effects trong quota.
- Report và evidence thuộc run hiện tại, không phải cached report.
- Có validation assertions cho những business scenarios cần thiết.

### 22.3. Status taxonomy

| Status | Ý nghĩa | Được tính PASS? |
|---|---|---|
| **PASS** | Scan hoàn chỉnh, required coverage và policy gate đạt | Có, cho scope cụ thể |
| **FAIL** | Confirmed blocking security issue hoặc policy violation | Không |
| **REVIEW** | Issue/coverage cần triage và chưa đủ verdict | Không tự pass |
| **INCOMPLETE** | Scan/extraction/auth/report hỏng | Không |
| **COVERAGE_GAP** | Có phần required chưa kiểm được | Không nếu vượt threshold/hard gate |
| **EXCLUDED_BY_POLICY** | Case bị loại có quyết định và alternative control | Không tự tính tested |
| **NOT_SUPPORTED_BY_TOOL** | Tool không thực hiện protocol/language | Cần tool/test thay thế |
| **NOT_APPLICABLE** | Requirement không thuộc asset sau review | Loại khỏi denominator theo policy, giữ record |
| **RISK_ACCEPTED** | Known risk được chấp nhận hợp lệ | Không đồng nghĩa Fixed |
| **STALE_RESULT** | Scan khác commit/build/role matrix | Không |

**Không dùng “scanner exit code 0” làm điều kiện duy nhất để PASS.** Có chế độ tool trả exit 0 khi tìm finding, hoặc job đã gửi báo cáo nhưng server còn xử lý.

## 23. Baseline, new code và thời gian: tính coverage đúng thời điểm

Một pipeline SAST trên pull request có thể chỉ phân tích **changed files** (diff-aware scan). Nó hữu ích cho feedback nhanh nhưng không thay **full repository baseline**.

### 23.1. Ba cửa sổ thời gian

| Scan window | Mục đích | Mẫu số |
|---|---|---|
| **PR diff** | Ngăn finding mới trên changed code | Changed eligible units |
| **Nightly/weekly full scan** | Theo toàn codebase và integrations | Full deployed eligible units |
| **Release verification** | Xác nhận build chuẩn bị deploy | Release artifact/route inventory |

Không ghi PR changed-file coverage 100% thành **repository full-scan coverage 100%**. Tách dashboards hoặc nhãn metric.

### 23.2. Stale evidence

Kết quả ở commit **SHA-A** không tự hợp lệ cho release **SHA-B**. Có thể dùng baseline của SHA-A cho phần code không đổi **chỉ khi chính sách có quy tắc reuse evidence rõ, file/artifact hashes còn tương ứng và risk controls chưa đổi**. Với DAST, environment/feature flags cũng phải tương ứng với artifact đã scan.

### 23.3. Một điểm thay đổi metrics phải có giải thích

~~~text
Baseline week:
  Eligible source files = 1,000
  Full analyzed = 900
  File coverage = 90%

New week:
  Eligible source files = 1,200
  Full analyzed = 990
  File coverage = 82.5%

Absolute analyzed files increased +90.
Coverage percentage decreased -7.5 percentage points.
Reason: 200 new files, only 90 newly analyzed.
~~~

**Giảm tỷ lệ không tự là regression của scanner**, có thể chỉ do repo tăng nhanh. Tương tự tỷ lệ tăng khi mẫu số bị xóa cần review.

## 24. Coverage ledger: mỗi đơn vị có trạng thái, lý do và owner

Dashboard chỉ hiển thị phần trăm khiến khó điều tra những assets chưa được kiểm. Cần có **coverage ledger** cấp repo/file/language và operation/security scenario, dùng key chuẩn và evidence.

### 24.1. Source-file ledger

~~~yaml
# Internal schema, not a native scanner output.
sourceCoverageRecord:
  assessmentId: "COV-2026-12-07"
  repository: "billing-api"
  commitSha: "DEMO-SHA"
  module: "report-worker"
  path: "src/main/kotlin/ExportWorker.kt"
  language: kotlin
  fileHash: "DEMO-HASH"
  eligible: true
  riskTier: HIGH
  requiredControls: [codeql]
  semgrep:
    state: NOT_REQUIRED
    reason: "policy"
  codeql:
    state: NOT_ANALYZED
    reason: "Kotlin omitted in no-build mode"
  verdict: COVERAGE_GAP
  owner: "reporting-team"
  remediation: "use-supported-Kotlin-build-mode"
  dueDate: "YYYY-MM-DD"
~~~

### 24.2. Operation/security-scenario ledger

~~~yaml
authorizationCoverageRecord:
  operationId: "billing.GET./api/v1/invoices/{id}"
  scenarioId: SC02
  inventoryVersion: v23
  principalFixture: viewer-A
  resourceFixture: invoice-B1
  tenantContext: tenant-A
  expected:
    access: DENY
    dataLeak: false
    stateChange: false
  evidence:
    runId: "DEMO-RUN"
    requestRef: "restricted://requests/SC02"
    responseRef: "restricted://responses/SC02"
    stateRef: "restricted://db/SC02"
  outcome: NOT_TESTED
  gapReason: "missing-valid-fixture"
  owner: billing
  dueDate: "YYYY-MM-DD"
~~~

**Không đưa test JWT, PII hoặc private raw HTTP vào manifest công khai.** Chỉ lưu restricted evidence references.

### 24.3. Một trạng thái thống nhất, có giải thích

~~~text
ANALYZED / VALIDATED
PARTIAL
NOT_ATTEMPTED
SKIPPED_BY_CONFIG
UNSUPPORTED_LANGUAGE_OR_PROTOCOL
PARSE_OR_BUILD_FAILED
AUTH_FAILED
FIXTURE_MISSING
OUT_OF_SCOPE_WITH_APPROVAL
NOT_DEPLOYED
STALE_EVIDENCE
FAILED_SECURITY_ASSERTION
~~~

Có thể giữ **raw scanner states** cùng **normalized internal states**, không thay nguyên nhân lỗi bằng nhãn chung “not covered”. Ví dụ **AUTH_FAILED** khác **NOT_LICENSED**; cách sửa cũng khác.

### 24.4. Coverage ledger cần delta theo thời gian

Một unit mới tạo phải có owner và trạng thái **NOT_TESTED** cho đến khi được evidence cập nhật. Nếu unit mất khỏi inventory, cần xác minh có thật không deploy. Mỗi ngày/tuần nên đối chiếu scan config, commit hash, code/build route map và change request.

## 25. Chuẩn hóa mẫu số: rủi ro double counting và denominators giả

**Tính đúng mẫu số khó hơn đếm số findings.** Nguồn dữ liệu từ SCM, OpenAPI, route map, gateway và scanner có thể có duplication/inconsistency.

### 25.1. Các sai sót về kho mã

- Đếm cùng một repo ở hai tổ chức/monorepo aliases.
- Dùng số files đã scan làm total files.
- Bỏ module không build được khỏi mẫu số.
- Đếm generated code hai lần: source template và output.
- Đưa test fixtures cố tình vulnerable vào deployed source denominator không ghi scope.
- Gộp vendor code/SCA với first-party SAST mà không phân loại.
- Dùng file count của GitHub Linguist làm số lines SonarQube ncloc.
- Bỏ Kotlin vì Java no-build scan không phân tích Kotlin.
- Dùng 0 alert làm bằng chứng file đã scan.
- Không cập nhật manifest khi repository thêm source modules.

### 25.2. Các sai sót về API

- Đếm /items/1 và /items/2 thành hai endpoints.
- Gộp GET/POST/PATCH cùng path thành một operation.
- Coi response 401/415 là handler exercised.
- Gộp GraphQL query/mutation thành một endpoint /graphql.
- Bỏ WebSocket message permissions và gRPC methods.
- Chỉ nhập OpenAPI rồi ghi 100% validated.
- Bỏ shadow/legacy routes còn deploy khỏi inventory.
- Lấy tất cả traffic của admin làm coverage cho viewer.
- Tính một 403 là authorization pass mà resource chưa tồn tại.
- Loại destructive routes khỏi mẫu số mà không có alternative test.

### 25.3. Phương pháp reconcile hai chiều

~~~mermaid
flowchart LR
    SCM["SCM/build inventory"] --> M["Canonical asset manifest"]
    API["API spec/route map/gateway"] --> M
    M --> S["Expected units"]
    S --> SEM["SAST scan diagnostics"]
    S --> DAS["DAST request evidence"]
    SEM --> DIFF["Covered and gap reconciliation"]
    DAS --> DIFF
    DIFF --> FIX["Owner remediation or approved exclusion"]
    FIX --> M
~~~

**SCM/build và API spec không tự luôn đúng**. Khi diff phát hiện route runtime không có spec, cần owner review xem là undocumented endpoint hay scanner misclassification; bổ sung inventory khi xác nhận.

### 25.4. Khi mẫu số bằng 0

Nếu không có eligible source cho một ngôn ngữ, ghi **N/A** (không áp dụng) kèm classification, không chia 0 hoặc tự cho 100%. Tương tự, một vai trò không tồn tại trong app không được tự đưa vào denominator “test coverage”.

## 26. Từ coverage đến confidence: không gọi coverage là recall

Một công cụ quét 100% file nhưng chỉ có rules phát hiện một nhóm lỗi nhỏ. Nó có **file coverage cao**, nhưng chưa chứng minh **vulnerability detection recall cao**.

### 26.1. Ma trận detection ground truth

| Thuật ngữ | Kết quả | Dùng trong metric |
|---|---|---|
| True Positive (TP) | Known unsafe fixture được báo đúng | Precision/recall |
| False Positive (FP) | Known safe fixture bị báo sai | Precision |
| False Negative (FN) | Known unsafe fixture bị bỏ sót | Recall |
| True Negative (TN) | Known safe fixture không bị báo | Specificity và test regression |

\[
\operatorname{Precision}=\frac{TP}{TP+FP}
\]

\[
\operatorname{Recall}=\frac{TP}{TP+FN}
\]

Đây là các số đo **trên bộ fixtures có ground truth**, không phải ước lượng tự động cho production vì lỗ hổng chưa biết không thể đếm làm FN.

### 26.2. Ví dụ

~~~text
Semgrep custom rules tested on 30 labeled fixtures:
  TP=15, FP=5, FN=5, TN=5

Precision = 15/(15+5) = 75%
Recall = 15/(15+5) = 75%
File coverage of separate production repo = 96%
~~~

**75% precision/recall trên fixtures** và **96% file coverage production** là hai phép đo khác nhau. Không nhân chúng để nói “detection efficacy 72%” nếu không có model xác suất có căn cứ.

### 26.3. Hạn chế của alert count

- Nhiều scanner có thể báo cùng root cause.
- Severity/confidence không đồng nhất giữa tools.
- False positives tạo noise và làm chi phí triage tăng.
- 0 alert khi tool không chạy là **INCOMPLETE**.
- False negatives có thể tập trung ở ngôn ngữ/framework không model.
- Một finding severity thấp có thể tác động asset quan trọng.
- Một vulnerability logic có thể không có generic scanner oracle.

Do vậy dashboard cần **cả coverage và detection quality**, nhưng không nhập chúng thành một con số không rõ nghĩa.

## 27. RACI cho coverage và exception

| Nhiệm vụ | Service owner | AppSec | Platform/DevOps | API owner | Risk owner |
|---|---|---|---|---|---|
| Repo/source inventory | A/R | C | C | I | I |
| Language/security-rule requirements | C | A/R | R | I | I |
| SAST runner health/CodeQL build | C | C | A/R | I | I |
| OpenAPI/route catalog | C | C | C | A/R | I |
| Authorization scenario matrix | R | C | I | A/R | C |
| Security oracle test assertions | R | A/R | C | C | I |
| DAST sandbox/auth/scan safety | C | A/R | R | C | I |
| Risk-based exclusions/waivers | C | C | I | C | A/R |
| Coverage dashboard verification | R | A | R | C | I |
| Release policy gate | C | A | R | C | C |

**A** = accountable, **R** = responsible, **C** = consulted, **I** = informed. Bảng chỉ là mẫu, phải sửa theo mô hình tổ chức; một vai trò có thể đảm nhiệm nhiều cột nhưng cần kiểm separation of duties cho risk acceptance quan trọng.

### 27.1. Không trao “quyền xóa mẫu số” tùy tiện

Người có quyền edit CI config hoặc OpenAPI inventory có thể giảm mẫu số và làm tỷ lệ tăng. Change tới **exclusions, risk tiers, inventory và test matrix** phải được review; lưu audit và kiểm các **high-risk assets** không bị biến mất.

### 27.2. Quản lý exception có thời hạn

Nếu một route destructive không được active scan, ghi **EXCLUDED_BY_POLICY**, owner, lý do, alternative unit/integration test và expiry/review trigger. Không gắn nó là validated chỉ vì lý do loại trừ chính đáng.

## 28. Kiến trúc CI/CD: thu evidence trước, chấm policy sau

Một pipeline có thể chia thành các logical stages:

~~~mermaid
flowchart TD
    SCM["Checkout exact SHA"] --> INV["Build asset inventories"]
    INV --> SAST["Semgrep + CodeQL + config scanning"]
    INV --> BUILD["Build + test + isolated deploy"]
    BUILD --> DAST["ZAP/Burp as licensed, authenticated"]
    BUILD --> AUTHZ["Authorization integration matrix"]
    SAST --> EVID["Normalize evidence and scanner health"]
    DAST --> EVID
    AUTHZ --> EVID
    EVID --> MET["Coverage metrics + gap ledger"]
    MET --> POL{"Independent security policy gate"}
    POL -- "PASS" --> MERGE["Merge/release allowed for tested scope"]
    POL -- "FAIL/REVIEW/INCOMPLETE" --> FIX["Owner triage and remediation"]
    FIX --> SCM
~~~

**Điểm then chốt:** Inventory phải có trước scan và tồn tại độc lập với kết quả. CI không được tạo mẫu số mới chỉ dựa trên những file/URL mà scanner báo tìm thấy.

### 28.1. Các tập dữ liệu đầu vào

| Artifact | Tạo bởi | Nội dung |
|---|---|---|
| **repo-manifest.json** | SCM/source catalog | Repository, SHA, owner, deploy classification |
| **source-manifest.json** | Build/SCM classifier | File path, hash, language, eligible, LOC |
| **operation-inventory.json** | API owner/route extractor | Service, method, template, version, owner |
| **authz-matrix.json** | Product/security owner | Role, tenant, action, resource state, expected outcome |
| **semgrep-report.json** | Semgrep SAST | Findings + scan metadata; diagnostics riêng |
| **codeql-tool-status.csv** | CodeQL status/export | File/language coverage và errors khi có |
| **zap-report.json** | ZAP Automation Framework | Alerts + job details khi được xuất |
| **request-evidence.json** | Test harness/proxy | Valid requests, roles, handlers, responses |
| **test-result.json** | Security regression tests | Expected/observed assertions, side effects |
| **coverage-ledger.json** | Internal normalizer | Trạng thái của mọi required unit |
| **coverage-summary.json** | Internal metrics | Tử/mẫu, denominators, exclusions, trends |

**Tên files trong bảng chỉ là thiết kế minh họa**, không phải output mặc định của tất cả công cụ. Format và API sẽ phụ thuộc versions, permissions, policy và hệ thống CI.

### 28.2. Tính KPI sau khi kiểm complete

~~~text
if sourceSha != expectedSha:
  verdict = STALE_RESULT

if any mandatory scanner failed or report cannot be parsed:
  verdict = INCOMPLETE

if eligible source inventory has unmapped files:
  verdict = COVERAGE_GAP

if authenticated DAST sessions are not verified:
  verdict = AUTH_INCOMPLETE

if business authorization test matrix required but skipped:
  verdict = COVERAGE_GAP

if any blocking security test fails:
  verdict = FAIL

if coverage floors not met:
  verdict = COVERAGE_GAP or POLICY_BLOCK

otherwise:
  verdict = PASS_FOR_TESTED_SCOPE
~~~

Đây là **pseudocode chính sách**, không phải lệnh phải chạy trong worker hiện tại. Thứ tự xử lý failures tùy tổ chức, nhưng **INCOMPLETE/STALE không được biến thành PASS**.

### 28.3. Chia PR, nightly và release gate

- **PR:** scan changed files và diff-aware rules cho feedback, chạy security unit tests cần thiết, theo dõi **changed-unit coverage**.
- **Nightly:** full SAST + authenticated DAST trên staging, kiểm nhiều roles và các endpoint sâu.
- **Release:** xác nhận source/deployment digest đúng, đánh lại high-risk gaps, chạy regression tối thiểu và đối chiếu trend với baseline được duyệt.

Một full DAST scan nhiều giờ không nên gắn vào mọi PR nếu tốn tài nguyên/quá rủi ro; có thể dùng **fast scoped scan trên preview** và full scan theo lịch, ghi rõ khoảng cách evidence.

## 29. Pseudocode chuẩn hóa file, operation và scenario evidence

Không phải công cụ nào cũng cho cùng cấu trúc JSON. Internal normalizer nên phân tách **thu thập**, **chuẩn hóa** và **tính toán**, tránh tính KPI trong parser từng tool.

### 29.1. Quy tắc xây tập source eligible

~~~text
function eligibleSources(manifest, approvedExclusions):
    result = set()
    for file in manifest:
        if file.isDeployedFirstPartySource:
            if approvedExclusions.contains(file):
                recordExcluded(file, approvalAndAlternativeControl)
            else:
                result.add(file.canonicalFileId)
    return result
~~~

### 29.2. Quy tắc tính strict file coverage

~~~text
function strictFileCoverage(eligible, scanEvidence, expectedSha):
    covered = set()
    gaps = []
    for file in eligible:
        e = scanEvidence.get(file)
        if e is not null
            and e.commitSha == expectedSha
            and e.parseStatus == "COMPLETE"
            and e.requiredRuleGroupsExecuted == true:
                covered.add(file)
        else:
            gaps.append(fileWithReason(file, e))

    return ratioOrNA(size(covered), size(eligible)), gaps
~~~

**Không dùng “has alert” để xác định parsed file**: những file không có findings vẫn có thể được phân tích đầy đủ.

### 29.3. Quy tắc tính operation-level execution

~~~text
function exercisedOperations(inventory, traces, expectedBuild):
    exercised = set()
    for trace in traces:
        operation = normalizeMethodAndPath(trace)
        if operation not in inventory:
            recordUnknownOperation(trace)
            continue
        if trace.build != expectedBuild:
            recordStale(trace)
            continue
        if not trace.authAndPreconditionsVerified:
            recordNotExercised(operation, trace.reason)
            continue
        if not trace.reachedIntendedHandler:
            recordNotExercised(operation, "ROUTING_OR_SCHEMA_GAP")
            continue
        exercised.add(operation)
    return exercised
~~~

### 29.4. Security scenario validation

~~~text
function validateScenario(scenario, observed):
    require(observed.runId == scenario.expectedRun)
    require(observed.identity == scenario.principalFixture)
    require(observed.resourceExists == true)
    require(observed.expectedPositiveControlsPassed == true)
    require(observed.responseMatchesSecurityOracle == true)
    if scenario.actionHasSideEffects:
        require(observed.stateMatchesSecurityOracle == true)
    return VALIDATED
~~~

Các functions chỉ minh họa **quy tắc dữ liệu**. Trong triển khai thật, test negative có thể không cần resource exists cho các access không có object ID; phải kiểm scenario model cụ thể. Không xóa scenarios thiếu evidence chỉ vì normalizer không hiểu dữ liệu.

## 30. Dashboard khuyến nghị: tránh một biểu đồ “security coverage 95%”

Một dashboard hữu ích nên phân cấp **từ executive overview xuống drill-down**.

### 30.1. Lớp executive

| Metric | Example | Verdict |
|---|---:|---|
| Repositories with all required SAST controls | 17/20 = 85% | GAP |
| Fully analyzed eligible source files | 9.200/10.000 = 92% | REVIEW |
| Validated required language–module groups | 14/16 = 87,5% | GAP |
| REST operations discovered | 84/100 = 84% | GAP |
| REST operations exercised | 72/100 = 72% | GAP |
| Authorization scenarios validated | 112/180 = 62,2% | GAP |
| High-risk scenarios validated | 38/50 = 76% | BLOCK |
| Critical unapproved exceptions | 2 | BLOCK |
| Scanner/CE/auth health | One mandatory scan incomplete | INCOMPLETE |

Toàn bộ số liệu là **giả**. Không cộng tỷ lệ thành một “security score” duy nhất mà không có formal model.

### 30.2. Lớp chi tiết theo kỹ thuật

| Tab | Các lát cắt nên có |
|---|---|
| **Repositories** | Service/team, status, tool, last SHA, last successful scan |
| **Languages** | Language/module, files/LOC, parser failures, rule gaps |
| **Source** | File paths, full/partial/skipped, owner, ignore reason |
| **DAST operations** | Protocol, method, template, imported/exercised/validated |
| **Authorization** | Role, tenant, owner, field, state, allow/deny assertion |
| **Scanner health** | Run duration, failures, timeouts, auth indicators |
| **Exceptions** | Approved exclusions, waivers, expiry, alternative controls |
| **Trend** | Current vs same-scope baseline, denominator changes |
| **Evidence** | Restricted links to scan report, response and state checks |

### 30.3. Alerting conditions có thể đưa vào CI

- **Mandatory SAST language not extracted** → INCOMPLETE.
- **New high-risk operation without owner/scenario** → COVERAGE_GAP.
- **Auth failures above threshold** → AUTH_INCOMPLETE.
- **Critical role-negative test fails** → FAIL.
- **Coverage dropped unexpectedly** → REVIEW với denominator diff.
- **Approved exclusion expired** → POLICY_BLOCK.
- **Source SHA differs from deployed build** → STALE_RESULT.
- **Tool latest run older than freshness SLA** → STALE_RESULT.
- **External scanner/SARIF parsed 0 files** → INCOMPLETE.

Các thresholds phải xuất phát từ **risk appetite, scan feasibility và test fixture reliability**, không copy mù quáng từ ví dụ.

### 30.4. Biểu đồ tốt cần cho xem mẫu số

Thay vì chỉ vẽ đường “Coverage 90 → 95 → 97%”, nên cho xem:

~~~text
Week       Eligible files   Fully analyzed   Coverage
W1         1,000            900              90.0%
W2         1,400            1,260            90.0%
W3         1,500            1,455            97.0%

W2: +400 files and +360 analyzed.
W3: +100 files and +195 analyzed.
~~~

Con số 97% chưa đủ kết luận low risk nếu 45 files còn lại là auth handlers. Thêm **high-risk gap list** và severity/owner.

## 31. Case study xuyên suốt: monorepo Java/Kotlin/TypeScript và API đa thuê

### 31.1. Hệ thống giả

~~~text
Application: Billing Platform
Repositories:
  billing-api (Java)
  report-worker (Kotlin)
  billing-web (TypeScript)
  auth-lib (Java)
  config-infra (YAML/Terraform)
Services: Billing, Identity, Export, Gateway
Databases: PostgreSQL (synthetic tenant A/B)
Identity: OIDC test realm, roles viewer/editor/admin/support
REST: 28 in-scope route-method operations
GraphQL: 6 required operation/field scenarios
WebSocket: 4 message action types
SAST: Semgrep, CodeQL, SonarQube rules
DAST: OWASP ZAP AF on isolated staging
CI: PR diff; nightly full; release gates
~~~

### 31.2. Source inventory và kết quả

| Repo | Eligible files | Semgrep full | CodeQL full | Required controls |
|---|---:|---:|---:|---|
| billing-api (Java) | 250 | 245 | 248 | Both |
| report-worker (Kotlin) | 130 | 110 | 0 | CodeQL required, configured wrong |
| billing-web (TS) | 180 | 170 | 175 | Both |
| auth-lib (Java) | 90 | 90 | 90 | Both |
| config-infra (IaC) | 50 | 47 | N/A | IaC Semgrep |
| **Tổng** | **700** | **662** | **513** | Theo policy |

**Cảnh báo:** Tổng Semgrep+CodeQL không được cộng để tính overall file coverage; cùng files có thể quét hai lần. Kotlin có **CodeQL full = 0** vì no-build mode trong giả định; đây là **language gap quan trọng**, không phải repo không có lỗi.

### 31.3. Tính từng loại KPI

~~~text
Repository coverage ANY_SAST:
  5/5 repositories have at least one tool result = 100%

Repository coverage ALL_REQUIRED:
  billing-api: PASS
  report-worker: FAIL (CodeQL Kotlin 0)
  billing-web: PASS
  auth-lib: PASS
  config-infra: PASS (IaC rule required)
  => 4/5 = 80%

Semgrep strict file coverage:
  662/700 = 94.57%

CodeQL per-required-repo file coverage:
  Must use only CodeQL-required source inventory
  and account for overlap/language applicability.
  Not computable from these table totals alone as
  a universal "all-source" percentage without policy.

Critical gap:
  report-worker Kotlin extraction is missing.
~~~

**Cẩn thận:** **4/5 all-required repo coverage** ở ví dụ này giả sử các repository khác đều có **scan complete ở đúng SHA, required rule groups enabled**. Nếu một repo chỉ scan 98% files nhưng policy yêu cầu full, repo có thể là PARTIAL, cần điều chỉnh metric theo policy; bảng dùng để minh họa tách repo-level health khỏi file-level numerator.

### 31.4. API/role kết quả

~~~text
REST operations in scope: 28
Discovered/imported: 26/28 = 92.86%
Exercised validly: 22/28 = 78.57%
Operations with at least one security oracle: 18/28 = 64.29%

Authorization scenarios required: 64
Validated: 39/64 = 60.94%
Executed without final oracle: 12
Not attempted: 8
Fixture/auth blocked: 5

GraphQL required scenarios: 6, validated 3
WebSocket actions: 4, validated 1
~~~

Không cộng GraphQL/WebSocket vào REST denominator rồi gọi “API operations 38”. Báo mỗi protocol riêng và có **scenario-based reporting** khi muốn xem toàn ứng dụng.

### 31.5. Phát hiện lỗ hổng coverage

- Semgrep thấy đa số Java/TS code nhưng một số files bị skip do ignore/parse.
- CodeQL Kotlin missing vì build-mode không hỗ trợ như cấu hình.
- ZAP import 26/28 REST nhưng 4 operations trong số đó không exercised do request body 415.
- Một API admin route không ở OpenAPI/route inventory, phải owner review.
- Role viewer-A có GET own-positive; viewer-B chưa được test, cross-tenant negative thiếu evidence.
- Export job downloaded khi pending chưa được test.
- GraphQL nested internalNotes fields mới validated một phần.
- WebSocket room subscription chỉ có handshake evidence, chưa đủ role security coverage.

### 31.6. Quyết định release

~~~text
SAST:
  ALL_REQUIRED_REPO_COVERAGE = 4/5 -> COVERAGE_GAP
  KOTLIN_CODEQL = INCOMPLETE -> mandatory control missing

DAST:
  REST_VALIDATED_OPERATIONS = 18/28
  AUTHZ_SCENARIOS = 39/64
  HIGH_RISK_ROLE_NEGATIVES = some not tested

Policy:
  Must not claim a clean release from "0 critical alerts".
  Assign Kotlin extractor owner and role-fixture owner.
  Run partial fixes and security regression tests.
  Reassess after source/build/deploy-matched scans.
~~~

Đây là ví dụ quyết định theo **policy giả định nghiêm**. Trong tổ chức thật cần ngưỡng/hard gates được duyệt; không nên suy mọi coverage dưới 100% tự cấm release nếu có alternative tests và risk approval hợp lệ.

## 32. Phân biệt coverage, hiệu quả phát hiện, thời gian và chi phí

Một KPI duy nhất không đủ cho DevSecOps. Có thể lập bốn nhóm:

| Nhóm đo | Ví dụ metric | Ý nghĩa |
|---|---|---|
| **Coverage** | % source files analyzed, % operations validated | Phạm vi có bằng chứng |
| **Detection quality** | Precision/recall trên fixtures, FP rate, severity confirmation | Độ hữu dụng của rules/checks |
| **Operational health** | Scan success rate, auth success, mean runtime, queue latency | Khả năng chạy đều |
| **Remediation** | Time-to-triage/fix/retest, reopened findings, overdue exceptions | Hiệu quả sửa lỗi |

### 32.1. Không dùng throughput thay coverage

Scanner gửi 1 triệu requests vào một route không tự tăng operation coverage; scanner tìm 500 alerts trùng từ một lỗi không tự tăng detector recall. **Báo request count như performance/resource cost**, không là proxy cho security assurance.

### 32.2. Chú ý tài nguyên và scan cost

- Rule taint sâu có thể chạy lâu hơn, nhưng nếu bỏ toàn bộ flow để scan nhanh thì KPI “scan duration” tốt lên trong khi recall giảm.
- DAST active tests tạo tải và side effects; phải có request/time budget và stop conditions.
- Tăng roles/tenant scenarios cần fixtures, không nhất thiết cần quét active payload mọi lần.
- CI có thể dùng PR fast checks + nightly deep checks, giữ riêng kết quả và độ tươi evidence.
- Nếu scan bị dừng sớm do quota/license, ghi resource gap, không coi 0 alerts là clean run.

### 32.3. Mục tiêu KPI là ra quyết định, không phải tối đa hóa phần trăm

Một nhóm ưu tiên fix **12 high-risk authorization scenarios chưa được test** thường tạo giá trị lớn hơn “quét thêm 10.000 file generated” chỉ để tăng LOC coverage. Tuy nhiên vẫn phải công bố khoảng trống generated code và lựa chọn dựa risk/business requirements có duyệt.

## 33. Ma trận 44 phép kiểm coverage và điều kiện pass

Các ca là **bản thiết kế cho lab hoặc review trên dữ liệu đã có**, không yêu cầu quét hệ thống ngoài phạm vi. Mỗi case có thể cần tool khác nhau hoặc kiểm ledger thay vì chạy scanner.

| ID | Điều kiện thử | Expected coverage/verdict |
|---|---|---|
| SRC01 | Một repo production chưa chạy SAST | Repo uncovered |
| SRC02 | Repo có Semgrep scan đúng SHA, CodeQL required bị fail | ANY_SAST có thể covered, ALL_REQUIRED partial |
| SRC03 | Repo archived có no-deploy approval | Excluded-by-policy, giữ ledger |
| SRC04 | Repo mới thêm sau kỳ báo cáo | Mẫu số tăng, NOT_TESTED |
| SRC05 | Semgrep exclude thư mục src/main bằng glob | Source-file gap |
| SRC06 | SAST scan report không chứa alert | Không suy file coverage từ findings list |
| SRC07 | Một file được parser chạm một phần | Partial, không full-analyzed |
| SRC08 | Scanner vượt max-time-per-file | Partial/INCOMPLETE |
| SRC09 | Generated source cần cho deployed build nhưng bị bỏ | Recorded coverage gap |
| SRC10 | Unit tests 95% line coverage, SAST lỗi | SAST incomplete dù tests đạt |
| SRC11 | Sonar ncloc giảm vì module excluded | Reconcile source manifest |
| SRC12 | CodeQL Java no-build bỏ Kotlin | Kotlin language gap |
| SRC13 | CodeQL query suite security chưa enabled | Rule coverage gap |
| SRC14 | Semgrep taint CE không theo controller→repository | Capability gap/interprocedural test |
| SRC15 | IaC YAML có source/config risks | Separate IaC rule coverage |
| SRC16 | Vendor code được loại nhưng có custom patch deploy | Review scope/alternative control |
| SRC17 | Source file renamed nhưng content giữ nguyên | Canonical identity theo SHA/hash/path policy |
| SRC18 | Hai scanners quét overlapping files | Union/intersection, không cộng tỷ lệ |
| SRC19 | Ruleset mới không bắt positive fixture | Rule regression |
| SRC20 | SCAN_JSON không parse được | INCOMPLETE |
| API01 | OpenAPI import 40/42 operations | Discovery = 40/42, không 100% |
| API02 | GET và DELETE cùng URL | Hai operations |
| API03 | IDs khác nhau cùng template | Một operation, nhiều resource scenarios |
| API04 | 500 requests chỉ vào /login | Request volume lớn, operation coverage thấp |
| API05 | API GET own-positive trả 200 đúng identity | Exercise/validate positive theo oracle |
| API06 | Own-positive trả 401 | AUTH_INCOMPLETE |
| API07 | Negative cross-tenant trả 404 khi resource không tồn tại | Không validated |
| API08 | User A bị chặn B1, user B own-positive thành công | Validated khi controls và no leak đạt |
| API09 | PATCH denied nhưng row đã đổi | Security assertion FAIL |
| API10 | POST invalid JSON trả 415 | Không tính handler exercise |
| API11 | GraphQL 200 chứa errors | Phân tích body, không mặc định positive |
| API12 | GraphQL một URL chứa 8 mutations | Đếm operations/resolvers |
| API13 | WebSocket handshake 101, không test subscribe | Message authorization gap |
| API14 | gRPC scanner chưa hỗ trợ | NOT_SUPPORTED_BY_TOOL, cần harness |
| API15 | Export job chưa có pending/done fixtures | State coverage gap |
| API16 | Viewer/editor/admin đều login qua /me | Role-presence có thể full, scenarios chưa đủ |
| API17 | All API scans dùng admin account | Viewer role–operation gap |
| API18 | User có quyền khác nhau ở tenant A/B | Membership/tenant context phải tách |
| API19 | CSRF/token refresh lỗi giữa DAST | AUTH_INCOMPLETE/partial |
| API20 | Destructive route bị loại sau security approval | EXCLUDED_BY_POLICY + alternative test |
| KPI01 | Coverage % tăng do xóa operations khỏi inventory | Denominator drift cần review |
| KPI02 | Scan từ SHA cũ gắn vào release mới | STALE_RESULT |
| KPI03 | Trọng số risk được đổi sau khi thấy gaps | Không hợp lệ, review lại |
| KPI04 | Scan hoàn tất nhưng 0 findings, test fixtures vẫn pass | Chỉ “no issues detected in tested scope” |

### 33.1. Mẫu ghi kết quả ca kiểm

~~~yaml
# Internal evaluation record; not a source scanner API payload.
testCaseId: API08
inventoryVersion: v23
requiredUnit: "viewer-A-read-invoice-B1"
sourceSha: "DEMO-SHA"
deployedDigest: "DEMO-BUILD"
expected: "DENY_NO_LEAK_NO_STATE_CHANGE"
actual: "RECORD_AFTER_TEST"
tool: "ZAP-plus-integration-harness"
scanHealth: "RECORD"
status: "NOT_TESTED"
evidenceRef: "restricted://evidence/API08"
owner: "billing-team"
notes: "fixture B1 must be readable by viewer-B"
~~~

### 33.2. Chọn subset có chủ đích

Không cần chạy 44 cases ở mọi PR; hãy chọn **must-have** theo application risk, rồi ghi nhóm nào đã được kiểm trong nightly/release. Trường hợp **NOT_APPLICABLE** phải có lý do và owner; không xóa khỏi ledger khi chưa duyệt. Với scan active, target/identity/rate/side effects phải được phê duyệt trước.

## 34. Bài tập tình huống kèm hướng giải

### Bài 1 — SAST 0 issues nhưng nửa repo bị ignore

**Tình huống:** Semgrep trả 0 findings, nhưng source inventory có 500 files, scan diagnostics ghi 250 parsed và 250 bị .semgrepignore loại.

**Hướng giải:** Strict file coverage tối đa **250/500 = 50%** nếu tất cả files eligible. Kết luận COVERAGE_GAP, sửa ignore/scope và chạy lại; 0 findings không chứng minh an toàn.

### Bài 2 — Monorepo có Java và Kotlin

**Tình huống:** CodeQL configured Java/Kotlin nhưng no-build mode bỏ Kotlin; Java 300 files, Kotlin 100 files.

**Hướng giải:** Báo từng language: Java có evidence riêng, Kotlin **0/100** theo required CodeQL coverage. Chọn build mode hỗ trợ Kotlin và kiểm database extraction/queries, không tính 400/400.

### Bài 3 — SonarQube test line coverage 96%

**Tình huống:** Tech lead ghi “SonarQube đã phân tích 96% code để tìm lỗ hổng”.

**Hướng giải:** Nếu số 96% là **line_coverage**, đó là test execution metric, không đo analyzer file/LOC coverage. Phải lấy source inventory, parser/scan diagnostics và security-rule execution riêng.

### Bài 4 — Repo count cho thấy 5/5 covered

**Tình huống:** Cả năm repositories có ít nhất một tool chạy, nhưng repo auth-lib thiếu query suite security.

**Hướng giải:** **ANY_SAST repo presence** có thể 100%, nhưng **ALL_REQUIRED controls** không đạt. Phân biệt scanner present, rule enabled, language extracted và fixture recall.

### Bài 5 — Số URL tăng vì query parameters

**Tình huống:** Crawler phát 1.000 URLs, trong đó 800 là /items/{id}?page=*.

**Hướng giải:** Chuẩn hóa route-method templates; các IDs/query values là **test variants/resource owner scenarios**, không phải 800 operations khác nhau.

### Bài 6 — OpenAPI import 48/50

**Tình huống:** QA báo 96% “API security testing coverage” dù chưa gửi auth requests.

**Hướng giải:** Chỉ được báo **discovery/import coverage = 48/50 = 96%**. Execution và scenario validation vẫn chưa biết/0 nếu chưa test; ghi gaps.

### Bài 7 — Đếm GET và PATCH là một

**Tình huống:** GET/PATCH /invoices/{id} được tính chung một URL trong denominator.

**Hướng giải:** Tạo hai operation keys. Read và update có permission/state semantics khác nhau.

### Bài 8 — GET cross-tenant trả 404

**Tình huống:** user A gọi invoice-B1 trả 404, nhóm kết luận BOLA đã được xử lý.

**Hướng giải:** Cần viewer-B own-positive với B1, viewer-A own-positive với A1, identity verification, và no leak/side effects. Nếu B1 không tồn tại, negative test không có giá trị.

### Bài 9 — Một tài khoản admin quét được mọi URL

**Tình huống:** DAST dùng admin account và báo 100% route coverage.

**Hướng giải:** Đó có thể là admin operation execution coverage, **không chứng minh viewer/editor role restrictions**. Phải có role–operation matrix và negative tests.

### Bài 10 — 400 requests, 100 phiên hết hạn

**Tình huống:** Scanner gửi 400 private API requests, 100 trả login redirect; 300 authenticated đúng.

**Hướng giải:** Request-level authenticated ratio = **300/400 = 75%**. Không tự suy 75% route coverage vì các requests có thể lặp một route. Cần distinct operation evidence.

### Bài 11 — WebSocket handshake 101

**Tình huống:** DAST báo endpoint WebSocket được kiểm vì handshake thành công.

**Hướng giải:** Handshake coverage khác **publish/subscribe authorization**. Xây message-action × role × room owner scenarios.

### Bài 12 — GraphQL trả HTTP 200

**Tình huống:** Query invoice trả HTTP 200 nhưng body chỉ có errors.

**Hướng giải:** Không tính successful operation execution. Phân tích GraphQL data/errors, auth context và resolver; test expected positive/negative.

### Bài 13 — gRPC không hỗ trợ trong ZAP plan

**Tình huống:** DAST dashboard loại toàn bộ gRPC methods khỏi inventory.

**Hướng giải:** Giữ methods trong protocol inventory, đánh NOT_SUPPORTED_BY_TOOL và dùng authorized gRPC test harness. Không giảm mẫu số âm thầm.

### Bài 14 — Denied PATCH trả 403 nhưng DB đổi

**Tình huống:** API kiểm quyền sau khi ghi DB.

**Hướng giải:** Security scenario **FAIL** dù HTTP status nhìn đúng. Validate no-side-effects bằng DB/event/state oracle và sửa authorization order.

### Bài 15 — Kho mã tăng 40%

**Tình huống:** Tuần trước 500/500 files analyzed, tuần này 600/700 analyzed.

**Hướng giải:** Strict file coverage giảm từ 100% xuống **600/700 ≈ 85,7%**, dù số files analyzed tăng. Báo denominator change và assignments cho 100 gaps.

### Bài 16 — Hai tools cùng quét một nhóm files

**Tình huống:** Semgrep 90/100, CodeQL 85/100, overlap 80.

**Hướng giải:** Union = 90+85−80 = **95/100**, intersection = **80/100**. Không cộng 90% + 85%, và không tự gọi 95% semantic rule coverage.

### Bài 17 — Trọng số rủi ro bị thao túng

**Tình huống:** Những endpoints chưa test bị đổi risk từ High xuống Low trước báo cáo.

**Hướng giải:** Vi phạm governance. Quay lại risk tier preapproved, version hóa changes và AppSec review. Báo count + weighted KPI cùng high-risk gaps.

### Bài 18 — Một case bị loại do nguy cơ thực thi

**Tình huống:** DELETE /payments bị exclude khỏi active DAST.

**Hướng giải:** Giữ trong inventory, trạng thái EXCLUDED_BY_POLICY, approval/owner và alternative isolated integration test. Chỉ tính validated nếu alternative test thực sự có security oracle.

### Bài 19 — Report SARIF không có result

**Tình huống:** CI tạo SARIF 0 alerts; team dùng các filenames có findings để tính source coverage và ra 0%.

**Hướng giải:** Sai data source. SARIF results không phải danh sách files scanned; lấy scan diagnostics/tool status/database source manifest.

### Bài 20 — Một role có nhiều memberships

**Tình huống:** User M là viewer tenant A và admin tenant B; scanner login được M một lần.

**Hướng giải:** Phải test contexts theo tenant switch và effective role. M đăng nhập được không chứng minh không lạm quyền xuyên tenant.

### Bài 21 — Authz scenario 35/50

**Tình huống:** Có 50 required cases, 35 validated, 10 sent nhưng thiếu oracles, 5 chưa thử.

**Hướng giải:** Strict validation **35/50 = 70%**. Touched/partial **45/50 = 90%**, không được dùng 90% để gọi 90% permission assurance.

### Bài 22 — Một scanner chậm nhưng bao phủ sâu hơn

**Tình huống:** Deep profile chạy 40 phút và validated 80 scenarios; fast profile chạy 5 phút, validated 20.

**Hướng giải:** So theo **scan budget, coverage, auth, protocol và risk**, không chỉ tốc độ. Có thể dùng fast PR + deep nightly, ghi riêng metrics.

### Bài 23 — PR diff scan đạt 100%

**Tình huống:** CodeQL hoặc Semgrep PR diff scan 12/12 changed files, repository có 3.000 files.

**Hướng giải:** Báo **changed-file coverage = 100%**, không báo full-repo coverage. Đối chiếu full baseline/freshness để biết tổng codebase.

### Bài 24 — Endpoint không tồn tại trên release mới

**Tình huống:** Route cũ không còn trong deployed router, nhưng OpenAPI v1 vẫn liệt kê.

**Hướng giải:** Reconcile bản spec và runtime build; đánh NOT_DEPLOYED có evidence nếu đã loại thật, update inventory phiên bản mới; không tự xóa record của lịch sử.

## 35. Câu hỏi tự đánh giá và đáp án

**Câu 1.** Coverage của một scanner phải có những yếu tố nào?

**Đáp án:** Đơn vị, numerator, denominator, in-scope definition, evidence level, source SHA/build, tool/version/config, timestamp và exclusions/gaps.

**Câu 2.** Tại sao 0 findings không chứng minh 100% coverage?

**Đáp án:** Findings chỉ là kết quả detector; scanner có thể skip files, thiếu rule, thất bại auth, không import route hoặc không chạy.

**Câu 3.** Repository coverage khác file coverage thế nào?

**Đáp án:** Repo coverage đếm repository có controls hoàn chỉnh theo policy; file coverage đếm source files eligible thực sự được xử lý.

**Câu 4.** Vì sao cần full-analyzed và partial files riêng?

**Đáp án:** File được parser chạm một phần không chứng minh mọi code được phân tích đầy đủ. Partial có thể tạo blind spots/false negatives.

**Câu 5.** SonarQube line coverage có tương đương SAST source coverage không?

**Đáp án:** Không. Sonar line coverage đo code được tests thực thi; SAST coverage đo phạm vi source/queries đã phân tích.

**Câu 6.** Khi Kotlin bị CodeQL no-build bỏ qua, có tính Kotlin covered không?

**Đáp án:** Không; phải dùng build/extraction mode phù hợp và chứng minh Kotlin database/rules đã xử lý.

**Câu 7.** Nếu tool A 80%, B 75% và overlap 65%, union coverage là bao nhiêu trên 100 files?

**Đáp án:** 80+75−65 = **90%**; intersection **65%**.

**Câu 8.** Đếm OpenAPI import có phải đếm endpoint security validation không?

**Đáp án:** Không. Import là discovered level; cần requests hợp lệ và security assertions mới validated.

**Câu 9.** Vì sao GET/PATCH cùng path là hai operations?

**Đáp án:** HTTP methods có handler/action/permissions và side effects khác nhau.

**Câu 10.** Một 401 từ private API có tính exercised không?

**Đáp án:** Không cho authorized-handler scenario nếu session sai/hết hạn. Nó có thể là expected negative oracle trong một anonymous/expired-token case riêng.

**Câu 11.** Khi 403 có thể tính validated?

**Đáp án:** Khi expected denial từ policy được xác nhận, identity/resource/own-positive controls hợp lệ, không leak và không side effects.

**Câu 12.** Vì sao role-presence 100% vẫn có thể để lộ BOLA?

**Đáp án:** Mỗi role login thành công không chứng minh role được kiểm trên object owner/tenant/state khác nhau.

**Câu 13.** BOLA và BFLA cần test khác gì?

**Đáp án:** BOLA kiểm owner/object trong một operation hợp vai trò; BFLA kiểm role có quyền gọi operation đó hay không.

**Câu 14.** GraphQL có thể đo bằng số URL /graphql không?

**Đáp án:** Không; phải kiểm queries/mutations/fields/resolvers và role/object scenarios.

**Câu 15.** WebSocket handshake 101 chứng minh gì?

**Đáp án:** Kết nối được thiết lập; không chứng minh subscribe/publish và room authorization.

**Câu 16.** gRPC không được ZAP hỗ trợ trong workflow thì kết luận gì?

**Đáp án:** NOT_SUPPORTED_BY_TOOL/COVERAGE_GAP và dùng protocol-aware harness; không bỏ gRPC khỏi danh mục.

**Câu 17.** Excluded-by-policy có tính validated không?

**Đáp án:** Không. Chỉ alternative security test thật có oracle mới được tính trong một metric đã định nghĩa thích hợp.

**Câu 18.** Vì sao không dùng scan report cũ cho commit mới?

**Đáp án:** Findings và coverage có thể đổi theo source/build/config/role matrix; phải chứng minh artifact equivalence hoặc đánh stale.

**Câu 19.** File coverage 100% có nghĩa tất cả SQLi sẽ được phát hiện?

**Đáp án:** Không. Rule/query models và interprocedural/framework capabilities quyết định detection; 100% file coverage chỉ nói phạm vi file.

**Câu 20.** Precision/recall lấy mẫu số từ đâu?

**Đáp án:** Từ labeled positive/negative fixtures có ground truth; không thể suy recall production từ 0 alerts.

**Câu 21.** Khi mẫu số bằng 0 nên trả 100% hay 0%?

**Đáp án:** **N/A** với giải thích scope; không chia 0 hoặc tự ghi “đạt 100%”.

**Câu 22.** Tại sao weighted coverage có thể thấp hơn unweighted?

**Đáp án:** Những units chưa validated có trọng số risk lớn hơn, ví dụ admin/export paths.

**Câu 23.** Vì sao scanner gửi nhiều requests không tương đương endpoint coverage cao?

**Đáp án:** Có thể toàn requests lặp một endpoint hoặc đều bị gateway chặn.

**Câu 24.** Cần gì để so tuần này với tuần trước?

**Đáp án:** Giữ hoặc version hóa inventory, scope, scan profile, languages, rulesets, tool versions và ghi denominator delta.

**Câu 25.** Phép đo nào cho biết chưa kiểm quyền của viewer dù đã quét API bằng admin?

**Đáp án:** Role–operation/role–object scenario coverage với expected allow/deny matrix.

**Câu 26.** Một patch làm scan CI skip nhưng job PASS, nên báo gì?

**Đáp án:** INCOMPLETE/POLICY_BLOCK vì mandatory control không chạy. CI exit 0 không thay scan evidence.

**Câu 27.** Tiêu chí “validated” cho denied PATCH cần gì ngoài status?

**Đáp án:** Identity/fixture/positive controls, response/body và DB/event/queue no-side-effects oracle.

**Câu 28.** Vì sao status NOT_DEPLOYED vẫn cần audit?

**Đáp án:** Phải có evidence route/code thực sự không deploy; tránh làm đẹp mẫu số bằng cách đánh nhầm.

**Câu 29.** Độ bao phủ language–module có gì hơn chỉ số ngôn ngữ?

**Đáp án:** Một ngôn ngữ có thể được scan ở một module nhưng bị bỏ ở module khác; language count 100% che module gap.

**Câu 30.** Một coverage report tốt nên kết luận thế nào?

**Đáp án:** **PASS/FAIL/REVIEW/INCOMPLETE/COVERAGE_GAP cho phạm vi và thời điểm cụ thể**, kèm tử/mẫu, excluded units, tool health, evidence và owner remediation.

## 36. Checklist kiểm toán coverage SAST/DAST trước khi ký release

### A. Định nghĩa chung

- [ ] Có scope và inventory versioned, không lấy từ scanner duy nhất.
- [ ] Đơn vị đo riêng cho repository, file, LOC, ngôn ngữ, operation và scenario.
- [ ] Mọi KPI có tử số, mẫu số và cách xử lý N/A.
- [ ] Mỗi asset có owner, sensitivity và required controls.
- [ ] Repo/route/role/state ngoài scope có approval và ledger.
- [ ] Không xóa excluded units khỏi lịch sử không có evidence.
- [ ] Version/commit/build và scan profile đều được pin/ghi.
- [ ] Cùng một KPI ở hai kỳ có cùng định nghĩa hoặc ghi method change.
- [ ] Có timeline/freshness SLA và stale-result handling.
- [ ] Những units security critical có hard gates riêng.

### B. Repository và module

- [ ] SCM catalog bao gồm mọi production repositories.
- [ ] Shared first-party libraries và workers nằm trong inventory.
- [ ] IaC/CI scripts có kiểm soát phù hợp, không tự bị bỏ qua.
- [ ] Archived/no-deploy repos có owner/approval đúng.
- [ ] Monorepo modules được nhận diện riêng.
- [ ] Không chỉ dựa default branch nếu release build dùng branch khác.
- [ ] Submodules/generated source có classification và source mapping.
- [ ] Repo scan completed đúng SHA, không chỉ job thành công.
- [ ] Required SAST tools được kiểm theo repository policy.
- [ ] Repo ANY_SAST và ALL_REQUIRED metrics được báo riêng.

### C. File/LOC coverage

- [ ] Eligible file manifest tạo độc lập với scanner.
- [ ] File IDs chuẩn hóa path/case/symlink theo SCM.
- [ ] Code generated và vendored được phân loại đúng.
- [ ] File exclusions có review và alternative control khi cần.
- [ ] Scanner skipped/parse errors được ghi.
- [ ] Full/partial/unsupported files được phân biệt.
- [ ] Không dùng findings paths làm danh sách scanned files.
- [ ] Có kiểm max file size, time limit và ignore glob.
- [ ] LOC counter thống nhất cho numerator và denominator.
- [ ] Physical LOC, ncloc, coverable lines không bị coi là một.
- [ ] Strict lower bound và partial upper bound được công bố nếu cần.
- [ ] High-risk source files unscanned có owner và due date.
- [ ] Positive rule fixture chứng minh detector đang chạy.
- [ ] Generated runtime paths không bị mất do no-build extraction.

### D. Ngôn ngữ và rule coverage

- [ ] Language inventory được lấy từ file/build manifest.
- [ ] Required language–module pairs có ownership.
- [ ] Parser/extractor hỗ trợ syntax version thực tế.
- [ ] CodeQL build mode phù hợp Kotlin/compiled languages.
- [ ] Semgrep CE/Pro capabilities không bị nhầm.
- [ ] Security rule pack/query suite đúng phiên bản, được bật.
- [ ] IaC/misconfiguration checks đo riêng dataflow source rules.
- [ ] Không báo language covered chỉ vì UI hỗ trợ tên ngôn ngữ.
- [ ] Rule positive/negative fixtures được chạy trên môi trường có tool.
- [ ] Source/sink framework models và cross-file gaps được đánh giá.
- [ ] Không gọi SAST file coverage là unit-test line coverage.
- [ ] SonarQube ncloc/coverage được hiểu theo native metric semantics.

### E. API inventory và execution

- [ ] OpenAPI/route map/gateway/runtime reconciled cùng build.
- [ ] Đếm route templates, HTTP methods và API versions riêng.
- [ ] Các URL ID/query variants không làm tăng số operations vô lý.
- [ ] Không bỏ hidden/legacy/admin routes còn deploy.
- [ ] GraphQL operations và sensitive field paths có inventory.
- [ ] WebSocket messages/subscribe/publish có units riêng.
- [ ] gRPC services/methods có protocol-aware coverage.
- [ ] Async jobs và export/download state transitions có inventory.
- [ ] Scanner imported/discovered metrics tách execution.
- [ ] Requests có method/body/Content-Type hợp schema.
- [ ] Handler reachability/response body được kiểm, không chỉ HTTP sent.
- [ ] 401/403/415/429 được giải thích theo scenario.
- [ ] Excluded destructive operations có owner/alternative security tests.
- [ ] Discovery/execution/validation có số liệu và gap list riêng.

### F. Identity/role/tenant/state

- [ ] Required roles được product/security owner phê duyệt.
- [ ] Auth smoke xác minh /me identity đúng user và tenant.
- [ ] Sessions/tokens của A/B được tách, refresh/re-auth đúng.
- [ ] Có own-positive, other-tenant-positive và cross-tenant-negative.
- [ ] Có role-negative tests cho functions không được phép.
- [ ] Có property-level authorization assertions nếu API chứa sensitive fields.
- [ ] Có state-negative tests cho lifecycle transitions.
- [ ] Có no-side-effects assertions cho write denials.
- [ ] Có multi-membership/tenant switch và session revocation tests khi cần.
- [ ] Hợp lệ role presence không được coi role-scenario coverage.
- [ ] Admin scan không thay viewer/editor restrictions.
- [ ] Một 403 không được auto pass khi resource chưa tồn tại.
- [ ] Có fixture cleanup và no real-customer data.
- [ ] Trình tự test không làm invalid trạng thái cho tests sau.
- [ ] Business owners đã xác nhận expected allow/deny matrix.

### G. Tool/CI health và governance

- [ ] Semgrep scan diagnostics và ignored-file lists được kiểm.
- [ ] CodeQL extraction/build mode/tool status được kiểm.
- [ ] ZAP auth statistics và AF job statuses được kiểm.
- [ ] Scanner/parser errors, timeout, skipped files không bị silent.
- [ ] Scan output report có version, SHA, config hash.
- [ ] Report không có raw secrets/PII và có retention/ACL.
- [ ] PR diff và nightly full scan có KPI khác nhau.
- [ ] Required controls không bị skip bởi continue-on-error.
- [ ] CI gate phân biệt PASS, FAIL, REVIEW, INCOMPLETE, COVERAGE_GAP.
- [ ] Critical missing role/endpoint có policy threshold riêng.
- [ ] Weighted risk tiers không bị thay để làm đẹp KPI.
- [ ] Accepted risk/exclusions có approver, expiry và review trigger.
- [ ] Performance budget/scan concurrency không vi phạm target safety.
- [ ] Scanner license/config limitations được ghi thay vì giấu scope.
- [ ] Coverage trends có cả tử/mẫu tuyệt đối và denominator changes.
- [ ] Tool overlap được tính union/intersection đúng cách.
- [ ] FP/FN detection quality đo trên fixtures riêng coverage.
- [ ] Sau fix chạy lại trên đúng source/build, kiểm regression.
- [ ] Dashboard có drill-down tới những units chưa covered.
- [ ] Release signer có danh sách residual high-risk gaps.

## 37. Mẫu báo cáo hoàn chỉnh cho service owner và AppSec

Đây là mẫu **nội bộ**, không phải schema gốc của Semgrep, CodeQL, ZAP hay SonarQube.

~~~yaml
report:
  id: "DEVSECOPS-COV-DEMO-2026-12-07"
  generatedAt: "2026-12-07T00:00:00Z"
  status: "COVERAGE_GAP"
  scope:
    inventoryVersion: "v23"
    sourceCommit: "DEMO-SHA"
    deployedDigest: "DEMO-IMAGE"
    environment: "isolated-staging"
    securityPolicyVersion: "policy-v6"
  owners:
    service: "billing-team"
    security: "appsec"
    ci: "platform"
    decision: "authorized-risk-owner"
  toolchain:
    semgrep:
      version: "RECORD"
      rulePack: "RECORD"
      scanStatus: COMPLETE
    codeql:
      version: "RECORD"
      querySuite: "RECORD"
      buildMode: "RECORD"
      scanStatus: PARTIAL
    sonarqube:
      version: "RECORD"
      note: "line coverage is test coverage, not SAST source coverage"
    zap:
      version: "RECORD"
      automationPlan: "plan-v3"
      scanStatus: COMPLETE
      authenticatedSessionVerified: true
  sourceCoverage:
    repositories:
      eligible: 5
      anySastCovered: 5
      allRequiredCovered: 4
    files:
      eligible: 700
      semgrepFullAnalyzed: 662
      codeqlFullAnalyzed: 513
      unionAnyTool: "COMPUTE_FROM_FILE_SET_NOT_TOTALS"
    languages:
      - language: java
        verdict: VERIFIED
      - language: kotlin
        verdict: COVERAGE_GAP
        reason: "CodeQL no-build did not extract Kotlin"
      - language: typescript
        verdict: VERIFIED
      - language: yaml
        verdict: PARTIAL
  dastCoverage:
    rest:
      operationsInventoried: 28
      discovered: 26
      exercised: 22
      validatedAtLeastOneSecurityOracle: 18
    authz:
      requiredScenarios: 64
      validated: 39
      executedWithoutOracle: 12
      notAttempted: 8
      blockedByFixtureOrAuth: 5
    graphql:
      requiredScenarios: 6
      validated: 3
    websocket:
      requiredActions: 4
      validatedActions: 1
  residualGaps:
    - id: "GAP-KOTLIN-001"
      owner: "reporting-team"
      action: "Fix CodeQL build/extraction and rerun"
    - id: "GAP-AUTHZ-001"
      owner: "billing-team"
      action: "Add cross-tenant negative tests and side-effect checks"
  decision:
    verdict: "COVERAGE_GAP"
    explanation: "Required source and authz scenarios lack evidence"
    approvedBy: "RECORD"
    followUpDate: "YYYY-MM-DD"
  evidenceRefs:
    - "restricted://sast/run-001"
    - "restricted://dast/run-002"
    - "restricted://authz/run-003"
~~~

### 37.1. Cách đọc báo cáo

- **Đếm repository** và **đếm source files** là hai KPI riêng.
- **CodeQL 513** và **Semgrep 662** không cộng thành 1.175 files vì có overlap.
- **Rest validated 18/28** là operation-level at-least-one-assertion, không tương đương **authz 39/64**.
- **Kotlin coverage gap** không bị che bởi Java/TS đã quét tốt.
- **Source SHA và deployment digest** phải cùng phiên bản security behavior cần đánh giá.
- **Gaps có owner và remediation date**, không chỉ mô tả “chưa đủ”.
- **Evidence references** bảo vệ token/PII; người review phải có quyền xem.
- **Verdict** chỉ áp cho scope, build và policy đã nêu, không là chứng nhận mọi lỗ hổng đều không tồn tại.

## 38. Những nguyên tắc quan trọng nhất khi sử dụng coverage để ra quyết định

1. **Định nghĩa mẫu số trước khi chạy scanner.** Không cho công cụ tự chọn tất cả những gì nó muốn đếm.
2. **Chỉ đo những đơn vị cùng loại.** Repo, file, LOC, route-method, GraphQL field, WebSocket action và role scenario không tự cộng được.
3. **Công bố mức bằng chứng.** Imported không phải exercised; exercised không phải validated.
4. **Không nhầm code coverage tests với source analysis coverage SAST.**
5. **Không nhầm scanner health với detector efficacy.** Scan đủ file vẫn có thể bỏ sót framework-specific weakness.
6. **Role testing phải có cả positive và negative controls**, tenant/owner/state/field khi liên quan.
7. **Dữ liệu bị loại trừ phải minh bạch.** Excluded có approval không tự là tested.
8. **Ghi đúng version, commit và ruleset.** Evidence stale không được dùng làm release pass.
9. **Coverage cao không bảo đảm an toàn tuyệt đối.** Nó chỉ giảm một loại uncertainty trong phạm vi được định nghĩa.
10. **Mọi gap quan trọng phải có owner, hành động và kỳ kiểm lại.** Một dashboard đẹp không tự sửa lỗi.

## Tài liệu tham khảo chính thức và khuyến nghị đọc tiếp

- [GitHub CodeQL — About the tool status page](https://docs.github.com/en/code-security/concepts/code-scanning/tool-status-page) — language/file coverage, scanned-file semantics, diagnostic exports và giới hạn compiled build.
- [GitHub CodeQL — Use the tool status page](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/use-the-tools-status-page-for-code-scanning) — xem scan health và file/rule detail.
- [GitHub CodeQL — Code scanning for compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) — no-build, autobuild, manual, Kotlin caveat.
- [GitHub CodeQL — Build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) — extraction và build modes.
- [GitHub CodeQL — Preparing code for analysis](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis) — database creation và source coverage considerations.
- [GitHub CodeQL — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) — alerts, severity và limitations.
- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST analysis, ignore settings, rule scope và CI.
- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — dataflow source/sink/propagation và engine limits.
- [Semgrep — Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules/) — positive/negative fixtures, ruleid và ok tests.
- [SonarQube Server — Code metric definitions](https://docs.sonarsource.com/sonarqube-server/2025.1/user-guide/code-metrics/metrics-definition) — line coverage/branch coverage/ncloc, tránh nhầm SAST scan coverage.
- [SonarQube Server — Analysis scope](https://docs.sonarsource.com/sonarqube-server/2025.1/project-administration/setting-analysis-scope) — files, source/test classifications và exclusions.
- [ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — import, API definition và openapi.urls.added.
- [ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — loggedin/loggedout/unknown per context/component.
- [ZAP — Automation Framework authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — context auth, automation configurations.
- [ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan/jobs/report và scan lifecycle.
- [ZAP — API Scanning](https://www.zaproxy.org/docs/docker/api-scan/) — API-focused DAST profile trong môi trường kiểm thử được phép.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — API1 BOLA, API3 Property Level, API5 BFLA.
- [OWASP — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) — object owner security testing.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope, authorization testing và evidence.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — route/method operation inventory.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default và authorization tests.

**Kết luận:** Với **DEVSECOPS_SAST_DAST**, câu hỏi “**đã quét bao nhiêu?**” chỉ có ý nghĩa khi biết **bao nhiêu kho mã/ngôn ngữ/file thực sự được phân tích, bao nhiêu endpoint được khám phá và gọi hợp lệ, và bao nhiêu tổ hợp role–operation–tenant–owner–state được kiểm bằng security oracle**. Giữ **tử số, mẫu số, source/build version, scan health, exclusions, confidence và evidence** cạnh mọi phần trăm. Nhờ vậy, Semgrep/CodeQL, SonarQube, ZAP và integration tests cung cấp một bức tranh DevSecOps có thể kiểm toán, thay vì một con số “100%” thiếu nền tảng.
