# Mô hình tối thiểu cho mạng, máy chủ và quyền truy cập

Infrastructure as Code (IaC) mô tả hạ tầng bằng các tài nguyên, thuộc tính và mối quan hệ có thể quản lý bằng mã. Để một môi trường hoạt động được, nhóm thường cần ít nhất ba nhóm thành phần: mạng để kết nối và cô lập lưu lượng, máy chủ hoặc năng lực tính toán để chạy ứng dụng, và quyền truy cập để xác định ai hoặc thành phần nào được phép thực hiện hành động.

Một mô hình tài nguyên tối thiểu cần trả lời được ba câu hỏi: tài nguyên nào phải tồn tại, tài nguyên đó được cấu hình ra sao và nó phụ thuộc vào tài nguyên nào. Mô hình này là nền tảng để công cụ IaC tạo đúng thứ tự, phát hiện thay đổi ngoài dự kiến và tái tạo môi trường nhất quán.

## 1. Ba nhóm tài nguyên cốt lõi

### Mạng: xác định ranh giới và đường đi của lưu lượng

Mạng cung cấp phạm vi địa chỉ, vùng đặt tài nguyên và quy tắc cho phép lưu lượng đi qua. Một mô hình tối thiểu thường có:

- **Mạng riêng (VPC/VNet):** ranh giới mạng logic dành cho một môi trường hoặc một nhóm hệ thống. Mạng có dải địa chỉ IP riêng, ví dụ `10.20.0.0/16`.
- **Subnet:** phân chia dải địa chỉ của mạng thành các vùng nhỏ hơn để đặt tài nguyên. Ví dụ, `10.20.1.0/24` dành cho thành phần tiếp nhận lưu lượng công khai và `10.20.2.0/24` dành cho máy chủ ứng dụng nội bộ.
- **Bảng định tuyến:** xác định nơi lưu lượng được chuyển tiếp. Subnet riêng thường có tuyến nội bộ; subnet cần truy cập Internet có thể cần tuyến qua Internet Gateway hoặc một thiết bị mạng phù hợp.
- **Quy tắc lọc lưu lượng:** security group, firewall hoặc network ACL quy định nguồn, đích, giao thức và cổng được phép.
- **Kết nối ra ngoài và vào trong:** tùy kiến trúc có thể cần Internet Gateway, NAT Gateway, VPN, peering hoặc private endpoint. Không phải môi trường nào cũng cần tất cả các thành phần này.

Ví dụ một môi trường ứng dụng đơn giản có thể dùng một mạng riêng với hai subnet: subnet public đặt bộ cân bằng tải, subnet private đặt máy chủ ứng dụng. Máy chủ ứng dụng không cần địa chỉ công khai nếu lưu lượng đến nó chỉ đi qua bộ cân bằng tải.

```mermaid
flowchart TD
    Internet[Internet] --> IGW[Internet Gateway]
    IGW --> Public[Public subnet]
    Public --> LB[Load balancer]
    LB --> Private[Private subnet]
    Private --> App[Application server]
    App --> DB[Private data service]
```

Sơ đồ chỉ thể hiện luồng khái niệm. Cách triển khai thực tế có thể khác theo nhà cung cấp cloud, dịch vụ cân bằng tải và yêu cầu kết nối. Điều quan trọng là xác định rõ thành phần nào nhận lưu lượng từ Internet, thành phần nào chỉ giao tiếp nội bộ và tuyến mạng nào cho phép luồng đó.

### Máy chủ: xác định nơi ứng dụng chạy

