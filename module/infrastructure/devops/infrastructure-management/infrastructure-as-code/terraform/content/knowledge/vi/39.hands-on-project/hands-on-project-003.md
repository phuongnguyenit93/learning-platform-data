# Cấp phát mạng cùng máy chủ và kiểm tra kết nối thực tế

Một máy chủ được tạo thành công trên cloud chưa chắc đã có thể truy cập từ bên ngoài. Để ứng dụng hoạt động, Terraform phải cấp phát đúng mạng, subnet, route, Internet gateway, địa chỉ IP và quy tắc bảo mật; hệ điều hành cũng phải khởi động và chạy dịch vụ trên đúng cổng. Bài thực hành này kết hợp các thành phần đó thành một môi trường web nhỏ, sau đó kiểm tra kết nối từ máy vận hành và chẩn đoán lỗi theo từng lớp.

Bài học thuộc module thực hành quản lý hạ tầng bằng Terraform và HCL. Bạn sẽ áp dụng provider, resource, biến đầu vào, output và dependency graph trong một cấu hình có thể xem xét bằng plan trước khi triển khai. Mục tiêu là chứng minh luồng kết nối hoạt động bằng một yêu cầu HTTP thực tế, đồng thời giải thích nguyên nhân khi kết nối thất bại.

## 1. Mục tiêu và kiến trúc lab

Sau khi hoàn thành, bạn có thể:

- Tạo VPC, public subnet, Internet gateway và route table bằng Terraform.
- Gắn security group vào máy chủ với quyền truy cập giới hạn theo nguồn.
- Khởi tạo web server bằng user data và xác minh dịch vụ đã lắng nghe trên cổng 80.
- Dùng output để lấy IP và URL phục vụ kiểm tra từ máy vận hành.
- Phân biệt lỗi cấp phát control plane với lỗi truyền dữ liệu và lỗi ứng dụng.
- Đọc plan, kiểm tra trạng thái thực tế và dọn dẹp tài nguyên sau bài lab.

Lab dùng AWS làm ví dụ cụ thể. Có thể chuyển ý tưởng sang Azure hoặc Google Cloud, nhưng tên resource, mô hình mạng và cách kiểm tra sẽ khác theo provider. Cấu hình dưới đây tạo một VPC IPv4, một public subnet trong một Availability Zone, một EC2 instance và một HTTP server đơn giản.

~~~mermaid
flowchart TB
  Client[Máy vận hành / trình duyệt]
  Internet[Internet]
  IGW[Internet Gateway]
  RT[Public Route Table<br/>0.0.0.0/0 -> IGW]
  subgraph VPC[VPC 10.20.0.0/16]
    subgraph Public[Public Subnet 10.20.1.0/24]
      SG[Security Group<br/>TCP 80 từ client<br/>TCP 22 từ admin CIDR]
      EC2[EC2 instance<br/>Public IPv4<br/>HTTP server :80]
    end
  end
  Client --> Internet --> IGW --> RT --> Public
  Public --> SG --> EC2
~~~

Luồng request HTTP đi từ máy client qua Internet gateway và route của public subnet đến public IP của EC2. Security group lọc lưu lượng đến, sau đó hệ điều hành và web server xử lý request. Chiều phản hồi được cho phép bởi tính stateful của security group. Nếu bất kỳ lớp nào chưa được cấu hình đúng, client có thể gặp timeout, connection refused hoặc lỗi HTTP.

## 2. Điều kiện chuẩn bị

Bạn cần Terraform CLI, tài khoản AWS có quyền tạo và đọc các tài nguyên của lab, cùng thông tin xác thực được cấu hình theo cơ chế chuẩn của AWS CLI hoặc môi trường chạy Terraform. Không ghi access key, secret key hay mật khẩu vào file HCL, terraform.tfvars, Git hoặc dòng lệnh.

Chọn một AWS Region phù hợp với môi trường của bạn. AMI ID có phạm vi theo Region, vì vậy cần tra cứu một AMI Linux còn được hỗ trợ trong đúng Region rồi truyền ID vào biến ami_id. Không dùng một AMI ID cố định ở nhiều Region. Lab sử dụng Amazon Linux 2023 với lệnh dnf để cài Apache HTTP Server.

