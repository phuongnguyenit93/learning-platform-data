# Chuyển một yêu cầu hạ tầng nhỏ thành mô hình tài nguyên

Một yêu cầu hạ tầng thường được mô tả bằng ngôn ngữ vận hành: “cần một dịch vụ nội bộ”, “không được truy cập trực tiếp từ Internet”, “ứng dụng cần đọc một bí mật” hoặc “log phải được lưu trong 30 ngày”. Để triển khai bằng Infrastructure as Code (IaC), nhóm cần chuyển những câu đó thành tài nguyên, thuộc tính, quan hệ phụ thuộc, ranh giới quản lý và điều kiện kiểm tra được.

Quá trình mô hình hóa giúp tránh viết mã theo phỏng đoán. Trước khi chọn resource type hoặc module, cần làm rõ mục tiêu, phạm vi và các ràng buộc. Sau đó lập danh sách tài nguyên, xác định dữ liệu đầu vào/đầu ra, thể hiện dependency và kiểm tra plan để bảo đảm mô hình phản ánh đúng yêu cầu.

## 1. Bắt đầu từ yêu cầu, không bắt đầu từ resource type

Giả sử nhóm nhận yêu cầu sau:

> Triển khai một máy chủ cho API nội bộ của ứng dụng `orders` trong môi trường dev. Máy chủ nằm trong subnet riêng của VPC hiện có, không có public IP. Chỉ load balancer nội bộ được phép gửi traffic đến cổng ứng dụng 8080. Ứng dụng cần đọc một secret có sẵn từ Secret Manager và gửi log lên CloudWatch. Root disk phải được mã hóa. Tài nguyên cần có tag nhận diện dịch vụ, môi trường và nhóm phụ trách.

Yêu cầu này đã nêu hành vi mong muốn nhưng chưa đủ để viết cấu hình. Cần hỏi hoặc xác nhận thêm:

- VPC, private subnet và security group của load balancer nào sẽ được sử dụng?
- AMI/image nào đã được phê duyệt? Image có sẵn runtime và log agent chưa?
- Loại instance, dung lượng disk và kiến trúc CPU nào phù hợp?
- Secret nào được đọc, ARN/path cụ thể là gì và ứng dụng cần quyền nào?
- Log group có được tạo mới không? Retention bao lâu?
- Máy chủ cần truy cập endpoint nào khi outbound? Có VPC endpoint hay phải qua NAT?
- Ai sở hữu resource và ai phê duyệt thay đổi môi trường dev?
- Có yêu cầu backup, patching, monitoring hoặc autoscaling nào nằm ngoài phạm vi ban đầu không?

Không nên tự điền những giá trị ảnh hưởng đến bảo mật, chi phí hoặc kết nối khi chưa có căn cứ. Nếu chưa biết, ghi thành giả định cần xác nhận và giữ chúng ở dạng input rõ ràng.

## 2. Chuyển câu chữ thành tiêu chí có thể kiểm chứng

Tách yêu cầu thành kết quả mong muốn và cách xác minh:

| Yêu cầu | Diễn giải kỹ thuật | Tiêu chí xác minh |
|---|---|---|
| API nội bộ | Một EC2 instance chạy ứng dụng orders | Instance ở trạng thái running và ứng dụng sẵn sàng |
| Nằm trong subnet riêng | Instance dùng subnet private của VPC hiện có | Subnet ID đúng; không có public IP |
| Chỉ load balancer truy cập cổng 8080 | Ingress rule tham chiếu security group của load balancer | Traffic từ LB được phép; nguồn khác bị chặn |
| Đọc một secret | Instance profile có quyền đọc đúng secret ARN | Workload identity đọc được secret cần thiết và không đọc được secret khác |
| Gửi log lên CloudWatch | Log group tồn tại và instance có quyền ghi log | Log agent gửi được log; retention đúng |
| Root disk mã hóa | EBS root volume bật encryption | Thuộc tính encryption bật và dùng key được phép |
| Có tag ownership | Tài nguyên mang metadata bắt buộc | Kiểm tra tag trên các resource cần quản lý |

Tiêu chí nên mô tả trạng thái có thể quan sát được, không chỉ lặp lại câu chữ ban đầu. “An toàn” hoặc “đủ nhanh” là các mục tiêu quá rộng nếu chưa có ngưỡng, nguồn kiểm tra và người xác nhận.

