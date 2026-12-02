# Phân biệt kiểm tra cấu hình với chính sách bắt buộc của tổ chức

Terraform cung cấp nhiều cơ chế để kiểm tra cấu hình và kết quả triển khai, nhưng không phải cơ chế nào cũng có quyền ngăn một thay đổi đi vào production. `terraform validate`, variable validation, precondition, postcondition, `check` block và `terraform test` chủ yếu xác minh tính đúng đắn của một cấu hình hoặc module. Chính sách bắt buộc của tổ chức được quản lý ở một lớp governance riêng, có thể áp dụng nhất quán cho nhiều workspace và nhóm triển khai.

Sự khác biệt này quan trọng trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**. Một module có thể tự kiểm tra rằng biến đầu vào hợp lệ, nhưng tổ chức vẫn cần một chính sách chung để cấm mở cổng quản trị ra Internet, yêu cầu encryption, giới hạn region hoặc ngăn xóa tài nguyên được bảo vệ. Bài học này giải thích phạm vi, thời điểm đánh giá và mức enforcement của từng cơ chế, đồng thời trình bày cách đưa policy-as-code vào HCP Terraform, Terraform Enterprise và CI/CD.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt kiểm tra cú pháp, kiểm tra cấu hình, kiểm thử module và policy governance.
- Giải thích vai trò và giới hạn của `terraform validate`, variable validation, precondition, postcondition và `check` block.
- Phân biệt cảnh báo từ `check` với lỗi chặn từ các custom conditions.
- Mô tả policy-as-code và vai trò của Sentinel hoặc Open Policy Agent (OPA).
- Hiểu policy được đánh giá ở đâu trong vòng đời plan/apply.
- Phân biệt enforcement level advisory, soft-mandatory và hard-mandatory.
- Thiết kế policy về bảo mật, kiến trúc, tagging và chi phí.
- Quản lý exception có thời hạn, người phê duyệt và audit trail.
- Kết hợp kiểm tra trong module với policy tập trung của tổ chức.
- Tổ chức pipeline để không thể bỏ qua policy gate production một cách tùy tiện.

## 1. Bốn lớp kiểm soát khác nhau

Một quy trình Terraform có thể có nhiều lớp kiểm soát. Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp | Câu hỏi | Cơ chế ví dụ | Phạm vi |
| --- | --- | --- | --- |
| Cấu trúc và ngữ nghĩa | HCL có hợp lệ và tham chiếu đúng không? | `terraform fmt`, `terraform init`, `terraform validate` | Cấu hình đang được chạy |
| Điều kiện trong cấu hình | Input hoặc kết quả resource có đạt invariant không? | Variable validation, precondition, postcondition, `check` | Module/resource/data source cụ thể |
| Kiểm thử | Module có hành xử đúng với các trường hợp đã chọn không? | `terraform test`, mock provider, integration test | Test suite của dự án |
| Chính sách tổ chức | Thay đổi này có tuân thủ quy tắc chung bắt buộc không? | Sentinel, OPA policy, policy set, CI policy gate | Nhiều workspace/project hoặc toàn tổ chức |

Các lớp này bổ sung cho nhau. `terraform validate` không thể chứng minh một cấu hình tuân thủ quy định bảo mật của doanh nghiệp. Một policy set cũng không thay thế test suite kiểm tra logic nội bộ của module.

## 2. Kiểm tra cấu hình bằng terraform validate

`terraform validate` kiểm tra tính hợp lệ của cấu hình Terraform trong working directory đã được khởi tạo. Nó phát hiện các vấn đề như:

- Cú pháp HCL không hợp lệ.
- Thuộc tính hoặc block không được schema provider hỗ trợ.
- Sai kiểu dữ liệu hoặc biểu thức không hợp lệ.
- Tham chiếu tới tên resource, variable hoặc output không tồn tại.
- Một số lỗi cấu trúc và cấu hình module.

Ví dụ:

```bash
terraform init -backend=false
terraform validate
```

`-backend=false` có thể hữu ích khi chỉ cần khởi tạo provider/module để kiểm tra cấu hình mà không kết nối backend thật. Cách dùng cụ thể phụ thuộc cấu trúc dự án và provider.

`terraform validate` không:

- Đọc và xác minh mọi giá trị thực tế của hạ tầng từ cloud API.
- Đảm bảo credentials có quyền tạo resource.
- Đánh giá đầy đủ tác động của một plan cụ thể lên state hiện tại.
- Thay thế chính sách tổ chức như bắt buộc encryption hoặc cấm public ingress.
- Ngăn một pipeline khác bỏ qua bước validate nếu quy trình không có enforcement bên ngoài.

