# Phân biệt môi trường ứng dụng với workspace của Terraform CLI

## Environment và workspace không phải cùng một khái niệm

Trong vận hành hạ tầng, **môi trường ứng dụng (environment)** thường mô tả một phạm vi triển khai có mục đích và chính sách riêng, chẳng hạn `dev`, `staging` hoặc `production`. Mỗi môi trường có thể có tài khoản cloud, mạng, dữ liệu, cấu hình, quyền truy cập, lịch phát hành và yêu cầu bảo vệ khác nhau.

**Terraform CLI workspace** là một cơ chế của Terraform để duy trì nhiều state độc lập từ cùng một thư mục cấu hình và cùng một backend hỗ trợ workspace. Khi chuyển workspace, Terraform đọc một state khác nhưng vẫn dùng cùng mã HCL trong working directory. Workspace giúp một cấu hình tạo nhiều bản state; bản thân nó không định nghĩa đầy đủ một môi trường ứng dụng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cần phân biệt hai khái niệm để chọn đúng ranh giới triển khai. Một workspace có thể đại diện cho một môi trường trong một số trường hợp đơn giản, nhưng việc đổi workspace không tự tạo tài khoản cloud riêng, credential riêng, quyền truy cập riêng, pipeline riêng hay chính sách vận hành riêng.

## Environment mô tả phạm vi vận hành của ứng dụng

Environment là cách tổ chức hệ thống theo mục tiêu sử dụng và mức độ ổn định. Một dự án có thể có các môi trường như:

| Environment | Mục đích | Đặc điểm thường gặp |
|---|---|---|
| `dev` | Phát triển tính năng và thử nghiệm | Thay đổi thường xuyên, dữ liệu có thể tạo lại, quyền nhóm phát triển |
| `test` | Kiểm thử chức năng và tích hợp | Cấu hình gần production hơn, dữ liệu kiểm thử được quản lý |
| `staging` | Diễn tập phát hành và xác nhận trước production | Mô phỏng production, kiểm tra migration và rollout |
| `production` | Phục vụ người dùng thật | Quyền hạn chế, dữ liệu quan trọng, quy trình phê duyệt và giám sát chặt chẽ |

Đây là các phạm vi vận hành. Chúng có thể được triển khai bằng những root configuration, backend, workspace hoặc tài khoản cloud khác nhau. Terraform CLI không bắt buộc mỗi environment phải tương ứng với một workspace.

Environment thường quyết định nhiều thứ ngoài state: account/project, region, VPC, domain, secrets, quota, policy, dữ liệu, endpoint dịch vụ và người được phép apply. Vì vậy, khi thiết kế triển khai, hãy mô tả environment theo ranh giới trách nhiệm và rủi ro thực tế thay vì chỉ dựa vào tên workspace.

## Terraform CLI workspace quản lý state riêng cho cùng cấu hình

Khi khởi tạo một root module, Terraform có workspace mặc định tên `default`. Có thể tạo các workspace khác để cùng thư mục cấu hình làm việc với các state độc lập:

```bash
terraform workspace list
terraform workspace show
terraform workspace new dev
terraform workspace new staging
terraform workspace select dev
```

Mỗi workspace có state riêng. Khi đang chọn workspace `dev`, `terraform plan` và `terraform apply` làm việc với state của `dev`; khi chuyển sang `staging`, các lệnh đó dùng state của `staging`.

Các workspace cùng dùng một bộ tệp HCL trong working directory. Chúng cũng dùng cùng backend configuration và thường cùng provider configuration về mặt cấu trúc. Các biểu thức có thể đọc tên workspace qua `terraform.workspace` để điều chỉnh một số giá trị theo workspace.

Sơ đồ khái niệm:

```mermaid
flowchart TD
  CONFIG[Same root module / HCL]
  BACKEND[Backend hỗ trợ workspaces]
  CONFIG --> BACKEND
  BACKEND --> DEV[State: dev]
  BACKEND --> STG[State: staging]
  BACKEND --> PROD[State: production]
```

