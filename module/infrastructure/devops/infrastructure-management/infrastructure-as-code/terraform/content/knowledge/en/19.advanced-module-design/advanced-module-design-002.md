# Áp dụng dependency inversion bằng cách nhận dữ liệu thay vì tự tra cứu mọi thứ

## Dependency inversion trong thiết kế Terraform module

Dependency inversion là nguyên tắc thiết kế trong đó một thành phần không nên phụ thuộc cứng vào chi tiết triển khai của thành phần khác. Thay vì tự tìm kiếm môi trường, tự chọn tài nguyên nền hoặc tự suy đoán cách hệ thống bên ngoài được tổ chức, module nhận những giá trị cần thiết qua một giao diện đầu vào rõ ràng.

Trong Terraform, điều này có nghĩa một child module nên tập trung tạo và quản lý phần hạ tầng thuộc trách nhiệm của nó. Những quyết định về môi trường như chọn VPC nào, subnet nào, AMI nào, tài khoản nào hoặc dữ liệu nào được lấy từ hệ thống hiện hữu thường nên được thực hiện ở root module hoặc lớp composition. Root module truy vấn dữ liệu cần thiết rồi truyền các giá trị đã chọn cho child module qua input variables.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cách tổ chức này làm rõ ranh giới giữa nơi quyết định *dùng dữ liệu nào* và nơi thực hiện *tạo tài nguyên như thế nào*. Nó giúp module dễ tái sử dụng, dễ kiểm thử và ít phụ thuộc vào cách một môi trường cụ thể đặt tên hoặc tổ chức hạ tầng. Child module vẫn có thể dùng provider để quản lý tài nguyên; điều cần tránh là để module tự khám phá những phụ thuộc bên ngoài mà người gọi nên lựa chọn và cung cấp.

## Module tự tra cứu mọi thứ tạo ra coupling ẩn

Một child module có thể khai báo data source để tìm VPC mặc định, subnet theo tag, AMI mới nhất hoặc một tài nguyên hiện hữu. Cách này có thể chạy được, nhưng khiến hành vi module phụ thuộc vào bối cảnh provider, tài khoản, region, tag convention và dữ liệu đang tồn tại ở môi trường gọi.

Ví dụ, một module ứng dụng tự chọn default VPC và tìm subnet bên trong:

```hcl
data "aws_vpc" "selected" {
  default = true
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.selected.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_subnets.private.ids[0]
}
```

Module này không nhận VPC hoặc subnet từ caller. Nó tự quyết định rằng ứng dụng phải chạy trong default VPC và lấy subnet đầu tiên trong kết quả. Điều đó tạo ra một số vấn đề:

- Môi trường không có default VPC sẽ không dùng được module.
- Nếu có nhiều subnet private, module tự chọn phần tử đầu tiên mà caller không kiểm soát rõ ràng.
- Cùng một module có thể chọn hạ tầng khác nhau ở hai tài khoản hoặc region.
- Người review module call khó nhìn thấy VPC và subnet thực sự được sử dụng.
- Muốn kiểm thử module phải chuẩn bị tài khoản cloud và dữ liệu tìm kiếm phù hợp.
- Thay đổi tag hoặc cách tổ chức mạng bên ngoài có thể làm module thay đổi hành vi dù input của module không đổi.

Vấn đề cốt lõi là module đang phụ thuộc vào chi tiết môi trường bên ngoài thay vì một hợp đồng đầu vào được xác định rõ.

## Chuyển trách nhiệm tra cứu lên root module

Root module thường là nơi kết hợp các thành phần của một môi trường. Nó có thể nhận ID từ biến đầu vào, đọc tài nguyên hiện hữu bằng data source, gọi các child module khác hoặc lấy output từ một hệ thống đã triển khai. Sau đó, root module truyền các giá trị cần thiết cho child module.

Ví dụ, root module chịu trách nhiệm chọn VPC, subnet và AMI:

```hcl
variable "vpc_id" {
  description = "ID VPC đã được chọn cho ứng dụng."
  type        = string
}

variable "subnet_id" {
  description = "ID subnet đã được chọn cho ứng dụng."
  type        = string
}

variable "ami_name_pattern" {
  description = "Mẫu tên AMI được phép dùng cho ứng dụng."
  type        = string
}

data "aws_vpc" "application" {
  id = var.vpc_id
}

data "aws_subnet" "application" {
  id = var.subnet_id
}

data "aws_ami" "application" {
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }
}

module "application" {
  source = "./modules/application"

  vpc_id     = data.aws_vpc.application.id
  subnet_id  = data.aws_subnet.application.id
  ami_id     = data.aws_ami.application.id
  app_name   = "orders"
  app_port   = 8080
}
```

