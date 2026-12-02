# Phân biệt khóa provider với cách cố định phiên bản module

Terraform sử dụng cả provider và module để xây dựng hạ tầng, nhưng hai loại dependency này được quản lý phiên bản theo những cơ chế khác nhau. Provider là plugin thực hiện giao tiếp với nền tảng đích; Terraform ghi nhận phiên bản provider đã chọn và checksum của package trong file `.terraform.lock.hcl`. Module là tập hợp cấu hình có thể tái sử dụng; phiên bản module từ Registry được giới hạn bằng thuộc tính `version` trong module block, còn module lấy từ Git thường được cố định bằng ref hoặc commit.

Điểm quan trọng là `.terraform.lock.hcl` khóa lựa chọn provider, không khóa phiên bản module. Một cấu hình có thể giữ nguyên provider lock file nhưng vẫn tải phiên bản module mới hơn nếu module version constraint cho phép. Ngược lại, cố định module ở một phiên bản không có nghĩa là provider đã được khóa. Muốn lần triển khai có thể tái lập, cần quản lý riêng cả hai lớp dependency.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc quản lý phiên bản ảnh hưởng trực tiếp tới khả năng tái lập plan, tính tương thích của resource schema và độ an toàn của nâng cấp. Bài thuộc chương **Quản lý phiên bản**, hướng dẫn phân biệt provider lock với module pinning, lựa chọn constraint phù hợp và kiểm soát quá trình cập nhật dependency trong nhóm và CI/CD.

## 1. Provider và module là hai loại dependency khác nhau

Provider và module có vai trò riêng:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Terraform CLI | Đọc HCL, xây dựng dependency graph, tạo plan và thực thi thay đổi | Terraform 1.x |
| Provider | Cung cấp resource, data source và giao tiếp API với nền tảng | `hashicorp/aws`, `hashicorp/azurerm` |
| Module | Đóng gói các resource, input, output và logic cấu hình để tái sử dụng | Module VPC, module database, module web service |

Provider quyết định cách Terraform hiểu schema của resource và giao tiếp với API của nhà cung cấp cloud. Một phiên bản provider mới có thể thêm thuộc tính, thay đổi validation, sửa lỗi hoặc thay đổi hành vi một số resource.

Module cung cấp cấu hình Terraform được gọi từ root module. Nâng cấp module có thể thay đổi resource block, default input, output contract, provider constraints hoặc dependency nội bộ của module.

Vì thế, khi review dependency, cần trả lời hai câu hỏi riêng:

- Provider nào được chọn, phiên bản nào đang được sử dụng và package có đúng checksum không?
- Module nào được gọi, source ở đâu và phiên bản hoặc revision nào được sử dụng?

Không thể dùng một cơ chế duy nhất để trả lời cả hai câu hỏi.

## 2. Khóa phiên bản provider bằng required_providers và .terraform.lock.hcl

### 2.1. Khai báo provider source và version constraint