## 3. Phân loại điều kiện bắt buộc, tham số và giả định

Một yêu cầu thường có ba loại thông tin:

- **Ràng buộc bắt buộc:** không có public IP, chỉ LB được truy cập port 8080, disk được mã hóa, secret access theo least privilege.
- **Tham số có thể thay đổi:** AMI ID, instance type, subnet ID, secret ARN, retention, tên resource và tag.
- **Giả định cần xác nhận:** VPC và subnet đã tồn tại, LB đã được triển khai, image có log agent, DNS và outbound endpoint đã sẵn sàng.

Việc phân loại này quyết định cách biểu diễn trong IaC:

| Loại | Cách thể hiện |
|---|---|
| Ràng buộc bắt buộc | Resource argument, validation, policy-as-code hoặc kiểm tra sau apply |
| Tham số theo môi trường | Input variable hoặc object cấu hình |
| Giá trị dùng chung đã được quản lý nơi khác | Input ID/ARN hoặc data source chỉ đọc |
| Giả định chưa xác minh | Ghi rõ trong thiết kế và không biến thành default ngầm |

Không nên tạo biến boolean cho mọi yêu cầu bắt buộc. Ví dụ, nếu máy chủ tuyệt đối không được có public IP trong module này, có thể cố định `associate_public_ip_address = false` thay vì cho caller tùy ý bật/tắt. Ràng buộc an toàn nên được bảo vệ ở nơi phù hợp.

## 4. Lập danh sách tài nguyên cần thiết

Từ yêu cầu mẫu, có thể xây dựng một resource inventory ban đầu:

| Tài nguyên | Vai trò | Quản lý trong module này? |
|---|---|---|
| VPC | Mạng nền tảng | Không, dùng ID của VPC hiện có |
| Private subnet | Vị trí triển khai máy chủ | Không, dùng subnet ID đã được cấp |
| Load balancer và security group | Điểm vào nội bộ | Không, nhận security group ID làm input |
| Application security group | Chỉ cho phép traffic từ LB đến port 8080 | Có |
| IAM role và instance profile | Danh tính runtime của máy chủ | Có |
| IAM policy đọc secret | Cấp quyền đến đúng secret ARN | Có |
| CloudWatch log group | Lưu log ứng dụng | Có, nếu nhóm ứng dụng chịu trách nhiệm vòng đời log group |
| EC2 instance và root volume | Chạy ứng dụng | Có |

Danh sách này giúp xác định ranh giới module. Module ứng dụng không nên tự tạo lại VPC hoặc load balancer nếu những thành phần đó đã do nhóm nền tảng quản lý. Việc truyền ID từ tài nguyên hiện hữu làm rõ dependency mà không tạo quyền sở hữu trùng lặp.

## 5. Xác định quan hệ phụ thuộc

Resource model không chỉ là danh sách resource. Cần thể hiện thứ tự và quan hệ dữ liệu giữa chúng.

```mermaid
flowchart TD
    VPC[VPC hiện có] --> SUBNET[Private subnet hiện có]
    LB[Load balancer SG hiện có] --> APP_SG[Application security group]
    SUBNET --> EC2[EC2 application]
    APP_SG --> EC2
    ROLE[IAM role] --> PROFILE[Instance profile]
    SECRET[Secret ARN hiện có] --> SECRET_POLICY[Policy đọc secret]
    ROLE --> SECRET_POLICY
    LOG[CloudWatch log group] --> LOG_POLICY[Policy ghi log]
    ROLE --> LOG_POLICY
    PROFILE --> EC2
    SECRET_POLICY --> EC2
    LOG_POLICY --> EC2
```

Trong Terraform, tham chiếu thuộc tính của resource khác thường tự tạo dependency. Ví dụ `subnet_id = var.private_subnet_id` là input đã được cấp từ bên ngoài; Terraform không biết cách tạo subnet và không quản lý vòng đời của nó. `iam_instance_profile = aws_iam_instance_profile.app.name` tạo dependency giữa instance và instance profile.

Chỉ dùng `depends_on` khi quan hệ cần thiết không thể hiện qua tham chiếu dữ liệu. Không thêm `depends_on` tràn lan vì nó có thể làm đồ thị phụ thuộc phức tạp và khiến plan ít chính xác hơn.

## 6. Chọn ranh giới module và state

