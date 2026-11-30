# Kiểm soát tài nguyên thực hành, lịch dọn dẹp và ngân sách

Môi trường thực hành Terraform giúp người học thử provider, resource, module, state và quy trình plan/apply trên hạ tầng thật hoặc môi trường mô phỏng. Nếu không giới hạn phạm vi, tài nguyên lab có thể tồn tại sau buổi học, tạo chi phí ngoài dự kiến hoặc ảnh hưởng tới tài nguyên dùng chung. Một module Terraform có thể khai báo đúng cấu hình nhưng vẫn tạo ra quá nhiều instance, volume lớn, địa chỉ IP tính phí hoặc dịch vụ chạy liên tục.

Quản lý lab cần kết hợp ba nhóm kiểm soát: **giới hạn tài nguyên được phép tạo**, **lịch dọn dẹp có thể kiểm chứng**, và **ngân sách có cảnh báo, owner cùng hành động xử lý**. Các quy tắc này cần xuất hiện trong module, input validation, tag, policy và pipeline. Tài nguyên quan trọng hoặc dùng chung phải có cơ chế bảo vệ riêng để lịch cleanup không xóa nhầm.

Bài học này trình bày cách xác định phạm vi lab, đặt giới hạn số lượng và kích thước resource, gắn metadata để truy vết, ước tính và theo dõi chi phí, dùng TTL để lên lịch dọn dẹp, tổ chức state riêng cho môi trường tạm thời và xây dựng quy trình cleanup an toàn.

## 1. Vì sao cần kiểm soát tài nguyên lab?

Một bài thực hành có thể tạo nhiều loại tài nguyên:

- Compute instance, container cluster hoặc managed node.
- Disk, snapshot, object storage và database.
- VPC, subnet, NAT gateway, load balancer và public IP.
- Log, metric, trace và backup.
- IAM role, policy và secret.
- DNS record, certificate và endpoint.
- Dịch vụ managed có phí theo giờ, request, throughput hoặc dung lượng.

Một số tài nguyên tiếp tục tính phí ngay cả khi không có người sử dụng. Ví dụ, máy ảo đang chạy tính phí theo thời gian; disk và snapshot có thể tính phí theo dung lượng; NAT gateway, load balancer hoặc database có thể phát sinh chi phí cố định theo giờ; log và backup tăng dần theo dữ liệu lưu trữ.

Dọn instance chưa chắc đã dọn toàn bộ chi phí. Cần hiểu dependency và vòng đời của từng resource type.

### 1.1. Ba lớp kiểm soát bổ sung cho nhau

| Lớp | Câu hỏi cần trả lời | Cơ chế thường dùng |
|---|---|---|
| Resource guardrails | Lab được phép tạo những gì và tối đa bao nhiêu? | Input validation, policy, quota, allowlist |
| Cleanup lifecycle | Khi nào và bằng cách nào tài nguyên bị thu hồi? | TTL tag, scheduler, pipeline destroy, owner review |
| Cost governance | Ai chịu trách nhiệm và chi phí có vượt ngưỡng không? | Cost tag, budget, forecast, alert, cost report |

Không một lớp nào thay thế hai lớp còn lại. Budget alert không ngăn resource được tạo; TTL tag không tự xóa resource; lệnh destroy không chứng minh mọi tài nguyên liên quan đã được thu hồi.

### 1.2. Mục tiêu của môi trường thực hành

Một lab được quản lý tốt cần:

- Có phạm vi resource và region rõ ràng.
- Có owner và mục đích sử dụng.
- Có giới hạn về số lượng, kích thước và thời gian tồn tại.
- Có state riêng, không dùng chung với production.
- Có lịch cleanup và điều kiện bảo vệ.
- Có budget/alert và quy trình phản ứng.
- Có log để truy vết người tạo, người dọn và kết quả.
- Có cách phục hồi dữ liệu nếu lab chứa dữ liệu cần giữ.

## 2. Xác định phạm vi và phân loại tài nguyên

Trước khi viết policy hoặc pipeline, lập danh sách resource mà bài thực hành cần. Không nên cấp quyền tạo toàn bộ loại resource trong cloud account chỉ vì người học đang làm bài Terraform.

### 2.1. Lập danh mục tài nguyên

| Nhóm | Ví dụ | Rủi ro chi phí/vận hành |
|---|---|---|
| Compute | VM, instance, node pool | Phí chạy theo giờ, capacity lớn |
| Storage | Disk, bucket, snapshot | Dung lượng tích lũy, retention |
| Network | NAT, load balancer, public IP | Phí cố định hoặc theo lưu lượng |
| Database | Managed DB, cache | Instance chạy liên tục, backup |
| Observability | Log, metric, tracing | Phí ingest và lưu trữ |
| Identity | Role, policy, service account | Quyền truy cập và tài nguyên còn sót |
| DNS/edge | Zone, record, CDN | Phí request hoặc subscription |

Với mỗi resource type, ghi rõ liệu bài lab có thật sự cần nó hay có thể dùng một lựa chọn đơn giản hơn. Nếu chỉ cần thử HCL và state, có thể chọn resource ít chi phí và dễ xóa.

### 2.2. Phân loại theo vòng đời

Có thể chia resource thành bốn nhóm:

- **Ephemeral:** chỉ tồn tại trong một buổi học hoặc một bài thực hành; được phép tự động dọn sau TTL.
- **Reusable lab foundation:** tài nguyên nền tảng dùng chung, được owner vận hành riêng và không bị cleanup job của học viên xóa.
- **Persistent learning data:** dữ liệu cần giữ để tiếp tục bài học; cần backup và thời hạn lưu rõ.
- **Protected/shared:** tài nguyên dùng chung hoặc có ảnh hưởng lớn; cần approval riêng cho mọi thao tác phá hủy.

Phân loại này phải được thể hiện bằng tag, state boundary hoặc policy có thể kiểm tra. Không chỉ dựa vào tên resource.

### 2.3. Xác định phạm vi account và region

Mỗi bài lab nên chỉ rõ:

- Cloud account, subscription hoặc project.
- Region/zone được phép.
- Root module được chạy.
- Backend và state key.
- Resource types được phép.
- Provider identity được sử dụng.
- Owner và thời hạn lab.
- Những tài nguyên nằm ngoài phạm vi.

Nếu có thể, dùng account/project riêng cho lab. Đây là ranh giới tốt hơn so với việc dựa hoàn toàn vào tag trong một account chứa cả tài nguyên production.

## 3. Thiết lập allowlist và giới hạn resource

Terraform module nên chỉ nhận các input cần thiết cho bài thực hành. Không cung cấp các biến quá rộng như tùy ý chọn mọi instance type, region hoặc số lượng resource.

### 3.1. Giới hạn số lượng

~~~hcl
variable "instance_count" {
  description = "Số instance cho lab"
  type        = number
  default     = 1

  validation {
    condition = var.instance_count >= 1 &&
      var.instance_count <= 3 &&
      var.instance_count == floor(var.instance_count)

    error_message = "instance_count phải là số nguyên từ 1 đến 3."
  }
}
~~~

Validation chặn giá trị nằm ngoài giới hạn giao diện module. Nó không thay thế quota của cloud account, vì resource có thể được tạo từ module hoặc pipeline khác.

### 3.2. Allowlist instance type

~~~hcl
variable "instance_type" {
  description = "Loại instance được phép trong lab"
  type        = string
  default     = "t3.micro"

  validation {
    condition = contains([
      "t3.micro",
      "t3.small"
    ], var.instance_type)

    error_message = "instance_type chỉ được dùng t3.micro hoặc t3.small."
  }
}
~~~

Danh sách trong ví dụ chỉ minh họa. Cần chọn instance type thực tế theo region, provider và bài học. Không đưa loại máy lớn vào allowlist nếu lab không cần.

### 3.3. Giới hạn region

~~~hcl
variable "region" {
  description = "Region được phép cho lab"
  type        = string
  default     = "ap-southeast-1"

  validation {
    condition = contains([
      "ap-southeast-1"
    ], var.region)

    error_message = "Lab này chỉ được triển khai trong region đã được phê duyệt."
  }
}
~~~

Validation giúp module từ chối region ngoài danh sách. Cần thêm policy hoặc provider configuration để bảo đảm mọi resource thực sự được tạo trong region đã chọn; một module có thể dùng nhiều provider alias hoặc gọi module con có provider riêng.

### 3.4. Giới hạn storage và retention

~~~hcl
variable "volume_size_gb" {
  description = "Dung lượng volume cho lab"
  type        = number
  default     = 10

  validation {
    condition = var.volume_size_gb >= 8 &&
      var.volume_size_gb <= 30 &&
      var.volume_size_gb == floor(var.volume_size_gb)

    error_message = "volume_size_gb phải là số nguyên từ 8 đến 30."
  }
}
~~~

Giới hạn dung lượng giúp tránh vô tình tạo volume rất lớn. Tuy nhiên, snapshot, backup và object storage có vòng đời riêng; cần đặt retention và cleanup riêng cho chúng.

### 3.5. Kết hợp validation với policy

Validation bảo vệ giao diện của một module. Policy-as-code có thể kiểm tra toàn bộ Terraform plan, kể cả resource đến từ module khác hoặc cấu hình được tạo động.

Ví dụ policy có thể yêu cầu:

- Chỉ dùng region được phê duyệt.
- Instance type thuộc allowlist.
- Số lượng instance không vượt ngưỡng.
- Resource lab phải có tag owner, purpose và expires_at.
- Không tạo loại dịch vụ có chi phí cao trong account lab.
- Không tạo public endpoint nếu bài thực hành không cần.

Dùng nhiều lớp giúp giảm rủi ro khi một module bị thay đổi hoặc người dùng tạo resource trực tiếp trong root module.

## 4. Dùng tag để xác định owner và vòng đời

Tag/label là metadata quan trọng để truy vết và tự động hóa cleanup. Chọn một bộ key thống nhất và áp dụng cho tất cả resource có hỗ trợ tag.

| Tag | Ví dụ giá trị | Mục đích |
|---|---|---|
| managed-by | terraform | Nhận diện công cụ quản lý |
| environment | lab | Phân loại môi trường |
| owner | learner-123 hoặc team | Người/nhóm chịu trách nhiệm |
| purpose | terraform-network-lab | Mục đích tạo resource |
| cost-center | training | Phân bổ chi phí |
| created-at | timestamp UTC | Truy vết thời điểm tạo |
| expires-at | timestamp UTC | Mốc dự kiến cleanup |
| ttl-hours | 8 | Thời lượng lab theo quy ước |

