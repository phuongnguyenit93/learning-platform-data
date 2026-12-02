# Tách đầu vào, đầu ra và thành phần dùng lại từ cấu hình ban đầu

Khi bắt đầu quản lý hạ tầng bằng Infrastructure as Code (IaC), nhóm thường viết các resource trong một cấu hình duy nhất để triển khai nhanh và hiểu quan hệ giữa chúng. Cách tổ chức này phù hợp với một thử nghiệm nhỏ, nhưng khi hệ thống phát triển, mã có thể chứa nhiều giá trị hard-code, lặp lại giữa các môi trường và khó xác định thành phần nào có thể dùng lại. Một thay đổi nhỏ ở mạng, ứng dụng hoặc bảo mật cũng có thể khiến người đọc phải xem toàn bộ cấu hình để hiểu tác động.

Refactor cấu hình ban đầu thành các đầu vào, đầu ra và thành phần dùng lại giúp tách rõ điều gì được truyền từ bên ngoài, điều gì được tính bên trong và những thông tin nào cần chia sẻ giữa các thành phần. Với Terraform, variables tạo giao diện đầu vào, outputs công bố kết quả, locals đặt tên cho giá trị dẫn xuất và modules đóng gói nhóm tài nguyên có trách nhiệm rõ ràng.

Mục tiêu không phải chia mọi resource thành một module riêng. Một cấu trúc tốt tạo ranh giới vừa đủ để tái sử dụng, kiểm thử và thay đổi độc lập, đồng thời giữ dependency và state dễ hiểu. Trong module DEVOPS_IAC_FUNDAMENTALS, đây là bước nền tảng để biến cấu hình triển khai ban đầu thành mã IaC có thể mở rộng, review và vận hành nhất quán.

## 1. Nhận biết cấu hình ban đầu đang khó bảo trì

Một cấu hình ban đầu thường đặt mạng, subnet, security group, máy chủ, database và các giá trị môi trường trong cùng một nhóm file. Các giá trị như tên dự án, CIDR, loại máy, số lượng replica hoặc region có thể được ghi trực tiếp trong resource.

Ví dụ đơn giản:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name        = "payments-prod"
    Environment = "prod"
  }
}

resource "aws_subnet" "private" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.10.0/24"
  availability_zone = "ap-southeast-1a"
}

resource "aws_instance" "api" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
  subnet_id     = aws_subnet.private.id

  tags = {
    Name = "payments-api-prod"
  }
}
~~~

Đoạn mã thể hiện dependency trực tiếp, nhưng nhiều giá trị đang gắn với một môi trường cụ thể. Nếu cần triển khai staging hoặc một ứng dụng khác, nhóm có thể sao chép toàn bộ block rồi sửa tên và giá trị. Cách sao chép này dễ tạo khác biệt ngoài ý muốn giữa các bản cấu hình.

### 1.1. Dấu hiệu nên refactor

- Cùng một CIDR, tag hoặc quy tắc đặt tên xuất hiện ở nhiều resource.
- Mỗi môi trường có một bản sao gần giống nhau của cùng cấu hình.
- Thay đổi một giá trị phải sửa ở nhiều vị trí.
- Resource phụ thuộc nhau nhưng quan hệ chỉ được thể hiện bằng các chuỗi ID hard-code.
- Một nhóm resource có thể dùng lại nhưng đang gắn chặt với ứng dụng cụ thể.
- Người review khó biết đầu vào nào làm thay đổi tài nguyên nào.
- Cấu hình chứa quá nhiều điều kiện theo môi trường hoặc tên biến không nhất quán.
- Việc kiểm thử một thành phần yêu cầu triển khai toàn bộ hệ thống.

Không phải mọi cấu hình nhỏ đều cần module hóa. Nếu chỉ có vài resource và một môi trường, thêm nhiều lớp module có thể làm mã khó đọc hơn. Nên refactor khi có ranh giới trách nhiệm hoặc nhu cầu dùng lại thực tế.

## 2. Bốn thành phần cần phân biệt

Trong Terraform, variables, outputs, locals và modules giải quyết các vấn đề khác nhau.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Input variables | Nhận giá trị từ caller hoặc môi trường triển khai | project_name, cidr_block, instance_type |
| Outputs | Công bố kết quả để root module hoặc caller khác sử dụng | vpc_id, subnet_ids, service_endpoint |
| Locals | Đặt tên cho giá trị được tính từ input hoặc biểu thức nội bộ | common_tags, resource_name |
| Modules | Đóng gói resource, biến, output và logic liên quan thành thành phần dùng lại | network module, application module |

Có thể hình dung:

~~~mermaid
flowchart LR
    A["Input variables"] --> B["Module"]
    B --> C["Resources và locals"]
    C --> D["Output values"]
    D --> E["Root module hoặc module khác"]
    F["Environment tfvars"] --> A
~~~

Input và output tạo giao diện giữa các phạm vi. Locals hỗ trợ tổ chức logic bên trong. Module gom các phần có cùng trách nhiệm và công bố giao diện cần thiết.

## 3. Tách giá trị hard-code thành input variables

Input variable cho phép cùng một cấu hình nhận giá trị khác nhau theo môi trường hoặc lần triển khai. Thay vì ghi trực tiếp tên, CIDR hay loại máy trong resource, khai báo biến có tên rõ ràng và truyền giá trị từ root module hoặc file biến.

### 3.1. Khai báo biến có kiểu dữ liệu

Ví dụ:

~~~hcl
variable "project_name" {
  description = "Tên dự án dùng để đặt tên tài nguyên"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "vpc_cidr" {
  description = "Dải CIDR của virtual network"
  type        = string
}

variable "instance_type" {
  description = "Loại máy chủ ứng dụng"
  type        = string
  default     = "t3.small"
}
~~~

Khai báo type giúp Terraform kiểm tra kiểu đầu vào. Description giúp người dùng module hiểu ý nghĩa biến. Default chỉ nên dùng khi có giá trị mặc định hợp lý và an toàn; các giá trị bắt buộc theo môi trường như CIDR hoặc account không nên được mặc định một cách tùy tiện.

### 3.2. Dùng validation để giới hạn miền giá trị

Biến có kiểu đúng vẫn có thể mang giá trị không phù hợp. Validation giúp phát hiện input không hợp lệ trước khi tạo tài nguyên.

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "instance_count" {
  description = "Số lượng instance ứng dụng"
  type        = number
  default     = 1

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 10."
  }
}
~~~

Validation nên thể hiện quy tắc nghiệp vụ hoặc giới hạn đã thống nhất. Không nên thêm ràng buộc tùy tiện khiến module không thể dùng ở môi trường hợp lệ khác.

### 3.3. Dùng object để gom các đầu vào có quan hệ

Khi module nhận nhiều giá trị cùng mô tả một thành phần, có thể dùng object để tạo một giao diện có cấu trúc.

~~~hcl
variable "network_config" {
  description = "Cấu hình mạng cho ứng dụng"
  type = object({
    cidr_block = string
    private_subnets = map(object({
      cidr = string
      zone = string
    }))
  })
}
~~~

Kiểu object giúp caller nhìn thấy cấu trúc dữ liệu cần truyền và giúp module kiểm tra thuộc tính. Dùng object khi các giá trị có quan hệ; tránh tạo một object quá lớn chứa mọi cấu hình của toàn hệ thống vì giao diện sẽ khó hiểu và khó thay đổi.

### 3.4. Chọn default có chủ đích

Default phù hợp cho giá trị ít rủi ro và có ý nghĩa chung, chẳng hạn một tùy chọn log hoặc một kích thước mặc định cho môi trường thử nghiệm. Với các giá trị nhạy cảm hoặc phụ thuộc môi trường, nên yêu cầu caller cung cấp.

Một module reusable không nên tự giả định:

- Account hoặc subscription đích.
- Region production.
- CIDR có thể gây xung đột.
- Tên resource toàn cục.
- Quyền IAM rộng.
- Mật khẩu hoặc token mặc định.

## 4. Tổ chức đầu vào theo môi trường

Root module có thể dùng cùng một tập variables nhưng nhận giá trị khác nhau từ file biến riêng cho từng môi trường.

Ví dụ cấu trúc:

~~~text
infrastructure/
  modules/
    network/
    application/
  environments/
    dev/
      main.tf
      variables.tf
      dev.tfvars
    staging/
      main.tf
      variables.tf
      staging.tfvars
    prod/
      main.tf
      variables.tf
      prod.tfvars
~~~

Ví dụ file dev.tfvars:

~~~hcl
project_name   = "payments"
environment    = "dev"
vpc_cidr       = "10.30.0.0/16"
instance_type  = "t3.small"
instance_count = 1
~~~

File prod.tfvars có thể truyền CIDR và quy mô phù hợp production. Mã module dùng chung không cần biết giá trị đến từ file nào; root module nhận biến rồi truyền xuống module con.

Chạy plan với file biến tương ứng:

~~~bash
terraform plan -var-file="dev.tfvars"
~~~

Không commit secret dạng rõ vào tfvars. File biến có thể được lưu trong repository nếu chỉ chứa cấu hình không nhạy cảm và được review. Secret nên được lấy từ secret manager hoặc cơ chế cấp credential của CI, đồng thời bảo vệ state và log vì giá trị nhạy cảm có thể xuất hiện trong state.

