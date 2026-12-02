# Viết README, examples và hướng dẫn vòng đời sử dụng

## 1. Tài liệu là một phần của module Terraform

Một Terraform module có thể đóng gói nhiều resource thành một giao diện tái sử dụng. Tuy nhiên, người dùng chỉ có thể sử dụng module an toàn khi hiểu rõ module tạo ra gì, cần những đầu vào nào, cung cấp đầu ra nào, yêu cầu phiên bản Terraform/provider ra sao và thay đổi module sẽ ảnh hưởng đến state như thế nào.

Ba thành phần tài liệu quan trọng là:

- **README** giải thích mục đích, yêu cầu, giao diện input/output, cách gọi module và các giới hạn cần biết.
- **Examples** cung cấp các root module độc lập minh họa những cách sử dụng có thể chạy và kiểm tra được.
- **Hướng dẫn vòng đời** mô tả cách khởi tạo, triển khai, nâng cấp, di chuyển state, ngừng sử dụng và xóa module một cách có kiểm soát.

Tài liệu tốt giúp người dùng trả lời nhanh: module giải quyết việc gì, cần chuẩn bị gì, dùng như thế nào, có thể thay đổi gì và cần kiểm tra gì trước khi apply. Đây cũng là hợp đồng giữa người phát triển module và các nhóm tiêu thụ module.

## 2. Tổ chức cấu trúc thư mục module

Một cấu trúc phổ biến cho module có thể như sau:

```text
modules/
  network/
    README.md
    main.tf
    variables.tf
    outputs.tf
    versions.tf
    examples/
      basic/
        main.tf
        variables.tf
        outputs.tf
        README.md
      with-existing-vpc/
        main.tf
        variables.tf
        outputs.tf
        README.md
    modules/
      subnet/
        main.tf
        variables.tf
        outputs.tf
```

Các tệp `.tf` trong cùng một thư mục tạo thành một module; tên tệp chỉ giúp tổ chức nội dung. Có thể tách `main.tf`, `variables.tf`, `outputs.tf` và `versions.tf` theo trách nhiệm để người đọc dễ tìm.

Thư mục `examples/` chứa các root module minh họa. Mỗi thư mục ví dụ nên có đủ cấu hình để người dùng hiểu cách gọi module từ một cấu hình bên ngoài. Không nên đặt ví dụ phụ thuộc ngầm vào state hoặc tệp biến riêng trên máy tác giả.

Không cần tạo mọi thư mục con nếu module nhỏ. Cấu trúc nên phản ánh quy mô và các trường hợp sử dụng thực tế; điều quan trọng là README dẫn đúng đến các ví dụ và tệp liên quan.

## 3. README cần trả lời những câu hỏi nào?

README nên được viết cho người lần đầu sử dụng module và không biết các quyết định nội bộ của người phát triển. Một bố cục hữu ích gồm:

1. Tên module và mô tả ngắn.
2. Mục đích, trường hợp sử dụng và phạm vi không hỗ trợ.
3. Yêu cầu Terraform và provider.
4. Nguồn module và cách pin phiên bản.
5. Cách sử dụng nhanh với ví dụ HCL hoàn chỉnh.
6. Bảng input variables và validation quan trọng.
7. Bảng outputs và ý nghĩa của từng giá trị.
8. Provider/module/resource mà module sử dụng.
9. Liên kết tới các ví dụ và cách chạy chúng.
10. Hướng dẫn nâng cấp, thay đổi có thể gây replacement và ngừng sử dụng.
11. Hỗ trợ, đóng góp, giấy phép và lịch sử phiên bản nếu phù hợp.

Phần đầu README nên nêu rõ module tạo và quản lý những tài nguyên nào. Tránh mô tả chung chung như “module hạ tầng linh hoạt”; hãy nói rõ module tạo VPC, subnet, route table hoặc security group nào và người dùng chịu trách nhiệm cung cấp gì.

## 4. Mẫu README thực tế