Vì vậy, validate là một bước kiểm tra cấu hình cần thiết, nhưng không phải policy gate.

## 3. Variable validation: kiểm tra miền giá trị đầu vào

Variable validation xác định giá trị của input variable có nằm trong miền được module chấp nhận hay không.

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment phải là development, staging hoặc production."
  }
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Khi input không đạt điều kiện, Terraform báo lỗi và dừng thao tác tương ứng. Cơ chế này phù hợp để bảo vệ contract của module, ví dụ:

- Chỉ chấp nhận environment được hỗ trợ.
- Giới hạn số lượng instance.
- Kiểm tra định dạng CIDR.
- Yêu cầu một chuỗi hoặc danh sách không rỗng.

Tuy nhiên, variable validation nằm trong cấu hình của module. Người viết module có thể sửa hoặc xóa nó. Nếu tổ chức yêu cầu mọi workload phải dùng region đã phê duyệt, cần policy ở lớp governance để áp dụng độc lập với từng module.

## 4. Precondition và postcondition: kiểm tra giả định và kết quả

Precondition xác minh một giả định trước khi Terraform thực hiện thao tác liên quan. Postcondition xác minh thuộc tính sau khi provider đọc hoặc tạo resource/data source.

Ví dụ precondition:

```hcl
resource "terraform_data" "deployment_guard" {
  input = var.region

  lifecycle {
    precondition {
      condition     = contains(["ap-southeast-1", "ap-northeast-1"], var.region)
      error_message = "Module này chỉ triển khai trong các region đã cấu hình."
    }
  }
}
```

Ví dụ postcondition:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.expected_ami_owner]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.owner_id == var.expected_ami_owner
      error_message = "AMI được đọc phải thuộc owner đã được phê duyệt."
    }
  }
}
```

Các custom conditions này tạo lỗi khi điều kiện không đạt và có thể ngăn dependency phía sau tiếp tục. Chúng hữu ích để bảo vệ contract và invariant của module.

Giới hạn vẫn là phạm vi cấu hình: một resource khác hoặc module khác có thể không khai báo cùng điều kiện. Policy tổ chức có thể kiểm tra toàn bộ plan để áp dụng cùng một yêu cầu lên mọi resource thuộc phạm vi quản lý.

## 5. check block: kiểm tra mang tính cảnh báo

`check` block được dùng để xác minh các giả định rộng hơn. Một check có thể chứa các `assert` block:

```hcl
data "aws_region" "current" {}

