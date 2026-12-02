# Terraform Alibaba Cloud provider và cấu hình xác thực

## 1. Mục tiêu học tập và bối cảnh

Khi triển khai VPC, ECS, OSS, RDS hoặc ACK trên Alibaba Cloud bằng thao tác tay, các môi trường dev, staging và production có thể khác nhau khó kiểm soát. **Infrastructure as Code (IaC)** giúp mô tả trạng thái hạ tầng mong muốn bằng mã, đưa thay đổi qua review và áp dụng lặp lại. **Terraform** là công cụ IaC khai báo; **Alibaba Cloud provider** là plugin giúp Terraform đọc và thao tác các tài nguyên thông qua Alibaba Cloud APIs.

Bài này thuộc chương **IaC và tự động hóa** của module `CLOUD_PROVIDERS_ALIBABA`, liên hệ với việc thiết kế hạ tầng an toàn, mở rộng được, có giám sát và quản lý chi phí trên Alibaba Cloud. Trọng tâm là **khai báo provider, kiểm soát phiên bản, lựa chọn region và cấu hình danh tính xác thực** trước khi quản lý hạ tầng thực tế.

Sau bài học, người học có thể:

1. Phân biệt Terraform Core, provider, resource, data source, backend và state.
2. Khai báo `aliyun/alicloud` trong `required_providers` và kiểm soát version.
3. Cấu hình xác thực qua môi trường, profile, ECS instance RAM role, AssumeRole/STS và OIDC.
4. Thiết kế quyền RAM tối thiểu cho local development và CI/CD.
5. Viết cấu hình Terraform tạo VPC/vSwitch và thực hiện chu trình `init → validate → plan → apply`.
6. Tách quyền provider khỏi quyền backend lưu state trên OSS, xác định rủi ro lộ secret và xử lý lỗi xác thực.

**Lưu ý:** ví dụ triển khai sử dụng tài khoản/region lab có quyền phù hợp. Chỉ chạy `apply` hoặc `destroy` với tài nguyên được phép và đã xem trước kế hoạch thay đổi.

## 2. Provider đứng ở đâu trong Terraform?

```mermaid
flowchart LR
    A[HCL files: *.tf] --> B[Terraform Core]
    C[(State / Backend)] <--> B
    B --> D[Alibaba Cloud provider]
    E[RAM identity / STS / OIDC] --> D
    D --> F[Alibaba Cloud API]
    F --> G[VPC, ECS, OSS, RDS, ACK...]
```

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Terraform Core** | Đọc mã HCL, xác định thay đổi và thứ tự phụ thuộc | `terraform plan` |
| **Provider** | Kết nối API của nền tảng và quản lý schema tài nguyên | `aliyun/alicloud` |
| **Resource** | Đối tượng Terraform quản lý vòng đời tạo/sửa/xóa | `alicloud_vpc` |
| **Data source** | Đọc trạng thái đối tượng có sẵn | `data "alicloud_zones"` |
| **State** | Ánh xạ địa chỉ resource trong mã tới ID tài nguyên thật | `terraform.tfstate` |
| **Backend** | Nơi lưu state và phối hợp truy cập state | Local hoặc OSS |
| **RAM/STS/OIDC** | Cấp danh tính và giới hạn thao tác API | RAM role, OIDC federation |

Terraform so sánh **cấu hình mong muốn**, **state** và **trạng thái đọc từ API**. Bản kế hoạch `plan` đề xuất những gì sẽ tạo, cập nhật, thay thế hoặc xóa. `apply` thực thi các thao tác mà identity hiện tại có quyền làm.

**Provider và backend xác thực độc lập:** provider cần quyền đọc/ghi tài nguyên Alibaba Cloud; backend OSS cần quyền đọc/ghi object state, và có thể cần quyền Tablestore để khóa state. Có quyền tạo VPC chưa đồng nghĩa có quyền đọc bucket chứa state.

## 3. Khai báo đúng Alibaba Cloud provider

Ví dụ file `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3.0"
    }
  }
}
```

Tên local của provider là `alicloud`; địa chỉ Registry là **`aliyun/alicloud`**. Định danh resource thường bắt đầu bằng `alicloud_`, chẳng hạn `alicloud_vpc`. Trong Terraform Registry, nhánh `2.3.0` đã được công bố vào tháng 11/2026; ràng buộc `~> 2.3.0` cho phép các bản vá trong dòng `2.3.x`. Đối với dự án đã dùng provider nhánh 1.x, phải xem changelog và hướng dẫn migration trước khi nâng lên 2.x.

Không nên dùng phiên bản provider ngầm định, vì cấu hình có thể hoạt động khác nhau trên máy developer và CI. Sau `terraform init`, Terraform ghi bản provider/checksum đã chọn trong **`.terraform.lock.hcl`**. Thông thường nên đưa lockfile vào Git để cùng một mã được kiểm tra với cùng bộ plugin. Khi chủ động nâng cấp, dùng `terraform init -upgrade` rồi review thay đổi lockfile và `plan`.

