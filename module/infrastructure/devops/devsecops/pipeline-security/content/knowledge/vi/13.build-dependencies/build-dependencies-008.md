# Bảo vệ cấu hình nguồn gói khỏi bị sửa ngoài dự kiến

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cấu hình nguồn gói quyết định pipeline lấy thư viện, plugin, công cụ build và image từ đâu. Một thay đổi nhỏ trong `.npmrc`, `pip.conf`, `settings.xml`, `NuGet.Config`, cấu hình Gradle, container registry hoặc biến môi trường của runner có thể chuyển hướng việc tải dependency sang một máy chủ khác. Khi đó, pipeline có thể nhận package giả mạo, dependency bị đầu độc hoặc phiên bản ngoài chính sách mà không có thay đổi rõ ràng trong mã ứng dụng.

Nguồn gói là một phần của ranh giới tin cậy của bản dựng. Nhóm cần bảo vệ endpoint registry, quy tắc ánh xạ package đến nguồn, cấu hình TLS và proxy, credential truy cập, cũng như thứ tự ưu tiên giữa cấu hình ở repository, người dùng, hệ điều hành và môi trường CI. Mục tiêu là bảo đảm mỗi package được lấy từ nguồn đã phê duyệt, kết nối được xác thực, quyền ghi được giới hạn và mọi thay đổi cấu hình đều có thể review, phát hiện và kiểm toán.

## 1. Cấu hình nguồn gói kiểm soát những gì?

Package manager thường có nhiều thiết lập liên quan đến nguồn tải. Không chỉ URL registry mới quan trọng; các quy tắc chọn nguồn và cấu hình xác thực cũng có thể thay đổi kết quả phân giải dependency.

| Thành phần cấu hình | Ví dụ | Tác động bảo mật |
|---|---|---|
| Registry/index URL | npm registry, Python package index, Maven repository, NuGet feed | Quyết định máy chủ cung cấp package và metadata |
| Package scope/mapping | Namespace `@acme`, package source mapping, group-to-repository rule | Xác định package hoặc nhóm package được lấy từ nguồn nào |
| Mirror/proxy | Repository manager nội bộ, cache proxy, mirror `mirrorOf` | Trung gian tải và lưu dependency; có thể thay đổi nội dung hoặc metadata nếu bị kiểm soát |
| Thứ tự ưu tiên nguồn | Primary index, extra index, fallback registry | Có thể khiến package cùng tên được chọn từ nguồn ngoài dự kiến |
| TLS và trust store | CA bundle, certificate pinning nếu hỗ trợ, HTTPS policy | Xác minh máy chủ và bảo vệ dữ liệu trên đường truyền |
| Proxy và DNS | HTTP(S) proxy, resolver, endpoint nội bộ | Có thể chuyển hướng kết nối hoặc làm lộ metadata/credential |
| Credential | Read token, username/password, client certificate | Quyết định ai có thể đọc hoặc ghi package và namespace nào |
| Chính sách phiên bản | Lockfile, checksum, integrity, version constraint | Giới hạn nội dung được chọn và giúp phát hiện thay đổi |
| Biến môi trường | `NPM_CONFIG_REGISTRY`, `PIP_INDEX_URL`, Maven options | Có thể ghi đè cấu hình file trong lúc chạy |
| Cấu hình runner | System config, user home, image defaults, preinstalled tool | Có thể ảnh hưởng mọi job chạy trên máy hoặc image đó |

Một pipeline có thể có cấu hình đúng trong repository nhưng vẫn tải từ nguồn khác vì biến môi trường hoặc cấu hình cấp người dùng ghi đè. Ngược lại, file cấu hình có thể không chứa registry độc hại nhưng một script cài đặt chạy trước đó đã thay đổi file hoặc thiết lập proxy. Vì vậy, cần kiểm tra cấu hình hiệu lực tại thời điểm cài dependency, không chỉ review một file đơn lẻ.

## 2. Mối đe dọa khi cấu hình nguồn gói bị thay đổi

Các tình huống sau có thể làm thay đổi nguồn dependency ngoài dự kiến:

**Dependency confusion.** Một package nội bộ có tên trùng với package công khai. Nếu package manager tìm ở nhiều nguồn và chọn phiên bản từ nguồn công khai theo quy tắc phân giải, pipeline có thể tải nhầm package do bên ngoài kiểm soát.

