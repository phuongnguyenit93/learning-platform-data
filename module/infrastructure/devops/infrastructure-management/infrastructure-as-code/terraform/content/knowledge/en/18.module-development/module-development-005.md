# Truyền dữ liệu và nối các module qua đầu vào cùng đầu ra

## Mục tiêu

Một cấu hình Terraform thường được chia thành nhiều module để tách trách nhiệm và tái sử dụng. Module mạng có thể tạo VPC và subnet; module ứng dụng cần ID của VPC và subnet để tạo máy chủ; module database cần subnet và security group để triển khai cơ sở dữ liệu. Các module cần trao đổi dữ liệu có cấu trúc, có tên rõ ràng và được kiểm tra kiểu trước khi Terraform thực hiện thay đổi.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Xây dựng module`, bài này tập trung vào hợp đồng input/output và cách kết nối các module thông qua root module để hình thành một cấu hình có luồng dữ liệu rõ ràng.

Sau khi hoàn thành, bạn có thể:

- Phân biệt input variable và output value trong một module.
- Truyền output của child module vào input của child module khác qua module gọi.
- Thiết kế input có type constraint, description và validation phù hợp.
- Truyền các kiểu dữ liệu như string, list, map và object giữa các module.
- Dùng output để công bố những giá trị cần thiết từ resource hoặc module con.
- Hiểu cách tham chiếu output tạo dependency trong đồ thị Terraform.
- Re-export output từ child module ở root module.
- Truyền dữ liệu nhạy cảm có kiểm soát và hiểu giới hạn của `sensitive`.
- Thiết kế giao diện module ổn định để thay đổi nội bộ ít ảnh hưởng tới module gọi.

## Input và output tạo thành hợp đồng module

Mỗi module có thể nhận dữ liệu từ module gọi thông qua input variables và công bố dữ liệu cho module gọi thông qua output values.

| Thành phần | Khai báo bằng | Vai trò | Ví dụ |
|---|---|---|---|
| Input | `variable` | Nhận giá trị từ module cha hoặc người gọi | `variable "vpc_id" { type = string }` |
| Output | `output` | Công bố một giá trị ra khỏi module hiện tại | `output "vpc_id" { value = aws_vpc.this.id }` |
| Module call | `module` | Chọn source và truyền giá trị vào child module | `vpc_id = module.network.vpc_id` |
| Module reference | `module.<name>.<output>` | Đọc output của một module call | `module.network.private_subnet_ids` |

Input và output là giao diện công khai của module. Người gọi cần biết tên input, kiểu dữ liệu, ý nghĩa và điều kiện sử dụng. Người gọi không cần biết module tạo resource nội bộ bằng cách nào.

Một module con không thể tự tham chiếu trực tiếp sibling module khác trong root module. Root module đóng vai trò kết nối: đọc output của module cung cấp rồi gán giá trị đó cho input của module tiêu thụ.

## Luồng dữ liệu qua root module

Giả sử cấu hình có ba phần: module `network` tạo mạng, module `application` tạo máy chủ ứng dụng, và root module kết nối hai phần đó.

~~~mermaid
flowchart LR
    V[Root input variables] --> N[Module network]
    N -->|vpc_id, subnet_ids| R[Root module wiring]
    R -->|vpc_id, subnet_ids| A[Module application]
    A -->|instance_ids| R
    R --> O[Root outputs]
~~~

Luồng diễn ra theo các bước:

1. Root module nhận các giá trị đầu vào như CIDR, region và AMI ID.
2. Root module truyền CIDR vào input của module `network`.
3. Module `network` tạo VPC/subnet và công bố ID bằng output.
4. Root module tham chiếu output của `network` và truyền vào input của `application`.
5. Module `application` dùng các input đó để tạo tài nguyên ứng dụng.
6. Root module có thể công bố lại output của `application` cho người gọi bên ngoài.

Tham chiếu output tạo ra quan hệ phụ thuộc dữ liệu. Terraform hiểu module tiêu thụ cần kết quả từ module cung cấp và sắp xếp các thao tác theo dependency graph.

## Cấu trúc thư mục ví dụ

Ví dụ sử dụng AWS provider và hai child module:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    ├── network/
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── application/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

Các file `.tf` trong cùng thư mục hợp thành một module. Tách `main.tf`, `variables.tf` và `outputs.tf` là quy ước giúp tổ chức nội dung; Terraform không yêu cầu các tên file này.

## Bước 1: Khai báo input cho module cung cấp dữ liệu

Module `network` chịu trách nhiệm tạo VPC và private subnet. Trước tiên, khai báo các input mà module cần trong `modules/network/variables.tf`:

~~~hcl
variable "vpc_cidr" {
  description = "Dải CIDR của VPC."
  type        = string
}

variable "private_subnet_cidrs" {
  description = "Danh sách CIDR của các private subnet."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_cidrs) > 0
    error_message = "Cần khai báo ít nhất một private subnet CIDR."
  }
}

variable "common_tags" {
  description = "Các tag dùng chung cho tài nguyên mạng."
  type        = map(string)
  default     = {}
}
~~~

`type` mô tả kiểu dữ liệu module mong đợi. `description` giúp người gọi hiểu mục đích của input. `default` làm cho input trở thành tùy chọn; nếu không có default, người gọi phải cung cấp giá trị. `validation` kiểm tra điều kiện của giá trị đầu vào và báo lỗi sớm khi dữ liệu không hợp lệ.

Các kiểu dữ liệu thường dùng khi thiết kế giao diện module:

| Kiểu | Dùng cho | Ví dụ |
|---|---|---|
| `string` | ID, tên, CIDR, region | `"10.20.0.0/16"` |
| `number` | Số lượng, dung lượng, timeout | `3` |
| `bool` | Bật/tắt một tính năng | `true` |
| `list(string)` | Danh sách có thứ tự | `["10.20.1.0/24", "10.20.2.0/24"]` |
| `set(string)` | Tập giá trị duy nhất, không dựa vào thứ tự | `toset(["api", "worker"])` |
| `map(string)` | Tập key/value cùng kiểu | `{ Environment = "prod" }` |
| `object({...})` | Bản ghi gồm các thuộc tính có kiểu xác định | `{ name = "api", size = 2 }` |

Khai báo kiểu cụ thể giúp Terraform kiểm tra dữ liệu tại ranh giới module và làm rõ hợp đồng cho người sử dụng.

## Bước 2: Tạo resource và công bố output từ module network

Trong `modules/network/main.tf`, dùng các input để tạo VPC và subnet:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.common_tags, {
    Name = "application-vpc"
  })
}

resource "aws_subnet" "private" {
  count      = length(var.private_subnet_cidrs)
  vpc_id     = aws_vpc.this.id
  cidr_block = var.private_subnet_cidrs[count.index]

  tags = merge(var.common_tags, {
    Name = "private-${count.index + 1}"
  })
}
~~~

Trong `modules/network/outputs.tf`, công bố ID mà module khác cần:

~~~hcl
output "vpc_id" {
  description = "ID của VPC được module network tạo."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Danh sách ID của các private subnet."
  value       = aws_subnet.private[*].id
}
~~~

Output `vpc_id` là một string. Output `private_subnet_ids` là một tuple các ID lấy từ resource collection. Khi truyền sang input có kiểu `list(string)`, Terraform có thể chuyển đổi tuple tương thích sang list. Nếu muốn giao diện output thể hiện rõ kiểu list, có thể dùng `tolist(aws_subnet.private[*].id)`.

Output không nhất thiết phải là ID. Nó có thể là một thuộc tính resource, local value, data source hoặc object tổng hợp. Hãy chỉ công bố các giá trị mà module gọi cần; tránh đưa toàn bộ chi tiết nội bộ ra giao diện công khai.

## Bước 3: Khai báo input cho module tiêu thụ dữ liệu

Module `application` cần VPC ID và danh sách subnet ID do module `network` cung cấp. Trong `modules/application/variables.tf`:

~~~hcl
variable "vpc_id" {
  description = "VPC nơi ứng dụng được triển khai."
  type        = string
}

variable "private_subnet_ids" {
  description = "Danh sách private subnet dành cho ứng dụng."
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_ids) > 0
    error_message = "Module application cần ít nhất một private subnet."
  }
}

variable "ami_id" {
  description = "AMI ID dùng để tạo EC2 instance."
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance."
  type        = string
  default     = "t3.micro"
}

variable "common_tags" {
  description = "Tag dùng chung cho tài nguyên ứng dụng."
  type        = map(string)
  default     = {}
}
~~~

Input của module nhận nên mô tả chính xác dữ liệu cần dùng. Không yêu cầu người gọi truyền cả object lớn nếu module chỉ cần một vài thuộc tính; ngược lại, nếu nhiều giá trị luôn đi cùng nhau và tạo thành một hợp đồng logic, có thể gom chúng vào một object.

## Bước 4: Dùng input để tạo resource trong module application

Trong `modules/application/main.tf`:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_security_group" "app" {
  name        = "application-sg"
  description = "Security group for application instances"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.common_tags, {
    Name = "application-sg"
  })
}

resource "aws_instance" "app" {
  count                  = length(var.private_subnet_ids)
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_ids[count.index]
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = merge(var.common_tags, {
    Name = "application-${count.index + 1}"
  })
}
~~~

Resource ứng dụng sử dụng `var.vpc_id` để đặt security group vào đúng VPC và `var.private_subnet_ids` để chọn subnet cho từng instance. Module không cần biết VPC được tạo bởi resource block nào; nó chỉ cần hợp đồng input đã khai báo.

Security group trong ví dụ chỉ minh họa luồng dữ liệu module. Cấu hình production cần bổ sung ingress rule phù hợp, giới hạn egress theo yêu cầu, kiểm tra AMI theo region và tuân thủ chính sách bảo mật của tổ chức.

Trong `modules/application/outputs.tf`, công bố các giá trị mà module gọi có thể cần:

~~~hcl
output "instance_ids" {
  description = "Danh sách ID của các EC2 instance ứng dụng."
  value       = aws_instance.app[*].id
}

output "security_group_id" {
  description = "ID security group của ứng dụng."
  value       = aws_security_group.app.id
}
~~~

## Bước 5: Nối các module tại root module

Root module nhận cấu hình môi trường và gọi các child module. Trong `variables.tf` ở root:

~~~hcl
variable "aws_region" {
  description = "AWS region triển khai."
  type        = string
  default     = "ap-southeast-1"
}

variable "vpc_cidr" {
  description = "CIDR của VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "private_subnet_cidrs" {
  description = "CIDR của private subnet."
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "ami_id" {
  description = "AMI ID phù hợp với region đã chọn."
  type        = string
}

variable "environment" {
  description = "Tên môi trường triển khai."
  type        = string
  default     = "dev"
}
~~~

Trong `main.tf` của root module, cấu hình provider và kết nối hai module:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

module "network" {
  source = "./modules/network"

  vpc_cidr             = var.vpc_cidr
  private_subnet_cidrs = var.private_subnet_cidrs
  common_tags          = local.common_tags
}

module "application" {
  source = "./modules/application"

  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  ami_id             = var.ami_id
  instance_type      = "t3.micro"
  common_tags        = local.common_tags
}
~~~

Hai dòng kết nối quan trọng là:

~~~hcl
vpc_id             = module.network.vpc_id
private_subnet_ids = module.network.private_subnet_ids
~~~

`module.network` là tên module call ở root; `vpc_id` và `private_subnet_ids` là tên output trong module `network`. Các giá trị này được gán cho input cùng tên của module `application`. Tên input ở module nhận không bắt buộc phải trùng tên output nguồn, nhưng dùng tên nhất quán giúp cấu hình dễ đọc.

Provider configuration mặc định thường được kế thừa từ root module xuống child module. Nếu có nhiều tài khoản hoặc region, root có thể truyền provider alias tường minh qua thuộc tính `providers` trong module call. Provider configuration là kết nối tới nền tảng đích; không nên truyền access key hoặc secret như một input module thông thường.

## Truyền object để gom nhóm dữ liệu liên quan

Khi nhiều giá trị luôn đi cùng nhau, có thể thiết kế một input object thay vì tạo nhiều biến rời rạc. Ví dụ module database nhận cấu hình mạng và instance:

~~~hcl
variable "database_config" {
  description = "Cấu hình triển khai database."
  type = object({
    subnet_ids      = list(string)
    security_group  = string
    instance_class  = string
    storage_gb      = number
    encrypted       = bool
  })

  validation {
    condition = (
      length(var.database_config.subnet_ids) > 0 &&
      var.database_config.storage_gb >= 20
    )
    error_message = "Database cần ít nhất một subnet và storage tối thiểu 20 GB."
  }
}
~~~

Module gọi có thể truyền object:

~~~hcl
module "database" {
  source = "./modules/database"

  database_config = {
    subnet_ids     = module.network.private_subnet_ids
    security_group = module.security.database_security_group_id
    instance_class = "db.t3.medium"
    storage_gb     = 50
    encrypted      = true
  }
}
~~~

Trong child module, truy cập các trường qua `var.database_config.subnet_ids`, `var.database_config.instance_class` hoặc tên trường tương ứng. Object giúp nhóm giá trị thành một hợp đồng có cấu trúc. Tuy nhiên, object quá lớn hoặc gom các giá trị không liên quan có thể làm module khó tái sử dụng. Hãy chọn ranh giới theo một cấu hình logic.

Nếu một số thuộc tính có thể không được truyền, có thể dùng `optional(...)` trong object type constraint và đặt default phù hợp. Cần xác định rõ khác biệt giữa thuộc tính vắng mặt, `null` và giá trị mặc định để tránh tạo hành vi khó đoán.

## Output có thể là object hoặc map

Module cũng có thể công bố nhiều giá trị liên quan qua một output object:

~~~hcl
output "network_info" {
  description = "Thông tin mạng cần cho các module tiêu thụ."
  value = {
    vpc_id             = aws_vpc.this.id
    private_subnet_ids = aws_subnet.private[*].id
    cidr_block         = aws_vpc.this.cidr_block
  }
}
~~~

Module gọi có thể truyền toàn bộ object cho một input có object type constraint tương thích hoặc chọn một trường cụ thể như `module.network.network_info.vpc_id`. Output riêng lẻ phù hợp khi giá trị có vòng đời và ý nghĩa độc lập; output object phù hợp khi nhiều trường tạo thành một hợp đồng dữ liệu thống nhất.

Không khai báo `type` trong output block như với input variable. Terraform suy ra kiểu output từ biểu thức `value`; người viết nên dùng cấu trúc biểu thức nhất quán và mô tả rõ nội dung bằng `description`.

## Re-export output từ child module ở root

Output của child module chỉ được truy cập trong module gọi trực tiếp nó. Nó không tự động xuất hiện khi người dùng chạy `terraform output` ở root module. Nếu muốn công bố dữ liệu ra bên ngoài root module, cần tạo output ở root:

~~~hcl
output "network_vpc_id" {
  description = "VPC ID của môi trường hiện tại."
  value       = module.network.vpc_id
}

output "application_instance_ids" {
  description = "Danh sách ID instance của ứng dụng."
  value       = module.application.instance_ids
}

output "application_security_group_id" {
  description = "Security group ID của ứng dụng."
  value       = module.application.security_group_id
}
~~~

Sau khi apply thành công, có thể xem output của root module:

~~~shell
terraform output
terraform output network_vpc_id
terraform output -json
~~~

`terraform output` đọc output của root module từ state. Với child module lồng nhau, mỗi module cha cần công bố lại những giá trị mà module gọi phía trên cần sử dụng. Cách re-export này tạo giao diện rõ ràng cho từng ranh giới module.

## Tham chiếu output tạo dependency như thế nào?

Khi root module gán `module.network.vpc_id` cho input `vpc_id` của module `application`, Terraform tạo dependency từ module `application` tới module `network`. Terraform biết module ứng dụng cần giá trị từ module mạng trước khi hoàn tất những thao tác phụ thuộc vào giá trị đó.

~~~mermaid
flowchart TD
    I[Root input: CIDR và AMI] --> N[Module network]
    N -->|VPC ID và subnet IDs| A[Module application]
    A --> O[Root outputs]
~~~

Trong plan, các giá trị như VPC ID hoặc subnet ID có thể hiển thị là `(known after apply)` vì chúng chỉ được provider trả về sau khi resource được tạo. Điều này bình thường. Terraform vẫn biết quan hệ phụ thuộc dù giá trị cụ thể chưa có tại thời điểm plan.

Không cần thêm `depends_on` chỉ để lặp lại dependency đã được thể hiện bằng tham chiếu output/input. Chỉ cân nhắc `depends_on` khi có phụ thuộc thực sự nhưng không thể biểu diễn qua luồng dữ liệu, ví dụ một module cần đợi thao tác của module khác hoàn tất dù không tiêu thụ output trực tiếp. Dependency tường minh quá rộng có thể làm giảm khả năng thực hiện song song và khiến nhiều giá trị trở thành unknown lâu hơn.

## Truyền dữ liệu nhạy cảm giữa các module

Nếu output chứa secret, đánh dấu output là sensitive:

~~~hcl
output "database_password" {
  description = "Mật khẩu database do module database tạo."
  value       = random_password.database.result
  sensitive   = true
}
~~~

Input ở module nhận cũng nên khai báo sensitive:

~~~hcl
variable "database_password" {
  description = "Mật khẩu dùng để cấu hình kết nối database."
  type        = string
  sensitive   = true
}
~~~

Root module có thể truyền `module.database.database_password` vào input của module ứng dụng. Terraform giữ metadata nhạy cảm để giảm hiển thị vô tình trong CLI. Tuy nhiên, `sensitive = true` không mã hóa state và không bảo đảm secret không được lưu trong state hoặc saved plan. Bảo vệ backend, plan artifact và log vẫn là yêu cầu bắt buộc.

Khi có thể, ưu tiên workload identity hoặc secret manager để workload lấy credential khi chạy thay vì truyền secret qua nhiều module. Chỉ công bố output nhạy cảm khi module gọi thực sự cần giá trị đó.

## Thiết kế hợp đồng module ổn định

Input/output là API của module. Khi đổi tên input, xóa output hoặc thay đổi kiểu dữ liệu, module gọi có thể không còn tương thích. Một số nguyên tắc thiết kế:

- Đặt tên input/output theo ý nghĩa nghiệp vụ, ví dụ `private_subnet_ids`, `vpc_id`, `instance_ids`.
- Khai báo `type` cho input để người gọi biết chính xác kiểu dữ liệu.
- Viết `description` đủ rõ để hiểu mục đích và phạm vi giá trị.
- Dùng `validation` cho điều kiện đầu vào quan trọng, như số lượng tối thiểu hoặc định dạng.
- Dùng `default` chỉ khi có giá trị mặc định hợp lý; không đặt default để che một input bắt buộc.
- Chỉ xuất những giá trị cần thiết, tránh phụ thuộc vào chi tiết resource nội bộ.
- Giữ key map và for_each ổn định khi output được dùng làm danh tính resource ở module khác.
- Khi thay đổi hợp đồng, cập nhật mọi module gọi và review plan ở các môi trường liên quan.
- Version hóa module Registry hoặc Git source để người dùng biết khi nào giao diện thay đổi.

Không nên để module tiêu thụ tự truy vấn lại một tài nguyên mà module cung cấp đã tạo và có thể công bố output. Dùng output/input giữ dependency rõ ràng và tránh truy vấn theo tên hoặc filter có thể trả về nhầm đối tượng.

## Kiểm tra kết nối module trước khi apply

Sau khi viết cấu hình, chạy các lệnh kiểm tra từ root module:

~~~shell
terraform init
terraform fmt -recursive
terraform validate
terraform plan
~~~

Khi review plan, kiểm tra:

- Tên module call và `source` có đúng không.
- Tên output nguồn có tồn tại và được tham chiếu đúng không.
- Input của module nhận có đúng kiểu dữ liệu không.
- List/map/object có số lượng phần tử và key như dự kiến không.
- Các giá trị `(known after apply)` có xuất hiện ở vị trí hợp lý không.
- Dependency graph có phản ánh đúng thứ tự tạo tài nguyên không.
- Có resource nào bị thay thế hoặc xóa ngoài dự kiến không.
- Provider, account, region, backend và workspace có đúng môi trường không.

`terraform validate` kiểm tra cấu trúc và kiểu của cấu hình sau khi khởi tạo provider/module. `terraform plan` cho thấy các thay đổi dự kiến. Chỉ apply sau khi kế hoạch đã được review và phê duyệt theo quy trình của tổ chức.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Unsupported attribute` khi đọc module output | Output không tồn tại hoặc viết sai tên | Kiểm tra output block của child module và module call name |
| `Reference to undeclared module` | Tham chiếu sai tên module call hoặc module chưa được khai báo | Đối chiếu tên block `module` ở root module |
| Thiếu input variable | Module con khai báo input bắt buộc nhưng root chưa gán | Bổ sung giá trị tại module call hoặc default nếu thật sự hợp lý |
| Sai kiểu dữ liệu | Output không tương thích với type constraint của input | Kiểm tra `type`, cấu trúc list/map/object và chuyển đổi có chủ đích |
| Module sau chưa nhận được giá trị tại plan | Output phụ thuộc resource chỉ biết sau apply | Kiểm tra dependency; `(known after apply)` có thể là hành vi bình thường |
| Output child không xuất hiện trong `terraform output` | Chưa re-export output ở root module | Tạo root output với `value = module.child.output_name` |
| Dependency graph không đúng kỳ vọng | Luồng dữ liệu không thể hiện dependency hoặc tham chiếu sai | Nối output/input; chỉ dùng `depends_on` cho phụ thuộc ẩn cần thiết |
| Secret hiển thị trong log | Input/output chưa đánh dấu sensitive hoặc log xuất raw JSON | Đánh dấu sensitive, giới hạn output và bảo vệ state/plan/log |
| Module tiêu thụ truy vấn nhầm tài nguyên | Tự tìm tài nguyên bằng filter thay vì nhận ID từ module sở hữu | Công bố output rõ ràng và truyền qua input của module tiêu thụ |

