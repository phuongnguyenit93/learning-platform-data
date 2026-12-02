# Mô hình hóa máy chủ, đĩa, nhóm máy và tài nguyên lưu trữ

## 1. Từ nhu cầu ứng dụng đến tài nguyên compute và storage

Một workload thường cần nhiều thành phần hạ tầng cùng lúc: máy chủ để chạy tiến trình, đĩa để lưu hệ điều hành và dữ liệu, nhóm máy để mở rộng hoặc thay thế instance, cùng dịch vụ lưu trữ dùng chung hoặc lưu trữ đối tượng. Terraform mô hình hóa các thành phần này thành resource, data source và module có quan hệ phụ thuộc rõ ràng.

Thiết kế tốt bắt đầu từ yêu cầu vận hành:

- Workload cần bao nhiêu CPU, RAM và loại kiến trúc máy?
- Máy chủ là đơn lẻ, cố định hay thuộc nhóm có khả năng tự mở rộng?
- Dữ liệu nằm trên root disk, block volume, file system hay object storage?
- Dữ liệu có cần tồn tại khi instance bị thay thế không?
- Dung lượng, hiệu năng, encryption, backup và retention cần đáp ứng mức nào?
- Khi scale hoặc deploy phiên bản mới, tài nguyên nào được tạo, giữ lại hoặc xóa?

Trong bài này, ví dụ dùng AWS provider để minh họa các resource phổ biến. Các khái niệm tương tự có ở Azure và Google Cloud, nhưng tên resource, giới hạn kích thước, semantics lifecycle và cách liên kết tài nguyên phụ thuộc provider.

## 2. Phân biệt các loại compute và storage

| Nhóm | Mục đích | Ví dụ AWS Terraform resource |
| --- | --- | --- |
| Virtual machine | Chạy workload trên máy ảo | `aws_instance` |
| Launch template | Mẫu cấu hình máy dùng cho nhóm máy | `aws_launch_template` |
| Auto Scaling Group | Duy trì và điều chỉnh số lượng máy | `aws_autoscaling_group` |
| Block storage | Đĩa block gắn với máy hoặc workload | `aws_ebs_volume`, `aws_volume_attachment` |
| Object storage | Lưu object theo bucket/key | `aws_s3_bucket` và các resource cấu hình bucket |
| Shared file storage | File system dùng chung qua network | `aws_efs_file_system`, `aws_efs_mount_target` |
| Snapshot/backup | Bảo vệ và phục hồi dữ liệu | EBS snapshot hoặc AWS Backup resources |

Không nên chọn storage chỉ dựa vào tên dịch vụ. Block storage phù hợp với filesystem và database cần block device; object storage phù hợp với object/API và khả năng mở rộng; shared file storage phù hợp với nhiều compute cần truy cập cùng cây thư mục. Mỗi loại có semantics consistency, latency, throughput, durability và chi phí khác nhau.

## 3. Mô hình quan hệ giữa compute và storage

Một kiến trúc ứng dụng có thể gồm máy chủ trong private subnet, root volume riêng, data volume được quản lý độc lập, nhóm máy stateless và object storage cho file tĩnh:

```mermaid
flowchart TD
  A[Terraform root module] --> B[Launch template]
  B --> C[Auto Scaling Group]
  C --> D[Compute instances]
  D --> E[Root block device]
  D --> F[Application data volume]
  A --> G[Object storage bucket]
  A --> H[Shared file system]
  H --> I[Mount targets]
  C --> J[Private subnets]
  G --> K[Versioning and encryption]
  F --> L[Snapshot / backup policy]
```

Sơ đồ chỉ minh họa quan hệ logic. Trong triển khai thực tế, root volume thường đi cùng vòng đời instance, còn data volume có thể cần được giữ lại qua replacement. Object bucket và shared file system thường có vòng đời độc lập với compute.

## 4. Khai báo provider và đầu vào compute

Root module nên khai báo provider version constraint và lấy region, instance type, image ID từ input thay vì hardcode rải rác:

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
  description = "Region triển khai compute và storage"
  type        = string
}

