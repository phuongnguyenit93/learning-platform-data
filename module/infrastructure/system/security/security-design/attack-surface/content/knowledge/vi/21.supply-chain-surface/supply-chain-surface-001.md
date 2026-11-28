# Direct dependency: kiểm soát thư viện và gói phụ thuộc trực tiếp

Direct dependency là thư viện, package, module, plugin hoặc thành phần phần mềm mà một dự án khai báo trực tiếp để sử dụng. Ví dụ, ứng dụng web khai báo framework, thư viện xác thực, SDK cloud hoặc client database trong manifest của dự án. Package manager giải quyết các khai báo này, tải package từ registry hoặc nguồn được cấu hình, rồi cài chúng vào môi trường build hoặc runtime.

Direct dependency là một điểm kiểm soát quan trọng của **supply chain attack surface**. Một package bị chiếm tài khoản maintainer, phát hành phiên bản độc hại, bị thay nội dung trên registry hoặc bị thay thế bằng package giả mạo có thể đưa mã tùy ý vào quá trình cài đặt, build hoặc chạy ứng dụng. Package trực tiếp còn kéo theo các dependency bắc cầu (transitive dependencies), vì vậy một khai báo nhỏ có thể mở ra cả cây phụ thuộc và nhiều nguồn rủi ro.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê dependency trực tiếp theo mục đích, phiên bản, nguồn tải, owner, quyền thực thi, môi trường sử dụng và cây dependency liên quan. Mục tiêu là xác định dự án tin cậy package nào, package được phân giải từ đâu, nội dung có được khóa và xác minh không, thay đổi phiên bản được review ra sao, và cách phản ứng khi một package hoặc maintainer bị compromise.

## 1. Direct dependency là gì?

Một dự án thường khai báo dependency trong manifest hoặc file cấu hình của package manager. Dependency trực tiếp là thành phần được dự án yêu cầu rõ ràng. Ví dụ:

- Ứng dụng Node.js khai báo thư viện trong package.json.
- Dự án Python khai báo package trong pyproject.toml hoặc requirements.in/requirements.txt.
- Dự án Go khai báo module trong go.mod.
- Dự án Rust khai báo crate trong Cargo.toml.
- Dự án Java khai báo thư viện trong pom.xml hoặc build.gradle.
- Dự án .NET khai báo package trong project file hoặc Directory.Packages.props.
- Dự án PHP khai báo package trong composer.json.

Một dependency có thể phục vụ:

- **Runtime:** thư viện được nạp khi ứng dụng chạy, ví dụ web framework hoặc database client.
- **Development:** công cụ chỉ dùng trong quá trình phát triển, ví dụ formatter, linter hoặc test framework.
- **Build:** compiler plugin, bundler, code generator hoặc công cụ đóng gói.
- **Test:** test runner, mocking library hoặc integration test driver.
- **Optional/feature-specific:** package chỉ được dùng khi bật một tính năng hoặc nền tảng nhất định.
- **Platform/tooling:** plugin của CI, action, build extension hoặc toolchain được gọi trong pipeline.

Không nên đánh giá dependency chỉ theo tên package. Cần hiểu package được nạp ở giai đoạn nào, chạy dưới identity nào, có thể đọc secret hoặc truy cập mạng không, và có xuất hiện trong artifact production hay không.

### 1.1. Direct và transitive dependency

Giả sử ứng dụng khai báo thư viện A và thư viện B. A lại phụ thuộc vào C và D; B phụ thuộc vào D và E. A và B là direct dependencies của ứng dụng, còn C, D và E là transitive dependencies.

~~~mermaid
flowchart TD
    App["Ứng dụng"] --> A["Direct dependency A"]
    App --> B["Direct dependency B"]
    A --> C["Transitive dependency C"]
    A --> D["Transitive dependency D"]
    B --> D
    B --> E["Transitive dependency E"]
~~~

Direct dependency là điểm mà nhóm phát triển chủ động lựa chọn, cấu hình và review. Tuy nhiên, nó có thể kéo theo hàng chục hoặc hàng trăm package khác. Rủi ro của dependency tree không thể được đánh giá chỉ bằng số lượng package được khai báo trực tiếp.

Một package có thể vừa là direct dependency của một dự án, vừa là transitive dependency của dự án khác. Vai trò phụ thuộc vào từng ứng dụng và manifest của ứng dụng đó.

### 1.2. Manifest, lockfile và package artifact

Ba thành phần này có vai trò khác nhau:

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Manifest | Khai báo package và constraint phiên bản mong muốn | Ai chọn package, mục đích là gì, constraint có quá rộng không? |
| Lockfile | Ghi lại phiên bản và thông tin phân giải cụ thể | Build có cài đúng dependency đã review không? |
| Package artifact | Nội dung thực tế được tải và cài | Artifact đến từ nguồn nào, có toàn vẹn và đúng danh tính không? |

Manifest có thể cho phép một khoảng phiên bản, trong khi lockfile ghi phiên bản cụ thể cùng checksum hoặc metadata của nguồn tải. Lockfile giúp build tái lập việc phân giải dependency, nhưng không chứng minh package an toàn hoặc maintainer đáng tin.

## 2. Dependency nằm ở đâu trong attack surface?

Một luồng dependency thường bắt đầu từ thay đổi source code và kết thúc ở ứng dụng hoặc artifact được phát hành:

~~~mermaid
flowchart LR
    Dev["Developer / change request"] --> Manifest["Manifest and lockfile"]
    Manifest --> Resolver["Package manager / resolver"]
    Resolver --> Registry["Public or private registry"]
    Registry --> Package["Package artifact"]
    Package --> Install["Install and lifecycle scripts"]
    Install --> Build["Build / test / package"]
    Build --> Artifact["Application artifact"]
    Artifact --> Runtime["Production runtime"]
    Registry --> Metadata["Advisory / provenance / signature"]
    Metadata --> Review["Dependency review and policy"]
    Review --> Resolver
~~~

Các trust boundary cần nhận diện:

- Developer và reviewer với manifest/lockfile.
- Repository của ứng dụng với package registry.
- Registry nội bộ với registry công khai.
- Package maintainer với tài khoản publishing.
- Package artifact với package manager/resolver.
- Install script với runner/host đang cài package.
- Build dependency với production runtime.
- Dependency update bot với quyền tạo pull request hoặc merge.
- Package mirror/cache với upstream source.
- Dependency tree với secret, network và identity của build job.

Dependency có thể chạy code trong lúc cài, build, test hoặc runtime. Một package không cần được import trực tiếp trong mã ứng dụng vẫn có thể thực thi install script, build plugin hoặc code generator. Do đó, cần đánh giá cả đường thực thi và quyền của tiến trình cài đặt.

## 3. Inventory cho direct dependency

Inventory cần liên kết package với dự án, mục đích, nguồn, phiên bản và owner.

| Trường | Nội dung cần ghi |
|---|---|
| Project/repository | Dự án và repository sử dụng dependency |
| Package name | Tên package theo namespace của ecosystem |
| Package ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo, RubyGems, Composer hoặc nguồn khác |
| Direct declaration | File manifest và vị trí khai báo |
| Purpose | Runtime, build, test, development, optional hoặc plugin |
| Owner | Team chịu trách nhiệm về lựa chọn và cập nhật package |
| Current version | Phiên bản thực tế được lock |
| Version constraint | Constraint được khai báo trong manifest |
| Registry/source | Registry, repository URL hoặc source control reference |
| Integrity | Checksum, lockfile integrity, signature hoặc attestation nếu có |
| Dependency tree | Transitive dependencies và phiên bản phân giải |
| Execution | Install scripts, build hooks, plugins, native code hoặc runtime loading |
| Permissions | Secret, filesystem, network và identity có thể tiếp cận trong build/runtime |
| Reachability | Module, feature hoặc code path sử dụng package |
| Exposure | Production, build-only, test-only hoặc môi trường hạn chế |
| Health | Maintainer, release cadence, support status và security advisory |
| Update policy | Review, pinning, automated update và exception |
| Evidence | Lockfile, registry metadata, scan result, provenance và ngày xác minh |

Không cần đưa toàn bộ package metadata vào một bảng thủ công nếu tổ chức đã có SBOM hoặc dependency inventory tự động. Tuy nhiên, mỗi dependency trực tiếp cần có owner và mục đích để việc review, nâng cấp hoặc loại bỏ có người chịu trách nhiệm.

### 3.1. Nguồn phát hiện

- Manifest của package manager.
- Lockfile được commit cùng source.
- Build file, plugin configuration và toolchain definition.
- CI workflow, reusable workflow, action và build container.
- SBOM từ artifact hoặc source scan.
- Dependency graph của source control platform.
- Package registry, proxy và mirror configuration.
- SCA/advisory database và malware alert.
- Pull request cập nhật dependency.
- Runtime inventory hoặc application composition data nếu có.

Chỉ quét manifest là chưa đủ. Có thể còn dependency được tải bằng URL, Git reference, script bootstrap, binary download, submodule hoặc plugin nằm trong pipeline. Cần đối chiếu khai báo với dependency thực tế được cài và artifact được tạo.

## 4. Vì sao direct dependency có thể trở thành đường tấn công?

Một dependency trực tiếp có thể được tin cậy quá mức vì được khai báo rõ ràng trong dự án. Tuy nhiên, package được phát triển và phát hành bên ngoài ranh giới kiểm soát của ứng dụng.

### 4.1. Maintainer hoặc publishing account bị chiếm

Attacker có thể chiếm tài khoản maintainer, token publish, email recovery hoặc máy phát hành package. Sau đó họ phát hành phiên bản mới có mã độc, thay đổi dependency hoặc thêm install script. Nếu dự án tự động nhận phiên bản mới trong constraint rộng, phiên bản độc hại có thể được cài mà không có review đầy đủ.

Các tín hiệu cần theo dõi:

- Package có release mới ngoài lịch sử bình thường.
- Maintainer hoặc owner thay đổi đột ngột.
- Publishing token hoặc workflow release thay đổi.
- Package thêm install script, binary hoặc dependency mới.
- Repository, domain hoặc release artifact thay đổi bất thường.
- Phiên bản mới có quyền hoặc hành vi network khác trước.

Không phải release bất thường nào cũng độc hại. Cần so sánh source, metadata, provenance, changelog và hành vi package trước khi kết luận.

### 4.2. Typosquatting và package giả mạo

Typosquatting lợi dụng lỗi gõ tên package hoặc tên gần giống package phổ biến. Attacker có thể đăng ký một tên package tương tự, đặt mô tả giống package thật hoặc quảng bá package giả qua hướng dẫn và issue.

Ví dụ minh họa:

| Package dự định | Tên giả mạo có thể gặp |
|---|---|
| request-client | requset-client |
| image-tools | image-tool hoặc image-tools-plus |
| company-auth | company-auth-helper trên namespace không thuộc công ty |

Các tên trên chỉ là ví dụ minh họa, không phải khuyến nghị cài package. Cần xác minh tên chính xác, namespace, owner, repository và registry trước khi thêm dependency.

### 4.3. Dependency confusion

Dependency confusion xảy ra khi package manager hoặc cấu hình registry phân giải một tên package nội bộ sang package cùng tên ở registry công khai hoặc nguồn không được dự kiến. Attacker có thể đăng ký tên package nội bộ chưa được bảo vệ trên public registry, sau đó phát hành phiên bản có version cao hơn hoặc lợi dụng quy tắc ưu tiên nguồn.

Biện pháp:

- Dùng namespace/scope riêng cho package nội bộ.
- Cấu hình registry theo scope thay vì để mọi package dùng cùng một nguồn mơ hồ.
- Không để package nội bộ có tên dễ bị chiếm trên public registry nếu có thể bảo vệ namespace.
- Ưu tiên registry nội bộ/proxy có quy tắc nguồn rõ ràng.
- Kiểm tra resolver source trong lockfile và log.
- Không dựa vào version number cao hơn như bằng chứng package đáng tin.
- Kiểm soát quyền publish namespace nội bộ.

