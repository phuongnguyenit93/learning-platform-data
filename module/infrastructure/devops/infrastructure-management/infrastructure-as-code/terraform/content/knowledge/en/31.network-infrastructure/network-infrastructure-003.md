# Quản lý tường lửa hoặc security group theo nguyên tắc quyền tối thiểu

Firewall và security group kiểm soát luồng mạng được phép đi vào hoặc đi ra khỏi workload. Nguyên tắc quyền tối thiểu yêu cầu chỉ mở đúng nguồn, đích, giao thức và cổng cần thiết cho một chức năng cụ thể. Mỗi rule nên có owner, lý do và phạm vi rõ ràng để có thể review, audit và thu hẹp khi kiến trúc thay đổi.

Khi quản lý bằng Terraform, cấu hình rule cần phản ánh traffic thực tế của ứng dụng. Một security group quá rộng có thể làm mất ý nghĩa của các rule chặt hơn, vì nhiều nền tảng kết hợp các rule allow theo phép hợp. Do đó cần thiết kế ma trận luồng trước, quản lý ingress và egress có chủ đích, xem xét cả IPv4/IPv6 và kiểm tra plan trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích nguyên tắc least privilege cho firewall và security group.
- Phân biệt security group stateful với network ACL stateless.
- Lập ma trận traffic theo source, destination, protocol, port và direction.
- Thiết kế ingress/egress cho các tầng load balancer, application và database.
- Chọn CIDR, prefix list hoặc security-group reference làm nguồn/đích rule.
- Nhận diện rủi ro từ `0.0.0.0/0`, `::/0`, all protocols và port ranges rộng.
- Quản lý rule bằng Terraform theo mô hình có ownership và lifecycle rõ ràng.
- Hiểu default egress rule và cách kiểm soát outbound traffic.
- Đọc plan để phát hiện mở rộng quyền mạng hoặc xóa rule ngoài dự kiến.
- Kiểm thử, theo dõi drift và duy trì rule theo thay đổi kiến trúc.

## 2. Nguyên tắc quyền tối thiểu cho traffic mạng

### 2.1. Chỉ cho phép traffic cần thiết

Mỗi rule cần trả lời được các câu hỏi:

- Ai hoặc workload nào khởi tạo kết nối?
- Kết nối đến workload hoặc service nào?
- Dùng giao thức nào?
- Cần cổng hoặc dải cổng nào?
- Kết nối cần theo hướng inbound hay outbound?
- Rule phục vụ chức năng nào và ai sở hữu?
- Khi nào rule cần được xem xét hoặc thu hồi?

Không mở rule chỉ vì một ứng dụng “có thể cần” trong tương lai. Hãy bắt đầu từ flow đã xác định, log hoặc yêu cầu vận hành, sau đó mở đúng phạm vi tối thiểu.

### 2.2. Default deny

Với mô hình allow-list, traffic không khớp rule cho phép sẽ bị từ chối. Đây là nền tảng của least privilege: chỉ thêm allow rule có lý do, thay vì mở toàn bộ rồi cố tạo deny rule để đóng một số cổng.

Security group trên AWS chỉ hỗ trợ allow rules, không có explicit deny rule. Nếu nhiều security groups cùng gắn vào một network interface, các allow rules được kết hợp; một rule hẹp ở group này không thể phủ định rule rộng ở group khác.

### 2.3. Least privilege áp dụng cho cả ingress và egress

Inbound thường được review kỹ vì có thể tạo đường truy cập từ Internet hoặc mạng không tin cậy. Outbound cũng cần kiểm soát: workload bị xâm nhập có thể dùng egress rộng để liên lạc với máy chủ điều khiển, tải payload hoặc truy cập dịch vụ nội bộ.

Không mặc định rằng egress nên là all traffic. Xác định các dependency thực tế như database, DNS resolver, package registry, telemetry endpoint, object storage hoặc API bên ngoài rồi tạo rule phù hợp.

### 2.4. Mỗi rule cần có lý do và owner

Ví dụ description tốt:

- `HTTPS from public clients to internet-facing load balancer`.
- `Application service to PostgreSQL database`.
- `Health checks from load balancer to application targets`.
- `Administrative access from corporate VPN CIDR`.