### 4.1. Tách mã dùng chung khỏi dữ liệu môi trường

Mã dùng chung mô tả cách tạo tài nguyên và quan hệ giữa chúng. File biến mô tả các giá trị khác nhau giữa môi trường. Nếu phải sao chép toàn bộ resource block cho mỗi môi trường, ranh giới giữa logic và dữ liệu cấu hình chưa rõ.

Có thể dùng một root module riêng cho mỗi môi trường hoặc một root module nhận file biến khác nhau. Quyết định cần tính đến state, quyền triển khai, vòng đời và yêu cầu tách biệt giữa môi trường.

### 4.2. Tách state theo môi trường

Dùng chung module không có nghĩa dùng chung state. Mỗi môi trường cần state và quyền truy cập phù hợp. Có thể dùng backend key riêng hoặc cách tổ chức backend/workspace theo chính sách của tổ chức.

Không dựa vào việc đổi tfvars để biến state dev thành state prod. State cần ánh xạ tới đúng tập tài nguyên và phạm vi môi trường.

## 5. Dùng locals cho giá trị dẫn xuất

Locals đặt tên cho biểu thức hoặc giá trị được tính từ input, data source hoặc giá trị khác trong module. Local không phải đầu vào công khai và không tạo resource riêng.

Ví dụ:

~~~hcl
locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

Resource có thể dùng lại:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
  tags       = merge(local.common_tags, {
    Name = format("%s-network", local.name_prefix)
  })
}
~~~

### 5.1. Khi nào dùng variable và khi nào dùng local?

| Câu hỏi | Dùng variable khi | Dùng local khi |
| --- | --- | --- |
| Giá trị đến từ đâu? | Caller, tfvars, môi trường hoặc pipeline cung cấp | Module tự tính từ giá trị khác |
| Có phải giao diện công khai? | Có | Không |
| Người gọi có cần thay đổi trực tiếp? | Có | Thường không |
| Ví dụ | CIDR, instance type, environment | Tên chuẩn hóa, tag chung, biểu thức kết hợp |

Không tạo variable chỉ để truyền một biểu thức nội bộ mà caller không cần điều khiển. Ngược lại, không đặt một giá trị quan trọng theo môi trường thành local nếu người gọi cần lựa chọn nó.

### 5.2. Tránh local phụ thuộc giá trị thay đổi liên tục

Local chỉ đặt tên cho biểu thức; nó không làm cho giá trị trở nên ổn định. Nếu local gọi timestamp hoặc tạo giá trị ngẫu nhiên ở mỗi lần đánh giá, resource sử dụng local đó vẫn có thể tạo diff lặp lại.

Giá trị cần ổn định nên được truyền vào từ nguồn có vòng đời rõ ràng hoặc được lưu bằng cơ chế phù hợp. Kiểm thử plan lần chạy tiếp theo để xác nhận cấu hình hội tụ.

## 6. Thiết kế output có ý nghĩa

Output công bố kết quả mà module muốn caller sử dụng. Ví dụ, network module có thể xuất VPC ID, subnet IDs và route table IDs; application module có thể xuất endpoint hoặc tên service.

Ví dụ:

~~~hcl
output "vpc_id" {
  description = "ID của VPC do module tạo hoặc quản lý"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách ID của các private subnet"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
~~~

Caller truy cập output qua module address:

~~~hcl
module "network" {
  source = "../../modules/network"
}

module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids
}
~~~

Việc truyền output của module network vào input của module application tạo dependency rõ ràng. Terraform có thể xây dựng dependency graph từ tham chiếu đó.

### 6.1. Output là hợp đồng của module

Output nên:

- Có tên thể hiện ý nghĩa và đơn vị.
- Có description giải thích giá trị.
- Chỉ công bố thông tin caller thực sự cần.
- Giữ kiểu dữ liệu ổn định.
- Không phụ thuộc vào chi tiết nội bộ không cần thiết.
- Không xuất secret nếu không có lý do và biện pháp bảo vệ.

Nếu module đổi cách triển khai bên trong nhưng vẫn giữ output contract, caller có thể không cần thay đổi. Đây là một lợi ích quan trọng của việc đóng gói thành phần.

### 6.2. Output nhạy cảm

Terraform hỗ trợ đánh dấu output là sensitive:

~~~hcl
output "service_password" {
  value     = random_password.service.result
  sensitive = true
}
~~~

Sensitive giúp Terraform che giá trị trong một số đầu ra hiển thị, nhưng không phải cơ chế mã hóa hoặc loại bỏ dữ liệu khỏi state. Người có quyền đọc state có thể vẫn truy cập giá trị. Chỉ công bố secret khi caller thực sự cần và bảo vệ backend, artifact, log cùng quyền truy cập tương ứng.

