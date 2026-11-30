# Chẩn đoán lỗi init, tải provider và tải module

## 1. Vai trò của terraform init

`terraform init` chuẩn bị một working directory để Terraform có thể validate, plan và apply cấu hình. Trong quá trình khởi tạo, Terraform đọc cấu hình root module, xử lý backend, tìm và cài provider cần thiết, tải các child module và chuẩn bị metadata cục bộ.

Lệnh này thường được chạy khi bắt đầu làm việc trong repository, sau khi thay đổi backend/provider/module requirements hoặc khi chuyển sang một máy/runner mới. Lỗi `init` có thể xuất phát từ nhiều lớp khác nhau: cấu hình HCL, backend, registry, Git, xác thực, DNS, proxy, TLS, version constraint, checksum hoặc platform package.

Điều quan trọng là phân loại lỗi theo thành phần đang được khởi tạo. Lỗi backend không đồng nghĩa provider bị lỗi; lỗi tải module từ Git không đồng nghĩa Private Registry không hoạt động. Khi tách đúng lớp, ta có thể xác định nguồn lỗi mà không thay đổi version hoặc state ngoài ý muốn.

## 2. Những công việc chính trong terraform init

| Công việc | Terraform chuẩn bị | Dấu hiệu lỗi thường gặp |
| --- | --- | --- |
| Đọc cấu hình | Đọc root module và các yêu cầu Terraform/provider/module | HCL sai cú pháp, source address sai |
| Backend initialization | Kết nối backend, đọc cấu hình và chuẩn bị state access | Authentication, permission, endpoint hoặc migration error |
| Provider installation | Chọn phiên bản provider, xác minh checksum và cài package | Version constraint conflict, checksum mismatch, thiếu platform binary |
| Module installation | Tải child module từ registry, Git hoặc nguồn hỗ trợ | Module version không tồn tại, Git clone/authentication failure |
| Working directory metadata | Ghi metadata vào `.terraform` và cập nhật lock file khi cần | Quyền ghi file, cache hỏng hoặc cấu hình CLI không hợp lệ |

`terraform init` không triển khai resource. Nó chuẩn bị dependencies và backend để các lệnh tiếp theo có thể làm việc. Dù vậy, init có thể truy cập hệ thống từ xa và ghi metadata hoặc lock file; vì thế CI runner cần network access và credentials phù hợp.

## 3. Quy trình phân loại lỗi trước khi sửa

Khi `terraform init` thất bại, đọc toàn bộ thông báo và tìm thành phần mà Terraform đang xử lý. Một quy trình ban đầu:

1. Xác nhận đang ở đúng root module và đúng working directory.
2. Ghi lại phiên bản Terraform bằng `terraform version`.
3. Xác định lỗi xảy ra ở backend, provider, module hay kết nối mạng.
4. Đọc `required_providers`, module `source`, version constraint và `.terraform.lock.hcl` liên quan.
5. Kiểm tra registry/Git hostname, DNS, proxy, TLS và credential tương ứng.
6. Chỉ dùng tùy chọn `init` phù hợp với nguyên nhân đã xác định.
7. Chạy lại init và kiểm tra diff của lock file cùng các thay đổi metadata.

Không chạy `terraform init -upgrade` như phản xạ đầu tiên. Lệnh này có thể chọn provider hoặc module version mới hơn trong phạm vi constraint, làm thay đổi dependency selection và khiến lỗi ban đầu khó tái hiện.

## 4. Sơ đồ luồng chẩn đoán

```mermaid
flowchart TD
  A[terraform init thất bại] --> B{Thông báo chỉ rõ thành phần?}
  B -->|Backend| C[Kiểm tra backend config, token và quyền state]
  B -->|Provider| D[Kiểm tra source, version, lock file và package]
  B -->|Module| E[Kiểm tra source address, version/ref và Git/Registry auth]
  B -->|Network/TLS| F[Kiểm tra DNS, proxy, firewall và CA]
  B -->|Không rõ| G[Kiểm tra Terraform version, log và working directory]
  C --> H[Khắc phục đúng lớp và chạy lại init]
  D --> H
  E --> H
  F --> H
  G --> H
  H --> I[Review lock file và dependency metadata]
  I --> J[Tiếp tục validate/plan khi init thành công]
```

