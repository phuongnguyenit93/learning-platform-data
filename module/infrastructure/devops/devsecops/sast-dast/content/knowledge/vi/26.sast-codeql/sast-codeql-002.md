# Chuẩn bị quá trình trích xuất phù hợp với ngôn ngữ và hệ thống build

## 1. Vì sao chạy CodeQL thành công chưa chắc đã phân tích đúng mã?

Một hệ thống đơn hàng có backend **Java/Spring Boot**, một worker viết **Kotlin**, giao diện **TypeScript** và thư viện C++ dùng để xử lý tệp nhập. Nhóm bật CodeQL trong CI/CD. Pipeline trả về trạng thái xanh, có một tệp SARIF nhưng không thấy cảnh báo. Mọi người vội kết luận mã nguồn an toàn.

Khi xem kỹ, job CodeQL chỉ tạo database Java bằng **`build-mode: none`**. Nhánh Kotlin chưa được trích xuất vì cần quá trình build. Thư viện C++ được biên dịch bên trong một container khác, bên ngoài môi trường CodeQL đang giám sát. Tệp TypeScript lại nằm ở package con chưa nằm trong phạm vi chạy. Kết quả xanh phản ánh **một phép phân tích có phạm vi hẹp**, không phải toàn bộ hệ thống.

**Bài học:** Trong SAST với CodeQL, việc **chuẩn bị trích xuất (extraction)** quyết định dữ liệu nào có trong CodeQL database. Query tốt đến đâu cũng không thể tìm thấy lỗ hổng trong mã **không được trích xuất** hoặc bị thiếu thông tin build/dependency.

Bài thuộc chương **SAST với CodeQL** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, người học cần hiểu sự khác nhau giữa **SAST** và **DAST**, thực hành **Semgrep, CodeQL, OWASP ZAP**, đọc kết quả, xác minh cảnh báo sai và đưa kiểm tra vào CI/CD. Tài liệu này tập trung vào **chuẩn bị đúng language, compiler, build system, source root, runner và database**, tạo nền tảng tin cậy trước khi phân tích kết quả CodeQL.

### Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Giải thích pipeline **source → extractor → database → query → SARIF**, và vì sao extraction khác query execution.
2. Chọn đúng language identifier, extractor, build mode **`none`**, **`autobuild`** hoặc **`manual`** tùy ngôn ngữ và phiên bản CodeQL.
3. Chuẩn bị JDK/Gradle/Maven, .NET SDK, C/C++ compiler, Go toolchain và môi trường tương ứng mà **không làm mất compiler tracing**.
4. Xây dựng quy trình trích xuất Java/Spring, Java/Kotlin, JS/TS và các ngôn ngữ khác với phạm vi kiểm tra xác định.
5. Tổ chức CodeQL cho **monorepo**, nhiều ngôn ngữ, generated code và build container/remote.
6. Phân biệt **database tạo thành công**, **extraction đầy đủ**, **query chạy thành công** và **upload SARIF thành công**.
7. Xử lý các lỗi `No source code was seen during the build`, Kotlin không được trích xuất, build cache, dependencies, RAM/disk, runner hoặc quyền CI.
8. Thiết kế smoke test, coverage gate và bài thực hành an toàn để kết quả CodeQL không tạo cảm giác an toàn giả.

**Giới hạn của ví dụ:** Các lệnh trong bài là **ví dụ cho repository mẫu, chủ yếu trên Linux runner**. Chúng **không được chạy trong quá trình biên soạn tài liệu này**. Phải đối chiếu `codeql version`, `--help`, tài liệu CodeQL đang dùng, hệ thống build thực và quyền sử dụng CodeQL CLI trước khi áp dụng. Trong bài, không yêu cầu quét mã nguồn ngoài phạm vi hoặc thử payload tấn công.

## 2. CodeQL database hình thành như thế nào?

CodeQL không đơn thuần grep một từ khóa. Với các ngôn ngữ được hỗ trợ, extractor tạo ra dữ liệu cấu trúc từ source, cú pháp, cấu trúc chương trình và thông tin liên quan; queries sau đó truy vấn database này để tìm patterns hoặc đường dữ liệu đáng nghi.

```mermaid
flowchart LR
    A["Checkout đúng commit / source tree"] --> B["Chuẩn bị SDK, dependencies, flags"]
    B --> C["CodeQL extractor + build mode"]
    C --> D[("CodeQL database + source archive")]
    D --> E["Query packs / query suite"]
    E --> F["Results: SARIF / CSV / BQRS"]
    F --> G["Triage + xác minh findings"]
    G --> H["CI gate + remediation"]
```

### 2.1. Bốn kết quả phải ghi riêng

| Bước | Điều đã xác nhận | Điều **chưa** được chứng minh |
|---|---|---|
| **CLI installed** | `codeql version` chạy được. | Ngôn ngữ/CLI license và DB extraction phù hợp. |
| **Database created** | Có thư mục database được CodeQL hoàn tất. | Mọi module, file và generated code đều đã được trích xuất. |
| **Query analyze completed** | Queries chạy được trên database đó. | Không có false negative do thiếu input/build context. |
| **SARIF uploaded** | Reporting API nhận kết quả trong một hệ thống. | Finding đã được kiểm tra hoặc database có coverage đầy đủ. |

**Không đồng nhất “no alerts” với “no vulnerabilities”.** CodeQL nhìn thấy **database được tạo**, không tự nhìn thấy mọi chương trình đang chạy trên production.

## 3. Trích xuất là gì, build là gì, scan là gì?

- **Source checkout:** lấy đúng commit/build tree, bao gồm submodule và file được tạo trước build nếu được phê duyệt.
- **Dependency resolution:** tải hoặc xác nhận thư viện và thông tin classpath/module import cần cho phân tích.
- **Build execution:** Gradle/Maven/MSBuild/CMake/Go tools… có thể gọi compiler, annotation processor hoặc generator.
- **Extractor/tracing:** CodeQL lấy dữ liệu cần thiết từ source hoặc quan sát compiler/build theo mode và ngôn ngữ.
- **Database finalization:** CodeQL hoàn tất dữ liệu đã trích xuất để queries chạy.
- **Analysis:** chạy query packs trên database, có thể cho cảnh báo và các đường source–sink.
- **Publishing:** chuyển kết quả tới dashboard/SARIF repository; đây là bước **sau** extraction.

Một pipeline có thể chạy `mvn test` hoặc `gradle build` thành công nhưng CodeQL **không quan sát được compiler** vì build chạy ở container khác, dùng cache hoặc chỉ chạy tests. Ngược lại, với một số language/mode, CodeQL có thể tạo DB **mà không cần build**. Cần chọn dựa trên dữ liệu CodeQL thực sự cần, không dựa vào việc team quen lệnh build nào.

### 3.1. Hai hướng trích xuất thường gặp

```text
Without build:
  repository + source discovery + dependency inference
                -> extractor -> database

With build/tracing:
  repository + toolchain + build commands
                -> observed compilation/extractor -> database
```

Không nên quy mọi ngôn ngữ thành hai nhóm “interpreted không cần build, compiled bắt buộc build”. CodeQL hiện hỗ trợ **`none` ở một số ngôn ngữ thường được biên dịch**, nhưng độ chính xác/độ đầy đủ phụ thuộc trường hợp.

## 4. Language identifiers phải chọn đúng

Theo tài liệu GitHub CodeQL CLI, các tên chuẩn thường gặp:

| Ngôn ngữ / loại mã | Identifier chính | Alias được tài liệu nêu |
|---|---|---|
| C và C++ | `c-cpp` | `c`, `cpp` |
| C# | `csharp` | — |
| Go | `go` | — |
| Java và Kotlin | `java-kotlin` | `java`, `kotlin` |
| JavaScript và TypeScript | `javascript-typescript` | `javascript`, `typescript` |
| Python | `python` | — |
| Ruby | `ruby` | — |
| Rust | `rust` | — |
| Swift | `swift` | — |
| GitHub Actions workflows | `actions` | — |

**Quan trọng:** chọn alias `java` không mặc nhiên có nghĩa “chỉ phân tích Java”, cũng như `javascript` không có nghĩa bỏ TypeScript. Phạm vi còn phụ thuộc **source files, extractor, build mode và config**. Với Java/Kotlin, **Kotlin không được bao phủ khi dùng Java no-build mode**; phải chọn cách build phù hợp để phân tích Kotlin.

Danh sách/khả năng có thể khác theo CodeQL bundle và cách chạy GitHub Action; **kiểm tra `codeql resolve languages` của bản thực tế** trước khi chốt CI.

### 4.1. Lệnh kiểm tra, không phân tích source

```bash
codeql version
codeql resolve languages
codeql resolve packs
codeql database create --help
```

Những lệnh này giúp inventory CLI/extractors/query packs và tùy chọn hiện có. Chúng **không chứng minh** DB sẽ chứa code, nhưng là điều kiện tiền đề có thể kiểm chứng.

## 5. Ba build mode: none, autobuild, manual

| Mode | Cách hoạt động | Khi nên cân nhắc | Rủi ro chính |
|---|---|---|---|
| **`none`** | Trích xuất không thực hiện build đầy đủ; ngôn ngữ có thể dùng suy luận dependencies/headers. | Bật nhanh cho language được hỗ trợ; repository có dependencies tương đối chuẩn. | Thiếu generated code, cờ biên dịch hoặc dependency resolution không chính xác. |
| **`autobuild`** | CodeQL thử phát hiện build system và chạy quy trình tự động. | Build thông dụng, project không cần bước bí mật/đặc thù. | Chọn sai module, toolchain, bước pre-build hoặc chỉ một language. |
| **`manual`** | Người vận hành chỉ định lệnh build và môi trường để CodeQL theo dõi. | Monorepo, custom build, compiler flags đặc thù, nhiều module, yêu cầu coverage rõ. | Cần bảo trì script, deps, thời gian và quyền CI; có thể mất tracing nếu build chạy nơi khác. |

