# Tránh suy luận mọi chính sách bảo mật chỉ từ terraform.workspace

## 1. terraform.workspace cho biết điều gì?

Terraform cung cấp biểu thức `terraform.workspace` để đọc tên workspace hiện tại. Với CLI workspaces, giá trị này thường là `default` hoặc tên workspace mà người vận hành đã chọn bằng `terraform workspace select`.

Ví dụ:

```hcl
locals {
  environment_label = terraform.workspace
  resource_prefix   = "catalog-${terraform.workspace}"
}
```

Giá trị này hữu ích để gắn nhãn, đặt tên tài nguyên hoặc chọn một số tham số cấu hình theo workspace. Tuy nhiên, nó chỉ phản ánh tên workspace đang được Terraform sử dụng. Nó không xác thực danh tính người chạy, không chứng minh tài khoản cloud đang được chọn, không xác nhận backend thuộc môi trường nào và không cấp hay thu hồi quyền truy cập.

Vì vậy, không thể xem `terraform.workspace == "prod"` như một hàng rào bảo mật. Nếu một người có quyền chọn workspace khác, thay đổi biến đầu vào hoặc chạy Terraform bằng credential khác, điều kiện dựa trên tên workspace có thể không còn phản ánh môi trường thực tế.

## 2. Workspace không phải ranh giới bảo mật

CLI workspace cho phép một cấu hình Terraform dùng nhiều state độc lập trong cùng một backend. Điều này tiện lợi cho các bản triển khai có cấu trúc tương tự, nhưng các workspace trong cùng root module thường dùng chung:

- Mã HCL và logic cấu hình.
- Cấu hình backend và cơ chế truy cập backend.
- Cấu hình provider trong root module.
- Các ràng buộc Terraform/provider và quy trình triển khai.
- Quyền của người hoặc pipeline có thể truy cập thư mục cấu hình và backend.

Workspace tách state theo tên, nhưng không tự tạo tài khoản cloud riêng, credential riêng, IAM policy riêng hoặc quyền approve riêng. Người có thể truy cập cùng cấu hình và có quyền chọn workspace có thể thử chuyển workspace trước khi chạy plan/apply.

Ví dụ, việc chọn workspace `dev` không tự động buộc provider dùng AWS account dev. Nếu provider đang được cấu hình bằng credential có quyền trên production, một cấu hình chọn `dev` vẫn có thể gọi API trong account production.

Do đó, workspace hữu ích cho việc tổ chức state và một số tham số, còn bảo mật cần được thực thi ở các lớp danh tính, quyền cloud, backend, CI/CD và policy.

## 3. Phân biệt workspace, environment và cloud account

Ba khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Terraform CLI workspace | Một state riêng được chọn trong cùng cấu hình/backend | `default`, `dev`, `staging`, `prod` |
| Environment | Môi trường vận hành với mục tiêu, cấu hình và quy trình riêng | Development, staging, production |
| Cloud account/project/subscription | Ranh giới tài nguyên và quyền do nhà cung cấp cloud quản lý | AWS account, GCP project, Azure subscription |

Một nhóm có thể đặt workspace trùng tên environment để dễ nhận biết, nhưng tên giống nhau không tạo ra liên kết bảo mật tự động. Cần có cấu hình và quyền thực tế bảo đảm workspace `prod` chỉ triển khai tới cloud account production bằng danh tính được phép.

Với môi trường có yêu cầu cô lập cao, nên cân nhắc root module, backend/state và cloud account/project/subscription riêng. Cách này giúp giới hạn quyền đọc state, quyền truy cập tài nguyên và tác động của lỗi cấu hình.

## 4. Anti-pattern: dùng workspace làm điều kiện bảo mật duy nhất

Một cấu hình có thể dùng workspace để bật/tắt tính năng:

```hcl
locals {
  is_production = terraform.workspace == "prod"
}

resource "aws_security_group_rule" "debug_ssh" {
  count = local.is_production ? 0 : 1

  type              = "ingress"
  security_group_id = aws_security_group.app.id
  protocol          = "tcp"
  from_port         = 22
  to_port           = 22
  cidr_blocks       = ["10.0.0.0/8"]
}
```

Đoạn mã minh họa một quy tắc phụ thuộc vào tên workspace. Nó có thể hữu ích cho cấu hình theo môi trường, nhưng không nên được xem là biện pháp bảo vệ production. Nếu người chạy chọn workspace `dev` trong khi provider vẫn có quyền trên production, điều kiện trên sẽ cho phép tạo quy tắc debug trong account production.

Tương tự, không nên dùng workspace làm điều kiện duy nhất để:

- Cho phép hoặc cấm xóa tài nguyên quan trọng.
- Bật/tắt encryption, logging hoặc kiểm soát mạng.
- Cấp quyền quản trị hoặc quyền truy cập dữ liệu.
- Quyết định một plan có cần phê duyệt hay không.
- Chọn credential hoặc secret có quyền rộng.

Những chính sách này cần được thực thi bởi hệ thống có thể xác minh danh tính và quyền thực tế, không chỉ bởi một chuỗi tên trong cấu hình.

## 5. Dùng workspace cho naming và cấu hình không nhạy cảm

Workspace vẫn có thể hữu ích cho các giá trị mang tính tổ chức, miễn là không nhầm chúng với cơ chế phân quyền.

Ví dụ đặt tên tài nguyên:

```hcl
variable "project" {
  type    = string
  default = "catalog"
}

locals {
  resource_name = "${var.project}-${terraform.workspace}"
  common_tags = {
    Project     = var.project
    Environment = terraform.workspace
    ManagedBy   = "Terraform"
  }
}
```

Có thể dùng `local.resource_name` và `local.common_tags` để chuẩn hóa tên/tag. Các giá trị này hỗ trợ tìm kiếm, quản trị chi phí và quan sát tài nguyên.

Nếu dùng workspace để chọn thông số như kích thước máy chủ hoặc số lượng instance, hãy công bố rõ bảng cấu hình và kiểm tra plan. Không để giá trị theo workspace âm thầm quyết định quyền bảo mật hoặc tài khoản đích.

## 6. Xác định environment một cách tường minh

Một biến như `var.environment` giúp giao diện module thể hiện ý định triển khai rõ ràng:

```hcl
variable "environment" {
  description = "Tên môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
```

Sau đó có thể dùng biến này để chọn thông số phù hợp:

```hcl
locals {
  instance_types = {
    dev     = "t3.small"
    staging = "t3.medium"
    prod    = "m6i.large"
  }

  instance_type = local.instance_types[var.environment]
}
```

Biến tường minh giúp tránh việc mọi hành vi đều ngầm suy ra từ workspace. Tuy nhiên, validation chỉ kiểm tra giá trị đầu vào có thuộc danh sách cho phép hay không. Nếu người dùng có quyền thay đổi biến, họ vẫn có thể truyền `dev` trong khi chọn credential production.

Vì vậy, `var.environment` là một phần của hợp đồng cấu hình và kiểm soát tính nhất quán; nó vẫn không phải bằng chứng độc lập về danh tính hoặc quyền truy cập. CI/CD cần truyền giá trị từ cấu hình môi trường được bảo vệ và policy cần đối chiếu với account/project thực tế.

## 7. Ràng buộc môi trường với cloud identity

Biện pháp bảo mật quan trọng là cấp danh tính triển khai riêng cho từng môi trường. Ví dụ:

- Pipeline dev nhận danh tính chỉ có quyền trên account/project dev.
- Pipeline staging nhận danh tính chỉ có quyền trên account/project staging.
- Pipeline production nhận danh tính riêng, có quyền hạn chế và chỉ được dùng qua môi trường CI/CD được bảo vệ.

