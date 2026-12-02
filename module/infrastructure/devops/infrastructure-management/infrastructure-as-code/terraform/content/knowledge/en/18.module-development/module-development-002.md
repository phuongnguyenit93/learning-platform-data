# Thiết kế module theo một năng lực hạ tầng có ranh giới rõ

**Chương: Xây dựng module**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi cấu hình phát triển, việc gom các resource liên quan vào module giúp tổ chức mã theo năng lực hạ tầng, tái sử dụng cách triển khai và kiểm soát giao diện giữa các phần của hệ thống.

Một module tốt thể hiện rõ trách nhiệm mà nó đảm nhận, dữ liệu cần nhận và kết quả cung cấp cho phần còn lại của cấu hình. Ranh giới module nên xuất phát từ một năng lực hạ tầng có ý nghĩa, chẳng hạn mạng ứng dụng, cụm compute, cơ sở dữ liệu hoặc nền tảng quan sát. Nếu ranh giới quá rộng, module trở thành một khối khó thay đổi; nếu quá nhỏ, người dùng phải kết nối quá nhiều module và tự quản lý những chi tiết không cần thiết.

Bài học này trình bày cách xác định ranh giới module, thiết kế input/output, quản lý provider, kết hợp module trong root configuration, tổ chức mã nguồn, kiểm thử và duy trì tương thích khi module được tái sử dụng.

## 1. Module Terraform là gì?

Module là một tập hợp các file cấu hình Terraform được quản lý cùng nhau. Một module có thể khai báo resource, data source, variable, output, local value, provider requirement và các module con khác.

Thư mục chứa cấu hình nơi người vận hành chạy Terraform được gọi là **root module**. Module được gọi từ một module khác được gọi là **child module**. Mọi cấu hình Terraform đều thuộc một module, kể cả cấu hình chỉ có một file HCL.

Ví dụ cấu trúc:

~~~text
terraform/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
~~~

Root module gọi child module bằng một block module và truyền các giá trị đầu vào. Child module thực hiện phần việc nằm trong phạm vi của nó rồi công bố các kết quả cần thiết qua output.

## 2. Xác định ranh giới module theo năng lực

Nên bắt đầu thiết kế bằng câu hỏi: module này chịu trách nhiệm cung cấp năng lực hạ tầng nào và người dùng cần tương tác với nó qua những thông tin nào?

Ví dụ, module mạng ứng dụng có thể chịu trách nhiệm:

- Tạo một VPC với CIDR được chỉ định.
- Tạo các subnet thuộc VPC đó.
- Áp dụng tag và quy ước đặt tên thống nhất.
- Cung cấp VPC ID, CIDR và bản đồ subnet ID cho module khác.

Module mạng không nhất thiết phải quản lý mọi thành phần có liên quan đến mạng. Nếu route, firewall, VPN hoặc DNS có vòng đời, quyền sở hữu hay nhịp thay đổi độc lập, chúng có thể là module riêng hoặc là trách nhiệm của một lớp cấu hình khác.

Một ranh giới module hợp lý thường có các đặc điểm:

1. **Trách nhiệm thống nhất:** các resource bên trong cùng phục vụ một năng lực.
2. **Giao diện rõ ràng:** người gọi biết cần truyền gì và nhận được gì.
3. **Vòng đời có liên quan:** các thành phần thường được tạo, thay đổi và vận hành cùng nhau.
4. **Quyền sở hữu rõ:** xác định được team hoặc cấu hình chịu trách nhiệm.
5. **Có thể kiểm thử:** có thể xác minh kết quả của module mà không cần hiểu mọi chi tiết nội bộ.
6. **Không che giấu quyết định quan trọng:** người gọi vẫn kiểm soát được các lựa chọn ảnh hưởng chi phí, bảo mật và khả năng sẵn sàng.

Không nên chia module chỉ theo loại resource, ví dụ một module chỉ chứa một resource VPC và một module khác chỉ chứa một resource subnet, nếu người dùng luôn phải gọi chúng cùng nhau và không có nhu cầu tái sử dụng độc lập.

## 3. Nhận diện module quá rộng hoặc quá nhỏ

Một module quá rộng có thể chứa mạng, database, compute, IAM, DNS và monitoring dù các thành phần có vòng đời khác nhau. Khi người dùng chỉ muốn thay đổi database, họ phải review một giao diện lớn và có thể kéo theo thay đổi ở các phần không liên quan.

