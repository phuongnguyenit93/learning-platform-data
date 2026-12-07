# Chẩn đoán thiếu mã, lỗi build và dữ liệu trích xuất không đầy đủ

## 1. Vấn đề: pipeline CodeQL xanh nhưng module quan trọng không được kiểm tra

Một hệ thống đặt hàng có bốn thành phần: API **Java/Spring Boot**, worker **Kotlin**, giao diện **TypeScript** và thư viện xử lý tệp **C++**. Pipeline CodeQL đã tạo SARIF thành công, không có cảnh báo High và trả exit code 0. Tuy nhiên:

- CodeQL Java chạy với `build-mode: none`, còn lớp `ImportAuthorization.kt` nằm trong worker Kotlin.
- Autobuild chỉ chọn một project Gradle nên module xử lý hóa đơn không được biên dịch.
- C++ compile thành công **trong container khác**, ngoài phạm vi CodeQL theo dõi.
- Thư mục TypeScript ở một package con nằm ngoài source root đã cấu hình.
- Dashboard chỉ hiển thị **0 findings**, không hiển thị những file, module hoặc language bị bỏ qua.

Nếu nhóm dựa vào con số 0 để cho phát hành, họ đã bỏ qua một câu hỏi quan trọng hơn: **scanner có thực sự nhìn thấy đoạn mã cần kiểm tra hay không?**

**Thông điệp trung tâm:** Với CodeQL, phải tách **khả năng tạo database**, **độ đầy đủ của extraction**, **việc chạy query** và **việc xuất báo cáo**. Một pipeline thành công về mặt kỹ thuật không tự chứng minh rằng mọi mã thuộc phạm vi đều được phân tích.

Bài thuộc chương **SAST với CodeQL**, trong module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, người học phân biệt **SAST** và **DAST**, dùng **Semgrep, CodeQL và OWASP ZAP**, đọc và xác minh findings, xử lý false positive và đưa kiểm tra vào CI/CD. Chủ đề trực tiếp của bài là **chẩn đoán thiếu mã, lỗi build và dữ liệu trích xuất không đầy đủ** — khôi phục bằng chứng quét có giá trị thay vì “sửa” bằng cách tắt lỗi.

### Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Nhận diện các loại lỗi: source discovery, build/tracing, dependency, extraction, database, query và SARIF upload.
2. Đọc CodeQL logs, file coverage/diagnostics và đối chiếu với inventory module/language thực.
3. Chẩn đoán thông báo **`No source code was seen during the build`** theo nguyên nhân thay vì thử lại vô điều kiện.
4. Giải thích tình trạng Java đã được quét nhưng Kotlin bị bỏ sót khi dùng `none`.
5. Xác định tác động của Gradle/Maven cache, build target, compiler không được nhận dạng và container/remote execution.
6. Phân tích những trường hợp database có dữ liệu nhưng thiếu file quan trọng, dependency hoặc generated source.
7. Tạo quy trình tái hiện tối thiểu bằng CodeQL CLI và GitHub Actions có quyền tối thiểu.
8. Sử dụng positive/negative controls và critical-file coverage checks để xác minh bản sửa.
9. Phân biệt **NOT_COVERED**, **EXTRACTION_FAILED**, **QUERY_FAILED**, **REPORT_UPLOAD_FAILED** với finding bảo mật đã xác minh.
10. Đưa gate, evidence và hướng xử lý vào quy trình CI/CD mà không tiết lộ mã nguồn hoặc secrets.

**Phạm vi:** Các tình huống, tên repository, ID, logs và dữ liệu test trong bài là **giả định**. Ví dụ lệnh chưa được chạy trên project người học; hãy kiểm tra `codeql version` và `--help` của release đã pin. CodeQL CLI có điều kiện sử dụng theo loại repository/entitlement; xác minh giấy phép phù hợp trước khi quét source thương mại. Không dùng credential production hoặc chạy build scripts chưa tin cậy trên runner đặc quyền.

## 2. Mô hình nguyên nhân gốc: mất mã ở tầng nào?

```mermaid
flowchart LR
    A["Commit, checkout, submodules"] --> B["Source root + language discovery"]
    B --> C["Dependencies, generators, build variants"]
    C --> D["Build / CodeQL extraction"]
    D --> E[("Database + source archive")]
    E --> F["Queries + data-flow models"]
    F --> G["SARIF + upload + dashboard"]
    G --> H["Triage, verify, CI quality gate"]
```

Một file có thể “biến mất” ở nhiều vị trí:

- **Trước extraction:** chưa checkout, source root sai, generated code chưa có, language matrix bỏ sót.
- **Khi build:** module không compile, cache bỏ qua compiler, build script lỗi, compiler chạy ngoài tracer.
- **Khi extraction:** extractor không nhận dạng lời gọi compiler, source lỗi cú pháp hoặc các file phát warning/error.
- **Trong database:** có một phần facts, nhưng thiếu file/AST hoặc cấu trúc phụ thuộc cần cho query.
- **Khi query:** query pack/ruleset không có loại check dự kiến, model chưa phù hợp, query timeout.
- **Khi reporting:** SARIF không sinh đúng, upload bị từ chối, dashboard đang hiển thị run khác.

**Không dùng việc dashboard không hiển thị alert để xác định tầng nào lỗi.** Điều tra phải bắt đầu từ **run identity và scope**.

### 2.1. “Thiếu mã” không đồng nghĩa “không có source”

| Tình huống | Nhãn điều tra | Ví dụ |
|---|---|---|
| Không có source của language dự kiến | `SOURCE_NOT_FOUND` | Thư mục `worker/` không được checkout. |
| Có source nhưng build không đi qua | `BUILD_TARGET_MISSING` | Gradle chỉ chạy `:api:classes`. |
| Build chạy nhưng extractor không thấy | `TRACING_NOT_OBSERVED` | Compiler trong Docker container khác. |
| Có một phần database | `PARTIAL_EXTRACTION` | Java được phân tích, Kotlin bị bỏ. |
| File đã trích xuất, nhưng thiếu models | `ANALYSIS_MODEL_GAP` | Custom sanitizer/source model chưa khai báo. |
| Query không chạy | `QUERY_FAILED` | Query pack không resolve. |
| Upload lỗi | `REPORT_UPLOAD_FAILED` | SARIF hợp lệ nhưng API trả 403. |

Các nhãn trên là **quy ước minh họa cho runbook nội bộ**, không phải trạng thái chuẩn của CodeQL.

## 3. Thu thập bằng chứng trước khi chỉnh build

Không nên bắt đầu bằng “cứ thêm clean và chạy lại”. Đầu tiên phải xác định **lần chạy nào đã được đánh giá**.

| Thuộc tính | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
| Repository/revision | `orders-demo` / commit `abc123...` | CodeQL có đang quét đúng mã sẽ release? |
| Workflow run | `codeql-run-008` | Liên kết logs/SARIF/artifacts. |
| Language | `java-kotlin`, `javascript-typescript` | Language cần quét có trong matrix? |
| Tool versions | CLI, CodeQL Action SHA, query pack | Tránh dùng docs/features không đúng bản. |
| Build mode | `none` / `autobuild` / `manual` | Điều kiện CodeQL quan sát mã. |
| Source root | Checkout root hay subfolder | Có bỏ mất module không? |
| Build command | `./gradlew ...`, `mvn ...` | Có gọi compiler thật không? |
| Runner/container | OS, image digest, JDK/SDK | Toolchain và tracing boundary. |
| Input modules | API, worker, web, native | “Expected code” là gì? |
| Extraction diagnostics | Warning/error và số file | Tín hiệu thiếu coverage. |
| Query/SARIF | Query suite, analyze exit, upload status | Lỗi phân tích hay lỗi hiển thị? |

### 3.1. Phiếu sự cố tối thiểu

```yaml
# Dữ liệu triage giả định, không phải cấu hình CodeQL.
incident:
  id: CODEQL-EXTRACTION-008
  repository: example/orders-monorepo
  revision: "<full-commit-id>"
  expected:
    languages: [java-kotlin, javascript-typescript, c-cpp]
    critical_modules: [orders-service, import-worker, web, native-filter]
  actual:
    status: "PARTIAL_EXTRACTION"
    symptom: "Kotlin worker absent; C++ compiler not observed"
    warnings: ["Kotlin skipped in none mode"]
  investigation:
    source_root: "<verified-source-root>"
    build_mode: "<per-language-mode>"
    build_command: "<redacted-command>"
    run_id: "<CI-run-id>"
  owner: team-devsecops
  next_action: "reproduce in isolated runner"
```

Không đưa cookie, access token, private registry password hoặc raw source chưa được cấp quyền vào hồ sơ.

## 4. Chẩn đoán theo thứ tự, không theo độ ồn của log

Trong tình huống có nhiều lỗi, ưu tiên một chuỗi xác minh:

1. **Đúng phiên bản mã:** commit/branch/PR build có khớp?
2. **Đúng language:** extractor được hỗ trợ và được chọn chưa?
3. **Đúng scope:** source root, module, path filters, generated sources?
4. **Đúng build mode:** ngôn ngữ có cần build để trích xuất không?
5. **Compiler đã chạy thật:** lệnh compile có bị cache/skip hoặc chạy ở nơi khác?
6. **CodeQL có quan sát compiler:** build trong tracing boundary?
7. **Database đủ dữ liệu:** diagnostics và file coverage có phù hợp inventory?
8. **Queries đã chạy:** đúng pack/suite, không query errors?
9. **SARIF đã được xuất/upload:** report có đúng run/category?
10. **Known controls:** case có finding mong đợi được phát hiện, case an toàn không bị báo sai?