### 5.1. Phải xác minh theo phiên bản và giao diện

Tài liệu **GitHub CodeQL Actions** nêu no-build cho **C/C++, C#, Java và Rust** ở **default setup** trong các trường hợp tương ứng. Trong khi đó, trang tham khảo lệnh **CLI `database create`** có danh sách build mode được mô tả riêng theo release, và việc hỗ trợ các mode ngôn ngữ có thể thay đổi. Vì vậy **không dùng một bảng tĩnh như chân lý cho mọi CLI version**. Kiểm tra docs của **CodeQL Action/CLI đúng phiên bản**, `codeql database create --help` và thực nghiệm trên code mẫu.

Các lựa chọn ổn định cần nhớ về bài toán này:

- Java: có hướng **`none`**, **`autobuild`**, **`manual`**.
- Kotlin: cần **build** để phân tích; `none` cho java-kotlin có thể chỉ phân tích Java và cảnh báo Kotlin bị bỏ sót.
- JavaScript/TypeScript, Python, Ruby: thường không cần compiler build để trích xuất source theo cách thông thường.
- C/C++, C#, Rust: có các khả năng no-build tùy release/config; nhưng macro, dependency, generated files có thể làm build-based extraction chính xác hơn.
- Go/Swift: xem hành vi autobuilder/manual tương ứng; Go extractor có đặc thù, không suy luận giống Java.
- Với matrix nhiều compiled languages, **chọn mode theo language**, không cho một lệnh autobuild mơ hồ xử lý mọi thứ.

Nguồn cần cập nhật khi dùng thật: [CodeQL for compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) và [Build options](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages).

## 6. Cây quyết định chọn mode trước khi tạo database

```mermaid
flowchart TD
    A["Repo có ngôn ngữ nào?"] --> B{"Language / CLI release cho phép none?"}
    B -- "Có" --> C{"Có Kotlin / generated code / flags đặc biệt?"}
    C -- "Không" --> D["Pilot none, đo coverage"]
    C -- "Có" --> E["Ưu tiên build-based extraction"]
    B -- "Không" --> E
    E --> F{"Build chuẩn, autobuilder nhận ra?"}
    F -- "Có" --> G["Pilot autobuild"]
    F -- "Không / custom / nhiều module" --> H["Manual command có trace"]
    D --> I["Kiểm tra files, deps, warnings, corpus"]
    G --> I
    H --> I
    I --> J{"Database + coverage đạt?"}
    J -- "Có" --> K["Pin mode và CI smoke"]
    J -- "Không" --> L["Sửa root/build/dep/tracing, thử mode khác"]
    L --> I
```

**Không cần chọn manual cho mọi project**; nó tăng quyền kiểm soát nhưng cũng tăng thời gian vận hành. Tuy nhiên, với hệ thống có generated DTO, compiler macros hoặc build nhiều bước, manual thường dễ **chứng minh phạm vi trích xuất** hơn.

## 7. W1 cho môi trường thực: hồ sơ chuẩn bị trích xuất

Trước khi mở CodeQL CLI, viết một hồ sơ rất ngắn:

```yaml
# Dữ liệu minh họa cho project giả, không phải cấu hình CodeQL.
extraction_plan:
  run_id: "CODEQL-EXTRACT-002"
  repository: "example/orders-monorepo"
  revision: "<approved-commit-sha>"
  environment: "isolated-ci"
  source_root: "."
  languages:
    - id: "java-kotlin"
      modules: ["orders-service", "import-worker"]
      build_mode: "manual"
      command: "./gradlew --no-daemon clean :orders-service:classes :import-worker:classes"
    - id: "javascript-typescript"
      modules: ["web"]
      build_mode: "none"
  artifact:
    database_location: "<CI-temp-directory>"
    retention: "short"
    contains_source_archive: true
  constraints:
    - "Do not run deployment or external integrations"
    - "Do not upload secrets or live customer data"
```

Đây là **kế hoạch ví dụ**, không có repository/CI thật trong bài; các module names và commands phải được thay theo build system của dự án.

### 7.1. Sáu câu hỏi quan trọng

1. Repo chứa bao nhiêu language? Một language bị nhầm alias hoặc không được detect có mất coverage?
2. Build dùng Maven, Gradle, Bazel, Make, CMake, MSBuild, SwiftPM hay custom compiler?
3. Source được tạo trước build hay trong build? Generated code có cần phân tích?
4. Dependency manager cần mạng/secrets/private registry nào?
5. Build chạy **cùng process/host/container instrumented** hay từ remote daemon?
6. Làm thế nào chứng minh database chứa những file/operation quan trọng?

## 8. Chọn CodeQL bundle, quyền sử dụng và runner phù hợp

### 8.1. Kiểm tra bundle và license use case

Trước khi chạy CodeQL trên private/closed-source repositories, xác minh **điều khoản sử dụng CLI và entitlement của tổ chức** theo use case hiện hành. Repository queries/libraries có license khác với CLI/engine; việc binary chạy được không tự chứng minh quyền sử dụng trong mọi trường hợp thương mại.

Dùng **CodeQL bundle** có CLI và query/extractor versions tương thích, pin bằng release/digest theo quy trình. Tránh trộn CLI mới với query pack cũ mà không kiểm tra dependency/version.

### 8.2. Kiểm tra hệ điều hành

- **JDK/JRE:** phiên bản phù hợp với Java compiler/Gradle/Maven và CodeQL CLI của bundle.
- **Windows/macOS/Linux:** toolchain/compiler và system headers phù hợp project.
- **Linux libc:** CodeQL CLI có yêu cầu môi trường hệ thống; không giả định image Alpine/musl dùng giống glibc-based image.
- **Disk:** database, source archive, extracted relational data, compiler outputs và dependency cache có thể tốn đáng kể.
- **RAM/CPU:** build + extractor + query analysis cùng chia resource; tránh chạy hết concurrency khiến OOM.
- **Network:** dependency registries/private feeds theo quyền tối thiểu; không để job chưa tin cậy có cloud/admin secrets.

### 8.3. Mẫu inventory

```text
CLI version:       [capture codeql version]
CLI bundle digest: [approved SHA]
Runner OS/libc:    [e.g. Ubuntu version]
Java toolchain:    [java -version / javac -version]
Gradle/Maven:      [wrapper/version]
Database path:     [isolated tmp dir, not under target/build]
Source revision:   [full commit SHA]
Build profile:     [compile-only, no publish]
```

Khi chuyển runner, **không tái sử dụng kết luận “build đã quan sát đầy đủ”** nếu OS/compiler/container layout thay đổi.

## 9. Source root và output database phải đặt đúng chỗ

### 9.1. `--source-root` có nghĩa gì?

Theo CodeQL CLI, `--source-root=<dir>` xác định thư mục gốc của **mã nguồn được xét**; mặc định thường là working directory. Một phần source path trong kết quả được biểu diễn tương đối với gốc này. Nếu chạy từ subfolder không phù hợp, có thể bỏ qua service khác hoặc biến đường dẫn SARIF thành khó hiểu.

Ví dụ cấu trúc giả:

```text
orders-monorepo/
├── settings.gradle.kts
├── build.gradle.kts
├── orders-service/
│   └── src/main/java/...
├── import-worker/
│   └── src/main/kotlin/...
├── web/
│   └── src/...
└── security/
    └── docs/...
```

Với DB cho Java/Kotlin, source root có thể là checkout root `orders-monorepo/` và manual build bao gồm cả `orders-service` lẫn `import-worker`. Với TypeScript, cần kiểm chứng web source có được trích xuất khi DB tạo từ checkout root, hoặc tạo DB riêng với source root `web/` và quản lý paths tương ứng.

### 9.2. Không đặt DB vào thư mục build bị xóa

Lệnh `mvn clean` hoặc `gradle clean` có thể xóa một số thư mục output. Nếu đặt CodeQL database trong `target/` hay `build/` rồi chạy clean, database có thể bị xóa hoặc can thiệp.

Nên dùng thư mục CI tạm riêng:

```text
CI workspace/
  repository/       <- checkout / build scripts
  codeql-dbs/       <- CodeQL database directories
  codeql-results/   <- SARIF, warnings, coverage summary
```

`codeql database create` yêu cầu **đường dẫn DB mới**, không có sẵn; thư mục cha phải tồn tại. Không dùng `--overwrite` bừa trên đường dẫn tính từ biến PR không tin cậy vì có thể xóa dữ liệu không mong muốn.

## 10. Chọn `none`: nhanh, nhưng phải xét completeness

### 10.1. Khi nào phù hợp?

`none` có thể hữu ích khi cần bật CodeQL nhanh và tool hỗ trợ ngôn ngữ:

- Java thuần với cấu trúc chuẩn, dependency inference đủ tốt.
- JS/TS, Python, Ruby theo cơ chế trích xuất source phù hợp.
- C#/C++/Rust trong CodeQL Action/CLI releases hỗ trợ no-build và được kiểm chứng trong môi trường tương ứng.
- Dự án không phụ thuộc mạnh vào generated code, compiler flags đặc biệt hoặc build side effects.

### 10.2. Các điều dễ mất

- **Generated sources:** code do annotation processor, OpenAPI/GraphQL/protobuf tool hoặc templating tạo khi build có thể không có sẵn.
- **Classpath/dependencies:** thư viện riêng, annotation processing, module resolution có thể bị suy đoán.
- **C/C++ flags/macros:** nhánh `#if`, include search path, platform headers ảnh hưởng AST/analysis.
- **Multiple flavors/targets:** build variant khác có thể dùng source/cờ khác.
- **Kotlin:** mode `none` ở Java/Kotlin không phân tích Kotlin như build-based mode.
- **Custom language extensions:** extractor không hiểu toàn bộ code hoặc generated adapter.