Một module quá nhỏ lại có thể chỉ bọc một resource mà không thêm quy ước, tính nhất quán hay giao diện hữu ích. Người dùng phải truyền nhiều input giữa các module nhỏ và khó hiểu năng lực tổng thể.

| Dấu hiệu | Rủi ro | Hướng điều chỉnh |
|---|---|---|
| Module có nhiều trách nhiệm không liên quan | Thay đổi một năng lực ảnh hưởng phần khác | Tách theo trách nhiệm và vòng đời |
| Input quá nhiều và liên tục tăng | Giao diện khó hiểu, nhiều chi tiết nội bộ bị lộ | Xem lại ranh giới hoặc nhóm input thành object |
| Module chỉ bọc một resource đơn giản | Tăng lớp trừu tượng mà không có giá trị | Khai báo trực tiếp resource ở root nếu phù hợp |
| Các module luôn được gọi theo một cụm cố định | Người dùng phải tự kết nối nhiều chi tiết | Cân nhắc một module cấp cao hơn có giao diện rõ |
| Module phụ thuộc ngầm vào biến môi trường hoặc credential cục bộ | Khó tái sử dụng và khó kiểm thử | Đưa phụ thuộc thành input hoặc provider configuration rõ ràng |

Mục tiêu không phải giảm số dòng HCL bằng mọi giá. Mục tiêu là đặt các thay đổi cùng trách nhiệm vào một ranh giới dễ hiểu và để các năng lực độc lập có thể phát triển riêng.

## 4. Thiết kế giao diện input và output

Input variables là giao diện mà module yêu cầu từ module gọi. Output values là giao diện công bố kết quả cho module gọi hoặc người vận hành.

Một giao diện tốt nên:

- Chỉ nhận những thông tin cần thiết để thực hiện trách nhiệm của module.
- Dùng kiểu dữ liệu cụ thể như string, number, bool, list, map và object.
- Có description giải thích ý nghĩa và đơn vị hoặc định dạng khi cần.
- Dùng default cho lựa chọn thực sự có giá trị mặc định an toàn.
- Kiểm tra dữ liệu bằng validation khi có thể.
- Chỉ công bố output có giá trị sử dụng ở bên ngoài module.

Ví dụ input cho module mạng:

~~~hcl
variable "name" {
  description = "Logical name used for network resource tags"
  type        = string
}

variable "vpc_cidr" {
  description = "IPv4 CIDR block for the VPC"
  type        = string
}

variable "subnets" {
  description = "Subnet definitions keyed by stable logical names"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

variable "tags" {
  description = "Common tags applied to network resources"
  type        = map(string)
  default     = {}
}
~~~

Input subnets là map of objects. Mỗi khóa định danh một subnet, còn object mô tả CIDR và availability zone. Cách biểu diễn này giúp người gọi thêm hoặc bỏ một subnet mà không phải tạo thêm input variable riêng cho từng subnet.

Output nên công bố kết quả có ý nghĩa:

~~~hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.this.id
}

output "vpc_cidr" {
  description = "IPv4 CIDR block of the VPC"
  value       = aws_vpc.this.cidr_block
}

output "subnet_ids" {
  description = "Subnet IDs keyed by the input subnet names"
  value = {
    for name, subnet in aws_subnet.this :
    name => subnet.id
  }
}
~~~

Không cần xuất mọi thuộc tính của mọi resource. Output là hợp đồng sử dụng của module; công bố quá nhiều chi tiết nội bộ làm tăng chi phí duy trì tương thích khi cấu trúc bên trong thay đổi.

## 5. Ví dụ: xây dựng module network

Ví dụ này xây dựng một năng lực mạng nhỏ gồm một VPC và nhiều subnet. Module dùng map để tạo subnet theo khóa ổn định, nhận provider từ root module và xuất ID để các thành phần khác sử dụng.

### 5.1. Cấu trúc thư mục

~~~text
terraform/
├── main.tf
├── variables.tf
├── versions.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── versions.tf
~~~

### 5.2. Provider requirement của child module

File modules/network/versions.tf:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0"
    }
  }
}
~~~

Child module khai báo provider source và phiên bản tối thiểu mà nó cần. Module không tạo provider configuration riêng; cấu hình kết nối AWS sẽ được root module cung cấp.