Nếu bước 1–7 chưa đạt, việc chỉnh query severity hay ruleset thường **không xử lý nguyên nhân gốc**.

### 4.1. Một câu hỏi phân nhánh hữu ích

> “File bị thiếu có **tồn tại trong workspace** của job CodeQL không?”

Nếu **không**, quay về checkout/source generation/source root. Nếu **có**, tiếp tục hỏi file được **biên dịch/trích xuất** không; đừng vội quy lỗi cho query.

## 5. Bản đồ các kênh quan sát CodeQL

Các nguồn có thể dùng để đánh giá độ đầy đủ:

| Nguồn | Có thể cho thấy | Giới hạn |
|---|---|---|
| Checkout/CI logs | Commit, folders, submodules, build scripts. | Chưa chứng minh extractor thấy source. |
| Compiler/build logs | Modules/tasks/targets đã chạy, lỗi. | Build SUCCESS có thể chạy ngoài CodeQL tracer. |
| CodeQL create/init/analyze logs | Language, mode, errors, warnings, process timing. | Có thể thiếu chi tiết nếu verbosity thấp. |
| GitHub code scanning tool-status/logs | Coverage by language, files, extraction warnings/errors khi được hỗ trợ. | Tùy GitHub setup/version, không thay so với manifest source. |
| CodeQL database/source archive | Snapshot source liên quan đến database. | **File trong archive không luôn đồng nghĩa AST/tracing đầy đủ**; phải kết hợp diagnostics. |
| SARIF | Query results và một số diagnostics. | 0 result không chứng minh 0 lỗi hay full coverage. |
| Custom source manifest | Critical files/modules phải phân tích. | Do team tự duy trì, cần tránh manifest lỗi thời. |
| Known-positive test corpus | Có thật sự thấy pattern/flow đã biết? | Chỉ kiểm tra loại lỗ hổng/mẫu được thiết kế. |

Theo tài liệu GitHub, **extraction diagnostics** thường cho thấy số file thành công, file có errors/warnings. **Các số đo này chỉ bao gồm file đã được scanner nhìn thấy**; chúng không tự chỉ ra mọi file bị bỏ **trước khi extraction**.

## 6. Phân biệt lỗi nặng và warning cục bộ

Không phải mọi extractor warning đều làm database vô giá trị. GitHub lưu ý **một số lỗi extractor ít và cục bộ** có thể không ảnh hưởng đáng kể tới kết quả tổng thể. Tuy nhiên, nếu lỗi xuất hiện ở phần lớn file hoặc **đúng file nhạy cảm** như `AuthorizationService.java`, impact có thể lớn.

### 6.1. Ma trận đánh giá tác động

| Triệu chứng | Mức ảnh hưởng gợi ý | Điều tra cần làm |
|---|---|---|
| Database rỗng, create failed | **Block**. | Không có source để phân tích. |
| Kotlin bị bỏ khi module quan trọng viết Kotlin | **Block/coverage gap trọng yếu**. | Chuyển build mode và verify. |
| 2 file test không trọng yếu bị warning trên 1.000 file | Triage theo policy. | Xem nội dung errors và mục tiêu. |
| `AuthFilter` bị extraction error | **Block hoặc review ưu tiên cao**. | Sửa lỗi, chứng minh critical path có dữ liệu. |
| Generated API middleware thiếu toàn bộ | **Risk-based review**. | Xác nhận code có chạy ở release và coverage thay thế. |
| Query pack lỗi, database vẫn đầy | **Query gate fail**. | Sửa pack/CLI dependency. |
| Upload SARIF lỗi nhưng local results hợp lệ | **Reporting gate fail**. | Khôi phục publishing, không gọi scan 0 alert. |

Không nên đặt một tỷ lệ “dưới 5% errors là PASS” cho mọi dự án: thiếu **1 file auth** có thể quan trọng hơn 100 file DTO.

## 7. Tiền kiểm tra CLI và môi trường thực thi

Trên runner đã cài CodeQL và có quyền sử dụng tương ứng:

```bash
# Các lệnh chỉ đọc thông tin công cụ; không tạo database.
codeql version
codeql resolve languages
codeql resolve packs
codeql database create --help
codeql database analyze --help
codeql database bundle --help
```

**Đừng suy availability từ một blog về phiên bản mới.** Lệnh và build mode hợp lệ có thể khác giữa GitHub Actions default setup, CodeQL CLI và CodeQL Enterprise Server được pin.

### 7.1. Điều kiện môi trường cần ghi

- OS và container image digest, kiến trúc CPU, libc.
- JDK, Kotlin compiler/Gradle wrapper, Maven, CMake, MSVC, .NET SDK, Go.
- Private registry/proxy/CA trust và quyền truy cập đọc tối thiểu.
- Available disk/RAM/CPU và timeout.
- Repo root, working directory và mount path.
- Quyền ghi thư mục database và nơi xuất reports.
- Compiler/daemon có chạy trong cùng môi trường với CodeQL tracer hay không.

### 7.2. Không cần quyền production để phân tích SAST

CodeQL SAST chỉ cần source, build dependencies và query packs thích hợp. Không đưa token Admin của ứng dụng staging hoặc SSH key production vào job trích xuất. Nếu build scripts từ PR có thể thực thi code, coi đó là **untrusted code execution** và chạy trên runner cô lập.

## 8. Lỗi: không tìm được mã nguồn ngay từ bước checkout

Một số nguyên nhân không nằm trong CodeQL:

- Workflow checkout sai commit/revision.
- Sparse checkout chỉ lấy thư mục `api` mà bỏ `worker`.
- Git submodule chưa được fetch.
- Git LFS pointers tồn tại nhưng nội dung file chưa được tải theo policy.
- Build sinh source nhưng bước generator không chạy.
- Artifact source được tạo ở job khác nhưng không được download/verify.
- Monorepo mapping sai path.
- File được tạo ở nơi ngoài working tree mà source-root không bao phủ.

### 8.1. Chẩn đoán bằng hai manifest

Tạo **expected source manifest** từ inventory của service, gồm những đường dẫn quan trọng và nhóm language. So sánh với danh sách file thực có trong **workspace của job**, không dựa vào máy developer.

```text
Expected:
  orders-service/src/main/java/.../OrderController.java
  orders-service/src/main/java/.../OrderService.java
  import-worker/src/main/kotlin/.../ImportPolicy.kt
  web/src/security/session.ts

Observed in CI checkout:
  OrderController.java   PRESENT
  OrderService.java      PRESENT
  ImportPolicy.kt        MISSING
  session.ts             PRESENT

=> Tập trung checkout/submodule/generation/paths trước.
```

**Không cần in nội dung source vào CI log**; chỉ log path đã được phê duyệt, trạng thái tồn tại và hash khi phù hợp.

## 9. Source root, path filters và tập mã mà CodeQL nhìn thấy

Một database được tạo ở checkout root khác với database trích xuất từ một subfolder. Giả sử:

```text
orders-monorepo/
  api/
    pom.xml
    src/main/java/...
  worker/
    build.gradle.kts
    src/main/kotlin/...
  web/
    src/...
  native/
    CMakeLists.txt
    src/...
```

Nếu CodeQL tạo database Java từ `api/`, Kotlin worker ngoài source root có thể không được đưa vào phạm vi. Nếu configuration `paths`/`paths-ignore` loại `worker/**`, cả khi build module worker chạy vẫn phải kiểm tra nó có được tính vào reporting hay không.

### 9.1. Tham số CLI

```bash
# Ví dụ: thực thi tại checkout root, DB path mới và tồn tại parent.
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/java-sample \
  --language=java-kotlin \
  --source-root=. \
  --build-mode=none
```

Lệnh dùng `none` chỉ phù hợp để phân tích Java theo điều kiện phiên bản; **Kotlin sẽ không được phân tích**. Trong bài, nó là ví dụ **chẩn đoán phạm vi**, không phải cấu hình được khuyến nghị cho repository có Kotlin.

### 9.2. Không nhầm source archive với bộ mã đã phân tích hoàn toàn

Debug artifact có thể chứa `src.zip` — bản lưu source giúp xem file paths. Điều này rất hữu ích khi tìm **nhóm file vắng mặt**. Tuy nhiên, cần đối chiếu với **extraction diagnostics** và build trace: source có thể được lưu trong archive nhưng cấu trúc phân tích cho file vẫn thiếu vì extractor error.

## 10. Nhận diện sai ngôn ngữ hoặc thiếu language trong matrix

Tên language mà CodeQL hiểu không luôn là tên folder/extension tùy ý. Ví dụ thường gặp:

| Code | Language identifier thường dùng | Cần kiểm tra |
|---|---|---|
| Java/Kotlin | `java-kotlin` | Java no-build có thể bỏ Kotlin. |
| JS/TS | `javascript-typescript` | Cả JS và TS, source root/packages. |
| C/C++ | `c-cpp` | Compilation units, macros, headers. |
| C# | `csharp` | Solution/project/SDK/targets. |
| Go | `go` | Module/workspace/tags/tests theo extractor. |
| Python | `python` | Python packages, source discovery. |
| Ruby | `ruby` | Source discovery và gems/paths. |
| Swift | `swift` | Xcode/SwiftPM và runner phù hợp. |
| Rust | `rust` | Version/features/target/runner support. |
| GitHub Actions | `actions` | Đây là **ngôn ngữ workflow**, không tự trích xuất Java. |

