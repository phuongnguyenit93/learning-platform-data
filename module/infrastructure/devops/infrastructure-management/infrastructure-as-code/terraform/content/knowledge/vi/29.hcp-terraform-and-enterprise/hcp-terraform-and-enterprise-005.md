# Thiết lập variables, variable sets và quyền truy cập theo nhóm

HCP Terraform và Terraform Enterprise cung cấp nơi tập trung để quản lý giá trị đầu vào, thông tin môi trường và quyền của người vận hành. Thay vì để từng workspace tự lưu mọi giá trị, nhóm có thể tổ chức variables theo phạm vi, gom các giá trị dùng chung vào variable sets và cấp quyền thông qua team. Cách tổ chức này giúp giảm cấu hình lặp lại, giới hạn người được xem hoặc thay đổi dữ liệu nhạy cảm và tạo ranh giới trách nhiệm giữa nhóm nền tảng với nhóm ứng dụng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, HCP Terraform và Enterprise là nền tảng điều phối remote runs, state và quyền truy cập. Bài học này tập trung vào workspace variables, variable sets, phạm vi áp dụng, cách phân biệt Terraform variables với environment variables, quản lý giá trị nhạy cảm và thiết kế team access theo nguyên tắc least privilege.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt Terraform variables và environment variables trong HCP Terraform.
- Thiết lập workspace variables cho một môi trường cụ thể.
- Tạo variable sets để chia sẻ cấu hình giữa nhiều workspace.
- Chọn phạm vi global, project hoặc workspace phù hợp.
- Hiểu cách xử lý xung đột và precedence giữa các nguồn biến.
- Đánh dấu và bảo vệ giá trị nhạy cảm.
- Cấp quyền theo team ở cấp tổ chức và workspace.
- Phân biệt quyền quản lý variable sets với quyền chạy plan/apply.
- Thiết kế mô hình team, workspace và variable set theo least privilege.
- Kiểm soát thay đổi, audit và rotation cho variables/credentials.

## 1. Workspace là đơn vị quản lý cấu hình và quyền

Trong HCP Terraform, workspace đại diện cho một phạm vi quản lý hạ tầng. Workspace có state riêng, cấu hình chạy riêng và có thể có variables, execution settings, VCS connection, policy và quyền truy cập riêng.

Ví dụ một tổ chức có thể tạo các workspace:

| Workspace | Mục đích | Dữ liệu đầu vào thường gặp |
| --- | --- | --- |
| `network-development` | Mạng cho môi trường phát triển | Region, CIDR, account development |
| `network-production` | Mạng production | Region, CIDR, account production, role triển khai |
| `application-staging` | Ứng dụng staging | Image tag, instance size, endpoint staging |
| `application-production` | Ứng dụng production | Image tag đã duyệt, sizing production, role production |

Workspace là nơi run được thực thi và state được quản lý. Việc một user có quyền truy cập workspace không đồng nghĩa user đó có quyền quản trị toàn bộ tổ chức hoặc mọi workspace khác.

HCP Terraform có thể nhóm workspace vào project để quản lý cấu trúc và phạm vi áp dụng một số thiết lập. Project giúp tổ chức workspace theo service, team hoặc môi trường; nó không tự thay thế chính sách quyền của organization và workspace.

## 2. Hai loại variables trong HCP Terraform

HCP Terraform phân biệt hai nhóm biến chính:

| Loại | Mục đích | Ví dụ |
| --- | --- | --- |
| Terraform variable | Cấp giá trị cho `variable` block trong HCL | `environment`, `instance_type`, `network_cidr` |
| Environment variable | Đặt biến môi trường cho tiến trình Terraform/provider | `AWS_REGION`, `ARM_SUBSCRIPTION_ID`, `TF_LOG` |

Terraform variable phải khớp tên biến được khai báo trong cấu hình:

```hcl
variable "environment" {
  type        = string
  description = "Tên môi trường triển khai"
}

variable "instance_type" {
  type        = string
  description = "Loại instance cho workload"
}
```