Giá trị owner nên dùng định danh nội bộ được phép chia sẻ trong hệ thống vận hành; không ghi thông tin cá nhân không cần thiết.

### 4.1. Tạo tag mặc định trong module

Có thể chuẩn hóa tag bằng local:

~~~hcl
variable "owner" {
  type = string
}

variable "lab_id" {
  type = string
}

variable "expires_at" {
  description = "Thời điểm hết hạn theo UTC"
  type        = string
}

locals {
  common_tags = {
    ManagedBy    = "terraform"
    Environment  = "lab"
    Owner        = var.owner
    Purpose      = var.lab_id
    ExpiresAt    = var.expires_at
    CostCenter   = "training"
  }
}
~~~

Resource hỗ trợ tags có thể nhận local.common_tags kết hợp tag riêng. Cách merge cần thống nhất để tag do module quản lý không bị ghi đè ngoài chủ đích.

### 4.2. Tag không tự dọn resource

Một tag expires-at chỉ là metadata. Cloud provider không nhất thiết tự xóa resource khi thời điểm đó đến.

Cần một scheduler hoặc cleanup service đọc tag, xác minh resource thuộc phạm vi được phép và thực hiện quy trình thu hồi. Không giả định chỉ cần gắn TTL tag là chi phí sẽ tự dừng.

### 4.3. Không dùng tag làm ranh giới bảo mật duy nhất

Tag có thể bị thiếu, sửa hoặc xóa. Cleanup job cần kiểm tra account/project, resource ID, owner, resource type và state ownership. Với môi trường có rủi ro cao, dùng account/project riêng hoặc role giới hạn phạm vi.

## 5. Ước tính chi phí trước khi tạo hạ tầng

Trước khi apply, cần ước tính chi phí dựa trên resource và thời gian tồn tại dự kiến.

### 5.1. Nhận diện cost drivers

Chi phí thường phụ thuộc vào:

- Số lượng instance và số giờ chạy.
- Loại instance, CPU, memory và accelerator.
- Dung lượng disk, snapshot và object storage.
- Data transfer giữa zone, region hoặc Internet.
- NAT gateway, load balancer và public IP.
- Database class, storage, backup và I/O.
- Log ingestion, metric cardinality và retention.
- Request count, throughput và thời gian giữ tài nguyên.

Một lab ngắn vẫn có thể tạo chi phí đáng kể nếu tạo NAT gateway, database lớn hoặc tài nguyên chạy liên tục sau khi người học rời đi.

### 5.2. Dùng cost estimation trên Terraform plan

Có thể tích hợp công cụ ước tính chi phí như Infracost hoặc công cụ tương đương. Luồng phổ biến là tạo Terraform plan, xuất plan JSON và phân tích thay đổi dự kiến.

~~~bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
infracost breakdown --path tfplan.json
~~~

Cú pháp chính xác và cách tích hợp phụ thuộc phiên bản Infracost. Đọc tài liệu phiên bản được pin và bảo vệ plan JSON vì nó có thể chứa dữ liệu nhạy cảm.

### 5.3. Hiểu giới hạn của cost estimate

Ước tính có thể không bao gồm đầy đủ:

- Data transfer hoặc request phát sinh thực tế.
- Discount, savings plan hoặc committed use.
- Thuế và phí theo hợp đồng.
- Resource chưa được công cụ hỗ trợ.
- Chi phí tăng theo lưu lượng hoặc dung lượng.
- Chi phí ngoài Terraform như license hoặc dịch vụ bên thứ ba.

Dùng estimate để so sánh và phát hiện thay đổi lớn, không coi đó là hóa đơn chính xác.

### 5.4. Đặt ngưỡng cost delta

Pipeline có thể so sánh chi phí dự kiến trước và sau thay đổi. Ví dụ policy nội bộ có thể yêu cầu review bổ sung khi chi phí tháng tăng vượt ngưỡng hoặc khi một resource mới có chi phí cố định đáng kể.

Ngưỡng phải phù hợp với account, môi trường và ngân sách. Một con số duy nhất cho mọi lab có thể quá chặt với workload dài hạn hoặc quá lỏng với bài thực hành ngắn.

## 6. Thiết lập ngân sách và cảnh báo

Budget giúp theo dõi mức chi tiêu so với kế hoạch. Nó thường cung cấp cảnh báo theo actual cost hoặc forecast, nhưng không nhất thiết tự ngăn resource được tạo.

### 6.1. Chọn phạm vi budget

Có thể tạo budget theo:

- Account/project.
- Cost center hoặc tag.
- Môi trường lab.
- Nhóm người học hoặc cohort.
- Dịch vụ hoặc resource group.
- Tháng hoặc chu kỳ đào tạo.

Budget theo tag chỉ hiệu quả khi tag được áp dụng nhất quán và hệ thống billing đã nhận diện các tag đó.

### 6.2. Chọn ngưỡng cảnh báo

Ví dụ quy ước:

| Ngưỡng | Hành động |
|---|---|
| 50% budget | Thông báo owner và nhóm vận hành |
| 75% budget | Kiểm tra resource còn chạy và forecast |
| 90% budget | Tạm dừng cấp lab mới hoặc yêu cầu review |
| 100% budget | Kích hoạt quy trình xử lý vượt ngân sách |

Các ngưỡng này chỉ là ví dụ. Cần cấu hình theo chính sách tài chính và khả năng cảnh báo của cloud provider.

### 6.3. Actual cost và forecast khác nhau

- **Actual cost** phản ánh chi phí đã được ghi nhận trong billing, thường có độ trễ.
- **Forecast cost** dự báo chi phí cuối chu kỳ dựa trên xu hướng hiện tại.

Không chờ actual cost đạt 100% mới hành động nếu forecast đã cho thấy nguy cơ vượt budget. Ngược lại, cần hiểu độ trễ billing trước khi kết luận một lab đã hết chi phí.

### 6.4. Alert không phải hard spending cap

Budget alert thường gửi thông báo; nó không tự động dừng mọi resource. Một số dịch vụ có cơ chế quota hoặc spending limit riêng, nhưng không nên giả định budget có thể cắt chi phí tức thời.

Nếu cần giới hạn cứng, kết hợp quota, policy chặn tạo resource, role giới hạn quyền, scheduler và quy trình phản ứng. Hành động tự động tắt hoặc xóa tài nguyên cần được kiểm soát vì có thể làm gián đoạn dịch vụ hoặc mất dữ liệu.

## 7. Thiết kế TTL cho lab

TTL (time to live) là thời hạn mà tài nguyên lab được phép tồn tại. TTL giúp xác định khi nào resource cần được xem xét và thu hồi.

### 7.1. Chọn TTL theo mục tiêu bài học

| Loại lab | TTL tham khảo | Cách xử lý |
|---|---|---|
| Bài thử HCL ngắn | 2-4 giờ | Tự động cleanup sau khi hết hạn |
| Lab network/compute | 8 giờ | Nhắc owner trước khi dọn |
| Bài cần tiếp tục ngày sau | 24-48 giờ | Yêu cầu gia hạn rõ ràng |
| Lab có dữ liệu cần giữ | Theo kế hoạch riêng | Backup/export trước cleanup |

Thời lượng thực tế phụ thuộc lịch học, chi phí và khả năng phục hồi. Không dùng TTL quá ngắn khiến người học mất môi trường giữa bài.

### 7.2. Tính expires_at

Có thể tính thời điểm hết hạn ở hệ thống cấp lab hoặc CI, rồi truyền vào Terraform dưới dạng input. Nên dùng timestamp UTC và định dạng thống nhất, ví dụ RFC 3339.

~~~hcl
variable "expires_at" {
  description = "Thời điểm hết hạn của lab theo UTC"
  type        = string
  nullable    = false

  validation {
    condition     = can(timecmp(var.expires_at, "2030-01-01T00:00:00Z"))
    error_message = "expires_at phải là timestamp RFC 3339 hợp lệ."
  }
}
~~~

Ví dụ này kiểm tra chuỗi có thể được diễn giải bởi timecmp; trong thực tế, cần xác định thêm chính sách giới hạn thời gian tối đa và bảo đảm timestamp do hệ thống tin cậy cấp.

Không để người học tùy ý đặt expires_at xa vô hạn nếu lab có ngân sách giới hạn.

### 7.3. TTL tag cần có owner

Mỗi resource ephemeral nên có owner, lab ID và expires_at. Cleanup service cần biết liên hệ với ai khi phát hiện resource hết hạn hoặc metadata thiếu.

Resource thiếu owner hoặc TTL nên được đưa vào hàng đợi điều tra, không tự động xóa chỉ dựa trên một tag khác.

### 7.4. Gia hạn TTL có kiểm soát

Có thể cho phép owner gia hạn trước thời điểm hết hạn. Gia hạn cần:

- Có lý do.
- Có thời hạn mới.
- Kiểm tra budget.
- Ghi lại người yêu cầu và người phê duyệt nếu cần.
- Cập nhật tag/metadata.
- Không vượt giới hạn TTL tối đa của chương trình.

Không gia hạn tự động vô thời hạn chỉ vì resource vẫn đang hoạt động.

## 8. Thiết kế môi trường ephemeral

Môi trường ephemeral là môi trường được tạo cho một lần thực hành và có thể thu hồi sau khi hoàn thành.

### 8.1. Mỗi lab có định danh riêng

Dùng lab ID ổn định để đặt tên resource và state. Ví dụ:

~~~text
lab-terraform-2026-001
lab-terraform-2026-002
~~~

Không dùng tên chung như test cho mọi người học nếu nhiều lab có thể chạy đồng thời. Tên cần đủ duy nhất trong phạm vi provider.

### 8.2. Tách state theo lab

Mỗi môi trường ephemeral nên có state riêng hoặc state scope rõ ràng. Ví dụ state key:

~~~text
training/lab-terraform-2026-001/terraform.tfstate
training/lab-terraform-2026-002/terraform.tfstate
~~~

Không dùng chung state với production hoặc foundation. State riêng giúp cleanup chỉ tác động tới resource của lab tương ứng và giảm blast radius.

### 8.3. Tái sử dụng module có giới hạn

