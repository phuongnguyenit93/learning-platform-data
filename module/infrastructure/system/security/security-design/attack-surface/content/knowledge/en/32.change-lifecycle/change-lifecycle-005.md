# New dependency review: đánh giá bảo mật trước khi thêm dependency

**New dependency review** là quy trình đánh giá một package, library, SDK, plugin, module, container base image hoặc công cụ build trước khi đưa nó vào source, pipeline hoặc môi trường chạy. Review xác định dependency có thật sự cần thiết, đến từ nguồn đáng tin cậy, có thể được cập nhật và kiểm soát, có quyền phù hợp, đáp ứng yêu cầu license và không mở thêm attack path ngoài mức chấp nhận được.

Một dependency mới có thể giải quyết vấn đề nhanh, nhưng cũng đưa thêm mã bên ngoài vào trust boundary của tổ chức. Package có thể chạy trong process của ứng dụng, đọc dữ liệu mà ứng dụng đọc được, mở network connection, thực thi install script, tải binary khác hoặc tác động đến artifact phát hành. Một SDK tích hợp thanh toán có thể nhận dữ liệu giao dịch; một plugin build có thể đọc source và token CI; một thư viện parser có thể xử lý file không tin cậy. Rủi ro phụ thuộc vào vị trí chạy, dữ liệu được xử lý, quyền được cấp và độ tin cậy của maintainer/release process.

New dependency review là một phần của change lifecycle và software supply chain security. Review tốt không chỉ hỏi package có CVE hay không; nó đánh giá nhu cầu, nguồn gốc, dependency tree, maintainer, release integrity, quyền, data flow, license, khả năng thay thế và kế hoạch vòng đời. Mục tiêu là đưa ra quyết định có căn cứ: approve, approve có điều kiện, yêu cầu thay thế, giới hạn phạm vi hoặc từ chối.

## Dependency mới đi vào hệ thống qua đâu?

Dependency có thể được thêm vào nhiều nơi:

- Runtime application manifest.
- Build plugin, compiler, code generator hoặc package manager extension.
- Test framework và development tool.
- Container base image hoặc image layer.
- Helm chart, operator, sidecar hoặc agent.
- SDK, API client và integration connector.
- Browser/mobile bundle hoặc frontend package.
- Script tải binary hoặc module trong CI.
- Vendored source hoặc binary được copy vào repository.
- Model, plugin hoặc package được nạp động khi runtime.

~~~mermaid
flowchart TD
    REQ[Dependency request] --> NEED[Business and technical need]
    NEED --> ALT[Alternatives and scope]
    ALT --> SOURCE[Source and maintainer review]
    SOURCE --> GRAPH[Dependency graph and integrity]
    GRAPH --> RISK[Security / privacy / license review]
    RISK --> GATE{Decision}
    GATE -->|Approve| PIN[Pin and record]
    GATE -->|Conditional| LIMIT[Scope and compensating controls]
    GATE -->|Reject| STOP[Do not introduce]
    PIN --> BUILD[Build and test]
    LIMIT --> BUILD
    BUILD --> SBOM[SBOM and provenance]
    SBOM --> RELEASE[Release and monitor]
    RELEASE --> REVIEW[Lifecycle review]
~~~

Sơ đồ mô tả quy trình tổng quát. Với dependency rủi ro thấp, một số bước có thể được tự động hóa. Với package có quyền cao, xử lý dữ liệu nhạy cảm hoặc chạy trong CI, cần review sâu và approval phù hợp.

## Vì sao cần review trước khi thêm?

### Mở rộng mã được tin cậy

Dependency chạy trong process của ứng dụng thường thừa hưởng quyền của process. Nếu ứng dụng có thể đọc file, truy cập database hoặc gọi cloud API, package có thể có khả năng tương tự tùy sandbox và kiến trúc.

### Mở rộng dependency tree

Một package nhỏ có thể kéo thêm hàng chục transitive dependency. Mỗi package có maintainer, version, release process, license và khả năng có lỗ hổng riêng. Review chỉ package trực tiếp mà bỏ qua dependency tree sẽ không phản ánh đầy đủ rủi ro.

### Thêm hành vi build hoặc install

Package manager, build plugin và installer có thể chạy script trong quá trình resolve, install, compile hoặc package. Nếu chạy trong CI có token hoặc quyền publish, mã độc có thể ảnh hưởng repository và artifact.

