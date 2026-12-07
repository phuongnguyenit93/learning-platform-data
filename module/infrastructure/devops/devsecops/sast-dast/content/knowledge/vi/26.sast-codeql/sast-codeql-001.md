# Khái niệm cơ sở dữ liệu CodeQL và quan hệ với phiên bản mã nguồn

## 1. Vì sao phải biết CodeQL database được tạo từ phiên bản mã nào?

Một báo cáo CodeQL cho thấy đường dữ liệu từ tham số HTTP tới câu SQL có thể giúp nhóm phát hiện nguy cơ injection. Nhưng trước khi sửa hoặc đóng finding, cần trả lời câu hỏi: **cơ sở dữ liệu CodeQL này được trích xuất từ chính xác phiên bản mã nguồn nào?**

Hãy hình dung nhóm backend đang phát triển API nộp bài của một nền tảng học tập. Commit A có đoạn code nối chuỗi truy vấn SQL; commit B đã thay bằng parameter binding. Nếu CodeQL database được tạo từ A nhưng query được chạy sau khi checkout B, kết quả vẫn phản ánh **mã đã trích xuất từ A**. Ngược lại, nếu database được tạo từ B nhưng SARIF được gắn nhầm vào commit A, vị trí cảnh báo có thể bị hiển thị sai hoặc khiến reviewer kết luận nhầm.

Một **CodeQL database** là biểu diễn đã được trích xuất từ một snapshot mã nguồn, được dùng làm đầu vào cho các query CodeQL. Nó không phải database nghiệp vụ chứa hồ sơ học viên, cũng không tự đồng nghĩa với repository Git hay một commit. Muốn kết quả có thể tái lập và kiểm toán, nhóm phải quản lý quan hệ giữa **source revision → extraction/build → CodeQL database → query pack/version → SARIF/report → artifact/deployment**.

Bài thuộc chương **SAST với CodeQL** của module `DEVSECOPS_SAST_DAST`. Module hướng dẫn phân biệt phân tích tĩnh SAST với kiểm thử động DAST, chọn kỹ thuật phát hiện lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc/xác minh finding, xử lý false positives và tích hợp Semgrep, CodeQL, OWASP ZAP vào CI/CD.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích CodeQL database là gì, chứa loại thông tin nào ở mức khái niệm và khác database ứng dụng ra sao.
2. Mô tả quá trình trích xuất source code thành database CodeQL và vì sao một số ngôn ngữ cần build.
3. Liên kết database với commit SHA, source tree, working tree state, submodules, generated code và build environment.
4. Phân biệt database được tạo từ commit A với database của commit B dù cả hai nằm trên cùng branch.
5. Hiểu vai trò của CodeQL CLI, extractor, query pack/suite và SARIF.
6. Tái lập một lần phân tích Java/Spring bằng phiên bản công cụ, query pack và build metadata rõ ràng.
7. Nhận diện database stale, sai source root, thiếu module, build thất bại hoặc query version không tương thích.
8. Thiết kế CI/CD để scan đúng revision, giữ provenance và không dùng kết quả cũ cho bản mới.
9. Phân biệt CodeQL finding với kết luận runtime; biết khi nào cần Semgrep, integration tests hoặc ZAP.

## 2. CodeQL database là gì?

### 2.1. Một biểu diễn phục vụ phân tích mã

CodeQL biến mã nguồn thành một mô hình có cấu trúc để query engine có thể truy vấn. Quá trình trích xuất thu thập facts về chương trình, ví dụ:

- Các file và thành phần mã được nhận diện.
- Khai báo class, method, field, function và quan hệ giữa chúng.
- Cấu trúc cú pháp và biểu thức.
- Quan hệ gọi hàm hoặc sử dụng dữ liệu theo khả năng extractor hỗ trợ.
- Thông tin cần để query tìm source, sink, flow hoặc pattern bảo mật.

Các facts này được lưu trong một **CodeQL database**. Query CodeQL đọc database và trả kết quả về những cấu trúc hoặc đường mã thỏa logic của query.

```mermaid
flowchart LR
    A["Source snapshot<br/>một revision cụ thể"] --> B["Language extractor<br/>và build nếu cần"]
    B --> C["CodeQL database<br/>mô hình facts của chương trình"]
    C --> D["Query pack / query suite<br/>logic phân tích"]
    D --> E["Results<br/>finding, path, location"]
    E --> F["SARIF / code scanning report"]
```

**Database là đầu vào của phân tích**, còn query là logic đặt câu hỏi. Thay query pack có thể làm kết quả thay đổi dù database giữ nguyên; thay source/build có thể làm database thay đổi dù query pack không đổi.

### 2.2. Không phải database nghiệp vụ

| Khái niệm | Chứa gì? | Dùng để làm gì? |
| --- | --- | --- |
| Database ứng dụng | User, bài nộp, điểm, transaction | Chạy chức năng sản phẩm |
| Git repository | Commit, tree, blob, branch/tag | Quản lý lịch sử mã nguồn |
| Build artifact | JAR/WAR/binary/container image | Triển khai ứng dụng |
| CodeQL database | Facts được extractor tạo từ source/build | Chạy truy vấn phân tích tĩnh |
| SARIF report | Kết quả tool: rule, message, location, related data | Triage và tích hợp code scanning |

Không dùng CodeQL database để lưu dữ liệu nghiệp vụ hay làm thay database test. Nó cũng không phải bản sao nguyên vẹn của Git history. Một database thường đại diện cho **một lần trích xuất của một source snapshot**, theo ngôn ngữ và cách build cụ thể.

### 2.3. Database không tự chứng minh ứng dụng đã chạy như thế nào

CodeQL có thể giúp truy vấn source-to-sink, API usage, control flow và các thuộc tính mã mà query/model hỗ trợ. Nhưng chỉ nhìn database không đủ xác nhận:

- Bản JAR/container đang chạy production được build từ đúng source snapshot hay không.
- Reverse proxy/CDN thêm header hoặc rewrite route thế nào.
- IAM role, cloud network, database grants và secret runtime thực tế.
- User A có đọc được resource của B trong một phiên authenticated cụ thể hay không.
- Feature flag, profile, cấu hình và dữ liệu production tại thời điểm khai thác.

Vì vậy CodeQL là **SAST**. Khi cần chứng minh hành vi HTTP, quyền theo user/tenant hoặc cấu hình sau deploy, bổ sung integration/API tests, kiểm tra deployment provenance hoặc **DAST bằng OWASP ZAP**.

## 3. Quan hệ giữa source code, Git revision và CodeQL database

### 3.1. Database đại diện cho snapshot đã được trích xuất

Git commit xác định một tree của repository tại một thời điểm lịch sử. Khi tạo CodeQL database, extractor làm việc với source tree được checkout và build context được cung cấp. Do đó database cần được gắn với **revision thực sự được dùng khi extraction**, không phải chỉ branch name.

Ví dụ:

```text
main:
  commit A  -> SQL query concatenation
  commit B  -> parameter binding fix
  commit C  -> refactor SubmissionService

CodeQL database DB-A:
  extracted from source tree at commit A

CodeQL database DB-B:
  extracted from source tree at commit B

CodeQL database DB-C:
  extracted from source tree at commit C
```

DB-A không tự cập nhật khi branch `main` tiến tới B hoặc C. Muốn phân tích revision mới, phải tạo database tương ứng từ source snapshot mới hoặc dùng quy trình incremental/reuse được công cụ hỗ trợ và có kiểm soát. Không đổi nhãn DB-A thành DB-B chỉ vì đổi tên thư mục.

### 3.2. Commit SHA quan trọng hơn tên branch

| Giá trị | Tính chất | Dùng để định danh evidence? |
| --- | --- | --- |
| `main` | Ref thay đổi khi có commit mới | Không đủ nếu đứng một mình |
| `feature/authz` | Branch có thể force-push/rebase | Không đủ |
| Pull request number | Định danh PR, không cố định nội dung | Không đủ |
| Commit SHA | Định danh commit cụ thể | Cần có |
| Tree SHA | Định danh nội dung cây file của commit | Hữu ích để đối chiếu source snapshot |
| Artifact digest | Định danh bytes của build artifact | Cần khi liên hệ với deploy |

Một báo cáo chỉ ghi `branch=main` không cho biết nó phân tích commit nào. Báo cáo đáng tin cần ít nhất **repository identity, commit SHA, source tree và build/artifact identity khi có**.

### 3.3. Dirty working tree làm mất tính tái lập

Một checkout có thể trỏ tới commit A nhưng vẫn có file đã sửa chưa commit:

```text
HEAD = commit A
Working tree:
  SubmissionRepository.java modified
  application.yml untracked

CodeQL extraction:
  có thể đọc nội dung working tree hiện tại
  chứ không nhất thiết chỉ đọc nội dung commit A
```

Nếu không ghi nhận trạng thái này, báo cáo ghi `commit=A` nhưng database có thể phản ánh code khác A. Trong CI, cách đơn giản là checkout đúng SHA, không áp patch không được ghi nhận và xác nhận working tree sạch trước extraction. Với local investigation có thay đổi chưa commit, phải đánh dấu rõ `dirty=true` và không dùng database đó làm bằng chứng release của commit A.

### 3.4. Submodules, generated code và checkout nhiều nguồn

Một repository có thể chứa:

- Git submodules trỏ tới commit riêng.
- Generated source tạo từ schema hoặc code generator.
- Dependency source được tải từ registry.
- Workspace nhiều module hoặc monorepo.
- Build profile bật/tắt một phần source.
- File được sinh trong build directory rồi mới được extractor nhìn thấy.

Commit SHA của repository chính **không tự mô tả đầy đủ mọi input** nếu build phụ thuộc submodule, generated source hoặc dependency ngoài. Cần lưu submodule commit, lockfile/dependency resolution, generator/tool version và module/build profile có ảnh hưởng tới database.

## 4. Database có liên hệ với build như thế nào?

### 4.1. Ngôn ngữ compiled và interpreted

Một số extractor có thể phân tích source mà không cần thực hiện build đầy đủ. Với ngôn ngữ compiled như Java, C/C++ hoặc C#, việc build có thể cần thiết để extractor thu thập đủ facts và xác định cấu trúc chương trình chính xác. Chế độ build cụ thể phụ thuộc ngôn ngữ và phiên bản CodeQL.

| Tình huống | Vai trò của build | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Java/Maven | Build giúp extractor quan sát compilation và source thực sự tham gia | Database thiếu class/module hoặc thông tin cần thiết |
| Java/Gradle | Plugin/task/profile có thể quyết định source set và dependency | Chỉ một số module được build |
| C/C++ | Compiler invocation/flags ảnh hưởng translation units và macros | Khác cấu hình thực tế, thiếu code path |
| JavaScript/TypeScript | Có thể có mode không cần build tùy workflow | Generated bundles hoặc project-specific transform bị bỏ qua |
| Python | Extractor có thể phân tích source trực tiếp trong nhiều trường hợp | Import/generated/runtime context vẫn có thể ảnh hưởng coverage |

**Không có một chế độ build duy nhất đúng cho mọi ngôn ngữ.** Hãy kiểm tra tài liệu và phiên bản CodeQL CLI/Action đang dùng; đừng sao chép tùy chọn build từ repository khác mà không hiểu ngôn ngữ, build system và source layout.

### 4.2. Build context là một phần của provenance

Với Java/Spring, nên lưu:

- JDK vendor/version.
- Maven/Gradle wrapper và version.
- Build command/profile/task.
- Module được build.
- Dependency lock/version resolution nếu có.
- Environment variables không nhạy cảm ảnh hưởng build.
- Generated source/generator version.
- Kết quả build và extraction status.

Không lưu secret thật vào manifest. Nếu build cần credentials để lấy dependency private, cần xử lý trong môi trường có quyền đọc tối thiểu và cô lập; **không cấp credential production cho job thực thi build script từ PR chưa tin cậy**.

### 4.3. Build thành công không đồng nghĩa database đầy đủ

Một lệnh Maven có thể build thành công module A nhưng repository còn module B/C. Nếu CodeQL database chỉ được tạo từ module A, kết quả không bao phủ module B/C. Tương tự, một build có thể bỏ qua source set test, generated code hoặc profile production.

Trước khi kết luận coverage đủ, xác định:

1. Các module/language bắt buộc theo policy.
2. Build command có bao gồm chúng không.
3. Extractor có ghi nhận các compilation/source files cần thiết không.
4. Có cảnh báo build/extraction hoặc file bị bỏ qua không.
5. Report/query suite có thực sự chạy trên database đó không.

### 4.4. Build thất bại phải được ghi đúng trạng thái

| Quan sát | Cách diễn giải |
| --- | --- |
| Build + extraction hoàn tất, database hợp lệ | Có thể tiếp tục phân tích, sau khi kiểm coverage |
| Build thất bại trước khi extractor thu thập đủ dữ liệu | Database không đầy đủ hoặc không hợp lệ cho gate |
| Build hoàn tất nhưng module bắt buộc không được compile | Coverage gap |
| Query chạy trên database cũ từ lần trước | Evidence stale; không dùng như kết quả build mới |
| Query pack không tương thích hoặc query thất bại | Query execution error, không phải 0 findings |

Một build lỗi có thể vẫn để lại database directory. **Sự tồn tại của thư mục không chứng minh database đã hoàn tất hoặc đủ coverage**. Phải kiểm tra trạng thái database/extraction và log.

## 5. Tạo CodeQL database: khái niệm và lệnh minh họa

### 5.1. Chuẩn bị CLI

Trong môi trường lab được phê duyệt:

```bash
codeql version
codeql resolve languages
codeql resolve packs
```

Các lệnh trên giúp kiểm tra CLI và những language/query packs có thể được resolve trong toolchain hiện tại. Kết quả phụ thuộc bản CLI, extension/query packs đã cài và nguồn package được cấu hình. **Không giả định pack nào cũng có sẵn trong mọi máy hoặc runner.**

### 5.2. Tạo database Java từ source tree cụ thể

Ví dụ project Maven:

```bash
codeql database create codeql-db/java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"
```

Lệnh minh họa cho CLI và project phù hợp với Java/Kotlin extractor. Nó giả định:

- Đang ở đúng repository root.
- Maven Wrapper và JDK tương thích.
- Build command thực sự compile các module/source set cần phân tích.
- Toolchain CodeQL đã được cài và có thể resolve extractor.
- Runner được phép thực thi build và đã cô lập đúng mức.

Các tùy chọn/khả năng build thay đổi theo phiên bản CLI. Một số workflow dùng chế độ auto-build hoặc manual build theo hỗ trợ của ngôn ngữ. Với manual workflow, có thể cần các bước database init, chạy build trong tracing context và finalize theo hướng dẫn của CLI. **Đọc help của đúng phiên bản** trước khi dùng trong pipeline.

### 5.3. Build command là code execution

`./mvnw`, Maven plugins, Gradle plugins, annotation processors và test/build hooks có thể thực thi mã. Nếu source đến từ pull request bên ngoài:

- Chạy extraction/build trong runner LOW TRUST, ephemeral và không có production secrets.
- Không cấp OIDC cloud role hoặc deploy permissions.
- Không mount Docker socket/host credentials.
- Giới hạn network/egress, CPU, RAM, disk và thời gian.
- Không dùng artifact/cache từ job PR như mã thực thi trong release job.

CodeQL là công cụ SAST nhưng **tạo database cho compiled language có thể chạy build scripts**. “Dùng scanner” không làm cho job trở nên read-only.

### 5.4. Kiểm tra database sau khi tạo

```bash
codeql database info codeql-db/java
```

Thông tin trả về phụ thuộc phiên bản CLI và database. Cần đối chiếu language, source root, trạng thái finalize, extractor/build diagnostics và phạm vi module. Nếu CLI báo lỗi hoặc database chưa finalize, không dùng nó để tuyên bố scan sạch.

## 6. Query pack và CodeQL database là hai phiên bản độc lập

### 6.1. Database chứa facts; query pack chứa câu hỏi

Có thể chạy nhiều query suites trên cùng một database nếu query hỗ trợ language/schema và database còn hợp lệ. Ví dụ:

```text
Database DB-A:
  source = commit A
  language = Java/Kotlin
  extractor/build context = build configuration A

Query pack Q1:
  CodeQL Java queries, version Q1

Query pack Q2:
  custom organization rules, version Q2

Results:
  Analyze(DB-A, Q1) -> SARIF-1
  Analyze(DB-A, Q2) -> SARIF-2
```

Thay Q1 thành Q2 không làm source snapshot DB-A biến thành DB-B. Ngược lại, tạo DB-B từ commit mới không tự cập nhật query pack.

### 6.2. Vì sao phải ghi cả CLI, extractor và query pack?

Kết quả phân tích phụ thuộc nhiều yếu tố:

| Thành phần | Có thể ảnh hưởng gì? |
| --- | --- |
| CodeQL CLI version | Khả năng lệnh, schema, runtime và tương thích database |
| Language extractor | Facts được thu thập và cách nhận diện code |
| Build tool/JDK | Source/module và compiler context |
| Query pack version | Logic query, precision, severity, metadata |
| Query suite/config | Query nào thực sự chạy hoặc bị loại |
| Custom model/extension | Framework/API được hiểu thêm |
| Source commit/tree | Mã thực tế được phân tích |

