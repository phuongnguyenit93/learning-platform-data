# Kiểm kê ngôn ngữ, framework, hệ thống build và kiểu dự án

## Mục tiêu bài học

Trước khi cấu hình **SAST (Static Application Security Testing)**, nhóm kỹ thuật phải biết **mình sẽ phân tích mã nào, mã được viết bằng ngôn ngữ gì, phụ thuộc vào framework nào, được build bằng công cụ gì và thuộc kiểu dự án nào**. Một repository có thể chứa nhiều dịch vụ, nhiều ngôn ngữ, mã sinh tự động và hạ tầng dạng mã. Nếu chỉ chọn công cụ rồi quét toàn bộ thư mục, kết quả có thể thiếu phạm vi, báo nhiều cảnh báo không liên quan hoặc thất bại khi trích xuất mã nguồn.

Bài học thuộc chương **Thiết lập SAST** trong module **DEVSECOPS_SAST_DAST**. Module cũng thực hành DAST với OWASP ZAP; tuy nhiên, ở bước này ta tập trung vào **kiểm kê phục vụ SAST bằng Semgrep, CodeQL và tích hợp CI/CD**. Bản kiểm kê về sau còn giúp xác định dịch vụ nào cần đưa lên môi trường kiểm thử DAST.

Học xong, bạn có thể:

- Lập danh mục repository, dịch vụ và thành phần cần kiểm tra.
- Nhận diện ngôn ngữ chính/phụ, mã sinh tự động, mã của bên thứ ba và những tệp không đi vào runtime.
- Xác định framework, package manager, manifest/lockfile, công cụ build và yêu cầu môi trường.
- Phân loại monolith, monorepo, microservices, thư viện, ứng dụng frontend/backend, mobile, serverless và Infrastructure as Code.
- Lựa chọn hướng kiểm tra SAST, chuẩn bị build và đánh giá **độ phủ thực tế**, thay vì chỉ dựa vào trạng thái job thành công.
- Ghi kết quả kiểm kê thành tài liệu có thể cập nhật và dùng được trong CI/CD.

## 1. Kiểm kê là bước thiết kế phạm vi, không chỉ đếm phần mở rộng tệp

Một hệ thống có thể được mô tả ở ít nhất ba cấp:

1. **Repository:** nơi chứa mã và lịch sử thay đổi; một repository có thể chứa nhiều đơn vị build.
2. **Thành phần có thể build hoặc triển khai:** dịch vụ API, frontend, thư viện, ứng dụng mobile, worker, function, bộ cấu hình IaC.
3. **Đơn vị phân tích SAST:** phần mã, ngôn ngữ, cấu hình và đường dẫn mà một scanner thực sự nhận vào.

Ba cấp này thường **không tương đương**. Ví dụ, monorepo chứa frontend React, API Java, worker Python và Terraform; nếu cấu hình một job SAST Java ở gốc repository thì job có thể không phân tích được các thành phần còn lại.

| Câu hỏi cần trả lời | Ví dụ kết quả kiểm kê | Vì sao quan trọng |
| --- | --- | --- |
| Chúng ta sở hữu những repo/thành phần nào? | repo web-store gồm web, api, jobs | Xác định phạm vi và chủ sở hữu |
| Ngôn ngữ nào thực sự được chạy? | TypeScript, Java, Python, HCL | Chọn engine/rule tương thích |
| Framework và runtime là gì? | React, Spring Boot, FastAPI; Node/JVM/Python | Hiểu cơ chế xử lý dữ liệu và quy tắc bảo mật phù hợp |
| Build bằng gì? | pnpm, Gradle, pip/uv, Terraform | Chuẩn bị dependency, công cụ và bước trích xuất |
| Kiểu dự án là gì? | monorepo đa dịch vụ | Chia các job quét và owner hợp lý |
| Có thành phần bị bỏ qua không? | generated client, vendor, protobuf | Xử lý báo cáo nhiễu và đánh giá độ phủ |
| Mã chạy ở đâu? | frontend trình duyệt, API Kubernetes, job nền | Xác định ranh giới tin cậy và nơi kiểm tra bổ sung |
| Ai xác nhận thông tin? | chủ dịch vụ và platform owner | Tránh suy đoán từ tên thư mục |

**Nguyên tắc:** một bản kiểm kê tốt phải cho biết **cái gì được quét, tại sao được quét và cái gì chưa được quét**. Việc tìm thấy một phần mở rộng tệp chưa chứng minh mã có được biên dịch, đóng gói hoặc thực thi.

## 2. Kiểm kê theo quy trình có thứ tự