Máy chủ có thể là máy ảo, instance, node hoặc một tài nguyên tính toán tương đương. Một định nghĩa tối thiểu nên làm rõ:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Image hoặc hệ điều hành | Nền tảng khởi động máy chủ | Image Linux đã được phê duyệt |
| Kích thước | CPU, bộ nhớ và năng lực tính toán | Loại máy 2 vCPU, 4 GiB RAM |
| Vị trí mạng | Subnet và vùng triển khai | Subnet private trong vùng A |
| Truy cập mạng | Quy tắc inbound và outbound | Chỉ nhận HTTPS từ load balancer hoặc HTTP nội bộ từ tầng trước |
| Lưu trữ | Đĩa hệ điều hành và dữ liệu | Đĩa mã hóa, dung lượng xác định |
| Khởi tạo | Cấu hình lúc tạo máy | User data hoặc cơ chế bootstrap |
| Danh tính dịch vụ | Quyền mà workload cần khi chạy | Instance role đọc một nhóm đối tượng trong storage |
| Vòng đời | Cách cập nhật, thay thế và bảo vệ | Có thể thay thế máy chủ mà không mất dữ liệu ứng dụng |
| Nhãn quản trị | Thông tin sở hữu và phân loại | `environment=dev`, `service=web` |

Mô hình nên phân biệt cấu hình máy chủ với dữ liệu cần tồn tại lâu dài. Máy chủ ứng dụng thường có thể được tạo lại từ image và cấu hình; dữ liệu cần giữ lâu dài nên được đặt ở dịch vụ lưu trữ hoặc cơ sở dữ liệu có cơ chế sao lưu phù hợp. Nếu lưu dữ liệu duy nhất trên đĩa gắn với một máy chủ có vòng đời thay thế, việc tái tạo máy có thể làm mất dữ liệu.

Không nên đưa mật khẩu, khóa riêng hay token trực tiếp vào user data hoặc mã khởi tạo. Máy chủ nên lấy bí mật từ secret manager bằng danh tính dịch vụ có quyền tối thiểu, đồng thời tránh ghi giá trị bí mật vào log khởi động.

### Quyền truy cập: xác định ai được làm gì

Quyền truy cập kiểm soát cả thao tác quản trị hạ tầng lẫn hoạt động của ứng dụng. Một mô hình tối thiểu cần phân biệt:

- **Danh tính con người:** người vận hành, nhà phát triển hoặc người kiểm toán đăng nhập để xem, thay đổi hay phê duyệt tài nguyên.
- **Danh tính workload:** máy chủ, ứng dụng hoặc pipeline cần gọi API hay truy cập dịch vụ khác.
- **Vai trò (role):** tập hợp quyền có thể được một danh tính đảm nhận trong một phạm vi và thời gian xác định.
- **Chính sách (policy):** mô tả hành động được phép hoặc bị từ chối trên tài nguyên cụ thể.
- **Quan hệ tin cậy (trust relationship):** xác định danh tính nào được phép đảm nhận vai trò.

Ví dụ, máy chủ web có thể cần đọc cấu hình từ một secret manager và ghi log vào một dịch vụ log. Danh tính gắn với máy chủ chỉ nên được cấp quyền đọc đúng bí mật cần dùng và ghi vào đúng nhóm log. Nó không cần quyền quản trị toàn bộ tài khoản cloud.

Đối với con người, nên dùng danh tính cá nhân, nhóm và quyền theo vai trò. Tránh dùng chung một tài khoản quản trị cho cả nhóm vì sẽ khó truy vết ai thực hiện hành động. Các quyền triển khai production nên được giới hạn theo môi trường, có kiểm soát phê duyệt và ghi nhận lịch sử.

## 2. Kết nối tài nguyên bằng quan hệ phụ thuộc

Mô hình tài nguyên không phải danh sách các đối tượng độc lập. Một máy chủ cần subnet để đặt vào, subnet thuộc một mạng, quy tắc bảo mật cho phép luồng giao tiếp và danh tính dịch vụ cho phép workload truy cập API cần thiết.

