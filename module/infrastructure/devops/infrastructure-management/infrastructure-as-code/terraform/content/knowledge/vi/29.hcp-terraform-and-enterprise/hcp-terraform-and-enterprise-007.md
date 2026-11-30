# Tổ chức module cùng provider nội bộ qua Registry phù hợp

## 1. Vì sao cần Registry nội bộ?

Khi nhiều nhóm cùng dùng Terraform, cấu hình mạng, IAM, logging, database và các provider tích hợp nội bộ thường được lặp lại giữa nhiều repository. Nếu mỗi nhóm sao chép HCL, các bản sao sẽ dần khác nhau: một nơi đã sửa lỗi bảo mật, nơi khác vẫn dùng cấu hình cũ; một nhóm nâng provider, nhóm khác không biết có phiên bản mới.

Registry nội bộ tạo một điểm phân phối có kiểm soát cho module và provider. Nhóm nền tảng có thể phát hành phiên bản dùng chung, công bố tài liệu và giới hạn quyền truy cập. Nhóm ứng dụng chỉ cần khai báo source cùng version constraint để sử dụng.

Trong HCP Terraform và Terraform Enterprise, Private Registry hỗ trợ chia sẻ module và provider trong phạm vi tổ chức. Tuy nhiên, module và provider là hai loại gói khác nhau, có cách xây dựng, phát hành và khai báo source riêng. Cần chọn đúng registry và quy trình cho từng loại.

## 2. Phân biệt module registry và provider registry

| Thành phần | Vai trò | Ví dụ nội dung được chia sẻ |
| --- | --- | --- |
| Private Module Registry | Phân phối cấu hình Terraform có thể tái sử dụng | VPC, subnet, application stack, database baseline |
| Private Provider Registry | Phân phối plugin provider để Terraform giao tiếp với API | Provider cho cloud nội bộ, nền tảng private cloud hoặc dịch vụ doanh nghiệp |
| Git repository | Lưu source code và lịch sử phát triển | HCL của module hoặc source code provider |
| Provider mirror | Phân phối/caching provider package cho CLI theo chính sách cài đặt | Bản ZIP provider trong filesystem hoặc network mirror |

Module là mã HCL được gọi bằng `module` block. Provider là plugin được khai báo trong `required_providers` và dùng qua resource/data source. Private Registry có thể quản lý cả hai, nhưng source address, metadata và cách publish khác nhau.

Không nên coi Git repository, Private Registry và provider mirror là cùng một khái niệm. Git là nơi phát triển/lưu source; registry cung cấp địa chỉ và phiên bản để Terraform tìm gói; mirror là một cơ chế phân phối provider package ở cấp CLI.

## 3. Mô hình tổ chức Registry trong HCP Terraform

Private Registry trong HCP Terraform/Terraform Enterprise gắn với một organization. Các module và provider được công bố dưới namespace của tổ chức, giúp người dùng tìm kiếm và tham chiếu bằng địa chỉ nhất quán.

Một mô hình tổ chức tham khảo:

```text
HCP Terraform organization: acme-platform
  Private Module Registry
    network / aws
    application / aws
    database / aws
    observability / aws

  Private Provider Registry
    acme-platform / internal-cloud
    acme-platform / service-catalog

  Teams and permissions
    platform-team
    security-team
    application-teams
```

Tên tổ chức và package trong sơ đồ chỉ là ví dụ. Nên thống nhất namespace, cách đặt tên, nhóm owner và phạm vi người dùng trước khi publish số lượng lớn module/provider.

HCP Terraform Private Registry phù hợp khi tổ chức cần trải nghiệm discovery và versioning tập trung. Với Terraform Enterprise self-hosted, hostname registry là hostname của instance doanh nghiệp thay vì `app.terraform.io`.

## 4. Source address của private module

Module trong private registry của HCP Terraform thường dùng địa chỉ có cấu trúc:

```text
<hostname>/<organization>/<module-name>/<provider>
```

Ví dụ source address:

```hcl
module "network" {
  source  = "app.terraform.io/acme-platform/network/aws"
  version = "~> 2.4"

  name       = "catalog-prod"
  cidr_block = "10.40.0.0/16"
}
```