| Lệnh | Ý nghĩa |
| --- | --- |
| `terraform version` | Xem phiên bản Terraform và provider đã cài |
| `terraform providers` | Kiểm tra provider mà root/child modules yêu cầu |
| `terraform init` | Khởi tạo backend, tải provider, dùng lockfile nếu phù hợp |
| `terraform init -upgrade` | Chủ động cho phép nâng provider trong version constraint |
| `terraform validate` | Kiểm tra syntax/schema, không bảo đảm API và quyền sẽ thành công |

## 4. Region, zone và provider alias

File `provider.tf`:

```hcl
variable "region" {
  description = "Alibaba Cloud region for the deployment"
  type        = string
  default     = "ap-southeast-1"
}

provider "alicloud" {
  region = var.region
}
```

Region như `ap-southeast-1` chứa nhiều zone. VSwitch và một số dịch vụ nằm trong zone cụ thể; không mặc nhiên suy ra zone từ region. Trong tài liệu provider hiện hành, nếu không đặt `region` trong provider hoặc environment, có thể dùng giá trị mặc định `cn-beijing`. **Luôn đặt region rõ ràng** để không tạo resource nhầm khu vực.

Nếu cần sử dụng nhiều region:

```hcl
provider "alicloud" {
  region = "ap-southeast-1"
}

provider "alicloud" {
  alias  = "backup"
  region = "ap-southeast-2"
}

resource "alicloud_vpc" "primary" {
  vpc_name   = "tf-primary-lab"
  cidr_block = "10.60.0.0/16"
}

resource "alicloud_vpc" "backup" {
  provider   = alicloud.backup
  vpc_name   = "tf-backup-lab"
  cidr_block = "10.61.0.0/16"
}
```

Không khai báo `provider =` thì resource dùng cấu hình mặc định; `provider = alicloud.backup` buộc dùng alias. Mỗi cấu hình alias có thể cần role/account riêng nếu quản lý đa tài khoản. Với child module, truyền provider mapping tường minh và khai báo `configuration_aliases` khi module thật sự dùng alias. Không nên dựa vào profile “đang đăng nhập” mà không ghi rõ region và mục tiêu triển khai.

## 5. Các cách xác thực được hỗ trợ

Provider cần credential để ký API request. Theo tài liệu xác thực Alibaba Cloud hiện hành, các lựa chọn chính gồm:

| Phương thức | Nguồn credential | Dùng trong hoàn cảnh nào? | Cân nhắc bảo mật |
| --- | --- | --- | --- |
| AccessKey qua môi trường | RAM user hoặc STS AccessKey + secret + token | Lab local, runner có secret store | Không lưu vào Git/log, dùng quyền tối thiểu |
| Shared profile | Alibaba Cloud CLI configuration/profile | Dev quản lý nhiều môi trường/account | Bảo vệ file profile, kiểm tra danh tính |
| ECS instance RAM role | STS credential từ ECS instance metadata | Runner Terraform trên ECS | Bảo vệ runner/metadata, hạn chế quyền role |
| AssumeRole | Identity nguồn assume RAM role đích qua STS | CI/CD, đa tài khoản | Trust policy, quyền STS và role policy |
| OIDC AssumeRole | OIDC token đổi lấy credential tạm | ACK RRSA hoặc federated CI | Trust subject/audience, token file |
| Credential URI | Dịch vụ credential riêng cấp token | Runner có broker nội bộ | Bảo vệ endpoint, token và transport |
| Cloud Shell | Credential được nền tảng cấp theo session | Thực hành hoặc tác vụ ops | Kiểm tra identity/account trước apply |

**Ưu tiên trong production:** RAM role, AssumeRole hoặc OIDC thay cho AccessKey dài hạn. Credential tạm giảm thời gian hữu dụng nếu bị rò rỉ, nhưng không thay thế việc đặt quyền tối thiểu và kiểm soát người được phép chạy mã trên runner.

### 5.1. Thứ tự nguồn credential

Tài liệu Alibaba Cloud mô tả provider tìm cấu hình credential được khai báo trực tiếp trong provider trước, sau đó tới biến môi trường, shared configuration và những phương thức dự phòng tùy cấu hình. Vì vậy:

- `access_key` và `secret_key` đặt trực tiếp trong provider có thể được ưu tiên so với environment.
- Biến environment còn sót từ tài khoản khác có thể làm profile không hoạt động như kỳ vọng.
- `ecs_role_name` chỉ có ý nghĩa khi Terraform chạy trong môi trường ECS có role gắn đúng.
- Các cấu hình `assume_role` hoặc `assume_role_with_oidc` cần role/trust tương thích, không chỉ một AccessKey hay token bất kỳ.

Để tránh nhầm account, chọn **một phương thức xác thực chính trong mỗi runner/môi trường**, kiểm tra danh tính thực tế trước `apply` và không cấu hình dự phòng không cần thiết.