Registry priority và namespace behavior khác nhau giữa package manager. Cần xác minh cấu hình thực tế của npm, pip, Maven, NuGet, Cargo hoặc hệ thống proxy đang dùng.

### 4.4. Malicious install/build script

Package có thể khai báo script chạy khi cài hoặc build. Script có thể thực thi lệnh hệ thống, tải binary, đọc environment, truy cập filesystem hoặc gửi dữ liệu qua network. Điều này đặc biệt nguy hiểm nếu package được cài trên runner có production secret hoặc quyền cloud.

Rà soát:

- Lifecycle/install hooks như preinstall, install, postinstall hoặc build script.
- Build plugin và compiler extension.
- Native module và binary tải theo platform.
- Script tải thêm file hoặc chạy shell command.
- Code tạo process, đọc environment hoặc mở kết nối mạng.

Không phải mọi install script đều độc hại; một số package cần compile native binding hoặc tải toolchain. Tuy nhiên, script cần có mục đích rõ ràng và chạy trong môi trường với quyền tối thiểu.

### 4.5. Package bị bỏ rơi hoặc chuyển quyền sở hữu

Một package ít được duy trì có thể chứa vulnerability chưa được sửa, phụ thuộc vào maintainer đơn lẻ hoặc bị chuyển quyền sở hữu. Domain, repository hoặc publishing token bị bỏ quên cũng có thể trở thành điểm takeover.

Đánh giá:

- Có owner/maintainer đang hoạt động không?
- Có quy trình phát hành và review source không?
- Repository có archived hoặc không còn hỗ trợ không?
- Có thay đổi maintainer, ownership hoặc domain không?
- Package có thay thế được bằng thư viện được hỗ trợ không?
- Có thể pin và kiểm soát fork nội bộ trong thời gian chuyển đổi không?

Số lượt tải hoặc số sao không chứng minh package an toàn. Một package phổ biến vẫn có thể bị compromise.

## 5. Phiên bản, version range và lockfile

Version constraint xác định package manager được phép chọn phiên bản nào. Constraint quá rộng có thể khiến build nhận phiên bản mới ngoài thời điểm review.

### 5.1. Pin phiên bản

Các cách khai báo thường gặp:

- Exact version: chỉ định một phiên bản cụ thể.
- Range: cho phép một khoảng phiên bản theo quy tắc ecosystem.
- Floating/latest: lấy phiên bản mới nhất hoặc nhánh thay đổi theo thời gian.
- Git branch/tag: lấy source từ repository thay vì registry.
- URL/archive: tải trực tiếp từ endpoint.

Pin exact version giúp giảm thay đổi bất ngờ, nhưng không đủ để bảo đảm tính toàn vẹn. Cùng một version có thể bị registry/source thay đổi nếu hệ thống không đảm bảo immutable publication; package đã pin vẫn có thể chứa vulnerability hoặc mã độc.

### 5.2. Lockfile

Lockfile ghi kết quả phân giải cụ thể và thường chứa checksum/integrity metadata, source URL hoặc dependency graph. Commit lockfile giúp developer, CI và release pipeline cài cùng một cây dependency.

Nguyên tắc:

- Commit lockfile của ứng dụng nếu ecosystem và workflow hỗ trợ.
- Dùng lệnh cài đặt tái lập theo lockfile trong CI.
- Không tự động regenerate lockfile ngoài thay đổi dependency có review.
- Review diff lockfile để nhận diện package mới, version đổi, registry đổi và transitive dependency.
- Xác minh checksum/integrity nếu package manager hỗ trợ.
- Bảo vệ lockfile khỏi thay đổi không được review.
- Đồng bộ manifest và lockfile; build nên thất bại khi hai file không nhất quán theo quy tắc tool.

Lockfile ghi lại kết quả phân giải, không phải chứng nhận an toàn. Nó cũng có thể chứa package độc hại nếu thay đổi được đưa vào và review không phát hiện.

### 5.3. Reproducible install

CI nên dùng chế độ cài đặt theo lockfile thay vì tự chọn phiên bản mới. Ví dụ:

~~~bash
# Node.js: cài đúng cây dependency đã khóa trong package-lock.json
npm ci

# Python: dùng file requirements đã pin phiên bản và hash
python -m pip install --require-hashes -r requirements.txt

# Go: xác minh module checksum theo cơ chế của Go toolchain
go mod verify
~~~

Các lệnh trên là ví dụ theo ecosystem. Cần xác minh phiên bản package manager, lockfile và cấu hình registry. Với pip ở chế độ require-hashes, mọi dependency cần được pin và cung cấp hash phù hợp, bao gồm dependency bắc cầu. Với Go, go.sum và checksum database hỗ trợ xác minh nội dung module theo cơ chế của Go; không thay thế việc kiểm tra nguồn và trust policy.

### 5.4. Hash và checksum

Checksum giúp phát hiện package artifact khác với nội dung đã ghi nhận. Cần hiểu hash được lấy từ đâu và ai kiểm soát nguồn tham chiếu. Nếu attacker có thể thay cả package lẫn checksum trong cùng một kênh không được bảo vệ, kiểm tra hash không giúp xác định package có đáng tin hay không.

Kết hợp:

- Lockfile integrity/checksum.
- Registry TLS và xác thực nguồn.
- Signature hoặc provenance khi ecosystem hỗ trợ.
- Registry immutability và audit.
- Review thay đổi manifest/lockfile.
- Reproducible build hoặc independent verification khi phù hợp.

## 6. Registry, namespace và nguồn tải

Package manager có thể truy cập public registry, private registry, proxy/mirror, Git repository, local path hoặc archive URL. Mỗi nguồn tạo ra một trust boundary.

### 6.1. Public và private registry