Trong ví dụ:

- `app.terraform.io` là hostname HCP Terraform.
- `acme-platform` là organization.
- `network` là tên module.
- `aws` là provider được module hướng tới.
- `version` giới hạn các bản phát hành module được phép chọn.

Với Terraform Enterprise, thay hostname bằng hostname registry của instance, ví dụ `tfe.example.internal`. Không tự thêm URL Git hoặc đường dẫn thư mục vào source address của registry module.

## 5. Source address của private provider

Private provider có source address theo cấu trúc:

```text
<hostname>/<namespace>/<provider-type>
```

Ví dụ:

```hcl
terraform {
  required_providers {
    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = "~> 1.3"
    }
  }
}

provider "internalcloud" {
  endpoint = var.internal_api_endpoint
}
```

`namespace` và `provider-type` là các thành phần định danh provider trong registry. Tên local provider (`internalcloud`) có thể trùng provider type để dễ đọc, nhưng source address vẫn là định danh đầy đủ mà Terraform dùng để tìm package.

Nếu dùng provider từ Terraform Enterprise, hostname phải trỏ đến registry của instance đó. Tất cả root module và module con cần khai báo source address nhất quán để tránh Terraform hiểu cùng một provider như hai package khác nhau.

## 6. Chuẩn hóa cấu trúc module trước khi publish

Một module nội bộ nên có cấu trúc dễ đọc và kiểm thử. Ví dụ:

```text
terraform-aws-network/
  main.tf
  variables.tf
  outputs.tf
  versions.tf
  README.md
  CHANGELOG.md
  examples/
    basic/
      main.tf
      outputs.tf
    private-subnets/
      main.tf
  tests/
    network.tftest.hcl
```

Các file chính:

- `main.tf`: resource và module composition.
- `variables.tf`: input contract, type, validation và description.
- `outputs.tf`: các giá trị công khai cần thiết.
- `versions.tf`: Terraform version và provider requirements.
- `README.md`: cách sử dụng, input/output, ví dụ và giới hạn.
- `CHANGELOG.md`: thay đổi theo từng release.
- `examples/`: root module mẫu để consumer có thể chạy thử.
- `tests/`: kiểm thử hành vi module.

Private Module Registry chủ yếu giúp tìm và phân phối module; chất lượng nội dung vẫn do nhóm phát triển chịu trách nhiệm. Trước khi publish, cần kiểm tra module có thể được dùng từ một root module độc lập và không phụ thuộc file cục bộ chỉ tồn tại trên máy tác giả.

## 7. Quy ước tên module và namespace

Tên module nên phản ánh chức năng và provider đích. Một quy ước phổ biến cho repository module là `terraform-<provider>-<name>`, ví dụ `terraform-aws-network`. Tên hiển thị trong registry thường được xác định từ metadata/repository naming convention của quy trình publish.

Nên áp dụng các quy tắc:

- Một module tập trung vào một năng lực hoặc mẫu kiến trúc rõ ràng.
- Tên không gắn với tên cá nhân hoặc sprint.
- Không tạo nhiều module chỉ khác nhau ở một biến mặc định nếu có thể dùng input contract chung.
- Tách module dùng chung khỏi root module triển khai của một ứng dụng cụ thể.
- Đặt owner/team và kênh hỗ trợ cho từng module.
- Tránh tên mơ hồ như `common`, `utils` hoặc `misc` nếu phạm vi không rõ.

Namespace provider cũng cần có owner. Chỉ một nhóm được chỉ định mới nên có quyền phát hành provider dưới namespace chính thức.

## 8. Kết nối VCS để phát hành private module

Private Module Registry có thể tích hợp repository VCS để theo dõi các phiên bản module. Quy trình thường gồm:

1. Kết nối HCP Terraform/Terraform Enterprise với VCS provider theo quyền đã được phê duyệt.
2. Chọn repository module và xác nhận tên/metadata phù hợp quy ước registry.
3. Tạo tag phát hành theo version, thường theo Semantic Versioning.
4. Để registry nhận diện tag và công bố version.
5. Kiểm tra module xuất hiện đúng organization, provider type và version.
6. Thử gọi module từ một root module độc lập.