Một module tốt đóng gói một năng lực có ý nghĩa. Trong ví dụ, module `internal-app-instance` có thể chịu trách nhiệm tạo instance, security group, runtime role, log group và các policy liên quan. VPC, subnet và load balancer là dependency bên ngoài.

Ví dụ cấu trúc:

```text
infra/
  modules/
    internal-app-instance/
      main.tf
      variables.tf
      outputs.tf
  environments/
    dev/
      main.tf
      backend.tf
      terraform.tfvars
```

Root module `environments/dev` gọi module và cung cấp ID của hạ tầng nền tảng. State của root module dev nên được cô lập theo môi trường và backend key. Không đặt nhiều hệ thống có vòng đời, quyền sở hữu hoặc blast radius khác nhau vào cùng một state chỉ vì chúng nằm trong một ứng dụng.

Nếu VPC và load balancer đã được quản lý trong state khác, module ứng dụng chỉ tiêu thụ output hoặc input ID. Việc chia state cần tính đến thứ tự triển khai và quyền đọc output, nhưng không nên tạo dependency vòng giữa các root module.

## 7. Thiết kế input và output

Input nên đại diện cho những giá trị caller thực sự cần quyết định. Không đưa mọi thuộc tính provider thành biến nếu chúng không cần tùy chỉnh.

Ví dụ `variables.tf`:

```hcl
variable "name" {
  description = "Tên workload"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "vpc_id" {
  description = "ID của VPC đã tồn tại"
  type        = string
}

variable "private_subnet_id" {
  description = "ID của private subnet được phê duyệt"
  type        = string
}

variable "load_balancer_security_group_id" {
  description = "Security group của load balancer nội bộ"
  type        = string
}

variable "ami_id" {
  description = "AMI đã được kiểm tra và phê duyệt"
  type        = string
}

variable "instance_type" {
  description = "Loại instance theo sizing đã duyệt"
  type        = string
  default     = "t3.small"
}

variable "secret_arn" {
  description = "ARN của secret mà workload được phép đọc"
  type        = string
}
```

Output nên công bố thông tin mà root module hoặc bước xác minh cần, chẳng hạn instance ID, private IP và security group ID. Không xuất password, token hoặc private key. Nếu output có thể chứa dữ liệu nhạy cảm, cần đánh dấu `sensitive` và vẫn bảo vệ state/backend.

## 8. Mô hình hóa các resource cốt lõi bằng HCL

Đoạn mã dưới đây minh họa cách ánh xạ một phần yêu cầu sang AWS resources. Đây là phần lõi để học cách mô hình hóa, chưa phải module production hoàn chỉnh; cần bổ sung provider configuration, outbound rules, logging agent, AMI bootstrap và các policy tổ chức trước khi triển khai thực tế.

### 8.1. Security group cho ứng dụng

```hcl
resource "aws_security_group" "app" {
  name        = "${var.name}-${var.environment}-app"
  description = "Allow application traffic only from the internal load balancer"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Application traffic from internal load balancer"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  tags = {
    Name        = "${var.name}-${var.environment}-app"
    Service     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Ingress tham chiếu security group của load balancer thay vì mở port 8080 cho toàn bộ Internet. Cần xác minh load balancer thực sự nằm trong thiết kế mạng được duyệt và có thể kết nối đến instance.

Ví dụ chưa khai báo egress rule. Trong cấu hình thực tế, cần xác định các đích outbound cần thiết như Secret Manager, CloudWatch Logs, DNS và dịch vụ phụ thuộc. Ưu tiên VPC endpoints hoặc đích mạng giới hạn; tránh mở toàn bộ outbound nếu không có yêu cầu và đánh giá phù hợp.

### 8.2. Runtime role chỉ đọc một secret

```hcl
resource "aws_iam_role" "app" {
  name = "${var.name}-${var.environment}-runtime"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "read_secret" {
  name = "read-one-secret"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = var.secret_arn
    }]
  })
}