check "deployment_region" {
  assert {
    condition     = data.aws_region.current.name == var.expected_region
    error_message = "Provider đang dùng region khác region mong đợi."
  }
}
```

Khi assertion trong `check` block thất bại, Terraform phát warning và vẫn có thể tiếp tục các thao tác khác. Vì vậy, `check` phù hợp với cảnh báo hoặc giám sát giả định, không phải cơ chế chặn bắt buộc.

Nếu quy định nói “không được phép triển khai resource này khi encryption tắt”, không nên chỉ dựa vào một check warning. Dùng custom condition có tính blocking trong cấu hình nếu đó là contract của module, đồng thời dùng policy gate của tổ chức nếu quy tắc phải áp dụng xuyên suốt nhiều module.

## 6. terraform test: xác minh hành vi của module

Terraform test framework cho phép kiểm tra cấu hình bằng các test file `.tftest.hcl` hoặc `.tftest.json`. Test có thể xác nhận:

- Input hợp lệ tạo plan như mong đợi.
- Input không hợp lệ bị validation từ chối.
- Precondition hoặc postcondition thất bại đúng trường hợp.
- Module trả output đúng.
- Các trường hợp biên và nhánh logic hoạt động như thiết kế.

Ví dụ negative test:

```hcl
run "reject_unknown_environment" {
  command = plan

  variables {
    environment = "prodution"
    instance_count = 2
  }

  expect_failures = [var.environment]
}
```

Test suite chứng minh module có hành vi đúng với những tình huống đã viết test. Nó không tự tạo enforcement trên mọi workspace của organization. Một pipeline có thể bỏ qua `terraform test` nếu không có branch protection hoặc CI gate bắt buộc.

## 7. Chính sách tổ chức là gì?

Chính sách tổ chức là quy tắc được quản lý ở cấp platform/governance, áp dụng cho nhiều nhóm hoặc workspace. Chính sách thường phản ánh tiêu chuẩn bảo mật, kiến trúc, vận hành, pháp lý hoặc tài chính mà mọi workload phải tuân thủ.

Ví dụ:

- Chỉ được triển khai vào các cloud region đã phê duyệt.
- Không được tạo storage hoặc database nếu encryption chưa bật.
- Không được mở SSH/RDP trực tiếp ra Internet.
- Mọi resource thuộc phạm vi phải có tag `Owner`, `Environment` và `CostCenter`.
- Production phải dùng instance type thuộc danh sách cho phép.
- Không được xóa database hoặc network được bảo vệ nếu chưa có quy trình phê duyệt riêng.
- Dự toán chi phí vượt ngưỡng phải có approval bổ sung.

Khác với điều kiện cục bộ trong module, policy tổ chức được duy trì bởi nhóm governance/platform/security và áp dụng độc lập với việc module có tự khai báo quy tắc đó hay không.

## 8. Policy-as-code

Policy-as-code biểu diễn quy tắc quản trị bằng mã có thể kiểm tra tự động. Thay vì review thủ công từng dòng HCL, policy engine đánh giá cấu hình, plan hoặc metadata run để quyết định thay đổi có được phép tiếp tục không.

Một policy-as-code workflow thường có:

1. **Policy source:** định nghĩa quy tắc bằng Sentinel, Rego/OPA hoặc ngôn ngữ được nền tảng hỗ trợ.
2. **Policy set:** nhóm policy được quản lý và version control.
3. **Scope:** xác định organization, project hoặc workspace nào phải tuân thủ.
4. **Input:** dữ liệu plan, configuration, state hoặc run context.
5. **Evaluation:** policy engine chạy quy tắc sau khi có plan phù hợp.
6. **Enforcement:** kết quả advisory, soft-mandatory hoặc hard-mandatory tùy nền tảng.
7. **Audit:** lưu kết quả, policy version, run và thông tin override/exception.

Policy-as-code giúp tiêu chuẩn được áp dụng nhất quán và có thể review như mã nguồn. Nó không tự bảo đảm chính sách đúng; policy vẫn cần test, owner và quy trình thay đổi.

## 9. Sentinel và Open Policy Agent

HCP Terraform và Terraform Enterprise hỗ trợ các mô hình policy-as-code tùy sản phẩm, phiên bản và license. Sentinel là framework policy của HashiCorp. Một số cấu hình/nền tảng cũng có thể tích hợp Open Policy Agent (OPA) policy framework hoặc cho phép tổ chức chạy OPA trong CI riêng.

| Tiêu chí | Sentinel | OPA |
| --- | --- | --- |
| Ngôn ngữ | Sentinel | Rego |
| Cách dùng phổ biến | Policy sets trong hệ sinh thái Terraform của HashiCorp | Policy engine đa mục đích, dùng trong CI/CD và nhiều nền tảng |
| Dữ liệu đầu vào | Các import Terraform như plan/config/state và run context tùy policy runtime | JSON input; với Terraform thường là plan JSON hoặc input được chuẩn hóa |
| Phạm vi | Gắn chặt với policy workflow của HCP Terraform/Terraform Enterprise | Có thể chạy độc lập hoặc qua tích hợp nền tảng |
| Điểm cần kiểm tra | Phiên bản runtime, imports và enforcement level | Schema JSON, phiên bản OPA, cách CI chuyển kết quả thành gate |

Không giả định mọi organization đều bật cùng policy framework. Trước khi thiết kế, kiểm tra tính năng và license hiện có, policy runtime đang được cấu hình và tài liệu của phiên bản triển khai.

## 10. Policy evaluation trong vòng đời plan/apply

Trong workflow có policy set, policy thường được đánh giá sau khi Terraform tạo plan và trước khi apply được phép tiếp tục.

```mermaid
flowchart TD
    A[Commit HCL and variables] --> B[Terraform init and plan]
    B --> C[Plan artifact and metadata]
    C --> D[Policy evaluation]
    D --> E{Policy result}
    E -->|Pass| F[Review and approval]
    E -->|Advisory failure| G[Warning and review]
    E -->|Soft-mandatory failure| H[Authorized override or remediation]
    E -->|Hard-mandatory failure| I[Block apply]
    G --> F
    H --> F
    F --> J[Apply approved plan]