Với AWS, provider có thể dùng assume role:

```hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  description = "Role ARN do pipeline môi trường cung cấp"
  type        = string
}

variable "expected_account_id" {
  description = "AWS account ID được phép triển khai"
  type        = string
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

`allowed_account_ids` giúp provider kiểm tra account đang xác thực có đúng với account được khai báo hay không. Đây là guardrail hữu ích để phát hiện cấu hình nhầm account. Tuy nhiên, nếu người chạy có thể tùy ý thay cả `expected_account_id`, `deployment_role_arn` hoặc credential, các biến đó không tự tạo thành ranh giới bảo mật.

Ranh giới thực sự nằm ở trust policy và IAM policy của role, quyền cấp danh tính cho pipeline, quyền sửa cấu hình triển khai và khả năng kiểm soát ai được chạy pipeline production. Role production không nên cho phép danh tính dev assume chỉ bằng cách thay biến HCL.

## 8. Tách account, project hoặc subscription theo mức độ rủi ro

Đối với production hoặc hệ thống có dữ liệu nhạy cảm, tách cloud account/project/subscription thường tạo ranh giới mạnh hơn việc chỉ tạo workspace khác tên.

Lợi ích của việc tách:

- IAM và resource policy có thể giới hạn độc lập theo môi trường.
- Quota, billing và audit log tách biệt hơn.
- Credential của môi trường thấp không cần có quyền trên production.
- Lỗi chọn workspace hoặc biến có ít khả năng tác động chéo môi trường hơn.
- Có thể áp dụng organization policy hoặc service control policy riêng.

Ví dụ cấu trúc:

```text
organization/
  account-dev/
    Terraform state: dev
    Deploy identity: terraform-dev
  account-staging/
    Terraform state: staging
    Deploy identity: terraform-staging
  account-prod/
    Terraform state: production
    Deploy identity: terraform-production
