# Thực hành thay đổi kích thước hoặc image và kiểm tra tác động thay thế

Thay đổi kích thước máy chủ hoặc image là một trong những thao tác Terraform thường gặp khi tăng năng lực, vá hệ điều hành hoặc chuyển workload sang image đã được phê duyệt. Tuy nhiên, không phải mọi thay đổi đều có cùng tác động. Một thuộc tính có thể được cập nhật tại chỗ (in-place), trong khi thuộc tính khác buộc Terraform hủy resource cũ và tạo resource mới (replacement). Replacement có thể gây gián đoạn, thay đổi địa chỉ IP, làm mất dữ liệu trên disk gắn với vòng đời instance hoặc yêu cầu cập nhật các dependency.

Terraform provider quyết định thuộc tính nào hỗ trợ update và thuộc tính nào yêu cầu tạo lại resource. Hành vi cụ thể phụ thuộc loại resource, phiên bản provider, API của cloud và cấu hình hiện tại. Vì vậy, không nên suy luận tác động chỉ từ tên thuộc tính. Cần đọc plan, xác định thứ tự create/destroy, kiểm tra storage persistence và chuẩn bị phương án rollout/rollback trước khi apply.

Sau bài học này, người học có thể:

- Phân biệt update in-place và replacement trong Terraform plan.
- Đánh giá tác động khi đổi instance type, machine size hoặc image ID.
- Hiểu vai trò của provider schema và API trong quyết định replacement.
- Đọc ký hiệu `-/+`, `+/-`, `~` và các thuộc tính `known after apply`.
- Dùng `create_before_destroy`, `prevent_destroy` và `ignore_changes` đúng mục đích.
- Tách vòng đời compute khỏi persistent storage khi cần giữ dữ liệu.
- Lập kế hoạch backup, snapshot, migration và rollback.
- Kiểm tra dependency, IP/DNS, health check và capacity trong quá trình thay thế.
- Thu thập bằng chứng trước/sau và xác minh trạng thái sau apply.

## 1. In-place update và replacement là gì?

Terraform so sánh configuration với state và thông tin đọc từ provider để xác định hành động cần thực hiện. Với một resource, thay đổi có thể được xử lý theo hai cách chính:

- **In-place update:** provider gọi API cập nhật thuộc tính trên resource hiện có. Resource identity thường được giữ nguyên, nhưng dịch vụ vẫn có thể cần stop/start hoặc có một khoảng gián đoạn.
- **Replacement:** Terraform tạo resource mới và loại bỏ resource cũ, hoặc loại bỏ resource cũ rồi mới tạo resource mới. Resource ID thường thay đổi; dependency và dữ liệu gắn với resource cần được đánh giá lại.

Một thay đổi in-place không đồng nghĩa zero downtime. Ví dụ đổi machine size có thể yêu cầu dừng máy, đổi cấu hình phần cứng ảo rồi khởi động lại. Ngược lại, replacement không nhất thiết gây downtime nếu kiến trúc hỗ trợ chạy song song, health check và chuyển traffic có kiểm soát.

### Provider quyết định hành vi theo từng thuộc tính

Terraform Core xây dựng plan dựa trên schema và logic của provider. Provider có thể đánh dấu thuộc tính cần replacement hoặc thực hiện update qua API. Cloud API cũng có giới hạn riêng: một số thuộc tính bất biến sau khi tạo, một số có thể đổi nhưng cần stop/start, một số chỉ cho phép tăng dung lượng mà không cho phép giảm.

Do đó:

- Không kết luận `instance_type` luôn in-place hoặc luôn replacement cho mọi provider/resource.
- Không kết luận thay đổi image luôn an toàn chỉ vì plan hiển thị một resource.
- Kiểm tra đúng resource type, provider version và plan được tạo trong môi trường mục tiêu.
- Nếu plan không rõ do thuộc tính unknown, cần xác định input và dependency trước khi approve.

## 2. Đọc dấu hiệu hành động trong Terraform plan

Các ký hiệu thường gặp trong plan:

| Ký hiệu | Ý nghĩa tổng quát | Điều cần xem |
| --- | --- | --- |
| `+` | Tạo resource mới. | Resource ID mới, dependency và chi phí. |
| `~` | Cập nhật resource tại chỗ. | Thuộc tính nào đổi, có stop/start hoặc gián đoạn không. |
| `-` | Hủy resource. | Dữ liệu, dependency và tác động mất dịch vụ. |
| `-/+` | Hủy resource cũ rồi tạo resource mới. | Có khoảng trống dịch vụ và dữ liệu bị xóa không. |
| `+/-` | Tạo resource mới trước rồi hủy resource cũ. | Có thể chạy song song không, tên/IP/quota có xung đột không. |
| `<=` | Đọc data source. | Dữ liệu provider trả về có thay đổi input resource không. |