Nếu cần SSH quản trị, xác định public IPv4 CIDR của mạng quản trị và đặt admin_cidr thành một địa chỉ /32 hoặc dải hẹp được phê duyệt. Cấu hình cho phép SSH khi đồng thời có admin_cidr và key_name. Nếu không cần SSH, để cả hai giá trị null. HTTP được mở từ http_client_cidr; trong lab công khai có thể dùng 0.0.0.0/0, nhưng môi trường nội bộ nên giới hạn theo dải client hoặc load balancer được phép.

## 3. Tổ chức thư mục

Tạo một thư mục làm việc mới với các file sau:

~~~text
network-server-lab/
├── versions.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
└── .gitignore
~~~

versions.tf khai báo phiên bản Terraform và provider; variables.tf mô tả đầu vào; main.tf định nghĩa mạng, bảo mật và máy chủ; outputs.tf công bố thông tin kiểm tra. Tách file theo trách nhiệm giúp người đọc tìm được cấu hình cần sửa mà không làm thay đổi logic của các phần khác.

Nội dung .gitignore:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
terraform.tfvars
crash.log
~~~

State và plan có thể chứa thông tin nhạy cảm hoặc dữ liệu nội bộ. Không commit chúng vào kho mã nguồn. Nếu nhóm dùng remote backend, hãy áp dụng cơ chế lưu trữ, mã hóa, locking và phân quyền phù hợp cho state.

## 4. Khóa phiên bản Terraform và AWS provider

Trong versions.tf:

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

Ràng buộc phiên bản giúp môi trường lab sử dụng một dải provider đã dự kiến. terraform init sẽ giải quyết phiên bản phù hợp và ghi lựa chọn cụ thể vào .terraform.lock.hcl; nên đưa lock file này vào Git để các lần chạy sau dùng cùng bộ provider. Khi nâng phiên bản, xem thay đổi schema và hành vi resource trước khi cập nhật.

## 5. Khai báo biến đầu vào

Trong variables.tf:

~~~hcl
variable "aws_region" {
  description = "AWS Region triển khai lab"
  type        = string
  default     = "ap-southeast-1"
}

variable "project_name" {
  description = "Tiền tố tên và tag của tài nguyên lab"
  type        = string
  default     = "terraform-network-server-lab"
}

variable "ami_id" {
  description = "AMI Amazon Linux 2023 hợp lệ trong aws_region"
  type        = string

  validation {
    condition     = can(regex("^ami-[0-9a-f]+$", var.ami_id))
    error_message = "ami_id phải có định dạng AMI ID của AWS."
  }
}

variable "instance_type" {
  description = "Loại EC2 instance dùng cho lab"
  type        = string
  default     = "t3.micro"
}

variable "http_client_cidr" {
  description = "CIDR nguồn được phép truy cập HTTP"
  type        = string
  default     = "0.0.0.0/0"

  validation {
    condition     = can(cidrnetmask(var.http_client_cidr))
    error_message = "http_client_cidr phải là một CIDR IPv4 hợp lệ."
  }
}

variable "admin_cidr" {
  description = "CIDR nguồn được phép SSH; để null nếu không cần SSH"
  type        = string
  default     = null

  validation {
    condition     = var.admin_cidr == null || can(cidrnetmask(var.admin_cidr))
    error_message = "admin_cidr phải là một CIDR IPv4 hợp lệ hoặc null."
  }
}

variable "key_name" {
  description = "Tên EC2 key pair; để null nếu không cần SSH"
  type        = string
  default     = null
}