Có thể dùng aliases tùy CLI; hãy xác nhận bằng `codeql resolve languages`. Nếu language không có extractor trong bundle, không tự nói “0 bugs” mà ghi **LANGUAGE_NOT_CONFIGURED/UNSUPPORTED**.

### 10.1. Phân biệt language tổng hợp và sublanguage coverage

`java-kotlin` là một language identifier chung, nhưng **Java và Kotlin không mặc định có cùng coverage**. Tương tự, code scanning có thể báo chỉ số coverage cho JS/TS hoặc C/C++ riêng theo sublanguage với các version/tích hợp có hỗ trợ. Không dùng tên language trong YAML thay cho evidence extraction.

## 11. Mấu chốt: `none`, `autobuild` và `manual` có giới hạn khác nhau

| Mode | Ý nghĩa | Lỗi phổ biến |
|---|---|---|
| `none` | Trích xuất không cần build theo language/CLI version hỗ trợ. | Thiếu generated code, dependencies, Kotlin. |
| `autobuild` | Tool tự suy cách build theo heuristic. | Chỉ chọn một module/build script trong monorepo. |
| `manual` | Kỹ sư chỉ định compile steps để CodeQL quan sát. | Lệnh chỉ echo, chạy tests thay compile, build outside tracing. |

**Điểm quan trọng về phiên bản:** GitHub Actions default setup có hỗ trợ no-build cho các compiled languages như C/C++, C#, Java và Rust theo cấu hình hiện hành; tài liệu CodeQL CLI `database create` có danh sách option theo CLI release và ngữ cảnh khác. **Không bê bảng “mode supported” của một giao diện sang mọi CLI version**; kiểm tra docs và `--help` cho bản đang chạy.

### 11.1. Đừng chữa lỗi `autobuild` bằng cách tự động chuyển sang `none`

Nếu autobuild không phân tích được project C++ có flags đặc thù, `none` có thể tạo DB nhanh nhưng code preprocess khác production. Nếu Java/Kotlin có worker Kotlin, chuyển sang `none` sẽ **chắc chắn bỏ Kotlin**. Quyết định chuyển mode phải dựa trên **file-level coverage và known controls**.

## 12. Lỗi `No source code was seen during the build`

Theo hướng dẫn chính thức, thông báo này cho biết CodeQL **không ghi nhận được mã analyzable** theo build/extraction đã chọn. Nguyên nhân thường rơi vào sáu nhóm:

1. Repository không có language được hỗ trợ.
2. Language được phát hiện nhưng không có mã analyzable (chỉ headers hoặc config).
3. Compilation thất bại hoặc không chạy đúng lệnh.
4. Cache khiến compiler không được gọi trong lúc CodeQL quan sát.
5. Build không diễn ra **giữa init và analyze** trên GitHub Actions.
6. Compiler/build chạy nhưng không được CodeQL nhận diện hoặc quan sát, chẳng hạn container/remote daemon khác.

Thông báo này không phải một **CodeQL security finding**; nó là **lỗi setup/extraction**.

### 12.1. Không dùng cách sửa giả

```bash
# Không dùng đoạn này để hợp thức hóa DB trống:
codeql database create ../codeql-dbs/broken \
  --language=java-kotlin \
  --command="echo build-done" \
  --skip-empty
```

Lệnh `echo` không compile. Tài liệu CLI nêu `--skip-empty` có thể tạo warning thay cho error khi DB rỗng và **để DB không được finalized**. Nó không hề chứng minh CodeQL đã phân tích mã.

### 12.2. Kết quả CI đúng

```text
SCAN_STATUS: EXTRACTION_FAILED
LANGUAGE: java-kotlin
REASON: no source code observed during build
FINDINGS: NOT_EVALUATED
RELEASE_GATE: BLOCK_OR_REVIEW
```

Đừng hiển thị “0 High” như thể scanner đã phân tích đúng.

## 13. Sơ đồ chẩn đoán nhanh khi không thấy source

```mermaid
flowchart TD
    A["CodeQL no source / too few files"] --> B{"Đúng revision + source-root?"}
    B -- "Không" --> X["Sửa checkout, filters, generated source"]
    B -- "Có" --> C{"Extractor/language đúng?"}
    C -- "Không" --> Y["Pin bundle, language matrix"]
    C -- "Có" --> D{"Mode cần build?"}
    D -- "Không" --> E["Xem source discovery + parser/dep logs"]
    D -- "Có" --> F{"Compiler chạy thật?"}
    F -- "Không" --> G["Fix build, cache, module tasks"]
    F -- "Có" --> H{"Compiler nằm trong tracing boundary?"}
    H -- "Không" --> I["Cùng container hoặc indirect tracing phù hợp"]
    H -- "Có" --> J["Review extractor diagnostics"]
    E --> J
    G --> K["Tạo DB mới"]
    I --> K
    X --> K
    Y --> K
    K --> J
    J --> L{"Critical file coverage + controls đạt?"}
    L -- "Không" --> M["PARTIAL/FAILED; giữ gate"]
    L -- "Có" --> N["Run queries, verify SARIF"]
```

**Nguyên tắc áp dụng:** sửa một nguyên nhân, tạo **database mới** tại đường dẫn tạm mới và so sánh có cấu trúc. Không chỉnh nhiều yếu tố cùng lúc rồi mất khả năng xác định nguyên nhân.

## 14. Java/Kotlin: warning Kotlin chưa được xử lý

Thông điệp điển hình:

```text
Warning: Detected X Kotlin files in your project that
could not be processed without a build.
```

Đây là tình huống CodeQL tạo Java database với `build-mode: none`, trong khi repository có Kotlin. **CodeQL no-build dành cho Java không trích xuất Kotlin**. Nếu module auth, business rules hoặc worker có Kotlin, đây là coverage gap có thể rất nghiêm trọng.

### 14.1. Không được kết luận thế này

- “Database `java-kotlin` đã có nên Kotlin chắc chắn được phân tích.”
- “Không có alerts từ `AuthGuard.kt` nên file không có lỗi.”
- “Chỉ là warning, có thể ignore cho mọi release.”
- “Đổi tên language thành `java` sẽ làm warning biến mất và vấn đề được giải quyết.”

### 14.2. Sửa trên GitHub Actions

Với advanced setup, chọn `autobuild` hoặc `manual` cho `java-kotlin`; nếu default setup giữ `none` từ khi repository chỉ có Java, cần cấu hình lại theo hướng dẫn GitHub để phân tích Kotlin. Nếu autobuild không biên dịch được Kotlin, dùng **manual steps** đã biết chính xác.

### 14.3. Mẫu manual build giả định

```bash
# Chạy từ monorepo root. Các module là ví dụ.
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/java-kotlin-complete \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean :orders-api:classes :import-worker:classes"
```

Không coi lệnh này là “đúng” chỉ vì chạy exit 0. Cần xác minh các task `compileJava`/`compileKotlin` thực sự chạy và CodeQL logs có **sublanguage coverage** hoặc diagnostics phù hợp.

## 15. Gradle: `UP-TO-DATE`, `FROM-CACHE` và compile tasks bị bỏ

Một log trông “đẹp” nhưng nguy hiểm:

```text
> Task :orders-api:compileJava UP-TO-DATE
> Task :import-worker:compileKotlin FROM-CACHE
BUILD SUCCESSFUL in 8s
CodeQL: No source code was seen during the build
```

Đây có thể là **cache/đã compile trước khi CodeQL bắt đầu tracing**. Build thành công nhưng không có compiler invocation mới để extractor quan sát.

### 15.1. Runbook theo thứ tự

1. Xem task graph có chọn đúng modules chưa.
2. Đọc task outcomes: `EXECUTED`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`.
3. Xác minh Gradle wrapper/JDK/Kotlin compiler version.
4. Chạy **CodeQL trước khi compile**.
5. Trong PoC cô lập, cân nhắc `clean`, `--no-build-cache`, `--rerun-tasks` và `--no-daemon` theo Gradle version/policy.
6. Chạy đúng các `classes`/`compileKotlin`/`compileJava` tasks cần thiết.
7. So sánh module/file coverage trước/sau và known-positive test.
8. Khôi phục caching an toàn khi đã hiểu ảnh hưởng, không bắt toàn bộ doanh nghiệp tắt cache vĩnh viễn.

### 15.2. Ví dụ có tracing và tránh cache trong PoC

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/gradle-debug \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon --no-build-cache --rerun-tasks :orders-api:classes :import-worker:classes"
```

**Đây là lệnh chẩn đoán, không phải bắt buộc cho mọi pipeline.** `--rerun-tasks` có thể làm job lâu và phát sinh side effects nếu build custom task không thuần compile. Audit build plugins và chạy trong sandbox.

## 16. Maven: reactor chỉ build một module, dependencies hoặc JDK sai

Với Maven multi-module:

```text
orders-parent/
  pom.xml
  orders-api/
  orders-domain/
  orders-worker/
  orders-import/
```

Nếu autobuilder chỉ chạy `mvn -pl orders-api compile`, module `orders-import` có thể không được biên dịch, dù source vẫn có mặt trong checkout.