~~~mermaid
flowchart TD
    A["Xác định repository, revision và chủ sở hữu"] --> B["Lập bản đồ thư mục / đơn vị triển khai"]
    B --> C["Nhận diện ngôn ngữ và mã được thực thi"]
    C --> D["Xác định framework, dependency và package manager"]
    D --> E["Xác định hệ thống build, runtime và biến môi trường"]
    E --> F["Phân loại kiểu dự án, generated và vendor code"]
    F --> G["Lập kế hoạch SAST theo đơn vị quét"]
    G --> H["Chạy thử, đối chiếu file được phân tích"]
    H --> I{"Độ phủ đủ và build hợp lệ?"}
    I -->|Chưa| J["Bổ sung quyền, công cụ, cấu hình hoặc tách job"]
    J --> G
    I -->|Đạt| K["Lưu inventory và tích hợp CI/CD"]
~~~

### Bước 1 — Xác định nguồn mã và chủ sở hữu

Ghi định danh repository, URL nội bộ hoặc định danh source-control, nhánh mặc định, commit đã kiểm kê, đội sở hữu và thời điểm. Nếu có Git submodule, package được lấy từ repository khác hoặc mã được tải về lúc build, phải ghi riêng nguồn và quyền truy cập.

Đừng suy đoán rằng toàn bộ source trong một workspace thuộc một nhóm. Trong monorepo, mỗi đường dẫn thường có owner khác nhau. Một repository đã lưu trữ nhưng vẫn còn được deploy cũng có thể cần quét; xác minh trạng thái thực tế với chủ sở hữu.

### Bước 2 — Lập bản đồ thành phần

Dựa vào cấu trúc thư mục, file cấu hình workspace, build definition và tài liệu triển khai **thuộc phạm vi nguồn mã đang được kiểm kê**, chia ra các thành phần:

- Frontend chạy trên trình duyệt.
- Backend/API.
- Worker, scheduled job và chương trình CLI.
- Thư viện dùng chung.
- Mobile hoặc desktop.
- Serverless function.
- IaC, manifest Kubernetes, Dockerfile và pipeline.

Ghi rõ quan hệ build/deploy: ví dụ thư mục shared được liên kết vào hai dịch vụ, hay frontend và backend được build độc lập. Một thành phần được chia sẻ có thể cần quét một lần với báo cáo được ánh xạ tới nhiều owner; không nên đếm trùng kết quả mà bỏ mất quan hệ sử dụng.

### Bước 3 — Nhận diện ngôn ngữ thực sự

Kết hợp ít nhất ba nguồn bằng chứng: tệp mã, manifest/build configuration và cách thành phần được đóng gói/chạy. Xác định **ngôn ngữ chính**, **ngôn ngữ phụ** và **các tệp cấu hình cần kiểm tra**.

Ví dụ, frontend có thể dùng TypeScript/TSX và HTML/CSS; API Java có YAML và SQL migration; Python có shell script và Dockerfile. Ngôn ngữ có hàng nghìn file generated có thể chiếm tỷ lệ lớn theo thống kê nhưng không phản ánh công nghệ phát triển chính.

### Bước 4 — Kiểm kê framework và dependency

Đọc manifest để nhận diện framework và **phiên bản dependency thực tế từ lockfile** nếu có. Sự hiện diện của một tên package có thể gợi ý công nghệ nhưng chưa chứng minh tính năng được sử dụng; cần đối chiếu entry point, cấu hình và mã gọi.

Nhận diện những khu vực đặc biệt cần kiểm thử bảo mật: HTTP routing, ORM, template rendering, xác thực/phân quyền, serializer, file upload, truy cập hệ thống, hàng đợi, và mã xử lý dữ liệu đầu vào.

### Bước 5 — Xác định build, runtime và điều kiện tái lập

Ghi cách cài dependency, lệnh build, runtime/SDK, hệ điều hành, công cụ sinh mã và biến môi trường cần thiết **không chứa bí mật**. Đây là dữ liệu quan trọng khi CodeQL cần bước build/trích xuất cho một ngôn ngữ hoặc khi Semgrep cần phân tích theo cấu trúc workspace.

### Bước 6 — Đánh dấu phạm vi ngoại lệ và kiểm chứng

Phân biệt code thuộc ứng dụng, thư viện vendor, tệp minified, code sinh tự động, test fixture và mã mẫu. Xem xét mã nào có thể đi vào sản phẩm trước khi đề xuất loại trừ. Chạy thử scanner trên một commit xác định; kiểm tra danh sách tệp đã phân tích, file bỏ qua, timeout và lỗi build, rồi mới chốt inventory.

## 3. Dấu hiệu nhận biết ngôn ngữ và hệ thống build

Bảng dưới là **dấu hiệu ban đầu**, không phải phép kết luận máy móc. Cùng một dự án có thể đồng thời chứa nhiều manifest; phiên bản và hành vi của package manager thay đổi theo thời gian.