| Tài nguyên | Phụ thuộc vào | Quan hệ cần thể hiện |
|---|---|---|
| Subnet | VPC/VNet và dải địa chỉ | Subnet thuộc mạng nào, dùng CIDR nào |
| Route table | VPC/VNet, subnet và đích định tuyến | Subnet gắn với bảng định tuyến nào, lưu lượng đi đâu |
| Security group/firewall | VPC/VNet và các nhóm nguồn/đích | Nguồn nào được kết nối đến cổng nào |
| Máy chủ | Subnet, image, loại máy, profile truy cập | Máy được đặt ở đâu, chạy bằng cấu hình nào |
| Instance role/profile | Chính sách và quan hệ tin cậy | Workload nào được đảm nhận vai trò nào |
| Load balancer | Subnet, listener, chứng chỉ và nhóm đích | Lưu lượng được tiếp nhận và chuyển đến máy chủ nào |

Quan hệ phụ thuộc giúp công cụ IaC xác định thứ tự tạo và cập nhật tài nguyên. Chẳng hạn, mạng phải tồn tại trước subnet; subnet và quy tắc mạng phải sẵn sàng trước khi tạo máy chủ cần chúng. Khi mã tham chiếu trực tiếp đến output của tài nguyên khác, công cụ thường có thể suy ra quan hệ phụ thuộc từ tham chiếu đó.

```mermaid
flowchart TD
    VPC[VPC / VNet] --> SUB[Subnet]
    VPC --> SG[Security group / Firewall]
    SUB --> VM[Application server]
    SG --> VM
    ROLE[Service role + policy] --> PROFILE[Instance profile / workload identity]
    PROFILE --> VM
    SUB --> LB[Load balancer]
    SG --> LB
    LB --> VM
```

Sơ đồ là một mô hình tham chiếu: một số nền tảng liên kết danh tính trực tiếp với workload, trong khi nền tảng khác yêu cầu instance profile hoặc cơ chế tương tự. Một số quy tắc mạng cũng có thể tham chiếu security group thay vì máy chủ riêng lẻ.

Trong mã IaC, ưu tiên tham chiếu thuộc tính hoặc output của tài nguyên thay vì chép cứng ID được tạo thủ công. Ví dụ, cấu hình máy chủ nên dùng ID subnet do tài nguyên subnet xuất ra. Cách này giúp mô hình thể hiện quan hệ, giảm lỗi khi tạo môi trường mới và giúp công cụ xây dựng đồ thị phụ thuộc.

Chỉ khai báo phụ thuộc tường minh khi có quan hệ thực sự mà công cụ không thể suy ra từ tham chiếu dữ liệu. Thêm quá nhiều `depends_on` hoặc liên kết không cần thiết làm đồ thị phức tạp, kéo dài thời gian triển khai và có thể hạn chế khả năng cập nhật độc lập.

## 3. Mô hình hóa luồng mạng theo nguyên tắc tối thiểu

Để xác định quy tắc mạng, hãy bắt đầu từ các luồng ứng dụng thực sự cần dùng. Với một dịch vụ web đơn giản:

| Nguồn | Đích | Giao thức/cổng | Lý do |
|---|---|---|---|
| Người dùng Internet | Load balancer public | TCP 443 | Truy cập HTTPS |
| Load balancer | Máy chủ ứng dụng | TCP 8080 | Chuyển yêu cầu vào tầng ứng dụng |
| Máy chủ ứng dụng | Dịch vụ dữ liệu private | Cổng dịch vụ được cấu hình | Đọc và ghi dữ liệu cần thiết |
| Máy chủ ứng dụng | Secret manager và logging | HTTPS 443 | Lấy cấu hình bí mật và gửi log |

Không nên mở mọi cổng từ mọi địa chỉ để “cho chắc”. Mỗi quy tắc cần có nguồn, đích, giao thức, cổng và lý do rõ ràng. Nếu dịch vụ chỉ nhận lưu lượng từ load balancer, quy tắc inbound nên tham chiếu nhóm bảo mật của load balancer hoặc một nguồn mạng được kiểm soát tương đương.

