# Tách backend, state và quyền thực thi giữa development, staging, production

Một hệ thống thường có nhiều môi trường như development, staging và production. Mỗi môi trường có dữ liệu, mức độ quan trọng, người dùng và quyền vận hành khác nhau. Nếu các môi trường dùng chung state hoặc cùng một danh tính triển khai có quyền rộng, một thao tác nhầm workspace hoặc một pipeline sai cấu hình có thể thay đổi nhầm hạ tầng production.

Terraform cho phép tách môi trường bằng root module, backend, state, workspace, biến đầu vào và provider credentials. Tuy nhiên, các cơ chế này không tạo ra mức cô lập giống nhau. Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học cần biết cách đặt ranh giới state, cấp quyền theo môi trường và tổ chức quy trình promotion để cùng một phiên bản cấu hình có thể đi qua development, staging rồi production một cách có kiểm soát.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vì sao development, staging và production cần state độc lập.
- Thiết kế backend và state key riêng cho từng môi trường.
- Phân biệt Terraform CLI workspaces với các workspace trong HCP Terraform.
- Tách backend credentials khỏi provider credentials.
- Cấp cloud identity và quyền thực thi tối thiểu theo môi trường.
- Tổ chức pipeline promotion, review plan và phê duyệt production.
- Di chuyển state hiện có sang backend riêng một cách an toàn.
- Nhận diện các lỗi thường gặp khi chọn nhầm môi trường hoặc dùng chung quyền truy cập.

## 1. Vì sao cần tách môi trường?

Development thường phục vụ thử nghiệm và thay đổi nhanh. Staging mô phỏng cấu hình production để kiểm tra tích hợp và quy trình phát hành. Production phục vụ người dùng thật, chứa dữ liệu quan trọng và yêu cầu kiểm soát thay đổi chặt chẽ.

Ba môi trường có thể dùng cùng một module Terraform, nhưng không nên mặc định dùng chung state hoặc cùng quyền triển khai.

| Khía cạnh | Development | Staging | Production |
| --- | --- | --- | --- |
| Mục tiêu | Phát triển, thử nghiệm | Kiểm thử trước phát hành | Phục vụ người dùng thật |
| Dữ liệu | Dữ liệu giả hoặc đã khử định danh | Bộ dữ liệu kiểm thử gần thực tế | Dữ liệu vận hành được bảo vệ |
| Thay đổi | Thường xuyên, linh hoạt | Theo đợt kiểm thử/phát hành | Có review và phê duyệt |
| Quyền triển khai | Nhóm phát triển | Nhóm phát hành/QA và CI | CI/CD được kiểm soát, người có thẩm quyền phê duyệt |
| Hậu quả khi thao tác sai | Có thể tái tạo | Ảnh hưởng kiểm thử và lịch phát hành | Gián đoạn dịch vụ, mất dữ liệu hoặc vi phạm chính sách |

Tách môi trường giúp giảm phạm vi ảnh hưởng khi có lỗi, ngăn credential development truy cập production và cho phép review kế hoạch thay đổi theo mức độ rủi ro.

## 2. Phân biệt cấu hình, backend, state và quyền thực thi

Để cô lập môi trường, cần hiểu bốn lớp khác nhau:

- **Cấu hình Terraform:** HCL, module, biến và output mô tả hạ tầng mong muốn.
- **Backend:** nơi lưu state và cơ chế phối hợp truy cập state.
- **State:** dữ liệu Terraform dùng để liên kết resource address với tài nguyên thực tế của một môi trường.
- **Quyền thực thi:** danh tính và quyền mà Terraform dùng để đọc/tạo/sửa/xóa tài nguyên ở cloud hoặc nền tảng đích.

Backend credentials và provider credentials có mục đích riêng. Backend được truy cập trong giai đoạn khởi tạo để đọc/ghi state; provider được dùng để gọi API quản lý resource. Một pipeline có thể có quyền đọc state nhưng không có quyền sửa cloud, hoặc có quyền triển khai development nhưng không được đọc state production.