| Công nghệ | Tệp gợi ý | Package manager / build phổ biến | Điều cần xác minh |
| --- | --- | --- | --- |
| JavaScript / TypeScript | package.json; tsconfig.json; file .js/.ts/.jsx/.tsx | npm, pnpm, Yarn; Vite, Webpack, tsc | Lockfile nào được dùng; workspace và frontend/backend có tách build? |
| Java / Kotlin (JVM) | pom.xml, build.gradle, build.gradle.kts; .java/.kt | Maven, Gradle | Multi-module, JDK, plugin và bước compile/code generation |
| Python | pyproject.toml, requirements.txt, Pipfile; .py | pip, uv, Poetry, Pipenv; setuptools | Phiên bản Python, nhóm dependency, entry point, môi trường ảo |
| C# / .NET | .sln, .slnx, .csproj; .cs | dotnet CLI/MSBuild, NuGet | .NET SDK/target framework, solution, source generator |
| Go | go.mod, go.sum; .go | Go toolchain | Module và workspace, build tag, phiên bản Go, file generated |
| Rust | Cargo.toml, Cargo.lock; .rs | Cargo | Workspace, crate, feature flag, build script |
| C / C++ | CMakeLists.txt, Makefile; .c/.cc/.cpp/.h | CMake, Make, Ninja, Bazel | Compiler, compilation database, macro và header |
| PHP | composer.json, composer.lock; .php | Composer | Phiên bản PHP, framework, autoload và entry point |
| Ruby | Gemfile, Gemfile.lock; .rb | Bundler, Rake | Runtime Ruby, framework, đường chạy worker/task |
| Swift / Objective-C | Package.swift, .xcodeproj, .xcworkspace; .swift/.m | Swift Package Manager, Xcode | SDK, target iOS/macOS, cấu hình build/architecture |
| IaC / cấu hình | .tf, Dockerfile, Kubernetes YAML, Helm chart | Terraform, Docker, Helm/Kustomize | Công cụ/phần kiểm tra tương thích và file nào được triển khai |

**Một số trường hợp dễ nhầm:**

- Có package.json không có nghĩa toàn repo là frontend. Nó có thể là công cụ build hỗ trợ backend Java hoặc nơi chứa script kiểm thử.
- Có Dockerfile không đủ để xác định ngôn ngữ ứng dụng; cần xem cách copy artifact, lệnh khởi chạy và stage tạo artifact.
- Có nhiều file .sql không có nghĩa dự án sử dụng SQL làm ngôn ngữ ứng dụng chính; có thể chỉ là migration.
- Có pyproject.toml không chứng minh Poetry là package manager: tệp đó có thể được pip, uv hoặc công cụ build khác sử dụng.
- Có Gradle ở thư mục gốc không có nghĩa mọi thư mục con đều thuộc một module Gradle.
- Một repository có thể có nhiều lockfile do lịch sử chuyển đổi; cần xác định lockfile **được pipeline thực sự dùng**.

### Ví dụ quan sát workspace

~~~text
commerce-platform/
  package.json
  pnpm-workspace.yaml
  pnpm-lock.yaml
  apps/
    storefront/
      package.json
      src/                  # TypeScript/React
    checkout-api/
      pom.xml
      src/main/java/        # Java/Spring
    notification-worker/
      pyproject.toml
      src/                  # Python
  packages/
    ui-components/
      package.json
  infrastructure/
    terraform/
      main.tf
    kubernetes/
      deployment.yaml
  generated/
    api-clients/
~~~

Kết luận sơ bộ: đây là **monorepo đa ngôn ngữ** có ít nhất ba thành phần runtime và một lớp IaC. Một báo cáo SAST “xanh” của riêng ứng dụng storefront chưa thể đại diện cho toàn bộ commerce-platform.

## 4. Framework quyết định ngữ cảnh phân tích

Hai dự án cùng ngôn ngữ có thể có ranh giới dữ liệu và các biện pháp phòng vệ khác nhau do framework. Kiểm kê framework giúp chọn quy tắc phát hiện phù hợp và giải thích kết quả triage.

| Kiểu framework | Ví dụ | Vùng cần khảo sát khi lên kế hoạch SAST |
| --- | --- | --- |
| Web frontend | React, Vue, Angular, Next.js | Render dữ liệu, URL/redirect, DOM API, SSR và hydration, cơ chế xử lý token |
| Web backend JVM | Spring Boot, Jakarta EE | Controller, filter, validation, security configuration, ORM, template |
| Web backend Python | Django, Flask, FastAPI | Route, dependency/middleware, xác thực, serializer, ORM, template |
| Web backend JavaScript | Express, NestJS, Fastify | Route/guard, request handler, middleware, database API, validation |
| Web backend .NET | ASP.NET Core | Endpoint/controller, policy, model binding, ORM, middleware |
| PHP/Ruby | Laravel, Symfony, Rails | Routing, template escape, authorization, ORM, background job |
| Mobile | Android, iOS | Secure storage, deeplink, WebView, TLS, quyền truy cập và SDK tích hợp |
| Serverless | Cloud functions, event handlers | Handler, event source, IAM, secret/config, timeout, dependency |