Workspace tách state, nhưng không nhân bản thư mục cấu hình. Khi sửa một resource trong HCL, thay đổi đó áp dụng cho mọi workspace khi lần lượt chạy plan/apply ở từng workspace. Một thay đổi tưởng như dành cho `dev` vẫn có thể ảnh hưởng `production` nếu người vận hành chọn nhầm workspace hoặc chạy cùng mã mới trong workspace production.

## Các lệnh quản lý workspace

Một số lệnh CLI thường dùng:

| Lệnh | Tác dụng |
|---|---|
| `terraform workspace list` | Liệt kê workspace có trong backend hiện tại; workspace đang chọn được đánh dấu `*` |
| `terraform workspace show` | Hiển thị workspace hiện tại |
| `terraform workspace new NAME` | Tạo workspace mới và chuyển sang workspace đó |
| `terraform workspace select NAME` | Chuyển sang workspace đã tồn tại |
| `terraform workspace delete NAME` | Xóa workspace không còn được sử dụng và đáp ứng điều kiện xóa |
| `terraform workspace delete -force NAME` | Bỏ qua kiểm tra state khi xóa; có thể làm mất binding và để tài nguyên thật trở thành orphan |

Ví dụ tạo và chọn workspace:

```bash
terraform workspace new qa
terraform workspace show
terraform workspace select production
terraform workspace list
```

`terraform workspace new` vừa tạo vừa chọn workspace mới. `terraform workspace select` chỉ chuyển sang workspace đã có; nếu tên không tồn tại, lệnh báo lỗi thay vì tự tạo.

Không xóa workspace chỉ để dọn danh sách nếu state của nó còn quản lý tài nguyên. Xóa workspace có thể loại bỏ state mà Terraform dùng để quản lý các đối tượng đó; nếu dùng `-force`, tài nguyên thật có thể vẫn tồn tại nhưng Terraform không còn binding để quản lý. Trước khi xóa, cần xác nhận tài nguyên đã được hủy hoặc đã được chuyển giao theo quy trình có kiểm soát. Workspace `default` không thể xóa.

## Tách state không đồng nghĩa với cô lập environment

Workspace cung cấp state riêng, nhưng các workspace trong cùng root module vẫn chia sẻ nhiều yếu tố:

- Cùng mã HCL và cấu trúc module trong working directory.
- Cùng backend configuration; chỉ vị trí hoặc định danh state thay đổi theo quy tắc workspace của backend.
- Cùng provider requirements và cấu trúc provider configuration.
- Cùng quy trình và phần lớn biến đầu vào, trừ các giá trị được thay đổi theo workspace hoặc file biến.
- Cùng môi trường thực thi và danh tính credential của tiến trình Terraform, trừ khi pipeline chủ động thay đổi chúng.

Điều đó có nghĩa workspace không tự tạo ranh giới bảo mật. Người có quyền thao tác backend và credential phù hợp có thể có khả năng truy cập nhiều state. Backend có thể hỗ trợ policy theo object hoặc prefix, nhưng quyền đó phải được thiết kế và kiểm tra riêng; chỉ tạo workspace không tự thiết lập IAM policy.

Ví dụ, nếu một runner dùng cùng IAM role có quyền triển khai cả tài khoản development và production, chọn workspace `dev` không làm role đó mất quyền production. Nếu HCL dùng cùng provider credential và chỉ đổi state, thao tác nhầm workspace vẫn có thể thay đổi sai môi trường hoặc quản lý nhầm tài nguyên.

## Dùng terraform.workspace khi nào?

Biến đặc biệt `terraform.workspace` trả về tên workspace đang được chọn. Có thể dùng nó để chọn cấu hình nhỏ, ổn định và đã biết trước:

```hcl
locals {
  environment_settings = {
    dev = {
      region    = "ap-southeast-1"
      vpc_cidr  = "10.240.0.0/16"
      subnet_cidr = "10.240.1.0/24"
      node_size = "t3.small"
    }
    staging = {
      region    = "ap-southeast-1"
      vpc_cidr  = "10.241.0.0/16"
      subnet_cidr = "10.241.1.0/24"
      node_size = "t3.medium"
    }
    production = {
      region    = "ap-southeast-1"
      vpc_cidr  = "10.242.0.0/16"
      subnet_cidr = "10.242.1.0/24"
      node_size = "t3.large"
    }
  }

  current_environment = local.environment_settings[terraform.workspace]
}

provider "aws" {
  region = local.current_environment.region
}

resource "aws_vpc" "main" {
  cidr_block = local.current_environment.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = local.current_environment.subnet_cidr
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = local.current_environment.node_size
  subnet_id     = aws_subnet.application.id
}
```