resource "aws_iam_instance_profile" "app" {
  name = "${var.name}-${var.environment}-profile"
  role = aws_iam_role.app.name
}
```

Policy chỉ cấp `GetSecretValue` cho một ARN. Nếu secret được mã hóa bằng customer-managed KMS key, có thể cần quyền `kms:Decrypt` trên đúng key và key policy tương ứng. Không đưa secret value vào Terraform variable hoặc user data; instance nên dùng instance profile để đọc secret khi runtime.

### 8.3. Log group và quyền ghi log

```hcl
resource "aws_cloudwatch_log_group" "app" {
  name              = "/apps/${var.environment}/${var.name}"
  retention_in_days = 30

  tags = {
    Service     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_iam_role_policy" "write_logs" {
  name = "write-application-logs"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ]
      Resource = "${aws_cloudwatch_log_group.app.arn}:*"
    }]
  })
}
```

IAM policy tham chiếu ARN của log group nên Terraform hiểu dependency giữa log group và policy. Cần kiểm tra agent trên AMI có thể tạo log stream và gửi log đúng định dạng; tạo log group không tự cài hoặc cấu hình agent.

### 8.4. EC2 instance

```hcl
resource "aws_instance" "app" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  vpc_security_group_ids      = [aws_security_group.app.id]
  iam_instance_profile        = aws_iam_instance_profile.app.name
  associate_public_ip_address = false

  metadata_options {
    http_tokens = "required"
  }

  root_block_device {
    encrypted = true
  }

  tags = {
    Name        = "${var.name}-${var.environment}"
    Service     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  depends_on = [
    aws_iam_role_policy.read_secret,
    aws_iam_role_policy.write_logs
  ]
}
```

Instance không được gán public IP và yêu cầu IMDSv2. Root volume được mã hóa. `depends_on` thể hiện chính sách chờ các role policy được gắn trước khi tạo instance; trong thực tế IAM vẫn có thể cần thời gian lan truyền và bootstrap cần xử lý retry.

Nếu organization yêu cầu customer-managed KMS key, cần thêm input key ARN và cấu hình encryption phù hợp. Không giả định `encrypted = true` luôn chọn đúng key theo chính sách tổ chức.

## 9. Xác định phần nào là input, data source và resource do module sở hữu

Khi chuyển yêu cầu thành mô hình, cần chọn đúng cách tham chiếu tài nguyên:

- **Input variable:** dùng khi caller cung cấp một giá trị hoặc định danh đã được xác nhận, ví dụ subnet ID và load balancer security group ID.
- **Data source:** dùng khi module cần đọc thông tin từ provider mà không sở hữu vòng đời tài nguyên, ví dụ truy vấn subnet theo ID hoặc lấy thông tin AMI đã tồn tại.
- **Managed resource:** dùng khi module chịu trách nhiệm tạo, cập nhật và xóa tài nguyên, ví dụ application security group và EC2 instance.
- **Output:** dùng để công bố kết quả cần cho module gọi hoặc bước xác minh, ví dụ instance ID và private IP.

Không nên tạo managed resource cho một VPC đã được nhóm nền tảng quản lý. Cũng không nên dùng data source chỉ để lách việc xác định ownership nếu resource thực sự thuộc trách nhiệm module. Ranh giới sở hữu phải được thể hiện rõ.

## 10. Xem xét state và vòng đời tài nguyên

State của root module dev sẽ quản lý các resource mà module ứng dụng tạo ra. Các tài nguyên nền tảng được truyền vào như VPC, subnet và load balancer security group vẫn thuộc state hoặc hệ thống quản lý khác.

Trước khi triển khai, cần xác định:

- Backend và key riêng cho môi trường dev.
- Danh tính CI có quyền đọc/ghi đúng state và lock.
- Quyền provider chỉ quản lý resource trong phạm vi ứng dụng.
- Cách backup và bảo vệ state vì state có thể chứa thuộc tính nhạy cảm.
- Ai được phép destroy instance, role, security group và log group.
- Retention log có phù hợp yêu cầu vận hành và tuân thủ không.

Không nên dùng cùng một state cho dev và production chỉ để tái sử dụng module. Cùng module có thể được gọi từ nhiều root module, mỗi root module có state và tham số riêng.

## 11. Chạy kiểm tra và review plan

Sau khi viết cấu hình, thực hiện các kiểm tra theo đúng root module và môi trường:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

Các lệnh trên kiểm tra format và tính hợp lệ của cấu hình, không chứng minh resource có thể tạo thành công trong cloud. Với plan thực tế, cần khởi tạo đúng backend, dùng danh tính và tham số được phê duyệt:

```bash
terraform init
terraform plan \
  -var-file="terraform.tfvars" \
  -out="dev.tfplan"