**Ví dụ:** Một dự án dùng Spring Boot và JPA không nhất thiết bị SQL injection chỉ vì có câu query được ghép chuỗi; cần kiểm tra query được truyền vào API nào, có parameter binding hay không. Tương tự, một trang React có JSX auto-escaping không khiến mọi DOM sink đều an toàn. Framework là ngữ cảnh cần xác minh, không phải nhãn để mặc định kết luận lỗ hổng hay an toàn.

Ngoài framework chính, hãy kiểm kê những thư viện làm thay đổi mức rủi ro: ORM, HTTP client, template engine, serializer, OAuth/OIDC library, cryptography, file upload SDK, hệ thống logging. Những dependency này cần được theo dõi cả ở bước **SCA (Software Composition Analysis)**; SAST và SCA bổ sung cho nhau, không thay thế nhau.

## 5. Kiểu dự án ảnh hưởng đến thiết kế job SAST

### 5.1. Monolith một ngôn ngữ

Ứng dụng có một entry point và pipeline build chung. Có thể bắt đầu với một job SAST cho phần mã ứng dụng chính, nhưng vẫn cần kiểm kê cấu hình, script và tệp phụ trợ. Nếu repository chứa frontend nhúng hoặc mã triển khai, có thể cần thêm rule hoặc job khác.

### 5.2. Monorepo đa ngôn ngữ

Cần tạo ma trận theo **đường dẫn × ngôn ngữ × build × owner**. Có thể dùng một job Semgrep bao phủ nhiều ngôn ngữ hỗ trợ, kết hợp các bước CodeQL khác nhau tùy ngôn ngữ và chế độ phân tích. Với dịch vụ yêu cầu build đặc thù, tách job để log và lỗi không lẫn nhau.

Điểm cần kiểm tra:

- Thư mục con nào là package/workspace thực sự?
- Có shared library dùng chung giữa nhiều app không?
- Thay đổi ở thư viện chung phải kích hoạt những job nào?
- Có dependency hoặc build script nằm ngoài đường dẫn dịch vụ không?
- Mã thuộc nhiều owner thì ticket finding nên giao cho ai?

**Cảnh báo:** tối ưu chỉ quét đường dẫn có file thay đổi có thể bỏ sót ảnh hưởng xuyên thành phần hoặc luồng dữ liệu liên quan. Các phép quét theo diff giúp phản hồi nhanh, nhưng cần lịch quét toàn bộ và đánh giá phụ thuộc liên thành phần.

### 5.3. Microservices đa repository

Mỗi dịch vụ có repo và lifecycle riêng. Inventory nên liên kết service ID với repo, owner, runtime, API surface và quy trình phát hành. Dùng chính sách SAST thống nhất nhưng cho phép profile phù hợp từng ngôn ngữ; báo cáo phải tổng hợp được lỗ hổng theo dịch vụ.

### 5.4. Library, SDK và package dùng chung

Library có thể không có điểm vào HTTP nhưng vẫn chứa hàm nhạy cảm, serializer, crypto hoặc xử lý file. Cần quét mã của library và tìm ứng dụng nào sử dụng phiên bản nào. Không đánh giá một library “không có attack surface” chỉ vì nó không chạy độc lập.

### 5.5. Frontend, mobile và desktop

Ứng dụng frontend có nguồn mã và bước build khác backend; mã browser cần xem các sink DOM, nội dung không tin cậy và cơ chế phiên. Mobile/desktop có nhiều biến thể build, SDK và mã native. Inventory phải ghi target, build flavor, platform và những phần mã được đóng gói.

### 5.6. Serverless, worker và IaC

Function/event handler được gọi qua queue, event bus hoặc cloud trigger; không nhất thiết có web route để DAST quét trực tiếp. Inventory cần ghi nguồn event, handler, quyền IAM và tài nguyên được truy cập.

Infrastructure as Code và pipeline là mã có thể gây rủi ro cấu hình, nhưng loại kiểm tra và mức độ hỗ trợ khác phân tích mã ứng dụng. Liệt kê riêng Terraform, Kubernetes manifest, Dockerfile và workflow CI để chọn bộ quy tắc tương ứng. Đừng suy ra mọi công cụ đều có mức hỗ trợ ngang nhau với mọi định dạng.

## 6. Build system và độ chính xác của việc trích xuất mã

Semgrep và CodeQL có cơ chế phân tích khác nhau:

**Semgrep** áp dụng các quy tắc phù hợp với ngôn ngữ và thường có thể phân tích trực tiếp file mã mà không cần build hoàn chỉnh. Tuy nhiên, khả năng phát hiện và phân tích liên file/phụ thuộc phụ thuộc ngôn ngữ, loại quy tắc, tính năng và cấu hình đang sử dụng. Vì vậy phải xác minh file nào thực sự được quét và quy tắc nào chạy.

