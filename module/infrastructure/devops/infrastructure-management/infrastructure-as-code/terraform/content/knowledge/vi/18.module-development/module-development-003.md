# Khai báo input, output và tài nguyên nội bộ của module

Terraform module là một tập hợp các tệp cấu hình .tf trong cùng một thư mục. Module gom các resource, data source, input variable, local value và output thành một đơn vị có thể tái sử dụng. Khi thiết kế module, cần xác định rõ dữ liệu mà module nhận từ bên gọi, tài nguyên mà module tự quản lý và thông tin mà module công bố ra bên ngoài.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, module giúp tổ chức hạ tầng thành các thành phần có ranh giới và giao diện rõ ràng. Bài thuộc chương **Xây dựng module**, tập trung vào cách khai báo input, output và resource nội bộ để một module có thể được gọi từ root module hoặc module cha mà không phụ thuộc vào chi tiết triển khai bên trong.

## 1. Cấu trúc và ranh giới của một module

Terraform xem mọi tệp cấu hình .tf trong cùng thư mục là một module. Thư mục đang chạy lệnh Terraform là root module. Khi root module gọi một thư mục khác bằng block module, thư mục được gọi là child module.

Ví dụ cấu trúc:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
└── modules/
    └── web-service/
        ├── versions.tf
        ├── variables.tf
        ├── main.tf
        └── outputs.tf
```

- Root module là thư mục terraform-project/, nơi người triển khai chạy terraform init, plan và apply.
- Child module là thư mục modules/web-service/, nơi đóng gói cấu hình cho thành phần web service.
- variables.tf thường khai báo input variable.
- main.tf thường chứa resource và data source.
- outputs.tf thường công bố kết quả.
- versions.tf thường khai báo phiên bản Terraform và yêu cầu provider.

Tên tệp không quyết định module boundary. Terraform ghép các tệp .tf trong cùng thư mục thành một cấu hình duy nhất; việc chia tệp chỉ giúp tổ chức và đọc mã nguồn. Một thư mục con chỉ trở thành module được gọi khi có module block tham chiếu tới nó.

### 1.1. Module như một thành phần có giao diện

Có thể xem module như một thành phần có ba phần:

```mermaid
flowchart LR
    CALLER["Root module hoặc module cha"]
    INPUTS["Input variables"]
    INTERNAL["Resource và data source nội bộ"]
    OUTPUTS["Output values"]
    CALLER --> INPUTS
    INPUTS --> INTERNAL
    INTERNAL --> OUTPUTS
    OUTPUTS --> CALLER
