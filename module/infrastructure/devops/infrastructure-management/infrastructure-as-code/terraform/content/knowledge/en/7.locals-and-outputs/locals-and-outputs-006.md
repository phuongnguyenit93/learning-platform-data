# Truyền output của module này làm input cho module khác

## Mục tiêu

Trong một cấu hình Terraform có nhiều module, module này thường tạo ra tài nguyên hoặc tính toán giá trị mà module khác cần sử dụng. Ví dụ, module mạng tạo VPC và subnet; module ứng dụng cần ID của VPC và danh sách subnet để triển khai máy chủ. Terraform cho phép module gọi đọc output của module được gọi khác rồi truyền giá trị đó vào input variable của module tiếp theo.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Bài này tập trung vào giao diện output/input giữa các module, cách Terraform suy ra phụ thuộc từ tham chiếu và cách kiểm tra dữ liệu được truyền qua ranh giới module.

Sau khi hoàn thành, bạn có thể:

- Giải thích vai trò của output trong module con và input variable trong module gọi.
- Truyền output qua tham chiếu `module.<tên_module>.<tên_output>`.
- Tổ chức các module theo luồng dữ liệu, ví dụ module mạng cung cấp thông tin cho module ứng dụng.
- Hiểu cách tham chiếu output tạo dependency trong đồ thị Terraform.
- Chọn output riêng lẻ hoặc output dạng object phù hợp với giao diện module.
- Truyền giá trị nhạy cảm qua module và bảo vệ state, plan cùng output.
- Kiểm tra kết quả bằng `terraform plan`, `apply` và `terraform output`.

## Output và input kết nối các module như thế nào?

Một module Terraform là một tập hợp tệp `.tf` trong cùng một thư mục. Module đang chạy ở thư mục làm việc hiện tại được gọi là root module. Khi root module khai báo một khối `module`, nó gọi một child module từ source đã chỉ định.

Hai phía của giao diện module có vai trò khác nhau:

| Thành phần | Nơi khai báo | Vai trò |
|---|---|---|
| Input variable | Module nhận dữ liệu | Xác định giá trị module cần được truyền vào và kiểu dữ liệu mong đợi |
| Output value | Module cung cấp dữ liệu | Công bố giá trị mà module gọi có thể sử dụng |
| Module call | Module gọi | Chọn source và gán giá trị cho input của module con |
| Module reference | Biểu thức trong module gọi | Đọc output từ một module call khác |

Giả sử module `network` tạo VPC và subnet. Module `application` cần các ID đó. Luồng dữ liệu có dạng:

~~~mermaid
flowchart LR
    N[Module network] -->|output vpc_id| A[Input vpc_id]
    N2[Module network] -->|output private_subnet_ids| A2[Input private_subnet_ids]
    A --> APP[Module application]
    A2 --> APP
    APP --> O[Root output instance_ids]
~~~

Trong cấu hình root, tham chiếu output của module có dạng:

~~~text
module.<module_call_name>.<output_name>
~~~

Ví dụ, `module.network.vpc_id` đọc output có tên `vpc_id` từ module call tên `network`. Tên module call là tên đứng sau từ khóa `module` trong root configuration; nó không nhất thiết giống tên thư mục chứa module.

## Cấu trúc thư mục ví dụ

Ví dụ thực hành sử dụng AWS provider với hai child module. Root module gọi `network` trước về mặt luồng dữ liệu, sau đó truyền VPC ID và subnet IDs cho `application`:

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

Mỗi thư mục module có giao diện riêng. `modules/network` công bố các thông tin mạng mà module khác cần; `modules/application` khai báo input tương ứng và sử dụng chúng để tạo tài nguyên ứng dụng. Các file trong cùng một thư mục tạo thành một module, vì vậy việc chia nội dung thành `main.tf`, `variables.tf` và `outputs.tf` chỉ là quy ước tổ chức để dễ đọc.

## Khai báo module mạng và output

Trong `modules/network/variables.tf`, khai báo các giá trị đầu vào:

~~~hcl
variable "vpc_cidr" {
  description = "Dải CIDR của VPC."
  type        = string
}

variable "private_subnet_cidrs" {
  description = "Danh sách CIDR cho các private subnet."
  type        = list(string)
}
~~~

Trong `modules/network/main.tf`, tạo VPC và subnet:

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
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "application-vpc"
  }
}

resource "aws_subnet" "private" {
  count             = length(var.private_subnet_cidrs)
  vpc_id            = aws_vpc.this.id
  cidr_block        = var.private_subnet_cidrs[count.index]
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "private-${count.index + 1}"
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}
~~~

Để ví dụ hoạt động trong tài khoản AWS thực tế, cần có provider AWS được cấu hình ở root module, quyền tạo VPC/subnet và đủ availability zone. Phần chọn CIDR, số subnet và vùng triển khai phải phù hợp với kiến trúc mạng của môi trường.

Trong `modules/network/outputs.tf`, công bố các giá trị cần dùng ở module khác:

~~~hcl
output "vpc_id" {
  description = "ID của VPC được module mạng tạo."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "ID của các private subnet."
  value       = aws_subnet.private[*].id
}
~~~

Output `vpc_id` trả về ID của một VPC. Output `private_subnet_ids` sử dụng splat expression để lấy ID từ tất cả instance subnet được tạo bằng `count`. Đây là ví dụ kết hợp giữa resource collection và output module.

Output có thể công bố giá trị trực tiếp từ resource, local value, data source hoặc biểu thức Terraform. Chỉ nên công bố dữ liệu mà module gọi thực sự cần. Giao diện nhỏ và rõ ràng giúp module dễ tái sử dụng, giảm phụ thuộc vào cấu trúc nội bộ.

## Khai báo input trong module ứng dụng

Module ứng dụng cần nhận VPC ID và danh sách subnet ID. Trong `modules/application/variables.tf`:

~~~hcl
variable "vpc_id" {
  description = "ID VPC nơi ứng dụng được triển khai."
  type        = string
}

variable "private_subnet_ids" {
  description = "Các subnet riêng dùng để triển khai instance."
  type        = list(string)
}

variable "ami_id" {
  description = "AMI ID dùng cho EC2 instance."
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance."
  type        = string
  default     = "t3.micro"
}
~~~

Input variable xác định hợp đồng dữ liệu mà module cần. `vpc_id` là một string; `private_subnet_ids` là danh sách string; `ami_id` và `instance_type` cũng là string. Khi module nhận dữ liệu không đúng kiểu hoặc thiếu input bắt buộc, Terraform báo lỗi trong quá trình kiểm tra hoặc lập kế hoạch.

Trong `modules/application/main.tf`, sử dụng các input để tạo security group và EC2 instance:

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
}

resource "aws_instance" "app" {
  count                  = length(var.private_subnet_ids)
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_ids[count.index]
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name = "application-${count.index + 1}"
  }
}
~~~

Đây là cấu hình minh họa cho phần kết nối module, không phải một thiết kế security group hoàn chỉnh cho production. Hãy bổ sung ingress rule đúng nhu cầu, kiểm soát egress, kiểm tra AMI theo region và áp dụng chính sách bảo mật của tổ chức trước khi triển khai thật.

Trong `modules/application/outputs.tf`, công bố ID instance và security group:

~~~hcl
output "instance_ids" {
  description = "ID của các EC2 instance ứng dụng."
  value       = aws_instance.app[*].id
}

output "security_group_id" {
  description = "ID security group của ứng dụng."
  value       = aws_security_group.app.id
}
~~~

## Kết nối hai module tại root module

Root module là nơi ghép các module con thành một cấu hình hoàn chỉnh. Trong `variables.tf` của root module, khai báo các giá trị đầu vào cho môi trường:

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
  description = "AMI ID phù hợp với AWS region đã chọn."
  type        = string
}
~~~