Description không thay thế kiểm soát kỹ thuật, nhưng giúp reviewer hiểu rule có còn cần thiết không.

## 3. Security group, firewall và network ACL

### 3.1. Security group

Trong AWS, security group gắn với network interface hoặc resource được hỗ trợ. Security group là stateful: khi một kết nối được cho phép, traffic phản hồi của kết nối đó được cho phép tự động, dù không có rule đối xứng cho chiều phản hồi.

Security group thường có các đặc điểm:

- Rule allow cho inbound và outbound.
- Không có rule deny riêng.
- Có thể dùng CIDR, prefix list hoặc security group khác làm source/destination theo khả năng của dịch vụ.
- Nhiều security groups gắn cùng interface sẽ hợp nhất quyền allow.
- Rule áp dụng ở mức network interface/resource, không phải một ACL stateless theo subnet.

### 3.2. Network ACL

Network ACL (NACL) của AWS áp dụng ở subnet và stateless. Inbound và outbound được đánh giá độc lập; nếu cho phép một chiều, cần có rule phù hợp cho chiều phản hồi. NACL hỗ trợ allow và deny, có thứ tự rule number.

Vì NACL stateless, thiết kế có thể cần dải ephemeral ports cho traffic phản hồi. Không sao chép quy tắc này sang security group stateful một cách máy móc.

### 3.3. Firewall dịch vụ khác

Azure Network Security Groups, Google Cloud firewall rules, cloud network firewalls và appliance firewall có semantics, scope, priority và hỗ trợ deny khác nhau. Không áp dụng nguyên xi mô hình AWS security group cho mọi provider.

Trước khi viết Terraform, xác định loại firewall, nơi gắn rule, cách kết hợp nhiều policy và thứ tự ưu tiên của nền tảng đích.

### 3.4. So sánh nhanh

| Đặc tính | AWS Security Group | AWS Network ACL |
|---|---|---|
| Phạm vi | Network interface/resource được hỗ trợ | Subnet |
| Stateful | Có | Không |
| Rule | Allow | Allow và deny |
| Thứ tự rule | Không dùng priority kiểu NACL | Có rule number |
| Kết hợp | Nhiều SG hợp nhất allow | Đánh giá theo thứ tự rule |
| Phản hồi kết nối | Được cho phép theo state | Cần rule chiều ngược lại |

## 4. Lập ma trận luồng trước khi viết HCL

Giả sử ứng dụng có ba tầng: internet-facing load balancer, application instances và database. Một ma trận đơn giản có thể là:

| Source | Destination | Protocol/port | Direction cần cho phép | Lý do |
|---|---|---|---|---|
| Public clients | Load balancer | TCP 443 | Ingress tại load balancer | HTTPS công khai |
| Load balancer | Application | TCP 8080 | Egress LB và ingress app | Chuyển tiếp request và health check |
| Application | Database | TCP 5432 | Egress app và ingress DB | Truy vấn PostgreSQL |
| Admin VPN | Bastion/management endpoint | TCP 22 hoặc 3389 nếu cần | Ingress tại endpoint quản trị | Quản trị có kiểm soát |
| Workload | DNS resolver được chỉ định | UDP/TCP 53 | Egress workload | Phân giải tên |

Ma trận phải phản ánh kiến trúc thực tế. Nếu load balancer và application dùng cơ chế kết nối khác, thay port/protocol theo cấu hình service và health check.

### 4.1. Xác định source cụ thể

Ưu tiên theo thứ tự phù hợp với nền tảng:

- Security group của workload được phép kết nối.
- Prefix list do tổ chức quản lý cho một nhóm network range.
- CIDR subnet hoặc dải VPN được phê duyệt.
- Public CIDR chỉ khi service thực sự cần public access.

Không dùng một CIDR rộng chỉ để tránh phải cập nhật rule khi subnet thay đổi. Dùng module/output hoặc prefix list có owner để quản lý dải mạng.

### 4.2. CIDR IPv4 và IPv6

`0.0.0.0/0` là toàn bộ IPv4; `::/0` là toàn bộ IPv6. Nếu workload có IPv6, chỉ giới hạn IPv4 mà quên IPv6 có thể để lại đường truy cập rộng.