```

- **Input variables** là các tham số mà bên gọi cung cấp để điều chỉnh cách tạo hạ tầng.
- **Resource và data source nội bộ** mô tả cách module triển khai hoặc tra cứu thành phần hạ tầng.
- **Output values** công bố các giá trị mà bên gọi cần sử dụng.

Bên gọi nên tương tác qua input và output đã công bố. Khi cấu trúc resource bên trong thay đổi nhưng giao diện vẫn giữ nguyên, module có thể được tái cấu trúc mà ít ảnh hưởng tới caller.

## 2. Khai báo input variables

Input variable xác định tham số đầu vào của module. Một variable thường có các thuộc tính như type, description, default, validation, sensitive và nullable.

Cú pháp cơ bản:

```hcl
variable "instance_type" {
  type        = string
  description = "EC2 instance type for the service"
  default     = "t3.micro"
}
```

Khi module được gọi, bên gọi có thể truyền giá trị cho input variable có tên instance_type. Nếu không truyền và variable có default, Terraform sử dụng giá trị mặc định.

Nếu variable không có default, caller phải cung cấp giá trị khi cần đánh giá module. Đây là cách biểu thị một đầu vào bắt buộc.

### 2.1. Chọn type constraint phù hợp

Khai báo kiểu dữ liệu giúp Terraform kiểm tra hình dạng đầu vào và giúp người sử dụng hiểu module cần dữ liệu gì.

| Kiểu | Ví dụ | Trường hợp sử dụng |
|---|---|---|
| string | "t3.micro" | Tên, region, ID, CIDR hoặc chuỗi cấu hình |
| number | 3 | Số lượng, dung lượng hoặc giới hạn |
| bool | true | Bật/tắt một tính năng |
| list(string) | ["app-a", "app-b"] | Danh sách có thứ tự |
| set(string) | toset(["https", "http"]) | Tập giá trị duy nhất, không phụ thuộc thứ tự |
| map(string) | { Environment = "dev" } | Tập cặp khóa/giá trị cùng kiểu |
| object({...}) | Một cấu trúc nhiều thuộc tính | Cấu hình có trường và kiểu xác định |
| tuple([...]) | Một bộ giá trị có vị trí và kiểu xác định | Dữ liệu có số phần tử và kiểu theo vị trí |

Ví dụ input có cấu trúc:

```hcl
variable "service" {
  type = object({
    name          = string
    instance_type = string
    min_size      = number
    enabled       = bool
  })

  description = "Configuration for the application service"
}
```

Caller cần truyền object có các thuộc tính phù hợp với type constraint:

```hcl
service = {
  name          = "orders-api"
  instance_type = "t3.small"
  min_size      = 2
  enabled       = true
}
```

Dùng object giúp gom các tham số có quan hệ với nhau. Tuy nhiên, không nên tạo object quá lớn chứa mọi thiết lập của hệ thống nếu các nhóm tham số có thể được quản lý độc lập. Giao diện nhỏ và có mục đích rõ ràng thường dễ tái sử dụng hơn.

### 2.2. Giá trị mặc định và đầu vào bắt buộc

Một variable có default là tùy chọn đối với caller; variable không có default thường là đầu vào bắt buộc.

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

variable "ami_id" {
  type        = string
  description = "Approved machine image ID"
}
```

Ở đây, caller có thể bỏ qua environment và nhận giá trị development, nhưng phải cung cấp ami_id.

Chỉ nên đặt default khi có giá trị mặc định hợp lý và an toàn cho nhiều lần sử dụng. Không đặt default tùy tiện cho các giá trị phụ thuộc môi trường như account ID, subnet ID, production CIDR hoặc secret. Việc buộc caller truyền rõ các giá trị đó giúp tránh triển khai nhầm môi trường.

### 2.3. Validation cho input variable

Validation cho phép module từ chối đầu vào không đáp ứng điều kiện nghiệp vụ hoặc kỹ thuật.

Ví dụ kiểm tra CIDR IPv4:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}
```

Ví dụ giới hạn số lượng:

```hcl
variable "instance_count" {
  type        = number
  description = "Number of service instances"
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count must be a positive whole number."
  }
}
```

Validation nên kiểm tra điều kiện có thể xác định từ input variable. Các điều kiện phụ thuộc resource được tạo hoặc dữ liệu chỉ biết sau khi truy vấn provider cần được xem xét bằng cơ chế phù hợp khác, chẳng hạn precondition hoặc postcondition.

Thông báo lỗi nên nói rõ biến nào không hợp lệ và cách sửa. Một thông báo chung như invalid input không giúp người sử dụng xác định nguyên nhân.

### 2.4. Sensitive và nullable

Có thể đánh dấu variable nhạy cảm:

```hcl
variable "database_password" {
  type        = string
  description = "Password supplied to the database service"
  sensitive   = true
}
```

sensitive = true giúp Terraform hạn chế hiển thị giá trị trong một số output CLI và giao diện. Nó không tự mã hóa dữ liệu, không loại bỏ giá trị khỏi state hoặc saved plan và không thay thế cơ chế quản lý secret. Secret vẫn cần được cấp qua nguồn an toàn, giới hạn quyền truy cập và bảo vệ state/backend.

Thuộc tính nullable điều khiển việc variable có chấp nhận giá trị null hay không. Ví dụ:

```hcl
variable "description" {
  type        = string
  description = "Optional service description"
  default     = "Managed by Terraform"
  nullable    = false
}
```

Nếu không cần giá trị null, đặt nullable = false giúp giao diện module rõ ràng hơn. Hãy phân biệt null với chuỗi rỗng ""; chúng không nhất thiết có cùng ý nghĩa trong provider hoặc biểu thức Terraform.

## 3. Khai báo resource nội bộ của module

Resource nội bộ mô tả các đối tượng hạ tầng mà module chịu trách nhiệm quản lý. Những resource này có địa chỉ riêng trong state, thường nằm dưới module path khi module được gọi từ root module.

Ví dụ, module web-service tạo một VPC:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = format("%s-vpc", var.name)
  })
}
```

