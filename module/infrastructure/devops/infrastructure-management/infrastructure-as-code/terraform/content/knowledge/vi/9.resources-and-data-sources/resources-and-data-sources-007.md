# Kết hợp nhiều resource để mô tả một thành phần hạ tầng

Terraform mô tả hạ tầng bằng các block khai báo. Một thành phần hạ tầng thực tế thường gồm nhiều tài nguyên có quan hệ với nhau: máy chủ cần subnet và security group; subnet thuộc về một VPC; đường đi ra Internet cần internet gateway, route table và association. Khi kết hợp các resource thành một cấu hình thống nhất, Terraform có thể xây dựng đồ thị phụ thuộc, xác định thứ tự tạo và cập nhật tài nguyên, rồi trình bày thay đổi trong kế hoạch triển khai.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, resource là đơn vị khai báo và quản lý tài nguyên trên nền tảng đích. Bài thuộc chương **Tài nguyên và nguồn dữ liệu**, tập trung vào cách ghép nhiều resource để mô tả một thành phần hạ tầng hoàn chỉnh, cách thể hiện quan hệ giữa chúng và cách kiểm tra kế hoạch trước khi áp dụng.

## 1. Từ tài nguyên đơn lẻ đến thành phần hạ tầng

Một resource block mô tả một đối tượng mà provider có thể tạo, đọc, cập nhật hoặc xóa. Ví dụ, trên AWS, `aws_vpc` mô tả mạng ảo, `aws_subnet` mô tả subnet, `aws_security_group` mô tả nhóm quy tắc mạng và `aws_instance` mô tả máy ảo EC2.

Một máy chủ ứng dụng có thể cần các thành phần sau:

| Thành phần | Resource minh họa | Vai trò |
|---|---|---|
| Mạng ảo | `aws_vpc` | Tạo phạm vi mạng riêng |
| Subnet | `aws_subnet` | Đặt tài nguyên vào một vùng địa chỉ và Availability Zone |
| Internet gateway | `aws_internet_gateway` | Kết nối VPC với Internet |
| Route table | `aws_route_table`, `aws_route` | Xác định đường đi của lưu lượng mạng |
| Route association | `aws_route_table_association` | Gắn route table với subnet |
| Security group | `aws_security_group` và các rule | Kiểm soát lưu lượng vào và ra |
| Máy chủ | `aws_instance` | Chạy workload ứng dụng |

Các resource trên có thể được khai báo trong nhiều tệp `.tf` thuộc cùng một module. Terraform ghép chúng thành một cấu hình duy nhất; tên tệp như `network.tf`, `compute.tf` hay `security.tf` chỉ giúp tổ chức mã nguồn.

Một thành phần hạ tầng được mô tả tốt cần thể hiện rõ:

- Những tài nguyên nào thuộc thành phần đó.
- Mỗi tài nguyên phụ thuộc vào tài nguyên nào.
- Các giá trị định danh như VPC ID, subnet ID và security group ID được truyền ra sao.
- Những tham số nào cần người dùng cung cấp.
- Kết quả nào cần công bố cho module khác hoặc người vận hành.

## 2. Resource block và địa chỉ tài nguyên

Cú pháp cơ bản của một resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "sample-main-vpc"
  }
}
```

Trong đó:

- `resource` khai báo một tài nguyên được Terraform quản lý.
- `aws_vpc` là resource type do AWS provider cung cấp.
- `main` là tên định danh cục bộ trong module.
- Phần thân block chứa các thuộc tính cấu hình của tài nguyên.

Địa chỉ của resource trong root module là `aws_vpc.main`. Nếu resource nằm trong module con, địa chỉ đầy đủ có thể có dạng `module.network.aws_vpc.main`. Địa chỉ này giúp Terraform nhận diện đối tượng trong state và trong kế hoạch thay đổi.

Tên định danh cục bộ nên mô tả vai trò, ví dụ `main`, `public`, `web`, `logs`. Không nên đặt tên khó hiểu hoặc trùng lặp trong cùng module. Resource type phụ thuộc provider; cùng một khái niệm hạ tầng có thể có cách khai báo khác nhau giữa AWS, Azure, Google Cloud và các nền tảng khác.

## 3. Quan hệ giữa các resource tạo thành đồ thị phụ thuộc

Terraform phân tích các tham chiếu trong cấu hình để xây dựng dependency graph. Khi một resource dùng thuộc tính của resource khác, Terraform hiểu rằng tài nguyên được tham chiếu phải sẵn sàng trước khi hoàn tất thao tác phụ thuộc.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.public_subnet_cidr
}
```