Trong workspace, có thể tạo Terraform variables với key `environment` và `instance_type`. Terraform nhận các giá trị này như input của root module.

Environment variables được truyền vào process chạy Terraform hoặc provider. Ví dụ, `AWS_REGION` có thể ảnh hưởng đến AWS provider hoặc SDK nếu cấu hình không ghi region trực tiếp. `TF_LOG` điều khiển mức logging của Terraform; bật debug log trong môi trường thật có thể làm lộ thông tin nhạy cảm, vì vậy chỉ bật có kiểm soát.

Không nhầm tên hai loại biến. Nếu tạo `environment` ở category Environment variable, Terraform sẽ không tự coi nó là input `var.environment`. Để đưa giá trị vào Terraform variable qua môi trường, dùng quy ước `TF_VAR_environment`.

## 3. Terraform variables và environment variables trong HCL

Ví dụ khai báo input:

```hcl
variable "environment" {
  type = string
}

variable "allowed_regions" {
  type = list(string)
}
```

Terraform variables được tham chiếu bằng `var`:

```hcl
locals {
  deployment_name = "orders-${var.environment}"
  primary_region  = var.allowed_regions[0]
}
```

Environment variables không được tham chiếu trực tiếp bằng `var`. Chúng được đọc bởi Terraform CLI, provider, SDK hoặc script theo tên môi trường. Ví dụ:

```powershell
$env:TF_VAR_environment = "staging"
$env:AWS_REGION = "ap-southeast-1"
terraform plan
Remove-Item Env:TF_VAR_environment
Remove-Item Env:AWS_REGION
```

Ví dụ này minh họa cách local runner nhận giá trị. Với HCP Terraform remote execution, variables được cấu hình trong workspace hoặc variable set và được cung cấp cho run theo category tương ứng.

## 4. Workspace variables dùng cho cấu hình riêng

Workspace variables phù hợp với giá trị chỉ áp dụng cho một workspace, chẳng hạn:

- CIDR riêng của một môi trường.
- Số lượng instance cho workload cụ thể.
- Feature flag chỉ bật trong staging.
- Terraform input không được chia sẻ với workspace khác.
- Environment variable cần cho một integration riêng.

Ví dụ workspace `network-production` có thể có:

| Category | Key | Value minh họa | Sensitive |
| --- | --- | --- | --- |
| Terraform variable | `environment` | `production` | No |
| Terraform variable | `network_cidr` | `10.40.0.0/16` | No |
| Environment variable | `AWS_REGION` | `ap-southeast-1` | No |
| Environment variable | `TFC_AWS_RUN_ROLE_ARN` | ARN của role triển khai | Theo chính sách |

Giá trị trong bảng là ví dụ cấu trúc. Không đưa credential thật vào tài liệu, ticket hoặc pull request.

Workspace variables giúp tránh phải commit `production.tfvars` có dữ liệu môi trường vào repository. Cấu hình HCL vẫn được version control; giá trị theo môi trường được quản lý tại nơi thực thi.

## 5. Variable set là gì?

Variable set là tập hợp các Terraform variables và/hoặc environment variables có thể áp dụng cho nhiều workspace. Thay vì sao chép cùng một giá trị vào từng workspace, người quản trị tạo một set và gán set đó vào phạm vi cần thiết.

Ví dụ variable set `aws-shared-nonsecret`:

| Category | Key | Value minh họa |
| --- | --- | --- |
| Environment variable | `AWS_REGION` | `ap-southeast-1` |
| Terraform variable | `organization_name` | `example-platform` |
| Terraform variable | `default_tags` | Map tag dùng chung |

Variable set có thể chứa giá trị nhạy cảm như credential, nhưng một set có secret cần phạm vi áp dụng hẹp và quyền quản trị chặt chẽ. Không gom mọi giá trị production vào một set toàn tổ chức chỉ vì thuận tiện.