### 6.3. Không xuất toàn bộ resource object nếu không cần

Xuất cả object có thể làm caller phụ thuộc vào nhiều thuộc tính nội bộ. Khi provider schema hoặc resource implementation thay đổi, caller có thể bị ảnh hưởng dù chỉ cần một ID.

Ưu tiên output nhỏ và ổn định như subnet IDs, endpoint hoặc ARN. Chỉ xuất cấu trúc phức tạp khi caller thực sự cần và schema đó được xem là một phần giao diện được duy trì.

## 7. Đóng gói thành phần dùng lại bằng module

Trong Terraform, mỗi thư mục cấu hình là một module. Thư mục chạy lệnh Terraform thường là root module; module được gọi từ root là child module.

Một module reusable thường gom các resource cùng một trách nhiệm và cung cấp input/output rõ ràng.

Ví dụ, network module có thể quản lý:

- Virtual network.
- Subnet.
- Route table.
- Association và một số thành phần mạng liên quan.

Application module có thể quản lý:

- Security group riêng cho ứng dụng.
- Instance hoặc compute workload.
- Load balancer hoặc target group riêng.
- Các tag và cấu hình ứng dụng liên quan.

Không nên gộp tài nguyên không có cùng trách nhiệm chỉ vì chúng được tạo trong cùng một lần apply.

### 7.1. Cấu trúc thư mục của module

~~~text
modules/
  network/
    main.tf
    variables.tf
    outputs.tf
    versions.tf
  application/
    main.tf
    variables.tf
    outputs.tf
    versions.tf
~~~

Tên file không quyết định cách Terraform hoạt động; Terraform đọc các file .tf trong cùng thư mục như một module. Việc tách main, variables, outputs và versions giúp người đọc tìm được phần khai báo tương ứng.

### 7.2. Giao diện của child module

Child module nhận input từ caller:

~~~hcl
variable "name" {
  description = "Tên mạng"
  type        = string
}

variable "cidr_block" {
  description = "Dải địa chỉ của mạng"
  type        = string
}
~~~

Resource bên trong sử dụng biến:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}
~~~

Output công bố ID:

~~~hcl
output "vpc_id" {
  description = "ID của mạng"
  value       = aws_vpc.main.id
}
~~~

Root module gọi child module:

~~~hcl
module "network" {
  source     = "../../modules/network"
  name       = format("%s-%s", var.project_name, var.environment)
  cidr_block = var.vpc_cidr
}
~~~

Root module chỉ cần biết giao diện của network module. Nó không cần truy cập trực tiếp vào resource aws_vpc.main bên trong child module.

### 7.3. Module nên đóng gói một trách nhiệm rõ

Ranh giới module có thể dựa trên:

- Vòng đời tài nguyên tương đối gắn kết.
- Một chức năng hạ tầng có thể giải thích độc lập.
- Một nhóm tài nguyên thường được tạo và thay đổi cùng nhau.
- Một giao diện input/output đủ nhỏ để caller hiểu.
- Quyền sở hữu và trách nhiệm vận hành rõ ràng.

Không cần tạo module cho mọi resource đơn lẻ. Module quá nhỏ làm tăng số lượng file, biến và output; module quá lớn lại tái tạo vấn đề monolith. Hãy chọn ranh giới dựa trên cách nhóm triển khai và vận hành hệ thống.

## 8. Kết nối các module bằng input và output

Các module nên trao đổi dữ liệu qua output/input thay vì hard-code ID hoặc tự tìm tài nguyên mà module khác đã quản lý.

Ví dụ root module:

~~~hcl
module "network" {
  source = "../../modules/network"

  name       = format("%s-%s", var.project_name, var.environment)
  cidr_block = var.vpc_cidr
}

module "application" {
  source = "../../modules/application"

  name          = format("%s-%s-api", var.project_name, var.environment)
  subnet_ids    = module.network.private_subnet_ids
  vpc_id        = module.network.vpc_id
}
~~~

Tham chiếu module.network.private_subnet_ids tạo dependency ngầm định. Terraform biết module application cần kết quả từ network module trước khi hoàn tất thao tác phụ thuộc.

### 8.1. Ưu tiên dependency thể hiện qua dữ liệu

Nếu module B cần subnet ID do module A tạo, truyền output đó vào input của B. Đây là quan hệ có ý nghĩa và giúp dependency graph phản ánh dữ liệu thực tế.

Chỉ dùng depends_on khi có dependency thực sự nhưng không thể biểu diễn bằng tham chiếu dữ liệu, chẳng hạn một quan hệ hành vi hoặc side effect không có output tương ứng. Không dùng depends_on rộng khắp để thay thế thiết kế input/output.

