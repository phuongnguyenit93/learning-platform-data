# Quy tắc về vùng triển khai, nhãn, cấu hình mạng và mã hóa

Infrastructure as Code (IaC) giúp mô tả và triển khai hạ tầng nhất quán, nhưng một cấu hình hợp lệ về cú pháp chưa chắc đáp ứng yêu cầu bảo mật, tuân thủ hoặc vận hành của tổ chức. Một resource có thể được tạo thành công ở vùng không được phép, thiếu nhãn để phân bổ chi phí, mở cổng quản trị ra Internet hoặc lưu dữ liệu mà không bật mã hóa.

Các quy tắc kiểm soát (policy) biến yêu cầu của tổ chức thành điều kiện có thể kiểm tra trước và trong quá trình triển khai. Chúng giúp nhóm phát hiện cấu hình không phù hợp sớm, chặn thay đổi rủi ro và duy trì tiêu chuẩn chung giữa nhiều repository, module và pipeline.

Bài này tập trung vào bốn nhóm quy tắc thường gặp: vùng triển khai, nhãn tài nguyên, cấu hình mạng và mã hóa. Các quy tắc cần được thể hiện ở nhiều lớp phù hợp: input validation trong module, policy-as-code khi review plan, chính sách tổ chức ở nền tảng cloud và giám sát drift sau triển khai.

## 1. Policy và guardrail trong IaC

**Policy** là quy tắc mô tả điều được phép, bắt buộc hoặc bị cấm. **Guardrail** là cơ chế kỹ thuật thực thi hoặc giám sát policy để hạn chế thay đổi vượt khỏi ranh giới đã đặt.

Ví dụ:

- Chỉ cho phép tạo tài nguyên trong các region được tổ chức phê duyệt.
- Mọi tài nguyên có hỗ trợ tag phải có Environment, Owner, Project và ManagedBy.
- Không cho phép cổng SSH hoặc RDP mở cho toàn Internet.
- Database và storage chứa dữ liệu phải bật mã hóa khi lưu.
- Kết nối tới dịch vụ nội bộ phải đi qua mạng riêng hoặc endpoint được phê duyệt.
- Không cho phép tắt backup, logging hoặc deletion protection trên tài nguyên quan trọng nếu chưa có ngoại lệ.

Một policy tốt cần nói rõ:

1. **Phạm vi:** loại tài nguyên, môi trường, tài khoản hoặc thuộc tính nào được áp dụng.
2. **Điều kiện:** trạng thái nào được phép hoặc bị cấm.
3. **Mức thực thi:** cảnh báo, yêu cầu review hay chặn triển khai.
4. **Ngoại lệ:** ai có quyền chấp thuận, lý do gì và trong bao lâu.
5. **Bằng chứng:** log hoặc kết quả nào chứng minh policy đã được kiểm tra.

Không nên chỉ viết một danh sách quy tắc trong tài liệu rồi kỳ vọng mọi người tự tuân thủ. Quy tắc cần gắn với một điểm kiểm tra cụ thể trong vòng đời IaC.

## 2. Các lớp thực thi policy

Không có một lớp duy nhất đủ để kiểm soát mọi rủi ro. Có thể kết hợp nhiều lớp:

| Lớp | Thời điểm | Ví dụ | Vai trò |
|---|---|---|---|
| Input validation | Khi người dùng cung cấp biến | Chỉ chấp nhận region trong allowlist | Phát hiện đầu vào không hợp lệ sớm |
| Module invariant | Khi cấu hình module | Luôn gắn tag bắt buộc | Tạo mặc định an toàn |
| Static analysis | Trước plan hoặc trong CI | Phát hiện cấu hình public hoặc thiếu encryption | Kiểm tra mã nguồn |
| Plan policy | Sau khi tạo plan | Chặn resource change vi phạm policy | Đánh giá hành động thực tế dự kiến |
| Cloud organization policy | Khi API tạo hoặc cập nhật tài nguyên | Hạn chế region hoặc loại resource | Thực thi ở cấp tài khoản/tổ chức |
| Runtime monitoring | Sau triển khai | Phát hiện drift hoặc storage bị tắt mã hóa | Theo dõi trạng thái thực tế |