```

Policy engine cần biết thay đổi dự kiến để đánh giá resource sẽ được tạo, sửa, thay thế hoặc xóa. Vì vậy, policy gate thường diễn ra sau plan, khi đã có dữ liệu đủ để phân tích.

Policy pass không thay thế review tác động vận hành. Một plan vẫn có thể gây downtime hoặc ảnh hưởng dependency dù không vi phạm policy nào.

## 11. Enforcement levels

Trong policy workflow của HCP Terraform/Terraform Enterprise, các enforcement level phổ biến gồm:

| Enforcement | Khi policy thất bại | Mục đích |
| --- | --- | --- |
| Advisory | Ghi nhận cảnh báo; run có thể tiếp tục | Gợi ý và đánh giá ban đầu |
| Soft-mandatory | Chặn theo mặc định nhưng người có quyền phù hợp có thể override | Quy tắc bắt buộc có quy trình exception |
| Hard-mandatory | Chặn; không cho override thông thường trong workflow | Quy tắc không được phép vi phạm |

Tên và khả năng override phụ thuộc policy framework và phiên bản. Trong HCP Terraform/Terraform Enterprise, hãy kiểm tra tài liệu runtime và quyền policy override trước khi dựa vào enforcement behavior cụ thể.

Một policy được gắn nhãn “mandatory” nhưng không được áp dụng vào workspace production thì không bảo vệ workspace đó. Cần xác minh cả enforcement level lẫn scope của policy set.

## 12. Ví dụ: kiểm tra cấu hình so với policy bắt buộc

Giả sử nhóm ứng dụng muốn dùng `t3.small` hoặc `t3.medium`.

Trong module, developer có thể khai báo variable validation:

```hcl
variable "instance_type" {
  type = string

  validation {
    condition = contains(
      ["t3.small", "t3.medium"],
      var.instance_type
    )
    error_message = "Module chỉ hỗ trợ t3.small hoặc t3.medium."
  }
}
```

Điều này bảo vệ người dùng module. Nhưng một module khác có thể khai báo `instance_type` riêng và không có validation tương tự.

Tổ chức có thể đặt policy trên plan để kiểm tra mọi `aws_instance` trong workspace thuộc phạm vi:

```text
Policy intent (pseudocode):

for each planned aws_instance:
    if instance is being created or updated:
        require instance_type in approved_instance_types
        otherwise deny the run
```

Policy này kiểm tra resource trong plan bất kể module đã tự khai báo validation hay chưa. Khi instance type không được phép, policy gate chặn apply theo enforcement level đã chọn.

Hai lớp có vai trò khác nhau: validation giúp developer nhận lỗi sớm và gần nơi khai báo; policy bảo đảm tiêu chuẩn chung được áp dụng trên toàn phạm vi organization.

## 13. Ví dụ policy bảo mật

Một policy tổ chức có thể yêu cầu:

- Storage/database phải bật encryption.
- Security group không được cho phép `0.0.0.0/0` vào cổng quản trị.
- Resource production phải nằm trong region được phê duyệt.
- Instance không được gán public IP nếu workload không có exception.
- Mọi resource cần tag owner và cost center.

Ví dụ policy intent cho security group:

```text
Policy intent (pseudocode):

for each planned security group ingress rule:
    if protocol is all or port is administrative:
        deny source range 0.0.0.0/0
        deny source range ::/0
```

Policy cần xử lý cả IPv4 và IPv6, cả rule inline lẫn resource rule riêng nếu provider biểu diễn chúng ở nhiều loại resource. Policy phải hiểu các hành động create/update/delete và các trường hợp giá trị chưa biết.

Không viết policy chỉ dựa trên tên resource hoặc một field đơn lẻ nếu cùng một quyền truy cập có thể được cấu hình qua nhiều resource type. Hãy xác định đầy đủ schema và mô hình mạng mà policy cần bảo vệ.

## 14. Ví dụ policy bắt buộc tag

Tag giúp gắn ownership, environment và chi phí vào tài nguyên. Tổ chức có thể yêu cầu mọi resource được quản lý phải có các tag chuẩn.

Ví dụ module tự khai báo:

```hcl
variable "owner" {
  type = string
}

variable "cost_center" {
  type = string
}

locals {
  common_tags = {
    Owner      = var.owner
    CostCenter = var.cost_center
  }
}
```

Policy tập trung có thể kiểm tra `tags` trong các planned resource và từ chối khi thiếu `Owner` hoặc `CostCenter`. Điều này bảo vệ cả resource được tạo từ module cũ, module bên thứ ba hoặc cấu hình viết trực tiếp.

Một số resource không hỗ trợ tag hoặc dùng schema tag khác. Policy cần có allowlist/resource-specific logic được review, tránh tạo false positive cho resource không có khả năng gắn tag.

## 15. Ví dụ policy chi phí

Kiểm soát chi phí thường kết hợp nhiều cơ chế:

- Variable validation giới hạn input như `instance_count`.
- Policy kiểm tra instance type, database size, region và resource class.
- Cost estimation tính ước lượng thay đổi khi plan được tạo.
- Approval bổ sung cho thay đổi vượt ngưỡng ngân sách.
- Budget/alert ở cloud billing phát hiện chi phí thực tế sau triển khai.

Ví dụ policy intent:

```text
Policy intent (pseudocode):