Root module thể hiện rõ cách chọn tài nguyên cho môi trường. Các data source xác minh và đọc đối tượng được chỉ định; module call cho thấy những giá trị nào được truyền xuống module ứng dụng. Khi chuyển sang staging hoặc production, root module có thể cung cấp các ID hoặc quy tắc chọn khác mà không cần sửa logic triển khai bên trong child module.

## Thiết kế child module dựa trên input contract

Child module nhận những giá trị nó thực sự cần để tạo tài nguyên. Ví dụ `modules/application/variables.tf`:

```hcl
variable "vpc_id" {
  description = "VPC chứa security group của ứng dụng."
  type        = string
}

variable "subnet_id" {
  description = "Subnet nơi triển khai instance ứng dụng."
  type        = string
}

variable "ami_id" {
  description = "AMI đã được root module chọn và xác minh."
  type        = string
}

variable "app_name" {
  description = "Tên logic của ứng dụng."
  type        = string
}

variable "app_port" {
  description = "Cổng ứng dụng nhận lưu lượng."
  type        = number

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port phải nằm trong khoảng 1 đến 65535."
  }
}

variable "instance_type" {
  description = "Loại EC2 instance dùng cho ứng dụng."
  type        = string
  default     = "t3.micro"
}
```

Trong `modules/application/main.tf`:

```hcl
resource "aws_security_group" "application" {
  name        = "${var.app_name}-application"
  description = "Security group cho ${var.app_name}"
  vpc_id      = var.vpc_id

  ingress {
    description = "Luu luong ung dung"
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.application.id]

  tags = {
    Name = var.app_name
  }
}
```

Trong `modules/application/outputs.tf`:

```hcl
output "instance_id" {
  description = "ID instance của ứng dụng."
  value       = aws_instance.application.id
}

output "private_ip" {
  description = "Địa chỉ IP riêng của ứng dụng."
  value       = aws_instance.application.private_ip
}
```

Module không cần biết VPC được tìm theo tag, truyền từ file `.tfvars`, hay được tạo bởi một module network khác. Nó chỉ cần `vpc_id`, `subnet_id` và `ami_id` đúng theo hợp đồng. Cách này không làm module hoàn toàn độc lập với AWS; module vẫn dùng AWS resource và provider. Nó tách trách nhiệm chọn dữ liệu môi trường khỏi trách nhiệm triển khai ứng dụng.

## Root module là composition layer

Root module có thể kết hợp data source, resource nền và child module theo một luồng dữ liệu rõ ràng. Ví dụ, thay vì tra cứu VPC hiện hữu, root module có thể gọi module network để tạo mạng rồi truyền output sang module application:

```hcl
module "network" {
  source = "./modules/network"

  name     = "production"
  vpc_cidr = "10.230.0.0/16"

  private_subnets = {
    application = {
      cidr_block        = "10.230.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
  }
}

module "application" {
  source = "./modules/application"

  vpc_id    = module.network.vpc_id
  subnet_id = module.network.private_subnet_ids["application"]
  ami_id    = var.application_ami_id
  app_name  = "orders"
  app_port  = 8080
}
```

Ở đây, root module quyết định kết hợp network và application. Child module `application` nhận output của `network` qua input variables. Terraform suy ra phụ thuộc từ các tham chiếu `module.network.*`; vì vậy, network được tạo trước khi các resource ứng dụng cần ID của nó được xử lý.

Luồng dữ liệu một chiều này dễ hiểu và tránh việc module application tự tìm VPC hoặc module network phải biết chi tiết về ứng dụng.

## Dependency inversion làm rõ dependency graph

Khi một module nhận ID hoặc thuộc tính qua input, tham chiếu ở module call thể hiện rõ nguồn dữ liệu và tạo dependency edge trong Terraform graph.

```mermaid
flowchart TD
  ROOT[Root module / composition layer]
  LOOKUP[Data sources hoặc network module]
  INPUT[Input variables của application module]
  RES[Application resources]
  OUT[Application outputs]
  ROOT --> LOOKUP
  LOOKUP --> INPUT
  INPUT --> RES
  RES --> OUT
  OUT --> ROOT
```

