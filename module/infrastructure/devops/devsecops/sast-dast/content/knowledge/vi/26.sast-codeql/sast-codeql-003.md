# Tạo cơ sở dữ liệu, chạy truy vấn và đọc kết quả

Khi một công cụ SAST trả về cảnh báo “SQL injection tại dòng 83”, công việc thực tế mới bắt đầu: liệu file ấy đã được phân tích với đúng dependency, query nào phát hiện luồng input, có đường dữ liệu đi từ HTTP request tới SQL sink hay không, và bản sửa đã được xác minh trên đúng commit chưa? Với **CodeQL**, chất lượng câu trả lời phụ thuộc ba giai đoạn liên tiếp: **tạo cơ sở dữ liệu phân tích (CodeQL database)**, **chạy đúng truy vấn/query suite**, và **đọc, kiểm chứng kết quả**.

Không phải mọi lỗi triển khai CodeQL đều biểu hiện bằng thông báo đỏ. Có trường hợp database được tạo nhưng thiếu module Java; phân tích tạo file SARIF hợp lệ nhưng chỉ chứa một phần source; hoặc báo cáo có `results: []` vì bộ query không chứa rule phù hợp. Nếu chỉ nhìn “job xanh, 0 cảnh báo”, đội DevSecOps rất dễ tin nhầm vào một kết quả không đủ phạm vi.

Bài **“Tạo cơ sở dữ liệu, chạy truy vấn và đọc kết quả”** thuộc chương **SAST với CodeQL** của module **DEVSECOPS_SAST_DAST**. Mục tiêu rộng của module là phân biệt SAST với DAST, biết chọn cách phát hiện và xác minh lỗ hổng trong mã nguồn và ứng dụng đang chạy, xử lý cảnh báo sai, và đưa **Semgrep, CodeQL, OWASP ZAP** vào CI/CD một cách có kiểm chứng.

**Sau bài học, bạn có thể:**

1. Giải thích CodeQL database chứa thông tin gì và **không** phải là database nghiệp vụ.
2. Chuẩn bị source snapshot, đúng ngôn ngữ, công cụ build/extractor và phạm vi modules trước khi tạo database.
3. Thực hiện luồng CLI **`codeql database create` → `codeql database analyze` → kiểm tra SARIF**, có ghi nhận tool/query versions.
4. Phân biệt `java-kotlin` với `javascript-typescript` và lý do các ngôn ngữ/build modes có yêu cầu trích xuất khác nhau.
5. Chọn security query suite, query pack, custom query và hiểu vì sao một query mới có thể phát hiện lỗi cũ.
6. Đọc `runs`, `rules`, `results`, `locations` và `codeFlows` trong SARIF để truy dấu nguồn–đích.
7. Phân loại true positive, false positive, needs verification và coverage gap dựa trên **code + runtime context**.
8. Đối chiếu một lỗi SQLi Java/Spring với phương án parameter binding; dùng fixture và kiểm thử hồi quy để xác minh.
9. Thiết kế CI/CD kiểm soát build/extraction errors, thiếu ngôn ngữ/module, chất lượng quét, secrets và publication.
10. Nêu rõ khi nào CodeQL cần được bổ sung bằng Semgrep rule, API tests hoặc ZAP/DAST trên staging.

> **Phạm vi thực hành:** Chỉ dùng mã nguồn hoặc ứng dụng mà bạn được phép phân tích. Những đoạn Java “không an toàn” trong bài là **fixture tĩnh tại lab** với dữ liệu giả; không chạy chúng trên dịch vụ thật. CodeQL/SARIF có thể lưu source path, code snippet, query message và đường codeflow nhạy cảm; không tự động gửi raw reports đến kênh rộng quyền.

## 1. CodeQL nằm ở đâu trong chu trình SAST?

**CodeQL** trích xuất mô hình mã nguồn thành một cơ sở dữ liệu phục vụ truy vấn. Các **CodeQL queries** chạy trên mô hình này để xác định những cấu trúc hoặc luồng dữ liệu đáng quan tâm, chẳng hạn dữ liệu từ `@RequestParam` đi tới một API thực hiện truy vấn SQL không tham số hóa.

```mermaid
flowchart LR
    A["Repository + commit SHA"] --> B["Build/extraction theo ngôn ngữ"]
    B --> C["CodeQL database"]
    D["Query packs / suites + versions"] --> E["CodeQL database analyze"]
    C --> E
    E --> F["SARIF / CSV / result artifacts"]
    F --> G["Scan health + coverage checks"]
    G --> H["Triage source-to-sink"]
    H --> I["Fix + regression + CI gate"]
    I --> J["Staging/API/DAST xác minh khi cần"]
```

Điểm khác biệt quan trọng so với một rule matching chỉ đọc văn bản source là **CodeQL có mô hình chương trình có thể được truy vấn**, cho phép nhiều query thực hiện phân tích dataflow/callgraph phụ thuộc ngôn ngữ, thư viện và cách trích xuất. Nhưng **không phải query nào cũng phân tích được liên file**, và việc có database không bảo đảm model hiểu mọi framework/custom wrapper.

### Ba mức “thành công” phải tách

| Mức | Điều được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| **Database created** | Lệnh tạo database đạt điều kiện của CLI | Tất cả modules, languages và files đã được trích xuất đủ |
| **Queries analyzed** | Query suite đã chạy và có output theo cấu hình | Mọi rủi ro được biểu diễn bằng queries; mọi đường dữ liệu đã được model |
| **Finding verified** | Code/runtime review chứng minh vi phạm security invariant | Những nơi khác của ứng dụng đã an toàn tuyệt đối |

**Câu cần tránh:** “CodeQL tạo SARIF rỗng, vậy code không có lỗ hổng.” Diễn đạt đúng là: “Không phát hiện finding trong **phạm vi database, suite và phiên bản đã phân tích thành công**.”

## 2. CodeQL database không phải database của ứng dụng

CodeQL database là **tập dữ liệu phân tích được extractor tạo từ source/build**. Nó không phải PostgreSQL/MySQL của dịch vụ, không lưu dữ liệu người dùng để scanner truy vấn, và không cần API production đang chạy.

### So sánh ba đối tượng

| Đối tượng | Chứa gì | Dùng để làm gì |
|---|---|---|
| **Application database** | Bảng nghiệp vụ, records, transaction | Ứng dụng vận hành |
| **CodeQL database** | Mô hình source, symbols, relations và dữ liệu extractor tạo | CodeQL queries phân tích mã |
| **SARIF report** | Quy tắc, findings, vị trí, thông điệp và có thể có codeflow | Triage, code scanning, audit |

Một CodeQL database được tạo từ checkout có thể bao gồm thông tin đủ nhạy cảm để bảo vệ như source code. Một SARIF có thể còn lộ code snippet hoặc literal test credential. **Không đồng nhất database/report với dữ liệu “vô hại vì chỉ là metadata”.**

### Vòng đời tạo database

```text
approved source snapshot
   → identify language(s)
   → select extractor / build mode
   → run extraction with build if applicable
   → finalize database
   → record extraction diagnostics and coverage
   → run queries
   → export findings for controlled review
```

Database phục vụ **snapshot cụ thể**. Khi code hoặc dependency/build config thay đổi, bạn phải có quy trình tạo/cập nhật database phù hợp; không tự dùng database cũ để chứng minh bản sửa trên commit mới.

## 3. Chuẩn bị lab và checklist trước khi chạy CLI

Trước khi dùng CodeQL, hãy xác định:

- **Repository, commit SHA, branch:** quét đúng checkout đã chọn, không một working tree thay đổi trong lúc tạo database.
- **Ngôn ngữ thực:** Java, Kotlin, JavaScript, TypeScript, Python, Go, C#, v.v.; không suy chỉ từ extension.
- **Modules và build:** Maven/Gradle multi-module, npm/pnpm, generated source, annotation processing, private dependencies.
- **CodeQL CLI và query packs:** phiên bản được phê duyệt và pin/ghi trong manifest.
- **Target/threat model:** SQLi, XSS, path traversal, insecure deserialization, credential logging, authorization gaps.
- **CPU/RAM/disk:** extraction, database files và queries có thể tốn nhiều tài nguyên.
- **Quyền mạng/secret:** chỉ cấp quyền tối thiểu để build; không cung cấp production credentials.
- **Kênh lưu kết quả:** raw database/SARIF hạn chế quyền, báo cáo chia sẻ đã sanitize.
- **Điều kiện nhận kết quả:** expected modules, query suites, parse/extraction errors, scan health và baseline.

### Ví dụ cây thư mục minh họa

```text
orders-platform/
├── services/
│   └── orders/
│       ├── src/main/java/com/example/orders/
│       │   ├── api/OrderController.java
│       │   ├── service/OrderService.java
│       │   └── repo/OrderQueryRepository.java
│       ├── src/main/resources/application.yml
│       └── build.gradle.kts
├── shared/
│   └── security/src/main/java/...
├── web/
│   ├── src/components/OrderSearch.tsx
│   ├── package.json
│   └── tsconfig.json
├── settings.gradle.kts
└── .github/workflows/security.yml
```

Đây là **repo giả định**. Lệnh CLI dưới đây dùng cấu trúc tương tự. Khi áp dụng thật, sửa đường dẫn/ngôn ngữ/build dựa trên repository được cấp quyền, không tự tạo hoặc đọc file ngoài nhiệm vụ đang làm.

### Hai nguyên tắc ban đầu

**Thứ nhất:** `--source-root` là ranh giới nguồn được trích xuất; chọn sai root có thể bỏ qua shared modules. **Thứ hai:** một command build thành công không bảo đảm CodeQL extractor đã quan sát toàn bộ lệnh compile cần thiết. Phải kiểm tra **module/extractor coverage** bằng diagnostics hoặc cơ chế kiểm định của CI.