if estimated monthly cost for this run exceeds team threshold:
    require additional approval
else:
    continue normal review
```

Không phải mọi policy engine đều tự có dữ liệu cost estimate. Cần xác minh nền tảng có cung cấp cost estimation input cho policy runtime hay không. Nếu không, có thể thực hiện cost gate riêng trong pipeline bằng dữ liệu estimate từ công cụ được tổ chức phê duyệt.

Cost estimation chỉ là ước lượng cho các resource và pricing model mà công cụ hỗ trợ. Nó có thể không bao gồm mọi chi phí như data transfer, support, license, usage biến thiên hoặc tài nguyên được tạo ngoài Terraform. Vì vậy, policy cost gate không thay thế budget và billing monitoring.

## 16. Advisory policy không phải mandatory policy

Advisory policy rất hữu ích khi tổ chức đang thử nghiệm một tiêu chuẩn mới. Nó cung cấp feedback mà không chặn mọi run. Tuy nhiên, nếu quy định phải được tuân thủ trước khi apply, advisory là chưa đủ.

Ví dụ rollout:

1. Giai đoạn 1: advisory để đo số workspace vi phạm.
2. Giai đoạn 2: sửa module và hướng dẫn team khắc phục.
3. Giai đoạn 3: soft-mandatory để yêu cầu exception có phê duyệt.
4. Giai đoạn 4: hard-mandatory cho invariant không được vi phạm.

Không chuyển ngay mọi policy thành hard-mandatory nếu chưa kiểm tra độ bao phủ, false positive, resource ngoại lệ và khả năng remediation. Một policy sai có thể chặn toàn bộ release production.

## 17. Exception và policy override

Một số workload có nhu cầu hợp lệ khác tiêu chuẩn chung. Ví dụ hệ thống legacy cần một port quản trị tạm thời hoặc workload chuyên dụng cần instance type ngoài danh sách chuẩn.

Exception cần có:

- Owner chịu trách nhiệm.
- Lý do nghiệp vụ và phạm vi resource cụ thể.
- Policy/rule được miễn trừ.
- Người phê duyệt có thẩm quyền.
- Biện pháp bù trừ và đánh giá rủi ro.
- Thời điểm hết hạn và ngày review lại.
- Audit record liên kết với change request/run.

Không dùng exception vô thời hạn hoặc wildcard rộng như “bỏ qua toàn bộ policy cho workspace này”. Nếu nền tảng hỗ trợ override theo run, cần kiểm soát quyền override và lưu lại lý do. Với hard-mandatory, không giả định có thể override trong cùng workflow.

## 18. Ai sở hữu policy?

Policy cần owner rõ ràng vì nó có thể ảnh hưởng tới nhiều nhóm và nhiều lần triển khai.

| Vai trò | Trách nhiệm |
| --- | --- |
| Security team | Định nghĩa yêu cầu bảo mật và mức độ bắt buộc |
| Platform team | Duy trì policy runtime, policy sets và scope workspace |
| Cloud architecture | Định nghĩa region, service và architecture constraints |
| FinOps | Đề xuất budget threshold, tagging và cost guardrails |
| Application team | Sửa cấu hình/module để tuân thủ và đề xuất exception |
| Audit/compliance | Kiểm tra bằng chứng policy evaluation và exception |

Thay đổi policy nên được review như thay đổi mã nguồn quan trọng: có version control, test, reviewer, rollout và rollback plan.

## 19. Scope policy set

Policy set có thể được gán vào nhiều workspace hoặc phạm vi quản lý tùy khả năng của nền tảng. Thiết kế scope cần phản ánh tiêu chuẩn thực sự áp dụng.

Ví dụ:

| Policy set | Scope | Enforcement gợi ý |
| --- | --- | --- |
| `baseline-security` | Tất cả workspace | Hard-mandatory cho encryption và cấm public admin ingress |
| `production-region` | Workspace production | Hard-mandatory cho region allowlist |
| `cost-guardrails` | Project ứng dụng | Advisory khi thử nghiệm, sau đó soft-mandatory |
| `tagging-standard` | Workspace có resource hỗ trợ tags | Soft-mandatory rồi hard-mandatory sau rollout |
| `legacy-exceptions` | Scope hẹp theo workspace cụ thể | Có exception riêng, thời hạn và owner |

Nếu một workspace không thuộc scope của policy set, policy đó không bảo vệ workspace ấy. Cần kiểm tra scope thực tế sau khi gán, đặc biệt khi workspace mới được tạo hoặc chuyển project.

## 20. Sentinel policy và dữ liệu Terraform

Sentinel policy trong hệ sinh thái Terraform có thể sử dụng các imports để đọc dữ liệu cấu hình, plan, state và thông tin run tùy runtime/API hỗ trợ.

Một policy plan có thể kiểm tra:

- Resource type và địa chỉ.
- Hành động create, update, delete hoặc replace.
- Giá trị thuộc tính trước/sau thay đổi.
- Tag, region, instance type và cấu hình bảo mật.
- Metadata workspace/run nếu được import.

Ví dụ mô tả logic Sentinel ở mức khái niệm:

```text
import Terraform plan data