Trong block trên:

- aws_vpc là resource type do AWS provider cung cấp.
- main là tên định danh nội bộ của resource trong module.
- var.vpc_cidr, var.name và var.tags là input của module.
- tags được tạo từ tag chung caller truyền vào và tag Name do module chuẩn hóa.

Resource nội bộ không cần công bố toàn bộ thuộc tính ra ngoài. Module chỉ nên tạo output cho những giá trị caller cần dùng, ví dụ VPC ID hoặc subnet ID.

### 3.1. Resource và data source bên trong module

Resource dùng để quản lý vòng đời một đối tượng hạ tầng. Data source đọc thông tin từ đối tượng hoặc dịch vụ hiện có.

Ví dụ, module có thể đọc danh sách Availability Zone:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}
```

Sau đó sử dụng kết quả khi tạo subnet:

```hcl
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]

  tags = merge(var.tags, {
    Name = format("%s-subnet", var.name)
  })
}
```

Tham chiếu aws_vpc.main.id tạo phụ thuộc ngầm định để Terraform biết VPC cần sẵn sàng trước subnet. Data source cung cấp danh sách Availability Zone mà provider đọc được.

Nếu module tra cứu dữ liệu theo tiêu chí thay đổi liên tục, cần xem xét tính ổn định của kết quả. Ví dụ, most_recent = true khi tra cứu AMI có thể chọn image mới hơn ở lần plan sau. Với triển khai cần tái lập, caller có thể truyền ID đã được phê duyệt thay vì để module tự chọn phiên bản mới nhất.

### 3.2. Resource nội bộ và dependency graph

Các resource có thể tham chiếu lẫn nhau để hình thành đồ thị phụ thuộc:

```mermaid
flowchart TD
    INPUT["Module inputs"] --> VPC["aws_vpc.main"]
    VPC --> SUBNET["aws_subnet.public"]
    VPC --> SG["aws_security_group.app"]
    SUBNET --> INSTANCE["aws_instance.app"]
    SG --> INSTANCE
    INSTANCE --> OUTPUT["Module outputs"]
```

Terraform suy ra thứ tự thực hiện từ các tham chiếu. Không cần dựa vào thứ tự tệp hoặc thứ tự block để ép Terraform tạo resource trước/sau.

Chỉ dùng depends_on khi tồn tại phụ thuộc thực sự mà Terraform không thể suy ra từ tham chiếu thuộc tính. Dùng quá nhiều phụ thuộc tường minh có thể làm đồ thị khó hiểu và giảm khả năng thực thi song song.

### 3.3. Giữ tài nguyên bên trong module

Một module nên quản lý các resource thuộc cùng một thành phần hoặc trách nhiệm rõ ràng. Ví dụ module web service có thể quản lý network attachment, security group và compute instance cần thiết cho service.

Tránh tạo một module duy nhất chứa toàn bộ hạ tầng của nhiều hệ thống không liên quan. Khi module quá rộng, caller khó chọn cấu hình, thay đổi nhỏ có thể ảnh hưởng nhiều thành phần và việc tái sử dụng trở nên khó khăn.

Cũng không nên để hai module cùng quản lý một đối tượng từ xa. Mỗi resource cần có một địa chỉ state rõ ràng và một nơi chịu trách nhiệm quản lý vòng đời.

## 4. Khai báo output values

Output value công bố một giá trị được tính từ resource, data source, local value hoặc input của module. Bên gọi có thể tham chiếu output của module để kết nối các thành phần.

Cú pháp:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by this module"
  value       = aws_vpc.main.id
}
```

Một output nên có:

- Tên ngắn gọn, mô tả đúng dữ liệu được công bố.
- description giải thích mục đích.
- value là biểu thức trả về giá trị.
- sensitive = true nếu giá trị cần được che trong hiển thị CLI và giao diện hỗ trợ.

Ví dụ công bố nhiều thông tin:

```hcl
output "network" {
  description = "Network identifiers created by this module"

  value = {
    vpc_id    = aws_vpc.main.id
    subnet_id = aws_subnet.public.id
  }
}
```

Output object giúp caller nhận các giá trị có liên quan dưới một giao diện thống nhất. Tuy nhiên, khi cấu trúc output đã được nhiều caller sử dụng, thay đổi tên hoặc kiểu thuộc tính có thể gây lỗi cho các module phụ thuộc. Vì vậy, output là một phần của module contract và cần được thay đổi có chủ đích.

### 4.1. Output nhạy cảm

Nếu output chứa giá trị nhạy cảm, có thể đánh dấu:

```hcl
output "database_password" {
  description = "Database password returned by this module"
  value       = var.database_password
  sensitive   = true
}
```

Đánh dấu sensitive giúp hạn chế hiển thị ngoài ý muốn, nhưng giá trị vẫn có thể được lưu trong state. Không dùng output để truyền secret nếu caller có thể lấy secret trực tiếp từ secret manager hoặc một kênh an toàn hơn.

Không nên công bố thông tin nội bộ không cần thiết chỉ vì Terraform cho phép output mọi thuộc tính resource. Mỗi output làm tăng phần giao diện mà module phải duy trì.

### 4.2. Tham chiếu output từ root module

Giả sử root module gọi child module tên web_service:

```hcl
module "web_service" {
  source = "./modules/web-service"

  name          = var.service_name
  vpc_cidr      = var.vpc_cidr
  subnet_cidr   = var.subnet_cidr
  ami_id        = var.ami_id
  instance_type = var.instance_type
  allowed_cidr  = var.allowed_cidr
  tags          = local.common_tags
}
```

Root module có thể đọc output:

```hcl
output "service_vpc_id" {
  description = "VPC ID returned by the web service module"
  value       = module.web_service.vpc_id
}

output "service_instance_id" {
  description = "EC2 instance ID returned by the web service module"
  value       = module.web_service.instance_id
}
```

Cú pháp module.<module_name>.<output_name> truy cập output của một module instance. Nếu module dùng count hoặc for_each, kết quả là một tập hợp instance và cần truy cập bằng index, key hoặc splat expression tương ứng.

## 5. Ví dụ hoàn chỉnh: module web service

Ví dụ dưới đây xây dựng một child module có input rõ ràng, resource nội bộ và output cần thiết. Module tạo VPC, subnet, security group và EC2 instance. Ví dụ dùng AWS provider; caller chịu trách nhiệm cung cấp AMI ID và CIDR đã được phê duyệt.

### 5.1. Cấu trúc module

```text
modules/
└── web-service/
    ├── versions.tf
    ├── variables.tf
    ├── main.tf
    └── outputs.tf
```

### 5.2. Khai báo provider requirement

Tệp modules/web-service/versions.tf:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

Child module khai báo provider source và dải phiên bản tương thích. Provider configuration thường được đặt ở root module và được truyền xuống child module qua cơ chế provider inheritance. Không tạo provider block riêng bên trong module dùng để tái sử dụng theo cách thông thường.

### 5.3. Khai báo input variables

Tệp modules/web-service/variables.tf:

```hcl
variable "name" {
  type        = string
  description = "Short name used for resources in this service"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service subnet"

  validation {
    condition     = can(cidrnetmask(var.subnet_cidr))
    error_message = "subnet_cidr must be a valid IPv4 CIDR block."
  }
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID for the EC2 instance"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

variable "allowed_cidr" {
  type        = string
  description = "IPv4 CIDR allowed to access the service over HTTPS"

  validation {
    condition     = can(cidrnetmask(var.allowed_cidr))
    error_message = "allowed_cidr must be a valid IPv4 CIDR block."
  }
}

variable "tags" {
  type        = map(string)
  description = "Common tags applied to resources"
  default     = {}
}
```

Các biến name, vpc_cidr, subnet_cidr, ami_id và allowed_cidr là bắt buộc. instance_type và tags có default hợp lý cho ví dụ. CIDR được kiểm tra tính hợp lệ về cú pháp; việc subnet có nằm trong VPC hay không vẫn cần được kiểm tra trong thiết kế mạng và plan.

