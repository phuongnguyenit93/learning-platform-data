# Đánh giá ngôn ngữ, build, IDE và hệ thống quản lý mã được hỗ trợ

Chọn công cụ kiểm tra chất lượng mã liên tục không chỉ là chọn một scanner có nhiều rule. Công cụ cần hiểu đúng ngôn ngữ và phiên bản mà dự án sử dụng, tích hợp được với build và test, nhận được dữ liệu coverage, hỗ trợ IDE để developer nhận phản hồi sớm, đồng thời kết nối với hệ thống quản lý mã để hiển thị kết quả trên pull request (PR) và bảo vệ nhánh chính. Nếu thiếu một mắt xích, nhóm có thể có dashboard đẹp nhưng phản hồi đến muộn, phân tích không đầy đủ hoặc kết quả không gắn được với thay đổi cần xử lý.

Việc đánh giá nên bắt đầu từ công nghệ và quy trình thực tế của repository. Cần xác minh hỗ trợ ở đúng cấp độ: công cụ có phân tích được ngôn ngữ không, có hiểu phiên bản cú pháp và framework không, có tích hợp với build tool không, có nhập được report test/coverage không, có extension cho IDE đang dùng không và có hỗ trợ nền tảng Git/PR hiện tại không. Tên sản phẩm hoặc danh sách ngôn ngữ trên trang giới thiệu chưa đủ để kết luận. Khả năng thực tế còn phụ thuộc phiên bản, edition, plugin, cấu hình, loại dự án và cách triển khai.

## Mục tiêu của việc đánh giá khả năng tương thích

Một hệ thống kiểm tra liên tục cần tạo được vòng phản hồi xuyên suốt từ lúc developer viết mã đến khi thay đổi được tích hợp:

1. Developer viết và sửa mã trong IDE.
2. Công cụ tại IDE hoặc pre-commit cung cấp phản hồi sớm theo rule phù hợp.
3. Build tool biên dịch, chạy test và tạo report cần thiết.
4. Scanner phân tích source, bytecode, dependency hoặc cấu hình theo phạm vi đã chọn.
5. CI tổng hợp kết quả và đánh giá quality gate.
6. Hệ thống quản lý mã hiển thị trạng thái và finding trên PR.
7. Sau khi merge, nhánh chính tiếp tục được phân tích để theo dõi chất lượng tổng thể.

Để vòng này hoạt động, công cụ phải tương thích với các thành phần kỹ thuật và quy trình của dự án. Một sản phẩm hỗ trợ ngôn ngữ nhưng không đọc được bytecode, report coverage hoặc metadata SCM mà dự án cần có thể không đáp ứng mục tiêu. Một plugin IDE có thể hữu ích nhưng nếu dùng rule set khác với CI, developer sẽ nhận cảnh báo không nhất quán.

Đánh giá tương thích nên trả lời hai câu hỏi:

- **Có thể tích hợp về mặt kỹ thuật không?** Tool có thể chạy, đọc dữ liệu, tạo report và kết nối với hệ thống hiện tại không?
- **Có tạo được quy trình hữu ích không?** Kết quả có chính xác, kịp thời, dễ xử lý, có thể truy vết và vận hành với chi phí phù hợp không?

## Bản đồ các thành phần cần kiểm tra

Không nên xem toàn bộ giải pháp là một ứng dụng duy nhất. Một hệ thống thường gồm nhiều lớp, mỗi lớp có yêu cầu hỗ trợ riêng.

| Thành phần | Cần xác minh | Ví dụ câu hỏi |
|---|---|---|
| Ngôn ngữ và phiên bản | Parser, compiler model, rule, security analysis, framework | Analyzer có hiểu cú pháp và API của phiên bản Java/TypeScript/Python đang dùng không? |
| Build tool | Plugin, task, wrapper, multi-module, dependency resolution | Có chạy được trong Maven/Gradle/MSBuild/npm hoặc build tùy biến không? |
| Test framework | Nhận dạng test, kết quả pass/fail, test report | Công cụ có đọc JUnit, NUnit, pytest hoặc report tương ứng không? |
| Coverage | Định dạng report và cách mapping source | Có nhập được JaCoCo XML, LCOV, Cobertura hoặc OpenCover đúng cấu hình không? |
| IDE | Extension, phiên bản IDE, ngôn ngữ và đồng bộ rule | Developer có thấy cùng loại finding trước khi push không? |
| Hệ thống quản lý mã | Git provider, PR/MR, status checks, branch protection | Kết quả có gắn đúng PR và commit không? |
| CI/CD | Runner, container, plugin, token, artifact | Scanner có chạy trong pipeline hiện tại và giữ được report khi lỗi không? |
| SCM metadata | Commit, branch, blame, merge base và diff | Công cụ có nhận đủ lịch sử Git để xác định mã mới không? |
| Quản trị và vận hành | On-prem/cloud, quyền, audit, retention, API | Ai quản lý profile, exception, token và lịch sử phân tích? |

Một thành phần có thể được hỗ trợ ở mức khác nhau. Ví dụ, công cụ có thể phân tích source trong CI nhưng không có extension IDE tương ứng; có thể nhập report coverage nhưng không tự chạy test; hoặc có thể hiển thị trạng thái PR trên một số Git provider nhưng không hỗ trợ tính năng tương đương trên mọi phiên bản self-hosted.

## Đánh giá hỗ trợ ngôn ngữ và phiên bản

Ngôn ngữ là tiêu chí nền tảng, nhưng không nên chỉ kiểm tra tên ngôn ngữ trong danh sách hỗ trợ. Cần đánh giá cả phiên bản cú pháp, compiler, framework, loại mã và độ sâu phân tích.

### Phân biệt các mức hỗ trợ ngôn ngữ

Có thể phân loại khả năng hỗ trợ thành các mức:

- **Phân tích cú pháp cơ bản:** công cụ nhận diện file và cấu trúc mã, có thể áp dụng một số rule đơn giản.
- **Phân tích ngữ nghĩa:** hiểu kiểu, symbol, import, call graph hoặc quan hệ giữa các thành phần.
- **Rule chất lượng mã:** phát hiện bug tiềm ẩn, code smell, maintainability và quy ước mã.
- **Phân tích bảo mật:** nhận diện nguồn dữ liệu, điểm sử dụng nhạy cảm, taint flow và pattern dễ khai thác.
- **Tích hợp dữ liệu kiểm thử:** nhập coverage hoặc kết quả test của ngôn ngữ đó.
- **Phân tích trong IDE:** hiển thị finding trong editor theo cùng rule hoặc profile.
- **Phân tích PR/branch:** xác định mã mới, finding mới và trạng thái gate.

Một công cụ có thể hỗ trợ phân tích cú pháp nhưng không có phân tích bảo mật sâu cho ngôn ngữ đó. Vì vậy, nên đánh giá từng khả năng riêng thay vì ghi một dấu “Supported” chung.

### Xác minh phiên bản ngôn ngữ

Repository có thể dùng nhiều phiên bản cùng một ngôn ngữ. Ví dụ, một số module Java chạy JDK 17, module khác đang nâng lên JDK 21; một frontend có thể dùng TypeScript mới trong khi một package cũ còn ở phiên bản thấp hơn.

Hãy kiểm tra:

- Phiên bản language runtime và compiler.
- Phiên bản target/bytecode hoặc language level.
- Cú pháp mới, annotation, module system và feature đặc thù.
- Framework và thư viện quan trọng.
- Cấu hình strict mode, compiler flags và generated sources.
- Khả năng phân tích code dùng preview feature hoặc extension của ngôn ngữ.

Không nên kết luận hỗ trợ chỉ vì scanner không báo lỗi. Có thể scanner đã bỏ qua file, phân tích ở chế độ fallback hoặc không hiểu cú pháp mới. Cần kiểm tra log, số file được phân tích, rule thực sự được áp dụng và kết quả trên các ví dụ có chủ đích.

### Đánh giá theo từng nhóm ngôn ngữ

| Nhóm | Các điểm cần kiểm tra |
|---|---|
| Java/Kotlin | JDK và bytecode target, Maven/Gradle, multi-module, annotation processor, generated code, JaCoCo hoặc report coverage tương ứng |
| C#/.NET | Target framework, SDK, Roslyn/MSBuild, solution nhiều project, test runner, OpenCover hoặc Cobertura, Visual Studio integration |
| JavaScript/TypeScript | Phiên bản Node, TypeScript compiler, JSX/TSX, monorepo, package manager, source map, LCOV và frontend test framework |
| Python | Phiên bản interpreter, virtual environment, typing, framework, pytest, coverage.py XML và cấu trúc package |
| Go | Go version, module/workspace, build tags, test profile, coverage profile và package layout |
| C/C++ | Compiler, CMake/Bazel hoặc build system riêng, compile database, header/include path, macro và generated code |
| SQL | Dialect, database engine, migration framework, stored procedure và cách phân tích schema/query |
| IaC/configuration | Terraform/provider version, Kubernetes manifest, Helm, Dockerfile và định dạng cấu hình thực tế |

Bảng này là danh sách kiểm tra, không phải tuyên bố rằng mọi công cụ đều hỗ trợ đầy đủ các nhóm trên. Với từng ngôn ngữ, hãy đối chiếu tài liệu của phiên bản/edition dự kiến và xác minh bằng repository thử nghiệm.

### Kiểm tra framework và thư viện

Framework ảnh hưởng đến cách code được thực thi. Một rule generic có thể không hiểu dependency injection, routing, ORM, reactive stream hoặc lifecycle của framework. Điều này có thể tạo false positive, bỏ sót issue hoặc đưa ra remediation không phù hợp.

Chọn một tập ví dụ đại diện cho framework chính của dự án:

- Controller, route và middleware.
- Authentication/authorization.
- ORM và truy vấn database.
- Serialization/deserialization.
- Dependency injection và service lifecycle.
- Async/concurrency và xử lý exception.
- Cấu hình build, test và generated source.

Kiểm tra cả finding đúng lẫn trường hợp an toàn để đo false positive. Một công cụ tạo nhiều cảnh báo nhưng không hiểu framework có thể khiến developer mất niềm tin vào phản hồi.

## Đánh giá tích hợp với build tool

Build tool thường là nơi dự án đã quản lý dependency, compile, test và tạo artifact. Scanner nên tích hợp vào luồng này để nhận đúng source, bytecode, classpath và report, đồng thời hạn chế phải duy trì một quy trình build thứ hai.

### Các build tool thường gặp

| Hệ sinh thái | Build/package tool có thể gặp | Cần xác minh |
|---|---|---|
| Java | Maven, Gradle, Ant | Plugin/task, wrapper, multi-module, bytecode, test và JaCoCo report |
| .NET | MSBuild, `dotnet` CLI | Solution/project, SDK, compiler integration, test và coverage collector |
| JavaScript/TypeScript | npm, pnpm, Yarn, Nx, Turborepo | Workspace, lockfile, task graph, generated bundle và LCOV |
| Python | pip, Poetry, uv, Hatch, tox | Virtual environment, dependency lock, test command và coverage XML |
| Go | `go build`, `go test`, workspace | Module, build tags, test/coverage profile và package scope |
| C/C++ | CMake, Ninja, Bazel, Make | Compile database, compiler flags, include path, macro và build target |

Điều cần đánh giá là cách scanner được gọi và dữ liệu scanner nhận được. Một CLI có thể chạy trên mọi runner nhưng vẫn cần cấu hình riêng để đọc đúng build output.

### Tích hợp qua plugin hay CLI?

Hai cách tích hợp phổ biến:

- **Plugin của build tool:** scanner gắn vào lifecycle hoặc task của Maven, Gradle, MSBuild hay hệ thống tương ứng. Cách này có thể tận dụng thông tin project, dependency và compile state.
- **CLI độc lập:** pipeline gọi scanner như một bước riêng, truyền đường dẫn source, bytecode, report và metadata. Cách này linh hoạt khi build tool không có plugin chính thức hoặc dự án có build tùy biến.

Plugin không mặc nhiên tốt hơn CLI. Cần so sánh khả năng kiểm soát phiên bản, tính tương thích, độ ổn định, log, cache, multi-module và cách xử lý lỗi. Với build tool được nâng cấp thường xuyên, cần xác minh plugin có tương thích với phiên bản hiện tại và có lịch phát hành phù hợp.

### Wrapper và reproducible build

Nên ưu tiên dùng wrapper hoặc cơ chế khóa phiên bản build tool đã được repository quản lý, chẳng hạn Maven Wrapper hoặc Gradle Wrapper. Điều này giúp local và CI sử dụng cùng phiên bản, giảm sai khác do máy developer cài công cụ khác nhau.

Khi thử nghiệm scanner, cần kiểm tra:

- Build chạy được từ checkout sạch.
- Scanner không phụ thuộc file cache chỉ tồn tại trên máy cá nhân.
- Plugin và scanner version được khóa hoặc quản lý rõ.
- Dependency resolution có thể tái lập theo lockfile hoặc repository policy.
- Build failure được giữ nguyên exit code.
- Scanner không vô tình chạy trước compile nếu cần bytecode.
- Task analysis không làm thay đổi artifact phát hành ngoài dự kiến.

### Multi-module và monorepo

Một repository có thể chứa nhiều module với dependency và build lifecycle riêng. Công cụ cần biết module nào đã build, module nào được phân tích, report nào thuộc module nào và cách tổng hợp kết quả.

Đánh giá các tình huống:

- Chỉ một module thay đổi: scanner có thể phân tích module đó và dependency cần thiết không?
- Một module compile thất bại: report có ghi rõ module bị bỏ qua không?
- Các module dùng ngôn ngữ hoặc JDK khác nhau: có thể cấu hình riêng không?
- Report coverage được tạo theo module: hệ thống có tổng hợp đúng và tránh double count không?
- Build có task song song: scanner có đọc artifact sau khi task hoàn tất không?
- Monorepo có nhiều package manager: cấu hình có thể quản lý theo workspace không?

Không nên chỉ kiểm tra một project đơn giản nếu repository thật có nhiều module. POC cần có ít nhất một module phụ thuộc, một module test và một tình huống thay đổi chéo module.

## Đánh giá test framework và coverage report

Coverage là dữ liệu đầu vào quan trọng cho quality gate. Công cụ phân tích có thể tự chạy test hoặc chỉ nhập report được tạo từ test runner. Cần xác định rõ trách nhiệm này để tránh giả định scanner sẽ tự biết test nào đã chạy.

### Xác minh định dạng coverage

Các định dạng thường gặp tùy hệ sinh thái gồm:

| Hệ sinh thái | Công cụ/report ví dụ | Điều cần xác minh |
|---|---|---|
| Java | JaCoCo XML/`.exec`, Cobertura XML | Scanner cần XML hay execution data, đường dẫn report và mapping source/bytecode |
| JavaScript/TypeScript | LCOV (`lcov.info`), Cobertura | Source map, path mapping, package-level report và generated bundle |
| Python | coverage.py XML | Source root, package path, test context và file bị omit |
| .NET | OpenCover, Cobertura, Visual Studio coverage | Collector, target framework, report conversion và module mapping |
| Go | `go test -coverprofile` và report chuyển đổi | Package scope, build tags và cách import vào nền tảng |
| C/C++ | gcov/LCOV hoặc công cụ tương ứng | Compiler instrumentation, object mapping và build flags |

Tên định dạng có thể giống nhau nhưng schema, phiên bản và cách tính khác nhau. Hãy kiểm tra report thực tế và tài liệu tích hợp của scanner, không chỉ dựa vào đuôi file.

### Phân biệt không có report với coverage bằng 0

Ba tình huống sau có ý nghĩa khác nhau:

- **Coverage bằng 0:** report hợp lệ cho thấy không có dòng/nhánh nào trong phạm vi được thực thi.
- **Report missing:** test hoặc bước tạo report chưa chạy, thất bại hoặc lưu sai đường dẫn.
- **Not applicable:** phạm vi thay đổi không có mã được đo theo định nghĩa của công cụ, ví dụ PR chỉ sửa tài liệu.

Không được chuyển missing thành 0 hoặc N/A tùy tiện. Nếu quality gate cần coverage, pipeline phải xác minh report tồn tại, hợp lệ và thuộc đúng commit trước khi gửi scanner.

### Xác minh mapping source path

Coverage report có thể chứa đường dẫn tuyệt đối của runner, đường dẫn source tương đối hoặc tên package. Nếu đường dẫn không khớp checkout của scanner, report có thể bị bỏ qua hoặc coverage gắn sai file.

Trong POC, hãy kiểm tra ít nhất một file có test chạy, một file không được test chạy và một file được sinh tự động. Mở report trong nền tảng để xác nhận line/branch coverage gắn đúng source.

## Đánh giá hỗ trợ IDE và phản hồi tại nơi viết mã

IDE là nơi developer dành nhiều thời gian đọc và sửa mã. Phản hồi sớm giúp phát hiện lỗi trước khi commit, nhưng chỉ hữu ích khi extension tương thích với IDE, ngôn ngữ và phiên bản đang dùng.

### Kiểm tra IDE và extension

Các IDE thường gặp có thể gồm:

- Visual Studio Code.
- IntelliJ IDEA và các IDE cùng hệ sinh thái JetBrains.
- Visual Studio.
- Eclipse.
- IDE hoặc editor chuyên biệt theo ngôn ngữ.