`aws_subnet.public` tham chiếu `aws_vpc.main.id`, vì vậy Terraform biết subnet phụ thuộc vào VPC. Không cần tự chỉ định thứ tự tạo bằng số thứ tự tệp hay thứ tự block trong mã.

Đồ thị phụ thuộc của thành phần mạng mẫu có thể hình dung như sau:

```mermaid
flowchart TD
    VPC["aws_vpc.main"]
    SUBNET["aws_subnet.public"]
    IGW["aws_internet_gateway.main"]
    RT["aws_route_table.public"]
    ROUTE["aws_route.default"]
    ASSOC["aws_route_table_association.public"]
    SG["aws_security_group.web"]
    RULE["Ingress / egress rules"]
    EC2["aws_instance.web"]

    VPC --> SUBNET
    VPC --> IGW
    VPC --> RT
    IGW --> ROUTE
    RT --> ROUTE
    SUBNET --> ASSOC
    RT --> ASSOC
    VPC --> SG
    SG --> RULE
    SUBNET --> EC2
    SG --> EC2
    ROUTE -. "phụ thuộc vận hành bổ sung" .-> EC2
    ASSOC -. "phụ thuộc vận hành bổ sung" .-> EC2
```

Các mũi tên thể hiện quan hệ cần thiết trong ví dụ. Một số phụ thuộc được thể hiện bằng tham chiếu thuộc tính; một số phụ thuộc vận hành có thể không xuất hiện trực tiếp trong biểu thức và cần được xem xét riêng.

### 3.1. Phụ thuộc ngầm định qua tham chiếu

Đây là cách ưu tiên để mô tả quan hệ. Ví dụ, subnet cần VPC ID:

```hcl
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.public_subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]
}
```

Tham chiếu `aws_vpc.main.id` tạo dependency edge từ VPC đến subnet. Terraform có thể tạo VPC trước, lấy ID rồi dùng ID đó khi tạo subnet.

Tham chiếu cũng giúp cấu hình linh hoạt. Nếu VPC được thay thế hoặc ID thay đổi, Terraform đánh giá lại các resource sử dụng ID đó và lập kế hoạch phù hợp.

### 3.2. Phụ thuộc tường minh bằng depends_on

Có trường hợp hai resource có quan hệ vận hành nhưng resource phụ thuộc không tham chiếu trực tiếp thuộc tính của resource còn lại. Khi đó, có thể dùng `depends_on` để khai báo phụ thuộc tường minh.

Ví dụ, máy chủ sử dụng subnet và security group bằng tham chiếu, nhưng không trực tiếp tham chiếu route table association. Nếu mục tiêu triển khai yêu cầu association hoàn tất trước khi tạo máy chủ, có thể khai báo:

```hcl
resource "aws_instance" "web" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  associate_public_ip_address = true

  depends_on = [
    aws_route.default,
    aws_route_table_association.public,
  ]
}
```

`depends_on` yêu cầu Terraform hoàn tất route và association trước khi thực hiện resource instance. Đây là các điều kiện vận hành của đường mạng nhưng không được biểu diễn bằng thuộc tính trực tiếp của instance. Chỉ thêm phụ thuộc tường minh khi có quan hệ thực sự mà Terraform không thể suy ra từ các tham chiếu. Dùng quá nhiều `depends_on` có thể làm đồ thị khó hiểu và hạn chế khả năng thực thi song song.

## 4. Phân biệt resource và data source khi ghép thành phần

Resource dùng để quản lý vòng đời của một đối tượng hạ tầng. Data source dùng để đọc thông tin từ đối tượng hoặc dịch vụ hiện có mà cấu hình cần tham khảo.

Ví dụ, một module có thể tạo VPC mới nhưng đọc danh sách Availability Zone đang khả dụng từ AWS:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}
```

Sau đó dùng kết quả để chọn Availability Zone cho subnet:

```hcl
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.public_subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]
}
```

Cú pháp tham chiếu data source là `data.<data_source_type>.<name>.<attribute>`. Data source không tạo hoặc sở hữu đối tượng được đọc; nó truy vấn thông tin cần thiết để cấu hình resource.

Một ví dụ khác là tra cứu AMI có sẵn theo bộ lọc thay vì viết cứng ID của image:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}
```