variable "vpc_cidr" {
  description = "CIDR của VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidr" {
  description = "CIDR của public subnet"
  type        = string
  default     = "10.20.1.0/24"
}
~~~

Các validation kiểm tra định dạng cơ bản của AMI ID và CIDR. Chúng không xác nhận AMI có tồn tại trong Region, CIDR có bị trùng với mạng đang kết nối hay tài khoản có quota để tạo instance. Những điều kiện đó cần được kiểm tra qua plan và API của AWS.

Trong terraform.tfvars.example:

~~~hcl
aws_region        = "ap-southeast-1"
ami_id            = "ami-0123456789abcdef0"
http_client_cidr  = "0.0.0.0/0"
project_name      = "terraform-network-server-lab"

# Nếu cần SSH, đặt cả hai giá trị:
# admin_cidr = "198.51.100.25/32"
# key_name   = "lab-admin-key"
~~~

AMI ID ở trên chỉ là giá trị minh họa; thay bằng AMI thật của Region đã chọn. Dải 198.51.100.0/24 được dành cho tài liệu nên không phải địa chỉ quản trị thực. Hãy thay admin_cidr bằng CIDR thực được phép sử dụng. Sao chép file mẫu thành terraform.tfvars trong môi trường lab và giữ file thật ngoài Git. Nếu bật SSH, cung cấp cả CIDR quản trị và key pair đã tồn tại trong đúng Region; để cả hai giá trị null nếu không cần SSH.

## 6. Khai báo mạng, bảo mật và máy chủ

Trong main.tf, cấu hình provider dùng Region từ biến:

~~~hcl
provider "aws" {
  region = var.aws_region
}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  common_tags = {
    Project     = var.project_name
    Environment = "lab"
    ManagedBy   = "Terraform"
  }

  enable_ssh = var.admin_cidr != null && var.key_name != null
}
~~~

Data source aws_availability_zones lấy danh sách Availability Zone có thể sử dụng trong Region. Cấu hình chọn phần tử đầu tiên cho một lab đơn giản; môi trường nhiều subnet nên chọn AZ tường minh hoặc phân bố theo thiết kế sẵn có.

Tạo VPC và public subnet:

~~~hcl
resource "aws_vpc" "lab" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.common_tags, {
    Name = format("%s-vpc", var.project_name)
  })
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true

  tags = merge(local.common_tags, {
    Name = format("%s-public-subnet", var.project_name)
    Tier = "public"
  })
}
~~~

VPC cung cấp không gian địa chỉ riêng. Public subnet là subnet có route đến Internet gateway; thuộc tính map_public_ip_on_launch yêu cầu tự động gán public IPv4 cho instance được tạo trong subnet, nhưng bản thân thuộc tính này không tạo route Internet.

Tạo Internet gateway và route table:

~~~hcl
resource "aws_internet_gateway" "lab" {
  vpc_id = aws_vpc.lab.id

  tags = merge(local.common_tags, {
    Name = format("%s-igw", var.project_name)
  })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.lab.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.lab.id
  }

  tags = merge(local.common_tags, {
    Name = format("%s-public-rt", var.project_name)
  })
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}
~~~

Route 0.0.0.0/0 chuyển lưu lượng IPv4 không khớp route cụ thể nào đến Internet gateway. Association gắn route table với subnet. Tên gọi public subnet dựa trên route này và khả năng định tuyến của gateway, không dựa riêng vào tên resource hoặc việc bật public IP.

Tạo security group:

~~~hcl
resource "aws_security_group" "web" {
  name        = format("%s-web-sg", var.project_name)
  description = "Allow HTTP clients and optional restricted SSH administration"
  vpc_id      = aws_vpc.lab.id

  ingress {
    description = "HTTP from approved clients"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = [var.http_client_cidr]
  }

  dynamic "ingress" {
    for_each = local.enable_ssh ? [var.admin_cidr] : []
    content {
      description = "SSH from administrator network"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    description = "Outbound IPv4 for package installation and responses"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(local.common_tags, {
    Name = format("%s-web-sg", var.project_name)
  })
}
~~~

Security group là firewall stateful gắn với network interface. Ingress chỉ cho TCP 80 từ client CIDR; TCP 22 chỉ xuất hiện khi đồng thời khai báo CIDR quản trị và key pair. Egress mở IPv4 để instance tải package và liên lạc ra ngoài trong lúc bootstrap. Nếu chính sách môi trường yêu cầu outbound hẹp hơn, thay rule này bằng các đích và cổng cần thiết. Không mở SSH cho toàn Internet.

Tạo EC2 instance và cài web server bằng user data:

~~~hcl
resource "aws_instance" "web" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  associate_public_ip_address = true
  key_name                    = var.key_name
  user_data_replace_on_change = true

  user_data = <<-EOF
    #!/bin/bash
    set -euxo pipefail
    dnf install -y httpd
    cat > /var/www/html/index.html <<'HTML'
    <!doctype html>
    <html lang="vi">
      <head><meta charset="utf-8"><title>Terraform network lab</title></head>
      <body>
        <h1>Terraform network lab is reachable</h1>
        <p>HTTP service is running on this EC2 instance.</p>
      </body>
    </html>
    HTML
    systemctl enable --now httpd
  EOF

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    encrypted = true
  }

  depends_on = [aws_route_table_association.public]

  tags = merge(local.common_tags, {
    Name = format("%s-web", var.project_name)
  })
}
~~~