Với mỗi IDE, xác minh:

- Có extension chính thức hoặc plugin được duy trì không?
- Extension hỗ trợ phiên bản IDE và ngôn ngữ nào?
- Có thể đăng nhập vào server hoặc cloud service của tổ chức không?
- Có đồng bộ quality profile/rule set từ server không?
- Finding có cùng rule key và severity với CI không?
- Có hỗ trợ quick fix hoặc remediation an toàn không?
- Extension có làm chậm indexing, autocomplete hoặc build không?
- Có thể quản lý cấu hình và version extension tập trung không?

Danh sách IDE hỗ trợ thay đổi theo sản phẩm, phiên bản và edition. Cần xác minh tài liệu hiện hành và thử trên đúng phiên bản IDE mà nhóm đang triển khai.

### Đồng bộ rule giữa IDE và CI

Một rủi ro thường gặp là IDE và CI dùng hai tập rule khác nhau. Developer sửa hết cảnh báo trong IDE nhưng PR vẫn fail vì server bật thêm rule; hoặc IDE báo nhiều vấn đề không xuất hiện trong CI.

Nên xác định:

- Rule nào được thực thi ở IDE và rule nào chỉ chạy ở server.
- Profile nào là nguồn chính.
- Khi profile thay đổi, extension cập nhật lúc nào.
- Severity và trạng thái issue có mapping nhất quán không.
- Có ngoại lệ theo project/module hay không.
- Cách xử lý khi IDE offline hoặc không kết nối được server.

Không cần mọi kiểm tra nặng chạy trong IDE. SAST phân tích dataflow sâu hoặc kiểm tra toàn bộ dependency có thể phù hợp hơn với CI. IDE nên ưu tiên phản hồi nhanh, trong khi CI là lớp kiểm tra đầy đủ trước khi merge.

### Trải nghiệm developer

Trong POC, không chỉ đo extension có cài được. Hãy quan sát developer có hiểu cảnh báo, mở được rule description, tìm đúng vị trí và sửa được vấn đề không. Đánh giá thời gian phản hồi, mức tiêu thụ tài nguyên và số cảnh báo không hữu ích.

Một extension tốt cần hiển thị đủ thông tin để hành động mà không làm IDE quá tải. Quick fix nên được review và test; không tự động áp dụng thay đổi diện rộng chỉ vì công cụ đề xuất.

## Đánh giá hệ thống quản lý mã và nền tảng Git

Hệ thống quản lý mã thường cung cấp repository, pull request/merge request, branch protection, status check và quyền truy cập. Đây là điểm kết nối để kết quả phân tích ảnh hưởng trực tiếp đến quyết định tích hợp.

Các nền tảng có thể gặp gồm GitHub, GitLab, Bitbucket, Azure Repos hoặc máy chủ Git tự quản. Không nên giả định công cụ hỗ trợ mọi nền tảng giống nhau. Cần kiểm tra theo sản phẩm, phiên bản cloud/self-hosted và edition cụ thể.

### Những khả năng cần xác minh

- **Repository discovery:** kết nối được tổ chức, project, repository và nhóm quyền cần thiết không?
- **PR/MR analysis:** có nhận diện PR/MR, source branch, target branch và commit không?
- **PR decoration:** có thể hiển thị finding, annotation hoặc summary trên PR không?
- **Status checks:** có cập nhật trạng thái pass/fail/pending/error không?
- **Branch protection:** có thể yêu cầu quality gate hoặc check bắt buộc trước merge không?
- **Diff/new code:** có xác định đúng phần thay đổi và baseline không?
- **SCM blame/history:** có đọc được lịch sử Git cần thiết không?
- **Webhook/event:** sự kiện push, PR update, merge và close có được xử lý đúng không?
- **Authentication:** OAuth, app installation, service account hoặc token có đáp ứng chính sách không?
- **Audit:** có lưu ai thay đổi cấu hình, bypass gate hoặc chấp nhận ngoại lệ không?

### Phân biệt Git hosting với CI provider

Git hosting quản lý repository và PR; CI provider chạy build, test và scanner. Một tổ chức có thể dùng GitHub để lưu mã nhưng chạy Jenkins; dùng GitLab để quản lý repository nhưng dùng runner tự quản; hoặc dùng Azure Repos với pipeline riêng.

Do đó, cần đánh giá hai kết nối:

1. Công cụ có thể nhận metadata từ hệ thống Git và cập nhật PR không?
2. Scanner có thể chạy trong CI provider hiện tại và truyền kết quả tới nền tảng phân tích không?

Một tích hợp có thể hỗ trợ GitHub Actions nhưng không tự động hỗ trợ Jenkins, dù repository đều ở GitHub. Tương tự, hỗ trợ GitLab SaaS không nhất thiết đồng nghĩa hỗ trợ mọi phiên bản GitLab self-managed.

### Status check phải gắn với commit chính xác

Khi PR có commit mới, kết quả của commit cũ không còn đủ để cho phép merge. Cần xác minh check được gắn với SHA được đánh giá, cập nhật khi push/rebase và không báo pass khi scanner chưa hoàn tất.

Nếu công cụ phân tích synthetic merge commit, report cần phân biệt head SHA, base SHA và analyzed revision. Branch protection hoặc merge queue phải yêu cầu các check phù hợp trên trạng thái mới nhất.

### Quyền và token tích hợp

Tích hợp SCM có thể cần quyền đọc repository, đọc PR, ghi status hoặc tạo comment. Cần cấp quyền tối thiểu theo khả năng cần dùng. Không dùng token cá nhân có quyền rộng nếu có thể dùng ứng dụng hoặc service identity chuyên biệt.

Xác minh:

- Scope quyền cần thiết và cách cấp/thu hồi.
- Cơ chế lưu secret trong CI.
- Thời hạn và khả năng xoay vòng credential.
- Hành vi khi token hết hạn hoặc app bị gỡ.
- Quyền đọc report và source code ở nền tảng phân tích.
- Audit log cho thao tác thay đổi gate, profile và bypass.

## Đánh giá hỗ trợ CI/CD và môi trường triển khai

Scanner cần chạy ổn định trong môi trường CI hiện tại. Có thể tích hợp qua plugin, CLI, container hoặc dịch vụ cloud nhận kết quả từ pipeline.

Hãy kiểm tra:

- Runner OS và architecture: Linux, Windows, macOS, x86_64 hoặc ARM.
- Container image và quyền truy cập registry.
- Network egress, proxy, certificate và firewall.
- Cache dependency và scanner để giảm thời gian chạy.
- Secret management và service account.
- Artifact storage cho log, test report, coverage và SARIF.
- Parallelism, timeout và resource limit.
- Khả năng retry khi dịch vụ ngoài tạm thời lỗi.
- Hỗ trợ monorepo, nhiều pipeline và nhiều nhánh.
- Cách giữ exit code gốc và xử lý quality gate fail.

Nếu dùng SaaS, cần xác minh mã nguồn hoặc metadata nào được gửi ra ngoài, vùng lưu trữ, retention, quyền truy cập và cam kết bảo mật. Nếu triển khai on-premises, cần tính cả nâng cấp server, database, backup, certificate, monitoring và người vận hành.

## Ma trận tương thích cho repository thực tế

Trước khi chọn công cụ, hãy lập inventory công nghệ. Ma trận nên dựa trên repository thật thay vì một danh sách giả định.

| Repository/module | Ngôn ngữ và phiên bản | Build/test | IDE chính | Git/PR | Report cần nhập |
|---|---|---|---|---|---|
| `backend-api` | Java 21 | Maven, JUnit | IntelliJ IDEA, VS Code | GitHub PR | JaCoCo XML, test XML |
| `web-client` | TypeScript, Node LTS | pnpm, Vitest | VS Code | GitHub PR | LCOV |
| `admin-service` | C#/.NET hiện hành của dự án | `dotnet`, NUnit | Visual Studio | Azure Repos PR | Cobertura/OpenCover |
| `automation` | Python 3.x | Poetry, pytest | VS Code, PyCharm | GitLab MR | coverage.py XML |

Bảng trên chỉ là ví dụ minh họa cách ghi inventory; hãy thay bằng dữ liệu thực tế của tổ chức. Nếu repository có nhiều phiên bản hoặc IDE, ghi rõ số lượng người dùng và mức độ quan trọng để tránh bỏ sót nhóm developer.

### Ma trận hỗ trợ của công cụ

Sau khi lập inventory, đối chiếu từng sản phẩm hoặc cấu hình dự kiến:

| Khả năng | Tool A | Tool B | Tool C | Bằng chứng cần lưu |
|---|---|---|---|---|
| Ngôn ngữ và phiên bản | Đạt/giới hạn/không hỗ trợ | Đạt/giới hạn/không hỗ trợ | Đạt/giới hạn/không hỗ trợ | Tài liệu phiên bản và kết quả POC |
| Framework chính |  |  |  | Repository mẫu và finding đã review |
| Build tool |  |  |  | Log build/scanner và cấu hình mẫu |
| Multi-module/monorepo |  |  |  | Report module và test thay đổi chéo |
| Test/coverage format |  |  |  | Report nhập thành công và mapping đúng |
| IDE/extension |  |  |  | Phiên bản IDE, thời gian phản hồi và rule parity |
| Git hosting/PR |  |  |  | PR annotation, status check và commit SHA |
| CI provider/runner |  |  |  | Pipeline chạy trên runner thật |
| Authentication/security |  |  |  | Scope quyền, secret flow và audit |
| Deployment/operations |  |  |  | Sizing, backup, upgrade và monitoring |

Không để ô trống bị hiểu là “đạt”. Dùng trạng thái rõ như `Verified`, `Limited`, `Not supported`, `Not tested` hoặc `Not applicable`. Mỗi trạng thái cần có nguồn bằng chứng và ngày xác minh.

## Đánh giá theo phiên bản, edition và cách triển khai

Một tính năng có thể chỉ có ở edition nhất định, chỉ hỗ trợ trên SaaS hoặc chỉ hoạt động khi cài plugin riêng. Các khác biệt này thường ảnh hưởng đến PR analysis, branch analysis, portfolio, security rules, API hoặc governance.

Khi xác minh tài liệu nhà cung cấp, ghi lại:

- Tên sản phẩm và edition.
- Phiên bản server hoặc dịch vụ cloud.
- Phiên bản scanner, plugin và IDE extension.
- Phiên bản Git provider và CI provider.
- Tính năng nào yêu cầu license hoặc add-on.
- Hạn hỗ trợ của phiên bản và lịch nâng cấp.
- Giới hạn số repository, project, LOC, user hoặc concurrent analysis nếu áp dụng.
- Khả năng xuất dữ liệu và chuyển đổi khi rời nền tảng.

Trang giới thiệu sản phẩm có thể mô tả khả năng chung, còn ma trận tương thích chi tiết thường nằm trong tài liệu theo phiên bản. Với tính năng quan trọng như PR decoration hoặc hỗ trợ language version mới, cần thử trên đúng cấu hình dự kiến trước khi ký quyết định.

## Đánh giá độ sâu và chất lượng phân tích

Tương thích kỹ thuật là điều kiện cần, nhưng công cụ cũng phải phát hiện đúng vấn đề có ý nghĩa. Một analyzer hỗ trợ nhiều ngôn ngữ nhưng chỉ có rule cơ bản có thể không đủ cho ứng dụng có rủi ro bảo mật cao.

Nên đánh giá:

- Số lượng và chất lượng rule theo ngôn ngữ.
- Phân tích ngữ nghĩa, call graph và dataflow.
- Rule cho framework và API phổ biến.
- Khả năng tùy chỉnh rule và quality profile.
- Khả năng phân biệt issue mới với issue tồn đọng.
- Fingerprint và theo dõi issue qua refactor.
- False positive và false negative trong tập mẫu đã review.
- Severity, confidence và mô tả remediation.
- Khả năng nhập kết quả từ công cụ chuyên biệt khác.

Không nên dùng số lượng rule như thước đo duy nhất. Một rule chất lượng có mô tả rõ, bằng chứng chính xác và hướng khắc phục tốt có giá trị hơn nhiều rule trùng lặp hoặc thường xuyên báo sai.

### Tạo tập mẫu kiểm chứng

Chọn một số đoạn mã đã biết có vấn đề và một số đoạn mã an toàn. Ví dụ:

- Một bug có thể tái hiện bằng test.
- Một code smell đã được nhóm review xác nhận.
- Một vulnerability có nguồn và điểm sử dụng rõ.
- Một dependency có advisory đã biết.
- Một đoạn mã an toàn nhưng dễ bị rule generic báo nhầm.
- Một hàm có complexity cao nhưng hợp lệ theo nghiệp vụ.
- Một file có test và coverage report đã xác minh.

Chạy từng công cụ trên cùng revision và profile phù hợp. So sánh finding với kết luận của reviewer chuyên môn, không chỉ so sánh tổng số cảnh báo. Ghi nhận finding đúng, finding sai, vấn đề bị bỏ sót và thời gian cần để triage.

## Đánh giá vận hành, bảo mật và quản trị

Tool selection không dừng ở việc scanner chạy được. Nhóm cần biết ai quản lý nền tảng, dữ liệu được lưu ở đâu, quyền được cấp ra sao và có thể duy trì lâu dài không.

### Cloud hay self-hosted

| Tiêu chí | SaaS/cloud | Self-hosted/on-premises |
|---|---|---|
| Vận hành hạ tầng | Nhà cung cấp quản lý phần lớn server/service | Tổ chức chịu trách nhiệm hạ tầng và nâng cấp |
| Kiểm soát dữ liệu | Cần đánh giá vùng lưu trữ, xử lý và hợp đồng | Có thể kiểm soát vị trí lưu nhưng phải bảo vệ hạ tầng |
| Nâng cấp | Thường theo lịch nhà cung cấp | Nhóm tự lập kế hoạch, test và triển khai |
| Kết nối mạng | Cần outbound/inbound theo mô hình dịch vụ | Cần thiết kế network, proxy, certificate và backup |
| Khả năng mở rộng | Phụ thuộc quota/plan và giới hạn dịch vụ | Phụ thuộc sizing và năng lực vận hành |
| Tùy biến | Phụ thuộc API và khả năng cấu hình dịch vụ | Có thể có thêm quyền kiểm soát nhưng không phải sản phẩm nào cũng cho phép tùy biến sâu |

Không có lựa chọn nào luôn tốt hơn. Quyết định phụ thuộc chính sách dữ liệu, năng lực vận hành, khả năng kết nối, yêu cầu audit và tổng chi phí sở hữu.

### Quyền truy cập và bảo vệ dữ liệu

Kiểm tra xem scanner hoặc nền tảng có nhận source code, log, report, dependency metadata hay thông tin PR. Xác định:

- Dữ liệu nào rời khỏi môi trường nội bộ.
- Ai có thể xem source và report.
- Cơ chế mã hóa khi truyền và khi lưu.
- Retention và khả năng xóa dữ liệu.
- Secret masking và cách xử lý credential.
- Audit log và phân quyền theo project/team.
- Cách xử lý dữ liệu khi chấm dứt dịch vụ.

Không đưa token, password, private key hoặc dữ liệu cá nhân vào report chỉ để tăng khả năng chẩn đoán. Nếu tool cần credential, dùng secret store và quyền tối thiểu.

### Quản trị profile, gate và ngoại lệ

Xác minh công cụ hỗ trợ:

- Quản lý quality profile theo ngôn ngữ hoặc project.
- Versioning và lịch sử thay đổi rule.
- Quality gate riêng cho mã mới và overall code.
- Phân quyền thay đổi ngưỡng và profile.
- Ngoại lệ có lý do, owner, approver và expiry.
- Audit khi bypass hoặc chấp nhận rủi ro.
- Export/import cấu hình để tái lập giữa môi trường.

Nếu không thể truy vết ai thay đổi profile hoặc vì sao gate được bypass, việc giải thích xu hướng chất lượng và kiểm toán sẽ khó khăn.

## Thực hiện proof of concept trước khi lựa chọn

POC (proof of concept) cần trả lời các câu hỏi tương thích và vận hành trên repository thật. Không nên chỉ demo một project nhỏ do nhà cung cấp chuẩn bị sẵn.

### Phạm vi POC

Chọn một tập đại diện gồm:

- Một repository hoặc monorepo có cấu trúc tương tự dự án thật.
- Các ngôn ngữ và phiên bản quan trọng.
- Build tool, test framework và coverage report thực tế.
- IDE của các nhóm developer chính.
- Git hosting, PR/MR và branch protection đang sử dụng.
- CI runner và network policy tương tự production.
- Một số issue đã biết và một số đoạn mã an toàn để kiểm tra false positive.

### Các bước thử nghiệm