Nếu lỗi xuất hiện sau khi đổi Terraform version, provider version hoặc backend, so sánh thay đổi gần nhất với trạng thái trước đó. Đừng xóa state hoặc đổi backend chỉ để làm thông báo lỗi biến mất.

## 5. Xác nhận Terraform version và working directory

Terraform CLI version có thể khác giữa máy phát triển và CI runner. Một cấu hình hợp lệ với phiên bản mới có thể không được hiểu bởi binary cũ.

```bash
terraform version
terraform -help
```

Kiểm tra `required_version` trong block `terraform`:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

Constraint trên chỉ là ví dụ. Dự án cần đặt minimum version theo tính năng HCL, testing hoặc provider mà dự án thực sự dùng. Nếu CLI không đáp ứng constraint, Terraform thường báo lỗi trước khi hoàn tất init.

Trong CI, ghim Terraform CLI version bằng công cụ quản lý toolchain hoặc image đã kiểm soát. Ghi lại version trong log job để có thể so sánh với máy phát triển.

## 6. Đọc lỗi theo giai đoạn

Thông báo lỗi thường cho biết Terraform đang tìm backend, provider hay module. Một số cụm từ gợi ý:

| Cụm từ trong lỗi | Hướng điều tra |
| --- | --- |
| `Error configuring the backend` | Backend type, endpoint, credentials, quyền và cấu hình migration |
| `Failed to query available provider packages` | Provider source address, registry reachability, DNS/TLS/auth |
| `No available releases match the given constraints` | Các version constraint xung đột hoặc version không tồn tại |
| `Failed to install provider` | Package URL, checksum, quyền ghi cache và platform binary |
| `Could not retrieve the list of available versions` | Registry API, proxy, token hoặc giới hạn truy cập |
| `Failed to download module` | Module source, version, registry token hoặc Git authentication |
| `Permission denied (publickey)` | SSH key/agent và quyền repository Git |
| `x509: certificate signed by unknown authority` | CA trust, TLS inspection hoặc certificate chain |

Một lỗi có thể có nhiều nguyên nhân. Ví dụ `Failed to query available provider packages` có thể do sai source address, registry không truy cập được hoặc token không đủ quyền. Hãy kiểm tra thông tin cụ thể trước khi thay cấu hình.

## 7. Kiểm tra provider requirements