Public registry thuận tiện và có hệ sinh thái lớn, nhưng package được phát hành bởi nhiều maintainer độc lập. Private registry cho phép tổ chức kiểm soát namespace, access và retention, nhưng vẫn cần bảo vệ publishing credential, proxy cache và quy trình đồng bộ upstream.

Biện pháp:

- Cấu hình registry được phép theo ecosystem và project.
- Dùng namespace riêng cho package nội bộ.
- Bảo vệ quyền publish và delete package.
- Bật MFA/strong authentication cho maintainer nếu nền tảng hỗ trợ.
- Tách quyền read, publish, admin và owner.
- Bật audit log cho package creation, release và ownership change.
- Dùng proxy/mirror có cache integrity và upstream policy rõ ràng.
- Không lưu registry token trong repository hoặc log.
- Kiểm soát ai có thể thay đổi registry URL trong project/runner.

### 6.2. Git và URL dependency

Dependency khai báo bằng Git URL, branch, tag hoặc archive URL có thể thay đổi theo thời gian hoặc bị thay thế nếu source bị chiếm quyền.

Ưu tiên:

- Pin commit SHA đầy đủ thay vì branch mutable.
- Xác minh repository owner và source URL.
- Review tag/release và commit history.
- Lưu checksum của archive khi phù hợp.
- Không tải script từ URL rồi thực thi trực tiếp trong pipeline.
- Kiểm soát redirect và TLS.
- Ghi source reference vào inventory/SBOM.

Tag Git có thể bị di chuyển nếu repository policy cho phép. Pin commit SHA giúp cố định source revision, nhưng vẫn cần xác minh commit đến từ repository/maintainer được tin cậy.

### 6.3. Package mirror và proxy

Mirror/proxy có thể cải thiện availability, cache và kiểm soát nguồn. Nhưng nếu mirror bị xâm phạm, cache sai hoặc cấu hình fallback không rõ, package manager có thể tải nội dung không được dự kiến.

Kiểm tra:

- Upstream source và registry allowlist.
- Cache key, immutability và retention.
- Quyền publish/overwrite/delete cache.
- TLS và authentication giữa client, proxy và upstream.
- Cách xử lý khi package không có trong mirror.
- Audit package fetch và cache mutation.
- Có fallback sang public registry ngoài policy không?

## 7. Quyền của package trong build và runtime

Package code thường chạy với quyền của tiến trình cài đặt, build hoặc ứng dụng. Cần đánh giá quyền theo giai đoạn:

| Giai đoạn | Ví dụ quyền có thể tiếp cận | Rủi ro |
|---|---|---|
| Install | Filesystem, environment, network, package token | Exfiltrate secret, tải payload, thay file |
| Build | Source, build artifact, signing context, cloud token | Chèn mã vào artifact hoặc lấy credential |
| Test | Test database, mock credential, service endpoint | Truy cập dữ liệu test hoặc network ngoài dự kiến |
| Runtime | Process memory, application identity, dữ liệu người dùng | Đọc dữ liệu, gọi API, thực thi hành vi độc hại |
| Release/signing | Signing key, registry publish token | Phát hành package/image bị sửa hoặc ký artifact giả |

Không nên chạy dependency installation trên runner có quyền production nếu không cần. Tách build/test khỏi deploy/signing, dùng token ngắn hạn và chỉ cấp quyền sau khi source/artifact đạt policy.

### 7.1. Giảm quyền cài đặt

- Dùng runner ephemeral hoặc môi trường build cô lập.
- Không cấp secret production cho install/test job.
- Hạn chế network egress đến registry và endpoint cần thiết.
- Chạy package script với user không đặc quyền.
- Không mount Docker socket hoặc host credential không cần thiết.
- Giới hạn filesystem và tài nguyên.
- Cân nhắc tắt lifecycle script trong giai đoạn fetch/install nếu package manager hỗ trợ và ứng dụng có thể hoạt động đúng.
- Review các script cần chạy riêng và chỉ thực thi trong sandbox phù hợp.

Tắt toàn bộ install script có thể làm hỏng package cần native build hoặc setup hợp lệ. Nếu dùng chế độ bỏ script, cần xác định package nào cần hook, kiểm tra source và chạy phần cần thiết trong môi trường hạn chế.

### 7.2. Runtime dependency

Runtime dependency có thể truy cập dữ liệu và quyền của ứng dụng. Cần:

- Chỉ giữ package thực sự cần trong production artifact.
- Loại bỏ dev/test dependency khỏi production image nếu build system hỗ trợ.
- Cập nhật package có vulnerability theo mức độ ảnh hưởng và reachability.
- Dùng application identity với quyền tối thiểu.
- Giới hạn network egress của workload.
- Theo dõi thay đổi package và hành vi runtime.
- Có khả năng rollback hoặc rebuild artifact từ dependency tree đã xác minh.

Một package chỉ được dùng trong test vẫn có thể gây rủi ro nếu test runner có secret hoặc quyền nội bộ. Mức độ phơi nhiễm phụ thuộc môi trường thực thi, không chỉ nhãn devDependency.

## 8. Đánh giá package trước khi thêm

Trước khi thêm direct dependency mới, cần xác định package có giải quyết nhu cầu thực sự và có thể được vận hành an toàn không.

### 8.1. Danh tính và nguồn gốc

- Tên và namespace có đúng không?
- Package được phát hành từ registry nào?
- Repository chính thức có được liên kết và kiểm soát không?
- Maintainer/owner có lịch sử rõ ràng không?
- Có package trùng tên hoặc namespace tương tự không?
- Version đang chọn có được publish từ nguồn dự kiến không?
- Có signature/provenance/attestation để xác minh không?

### 8.2. Hoạt động và sức khỏe dự án

- Release cadence và lịch sử thay đổi.
- Số maintainer thực sự hoạt động và quy trình review.
- Issue/security advisory và thời gian xử lý.
- Trạng thái support, archived hoặc end-of-life.
- Quyền sử dụng/license và điều khoản phân phối.
- Thay đổi owner, repository URL, domain hoặc publishing workflow.
- Có maintainer bus factor quá thấp không?

