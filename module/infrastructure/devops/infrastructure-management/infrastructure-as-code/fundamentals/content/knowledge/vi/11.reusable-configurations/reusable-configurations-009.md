# Ví dụ tách mạng dùng chung khỏi thành phần triển khai dịch vụ

Trong một nền tảng có nhiều dịch vụ, các thành phần mạng như VPC, subnet, route table và kết nối dùng chung thường có vòng đời khác với ứng dụng. Nếu mỗi dịch vụ tự tạo một mạng riêng, cấu hình dễ bị lặp lại, chi phí tăng và các chính sách mạng có thể không đồng nhất. Nếu gộp toàn bộ mạng và mọi dịch vụ vào một khối cấu hình lớn, thay đổi nhỏ của một ứng dụng có thể kéo theo kế hoạch triển khai phức tạp cho cả nền tảng.

Một cách tổ chức IaC phổ biến là tách **mạng dùng chung** thành một module hoặc một cấu hình triển khai riêng, sau đó để từng thành phần dịch vụ nhận thông tin mạng qua interface đầu vào. Cách tách này làm rõ quyền sở hữu, tái sử dụng cấu hình và giới hạn phạm vi thay đổi.

Bài học sử dụng Terraform để minh họa một nền tảng có mạng riêng chứa các subnet ứng dụng và một dịch vụ đơn hàng chạy trên máy chủ trong mạng đó. Ví dụ tập trung vào cách phân chia module, truyền đầu ra và lựa chọn ranh giới state khi nhiều dịch vụ cùng dùng một mạng.

## 1. Vì sao cần tách mạng dùng chung khỏi dịch vụ?

Giả sử một hệ thống có ba thành phần: dịch vụ đơn hàng, dịch vụ thanh toán và dịch vụ thông báo. Các dịch vụ này cùng chạy trong một VPC, sử dụng các subnet riêng và tuân theo chính sách định tuyến, kiểm soát truy cập chung.

Mạng có vòng đời tương đối ổn định. Việc thêm một dịch vụ mới thường không cần tạo lại VPC. Trong khi đó, từng dịch vụ có thể được triển khai thường xuyên, mở rộng hoặc rollback độc lập.

Nếu mạng và ứng dụng được mô tả lặp lại trong mỗi thư mục dịch vụ, nhóm có thể gặp các vấn đề:

- Mỗi dịch vụ tạo VPC, subnet và quy tắc mạng theo cách hơi khác nhau.
- Khi thay đổi CIDR, DNS hoặc chính sách mạng, nhóm phải cập nhật nhiều nơi.
- Không rõ nhóm nào chịu trách nhiệm cho tài nguyên mạng dùng chung.
- Một thay đổi ứng dụng có thể vô tình ảnh hưởng đến mạng của dịch vụ khác.
- Kế hoạch thay đổi và state trở nên khó đọc khi phạm vi quản lý quá rộng.

Tách mạng dùng chung khỏi thành phần triển khai dịch vụ giúp mỗi phần có trách nhiệm rõ ràng:

| Thành phần | Trách nhiệm chính | Ví dụ tài nguyên |
|---|---|---|
| Mạng dùng chung | Tạo và quản lý nền tảng kết nối chung | VPC, subnet, route table, NAT gateway, VPC endpoint |
| Thành phần dịch vụ | Triển khai workload và cấu hình riêng của ứng dụng | EC2, ECS service, security group ứng dụng, autoscaling |
| Thành phần biên hoặc truy cập | Điều khiển lưu lượng vào hệ thống | Load balancer, listener, WAF, DNS |
| Thành phần quan sát | Thu thập log, metric và cảnh báo | Log group, dashboard, alarm |

Ranh giới cụ thể phụ thuộc kiến trúc và quyền sở hữu của tổ chức. Ví dụ, load balancer có thể thuộc nhóm nền tảng nếu được dùng chung, hoặc thuộc nhóm dịch vụ nếu chỉ phục vụ một ứng dụng.