### 8.2. Không hard-code ID giữa các module

Không nên ghi trực tiếp subnet ID hoặc security group ID vào module application nếu giá trị đó được tạo bởi network module. Hard-code làm module khó dùng lại giữa môi trường và có thể trỏ tới sai account hoặc region.

Hãy truyền ID qua output/input hoặc dùng data source khi tài nguyên thuộc sở hữu của hệ thống khác và chỉ cần tham chiếu.

### 8.3. Phân biệt resource output và data source

Nếu module hiện tại sở hữu vòng đời tài nguyên, output từ resource là giao diện phù hợp. Nếu tài nguyên do một nhóm hoặc state khác sở hữu, data source hoặc output được chia sẻ qua một giao diện được kiểm soát có thể phù hợp hơn.

Không đưa một tài nguyên dùng chung vào nhiều state chỉ để lấy ID. Điều đó có thể tạo xung đột quyền quản lý.

## 9. Truyền provider vào module đúng cách

Provider configuration thường được đặt ở root module, nơi xác định credential, region và alias. Child module khai báo provider mà nó yêu cầu và có thể nhận provider configuration từ caller.

Ví dụ child module khai báo yêu cầu provider:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}
~~~

Root module cấu hình provider:

~~~hcl
provider "aws" {
  region = var.region
}
~~~

Với provider mặc định, child module thường có thể kế thừa cấu hình từ root. Nếu cần provider alias, root có thể truyền rõ:

~~~hcl
provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

module "secondary_network" {
  source = "../../modules/network"

  providers = {
    aws = aws.secondary
  }
}
~~~

Không đặt credential tĩnh trong module reusable. Provider configuration và danh tính nên được quản lý ở lớp triển khai, dùng workload identity hoặc cơ chế xác thực an toàn của môi trường.

Child module nên khai báo provider source mà nó yêu cầu. Root module quản lý version constraint tổng thể phù hợp với quy trình dependency của tổ chức và commit lock file.

## 10. Tổ chức module để tái sử dụng giữa các môi trường

Một module có thể được gọi nhiều lần với input khác nhau:

~~~hcl
module "network_dev" {
  source = "../../modules/network"

  name       = "payments-dev"
  cidr_block = "10.30.0.0/16"
}

module "network_staging" {
  source = "../../modules/network"

  name       = "payments-staging"
  cidr_block = "10.40.0.0/16"
}
~~~

Trong thực tế, nên cân nhắc tách root module và state cho từng môi trường để quyền, vòng đời và blast radius được kiểm soát. Ví dụ trên chỉ minh họa cách một module nhận nhiều bộ input.

### 10.1. Module local và module được chia sẻ

Module local dùng source path tương đối, phù hợp khi module nằm trong cùng repository và được thay đổi cùng root module.

~~~hcl
module "network" {
  source = "../../modules/network"
}
~~~

Module được chia sẻ có thể lấy từ Terraform Registry hoặc Git. Với môi trường quan trọng, nên pin version hoặc ref bất biến thay vì lấy nhánh thay đổi liên tục.

Ví dụ module Git:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/iac-modules.git//network?ref=v1.4.0"
}
~~~

Nguồn module cần được review, có version rõ và được kiểm tra trước khi dùng trong production. Provider lock file không thay thế việc pin và quản lý version module.

### 10.2. Tránh module phụ thuộc vào cấu trúc repository của caller

Module reusable không nên giả định file biến, thư mục hoặc tên resource của caller. Giao diện của nó nên được giới hạn ở variables, outputs và provider mapping.

Nếu module cần một file template, hãy đóng gói file đó cùng module hoặc truyền dữ liệu cần thiết qua input. Tránh tham chiếu đường dẫn tùy ý bên ngoài khiến module chỉ chạy trong một cấu trúc repository cụ thể.

## 11. Chuyển cấu hình monolith thành module theo từng bước

Refactor một cấu hình đang quản lý tài nguyên thật cần chú ý Terraform state. Nếu chỉ chuyển resource block từ root module vào child module, địa chỉ resource trong state sẽ thay đổi.

Ví dụ trước refactor:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
~~~

Sau refactor, resource nằm trong child module:

~~~hcl
module "network" {
  source     = "../../modules/network"
  cidr_block = var.vpc_cidr
}
~~~

Địa chỉ thay đổi từ aws_vpc.main sang module.network.aws_vpc.main. Nếu không khai báo việc di chuyển, Terraform có thể xem địa chỉ cũ bị loại bỏ và địa chỉ mới cần tạo, dẫn tới plan destroy/create.

### 11.1. Dùng moved block để giữ ánh xạ

Trong root module, có thể khai báo:

~~~hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}
~~~