Đồ thị này thể hiện hướng phụ thuộc: root module giải quyết dữ liệu môi trường, truyền dữ liệu vào module, module tạo resource và công bố kết quả. Child module không cần tự tìm các thành phần do caller sở hữu.

Nếu module tự tra cứu data source bên trong, quan hệ phụ thuộc có thể khó thấy ở module call. Người review phải mở mã module để biết nó chọn VPC nào, dùng tag nào hoặc truy vấn tài nguyên nào. Input contract đưa những quyết định đó ra nơi gọi, giúp plan và code review dễ theo dõi hơn.

Không cần thêm `depends_on` chỉ để thay thế các tham chiếu dữ liệu đã có. Khi module input tham chiếu output của module khác hoặc thuộc tính của resource, Terraform tự suy ra phụ thuộc. Chỉ dùng `depends_on` khi có một phụ thuộc thực tế không thể biểu diễn qua giá trị đầu vào/đầu ra.

## Provider configuration cũng là một dependency cần được quản lý rõ

Provider configuration quyết định tài khoản, region, endpoint và danh tính dùng để thao tác. Root module thường là nơi khai báo provider và cung cấp credential qua profile, environment, workload identity hoặc role. Child module khai báo provider requirement nhưng nên dùng provider configuration do root module truyền hoặc kế thừa.

Ví dụ root module:

```hcl
terraform {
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

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws
  }

  vpc_id    = data.aws_vpc.application.id
  subnet_id = data.aws_subnet.application.id
  ami_id    = data.aws_ami.application.id
  app_name  = "orders"
  app_port  = 8080
}
```

Child module cần khai báo provider source và version requirement trong `required_providers`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
```

Child module không nên chứa access key, secret key hoặc tự chọn profile người dùng. Việc xác thực thuộc môi trường chạy và provider configuration ở root module. Khi cần nhiều tài khoản hoặc region, root module có thể cấu hình provider alias rồi truyền alias phù hợp qua đối số `providers`.

Dependency inversion ở đây không có nghĩa module không dùng provider. Module vẫn phụ thuộc vào provider để quản lý resource, nhưng không nên tự quyết định danh tính hoặc môi trường mà caller cần chọn.

## Khi nào data source bên trong module vẫn hợp lý?

Dependency inversion không phải quy tắc cấm mọi data source trong child module. Một số truy vấn thực sự thuộc implementation của module và không phải quyết định của caller.

Data source bên trong module có thể hợp lý khi:

- Nó đọc metadata nền tảng cố định cần cho implementation, không lựa chọn tài nguyên do caller sở hữu.
- Truy vấn là một phần rõ ràng của hợp đồng module và người gọi hiểu hành vi đó.
- Module nhận tham số chọn lọc cần thiết, chẳng hạn ID hoặc tên logic, thay vì tự quét toàn bộ môi trường.
- Kết quả truy vấn không làm module phụ thuộc ngầm vào tag convention hoặc default resource không được công bố.

Ví dụ, module có thể cần đọc thông tin partition hoặc một thuộc tính vùng từ provider nếu đó là chi tiết nội bộ không cần người gọi cung cấp. Nhưng nếu module cần chọn một subnet hiện có để đặt workload, quyết định subnet nào nên thường nằm ở root module và được truyền vào.

Một câu hỏi hữu ích là: *Nếu caller muốn dùng một VPC khác, họ có thể chỉ đổi input mà không phải sửa module không?* Nếu câu trả lời là không vì module tự truy vấn hoặc tự chọn tài nguyên, interface có thể chưa thể hiện đúng dependency.

## Thiết kế input contract tốt

Một input contract tốt cung cấp đủ dữ liệu để module làm việc mà không buộc người gọi biết chi tiết nội bộ. Có thể áp dụng các nguyên tắc sau:

### Nhận đúng dữ liệu cần dùng

Nếu resource cần subnet ID, nhận `subnet_id`; nếu cần nhiều subnet, nhận `list(string)` hoặc `set(string)` với mô tả rõ ý nghĩa. Tránh nhận một object lớn chứa toàn bộ cấu hình môi trường khi module chỉ dùng một vài thuộc tính.

### Chọn kiểu và validation phù hợp

Khai báo `type`, `description`, `validation` và default khi có ý nghĩa. Validation nên kiểm tra điều kiện mà module có thể xác định từ input, chẳng hạn định dạng tên hoặc cổng hợp lệ. Không dùng validation để giả định mọi thuộc tính bên ngoài có thể xác minh trước plan.

### Không truyền credential như dữ liệu nghiệp vụ

Không yêu cầu caller truyền access key hoặc secret key qua input variable để module tự xác thực nếu provider có thể dùng credential chain hoặc provider configuration được truyền. `sensitive = true` chỉ che một số đầu ra; nó không thay thế cơ chế xác thực an toàn.

### Giữ input ổn định và có ý nghĩa

Tên `subnet_id`, `vpc_id`, `ami_id` thể hiện rõ module cần gì. Tránh input mơ hồ như `target`, `context` hoặc một số lượng lớn cờ boolean khiến người gọi phải biết nhiều chi tiết implementation.

### Công bố output ở mức cần thiết

Output nên trả về kết quả mà caller cần để kết hợp với module khác, ví dụ instance ID, endpoint hoặc map ID. Không xuất toàn bộ resource object nếu điều đó khiến caller phụ thuộc vào schema provider và implementation nội bộ.

## Dependency inversion với dữ liệu từ một state khác

Trong hệ thống lớn, network có thể được quản lý bởi root configuration riêng và application được quản lý ở một root configuration khác. Khi đó, lớp composition có thể lấy các giá trị đã công bố từ một giao diện chia sẻ được kiểm soát rồi truyền vào application module.

Nếu dùng `terraform_remote_state`, nên đặt data source đó ở root module tích hợp thay vì nhúng nó vào một module ứng dụng dùng chung:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source = "./modules/application"

  vpc_id    = data.terraform_remote_state.network.outputs.vpc_id
  subnet_id = data.terraform_remote_state.network.outputs.private_subnet_ids["application"]
  ami_id    = var.application_ami_id
  app_name  = "orders"
  app_port  = 8080
}
```