Plan có thể hiển thị thêm các thuộc tính `known after apply` khi giá trị chỉ xác định sau khi provider thực hiện thao tác. Nếu thuộc tính quan trọng như ID, endpoint hoặc disk mapping chưa biết, reviewer cần hiểu vì sao và liệu điều đó ảnh hưởng thứ tự rollout hay không.

### Ví dụ replacement

Một plan có thể thể hiện:

```text
# aws_instance.application must be replaced
-/+ resource "aws_instance" "application" {
      ~ ami           = "ami-old" -> "ami-new" # forces replacement
      ~ id            = "i-old123" -> (known after apply)
        instance_type = "t3.small"
    }
```

Đây là ví dụ minh họa cách plan mô tả replacement; nội dung chính xác phụ thuộc provider và phiên bản. Reviewer cần xác nhận resource cũ có bị hủy trước khi resource mới sẵn sàng hay không, và những resource khác có tham chiếu instance ID cũ hay không.

### Đọc toàn bộ plan, không chỉ dòng summary

Summary như `1 to add, 0 to change, 1 to destroy` không cho biết đủ thứ tự và tác động. Cần mở diff của từng resource, xem thuộc tính bị đổi, dependency graph, output và resource phụ thuộc. Một replacement có thể kéo theo thay đổi ở load balancer target, DNS record, IAM attachment, volume attachment hoặc autoscaling group.

## 3. Thay đổi machine size hoặc instance type

Machine size quyết định CPU, memory, network throughput hoặc đặc tính phần cứng ảo. Thay đổi size thường nhằm tăng năng lực, xử lý tải cao hoặc giảm chi phí. Tác động phụ thuộc cloud API và loại compute resource.

Ví dụ AWS EC2:

```hcl
variable "instance_type" {
  description = "EC2 instance type cho application"
  type        = string
  default     = "t3.small"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-application"
    Environment = var.environment
  }
}
```

Khi `instance_type` đổi từ `t3.small` sang `t3.medium`, AWS có thể cần instance ở trạng thái stopped để đổi loại máy rồi start lại. Provider có thể biểu diễn thao tác này dưới dạng update in-place. Nhưng với loại resource hoặc nền tảng khác, thay đổi size có thể yêu cầu replacement. Hãy dùng plan và tài liệu provider của đúng phiên bản để xác nhận.

### Những yếu tố cần kiểm tra trước khi đổi size

- Instance type mới có sẵn trong region/zone và có đủ quota không?
- CPU architecture có tương thích AMI, binary, driver và license không?
- Memory/network capacity có đáp ứng workload không?
- Có cần stop/start hoặc maintenance window không?
- Instance có dùng instance store ephemeral không?
- Elastic IP, ENI, placement group hoặc reservation có giới hạn gì không?
- Autoscaling group/launch template có cần cập nhật đồng bộ không?
- Health check và application startup time có phù hợp không?

### Thay đổi size trong Auto Scaling Group

Nếu compute được quản lý bởi launch template và Auto Scaling Group, cập nhật launch template có thể ảnh hưởng đến instance mới, còn instance hiện tại có thể tiếp tục chạy cấu hình cũ cho đến khi có instance refresh hoặc thay thế có kiểm soát.

Không giả định chỉ đổi launch template là toàn bộ fleet đã được nâng cấp. Cần xác định rollout strategy, minimum healthy percentage, warm-up time, health check và khả năng rollback.

## 4. Thay đổi image hoặc AMI

Image chứa hệ điều hành, package nền, agent, runtime và cấu hình khởi tạo. Thay đổi image thường là thao tác nhạy cảm vì có thể tạo instance mới thay cho instance cũ.

Ví dụ pin AMI ID:

```hcl
variable "ami_id" {
  description = "AMI đã được kiểm thử và phê duyệt"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-application"
    Environment = var.environment
  }
}
```

Khi AMI ID thay đổi, `aws_instance` thường cần replacement vì image của instance không thể được thay đổi như một thuộc tính thông thường sau khi máy đã được tạo. Plan cần cho thấy rõ instance cũ và instance mới.

### Lựa chọn image qua data source

Có thể tìm image theo owner, tên và filter:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.approved_ami_owner]

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.approved.id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Với `most_recent = true`, image mới nhất thỏa filter có thể thay đổi giữa các lần plan khi image mới được publish. Điều này có thể tạo replacement dù HCL không thay đổi. Với production, nên có quy trình promote image đã kiểm thử và pin ID hoặc version cụ thể trong release input.

### Kiểm tra image trước khi thay thế

