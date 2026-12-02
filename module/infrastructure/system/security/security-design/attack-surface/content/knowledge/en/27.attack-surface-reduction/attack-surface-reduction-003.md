# Remove unused dependency: loại bỏ thành phần không còn cần thiết

**Remove unused dependency** là việc xác định và loại bỏ package, library, module, plugin, SDK hoặc build component không còn cần thiết đối với ứng dụng và quy trình phát hành. Mỗi dependency bổ sung mã nguồn, maintainer, release process, quyền cài đặt, transitive dependency và khả năng thực thi trong build hoặc runtime. Dependency không được sử dụng vẫn có thể làm tăng attack surface nếu được đóng gói, cài vào môi trường chạy, tải trong pipeline hoặc có lifecycle script được thực thi.

Loại bỏ dependency dư thừa giúp giảm số thành phần phải theo dõi lỗ hổng, giảm nguy cơ supply chain compromise, giảm kích thước artifact và đơn giản hóa việc nâng cấp. Tuy nhiên, một package không có import trực tiếp chưa chắc đã không được dùng. Framework có thể nạp plugin bằng reflection, service loader, entry point, annotation, configuration hoặc tên module; một dependency có thể chỉ được gọi trong một tính năng ít chạy hoặc một môi trường production đặc biệt.

Vì vậy, loại bỏ dependency cần dựa trên bằng chứng từ manifest, lockfile, source, build graph, runtime, configuration và owner. Quy trình an toàn là xác định chính xác dependency và phạm vi ảnh hưởng, kiểm tra cả dependency trực tiếp lẫn bắc cầu, loại bỏ bằng package manager, cập nhật lockfile và SBOM, sau đó xác minh build, test, runtime và release artifact.

## Dependency làm tăng attack surface như thế nào?

Một ứng dụng thường phụ thuộc vào nhiều lớp package: thư viện trực tiếp, thư viện bắc cầu, framework plugin, compiler/build plugin, test tool, CLI, container base image và dependency được tải trong pipeline. Mỗi thành phần có thể mang theo mã thực thi, quyền truy cập file/network, lifecycle hook hoặc dependency khác.

~~~mermaid
flowchart TD
    APP[Application source] --> DIRECT[Direct dependencies]
    DIRECT --> TRANS[Transitive dependencies]
    APP --> PLUG[Framework / runtime plugins]
    BUILD[Build plugins and tools] --> TRANS
    TRANS --> ART[Build artifact]
    PLUG --> ART
    ART --> RUN[Runtime environment]
    BUILD --> PIPE[CI / release pipeline]
    RUN --> SURFACE[Application attack surface]
    PIPE --> SURFACE
~~~

Một dependency có thể tác động đến attack surface theo nhiều cách:

- Mã của package được nạp vào process và có thể thực thi trong quyền của ứng dụng.
- Package mở thêm parser, protocol, endpoint, plugin hoặc handler không cần thiết.
- Transitive dependency mang theo thư viện có lỗ hổng.
- Lifecycle script hoặc build plugin chạy trong CI với quyền truy cập repository, token hoặc artifact.
- Dependency không được dùng ở runtime nhưng vẫn có trong container image hoặc package phát hành.
- Package bị chiếm quyền maintainer hoặc phát hành bản độc hại.
- Package trùng tên hoặc namespace không rõ có thể tạo nguy cơ dependency confusion.
- Một package cũ khiến ứng dụng giữ lại API hoặc code path không còn được kiểm soát.

Không phải dependency nào cũng có cùng rủi ro. Package chỉ dùng trong test có phạm vi khác package được bundle vào production; build plugin chạy với quyền CI có thể nguy hiểm dù không nằm trong runtime image. Cần phân loại theo nơi cài đặt, thời điểm thực thi và quyền mà package có.

## Phân biệt direct, transitive và dependency theo môi trường

