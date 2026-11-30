# Mô hình hóa mạng, subnet, tuyến đường và vùng triển khai bằng resource

## 1. Từ sơ đồ mạng đến Terraform resources

Hạ tầng mạng quyết định tài nguyên nào có thể giao tiếp với nhau, lưu lượng đi theo tuyến nào và dịch vụ được triển khai ở phạm vi địa lý nào. Khi mô hình hóa bằng Terraform, mỗi thành phần mạng được biểu diễn bằng resource hoặc data source của provider: virtual network, subnet, route table, route, gateway, network interface, security rule và các liên kết giữa chúng.

Một cấu hình mạng tốt phải thể hiện được cả cấu trúc lẫn quan hệ phụ thuộc. Chỉ tạo VPC/VNet và subnet là chưa đủ; cần chỉ rõ subnet thuộc vùng triển khai nào, route table nào áp dụng, gateway nào được sử dụng và chính sách truy cập nào bảo vệ lưu lượng.

Trong bài này, ví dụ cụ thể dùng AWS VPC để minh họa tên resource. Các khái niệm tương tự có ở Azure Virtual Network, subnet, route table và Network Security Group; Google Cloud VPC network, subnet và route. Tên resource, semantics và giới hạn phụ thuộc provider nên phải đối chiếu tài liệu của provider đang dùng.

## 2. Các thành phần mạng cơ bản

| Thành phần | Vai trò | Ví dụ AWS Terraform resource |
| --- | --- | --- |
| Virtual network | Ranh giới mạng logic trong một phạm vi cloud | `aws_vpc` |
| Subnet | Phân đoạn địa chỉ IP trong một vùng triển khai | `aws_subnet` |
| Route table | Tập luật chọn next hop cho lưu lượng | `aws_route_table` |
| Route | Một tuyến tới CIDR hoặc prefix cụ thể | `aws_route` |
| Route table association | Gắn subnet với route table | `aws_route_table_association` |
| Internet gateway | Kết nối VPC với Internet theo route và policy | `aws_internet_gateway` |
| NAT gateway | Cho phép subnet private khởi tạo kết nối ra ngoài theo thiết kế | `aws_nat_gateway` |
| Security group | Tường lửa trạng thái gắn với network interface/resource | `aws_security_group` |
| Network ACL | Bộ lọc stateless ở cấp subnet | `aws_network_acl` |
| VPC endpoint | Kết nối tới dịch vụ được hỗ trợ mà không cần đi qua Internet gateway/NAT theo đường công cộng | `aws_vpc_endpoint` |

Không phải provider nào cũng dùng cùng mô hình. Khi thiết kế module dùng chung, nên giữ interface theo khái niệm mạng và tách implementation theo provider nếu semantics khác nhau đáng kể.

## 3. Thiết kế sơ đồ trước khi viết HCL

Trước khi tạo resource, xác định luồng dữ liệu và ranh giới mạng. Một sơ đồ tham khảo cho workload có subnet public và private ở hai Availability Zone:

```mermaid
flowchart TB
  Internet((Internet)) --> IGW[Internet Gateway]
  IGW --> PublicRT[Public Route Table]
  PublicRT --> PubA[Public Subnet AZ-A]
  PublicRT --> PubB[Public Subnet AZ-B]
  PubA --> NAT_A[NAT Gateway AZ-A]
  PubB --> NAT_B[NAT Gateway AZ-B]
  NAT_A --> PrivateRT_A[Private Route Table AZ-A]
  NAT_B --> PrivateRT_B[Private Route Table AZ-B]
  PrivateRT_A --> PrivA[Private Subnet AZ-A]
  PrivateRT_B --> PrivB[Private Subnet AZ-B]
  PrivA --> AppA[Application AZ-A]
  PrivB --> AppB[Application AZ-B]
```

