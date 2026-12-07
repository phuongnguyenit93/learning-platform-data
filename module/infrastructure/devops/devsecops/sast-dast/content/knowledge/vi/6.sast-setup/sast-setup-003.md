# Chuẩn bị mã nguồn, phụ thuộc build và công cụ biên dịch cho scanner

Một lần chạy SAST chỉ đáng tin khi scanner thực sự **đọc đúng mã cần kiểm tra và hiểu đủ ngữ cảnh để áp dụng các quy tắc bảo mật**. Lệnh quét kết thúc thành công chưa chứng minh điều đó: pipeline có thể checkout sai commit, bỏ qua submodule, dùng sai phiên bản trình biên dịch, không tải được dependency riêng hoặc chỉ trích xuất một phần module.

Trong phần **Thiết lập SAST** của module DevSecOps SAST/DAST, bài học này trình bày cách chuẩn bị **mã nguồn**, **phụ thuộc build**, **toolchain biên dịch** và **môi trường scanner**. Bạn sẽ thấy vì sao Semgrep thường có thể quét trực tiếp source, trong khi những chế độ phân tích của CodeQL hoặc công cụ gắn với trình biên dịch có thể cần bước build/extraction phù hợp. Việc chuẩn bị này giúp đọc đúng báo cáo, xác minh cảnh báo sai và đưa phép kiểm tra vào CI/CD; DAST bằng OWASP ZAP sẽ tiếp tục kiểm tra hành vi của bản ứng dụng đã triển khai ở bước khác.

Sau bài học, bạn có thể:

- Liệt kê điều kiện cần để một lượt SAST có đầu vào đầy đủ, tái lập được và gắn với đúng revision.
- Phân biệt các scanner chỉ cần cú pháp nguồn với scanner cần dependency, thông tin kiểu, database mã hoặc build.
- Chuẩn bị Git checkout, submodule, generated code, lockfile và private package registry cho phép quét.
- Xác định JDK, Maven/Gradle, Node.js, Python, .NET SDK, Go và C/C++ toolchain theo công nghệ dự án.
- Tạo và kiểm tra báo cáo Semgrep, CodeQL ở mức quy trình; nhận biết việc tạo file kết quả thành công nhưng phân tích thiếu mã.
- Thiết kế runner CI có quyền tối thiểu, tránh lộ secret và phân biệt lỗi setup với kết quả bảo mật.

## 1. “Sẵn sàng cho SAST” nghĩa là gì?

Hãy tưởng tượng pipeline in ra:

```text
Checkout: OK
Install dependencies: OK
Security scan: OK
Findings: 0
```

Thông báo này vẫn có thể sai về mức độ bao phủ nếu bước checkout chỉ lấy frontend, service Java không compile được hoặc scanner bỏ qua phần mã do lỗi parser. Trạng thái **không có finding** chỉ có nghĩa trong tập mã, rule và khả năng phân tích **thực sự đã chạy thành công**.

Một lượt SAST đủ điều kiện cần bốn nhóm đầu vào:

| Nhóm đầu vào | Câu hỏi bắt buộc | Bằng chứng nên lưu |
| --- | --- | --- |
| **Source snapshot** | Scanner đang nhìn đúng repository, commit, branch/PR head, module và generated code chưa? | Commit SHA, source root, file inventory, submodule revision |
| **Dependencies** | Thư viện và metadata cần cho parser/type resolution/build đã có đúng phiên bản chưa? | Manifest/lockfile, log dependency resolution, checksum/cache key nếu dùng |
| **Toolchain** | Ngôn ngữ, SDK, compiler, build tool và profile có tương thích không? | Compiler/SDK version, build command, build profile, exit code |
| **Scanner & rules** | Công cụ hỗ trợ ngôn ngữ/framework và chạy đúng rule/query pack trên source đó không? | Scanner version, rule/query version, warnings, analyzed files, report |

Những mục này **không giống yêu cầu DAST**. DAST cần ứng dụng chạy trên host được phép, có HTTP endpoint và tài khoản test nếu cần. SAST có thể phân tích trước khi triển khai; nhưng bước phân tích nguồn vẫn có thể phải chạy build để thu thập đủ thông tin ngữ nghĩa.

### Sơ đồ đầu vào và kết quả

```mermaid
flowchart TD
    A["Repository + revision chính xác"] --> B["Checkout đầy đủ các module cần quét"]
    B --> C["Manifest / lockfile / submodule / generated code"]
    C --> D["SDK + compiler + build tool"]
    D --> E{"Scanner cần build?"}
    E -- "Không, đủ parser/rule" --> F["Quét source"]
    E -- "Có" --> G["Build/extraction có kiểm soát"]
    G --> H["Database / AST / IR / thông tin kiểu"]
    F --> I["Áp rule và sinh finding"]
    H --> I
    I --> J["Xác minh coverage + warnings + báo cáo"]
```

Không phải công cụ nào cũng đi qua mọi nút. Ví dụ, scanner quét mẫu cú pháp có thể chỉ cần mã và parser; scanner phân tích liên hàm có thể cần thông tin kiểu, classpath hoặc build graph; scanner đọc bytecode lại cần artifact đã biên dịch. **Hãy xác định nhu cầu của đúng công cụ, ngôn ngữ và chế độ đang dùng** trước khi cài môi trường.

## 2. Hiểu ba kiểu chuẩn bị đầu vào cho SAST

### 2.1. Quét source trực tiếp

Công cụ quét source thường đọc tệp theo ngôn ngữ hỗ trợ rồi áp rule trên cú pháp hoặc mô hình luồng dữ liệu. Với **Semgrep**, nhiều rule có thể chạy sau khi checkout source, không cần dựng toàn bộ ứng dụng hay cấp kết nối database.

Ví dụ:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

Đây là lệnh khởi đầu minh họa. Cần xem log về số tệp được quét, ngôn ngữ, rule thực thi, tệp bị bỏ qua và lỗi parse. Một số tính năng chuyên sâu, rule hoặc chế độ sản phẩm có thêm yêu cầu; không suy từ lệnh đơn giản rằng Semgrep hỗ trợ mọi kiểu phân tích mà không cần ngữ cảnh dự án.

### 2.2. Quét cần thông tin kiểu, dependency hoặc build

Một call như `service.execute(value)` có thể trỏ đến nhiều implementation. Để theo luồng dữ liệu liên hàm, scanner có thể cần biết:

- Kiểu thật của `service` và phương thức nào được gọi.
- Annotation, symbol, classpath và library declarations.
- Mô hình framework hoặc lời gọi qua dependency injection.
- Kết quả của code generation, compilation, macro hoặc build profile.
- Quan hệ giữa controller, service, repository và thư viện.

**CodeQL** trích xuất mã thành database phục vụ truy vấn. Cách tạo database và yêu cầu build khác nhau theo ngôn ngữ cũng như chế độ extraction. Với những ngôn ngữ được biên dịch như Java, C/C++ hoặc C#, một số chế độ có thể cần thực hiện build để extractor quan sát đầy đủ compilation units. Với Python và một số ngôn ngữ khác, có thể trích xuất source mà không cần compiler theo kiểu Java.

Tệp `codeql.sarif` được tạo không chứng minh database đã chứa mọi module được yêu cầu; phải kiểm tra cả bước extraction.

### 2.3. Quét từ bytecode hoặc artifact

Một số công cụ phân tích `.class`, `.jar`, .NET IL hoặc artifact khác thay vì chỉ đọc mã nguồn. Với loại này, **bản build đúng revision** là đầu vào trọng yếu:

- Dùng đúng phiên bản JDK/SDK và tham số build.
- Build đúng các module và build variant.
- Không đưa nhầm artifact cũ từ cache hoặc release trước.
- Giữ metadata ánh xạ source–artifact nếu công cụ cần đưa finding về file/dòng.

Bytecode scanning **không tự đảm bảo** phát hiện thêm mọi lỗi; một số thông tin source và framework có thể khó khôi phục sau biên dịch. Cũng không nên coi quét bytecode là chức năng mặc định của Semgrep hoặc CodeQL chỉ vì chúng đều là SAST.

## 3. Chuẩn bị mã nguồn: đúng revision, đúng phạm vi

### 3.1. Định danh snapshot trước khi quét

Đối với một pull request, hãy ghi ít nhất:

| Thuộc tính | Ví dụ | Tại sao quan trọng |
| --- | --- | --- |
| Repository | `commerce-platform` | Tránh dùng nhầm checkout |
| Commit SHA | `abc123…` | Tìm đúng mã đã phân tích |
| PR head / merge commit | Head cụ thể hoặc commit hợp nhất do CI tạo | Không nhầm kết quả của base với mã sau thay đổi |
| Source root | `services/order-api` hoặc `.` | Biết scanner nhìn phần nào |
| Module/target | `api`, `shared`, `worker` | Đối chiếu các service đã bao phủ |
| Rule/tool version | Version cụ thể của scanner và rules | So sánh kết quả đúng điều kiện |
| Build variant | `staging`, `release`, profile phù hợp | Generated code và compile flags có thể khác |

Các lệnh Git đọc thông tin trong checkout hiện tại:

```bash
git rev-parse HEAD
git status --short
git submodule status
```

`git status --short` giúp thấy tệp chưa commit hoặc bị sửa trong workspace; `git submodule status` hữu ích khi dự án dùng submodule. Trong CI nên bắt đầu từ workspace cô lập, tránh để thay đổi ngoài ý muốn làm scanner phân tích **khác** commit được báo cáo.

**Không dùng branch name một mình làm định danh chính**: nhánh có thể nhận commit mới hoặc bị force-push. Báo cáo nên gắn với commit SHA thực của lượt chạy.

### 3.2. Chọn nguồn cần đưa vào

Một monorepo minh họa:

```text
commerce/
├── services/
│   ├── order-api/           # Java / Maven
│   ├── notification/        # TypeScript / Node.js
│   └── reporting/           # Python
├── packages/shared/         # Code dùng chung
├── infra/                   # Cấu hình triển khai, IaC
├── generated/               # Code sinh từ schema/tool
├── docs/
└── security/
    └── rules/               # Rule nội bộ
```

Nếu chỉ checkout `services/order-api` mà rule cần tham chiếu `packages/shared`, đường dữ liệu qua thư viện có thể không được phân tích đầy đủ. Ngược lại, đưa cả thư mục build output và vendor vào scanner source có thể gây nhiễu hoặc kéo dài thời gian.

Lập một **inventory** của mã cần quét: module sản phẩm, thư viện dùng chung, mã sinh, và những thư mục bị loại khỏi scope với lý do rõ ràng.

### 3.3. Các nguồn dễ bị thiếu

- **Git submodule:** checkout repository chính không luôn bảo đảm submodule đã được lấy đầy đủ; phải kiểm tra revision của submodule.
- **Git LFS:** một số tệp có thể chỉ hiện pointer nếu runner không lấy nội dung LFS. Hãy kiểm tra đó là input mã/binary cần thiết hay dữ liệu lớn ngoài scope.
- **Sparse checkout:** chỉ một phần tree có thể hiện trên đĩa; cần bảo đảm source root không bị thiếu module.
- **Generated code:** ví dụ Java annotation processor, OpenAPI client, protobuf, ORM generated classes. Nếu scanner cần code sinh để phân tích type/call graph, phải có bước tạo mã tương thích.
- **Template/embedded language:** một tệp giao diện có thể chứa HTML, JavaScript, SQL template hoặc ngôn ngữ nhúng; scanner cần hỗ trợ cú pháp đó.
- **Monorepo nhiều build root:** build mỗi service từ thư mục riêng; scan ở root không có nghĩa mỗi extractor đã cấu hình đúng.

### 3.4. Khi nào cần generated code?

Ví dụ một service gọi `PaymentClient` được sinh từ OpenAPI. Nếu lớp này được tạo trước build nhưng không có trong checkout, compiler hoặc extractor có thể báo thiếu symbol. Có hai lựa chọn tùy mục tiêu:

1. **Tạo code trước khi phân tích** theo đúng generator/version của dự án rồi bao gồm trong phạm vi cần thiết.
2. **Dùng thông tin dependency/artifact đã build** nếu công cụ hỗ trợ và giữ được khả năng giải quyết type/quan hệ cần thiết.

Không nhất thiết phải báo findings trên mọi dòng generated code; đôi khi chỉ cần generated code để giải quyết symbol. Tuy nhiên, loại trừ code sinh khỏi báo cáo và loại bỏ nó khỏi **ngữ cảnh phân tích** là hai lựa chọn khác nhau, có ảnh hưởng khác nhau tới coverage.

## 4. Chuẩn bị dependency và lockfile

Build và một số bộ phân tích cần resolve đúng **phụ thuộc trực tiếp lẫn bắc cầu (transitive dependencies)**. Nếu module dựa vào thư viện không có sẵn, extractor có thể mất thông tin kiểu, classpath hoặc không build được.