| Loại dependency | Mô tả | Câu hỏi cần trả lời |
|---|---|---|
| Direct dependency | Được khai báo trực tiếp trong manifest | Mã hoặc cấu hình nào dùng package này? |
| Transitive dependency | Được kéo vào bởi một package khác | Package cha nào cần nó và có thể thay thế không? |
| Runtime dependency | Có mặt khi ứng dụng chạy | Có được nạp hoặc gọi trong production không? |
| Development dependency | Dùng cho local development hoặc build | Có bị đóng gói hoặc cài vào production image không? |
| Test dependency | Dùng trong unit/integration test | Có được tách khỏi runtime artifact không? |
| Build plugin/tool | Tham gia compile, package, code generation hoặc release | Có quyền gì trong CI và có chạy script không? |
| Optional/platform dependency | Chỉ dùng cho feature hoặc nền tảng cụ thể | Feature/OS nào còn cần package? |
| Vendored dependency | Source hoặc binary được copy vào repository | Có owner, version và cách cập nhật không? |
| Container/base image dependency | Package nằm trong image hoặc layer | Image production có thực sự cần package không? |

Một package có thể thuộc nhiều nhóm tùy cách dùng. Không xóa chỉ vì tên package không xuất hiện trong source. Dependency có thể được nạp bằng reflection, annotation processing, plugin discovery, native binding, template, configuration hoặc service registration.

## Vì sao dependency không sử dụng vẫn có rủi ro?

### Mã có mặt trong artifact

Package có thể được bundle hoặc copy vào artifact dù tính năng sử dụng nó đã bị bỏ. Mã đó có thể vẫn được load khi ứng dụng khởi động, mở port, đăng ký handler hoặc khởi tạo background thread.

### Lifecycle và build execution

Một số package chạy script khi cài đặt, build hoặc package. Build plugin có thể đọc source, environment variable, credential, signing material hoặc upload artifact. Package không được gọi trong runtime vẫn có thể có rủi ro ở supply chain.

### Transitive exposure

Dependency trực tiếp có thể kéo vào nhiều package bắc cầu. Nếu package cha không còn cần thiết, toàn bộ nhánh transitive có thể được loại bỏ. Nếu package cha vẫn cần, phải xem có thể thay thế hoặc tắt feature để giảm nhánh phụ thuộc không.

### Vulnerability và maintenance burden

Mỗi dependency cần theo dõi version, advisory, license, maintainer, release cadence và tương thích. Dependency không cần thiết làm tăng số finding, công sức patch và nguy cơ giữ lại phiên bản lỗi thời.

### Package namespace và source trust

Package không dùng có thể vẫn được resolve từ registry, mirror hoặc source không được quản lý. Manifest và lockfile cần chỉ rõ source, version và integrity để tránh tải nhầm package.

## Xác định dependency thực sự không còn được sử dụng

Không nên kết luận package unused chỉ từ việc tìm kiếm tên trong source. Cần kết hợp nhiều phương pháp.

### 1. Kiểm tra manifest và lockfile

Tìm package được khai báo trực tiếp, version constraint, optional flag, extras, feature và package manager source. Đối chiếu lockfile để biết version thực tế, transitive dependency và package có mặt trong từng platform.

### 2. Kiểm tra source và import

Tìm import, require, module reference, namespace, API call, type reference, annotation và resource. Kiểm tra cả generated source, test, script, migration, CLI và code chỉ chạy theo feature flag.

### 3. Kiểm tra cấu hình và plugin discovery

Tìm package name trong:

- Framework configuration.
- Plugin registry và entry point.
- Dependency injection container.
- Service loader hoặc module discovery.
- Reflection và dynamic import.
- Annotation processor và compiler plugin.
- Serialization, codec, driver và provider registry.
- Template, build script, migration và scheduled task.

### 4. Kiểm tra runtime evidence

Quan sát package được load hoặc gọi trong các luồng nghiệp vụ đại diện. Có thể dùng application telemetry, class/module loading log, profiling, process map, tracing hoặc test coverage. Runtime evidence không chứng minh package sẽ không được dùng trong mọi tình huống nếu chưa bao phủ các feature, tenant, platform và lịch chạy.

### 5. Kiểm tra dependency graph

Xác định package nào kéo package cần xem xét vào. Nếu package là transitive, không xóa file lock thủ công; xác định dependency cha và lý do nó cần package đó.

### 6. Xác nhận với owner