Moved block cho Terraform biết resource address cũ và mới đại diện cho cùng một đối tượng được quản lý. Khi tạo plan, kiểm tra Terraform nhận diện thao tác move thay vì destroy/create.

### 11.2. Dùng terraform state mv khi phù hợp

Một cách khác là di chuyển địa chỉ trực tiếp trong state:

~~~bash
terraform state mv aws_vpc.main module.network.aws_vpc.main
~~~

Đây là thao tác state, không thay đổi tài nguyên từ xa. Cần xác minh đúng backend/workspace, có backup state và dừng các pipeline ghi cùng state trước khi thực hiện.

### 11.3. Quy trình refactor an toàn

1. Tạo nhánh thay đổi và lưu lại plan hiện tại làm mốc.
2. Xác định resource nào sẽ được chuyển vào module nào.
3. Thiết kế input/output và dependency của module mới.
4. Di chuyển resource block vào child module.
5. Thêm moved block hoặc thực hiện state mv theo quy trình.
6. Chạy fmt, validate và plan.
7. Xác minh plan chỉ có thao tác move hoặc thay đổi đã được dự kiến.
8. Dừng nếu plan đề xuất destroy/create ngoài ý muốn.
9. Review và áp dụng theo quy trình.
10. Chạy plan tiếp theo để xác nhận trạng thái ổn định.

Không xóa resource cũ khỏi cấu hình rồi apply trước khi có mapping địa chỉ mới. Refactor cấu trúc mã không nên vô tình thay đổi vòng đời tài nguyên.

## 12. Ví dụ hoàn chỉnh: tách mạng và ứng dụng thành hai module

Giả sử cấu hình ban đầu quản lý một VPC, private subnet và một nhóm instance API. Nhóm muốn dùng lại network module cho dev và staging, còn application module nhận subnet IDs từ network module.

### 12.1. Cấu trúc thư mục

~~~text
infrastructure/
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    application/
      main.tf
      variables.tf
      outputs.tf
  environments/
    dev/
      main.tf
      variables.tf
      dev.tfvars
    staging/
      main.tf
      variables.tf
      staging.tfvars
~~~

### 12.2. Network module

File variables.tf:

~~~hcl
variable "name" {
  description = "Tên mạng"
  type        = string
}

variable "cidr_block" {
  description = "Dải CIDR của VPC"
  type        = string
}

variable "private_subnets" {
  description = "CIDR theo tên subnet"
  type        = map(string)
}
~~~

File main.tf:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value

  tags = {
    Name = format("%s-%s", var.name, each.key)
  }
}
~~~

File outputs.tf:

~~~hcl
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "ID các private subnet theo key"
  value       = { for key, subnet in aws_subnet.private : key => subnet.id }
}
~~~

### 12.3. Application module

File variables.tf:

~~~hcl
variable "name" {
  description = "Tên ứng dụng"
  type        = string
}

variable "subnet_ids" {
  description = "Các subnet dùng để triển khai ứng dụng"
  type        = map(string)
}

variable "instance_type" {
  description = "Loại instance"
  type        = string
}

variable "ami_id" {
  description = "ID image được phê duyệt"
  type        = string
}
~~~

File main.tf có thể tạo compute resource bằng các subnet được truyền vào. Ví dụ rút gọn:

~~~hcl
resource "aws_instance" "api" {
  for_each      = var.subnet_ids
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value

  tags = {
    Name = format("%s-%s", var.name, each.key)
  }
}
~~~

File outputs.tf:

~~~hcl
output "instance_ids" {
  description = "ID các instance của ứng dụng"
  value       = { for key, instance in aws_instance.api : key => instance.id }
}
~~~

### 12.4. Root module kết nối hai module

~~~hcl
module "network" {
  source = "../../modules/network"