### 4.1. Phân biệt manifest, lockfile và artifact

| Hệ sinh thái | Manifest thường gặp | Thông tin khóa phiên bản hoặc nguồn resolved | Công cụ build/package |
| --- | --- | --- | --- |
| Java / Maven | `pom.xml` | Dependency resolution, effective POM; có thể dùng cơ chế khóa/kiểm soát nội bộ | Maven / Maven Wrapper |
| Java / Gradle | `build.gradle` hoặc `build.gradle.kts` | Gradle dependency locking hoặc catalog theo thiết kế | Gradle / Gradle Wrapper |
| Node.js | `package.json` | `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` | npm, pnpm, Yarn |
| Python | `pyproject.toml` hoặc `requirements.txt` | Lockfile theo Poetry/uv/Pipenv hoặc requirements pin theo dự án | pip, Poetry, uv… |
| .NET | `.csproj`, `.sln`, `Directory.Packages.props` | `packages.lock.json` nếu dùng lock mode | .NET SDK / NuGet |
| Go | `go.mod` | `go.sum` xác thực checksum; module graph/phụ thuộc do Go quản lý | `go` toolchain |
| C/C++ | CMake, Makefile, Meson… | Package lock/conan/vcpkg manifest theo hệ thống | compiler, linker, build generator |

**Không phải hệ sinh thái nào cũng có lockfile bắt buộc giống `package-lock.json`**. Ví dụ `go.sum` ghi checksum module được sử dụng, không phải một bản khóa mọi phiên bản theo cách giống npm lockfile. Với Maven, việc kiểm soát dependency thường phụ thuộc phiên bản khai báo, BOM, repository policy và khả năng tái lập dependency graph; không giả định `pom.xml` tự khóa toàn bộ bản snapshot hoặc version range.

Mục tiêu là **resolve cùng tập dependency được dự kiến cho build** và có dấu vết của những gì thực sự được sử dụng.

### 4.2. Tại sao thiếu dependency ảnh hưởng SAST?

Giả sử:

```java
import com.example.security.Sanitizer;

String result = Sanitizer.clean(rawInput);
database.execute(result);
```

Nếu scanner không thấy định nghĩa hoặc mô hình của `Sanitizer.clean`, công cụ có thể:

- Coi `clean` là hộp đen và giữ luồng taint → cảnh báo có thể nhiều hơn thực tế.
- Coi lời gọi là không biết và không theo đủ dataflow → bỏ sót.
- Không compile/extract được module.
- Chỉ báo tại vị trí sink nhưng thiếu đường chứng cứ để triage.

Đây là lý do **quét thành công một số file** không đủ nếu các thư viện cần thiết cho phân tích ngữ nghĩa không được resolve.

### 4.3. Cài dependency theo cơ chế tái lập

Ví dụ với Node.js sử dụng npm và có lockfile tương thích:

```bash
node --version
npm --version
npm ci
```

`npm ci` dùng dependency tree theo lockfile và thường phù hợp với CI hơn việc tùy ý cập nhật lockfile trong mỗi lượt quét. Nếu dự án dùng pnpm/Yarn, áp dụng cơ chế cài theo lockfile tương ứng, không trộn package manager.

Ví dụ với Java/Maven:

```bash
java -version
./mvnw --version
./mvnw -B -DskipTests compile
```

`./mvnw` chỉ tồn tại khi dự án có Maven Wrapper và runner sử dụng shell tương thích. Trên Windows, lệnh wrapper có thể là `mvnw.cmd`; với dự án không có wrapper cần Maven được cài và kiểm soát phiên bản. Bước `compile` minh họa việc kiểm tra compiler/dependency; tùy phân tích có thể cần profile hoặc lệnh build khác.

**Build reproducible** còn phụ thuộc plugin, repository, environment variable, toolchain, package checksum và network. Có lockfile nhưng build sử dụng plugin hoặc artifact “latest” không kiểm soát vẫn có thể biến đổi.

### 4.4. Dependency riêng tư: cấp quyền đọc trong đúng bước

Nếu package nằm trong private registry, scanner/build có thể cần token để tải. Credential nên:

- Chỉ có quyền **read** với repository/package cần thiết.
- Có TTL ngắn hoặc được cấp từ workload identity/secret manager.
- Chỉ được đưa vào step tin cậy thực sự tải dependency.
- Không xuất hiện trong source, command line được ghi log, SARIF, cache công khai hay artifact.
- Được thu hồi/xoay vòng khi không còn dùng; tránh để credential nằm trong tệp cấu hình được commit.

**Không nạp secret cho job chạy code PR không tin cậy từ fork** khi có khả năng code/script của PR đọc secret. Tách job/runner tin cậy và tuân theo mô hình quyền của nền tảng CI.

### 4.5. SAST và SCA khác mục đích

Tải dependency để SAST hiểu type/call graph không đồng nghĩa đã quét CVE trong dependencies. **SCA** là phép kiểm tra thành phần bên thứ ba; nên chạy riêng theo manifest, lockfile, SBOM hoặc artifact phù hợp. Hai báo cáo bổ sung nhau: SAST tìm mẫu/luồng lỗi trong code, SCA phát hiện phiên bản phụ thuộc có advisory đã biết.

## 5. Chuẩn bị compiler, SDK và build tool

Khi scanner cần phân tích kiểu hoặc theo dõi lệnh biên dịch, môi trường toolchain trở thành một phần của bằng chứng.

### 5.1. Đối chiếu toolchain với dự án

| Ngôn ngữ | Công cụ phổ biến cần xem | Thông tin phải khớp | Lỗi thiết lập điển hình |
| --- | --- | --- | --- |
| **Java/Kotlin** | JDK, Maven/Gradle, wrapper, annotation processors | Java language level, JDK, Gradle/Maven plugin, build profile | JDK thấp hơn yêu cầu, không resolve dependency, module chưa compile |
| **TypeScript/JavaScript** | Node.js, npm/pnpm/Yarn, TypeScript compiler, bundler | Node runtime, package manager, lockfile, `tsconfig` | Thiếu types, package manager sai, generated types chưa được sinh |
| **Python** | Python interpreter, môi trường ảo, dependency manager | Python version, optional extras, import roots | Parser không hỗ trợ syntax mới, import không resolve, thiếu dependency khi tool cần |
| **C#/.NET** | .NET SDK, MSBuild, NuGet | Target framework, SDK version, solution/project selection | Restore lỗi, target framework khác, solution thiếu project |
| **Go** | Go toolchain, modules, tags | Go version, build tags, `go.mod`, platform target | Build tags loại file, dependency chưa tải |
| **C/C++** | gcc/clang/MSVC, CMake/Make/Ninja, headers | Compiler flags, include paths, macros, target platform | Thiếu include, sai macro, thiếu compilation database/compile command |
| **Swift/Objective-C** | Xcode/Clang, SDK và target tương ứng | Platform SDK, build scheme/configuration | Thiếu SDK hoặc scheme không chứa target cần phân tích |