Hỏi owner của service, feature hoặc build pipeline về mục đích sử dụng, compatibility và kế hoạch thay thế. Một dependency có thể được dùng bởi một team khác, một tác vụ batch theo tháng hoặc một quy trình recovery hiếm khi chạy.

## False positive khi tìm dependency unused

Một số cách sử dụng không xuất hiện dưới dạng import tĩnh:

- Reflection theo class name hoặc module string.
- Plugin được phát hiện từ entry point hoặc metadata.
- ServiceLoader, dependency injection hoặc framework auto-configuration.
- Annotation processor và generated code.
- Native library được load theo platform.
- Driver được chọn từ cấu hình runtime.
- Template hoặc script được tải động.
- Feature flag bật ở một môi trường cụ thể.
- Test, migration, admin CLI, scheduled job hoặc disaster recovery.
- Package chỉ được dùng trong một tenant, region hoặc operating system.

Vì vậy, kết quả static analysis là tín hiệu để điều tra, không phải bằng chứng cuối cùng. Cần xem cả cấu hình deployment và runtime context.

## Dependency inventory

Một inventory giúp biết package nằm ở đâu, ai sở hữu và có được đưa vào production hay không.

| Trường | Nội dung |
|---|---|
| Package name | Tên package/module |
| Ecosystem | npm, Maven, Gradle, PyPI, Go, NuGet, RubyGems hoặc khác |
| Version | Version đã resolve |
| Source/registry | Registry, repository hoặc mirror |
| Dependency type | Direct, transitive, dev, test, build, optional hoặc vendored |
| Parent dependency | Package kéo dependency vào nếu là transitive |
| Usage evidence | Import, config, plugin, runtime load hoặc test |
| Runtime presence | Có trong production image/process hay không |
| Build execution | Có chạy lifecycle script/plugin trong CI không |
| Owner | Team chịu trách nhiệm |
| License | License và nghĩa vụ liên quan |
| Vulnerability | Advisory/CVE và trạng thái xử lý |
| Integrity | Lockfile checksum, signature hoặc provenance |
| Decision | Keep, remove, replace, isolate hoặc investigate |
| Evidence | PR, test, SBOM, scan và runtime reference |
| Review date | Thời điểm đánh giá lại |

Không lưu credential hoặc registry token vào inventory. Dùng reference đến package manager config và secret store có kiểm soát.

## Quy trình loại bỏ dependency an toàn

### 1. Xác định package và phạm vi

Ghi tên, ecosystem, version, direct/transitive, môi trường, owner và artifact có chứa package. Xác định package nằm trong runtime, build, test, container image hay toolchain.

### 2. Thu thập evidence sử dụng

Kiểm tra import, dynamic loading, configuration, plugin registry, generated code, scripts, runtime telemetry và feature flags. Ghi rõ thời gian quan sát và luồng chưa được kiểm tra.

### 3. Xác định quan hệ phụ thuộc

Với direct dependency, tìm nơi khai báo và nơi dùng. Với transitive dependency, xác định parent package và xem có thể nâng cấp, thay thế hoặc cấu hình lại parent không. Không xóa dependency bắc cầu khỏi lockfile bằng chỉnh sửa thủ công.

### 4. Đánh giá rủi ro thay đổi

Xem API compatibility, native binding, build plugin, runtime initialization, license, package source và side effect. Xác định có cần thay thế package hoặc tách feature trước khi xóa không.

### 5. Loại bỏ bằng package manager

Sửa manifest bằng lệnh hoặc công cụ của package manager. Cập nhật lockfile bằng phiên bản package manager được dự án hỗ trợ. Không xóa cache hoặc thư mục cài đặt như cách thay thế cho việc cập nhật manifest/lockfile.

### 6. Kiểm tra dependency graph và artifact

Resolve lại graph, kiểm tra package không còn trong nhánh cần loại bỏ và xác nhận artifact mới không chứa package dư. Nếu package chỉ được loại khỏi dev/test, xác minh runtime image và release bundle không bị ảnh hưởng.

### 7. Build, test và xác minh runtime

Chạy build và test phù hợp, kiểm tra plugin discovery, feature flag, platform matrix, startup, integration và job nền. So sánh SBOM trước/sau để xác minh package đã biến mất đúng phạm vi.