user_data chạy khi instance khởi tạo lần đầu. Script cài Apache, ghi trang HTML và bật dịch vụ. user_data_replace_on_change = true yêu cầu thay thế instance khi nội dung user data thay đổi; điều này làm thay đổi địa chỉ IP và có thể gây gián đoạn. Metadata service yêu cầu IMDSv2 token. Root volume được mã hóa; trong môi trường thực tế, xác nhận khóa KMS và chính sách mã hóa phù hợp với yêu cầu tổ chức.

depends_on bảo đảm Terraform xử lý route table association trước khi tạo instance. Đây là quan hệ thứ tự trong dependency graph; nó không chứng minh Internet đã hoạt động hoặc user data đã hoàn tất. Những điều kiện đó cần được xác minh bằng kiểm tra thực tế sau apply.

## 7. Công bố thông tin kết nối

Trong outputs.tf:

~~~hcl
output "vpc_id" {
  description = "ID của VPC lab"
  value       = aws_vpc.lab.id
}

output "public_subnet_id" {
  description = "ID của public subnet"
  value       = aws_subnet.public.id
}

output "instance_id" {
  description = "ID của EC2 instance"
  value       = aws_instance.web.id
}

output "public_ip" {
  description = "Public IPv4 của web instance"
  value       = aws_instance.web.public_ip
}

output "web_url" {
  description = "URL kiểm tra HTTP của web instance"
  value       = format("http://%s", aws_instance.web.public_ip)
}
~~~

Output giúp lấy thông tin từ state mà không phải tìm thủ công trong console. Public IP có thể thay đổi khi instance bị thay thế; nếu cần địa chỉ ổn định, cân nhắc Elastic IP hoặc đặt workload sau load balancer và cập nhật thiết kế mạng tương ứng.

## 8. Khởi tạo, xem plan và triển khai

Từ thư mục lab, sao chép file biến mẫu và điền AMI ID. Sau đó thực hiện các bước sau trong môi trường AWS đã cấu hình credential:

~~~bash
terraform fmt -recursive
terraform init
terraform validate
terraform plan -out=network-server.tfplan
terraform show network-server.tfplan
~~~

Trước khi apply, xem xét các điểm sau:

- Provider có trỏ đúng account và Region không?
- VPC/subnet CIDR có xung đột với mạng đang kết nối không?
- Ingress SSH có giới hạn đúng dải quản trị không?
- HTTP có được mở cho đúng nhóm client không?
- Plan có tạo đúng một VPC, subnet, gateway, route table, association, security group và instance không?
- Có thao tác thay thế hoặc xóa tài nguyên ngoài dự kiến không?

Khi plan được xác nhận phù hợp, triển khai:

~~~bash
terraform apply network-server.tfplan
terraform output
terraform output -raw public_ip
terraform output -raw web_url
~~~

Giữ file plan và state theo chính sách bảo mật của nhóm. Không đưa chúng vào Git hoặc chia sẻ rộng rãi. Với môi trường dùng chung, nên dùng remote backend có locking và quyền truy cập phù hợp thay vì chia sẻ file state cục bộ.

## 9. Kiểm tra kết nối từ bên ngoài

Sau apply, chờ EC2 đạt trạng thái running và hai status check của AWS hoàn tất. Sau đó lấy địa chỉ:

~~~bash
terraform output -raw public_ip
~~~

Từ máy có quyền truy cập theo http_client_cidr, gửi HTTP request:

~~~bash
curl -i --connect-timeout 5 --max-time 15 "$(terraform output -raw web_url)"
~~~

Kết quả mong đợi là HTTP 200 OK và nội dung có dòng Terraform network lab is reachable. Nếu dùng PowerShell, có thể kiểm tra cổng TCP:

~~~powershell
$serverIp = terraform output -raw public_ip
Test-NetConnection -ComputerName $serverIp -Port 80
~~~

Trường TcpTestSucceeded cần là True. Có thể dùng curl.exe trên Windows để xem response HTTP:

~~~powershell
$webUrl = terraform output -raw web_url
curl.exe -i --connect-timeout 5 --max-time 15 $webUrl
~~~

Nếu cần kiểm tra SSH, dùng private key đã được cấp theo quy trình tổ chức và bảo đảm key pair tương ứng đã được cấu hình cho instance. Cấu hình mẫu cho phép truyền key_name và admin_cidr tùy chọn; khi cả hai được đặt, security group mở SSH từ đúng dải quản trị. SSH chỉ là kênh chẩn đoán tùy chọn; HTTP response là phép kiểm tra end-to-end chính của bài lab.

Không dùng ping làm tiêu chí duy nhất. ICMP có thể bị chặn bởi security group hoặc network ACL dù TCP 80 vẫn hoạt động. Ngược lại, ping thành công cũng không chứng minh web server đang lắng nghe đúng cổng hoặc trả nội dung hợp lệ.

## 10. Chẩn đoán theo từng lớp

Khi request không thành công, kiểm tra từ ngoài vào trong theo thứ tự. Ghi lại thời điểm, địa chỉ đích, cổng, thông báo lỗi và kết quả từng bước để tránh thay đổi nhiều cấu hình cùng lúc.

| Triệu chứng | Lớp cần kiểm tra | Cách xác minh và hướng xử lý |
| --- | --- | --- |
| Không có public IP | Gán địa chỉ và subnet | Kiểm tra associate_public_ip_address, map_public_ip_on_launch và output public_ip; xác nhận instance nằm trong đúng subnet |
| TCP timeout | Route và lọc lưu lượng | Xác nhận subnet association, route 0.0.0.0/0, Internet gateway đã attach; kiểm tra security group ingress và network ACL |
| TCP connection refused | Hệ điều hành và tiến trình | Kết nối quản trị bằng kênh được phép; kiểm tra systemctl status httpd, ss -lntp và log cloud-init |
| HTTP trả 403 hoặc 404 | Ứng dụng và nội dung | Kiểm tra document root, quyền file, virtual host và log Apache |
| HTTP trả 5xx | Ứng dụng hoặc dependency | Đọc error log, kiểm tra cấu hình và các dịch vụ mà ứng dụng phụ thuộc |
| Chỉ một số client truy cập được | Nguồn và chính sách mạng | So sánh IP nguồn thực tế với http_client_cidr, proxy, VPN và firewall phía client |
| Bootstrap chưa hoàn tất | Khởi tạo instance | Kiểm tra status check, /var/log/cloud-init-output.log, package repository, DNS và outbound route |

Các lệnh chẩn đoán bên trong Amazon Linux 2023, nếu đã có quyền truy cập quản trị:

~~~bash
sudo cloud-init status --long
sudo systemctl status httpd
sudo ss -lntp
sudo tail -n 100 /var/log/cloud-init-output.log
sudo tail -n 100 /var/log/httpd/access_log
sudo tail -n 100 /var/log/httpd/error_log
~~~

Nếu HTTP timeout, kiểm tra lần lượt public IP, route table, Internet gateway, security group và network ACL. Security group là stateful nên response traffic cho kết nối đã được cho phép sẽ được theo dõi tự động. Network ACL là stateless; nếu subnet dùng NACL tùy chỉnh, phải cho phép cả chiều đi và chiều về, bao gồm dải ephemeral port phù hợp. Sau đó mới kiểm tra host firewall, dịch vụ và ứng dụng.

Nếu curl nhận connection refused, đường mạng đã tới được máy nhưng không có tiến trình nhận kết nối tại địa chỉ/cổng đó hoặc máy chủ chủ động từ chối. Khi đó cần kiểm tra Apache có cài đặt và chạy chưa, dịch vụ có bind trên 0.0.0.0:80 hay không và host firewall có cho phép không. Nếu timeout, thường cần ưu tiên kiểm tra định tuyến và rule lọc gói trước.