Quản lý cả hai family theo nhu cầu thực tế. Với một host IPv4, CIDR `/32` thường biểu diễn một địa chỉ; với một host IPv6, `/128` biểu diễn một địa chỉ. Kiểm tra nguồn địa chỉ có ổn định và được quản lý không.

### 4.3. Port và protocol

Chỉ mở port mà service thực sự lắng nghe. Tránh `0-65535`, all protocols hoặc dải ephemeral ports rộng trên security group nếu không có yêu cầu rõ.

Với TCP/UDP, khai báo from/to port chính xác. Với ICMP, kiểm tra semantics của provider cho type/code. Với all protocols, thường dùng protocol `-1` theo API của AWS; không khai báo port range như thể đó là TCP.

## 5. Thiết kế security groups theo tầng

### 5.1. Load balancer

Load balancer là điểm vào công khai trong kiến trúc này. Nó có thể nhận HTTPS từ client và chỉ chuyển tiếp đến application targets trên port nội bộ.

Không mở port quản trị của application hoặc database trên security group của load balancer.

### 5.2. Application

Application chỉ nhận traffic từ load balancer hoặc nguồn nội bộ được phê duyệt. Outbound chỉ đến database, DNS, telemetry hoặc API mà ứng dụng cần.

Không cho phép public clients kết nối trực tiếp đến application instances nếu thiết kế yêu cầu mọi request đi qua load balancer.

### 5.3. Database

Database chỉ nhận kết nối từ application security group hoặc dải subnet ứng dụng được kiểm soát. Không mở database port cho Internet, toàn VPC hoặc mọi private subnet chỉ vì chúng nằm trong mạng nội bộ.

Outbound của database thường có thể rất hạn chế. Tuy nhiên, xác minh backup, monitoring, replication, directory hoặc managed service dependencies trước khi đóng egress.

### 5.4. Administrative access

SSH/RDP nên đi qua bastion, VPN, SSM Session Manager hoặc cơ chế quản trị có audit phù hợp. Nếu buộc phải dùng CIDR, chỉ cho phép dải VPN/corporate IP đã duyệt và tránh `0.0.0.0/0` hoặc `::/0`.

Không tạo rule quản trị rộng tạm thời rồi quên thu hồi. Nếu cần break-glass, đặt thời hạn, ticket, người phê duyệt và bước xác nhận đã đóng rule.

## 6. Quản lý rule bằng Terraform

### 6.1. Tách security group và rule

Với AWS provider hiện đại, có thể quản lý security group và từng rule bằng các resource riêng như `aws_vpc_security_group_ingress_rule` và `aws_vpc_security_group_egress_rule`. Mỗi rule có lifecycle, description và địa chỉ Terraform riêng, thuận tiện cho review.

Không trộn inline `ingress`/`egress` blocks của `aws_security_group` với standalone rule resources cho cùng security group. Chọn một mô hình quản lý nhất quán để tránh hai resource cùng tranh quyền sở hữu rule.

### 6.2. Khai báo provider và biến

Ví dụ các input của module:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

variable "vpc_id" {
  description = "VPC chứa các security groups"
  type        = string
}

variable "load_balancer_subnet_cidrs" {
  description = "CIDR các subnet dành riêng cho load balancer"
  type        = set(string)
}

variable "application_subnet_cidrs" {
  description = "CIDR các subnet ứng dụng"
  type        = set(string)
}