```

Đây là mô hình logic, không phải yêu cầu bắt buộc cho mọi hệ thống. Mức độ tách biệt cần dựa trên phân loại dữ liệu, rủi ro, chi phí vận hành và chính sách tổ chức.

## 9. Bảo vệ backend và state độc lập theo môi trường

State có thể chứa thông tin nhạy cảm, địa chỉ nội bộ, thuộc tính resource và một số giá trị bí mật. Quyền đọc state vì vậy có thể tương đương quyền xem thông tin hạ tầng quan trọng.

Các môi trường cần có quyền truy cập backend phù hợp:

- Danh tính pipeline dev chỉ đọc/ghi state dev.
- Danh tính pipeline staging chỉ đọc/ghi state staging.
- Danh tính production có quyền state production riêng, được bảo vệ bởi approval và logging.
- Người dùng chỉ được đọc state nếu nhiệm vụ yêu cầu; hạn chế quyền ghi và quyền tải backup.
- Bật encryption, state locking và versioning/backup theo khả năng backend.

Không dùng workspace như cách duy nhất để giới hạn ai được đọc state. Nếu nhiều workspace dùng chung backend và quyền backend, người có quyền truy cập backend có thể có phạm vi rộng hơn dự kiến.

Với môi trường quan trọng, có thể dùng backend hoặc storage container/bucket riêng, key/path riêng và role truy cập riêng. Kiểm tra quyền trên backend độc lập với quyền cloud provider: một pipeline có thể không có quyền tạo máy chủ nhưng vẫn có quyền đọc state chứa thông tin nhạy cảm.

## 10. Tách cấu hình triển khai và quyền CI/CD

CI/CD nên là nơi điều phối danh tính, phê duyệt và artifact triển khai. Một mô hình thường dùng:

1. Pull request chạy kiểm tra tĩnh và tạo plan với quyền đọc cần thiết.
2. Plan artifact gắn với commit, môi trường, workspace và backend cụ thể.
3. Reviewer kiểm tra thay đổi; production yêu cầu approver có thẩm quyền.
4. Apply job chỉ chạy sau approval và dùng danh tính production riêng.
5. Pipeline apply đúng saved plan đã được duyệt và lưu audit log.

Đối với production, nên dùng protected environment, branch protection, required reviewers và workload identity/OIDC nếu nền tảng hỗ trợ. Không lưu access key dài hạn trong repository hoặc dùng chung credential giữa các môi trường.

Quyền tạo plan và quyền apply có thể tách biệt. Plan thường cần đọc thông tin provider và state; apply cần thêm quyền thay đổi tài nguyên. Hãy cấp quyền tối thiểu theo từng bước và từng môi trường.

## 11. Dùng policy-as-code để kiểm tra plan

Policy nên đánh giá nội dung plan và bối cảnh triển khai, ví dụ:

- Account/project/subscription đích có đúng với môi trường được phê duyệt không?
- Resource công khai có được cho phép không?
- Encryption, logging và backup có được bật theo tiêu chuẩn không?
- Có thao tác destroy/replacement trên tài nguyên được bảo vệ không?
- Có quyền IAM quá rộng hoặc thay đổi network nhạy cảm không?
- Người tạo plan, commit và approval có đáp ứng quy trình không?

Terraform có thể xuất plan JSON để policy engine kiểm tra:

```bash
terraform show -json tfplan > tfplan.json
```

Các công cụ như Sentinel hoặc OPA/Conftest có thể thực thi quy tắc theo chính sách tổ chức. Ngoài ra, cloud organization guardrails như AWS Organizations SCP, Azure Policy hoặc Google Cloud Organization Policy có thể giới hạn thao tác ở cấp nền tảng.

Policy không nên chỉ kiểm tra `terraform.workspace == "prod"`. Cần đối chiếu các thuộc tính đáng tin cậy hơn như account ID, project ID, subscription, resource scope, danh tính pipeline và trạng thái approval. Nếu plan JSON hoặc artifact chứa dữ liệu nhạy cảm, giới hạn quyền đọc và tránh in toàn bộ nội dung ra log công khai.

## 12. Bảo vệ secret theo môi trường

Không đặt secret trực tiếp trong HCL, `*.tfvars` được commit hoặc output dễ bị ghi log. Mỗi môi trường nên sử dụng secret manager và danh tính riêng:

- Secret dev chỉ được danh tính dev truy cập.
- Secret staging chỉ được danh tính staging truy cập.
- Secret production được giới hạn cho workload/pipeline production và quy trình có approval.
- Ưu tiên short-lived credentials và workload identity thay vì access key dài hạn.
- Không truyền secret qua tên workspace hoặc suy luận từ `terraform.workspace`.

Đánh dấu biến/output `sensitive` giúp Terraform che một số giá trị trong output hiển thị, nhưng không mã hóa state hoặc saved plan. Backend, artifact store, log và quyền người dùng đều cần được bảo vệ riêng.

## 13. Hạn chế các thay đổi bảo mật bằng nhiều lớp

Không có một điều kiện HCL đơn lẻ nào thay thế được kiểm soát truy cập. Một thiết kế an toàn thường kết hợp:

| Lớp | Biện pháp | Mục tiêu |
| --- | --- | --- |
| Source control | Branch protection, code review, CODEOWNERS | Hạn chế ai thay đổi cấu hình triển khai |
| CI/CD | Protected environment, required approval, identity riêng | Hạn chế ai có thể triển khai từng môi trường |
| Cloud IAM | Role/policy tối thiểu, trust policy, short-lived identity | Giới hạn API và tài nguyên mà pipeline được phép thay đổi |
| Account/project | Tách môi trường và áp dụng organization guardrails | Giảm tác động chéo môi trường |
| Backend | State access riêng, locking, encryption, versioning | Bảo vệ state và ngăn ghi đồng thời |
| Policy-as-code | Kiểm tra plan và môi trường đích | Chặn cấu hình vi phạm tiêu chuẩn |
| Runtime controls | Audit log, monitoring, alert và drift detection | Phát hiện thay đổi ngoài quy trình |

Các lớp này bổ trợ nhau. Ví dụ, branch protection không thay thế IAM; IAM không thay thế state locking; policy check không thay thế approval của người có thẩm quyền.

## 14. Phân biệt CLI workspaces với HCP Terraform workspaces

Tên gọi “workspace” cũng xuất hiện trong HCP Terraform/Terraform Enterprise. Không nên mặc định mọi workspace có cùng mô hình bảo mật.

| Loại | Đặc điểm | Lưu ý bảo mật |
| --- | --- | --- |
| CLI workspace | Nhiều state trong một backend và một cấu hình làm việc | Không tự tách credential hoặc quyền truy cập cloud |
| HCP Terraform workspace | Đơn vị quản lý runs, variables, state, permissions và settings trên nền tảng | Có thể cấu hình quyền workspace, team access và run permissions riêng; vẫn cần cloud IAM và policy |

HCP Terraform workspace có thể cung cấp thêm kiểm soát truy cập và quy trình run ở cấp nền tảng. Dù vậy, việc dùng `terraform.workspace` trong HCL vẫn chỉ đọc tên workspace trong lần chạy; không nên thay thế kiểm tra danh tính, quyền cloud hoặc policy bằng một phép so sánh chuỗi.

Khi dùng HCP Terraform, hãy cấu hình team permissions, variable sets, run permissions, project/workspace access và policy enforcement theo tài liệu nền tảng. Khi dùng CLI workspaces, hãy thiết kế backend và CI/CD sao cho quyền truy cập từng state được kiểm soát độc lập.

## 15. Ví dụ kiến trúc triển khai theo môi trường

Một thiết kế đơn giản có thể dùng cùng module tái sử dụng nhưng tách root module và pipeline theo môi trường:

```text
live/
  dev/
    main.tf
    backend.tf
    terraform.tfvars
  staging/
    main.tf
    backend.tf
    terraform.tfvars
  prod/
    main.tf
    backend.tf
    terraform.tfvars