```

Review plan theo từng yêu cầu:

- Chỉ tạo resource dự kiến trong phạm vi module.
- Instance thuộc đúng private subnet và không có public IP.
- Security group chỉ cho phép port 8080 từ LB security group.
- IAM policy chỉ đọc đúng secret ARN và ghi đúng log group.
- Root volume bật encryption và metadata service yêu cầu token.
- Không có destroy/replace tài nguyên nền tảng hoặc tài nguyên ngoài phạm vi.
- Output không tiết lộ secret.

Plan là bản dự kiến, không phải bằng chứng hệ thống đã hoạt động. Saved plan có thể chứa dữ liệu nhạy cảm; lưu trong artifact store có phân quyền và apply đúng artifact đã được review.

## 12. Kiểm thử sau khi triển khai

Sau apply, xác minh trạng thái thực tế bằng tiêu chí đã chuyển từ yêu cầu ban đầu:

| Kiểm tra | Cách xác minh |
|---|---|
| Instance đúng subnet | Kiểm tra subnet ID qua provider/API |
| Không có public IP | Kiểm tra thuộc tính public IP và đường truy cập từ Internet |
| Chỉ LB được kết nối | Kiểm tra security group rule và thử kết nối từ nguồn hợp lệ/không hợp lệ |
| Secret access | Dùng instance profile để đọc đúng secret; xác nhận quyền đọc secret khác bị từ chối |
| Log delivery | Kiểm tra log stream và sự kiện mới trong log group |
| Disk encryption | Kiểm tra root volume encryption và key được sử dụng |
| Ứng dụng sẵn sàng | Health/readiness endpoint và smoke test qua LB nội bộ |
| Metadata | Kiểm tra tag bắt buộc trên resource |

Nếu test secret access, không in secret value vào log hoặc terminal. Chỉ xác nhận ứng dụng đọc được giá trị và dùng nó theo chức năng cần thiết. Với bài kiểm tra kết nối, xác minh cả trường hợp được phép lẫn bị chặn.

## 13. Đánh giá drift và thay đổi ngoài ý muốn

Sau khi triển khai, tài nguyên thực tế có thể bị sửa qua console hoặc công cụ khác. Chạy plan định kỳ để phát hiện khác biệt, nhưng phải phân biệt drift trái phép với thuộc tính được runtime controller quản lý.

Ví dụ:

- Nếu ai đó mở ingress từ `0.0.0.0/0`, plan có thể đề xuất xóa rule đó; cần điều tra audit log và hoàn nguyên theo quy trình.
- Nếu autoscaler quản lý số lượng instance, không nên để Terraform liên tục ghi đè desired capacity; phải phân định owner thuộc tính.
- Nếu một đội thay AMI hoặc instance type thủ công, quyết định giữ hay hoàn nguyên cần được đưa vào mã và review.

Mô hình resource cần được cập nhật khi yêu cầu thay đổi có chủ đích. Không dùng `ignore_changes` rộng để che các diff chưa được hiểu.

## 14. Từ yêu cầu đến resource model: quy trình thực hành

Có thể áp dụng quy trình sau cho một yêu cầu hạ tầng nhỏ:

1. **Viết lại yêu cầu:** diễn đạt kết quả cần đạt bằng câu có thể kiểm chứng.
2. **Làm rõ phạm vi:** môi trường, account/project, region, dữ liệu và hệ thống liên quan.
3. **Phân loại thông tin:** ràng buộc bắt buộc, tham số thay đổi và giả định cần xác nhận.
4. **Lập inventory:** phân biệt tài nguyên đã tồn tại với tài nguyên cần tạo mới.
5. **Chọn resource:** ánh xạ từng yêu cầu sang resource, data source, input hoặc output.
6. **Xác định ownership:** công cụ nào được phép ghi từng tài nguyên/thuộc tính.
7. **Vẽ dependency:** thể hiện resource nào cần có trước và dữ liệu nào được truyền giữa chúng.
8. **Chọn module/state boundary:** gom các resource có cùng trách nhiệm và vòng đời.
9. **Viết HCL:** khai báo input, resource, policy và output tối thiểu cần thiết.
10. **Kiểm tra plan:** xác minh hành động và thuộc tính đúng với yêu cầu.
11. **Kiểm thử sau apply:** xác minh trạng thái, kết nối, quyền và hành vi ứng dụng.
12. **Ghi nhận vận hành:** lưu owner, backend, cách phát hiện drift và quy trình thay đổi.

## 15. Mẫu worksheet để mô hình hóa yêu cầu mới

Trước khi viết HCL, có thể điền bảng sau:

| Câu hỏi | Nội dung cần ghi |
|---|---|
| Mục tiêu nghiệp vụ | Dịch vụ hoặc khả năng cần cung cấp |
| Môi trường/phạm vi | Account, project, region, dev/staging/production |
| Ràng buộc bắt buộc | Network, IAM, encryption, availability, data retention |
| Tham số | Kích thước, số lượng, ID, tên, endpoint, retention |
| Hạ tầng đã tồn tại | VPC, subnet, identity, DNS, registry, shared services |
| Resource cần tạo | Resource type và lý do cần có |
| Dependency | Quan hệ tạo trước/sau và input/output giữa thành phần |
| Owner | Service owner, resource owner, data owner và approver |
| Công cụ quản lý | Terraform, GitOps, Ansible, controller hoặc công cụ khác |
| State/backend | Root module, state key, quyền đọc/ghi và backup |
| Tiêu chí plan | Hành động được phép, hành động cần review/chặn |
| Tiêu chí kiểm thử | Cách xác minh resource, security, connectivity và behavior |
| Drift handling | Cách phát hiện và quyết định giữ/hoàn nguyên thay đổi |

Worksheet không thay thế thiết kế chi tiết, nhưng giúp phát hiện sớm câu hỏi chưa được trả lời trước khi mã hóa quyết định vào HCL.

## 16. Những lỗi thường gặp khi chuyển yêu cầu thành resource model

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Viết HCL ngay từ câu mô tả mơ hồ | Tự tạo giả định về mạng, quyền hoặc chi phí | Làm rõ tiêu chí và input trước |
| Tạo lại resource nền tảng đã tồn tại | Trùng lặp hoặc xung đột ownership | Kiểm kê và truyền ID/data source |
| Gom mọi thứ vào một module lớn | Khó tái sử dụng và khó review | Chọn ranh giới theo năng lực/vòng đời |
| Không vẽ dependency | Thiếu thứ tự hoặc tham chiếu sai | Lập dependency graph và dùng resource references |
| Mở ingress/egress rộng cho tiện | Tăng bề mặt tấn công | Giới hạn nguồn, đích, protocol và port |
| Truyền secret value vào Terraform không cần thiết | Secret có thể xuất hiện trong plan/state | Dùng secret reference và workload identity |
| Chỉ kiểm tra `terraform validate` | Không biết plan có replace/destroy hay không | Review plan và kiểm tra sau apply |
| Không xác định state owner | Nhiều công cụ có thể ghi cùng resource | Chọn một authoritative writer |
| Không có tiêu chí post-apply | Resource tạo xong nhưng dịch vụ chưa hoạt động | Viết smoke test và acceptance criteria |

## 17. Danh sách kiểm tra hoàn thành mô hình

- [ ] Yêu cầu đã được chuyển thành tiêu chí kỹ thuật có thể kiểm chứng.
- [ ] Ràng buộc bắt buộc, tham số và giả định được phân loại rõ.
- [ ] Hạ tầng hiện có được phân biệt với resource cần tạo mới.
- [ ] Mỗi resource có vai trò và owner rõ ràng.
- [ ] Dependency graph thể hiện các quan hệ cần thiết.
- [ ] Input/output chỉ chứa thông tin cần cho module caller.
- [ ] Secret được tham chiếu an toàn và quyền được giới hạn.
- [ ] State/backend được cô lập theo môi trường và quyền sở hữu.
- [ ] Plan không có hành động ngoài dự kiến hoặc replacement chưa được giải thích.
- [ ] Policy, network, IAM, encryption và tagging được kiểm tra.
- [ ] Có tiêu chí post-apply cho resource, connectivity và application behavior.
- [ ] Có cách theo dõi drift và quy trình thay đổi sau triển khai.

Chuyển một yêu cầu hạ tầng nhỏ thành mô hình tài nguyên là quá trình làm rõ ý định trước khi chọn công cụ và resource type. Khi yêu cầu được phân rã thành ràng buộc, tham số, resource, dependency, ownership và tiêu chí kiểm thử, mã IaC sẽ phản ánh đúng hệ thống cần xây dựng. Plan và xác minh sau apply giúp kiểm tra mô hình đó trước và sau khi tác động đến hạ tầng thật.