Ví dụ, input validation có thể ngăn một người dùng module chọn region sai. Nhưng nếu một repository khác không dùng module đó, validation sẽ không có tác dụng. Chính sách ở cấp cloud organization có thể tạo hàng rào rộng hơn. Plan policy giúp review chính xác các thay đổi của pipeline; runtime monitoring phát hiện sai lệch xuất hiện sau đó.

Nên đặt quy tắc ở lớp gần nhất có đủ thông tin để kiểm tra, đồng thời có thêm lớp bảo vệ cho yêu cầu quan trọng.

## 3. Kiểm soát vùng triển khai

Vùng triển khai (region) ảnh hưởng tới nơi dữ liệu được lưu, độ trễ, khả năng phục hồi, chi phí và yêu cầu pháp lý. Tổ chức thường giới hạn region vì dữ liệu cần ở một khu vực nhất định, dịch vụ phải gần người dùng hoặc chỉ một số region được phê duyệt về bảo mật.

### Allowlist trong Terraform module

Có thể xác thực biến region ngay tại đầu vào:

~~~hcl
variable "deployment_region" {
  type        = string
  description = "Region được phép triển khai workload"

  validation {
    condition = contains(
      ["ap-southeast-1", "ap-southeast-2"],
      var.deployment_region
    )
    error_message = "deployment_region phải thuộc danh sách region được phê duyệt."
  }
}

provider "aws" {
  region = var.deployment_region
}
~~~

Trong ví dụ, module chỉ nhận hai region được liệt kê. Khi cần thay đổi allowlist, nhóm có thể cập nhật module theo quy trình review.

Không nên cho phép người gọi truyền tùy ý cả allowlist nếu chính sách phải được tổ chức kiểm soát. Nếu danh sách được truyền từ input do chính người triển khai kiểm soát, họ có thể thêm region ngoài phạm vi được duyệt.

### Thực thi ở cấp tổ chức

Input validation chỉ áp dụng ở nơi dùng module đó. Để kiểm soát rộng hơn, có thể dùng chính sách của cloud provider:

- AWS Organizations Service Control Policies (SCP) có thể giới hạn các API request theo region thông qua điều kiện như aws:RequestedRegion. Cần xem xét các dịch vụ toàn cục và các API phụ trợ để tránh chặn nhầm hoạt động quản trị hợp lệ.
- Azure Policy có thể dùng policy definition và initiative để giới hạn các location được phép cho resource.
- Google Cloud Organization Policy có thể áp dụng constraint về vị trí tài nguyên cho các dịch vụ hỗ trợ.

Chính sách organization thường là lớp guardrail mạnh vì nó áp dụng ngay cả khi người dùng triển khai bằng công cụ khác. Tuy vậy, phải kiểm thử phạm vi và ngoại lệ của từng dịch vụ trước khi áp dụng rộng.

### Những điểm cần kiểm tra

- Region của provider hoặc deployment target có nằm trong allowlist không?
- Resource có hỗ trợ region được chọn không?
- Dịch vụ phụ thuộc có bị triển khai sang region khác không?
- Snapshot, backup, replica và log có tuân theo yêu cầu vị trí dữ liệu không?
- Có dịch vụ toàn cục hoặc control-plane API cần ngoại lệ không?
- Các môi trường dev/test có được phép dùng region khác production không?

Chỉ kiểm tra region của một resource chính là chưa đủ nếu dữ liệu được sao chép sang bucket, backup vault hoặc database replica ở region khác.

## 4. Kiểm soát nhãn tài nguyên

Tag hoặc label giúp nhận diện chủ sở hữu, môi trường, dự án, mục đích, mức độ nhạy cảm và trung tâm chi phí. Nhãn nhất quán hỗ trợ:

- Phân bổ và báo cáo chi phí.
- Tìm tài nguyên theo nhóm hoặc dịch vụ.
- Tự động hóa backup, patching và dọn dẹp.
- Xác định owner khi có cảnh báo hoặc sự cố.
- Áp dụng policy theo môi trường hoặc phân loại dữ liệu.
- Kiểm tra tuân thủ và vòng đời tài nguyên.

Một bộ nhãn thường gặp:

| Tag | Mục đích | Ví dụ |
|---|---|---|
| Environment | Môi trường | dev, staging, prod |
| Owner | Nhóm hoặc vai trò chịu trách nhiệm | platform-team |
| Project | Dự án hoặc sản phẩm | payments |
| ManagedBy | Công cụ quản lý | terraform |
| CostCenter | Mã phân bổ chi phí | CC-204 |
| DataClassification | Phân loại dữ liệu | internal, confidential |
| Service | Dịch vụ nghiệp vụ | checkout |

Giá trị tag cần có quy ước chuẩn. Ví dụ, dùng thống nhất prod thay vì lúc production, lúc PROD và lúc live. Nếu tag được dùng trong policy hoặc billing, khác biệt cách viết có thể làm báo cáo và kiểm soát bị sai.

### Tạo tag chung bằng local value

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "owner" {
  type = string
}

variable "project" {
  type = string
}

variable "extra_tags" {
  type    = map(string)
  default = {}
}

locals {
  required_tags = {
    Environment = var.environment
    Owner       = var.owner
    Project     = var.project
    ManagedBy   = "terraform"
  }

  resource_tags = merge(var.extra_tags, local.required_tags)
}
~~~

Thứ tự của merge có ý nghĩa: map truyền sau ghi đè khóa trùng ở map trước. Trong ví dụ, các tag bắt buộc được đặt sau extra_tags nên người gọi không thể thay đổi Environment, Owner, Project hoặc ManagedBy bằng cách truyền khóa trùng.

Một resource có thể dùng:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
  tags   = local.resource_tags
}
~~~

AWS provider cũng hỗ trợ default_tags trong cấu hình provider cho các resource có hỗ trợ tag. Cần xem tài liệu provider và ngoại lệ của từng resource; không phải mọi tài nguyên đều hỗ trợ cùng một tập tag. Module hoặc policy cần kiểm tra những resource không nhận tag để tránh tạo cảm giác rằng tag chung đã được áp dụng cho tất cả.

### Kiểm tra giá trị tag

Ngoài việc tag có tồn tại, cần kiểm tra:

- Giá trị không rỗng hoặc chỉ chứa khoảng trắng.
- Environment thuộc danh sách chuẩn.
- Owner là nhóm hoặc danh tính có thể liên hệ.
- CostCenter đúng định dạng hoặc nằm trong danh mục hợp lệ.
- DataClassification phản ánh đúng loại dữ liệu.
- Tag bắt buộc không bị ghi đè bởi extra_tags.
- Tài nguyên không hỗ trợ tag được ghi nhận theo cơ chế inventory khác.

Tag không phải cơ chế phân quyền. Gắn Owner=platform-team không tự động ngăn nhóm khác xóa tài nguyên. IAM, policy và ownership map vẫn cần được thiết kế riêng.

## 5. Kiểm soát cấu hình mạng

Cấu hình mạng sai có thể làm dịch vụ bị lộ ra Internet, cho phép truy cập quản trị từ nguồn không đáng tin cậy hoặc tạo đường đi vượt qua vùng mạng đã phân đoạn.

Các quy tắc thường gặp:

- Không mở SSH (22) hoặc RDP (3389) cho 0.0.0.0/0 hoặc ::/0.
- Chỉ cho phép ingress từ CIDR, security group hoặc identity được phê duyệt.
- Không đặt database trong subnet public nếu kiến trúc yêu cầu private.
- Giới hạn egress khi yêu cầu bảo mật cần kiểm soát kết nối đi.
- Dùng private endpoint hoặc private link cho dịch vụ nội bộ khi phù hợp.
- Không bỏ qua firewall, route table, network ACL hoặc security group chỉ để pipeline chạy dễ hơn.
- Bảo đảm load balancer public là quyết định có chủ đích và có lớp bảo vệ phù hợp.

### Ví dụ security group giới hạn nguồn truy cập

~~~hcl
variable "admin_cidr_blocks" {
  type        = list(string)
  description = "CIDR quản trị được phê duyệt"

  validation {
    condition     = length(var.admin_cidr_blocks) > 0
    error_message = "Phải khai báo ít nhất một CIDR quản trị."
  }
}

resource "aws_security_group" "admin" {
  name        = "payments-admin"
  description = "Truy cập quản trị từ mạng được phê duyệt"
  vpc_id      = var.vpc_id

  ingress {
    description = "SSH from approved admin networks"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = var.admin_cidr_blocks
  }
}
~~~

Ví dụ chỉ bảo đảm danh sách CIDR không rỗng. Để ngăn CIDR quá rộng, cần kiểm tra nội dung thực tế bằng validation phù hợp, policy-as-code hoặc policy mạng ở nền tảng. Một CIDR hợp lệ về cú pháp vẫn có thể mở rộng hơn mức tổ chức cho phép.

Không nên đưa dải quản trị thật vào ví dụ công khai hoặc hardcode địa chỉ cá nhân trong mã. CIDR cần đến từ nguồn cấu hình được phê duyệt và có owner chịu trách nhiệm.

### Quy tắc cho database và workload nội bộ

Database thường chỉ nên nhận kết nối từ application security group hoặc dải mạng nội bộ cần thiết. Tránh quy tắc ingress cho toàn bộ VPC nếu chỉ một nhóm workload cần truy cập. Kiểm tra cả IPv4 và IPv6; chỉ chặn 0.0.0.0/0 mà quên ::/0 vẫn có thể để lộ dịch vụ qua IPv6.

Ngoài security group, cần kiểm tra route table, internet gateway, NAT gateway, public IP, load balancer scheme và subnet routing. Một resource có nhãn private nhưng nằm trong đường mạng có thể truy cập công khai vẫn không được bảo vệ.

## 6. Kiểm soát mã hóa

Mã hóa cần được áp dụng phù hợp ở trạng thái lưu trữ (at rest) và khi truyền dữ liệu (in transit).

### Mã hóa khi lưu trữ

Các tài nguyên thường cần được xem xét:

- Database instance, cluster và snapshot.
- Object storage bucket và object.
- Block volume, file system và backup.
- Queue, log và artifact có chứa dữ liệu nhạy cảm.
- State backend của IaC.
- Bản sao lưu và bản sao liên vùng.

Ví dụ cấu hình bucket S3 bật mã hóa mặc định bằng KMS:

~~~hcl
resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
  }
}
~~~

Ví dụ cấu hình database:

~~~hcl
resource "aws_db_instance" "app" {
  identifier        = "payments-prod"
  engine            = "postgres"
  instance_class    = var.instance_class
  allocated_storage = 100

  storage_encrypted = true
  kms_key_id        = var.kms_key_arn
}
~~~

Các thuộc tính cụ thể phụ thuộc resource và provider. Một số dịch vụ yêu cầu bật mã hóa ngay khi tạo; thay đổi sau này có thể cần snapshot/restore hoặc thay thế tài nguyên. Cần xác minh hành vi của đúng loại resource trước khi triển khai.

### Mã hóa khi truyền

Đối với kết nối ứng dụng, database, API và dịch vụ nội bộ, cần dùng TLS phù hợp:

- HTTPS cho endpoint web/API.
- TLS cho kết nối database nếu dịch vụ hỗ trợ.
- Xác minh certificate chain và hostname.
- Không vô hiệu hóa kiểm tra chứng chỉ để khắc phục lỗi tạm thời.
- Dùng mTLS khi cần xác thực hai chiều giữa workload.
- Quản lý vòng đời certificate và private key.
- Không lưu private key hoặc password dạng rõ trong repository.

