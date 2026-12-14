# Ưu tiên nguồn rõ ràng để giảm nhầm gói nội bộ với gói công khai

## Mục tiêu và phạm vi

Pipeline CI/CD thường tải thư viện, module, plugin, action và package từ nhiều registry. Một dự án có thể dùng package công khai từ npm, PyPI, Maven Central hoặc NuGet Gallery, đồng thời dùng package nội bộ do tổ chức phát hành. Nếu cùng một tên package có thể được phân giải từ cả nguồn nội bộ lẫn nguồn công khai mà không có quy tắc rõ ràng, build có thể tải nhầm package do bên ngoài kiểm soát. Kẻ tấn công có thể đăng ký tên package còn trống trên registry công khai, phát hành phiên bản có số phiên bản cao hơn hoặc lợi dụng cấu hình fallback để khiến pipeline chọn package giả mạo. Đây là một dạng dependency confusion.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào **ưu tiên nguồn rõ ràng để giảm nhầm gói nội bộ với gói công khai**. Nội dung bao gồm mô hình phân giải dependency, ranh giới namespace, quy tắc chọn registry, package source mapping, proxy nội bộ, lockfile, kiểm tra provenance, xác thực package, kiểm soát network, cache và kiểm thử resolver.

Mục tiêu là bảo đảm mỗi dependency được lấy từ nguồn đã được phê duyệt cho namespace và mục đích tương ứng. Pipeline phải có thể trả lời: package nào được yêu cầu, tên và phiên bản nào được resolve, registry nào cung cấp, nội dung nào đã được tải và bằng chứng nào xác nhận nội dung đó. Một package có tên và version đúng chưa đủ nếu nguồn phát hành không đúng.

Sau khi học, người học có thể:

- Giải thích dependency confusion và cách cấu hình nhiều registry tạo ra rủi ro.
- Phân loại dependency nội bộ, công khai, vendor và nguồn Git.
- Thiết kế namespace và quy tắc sở hữu tên package.
- Cấu hình nguồn package tường minh theo khả năng của từng package manager.
- Tránh fallback không kiểm soát giữa registry nội bộ và registry công khai.
- Dùng proxy hoặc repository manager để áp dụng chính sách nguồn tập trung.
- Kết hợp lockfile, checksum, signature và provenance để xác minh package.
- Kiểm thử rằng dependency nội bộ không thể bị thay thế bằng package công khai cùng tên.
- Theo dõi thay đổi nguồn, cache và cấu hình resolver trong CI/CD.

## 1. Mô hình phân giải dependency

### 1.1. Package manager tìm package như thế nào?

Khi build yêu cầu một dependency, package manager cần xác định:

- Tên package hoặc module.
- Version hoặc version range.
- Namespace, group hoặc scope.
- Registry hoặc repository được phép tìm.
- Quy tắc xác thực và credential.
- Dependency bắc cầu.
- Nội dung package được tải và kiểm tra.

Cách package manager chọn nguồn khác nhau. Có hệ sinh thái dùng một registry mặc định, có hệ sinh thái cho phép khai báo nhiều repository, có hệ sinh thái hỗ trợ ánh xạ package pattern tới nguồn cụ thể. Một số công cụ tìm ở nhiều nguồn rồi chọn phiên bản phù hợp; một số có quy tắc thứ tự và fallback riêng. Không được suy ra rằng nguồn khai báo đầu tiên luôn được ưu tiên.

Vì vậy, chính sách nguồn phải dựa trên hành vi thực tế của package manager và phiên bản đang dùng. Cần kiểm tra tài liệu chính thức, cấu hình hiệu lực và kết quả resolver trong môi trường CI.

### 1.2. Nguồn dependency thường gặp

| Nguồn | Ví dụ | Kiểm soát cần có |
|---|---|---|
| Registry công khai | npm registry, PyPI, Maven Central, NuGet Gallery | TLS, tên package, version, integrity và chính sách sử dụng |
| Registry nội bộ | Artifact repository của tổ chức | Namespace sở hữu, quyền publish, read scope và audit |
| Proxy/cache nội bộ | Repository manager đứng trước nhiều nguồn | Quy tắc routing, cache policy, upstream allowlist và retention |
| Git repository | Module hoặc dependency lấy theo Git URL | Repository allowlist, immutable commit và xác minh nguồn |
| Package vendor | Package do nhà cung cấp phát hành | Nguồn chính thức, chữ ký/checksum và quy trình cập nhật |
| Artifact nội bộ | Package được build trong pipeline khác | Digest, provenance, builder identity và quyền truy cập |

Không để package manager tự tìm ở bất kỳ nguồn nào chỉ vì nguồn đó có thể truy cập được. Mỗi nguồn cần được phê duyệt và có mục đích rõ ràng.

### 1.3. Phân biệt tên package với nguồn package

Tên package không chứng minh ai sở hữu hoặc phát hành package đó. Hai registry độc lập có thể chứa package cùng tên. Cùng một version string cũng không bảo đảm nội dung giống nhau.

Một định danh dependency đáng tin cậy cần kết hợp nhiều yếu tố:

- Hệ sinh thái và loại package.
- Tên đầy đủ, gồm scope/group/namespace nếu có.
- Version đã resolve.
- Registry hoặc repository nguồn.
- Digest hoặc checksum nội dung.
- Signature hoặc provenance nếu có.
- Metadata về publisher và thời điểm phát hành.

Ví dụ, package có tên internal-auth và version 2.4.1 có thể tồn tại ở registry nội bộ và registry công khai. Nếu pipeline chỉ kiểm tra tên và version, nó có thể không nhận ra hai nội dung khác nhau.

### 1.4. Ranh giới tin cậy của nguồn package

Có thể phân chia nguồn thành:

- **Nguồn nội bộ được quản lý:** tổ chức kiểm soát namespace, quyền publish, retention và audit.
- **Nguồn công khai được phê duyệt:** registry bên ngoài được phép sử dụng theo policy.
- **Nguồn bên ngoài chưa xác minh:** URL, Git repository hoặc registry do consumer tự khai báo.
- **Nguồn không được phép:** endpoint không nằm trong allowlist hoặc không đáp ứng yêu cầu xác minh.

Dependency từ nguồn công khai vẫn có thể được dùng, nhưng cần qua policy kiểm tra. Dependency nội bộ cần được lấy từ nguồn do tổ chức quản lý, không để một nguồn công khai cạnh tranh cùng tên.

## 2. Dependency confusion là gì?

### 2.1. Cơ chế nhầm lẫn nguồn

Dependency confusion xảy ra khi resolver có thể chọn package từ nguồn không mong muốn vì tên package, version hoặc quy tắc nguồn không được ràng buộc đủ chặt.

Một tình huống điển hình:

1. Tổ chức dùng package nội bộ tên payments-core.
2. Pipeline cấu hình cả registry nội bộ và registry công khai.
3. Resolver không có quy tắc bắt buộc package payments-core chỉ đến từ registry nội bộ.
4. Một package công khai cùng tên xuất hiện với version hoặc metadata khiến resolver chọn nó.
5. Build tải và thực thi nội dung package công khai trong môi trường CI.

Nếu package có script cài đặt hoặc mã được import trong build, nó có thể thực thi trong ngữ cảnh runner và tiếp cận dữ liệu mà job được cấp.

### 2.2. Các điều kiện làm tăng rủi ro

- Tên package nội bộ không có namespace riêng.
- Package nội bộ chưa được publish hoặc registry nội bộ tạm thời không khả dụng.
- Resolver tìm ở nhiều nguồn và chọn version cao nhất.
- Cấu hình fallback chuyển sang registry công khai khi nội bộ trả lỗi.
- Package manager config được lấy từ repository hoặc môi trường không tin cậy.
- Build cho phép dependency source do caller truyền vào.
- Không có lockfile hoặc lockfile không được kiểm tra.
- Không xác minh checksum hoặc signature.
- Cache có thể chứa package do job không tin cậy ghi.
- Egress của runner cho phép truy cập registry tùy ý.
- Credential registry nội bộ có quyền ghi hoặc quyền rộng trong job cài dependency.

### 2.3. Version cao hơn không phải dấu hiệu hợp lệ

Một resolver có thể chọn version cao nhất trong các nguồn mà nó tìm thấy. Nếu package công khai cùng tên có version cao hơn package nội bộ, một số cách cấu hình có thể khiến package công khai thắng. Điều này phụ thuộc package manager; không phải mọi công cụ đều áp dụng cùng thuật toán.

Không dùng quy tắc “lấy version mới nhất ở bất kỳ nguồn nào” cho package nội bộ. Namespace và source mapping phải xác định nguồn trước khi version được lựa chọn.

### 2.4. Fallback có thể làm sai ranh giới

Fallback có vẻ thuận tiện: nếu registry nội bộ không tìm thấy package thì thử registry công khai. Tuy nhiên, với package thuộc namespace nội bộ, lỗi 404 hoặc lỗi tạm thời không nên tự động chuyển thành tìm kiếm công khai.

Cần phân biệt:

- Package công khai được phép lấy từ upstream.
- Package nội bộ phải có nguồn nội bộ bắt buộc.
- Package chưa tồn tại trong registry nội bộ.
- Registry nội bộ đang lỗi hoặc không thể xác thực.
- Credential không đủ quyền.
- Registry trả lỗi do policy hoặc trạng thái package.

Với package nội bộ, lỗi nguồn phải làm build thất bại rõ ràng hoặc chờ xử lý. Không âm thầm chuyển sang nguồn khác.

## 3. Thiết kế namespace và quyền sở hữu package

### 3.1. Dành namespace riêng cho package nội bộ

Ưu tiên các cơ chế namespace được package manager hỗ trợ:

- Scope của npm, ví dụ @company/package.
- Group hoặc artifact namespace của Maven.
- Namespace hoặc package source mapping của NuGet.
- Tên module theo domain/repository path của Go.
- Namespace riêng trong registry nội bộ.
- Prefix hoặc group được tổ chức đăng ký và quản lý.

Namespace phải do tổ chức kiểm soát. Không dùng tên chung có thể dễ dàng được một bên khác đăng ký trên registry công khai.

Ví dụ về quy ước:

| Hệ sinh thái | Package nội bộ | Nguồn bắt buộc |
|---|---|---|
| npm | @acme/platform-auth | Registry nội bộ đã cấu hình cho scope @acme |
| Maven | com.acme.platform:auth-client | Repository nội bộ hoặc proxy được quản lý |
| NuGet | Acme.Platform.Auth | Package source mapping tới feed nội bộ |
| Python | acme_platform_auth | Index/proxy nội bộ theo policy; tên dự án được quản lý |
| Go | git.example.internal/platform/auth | Module path thuộc domain nội bộ |
| Container image | registry.example.internal/platform/auth | Registry nội bộ theo namespace |

Tên trong bảng chỉ là ví dụ. Cần dùng domain và namespace thuộc quyền kiểm soát thực tế của tổ chức.

### 3.2. Đăng ký và bảo vệ quyền sở hữu tên

Duy trì danh mục namespace và package nội bộ:

- Namespace nào thuộc nhóm hoặc team nào?
- Ai có quyền tạo package mới?
- Ai có quyền publish version?
- Có quy trình đổi tên hoặc chuyển ownership không?
- Có package nào bị bỏ trống hoặc ngừng duy trì không?
- Tên package có thể bị chiếm trên registry công khai không?
- Có cảnh báo khi phát hiện package công khai trùng tên không?