### 16.1. Kiểm tra Maven reactor

- Lệnh chạy từ root có `pom.xml` aggregator đúng không?
- `-pl` chọn những module nào? Có cần `-am` cho dependencies không?
- Profile của security-relevant code có bật không?
- `maven.compiler.release` và JDK của runner có tương thích không?
- Maven wrapper/plugin có được pin phiên bản?
- Annotation processors có sinh code cần phân tích?
- Dependency `settings.xml`/private registry có tải được?
- Một child module có bị `SKIPPED` vì reactor fail hay không?

### 16.2. Lệnh PoC giả định

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/maven-debug \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests -pl orders-api,orders-import -am clean compile"
```

Tham số `-DskipTests` thường tránh chạy test nhưng **không tự đảm bảo không có side effects trong build plugins**. Cần đọc build configuration và không cấp database/production credentials.

### 16.3. Khi thiếu private dependencies

Một `401/403` từ package registry hoặc TLS trust error có thể khiến dependency resolution/build thất bại. **Đừng tắt xác minh TLS** hoặc đưa token admin vào CI để “chữa” CodeQL. Dùng scoped read-only credential, mirror/proxy đã phê duyệt và ghi chính xác dependency nào chưa resolve. Nếu chỉ build partial thì báo **PARTIAL/DEPENDENCY_ERROR**.

## 17. C/C++: compiler tracing, build flags và conditional compilation

C/C++ có đặc điểm **header, macro, compile flags, target platform** ảnh hưởng trực tiếp AST được phân tích. Hai builds cùng source có thể có đường mã khác nhau.

### 17.1. Tại sao bị thiếu mã?

- Autobuild chỉ chọn target thứ nhất trong nhiều Makefiles/CMake projects.
- Source code chỉ compile dưới `#ifdef FEATURE_PAYMENTS` nhưng flag bị tắt.
- CodeQL không nhận dạng compiler vendor-specific.
- CMake/Ninja tải sẵn object files từ cache, không có compiler invocation.
- Build chạy trong Docker/remote executor.
- Cross-compiler/sysroot/headers không tồn tại trong runner.
- Các file chỉ là headers; không có translation unit dùng header.
- Build kết thúc sớm ở configure phase, không compile.

### 17.2. Ví dụ manual CMake build

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/native-debug \
  --language=c-cpp \
  --source-root=. \
  --command="cmake -S native -B native/build-codeql -DCMAKE_BUILD_TYPE=Debug && cmake --build native/build-codeql --clean-first --parallel 2"
```

Lệnh mẫu dùng shell hỗ trợ `&&`, cần compiler, CMake và repo path phù hợp. **Không copy vào PowerShell 5.1 như nguyên bản**, vì cú pháp nối lệnh khác. Trong dự án thật cần chọn build config/target phù hợp release, không chỉ mặc định Debug.

### 17.3. Bằng chứng cần giữ

```text
Target: native-filter (expected)
Compiler: clang++ / version captured
Defines: FEATURE_IMPORT=1
Include roots: source + generated headers
Compilation units expected: 42 (fixture inventory)
Observed: 17
Missing: src/import/*.cc and src/parser/*.cc

=> PARTIAL_EXTRACTION, dù build process exit 0.
```

Số lượng chỉ là ví dụ, không phải metric CodeQL mặc định. Cần đối chiếu **đúng files/targets**, không chỉ số dòng.

## 18. .NET/C#: restore, solution và target framework

`C#` thường phụ thuộc `dotnet` SDK, NuGet restore, `.sln`/`.csproj` và target framework. Một database có thể thiếu mã khi:

- CI build một `.sln` không chứa service mới.
- Project multi-target chỉ build `net8.0` mà code quan trọng nằm sau điều kiện của target khác.
- Windows-specific project không compile trên Linux runner.
- `dotnet restore` thất bại do private feed.
- Generated C# source được tạo bởi source generator nhưng build chưa hoàn tất.
- MSBuild dùng cache/remote process không được quan sát.
- CodeQL mode `none` tạo dữ liệu nhưng không phản ánh đầy đủ build conditions.

### 18.1. Lệnh ví dụ

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/csharp-debug \
  --language=csharp \
  --source-root=. \
  --command="dotnet restore Orders.sln && dotnet build Orders.sln --no-restore"
```

Hãy kiểm tra **solution đã chọn chứa mọi project** và target frameworks được yêu cầu. Nếu dùng Windows PowerShell, thay quoting/cách gọi command cho môi trường thật.

### 18.2. Không sửa bằng cách chỉ cập nhật SARIF

Nếu `InvoiceService.cs` không xuất hiện vì project không build, việc upload lại `results.sarif` hoặc tăng query level không tạo thêm facts; cần sửa **build/extraction**.

## 19. JavaScript/TypeScript: database không rỗng nhưng thiếu package quan trọng

JS/TS thường được trích xuất **không cần compile** theo CodeQL CLI, nhưng vẫn có thể thiếu mã nếu:

- Source root trỏ `web/app`, trong khi security logic ở `packages/auth`.
- Path filters loại `src/**` hoặc include chỉ một extension.
- Monorepo workspace dùng symlinks, submodules hoặc generated code ngoài root.
- TSX/JSX files nằm ngoài expected paths.
- Duyệt build output `dist/` thay vì TypeScript primary sources.
- Frontend và Node backend nằm trong workspace khác nhau.
- Source được sinh trong build nhưng CodeQL extraction chạy trước generator.
- Installed extractor không hỗ trợ syntax phiên bản mới hoặc có warnings.

### 19.1. Mẫu chẩn đoán

```text
Expected:
  web/src/session.ts
  packages/auth/src/guard.ts
Observed source:
  web/src/session.ts
  packages/auth/src/guard.ts  MISSING

Source root: web/
=> cần quyết định quét từ monorepo root hoặc tách database package auth.
```

Không lạm dụng giải pháp chạy `npm run build` bằng mọi giá; với JS/TS, **đúng source discovery và module layout** thường quan trọng hơn việc tạo bundle frontend.

## 20. Python, Ruby, Go và một số ngôn ngữ khác

Các language không yêu cầu compiler tracing kiểu Java/C++ vẫn có khoảng trống.

| Language | Dấu hiệu thiếu code | Cách kiểm tra |
|---|---|---|
| **Python** | Package ngoài root, virtualenv/vendor, generated modules, syntax warning. | Source discovery, imports, Python version, expected package tree. |
| **Ruby** | Rails engines/gems trong subdirectory, generated code không có. | Paths, autoload layout, extractor diagnostics. |
| **Go** | Workspaces/modules, build tags, `_test.go`, vendor folders. | `go.mod`/`go.work`, extractor options, package inventory. |
| **Swift** | Scheme/target khác, cần Xcode/SDK/macOS môi trường phù hợp. | Xcode build output, scheme, runner architecture. |
| **Rust** | Cargo features/target/build scripts, no-build support khác theo mode/version. | Actual CLI/Action support, feature matrix, extracted modules. |
| **GitHub Actions workflow** | YAML workflows không có language `actions` trong matrix. | Bật language phù hợp nếu CLI có hỗ trợ. |

Với Go, GitHub Docs nêu một số extractor options như `extract_tests=true` và `extract_vendor_dirs=true` khi cần bao phủ test/vendor code. **Không coi test/vendor mặc định luôn được phân tích**; kiểm tra option và CLI release.

### 20.1. Ví dụ no-build source extraction cho Python

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/python-debug \
  --language=python \
  --source-root=.
```

Lệnh có thể chạy thành công nhưng **không chứng minh** package nằm ngoài root đã được bao phủ. Phải đọc source metrics và manifests.

## 21. Build chạy trong container/VM khác: CodeQL không nhìn thấy compiler

Đây là nguyên nhân lớn khi **build SUCCESS nhưng database trống**:

```mermaid
flowchart TD
    A["CodeQL init/tracer trên CI host"] --> B["docker run build-image"]
    B --> C["Compiler trong container tách biệt"]
    C --> D["Output binary + BUILD SUCCESS"]
    A -. "Không nhận compiler events" .-> C
    A --> E["CodeQL DB rỗng/thiếu"]
```

GitHub Docs hướng dẫn đối với build containerized cho compiled languages: **chạy CodeQL trong cùng container có compiler/build** để công cụ quan sát. Khi dùng GitHub Actions container job, các step liên quan phải có cùng boundary phù hợp; với CLI, thiết kế build/trace trong cùng runtime.

### 21.1. Phân biệt ba topology

| Topology | Nguy cơ |
|---|---|
| CodeQL và compiler cùng host/process tree hỗ trợ | Thường thuận lợi để theo dõi. |
| CodeQL trên host, compiler trong `docker run` khác | Có thể không được tracing; cần đổi kiến trúc. |
| CodeQL và compiler cùng container đã instrument | Phù hợp hơn, nhưng phải kiểm tra versions và source mounts. |
| CodeQL host, remote BuildKit/Bazel/daemon compiler | Phải xem tài liệu **indirect build tracing**/hỗ trợ của release. |

### 21.2. Không “sửa” bằng cách mở Docker socket không giới hạn

Thêm `--privileged` hoặc mount `/var/run/docker.sock` vào mọi PR runner có thể làm rủi ro hạ tầng lớn hơn vấn đề đang sửa. Nếu phải thay build topology, dùng **isolated ephemeral runner**, quyền tối thiểu, network egress có kiểm soát và test source không nhạy trước.