### 10.3. Không đánh đổi coverage trong im lặng

Nếu chọn `none` vì runtime PR phải ngắn, ghi chính xác: “Java files được phân tích trong phạm vi X; Kotlin/generated code không cover theo mode đang dùng”. Có thể thêm **manual full scan trên main/nightly** để bù, nhưng phải đặt coverage và yêu cầu triage minh bạch.

## 11. Chọn `autobuild`: phù hợp khi cấu trúc chuẩn

`autobuild` tìm các dấu hiệu build system để tự chạy. Nó có lợi trong repository tương đối thông dụng, nhưng không tự hiểu nghiệp vụ hoặc mọi module.

### 11.1. Những chuẩn bị cần thiết

- Có build tool tương thích trên PATH và wrapper executable.
- Thư mục checkout đúng root, có project files/solution chính xác.
- Dependency registry truy cập được với credential scoped nhỏ.
- Environment variables cần cho compile đã được đặt (không dùng credential production).
- Build không phát webhook/email/deploy/thay dữ liệu thật.
- Không có artifact cache khiến compile bị bỏ qua hoàn toàn.
- Runner có đủ disk/RAM/time.
- Dùng log để xác minh **module nào đã được build**.

### 11.2. Monorepo có nhiều build system

Nếu root chứa nhiều ứng dụng Maven/Gradle hoặc nhiều project files, autobuilder có thể chọn đường build không như kỳ vọng. Không suy “Autobuild success” thành mọi module thành công; hãy kiểm tra compilation units/source counts và cân nhắc **manual command cho đúng modules**.

### 11.3. Giới hạn của heuristic

Autobuild không thể đoán được một lệnh bootstrap tự viết cần thiết cho generated code, build profile của doanh nghiệp hoặc targets đặc biệt. Từ chối dùng `autobuild` vô điều kiện chỉ vì nó giảm vài dòng YAML nếu database thiếu một phần code quan trọng.

## 12. Chọn `manual`: buộc lệnh build được CodeQL quan sát

Với ngôn ngữ build-based, `manual` cho phép chỉ rõ **lệnh compile thực sự**. CodeQL phải bắt đầu giám sát **trước** khi build chạy; build thường cần thực hiện trong cùng môi trường được instrument.

### 12.1. Lệnh tổng quát với CLI

```bash
# Chạy tại root checkout, trên Linux runner đã cài toolchain và CodeQL.
# ./codeql-dbs phải là thư mục cha đã tạo, DB java-db chưa tồn tại.
mkdir -p ./codeql-dbs

codeql database create ./codeql-dbs/java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes" \
  --threads=2 \
  --ram=4096
```

`--command` làm CodeQL chạy build trong môi trường có tracing; theo tài liệu CLI hiện hành, khi có `--command` không cần thêm `--build-mode manual`. Với Gradle multi-project, `classes` từ root có thể không bao gồm đúng mọi module tùy cấu hình; chọn tasks theo thực tế.

**Không copy lệnh vào production CI nếu Gradle build tạo tác dụng phụ ngoài compile.** Kiểm tra scripts, plugin hooks, test tasks và quyền runner.

### 12.2. Chạy build trước rồi mới tạo DB là sai đối với tracing

```bash
# PHẢN VÍ DỤ cho build-based extraction:
./gradlew clean classes
codeql database create ./codeql-dbs/java-db \
  --language=java-kotlin \
  --command="echo build-done"
```

Ở đây compiler đã chạy **ngoài quá trình tracing**; CodeQL chỉ thấy lệnh echo không có compilation. Database có thể rỗng/không đầy đủ.

### 12.3. Điều cần giữ trong cùng biên giới

- Build commands thực sự chạy khi CodeQL giám sát.
- Compiler process và child processes không bị đưa tới một remote environment ngoài tracing mà không cấu hình hỗ trợ.
- Source tree, toolchain và dependencies trùng với cấu hình cần phân tích.
- Build output không bị cache/skip làm mất compiler invocation.
- Logs đủ để giải thích tại sao một module không được compile.

## 13. Java/Spring Boot dùng Maven: ví dụ đầy đủ

Giả sử repository Maven có `pom.xml` và source dưới `src/main/java`.

### 13.1. Chuẩn bị

- Checkout đúng commit.
- Cài JDK đúng theo Maven Compiler Plugin / project toolchains.
- Có Maven wrapper hoặc Maven version đã pin.
- Cấp quyền chỉ đọc cho private artifact feed khi dependency cần.
- Nếu có annotation processors (Lombok, MapStruct, JPA metamodel…), xác minh chúng chạy theo build.
- Đảm bảo build không cần production DB hoặc secret để compile.

### 13.2. Lệnh manual trên Linux CI

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/orders-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests clean compile" \
  --threads=2 \
  --ram=4096
```

Với CI Windows dùng PowerShell hoặc CMD, phải thay syntax lệnh và executable `mvnw.cmd` phù hợp. Đoạn lệnh giả định repository có Maven wrapper; nếu không, dùng Maven được cài đúng version.

### 13.3. Multi-module Maven

```text
orders-parent/pom.xml
orders-api/pom.xml
orders-domain/pom.xml
orders-data/pom.xml
orders-worker/pom.xml
```

Nếu chỉ chạy `mvn -pl orders-api compile`, có thể thiếu các module phụ thuộc hoặc worker. Có thể dùng Maven reactor phù hợp, ví dụ `-pl orders-api,orders-worker -am`, nhưng phải xác minh những module đã được compile/traced.

### 13.4. Lỗi hay gặp

| Quan sát | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| `No source code was seen` | Lệnh không chạy compiler, cache, sai module. | Clean/rebuild đúng root trong tracer, xem logs. |
| Maven không tải dependency | Repo URL, proxy, credentials, chứng thư. | Scoped read-only mirror/secret, không tắt TLS verification. |
| JDK incompatible | Build target khác JDK trên runner. | Kiểm tra `java -version`, `mvn -version` và toolchains. |
| Generated DTO không có | Annotation processor chưa chạy/khác profile. | Bật đúng compile/processor profile, xác minh file. |
| Build compile thành công nhưng thiếu worker | Reactor chỉ chọn service khác. | Kiểm tra các modules compiled và source paths. |

## 14. Java + Kotlin với Gradle: ca dễ tạo false sense of security

### 14.1. Tình huống

```text
orders-service/src/main/java/.../OrderController.java
import-worker/src/main/kotlin/.../ImportHandler.kt
settings.gradle.kts
build.gradle.kts
```

Nếu dùng `build-mode: none` cho ngôn ngữ `java-kotlin`, tài liệu CodeQL nêu **Kotlin không được phân tích** và có warning; database có thể vẫn có Java.

### 14.2. Chọn manual build phù hợp

```bash
# Linux, runner dùng Gradle wrapper và JDK đã định nghĩa.
mkdir -p ./codeql-dbs

codeql database create ./codeql-dbs/java-kotlin-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean :orders-service:classes :import-worker:classes"
```

Lệnh chỉ là **mẫu**: tasks `classes` có thể kéo theo `compileJava`/`compileKotlin` nếu project dùng plugin Java/Kotlin JVM chuẩn, nhưng **không đảm bảo** tất cả code hoặc target flavor ở một cấu trúc Gradle tùy biến. Kiểm tra `build.gradle.kts`, task execution logs, source sets và output DB.

### 14.3. Không nhầm cảnh báo Kotlin với finding Java

| Tín hiệu | Ý nghĩa |
|---|---|
| “Kotlin files not processed without a build” | Coverage thiếu Kotlin; không phải lỗ hổng Kotlin. |
| Database Java có queries chạy | Java trong DB có thể được phân tích; Kotlin vẫn thiếu. |
| CodeQL báo 0 alerts | Không khẳng định Kotlin an toàn nếu Kotlin không được trích xuất. |
| Manual build Kotlin lỗi | Phải xử lý toolchain/dependencies/task; không bỏ qua status. |
| Gradle daemon/cached tasks làm compiler không chạy | Có thể thiếu tracing; xác minh `--rerun-tasks` nếu phù hợp, clean và logs. |

### 14.4. Gradle cache và incremental compilation

Nếu Gradle báo `UP-TO-DATE` hoặc `FROM-CACHE` cho nhiều compile tasks, một đường build-based extractor có thể **không thấy compiler invocation mới**. Cần kiểm tra:

- Có thể chạy clean build trong CI tạm?
- Cần `--no-build-cache`, `--rerun-tasks` hoặc reset build outputs cho PoC?
- Remote cache có làm các compilation units quan trọng bị skip?
- Java/Kotlin plugin hoặc Gradle daemon có chạy compile ngoài tracing?
- Có đủ resource để tạm chạy full build theo lịch nếu PR scan bị giới hạn?

Không tắt cache cho toàn doanh nghiệp một cách mù quáng; xác định **cache mode riêng cho CodeQL extraction job** và đo chi phí/coverage.

## 15. JavaScript và TypeScript: tập trung vào source và module resolution

JavaScript/TypeScript thường có thể tạo CodeQL database mà **không chạy build frontend**. Nhưng phải phân biệt:

- TypeScript source (.ts/.tsx) so với transpiled JavaScript generated (.js).
- Workspace packages trong monorepo (`pnpm`, `yarn`, `npm`).
- `tsconfig.json`, path aliases, project references, module resolution.
- Frontend vs Node backend sources.
- Build output `dist/`, `build/`, `coverage/` và third-party vendored source.
- API client code sinh từ OpenAPI, được lưu trong repo hay tạo trong build?
- Framework JSX/TSX và syntax theo compiler/extractor support.

### 15.1. Ví dụ CLI

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/web-ts \
  --language=javascript-typescript \
  --source-root=.
```