### Tạo data flow hoặc trust boundary mới

SDK có thể gửi telemetry, crash report hoặc dữ liệu nghiệp vụ đến vendor. Parser có thể đọc file không tin cậy. Agent có thể chạy với quyền root. Một package có thể tạo network call hoặc lưu cache mà kiến trúc ban đầu chưa tính đến.

### Tạo nghĩa vụ license và vận hành

Dependency có thể áp dụng license yêu cầu attribution, notice hoặc điều kiện phân phối. Package ít được bảo trì hoặc chỉ hỗ trợ một số platform có thể tạo chi phí nâng cấp và rủi ro vận hành.

## Bắt đầu từ nhu cầu và phạm vi

Không nên chọn package trước rồi mới tìm lý do sử dụng. Request cần mô tả vấn đề, yêu cầu và phạm vi:

- Vấn đề kỹ thuật hoặc nghiệp vụ cần giải quyết.
- Feature, service, repository và environment sử dụng.
- Dữ liệu package sẽ đọc, ghi hoặc truyền ra ngoài.
- Hành động và quyền cần có.
- Runtime, build, test hay tool-only.
- Số lượng workload hoặc tenant bị ảnh hưởng.
- Yêu cầu performance, availability và compatibility.
- Thời gian dự kiến sử dụng và owner.
- Điều kiện ngừng sử dụng hoặc thay thế.

### Kiểm tra có thật sự cần dependency không

So sánh các lựa chọn:

- Chức năng sẵn có trong platform hoặc standard library.
- Mã nội bộ đã được duy trì và review.
- Dịch vụ nền tảng được quản lý.
- Dependency đã được tổ chức phê duyệt.
- Một package khác có phạm vi và quyền nhỏ hơn.
- Thay đổi kiến trúc để không cần package.

Không tự viết lại thư viện mật mã, parser phức tạp hoặc protocol implementation chỉ để tránh dependency. Một package được duy trì tốt có thể an toàn hơn mã tự phát triển. Quyết định cần so sánh khả năng bảo trì, security expertise và attack surface tổng thể.

## Phân loại dependency và vị trí thực thi

| Loại | Ví dụ | Trọng tâm review |
|---|---|---|
| Runtime library | Parser, database driver, HTTP client | Dữ liệu, quyền process, network và lỗ hổng |
| SDK/integration | Payment, analytics, identity SDK | Data sharing, credential, vendor và API scope |
| Build plugin | Compiler plugin, code generator | CI identity, lifecycle script và artifact integrity |
| Test/dev tool | Test runner, linter, mock server | Có đi vào production artifact không |
| Container image | Base image, sidecar, agent | OS packages, user, capabilities và provenance |
| Frontend package | UI component, browser SDK | Browser permissions, bundle, XSS và telemetry |
| Native/binary dependency | Driver, shared library | Platform, signing, ABI và update channel |
| Optional plugin | Extension được nạp động | Discovery, isolation và runtime permission |
| Model/data package | Model artifact hoặc rule bundle | Nguồn, integrity, data lineage và execution |

Vị trí thực thi quyết định mức độ tin cậy. Một package chỉ chạy trong sandbox test có thể có rủi ro khác package được nạp vào API production. Tuy nhiên, test tool vẫn có thể truy cập source, secret test, registry hoặc CI token nên không được bỏ qua supply chain review.

## Đánh giá nguồn package và maintainer

### Nguồn phát hành

Xác minh:

- Registry/repository chính thức và namespace.
- Organization hoặc maintainer sở hữu package.
- Repository source có liên kết rõ với package đã phát hành.
- Release artifact được tạo qua quy trình có thể kiểm tra.
- Package có checksum, signature hoặc provenance khi phù hợp.
- Registry mirror và source priority có được quản lý.
- Package có dấu hiệu typosquatting hoặc dependency confusion không.

Không dựa vào tên package giống tên dự án nổi tiếng. Cần kiểm tra namespace, publisher, repository, release history và nguồn tải thực tế.

### Maintainer và sức khỏe dự án

Đánh giá:

- Có maintainer hoặc organization chịu trách nhiệm không?
- Lịch sử release có đều và có ghi changelog không?
- Security advisory được xử lý như thế nào?
- Có quy trình báo cáo vulnerability không?
- Issue và pull request có được phản hồi không?
- Dự án có dấu hiệu bị bỏ rơi, đổi chủ hoặc có maintainer concentration không?
- Có chính sách hỗ trợ phiên bản và thời hạn bảo trì không?
- Có lịch sử release bất thường hoặc package bị chiếm quyền không?