### 21.3. Container image tương thích CodeQL CLI

CodeQL CLI Linux có yêu cầu runtime, ví dụ Linux image dựa trên **glibc**; không tự chọn Alpine/musl chỉ vì image nhỏ. Cùng lúc container cần compiler/JDK/headers/dependencies của project. Xác minh image digest, root filesystem, UID/GID, mount và disk.

## 22. Remote build, distributed compilation và daemon

Không phải mọi build chạy ở “máy có log build” đều được CodeQL tracer quan sát. Một số hệ thống:

- Remote build execution (Bazel/BuildGrid hoặc service độc lập).
- Build daemons chạy trước khi CodeQL init và tồn tại bên ngoài process tree.
- Compiler wrappers thực thi ở một host khác.
- Cache server trả về binary/object mà không compile.
- IDE/local build tạo artifact rồi upload vào CI.

### 22.1. Runbook phù hợp

1. Xác định **process thật chạy compiler** ở đâu.
2. Xác định **CodeQL tracer/extractor** ở đâu.
3. Chỉ ra boundary giữa hai bên và cơ chế tracing được hỗ trợ.
4. Với compiled languages, thử compile trong cùng isolated runner/container.
5. Nếu hệ thống cần remote build, tham khảo **indirect build tracing** chính thức theo CLI version.
6. So sánh metrics DB và known-positive cases.
7. Ghi overhead/chi phí, rollback topology khi cần.

**Không tự coi `BUILD SUCCESS` của remote service là bằng chứng extraction.**

## 23. Code generation, annotation processing và mã sinh

Một số phần quan trọng được tạo **trong** build:

- Java MapStruct/Lombok/JPA metamodel, generated DTOs.
- Kotlin KSP/KAPT processors.
- OpenAPI/GraphQL/protobuf/ANTLR clients và handlers.
- C/C++ generated headers hoặc parser tables.
- .NET source generators.
- TypeScript clients được generate từ API contracts.

### 23.1. Phân loại generated code

| Loại | Có cần trích xuất? | Quyết định |
|---|---|---|
| Plain DTO boilerplate | Tùy mục tiêu. | Có thể giảm noise, nhưng phải hiểu data model. |
| Generated route/authorization middleware | Thường quan trọng. | Kiểm tra có thuộc release artifact không. |
| Generated SQL builder | Có thể là sink quan trọng. | Không loại khỏi data flow bừa bãi. |
| Third-party vendored/generated | Cần đánh giá ownership và policy. | Ghi paths/duplicates/coverage. |
| Generated code chỉ dùng test | Theo scope test. | Không mặc định ảnh hưởng production security. |

### 23.2. Trường hợp no-build bỏ generated code

`none` có thể thấy source đã commit nhưng **không thấy code chỉ xuất hiện sau generator**. Cách xử lý:

- Chạy bước sinh mã **được phê duyệt** trước extraction nếu phù hợp.
- Dùng manual build mode với language cần tracing.
- Giữ output trong directory/source root được kiểm soát.
- Kiểm tra generated files có trong database và đúng build revision.
- Không tạo side effects qua generator (webhook, deploy, DB migrations).

## 24. Dependency errors: missing classpath không giống parser error

Giả sử Java service có private library `com.example:auth-contract`. Maven không resolve dependency. Dù các file Java vẫn có thể được CodeQL trích xuất ở một số mode, **thông tin type/data flow** có thể không đủ cho một số queries.

### 24.1. Ba cấp độ cần phân biệt

1. **Build failure:** không chạy compiler; CodeQL có thể không có data.
2. **Extraction partial:** có source nhưng type resolution/calls/library model thiếu.
3. **Query model gap:** database đầy nhưng CodeQL query không biết nguồn/sink/sanitizer custom.

### 24.2. Hướng xử lý

- Kiểm tra error gốc từ Maven/Gradle/NuGet/Go modules.
- Dùng mirror, proxy và CA trust đúng; không tắt TLS verification.
- Cấp read-only short-lived token chỉ cho registry được phép.
- Pin dependency versions, tránh tải latest ngẫu nhiên.
- Verify dependency availability trước khi chạy extraction.
- Nếu dependencies chưa có nhưng CodeQL `none` tạo database, ghi rõ hạn chế và thử fixture/query coverage.
- Không tự đánh dấu mọi missing dependency warning thành false positive.

## 25. Extractor warnings/errors: đọc theo file, không chỉ tổng số

Một kết quả giả định:

```text
Language: java-kotlin
Total files observed by extractor: 220
Successfully extracted: 214
Files with warnings: 4
Files with errors: 2
Missing critical file (outside observed set):
  import-worker/src/main/kotlin/ImportPolicy.kt

Outcome:
  214/220 observed files extracted successfully (illustrative).
  Critical file absent; required coverage NOT MET.
```

**Phép chia 214/220 không bao gồm file chưa từng được scanner nhìn thấy**, nên nó **không phải tỷ lệ coverage của cả repository**. Có thể cần thống kê cả expected inventory và observed extractor set.

### 25.1. Cách đọc warning nghiêm túc

1. Xác định filename/module và language.
2. Xem warning category/type, không chỉ text đầu tiên.
3. Có liên quan security-critical file/path không?
4. Có phát sinh sau upgrade CodeQL/extractor/build tool không?
5. Lỗi chỉ xảy ra trên một build variant hay mọi variants?
6. Có thể tái hiện trong isolated PoC với file mẫu không?
7. Sau sửa, code thực đã nằm trong DB và known-positive query được phát hiện chưa?

**Tránh mặc định “một vài extractor errors là toàn bộ scan thất bại”, nhưng cũng tránh coi mọi warning là vô hại**. Cân nhắc tác động lên đúng mã.

## 26. Cách xem file coverage và source snapshot

GitHub Code Scanning logs/tool-status (tùy version/setup) có thể hiển thị:

- Baseline lines of code trước extraction.
- Extracted lines of code, gồm libraries/generated code.
- Extracted lines of code không tính auto-generated/external libraries.
- Files thành công, có warning hoặc errors.
- Coverage theo language/sublanguage và file-level data khi hỗ trợ.

### 26.1. Một hạn chế lớn: metrics có thể được tính khác nhau

Không so tổng LoC repository với LoC extracted như thể hai tập luôn giống nhau. Nếu repository chứa tests, generated code, docs, vendored code, build variants hoặc code ngoài selected language, những bộ đếm có thể có **mẫu số khác**. Xác nhận tool-version và định nghĩa chỉ số trước khi đặt threshold.

### 26.2. `src.zip` là dấu vết chẩn đoán quan trọng

Khi bật CodeQL debug artifacts, có thể xem `src.zip`/source archive để biết source snapshot nào được đưa vào database/report. Theo hướng dẫn “CodeQL scanned fewer lines than expected”, việc **so sánh bản sao source với checkout** giúp xác định loại file bị bỏ.

**Không mặc định một file trong `src.zip` chứng minh extractor tạo AST hoàn chỉnh**; phải đối chiếu diagnostics, build trace và kiểm tra query.

## 27. Bật debug logging đúng cách

### 27.1. GitHub Actions

Trong advanced setup, GitHub Docs mô tả có thể tạo debug artifacts bằng cách bật `debug: true` tại bước CodeQL init:

```yaml
# Chỉ bật trong workflow debug có quyền truy cập phù hợp.
- name: Initialize CodeQL for debugging
  uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: manual
    debug: true
```

Ngoài ra có thể bật debug logging cho workflow re-run/runner theo chính sách GitHub Actions.

### 27.2. CodeQL CLI

```bash
# Chẩn đoán trên môi trường đã cấp phép; DB path mới.
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/java-debug \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes" \
  --verbosity=progress++
```

Tham số `--verbosity=progress++` được CLI hỗ trợ theo manual, làm logs chi tiết hơn. Xác nhận arguments theo release của tool và giới hạn log retention.

### 27.3. Đừng tải debug artifact lên public PR

Theo GitHub Docs, CodeQL debugging bundles có thể chứa:

- Toàn bộ **source archive**.
- Database và extracted source.
- Build/CodeQL logs.
- SARIF hoặc các report.
- Trong một số flow, proxy/authentication logs khi dùng private package registries.

Chúng có thể chứa **source code riêng tư và thông tin nhạy cảm**. Chỉ chia sẻ với người có quyền, không paste raw debug zip vào ticket công khai, không bật verbose kéo dài khi không cần.

## 28. Tạo troubleshooting bundle khi cần escalations

CodeQL CLI hỗ trợ gom database/logs/diagnostics/results thành một bundle để điều tra. Tài liệu GitHub nêu cú pháp với CodeQL CLI **từ 2.17.6 trở lên**:

```bash
# Chạy CHỈ trong nơi được phép giữ source; đường DB là ví dụ.
codeql database bundle \
  --output=codeql-debug-artifacts.zip \
  --include-diagnostics \
  --include-logs \
  --include-results \
  -- ../codeql-dbs/java-debug
```

### 28.1. Những lưu ý vận hành

- Cấu hình `--logdir` ngoài database có thể khiến một số logs **không nằm trong bundle** mặc định.
- Bundle chứa code và reports; cần kiểm soát access/retention/encryption.
- Ghi CodeQL version, query packs, OS và build command để support tái hiện.
- Không sửa log bằng tay rồi coi như bằng chứng gốc; nếu redact để chia sẻ, ghi rõ bản đã biên tập và giữ bản thô trong kho được kiểm soát theo policy.
- Một bundle thành công không tự làm database đầy đủ.