Chạy từ folder `web/` nếu chỉ cần đánh giá ứng dụng web, **hoặc** từ root monorepo nếu cần cả các `packages/*`. Khi khác source root, kiểm tra kết quả SARIF path và tệp quan trọng có nằm trong archive.

### 15.2. Không quét nhầm bundle sinh ra thay vì source

Nếu `dist/` hoặc `node_modules/` nằm trong scope, số lượng file/phát hiện có thể tăng do code bên thứ ba/trùng lặp, trong khi phần source chính chưa được mô hình hóa tốt. Cấu hình paths/exclusions phù hợp, nhưng **không exclude tất cả generated code khi chính generated route/mapper mới chứa hành vi nguy hiểm**. Cần ghi rõ lựa chọn và rationale.

## 16. Python và Ruby: không cần compile không có nghĩa khỏi chuẩn bị

Với Python/Ruby, CodeQL thường trích xuất source trực tiếp. Tuy nhiên:

- Repository có virtual environment, dependency lockfile hoặc code generator không?
- Python import/package layout, namespace packages và thư mục tests đã được tính?
- Ruby gems, autoloading và Rails conventions có yêu cầu cấu hình nào?
- Code paths nằm ngoài `--source-root` hoặc được sinh trong CI không?
- File template/config đóng vai trò security-sensitive có được extractor/query hỗ trợ không?
- Có phần native extension C/C++ cần language riêng không?

### 16.1. Ví dụ Python

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/python-db \
  --language=python \
  --source-root=.
```

Không chạy `pip install` bằng credential production hay `manage.py migrate` chỉ để trích xuất nếu không cần. Nếu workflow cần generate source/test fixtures, thực hiện trong sandbox và xem nguy cơ thực thi untrusted build scripts.

### 16.2. CodeQL khác SCA

CodeQL phân tích logic mã theo query/model, không thay thế kiểm tra CVE/version dependency (`SCA`). Cài đủ packages để tool resolve source không nghĩa đã đánh giá security advisories của các thư viện đó.

## 17. C/C++: compiler flags, headers, platform và build tracing

C/C++ thường nhạy với **macro, include path, target architecture và conditional compilation**.

### 17.1. Vì sao `none` có thể không đầy đủ?

Ở một số CodeQL Action/setup, no-build inference phân tích source dựa trên file extension và suy đoán compilation flags/headers. Với dự án có `#ifdef PRODUCT_ENTERPRISE`, custom generated headers hoặc cross-compilation, inferred config có thể không giống release thực.

### 17.2. Manual command cho CMake trên Linux

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/native-db \
  --language=c-cpp \
  --source-root=. \
  --command="cmake -S . -B build-codeql -DCMAKE_BUILD_TYPE=Debug && cmake --build build-codeql --clean-first --parallel 2"
```

Đây là ví dụ khi môi trường lệnh shell hỗ trợ `&&`; project thật cần CMake, compiler, generator và dependencies phù hợp. Trên Windows PowerShell 5.1, cú pháp nối lệnh và quoting khác; nên dùng build script được kiểm soát thay vì copy nguyên.

### 17.3. Những điểm cần ghi lại

- `CC`/`CXX`, compiler version và target triple.
- CMake cache/BuildType, defines và compiler flags.
- Generated headers/protobuf/flatbuffers.
- Include directories và sysroot/cross-toolchain.
- Các targets được build; library không được link vẫn có source cần phân tích?
- Build container/remote compilation có làm CodeQL mất compiler observation?

Một repo C++ có 15 targets nhưng CodeQL chỉ observe một CLI utility không thể được báo là **100% native code covered**.

## 18. C# / .NET: solution, SDK và dependency restore

### 18.1. Hệ sinh thái build

C# thường có `.sln`/`.csproj`, `global.json`, MSBuild/dotnet SDK, NuGet feeds và generated sources. CodeQL có thể hỗ trợ no-build ở một số mode và cần restore dependencies để nâng chất lượng; manual/autobuild giúp kiểm soát solution/target cụ thể.

### 18.2. Lệnh CLI minh họa

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/dotnet-db \
  --language=csharp \
  --source-root=. \
  --command="dotnet restore Orders.sln && dotnet build Orders.sln --no-restore"
```

Lệnh này giả định Linux shell, SDK và solution tên `Orders.sln`; nó **không chứng minh mọi project/target framework** được build. Với Windows-specific projects, chọn Windows runner có MSBuild/SDK phù hợp.

### 18.3. Tránh thiếu project

- Check source của những project không nằm trong solution.
- Multi-target `net6.0`/`net8.0` hoặc Windows framework cần compiler/runtime tương ứng.
- Private NuGet feeds cần token read-only có TTL và không echo.
- Razor/ASP.NET generated code có thể khác theo mode.
- Kiểm tra restore/cache và compilation output.

## 19. Go: hiểu ngoại lệ của extractor và build commands

Go có `go.mod`, workspaces, build tags và cấu trúc packages. Trích xuất CodeQL Go có các hành vi riêng; tài liệu build options nêu cách tiếp cận không hoàn toàn tương tự tracing compiler truyền thống.

### 19.1. Cần xác minh

1. `go version` phù hợp module.
2. `go.mod`/`go.work` và private modules được resolve.
3. Build tags, generated files và platform flags được xét.
4. Default extraction có/không bao gồm tests theo extractor options.
5. Vendored code có/không được include theo policy.
6. Output DB chứa các packages thực sự liên quan.

Theo tài liệu, Go có tùy chọn extractor như `extract_tests=true` để xét test files khi default không bao phủ, và `extract_vendor_dirs=true` nếu cần vendor directories; phải dùng **chỉ khi có mục tiêu coverage cụ thể** và xác nhận CLI release.

### 19.2. Mẫu bắt đầu

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/go-db \
  --language=go \
  --source-root=.
```

Khi cần kiểm soát targets/build tags, dùng build mode/command hoặc extractor options theo **CodeQL release**; không giả định một lệnh `go build ./...` tự động bao phủ tests hoặc vendor packages.

## 20. Swift, Rust và GitHub Actions workflows: xem khả năng theo version

### 20.1. Swift

Swift thường cần toolchain/Xcode hoặc SwiftPM đúng phiên bản, SDK/target phù hợp và build trong môi trường được hỗ trợ (nhiều dự án yêu cầu macOS runner). Autobuild/manual có thể phụ thuộc cấu hình project; hãy ghi scheme, workspace, platform và build command.

### 20.2. Rust

Tài liệu CodeQL Action hiện nêu khả năng **no-build** cho Rust ở default setup; **không suy rằng mọi CodeQL CLI version giống Action mặc định**. Cần kiểm tra Cargo workspace, features, `cfg` conditions, target-specific code, generated/build script output và hỗ trợ extractor của release đã pin.

### 20.3. GitHub Actions workflow language

CodeQL có language identifier `actions` ở một số bản. Phân tích workflow YAML là một loại SAST riêng; **không đồng nghĩa workflow build đã được CodeQL instrument**. Nếu muốn phân tích cả workflows và Java API, cần có **database/ngôn ngữ/queries** phù hợp, không chỉ một dòng `languages: java`.

### 20.4. Nguyên tắc chung

Nếu docs cho một bản mới nói hỗ trợ language/mode mà CI bundle đang cũ, **pin/upgrade có kiểm soát hoặc báo NOT_SUPPORTED_BY_CURRENT_VERSION**, không tự hạ safety gates để làm pipeline xanh.

## 21. Monorepo: một database lớn hay nhiều database?

Một monorepo có thể chứa:

```text
monorepo/
  api-java/
  worker-kotlin/
  web-typescript/
  cli-go/
  native-cpp/
  shared-schemas/
  infra-github-actions/
```

### 21.1. Chiến lược A — Database cluster

CodeQL CLI hỗ trợ `--db-cluster` với nhiều language identifiers, tạo subdatabase theo ngôn ngữ trong một root; cần xem sự kết hợp build commands và language modes được bản CLI hỗ trợ.

```bash
# Mẫu chỉ cho thấy cú pháp lựa chọn languages trong docs.
# Để dùng với compiled languages, phải thiết kế build commands phù hợp.
codeql database create ./codeql-dbs/all-languages \
  --db-cluster \
  --language=java-kotlin,javascript-typescript \
  --source-root=.
```

**Không mặc định command này sẽ phân tích Kotlin đúng**, vì Kotlin cần build và các language mode có thể yêu cầu lệnh rõ ràng. Đây là cấu trúc CLI, không phải PoC đã xác minh.

### 21.2. Chiến lược B — Tách database/job theo module

| Module | Language | Build mode dự kiến | Ưu điểm |
|---|---|---|---|
| `api-java` | `java-kotlin` | `none` nếu Java-only và coverage đủ | Nhanh trên PR. |
| `worker-kotlin` | `java-kotlin` | `manual` với Gradle | Bắt buộc build Kotlin. |
| `web-typescript` | `javascript-typescript` | No-build source extraction | Không phụ thuộc backend build. |
| `cli-go` | `go` | Theo extractor/version và module | Tách Go toolchain/cache. |
| `native-cpp` | `c-cpp` | `manual` CMake/Make | Giữ flags/platform. |
| `infra-github-actions` | `actions` | Theo support của release | Review CI workflow misconfig. |

**Lợi ích:** runner/toolchains phù hợp, job isolation, artifact trace riêng, dễ biết module nào hỏng. **Chi phí:** nhiều database, runner minutes, reporting categories và deduplication. Chọn theo quy mô/coverage.

### 21.3. Không bỏ qua code chia sẻ

Nếu `shared-schemas` chứa generated Java classes cho cả api và worker, hoặc shared C++ library được nhiều apps dùng, phải biết **nơi nào build/trích xuất nó**. Tách DB theo module có thể làm giảm ngữ cảnh liên module; cách bù là build đầy đủ trong DB chung hoặc dùng code model phù hợp với mục tiêu phân tích.

## 22. Tạo database trong container: điểm dễ mất tracing

### 22.1. Tình huống lỗi phổ biến

```mermaid
flowchart LR
    A["CodeQL chạy trên CI host"] --> B["docker run build-image"]
    B --> C["Compiler chạy bên trong container khác"]
    C --> D["Binary tạo thành công"]
    A -. "Không quan sát compiler" .-> C
    A --> E["Database thiếu/không có compilation units"]