Trong ví dụ, mỗi workspace chọn một bộ tham số đã khai báo. Nếu workspace có tên không nằm trong map, biểu thức truy cập sẽ lỗi thay vì âm thầm dùng cấu hình của môi trường khác. Đây là hành vi fail closed hữu ích, nhưng cần bảo đảm pipeline chỉ chọn tên workspace hợp lệ.

Có thể dùng `terraform.workspace` cho khác biệt nhỏ như số lượng instance, kích thước máy hoặc tag environment khi các môi trường thực sự dùng chung cấu trúc triển khai và chính sách. Không nên biến root module thành một tập lớn điều kiện `terraform.workspace == ...` làm mỗi workspace có một kiến trúc hoàn toàn khác.

## Kết hợp workspace với variable files

Workspace chọn state; variable file cung cấp giá trị đầu vào. Hai cơ chế có thể dùng cùng nhau nhưng không thay thế nhau.

Ví dụ cấu hình biến:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "replica_count" {
  type = number
}
```

File `environments/dev.tfvars`:

```hcl
environment   = "dev"
instance_type = "t3.small"
replica_count = 1
```

File `environments/production.tfvars`:

```hcl
environment   = "production"
instance_type = "t3.large"
replica_count = 3
```

Có thể chọn workspace và file biến một cách tường minh:

```bash
terraform workspace select dev
terraform plan -var-file="environments/dev.tfvars"
```

```bash
terraform workspace select production
terraform plan -var-file="environments/production.tfvars"
```

`dev.tfvars` và `production.tfvars` không tự được nạp chỉ vì nằm trong thư mục `environments`. Phải truyền bằng `-var-file` hoặc dùng tên file thuộc quy tắc auto-load của Terraform. Pipeline cần ghép đúng workspace với đúng variable file; workspace `production` đi cùng file `dev.tfvars` là một cấu hình không nhất quán dù state vẫn tách biệt.

Không nên dùng đồng thời nhiều nguồn biến có giá trị xung đột mà không quy định rõ thứ tự ưu tiên. Hãy chọn một cách cấp biến nhất quán cho local development và CI/CD, rồi hiển thị hoặc ghi nhận tên workspace cùng file biến trong log không nhạy cảm.

## Khi nào workspace phù hợp?

Terraform CLI workspaces thường phù hợp khi nhiều state có cùng cấu trúc, cùng quyền sở hữu, cùng chính sách truy cập và vòng đời gần giống nhau.

Một số trường hợp:

- Tạo các môi trường review hoặc preview ngắn hạn từ cùng một root module.
- Duy trì nhiều bản triển khai thử nghiệm có cùng cấu trúc và cùng nhóm vận hành.
- Tách state cho các bản sandbox độc lập nhưng dùng chung backend, provider và quy trình.
- Học tập hoặc thử nghiệm cấu hình trong các state riêng mà không cần root configuration khác nhau.

Ví dụ một nhóm tạo workspace `pr-142` để kiểm tra một thay đổi, sau đó hủy tài nguyên và xóa workspace sau khi xác nhận state đã rỗng. Cách này phù hợp nếu quyền truy cập và backend của các preview giống nhau, đồng thời pipeline quản lý rõ việc tạo và dọn workspace.

## Khi nào nên dùng root configuration hoặc backend riêng?

Nếu các môi trường có yêu cầu khác nhau về quyền, credential, tài khoản, lịch phát hành hoặc vòng đời, hãy cân nhắc root configuration riêng cho từng môi trường. Các root configuration vẫn có thể gọi chung child module để tránh sao chép logic triển khai.

Ví dụ cấu trúc:

```text
live/
├── dev/
│   ├── main.tf
│   ├── backend.tf
│   └── terraform.tfvars
├── staging/
│   ├── main.tf
│   ├── backend.tf
│   └── terraform.tfvars
└── production/
    ├── main.tf
    ├── backend.tf
    └── terraform.tfvars