### 5.3. Input variables

File modules/network/variables.tf:

~~~hcl
variable "name" {
  description = "Logical name for the network"
  type        = string

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "The network name must not be empty."
  }
}

variable "vpc_cidr" {
  description = "IPv4 CIDR block for the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "The VPC CIDR must be a valid IPv4 CIDR block."
  }
}

variable "subnets" {
  description = "Subnet definitions keyed by stable logical names"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  validation {
    condition     = length(var.subnets) > 0
    error_message = "At least one subnet must be provided."
  }

  validation {
    condition = alltrue([
      for subnet in values(var.subnets) :
      can(cidrnetmask(subnet.cidr_block))
    ])
    error_message = "Every subnet must have a valid IPv4 CIDR block."
  }
}

variable "tags" {
  description = "Common tags applied to the VPC and subnets"
  type        = map(string)
  default     = {}
}
~~~

Validation giúp phát hiện input rỗng hoặc CIDR sai trước khi Terraform thực hiện thay đổi. Các kiểm tra này chưa chứng minh CIDR của subnet nằm trong VPC hoặc không chồng lấn; những điều kiện liên quan nhiều giá trị cần được kiểm tra thêm theo yêu cầu mạng.

### 5.4. Resource implementation

File modules/network/main.tf:

~~~hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = merge(var.tags, {
    Name = var.name
  })
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(var.tags, {
    Name = format("%s-%s", var.name, each.key)
  })
}
~~~

Resource VPC được tạo một lần. Các subnet được tạo theo từng khóa của map. Tham chiếu VPC ID tạo dependency ngầm để Terraform tạo VPC trước subnet.

### 5.5. Outputs

File modules/network/outputs.tf:

~~~hcl
output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.this.id
}

output "vpc_cidr" {
  description = "CIDR block of the created VPC"
  value       = aws_vpc.this.cidr_block
}

output "subnet_ids" {
  description = "Subnet IDs keyed by the input subnet names"
  value = {
    for name, subnet in aws_subnet.this :
    name => subnet.id
  }
}
~~~

Output subnet_ids giữ nguyên khóa logic từ input. Root module có thể tham chiếu subnet theo tên mà không cần biết chi tiết resource bên trong module.

## 6. Gọi module từ root module

Root module chịu trách nhiệm chọn môi trường, cấu hình provider, backend và cách kết hợp các năng lực. Ví dụ:

File versions.tf:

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
~~~

File variables.tf:

~~~hcl
variable "aws_region" {
  description = "AWS region for this deployment"
  type        = string
  default     = "ap-southeast-1"
}
~~~

File main.tf:

~~~hcl
provider "aws" {
  region = var.aws_region
}

module "network" {
  source = "./modules/network"

  name     = "payments-staging"
  vpc_cidr = "10.110.0.0/16"