Root module khai báo provider cần dùng trong block `terraform.required_providers`:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0, < 6.0.0"
    }
  }
}
```

Trong ví dụ:

- `aws` là local name mà cấu hình dùng để tham chiếu provider.
- `hashicorp/aws` là source address trên Terraform Registry.
- `version` là constraint xác định dải phiên bản được chấp nhận.
- `required_version` giới hạn phiên bản Terraform CLI có thể chạy cấu hình.

Provider source address và version constraint có ý nghĩa khác nhau. Source address xác định provider nào cần tải; constraint giới hạn các phiên bản tương thích mà Terraform được phép chọn.

Child module cũng nên khai báo `required_providers` của những provider mà module sử dụng. Các constraint của root module và child module được kết hợp để Terraform chọn một phiên bản đáp ứng tất cả yêu cầu. Do đó, một module yêu cầu provider mới hơn mức root module cho phép có thể làm quá trình khởi tạo thất bại.

### 2.2. Version constraint xác định phạm vi được phép

Một số dạng constraint thường gặp:

| Constraint | Ý nghĩa |
|---|---|
| `>= 5.0.0` | Cho phép phiên bản từ 5.0.0 trở lên |
| `< 6.0.0` | Không cho phép phiên bản từ 6.0.0 trở lên |
| `>= 5.0.0, < 6.0.0` | Cho phép các phiên bản từ 5.0.0 đến trước 6.0.0 |
| `= 5.8.1` | Chỉ cho phép đúng phiên bản 5.8.1 |
| `~> 5.8` | Cho phép từ 5.8.0 đến trước 6.0.0 |
| `~> 5.8.1` | Cho phép từ 5.8.1 đến trước 5.9.0 |

Toán tử pessimistic constraint `~>` cho phép cập nhật trong một phạm vi xác định. Số thành phần phiên bản ảnh hưởng tới giới hạn trên: `~> 5.8` rộng hơn `~> 5.8.1`.

Với provider dùng trong production, constraint cần đủ chặt để tránh nâng cấp ngoài dự kiến nhưng vẫn có lối cập nhật bản vá và bản tương thích. Không nên mặc định dùng constraint quá rộng nếu nhóm chưa có quy trình kiểm thử nâng cấp.

### 2.3. Vai trò của .terraform.lock.hcl

Sau khi chạy `terraform init`, Terraform chọn phiên bản provider phù hợp với các constraint và ghi lựa chọn đó vào `.terraform.lock.hcl` tại root module.

Lock file lưu thông tin như:

- Provider source address.
- Phiên bản provider được chọn.
- Các version constraint được áp dụng khi lựa chọn.
- Hash/checksum của các package provider đã xác minh.

Ví dụ cấu hình có thể khai báo dải phiên bản `>= 5.0.0, < 6.0.0`, nhưng lock file ghi lại một phiên bản cụ thể mà Terraform đã chọn. Khi người khác chạy init với cùng lock file, Terraform sử dụng phiên bản đã khóa nếu phiên bản đó vẫn đáp ứng constraint và package có checksum phù hợp.

Lock file không thay thế version constraint. Constraint mô tả các phiên bản được chấp nhận; lock file ghi lại phiên bản cụ thể đã được lựa chọn trong cấu hình hiện tại.

### 2.4. Commit lock file vào Git

`.terraform.lock.hcl` nên được commit cùng mã nguồn root module để các máy phát triển và pipeline dùng chung lựa chọn provider.

Không nên:

- Xóa lock file trong mỗi lần chạy CI.
- Tự sửa version hoặc hash bằng tay.
- Bỏ lock file khỏi repository chỉ vì Terraform có thể tự tạo lại.
- Dùng một lock file từ dự án khác mà không review source và constraint.
- Xem lock file là nơi lưu credential hoặc provider configuration.

Khi lock file bị xóa, Terraform có thể chọn phiên bản provider khác trong dải constraint ở lần init tiếp theo. Điều này có thể làm kết quả plan khác nhau giữa máy cá nhân và pipeline.

Lock file không chứa password cloud, access key hoặc nội dung state. Nó là metadata dependency và checksum để kiểm tra tính toàn vẹn package provider.

## 3. Hash trong provider lock file bảo vệ điều gì?

Provider được tải dưới dạng package theo hệ điều hành và kiến trúc. Terraform lưu các checksum đã xác minh để bảo đảm package được cài đặt khớp với package đã được chấp nhận.

Hash giúp phát hiện trường hợp package tải về không khớp nội dung đã ghi nhận. Đây là một lớp bảo vệ tính toàn vẹn của dependency, không phải chữ ký thay thế cho toàn bộ quy trình kiểm soát nguồn phát hành.

Một số điểm cần hiểu:

- Một provider có thể có nhiều package cho các nền tảng khác nhau.
- Lock file có thể chứa nhiều checksum tương ứng với các package/platform.
- Khi nhóm dùng nhiều hệ điều hành hoặc kiến trúc trong phát triển và CI, cần chuẩn bị checksum cho các nền tảng đó.
- Không tự tạo hoặc đoán hash; để Terraform lấy và xác minh checksum từ nguồn tin cậy.
- Không chỉnh sửa hash để làm cho một package không xác định được chấp nhận.

Có thể chuẩn bị checksum cho nhiều nền tảng bằng lệnh:

```shell
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

Lệnh này cập nhật lock file với thông tin checksum cho các nền tảng được yêu cầu. Review diff của lock file và commit thay đổi có chủ đích.

## 4. Nâng cấp provider có kiểm soát

### 4.1. Init thông thường

Khi chạy:

```shell
terraform init
```

