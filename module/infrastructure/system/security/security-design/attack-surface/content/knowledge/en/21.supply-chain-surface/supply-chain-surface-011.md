# Dependency confusion

Dependency confusion là một kiểu tấn công chuỗi cung ứng phần mềm trong đó hệ thống build hoặc package manager chọn nhầm dependency từ nguồn không được tin cậy. Kịch bản thường gặp là tổ chức dùng package nội bộ với tên hoặc tọa độ có thể bị trùng trên registry công khai. Attacker đăng ký package cùng tên ở nguồn công khai, đôi khi với version cao hơn hoặc metadata có vẻ hợp lệ. Khi pipeline resolve dependency, package manager có thể tải nhầm package của attacker thay vì package nội bộ dự kiến.

Tấn công không nhất thiết cần khai thác lỗ hổng trong package manager. Nguyên nhân thường nằm ở cách cấu hình registry, namespace, source priority, dependency metadata, lockfile và quyền truy cập của build pipeline. Một số hệ sinh thái còn có biến thể liên quan đến package scope, repository fallback, mirror, proxy cache, package source mapping hoặc tên package bị bỏ trống sau khi một dự án nội bộ ngừng sử dụng.

Dependency confusion có thể dẫn tới thực thi mã trong build hoặc runtime. Nhiều package có install script, build plugin, compiler hook hoặc native build step. Nếu dependency độc hại chạy trong CI, nó có thể đọc source code, token, signing material, cache hoặc thông tin môi trường mà job được cấp. Nếu package được đóng gói vào ứng dụng, mã độc có thể tiếp tục chạy trong môi trường production với quyền của ứng dụng.

Trong quản lý supply chain attack surface, cần xem mỗi package resolution là một quyết định về nguồn tin cậy. Tổ chức phải biết dependency nào là nội bộ, package manager được phép lấy nó từ đâu, ai có thể publish tên đó, và bằng chứng nào chứng minh artifact được build từ source đúng. Chỉ pin version hoặc dùng registry private không tự động loại bỏ rủi ro nếu cấu hình vẫn cho phép resolver chọn nguồn khác.

Bài học này hướng dẫn cách nhận diện dependency confusion, kiểm kê dependency và package source, bảo vệ namespace nội bộ, cấu hình registry theo ecosystem, kiểm soát proxy/upstream, xác minh lockfile và integrity, cô lập build, giám sát package resolution và ứng phó khi phát hiện package bị thay thế. Các biện pháp được trình bày theo nguyên tắc chung; cú pháp và semantics cụ thể cần được xác minh theo phiên bản package manager đang dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích dependency confusion và phân biệt với typosquatting, dependency substitution và package takeover.
- Mô tả luồng resolve dependency từ manifest tới registry và build artifact.
- Kiểm kê package nội bộ, public dependency, namespace, source và consumer.
- Nhận diện package name, scope hoặc coordinate có nguy cơ bị đăng ký từ nguồn công khai.
- Thiết kế source mapping và namespace ownership theo ecosystem.
- Cấu hình private registry/proxy để tránh fallback ngoài ý muốn.
- Dùng lockfile, version pinning, integrity hash và provenance đúng phạm vi.
- Giới hạn quyền publish, package install script và build runner.
- Theo dõi package resolution, registry access và thay đổi maintainer.
- Phát hiện, quarantine, revoke và thay thế dependency bị compromise.
- Kiểm thử cấu hình trong repository và pipeline được phê duyệt.

## 1. Dependency confusion trong supply chain

Một ứng dụng thường khai báo dependency trong manifest như package name, group/artifact coordinate hoặc module path. Package manager dùng cấu hình hiện hành để tìm package, chọn version, tải artifact và giải quyết dependency bắc cầu. Kết quả được lưu trong lockfile, cache hoặc build metadata tùy ecosystem.

Luồng tham chiếu:

~~~mermaid
flowchart LR
    M[Manifest and lockfile] --> R[Dependency resolver]
    C[Registry and source configuration] --> R
    R --> P[Package source selection]
    P --> I[Internal registry]
    P --> U[Public registry or upstream]
    I --> A[Resolved artifact]
    U --> A
    A --> B[Build and install hooks]
    B --> O[Application artifact]
    S[Source mapping and policy] --> R
    V[Integrity and provenance checks] --> A
    L[Audit and monitoring] <-->|Events| R
~~~

Dependency confusion xảy ra khi package source selection không khớp với ý định của tổ chức. Resolver có thể chọn một package công khai cùng tên, một package từ repository ưu tiên sai, hoặc một version không được phép từ nguồn ngoài.

### 1.1. Kịch bản cơ bản

Giả sử một tổ chức dùng package nội bộ có tên acme-invoice-client trong ứng dụng thanh toán. Package này được publish lên registry private, nhưng package manager của CI cũng truy vấn registry công khai. Tên package nội bộ chưa được đăng ký hoặc bảo vệ ở public registry.

Attacker có thể:

1. Tìm tên package nội bộ qua source code bị lộ, manifest, log hoặc metadata.
2. Đăng package cùng tên lên registry công khai.
3. Đưa vào package install script hoặc build hook có hành vi độc hại.
4. Chọn version cao hơn version nội bộ hoặc khai thác cách resolver kết hợp nhiều nguồn.
5. Chờ pipeline resolve dependency và tải package từ nguồn công khai.
6. Thực thi mã trong CI hoặc đưa mã độc vào artifact được phát hành.

Việc attacker chọn version cao hơn chỉ là một kỹ thuật trong một số resolver. Không phải mọi package manager đều luôn ưu tiên version cao nhất hoặc luôn chọn public registry. Kết quả phụ thuộc ecosystem, phiên bản công cụ, thứ tự source, source mapping, lockfile và cấu hình proxy. Vì vậy, phải kiểm tra hành vi thật của resolver thay vì dựa trên giả định chung.