## 6. Xác thực bằng biến môi trường

Cấu hình provider chỉ chứa region:

```hcl
provider "alicloud" {
  region = var.region
}
```

Trên Linux/macOS, có thể khai báo biến trong session:

```bash
# Chỉ là placeholder; lấy giá trị thật từ kho secret được phép.
export ALICLOUD_ACCESS_KEY="<ACCESS_KEY_ID>"
export ALICLOUD_SECRET_KEY="<ACCESS_KEY_SECRET>"
export ALICLOUD_REGION="ap-southeast-1"

# Nếu dùng một bộ STS credential tạm, cần thêm token cùng session:
# export ALICLOUD_SECURITY_TOKEN="<STS_TOKEN>"

terraform init
terraform validate
terraform plan
```

Trên PowerShell:

```powershell
$env:ALICLOUD_ACCESS_KEY = "<ACCESS_KEY_ID>"
$env:ALICLOUD_SECRET_KEY = "<ACCESS_KEY_SECRET>"
$env:ALICLOUD_REGION = "ap-southeast-1"

# Nếu dùng STS:
# $env:ALICLOUD_SECURITY_TOKEN = "<STS_TOKEN>"

terraform init
terraform validate
terraform plan
```

Các dấu `<...>` chỉ chỗ thay giá trị, **không phải credential thật**. Biến môi trường giảm nguy cơ commit secret trong HCL, nhưng vẫn có thể bị lộ qua process, shell history, debug log hoặc bản ghi CI. Nên inject từ secret manager và thu hồi token sau khi hoàn tất.

Nếu dùng STS, phải dùng đồng bộ AccessKey ID, AccessKey secret và SecurityToken của cùng một phiên còn hạn. Trộn SecurityToken với AccessKey dài hạn khác có thể gây lỗi xác thực. Không dùng AccessKey của tài khoản root/main account để triển khai thông thường.

### 6.1. Phân biệt biến Terraform và biến provider

`TF_VAR_region` truyền giá trị cho `var.region` trong HCL; `ALICLOUD_REGION` là biến provider có thể đọc trực tiếp. Tương tự, `ALICLOUD_ACCESS_KEY` là một nguồn xác thực provider, không cần khai báo `variable "access_key"` trong file Terraform.

```bash
export TF_VAR_region="ap-southeast-1"
export ALICLOUD_REGION="ap-southeast-1"
```

Không truyền secret qua `terraform plan -var="secret_key=..."` hoặc đưa vào `terraform.tfvars` chỉ vì dễ thao tác. Tham số CLI, plan/state và artifact chạy có thể chứa dữ liệu nhạy cảm. Thuộc tính `sensitive = true` che một số kết quả hiển thị, **không mã hóa state**.

## 7. Xác thực bằng shared profile

Alibaba Cloud CLI hỗ trợ nhiều credential profile, có thể sử dụng AK, STS, RAM role chain, CloudSSO hoặc các phương thức khác tùy phiên bản CLI/provider.

```hcl
provider "alicloud" {
  region  = var.region
  profile = "iac-lab"
}
```

Hoặc, nếu phiên bản provider hỗ trợ, chọn qua biến môi trường:

```bash
export ALICLOUD_PROFILE="iac-lab"
terraform plan
```

Profile cần được cấu hình trước trong Alibaba Cloud CLI/shared credentials file và được bảo vệ quyền đọc. Không commit nội dung profile có AccessKey vào repository. Với CloudSSO/OAuth, cần hoàn tất luồng đăng nhập và chú ý thời điểm credential hết hạn.

Khi đã chọn profile nhưng Terraform vẫn thao tác bằng tài khoản khác, hãy kiểm tra cấu hình credential tĩnh hoặc các biến môi trường AK còn tồn tại. Việc ghi rõ `profile` không phải lý do để bỏ qua kiểm tra identity.

## 8. Xác thực bằng ECS instance RAM role

Nếu Terraform chạy trên một ECS instance có gắn RAM role, provider có thể lấy STS credential qua instance metadata và tự làm mới theo cơ chế hỗ trợ.

```hcl
provider "alicloud" {
  region        = "ap-southeast-1"
  ecs_role_name = "terraform-runner-lab"
}
```

Điều kiện: role `terraform-runner-lab` phải tồn tại, được gắn vào ECS runner và có policy cho những API resource cần quản lý. Provider cũng hỗ trợ cách cấu hình tên role qua biến môi trường tương ứng như `ALICLOUD_ECS_ROLE_NAME` ở các phiên bản tài liệu được hỗ trợ.

Trình tự chuẩn bị:

1. Tạo RAM role cho ECS với trust policy thích hợp.
2. Cấp các quyền đọc/ghi VPC/vSwitch hoặc resource lab thực sự cần.
3. Gắn role vào instance chạy Terraform.
4. Xác minh instance metadata, DNS và endpoint Alibaba Cloud APIs khả dụng.
5. Giới hạn ai có quyền chạy lệnh trên ECS runner; ứng dụng không tin cậy hoặc SSRF có thể tạo rủi ro truy cập metadata credential.

