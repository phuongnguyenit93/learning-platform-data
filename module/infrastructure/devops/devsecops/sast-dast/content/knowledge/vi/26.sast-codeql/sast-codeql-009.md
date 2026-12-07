# Tích hợp CI và xuất SARIF theo khả năng của môi trường

## Mục tiêu, ngữ cảnh và điều kiện áp dụng

**CodeQL** giúp phân tích mã nguồn bằng cơ sở dữ liệu chương trình và các truy vấn bảo mật. Khi sử dụng trong CI/CD, câu hỏi không dừng ở “có tìm thấy cảnh báo hay không?”: cần chứng minh **nguồn mã được trích xuất đúng**, **truy vấn chạy đầy đủ**, **kết quả SARIF thuộc đúng commit**, và **nền tảng nhận báo cáo có quyền/khả năng xử lý định dạng ấy**. Một workflow chạy xanh, hoặc một file SARIF không chứa cảnh báo, đều không tự chứng minh ứng dụng không có lỗ hổng.

Bài thuộc chương **SAST với CodeQL**, module **DEVSECOPS_SAST_DAST**. Mục tiêu chung của module là **phân biệt SAST và DAST**, chọn kỹ thuật phù hợp để phát hiện lỗ hổng trong **mã nguồn lẫn ứng dụng đang chạy**, đọc/xác minh kết quả, xử lý cảnh báo sai và đưa phép kiểm tra vào **CI/CD** với các công cụ như **Semgrep, CodeQL, ZAP**.

Trọng tâm bài là **tích hợp CodeQL vào pipeline và xuất SARIF khi môi trường thực sự hỗ trợ**, thay vì giả định mọi CI, ngôn ngữ, phiên bản CLI, dịch vụ code scanning, license hoặc quyền truy cập có các tính năng giống nhau.

Sau bài, người học có thể:

1. Phân biệt **CodeQL database creation/extraction**, **query analysis**, **SARIF generation**, **upload/ingestion** và **PR/release gate** như các giai đoạn có trạng thái độc lập.
2. Chọn giữa **workflow CodeQL trên GitHub** và **CodeQL CLI trong CI tùy chỉnh**, có tính đến quyền, nguồn mã, license và giới hạn môi trường.
3. Thiết kế extraction/build cho **Java/Spring multi-module** và nhận diện trường hợp report xuất được nhưng một số module không được phân tích.
4. Dùng **query suites/packs** có version rõ; lưu source commit, database identity, rule revision và diagnostics.
5. Đọc cấu trúc **SARIF 2.1.0**, kiểm tra locations, rules, code flows và metadata trước khi upload hoặc dùng làm bằng chứng.
6. Phân biệt **analysis failure**, **coverage gap**, **raw finding**, **false positive**, **confirmed vulnerability** và **quyết định phát hành**.
7. Thực hành PoC, kiểm tra failure paths, bổ sung CodeQL với Semgrep/DAST ZAP ở nơi SAST không bao phủ hành vi runtime.

> **Phạm vi và an toàn:** Chỉ đánh giá source, CI runners, repositories và môi trường thử có quyền. Những file, commit, tổ chức, báo cáo và các đoạn lệnh ở đây đều **giả định**. Không chạy Gradle/CodeQL hay tải query packs trong bài này. Cú pháp, build modes, SARIF support, code scanning licensing, permissions và APIs có thể thay đổi; trước triển khai phải đối chiếu **phiên bản CodeQL CLI/GitHub Actions/consumer đang dùng**, thử trên fixture và kiểm tra yêu cầu sử dụng CodeQL đúng license.

## 1. CodeQL nằm ở đâu trong một chương trình DevSecOps?

### 1.1. CodeQL phân tích mã nguồn, không phải scanner HTTP

**SAST (Static Application Security Testing)** làm việc với mã, cú pháp, call graph, data flow, sink/source hoặc các models phù hợp. CodeQL xây **code database** biểu diễn chương trình và chạy queries để nhận diện những đường đi đáng nghi, chẳng hạn dữ liệu từ request tới SQL execution hoặc path traversal sink.

**DAST (Dynamic Application Security Testing)** quan sát **ứng dụng thực đang chạy**: status/body/headers, đăng nhập, cookies, role/tenant, state và routes. **ZAP** là một công cụ điển hình cho lớp kiểm tra này.

| Câu hỏi | CodeQL (SAST) | ZAP/Integration tests (DAST) |
| --- | --- | --- |
| Mã Java nối dữ liệu không đáng tin vào query? | Query/data flow có thể phát hiện | Có thể quan sát lỗi runtime, phụ thuộc reachability |
| Một API có giữ đúng object ownership giữa tenant A/B? | Có thể gợi ý thiếu guard khi model phù hợp, khó chứng minh mọi business policy | Test có kiểm soát bằng identities/fixtures A/B |
| Header bảo mật live staging có đúng? | Chỉ suy từ config/source nếu được model | Quan sát header runtime |
| Lớp code không được chạy bởi tests vẫn có sink nguy hiểm? | Có thể phân tích nếu code được extract | Không thấy nếu route không được reach |
| Query database thiếu một Java module? | Đây là **lỗi coverage của SAST** | Không thể bù bằng việc nói ZAP pass |
| Response WAF chặn trước ứng dụng? | Không quan sát response live | DAST phải phân biệt WAF denial với app policy |

**Semgrep** cũng là SAST, có thế mạnh khác ở rules/patterns/taint tùy engine. **Không so số alert của Semgrep và CodeQL để tuyên bố công cụ nào tốt hơn** khi rulesets, source coverage, mô hình hoặc runtime scope khác nhau.

### 1.2. Những cảnh báo CodeQL thường có cấu trúc

Một raw finding có thể liên quan:

- **Query ID/rule ID**: phát hiện điều kiện gì.
- **Source**: dữ liệu không tin cậy xuất phát từ đâu.
- **Propagation**: đi qua biến, method hoặc dữ liệu trung gian nào.
- **Sink**: thao tác có thể nguy hiểm.
- **Location**: file/dòng/column, đôi khi gồm code flows hoặc related locations.
- **Severity/level**: tín hiệu từ query/producer, **không tự đồng nghĩa TP hoặc CVSS**.

CodeQL giúp reviewer định hướng đọc mã. Tuy nhiên, **query result là một tín hiệu cần xác minh**: framework có sanitizer chưa model, guard ở tầng khác, business input constraints, dead code hoặc generated code có thể làm thay đổi kết luận.

### 1.3. Ba mục tiêu CI khác nhau

| Mục tiêu | Phép kiểm | Kết quả cần lưu |
| --- | --- | --- |
| **Developer feedback** | New/relevant findings ở commit/PR | Rule/location, link evidence, đúng diff và base |
| **Security assessment** | Truy vấn trên scope đã phê duyệt | Execution, coverage, rule/query revision, SARIF |
| **Release governance** | Có findings vượt policy hoặc gaps? | TP/FP/unknown, exceptions, gate decision và owners |

Một code scanning dashboard có thể hiển thị alert nhưng **không bảo đảm workflow đã thực hiện đủ source extraction**. Ngược lại, một CLI analysis local hoàn tất nhưng SARIF upload thất bại vẫn có thể có findings hợp lệ **ở local**, song ingestion/feedback chưa hoàn thành.

## 2. CodeQL có nhiều giai đoạn: đừng gom vào một trạng thái

### 2.1. Sơ đồ đường đi từ source tới security decision

~~~mermaid
flowchart TD
    A["PR / merge / scheduled CI"] --> B["Checkout source + capture revision"]
    B --> C["Resolve CodeQL CLI/action + query versions"]
    C --> D["Create CodeQL database + extract language/build"]
    D --> E{"Extracted intended modules?"}
    E -->|Không| F["EXTRACTION_FAILED / COVERAGE_PARTIAL"]
    E -->|Có| G["Run approved query packs/suites"]
    G --> H{"Query analysis completed?"}
    H -->|Không| I["ANALYSIS_FAILED / PARTIAL"]
    H -->|Có| J["Generate and validate SARIF"]
    J --> K["Retain SARIF + diagnostics + coverage sidecar"]
    K --> L{"Consumer/upload supported and permitted?"}
    L -->|Có| M["Upload / code scanning ingestion"]
    L -->|Không| N["Store restricted artifact; mark ingestion unavailable"]
    M --> O["Triage + correlate findings + assess release policy"]
    N --> O
    F --> O
    I --> O
    O --> P["Gate with distinct reasons and evidence"]
~~~

Điều quan trọng: **Giai đoạn upload không thể sửa lỗi extraction**. Nếu CodeQL database thiếu module thanh toán, upload SARIF thành công không làm kết quả trở nên đầy đủ.

### 2.2. Bảy trạng thái logic cần ghi riêng

| Giai đoạn | Tín hiệu pass | Failure/gap thường gặp |
| --- | --- | --- |
| **Environment** | CLI/action đúng version, quyền và dependencies | Tool missing, token/registry unavailable |
| **Database creation** | Database có language extraction phù hợp | Build fail, thiếu source/classpath, module skipped |
| **Query resolution** | Pack/suite nhận diện và version xác minh | Query pack không tải, dependency/suite sai |
| **Analysis** | Queries kết thúc, diagnostics hợp lệ | Timeout, OOM, query error |
| **Output** | SARIF được tạo và parse đúng schema | Missing/truncated/invalid file |
| **Ingestion** | Host chấp nhận report gắn đúng commit | Permission denied, API timeout, wrong ref |
| **Security decision** | Policy xử lý findings/coverage/exception | Gate không chạy, alert chưa triage, risk expiry |

Kết quả chi tiết hơn một chữ `success`:

~~~yaml
# Schema chuẩn hóa ví dụ, KHÔNG phải native CodeQL output.
codeql_assessment:
  run_id: "codeql-pr142-041"
  source_commit: "abc1234"
  cli_version: "approved-and-pinned"
  language: "java-kotlin"
  query_pack_ref: "approved-suite@revision-Q12"
  database:
    status: "COMPLETED_WITH_GAPS"
    expected_modules: ["api", "domain", "payments"]
    extracted_modules: ["api", "domain"]
  analysis:
    status: "COMPLETED"
    raw_findings: 0
  report:
    format: "SARIF 2.1.0"
    integrity: "VALID"
  ingestion:
    status: "COMPLETED"
  security_conclusion: "NO_FINDINGS_IN_EVALUATED_MODULES_ONLY"
  coverage: "PARTIAL"
  release_gate: "REVIEW_REQUIRED"
~~~

**Không có findings ≠ phân tích đủ nguồn mã ≠ ứng dụng an toàn.** Các status ở trên là **hợp đồng nội bộ để dạy khái niệm**, không phải enum gốc của CodeQL.

### 2.3. Một lỗi có thể tồn tại song song với một finding thật

Ví dụ:

~~~text
CodeQL database: extracted api and domain
Query result: SQL injection candidate in api
Payments module: not extracted
SARIF file: valid and uploaded

Correct assessment:
  Finding in api -> keep and triage.
  payments -> unassessed coverage gap.
  upload -> successful ingestion of partial result.
  release -> independent policy decision.
~~~

Không loại finding ở `api` vì payments chưa quét, cũng không tuyên bố payments sạch vì CodeQL có kết quả ở modules khác. Số report **valid** và phạm vi **complete** phải được kiểm tra độc lập.

## 3. Chọn phương thức tích hợp theo môi trường thật

### 3.1. CodeQL trên GitHub và CodeQL CLI tự quản

Hai phương thức thường được cân nhắc:

| Phương thức | Thường làm gì | Điều phải xác minh |
| --- | --- | --- |
| **GitHub CodeQL code-scanning workflow** | Actions setup/extract/analyze/upload theo capabilities của GitHub | License/eligibility, event, permissions, build mode, query config |
| **CodeQL CLI trong CI tùy chỉnh** | Tự quản database create/analyze/SARIF và artifacts | CLI access/license, build, suite versions, host importer |
| **CI khác gọi CodeQL CLI** | GitLab/Jenkins/Azure/other runner thực thi commands | SARIF consumer compatibility, feedback channel, quyền API |
| **Hybrid** | Local analysis với dashboard/issue tracker tập trung | Hai trạng thái local output và remote ingestion, data handling |

**Không phải môi trường nào cũng có code-scanning UI hoặc quyền upload SARIF.** Khi chỉ được phép chạy CLI và lưu artifacts, bài học vẫn áp dụng; cần **nêu giới hạn** chứ không giả định PR sẽ có annotation.

### 3.2. Các khả năng cần kiểm chứng theo phiên bản và plan

- **CodeQL CLI có sẵn và được phép dùng** trong hoàn cảnh tổ chức?
- **GitHub CodeQL Action** có thể chạy trên repository event/visibility/plan đó?
- Ngôn ngữ **Java/Kotlin**, build mode và query suites nào thực được hỗ trợ?
- Runner có **JDK/Gradle/Maven**, network và permissions phù hợp?
- GitHub **code scanning / SARIF upload** có sẵn, token có `security-events: write` khi cần?
- Host khác có chấp nhận **SARIF** trực tiếp, hay cần converter sang schema riêng?
- Workflow PR từ fork có được phép dùng secrets/privileged publish job?
- Có yêu cầu dùng query packs **offline** hoặc không xuất source ra SaaS?

Một tiêu chí chưa được thử phải đánh `UNKNOWN/NOT_SUPPORTED_IN_TESTED_MODE`, không tự cho pass vì cùng tên sản phẩm.

### 3.3. Chọn chiến lược theo loại pipeline

| Event | Mục tiêu chính | Điều kiện đi kèm |
| --- | --- | --- |
| **Pull request** | Feedback CodeQL sớm, không đưa new high-risk code vào main | Baseline/diff, đúng commit, phù hợp build cost |
| **Merge/main branch** | Analysis toàn phạm vi repo/app theo policy | Database extraction, query suite, SARIF validity |
| **Scheduled scan** | Queries rộng hơn, rule/query cập nhật và legacy debt | Thống kê drift, không blame PR sai |
| **Release candidate** | Tổng hợp verified SAST/DAST và exceptions | Đúng code artifact/deployment |
| **Staging DAST** | ZAP/API integration trên ứng dụng chạy | AuthN/AuthZ baseline, fixtures, ROE |

Không gọi một PR scan diff-only là **full repository secure**. Không yêu cầu DAST active chạy trên PR production chỉ vì SAST cần code scanning feedback.

## 4. Tiền điều kiện cho Java/Spring: source, build, extraction

### 4.1. Vì sao CodeQL cần code database?

Trước khi chạy query, CodeQL cần **trích xuất mã nguồn thành cơ sở dữ liệu** cho ngôn ngữ được hỗ trợ. Với một project Java/Spring, điều này có thể cần:

- Repository checkout đúng revision; biết source root của monorepo.
- JDK/toolchain thích hợp với dự án.
- Maven/Gradle hoặc hệ build tương ứng, dependencies/classpath và module graph.
- Generated sources/annotation processors khi cần phân tích đúng.
- Query/CLI version, extractor support cho Java/Kotlin.
- Quyền truy cập dependency registry, cache, network và runner resources.

**Một SARIF được tạo sau database creation không bảo đảm mọi Java module đã được extract.** Nhiệm vụ của CI integration là đưa ra **bằng chứng phạm vi**.

### 4.2. Build modes và mức độ phù hợp

Các workflow CodeQL hiện đại có thể đưa ra những chế độ tương đương **no-build / autobuild / manual build** cho từng ngôn ngữ, nhưng **tên, khả năng hỗ trợ và giới hạn tùy version/environment**. Không mặc định ngôn ngữ/build setup nào cũng nhận mọi chế độ.

| Lựa chọn | Tình huống thường hợp lý | Rủi ro cần kiểm |
| --- | --- | --- |
| **No-build / none**, khi được hỗ trợ | Muốn giảm setup/chi phí với ngôn ngữ phù hợp | Thiếu build-generated info, giới hạn language/model |
| **Autobuild** | Repository có build dễ nhận diện và runner chuẩn | Chọn sai project/toolchain, bỏ module |
| **Manual build** | Multi-module, custom Gradle/Maven, code generation | Build cost, credentials, side effects, không cover tất cả module |
| **Tạo databases riêng** | Monorepo nhiều thành phần/ngôn ngữ | Mapping target/suite/artifact, aggregate results đúng |

**Manual build** cho độ kiểm soát cao nhưng phải xây ra **phạm vi extract có chứng cứ**. Một lần `gradlew assemble` thành công chưa chắc đã build module con không được task graph tham chiếu; một lần compile thất bại không tự động chứng minh database hoàn toàn rỗng.

### 4.3. Ví dụ monorepo và target inventory