Terraform đọc lock file và constraint, sau đó cài phiên bản provider đã khóa nếu vẫn phù hợp. Nếu chưa có lock file, Terraform chọn phiên bản phù hợp với constraint và tạo lock file mới.

Đây là cách khởi tạo thông thường trên máy phát triển và pipeline. Nếu repository đã có lock file, không cần yêu cầu Terraform tự tìm phiên bản mới ở mọi lần chạy.

### 4.2. Dùng -upgrade khi chủ động cập nhật

Khi muốn cập nhật provider lên phiên bản mới hơn nhưng vẫn đáp ứng constraint, dùng:

```shell
terraform init -upgrade
```

Tùy chọn `-upgrade` yêu cầu Terraform bỏ qua lựa chọn provider đã khóa khi tìm phiên bản mới nhất phù hợp với constraint hiện tại. Nó có thể cập nhật lock file và cũng có thể cập nhật module dependency theo các constraint/source đang khai báo.

Vì vậy, không dùng `-upgrade` như một bước mặc định của mọi pipeline triển khai. Nên chạy trong nhánh nâng cấp dependency riêng, review lock file diff, kiểm tra thay đổi module và tạo plan để đánh giá tác động.

Nếu muốn nâng provider lên phiên bản mới nhưng constraint hiện tại không cho phép, cần cập nhật constraint một cách có chủ đích. Không nên mở rộng constraint chỉ để làm cho init thành công mà chưa kiểm tra compatibility.

### 4.3. Dùng lockfile readonly trong CI

Pipeline chỉ triển khai dependency đã được review có thể chạy:

```shell
terraform init -lockfile=readonly
```

Tùy chọn `-lockfile=readonly` yêu cầu Terraform không ghi thay đổi vào dependency lock file. Nếu lock file thiếu hoặc không phù hợp với dependency đang khai báo, init có thể thất bại thay vì âm thầm cập nhật lựa chọn.

Cách này giúp phát hiện repository chưa cập nhật lock file trước khi chạy plan/apply. Nhóm cần chuẩn bị lock file cho các nền tảng chạy CI và duy trì quy trình cập nhật lock file ở pull request riêng.

## 5. Cố định phiên bản module từ Terraform Registry

Module từ Terraform Registry có thể khai báo phiên bản trong module block bằng thuộc tính `version`.

Ví dụ:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

Trong ví dụ, module được lấy từ Registry và constraint `5.8.1` chọn phiên bản tương ứng theo cú pháp version constraint của Terraform Registry. Để chỉ chấp nhận chính xác một phiên bản, có thể viết rõ:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

Với Registry module, có thể dùng dải phiên bản như:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.8"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

Dải này cho phép các bản tương thích trong phạm vi đã xác định. Khi init, Terraform chọn phiên bản phù hợp với constraint. Nếu nhóm muốn kết quả triển khai ổn định giữa các lần init, có thể cố định chính xác phiên bản module đã kiểm thử.

### 5.1. Version của module không nằm trong provider lock file

Đây là điểm khác biệt cốt lõi:

- `.terraform.lock.hcl` ghi nhận lựa chọn provider và checksum provider.
- Thuộc tính `version` trong module block giới hạn phiên bản module từ Registry.
- Terraform không ghi phiên bản module Registry vào `.terraform.lock.hcl` như cách nó khóa provider.

Do đó, commit lock file không có nghĩa tất cả module đã được pin. Nếu module dùng constraint rộng như `~> 5.0`, lần init với `-upgrade` có thể chọn một phiên bản module mới hơn vẫn nằm trong dải cho phép.

Muốn quản lý module ổn định, cần ghi rõ version constraint trong module block và review source/version khi thay đổi.

### 5.2. Cập nhật module Registry

Khi muốn nâng module, thay đổi version constraint trong module block theo phiên bản mục tiêu, ví dụ:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.9.0"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

Sau đó chạy init để tải phiên bản module đã chọn:

```shell
terraform init
```

Đọc changelog và tài liệu của module giữa phiên bản cũ và mới. Kiểm tra input đã bị đổi tên hoặc bỏ, output có thay đổi, resource có thay thế hay provider requirement có tăng hay không.

Không nâng module chỉ dựa trên số phiên bản. Một bản phát hành mới có thể chứa thay đổi breaking, thay đổi default hoặc yêu cầu phiên bản provider khác.

## 6. Cố định module lấy từ Git và source khác