Module application chỉ nhận ID cần thiết. Nó không cần biết backend, bucket, key hoặc cách network state được tổ chức. Root module tích hợp chịu trách nhiệm truy cập state và ánh xạ output sang input.

`terraform_remote_state` cần quyền đọc state backend và có thể làm lộ các output đã công bố; người có quyền đọc state thường có thể truy cập nhiều dữ liệu hơn các output được dùng trong biểu thức. Chỉ dùng khi quyền backend được kiểm soát và không có giao diện chia sẻ hẹp hơn phù hợp. Không coi output remote state là một ranh giới bảo mật.

## Kiểm thử module dễ hơn khi phụ thuộc được truyền vào

Khi module nhận dữ liệu qua input, có thể kiểm thử với các giá trị đầu vào khác nhau mà không phải phụ thuộc vào một cấu trúc tài khoản cụ thể. Ví dụ, có thể dùng các ID và AMI đã được chuẩn bị trong môi trường kiểm thử, thay đổi instance type hoặc tên ứng dụng và quan sát plan.

Điều này hỗ trợ:

- Kiểm tra validation của input với giá trị hợp lệ và không hợp lệ.
- So sánh plan của module với các bộ input đại diện.
- Tái sử dụng cùng module ở dev, staging và production với các ID khác nhau.
- Phát hiện input bắt buộc bị thiếu trước khi apply.
- Review module call để thấy rõ dependency giữa network và application.