Root module của lab có thể gọi các child module chuẩn, nhưng input phải bị giới hạn:

~~~hcl
module "lab_compute" {
  source = "../../modules/lab-compute"

  instance_count = var.instance_count
  instance_type  = var.instance_type
  volume_size_gb = var.volume_size_gb
  tags           = local.common_tags
}
~~~

Module chuẩn nên có validation và policy. Tránh cho phép lab truyền tùy ý một resource type có chi phí cao hoặc quyền truy cập rộng.

### 8.4. Không tạo địa chỉ resource thay đổi theo thời gian

Tránh dùng timestamp trực tiếp làm key của for_each hoặc resource address. Nếu mỗi lần chạy tạo key mới, Terraform có thể coi resource cũ cần xóa và resource mới cần tạo.

Dùng lab ID ổn định do pipeline cấp. TTL là metadata vòng đời, không phải định danh resource.

## 9. Lập lịch dọn dẹp tài nguyên

Terraform không tự lên lịch destroy chỉ vì resource có tag TTL. Cần một scheduler bên ngoài như CI scheduled pipeline, cloud scheduler hoặc automation service.

### 9.1. Luồng cleanup định kỳ

~~~mermaid
flowchart TD
    A["Scheduler chạy theo lịch"] --> B["Đọc danh sách lab hết hạn"]
    B --> C["Xác minh account, state, owner và TTL"]
    C --> D{"Resource thuộc phạm vi ephemeral?"}
    D -->|"Không / chưa rõ"| E["Đưa vào hàng đợi điều tra"]
    D -->|"Có"| F["Tạo destroy plan"]
    F --> G["Review theo policy"]
    G --> H{"Đủ điều kiện cleanup?"}
    H -->|"Không"| E
    H -->|"Có"| I["Apply saved destroy plan"]
    I --> J["Xác minh resource đã được thu hồi"]
    J --> K["Ghi audit và đóng lab"]
~~~

Scheduler chỉ nên khởi động quy trình. Việc xác minh phạm vi và plan review vẫn cần được thực hiện trước khi destroy.

### 9.2. Cleanup theo state riêng

Nếu mỗi lab có state riêng, cleanup có thể chạy trong đúng root module và backend config của lab đó.

Ví dụ quy trình lệnh:

~~~bash
terraform init -input=false -backend-config=backend.hcl
terraform workspace show
terraform plan -destroy -out=cleanup.tfplan
terraform show cleanup.tfplan
terraform apply -input=false cleanup.tfplan
~~~

Các lệnh trên là ví dụ cho một lab đã được xác minh hết hạn và được phép hủy. terraform plan -destroy lập kế hoạch destroy toàn bộ resource do state hiện tại quản lý. Chỉ chạy trong state riêng của lab; không dùng state chứa tài nguyên dùng chung hoặc production.

### 9.3. Kiểm tra trước khi destroy

Cleanup job cần xác minh:

- State key thuộc đúng lab ID.
- Backend account/project và region đúng.
- Workspace đúng.
- Resource có tag owner và purpose phù hợp.
- TTL đã hết hạn và không có gia hạn còn hiệu lực.
- Không có resource protected/shared trong state.
- Không có apply khác đang chạy.
- Có backup/export nếu dữ liệu cần giữ.
- Destroy plan không chứa resource ngoài dự kiến.

Nếu bất kỳ điều kiện nào không đạt, dừng cleanup và chuyển owner xử lý.

### 9.4. Không xóa resource chỉ dựa trên tên hoặc tag

Tên resource và tag có thể bị trùng, sai hoặc thay đổi. Cleanup nên đối chiếu resource ID, state ownership và account/project.

Nếu resource không có state hoặc đã drift khỏi state, không tự động xóa theo tên. Cần inventory và xác nhận owner trước.

## 10. Bảo vệ tài nguyên không được phép cleanup

Một số resource không nên bị xóa bởi lịch cleanup thông thường:

- Shared network hoặc identity foundation.
- Backend lưu Terraform state.
- Database có dữ liệu cần giữ.
- Bucket lưu artifact hoặc backup.
- DNS zone dùng chung.
- Logging/audit service.
- Resource thuộc team khác.
- Resource có retention hoặc legal hold.

### 10.1. Dùng state boundary

Đặt resource persistent trong root module/state riêng. Lab ephemeral chỉ tham chiếu tài nguyên nền tảng qua output hoặc data source.

Đây là biện pháp quan trọng hơn việc chỉ gắn tag protected=true, vì cleanup plan của một state chỉ có thể quản lý các resource được ghi trong state đó.

### 10.2. Dùng prevent_destroy khi phù hợp

Terraform lifecycle có thể chặn destroy ngoài chủ đích:

~~~hcl
resource "aws_s3_bucket" "shared_artifacts" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
~~~

prevent_destroy hữu ích cho resource quan trọng, nhưng không thay thế backup, IAM và state boundary. Nếu block resource bị xóa khỏi cấu hình, protection này không phải cơ chế đảm bảo tồn tại độc lập trong mọi tình huống. Cần kiểm tra hành vi theo Terraform version và workflow cụ thể.

### 10.3. Kiểm soát deletion approval