modules/
└── application/
    ├── main.tf
    ├── variables.tf
    └── outputs.tf
```

Mỗi thư mục `live/<environment>` là một root configuration riêng, có thể khai báo backend key, provider role, biến và quy trình CI/CD riêng. Cả ba có thể gọi `../../modules/application` để tái sử dụng logic chung.

Mô hình này phù hợp khi production cần credential hoặc account riêng, quyền apply hạn chế, backend riêng, phê duyệt riêng hoặc lịch phát hành khác dev. Nó cũng giúp giảm nguy cơ một thay đổi hoặc thao tác chọn nhầm workspace tác động đến state production trong cùng working directory.

Đổi lại, nhiều root configuration cần quản lý version module, cấu hình lặp lại ở mức composition và quy trình phát hành đồng bộ. Có thể dùng module chung và chuẩn hóa các root configuration để giữ phần lặp nhỏ, nhưng mỗi state vẫn có ranh giới rõ.

## Bảng lựa chọn workspace hay root configuration riêng

| Tiêu chí | CLI workspace | Root configuration/backend riêng |
|---|---|---|
| Cấu trúc hạ tầng | Gần như giống nhau | Có thể khác đáng kể |
| Mã HCL | Cùng working directory và cấu hình | Có thể dùng chung module nhưng composition riêng |
| State | Tách theo workspace trong backend | Tách theo backend/key/root configuration |
| Credential và provider | Thường dùng cùng cấu hình thực thi; có thể thay đổi có chủ đích nhưng phải kiểm soát | Dễ cấu hình danh tính, account và role riêng |
| Quyền truy cập | Không tự tạo ranh giới bảo mật | Dễ gắn quyền và backend theo môi trường |
| Vòng đời | Thường do cùng nhóm/quy trình quản lý | Có thể có lịch phát hành, phê duyệt và ownership riêng |
| Độ phức tạp | Ít thư mục và ít cấu hình lặp | Nhiều root config hơn, cần chuẩn hóa module và pipeline |
| Phù hợp | Preview, sandbox, các bản triển khai tương tự | Production hoặc môi trường có yêu cầu cô lập rõ ràng |

Không có quy tắc rằng mọi dự án phải chọn một cách duy nhất. Một tổ chức có thể dùng root configuration riêng cho dev/staging/production và dùng workspace trong từng root module cho preview ngắn hạn, miễn là ranh giới state và quyền sở hữu được xác định rõ.

## Workspace và backend lưu state

Workspace tạo state riêng theo cơ chế mà backend hỗ trợ. Với local backend, Terraform lưu state workspace trong cấu trúc thư mục làm việc. Với remote backend, vị trí state có thể phụ thuộc vào workspace name và các thuộc tính như workspace prefix hoặc key theo quy tắc riêng của backend.

Ví dụ S3 backend có thể khai báo:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "application/terraform.tfstate"
    region               = "ap-southeast-1"
    workspace_key_prefix = "workspaces"
    encrypt              = true
    use_lockfile         = true
  }
}
```

Workspace `default` và các workspace khác có quy tắc lưu key khác nhau theo backend. Không nên tự suy ra đường dẫn state chính xác nếu chưa kiểm tra tài liệu backend và cấu hình đang dùng. Đặc biệt, khi di chuyển backend hoặc đổi `workspace_key_prefix`, phải xác minh tất cả workspace cần bảo toàn.

State locking có thể hoạt động trên từng state theo backend hỗ trợ. Việc có lock cho workspace hiện tại không có nghĩa các workspace khác đã được bảo vệ khỏi mọi thao tác đồng thời hoặc đã có quyền truy cập phù hợp. Cần cấu hình quyền backend và locking theo tài liệu của dịch vụ lưu state.

## Quy trình làm việc an toàn với workspace

Một quy trình local hoặc CI/CD nên chọn workspace một cách tường minh:

1. Chạy `terraform init` với backend configuration đã được xác minh.
2. Chạy `terraform workspace list` để xem các workspace có sẵn.
3. Chạy `terraform workspace show` để xác nhận workspace hiện tại.
4. Chọn workspace mong muốn bằng `terraform workspace select NAME`; nếu tạo mới, dùng `terraform workspace new NAME` theo quy trình được phép.
5. Cấp đúng variable file hoặc biến môi trường cho workspace đó.
6. Chạy `terraform validate` và `terraform plan`.
7. Review plan, xác nhận địa chỉ resource, account, region và hành động create/update/replace/destroy.
8. Chỉ apply saved plan đã được phê duyệt trên đúng backend và workspace.
9. Sau khi hoàn tất, ghi nhận workspace và kết quả triển khai; với preview, hủy tài nguyên trước khi xóa workspace.

Ví dụ chuỗi kiểm tra cho staging:

```bash
terraform init
terraform workspace show
terraform workspace select staging
terraform workspace show
terraform validate
terraform plan -var-file="environments/staging.tfvars" -out=staging.tfplan
```

Sau khi review và phê duyệt:

```bash
terraform apply staging.tfplan
```

Nếu pipeline dùng biến môi trường `TF_WORKSPACE` để chọn workspace, hãy kiểm tra giá trị biến đó trong job và vẫn xác nhận bằng `terraform workspace show`. Một biến môi trường được kế thừa ngoài ý muốn có thể khiến job chạy trên workspace khác với dự kiến.

Không nên dùng một job production tự động tạo workspace mới chỉ vì workspace được chọn không tồn tại. Với môi trường quan trọng, workspace hoặc root configuration nên được chuẩn bị theo quy trình có review để tránh typo tạo state mới rồi đề xuất tạo lại toàn bộ hạ tầng.

## Những nhầm lẫn thường gặp

**Coi workspace là một environment hoàn chỉnh.** Workspace chỉ tách state. Account, credential, network, quyền và pipeline phải được cấu hình riêng nếu yêu cầu môi trường đòi hỏi.

**Nghĩ mỗi workspace có một bản HCL riêng.** Các workspace trong cùng working directory dùng chung cấu hình. Sửa HCL sẽ ảnh hưởng đến kế hoạch của mọi workspace khi chạy ở từng state.

**Chọn workspace là đủ để chọn variable file.** Workspace không tự nạp `dev.tfvars` hoặc `production.tfvars` theo tên. Cần truyền `-var-file` hoặc dùng cơ chế auto-load rõ ràng.

**Dùng workspace để cô lập production khỏi developer.** Workspace không tự cấp quyền truy cập riêng. Cần backend IAM, credential, root configuration và pipeline có ranh giới phù hợp.

**Xóa workspace là đã hủy tài nguyên.** Xóa state workspace không nhất thiết xóa đối tượng thật. Hãy destroy tài nguyên hoặc chuyển giao binding trước khi xóa workspace; tránh `-force` nếu chưa có kế hoạch xử lý orphan.

**Cho rằng workspace luôn được backend lưu theo một đường dẫn giống nhau.** Quy tắc key/prefix khác nhau theo backend. Kiểm tra tài liệu backend và cấu hình thực tế.

**Cho rằng workspace của Terraform CLI giống workspace trên Terraform Cloud.** Terraform Cloud/HCP Terraform workspace là đơn vị quản lý run, biến, quyền, VCS và state ở nền tảng đó. Khái niệm này rộng hơn cơ chế chọn state cục bộ của Terraform CLI; cần đọc đúng ngữ cảnh khi gặp thuật ngữ workspace.

## Kết luận

Environment mô tả phạm vi vận hành như dev, staging và production, bao gồm tài khoản, quyền, dữ liệu, cấu hình và quy trình phát hành. Terraform CLI workspace tạo nhiều state độc lập cho cùng một root module và cùng cấu hình; nó không tự tạo môi trường ứng dụng hoặc ranh giới bảo mật. Dùng workspace khi các bản triển khai có cấu trúc, quyền sở hữu và vòng đời tương tự; dùng root configuration/backend riêng khi cần tách credential, quyền apply, tài khoản, lịch phát hành hoặc rủi ro production. Luôn xác nhận workspace, backend và variable file trước plan/apply, đồng thời xử lý state và tài nguyên đúng cách trước khi xóa workspace.