Ví dụ README rút gọn cho module mạng:

````markdown
# Terraform AWS Network Module

Tạo VPC, subnet và route table cho một môi trường ứng dụng trên AWS.

## Scope
- Tạo một VPC và các subnet được khai báo.
- Hỗ trợ public/private subnet theo cấu hình đầu vào.
- Không tạo NAT Gateway hoặc VPN Gateway.

## Requirements
- Terraform >= 1.5.0
- AWS provider >= 5.0, < 6.0

## Usage
```hcl
module "network" {
  source = "app.terraform.io/example/network/aws"
  version = "~> 2.3"

  name       = "catalog-staging"
  cidr_block = "10.40.0.0/16"
}
```

## Inputs
| Name | Description | Type | Default | Required |
| --- | --- | --- | --- | --- |
| name | Tên môi trường | string | n/a | yes |
| cidr_block | CIDR của VPC | string | n/a | yes |

## Outputs
| Name | Description |
| --- | --- |
| vpc_id | ID của VPC |
| subnet_ids | Danh sách ID subnet |

## Examples
- [Basic](examples/basic)
- [Existing VPC](examples/with-existing-vpc)

## Upgrade notes
Xem CHANGELOG.md và hướng dẫn migration trước khi nâng major version.
````

Đây là nội dung mẫu. Khi dùng Markdown thực tế, cần bảo đảm hàng rào code block được đóng đúng và các liên kết trỏ đến đường dẫn tồn tại trong repository.

README nên cập nhật cùng PR thay đổi giao diện module. Nếu thêm input, đổi default, đổi output hoặc tăng ràng buộc provider, phần tài liệu tương ứng cũng cần được cập nhật trong cùng thay đổi.

## 5. Viết rõ Requirements và Providers

Người dùng cần biết phiên bản Terraform và provider nào được module hỗ trợ. Khai báo trong module có thể như sau:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

README cần phân biệt provider requirement với provider configuration. Module con khai báo provider source và version constraint mà nó cần; root module của người dùng thường cấu hình region, account và thông tin xác thực rồi truyền provider configuration xuống module.

Không nên ghi credential trong ví dụ README. Hãy dùng cơ chế xác thực của môi trường, profile CLI, biến môi trường hoặc workload identity theo nền tảng. Nếu module cần nhiều provider configuration hoặc alias, tài liệu phải chỉ rõ alias nào được yêu cầu và cách ánh xạ qua `providers` ở module call.

Version constraint của module và provider có mục đích khác nhau. Với module Registry, `version` trong module block chọn phiên bản module. Provider version được ràng buộc trong `required_providers` và được khóa tại root module tiêu thụ qua `.terraform.lock.hcl`.

## 6. Tài liệu hóa input variables

Mỗi input nên có `description`, `type`, default hợp lý nếu là tùy chọn và validation khi có quy tắc miền giá trị. Ví dụ:

```hcl
variable "name" {
  description = "Tên định danh cho mạng và các tài nguyên liên quan"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name phải là chuỗi không rỗng."
  }
}

variable "cidr_block" {
  description = "Dải CIDR IPv4 dùng cho VPC"
  type        = string
}

variable "tags" {
  description = "Các tag bổ sung áp dụng cho tài nguyên được hỗ trợ"
  type        = map(string)
  default     = {}
}
```

README nên có bảng input với các cột:

| Cột | Nội dung |
| --- | --- |
| Name | Tên biến đúng với HCL |
| Description | Ý nghĩa và cách dùng |
| Type | Kiểu Terraform, ví dụ `string`, `list(string)`, `map(object(...))` |
| Default | Giá trị mặc định hoặc `n/a` nếu bắt buộc |
| Required | Biến có bắt buộc người dùng truyền hay không |

Với kiểu phức hợp, nên cung cấp một ví dụ giá trị. Nếu một biến điều khiển danh sách subnet, giải thích rõ ý nghĩa từng thuộc tính, quy tắc CIDR, khả năng trùng tên và cách module xử lý phần tử bị bỏ qua.