- Owner/publisher của image có đáng tin không?
- Image có đúng architecture, OS, disk layout và boot mode không?
- Agent quản lý, monitoring, security tooling và backup đã có chưa?
- User data/cloud-init có tương thích không?
- Package/runtime version có tương thích ứng dụng không?
- Image đã được scan và test trong môi trường staging chưa?
- Có thể khởi động, đăng ký service và pass health check không?
- Có cần migrate dữ liệu local hoặc cấu hình instance không?

## 5. Thay đổi storage và phân biệt disk theo vòng đời

Compute resource và storage có thể có vòng đời khác nhau. Trước khi thay image hoặc instance, phải xác định dữ liệu nằm ở đâu:

- Root disk được tạo cùng instance.
- Data disk được quản lý như resource độc lập.
- Instance store hoặc ephemeral disk gắn với vòng đời máy.
- Network file system hoặc managed database storage.
- Object storage và dữ liệu ngoài compute instance.

Nếu dữ liệu quan trọng chỉ nằm trên root disk có `delete_on_termination = true`, replacement có thể làm mất dữ liệu khi instance cũ bị terminate. Với dữ liệu cần tồn tại qua replacement, hãy dùng storage độc lập hoặc cơ chế backup/restore phù hợp.

### Root EBS volume

Ví dụ cấu hình root block device:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 30
    encrypted             = true
    delete_on_termination = true
  }
}
```

Với `delete_on_termination = true`, root volume bị xóa khi instance bị terminate theo hành vi của EC2. Nếu cần giữ root disk khi instance bị thay thế, có thể cân nhắc cấu hình retention phù hợp, nhưng cần quản lý vòng đời volume còn lại và tránh để volume cũ trở thành tài nguyên mồ côi.

### Data volume độc lập

Với dữ liệu cần tồn tại qua instance replacement, có thể quản lý EBS volume riêng:

```hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gb
  type              = "gp3"
  encrypted         = true

  tags = {
    Name        = "orders-application-data"
    Environment = var.environment
  }
}