Trong `main.tf` của root module, khai báo provider và hai module call:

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

module "network" {
  source = "./modules/network"

  vpc_cidr             = var.vpc_cidr
  private_subnet_cidrs = var.private_subnet_cidrs
}

module "application" {
  source = "./modules/application"

  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  ami_id             = var.ami_id
  instance_type      = "t3.micro"
}
~~~

Hai dòng `module.network.vpc_id` và `module.network.private_subnet_ids` là phần kết nối quan trọng. Terraform lấy output của module call `network` rồi truyền vào input cùng tên của module call `application`. Không cần sao chép giá trị ID bằng tay hoặc tra cứu state để chuyển dữ liệu giữa các module.

Root module và child module sử dụng cùng provider mặc định nếu provider được kế thừa theo cấu hình. Với cấu hình nhiều region hoặc nhiều tài khoản, bạn có thể cần khai báo provider alias ở root rồi truyền provider configuration tường minh qua thuộc tính `providers` trong module call. Việc truyền output/input không thay thế cấu hình provider; provider vẫn chịu trách nhiệm kết nối tới API đích.

## Terraform tự tạo dependency từ module reference

Khi một input của module `application` tham chiếu `module.network.vpc_id`, Terraform biết module `application` cần kết quả từ module `network`. Tham chiếu này tạo implicit dependency trong đồ thị phụ thuộc.

~~~mermaid
flowchart TD
    V[Input root: CIDR, AMI, region] --> N[Module network]
    N -->|vpc_id, private_subnet_ids| A[Module application]
    A --> O[Root outputs]
~~~

Terraform sẽ lập kế hoạch và thực hiện các thao tác cần thiết theo quan hệ phụ thuộc. Một số giá trị như VPC ID hoặc subnet ID chỉ biết sau khi resource được tạo, vì vậy trong plan, giá trị truyền sang module ứng dụng có thể hiển thị là `(known after apply)`. Điều này bình thường: Terraform vẫn biết module ứng dụng phụ thuộc vào kết quả của module mạng, dù giá trị cụ thể chưa được xác định tại thời điểm plan.

Không cần thêm `depends_on` chỉ để lặp lại một phụ thuộc đã được thể hiện qua tham chiếu output. Chỉ dùng `depends_on` ở cấp module khi có một phụ thuộc thực sự nhưng không thể biểu diễn bằng tham chiếu dữ liệu, ví dụ module sau cần một thao tác của module trước hoàn tất dù không tiêu thụ output trực tiếp. Phụ thuộc tường minh quá rộng có thể làm kế hoạch kém song song và nhiều giá trị bị unknown hơn cần thiết.

## Công bố output từ root module

Output của child module không tự động trở thành output của root module. Nếu muốn người dùng root module xem hoặc tiêu thụ một giá trị, hãy khai báo output tương ứng trong `outputs.tf` của root:

~~~hcl
output "vpc_id" {
  description = "VPC ID của môi trường triển khai."
  value       = module.network.vpc_id
}

output "application_instance_ids" {
  description = "Danh sách ID của các instance ứng dụng."
  value       = module.application.instance_ids
}

output "application_security_group_id" {
  description = "Security group ID của ứng dụng."
  value       = module.application.security_group_id
}
~~~

Sau khi apply, có thể đọc các root output bằng:

~~~shell
terraform output
terraform output vpc_id
terraform output -json
~~~

Lệnh `terraform output` đọc output của root module từ state. Nó không liệt kê trực tiếp output của mọi child module. Nếu cần một output của child module ở bên ngoài root, hãy re-export giá trị đó qua một output của root module như ví dụ trên.

Với output chứa cấu trúc dữ liệu, bạn có thể công bố object thay vì nhiều output rời rạc:

~~~hcl
output "network_info" {
  description = "Thông tin mạng cần cho module hoặc hệ thống gọi."
  value = {
    vpc_id             = module.network.vpc_id
    private_subnet_ids = module.network.private_subnet_ids
  }
}
~~~