for each planned resource change:
    if resource type is aws_instance and action creates or updates it:
        require after.instance_type in approved_types

main policy succeeds only when every applicable resource complies
```

Khi viết Sentinel thực tế, cần dùng đúng import version và cấu trúc dữ liệu của runtime đang chạy. Kiểm thử policy với plan fixtures đại diện cho create/update/delete/replace, giá trị null/unknown và resource ngoài phạm vi.

## 21. OPA policy trong CI hoặc nền tảng hỗ trợ

OPA dùng ngôn ngữ Rego và có thể đánh giá JSON input. Với Terraform, một pipeline có thể xuất plan JSON:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

Sau đó truyền JSON cho policy runner, ví dụ Conftest/OPA theo cấu hình của tổ chức:

```bash
conftest test tfplan.json --policy policy/
```

Các lệnh trên là ví dụ cho một CI policy gate riêng. Nếu policy thất bại, pipeline phải chuyển exit status thành bước thất bại và chặn stage apply.

Plan JSON có thể chứa dữ liệu nhạy cảm. Lưu và xử lý nó như artifact bí mật: không in toàn bộ ra log, không gửi tới dịch vụ công khai, giới hạn quyền truy cập và xóa theo retention policy.

Khi dùng OPA tích hợp trực tiếp với HCP Terraform/Terraform Enterprise, tuân theo schema input và quy trình policy set của phiên bản sản phẩm. Không giả định JSON từ `terraform show -json` luôn là input trực tiếp của mọi integration.

## 22. Test policy trước khi áp dụng bắt buộc

Policy cũng là code và có thể sai. Cần test trước khi gán hard-mandatory.

Một policy test suite nên có:

- Plan hợp lệ phải pass.
- Plan vi phạm phải fail.
- Resource ngoài phạm vi không bị chặn nhầm.
- Create/update/delete/replace được xử lý đúng.
- Thuộc tính null hoặc unknown được xử lý có chủ đích.
- Resource không hỗ trợ thuộc tính policy không tạo false positive.
- Exception hợp lệ được nhận diện đúng và hết hạn đúng.
- Policy không phụ thuộc vào thứ tự resource trong plan.
- Kết quả policy có thông báo đủ rõ để team khắc phục.

Ví dụ test matrix:

| Trường hợp | Dữ liệu plan | Kết quả policy |
| --- | --- | --- |
| Instance đúng loại | `t3.small` | Pass |
| Instance ngoài allowlist | `m7i.large` | Fail |
| Resource không phải EC2 | `aws_s3_bucket` | Không áp dụng rule instance type |
| Resource bị xóa | `after = null` | Bỏ qua thuộc tính after phù hợp |
| Tag bắt buộc bị thiếu | Không có `CostCenter` | Fail |
| Resource không hỗ trợ tag | Resource nằm trong exception schema | Không tạo false positive |

Không triển khai hard-mandatory chỉ dựa trên một ví dụ pass. Hãy dùng fixtures đại diện cho các resource và module đang chạy trong tổ chức.

## 23. Kết hợp kiểm tra nội bộ và policy tập trung

Một mô hình hiệu quả có nhiều lớp:

1. Module dùng variable validation để phát hiện input sai ngay tại nơi khai báo.
2. Precondition/postcondition bảo vệ invariant phụ thuộc resource cụ thể.
3. `check` block cung cấp cảnh báo cho giả định không cần chặn.
4. `terraform test` kiểm tra logic và trường hợp biên của module.
5. Policy set kiểm tra các tiêu chuẩn bắt buộc trên plan của nhiều workspace.
6. Approval và audit kiểm soát các exception và thay đổi production.

```mermaid
flowchart TD
    A[HCL and input variables] --> B[fmt / validate]
    B --> C[terraform test]
    C --> D[terraform plan]
    D --> E[Policy as code]
    E --> F{Mandatory policy pass?}
    F -->|No| G[Remediate or authorized exception]
    F -->|Yes| H[Review and approval]
    G --> D
    H --> I[Apply]
    I --> J[Runtime monitoring and cost controls]