Một variable set có thể được áp dụng theo các phạm vi mà phiên bản và cấu hình HCP Terraform/Terraform Enterprise hỗ trợ, thường gồm:

- Toàn organization (global).
- Một project hoặc nhóm workspace thuộc project.
- Một tập workspace được chọn.

Phạm vi càng rộng thì tác động của một thay đổi hoặc rò rỉ càng lớn. Hãy chọn phạm vi nhỏ nhất đáp ứng nhu cầu dùng chung.

## 6. Chọn phạm vi variable set

Ví dụ cách phân chia:

| Variable set | Phạm vi | Nội dung phù hợp |
| --- | --- | --- |
| `org-baseline` | Global | Tag mặc định, tên tổ chức, endpoint không bí mật |
| `aws-development` | Project development | Region và cấu hình chung cho development |
| `aws-production-identity` | Workspace production được chọn | Thông tin định danh/role dành riêng cho production |
| `application-observability` | Project ứng dụng | Endpoint và cấu hình tích hợp monitoring |

Không nên đặt secret production trong global variable set nếu các workspace development hoặc sandbox không cần truy cập. Một workspace được gán set có thể nhận các giá trị trong set đó khi run; việc áp dụng rộng sẽ mở rộng bề mặt truy cập dữ liệu.

Trước khi áp dụng variable set, xác minh:

- Những workspace nào sẽ nhận variables?
- Có workspace sandbox hoặc fork không tin cậy nằm trong phạm vi không?
- Giá trị có phù hợp với mọi workspace trong phạm vi không?
- Ai có quyền sửa set và ai có quyền chạy workspace?
- Việc thay đổi set có thể tác động bao nhiêu pipeline cùng lúc?

## 7. Precedence và tránh xung đột biến

Một workspace có thể nhận giá trị từ nhiều nguồn: variable sets, workspace variables và các nguồn biến Terraform khác. HCP Terraform hỗ trợ priority variable sets để quản lý trường hợp một set cần ưu tiên cao hơn các giá trị thông thường.

Các nguyên tắc thực hành:

- Tránh khai báo cùng một key trong nhiều variable sets nếu không có lý do rõ ràng.
- Tránh tạo workspace variable trùng với variable set chỉ để “phòng trường hợp”.
- Dùng priority variable set có chủ đích khi tổ chức cần một giá trị bắt buộc có quyền ưu tiên.
- Kiểm tra precedence của tính năng và phiên bản HCP Terraform/Terraform Enterprise đang sử dụng trước khi triển khai policy.
- Ghi lại nguồn sở hữu của từng key để người vận hành biết phải sửa ở đâu.

Ví dụ: `environment` nên có một nguồn sở hữu theo workspace hoặc project. Nếu một variable set global đặt `environment = "development"` rồi workspace production đặt `environment = "production"`, nhóm cần biết quy tắc precedence nào được áp dụng và xác minh trong workspace trước khi dựa vào giá trị đó.

Không sử dụng precedence như một cơ chế override bí mật giữa các nhóm. Hãy làm cho nguồn giá trị có thể dự đoán và review được.

## 8. Tạo và gán variable set

Quy trình khái quát trong HCP Terraform:

1. Mở organization và vào khu vực Variable Sets.
2. Tạo variable set với tên thể hiện phạm vi và mục đích.
3. Thêm Terraform variables hoặc environment variables theo đúng category.
4. Đánh dấu Sensitive cho giá trị cần che khỏi giao diện/log hiển thị.
5. Chọn global, project hoặc workspace scope theo nhu cầu.
6. Review danh sách workspace sẽ nhận set.
7. Lưu và kiểm tra trong workspace mục tiêu.
8. Chạy plan không thay đổi hạ tầng để xác nhận biến được nhận đúng.

Tên menu và vị trí thao tác có thể khác theo phiên bản giao diện. Hãy kiểm tra quyền tổ chức và tài liệu phiên bản đang triển khai nếu không thấy tùy chọn Variable Sets.

## 9. HCL values và kiểu dữ liệu