### 5.4. Khai báo resource nội bộ

Tệp modules/web-service/main.tf:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(var.tags, {
    Name = format("%s-vpc", var.name)
  })
}

resource "aws_subnet" "service" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.subnet_cidr
  map_public_ip_on_launch = false

  tags = merge(var.tags, {
    Name = format("%s-subnet", var.name)
  })
}

resource "aws_security_group" "service" {
  name        = format("%s-sg", var.name)
  description = format("Security group for %s", var.name)
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS from approved CIDR"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [var.allowed_cidr]
  }

  egress {
    description = "Outbound IPv4 traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name = format("%s-sg", var.name)
  })
}

resource "aws_instance" "service" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.service.id
  vpc_security_group_ids = [aws_security_group.service.id]

  tags = merge(var.tags, {
    Name = var.name
  })
}
```

Các resource đều nằm trong module và dùng input variable để xác định cấu hình. Terraform tự suy ra thứ tự phụ thuộc:

- Subnet phụ thuộc VPC qua aws_vpc.main.id.
- Security group phụ thuộc VPC qua aws_vpc.main.id.
- EC2 instance phụ thuộc subnet và security group qua các ID được tham chiếu.

Ví dụ này tạo subnet không tự gán public IP và không khai báo Internet Gateway hoặc route ra Internet. Vì vậy, không nên giả định instance có thể truy cập Internet hoặc phục vụ trực tiếp từ Internet. Mạng kết nối thực tế cần được bổ sung theo kiến trúc triển khai của môi trường.

### 5.5. Công bố output

Tệp modules/web-service/outputs.tf:

```hcl
output "vpc_id" {
  description = "ID of the VPC created for the service"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "ID of the service subnet"
  value       = aws_subnet.service.id
}

output "security_group_id" {
  description = "ID of the service security group"
  value       = aws_security_group.service.id
}

output "instance_id" {
  description = "ID of the service EC2 instance"
  value       = aws_instance.service.id
}

output "private_ip" {
  description = "Private IPv4 address of the service instance"
  value       = aws_instance.service.private_ip
}
```

Module công bố các định danh mà caller có thể cần cho tích hợp. Resource nội bộ vẫn được quản lý trong state theo địa chỉ có module path, chẳng hạn module.web_service.aws_instance.service.

## 6. Gọi module từ root module

Root module cần cấu hình provider và truyền đủ input cho child module.

### 6.1. Khai báo yêu cầu provider của root module

Tệp versions.tf ở root module:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

Root module cũng cần khai báo provider source và constraint tương thích. Terraform kết hợp yêu cầu provider từ root module và child module để chọn phiên bản đáp ứng tất cả ràng buộc.

Tệp providers.tf:

```hcl
provider "aws" {
  region = var.aws_region
}
```

Tệp variables.tf của root module:

```hcl
variable "aws_region" {
  type        = string
  description = "AWS region for this deployment"
  default     = "ap-southeast-1"
}

variable "service_name" {
  type        = string
  description = "Name of the service"
  default     = "orders-api"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service VPC"
}

variable "subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the service subnet"
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

variable "allowed_cidr" {
  type        = string
  description = "Approved IPv4 CIDR for HTTPS ingress"
}
```

Tệp main.tf của root module:

```hcl
locals {
  common_tags = {
    Project     = "orders"
    Environment = "development"
    ManagedBy   = "Terraform"
  }
}

module "web_service" {
  source = "./modules/web-service"

  name          = var.service_name
  vpc_cidr      = var.vpc_cidr
  subnet_cidr   = var.subnet_cidr
  ami_id        = var.ami_id
  instance_type = var.instance_type
  allowed_cidr  = var.allowed_cidr
  tags          = local.common_tags
}
```

Tệp outputs.tf của root module:

```hcl
output "service_instance_id" {
  description = "Instance ID returned by the web service module"
  value       = module.web_service.instance_id
}