Với resource persistent hoặc có dữ liệu, destroy cần approval riêng. Có thể yêu cầu hai người review, ticket cleanup và xác nhận backup trước khi apply destroy plan.

Không dùng cùng một approval gate cho lab tạm thời và database production.

## 11. Kiểm soát ngân sách theo lab và owner

Budget toàn account có thể không chỉ ra lab nào đang tiêu tốn chi phí. Kết hợp tag, account/project riêng và báo cáo cost allocation để xác định nguồn phát sinh.

### 11.1. Cost attribution

Các trường metadata nên thống nhất:

- Cost center hoặc chương trình đào tạo.
- Lab ID.
- Owner/team.
- Environment.
- Purpose.
- Created at và expires at.

Nếu cloud provider có cost allocation tags, cần bật và chờ dữ liệu billing được phân loại. Một tag mới có thể không xuất hiện ngay trong báo cáo chi phí.

### 11.2. Budget theo cohort hoặc lớp học

Có thể đặt ngân sách theo nhóm người học hoặc cohort. Ví dụ, mỗi cohort có budget tổng; mỗi lab có giới hạn riêng; alert được gửi cho owner và người vận hành.

Không nên dùng budget chỉ theo người dùng nếu nhiều resource dùng chung không thể phân bổ chính xác. Trong trường hợp đó, phân tách project/account hoặc cost center sẽ rõ hơn.

### 11.3. Phát hiện tài nguyên idle

Ngoài TTL, theo dõi các resource ít hoặc không sử dụng:

- Instance CPU/network gần như không hoạt động.
- Disk còn tồn tại sau khi compute bị xóa.
- Load balancer không có target.
- Public IP không gắn vào resource.
- Snapshot cũ vượt retention.
- Log group hoặc bucket tăng dung lượng không có giới hạn.

Idle không luôn đồng nghĩa có thể xóa. Xác minh owner, purpose và retention trước khi cleanup.

## 12. Policy-as-code cho tài nguyên và chi phí

Policy có thể kiểm tra Terraform plan để bảo đảm lab chỉ tạo tài nguyên nằm trong giới hạn.

### 12.1. Các quy tắc nên có

- Chỉ cho phép provider/resource types đã phê duyệt.
- Giới hạn region và instance type.
- Giới hạn số lượng compute.
- Giới hạn dung lượng storage.
- Bắt buộc owner, lab ID, purpose và expires_at.
- Không cho phép public exposure ngoài bài học.
- Không tạo managed service có chi phí cao nếu không được duyệt.
- Chặn resource không có cleanup strategy.
- Yêu cầu approval nếu plan có destroy hoặc replacement resource protected.

### 12.2. Kiểm tra tag bắt buộc

Policy có thể kiểm tra mọi resource cần tag owner và expiration. Với resource type không hỗ trợ tag, cần cơ chế inventory khác hoặc exception có lý do.

Không suppress rule cho toàn module chỉ vì một resource type không hỗ trợ tag.

### 12.3. Kiểm tra cost estimate

Có thể đặt policy dựa trên cost estimate nếu công cụ cung cấp dữ liệu phù hợp. Ví dụ:

- Chặn plan có monthly delta vượt ngưỡng lab.
- Yêu cầu approval nếu thêm database hoặc NAT gateway.
- Cảnh báo nếu số lượng instance vượt budget.
- Chặn tài nguyên có chi phí cố định cao trong môi trường ephemeral.

Cost estimate không phải dữ liệu chính xác tuyệt đối. Policy cần ghi rõ ngưỡng, đơn vị, chu kỳ và nguồn giá được sử dụng.

## 13. Quy trình cleanup có kiểm soát

Một cleanup run nên có log và kết quả rõ ràng.

### Bước 1 — Discovery

Tìm lab đã hết TTL từ inventory/tag hoặc hệ thống cấp lab. Không tự tìm mọi resource trong account rồi giả định chúng thuộc lab.

### Bước 2 — Ownership check

Đối chiếu lab ID, owner, account/project, root module và state key. Nếu không xác định được owner, đưa vào hàng đợi điều tra.

### Bước 3 — Eligibility check

Kiểm tra TTL, gia hạn, trạng thái khóa, resource protected, backup và các điều kiện ngoại lệ.

### Bước 4 — Plan

Tạo destroy plan trong đúng root module và state. Lưu plan cùng metadata về commit, state identity, lab ID và thời điểm.

### Bước 5 — Review

Review danh sách resource sẽ bị xóa. Với lab ephemeral có policy tự động, vẫn cần các guardrail đã được phê duyệt và cơ chế dừng khi phát hiện resource ngoài phạm vi.

### Bước 6 — Apply

Apply chính saved destroy plan đã được chấp nhận. Không tạo plan mới trong bước apply nếu quy trình yêu cầu review artifact.

### Bước 7 — Verify

Kiểm tra resource đã bị thu hồi, disk/snapshot/IP phụ trợ không còn ngoài dự kiến và state không còn resource thuộc lab.

### Bước 8 — Audit

Ghi lab ID, owner, resource IDs, commit, state key, người/job thực hiện, plan result, thời điểm và ngoại lệ.

### Bước 9 — Close

Đánh dấu lab đã đóng trong hệ thống inventory hoặc cấp lab. Giữ audit record theo retention policy.