VCS integration giúp đồng bộ release với Git tag và commit. Nó không thay thế code review, test, bảo vệ branch hoặc quy trình phê duyệt phát hành.

Quyền OAuth/app của VCS chỉ nên có phạm vi cần thiết để đọc repository được kết nối và thực hiện thao tác publish mà nền tảng yêu cầu. Không dùng tài khoản cá nhân làm integration identity dài hạn nếu tổ chức có thể dùng app/service identity được quản lý.

## 9. Phiên bản module và Semantic Versioning

Module nên phát hành version có quy tắc rõ ràng:

- **MAJOR:** thay đổi không tương thích, như xóa input/output, đổi kiểu hoặc thay đổi semantics quan trọng.
- **MINOR:** bổ sung tính năng tương thích ngược, như thêm input có default hợp lý hoặc thêm output.
- **PATCH:** sửa lỗi không làm thay đổi contract theo cách phá vỡ consumer.

Ví dụ release:

```text
v1.2.0  thêm hỗ trợ subnet tags
v1.2.1  sửa lỗi tính CIDR cho private subnet
v2.0.0  đổi cấu trúc input network_policy không tương thích
```

Consumer có thể giới hạn version:

```hcl
module "network" {
  source  = "app.terraform.io/acme-platform/network/aws"
  version = "~> 1.2"
}
```

`~> 1.2` cho phép các bản tương thích trong nhánh `1.x` theo pessimistic constraint. Nếu cần cố định một release cụ thể, dùng version chính xác như `1.2.1`. Chọn constraint dựa trên chính sách nâng cấp của root module, không dùng dải quá rộng mà không có kiểm thử.

Terraform provider lock file `.terraform.lock.hcl` khóa lựa chọn provider, không khóa phiên bản module. Module version cần được quản lý bằng `version` trong module block và quy trình review HCL.

## 10. Publish provider nội bộ

Provider là plugin thực thi bằng mã, không chỉ là tập HCL. Để phát hành private provider, nhóm cần xây dựng binary tương thích với Terraform Plugin Protocol mà provider hỗ trợ, sau đó publish metadata và package cho registry.

Quy trình tổng quát:

1. Phát triển provider source và xác định provider source address chính thức.
2. Kiểm tra unit, acceptance và integration tests theo phạm vi phù hợp.
3. Build binary cho các hệ điều hành/kiến trúc tổ chức hỗ trợ.
4. Tạo release metadata gồm version, protocol/platform và thông tin package/checksum cần thiết.
5. Ký hoặc xác minh package theo chính sách supply-chain của tổ chức.
6. Publish release vào private provider registry bằng workflow/API được nền tảng hỗ trợ.
7. Kiểm tra registry hiển thị đúng version và platform package.
8. Cài thử bằng một root module độc lập trên từng nền tảng mục tiêu.

Không dùng cùng quy trình publish module VCS tag cho provider binary. Private provider registry cần package và metadata cài đặt; chi tiết upload/API phụ thuộc phiên bản HCP Terraform hoặc Terraform Enterprise. Dùng tài liệu của instance đang vận hành để xác nhận endpoint và payload thay vì tự đoán.

## 11. Đảm bảo provider package có thể cài trên nền tảng mục tiêu

Provider release cần công bố những platform mà tổ chức thực sự hỗ trợ, chẳng hạn `linux_amd64`, `linux_arm64`, `darwin_arm64` hoặc `windows_amd64`. Không phải mọi provider đều có binary cho mọi platform.

Trước khi publish:

- Xác định danh sách OS/architecture của developer workstation và CI runner.
- Build hoặc thu thập package cho từng platform.
- Tạo checksum chính xác cho từng archive.
- Công bố metadata phù hợp với registry protocol.
- Kiểm tra chữ ký/package integrity theo chính sách.
- Thử `terraform init` từ một máy sạch không có provider cache.

Nếu thiếu package cho một platform, người dùng trên platform đó có thể không cài được provider dù version đã xuất hiện trong registry. Ghi rõ platform được hỗ trợ trong release notes và không tuyên bố tương thích rộng hơn bằng chứng build/test.