Sơ đồ chỉ là một mẫu. Không phải mọi hệ thống đều cần NAT Gateway cho từng AZ; lựa chọn phụ thuộc yêu cầu sẵn sàng, chi phí, lưu lượng và kiến trúc egress. Điều quan trọng là subnet private không nhận default route trực tiếp tới Internet gateway nếu mục tiêu là không cho workload nhận kết nối Internet trực tiếp.

Hãy xác định tối thiểu:

- CIDR của virtual network và cách chia subnet.
- Số vùng triển khai cần dùng và cách chọn vùng.
- Subnet nào public, private hoặc isolated.
- Route table và next hop cho từng loại subnet.
- Luồng ingress/egress cần thiết.
- Quy tắc firewall/security group/NACL.
- Kết nối tới mạng khác như peering, VPN, transit gateway hoặc private endpoint.
- Cách quản lý DNS, IPv6 và địa chỉ IP nếu workload yêu cầu.

## 4. Quy hoạch CIDR và địa chỉ IP

CIDR xác định một dải địa chỉ IP bằng prefix length. Ví dụ `10.40.0.0/16` là một dải IPv4 lớn có thể chia thành nhiều subnet nhỏ hơn như `/20`, `/24` hoặc `/26`.

Ví dụ phân chia một VPC:

| Phạm vi | CIDR ví dụ | Mục đích |
| --- | --- | --- |
| VPC | `10.40.0.0/16` | Không gian địa chỉ tổng |
| Public subnet AZ-A | `10.40.0.0/24` | Load balancer/NAT hoặc thành phần public được phê duyệt |
| Public subnet AZ-B | `10.40.1.0/24` | Thành phần public ở AZ khác |
| Private app AZ-A | `10.40.16.0/20` | Application workload |
| Private app AZ-B | `10.40.32.0/20` | Application workload |
| Isolated data AZ-A | `10.40.64.0/24` | Database hoặc dịch vụ không cần egress Internet |
| Isolated data AZ-B | `10.40.65.0/24` | Data workload ở AZ khác |

Các dải trên chỉ minh họa. Cần kiểm tra không trùng với on-premises, VPN, peered VPC/VNet, mạng container hoặc CIDR của tổ chức. Nếu có kế hoạch kết nối nhiều môi trường, hãy dành trước không gian địa chỉ để tránh phải đổi CIDR sau khi workload đã chạy.

Một số lưu ý:

- Prefix nhỏ hơn (ví dụ `/16`) chứa nhiều địa chỉ hơn prefix lớn hơn (ví dụ `/24`).
- Không dùng cùng CIDR cho hai mạng cần định tuyến trực tiếp với nhau.
- Chừa dải cho subnet mở rộng, endpoint và dịch vụ quản trị.
- Xác định rõ IPv4, IPv6 hoặc dual stack ngay từ đầu.
- Một số cloud provider giữ lại một số địa chỉ trong mỗi subnet; số IP khả dụng có thể ít hơn tổng số địa chỉ của CIDR.

## 5. Khai báo provider và virtual network

Ví dụ tối thiểu với AWS provider:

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