  subnets = {
    application_a = {
      cidr_block        = "10.110.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    application_b = {
      cidr_block        = "10.110.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }

  tags = {
    Project     = "payments"
    Environment = "staging"
    ManagedBy   = "Terraform"
  }
}

output "network_vpc_id" {
  value = module.network.vpc_id
}

output "application_subnet_ids" {
  value = module.network.subnet_ids
}
~~~

Root module gọi module network qua source là đường dẫn cục bộ. Các input xác định cấu hình của năng lực mạng; output được công bố ở root để người vận hành hoặc module khác sử dụng.

Provider configuration được đặt ở root module. Điều này giúp cùng một module network có thể tái sử dụng với region, account hoặc cấu hình xác thực khác mà không cần sửa mã nguồn module.

## 7. Giữ provider ownership rõ ràng

Một module tái sử dụng nên khai báo provider requirement trong khối required_providers, nhưng thường không nên tự cấu hình credential hoặc endpoint của provider bên trong child module.

Root module thường quản lý:

- Region, project, subscription hoặc account.
- Credential và cơ chế xác thực.
- Endpoint hoặc các thiết lập kết nối theo môi trường.
- Provider alias khi cần nhiều cấu hình của cùng provider.

Child module nhận provider configuration theo cơ chế kế thừa mặc định hoặc qua đối số providers của module. Nếu child module cần nhiều cấu hình của cùng provider, nó khai báo alias cần thiết trong configuration_aliases.

Việc giữ provider configuration ở root giúp module không phụ thuộc vào một tài khoản hay vùng cụ thể và cho phép người gọi kiểm soát rõ nơi tài nguyên sẽ được tạo.

## 8. Thiết kế dependency giữa các module

Module nên trao đổi dữ liệu qua input và output. Khi một module cần ID do module khác tạo, root module truyền output đó vào input của module nhận.

Ví dụ:

~~~hcl
module "network" {
  source = "./modules/network"

  name     = "payments"
  vpc_cidr = "10.120.0.0/16"

  subnets = var.subnets
}

module "application_security" {
  source = "./modules/application-security"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.subnet_ids
}
~~~

Tham chiếu output tạo dependency ngầm giữa các module. Terraform biết module application_security cần dữ liệu từ module network và sẽ sắp xếp các thao tác liên quan theo đồ thị.

Hãy tránh tạo dependency vòng giữa module. Nếu network module cần input từ application module trong khi application module lại cần output từ network module, cần xem lại ranh giới hoặc tách một phần dữ liệu thành input được xác định trước.

Không dùng depends_on ở cấp module như một cách thay thế cho việc thiết kế giao diện dữ liệu. Chỉ thêm dependency tường minh khi có quan hệ hành vi thực sự mà tham chiếu input/output không thể thể hiện.

## 9. Quyết định dữ liệu nào nên là input

Một module nên nhận dữ liệu mà người gọi cần quyết định, thay vì tự giả định môi trường hoặc tự tra cứu các thông tin không có trong hợp đồng.

Thường nên là input:

- Tên logic và CIDR.
- Kích thước instance hoặc loại dịch vụ.
- Danh sách subnet hoặc vùng triển khai.
- Tag chung và nhãn môi trường.
- Bật/tắt một tính năng có ảnh hưởng đến kiến trúc.
- ID của tài nguyên dùng chung do module khác sở hữu.

Không nên buộc người gọi truyền những giá trị có thể suy ra an toàn từ bên trong module nếu chúng không phải quyết định của môi trường. Ngược lại, không nên hard-code giá trị ảnh hưởng đến bảo mật, chi phí hoặc vùng triển khai nếu người gọi cần kiểm soát.

Khi có nhiều input liên quan, dùng object có kiểu cụ thể có thể làm giao diện rõ ràng hơn. Tuy nhiên, object quá lớn với nhiều thuộc tính tùy chọn có thể trở thành một cấu hình tổng hợp khó hiểu. Hãy nhóm theo khái niệm có ý nghĩa và mô tả rõ trường nào bắt buộc.

## 10. Chọn output có giá trị sử dụng

Output nên cung cấp những thông tin mà người gọi cần để kết nối năng lực này với năng lực khác. Ví dụ:

- VPC ID để tạo security group hoặc subnet bổ sung.
- Map subnet ID theo khóa logic.
- DNS name của load balancer.
- Endpoint hoặc identifier của database.
- Role ARN hoặc resource ID cần tích hợp.

Không nên xuất toàn bộ thuộc tính resource chỉ vì provider có sẵn. Output quá rộng tạo giao diện phụ thuộc vào chi tiết triển khai và khiến việc thay đổi nội bộ khó khăn.

Nếu output có dữ liệu nhạy cảm, khai báo thuộc tính **sensitive = true** phù hợp. Endpoint của database không nhất thiết là bí mật, nhưng có thể là thông tin nội bộ cần hạn chế hiển thị. Nếu output thực sự chứa secret hoặc thông tin nhạy cảm, cần đánh dấu sensitive và vẫn bảo vệ state, plan artifact và quyền truy cập backend. Sensitive chủ yếu che dữ liệu trong các đầu ra hiển thị được hỗ trợ; nó không tự mã hóa hay loại dữ liệu khỏi state.

## 11. Chọn nguồn module và quản lý phiên bản

Module có thể được gọi từ nhiều nguồn:

- Đường dẫn cục bộ trong repository.
- Terraform Registry.
- Git repository.
- Các nguồn module được Terraform hỗ trợ khác.

Ví dụ đường dẫn cục bộ:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Ví dụ module từ Registry:

~~~hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"
}
~~~

Ví dụ Git source có ref:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/terraform-modules.git//network?ref=v1.4.0"
}
~~~