Khi chẩn đoán, hãy lần theo dữ liệu từ nơi tạo resource, output của module cung cấp, module call tại parent, rồi tới input và resource của module nhận. Kiểm tra tên và kiểu ở từng ranh giới sẽ giúp xác định lỗi nhanh hơn.

## Bài tự kiểm tra

1. Input variable và output value có vai trò gì trong một module?
2. Vì sao root module cần đứng giữa để truyền output của `network` sang input của `application`?
3. Tham chiếu `module.network.vpc_id` tạo dependency như thế nào?
4. Khi nào nên dùng một output object thay vì nhiều output riêng?
5. Vì sao output của child module không tự động xuất hiện trong `terraform output` ở root?
6. `sensitive = true` bảo vệ giá trị ở những nơi nào và không bảo vệ những nơi nào?
7. Khi output chưa biết trước apply, Terraform thể hiện trạng thái đó trong plan ra sao?

Bạn hoàn thành bài khi có thể thiết kế input/output cho hai module, kết nối chúng qua root module, dự đoán dependency graph và giải thích được cách dữ liệu được kiểm tra kiểu cũng như công bố qua từng ranh giới.

Trong module Terraform, hãy xem input/output là hợp đồng giữa các thành phần. Module cung cấp công bố dữ liệu tối thiểu cần thiết; module tiêu thụ khai báo kiểu và điều kiện rõ ràng; root module kết nối luồng dữ liệu. Cách tổ chức này giúp module tái sử dụng, dependency dễ hiểu và thay đổi hạ tầng có thể được review bằng `terraform plan` trước khi `apply`.