**CodeQL** tạo một **database** cho ngôn ngữ dự định phân tích, sau đó thực thi truy vấn trên database đó. Tùy ngôn ngữ, chế độ trích xuất và phiên bản công cụ, có thể cần hoặc nên thực hiện build. Với ngôn ngữ biên dịch, build không đúng hoặc thiếu dependency có thể khiến database thiếu mã quan trọng dù job tồn tại.

| Tình huống build | Rủi ro với SAST | Chuẩn bị cần có |
| --- | --- | --- |
| Build có bước sinh mã | Scanner không thấy generated source nếu chạy trước bước sinh | Ghi thứ tự generate → analyze phù hợp và phạm vi phần được sinh |
| Maven/Gradle multi-module | Thiếu module hoặc JDK/Gradle tương thích | Xác nhận module path, lệnh build và runtime |
| C/C++ nhiều compiler flag | Thiếu macro/target và header | Thu thập build configuration, toolchain, compilation commands |
| .NET nhiều target framework | Kết quả chỉ phủ một target, khác bản phát hành | Ghi SDK và target framework được phân tích |
| TypeScript workspace | Thiếu package, tsconfig hoặc dependency đúng | Xác định workspace, lockfile, lệnh cài/build |
| Mobile nhiều flavor | Chưa phân tích code theo flavor cần phát hành | Ghi flavor, target và cấu hình build |
| Build dựa vào cloud credential hoặc secret | Scanner không thể tái lập hoặc vô tình lộ bí mật | Dùng secret store/least privilege; không đưa credential vào báo cáo |
| Build offline hoặc phụ thuộc registry nội bộ | Quá trình tải dependency thất bại | Chuẩn bị mirror/cache và quyền đọc tối thiểu |

### Inventory nên ghi lệnh build thật, có thể tái lập

Không chỉ ghi “dùng Gradle”; cần ghi điểm bắt đầu (working directory), SDK và ví dụ lệnh trong pipeline dự án. Bản ghi minh họa:

~~~yaml
build:
  working_directory: apps/checkout-api
  system: Gradle
  wrapper: ./gradlew
  jdk: "17"
  command: "./gradlew --no-daemon assemble"
  dependency_source: "company-artifact-mirror"
  generated_sources: "build/generated/"
  required_secrets: "Danh sách tên secret tham chiếu; không chứa giá trị"
  verification: "Build hoàn tất và đầu ra đủ module cần phân tích"
~~~

Đây là một bản ghi inventory, **không phải lệnh bắt buộc cho mọi ứng dụng Gradle**. Trong thực tế, một build phục vụ CodeQL có thể cần lệnh khác để trích xuất mã chính xác. Luôn kiểm tra hướng dẫn của phiên bản scanner và cách dự án thực sự build.

### Kiểm tra một lần scan SAST có thực sự hoàn tất

Không nên dựa duy nhất vào exit code 0. Hãy kiểm tra:

1. Có đúng commit, đường dẫn, module và ngôn ngữ dự kiến không?
2. File nào bị loại trừ do cấu hình, file quá lớn, lỗi parse hoặc timeout?
3. Với CodeQL, database có được tạo thành công và bao gồm module dự định không?
4. Có cảnh báo về thiếu dependency, lỗi compilation, giới hạn bộ nhớ hoặc extraction không?
5. Báo cáo SARIF/JSON có gắn với cùng revision và đầy đủ dữ liệu về rule, file và kết quả không?
6. Có thành phần quan trọng nào không được phân tích do scanner chưa hỗ trợ không?

Nếu scanner hoàn tất nhưng bỏ qua phần lớn code cần phân tích, trạng thái pipeline phải phản ánh **độ phủ thiếu**. Nếu job thất bại khi tạo database hoặc build, không báo là “không tìm thấy lỗ hổng”.

## 7. Tạo manifest kiểm kê dùng chung

Một tài liệu kiểm kê giúp Dev, AppSec và Platform thống nhất đầu vào quét. Mẫu YAML dưới đây chỉ là **định dạng minh họa để quản lý kế hoạch**; Semgrep và CodeQL không tự động đọc định dạng tùy ý này. Pipeline cần chuyển các trường sang cấu hình và lệnh phù hợp.

~~~yaml
inventory:
  application: commerce-platform
  source_repository: company/commerce-platform
  revision: "<commit-sha>"
  owner: platform-commerce
  reviewed_at: "2026-12-07"
  status: reviewed