Mã hóa at rest không bảo vệ dữ liệu trên đường truyền. Ngược lại, TLS không bảo vệ snapshot hoặc object khi lưu trữ. Cần áp dụng cả hai theo phân loại dữ liệu và yêu cầu dịch vụ.

### Quản lý khóa mã hóa

Khi dùng customer-managed key, cần xác định:

- Ai tạo và sở hữu key.
- Principal nào được phép encrypt/decrypt.
- Dịch vụ nào cần quyền sử dụng key.
- Key rotation được thực hiện ra sao.
- Key policy và IAM policy có nhất quán không.
- Backup và dữ liệu cũ phụ thuộc vào key nào.
- Quy trình xử lý khi key bị disable hoặc scheduled for deletion.

Xóa hoặc vô hiệu hóa key có thể làm dữ liệu không thể giải mã. Key lifecycle vì vậy phải được quản lý cùng vòng đời dữ liệu và backup.

## 7. Policy-as-code: kiểm tra kế hoạch thay đổi

Input validation và module defaults rất hữu ích, nhưng không thể bảo đảm mọi repository đều dùng module chuẩn. Policy-as-code cho phép kiểm tra cấu hình hoặc plan ở cấp rộng hơn.

Các công cụ thường gặp:

- **OPA (Open Policy Agent):** engine policy tổng quát, dùng ngôn ngữ Rego để đánh giá dữ liệu JSON.
- **Conftest:** chạy policy OPA/Rego trên cấu hình hoặc dữ liệu đầu vào, thường dùng trong CI.
- **Terraform Sentinel:** policy framework tích hợp với các workflow Terraform Enterprise/Cloud phù hợp.
- **Checkov, tfsec và các static scanner:** kiểm tra nhiều quy tắc bảo mật và cấu hình IaC phổ biến; khả năng và rule set phụ thuộc phiên bản.
- **Cloud provider policy:** SCP, Azure Policy, Organization Policy và các cơ chế tương đương.

Policy có thể đánh giá mã nguồn trước plan hoặc JSON plan sau khi Terraform đã tính toán thay đổi. Kiểm tra plan thường có thêm thông tin về resource action và thuộc tính dự kiến, nên phù hợp để chặn hành động sắp triển khai.

### Xuất Terraform plan sang JSON

~~~bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json
~~~

File JSON có thể chứa dữ liệu nhạy cảm hoặc thông tin nội bộ. Không lưu artifact công khai; giới hạn quyền truy cập và thời gian lưu giữ. Dùng đúng plan đã review để apply, tránh tạo một plan khác sau khi policy pass mà không chạy lại kiểm tra.

### Ví dụ policy OPA cho security group

Policy minh họa dưới đây từ chối plan tạo hoặc cập nhật security group có rule TCP mở SSH cho toàn Internet:

~~~rego
package terraform.guardrails

import rego.v1

deny contains msg if {
    change := input.resource_changes[_]
    change.mode == "managed"
    change.type == "aws_security_group"

    rule := change.change.after.ingress[_]
    rule.protocol == "tcp"
    rule.from_port <= 22
    rule.to_port >= 22
    cidr := rule.cidr_blocks[_]
    cidr == "0.0.0.0/0"

    msg := sprintf(
        "Security group %s mở SSH cho toàn Internet",
        [change.address],
    )
}
~~~

Đây là ví dụ tối giản cho schema plan JSON của AWS provider. Policy production cần xử lý thuộc tính null, unknown, IPv6, protocol -1, nested rule resource và các kiểu security group rule riêng. Cần viết test cho cả trường hợp được phép và bị từ chối.

### Ví dụ policy bắt buộc tag

~~~rego
package terraform.guardrails

import rego.v1