modules/
  application/
    main.tf
    variables.tf
    outputs.tf
```

Mỗi root module có thể khai báo backend riêng và gọi cùng module dùng chung. Pipeline dev/staging/prod sử dụng danh tính cloud, quyền backend và approval khác nhau. Có thể vẫn dùng `terraform.workspace` trong mỗi root module để đặt tên hoặc gắn tag, nhưng ranh giới bảo mật đến từ account, IAM, backend và CI/CD.

Ví dụ gọi module:

```hcl
module "application" {
  source = "../../modules/application"

  environment = "prod"
  name        = "catalog"
}
```

Giá trị `environment = "prod"` giúp module hiểu ý định cấu hình. Pipeline và cloud identity vẫn phải bảo đảm run này thực sự nhắm đến account production bằng role phù hợp. Nếu người dùng sửa thành `dev`, IAM và policy phải tiếp tục ngăn danh tính đó truy cập sai account.

## 16. Quy trình review khi có điều kiện dựa trên workspace

Khi reviewer gặp biểu thức `terraform.workspace`, hãy đặt các câu hỏi:

1. Giá trị workspace được dùng để đặt tên/tag hay để quyết định quyền và chính sách bảo mật?
2. Người chạy có thể tự chọn workspace khác không?
3. Backend/state có được tách quyền theo môi trường không?
4. Provider đang xác thực bằng danh tính nào và danh tính đó có thể truy cập account nào?
5. Account/project/subscription thực tế có được kiểm tra độc lập không?
6. Ai có thể thay đổi biến môi trường, provider config và pipeline definition?
7. Production có protected environment và approval riêng không?
8. Policy có kiểm tra resource scope, account ID, public exposure, encryption và destroy không?
9. Secret và saved plan có được bảo vệ theo môi trường không?
10. Có audit log để truy vết người tạo plan, người approve và actor apply không?

Nếu câu trả lời cho các câu hỏi về danh tính, quyền cloud hoặc backend chỉ là “vì workspace đang là prod”, thiết kế chưa có đủ lớp bảo vệ.

## 17. Lỗi thường gặp

| Hiểu nhầm hoặc lỗi | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Coi `terraform.workspace == "prod"` là authorization | Người chạy có thể chọn workspace khác trong khi credential vẫn truy cập production | Ràng buộc bằng cloud IAM và CI/CD identity |
| Cho rằng workspace tách credential | Workspace CLI không tự cấp credential riêng | Dùng role/service identity riêng theo môi trường |
| Dùng chung backend quyền rộng cho mọi môi trường | Người có quyền backend có thể đọc hoặc sửa nhiều state | Tách backend/path và quyền truy cập phù hợp |
| Dùng biến `environment` như bằng chứng danh tính | Người có quyền sửa biến có thể giả lập môi trường khác | Đối chiếu account/project và danh tính ở CI/policy |
| Chỉ kiểm tra plan bằng tên workspace | Plan có thể nhắm sai account hoặc chứa thao tác nguy hiểm | Kiểm tra resource scope, cloud identity và policy |
| Đưa secret vào tfvars hoặc output | Secret có thể xuất hiện trong repository, state hoặc artifact | Dùng secret manager và bảo vệ state/plan |
| Cho rằng `sensitive` mã hóa state | Giá trị vẫn có thể nằm trong state và saved plan | Bảo vệ backend, artifact và quyền đọc |
| Nhầm CLI workspace với HCP Terraform workspace | Áp dụng sai giả định về quyền và run control | Xác định đúng loại workspace và cấu hình quyền tương ứng |

## 18. Checklist thiết kế bảo mật theo môi trường

- [ ] Xác định rõ CLI workspace hay HCP Terraform workspace.
- [ ] Không dùng tên workspace làm cơ chế authorization duy nhất.
- [ ] Phân biệt environment label với account/project/subscription thực tế.
- [ ] Cấp cloud identity riêng và quyền tối thiểu cho từng môi trường.
- [ ] Trust policy không cho danh tính môi trường thấp assume role production.
- [ ] Kiểm tra account/project/subscription đích trước khi thay đổi tài nguyên.
- [ ] Tách quyền backend/state và bật locking, encryption, backup/versioning.
- [ ] Dùng protected branch, protected environment và approval cho production.
- [ ] Kiểm tra plan bằng policy-as-code và cloud-level guardrails.
- [ ] Lưu secret theo môi trường, ưu tiên short-lived credentials.
- [ ] Bảo vệ saved plan, state, log và audit artifact.
- [ ] Ghi nhận danh tính người tạo plan, người approve và actor apply.
- [ ] Kiểm tra drift và audit log sau triển khai.

## 19. Kết luận

`terraform.workspace` chỉ cho biết tên workspace hiện tại. Nó có thể hỗ trợ đặt tên, tag và chọn một số tham số cấu hình, nhưng không xác thực người chạy, không chứng minh cloud account đích và không cấp quyền truy cập. CLI workspaces chủ yếu tách state trong cùng cấu hình/backend; chúng không tự tạo ranh giới credential hoặc IAM.

Hãy dùng cloud identity và IAM riêng theo môi trường, tách account/project/subscription khi cần cô lập, giới hạn quyền backend/state, bảo vệ secret và điều phối apply qua CI/CD có approval. Kết hợp policy-as-code với guardrails ở cấp cloud để kiểm tra account, resource scope và các thuộc tính bảo mật. Khi workspace chỉ là một tín hiệu cấu hình trong nhiều lớp kiểm soát, việc triển khai Terraform sẽ an toàn và dễ kiểm toán hơn.