## 2. Thiết kế cấu trúc mã có thể tái sử dụng

Có thể tổ chức repository theo cấu trúc sau:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── live/
│   ├── shared-network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── orders/
│   │   ├── main.tf
│   │   └── variables.tf
│   └── payments/
│       ├── main.tf
│       └── variables.tf
└── README.md
```

Thư mục `modules/` chứa định nghĩa có thể tái sử dụng. Thư mục `live/` chứa cấu hình gốc (root module) cho từng phạm vi triển khai cụ thể.

Trong ví dụ:

- `modules/network` mô tả cách tạo VPC và các subnet riêng.
- `modules/application` mô tả cách triển khai một workload vào mạng có sẵn.
- `live/shared-network` gọi module mạng để tạo mạng dùng chung.
- `live/orders` gọi module ứng dụng và truyền thông tin mạng mà dịch vụ đơn hàng cần.
- `live/payments` có thể gọi lại module ứng dụng hoặc module dịch vụ chuyên biệt với đầu vào của dịch vụ thanh toán.

Module là đơn vị đóng gói mã và interface. Việc tạo module không tự tạo ra một ranh giới state hoặc quyền truy cập độc lập. Ranh giới state phụ thuộc vào root module, backend và quy trình triển khai mà nhóm chọn.

## 3. Xây dựng module mạng dùng chung

Module mạng nên nhận các tham số có thể thay đổi theo môi trường, chẳng hạn CIDR của VPC, danh sách vùng khả dụng và CIDR cho các subnet riêng. Module xuất những giá trị mà thành phần khác cần dùng, không buộc dịch vụ phải biết chi tiết nội bộ của module.

### 3.1. Đầu vào của module

Tệp `modules/network/variables.tf`:

```hcl
variable "name" {
  description = "Tên nhận diện mạng"
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR của VPC"
  type        = string
}

variable "availability_zones" {
  description = "Danh sách Availability Zone"
  type        = list(string)
}

variable "private_subnet_cidrs" {
  description = "CIDR cho các private subnet"
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_cidrs) == length(var.availability_zones)
    error_message = "Mỗi Availability Zone phải có đúng một private subnet CIDR."
  }
}
```

Các biến này định nghĩa hợp đồng đầu vào của module. Người gọi phải cung cấp đủ thông tin, và validation ngăn trường hợp số subnet CIDR không khớp số vùng khả dụng.

### 3.2. Tạo VPC và subnet

Tệp `modules/network/main.tf`:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name      = var.name
    ManagedBy = "Terraform"
    Component = "network"
  }
}

resource "aws_subnet" "private" {
  count = length(var.private_subnet_cidrs)

  vpc_id            = aws_vpc.main.id
  cidr_block        = var.private_subnet_cidrs[count.index]
  availability_zone = var.availability_zones[count.index]

  map_public_ip_on_launch = false

  tags = {
    Name      = "${var.name}-private-${count.index + 1}"
    ManagedBy = "Terraform"
    Component = "network"
    Tier      = "private"
  }
}
```

Subnet tham chiếu `aws_vpc.main.id`, vì vậy Terraform tự suy ra VPC phải được tạo trước subnet. Không cần thêm `depends_on` cho quan hệ này.

Đây là ví dụ rút gọn về cấu trúc tài nguyên. Mạng production còn cần thiết kế route table, NAT gateway hoặc VPC endpoint, DNS, flow log, subnet dành cho load balancer và chính sách bảo mật phù hợp. Các thành phần đó nên được bổ sung theo yêu cầu kết nối và threat model của hệ thống.

### 3.3. Xuất thông tin mạng

Tệp `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID của VPC dùng chung"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách ID của private subnet"
  value       = aws_subnet.private[*].id
}

output "vpc_cidr" {
  description = "CIDR của VPC"
  value       = aws_vpc.main.cidr_block
}
```