deny contains msg if {
    change := input.resource_changes[_]
    change.mode == "managed"
    change.type == "aws_instance"

    after := change.change.after
    not after.tags.Environment

    msg := sprintf(
        "Instance %s thiếu tag Environment",
        [change.address],
    )
}
~~~

Ví dụ chỉ kiểm tra một resource type và một tag. Policy thực tế cần bao phủ tất cả resource có hỗ trợ tag, kiểm tra giá trị hợp lệ và xử lý trường hợp tags chưa biết tại plan. Không nên coi một policy mẫu ngắn là bộ kiểm soát hoàn chỉnh.

## 8. Xử lý unknown values trong policy

Plan có thể chứa thuộc tính chưa xác định cho đến apply. Ví dụ, provider chỉ trả endpoint hoặc một thuộc tính được tính toán sau khi resource tạo xong. Policy cần phân biệt:

- Thuộc tính đã biết và vi phạm.
- Thuộc tính đã biết và hợp lệ.
- Thuộc tính unknown nên chưa thể kết luận.
- Thuộc tính null hoặc không được hỗ trợ bởi resource.

Với thuộc tính bảo mật quan trọng như encryption hoặc public exposure, không nên tự động coi unknown là đạt. Có thể yêu cầu cấu hình rõ ràng trong mã, kiểm tra bằng module invariant, hoặc từ chối plan khi không thể chứng minh điều kiện bắt buộc.

Đối với tag hoặc computed attribute, policy có thể cần đánh giá giá trị từ cấu hình thay vì chỉ đọc change.after. Cấu trúc Terraform plan JSON có phần after_unknown và configuration; policy nên dựa trên schema chính thức và được kiểm thử với plan thực tế của phiên bản Terraform/provider đang dùng.

## 9. Kết hợp policy-as-code với guardrail của cloud

Policy trong CI có thể chặn pull request trước khi apply, nhưng người dùng vẫn có thể tạo tài nguyên bằng console, CLI khác hoặc pipeline không tuân thủ. Guardrail ở cấp cloud giúp kiểm soát API ở phạm vi tài khoản hoặc tổ chức.

Ví dụ:

| Yêu cầu | Kiểm tra trong IaC/CI | Guardrail nền tảng |
|---|---|---|
| Chỉ dùng region được duyệt | Validate biến region và plan policy | SCP, Azure Policy hoặc Organization Policy |
| Bắt buộc tag | Module locals/default tags và plan policy | Tag policy hoặc policy audit/enforce nếu dịch vụ hỗ trợ |
| Không mở cổng quản trị công khai | Static scan và plan policy | Firewall, security service hoặc policy cloud phù hợp |
| Bật mã hóa storage/database | Module defaults và plan policy | Cloud policy hoặc config rule kiểm tra |
| Không xóa backup | Review plan và policy destroy | IAM deny, retention lock hoặc backup vault policy |

Không phải mọi cloud policy đều có thể ngăn mọi loại thay đổi hoặc hỗ trợ mọi resource. Một số policy chỉ audit, một số deny, một số yêu cầu remediation. Cần kiểm tra mode, phạm vi và dịch vụ được hỗ trợ.

Guardrail nền tảng cũng có thể làm Terraform apply thất bại nếu mã không đáp ứng policy. Điều đó là có chủ đích, nhưng cần thông báo lỗi rõ để nhóm biết quy tắc nào bị vi phạm và cách sửa.

## 10. Quy trình CI/CD áp dụng policy

Một pipeline có thể tổ chức theo trình tự:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format và validate"]
    B --> C["Static IaC scan"]
    C --> D["Terraform plan"]
    D --> E["Xuất plan JSON"]
    E --> F["Policy-as-code checks"]
    F --> G{"Policy pass?"}
    G -->|Không| H["Chặn và trả thông báo vi phạm"]
    G -->|Có| I["Review plan và phê duyệt"]
    I --> J["Apply đúng saved plan"]
    J --> K["Runtime compliance và drift monitoring"]