variable "aws_region" {
  description = "Region triển khai mạng"
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR IPv4 của VPC"
  type        = string
  default     = "10.40.0.0/16"
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "platform-main"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Ví dụ giả định biến `environment` được khai báo ở nơi khác trong root module. Trong bài thực tế, khai báo đầy đủ input variable, validation và default theo contract của module.

Virtual network là resource nền tảng mà subnet, gateway và route table sẽ tham chiếu. Dùng reference `aws_vpc.main.id` thay vì hardcode VPC ID để Terraform tạo dependency graph.

## 6. Chọn Availability Zone có chủ đích

Subnet thường được đặt trong một Availability Zone (AZ) cụ thể. Nên chọn AZ từ dữ liệu provider thay vì giả định mọi account có cùng tập AZ hoặc cùng mapping tên AZ.

Ví dụ lấy danh sách AZ đang khả dụng:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  selected_azs = slice(
    data.aws_availability_zones.available.names,
    0,
    min(2, length(data.aws_availability_zones.available.names))
  )
}
```

Ví dụ chọn tối đa hai AZ. Với môi trường production, nên kiểm tra trước số AZ tối thiểu và fail rõ ràng nếu không đủ thay vì âm thầm triển khai ít AZ hơn thiết kế.

Tên AZ như `us-east-1a` có thể ánh xạ tới physical zone khác nhau giữa các account. Khi cần đồng nhất vị trí vật lý giữa nhiều account, xem xét AZ ID theo khả năng provider và thiết kế chia sẻ mạng.

## 7. Tạo subnet theo map cấu hình

Với nhiều subnet, dùng `for_each` để khai báo theo key ổn định thay vì lặp resource block thủ công:

```hcl
variable "subnets" {
  description = "Danh sách subnet theo tên logic"
  type = map(object({
    cidr_block        = string
    availability_zone = string
    public            = bool
  }))
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id                  = aws_vpc.main.id
  cidr_block              = each.value.cidr_block
  availability_zone       = each.value.availability_zone
  map_public_ip_on_launch = each.value.public

  tags = {
    Name = each.key
    Tier = each.value.public ? "public" : "private"
  }
}
```

Ví dụ đầu vào:

```hcl
subnets = {
  public_a = {
    cidr_block        = "10.40.0.0/24"
    availability_zone = "ap-southeast-1a"
    public            = true
  }
  private_app_a = {
    cidr_block        = "10.40.16.0/20"
    availability_zone = "ap-southeast-1a"
    public            = false
  }
}
```

`for_each` tạo địa chỉ resource theo key như `aws_subnet.this["public_a"]`. Key ổn định giúp thay đổi thứ tự map không làm thay đổi địa chỉ instance như cách phụ thuộc vào index của `count`.

Không suy luận subnet public chỉ từ `map_public_ip_on_launch`. Một subnet chỉ có đường ra Internet khi route table và gateway được cấu hình phù hợp; việc tự cấp public IP không thay thế route hoặc security policy.

## 8. Gắn subnet với route table

Route table quyết định next hop cho các gói tin đi từ subnet. Một subnet có route table chính mặc định của VPC nếu không có association riêng. Trong kiến trúc rõ ràng, nên tạo route table riêng cho nhóm subnet có chính sách định tuyến khác nhau.

Ví dụ tạo route table cho public subnet:

```hcl
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "platform-public"
  }
}

resource "aws_route_table_association" "public" {
  for_each = {
    for name, subnet in var.subnets : name => subnet
    if subnet.public
  }

  subnet_id      = aws_subnet.this[each.key].id
  route_table_id = aws_route_table.public.id
}
```

Association dùng `for_each` để gắn đúng subnet có `public = true`. Subnet private cần route table riêng hoặc association tương ứng với mô hình egress của hệ thống.

Không gắn cùng một subnet vào nhiều route table. Với AWS, một subnet có một route table association trực tiếp tại một thời điểm; route table có thể phục vụ nhiều subnet nếu chúng có cùng chính sách định tuyến.

## 9. Internet gateway và public route

Public subnet thường cần default route tới Internet gateway. Trước hết tạo gateway và gắn vào VPC:

```hcl
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "platform-igw"
  }
}

resource "aws_route" "public_internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.main.id
}
```

Tham chiếu `aws_internet_gateway.main.id` tạo dependency ngầm giữa route và gateway. Terraform hiểu route cần gateway được tạo trước.

Route tới `0.0.0.0/0` chỉ là một thành phần của đường đi. Muốn tài nguyên nhận kết nối Internet, còn cần địa chỉ công cộng hoặc cơ chế ánh xạ phù hợp, security group/NACL cho phép, dịch vụ lắng nghe và các điều kiện mạng khác.

Không tạo public route cho mọi subnet theo mặc định. Chỉ subnet cần public ingress/egress mới nên được gắn với route table có default route Internet gateway.

## 10. NAT gateway cho subnet private

Subnet private thường cần khởi tạo kết nối ra Internet để tải package hoặc gọi API công cộng, nhưng không cần nhận kết nối trực tiếp từ Internet. NAT gateway có thể cung cấp đường egress theo kiến trúc cloud.

Ví dụ một NAT gateway trong public subnet:

```hcl
resource "aws_eip" "nat_a" {
  domain = "vpc"
}