Output là interface đầu ra của module. Thành phần dịch vụ chỉ cần biết VPC ID và danh sách subnet ID; nó không cần truy cập trực tiếp vào tên resource nội bộ như `aws_vpc.main` hoặc cách module tạo subnet.

## 4. Xây dựng module triển khai dịch vụ

Module ứng dụng nhận thông tin mạng qua biến đầu vào. Nó chịu trách nhiệm tạo tài nguyên riêng của dịch vụ và liên kết chúng với mạng đã có.

### 4.1. Đầu vào của module ứng dụng

Tệp `modules/application/variables.tf`:

```hcl
variable "service_name" {
  description = "Tên dịch vụ"
  type        = string
}

variable "vpc_id" {
  description = "ID của VPC nơi triển khai"
  type        = string
}

variable "private_subnet_ids" {
  description = "Các private subnet được phép triển khai"
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_ids) > 0
    error_message = "Cần ít nhất một private subnet."
  }
}

variable "load_balancer_security_group_id" {
  description = "Security group của load balancer được phép gọi ứng dụng"
  type        = string
}

variable "app_port" {
  description = "Cổng ứng dụng"
  type        = number
  default     = 8080
}

variable "ami_id" {
  description = "AMI đã được phê duyệt"
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance"
  type        = string
  default     = "t3.small"
}
```

Module nhận `vpc_id`, `private_subnet_ids` và security group của load balancer. Nhờ vậy, module không phải tự tạo VPC hoặc tự dò tìm subnet theo tên. Người gọi quyết định dịch vụ sẽ được triển khai vào mạng nào.

### 4.2. Tạo tài nguyên riêng cho dịch vụ

Tệp `modules/application/main.tf`:

```hcl
resource "aws_security_group" "app" {
  name        = "${var.service_name}-app"
  description = "Allow application traffic from the approved load balancer"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Application traffic from load balancer"
    from_port       = var.app_port
    to_port         = var.app_port
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  tags = {
    Name      = "${var.service_name}-app"
    ManagedBy = "Terraform"
    Component = "application"
  }
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_ids[0]
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name      = "${var.service_name}-app"
    ManagedBy = "Terraform"
    Service   = var.service_name
  }
}
```

Security group của ứng dụng chỉ nhận lưu lượng từ security group của load balancer trên cổng ứng dụng. Instance được tạo trong private subnet và sử dụng security group do chính module dịch vụ quản lý.

Ví dụ chọn phần tử đầu tiên của danh sách subnet để minh họa. Hệ thống thực tế có thể phân bố nhiều instance qua nhiều subnet hoặc dùng Auto Scaling, ECS hay EKS để tăng khả năng sẵn sàng. Cần thiết kế egress, route, endpoint, cập nhật hệ điều hành và quyền IAM phù hợp với ứng dụng; các phần này được lược bỏ để tập trung vào ranh giới module.

### 4.3. Xuất thông tin dịch vụ

Tệp `modules/application/outputs.tf`:

```hcl
output "instance_id" {
  description = "ID của instance ứng dụng"
  value       = aws_instance.app.id
}

output "security_group_id" {
  description = "Security group của ứng dụng"
  value       = aws_security_group.app.id
}
```

Module ứng dụng xuất những thông tin mà hệ thống khác có thể cần, chẳng hạn ID instance hoặc security group. Không nên xuất bí mật hoặc dữ liệu không cần thiết.

## 5. Ghép module trong một root module

Nếu mạng và dịch vụ được quản lý cùng một phạm vi triển khai, root module có thể gọi cả hai module và truyền output của mạng làm input cho dịch vụ.

Tệp `live/orders/main.tf`:

```hcl
module "network" {
  source = "../../modules/network"

  name                = "orders-staging"
  vpc_cidr            = "10.40.0.0/16"
  availability_zones  = ["ap-southeast-1a", "ap-southeast-1b"]
  private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
}

module "orders_application" {
  source = "../../modules/application"

  service_name                    = "orders"
  vpc_id                           = module.network.vpc_id
  private_subnet_ids               = module.network.private_subnet_ids
  load_balancer_security_group_id  = var.load_balancer_security_group_id
  app_port                         = 8080
  ami_id                           = var.ami_id
  instance_type                    = "t3.small"
}
```