### 1.2. Những điều kiện làm tăng rủi ro

- Package nội bộ dùng tên phổ biến hoặc không có namespace rõ ràng.
- Tên nội bộ chưa được claim trên public registry.
- Pipeline truy vấn đồng thời nhiều registry không có source mapping.
- Private registry bị lỗi và client tự fallback sang public source.
- Dùng extra index hoặc mirror theo cách không đảm bảo nguồn ưu tiên.
- Lockfile thiếu source identity hoặc bị regenerate ngoài review.
- Dependency version range quá rộng.
- Build script chạy với quyền đọc secret hoặc có egress rộng.
- Developer workstation và CI dùng cấu hình registry khác nhau.
- Package proxy cho phép upstream không được phê duyệt.
- Package nội bộ đã ngừng dùng nhưng tên vẫn được tham chiếu trong hệ thống cũ.

## 2. Phân biệt với các kiểu tấn công liên quan

Các kiểu tấn công chuỗi cung ứng có thể xuất hiện cùng nhau nhưng cần phân biệt để chọn kiểm soát đúng.

| Kiểu tấn công | Cách hoạt động | Trọng tâm phòng vệ |
|---|---|---|
| Dependency confusion | Resolver chọn package từ source không mong muốn | Namespace, source mapping, registry policy |
| Typosquatting | Tên package gần giống tên hợp lệ | Review tên, allowlist, dependency policy |
| Package takeover | Attacker chiếm maintainer/account hoặc tên package | MFA, publisher governance, ownership monitoring |
| Dependency substitution | Artifact cùng coordinate/version hoặc tag bị thay nội dung | Immutability, digest, signature |
| Malicious maintainer release | Maintainer hợp lệ phát hành version độc hại | Provenance, review, staged update |
| Proxy/cache poisoning | Cache hoặc upstream trả artifact không tin cậy | Upstream allowlist, integrity, cache policy |
| Build system compromise | Pipeline/builder tạo artifact độc hại | Isolated runner, build identity, provenance |

Một package name có thể bị dependency confusion mà không có lỗi đánh máy. Ngược lại, package typosquatting có thể được chọn trực tiếp bởi developer mà không cần resolver nhầm registry. Một tổ chức cần đồng thời kiểm soát tên, nguồn và nội dung artifact.

## 3. Package resolution hoạt động như thế nào?

Package manager đọc manifest và cấu hình nguồn để tìm metadata, version và artifact. Mỗi ecosystem có cách mô hình hóa source khác nhau:

- Có hệ thống cho phép một registry mặc định và các registry bổ sung.
- Có hệ thống chọn source theo package scope hoặc namespace.
- Có hệ thống dùng repository order, mirror hoặc exclusive content filter.
- Có hệ thống lưu source URL và checksum trong lockfile.
- Có hệ thống resolve module path theo domain hoặc prefix.
- Có hệ thống dùng proxy tập trung thay vì client truy vấn public registry trực tiếp.

Không nên diễn giải một cấu hình chung cho tất cả công cụ. Cần kiểm tra tài liệu chính thức của đúng phiên bản package manager, thử bằng package tổng hợp và quan sát log/HTTP request để biết resolver đã chọn source nào.

### 3.1. Các đầu vào ảnh hưởng tới kết quả

- Manifest và dependency declaration.
- Lockfile hoặc dependency lock state.
- Package source configuration.
- Scope, group, namespace hoặc repository mapping.
- Version constraint và prerelease policy.
- Credentials và quyền truy cập registry.
- Proxy, mirror, cache và upstream configuration.
- Environment variable và command-line override.
- Tool version và plugin.
- Cache state trên runner hoặc developer machine.

### 3.2. Resolution khác nhau giữa developer và CI

Developer có thể có cấu hình user-level trỏ tới registry private, còn CI dùng config file trong repository hoặc image runner. Một job có thể override registry qua environment variable. Cache trên workstation cũng có thể che giấu việc package source đã thay đổi.

Cần xác minh source selection ở môi trường thực sự tạo artifact phát hành. Không kết luận an toàn chỉ từ việc lệnh cài package thành công trên máy developer.

## 4. Asset inventory cho dependency confusion

Kiểm kê dependency cần thể hiện package nào thuộc tổ chức, package nào đến từ public source, và ai có quyền quản lý tên đó.

Các trường nên ghi nhận:

| Nhóm | Thông tin |
|---|---|
| Package identity | Name, scope, group/artifact, module path |
| Classification | Internal, public, vendor, generated, deprecated |
| Owner | Team, maintainer, business owner |
| Source | Registry URL, repository ID, namespace |
| Resolution | Resolver, source mapping, fallback behavior |
| Version | Declared, resolved, locked version |
| Integrity | Hash, signature, provenance |
| Consumer | Application, service, build tool, pipeline |
| Dependency path | Direct/transitive, parent package |
| Publish rights | Publisher principal, namespace ownership |
| Upstream | Proxy, mirror, allowed public registry |
| Lifecycle | Active, deprecated, reserved, retired |
| Evidence | Lockfile, SBOM, build log, audit event |

Không đưa credential hoặc token vào inventory. Dùng principal reference, secret reference và registry identifier.

### 4.1. Tìm package nội bộ có nguy cơ

Đối chiếu:

- Package manifest trong source repository.
- Lockfile và resolved dependency graph.
- Private registry package catalog.
- Build logs và package manager verbose output.
- SBOM của artifact đã phát hành.
- IaC, CI configuration và runner image.
- Package proxy cache và upstream mapping.
- Repository access logs và publish audit.
- Legacy project và application chưa nâng cấp.