### 8. Review, merge và duy trì

Yêu cầu owner review, ghi lý do loại bỏ, evidence, kết quả test và thay đổi attack surface. Theo dõi finding tái xuất hiện khi package được thêm lại bởi dependency khác.

## Công cụ phân tích dependency theo hệ sinh thái

### JavaScript và Node.js

Các công cụ package manager có thể hiển thị cây dependency và lý do một package được cài:

~~~bash
npm ls --all
npm explain package-name
~~~

Với npm, lệnh remove/uninstall cập nhật manifest và lockfile theo trạng thái package manager. Với pnpm hoặc Yarn, dùng lệnh tương ứng của phiên bản dự án. Kiểm tra cả workspace, optional dependency, peer dependency và package được bundle bởi build tool.

### Maven và Gradle

Maven có thể hiển thị dependency tree và phân tích dependency được khai báo nhưng không được dùng theo static bytecode analysis:

~~~bash
mvn dependency:tree
mvn dependency:analyze
~~~

Gradle có thể hiển thị dependency graph và lý do một dependency được resolve:

~~~bash
./gradlew dependencies
./gradlew dependencyInsight --dependency package-name
~~~

Kết quả phân tích tĩnh có thể bỏ sót reflection, service loader, annotation, runtime plugin và framework configuration. Kiểm tra scope compile/runtime/test và plugin block riêng.

### Python

Với Python, kiểm tra dependency declaration, lockfile, extras, optional group và import. Công cụ như pipdeptree hoặc lệnh tree của environment manager giúp xem graph; không dựa duy nhất vào import scan vì plugin và dynamic import có thể không xuất hiện tĩnh.

~~~bash
python -m pip list
pipdeptree
~~~

Sau khi sửa pyproject/requirements và lockfile, tạo environment sạch từ lockfile rồi chạy test. Tránh chỉ uninstall package trong virtual environment vì manifest có thể cài lại nó ở lần build tiếp theo.

### Go

Go có thể truy vết lý do module xuất hiện và đồng bộ module graph:

~~~bash
go mod why -m example.com/module
go mod graph
go mod tidy
~~~

Kiểm tra build tags, platform-specific files, generated code và module được dùng trong tool hoặc command riêng. Không chỉ xem package trong main binary.

### Nguyên tắc chung

- Dùng package manager và version được dự án pin.
- Thực hiện trên branch riêng và diff có thể review.
- Không sửa trực tiếp lockfile bằng thao tác tìm/xóa chuỗi.
- Chạy trong environment sạch để phát hiện dependency ẩn.
- Kiểm tra workspace, monorepo và package riêng theo platform.
- Lưu output dependency tree hoặc SBOM làm evidence.

## Transitive dependency và cách loại bỏ đúng

Nếu package A kéo package B vào, nhưng B không được source ứng dụng sử dụng trực tiếp, có thể B vẫn là dependency bắt buộc của A. Không xóa B khỏi lockfile để ép graph.

Các lựa chọn:

- Nếu A không còn cần, loại bỏ A và để package manager tính lại graph.
- Nếu A còn cần nhưng B có lỗ hổng, nâng cấp A lên phiên bản đã thay đổi dependency.
- Nếu A cho phép tắt feature kéo B vào, dùng cấu hình được nhà cung cấp hỗ trợ và kiểm thử.
- Nếu B chỉ là optional dependency cho platform không dùng, xác minh packaging và platform matrix trước khi loại bỏ.
- Nếu cần thay A, đánh giá compatibility, license, maintenance và supply chain của package thay thế.

Một package có thể xuất hiện qua nhiều parent. Cần xác định tất cả đường kéo vào; xóa một parent chưa chắc làm package biến mất.

## Build và runtime dependency phải được tách rõ

Build tool có thể có quyền cao hơn runtime application vì nó chạy trong CI và truy cập source, artifact, signing hoặc deployment credential. Ngược lại, runtime package có thể được đưa vào production image và tiếp xúc với request không tin cậy.

Biện pháp:

- Tách build dependency khỏi runtime dependency.
- Dùng multi-stage build để không copy compiler, package manager cache hoặc test tool vào production image nếu không cần.
- Không chạy package install script không cần thiết trong pipeline.
- Hạn chế quyền và network của build runner.
- Tách test tool khỏi production artifact.
- Dùng minimal base image và xác minh SBOM của image cuối.
- Kiểm tra package được copy qua layer, vendored folder hoặc generated bundle.
- Không cho build plugin dùng credential production nếu chỉ cần quyền đọc source.

Loại dependency khỏi runtime image có thể giảm attack surface ngay cả khi package vẫn cần trong build stage. Tuy nhiên, build stage vẫn cần được bảo vệ như một phần của supply chain.

## Dependency removal và software supply chain

Loại bỏ dependency không thay thế kiểm soát nguồn gốc package. Trong lúc thay đổi, cần xác minh package manager đang lấy package từ registry đúng và lockfile phản ánh dependency đã review.

Kiểm soát:

- Dùng registry allowlist hoặc mirror được quản lý.
- Pin version và giữ checksum/integrity metadata.
- Review package mới hoặc package thay thế trước khi thêm.
- Kiểm tra lifecycle script, install hook và build plugin.
- Dùng SBOM để theo dõi thành phần trong artifact.
- Xác minh provenance/signature cho package quan trọng khi có.
- Theo dõi dependency confusion, typosquatting và package bị chiếm maintainer.
- Không commit registry credential hoặc token vào manifest/lockfile.

Nếu một dependency bị gỡ vì có dấu hiệu compromise, cần xử lý như sự cố supply chain: xác định version đã cài, artifact đã phát hành, thời gian tồn tại và consumer đã nhận package.

## License và tương thích khi loại bỏ hoặc thay thế

Dependency có thể mang nghĩa vụ license, notice, attribution hoặc điều kiện phân phối. Loại bỏ package có thể giảm nghĩa vụ, nhưng thay bằng package khác có thể tạo nghĩa vụ mới.

Trước khi thay thế:

- Kiểm tra license và policy pháp lý của tổ chức.
- Xác minh package thay thế có maintainer và release process đáng tin.
- Đánh giá API compatibility và behavior.
- Kiểm tra performance, memory và platform support.
- Kiểm tra security advisory và lịch sử phát hành.
- Cập nhật notice, SBOM và third-party inventory.

Không chọn package chỉ vì nhỏ hơn hoặc ít dependency hơn. Một package ít phụ thuộc nhưng không được bảo trì hoặc không có quy trình phát hành đáng tin vẫn có thể tạo rủi ro lớn.

## Ví dụ: loại bỏ thư viện preview cũ

Một dịch vụ báo cáo từng dùng thư viện preview để hiển thị liên kết. Feature đã được thay bằng UI nội bộ nhưng package vẫn nằm trong production dependency graph và container image.

Đánh giá:

1. Manifest cho thấy package là direct runtime dependency.
2. Source search không tìm thấy import, nhưng cần kiểm tra plugin registration và framework auto-discovery.
3. Runtime telemetry trong các luồng đại diện không ghi nhận module được load.
4. Owner xác nhận feature đã bị loại bỏ và không có tenant/region nào dùng đường cũ.
5. Dependency tree cho thấy package kéo thêm một parser và một networking library.
6. PR loại bỏ package qua package manager, cập nhật lockfile và manifest.
7. Build image mới, kiểm tra startup, API regression, test suite và feature flag.
8. SBOM mới xác nhận package và nhánh transitive đã biến mất khỏi runtime artifact.

Kết quả cần lưu gồm PR, dependency tree trước/sau, test output, SBOM digest, owner approval và ngày review. Nếu package vẫn cần trong test harness, giữ nó trong test scope riêng và xác minh không đi vào production image.

## Ví dụ: dependency chỉ dùng trong CI

Một plugin build không được ứng dụng gọi khi runtime, nhưng pipeline dùng nó để generate source. Plugin chạy trong runner có quyền đọc repository và publish artifact.

Không thể loại bỏ plugin chỉ vì nó không xuất hiện trong runtime code. Cần xác minh:

- Build task nào gọi plugin?
- Có thể thay bằng tool được quản lý hoặc chức năng của build system không?
- Plugin có lifecycle script hoặc tải binary ngoài không?
- Runner có token, signing key hoặc deploy credential không?
- Plugin có được pin version và checksum không?
- Có thể tách job code generation khỏi job phát hành không?