```

Không nên đặt tất cả quy tắc vào policy engine. Lỗi kiểu dữ liệu và contract của module nên được phát hiện sớm ở module; policy engine dành cho tiêu chuẩn chung và các điều kiện cần enforce xuyên suốt tổ chức.

## 24. Phân biệt policy gate với cloud controls

Policy đánh giá plan trước apply, nhưng không thay thế mọi cơ chế bảo vệ ở cloud runtime.

| Cơ chế | Thời điểm | Vai trò |
| --- | --- | --- |
| Terraform policy gate | Trước apply | Chặn plan vi phạm quy tắc |
| Cloud IAM | Khi API được gọi | Giới hạn identity được phép làm gì |
| Cloud organization policy | Ở cloud control plane | Ngăn hoặc giới hạn cấu hình không được phép theo account/project |
| Runtime monitoring | Sau triển khai | Phát hiện drift, hành vi và chi phí thực tế |
| Budget alert | Khi chi phí phát sinh | Cảnh báo hoặc kích hoạt quy trình xử lý |

Policy gate có thể bị bỏ qua nếu có một đường triển khai khác không chạy qua gate. Cloud IAM và organization policy cung cấp lớp bảo vệ độc lập ở control plane. Nên kết hợp các lớp này để giảm nguy cơ một pipeline sai cấu hình trở thành điểm bypass duy nhất.

## 25. CI/CD và bảo đảm policy không bị bỏ qua

Pipeline cần đảm bảo tất cả đường triển khai production đều đi qua policy gate tương ứng.

Checklist pipeline:

- Chỉ apply qua workspace/pipeline được tổ chức phê duyệt.
- Policy set được gán đúng workspace/project.
- Enforcement level phù hợp với mức độ rủi ro.
- Không có job apply phụ bỏ qua policy gate.
- Credential production chỉ cấp cho job sau khi qua các bước kiểm soát cần thiết.
- Branch protection và CODEOWNERS bảo vệ policy source.
- Policy change được test và review bởi owner phù hợp.
- Plan artifact được gắn với commit/run và được bảo vệ.
- Override/exception được ghi audit.
- Kết quả policy evaluation được lưu để truy vết.

Nếu CI chạy OPA bên ngoài HCP Terraform, cần kiểm soát quyền truy cập cloud credential để không có job khác apply trực tiếp trước khi policy job hoàn tất.

## 26. False positive, remediation và trải nghiệm developer

Policy quá rộng hoặc không hiểu schema resource có thể chặn thay đổi hợp lệ. False positive kéo dài làm developer tìm cách bypass hoặc giảm niềm tin vào governance.

Để giảm false positive:

- Chỉ áp dụng rule cho resource type và thuộc tính có ý nghĩa.
- Phân biệt create/update với delete khi policy cần.
- Xử lý unknown/null một cách tường minh.
- Có allowlist nhỏ, có owner và thời hạn.
- Viết error message nêu resource address, thuộc tính và giá trị yêu cầu nếu không nhạy cảm.
- Cung cấp ví dụ remediation trong tài liệu nhóm.
- Theo dõi số lần fail và thời gian khắc phục.

Policy không nên chỉ trả về “not compliant”. Một kết quả hữu ích cho biết rule nào vi phạm, vì sao, phạm vi nào bị ảnh hưởng và cách sửa.

## 27. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `terraform validate` pass nhưng policy fail | Validate không kiểm tra governance rule | Đọc policy result và sửa plan theo tiêu chuẩn tổ chức. |
| `check` block warning nhưng apply vẫn tiếp tục | Check assertion không phải blocking gate | Dùng custom condition hoặc policy mandatory nếu cần chặn. |
| Variable validation pass nhưng policy fail | Input hợp lệ với module nhưng resource vi phạm tiêu chuẩn chung | Kiểm tra plan và policy rule áp dụng cho resource. |
| Policy không chạy trong workspace | Policy set chưa được gán đúng scope hoặc run workflow không đi qua policy runtime | Xác minh policy set, workspace/project và loại run. |
| Advisory fail nhưng run vẫn tiếp tục | Enforcement level là advisory | Chuyển mức enforcement sau khi test và rollout. |
| Soft-mandatory bị override quá dễ | Quyền override rộng hoặc thiếu audit | Giới hạn quyền, yêu cầu lý do và thời hạn exception. |
| Hard-mandatory chặn resource hợp lệ | False positive hoặc schema không được xử lý | Thêm test fixture, sửa logic và rollout lại policy. |
| OPA gate pass nhưng apply vẫn chạy khi policy fail | Pipeline không nối exit status policy với stage apply | Thiết lập dependency và fail-fast gate. |
| Plan JSON lộ dữ liệu nhạy cảm | Artifact/log không được bảo vệ | Giới hạn quyền, không log toàn bộ JSON và đặt retention. |
| Cost policy không phản ánh hóa đơn | Estimate thiếu một số chi phí hoặc dữ liệu chưa được cập nhật | Kết hợp billing/budget monitoring và cập nhật mô hình estimate. |

## 28. Quy trình đưa một policy mới vào production

1. Ghi rõ yêu cầu nghiệp vụ, rủi ro và resource type thuộc phạm vi.
2. Xác định cơ chế phù hợp: module condition, policy-as-code hay cloud control.
3. Chọn owner và reviewer cho policy.
4. Viết policy cùng test fixtures pass/fail và trường hợp biên.
5. Chạy advisory trên một tập workspace đại diện.
6. Phân tích false positive và hướng dẫn team remediation.
7. Sửa module/template dùng chung nếu cần để tuân thủ dễ dàng.
8. Chuyển sang soft-mandatory với quy trình override có audit nếu policy cần exception.
9. Chuyển sang hard-mandatory cho invariant không được vi phạm sau khi đã xác minh độ bao phủ.
10. Theo dõi kết quả, exception và thay đổi policy theo chu kỳ review.

## 29. Bài thực hành

Thiết kế một bộ kiểm soát cho module triển khai EC2. Mục tiêu là phân loại điều kiện theo đúng lớp và xác định chính sách nào phải chặn apply ở cấp tổ chức.

Đầu vào ví dụ:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment không được hỗ trợ."
  }
}

variable "instance_type" {
  type = string
}

variable "enable_encryption" {
  type    = bool
  default = true
}

variable "owner" {
  type = string
}
```