Tập trung vào package có tên nội bộ nhưng không có namespace riêng, package không còn được publish, package chỉ tồn tại trong một môi trường hoặc package được resolve từ nhiều registry.

### 4.2. Tìm source drift

Source drift xảy ra khi cùng dependency được resolve từ nguồn khác nhau giữa máy local, CI, staging hoặc production build. So sánh lockfile, source URL, package digest, tool version và registry configuration. Cùng package name/version nhưng digest khác nhau là dấu hiệu cần điều tra ngay.

## 5. Namespace và ownership của package nội bộ

Namespace là lớp kiểm soát quan trọng để phân biệt package của tổ chức với package công khai. Tên nội bộ nên phản ánh ownership và có quy tắc cấp phát.

### 5.1. Sử dụng namespace có kiểm soát

Tùy ecosystem, có thể dùng:

- Scope thuộc organization, ví dụ @acme/....
- Group ID có domain reverse, ví dụ com.acme.platform.
- Namespace/module path thuộc domain tổ chức.
- Private repository hoặc project namespace riêng.
- Prefix package được quản lý tập trung.

Namespace phải gắn với quyền publish. Không để mọi developer hoặc CI job có thể tạo package trong scope của team khác.

### 5.2. Claim tên package

Với package có tên dễ bị đăng ký trùng, tổ chức có thể claim tên tương ứng trên public registry nếu policy và ecosystem cho phép. Đây là biện pháp giảm nguy cơ tên bị chiếm, nhưng không thay source mapping hoặc private registry control.

Không publish placeholder package chỉ để giữ tên nếu điều đó vi phạm policy registry, tạo confusion cho consumer hoặc làm phát sinh trách nhiệm support. Cần có owner và quy trình duy trì tên.

### 5.3. Namespace retirement

Khi package nội bộ ngừng sử dụng:

1. Xác định mọi consumer và version đang dùng.
2. Xác minh package đã được thay thế hoặc không còn dependency.
3. Gỡ tham chiếu khỏi manifest, lockfile và build config.
4. Thu hồi publisher credential.
5. Giữ ownership hoặc reservation theo policy.
6. Cập nhật inventory và audit record.
7. Kiểm tra không còn resolver tìm package cũ từ public source.

Không bỏ trống một tên package nhạy cảm mà không có quyết định ownership rõ ràng.

## 6. Private registry và source mapping

Private registry cần trở thành nguồn có thẩm quyền cho package nội bộ. Cấu hình phải ràng buộc package name hoặc namespace với đúng registry, đồng thời xác định rõ hành vi khi registry không khả dụng.

### 6.1. Source mapping

Source mapping chỉ định package nào được lấy từ nguồn nào. Với package nội bộ, nên có mapping rõ ràng và fail closed khi nguồn đó không truy cập được, thay vì âm thầm tải cùng tên từ public registry.

Một policy tốt cần trả lời:

- Package scope nào thuộc nội bộ?
- Registry nào là nguồn duy nhất có thẩm quyền?
- Package public nào được phép lấy từ proxy?
- Có fallback khi private registry lỗi không?
- Ai được thay đổi mapping?
- Mapping được kiểm tra trong CI như thế nào?
- Cấu hình user-level có thể override mapping không?

### 6.2. Fail closed và availability

Fail closed nghĩa là dependency nội bộ không resolve được thì build dừng với lỗi rõ ràng. Không fallback sang public source chỉ để build tiếp. Để giữ availability, dùng private registry có HA, proxy cache được quản lý, replication và backup đã kiểm thử.

Nếu phải dùng fallback cho package public, phân loại rõ package internal/public và không áp dụng một fallback chung cho mọi tên.

### 6.3. Tách repository theo trust level

Có thể tách:

- Hosted/internal repository cho package do tổ chức publish.
- Proxy repository cho public registry được phê duyệt.
- Virtual/group repository để consumer dùng một endpoint thống nhất nhưng có policy rõ.
- Release repository cho artifact đã được xác minh.
- Quarantine repository cho package cần điều tra.

Một endpoint thống nhất không có nghĩa tất cả upstream đều có độ tin cậy như nhau. Cần xem routing và source policy bên trong proxy.

## 7. Proxy, mirror và upstream configuration

Proxy repository có thể cache package công khai để tập trung kiểm soát. Nếu proxy cho phép bất kỳ upstream hoặc cache behavior nào, nó có thể làm yếu source boundary.

Kiểm soát:

- Allowlist upstream registry chính thức.
- Xác minh TLS và hostname upstream.
- Không cho consumer tự truyền arbitrary registry URL.
- Audit thay đổi remote repository và mirror.
- Theo dõi package mới và cache miss.
- Giới hạn package namespace được proxy.
- Đặt retention và cache refresh policy.
- So sánh digest khi artifact được tải lại.
- Quarantine package có metadata hoặc digest bất thường.
- Giới hạn quyền quản trị proxy.

### 7.1. Proxy không tự giải quyết dependency confusion

Một proxy có thể hợp nhất nhiều nguồn. Nếu package name nội bộ cũng được phép resolve từ public upstream, proxy vẫn có thể trả nhầm package. Cần mapping package nội bộ sang hosted repository và package public sang proxy repository.

### 7.2. Cache poisoning và cache key

Cache phải phân biệt source, package coordinate, version và integrity. Không chia sẻ cache writable giữa job không tin cậy và release pipeline. Kiểm tra cache key có bao gồm lockfile, platform, tool version và source policy cần thiết không.

## 8. Cấu hình theo ecosystem

