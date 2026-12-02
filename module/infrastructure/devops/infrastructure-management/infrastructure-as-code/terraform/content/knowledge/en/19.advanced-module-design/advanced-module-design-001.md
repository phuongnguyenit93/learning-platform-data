# Phân biệt module cơ sở, module tổng hợp và root module theo môi trường

Khi hạ tầng Terraform phát triển, nhóm cần chia cấu hình thành các module có trách nhiệm rõ ràng. Cách chia hợp lý giúp tái sử dụng thành phần hạ tầng, phối hợp nhiều nhóm và triển khai từng môi trường có kiểm soát. Cách chia thiếu ranh giới lại tạo module quá lớn, giao diện khó hiểu, phụ thuộc vòng hoặc khiến người vận hành không biết state thuộc phạm vi nào.

Có thể tổ chức module theo ba vai trò thiết kế:

- **Module cơ sở (base module):** đóng gói một năng lực hạ tầng có phạm vi tương đối hẹp, chẳng hạn network, IAM, database hoặc logging.
- **Module tổng hợp (composition module):** kết hợp nhiều module cơ sở để tạo một nền tảng hoặc năng lực lớn hơn, chẳng hạn application stack gồm network, compute và monitoring.
- **Root module theo môi trường (environment root module):** là điểm triển khai của một môi trường cụ thể, cung cấp cấu hình provider, backend, input và gọi các module cần thiết.

Đây là các mẫu tổ chức kiến trúc, không phải ba loại cú pháp riêng của Terraform. Cả ba đều là Terraform module; khác biệt nằm ở phạm vi trách nhiệm, cách được gọi và vai trò trong quy trình triển khai. Bài học này giải thích cách phân biệt, thiết kế giao diện, quản lý phụ thuộc và tổ chức state khi sử dụng các mẫu đó.

## 1. Module trong Terraform là gì?

Module là tập hợp các tệp Terraform trong cùng một thư mục. Các tệp .tf trong thư mục được Terraform xử lý như một đơn vị cấu hình. Mọi cấu hình Terraform đều thuộc một module:

- **Root module:** module ở thư mục mà người dùng chọn khi chạy các lệnh Terraform.
- **Child module:** module được gọi từ một module khác bằng block module.

Ví dụ cấu trúc:

~~~text
terraform-project/
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── production/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── modules/
    ├── network/
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── compute/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

Nếu chạy Terraform trong thư mục environments/dev, thư mục đó là root module. Khi root gọi ../../modules/network, thư mục modules/network trở thành child module trong lần cấu hình đó.

Tên tệp như main.tf, variables.tf hay outputs.tf là quy ước giúp tổ chức mã. Terraform kết hợp các tệp .tf trong cùng thư mục; việc tách tệp không tạo ra ranh giới module.

### 1.1. Module là ranh giới cấu hình, không phải ranh giới state

Gọi child module không tạo state riêng cho module đó. Root module và các child module được quản lý trong cùng state của root module.

Ví dụ địa chỉ resource:

~~~text
aws_vpc.main
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.web
~~~

Tiền tố module.network và module.application cho biết resource nằm trong module nào. Tuy nhiên, tất cả địa chỉ trên vẫn thuộc state của root module hiện tại.

Nếu muốn tách vòng đời triển khai hoặc quyền truy cập state, cần thiết kế root module/backend/state location riêng. Chỉ tách mã thành child module không tạo ra sự cô lập đó.

## 2. Ba vai trò module trong kiến trúc

Có thể hình dung luồng tổ chức từ thành phần nhỏ tới môi trường triển khai:

~~~mermaid
flowchart TD
    BASE["Module cơ sở<br/>network, IAM, database"] --> COMPOSE["Module tổng hợp<br/>application platform"]
    COMPOSE --> DEV["Root module: dev"]
    COMPOSE --> STAGE["Root module: staging"]
    COMPOSE --> PROD["Root module: production"]
~~~

Sơ đồ mô tả một mẫu tổ chức phổ biến: module cơ sở được tái sử dụng trong module tổng hợp; root module theo môi trường quyết định phiên bản, input và cấu hình triển khai. Không bắt buộc mọi dự án phải có đủ ba tầng. Với hệ thống nhỏ, root module có thể gọi trực tiếp các module cơ sở.

### 2.1. Module cơ sở

Module cơ sở đóng gói một miền trách nhiệm cụ thể. Ví dụ:

- **network:** VPC, subnet, route table và các thành phần mạng.
- **iam:** role, policy và quan hệ quyền.
- **database:** database instance, subnet group và tham số.
- **observability:** log group, metric hoặc alert rule.