Không nhất thiết phải cài **mọi toolchain** cho mọi scanner. Một bộ kiểm tra pattern source có thể không dùng JDK dù source là Java; một extractor dựa vào build lại có thể yêu cầu JDK và Maven/Gradle chính xác.

### 5.2. Phiên bản và cờ biên dịch có thể đổi code được phân tích

Ví dụ Java sử dụng pattern matching hoặc cú pháp mới có thể không parse/compile bằng JDK cũ. Với C/C++, các macro tiền xử lý và include path quyết định nhánh mã hiện diện trong compilation unit. Với Go, build tags quyết định tệp nào tham gia build. Với C#, target framework ảnh hưởng API và các project được chọn.

Vì vậy cần lưu:

- Phiên bản compiler/SDK và đường dẫn tới toolchain được CI chọn.
- Build command, environment variables và target/platform nếu liên quan.
- Danh sách module và cấu hình/profiles được biên dịch.
- Các bước sinh source trước compile.
- Phiên bản dependency/plugin đã resolve.
- Exit code và log lỗi; tránh coi phần output cuối cùng là toàn bộ bằng chứng.

### 5.3. Kiểm tra toolchain cơ bản

Các lệnh sau chỉ dùng trên môi trường phù hợp với project:

```bash
java -version
mvn --version
node --version
python --version
dotnet --info
go version
clang --version
```

**Không cần chạy tất cả.** Chọn lệnh phù hợp. Với Java, Java runtime và Java compiler phải đáp ứng yêu cầu của dự án; lệnh `java -version` một mình không xác nhận `javac` hoặc build tool đã sẵn sàng.

Trên máy Windows, shell và tên executable khác Linux/macOS. Trong CI nên nêu rõ runner image/OS để người khác có thể tái lập môi trường.

## 6. Chọn chế độ build theo khả năng scanner

Một cách thực tế là chia pipeline SAST thành các mức:

| Mức | Đầu vào chính | Khi nên dùng | Điều cần đối chiếu |
| --- | --- | --- | --- |
| **Source-only** | Checkout source, rule pack và parser phù hợp | Kiểm tra cú pháp/mẫu lỗi nhanh trên PR | Rule, tệp bị bỏ qua, parser errors |
| **Source + dependency/type context** | Source cùng dependency và thông tin cấu hình | Khi rule cần classpath/type resolution hoặc liên file | Dependency resolution, import/module coverage |
| **Build-integrated extraction** | Source, compiler, build command, generated code | Khi extractor cần quan sát quá trình biên dịch | Số compilation units/module, build exit, log extractor |
| **Artifact/bytecode scan** | `.jar`/`.class`, .NET assembly hoặc binary hỗ trợ | Khi cần phân tích thứ đã đóng gói hoặc không có source đầy đủ | Artifact digest, source mapping, target platform |

Chọn mức theo **thực tế công cụ hỗ trợ**; không giả định level càng cao luôn cho kết quả tốt hơn ở mọi loại lỗi. Một rule source-specific có thể hiểu framework tốt hơn công cụ chỉ xem bytecode, trong khi phân tích bytecode có thể thấy mã được sinh mà source scan không đưa vào.

### 6.1. Build thành công không đủ nếu extractor thiếu module

Giả sử CI build ứng dụng Java ở `services/order-api` thành công, nhưng CodeQL database được tạo khi runner đứng ở `services/notification`. Báo cáo có thể hợp lệ về cú pháp nhưng không liên quan tới service muốn kiểm tra.

Khi đọc log, hãy xác định:

1. Source root của database.
2. Build command được scanner thực sự thực thi/quan sát.
3. Những module hoặc source file được extractor xử lý.
4. Parse/extraction warnings, lỗi thiếu dependency.
5. Query pack được chạy và số finding.
6. Commit SHA và build profile tạo ra đầu vào.

**Không suy từ việc SARIF tồn tại rằng mọi tệp đã đi vào database.**

## 7. Ví dụ thực hành Java: chuẩn bị build cho CodeQL

Giả sử một service API Java có cấu trúc:

```text
orders-api/
├── pom.xml
├── mvnw
├── .mvn/
│   └── wrapper/
├── src/
│   ├── main/java/
│   │   └── example/orders/
│   │       ├── OrderController.java
│   │       ├── OrderService.java
│   │       └── OrderRepository.java
│   └── test/java/
└── target/              # Output build, thường không commit
```

Service xử lý `GET /api/orders/{id}`. Scanner muốn lần đường dữ liệu từ tham số URL qua controller/service đến JDBC query ở repository. Phân tích sâu có thể cần giải quyết các class, annotation và dependency của framework.

### Bước 1. Xác minh checkout và môi trường

```bash
git rev-parse HEAD
java -version
./mvnw --version
```

Kiểm tra dự án có Maven Wrapper được quản lý không, JDK tương thích và môi trường có thể resolve dependency.

### Bước 2. Kiểm tra build riêng để chẩn đoán (khi cần)

```bash
./mvnw -B -DskipTests compile
```

Nếu bước này lỗi, đọc log thay vì bỏ qua. Ví dụ:

```text
error: release version 21 not supported
```

Lỗi này có thể xuất hiện khi compiler/JDK đang chạy không đáp ứng release target của dự án. Cách sửa là chọn toolchain phù hợp, không hạ `source/target` tùy tiện chỉ để scanner chạy.

**Chú ý:** Một số quy trình CodeQL cần quan sát **lệnh build diễn ra trong lúc database được tạo**. Build một lần ở bước riêng rồi không build lại dưới quá trình extraction có thể khiến database thiếu dữ liệu ở chế độ manual build. Bước kiểm tra build ở đây chỉ nhằm chẩn đoán; cách tạo database chính thức phụ thuộc chế độ được chọn.

### Bước 3. Tạo database CodeQL với build command phù hợp

Ví dụ CLI dành cho môi trường đã cài CodeQL CLI, JDK và Maven:

```bash
codeql database create ./codeql-db --language=java-kotlin --source-root=. --command="./mvnw -B -DskipTests compile"
```