Resource máy chủ có thể dùng AMI ID do data source trả về:

```hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = var.instance_type
}
```

Bộ lọc trên minh họa cách tìm image Ubuntu 24.04 x86_64 do chủ sở hữu image chính thức phát hành. Kết quả phụ thuộc region, thời điểm truy vấn và image còn khả dụng hay không. Khi cần triển khai lặp lại với image bất biến, có thể truyền AMI ID đã được phê duyệt qua input variable hoặc kiểm soát kết quả tra cứu theo quy trình của nhóm.

Data source thường được đọc trong giai đoạn plan nếu các tham số truy vấn đã biết. Nếu truy vấn phụ thuộc vào giá trị chỉ có sau khi apply, Terraform có thể trì hoãn việc đọc đến giai đoạn apply. Dữ liệu đã đọc được ghi nhận trong state để Terraform sử dụng trong quá trình đánh giá.

## 5. Ví dụ tổng hợp: mạng công khai và máy chủ ứng dụng

Ví dụ dưới đây kết hợp nhiều resource thành một thành phần hạ tầng gồm VPC, public subnet, Internet Gateway, route table, security group và EC2 instance. Data source cung cấp Availability Zone và AMI. Ví dụ dùng AWS provider; cần có thông tin xác thực AWS phù hợp và quyền tạo các tài nguyên tương ứng.

### 5.1. Cấu trúc tệp

Có thể tổ chức module như sau:

```text
terraform-web/
├── versions.tf
├── providers.tf
├── variables.tf
├── data-sources.tf
├── locals.tf
├── network.tf
├── security.tf
├── compute.tf
└── outputs.tf
```

Terraform đọc các tệp `.tf` trong cùng một module như một cấu hình thống nhất. Việc tách tệp theo chức năng giúp người đọc tìm phần cấu hình dễ hơn, nhưng không tạo ra ranh giới thực thi riêng.

### 5.2. Khai báo Terraform và provider

Tệp `versions.tf`:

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

Tệp `providers.tf`:

```hcl
provider "aws" {
  region = var.region
}
```

Ràng buộc provider giúp nhóm kiểm soát dải phiên bản tương thích. Tệp `.terraform.lock.hcl` do `terraform init` tạo ra nên được commit để ghi nhận lựa chọn provider và checksum đã được xác nhận.

### 5.3. Khai báo input variables

Tệp `variables.tf`:

```hcl
variable "region" {
  type        = string
  description = "AWS region used by this example"
  default     = "ap-southeast-1"
}

variable "project_name" {
  type        = string
  description = "Short identifier used in resource names"
  default     = "sample-web"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the VPC"
  default     = "10.40.0.0/16"
}

variable "public_subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the public subnet"
  default     = "10.40.1.0/24"
}

variable "http_ingress_cidr" {
  type        = string
  description = "IPv4 CIDR range allowed to reach the web server over HTTP"

  validation {
    condition     = can(cidrnetmask(var.http_ingress_cidr))
    error_message = "http_ingress_cidr must be a valid IPv4 CIDR block."
  }
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}
```

`http_ingress_cidr` không có default để người triển khai phải chỉ định dải mạng được phép truy cập. Với môi trường thật, hãy chọn CIDR phù hợp với chính sách truy cập; không mở cổng quản trị cho toàn Internet.

### 5.4. Đọc dữ liệu nền tảng và chuẩn hóa tên, tag

Tệp `data-sources.tf`:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}
```

Tệp `locals.tf`:

```hcl
locals {
  name_prefix = format(
    "%s-%s",
    var.project_name,
    var.environment
  )

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Data source đọc thông tin nền tảng hiện có. Local value chuẩn hóa tên và tag để nhiều resource dùng chung. Hai thành phần này giúp tránh lặp lại biểu thức và giảm sự khác biệt giữa các resource thuộc cùng một thành phần hạ tầng.

### 5.5. Tạo VPC, subnet và đường ra Internet

Tệp `network.tf`:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.common_tags, {
    Name = format("%s-vpc", local.name_prefix)
  })
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true

  tags = merge(local.common_tags, {
    Name = format("%s-public-subnet", local.name_prefix)
  })
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = merge(local.common_tags, {
    Name = format("%s-igw", local.name_prefix)
  })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  tags = merge(local.common_tags, {
    Name = format("%s-public-rt", local.name_prefix)
  })
}