## 4. Cài đặt và định danh phiên bản CodeQL CLI

Trong môi trường được quản trị, CodeQL CLI thường được cấp từ **bundle/CLI release đã phê duyệt**, CI action hoặc image có version/digest cố định. Không dùng việc tải binary/query pack từ nguồn không được kiểm soát như một phần của bài tập.

### Lệnh kiểm tra trước khi quét

```bash
# Tại terminal có CodeQL CLI trên PATH.
codeql version

# Quan sát ngôn ngữ có thể sử dụng trong CLI đang cài.
codeql resolve languages

# Quan sát query packs có thể resolve trong môi trường.
codeql resolve qlpacks
```

Những lệnh này giúp xem môi trường hiện tại, **không chứng minh mọi ngôn ngữ và framework đều được phân tích chính xác**. Hỗ trợ ngôn ngữ, cú pháp option và khả năng query packs có thể thay đổi theo CLI release/installation, nên cần kiểm tra help của **phiên bản được pin**:

```bash
codeql database create --help
codeql database analyze --help
```

### Tại sao phải ghi cả CLI và packs?

CodeQL CLI/extractor version quyết định khả năng hiểu language syntax, database extraction và nhiều hành vi phân tích. **Query pack** quyết định logic phát hiện. Cùng một source commit nhưng dùng query pack khác nhau có thể tạo số findings khác nhau.

Nên lưu:

```yaml
analysis_environment:
  codeql_cli_version: "record-installed-version"
  extractor_versions: "record-installed-versions"
  query_pack_ref: "approved-version-or-digest"
  source_commit: "approved-commit-sha"
  build_tool: "Gradle or Maven with verified version"
  operating_system: "CI-runner-image-ref"
  scope: "approved-Java-and-TypeScript-modules"
```

Mẫu trên là **metadata khái niệm**, không phải cấu hình CodeQL trực tiếp. Đừng điền “latest” thay cho phiên bản có thể tái hiện.

## 5. Ngôn ngữ của database: chọn đúng và đủ

CodeQL CLI nhận mã ngôn ngữ riêng. Một số nhóm thường gặp trong các bản CLI hỗ trợ:

| Nhóm | Language identifier thường dùng | Điểm phải xác minh |
|---|---|---|
| Java/Kotlin | `java-kotlin` | Java và Kotlin sources; compiler/build mode, generated files |
| JavaScript/TypeScript | `javascript-typescript` | JS/TS/JSX/TSX; source roots và dependencies |
| Python | `python` | Imports, virtual environment, framework sources |
| C# | `csharp` | Solution/build configuration và generated code |
| Go | `go` | Modules, build tags và packages |
| C/C++ | `cpp` | Compile commands, native code và build |
| Ruby | `ruby` | Framework models và version |
| Swift | `swift` | Platform/toolchain/build support |
| Rust hoặc ngôn ngữ khác | Tùy phiên bản/hỗ trợ hiện hành | Không suy đoán; kiểm tra `resolve languages` |

**Không tự kết luận có support production-grade cho mọi dòng từ bảng.** Đây là danh mục để **kiểm tra điều kiện tương thích** trên phiên bản cài đặt. Ví dụ việc CLI nhận `java-kotlin` không có nghĩa query suite/mô hình có thể hiểu mọi custom Kotlin coroutine hoặc Spring annotation.

### Database theo ngôn ngữ trong monorepo

Một monorepo Spring + React có thể yêu cầu các database/phân tích riêng theo ngôn ngữ:

```text
analysis/
  codeql-db-java/  → Java/Kotlin modules
  codeql-db-js/    → JavaScript/TypeScript modules
```

Đây là **tên đường dẫn ví dụ**. Không ghi đè database của Java bằng database JS; không coi Java scan là đã kiểm tra `OrderSearch.tsx`. Cần aggregation theo expected language/module inventory.

## 6. Tạo CodeQL database cho Java/Spring bằng build đã kiểm soát

Dưới đây là chuỗi thao tác minh họa chạy trong **repository Java/Gradle thử nghiệm**, có quyền và có CodeQL CLI tương thích. Dùng script build chuẩn của project hoặc command được chủ sở hữu chấp thuận.

### Bước A — Xác định source root và build

Giả định:

- Repo là một multi-module Gradle project.
- Source chứa `services/orders` và `shared/security`.
- `./gradlew` là Gradle wrapper đáng tin trong checkout được duyệt.
- Build không cần production credentials và không gọi dịch vụ ngoài phạm vi.

### Bước B — Tạo database

```bash
# Từ repository root trên runner POSIX, tạo database mới.
# Chỉ dùng trên source và build script đã được review.
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew clean classes"
```

Đây là **lệnh minh họa theo CLI thường dùng**, không phải lệnh chắc chắn chạy nguyên vẹn trên mọi phiên bản/project. Các option/modes thay đổi theo release; hãy đối chiếu `codeql database create --help` của CLI đã pin. Một số project dùng Maven hoặc build riêng cho từng module. Những phiên bản hỗ trợ build mode khác có thể cho phép cách trích xuất khác; chọn theo hướng dẫn của engine đang dùng và **kiểm chứng lượng mã đã extract**.

### Điều gì diễn ra?

1. CodeQL chuẩn bị database và extractor cho `java-kotlin`.
2. Extractor quan sát source/build theo cơ chế của ngôn ngữ và mode.
3. Công cụ tạo thông tin phân tích có thể truy vấn.
4. Command hoàn tất hoặc báo lỗi khi build/extraction không đạt.
5. Pipeline phải kiểm tra **các modules mong đợi** có thực sự hiện diện.

### Khi dùng Maven

```bash
# Chỉ là build command ví dụ; mô hình modules khác nhau cần chỉnh.
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests compile"
```

**Không mặc định tắt tests là “an toàn” cho mọi repo.** Đó là tối ưu minh họa cho extraction khi test không cần thiết; với project có source/generated code từ test/build plugins hoặc phụ thuộc vào bước test setup, phải đánh giá ảnh hưởng. Không vô hiệu một security check bắt buộc chỉ để tạo database nhanh.

### Tránh lỗi root và build scope

```bash
# Cần review: command có thể chỉ compile một submodule.
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=services/orders \
  --command="./gradlew :services:orders:classes"
```

Nếu finding có thể xuyên `shared/security` và `services/orders`, đường dẫn trên có thể thiếu source hoặc model liên module. **Không suy bằng cách nhìn tên database**; check source extraction thực tế.

## 7. Tạo database Java/Kotlin đúng với monorepo và codegen

### Các câu hỏi quan trọng

- Có nhiều `build.gradle.kts`/`pom.xml` và các module phụ thuộc nhau?
- Lệnh build có compile đủ source package/target?
- Có annotation processors sinh source/mappers/JPA metamodel?
- Có OpenAPI/protobuf codegen xảy ra **trước/sau** khi CodeQL extractor hoạt động?
- Có custom compile tasks, generated Java source roots hoặc profiles?
- Kotlin có được compile theo build đang được observe không?
- Repo dùng JDK nào, annotation processor nào, có private dependencies?
- Có build cache khiến bước compile thực sự bị skip mà bạn không chú ý?
- Có những conditional modules chỉ build khi có flag/environment?
- Có native tools/worker components không nằm trong Java/Kotlin database?

### Build cache và extraction

CodeQL cần có cơ hội trích xuất **các compilation units** dự kiến. Nếu build tool lấy kết quả từ cache mà không thực sự thực hiện pha compile cần quan sát, phạm vi database có thể khác dự tính tùy extractor/build mode. Vì vậy, dùng build command và cache policy phù hợp với CodeQL version; xác minh kết quả, không tự cho rằng `BUILD SUCCESSFUL` nghĩa là extraction đủ.

### Mã sinh là một quyết định coverage

| Loại | Ví dụ | Cách quyết định |
|---|---|---|
| Java first-party | Controller/service/repository | Phải thuộc source scope |
| Java/Kotlin generated runtime | API stubs, serializer/mapper | Cân nhắc cả generator và generated output |
| Generated DTO/types | Type/value wrappers | Đánh giá rủi ro và ưu tiên |
| Build artifacts | `.class`, archives | Không tự là source CodeQL database target |
| External dependency bytecode | Framework/library | Library model/dependency context, không nhầm với source được trích xuất đầy đủ |
| Custom security wrappers | `requireOwner()`, `SecureSqlHelper` | Cần query/model kiểm chứng cách xử lý |

Không dùng một exclude `**/generated/**` vô điều kiện để tạo database “sạch” khi generated runtime code có chứa logic bảo mật.

## 8. Tạo database cho JavaScript/TypeScript

Đối với frontend React/TypeScript hoặc Node.js, CodeQL có nhóm ngôn ngữ `javascript-typescript`. Cách extraction khác ngôn ngữ biên dịch truyền thống; không nên bê nguyên `--command="./gradlew..."` sang JS.

### Ví dụ tạo database

```bash
# Từ repository root có web/src; CLI hỗ trợ language identifier.
codeql database create codeql-db-js \
  --language=javascript-typescript \
  --source-root=.
```

Với bản CLI/mode yêu cầu setup/build khác, phải xem `--help` và xác nhận phạm vi TypeScript/TSX đã được trích xuất. Sau tạo database, ghi rõ **source roots** có `web/src`, `web/src/api`, shared packages và JSX/TSX modules thuộc scope.

### Điều cần kiểm thử với React/SPA

- `OrderSearch.tsx` có mặt trong source scope.
- `location.search` và response JSON có thể là nguồn dữ liệu không tin cậy.
- `innerHTML`, `dangerouslySetInnerHTML` và event handlers/raw HTML là sink cần review.
- React text interpolation thường tạo text an toàn; không gán mọi dấu `<` trong JSX thành XSS.
- Route/component lazy loaded có được phân tích từ source snapshot?
- API client nằm ở `web/src/generated` là code runtime hay chỉ types-only?
- Monorepo có nhiều `package.json`, npm/pnpm workspaces cần chọn root hợp lý?
- Các client-side sinks khác ngoài browser HTML, như URL navigation, `window.open`, logs hay local storage, có queries/model phù hợp?