resource "aws_nat_gateway" "az_a" {
  allocation_id = aws_eip.nat_a.id
  subnet_id     = aws_subnet.this["public_a"].id

  depends_on = [aws_internet_gateway.main]
}

resource "aws_route_table" "private_a" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route" "private_a_egress" {
  route_table_id         = aws_route_table.private_a.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.az_a.id
}
```

Trong ví dụ, `depends_on` làm rõ NAT gateway cần Internet gateway attachment hoàn tất trước khi tạo. Dependency qua reference đã thể hiện quan hệ với EIP và subnet; dependency bổ sung chỉ nên dùng khi có quan hệ thực thi không thể biểu diễn qua attribute reference.

NAT gateway có chi phí theo giờ và dữ liệu xử lý. Nếu một NAT gateway phục vụ nhiều AZ, lưu lượng có thể đi chéo AZ, tăng chi phí và tạo phụ thuộc liên vùng. Production thường cân nhắc NAT gateway theo AZ để tăng khả năng chịu lỗi và giữ lưu lượng cùng vùng, nhưng phải so sánh với chi phí và yêu cầu sẵn sàng.

## 11. Route table cho private và isolated subnet

Không phải subnet private nào cũng cần default route qua NAT. Có thể chia thành:

- **Private application subnet:** workload không nhận Internet inbound nhưng cần egress có kiểm soát qua NAT, proxy hoặc firewall.
- **Isolated data subnet:** database hoặc hệ thống dữ liệu không cần route Internet; chỉ nhận kết nối từ subnet/app được cho phép.
- **Private service subnet:** truy cập dịch vụ cloud qua VPC endpoint/private endpoint thay vì egress Internet công cộng.

Ví dụ route table isolated chỉ giữ các route nội bộ mặc định của VPC:

```hcl
resource "aws_route_table" "isolated_data" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "platform-isolated-data"
  }
}