Không phải mọi module đều lấy từ Registry. Terraform hỗ trợ module source từ Git, HTTP archive, object storage và đường dẫn local. Cách cố định phiên bản phụ thuộc loại source.

### 6.1. Git tag hoặc commit ref

Ví dụ module Git:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v2.4.1"

  name = "production-network"
}
```

Query parameter `ref` chọn branch, tag hoặc commit mà Git source sẽ checkout. Tag có tên phiên bản dễ đọc và thuận tiện quản lý release, nhưng tag có thể bị di chuyển nếu repository cho phép thay đổi tag.

Để cố định nội dung chính xác nhất, có thể dùng commit SHA:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=8f3c2d1a4b5e6f708192a3b4c5d6e7f8091a2b3c"

  name = "production-network"
}
```

Commit SHA xác định một revision cụ thể của repository. Khi cần tái lập chặt chẽ, đây là lựa chọn rõ ràng hơn so với branch có thể tiếp tục thay đổi.

### 6.2. Branch không phải pin ổn định

Ví dụ:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=main"
}
```

Branch `main` có thể trỏ tới commit khác theo thời gian. Hai lần init ở hai thời điểm có thể tải nội dung module khác nhau dù mã root module không đổi.

Branch phù hợp khi nhóm chủ động theo dõi thay đổi liên tục, chẳng hạn phát triển nội bộ. Với triển khai production, nên dùng tag phát hành được quản lý hoặc commit SHA đã review.

### 6.3. Local module source

Module local thường được gọi bằng đường dẫn:

```hcl
module "network" {
  source = "./modules/network"
}
```

Đường dẫn local không dùng thuộc tính `version`. Nội dung module được lấy từ mã nguồn tại checkout hiện tại. Vì vậy, phiên bản module gắn với commit hoặc revision của repository chứa root module và module local.

Nếu muốn tái lập, cần kiểm soát commit của toàn bộ repository và các thay đổi trong thư mục module. Không thể cố định module local bằng cách thêm thuộc tính `version` vào module block.

## 7. So sánh provider lock và module version pinning

| Tiêu chí | Provider | Module Registry | Module Git |
|---|---|---|---|
| Nguồn dependency | Provider source address | Module source address | Git URL và subdirectory |
| Khai báo phạm vi phiên bản | `required_providers.version` | `module.version` | Query `ref` |
| Cơ chế ghi nhận lựa chọn | `.terraform.lock.hcl` | Version constraint trong cấu hình và metadata tải module | Ref trong source URL |
| Kiểm tra checksum package | Có trong provider lock file | Không được khóa bằng provider lock file | Không được khóa bằng provider lock file |
| Cách pin chặt | Constraint và lock file | Exact version constraint | Commit SHA hoặc tag phát hành bất biến theo chính sách |
| Nâng cấp | `terraform init -upgrade` và review lock file | Cập nhật module version constraint và init | Cập nhật ref/commit |
| Rủi ro thường gặp | Provider đổi schema hoặc behavior | Module đổi resource/default/input/output | Branch hoặc tag di chuyển tới nội dung khác |

Một cấu hình có thể đồng thời có:

- Provider AWS được khóa ở một phiên bản cụ thể trong `.terraform.lock.hcl`.
- Module VPC từ Registry được pin ở một phiên bản cụ thể trong module block.
- Module nội bộ từ Git được pin bằng commit SHA.

Ba dependency này cần được review riêng, dù chúng cùng tham gia một lần `terraform plan`.

## 8. Kết hợp version constraints và lock file trong repository

Một repository Terraform nên quản lý dependency theo một quy ước thống nhất.

Ví dụ:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── main.tf
├── outputs.tf
├── .terraform.lock.hcl
└── modules/
    └── network/
```

Tệp `versions.tf` khai báo phiên bản Terraform và provider constraint. Module block trong `main.tf` khai báo source và version của module Registry hoặc ref của Git source. Lock file được tạo bởi Terraform và commit vào repository.

Ví dụ khai báo:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0, < 6.0.0"
    }
  }
}