**Typosquatting hoặc namespace giả.** Registry hoặc package name bị sửa một ký tự, hoặc scope nội bộ bị chuyển sang namespace không được quản lý. Developer có thể không nhận ra sự khác biệt khi review.

**Registry/mirror bị chiếm quyền.** Máy chủ nội bộ, tài khoản quản trị hoặc hệ thống proxy bị xâm nhập có thể phục vụ package đã bị thay đổi hoặc metadata giả.

**Cấu hình bị ghi đè.** Biến môi trường, tham số dòng lệnh, user-level config hoặc file được tạo trong runner có thể thay đổi registry mà không sửa file cấu hình trong repository.

**TLS bị hạ cấp hoặc trust store bị sửa.** Cấu hình bỏ xác minh chứng thư, thêm CA không đáng tin hoặc cho phép HTTP có thể khiến kết nối bị nghe lén hoặc chuyển hướng.

**Credential bị thay thế hoặc dùng sai.** Token ghi có thể bị đưa vào job chỉ cần đọc; URL có thể chứa user/password; credential helper có thể trả về token của tài khoản khác.

**Cache bị đầu độc.** Cache lưu package hoặc metadata lấy từ nguồn không tin cậy, sau đó được job phát hành sử dụng mà không xác minh lại.

**Thay đổi cấu hình qua pull request.** Người đóng góp sửa registry URL, package mapping, lockfile hoặc script bootstrap để khiến job có secret tải mã từ nguồn do họ kiểm soát.

Các rủi ro này có thể kết hợp. Ví dụ, một pull request thay đổi package source, job CI tải dependency mới bằng token có quyền đọc nội bộ, rồi script cài đặt của package gửi dữ liệu môi trường ra ngoài. Chỉ kiểm tra checksum của một package không giải quyết được việc registry đã bị đổi hoặc job cấp quá nhiều quyền.

## 3. Xác định nguồn chuẩn và lập allowlist

Trước khi bảo vệ cấu hình, tổ chức cần xác định nguồn nào được phép cung cấp package cho từng hệ sinh thái và từng loại dữ liệu.

Một chính sách nguồn gói nên ghi rõ:

- Registry hoặc repository manager chính thức cho package nội bộ.
- Nguồn public được phép sử dụng và cách truy cập chúng.
- Namespace, scope hoặc group nào phải lấy từ nguồn nội bộ.
- Registry nào chỉ được đọc và registry nào có thể nhận package publish.
- Máy chủ mirror/proxy nào được phê duyệt và ai quản trị.
- Quy tắc fallback khi nguồn chính không khả dụng.
- Cơ chế xác minh TLS, chữ ký, checksum và metadata.
- Chủ sở hữu, quy trình thay đổi và thời hạn rà soát cấu hình.

Ưu tiên một repository manager hoặc proxy nội bộ làm điểm vào thống nhất nếu kiến trúc phù hợp. Proxy cần có chính sách upstream rõ ràng, cache có kiểm soát, audit và quyền quản trị tách biệt. Không coi proxy nội bộ tự động là đáng tin chỉ vì nó nằm trong mạng công ty; cần bảo vệ tài khoản quản trị, storage, upstream và quy trình đồng bộ.

Allowlist nên định danh nguồn theo hostname và đường dẫn repository cụ thể khi nền tảng hỗ trợ. Tránh wildcard rộng như mọi domain hoặc mọi registry. Nếu có nhiều upstream, ánh xạ package namespace đến upstream một cách xác định và tránh tìm cùng package tùy tiện trên nhiều nguồn.

## 4. Tránh cấu hình nhiều nguồn gây dependency confusion

Một số package manager cho phép khai báo nhiều index hoặc registry. Điều này thuận tiện nhưng có thể làm mờ nguồn gốc của package, đặc biệt khi package nội bộ và public có cùng tên.

Với package riêng, nên dùng một trong các cách:

1. Dùng registry nội bộ duy nhất có proxy đến nguồn public đã được kiểm duyệt.
2. Dùng package scope/namespace để ánh xạ package nội bộ đến registry riêng.
3. Dùng package source mapping hoặc quy tắc tương đương để ràng buộc package/group với nguồn cụ thể.
4. Từ chối package nội bộ nếu nó xuất hiện từ nguồn public không được phép.
5. Review mọi thay đổi liên quan đến registry, scope, mapping và lockfile.

Ví dụ với npm, có thể định tuyến package scope nội bộ đến registry công ty:

```ini
registry=https://packages.example.com/npm-public/
@acme:registry=https://packages.example.com/npm-internal/
//packages.example.com/npm-internal/:_authToken=${NPM_READ_TOKEN}
```

Đây là ví dụ cấu hình minh họa. Thay hostname và scope bằng giá trị đã được tổ chức phê duyệt; `NPM_READ_TOKEN` phải được cấp qua secret store ở runtime. Không commit token thật vào `.npmrc`. Cần kiểm tra quy tắc scope, đường dẫn xác thực và hành vi của phiên bản npm đang dùng.

Với pip, cần đặc biệt cẩn trọng khi kết hợp `index-url` và `extra-index-url`. Nếu package manager tìm package trên nhiều index, package nội bộ có thể bị nhầm với package công khai cùng tên. Một mô hình an toàn hơn là dùng một index nội bộ làm điểm vào và cấu hình repository manager kiểm soát upstream:

```ini
[global]
index-url = https://packages.example.com/pypi/simple
disable-pip-version-check = true
```

Không thêm `extra-index-url` chỉ để “dự phòng” nếu điều đó làm package nội bộ có thể được chọn từ nguồn public. Nếu tổ chức cần nhiều nguồn, dùng quy tắc mapping hoặc repository manager có thể ràng buộc package với upstream cụ thể.

Với Maven, một mirror có thể định tuyến các repository request qua repository manager được phê duyệt:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>approved-repository-manager</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.com/maven-all/</url>
    </mirror>
  </mirrors>