resource "aws_route_table_association" "isolated_data" {
  for_each = {
    for name, subnet in var.subnets : name => subnet
    if startswith(name, "isolated_data_")
  }

  subnet_id      = aws_subnet.this[each.key].id
  route_table_id = aws_route_table.isolated_data.id
}
```

Ví dụ dùng prefix trong key để minh họa. Với module dùng chung, nên khai báo thuộc tính `tier` hoặc `route_table_group` rõ ràng thay vì dựa vào quy tắc tên.

## 12. Security group và Network ACL

Route table xác định đường đi; security group và Network ACL quyết định lưu lượng nào được phép qua ranh giới bảo vệ.

| Đặc điểm | Security group | Network ACL |
| --- | --- | --- |
| Phạm vi | Gắn với network interface/resource | Áp dụng ở subnet |
| Trạng thái | Stateful | Stateless |
| Quy tắc | Allow rules; phản hồi được cho phép theo trạng thái kết nối | Inbound và outbound rules riêng, có thứ tự |
| Dùng cho | Kiểm soát truy cập theo workload | Lớp lọc subnet bổ sung |
| Quản trị | Thường gắn với ứng dụng/nhóm resource | Thường gắn với phân vùng mạng |

Ví dụ security group chỉ nhận HTTPS từ một CIDR nội bộ:

```hcl
resource "aws_security_group" "app" {
  name        = "platform-app"
  description = "Allow HTTPS from approved internal range"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS from internal network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.40.0.0/16"]
  }

  egress {
    description = "Restricted application egress"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.40.0.0/16"]
  }
}
```

Ví dụ chỉ minh họa một chính sách hẹp; ứng dụng thực tế có thể cần DNS, database port, endpoint hoặc egress tới dịch vụ khác. Tránh quy tắc `0.0.0.0/0` cho mọi port nếu không có lý do và approval rõ ràng.

Với Network ACL, nhớ rằng rule stateless cần cho phép cả chiều đi và chiều về, bao gồm ephemeral port phù hợp. Không dùng NACL thay thế security group; hai lớp có vai trò và semantics khác nhau.

## 13. Dùng VPC endpoint/private endpoint

Endpoint có thể giúp workload truy cập dịch vụ cloud qua mạng riêng, giảm phụ thuộc NAT/Internet gateway và giới hạn đường truyền. Với AWS, có gateway endpoint và interface endpoint cho các dịch vụ được hỗ trợ.

Ví dụ gateway endpoint cho S3:

```hcl
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.${var.aws_region}.s3"
  vpc_endpoint_type = "Gateway"

  route_table_ids = [
    aws_route_table.private_a.id,
  ]
}
```

Endpoint policy và resource policy của dịch vụ vẫn cần được cấu hình phù hợp. Endpoint không tự động cấp quyền truy cập dữ liệu; IAM và policy dịch vụ vẫn quyết định principal nào được phép thao tác.

Với interface endpoint, cần chọn subnet, security group và DNS settings phù hợp. Chi phí theo giờ/traffic và giới hạn dịch vụ cần được cân nhắc khi thiết kế.

## 14. Biểu diễn nhiều vùng triển khai bằng for_each

Khi module cần tạo subnet ở nhiều AZ, dùng map cấu hình để liên kết CIDR với AZ và loại subnet:

```hcl
variable "network_subnets" {
  type = map(object({
    cidr_block = string
    az_name    = string
    tier       = string
  }))

  validation {
    condition = alltrue([
      for subnet in values(var.network_subnets) :
      contains(["public", "private", "isolated"], subnet.tier)
    ])
    error_message = "tier phải là public, private hoặc isolated."
  }
}

resource "aws_subnet" "network" {
  for_each = var.network_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.az_name

  tags = {
    Name = each.key
    Tier = each.value.tier
  }
}
```

Ví dụ này dùng `for_each` để tạo địa chỉ ổn định như `aws_subnet.network["private_app_a"]`. Validation kiểm soát giá trị tier, nhưng chưa thay thế kiểm tra CIDR overlap hoặc AZ có thực sự tồn tại; các điều kiện đó cần được kiểm tra bằng công cụ hoặc data source phù hợp.

Nếu cần trải subnet theo AZ, có thể tạo route table và association bằng comprehension dựa trên `tier`. Hãy giữ key logic ổn định để thay đổi CIDR hoặc AZ không làm Terraform hiểu nhầm đó là một resource khác nếu không cần thiết.

## 15. Dependency graph và thứ tự tạo mạng

Terraform xây dựng dependency graph từ các tham chiếu giữa resource. Ví dụ:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.16.0/20"
}

resource "aws_route_table" "app" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route_table_association" "app" {
  subnet_id      = aws_subnet.app.id
  route_table_id = aws_route_table.app.id
}
```

Terraform biết subnet và route table phụ thuộc VPC; association phụ thuộc cả subnet lẫn route table. Không cần thêm `depends_on` nếu các tham chiếu đã thể hiện đầy đủ dependency.

Chỉ dùng `depends_on` khi có quan hệ phụ thuộc thực tế mà Terraform không thể suy ra từ expression, ví dụ một resource cần chờ một attachment hoặc policy hoàn tất dù không dùng output trực tiếp của nó. Thêm `depends_on` rộng có thể làm graph kém song song, plan khó hiểu và tạo thứ tự không cần thiết.

## 16. Nhiều region hoặc nhiều cloud account