Nếu plugin thực sự không còn cần, loại bỏ khỏi build configuration và lockfile, sau đó chạy clean build. Nếu vẫn cần, giảm quyền runner, pin nguồn, kiểm tra provenance và giới hạn network.

## Thiết kế Dependency removal inventory

Mỗi lần loại bỏ dependency nên có record:

| Trường | Nội dung |
|---|---|
| Change ID | PR hoặc change reference |
| Package | Tên, ecosystem và version |
| Dependency path | Direct/transitive và parent chain |
| Scope | Runtime, build, test, dev, optional hoặc container |
| Reason | Không còn dùng, thay thế, rủi ro hoặc license |
| Usage evidence | Static, dynamic, config, runtime và owner |
| Removal method | Package manager command và manifest change |
| Lockfile | File và version được cập nhật |
| Artifact/SBOM | Before/after reference hoặc digest |
| Tests | Build, unit, integration, platform và runtime checks |
| Supply chain | Registry, checksum, signature/provenance |
| Owner/approval | Người xác nhận và reviewer |
| Outcome | Removed, retained, replaced hoặc deferred |
| Follow-up | Scan, monitoring và review date |

Inventory giúp tránh việc một dependency bị thêm lại mà không có lý do hoặc một package bị xóa nhầm khỏi môi trường cần thiết.

## Quy trình khám phá và đánh giá dependency dư thừa

### 1. Lập inventory

Thu thập manifest, lockfile, dependency tree, SBOM, container layer, build plugin, vendored source và package được cài trong runtime. Xác định owner và scope.

### 2. Phân loại và xác định đường phụ thuộc

Phân biệt direct/transitive, runtime/build/test/dev/optional. Xác định parent package và registry/source.

### 3. Thu thập bằng chứng sử dụng

Tìm import, dynamic load, plugin, reflection, annotation, generated code, configuration, runtime telemetry và platform-specific use.

### 4. Đánh giá rủi ro và tác động

Xem vulnerability, maintainer, license, lifecycle script, build permission, compatibility, feature dependency và artifact scope.

### 5. Chọn phương án

Remove, replace, upgrade, isolate, disable optional feature hoặc giữ lại với lý do. Ghi owner và approval.

### 6. Thực hiện bằng package manager

Sửa manifest và lockfile qua công cụ đúng ecosystem. Không xóa thủ công package khỏi lockfile hoặc thư mục cài đặt.

### 7. Build và xác minh

Dùng environment sạch, chạy test, kiểm tra platform/runtime, SBOM và artifact cuối. Xác minh package không còn ở scope cần loại bỏ.

### 8. Ghi nhận và duy trì

Lưu evidence, owner, PR, kết quả và lý do. Theo dõi package được thêm lại, vulnerability mới và thay đổi dependency graph.

## Kiểm thử và xác minh sau khi loại bỏ

Kiểm thử cần xác nhận chức năng không bị hỏng và attack surface thực sự giảm:

- Manifest không còn direct dependency đã loại bỏ.
- Lockfile được package manager resolve và validate.
- Không còn parent path ngoài dự kiến kéo package vào.
- Dynamic import, plugin discovery và service loader vẫn hoạt động đúng.
- Build sạch thành công trên platform được hỗ trợ.
- Unit, integration, contract và end-to-end test phù hợp đều pass.
- Startup, background job, migration và admin CLI hoạt động.
- Production artifact không chứa package cần loại bỏ.
- SBOM mới phản ánh đúng dependency graph.
- Container layer không giữ package hoặc binary cũ ngoài ý muốn.
- License/notice và third-party inventory được cập nhật.
- CI không chạy lifecycle script hoặc plugin đã bị loại bỏ.
- Runtime telemetry không cho thấy feature bị ảnh hưởng.
- Không phát sinh dependency thay thế không được review.
- Owner xác nhận scope và kết quả.

Nếu test không bao phủ một feature hiếm, ghi rõ limitation và giữ rollback plan. Không đánh dấu dependency unused chỉ vì build và unit test pass.

## Duy trì dependency hygiene theo vòng đời