module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"

  name = "application"
  cidr = "10.60.0.0/16"
}
```

Trong ví dụ, provider constraint cho phép một dải phiên bản; lock file quyết định phiên bản cụ thể đang được sử dụng. Module Registry được pin chính xác bằng thuộc tính version. Hai cơ chế cùng giúp tái lập dependency nhưng không thay thế nhau.

### 8.1. Không xóa lock file khi đổi module source

Nếu chỉ đổi module source hoặc version, không cần xóa `.terraform.lock.hcl`. Hãy giữ provider lock file và review thay đổi module độc lập.

Nếu module mới yêu cầu provider constraint khác, Terraform sẽ kết hợp constraint mới với yêu cầu hiện có. Khi không có phiên bản provider nào đáp ứng tất cả constraint, init sẽ báo xung đột. Khi đó cần xem xét tương thích giữa module và provider rồi cập nhật constraint có chủ đích.

### 8.2. Không nhầm .terraform với .terraform.lock.hcl

Hai tên này có ý nghĩa khác nhau:

| Đường dẫn | Nội dung | Quản lý trong Git |
|---|---|---|
| `.terraform/` | Provider package, module đã tải và metadata làm việc cục bộ | Thường không commit |
| `.terraform.lock.hcl` | Lựa chọn provider và checksum đã khóa | Nên commit |
| `terraform.tfstate` | State của local backend | Không commit vào repository dùng chung |
| `*.tfplan` | Saved plan có thể chứa dữ liệu nhạy cảm | Không commit |

Không xóa `.terraform.lock.hcl` khi dọn thư mục làm việc. Nếu cần làm mới provider hoặc module, dùng lệnh init với tùy chọn phù hợp thay vì xóa metadata và lock file một cách tùy tiện.

## 9. Quy trình nâng cấp dependency có kiểm soát

Nâng cấp provider và module nên là một thay đổi có thể review, không phải tác dụng phụ của mỗi lần triển khai.

Một quy trình tham khảo:

1. **Xác định mục tiêu:** cần sửa lỗi provider, cập nhật tính năng module hay đáp ứng compatibility/security requirement.
2. **Ghi nhận phiên bản hiện tại:** xem provider trong lock file và module version/ref trong cấu hình.
3. **Đọc release notes:** kiểm tra breaking changes, deprecated input, resource behavior và yêu cầu phiên bản.
4. **Cập nhật constraint hoặc ref:** chỉ thay đổi dependency cần nâng cấp.
5. **Chạy init có chủ đích:** dùng `-upgrade` khi cần cập nhật provider hoặc module theo constraint; nếu chỉ đổi module pin chính xác, init thông thường thường đủ.
6. **Review dependency diff:** kiểm tra `.terraform.lock.hcl`, module source/version và provider requirements.
7. **Validate và plan:** kiểm tra cấu hình và các hành động create/update/delete/replace.
8. **Kiểm thử môi trường phù hợp:** thử module/provider mới trên môi trường development hoặc staging trước khi triển khai production.
9. **Phê duyệt thay đổi:** gắn review với commit và plan artifact tương ứng.
10. **Triển khai và theo dõi:** kiểm tra output, log và hành vi resource sau apply.

Không nên nâng đồng thời nhiều provider và module lớn nếu không cần thiết. Khi có lỗi sau nâng cấp, thay đổi nhỏ và tách biệt giúp xác định dependency nào gây ra khác biệt.

### 9.1. Review những gì trong pull request nâng cấp?

Một pull request dependency nên thể hiện:

- Provider source và version constraint cũ/mới.
- Phiên bản provider cũ/mới trong lock file.
- Module source và version/ref cũ/mới.
- Lý do nâng cấp và release notes liên quan.
- Thay đổi input/output contract.
- Thay đổi resource schema, default hoặc lifecycle.
- Kết quả validate, plan và kiểm thử cần thiết.
- Tác động tới state, replacement, downtime hoặc migration nếu có.

Đặc biệt, xem plan có đề xuất thay thế resource đang chứa dữ liệu hoặc tài nguyên quan trọng hay không. Một nâng cấp module có thể thay đổi nhiều resource ngay cả khi root module chỉ đổi một dòng version.

## 10. CI/CD và tính tái lập dependency

CI/CD nên dùng cùng source revision, provider lock file và module pinning đã được review. Một pipeline triển khai có thể thực hiện:

```shell
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

Trong bước init:

- Terraform dùng provider version đã khóa.
- Module Registry được tải theo version constraint trong module block.
- Git module được lấy theo ref đã khai báo.
- Lock file không bị thay đổi âm thầm do tùy chọn readonly.