Module cơ sở thường có giao diện tương đối nhỏ: input mô tả nhu cầu và output công bố những giá trị module gọi cần dùng. Nó nên tránh phụ thuộc vào tên môi trường cụ thể hoặc giả định về toàn bộ hệ thống.

### 2.2. Module tổng hợp

Module tổng hợp gọi nhiều module cơ sở và kết nối chúng bằng input/output. Nó mô tả một năng lực hoàn chỉnh hơn, ví dụ:

- Application platform gồm network, compute và monitoring.
- Data platform gồm storage, database và quyền truy cập.
- Secure workload gồm IAM, network policy và compute.

Module tổng hợp giúp root module không phải biết mọi chi tiết triển khai nội bộ. Tuy nhiên, nó cần giữ giao diện gọn và chỉ công bố những input/output có ý nghĩa với người gọi.

### 2.3. Root module theo môi trường

Root module là điểm chạy lệnh Terraform và sở hữu state của lần triển khai. Một root module theo môi trường thường xác định:

- Backend và state location.
- Provider configuration, tài khoản và region.
- Input values riêng cho môi trường.
- Module version hoặc source được sử dụng.
- Output phục vụ vận hành hoặc hệ thống tích hợp.
- Quy trình plan, review, approval và apply.

Ví dụ, environments/dev và environments/production có thể gọi cùng module tổng hợp nhưng truyền giá trị khác nhau và sử dụng state/backend riêng.

## 3. Thiết kế module cơ sở

Một module cơ sở tốt nên đóng gói một năng lực có thể mô tả rõ bằng input/output. Nó không nên cố giải quyết mọi vấn đề của toàn bộ hệ thống.

### 3.1. Ví dụ module network

Cấu trúc:

~~~text
modules/
└── network/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    └── versions.tf
~~~

Tệp versions.tf khai báo yêu cầu provider:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Module con khai báo provider mà nó cần, nhưng module tái sử dụng thường không tự định nghĩa credential hoặc provider configuration riêng. Provider configuration được cung cấp từ root module.

Tệp variables.tf:

~~~hcl
variable "name" {
  description = "Tên logic của network"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name không được để trống."
  }
}

variable "vpc_cidr" {
  description = "CIDR block của VPC"
  type        = string
}

variable "private_subnets" {
  description = "Các private subnet cần tạo"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  validation {
    condition     = length(var.private_subnets) > 0
    error_message = "Cần khai báo ít nhất một private subnet."
  }
}
~~~

Tệp main.tf:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = each.key
    Tier = "private"
  }
}
~~~

Tệp outputs.tf:

~~~hcl
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Map subnet key sang subnet ID"
  value = {
    for key, subnet in aws_subnet.private :
    key => subnet.id
  }
}
~~~

Ví dụ tập trung vào cách module đóng gói VPC và subnet, không phải một module mạng production hoàn chỉnh. Trong triển khai thật, cần xác định route table, NAT, IPv6, flow logs và các chính sách mạng theo yêu cầu.

### 3.2. Input nên biểu diễn nhu cầu, không phơi bày mọi chi tiết

Input của module nên phản ánh quyết định mà người gọi cần đưa ra. Ví dụ, vpc_cidr và private_subnets là các giá trị có ý nghĩa ở cấp network.

Tránh tạo quá nhiều biến chỉ để chuyển tiếp từng argument ít khi cần. Một module có hàng chục input không có cấu trúc rõ ràng sẽ khó sử dụng và khó giữ tương thích.

Có thể nhóm dữ liệu liên quan bằng object:

~~~hcl
variable "network_config" {
  description = "Cấu hình mạng"
  type = object({
    vpc_cidr             = string
    private_subnet_cidrs = list(string)
    enable_dns           = optional(bool, true)
  })
}
~~~

Object phù hợp khi các trường tạo thành một đơn vị cấu hình. Tuy nhiên, không nên lồng object quá sâu nếu người dùng module khó xác định nơi đặt giá trị.

### 3.3. Output là hợp đồng giữa module

Module nên công bố những giá trị module gọi cần, thay vì yêu cầu module gọi tham chiếu trực tiếp resource nội bộ.

Ví dụ, root module nên dùng:

~~~hcl
output "network_vpc_id" {
  value = module.network.vpc_id
}

output "private_subnet_ids" {
  value = module.network.private_subnet_ids
}
~~~

Không nên dựa vào địa chỉ nội bộ như module.network.aws_vpc.main.id. Tham chiếu nội bộ phá vỡ ranh giới module và khiến việc refactor resource bên trong trở nên khó khăn.

Output cần có tên ổn định, mô tả rõ và kiểu dữ liệu dự đoán được. Khi đổi tên hoặc xóa output, hãy đánh giá các module gọi vì đó là thay đổi giao diện.