Các chỉ số như download count, stars và popularity chỉ là tín hiệu tham khảo. Chúng có thể bị thao túng và không thay thế review source, release và quyền.

### 8.3. Code và hành vi

- Package có install/postinstall/build script không?
- Có tải binary hoặc code từ endpoint khác không?
- Có native extension, executable hoặc dynamic loader không?
- Có đọc environment, filesystem, SSH/config hoặc credential path không?
- Có network call không cần cho chức năng?
- Có obfuscation, payload mã hóa hoặc code bất thường không?
- Có thay đổi đáng kể so với version trước không?

Không phải lúc nào cũng cần audit toàn bộ source của dependency lớn. Ưu tiên package mới, package có quyền cao, package chạy lúc install/build, package xử lý dữ liệu nhạy cảm và package có dấu hiệu bất thường.

### 8.4. Khả năng thay thế

- Có thư viện chuẩn hoặc package đã được tổ chức phê duyệt đáp ứng nhu cầu không?
- Có thể giảm tính năng hoặc tự triển khai phần nhỏ an toàn hơn không?
- Package có kéo theo nhiều dependency không cần thiết không?
- Có thể cô lập chức năng vào service riêng với quyền hẹp không?
- Chi phí nâng cấp và duy trì trong tương lai là bao nhiêu?

Thêm dependency là thêm một quan hệ tin cậy cần duy trì. Quyết định nên cân nhắc lợi ích chức năng, độ phức tạp, rủi ro và khả năng thay thế.

## 9. Vulnerability, exploitability và reachability

Một package có CVE không tự động có nghĩa ứng dụng đang bị khai thác. Cần xác định phiên bản bị ảnh hưởng, điều kiện khai thác, code path sử dụng và khả năng truy cập từ attacker.

Đánh giá:

1. Package và version có nằm trong advisory range không?
2. Dependency có thực sự được cài vào artifact/runtime không?
3. Module hoặc function dễ tổn thương có được gọi không?
4. Attacker có thể kiểm soát input đi đến code đó không?
5. Có điều kiện cấu hình hoặc feature flag cần thiết không?
6. Có mitigation hoặc bản vá từ maintainer không?
7. Package có được dùng trong môi trường có quyền/dữ liệu nhạy cảm không?

### 9.1. Direct dependency và reachability

Vì direct dependency thường được nhóm phát triển chủ động dùng, việc xác định caller và tính năng phụ thuộc có thể dễ hơn transitive dependency. Tuy nhiên, package có thể được load tự động bởi framework, plugin hoặc reflection nên tìm kiếm tên function trong source không phải lúc nào cũng đủ.

### 9.2. Ưu tiên remediation

Có thể ưu tiên theo:

- Mức độ nghiêm trọng của vulnerability và exploit đã biết.
- Package có bị expose tới input không tin cậy không?
- Package chạy lúc install/build với quyền gì?
- Package có quyền đọc secret hoặc ký/publish artifact không?
- Có exploit công khai hoặc dấu hiệu compromise release không?
- Có bản vá ổn định và tương thích không?
- Có workaround tạm thời giảm exposure không?

Không chỉ dựa vào CVSS hoặc số lượng advisory. Một vulnerability có điểm thấp hơn nhưng nằm trong package xử lý dữ liệu public hoặc có thể đọc secret trên runner có thể cần xử lý sớm hơn.

## 10. Dependency update và change review

Dependency cần được cập nhật để nhận security fix và tương thích với nền tảng. Nhưng update cũng là thay đổi nguồn code được tin cậy, vì vậy cần quy trình review.

### 10.1. Pull request cập nhật

Một dependency update PR nên cho reviewer thấy:

- Package và version cũ/mới.
- Manifest và lockfile diff.
- Direct/transitive dependency thay đổi.
- Changelog/release note và breaking change.
- Security advisory được xử lý.
- Source/registry và provenance.
- Install/build script thay đổi.
- Test, scan và compatibility result.

Không auto-merge mọi update chỉ vì bot tạo PR hoặc test pass. Với package có quyền cao, install script mới, major version hoặc thay registry/source, cần review kỹ hơn.

### 10.2. Chính sách update

- Security patch: ưu tiên xử lý theo SLA dựa trên exposure.
- Minor/patch update: tự động tạo PR và chạy test/scan.
- Major update: yêu cầu review compatibility và migration.
- Package mới: yêu cầu owner, purpose, source và approval phù hợp.
- Package bị compromise: ngừng update/fetch, quarantine version và chuyển sang incident response.
- Package end-of-life: lập kế hoạch thay thế hoặc fork có owner.

### 10.3. Rollback

Rollback cần quay về artifact/version đã xác minh, không chỉ hạ version trong manifest. Package cũ có thể chứa vulnerability hoặc credential compromise đã biết. Trước khi rollback:

- Xác định nguyên nhân release mới lỗi.
- Xác minh package version cũ chưa bị thu hồi/compromise.
- Kiểm tra lockfile và registry source.
- Rebuild từ source/lockfile đã review.
- Theo dõi advisory và incident notice.
- Có thời hạn để quay lại phiên bản đã vá.

## 11. Package signature, provenance và attestations

Signature và provenance giúp xác minh nguồn gốc, builder hoặc quá trình phát hành package. Chúng bổ sung cho checksum và lockfile.

- **Checksum/integrity:** kiểm tra nội dung artifact có khớp digest đã ghi nhận không.
- **Package signature:** xác minh artifact được ký bởi key/identity cụ thể.
- **Provenance:** mô tả source, builder, workflow và quá trình tạo artifact.
- **Attestation:** bằng chứng có cấu trúc gắn với subject như package digest, SBOM hoặc build result.

Khi kiểm tra:

- Xác minh signer/identity thuộc maintainer hoặc publisher được tin cậy.
- Kiểm tra source repository, commit và build workflow.
- Kiểm tra builder identity và environment.
- Đối chiếu package digest với subject của attestation.
- Kiểm tra thời điểm, transparency log hoặc certificate chain nếu cơ chế sử dụng.
- Từ chối artifact không đạt policy hoặc không có bằng chứng bắt buộc.