Provider được khai báo trong `required_providers`, bao gồm local name, source address và version constraint:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = ">= 1.3.0, < 2.0.0"
    }
  }
}
```

Source address xác định nơi Terraform tìm provider. Với public registry, địa chỉ thường có dạng `registry.terraform.io/<namespace>/<type>`; với private registry, hostname là hostname registry của tổ chức.

Local name như `internalcloud` là tên dùng trong HCL. Nó không thay thế source address. Nếu module con khai báo cùng provider nhưng dùng source address khác, Terraform có thể coi đó là hai provider khác nhau và phát sinh xung đột.

## 8. Chẩn đoán version constraint conflict

Terraform phải tìm một phiên bản provider thỏa mãn tất cả constraint của root module và các module con. Ví dụ:

```hcl
# Root module
terraform {
  required_providers {
    internalcloud = {
      source  = "acme-platform/internalcloud"
      version = "~> 2.0"
    }
  }
}
```

Nếu một child module yêu cầu `internalcloud` `< 2.0.0`, không có version nào thỏa mãn đồng thời cả hai yêu cầu. Terraform sẽ báo không tìm được release phù hợp.

Lệnh sau giúp xem provider requirements trong cấu hình:

```bash
terraform providers
```

Khi phát hiện conflict:

- Xác định module nào đặt constraint quá hẹp hoặc đã lỗi thời.
- Đối chiếu source address trong root và child modules.
- Kiểm tra release provider có thực sự tồn tại trong registry không.
- Chọn constraint tương thích sau khi kiểm thử, không xóa constraint để ép init qua.
- Review lại provider schema và breaking changes nếu cần nâng major version.

## 9. Vai trò của .terraform.lock.hcl

`.terraform.lock.hcl` ghi nhận provider version đã được chọn và checksum package để các lần init sau có thể xác minh cùng dependency. File này thường nên được commit cùng root module.

Lock file giúp:

- Giữ provider version ổn định giữa developer và CI.
- Xác minh package bằng checksum đã ghi nhận.
- Làm rõ thay đổi provider version trong code review.
- Hỗ trợ chuẩn bị checksum cho nhiều platform.

Lock file không khóa phiên bản Terraform CLI và không phải cơ chế khóa version module registry. Module version được kiểm soát bằng `version` trong module block; Git module thường dùng `ref` trong source URL.

Không chỉnh sửa checksum bằng tay để vượt qua lỗi. Nếu lock file thiếu checksum cho platform, dùng lệnh quản lý provider lock file để bổ sung checksum từ nguồn tin cậy.

## 10. Khi nào dùng terraform init -upgrade?

`terraform init -upgrade` yêu cầu Terraform tìm các provider/module version mới nhất vẫn thỏa mãn constraints hiện tại và cập nhật dependency selection tương ứng. Đây là thao tác nâng cấp có chủ đích, không phải bước sửa mọi lỗi init.

```bash
terraform init -upgrade
```

Chỉ dùng khi:

- Có kế hoạch nâng provider/module.
- Đã review constraint và release notes.
- Có test hoặc môi trường sandbox để kiểm tra tương thích.
- Chấp nhận thay đổi `.terraform.lock.hcl` hoặc module selection metadata.

Sau khi chạy, review diff lock file, module versions và plan. Không commit thay đổi dependency chỉ vì init đã thành công; cần xác nhận version mới là lựa chọn mong muốn.

## 11. Khóa provider cho nhiều platform

Một lock file được tạo trên Linux có thể chưa chứa checksum cần thiết cho macOS hoặc Windows. Khi nhiều nền tảng cùng dùng một repository, có thể bổ sung checksum cho các platform mục tiêu:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=linux_arm64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

Lệnh cần truy cập nguồn provider đáng tin cậy hoặc mirror đã cấu hình. Chọn đúng OS/architecture mà developer workstation và CI runner sử dụng.

Checksum là cơ chế xác minh tính toàn vẹn package, không phải chứng minh mọi provider đều an toàn. Với provider nội bộ, cần kiểm soát nguồn build, quyền publish, chữ ký/provenance và quy trình phê duyệt.

## 12. Chẩn đoán lỗi checksum mismatch

Checksum mismatch có thể xuất hiện khi package tải về không khớp checksum đã ghi trong lock file hoặc checksum do registry cung cấp.

Nguyên nhân có thể gồm:

- Package bị thay đổi hoặc tải không đầy đủ.
- Proxy/cache trả về nội dung không đúng.
- Lock file bị sửa ngoài quy trình.
- Provider release hoặc mirror metadata không nhất quán.
- Package cho platform chưa có checksum phù hợp.

Không xóa lock file hoặc cập nhật checksum để bỏ qua cảnh báo khi chưa xác định nguồn gốc. Kiểm tra registry, mirror, package URL và checksum từ nguồn phát hành tin cậy. Nếu nghi ngờ package bị thay thế, dừng cài đặt và chuyển sự cố cho owner provider/supply-chain.

## 13. Kiểm tra provider installation mirror

Terraform CLI có thể cài provider từ public/private registry, filesystem mirror hoặc network mirror. Quy tắc cài đặt nằm trong CLI configuration, không nằm trong module `terraform` block.

Ví dụ filesystem mirror:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "/opt/terraform/provider-mirror"
    include = ["registry.terraform.io/hashicorp/*"]
  }

  direct {
    exclude = ["registry.terraform.io/hashicorp/*"]
  }
}
```

Trong ví dụ, provider thuộc pattern được lấy từ filesystem mirror và không được tải trực tiếp từ registry theo nhánh `direct`. Đường dẫn và pattern phải khớp layout mirror thực tế.

Nếu mirror thiếu package, Terraform có thể không tìm thấy provider dù registry gốc có release. Kiểm tra mirror có đúng namespace/type/version/platform và checksum hay không.

## 14. Tạo hoặc cập nhật provider mirror

Lệnh `terraform providers mirror` có thể tạo mirror directory cho provider mà cấu hình hiện tại yêu cầu:

```bash
terraform providers mirror \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  ./provider-mirror
```

Lệnh này cần được chạy trong working directory có provider requirements phù hợp và có quyền truy cập nguồn package. Thư mục mirror tạo ra cần được publish tới nơi phân phối nội bộ theo quy trình của tổ chức.

Không dùng mirror cũ mà không kiểm tra freshness. Khi nâng provider version hoặc thêm platform, cần cập nhật mirror và xác minh checksum trước khi các runner chuyển sang sử dụng.

## 15. Chẩn đoán plugin cache

Terraform CLI có thể dùng plugin cache để tránh tải lặp provider package. Cấu hình cache nằm trong CLI configuration, ví dụ:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

Trên Windows, đường dẫn cần phù hợp profile và quyền của tài khoản chạy Terraform. Cache chỉ là nơi lưu package đã tải; lock file và checksum vẫn là cơ chế kiểm soát dependency.

Nếu nghi cache không đồng bộ:

- Xác định cache directory đang được CLI sử dụng.
- Kiểm tra quyền đọc/ghi và dung lượng đĩa.
- Xác minh package trong cache khớp version/checksum của lock file.
- Chỉ làm sạch cache sau khi xác định đúng thư mục cache và hiểu ảnh hưởng tới các project dùng chung.

Không xóa toàn bộ `.terraform` hoặc plugin cache theo thói quen. `.terraform` có metadata backend và module; cache có thể dùng chung giữa nhiều repository. Trước khi xóa bất kỳ thư mục nào, kiểm tra nó có chứa dữ liệu cục bộ cần giữ hay không.

## 16. Chẩn đoán tải module từ Registry

Module từ registry thường có source address gồm hostname, organization/namespace, tên module và provider target:

```hcl
module "network" {
  source  = "app.terraform.io/acme-platform/network/aws"
  version = "~> 2.4"
}
```

Các nguyên nhân tải module thất bại:

- Sai hostname, organization, module name hoặc provider segment.
- Version được yêu cầu chưa publish hoặc không thỏa constraint.
- Token không có quyền đọc private module.
- Registry không truy cập được qua DNS/proxy/TLS.
- Module release bị deprecate hoặc bị gỡ theo chính sách registry.

Kiểm tra source address và version trong module block. Nếu module private, xác minh token có quyền đọc đúng organization/registry. Quyền đọc module registry và quyền truy cập backend state có thể là hai phạm vi khác nhau.

## 17. Xác thực với HCP Terraform hoặc Terraform Enterprise

Terraform CLI cần credentials để truy cập private registry. Với phiên làm việc tương tác, `terraform login` có thể mở luồng xác thực và lưu token vào CLI credentials file.

Trong CI, dùng token được cấp từ secret store hoặc biến môi trường theo hostname, ví dụ:

```text
TF_TOKEN_app_terraform_io
```

Đối với Terraform Enterprise, hostname trong tên biến phải phản ánh hostname instance theo quy tắc Terraform CLI. Token cần có quyền tối thiểu để đọc module/provider package cần thiết.

Không đặt token trong HCL, `.tfvars`, URL source hoặc command line có thể bị ghi vào process list/log. CLI credentials file cũng là dữ liệu nhạy cảm và không được commit vào repository hoặc đưa vào artifact công khai.

## 18. Chẩn đoán tải module từ Git

Module có thể được tải từ Git bằng source address có tiền tố `git::`:

```hcl
module "network" {
  source = "git::https://github.com/acme-platform/terraform-modules.git//network?ref=v2.4.1"
}
```

Trong ví dụ, `//network` chọn subdirectory trong repository và `ref=v2.4.1` chọn tag/branch/commit. Với module source dạng Git, không dùng thuộc tính `version` như registry module; version selection nằm trong query `ref`.

Các lỗi thường gặp:

- Git executable không có trong PATH.
- URL hoặc subdirectory sai.
- Ref không tồn tại.
- Runner không có SSH key hoặc token cần thiết.
- Repository private nhưng credential helper/SSH agent chưa được cấu hình.
- Proxy hoặc firewall chặn Git HTTPS/SSH.