## 14. Xử lý cleanup thất bại

Cleanup có thể thất bại vì dependency, quyền, API throttling, resource protection hoặc state lock.

### 14.1. State lock đang được giữ

Không force unlock chỉ để cleanup tiếp tục. Xác định job đang giữ lock, chờ hoặc xử lý theo quy trình khóa của backend. Force unlock chỉ dùng khi đã xác nhận lock bị bỏ lại và có người chịu trách nhiệm.

### 14.2. Resource bị xóa ngoài Terraform

Nếu người vận hành đã xóa resource trực tiếp, plan có thể phản ánh object không còn tồn tại. Review state và plan; không import lại một resource đã bị xóa.

### 14.3. Resource phụ trợ còn sót

Một số resource có vòng đời độc lập như snapshot, log group, public IP hoặc backup. Kiểm tra inventory và provider dependency. Không giả định destroy một parent resource sẽ xóa mọi dữ liệu liên quan.

### 14.4. Destroy plan có resource ngoài phạm vi

Dừng ngay. Xác minh backend, workspace, state key, root module và ownership. Không apply cho tới khi xác định nguyên nhân.

### 14.5. Cleanup bị gián đoạn

Terraform có thể đã xóa một phần resource trước khi job dừng. Chạy lại discovery và tạo plan mới từ state hiện tại. Không tái sử dụng saved plan cũ khi state đã thay đổi.

## 15. Gia hạn và khôi phục lab

Không phải mọi lab hết hạn đều phải xóa ngay. Có thể có trường hợp người học cần tiếp tục hoặc cần giữ dữ liệu.

### 15.1. Quy trình gia hạn

- Owner gửi yêu cầu trước khi hết TTL.
- Xác định mục tiêu và thời gian cần thêm.
- Kiểm tra budget và quota.
- Kiểm tra resource còn cần thiết.
- Cập nhật expires_at.
- Ghi lại approval nếu môi trường yêu cầu.
- Xác minh scheduler nhận thời hạn mới.

Gia hạn nên có giới hạn tổng thời gian để tránh lab trở thành môi trường persistent ngoài quản lý.

### 15.2. Backup trước cleanup

Nếu lab có dữ liệu cần giữ:

- Export dữ liệu theo định dạng được hỗ trợ.
- Kiểm tra backup có thể đọc/restore.
- Xác nhận retention và quyền truy cập.
- Tách backup khỏi state ephemeral.
- Xác nhận backup không tự tạo chi phí kéo dài ngoài dự kiến.

Không coi Terraform state là backup dữ liệu ứng dụng. State lưu metadata quản lý hạ tầng, không thay thế backup database hoặc object data.

### 15.3. Recreate thay vì giữ lab vô thời hạn

Nếu mục tiêu là tiếp tục bài học, có thể giữ source code và input để tạo lại môi trường. Recreate giúp giảm tài nguyên chạy liên tục, nhưng cần bảo đảm dữ liệu cần giữ đã được export.

## 16. Tích hợp kiểm soát tài nguyên và ngân sách vào CI/CD

Pipeline có thể kiểm tra trước khi plan, sau khi plan và theo lịch.

| Giai đoạn | Kiểm tra |
|---|---|
| Pull request | fmt, validate, input validation, lint |
| Plan | Provider/resource allowlist, region, tags, cost estimate |
| Approval | Budget delta, destructive changes, owner |
| Apply | Commit/state identity, approval, concurrency |
| Scheduled review | TTL, idle resource, budget forecast |
| Cleanup | Expiration, ownership, destroy plan, audit |

### 16.1. Plan gate

Trước khi apply, policy job có thể chặn nếu resource vượt allowlist hoặc thiếu tag. Cost job có thể đưa ra estimate và yêu cầu approval khi delta vượt ngưỡng.

Không cấp quyền apply cho job scanner. Plan và policy job chỉ nên có quyền cần thiết để đọc state, lấy lock và truy vấn dữ liệu.

### 16.2. Scheduled cleanup job

Cleanup job nên chạy với identity riêng, giới hạn trong account/project lab. Job cần nhận lab ID hoặc danh sách state được phép, không được chạy destroy trên một root module tổng hợp chứa cả persistent resources.

### 16.3. Manual approval và auto cleanup

Có thể tự động cleanup lab hết TTL nếu:

- Account/project chỉ chứa resource ephemeral.
- State tách riêng theo lab.
- Owner và TTL được xác minh.
- Policy không phát hiện protected resource.
- Destroy plan nằm trong phạm vi cho phép.
- Có audit log và cơ chế dừng khi bất thường.

Nếu account chứa tài nguyên dùng chung hoặc dữ liệu quan trọng, cần approval trước destroy. Mức tự động hóa phải tương ứng với blast radius.

## 17. Ví dụ cấu hình lab có tag và giới hạn

Ví dụ sau minh họa module lab compute với input được giới hạn và tag vòng đời:

~~~hcl
variable "lab_id" {
  type = string

  validation {
    condition     = can(regex("^lab-[a-z0-9-]{4,40}$", var.lab_id))
    error_message = "lab_id phải bắt đầu bằng lab- và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}

variable "owner" {
  type = string

  validation {
    condition     = length(trimspace(var.owner)) > 0
    error_message = "owner không được để trống."
  }
}

variable "instance_count" {
  type    = number
  default = 1

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 3 && var.instance_count == floor(var.instance_count)
    error_message = "instance_count phải là số nguyên từ 1 đến 3."
  }
}

variable "expires_at" {
  type = string

  validation {
    condition     = can(timecmp(var.expires_at, "2030-01-01T00:00:00Z"))
    error_message = "expires_at phải là timestamp hợp lệ."
  }
}

locals {
  lab_tags = {
    ManagedBy   = "terraform"
    Environment = "lab"
    LabId       = var.lab_id
    Owner       = var.owner
    ExpiresAt   = var.expires_at
    CostCenter  = "training"
  }
}

resource "aws_instance" "lab" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = merge(local.lab_tags, {
    Name = "${var.lab_id}-${count.index + 1}"
  })
}
~~~

Đây là ví dụ cấu trúc; root module cần khai báo provider, input AMI và cấu hình phù hợp. Trong môi trường thật, instance type và AMI nên được giới hạn theo allowlist và region. TTL tag vẫn cần scheduler riêng để cleanup.

## 18. Các sai lầm thường gặp

### Chỉ tạo budget alert

Alert không nhất thiết dừng resource. Kết hợp quota, policy, TTL và cleanup.

### Chỉ gắn expires_at

Tag không tự xóa resource. Cần scheduler và cleanup workflow có xác minh.

### Dùng một state chung cho lab và production

Destroy plan có thể bao gồm resource ngoài ý muốn. Tách state và backend theo môi trường/vòng đời.

### Cleanup theo tên resource

Tên có thể trùng hoặc bị thay đổi. Dùng lab ID, resource ID, account và state ownership.

### Dùng destroy không review

Lệnh destroy trong state không đúng có thể xóa cả tài nguyên dùng chung. Tạo saved destroy plan, kiểm tra phạm vi và áp dụng approval phù hợp.

### Không kiểm tra disk, snapshot và public IP

Resource phụ trợ có thể tiếp tục tính phí sau khi compute bị xóa. Kiểm tra inventory sau cleanup.

### Dùng tag làm cơ chế bảo vệ duy nhất

Tag có thể bị sửa hoặc thiếu. Kết hợp state boundary, IAM, account/project riêng và policy.

### Để TTL gia hạn vô hạn

Lab có thể trở thành môi trường persistent ngoài quản lý. Đặt TTL tối đa và yêu cầu owner review.

### Tự động xóa mọi resource không có owner

Resource thiếu metadata có thể là tài nguyên dùng chung. Đưa vào hàng đợi điều tra và xác minh trước khi xóa.

### Coi Terraform state là backup ứng dụng

State không chứa bản sao đầy đủ dữ liệu ứng dụng. Backup dữ liệu theo cơ chế của dịch vụ.

## 19. Checklist kiểm soát lab và ngân sách

Trước khi mở lab:

- [ ] Account/project và region đã xác định.
- [ ] Resource types nằm trong allowlist.
- [ ] Số lượng compute và dung lượng storage có giới hạn.
- [ ] Owner, lab ID, purpose và cost center được gắn tag.
- [ ] TTL và expires_at được cấp theo policy.
- [ ] State riêng cho lab và backend đúng.
- [ ] Shared/persistent resources nằm ngoài state cleanup.
- [ ] Cost estimate đã được xem xét.
- [ ] Budget và alert có owner nhận thông báo.
- [ ] IAM role chỉ có quyền cần thiết.

Trước cleanup:

- [ ] TTL đã hết hạn và không có gia hạn còn hiệu lực.
- [ ] Owner và lab ID được xác minh.
- [ ] Backend, workspace và state key đúng.
- [ ] Không có apply hoặc lock đang hoạt động.
- [ ] Resource protected/shared được loại khỏi phạm vi.
- [ ] Backup/export hoàn tất nếu cần giữ dữ liệu.
- [ ] Destroy plan đã được review theo policy.
- [ ] Apply dùng đúng saved destroy plan.
- [ ] Resource phụ trợ và chi phí còn sót đã được kiểm tra.
- [ ] Audit record và trạng thái lab được cập nhật.

## 20. Ghi nhớ

Kiểm soát tài nguyên thực hành cần kết hợp allowlist, giới hạn số lượng/kích thước, tag ownership, TTL, cleanup workflow và budget monitoring. Variable validation bảo vệ input của module; policy kiểm tra toàn bộ plan; quota và IAM giới hạn những gì account có thể tạo.

Budget alert giúp phát hiện chi phí nhưng không phải hard spending cap. TTL tag không tự xóa resource. Scheduler phải xác minh owner, account, state, expiration và protected resources trước khi tạo destroy plan. Cleanup cần dùng đúng state riêng của lab, review phạm vi, apply saved plan và kiểm tra resource phụ trợ sau khi hoàn tất.

Tách ephemeral lab khỏi persistent/shared infrastructure, bảo vệ dữ liệu cần giữ và ghi audit cho cả tạo lẫn xóa. Khi các giới hạn, lịch dọn dẹp và ngân sách được thiết kế cùng nhau, người học có thể thực hành Terraform mà không để tài nguyên hoặc chi phí ngoài dự kiến kéo dài sau buổi học.