Terraform variable có thể là string, number, bool, list, map, object hoặc kiểu phức hợp. Khi nhập giá trị vào HCP Terraform, cần xác định giá trị được xử lý như HCL hay chuỗi.

Ví dụ biến list:

```hcl
variable "allowed_regions" {
  type = list(string)
}
```

Giá trị HCL tương ứng:

```hcl
["ap-southeast-1", "ap-northeast-1"]
```

Ví dụ map:

```hcl
variable "default_tags" {
  type = map(string)
}
```

Giá trị:

```hcl
{
  ManagedBy = "Terraform"
  Team      = "platform"
}
```

Khi cấu hình Terraform variable trong UI, bật tùy chọn HCL nếu cần parser diễn giải list/map/object thay vì coi toàn bộ nội dung là string. Environment variables về bản chất được truyền như chuỗi; provider hoặc chương trình nhận biến sẽ diễn giải theo quy ước riêng.

## 10. Sensitive variables và giới hạn của việc che giá trị

Khi một variable chứa password, token hoặc private key, hãy đánh dấu Sensitive. HCP Terraform che giá trị trong giao diện sau khi lưu và hạn chế hiển thị lại qua các luồng thông thường.

Tuy nhiên, Sensitive không có nghĩa giá trị không thể bị lộ ở mọi nơi:

- Terraform/provider vẫn cần đọc giá trị để thực hiện run.
- Giá trị có thể xuất hiện trong state hoặc saved plan nếu được sử dụng ở resource.
- Cấu hình có thể vô tình đưa giá trị vào output, file hoặc log.
- Provider diagnostic hoặc script debug có thể ghi dữ liệu ra log.
- Người có quyền đủ cao hoặc quyền truy cập runner có thể tiếp cận dữ liệu lúc runtime.