Với module Registry, có thể dùng thuộc tính version để giới hạn phiên bản. Với Git source, nên pin tag hoặc commit ref đã được kiểm thử thay vì theo một nhánh thay đổi liên tục.

Quy trình quản lý phiên bản nên:

1. Ghi rõ thay đổi giao diện input/output.
2. Xác định thay đổi có tương thích ngược hay không.
3. Dùng versioning nhất quán, chẳng hạn Semantic Versioning nếu tổ chức áp dụng.
4. Kiểm thử module với các cấu hình đại diện.
5. Ghi chú thay đổi và yêu cầu nâng cấp.
6. Cập nhật module consumer có kiểm soát.

Thay đổi xóa input, đổi kiểu dữ liệu hoặc đổi ý nghĩa output có thể là breaking change. Không phát hành như một bản cập nhật tương thích nếu consumer hiện tại cần sửa cấu hình.

## 12. Tổ chức mã nguồn trong module

Terraform tự nạp các file .tf trong cùng thư mục module; việc chia file chủ yếu phục vụ khả năng đọc và bảo trì.

Một cách tổ chức phổ biến:

| File | Nội dung |
|---|---|
| versions.tf | required_version và required_providers |
| main.tf | Resource và module chính |
| variables.tf | Input variables |
| outputs.tf | Output values |
| locals.tf | Giá trị tính toán dùng chung |
| data.tf | Data sources |
| README.md | Mục đích, input/output và ví dụ sử dụng |

Không bắt buộc phải có đủ tất cả file. Với module nhỏ, một hoặc hai file có thể dễ đọc hơn. Hãy tổ chức theo nhóm trách nhiệm và tránh tạo nhiều file chỉ để chia từng resource nhỏ.

Module nên có README giải thích:

- Năng lực module cung cấp.
- Những điều module tạo và không tạo.
- Yêu cầu Terraform và provider.
- Input variables cùng default và validation.
- Outputs và ý nghĩa.
- Cách gọi module.
- Lưu ý về bảo mật, chi phí và replacement.

## 13. Kiểm thử module

Kiểm thử giúp xác nhận module nhận input, tạo cấu hình và công bố output đúng theo hợp đồng.

Các lớp kiểm tra có thể gồm:

1. **Format:** đảm bảo mã HCL có định dạng nhất quán.
2. **Validate:** kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình.
3. **Plan:** xem Terraform dự kiến tạo hoặc thay đổi những gì với input đại diện.
4. **Unit-style tests:** kiểm tra các điều kiện, output hoặc hành vi cấu hình bằng cơ chế test Terraform và provider mock khi phù hợp với phiên bản.
5. **Integration tests:** triển khai trong tài khoản hoặc môi trường thử nghiệm để xác minh hành vi thật của provider và dịch vụ.
6. **Regression tests:** chạy lại bộ kiểm tra khi thay đổi module hoặc provider version.

Các lệnh cơ bản:

~~~bash
terraform fmt -check
terraform init
terraform validate
terraform plan
~~~

Plan không chứng minh mọi thao tác sẽ thành công trên nền tảng đích. Nó không thay thế kiểm thử quyền API, quota, kết nối hoặc hành vi dịch vụ. Integration test cần có môi trường riêng và quy trình cleanup được kiểm soát.

Không nên viết test chỉ để lặp lại cấu trúc implementation. Test cần xác minh hợp đồng hoặc hành vi có ý nghĩa đối với người sử dụng module.

## 14. Tài liệu hóa và ví dụ sử dụng

Một module có thể đúng về HCL nhưng khó dùng nếu không giải thích input, output và giả định kiến trúc. README nên có ví dụ ngắn nhưng hoàn chỉnh, thể hiện cách gọi module và cách sử dụng output.

Ví dụ:

~~~hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

module "network" {
  source = "./modules/network"

  name     = "orders-production"
  vpc_cidr = "10.130.0.0/16"