</settings>
```

Đây là ví dụ rút gọn; cần xác minh `mirrorOf`, repository policy và cách xác thực theo phiên bản Maven cùng cấu hình doanh nghiệp. Không nhúng mật khẩu vào file được commit. Credential nên được cung cấp qua cơ chế an toàn của runner hoặc secret manager và chỉ có quyền đọc repository cần thiết.

## 5. Bảo vệ file cấu hình và các điểm có thể ghi đè

Các file cấu hình nguồn gói là một phần của mã hạ tầng và cần được review như workflow hoặc script phát hành. Một số vị trí thường cần quản lý:

- `.npmrc`, `.yarnrc.yml`, `pnpm-workspace.yaml` và cấu hình package manager JavaScript.
- `pip.conf`, `pip.ini`, `pyproject.toml` và cấu hình Poetry/uv.
- Maven `settings.xml`, `pom.xml` và repository declaration.
- Gradle `settings.gradle`, `build.gradle` và `gradle.properties`.
- `NuGet.Config`, cấu hình package source mapping và `Directory.Packages.props`.
- Docker/BuildKit registry configuration, image references và credential helper.
- Script bootstrap, Makefile, task runner và container build file.
- Cấu hình proxy, CA trust store và biến môi trường runner.

Áp dụng các kiểm soát sau:

1. Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu nhóm sở hữu dependency/platform review thay đổi file nguồn gói.
2. Bật branch protection và required checks cho thay đổi workflow, build script, package config và lockfile.
3. Review diff của registry URL, namespace, source mapping, TLS, proxy, credential helper và fallback.
4. Chặn cấu hình chứa credential rõ hoặc URL có userinfo.
5. Dùng policy-as-code/linter để phát hiện HTTP, wildcard registry, nguồn không allowlist và cấu hình TLS yếu.
6. Ghi nhận thay đổi ở cấp runner image và system config; không chỉ kiểm soát file trong repository.
7. Rà soát script cài đặt có thể sửa file cấu hình hoặc biến môi trường trước bước cài dependency.

Một file cấu hình không bị sửa trong pull request vẫn có thể bị ghi đè từ environment hoặc command line. Vì vậy, cần kiểm tra các nguồn cấu hình theo đúng thứ tự ưu tiên của package manager. Không giả định mọi công cụ đều ưu tiên file repository hơn user config hoặc biến môi trường.

## 6. Kiểm soát cấu hình hiệu lực trên runner

Runner có thể mang theo cấu hình cấp hệ thống hoặc cấp người dùng từ image. Những thiết lập này có thể ảnh hưởng nhiều repository và job.

Hãy kiểm tra:

- `HOME` hoặc thư mục profile của user chạy runner.
- File config hệ thống và file config theo user.
- Biến môi trường như `NPM_CONFIG_REGISTRY`, `PIP_INDEX_URL`, proxy variables và các biến tương đương.
- Tham số dòng lệnh truyền cho package manager.
- Credential helper, keyring và file cấu hình được script tạo lúc chạy.
- DNS resolver, proxy, CA bundle và trust store.
- Container build arguments, environment và mount được truyền vào job.

Tạo runner từ image sạch và chỉ đưa vào cấu hình đã được quản lý. Job không tin cậy không nên được phép sửa user-level config mà job phát hành sau đó sử dụng. Trên runner dùng lại, dọn workspace và cấu hình tạm sau job; với job có mức tin cậy khác nhau, ưu tiên runner tạm thời để loại bỏ trạng thái tồn dư.

Khi kiểm tra cấu hình hiệu lực, tránh in toàn bộ file hoặc environment vì chúng có thể chứa token. Chỉ báo cáo hostname, repository ID, tên biến, nguồn file và kết quả policy. Nếu cần xem giá trị URL, loại bỏ userinfo, query parameter và mọi credential trước khi ghi log. Không dùng lệnh debug có thể hiển thị header xác thực hoặc password.

## 7. Bảo vệ TLS, chứng thư và proxy

Package manager cần xác minh máy chủ registry để bảo đảm kết nối đến đúng endpoint. Cấu hình bỏ kiểm tra chứng thư hoặc thêm CA không đáng tin có thể làm mất tác dụng của HTTPS.

Các yêu cầu cơ bản:

- Dùng HTTPS cho registry và mirror.
- Không bật tùy chọn bỏ xác minh TLS như `strict-ssl=false`, `trusted-host` không cần thiết hoặc cơ chế tương đương.
- Quản lý CA nội bộ qua trust store chuẩn của runner và quy trình phê duyệt chứng thư.
- Không tải CA hoặc certificate từ cùng endpoint chưa được xác minh rồi tự tin cậy nó.
- Giới hạn proxy và DNS resolver đến hạ tầng được quản lý.
- Xác minh redirect không chuyển credential đến host khác ngoài chính sách.
- Theo dõi thời hạn chứng thư và thay đổi CA để tránh cài đặt chứng thư khẩn cấp không kiểm soát.
- Không cho phép package manager tự hạ cấp sang HTTP khi HTTPS lỗi.

Proxy nội bộ có thể nhìn thấy metadata hoặc nội dung package tùy kiến trúc. Hãy giới hạn quyền quản trị, bảo vệ storage/cache, bật audit và xác minh upstream. Nếu proxy giải mã TLS để kiểm tra lưu lượng, cần quản lý CA và phạm vi truy cập phù hợp; runner phải tin đúng CA được phê duyệt, không tin mọi chứng thư do bất kỳ nguồn nào cung cấp.

## 8. Credential truy cập registry và quyền đọc/ghi

Credential registry thường được lưu trong file cấu hình hoặc được cung cấp qua biến môi trường. Cần tách quyền đọc dependency khỏi quyền publish package.

| Công việc | Credential phù hợp | Quyền cần tránh |
|---|---|---|
| Cài dependency | Token đọc registry/package cần thiết | Publish, xóa hoặc quản trị namespace |
| Build/test pull request | Không có credential nếu dependency public; nếu cần thì token đọc hẹp | Token ghi, secret release hoặc cloud deploy role |
| Publish package | Token ghi vào đúng package namespace | Quyền quản trị toàn registry hoặc xóa package khác |
| Quản trị mirror | Danh tính dịch vụ riêng cho tác vụ đồng bộ | Dùng credential quản trị mirror trong job build thông thường |
| Promote artifact | Quyền đọc nguồn và ghi đích cụ thể | Quyền thay đổi mọi tag hoặc xóa registry |

Không commit token vào `.npmrc`, `pip.conf`, `settings.xml`, `NuGet.Config` hoặc file tương tự. Dùng placeholder tham chiếu biến môi trường hoặc secret manager theo cú pháp nền tảng; cấp token trong job cần thiết và tắt debug/trace khi xử lý. Không truyền credential qua command-line argument nếu có cách an toàn hơn.

Nếu registry hỗ trợ token ngắn hạn hoặc workload identity, ưu tiên cơ chế đó. Giới hạn credential theo repository, package, namespace, audience và thời hạn. Khi nghi ngờ lộ credential, revoke/rotate và rà soát audit log của registry để xác định package hoặc metadata nào đã bị truy cập.

## 9. Kết hợp source mapping với lockfile và kiểm tra tính toàn vẹn

Lockfile giúp cố định phiên bản và thường ghi lại URL hoặc checksum/integrity của package. Nó là bằng chứng hữu ích nhưng không thay thế chính sách nguồn gói.

Khi review lockfile:

- Kiểm tra package mới, package đổi tên, phiên bản và dependency bắc cầu.
- Xem URL/resolved host có thuộc registry được phép không.
- Kiểm tra checksum/integrity có được tạo và xác minh bởi package manager không.
- Xem thay đổi có chuyển package nội bộ sang public registry hoặc nguồn khác không.
- Đảm bảo lockfile được cập nhật cùng thay đổi dependency có review.
- Không tự động chấp nhận lockfile mới chỉ vì lệnh cài đặt hoàn tất thành công.

Checksum giúp phát hiện nội dung package khác với nội dung được ghi trong lockfile hoặc metadata tin cậy. Nhưng nếu kẻ tấn công kiểm soát cả nguồn package lẫn file lock/checksum được commit, checksum không đủ để chứng minh nguồn gốc. Cần kết hợp registry allowlist, review, chữ ký/provenance khi có và kiểm soát quyền thay đổi cấu hình.

Với artifact đã build, dùng digest để xác định nội dung và liên kết nó với provenance. Không dùng tag có thể di chuyển làm bằng chứng duy nhất. Nếu registry mirror thay đổi package, cần có audit và khả năng truy nguyên upstream, thời điểm đồng bộ và digest nội dung.

## 10. Bảo vệ cache và mirror

Cache package có thể tăng tốc build nhưng cũng là một nguồn đầu vào. Nếu cache bị ghi bởi job không tin cậy hoặc được chia sẻ giữa repository không cùng mức tin cậy, package hoặc metadata bị đầu độc có thể được sử dụng lại.

Các biện pháp cần áp dụng:

- Phân vùng cache theo repository, lockfile, hệ sinh thái và mức tin cậy.
- Bao gồm phiên bản package manager và toolchain trong cache key.
- Không để pull request từ fork ghi cache mà job phát hành tin cậy đọc.
- Xác minh checksum/integrity khi cài từ cache nếu package manager hỗ trợ.
- Xóa hoặc tái tạo cache khi registry/source mapping hoặc trust policy thay đổi.
- Không lưu token, file auth hoặc secret trong cache.
- Giới hạn ai có thể quản trị mirror và sửa upstream mapping.
- Ghi audit khi mirror đồng bộ package, thay metadata hoặc xóa nội dung.

Mirror cần có chính sách xử lý package bị thu hồi hoặc có lỗ hổng. Không giữ package độc hại trong cache chỉ vì nó đã được tải trước đó. Cần có cơ chế quarantine, invalidate cache và thông báo cho các pipeline sử dụng package bị ảnh hưởng.

## 11. Kiểm tra nguồn gói trước khi build

Trước bước cài dependency, pipeline nên xác minh cấu hình hiệu lực và từ chối nguồn không phù hợp. Kiểm tra này có thể được triển khai bằng policy-as-code, script validation hoặc cấu hình package manager được quản lý.

Quy trình kiểm tra gợi ý:

1. Xác định package manager và file cấu hình được sử dụng.
2. Thu thập đường dẫn file config hiệu lực mà không in credential.
3. Đọc registry/index, source mapping, proxy và TLS policy.
4. Chuẩn hóa hostname và repository path để so với allowlist.
5. Phát hiện HTTP, insecure TLS, wildcard/fallback không được phê duyệt và URL có userinfo.
6. Kiểm tra lockfile và resolved host của dependency.
7. Xác nhận credential chỉ có quyền đọc và chỉ được cấp trong job cần thiết.
8. Từ chối build nếu cấu hình không đạt; ghi mã lỗi và nguồn cấu hình vi phạm.
9. Lưu kết quả policy cùng run ID và commit SHA.

Ví dụ logic kiểm tra khái niệm:

```text
for each effective_package_source:
    require scheme == "https"
    require host_and_repository in approved_source_allowlist
    reject embedded_username_or_password
    reject disabled_certificate_validation
    require package_scope_mapping_is_unambiguous