output "service_vpc_id" {
  description = "VPC ID returned by the web service module"
  value       = module.web_service.vpc_id
}
```

Root module không cần biết child module tạo những resource nào để sử dụng hai output này. Nó chỉ cần biết module có input nào và output nào được công bố.

### 6.2. Provider inheritance và provider alias

Provider configuration trong root module thường được kế thừa bởi child module nếu child module yêu cầu cùng provider và dùng cấu hình mặc định.

Nếu cần dùng provider alias, root module có thể truyền provider cụ thể qua meta-argument providers:

```hcl
variable "secondary_vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the secondary service VPC"
}

variable "secondary_subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the secondary service subnet"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

module "web_service_secondary" {
  source = "./modules/web-service"

  providers = {
    aws = aws.secondary
  }

  name          = "orders-api-secondary"
  vpc_cidr      = var.secondary_vpc_cidr
  subnet_cidr   = var.secondary_subnet_cidr
  ami_id        = var.ami_id
  instance_type = var.instance_type
  allowed_cidr  = var.allowed_cidr
  tags          = local.common_tags
}
```

Trong ví dụ, child module dùng provider configuration alias aws.secondary từ caller. Module tái sử dụng không nên tự đóng gói thông tin xác thực hoặc cố định account của người dùng.

## 7. Thiết kế giao diện module ổn định

Input và output là hợp đồng giữa module với caller. Một giao diện tốt giúp người sử dụng biết cần truyền gì và có thể dựa vào kết quả nào.

### 7.1. Giữ input nhỏ và có mục đích

- Chỉ yêu cầu caller cung cấp giá trị thực sự phụ thuộc môi trường hoặc quyết định triển khai.
- Dùng default cho tùy chọn an toàn, phổ biến và có thể giải thích.
- Dùng validation cho miền giá trị rõ ràng.
- Dùng object khi các tham số có quan hệ và cần được quản lý cùng nhau.
- Tránh truyền một biến object rất lớn chỉ để gom mọi thiết lập không liên quan.
- Không hardcode account ID, credential hoặc secret trong module.

### 7.2. Chỉ công bố output cần thiết

- Công bố ID, ARN, endpoint hoặc tên mà module cha thực sự cần.
- Không công bố mọi thuộc tính resource chỉ vì chúng có sẵn.
- Dùng description để caller hiểu output có ý nghĩa gì.
- Đánh dấu output nhạy cảm khi phù hợp và bảo vệ state.
- Duy trì tên và kiểu output ổn định khi module đã được nhiều nơi sử dụng.

### 7.3. Đóng gói resource theo một trách nhiệm

Một module nên đại diện cho một thành phần có mục đích rõ ràng, chẳng hạn:

- VPC và các subnet của một network segment.
- Một nhóm compute instance phục vụ một workload.
- Một database instance cùng các thiết lập bảo vệ cơ bản.
- Một service có security group, compute và các đầu ra tích hợp.

Không nên chia module chỉ theo loại resource nếu điều đó làm caller phải ghép quá nhiều chi tiết nội bộ. Cũng không nên gộp những thành phần có vòng đời độc lập vào cùng module chỉ để giảm số thư mục.

## 8. Versioning và nguồn module

Module có thể được gọi từ đường dẫn local hoặc từ registry/source bên ngoài.

Ví dụ local module:

```hcl
module "web_service" {
  source = "./modules/web-service"
}
```

Local module thường được dùng trong cùng repository và thay đổi cùng mã nguồn dự án. Không khai báo version cho module source là đường dẫn local.

Ví dụ module từ registry:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "example"
  cidr = "10.50.0.0/16"
}
```

Với module từ registry, version giúp giới hạn phiên bản module được chọn. Khi nâng cấp module, cần review changelog, input/output contract và plan để phát hiện thay đổi hành vi hoặc resource replacement.

Một module dùng trong production nên có nguồn rõ ràng, phiên bản được kiểm soát và quy trình nâng cấp có review. Không cập nhật module lên phiên bản mới chỉ vì registry đã phát hành; hãy đánh giá tương thích với Terraform CLI, provider và cấu hình đang dùng.

## 9. Kiểm tra module trước khi tích hợp

Từ thư mục root module, có thể dùng các lệnh:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Mỗi lệnh có vai trò:

| Lệnh | Mục đích |
|---|---|
| terraform fmt -recursive | Chuẩn hóa định dạng các tệp Terraform |
| terraform init | Khởi tạo backend, tải provider và module dependencies |
| terraform validate | Kiểm tra cấu trúc và tính hợp lệ của cấu hình |
| terraform plan | Đánh giá các hành động dự kiến đối với resource |

Khi review module, cần xác nhận:

- Mọi input bắt buộc đã được truyền.
- Kiểu dữ liệu và validation phù hợp với caller.
- Resource nội bộ dùng đúng input và tham chiếu dependency rõ ràng.
- Output trả về đúng thuộc tính và có description.
- Provider configuration được kế thừa hoặc truyền qua alias đúng cách.
- Module source và version được kiểm soát.
- Plan không tạo hoặc xóa resource ngoài ý định.

Có thể kiểm tra output sau khi triển khai bằng:

```shell
terraform output
terraform output service_instance_id
```

Lệnh output đọc giá trị đã lưu trong state. Với output nhạy cảm, Terraform yêu cầu cách truy cập phù hợp và không nên ghi giá trị đó vào log công khai.

## 10. Lỗi thường gặp khi thiết kế input, output và resource

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Module báo thiếu required argument | Caller chưa truyền input variable không có default | Kiểm tra tên và danh sách input của module |
| Giá trị đầu vào sai kiểu | Type constraint không khớp dữ liệu truyền vào | Sửa kiểu ở caller hoặc khai báo type phù hợp |
| Validation thất bại | Giá trị không đáp ứng điều kiện trong variable block | Đọc error message và truyền giá trị hợp lệ |
| Caller không đọc được output | Output chưa khai báo hoặc tham chiếu sai tên | Kiểm tra block output và cú pháp module.<name>.<output> |
| Output chứa giá trị nhạy cảm bị lộ | Thiếu sensitive = true hoặc log artifact không an toàn | Đánh dấu output phù hợp và bảo vệ state/log |
| Resource bị tạo lại ngoài dự kiến | Thay đổi input ảnh hưởng thuộc tính buộc replacement | Đọc plan, xác định thuộc tính gây replacement và đánh giá migration |
| Module không tìm thấy provider | Thiếu required_providers hoặc truyền alias sai | Khai báo provider source và cấu hình provider mapping |
| Thay đổi nội bộ làm hỏng caller | Output contract hoặc kiểu dữ liệu bị đổi | Quản lý thay đổi interface và version module |
| Hai module cùng quản lý một resource | Phân chia ownership không rõ | Chỉ định một module chịu trách nhiệm quản lý resource |
| Module quá khó tái sử dụng | Hardcode môi trường, region, tên hoặc credential | Chuyển giá trị phụ thuộc môi trường thành input phù hợp |

Khi lỗi xuất hiện, bắt đầu từ module call và input/output contract. Sau đó lần theo resource address trong plan để xác định lỗi nằm ở caller, giao diện module hay resource nội bộ.

## Checklist

- [ ] Module có một trách nhiệm và ranh giới rõ ràng.
- [ ] Input variable có type và description.
- [ ] Giá trị bắt buộc không có default tùy tiện.
- [ ] Default chỉ được dùng cho lựa chọn an toàn và hợp lý.
- [ ] Validation kiểm tra miền giá trị đầu vào cần thiết.
- [ ] Variable và output nhạy cảm được đánh dấu phù hợp, đồng thời state được bảo vệ.
- [ ] Resource nội bộ tham chiếu input và dependency rõ ràng.
- [ ] Mỗi resource chỉ có một module chịu trách nhiệm quản lý.
- [ ] Output chỉ công bố các giá trị caller thực sự cần.
- [ ] Root module truyền đủ input và tham chiếu output đúng cú pháp.
- [ ] Provider source, version và alias được khai báo đúng.
- [ ] Module source và version được kiểm soát.
- [ ] Đã chạy fmt, init, validate và review plan trước khi apply.

## Tài liệu tham khảo

- [Terraform Language: Modules](https://developer.hashicorp.com/terraform/language/modules)
- [Terraform Language: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform Language: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform Language: Resources](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform Language: Provider Requirements](https://developer.hashicorp.com/terraform/language/providers/requirements)