Khi triển khai mạng ở nhiều region hoặc account, provider alias giúp xác định rõ nơi resource được tạo:

```hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

resource "aws_vpc" "primary" {
  cidr_block = "10.50.0.0/16"
}

resource "aws_vpc" "secondary" {
  provider   = aws.secondary
  cidr_block = "10.60.0.0/16"
}
```

Provider alias chọn cấu hình provider, không tự tạo account isolation. Nếu dùng nhiều account, credential và assume role cần được cấu hình rõ ràng; không dựa vào tên region hoặc workspace để bảo đảm quyền.

Với module con, truyền provider alias qua `providers` map và khai báo `configuration_aliases` trong module nếu module cần nhận alias. Tài liệu hóa rõ region/account mà mỗi module instance sử dụng.

## 17. Kiểm tra đầu vào CIDR và vùng triển khai

Input validation giúp chặn một số lỗi trước khi gọi API:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR IPv4 của VPC"

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr phải là CIDR IPv4 hợp lệ."
  }
}

variable "availability_zones" {
  type        = set(string)
  description = "Các AZ dùng để triển khai"

  validation {
    condition     = length(var.availability_zones) >= 2
    error_message = "Cần ít nhất hai AZ cho cấu hình đa vùng."
  }
}
```

Validation trên kiểm tra cú pháp CIDR và số lượng AZ đầu vào. Nó không chứng minh các subnet không overlap, không vượt CIDR cha hoặc AZ tồn tại trong account/region. Cần kiểm tra thêm trong thiết kế module, test hoặc policy phù hợp.

## 18. Thay đổi mạng và lifecycle

Thay đổi CIDR, route, gateway hoặc subnet có thể tác động trực tiếp tới kết nối. Một số thuộc tính không thể đổi tại chỗ và có thể buộc replacement resource. Trước khi apply, đọc plan để xác định:

- Resource nào được tạo, cập nhật, thay thế hoặc hủy.
- Subnet nào có thể bị thay thế và workload đang chạy trong đó.
- Route nào thay đổi default path hoặc next hop.
- Gateway nào bị gỡ và dịch vụ nào phụ thuộc.
- Security rule nào mở rộng hoặc thu hẹp luồng truy cập.
- Có nguy cơ gián đoạn kết nối, đổi IP hoặc mất đường quản trị không.

Không xem thay đổi CIDR như một chỉnh sửa văn bản đơn giản. Migration mạng thường cần tạo subnet mới, chuyển workload, cập nhật route/DNS/firewall, xác minh traffic rồi mới gỡ subnet cũ.

Với resource cần giữ lại trong quá trình migration, dùng quy trình rollout có giai đoạn và state phù hợp. Không thêm `create_before_destroy` một cách máy móc nếu hai resource không thể cùng tồn tại do CIDR, tên hoặc giới hạn cloud.

## 19. Kiểm tra sau triển khai

Sau khi apply, xác minh cả Terraform state và hành vi mạng thực tế:

- Subnet nằm trong đúng VPC/VNet và AZ.
- CIDR không trùng và số IP khả dụng đáp ứng nhu cầu.
- Route table association đúng subnet.
- Default route trỏ tới gateway/next hop dự kiến.
- NAT/endpoint hoạt động theo chính sách egress.
- Security group/NACL/firewall cho phép đúng luồng.
- DNS resolution và IPv6 hoạt động nếu được cấu hình.
- Workload ở các AZ có thể giao tiếp theo thiết kế.
- Không có đường public access ngoài ý muốn.
- Cloud audit log và flow log được bật theo yêu cầu.

`terraform plan` có thể phát hiện một số drift trên resource đang được state quản lý, nhưng không thay thế kiểm tra kết nối end-to-end, cloud flow logs hoặc inventory toàn account. Nên kết hợp test connectivity, policy checks và quan sát traffic sau triển khai.

## 20. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| CIDR subnet overlap | Không tạo được subnet hoặc không định tuyến đúng | Quy hoạch CIDR tổng thể và kiểm tra overlap trước apply |
| Giả định AZ name giống nhau giữa account | Workload không nằm cùng physical zone mong muốn | Dùng AZ ID khi cần đồng nhất liên account |
| Chỉ bật public IP để gọi subnet là public | Không có route hoặc gateway phù hợp | Kiểm tra cả route table, gateway và policy |
| Gắn default route Internet cho mọi subnet | Tăng bề mặt tấn công và egress không kiểm soát | Chia public/private/isolated route table |
| Một NAT gateway phục vụ mọi AZ mà không đánh giá | Cross-AZ traffic, chi phí và phụ thuộc AZ | Đánh giá NAT theo AZ, chi phí và yêu cầu sẵn sàng |
| Dùng `depends_on` khắp nơi | Graph tuần tự hóa không cần thiết | Dùng reference trực tiếp, thêm explicit dependency chỉ khi cần |
| Dùng count index cho mạng thay đổi thường xuyên | Đổi thứ tự có thể thay đổi địa chỉ resource | Dùng `for_each` với key ổn định |
| Chỉ dựa vào NACL | Bỏ sót security policy ở workload và chiều phản hồi | Kết hợp security group và NACL theo vai trò |
| Cho rằng VPC endpoint tự cấp quyền | Request vẫn bị IAM/resource policy từ chối hoặc mở sai quyền | Review endpoint policy, IAM và policy dịch vụ |
| Thay CIDR trực tiếp trong production | Có thể buộc replacement và gián đoạn | Lập kế hoạch migration theo giai đoạn |

## 21. Checklist thiết kế mạng bằng Terraform

- [ ] CIDR VPC/VNet không overlap với các mạng cần kết nối.
- [ ] Có sơ đồ subnet, tier, AZ/region và luồng traffic.
- [ ] Public, private và isolated subnet có mục đích rõ ràng.
- [ ] Mỗi subnet được gắn đúng route table.
- [ ] Gateway và next hop phù hợp với luồng ingress/egress.
- [ ] NAT/endpoint được lựa chọn theo chi phí, độ sẵn sàng và yêu cầu mạng.
- [ ] Security group, NACL/firewall và IAM policy được review.
- [ ] `for_each` key ổn định và input validation có ý nghĩa.
- [ ] Provider alias chỉ rõ region/account khi triển khai nhiều nơi.
- [ ] Dependency graph dựa vào resource references; `depends_on` chỉ dùng khi cần.
- [ ] Plan được review về replacement, destroy và thay đổi đường mạng.
- [ ] Có test kết nối và kiểm tra cloud thực tế sau apply.
- [ ] Có logging/flow monitoring và owner cho từng vùng mạng.
- [ ] Có phương án migration/rollback khi thay đổi CIDR hoặc route.

## 22. Kết luận

Terraform mô hình hóa hạ tầng mạng bằng các resource có quan hệ rõ ràng: virtual network, subnet, route table, route, gateway, endpoint và security control. Hãy bắt đầu từ sơ đồ mạng và quy hoạch CIDR, sau đó biểu diễn subnet theo AZ/tier bằng input có cấu trúc và `for_each` với key ổn định. Route table và gateway phải phản ánh đúng đường ingress/egress; security group và NACL bảo vệ lưu lượng theo phạm vi khác nhau.

Resource reference giúp Terraform tự xây dependency graph, còn `depends_on` chỉ nên bổ sung khi quan hệ thực thi không thể suy ra từ thuộc tính. Khi triển khai nhiều region/account, dùng provider alias và identity có phạm vi rõ ràng. Trước khi apply, review tác động replacement/destroy và thay đổi đường mạng; sau apply, xác minh route, security, DNS và connectivity thực tế. Mô hình hóa đúng các quan hệ này giúp hạ tầng mạng có thể tái lập, mở rộng và thay đổi có kiểm soát.