**Lưu ý:** đây không phải cơ chế dành cho laptop không có ECS instance metadata. Nó cũng không tự cấp quyền truy cập remote state trên OSS nếu role bị giới hạn.

## 9. AssumeRole cho CI/CD và đa tài khoản

Với `AssumeRole`, runner có **identity nguồn** và dùng STS để nhận credential tạm của **RAM role đích**. Mô hình phù hợp khi account CI trung tâm quản lý các account ứng dụng khác nhau.

```mermaid
sequenceDiagram
    participant CI as Terraform CI runner
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role đích
    participant API as Resource API
    CI->>STS: AssumeRole(role_arn, session_name)
    STS->>RAM: Kiểm tra trust và permissions
    RAM-->>STS: Được phép
    STS-->>CI: Temporary AK + token
    CI->>API: API request theo quyền role đích
    API-->>CI: Kết quả
```

Ví dụ provider dùng nguồn credential có sẵn trong environment hoặc ECS role:

```hcl
variable "target_role_arn" {
  type        = string
  description = "RAM role ARN to assume for this environment"
}

provider "alicloud" {
  region = var.region

  assume_role {
    role_arn           = var.target_role_arn
    session_name       = "terraform-iac-lab"
    session_expiration = 3600
  }
}
```

`target_role_arn` có dạng `acs:ram::<ACCOUNT_ID>:role/<ROLE_NAME>`. `session_expiration` tính bằng giây, phải nằm trong giới hạn session duration của role đích. Nếu dùng tham số `policy` trong block `assume_role`, policy đó chỉ **giới hạn thêm** quyền STS session, không thể cấp quyền vượt các policy của role đích.

Ba điều kiện quyền cần đồng thời:

1. Identity nguồn có quyền `sts:AssumeRole` với role đích.
2. Trust policy của role đích cho phép identity/account nguồn.
3. Permission policy của role đích cho phép các hành động cần thiết như tạo/đọc/sửa VPC, vSwitch, ECS hoặc OSS.

Role có trust đúng nhưng nguồn không được phép gọi STS vẫn thất bại; nguồn có quyền gọi STS nhưng role không tin cậy cũng thất bại. Trong CI, tách role staging và production; dùng session name để phục vụ audit ActionTrail và hạn chế việc một pipeline có quyền quá rộng.

## 10. OIDC AssumeRole và ACK RRSA

OIDC federation cho phép runner sử dụng **OIDC token** từ hệ thống định danh, nhận STS credential mà không lưu AccessKey dài hạn. Trong ACK, **RAM Roles for Service Accounts (RRSA)** có thể gán RAM role tương ứng Kubernetes ServiceAccount để workload lấy credential tạm.

Ví dụ cấu hình khi OIDC IdP và token file đã được cấp:

```hcl
variable "oidc_provider_arn" { type = string }
variable "oidc_role_arn"     { type = string }
variable "oidc_token_file"   { type = string }

provider "alicloud" {
  region = var.region

  assume_role_with_oidc {
    oidc_provider_arn = var.oidc_provider_arn
    role_arn          = var.oidc_role_arn
    oidc_token_file   = var.oidc_token_file
  }
}
```

`oidc_token_file` là **đường dẫn** tới file chứa token, không phải token plaintext trong HCL. Trong ACK có bật RRSA, webhook có thể cung cấp các biến môi trường như `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE` và `ALIBABA_CLOUD_ROLE_ARN`; phiên bản provider phù hợp có thể sử dụng chúng để rút gọn cấu hình.

Để thực hiện, cần:

- Tạo hoặc cấu hình OIDC IdP và trust relationship với RAM role.
- Giới hạn subject, audience và ServiceAccount có quyền assume theo cơ chế hỗ trợ.
- Gán policy tài nguyên tối thiểu cho RAM role.
- Cấp OIDC token file đúng quyền truy cập cho runner, không commit hoặc sao chép token sang môi trường khác.
- Kiểm tra timeout/refresh token và quyền khi pod được thay mới.

Khi chạy CI ngoài Alibaba Cloud, IdP và cách đưa OIDC token vào runner khác ACK; không sao chép nguyên giá trị token hoặc đường dẫn file của ví dụ lab. Kiểm tra schema `assume_role_with_oidc` theo đúng provider version đang khóa.

## 11. Thiết kế quyền RAM tối thiểu cho Terraform

`terraform plan` cần quyền đọc trạng thái cloud; `apply` có thể cần quyền `Create/Modify/Delete`, thêm các hành động `List/Describe/Tag` hoặc quyền thao tác dependency. Cấp chỉ quyền tạo mà không cấp quyền đọc có thể khiến Terraform không lập được kế hoạch.