```

Khi CodeQL CLI giám sát build ở host nhưng compiler thật chạy trong container/VM/remote daemon mà extractor không instrument được, build log vẫn `SUCCESS`, nhưng database có thể rỗng hoặc thiếu dữ liệu.

### 22.2. Hướng sửa

- Đặt CodeQL và compiler trong **cùng môi trường build container** khi được hỗ trợ.
- Đảm bảo source checkout, toolchain và output DB mount đúng chỗ.
- Không chạy nested container có privilege quá rộng chỉ để “cho tracing thấy compiler”.
- Nếu build dùng remote execution, xem tài liệu CodeQL về **indirect build tracing** hoặc cách hỗ trợ tương ứng của release, thay vì tự thiết kế bypass.
- Có thể chuyển từ `manual` sang `none` cho language hỗ trợ **chỉ sau khi đánh giá completeness tradeoff**.
- Dùng source fixture known positive để so sánh hai cách build.
- Ghi toolchain/container digest và audit network/secrets.

### 22.3. Không mặc định root/Docker socket

Một giải pháp troubleshooting kiểu “mount `/var/run/docker.sock` và cho runner privileged” có thể làm CI mất an toàn. Cần cân đối threat model, dùng isolated build runner và quyền tối thiểu. **Không đặt CodeQL extraction job của PR chưa tin cậy trên host có credential production**.

## 23. Dependencies, code generation và compilation side effects

### 23.1. Các loại dependency

| Loại | Ví dụ | Hành động |
|---|---|---|
| Compile-time libraries | Maven/Gradle, NuGet, Go modules | Pin/restore đúng version và repository. |
| Annotation processors | Lombok, MapStruct, Dagger | Xác minh generated code/model xuất hiện theo build. |
| Source generators | OpenAPI/GraphQL/protobuf/ANTLR | Chạy generator được phê duyệt trong sandbox. |
| Native headers | C/C++ system/SDK headers | Runner/platform trùng target. |
| Build tool plugins | Gradle/Maven custom plugins | Audit provenance và side effects. |
| Private registry secrets | Token artifact feed | Dùng read-only short-lived credentials. |
| Vendored third-party code | Source đặt trong repo | Xác định scope và risk/duplicate triage. |

### 23.2. Generated code có nên đưa vào DB?

Không có một câu trả lời cho mọi dự án:

- Generated DTO đơn giản có thể làm noise; vẫn cần hiểu nó tạo field và serialization behavior.
- Generated API handlers, schema validators, SQL clients và security middleware có thể ảnh hưởng flow thật.
- Nếu code generated nằm trong **release binary** và có policy logic, loại hoàn toàn khỏi phân tích có thể làm thiếu security evidence.
- Nếu generated code ngoài repo do CI sinh, no-build mode có thể không thấy nó.
- Khi suppress/exclude, cần ghi **lý do, owner, scope và coverage thay thế**.

### 23.3. Không chạy destructive/integration tasks ngoài scope

`mvn verify`, `gradle build`, `npm postinstall` hoặc generator custom có thể chạy tests, docker-compose, migrations, publish hoặc gọi dịch vụ ngoài nếu project cấu hình vậy. Trước khi dùng `--command`:

1. Audit build scripts và dependency lifecycle hooks.
2. Chọn compile-only tasks khi đủ trích xuất.
3. Dùng test DB/fixture, không production credentials.
4. Hạn chế outbound network, resource/time budget.
5. Cleanup build artifacts theo policy.
6. Đặt callback/writes vào sandbox được kiểm soát.
7. Ghi rõ steps nào được CodeQL theo dõi.

## 24. Build caching, daemons và incremental compilation

Caching thường làm CI nhanh hơn nhưng gây khó khi chứng minh compilation được quan sát:

| Tình trạng | Rủi ro extraction | Hành động |
|---|---|---|
| Java Gradle `UP-TO-DATE` | Compiler không chạy ở lần scan. | Clean/force compile trong job CodeQL nếu cần. |
| Remote build cache | Binary được tải về thay vì compile. | Đặt mode phù hợp và đo source coverage. |
| Maven incremental compilation | Một số files không được biên dịch lại. | Xác minh clean compile và modules. |
| CMake/Ninja cache | Target không rebuild. | Reconfigure/clean build directory riêng. |
| Remote build execution | Compiler chạy ngoài tracing. | Chuyển build vào instrumented environment/indirect tracing phù hợp. |
| Long-lived daemon | Build invocation ngoài job/bên ngoài instrumented context. | Xem process boundaries, dùng no-daemon nếu cần. |
| Node/TS generated code cache | Source mới không được sinh. | Chạy generator chuẩn hoặc xác nhận checked-in source. |

Mục tiêu không phải “tắt cache mãi mãi” mà là **tạo lại được DB với coverage nhất quán** và không cho một lần scan xanh nhưng trống vì compiler đã bị skip.

## 25. CodeQL CLI: quy trình tạo DB và xem help theo đúng version

### 25.1. Preflight commands

```bash
codeql version
codeql resolve languages
codeql resolve packs
codeql database create --help
```

### 25.2. Ví dụ Java no-build

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/java-none \
  --language=java-kotlin \
  --source-root=. \
  --build-mode=none
```

**Chỉ áp dụng khi CodeQL CLI release hỗ trợ** và repository chỉ cần Java no-build coverage. Nếu có Kotlin, ghi rõ Kotlin bị bỏ sót và chuyển sang build-based mode.

### 25.3. Ví dụ Java/Kotlin manual

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/java-build \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"
```

### 25.4. Ví dụ TypeScript no-build

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/typescript \
  --language=javascript-typescript \
  --source-root=./web
```

Các ví dụ giả định **trình tự CLI và thư mục tạm** nhất quán. Với dự án thật, nên chạy từ checkout root hoặc chỉ rõ đường dẫn tuyệt đối, bảo đảm parent path tồn tại, DB target chưa tồn tại và user CI có quyền ghi.

### 25.5. Tham số hay dùng

| Tham số | Ý nghĩa | Điều cần tránh |
|---|---|---|
| `--language` | Chọn extractor language. | Để autodetect sai/mất language. |
| `--source-root` | Xác định root primary sources. | Chỉ vào submodule không chủ ý. |
| `--db-cluster` | Tạo DB cho nhiều language. | Gộp build commands không phù hợp. |
| `--build-mode` | Chọn none/autobuild/manual theo support. | Dùng Kotlin none rồi tưởng đã scan Kotlin. |
| `--command` | Build command nằm trong tracing của CodeQL. | Build ở ngoài CodeQL hoặc echo thay compiler. |
| `--threads` | Gợi ý số threads. | Dùng hết CPU trên shared runner. |
| `--ram` | Gợi ý RAM MB. | Không biết giới hạn RAM thật của container. |
| `--overwrite` | Ghi đè DB hiện có. | Có thể xóa sai đường dẫn; không dùng tùy tiện. |
| `--no-cleanup` | Giữ dữ liệu phục vụ debug. | Tăng artifact nhạy cảm/dung lượng. |
| `--skip-empty` | Biến empty DB thành warning trong một số tình huống. | Không dùng để biến empty scan thành PASS. |

## 26. GitHub Actions advanced setup: ví dụ Java/Kotlin manual

Ví dụ YAML dưới đây minh họa chuỗi **checkout → setup JDK → CodeQL init → compile → CodeQL analyze**, trên trusted CI policy của tổ chức.

```yaml
# Ví dụ học tập: cần pin action SHA theo policy trong triển khai thật.
# Gradle module paths, JDK, branch và entitlement phải điều chỉnh.
name: CodeQL Java Kotlin Manual
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read
  security-events: write

jobs:
  codeql:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4

      - name: Configure JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Initialize CodeQL
        uses: github/codeql-action/init@v4
        with:
          languages: java-kotlin
          build-mode: manual

      - name: Compile all in-scope modules
        run: |
          ./gradlew --no-daemon clean \
            :orders-service:classes \
            :import-worker:classes

      - name: Analyze CodeQL database
        uses: github/codeql-action/analyze@v4
```

### 26.1. Lưu ý quan trọng với YAML mẫu

- Trình tự `init` **trước** build và `analyze` **sau** build rất quan trọng cho manual extraction.
- `github/codeql-action/init@v4`, `analyze@v4` là family dùng trong tài liệu hiện hành; chạy thật nên pin reviewed commit SHA và kiểm tra compatibility với runner/GitHub Enterprise.
- `actions/checkout@v4`, `setup-java@v4` cũng cần pin SHA/upgrade policy trong CI production.
- `security-events: write` phục vụ upload code scanning results khi quyền và entitlement cho phép. Với PR forks/quy định tổ chức, upload có thể bị hạn chế; không tự nâng token quyền cao để xử lý.
- **Không cấp staging API secrets** cho job CodeQL chỉ vì cần phân tích source.
- Nếu manual build chạy trên PR chưa tin cậy, build scripts/plugins vẫn là **code do contributor kiểm soát**; chạy trên runner cách ly, không có production secrets.
- JDK 21 là giả định cho ví dụ, không phải version bắt buộc của mọi project.
- Build tasks phải bao phủ mã Kotlin cần scan; kiểm tra output và warnings.
- Chỉ một language dùng ở ví dụ; với multi-language matrix phải quản lý build mode theo từng language.