Hai report có số findings khác nhau chưa chắc vì code đã thay đổi. Có thể query pack hoặc extractor đã thay đổi. Vì vậy khi so sánh baseline, giữ các thành phần này hoặc ghi rõ lý do nâng cấp.

### 6.3. Ví dụ phân tích database bằng query pack

Sau khi đã xác nhận query pack được cài và phù hợp với database:

```bash
codeql database analyze codeql-db/java \
  codeql/java-queries \
  --format=sarif-latest \
  --output=results/java.sarif
```

Đây là cú pháp minh họa thường dùng với query pack Java; đường pack, query suite và khả năng resolve phụ thuộc cài đặt. Trong pipeline production, tổ chức nên pin pack/version hoặc commit cụ thể theo policy, xác định query suite và lưu chúng vào manifest. Không dựa vào một tên pack chung nếu nội dung của pack có thể thay đổi theo lần resolve.

### 6.4. Query không thể bù database thiếu

Một query suite toàn diện chạy trên database chỉ chứa module A vẫn không phân tích module B. Thêm nhiều query hơn không khôi phục facts chưa được trích xuất. Tương tự, query custom chỉ hiểu một framework có thể bỏ qua API wrapper nội bộ.

**Thứ tự kiểm tra:** source/build scope → database/extraction health → query pack/version → query execution → results/triage.

## 7. Gắn database với commit: provenance và manifest

### 7.1. Những thông tin nên ghi bên cạnh database

CodeQL database có metadata riêng của công cụ, nhưng **không nên giả định metadata đó tự chứa mọi thông tin Git/build mà tổ chức cần**. Hãy tạo một manifest bên ngoài, lưu cùng report hoặc artifact:

| Nhóm | Trường đề xuất |
| --- | --- |
| Repository | URL/ID nội bộ, project, monorepo path |
| Source revision | Commit SHA, tree SHA, branch/ref tại thời điểm checkout |
| Working tree | Clean/dirty, patch ID nếu có thay đổi được cho phép |
| External source | Submodule SHAs, generated source và generator version |
| Language | CodeQL language identifier, source root |
| Build | JDK, Maven/Gradle version, build command/profile, modules |
| Extractor | CodeQL CLI và extractor version, trạng thái extraction |
| Database | Database artifact ID, creation time, finalize status |
| Query | Pack ID/version, suite/config revision, custom models |
| Result | SARIF digest, query run ID, execution status |
| Build artifact | JAR/image digest nếu đã build |
| Verification | Owner, verifier, coverage gaps, exception nếu có |

Không ghi credential, access token, private key hoặc biến môi trường nhạy cảm vào manifest. Nếu cần ghi nhận cấu hình, lưu **tên cấu hình và fingerprint đã khử nhạy cảm**, không lưu giá trị bí mật.

### 7.2. Ví dụ kiểm tra source revision trước extraction

Trong checkout của repository:

```bash
git rev-parse HEAD
git rev-parse 'HEAD^{tree}'
git status --porcelain
git submodule status --recursive
```

Các lệnh giúp thu thập commit, tree, working tree state và submodule revisions. Nếu `git status --porcelain` có output, checkout có thay đổi; cần quyết định có loại bỏ/commit/ghi nhận thay đổi theo quy trình. Không dùng database tạo từ working tree dirty để gắn nhãn commit thuần nếu chưa có cách định danh patch.

Với monorepo, ghi thêm đường dẫn project/module và build profile. Hai CodeQL database cùng commit SHA nhưng khác source root/module vẫn có thể có **coverage khác nhau**.

### 7.3. Ví dụ manifest cho database Java

```yaml
codeql_database:
  id: "learning-api-java-db-2026-12-07T100000Z"
  language: "java-kotlin"
  source:
    repository: "learning-platform-example"
    commit_sha: "actual-40-character-commit-sha"
    tree_sha: "actual-tree-sha"
    working_tree_clean: true
    source_root: "."
    submodules:
      - path: "shared-contracts"
        commit_sha: "actual-submodule-sha"
  build:
    system: "Maven"
    wrapper_version: "record-actual-version"
    jdk: "record-actual-version"
    command_fingerprint: "redacted-command-or-approved-hash"
    modules: ["learning-api"]
    status: "completed"
  extraction:
    codeql_cli: "record-actual-version"
    extractor: "record-actual-version"
    database_status: "finalized"
  query:
    pack: "codeql/java-queries"
    pack_version: "record-actual-version"
    suite: "approved-suite-reference"
  result:
    sarif_sha256: "actual-report-digest"
    status: "completed"
```

Đây là **schema minh họa do nhóm tự quản lý**, không phải file metadata chuẩn được CodeQL tự sinh. Các chuỗi `actual-...` phải được thay bằng giá trị quan sát thật; không ghi một placeholder như thể là evidence đã xác minh. Có thể lưu manifest ở CI artifact store hoặc hệ thống provenance đã được tổ chức phê duyệt.

### 7.4. Source snapshot và build artifact là hai định danh khác nhau

Commit SHA xác định source revision; artifact digest xác định bytes của JAR/container image. Hai giá trị cần liên hệ bằng build provenance:

```mermaid
flowchart TD
    A["Git commit + tree SHA"] --> B["Checkout / submodules"]
    B --> C["Build environment + dependencies"]
    C --> D["Build artifact digest"]
    B --> E["CodeQL extraction"]
    E --> F["CodeQL database ID"]
    F --> G["Query pack + version"]
    G --> H["SARIF report digest"]
    A --> I["Provenance manifest"]
    D --> I
    F --> I
    H --> I
```

Không thể suy ra artifact được build từ đúng database chỉ vì hai file được tạo trong cùng workflow. Hãy ghi build step, source SHA, artifact digest và database/report ID trong cùng một provenance record có thể audit.

## 8. Quan hệ giữa CodeQL database và SARIF

### 8.1. SARIF là kết quả, không phải database

CodeQL có thể xuất kết quả query thành **SARIF (Static Analysis Results Interchange Format)** để tích hợp với code scanning platform hoặc công cụ triage. Một SARIF report có thể chứa:

- Tool/driver và rule descriptors.
- Rule ID, message và severity/level theo output.
- File artifact URI và region (line/column) của location.
- Related locations/code flows khi query cung cấp.
- Fingerprints/partial fingerprints khi có.
- Metadata giúp nền tảng theo dõi alert.

Database là **mô hình source đã trích xuất**; SARIF là **kết quả của query chạy trên database ấy**. Có database mà chưa chạy query thì chưa có finding report. Có SARIF nhưng không biết database/commit/query pack nào tạo ra thì thiếu provenance.

### 8.2. Vị trí dòng có ý nghĩa trong context source

Một result có thể chỉ ra:

```text
Source:
  HTTP-controlled parameter

Flow:
  Controller -> Service -> Repository

Sink:
  SQL execution API

Primary location:
  SubmissionRepository.java, line 42

Related locations:
  source and intermediate calls, if provided by query
```

Vị trí line 42 chỉ có ý nghĩa với **source snapshot đã phân tích**. Nếu mở cùng SARIF trên commit khác, line có thể đã đổi; code flow có thể không còn tồn tại hoặc trỏ tới nội dung khác. Vì vậy SARIF cần gắn với revision cụ thể và được hiển thị theo commit phù hợp.

### 8.3. Fingerprint và alert identity

Code scanning platform có thể dùng fingerprint/partial fingerprint để nhận diện alert qua các lần scan, kể cả khi line number thay đổi. Nhưng fingerprint:

- Không phải bằng chứng rằng source revision giống nhau.
- Không đảm bảo finding có cùng root cause sau refactor.
- Có thể thay đổi khi query/engine/location logic thay đổi.
- Không thay thế commit SHA, database ID hoặc artifact digest.

Không dùng fingerprint duy nhất làm primary key của một remediation record. Giữ **canonical finding ID nội bộ** và liên kết tới các alert fingerprints, query IDs, source revision và lịch sử triage.

### 8.4. Vì sao một SARIF cũ có thể làm dashboard sai?

| Tình huống | Hiện tượng | Rủi ro |
| --- | --- | --- |
| SARIF từ A upload gắn với B | Alert line/location lệch | Triage sai code |
| SARIF từ DB cũ upload sau run mới | Alert cũ xuất hiện lại hoặc đóng/mở sai | Dashboard mất độ tin cậy |
| Query pack thay đổi nhưng không ghi version | Số findings biến động | Không phân biệt code change với rule change |
| Upload report partial như complete | Alert thiếu | False sense of clean scan |
| Dùng report của branch khác làm PR evidence | Kết quả không thuộc commit PR | Gate sai |