| Phạm vi | Ví dụ quyền cần khảo sát | Rủi ro nếu quá rộng |
| --- | --- | --- |
| VPC/network | Describe/Create/Modify/Delete VPC, VSwitch, SG, route | Mở firewall hoặc xóa mạng production |
| ECS | Instance, disk, ENI, tag và dependency | Dừng/xóa workload quan trọng |
| OSS | Bucket, object, ACL/policy theo mục tiêu | Lộ hoặc xóa dữ liệu |
| RDS | Instance/configuration, read status | Mất dữ liệu, downtime, tăng chi phí |
| Backend state | Đọc/ghi object OSS và thao tác lock Tablestore | Thay state hoặc đánh cắp secret |
| CI identity | Chỉ AssumeRole vào môi trường được giao | Truy cập chéo account |

Thực hành an toàn: bắt đầu từ **tập resource cần quản lý**, ghi action API thật sự được gọi và xây policy tối thiểu; tách role “provision IAM” khỏi role “deploy compute/network”. Một số API `List/Describe` có cách hỗ trợ resource scope khác các API ghi; kiểm tra tài liệu RAM từng dịch vụ thay vì giả định luôn giới hạn được bằng ARN. Không dùng `AdministratorAccess` làm cấu hình mặc định.

## 12. Ví dụ hoàn chỉnh: tạo VPC và vSwitch

Ví dụ này minh họa cấu hình provider và resource đơn giản; chỉ chạy trong tài khoản/region lab đã được phép. Bố cục logic:

```text
alibaba-iac-lab/
├── versions.tf
├── provider.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
├── .terraform.lock.hcl      # xuất hiện sau init, nên commit
└── .gitignore
```

File `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3.0"
    }
  }
}
```

File `provider.tf`:

```hcl
provider "alicloud" {
  region = var.region
}
```

File `variables.tf`:

```hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "name_prefix" {
  type    = string
  default = "iac-training"
}

variable "vpc_cidr" {
  type    = string
  default = "10.60.0.0/16"
}

variable "vswitch_cidr" {
  type    = string
  default = "10.60.1.0/24"
}
```

File `main.tf`:

```hcl
data "alicloud_zones" "available" {
  available_resource_creation = "VSwitch"
}

resource "alicloud_vpc" "lab" {
  vpc_name   = format("%s-vpc", var.name_prefix)
  cidr_block = var.vpc_cidr

  tags = {
    project     = "terraform-training"
    environment = "lab"
  }
}

resource "alicloud_vswitch" "lab" {
  vswitch_name = format("%s-vswitch", var.name_prefix)
  vpc_id       = alicloud_vpc.lab.id
  cidr_block   = var.vswitch_cidr
  zone_id      = data.alicloud_zones.available.zones[0].id
}
```

File `outputs.tf`:

```hcl
output "vpc_id" {
  value = alicloud_vpc.lab.id
}

output "vswitch_id" {
  value = alicloud_vswitch.lab.id
}

output "zone_id" {
  value = data.alicloud_zones.available.zones[0].id
}
```

File `terraform.tfvars.example`:

```hcl
region       = "ap-southeast-1"
name_prefix  = "iac-training"
vpc_cidr     = "10.60.0.0/16"
vswitch_cidr = "10.60.1.0/24"
```

Giải thích:

- `data "alicloud_zones"` đọc zone hiện có; không tạo zone mới.
- `alicloud_vswitch.lab.vpc_id = alicloud_vpc.lab.id` tạo dependency: VPC phải có trước khi tạo vSwitch.
- `zones[0]` chỉ đơn giản cho lab, không bảo đảm là zone tối ưu hoặc luôn tồn tại theo cùng thứ tự; production cần chọn zone theo availability/HA/quota.
- CIDR vSwitch phải nằm trong CIDR VPC và không chồng lấn các subnet hiện hữu; không sao chép nguyên CIDR lab vào mạng thật khi chưa kiểm tra định tuyến.
- VPC và vSwitch mặc dù đơn giản vẫn là **tài nguyên cloud thật** khi áp dụng; có thể tạo dependency hoặc chi phí liên quan khi mở rộng stack.

### 12.1. Chu trình lệnh và đọc kế hoạch

```bash
# Chạy trong thư mục chứa file Terraform của lab.
terraform fmt -check
terraform init
terraform validate
terraform plan -out=lab.tfplan

# Review saved plan trước khi thực thi trong account lab.
terraform apply lab.tfplan
terraform output
```

`terraform fmt -check` chỉ kiểm tra định dạng; `terraform init` tải provider và khởi tạo backend; `terraform validate` phát hiện lỗi HCL/schema; `terraform plan` đọc cloud state bằng credential hiện tại; `terraform apply` thay đổi resource thật. Không coi `validate PASS` là bảo đảm quyền RAM, quota hay giá dịch vụ.

Đọc `plan` để phân biệt ký hiệu `+` (tạo), `~` (sửa), `-` (xóa) và `-/+` (thay thế). `-/+` có thể đồng nghĩa tài nguyên cũ bị xóa và tạo mới: phải review rất kỹ với ECS, RDS, storage và tài nguyên production.