variable "database_subnet_cidrs" {
  description = "CIDR các subnet database"
  type        = set(string)
}
```

Pin provider version và commit `.terraform.lock.hcl` ở root module để CI và máy developer dùng cùng schema. Ví dụ chỉ minh họa phạm vi phiên bản; chọn phiên bản cụ thể theo quy trình nâng cấp của repository.

### 6.3. Tạo security group

```hcl
resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Traffic rules for orders application"
  vpc_id      = var.vpc_id

  tags = {
    Name        = "orders-application"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

resource "aws_security_group" "database" {
  name        = "orders-database"
  description = "Traffic rules for orders database"
  vpc_id      = var.vpc_id

  tags = {
    Name        = "orders-database"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}
```

Resource này tạo group. Rule được khai báo riêng ở các resource tiếp theo để reviewer thấy từng quyền mạng như một đơn vị độc lập.

### 6.4. Rule ingress từ load balancer

```hcl
resource "aws_vpc_security_group_ingress_rule" "application_from_lb" {
  security_group_id = aws_security_group.application.id
  cidr_ipv4         = "10.20.10.0/24"
  ip_protocol       = "tcp"
  from_port         = 8080
  to_port           = 8080
  description       = "Application traffic from dedicated load balancer subnet"
}
```

CIDR trong ví dụ phải được thay bằng dải subnet thực tế đã được cấp riêng cho load balancer. Nếu subnet chứa workload không liên quan, CIDR có thể cho phép nhiều nguồn hơn dự định.

### 6.5. Rule ingress từ application đến database

```hcl
resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id = aws_security_group.database.id
  cidr_ipv4         = "10.20.20.0/24"
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
  description       = "PostgreSQL from application subnet"
}
```

Trong môi trường có nhiều application subnet, dùng tập CIDR được quản lý từ input hoặc dùng security group reference nếu kiến trúc và provider cho phép.

### 6.6. Security group references

Khi phù hợp, tham chiếu security group của workload được phép kết nối thay vì dùng CIDR. Ví dụ rule có thể dùng `referenced_security_group_id` để chỉ cho phép traffic từ application security group.

```hcl
resource "aws_vpc_security_group_ingress_rule" "database_from_app_group" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL from application security group"
}
```

Rule resource riêng giúp Terraform tạo security groups trước rồi mới tạo rule tham chiếu giữa chúng, giảm nguy cơ dependency cycle do các inline rules tham chiếu ngược nhau.

### 6.7. Quản lý egress và default outbound

Egress cần được quản lý rõ như ingress. Ví dụ rule outbound từ application tới database:

```hcl
resource "aws_vpc_security_group_egress_rule" "application_to_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL to database security group"
}
```

Với AWS, security group mới thường có default egress allow-all. Không giả định rằng chỉ khai báo một egress rule hẹp sẽ tự động loại bỏ rule mặc định. Khi dùng standalone rule resources, cấu hình cách loại bỏ default outbound theo đúng hướng dẫn của AWS provider version đang pin và xác minh rule thực tế trên plan/state. Không trộn inline egress block với standalone rules để cố xử lý cùng một group.

### 6.8. Ví dụ inline rules

Inline `ingress`/`egress` blocks là một mô hình khác. Nếu chọn mô hình này, khai báo toàn bộ rule trong `aws_security_group` và không đồng thời quản lý cùng group bằng standalone rule resources.

```hcl
resource "aws_security_group" "database_inline" {
  name        = "orders-database"
  description = "Database access from application subnet"
  vpc_id      = var.vpc_id

  ingress {
    description = "PostgreSQL from application subnet"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = ["10.20.20.0/24"]
  }

  egress = []

  tags = {
    Name = "orders-database"
  }
}
```

Ví dụ minh họa việc giới hạn ingress và loại bỏ outbound rule mặc định bằng `egress = []` trong mô hình inline. CIDR cần được thay bằng subnet thực tế. Không thêm `aws_vpc_security_group_egress_rule` hoặc ingress rule resources cho cùng group khi đang dùng inline rules.

## 7. CIDR, prefix list và security group reference

### 7.1. CIDR

CIDR phù hợp khi nguồn là một dải IP ổn định và có owner rõ ràng, chẳng hạn corporate VPN, dedicated subnet hoặc dải public client đã được phê duyệt.

Không sao chép một CIDR từ log tạm thời rồi coi đó là allowlist lâu dài. Ghi nguồn dữ liệu và quy trình cập nhật khi dải mạng thay đổi.

### 7.2. Prefix list

Prefix list nhóm các CIDR thành một đối tượng có thể được nhiều rule sử dụng. Nó phù hợp khi tổ chức quản lý tập địa chỉ của một dịch vụ hoặc nhóm mạng và cần cập nhật tập đó ở một nơi.

Kiểm tra giới hạn entry, quota và cách version prefix list của provider. Một prefix list quá rộng vẫn tạo quyền truy cập rộng dù rule chỉ tham chiếu một ID.

### 7.3. Security group reference

Security group reference thể hiện quan hệ giữa workload thay vì cố định địa chỉ IP. Khi instance thay đổi IP nhưng vẫn thuộc group được phép, rule có thể tiếp tục đúng với mục đích.

Reference không có nghĩa cho phép mọi resource trong VPC. Nó cho phép traffic từ các network interfaces gắn group được tham chiếu, theo phạm vi và giới hạn của dịch vụ cloud.

### 7.4. Chọn nguồn theo ý nghĩa

| Nguồn | Khi phù hợp | Điểm cần xem xét |
|---|---|---|
| Host CIDR `/32` hoặc `/128` | Một địa chỉ quản trị cố định | IP có thể thay đổi; cần quản lý vòng đời |
| Subnet CIDR | Một tầng workload có subnet chuyên biệt | Các resource khác trong subnet cũng có thể được phép |
| Prefix list | Nhóm CIDR được quản lý tập trung | Scope và entry của prefix list |
| Security group ID | Một nhóm workload cụ thể | Vòng đời group và giới hạn cross-VPC/account |
| Public CIDR `0.0.0.0/0` hoặc `::/0` | Điểm vào public thực sự cần thiết | Chỉ mở service public, không mở admin/data ports |

## 8. Ingress và egress theo nguyên tắc tối thiểu

### 8.1. Ingress

Với mỗi ingress rule:

- Chọn source chính xác.
- Giới hạn port/protocol.
- Chỉ mở service cần nhận kết nối.
- Ghi description nêu nguồn và mục đích.
- Xác minh cả IPv4 và IPv6.
- Kiểm tra mọi security group cùng gắn vào interface.

### 8.2. Egress

Với mỗi egress rule:

- Xác định destination và dịch vụ đích.
- Chỉ mở protocol/port cần thiết.
- Tránh all traffic nếu không có lý do.
- Kiểm tra DNS, telemetry, package updates, backup và API dependencies.
- Xác minh default egress của nền tảng đã được xử lý.

### 8.3. Stateful response traffic

Security group stateful cho phép response traffic của kết nối được cho phép. Nếu application mở kết nối TCP đến database trên 5432 và ingress database cho phép kết nối đó, response của database được phép theo connection state.

Không cần mở inbound ephemeral port trên application chỉ để nhận response của kết nối đã khởi tạo. Điều này khác với NACL stateless.

### 8.4. DNS và dịch vụ nền tảng

Khi hạn chế egress, đừng quên dependency hạ tầng:

- DNS resolver được cấu hình cho VPC hoặc network.
- Metadata endpoint theo yêu cầu runtime.
- Logging, metrics và tracing endpoints.
- Secret/configuration services.
- Package/image registries.
- Backup, replication hoặc managed service endpoints.

Chỉ mở các đích cần thiết. Nếu dùng managed prefix list hoặc service endpoint, xác định đúng region/account và scope.

## 9. Các rule nguy hiểm cần review kỹ

| Rule | Rủi ro | Hướng xử lý |
|---|---|---|
| SSH `22` từ `0.0.0.0/0` | Quản trị công khai | Dùng VPN/bastion/SSM hoặc CIDR admin cụ thể |
| RDP `3389` từ `::/0` | Quản trị mở qua IPv6 | Giới hạn nguồn IPv6 được duyệt |
| Database `5432` từ toàn VPC | Mọi workload trong VPC có thể thử kết nối | Chỉ cho application group/subnet cụ thể |
| All protocols từ Internet | Bề mặt tấn công rất lớn | Chỉ mở protocol/port public cần thiết |
| Egress all traffic | Workload có thể kết nối tùy ý | Xác định dependency và giới hạn destination |
| Port range `0-65535` | Mở rộng quyền ngoài nhu cầu | Khai báo port service cụ thể |
| CIDR subnet dùng chung | Cho phép cả workload không liên quan | Tách subnet hoặc dùng SG reference |
| IPv4 được giới hạn nhưng IPv6 bỏ ngỏ | Có thể còn đường truy cập rộng | Review cả hai address families |

Security group không có deny rule. Nếu một group khác gắn vào cùng interface mở SSH từ Internet, thêm rule allow hẹp ở group hiện tại không thể đóng quyền đó. Cần rà soát tất cả groups và các lớp firewall liên quan.

## 10. Quản lý nhiều rule bằng for_each

### 10.1. Dùng dữ liệu có cấu trúc

Khi có nhiều rule cùng loại, khai báo map/set có key ổn định giúp giảm lặp HCL và làm review dễ hơn.

```hcl
variable "application_ingress_rules" {
  description = "Các nguồn được phép gọi application service"
  type = map(object({
    cidr        = string
    from_port   = number
    to_port     = number
    description = string
  }))
}