### 8.5. Luôn giữ cặp database/report có liên hệ

Một hồ sơ analysis tối thiểu nên cho phép truy ngược:

```text
repository + commit SHA
    -> CodeQL database ID
        -> language/extractor/build scope
            -> query pack/version + suite
                -> SARIF run ID + digest
                    -> triage/finding lifecycle
```

Không upload report khi chưa biết nó được tạo từ database nào hoặc từ lần phân tích nào. Nếu hệ thống code scanning cần upload SARIF, dùng workflow đúng event/commit/ref theo tài liệu nền tảng và giữ thông tin run để đối chiếu.

## 9. Database cũ (stale), database không đầy đủ và các kiểu nhầm lẫn

### 9.1. Các trường hợp stale thường gặp

1. Branch được checkout sang commit mới nhưng workflow tái sử dụng database cũ mà không tạo lại/re-extract.
2. Database artifact được cache theo branch name, trong khi branch đã tiến thêm commit.
3. Một job tạo database từ PR head A; job tiếp theo upload report sau khi PR đã cập nhật thành B.
4. Database tạo từ commit A, query chạy sau khi source checkout B; reviewer nhầm query output thuộc B.
5. SARIF cũ được upload sau scan mới vì job hoàn tất trễ.
6. Query pack mới được chạy trên database cũ nhưng dashboard so sánh với report tạo bằng pack khác mà không ghi metadata.

### 9.2. Dấu hiệu database không đúng revision

- Source root không khớp project/module.
- Commit SHA trong manifest không khớp workflow event SHA.
- Working tree dirty hoặc patch không được ghi nhận.
- Generated sources hoặc submodule SHA khác.
- Build log cho thấy task/profile/module khác dự kiến.
- Database timestamp cũ hơn commit/build cần phân tích.
- SARIF locations không khớp source checkout.
- Report có rule IDs hoặc query pack version ngoài policy.

Không dùng timestamp đơn lẻ để kết luận stale: một database được tạo sau commit vẫn có thể dùng source tree cũ. **Commit/tree identity và provenance** là bằng chứng chính; timestamp hỗ trợ phát hiện bất thường.

### 9.3. Bảng quyết định khi nghi ngờ stale

| Phát hiện | Kết luận ban đầu | Hành động |
| --- | --- | --- |
| Commit SHA khác target | Build/source mismatch | Tạo lại database từ đúng SHA |
| Commit đúng nhưng working tree dirty | Snapshot chưa định danh đủ | Re-checkout sạch hoặc ghi nhận patch |
| Commit đúng, module thiếu | Coverage gap | Sửa build scope/extraction |
| Database đúng, query pack khác baseline | Analysis configuration changed | Chạy lại pack baseline hoặc ghi rõ thay đổi |
| SARIF không cùng run/database | Evidence provenance gap | Tạo lại report hoặc truy nguồn |
| Artifact digest không liên kết source | Deployment provenance gap | Xác minh build attestation/rebuild |

### 9.4. Không “sửa” stale database bằng cách đổi tên

Đổi thư mục `db-commit-A` thành `db-commit-B`, chỉnh một trường label hoặc thay branch name trong manifest **không biến facts bên trong thành source B**. Nếu source thay đổi, cần extraction phù hợp. Nếu query thay đổi, cần phân tích lại theo query pack mới.

## 10. Khi nào có thể tái sử dụng database?

### 10.1. Database không phải cache tùy tiện

Một database CodeQL có thể được lưu thành artifact để tái phân tích, điều tra hoặc chạy nhiều query suites. Nhưng việc tái sử dụng phải giữ các ràng buộc:

- Source snapshot và build/extractor context còn đúng.
- Database đã được finalize và có thể mở bằng toolchain tương thích.
- Query pack tương thích với language/schema.
- Database artifact chưa bị thay đổi và provenance được xác minh.
- Không dùng database từ PR không tin cậy như nguồn executable hoặc trusted release input.

### 10.2. Cùng database, query mới

Có thể phân tích lại cùng DB-A bằng một query pack mới để tìm thêm loại vấn đề. Khi đó cần:

1. Giữ nguyên database ID và source commit.
2. Ghi query pack ID/version mới.
3. Tạo SARIF/report mới có run identity riêng.
4. So sánh findings nhưng không gộp hai lần chạy thành cùng một report.
5. Xem lại precision/false positives của query mới.

### 10.3. Source mới, query cũ

Khi source chuyển từ A sang B, thường cần tạo database mới DB-B rồi chạy query pack đã chọn. Giữ cùng query pack giúp **giảm một biến thay đổi** khi so sánh kết quả:

```text
Analyze(DB-A, Query-Q1) -> Findings-A
Analyze(DB-B, Query-Q1) -> Findings-B

Diff(Findings-A, Findings-B):
  new alerts
  fixed/absent alerts
  changed locations
  unresolved/recurring root causes
```

Diff này chỉ có ý nghĩa khi database scope, query pack/version, engine và report normalization được giữ ổn định hoặc khác biệt được ghi nhận.

### 10.4. Source mới và query mới cùng lúc

Nếu cùng nâng CodeQL CLI, extractor, query pack và source revision, số findings có thể thay đổi do nhiều nguyên nhân. Khi có thể:

- Tạo baseline mới với query/engine cũ trên cùng source mới.
- Chạy query/engine mới trên cùng database mới nếu tương thích.
- So sánh theo từng thay đổi có kiểm soát.
- Ghi rõ kết quả không thể so sánh trực tiếp nếu thay đổi nhiều chiều.

Đây là nguyên tắc **controlled comparison**: thay một yếu tố tại một thời điểm để biết điều gì tạo ra chênh lệch.

## 11. Quan hệ giữa CodeQL database và pull request

### 11.1. Một PR có nhiều revision

Pull request không phải một source snapshot bất biến. Người đóng góp có thể push commit mới, rebase hoặc force-push; base branch cũng có thể tiến lên. Một PR có thể được kiểm tra ở nhiều trạng thái:

```text
Base branch:
  base commit A

PR head:
  head commit H1
  head commit H2 (new push)

Merge result:
  merge commit M1 = base A + head H1
  merge commit M2 = updated base + head H2
```

Database được tạo từ H1 không đại diện H2 hay M2. Nếu build kiểm thử dựa trên merge result, phải ghi **merge commit/source SHA thực tế**, đồng thời giữ head SHA và base SHA để giải thích quan hệ PR.

### 11.2. PR head SHA và merge SHA không luôn giống nhau

Trong GitHub Actions, với sự kiện `pull_request`, `GITHUB_SHA` thường đại diện merge commit của PR trong ngữ cảnh workflow; PR head commit có thể được đọc riêng từ metadata sự kiện. Workflow cũng có thể checkout một ref khác theo cấu hình. Vì vậy:

- Ghi workflow SHA thực sự được checkout.
- Ghi PR head SHA nếu đây là PR và cần lưu head revision.
- Ghi base SHA hoặc merge ref khi policy yêu cầu so sánh.
- Kiểm tra commit thực tế bằng `git rev-parse HEAD` sau checkout.
- Gắn CodeQL database với **commit đã được checkout/extract**, không tự chọn một trường vì tên có vẻ hợp lý.

Tên ref `refs/pull/.../merge` và head ref có ý nghĩa khác nhau. Nếu đổi checkout thành PR head, build/test có thể không còn phản ánh merge result với base mới; đó là quyết định cần được ghi trong policy.

### 11.3. Base và head database trong so sánh

Để đánh giá thay đổi của PR, hệ thống có thể cần evidence từ base và head:

| Database | Source | Mục đích |
| --- | --- | --- |
| `DB-BASE` | Base commit đã chọn | Baseline alerts |
| `DB-HEAD` | PR head hoặc merge commit theo policy | Findings của thay đổi |

So sánh chỉ hợp lệ khi:

1. Hai database có repository/project scope tương thích.
2. Language/module coverage tương ứng.
3. Extractor và build modes được ghi rõ.
4. Query pack/suite và phiên bản được giữ tương đương hoặc khác biệt được giải thích.
5. Alert mapping/fingerprints được chuẩn hóa theo cùng logic.

Không so số lượng findings của DB-BASE với DB-HEAD nếu một bên chỉ build module API còn bên kia build toàn monorepo.

### 11.4. PR head thay đổi trong lúc scan

Nếu PR được push H2 trong khi job vẫn chạy H1:

- Kết quả H1 không tự áp cho H2.
- Check/run phải liên kết với SHA cụ thể.
- Khi branch protection yêu cầu check mới nhất, H1 không được thay H2 làm bằng chứng.
- Report upload trễ cần giữ run ID/commit identity để không ghi đè trạng thái mới hơn.
- Không dùng branch name hoặc PR number như định danh duy nhất của database.

## 12. Nhiều ngôn ngữ và monorepo: database nào đại diện cho phần nào?

### 12.1. Language extractor và database

CodeQL hỗ trợ các language identifiers cụ thể; với Java và Kotlin thường dùng identifier `java-kotlin`, còn JavaScript/TypeScript thường dùng `javascript-typescript` trong CLI/workflow tương ứng. Danh sách chính xác phụ thuộc bản CLI và extractor. Kiểm tra bằng `codeql resolve languages` thay vì tự đoán từ phần mở rộng file.

Một dự án polyglot có thể cần database riêng theo language:

```text
monorepo/
  backend/Java + Kotlin
  frontend/JavaScript + TypeScript
  automation/Python

CodeQL analysis:
  DB-Java-Kotlin
  DB-JavaScript-TypeScript
  DB-Python
```

Mỗi database cần manifest riêng hoặc một manifest tổng hợp có danh sách con rõ ràng. Không gắn một database Java cho toàn repository nếu frontend và automation cũng nằm trong policy scan.

### 12.2. Monorepo và project root

Với monorepo, có thể:

- Tạo database theo language từ root với build command phù hợp.
- Chia module thành các workflow/database riêng nếu cần build context độc lập.
- Quét theo component để tối ưu thời gian, nhưng giữ một inventory cho tất cả components bắt buộc.
- Ghi source root, module paths và dependency relationships.

Chọn phương án theo cách build và ownership. Một database nhỏ theo module dễ triage nhưng có thể thiếu flow xuyên module; một database lớn hơn có thể tăng thời gian và yêu cầu build phức tạp. **Đừng chia database khiến query mất context quan trọng mà không ghi coverage gap.**

### 12.3. Generated source và dependency code

Một số project tạo source trong build. Cần biết extractor thu thập source trước hay sau bước generate theo workflow cụ thể. Nếu generated source có ảnh hưởng runtime:

1. Ghi generator version và input schema.
2. Bảo đảm generate step chạy trong build context đúng.
3. Xác minh file được extractor nhận diện.
4. Tránh scan output cũ từ lần build trước.
5. Ghi artifact/source mapping nếu source generated khó đối chiếu với commit.

Dependency source được resolve từ package manager không tự đồng nghĩa CodeQL đã phân tích toàn bộ dependency implementation. SAST thường tập trung source thuộc repository; dependency vulnerabilities cần SCA/SBOM và các quy trình riêng.

## 13. CodeQL trong CI/CD: giữ đúng source, database và kết quả

### 13.1. Pipeline theo từng bước

```mermaid
flowchart TD
    A["Trigger: PR / protected push"] --> B["Checkout exact SHA"]
    B --> C["Record Git metadata<br/>clean tree, submodules"]
    C --> D["Prepare trusted CodeQL CLI / Action"]
    D --> E["Create database<br/>extract + build if required"]
    E --> F{"Extraction complete<br/>and scope sufficient?"}
    F -->|"No"| G["INCONCLUSIVE<br/>preserve diagnostics"]
    F -->|"Yes"| H["Analyze with pinned query pack/suite"]
    H --> I{"Query completed?"}
    I -->|"No"| G
    I -->|"Yes"| J["Generate SARIF + manifest"]
    J --> K["Validate commit, DB ID,<br/>query version, SARIF"]
    K --> L["Upload/triage on matching revision"]
```

Mỗi bước cần có trạng thái riêng. **Database create thành công** không đảm bảo query analyze thành công; **SARIF được tạo** không đảm bảo upload gắn đúng commit; **upload thành công** không chứng minh scan coverage đủ.

### 13.2. Workflow GitHub Actions minh họa

Đoạn dưới mô tả một workflow đơn giản theo mẫu CodeQL Action. Phiên bản tag chỉ để dễ đọc; hệ thống thực tế nên pin action theo full commit SHA được tổ chức phê duyệt và cập nhật có kiểm soát:

```yaml
name: codeql-java-analysis
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read
  security-events: write
  actions: read

jobs:
  analyze:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Initialize CodeQL
        uses: github/codeql-action/init@v3
        with:
          languages: java-kotlin
          build-mode: autobuild

      - name: Build and analyze
        uses: github/codeql-action/analyze@v3
```

Đây là **ví dụ cấu trúc**, cần đối chiếu CodeQL Action version, language support và build-mode với repository thực tế. Java project có thể cần manual build nếu autobuild không xử lý đúng multi-module/profile/plugin; khi đó workflow phải thêm build step phù hợp theo hướng dẫn của CLI/Action. Không giả định `autobuild` bao phủ mọi project Maven/Gradle.

### 13.3. Permissions và trust boundary

- `security-events: write` có thể cần để upload code scanning results trên repository phù hợp; quyền này không nên được cấp vô điều kiện cho mọi job chạy mã PR chưa tin cậy.
- `contents: read` thường cần để checkout source; vẫn phải đánh giá liệu source private có được phép hiển thị trong job/PR đó.
- Không cấp `id-token: write` hoặc cloud deploy role cho CodeQL build job chỉ để upload findings.
- Nếu build/extraction chạy code từ PR, dùng runner LOW TRUST, không secrets, không production network.
- Tách job reporter có quyền ghi khỏi job thực thi build không tin cậy khi mô hình nền tảng/policy yêu cầu.
- Required workflow, scanner config và query suite bắt buộc cần được bảo vệ khỏi thay đổi tự ý trong PR.

### 13.4. Dùng CodeQL Action hay CLI?

| Cách dùng | Phù hợp | Cần kiểm soát |
| --- | --- | --- |
| CodeQL Action | Tích hợp GitHub code scanning và workflow chuẩn | Action version/SHA, permissions, build mode, trigger/ref |
| CodeQL CLI | CI độc lập, self-managed runner, custom database/report flow | CLI version, extractor, command, query pack, SARIF upload |
| Custom query pack | Quy tắc riêng của tổ chức | Pack version, query tests, provenance, review |

Không cần tạo database thủ công nếu Action đã quản lý extraction/analyze phù hợp. Nhưng **khái niệm source revision/database/query/report vẫn tồn tại** và cần hiểu khi điều tra sai lệch.

## 14. Mã nguồn không tin cậy và CodeQL build

### 14.1. SAST không đồng nghĩa read-only

Với Java, tạo database có thể chạy Maven/Gradle. Build file, plugin, annotation processor và scripts có thể bị thay đổi bởi PR. Vì vậy CodeQL job cần được phân loại theo **quyền thực thi thực tế**:

| Thành phần | Có thể bị PR kiểm soát? | Hành động an toàn |
| --- | --- | --- |
| Java source | Có | Scan trong runner không secrets |
| `pom.xml`/`build.gradle` | Có | Xem build như thực thi code |
| Maven/Gradle plugin | Dependency hoặc config có thể thay đổi | Pin/kiểm nguồn và cô lập build |
| Custom CodeQL query pack từ PR | Có thể thay logic scan | Không dùng làm policy bắt buộc trước review |
| SARIF/report | Có thể chứa nội dung do source ảnh hưởng | Parse/validate như dữ liệu |
| Database artifact | Được tạo từ vùng LOW TRUST | Không thực thi nội dung trong release job |

### 14.2. Nguyên tắc cho PR từ fork

- Không cấp repository/environment secrets production.
- Không cấp cloud OIDC identity hoặc deploy permissions.
- Runner ephemeral, filesystem và network được giới hạn.
- Không dùng self-hosted runner có quyền nội bộ nếu chưa có sandbox isolation được chứng minh.
- Không dùng artifact từ PR như script/build input cho job privileged.
- Dùng query suite/ruleset từ nguồn trusted nếu đó là required security policy.
- Ghi đúng commit head/merge SHA và database provenance.

Nếu cần credentials để tải dependency private, ưu tiên mirror/cache hoặc credential đọc tối thiểu trong sandbox đã đánh giá; **không dùng secret có quyền phát hành**. Nếu không thể chạy extraction an toàn hoặc đủ coverage, báo trạng thái thiếu bằng chứng và xử lý theo release policy.

## 15. So sánh CodeQL database giữa các lần chạy

### 15.1. So sánh theo từng biến

Để hiểu vì sao số findings thay đổi:

| Source | Database/extractor | Query pack | Có thể kết luận |
| --- | --- | --- | --- |
| Giữ nguyên | Giữ nguyên | Giữ nguyên | Chạy lặp để kiểm tra tính ổn định |
| Thay source commit | Giữ nguyên tool/build policy | Giữ nguyên | Chênh lệch có khả năng do source change, nếu coverage tương đương |
| Giữ source | Thay extractor/CLI | Giữ query | Chênh lệch có thể do extraction/tool behavior |
| Giữ source/DB | Giữ nguyên | Thay query pack | Chênh lệch do query logic/metadata |
| Thay tất cả | Thay tất cả | Thay tất cả | Không quy nguyên nhân từ số findings đơn lẻ |

### 15.2. Một report diff cần ngữ cảnh

Ví dụ:

```text
Baseline:
  commit = A
  DB = DB-A
  CodeQL CLI = version X
  Java query pack = version Q1
  findings = 12

Current:
  commit = B
  DB = DB-B
  CodeQL CLI = version X
  Java query pack = version Q1
  findings = 9

Observed:
  2 findings absent
  1 new finding
```

Không thể kết luận “3 lỗ hổng đã được sửa” chỉ từ phép trừ 12 − 9. Hai finding vắng mặt có thể do refactor, source path thay đổi, module không còn được trích xuất hoặc query không còn match. Cần mở code, so database scope, xem SARIF locations/fingerprints và chạy regression tests.

### 15.3. Kiểm tra một finding đã được sửa

1. Lấy finding ID, rule ID, source/sink path và commit gốc.
2. Xác định database cũ và query pack đã tạo finding.
3. Tìm commit sửa và xác nhận source change giải quyết nguyên nhân.
4. Tạo database mới từ đúng commit sau sửa.
5. Chạy query pack cùng version (hoặc ghi rõ version mới).
6. Kiểm tra finding không còn trong phạm vi được quét.
7. Chạy integration/regression test để xác minh hành vi.
8. Xác nhận artifact/deployment được tạo từ commit đã sửa nếu cần đóng finding production.

### 15.4. Giữ baseline và current cùng phạm vi

Khi so sánh, cần giữ:

- Cùng language/module inventory.
- Cùng build profile/source sets hoặc ghi thay đổi.
- Cùng query suite/ruleset khi mục tiêu là đo source change.
- Cùng severity/risk mapping.
- Cùng cơ chế normalization/dedup.
- Commit SHA, database ID và report run ID.

Nếu không thể giữ các điều kiện này, báo cáo diff phải nêu rõ **không so sánh trực tiếp được**.

## 16. Lỗi thường gặp khi tạo và phân tích CodeQL database

### 16.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Database directory tồn tại nhưng query không chạy | Extraction chưa hoàn tất/finalize, database lỗi | Đọc log create/finalize và database info |
| Java database rất nhỏ hoặc ít source facts | Build không chạy, sai source root hoặc thiếu module | Kiểm build log, module inventory và extractor diagnostics |
| Maven build pass nhưng CodeQL không thấy code của module | Build profile/command không bao gồm module đó | Đối chiếu task/module thực tế |
| Query chạy nhưng không có kết quả | Có thể sạch, query sai, database thiếu hoặc query suite không đúng | Kiểm query IDs, positive fixtures, source coverage |
| SARIF chỉ có path không mở được | Source root/URI mapping hoặc revision không khớp | So artifact URI, source root và commit |
| Alert trỏ vào line cũ | SARIF từ database khác revision hoặc code đã đổi | So commit SHA và report run |
| Kết quả khác sau khi update CLI | Extractor/query/schema hoặc defaults thay đổi | Pin version, chạy so sánh có kiểm soát |
| Kết quả khác sau khi update query pack | Logic query/metadata/severity thay đổi | Ghi pack version và xem query diff |
| PR scan thiếu module | Build/extraction bị chặn hoặc workflow chỉ checkout một phần | Kiểm checkout, submodule, build context |
| Database không mở trên CLI hiện tại | Tương thích database/tool version | Dùng CLI tương thích hoặc nâng cấp theo quy trình |
| Report rỗng sau job bị cancel | Output file tạo trước khi phân tích hoàn tất | Kiểm execution status và run logs |
| Database được reuse nhưng source thay đổi | Cache key không gắn source identity | Tạo database mới hoặc chứng minh quy trình reuse hợp lệ |

### 16.2. Phân biệt ba nhóm lỗi

**Lỗi source/build/extraction**

- Checkout sai revision.
- Source root sai hoặc module thiếu.
- Build command không chạy/không compile đúng source.
- Extractor không nhận diện ngôn ngữ hoặc framework.

**Lỗi query/analysis**

- Query pack không resolve được.
- Query suite không chứa rule cần thiết.
- Query lỗi, timeout hoặc không tương thích.
- Custom model không được nạp.

**Lỗi kết quả/provenance**

- SARIF gắn nhầm commit.
- Report upload trễ hoặc overwrite kết quả mới.
- Fingerprint/normalization không khớp.
- Artifact digest không liên hệ được với source.

Sửa đúng nhóm sẽ tiết kiệm thời gian. Không nâng severity hoặc thay query pack để xử lý lỗi checkout; cũng không tạo lại database nếu vấn đề thực ra chỉ nằm ở SARIF upload mapping.

### 16.3. Khi query trả 0 findings

Hãy kiểm tra theo thứ tự:

1. CLI và query command có exit status thành công không?
2. Query pack/suite thực sự chứa các query bắt buộc không?
3. Database đúng language và đã hoàn tất không?
4. Source root và module inventory có đúng không?
5. Positive fixture trong cùng ngôn ngữ có được query phát hiện không?
6. Commit SHA và build profile có khớp mục tiêu không?
7. Query có loại trừ file/module hoặc giới hạn scope không?

Nếu không xác minh được các điều kiện bắt buộc, kết luận là **không đủ bằng chứng**, không phải “database sạch”.

## 17. Đọc finding CodeQL và liên hệ với database

### 17.1. Từ rule ID tới source/sink

Khi một query CodeQL báo finding, reviewer nên thu thập:

- Rule/query ID và query pack version.
- Message, severity/precision và metadata/CWE nếu có.
- Primary location và related locations.
- Code flow/source/sink path nếu query cung cấp.
- Database ID và source commit/tree.
- Language/module/build scope.
- Trạng thái triage và test xác minh.

Một finding có thể được diễn giải:

```text
Finding:
  query: SQL injection query
  source: HTTP parameter
  propagation: Controller -> Service -> Repository
  sink: SQL query construction/execution
  database: DB-B
  source commit: B
  query pack: Q1
```

Đây là mô hình minh họa. Không phải mọi query đều cung cấp source/sink path như nhau; một số query chỉ báo pattern/location hoặc cảnh báo cấu hình. Reviewer cần đọc message và query help tương ứng.

### 17.2. Database đúng không có nghĩa finding chắc chắn exploitable

Một database được tạo đúng commit chỉ chứng minh **đầu vào phân tích có provenance tốt hơn**. Vẫn cần đánh giá:

- Source có thực sự do attacker kiểm soát không?
- Sink có thực thi trên đường reachable không?
- Có parameter binding/encoding/authorization phù hợp không?
- Có condition hoặc feature flag khiến code không chạy?
- Query model có đúng với API/framework nội bộ không?
- Finding có thuộc code test/generated/dead code ngoài runtime scope không?

Kết luận có thể là confirmed, suspected, false positive, not applicable hoặc cần điều tra. **Source provenance và finding confidence là hai chiều khác nhau.**

### 17.3. Xác minh SQL injection bằng integration test

Nếu CodeQL báo đường từ HTTP keyword tới SQL string:

1. Dùng database test cô lập và fixture có title hợp lệ chứa dấu nháy đơn.
2. Kiểm tra repository dùng parameter binding cho giá trị.
3. Kiểm tra owner/tenant filter lấy từ principal tin cậy.
4. Xác nhận query trả đúng bản ghi mong đợi, không mở rộng phạm vi truy cập.
5. Chạy regression test trên commit đã sửa.

Ví dụ assertion:

```java
@Test
void quotedTitleIsTreatedAsDataAndOwnerScopeIsPreserved() {
    List<SubmissionView> forB =
        repository.searchSafe("studentB", "O'Reilly Notes");
    List<SubmissionView> forA =
        repository.searchSafe("studentA", "O'Reilly Notes");

    assertThat(forB).extracting(SubmissionView::id)
        .containsExactly(102L);
    assertThat(forA).isEmpty();
}
```

Đây là ví dụ test cho repository đã chuẩn bị fixture. CodeQL giúp định vị luồng mã; integration test chứng minh hành vi theo dữ liệu và policy. Nếu finding đã được xác minh, không đóng chỉ vì một query mới không còn match.

## 18. Phân biệt CodeQL với Semgrep và DAST trong cùng quy trình

### 18.1. Vai trò bổ trợ