Sau apply, kiểm tra VPC/vSwitch trong Console theo **đúng region**, so ID từ `terraform output` và ghi lại cấu hình thực tế. Chạy lại `terraform plan` với cùng state; nếu không có drift, thường sẽ hiện `No changes`. Việc chạy lại không tạo thêm bản resource mới chỉ vì lặp lệnh.

Khi không cần lab, chỉ hủy sau khi xác nhận state quản lý đúng resource của bài:

```bash
terraform plan -destroy
# Chỉ chạy sau khi kiểm chứng tác động và có quyền hủy lab:
terraform destroy
```

`terraform destroy` không phải lệnh dọn tạm an toàn cho mọi môi trường: nó xóa tài nguyên có trong state và có thể ảnh hưởng dependency hoặc gây mất dữ liệu.

## 13. Backend OSS, Tablestore locking và quyền truy cập state

State có thể chứa ID tài nguyên, thông số mạng và các giá trị nhạy cảm. Khi nhiều người cùng vận hành một môi trường, nên lưu state ở backend có kiểm soát thay vì truyền `terraform.tfstate` qua email hoặc dùng thư mục dùng chung.

Backend `oss` của Terraform lưu state trong OSS; theo tài liệu HashiCorp, nó có thể hỗ trợ **locking và consistency checks qua Tablestore**, khi được cấu hình bảng lock phù hợp. Bucket OSS và bảng Tablestore cần được chuẩn bị trước, thường bằng một bootstrap stack riêng.

Ví dụ cấu hình khung trong `backend.tf`:

```hcl
terraform {
  backend "oss" {
    bucket  = "company-iac-state-example"
    region  = "ap-southeast-1"
    prefix  = "envs/lab/network"
    key     = "terraform.tfstate"
    encrypt = true

    # Khi đã có Tablestore instance/table và endpoint chính xác:
    # tablestore_endpoint = "https://<instance>.<region>.ots.aliyuncs.com"
    # tablestore_table    = "terraform-state-lock"
  }
}
```

Thay bucket bằng tài nguyên thật có quyền; tên ví dụ không tồn tại sẵn. Tablestore table hỗ trợ locking phải có primary key theo yêu cầu backend (trong tài liệu HashiCorp là `LockID` kiểu `String`). **Không mặc định đang có khóa chỉ vì dùng backend OSS**: cần cấu hình thực sự và kiểm tra cơ chế lock.

| Kênh | Cần quyền gì? | Lỗi khi sai |
| --- | --- | --- |
| **Provider** | Quyền API tạo/đọc/sửa/xóa VPC/ECS/OSS/... trong account đích | `plan/apply` bị `Forbidden` hoặc tác động sai account |
| **OSS backend** | Quyền object state của bucket/prefix đã cấu hình | `init` hoặc ghi state bị `AccessDenied` |
| **Tablestore lock** | Quyền dùng bảng lock/consistency | Không lấy hoặc nhả lock; job đồng thời dễ xung đột |

`assume_role` bên trong provider không tự làm backend OSS sử dụng cùng role. **Backend được khởi tạo bởi Terraform Core và có hệ thống cấu hình xác thực riêng**; đọc tài liệu backend theo đúng phiên bản Terraform CLI.

Không hardcode AccessKey trong `backend "oss"` hoặc truyền secret bằng `-backend-config="secret_key=..."`, vì Terraform có thể ghi những giá trị đó vào `.terraform` và plan file. Dùng môi trường/profile/role hoặc secret injection được backend hỗ trợ, bảo vệ bucket state bằng encryption, quyền tối thiểu, versioning/backup và audit. Một state nên chỉ có một job apply tại một thời điểm; kiểm soát concurrency ở CI ngay cả khi có locking.

## 14. Quản lý secrets và artifact Terraform

Ngay cả khi `provider.tf` không chứa secret, credential hoặc cấu hình nhạy cảm có thể xuất hiện trong state, plan, CLI history, log debug và artifacts CI/CD.