## 4. Thiết kế module tổng hợp

Module tổng hợp kết nối nhiều module cơ sở thành một cấu hình có ý nghĩa ở cấp hệ thống. Nó thường không cần biết cách mỗi module tạo resource, mà chỉ truyền input và nhận output qua giao diện công khai.

### 4.1. Ví dụ application platform

Cấu trúc:

~~~text
modules/
├── network/
├── compute/
├── observability/
└── application-platform/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    └── versions.tf
~~~

Tệp variables.tf của module tổng hợp khai báo giao diện mà root module sử dụng:

~~~hcl
variable "name" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

variable "instance_type" {
  type = string
}
~~~

Module application-platform có thể gọi các module con:

~~~hcl
module "network" {
  source = "../network"

  name            = var.name
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "compute" {
  source = "../compute"

  name          = var.name
  subnet_ids    = values(module.network.private_subnet_ids)
  instance_type = var.instance_type
}

module "observability" {
  source = "../observability"

  name          = var.name
  resource_arns = module.compute.instance_arns
}
~~~

Các output từ module network được truyền vào compute; output compute được truyền vào observability. Terraform suy ra dependency từ các tham chiếu này.

Đồ thị ở mức module:

~~~mermaid
flowchart TD
    NETWORK["module.network"] --> COMPUTE["module.compute"]
    COMPUTE --> OBS["module.observability"]
~~~

Ví dụ giả định module compute có output instance_arns và các module có input tương ứng. Tên và kiểu input/output phải thống nhất trong các module thực tế.

### 4.2. Module tổng hợp nên điều phối, không nhân bản logic

Nếu module tổng hợp tự tạo lại resource mà module cơ sở đã quản lý, nhóm sẽ có hai cách triển khai cho cùng một năng lực. Điều đó làm tăng chi phí bảo trì và khó xác định nơi sửa khi có lỗi.

Module tổng hợp nên tập trung vào:

- Chọn các module cơ sở cần kết hợp.
- Truyền dữ liệu giữa các module.
- Đặt cấu hình mặc định hợp lý ở cấp hệ thống.
- Công bố output ở cấp năng lực.
- Thể hiện dependency giữa các thành phần.

Nếu một hành vi chỉ thuộc về network, hãy để module network chịu trách nhiệm. Module tổng hợp chỉ nên bổ sung logic thực sự liên quan tới sự kết hợp giữa network và các năng lực khác.

### 4.3. Không tạo module tổng hợp chỉ để bọc một module

Một module chỉ gọi đúng một module con và chuyển tiếp toàn bộ input/output có thể không tạo thêm giá trị. Lớp bọc chỉ hữu ích khi nó tạo giao diện ổn định, áp dụng chính sách chung, kết hợp nhiều năng lực hoặc che giấu sự phức tạp có chủ đích.

Trước khi thêm một tầng module, hãy hỏi nó có tạo ra ranh giới trách nhiệm hoặc hợp đồng hữu ích không. Mỗi tầng mới làm tăng đường dẫn địa chỉ resource và chi phí điều tra.

## 5. Root module theo môi trường

Root module là điểm triển khai cụ thể. Với một hệ thống cần nhiều môi trường, có thể tạo thư mục riêng cho từng môi trường:

~~~text
environments/
├── dev/
│   ├── main.tf
│   ├── providers.tf
│   ├── backend.tf
│   ├── variables.tf
│   └── terraform.tfvars
├── staging/
│   ├── main.tf
│   ├── providers.tf
│   ├── backend.tf
│   ├── variables.tf
│   └── terraform.tfvars
└── production/
    ├── main.tf
    ├── providers.tf
    ├── backend.tf
    ├── variables.tf
    └── terraform.tfvars
~~~

Mỗi thư mục là một root module độc lập khi chạy Terraform trong thư mục đó. Các root module có thể gọi cùng module tổng hợp nhưng có state location và input riêng.

### 5.1. Root module dev

Tệp environments/dev/main.tf:

~~~hcl
module "platform" {
  source = "../../modules/application-platform"

  name            = "app-dev"
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
  instance_type   = "t3.small"
}
~~~

Tệp providers.tf:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}
~~~

Tệp variables.tf:

~~~hcl
variable "aws_region" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}
~~~

Tệp terraform.tfvars:

~~~hcl
aws_region = "ap-southeast-1"
vpc_cidr   = "10.70.0.0/16"

private_subnets = {
  app_a = {
    cidr_block        = "10.70.1.0/24"
    availability_zone = "ap-southeast-1a"
  }
  app_b = {
    cidr_block        = "10.70.2.0/24"
    availability_zone = "ap-southeast-1b"
  }
}
~~~