| Kỹ thuật | Input chính | Bằng chứng tạo ra | Giới hạn |
| --- | --- | --- | --- |
| **CodeQL** | Database facts được trích xuất từ source/build | Query results, dataflow/path, SARIF | Phụ thuộc extractor/build/query/model |
| **Semgrep** | Source code và ruleset | Pattern/taint findings theo rule/engine | Pattern/model coverage có giới hạn |
| **OWASP ZAP** | HTTP app đang chạy | Request/response, alerts, runtime behavior | Chỉ kiểm route/role/state được exercise |
| **Integration tests** | Application + fixture/dependencies | Assertions về nghiệp vụ và hậu điều kiện | Cần thiết kế scenario đúng |

### 18.2. Khi nào nên dùng thêm Semgrep?

- Cần feedback nhanh trên một pattern code đơn giản.
- Muốn viết rule review nhỏ cho một API nội bộ.
- Cần scan source/config mà không cần build phức tạp.
- Muốn kiểm tra một coding convention có liên quan security.

Không coi Semgrep report là thay thế CodeQL database nếu policy yêu cầu truy vấn flow phức tạp xuyên hàm/module. Ngược lại, không cần tạo CodeQL database nặng cho mọi rule pattern đơn giản nếu Semgrep đáp ứng mục tiêu.

### 18.3. Khi nào cần ZAP?

CodeQL database không chứa response HTTP cuối cùng do proxy/gateway tạo. Nếu cần xác minh:

- CSP/header hiệu lực sau reverse proxy.
- Authentication/session và role trên route thật.
- BOLA/IDOR với hai danh tính.
- Error response hoặc redirect.
- XSS trong browser context.

thì cần API/browser tests hoặc ZAP trên staging được phép. **ZAP không thể xác nhận source snapshot mà database CodeQL đã phân tích**; cần liên kết deployment/build digest và source commit qua provenance.

### 18.4. Một chuỗi bằng chứng xuyên suốt

```text
Git commit / source tree
  -> CodeQL database
  -> Query pack + SARIF
  -> Finding triage
  -> Fix commit
  -> New CodeQL database + retest
  -> Build artifact digest
  -> Staging deployment
  -> API / ZAP verification
  -> Finding closure with evidence
```

Chuỗi này cho phép trả lời ba câu hỏi khác nhau: **mã nào đã được phân tích**, **query nào đã chạy**, và **bản ứng dụng nào đã được kiểm tra khi đang chạy**.

## 19. Ví dụ CI/CD: tạo database và giữ manifest

### 19.1. Pseudocode cho workflow

```text
1. Checkout the exact commit required by policy.
2. Record:
     repository ID
     checked-out commit SHA and tree SHA
     working-tree status
     submodule revisions
3. Provision a pinned CodeQL CLI/toolchain.
4. Create database for the required language and source root.
5. Run the approved build/extraction process.
6. Validate database finalization and required module coverage.
7. Analyze with a pinned query pack and suite.
8. Validate SARIF schema and run metadata.
9. Create a manifest linking:
     commit -> database -> query pack -> SARIF
10. Upload results against the matching source revision.
11. Store sanitized logs and provenance for audit.
```

### 19.2. Trạng thái quality gate theo evidence

| Điều kiện | Kết quả phù hợp |
| --- | --- |
| Database tạo thành công, query hoàn tất, đúng SHA/scope, không có blocker đã xác minh | Có thể PASS trong scope |
| Build/extraction lỗi hoặc thiếu module bắt buộc | INCONCLUSIVE |
| Query pack resolve lỗi hoặc query không hoàn tất | INCONCLUSIVE |
| Database thuộc commit cũ | INCONCLUSIVE |
| Finding P1 đã xác minh trong source đúng revision | FAIL |
| SARIF có kết quả nhưng thiếu database/query provenance | INCONCLUSIVE |
| Không có finding nhưng positive fixture không được phát hiện | INCONCLUSIVE cho chất lượng query/ruleset |
| ZAP staging xác nhận hành vi trái policy dù CodeQL sạch | FAIL theo policy runtime |

Một confirmed blocker vẫn là FAIL ngay cả khi một scanner khác lỗi; giữ cả **finding** và **coverage gap** trong báo cáo. Nếu không có blocker nhưng bằng chứng bắt buộc thiếu, không được PASS.

### 19.3. Artifact retention

Giữ database và SARIF có ích cho audit, tái phân tích và điều tra. Tuy nhiên:

- Giới hạn quyền truy cập vì database/report có thể chứa source-derived information.
- Đặt retention theo policy; không lưu vô hạn chỉ vì dung lượng còn.
- Gắn checksum/digest và provenance.
- Không chạy script hoặc binary lấy từ artifact của PR trong job đặc quyền.
- Nếu database được bundle/chuyển giữa jobs, kiểm tra tính toàn vẹn và source identity.
- Tách dữ liệu từ runner LOW TRUST khỏi trusted release artifacts.

## 20. Case study: finding SQL injection giữa commit A và commit B

### 20.1. Lượt chạy ở commit A

Repository API tìm kiếm bài nộp có code:

```java
List<SubmissionView> searchUnsafe(String owner, String keyword) {
    String sql =
        "SELECT id, title FROM submissions WHERE owner = ? " +
        "AND title LIKE '%" + keyword + "%'";
    return jdbc.query(sql, mapper, owner);
}
```

Nhóm tạo database `DB-A` từ source tree A, build Maven module API và chạy Java query pack `Q1`. CodeQL báo một đường dữ liệu nghi vấn từ input tới SQL query construction. Report ghi:

```yaml
source:
  commit_sha: "A"
database_id: "DB-A"
language: "java-kotlin"
build:
  module: "learning-api"
  status: "completed"
query:
  pack: "codeql/java-queries"
  version: "Q1"
result:
  sarif: "SARIF-A"
  status: "completed"
```

Đây là **hồ sơ minh họa**. Triage cần xác minh input source, SQL sink, owner scope và khả năng reachable trước khi phân loại confirmed.

### 20.2. Commit B sửa code

Nhóm thay bằng parameter binding:

```java
List<SubmissionView> searchSafe(String owner, String keyword) {
    String sql = """
        SELECT id, title
        FROM submissions
        WHERE owner = ? AND title LIKE ?
        """;
    return jdbc.query(sql, mapper, owner, "%" + keyword + "%");
}
```

Commit B không làm DB-A thay đổi. Để xác minh:

1. Checkout sạch commit B.
2. Ghi commit/tree SHA B và build metadata.
3. Tạo database mới `DB-B` từ B.
4. Kiểm tra extraction/module coverage.
5. Chạy đúng query pack Q1 (hoặc ghi rõ nếu nâng version).
6. Tạo SARIF-B gắn với DB-B và B.
7. Chạy integration test với title chứa dấu nháy đơn và owner scope.

### 20.3. Một sai lầm phổ biến

Workflow chỉ checkout B rồi upload lại `SARIF-A`. Dashboard có thể hiển thị alert cũ trên source B, khiến nhóm tưởng B vẫn lỗi hoặc tưởng scanner đã chạy lại. **Upload lại report không phải retest**; phải tạo evidence mới từ database tương ứng.

Một sai lầm khác là tạo DB-B nhưng report manifest vẫn ghi commit A. Điều này phá provenance dù query đã chạy trên code mới.

### 20.4. Quyết định đóng finding

Finding chỉ có thể tiến tới verified khi:

- Root cause được sửa bằng parameter binding và owner scope đáng tin.
- DB-B được tạo từ đúng commit B với build/extraction đầy đủ.
- Query pack và report được liên kết đúng.
- Regression test positive/negative pass.
- Artifact/deployment cần xác minh thực sự được build từ B.
- Nếu finding ảnh hưởng runtime, API/DAST retest trên staging đúng digest hoàn tất.

Nếu CodeQL không còn alert nhưng database B thiếu module hoặc query suite bị đổi, trạng thái là **chưa đủ bằng chứng**. Không đóng finding dựa trên dashboard xanh đơn lẻ.

## 21. Bài tập thực hành và đáp án định hướng

### Bài 1 – Cùng branch, database khác nhau

Branch `main` ban đầu ở commit A. Sau khi merge commit B, nhóm chạy query trên database được tạo từ A nhưng report ghi branch `main`.

**Câu hỏi:** có thể dùng report này làm bằng chứng cho B không?

**Đáp án:** Không. Branch name đã di chuyển; database vẫn đại diện source snapshot A. Tạo database từ B, ghi commit/tree SHA và liên kết SARIF mới với B.

### Bài 2 – Dirty working tree

Runner checkout commit A, sau đó một script sửa file Service trước khi CodeQL extraction. Manifest chỉ ghi `commit=A` và `working_tree_clean=true` vì không kiểm tra lại trạng thái.