Ví dụ thể hiện cách cung cấp build command cho **một chế độ trích xuất dựa trên build**. Tùy phiên bản CodeQL và ngôn ngữ, có các chế độ build khác nhau; cần xác minh tùy chọn và chế độ được hỗ trợ trong CLI thực tế. Nếu chạy trên Windows PowerShell, có thể cần `mvnw.cmd` cùng cú pháp lệnh tương ứng.

Đối với dự án nhiều module, command phải chạy đúng parent build và profiles cần quét. Nếu build chỉ biên dịch module A, scanner không thể kết luận đã phân tích toàn bộ module B chỉ vì chúng cùng repository.

### Bước 4. Chạy truy vấn và xuất báo cáo

```bash
codeql database analyze ./codeql-db codeql/java-queries --format=sarif-latest --output=codeql-results.sarif
```

Query pack và version phải phù hợp môi trường CodeQL. Báo cáo SARIF giúp công cụ review hiển thị finding theo file/dòng và có thể chứa code flow khi query hỗ trợ.

Sau chạy, cần xác minh **database được tạo từ đúng mã**, build/extractor không bỏ sót module, query pack đã chạy và không có lỗi làm giảm coverage. Không xem số finding bằng không là lời bảo đảm hệ thống an toàn.

### Bước 5. Xử lý một finding có đường dữ liệu

Giả sử báo cáo chỉ đường:

```text
HTTP route param: orderId
    -> OrderController.getOrder()
    -> OrderService.find()
    -> OrderRepository.query()
    -> Statement.executeQuery(sql)
```

Cần mở mã đúng revision, kiểm tra `orderId` thực sự đến từ request, xem SQL có bị nối chuỗi và có parameterized query hay không, rồi kiểm tra phân quyền người dùng. Nếu đã xác nhận lỗ hổng, sửa code, bổ sung regression test và chạy lại SAST.

Trên staging được phép, có thể bổ sung DAST/kiểm thử API để xác minh hành vi của bản triển khai. Đây là bước **khác** việc chuẩn bị compiler/CodeQL database.

## 8. Ví dụ TypeScript và Python: không mặc định phải build như Java

### TypeScript

```text
web/
├── package.json
├── package-lock.json
├── tsconfig.json
├── src/
│   ├── api.ts
│   └── components/
└── generated/
```

Quy trình thường có thể là:

```bash
node --version
npm --version
npm ci
npx tsc --noEmit
semgrep scan --config auto --json --output semgrep-web.json src/
```

`npx tsc --noEmit` ở đây là bước **kiểm tra khả năng type-check** nếu dự án sử dụng TypeScript compiler, không phải yêu cầu bắt buộc của Semgrep source scan. Với Vite/Next.js/monorepo, build/typecheck có thể dùng các script của dự án thay vì gọi trực tiếp `tsc`. Cần kiểm tra code generated và các thư mục bị exclude.

### Python

```text
reporting/
├── pyproject.toml
├── src/reporting/
│   ├── api.py
│   └── repository.py
└── tests/
```

Python không dùng compiler Java cho source scan. Parser cần hỗ trợ cú pháp Python của project; nếu scanner cần resolve import hoặc chạy công cụ hỗ trợ, một môi trường với dependency đúng phiên bản có thể hữu ích.

Ví dụ Semgrep trên source:

```bash
semgrep scan --config auto --json --output semgrep-python.json src/
```

Nếu dùng CodeQL CLI để trích xuất Python, ví dụ cơ bản:

```bash
codeql database create ./codeql-python-db --language=python --source-root=.
codeql database analyze ./codeql-python-db codeql/python-queries --format=sarif-latest --output=python-results.sarif
```

Không nên suy rằng Python không có build script hay native extensions; một ứng dụng Python vẫn có generated code, dependency native, packaging và các bước setup cần xác minh. Chỉ là **kiểu toolchain và yêu cầu extraction khác Java**.

## 9. Chú ý đặc biệt với C/C++ và mã biên dịch có điều kiện

C/C++ phụ thuộc mạnh vào lệnh biên dịch cụ thể: include paths, preprocessor defines, standard version, target architecture và các tệp được build. Cùng source có thể dẫn đến nhánh mã khác nhau giữa Linux và Windows.

Ví dụ:

```cpp
#ifdef ENABLE_ADMIN_API
void registerAdminRoutes();
#endif
```

Nếu build profile dùng khi quét không định nghĩa `ENABLE_ADMIN_API` nhưng production lại bật, scanner có thể không thấy đúng đường mã. Những công cụ sử dụng **compilation database** như `compile_commands.json` có thể dựa vào đó để biết lệnh compiler cho từng translation unit; không phải mọi SAST đều hỗ trợ hoặc cần định dạng này.

Ví dụ CMake có thể tạo compilation database cho generator hỗ trợ:

```bash
cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```

Lệnh chỉ minh họa việc tạo metadata build; kiểm tra tệp thực tế, compiler, target và generator trước khi dùng với công cụ phân tích. Với MSVC hoặc generator không hỗ trợ xuất theo cách này, cần phương án tương ứng theo toolchain. Không mặc định tệp được tạo sẽ chứa đầy đủ mọi variant/target của sản phẩm.

### Khi build đa nền tảng

Nếu sản phẩm phân phối nhiều binary, nên lập ma trận:

| Target | Compiler/SDK | Cấu hình | Phạm vi phân tích |
| --- | --- | --- | --- |
| Linux x86_64 | Clang hoặc GCC theo build thật | Macro của Linux, feature flags | Module Linux |
| Windows x64 | MSVC/clang-cl theo dự án | Macro Windows, SDK Windows | Module Windows |
| Embedded/ARM | Cross-compiler theo thiết bị | Phần cứng và feature flags | Phần mềm thiết bị |

Quét một variant **không tự đại diện** cho tất cả variant còn lại.

## 10. Thiết kế môi trường CI an toàn và tái lập

Build/extraction đôi khi **thực thi script từ repository hoặc package**. Vì vậy công việc SAST, dù phương pháp phân tích là tĩnh, vẫn phải được chạy trong môi trường hạn chế quyền.

### 10.1. Cấu hình runner tối thiểu