1. Kết nối repository và xác minh quyền tối thiểu.
2. Build từ checkout sạch bằng wrapper/phiên bản chuẩn.
3. Chạy test và tạo report coverage.
4. Chạy scanner trên đúng source/bytecode và xác nhận toàn bộ module cần thiết được phân tích.
5. Kiểm tra finding, vị trí, rule, severity và fingerprint.
6. Cài IDE extension trên các phiên bản IDE đại diện và so sánh phản hồi với CI.
7. Mở PR thử, kiểm tra annotation, status check, baseline và quality gate.
8. Push commit mới, rebase và kiểm tra trạng thái được cập nhật đúng SHA.
9. Cố ý tạo test failure, scanner error hoặc missing report trong môi trường thử nghiệm để kiểm tra xử lý lỗi.
10. Đo thời gian chạy, tài nguyên, false positive, effort triage và trải nghiệm developer.
11. Kiểm tra export dữ liệu, API, quyền, audit và quy trình gỡ tích hợp.

### Tiêu chí POC đạt

POC nên có tiêu chí đo trước khi chạy, ví dụ:

- Tất cả ngôn ngữ/module quan trọng được phân tích theo đúng phiên bản.
- Không có module bắt buộc bị bỏ qua âm thầm.
- Build/test/coverage report được nhập đúng.
- Finding mẫu được phát hiện và trỏ đúng file/vị trí.
- False positive nằm trong mức nhóm có thể triage.
- IDE và CI có kết quả nhất quán theo rule/profile đã thống nhất.
- PR status gắn đúng commit và gate không báo pass khi dữ liệu bắt buộc thiếu.
- Thời gian chạy và tài nguyên nằm trong giới hạn pipeline.
- Quyền và dữ liệu đáp ứng chính sách bảo mật.
- Nhóm có thể vận hành, cập nhật và hỗ trợ công cụ.

Nếu một tiêu chí quan trọng không đạt, ghi rõ giới hạn và phương án bù đắp. Không nên đánh dấu “đạt” chỉ vì có workaround chưa được thử trên quy mô thực tế.

## Chấm điểm và ra quyết định có trọng số

Sau POC, có thể dùng scorecard để so sánh các phương án. Trọng số cần phản ánh ưu tiên của tổ chức; các con số dưới đây chỉ minh họa cách tính, không phải chuẩn chung.

| Tiêu chí | Trọng số minh họa | Bằng chứng |
|---|---:|---|
| Ngôn ngữ, phiên bản và framework | 25% | Ma trận hỗ trợ và tập mã mẫu |
| Build, test và coverage | 15% | Pipeline chạy thật, report mapping đúng |
| IDE và trải nghiệm developer | 10% | Extension, độ trễ, rule parity và phản hồi người dùng |
| SCM, PR và branch protection | 15% | Annotation, status check và commit association |
| Chất lượng phân tích và rule | 15% | Finding đúng, false positive, dataflow và remediation |
| Bảo mật và quản trị | 10% | Quyền, audit, retention, exception workflow |
| Vận hành và tổng chi phí | 10% | Sizing, hỗ trợ, nâng cấp, license và thời gian quản trị |

Có thể chấm mỗi tiêu chí theo thang 1–5, trong đó 1 là không đáp ứng, 3 là đáp ứng có giới hạn hoặc cần workaround, 5 là đáp ứng tốt với bằng chứng POC. Điểm tổng có thể tính:

\[
\text{Điểm tổng} = \sum_{i=1}^{n}(\text{Điểm}_i \times \text{Trọng số}_i)
\]

Không dùng điểm tổng để che một tiêu chí bắt buộc bị thiếu. Ví dụ, nếu tổ chức yêu cầu PR check trên hệ thống Git hiện tại, công cụ không hỗ trợ nền tảng đó có thể bị loại dù điểm ở các tiêu chí khác cao.

### Tách tiêu chí bắt buộc và tiêu chí ưu tiên

- **Must-have:** hỗ trợ ngôn ngữ chính, chạy được trên CI, bảo vệ dữ liệu, liên kết đúng commit và cung cấp kết quả cần cho gate.
- **Should-have:** IDE integration, PR decoration, multi-module, API, report export và quản lý profile thuận tiện.
- **Nice-to-have:** dashboard nâng cao, custom workflow, AI assistance hoặc tính năng bổ sung không ảnh hưởng điều kiện kiểm soát cốt lõi.

Đặt ngưỡng loại trừ cho must-have trước khi chấm điểm. Cách này tránh chọn một công cụ nhiều tính năng nhưng không thể dùng cho repository quan trọng.

## Ví dụ lựa chọn cho một tổ chức có nhiều công nghệ

Một tổ chức có backend Java, frontend TypeScript và một dịch vụ Python. Developer dùng IntelliJ IDEA, VS Code và PyCharm; mã được lưu trên GitHub Enterprise, một số pipeline chạy GitHub Actions và một số chạy Jenkins.

Nhóm không nên chọn công cụ chỉ vì công cụ có extension tốt cho IntelliJ. Họ cần xác minh:

1. Analyzer hỗ trợ đúng phiên bản Java, TypeScript và Python đang dùng.
2. Build Maven, pnpm và Poetry có thể tích hợp trong pipeline.
3. JaCoCo XML, LCOV và coverage.py XML được nhập đúng.
4. Extension hoạt động trên các IDE chính, hoặc có quy trình CLI/PR đủ tốt cho IDE chưa được hỗ trợ.
5. GitHub Enterprise được hỗ trợ ở đúng phiên bản và cách triển khai.
6. Cả GitHub Actions và Jenkins đều có thể gọi scanner và gửi report.
7. Required checks được gắn với commit mới nhất và không pass khi scanner lỗi.
8. Quality profile và gate có thể quản lý thống nhất nhưng vẫn cấu hình phù hợp từng ngôn ngữ.

Nếu một IDE không được hỗ trợ, nhóm có thể dùng PR annotation làm kênh phản hồi chính cho nhóm đó. Nếu một build tool không có plugin, CLI có thể là phương án phù hợp sau khi POC chứng minh scanner nhận đủ dữ liệu. Mọi workaround cần có owner, tài liệu và kiểm tra khi nâng cấp toolchain.

## Những sai lầm thường gặp khi chọn công cụ