Tham chiếu `module.network.vpc_id` và `module.network.private_subnet_ids` tạo phụ thuộc ngầm. Terraform biết module ứng dụng cần output của module mạng và sẽ xử lý mạng trước khi tạo các tài nguyên phụ thuộc.

Đồ thị ở mức khái niệm:

```mermaid
flowchart TD
    ROOT["Root module: orders"]
    NET["Module network"]
    APP["Module orders_application"]
    VPC["VPC và private subnets"]
    SERVICE["Security group và EC2 của orders"]
    ROOT --> NET
    ROOT --> APP
    NET --> VPC
    APP --> SERVICE
    VPC -. "outputs: vpc_id, subnet_ids" .-> APP
```

Cách ghép này đơn giản và phù hợp khi mạng cùng dịch vụ có vòng đời triển khai gần nhau, cùng nhóm sở hữu hoặc cần một kế hoạch thay đổi tổng thể. Tuy nhiên, tất cả tài nguyên trong root module thường được quản lý trong cùng một state. Khi mạng được chia sẻ bởi nhiều dịch vụ độc lập, một state chung có thể làm tăng phạm vi quyền và tác động của mỗi lần triển khai.

## 6. Khi mạng và dịch vụ có state độc lập

Trong nền tảng có nhiều nhóm hoặc nhiều dịch vụ, mạng thường được quản lý bởi nhóm nền tảng. Mạng có thể được triển khai một lần bằng root module riêng, còn mỗi dịch vụ có root module và state riêng.

Ví dụ:

```text
live/
├── shared-network/
│   └── terraform.tf
├── orders/
│   └── terraform.tf
└── payments/
    └── terraform.tf
```

Mỗi thư mục là một root module với backend state riêng:

| Root module | Nhóm sở hữu | State | Vòng đời |
|---|---|---|---|
| `shared-network` | Platform | `shared/network/terraform.tfstate` | Thay đổi có kiểm soát, ít thường xuyên |
| `orders` | Orders team | `services/orders/terraform.tfstate` | Theo lịch triển khai dịch vụ |
| `payments` | Payments team | `services/payments/terraform.tfstate` | Theo lịch triển khai dịch vụ |

Khi state được tách, root module dịch vụ cần lấy thông tin mạng qua một interface được công bố. Có thể dùng remote state, parameter store, service catalog hoặc một cơ chế registry nội bộ.

### 6.1. Chia sẻ output qua remote state

Ví dụ root module dịch vụ đọc output từ state của mạng:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.network_state_bucket
    key    = "shared/network/terraform.tfstate"
    region = var.state_region
  }
}

module "orders_application" {
  source = "../../modules/application"