Trong HCL, khai báo:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}
```

`sensitive = true` là chỉ thị về hiển thị trong Terraform, không thay thế encryption, IAM, secret rotation hoặc kiểm soát state. Hãy bảo vệ state và plan artifact theo cùng mức nhạy cảm với dữ liệu mà chúng có thể chứa.

## 11. Không dùng variables làm kho bí mật dài hạn

Variable sets tiện cho việc phân phối cấu hình, nhưng không nên biến chúng thành nơi lưu trữ mọi credential dài hạn nếu có phương án identity ngắn hạn.

Ưu tiên:

- Workload identity/OIDC để runner nhận credential tạm thời.
- Dynamic provider credentials được HCP Terraform hỗ trợ cho cloud provider tương ứng.
- Secret manager của cloud hoặc tổ chức khi cần cấp phát secret lúc runtime.
- Role riêng cho từng workspace hoặc môi trường.
- Thời hạn credential ngắn và quyền tối thiểu.

Nếu vẫn cần static secret trong variable set, hãy giới hạn phạm vi, đánh dấu Sensitive, giới hạn team quản trị, theo dõi thay đổi và có lịch rotation. Không tái sử dụng cùng một access key cho mọi workspace và mọi môi trường.

## 12. Team trong HCP Terraform/Terraform Enterprise

Team là nhóm người dùng được tổ chức theo vai trò, ví dụ:

- `platform-admins`: quản trị nền tảng và tổ chức.
- `network-operators`: quản lý workspace mạng.
- `application-developers`: xem và lập plan cho workspace ứng dụng.
- `production-approvers`: review và phê duyệt thay đổi production theo policy.
- `security-auditors`: xem cấu hình và run để phục vụ audit.

Một user có thể thuộc nhiều team. Quyền hiệu lực cần được xem xét từ toàn bộ membership và các quyền trực tiếp được cấp, không chỉ một team đơn lẻ.

Team giúp quản lý quyền theo nhóm thay vì cấp riêng từng user. Khi nhân sự thay đổi vai trò, quản trị viên cập nhật membership của team để quyền liên quan được điều chỉnh nhất quán.

## 13. Quyền ở cấp organization và workspace

HCP Terraform có các quyền ở nhiều phạm vi. Cần phân biệt:

- **Organization permissions:** quyền quản lý tài nguyên và chức năng cấp tổ chức, chẳng hạn team, project, workspace hoặc variable sets tùy quyền được cấp.
- **Workspace permissions:** quyền truy cập vào một workspace cụ thể, ví dụ xem, plan, apply hoặc quản trị workspace.
- **Project-level organization:** nơi nhóm workspace theo phạm vi quản lý; quyền và khả năng áp dụng cụ thể phụ thuộc cấu hình sản phẩm/phiên bản.

Không cấp quyền organization admin chỉ vì một nhóm cần chạy apply ở một workspace. Hãy cấp workspace access phù hợp hoặc custom permissions khi tính năng hỗ trợ.

Ví dụ ma trận vai trò:

| Team | Phạm vi cần thiết | Quyền mục tiêu |
| --- | --- | --- |
| Platform admins | Organization | Quản trị cấu trúc, policy và workspace theo trách nhiệm |
| Network operators | Workspace network | Plan và apply thay đổi mạng được giao |
| Application developers | Workspace application development/staging | Xem, plan và phát triển cấu hình |
| Production approvers | Workspace production | Review/approve theo quy trình, không mặc nhiên có quyền sửa mọi thiết lập |
| Security auditors | Workspace và audit scope | Read-only khi có thể |

Tên quyền cụ thể và khả năng tách quyền có thể khác theo phiên bản, license và custom workspace permissions. Luôn xác minh quyền thực tế trong organization trước khi áp dụng ma trận.

## 14. Workspace access levels

HCP Terraform cung cấp các mức truy cập workspace tiêu chuẩn và có thể hỗ trợ custom permissions tùy phiên bản:

- **Read:** xem thông tin workspace và dữ liệu được phép đọc.
- **Plan:** có quyền đọc và xếp hàng/khởi chạy plan theo phạm vi được cấp.
- **Write:** có quyền rộng hơn để thực hiện các thao tác thay đổi, bao gồm apply theo policy.
- **Admin:** quản trị workspace và các thiết lập/quyền liên quan.
- **Custom:** kết hợp các quyền chi tiết khi tổ chức cần tách nhiệm vụ.

Đây là mô tả định hướng. Không suy ra quyền chi tiết chỉ từ tên role; hãy kiểm tra quyền được bật trong workspace, chính sách approval và quyền tổ chức đang áp dụng.

Một số nguyên tắc:

- Developer không cần quyền Admin để sửa HCL trong repository.
- Quyền VCS và quyền HCP Terraform là hai hệ thống khác nhau.
- Quyền apply workspace không đồng nghĩa có quyền quản lý cloud IAM.
- Người có quyền quản lý variable set có thể thay đổi input ảnh hưởng nhiều workspace; quyền này cần được xem xét riêng.

## 15. Quyền quản lý variable sets

Variable sets có thể ảnh hưởng tới nhiều workspace, do đó quyền tạo, sửa, xóa hoặc gán variable set có phạm vi tác động lớn hơn một thay đổi ở một workspace.

Hãy phân tách các trách nhiệm:

- Team platform quản lý variable sets dùng chung.
- Team service đề xuất giá trị riêng cho ứng dụng.
- Team security kiểm soát secret và phạm vi credential.
- Workspace operators vận hành run trong workspace được giao.
- Auditors xem lịch sử thay đổi và cấu hình theo quyền read-only.

Chỉ cấp quyền quản lý variable sets ở cấp organization cho team thực sự chịu trách nhiệm về dữ liệu dùng chung. Nếu một team chỉ cần dùng variables trong workspace, không nhất thiết cấp quyền sửa variable set nguồn.

Đặc biệt, quyền thay đổi một global variable set có thể tác động đến toàn bộ workspace được áp dụng. Trước khi lưu thay đổi, review danh sách phạm vi và đánh giá ảnh hưởng tới development, staging và production.

## 16. Tách quyền HCP Terraform và quyền cloud provider

Quyền truy cập HCP Terraform kiểm soát ai có thể xem workspace, thay đổi variables hoặc khởi chạy run. Quyền cloud provider kiểm soát Terraform runner được phép làm gì trên AWS, Azure, Google Cloud hoặc hệ thống khác.

Hai lớp quyền này độc lập:

| Lớp | Câu hỏi cần trả lời | Cơ chế ví dụ |
| --- | --- | --- |
| HCP Terraform | Ai được sửa variables, queue plan hoặc apply? | Teams, workspace permissions, organization permissions |
| Cloud provider | Run được phép tạo/xóa tài nguyên nào? | IAM role, service principal, workload identity, cloud policy |
| Repository/VCS | Ai được thay đổi HCL và workflow? | Branch protection, CODEOWNERS, review rules |
| CI runner | Job nào được truy cập credential và artifact? | Runner isolation, secret scope, OIDC trust |

Một user có quyền Write ở workspace nhưng provider identity chỉ có quyền đọc sẽ không thể thực hiện apply thành công. Ngược lại, một pipeline có cloud admin credential nhưng không được phép vào workspace vẫn không nên có đường triển khai ngoài kiểm soát.

## 17. Mô hình team và variable set theo môi trường

Ví dụ tổ chức một nền tảng có ba môi trường:

```mermaid
flowchart TD
    O[Organization] --> G[Global variable set: non-secret baseline]
    O --> P1[Project: Development]
    O --> P2[Project: Production]
    P1 --> W1[Workspace: network-dev]
    P1 --> W2[Workspace: app-dev]
    P2 --> W3[Workspace: network-prod]
    P2 --> W4[Workspace: app-prod]
    G --> W1
    G --> W2
    G --> W3
    G --> W4
    P1 --> V1[Project variable set: dev defaults]
    P2 --> V2[Project variable set: prod defaults]
    V1 --> W1
    V1 --> W2
    V2 --> W3
    V2 --> W4