~~~text
commerce-platform/
  api/                  Java/Spring REST handlers
  domain/               Java entities and policies
  billing/              Java multi-module library
  payments/             Java payment processor
  web/                  TypeScript SPA
  build.gradle.kts
  settings.gradle.kts
  security/
    codeql-queries/     Reviewed queries (nếu tổ chức có)
~~~

Một scope manifest cho CI:

~~~yaml
# Do tổ chức tự định nghĩa, không phải native CodeQL config.
planned_codeql_scope:
  commit: "abc1234"
  java:
    source_roots: ["api", "domain", "billing", "payments"]
    expected_modules: 4
    build_target: "approved full Java build task"
  typescript:
    source_roots: ["web"]
    expected_modules: 1
    build_target: "appropriate supported language mode"
  exclusions:
    - path: "generated/external"
      approved_by: "security-architecture"
      reason: "third-party generated sources evaluated elsewhere"
~~~

Các con số chỉ minh họa. Tổ chức cần phân biệt **source file inventory, extracted database statistics và applied query scope** thay vì suy rằng “có thư mục thì đã được quét”.

### 4.4. Những dấu hiệu extraction bị thiếu

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
| --- | --- | --- |
| Database create thành công nhưng ít Java files | Build command chỉ compile module `api` | So expected modules/compilation units |
| Không thấy generated Java sources | Annotation processor không chạy hoặc output path khác | Kiểm tra build/extractor diagnostics |
| Kotlin files không được model như kỳ vọng | Language/build mode hoặc extractor version không phù hợp | Kiểm tra support matrix đúng version |
| Build lỗi dependency/classpath | Registry/network/credentials/JDK | Sửa toolchain và thử trên fixture |
| Query finds 0 results | Có thể không lỗi, hoặc database thiếu scope | Kiểm tra extraction/queries trước khi diễn giải |
| Java sources được copy ngoài repo root | Source root/path mapping sai | Xác định nơi CodeQL thu thập |
| Security module bị bỏ do task graph | Build không cover module | Bổ sung task hoặc databases theo kiến trúc |
| Query run ngắn bất thường | Query suite ít rules hoặc database trống | Đối chiếu query count và extraction |

**Đừng chọn build nhẹ nhất chỉ để pipeline xanh** nếu nó không xây database đủ cho yêu cầu bảo mật. Nếu cần giới hạn phạm vi PR để giảm thời gian, báo rõ scope đó.

### 4.5. Ngôn ngữ hỗn hợp không thể dùng “một lệnh Java” cho tất cả

Trong monorepo Java + TypeScript, phải xem:

- CodeQL action/CLI có hỗ trợ language IDs và databases riêng ra sao?
- Query packs của Java/Kotlin và JavaScript/TypeScript có khác nhau không?
- Generated JSP/templating, dependency scripts và framework metadata có được model?
- Upload SARIF đa ngôn ngữ có giữ categories/automation IDs để tránh trùng không?
- Đâu là **source of truth về các ngôn ngữ phải kiểm tra**?

Không suy từ báo cáo Java `0 results` rằng module TypeScript SPA đã qua SAST. Nếu TypeScript không thuộc CodeQL setup này, ghi `NOT_EVALUATED_BY_CODEQL` và đánh giá bằng pipeline phù hợp.

### 4.6. Quyền, build side effects và dependency safety

Một build Java trong CI có thể **chạy plugin, script và code generation**. Với PR từ fork, build đó không mặc nhiên an toàn để chạy cùng credential có quyền cao. Cần:

1. Runner cô lập, giới hạn quyền filesystem/network.
2. Token registry read-only trong phạm vi hợp lệ hoặc proxy cache an toàn.
3. Không cấp secret production cho untrusted source.
4. Pin/verify JDK, build tool, action images, query dependencies khi phù hợp.
5. Không paste source/private credentials vào public logs.
6. Giới hạn time/memory; giữ diagnostics khi build fail.

Một CodeQL query kết quả chính xác nhưng quá trình extraction làm lộ dependency secret **vẫn là tích hợp không an toàn**.

## 5. Ví dụ CodeQL CLI: tạo database, phân tích và xuất SARIF

### 5.1. Không có một lệnh chung chạy được mọi môi trường

Đoạn sau **chỉ minh họa thứ tự**, không được xem là lệnh CI sẵn sàng copy:

~~~bash
# THAO TÁC GIẢ ĐỊNH trên repo và JDK/Gradle được cấp quyền.
# Kiểm tra CLI options, language identifier và query reference
# với đúng CodeQL CLI version và build environment đã pin.
codeql database create codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon assemble"

mkdir -p reports
codeql database analyze codeql-db \
  "<APPROVED_QUERY_SUITE_OR_PACK>" \
  --format=sarif-latest \
  --output=reports/codeql-results.sarif
~~~

**Điểm cần điều chỉnh trước khi chạy thực:**

- `java-kotlin` và build mode phải đúng support matrix của phiên bản được dùng.
- Lệnh build phải thực sự compile những Java modules đã cam kết đánh giá.
- Query reference là placeholder, không phải một file pack có thật; cần chọn **suite/pack được hỗ trợ** và pin release/revision.
- `--format=sarif-latest` là một yêu cầu output theo CLI; **xác minh kết quả cụ thể được consumer chấp nhận**.
- Thư mục `reports/` phải có trước và phải được phân quyền artifact phù hợp.
- CLI availability/license/tool version và runners phải được xác nhận.

Đừng dùng `codeql database analyze` để suy **database extraction scope**: analysis chỉ chạy với những thứ đã có trong database.

### 5.2. Ví dụ minh họa cho Maven

Nếu dự án dùng Maven, build command có thể là:

~~~bash
# BÀI TẬP MINH HỌA, cần review dự án/tool options.
codeql database create codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests package"
~~~

Không mặc định `-DskipTests` phù hợp mọi dự án; có nơi tests/generation đóng vai trò tạo source cần thiết, và có nơi build plugins thực thi thao tác ngoài ý muốn. Phải **chọn command đáp ứng extraction và độ an toàn** dựa trên hệ build thật.

### 5.3. Giữ database, log và source revision

Một record cho CI:

~~~json
{
  "assessmentId": "codeql-pr142-run041",
  "sourceRevision": "abc1234",
  "cliVersion": "approved-pinned-version",
  "languageId": "java-kotlin",
  "buildMode": "manual",
  "buildCommandRef": "reviewed-ci-build-command",
  "expectedModules": ["api", "domain", "billing", "payments"],
  "extractedModules": ["api", "domain", "billing"],
  "databaseState": "COMPLETED_WITH_GAPS",
  "querySuiteRef": "approved-suite@Q12",
  "queryAnalysisState": "COMPLETED",
  "sarifRef": "restricted-artifact/run041/codeql-results.sarif"
}
~~~

Đây là **metadata sidecar do nhóm tự tạo**, không phải JSON CodeQL CLI xuất sẵn. Nếu không có API cho `extractedModules`, thiết kế **phương pháp thu bằng chứng** từ extraction diagnostics/build/module inventory; không tự điền đủ chỉ vì command exit 0.

### 5.4. Cần giữ những gì khi database creation lỗi?

Nếu create thất bại, báo:

~~~text
Stage: DATABASE_CREATION
Status: FAILED
Reason: build returned nonzero / extractor error
Source commit: abc1234
Language: java-kotlin
Target modules: api, domain, billing, payments
Known completed extraction: only if verified
SARIF: NOT_AVAILABLE / NOT_TRUSTWORTHY
Security conclusion: NOT_EVALUATED_AS_REQUIRED
Owner: build + security tooling
~~~

**Không xuất một SARIF rỗng thay thế để upload cho đẹp**. Một quality gate đúng phải nhận diện `DATABASE_CREATION_FAILED` trước khi xem có findings hay không.

### 5.5. CLI command thành công nhưng security finding vẫn có

CodeQL là **công cụ phân tích và báo cáo**, không phải bộ phát hành cuối. Tùy CLI/suite, analysis có thể kết thúc hợp lệ và sinh SARIF có alerts trong khi exit code biểu diễn **thực thi thành công**. Ngược lại, non-zero có thể báo lỗi công cụ/queries. Vì thế:

- Đọc **exit semantics đúng lệnh và phiên bản**.
- Không đặt `exit 0 ⇒ application secure`.
- Không đặt `any non-zero ⇒ confirmed vulnerability`.
- Tách **raw analysis findings** khỏi **policy gate**.
- Nếu cần chặn pull request theo severity, xây policy với **bằng chứng triage** hoặc dùng cơ chế quản trị được nền tảng hỗ trợ.

### 5.6. Kiểm tra output format

Trong CLI được chọn, xác minh:

1. Tên format/flag được hỗ trợ.
2. SARIF thực có `version` nào.
3. File được tạo và parse được, có `runs[]`.
4. `tool.driver.name/version`, `ruleId`, locations đúng.
5. Path tương đối source root/URI phù hợp consumer.
6. Report đúng **CI run / commit / language / query pack**.
7. Có thêm logs/sidecar chứng minh coverage và diagnostics.

**SARIF generation thành công không chứng minh upload thành công**. Hai trạng thái phải được báo riêng.

## 6. GitHub Actions: workflow CodeQL trong PR và main

### 6.1. Sử dụng setup phù hợp quyền và repository

GitHub có những workflow/tác vụ CodeQL do nền tảng cung cấp. Các thuật ngữ **default setup**, **advanced setup**, **init**, **autobuild**, **analyze** thể hiện những mức tự động hóa khác nhau tùy repository và phiên bản tính năng.

Trước khi bật:

- Repo có **quyền truy cập code scanning/CodeQL** trong plan/visibility/chính sách tổ chức?
- Source language và **build mode** của CodeQL action được hỗ trợ?
- PR/fork event có quyền phù hợp để run hoặc upload?
- Có cần **manual build** để trích xuất đủ Java modules?
- Query suite nên dùng built-in hay custom query pack?
- Có phân quyền **security-events**/token cho upload và status checks?
- Có được phép gửi dữ liệu findings/source snippets lên host?

Không buộc một repository chỉ có GitLab/Jenkins phải chuyển sang GitHub nếu CodeQL CLI và SARIF consumer đã đáp ứng yêu cầu; mỗi môi trường có giới hạn riêng.

### 6.2. Sơ đồ workflow CodeQL trên GitHub

~~~mermaid
flowchart LR
    PR["PR or push"] --> C["Checkout repo and record source ref"]
    C --> I["CodeQL init/setup"]
    I --> B["Autobuild or reviewed manual build"]
    B --> A["Analyze approved query suites"]
    A --> R["SARIF + diagnostics + code-scanning upload"]
    R --> F["Code scanning alerts / PR feedback if enabled"]
    R --> Q["Independent assessment quality gate"]
    F --> D["Triage, exceptions, remediation"]
    Q --> D
~~~

**Không phụ thuộc chỉ vào code scanning UI** để biết Java extraction đầy đủ. Thêm **module inventory/diagnostics** và policy cho những gì không được đánh giá.

### 6.3. Workflow YAML tham khảo, chưa phải production

~~~yaml
# GIẢ ĐỊNH: ACTION_SHA và cấu hình build cần thay bằng giá trị đã kiểm chứng.
# Cần kiểm tra codeql-action version/plan/event permissions trước khi chạy.
name: CodeQL SAST example
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read
  security-events: write

jobs:
  codeql:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_SHA

      - uses: github/codeql-action/init@ACTION_SHA
        with:
          languages: java-kotlin

      - name: Build the reviewed Java modules
        run: |
          ./gradlew --no-daemon assemble

      - uses: github/codeql-action/analyze@ACTION_SHA
~~~

Đây là **skeleton minh họa cách init → build → analyze**, không triển khai đủ một workflow bảo mật: không có action SHA thật, chưa kiểm chứng build mode, chưa pin queries, chưa thu riêng các trạng thái lỗi/coverage, chưa xử lý fork PR và retention. Trước triển khai phải đối chiếu tài liệu **CodeQL action major version** và cách cấu hình build manual/autobuild hiện hành. Không mặc định `security-events: write` luôn khả dụng hoặc an toàn cho mọi PR.

### 6.4. Query suites và language matrix

Một số workflow có thể cấu hình `queries` hoặc custom config, tùy action version:

~~~yaml
# FRAGMENT Ý TƯỞNG, KHÔNG PHẢI ĐƯỜNG DẪN SUITE THỰC.
with:
  languages: java-kotlin
  queries: "<REVIEWED_QUERY_SUITE_OR_CONFIG>"
~~~

Một project có thể chọn suite mặc định, security-extended hoặc custom packs **nếu được hỗ trợ**. Cần ghi lý do về **precision, runtime, coverage, queries disabled/enabled**; không dùng một identifier đoán bừa. Một truy vấn custom không hợp lệ không nên khiến pipeline “no alerts”.

### 6.5. Permissions và pull requests từ fork

Một PR từ fork có thể bị hạn chế token/secrets. Với code scanning upload, quyền **`security-events: write`** là nhạy cảm, và hành vi trên events/repository có thể khác. Đừng thiết kế workflow mà:

- Checkout mã PR không tin cậy rồi chạy build scripts với token có quyền admin/write cao.
- Đặt personal access token toàn tổ chức vào secrets cho mọi PR.
- Dùng privileged event mà không kiểm soát sự kiện/execution boundary.
- Đọc/upload private source hoặc full SARIF ra artifact có quyền xem rộng.

Nếu scan chạy được nhưng upload bị chặn vì quyền, ghi **local analysis outcome** và **INGESTION_FAILED** riêng. Nếu required scan không chạy được ở fork, chính sách phải ghi **NOT_EVALUATED_FOR_EVENT**, không tự gắn PASS.

### 6.6. PR check, code scanning alert và required gate là ba thứ

| Thành phần | Có thể thực hiện | Không tự bảo đảm |
| --- | --- | --- |
| **CodeQL analysis job** | Extract/analyze, tạo báo cáo | Security policy pass |
| **Code scanning UI** | Hiển thị alert, file/line/flows | Đã extract hết modules |
| **PR status/check** | Hiển thị success/failure workflow | TP/FP và risk acceptance |
| **Branch protection/required check** | Chặn merge theo trạng thái cấu hình | Tool coverage đúng nếu validator yếu |
| **Policy gate tùy chỉnh** | Tổng hợp coverage, findings, exceptions | Phát hiện tự động mọi lỗ hổng |

Một GitHub Actions `analyze` step hoàn tất là bằng chứng **một giai đoạn công cụ**, không phải bằng chứng “mọi truy vấn đã có kết quả âm tính” hoặc “release được phép”.

### 6.7. Nếu workflow có nhiều ngôn ngữ hoặc matrix

Một repository Java + JS có thể dùng **matrix jobs** cho language databases/analyses. Cần:

- Đặt **language/database/query category** rõ cho mỗi job.
- Không gộp `java-kotlin` thành trạng thái pass khi JS job fail nếu policy yêu cầu cả hai.
- Thu đủ SARIF/artifacts từ **mọi matrix job**.
- Kiểm soát unique categories và identities khi upload nhiều reports.
- Ghi một job **CANCELLED/SKIPPED/FAILED** khác với `no findings`.
- Không dùng output của build run trước khi GitHub rerun jobs ở commit mới.

Một gateway quyết định release có thể trả `SAST_PARTIAL` dù CodeQL Java pass, nếu TypeScript là phạm vi bắt buộc nhưng chưa được đánh giá.

## 7. GitLab CI/CD, Jenkins và pipeline không có GitHub code scanning

### 7.1. Không đồng nhất chạy CodeQL và quyền sử dụng code scanning

Một tổ chức có thể lưu nguồn trên GitLab, chạy CI bằng Jenkins và dùng một kho evidence nội bộ. Trong trường hợp ấy:

1. **Xem điều kiện cấp phép/khả dụng của CodeQL CLI** cho repository và tổ chức.
2. Chuẩn bị runner phù hợp cho language extraction/build.
3. Chạy `codeql database create` và `codeql database analyze` theo phiên bản/command được review.
4. Sinh **SARIF** khi CLI hỗ trợ và chuẩn hóa execution/coverage metadata.
5. Lưu SARIF ở **restricted CI artifacts** hoặc import vào consumer **có hỗ trợ**.
6. Nếu dùng tracker/AppSec manager, cần adapter có schema/owner/dedup rõ.
7. Áp gate bằng chính sách riêng, không giả định host tự chặn merge.

Điều này **không** đảm bảo mọi SaaS/CI có quyền tiếp nhận CodeQL SARIF. Chức năng Code Scanning là sản phẩm/dịch vụ riêng với yêu cầu về repository, API, role và plan.

### 7.2. GitLab CI: skeleton thu SARIF và đánh giá

~~~yaml
# KHUNG KIẾN TRÚC, scripts và image cần được triển khai/review.
# Không phải job được kiểm thử hoặc giấy phép sử dụng CodeQL.
stages: [codeql, assess]