  service_name                   = "orders"
  vpc_id                          = data.terraform_remote_state.network.outputs.vpc_id
  private_subnet_ids              = data.terraform_remote_state.network.outputs.private_subnet_ids
  load_balancer_security_group_id = var.load_balancer_security_group_id
  app_port                        = 8080
  ami_id                          = var.ami_id
}
```

Remote state cho phép root module dịch vụ đọc các output do root module mạng công bố. Backend và quyền đọc phải được cấu hình riêng, đồng thời pipeline cần biết chính xác bucket, key và môi trường.

Một điểm bảo mật quan trọng: quyền đọc remote state thường đồng nghĩa với khả năng đọc toàn bộ tệp state ở backend, không chỉ các output được tham chiếu. Vì vậy, không nên cấp quyền đọc state mạng cho các nhóm không được phép xem dữ liệu khác có trong state. Nếu cần ranh giới truy cập chặt hơn, hãy công bố riêng các giá trị cần thiết qua AWS Systems Manager Parameter Store, một registry hoặc API nội bộ với quyền đọc tối thiểu.

### 6.2. Công bố thông tin qua Parameter Store

Một lựa chọn khác là module mạng ghi các định danh cần chia sẻ vào Parameter Store. Ví dụ, sau khi VPC và subnet được tạo, cấu hình mạng có thể công bố:

- `/platform/network/staging/vpc-id`
- `/platform/network/staging/private-subnet-ids`

Root module dịch vụ đọc các tham số này bằng data source. Cách này cho phép nhóm cấp quyền đọc đúng các tham số cần thiết mà không phải cấp quyền đọc toàn bộ state. Cần thống nhất tên, định dạng, phiên bản và quy trình cập nhật tham số; khi thay đổi subnet hoặc VPC, nhóm mạng phải duy trì interface đã công bố.

Dù dùng remote state hay Parameter Store, nhóm cần xác định rõ ai là chủ sở hữu output, cách thông báo thay đổi và thời điểm giá trị mới có hiệu lực. Dịch vụ phụ thuộc không nên tự đoán ID tài nguyên hoặc truy cập state nội bộ của nhóm mạng ngoài phạm vi được cấp.

## 7. Ranh giới module, root module và state khác nhau thế nào?

Ba khái niệm này thường bị nhầm lẫn:

| Khái niệm | Vai trò | Điều nó không tự đảm bảo |
|---|---|---|
| Module | Đóng gói mã, biến đầu vào và output để tái sử dụng | Không tự tạo state hoặc ranh giới quyền riêng |
| Root module | Điểm bắt đầu của một lần chạy Terraform | Không nhất thiết tương ứng với một dịch vụ hay một nhóm |
| State/backend | Theo dõi tài nguyên được một phạm vi cấu hình quản lý | Không tự xác định kiến trúc module hoặc quyền nghiệp vụ |

Một repository có thể có nhiều module nhưng chỉ một root module và một state. Ngược lại, cùng một module có thể được gọi từ nhiều root module khác nhau, mỗi nơi quản lý một bản triển khai riêng trong state độc lập.

Tách state có lợi khi mạng và dịch vụ có chủ sở hữu, quyền và vòng đời khác nhau. Tuy nhiên, nhiều state làm tăng yêu cầu điều phối: nhóm phải quản lý phiên bản interface, thứ tự thay đổi tương thích, quyền đọc output và quy trình xử lý khi một thành phần nền tảng cần thay đổi.

Không nên tách state chỉ vì muốn có nhiều thư mục. Hãy chọn ranh giới dựa trên quyền sở hữu, tần suất thay đổi, phạm vi tác động và nhu cầu bảo mật.

## 8. Quản lý thay đổi interface giữa mạng và dịch vụ

Output của module mạng là hợp đồng mà các dịch vụ sử dụng. Thay đổi tên output, xóa subnet hoặc đổi định dạng dữ liệu có thể làm các root module dịch vụ không còn hoạt động.

Khi thay đổi interface, nhóm nền tảng nên:

1. Xác định dịch vụ nào đang dùng output hiện tại.
2. Đánh giá khả năng tương thích của output mới với các root module cũ.
3. Nếu cần, công bố output mới song song với output cũ trong một giai đoạn chuyển tiếp.
4. Cập nhật và triển khai từng dịch vụ theo kế hoạch.
5. Chỉ loại bỏ output cũ sau khi các consumer đã chuyển đổi.
6. Ghi nhận phiên bản module hoặc hợp đồng đầu ra để nhóm dịch vụ biết mình đang sử dụng giao diện nào.

Tương tự, module dịch vụ nên khai báo đầu vào rõ ràng, kiểm tra giá trị hợp lệ và tránh phụ thuộc vào chi tiết nội bộ của module mạng. Ví dụ, dịch vụ cần `private_subnet_ids`, không cần biết subnet được tạo bằng `count`, `for_each` hay resource name cụ thể.

## 9. Quy trình CI/CD cho mạng dùng chung và dịch vụ

Khi state và vòng đời đã tách, mỗi root module có thể có pipeline riêng. Pipeline mạng chạy khi mã hoặc đầu vào mạng thay đổi; pipeline dịch vụ chạy khi module hoặc cấu hình dịch vụ thay đổi.

Một quy trình tham khảo:

```mermaid
flowchart TD
    A["Thay đổi module hoặc cấu hình"] --> B["Pull request"]
    B --> C["Format, validate và test"]
    C --> D["Tạo plan cho đúng root module"]
    D --> E["Review phạm vi và dependency"]
    E --> F["Phê duyệt theo môi trường"]
    F --> G["Apply vào state tương ứng"]
    G --> H["Công bố hoặc đọc output"]
    H --> I["Kiểm tra dịch vụ sau triển khai"]