```mermaid
flowchart TD
    A[Git commit / Terraform configuration] --> B[Pipeline development]
    A --> C[Pipeline staging]
    A --> D[Pipeline production]
    B --> E[Backend + state dev]
    C --> F[Backend + state staging]
    D --> G[Backend + state production]
    B --> H[Cloud role dev]
    C --> I[Cloud role staging]
    D --> J[Cloud role production]
```

Mỗi pipeline dùng cùng phiên bản source đã được chọn nhưng kết nối tới backend, state và cloud identity phù hợp với môi trường đích.

## 3. Nguyên tắc thiết kế ranh giới môi trường

Một thiết kế có kiểm soát nên áp dụng các nguyên tắc sau:

1. Mỗi môi trường có state riêng và không ghi chung một state file.
2. Backend key/path hoặc workspace state location được xác định rõ theo môi trường.
3. Quyền đọc/ghi backend được giới hạn theo nhóm hoặc pipeline cần dùng.
4. Provider dùng cloud identity riêng cho development, staging và production.
5. Production có tài khoản, subscription hoặc project riêng khi nền tảng và mô hình tổ chức cho phép.
6. Pipeline xác định môi trường từ cấu hình được kiểm soát, không dựa vào một chuỗi nhập tùy ý.
7. Plan được tạo và review riêng cho từng môi trường.
8. Saved plan chỉ được apply vào đúng môi trường và state đã dùng để tạo plan đó.
9. State, plan và credentials được bảo vệ như dữ liệu nhạy cảm.
10. Mọi thao tác apply production cần có audit trail và cơ chế phê duyệt phù hợp.

Tên workspace hoặc biến `environment = "prod"` tự nó không phải ranh giới bảo mật. Ranh giới bảo mật phải được thực thi bằng quyền backend, cloud IAM, account separation và chính sách CI/CD.

## 4. Chiến lược tổ chức root module

Có nhiều cách tổ chức mã nguồn. Một cách dễ kiểm soát là dùng các root module riêng theo môi trường và tái sử dụng child module chung:

```text
terraform/
├── modules/
│   ├── network/
│   └── application/
└── environments/
    ├── development/
    │   ├── main.tf
    │   ├── backend.tf
    │   ├── backend.hcl
    │   └── terraform.tfvars
    ├── staging/
    │   ├── main.tf
    │   ├── backend.tf
    │   ├── backend.hcl
    │   └── terraform.tfvars
    └── production/
        ├── main.tf
        ├── backend.tf
        ├── backend.hcl
        └── terraform.tfvars
```

Mỗi thư mục môi trường là một root module độc lập. Các root module có thể gọi cùng child module bằng local path hoặc module source đã ghim phiên bản.

Ví dụ trong `environments/development/main.tf`:

```hcl
module "application" {
  source = "../../modules/application"

  environment = "development"
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

Staging và production gọi cùng module nhưng truyền giá trị khác nhau. Thay đổi module dùng chung cần được review vì có thể ảnh hưởng cả ba môi trường.

Ưu điểm của root module riêng:

- Backend config và state location rõ ràng.
- Có thể cấp quyền đọc/ghi backend theo thư mục hoặc pipeline.
- Dễ gắn biến và cloud identity riêng cho từng môi trường.
- Production có thể có quy trình review và lịch triển khai khác.
- Tránh phụ thuộc vào việc người vận hành nhớ chọn đúng CLI workspace.

Đổi lại, cần giữ các root module đồng bộ về module version, provider constraints và cấu trúc biến. Có thể giảm lặp bằng child module và template/repository convention, nhưng mỗi root module vẫn phải có state riêng.

## 5. Tách backend và state key

Remote backend thường dùng một state object/key cho mỗi môi trường. Ví dụ S3 backend có thể dùng cùng bucket nhưng các key riêng:

| Môi trường | State key minh họa |
| --- | --- |
| Development | `terraform/development/terraform.tfstate` |
| Staging | `terraform/staging/terraform.tfstate` |
| Production | `terraform/production/terraform.tfstate` |

Với root module riêng, backend block có thể khai báo backend nhưng để thông số môi trường trong file cấu hình backend được truyền lúc init.

Trong `backend.tf`:

```hcl
terraform {
  backend "s3" {}
}
```

Trong `backend.hcl` của development:

```hcl
bucket       = "company-terraform-state"
key          = "terraform/development/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Khởi tạo trong đúng thư mục root module:

```bash
cd environments/development
terraform init -backend-config=backend.hcl
```

Staging và production dùng backend config riêng, trong đó `key` phải khác. Backend config file không phải nơi lưu access key hoặc secret. Hãy dùng role, profile hoặc danh tính workload do môi trường chạy cấp.

### Cùng bucket hay tách bucket/account?

Các key khác nhau trong một bucket có thể tạo state độc lập, nhưng vẫn chia sẻ một số ranh giới quản trị như bucket policy, encryption key và quyền quản lý bucket. Với production quan trọng, có thể dùng bucket hoặc tài khoản lưu state riêng để giảm phạm vi ảnh hưởng và giới hạn quyền truy cập mạnh hơn.

Nếu dùng chung bucket, policy cần giới hạn object path và lock file theo môi trường. Không cấp quyền wildcard cho toàn bộ prefix production cho runner development.

## 6. Backend credentials khác provider credentials

Terraform khởi tạo backend trước khi thực hiện các thao tác provider. Vì vậy, quyền truy cập backend không tự động kế thừa từ provider block.

Ví dụ provider AWS dùng role triển khai theo môi trường:

```hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  type = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Development có thể nhận role `TerraformDevelopmentRole`, staging nhận `TerraformStagingRole`, production nhận `TerraformProductionRole`. Provider config và biến đầu vào được cấp bởi pipeline môi trường tương ứng.

Backend S3 trong ví dụ trước cần danh tính có quyền truy cập bucket và object state. Provider AWS cần danh tính có quyền quản lý tài nguyên đích. Hai quyền này có thể thuộc hai account khác nhau và phải được cấp độc lập.

Không nhúng credentials vào HCL, `backend.hcl`, `terraform.tfvars` hoặc Git. Ưu tiên OIDC/workload identity, role assumption và short-lived credentials. Nếu phải dùng token tĩnh, lưu trong secret manager và giới hạn phạm vi.

## 7. Cấp quyền thực thi riêng theo môi trường

Mỗi môi trường nên có role/service principal riêng với quyền tối thiểu cần thiết.

| Quyền | Development | Staging | Production |
| --- | --- | --- | --- |
| Đọc state | Nhóm phát triển và CI dev | CI staging, nhóm phát hành được phép | CI production và người được ủy quyền |
| Ghi state | CI dev và operator được phép | CI staging sau review | CI production sau approval |
| Tạo/sửa tài nguyên | Trong phạm vi dev account/project | Trong phạm vi staging | Role riêng, policy chặt và audit |
| Xóa tài nguyên | Theo chính sách lab/dev | Có review | Hạn chế và có phê duyệt rõ ràng |
| Truy cập secret | Secret dev | Secret staging | Secret production, phạm vi tối thiểu |

Quyền đọc state cũng cần được bảo vệ vì state có thể chứa password, endpoint nội bộ, ID, thông tin cấu hình và các giá trị nhạy cảm. Không chỉ giới hạn quyền ghi.

Với cloud account separation, runner development không nên có quyền assume role production. Production role chỉ tin cậy pipeline identity cụ thể và có thể yêu cầu approval, protected branch hoặc environment protection từ CI/CD.

## 8. Biến đầu vào và provider theo môi trường

Mỗi root module có thể dùng biến đầu vào khác nhau:

`terraform.tfvars` của development:

```hcl
aws_region           = "ap-southeast-1"
deployment_role_arn  = "arn:aws:iam::111111111111:role/TerraformDevelopmentRole"
instance_type        = "t3.small"
subnet_id            = "subnet-dev-example"
```

`terraform.tfvars` của production:

```hcl
aws_region           = "ap-southeast-1"
deployment_role_arn  = "arn:aws:iam::333333333333:role/TerraformProductionRole"
instance_type        = "m7i.large"
subnet_id            = "subnet-prod-example"
```

Các ID và ARN trên chỉ minh họa định dạng. Không đặt password, token hoặc private key trong tfvars được commit. Với dữ liệu nhạy cảm, dùng cơ chế secret injection và đánh dấu variable `sensitive = true` khi phù hợp; vẫn phải bảo vệ state và plan vì sensitive không mã hóa dữ liệu.

Provider configuration nên được đặt ở root module. Child module khai báo `required_providers` và nhận provider configuration từ caller khi cần. Điều này giúp root module kiểm soát account, region và role cho từng môi trường.

## 9. Phân biệt CLI workspaces với HCP Terraform workspaces

Từ “workspace” được dùng cho hai khái niệm khác nhau:

- **Terraform CLI workspace:** nhiều state riêng cho cùng một cấu hình và cùng backend configuration của một working directory.
- **HCP Terraform workspace:** một đơn vị quản lý riêng trong HCP Terraform/Terraform Enterprise, có state, variables, runs, permissions và các thiết lập workspace tương ứng.

Không nên đánh đồng hai khái niệm này. HCP Terraform workspace có thể là ranh giới quản trị mạnh hơn nhờ quyền, variable sets và run controls của dịch vụ. CLI workspace chủ yếu giúp tách state logic cho cùng một cấu hình.

## 10. Khi nào dùng Terraform CLI workspaces?

CLI workspace hữu ích khi nhiều instance của cùng cấu hình cần state riêng nhưng dùng cùng backend configuration và mô hình quyền thực thi tương tự.

Các lệnh cơ bản:

```bash
terraform workspace list
terraform workspace show
terraform workspace new development
terraform workspace select development
```

Có thể dùng tên workspace để chọn một số giá trị cấu hình:

```hcl
locals {
  environment = terraform.workspace
}
```

Backend hỗ trợ workspace sẽ lưu state của từng workspace ở vị trí riêng theo quy ước backend. Với S3 backend, workspace không mặc định thường được đặt dưới `workspace_key_prefix` cùng tên workspace và key đã cấu hình.

CLI workspace có các giới hạn quan trọng:

- Các workspace dùng chung backend configuration.
- Người có quyền truy cập backend có thể có khả năng truy cập nhiều workspace state.
- Workspace không tự cấp cloud role hoặc giới hạn quyền provider.
- Một người có thể chọn nhầm workspace nếu pipeline không kiểm tra context.
- Workspace không phải security boundary độc lập.

Vì vậy, không nên chỉ tạo các CLI workspace tên `development`, `staging`, `production` rồi xem đó là đủ để cô lập production. Nếu môi trường cần backend, account, credentials hoặc quyền khác nhau, dùng root module/backend/pipeline riêng hoặc mô hình HCP Terraform workspace với quyền tách biệt.

## 11. Dùng HCP Terraform workspace cho môi trường riêng

Với HCP Terraform, có thể tạo workspace riêng cho từng môi trường, ví dụ:

```text
application-development
application-staging
application-production
```

Mỗi workspace có thể có:

- State riêng và lịch sử state riêng.
- Variables và variable sets riêng.
- VCS connection hoặc execution mode theo chính sách.
- Quyền truy cập theo team/project.
- Run triggers, queue và policy checks.
- Approval hoặc quy trình áp dụng riêng tùy cấu hình tổ chức.

Các workspace có thể dùng cùng repository hoặc cùng module source nhưng chạy với biến và credentials khác nhau. Cần cấu hình quyền và workspace variables cẩn thận; chỉ đặt tên workspace khác nhau chưa đủ nếu team hoặc token có quyền rộng trên toàn organization.

## 12. Promotion từ development sang staging và production

Promotion nên đưa cùng một phiên bản source qua các môi trường, trong khi mỗi môi trường có state, biến và cloud identity riêng.

Một luồng triển khai minh họa:

```mermaid
flowchart TD
    A[Commit đã review] --> B[Plan development]
    B --> C[Apply development]
    C --> D[Test và xác nhận]
    D --> E[Plan staging]
    E --> F[Review và apply staging]
    F --> G[Integration/acceptance tests]
    G --> H[Plan production]
    H --> I[Approval production]
    I --> J[Apply production]
    J --> K[Health checks và audit]