Các ví dụ dưới đây minh họa hướng cấu hình. Cần xác minh cú pháp, behavior và tính năng của phiên bản công cụ đang dùng. Không copy nguyên mẫu vào production nếu chưa thử bằng package test.

### 8.1. npm

Với npm, scope có thể được ánh xạ tới registry cụ thể trong file .npmrc. Ví dụ:

~~~ini
@acme:registry=https://packages.acme.example/npm/internal/
//packages.acme.example/npm/internal/:_authToken=$NPM_READ_TOKEN
always-auth=true
~~~

Dependency thuộc scope @acme sẽ dùng registry được cấu hình cho scope đó. Public package không thuộc scope có thể tiếp tục dùng registry mặc định theo policy. Cần kiểm tra token chỉ có quyền đọc/publish đúng namespace, không commit token thật và không để config khác override scope mapping.

Không nên chỉ đổi registry mặc định toàn cục rồi giả định mọi package nội bộ đều an toàn. Kiểm tra scope, lockfile resolved URL và pipeline config.

### 8.2. Python/pip

Với pip, không nên dựa vào extra-index-url như một cơ chế ưu tiên private index. pip có thể xem các index đã cấu hình như các candidate source và chọn candidate theo version/compatibility; extra index không phải một nguồn fallback có thứ tự tin cậy như nhiều người tưởng.

Một cách tiếp cận là dùng một index nội bộ làm nguồn duy nhất, trong đó proxy đã được cấu hình để phục vụ các package public được phép:

~~~ini
[global]
index-url = https://packages.acme.example/pypi/simple
disable-pip-version-check = true
~~~

Nếu cần chỉ cài từ một tập artifact đã được tải và kiểm tra, có thể dùng chế độ không truy cập index cùng thư mục wheel được quản lý:

~~~bash
python -m pip install --no-index --find-links ./approved-wheels -r requirements.txt
~~~

Cách triển khai cụ thể phải bảo đảm private index có proxy/upstream policy phù hợp và credential không bị lộ. Dùng hash checking khi phù hợp, ví dụ require-hashes với requirements đã pin đầy đủ. Không thêm public index thứ hai mà không hiểu rõ candidate selection.

### 8.3. NuGet

NuGet hỗ trợ Package Source Mapping để ánh xạ package pattern tới package source. Ví dụ minh họa trong NuGet.Config:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="internal" value="https://packages.acme.example/nuget/internal/v3/index.json" />
    <add key="public-proxy" value="https://packages.acme.example/nuget/public/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="internal">
      <package pattern="Acme.*" />
    </packageSource>
    <packageSource key="public-proxy">
      <package pattern="Microsoft.*" />
      <package pattern="Newtonsoft.Json" />
      <package pattern="Serilog.*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

Mapping cần được thiết kế để pattern nội bộ không bị một source công khai khác nhận. Không dùng wildcard * cho public proxy nếu nó khiến package nội bộ khớp nhiều source; chỉ khai báo pattern public đã được phê duyệt và kiểm tra precedence/overlap theo NuGet version đang dùng. Dùng lock file và package signature verification theo policy; không để config user-level làm thay đổi source ngoài ý muốn.

### 8.4. Maven

Với Maven, dependency được xác định bằng tọa độ như groupId:artifactId:version. Dùng group ID thuộc domain tổ chức và repository manager để định tuyến internal group tới hosted repository, còn external dependency đi qua proxy được phê duyệt.

Ví dụ dependency:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>invoice-client</artifactId>
  <version>2.4.1</version>
</dependency>
~~~

Không dùng group ID quá chung như internal hoặc common nếu có nguy cơ trùng với tọa độ public. Kiểm soát settings.xml, mirrors, repository declarations và effective POM. Nếu dùng repository manager, kiểm tra routing rules để internal group không được lấy từ public proxy.

### 8.5. Gradle

Gradle có thể dùng repository content filter hoặc exclusive content để ràng buộc group/module với repository cụ thể. Ví dụ ý tưởng:

~~~kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "acmeInternal"
                url = uri("https://packages.acme.example/maven/internal")
            }
        }
        filter {
            includeGroupByRegex("com\\.acme(\\..*)?")
        }
    }

    maven {
        name = "approvedPublicProxy"
        url = uri("https://packages.acme.example/maven/public")
    }
}
~~~

Kiểm tra repository declaration ở settings/plugin management, project build file, init script và plugin portal. Plugin resolution và dependency resolution có thể dùng các repository khác nhau; cần bảo vệ cả hai.

### 8.6. Go modules

Go module path thường dựa trên domain/repository path. Cấu hình GOPRIVATE giúp chỉ định module path riêng tư để Go không gửi một số lookup tới public proxy hoặc checksum database theo mặc định của công cụ.

Ví dụ:

~~~powershell
$env:GOPRIVATE = "git.acme.example/*"
$env:GONOSUMDB = "git.acme.example/*"
~~~

Cần cân nhắc GONOPROXY, GOSUMDB và GOPROXY theo policy. Không tắt checksum verification toàn cục chỉ để xử lý module nội bộ; xác định rõ module nào private và cách xác minh integrity phù hợp. Bảo vệ Git credential và repository permission.

### 8.7. Các ecosystem khác

Cargo, RubyGems, Composer, Swift Package Manager, CocoaPods, container registry và các hệ thống build khác đều có source configuration riêng. Với mỗi công cụ, cần xác minh:

- Cách khai báo source và thứ tự source.
- Có mapping theo namespace/group không.
- Lockfile lưu source URL hay checksum không.
- Có thể override bằng environment/CLI không.
- Plugin/build dependency dùng repository riêng không.
- Có fallback khi source unavailable không.
- Cache có giữ lại artifact từ source cũ không.