resource "aws_vpc_security_group_ingress_rule" "application" {
  for_each = var.application_ingress_rules

  security_group_id = aws_security_group.application.id
  cidr_ipv4         = each.value.cidr
  ip_protocol       = "tcp"
  from_port         = each.value.from_port
  to_port           = each.value.to_port
  description       = each.value.description
}
```

Key như `from-load-balancer` hoặc `from-monitoring` giúp Terraform address ổn định và cho reviewer biết mục đích của từng rule.

### 10.2. Validate input

Có thể kiểm tra CIDR và port range tại variable contract:

```hcl
variable "application_ingress_rules" {
  type = map(object({
    cidr        = string
    from_port   = number
    to_port     = number
    description = string
  }))

  validation {
    condition = alltrue([
      for rule in values(var.application_ingress_rules) :
      can(cidrhost(rule.cidr, 0)) &&
      rule.from_port >= 1 && rule.from_port <= 65535 &&
      rule.to_port >= rule.from_port && rule.to_port <= 65535
    ])
    error_message = "Mỗi rule phải có CIDR hợp lệ và port range từ 1 đến 65535."
  }
}
```

Validation trên kiểm tra cú pháp và giới hạn số. Nó không chứng minh CIDR được phê duyệt hoặc port an toàn; policy review cần kiểm tra nguồn mạng và business purpose.

### 10.3. Tránh key không ổn định

Không dùng index của list làm identity rule nếu thứ tự có thể thay đổi. Thêm một phần tử ở đầu list có thể làm địa chỉ Terraform của nhiều rule thay đổi.

Ưu tiên map key có ý nghĩa, không tái sử dụng key cho một rule có mục đích khác. Khi đổi key, đánh giá state address migration để tránh Terraform xóa rule cũ và tạo rule mới ngoài dự kiến.

## 11. Không tạo rule trùng hoặc chồng lấn

### 11.1. Rule trùng

Hai rule có cùng group, protocol, port và source có thể gây conflict hoặc lỗi duplicate tùy API/provider. Tránh để hai resource Terraform cùng quản lý một permission.

### 11.2. Rule chồng lấn

Một rule cho `10.20.0.0/16` có thể làm rule `10.20.10.0/24` trở nên thừa nếu cùng port/protocol. Rà soát phạm vi tổng thể, không chỉ từng dòng.

### 11.3. Security groups được hợp nhất

Khi nhiều SG gắn vào một interface, tổng quyền allow là hợp của các rule. Review cần xem tất cả SG gắn vào workload và policy ở subnet/network firewall, không chỉ module đang chỉnh.

### 11.4. Một owner cho mỗi rule

Quy định rõ module hoặc nhóm nào sở hữu rule. Tránh cùng một SG được chỉnh bởi console, một root module khác và một pipeline thủ công mà không có quy trình bàn giao.

## 12. Review plan trước khi apply

### 12.1. Tạo plan

```bash
terraform fmt -check
terraform validate
terraform plan -out=network.tfplan
terraform show network.tfplan
```

Plan file có thể chứa dữ liệu nhạy cảm; lưu trong artifact được bảo vệ và không commit vào Git.

### 12.2. Những thay đổi cần chú ý

- Rule mới mở port quản trị hoặc database.
- Source CIDR đổi từ subnet hẹp sang `0.0.0.0/0` hoặc `::/0`.
- Protocol đổi sang `-1`.
- Port range mở rộng.
- Egress allow-all xuất hiện hoặc không còn được quản lý.
- Rule bị xóa làm gián đoạn health check, replication hoặc ứng dụng.
- Security group mới được gắn vào interface và mở thêm quyền hợp nhất.

### 12.3. Đánh giá replacement và gián đoạn

Thay đổi rule thường cập nhật permission trên security group, nhưng việc thay thế security group hoặc network interface có thể tác động đến workload. Đọc toàn bộ plan, dependency graph và behavior của resource/provider trước khi apply.

### 12.4. Kiểm tra sau apply

Xác minh rule trên nền tảng, traffic logs và health checks. Đảm bảo workload vẫn kết nối được các dependency cần thiết và không có nguồn ngoài dự kiến truy cập được.

## 13. Drift và thay đổi ngoài Terraform

### 13.1. Drift có thể mở rộng hoặc thu hẹp quyền

Người vận hành có thể thêm rule trực tiếp trên cloud console, thay CIDR hoặc xóa rule. Nếu Terraform vẫn quản lý rule đó, normal plan có thể đề xuất đưa remote configuration về HCL.

### 13.2. Không ignore rule bảo mật chỉ để plan sạch

Không dùng `ignore_changes` cho toàn bộ ingress/egress chỉ vì một controller khác cũng cập nhật security group. Điều đó có thể che thay đổi trái phép.

Nếu một hệ thống ngoài thực sự sở hữu một phần rule, xác định ownership, phạm vi và audit rõ ràng. Tách security groups hoặc tách rule ownership thường dễ kiểm soát hơn việc nhiều hệ thống cùng ghi một group.

### 13.3. Quy trình xử lý drift

1. Xác định workspace, backend và resource address.
2. Đọc plan để biết rule nào khác HCL/state.
3. Đối chiếu cloud audit logs để tìm nguồn thay đổi.
4. Phân loại thay đổi hợp lệ, sai cấu hình hoặc sự cố bảo mật.
5. Nếu Terraform là owner, sửa HCL hoặc apply để khôi phục theo approval.
6. Nếu thay đổi được duyệt, cập nhật HCL và review plan.
7. Xác minh rule thực tế và lưu audit record.

Không refresh hoặc chấp nhận drift chỉ để loại bỏ cảnh báo nếu chưa biết ai đã mở quyền và vì sao.

## 14. Kiểm thử security group rules

### 14.1. Test contract

Kiểm thử nên xác minh invariant mà module cam kết:

- Database chỉ nhận port database từ application tier.
- Management port không mở cho public CIDR.
- Public ingress chỉ tồn tại ở điểm vào được thiết kế.
- Egress không vượt tập dependency được khai báo.
- Mọi rule có description và owner theo convention.

### 14.2. Negative tests

Kiểm tra input không hợp lệ hoặc nguy hiểm bị từ chối:

- CIDR sai format.
- Port âm hoặc lớn hơn 65535.
- From port lớn hơn to port.
- Rule quản trị dùng public CIDR ngoài policy.
- Rule all protocols không có exception được duyệt.

### 14.3. Plan-based tests

Terraform test hoặc policy tests có thể kiểm tra planned values mà không cần tạo cloud resources. Với security rules, assert các thuộc tính quan trọng và resource actions thay vì chỉ đếm số rule blocks.

### 14.4. Integration checks

Trong sandbox, có thể xác minh traffic từ nguồn được phép thành công và traffic ngoài phạm vi bị chặn. Kiểm thử network thực tế cần runner có vị trí mạng phù hợp; một test từ laptop không chứng minh mọi subnet đều bị kiểm soát.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Ứng dụng không kết nối được DB | Thiếu ingress DB hoặc egress app | Đối chiếu ma trận source/destination/port |
| Load balancer health check fail | App SG không cho phép nguồn/port health check | Kiểm tra health-check port và nguồn LB |
| Rule public vẫn tồn tại dù đã thêm rule hẹp | Một SG khác vẫn có allow rộng | Kiểm tra tất cả SG gắn vào interface |
| Terraform plan xóa rule không mong muốn | Ownership trùng hoặc inline/standalone conflict | Chọn một mô hình quản lý và kiểm tra state |
| Egress vẫn mở rộng | Default outbound rule chưa bị loại bỏ | Kiểm tra rule thực tế và provider management model |
| IPv6 vẫn truy cập được | Chỉ giới hạn IPv4 | Review cả `cidr_ipv4` và `cidr_ipv6` |
| Rule duplicate | Nhiều resource quản lý cùng permission | Tìm duplicate source/port/protocol và xác định owner |
| Thay đổi rule gây downtime | Dependency/health check hoặc interface thay đổi | Review replacement và rollout strategy |
| Traffic phản hồi bị chặn | Nhầm security group stateful với NACL stateless | Kiểm tra đúng lớp firewall và connection state |

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Mở SSH/RDP từ Internet | Tăng bề mặt tấn công quản trị | VPN, bastion, SSM hoặc CIDR admin cụ thể |
| Mở DB port cho toàn VPC | Workload không liên quan có thể thử kết nối | Security group reference hoặc subnet riêng |
| Chỉ giới hạn ingress | Workload có egress tùy ý | Quản lý outbound theo dependency |
| Quên IPv6 | Còn đường truy cập ngoài dự kiến | Review hai address families |
| Dùng all protocols | Mở nhiều quyền hơn service cần | Giới hạn protocol/port |
| Trộn inline và standalone rules | Drift hoặc conflict giữa resource owners | Chọn một mô hình quản lý |
| Không xử lý default egress | Outbound vẫn allow-all | Xác minh và quản lý default rule |
| Cùng một rule có nhiều owner | Console và Terraform ghi đè lẫn nhau | Chỉ định owner và quy trình bàn giao |
| Dùng CIDR rộng cho tiện | Cho phép nguồn không liên quan | SG reference, prefix list hoặc subnet riêng |
| Chỉ kiểm tra một security group | Bỏ sót quyền allow từ group khác | Audit toàn bộ groups gắn vào interface |

## 17. Checklist review

- [ ] Mỗi rule có source/destination, protocol, port và direction rõ.
- [ ] Có business purpose, description và owner.
- [ ] Ingress chỉ mở nguồn được phê duyệt.
- [ ] Egress chỉ mở dependency cần thiết.
- [ ] Không có SSH/RDP hoặc database public ngoài yêu cầu đã duyệt.
- [ ] Đã review cả IPv4 và IPv6.
- [ ] Không dùng all protocols hoặc full port range nếu không có lý do.
- [ ] Default egress behavior đã được xác minh.
- [ ] Không trộn inline rules và standalone rules trên cùng security group.
- [ ] Không có duplicate hoặc overlapping rules ngoài chủ đích.
- [ ] Đã kiểm tra tất cả security groups gắn vào interface.
- [ ] SG reference được ưu tiên khi thể hiện đúng workload identity.
- [ ] Rule key ổn định khi dùng `for_each`.
- [ ] Plan không mở rộng quyền hoặc xóa rule ngoài dự kiến.
- [ ] Drift và thay đổi ngoài Terraform có audit trail.
- [ ] Có test cho security invariants và negative cases.
- [ ] Có xác minh traffic sau apply trong môi trường phù hợp.

## 18. Câu hỏi tự đánh giá

1. Least privilege áp dụng cho ingress và egress như thế nào?
2. Security group stateful khác NACL stateless ra sao?
3. Vì sao security groups được gắn cùng interface có thể mở rộng quyền tổng thể?
4. Khi nào nên dùng security group reference thay cho CIDR?
5. `0.0.0.0/0` và `::/0` biểu diễn phạm vi nào?
6. Vì sao phải review cả IPv4 và IPv6?
7. Tại sao không cần mở inbound ephemeral ports cho response traffic của security group stateful?
8. AWS security group mới có default egress behavior nào cần kiểm tra?
9. Vì sao không nên trộn inline rules với standalone rule resources?
10. Làm thế nào để tránh dependency cycle khi rule tham chiếu security group khác?
11. Những thay đổi nào trong plan cần review đặc biệt?
12. Làm thế nào phát hiện rule drift được tạo ngoài Terraform?

Người học sẵn sàng quản lý firewall và security groups theo least privilege khi có thể mô tả traffic bằng ma trận rõ ràng, giới hạn từng rule theo đúng workload, kiểm soát cả ingress lẫn egress và chứng minh qua plan, test cùng audit rằng không có quyền mạng rộng ngoài mục đích đã duyệt.