resource "aws_route" "default" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.main.id
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}
```

Quan hệ được thể hiện qua tham chiếu:

- Subnet, Internet Gateway và route table cùng tham chiếu `aws_vpc.main.id`, nên phụ thuộc VPC.
- Route tham chiếu route table ID và internet gateway ID, nên phụ thuộc cả hai.
- Association tham chiếu subnet ID và route table ID, nên Terraform tạo subnet và route table trước khi gắn association.

Route `0.0.0.0/0` gửi lưu lượng IPv4 không khớp route cụ thể nào qua Internet Gateway. Một subnet có route này thường được gọi là public subnet; việc gán public IP cho instance và quy tắc security group vẫn cần được cấu hình riêng.

### 5.6. Tạo security group và quy tắc lưu lượng

Tệp `security.tf`:

```hcl
resource "aws_security_group" "web" {
  name        = format("%s-web", local.name_prefix)
  description = "Allow approved HTTP ingress to the web instance"
  vpc_id      = aws_vpc.main.id

  tags = merge(local.common_tags, {
    Name = format("%s-web-sg", local.name_prefix)
  })
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  security_group_id = aws_security_group.web.id
  description       = "HTTP from the approved IPv4 range"
  cidr_ipv4         = var.http_ingress_cidr
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "outbound" {
  security_group_id = aws_security_group.web.id
  description       = "Outbound IPv4 traffic"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
```

Security group thuộc VPC và các rule tham chiếu security group ID. Quy tắc ingress chỉ cho phép HTTP trên cổng 80 từ CIDR được truyền vào. Quy tắc egress trong ví dụ cho phép lưu lượng IPv4 đi ra; môi trường thật có thể giới hạn đích và giao thức theo nhu cầu.

Tách từng rule thành resource riêng giúp quản lý từng quy tắc độc lập và tránh trộn lẫn nhiều cách quản lý rule cho cùng một security group. Không nên đồng thời khai báo các rule tương đương bằng nhiều cơ chế khác nhau nếu chúng có thể xung đột quyền sở hữu.

### 5.7. Tạo máy chủ và thể hiện phụ thuộc vận hành

Tệp `compute.tf`:

```hcl
resource "aws_instance" "web" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  associate_public_ip_address = true

  tags = merge(local.common_tags, {
    Name = format("%s-web", local.name_prefix)
  })

  depends_on = [
    aws_route_table_association.public
  ]
}
```

Instance tham chiếu AMI data source, subnet và security group, do đó Terraform suy ra các phụ thuộc tương ứng. `depends_on` bổ sung yêu cầu đợi route mặc định và route table association hoàn tất trước khi tạo instance, vì các điều kiện mạng này không được biểu diễn bằng thuộc tính trực tiếp của instance.

Ví dụ chưa cài ứng dụng hoặc cấu hình web server bên trong máy. Có thể bổ sung user data, image tùy chỉnh hoặc một resource triển khai khác tùy mục tiêu thực hành. Không nên coi việc tạo EC2 instance là đồng nghĩa ứng dụng đã sẵn sàng phục vụ.

### 5.8. Công bố thông tin cần thiết

Tệp `outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by this module"
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "ID of the public subnet"
  value       = aws_subnet.public.id
}

output "web_instance_id" {
  description = "ID of the web EC2 instance"
  value       = aws_instance.web.id
}

output "web_public_ip" {
  description = "Public IPv4 address assigned to the web instance"
  value       = aws_instance.web.public_ip
}
```

Output công bố các định danh và kết quả cần dùng sau triển khai. Nếu module này được gọi từ module cha, module cha có thể tham chiếu output bằng `module.<module_name>.<output_name>`. Không cần công bố mọi thuộc tính của mọi resource; chỉ nên đưa ra giao diện đầu ra phục vụ nhu cầu tích hợp.

## 6. Kiểm tra cấu hình và đọc dependency graph

Sau khi tạo các tệp, chạy các lệnh từ thư mục root module:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan -var="http_ingress_cidr=203.0.113.10/32"
```

CIDR `203.0.113.10/32` trong lệnh là địa chỉ dành cho tài liệu và minh họa; thay bằng địa chỉ hoặc dải mạng được phép truy cập trong môi trường thực tế. Không dùng địa chỉ ví dụ này như một nguồn truy cập thực.

Các lệnh có mục đích khác nhau:

| Lệnh | Mục đích |
|---|---|
| `terraform fmt -recursive` | Chuẩn hóa định dạng tệp cấu hình |
| `terraform init` | Khởi tạo thư mục làm việc và tải provider/module |
| `terraform validate` | Kiểm tra cấu trúc và tính hợp lệ của cấu hình |
| `terraform plan` | Tính toán và hiển thị thay đổi dự kiến |

Có thể xuất dependency graph bằng:

```shell
terraform graph
```

Lệnh trả về biểu diễn đồ thị ở định dạng DOT. Có thể lưu kết quả ra tệp và dùng công cụ hỗ trợ DOT để hiển thị. Khi đọc đồ thị, tập trung vào các quan hệ quan trọng: VPC trước subnet, gateway và route table; route table và gateway trước route; subnet và route table trước association; subnet và security group trước instance.

Một kế hoạch tốt cần được review để xác nhận:

- Tài nguyên nào sẽ được tạo, thay đổi tại chỗ hoặc thay thế.
- Những tài nguyên nào có thể bị xóa.
- CIDR, route, cổng mạng và quyền truy cập có đúng dự kiến không.
- Data source có chọn đúng Availability Zone và AMI không.
- Các giá trị output có đáp ứng nhu cầu tích hợp không.
- Không có thay đổi ngoài phạm vi thành phần đang triển khai.

Chỉ chạy `terraform apply` sau khi đã xem xét kế hoạch và có quyền thực hiện thay đổi. Với môi trường quan trọng, nên lưu plan, review theo quy trình nhóm và áp dụng đúng plan đã được phê duyệt.

## 7. Quản lý nhiều resource có kiểm soát

### 7.1. Dùng count hoặc for_each khi có nhiều tài nguyên cùng loại

Nếu cần tạo nhiều resource có cấu trúc tương tự, có thể dùng `for_each` hoặc `count` thay vì sao chép nhiều block. `for_each` phù hợp khi mỗi đối tượng có khóa định danh ổn định; `count` phù hợp khi số lượng là một chỉ số và vị trí phần tử có ý nghĩa phù hợp.

Ví dụ:

```hcl
variable "subnet_definitions" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  description = "Subnet definitions keyed by a stable subnet name"
}

resource "aws_subnet" "private" {
  for_each = var.subnet_definitions

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(local.common_tags, {
    Name = each.key
  })
}
```

Mỗi phần tử map tạo một instance resource có địa chỉ dạng `aws_subnet.private["app-a"]`. Dùng khóa ổn định giúp Terraform nhận diện đúng tài nguyên khi thêm hoặc bỏ một phần tử. Nếu thay đổi khóa, Terraform có thể xem đó là một instance khác và đề xuất thay thế địa chỉ resource tương ứng.

### 7.2. Tránh xung đột giữa các resource cùng quản lý một đối tượng

Mỗi tài nguyên thực tế nên có một địa chỉ quản lý rõ ràng trong state. Không khai báo hai resource độc lập cùng cố quản lý một đối tượng từ xa, vì state và thao tác cập nhật có thể xung đột.

Với AWS security group, cần chọn một cách quản lý rule nhất quán. Ví dụ này dùng resource rule độc lập `aws_vpc_security_group_ingress_rule` và `aws_vpc_security_group_egress_rule`; không thêm cùng quy tắc bằng inline `ingress` hoặc `egress` trong `aws_security_group`.

Khi cần nhập một tài nguyên đã tồn tại vào Terraform, hãy dùng quy trình import phù hợp thay vì tạo một resource block mới rồi kỳ vọng Terraform tự nhận diện tài nguyên đó. Import gắn đối tượng từ xa vào địa chỉ resource trong state; sau đó cần điều chỉnh cấu hình để phản ánh trạng thái mong muốn.

### 7.3. Thay đổi cấu trúc có thể dẫn tới thay thế tài nguyên

Không phải mọi thuộc tính đều có thể cập nhật tại chỗ. Một số thay đổi làm provider yêu cầu thay thế resource. Khi đó, plan thường hiển thị thao tác destroy/create hoặc create/destroy tùy thuộc quy tắc và lifecycle.

Trước khi áp dụng, hãy xem:

- Địa chỉ resource bị thay thế.
- Thuộc tính nào gây ra thay thế.
- Resource phụ thuộc nào cũng có thể bị ảnh hưởng.
- Khả năng mất dữ liệu hoặc gián đoạn dịch vụ.
- Cách bảo vệ dữ liệu và phương án khôi phục.