## 12. Khai báo và sử dụng module/provider cùng nhau

Một root module có thể dùng private module và private provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = "~> 1.3"
    }
  }
}

provider "internalcloud" {
  endpoint = var.internal_api_endpoint
}

module "service_network" {
  source  = "app.terraform.io/acme-platform/network/internalcloud"
  version = "~> 2.1"

  project_id = var.project_id
  cidr       = var.network_cidr
}
```

Source address và tên provider trong ví dụ là minh họa. Module cần hỗ trợ đúng provider source address và version tương thích. Khi module dùng provider configuration từ caller, root module phải truyền provider phù hợp qua `providers` map nếu cần.

## 13. Provider requirements trong module con

Module con cần khai báo provider source address để Terraform biết provider nào quản lý resource. Thông thường, module con nên đặt minimum version phù hợp với tính năng nó dùng; root module chịu trách nhiệm chọn phiên bản cụ thể thông qua constraint và lock file.

Ví dụ trong module:

```hcl
terraform {
  required_providers {
    internalcloud = {
      source  = "app.terraform.io/acme-platform/internalcloud"
      version = ">= 1.3.0"
    }
  }
}
```

Không khai báo source address khác nhau cho cùng một provider chỉ vì module nằm trong repository khác. Nếu một module cần alias provider, khai báo `configuration_aliases` phù hợp và tài liệu hóa provider mapping mà caller phải truyền.

Ví dụ root module truyền alias:

```hcl
module "regional_network" {
  source = "app.terraform.io/acme-platform/network/internalcloud"

  providers = {
    internalcloud = internalcloud.region_a
  }