### 5.2. Root module production

Production có thể gọi cùng module nhưng truyền thông số khác:

~~~hcl
module "platform" {
  source = "../../modules/application-platform"

  name            = "app-production"
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
  instance_type   = "m7i.large"
}
~~~

Production nên dùng backend/state location riêng và danh tính cloud được giới hạn theo chính sách. Cấu hình provider và input phải được review theo yêu cầu production, bao gồm availability, backup, encryption, network access và quyền IAM.

### 5.3. Backend/state location riêng

Có thể cấu hình backend cho mỗi root module bằng partial configuration. Ví dụ backend.tf:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Tệp backend.hcl trong môi trường dev:

~~~hcl
bucket       = "company-terraform-state"
key          = "application/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Tùy chọn use_lockfile của S3 backend yêu cầu Terraform 1.10.0 trở lên. Vì vậy, root module trong ví dụ này đặt required_version tương ứng; nếu dùng phiên bản cũ hơn, cần chọn cơ chế locking được phiên bản đó hỗ trợ và cập nhật cấu hình phù hợp.

Trong production, key có thể là:

~~~hcl
bucket       = "company-terraform-state"
key          = "application/production/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Các giá trị backend được truyền qua lệnh terraform init -backend-config=backend.hcl. Backend configuration không thể tham chiếu input variable hoặc local value vì backend được khởi tạo trước khi Terraform đánh giá các biểu thức đó.

Không đưa credential vào tệp backend. Dùng role, workload identity hoặc credential chain phù hợp với môi trường chạy.

### 5.4. Vì sao không chỉ dùng workspace cho mọi môi trường?

Terraform workspace tạo nhiều state cho cùng một cấu hình root module. Đây là lựa chọn phù hợp khi các môi trường có cấu trúc gần như giống nhau và có thể dùng chung quyền, provider configuration cùng quy trình.

Tuy nhiên, workspace không tự tạo ranh giới bảo mật. Nếu dev và production cần backend, quyền cloud, approval hoặc vòng đời khác nhau, root module riêng thường giúp tách trách nhiệm và giảm rủi ro chọn nhầm môi trường.

Có thể dùng workspace bên trong một root module khi phù hợp, nhưng cần ghi rõ quy ước và xác minh workspace trước mọi thao tác. Không dùng tên workspace làm cơ chế duy nhất bảo vệ production.

## 6. Phân chia trách nhiệm giữa ba vai trò

| Tiêu chí | Module cơ sở | Module tổng hợp | Root module theo môi trường |
|---|---|---|---|
| Mục đích | Đóng gói một năng lực hạ tầng | Kết hợp nhiều năng lực | Triển khai một môi trường cụ thể |
| Nội dung chính | Resource, data source, input/output | Module calls, kết nối input/output | Backend, provider, module calls, biến môi trường |
| Người tiêu thụ | Module tổng hợp hoặc root module | Root module | Người vận hành và pipeline |
| State riêng | Không | Không | Có state của lần triển khai root |
| Provider config | Thường nhận từ caller | Thường nhận từ caller và truyền xuống | Khai báo provider configuration |
| Thay đổi thường gặp | Resource/schema, input/output | Thành phần kết hợp và luồng dữ liệu | Input môi trường, backend, version và provider |
| Review chính | Module owner và chuyên gia domain | Platform/architecture owner | Environment owner và operations |

Bảng trên mô tả cách tổ chức thường gặp. Một module cơ sở cũng có thể được gọi trực tiếp từ root module; module tổng hợp không bắt buộc xuất hiện trong mọi dự án.

## 7. Truyền provider qua các tầng module

Reusable module nên khai báo provider source và version requirement, nhưng để root module cung cấp cấu hình provider. Điều này giúp root module kiểm soát region, account, role và credential.

### 7.1. Provider mặc định được kế thừa

Nếu child module dùng cùng provider configuration mặc định, Terraform có thể kế thừa cấu hình từ module gọi. Module con vẫn nên khai báo required_providers để xác định provider source và ràng buộc tương thích.

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Không đặt access key hoặc credential trong reusable module. Cấu hình xác thực thuộc môi trường triển khai và nên được cấp qua root provider configuration hoặc credential chain.

### 7.2. Truyền provider alias

Khi root module cần nhiều provider configuration, ví dụ hai region, có thể khai báo alias:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
~~~

Truyền provider alias vào module:

~~~hcl
module "disaster_recovery" {
  source = "../../modules/replica"

  providers = {
    aws = aws.dr
  }
}
~~~