### 26.2. Khi nào dùng default setup?

Default setup giúp bắt đầu nhanh nhưng có thể dùng no-build khi Java-only. Nếu repository thêm Kotlin, GitHub Docs lưu ý cần điều chỉnh/re-enable default setup để chuyển sang autobuild, hoặc dùng advanced setup. Không giữ mặc định cũ rồi tuyên bố coverage vẫn như trước.

## 27. GitHub Actions matrix: phân tích nhiều language đúng cách

Một repository có C++ và Java/Kotlin có thể cần runner và build commands khác nhau. Phác thảo matrix:

```yaml
# Phác thảo strategy; không phải workflow đầy đủ/copy-run.
strategy:
  matrix:
    include:
      - language: java-kotlin
        build-mode: manual
        runner: ubuntu-latest
      - language: c-cpp
        build-mode: manual
        runner: ubuntu-latest
      - language: javascript-typescript
        build-mode: none
        runner: ubuntu-latest
```

Trong workflow thật, `matrix.language` và `matrix.build-mode` được truyền vào CodeQL `init`, chỉ chạy lệnh build tương ứng khi cần và đưa `analyze` sau extraction. Nếu dùng nhiều jobs, đặt reporting category/correlation rõ để không gộp nhầm findings hoặc làm lần upload sau ghi đè kết quả trước.

### 27.1. Không dùng cùng một script cho mọi language

- Java/Kotlin: Gradle/Maven compile.
- C/C++: CMake/Make/MSBuild theo target.
- JS/TS: thường source extraction không cần compiler build.
- Python/Ruby: thường không cần build.
- Swift: có thể yêu cầu macOS/Xcode.
- Go: các tùy chọn extractor/build có đặc thù.

Một lệnh `mvn package` không thể thay thế bước trích xuất TypeScript frontend hoặc C++ native library ở module riêng.

## 28. Kiểm tra database sau creation: đừng dừng ở exit code 0

### 28.1. Những thông tin nên giữ

- Đường dẫn CodeQL database và language metadata.
- CLI version, extractor/query pack, build command và commit.
- Thời gian create/finalize, status và warnings.
- Số files/compilation units được trích xuất theo cách có thể quan sát từ logs/diagnostics.
- Những thư mục/source paths quan trọng có xuất hiện trong DB.
- Generated code và dependency paths phù hợp hay không.
- Cảnh báo missing Kotlin, failed parser, incomplete extraction.
- Có query execution/test corpus đúng và kết quả SARIF có thể đọc không.

### 28.2. Lệnh kiểm tra

```bash
# Thay đường dẫn bằng DB đã tạo thực sự.
codeql database info ../codeql-dbs/java-build
codeql database analyze --help
```

Các bản CodeQL CLI có thể có tùy chọn diagnostics khác nhau; dùng `--help` theo release khi cần output chi tiết, tránh hardcode command chưa kiểm chứng.

### 28.3. Kiểm tra archive/source

CodeQL database thường chứa **source archive** phục vụ hiển thị và truy vấn code; khi lưu DB như artifact cần coi nó có thể chứa **mã nguồn riêng tư và secrets**. Không upload toàn DB vào public artifact chỉ để hỗ trợ debugging; lưu report tối thiểu hoặc archive trong kho có quyền/retention phù hợp.

### 28.4. Positive control và negative control

**Positive control:** repository test chứa một case có rule CodeQL dự kiến phát hiện và file đó chắc chắn nằm trong scope. **Negative control:** code tương đương được sửa đúng, không nên bị rule báo. Hai case giúp phân biệt “scanner chạy đủ” với “truy vấn/ruleset không phát hiện vì chưa được cấu hình”.

## 29. Chất lượng trích xuất: đo theo file/module thay vì tổng alerts

Các KPI đầu tiên nên là **coverage của extractor**, không phải “số finding”:

| Chỉ tiêu | Đơn vị/bằng chứng | Cảnh báo |
|---|---|---|
| Expected source modules | Danh sách service/worker trong inventory. | Module quan trọng bị bỏ khỏi build. |
| Extracted primary files | Logs/source archive/DB metadata. | Số file trích xuất quá thấp. |
| Compilation units observed | Build trace và extractor diagnostics. | C++/Java build ở container khác. |
| Parser/extraction warnings | Cảnh báo theo language. | Kotlin not processed, unsupported syntax. |
| Dependency resolution | Build logs/manifest. | Missing private libraries dẫn đến model thiếu. |
| Generated source coverage | File expected sau generator/compile. | No-build không thấy code quan trọng. |
| Build target/variant coverage | Task/target matrix. | Chỉ compile development flavor. |
| Known positive detection | Fixture có finding mong đợi. | Rule/tracing/DB sai hoặc không đầy đủ. |
| Known negative behavior | Fixture an toàn. | FP hoặc model quá rộng. |
| Query and SARIF success | Analyzer exit/status, output. | Upload lỗi bị đánh nhầm extraction lỗi. |

### 29.1. Coverage ratio chỉ là chỉ báo

Nếu team biết cần phân tích 800 file primary source, nhưng DB/log chỉ cho thấy 520 file, tỷ lệ bao phủ **ước tính** là \(520/800=65\%\). Phải xem **file nào thiếu** thay vì chỉ cộng số, vì 5 file chứa auth logic có thể quan trọng hơn 100 generated DTO.

Không phát biểu một ngưỡng % chung là chuẩn bắt buộc của CodeQL. Tổ chức tự đặt gate theo mục tiêu rủi ro và kết hợp **critical-file checks**.

## 30. Lỗi `No source code was seen during the build`

### 30.1. Điều gì đã xảy ra?

Thông báo thường chỉ ra extractor không nhìn thấy source/compilation phù hợp để tạo DB cho ngôn ngữ/mode được chọn. Đây là **extraction/setup failure**, không phải “0 security issues”.

Nguyên nhân phổ biến:

1. Project không có code ngôn ngữ đã chọn trong source root.
2. Chọn sai language hoặc build chỉ các module khác.
3. Build không thực sự compile (cache, incremental, no-op, echo).
4. Build chạy ngoài môi trường instrumented (Docker/remote).
5. Compiler unsupported/invocation không được nhận diện.
6. Source nằm ngoài checkout/root hoặc generated trước/sau sai thời điểm.
7. Dependencies/build lỗi trước khi compiler chạy.
8. Build script chỉ test/lint mà không compile.

### 30.2. Quy trình triage

```mermaid
flowchart TD
    A["No source code was seen"] --> B["Xem CodeQL language + source root"]
    B --> C["Build command có gọi compiler?"]
    C --> D["Có compiler logs thật?"]
    D --> E["Chạy trong instrumented env?"]
    E --> F["Caches / generated sources / deps?"]
    F --> G["Tạo DB mới ở tmp sạch"]
    G --> H["Read diagnostics + known positive"]
    H --> I{"Extracted coverage đạt?"}
    I -- "Không" --> J["EXTRACTION_FAILED / block gate"]
    I -- "Có" --> K["Run queries / triage"]
```

**Không dùng `--skip-empty` để biến database rỗng thành thành công.** Theo CLI manual, tùy chọn này có thể cho warning thay vì fail với DB trống; quality gate cần vẫn xem đó là **NOT_COVERED/EXTRACTION_FAILED**.

## 31. Lỗi Kotlin bị bỏ sót dù Java scan có kết quả

Tình huống:

```text
repo/
  src/main/java/.../Api.java
  src/main/kotlin/.../AuthGuard.kt
codeql:
  languages: java-kotlin
  build-mode: none
```

**Kết luận hợp lý:** Java có thể đã được phân tích, nhưng Kotlin chưa được trích xuất đúng theo mode này. Việc scan không phát hiện AuthGuard lỗi **không nói gì về độ an toàn của Kotlin code**.

### 31.1. Cách sửa

1. Xác nhận Kotlin files thực sự thuộc build và source sets.
2. Chọn `autobuild` hoặc `manual` phù hợp với project.
3. Chuẩn bị JDK/Kotlin Gradle compiler versions.
4. Chạy compile trong CodeQL instrumented environment.
5. Xem warnings và source archive/DB.
6. Chạy known-positive Kotlin corpus nếu rule hỗ trợ.
7. Chỉ khi đạt mới báo Kotlin coverage PASS.

Nếu build công ty không thể chạy trong runner hiện tại, có thể báo **KOTLIN_NOT_COVERED** cùng kế hoạch hỗ trợ, không tự hạ priority của các findings Java.

## 32. Query packs và SARIF: tách khỏi lỗi database

Sau khi tạo DB, pipeline còn hai bước khác:

```bash
# Tài liệu mẫu; thay query pack bằng loại được CodeQL bundle xác nhận.
codeql resolve packs

codeql database analyze ../codeql-dbs/java-build codeql/java-queries \
  --format=sarif-latest \
  --output=../codeql-results/java-results.sarif
```

Lệnh yêu cầu query pack phù hợp đã có và thư mục output tồn tại. Với CodeQL bundle/CLI mới, kiểm tra `codeql database analyze --help`, query suite và `resolve packs` để dùng spec chính xác.

### 32.1. Hai lỗi không giống nhau

| Kết quả | Tầng lỗi | Hành động |
|---|---|---|
| DB trống hoặc không hoàn tất | Extraction/build. | Sửa source root/mode/compile/tracing. |
| Query pack không resolve | Pack dependency/CLI bundle. | Pin version/pack và kiểm tra license. |
| Query timeout/OOM | Analysis resources. | Chia jobs/tune memory/threads, kiểm tra expensive query. |
| SARIF không hợp lệ | Serialization/reporting. | Validate schema, output version. |
| Upload bị `403` | Permissions/entitlement API. | Sửa token upload đúng job; không kết luận query fail. |
| SARIF có 0 alerts, warnings nhiều | Có thể thiếu coverage, rule/corpus không phù hợp. | Điều tra, không tự PASS. |