```

Các nguyên tắc:

1. Dùng commit hoặc artifact source đã xác định rõ để triển khai qua các môi trường.
2. Tạo plan riêng trong từng môi trường vì state, variables và provider credentials khác nhau.
3. Review plan staging trước khi promotion sang production.
4. Production plan cần được review riêng; không tái sử dụng saved plan development hoặc staging.
5. Apply đúng saved plan production đã được phê duyệt, trong đúng root module, backend và workspace.
6. Sau apply, chạy health check và kiểm tra drift/observability theo quy trình.

Không sao chép state development sang staging hoặc production để “promote” hạ tầng. State đại diện cho resource instance của một môi trường cụ thể. Cũng không dùng saved plan được tạo ở development để apply production vì plan gắn với state, cấu hình và đầu vào của môi trường tạo ra nó.

## 13. Pipeline phải xác minh môi trường trước khi chạy

Pipeline nên xác định môi trường bằng cấu hình đã được kiểm soát và xác minh các giá trị quan trọng trước `terraform init`, `plan` và `apply`.

Một checklist trước plan:

- Root module directory đúng môi trường.
- Backend config và state key đúng môi trường.
- Workspace đúng nếu dùng workspace.
- Cloud account/subscription/project đúng.
- Provider role/service principal đúng.
- Variable file và secret scope đúng.
- Commit/module version đúng phiên bản đã được review.
- Locking/concurrency được bật và không có run khác đang ghi cùng state.

Một bước xác minh bổ sung có thể gọi API identity của cloud hoặc dùng data source identity để kiểm tra account ID. Nếu account ID không khớp allowlist của môi trường, pipeline cần dừng trước apply.

Không dựa vào tên thư mục hoặc biến `environment` đơn lẻ để chứng minh đang ở production. Hãy đối chiếu backend state location và danh tính cloud thực tế.

## 14. State locking và concurrency theo môi trường

Mỗi state riêng có phạm vi lock riêng. Điều này cho phép development và staging triển khai song song nếu chúng không chia sẻ state, nhưng hai job cùng ghi state production vẫn phải được tuần tự hóa.

Thực hành phù hợp:

- Bật locking theo khả năng backend.
- Tạo concurrency group trong CI/CD theo môi trường và state key.
- Không cho hai apply production chạy đồng thời.
- Có thời gian chờ hợp lý với `-lock-timeout`.
- Không dùng `-lock=false` để né lock contention.
- Chỉ force-unlock khi đã xác minh tiến trình giữ khóa không còn hoạt động.
- Lưu audit log cho các lần apply và thay đổi state.

Tách state không có nghĩa mọi thao tác đều có thể chạy song song: các môi trường vẫn có thể dùng chung API quota, account-level resource hoặc dependency bên ngoài. Cần tính đến giới hạn của nền tảng và các tài nguyên dùng chung.

## 15. Chia sẻ thông tin giữa các môi trường

Đôi khi staging cần biết endpoint của một dịch vụ dùng chung hoặc production cần đọc thông tin của một nền tảng trung tâm. Không nên chia sẻ state toàn bộ chỉ để lấy một giá trị.

Một số lựa chọn:

- Dùng output đã công bố qua service catalog hoặc hệ thống cấu hình được quản lý.
- Truyền giá trị qua pipeline artifact có quyền truy cập giới hạn.
- Dùng data source truy vấn API/service discovery khi phù hợp.
- Nếu dùng `terraform_remote_state`, chỉ cấp quyền backend tối thiểu cần thiết và hiểu rằng quyền đọc state có thể cho phép truy cập nhiều dữ liệu hơn output được tiêu thụ.

Tránh dependency vòng giữa state của các môi trường. Nếu development cần output từ production và production lại phụ thuộc state development, thiết kế promotion sẽ khó dự đoán và phục hồi. Tách nền tảng dùng chung thành state riêng có vòng đời rõ ràng nếu thực sự cần.

## 16. Di chuyển từ state dùng chung sang state riêng

Nếu hệ thống hiện tại đang dùng chung state hoặc backend key cho nhiều môi trường, cần lập kế hoạch tách trước khi sửa cấu hình.

Quy trình tổng quát:

1. Dừng các pipeline và operator có thể ghi state liên quan.
2. Xác định resource nào thuộc development, staging và production.
3. Kiểm tra state hiện tại, backup và xác nhận mapping resource address/ID.
4. Tạo backend/key riêng cho từng môi trường và cấu hình quyền truy cập.
5. Quyết định state nào sẽ tiếp tục quản lý resource hiện tại; không chia một state thành nhiều state bằng cách copy file một cách mù quáng.
6. Dùng quy trình import hoặc state move có kiểm soát để gán resource vào đúng state đích.
7. Chạy plan riêng cho từng môi trường và kiểm tra mọi create/destroy/replacement.
8. Review và apply theo thứ tự đã thống nhất.
9. Xác nhận state cũ không còn được pipeline sử dụng và quyền truy cập cũ được thu hồi.

Khi chỉ đổi backend nhưng vẫn giữ nguyên một state logic trong cùng root module, `terraform init -migrate-state` có thể chuyển state sang backend mới. `terraform init -reconfigure` dùng khi muốn khởi tạo lại backend configuration mà không di chuyển state. Hai tùy chọn có mục đích khác nhau; phải backup và đọc thông báo Terraform trước khi xác nhận migration.

Nếu cần tách một state thành nhiều state theo môi trường, `-migrate-state` không tự phân loại resource theo môi trường. Cần thiết kế mapping, import hoặc thao tác state phù hợp cho từng nhóm resource.

## 17. Drift và kiểm tra định kỳ theo môi trường

Mỗi môi trường có state và lịch sử thay đổi riêng, vì vậy cần theo dõi drift riêng. Một thay đổi hợp lệ trong development có thể là sai lệch nghiêm trọng ở production.

Quy trình phát hiện drift:

1. Chạy plan định kỳ trong đúng root module/backend/workspace.
2. Xác định resource và thuộc tính bị thay đổi bên ngoài.
3. Kiểm tra audit log, cloud activity log và controller.
4. Quyết định cập nhật HCL, chấp nhận thay đổi có chủ đích hoặc khôi phục trạng thái mong muốn.
5. Review plan trước khi apply.

Không dùng một state chung để kiểm tra drift cho nhiều môi trường. Cũng không áp dụng tự động mọi plan có drift production nếu chưa có chính sách xử lý và phê duyệt phù hợp.

## 18. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Development plan hiển thị resource production | Chọn nhầm backend key, workspace hoặc root module | Dừng trước apply; xác minh state location và cloud identity. |
| Hai môi trường ghi đè state nhau | Dùng chung backend key hoặc state path | Tách state key và kiểm tra backend configuration. |
| Runner dev có thể thay đổi production | Dùng chung role hoặc trust policy quá rộng | Tách cloud role/account và giới hạn assume role. |
| Workspace đúng tên nhưng sai account | CLI workspace không tự đổi provider credentials | Xác minh cloud identity qua API/data source và policy. |
| `terraform init` kết nối sai state | Backend config hoặc working directory sai | Kiểm tra root module và backend config trước init. |
| Saved plan bị từ chối khi apply | State/configuration đã thay đổi hoặc plan thuộc môi trường khác | Tạo plan mới trong đúng môi trường và review lại. |
| Production thay đổi không có approval | Pipeline thiếu protected environment hoặc approval gate | Bổ sung kiểm soát CI/CD và audit. |
| Không thể đọc remote state | Backend role thiếu quyền hoặc key sai | Kiểm tra quyền đọc object, lock metadata và state key. |
| Tách state bằng cách copy file gây trùng resource | Cùng một resource xuất hiện trong nhiều state | Xác định owner duy nhất, dùng import/state migration có kế hoạch. |
| Nghĩ sensitive variable đã được mã hóa | `sensitive` chỉ che một số đầu ra CLI | Bảo vệ state, plan và secret store độc lập. |

## 19. Bài thực hành

Mục tiêu là thiết kế ba root module riêng cho development, staging và production. Có thể dùng `terraform_data` để thực hành mà không cần tài khoản cloud.

Tạo cấu trúc:

```text
environment-lab/
├── modules/
│   └── service/
│       └── main.tf
└── environments/
    ├── development/
    │   ├── main.tf
    │   └── terraform.tfvars
    ├── staging/
    │   ├── main.tf
    │   └── terraform.tfvars
    └── production/
        ├── main.tf
        └── terraform.tfvars