Nếu lock file chưa có checksum cho nền tảng chạy CI, hãy cập nhật lock file trước trong pull request bằng lệnh phù hợp, chẳng hạn `terraform providers lock` với platform tương ứng. Không giải quyết bằng cách bỏ lock file khỏi repository.

Bước apply cần dùng plan artifact đã review theo quy trình triển khai của nhóm. Việc khóa dependency giúp kết quả plan ổn định hơn, nhưng không tự bảo đảm mọi yếu tố bên ngoài đều bất biến. Data source có thể trả về dữ liệu khác theo thời điểm; API cloud, remote state, credential, biến môi trường và cấu hình backend cũng có thể ảnh hưởng kết quả.

Vì vậy, để tái lập một lần triển khai, cần lưu cả commit, lock file, module refs, input variables, Terraform CLI version, backend/workspace và plan artifact theo chính sách bảo mật phù hợp.

## 11. Lỗi thường gặp khi quản lý phiên bản

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Provider được nâng cấp ngoài dự kiến | Lock file bị xóa hoặc chạy init với `-upgrade` | Khôi phục lock file đã review và kiểm soát lần nâng cấp |
| Init báo không có provider version phù hợp | Constraint từ root và child module xung đột | Kiểm tra toàn bộ required_providers và chọn dải tương thích |
| Module Registry thay đổi sau lần init | Module dùng constraint rộng và không có lock file module tương ứng | Pin exact version hoặc thu hẹp constraint |
| Git module thay đổi dù source không đổi | Source dùng branch hoặc tag có thể di chuyển | Pin commit SHA hoặc tag bất biến theo quy trình phát hành |
| CI báo lock file cần cập nhật | Lock file thiếu platform checksum hoặc không khớp dependency | Cập nhật lock file có chủ đích và commit |
| CI không được phép ghi lock file | Dùng `-lockfile=readonly` nhưng file chưa được chuẩn bị | Cập nhật lock file trong pull request dependency |
| Nâng provider làm plan thay đổi lớn | Schema hoặc behavior của provider đã đổi | Đọc release notes, tách nâng cấp và review từng resource diff |
| Nâng module làm resource replacement | Module đổi resource arguments, defaults hoặc cấu trúc | Kiểm tra changelog, moved block và kế hoạch migration |
| Nghĩ rằng lock file cố định module | Nhầm phạm vi của `.terraform.lock.hcl` | Pin module bằng version constraint hoặc Git ref |
| Module local không có version | Local source không hỗ trợ thuộc tính version | Quản lý module local theo commit/revision của repository |

## Checklist

- [ ] Đã khai báo provider source address và version constraint trong required_providers.
- [ ] Root và child module có provider constraints tương thích.
- [ ] Đã commit `.terraform.lock.hcl` vào repository.
- [ ] Lock file được tạo và cập nhật bằng Terraform, không sửa hash thủ công.
- [ ] Đã chuẩn bị checksum cho các nền tảng CI/developer cần hỗ trợ.
- [ ] Đã phân biệt provider lock file với module version constraint.
- [ ] Module Registry có source và version constraint rõ ràng.
- [ ] Module Git dùng ref đã review; production ưu tiên commit SHA hoặc tag bất biến.
- [ ] Module local được quản lý theo commit/revision của repository.
- [ ] Không dựa vào `.terraform/` để làm dependency lock file dùng chung.
- [ ] Chỉ dùng `terraform init -upgrade` trong quy trình nâng cấp có chủ đích.
- [ ] CI dùng lock file readonly khi phù hợp.
- [ ] Đã review release notes, input/output contract và provider compatibility.
- [ ] Đã xem plan để phát hiện replacement hoặc thay đổi ngoài ý muốn.
- [ ] Đã ghi nhận commit, Terraform version, provider lock và module refs cho lần triển khai.

## Tài liệu tham khảo

- [Terraform Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock)
- [Terraform CLI: init](https://developer.hashicorp.com/terraform/cli/commands/init)
- [Terraform CLI: providers lock](https://developer.hashicorp.com/terraform/cli/commands/providers/lock)
- [Terraform Language: Provider Requirements](https://developer.hashicorp.com/terraform/language/providers/requirements)
- [Terraform Language: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform Module Sources](https://developer.hashicorp.com/terraform/language/modules/sources)