### 32.2. SAST khác DAST ở tầng xác minh

CodeQL tìm **đường đi đáng nghi trong mã**, có thể gợi ý source/sink/flow; nó **không chứng minh** request có qua gateway/WAF, token/role đã đúng hoặc build ấy đang chạy ở production. DAST/API tests như ZAP giúp quan sát runtime trên target được phép, nhưng DAST không tự thấy các nhánh source chưa reach được. Hai hướng nên được **correlate**, không dùng một công cụ để phủ nhận kết quả của công cụ kia mà thiếu bằng chứng.

## 33. Tích hợp CodeQL vào CI/CD an toàn

### 33.1. Tách trích xuất khỏi triển khai

Job CodeQL thường chỉ cần:

- Read source/repository, cài CLI/extractor/query packs.
- Resolve build dependencies trong sandbox.
- Tạo database và chạy queries.
- Upload SARIF vào nơi được duyệt, nếu có entitlement/permission.
- Đọc kết quả và quyết định quality gate.

Nó **không cần** account Admin của API staging, quyền deploy production hoặc SSH key hạ tầng. Không đưa `STAGING_TOKEN`/production secrets vào source analysis job chỉ để dependency build “dễ chạy”; nếu private package cần, cấp scoped read-only token.

### 33.2. Untrusted pull request

Build scripts, plugins và package lifecycle hooks trong PR có thể thực thi mã chưa được review. Vì vậy:

- Không chạy build của PR trong runner chia sẻ secrets production.
- Đặt token CI `contents: read` khi đủ; chỉ cấp `security-events: write` khi job thực sự upload.
- Pin actions/bundle/image theo digest hoặc reviewed SHA theo policy.
- Tránh Docker socket/privileged container và cache cross-trust.
- Giới hạn egress và artifact access.
- Không coi CodeQL database/source archive là artifact công khai.
- Tách credential upload/báo cáo khỏi job chạy build PR khi chính sách yêu cầu.

### 33.3. Scan health gate

Quality gate nên chặn hoặc gắn REVIEW_REQUIRED nếu:

- Source root sai, language chưa được thiết lập.
- Database rỗng/incomplete/không finalized.
- Required modules chưa được trích xuất.
- Kotlin bị bỏ khi dự án có Kotlin.
- Build lỗi hoặc chỉ chạy cache no-op.
- Query pack không chạy, SARIF lỗi.
- Reporting không thành công nhưng dashboard vẫn hiển thị kết quả cũ.
- Source revision trong DB khác commit đang release.

Không dùng `continue-on-error` hoặc `|| true` để mọi lỗi tool trở thành “0 findings”.

## 34. Performance: chậm do trích xuất khác chậm do queries

Một đợt scan có thể tốn:

\[
T_{\mathrm{total}}=T_{\mathrm{checkout}}+T_{\mathrm{deps}}+T_{\mathrm{build/extract}}+T_{\mathrm{queries}}+T_{\mathrm{report}}
\]

### 34.1. Cần đo từng thành phần

| Thành phần | Thường do đâu? | Hướng tối ưu |
|---|---|---|
| Dependency restore | Maven/Gradle/NuGet/registry. | Scoped cache/mirror, pin lockfile, loại retry lỗi. |
| Compile/extract | Nhiều modules, generated code, cache bị tắt. | Chọn build tasks cần thiết, song song có kiểm soát. |
| Database import/finalize | Nhiều facts, I/O/disk/RAM. | Tối ưu RAM/threads/disk, tách language jobs. |
| Query run | Query packs nhiều hoặc data flow phức tạp. | Chọn suite phù hợp, nâng resource, phân tích expensive queries. |
| SARIF upload | API quota/network/permissions. | Tách reporting failure khỏi analysis và retry an toàn. |

### 34.2. Đừng tối ưu bằng cách bỏ code khỏi DB

Nếu build-based extraction mất 20 phút còn `none` mất 3 phút, hãy đo **critical paths, generated sources, Kotlin/flags và known-positive recall** trước khi đổi. Giảm thời gian nhưng bỏ auth-critical code là tradeoff phải được phê duyệt, không phải một cải tiến miễn phí.

## 35. Case study: Java Spring + Kotlin worker + React TypeScript

### 35.1. Hệ thống giả định

```text
orders-monorepo/
  settings.gradle.kts
  orders-service/
    src/main/java/.../OrderController.java
    src/main/java/.../OrderService.java
  import-worker/
    src/main/kotlin/.../ImportHandler.kt
  web/
    package.json
    tsconfig.json
    src/App.tsx
  generated-schemas/
    ...
```

Mục tiêu: kiểm tra SAST source/taint cho API + worker và web, sau đó dùng ZAP/fixture A/B trên staging để bổ trợ runtime theo đúng scope.

### 35.2. Phương án sai

- Chạy Java/Kotlin ở `none`.
- Chạy TypeScript extraction từ `orders-service/`.
- Không kiểm tra database files.
- Chạy CodeQL queries, thấy 0 alerts và đóng gate.
- DAST có auth 401 do token test hết hạn nhưng không ghi coverage.

Kết quả: **Kotlin không được trích xuất**, TypeScript có thể nằm ngoài source root, và DAST chưa kiểm tra protected APIs. Đây là **coverage failure**, không phải dấu hiệu hệ thống an toàn.

### 35.3. Phương án đúng hơn

1. Pin JDK, Gradle wrapper, CodeQL bundle và source commit.
2. Java/Kotlin DB: manual compile đúng `orders-service` và `import-worker`.
3. TypeScript DB: create riêng từ `web/` hoặc root có paths rõ.
4. Kiểm tra generated-schemas có ảnh hưởng code thực hay không.
5. Ghi warning/extracted file counts, dùng known-positive corpus.
6. Chạy query suites, xuất SARIF và kiểm tra upload success.
7. ZAP/API tests chỉ trên staging với token A/B hợp lệ; scan health độc lập.
8. Báo cáo findings cùng coverage và limitations; nếu scan hỏng phải block/review.
9. Khi sửa code, chạy positive/negative regression và scan lại trên build mới.

### 35.4. Bảng acceptance

| ID | Kiểm tra | Kỳ vọng |
|---|---|---|
| C01 | `codeql resolve languages` có `java-kotlin` và `javascript-typescript`. | PASS |
| C02 | Java/Kotlin manual DB build compile cả hai modules. | PASS |
| C03 | Không còn warning Kotlin bị bỏ do no-build. | PASS |
| C04 | TypeScript DB có App.tsx và source liên quan. | PASS |
| C05 | Generated code policy được thực hiện/ghi rõ. | PASS |
| C06 | Known positive/negative queries theo corpus. | PASS |
| C07 | Query execution và SARIF schema valid. | PASS |
| C08 | Build/commit/digest của DB khớp release. | PASS |
| C09 | Staging ZAP auth A/B đạt coverage cần thiết. | PASS hoặc NOT_COVERED rõ ràng |
| C10 | Mọi lỗi extraction/scan được phân biệt với 0 alerts. | PASS |

## 36. Bài thực hành A — Chọn build mode và giải thích

Với các repository giả định:

| Case | Dự án | Đề nghị ban đầu | Câu hỏi |
|---|---|---|---|
| A01 | Java/Spring Maven đơn giản | `none` | Có generated code/dependency inference cần verify? |
| A02 | Java + Kotlin Gradle | `none` | Kotlin có được bao phủ không? |
| A03 | C++ CMake với custom macros | `none` | Compiler flags/headers có được trích xuất đúng? |
| A04 | React TypeScript | `manual: npm run build` | Có cần build để extract TS source không? |
| A05 | Python backend | `autobuild` | CLI/extractor hỗ trợ gì; có cần compiler không? |
| A06 | .NET solution nhiều targets | `autobuild` | Có build đúng mọi project/framework không? |
| A07 | Go service có test files | Default extractor | Tests có trong phạm vi không? |
| A08 | Swift app iOS | Linux runner mặc định | Toolchain/OS/SDK có phù hợp không? |

### 36.1. Hướng giải

- **A01:** `none` có thể làm baseline; đo source/classpath/generated code và query corpus.
- **A02:** đổi sang build-based `autobuild/manual`; Kotlin không được phân tích trong `none` của Java/Kotlin.
- **A03:** nên thử manual CMake build/tracing trên platform đúng và so sánh output với no-build.
- **A04:** TS thường source extraction không cần chạy frontend bundle build; chọn scope/root và test module resolution.
- **A05:** Python thường trực tiếp từ source; xác minh CodeQL release và source root.
- **A06:** autobuild có thể chỉ chọn solution/project mặc định; dùng manual nếu multi-target khác biệt.
- **A07:** kiểm tra `extract_tests` option theo version và quyết định coverage tests cần thiết.
- **A08:** Swift build có yêu cầu toolchain/OS đặc thù, cần runner được hỗ trợ.

Không chấm chỉ một đáp án tuyệt đối: **bằng chứng DB và yêu cầu sản phẩm** mới quyết định mode có đạt hay không.

## 37. Bài thực hành B — Debug một database rỗng

### 37.1. Đề bài

Một pipeline trả:

```text
gradle :orders-service:classes UP-TO-DATE
No source code was seen during the build
codeql database create: FAILED
CI wrapper exit: 0 (script appended "|| true")
Dashboard: 0 CodeQL alerts
```

### 37.2. Nhiệm vụ