Với CI, dùng deploy key hoặc token có quyền đọc repository, thời hạn và phạm vi phù hợp. Không nhúng token trực tiếp vào URL vì URL có thể xuất hiện trong log, process metadata hoặc cache.

## 19. Kiểm tra Git authentication và ref

Đối với SSH source, kiểm tra SSH agent và host key verification. Đối với HTTPS, kiểm tra credential helper hoặc secret injection mà Git CLI sử dụng.

Ví dụ kiểm tra remote/ref trong môi trường đã có quyền:

```bash
git ls-remote https://github.com/acme-platform/terraform-modules.git refs/tags/v2.4.1
```

Lệnh chỉ đọc thông tin remote và giúp xác định ref có tồn tại hay không. Nếu repository private, cần xác thực theo cơ chế Git được tổ chức cho phép.

Không tắt host key verification hoặc TLS verification để khắc phục lỗi authentication. Cập nhật known_hosts/CA trust từ nguồn đáng tin cậy và kiểm tra identity đang được sử dụng.

## 20. Kiểm tra module cache và source metadata

Terraform lưu module đã tải trong thư mục `.terraform/modules`. File `.terraform/modules/modules.json` ghi metadata về module key, source, version và directory được cài đặt.

Khi nghi module không đúng version/source:

- Đối chiếu source/version trong HCL.
- Kiểm tra module metadata trong `.terraform/modules/modules.json`.
- Xác nhận runner đang ở đúng working directory.
- Chạy `terraform init` lại sau khi thay đổi module source/version.
- Dùng `terraform init -upgrade` chỉ khi muốn cập nhật module theo constraint hiện tại.

Module cache không phải nơi lưu state backend. Không sửa trực tiếp `modules.json` để ép Terraform nhận module khác; hãy sửa source/version đúng trong HCL rồi chạy init theo quy trình.

## 21. Chẩn đoán lỗi backend trong lúc init

Backend initialization là một phần của `terraform init`. Lỗi ở đây có thể xảy ra trước khi Terraform tải xong provider hoặc module.

Kiểm tra:

- Backend type và hostname/endpoint.
- Authentication token, cloud role hoặc storage credential.
- Quyền đọc/ghi/list/lock state theo yêu cầu backend.
- Network, DNS, proxy, TLS và CA.
- Backend configuration đã lưu từ lần init trước.
- State migration có đang được yêu cầu hay không.

Phân biệt hai tùy chọn:

- `terraform init -reconfigure`: bỏ qua cấu hình backend đã lưu trước đó và cấu hình lại backend theo cấu hình hiện tại; không yêu cầu migrate state cũ.
- `terraform init -migrate-state`: yêu cầu Terraform di chuyển state hiện có sang backend configuration mới khi phù hợp.

Không dùng `-reconfigure` chỉ để vượt lỗi migration nếu thực tế cần chuyển state. Trước khi đổi backend, xác nhận source/destination, backup, quyền truy cập và kế hoạch migration. Không dùng `-force-copy` nếu chưa review rõ thao tác copy state.

## 22. Network, DNS và proxy

Terraform CLI cần truy cập các endpoint liên quan đến backend, registry, provider package, Git repository và module source. Một runner có thể truy cập GitHub nhưng không truy cập được private registry hoặc package host.

Các biến môi trường proxy thường gặp:

```text
HTTPS_PROXY
HTTP_PROXY
NO_PROXY
```

Kiểm tra hostname đích có được phân giải DNS và kết nối qua proxy/firewall hay không. `NO_PROXY` cần chứa đúng hostname/domain nội bộ cần bypass proxy; cấu hình quá rộng có thể làm request đi sai đường.

Trong môi trường TLS inspection, runner có thể cần CA certificate của tổ chức trong trust store. Cập nhật CA từ nguồn chính thức và kiểm tra certificate chain. Không tắt TLS verification để làm init thành công.

Nếu chỉ một endpoint thất bại, so sánh DNS, proxy, route và firewall cho endpoint đó thay vì thay đổi toàn bộ network policy của runner.

## 23. Chẩn đoán lỗi TLS và certificate

Lỗi như `x509: certificate signed by unknown authority` thường chỉ ra runner không tin cậy CA phát hành certificate hoặc proxy đang thay certificate trong quá trình TLS inspection.