  subnets = {
    service_a = {
      cidr_block        = "10.130.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    service_b = {
      cidr_block        = "10.130.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}
~~~

Tài liệu cần nói rõ ví dụ tạo tài nguyên thật nếu được apply, các giá trị mẫu có cần thay đổi không và những quyền provider cần có. Không để người dùng hiểu nhầm rằng chạy validate hoặc plan đã tạo ra hạ tầng.

## 15. Quản lý thay đổi module và state

Địa chỉ resource bên trong module bao gồm đường dẫn module instance. Ví dụ:

~~~text
module.network.aws_vpc.this
module.network.aws_subnet.this["service_a"]
~~~

Đổi tên module call, đổi tên resource hoặc đổi khóa for_each có thể làm thay đổi địa chỉ trong state. Nếu mục tiêu chỉ là tái cấu trúc mà vẫn quản lý cùng đối tượng, cần dùng moved block phù hợp và kiểm tra plan.

Ví dụ đổi địa chỉ module:

~~~hcl
moved {
  from = module.network
  to   = module.application_network
}
~~~

Moved block cho Terraform biết module instance được chuyển địa chỉ. Cần xác nhận phiên bản Terraform hỗ trợ cú pháp và địa chỉ nguồn/đích đúng với cấu hình thực tế.

Khi nâng cấp module, review các thay đổi resource address, input, output và provider requirement. Không áp dụng một bản module mới chỉ vì version đã tăng; cần xem plan để biết tác động đến tài nguyên đang quản lý.

## 16. Các lỗi thường gặp khi phát triển module

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Module có quá nhiều trách nhiệm | Khó hiểu, khó nâng cấp và phạm vi thay đổi lớn | Tách theo năng lực và vòng đời |
| Module quá nhỏ, chỉ bọc một resource đơn giản | Tăng độ phức tạp khi kết hợp | Để resource ở root nếu không có giá trị tái sử dụng |
| Hard-code region hoặc credential trong child module | Khó tái sử dụng và khó bảo mật | Đưa provider configuration lên root module |
| Input không có type hoặc description | Người gọi khó biết dữ liệu hợp lệ | Khai báo type, validation và mô tả |
| Output công bố quá nhiều chi tiết nội bộ | Consumer phụ thuộc vào implementation | Chỉ xuất dữ liệu thuộc hợp đồng module |
| Dùng khóa for_each không ổn định | Địa chỉ state thay đổi và có thể gây replacement | Chọn khóa logic ổn định |
| Module source không pin phiên bản | Cùng cấu hình có thể tải mã khác nhau theo thời điểm | Pin version hoặc Git ref |
| Dependency vòng giữa module | Terraform không thể lập thứ tự thực thi | Thiết kế lại input/output và ranh giới |
| Dùng depends_on quá rộng | Giảm song song và che giấu dependency thực | Ưu tiên tham chiếu output/input chính xác |
| Không có ví dụ và tài liệu | Người dùng gọi module sai hoặc thiếu input | Viết README và ví dụ đại diện |
| Không review plan sau nâng cấp | Có thể bỏ sót destroy/replacement | Kiểm tra plan ở từng consumer |

## 17. Quy trình thiết kế một module mới

Có thể áp dụng trình tự sau khi phát triển module:

1. Xác định năng lực hạ tầng và người sở hữu.
2. Liệt kê resource nằm trong phạm vi và những phần không thuộc phạm vi.
3. Xác định các quyết định mà người gọi cần kiểm soát.
4. Thiết kế input với type, description, default và validation phù hợp.
5. Xác định output tối thiểu mà consumer cần.
6. Khai báo provider requirement và để root module cung cấp provider configuration.
7. Triển khai resource và dependency bên trong module.
8. Viết ví dụ sử dụng và tài liệu input/output.
9. Chạy format, validate, plan và các test phù hợp trong môi trường an toàn.
10. Review địa chỉ state và tác động nâng cấp trước khi phát hành module.

## 18. Kết luận

Module Terraform nên đại diện cho một năng lực hạ tầng có trách nhiệm, vòng đời và giao diện rõ ràng. Input variables xác định những quyết định mà người gọi cung cấp; output values công bố kết quả cần thiết; provider configuration thường thuộc root module; các module kết hợp với nhau qua tham chiếu input/output để Terraform suy ra dependency.

Hãy chọn ranh giới theo năng lực thay vì gom hoặc chia resource một cách máy móc. Dùng kiểu dữ liệu cụ thể, giữ output gọn, quản lý source và version có chủ đích, viết tài liệu và kiểm thử theo hợp đồng. Cách thiết kế này giúp module tái sử dụng được giữa nhiều môi trường, dễ review và có thể phát triển mà không làm người dùng phụ thuộc quá sâu vào chi tiết triển khai bên trong.