Ví dụ `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.tfvars
*.auto.tfvars
crash.log
crash.*.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

File `terraform.tfvars.example` không có secret có thể commit. **Không ignore `.terraform.lock.hcl`** trong đa số repository triển khai Terraform; nên commit để review provider version và checksum.

Các biện pháp cần nhớ:

1. Không đưa AccessKey, STS token, OIDC token, password hoặc private key vào Git.
2. Dùng secret manager hoặc cơ chế cấp credential tạm trong runner; hạn chế ai có thể xem biến môi trường/process.
3. Hạn chế quyền đọc/ghi OSS backend state và Tablestore lock; dùng encryption và backup/restore có kiểm soát.
4. Không công khai saved plan `*.tfplan`; nó có thể chứa giá trị bí mật ngay cả khi console hiển thị masked.
5. `sensitive = true` che output khỏi một số hiển thị, **không mã hóa** state hoặc saved plan.
6. Tránh bật `TF_LOG=TRACE` trong CI production thường xuyên; log chẩn đoán có thể chứa metadata hoặc thông tin nhạy cảm.
7. Nếu AccessKey đã bị lộ/commit, cần thu hồi và xoay, kiểm tra ActionTrail, xử lý lịch sử Git theo quy trình; xóa dòng secret ở commit mới không xóa secret khỏi commit cũ.

## 15. CI/CD: xác thực tạm thời và review kế hoạch

```mermaid
flowchart LR
    A[PR sửa *.tf] --> B[fmt, validate, scan]
    B --> C[CI nhận credential tạm]
    C --> D[terraform plan]
    D --> E[Review plan và policy]
    E --> F{Phê duyệt?}
    F -->|Có| G[Apply với role đúng môi trường]
    F -->|Không| H[Sửa PR]
    G --> I[Verify, audit, monitor]