components:
  - id: storefront
    path: apps/storefront
    kind: frontend-web
    owner: web-team
    languages: [typescript, javascript]
    framework: react
    package_manager: pnpm
    manifests: [apps/storefront/package.json, pnpm-lock.yaml]
    build:
      working_directory: "."
      command: "pnpm --filter storefront build"
    sast:
      intended_engines: [semgrep, codeql]
      scan_paths: [apps/storefront, packages/ui-components]
    notes: "Thư viện UI dùng chung; xác minh kết quả trùng lặp"

  - id: checkout-api
    path: apps/checkout-api
    kind: backend-api
    owner: checkout-team
    languages: [java, yaml]
    framework: spring-boot
    build_system: maven
    manifests: [apps/checkout-api/pom.xml]
    runtime: "JDK được xác định bởi dự án"
    sast:
      intended_engines: [semgrep, codeql]
      scan_paths: [apps/checkout-api]
      build_required_review: true

  - id: notifications
    path: apps/notification-worker
    kind: background-worker
    owner: messaging-team
    languages: [python]
    framework: fastapi-independent-worker
    manifests: [apps/notification-worker/pyproject.toml]
    sast:
      intended_engines: [semgrep, codeql]
      scan_paths: [apps/notification-worker]

  - id: infrastructure
    path: infrastructure
    kind: infrastructure-as-code
    owner: platform-team
    languages: [hcl, yaml]
    sast:
      intended_engines: [semgrep]
      scan_paths: [infrastructure]
      ruleset_review: "Rà soát hỗ trợ IaC theo phiên bản"

excluded_or_reviewed_separately:
  - path: generated/api-clients
    classification: generated
    reason: "Sinh từ hợp đồng API; nguồn sinh và cách đóng gói cần xác minh"
    owner: platform-commerce
    decision: review_before_excluding
  - path: vendor
    classification: third-party-code
    decision: coordinate_with_sca_and_license_review

validation:
  scanned_revision: "<commit-sha>"
  verified_by: "<team-or-owner>"
  coverage_note: "Điền sau khi chạy thử, không suy từ kế hoạch"
~~~

Đừng lưu access token, mật khẩu, private key hoặc nội dung secret vào inventory. Một đường dẫn loại trừ cần lý do và chủ sở hữu; nên có thời điểm rà soát vì tính chất file có thể thay đổi khi release.

### Bản đồ ngắn gọn cho người làm SAST

| Thành phần | Ngôn ngữ | Framework/build | Kiểu | Kế hoạch |
| --- | --- | --- | --- | --- |
| storefront | TypeScript | React / pnpm | Web frontend | Quy tắc TS/JS; xác minh workspace và source map |
| checkout-api | Java | Spring Boot / Maven | API | Quy tắc Java; đánh giá chế độ tạo database CodeQL và build |
| notification-worker | Python | pyproject / công cụ được xác minh | Worker | Quy tắc Python; chú ý event handler và secret |
| infrastructure | HCL/YAML | Terraform/Kubernetes | IaC | Rule cấu hình phù hợp; không dùng scanner ngôn ngữ Java để thay thế |

## 8. Ánh xạ bản kiểm kê sang Semgrep và CodeQL

### 8.1. Chọn bộ quy tắc theo ngôn ngữ và framework

Với Semgrep, chọn các rule tương ứng với ngôn ngữ thực sự, bối cảnh framework và khu vực rủi ro. Một rule dành cho Python có thể không áp dụng cho Java; một rule chung có thể báo nhiễu nếu không hiểu framework bảo vệ dữ liệu thế nào. Trước khi bật chính sách chặn CI, chạy thử trên code có thật, rà mức false positive và ghi lại việc tinh chỉnh.

Ví dụ lệnh minh họa khi repository đã có bộ quy tắc nội bộ:

~~~bash
# Chạy ở thư mục repository đã checkout đúng commit.
# Đường dẫn cấu hình và mã là ví dụ, cần thay theo dự án.
semgrep scan --config .semgrep/rules apps/storefront
semgrep scan --config .semgrep/rules apps/checkout-api
~~~

Các lệnh này minh họa phạm vi phân tích file; chúng không tự chứng minh bộ quy tắc hỗ trợ đủ mọi ngôn ngữ. Độ phủ tùy bộ quy tắc, parser và các tính năng thực sự được bật.

### 8.2. Chuẩn bị database và build cho CodeQL

Với CodeQL, một kế hoạch hợp lý thường là:

1. Xác nhận ngôn ngữ có được **phiên bản CodeQL đang dùng** hỗ trợ hay không.
2. Xác định source root, workspace, cách cài dependency và mô hình build.
3. Chọn chế độ trích xuất phù hợp theo ngôn ngữ (ví dụ không build, tự build hoặc build thủ công, nếu được hỗ trợ).
4. Tạo database, xác minh extraction log và lượng source được đưa vào.
5. Chạy bộ truy vấn phù hợp và xuất SARIF để tổng hợp kết quả.