```

Quy tắc tổ chức:

- Global set chỉ chứa baseline thực sự dùng chung và không bí mật.
- Project set chứa cấu hình theo project/environment.
- Workspace variables chứa giá trị riêng của service hoặc state.
- Secret production chỉ áp dụng cho workspace production cần sử dụng.
- Team platform quản lý global/project sets theo phạm vi được giao.
- Team ứng dụng chỉ có workspace permissions cần thiết.
- Team security review secret scope và quyền quản trị variable set.

## 18. Quy trình tạo workspace và cấp variables

Một quy trình onboarding workspace có thể gồm:

1. Xác định owner, project, môi trường và backend/state identity.
2. Tạo workspace hoặc liên kết workspace với VCS repository.
3. Gán team access theo vai trò vận hành.
4. Áp dụng variable sets phù hợp với project/workspace.
5. Tạo workspace variables riêng cho service.
6. Đánh dấu Sensitive cho giá trị cần che và xác minh không ghi secret vào VCS.
7. Cấu hình cloud identity, ưu tiên workload identity/dynamic credentials.
8. Kiểm tra precedence và loại biến bằng một plan an toàn.
9. Review quyền team, quyền provider và policy trước lần apply đầu tiên.
10. Ghi nhận owner và quy trình rotation/incident response.

Không cấp apply cho mọi thành viên chỉ để họ có thể xem kết quả plan. Dùng quyền nhỏ nhất phù hợp với nhiệm vụ của từng team.

## 19. Quản lý secrets và rotation

Nếu variable set chứa credential:

- Đánh dấu Sensitive.
- Chỉ áp dụng vào workspace cần credential.
- Giới hạn team có quyền chỉnh sửa set.
- Dùng credential riêng cho từng môi trường hoặc workload.
- Đặt thời hạn, rotation và quy trình thu hồi.
- Theo dõi thay đổi variable set qua audit log hoặc cơ chế audit của tổ chức.
- Không đưa giá trị secret vào output, debug log hoặc commit.

Khi rotate:

1. Tạo credential mới hoặc cấu hình workload identity mới.
2. Cập nhật secret ở nguồn được quản lý.
3. Xác minh workspace/run nhận được credential mới.
4. Chạy plan hoặc kiểm tra kết nối phù hợp.
5. Thu hồi credential cũ sau khi xác nhận chuyển đổi.
6. Kiểm tra log và audit để phát hiện lần sử dụng ngoài dự kiến.

Không thay đổi secret production trên một variable set global nếu set đó còn được workspace không liên quan sử dụng. Hãy tách phạm vi trước khi rotation khi cần.

## 20. Audit và kiểm soát thay đổi

Variables có thể thay đổi hành vi triển khai mà không cần sửa HCL. Vì vậy, thay đổi variable set hoặc workspace variable cũng cần quy trình review tương đương thay đổi mã nguồn có tác động.

Nên ghi nhận:

- Ai tạo, sửa, gán hoặc xóa variable set.
- Variable set áp dụng cho workspace/project nào.
- Ai sửa workspace variables.
- Thời gian thay đổi và lý do.
- Run nào sử dụng cấu hình sau thay đổi.
- Người phê duyệt nếu quy trình yêu cầu.

Không ghi giá trị secret vào ticket hoặc audit note. Ghi tên key, phạm vi và lý do thay đổi; để hệ thống quản lý secret giữ giá trị.

Trước khi thay đổi variable set dùng chung, review danh sách workspace nhận set và đánh giá khả năng làm đổi plan trên nhiều môi trường. Nên dùng change window hoặc rollout theo nhóm workspace khi phạm vi tác động lớn.

## 21. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `var.environment` không có giá trị | Tạo environment variable `environment` thay vì Terraform variable hoặc `TF_VAR_environment` | Chọn đúng category và key. |
| List/map bị coi là string | Chưa bật HCL cho Terraform variable | Cấu hình giá trị HCL đúng kiểu và kiểm tra type constraint. |
| Workspace nhận sai giá trị | Variable set trùng key hoặc precedence không như dự kiến | Xác định nguồn sở hữu, kiểm tra priority và bỏ cấu hình trùng. |
| Workspace không nhận variable set | Set chưa được gán đúng scope hoặc workspace nằm ngoài project | Kiểm tra phạm vi áp dụng và membership workspace. |
| Development nhận secret production | Variable set secret có phạm vi quá rộng | Thu hẹp scope, rotate nếu đã lộ và review lại quyền. |
| User sửa được variable set ngoài trách nhiệm | Team có quyền organization quá rộng | Tách quyền quản lý variable set và workspace access. |
| Plan không dùng credential mong muốn | Environment variable/provider auth sai hoặc identity mapping chưa đúng | Kiểm tra run environment, workload identity và provider configuration. |
| Sensitive value xuất hiện trong log/state | Sensitive chỉ che hiển thị, không xóa dữ liệu runtime/state | Bảo vệ state/plan/log và loại bỏ nguồn log không an toàn. |
| Workspace operator không apply được | Provider identity thiếu cloud permission hoặc team thiếu workspace permission | Kiểm tra hai lớp quyền độc lập. |
| Variable set thay đổi nhiều workspace cùng lúc | Set global/project có phạm vi rộng | Chia set, rollout có kiểm soát và review plan từng phạm vi. |

## 22. Checklist thiết kế quyền và variables

Trước khi đưa workspace vào vận hành, xác nhận:

- Terraform variables và environment variables được phân loại đúng.
- Mỗi key có nguồn sở hữu rõ ràng.
- Variable sets chỉ áp dụng tới workspace/project cần thiết.
- Không có key trùng lặp ngoài chủ đích.
- Priority variable set chỉ được dùng khi có yêu cầu rõ.
- Giá trị nhạy cảm được đánh dấu Sensitive và bảo vệ ở runtime/state/plan.
- Secret production không được phân phối tới workspace development.
- Team access theo least privilege.
- Quyền quản lý variable sets tách khỏi quyền queue/apply khi có thể.
- Quyền HCP Terraform không bị nhầm với quyền cloud provider.
- Có quy trình rotation, revoke và audit.
- Thay đổi variable set diện rộng có review và rollout phù hợp.

## 23. Bài thực hành

Thiết kế hai workspace `app-development` và `app-production` trong một organization giả lập. Mục tiêu là xác định biến dùng chung, biến theo môi trường, secret và quyền của các team.

Terraform configuration minh họa:

```hcl
variable "environment" {
  type = string
}