Các lệnh kiểm tra thường dùng trong quy trình phát triển:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
```

Plan vẫn cần được review trong root module vì module call có thể nhận dữ liệu sai dù module tự thân hợp lệ. Việc truyền `subnet_id` đúng kiểu string không chứng minh subnet thuộc đúng VPC hoặc đúng môi trường; root module cần chịu trách nhiệm chọn và xác minh quan hệ đó.

## Dấu hiệu module vẫn còn phụ thuộc ẩn

Sau khi thiết kế input contract, hãy rà soát xem module còn tự khám phá môi trường ở những vị trí quan trọng không:

- Có data source nào tự tìm default VPC, subnet, security group hoặc AMI mà caller không thể lựa chọn không?
- Có giá trị nào phụ thuộc region, account hoặc workspace mặc định nhưng không xuất hiện trong interface không?
- Có module nào tự đọc remote state của một hệ thống cụ thể khiến nó không thể dùng ở nơi khác không?
- Có credential hoặc provider profile nào bị nhúng trong module không?
- Có input nào chỉ là một cờ boolean để đổi hoàn toàn cách module tìm tài nguyên không?
- Có output nào cần thiết nhưng chưa được công bố khiến caller phải truy cập trực tiếp chi tiết resource nội bộ không?

Nếu có, hãy xác định đó là quyết định của caller hay implementation của module. Đưa quyết định môi trường lên root module; giữ trong child module những chi tiết thực sự thuộc trách nhiệm của nó.

## Những nhầm lẫn thường gặp

**Dependency inversion nghĩa là module không được dùng data source.** Không đúng. Module có thể dùng data source cho chi tiết implementation; cần tránh tự khám phá những phụ thuộc môi trường mà caller nên lựa chọn.

**Truyền ID vào module làm module hoàn toàn độc lập với provider.** Không nhất thiết. Module vẫn có thể dùng AWS resource và AWS provider. Việc truyền ID chỉ tách trách nhiệm lựa chọn tài nguyên khỏi trách nhiệm triển khai.

**Child module phải tự cấu hình credential.** Provider configuration và xác thực thường do root module hoặc môi trường chạy cung cấp. Child module khai báo provider requirement và dùng provider được truyền/kế thừa.

**Dùng input variable là đủ để bảo đảm dữ liệu đúng.** Input type và validation kiểm tra được một số điều kiện, nhưng caller vẫn phải chọn đúng tài nguyên và xác minh quan hệ giữa chúng. Ví dụ, subnet ID hợp lệ về kiểu chưa chắc thuộc VPC mà ứng dụng dự kiến.

**Thêm depends_on để thay thế input/output rõ ràng.** `depends_on` chỉ bổ sung thứ tự phụ thuộc; nó không thay thế dữ liệu cần truyền. Hãy dùng tham chiếu giá trị thực tế để Terraform tự suy ra dependency graph.

**Đưa terraform_remote_state vào mọi module để tiện dùng.** Cách này buộc module phụ thuộc vào backend và cấu trúc state cụ thể, đồng thời có thể mở rộng quyền đọc dữ liệu. Đặt việc tích hợp state ở root module và truyền các output cần thiết xuống module con.

## Quy trình áp dụng

Khi phát triển hoặc refactor một module, có thể thực hiện theo trình tự:

1. Liệt kê các resource module cần tạo và các tài nguyên bên ngoài nó cần sử dụng.
2. Phân loại từng phụ thuộc: module sở hữu, caller sở hữu hay hệ thống khác cung cấp.
3. Đưa việc lựa chọn và tra cứu tài nguyên caller sở hữu lên root module hoặc composition layer.
4. Thiết kế input variables chỉ chứa dữ liệu module thực sự cần.
5. Truyền provider configuration phù hợp từ root module; không truyền credential như input nghiệp vụ.
6. Công bố outputs đủ để caller kết hợp các thành phần tiếp theo.
7. Kiểm tra dependency graph được tạo từ các tham chiếu input/output và loại bỏ `depends_on` không cần thiết.
8. Chạy fmt, validate và plan với các bộ input đại diện; review địa chỉ, resource và hành động thay đổi.
9. Nếu refactor resource hiện có, kiểm tra địa chỉ state và dùng `moved` block hoặc quy trình migration phù hợp để tránh tạo/xóa ngoài ý muốn.

## Kết luận

Áp dụng dependency inversion trong Terraform bằng cách để root module hoặc composition layer lựa chọn và tra cứu dữ liệu môi trường, sau đó truyền những giá trị cần thiết vào child module qua input variables. Child module tập trung tạo resource theo hợp đồng đó và công bố kết quả qua outputs. Cách làm này giảm coupling với default resource, tag convention, tài khoản và backend cụ thể; làm rõ dependency graph và giúp kiểm thử module dễ hơn. Module vẫn có thể dùng provider và data source cho chi tiết nội bộ thực sự thuộc trách nhiệm của nó, nhưng các quyết định về tài nguyên do caller sở hữu nên được thể hiện rõ tại nơi gọi. Khi kết hợp input contract có kiểu, provider configuration được truyền đúng và plan review, cấu hình Terraform dễ tái sử dụng và vận hành có kiểm soát hơn.