```

Quy trình khuyến nghị:

1. **PR checks:** `terraform fmt -check`, `terraform init -backend=false` khi phù hợp và `terraform validate` để kiểm tra cấu hình.
2. **Plan:** dùng danh tính có quyền đọc cần thiết; một số thao tác provider vẫn gọi API ngay khi lập kế hoạch.
3. **Review:** xác nhận account, region, resource sẽ tạo/sửa/xóa, security group, IAM, dữ liệu, chi phí và phương án rollback.
4. **Apply:** dùng AssumeRole/OIDC hay instance role cho môi trường đích, chỉ trong branch và environment được phê duyệt.
5. **State lock:** chặn nhiều pipeline apply cùng một state; khóa backend và lock CI ở nơi phù hợp.
6. **Post-apply:** đối chiếu kết quả thực tế, lưu audit của thay đổi và giám sát lỗi/cost.

**Saved plan** gắn với state, provider và backend configuration tại thời điểm được tạo; khi apply ở runner khác cần bảo đảm dùng đúng môi trường, credential, backend và version tương thích. Nếu kế hoạch cũ hoặc tài nguyên đã bị sửa ngoài Terraform, tạo kế hoạch mới để review.

## 16. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| `No valid credential sources` | Chưa có credential/profile/role hợp lệ | Xem phương thức auth và môi trường runner, không in secret |
| `InvalidAccessKeyId`, signature error | AK sai/đã thu hồi, token không khớp | Kiểm tra RAM credential và STS session |
| `SecurityTokenExpired` | STS token hết hạn | Làm mới credential, kiểm tra session duration |
| `UnauthorizedOperation` hoặc `Forbidden` | Thiếu RAM action/resource permission hoặc explicit deny | Xem action, caller identity, trust/policy, ActionTrail |
| AssumeRole lỗi | Thiếu `sts:AssumeRole` hoặc trust policy sai | Kiểm tra cả phía identity nguồn và role đích |
| OIDC báo token invalid | Subject/audience/path/trust không phù hợp | Kiểm tra IdP, RRSA và token file |
| `terraform init` không tải được provider | Sai source/version, lockfile hoặc mạng | So Registry, `terraform providers` và network |
| `Unsupported argument` | Provider schema không khớp phiên bản | Đọc docs/changelog theo version đã khóa |
| Region/zone không khả dụng | Region sai, zone không hỗ trợ hoặc quota thiếu | Kiểm tra data source zones, quota và sản phẩm |
| `plan` tạo resource đã có | State thiếu mapping hoặc đổi địa chỉ resource | Kiểm tra `state`, cân nhắc `import`/moved block có review |
| Backend OSS `AccessDenied` | Quyền backend/bucket/region sai | Kiểm tra cấu hình backend riêng, bucket policy |
| State lock bị giữ | Apply khác đang chạy hoặc phiên lỗi chưa nhả lock | Xác định chủ sở hữu; không `force-unlock` tùy tiện |
| Terraform chạy nhầm account | Shell còn AK/profile cũ, alias/role sai | Kiểm tra danh tính, region và state key trước apply |

Trình tự debug hợp lý: (1) `fmt/validate`, (2) provider source/version, (3) nguồn credential và thời hạn, (4) IAM/trust policy, (5) backend/state lock, (6) region/quota/API. Không khắc phục lỗi bằng cách nhúng secret tĩnh vào file hoặc cấp toàn quyền cloud.

## 17. Bài thực hành và tiêu chí nghiệm thu

**Đề bài:** cấu hình một Terraform stack lab tạo VPC và vSwitch, thực hành xác thực, kiểm tra state và mô tả cách chuyển sang CI/CD an toàn.

1. Tạo các file HCL ở Mục 12, khai báo `source = "aliyun/alicloud"` và version, chọn region công khai trong report.
2. Sử dụng một phương thức xác thực được phép (environment/profile). Nếu có ECS/ACK/runner hỗ trợ thì thực hành thêm ECS RAM role hoặc OIDC/AssumeRole; nếu không, trình bày thiết kế và trust policy thay vì tuyên bố đã test.
3. Chạy `terraform init`, `fmt -check`, `validate`, `plan`. Xác minh ID account/region và tài nguyên dự kiến.
4. Review rồi apply trên lab; đối chiếu VPC/vSwitch ID với Console. Chạy lại plan, kỳ vọng `No changes` nếu không có drift.
5. Xác định provider auth và backend auth. Nếu có OSS backend đã bootstrap, cấu hình state key riêng và locking; nếu chưa, mô tả kế hoạch bootstrap.
6. Mô phỏng lỗi quyền đọc hoặc `sts:AssumeRole` trên role test không có quyền, ghi nhận API action và cách thu hẹp/chỉnh policy an toàn.
7. Vẽ sơ đồ pipeline PR → plan → approval → apply, dùng credential tạm, state lock và log audit.
8. Khi kết thúc, làm `plan -destroy` và chỉ hủy lab sau khi kiểm chứng state không chứa tài nguyên dùng chung.

Mẫu báo cáo:

```text
SERVICE_NAME:              CLOUD_PROVIDERS_ALIBABA
Lesson:                    Terraform Alibaba Cloud provider và cấu hình xác thực
Region/account:            <môi trường lab, không ghi bí mật>
Terraform CLI:             <version>
Provider source/version:   aliyun/alicloud / <resolved version>
Auth:                      <env/profile/ECS role/AssumeRole/OIDC>
Role/permissions:          <phạm vi quyền, không gồm secret>
Backend/state/lock:        <local hoặc OSS/Tablestore>
Resources:                 <VPC ID, vSwitch ID>
Validation:                <fmt, init, validate, plan, apply>
Re-plan:                   <No changes hoặc khác và lý do>
Security and cost:         <secret handling, quota, cleanup>
```

**Tiêu chí đạt:** biết provider đang dùng đúng source/version và region; có bằng chứng chọn credential không hardcode; thực hiện plan/apply đúng tài khoản lab; re-plan ổn định; giải thích được vì sao quyền provider khác quyền backend và làm thế nào giữ state/plan an toàn.

## 18. Câu hỏi tự kiểm tra

1. Provider, resource, data source, state và backend có chức năng gì?
2. Vì sao `required_providers.source` và `.terraform.lock.hcl` quan trọng khi chạy CI?
3. Region và zone khác nhau thế nào? Khi không khai báo region, rủi ro gì có thể xảy ra?
4. Nếu có cả biến `ALICLOUD_ACCESS_KEY` và cấu hình AK tĩnh trong provider, làm sao biết Terraform dùng credential nào?
5. ECS instance RAM role giúp giảm secret dài hạn nhưng vẫn có rủi ro gì?
6. AssumeRole cần đồng thời những quyền nào từ identity nguồn và RAM role đích?
7. OIDC RRSA trên ACK dựa vào ServiceAccount, IdP và STS như thế nào?
8. Vì sao `terraform validate` thành công nhưng `terraform plan` vẫn có thể `Forbidden`?
9. Tại sao `sensitive = true` không thay thế mã hóa state và bảo vệ saved plan?
10. Nếu Terraform định tạo resource đã có ngoài cloud, nên xác minh state/import gì trước khi apply?
11. Cần những biện pháp gì để hai pipeline không cùng ghi một OSS state?
12. Khi nào không nên dùng `terraform destroy` và `terraform force-unlock`?

## 19. Tài liệu tham khảo

- [Terraform Registry — Alibaba Cloud provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs): source, version và các resource/data source.
- [Alibaba Cloud — Terraform authentication](https://www.alibabacloud.com/help/en/terraform/terraform-authentication): các phương thức và thứ tự đọc credential, RAM role, OIDC, STS và profile.
- [Alibaba Cloud — Using the provider](https://www.alibabacloud.com/help/en/terraform/how-to-use-terraform-provider/): chu trình Terraform và cách bắt đầu.
- [Alibaba Cloud — VPC and vSwitch](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch): ví dụ resource VPC/vSwitch và zone.
- [HashiCorp — Terraform OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss): state trên OSS, Tablestore lock và quyền xác thực backend.
- [HashiCorp — Provider requirements](https://developer.hashicorp.com/terraform/language/providers/requirements): nguồn provider, version constraints và lock file.
- [Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/): RAM policy, role và STS.

**Điểm cần ghi nhớ:** dùng Terraform trên Alibaba Cloud an toàn bắt đầu từ **provider đúng namespace/version, region rõ ràng, danh tính tạm có quyền tối thiểu và state được bảo vệ độc lập**. Các lựa chọn ECS RAM role, AssumeRole và OIDC giúp giảm nguy cơ lộ AccessKey dài hạn; kiểm tra kế hoạch, review quyền và quản lý state/CI đúng cách giúp tự động hóa VPC, ECS, OSS, database và container có thể tái lập, kiểm toán và kiểm soát chi phí.