Đừng chỉ ghi “configuration object” hoặc “map of values” mà không mô tả schema. Người dùng cần biết khóa nào được chấp nhận, trường nào bắt buộc và trường nào có default.

## 7. Tài liệu hóa outputs và resource được tạo

Mỗi output công khai nên có `description`:

```hcl
output "vpc_id" {
  description = "ID của VPC do module tạo"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Map ID subnet private theo khóa cấu hình"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

README cần giải thích output trả về kiểu gì, khóa có ý nghĩa ra sao và hệ thống gọi module có thể dùng nó cho mục đích nào. Nếu output nhạy cảm, đánh dấu `sensitive = true` trong HCL và cảnh báo người dùng rằng state vẫn cần được bảo vệ.

Nên có bảng resource/module/provider chính mà module tạo hoặc gọi. Không cần liệt kê mọi chi tiết nội bộ nếu nó khiến README khó đọc; tập trung vào những thành phần ảnh hưởng đến chi phí, quyền, kết nối và vòng đời của người dùng.

Ví dụ bảng tài nguyên:

| Thành phần | Vai trò | Ghi chú vòng đời |
| --- | --- | --- |
| `aws_vpc.main` | VPC chính | CIDR thay đổi có thể bị giới hạn bởi provider/API |
| `aws_subnet.private` | Các subnet private | Khóa `for_each` ảnh hưởng địa chỉ state |
| `aws_route_table.private` | Route table private | Route có thể ảnh hưởng kết nối workload |

Tên và hành vi cụ thể cần khớp với cấu hình thực tế của module. Nếu module tạo NAT Gateway, database hoặc tài nguyên tính phí đáng kể, README nên nêu rõ để người dùng ước tính chi phí.

## 8. Examples phải là các root module độc lập

Một ví dụ tốt có thể được người dùng sao chép vào thư mục thử nghiệm, khởi tạo và lập plan mà không cần biết cấu trúc nội bộ của module. Mỗi ví dụ nên thể hiện một trường hợp sử dụng cụ thể, không chỉ lặp lại cùng một đoạn gọi module với tên khác.

Ví dụ `examples/basic`:

```hcl
# examples/basic/main.tf
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

module "network" {
  source = "../../"

  name       = var.name
  cidr_block = var.cidr_block
  tags       = var.tags
}
```

```hcl
# examples/basic/variables.tf
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "name" {
  type    = string
  default = "demo-network"
}

variable "cidr_block" {
  type    = string
  default = "10.50.0.0/16"
}