Khi thiết kế CIDR, cần tránh các dải địa chỉ chồng lấn giữa VPC/VNet, mạng tại văn phòng, mạng VPN và môi trường khác có thể kết nối trong tương lai. Chia subnet nên dựa trên nhu cầu địa chỉ, vùng sẵn sàng, loại workload và ranh giới bảo mật. Không cần tạo quá nhiều subnet nhỏ nếu chúng không phục vụ yêu cầu vận hành cụ thể.

Các thành phần như NAT Gateway, firewall tập trung và private endpoint cần được thêm khi luồng kết nối yêu cầu. Ví dụ, máy chủ trong subnet private cần truy cập kho package công cộng có thể cần đường ra Internet được kiểm soát; nếu chỉ truy cập dịch vụ cloud nội bộ, private endpoint có thể phù hợp hơn. Quyết định này ảnh hưởng đến chi phí, bề mặt tấn công và cách quan sát lưu lượng.

## 4. Gắn quyền với đúng danh tính và đúng tài nguyên

Một chính sách quyền tốt giới hạn theo bốn chiều:

1. **Chủ thể:** người hoặc workload nào nhận quyền?
2. **Hành động:** chủ thể được thực hiện thao tác nào, chẳng hạn đọc, ghi, khởi động hoặc xóa?
3. **Tài nguyên:** quyền áp dụng lên đối tượng cụ thể nào?
4. **Điều kiện:** quyền có giới hạn theo môi trường, thời gian, mạng nguồn hoặc thuộc tính nào không?

Ví dụ, pipeline triển khai ứng dụng dev có thể được phép cập nhật nhóm tài nguyên dev, nhưng không được sửa mạng lõi hoặc tài nguyên production. Máy chủ ứng dụng chỉ được đọc một đường dẫn bí mật và ghi log vào một nhóm log đã định danh.

Nên áp dụng các nguyên tắc sau:

- Cấp quyền tối thiểu đủ để hoàn thành nhiệm vụ.
- Tách quyền người dùng, quyền pipeline và quyền workload.
- Ưu tiên danh tính liên kết hoặc thông tin xác thực ngắn hạn thay cho khóa truy cập dài hạn.
- Giới hạn phạm vi tài nguyên bằng ARN, resource ID, project, subscription, resource group hoặc cơ chế tương đương của nhà cung cấp.
- Tách quyền đọc/plan khỏi quyền apply khi quy trình và nền tảng hỗ trợ.
- Ghi nhận và rà soát định kỳ các quyền rộng, quyền không còn sử dụng và quan hệ tin cậy.
- Không lưu bí mật trong mã nguồn, tệp biến được commit hoặc đầu ra CI/CD có quyền truy cập rộng.

Một điểm dễ bỏ sót là quyền của pipeline tạo hạ tầng khác với quyền của ứng dụng chạy trên máy chủ. Pipeline có thể cần quyền tạo subnet, instance và role; ứng dụng trên instance thường chỉ cần quyền đọc cấu hình, ghi log hoặc truy cập một dịch vụ dữ liệu. Không nên gắn quyền triển khai rộng cho workload chỉ vì việc đó giúp cấu hình ban đầu đơn giản hơn.

## 5. Ví dụ mô hình IaC với Terraform

Ví dụ sau minh họa một phần mô hình AWS: tạo mạng riêng, subnet, security group, role cho workload và máy chủ ứng dụng. Đây là đoạn mã học tập để thể hiện quan hệ giữa các tài nguyên; một hệ thống production cần bổ sung các biến đầu vào, image đã kiểm chứng, mã hóa lưu trữ, logging, giám sát, backup và quy tắc mạng phù hợp với kiến trúc.