~~~

Các bước chính:

1. Format và validate cấu hình.
2. Chạy static analysis để phát hiện lỗi phổ biến.
3. Tạo plan với đúng workspace, account, region và biến đầu vào.
4. Xuất plan JSON trong môi trường bảo vệ.
5. Chạy policy-as-code.
6. Chặn thay đổi vi phạm hoặc yêu cầu ngoại lệ có phê duyệt.
7. Review plan và phê duyệt theo rủi ro.
8. Apply đúng saved plan đã được kiểm tra.
9. Theo dõi compliance và drift sau triển khai.

Nếu policy bundle thay đổi giữa lúc plan và apply, cần ghi lại phiên bản policy đã đánh giá. Với thay đổi nhạy cảm, có thể yêu cầu policy check lại trước apply hoặc bảo đảm artifact plan và policy version được gắn với cùng một lần review.

## 11. Mức độ thực thi và ngoại lệ

Không phải mọi policy đều cần chặn ngay từ đầu. Có thể phân loại:

- **Informational:** cung cấp thông tin để nhóm biết tiêu chuẩn.
- **Advisory/warn:** cảnh báo nhưng chưa chặn.
- **Mandatory/deny:** vi phạm thì không được merge hoặc apply.
- **Exception with approval:** cho phép trường hợp đặc biệt trong phạm vi và thời hạn xác định.

Khi đưa policy mới vào tổ chức, có thể bắt đầu bằng audit hoặc warn để đo tỷ lệ vi phạm và phát hiện rule gây false positive. Sau khi sửa module và quy trình, chuyển dần quy tắc bắt buộc sang deny.

Ngoại lệ cần có:

- Tài nguyên hoặc phạm vi cụ thể.
- Lý do nghiệp vụ/kỹ thuật.
- Owner chịu trách nhiệm.
- Người phê duyệt.
- Ngày hết hạn.
- Biện pháp bù trừ và cách giám sát.

Tránh ngoại lệ kiểu bỏ qua toàn bộ repository hoặc toàn bộ môi trường production. Ngoại lệ không có thời hạn dễ trở thành lỗ hổng vĩnh viễn.

## 12. Kiểm thử policy trước khi áp dụng rộng

Policy cũng là mã và có thể có lỗi. Một policy sai có thể chặn triển khai hợp lệ hoặc bỏ lọt cấu hình nguy hiểm.

Nên có:

- Unit tests cho từng quy tắc.
- Test dương: cấu hình hợp lệ phải pass.
- Test âm: cấu hình vi phạm phải fail.
- Test cho unknown, null và thuộc tính không tồn tại.
- Test cho nhiều resource type và nhiều phiên bản provider.
- Fixture plan JSON đại diện cho resource create, update, delete và replace.
- Review thay đổi policy như review mã ứng dụng.
- Versioning và changelog cho policy bundle.

Ví dụ ma trận test:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Region nằm trong allowlist | Pass |
| Region ngoài allowlist | Deny |
| Instance có đủ tag hợp lệ | Pass |
| Thiếu Owner hoặc Environment | Deny |
| SSH chỉ cho CIDR quản trị | Pass |
| SSH mở 0.0.0.0/0 hoặc ::/0 | Deny |
| Bucket bật encryption theo chuẩn | Pass |
| Bucket không có encryption configuration | Deny hoặc yêu cầu bổ sung thông tin |
| Thuộc tính encryption unknown | Không được mặc định pass; yêu cầu kiểm tra thêm |

Khi thay đổi rule, chạy test trên plan JSON được tạo bởi phiên bản Terraform và provider tương ứng. Đừng chỉ kiểm tra một file cấu hình nhỏ rồi kết luận policy hoạt động cho toàn bộ module.

## 13. Theo dõi compliance và drift sau triển khai

Policy check ở CI xác minh thay đổi dự kiến. Sau khi tài nguyên được tạo, trạng thái thực tế vẫn có thể thay đổi do thao tác thủ công, dịch vụ khác hoặc một công cụ khác.