**Database có file TypeScript không tự chứng minh browser route có thể reach sink.** Trường hợp cần xác nhận DOM behavior, bổ sung browser test/ZAP trên staging.

## 9. Chuẩn đoán database health và coverage

Sau `database create`, cần coi database là **đầu ra phải được xác nhận**, không chỉ một thư mục tồn tại.

### Các kiểm tra theo tầng

| Tầng | Kiểm tra | Nếu không đạt |
|---|---|---|
| Source snapshot | Commit/branch và worktree đúng | Không dùng kết quả để gắn vào PR khác |
| Language | Expected `java-kotlin`, `javascript-typescript` | `COVERAGE_GAP` |
| Build/extraction | Build có chạy và extractor không fail? | `SCAN_FAILED/INCOMPLETE` |
| Modules/packages | `orders`, `shared/security`, `web` có trong analysis scope? | `SCAN_INCOMPLETE` |
| Files/symbols | Controllers, services, query helper, DOM components có đại diện? | Điều tra source root/build/globs |
| Queries | Packs resolve và suite chạy đủ? | `SCAN_FAILED/INCOMPLETE` |
| Output | SARIF/schema parse được, run/query metadata đúng? | `REPORT_UNVERIFIED` |
| Reporting | Có lọc secrets và phân quyền artifacts? | `PUBLICATION_BLOCKED` |

### Những tín hiệu cần ghi

- CodeQL CLI version, extractor version, language ID.
- Create command/mode và build exit status.
- Số module/symbol/source files được xác minh trong scope; cách đo cần được định nghĩa theo tool version.
- Warnings/errors về parser, compilation, dependencies.
- Query pack ref, suite và số queries thực chạy.
- Query timeout, out-of-memory hoặc skipped queries.
- Commit/source root, build toolchain, OS/runner image.
- Kích thước/trạng thái database và SARIF theo quy trình restricted.
- Số findings, **nhưng số 0 không thay thế các tín hiệu health khác**.

**Không giả định một CodeQL command sẽ có đúng cùng các field diagnostics giữa mọi phiên bản.** Tích hợp CI cần pin CLI/format và test failure modes để biết dấu hiệu nào biểu thị missing extraction.

## 10. Query, query pack và query suite khác nhau thế nào?

Một **CodeQL query** là chương trình truy vấn mô hình code. **Query pack** đóng gói một hay nhiều truy vấn và metadata/dependencies. **Query suite** chọn một tập truy vấn theo mục đích, ví dụ tập security-focused.

| Khái niệm | Mục đích | Rủi ro nếu hiểu sai |
|---|---|---|
| **Query file `.ql`** | Thực hiện một phân tích/detection cụ thể | Một query không bao phủ mọi CWE |
| **Query pack** | Tổ chức/version hóa tập queries và dependencies | Đổi version làm alert thay đổi |
| **Query suite `.qls`** | Chọn bộ queries để chạy | Suite không chứa query cần thiết dù database đủ |
| **Library pack/model** | Cung cấp logic dataflow/framework helpers | Model thiếu custom wrapper gây FP/FN |
| **SARIF rule metadata** | Mô tả query đã phát ra finding | Không phải bằng chứng exploitability |

### Các nhóm truy vấn thực tế

- Raw SQL/dynamic query injection.
- XSS và unsafe DOM/templating data flow.
- Path traversal/file handling.
- SSRF/URL construction.
- Insecure deserialization/XML parsing.
- Credential/secret exposure qua logs.
- Cryptography/API misuse.
- Security configuration patterns theo framework.
- Một số authorization heuristics nếu query/model phù hợp.

**Không khẳng định CodeQL query suite mặc định tự tìm được mọi lỗi BOLA**: phân quyền object/tenant phụ thuộc business invariant mà generic static queries thường khó biết. Cần code review và API/DAST tests theo ma trận quyền.

### Security suite vs extended/custom

Một security-focused default suite có thể cân bằng **tín hiệu và độ nhiễu**; một suite mở rộng có thể cho thêm findings nhưng cũng tăng thời gian/false positives. Bộ query custom dùng để mô hình hóa framework nội bộ nếu nhóm có năng lực duy trì.

Mỗi quyết định nên có:

- Risk categories trong scope.
- Rule/query IDs bắt buộc.
- Dataflow/model assumptions.
- Dự kiến time budget.
- Positive/negative regression fixtures.
- Owner khi nâng pack hoặc thay sanitizer models.

Không đánh giá “query suite tốt” chỉ bằng **số queries càng nhiều càng tốt**.

## 11. Chạy phân tích database bằng `codeql database analyze`

Sau khi database tạo thành công và được kiểm tra phạm vi, thực hiện phân tích với **query suite đã chọn**.

### Ví dụ Java/Kotlin

```bash
# Query suite tham chiếu theo query pack; tên và đường dẫn
# phải được resolve bằng CodeQL version đang cài.
codeql database analyze codeql-db-java \
  'codeql/java-queries:codeql-suites/java-security-extended.qls' \
  --format=sarif-latest \
  --output=restricted-codeql-java.sarif
```

### Ví dụ JavaScript/TypeScript

```bash
codeql database analyze codeql-db-js \
  'codeql/javascript-queries:codeql-suites/javascript-security-extended.qls' \
  --format=sarif-latest \
  --output=restricted-codeql-js.sarif
```

**Lưu ý về phiên bản:** Các package paths/suites ở trên là **ví dụ cú pháp CLI và cách tham chiếu query pack**, không phải cam kết rằng mọi bản cài đặt đều có chính xác cùng tên/path. Trước khi sử dụng, chạy `codeql resolve qlpacks`, xem tài liệu/help của phiên bản CLI/query pack đã pin và chọn **query suite thực sự có sẵn**. Với custom query, dùng đường dẫn/pack đã được team review.

### Ý nghĩa các phần

- `codeql database analyze`: chạy các queries được chọn trên database đã có.
- `codeql-db-java` / `codeql-db-js`: database path, không phải service/database nghiệp vụ.
- `codeql/java-queries:...`: tên pack/path truy vấn hoặc suite có thể resolve.
- `--format=sarif-latest`: xuất SARIF theo định dạng mà CLI cung cấp; với pipeline cần schema ổn định, phải xem version và điều kiện consumer.
- `--output=...`: ghi file kết quả, có thể chứa dữ liệu source nhạy cảm.

### Khi nào dùng CSV?

CodeQL CLI có thể hỗ trợ xuất định dạng khác trong một số mode/phiên bản. **SARIF phù hợp hơn cho code scanning** nhờ chứa rule, vị trí, message và có thể có codeflow. Đầu ra bảng/CSV có thể hữu ích khi nghiên cứu query nhưng không nên dùng file đó để thay thế metadata bảo mật khi triage một đường source-to-sink.

## 12. `database analyze` khác chạy một query đơn lẻ

Trong điều tra một alert, developer có thể chỉ muốn thử một query cụ thể; trong gate, nhóm thường dùng **suite đã phê duyệt**.

### Phân biệt mục đích

| Nhu cầu | Lựa chọn hợp lý | Điều cần nhớ |
|---|---|---|
| Full security scan | `database analyze` + suite/pack đã duyệt | Kiểm tra toàn query suite và coverage |
| Triage một rule | Analyze một query hoặc chọn query phù hợp | Không gọi kết quả targeted là full scan |
| Phát triển custom query | Compile/test/run theo workflow CodeQL QL | Query correctness và negative controls |
| So rule versions | Chạy cùng database snapshot với packs khác | Phân biệt `NEW_BY_RULE` với code change |
| So code versions | Chạy same suite trên databases tương thích | Check build, language, extraction |
| CI policy | Analyze → SARIF → normalize → triage/gate | Scanner exit 0 không tự là policy PASS |

CodeQL CLI có các lệnh riêng phục vụ `query compile`/`query run` và việc xử lý kết quả truy vấn thô (như BQRS) trong quy trình phát triển query. Với người mới, **đừng bắt đầu bằng query authoring** trước khi nắm `database create`, `database analyze` và đọc SARIF.

### Metadata trong `.ql`

Một số query bảo mật có metadata định danh, loại query, độ chính xác hoặc các thông tin giúp consumer phân loại. Các nhãn như `@kind problem` và `@kind path-problem` gợi ý **kiểu kết quả được tạo**, nhưng không bảo đảm mọi finding có đường exploit đầy đủ. **Security severity/precision** của query khác với **mức ưu tiên rủi ro cuối cùng** sau triage.

## 13. SARIF là gì và vì sao cần đọc cấu trúc?

**SARIF** (Static Analysis Results Interchange Format) là định dạng trao đổi kết quả phân tích tĩnh; các công cụ code scanning có thể nhận và biểu diễn findings. CodeQL thường có thể xuất SARIF để hiển thị rule, location và codeflow.

### Cấu trúc khái niệm

```text
SARIF file
  version
  runs[]
    tool
      driver
        name
        rules[]
    artifacts[]                     (tùy output)
    results[]
      ruleId
      level
      message
      locations[]
      codeFlows[]                    (nếu query tạo path)
      relatedLocations[]             (tùy query)
      partialFingerprints            (tùy producer)
      properties                     (tùy query)
```

**Không mặc định mọi SARIF có đủ trường này.** `codeFlows`, `relatedLocations`, `properties` và fingerprints có thể không xuất hiện trong từng result. Consumer cần kiểm tra schema và xử lý trường tùy chọn, không crash hoặc tự gán kết luận khi thiếu.

### Ý nghĩa các trường thường gặp