codeql_scan:
  stage: codeql
  image: "<REVIEWED_CODEQL_RUNNER_IMAGE>"
  script:
    - scripts/ci/run-codeql-with-metadata.sh
  artifacts:
    when: always
    paths:
      - restricted-reports/codeql/

codeql_quality_gate:
  stage: assess
  script:
    - scripts/ci/validate-codeql-assessment.sh
    - scripts/ci/evaluate-security-policy.sh
~~~

Đây là **pseudoconfig với placeholders**. Một upstream job thất bại có thể khiến downstream job **không chạy** theo semantics của GitLab stages/rules/needs/when. Triển khai phải đảm bảo **validator và artifact collector vẫn có bằng chứng** để đưa ra một trạng thái **failure**, không để merge được phép vì gate bị skipped.

**GitLab Security Report UI** có thể đòi **schema báo cáo riêng**. Đừng đặt tên SARIF thành `gl-sast-report.json` rồi cho là đã tích hợp; phải kiểm tra **CodeQL SARIF importer/converter** và các yêu cầu theo GitLab version/plan. Nếu không có importer, dùng **generic artifacts + external triage** và báo đúng giới hạn.

### 7.3. Jenkins

Một Jenkins Pipeline có thể chạy CodeQL CLI và lưu SARIF:

~~~groovy
// SKELETON, không phải Jenkinsfile chạy độc lập.
pipeline {
    agent { label 'reviewed-isolated-agent' }
    stages {
        stage('CodeQL assessment') {
            steps {
                sh 'scripts/ci/run-codeql-with-metadata.sh'
            }
        }
        stage('Security assessment quality') {
            steps {
                sh 'scripts/ci/validate-codeql-assessment.sh'
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'restricted-reports/codeql/**',
                             allowEmptyArchive: true
        }
    }
}
~~~

**Giới hạn của khung:** chưa xử lý validator chạy khi scan stage failed, chưa pin tool image/license, secrets, job permissions và report upload. `allowEmptyArchive: true` chỉ giúp quá trình archive không tự hỏng khi thiếu file; nếu **report bắt buộc bị thiếu**, quality gate phải **phát hiện và fail**. Không để Jenkins `UNSTABLE/catchError` tự biến thành security PASS.

### 7.4. Một CI không hỗ trợ SARIF visualization vẫn có thể dùng CodeQL

Nếu môi trường chỉ cho phép:

~~~text
CodeQL CLI
→ SARIF file + run diagnostics
→ restricted artifact store
→ internal normalizer
→ tracker/API notification
→ release gate with evidence
~~~

thì vẫn có thể tạo chương trình SAST đáng tin. Tuy nhiên **PR inline annotations/code-scanning view** phải được báo `NOT_AVAILABLE` hoặc `NOT_TESTED` nếu host không hỗ trợ. **Không mô tả “SARIF exported” thành “PR feedback integrated”** khi thiếu bước ingestion/presentation.

### 7.5. Một adapter cho SARIF cần kiểm tra những điều kiện

- Consumer parse **SARIF 2.1.0** và đúng giới hạn field/file size.
- Repository path, source root, commit/branch mapping được nhận diện.
- Một SARIF có nhiều `runs` không bị bỏ qua.
- Query/rule IDs, message, location, code flows, confidence/severity được giữ theo khả năng.
- Finding dedup/reopen không chỉ dựa dòng code.
- Raw CodeQL SARIF vẫn được giữ để audit; conversion mất nghĩa phải được công bố.
- Fail upload/parse khác fail CodeQL analyze.
- Import thiếu trang hoặc error không thành “zero findings”.
- Report ở artifact store có access control/retention và được redacted.

## 8. Query suites và packs: định nghĩa chính xác đang kiểm tra điều gì

### 8.1. Query pack khác build database

Một database có thể chứa nhiều source files nhưng query suite chỉ có một số loại truy vấn. Ngược lại, query pack nhiều rules cũng không giúp phân tích một module **không được extract**.

~~~text
Code database: What code facts are available?
Query suite: Which properties/vulnerabilities will be checked?
SARIF: Which results were emitted by those queries?
Policy: Which results/gaps require remediation or release hold?
~~~

Đó là **bốn câu hỏi**, không một câu “CodeQL đã chạy chưa?”.

### 8.2. Từ built-in queries đến custom queries

| Lựa chọn | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Built-in/default security suite | Bắt đầu kiểm tra phổ biến | Không bao phủ business-specific models |
| Security-extended/quality suites khi hỗ trợ | Muốn tăng coverage/loại findings theo policy | Chạy lâu hơn, tăng FP/triage |
| Custom CodeQL queries | Framework/helper/protocol đặc thù | Lỗi logic query hoặc dependency drift |
| Custom data-flow models | Source/sink/sanitizer/guard không mặc định nhận diện | Model sai tạo FP/FN |
| Mixed approved suites | Tối ưu theo threat model | Duplicate rule IDs, reporting overlap |

Không tự nói “security-extended luôn tốt nhất” hoặc “một suite duy nhất không có FP”. Chọn dựa trên **threat model, positive/negative tests và ngân sách CI**.

### 8.3. Vì sao phải pin query pack revision?

Hai lần quét cùng source nhưng khác query versions có thể cho số alerts khác nhau:

~~~text
Run R1:
  source: abc1234
  query suite: Q12
  CodeQL findings: 8

Run R2:
  source: abc1234
  query suite: Q13
  CodeQL findings: 3

Invalid inference:
  "Five vulnerabilities were fixed."
~~~

Có thể queries thay logic, sanitizer model tốt hơn, rule bị bỏ, scope khác hoặc parser/version thay. Để kết luận **đã sửa**, phải có **code change + retest trên cùng loại phép kiểm đủ tin cậy**.

### 8.4. Test query/model với positive và negative fixtures

Ví dụ Java/Spring:

| Fixture | Ground truth / lý do | Điều kỳ vọng |
| --- | --- | --- |
| `SQL-P01` | Request parameter nối vào JDBC SQL | Candidate taint path được nhận |
| `SQL-N01` | JDBC `PreparedStatement` parameter binding | Không báo theo rule expectation |
| `PATH-P01` | Untrusted path tới unsafe filesystem sink | Candidate path traversal |
| `PATH-N01` | Path normalized + validated root constraints | Không báo nếu model đúng |
| `AUTH-P01` | Endpoint trả object khác owner không kiểm quyền | CodeQL có thể gợi ý nếu query/model hỗ trợ; integration test xác minh |
| `AUTH-N01` | Verified principal + object policy guard | Không báo hoặc phải triage FP |
| `SSRF-P01` | Input điều khiển outbound URL tới HTTP client | Candidate SSRF |
| `SSRF-N01` | Host allowlist + safe resolver/URL policy | Không báo khi model phù hợp |

**Không phải built-in CodeQL query nào cũng được thiết kế để pass mọi fixture trên**. Đây là bài tập đánh giá suite/custom model, không phải lời hứa built-in engine phát hiện mọi lớp lỗi.

### 8.5. Một lỗ hổng business authorization cần nhiều phép kiểm

CodeQL có thể thấy:

~~~java
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable String id) {
    Order order = repository.findById(id).orElseThrow();
    return mapper.toDto(order);
}
~~~

Nhưng để kết luận BOLA, cần biết:

- Principal nào được framework xác minh?
- Repository method có filter theo tenant/owner không?
- Service/policy aspect hoặc row-level security có guard hợp lệ không?
- Endpoint có được route tới trong deployment không?
- Business sharing policy có cho phép user B xem order A không?

Do đó **query result của CodeQL là ứng viên**, còn **authorization integration test hoặc ZAP DAST trên test fixtures** có thể là bằng chứng behavior. Không mặc định `findById` là lỗ hổng hoặc `no CodeQL finding` nghĩa không có BOLA.

### 8.6. Query pack dependencies và integrity

Khi tải query packs từ bên ngoài:

- Xác thực nguồn/registry và permissions.
- Pin/review version hoặc digest theo cơ chế hỗ trợ.
- Không cho untrusted PR tự đổi suite để bỏ detection.
- Ghi lỗi resolve dependencies.
- Xem thay đổi rule IDs/sanitizer models sau upgrade.
- Tạo fixture chạy khi nâng CLI/query pack.

Một query suite không tải được nhưng aggregator vẫn tạo SARIF rỗng là **tool/config failure**, không phải kết quả SAST sạch.

## 9. SARIF 2.1.0: bản đồ đọc kết quả CodeQL

### 9.1. SARIF là chuẩn trao đổi kết quả tĩnh

**SARIF (Static Analysis Results Interchange Format)** là JSON tiêu chuẩn để biểu diễn **kết quả phân tích tĩnh**. Với CodeQL, SARIF giúp đưa query findings tới code scanning UI hoặc hệ thống quản lý security findings khi consumer hỗ trợ. Một file có thể chứa nhiều `runs`, `results` và metadata của scanner.

Điểm phải phân biệt:

- **Syntactically valid JSON** chưa chắc là **valid SARIF**.
- **Valid SARIF** chưa chắc **consumer chấp nhận**.
- **Consumer accepted** chưa chắc **quét đủ modules/queries**.
- **Zero results** chưa chắc **không có lỗ hổng**.

### 9.2. Những trường cần hiểu

| SARIF field | Ý nghĩa thực tế | Giới hạn |
| --- | --- | --- |
| `version` | SARIF format version | Consumer có thể chỉ nhận version nhất định |
| `$schema` | Schema URI nếu producer ghi | Không đồng nghĩa đã validate |
| `runs[]` | Một hoặc nhiều analysis runs | Không bỏ qua run thứ hai |
| `tool.driver` | Tên/phiên bản tool, rule metadata | Không chứa mọi thông tin database scope |
| `tool.driver.rules[]` | Rule IDs, descriptions, properties | Không tự chứng minh query đã chạy đủ |
| `results[]` | Findings được emitter ghi | Rỗng có thể do coverage/config sai |
| `result.ruleId` | Query/rule liên quan | Tên rule có thể thay giữa versions |
| `result.level` | Level của result theo producer | Không phải verdict TP/CVSS |
| `message.text` | Thông điệp finding | Nội dung không tin cậy, cần escape |
| `locations[]` | Source path, line/region | Cần map đúng commit/root |
| `codeFlows` | Các đường liên quan khi có | Không phải mọi query/result đều có |
| `relatedLocations` | Các vị trí liên quan nếu có | Consumer có thể hiển thị khác |
| `partialFingerprints` | Gợi ý ghép finding qua lần quét nếu producer cung cấp | Không phải identity tuyệt đối |
| `invocations` | Diagnostics/run info khi có | Không đảm bảo đầy đủ extraction evidence |
| `automationDetails` | Nhãn run/category tùy producer | Cần tránh va chạm khi nhiều analyses |

Một field có thể **tùy chọn** trong SARIF hoặc producer không xuất. **Đọc schema và report thực**, không suy từ danh sách rằng mọi key phải có.

### 9.3. Ví dụ SARIF-shaped result rút gọn