1. Nêu nguyên nhân khả dĩ ở `UP-TO-DATE` và compiler tracing.
2. Vì sao `CI wrapper exit: 0` không làm database hợp lệ?
3. Đề xuất lệnh/tác vụ build lại sạch trong môi trường CodeQL.
4. Chỉ ra `--source-root` phải trỏ vào đâu trong monorepo.
5. Nếu compiler chạy trong Docker container khác, cần thay đổi kiến trúc gì?
6. Cách chứng minh DB có source sau fix?
7. Test positive/negative control nào hợp lý?
8. Dashboard nên hiển thị trạng thái gì khi DB trống?

### 37.3. Gợi ý

- Tắt `|| true` cho đường kiểm tra quan trọng; giữ exit codes.
- Khởi tạo CodeQL **trước** build và compile thật trong instrumented environment.
- Với Gradle, cân nhắc `clean`/`--rerun-tasks`/`--no-build-cache` khi cần; chỉ trong job CodeQL và theo chính sách chi phí.
- Xem compiler logs, source count/DB info và known positive.
- Không đưa database output vào `build/` bị dọn.
- Ghi **EXTRACTION_FAILED** hoặc **REQUIRED_COVERAGE_MISSING**, không báo “CodeQL PASS”.

## 38. Bài thực hành C — Thiết kế pipeline cho monorepo

Giả sử tổ chức có:

- `api-service` Java/Spring.
- `worker` Kotlin.
- `web` TypeScript.
- `native-filter` C++.
- Phép kiểm thử API staging với user A/B để xác minh BOLA.

**Nhiệm vụ:** xây bảng cho từng language gồm: source root, CodeQL build mode, build command, runner/toolchain, expected module count, dependency restoration, scan corpus, resource budget, security boundary và reporting category.

### 38.1. Mẫu lời giải

| Language | Mode | Lệnh/runner | Evidence cần có |
|---|---|---|---|
| Java/Kotlin | Manual | Gradle + JDK được pin trên isolated Linux runner. | API Java và worker Kotlin source/compiled units đều thấy trong DB. |
| TypeScript | No-build | Extract `web` bằng `javascript-typescript`. | TS/TSX files và module resolution được kiểm tra. |
| C++ | Manual | CMake/compiler đúng target platform. | Compilation units, macros và generated headers tương ứng build. |
| DAST bổ trợ | Không phải CodeQL build mode | ZAP/API tests trên staging, fixture A/B và scope. | Auth smoke/positive-negative owner checks, không 401 coverage gap. |

**Ràng buộc:** không dùng production secrets, không upload raw source archive công khai, không gọi endpoint ngoài scope; nếu một language không được scan thì report **NOT_COVERED** thay vì âm thầm coi pass.

## 39. Troubleshooting matrix — chẩn đoán theo tầng

| Triệu chứng | Tầng | Kiểm tra đầu tiên | Không nên làm |
|---|---|---|---|
| `codeql` command not found | Tool install/PATH | CLI bundle and runner PATH. | Cấp admin token để cài tool không rõ nguồn. |
| Unsupported language identifier | Extractor/version | `codeql resolve languages`. | Đổi sang alias khác mà không hiểu scope. |
| `No source code was seen` | Source/build tracing | Root, compiler invocation, caching, container boundary. | `--skip-empty` rồi PASS. |
| Kotlin warning on none | Build mode | Chuyển `autobuild/manual`. | Báo Kotlin đã được quét. |
| Compiler not detected | Toolchain/tracing | Build tool/remote execution/unsupported compiler. | Chỉ chạy build trước CodeQL. |
| Missing Java dependencies | Dependency resolution | Maven/Gradle feed, JDK, proxy. | Tắt TLS verification hoặc dùng prod secrets. |
| Generated code absent | Build steps | Annotation processors/generation tasks. | Exclude tất cả code generated mà không review. |
| C++ wrong macros | Compiler flags | Target/platform, defines, headers. | Giữ `none` và tin kết quả không có warnings. |
| Query pack not found | Analysis config | `resolve packs`, bundle versions. | Dùng empty query suite rồi PASS. |
| SARIF upload 403 | Reporting IAM | Token `security-events`/entitlement. | Nâng CI token lên org admin. |
| Runner OOM/disk full | Resources | DB size, build/cache, RAM/threads. | Giảm scope source tùy tiện. |
| DAST 401 | Runtime auth | Token/session/gateway/source. | Dùng CodeQL result thay cho authz testing. |
| Empty CodeQL alerts | Ambiguous | Coverage, corpus, query suite, warnings. | Kết luận source an toàn tuyệt đối. |

## 40. Checklist trước khi đánh dấu CodeQL extraction PASS

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Build/revision** | Source checkout đúng commit/tag/digest đang release? |
| **License/entitlement** | CLI/bundle được phép dùng cho repo và use case này? |
| **CLI/extractors** | Đã lưu `codeql version` và `resolve languages`? |
| **Query packs** | Có versions tương thích và expected queries? |
| **Language inventory** | Mọi Java, Kotlin, TS, C++, C#, Go… cần scan đã có kế hoạch? |
| **Build mode** | none/autobuild/manual được chọn theo language và version thực? |
| **Kotlin** | Không dùng Java no-build như bằng chứng Kotlin coverage? |
| **Root** | `--source-root`, monorepo paths và source sets đúng? |
| **DB path** | DB ở thư mục riêng, không bị `clean` xóa và không ghi đè vô ý? |
| **Toolchain** | JDK/Gradle/Maven/.NET/CMake/Go/Xcode phù hợp? |
| **Dependencies** | Private feeds read-only; dependency/classpath đủ? |
| **Build targets** | Các modules/variants/compilation units cần thiết đã build? |
| **Instrumentation** | Compiler chạy dưới CodeQL, không bị remote/container mất trace? |
| **Cache** | Không phải build `UP-TO-DATE` khiến compiler không chạy? |
| **Generated code** | Chính sách include/exclude có bằng chứng và rationale? |
| **Resources** | Disk/RAM/CPU/timeouts phù hợp; không OOM/partial DB? |
| **Warnings** | Không còn parser/extractor/unsupported-language warnings trọng yếu? |
| **DB validation** | `database info` và source checks đã xác nhận dữ liệu? |
| **Positive control** | Known vulnerable fixture có expected result? |
| **Negative control** | Known safe fixture không bị báo sai ngoài policy? |
| **Query execution** | Analysis và SARIF hoàn tất, query packs đúng? |
| **Reporting** | SARIF upload/error được tách khỏi extraction và query statuses? |
| **Data security** | Source archive/report chỉ lưu nội bộ, không raw secrets/PII? |
| **CI safety** | PR untrusted không dùng privileged runner/prod credentials? |
| **Coverage** | Critical source modules và Kotlin/other languages đã đủ? |
| **Gates** | Empty DB/tool failure không bị chuyển thành “0 findings PASS”? |
| **Remediation** | CodeQL findings được triage và bổ trợ bởi DAST khi thích hợp? |
| **Upgrade** | CLI/bundle/rules/build tool thay đổi có chạy lại corpus/coverage? |

## 41. Nguồn chính thức và cách sử dụng

Các tài liệu GitHub chính thức hữu ích để đối chiếu theo **bản CodeQL CLI/Action hiện hành**:

| Tài liệu | Nội dung nên kiểm tra |
|---|---|
| [Preparing your code for CodeQL analysis](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis) | CLI setup, source checkout, language identifiers, database creation và trích xuất. |
| [CodeQL CLI — database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | Cú pháp `--language`, `--command`, `--source-root`, `--build-mode`, `--db-cluster`. |
| [CodeQL code scanning for compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) | So sánh none/autobuild/manual trong GitHub Actions và giới hạn Kotlin. |
| [Build options and steps for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) | Từng compiler/build system, Kotlin, Go, C/C++, C#, Swift và Rust. |
| [Troubleshooting “No source code was seen”](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/no-source-code-seen-during-build) | Lỗi source/build/tracing và phương án kiểm tra. |
| [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) | Tham số/commands/diagnostics theo release. |

**Lưu ý phiên bản:** tài liệu CLI reference và GitHub Actions có thể thể hiện các mode khác nhau do thời điểm cập nhật, bối cảnh Action/default setup và hỗ trợ CLI. **Chỉ chốt cấu hình sau khi đối chiếu phiên bản cài thực tế và chạy PoC**; không coi một ví dụ YAML trong bài là cấu hình đã được kiểm thử.

## 42. Tổng kết

**Chuẩn bị extraction là nền móng của SAST với CodeQL.** Một query chính xác vẫn có thể bỏ sót lỗ hổng nếu database thiếu module, không quan sát compiler, không resolve dependencies hoặc dùng sai build mode. Hãy bắt đầu bằng **inventory ngôn ngữ, source root, build targets, CodeQL bundle, runner và dependency toolchain**, rồi chọn `none`, `autobuild` hoặc `manual` theo **ngôn ngữ và release cụ thể**.

Ba bài học quan trọng nhất: **(1)** Java có thể dùng no-build trong bối cảnh phù hợp nhưng **Kotlin cần build** để được phân tích; **(2)** compiled source cần nằm trong đường trích xuất/tracing mà CodeQL quan sát được, đặc biệt khi dùng Docker, remote build và cache; **(3)** `database created`, `query success`, `SARIF uploaded` và **coverage đạt** là bốn kết luận khác nhau.

Trong module **DEVSECOPS_SAST_DAST**, dùng **CodeQL** để phân tích cấu trúc và data flow trong source, kết hợp **Semgrep** để phản hồi quy tắc SAST nhanh và **OWASP ZAP/API tests** để quan sát runtime, authentication và authorization. Trước khi đóng một finding hoặc đưa gate sang màu xanh, phải có **bằng chứng database bao phủ mã quan trọng, known-positive/negative tests, cảnh báo extraction được xử lý, bản build được liên kết đúng và scanner failures không bị nhầm thành “không có lỗ hổng”**.