Root module công bố object này dưới tên `network_info`; người dùng root module có thể đọc nó bằng `terraform output network_info`, còn một module cha có thể tham chiếu `module.<root_call_name>.network_info` nếu root module này được gọi như child module. Bên trong root hiện tại, module ứng dụng vẫn đọc các output riêng như `module.network.vpc_id` và `module.network.private_subnet_ids`. Chọn một output object khi các giá trị có liên quan chặt chẽ và nên được quản lý như một hợp đồng; chọn output riêng khi người gọi thường chỉ cần một vài giá trị độc lập.

## Giữ giao diện module ổn định

Output và input là giao diện công khai giữa các module. Khi đổi tên output, xóa thuộc tính hoặc thay đổi kiểu dữ liệu, các module gọi có thể không còn tương thích. Hãy xem xét giao diện như API:

- Đặt tên output theo ý nghĩa, chẳng hạn `vpc_id`, `private_subnet_ids`, `instance_ids`.
- Viết `description` để người gọi hiểu giá trị và phạm vi của nó.
- Khai báo type constraint cho input để xác định kiểu dữ liệu mong đợi.
- Chỉ công bố dữ liệu cần thiết, tránh để module gọi phụ thuộc vào resource nội bộ.
- Khi thay đổi output hoặc input, cập nhật mọi module gọi và kiểm tra plan trước khi apply.
- Dùng version constraint cho module từ registry hoặc Git source; với local source, review thay đổi cùng repository.

Đừng truyền toàn bộ object nội bộ của một resource chỉ để module khác lấy một trường nhỏ nếu một output chuyên biệt có thể đáp ứng nhu cầu. Giao diện càng bám vào chi tiết triển khai, việc refactor module càng dễ ảnh hưởng dây chuyền.

## Truyền giá trị nhạy cảm qua module

Nếu module xuất ra dữ liệu nhạy cảm, hãy đánh dấu output là `sensitive = true`:

~~~hcl
output "database_password" {
  description = "Mật khẩu database được tạo bởi module database."
  value       = random_password.database.result
  sensitive   = true
}
~~~

Module nhận giá trị đó cần khai báo input variable tương ứng là sensitive:

~~~hcl
variable "database_password" {
  description = "Mật khẩu dùng để cấu hình ứng dụng kết nối database."
  type        = string
  sensitive   = true
}
~~~

Khi root module truyền `module.database.database_password` vào input của module ứng dụng, tính nhạy cảm được duy trì trong quá trình đánh giá. Terraform sẽ yêu cầu biến nhận được khai báo phù hợp để tránh vô tình truyền giá trị nhạy cảm vào giao diện không đánh dấu sensitive.

`sensitive = true` chủ yếu kiểm soát cách Terraform hiển thị giá trị ở output và thông báo CLI được hỗ trợ. Nó không tự mã hóa hoặc xóa secret khỏi state và plan file. Hãy bảo vệ backend, state, plan artifact, log CI/CD và quyền truy cập của người vận hành. Nếu có thể, hãy dùng cơ chế xác thực workload hoặc secret manager để workload lấy secret khi chạy thay vì truyền secret qua nhiều module.

## Kiểm tra module wiring trước khi apply

Sau khi tạo các thư mục và file cấu hình, chạy các bước kiểm tra từ root module:

~~~shell
terraform init
terraform fmt -recursive
terraform validate
terraform plan
~~~

`terraform init` tải provider và chuẩn bị module nguồn cục bộ. `terraform fmt -recursive` định dạng các file Terraform trong thư mục hiện tại và các thư mục con. `terraform validate` kiểm tra cấu trúc cấu hình. `terraform plan` giúp xác nhận các giá trị được truyền và hành động dự kiến.

Khi review plan, hãy kiểm tra:

- Module call có đúng `source` không.
- Input variable có nhận đúng output từ module cung cấp không.
- Các giá trị `(known after apply)` có xuất hiện ở vị trí hợp lý do dependency không.
- Số lượng subnet và instance có đúng với input mong đợi không.
- Có resource nào bị thay thế hoặc xóa ngoài dự kiến không.
- Provider, region, workspace và backend có trỏ đúng môi trường không.

Khi kế hoạch đã được review và được phép triển khai, chạy `terraform apply`. Sau khi apply thành công, dùng `terraform output` để xác minh các root output. Trong môi trường thật, việc áp dụng thay đổi cần tuân thủ quy trình phê duyệt, kiểm soát quyền và kế hoạch rollback của tổ chức.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Unsupported attribute` khi tham chiếu module output | Tên output viết sai hoặc module chưa khai báo output đó | Kiểm tra `outputs.tf` của module được gọi và chính tả trong `module.<name>.<output>` |
| `Reference to undeclared module` | Dùng sai tên module call hoặc module chưa được khai báo trong root | Đối chiếu tên block `module` và tham chiếu trong biểu thức |
| Thiếu input variable trong child module | Root module chưa gán giá trị cho input bắt buộc | Khai báo input tương ứng trong child module và truyền giá trị tại module call |
| Sai kiểu dữ liệu khi truyền output | Kiểu output không tương thích với type constraint của input | Kiểm tra `type` ở input, hình dạng output và chuyển đổi kiểu có chủ đích nếu phù hợp |
| Giá trị hiển thị `(known after apply)` | Output phụ thuộc resource chưa được tạo hoặc chưa có giá trị tại plan time | Kiểm tra dependency; đây có thể là trạng thái bình thường, không phải lỗi |
| Module sau không đợi module trước | Thiếu tham chiếu dữ liệu tạo implicit dependency và không có dependency tường minh | Thể hiện phụ thuộc bằng input/output; chỉ dùng `depends_on` khi không thể biểu diễn bằng dữ liệu |
| `terraform output` không hiển thị output của child module | Chưa re-export output ở root module | Khai báo output ở root với `value = module.child.output_name` |
| Giá trị nhạy cảm bị từ chối khi truyền vào module | Input variable của module nhận chưa đánh dấu sensitive | Khai báo `sensitive = true` ở input phù hợp và kiểm tra cách dữ liệu được xử lý |

Khi có lỗi, hãy lần theo luồng từ nơi tạo dữ liệu, output của module cung cấp, module call ở root, rồi đến input variable của module nhận. Kiểm tra từng tên và kiểu dữ liệu ở ranh giới module sẽ giúp khoanh vùng nhanh hơn việc đọc toàn bộ resource graph.

## Bài tự kiểm tra

1. Cú pháp nào dùng để đọc output từ module call tên `network`?
2. Vì sao module ứng dụng nên nhận `vpc_id` và `private_subnet_ids` qua input variables thay vì tự tra cứu hoặc hard-code ID?
3. Tham chiếu `module.network.vpc_id` trong module call khác tạo ra quan hệ nào trong dependency graph?
4. Vì sao output của child module không tự động xuất hiện khi chạy `terraform output` ở root?
5. Khi nào nên nhóm nhiều giá trị liên quan trong một output object?
6. `sensitive = true` bảo vệ giá trị ở những nơi nào và không bảo vệ những nơi nào?

Bạn hoàn thành bài khi có thể tạo một output ở module cung cấp, khai báo input tương ứng ở module nhận, kết nối chúng tại root module và giải thích được dependency được tạo ra từ tham chiếu. Bạn cũng cần biết cách re-export output ở root, kiểm tra hình dạng dữ liệu và xử lý giá trị nhạy cảm.

Trong module Terraform, các module thường được ghép theo luồng dữ liệu: network cung cấp thông tin mạng, security cung cấp policy hoặc ID, database cung cấp endpoint, và application nhận những giá trị cần thiết để triển khai workload. Khi thiết kế giao diện output/input rõ ràng, bạn có thể tái sử dụng từng module, review dependency graph và kiểm soát thay đổi bằng `plan` trước khi `apply`.