## 29. Kết quả CodeQL khác kỳ vọng: kiểm tra cả query pack

Có lúc database đã bao phủ file nhưng finding dự kiến vẫn không xuất hiện. Những nguyên nhân có thể là:

- Query pack/ruleset không chứa rule tương ứng.
- Query bị loại do `queries`/`paths-ignore` hoặc suite config.
- Custom framework source/sink chưa được model.
- Sanitizer/validation logic làm data flow thực sự an toàn.
- Query pack version đổi severity hoặc fingerprint.
- Query timeout, out-of-memory, pack version incompatibility.
- CodeQL false negative với pattern/flow đang kiểm thử.
- Kết quả nằm ở run/category khác hoặc bị UI suppression.

### 29.1. Bằng chứng để loại trừ lỗi extraction

- File và method có trong observed source/database theo diagnostics.
- Không có error trọng yếu trên file đó.
- Tool dùng đúng language và query pack.
- Known-positive fixture cùng loại vulnerability có thể được query nhận ra.
- Một path giả định có source/sink, models được giải thích rõ.

Nếu các điều kiện trên đạt mà finding vẫn không có, chuyển sang **query/model investigation**, đừng lặp lại build không cần thiết.

## 30. SARIF export/upload thất bại không phải CodeQL extraction lỗi

Phân biệt các trường hợp:

| Hiện tượng | Tầng lỗi | Kết luận |
|---|---|---|
| `No source code was seen` | Create/extractor | Không đủ DB để phân tích. |
| Build compile failed | Build/tracing | Cần sửa dependency/compiler/tasks. |
| `codeql database analyze` không resolve pack | Query execution | Không có kết quả phân tích tin cậy. |
| SARIF file tạo thành công, GitHub API trả 403 | Reporting/permission | Có local analysis, nhưng dashboard chưa cập nhật. |
| Dashboard vẫn hiển thị report từ commit cũ | Reporting/correlation | Không phải evidence của build mới. |
| CodeQL reports 0 alerts, source critical missing | Coverage | Scan thiếu phạm vi, không phải pass security. |
| DAST ZAP trả 401 vì mất auth | Runtime DAST coverage | Không liên quan trực tiếp CodeQL DB; cần test DAST khác. |

### 30.1. Kiểm tra run correlation

Một dashboard có thể hiển thị nhiều scan cùng language với các categories hoặc tool versions khác nhau. Gắn **commit SHA, language, category, workflow/run ID và timestamp** cho mỗi SARIF. Đừng lấy một report cũ/khác branch làm bằng chứng triage cho release hiện tại.

## 31. Runbook CLI tối thiểu để tái hiện một lỗi

Giả sử một monorepo Gradle Java/Kotlin có lỗi không quan sát compiler.

### 31.1. Chuẩn bị môi trường cô lập

```bash
# Phải ở checkout root và có CodeQL CLI + JDK/Gradle wrapper.
codeql version
codeql resolve languages

# Dùng parent path mới ở ngoài thư mục build bị clean.
mkdir -p ../codeql-dbs
mkdir -p ../codeql-results
```

### 31.2. Tạo DB build-based, không suppress errors

```bash
codeql database create ../codeql-dbs/java-kotlin-run008 \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon --no-build-cache clean :orders-api:classes :import-worker:classes" \
  --verbosity=progress++
```

**Đảm bảo target DB chưa tồn tại.** Không tự dùng `--force-overwrite` trên path nhận từ PR input; nó có thể xóa thư mục ngoài ý muốn.

### 31.3. Kiểm tra DB và query packs

```bash
codeql resolve database --format=json -- ../codeql-dbs/java-kotlin-run008
codeql resolve packs
codeql database analyze --help
```

Lệnh `codeql resolve database` là lệnh metadata cấp thấp (*deep plumbing*), **không** tự kiểm tra mức độ đầy đủ của source; vẫn cần đọc extractor diagnostics, logs và đối chiếu các file quan trọng. Kiểm tra `codeql resolve database --help` của CLI bản đang dùng trước khi tự động hóa.

### 31.4. Chạy query đã phê duyệt

```bash
# Mẫu minh họa, yêu cầu query pack CodeQL Java tương thích.
codeql database analyze ../codeql-dbs/java-kotlin-run008 \
  codeql/java-queries \
  --format=sarif-latest \
  --output=../codeql-results/java-kotlin-run008.sarif
```

### 31.5. Không dừng ở exit 0

Sau đó cần:

1. Đọc warnings/extractor diagnostics.
2. Đối chiếu `ImportPolicy.kt`/`OrderService.java` với expected inventory.
3. Chạy known-positive và known-negative tests/query.
4. Kiểm tra SARIF thuộc đúng commit/revision.
5. Chỉ công bố **EXTRACTION_PASS** khi các file quan trọng được bao phủ.

## 32. GitHub Actions: ví dụ sửa workflow thiếu build step

Một job CodeQL advanced setup **manual** phải có build **nằm giữa init và analyze**:

```yaml
# Ví dụ học tập; thay action tags bằng pinned SHA đã review.
# Các module và JDK là fixture giả định, không phải cấu hình dự án thật.
name: CodeQL Java Kotlin Extraction
on:
  push:
    branches: [main]

permissions:
  contents: read
  security-events: write

jobs:
  java-kotlin:
    runs-on: ubuntu-latest
    timeout-minutes: 40
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - uses: github/codeql-action/init@v4
        with:
          languages: java-kotlin
          build-mode: manual

      - name: Compile all expected modules under CodeQL
        run: |
          ./gradlew --no-daemon --no-build-cache clean \
            :orders-api:classes \
            :import-worker:classes

      - uses: github/codeql-action/analyze@v4
        with:
          category: "/language:java-kotlin"
```

### 32.1. Những thứ phải kiểm tra trong thực tế

- Branch protection/trigger phù hợp, action dependencies pin full reviewed SHAs.
- CodeQL Action version tương thích với runner/GitHub Enterprise.
- Full source được checkout, không sparse checkout ngoài dự kiến.
- JDK/Kotlin plugin và Gradle wrapper đúng project.
- Build scripts trên PR chưa tin cậy không được chạy với production secrets.
- Task outcomes phải cho thấy compile thật; kiểm tra Kotlin extraction.
- Nếu job cần upload report thì cấp `security-events: write` đúng chính sách; không tự cấp admin.
- Chỉ chạy DAST staging auth bên job riêng được bảo vệ.

### 32.2. Một mẫu lỗi thường gặp

```yaml
# PHẢN MẪU: build trước init, CodeQL không nhìn thấy build.
steps:
  - run: ./gradlew clean classes
  - uses: github/codeql-action/init@v4
    with:
      languages: java-kotlin
      build-mode: manual
  - uses: github/codeql-action/analyze@v4
```

**Đổi thứ tự** cho đúng và kiểm tra bằng code extraction diagnostics, không chỉ tin một build log.

## 33. Gating trong CI: tách scanner health và security findings

Một security gate tốt cần ít nhất bốn chiều:

```mermaid
flowchart TD
    A["Expected language/module manifest"] --> B["CodeQL DB/extraction validation"]
    B --> C{"Required coverage + health đạt?"}
    C -- "Không" --> D["EXTRACTION_FAILED / NOT_COVERED"]
    C -- "Có" --> E["Query pack + analysis"]
    E --> F{"Queries/SARIF đúng?"}
    F -- "Không" --> G["QUERY_FAILED / REPORTING_ERROR"]
    F -- "Có" --> H["Triage findings và policy"]
    H --> I{"Verified blockers còn?"}
    I -- "Có" --> J["BLOCK / Approved time-bound exception"]
    I -- "Không" --> K["PASS within tested scope"]
```

### 33.1. Không chuyển scanner errors thành không có findings

```bash
# PHẢN MẪU không nên dùng cho release gate:
codeql database create ... || true
echo "No High alerts; release"
```

Không có database hợp lệ thì findings **chưa được đánh giá**, không phải kết quả `0`.

### 33.2. Mô hình kết quả máy đọc được

```yaml
# Schema nội bộ giả định, không phải status chính thức của CodeQL.
security_run:
  id: "CODEQL-RUN-008"
  commit: "<full-sha>"
  language: "java-kotlin"
  expected_critical_files: 14
  observed_critical_files: 13
  extraction_status: "PARTIAL_EXTRACTION"
  query_status: "NOT_TRUSTED_FOR_RELEASE"
  sarif_upload_status: "NOT_ATTEMPTED"
  gate: "BLOCK_REQUIRED_COVERAGE_MISSING"
  owner: "team-build-security"
  remediation: "include missing worker module, regenerate DB"
```

**Đừng ghi số giả định như dữ liệu đã chạy thực.** Trong pipeline thật, source evidence phải có run ID, timestamps, build digest và kết quả checks có thể đọc lại.

## 34. Thang trạng thái đáng tin cho lần quét