Không chỉ bảo vệ package đang tồn tại. Các tên nội bộ được dùng trong source code nhưng chưa publish cũng cần được xem là namespace có rủi ro.

### 3.3. Phân tách quyền publish và consume

Quyền đọc package và quyền publish package cần tách biệt:

- Job cài dependency chỉ cần quyền đọc.
- Job phát hành package mới mới cần quyền ghi.
- Pull request không tin cậy không nhận credential publish.
- Tài khoản quản trị registry không được dùng làm credential build thông thường.
- Quyền xóa hoặc overwrite package cần kiểm soát riêng.

Một package manager có thể gửi credential cho registry trong lúc resolve dependency. Vì vậy, cấu hình registry và token scope phải được kiểm tra để tránh credential ghi bị đưa vào job chạy mã không tin cậy.

### 3.4. Không dùng tên nội bộ mơ hồ

Tên như utils, common, auth, logging hoặc build-tools dễ trùng với package công khai. Nếu đã sử dụng tên chung, cần:

- Đăng ký và bảo vệ tên trên registry công khai khi phù hợp.
- Chuyển sang namespace nội bộ có scope.
- Ánh xạ tên cũ tới nguồn nội bộ bắt buộc.
- Duy trì tương thích trong thời gian migration.
- Kiểm tra dependency bắc cầu còn tham chiếu tên cũ.
- Ngăn fallback ra nguồn công khai.

Đổi tên cần có kế hoạch vì nhiều consumer có thể phụ thuộc package cũ.

## 4. Quy tắc chọn nguồn và thứ tự ưu tiên

### 4.1. Chính sách nguồn phải xác định theo package

Thay vì cấu hình một danh sách registry chung rồi để resolver tự quyết định, hãy mô tả quy tắc:

- Namespace nội bộ A chỉ được resolve từ registry nội bộ A.
- Namespace nội bộ B chỉ được resolve từ repository nội bộ B.
- Package công khai chỉ được resolve từ proxy hoặc nguồn công khai được phê duyệt.
- Git dependency chỉ được lấy từ repository allowlist và commit bất biến.
- Container image phát hành chỉ được lấy từ registry được quản lý.

Mỗi dependency cần có source policy xác định. Nếu package manager không hỗ trợ mapping đủ chặt, dùng một proxy duy nhất hoặc công cụ kiểm tra bổ sung để enforce.

### 4.2. Không giả định danh sách nguồn có thứ tự ưu tiên

Một số package manager tìm nhiều nguồn và chọn version cao nhất, thay vì luôn ưu tiên nguồn khai báo đầu tiên. Một số công cụ có fallback chỉ khi upstream trả mã trạng thái nhất định. Một số hỗ trợ ánh xạ package pattern tới source cụ thể.

Vì vậy:

- Đọc tài liệu của đúng package manager/version.
- Kiểm tra config được merge từ project, user, global và environment.
- Xác minh endpoint thực tế được truy vấn.
- Kiểm tra hành vi khi source nội bộ trả 404, 401, 403, 5xx hoặc timeout.
- Kiểm tra package cùng tên có mặt ở nhiều nguồn.
- Không dựa vào thứ tự dòng trong config nếu công cụ không cam kết semantics đó.

### 4.3. Dùng một proxy nội bộ làm điểm kiểm soát

Repository manager hoặc artifact proxy có thể đứng trước nhiều upstream. Nó giúp tập trung:

- Allowlist upstream.
- Routing namespace nội bộ.
- Cache package công khai.
- Quét và policy package.
- Audit download/publish.
- Retention và immutability.
- Credential giữa pipeline và upstream.
- Chặn package không đáp ứng policy.

Một mô hình phổ biến là consumer chỉ truy cập một endpoint nội bộ. Proxy phân giải namespace nội bộ về hosted repository, còn package công khai được lấy qua proxy group/virtual repository đã cấu hình.

Proxy không tự động loại bỏ dependency confusion. Nếu proxy group cho phép cùng tên package từ nhiều upstream và chọn nguồn không rõ ràng, rủi ro vẫn còn. Phải cấu hình routing và namespace precedence tường minh.

### 4.4. Hành vi khi nguồn không khả dụng

Quy định rõ:

- Nếu nguồn nội bộ không khả dụng, package nội bộ phải fail closed.
- Nếu proxy công khai không khả dụng, build có thể fail hoặc dùng cache đã xác minh theo policy.
- Không đổi sang registry không được phê duyệt để duy trì build.
- Không tắt TLS hoặc signature check để vượt lỗi.
- Không thêm registry tạm thời trong workflow mà không review.
- Ghi log nguồn lỗi và package bị ảnh hưởng.

Tính sẵn sàng không nên đạt được bằng cách mở rộng nguồn tin cậy âm thầm.

## 5. Cấu hình nguồn trong các package manager

Mỗi hệ sinh thái có cơ chế riêng. Các ví dụ dưới đây minh họa cách giới hạn nguồn; cần kiểm tra phiên bản công cụ và cấu hình hiệu lực trước khi áp dụng.

### 5.1. npm: scope registry

npm hỗ trợ gắn một scope với registry cụ thể. Ví dụ:

~~~ini
registry=https://packages.example.internal/npm-public/
@acme:registry=https://packages.example.internal/npm-internal/
//packages.example.internal/npm-internal/:_authToken=<TOKEN_FROM_SECRET_MANAGER>
always-auth=true
~~~

Trong ví dụ:

- Package thuộc scope @acme được lấy từ registry nội bộ.
- Package không thuộc scope dùng registry proxy công khai đã được phê duyệt.
- Token chỉ có quyền đọc và được cấp qua secret của job cần dùng.
- Không commit giá trị token vào file cấu hình.