Không áp dụng cùng một config snippet cho nhiều ecosystem.

## 9. Lockfile, version pinning và integrity

Lockfile giúp ghi lại version đã resolve và một số metadata như source URL, checksum hoặc dependency graph. Nhưng lockfile chỉ bảo vệ đúng phạm vi mà package manager ghi nhận và xác minh.

### 9.1. Lockfile policy

- Commit lockfile cho application và service theo ecosystem.
- Dùng chế độ frozen/locked trong CI.
- Review mọi thay đổi source URL, version và checksum.
- Không tự regenerate lockfile trong release job.
- Tạo lockfile bằng tool version được pin.
- Kiểm tra lockfile không trỏ tới registry ngoài policy.
- Đồng bộ lockfile với SBOM và build record.

### 9.2. Integrity hash

Hash giúp phát hiện artifact bytes thay đổi so với giá trị đã ghi. Dùng thuật toán hiện đại và verify trong quá trình cài đặt/tải package. Không tự tạo hash từ một artifact không xác minh rồi xem nó là bằng chứng nguồn gốc.

### 9.3. Vì sao pin version chưa đủ?

Nếu dependency được pin ở version 1.2.3 nhưng source không được ràng buộc, resolver hoặc cấu hình có thể vẫn lấy package từ registry không mong muốn. Một lockfile được regenerate sau khi package độc hại đã được chọn cũng có thể ghi lại nguồn sai một cách nhất quán.

Cần kết hợp version pinning với source mapping, digest, signature/provenance và review lockfile diff.
 
## 10. Package publish rights và namespace governance

Dependency confusion có thể bị giảm mạnh nếu chỉ principal được phép mới publish được package thuộc namespace nội bộ.

Kiểm soát:

- Tách quyền publish theo namespace/team.
- Bật MFA hoặc strong authentication cho maintainer.
- Dùng service identity riêng cho CI publisher.
- Không dùng token admin để publish package.
- Hạn chế package create/transfer/delete.
- Audit owner/maintainer changes.
- Bảo vệ package reservation và namespace.
- Thu hồi quyền khi nhân sự hoặc service thay đổi.
- Dùng approval cho package mới có tên nhạy cảm.
- Không để public fork hoặc mirror có quyền publish vào internal namespace.

### 10.1. Package ownership registry

Duy trì catalog ánh xạ package prefix/scope/group tới team owner và registry chính thức. Pipeline có thể kiểm tra dependency mới: nếu tên thuộc namespace nội bộ nhưng source không phải registry đã khai báo, build phải dừng.

### 10.2. Không dùng tên bí mật làm biện pháp chính

Tên package khó đoán có thể giảm khả năng bị phát hiện nhưng không thay access control. Tên có thể lộ qua source map, SBOM, log, binary hoặc package metadata. Thiết kế namespace và source policy như thể tên package là thông tin công khai.

## 11. Build runner và install-time execution

Nhiều ecosystem cho phép package chạy script trong quá trình install, build hoặc plugin resolution. Khi dependency confusion thành công, mã độc có thể chạy trước khi test hoặc scan ứng dụng hoàn tất.

### 11.1. Giới hạn quyền của job

- Không cấp production credential trong bước resolve/install dependency.
- Dùng token registry chỉ có quyền read.
- Tách build untrusted PR khỏi release workflow.
- Dùng ephemeral runner và workspace sạch.
- Hạn chế quyền filesystem, container privilege và host mount.
- Giới hạn egress tới registry/upstream cần thiết.
- Không cho runner truy cập metadata service hoặc control plane không cần.
- Tách signing/publishing job khỏi build job không tin cậy.
- Không lưu secret trong cache hoặc artifact log.

### 11.2. Install script và plugin

Review script hooks, lifecycle scripts, build plugins, compiler plugins và native build steps. Nếu ecosystem hỗ trợ, disable script khi có thể và chỉ bật lại cho package đã được review. Tuy nhiên, một số package hợp lệ cần build script để tạo native binding hoặc generated code; áp policy theo package và use case, không tắt mù quáng mà không kiểm tra tác động.

### 11.3. Sandbox

Chạy dependency resolution và build trong runner/container cô lập, không có quyền production. Giới hạn CPU, memory, filesystem và network. Nếu cần credential private registry, cấp token read-only ngắn hạn và chỉ trong thời gian tải dependency.

## 12. Cache và artifact reuse

Package cache có thể giữ artifact đã tải từ source không còn được tin cậy. Cache dùng chung giữa các project hoặc trust domain có thể trở thành đường lan truyền package độc hại.

Cần:

- Tách cache theo repository, project và trust level.
- Gắn cache key với lockfile, platform và tool version.
- Không chia sẻ writable cache giữa untrusted PR và protected release.
- Xác minh digest trước khi dùng cached artifact.
- Audit nguồn ban đầu và thời điểm cache.
- Xóa/quarantine cache khi phát hiện package bị compromise.
- Không coi cache hit là bằng chứng package an toàn.
- Quản lý retention và cache invalidation.

Khi package source mapping thay đổi, cần xác định cache cũ có thể tiếp tục cung cấp package từ source trước đó hay không. Thử nghiệm clean build không cache giúp xác minh nguồn thực tế.

## 13. Dependency confusion trong container và build plugin

Dependency confusion không chỉ giới hạn ở package runtime. Các thành phần sau cũng có thể bị resolve từ nguồn sai:

- Base image và image tag.
- Build plugin và compiler extension.
- CI action và reusable workflow.
- Helm chart và operator.
- Terraform provider/module.
- Browser extension hoặc IDE plugin.
- Code generator và schema compiler.
- Test fixture, internal CLI và developer tool.
- Model, tokenizer và runtime plugin.