Các bước kiểm tra:

1. Xác nhận hostname trong URL và certificate SAN khớp nhau.
2. Kiểm tra certificate chain và CA root/intermediate.
3. Xác nhận thời gian hệ thống của runner chính xác.
4. Kiểm tra trust store của OS và môi trường Terraform/Git.
5. Nếu có TLS inspection, lấy CA chính thức từ đội network/security và cài vào trust store theo policy.
6. Thử lại endpoint bằng công cụ network được tổ chức cho phép.

Không dùng `-insecure`, bỏ kiểm tra certificate hoặc chấp nhận certificate không xác minh. Điều đó có thể làm lộ token hoặc cài package đã bị thay thế.

## 24. Sử dụng log để điều tra có kiểm soát

Khi thông báo mặc định chưa đủ, có thể tăng mức log Terraform:

```bash
TF_LOG=DEBUG terraform init
```

Hoặc ghi log ra file:

```bash
TF_LOG=DEBUG TF_LOG_PATH=terraform-init.log terraform init
```

Terraform hỗ trợ các mức như `TRACE`, `DEBUG`, `INFO`, `WARN` và `ERROR`; mức chi tiết có thể tạo lượng log lớn. Một số phiên bản hỗ trợ tách log core/provider bằng `TF_LOG_CORE` và `TF_LOG_PROVIDER`.

Log debug có thể chứa URL, metadata request, thông tin cấu hình hoặc dữ liệu nhạy cảm tùy provider và lỗi. Giới hạn người truy cập, retention ngắn và kiểm tra trước khi chia sẻ. Không paste log thô vào issue công khai nếu chưa rà soát token, URL có credential hoặc state-derived values.

Sau khi điều tra, tắt biến `TF_LOG` và xóa log theo chính sách retention sau khi đã giữ bằng chứng cần thiết. Không để debug mode bật mặc định trên production runner.

## 25. Xử lý lỗi quyền ghi và working directory

`terraform init` cần ghi metadata vào thư mục `.terraform`, cập nhật lock file khi được phép và tải provider/module vào cache hoặc working directory. Lỗi permission có thể xuất hiện dù network và credential đều đúng.

Kiểm tra:

- User chạy Terraform có quyền ghi trong repository/working directory không?
- `.terraform` có thuộc owner khác hoặc bị mount read-only không?
- Cache directory có đủ dung lượng và quyền truy cập không?
- `.terraform.lock.hcl` có bị read-only trong khi init cần cập nhật không?
- CI checkout workspace có bị chia sẻ giữa job chạy đồng thời không?

Trong CI, mỗi job nên có working directory riêng hoặc cơ chế isolation phù hợp. Tránh hai job đồng thời cùng sửa `.terraform` và lock file trong một workspace.

Nếu CI chủ ý không cho phép thay đổi lock file, có thể dùng `terraform init -lockfile=readonly` để yêu cầu init không cập nhật lock file. Khi thiếu checksum cần thiết, init sẽ báo lỗi thay vì tự ghi lock file; hãy cập nhật lock file trong quy trình phát triển được kiểm soát.

## 26. Các tùy chọn init và mục đích sử dụng

| Tùy chọn | Mục đích | Lưu ý |
| --- | --- | --- |
| `-upgrade` | Nâng provider/module trong phạm vi constraints | Có thể thay đổi dependency selection và lock file |
| `-reconfigure` | Cấu hình lại backend mà không migrate state cũ | Chỉ dùng khi chủ đích không dùng cấu hình backend đã lưu |
| `-migrate-state` | Di chuyển state sang backend configuration mới | Phải review source/destination và backup |
| `-backend=false` | Bỏ qua backend initialization | Hữu ích cho một số thao tác kiểm tra, không dùng thay init bình thường khi cần state backend |
| `-get=false` | Bỏ qua tải module | Chỉ dùng khi có lý do rõ và module đã sẵn sàng cục bộ |
| `-input=false` | Không hỏi tương tác | CI cần cung cấp đủ mọi input/credentials từ trước |
| `-lockfile=readonly` | Không cập nhật dependency lock file | Phù hợp CI yêu cầu lock file đã được commit |
| `-backend-config` | Cung cấp tham số backend bổ sung | Không truyền secret trên command line hoặc commit file có secret |