Signature hợp lệ không chứng minh code vô hại. Nếu tài khoản maintainer hoặc signing key bị compromise, attacker có thể ký package độc hại. Provenance cũng cần được đánh giá theo trust policy: builder nào được phép, source nào được phép và workflow nào được tin.

## 12. SBOM và dependency graph

Software Bill of Materials (SBOM) liệt kê các thành phần phần mềm trong một artifact hoặc sản phẩm, có thể gồm tên package, version, supplier, checksum, license và quan hệ dependency. SBOM giúp nối package với sản phẩm và hỗ trợ incident response khi có advisory hoặc package compromise.

SBOM có thể được tạo từ source, build hoặc artifact. Mỗi cách có độ bao phủ khác nhau:

- Source-based SBOM có thể ghi dependency khai báo nhưng bỏ sót package được tải thủ công hoặc build plugin.
- Build-based SBOM phản ánh dependency được phân giải trong build environment.
- Artifact-based SBOM mô tả thành phần có trong package/container được phát hành, nhưng có thể không thấy dependency runtime được tải động.

Kiểm soát:

- Tạo SBOM cho release artifact quan trọng.
- Gắn SBOM với immutable artifact digest.
- Dùng định dạng tiêu chuẩn như SPDX hoặc CycloneDX khi phù hợp.
- Ghi direct/transitive relationship nếu công cụ hỗ trợ.
- Lưu SBOM cùng provenance và scan result.
- Cập nhật SBOM khi artifact thay đổi.
- Dùng inventory để truy vấn sản phẩm bị ảnh hưởng bởi package advisory.

SBOM không chứng minh package an toàn hoặc đầy đủ tuyệt đối. Cần ghi nguồn tạo, tool version, thời điểm và phạm vi scan.

## 13. Package policy và registry governance

Tổ chức có thể định nghĩa policy để giảm package rủi ro trước khi dependency được đưa vào dự án.

Các policy thường gồm:

- Chỉ dùng registry được phê duyệt.
- Chặn package hoặc version đã xác định có mã độc.
- Yêu cầu lockfile và integrity metadata.
- Yêu cầu owner cho direct dependency.
- Cấm package end-of-life hoặc license không phù hợp.
- Yêu cầu signature/provenance với artifact quan trọng.
- Giới hạn package có install script hoặc native binary.
- Yêu cầu review với Git/URL dependency.
- Đặt allowlist/denylist theo namespace và ecosystem.
- Yêu cầu scan và SBOM trước release.

Policy cần có quy trình exception. Một package có thể cần ngoại lệ tạm thời vì tương thích hoặc migration; exception phải có owner, lý do, phạm vi, thời hạn và biện pháp bù trừ.

Không nên dùng denylist tĩnh như cơ chế duy nhất vì package mới và tên biến thể có thể xuất hiện liên tục. Kết hợp registry control, provenance, review, scanning và telemetry.

## 14. Các hệ sinh thái package phổ biến

Mỗi ecosystem có cách khai báo, khóa và xác minh dependency khác nhau. Cần dùng đúng cơ chế thay vì áp dụng một quy tắc duy nhất cho tất cả.

| Ecosystem | Manifest/lockfile thường gặp | Điểm cần kiểm tra |
|---|---|---|
| JavaScript/Node.js | package.json, package-lock.json, yarn.lock, pnpm-lock.yaml | Registry scope, semver, lifecycle scripts, integrity và npm token |
| Python | pyproject.toml, requirements.txt, poetry.lock, uv.lock, Pipfile.lock | Index URL, version/hash pinning, build backend, wheel/sdist và setup/build code |
| Go | go.mod, go.sum | Module path, proxy, checksum database, replace directive và private module settings |
| Rust | Cargo.toml, Cargo.lock | Crate source, registry configuration, build.rs, features và checksum |
| Java | pom.xml, build.gradle, Gradle lockfile/verification metadata | Repository order, plugin, transitive resolution, checksum/signature verification |
| .NET | .csproj, Directory.Packages.props, packages.lock.json | NuGet source mapping, package source, lock mode và package signature policy |
| PHP | composer.json, composer.lock | Packagist/private repository, plugin, script event và dist/source reference |
| Ruby | Gemfile, Gemfile.lock | Source, gem version, native extension, gemspec và install/build behavior |

Tên file và tính năng phụ thuộc version/tooling. Một dự án có thể dùng nhiều package manager hoặc nhiều lockfile. Cần kiểm tra tất cả manifest trong repository, workspace/monorepo và các package con.

### 14.1. Một số cấu hình đáng chú ý

- npm có thể dùng package-lock và lệnh npm ci để cài theo lockfile; lifecycle script vẫn cần được đánh giá.
- Python có thể dùng hash-checking mode với requirements file để kiểm tra artifact; cần pin và hash mọi dependency được giải quyết.
- Go ghi module checksum trong go.sum và có cơ chế checksum database; cần kiểm tra private module và replace directive.
- Gradle có dependency locking và dependency verification metadata; cần cấu hình để thực sự enforce.
- NuGet hỗ trợ package source mapping và package signature verification; cần kiểm tra nguồn package được chọn.
- Cargo có lockfile cho application/binary và có thể thực thi build script của crate.

Không nên giả định lockfile hoặc signature verification đã bật chỉ vì file tương ứng tồn tại. Kiểm tra lệnh CI, package manager configuration và kết quả build thực tế.

## 15. Direct dependency trong monorepo và nhiều môi trường

Monorepo có thể chứa nhiều application, library, service và package nội bộ. Một dependency được khai báo ở workspace root có thể được nhiều package sử dụng; một package khác có thể khai báo version riêng.

Kiểm soát:

- Inventory theo từng application/package, không chỉ theo repository root.
- Xác định workspace/shared dependency và owner.
- Kiểm tra lockfile theo từng package manager/workspace.
- Không để package test hoặc tool nội bộ tự động đi vào production artifact.
- Tách registry/namespace nội bộ.
- Review thay đổi dependency ảnh hưởng nhiều service.
- Theo dõi version divergence và duplicate package.
- Gắn SBOM với từng artifact/service được phát hành.

Một package có thể chỉ được dùng trong staging nhưng pipeline vẫn cài nó trên runner có quyền production. Phân loại theo môi trường thực thi và credential, không chỉ theo môi trường đích.

## 16. Phát hiện và phản ứng khi dependency bị compromise

Khi có thông báo package độc hại, maintainer bị chiếm hoặc release bị thu hồi, cần xác định package đã xuất hiện ở đâu và có thể đã chạy với quyền nào.

Quy trình:

1. Xác định package name, ecosystem, version, registry/source và khoảng thời gian bị ảnh hưởng.
2. Tìm trong manifest, lockfile, SBOM, build log, artifact và registry.
3. Xác định job/runner đã cài hoặc thực thi package.
4. Kiểm tra secret, token, filesystem và network mà job có thể truy cập.
5. Cô lập runner hoặc pipeline có dấu hiệu compromise.
6. Thu hồi/rotate credential mà package có thể đọc.
7. Quarantine package version và ngăn resolver tiếp tục tải.
8. Xác minh artifact được build trong thời gian ảnh hưởng; rebuild từ dependency tree sạch.
9. Kiểm tra runtime/production nếu package đã được phát hành hoặc triển khai.
10. Cập nhật lockfile, registry policy, SBOM và advisory tracking.
11. Ghi nhận incident, evidence, owner và quyết định khôi phục.

Chỉ gỡ package khỏi manifest không đủ nếu package đã chạy và có thể đã exfiltrate credential. Cần điều tra quyền của runner/workload và thu hồi credential có khả năng bị lộ.

### 16.1. Tìm kiếm phạm vi ảnh hưởng

Tìm theo:

- Package name, namespace và ecosystem.
- Version bị ảnh hưởng hoặc version range.
- Registry URL và package digest.
- Manifest/lockfile trong repository.
- SBOM của artifact đã phát hành.
- CI job run, runner ID và build timestamp.
- Package cache, proxy/mirror và artifact store.
- Runtime image, container layer và deployment release.

Lockfile và SBOM giúp tìm nhanh, nhưng có thể thiếu package được tải động hoặc cài thủ công. Kết hợp build telemetry và runtime inventory khi điều tra.

## 17. Ví dụ: thêm direct dependency vào ứng dụng

Một ứng dụng cần xử lý ảnh và nhóm phát triển muốn thêm package image-helper từ public registry. Package có tên gần giống một thư viện phổ biến, có nhiều lượt tải và hướng dẫn cài đặt yêu cầu chạy script sau khi cài. Pull request chỉ thay đổi manifest, không có owner, không giải thích nguồn hoặc lý do chọn package.

Review phát hiện:

- Namespace và repository không khớp với dự án mà nhóm dự định sử dụng.
- Package vừa được chuyển maintainer và có release mới ngoài lịch sử.
- Install script tải thêm binary từ một domain chưa được phê duyệt.
- Constraint cho phép tự động nhận version mới.
- CI runner cài package có quyền đọc một số secret không cần cho test.

Quy trình xử lý:

1. Tạm dừng merge và xác minh tên package, namespace, registry và maintainer.
2. So sánh package với thư viện chính thức hoặc lựa chọn đã được phê duyệt.
3. Xác định có thực sự cần dependency mới hay có thể dùng thư viện hiện có.
4. Nếu tiếp tục, pin phiên bản phù hợp và cập nhật lockfile.
5. Review install/build script, binary source và provenance.
6. Chạy cài đặt trong runner cô lập, không có production secret và giới hạn egress.
7. Chạy test, SCA, malware scan và tạo SBOM cho artifact.
8. Ghi owner, purpose, source và update policy vào inventory.
9. Chỉ đưa package vào release sau khi policy và review đạt yêu cầu.

Ví dụ này cho thấy package popularity không đủ để quyết định tin cậy. Một direct dependency mới cần được xem như một thay đổi trong chuỗi cung ứng: nó thêm source, code thực thi, dependency tree và trách nhiệm vận hành.

## 18. Baseline bảo mật cho direct dependency

| Miền | Baseline khuyến nghị |
|---|---|
| Ownership | Mỗi direct dependency có owner và business/technical purpose |
| Source | Registry/namespace rõ ràng; nguồn Git/URL được pin và review |
| Version | Constraint có chủ đích; tránh floating/latest cho build production |
| Lockfile | Commit, review diff và cài đặt tái lập trong CI |
| Integrity | Kiểm tra checksum; xác minh signature/provenance khi policy yêu cầu |
| Install scripts | Inventory lifecycle/build hooks và chạy với quyền tối thiểu |
| Identity | Không cấp production secret cho dependency install/test job |
| Registry | Allowlist, namespace control, publish permission và audit |
| Update | PR có changelog, diff, advisory, source và test evidence |
| Vulnerability | Đánh giá version, reachability, exposure và exploitability |
| SBOM | Gắn dependency inventory với artifact digest và release |
| Runtime | Chỉ đưa dependency cần thiết vào production; giới hạn application identity |
| Incident | Có khả năng quarantine version, tìm ảnh hưởng và rotate credential |
| Lifecycle | Thay thế package end-of-life và gỡ dependency không còn dùng |

Ngoại lệ cần owner, lý do, phạm vi, thời hạn và biện pháp bù trừ. Không để dependency mới được thêm mà không xác định ai chịu trách nhiệm cập nhật và xử lý advisory.

## 19. Quy trình review direct dependency có kiểm soát

Một review thực tế có thể thực hiện theo thứ tự:

1. **Chốt phạm vi:** repository, application/package, environment, package manager và registry được phép.
2. **Lập inventory:** direct dependency, version constraint, lockfile version, owner và purpose.
3. **Xác minh danh tính:** package name, namespace, maintainer, repository, registry và source URL.
4. **Kiểm tra nguồn:** public/private registry, mirror, Git/URL dependency, redirect và fallback.
5. **Kiểm tra version/integrity:** lockfile, checksum, immutable version, signature và provenance.
6. **Kiểm tra execution:** install script, build plugin, native binary, network và filesystem access.
7. **Kiểm tra dependency tree:** transitive packages, duplicate version, package bị bỏ rơi và advisory.
8. **Đánh giá exposure:** runtime/build/test, secret, identity, network và dữ liệu có thể truy cập.
9. **Review update:** manifest/lockfile diff, changelog, maintainer change, test và scan.
10. **Kiểm tra artifact:** SBOM, digest, provenance, signature và dependency thực tế trong release.
11. **Mô hình hóa attack path:** manifest → resolver → registry → package → install/build → artifact/runtime.
12. **Khắc phục và xác minh:** pin nguồn/version, thu hẹp quyền, thay package hoặc cập nhật policy.

Chỉ cài và thử package trong môi trường được phép, cô lập và không chứa credential production. Không chạy install script đáng ngờ trên máy developer hoặc runner dùng chung để kiểm tra xem nó có độc hại không.

## 20. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Direct dependency không có owner/purpose | PR yêu cầu bổ sung thông tin |
| Package name gần giống package phổ biến | Xác minh namespace và source trước khi chấp nhận |
| Package nội bộ bị resolve từ public registry | Registry policy chặn hoặc phát hiện |
| Manifest cho phép version thay đổi không kiểm soát | Review thu hẹp constraint và dùng lockfile |
| Lockfile bị sửa ngoài PR dependency | CI phát hiện diff không được review |
| Package artifact không khớp integrity metadata | Install/build thất bại |
| Package có install script mới | Review source và quyền thực thi |
| Package tải binary từ domain ngoài allowlist | Egress policy chặn hoặc yêu cầu exception |
| Untrusted PR cài dependency | Runner không có production secret |
| Package có advisory | Có owner, đánh giá reachability và remediation |
| Maintainer/ownership thay đổi | Có alert và review lại trust |
| Package version bị quarantine | CI không tiếp tục tải từ cache/mirror ngoài policy |
| Dependency update PR | Có manifest/lockfile diff, changelog và test evidence |
| Artifact được phát hành | SBOM/digest/provenance gắn với đúng release |
| Package end-of-life | Có kế hoạch thay thế hoặc exception có thời hạn |
| Dependency bị compromise | Xác định runner/artifact bị ảnh hưởng và rotate credential liên quan |
| Package không còn được sử dụng | Được loại bỏ khỏi manifest và dependency tree |

Lưu repository, package name, ecosystem, version, registry, lockfile diff, test identity, artifact digest và thời điểm. Không lưu token registry, credential hoặc nội dung secret vào bằng chứng.

## 21. Sai lầm thường gặp

- **Chỉ review manifest:** bỏ sót lockfile, transitive dependency và package thực tế trong artifact.
- **Coi direct dependency là an toàn hơn transitive dependency:** package trực tiếp vẫn có thể bị compromise và kéo theo cả cây phụ thuộc.
- **Dùng version range quá rộng:** build có thể nhận release chưa được review.
- **Coi lockfile là chứng nhận an toàn:** lockfile chỉ ghi kết quả phân giải và integrity metadata.
- **Chỉ dựa vào download count/stars:** popularity không chứng minh danh tính, source hoặc code an toàn.
- **Không kiểm tra namespace/registry:** có thể cài package giả hoặc gặp dependency confusion.
- **Bỏ qua install script:** code có thể chạy trước khi ứng dụng được build.
- **Cài dependency trên runner có production secret:** package độc hại có thể lấy credential trong quá trình cài.
- **Dùng Git branch mutable:** nội dung dependency có thể thay đổi giữa các lần build.
- **Tin checksum từ cùng nguồn không được bảo vệ:** attacker có thể thay cả artifact và checksum.
- **Auto-merge mọi dependency update:** bỏ qua maintainer change, script mới và thay đổi nguồn.
- **Không tạo SBOM:** khó tìm artifact bị ảnh hưởng khi package có advisory.
- **Chỉ scan CVE:** bỏ sót package malware, source takeover và malicious release chưa có CVE.
- **Không phân biệt build-only với runtime:** đánh giá exposure và remediation thiếu chính xác.
- **Chỉ gỡ package khi có incident:** quên rotate credential và kiểm tra artifact đã phát hành.
- **Không có owner cho dependency:** package lỗi thời hoặc advisory không được xử lý.

## 22. Tự kiểm tra

1. Direct dependency khác transitive dependency ở điểm nào?
2. Manifest, lockfile và package artifact có vai trò khác nhau ra sao?
3. Vì sao package trực tiếp vẫn có thể mở rộng attack surface qua dependency tree?
4. Typosquatting và dependency confusion khai thác những điểm yếu nào?
5. Install script có thể tác động đến runner như thế nào?
6. Pin version và lockfile giúp giảm rủi ro gì, và không giải quyết rủi ro nào?
7. Checksum, signature và provenance chứng minh những điều gì?
8. Vì sao package popularity không đủ để xác minh trust?
9. Cần đánh giá reachability và exposure như thế nào khi package có CVE?
10. Vì sao build/test runner không nên có production secret khi cài dependency?
11. SBOM giúp tìm phạm vi ảnh hưởng của package compromise ra sao?
12. Khi dependency bị compromise, vì sao phải kiểm tra runner, artifact và credential chứ không chỉ xóa package?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê direct dependency, xác minh package identity và nguồn tải, khóa quá trình phân giải, đánh giá install/build behavior và quản lý update theo rủi ro. Direct dependency là lựa chọn tin cậy có chủ đích của dự án; cần được review, theo dõi và loại bỏ khi không còn đáp ứng yêu cầu bảo mật hoặc vận hành.