Một package phổ biến không mặc nhiên đáng tin. Một package ít phổ biến cũng không mặc nhiên xấu; cần đánh giá bằng evidence, mức criticality và phương án thay thế.

## Đánh giá version, integrity và provenance

### Pin version và lockfile

Manifest nên khai báo constraint phù hợp, lockfile ghi version đã resolve và integrity metadata. Với môi trường production, build cần dùng dependency graph đã được review và lock.

Nguyên tắc:

- Pin version hoặc revision theo policy.
- Commit lockfile khi ecosystem yêu cầu.
- Không dùng floating reference cho dependency quan trọng nếu không có kiểm soát.
- Xác minh checksum/signature khi package manager hỗ trợ.
- Ghi registry/source đã resolve.
- Kiểm tra platform-specific và optional dependency.
- Review lockfile diff để nhận diện transitive package mới.

Pin version không chứng minh package an toàn. Nó giúp tái tạo dependency graph và tránh thay đổi ngoài ý muốn; vẫn cần vulnerability, source và provenance review.

### Provenance và build origin

Với dependency quan trọng, xem xét:

- Source repository và commit.
- Builder/workflow identity.
- Build parameters và materials.
- Artifact digest.
- Signature hoặc attestation.
- Transparency evidence nếu có.

Provenance giúp xác minh package được tạo từ đâu và bằng cách nào. Nó không chứng minh source code không có lỗ hổng hoặc maintainer không có ý đồ xấu. Cần kết hợp source review, scanning và runtime control.

## Đánh giá toàn bộ dependency graph

Một package mới có thể thêm nhiều package bắc cầu. Cần biết:

- Số lượng direct/transitive dependency mới.
- Dependency nào được thêm, nâng cấp hoặc downgrade.
- Có package trùng tên/namespace không.
- Có package lấy từ Git URL, tarball hoặc custom registry không.
- Có native binary hoặc install script không.
- Có dependency không còn được duy trì không.
- Có lỗ hổng đã biết hoặc license conflict không.
- Có package optional được bật ngoài dự kiến không.

### Dependency graph và blast radius

Package được dùng bởi nhiều service có thể ảnh hưởng rộng hơn package chỉ nằm trong một tool riêng. Review cần ghi consumer, owner và artifact bị ảnh hưởng.

Nếu dependency mới là transitive, xác định package cha và feature kéo nó vào. Nếu package cha chỉ cần một phần chức năng, xem có thể tắt optional feature hoặc chọn cấu hình khác mà nhà cung cấp hỗ trợ hay không.

## Đánh giá vulnerability và security posture

Kiểm tra:

- CVE/advisory hiện có và affected version.
- Exploit maturity và mức độ public exposure của chức năng liên quan.
- Security history và thời gian xử lý lỗ hổng.
- Static/dynamic analysis hoặc code review khi cần.
- Package có parser xử lý input không tin cậy không.
- Có xử lý authentication, authorization, cryptography hoặc serialization không.
- Có mở network listener, outbound connection hoặc local service không.
- Có quyền file system, process execution hoặc native code không.
- Có thể chạy với least privilege và sandbox không.

Không chỉ xem số CVE. Một package không có CVE vẫn có thể chứa hành vi nguy hiểm, supply chain compromise hoặc thiếu cơ chế bảo vệ phù hợp.

## Đánh giá quyền và hành vi runtime

Một dependency mới cần quyền tối thiểu để thực hiện chức năng:

- File/path được đọc và ghi.
- Network destination, protocol và port.
- Environment variable hoặc secret được truy cập.
- Database schema, table và operation.
- Cloud IAM action/resource.
- Process execution, native capability hoặc device access.
- Browser API hoặc permission.
- Telemetry, crash reporting và analytics.

Nếu package yêu cầu quyền rộng, xem xét tách process, sandbox, sidecar, service identity riêng hoặc broker API có scope hẹp. Không cấp quyền quản trị chỉ vì SDK yêu cầu một token rộng.

### Hành vi cần kiểm tra