Child module nhận provider configuration được ánh xạ. Khi module tổng hợp gọi module con và cần truyền provider alias, nó phải chuyển tiếp mapping phù hợp. Đừng giả định alias tự động được kế thừa như provider mặc định.

### 7.3. Không cấu hình provider riêng trong reusable child module

Reusable child module thường không nên có block provider "aws" riêng vì nó làm module khó tái sử dụng và có thể cản trở một số thao tác module như for_each, count hoặc depends_on ở module call.

Hãy để root module quản lý provider configuration và truyền xuống. Child module chỉ khai báo provider requirement và sử dụng resource/data source cần thiết.

## 8. Thiết kế hợp đồng input/output ổn định

Giao diện module là phần người gọi phụ thuộc vào. Một hợp đồng tốt cần có kiểu dữ liệu rõ, tên có ý nghĩa và tài liệu về hành vi.

### 8.1. Quy tắc thiết kế input

- Dùng kiểu cụ thể như string, number, bool, list(object(...)), map(object(...)).
- Đặt description cho biến được người dùng module cấu hình.
- Dùng default khi giá trị mặc định thực sự an toàn và có ý nghĩa.
- Dùng validation để kiểm tra điều kiện có thể xác định từ input.
- Không tạo default cho giá trị mà môi trường phải chủ động quyết định.
- Tránh một biến object quá lớn chứa nhiều nhóm trách nhiệm không liên quan.

Ví dụ:

~~~hcl
variable "instance_type" {
  description = "Loại EC2 instance cho workload"
  type        = string
  default     = "t3.small"
}

variable "enable_monitoring" {
  description = "Bật cấu hình monitoring cho workload"
  type        = bool
  default     = true
}
~~~

### 8.2. Quy tắc thiết kế output

Output nên công bố giá trị ổn định mà module gọi cần:

Trong module có khai báo module compute và nhận output service_endpoint từ module đó, root module có thể công bố giá trị qua output riêng:

~~~hcl
output "service_endpoint" {
  description = "Endpoint của dịch vụ được triển khai"
  value       = module.compute.service_endpoint
}
~~~

Không xuất mọi thuộc tính resource chỉ vì có thể xuất. Mỗi output là một phần giao diện cần duy trì. Output nhạy cảm cần đánh dấu sensitive = true, nhưng state và plan vẫn cần được bảo vệ.

### 8.3. Thay đổi interface có thể là breaking change

Các thay đổi sau có thể phá vỡ module caller:

- Xóa hoặc đổi tên input bắt buộc.
- Đổi kiểu input.
- Xóa hoặc đổi tên output đang được sử dụng.
- Thay đổi ý nghĩa của default.
- Thay đổi cấu trúc object input.
- Thay đổi provider requirement hoặc alias mapping.

Khi thay đổi interface, nên cung cấp migration guide, ghi changelog và phát hành phiên bản mới theo chính sách. Không đổi giao diện module dùng chung mà không đánh giá người tiêu thụ.

## 9. Quản lý source và version của module

Module source có thể là đường dẫn cục bộ, registry hoặc nguồn Git. Cách chọn source ảnh hưởng khả năng tái sử dụng và kiểm soát phiên bản.

### 9.1. Local module source

Dùng đường dẫn tương đối khi module nằm trong cùng repository:

~~~hcl
module "network" {
  source = "../../modules/network"
}
~~~

Local source tiện cho phát triển cùng repository. Thay đổi trong module có hiệu lực trực tiếp khi root module sử dụng source đó; không cần publish phiên bản riêng.

### 9.2. Registry module

Với module từ registry:

~~~hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.80.0.0/16"
}
~~~

Pin version giúp root module dùng phiên bản xác định. Khi nâng cấp, review changelog và thay đổi plan. Cú pháp input phải theo giao diện của đúng module version đang chọn.

### 9.3. Git module source

Có thể dùng source từ Git repository và ref:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/terraform-modules.git//modules/network?ref=v2.3.0"
}
~~~

Trong triển khai thật, thay URL bằng repository được tổ chức cho phép truy cập. Nên dùng tag hoặc commit ref bất biến theo chính sách release, tránh theo dõi nhánh thay đổi liên tục cho production.

### 9.4. Nâng cấp module có kiểm soát

Quy trình nâng cấp:

1. Xác định module caller và version hiện tại.
2. Đọc changelog và breaking changes.
3. Cập nhật source/version trong một thay đổi có review.
4. Chạy init để tải module mới.
5. Chạy validate và tạo plan.
6. Review resource diff, replacement và output.
7. Kiểm tra môi trường thử nghiệm trước production.
8. Cập nhật tài liệu và ghi nhận phiên bản mới.