  name            = format("%s-%s", var.project_name, var.environment)
  cidr_block      = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "application" {
  source = "../../modules/application"

  name          = format("%s-%s-api", var.project_name, var.environment)
  subnet_ids    = module.network.private_subnet_ids
  instance_type = var.instance_type
  ami_id        = var.ami_id
}
~~~

Root module chịu trách nhiệm ghép thành phần và truyền input. Network module sở hữu mạng và công bố subnet IDs. Application module sử dụng các ID đó mà không cần tự tra cứu hoặc hard-code chúng.

### 12.5. Các đầu vào của môi trường

File dev.tfvars:

~~~hcl
project_name = "payments"
environment  = "dev"
vpc_cidr     = "10.30.0.0/16"

private_subnets = {
  app_a = "10.30.10.0/24"
  app_b = "10.30.11.0/24"
}

instance_type = "t3.small"
ami_id        = "ami-0123456789abcdef0"
~~~

Staging có thể dùng CIDR, instance type và image khác nhưng cùng module source. Cần tách state và quyền triển khai giữa các môi trường theo chính sách.

## 13. Thiết kế giao diện module có thể duy trì lâu dài

Module là một hợp đồng giữa thành phần bên trong và caller. Thay đổi input/output có thể ảnh hưởng mọi nơi đang sử dụng module.

### 13.1. Giữ input tối thiểu và có ý nghĩa

Chỉ đưa vào các giá trị caller thực sự cần điều khiển. Không phơi bày mọi thuộc tính của từng resource nếu điều đó buộc caller hiểu chi tiết triển khai.

Ví dụ, application module có thể nhận subnet IDs, instance type và image ID. Các chi tiết nội bộ như tên security group, cách tạo policy hoặc tag chuẩn có thể được module xử lý nếu không cần tùy chỉnh từ bên ngoài.

### 13.2. Giữ output ổn định

Output nên đại diện cho kết quả có ý nghĩa như network ID, subnet IDs hoặc endpoint. Nếu caller chỉ cần một ID, không nên bắt caller phụ thuộc vào cả cấu trúc resource nội bộ.

Khi cần đổi tên hoặc kiểu output, xem đó là thay đổi giao diện. Có thể duy trì output cũ trong một giai đoạn chuyển tiếp nếu nhiều caller đang sử dụng.

### 13.3. Dùng type và validation để bảo vệ giao diện

Biến kiểu object, map hoặc list có thể làm rõ cấu trúc đầu vào. Validation phát hiện dữ liệu không hợp lệ trước khi tạo tài nguyên.

Với cấu hình phức tạp, nên mô tả rõ thuộc tính bắt buộc, giá trị mặc định, miền giá trị và ý nghĩa của từng trường. Không để caller phải đọc toàn bộ implementation mới biết cách gọi module.

### 13.4. Tránh quá nhiều cờ boolean

Một module có nhiều biến như enable_a, enable_b, enable_c, use_mode_x có thể trở nên khó hiểu khi các tổ hợp không hợp lệ. Nếu các tùy chọn tạo ra những kiến trúc khác nhau, cân nhắc tách thành module riêng hoặc dùng một biến mode có validation rõ.

Không nên tạo một module khổng lồ để hỗ trợ mọi kiểu triển khai. Module nên có một mục đích chính và các tùy chọn hợp lý trong phạm vi đó.

## 14. Kiểm thử sau khi tách module

Refactor nên được kiểm tra ở cả cấp cú pháp, giao diện, plan và state.

### 14.1. Kiểm tra tĩnh

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
~~~

Các bước này phát hiện lỗi định dạng, dependency và cấu trúc cấu hình. Chúng không thay thế kiểm tra API, quyền, quota hoặc plan.

### 14.2. Kiểm tra plan

~~~bash
terraform plan -var-file="dev.tfvars" -out=dev.tfplan
terraform show -no-color dev.tfplan
~~~

Review:

- Resource có giữ đúng địa chỉ hoặc có moved mapping hợp lệ không?
- Có destroy/create ngoài dự kiến không?
- Input được truyền đúng giữa root và child module không?
- Output có đúng kiểu và giá trị mong muốn không?
- Dependency graph có thể hiện đúng quan hệ không?
- Môi trường và backend có đúng không?

### 14.3. Kiểm tra lần chạy sau

Sau khi apply được phê duyệt trong môi trường thử nghiệm, chạy plan lần tiếp theo với cùng input. Một cấu hình ổn định nên không đề xuất thay đổi ngoài dự kiến.

Nếu plan tiếp tục có diff, điều tra giá trị động, provider normalization, thứ tự dữ liệu hoặc tác nhân bên ngoài trước khi thêm ignore_changes.

### 14.4. Kiểm tra tái sử dụng

Gọi cùng module với hai bộ input khác nhau trong môi trường kiểm thử để xác nhận:

- Module không phụ thuộc tên hoặc đường dẫn cố định của một môi trường.
- Resource address có key ổn định.
- Output phản ánh đúng tài nguyên được tạo.
- Không có giá trị nhạy cảm bị in ra ngoài.
- Thay đổi input có tác động đúng phạm vi.

## 15. Các sai lầm thường gặp khi refactor

- Đưa mọi giá trị thành variable dù caller không cần điều khiển.
- Dùng local cho giá trị môi trường cần được truyền từ bên ngoài.
- Hard-code ID hoặc region bên trong module.
- Xuất quá nhiều thuộc tính nội bộ khiến caller phụ thuộc implementation.
- Tạo module quá nhỏ hoặc module khổng lồ có quá nhiều trách nhiệm.
- Dùng depends_on để thay thế tham chiếu input/output.
- Đặt credential tĩnh trong module.
- Dùng một state cho nhiều môi trường chỉ vì module được dùng chung.
- Lấy module từ nhánh Git thay đổi liên tục trong production.
- Chuyển resource vào child module nhưng không di chuyển state address.
- Apply sau refactor khi plan vẫn đề xuất destroy/create ngoài dự kiến.
- Dùng sensitive như thể nó mã hóa secret trong state.
- Không kiểm thử module với nhiều bộ input hợp lệ.

## 16. Quy trình refactor cấu hình ban đầu

Một quy trình thực tế có thể triển khai theo các bước:

1. **Đọc cấu hình hiện tại:** lập danh sách resource, giá trị hard-code và dependency.
2. **Nhóm theo trách nhiệm:** xác định network, security, compute, storage hoặc application component.
3. **Xác định giá trị thay đổi theo môi trường:** tách thành input variables.
4. **Xác định giá trị dẫn xuất:** gom biểu thức lặp lại thành locals.
5. **Thiết kế outputs:** công bố ID và kết quả mà thành phần khác cần.
6. **Chọn module boundary:** đóng gói resource có vòng đời và trách nhiệm gắn kết.
7. **Tạo module con:** viết variables, resources và outputs với giao diện tối thiểu.
8. **Kết nối từ root:** truyền inputs và tham chiếu outputs để tạo dependency.
9. **Tách file biến:** cung cấp bộ giá trị riêng theo môi trường.
10. **Bảo toàn state:** thêm moved block hoặc dùng state mv khi resource address thay đổi.
11. **Kiểm tra:** fmt, init, validate, plan và review state migration.
12. **Áp dụng có kiểm soát:** thử ở môi trường phù hợp, xác minh tài nguyên và plan lần tiếp theo.

~~~mermaid
flowchart TD
    A["Cấu hình IaC ban đầu"] --> B["Inventory resource và dependency"]
    B --> C["Tách input variables"]
    C --> D["Tạo locals cho giá trị dẫn xuất"]
    D --> E["Thiết kế outputs"]
    E --> F["Nhóm resource thành module"]
    F --> G["Root module truyền input và nối output"]
    G --> H["Di chuyển địa chỉ state nếu cần"]
    H --> I["Validate và review plan"]
    I --> J{"Plan đúng mục tiêu?"}
    J -->|Không| K["Điều chỉnh module hoặc state mapping"]
    K --> I
    J -->|Có| L["Apply theo quy trình"]
    L --> M["Kiểm tra plan lần chạy tiếp theo"]
~~~

## 17. Checklist đánh giá cấu trúc sau refactor

- Các giá trị phụ thuộc môi trường đã được tách thành input chưa?
- Variables có type, description và validation phù hợp chưa?
- Default có hợp lý và không làm lộ hoặc chọn nhầm môi trường không?
- Giá trị dẫn xuất có được đặt trong locals để dễ đọc không?
- Outputs có tên, kiểu và ý nghĩa ổn định không?
- Secret có được bảo vệ trong input, output, state và log không?
- Module có một trách nhiệm rõ và giao diện đủ nhỏ không?
- Root module có chịu trách nhiệm kết nối các module không?
- Dependency có được biểu diễn bằng output/input thay vì hard-code không?
- Provider và alias có được truyền đúng vào module không?
- Module source và provider version có được quản lý không?
- State address có được bảo toàn khi chuyển resource vào module không?
- Plan có tránh destroy/create ngoài dự kiến không?
- Các module có được kiểm thử với nhiều bộ input không?
- Các môi trường có state và quyền truy cập tách biệt phù hợp không?
- Lần plan tiếp theo có ổn định sau khi apply không?

## Kết luận

Tách đầu vào, đầu ra và thành phần dùng lại giúp cấu hình IaC dễ đọc, dễ kiểm thử và thích ứng với nhiều môi trường. Variables nhận giá trị từ caller, locals đặt tên cho biểu thức nội bộ, outputs công bố kết quả cần chia sẻ và modules đóng gói các resource có cùng trách nhiệm. Root module kết nối các thành phần bằng input/output để dependency graph phản ánh quan hệ thực tế.

Khi refactor cấu hình đang quản lý hạ tầng, cần chú ý địa chỉ resource trong state. Di chuyển resource vào child module làm thay đổi địa chỉ, vì vậy phải dùng moved block hoặc quy trình state mv phù hợp và kiểm tra plan trước khi apply. Một module reusable tốt có giao diện nhỏ, kiểu dữ liệu rõ, provider được truyền đúng, dependency minh bạch và output ổn định. Sau refactor, kiểm thử nhiều bộ input và xác nhận lần plan tiếp theo không có thay đổi ngoài dự kiến để bảo đảm cấu hình đã hội tụ.