variable "region" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "database_password" {
  type      = string
  sensitive = true
}

resource "terraform_data" "deployment" {
  input = {
    environment  = var.environment
    region       = var.region
    instance_type = var.instance_type
  }
}
```

Thiết kế variable sets:

| Set | Phạm vi | Variables |
| --- | --- | --- |
| `org-baseline` | Global | `organization_name` hoặc tag không bí mật |
| `app-development` | Workspace development hoặc project development | `environment`, `region`, `instance_type` |
| `app-production` | Workspace production hoặc project production | `environment`, `region`, `instance_type` |
| `production-secrets` | Chỉ workspace production cần secret | `database_password` (Sensitive) |

Thiết kế team:

| Team | Quyền mục tiêu |
| --- | --- |
| `platform-admins` | Quản trị organization và variable sets dùng chung |
| `app-developers` | Read/Plan hoặc quyền phù hợp trên development; không quản lý production secrets |
| `production-operators` | Quyền vận hành workspace production theo approval policy |
| `security-auditors` | Read-only và audit trong phạm vi được giao |

Thực hiện:

1. Phân loại từng biến thành Terraform variable hoặc environment variable.
2. Xác định biến nào thuộc global, project hoặc workspace scope.
3. Chỉ ra biến nào cần Sensitive và giải thích vì sao.
4. Vẽ sơ đồ team-to-workspace và team-to-variable-set.
5. Xác định team nào có quyền tạo/sửa variable set và team nào chỉ được chạy plan.
6. Mô tả cách kiểm tra precedence khi workspace variable và variable set có cùng key.
7. Thiết kế quy trình rotate `database_password` mà không đưa giá trị vào Git hoặc log.
8. Xác định cách cấp cloud credentials bằng workload identity nếu nền tảng/provider hỗ trợ.
9. Lập checklist review trước khi gán variable set production.
10. Mô tả audit evidence cần lưu khi thay đổi một variable set dùng chung.

Lab dùng `terraform_data` để tập trung vào cấu hình biến, không cần tạo tài nguyên cloud. Có thể trình bày kết quả bằng sơ đồ và bảng quyền nếu không có organization HCP Terraform thử nghiệm.

## Tự kiểm tra

- Terraform variable khác environment variable như thế nào?
- Vì sao key `environment` trong Environment category không tự trở thành `var.environment`?
- Variable set giúp giảm cấu hình lặp lại ra sao?
- Khi nào nên dùng global, project hoặc workspace scope?
- Vì sao cần tránh cùng một key xuất hiện trong nhiều nguồn biến?
- Priority variable set giải quyết trường hợp nào?
- Sensitive che giá trị ở đâu và không bảo vệ điều gì?
- Workspace access khác organization permissions như thế nào?
- Vì sao quyền quản lý variable sets cần được xem xét riêng?
- Quyền HCP Terraform và quyền cloud provider độc lập ra sao?
- Làm thế nào để ngăn workspace development nhận secret production?
- Cần audit và rotation những gì khi thay đổi credential?

## Tài liệu tham khảo

- HCP Terraform variables: https://developer.hashicorp.com/terraform/cloud-docs/workspaces/variables
- HCP Terraform variable sets: https://developer.hashicorp.com/terraform/cloud-docs/workspaces/variables/variable-sets
- HCP Terraform teams and permissions: https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/permissions
- HCP Terraform workspace access: https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings/access