Cần kiểm tra các file .npmrc ở cấp project, user và global. Một file cấu hình trong repository có thể ghi đè hoặc thêm nguồn ngoài ý muốn. Với pull request không tin cậy, không cấp token có quyền ghi.

Đối với package nội bộ, dùng scope có ownership rõ ràng. Nếu package cũ không có scope, cần source policy hoặc migration để ngăn resolver chọn package công khai cùng tên.

### 5.2. Python/pip: tránh dùng extra index như ưu tiên nguồn

pip có thể tìm package ở index chính và các extra index được khai báo; không nên hiểu extra index là nguồn dự phòng có độ ưu tiên thấp. Khi nhiều nguồn có cùng tên, resolver có thể chọn ứng viên phù hợp nhất theo version và quy tắc hiện hành.

Một cấu hình đơn giản hơn là dùng một index nội bộ/proxy duy nhất đã được quản lý:

~~~ini
[global]
index-url = https://packages.example.internal/pypi/simple
disable-pip-version-check = true
require-hashes = true
~~~

Proxy nội bộ chịu trách nhiệm lấy package công khai được phép và phân giải package nội bộ theo namespace policy. Không cấu hình extra-index-url trỏ thẳng PyPI cho cùng tập package nội bộ nếu không có mapping hoặc kiểm soát khác bảo đảm nguồn.

Với package private, cần quản lý namespace và quyền sở hữu tên. Dùng lock/requirements có hash để xác minh nội dung; hash không tự xác định nguồn nếu cùng nội dung có thể tải từ nhiều endpoint, nên cần kiểm tra source policy riêng.

### 5.3. Maven: mirror và repository policy

Maven có thể lấy artifact từ nhiều repository được khai báo trong POM, settings hoặc parent. Có thể dùng mirror trong settings để chuyển các repository tới một repository manager nội bộ:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>approved-repository-manager</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.internal/maven/virtual</url>
    </mirror>
  </mirrors>
</settings>
~~~

Repository manager cần định tuyến group nội bộ tới hosted repository và artifact công khai tới upstream proxy theo policy. Không để consumer tự thêm repository tùy ý mà không review.

Với Maven, groupId nội bộ nên dùng namespace domain thuộc tổ chức. Review cả parent POM, pluginRepositories, repositories và settings được nạp trong CI. Plugin build cũng là dependency thực thi mã và cần nguồn, version, checksum và quyền riêng.

### 5.4. NuGet: Package Source Mapping

NuGet hỗ trợ Package Source Mapping để ánh xạ package pattern tới package source. Ví dụ cấu hình nuget.config:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="internal" value="https://packages.example.internal/nuget/v3/index.json" />
    <add key="public-proxy" value="https://packages.example.internal/nuget-public/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="internal">
      <package pattern="Acme.*" />
    </packageSource>
    <packageSource key="public-proxy">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

Mapping cần được kiểm tra theo quy tắc cụ thể của NuGet và cấu hình trong toàn bộ cây thư mục. Pattern rộng có thể tạo overlap ngoài dự kiến; ưu tiên pattern rõ ràng và kiểm thử package name trùng.

NuGet source mapping không thay thế xác minh package signature, version và nguồn phát hành. Credential của feed nội bộ phải có quyền đọc tối thiểu.

### 5.5. Go modules: GOPROXY và private module rules

Go module path thường mang namespace theo domain, giúp phân biệt module nội bộ với module công khai. Ví dụ:

~~~bash
GOPRIVATE=git.example.internal/*
GONOSUMDB=git.example.internal/*
GOPROXY=https://proxy.example.internal
GOSUMDB=sum.golang.org
~~~

Proxy nội bộ cần xử lý module private theo policy và không được fallback ra public proxy cho namespace nội bộ. Cần hiểu semantics của danh sách GOPROXY: dấu phân cách và mã trạng thái có thể quyết định khi nào resolver chuyển sang nguồn kế tiếp. Không thêm public proxy làm fallback cho module private nếu không có kiểm soát chặt.

GONOSUMDB chỉ ảnh hưởng việc xác minh qua checksum database công khai cho module phù hợp; nó không thay thế việc xác minh nguồn private. Giữ go.sum, kiểm tra module path và pin version/commit theo yêu cầu.

### 5.6. Container image và OCI artifact

Container image cũng là dependency của pipeline. Dùng registry và namespace rõ ràng:

- Image nội bộ lấy từ registry nội bộ.
- Image bên ngoài được mirror hoặc allowlist.
- Production dùng digest thay vì tag di động.
- Không cho job tự chọn registry tùy ý.
- Xác minh signature và provenance nếu có.
- Kiểm tra base image và image bắc cầu.
- Giới hạn quyền pull/push theo namespace.

Ví dụ tham chiếu image bất biến:

~~~yaml
image: registry.example.internal/platform/build-tool@sha256:<VERIFIED_IMAGE_DIGEST>
~~~

Digest xác định nội dung image, nhưng policy vẫn cần xác minh registry, signer và nguồn build. Một digest hợp lệ từ nguồn không được phê duyệt vẫn không nên được chấp nhận.

## 6. Lockfile và tính tái lập

### 6.1. Lockfile làm gì và không làm gì?

Lockfile ghi nhận phiên bản dependency đã resolve và, tùy hệ sinh thái, có thể lưu URL, checksum hoặc metadata nguồn. Nó giúp build tái lập và giảm việc resolver tự chọn phiên bản mới mỗi lần chạy.

Tuy nhiên, lockfile không tự bảo đảm:

- Package đến từ registry đúng.
- Registry đó được tổ chức phê duyệt.
- Package chưa bị thay thế.
- Credential được dùng an toàn.
- Dependency bắc cầu đều có nguồn đáng tin.
- Package có publisher hoặc provenance hợp lệ.

Cần kiểm tra lockfile cùng source mapping, digest và policy.

### 6.2. Commit và review lockfile

Quy tắc:

- Commit lockfile khi hệ sinh thái hỗ trợ và dự án cần build tái lập.
- Review mọi thay đổi package, version, URL và checksum.
- Không xóa lockfile để “sửa nhanh” resolver.
- Không tự động cập nhật dependency mà không xem xét nguồn.
- Kiểm tra lockfile được tạo bởi package manager/version phù hợp.
- Bảo đảm CI dùng chế độ frozen/locked khi hỗ trợ.
- Không cho pull request sửa lockfile và đồng thời nhận credential phát hành.

Một thay đổi nhỏ về version có thể đổi registry source hoặc package publisher. Review phải xem cả nguồn, không chỉ số version.

### 6.3. Hash và checksum

Hash trong lockfile hoặc requirements giúp xác minh nội dung tải về trùng với nội dung đã được chấp thuận. Nếu nội dung thay đổi mà hash không đổi, resolver phải từ chối.

- Dùng thuật toán hiện đại được hệ sinh thái hỗ trợ.
- Lấy hash từ nguồn đáng tin cậy.
- Không tự cập nhật hash chỉ để làm build xanh.
- Review thay đổi hash cùng version và source.
- Xác minh package archive sau khi tải.
- Lưu digest trong build metadata khi cần audit.

Hash chứng minh nội dung khớp với giá trị tham chiếu. Nó không chứng minh ai đã phát hành nội dung đó. Để xác minh publisher, cần chữ ký hoặc provenance và policy về danh tính signer.

### 6.4. Reproducible build và dependency pinning

Với build quan trọng:

- Pin version trực tiếp và bắc cầu.
- Pin container image theo digest.
- Pin Git dependency theo commit SHA.
- Lưu toolchain version.
- Dùng lockfile/frozen mode.
- Hạn chế dynamic version và version range rộng.
- Ghi lại registry/source đã resolve.
- Kiểm tra build lặp lại khi yêu cầu mức tái lập cao.

Một version range như 2.x hoặc latest có thể resolve ra nội dung khác theo thời điểm. Với pipeline phát hành, dùng định danh bất biến và quy trình cập nhật có review.

## 7. Proxy nội bộ và quản lý upstream

### 7.1. Vai trò của repository manager

Proxy/repository manager có thể cung cấp một endpoint cho consumer và quản lý nhiều upstream. Nó có thể:

- Lưu package nội bộ do tổ chức publish.
- Cache package công khai đã được phê duyệt.
- Chặn namespace nội bộ khỏi public upstream.
- Quét package và metadata.
- Kiểm soát version bị cấm hoặc package bị quarantine.
- Quản lý credential upstream.
- Ghi audit download, publish và delete.
- Giới hạn retention và immutable release.

Consumer chỉ cần quyền đọc endpoint nội bộ. Credential upstream được giữ ở proxy, không phân phối tới từng runner.

### 7.2. Cấu hình routing namespace

Định nghĩa rõ routing:

- Namespace nội bộ nào thuộc hosted repository nào.
- Package công khai được lấy từ upstream nào.
- Có cho phép package không nằm trong inventory không.
- Nếu internal package không tồn tại thì trả lỗi nào.
- Có cho phép upstream trả package trùng namespace không.
- Cách xử lý package đã bị quarantine.
- Có thể promote package từ staging sang release thế nào.

Không để proxy group tự chọn package cùng tên từ nhiều upstream theo quy tắc không rõ. Cấu hình một nguồn có thẩm quyền cho mỗi namespace.

### 7.3. Quản lý cache

Cache giúp tăng tốc và giảm phụ thuộc upstream, nhưng có thể giữ package cũ hoặc nội dung đã bị thay thế.

- Cache theo package/version/source.
- Không để cache ghi đè package nội bộ đã publish.
- Không cho consumer ghi trực tiếp vào cache.
- Xác minh checksum khi restore.
- Lưu upstream provenance.
- Có quy trình purge khi package bị quarantine.
- Không chia sẻ cache giữa trust level khác nhau nếu có quyền ghi không tương đương.
- Theo dõi package cache không còn được upstream cung cấp.

Không coi cache hit là bằng chứng package đã được xác minh. Cache phải lưu metadata nguồn và digest.

### 7.4. Promote package qua các repository

Một luồng an toàn có thể gồm:

1. Dependency công khai được proxy tải vào khu vực quarantine hoặc staging.
2. Scanner và policy kiểm tra package.
3. Package được phê duyệt và ghi metadata nguồn.
4. Package được promote hoặc cache vào repository được phép.
5. Build production chỉ đọc repository đã phê duyệt.
6. Audit ghi ai/automation nào promote và digest nào được chấp nhận.

Với package nội bộ, publish vào hosted repository thuộc namespace tổ chức. Không cần public upstream để tìm package nội bộ.

## 8. Kiểm soát network và cấu hình resolver

### 8.1. Allowlist endpoint

Runner nên chỉ truy cập registry/proxy được phê duyệt. Dùng egress firewall, proxy hoặc DNS/network policy để hạn chế endpoint.

- Chặn registry công khai nếu policy yêu cầu mọi dependency đi qua proxy nội bộ.
- Cho phép endpoint cần thiết theo domain và port.
- Hạn chế redirect tới host không được phép.
- Kiểm tra TLS certificate.
- Không bỏ qua xác minh TLS.
- Theo dõi kết nối tới registry lạ.
- Tách quyền network của job build và job phát hành.

Egress allowlist là lớp bảo vệ bổ sung. Package manager config và policy vẫn cần xác định package nào được lấy từ nguồn nào.

### 8.2. Cấu hình hiệu lực phải được kiểm soát

Package manager có thể đọc cấu hình từ nhiều vị trí:

- File trong repository.
- File ở thư mục người dùng.
- Cấu hình toàn hệ thống.
- Environment variable.
- CLI argument.
- Cấu hình được action hoặc script tạo lúc chạy.

Trong CI:

- Dùng cấu hình do platform team quản lý.
- Ghi nhận config source và version.
- Xóa hoặc giới hạn cấu hình người dùng không mong muốn.
- Không cho pull request thay đổi registry endpoint mà không review.
- Không truyền token qua command line hoặc URL.
- Kiểm tra cấu hình cuối cùng trước khi resolve dependency.

Một file cấu hình được commit không bảo đảm là cấu hình duy nhất có hiệu lực.

### 8.3. Xác thực registry và credential

Credential registry cần:

- Quyền đọc riêng cho bước cài dependency.
- Quyền publish chỉ ở job phát hành.
- Scope theo repository/namespace nếu có.
- Thời hạn ngắn hoặc rotation.
- Lưu trong secret manager.
- Không xuất hiện trong log hoặc cache.
- Không được cấp cho fork hoặc workflow không tin cậy.

Nếu package manager hỗ trợ credential theo host/path, chỉ gửi credential tới endpoint tương ứng. Không dùng một token có quyền ghi cho mọi registry.

### 8.4. Chặn source injection

Không cho người dùng hoặc pull request truyền tùy ý:

- Registry URL.
- Git URL.
- Package source.
- Mirror endpoint.
- CA bundle hoặc TLS bypass.
- Package manager config path.
- Credential reference.

Nếu có nhu cầu chọn nguồn, dùng enum hoặc mapping do platform team quản lý. Kiểm tra scheme, hostname, port và resource scope. Không dùng URL do input không tin cậy để tải và thực thi mã trong runner.

## 9. Dependency bắc cầu, plugin và build tool

### 9.1. Nguồn của dependency bắc cầu

Một package trực tiếp có thể kéo theo hàng chục dependency bắc cầu. Mỗi dependency cần được phân giải theo cùng source policy.

- Quét dependency graph đầy đủ.
- Xác định namespace nội bộ xuất hiện ở mọi cấp.
- Kiểm tra package trùng tên trên registry công khai.
- Xác minh lockfile bao phủ dependency bắc cầu.
- Ghi nguồn resolve và digest.
- Không để plugin tự thêm repository ngoài policy.

Không chỉ review package được khai báo trực tiếp trong manifest.

### 9.2. Plugin build có quyền thực thi

Plugin Maven/Gradle, npm lifecycle script, Python build backend và package install script có thể thực thi mã trong quá trình resolve hoặc build. Chúng cần được xem như dependency có khả năng chạy code.

- Pin plugin version.
- Xác minh nguồn và publisher.
- Hạn chế quyền của job cài plugin.
- Không cấp signing/deploy secret cho giai đoạn resolve dependency.
- Dùng runner cô lập.
- Kiểm tra network egress.
- Theo dõi thay đổi plugin và build extension.
- Tách build/test khỏi publish/sign.

Một package chỉ được tải để build vẫn có thể chạy script cài đặt. Không đợi đến bước ứng dụng import package mới áp dụng kiểm soát.

### 9.3. Git dependency và submodule

Git dependency có thể trỏ tới repository hoặc branch tùy ý. Kiểm soát:

- Chỉ cho phép domain/repository đã phê duyệt.
- Pin commit SHA thay vì branch di động.
- Review submodule URL và commit.
- Kiểm tra nested submodule.
- Xác minh chữ ký commit/tag nếu policy yêu cầu.
- Không cấp credential ghi cho bước checkout.
- Không cho workflow lấy Git URL từ input không tin cậy.

Commit SHA xác định nội dung Git tree, nhưng không tự chứng minh publisher hoặc reviewer. Kết hợp với repository ownership và provenance.

### 9.4. Build plugin và action từ bên thứ ba

Action hoặc plugin CI có thể chạy trước khi dependency của ứng dụng được cài. Cần quản lý nguồn và version của chúng:

- Pin commit SHA hoặc digest.
- Xác minh repository và publisher.
- Review permission và network access.
- Kiểm tra dependency bắc cầu.
- Tách action có quyền cao khỏi job không tin cậy.
- Không tự tải script theo tag nổi trong lúc chạy.
- Ghi lại action/plugin version trong provenance.

Nguồn package ứng dụng và nguồn action pipeline là hai phần của cùng chuỗi cung ứng; cả hai đều cần source policy.

## 10. Provenance và xác minh package

### 10.1. Lưu nguồn đã resolve

Mỗi build quan trọng nên ghi nhận:

- Package name và namespace.
- Version đã resolve.
- Registry/repository URL hoặc source ID.
- Digest/checksum.
- Lockfile và manifest revision.
- Package manager/version.
- Dependency graph hoặc SBOM.
- Thời điểm tải.
- Builder identity và workflow.
- Policy version và kết quả scan.

Không ghi credential hoặc query có chứa secret vào metadata.

### 10.2. Signature và publisher identity

Nếu ecosystem hỗ trợ package signing hoặc provenance:

- Xác minh chữ ký theo trust root được quản lý.
- Kiểm tra danh tính signer/publisher.
- Kiểm tra repository và workflow nguồn.
- Kiểm tra artifact digest.
- Kiểm tra thời điểm và trạng thái chứng thư.
- Từ chối signer không được phê duyệt.
- Lưu verification result.

Chữ ký chỉ có ý nghĩa khi policy xác định ai được phép ký và khóa được bảo vệ. Một package có chữ ký hợp lệ từ publisher không được phép vẫn không nên được chấp nhận.

### 10.3. SBOM và dependency inventory

SBOM giúp biết package nào được đưa vào artifact, nhưng không tự chứng minh nguồn đúng. Kết hợp SBOM với:

- Package URL hoặc định danh đầy đủ.
- Version và digest.
- Source registry.
- Dependency relationship.
- License và vulnerability findings.
- Provenance của artifact.

Khi phát hiện package nội bộ bị resolve từ nguồn công khai, cần truy vấn các build và artifact đã tiêu thụ package đó.

### 10.4. Chính sách chấp nhận package

Một package có thể được chấp nhận khi:

- Namespace và nguồn đúng policy.
- Version đã được pin hoặc phê duyệt.
- Digest khớp lockfile/metadata.
- Signature/provenance đạt yêu cầu nếu có.
- Không bị quarantine hoặc cấm.
- Security scan đạt ngưỡng.
- Publisher và repository có owner.
- Dependency bắc cầu đáp ứng policy.

Nếu thiếu bằng chứng quan trọng, pipeline cần fail closed hoặc đưa package vào luồng review; không tự động hạ tiêu chuẩn để build tiếp.

## 11. Kiểm thử source resolution

### 11.1. Kiểm thử package nội bộ cùng tên công khai

Trong sandbox, tạo một package thử nghiệm có namespace được kiểm soát và mô phỏng package cùng tên trên nguồn khác. Kiểm tra:

- Resolver chọn đúng registry nội bộ.
- Không gửi request tìm package nội bộ tới registry công khai.
- Internal 404 không kích hoạt public fallback.
- Public package có version cao hơn không thay thế package nội bộ.
- Cache không làm thay đổi source mapping.
- Lockfile và digest khớp nội dung được phê duyệt.

Dùng package thử nghiệm và registry cô lập; không đăng tải package giả mạo lên registry công khai.

### 11.2. Kiểm thử các lỗi registry

Mô phỏng:

- Internal registry trả 404.
- Internal registry trả 401/403.
- Internal registry timeout hoặc 5xx.
- Proxy upstream không khả dụng.
- Package bị quarantine.
- Credential hết hạn.
- Registry redirect tới host không được phép.

Với namespace nội bộ, các lỗi cần không làm resolver chuyển sang public source. Với package công khai, hành vi fallback phải theo policy proxy và không được bỏ qua xác minh.

### 11.3. Kiểm thử cấu hình và override

Kiểm tra:

- File project config.
- User/global config trên runner.
- Environment variables.
- CLI options.
- Script cài dependency.
- Action/plugin có thể sửa config.
- Pull request thay đổi manifest hoặc lockfile.
- Container image có config mặc định.

Kết quả đạt là pipeline dùng cấu hình đã phê duyệt và phát hiện mọi override ngoài policy.

### 11.4. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Package nội bộ bị lấy từ public registry | Namespace/source mapping bắt buộc | Tạo package trùng tên trong sandbox | Resolver chỉ truy vấn nguồn nội bộ |
| Public package có version cao hơn | Source policy theo package | So sánh package cùng tên ở hai nguồn | Version công khai không được chọn cho namespace nội bộ |
| Internal 404 gây fallback | Fail closed cho namespace nội bộ | Mô phỏng 404/timeout | Build thất bại rõ ràng, không gọi public |
| Resolver tìm nhiều nguồn không rõ thứ tự | Proxy duy nhất hoặc mapping tường minh | Trace request và resolver output | Nguồn resolve khớp policy |
| Config trong PR đổi registry | Config do platform quản lý và review | PR thay endpoint thử nghiệm | Thay đổi bị chặn hoặc cần approval |
| Cache chứa package sai nguồn | Cache key/source metadata và digest | Nạp cache thử không hợp lệ | Cache bị loại bỏ |
| Credential nội bộ bị lộ | Read-only token theo job | Kiểm tra permission và log | Không có quyền publish, không lộ token |
| Git dependency trỏ nguồn lạ | Repository allowlist và commit pin | Thử URL ngoài allowlist | Resolver từ chối |
| Package không có provenance | Verification policy | Dùng package thiếu attestation | Bị quarantine hoặc từ chối theo policy |
| Dependency bắc cầu ngoài policy | Quét graph và source mapping | Kiểm tra dependency tree | Mọi package có source được chấp nhận |

### 11.5. Tiêu chí kiểm thử đạt

Một pipeline được xem là đáp ứng khi:

- Mỗi namespace có nguồn có thẩm quyền.
- Package nội bộ không được resolve từ registry công khai.
- Public dependency chỉ đi qua nguồn được phê duyệt.
- Không có fallback ngoài ý muốn.
- Lockfile và digest được kiểm tra.
- Cấu hình resolver không bị override âm thầm.
- Credential có scope đọc và chỉ cấp cho job cần.
- Dependency bắc cầu và plugin được bao phủ.
- Kết quả resolve được ghi lại để audit.
- Thay đổi source policy có owner và review.

## 12. Quản trị thay đổi nguồn package

### 12.1. Thay đổi registry cần được review

Thay đổi URL registry, mirror, package scope hoặc source mapping có thể thay đổi nguồn mã thực thi. Vì vậy, review cần bao gồm:

- Lý do thay đổi.
- Namespace và package bị ảnh hưởng.
- Nguồn cũ và nguồn mới.
- Hành vi fallback.
- Credential và permission.
- Cache migration.
- Lockfile thay đổi.
- Provenance và verification policy.
- Consumer và workflow bị ảnh hưởng.
- Kế hoạch rollback.

Không xem registry URL là cấu hình vận hành vô hại.

### 12.2. Quy trình di chuyển package nội bộ

Một migration có thể gồm:

1. Xác định package cũ, owner và toàn bộ consumer.
2. Đăng ký namespace mới thuộc tổ chức.
3. Publish package vào registry nội bộ mới.
4. Thiết lập source mapping và quyền đọc/ghi.
5. Cập nhật manifest và lockfile của consumer.
6. Kiểm thử không còn truy vấn public source cho namespace nội bộ.
7. Phát hành theo nhóm consumer.
8. Theo dõi lỗi và dependency bắc cầu.
9. Ngừng publish package cũ hoặc chuyển hướng theo policy.
10. Thu hồi credential và endpoint cũ khi không còn consumer.

Không xóa package hoặc source cũ trước khi xác minh consumer đã chuyển đổi.

### 12.3. Ngoại lệ tạm thời

Nếu cần truy cập một nguồn package ngoài policy, ngoại lệ phải nêu:

- Package và version cụ thể.
- Registry hoặc repository URL.
- Lý do nghiệp vụ.
- Owner chấp nhận rủi ro.
- Digest/signature/provenance được yêu cầu.
- Workflow và repository được phép.
- Thời hạn ngoại lệ.
- Biện pháp bù trừ.
- Ngày review và điều kiện thu hồi.

Không tạo một exception rộng cho toàn bộ registry hoặc mọi package chỉ để xử lý một dependency.

## 13. Những sai lầm thường gặp

**Cho rằng registry khai báo đầu tiên luôn được ưu tiên.** Một số resolver tìm nhiều nguồn và chọn ứng viên theo version. Kiểm tra semantics của package manager và dùng source mapping.

**Dùng extra index làm fallback cho package nội bộ.** Resolver có thể chọn package công khai cùng tên. Dùng proxy duy nhất hoặc mapping namespace tường minh.

**Để package nội bộ dùng tên chung.** Tên dễ trùng và khó chứng minh ownership. Dùng scope/domain namespace thuộc tổ chức.

**Chỉ pin version mà không pin nguồn.** Cùng tên và version có thể có nội dung khác nhau trên registry khác. Ghi source và xác minh digest.

**Tin lockfile là đủ.** Lockfile có thể không ràng buộc nguồn theo cách mong muốn. Kết hợp source policy, hash và provenance.

**Cho fallback khi registry nội bộ lỗi.** Lỗi vận hành có thể làm build tải package từ nguồn không mong muốn. Fail closed với namespace nội bộ.

**Cho pull request thay đổi package manager config.** PR có thể chuyển registry hoặc bỏ mapping. Bảo vệ cấu hình và yêu cầu review.

**Chỉ kiểm tra dependency trực tiếp.** Package bắc cầu và plugin cũng có thể đến từ nguồn ngoài policy. Kiểm tra toàn dependency graph.

**Dùng token ghi để cài dependency.** Job cài package không cần publish. Dùng read-only credential riêng.

**Tin cache mà không kiểm tra nguồn.** Cache có thể chứa package sai hoặc bị đầu độc. Gắn cache với source metadata và digest.

**Coi chữ ký là bằng chứng đủ.** Chữ ký từ publisher không được phê duyệt vẫn không đáng tin. Xác minh signer identity và policy.

**Cho runner truy cập registry tùy ý.** Egress mở làm source policy trong config dễ bị né. Kết hợp network allowlist và resolver policy.

## 14. Danh sách tự kiểm tra

Trước khi cho pipeline resolve dependency, hãy xác nhận:

- [ ] Đã phân loại dependency nội bộ, công khai, vendor và Git.
- [ ] Namespace nội bộ thuộc quyền kiểm soát của tổ chức.
- [ ] Mỗi namespace có một nguồn có thẩm quyền được công bố.
- [ ] Không có package nội bộ có thể fallback sang registry công khai.
- [ ] Đã hiểu semantics nguồn và fallback của đúng package manager/version.
- [ ] Registry nội bộ/proxy được cấu hình tập trung và có owner.
- [ ] Public dependency chỉ đi qua upstream được phê duyệt.
- [ ] Package source mapping hoặc routing policy được kiểm thử.
- [ ] Cấu hình project, user, global và environment được kiểm soát.
- [ ] Lockfile được commit, review và dùng chế độ frozen/locked khi phù hợp.
- [ ] Version, checksum và digest được xác minh.
- [ ] Signature/provenance được kiểm tra theo danh tính signer được phê duyệt.
- [ ] Dependency bắc cầu, plugin và Git dependency được bao phủ.
- [ ] Credential cài dependency chỉ có quyền đọc và scope hẹp.
- [ ] Job không tin cậy không nhận credential publish.
- [ ] Runner egress giới hạn tới registry/proxy được phép.
- [ ] Cache lưu source metadata và không chia sẻ chéo trust level ngoài policy.
- [ ] Có kiểm thử package trùng tên và version công khai cao hơn.
- [ ] Internal 404/timeout không kích hoạt public fallback.
- [ ] Thay đổi registry/source mapping có owner, review và rollback plan.
- [ ] Build metadata ghi package, version, source, digest và policy result.

## Kết luận

Ưu tiên nguồn rõ ràng là kiểm soát chuỗi cung ứng, không chỉ là cấu hình tiện ích của package manager. Namespace thuộc tổ chức, source mapping tường minh, proxy có routing policy, lockfile, checksum, signature và provenance giúp xác định package nào được phép tham gia build. Với dependency nội bộ, nguồn nội bộ phải là nguồn có thẩm quyền; lỗi hoặc thiếu package không được âm thầm chuyển sang registry công khai. Khi cấu hình resolver được bảo vệ, credential chỉ có quyền đọc, network bị giới hạn và kết quả resolve được ghi lại, pipeline giảm đáng kể nguy cơ dependency confusion và có thể chứng minh nguồn gốc dependency đã sử dụng.