Terraform không có provider-style lock file chung để khóa mọi module source theo cùng cơ chế provider lock. Vì vậy, pin version hoặc ref bất biến trong module source là quan trọng để kiểm soát đầu vào.

## 10. Dependency và ranh giới module

Module tổng hợp kết nối các module cơ sở bằng output/input. Tham chiếu output tạo dependency graph rõ ràng.

~~~hcl
module "network" {
  source = "../network"

  name            = var.name
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "database" {
  source     = "../database"
  subnet_ids = values(module.network.private_subnet_ids)
}
~~~

Module database phụ thuộc output subnet của network. Terraform biết network phải tạo đủ dữ liệu cần thiết trước khi xử lý các thao tác phụ thuộc.

### 10.1. Ưu tiên dependency qua dữ liệu

Nếu module B cần VPC ID từ module A, truyền output đó vào input. Không dùng depends_on rộng nếu tham chiếu dữ liệu đã thể hiện quan hệ.

~~~hcl
module "application" {
  source = "../application"
  vpc_id = module.network.vpc_id
}
~~~

### 10.2. Dùng depends_on ở cấp module khi cần quan hệ thứ tự không biểu diễn bằng dữ liệu

Module block hỗ trợ depends_on, nhưng nó tạo dependency rộng cho module. Chỉ dùng khi có quan hệ vận hành cần chờ mà không thể thể hiện bằng output/input.

Không dùng depends_on chỉ để ép thứ tự các block giống thứ tự dòng trong tệp. Phụ thuộc dư thừa có thể khiến data source bị trì hoãn và làm plan kém cụ thể.

### 10.3. Tránh dependency cycle

Không thiết kế module A cần output của B trong khi B lại cần output của A. Vòng phụ thuộc khiến Terraform không thể sắp xếp thứ tự thao tác.

Nếu hai năng lực cần trao đổi thông tin hai chiều, xem xét:

- Tách phần dữ liệu dùng chung thành module hoặc resource độc lập.
- Chuyển một giá trị thành input do root module cung cấp.
- Tách triển khai thành các giai đoạn có ranh giới rõ.
- Thiết kế output chỉ theo một chiều dependency có thể xác định.

Đừng thêm depends_on để che một vòng phụ thuộc dữ liệu. Cần giải quyết nguyên nhân ở thiết kế.

## 11. Tách state và vòng đời theo root module

Module cơ sở và module tổng hợp không có state độc lập khi được gọi từ cùng root module. State thuộc root module, do backend và workspace của root module xác định.

### 11.1. Khi nào nên tách root module?

Cân nhắc tách root module khi:

- Các thành phần có vòng đời triển khai độc lập.
- Nhóm sở hữu hoặc quyền apply khác nhau.
- State có quy mô hoặc tần suất thay đổi khác nhau.
- Cần tách blast radius.
- Backend hoặc credential cần phân quyền khác nhau.
- Các môi trường có yêu cầu phê duyệt hoặc lịch triển khai riêng.

Ví dụ có thể tách network foundation và application workload thành hai root module. Khi đó, cần xác định cách truyền thông tin giữa chúng, chẳng hạn qua output có kiểm soát, remote state hoặc hệ thống registry/configuration phù hợp.

### 11.2. Không tách root module chỉ vì muốn nhiều thư mục

Mỗi root module tạo thêm state, backend configuration, pipeline và quy trình vận hành cần duy trì. Nếu các thành phần luôn thay đổi cùng nhau và cùng một nhóm sở hữu, tách quá nhỏ có thể làm triển khai phức tạp.

Chọn ranh giới theo vòng đời, ownership, blast radius và quyền truy cập; không chọn chỉ theo số lượng tệp.

### 11.3. Truyền dữ liệu giữa các root module

Root module độc lập không thể tham chiếu trực tiếp module.network.vpc_id của một root module khác. Có thể dùng một cơ chế trao đổi dữ liệu được thiết kế rõ, chẳng hạn:

- terraform_remote_state để đọc output từ state khác.
- Parameter store hoặc service registry.
- Input được pipeline truyền từ một bước đã xác minh.
- Hệ thống inventory/configuration dùng chung.

Nếu dùng terraform_remote_state, người đọc cần được cấp quyền phù hợp tới state nguồn. State có thể chứa nhiều dữ liệu hơn output được công bố, nên cân nhắc mô hình quyền và bảo mật.

## 12. Kiểm thử và kiểm soát chất lượng module

Module cơ sở và module tổng hợp nên có cách kiểm tra phù hợp với vai trò.

### 12.1. Kiểm tra cấu hình

~~~bash
terraform fmt -recursive
terraform init -backend=false
terraform validate
~~~

fmt chuẩn hóa định dạng HCL. init -backend=false khởi tạo module mà không kết nối backend, hữu ích cho một số bước kiểm tra cấu hình. validate kiểm tra tính hợp lệ của cấu hình và module đã được tải.

Các lệnh này không chứng minh hạ tầng thực tế có thể triển khai thành công. Cần kiểm tra thêm provider, credential, API và plan trong môi trường phù hợp.

### 12.2. Kiểm thử module cơ sở

Kiểm tra module cơ sở tập trung vào:

- Input validation.
- Resource schema và provider compatibility.
- Output contract.
- Các trường hợp input tối thiểu và tùy chọn.
- Naming/tagging và policy.
- Thay đổi resource có thể gây replacement.

Có thể dùng Terraform test với test file phù hợp phiên bản Terraform và provider, hoặc công cụ kiểm thử module của tổ chức.

### 12.3. Kiểm thử module tổng hợp

Module tổng hợp cần kiểm tra luồng dữ liệu giữa các module:

- Output module cơ sở được truyền đúng input module tiếp theo.
- Dependency graph không có cycle.
- Các module con tương thích về provider và version.
- Output cấp tổng hợp phản ánh đúng giá trị cần công bố.
- Input tùy chọn không tạo cấu hình thiếu hoặc xung đột.

### 12.4. Kiểm thử root module theo môi trường

Root module cần kiểm tra bối cảnh triển khai:

- Backend và state location.
- Workspace hoặc root directory tương ứng.
- Provider account, region và role.
- Input theo môi trường.
- Plan có thay đổi ngoài dự kiến không.
- Approval và artifact đúng commit.

Không chạy apply production chỉ để kiểm tra module. Dùng validation, plan, test và môi trường thử nghiệm trước khi thay đổi hạ tầng quan trọng.

## 13. Versioning và chính sách tương thích

Module dùng chung cần có quy tắc versioning để người tiêu thụ biết thay đổi nào tương thích.

Một quy ước thường dùng:

- **Patch:** sửa lỗi hoặc tài liệu mà không thay đổi interface theo cách phá vỡ caller.
- **Minor:** thêm tính năng tương thích ngược, chẳng hạn input tùy chọn mới.
- **Major:** thay đổi có thể yêu cầu caller sửa cấu hình.

Đây là quy ước SemVer thường dùng cho module, không phải yêu cầu cú pháp của Terraform. Nhóm cần công bố rõ chính sách versioning và cách xử lý deprecation.

### 13.1. Deprecation có lộ trình

Khi muốn bỏ một input hoặc output:

1. Đánh dấu hoặc thông báo trường sắp ngừng hỗ trợ.
2. Cung cấp trường thay thế và ví dụ migration.
3. Cho caller thời gian chuyển đổi.
4. Theo dõi những root module còn sử dụng trường cũ.
5. Chỉ xóa trong phiên bản breaking change đã công bố.

Không xóa input/output chỉ vì module owner không còn sử dụng. Các module caller có thể vẫn phụ thuộc vào hợp đồng cũ.

### 13.2. Hạn chế ràng buộc provider quá chặt trong module con

Module con nên khai báo version constraint đủ để mô tả phiên bản tối thiểu và dải tương thích đã kiểm thử. Root module có trách nhiệm chọn phiên bản cụ thể qua lock file.

Nếu module con yêu cầu một phiên bản quá hẹp không cần thiết, các module khác có thể không kết hợp được trong cùng root module. Nếu yêu cầu quá rộng, module có thể gặp phiên bản chưa được kiểm thử. Cần chọn constraint dựa trên compatibility thực tế.

## 14. Các anti-pattern khi thiết kế module

### Module quá lớn

Một module quản lý network, database, IAM, compute và monitoring khiến interface phức tạp và nhiều nhóm cùng sửa một phạm vi. Tách theo năng lực có trách nhiệm riêng khi có lợi ích rõ ràng.

### Module quá nhỏ

Một module chỉ bọc một resource mà không tạo giao diện hoặc tái sử dụng hữu ích làm tăng tầng trừu tượng và đường dẫn địa chỉ. Giữ resource trực tiếp trong module tổng hợp hoặc root module nếu không cần tách.

### Module tổng hợp chứa logic domain trùng lặp

Nếu module tổng hợp tự triển khai lại resource mà module cơ sở đã có, hai nơi có thể lệch hành vi. Đưa logic domain về module chịu trách nhiệm.

### Child module tự quản lý credential

Hardcode credential hoặc cấu hình provider riêng trong reusable module làm giảm khả năng tái sử dụng và tăng rủi ro bảo mật. Để root module cấp provider configuration qua cơ chế xác thực phù hợp.

### Dùng workspace thay thế ranh giới bảo mật

Workspace chỉ tách state theo backend. Nó không tự tách quyền cloud, approval hay quyền truy cập repository. Dùng root module/backend/identity riêng khi cần ranh giới mạnh hơn.

### Module caller truy cập resource nội bộ

Tham chiếu trực tiếp resource address bên trong module con phá vỡ interface. Công bố output cần thiết và để caller sử dụng output đó.

### Một state được chia sẻ giữa nhiều root module độc lập

Nhiều root module cùng ghi một state location có thể gây xung đột và quản lý nhầm tài nguyên. Mỗi root module cần state location được thiết kế riêng.

### Nâng cấp module không kiểm tra người tiêu thụ

Thay đổi module dùng chung có thể ảnh hưởng nhiều môi trường. Kiểm tra caller, plan và migration guide trước khi phát hành phiên bản mới.

## 15. Quy trình thiết kế module theo từng bước

Khi bắt đầu thiết kế một hệ thống Terraform có nhiều tầng module, thực hiện theo trình tự:

1. **Xác định năng lực:** liệt kê các miền như network, IAM, database, compute và observability.
2. **Xác định owner:** ai chịu trách nhiệm cho từng miền và ai review thay đổi.
3. **Thiết kế module cơ sở:** chọn resource, input/output và provider requirement.
4. **Kiểm tra giao diện:** bảo đảm input có kiểu rõ, output đủ dùng và không phơi bày chi tiết nội bộ.
5. **Thiết kế module tổng hợp:** kết hợp các module cơ sở qua output/input.
6. **Xác định root module:** chọn môi trường, backend, provider và state boundary.
7. **Tổ chức version:** pin source và quy định nâng cấp module.
8. **Kiểm tra dependency:** tránh cycle và depends_on không cần thiết.
9. **Kiểm thử:** fmt, validate, test và plan theo môi trường.
10. **Review blast radius:** đánh giá resource replacement, state ownership và quyền apply.
11. **Triển khai thử:** áp dụng trong môi trường thấp hơn theo quy trình.
12. **Cập nhật tài liệu:** README, input/output contract, runbook và changelog.

## 16. Ví dụ tổng thể về cách phân tầng

Một kiến trúc mẫu:

~~~text
terraform/
├── modules/
│   ├── network/
│   ├── compute/
│   ├── database/
│   ├── observability/
│   └── application-platform/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    ├── staging/
    └── production/
~~~

Luồng triển khai:

1. Module cơ sở network, compute, database và observability đóng gói các năng lực riêng.
2. Module tổng hợp application-platform kết nối các năng lực theo cấu trúc ứng dụng.
3. Root module dev, staging và production gọi module tổng hợp với input riêng.
4. Mỗi root module dùng backend/state location phù hợp với vòng đời và quyền truy cập.
5. Pipeline tạo plan, review và apply cho từng root module theo approval tương ứng.

~~~mermaid
flowchart TB
    subgraph BASE["Module cơ sở"]
      N["network"]
      C["compute"]
      DB["database"]
      O["observability"]
    end
    subgraph COMPOSE["Module tổng hợp"]
      AP["application-platform"]
    end
    subgraph ROOT["Root module theo môi trường"]
      DEV["dev state"]
      STG["staging state"]
      PROD["production state"]
    end
    N --> AP
    C --> AP
    DB --> AP
    O --> AP
    AP --> DEV
    AP --> STG
    AP --> PROD
~~~

Sơ đồ thể hiện quan hệ tái sử dụng mã. Mỗi root module có state riêng nếu được cấu hình backend/state location riêng; module cơ sở và module tổng hợp không tự có state độc lập.

## 17. Ghi nhớ

Module cơ sở đóng gói một năng lực hạ tầng có phạm vi rõ và giao diện input/output ổn định. Module tổng hợp kết nối nhiều module cơ sở để tạo một năng lực lớn hơn. Root module là điểm chạy Terraform, cấu hình backend/provider, cung cấp input theo môi trường và sở hữu state của lần triển khai.

Cả ba vai trò đều là Terraform module; khác biệt nằm ở trách nhiệm kiến trúc. Child module không có state riêng khi được gọi từ root module. Nếu cần tách vòng đời, quyền truy cập hoặc blast radius, hãy tạo root module và state location riêng.

Thiết kế tốt bắt đầu từ ranh giới trách nhiệm, giao diện rõ ràng và dependency một chiều. Giữ provider configuration ở root module, truyền dữ liệu qua output/input, pin version module và kiểm tra mọi thay đổi có thể ảnh hưởng caller. Khi phân tầng đúng mức, nhóm có thể tái sử dụng cấu hình mà vẫn giữ quyền kiểm soát từng môi trường và state.