## 11. Thử nghiệm thay đổi và quan sát plan

Sau khi HTTP hoạt động, thực hiện một thay đổi nhỏ để hiểu Terraform cập nhật hệ thống như thế nào. Ví dụ, thay http_client_cidr thành một CIDR hẹp hơn trong terraform.tfvars, rồi chạy plan. Plan cần thể hiện cập nhật ingress rule của security group. Sau apply, client nằm ngoài dải mới sẽ không còn truy cập được; client nằm trong dải được phép vẫn nhận HTTP 200.

Một thử nghiệm khác là thay nội dung HTML trong user data. Do cấu hình bật user_data_replace_on_change, plan sẽ đề xuất thay thế EC2 instance. Hãy xem kỹ hành động replace và tác động đến public IP trước khi apply. Sau khi instance mới khởi động, lấy output IP mới và kiểm tra lại HTTP. Đây là ví dụ cho thấy thay đổi bootstrap có thể ảnh hưởng lifecycle và tính sẵn sàng.

Không chỉnh trực tiếp security group hoặc route trong console để làm cho lab chạy mà không ghi nhận thay đổi. Nếu cần thử drift, hãy thực hiện có chủ đích trong môi trường lab, ghi lại thao tác ngoài Terraform, sau đó chạy plan để quan sát khác biệt. Khi kết thúc, đưa cấu hình về trạng thái mong muốn và xác nhận plan trước khi tiếp tục.

## 12. Dọn dẹp tài nguyên

Sau khi hoàn thành kiểm tra, xem plan hủy và xác nhận phạm vi tài nguyên:

~~~bash
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
~~~

Nếu plan chỉ xóa tài nguyên của lab và không ảnh hưởng tài nguyên dùng chung, thực hiện:

~~~bash
terraform apply destroy.tfplan
~~~

Kiểm tra lại console hoặc API để xác nhận instance, security group, subnet, route table, Internet gateway và VPC đã được xóa. Nếu có tài nguyên được giữ lại có chủ đích, ghi rõ ownership và cập nhật cấu hình/state theo quy trình của nhóm. Không xóa state file trước khi xác nhận tài nguyên từ xa đã được xử lý đúng.

## 13. Tiêu chí hoàn thành và câu hỏi tự đánh giá

Lab được xem là hoàn thành khi:

- Plan tạo đúng tập tài nguyên mạng và máy chủ dự kiến.
- EC2 có public IP trong đúng subnet và đạt status check.
- Security group chỉ mở cổng cần thiết theo CIDR đã chọn.
- User data cài và khởi chạy HTTP server thành công.
- curl từ máy client nhận HTTP 200 OK và nội dung trang lab.
- Bạn có thể giải thích đường đi của request và phân loại được timeout, refused, HTTP error.
- Plan destroy đã được xem xét và tài nguyên lab đã được dọn dẹp.

Hãy tự trả lời các câu hỏi sau:

1. Vì sao một subnet có tên public nhưng không có route đến Internet gateway vẫn không thể nhận kết nối IPv4 từ Internet?
2. Sự khác nhau giữa public IP, route table và security group trong luồng kết nối là gì?
3. Vì sao security group cho phép TCP 80 nhưng curl vẫn có thể nhận connection refused?
4. Khi nào nên kiểm tra network ACL thay vì security group?
5. depends_on trong resource EC2 bảo đảm điều gì và không bảo đảm điều gì?
6. Vì sao thay đổi user data có thể dẫn đến thay thế instance và đổi public IP?
7. Nếu HTTP hoạt động từ máy trong VPC nhưng timeout từ Internet, bạn sẽ kiểm tra những lớp nào trước?

Mở rộng bài lab bằng cách tạo private subnet và NAT gateway, đặt EC2 không có public IP trong subnet riêng, sau đó kiểm tra outbound connectivity. Một hướng khác là đặt Application Load Balancer trước các instance private và chỉ cho phép security group của load balancer truy cập cổng ứng dụng. Khi mở rộng, giữ nguyên nguyên tắc: mô tả rõ từng chặng mạng, giới hạn quyền truy cập, xác minh bằng phép thử thực tế và đọc plan trước khi thay đổi hạ tầng.