- Install/postinstall/build script.
- Auto-update hoặc tải binary runtime.
- Telemetry mặc định.
- Remote configuration.
- DNS/network call ngoài tài liệu.
- File cache, temporary file và log.
- Dynamic code loading hoặc plugin.
- Background worker, thread và scheduled task.
- Crash dump hoặc diagnostic upload.

Nếu hành vi không cần thiết, tắt theo cấu hình được hỗ trợ và xác minh bằng test/telemetry. Không dựa vào một flag chưa được xác nhận.

## Privacy và data flow review

SDK hoặc library có thể gửi dữ liệu đến vendor, kể cả khi feature chính chỉ xử lý nội bộ. Xác định:

- Dữ liệu đầu vào và output.
- Metadata, identifier và telemetry được gửi.
- Destination, region và subprocessor.
- Mục đích xử lý và legal basis.
- Retention, deletion và data subject request.
- Encryption, key ownership và access control.
- Data processing agreement và contractual terms.
- Có thể tắt telemetry hoặc giảm field không cần thiết không.

Không gửi production data cho vendor chỉ để thử package nếu chưa có approval và kiểm soát phù hợp. Dùng synthetic data hoặc sandbox.

## License và điều kiện sử dụng

Review license của package trực tiếp và transitive dependency. Kiểm tra:

- License identifier và version.
- Attribution/notice requirement.
- Copyleft hoặc source disclosure obligation.
- Patent clause và trademark condition.
- Dual licensing hoặc commercial terms.
- Restriction theo use case hoặc distribution.
- License compatibility với sản phẩm và các dependency khác.

Khi scanner không nhận diện được license hoặc package có license tùy biến, chuyển cho owner/pháp chế theo quy trình. Không suy luận license chỉ từ README hoặc website marketing.

## Build và supply chain controls

Nếu dependency chạy trong build:

- Dùng runner ephemeral hoặc môi trường build cô lập.
- Giới hạn token và quyền publish.
- Không cấp signing key production cho script không cần thiết.
- Pin plugin version và build image.
- Kiểm tra install hook và script.
- Hạn chế network egress của build job.
- Tách pull request untrusted khỏi release credential.
- Tạo provenance và SBOM cho artifact.
- Bảo vệ cache và artifact store.

Nếu dependency được đưa vào runtime:

- Chỉ copy package cần thiết vào production image.
- Dùng non-root user và filesystem hạn chế.
- Giới hạn network và capability.
- Kiểm tra SBOM image cuối.
- Giữ quy trình patch/upgrade và rollback.

## Quyết định review và điều kiện phê duyệt

Một quyết định cần phản ánh nhu cầu, rủi ro và bằng chứng.

| Quyết định | Khi áp dụng | Điều kiện |
|---|---|---|
| Approve | Nhu cầu rõ, source đáng tin, risk chấp nhận được | Pin version, owner, inventory và monitoring |
| Approve with conditions | Có rủi ro có thể kiểm soát hoặc evidence còn thiếu nhỏ | Giới hạn scope, compensating control, deadline và approver |
| Replace | Có lựa chọn tốt hơn hoặc package không đáp ứng policy | Review package thay thế và migration |
| Defer | Chưa đủ evidence hoặc chưa có owner | Không đưa vào production trước khi hoàn tất |
| Reject | Rủi ro không thể chấp nhận hoặc nguồn không đáng tin | Ghi rationale và lựa chọn khác |

### Exception

Nếu cần exception:

- Ghi lý do nghiệp vụ và rủi ro chấp nhận.
- Xác định package/version, service, environment và data scope.
- Ghi approver, owner và compensating controls.
- Đặt expiry và ngày review.
- Xác định điều kiện thu hồi exception.
- Gắn exception với change record và SBOM.

Không để exception vô thời hạn hoặc áp dụng cho mọi service chỉ vì một team đã được duyệt.

## Ví dụ: review SDK OCR mới

Một nhóm muốn thêm SDK OCR để trích xuất văn bản từ hóa đơn. SDK chạy trong worker xử lý file và có tùy chọn gửi mẫu lỗi đến dịch vụ vendor.

### Nhu cầu và lựa chọn

- Business need: giảm thời gian nhập dữ liệu hóa đơn.
- Data class: tài liệu có thể chứa tên, địa chỉ và thông tin tài chính.
- Scope: worker riêng trong production.
- Alternatives: dịch vụ OCR nội bộ, managed service đã phê duyệt hoặc SDK khác.
- Owner: team xử lý tài liệu.

### Evidence cần xem