```hcl
resource "aws_vpc" "app" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "app-vpc"
    Environment = "dev"
  }
}

resource "aws_subnet" "app_private" {
  vpc_id            = aws_vpc.app.id
  cidr_block        = "10.20.2.0/24"
  availability_zone = "ap-southeast-1a"

  tags = {
    Name = "app-private-a"
  }
}

resource "aws_security_group" "app" {
  name        = "app-server"
  description = "Allow application traffic from approved source"
  vpc_id      = aws_vpc.app.id

  ingress {
    description = "Application traffic from the internal load balancer"
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = ["10.20.10.0/24"]
  }

  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}

resource "aws_iam_role" "app" {
  name = "app-workload-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_instance_profile" "app" {
  name = "app-workload-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                    = var.approved_ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app_private.id
  vpc_security_group_ids = [aws_security_group.app.id]
  iam_instance_profile   = aws_iam_instance_profile.app.name

  tags = {
    Name        = "app-server"
    Environment = "dev"
  }
}
```

Trong ví dụ:

- `aws_subnet.app_private` tham chiếu `aws_vpc.app.id`, vì vậy subnet phụ thuộc vào mạng.
- `aws_security_group.app` dùng cùng VPC để xác định phạm vi áp dụng của quy tắc lọc lưu lượng.
- `aws_instance.app` tham chiếu subnet, security group và instance profile; Terraform có thể suy ra các quan hệ phụ thuộc này.
- `aws_iam_role.app` định nghĩa workload nào được phép đảm nhận role. Chính sách quyền cho các thao tác cụ thể cần được gắn riêng và giới hạn theo tài nguyên cần dùng.
- `var.approved_ami_id` và `var.instance_type` là đầu vào cần được khai báo, kiểm tra và cung cấp theo môi trường.

Ví dụ security group dùng CIDR nội bộ để làm rõ luồng mạng, nhưng trong môi trường thực tế nên ưu tiên tham chiếu security group nguồn hoặc cơ chế định danh nguồn tương đương khi phù hợp. Quy tắc egress cũng cần được điều chỉnh theo dịch vụ đích thực sự cần truy cập; không nên coi dải CIDR trong ví dụ là chính sách hoàn chỉnh. Đoạn mã chưa tạo route table, Internet/NAT Gateway hay load balancer, vì các thành phần đó phụ thuộc vào mục tiêu kết nối của môi trường.

Để áp dụng mô hình này trong dự án, nên tách các giá trị thay đổi theo môi trường thành biến, dùng module cho các thành phần lặp lại và quản lý phiên bản provider. State cần được lưu trong backend an toàn có kiểm soát truy cập và khóa phù hợp. Bí mật nên được truy xuất từ secret manager bằng danh tính workload, không truyền dưới dạng chuỗi cố định trong mã.

## 6. Tổ chức mô hình theo module và môi trường

Một cấu trúc đơn giản có thể tách module nền tảng khỏi cấu hình môi trường:

```text
infra/
  modules/
    network/
    application-server/
    workload-identity/
  environments/
    dev/
      main.tf
      variables.tf
      terraform.tfvars.example
    staging/
      main.tf
      variables.tf
    production/
      main.tf
      variables.tf
```

Module `network` có thể xuất ra VPC ID và subnet ID; module `application-server` nhận các ID đó làm đầu vào; module `workload-identity` tạo role và chính sách cho ứng dụng. Cấu hình của từng môi trường kết nối module với giá trị riêng như CIDR, loại máy, image, số lượng máy và chính sách truy cập.

Không nên tạo module chỉ để bọc một tài nguyên đơn giản nếu việc đó làm giao diện khó hiểu. Một module có ích khi nó đóng gói một nhóm tài nguyên có ý nghĩa, có đầu vào và đầu ra rõ ràng, có thể tái sử dụng hoặc được quản lý như một đơn vị. Module nên tránh ẩn các quyền rộng hoặc quy tắc mạng quan trọng khỏi người rà soát.

## 7. Kiểm tra mô hình trước khi triển khai

Trước khi apply, cần xác minh cả cấu trúc tài nguyên lẫn hành vi mà mô hình cho phép:

| Câu hỏi kiểm tra | Điều cần xác nhận |
|---|---|
| Mạng có phân chia đúng ranh giới không? | CIDR không chồng lấn, subnet đúng vùng và đúng loại |
| Luồng mạng có được giới hạn không? | Chỉ mở nguồn, đích, giao thức và cổng cần thiết |
| Máy chủ có cấu hình đủ để vận hành không? | Image, kích thước, subnet, lưu trữ, bootstrap và health check rõ ràng |
| Workload có danh tính riêng không? | Role hoặc danh tính gắn đúng workload, không dùng tài khoản dùng chung |
| Quyền có đúng phạm vi không? | Chỉ cho phép hành động và tài nguyên cần thiết |
| Quan hệ phụ thuộc có rõ không? | Dùng tham chiếu đầu ra, tránh ID hard-code và phụ thuộc dư thừa |
| Tài nguyên có thể thay thế an toàn không? | Dữ liệu bền vững được lưu riêng, có backup và phương án phục hồi |
| Mô hình có thể lặp lại không? | Phiên bản provider/module, biến môi trường và state được quản lý |

Pipeline có thể chạy định dạng, validate, phân tích tĩnh, kiểm tra chính sách và tạo plan. Người rà soát cần đọc các hành động tạo, cập nhật, thay thế hoặc xóa; đặc biệt chú ý thay đổi subnet, route, security group, role và policy vì chúng có thể làm gián đoạn kết nối hoặc mở rộng quyền ngoài dự kiến.

Sau khi apply, kiểm tra tài nguyên tồn tại đúng mạng và vùng, máy chủ nhận đúng security group và danh tính, ứng dụng chỉ truy cập được dịch vụ cần thiết, đồng thời log và cảnh báo hoạt động. Một plan không có lỗi cú pháp chưa chứng minh mô hình an toàn; cần xác minh luồng mạng và quyền bằng kiểm thử thực tế hoặc công cụ đánh giá chính sách.

## 8. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Đặt máy chủ trực tiếp trong subnet public dù không cần truy cập trực tiếp | Tăng bề mặt tấn công | Đặt workload ở subnet private và chỉ công khai điểm vào cần thiết |
| Mở mọi cổng từ `0.0.0.0/0` | Cho phép nguồn không mong muốn tiếp cận dịch vụ | Giới hạn nguồn, cổng và giao thức theo luồng ứng dụng |
| Gắn quyền quản trị rộng cho máy chủ | Nếu workload bị xâm nhập, phạm vi ảnh hưởng rất lớn | Dùng role riêng và policy tối thiểu |
| Dùng một tài khoản chung cho người và pipeline | Khó truy vết và khó giới hạn trách nhiệm | Tách danh tính con người, pipeline và workload |
| Chép cứng ID tài nguyên | Môi trường mới khó tái tạo, dễ tham chiếu nhầm | Dùng output và tham chiếu tài nguyên |
| Khai báo quá nhiều phụ thuộc tường minh | Đồ thị triển khai phức tạp, giảm khả năng cập nhật độc lập | Chỉ khai báo phụ thuộc cần thiết và ưu tiên tham chiếu dữ liệu |
| Lưu dữ liệu quan trọng trên máy chủ có thể thay thế | Có thể mất dữ liệu khi tái tạo máy | Tách dữ liệu bền vững và có backup/restore |
| Đưa bí mật vào user data hoặc file biến trong Git | Bí mật có thể xuất hiện trong state, log hoặc lịch sử mã | Dùng secret manager và danh tính workload |

Một mô hình tối thiểu tốt không phải là mô hình có ít tài nguyên nhất bằng mọi giá. Đó là mô hình chỉ chứa các thành phần cần thiết để đáp ứng yêu cầu, thể hiện rõ luồng mạng và quyền truy cập, đồng thời có đủ quan hệ để IaC quản lý vòng đời tài nguyên một cách dự đoán được. Khi mạng, máy chủ và danh tính được mô tả cùng nhau, nhóm có thể hiểu hệ thống đang gồm những gì, vì sao các thành phần được kết nối và thay đổi nào có thể ảnh hưởng đến môi trường.