Yêu cầu governance:

- Chỉ triển khai trong `ap-southeast-1` hoặc `ap-northeast-1`.
- Database/storage phải bật encryption.
- Không cho phép security group mở SSH từ `0.0.0.0/0` hoặc `::/0`.
- Mọi resource hỗ trợ tag phải có `Owner` và `CostCenter`.
- Production instance type chỉ được dùng từ allowlist đã phê duyệt.
- Thay đổi có estimated monthly cost vượt ngưỡng phải có approval bổ sung.

Thực hiện:

1. Phân loại từng yêu cầu thành validate, variable validation, pre/postcondition, `check`, test, policy gate hoặc cloud control.
2. Viết variable validation cho `environment`.
3. Viết một precondition phù hợp cho input `instance_type` hoặc encryption.
4. Mô tả một `check` block chỉ phát warning và giải thích vì sao không dùng nó làm policy bắt buộc.
5. Viết policy intent dạng pseudocode cho region allowlist và cấm SSH public.
6. Chọn Sentinel hoặc OPA theo môi trường giả định và xác định dữ liệu plan cần đọc.
7. Chọn enforcement level cho từng yêu cầu và giải thích.
8. Thiết kế exception cho một workload legacy với owner, lý do, expiry và reviewer.
9. Thiết kế rollout advisory → soft-mandatory → hard-mandatory.
10. Xác định cách lưu policy result, plan artifact và approval evidence.

Không cần tài khoản cloud thật để hoàn thành bài. Có thể nộp sơ đồ workflow, bảng phân loại và pseudocode policy.

## Tự kiểm tra

- `terraform validate` kiểm tra điều gì và không kiểm tra điều gì?
- Variable validation khác policy tổ chức ở phạm vi áp dụng như thế nào?
- Precondition và postcondition có vai trò gì?
- Vì sao `check` block không phù hợp với invariant bắt buộc phải chặn apply?
- `terraform test` chứng minh điều gì và không tự enforce điều gì trong organization?
- Policy-as-code đánh giá dữ liệu nào và thường chạy ở giai đoạn nào?
- Sentinel và OPA khác nhau ở ngôn ngữ và cách tích hợp ra sao?
- Advisory, soft-mandatory và hard-mandatory khác nhau thế nào?
- Exception cần thông tin và thời hạn gì?
- Vì sao cần kết hợp policy gate với cloud IAM và organization policy?
- Cost estimation khác billing thực tế như thế nào?
- Làm sao giảm false positive trước khi bật hard-mandatory?

## Tài liệu tham khảo

- Terraform validate: https://developer.hashicorp.com/terraform/cli/commands/validate
- Custom conditions: https://developer.hashicorp.com/terraform/language/expressions/custom-conditions
- Terraform tests: https://developer.hashicorp.com/terraform/language/tests
- HCP Terraform policy enforcement: https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement
- Sentinel documentation: https://developer.hashicorp.com/sentinel/docs
- Open Policy Agent documentation: https://www.openpolicyagent.org/docs/latest/