| Field | Vai trò khi triage | Giới hạn |
|---|---|---|
| `runs[].tool.driver.name` | Scanner/report producer | Không chứng minh query nào đã chạy nếu thiếu manifest |
| `rules[].id` | Rule/query identity | Rule ID có thể thay đổi khi pack nâng phiên bản |
| `rules[].shortDescription` | Diễn giải loại lỗi | Không tự là exploit proof |
| `results[].ruleId` | Liên kết finding với rule | Phải map qua rules metadata |
| `results[].level` | Mức cảnh báo theo công cụ | Không thay risk assessment |
| `results[].message.text` | Vấn đề nghi ngờ | Có thể chứa dữ liệu/source nhạy cảm |
| `results[].locations` | Source file và line/region | Sink/detection location chưa chắc là entry point |
| `results[].codeFlows` | Các bước đường dữ liệu khi có | Cần kiểm tra models, guards, runtime |
| `results[].partialFingerprints` | Hỗ trợ tương quan alerts qua scan | Không ổn định tuyệt đối; đừng chứa secret |
| `artifacts[]` | Metadata về files/locations | Có thể tiết lộ repo structure |

## 14. Ví dụ SARIF tối giản để luyện đọc

Đây là **JSON minh họa**, không phải SARIF được CodeQL chạy thật. Nó mô tả một query phát hiện việc tạo SQL string từ dữ liệu không tin cậy.

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [
            {
              "id": "java/example-sql-injection",
              "shortDescription": {
                "text": "Possible SQL injection"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "java/example-sql-injection",
          "level": "error",
          "message": {
            "text": "Untrusted input reaches dynamic SQL construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "services/orders/src/main/java/OrderSearch.java"
                },
                "region": {
                  "startLine": 25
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

**Lưu ý:** Rule ID là hư cấu, line number và code path cũng là dữ liệu giả. SARIF thật có thể thêm nhiều trường khác, bao gồm đường codeflow và metadata từ query pack. Không sửa/dùng `$schema` của ví dụ làm cơ sở xác nhận compatibility cho công cụ đang triển khai; consumer phải validate theo SARIF specification và output thực.

### Quy trình đọc một result

1. Xác định `run`, công cụ và snapshot trong manifest.
2. Lấy `ruleId` và tra metadata rule/query tương ứng.
3. Đọc message, severity/precision nhưng chưa kết luận exploitability.
4. Xem `locations` là điểm nào trong source.
5. Nếu có `codeFlows`, lần theo từng bước source → transformations → sink.
6. Truy ra validation, sanitization, authorization hoặc trusted constants ở các bước.
7. Kiểm tra build/extraction có phản ánh code được chạy không.
8. Tìm false positive assumptions, điều kiện để tái hiện an toàn.
9. Gắn owner, artifact ref, confidence và trạng thái triage.
10. Sau fix, chạy lại phân tích đúng profile và regression test.

## 15. Đọc codeflow thay vì chỉ xem dòng bị gạch chân

Một **path-problem** có thể giúp reviewer thấy các bước truyền dữ liệu. Ví dụ:

```text
SOURCE:
  OrderController.search(@RequestParam String q)
      q được điều khiển từ HTTP query

PROPAGATION:
  OrderController.search(q)
      → OrderSearchService.find(q)
      → LegacyQueryHelper.createQuery(q)

SINK:
  JdbcTemplate.queryForList(dynamicSql)
      dynamicSql chứa query string ghép trực tiếp q

POTENTIAL CONTROL:
  Is there type/schema validation?
  Are SQL values passed via placeholders?
  Is helper trusted only by assumption?
  Is route reachable with current security config?
```

Đây là **đường đi khái niệm**, chưa phải log CodeQL thực. Khi query hiển thị codeflow, cần kiểm tra:

- **Source:** input có đến từ caller/HTTP/request/queue hoặc dữ liệu lưu trước đó không?
- **Propagation:** qua string builder, function, field, collection, deserializer, wrapper?
- **Barrier/sanitizer:** control có **đúng loại lỗi** không? HTML encoding không phải SQL sanitization.
- **Sink:** API thực sự có diễn giải string thành code/query/HTML/path không?
- **Context:** parameter binding, template autoescaping hoặc framework behavior có ngăn lỗ hổng?
- **Reachability:** route, role, feature flag và deploy path có thực hoạt động?
- **Confidence:** CodeQL model có thật sự hiểu custom wrapper hay suy theo approximation?

### Một nhận định dễ sai

“CodeQL có codeflow từ `q` đến `jdbc.queryForList` nên chắc chắn khai thác được SQLi.” Không nhất thiết. Có thể query trong path đã parameterized, input chỉ dùng trong một argument dữ liệu, hoặc detector chưa model một safe wrapper. Phải đọc **đúng API overload và cách SQL được xây dựng**, không chỉ tên method.

## 16. Thực hành Java/Spring: tìm raw SQL và so với parameter binding

Giả sử trong repo **lab cô lập**, một API tìm kiếm đơn hàng nhận `q` từ query parameter. Ta tạo hai triển khai cùng nghiệp vụ: một phiên bản cố ý xây dựng câu SQL bằng cách nối string và một phiên bản dùng prepared statement.

### 16.1. Phiên bản không an toàn — chỉ dùng làm fixture SAST

```java
// LAB ONLY - không triển khai endpoint này ra môi trường có dữ liệu thật.
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import java.util.List;
import java.util.Map;

@RestController
class UnsafeOrderSearchController {
    private final JdbcTemplate jdbc;

    UnsafeOrderSearchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/lab/unsafe-orders")
    List<Map<String, Object>> search(@RequestParam String q) {
        String sql = "SELECT id, name FROM orders WHERE name = '" + q + "'";
        return jdbc.queryForList(sql);
    }
}
```

**Security invariant:** input HTTP là dữ liệu, không được tạo cú pháp SQL. Ở trên, `q` tham gia trực tiếp vào SQL statement; nếu query được thực thi với ngữ nghĩa SQL tùy biến, đó là điểm cần sửa gốc.

### 16.2. Phiên bản an toàn — giá trị được bind

```java
// Trong app thật còn cần authorization, pagination và giới hạn input.
@RestController
class SafeOrderSearchController {
    private final JdbcTemplate jdbc;

    SafeOrderSearchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/lab/safe-orders")
    List<Map<String, Object>> search(@RequestParam String q) {
        return jdbc.queryForList(
            "SELECT id, name FROM orders WHERE name = ?",
            q
        );
    }
}
```

**Tại sao khác nhau?** Giá trị `q` trở thành tham số dữ liệu của prepared query thay vì một phần của câu lệnh SQL. Điều này xử lý root cause SQL injection cho parameter **value** ở ví dụ. Trường hợp tên cột/sort direction động vẫn cần allowlist identifier từ các hằng do server kiểm soát; placeholder không thể bind tùy ý SQL identifier.

### 16.3. Khi source và sink ở nhiều file

```java
// Controller: source từ HTTP
@GetMapping("/lab/search")
List<Map<String, Object>> search(@RequestParam String q) {
    return service.search(q);
}

// Service: truyền tiếp qua helper nội bộ
List<Map<String, Object>> search(String queryText) {
    return legacyHelper.searchByName(queryText);
}

// LegacyHelper: sink ở file/library khác
List<Map<String, Object>> searchByName(String input) {
    return jdbc.queryForList(
        "SELECT id FROM orders WHERE name = '" + input + "'"
    );
}
```

Đây là **trích đoạn logic**, không phải một Java file hoàn chỉnh: class fields, constructors, imports và tên class do lab cung cấp. Mục đích là kiểm thử **khả năng model dataflow liên hàm và liên module**.

### 16.4. Kỳ vọng khi phân tích

| Case | Dữ liệu kỳ vọng | Cách diễn giải |
|---|---|---|
| `UNSAFE_DIRECT` | Có khả năng query báo raw SQL sink với HTTP source | Triage true/false positive theo codeflow |
| `SAFE_BOUND` | Không xác nhận SQLi vì `q` được bind | Nếu scanner báo, kiểm tra model/overload |
| `UNSAFE_CROSS_FUNCTION` | Query có model phù hợp tìm path qua helper | Nếu không báo, xem coverage/model/query |
| `NON_REACHABLE_LAB` | Source chỉ trong fixture, không deploy | Không tự gọi exploitable production bug |
| `BUILD_FAILURE` | Không trích xuất được helper | `SCAN_INCOMPLETE`, không là true negative |

**Không dùng CodeQL để chứng minh một payload thật đã chạy trên database.** SAST đưa bằng chứng về code path; xác minh runtime nếu cần phải ở staging được cấp phép với dữ liệu giả, không gây hại hệ thống thật.

## 17. Kiểm thử trước/sau sửa và negative controls

Một phép đo CodeQL tốt cần ít nhất ba thành phần:

- **Positive control:** có một đường lỗi được tạo có chủ đích, query phải phát hiện hoặc nhóm phải ghi rõ limitation.
- **Negative control:** cùng loại input đến API an toàn (bind parameter), query không được tự coi là injection chỉ vì dữ liệu chưa trusted.
- **Failure control:** build/extraction thiếu module hoặc query không chạy; pipeline phải phát hiện thiếu coverage.

### Ma trận test

| Test | Fixture | Expected quan sát | Trạng thái khi sai |
|---|---|---|---|
| `QL-01` | Controller nối `q` vào SQL string | Raw SQL path được phát hiện nếu query/model hỗ trợ | Điều tra rule/scope/model |
| `QL-02` | JdbcTemplate bind `?` với `q` | Không confirmed SQLi | Triage false positive |
| `QL-03` | Source → service → helper → SQL | Dataflow đi qua wrapper nếu được model | Coverage gap hoặc false negative |
| `QL-04` | File helper nằm ngoài extracted modules | Gate phát hiện thiếu module | `SCAN_INCOMPLETE` |
| `QL-05` | Query suite không chứa SQLi detector | Report metadata phản ánh thiếu detector | `RULE_COVERAGE_GAP` |
| `QL-06` | Scanner SARIF không parse được | Reporter/gate fail closed | `REPORT_UNVERIFIED` |
| `QL-07` | Bản sửa đổi concat thành bind parameter | SAST path không còn và regression test PASS | Chỉ khi kiểm chứng đúng artifact |
| `QL-08` | Tắt query SQLi rồi scan lại | Gate nhận query profile thay đổi | Không tự đánh dấu FIXED |

### Không “sửa” lỗi bằng cách cấm mọi dấu nháy

Nếu nghiệp vụ cho phép tên sản phẩm có dấu nháy, xóa ký tự khỏi input sẽ làm hỏng dữ liệu mà không thay tính chất raw SQL construction. Cần dùng prepared statement, test dữ liệu hợp lệ và giới hạn type/length theo hợp đồng.

### Regression theo từng tầng

1. Unit test query builder/repository với input văn bản giả chứa ký tự đặc biệt hợp lệ.
2. Integration test xác nhận tham số không thay SQL structure và kết quả đúng fixture.
3. SAST CodeQL/Semgrep chạy trên commit sau fix, xác nhận rule/profile/coverage.
4. Nếu endpoint chạy trong staging, API tests xác nhận chức năng ALLOW và trạng thái lỗi; DAST chỉ khi được phép và không gây side effect.
5. Ghi artifact digest, expected/actual và owner trước khi chuyển finding sang `FIXED_VERIFIED`.

## 18. Đọc findings CodeQL theo quy trình triage nhất quán

Một alert tốt nên được chuyển từ **định danh của scanner** thành **vấn đề bảo mật có thể xử lý**, không chỉ copy message vào issue.

### Mẫu phiếu triage

```yaml
finding_id: "SEC-ORDER-017"
tool: CodeQL
rule_id: "java/example-sql-injection"
report_type: SARIF
service: orders-api
source_commit: "approved-source-sha"
database_ref: "restricted-codeql-db-ref"
query_pack_ref: "approved-security-suite-ref"
environment: "source-analysis"
source: "HTTP_QUERY_PARAMETER"
sink: "RAW_SQL_EXECUTION"
path_summary: "controller -> service -> repository"
risk: "NEEDS_CONTEXT"
confidence: "NEEDS_VERIFICATION"
state: "NEEDS_VERIFICATION"
owner: "orders-team"
restricted_evidence_ref: "EV-RESTRICTED-017"
```

**Đây là finding giả định**, không phải kết quả quét thực tế; rule ID cũng chỉ mang tính minh họa. Không điền source/sink/risk/confidence như một sự thật nếu SARIF không cung cấp hoặc reviewer chưa xác minh được.

### Cách xác minh theo sáu câu hỏi

1. **Tool và suite đã chạy thật không?** Database source/build/queries có đúng?
2. **Source có untrusted không?** Request parameter, body, headers, serialized event hay trusted constant?
3. **Sink diễn giải dữ liệu thế nào?** SQL string, HTML parser, process builder, file path hay URL fetch?
4. **Có control đúng ngữ cảnh không?** Prepared statement, strict allowlist, context encoding, trusted sanitizer hoặc authorization guard?
5. **Code path reachable không?** Route, permission, feature flag, runtime config và affected artifact?
6. **Có test chứng minh violation/fix không?** Fixture synthetic và phép đo expected/actual, không chỉ alert biến mất?

### Các trạng thái nên dùng

| Trạng thái | Ý nghĩa | Điều kiện |
|---|---|---|
| `DETECTED` | Query phát ra result | Chưa triage |
| `NEEDS_VERIFICATION` | Thiếu evidence/context | Có owner và câu hỏi cần làm rõ |
| `CONFIRMED` | Có bằng chứng về vi phạm invariant | Có root cause và impact rõ |
| `FALSE_POSITIVE` | Alert không chỉ ra lỗ hổng trong context đã xét | Có lý do và bằng chứng |
| `MITIGATED` | Rủi ro giảm do kiểm soát bù | Chưa mặc nhiên root cause fixed |
| `FIX_CANDIDATE` | Patch đã chuẩn bị/deploy | Cần regression |
| `FIXED_VERIFIED` | Fix và kiểm tra đúng artifact/scope đạt | Có evidence test |
| `ACCEPTED_RISK` | Rủi ro được chấp thuận có hạn | Phải có phê duyệt, scope, expiry |
| `REOPENED` | Lỗi tái xuất hiện | Triage như regression |
| `SCAN_INCOMPLETE` | Không có phép đo đủ phạm vi | Không được coi “0 findings” |

**False positive khác accepted risk.** Một false positive được chứng minh không phải lỗ hổng trong ngữ cảnh hiện tại; accepted risk thừa nhận rủi ro còn tồn tại nhưng tổ chức tạm thời chịu theo quy trình.

## 19. Những nguồn false positive thường gặp trong phân tích CodeQL

### 19.1. Query có source nhưng sink thực được parameterized

CodeQL có thể báo một đường dataflow liên quan SQL trong khi ứng dụng thực sự tách input khỏi SQL syntax qua overload/abstraction đã được kiểm chứng. Cần kiểm tra **các tham số truyền cho API**, không chỉ tên method.

### 19.2. Sanitizer đúng loại lỗi nhưng chưa được model

Ứng dụng có helper chỉ nhận URL same-origin hoặc escape HTML theo đúng context. Nếu query/model không hiểu helper, tool có thể cảnh báo dù nguồn không đến sink dưới dạng nguy hiểm. Cần đọc code và tests của helper trước khi suppression.

### 19.3. Trusted constants và fixture

Một sink như `innerHTML`/raw SQL builder dùng constant hoàn toàn do server định nghĩa có thể là pattern đáng review nhưng không có attacker-controlled source. Nếu runtime không có đường nào dùng input user, severity thực khác cảnh báo gốc.

### 19.4. Nhánh không reachable trong artifact hiện tại

Code được compile ở profile khác, feature flag tắt hoặc route chưa exposed. Không coi nó là an toàn vĩnh viễn; ghi điều kiện và trigger đánh giá lại khi config/route thay đổi.

### 19.5. Mô hình framework hoặc library chưa chính xác

Có thể query nhìn dataflow quá rộng hoặc quá hẹp do custom dependency injection, ORM wrappers, reactive flows hay generated code. Phải ghi rõ **giới hạn của model** trong triage.

### Quy tắc xử lý false positive

- Không gắn `FALSE_POSITIVE` chỉ vì developer nói “không khai thác được”.
- Ghi source/sink, biến đổi, điều kiện reachable và control hiệu quả.
- Có code review và khi cần có unit/integration/browser test.
- Suppress theo finding/rule/path hẹp, có lý do và hạn review.
- Khi framework/query version hoặc config đổi, đánh giá lại.
- Không tắt cả nhóm CWE để làm dashboard sạch.

## 20. Những nguyên nhân false negative thường gặp

Một query không có finding vẫn có thể bỏ lỡ lỗi thật vì:

- **Build/extraction thiếu source:** Java/Kotlin submodule hoặc generated code không nằm trong database.
- **Sai language hoặc query suite:** JS/TS database nhưng không có query DOM nguy hiểm.
- **Không hiểu wrapper:** custom `RawQueryExecutor` che SQL sink thật.
- **Khác data source:** input từ queue, file, persisted record hoặc webhook nhưng query chỉ model HTTP.
- **Khác sanitizer behavior:** model coi helper là safe trong khi implementation có nhánh bypass.
- **Control-flow complexity:** reflection, dynamic invocation, runtime configuration, plugin architecture.
- **Generated source omitted:** code bảo mật chỉ xuất hiện sau build.
- **Framework/version drift:** query pack chưa biết một API/library mới.
- **Only PR file scope:** source/sink nằm ngoài changed files.
- **Timeout hoặc query failure:** job có output nhưng thiếu một phần queries.
- **Tool intentionally limits analysis:** một loại lỗi nằm ngoài semantics của suite.

### Từ sự cố runtime quay về nâng detector

Khi một API test hoặc ZAP phát hiện lỗi nhưng CodeQL im lặng:

1. Xác nhận finding bằng test có đối chứng trong môi trường hợp lệ.
2. Tìm source, sink, route và artifact tương ứng.
3. Xác nhận code có nằm trong database và query suite đã chạy.
4. Nếu không có source, sửa extraction/coverage.
5. Nếu thiếu query/model, tạo custom model/rule hoặc bổ sung Semgrep/integration test.
6. Thêm positive/negative fixtures để bảo vệ thay đổi detector.
7. Ghi **known limitation** nếu chưa thể model an toàn.
8. Không dùng việc CodeQL im lặng để bác bỏ bằng chứng runtime đã được xác minh.

**Không có scanner nào chứng minh ứng dụng không có mọi loại lỗ hổng.** SAST và DAST kiểm tra các lớp khác nhau, và code review vẫn quan trọng cho logic phân quyền hoặc điều kiện nghiệp vụ đặc thù.

## 21. Khi nào cần viết query/custom model và không nên vội làm?

Một hệ thống có framework tự phát triển hoặc nhiều wrapper có thể cần truy vấn tùy biến. Tuy nhiên **query authorship** là một công việc kỹ thuật riêng, có lifecycle như code production.

### Dấu hiệu nên xem xét custom CodeQL modeling

- HTTP source đi qua một annotation/framework adapter riêng.
- ORM/query builder nội bộ dựng SQL string nhưng default query chưa biết sink.
- Authorization guard chứa nhiều overload, không được model như mong muốn.
- Dữ liệu đi từ queue/webhook source mà suite không nhận.
- Nội dung HTML được sanitize theo một policy custom, cần giảm FP đúng ngữ cảnh.
- Một lớp shared library có usage patterns sai tái diễn.
- Incident đã được xác minh cho thấy query mặc định bỏ lỡ một source-sink path.

### Quy trình thay đổi detector

```mermaid
flowchart TD
    A["Runtime incident / code review gap"] --> B["Reproduce synthetic source-sink"]
    B --> C["Confirm database/extraction coverage"]
    C --> D["Choose query/model strategy"]
    D --> E["Write/test positive and negative fixtures"]
    E --> F["Run on approved snapshot"]
    F --> G{"FP/FN + performance đạt?"}
    G -->|Không| D
    G -->|Có| H["Review, version and add to query pack"]
    H --> I["Baseline migration + CI monitoring"]
```

### Phân biệt logic truy vấn và mô hình framework

- **Query:** tìm vấn đề có cấu trúc/dataflow theo biểu thức, rule logic.
- **Source/sink/sanitizer model:** giải thích các API/framework cụ thể ảnh hưởng luồng dữ liệu.
- **Query pack:** version hóa và phân phối logic đó.
- **Suite:** chọn những query được chạy trong một profile.

Khi sửa model, số alert có thể tăng/giảm mà code không đổi. Báo `NEW_BY_DETECTOR` hoặc `QUERY_MODEL_CHANGE` khi phù hợp, không tự quy lỗi cho PR gần nhất.

### Không nên bắt đầu bằng tùy biến khi…

- Build chưa extract đủ Java/Kotlin source.
- Query pack chưa tải/chọn đúng.
- Tool version không khớp với language syntax.
- Workspace/monorepo source roots sai.
- Report consumer làm mất codeFlows/results.
- Scanner không có quyền/điều kiện phân tích module.

**Sửa nền tảng trước khi viết query mới** giúp tránh đầu tư vào một detector không bao giờ được chạy trên target cần thiết.

## 22. Đọc SARIF bằng báo cáo dẫn xuất an toàn

Trong CI, không phải mọi người xem dashboard đều cần raw SARIF chứa source paths, code snippets hoặc dataflow. Một bản **sanitized summary** có thể giữ số lượng theo query ID và severity mà không sao chép evidence.

### Nguyên tắc allowlist

**Cho phép xuất:** schema version nội bộ, tool name, query ID đã kiểm tra định dạng, level trong tập được duyệt, số lượng findings, service ID/commit digest được cấp từ CI đáng tin.

**Không mặc định xuất:** `message.text`, `locations`, `codeFlows`, `artifacts`, raw `properties`, JSON unknown fields, HTTP traces, strings có credential, source snippets.

### Mã Python minh họa — chỉ tổng hợp thống kê

```python
# summarize_codeql_sarif.py
# Chỉ đọc SARIF từ job được cấp quyền; không in raw findings.
# Trong CI thật: validate schema, giới hạn file size, dùng restricted storage.

import json
import re
import sys
from collections import Counter
from pathlib import Path

RULE_ID = re.compile(r"[A-Za-z0-9._:/-]{1,180}")
LEVELS = {"error", "warning", "note", "none"}

def summarize(data):
    if not isinstance(data, dict) or data.get("version") != "2.1.0":
        raise ValueError("Unsupported SARIF version")

    runs = data.get("runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("Missing SARIF runs")

    counts = Counter()

    for run in runs:
        if not isinstance(run, dict):
            raise ValueError("Invalid SARIF run")

        tool = run.get("tool")
        driver = tool.get("driver") if isinstance(tool, dict) else None
        if not isinstance(driver, dict):
            raise ValueError("Missing tool driver")
        if driver.get("name") != "CodeQL":
            raise ValueError("Unexpected SARIF producer")

        results = run.get("results")
        if not isinstance(results, list):
            raise ValueError("Missing results array")

        for result in results:
            if not isinstance(result, dict):
                raise ValueError("Invalid result")
            rule_id = result.get("ruleId")
            level = result.get("level", "warning")

            if (
                not isinstance(rule_id, str)
                or not RULE_ID.fullmatch(rule_id)
                or level not in LEVELS
            ):
                raise ValueError("Unsafe or unknown summary field")

            counts[(rule_id, level)] += 1

    return {
        "schema_version": "sanitized-codeql-counts-v1",
        "source_type": "CodeQL-SARIF",
        "groups": [
            {"rule_id": rule, "level": level, "count": count}
            for (rule, level), count in sorted(counts.items())
        ],
    }

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: summarize_codeql_sarif.py INPUT.sarif")
    raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    output = summarize(raw)
    print(json.dumps(output, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
```

### Ví dụ output

```json
{
  "schema_version": "sanitized-codeql-counts-v1",
  "source_type": "CodeQL-SARIF",
  "groups": [
    {
      "rule_id": "java/example-sql-injection",
      "level": "error",
      "count": 1
    }
  ]
}
```

**Giới hạn bắt buộc hiểu:**

- Đoạn code chỉ là **minh họa offline**, chưa phải parser SARIF production. Nó giả định `ruleId` và `level` nằm trong một dạng có thể allowlist; nhiều output hợp lệ có metadata khác và cần schema adapter đúng phiên bản.
- `level` vắng mặt được gán `warning` **cho mục đích tổng hợp ví dụ**; không dùng mặc định này để tính risk severity chính thức.
- Một summary theo count **không có scan health/coverage**. Nếu CodeQL extract thiếu module hoặc không chạy query, count 0 vẫn vô nghĩa.
- Query IDs/locations có thể chứa chi tiết nội bộ; chỉ xuất ID trong tập được phép hoặc đổi sang category do team duyệt khi chia sẻ bên ngoài.
- Không đưa raw SARIF vào tool logging khi lỗi parse. Nếu parse lỗi, block publish và giữ restricted artifact để điều tra.
- Không dựa vào thống kê counts để đánh dấu confirmed/false positive/fixed; cần canonical findings và triage riêng.

## 23. Chuẩn hóa findings từ SARIF cho hệ thống quản trị

Một báo cáo có thể có nhiều `runs`/`results`. Hai scanner/query khác nhau có thể phát hiện **cùng root cause**, hoặc một query tạo nhiều alerts trên nhiều source paths.

### Trường nên có trong canonical finding

| Trường | Mục đích |
|---|---|
| `canonical_finding_id` | Theo dõi không phụ thuộc line number |
| `tool/query_id` | Truy nguồn rule và query version |
| `cwe/category` | Nhóm nguyên nhân |
| `service/module` | Owner và nơi sửa |
| `source/sink class` | Mô hình root cause |
| `artifact_ref` | Commit/deploy digest đã kiểm |
| `codeflow_ref` | Chỉ tham chiếu restricted evidence |
| `first_seen/last_verified` | Theo dõi độ tuổi và tiến độ |
| `triage_state` | Confirmed/FP/needs verification |
| `risk/confidence` | Ưu tiên theo thực tế |
| `owner/target_date` | Remediation và SLA |
| `waiver_ref` | Ngoại lệ có hạn nếu có |
| `regression_tests` | Điều kiện đóng fixed |

### Dedupe đúng bản chất

- Một SQLi từ cùng helper có thể được Semgrep và CodeQL báo → **một root cause**, nhiều tool evidence.
- Một helper unsafe được gọi bởi ba API với ba mức phơi nhiễm khác nhau → cùng root cause nhưng **phải giữ các entry paths/roles** để triage tác động.
- Một CodeQL rule đổi ID → alert có thể bị nhận nhầm là mới; cần migration map khi đã được review.
- Dòng code di chuyển → fingerprint chỉ theo line number tạo duplicate.
- Raw URL/sessions/PII không được dùng trực tiếp làm canonical ID.

**Số SARIF results không phải số lỗ hổng độc lập và cũng không phải backlog remediation tasks.** Phải có bước chuẩn hóa và người chịu trách nhiệm.

## 24. CodeQL trong CI/CD: phân tách build, analyze và policy gate

Một quy trình CI đúng cần **thất bại rõ ràng** khi build/extraction hoặc report parse lỗi; không nên chỉ chạy CodeQL rồi upload SARIF và dựa hoàn toàn vào màu status của một job.

### Mô hình pipeline

```mermaid
flowchart LR
    A["Protected commit / PR head"] --> B["Checkout + tool/version checks"]
    B --> C["CodeQL database create + build/extract"]
    C --> D{"Database/extraction health"}
    D -->|Fail| X["SCAN_FAILED / INCOMPLETE"]
    D -->|Pass| E["Approved query suites analyze"]
    E --> F["SARIF schema + query health"]
    F --> G["Sanitize + normalize + baseline"]
    G --> H{"Policy & publication gate"}
    H -->|PASS| I["Protected status check"]
    H -->|BLOCK| J["Fix, verify, rerun"]
    H -->|REVIEW| K["Authorized reviewer"]
```

### Skeleton GitHub Actions

```yaml
# MINH HỌA CẤU TRÚC, KHÔNG COPY-PASTE THÀNH QUALITY GATE THẬT.
name: codeql-database-review

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  analyze-java:
    runs-on: ubuntu-latest
    timeout-minutes: 90
    steps:
      - name: Checkout trusted source snapshot
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Verify approved CodeQL installation
        run: |
          # Runner phải được chuẩn bị với CLI + query pack approved.
          # Bước này sẽ fail nếu codeql không có trên PATH.
          codeql version

      - name: Create Java/Kotlin CodeQL database
        run: |
          codeql database create codeql-db-java \
            --language=java-kotlin \
            --source-root=. \
            --command="./gradlew clean classes"

      - name: Analyze with reviewed security suite
        run: |
          mkdir -p restricted-results
          codeql database analyze codeql-db-java \
            'codeql/java-queries:codeql-suites/java-security-extended.qls' \
            --format=sarif-latest \
            --output=restricted-results/codeql-java.sarif

      - name: Verify a report exists
        run: |
          test -s restricted-results/codeql-java.sarif

      - name: Placeholder for coverage, triage and publication gates
        run: |
          # TODO: thực hiện schema validation, extraction health,
          # query inventory, source-module coverage và policy evaluation.
          # Đây KHÔNG phải bước gate security hoàn chỉnh.
          echo "Full security gate requires implementation"
```

### Những điều workflow chưa làm

- **Chưa cài CodeQL CLI** hoặc pin immutable CLI/query pack; `codeql version` sẽ fail nếu runner chưa được chuẩn bị. Đây là hành vi trung thực hơn một `echo` giả vờ đã scan.
- `actions/checkout@v4` chưa pin immutable commit SHA theo supply-chain policy.
- Chưa có môi trường JDK/Gradle setup phù hợp, private dependency handling và cache policy.
- Chưa chạy JavaScript/TypeScript database, shared modules hay các query suites ngoài ví dụ.
- Chưa xác nhận source extraction, compiler diagnostics, query count và SARIF schema.
- Chưa normalize finding theo baseline, confidence, exceptions và risk policy.
- Chưa có **publication gate** cho raw SARIF/code snippets.
- Chưa được gắn làm required status check của protected branch.
- Không chứa DAST ZAP hoặc API/authorization regression tests.

**Không coi việc step `test -s restricted-results/codeql-java.sarif` đạt là bằng chứng toàn bộ source đã được phân tích.** Nó chỉ kiểm tra file tồn tại và có bytes.

### Quy tắc khi chạy trên PR không tin cậy

Build script của PR có thể thực thi mã. Không đưa credential mạnh, signing keys hoặc token production vào môi trường build/extraction của untrusted code. Tách quyền của scan job và quyền upload/publish; dùng nguyên tắc tối thiểu quyền và review event triggers/permissions của nền tảng CI.

## 25. Scan integrity và quality gate phải nằm trước việc đếm cảnh báo

### Hai tầng gate

**Tầng 1 — Bắt buộc: chất lượng phép kiểm**

- Expected languages/modules đã được extract.
- Build/extractor và query suite chạy đầy đủ, không có critical errors bị bỏ qua.
- Database có source snapshot đúng và không bị stale.
- SARIF parse được, rule/query metadata đúng phiên bản dự kiến.
- Diagnostic/rules/exclusions không tạo vùng mù bất ngờ.
- Report đã được sanitize và chỉ chia sẻ trong quyền cho phép.

**Tầng 2 — Chính sách bảo mật**

- Có finding mới confirmed HIGH/CRITICAL trái policy?
- Có regression của finding đã fixed?
- Có existing confirmed critical quá SLA, ảnh hưởng release?
- Có finding needs verification quá thời hạn triage?
- Có false-positive suppression hoặc risk waiver đã hết hạn?
- Có các code paths nhạy cảm cần DAST/API validation bổ sung?

### Ví dụ quyết định

| Tình huống | Kết luận | Hành động |
|---|---|---|
| CodeQL database create fail | `SCAN_FAILED` | Sửa build/extraction |
| Tool exit 0 nhưng thiếu `shared/security` | `SCAN_INCOMPLETE` | Mở scope/kiểm tra module |
| Java/Kotlin đã scan nhưng frontend TS chưa | `COVERAGE_GAP` | Tạo JS/TS database nếu required |
| Query suite không resolve | `SCAN_FAILED` | Pin/cài query pack đúng |
| SARIF không parse được | `REPORT_UNVERIFIED` | Không publish, điều tra restricted |
| SQLi mới confirmed, risk HIGH | `BLOCK` | Sửa parameter binding, test lại |
| Cảnh báo ở trusted constant, có bằng chứng FP | `FP_WITH_REVIEW` | Suppression hẹp có hạn |
| Finding cũ biến mất vì bỏ module | `NOT_REOBSERVED` | Không đóng FIXED |
| Waiver đã hết hạn | `REVIEW/BLOCK` theo policy | Không auto-renew |
| ZAP chỉ thấy trang login | `DAST_INCOMPLETE` | Sửa test identity và journey |
| Scope/rules/health đạt, không vi phạm gate | `PASS_WITHIN_SCOPE` | Tiếp tục theo quy trình |

Không phải mọi “0 finding” đều được coi là thành công; trước tiên phải chứng minh **đã thực hiện đủ phép kiểm có ý nghĩa**.

## 26. So sánh CodeQL với Semgrep và OWASP ZAP

| Góc nhìn | CodeQL | Semgrep | OWASP ZAP |
|---|---|---|---|
| Phương pháp | SAST trên database/mô hình mã nguồn | SAST rule pattern/taint tùy engine/config | DAST trên HTTP/browser/API runtime |
| Đầu vào | Checkout, build/extraction, queries | Source files, rules, target selection | Target staging, API/UI flows, auth |
| Điểm mạnh cần kiểm thử | Query/dataflow xuyên chức năng, code queries | Rule tùy biến và feedback nhanh theo profile | HTTP response, session, headers, DOM/behavior |
| Rủi ro coverage | Thiếu module/extraction/model/query | Exclude/rule mismatch/parser/taint limits | Chưa tới route, role/state, 401/404 |
| Evidence | SARIF/codeflow, source locations | JSON/SARIF, pattern/taint messages | HTTP requests/responses, browser/state |
| Độ tin cậy | Phụ thuộc query/model + triage | Phụ thuộc rule + triage | Phụ thuộc test setup/runtime + triage |
| Vai trò CI | PR/full SAST tùy budget | Fast/full SAST tùy profile | Smoke/passive và scheduled scoped DAST |

### Một phương án phối hợp thực tế

1. **PR:** Semgrep high-signal + CodeQL analysis (khi CI budget/build cho phép) + unit/security contract tests.
2. **Sau merge:** full CodeQL database/analyze trên commit đã duyệt; Semgrep full/rule pack cập nhật.
3. **Staging:** ZAP passive/guided scan có auth đúng; chạy API/Playwright tests cho BOLA/XSS theo fixture.
4. **Triaging:** so source/sink, query/rule, route runtime và business invariant.
5. **Quality gate:** ưu tiên finding mới đã xác minh, giữ backlog tồn đọng có owner/SLA, không che scan failures.
6. **Regression:** fix source + test behavior, chạy lại cùng phạm vi trên artifact mới.

**Không có công cụ nào thay thế toàn bộ các công cụ khác.** CodeQL có thể không phát hiện một policy tenant đặc thù; ZAP có thể không tới endpoint; Semgrep có thể match một pattern nhưng không có codeflow đủ để xác minh. Kết hợp được đánh giá theo **coverage bổ sung**, không theo số lượng tool.

## 27. Xử lý sự cố khi CLI hoặc báo cáo hoạt động bất thường

| Triệu chứng | Nguyên nhân khả dĩ | Hướng điều tra |
|---|---|---|
| `codeql` không nhận lệnh | CLI chưa có trên PATH, binary/version sai | `codeql version`, setup đã duyệt |
| Database create không thành | Source root sai, build error, thiếu dependency | Xem command build và diagnostics restricted |
| Java DB thiếu shared module | Build chỉ compile service riêng | Inventory/compilation tasks và extraction |
| Kotlin file không có trong model | Build mode/language/compiler support không phù hợp | Kiểm tra `java-kotlin` và compile stages |
| TSX không xuất hiện | JS source root/ignore hoặc language config sai | Xem source snapshot và extraction diagnostics |
| Query pack không resolve | Chưa cài pack, path/version sai | `resolve qlpacks`, suite refs |
| Analyze quá chậm/OOM | Query profile, CPU/RAM, database size | Theo dõi limits, shards và query diagnostics |
| SARIF `results: []` nhưng code có lỗi fixture | Thiếu source/query, model gap hoặc fixture không phù hợp | Kiểm tra source + positive control |
| Nhiều alert mới sau update | Query pack/model hoặc source scope đổi | So provenance, `NEW_BY_RULE` |
| Một alert biến mất khi file di chuyển | Exclude/build/query model changed | Không tự gắn `FIXED_VERIFIED` |
| Alert không có codeflow | Query thuộc loại problem, schema không có path | Xem query kind và code manually |
| Report có raw API key | Source literal trong snippets/message | Block publish, đánh giá rotation theo policy |
| SARIF parse lỗi sau nâng CLI | Format/schema consumer không tương thích | Pin version, schema validation |
| GitHub code scanning thiếu kết quả | Quyền/upload/analysis job hoặc baseline khác | Kiểm tra publish boundary, không coi scan zero |
| ZAP không tái hiện SQLi | Auth/state/scope, SQLi không reachable hoặc FP | Baseline ALLOW, confirm source/sink safely |

### Khi job bị lỗi giữa chừng

- Không dùng partial SARIF để gắn kết luận full scan PASS.
- Giữ diagnostics ở restricted store có hạn theo policy.
- Báo owner, tool version, commit, module/query thất bại và cách tái hiện.
- Không in toàn bộ `env` hoặc raw token khi debug.
- Sửa nguyên nhân rồi chạy lại trên snapshot phù hợp.
- Cập nhật lần full scan thành công gần nhất **chỉ sau khi integrity pass**.

## 28. Quy trình thực hành tổng hợp trên repo Spring + React giả

**Bối cảnh:** Dịch vụ `orders-api` sử dụng Spring Boot/Gradle, shared Java library và SPA TypeScript/React. Nhóm muốn tìm raw SQL, điểm DOM injection và xác minh một đường phân quyền bằng API test. Tất cả chạy trong lab đã được cấp phép, không dùng dữ liệu người dùng thật.

### Nhiệm vụ 1 — Khai báo phạm vi

```yaml
service: orders-api
source_ref: approved-lab-commit
languages:
  - java-kotlin
  - javascript-typescript
required_modules:
  - services/orders
  - shared/security
  - web/src
queries:
  java: approved-java-security-suite
  javascript: approved-javascript-security-suite
report_store: restricted
environment: synthetic-staging
```

**Expected:** biết rõ tối thiểu hai phạm vi ngôn ngữ và không quên shared security module.

### Nhiệm vụ 2 — Tạo database

- Xác nhận CodeQL CLI và query pack versions.
- Dùng `database create` tạo Java/Kotlin database với build command phù hợp.
- Tạo JS/TS database với source root đúng.
- Ghi build/extraction health, modules trích xuất và diagnostic warnings.
- Không tự gọi DB create PASS là full analysis đạt nếu thiếu modules.

### Nhiệm vụ 3 — Chạy query suite

- Dùng `database analyze` với suite Java và JS/TS đã resolve.
- Ghi output SARIF vào vùng restricted.
- Xác minh output parse được và query/rule IDs hợp lệ.
- Không upload nguyên SARIF vào PR/public artifact.

### Nhiệm vụ 4 — Đọc ít nhất ba loại kết quả

1. `UNSAFE_DIRECT`: kiểm tra HTTP source → raw SQL sink.
2. `SAFE_BOUND`: xác minh prepared statement được hiểu đúng.
3. `UNSAFE_CROSS_FUNCTION`: theo source qua helper và kiểm tra interprocedural modeling.

Nếu CodeQL không phát hiện một fixture, điều tra **extraction → query suite → model** trước khi gọi false negative.

### Nhiệm vụ 5 — Phối hợp Semgrep

Chạy Semgrep ruleset đã duyệt trên cùng source snapshot để so pattern detection và CodeQL dataflow. Dedupe khi cùng root cause; ghi trường hợp CodeQL-only hoặc Semgrep-only có giải thích, không tự coi một công cụ đúng tuyệt đối.

### Nhiệm vụ 6 — Runtime validation khi cần

Trong staging cô lập với test identities, dùng API tests hoặc ZAP passive/guided scan để xác nhận endpoint thực sự reachable và hành vi phù hợp. Chỉ thử những request an toàn, có fixture và side effect được kiểm soát. Không dùng payload khai thác trên dịch vụ thật.

### Nhiệm vụ 7 — Đóng một finding đúng quy trình

Sửa SQL concat thành parameter binding; chạy unit/integration test, tạo database mới trên commit đã sửa, analyze cùng suite, kiểm tra source và sink. Ghi `FIX_CANDIDATE` trước, chỉ chuyển `FIXED_VERIFIED` khi các điều kiện kiểm chứng thực sự đạt.

### Mẫu phiếu nộp

```yaml
exercise_id: CODEQL-DB-QUERY-RESULTS-003
status: DESIGN_ONLY
service: orders-api
source_commit: approved-lab-commit
database:
  java_kotlin: NOT_CREATED
  javascript_typescript: NOT_CREATED
extraction:
  java_modules_expected: [orders, shared-security]
  java_modules_verified: []
  frontend_verified: false
queries:
  java_suite: NOT_RUN
  javascript_suite: NOT_RUN
results:
  unsafe_sql: NEEDS_VERIFICATION
  safe_sql: NEEDS_VERIFICATION
  cross_function_sql: NEEDS_VERIFICATION
reports:
  sarif_schema: NOT_VERIFIED
  publication: BLOCKED_UNTIL_SANITIZED
ci_gate: NOT_RUN
owner: appsec-team
```

`DESIGN_ONLY` là trạng thái bài tập chưa chạy thực. Người học phải điền theo **kết quả quan sát được** thay vì tự chuyển tất cả thành PASS.

## 29. Câu hỏi tự kiểm tra

1. **CodeQL database có phải database chứa dữ liệu đơn hàng không?** Không, đó là mô hình phục vụ phân tích mã.
2. **Tạo database thành công có nghĩa mọi module được quét?** Không; cần kiểm tra extraction coverage.
3. **Tại sao Java/Kotlin cần quan tâm build?** Extractor và mô hình cần source/compile context phù hợp theo version/mode.
4. **Có thể dùng cùng Java database để phân tích React TSX?** Không nên suy như vậy; cần JS/TS analysis tương ứng.
5. **`database create` khác `database analyze` ra sao?** Một bước tạo dữ liệu phân tích, một bước chạy queries.
6. **Query pack và query suite khác nhau thế nào?** Pack chứa/phân phối queries, suite chọn tập chạy.
7. **Đổi query pack có thể tạo finding mới từ code cũ không?** Có, cần gắn nhãn theo detector version.
8. **Vì sao nên xuất SARIF?** Có rule metadata, locations và có thể có codeflow để triage.
9. **SARIF luôn có `codeFlows`?** Không; còn tùy query/result.
10. **`ruleId` có nói chính xác mức độ khai thác không?** Không; cần context và bằng chứng.
11. **Có codeflow từ HTTP tới SQL method thì chắc là SQLi?** Không nếu parameterized hoặc model sai; đọc API semantics.
12. **Một query không báo unsafe fixture có thể do điều gì?** Missing extraction, query không được chạy hoặc modeling gap.
13. **Query báo an toàn thành SQLi có xử lý thế nào?** Triage false positive với negative test và code review.
14. **Có nên suppress toàn rule vì vài FP?** Không; suppression hẹp, có bằng chứng và hạn.
15. **Alert mất sau khi bỏ module khỏi extraction là fixed?** Không; đó là coverage gap.
16. **Exit code 0 của `database analyze` có chứng minh security gate PASS?** Không; cần integrity/coverage và policy.
17. **ZAP không có alert có bác bỏ finding CodeQL không?** Không nếu route/role/state chưa được kiểm.
18. **CodeQL có thay kiểm thử BOLA theo tenant không?** Không hoàn toàn; logic nghiệp vụ cần API assertions.
19. **Tại sao raw SARIF cần phân quyền?** Có thể chứa code paths, snippets, secrets và flow evidence.
20. **Một summary theo count có đủ để gọi confirmed?** Không; cần triage chi tiết.
21. **Sau sửa cần phân tích source nào?** Đúng commit/artifact mới, đủ modules và cùng hoặc hiểu rõ khác biệt query suites.
22. **Waiver có giống false positive?** Không; waiver tạm chấp nhận rủi ro thật theo hạn.
23. **Scan lỗi trong một language có được tổng hợp “full SAST PASS”?** Không khi language ấy bắt buộc.
24. **Khi framework nâng version, nên làm gì?** Kiểm tra extractor/query model và chạy lại fixtures.
25. **Mục tiêu CodeQL cuối cùng là gì?** Tạo được bằng chứng SAST có thể giải thích, xác minh, sửa và đưa vào quality gate mà không che coverage gaps.

## 30. Checklist triển khai bài CodeQL vào CI/CD

- [ ] Chọn đúng repository/commit SHA, source root, build artifact và quyền quét.
- [ ] Đã ghi language IDs và required modules theo stack thực.
- [ ] CodeQL CLI/extractors/query packs được pin hoặc ghi version có thể tái hiện.
- [ ] Build không dùng credential production, không chạy untrusted PR code với secret mạnh.
- [ ] Tạo database Java/Kotlin bằng build/extraction mode đúng.
- [ ] Tạo database JS/TS riêng nếu frontend thuộc phạm vi.
- [ ] Codegen, shared libraries, annotations, compiler flags và build cache được đánh giá.
- [ ] Kiểm tra extraction/build diagnostics, không chỉ folder database tồn tại.
- [ ] Có query suite bảo mật phù hợp từng ngôn ngữ/threat model.
- [ ] Đã verify suite/pack resolve, query execution hoàn tất.
- [ ] SARIF schema parse được và liên kết với source commit/query version.
- [ ] Reviewer biết đọc `runs`, `rules`, `results`, `locations` và `codeFlows`.
- [ ] Không coi codeflow là khai thác thực khi chưa đánh giá API semantics/reachability.
- [ ] Có positive, negative và failure fixtures cho loại lỗi ưu tiên.
- [ ] Có quy trình triage FP/FN, custom model và limitations.
- [ ] Kết quả được chuẩn hóa theo canonical finding, có owner/risk/confidence/target date.
- [ ] New findings, legacy, new-by-rule và regression được phân biệt.
- [ ] Không gắn `FIXED_VERIFIED` chỉ vì alert biến mất khi scope/query đổi.
- [ ] Có regression unit/integration và DAST/API test khi cần chứng minh behavior.
- [ ] Raw database/SARIF được bảo vệ; summary chia sẻ qua allowlist và publication gate.
- [ ] CI kiểm tra scan health, extraction modules, query health và report schema trước finding count.
- [ ] Không dùng `continue-on-error` để chuyển scan fail thành PASS.
- [ ] Full scan định kỳ bổ sung khoảng trống của PR scan, có freshness monitor.
- [ ] Mỗi thay đổi tool/query/build config có review và cập nhật coverage manifest.
- [ ] Nội dung này chưa phải Content QA học thuật hay chính sách được phê duyệt của tổ chức.

**Kết luận:** CodeQL không chỉ là một lệnh tạo báo cáo cảnh báo. Quy trình đáng tin là **chọn source snapshot đúng → tạo database bằng extraction/build phù hợp → kiểm tra database coverage → chạy query suite có phiên bản → đọc SARIF và codeflow → xác minh source–sink → sửa root cause và kiểm thử hồi quy trên artifact mới**. Với Java/Spring, phải phân biệt SQL string concatenation và parameter binding; với TypeScript/React, phải hiểu input tới DOM sinks và frontend context. **Semgrep** bổ sung các rule/pattern nhanh và tùy biến; **ZAP/DAST** bổ sung bằng chứng runtime khi được cấp phép. Khi CI/CD kiểm tra cả **chất lượng phép quét, phát hiện mới, kết quả triage và an toàn báo cáo**, CodeQL mới trở thành kiểm soát DevSecOps có thể tin cậy thay vì một dashboard nhiều cảnh báo nhưng thiếu căn cứ.