variable "ami_id" {
  description = "AMI đã được phê duyệt cho workload"
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance"
  type        = string
  default     = "t3.small"
}
```

Version constraint trong ví dụ là minh họa cho một dự án dùng AWS provider 5.x. Hãy chọn constraint tương thích với module và lock file của dự án; không nâng provider chỉ bằng cách thay một con số mà chưa review thay đổi schema.

## 5. Mô hình hóa một máy chủ đơn lẻ

`aws_instance` tạo một EC2 instance. Resource thường tham chiếu subnet, security group, AMI và instance type:

```hcl
resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_id
  vpc_security_group_ids = [var.application_security_group_id]

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 30
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name        = "application-node"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Ví dụ dùng IMDSv2 bắt buộc qua `http_tokens = "required"` và root EBS volume mã hóa. Giá trị thực tế cần theo tiêu chuẩn bảo mật, hiệu năng và chi phí của workload.

Một máy chủ đơn phù hợp với workload nhỏ, công cụ quản trị hoặc thành phần không cần autoscaling. Với dịch vụ cần high availability, không nên chỉ tăng kích thước một máy; hãy cân nhắc nhiều instance ở các vùng triển khai khác nhau sau load balancer hoặc nhóm máy.

## 6. Chọn image và instance type có kiểm soát

Image ID và instance type ảnh hưởng đến tính tương thích, hiệu năng và chi phí. Nên dùng image đã được kiểm tra, có quy trình cập nhật bản vá và được chọn theo region.

Có thể dùng data source để tìm AMI theo owner/name filter, nhưng với production cần kiểm soát tính ổn định của kết quả. Nếu mỗi lần plan tự chọn AMI mới nhất, thay đổi image có thể kéo theo replacement instance.

Một số nguyên tắc:

- Ưu tiên image do tổ chức build và kiểm tra.
- Ghim AMI ID hoặc dùng quy trình cập nhật image có review.
- Chọn instance family theo CPU, memory, network và storage profile.
- Kiểm tra kiến trúc CPU như x86_64 hoặc arm64 có tương thích image/application không.
- Đánh giá quota và capacity của region/AZ.
- Không hardcode secret vào user data hoặc metadata của instance.

## 7. Quản lý root disk và block device mapping

Root disk thường chứa hệ điều hành và có vòng đời gắn với instance. Trong `aws_instance`, `root_block_device` cho phép khai báo loại volume, dung lượng, mã hóa và hành vi khi instance bị terminate.

```hcl
resource "aws_instance" "worker" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 40
    encrypted             = true
    delete_on_termination = true
  }
}
```

`delete_on_termination = true` thường phù hợp với root disk có thể tái tạo từ image/configuration. Nếu root volume chứa dữ liệu cần giữ lại, cần thiết kế backup và retention riêng; không dựa vào root disk như bản sao lưu duy nhất.

Block device mapping trong launch template cũng có thể định nghĩa root disk cho nhóm máy. Hãy chọn một nguồn cấu hình làm chủ để tránh cùng một disk bị quản lý đồng thời bởi nhiều cơ chế Terraform.

## 8. Tạo EBS data volume độc lập

EBS volume là block storage nằm trong một Availability Zone cụ thể. Volume cần gắn vào instance trong cùng AZ. Có thể quản lý volume riêng để giữ dữ liệu qua vòng đời instance:

```hcl
resource "aws_ebs_volume" "app_data" {
  availability_zone = aws_instance.app.availability_zone
  size              = 100
  type              = "gp3"
  encrypted         = true

  tags = {
    Name        = "application-data"
    Environment = var.environment
  }
}

resource "aws_volume_attachment" "app_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.app_data.id
  instance_id = aws_instance.app.id
}
```

Ví dụ tạo volume trong cùng AZ với instance bằng reference. Tên thiết bị hiển thị trong guest OS có thể khác tên khai báo tùy loại instance/driver; ứng dụng và cấu hình hệ điều hành cần xác minh device mapping thực tế.

EBS volume không thể gắn đồng thời vào các instance bất kỳ ở nhiều AZ. Nếu cần di chuyển dữ liệu giữa AZ, thường cần snapshot/restore hoặc cơ chế replication phù hợp.

## 9. Quản lý vòng đời volume khi instance bị thay thế

Nếu data volume phải tồn tại qua replacement instance, cần thiết kế rõ ràng:

- Quản lý volume thành resource riêng thay vì phụ thuộc hoàn toàn vào nested block của instance.
- Chọn `prevent_destroy` nếu việc xóa volume cần approval hoặc thao tác thủ công riêng.
- Dùng snapshot/backup trước thay đổi có nguy cơ phá hủy dữ liệu.
- Xác định quy trình detach khỏi máy cũ và attach vào máy mới.
- Đảm bảo filesystem được unmount/flush trước detach để tránh hỏng dữ liệu.
- Kiểm tra AZ và giới hạn attach của loại instance.

Ví dụ guardrail:

```hcl
resource "aws_ebs_volume" "critical_data" {
  availability_zone = var.data_availability_zone
  size              = 200
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
```

`prevent_destroy` chặn Terraform lập kế hoạch destroy resource khi block vẫn còn trong cấu hình. Nó không thay thế backup và không bảo vệ khi người có quyền xóa trực tiếp trên cloud hoặc khi resource block bị loại bỏ khỏi configuration theo cách làm mất hiệu lực guardrail. Cần có backup và IAM policy riêng.

Không dùng `create_before_destroy` một cách máy móc cho EBS volume; hai volume có thể cùng tồn tại nhưng attachment, mount và dữ liệu cần quy trình chuyển đổi có kiểm soát.

## 10. Phân biệt EBS, instance store và snapshot

| Loại | Đặc điểm | Khi nên dùng |
| --- | --- | --- |
| EBS | Block volume bền vững trong một AZ, có thể detach/attach theo giới hạn dịch vụ | Root disk hoặc data disk cần tồn tại độc lập với instance |
| Instance store | Storage vật lý gắn với host; dữ liệu có thể mất khi instance stop/terminate hoặc host gặp sự cố | Cache, scratch, dữ liệu tạm có thể tạo lại |
| EBS snapshot | Bản sao point-in-time của EBS volume được lưu trong dịch vụ snapshot | Backup, clone volume và khôi phục |

Không đặt dữ liệu duy nhất trên instance store nếu workload cần durability. Snapshot không thay thế backup policy hoàn chỉnh: cần xác định lịch, retention, mã hóa, quyền truy cập và kiểm thử restore.

## 11. Mô hình hóa nhóm máy bằng Launch Template