Mỗi hệ thống có cơ chế namespace/source riêng. Pin digest hoặc version, dùng source allowlist, verify signature/provenance và kiểm soát publisher.

### 13.1. Container image

Pin image bằng digest thay tag mutable. Dùng registry mirror/allowlist và kiểm tra image source. Với image nội bộ, bảo vệ namespace và ngăn pull fallback từ public registry cùng tên.

### 13.2. CI action và plugin

Pin action theo commit SHA hoặc release digest khi nền tảng hỗ trợ. Kiểm tra owner, permission, workflow token scope và script được thực thi. Không giả định tên action trong marketplace là duy nhất hoặc chính thức.

## 14. Detection và telemetry

Cần phát hiện không chỉ package độc hại đã được cài mà cả sự kiện resolver bắt đầu chọn nguồn khác.

Theo dõi:

- Package name mới hoặc version mới từ public source.
- Package nội bộ được tải từ public registry.
- Thay đổi source URL trong lockfile.
- Package coordinate/version có digest khác baseline.
- Resolver request tới domain ngoài allowlist.
- Registry config, mirror và proxy change.
- Package maintainer/publisher change.
- Token issue, permission expansion và publish event.
- Install script mới hoặc thay đổi bất thường.
- Build runner egress và process bất thường.
- Dependency graph change trong pull request.
- Cache hit từ source không rõ.

### 14.1. Audit và metrics

| Sự kiện/chỉ số | Ý nghĩa |
|---|---|
| Internal package resolved from public source | Dấu hiệu dependency confusion |
| New package source in lockfile | Source drift |
| Coordinate/version digest mismatch | Artifact substitution |
| Unapproved registry request | Resolver/config misconfiguration |
| New publisher or maintainer | Namespace takeover risk |
| Package install script change | Runtime/build execution risk |
| Dependency added without owner | Inventory gap |
| Cache source unknown | Cache provenance gap |
| Build egress to unknown host | Potential exfiltration |
| Package publish outside CI identity | Publisher policy violation |

Không đưa token, raw credential hoặc dữ liệu nhạy cảm vào log. Ghi package coordinate, source identifier, digest, build ID, principal và timestamp.

### 14.2. Baseline source

Với package nội bộ, duy trì baseline gồm package name, registry, namespace, owner, version policy và expected digest/provenance. So sánh mỗi build với baseline. Khi package được chuyển repository, thay đổi phải có change record và approval.

## 15. CI policy gate và pull request review

CI có thể kiểm tra dependency source trước khi package được build hoặc publish.

Policy gate nên:

- Phân loại package internal/public/vendor.
- Xác minh internal package chỉ resolve từ registry được chỉ định.
- Chặn source ngoài allowlist.
- So sánh lockfile diff và resolved dependency graph.
- Yêu cầu owner cho package nội bộ mới.
- Kiểm tra version, digest và integrity.
- Xác minh signature/provenance khi có.
- Phát hiện dependency được thêm từ URL trực tiếp hoặc git ref không pin.
- Chặn registry config thay đổi ngoài approval.
- Ghi kết quả và evidence vào build record.

### 15.1. Pull request review

Review cần xem cả manifest, lockfile, registry config và pipeline change. Một PR chỉ thêm package có thể đồng thời thay đổi .npmrc, pip.conf, Maven settings, NuGet.Config, Gradle repository hoặc environment variable. Cần review source mapping như một thay đổi bảo mật.

### 15.2. Dependency update bot

Bot cập nhật dependency nên dùng cùng source policy và không được có quyền publish/admin. PR của bot phải thể hiện version, source, checksum, changelog và advisory. Không auto-merge package nội bộ mới hoặc thay đổi source mapping chỉ dựa vào bot status.

## 16. Kiểm soát upstream và public registry

Tổ chức có thể cho phép public dependency qua proxy hoặc mirror tập trung. Cần đảm bảo public package không thể giả danh internal package.

- Chỉ allowlist registry và namespace public đã được đánh giá.
- Không cho CI truy cập trực tiếp Internet nếu không cần.
- Proxy public package qua repository manager có audit.
- Duy trì mapping internal package sang hosted repository.
- Chặn public upstream cho internal namespace.
- Kiểm tra redirect, DNS và TLS.
- Audit remote repository configuration.
- Theo dõi package mới và maintainer change.
- Có policy cho package bị yank, deprecated hoặc compromised.

Nếu registry private dùng một virtual repository kết hợp hosted và proxy, phải xác minh routing rules và conflict resolution. Không giả định hosted package luôn thắng proxy nếu chưa thử với đúng version của sản phẩm.

## 17. Ứng phó khi phát hiện dependency confusion

Khi phát hiện package nội bộ được resolve từ public source hoặc artifact không đúng digest, cần coi đó là sự kiện supply chain cần điều tra.

### 17.1. Containment

1. Dừng pipeline hoặc release đang dùng package bị nghi ngờ.
2. Chặn source hoặc package/version bị ảnh hưởng theo policy.
3. Quarantine package trong registry/cache nội bộ.
4. Thu hồi token hoặc credential có thể đã bị đọc.
5. Cô lập runner và giữ evidence trước khi xóa workspace.
6. Chặn promotion/deployment của artifact bị ảnh hưởng.
7. Không xóa package/log trước khi bảo toàn evidence.

### 17.2. Scope và impact analysis

- Xác định package coordinate, version, source URL và digest.
- Tìm build ID, pipeline, runner và thời điểm resolve.
- Xác định script/plugin đã chạy hay chưa.
- Kiểm tra credential và environment mà job có thể truy cập.
- Tìm artifact/container image được tạo từ build.
- Dùng SBOM và deployment inventory để tìm downstream consumer.
- Kiểm tra cache, mirror và replica.
- Xác định liệu package có được dùng trên developer workstation hoặc release branch khác.