~~~json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "version": "example-pinned-version",
          "rules": [
            {
              "id": "example/sql-query",
              "shortDescription": {
                "text": "Potential SQL injection path"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "example/sql-query",
          "level": "warning",
          "message": {
            "text": "Review data reaching dynamic SQL construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "api/src/main/java/example/OrderRepository.java"
                },
                "region": {
                  "startLine": 42
                }
              }
            }
          ],
          "codeFlows": [
            {
              "threadFlows": [
                {
                  "locations": [
                    {"location": {"message": {"text": "Input arrives"}}},
                    {"location": {"message": {"text": "Reaches SQL sink"}}}
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là **ví dụ SARIF-shaped phục vụ đọc cấu trúc**, không phải output thực của CodeQL; paths, rule IDs và codeFlow locations đều rút gọn. Một **consumer/schema validator thực** có thể yêu cầu chi tiết hoặc ràng buộc khác. Khi thực hành, phải dùng **SARIF generated by tested CLI**, verify với SARIF schema và mở kết quả trong consumer.

### 9.4. Mapping source paths và commit

Một file trong database có thể xuất hiện với path:

~~~text
Runner source root:
  /opt/runner/work/commerce-platform/api/src/.../OrderRepository.java

Repository source path:
  api/src/.../OrderRepository.java

PR head:
  abc1234
~~~

Nếu SARIF có absolute runner path hoặc base URI mà consumer không hiểu, annotation không đến đúng code. Cần:

1. Xác nhận **repository root/source-root** tại scan.
2. Cân nhắc `uri`, `uriBaseId`/`originalUriBaseIds` khi producer cung cấp.
3. Kiểm tra **line/column** đúng ở source revision thực.
4. Phân biệt renamed/generated/submodule/symlink files.
5. Kiểm tra **SARIF thuộc đúng head/merge commit**, không dùng stale report.
6. Với findings ngoài PR diff, chấp nhận **code-scanning alert/summary** thay vì ép inline review comment.

### 9.5. Code flows giúp triage nhưng không tự chứng minh exploit

CodeQL có thể biểu diễn `source → propagation → sink` trong SARIF. Khi đánh giá:

- Nguồn có thật sự do input không tin cậy kiểm soát?
- Đường gọi có thể thực thi trong cấu hình deployment không?
- Có sanitizer/validator/framework guard **chưa được query model**?
- Sink có thực thi action nguy hiểm với giá trị tainted không?
- Có data type/business constraint làm thay đổi exploitability?
- Code revision có khớp report không?

Không tự coi một đường code flow là bằng chứng **remote exploit** khi chưa hiểu framework/runtime context. Với behavior endpoint, kết hợp kiểm thử động trong môi trường được cấp quyền.

### 9.6. SARIF không tự có tất cả execution/coverage metadata

Một sidecar nên chứa:

~~~yaml
# Metadata nội bộ ví dụ, không thuộc SARIF native contract.
codeql_sarif_sidecar:
  assessment_id: "codeql-run-041"
  source_commit: "abc1234"
  database_ref: "restricted/codeql-db-041"
  language: "java-kotlin"
  expected_modules: 4
  extracted_modules: 3
  query_suite_ref: "Q12"
  cli_version: "pinned"
  database_creation: "PARTIAL"
  analysis_execution: "COMPLETED"
  sarif_status: "VALID"
  upload_status: "SUCCEEDED"
  coverage: "PARTIAL"
  conclusion: "DO_NOT_DECLARE_FULL_SOURCE_CLEAN"
~~~

**SARIF `results: []` + `coverage: PARTIAL` không cho phép khẳng định 4/4 modules an toàn**. Một result đã upload hợp lệ vẫn có thể được đánh giá **ASSESSMENT_INCOMPLETE** tại release gate.

## 10. Xuất, kiểm tra và upload SARIF đúng điều kiện môi trường

### 10.1. “CodeQL xuất được SARIF” và “nền tảng nhận SARIF” là hai yêu cầu

| Thao tác | Bằng chứng PASS | Điều không được suy |
| --- | --- | --- |
| CLI generate | File tồn tại, parse/schema valid | Findings đã hiển thị trên PR |
| Upload request | Consumer nhận request/file theo API | Commit/line mapping chính xác |
| Ingestion | API/host xác nhận report được xử lý | Source extraction đã đầy đủ |
| Code-scanning display | Đúng rule, source/line, code flows khi có | Finding đã TP/FP triage |
| Required gate | Security policy đánh giá đúng run/gaps | Ứng dụng không có lỗ hổng nào |

**Một phép kiểm upload thực tế** nên có một **positive finding fixture** với known source file/line, không chỉ file SARIF rỗng.

### 10.2. Chuỗi kiểm tra trước upload

~~~text
Read SARIF artifact
  -> exists, nonempty, size within policy
  -> strict JSON parse + SARIF 2.1.0 schema checks
  -> expected runs/tool/rules/source path
  -> source revision and run manifest match
  -> database extraction + query execution statuses acceptable
  -> redact sensitive messages if needed without losing evidence
  -> upload only with authorized credentials
  -> verify host ingestion and location presentation
~~~

**Không upload “thay thế” một file rỗng khi database creation lỗi**. Nếu input thiếu, report state là `MISSING` và assessment không hợp lệ.

### 10.3. GitHub SARIF upload (khi được phép)

Khi một pipeline có SARIF hợp lệ tạo bởi CLI mà không dùng analyze action tự upload, host GitHub **có thể** cung cấp action/API upload SARIF theo tính năng code scanning. Ví dụ ý tưởng:

~~~yaml
# FRAGMENT HƯỚNG DẪN: phải pin SHA thật và xác nhận quyền/event.
permissions:
  contents: read
  security-events: write

steps:
  - uses: github/codeql-action/upload-sarif@PINNED_ACTION_SHA
    with:
      sarif_file: reports/codeql-results.sarif
~~~

**Lưu ý quan trọng:**

- `reports/codeql-results.sarif` phải tồn tại, hợp lệ và thuộc đúng commit/run.
- Quyền `security-events: write` không tự khả dụng trên mọi fork PR/plan.
- Không đặt privileged token trong job chạy untrusted PR code nếu không có trust separation phù hợp.
- Nếu **CodeQL analyze action** đã upload cùng report, đừng mặc định upload lại không tạo duplicated analyses.
- Nếu host không có code scanning, đây **không phải** con đường upload hợp lệ; lưu restricted artifact hoặc dùng consumer khác có hỗ trợ.

### 10.4. GitLab và các consumer khác

Một sản phẩm có thể hỗ trợ **SARIF viewer** qua plugin nhưng lại yêu cầu **proprietary SAST report schema** để tích hợp merge request security report. Vì vậy:

- Đừng đổi file `results.sarif` thành `gl-sast-report.json` mà không chuyển schema.
- Kiểm tra có converter/importer chính thức hoặc adapter được thử thật không.
- Giữ original `.sarif` để review và tái phân tích.
- Công bố những trường bị mất trong conversion: `codeFlows`, `partialFingerprints`, `relatedLocations`, rule metadata.
- Không xem artifact upload generic thành security report ingestion.

Nếu requirement MUST là **MR inline security feedback**, một công cụ CLI xuất SARIF nhưng host thiếu importer/permissions sẽ cần **adapter và ngân sách bảo trì** hoặc phải coi là gap.

### 10.5. Một lỗi upload không làm finding biến mất

Ví dụ:

~~~yaml
codeql_run:
  source_commit: "abc1234"
  extraction: "COMPLETE"
  queries: "COMPLETED"
  sarif: "VALID"
  raw_findings: 2
  upload:
    status: "FAILED"
    reason: "HTTP_403_NO_PERMISSION"
  assessment_quality: "VALID_LOCALLY"
  feedback_delivery: "INCOMPLETE"
  security_triage: "REVIEW_REQUIRED"
~~~

Đây là record ví dụ. **Không ghi “CodeQL found 0”** chỉ vì GitHub/GitLab UI chưa hiện alert. Giữ findings và artifacts với đúng access control, sửa **API permissions** hoặc đường consumer đã phê duyệt rồi retry ingestion có giới hạn.

### 10.6. Cấu trúc artifact store nên tối thiểu như sau

~~~text
codeql-assessment-041/
  result.sarif           raw analysis report
  execution.json        runner/process exit, time, CLI version
  extraction.json       expected and observed module/build scope
  query-config.json     approved query suite/revisions
  upload-status.json    consumer/attempt status, no secrets
  policy-decision.json  review/allow/block/waiver with reasons
  log-redacted.txt      diagnostics with sensitive data removed
~~~

Tên file chỉ là **mô hình logic**, không yêu cầu tạo những file này trong bài. Trên thực tế cần **immutable artifact reference, hash, retention, ACL và audit**, tránh để PR có quyền sửa kết quả scan cũ.

### 10.7. Một SARIF rỗng vẫn cần positive controls

Khi kết quả không có findings:

1. Query suite revision đúng.
2. Positive fixture (nếu dùng bộ rule tests riêng) **vẫn được query nhận diện**.
3. Build/extraction có đủ modules và source files.
4. SARIF có `runs[]` và status analysis hợp lệ.
5. Host upload nhận đúng commit.
6. Không có rule bị tắt/hỏng hoặc report bị truncate.
7. Tuyên bố có giới hạn: **“Không có findings thuộc query suite trên phạm vi đã được đánh giá”**.

Không được chuyển một positive control fail thành “tăng cường bảo mật” vì scanner báo ít hơn.

## 11. Validity checks: SARIF, extraction và nguồn gốc không thể tách rời

### 11.1. Một bài toán giả định

Repository có bốn modules:

~~~text
api
domain
billing
payments
~~~

CI tạo CodeQL database, analyze xong, SARIF valid và `results: []`. Khi xem build logs, chỉ có `api`, `domain`, `billing` được extract. **Phát biểu đúng** là:

> “CodeQL analysis đã hoàn tất trên ba module được xác nhận, không phát findings trong query suite đã dùng; `payments` chưa được đánh giá nên không thể kết luận toàn bộ hệ thống sạch.”

**Không nên** nói “0 CodeQL alerts ⇒ release safe” hoặc “CodeQL đã quét 100%” chỉ từ exit code/SARIF.

### 11.2. Quy định về scope và bằng chứng

Một validator nên đối chiếu:

| Planned | Observed | Kết quả |
| --- | --- | --- |
| 4 Java modules expected | 4 extracted, query suite complete | `COMPLETE` cho scoped assessment |
| 4 Java modules expected | 3 extracted | `PARTIAL` |
| 4 modules expected | Metadata extraction không thể đọc | `UNKNOWN`, không tự đoán COMPLETE |
| 4 modules expected | Database creation failed | `FAILED/NOT_EVALUATED` |
| Repo Java + TypeScript | Chỉ Java configured | `TS_NOT_EVALUATED` nếu TS thuộc MUST |
| Full scan required | Chỉ diff được quét | `SCOPE_MISMATCH` |
| Commit B expected | SARIF của commit A | `PROVENANCE_MISMATCH` |

**Một rule/DB có thể hoàn thành kỹ thuật nhưng chưa đáp ứng phạm vi đã hứa.** Chọn tiêu chí coverage **đo được**, không chỉ ước lượng theo thời gian scan.

### 11.3. Kiểm tra report integrity và schema (minh họa)

~~~python
# Pseudocode giáo dục. Không phải parser/validator production,
# cũng không thay thế SARIF JSON Schema chính thức.
import json
from pathlib import Path

def inspect_sarif(path: str) -> dict:
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("SARIF_MISSING_OR_EMPTY")

    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError("SARIF_JSON_INVALID") from exc

    if data.get("version") != "2.1.0":
        raise ValueError("SARIF_UNEXPECTED_VERSION")
    runs = data.get("runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("SARIF_RUNS_MISSING")
    for run in runs:
        if not isinstance(run.get("tool"), dict):
            raise ValueError("SARIF_TOOL_METADATA_MISSING")
        if not isinstance(run.get("results", []), list):
            raise ValueError("SARIF_RESULTS_NOT_ARRAY")
    return data
~~~

Mẫu này chỉ kiểm tra **vài trường căn bản**, không chống file quá lớn, nesting nguy hiểm, full SARIF schema violations, commit mismatch hoặc false source mapping. Pipeline thực nên dùng **JSON Schema validation, size bounds, provenance checks và fixtures**. Không thể chỉ dựa vào `inspect_sarif` để đưa ra release PASS.

### 11.4. Một validator cho sidecar và trạng thái

~~~python
# Pseudocode policy fail-closed trên record normalized.
def assessment_quality(assessment: dict) -> list[str]:
    issues = []
    if assessment.get("source_commit") != assessment.get("expected_commit"):
        issues.append("PROVENANCE_MISMATCH")

    if assessment.get("database_creation") != "COMPLETED":
        issues.append("DATABASE_NOT_COMPLETED")

    if assessment.get("query_analysis") != "COMPLETED":
        issues.append("QUERY_ANALYSIS_NOT_COMPLETED")

    if assessment.get("sarif_integrity") != "VALID":
        issues.append("SARIF_INVALID_OR_MISSING")

    if assessment.get("coverage") != "COMPLETE":
        issues.append("SOURCE_COVERAGE_INCOMPLETE")

    return issues
~~~

Đây là ví dụ **policy nghiêm ngặt**, không xử lý mọi trường hợp “partial with valid findings”, waiver, skipped by design hoặc multi-language. Một implementation thực phải giữ **quality issues** và **security findings** cùng lúc, thay vì chỉ return sớm một error làm mất các issue khác.

### 11.5. Bẫy của `results: []`

Một anti-pattern:

~~~python
# ANTI-PATTERN — không sử dụng để đưa ra security verdict.
try:
    sarif = json.loads(open("result.sarif").read())
except Exception:
    sarif = {"runs": [{"results": []}]}

if not sarif["runs"][0]["results"]:
    print("Security passed")
~~~

Nó che:

- File missing, invalid JSON.
- Multiple runs (chỉ đọc run đầu).
- Database không được tạo/extract đúng.
- Query pack lỗi, analysis timeout.
- Source commit mismatch.
- Missing code scanning ingestion.

Thiết kế đúng phải **báo error có nguyên nhân** và **không mặc định results là mảng rỗng**.

### 11.6. SHA, build artifact và deployment identity

Một PR có `HEAD abc1234` nhưng CI có thể phân tích **synthetic merge commit** khác. Khi team kết hợp DAST trên staging:

~~~text
PR head: abc1234
Analyzed source: merge-commit-m123 (recorded)
Build image digest: sha256:<recorded-value>
Staging deployment digest: sha256:<observed-value>
ZAP run: DAST-042 on staging revision R8
~~~

Các định danh là placeholders. **Đừng gắn ZAP staging report của build A với CodeQL report của build B** rồi nói release C đã được kiểm tra. Cần trace đúng source–artifact–runtime identity; nếu thiếu, ghi `PROVENANCE_UNKNOWN`.

## 12. CI quality gate và security gate là hai tầng riêng

### 12.1. Định nghĩa cổng đánh giá hợp lệ

**Quality gate A — Assessment validity**:

- CLI/query packs version phù hợp, quyền và mode đã xác minh.
- Code database đã extract đúng language/source/modules.
- Query analysis không bị timeout/crash/skip trái ý định.
- SARIF file valid và thuộc đúng source commit/run.
- Các report/diagnostics bắt buộc có đủ.
- Policy về upload/feedback có đáp ứng, hoặc được ghi trạng thái riêng.

**Quality gate B — Security risk**:

- Có finding **CONFIRMED** vượt mức cho phép?
- Các alert high-confidence nhưng **chưa triage** có cần hold/review?
- FP có bằng chứng/reviewer/expiry phù hợp không?
- Risk acceptance có owner/scope/controls/approval/expiry?
- Fix đã verify bằng **scan/test trên đúng artifact** chưa?

Không được dùng lỗi **CodeQL extraction** làm lý do nói “ứng dụng có SQL injection”; cũng không được dùng scanner chạy tốt để phủ nhận một SQL injection đã xác minh.

### 12.2. Bảng quyết định minh họa

| Assessment quality | Findings trong phần đã phân tích | Exception | Decision ví dụ |
| --- | --- | --- | --- |
| Complete | No findings violating policy | Không cần | `ALLOW_IN_EVALUATED_SCOPE` |
| Complete | Confirmed High/critical open | Không | `BLOCK_SECURITY` |
| Complete | One urgent unverified alert | Chưa | `REVIEW_REQUIRED` |
| Complete | Confirmed finding accepted đúng hạn | Có | `ALLOW_WITH_RISK` nếu policy cho phép |
| Partial | No alerts | Không | `BLOCK_QUALITY` hoặc `REVIEW` |
| Partial | Confirmed vulnerability | Không | `BLOCK_SECURITY_AND_QUALITY` |
| Failed | No usable SARIF | Không | `BLOCK_ASSESSMENT` |
| Complete | SARIF wrong source commit | Không | `BLOCK_PROVENANCE` |
| Not scheduled | Không report | Không cần ở PR stage | `NOT_EVALUATED_FOR_THIS_EVENT` |
| Failed | Unknown vulnerability status | Approved outage waiver | `WAIVER_APPROVED_WITH_GAP`, không gọi PASS |

Các nhãn là **ví dụ một policy fail-closed**, không phải CodeQL product built-in. Tổ chức phải định nghĩa ngưỡng, mức độ ưu tiên, ngoại lệ và người có thẩm quyền.

### 12.3. Vì sao không dùng CLI exit code làm toàn bộ gate?

Một `database analyze` command có thể trả thành công về **execution** dù SARIF chứa findings. Ngược lại, query pack resolve failure có thể trả non-zero nhưng không phải bằng chứng code không an toàn.

~~~text
Process exit:
  technical command outcome

Database/query quality:
  was the promised analysis performed?

Findings:
  what signals were emitted?

Triage:
  which signals are TP/FP/unknown?

Release:
  what does approved policy require?
~~~

Nếu gate chỉ là `if exit == 0: merge` thì **không biết security risk**; nếu gate chỉ là `if SARIF results.length == 0: merge` thì **không biết scanner fail**.

### 12.4. Luồng quyết định có nhiều lý do

~~~mermaid
flowchart TD
    A["CodeQL assessment received"] --> B{"Correct source and SARIF integrity?"}
    B -->|Không| C["QUALITY: invalid provenance/report"]
    B -->|Có| D{"Database, queries, coverage valid?"}
    D -->|Không| E["QUALITY: partial/failed/unknown"]
    D -->|Có| F["Quality PASS for reviewed scope"]
    C --> G["Aggregate all quality + security reasons"]
    E --> G
    F --> H{"Confirmed findings above threshold?"}
    H -->|Có| I["SECURITY: block or approved risk acceptance"]
    H -->|Không| J{"Urgent unreviewed signals?"}
    J -->|Có| K["REVIEW_REQUIRED"]
    J -->|Không| L["ALLOW_IN_SCOPE"]
    I --> G
    K --> G
    L --> G
    G --> M["Release decision + audit record"]
~~~

Nếu một module bị thiếu và module khác có confirmed finding, quality và security reasons **cùng phải xuất hiện**. Không dùng một early return vô tình xóa thông tin remediation.

### 12.5. Một record của policy engine

~~~yaml
release_assessment:
  build_ref: "build-041"
  source_commit: "abc1234"
  codeql:
    execution: "COMPLETED"
    database_extraction: "PARTIAL"
    query_analysis: "COMPLETED"
    sarif: "VALID"
    upload: "COMPLETED"
    alerts:
      raw: 3
      confirmed_high: 1
      false_positive_reviewed: 1
      needs_investigation: 1
  quality_reasons:
    - "PAYMENTS_MODULE_NOT_EXTRACTED"
  security_reasons:
    - "CONFIRMED_SQL_INJECTION_OPEN"
  decision: "BLOCK"
  owners:
    - "Java build owner"
    - "application remediation owner"
~~~

Điểm cốt lõi: `upload: COMPLETED` **không** thay `database_extraction: PARTIAL`. Đừng ghi “0 findings” chỉ vì dashboard chưa đồng bộ.

### 12.6. Risk acceptance và scanner waiver không cùng nghĩa

**Risk acceptance** dùng khi có **confirmed vulnerability** nhưng risk owner chấp nhận theo scope/controls/expiry. Technical verdict vẫn là `CONFIRMED`, remediation có thể tạm defer.

**Scanner coverage waiver** dùng khi **không thể thực hiện phép kiểm bắt buộc** và tổ chức cho phép release theo ngoại lệ với rủi ro **chưa biết**, yêu cầu khôi phục scan và thời hạn. Nó **không** chấp nhận một lỗ hổng SQL injection đã được xác minh bởi scanner khác.

Một ngoại lệ tốt có **approver, expiry, target artifact, affected scope, compensating controls và re-review triggers**. Một field `ignore: true` trong CI YAML không phải approval.

### 12.7. Đóng finding sau bản sửa phải có bằng chứng

CodeQL finding có thể biến mất vì:

- Fix đúng; query đã chạy lại đầy đủ.
- Query pack đổi/bị xóa.
- Database thiếu module.
- Scanner timeout.
- Suppression/sanitizer model thay đổi.
- SARIF upload thất bại hoặc report cũ được dùng.

Do đó, **FIXED_VERIFIED** nên yêu cầu:

1. Fix commit rõ.
2. Rerun đúng revision/artifact.
3. Query suite đủ và comparable với run trước hoặc ghi drift rõ.
4. Source module được extract.
5. Original finding không còn trong valid analysis vì code fix, không vì rule/exclusion.
6. Positive vulnerable fixture vẫn được detector nhận.
7. Nếu runtime behavior liên quan, thêm integration/DAST verification phù hợp.

## 13. Phản hồi pull request: code scanning, annotation, check và triage

### 13.1. Một PR có nhiều cách nhận kết quả

| Kênh | Lợi ích | Điều không được giả định |
| --- | --- | --- |
| **CodeQL analysis job** | CI log/process status và diagnostics | Inline security review comment |
| **Code scanning alerts** | Rule/location/flows, link source, filtering | Tất cả findings đã là TP |
| **PR code scanning annotation** | Feedback ở code change khi supported | Finding ngoài diff luôn hiện inline |
| **CI check summary** | Tổng trạng thái, coverage và action items | Tất cả source paths đã được phân tích |
| **Tracker/AppSec issue** | Owner, triage, SLA và fix verification | Ticket closed nghĩa ứng dụng đã fixed |

Nếu CodeQL CLI chạy trên Jenkins và chỉ xuất SARIF vào restricted artifacts, **đó chưa phải PR code-scanning feedback**. Cần consumer/adapter nhận report, map commit/line và đăng check/comment khi có permission.

### 13.2. Tại sao finding không hiện đúng trên PR?

Các nguyên nhân thường gặp:

1. SARIF chứa **absolute path của runner** không map về repo root.
2. Scan dùng **base branch** hoặc synthetic merge commit khác với commit đang review.
3. Finding nằm ở file/dòng **không thuộc diff**.
4. Consumer đã hiển thị alert ở default branch nhưng không annotate PR như kỳ vọng.
5. SARIF upload bị 403/429/schema error.
6. Query report bị filter theo category/branch hoặc một automation ID không khớp.
7. PR từ fork không có quyền thực thi/upload phù hợp.
8. Report của CI attempt cũ bị nạp lại.

**Không có annotation không nghĩa không có finding**. Cần kiểm tra raw SARIF, upload logs, actual code-scanning UI và source revision.

### 13.3. Một check summary có ích cho developer

~~~text
CodeQL SAST — Pull request #142
Source revision: abc1234 (analyzed commit)
CodeQL CLI/action: approved pinned version
Language: java-kotlin
Database extraction: 4/4 planned Java modules
Query suite: approved-security-Q12
Query execution: COMPLETED
SARIF: VALID, 3 raw findings
Consumer upload: SUCCEEDED
Triage: 1 needs review, 1 confirmed, 1 false positive reviewed
Security gate: BLOCK (one confirmed high finding)
Scope note: SPA TypeScript is assessed in another required job
Evidence: restricted codeql-run-041
~~~

Đây là **summary tự thiết kế**, không phải mặc định của CodeQL Action. Nó cho reviewer biết **làm gì tiếp theo** thay vì chỉ một thông báo “scan failed”.

### 13.4. Tránh spam và duplicate issues

Một PR có thể được cập nhật/rebase nhiều lần. Một finding CodeQL thường gắn với **query ID, location và code flow**, nhưng line number có thể đổi vì thêm comment hoặc rename. Nếu mỗi lần scan lại đều mở ticket mới, tổ chức sẽ:

- Có nhiều ticket cho cùng root cause.
- Khó ghi nhận kết quả fix verified/reopened.
- Nhầm alerts mới do rule update với lỗi do PR author tạo.

Khi đưa CodeQL SARIF vào tracker:

~~~text
raw observation = assessment ID + result identity
canonical finding = query ID + asset + semantic location/flow
ticket = remediation task linked to canonical finding(s)
~~~

Đây là **mô hình identity**, không phải thuật toán hash toàn năng. Khi dùng `partialFingerprints` do producer cung cấp, vẫn phải test **line shift, rename, duplicate sinks, rule version change, revert** và không gộp nhầm hai vulnerabilities khác nhau.

### 13.5. New, existing và newly detected

Ví dụ:

~~~text
Run A: main branch, query suite Q12, 5 results
Run B: PR branch, query suite Q12, 6 results
Run C: PR branch, query suite Q13, 9 results
~~~

Không thể nói 4 findings mới trong run C đều do PR author thêm. Có thể:

- Source đã đổi và tạo path mới.
- Q13 thêm queries hoặc sanitizer model.
- Baseline/main branch được quét bằng version khác.
- Một module mới xuất hiện.
- Matching fingerprint/path mapping thay đổi.

Để tạo PR feedback công bằng, so **cùng query suite/tool version**, ghi baseline/source revisions và loại **newly detected due to rule update** khỏi khẳng định blame một cách máy móc.

### 13.6. Khi PR không có code scanning UI

Nếu environment chỉ có Jenkins hoặc CodeQL CLI, có thể:

- Lưu SARIF + sidecar vào artifact store.
- Tạo summary với **counts đã validated**.
- Dùng bot đăng **một check/status hoặc comment tổng**, không copy toàn source snippets.
- Link tới restricted evidence portal.
- Tạo issue review nếu có finding mới vượt policy.

**Không tự quảng bá “GitHub code scanning integration”** khi pipeline chưa upload vào GitHub hoặc chưa có quyền thực hiện. Sự khác nhau giữa **đã quét**, **đã xuất SARIF**, **đã nhận feedback PR** phải hiển thị trong báo cáo.

## 14. Đọc CodeQL finding từ source đến sink và phân loại TP/FP

### 14.1. Data-flow query mô tả điều gì?

Một finding dạng taint flow thường cho biết dữ liệu có thể đi từ **nguồn chưa tin cậy** đến **sink nguy hiểm** theo model hiện có. Nó hỗ trợ review nhưng không tự chứng minh dữ liệu thực sự có thể bị kiểm soát và khai thác ở runtime.

Ví dụ Java:

~~~java
// VULNERABLE FIXTURE: input customerId là giá trị HTTP do client gửi.
String sql = "SELECT * FROM orders WHERE customer_id = '" +
    customerId + "'";
ResultSet rs = statement.executeQuery(sql);
~~~

Query có thể phát hiện đường **untrusted input → SQL concatenation → execution** nếu framework/source/sink được model.

### 14.2. Một bản sửa phù hợp

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, customerId);
    try (ResultSet rs = ps.executeQuery()) {
        // Process result only after authorization checks.
    }
}
~~~

**Prepared statement** giảm khả năng SQL injection trong ví dụ, nhưng không tự kiểm tra user có được phép truy cập đơn hàng hay không. Nếu endpoint có BOLA, phải xử lý bằng **server-side AuthZ** và runtime tests phù hợp.

### 14.3. Source–sink–sanitizer có thể bị model thiếu

| Trường hợp | Tín hiệu CodeQL | Reviewer cần kiểm |
| --- | --- | --- |
| HTTP parameter nối SQL | Candidate SQL injection | Đường input đến sink, query API thực |
| Framework đã parameterize qua helper riêng | Có thể FP nếu model thiếu | Source code helper, negative fixture |
| Input dùng cho filesystem path | Candidate path traversal | Canonicalization, allowlist, root sandbox |
| Input dùng cho outbound HTTP client | Candidate SSRF | Host validation, redirects, DNS/metadata risks |
| Value được encode trước DOM sink | Có thể FP hoặc FN tùy context | Output context, safe encoding |
| Method chỉ chạy trong disabled profile | Candidate có thể ít khả năng reach | Deployment/build profile, threat model |
| Authorization guard ở service khác | Không tự rõ BOLA | Policy object/tenant test và data access guards |

Không tự đánh FP vì “ứng dụng có WAF” hoặc “team chưa thấy bị khai thác”. Guard phải nằm ở nơi có cơ chế bảo vệ **phù hợp lớp lỗ hổng**, và evidence phải gắn với source/runtime context thật.

### 14.4. Năm bước triage một result

1. **Định danh:** query ID, query pack version, source commit, location và code flow.
2. **Xác minh nguồn:** ai kiểm soát input? Có những preconditions nào?
3. **Xác minh sink:** lời gọi nguy hiểm có thực sự nhận dữ liệu chưa an toàn?
4. **Kiểm tra giảm thiểu:** sanitizer/validator/authorization guard có đúng thứ tự và context?
5. **Verdict và disposition:** `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_INVESTIGATION`; sau đó quyết định `REMEDIATE` hoặc `ACCEPTED_RISK` theo người có quyền.

Đừng lấy `result.level: error` làm `CONFIRMED_CRITICAL` mà không xem query semantics và business impact. Một rule severity cao vẫn có thể báo FP.

### 14.5. Technical verdict khác trạng thái ticket

| Technical verdict | Remediation state | Diễn giải |
| --- | --- | --- |
| `CONFIRMED` | `OPEN` | Lỗi thật chưa sửa |
| `CONFIRMED` | `IN_PROGRESS` | Đang sửa |
| `CONFIRMED` | `ACCEPTED_RISK` | Lỗi thật được chấp nhận có hạn |
| `FALSE_POSITIVE` | `CLOSED_FP` | Rule match không đại diện lỗ hổng trong path đó |
| `NEEDS_INVESTIGATION` | `TRIAGE_PENDING` | Chưa đủ bằng chứng |
| `CONFIRMED` | `FIX_PENDING_VERIFY` | Có commit sửa, chưa test hợp lệ |
| `CONFIRMED` | `FIXED_VERIFIED` | Kiểm chứng đúng artifact/coverage |

Một tracker chỉ có `Open/Closed` không đủ để chứa mọi nghĩa; cần custom fields hoặc **AppSec case registry** giữ verdict, risk acceptance và verification evidence.

### 14.6. Ví dụ FP do wrapper parameterization

~~~java
// Giả định safeQuery() là wrapper đã được chứng minh dùng parameters.
return safeQuery("SELECT * FROM orders WHERE id = ?", id);
~~~

Nếu query model không hiểu `safeQuery()`, CodeQL có thể cảnh báo trên một đường thực tế được parameterize. Hướng xử lý:

- Xem implementation của wrapper.
- Tạo negative fixture tương ứng.
- Cập nhật CodeQL data extensions/custom model/query nếu phù hợp.
- Ghi FP triage có reviewer và scope.
- **Không disable toàn bộ SQL injection query suite** chỉ vì một wrapper.

Ngược lại, một helper tên `safeQuery()` nhưng thực thi string concatenation **không an toàn**. Không kết luận FP chỉ theo tên method.

### 14.7. Không đóng vulnerability khi code-scanning alert biến mất

Result có thể biến mất vì source fix hoặc vì query disabled/build skipped/SARIF upload lỗi. Reviewer chỉ đóng `FIXED_VERIFIED` khi **database extraction và query execution hợp lệ trên commit chứa fix**, và khi cần có tests xác minh behavior.

## 15. Query packs, baselines, fingerprints và lịch sử findings

### 15.1. Bốn loại thay đổi cần phân biệt

| Thay đổi | Kết quả có thể thấy | Cách ghi nhận |
| --- | --- | --- |
| **Code fix** | Finding không còn | Xác minh với cùng query scope/valid scan |
| **Query pack update** | Số findings đổi dù code không đổi | Rule/query drift; không tự mark fixed |
| **Database coverage đổi** | Findings tăng/giảm | Coverage delta |
| **Matching logic/fingerprint đổi** | Issues bị nhân đôi hoặc merge | Dedup migration/review |

Một dashboard “đã sửa 50 findings” sẽ sai nếu 50 alerts chỉ mất vì CodeQL không extract module sau refactor build.

### 15.2. Baseline khi PR và full scan

Một hệ thống có thể scan:

- Default branch theo lịch.
- PR head/merge commit.
- Release candidate.
- Staging deployment.

CodeQL chỉ đánh giá source của mỗi run. **Baseline** phải biết:

1. Source version và parent/merge base.
2. Query suite + CLI version.
3. Database extraction scope.
4. Rule exclusion/disable/variants.
5. Finding identity/fingerprint policy.
6. Lý do một alert được coi “new”, “existing”, “resolved” hay “uncomparable”.

Nếu một query mới được bật ở PR mà chưa có ở default baseline, có thể phân loại **NEWLY_DETECTED_BY_QUERY_CHANGE**. Tránh tự quy lỗi cho author chỉ vì nó hiện trong PR.

### 15.3. Idempotency khi gửi findings vào issue tracker

Một case có thể nhận nhiều observations:

~~~yaml
canonical_case:
  id: "SEC-ORDERS-042"
  technical_verdict: "CONFIRMED"
  observations:
    - "CODEQL-RUN-041-RESULT-07"
    - "CODEQL-RUN-043-RESULT-07"
  source:
    repository: "orders-service"
    query_id: "example/sql-injection"
    semantic_sink: "OrderQuery.execute"
  tracker:
    project: "APPSEC"
    issue_key: "APPSEC-1042"
  remediation:
    owner: "orders-team"
    state: "IN_PROGRESS"
~~~

Đây là schema nội bộ minh họa. Một **same issue** không nên tạo ticket mới mỗi PR rerun, nhưng cũng không được gộp hai distinct SQL sinks chỉ vì cùng query ID.

### 15.4. Xử lý rename/line shift/revert

Các tình huống cần test trong PoC:

- Thêm comment trước đoạn nguy hiểm, line 42 → 49.
- Rename source file/move package.
- Refactor wrapper nhưng giữ root cause.
- Có hai tainted sinks cùng file.
- Fix đúng rồi revert làm lỗi tái xuất hiện.
- Query ID/pack đổi và SARIF fingerprint đổi.
- Scan thiếu một module nên finding tạm biến mất.

**Không dùng `path + line` làm khóa duy nhất**. Vendor fingerprints giúp ích nhưng không bảo đảm mọi rename/flow khác nhau được nhận diện chính xác. Dùng reconciliation và reviewer khi không chắc.

### 15.5. CodeQL alert và Semgrep alert cùng root cause

Nếu Semgrep và CodeQL cùng báo đường SQL concatenation:

- Giữ **raw findings** từ cả hai công cụ.
- So sink, input path, source commit và vulnerability semantics.
- Sau root-cause review, có thể link vào **một canonical case**.
- Không đếm “hai vulnerabilities độc lập” chỉ vì hai scanners.
- Cũng không gộp hai lỗ hổng khác nhau chỉ vì title đều “SQL injection”.

Với một confirmed runtime issue từ ZAP, giữ **DAST evidence** riêng; cùng root cause có thể link chung remediation ticket, nhưng không xóa dữ liệu chứng minh runtime.

## 16. CI security: runner, source, reports và token boundaries

### 16.1. Một scanner SAST cần quyền nhạy cảm

CodeQL đọc **source code và artifacts of compilation**, có thể thấy secrets nằm trong source/log; custom queries và build scripts có thể chạy trong runner. Các quyền cần quản lý:

- Read repository/source.
- Access dependency registries/build tooling.
- Write SARIF upload/code scanning (nếu cần).
- Read/write artifact storage.
- Issue tracker or AppSec platform integration.
- Secrets/config cho CI (nếu phải dùng).

**Không cấp toàn bộ quyền cho một job chỉ để tiện vận hành**. Tách scanner, uploader/normalizer và gate khi cần để bảo vệ trust boundaries.

### 16.2. Pull request từ fork

Một PR từ fork có thể thay:

- Source Java/Gradle scripts.
- Workflow CI YAML hoặc query config.
- Build plugins/dependencies.
- CodeQL database/build command paths.

Khi CI chạy build untrusted code với token privileged, attacker có thể tìm cách đọc secrets. Cần:

1. Runner isolation và permission scope tối thiểu.
2. Không cho PR tự sửa policy gate/ruleset chưa review rồi trở thành authoritative.
3. Hạn chế token `security-events: write` hoặc các scopes tương đương trên job thực thi untrusted source.
4. Xác minh artifact integrity trước khi một privileged publisher sử dụng.
5. Nếu không thể chạy assessment vì event permissions, báo `NOT_EVALUATED_FOR_THIS_EVENT`; đừng cấp admin token để làm xanh.
6. Cẩn trọng với privileged workflow event/checkout code; review trust boundary theo CI host thực.

### 16.3. Sensitive data trong SARIF

Một SARIF message hoặc code flow có thể chứa:

- Code snippets thuộc IP của tổ chức.
- Hardcoded tokens/private keys được query phát hiện.
- Names/paths chứa thông tin nhạy cảm.
- Generated source contents.
- Query error diagnostics với environment details.

Trước khi upload/publicize:

- Redact credentials/PII nhưng giữ **restricted evidence** để reviewer xem khi được phép.
- Kiểm tra code-scanning UI/issue tracker có phù hợp **data residency/retention** không.
- Không đưa full SARIF lên public PR artifact khi policy yêu cầu hạn chế.
- Escape untrusted strings khi render SARIF messages thành HTML/Markdown.
- Dùng encryption/access controls/audit và retention theo policy.
- Test với **dummy secret fixture**, không dùng secret thật.

### 16.4. Build dependencies và query pack supply chain

Một query pack từ nguồn không tin cậy hoặc plugin build sửa source/generated artifacts có thể làm đổi kết quả. Vì vậy:

- Pin/review CodeQL CLI/action/query dependencies theo chính sách.
- Kiểm tra build plugin source/permission và network egress.
- Tách approved query pack khỏi PR changes nếu threat model yêu cầu.
- Ghi query pack revisions trong report.
- Có positive fixture cho các rules bảo mật trọng yếu.
- Nếu build/toolchain bị thay, xem **comparison/reproducibility** trước khi đánh giá số findings.

### 16.5. Không tự coi vấn đề CI là application vulnerability

| Vấn đề | Nhóm đúng | Owner thường |
| --- | --- | --- |
| CodeQL extractor thiếu classpath | Operational/coverage | Build/tooling |
| SARIF upload 403 | Ingestion/permission | CI security platform |
| SARIF results invalid JSON | Report integrity | CI/scanner tooling |
| Query pack không tải | Configuration | Query maintainer |
| SQL taint path đã xác minh | Application vulnerability | App team |
| BOLA trên staging fixture | Runtime security defect | API/AppSec |
| Report có credential chưa redacted | Security incident trong pipeline | CI/platform/security |

Một operational issue có thể rất nghiêm trọng đối với release assurance nhưng **không được đặt tên là “CodeQL tìm thấy SQL injection”** nếu scanner chưa hề phát finding đó.

### 16.6. Nguyên tắc khi một scanner không khả dụng

**Fail safely** trong pipeline:

- Giữ original logs/exit/diagnostics đã lọc.
- Retry hữu hạn cho lỗi mạng/truy cập transient theo policy.
- Không retry mãi khi query syntax/build model sai.
- Không thay SARIF thiếu bằng empty file.
- Đánh quality gate **INCOMPLETE/FAILED**, escalate owner.
- Nếu release bắt buộc, dùng **waiver có approver/expiry/risk disclosure** riêng; không phát biểu “CodeQL PASS”.

## 17. Hiệu năng và vận hành: CodeQL cần cân bằng thời gian với phạm vi

### 17.1. Chi phí của CodeQL không chỉ là query duration

Tổng thời gian một assessment có thể là:

\[
T_{\text{assessment}}
=T_{\text{setup}}+T_{\text{build/extraction}}
+T_{\text{query-analysis}}+T_{\text{report/ingestion}}
+T_{\text{queue}}.
\]

Đây là công thức **phân rã thời gian**, không phải dự đoán số phút cố định. Với Java monorepo, **build/database creation** có thể chiếm tỷ trọng đáng kể; với queries data-flow rộng, **analysis memory/time** cũng cần chú ý.

Không so một **CodeQL full-repo security suite** với một **Semgrep changed-files rule subset** rồi nói CodeQL chậm hơn với cùng chất lượng detection. Scope/rules/runner của hai phép đo khác nhau.

### 17.2. Các metric nên thu

| Metric | Đơn vị | Mục đích |
| --- | --- | --- |
| Database creation duration | Giây/phút | Chi phí extraction/build |
| Query analysis duration | Giây/phút | Chi phí chạy suite |
| SARIF generation/upload time | Giây/phút | Feedback latency |
| CI queue latency | Giây/phút | Capacity của runners |
| Peak CPU/RAM/disk | Resources theo job | Prevent OOM/disk full |
| Planned/extracted modules | Tỷ lệ theo module inventory | Phát hiện coverage drift |
| Query pack resolution success | Runs thành công / runs yêu cầu | Scanner reliability |
| Valid SARIF ratio | Valid reports / planned reports | Chất lượng output |
| PR feedback delivery | Reports hiển thị đúng / valid reports | Integration health |
| Ingestion lag | Time giữa analyze và consumer visibility | Developer feedback |
| FP trong mẫu đã review | FP / (TP+FP) | Query/model precision theo mẫu |
| Time to fix verified | Thời gian từ confirmed đến đúng retest | Remediation hiệu quả |

**Một chương trình SAST tốt phải đo cả tình trạng công cụ và chất lượng phát hiện**. Một scanner tạo SARIF đúng 100% vẫn có thể bỏ sót module xử lý payment.

### 17.3. Cách tính tỷ lệ có mẫu số minh bạch

Trong tháng có dữ liệu **giả định**:

- 40 CodeQL analyses được yêu cầu trên PR/main.
- 37 run có query analysis hoàn thành về kỹ thuật.
- 34 run có query execution + database coverage + valid report đúng cam kết.
- 32 run có PR/code scanning feedback hiển thị được theo policy.

\[
\text{Execution success}=\frac{37}{40}\times100\%=92{,}5\%.
\]

\[
\text{Valid assessment rate}=\frac{34}{40}\times100\%=85\%.
\]

\[
\text{Feedback delivery rate}=\frac{32}{40}\times100\%=80\%.
\]

Không báo những phần trăm này là **tỷ lệ “không có vulnerability”**. Chúng đo **độ tin cậy của chương trình quét**, không phải sự an toàn tuyệt đối của source.

### 17.4. Thiết lập ngân sách cho PR vs full scan

| Loại run | Mục tiêu | Hạn chế cần công bố |
| --- | --- | --- |
| PR | Early feedback, các checks bắt buộc phù hợp | Có thể không chạy mọi expensive query suite |
| Main merge | Expanded coverage trên source chính | Có latency và compute cost lớn hơn |
| Scheduled | Query pack review, full analysis và security debt inventory | Kết quả không tự gắn với mọi PR |
| Release | Required results theo approved release policy | Phải có provenance đúng build |

Không cắt query packs hoặc bỏ modules cho kịp PR SLA rồi vẫn ghi “full SAST complete”. Nếu dùng **incremental/cached analysis** do một workflow hỗ trợ, cần kiểm chứng **cache key/version/scope/invalidations** trước khi tin kết quả.

### 17.5. Cache, report freshness và runner reuse

Một cache có thể giúp giảm thời gian tải dependencies nhưng cũng có rủi ro:

- Dùng database của commit trước.
- Dùng query pack không đúng revision.
- Workspace còn SARIF cũ từ attempt trước.
- Build cache làm một module không compile lại theo dự kiến.
- Runner chứa token/artefact từ job có quyền cao trước đó.

Với kết quả bảo mật, phải có **immutable run identity, source revision, database/query cache key và integrity checks**. Không dùng `latest-successful-results.sarif` làm bằng chứng cho job hiện tại khi scanner fail.

### 17.6. Retry và timeout theo giai đoạn

| Stage/lỗi | Có thể retry? | Không được làm |
| --- | --- | --- |
| Download CodeQL CLI/query pack bị network timeout | Có, hữu hạn, version pin | Chuyển sang một query pack bất kỳ |
| Dependency registry trả 503 tạm | Có trong policy | Cấp production secret mới cho fork |
| Build Java thiếu classpath | Cần sửa build, không chỉ retry | Coi database thiếu module là complete |
| Query pack syntax invalid | Cần sửa query | Rerun liên tục vô ích |
| Analysis OOM | Điều chỉnh resources/scope có review | Silent skip expensive queries |
| SARIF upload 429/503 | Có, bounded backoff/idempotency | Rerun toàn scan chỉ để upload |
| SARIF schema invalid | Cần sửa producer/adapter | Rename JSON thành SARIF |
| GitHub feedback thiếu quyền 403 | Cần sửa permission/event architecture | Nâng quyền vô điều kiện |

**Retry không xóa lịch sử attempt lỗi**. Giữ status từng attempt, tránh trộn source revision và rule versions giữa lần chạy.

### 17.7. Operational SLA và security SLA khác nhau

**Scanner reliability incident:** CodeQL không extract được module Java do JDK upgrade. Owner là build/tooling và SLA xử lý tùy tác động đến release.

**Application vulnerability:** CodeQL phát hiện SQL injection confirmed. Owner là app team, ưu tiên theo severity/business exposure.

Hai issue có thể cùng tồn tại. Một scanner sửa xong **không** giải quyết vulnerability và một vulnerability được sửa xong **không** sửa coverage gap.

## 18. Runbook: chẩn đoán một CodeQL CI job bị lỗi hoặc báo kết quả khó hiểu

### Bước 1 — Xác định job có được lên lịch không

Kiểm tra:

- PR/main/scheduled event có yêu cầu CodeQL hay không?
- Workflow skipped/cancelled vì điều kiện nào?
- Job có checkout đúng source commit?
- Đây là **scan not scheduled by policy** hay **required scan failed to run**?

Nếu CodeQL không nằm trong policy PR mà chỉ chạy sau merge, ghi `NOT_SCHEDULED_FOR_PR`, không `CODEQL_PASS`. Khi phát hành, release policy cần kiểm tra required results đúng revision.

### Bước 2 — Tách failure stage

~~~text
ENVIRONMENT_SETUP
  CLI/action missing, permission, download/license

DATABASE_CREATION
  JDK/toolchain, build/extractor/classpath/module

QUERY_RESOLUTION
  Pack/suite dependency, version, configuration

QUERY_ANALYSIS
  Timeout, OOM, query engine/compilation

SARIF_GENERATION
  Write errors, invalid/truncated file

INGESTION
  Host/API/permissions/schema/ref mismatch

POLICY_GATE
  Triage, coverage, exception, branch protection
~~~

Đưa đúng owner tương ứng thay vì tạo một issue chung `CodeQL Critical Vulnerability` mỗi khi pipeline đỏ.

### Bước 3 — Giữ diagnostics và source provenance

Một bản ghi sự cố:

~~~yaml
incident:
  assessment_id: "codeql-run-041"
  ci_event: "pull_request"
  source_commit: "abc1234"
  head_base_relation: "recorded-from-ci"
  tool_version: "approved-and-pinned"
  language: "java-kotlin"
  expected_modules: ["api", "domain", "billing", "payments"]
  query_suite: "Q12"
  failed_phase: "DATABASE_CREATION"
  execution_reason: "Build failed while compiling payments"
  raw_artifact_ref: "restricted/ci-run-041"
  secrets_redacted: true
  owner: "java-build-platform"
  security_conclusion: "NOT_EVALUATED_AS_REQUIRED"
~~~

Không sao chép các credentials/HTTP tokens/private keys vào incident. Record là ví dụ, không phải incident thực.

### Bước 4 — Kiểm tra extraction trước khi nhìn `results[]`

Hỏi:

1. Có database tồn tại và hoàn tất không?
2. Java/Kotlin language mode được hỗ trợ đúng version?
3. Build command thực thi những tasks nào?
4. Files/modules/security packages có được extract?
5. Generated sources, classpath, annotation processor và dependency registry có sẵn?
6. CLI diagnostics có errors/warnings nào ảnh hưởng scope?

Chỉ khi trả lời được mới tiếp tục đánh giá **query results**. Một SARIF rỗng không trả lời những câu hỏi trên.

### Bước 5 — Kiểm tra query suite thực chạy

- Có resolver tìm thấy packs/suites đúng revisions?
- Có query bị disable, skip, timeout, OOM?
- Có query custom fail compile hoặc dùng model lỗi thời?
- Có module framework nào không được model và cần supplementary tests?
- Query suite của run A và run B có comparable không?

Không đưa `query suite Q13` results trộn với baseline Q12 rồi tự nói issues đã fixed.

### Bước 6 — Kiểm tra SARIF và upload

| Chứng cứ | Kết luận phù hợp |
| --- | --- |
| SARIF file thiếu | `REPORT_MISSING` |
| File có nội dung nhưng invalid JSON/schema | `REPORT_INVALID` |
| SARIF valid nhưng wrong commit | `PROVENANCE_MISMATCH` |
| SARIF valid, no findings, coverage partial | `NO_FINDINGS_IN_PARTIAL_SCOPE` |
| SARIF valid, findings >0, API upload 403 | `ANALYSIS_RESULT_PRESERVED / INGESTION_FAILED` |
| Upload 2xx nhưng alerts không đúng file/line | `LOCATION_MAPPING_FAILED` |
| All stages completed và correct scope | Assessment valid, còn triage/policy |

**Đừng retry entire CodeQL analysis khi chỉ API upload fail** nếu đã có immutable SARIF valid; retry upload có thể phù hợp hơn. Nhưng phải đảm bảo report thuộc **source revision hiện hành**.

### Bước 7 — Triage findings và giữ cả coverage gaps

Nếu tìm thấy candidate SQL injection trong `api` và `payments` không extract:

- Xử lý finding `api` theo review TP/FP.
- Tạo **coverage gap issue** cho payments.
- Không đóng vulnerability `api` vì scan partial.
- Không tuyên bố `payments` sạch.
- Báo hai lý do độc lập cho release gate.

### Bước 8 — Khắc phục đúng nhóm lỗi

- Build failure → sửa JDK/Gradle/Maven task/credentials/runner.
- Query pack failure → pin/resolve/sửa queries.
- SARIF invalid → sửa emitter/adapter hoặc chọn output đúng format.
- Permission denied → sửa IAM/plan/event workflow trong trust boundaries.
- Tool timeout → đo CPU/RAM/rate/cost, điều chỉnh có review.
- Security TP → sửa app, thêm regression, chạy lại đúng revision.

Không chữa query extraction bằng cách suppress finding; không chữa scanner timeout bằng cách tắt security queries không đánh giá tác động.

### Bước 9 — Chạy lại có đối chiếu

1. Ghi original failed run/attempt.
2. Chạy lại đúng source/query scope, hoặc ghi version changes rõ.
3. Xác minh modules/query pack/report đủ.
4. So result IDs/locations, review newly detected vs fixed.
5. Nếu có code fix, chạy regression và retest đúng build.
6. Đảm bảo SARIF upload đến đúng consumer/repository/ref.
7. Cập nhật tracker và gate theo evidence mới, không sửa lịch sử run cũ.

### Bước 10 — Ngăn lặp lại

Xem cần:

- Positive/negative fixtures cho query pack.
- Module inventory check cho Java monorepo.
- Action/CLI version pin và upgrade tests.
- SARIF schema + path/commit validation.
- Failure-path tests cho missing/corrupt artifact.
- Token rotation và RBAC.
- Runner capacity/queue monitoring.
- Alerts khi một module không được extract nhiều runs liên tiếp.

**Mục tiêu cuối là assessment đáng tin**, không phải làm một job đỏ tạm thời chuyển thành xanh.

## 19. PoC tích hợp CodeQL CI và SARIF: 10 bước có thể nghiệm thu

Một PoC có ích phải chứng minh **CodeQL phân tích đúng phạm vi, result location đúng, consumer chấp nhận report khi được hỗ trợ và mọi lỗi được phân loại**. Không chỉ cho tool chạy một lần rồi chụp screenshot dashboard.

### Bước 1 — Chốt yêu cầu và tình huống được phép

~~~yaml
# Manifest mô tả PoC, không phải workflow chạy được.
codeql_poc:
  module: "DEVSECOPS_SAST_DAST"
  chapter: "SAST với CodeQL"
  purpose: "CI integration and SARIF export"
  source: "synthetic authorized Java/Spring fixture"
  languages_required: ["java-kotlin"]
  ci_environment: "approved runner"
  host_consumer: "code-scanning UI if available; otherwise restricted SARIF store"
  query_suite: "reviewed pin required"
  run_identity: "commit + CI run ID + query suite revision"
  out_of_scope:
    - "production active scanning"
    - "real customer data and credentials"
  expected_results:
    - "valid database extraction"
    - "valid query execution"
    - "SARIF validated and mapped to source"
    - "execution, coverage and findings classified independently"
~~~

Một test environment không có code-scanning feature có thể đạt **CLI/SARIF export** nhưng `consumer visualization: NOT_AVAILABLE`. Đó là **giới hạn môi trường**, không phải scanner finding.

### Bước 2 — Chuẩn bị ground-truth fixtures

| Fixture | Mã/hành vi giả lập | Expected |
| --- | --- | --- |
| `SQL-P01` | Untrusted HTTP parameter nối vào JDBC SQL | Positive candidate nếu query hỗ trợ |
| `SQL-N01` | Parameterized PreparedStatement | Negative test nếu model phù hợp |
| `PATH-P01` | Request path tới unsafe file access | Candidate path traversal |
| `PATH-N01` | Validated path constrained to approved base | Negative/reference |
| `SSRF-P01` | User input thành outbound URL | Candidate SSRF nếu query phù hợp |
| `AUTH-P01` | Endpoint lấy object không guard | Source review + business test; không mặc định CodeQL nhận |
| `AUTH-N01` | Verified principal với scoped object access | Negative/reference theo policy |
| `EXTRACT-P01` | Một Java module bắt buộc không compile | Coverage failure expected |
| `SUITE-P01` | Wrong/missing query pack ref | Query resolution failure expected |
| `REPORT-P01` | SARIF truncated | Invalid report expected |

**Không coi kết quả của một built-in CodeQL suite là ground truth tuyệt đối**. Những fixtures có labels để kiểm tra **suite thực tế được dùng**, không tuyên bố CodeQL phát hiện mọi lớp lỗi.

### Bước 3 — Pin tool và scope

Ghi:

~~~text
Repository fixture:
HEAD/base SHA:
CodeQL CLI/action version:
Language ID/build mode:
Java modules and source roots:
JDK/Maven/Gradle versions:
Query packs/suites + revisions:
CI runner image/digest:
Output format/version and path:
SARIF consumer and permissions:
Test accounts/secrets: synthetic only
~~~

Nếu thiếu một phiên bản quan trọng, ghi `UNKNOWN`. Không cho phép so các runs có query suites khác nhau mà không có chú thích.

### Bước 4 — Tạo database và kiểm tra extraction

~~~bash
# Lệnh minh họa; verify syntax và môi trường trước khi chạy.
# Chỉ trên repository fixture được cấp quyền.
codeql database create codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon assemble"
~~~

Đối chiếu:

- Tool/JDK/build command đã chạy hợp lệ.
- Planned modules có được extract đầy đủ?
- Generated code/annotation processors có hoạt động như yêu cầu?
- Logs có warning/partial execution?
- Source revision được ghi lại?

Nếu 3/4 modules, PoC **coverage FAIL/PARTIAL**, dù exit code là 0. Không tạo một `COMPLETE` giả vì muốn sang bước analyze.

### Bước 5 — Chạy approved queries và xuất SARIF

~~~bash
# Thay placeholder bằng pack/suite hợp lệ, đã pin và được review.
# Tạo reports/ trước và bảo vệ quyền artifacts trong CI.
mkdir -p reports
codeql database analyze codeql-db \
  "<APPROVED_QUERY_SUITE_OR_PACK>" \
  --format=sarif-latest \
  --output=reports/codeql-results.sarif
~~~

Kiểm tra **query pack resolution**, lỗi từng query, status analysis, output size và format. Không chỉ nhìn log `Done` mà bỏ qua diagnostics.

### Bước 6 — SARIF schema, source và code flow validation

| Test | Điều kỳ vọng |
| --- | --- |
| SARIF JSON parses | PASS |
| `version` đúng consumer | PASS theo host requirement |
| `runs[].tool.driver` có tool/rules | PASS |
| Known positive finding xuất hiện | PASS nếu suite hỗ trợ và fixture đúng |
| File/line của finding trỏ đúng commit | PASS |
| Code flow có khi query/producer hỗ trợ | Ghi actual capability |
| Query severity mapping giữ original metadata | PASS |
| Report hash/run ID match source | PASS |
| Empty `results[]` với source extraction thiếu | GATE DOES NOT PASS |

Không đòi mọi CodeQL query bắt buộc có `codeFlows`. Quan trọng là **không làm mất các dữ liệu mà producer thực xuất và reviewer cần**.

### Bước 7 — Upload và quan sát consumer khi được hỗ trợ

Nếu GitHub code scanning là consumer:

1. Dùng action/API upload SARIF phù hợp tính năng và event.
2. Kiểm tra token scopes và policy với fork PR.
3. Đối chiếu repository/ref/commit và file paths.
4. Mở alert từ positive fixture để kiểm tra **rule/file/line**.
5. Không nhầm code-scanning alert với **inline PR review comment**.
6. Không upload cùng result hai lần qua hai đường thiếu category/dedup.

Nếu CI chỉ cho lưu SARIF generic, ghi `SARIF_EXPORT_PASS, CODE_SCANNING_NOT_AVAILABLE` và test adapter/tracker nếu có yêu cầu đó. Đừng gắn `CODE_SCANNING_PASS` khi chưa có ingestion.

### Bước 8 — Inject lỗi có kiểm soát

| ID | Fault injection | Expected |
| --- | --- | --- |
| `F01` | CLI action/command unavailable | `TOOL_SETUP_FAILED` |
| `F02` | JDK/Gradle build fails | `DATABASE_CREATION_FAILED` |
| `F03` | One required module not extracted | `COVERAGE_PARTIAL` |
| `F04` | Query pack path invalid | `QUERY_RESOLUTION_FAILED` |
| `F05` | Query timeout/OOM | `ANALYSIS_FAILED_OR_PARTIAL` |
| `F06` | SARIF missing/empty | `REPORT_MISSING` |
| `F07` | SARIF invalid JSON | `REPORT_INVALID` |
| `F08` | SARIF wrong source revision | `PROVENANCE_MISMATCH` |
| `F09` | Upload API 403 | `INGESTION_FAILED`, preserve raw SARIF |
| `F10` | PR fork token unavailable | Restricted feedback; no secret leak |
| `F11` | Code scanning path mapping wrong | `LOCATION_MAPPING_FAILED` |
| `F12` | CI job cancelled before report | `ASSESSMENT_INCOMPLETE` |
| `F13` | Rule pack upgrade removes old finding | `QUERY_DRIFT_REQUIRES_REVIEW` |
| `F14` | Same finding in two reruns | One canonical case, not duplicate storm |

Chỉ tạo faults trên **fixture/sandbox**. Không sửa tool/permissions production hoặc làm hỏng dependency registry để “thử thật”.

### Bước 9 — Xác minh remediation vòng kín

1. Positive fixture cho candidate.
2. Reviewer xác minh source/sink preconditions, đánh TP/FP.
3. Developer sửa code và thêm tests phù hợp.
4. Rerun CodeQL trên **commit chứa fix**.
5. Database/query scope đầy đủ, positive rule fixture vẫn được nhận.
6. Nếu là lỗi runtime/business, thêm integration/DAST verification đúng artifact.
7. Canonical issue chuyển sang `FIXED_VERIFIED` chỉ sau evidence.
8. Thử revert trên fixture để test issue **reopen**.

Không chuyển `fixed` khi query suite bị tắt hoặc CodeQL thiếu source module.

### Bước 10 — Chốt bằng một PoC report

~~~text
Use case and protected data:
CodeQL version/runner/build mode:
Source commit and planned modules:
Expected vs extracted coverage:
Query suite, rule revisions:
CLI database/extraction status:
Query analysis status:
SARIF export: PASS/FAIL/NOT_SUPPORTED
SARIF consumer: PASS/FAIL/NOT_AVAILABLE/NOT_TESTED
PR feedback: PASS/FAIL/NOT_AVAILABLE
Known positive/negative fixtures:
Failure-path test IDs and results:
Data/privacy/permission review:
P50/P95 time and resource use:
Triage/dedup/fix verification:
Decision: SELECT/CONDITIONAL/REVIEW/REJECT
Owner and unresolved gaps:
~~~

Một PoC tốt có thể kết luận **CONDITIONAL** khi CodeQL analysis hiệu quả nhưng SARIF consumer yêu cầu adapter thêm. Phải ghi **owner, chi phí và điều kiện đạt** thay vì nói “tích hợp đầy đủ” mà chưa làm.

## 20. Case study: SARIF xuất thành công nhưng module thanh toán chưa được quét

### 20.1. Bối cảnh giả định

Ứng dụng `commerce-platform` dùng Java/Spring:

~~~text
commerce-platform/
  api/
  domain/
  billing/
  payments/
  build.gradle.kts
~~~

CI có:

- CodeQL CLI với approved query suite `Q12`.
- GitHub code scanning được bật cho repository thuộc quyền.
- Một script validator nội bộ (ban đầu còn thiếu kiểm tra scope).
- Policy yêu cầu cả **4 Java modules** phải được đánh giá trước release.
- AppSec tracker để quản lý confirmed findings và exceptions.

### 20.2. Lần scan đầu

~~~text
Run ID: CODEQL-041
Source commit: abc1234
Database create exit: 0
Query analyze exit: 0
SARIF: valid with 0 results
SARIF upload: accepted by consumer
GitHub code scanning: no visible alerts
Original PR check: green

Hidden detail:
  api, domain, billing extracted.
  payments missing because Gradle task graph skipped it.
~~~

Nếu chỉ đọc UI, nhiều người kết luận “CodeQL không tìm thấy lỗ hổng”. **Kết luận đó không đủ căn cứ**. Phải xác định planned/extracted scope.

### 20.3. Một record đúng sau khi bổ sung validation

~~~yaml
assessment:
  run_id: "CODEQL-041"
  source_commit: "abc1234"
  language: "java-kotlin"
  query_suite: "Q12"
  database:
    technical_execution: "COMPLETED"
    planned_modules: ["api", "domain", "billing", "payments"]
    extracted_modules: ["api", "domain", "billing"]
    coverage: "PARTIAL"
  analysis:
    execution: "COMPLETED"
    raw_results: 0
  sarif:
    validity: "VALID"
    upload: "COMPLETED"
  security_conclusion: "NO_FINDINGS_IN_THREE_EVALUATED_MODULES"
  release_gate:
    decision: "BLOCK_ASSESSMENT_QUALITY"
    reason: "payments module not evaluated"
  owner: "Java build/tooling team"
~~~

**Process success, valid SARIF và successful upload vẫn có thể cùng tồn tại với coverage gap.**

### 20.4. Team sửa build/extraction

Build owner kiểm tra Gradle task graph, module dependencies, JDK và CodeQL extraction diagnostics; chọn một **approved build task** phù hợp để trích xuất đủ 4 modules. Chạy lại trên **cùng source revision** và `Q12` để so sánh công bằng.

Không chữa bằng cách:

- Đánh `payments` là excluded dù policy yêu cầu.
- Tạo SARIF rỗng khác.
- Chỉ tắt quality gate.
- Sửa token code scanning để mong báo cáo nhiều hơn.

### 20.5. Lần scan thứ hai xuất hiện finding

~~~text
Run ID: CODEQL-042
Source commit: abc1234
Database: 4/4 modules extracted
Query suite: Q12
Analysis: completed
SARIF: valid with 1 candidate in payments
Upload: successful
Quality gate: pass for planned scope
Security triage: candidate needs investigation
~~~

Finding mới xuất hiện vì **module trước đó chưa được phân tích**, không nhất thiết vì code vừa được sửa/xấu hơn. Cần ghi **NEWLY_DETECTED_AFTER_COVERAGE_REPAIR** thay vì blame một PR tác giả cụ thể.

### 20.6. Reviewer xác minh và khắc phục

Giả sử query phát hiện dữ liệu request đi vào SQL string concatenation trong module payments. Reviewer kiểm tra:

1. Source của input (HTTP/client/tenant).
2. Luồng tới SQL sink thực sự.
3. Có parameter binding/sanitizer/guard nào không.
4. Business exposure và preconditions.
5. Query pack/source revision có đúng không.

Nếu xác nhận SQL injection, technical verdict là `CONFIRMED` và ưu tiên theo policy. Developer sửa dùng parameterized query, thêm regression, CodeQL retest đúng source/extraction và khi cần bổ sung integration tests.

Nếu phát hiện query model sai vì wrapper thực parameterize an toàn, ghi FP có **evidence**, tạo negative fixture và update model, không suppress cả SQL suite.

### 20.7. SARIF upload lần thứ ba lỗi

Giả sử CodeQL trên fix commit `bcd2345` thành công, SARIF valid nhưng upload API trả 403 do token scope sai.

~~~yaml
run_id: "CODEQL-043"
source_commit: "bcd2345"
database_extraction: "COMPLETE"
query_analysis: "COMPLETED"
sarif_valid: true
sarif_upload: "FAILED_403"
local_result: "NO_FINDINGS_FOR_REVIEWED_SQL_QUERY"
code_scanning_feedback: "NOT_UPDATED"
release_gate: "DEPENDS_ON_POLICY_AND_FOLLOWUP_VERIFICATION"
~~~

Đây là **lỗi ingestion**, không phải CodeQL tự báo SQL injection, cũng không phải “CodeQL không tìm được findings vì UI trống”. Giữ SARIF ở nơi hạn quyền, sửa permission/workflow theo trust model, retry upload có giới hạn; không dùng report của commit `abc1234` thay cho `bcd2345`.

### 20.8. Bảng trạng thái xuyên suốt

| Run | Analysis | Coverage | SARIF | Consumer | Kết luận |
| --- | --- | --- | --- | --- | --- |
| 041 | Completed | 3/4 | Valid, empty | Uploaded | Assessment partial |
| 042 | Completed | 4/4 | Valid, candidate | Uploaded | Triage candidate |
| 043 | Completed | 4/4 | Valid, fix checked | Upload 403 | Local result valid; feedback incomplete |

**Không được viết lại lịch sử run 041 thành success đầy đủ** sau khi sửa. Lưu sự kiện **coverage repair**, **query outcome** và **ingestion issue** là những thông tin vận hành khác nhau.

### 20.9. Bài học rút ra

1. CodeQL không thể phát hiện code **không được extract**.
2. Valid SARIF không chứng minh coverage.
3. Code scanning API/UI không thay thế extraction diagnostics.
4. Finding mới sau sửa coverage có thể là **newly detected**, không phải mới được đưa vào code.
5. SAST triage, remediation và fix verification cần evidence đúng revision.
6. Upload fail không xóa result local đã validated.
7. Quality gate và security gate nên có **reasons và owner riêng**.

## 21. Bài tập tình huống CodeQL CI và SARIF

Mọi tình huống dưới đây là **giả định để học**. Hãy trả lời ba câu: **(1) CodeQL đã đánh giá hợp lệ đến đâu? (2) Kết quả SARIF/consumer có ý nghĩa gì? (3) Gate và bước điều tra/khắc phục đúng là gì?** Sau mỗi tình huống có gợi ý.

### Tình huống A — Database creation không chạy

CI khởi chạy CodeQL CLI nhưng báo thiếu JDK và build script chưa được phép chạy, `codeql database create` không tạo database.

**Gợi ý:** `DATABASE_CREATION_FAILED`; không có kết luận về vulnerabilities. Kiểm tra JDK/build setup, runner và quyền, chạy lại trong môi trường được phép. Đừng tạo SARIF rỗng để upload.

### Tình huống B — Database tồn tại nhưng thiếu module Java

Monorepo có `payments`, `api`, `domain` và `billing`; extractor chỉ thu ba module sau. SARIF `results: []`.

**Gợi ý:** `COVERAGE_PARTIAL`, không thể kết luận payments an toàn. Đối chiếu task graph/source inventory và logs, sửa build/extraction, kiểm tra lại cùng query suite.

### Tình huống C — No-build được bật nhưng thiếu data-flow cần thiết

Team chọn build mode `none` để PR chạy nhanh; một Java/Kotlin use case không được phân tích đầy đủ theo kỳ vọng.

**Gợi ý:** Kiểm tra **support matrix theo language/CLI/action version**, query/extraction diagnostics, baseline fixtures. Nếu không đáp ứng required scope, chọn manual/autobuild phù hợp hoặc công bố gap, không nói CodeQL đã quét tương đương full build.

### Tình huống D — Query pack không resolve được

Database tạo đúng, nhưng `codeql database analyze` không tải được approved query pack revision do mạng hoặc reference sai.

**Gợi ý:** `QUERY_RESOLUTION_FAILED`, không phải `NO_FINDINGS`. Phân biệt lỗi mạng transient (retry hữu hạn với version pin) và wrong path/config (cần sửa).

### Tình huống E — Query timeout sau một số findings

CodeQL đã phát một candidate SQL injection ở `api` nhưng analysis bị OOM trước khi kết thúc toàn suite.

**Gợi ý:** Giữ **candidate observation với provenance** để điều tra; đánh overall assessment `PARTIAL/ANALYSIS_FAILED`. Không bỏ finding đã có, không tuyên bố những queries còn lại clean.

### Tình huống F — CLI exit 0 và SARIF có high warning

`codeql database analyze` hoàn tất, tạo một SARIF result `level: error`. Pipeline đánh PASS chỉ vì process code bằng 0.

**Gợi ý:** Exit code có thể biểu diễn **execution success**, không phải security release verdict. Phải triage finding, severity và policy; nếu confirmed vượt ngưỡng, gate có thể BLOCK.

### Tình huống G — SARIF `results: []` từ một run sai nguồn

PR head là `bcd2345` nhưng artifact được lấy từ CI run của commit `abc1234`.

**Gợi ý:** `PROVENANCE_MISMATCH/STALE_REPORT`. Không sử dụng làm assurance cho PR head; kiểm tra unique run ID/source revision/size/hash và scan lại đúng target.

### Tình huống H — File có JSON hợp lệ nhưng không phải SARIF

Một script tự viết xuất JSON với `{"alerts":[]}` rồi đặt tên `codeql.sarif`.

**Gợi ý:** JSON syntax không tự là SARIF schema. Phải có `version`/`runs`/tool/results theo SARIF 2.1.0, validate với consumer; không rename file để đánh lừa ingestion.

### Tình huống I — SARIF valid nhưng upload GitHub 403

CodeQL analysis completed, SARIF có hai findings. GitHub action upload báo 403 do permission hoặc event.

**Gợi ý:** `INGESTION_FAILED`; local findings có thể hợp lệ nếu execution/coverage valid. Kiểm tra eligibility, token scopes, fork trust boundary; retry upload có kiểm soát, không tự nâng privilege.

### Tình huống J — File/line trong code-scanning UI sai

SARIF trỏ `/tmp/workspace/src/...` và annotations không tới file trên repository.

**Gợi ý:** `LOCATION_MAPPING_FAILED`. Chuẩn hóa `artifactLocation.uri`/source root/commit theo schema/host contract, test positive fixture. Report vẫn có thể chứa useful findings nhưng PR feedback sai.

### Tình huống K — PR không có inline comment

CodeQL đã upload SARIF và code scanning có alert, nhưng không có một bình luận review ngay trên dòng code.

**Gợi ý:** **Code scanning alert** và **inline PR review comment** không cùng chức năng. Xác minh host event/diff/permission; nếu business requirement là comment, cần adapter phù hợp hoặc báo feature not supported, không tuyên bố scanner không phát findings.

### Tình huống L — GitLab generic artifact được coi là security report

Jenkins/GitLab CI lưu `results.sarif` làm generic artifact. Dashboard GitLab không hiện SAST vulnerability report.

**Gợi ý:** Lưu artifact ≠ ingest **GitLab security report schema**. Cần importer/converter thích hợp hoặc external AppSec dashboard; kiểm tra license/feature version. Không đổi tên SARIF thành `gl-sast-report.json`.

### Tình huống M — Rule level bị map thành CVSS

CodeQL SARIF `level: warning` được bot tự đổi thành CVSS 9.8, tạo ticket Critical khi chưa triage.

**Gợi ý:** SARIF `level` không tự là CVSS hoặc TP. Lưu original rule/severity, áp mapping policy có reviewer và business impact; cần phân biệt provisional priority với confirmed vulnerability.

### Tình huống N — Custom query gây false positive

Một query báo SQL injection khi app dùng wrapper `safeQuery()` thực hiện PreparedStatement đúng và đã được review.

**Gợi ý:** Có thể là `FALSE_POSITIVE` của query/model. Đọc wrapper, tạo negative fixture, cập nhật sanitizer/taint model hoặc suppress narrow finding có evidence. Không tắt mọi queries SQL.

### Tình huống O — CodeQL không phát hiện BOLA

API `GET /api/orders/{id}` cho user B đọc dữ liệu của A theo authorized integration test. CodeQL query suite không báo.

**Gợi ý:** Đây là **business authorization vulnerability** đã có runtime evidence, có thể ngoài model/query scope. Cần sửa AuthZ server, bổ sung integration/DAST tests và custom SAST model nếu phù hợp; không gọi `0 CodeQL findings` là không có BOLA.

### Tình huống P — Finding biến mất do query update

Không đổi source code, nhưng Q13 trả 3 alerts trong khi Q12 có 10.

**Gợi ý:** So query pack/CLI/model/scope drift. Không mark 7 findings fixed nếu chưa có code change và valid retest. Giữ original reports và query revisions.

### Tình huống Q — PR build scripts có thể đọc secret

Repo từ fork chạy `./gradlew assemble` trong privileged workflow có registry/admin token.

**Gợi ý:** Vi phạm **untrusted code/privileged runner boundary**. Chạy build trong runner cô lập, giảm token scopes, tách publisher, không cấp credentials rộng chỉ để CodeQL analysis chạy.

### Tình huống R — CodeQL query bundle được thay trong PR

Developer sửa query config để bỏ security-extended queries, khiến PR không có findings.

**Gợi ý:** Thiếu policy guard. Pin/review query packs và changes bằng CODEOWNERS/branch protection hoặc trusted configuration. Query scope giảm phải báo `QUERY_SCOPE_CHANGED`, không nói fixed.

### Tình huống S — SARIF upload hai lần tạo duplicated analyses

Pipeline đã dùng CodeQL analyze action tự publish, đồng thời chạy `upload-sarif` cùng report thiếu cách phân biệt categories.

**Gợi ý:** Kiểm tra producer/action behavior và strategy upload. Tránh duplicate entries/conflicts; dùng một authoritative publisher hoặc unique categories khi cần nhiều analyses, giữ run IDs.

### Tình huống T — Hai findings cùng rule, cùng file

CodeQL báo hai SQL sinks ở cùng Java file; tracker dedup chỉ theo queryId+file nên gộp thành một ticket.

**Gợi ý:** Có thể là hai vulnerabilities khác nhau. Dùng semantic sink/source path/fingerprint và triage root cause; không dedup chỉ theo query/file.

### Tình huống U — Line shift tạo duplicate tickets

Một comment được thêm vào đầu file; finding dịch từ line 42 sang 48, bot tạo ticket mới.

**Gợi ý:** Finding identity không nên chỉ theo `path:line`. Dùng vendor fingerprints khi hỗ trợ và normalized semantic location, test move/rename/revert.

### Tình huống V — CodeQL alert biến mất vì Java module bị skip

Ticket SQL injection đang open. Lần chạy tiếp theo thiếu module chứa lỗi nên code scanning không thấy alert. Bot tự đóng ticket.

**Gợi ý:** **Sai vòng đời finding**. Missing coverage là `NOT_EVALUATED`, không phải fix. Giữ ticket open và sửa extraction. Chỉ đóng khi verified fix đúng source/query scope.

### Tình huống W — Risk acceptance expired nhưng gate vẫn cho merge

Một finding đã confirmed được chấp nhận rủi ro đến ngày đã qua; code scanning UI vẫn ghi dismissed/accepted.

**Gợi ý:** Gate phải đối chiếu **risk register có thẩm quyền, scope, approver, expiry và controls**, không dùng UI dismissal như approval vĩnh viễn. Cần reassessment khi expiry.

### Tình huống X — Kết hợp CodeQL với ZAP sai build

CodeQL phân tích commit B, nhưng ZAP quét staging chạy image commit A. Dashboard ghép hai kết quả nói release B đã được SAST/DAST kiểm tra.

**Gợi ý:** `DEPLOYMENT_PROVENANCE_MISMATCH`. Link source commit→build/image digest→deployment→DAST run, không suy hai phép kiểm tương ứng cùng artifact.

### Tình huống Y — CodeQL report có PII/secrets trong snippet

Pipeline tự đính full SARIF lên ticket mà mọi developer đọc được, trong đó chứa một dummy secret được scanner tìm thấy.

**Gợi ý:** Đó là **data handling defect**. Sửa redact/access controls/evidence reference, review retention và revoke/rotate nếu đó là credential thật. Không dùng raw snippets làm PR comment public.

### Tình huống Z — Required CodeQL gate bị skipped

CodeQL scan stage failed, downstream quality gate không chạy vì pipeline `needs/when`, nhưng branch protection chỉ nhìn check khác đã pass.

**Gợi ý:** Required assessment chưa hoàn thành. Thiết kế gate/aggregator xử lý `FAILED/SKIPPED/CANCELLED`, bắt buộc kết luận `BLOCK_ASSESSMENT_QUALITY` hoặc exception có quyền. Không lấy “không có status đỏ” làm bảo đảm an toàn.

## 22. Checklist trước khi công bố CodeQL đã tích hợp CI/SARIF

### 22.1. Phạm vi và quyền sử dụng

- [ ] Định nghĩa rõ repository, ngôn ngữ, Java/Kotlin modules, source roots và owner.
- [ ] Có CodeQL CLI/Action hợp lệ với repository, license/plan và CI environment.
- [ ] Không giả định GitHub code scanning/annotations tồn tại trên mọi platform.
- [ ] Phân biệt SAST CodeQL với DAST ZAP và các business authorization integration tests.
- [ ] Chốt PR/main/scheduled/release scans nào **bắt buộc** theo policy.
- [ ] Ghi expected commit/build/branch, rule/query versions và scan scope.
- [ ] Có positive/negative test fixtures để đánh giá query/model.
- [ ] Không dùng production credentials hoặc dữ liệu khách hàng thật trong PoC.

### 22.2. Build và database extraction

- [ ] Source checkout đúng commit thực sự được phân tích.
- [ ] Language identifiers/build modes đúng version và support matrix.
- [ ] JDK/Maven/Gradle toolchain đúng với project.
- [ ] Build command được review và không chạy privileged scripts trên untrusted PR.
- [ ] Required Java modules/tasks được compile/extract hoặc có bằng chứng tương đương.
- [ ] Generated source/annotation processor/classpath được kiểm tra.
- [ ] Expected vs extracted modules/files có phương pháp đo được.
- [ ] Build/extraction warnings/errors được ghi và phân loại.
- [ ] Không gọi database create exit 0 là `COVERAGE_COMPLETE` khi thiếu evidence.
- [ ] Missing module tạo coverage gap riêng; không bị bỏ qua trong security gate.

### 22.3. Query packs và analysis

- [ ] Query suite/pack được xác định và version/revision được pin/ghi.
- [ ] Query pack dependencies tải được hoặc lỗi rõ ràng.
- [ ] Queries chạy xong theo planned rules/suite, không có silent skip ngoài policy.
- [ ] Resource timeout/OOM được phân loại.
- [ ] Custom source/sink/sanitizer/guard models có positive/negative fixtures.
- [ ] Query update có regression tests và báo drift so với baseline.
- [ ] Scanner execution status khác raw finding count.
- [ ] CodeQL finding severity không tự đồng nghĩa TP/CVSS.
- [ ] Trạng thái analysis partial không che findings đã thu hợp lệ.

### 22.4. SARIF và report integrity

- [ ] Có SARIF output máy đọc được nếu CLI và môi trường hỗ trợ.
- [ ] `version`/`runs[]`/`tool.driver`/`results[]` đúng consumer contract.
- [ ] Một file multiple-runs không bị parser bỏ qua từ run thứ hai.
- [ ] Query/rule IDs, message/level, locations, codeFlows khi có không bị biến dạng.
- [ ] Source paths và line/column map đúng repository root và commit.
- [ ] Không dùng report của CI attempt/commit trước.
- [ ] Empty `results: []` chỉ được diễn giải sau extraction/query validity.
- [ ] File missing/truncated/invalid thành `REPORT_INVALID/MISSING`, không thành zero.
- [ ] Có metadata sidecar: tool, query suite, source, extraction, diagnostics, scope.
- [ ] SARIF gốc và logs đã lọc được lưu có hash/ACL/retention phù hợp.
- [ ] Secret/PII trong SARIF messages/snippets không bị phát tán ra nơi quyền rộng.

### 22.5. CI integration và consumer

- [ ] Cấu hình GitHub Actions/GitLab/Jenkins được kiểm thử trên runner thật hoặc equivalent.
- [ ] Action images/versions/query packs được pin/review.
- [ ] CI token/security-events permission không quá rộng.
- [ ] PR từ fork hoặc untrusted branch được xử lý theo trust boundary.
- [ ] Code scanning/SARIF consumer thực sự hỗ trợ upload theo plan/version.
- [ ] Nếu GitLab yêu cầu schema riêng, có converter đã thử hoặc dùng generic artifact đúng nghĩa.
- [ ] Upload failure không bị coi CodeQL không tìm findings.
- [ ] Code scanning UI được mở để verify positive fixture file/line.
- [ ] PR status/check khác code scanning alert/inline comment được mô tả đúng.
- [ ] Không upload trùng report qua nhiều producers thiếu correlation.
- [ ] Skipped/cancelled upstream jobs không khiến required gate bị bỏ.
- [ ] Có retry/backoff hữu hạn cho transient API errors và idempotent ingestion.

### 22.6. Triage, remediation và release gate

- [ ] Assessment quality gate và security risk gate độc lập.
- [ ] Quality gate xem source commit, extraction, query, SARIF, diagnostics và scope.
- [ ] Security gate phân biệt raw candidate, `CONFIRMED`, `FALSE_POSITIVE` và `NEEDS_INVESTIGATION`.
- [ ] Severity/priority mapping có policy và ghi original query level.
- [ ] FP decision có evidence, reviewer và review trigger.
- [ ] Risk acceptance có owner, approval, scope, controls, expiry.
- [ ] Scanner outage waiver khác risk acceptance cho vulnerability thật.
- [ ] Một run partial có finding thật giữ cả finding và coverage gap.
- [ ] Finding ID/dedup không chỉ theo file và số dòng.
- [ ] Bot không tự đóng ticket vì report missing hoặc query không chạy.
- [ ] Fix verification gắn đúng commit/query suite/source scope.
- [ ] Nếu lỗ hổng cần runtime behavior, có integration/DAST tests với fixtures phù hợp.
- [ ] Release report nêu rõ **đã đánh giá gì, chưa đánh giá gì, phát hiện gì, vì sao allow/block/review**.

### 22.7. Vận hành và bảo trì

- [ ] Đo thời gian database create, query analyze, SARIF upload và queue.
- [ ] Đo scanner execution success riêng với valid coverage success.
- [ ] Theo dõi source modules bị bỏ qua liên tiếp, query pack drift và outdated results.
- [ ] Có process lưu raw artifacts, schema/version metadata và audit history.
- [ ] Có owner xử lý tool/build/ingestion outages và SLA phù hợp.
- [ ] Có unit/golden tests cho gate khi report rỗng, missing, malformed, wrong commit.
- [ ] Có plan nâng CodeQL CLI/action/query pack với fixture regression.
- [ ] Có kế hoạch migration/export findings khi đổi code scanning consumer.
- [ ] Có quy trình thu hồi secrets khi CI logs/reports vô tình lộ credentials.

## 23. Nguồn tham khảo và điều cần xác minh theo môi trường

Các tài liệu dưới đây là nguồn tham khảo để **đối chiếu cú pháp và khả năng của đúng phiên bản/môi trường** trước khi vận hành thật. Các lệnh trong bài được trình bày làm ví dụ, **không xác nhận đã chạy hay thành công**:

1. [CodeQL documentation](https://codeql.github.com/docs/) — khái niệm queries, code databases, CLI và query writing.
2. [CodeQL CLI manual (GitHub Docs)](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — cú pháp `database create`, `database analyze` và các lệnh theo phiên bản.
3. [CodeQL CLI usage (GitHub Docs)](https://docs.github.com/en/code-security/codeql-cli/using-the-codeql-cli) — workflows CLI/database/query analysis.
4. [CodeQL language support (GitHub Docs)](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql) — định hướng ngôn ngữ và tích hợp code scanning; cần kiểm tra support matrix cập nhật.
5. [GitHub CodeQL Action](https://github.com/github/codeql-action) — CodeQL workflow init/analyze/upload integration; pin major version/SHA và review action release notes.
6. [GitHub code scanning documentation](https://docs.github.com/en/code-security/code-scanning) — quyền truy cập, PR feedback, code scanning alerts và SARIF.
7. [GitHub — Uploading a SARIF file](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/uploading-a-sarif-file-to-github) — schema, permissions, repository/ref và upload behavior.
8. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — runner jobs, `permissions`, matrix và event behavior.
9. [OASIS SARIF v2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — schema, runs, results, locations, codeFlows, fingerprints.
10. [GitLab CI/CD documentation](https://docs.gitlab.com/ci/) — pipelines, artifacts, rules và runners.
11. [GitLab security scanner integration guidance](https://docs.gitlab.com/development/integrations/secure/) — các ràng buộc schema/tích hợp cần kiểm tra theo phiên bản.
12. [Jenkins Pipeline documentation](https://www.jenkins.io/doc/book/pipeline/) — agents, archiveArtifacts, status và script semantics.
13. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — cách xác minh mã nguồn và root causes sau SAST.
14. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu kiểm soát bảo mật làm ground truth.
15. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — bổ sung DAST cho auth, sessions và runtime behavior.
16. [NIST Secure Software Development Framework, SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — quản trị quá trình phát triển, security verification và remediation.

**Không được mặc định**: CodeQL CLI version nào cũng hỗ trợ cùng language ID/build mode, GitHub code scanning có ở mọi plan, GitLab/Jenkins tự import SARIF thành native vulnerability report, PR from fork có token upload, hoặc CodeQL SARIF luôn có đầy đủ extraction diagnostics. Mọi điểm phải được **test với môi trường của tổ chức** và ghi **SUPPORTED / NOT_SUPPORTED / NOT_TESTED / CONDITIONALLY_SUPPORTED**.

## Ghi nhớ

**Tích hợp CodeQL vào CI thành công phải chứng minh cả “CodeQL đã phân tích đúng mã nguồn cần đánh giá” và “kết quả được xuất/hiển thị đúng nơi theo điều kiện của môi trường”.** CodeQL xây **database**, chạy **approved queries**, sinh **SARIF** khi CLI/workflow hỗ trợ; host chỉ hiển thị code-scanning alerts nếu có **tính năng, quyền, schema và source mapping phù hợp**. Hãy giữ riêng **database extraction, query execution, SARIF integrity, upload/feedback, coverage, finding verdict và release gate**. **Một SARIF rỗng không chứng minh source an toàn khi module chưa được extract; một upload thành công không sửa được thiếu coverage; một upload thất bại không xóa findings hợp lệ đã được phát hiện.** CodeQL tìm tín hiệu trong mã nguồn, nhưng business authorization, session và runtime behavior có thể cần **Semgrep rules bổ sung, integration tests và ZAP DAST có ủy quyền**. Chỉ xác nhận khắc phục khi code fix được kiểm tra lại trên **đúng commit/artifact** với queries/coverage hợp lệ, bảo vệ source/secrets và có bằng chứng rõ ràng cho quyết định allow, block hoặc review.