```

Với thay đổi mạng dùng chung, cần đánh giá ảnh hưởng đến mọi consumer. Có thể cần triển khai mạng trước, xác minh output mới, rồi mới triển khai các dịch vụ phụ thuộc. Với thay đổi riêng của một dịch vụ, pipeline chỉ nên có quyền cập nhật state và tài nguyên thuộc phạm vi dịch vụ đó.

Các nguyên tắc quan trọng:

- Tách quyền ghi state mạng và state dịch vụ.
- Dùng role riêng theo root module hoặc môi trường.
- Review plan của mạng như một thay đổi nền tảng có phạm vi ảnh hưởng rộng.
- Bảo vệ remote state và output được công bố.
- Khóa phiên bản module dùng chung hoặc tham chiếu commit/tag đã được kiểm thử.
- Không triển khai dịch vụ khi interface mạng chưa sẵn sàng hoặc không tương thích.
- Theo dõi drift và ghi nhận các thay đổi mạng thực hiện ngoài IaC.

## 10. Lỗi thường gặp khi tách cấu hình dùng chung

- **Nhân bản mã mạng cho từng dịch vụ:** tạo ra nhiều bản cấu hình gần giống nhau và khó giữ đồng nhất.
- **Gộp tất cả vào một module khổng lồ:** làm interface phức tạp, khó kiểm thử và khó thay đổi độc lập.
- **Nhầm module với state:** tạo module riêng không có nghĩa tài nguyên đã được tách quyền hoặc vòng đời.
- **Xuất quá nhiều thông tin:** output không cần thiết có thể làm tăng bề mặt truy cập, đặc biệt khi dùng remote state.
- **Consumer phụ thuộc chi tiết nội bộ:** tham chiếu trực tiếp resource name hoặc giả định cách module tạo subnet khiến việc refactor khó khăn.
- **Không quản lý phiên bản interface:** thay đổi output có thể làm nhiều dịch vụ không triển khai được.
- **Tách state nhưng không có quy trình phối hợp:** mạng đổi trước khi dịch vụ sẵn sàng có thể gây gián đoạn hoặc lỗi kết nối.
- **Cấp quyền đọc state quá rộng:** consumer chỉ cần vài output nhưng lại có khả năng đọc toàn bộ state.
- **Dùng `depends_on` thay cho interface:** phụ thuộc tường minh không truyền dữ liệu và không thay thế việc công bố VPC ID hoặc subnet ID.

## Kết luận

Tách mạng dùng chung khỏi thành phần triển khai dịch vụ giúp mã IaC có cấu trúc rõ ràng, giảm lặp lại và giới hạn phạm vi thay đổi. Module mạng nhận đầu vào như CIDR và Availability Zone, sau đó xuất VPC ID và subnet ID qua một interface ổn định. Module dịch vụ nhận các giá trị đó để triển khai workload mà không cần biết cách mạng được tạo. Khi hai phần có chủ sở hữu hoặc vòng đời khác nhau, có thể đặt chúng trong các root module và state riêng, chia sẻ dữ liệu qua remote state hoặc một registry có quyền tối thiểu. Thiết kế tốt cần cân bằng khả năng tái sử dụng, tính độc lập, bảo mật state và quy trình phối hợp thay đổi giữa nền tảng với các dịch vụ.