Rà soát dependency khi:

- Thêm framework, SDK, plugin, package hoặc base image.
- Thay package manager, lockfile format hoặc registry.
- Thay build pipeline, code generator hoặc compiler plugin.
- Thay feature flag, runtime module hoặc integration.
- Có advisory mới hoặc package bị compromise.
- Chuyển ứng dụng sang container/serverless hoặc platform khác.
- Thay license policy hoặc third-party approval.
- SBOM phát hiện package không có owner hoặc không còn được duy trì.

Các chỉ số hữu ích:

- Số direct và transitive dependency theo artifact.
- Tỷ lệ package có owner và source được xác minh.
- Số dependency không có usage evidence.
- Số package chỉ nằm trong runtime nhưng không cần.
- Số lifecycle script/build plugin có quyền rộng.
- Số vulnerability trong dependency dư thừa.
- Số package được loại bỏ và số được thêm lại.
- Thời gian từ phát hiện package không cần đến quyết định.
- Tỷ lệ artifact production có SBOM mới.

Không đặt mục tiêu chỉ là giảm số lượng package. Mục tiêu là giữ dependency cần thiết, có nguồn gốc và owner rõ ràng, được giới hạn đúng môi trường và được cập nhật theo policy.

## Những nhầm lẫn thường gặp

- **Không tìm thấy import nghĩa là unused.** Package có thể được nạp bằng reflection, plugin, annotation hoặc cấu hình.
- **Dependency không chạy trong runtime thì không có rủi ro.** Build plugin và lifecycle script có thể chạy trong CI với quyền cao.
- **Xóa khỏi lockfile là đủ.** Manifest hoặc parent dependency có thể kéo package trở lại.
- **Xóa thư mục node_modules/venv là loại bỏ dependency.** Package manager sẽ cài lại nếu manifest/lockfile vẫn khai báo.
- **Package transitive có thể xóa riêng bằng tay.** Cần xử lý parent dependency và để package manager tính graph.
- **Dev dependency không thể vào production.** Build hoặc packaging có thể copy nhầm package vào artifact.
- **Ít dependency hơn luôn an toàn hơn.** Package thay thế có thể kém tin cậy hoặc có quyền rộng hơn.
- **Build pass chứng minh package không được dùng.** Cần kiểm tra dynamic loading, runtime và feature ít chạy.
- **SBOM không có package nghĩa là không có mã của package.** Có thể có vendored code, static bundle hoặc binary copy ngoài package manager.
- **Dependency removal không cần review.** Thay đổi có thể ảnh hưởng plugin, license, platform và runtime behavior.
- **Không có CVE nghĩa là package an toàn.** Supply chain compromise và behavior không mong muốn không nhất thiết có CVE.

## Tự kiểm tra

1. Phân biệt direct dependency, transitive dependency, runtime và build dependency.
2. Vì sao package không có import trực tiếp vẫn có thể được sử dụng?
3. Những nguồn evidence nào giúp xác định dependency thực sự unused?
4. Vì sao không nên sửa lockfile hoặc xóa package transitive bằng tay?
5. Build plugin và lifecycle script tạo rủi ro gì trong CI?
6. Cần kiểm tra những gì trước khi thay thế một package?
7. Làm thế nào chứng minh package đã biến mất khỏi production artifact?
8. SBOM và dependency tree hỗ trợ xác minh removal ra sao?
9. Những test nào cần chạy sau khi loại bỏ dependency?
10. Khi nào cần đánh giá lại dependency inventory?

## Kết luận

Dependency dư thừa làm tăng số thành phần cần bảo trì, kiểm tra lỗ hổng và bảo vệ trong runtime lẫn supply chain. Loại bỏ an toàn cần kết hợp manifest, lockfile, dependency graph, source, dynamic loading, configuration, runtime evidence và xác nhận của owner. Thực hiện thay đổi bằng package manager, kiểm tra artifact/SBOM, build và test trong environment sạch, đồng thời phân biệt package runtime với build/test dependency. Khi inventory, provenance và review được duy trì, tổ chức có thể giảm attack surface mà không vô tình phá vỡ feature hoặc quy trình phát hành còn cần thiết.