```

Module dùng chung trong `modules/service/main.tf`:

```hcl
variable "environment" {
  type = string
}

variable "service_name" {
  type = string
}

resource "terraform_data" "service" {
  input = {
    environment = var.environment
    name        = var.service_name
  }
}

output "service_info" {
  value = terraform_data.service.output
}
```

Trong mỗi root module, gọi cùng module với giá trị môi trường tương ứng:

```hcl
variable "environment" {
  type = string
}

variable "service_name" {
  type = string
}

module "service" {
  source = "../../modules/service"

  environment = var.environment
  service_name = var.service_name
}

output "service_info" {
  value = module.service.service_info
}
```

Thực hiện:

1. Tạo `terraform.tfvars` riêng cho từng root module với environment và service name phù hợp.
2. Chạy `terraform init`, `terraform validate` và `terraform plan` riêng trong từng thư mục.
3. Apply trong từng thư mục lab, sau đó dùng `terraform state list` để xác nhận mỗi root module có state riêng.
4. Thay đổi input development và xác nhận state staging/production không thay đổi.
5. Mô tả cách cấu hình remote backend với key riêng cho từng môi trường.
6. Mô tả ba provider role khác nhau và quyền backend cần có cho từng pipeline.
7. Viết flow promotion: cùng commit source, plan riêng, test staging và approval production.
8. Giải thích vì sao không dùng saved plan development để apply production.
9. Dùng `terraform destroy` trong từng thư mục lab để dọn tài nguyên thử nghiệm.

Trong báo cáo, lập bảng backend key, state location, provider identity, người có quyền apply và approval requirement cho từng môi trường.

## Tự kiểm tra

- Vì sao development, staging và production cần state độc lập?
- Backend credentials khác provider credentials như thế nào?
- Tên workspace có tự tạo ranh giới bảo mật không?
- Khi nào CLI workspace phù hợp và khi nào cần root module/backend riêng?
- HCP Terraform workspace khác CLI workspace ở những điểm nào?
- Vì sao mỗi môi trường phải tạo plan riêng?
- Pipeline nên xác minh account, role, backend và workspace trước apply ra sao?
- `terraform init -migrate-state` khác `terraform init -reconfigure` như thế nào?
- Vì sao không nên sao chép state development sang production?
- Cần những lớp kiểm soát nào trước khi apply production?