- **Chỉ nhìn danh sách ngôn ngữ:** bỏ qua phiên bản, framework và độ sâu phân tích.
- **Nhầm hỗ trợ source với hỗ trợ IDE:** scanner chạy trong CI không có nghĩa editor có extension tương ứng.
- **Nhầm có plugin build với tích hợp đầy đủ:** plugin có thể không hỗ trợ multi-module hoặc phiên bản build tool mới.
- **Không kiểm tra coverage format:** scanner chạy nhưng không nhập được report nên gate dựa trên dữ liệu thiếu.
- **Chỉ thử trên một project nhỏ:** bỏ qua vấn đề monorepo, dependency và generated code.
- **Không kiểm tra PR/SCM:** dashboard có kết quả nhưng không thể gắn vào đúng PR hoặc commit.
- **Dùng Git hosting như thể đó là CI:** bỏ qua khác biệt giữa nơi lưu mã và nơi chạy pipeline.
- **Không xác minh edition/version:** tính năng cần thiết chỉ có trong plan hoặc bản phát hành khác.
- **Không đo false positive:** số finding lớn tạo gánh nặng triage và làm developer mất niềm tin.
- **Chấm điểm trung bình để che must-have:** một tích hợp bắt buộc không hoạt động vẫn bị bỏ qua.
- **Không xem xét quyền và dữ liệu:** source/report có thể được gửi tới nơi không phù hợp chính sách.
- **Không tính chi phí vận hành:** license chỉ là một phần của tổng chi phí sở hữu.
- **Không thử tình huống lỗi:** pipeline xanh trong demo nhưng không lưu report khi scanner hoặc test thất bại.
- **Không kiểm tra khả năng rời nền tảng:** mất report, finding history hoặc cấu hình khi thay công cụ.

## Quy trình lựa chọn công cụ theo bằng chứng

Một quy trình có thể áp dụng cho nhóm phát triển:

1. **Lập inventory:** liệt kê repository, ngôn ngữ, phiên bản, framework, build/test, IDE, Git hosting và CI.
2. **Xác định mục tiêu:** rule, security, coverage, duplication, complexity, PR feedback và quality gate cần đạt.
3. **Đặt tiêu chí bắt buộc:** xác định những tích hợp không thể thiếu và chính sách dữ liệu.
4. **Lập ma trận hỗ trợ:** ghi trạng thái verified/limited/not supported/not tested cùng bằng chứng.
5. **Chọn ứng viên:** chỉ đưa vào POC những công cụ vượt qua tiêu chí bắt buộc.
6. **Chạy POC trên repository thật:** kiểm tra build, test, report, IDE, PR, CI và trường hợp lỗi.
7. **Đánh giá chất lượng phát hiện:** so sánh với finding đã biết, false positive và review chuyên môn.
8. **Đo trải nghiệm và vận hành:** thời gian phản hồi, tài nguyên, quyền, retention, support và chi phí.
9. **Chấm scorecard:** dùng trọng số được thống nhất trước và lưu lý do cho từng điểm.
10. **Quyết định và ghi giới hạn:** nêu rõ module/IDE/build nào chưa hỗ trợ và workaround được chấp thuận.
11. **Triển khai thử có kiểm soát:** bắt đầu ở một vài repository, theo dõi metric và phản hồi.
12. **Rà soát định kỳ:** đánh giá lại khi ngôn ngữ, IDE, build tool, Git provider hoặc phiên bản scanner thay đổi.

## Checklist đánh giá trước khi mua hoặc triển khai

- [ ] Đã có inventory ngôn ngữ, phiên bản và framework theo repository/module.
- [ ] Đã xác minh độ sâu phân tích cho từng ngôn ngữ quan trọng.
- [ ] Đã kiểm tra build tool, wrapper, multi-module và monorepo.
- [ ] Đã xác minh test framework và coverage report format.
- [ ] Đã kiểm tra mapping coverage với source đúng commit.
- [ ] Đã xác minh IDE extension và phiên bản IDE của developer.
- [ ] IDE và CI có rule/profile nhất quán hoặc có quy định khác biệt rõ.
- [ ] Đã kiểm tra Git hosting, PR/MR, status checks và branch protection.
- [ ] Đã xác minh scanner chạy trên CI provider và runner thực tế.
- [ ] Đã kiểm tra SCM history, merge base và commit association.
- [ ] Đã thử finding mẫu, false positive và trường hợp analyzer bỏ sót.
- [ ] Đã đánh giá quyền, token, dữ liệu source/report và retention.
- [ ] Đã xác minh edition, version, license và giới hạn dịch vụ.
- [ ] Đã tính chi phí triển khai, vận hành, nâng cấp và hỗ trợ.
- [ ] Đã thử các tình huống build/test/scanner/report failure.
- [ ] Có ma trận tương thích với bằng chứng và ngày xác minh.
- [ ] Must-have được đánh giá riêng, không bị che bởi điểm trung bình.
- [ ] Có kế hoạch POC, triển khai thử và rà soát khi toolchain thay đổi.

## Kết luận

Đánh giá công cụ kiểm tra chất lượng mã cần xem toàn bộ chuỗi ngôn ngữ, build, test, coverage, IDE, SCM, PR và CI. Mỗi khả năng phải được xác minh ở đúng phiên bản, edition và môi trường triển khai; tên ngôn ngữ trong danh sách hỗ trợ không chứng minh analyzer hiểu framework hoặc tạo được phản hồi hữu ích. Ma trận tương thích dựa trên repository thật, POC có finding mẫu và tiêu chí must-have giúp phát hiện giới hạn trước khi triển khai rộng. Khi lựa chọn dựa trên bằng chứng về độ sâu phân tích, trải nghiệm developer, khả năng tích hợp PR, bảo mật và chi phí vận hành, nhóm có thể xây dựng vòng kiểm tra liên tục nhất quán từ IDE đến quality gate và nhánh chính.