Khi cần nhiều máy có cùng cấu hình, `aws_launch_template` mô tả cách tạo instance. Auto Scaling Group dùng template đó để duy trì số lượng máy:

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  vpc_security_group_ids = [var.application_security_group_id]

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      volume_type           = "gp3"
      volume_size           = 30
      encrypted             = true
      delete_on_termination = true
    }
  }

  tag_specifications {
    resource_type = "instance"

    tags = {
      Name        = "application-node"
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}
```

Launch template tách cấu hình instance khỏi số lượng máy. Khi cập nhật image hoặc instance type, nhóm máy có thể cần instance refresh hoặc rollout để thay instance đang chạy. Thay đổi launch template không phải lúc nào cũng tự thay thế ngay toàn bộ instance hiện hữu.

## 12. Tạo Auto Scaling Group

Auto Scaling Group (ASG) duy trì số lượng instance trong giới hạn min/desired/max và có thể phân bố qua nhiều subnet:

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "application-asg"
  min_size            = 2
  desired_capacity    = 2
  max_size            = 6
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = aws_launch_template.app.id
    version = "$Latest"
  }

  health_check_type         = "EC2"
  health_check_grace_period = 180

  tag {
    key                 = "Environment"
    value               = var.environment
    propagate_at_launch = true
  }
}
```

Trong hệ thống production, thường cân nhắc dùng version cụ thể của launch template thay vì `$Latest`, hoặc có quy trình promote version được phê duyệt. Cần hiểu cách Terraform và ASG phối hợp khi có autoscaling policy thay đổi desired capacity ngoài Terraform để tránh drift hoặc ghi đè thay đổi runtime.

Nếu ASG phục vụ load balancer, khai báo target group attachment và health check phù hợp. Nên phân bố subnet ở ít nhất hai AZ cho workload cần khả năng chịu lỗi, đồng thời kiểm tra quota và capacity từng AZ.

## 13. Scaling policy và desired capacity

Nhóm máy có thể mở rộng theo lịch, theo metric hoặc theo target tracking policy. Terraform quản lý policy và alarm, còn ASG thay đổi số lượng instance trong runtime.

Khi autoscaler tự điều chỉnh số lượng máy, `desired_capacity` trong HCL có thể không còn là giá trị runtime hiện tại. Nếu Terraform liên tục đưa desired capacity về một giá trị cố định, có thể xung đột với autoscaling controller. Cân nhắc `ignore_changes` cho `desired_capacity` khi ASG được autoscaler điều khiển, đồng thời ghi rõ ai là owner của thuộc tính này.

Ví dụ minh họa policy:

```hcl
resource "aws_autoscaling_policy" "cpu_target" {
  name                   = "application-cpu-target"
  autoscaling_group_name = aws_autoscaling_group.app.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }

    target_value = 55
  }
}
```

Chỉ bật scaling theo CPU nếu metric phản ánh đúng nhu cầu workload. Một số ứng dụng cần scale theo request count, queue depth, latency hoặc metric nghiệp vụ. Đặt min/max và cooldown theo thử nghiệm tải, tránh scale dao động hoặc vượt ngân sách.

## 14. Object storage với S3 bucket

Object storage lưu dữ liệu theo bucket và object key, phù hợp với file tĩnh, artifact, log, backup và dữ liệu trao đổi. Bucket là resource riêng với các cấu hình bảo mật và vòng đời riêng.

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.artifact_bucket_name

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

Public access block và encryption là các guardrail cơ bản. Bucket policy, IAM policy, access point và KMS key policy vẫn cần được thiết kế theo yêu cầu. Không coi tên bucket khó đoán là biện pháp bảo mật.

## 15. Versioning và lifecycle cho object storage

Versioning giúp giữ các phiên bản object khi bị ghi đè hoặc xóa theo cơ chế S3. Lifecycle policy giúp chuyển storage class hoặc hết hạn phiên bản cũ theo retention.

```hcl
resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    id     = "expire-old-noncurrent-versions"
    status = "Enabled"

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}
```

Retention 90 ngày chỉ là ví dụ. Hãy chọn theo chính sách pháp lý, khôi phục, chi phí và yêu cầu lưu trữ. Versioning không tự tạo backup độc lập nếu actor có quyền xóa version hoặc xóa bucket; cần bảo vệ quyền và cân nhắc replication/backup phù hợp.

## 16. Shared file storage với EFS

Shared file system phù hợp khi nhiều máy cần truy cập cùng filesystem qua network. Với AWS, EFS có thể được mount bởi nhiều EC2 instance trong cùng VPC hoặc qua kết nối mạng được hỗ trợ.

Ví dụ tạo file system và mount target:

```hcl
resource "aws_efs_file_system" "shared" {
  encrypted        = true
  performance_mode = "generalPurpose"
  throughput_mode  = "elastic"

  tags = {
    Name        = "shared-application-data"
    Environment = var.environment
  }
}

resource "aws_efs_mount_target" "shared" {
  for_each = var.private_subnet_ids_by_az

  file_system_id  = aws_efs_file_system.shared.id
  subnet_id       = each.value
  security_groups = [var.efs_mount_security_group_id]
}
```

Map `private_subnet_ids_by_az` được giả định là input map với key theo AZ. Thực tế cần bảo đảm mount target và security group cho phép NFS (TCP 2049) từ đúng workload, không mở rộng ra toàn mạng nếu không cần.

EFS có mô hình hiệu năng và chi phí khác EBS. Cần xác định access pattern, throughput, số client đồng thời, lifecycle tier và backup. Nếu workload cần block device gắn riêng từng máy, EFS không phải thay thế trực tiếp cho EBS.

## 17. Backup và phục hồi

Backup là một phần của thiết kế storage, không phải bước tùy chọn sau khi tạo volume. Cần xác định:

- RPO: lượng dữ liệu tối đa có thể mất theo thời gian.
- RTO: thời gian mục tiêu để khôi phục dịch vụ.
- Lịch snapshot/backup và retention.
- Encryption key và quyền restore.
- Vùng/account đích cho bản sao khi cần disaster recovery.
- Quy trình kiểm thử restore định kỳ.

EBS snapshot có thể dùng để tạo volume mới; object storage có thể dùng versioning/replication; EFS có thể tích hợp dịch vụ backup phù hợp. Backup cần được bảo vệ khỏi quyền xóa của workload và pipeline thông thường.

Không coi `prevent_destroy` là backup. Nó chỉ chặn một số thao tác destroy do Terraform lập kế hoạch trong khi resource block còn hiện diện; không bảo vệ dữ liệu trước lỗi ứng dụng, thao tác thủ công hoặc sự cố account.

## 18. Chọn lifecycle phù hợp cho compute và storage

Compute stateless thường có thể thay thế khi image hoặc launch template thay đổi. Storage chứa dữ liệu bền vững cần vòng đời độc lập và quy trình migration rõ ràng.

| Tài nguyên | Hành vi lifecycle thường gặp | Điều cần kiểm soát |
| --- | --- | --- |
| Stateless EC2 instance | Có thể replace khi thay AMI/thuộc tính immutable | Health check, rollout, drain traffic và capacity |
| Root EBS volume | Thường xóa cùng instance nếu `delete_on_termination` bật | Image rebuild và backup nếu có dữ liệu cần giữ |
| Data EBS volume | Có thể tồn tại độc lập với instance | Attachment, filesystem, snapshot và AZ |
| ASG instance | Có thể bị thay bởi autoscaling/health replacement | Launch template version, desired capacity và lifecycle hooks |
| S3 bucket | Thường cần giữ lâu dài, destroy có thể bị chặn khi còn object | Versioning, retention, empty/delete policy và backup |
| EFS file system | Có thể chứa dữ liệu dùng chung lâu dài | Backup, mount targets, access policy và retention |

Không áp dụng cùng một `lifecycle` cho mọi resource. `create_before_destroy`, `prevent_destroy` và `ignore_changes` có tác động khác nhau; chỉ dùng khi hiểu rõ semantics provider và hậu quả đối với dữ liệu.

## 19. Tách module compute và storage

Module nên có trách nhiệm rõ ràng. Một module compute có thể nhận subnet, security group, image và cấu hình scaling; module storage có thể quản lý volume/bucket/file system, encryption và backup.

Ví dụ root module kết nối hai module:

```hcl
module "compute" {
  source = "./modules/compute"

  ami_id             = var.ami_id
  private_subnet_ids = module.network.private_subnet_ids
  security_group_id  = module.security.application_security_group_id
}

module "storage" {
  source = "./modules/storage"

  environment = var.environment
  kms_key_arn = var.storage_kms_key_arn
}
```

Nếu compute cần mount EFS hoặc attach EBS, module root có thể điều phối liên kết qua output/input rõ ràng. Tránh để module storage tự tạo compute chỉ để gắn volume, vì điều đó làm mờ ownership và tái sử dụng.

Outputs nên công bố các thuộc tính cần thiết như volume ID, bucket ARN, filesystem ID hoặc mount target DNS. Không xuất toàn bộ resource object hoặc secret không cần thiết.

## 20. Kiểm tra và review plan trước khi apply

Compute và storage có thể phát sinh chi phí, downtime hoặc mất dữ liệu. Trước khi apply:

1. Chạy `terraform fmt -check` và `terraform validate`.
2. Chạy test module với mock provider hoặc sandbox khi phù hợp.
3. Tạo `terraform plan` và lưu plan theo quy trình bảo mật.
4. Kiểm tra resource create/update/replace/destroy.
5. Xem riêng các thay đổi root/data volume, bucket, snapshot, encryption và retention.
6. Xác nhận account, region, subnet/AZ và backend state đúng môi trường.
7. Review IAM, security group, KMS key policy và quyền backup/restore.
8. Apply đúng plan đã duyệt theo change window.
9. Xác minh instance health, disk mount, application I/O và storage policy.

Đặc biệt chú ý các plan có destroy/replacement đối với resource lưu dữ liệu. Nếu chưa rõ dữ liệu có thể khôi phục hay không, dừng và làm rõ backup/restore trước khi apply.

## 21. Quan sát và vận hành sau triển khai

Sau khi triển khai, theo dõi cả compute và storage:

- CPU, memory, network throughput và instance health.
- ASG desired/in-service/pending/terminating capacity.
- Disk utilization, IOPS, throughput, queue length và latency.
- Snapshot/backup job success và tuổi của bản backup gần nhất.
- S3 request, storage size, lifecycle transition và access denied.
- EFS throughput, client connections và burst/elastic throughput behavior.
- Encryption status, public access, policy changes và audit events.
- Drift trên resource đang được Terraform quản lý.

Terraform quản lý desired configuration và có thể phát hiện một số drift qua plan. Monitoring và cloud service metrics mới phản ánh hiệu năng/runtime. Cần kết hợp cả hai để biết tài nguyên vừa đúng cấu hình vừa đáp ứng SLO.

## 22. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Đặt dữ liệu duy nhất trên root disk có delete-on-termination | Mất dữ liệu khi instance bị terminate | Tách data volume hoặc dùng storage bền vững và backup |
| Gắn EBS volume khác AZ | Không attach được theo thiết kế thông thường | Tạo/restore volume trong AZ phù hợp |
| Quản lý cùng disk bằng nhiều resource pattern | Drift hoặc xung đột ownership | Chọn một cơ chế quản lý block device/attachment |
| Cho rằng ASG update launch template sẽ thay instance ngay | Instance cũ vẫn chạy cấu hình cũ | Thiết kế instance refresh/rollout và kiểm tra trạng thái |
| Đặt desired capacity cố định khi autoscaler điều khiển | Terraform có thể ghi đè số lượng runtime | Xác định owner và cân nhắc `ignore_changes` có chủ đích |
| Bật public access cho bucket để tiện thử nghiệm | Dữ liệu có thể bị công khai | Public access block, bucket policy và review IAM |
| Có versioning nhưng không có retention/backup policy | Chi phí tăng và chưa bảo đảm khôi phục | Định nghĩa lifecycle, bảo vệ version và test restore |
| Dùng prevent_destroy như backup | Không phục hồi được khi dữ liệu hỏng/xóa ngoài Terraform | Có snapshot/backup và kiểm tra restore |
| Dùng một EFS cho mọi workload mà không đánh giá | Hiệu năng/chi phí hoặc phân quyền không phù hợp | Phân tích access pattern, throughput và isolation |
| Không review replacement/destroy trong plan | Downtime hoặc mất dữ liệu ngoài ý muốn | Review plan và backup trước apply |

## 23. Checklist mô hình hóa compute và storage

- [ ] Workload đã được phân loại stateless/stateful.
- [ ] Instance type, image và kiến trúc CPU phù hợp.
- [ ] Compute được triển khai trong subnet/AZ đúng thiết kế.
- [ ] IMDSv2 và security group được cấu hình theo tiêu chuẩn.
- [ ] Root disk có encryption và delete behavior rõ ràng.
- [ ] Data disk được tách riêng khi cần tồn tại qua replacement.
- [ ] EBS volume và instance ở cùng AZ; attachment được quản lý rõ.
- [ ] ASG min/desired/max, launch template và scaling policy được review.
- [ ] S3 bucket có public access block, encryption, versioning và lifecycle phù hợp.
- [ ] Shared file system có mount target, network rule và backup.
- [ ] Snapshot/backup có RPO, RTO, retention và restore test.
- [ ] Lifecycle guardrail không bị xem nhầm là backup.
- [ ] Module compute/storage có ownership và interface rõ.
- [ ] Plan được review kỹ cho mọi destroy/replacement liên quan dữ liệu.
- [ ] Monitoring, audit và drift detection đã được thiết lập.

## 24. Kết luận

Terraform mô hình hóa compute và storage bằng các resource có vòng đời khác nhau. Máy chủ đơn có thể dùng `aws_instance`; workload cần mở rộng thường dùng launch template và Auto Scaling Group. Root disk thường đi cùng instance, còn data volume cần được quản lý độc lập nếu phải tồn tại qua replacement. EBS phù hợp với block storage theo AZ, S3 phù hợp với object storage và EFS phù hợp với shared file storage.

Hãy xác định rõ ownership, encryption, backup, retention và lifecycle cho từng loại dữ liệu. Dùng reference để biểu diễn dependency giữa compute, disk và storage; tránh quản lý cùng một tài nguyên qua nhiều cơ chế. Trước apply, review replacement/destroy, dung lượng, AZ, quyền và chi phí; sau triển khai, xác minh health, mount, I/O và khả năng restore. Cách mô hình hóa tách bạch giúp nhóm mở rộng compute mà vẫn giữ dữ liệu bền vững và có thể phục hồi.