Không có một lệnh CodeQL duy nhất đúng cho mọi ngôn ngữ. Với ngôn ngữ cần build, quá trình build của dịch vụ phải thật sự được thực hiện trong lúc extractor hoạt động. Với ngôn ngữ không cần build theo chế độ được hỗ trợ, vẫn phải kiểm tra phạm vi file, dependency và cảnh báo extraction.

### 8.3. Khi nào cần nhiều scanner?

Semgrep hữu ích cho các rule theo mẫu, tiêu chuẩn mã và nhiều loại cấu hình được hỗ trợ; CodeQL phù hợp với các truy vấn và phân tích luồng dữ liệu ở những ngôn ngữ được hỗ trợ. Có thể sử dụng cả hai để tăng khả năng phát hiện nhưng cần chống trùng và triage theo **nguyên nhân gốc**.

Nếu một ngôn ngữ hoặc cấu hình không được công cụ hiện tại hỗ trợ, **ghi rõ khoảng trống** và xem xét công cụ/kiểm thử khác. Không gán nhãn “đã quét SAST” cho toàn repository khi chỉ có một phần file được phân tích.

## 9. Đưa inventory vào CI/CD

Sau khi lập bản đồ thành phần, có thể xác định job và lịch quét theo độ lớn và tầm quan trọng:

| Sự kiện | Công việc | Bằng chứng cần lưu |
| --- | --- | --- |
| Tạo hoặc cập nhật PR | Quét SAST nhanh cho thành phần thay đổi, cân nhắc dependency dùng chung | Commit, thư mục, rule set, file được quét, finding |
| Merge vào nhánh chính | Quét phạm vi rộng hoặc toàn bộ code theo policy | Bản báo cáo đầy đủ và độ phủ từng đơn vị build |
| Theo lịch | Phân tích sâu/đầy đủ, quét lại khi rule cập nhật | Phiên bản scanner, rule, build, số thành phần đã chạy |
| Thay đổi manifest/build system | Rà lại inventory và các job liên quan | Bản ghi thay đổi và chủ sở hữu xác nhận |
| Thêm ngôn ngữ/framework mới | Thẩm định hỗ trợ và rules trước khi đưa vào gate | Danh sách phần được/không được scanner hỗ trợ |

Một pipeline có thể dùng strategy matrix dựa trên inventory:

~~~text
component matrix:
  storefront:
    semgrep: TS/JS rules
    codeql: JavaScript/TypeScript analysis
  checkout-api:
    semgrep: Java rules
    codeql: Java/Kotlin analysis + build review
  notification-worker:
    semgrep: Python rules
    codeql: Python analysis
  infrastructure:
    semgrep: supported IaC/config rules
    codeql: not assumed; verify support before enabling
~~~

Đây là **mô tả logic**, không phải syntax workflow có thể chạy trực tiếp. Pipeline thật phải xác thực quyền truy cập repo/dependency, thời gian, CPU/RAM, điều kiện thất bại và nơi lưu báo cáo. **Không tự ý bật quét mã đối tác hoặc thành phần ngoài quyền truy cập** chỉ vì được tham chiếu từ một manifest.

### Lưu ý về DAST trong kế hoạch tổng thể

Inventory SAST giúp xác định API, web frontend, worker và endpoint sẽ chạy sau khi deploy. Tuy nhiên, **DAST không tự động trở thành bước kế tiếp cho mọi thành phần**: library không có HTTP service không phải target DAST độc lập; API cần môi trường đang chạy và quyền kiểm thử; third-party integration phải được khoanh vùng riêng. ZAP quét ứng dụng đang chạy chứ không thay cho kiểm kê mã và build.

## 10. Kiểm tra chất lượng bản kiểm kê

### Những sai lầm thường gặp

**Sai lầm 1: Xác định ngôn ngữ theo file nhiều nhất.** Repo có 50.000 dòng JavaScript generated nhưng nghiệp vụ chính ở Java. Cách sửa: phân loại file theo nguồn gốc và cách đóng gói, xác định entry point và module runtime.

**Sai lầm 2: Dựa vào một file cấu hình để chọn build.** Repo chứa package-lock.json từ lần thử nghiệm cũ nhưng CI dùng pnpm-lock.yaml. Cách sửa: xác minh lệnh trong pipeline thực tế với owner; ghi rõ lockfile đang có hiệu lực.

**Sai lầm 3: Quét một lần ở gốc monorepo rồi báo đã phủ toàn bộ.** Một engine chỉ hỗ trợ một số ngôn ngữ và không nhận được các module build phụ. Cách sửa: lập ma trận thành phần/ngôn ngữ, so sánh log scanner với inventory.

**Sai lầm 4: Loại bỏ toàn bộ mã sinh hoặc mã vendor mà không đánh giá.** Một generated API client có thể được đóng gói vào sản phẩm. Cách sửa: ghi nguồn sinh và kênh phát hành; kiểm tra cả generator/template nếu có thể, theo dõi dependency qua SCA và cân nhắc rule SAST phù hợp.