### 17.3. Recovery

- Sửa source mapping và registry policy.
- Xóa hoặc vô hiệu hóa cache bị ảnh hưởng theo quy trình.
- Tạo lockfile sạch từ nguồn đã xác minh.
- Rebuild trong runner sạch, không có credential vượt nhu cầu.
- Verify digest, signature, provenance và SBOM.
- Rotate credential nếu có khả năng lộ.
- Redeploy artifact sạch và kiểm tra runtime.
- Cập nhật inventory, incident record và detection rule.

### 17.4. Evidence

Giữ package coordinate, source, digest, timestamp, principal, build ID, log và network evidence theo incident policy. Không đính kèm secret hoặc payload nhạy cảm vào báo cáo.

## 18. Ví dụ: bảo vệ package nội bộ trong CI

Một tổ chức có package nội bộ @acme/payments-core. Package được publish vào registry private. CI cũng cần cài package public như react và date-fns.

Mục tiêu là bảo đảm @acme/* chỉ resolve từ registry nội bộ, còn package public đi qua proxy được quản lý.

Ví dụ .npmrc:

~~~ini
@acme:registry=https://packages.acme.example/npm/internal/
//packages.acme.example/npm/internal/:_authToken=$NPM_READ_TOKEN
registry=https://packages.acme.example/npm/public-proxy/
always-auth=true
~~~

Cấu hình này minh họa scope mapping và public proxy endpoint. Cần kiểm tra lockfile, npm version, token scope, proxy routing và không có config user/project khác override. Token trong CI chỉ cần read access; publisher token chỉ xuất hiện trong job publish riêng.

Quy trình:

1. Developer thêm dependency và commit manifest/lockfile.
2. CI dùng npm version đã pin và cấu hình .npmrc từ policy.
3. CI xác minh @acme/* được resolve từ internal registry.
4. Public dependency được resolve qua public proxy được phê duyệt.
5. CI kiểm tra lockfile diff, package integrity và dependency graph.
6. Install/build chạy trong ephemeral runner không có production secret.
7. Scanner kiểm tra package và dependency tree.
8. Build provenance ghi package source, version, digest và builder identity.
9. Artifact được ký và promote theo release policy.
10. Audit ghi source resolution và publisher/consumer identity.

Nếu registry nội bộ không khả dụng, pipeline phải dừng khi không thể resolve @acme/*. Không được tự chuyển package này sang public registry để tiếp tục build.

## 19. Ví dụ: kiểm tra source mapping trong pipeline

Một policy kiểm tra dependency graph có thể yêu cầu:

| Loại package | Source được phép | Khi source sai |
|---|---|---|
| @acme/* | Internal hosted registry | Fail build |
| com.acme.* | Internal Maven repository | Fail build |
| git.acme.example/* | Git host nội bộ đã xác minh | Fail build |
| Public approved package | Approved proxy/mirror | Fail hoặc require exception |
| Unknown package | Chưa có owner/source | Require review |

Pipeline cần dùng metadata của resolver hoặc lockfile đã parse để kiểm tra source thực tế. Regex trên manifest đơn thuần không đủ vì transitive dependencies có thể đến từ nguồn khác.

Pseudocode minh họa:

~~~text
for each resolved_dependency:
    policy = source_policy.lookup(dependency.coordinate)

    if policy is missing:
        fail("Dependency has no approved owner/source")

    if resolved_dependency.source not in policy.allowed_sources:
        fail("Dependency resolved from an unapproved source")

    if policy.classification == "internal":
        require(resolved_dependency.source == policy.authoritative_registry)

    verify_integrity(resolved_dependency)
    record_dependency_evidence(resolved_dependency)
~~~

Đây là logic tham chiếu, không phải script production hoàn chỉnh. Cần dùng parser/metadata chính thức của package manager, xử lý alias, platform variant, source redirect và lockfile format đúng phiên bản.

## 20. Kiểm thử dependency confusion trong phạm vi được duyệt

Kiểm thử chỉ dùng package tổng hợp, registry test, namespace test và pipeline được cấp. Không đăng package giả lên public registry, không thử chiếm tên package của bên thứ ba và không thay đổi package production.

### 20.1. Inventory và source mapping

- Liệt kê package nội bộ và registry có thẩm quyền.
- Xác định package name/scope/coordinate có thể trùng public.
- Kiểm tra manifest, lockfile và source config.
- Xác minh internal namespace mapping.
- Kiểm tra public proxy không phục vụ package nội bộ ngoài policy.
- So sánh local, CI và release resolver configuration.

### 20.2. Resolver behavior

Trong registry test, tạo package tổng hợp cùng tên ở hai nguồn với version khác nhau và digest dễ nhận biết. Xác minh:

- Resolver chọn đúng source theo policy.
- Package nội bộ không fallback sang public source.
- Khi private registry lỗi, pipeline fail closed.
- Lockfile không bị override bởi source config khác.
- Clean build không cache vẫn resolve đúng.
- Tool version thay đổi không làm source selection đổi ngoài dự kiến.

Không dùng package có mã thực thi độc hại. Chỉ cần metadata và artifact marker vô hại để quan sát source selection.

### 20.3. Lockfile và integrity

- Kiểm tra lockfile ghi đúng source/digest theo ecosystem.
- Thay đổi source trong test phải bị policy gate phát hiện.
- Artifact bytes không khớp checksum phải bị từ chối.
- Frozen/locked install không tự thay dependency.
- Cache artifact phải khớp digest đã ghi nhận.
- SBOM phản ánh đúng package version/source.

### 20.4. CI isolation

- Build job không có production secret.
- Registry read token chỉ có quyền cần thiết.
- Untrusted PR không đọc cache của release.
- Egress chỉ tới registry/upstream được phép.
- Install script chạy trong runner cô lập.
- Build log không lộ token.
- Publisher token chỉ có trong job publish được bảo vệ.

### 20.5. Detection và response

- Package nội bộ resolve từ public source tạo alert.
- Registry config change được audit.
- Package maintainer/publisher change được ghi nhận.
- Digest mismatch được phát hiện.
- Quarantine ngăn package bị nghi ngờ được consumer pull.
- Incident workflow xác định build và downstream consumer.

### 20.6. Điều kiện dừng

Dừng kiểm thử nếu resolver truy cập registry hoặc namespace ngoài scope, package test bị đưa vào production pipeline, credential bị lộ, hoặc thao tác ảnh hưởng build/release đang hoạt động. Ghi package test ID, source, digest, resolver version, build ID và thời điểm; không ghi credential. Báo đầu mối theo Rules of Engagement.

## 21. Sai lầm thường gặp

**Chỉ dùng private registry là đủ.** Registry có thể proxy public package hoặc client có nhiều source. Cần source mapping và upstream policy.

**Cho rằng private source luôn được ưu tiên.** Resolver semantics khác nhau. Kiểm tra đúng phiên bản package manager và log source thực tế.

**Dùng extra-index-url như fallback an toàn cho pip.** pip không đảm bảo index bổ sung có độ ưu tiên thấp hơn. Dùng một index nội bộ có proxy policy hoặc giải pháp source control phù hợp.

**Chỉ pin version.** Version pin không ràng buộc source hoặc bytes trong mọi ecosystem. Kết hợp source mapping và integrity.

**Tin lockfile mà không review.** Lockfile có thể ghi lại package từ source sai. Kiểm tra source URL, digest và cách lockfile được tạo.

**Để internal package name chưa được quản lý.** Tên có thể được đăng ký ở public registry. Duy trì namespace ownership và reservation.

**Fallback sang public registry khi private registry lỗi.** Điều này biến outage thành cơ hội dependency confusion. Dùng HA/proxy/cache và fail closed cho package nội bộ.

**Dùng chung registry config cho mọi ecosystem.** Mỗi package manager có semantics riêng. Kiểm tra và test source mapping theo công cụ.

**Không kiểm tra transitive dependency.** Package độc hại có thể được kéo vào gián tiếp. Phân tích resolved dependency graph và SBOM.

**Build với production secret.** Install hook có thể đọc credential. Tách build khỏi signing/publish và dùng token read-only.

**Chia sẻ cache giữa untrusted PR và release.** Cache có thể bị đầu độc hoặc làm lộ private artifact. Tách cache theo trust domain và verify digest.

**Tin package nội bộ vì tên thuộc organization.** Namespace không chứng minh artifact được publish bởi pipeline đúng. Xác minh publisher, digest và provenance.

**Không giám sát maintainer và source change.** Package có thể bị takeover hoặc resolve từ nguồn mới. Audit ownership và dependency source drift.

**Chỉ phát hiện sau deployment.** Mã độc có thể chạy ngay trong install/build. Đặt policy gate trước khi execute dependency và giới hạn runner.

## 22. Quy trình rà soát dependency confusion

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê ecosystem, package manager, registry, proxy và mirror được dùng.
2. Thu thập manifest, lockfile, resolved dependency graph và SBOM.
3. Phân loại package nội bộ, public, vendor và generated.
4. Ghi namespace, owner, publisher, registry có thẩm quyền và consumer.
5. Xác định package name/coordinate có nguy cơ trùng hoặc bị bỏ trống trên public source.
6. Rà soát source mapping, repository order, fallback và proxy routing theo từng công cụ.
7. Kiểm tra lockfile source, version, digest và frozen install behavior.
8. Rà soát token, publisher rights, maintainer MFA và namespace ownership.
9. Kiểm tra CI runner, install script, cache isolation và egress restriction.
10. Thực hiện test resolver bằng package marker vô hại trong registry test.
11. Xác minh alert, quarantine, revoke và rebuild procedure.
12. Ghi phát hiện, evidence, owner, mức ưu tiên và thời hạn khắc phục.
13. Cập nhật inventory khi package, source, namespace, resolver hoặc registry policy thay đổi.

Mỗi dependency nội bộ cần có package coordinate, owner, registry có thẩm quyền, publisher identity, version policy, integrity evidence và consumer. Mỗi build cần lưu resolver/tool version, source configuration, resolved dependency graph và digest. Khi các dữ liệu này được nối với SBOM và build provenance, tổ chức có thể phát hiện package bị resolve từ nguồn sai trước khi mã được đưa vào artifact phát hành.

## Kết luận

Dependency confusion khai thác sự không rõ ràng về nguồn package trong quá trình resolve dependency. Attacker có thể đưa package cùng tên lên registry công khai và khiến build tải nhầm, từ đó thực thi mã trong CI hoặc ứng dụng. Phòng vệ cần xác định package nội bộ và namespace có owner; ánh xạ package tới registry có thẩm quyền; giới hạn upstream và fallback; kiểm tra lockfile, source và integrity; tách build khỏi secret; cô lập cache và runner; đồng thời giám sát source drift, publisher change và digest mismatch. Cấu hình phải được kiểm chứng theo semantics của từng package manager. Khi source selection trở thành policy có thể audit và test, tổ chức có thể ngăn dependency nội bộ bị thay thế âm thầm qua registry công khai.