- Package source, publisher, release history và maintainer.
- Version pin, lockfile và registry.
- Transitive dependency graph và license.
- Install/build script và binary native.
- Network destination và telemetry mặc định.
- Data region, retention và vendor terms.
- API credential scope và file permission.
- Vulnerability scan, SBOM và provenance.
- Test bằng tài liệu tổng hợp.

### Điều kiện phê duyệt

1. Chỉ worker OCR được cài SDK; không thêm vào mọi service.
2. Tắt diagnostic upload mặc định hoặc chỉ gửi metadata đã redacted.
3. Dùng service identity chỉ có quyền đọc input bucket và ghi output bucket riêng.
4. Egress chỉ đến endpoint vendor đã phê duyệt.
5. Pin version, lockfile và xác minh artifact integrity.
6. Lưu SBOM/provenance và owner trong inventory.
7. Dùng synthetic invoice để kiểm tra và xác minh không upload dữ liệu thật ngoài mục đích.
8. Có timeout, file size limit, retention và quy trình thay SDK.

Nếu vendor yêu cầu quyền truy cập rộng hoặc không giải thích data handling, request cần được defer hoặc chọn phương án khác.

## Thiết kế New dependency review inventory

| Trường | Nội dung |
|---|---|
| Request ID | Định danh change/request |
| Requester/owner | Người đề xuất và team chịu trách nhiệm |
| Package | Name, ecosystem, version và source |
| Purpose | Vấn đề và chức năng cần giải quyết |
| Scope | Service, environment, artifact và consumer |
| Dependency type | Runtime, build, test, dev, plugin, image hoặc SDK |
| Dependency graph | Direct/transitive và package mới kéo vào |
| Maintainer/source | Publisher, repository, registry và release history |
| Integrity/provenance | Digest, signature, attestation và lockfile |
| Vulnerability | Advisory, scan và exploitability context |
| Permissions | File, network, process, cloud, browser và secret |
| Data flow | Input/output, destination, region và telemetry |
| License | License, notice và approval |
| Alternatives | Built-in, internal, approved service hoặc package khác |
| Decision | Approve, conditional, replace, defer hoặc reject |
| Conditions | Scope, control, expiry và review |
| Evidence | PR, test, SBOM, scan, provenance và approval |
| Lifecycle | Owner, upgrade, deprecation và removal plan |

Không lưu token, private key hoặc dữ liệu production trong inventory. Dùng reference đến secret store, evidence store và approval record.

## Quy trình khám phá và đánh giá New dependency review

### 1. Nhận request và xác định nhu cầu

Ghi vấn đề, feature, owner, data class, environment và vị trí thực thi. Xác định package có thật sự cần hay chức năng sẵn có đã đáp ứng.

### 2. So sánh alternatives và scope

So sánh built-in, internal library, approved service và package khác. Giới hạn service, runtime/build/test và consumer bị ảnh hưởng.

### 3. Xác minh source và maintainer

Kiểm tra publisher, repository, registry, release history, maintainer, security policy và dấu hiệu package giả mạo.

### 4. Phân tích dependency graph và integrity

Resolve direct/transitive graph, lockfile, source, checksum, signature, provenance, lifecycle script và binary.

### 5. Đánh giá security, privacy và license

Xem vulnerability, quyền, network, data flow, telemetry, region, retention, license và compatibility.

### 6. Chọn quyết định và điều kiện

Approve, approve có điều kiện, replace, defer hoặc reject. Ghi owner, approver, scope, compensating control và expiry.

### 7. Thêm package và xác minh

Pin version, cập nhật lockfile, build/test, scan, SBOM, provenance và runtime behavior. Kiểm tra package chỉ xuất hiện ở đúng artifact/environment.

### 8. Duy trì vòng đời

Theo dõi advisory, release, maintainer, license, usage và deprecation. Đặt review date và phương án upgrade/removal.

## Kiểm thử và xác minh sau khi thêm dependency

Kiểm thử cần chứng minh package đáp ứng nhu cầu và không tạo quyền ngoài dự kiến:

- Package source và publisher đúng với request.
- Version và lockfile tái tạo được.
- Dependency graph không có package ngoài dự kiến.
- Lifecycle script và build plugin đã được đánh giá.
- Provenance/signature được xác minh khi policy yêu cầu.
- License/notice phù hợp.
- Package chỉ có mặt trong scope cần thiết.
- Runtime identity chỉ có quyền cần thiết.
- Network destination và egress đúng allowlist.
- Telemetry/data sharing được xác minh.
- Secret không xuất hiện trong log hoặc package config.
- Build sạch và test trên platform được hỗ trợ.
- SBOM phản ánh package trong artifact cuối.
- Rollback và removal path được ghi nhận.
- Owner xác nhận kết quả và review date.

Dùng synthetic data và sandbox để xác minh hành vi gửi dữ liệu. Không dùng dữ liệu khách hàng thật hoặc credential production trong giai đoạn đánh giá nếu chưa được phê duyệt.

## Duy trì review theo vòng đời

Review lại khi:

- Package đổi maintainer, publisher hoặc repository.
- Có release bất thường, advisory hoặc dấu hiệu compromise.
- Thay version, registry, lockfile hoặc build plugin.
- Package thêm transitive dependency hoặc binary.
- Thay quyền, network destination hoặc data handling.
- Thay license hoặc điều khoản vendor.
- Service chuyển environment, region hoặc runtime.
- Feature không còn dùng hoặc có package thay thế.
- Owner rời team hoặc exception hết hạn.

Các chỉ số hữu ích:

- Tỷ lệ dependency mới có owner và review record.
- Tỷ lệ package có source/version/integrity rõ.
- Số dependency mới bị reject/defer do risk.
- Số package có transitive dependency bất thường.
- Tỷ lệ package có SBOM/provenance.
- Số exception quá hạn.
- Số package không có maintainer hoặc advisory process.
- Thời gian từ request đến review decision.
- Tỷ lệ dependency được review lại đúng hạn.

## Những nhầm lẫn thường gặp

- **Package phổ biến thì mặc nhiên đáng tin.** Publisher, source, release integrity và quyền vẫn cần được xác minh.
- **Không có CVE nghĩa là an toàn.** Supply chain compromise và hành vi không mong muốn có thể chưa có advisory.
- **Chỉ review package trực tiếp.** Transitive dependency có thể chiếm phần lớn graph mới.
- **Package chỉ dùng trong CI không cần review.** Build plugin có thể truy cập source, token và artifact.
- **Lockfile chứng minh package an toàn.** Lockfile hỗ trợ tái tạo graph, không chứng minh publisher hoặc source đáng tin.
- **Pin version thay thế vulnerability review.** Pin giúp ổn định nhưng version vẫn có thể chứa lỗ hổng.
- **SDK chỉ gửi dữ liệu khi gọi API chính.** Telemetry, crash report và remote config có thể gửi dữ liệu riêng.
- **License scanner là quyết định pháp lý cuối cùng.** License cần được diễn giải theo cách phân phối và sử dụng thực tế.
- **Một lần approve áp dụng cho mọi service.** Scope, data class, permission và runtime khác nhau.
- **Dependency đã được thêm thì không cần review lại.** Maintainer, advisory, permission và behavior thay đổi theo thời gian.

## Tự kiểm tra

1. New dependency review khác việc scan vulnerability sau khi cài package như thế nào?
2. Vì sao cần đánh giá cả transitive dependency?
3. Những evidence nào giúp xác minh publisher và nguồn package?
4. Build plugin có thể tạo rủi ro gì dù không chạy trong runtime?
5. Cần đánh giá những quyền và data flow nào của SDK?
6. Pin version, lockfile và provenance bổ sung cho nhau ra sao?
7. Khi nào nên approve có điều kiện hoặc defer một dependency?
8. Những yếu tố nào cần có trong exception?
9. Làm thế nào xác minh dependency chỉ có trong artifact/environment được phép?
10. Những sự kiện nào kích hoạt review lại dependency đã phê duyệt?

## Kết luận

New dependency review kiểm soát rủi ro trước khi mã bên ngoài được đưa vào ứng dụng, build pipeline hoặc runtime. Review cần bắt đầu từ nhu cầu và scope, xác minh source/maintainer, phân tích toàn bộ dependency graph, integrity/provenance, vulnerability, permission, data flow, license và khả năng bảo trì. Quyết định phải có owner, evidence và điều kiện rõ; sau khi thêm cần pin version, build/test, cập nhật SBOM và theo dõi vòng đời. Cách làm này giúp tổ chức chỉ chấp nhận dependency cần thiết, có nguồn gốc rõ và được giới hạn đúng phạm vi.