Cần kết hợp:

- Cloud configuration inventory và compliance service.
- Cloud audit logs để biết ai thay đổi.
- Terraform plan định kỳ hoặc refresh-only review.
- Policy scan trên trạng thái thực tế khi công cụ hỗ trợ.
- Cảnh báo khi resource mất tag, bật public access hoặc tắt encryption.
- Quy trình xử lý drift và đưa thay đổi hợp lệ trở lại source of truth.

Nếu phát hiện tài nguyên vi phạm policy, không nên tự động remediation trong mọi trường hợp. Một rule firewall có thể đã được nới trong sự cố; một tag có thể bị xóa bởi quy trình migration; một bucket có thể có yêu cầu retention đặc biệt. Xác định owner, tác động và nguồn thay đổi trước khi khôi phục.

## 14. Những lỗi thường gặp

**Chỉ dựa vào module chuẩn.** Repository khác hoặc người dùng console có thể bỏ qua module. Dùng thêm plan policy và guardrail ở cấp cloud.

**Cho phép người triển khai tự định nghĩa allowlist.** Nếu người gọi có thể thêm region tùy ý, validation không còn thực thi chính sách tổ chức. Danh sách được phép phải do nguồn có thẩm quyền kiểm soát.

**Dùng tag như cơ chế bảo mật.** Tag hỗ trợ phân loại và audit nhưng không thay thế IAM, network policy hoặc encryption.

**Chỉ kiểm tra IPv4.** Bỏ qua IPv6 có thể để lại đường truy cập công khai. Kiểm tra cả 0.0.0.0/0 và ::/0 cùng các quy tắc tương đương.

**Chỉ bật mã hóa cho resource chính.** Snapshot, backup, replica, volume và log cũng có thể chứa dữ liệu. Xác định toàn bộ đường đi và bản sao của dữ liệu.

**Đánh dấu policy pass khi thuộc tính unknown.** Unknown không phải bằng chứng tuân thủ. Với yêu cầu bắt buộc, cần kiểm tra thêm hoặc chặn cho tới khi có đủ thông tin.

**Policy quá rộng và gây false positive.** Rule không xét resource type, môi trường hoặc ngoại lệ hợp lệ có thể chặn cả thay đổi an toàn. Kiểm thử với dữ liệu thực tế và thông báo rõ lý do deny.

**Dùng ngoại lệ không có owner hoặc ngày hết hạn.** Ngoại lệ tồn tại lâu làm mất tác dụng guardrail. Mỗi ngoại lệ cần được review định kỳ.

**Không ghi lại phiên bản policy.** Khi điều tra một lần triển khai cũ, nhóm không biết rule nào đã được áp dụng. Gắn version hoặc commit policy với kết quả pipeline.

**Chỉ kiểm tra trong CI.** Thay đổi thủ công sau deploy có thể tạo drift. Kết hợp runtime compliance, audit log và quy trình remediation.

## 15. Ghi nhớ

Policy enforcement biến tiêu chuẩn về region, tag, network và encryption thành điều kiện có thể kiểm tra và thực thi. Hãy dùng input validation để bắt lỗi sớm, module defaults để tạo cấu hình an toàn, policy-as-code để kiểm tra plan, cloud organization policy để tạo guardrail rộng và runtime monitoring để phát hiện drift.

Quy tắc cần có phạm vi, mức thực thi, thông báo dễ hiểu, test và quy trình ngoại lệ có thời hạn. Kiểm tra toàn bộ đường đi của dữ liệu, cả IPv4/IPv6, các bản sao backup và các resource không hỗ trợ tag. Không mặc định unknown là pass và không xem policy check ở CI là lớp bảo vệ duy nhất. Khi các lớp được phối hợp, nhóm có thể triển khai nhanh hơn trong một phạm vi an toàn và giải thích được vì sao một thay đổi được cho phép hoặc bị chặn.