resource "aws_volume_attachment" "application_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.application_data.id
  instance_id = aws_instance.application.id
}
```

Khi instance được thay thế trong cùng Availability Zone, volume độc lập có thể được detach khỏi instance cũ và attach vào instance mới theo thứ tự dependency phù hợp. EBS volume không thể attach tùy ý vào instance ở Availability Zone khác; thay đổi zone có thể yêu cầu snapshot/copy và tạo volume mới.

### Tăng dung lượng không đồng nghĩa filesystem tự mở rộng

Một số volume cho phép tăng kích thước tại chỗ nhưng không cho phép giảm kích thước trực tiếp. Sau khi cloud volume được mở rộng, partition và filesystem trong operating system có thể vẫn giữ kích thước cũ. Cần có bước OS-level grow/resize phù hợp, kiểm tra filesystem type và backup trước khi thao tác.

Không gộp cloud volume resize và filesystem resize thành một giả định duy nhất. Plan có thể cho thấy volume đã đổi size, nhưng không chứng minh hệ điều hành đã sử dụng hết dung lượng mới.

## 6. Đọc tác động replacement tới dữ liệu và dependency

Khi một compute resource bị replacement, các đối tượng tham chiếu ID của nó có thể cần thay đổi theo:

- Network interface và volume attachment.
- Load balancer target registration.
- DNS record trỏ tới IP/hostname.
- Monitoring, backup và security agent.
- IAM instance profile hoặc service registration.
- Autoscaling group hoặc orchestration controller.
- External system lưu instance ID.

Một số dependency được Terraform biểu diễn trực tiếp qua reference trong HCL; một số khác nằm ngoài graph và chỉ xuất hiện trong quy trình vận hành. Hãy lập danh sách cả hai.

### Kiểm tra dependency graph

Terraform xây graph từ các reference. Ví dụ `aws_volume_attachment.application_data` tham chiếu cả volume và instance nên Terraform biết attachment phụ thuộc vào hai resource. Tuy nhiên, một hệ thống CMDB hoặc service registry bên ngoài không tự động xuất hiện trong graph nếu không có integration.

Khi plan thay thế instance, kiểm tra:

1. Resource nào phải tạo trước?
2. Resource nào phải detach hoặc xóa trước?
3. Có dependency nào bị thay ID không?
4. Có external consumer cần cập nhật không?
5. Có thể chạy instance cũ và mới song song không?
6. Có đủ quota/IP/volume capacity để tạo thêm resource tạm thời không?

## 7. Dùng `create_before_destroy` khi cần chạy song song

Lifecycle meta-argument `create_before_destroy` yêu cầu Terraform tạo resource thay thế trước khi hủy resource cũ khi provider và dependency graph cho phép.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

Điều này có thể giảm khoảng trống dịch vụ trong replacement, nhưng không tự tạo ra zero downtime. Ứng dụng vẫn cần health check, load balancer, đăng ký target và quy trình chuyển traffic.

### Giới hạn của create-before-destroy

- Resource mới có thể không tạo được nếu tên hoặc địa chỉ phải duy nhất.
- Quota hoặc capacity có thể không đủ để chạy cả hai resource.
- Static IP, ENI hoặc volume attachment có thể không cho phép gắn đồng thời.
- Dependency downstream có thể cần thay đổi để trỏ sang resource mới.
- Terraform có thể lan truyền hành vi create-before-destroy sang dependency để giữ thứ tự graph.
- Nếu provider yêu cầu xóa resource cũ trước, tùy chọn này có thể không giải quyết được ràng buộc API.

Hãy chỉ bật khi có kế hoạch vận hành cụ thể. Kiểm tra plan để chắc chắn Terraform thực hiện thứ tự mong muốn và xác minh resource mới healthy trước khi traffic chuyển.

## 8. Dùng `prevent_destroy` để bảo vệ resource quan trọng

`prevent_destroy` khiến Terraform báo lỗi nếu plan cần destroy resource trong khi lifecycle rule vẫn còn trong configuration.

```hcl
resource "aws_ebs_volume" "critical_data" {
  availability_zone = var.availability_zone
  size              = 500
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
```

Điều này hữu ích với volume hoặc resource không được phép xóa trong quy trình thông thường. Tuy nhiên, `prevent_destroy` không phải backup và không phải khóa bảo vệ ở cloud IAM. Nó chỉ là guardrail trong Terraform configuration.

Nếu xóa hẳn resource block khỏi configuration, lifecycle rule cũng biến mất; Terraform có thể lên plan destroy resource. Vì vậy, kết hợp với quyền cloud hạn chế, backup, retention policy và review bắt buộc.

`prevent_destroy` cũng có thể chặn replacement vì replacement bao gồm destroy resource cũ. Khi cần thay resource có bảo vệ này, phải có migration/exception process rõ ràng thay vì xóa guardrail tùy tiện.

## 9. Dùng `ignore_changes` có chọn lọc

`ignore_changes` yêu cầu Terraform bỏ qua khác biệt của một số thuộc tính trong bước update. Nó có thể phù hợp khi một hệ thống khác được phép quản lý thuộc tính đó sau khi tạo resource.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

Ví dụ này bỏ qua thay đổi tag do hệ thống patch management ghi. Chỉ dùng khi ownership của tag đã được xác định.

Không nên dùng `ignore_changes = all` hoặc bỏ qua `ami`/`instance_type` chỉ để plan không còn replacement. Cách đó có thể che giấu image cũ, cấu hình compute không đạt chuẩn hoặc drift cần xử lý. Nếu một thuộc tính do hệ thống khác quản lý, ghi rõ owner, lý do, phạm vi và cách audit.

## 10. Phân biệt thay đổi thuộc tính với thay đổi địa chỉ resource

Replacement do thay đổi thuộc tính khác với việc đổi Terraform address. Nếu đổi tên resource block hoặc thay cấu trúc `count`/`for_each`, Terraform có thể hiểu resource cũ bị xóa và resource mới được tạo dù remote object không cần thay đổi.

Ví dụ đổi tên:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Đổi thành:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Nếu chỉ đổi address mà resource identity cần được giữ, dùng `moved` block phù hợp:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}
```

`moved` block giúp Terraform chuyển mapping trong state từ address cũ sang address mới. Nó không làm thay đổi image hoặc size và không thay thế quy trình migration resource. Sau khi đổi address, plan phải được kiểm tra để xác nhận không có destroy/create ngoài ý muốn.

## 11. Pin image và quản lý quy trình promotion

Một data source chọn image mới nhất có thể làm kết quả plan thay đổi khi image mới được publish. Điều này hữu ích trong môi trường tự động cập nhật nhưng có thể khiến production replacement xảy ra ngoài thời điểm dự kiến.

Một quy trình promotion có kiểm soát:

1. Build image trong pipeline riêng.
2. Scan image và chạy test bảo mật.
3. Triển khai image vào dev.
4. Chạy integration/acceptance tests.
5. Promote cùng image ID/version sang staging.
6. Xác nhận health, performance và compatibility.
7. Cấp image ID cụ thể làm input cho production Terraform.
8. Tạo plan và review replacement.
9. Apply trong maintenance/release window phù hợp.
10. Giữ image cũ trong thời hạn rollback được phê duyệt.

Không để production tự động lấy `most_recent` nếu nhóm cần kiểm soát chính xác thời điểm thay đổi image. Nếu dùng image lookup động, hãy tạo một bước promotion ghi lại ID cụ thể trước khi plan production.

## 12. Backup và snapshot trước replacement

Trước khi thay image hoặc compute resource, hãy xác định dữ liệu nào phải tồn tại sau khi instance cũ bị terminate.

Backup checklist:

- Xác định root disk, data disk và ephemeral storage.
- Xác nhận backup/snapshot gần nhất và retention.
- Kiểm tra snapshot có hoàn tất và có thể restore không.
- Với database, dùng cơ chế backup/replication nhất quán theo engine.
- Nếu filesystem có ghi đang hoạt động, cân nhắc quiesce/freeze hoặc application-consistent backup.
- Xác nhận KMS key vẫn khả dụng và quyền restore còn hiệu lực.
- Xác định RPO/RTO và người chịu trách nhiệm phục hồi.
- Kiểm tra chi phí snapshot và thời gian restore.

Snapshot crash-consistent không nhất thiết tương đương backup application-consistent. Với workload ghi dữ liệu liên tục, cần quy trình nhất quán theo ứng dụng hoặc database.

### Không coi snapshot là bằng chứng đã restore được

Snapshot tồn tại chỉ chứng minh bản snapshot đã được tạo. Hãy kiểm tra quy trình restore trong môi trường test định kỳ, xác nhận dữ liệu và thời gian phục hồi.

## 13. Blue/green và rolling replacement

Nếu workload cần availability cao, có thể dùng chiến lược blue/green hoặc rolling update thay vì thay một instance duy nhất tại chỗ.

### Blue/green

- Blue là nhóm instance hiện đang phục vụ.
- Green là nhóm instance mới dùng image/size đã được kiểm thử.
- Green được tạo và kiểm tra health trước khi nhận traffic.
- Traffic được chuyển qua load balancer/DNS/service discovery.
- Theo dõi lỗi và latency sau chuyển đổi.
- Chỉ xóa Blue sau khi đạt tiêu chí ổn định và thời gian rollback.

### Rolling update

Thay từng phần của fleet, giữ một tỷ lệ capacity healthy trong suốt quá trình. Với Auto Scaling Group, instance refresh có thể giúp triển khai launch template version mới theo batch và health criteria.

Terraform quản lý desired configuration và một số tham số rollout. Hệ thống autoscaling/orchestrator thực hiện thay thế instance theo policy của nó. Cần hiểu rõ ai sở hữu lifecycle: Terraform, ASG instance refresh hay deployment controller.

## 14. Kiểm tra tác động tới IP, DNS và service identity

Replacement có thể tạo instance ID và private IP mới. Nếu client kết nối trực tiếp tới IP cũ hoặc hệ thống ngoài lưu instance ID, replacement có thể làm gián đoạn dù instance mới healthy.

Trước khi apply, kiểm tra:

- Workload có dùng DNS/service discovery thay vì hard-code IP không?
- Elastic IP có được giữ và có thể gắn sang instance mới không?
- ENI có thể detach/attach theo đúng Availability Zone và dependency không?
- Load balancer target registration có tự cập nhật không?
- Health check có đủ thời gian cho startup không?
- Certificate, IAM identity hoặc host registration có phụ thuộc instance ID không?
- Monitoring/backup agent có đăng ký lại sau khi thay máy không?

Nếu cần giữ endpoint ổn định, hãy dùng load balancer, DNS record hoặc network identity độc lập với instance lifecycle.

## 15. Quy trình tạo và review plan

Trước khi tạo plan, xác nhận workspace, backend, provider identity, Terraform version và provider lock file. Sau đó tạo plan lưu lại để review.

```bash
terraform fmt -check
terraform validate
terraform plan -out=compute-change.tfplan
terraform show -no-color compute-change.tfplan
```

Đây là lệnh minh họa cho quy trình; không chạy lệnh chỉ để đọc bài học. Trong HCP Terraform/Enterprise, có thể review plan trong run UI hoặc API theo workflow của workspace.

### Bảng review plan

| Câu hỏi | Bằng chứng cần xem |
| --- | --- |
| Image nào được dùng? | AMI/image ID cũ và mới, owner và version. |
| Size nào thay đổi? | Instance type, CPU/memory hoặc capacity attributes. |
| Update hay replacement? | Action của resource và thuộc tính gây replacement. |
| Thứ tự thay thế ra sao? | `-/+`, `+/-`, dependency graph và lifecycle settings. |
| Disk có bị xóa không? | Root block device, `delete_on_termination`, volume resource. |
| Endpoint có đổi không? | Instance ID, private/public IP, DNS, ENI và load balancer. |
| Có đủ capacity không? | Quota, subnet IP, AZ capacity và volume limits. |
| Có dữ liệu unknown không? | `known after apply`, data source và dependency. |
| Rollback có khả thi không? | Image cũ, snapshot, capacity và traffic switch. |

### Những trường hợp cần dừng để điều tra

- Plan xóa volume chứa dữ liệu quan trọng.
- AMI/image owner hoặc version không được phê duyệt.
- Replacement xuất hiện ngoài dự kiến.
- Instance mới và cũ không thể cùng tồn tại do tên, IP hoặc quota.
- Resource phụ thuộc vẫn trỏ vào ID cũ.
- Plan thay đổi nhiều resource ngoài phạm vi.
- State/backend/workspace không đúng môi trường.
- Không có backup hoặc rollback phù hợp với dữ liệu.

## 16. Thực hiện apply và theo dõi rollout

Sau khi plan được review, apply đúng plan đã phê duyệt theo quy trình workspace.

Trước apply:

- Xác nhận plan chưa stale.
- Xác nhận không có run khác đang apply cùng state.
- Xác nhận approval, change window và owner.
- Xác nhận backup/snapshot hoàn tất.
- Xác nhận quota/capacity và network dependencies.
- Xác nhận rollback artifact và image cũ vẫn sẵn sàng.

Trong apply:

- Theo dõi resource nào đang tạo, cập nhật, detach hoặc xóa.
- Kiểm tra diagnostics từ provider.
- Theo dõi health check và service metrics.
- Không can thiệp thủ công vào resource đang được Terraform quản lý nếu không có quy trình incident.
- Nếu lỗi giữa chừng, xác định trạng thái remote và state trước khi retry.

Sau apply:

- Xác nhận resource ID mới và thuộc tính mong đợi.
- Xác nhận data volume đã attach và mount đúng.
- Xác nhận service healthy và endpoint đúng.
- Xác nhận monitoring, backup và security agent hoạt động.
- Chạy plan tiếp theo để phát hiện diff ngoài ý muốn.
- Lưu run ID, commit, plan và kết quả kiểm tra.

## 17. Kiểm tra compute sau replacement

Control-plane checks:

- Instance/VM có trạng thái running/ready không?
- Image ID và instance type có đúng không?
- Security groups, subnet, ENI và IAM identity có đúng không?
- Root/data volumes có đúng size, type và encryption không?
- Instance profile/managed identity có hoạt động không?
- Tags và metadata có đúng environment/owner không?

Data-plane/application checks:

- Boot và cloud-init hoàn tất.
- Agent/monitoring/security tooling đã đăng ký.
- Service process đang chạy và listener đúng port.
- Health check pass từ load balancer hoặc service monitor.
- Synthetic transaction hoặc smoke test thành công.
- Error rate, latency và saturation không vượt ngưỡng.
- Client kết nối được qua DNS/service endpoint mong đợi.

Không chỉ dựa vào trạng thái `running`. Một VM running vẫn có thể không khởi động được ứng dụng, mount disk hoặc đăng ký service.

## 18. Xác minh storage và dữ liệu sau thay đổi

Với mỗi volume quan trọng, xác nhận:

- Volume ID đúng và không bị thay ngoài dự kiến.
- Size, type, IOPS/throughput và encryption đúng.
- Snapshot/backup có thể truy cập.
- Volume được attach vào instance mới đúng device mapping.
- Filesystem được mount đúng và có quyền phù hợp.
- Dung lượng hiển thị trong OS khớp với cloud volume sau khi grow filesystem.
- Application đọc/ghi dữ liệu thử nghiệm thành công.
- Không có volume cũ bị bỏ quên hoặc volume mới không được quản lý.

### Kiểm tra tính toàn vẹn dữ liệu

Với dữ liệu quan trọng, dùng checksum, database consistency check hoặc application-level validation phù hợp. Một volume attach thành công không chứng minh dữ liệu không bị hỏng hoặc ứng dụng đang dùng đúng data directory.

## 19. Rollback khi image hoặc size mới không đạt

Rollback strategy phụ thuộc loại thay đổi:

| Thay đổi | Cách rollback thường gặp | Rủi ro cần lưu ý |
| --- | --- | --- |
| Image replacement | Redeploy image ID cũ hoặc chuyển traffic về nhóm cũ. | Image cũ phải còn được giữ và tương thích dữ liệu mới. |
| Instance size update | Đặt lại instance type cũ và apply plan mới. | Có thể cần stop/start và capacity cũ có thể không còn. |
| Data volume increase | Thường không thể giảm volume tại chỗ; giữ size lớn hoặc restore/migrate sang volume mới. | Không cố giảm size trực tiếp nếu API không hỗ trợ. |
| Volume replacement | Restore snapshot vào volume mới, xác minh dữ liệu rồi attach. | Cần kiểm tra AZ, encryption key và downtime. |
| Fleet rollout | Dừng rollout và chuyển traffic về version cũ. | Cần giữ capacity và health của nhóm cũ. |

Không phải mọi thay đổi đều có rollback đối xứng. Ví dụ volume đã tăng size có thể không giảm lại được. Trong trường hợp đó, rollback có thể giữ nguyên volume lớn hơn, hoặc tạo volume mới từ snapshot nếu cần phục hồi trạng thái cũ.

### Không rollback bằng cách chỉ khôi phục state

Khôi phục Terraform state cũ không tự khôi phục image, instance, volume hoặc remote data. State restore có thể làm Terraform hiểu sai resource identity hiện tại. Ưu tiên thay đổi HCL về cấu hình an toàn, tạo plan mới và reconcile state với remote infrastructure.

## 20. Drift và thay đổi ngoài Terraform

Compute/storage có thể bị thay đổi bởi console, autoscaling controller, patch manager hoặc hệ thống backup. Khi remote state khác configuration, Terraform plan có thể đề xuất update hoặc replacement.

Trước khi apply plan sửa drift:

1. Xác định actor và lý do thay đổi nếu audit log có dữ liệu.
2. Xác nhận thay đổi là hợp lệ hay trái policy.
3. Kiểm tra dữ liệu và service impact.
4. Cập nhật HCL nếu thay đổi được chấp nhận.
5. Nếu cần khôi phục, lập plan và approval.
6. Kiểm tra không có controller khác tiếp tục ghi đè thuộc tính.

Ví dụ Auto Scaling Group có thể thay instance ngoài Terraform theo desired capacity. Terraform nên quản lý launch template và ASG configuration; không nên cố quản lý từng instance ephemeral như resource độc lập nếu controller mới là owner của vòng đời instance.

## 21. Kiểm thử thay đổi image/size

Kiểm thử nên tách logic cấu hình khỏi integration test trên cloud thật.

### Terraform Test/plan assertions

Có thể kiểm tra input được truyền vào resource:

```hcl
run "uses_approved_compute_size" {
  command = plan

  variables {
    instance_type = "t3.medium"
    ami_id        = "ami-test-approved"
  }

  assert {
    condition     = aws_instance.application.instance_type == "t3.medium"
    error_message = "Application phải dùng instance type đã được test truyền vào."
  }

  assert {
    condition     = aws_instance.application.ami == "ami-test-approved"
    error_message = "Application phải dùng image ID đã được phê duyệt."
  }
}
```

Assertion này kiểm tra cấu hình dự kiến. Nó không chứng minh provider sẽ update in-place hay replacement trong mọi phiên bản; hành vi đó cần được kiểm tra trong plan với provider version đã ghim.

### Integration test

Trong account/project test cô lập, có thể kiểm tra:

- Tạo instance từ image mới.
- Thay instance size và xác nhận stop/start hoặc replacement behavior.
- Attach data volume độc lập vào instance mới.
- Xác minh dữ liệu tồn tại sau replacement.
- Kiểm tra health check và endpoint switch.
- Thử rollback về image/size cũ.

Không chạy integration test apply vào production. Dùng fixture, quota và cleanup riêng; xác định trước resource nào sẽ bị tạo/xóa.

## 22. Bằng chứng cần lưu

Một change record tốt giúp người khác hiểu resource đã thay đổi thế nào và dữ liệu được bảo vệ ra sao.

| Nhóm | Bằng chứng |
| --- | --- |
| Change scope | Ticket, owner, environment, workspace và mục đích. |
| Source | Commit SHA, image ID/version và provider lock version. |
| Before state | Instance ID, type, image, volume IDs, size và attachment mapping. |
| Plan | Action summary, thuộc tính gây replacement, thứ tự create/destroy và saved plan reference. |
| Backup | Snapshot/backup ID, thời điểm và kết quả validation. |
| Approval | Reviewer, approver, change window và quyết định. |
| Apply | Run ID, actor, timestamps và diagnostics. |
| After state | Resource IDs, image/size, volume attachment, IP/DNS và service health. |
| Data verification | Mount, checksum/database check hoặc application test. |
| Rollback readiness | Image cũ, snapshot, traffic switch và owner. |

Không đưa credential, raw state hoặc plan chứa dữ liệu nhạy cảm vào ticket công khai. Lưu evidence trong hệ thống có quyền truy cập phù hợp.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Đổi image làm instance replacement | Image ID là thuộc tính cần tạo instance mới. | Review replacement, backup disk và rollout strategy. |
| Đổi size nhưng service bị gián đoạn | Provider/API cần stop/start hoặc workload không chịu được restart. | Dùng maintenance window, health check và capacity dự phòng. |
| Replacement làm mất dữ liệu | Dữ liệu nằm trên root/ephemeral disk bị xóa theo instance. | Tách data volume, backup/snapshot và xác minh retention. |
| Volume tăng size nhưng OS vẫn thấy dung lượng cũ | Partition/filesystem chưa được mở rộng. | Thực hiện OS-level grow/resize theo filesystem và kiểm tra sau đó. |
| `create_before_destroy` không tạo được resource mới | Tên duy nhất, quota, IP hoặc attachment constraint. | Thiết kế naming/identity mới hoặc rollout qua fleet/load balancer. |
| `prevent_destroy` chặn plan | Replacement cần destroy resource cũ. | Thực hiện migration/exception có review; không gỡ guardrail tùy tiện. |
| Plan không thay image dù image mới đã publish | Data source filter/cache/refresh hoặc input đang pin ID cũ. | Kiểm tra data source, filter và giá trị image ID thực tế. |
| Plan tự đổi image qua nhiều lần | Dùng `most_recent` và image catalog thay đổi. | Promote và pin image ID/version cho release. |
| Instance mới healthy nhưng traffic vẫn vào instance cũ | Target registration/DNS/endpoint chưa chuyển. | Kiểm tra load balancer, service discovery và TTL. |
| Volume cũ còn tồn tại sau replacement | Retention hoặc delete-on-termination không xóa volume. | Reconcile ownership, backup và cleanup theo policy. |
| Rollback state làm plan phá resource | State không phản ánh remote resource hiện tại. | Reconcile HCL/state và tạo plan mới, không restore state như rollback mặc định. |

## 24. Quy trình thực hành end-to-end

1. **Xác định mục tiêu:** nâng size, đổi image, tăng storage hay thay compute resource.
2. **Xác định owner:** workspace, account, region, resource address và service owner.
3. **Thu thập baseline:** instance/image/size, volume IDs, IP/DNS, health và dependencies.
4. **Đánh giá dữ liệu:** root disk, data disk, ephemeral storage, backup và RPO/RTO.
5. **Chuẩn bị input:** pin image version và chọn size đã kiểm thử.
6. **Chạy static checks/test:** format, validate và plan assertions.
7. **Tạo plan:** đọc action, ForceNew/replacement, thứ tự create/destroy và dependency changes.
8. **Đánh giá rollout:** downtime, quota, IP, health checks, traffic switch và maintenance window.
9. **Backup:** tạo snapshot/backup và xác minh khả năng restore.
10. **Review/approve:** compute owner, storage owner và platform/security review theo mức độ rủi ro.
11. **Apply:** dùng plan đã review và theo dõi run.
12. **Xác minh compute:** image, size, ID, network, IAM và service health.
13. **Xác minh storage:** volume, encryption, mount, filesystem và data integrity.
14. **Xác minh traffic:** DNS, load balancer, endpoint và application smoke test.
15. **Post-apply plan:** kiểm tra không còn diff ngoài ý muốn.
16. **Lưu evidence:** commit, plan, backup, approval, run ID và kết quả kiểm tra.
17. **Theo dõi:** metrics, error rate, capacity và drift sau thay đổi.

## 25. Checklist review trước và sau replacement

**Compute và image**

- Image ID/version có được phê duyệt và pin không?
- Architecture, OS, agent và package có tương thích không?
- Size mới có quota/capacity trong region/AZ không?
- Provider version và plan có chỉ rõ in-place hay replacement không?
- Có cần stop/start hoặc maintenance window không?

**Storage và dữ liệu**

- Dữ liệu nằm trên root, data hay ephemeral disk?
- `delete_on_termination` có đúng yêu cầu retention không?
- Volume có được tách khỏi instance lifecycle khi cần không?
- Snapshot/backup đã hoàn tất và có thể restore chưa?
- Filesystem có cần grow sau khi volume tăng size không?
- Có kiểm tra data integrity sau attach/restore không?

**Dependency và availability**

- Resource nào tham chiếu instance ID cũ?
- IP, ENI, DNS và load balancer target có thay đổi không?
- Có thể chạy old/new resource song song không?
- `create_before_destroy` có khả thi với naming, quota và attachment không?
- `prevent_destroy` có chặn migration dự kiến không?
- Health check, traffic switch và rollback có tiêu chí rõ không?

**Plan và evidence**

- Workspace, account, region và commit đúng không?
- Plan có replacement hoặc destroy ngoài dự kiến không?
- Saved plan có được bảo vệ và chưa stale không?
- Approval, backup, run ID và after-state evidence đã được lưu chưa?
- Post-apply plan có ổn định không?

## Kết luận

Thay đổi machine size, image hoặc storage có thể là update in-place hoặc replacement tùy resource, provider và cloud API. Terraform plan là bằng chứng quan trọng để xác định action, thuộc tính gây replacement và thứ tự create/destroy; reviewer còn phải đánh giá downtime, dependency, IP/DNS và vòng đời dữ liệu. Hãy tách persistent storage khỏi compute khi cần giữ dữ liệu, backup trước thao tác rủi ro, dùng lifecycle meta-arguments có chủ đích và kiểm tra service/data sau apply. Một thay đổi chỉ hoàn tất khi compute mới healthy, dữ liệu được bảo toàn, traffic hoạt động đúng và evidence có thể truy vết.