for each resolved_dependency:
    require resolved_source is approved
    require integrity_check is present_when_supported

if any required check fails:
    stop dependency installation
    record source_id, config_file, policy_rule and run_id
```

Đây là pseudocode mô tả policy, không phải script chạy trực tiếp. Khi triển khai, dùng parser phù hợp với từng định dạng cấu hình thay vì regex đơn giản. Regex có thể bỏ sót alias, biến tham chiếu, comment, include file hoặc quy tắc kế thừa của package manager.

## 12. Review thay đổi cấu hình trong pull request

Mọi thay đổi có thể chuyển hướng dependency cần được xem như thay đổi bảo mật. Điều này bao gồm cả file registry, lockfile, Dockerfile, script cài đặt, biến môi trường và workflow.

Khi review diff, hãy kiểm tra:

- Hostname, URL path và giao thức có thay đổi không?
- Registry nội bộ hoặc public nào được thêm/xóa?
- Scope, namespace hoặc package source mapping có thay đổi không?
- Có thêm `extra-index-url`, fallback hoặc wildcard không?
- Có vô hiệu hóa TLS verification hoặc thêm CA/trusted host không?
- Có thêm credential, token reference hoặc credential helper không?
- Lockfile có package mới từ nguồn khác hoặc resolved URL bất thường không?
- Script bootstrap có sửa config ở user/system level không?
- Workflow có thêm biến môi trường hoặc tham số ghi đè registry không?
- Thay đổi có ảnh hưởng runner pool hoặc repository khác không?

Yêu cầu owner của nền tảng build hoặc dependency review đối với thay đổi nguồn gói. Nếu tổ chức dùng CODEOWNERS, khai báo ownership cho file cấu hình package, workflow và script cài đặt. Branch protection cần yêu cầu review của nhóm đó trước khi hợp nhất.

Không để người tạo thay đổi tự bỏ qua required review bằng cách sửa workflow hoặc CODEOWNERS trong cùng pull request. Các policy bảo vệ phải được quản lý ở lớp mà pull request không thể tự vô hiệu hóa.

## 13. Kiểm toán và phát hiện thay đổi ngoài dự kiến

Một cấu hình có thể thay đổi sau khi được review do runner image, environment variable, user-level file, proxy hoặc mirror policy. Cần có khả năng phát hiện drift và truy lại nguồn thay đổi.

Nên lưu:

- Commit SHA và phiên bản file cấu hình nguồn gói.
- Registry/index và source mapping hiệu lực ở dạng đã loại bỏ credential.
- Phiên bản package manager và runner image/toolchain.
- Host/repository nguồn thực tế của dependency đã phân giải.
- Lockfile digest, package integrity và artifact digest.
- Kết quả policy check, scan và quyết định ngoại lệ.
- Runner ID, job ID, run ID, workflow revision và thời điểm cài dependency.
- Thay đổi mirror/upstream, CA, proxy và quyền quản trị registry.
- Chủ thể đã thay đổi cấu hình và người review/phê duyệt.

Không ghi token, mật khẩu hoặc URL chứa userinfo vào audit. Có thể ghi credential ID, tên secret reference hoặc principal đã xác thực để truy vết. Log cần được lưu ở nơi job không thể tùy ý sửa/xóa.

Thiết lập kiểm tra drift định kỳ giữa baseline đã phê duyệt và cấu hình hiệu lực trên runner. Nếu registry bất ngờ thay đổi, tạm dừng cài dependency trong job phát hành, xác định nguồn ghi đè và kiểm tra artifact được tạo trong khoảng thời gian bị ảnh hưởng.

## 14. Ứng phó khi nguồn gói bị thay đổi hoặc xâm nhập

Khi phát hiện registry URL, mirror, CA hoặc package mapping bị thay đổi trái phép:

1. Tạm dừng job cài dependency hoặc phát hành bị ảnh hưởng nếu còn nguy cơ tải package sai nguồn.
2. Ghi nhận cấu hình hiện tại, commit, runner image, environment và thời điểm phát hiện.
3. Xác định lớp cấu hình bị thay đổi: repository, user, system, environment, proxy, DNS hay registry policy.
4. Thu hồi/rotate token registry có thể đã bị truy cập hoặc chuyển hướng.
5. Kiểm tra audit của registry/mirror và xác định package, version, digest, upstream đã được tải.
6. Quarantine package/cache đáng ngờ và ngăn các job khác sử dụng lại.
7. Khôi phục cấu hình từ baseline đã review, xác minh TLS/CA và allowlist.
8. Build lại artifact từ nguồn đã xác minh; so sánh digest và provenance với bản phát hành trước.
9. Đánh giá các artifact đã publish/deploy trong thời gian ảnh hưởng và thực hiện quy trình thu hồi hoặc triển khai lại nếu cần.
10. Ghi nhận phạm vi, nguyên nhân, người xử lý và biện pháp ngăn tái diễn.

Nếu chỉ một biến môi trường bị thay đổi, không nên mặc định mọi artifact đều an toàn. Cần xác định job nào đã dùng biến đó, dependency nào được phân giải và artifact digest nào được tạo. Nếu registry hoặc mirror bị xâm nhập, rà soát mọi repository và runner có thể sử dụng nguồn đó.

## 15. Những lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho phép nhiều index không có mapping rõ | Package nội bộ có thể được lấy từ nguồn public | Dùng một proxy kiểm soát hoặc mapping package rõ ràng |
| Dùng `extra-index-url` cho package riêng mà không đánh giá | Có nguy cơ dependency confusion | Định tuyến package nội bộ về nguồn duy nhất được phê duyệt |
| Chỉ kiểm tra file trong repository | Env/user/system config có thể ghi đè registry | Kiểm tra cấu hình hiệu lực tại runtime |
| Dùng HTTP hoặc tắt TLS verification | Kết nối có thể bị nghe lén/chuyển hướng | Bắt buộc HTTPS và xác minh CA/chứng thư |
| Thêm CA hoặc proxy không qua review | Có thể tin máy chủ không mong muốn | Quản lý trust store/proxy như cấu hình bảo mật |
| Commit token vào file config | Credential bị lộ qua source, log hoặc artifact | Dùng secret manager và token đọc ngắn hạn |
| Dùng token publish để cài dependency | Job build có quyền ghi không cần thiết | Tách read token khỏi publish credential |
| Tin lockfile mà không xem nguồn | Lockfile có thể trỏ đến registry không được phép | Review resolved host, integrity và source mapping |
| Dùng cache chung giữa mức tin cậy khác nhau | Package hoặc metadata bị đầu độc có thể được tái sử dụng | Phân vùng cache và xác minh integrity |
| Cho phép script bootstrap tự sửa config | Nguồn gói thay đổi mà không có review | Pin script, review nội dung và kiểm tra drift |
| Không audit mirror/upstream | Khó truy ra package đến từ đâu | Ghi upstream, digest, thời điểm đồng bộ và principal |

## 16. Checklist bảo vệ cấu hình nguồn gói

- [ ] Có danh sách registry/index/mirror được phê duyệt cho từng hệ sinh thái.
- [ ] Package nội bộ được ánh xạ rõ đến namespace hoặc nguồn nội bộ.
- [ ] Không có fallback hoặc nhiều index gây mơ hồ cho package riêng.
- [ ] File cấu hình, lockfile, workflow và script bootstrap được bảo vệ bằng review phù hợp.
- [ ] Cấu hình hiệu lực được kiểm tra ở repository, user, system, environment và command line.
- [ ] Runner image và biến môi trường không chứa registry/proxy ngoài baseline.
- [ ] Registry sử dụng HTTPS và xác minh chứng thư; không tắt TLS validation.
- [ ] CA, DNS và proxy được quản lý, review và kiểm toán.
- [ ] Credential registry không nằm trong source; read token và write token được tách biệt.
- [ ] Token chỉ được cấp trong job cần dùng, với scope và thời hạn tối thiểu.
- [ ] Lockfile, resolved source và integrity được kiểm tra trước khi build.
- [ ] Cache được phân vùng; package/mirror có quy trình quarantine và invalidate.
- [ ] Policy check từ chối nguồn không allowlist, URL có credential và cấu hình TLS yếu.
- [ ] Audit liên kết source config, runner, dependency digest, run ID và artifact digest.
- [ ] Có quy trình dừng tải, thu hồi credential, khôi phục baseline và build lại khi phát hiện thay đổi trái phép.

Cấu hình nguồn gói là một phần của chuỗi tin cậy tạo artifact. Khi registry được allowlist, package namespace được ánh xạ rõ, TLS và credential được quản lý đúng, cấu hình hiệu lực được kiểm tra trên runner và mọi thay đổi được review, pipeline sẽ giảm nguy cơ tải dependency từ nguồn ngoài dự kiến. Việc liên kết cấu hình, dependency digest và artifact provenance cũng giúp nhóm điều tra nhanh khi registry, mirror hoặc runner có dấu hiệu bị can thiệp.