variable "tags" {
  type    = map(string)
  default = { Environment = "demo" }
}
```

```hcl
# examples/basic/outputs.tf
output "vpc_id" {
  value       = module.network.vpc_id
  description = "ID của VPC được tạo bởi ví dụ"
}
```

Ví dụ này dùng local module source `../../`, tính từ thư mục `examples/basic` về thư mục module gốc. Nếu chuyển ví dụ sang một repository riêng, cần thay bằng source Registry hoặc Git phù hợp.

README của ví dụ nên ghi rõ prerequisite, cách cung cấp credential, lệnh khởi tạo, cách xem plan, cách apply nếu được phép và cách destroy tài nguyên sau khi thử nghiệm. Không để ví dụ phụ thuộc vào credential hoặc tệp `*.tfvars` riêng của tác giả.

## 9. Thiết kế examples theo trường hợp sử dụng

Nên chọn một số ví dụ thể hiện các nhu cầu khác nhau, chẳng hạn:

| Ví dụ | Nội dung minh họa | Người dùng học được |
| --- | --- | --- |
| `basic` | Gọi module với input bắt buộc và output chính | Cách bắt đầu nhanh |
| `with-existing-vpc` | Truyền ID mạng có sẵn thay vì tạo mới | Cách tích hợp với hạ tầng hiện hữu |
| `custom-tags` | Truyền map tag và quy tắc merge | Cách chuẩn hóa metadata |
| `multi-environment` | Gọi module cho nhiều môi trường hoặc instance | Cách tổ chức cấu hình theo môi trường |

Chỉ thêm ví dụ khi nó giải thích một trường hợp sử dụng có giá trị. Mỗi ví dụ cần được giữ đồng bộ với giao diện module và phiên bản provider được khai báo.

Không đặt backend production hoặc thông tin tài khoản thật trong ví dụ công khai. Nếu cần minh họa remote backend, dùng cấu hình placeholder và giải thích rằng người dùng phải tự cấu hình backend trong root module của họ.

## 10. Viết hướng dẫn sử dụng theo vòng đời

Tài liệu không nên dừng ở bước gọi module lần đầu. Người dùng cần biết module được lấy về, lập kế hoạch, áp dụng, nâng cấp và loại bỏ như thế nào.

Một vòng đời tiêu chuẩn gồm:

1. Chọn nguồn module và phiên bản phù hợp.
2. Khai báo module block và các input cần thiết.
3. Cấu hình provider/backend ở root module.
4. Chạy `terraform init` để tải module và provider.
5. Chạy `terraform validate` và `terraform plan`.
6. Review thay đổi, đặc biệt là replacement/destroy.
7. Apply theo quy trình phê duyệt của môi trường.
8. Đọc outputs và kiểm tra dịch vụ sau triển khai.
9. Nâng cấp phiên bản module theo changelog và migration guide.
10. Ngừng sử dụng hoặc xóa module sau khi đánh giá tác động state.

README nên có một đoạn quick start, sau đó liên kết đến ví dụ đầy đủ và hướng dẫn nâng cấp. Với module được dùng ở nhiều môi trường, cần nói rõ quy trình triển khai riêng cho từng workspace/backend.

## 11. Chọn source và pin phiên bản module

Module có thể được gọi từ thư mục local, Terraform Registry hoặc Git repository. Ví dụ Registry:

```hcl
module "network" {
  source  = "app.terraform.io/example/network/aws"
  version = "~> 2.3"
}
```

Ví dụ Git với tag phát hành:

```hcl
module "network" {
  source = "git::https://github.com/example/terraform-aws-network.git?ref=v2.3.1"
}
```

`version` được dùng cho module Registry. Với Git source, chọn ref như tag hoặc commit theo chính sách của nhóm. Local path không có thuộc tính `version`; nội dung được lấy từ thư mục tại chỗ.

Pin phiên bản giúp plan có thể tái lập và tránh tự động nhận thay đổi mới ngoài ý muốn. Dải `~> 2.3` chấp nhận các phiên bản phù hợp trong nhánh tương thích theo quy tắc pessimistic constraint; tag `v2.3.1` chỉ rõ một bản phát hành Git.

Khi nâng cấp module, người dùng có thể chạy `terraform init -upgrade` để Terraform xem xét phiên bản mới trong các ràng buộc. Không nên nâng cấp trực tiếp production mà chưa xem changelog, migration guide và plan.

## 12. SemVer và cam kết tương thích

Nếu module phát hành phiên bản theo Semantic Versioning, nên định nghĩa rõ ý nghĩa của major, minor và patch:

- **Patch**: sửa lỗi hoặc cập nhật không làm thay đổi hợp đồng công khai theo cách phá vỡ tương thích.
- **Minor**: thêm tính năng tương thích ngược, chẳng hạn thêm input tùy chọn hoặc output mới.
- **Major**: thay đổi phá vỡ tương thích, ví dụ đổi tên input bắt buộc, xóa output, đổi kiểu dữ liệu hoặc thay đổi hành vi mặc định có ảnh hưởng lớn.

Không phải mọi thay đổi Terraform đều được đánh giá chỉ bằng HCL diff. Thay đổi có thể giữ nguyên tên input nhưng làm resource bị replacement hoặc đổi địa chỉ state. Nếu tác động đến tài nguyên hiện hữu, changelog và migration guide phải giải thích rõ.

Mỗi bản phát hành nên có tag bất biến, changelog và thông tin tương thích Terraform/provider. Tránh di chuyển tag cũ sang nội dung mới vì người dùng có thể không biết mình đang chạy mã nào.

## 13. Hướng dẫn nâng cấp module an toàn

Khi nâng module từ một phiên bản sang phiên bản khác:

1. Đọc changelog và migration guide giữa phiên bản hiện tại và phiên bản đích.
2. Xác nhận Terraform CLI và provider đáp ứng yêu cầu mới.
3. Thay version constraint hoặc source ref trong root module.
4. Chạy `terraform init -upgrade` trong nhánh thay đổi được kiểm soát.
5. Review `.terraform.lock.hcl` nếu provider được nâng cấp cùng lúc.
6. Chạy `terraform validate` và tạo plan mới.
7. Kiểm tra resource address, replacement, destroy, output và phụ thuộc.
8. Thử nghiệm ở môi trường thấp trước khi nâng cấp production.
9. Lưu lại phiên bản cũ, plan và phương án phục hồi.
10. Chỉ apply sau khi reviewer/approver chấp thuận đúng plan.

Module Registry và Git module source không được khóa giống provider trong `.terraform.lock.hcl`. Vì vậy, cần pin module source/version rõ ràng và quản lý thay đổi nguồn module qua review mã nguồn.

## 14. Migration khi thay đổi cấu trúc resource bên trong module

Thay đổi địa chỉ resource trong module có thể khiến Terraform nghĩ tài nguyên cũ đã bị xóa và tài nguyên mới cần tạo. Ví dụ đổi tên resource từ `aws_subnet.private` sang `aws_subnet.application` làm thay đổi địa chỉ state.

Module có thể dùng `moved` block để chỉ rõ địa chỉ cũ chuyển sang địa chỉ mới:

```hcl
moved {
  from = aws_subnet.private
  to   = aws_subnet.application
}
```

Với module được phát hành cho nhiều người dùng, `moved` block cần được giữ trong phiên bản mới để state cũ có thể nâng cấp. README/changelog nên ghi rõ thay đổi địa chỉ và điều kiện migration.

Nếu chuyển resource từ root module vào module con hoặc đổi cấu trúc module, địa chỉ cũ/mới có thể bao gồm module path. Cần cung cấp ví dụ migration chính xác và yêu cầu người dùng kiểm tra plan trước khi apply.

Không xóa moved block ngay sau khi tác giả đã nâng cấp state của mình. Người dùng khác có thể vẫn đang ở địa chỉ cũ và cần chỉ dẫn đó trong quá trình nâng cấp.

## 15. Hướng dẫn vòng đời resource bên trong module

Module thường tạo nhiều resource có phụ thuộc. Người dùng cần biết thay đổi input nào có thể dẫn đến cập nhật tại chỗ, thay thế hoặc xóa. Ví dụ:

| Thay đổi đầu vào | Tác động có thể xảy ra | Điều cần nêu trong tài liệu |
| --- | --- | --- |
| Đổi tag | Cập nhật tại chỗ nếu provider hỗ trợ | Không dự kiến downtime nếu API cập nhật trực tiếp |
| Đổi CIDR hoặc thuộc tính bất biến | Có thể buộc thay thế resource | Phạm vi phụ thuộc và khả năng gián đoạn |
| Xóa khóa khỏi map `for_each` | Instance tương ứng bị loại khỏi cấu hình | Resource có thể bị destroy; cần xác nhận dữ liệu |
| Đổi khóa `for_each` | Địa chỉ state thay đổi | Có thể cần `moved` block hoặc migration |
| Bỏ một module block | Các resource do module quản lý có thể bị destroy | Phải review plan và dữ liệu trước khi xóa |

Resource lifecycle meta-arguments như `create_before_destroy`, `prevent_destroy`, `ignore_changes` và `replace_triggered_by` được khai báo trong khối `lifecycle` của resource tương ứng bên trong module.

Một module block ở root module không hỗ trợ khối `lifecycle`. Module call có các meta-argument riêng như `count`, `for_each`, `providers` và `depends_on`; không được viết `lifecycle {}` trực tiếp bên trong module block. Nếu cần bảo vệ resource, module author phải thiết kế lifecycle rule tại resource và tài liệu hóa tác động cho người dùng.

`prevent_destroy` có giới hạn: nó ngăn destroy khi resource block còn trong cấu hình, nhưng không phải cơ chế lưu giữ độc lập nếu người dùng xóa cả resource/module khỏi cấu hình. Vì vậy, không dùng nó thay cho backup, retention policy hoặc kiểm soát phê duyệt.

## 16. Hướng dẫn ngừng sử dụng và xóa module

Ngừng sử dụng module là một thay đổi vòng đời, không chỉ là xóa thư mục hoặc bỏ module block. Khi module block bị xóa khỏi cấu hình, Terraform thường lên kế hoạch destroy các resource instance thuộc module đó nếu chúng vẫn nằm trong state và không được di chuyển sang địa chỉ khác.

Trước khi xóa:

- Xác định tất cả resource address do module quản lý.
- Xác định tài nguyên có dữ liệu lâu dài hoặc được hệ thống khác phụ thuộc.
- Đánh giá backup, retention, downtime và chi phí.
- Kiểm tra có cần chuyển resource sang module khác hoặc root module khác không.
- Dùng `moved` block hoặc quy trình state migration nếu mục tiêu là chuyển quyền quản lý mà không tạo/xóa vật lý.
- Chạy plan và review toàn bộ thao tác destroy.
- Chỉ apply sau khi có phê duyệt phù hợp.

Nếu chỉ muốn ngừng dùng một module nhưng giữ tài nguyên hiện hữu, cần lập kế hoạch chuyển địa chỉ state và cấu hình trước khi bỏ module cũ. Không xóa module block rồi hy vọng Terraform tự giữ tài nguyên.

Module author nên công bố chính sách deprecation: phiên bản nào còn được hỗ trợ, thời điểm ngừng phát hành, phiên bản thay thế và hướng dẫn di chuyển. Người dùng cần thời gian nâng cấp và không nên bị bất ngờ bởi một major release loại bỏ giao diện đang sử dụng.

## 17. Kiểm thử examples và tài liệu

Examples là cấu hình thực tế nên cần được kiểm tra cùng module. Một quy trình kiểm tra có thể gồm:

```bash
terraform fmt -check -recursive
terraform init
terraform validate
terraform plan
```

Các lệnh này minh họa kiểm tra định dạng, khởi tạo dependency, xác thực cấu hình và lập kế hoạch. Chạy chúng trong từng thư mục example phù hợp với cách tổ chức repository.

Với Terraform hỗ trợ `terraform test`, module author có thể viết test file để kiểm tra contract, output hoặc hành vi của module. Các test có thể dùng mock provider hoặc triển khai vào môi trường kiểm thử tùy khả năng và thiết kế của dự án. Không nên giả định mọi test đều miễn phí hoặc không tạo tài nguyên; đọc rõ cấu hình test trước khi chạy.

README và examples cần được review khi:

- Thêm, xóa hoặc đổi input/output.
- Thay đổi version constraint hoặc provider alias.
- Thay đổi resource address hoặc lifecycle behavior.
- Thay đổi default có ảnh hưởng đến tài nguyên.
- Thay đổi source path hoặc cấu trúc thư mục.
- Phát hành phiên bản mới hoặc đánh dấu deprecation.

Có thể dùng công cụ sinh bảng tài liệu từ `variables.tf` và `outputs.tf`, nhưng kết quả sinh tự động vẫn cần người kiểm tra mô tả, ví dụ, liên kết và các ghi chú vận hành. README không nên chỉ là danh sách tên biến thiếu ngữ cảnh.

## 18. Những lỗi thường gặp khi tài liệu hóa module

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| README chỉ mô tả mục đích chung | Người dùng không biết module tạo gì và không tạo gì | Nêu rõ scope, resource chính và giới hạn |
| Thiếu type/default/required trong bảng input | Người dùng truyền sai kiểu hoặc bỏ sót biến | Đồng bộ bảng input với `variables.tf` |
| Không mô tả output | Người dùng không biết lấy ID/endpoint nào để nối module khác | Mô tả type, ý nghĩa và ví dụ tham chiếu output |
| Examples phụ thuộc file local của tác giả | Người dùng không thể tái lập ví dụ | Tạo root module độc lập, khai báo đủ biến và prerequisite |
| Ví dụ hardcode credential | Rò rỉ thông tin xác thực | Dùng workload identity, profile hoặc secret manager |
| Không pin phiên bản module | Thay đổi nguồn ngoài ý muốn làm plan khác nhau | Pin Registry version hoặc Git tag/commit |
| Không có changelog/migration guide | Người dùng không biết thay đổi có phá vỡ tương thích không | Công bố thay đổi theo phiên bản và hướng dẫn migration |
| Đổi resource address mà không có moved block | Terraform có thể đề xuất destroy/create | Cung cấp moved block hoặc quy trình migration rõ ràng |
| Nghĩ module block hỗ trợ lifecycle | Cấu hình HCL không hợp lệ | Đặt lifecycle rule bên trong resource của module |
| Xóa module mà không đọc plan | Có thể destroy tài nguyên và mất dữ liệu | Review state, phụ thuộc, backup và plan trước khi apply |

## 19. Checklist phát hành module

- [ ] README nêu rõ mục đích, phạm vi và trường hợp không hỗ trợ.
- [ ] Terraform version và provider requirements được ghi chính xác.
- [ ] Cách chọn source và pin phiên bản có ví dụ.
- [ ] Bảng input phản ánh đúng tên, type, default và required.
- [ ] Bảng output giải thích rõ giá trị và mục đích sử dụng.
- [ ] Resource/provider/module chính được mô tả đủ để đánh giá tác động.
- [ ] Examples là root module độc lập và có README riêng.
- [ ] Examples không chứa credential hoặc phụ thuộc vào file riêng của tác giả.
- [ ] Changelog và SemVer phản ánh đúng mức độ tương thích.
- [ ] Migration guide mô tả thay đổi resource address và input/output.
- [ ] Hướng dẫn upgrade, deprecation và destroy có cảnh báo cần thiết.
- [ ] Lifecycle behavior và các thuộc tính có thể gây replacement được giải thích.
- [ ] Plan của từng ví dụ đã được review theo môi trường phù hợp.
- [ ] Các liên kết trong README trỏ tới đúng tệp và phiên bản.

## 20. Kết luận

README, examples và hướng dẫn vòng đời là hợp đồng sử dụng của một Terraform module. README cần mô tả rõ scope, yêu cầu, input/output, provider và cách pin phiên bản. Examples nên là các root module độc lập minh họa trường hợp sử dụng thực tế. Hướng dẫn vòng đời phải giải thích cách khởi tạo, plan, apply, nâng cấp, migration, deprecation và xóa module.

Khi phát hành module, hãy đồng bộ tài liệu với giao diện HCL, áp dụng SemVer, cung cấp changelog và giữ các chỉ dẫn `moved` cần thiết để người dùng nâng cấp state an toàn. Nêu rõ lifecycle rule nằm trong resource của module, còn module call không có khối `lifecycle`. Người dùng cần đọc plan trước khi apply hoặc xóa module, bởi thay đổi phiên bản và địa chỉ state có thể dẫn đến replacement hoặc destroy tài nguyên. Tài liệu đầy đủ giúp module dễ tái sử dụng, dễ review và có vòng đời vận hành dự đoán được.