Đọc `terraform init -help` theo phiên bản CLI thực tế trước khi dùng tùy chọn. Không kết hợp nhiều flag chỉ để thử vận may; mỗi flag cần có mục đích cụ thể.

## 27. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Provider không tồn tại | Sai namespace/type hoặc source address | Kiểm tra `required_providers` và registry hostname |
| Không có version thỏa constraint | Constraints giữa root và child module xung đột | Dùng `terraform providers`, đối chiếu constraints và release |
| Registry trả 401/403 | Token hết hạn hoặc thiếu quyền | Cấp token đúng scope, kiểm tra hostname và team permissions |
| Registry trả 404 | Sai package address hoặc version không tồn tại | Kiểm tra namespace, tên module/provider và release |
| Timeout khi tải provider | Proxy/firewall/DNS hoặc package host không truy cập được | Kiểm tra network từng endpoint và mirror |
| Checksum mismatch | Package, mirror hoặc lock file không nhất quán | Dừng cài đặt, xác minh nguồn package và checksum |
| Provider không cài trên một OS | Thiếu package cho platform | Bổ sung platform build/mirror và checksum |
| Git clone thất bại | Ref sai, credential hoặc SSH key thiếu | Kiểm tra URL/ref, Git auth và known_hosts |
| Module version không được cập nhật | Cache hoặc selection chưa được nâng | Review constraint và dùng `init -upgrade` khi có chủ đích |
| Backend không khởi tạo | Endpoint, credential, quyền hoặc config cũ | Phân loại backend riêng và chọn reconfigure/migrate đúng trường hợp |
| TLS certificate error | CA chưa tin cậy hoặc TLS inspection | Cập nhật CA trust hợp lệ, không tắt verification |
| Permission denied khi init | Workspace/cache read-only hoặc owner sai | Sửa quyền đúng thư mục và tách workspace CI |

## 28. Checklist trước khi kết luận lỗi init đã được xử lý

- [ ] Đang chạy đúng Terraform CLI version và đúng root module.
- [ ] Đã xác định lỗi thuộc backend, provider, module, Git hay network/TLS.
- [ ] Backend hostname, credentials và quyền state đã được xác minh.
- [ ] Provider source address và version constraints nhất quán.
- [ ] `.terraform.lock.hcl` được review và không bị sửa để bỏ qua checksum.
- [ ] Các platform mục tiêu có provider package/checksum phù hợp.
- [ ] Private registry token có quyền đọc đúng package.
- [ ] Git module URL, subdirectory, ref và authentication hợp lệ.
- [ ] Proxy, DNS, firewall và CA trust được kiểm tra theo hostname đích.
- [ ] Cache và `.terraform` chỉ được làm sạch sau khi xác định đúng phạm vi.
- [ ] `-upgrade`, `-reconfigure` hoặc `-migrate-state` chỉ dùng đúng mục đích.
- [ ] Debug log được bảo vệ và không để lộ token/state.
- [ ] Diff lock file và module metadata được review sau init.
- [ ] CI runner dùng working directory riêng và credential tối thiểu.

## 29. Kết luận

Lỗi `terraform init` thường thuộc một trong các lớp: backend, provider, module, Git authentication, network/DNS/proxy/TLS hoặc quyền ghi working directory. Hãy đọc thông báo để phân loại trước khi thay đổi cấu hình. Provider source/version được kiểm soát bằng `required_providers` và `.terraform.lock.hcl`; module registry dùng source/version, còn Git module dùng URL và `ref`. Private registry và backend có thể yêu cầu credentials cùng quyền khác nhau.

Chỉ dùng `-upgrade` khi chủ đích cập nhật dependencies; phân biệt `-reconfigure` với `-migrate-state`; giữ checksum và TLS verification như các kiểm soát supply-chain. Khi cần debug, dùng log có thời hạn và bảo vệ dữ liệu nhạy cảm. Sau khi init thành công, review lock file, module metadata và dependency changes trước khi tiếp tục validate/plan. Cách chẩn đoán theo từng lớp giúp xử lý lỗi có căn cứ và giữ môi trường Terraform có thể tái lập.