  project_id = var.project_id
  cidr       = var.network_cidr
}
```

Alias `internalcloud.region_a` phải được cấu hình trong root module. Không đặt credential riêng trong module tái sử dụng; để caller cấp provider configuration và identity.

## 14. Xác thực để tải private module và provider

Terraform CLI cần được xác thực với HCP Terraform/Terraform Enterprise để tải nội dung private registry mà người dùng có quyền truy cập. Có thể dùng `terraform login` cho phiên làm việc tương tác; lệnh này mở luồng cấp token và lưu credentials trong file CLI configuration của người dùng.

Trong CI, không chạy login tương tác. Dùng token được cấp qua secret store hoặc cơ chế credential phù hợp, ví dụ biến môi trường có tên theo hostname:

```text
TF_TOKEN_app_terraform_io
```

Với Terraform Enterprise, tên biến môi trường cần phản ánh hostname registry theo quy tắc Terraform CLI. Token chỉ nên có quyền cần thiết để truy cập organization/registry; không đưa token vào HCL, `.tfvars`, Git hoặc command line có thể bị ghi log.

File credentials của CLI cũng là dữ liệu nhạy cảm. Không commit file đó, không chia sẻ profile giữa người dùng và không đưa vào image runner dùng chung nếu chưa có kiểm soát.

## 15. Quản trị quyền publish và quyền consume

Tách vai trò phát hành khỏi vai trò sử dụng giúp giảm nguy cơ package bị thay thế ngoài quy trình:

| Vai trò | Quyền phù hợp |
| --- | --- |
| Module maintainer | Sửa source, review, tạo tag release theo quy trình |
| Provider maintainer | Build, ký/kiểm tra và publish provider release |
| Registry administrator | Quản lý cấu hình registry, integration và quyền truy cập |
| Consumer team | Đọc/tải module/provider mà team được phép sử dụng |
| Security/release reviewer | Kiểm tra nguồn gốc, checksum, release notes và approval |

Quyền cụ thể phụ thuộc HCP Terraform/Terraform Enterprise edition và cấu hình organization/team. Hãy kiểm tra quyền thực tế trên organization, team, workspace và registry; không giả định mọi thành viên đều được publish hoặc mọi token đều có cùng phạm vi.

Nên dùng service identity cho automation phát hành, giới hạn quyền repository và registry, bật audit log và yêu cầu review trước khi cấp quyền publish. Consumer nên chỉ có quyền đọc những package cần dùng.

## 16. Phân biệt Registry module với Git source

Module có thể được gọi trực tiếp từ Git:

```hcl
module "network" {
  source = "git::https://github.com/acme-platform/terraform-aws-network.git?ref=v2.4.1"
}
```

Git source phù hợp khi cần dùng repository trực tiếp hoặc registry chưa được cấu hình. Tuy nhiên, consumer cần biết URL repository và ref; trải nghiệm discovery, version listing và metadata có thể không tập trung như private registry.

Private Registry cung cấp source address ổn định theo organization/module/provider và version được công bố. Nó phù hợp với module được nhiều nhóm dùng như sản phẩm nội bộ.

Với Git source, ưu tiên tag release bất biến hoặc commit SHA thay vì branch di chuyển như `main`. Với registry module, dùng version constraint và release policy. Cả hai trường hợp đều cần review source code và kiểm thử.

## 17. Phân biệt Private Provider Registry với provider mirror

Provider mirror được cấu hình trong Terraform CLI config để kiểm soát nơi CLI tải provider package. Ví dụ:

```hcl
provider_installation {
  filesystem_mirror {
    path    = "C:/terraform/provider-mirror"
    include = ["app.terraform.io/acme-platform/*"]
  }

  direct {
    exclude = ["app.terraform.io/acme-platform/*"]
  }
}
```

Đây là ví dụ cấu hình CLI trên Windows; đường dẫn và pattern cần phù hợp môi trường thực tế. Mirror phân phối/caching provider package cho CLI, còn Private Provider Registry là dịch vụ quản lý version và metadata provider. Một tổ chức có thể dùng private registry làm nguồn chuẩn và mirror nội bộ để đáp ứng yêu cầu mạng/kiểm soát cài đặt.

Không đặt cấu hình `provider_installation` trong `terraform {}` của root module. Đây là cấu hình phía CLI, thường nằm trong file CLI config của người dùng hoặc runner.

## 18. Quy trình CI/CD phát hành module

Một pipeline phát hành module nên thực hiện các bước:

1. Kiểm tra branch/tag và quyền tạo release.
2. Chạy `terraform fmt -check`.
3. Chạy `terraform validate` trong root module và các examples.
4. Chạy `terraform test` với mock provider và integration test sandbox nếu phù hợp.
5. Kiểm tra README, input/output contract và changelog.
6. Review breaking change và SemVer.
7. Tạo tag release bất biến.
8. Xác nhận private registry đã nhận version mới.
9. Thử cài module từ root module sạch.
10. Công bố release notes và thông báo consumer theo quy trình nội bộ.

Không tự động phát hành mọi commit lên registry dùng chung. Registry version nên đại diện cho một snapshot source đã được review và có thể truy vết về commit.

## 19. Quy trình CI/CD phát hành provider

Provider pipeline cần thêm bước build và xác minh binary:

1. Chạy unit test, acceptance test và kiểm tra tương thích Terraform Plugin Protocol.
2. Build binary cho danh sách platform được hỗ trợ.
3. Tạo archive và checksum cho từng platform.
4. Ký package hoặc checksum theo chính sách supply-chain nếu tổ chức yêu cầu.
5. Tạo release metadata với version và platform.
6. Publish vào private provider registry bằng API/workflow được hỗ trợ.
7. Kiểm tra release metadata, package URL và checksum.
8. Cài thử trên runner sạch cho từng OS/architecture.
9. Chạy test với root module tiêu thụ provider.
10. Lưu provenance, build artifact, approval và log phát hành.

Provider release là phần mềm thực thi trên máy runner. Cần bảo vệ build runner, dependency, signing key và token publish như thành phần supply-chain quan trọng.

## 20. Quản lý version, compatibility và deprecation

Registry giúp phân phối version, nhưng không tự quyết định module/provider có tương thích với consumer hay không.

Đối với module:

- Ghi rõ Terraform CLI và provider version tối thiểu.
- Kiểm thử examples trước khi publish.
- Giữ input/output contract ổn định trong một major version.
- Dùng `moved` block khi thay đổi resource address cần hỗ trợ migration.
- Công bố migration guide cho breaking change.

Đối với provider:

- Ghi rõ Terraform CLI/Plugin Protocol tương thích.
- Kiểm tra schema và hành vi resource/data source giữa các version.
- Giữ source address ổn định.
- Không thay nội dung binary của cùng một version.
- Công bố platform support và upgrade notes.

Khi ngừng hỗ trợ một version, thông báo thời gian deprecation, version thay thế và bước migration. Không xóa một version đang được consumer production dùng nếu chưa đánh giá tác động và chính sách lưu trữ của registry.

## 21. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `terraform init` không tìm thấy module | Sai hostname, organization, module name hoặc provider segment | Đối chiếu source address và version đã publish |
| Không truy cập được private registry | Token thiếu quyền, hết hạn hoặc hostname sai | Xác thực lại bằng credential được cấp và kiểm tra team/organization access |
| Provider không được tìm thấy | Sai namespace/type hoặc provider release chưa publish | Kiểm tra `required_providers` và registry metadata |
| Provider cài được trên Linux nhưng lỗi Windows/macOS | Thiếu package cho OS/architecture | Bổ sung platform release và checksum |
| Module version mới không xuất hiện | Tag chưa theo quy ước hoặc registry chưa đồng bộ | Kiểm tra VCS tag, naming convention và trạng thái publish |
| Consumer dùng module version không mong muốn | Version constraint quá rộng hoặc chưa review nâng cấp | Thu hẹp constraint và kiểm tra diff HCL |
| Module con xung đột provider source/version | Source address hoặc constraints không nhất quán | Chuẩn hóa provider source và giải quyết constraint ở root module |
| CLI dùng provider từ nguồn không mong muốn | CLI installation/mirror config có rule khác | Kiểm tra Terraform CLI config và provider installation method |
| Token publish xuất hiện trong log | Secret injection hoặc shell tracing không an toàn | Revoke/rotate token, hạn chế log và sửa pipeline |

## 22. Checklist trước khi đưa Registry vào sử dụng

- [ ] Đã xác định module registry, provider registry hay provider mirror cần dùng.
- [ ] Organization/hostname và namespace được chuẩn hóa.
- [ ] Source address được ghi đúng trong module block và `required_providers`.
- [ ] Module có README, examples, tests và changelog.
- [ ] Provider có release metadata và package cho platform mục tiêu.
- [ ] Module/provider version tuân theo SemVer và release policy.
- [ ] Module version được pin bằng `version`; provider version được quản lý bằng constraint và lock file.
- [ ] VCS integration và service identity có quyền tối thiểu.
- [ ] Consumer token chỉ có quyền đọc package cần thiết.
- [ ] Publish permission tách khỏi consume permission.
- [ ] CI kiểm thử trước publish và lưu provenance.
- [ ] Provider package/checksum/signature được xác minh theo policy.
- [ ] Terraform CLI trên developer/runner xác thực an toàn.
- [ ] Registry access, release và download có audit phù hợp.
- [ ] Có quy trình deprecation, upgrade và xử lý sự cố package.

## 23. Kết luận

HCP Terraform và Terraform Enterprise Private Registry giúp tổ chức phân phối module và provider nội bộ qua source address và version có quản trị. Module registry phù hợp để chia sẻ HCL có thể tái sử dụng, thường được phát hành qua VCS tag; provider registry phân phối plugin binary cùng metadata và package cho từng platform. Hai loại package cần quy trình build, kiểm thử và publish riêng.

Hãy chuẩn hóa namespace, source address, versioning, quyền publish/consume và cách xác thực CLI. Module cần contract, examples, tests và changelog; provider cần binary, platform coverage, checksum và quy trình supply-chain. Dùng registry như nguồn phát hành chính thức, giữ Git làm nơi phát triển và dùng provider mirror khi cần kiểm soát phân phối ở cấp CLI. Khi mỗi version gắn với source, owner, test và approval rõ ràng, các nhóm có thể tái sử dụng hạ tầng nội bộ mà vẫn kiểm soát được tương thích và rủi ro vận hành.