- Chọn runner/container image có toolchain phù hợp, phiên bản được quản lý.
- Dùng workspace riêng cho job; tránh tái sử dụng tệp không kiểm soát từ một run cũ.
- Cấp quyền đọc repository và quyền ghi báo cáo tại vị trí cần thiết; chỉ bổ sung quyền upload SARIF nếu workflow yêu cầu.
- Đưa secret private registry vào đúng bước tin cậy cần tải dependency, không đưa vào toàn job nếu không cần.
- Cô lập job chạy mã PR không tin cậy; hạn chế network egress và truy cập hạ tầng nội bộ nhạy cảm.
- Giới hạn thời gian, CPU/memory/storage; theo dõi lỗi hết tài nguyên làm phân tích bị thiếu.
- Bảo vệ log, cache, artifact và thông tin người dùng; không in token hay nội dung xác thực.
- Quản lý tool/rule versions và lưu metadata để có thể tái lập.

### 10.2. Thứ tự pipeline khuyến nghị

```mermaid
flowchart TD
    A["Checkout đúng commit + modules"] --> B["Xác minh inventory / toolchain"]
    B --> C["Khôi phục dependency với quyền tối thiểu"]
    C --> D["Sinh source / compile nếu scanner cần"]
    D --> E["SAST: parse / extract / rules"]
    E --> F{"Có lỗi setup / extraction?"}
    F -- "Có" --> G["Báo scan incomplete, sửa môi trường hoặc chạy lại"]
    F -- "Không" --> H["Xuất report + coverage metadata"]
    H --> I["Triage, sửa code và test hồi quy"]
    I --> J["DAST staging khi cần xác minh hành vi"]
```

Nếu CodeQL ở chế độ manual build, hãy đặt lệnh build **trong chính bước database extraction** thay vì mặc nhiên compile xong rồi lại extract từ output. Nếu scanner quét source đơn thuần, có thể không cần chạy build; tiết kiệm chi phí và giảm bề mặt thực thi script bên thứ ba.

### 10.3. Pseudocode chính sách

```yaml
# Minh họa logic, không phải cú pháp workflow chạy được của một CI cụ thể.
sast_pipeline:
  checkout:
    revision: pull_request_head_sha
    include_submodules: when_required
    verify_source_inventory: true

  environment:
    runner_image: pinned_and_trusted
    toolchain: matches_project
    network: required_registries_only
    credentials: read_only_short_lived

  dependencies:
    use_lockfiles_when_available: true
    fail_on_resolution_error: true
    generate_source_if_required: true

  analysis:
    select_scanner_mode: source_or_build_integrated
    analyze_all_expected_modules: true
    fail_on_extraction_failure: true
    record_rule_and_tool_versions: true

  report:
    save: [findings, scanner_errors, analyzed_file_inventory]
    redact_secrets: true
    attach_commit_and_build_metadata: true
```

Những khóa ở trên chỉ thể hiện **ý định kiểm soát**, chưa phải định dạng cấu hình của GitHub Actions, GitLab CI, Jenkins, Semgrep hoặc CodeQL. Khi triển khai cần chuyển thành syntax được nền tảng hỗ trợ và kiểm tra quyền/chính sách runner thực tế.

## 11. Nhận diện lỗi chuẩn bị môi trường và cách xử lý

Không nên biến mọi lỗi setup thành “0 lỗ hổng”. Bảng này giúp xác định nguyên nhân trước khi triage findings.

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Scan báo 0 finding và chỉ quét rất ít tệp | Source root sai, exclude/ignore quá rộng, checkout thiếu module | Đối chiếu inventory và log scanned files; sửa scope |
| `Parser error` ở cú pháp mới | Scanner/parser không hỗ trợ phiên bản ngôn ngữ | Chọn scanner version/rule tương thích; ghi rõ giới hạn nếu chưa hỗ trợ |
| `Unsupported class file major version` hoặc lỗi release target | JDK/toolchain khác yêu cầu của project | Chọn đúng JDK và compiler target |
| Maven/Gradle không resolve dependency | Registry không kết nối, credential thiếu, repository version sai | Kiểm tra manifest, registry, quyền đọc và network; không công khai token |
| TypeScript báo thiếu type/module | Chưa cài dependency, lockfile không khớp, generated types chưa có | Cài theo lockfile, chạy bước generation cần thiết |
| CodeQL database có nhưng thiếu service | Build command chỉ biên dịch một module, source root sai hoặc extractor lỗi | Kiểm tra log database/extractor, mở rộng build target và quét lại |
| Scanner không phân giải lời gọi liên hàm | Thiếu type/classpath, framework model, dependency hoặc giới hạn engine | Bổ sung ngữ cảnh phù hợp; đánh giá rule và giới hạn phân tích |
| Kết quả khác hẳn giữa local và CI | Toolchain/rule/cache/commit/build flags không giống | Khóa phiên bản, log metadata, kiểm tra source snapshot |
| Một finding “biến mất” sau đổi cấu hình | File bị exclude, rule bị tắt, build profile bỏ module | Xác minh mã sửa thật và so sánh coverage trước/sau |
| Build stage bị timeout/thiếu RAM | Runner không đủ tài nguyên hoặc build script treo | Điều chỉnh tài nguyên/giới hạn và chạy lại; báo incomplete |
| SAST job đòi admin cloud | Cấu hình quyền quá rộng hoặc dependency thiết lập sai | Xác định thao tác thật sự cần, cấp quyền tối thiểu đúng step |
| Build output là bản cũ dù source mới | Cache khóa sai, không build lại module cần thiết | Xác minh artifact digest, cache key và quy trình invalidation |

### 11.1. “Build failed” và “finding detected” phải là hai trạng thái khác nhau

Ví dụ một job có trạng thái:

```text
[setup] checkout commit 8a7c... OK
[deps] resolve private registry FAILED
[extractor] 0 Java compilation units observed
[scan] 0 findings
```

Kết luận đúng là **phân tích Java không hoàn thành**; không được báo “không có lỗ hổng Java”. Pipeline nên fail hoặc đánh dấu incomplete kèm nguyên nhân và coverage gap.

Ngược lại:

```text
[setup] checkout commit 8a7c... OK
[deps] dependencies resolved
[extractor] expected modules observed
[scan] completed with 4 findings
```

Khi setup hợp lệ, mới có cơ sở triage bốn findings. **Số finding không nói lên lỗi nào thật**; vẫn cần xem rule, source→sink và điều kiện ảnh hưởng.

### 11.2. Vì sao code chưa compile vẫn có thể tạo finding?

Một SAST source-only có thể đọc file với cấu trúc cú pháp đủ hợp lệ để áp một số rule, ngay cả khi ứng dụng chưa build được do thiếu thư viện ở module khác. Kết quả này **vẫn có giá trị trong phạm vi rule/tệp đã phân tích**, nhưng không thể được diễn giải như phân tích toàn bộ đường gọi, kiểu và các module bị lỗi.