| Trạng thái | Kích hoạt | Hành động |
|---|---|---|
| `SOURCE_NOT_READY` | Missing checkout/submodule/source generator. | Sửa input. |
| `LANGUAGE_NOT_CONFIGURED` | Language thiếu extractor/matrix. | Chọn language/bundle. |
| `BUILD_FAILED` | Compiler/dependency fail. | Sửa build an toàn. |
| `TRACING_NOT_OBSERVED` | Compiler outside CodeQL boundary. | Sửa topology/tracing. |
| `EMPTY_DATABASE` | Không có code facts để query. | Block; không dùng `--skip-empty` để bypass. |
| `PARTIAL_EXTRACTION` | Thiếu module hoặc critical files. | Block/review theo scope. |
| `EXTRACTION_WARNINGS_REVIEW` | Warnings có tác động chưa rõ. | Triage theo file/severity. |
| `EXTRACTION_PASS` | Required code/modules/controls đã xác minh. | Cho phép query gate. |
| `QUERY_FAILED` | Query pack/analysis không chạy. | Sửa pack/compute. |
| `REPORT_UPLOAD_FAILED` | SARIF publish lỗi. | Xử lý reporting, không thay findings. |
| `FINDINGS_PRESENT` | Có alerts cần triage. | Đánh giá root cause/exposure. |
| `PASS_WITH_LIMITATIONS` | Coverage giới hạn được policy phê duyệt. | Ghi rõ gaps/owner và deadline. |

Những nhãn trên là đề xuất nội bộ; không coi chúng là official API của CodeQL.

## 35. Tình huống A — chỉ quét Java, bỏ mất auth Kotlin

### 35.1. Bối cảnh

Repo:

```text
api/src/main/java/.../OrderController.java
worker/src/main/kotlin/.../TenantPermission.kt
```

Workflow dùng `java-kotlin` nhưng `build-mode: none`. SARIF có cảnh báo Java, không cảnh báo Kotlin. Developer nghi CodeQL “thiên vị Java”.

### 35.2. Phân tích

- Đúng language identifier không đủ: Kotlin không được trích xuất ở `none`.
- Tình huống là **known coverage gap**, không cần suy luận tool thiên vị.
- Bước sửa: chuyển sang `autobuild` hoặc `manual`, đảm bảo compiler Kotlin thực chạy.
- Bằng chứng: logs Kotlin compile, diagnostics Kotlin extraction, expected critical file và query corpus.
- Nếu toolchain chưa chạy được, report Kotlin **NOT_COVERED**, không tự đóng issue.

### 35.3. Bài học rút ra

**Một database có dữ liệu Java không chứng minh Java/Kotlin tổng hợp đã đầy đủ.** Mức language và sublanguage cần được theo dõi riêng.

## 36. Tình huống B — Gradle thành công nhưng CodeQL không thấy source

### 36.1. Log giả định

```text
CodeQL initialized in manual mode
Gradle :orders-api:compileJava UP-TO-DATE
Gradle :import-worker:compileKotlin FROM-CACHE
BUILD SUCCESSFUL
CodeQL: No source code was seen during the build
```

### 36.2. Chẩn đoán

1. Compiler invocations có thể không xảy ra do cache.
2. CodeQL không thể instrument một compile không chạy.
3. Nếu build process thực thi qua remote daemon/container, tracing cũng có thể mất.
4. Điều tra theo task outcome và topology, không đổi query.
5. Với PoC isolated, chạy rebuild đầy đủ dưới CodeQL tracing.
6. So sánh DB/critical files và case known-positive trước/sau.
7. Ghi chi phí thêm cho CI và cấu hình caching phù hợp sau sửa.

### 36.3. Không dùng cách sửa này

Không thêm một lệnh `echo "compiled"`, đặt `--skip-empty` hoặc bỏ `analyze` rồi xuất report trắng. Những thao tác đó **chỉ che lỗi**.

## 37. Tình huống C — C++ compile trong Docker khác

### 37.1. Log giả định

```text
Host CI:
  CodeQL init OK
  docker run native-builder cmake --build /src/build
  BUILD SUCCESS
  CodeQL analyze: no source was seen
```

### 37.2. Giải pháp

Đánh giá có thể đặt CodeQL CLI/Action và compiler trong cùng container/runner instrumented hay không, theo hướng dẫn chính thức. Không tự khẳng định CodeQL host sẽ trace được compiler chạy trong Docker daemon khác. Sau khi sửa topology, xác minh:

- C++ compilation units expected/observed.
- Build defines/targets đúng.
- Source archive/diagnostics phù hợp.
- Không cần privileged Docker socket trên untrusted PR runner.
- Known-positive C++ case được query nhận ra.

## 38. Tình huống D — CodeQL có database nhưng thiếu code mới

### 38.1. Bối cảnh

Monorepo `orders` thêm module `api-v2`. Autobuilder vẫn chỉ compile `api-v1`, database và SARIF vẫn tạo được, dashboard ít alerts hơn 30%.

### 38.2. Cách điều tra

1. So sánh expected module inventory với build logs.
2. Kiểm tra `api-v2` có nằm trong checkout/root không.
3. Xác định autobuilder chọn lệnh build nào.
4. Đổi sang manual command compile cả hai modules nếu cần.
5. Xem diagnostics, file coverage và critical files sau DB mới.
6. Chạy known-positive fixture đặt ở module mới; kiểm tra phát hiện.
7. Không coi số alert giảm là cải thiện bảo mật.
8. Cập nhật CI gate khi repo có module mới để tránh tái phát.

**Bài học:** **Nâng coverage và giảm số finding là hai trục khác nhau**. Một scanner ít findings hơn có thể do bỏ qua code mới.

## 39. Bài thực hành A — phân loại lỗi theo tầng

### 39.1. Dữ kiện

| ID | Quan sát | Nhiệm vụ |
|---|---|---|
| E01 | CI checkout thiếu `worker/src`. | Xác định tầng lỗi. |
| E02 | `No source code was seen` với Gradle `UP-TO-DATE`. | Đề xuất cách sửa. |
| E03 | Kotlin warning trong `none`. | Chọn mode. |
| E04 | CMake chạy trong `docker run` bên ngoài CodeQL. | Sửa topology. |
| E05 | Maven private registry trả `401`. | Giới hạn credential và sửa dependency. |
| E06 | CodeQL DB tốt nhưng `codeql/java-queries` không resolve. | Xác định query failure. |
| E07 | SARIF hợp lệ nhưng upload trả `403`. | Xác định reporting failure. |
| E08 | API ZAP 100% trả `302 /login`. | Phân biệt DAST coverage với CodeQL extraction. |
| E09 | `ImportPolicy.kt` critical missing nhưng tổng file success > 99%. | Quyết định gate. |
| E10 | Query model thiếu custom framework source/sink. | Phân biệt model gap và extraction. |

### 39.2. Đáp án định hướng

- E01: checkout/source scope; không sửa CodeQL query.
- E02: cache/tracing, chạy compile thật trong context được instrument và kiểm tra lại.
- E03: chuyển `autobuild/manual` cho Java/Kotlin.
- E04: cùng container/tracing boundary hoặc giải pháp tracing được hỗ trợ.
- E05: dependency/build failure, scoped registry token và CA trust.
- E06: query pack/config failure.
- E07: reporting/entitlement/permission.
- E08: runtime auth/DAST coverage, không phải CodeQL database.
- E09: block/review critical missing file, không chỉ nhìn tỷ lệ tổng.
- E10: model/data-flow limitation, cần query/model investigation.

## 40. Bài thực hành B — lập kế hoạch debug 30 phút trên lab

### 40.1. Mô hình dự án giả định

```text
orders-monorepo/
  orders-api/        Java / Gradle
  import-worker/     Kotlin / Gradle
  web/               TypeScript
  native-filter/     C++ / CMake
```

Mục tiêu là thiết kế **kế hoạch điều tra**, không cần chạy scan trên môi trường người khác.

### 40.2. Nhiệm vụ

1. Tạo bảng expected paths/critical files cho mỗi module.
2. Ghi đúng CodeQL languages và build modes dự kiến.
3. Ghi lệnh kiểm tra version và extractor inventory.
4. Mô tả cách loại trừ source root và sparse checkout.
5. Tìm bằng chứng Gradle compiler thực thi trong tracing.
6. Với native-filter, xác định compiler ở host/container nào.
7. Ghi cách thu thập warnings và cách bảo vệ source archive.
8. Thiết kế một known-positive Java và một known-positive Kotlin case **trong fixture được phép**.
9. Chỉ ra khi nào quality gate phải `BLOCK_REQUIRED_COVERAGE_MISSING`.
10. Nêu tiêu chí sửa xong: expected critical files present, build traced, queries chạy, SARIF đúng revision.

### 40.3. Mẫu kết quả

```yaml
# Bài thực hành, không phải CodeQL configuration.
diagnosis:
  expected:
    java: [orders-api]
    kotlin: [import-worker]
    typescript: [web]
    cpp: [native-filter]
  suspected_causes:
    - "Kotlin no-build"
    - "C++ remote container"
    - "autobuild only one Gradle project"
  actions:
    - "explicit manual Java/Kotlin build"
    - "same-container C++ tracing"
    - "JS/TS root check"
    - "compare critical files and known controls"
  acceptance:
    missing_critical_files: 0
    extraction_failure: false
    query_failure: false
    coverage_evidence: "required"
```

Mẫu `missing_critical_files: 0` là **mục tiêu**, không phải kết quả đã đạt.

## 41. Bài thực hành C — viết báo cáo sự cố và quyết định release

Một release có kết quả:

```text
CodeQL java-kotlin: DB created, 1,150 files observed
CodeQL Kotlin: 35 expected files, 0 extracted (none mode)
CodeQL JS/TS: 400 expected files, 398 observed
CodeQL C++: database empty, build outside tracer
CodeQL queries: Java results generated
CodeQL SARIF: uploaded successfully
ZAP DAST: AUTH_NOT_READY, protected APIs not tested
```

### 41.1. Yêu cầu

1. Có thể kết luận release “không có High vulnerabilities” không? Vì sao?
2. Phân biệt trạng thái Java, Kotlin, JS/TS, C++ và DAST.
3. Chọn owner và hướng sửa từng trường hợp.
4. Có nên dùng một exception quality gate chung cho mọi lỗi không?
5. Sau khi sửa, cần bằng chứng nào trước khi cho phép phát hành?
6. Gợi ý dashboard hiển thị cả finding risk và scan health/coverage.

### 41.2. Gợi ý lời giải

- Java: có một phần evidence, phải kiểm tra 1.150 files có gồm critical Java files không.
- Kotlin: **NOT_COVERED**, chuyển build mode và verify.
- JS/TS: điều tra 2 file thiếu; có thể quan trọng dù tỷ lệ gần 100%.
- C++: **EXTRACTION_FAILED**, sửa topology.
- ZAP: **AUTH_NOT_READY**, không có runtime coverage; sửa auth context/smoke.
- SARIF upload success không chữa mọi lỗi còn lại.
- Quality gate không được chấp nhận PASS chỉ vì có một report.
- Nếu tổ chức có coverage waiver được phê duyệt, phải **công bố phạm vi thiếu và rủi ro tồn dư**, không gọi full coverage.

## 42. Bảng khắc phục nhanh: triệu chứng → phép thử → hành động

| Triệu chứng | Kiểm tra trước | Hành động thích hợp |
|---|---|---|
| CLI không chạy | `codeql version`/PATH/OS. | Pin bundle tương thích. |
| Language không resolve | `resolve languages`. | Bổ sung extractor/bundle, không tự đổi kết quả. |
| Database mới không có source | Revision, root, language, build compiler. | Sửa input/tracing. |
| Gradle build cached | Task outcomes/compiler logs. | Rebuild trong PoC theo scope. |
| Maven reactor thiếu module | `-pl`/`-am`/profiles. | Build module required. |
| Kotlin bị bỏ | `build-mode: none`. | Autobuild/manual. |
| C++ chỉ header có macro | Translation units, flags, toolchain. | Build target đúng. |
| C# build target khác | Solution/target framework. | Chọn SDK và build rõ. |
| JS/TS missing package | Source root/workspace. | Sửa root hoặc tách DB. |
| Dependency TLS/auth lỗi | Registry URL/CA/token scope. | Sửa trust/credential scoped. |
| Container remote compile | Compiler process vs CodeQL process. | Same-container/indirect tracing. |
| Extractor warnings hàng loạt | Diagnostics theo file và language. | Sửa extractor/config/toolchain. |
| Known-positive không phát hiện | File trong DB? Query pack? Model? | Điều tra từng tầng. |
| SARIF upload `403` | Repo/plan/permissions. | Sửa reporting job, giữ analysis evidence. |
| Debug zip chứa source | Artifact ACL/retention. | Giới hạn truy cập, không đăng public. |
| Pipeline xanh do `|| true` | Exit status/health gate. | Fail closed, không đổi lỗi thành PASS. |

## 43. Checklist nghiệm thu trước khi đóng lỗi extraction

| Nhóm | Câu hỏi kiểm chứng |
|---|---|
| **Context** | Commit/revision, build artifact, repo và run ID đúng? |
| **License** | CodeQL CLI được phép dùng với repository/use case này? |
| **Toolchain** | CLI/Action/extractor/query pack versions và runner image đã pin? |
| **Language** | Mọi language/sublanguage cần quét có matrix và support? |
| **Kotlin** | Không dùng no-build Java như bằng chứng Kotlin extraction? |
| **Source root** | Source folders, submodules, sparse checkout và filters đúng? |
| **Generated code** | Sources sinh trong build có được xử lý theo policy? |
| **Dependency** | Maven/Gradle/NuGet/Go registry, CA và private tokens đúng quyền? |
| **Build mode** | None/autobuild/manual phù hợp language và tool version? |
| **Build command** | Có gọi đúng compiler/modules/targets? |
| **Caching** | Compiler có thực thi dưới CodeQL chứ không chỉ `UP-TO-DATE`? |
| **Tracing** | Compiler nằm trong CodeQL boundary, không chạy remote ngoài? |
| **Containers** | Không cần privileged runner/Docker socket quá quyền? |
| **DB location** | Database ở path mới, không bị clean hoặc overwrite vô ý? |
| **Extractor** | Warnings/errors ảnh hưởng critical files đã xử lý? |
| **File coverage** | Expected files được so với actual, không chỉ tổng %? |
| **Sublanguages** | Java/Kotlin, JS/TS hoặc C/C++ được xét riêng khi cần? |
| **Source archive** | Đã đối chiếu với checkout và hiểu giới hạn archive? |
| **Query** | Query pack/suite resolve, đúng source/sink models? |
| **Controls** | Known-positive và known-negative cases đạt? |
| **Reporting** | SARIF và dashboard thuộc đúng commit/category? |
| **Security** | Debug artifacts không lộ source/secrets/private registry logs? |
| **DAST** | Những khoảng runtime auth/authorization được báo riêng? |
| **Gate** | ERROR/NOT_COVERED không bị đổi thành không có findings? |
| **Evidence** | Logs, version, build command, warnings, commit có thể truy vết? |
| **Owner** | Người chịu trách nhiệm root cause và re-test đã được chỉ định? |
| **Regression** | Update CLI/toolchain/rules/cache có chạy lại coverage checks? |

## 44. Nguồn chính thức để xác minh theo phiên bản

Các trang GitHub Docs sau giúp đối chiếu quy tắc chẩn đoán với **CodeQL CLI/Action release đang dùng**:

| Nguồn | Dùng khi |
|---|---|
| [No source code seen during build](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/no-source-code-seen-during-build) | Phân loại nguyên nhân compile/cache/init/analyze/container. |
| [CodeQL scanned fewer lines than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected) | Đánh giá autobuild thiếu module, manual build và `src.zip`. |
| [Kotlin files not processed without a build](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/kotlin-detected-in-no-build) | Java `none` bỏ Kotlin và cách sửa. |
| [CodeQL build options](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) | Java/Kotlin, C++, C#, Go, Swift và các mode/extractor options. |
| [CodeQL compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) | Advanced/default setup, manual/autobuild/none. |
| [Running CodeQL in a container](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/run-in-a-container) | Compiler và tracer ở containers khác nhau. |
| [Extraction errors in database](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/extraction-errors-in-the-database) | Hiểu warning/errors theo mức độ ảnh hưởng. |
| [Code scanning logs](https://docs.github.com/en/code-security/reference/code-scanning/code-scanning-logs) | Baseline/extracted LoC, file warnings/errors. |
| [Logs not detailed enough](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/logs-not-detailed-enough) | Bật CodeQL debug logging/artifacts. |
| [Creating CodeQL database bundles](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/create-database-bundles) | CLI bundle diagnostics/logs/results để escalation. |
| [CodeQL CLI: database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | `--language`, `--build-mode`, `--command`, `--skip-empty` và verbosity. |
| [Code scanning tool status](https://docs.github.com/en/code-security/concepts/code-scanning/tool-status-page) | File/language coverage và giới hạn metrics của GitHub UI. |

**Lưu ý:** tài liệu có thể thay đổi, nhất là khi CodeQL CLI và GitHub Actions default setup sử dụng các cơ chế khác nhau. Chỉ chốt cấu hình sau khi kiểm tra **phiên bản thực tế** và kết quả run trên repository test được phép.

## 45. Tổng kết

**Chẩn đoán CodeQL thiếu mã phải bắt đầu từ phạm vi và quá trình trích xuất**, không bắt đầu từ số lượng cảnh báo. Khi một build “thành công” nhưng database rỗng hoặc không có critical file, hãy kiểm tra **revision, source root, language matrix, build mode, task graph, compiler invocations, cache, container/remote execution, dependencies và extractor diagnostics** theo thứ tự. Một vài warnings có thể không nghiêm trọng, nhưng file auth hoặc Kotlin worker bị bỏ hoàn toàn có thể phá hỏng giá trị của security gate.

Ba nguyên tắc cần ghi nhớ: **(1)** CodeQL no-build cho Java **không phân tích Kotlin**; **(2)** với build-based extraction, compiler phải thực sự chạy trong tracing boundary mà CodeQL quan sát được; **(3)** **database created, query completed, SARIF uploaded và coverage đạt** là bốn khẳng định khác nhau. Việc thêm `--skip-empty` hoặc `continue-on-error` không biến DB rỗng thành kết quả an toàn.

Trong module **DEVSECOPS_SAST_DAST**, hãy dùng **CodeQL** để truy dấu source/data-flow trên database được xác minh, **Semgrep** để bổ trợ kiểm tra tĩnh và **OWASP ZAP/API tests** để kiểm tra hành vi runtime có xác thực. Chỉ đóng sự cố extraction khi có **run ID, phiên bản tool/build, file-level coverage, known-positive/negative regression và scan-health gate đạt**; nếu còn khoảng trống, báo đúng **NOT_COVERED/EXTRACTION_FAILED**, không trình bày như “không có lỗ hổng”.