Không dùng `create_before_destroy` một cách máy móc. Lifecycle rule này có thể giúp giảm gián đoạn trong một số tình huống, nhưng không phải tài nguyên nào cũng cho phép tồn tại đồng thời hai đối tượng cùng tên hoặc cùng địa chỉ định danh.

## 8. Lỗi thường gặp khi kết hợp nhiều resource

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Resource không tìm thấy thuộc tính được tham chiếu | Sai resource type, tên định danh hoặc thuộc tính | Đối chiếu provider schema và địa chỉ resource |
| Subnet tạo thất bại | CIDR không thuộc VPC, bị chồng lấn hoặc Availability Zone không hợp lệ | Kiểm tra dải mạng, vùng khả dụng và region |
| Route không tạo được | Gateway hoặc route table không thuộc cùng VPC, hoặc tham chiếu sai ID | Kiểm tra quan hệ giữa VPC, gateway và route table |
| Instance không có kết nối dự kiến | Thiếu route, public IP, rule phù hợp hoặc association | Kiểm tra toàn bộ đường đi và security group |
| Terraform báo dependency cycle | Các resource tham chiếu lẫn nhau tạo vòng phụ thuộc | Tách cấu hình và loại bỏ tham chiếu vòng |
| Data source không tìm thấy kết quả | Bộ lọc không khớp hoặc dữ liệu không có trong region | Kiểm tra filter, owner, region và quyền đọc |
| Plan đề xuất thay thế nhiều tài nguyên | Thay đổi thuộc tính bất biến hoặc thay đổi địa chỉ resource | Đọc lý do replacement và đánh giá tác động dây chuyền |
| Nhiều block cùng quản lý một rule | Trộn inline rule và standalone rule | Chọn một cơ chế quản lý nhất quán |

Khi lỗi xuất hiện, đọc thông báo đầu tiên và lần theo dependency graph. Một resource thất bại có thể khiến nhiều resource phụ thuộc không thể tiếp tục, nhưng nguyên nhân gốc thường nằm ở tài nguyên nền tảng hoặc giá trị đầu vào trước đó.

## 9. Nguyên tắc thiết kế một thành phần hạ tầng

- Chia resource theo vai trò hạ tầng, ví dụ network, security và compute.
- Dùng tham chiếu thuộc tính để thể hiện phụ thuộc trực tiếp; chỉ dùng `depends_on` cho quan hệ ẩn thực sự cần thiết.
- Dùng data source để tra cứu thông tin có sẵn, resource để quản lý vòng đời đối tượng.
- Dùng local value để chuẩn hóa tên, tag và biểu thức dùng chung.
- Dùng input variable cho những quyết định mà người triển khai cần kiểm soát.
- Dùng output value để công bố định danh hoặc kết quả cần tích hợp.
- Giữ cách quản lý state nhất quán; không để nhiều resource cùng sở hữu một đối tượng từ xa.
- Review plan để phát hiện thay thế, xóa hoặc mở rộng quyền truy cập ngoài dự kiến.
- Kiểm tra cấu hình bằng `terraform fmt`, `terraform validate`, `terraform plan` và xem graph khi cần phân tích phụ thuộc.

## Checklist

- [ ] Đã xác định thành phần hạ tầng và liệt kê các resource cần có.
- [ ] Mỗi resource có tên định danh rõ nghĩa và duy nhất trong module.
- [ ] Các quan hệ giữa resource được thể hiện bằng tham chiếu thuộc tính.
- [ ] `depends_on` chỉ dùng cho phụ thuộc ẩn có lý do cụ thể.
- [ ] Data source được dùng để đọc dữ liệu có sẵn, không nhầm với resource tạo mới.
- [ ] Các CIDR, route, subnet và security group rule phù hợp thiết kế mạng.
- [ ] Không có hai resource cùng quản lý một đối tượng hoặc rule.
- [ ] Output chỉ công bố thông tin cần thiết cho module cha hoặc người vận hành.
- [ ] Dependency graph không có vòng phụ thuộc.
- [ ] Plan đã được review trước khi apply.

## Tài liệu tham khảo

- [Terraform Language: Resources](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Data Sources](https://developer.hashicorp.com/terraform/language/data-sources)
- [Terraform Language: Meta-Arguments — depends_on](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on)
- [Terraform CLI: graph](https://developer.hashicorp.com/terraform/cli/commands/graph)
- [AWS Provider: VPC](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/vpc)
- [AWS Provider: EC2 Instance](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