**Sai lầm 5: Nhầm SAST với kiểm tra dependency hoặc DAST.** SAST phân tích mã, SCA theo dõi thành phần/thư viện và DAST kiểm tra hành vi ứng dụng chạy. Cách sửa: phối hợp các phương pháp nhưng ghi đúng phạm vi, kết quả và giới hạn của từng phương pháp.

**Sai lầm 6: Không cập nhật khi thêm ngôn ngữ hay dịch vụ.** Pipeline vẫn xanh trong khi dịch vụ mới chưa có job SAST. Cách sửa: biến thay đổi inventory/build/manifest thành trigger review cấu hình quét; định kỳ so khớp inventory với tài sản được triển khai.

### Tiêu chí chấp nhận inventory

Một bản kiểm kê đủ để bắt đầu cấu hình SAST nên thỏa:

- [ ] Có repository, commit/revision, chủ sở hữu và thời điểm kiểm kê.
- [ ] Có danh sách các thành phần runtime, thư viện và IaC liên quan.
- [ ] Ghi ngôn ngữ chính/phụ theo từng thành phần, không chỉ theo repository.
- [ ] Ghi framework, package manager, manifest và lockfile có hiệu lực.
- [ ] Ghi build system, working directory, công cụ/SDK và điều kiện tái lập build.
- [ ] Phân loại monolith, monorepo, microservices, library, worker, mobile, serverless hoặc IaC theo thực tế.
- [ ] Nhận diện generated code, vendor, test fixture và nội dung dự kiến loại trừ với lý do.
- [ ] Có kế hoạch dùng Semgrep/CodeQL theo ngôn ngữ được hỗ trợ và phần chưa thể quét.
- [ ] Có cách kiểm chứng file/module thực sự được phân tích; lỗi build hoặc thiếu độ phủ không bị xem là thành công.
- [ ] Xác định owner sẽ cập nhật inventory khi kiến trúc hoặc build thay đổi.

## 11. Bài tập thực hành

Giả sử một nhóm nhận repository mới gồm:

- Thư mục web có package.json, tsconfig.json, file .tsx và pnpm-lock.yaml ở gốc workspace.
- Thư mục api có build.gradle.kts, mã Java/Kotlin và cấu hình Spring Boot.
- Thư mục jobs có pyproject.toml, worker Python xử lý hàng đợi.
- Thư mục infra có file Terraform, Kubernetes YAML và Dockerfile.
- Thư mục generated có hàng nghìn file TypeScript sinh từ API schema.
- CI đang build web, api và jobs bằng ba bước khác nhau.

**Yêu cầu:** Lập danh sách thành phần, ngôn ngữ, kiểu dự án và kế hoạch SAST tối thiểu.

| Thành phần | Kiểm kê cần xác nhận | Kế hoạch ban đầu |
| --- | --- | --- |
| web | TypeScript/TSX, framework thực tế, pnpm workspace, entry point | Quét JS/TS; kiểm tra code trình duyệt và SSR nếu có |
| api | Java/Kotlin, Spring Boot, Gradle Kotlin DSL, SDK/JDK | Quét Java/Kotlin; đánh giá build/trích xuất cho CodeQL |
| jobs | Python, môi trường/packaging từ pyproject.toml, entry point worker | Quét Python; chú ý xử lý event và secrets |
| infra | HCL/YAML/Dockerfile, công cụ triển khai và quyền sở hữu | Chọn rule cấu hình/IaC phù hợp |
| generated | Nguồn sinh, template, cách đóng gói, file nào thay đổi thủ công | Đánh giá riêng; không loại trừ toàn bộ khi chưa xác minh |

**Giải thích:** Repo này là **monorepo đa ngôn ngữ** với ít nhất ba đơn vị chạy ứng dụng và một nhóm IaC. Nên có inventory và ownership đến cấp thành phần, kế hoạch build riêng cho các phần yêu cầu trích xuất, log độ phủ theo ngôn ngữ, cùng một bước xác minh mã generated. Một job chỉ quét thư mục web sẽ không đủ cơ sở kết luận SAST của toàn sản phẩm đã hoàn thành.

## Ghi nhớ

Trong thiết lập SAST, **kiểm kê ngôn ngữ, framework, hệ thống build và kiểu dự án là đầu vào quyết định phạm vi lẫn độ chính xác phân tích**. Hãy bắt đầu từ repo và chủ sở hữu, chia thành đơn vị build/triển khai, xác minh công nghệ bằng nhiều bằng chứng, sau đó ánh xạ sang Semgrep và CodeQL theo năng lực thực tế. Chỉ báo kết quả quét hoàn chỉnh khi đã đối chiếu **đơn vị dự định quét** với **mã thực sự được phân tích**; mọi khoảng trống cần có owner và phương án theo dõi.