Khi review, phân biệt:

- **Phần đã phân tích và có bằng chứng**: các tệp/rule hoàn tất.
- **Phần chưa phân tích**: tệp bị exclude, lỗi parser/build hoặc module thiếu.
- **Phần phụ thuộc vào giả định**: kiểu, sanitizer và đường liên hàm chưa được xác minh.

## 12. Kiểm tra chất lượng đầu vào trước khi chặn merge

Một pipeline trưởng thành thường lưu **hai loại kết quả**:

1. **Security findings:** mã có đường dữ liệu hoặc mẫu nguy hiểm nào, severity/rule, trạng thái triage.
2. **Analysis health/coverage:** lần quét có phân tích đúng commit, module, rule, dependency và build target không; scanner có cảnh báo hoặc lỗi kỹ thuật nào?

### 12.1. Điều kiện PASS về kỹ thuật

| Điều kiện | Ví dụ minh chứng | Nếu không đạt |
| --- | --- | --- |
| Source revision đúng | Commit SHA khớp PR/release | Quét lại đúng commit |
| Danh mục module đủ | Log scanner/extractor khớp inventory | Bổ sung module hoặc ghi scope bị thiếu |
| Toolchain tương thích | JDK/Node/.NET version, build command hợp lệ | Sửa runner/toolchain |
| Dependencies được resolve | Build/extraction logs không có lỗi missing packages | Khôi phục dependency đúng phiên bản |
| Scanner/rules chạy thật | Scan completed, rule set và parser warnings rõ | Chẩn đoán rule/parser/scanner |
| Báo cáo tương ứng revision | SARIF/JSON có metadata bản quét | Tạo lại báo cáo đúng phiên bản |
| Secret được bảo vệ | Log/artifact không chứa credential | Thu hồi/khắc phục nếu đã lộ |
| Scope limitations được công bố | Danh sách module/exclude/known gaps | Không đưa kết luận vượt quá coverage |

Chỉ khi **analysis health** đủ tốt, đội mới nên diễn giải finding để chặn merge theo chính sách. Một finding đã xác nhận ở phần quét thành công có thể cần xử lý ngay dù phần khác của scanner lỗi; cần giữ cả hai loại tín hiệu.

### 12.2. Chuẩn hóa metadata của một lượt quét

Ví dụ báo cáo metadata tự mô tả:

```yaml
# Ví dụ định dạng ghi chép, không phải schema của Semgrep/CodeQL.
scan_run:
  repository: commerce-platform
  commit_sha: "8a7c...example"
  scanner: CodeQL
  scanner_version: "record-actual-version"
  language: java-kotlin
  source_root: services/order-api
  build_tool: maven-wrapper
  build_command: "./mvnw -B -DskipTests compile"
  expected_modules: [order-api, shared]
  observed_modules: [order-api, shared]
  dependencies_resolved: true
  extraction_errors: 0
  rule_pack: "record-actual-pack-and-version"
  report: codeql-results.sarif
  analysis_status: completed
```

Đây là một cấu trúc **giả định** dùng để giải thích thông tin nên ghi; giá trị thực cần lấy từ pipeline. Đặc biệt, `observed_modules` phải dựa trên log/artifact scanner, không tự sao chép từ `expected_modules`.

## 13. Thực hành tình huống: lần theo một scanner không thấy lỗi

### Tình huống A: Scanner chạy thành công nhưng bỏ qua module Java

Monorepo có `orders-api` (Java), `web` (TypeScript) và `notifications` (Node). CI chạy Semgrep chỉ ở `web/src`, kết quả 0 finding, rồi dashboard ghi “Toàn repo sạch”.

**Phân tích:** Phạm vi thực tế chỉ là frontend. Cần đối chiếu inventory, thêm scan cho các module khác với rule/ngôn ngữ phù hợp, ghi riêng coverage của từng module. Không suy 0 finding ở frontend là trạng thái của backend.

### Tình huống B: Lỗi Java compiler làm CodeQL trích xuất thiếu

Project yêu cầu JDK 21 nhưng runner dùng JDK 17, build báo không hỗ trợ source/release target. Cơ sở dữ liệu scanner được tạo không đầy đủ.

**Phân tích:** Fix toolchain theo yêu cầu build; đảm bảo build command được scanner quan sát trong chế độ extraction đã chọn; chạy lại và xác minh compilation units/module. Không đánh dấu CI xanh chỉ vì có SARIF rỗng.

### Tình huống C: Token private registry bị thiếu

Một dependency nội bộ không tải được trong PR của người đóng góp ngoài tổ chức. Người vận hành muốn đưa secret production vào mọi PR.

**Phân tích:** Không cấp secret nhạy cảm cho code PR không tin cậy. Xác định scan source nào chạy được không cần dependency, và thiết kế job tin cậy riêng nếu cần build/extract đầy đủ với token read-only, ngắn hạn, được bảo vệ. Lưu báo cáo rõ phần chưa phân tích cho PR không có quyền.

### Tình huống D: Generated code biến mất trong runner

Developer local build thành công vì đã sinh client từ protobuf, nhưng CI quét một checkout sạch không chạy bước generate; scanner báo thiếu type.

**Phân tích:** Bổ sung bước sinh code đúng generator/version và kiểm tra đầu ra, hoặc cung cấp artifact/dependency tương ứng. Xác minh module dùng generated code có được extractor phân tích đầy đủ.

### Tình huống E: Sau cập nhật Node.js, lượng finding thay đổi

Không sửa source, nhưng runner nâng Node.js, package manager và rule pack; báo cáo mới xuất hiện thêm cảnh báo.

**Phân tích:** Có thể do dependency tree, parser, rule hoặc source được generate khác. So sánh metadata trước/sau, build lockfile, tool versions, exclude và report; không mặc định mọi finding là “lỗ hổng mới do commit hiện tại”.

### Tình huống F: Scanner thấy sink nhưng không biết sanitizer

Code sử dụng hàm `cleanQuery` trong thư viện nội bộ; scanner thiếu định nghĩa thư viện nên báo đường input đến SQL.

**Phân tích:** Trước hết kiểm tra thư viện đã được đưa vào ngữ cảnh phân tích chưa. Sau đó xác minh `cleanQuery` có thực sự bảo vệ trước SQL injection không; nếu chỉ xóa dấu nháy thì có thể vẫn không an toàn. Cách xử lý thường đáng tin hơn là dùng parameterized query. Không loại finding chỉ vì hàm mang tên “clean”.