**Đáp án:** Provenance sai. Database có thể phản ánh file đã sửa. Kiểm tra working tree trước extraction; nếu thay đổi được phép thì định danh patch và ghi `dirty=true`, nếu không thì tạo checkout sạch.

### Bài 3 – Build thành công một module

Monorepo có `api-service` và `admin-service`. Build command chỉ compile `api-service` nhưng policy yêu cầu cả hai. Database được tạo thành công và query không có findings.

**Đáp án:** Coverage không đủ, kết quả **INCONCLUSIVE** cho policy toàn repository. Bổ sung build/extraction module còn thiếu hoặc điều chỉnh scope bằng quyết định được duyệt.

### Bài 4 – Query pack vừa được nâng cấp

CodeQL CLI và query pack đều được nâng version cùng lúc với commit mới. Số alert giảm từ 20 xuống 12.

**Đáp án:** Không thể quy cả 8 finding biến mất cho code change. Giữ source/DB hoặc query version cố định để chạy so sánh có kiểm soát; ghi phiên bản extractor/CLI/pack.

### Bài 5 – SARIF gắn nhầm revision

Database tạo từ PR head H1. Trong lúc query chạy, PR được push H2. Job upload SARIF sau đó nhưng gắn với H2.

**Đáp án:** Report không đại diện H2. Ghi run ID và SHA H1; yêu cầu scan mới cho H2 và không cho kết quả cũ thỏa required check của H2.

### Bài 6 – Database đúng nhưng finding chưa chắc exploitable

CodeQL báo source-to-sink trong method không được gọi ở cấu hình runtime. Database được xác nhận đúng commit.

**Đáp án:** Source provenance tốt không tự xác nhận exploitability. Review call graph, build profile, feature flags, runtime reachability và policy; phân loại confirmed/suspected/FP theo bằng chứng.

### Bài 7 – Database tồn tại sau build lỗi

Lệnh tạo database bị timeout nhưng thư mục database vẫn xuất hiện. Query chạy được và trả 0 findings.

**Đáp án:** Không được PASS chỉ vì query chạy. Kiểm tra extraction/finalization, build log, module coverage và positive fixture. Nếu chưa đủ, báo **INCONCLUSIVE**.

### Bài 8 – Dùng report cũ sau khi fix

Commit B sửa SQL injection. Workflow chỉ upload lại SARIF-A tạo từ commit A.

**Đáp án:** Chưa retest. Tạo DB-B từ B, chạy query và xuất SARIF-B; chạy integration test và xác minh artifact/deployment nếu cần.

### Bài 9 – PR merge SHA khác head SHA

Workflow mặc định checkout merge ref của PR. Manifest chỉ ghi head SHA, trong khi database được tạo từ merge commit.

**Đáp án:** Manifest không mô tả đầy đủ source thực tế. Ghi cả checked-out SHA, head SHA và base SHA; nêu rõ policy phân tích merge result hay PR head.

### Bài 10 – CodeQL không thấy dependency CVE

Một thư viện runtime có CVE, nhưng CodeQL database chỉ chứa source của ứng dụng và query không báo.

**Đáp án:** Đây là phạm vi SCA/dependency analysis. Kiểm dependency manifest, SBOM và advisory bằng công cụ SCA; không kết luận CodeQL đã xác nhận dependency an toàn.

### Bài 11 – Database của Java được dùng cho frontend

Monorepo có Java API và TypeScript frontend. Nhóm chỉ tạo database Java rồi ghi `repository_scan=complete`.

**Đáp án:** Không đúng nếu frontend thuộc policy bắt buộc. Tạo database/analysis cho language phù hợp, ghi language/module coverage riêng.

### Bài 12 – CodeQL sạch, ZAP phát hiện BOLA

CodeQL không báo finding; ZAP/API test với Student A và B xác nhận A đọc được dữ liệu của B.

**Đáp án:** Runtime violation đã xác minh vẫn là **FAIL** theo policy. CodeQL không tự chứng minh business authorization; giữ evidence từ DAST/API test và sửa root cause.

## 22. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Source snapshot** | Nội dung mã nguồn cụ thể được dùng cho extraction |
| **Commit SHA** | Định danh commit Git |
| **Tree SHA** | Định danh cây nội dung file của commit |
| **Working tree** | Trạng thái file đang checkout, có thể dirty |
| **Extractor** | Thành phần phân tích ngôn ngữ và tạo facts cho CodeQL |
| **CodeQL database** | Biểu diễn facts được trích xuất để query |
| **Build mode** | Cách CodeQL phối hợp với build/extraction tùy ngôn ngữ |
| **Query pack** | Bộ query có thể được version và resolve |
| **Query suite** | Tập query được chọn để chạy |
| **SARIF** | Định dạng trao đổi kết quả phân tích tĩnh |
| **Fingerprint** | Dấu nhận diện finding để hỗ trợ theo dõi qua lần scan |
| **Provenance** | Bằng chứng nguồn gốc và chuỗi tạo ra database/report/artifact |
| **Stale database** | Database không còn đại diện revision/scope cần phân tích |
| **Coverage gap** | Phần source/module/route hoặc điều kiện bắt buộc chưa được kiểm |
| **Artifact digest** | Hash định danh bytes của artifact |
| **Baseline** | Kết quả tham chiếu dùng để so sánh với lần chạy mới |

## 23. Checklist trước khi dùng CodeQL database làm bằng chứng

- [ ] Repository/project và source root được định danh rõ.
- [ ] Commit SHA và tree SHA được ghi tại thời điểm checkout.
- [ ] Working tree sạch hoặc mọi patch chưa commit đã được định danh và phê duyệt.
- [ ] Submodule revisions, generated source và dependency/build inputs quan trọng được ghi.
- [ ] CodeQL language identifier phù hợp với ngôn ngữ thực tế và CLI đã cài.
- [ ] CodeQL CLI và extractor version được lưu trong manifest.
- [ ] Build command/profile/JDK/Maven/Gradle version được ghi và phù hợp.
- [ ] Các module/source sets bắt buộc đã thực sự được build/extract.
- [ ] Build/extraction hoàn tất; database đã ở trạng thái hợp lệ/finalized theo workflow.
- [ ] Không coi việc database directory tồn tại là bằng chứng extraction hoàn tất.
- [ ] Query pack ID/version và query suite được pin hoặc ghi rõ.
- [ ] Query execution hoàn tất; lỗi/timeout không bị chuyển thành report rỗng.
- [ ] SARIF được liên kết với đúng database, query run và source revision.
- [ ] Artifact URI/line locations được đối chiếu với source checkout tương ứng.
- [ ] Fingerprint không bị dùng thay commit SHA hoặc canonical finding ID.
- [ ] Baseline/current có cùng language/module/build/query scope hoặc khác biệt được giải thích.
- [ ] Không tái sử dụng database từ commit cũ chỉ vì branch name giống nhau.
- [ ] PR head SHA, base SHA, merge SHA và checked-out SHA được phân biệt khi cần.
- [ ] CodeQL build từ PR chưa tin cậy chạy trong runner không secrets và không có deploy/OIDC privilege.
- [ ] Artifact/report từ job LOW TRUST được parse/validate như dữ liệu, không thực thi.
- [ ] Report và manifest không chứa secret, token, private key hoặc dữ liệu học viên thật.
- [ ] Finding được triage theo source, sink, flow, reachability và policy.
- [ ] False positive có bằng chứng; coverage gap không bị gọi là false positive.
- [ ] Khi sửa finding, database mới được tạo từ đúng commit sau sửa.
- [ ] Regression/integration test xác minh hành vi; ZAP/API test được dùng khi cần runtime evidence.
- [ ] Artifact digest và deployment được liên kết với source commit khi đóng finding production.
- [ ] Báo cáo nêu rõ phạm vi đã phân tích và phần chưa được bao phủ.

**Ghi nhớ:** CodeQL database không phải một nhãn “scan thành công”; nó là **mô hình facts được tạo từ một source snapshot và một quy trình extraction/build cụ thể**. Muốn kết quả có giá trị, phải biết database được tạo từ commit/tree nào, module/language nào, extractor/build nào và query pack/version nào. SARIF phải truy ngược được về database và source revision tương ứng. Khi source thay đổi, tạo database phù hợp; khi query thay đổi, ghi nhận query version; khi ứng dụng đã deploy, liên hệ source với artifact digest và bổ sung kiểm thử runtime. Chuỗi provenance rõ ràng giúp phân biệt finding thực sự đã được sửa với một kết quả cũ, thiếu coverage hoặc gắn nhầm phiên bản mã nguồn.