### Tình huống G: Quét đúng source nhưng sai profile

Release production bật module import file qua build flag, trong khi CI security scan build ở profile development không chứa module đó.

**Phân tích:** Cần đối chiếu target/profile của scanner với artifact sẽ triển khai. Có thể chạy nhiều matrix job theo build variant hoặc chọn profile phù hợp với đánh giá rủi ro. Nêu rõ biến thể không nằm trong coverage.

## 14. Bài tập tự triển khai trên một repository thử nghiệm

**Mục tiêu:** Thiết lập một vòng SAST có thể tái lập và chứng minh được scanner đã đọc mã gì. Dùng repository do bạn sở hữu hoặc được phép kiểm thử.

1. **Kiểm kê:** liệt kê modules, ngôn ngữ, build tools, manifests, lockfiles, thư viện dùng chung, source generated và thư mục ngoài scope.
2. **Ghi revision:** lấy commit SHA và xác minh workspace sạch; kiểm tra submodule/LFS nếu dự án dùng.
3. **Ghi toolchain:** xác định đúng JDK/Node/Python/.NET/Go/compiler theo tài liệu build của chính project, lưu phiên bản thực tế.
4. **Khôi phục dependency:** dùng lockfile/cơ chế restore phù hợp, với token đọc ngắn hạn nếu cần registry private.
5. **Chạy kiểm tra setup:** nếu scanner cần build, compile/extract dưới đúng cấu hình; xem lỗi missing symbols và generated sources.
6. **Chạy SAST:** sử dụng một bộ rule phù hợp với ngôn ngữ, xuất báo cáo vào thư mục riêng; tránh đưa credential vào báo cáo.
7. **Đọc kết quả:** ghi số module/tệp đã phân tích, các lỗi parser/extractor, finding và tool/rule version.
8. **Tạo thay đổi kiểm thử có chủ đích:** trong mã thử nghiệm, viết một truy vấn SQL ghép chuỗi; xem scanner có rule phát hiện không. Nếu không có finding, phân biệt do rule, scope hay engine.
9. **Sửa lỗi và chạy lại:** chuyển sang parameterized query, viết regression test và kiểm tra finding đã thay đổi đúng nguyên nhân.
10. **So sánh:** đổi build profile hoặc loại tạm một module trong bản thử nghiệm để thấy report/coverage thay đổi; khôi phục cấu hình trước khi kết thúc.

Bảng báo cáo thực hành:

| Hạng mục | Kết quả thực tế |
| --- | --- |
| Commit SHA / source root | Tự điền |
| Ngôn ngữ và module dự kiến | Tự điền |
| Toolchain & build command | Tự điền |
| Dependency/lockfile đã resolve | Có/không + bằng chứng |
| Scanner & rule version | Tự điền |
| Module/tệp thực sự phân tích | Tự điền từ log |
| Parser/extractor/build errors | Tự điền |
| Findings và trạng thái xác minh | Tự điền |
| Khoảng trống coverage còn lại | Tự điền |
| Điều kiện để chạy lại giống kết quả | Tự điền |

Không điền sẵn “PASS” nếu chưa thực sự kiểm tra. Mục tiêu không phải làm sao để scanner in ra **0 findings**, mà là có đủ bằng chứng để **tin hoặc giới hạn** kết luận của một lượt quét.

## 15. Checklist chuẩn bị SAST trước khi đưa vào CI/CD

### Source và phạm vi

- [ ] Checkout đúng repository, commit SHA và source root cần kiểm.
- [ ] Xác nhận những module/service được mong đợi có mặt trên đĩa.
- [ ] Kiểm tra submodule, Git LFS, sparse checkout và generated code khi có sử dụng.
- [ ] Biết rõ các file/module bị exclude hoặc không được parser hỗ trợ.
- [ ] Source snapshot gắn với revision/artifact dự kiến triển khai.

### Dependency và toolchain

- [ ] Đã xác định package manager và lockfile/cơ chế quản lý phiên bản.
- [ ] Dependency trực tiếp, bắc cầu và private registry được resolve theo chính sách.
- [ ] Credential tải dependency có quyền đọc tối thiểu và không bị ghi log.
- [ ] SDK/compiler/build tool tương thích với ngôn ngữ và build profile.
- [ ] Nếu scanner cần build, lệnh build/extraction chạy đủ module và không lỗi.
- [ ] Các phiên bản generated code, plugin và toolchain có thể tái lập.

### Scanner và báo cáo

- [ ] Scanner hỗ trợ ngôn ngữ/framework và rule/query pack đã chọn.
- [ ] Xác định chế độ source-only, type-aware, build-integrated hoặc artifact scan.
- [ ] Lưu scanner/rule version, danh sách source đã quét và warnings.
- [ ] Tách trạng thái **setup/extraction failed** khỏi **scan completed, zero findings**.
- [ ] Báo cáo SARIF/JSON gắn với đúng commit và được lọc thông tin nhạy cảm.
- [ ] Findings được kiểm tra cùng source→sink, điều kiện chạy và quyền liên quan.
- [ ] Có regression test, baseline và chính sách quét lại sau khi sửa.
- [ ] Nếu cần xác minh trên ứng dụng đang chạy, đã dùng DAST trong môi trường cho phép với tài khoản và dữ liệu test phù hợp.

### Ghi nhớ

- **Mã nguồn đúng revision, dependency đúng phiên bản và toolchain phù hợp** là nền tảng để tin vào kết quả SAST.
- **Semgrep** có thể quét nhiều rule trực tiếp trên source; **CodeQL** trích xuất mã thành database và yêu cầu chuẩn bị theo ngôn ngữ/chế độ phân tích. Đừng giả định mọi scanner cần build hoặc không cần build.
- **Build thành công, có report hoặc 0 finding** không đồng nghĩa scanner đã đọc đủ các module và hiểu mọi luồng dữ liệu.
- **CI runner có thể thực thi build script** trong quá trình thiết lập SAST; phải cô lập môi trường và bảo vệ secret, nhất là với PR không tin cậy.
- **Ghi nhận analysis health và coverage** cùng findings. Khi scanner thiếu dependency hoặc bỏ qua module, phải báo phạm vi chưa được kiểm.
- **SAST và DAST bổ sung nhau:** chuẩn bị nguồn giúp phân tích code có chất lượng, còn DAST kiểm tra hành vi phiên bản ứng dụng được triển khai trong phạm vi cho phép.
