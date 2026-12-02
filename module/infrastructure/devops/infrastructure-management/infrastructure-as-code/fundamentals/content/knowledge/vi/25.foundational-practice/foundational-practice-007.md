# Mô phỏng hai môi trường với trạng thái và quyền truy cập riêng

Một nhóm phát triển thường cần ít nhất hai môi trường: **development (dev)** để thử nghiệm thay đổi và **production (prod)** để phục vụ người dùng. Hai môi trường có thể dùng chung một module IaC nhằm giữ cách tạo hạ tầng nhất quán, nhưng cần có trạng thái quản lý, danh tính cloud và quyền truy cập riêng.

Nếu dev và prod dùng chung Terraform state hoặc cùng một danh tính có quyền rộng, một thao tác chạy nhầm thư mục, chọn nhầm workspace hay dùng sai biến có thể tác động tới môi trường còn lại. Mô phỏng hai môi trường giúp kiểm tra các ranh giới này trước khi đưa quy trình vào CI/CD.

Bài thực hành sử dụng Terraform và AWS làm ví dụ. Mục tiêu là tạo cùng một loại tài nguyên từ module dùng chung, lưu state vào hai key khác nhau, xác thực bằng hai cloud identity khác nhau và chứng minh thay đổi ở dev không làm thay đổi prod.

## 1. Mục tiêu và kết quả mong đợi

Sau bài thực hành, người học có thể:

- Tổ chức mã để dev và prod dùng chung module nhưng có root configuration riêng.
- Khởi tạo hai backend state độc lập.
- Dùng cloud identity riêng cho từng môi trường.
- Phân biệt quyền truy cập state backend với quyền thay đổi tài nguyên cloud.
- Tạo plan và apply riêng cho dev và prod.
- Kiểm chứng thay đổi dev không xuất hiện trong state hoặc tài khoản prod.
- Thiết kế approval và cleanup phù hợp với mức độ rủi ro.

Kết quả mong đợi:

| Thành phần | Dev | Prod |
|---|---|---|
| Root configuration | environments/dev | environments/prod |
| Module | modules/environment | Cùng module |
| Backend key | iac-lab/dev/terraform.tfstate | iac-lab/prod/terraform.tfstate |
| Cloud identity | iac-dev | iac-prod-plan / iac-prod-apply |
| Quyền apply | Cho phép trong phạm vi dev | Chỉ apply qua pipeline được phê duyệt |
| State | Riêng | Riêng |
| Biến đầu vào | Giá trị dev | Giá trị prod |
| Vòng đời | Có thể tạo và hủy trong lab | Bảo vệ, thay đổi có kiểm soát |

## 2. Kiến trúc mô phỏng

Hai môi trường dùng chung module để tránh sao chép logic tạo resource. Mỗi môi trường có root configuration, backend configuration, biến đầu vào và identity riêng.

~~~mermaid
flowchart TB
    M["Shared Terraform module"]
    subgraph DEV["Development"]
      DCFG["environments/dev"]
      DS["dev state key"]
      DI["Dev cloud role"]
      DR["Dev resources"]
      DCFG --> DS
      DCFG --> DI
      DI --> DR
    end
    subgraph PROD["Production"]
      PCFG["environments/prod"]
      PS["prod state key"]
      PI["Prod plan/apply roles"]
      PR["Prod resources"]
      PCFG --> PS
      PCFG --> PI
      PI --> PR
    end
    M --> DCFG
    M --> PCFG
~~~

Ranh giới được tạo ở nhiều lớp:

1. **Mã nguồn:** mỗi môi trường có root directory riêng.
2. **State:** mỗi root dùng backend key riêng.
3. **Cloud identity:** dev và prod dùng role khác nhau.
4. **Quyền backend:** role dev chỉ truy cập state và lock object của dev.
5. **Quyền cloud:** role dev không được thay đổi resource production.
6. **Quy trình:** prod yêu cầu review và approval trước apply.

Chỉ tách tên workspace hoặc file biến là chưa đủ để tạo ranh giới bảo mật. Nếu cùng identity có quyền quản trị cả hai môi trường, người chạy vẫn có thể chọn nhầm đích và tác động tới prod.

## 3. Chuẩn bị cấu trúc thư mục

Có thể tổ chức dự án như sau:

~~~text
iac-two-environments/
├── modules/
│   └── environment/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── environments/
    ├── dev/
    │   ├── main.tf
    │   ├── variables.tf
    │   ├── backend.hcl
    │   └── terraform.tfvars
    └── prod/
        ├── main.tf
        ├── variables.tf
        ├── backend.hcl
        └── terraform.tfvars
~~~

Thư mục modules/environment chứa logic có thể tái sử dụng. Hai thư mục môi trường là hai root module độc lập. Mỗi root có thể được khởi tạo, lập kế hoạch và apply riêng.

Không đặt file state trong repository. State được lưu ở backend từ xa đã được bảo vệ. File terraform.tfvars chỉ chứa cấu hình môi trường không nhạy cảm; secret và credential được cấp qua identity hoặc secret manager.

## 4. Tạo module dùng chung

Ví dụ module tạo một S3 bucket riêng cho mỗi môi trường, bật chặn truy cập công khai và mã hóa phía server. Bucket name phải duy nhất trên phạm vi toàn cầu và cần thay bằng tên phù hợp với tài khoản thực hành.

File modules/environment/main.tf:

~~~hcl
resource "aws_s3_bucket" "demo" {
  bucket = var.bucket_name

  tags = {
    Name        = var.bucket_name
    Environment = var.environment
    ManagedBy   = "terraform"
    Project     = "iac-two-environments"
  }
}

resource "aws_s3_bucket_public_access_block" "demo" {
  bucket = aws_s3_bucket.demo.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "demo" {
  bucket = aws_s3_bucket.demo.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
~~~

File modules/environment/variables.tf:

~~~hcl
variable "bucket_name" {
  description = "Tên duy nhất của bucket trong môi trường"
  type        = string
}

variable "environment" {
  description = "Tên môi trường"
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment chỉ nhận dev hoặc prod."
  }
}
~~~

File modules/environment/outputs.tf:

~~~hcl
output "bucket_name" {
  description = "Tên bucket của môi trường"
  value       = aws_s3_bucket.demo.bucket
}

output "bucket_arn" {
  description = "ARN của bucket"
  value       = aws_s3_bucket.demo.arn
}
~~~

Module không khai báo credential. Provider sẽ nhận danh tính từ cơ chế xác thực của AWS CLI, SSO hoặc môi trường CI. Nhờ vậy cùng module có thể được dùng trong hai tài khoản hoặc hai role khác nhau.

## 5. Khai báo root configuration cho mỗi môi trường

Hai root configuration có cấu trúc tương tự. Mỗi root khai báo backend, provider và gọi module dùng chung.

Ví dụ environments/dev/main.tf:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }

  backend "s3" {}
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "dev"
      ManagedBy   = "terraform"
      Project     = "iac-two-environments"
    }
  }
}

module "environment" {
  source = "../../modules/environment"

  bucket_name = var.bucket_name
  environment = "dev"
}

output "bucket_name" {
  value = module.environment.bucket_name
}

output "bucket_arn" {
  value = module.environment.bucket_arn
}
~~~

File environments/dev/variables.tf:

~~~hcl
variable "aws_region" {
  description = "AWS region của môi trường dev"
  type        = string
}

variable "bucket_name" {
  description = "Tên bucket duy nhất của dev"
  type        = string
}
~~~

File environments/dev/terraform.tfvars:

~~~hcl
aws_region = "ap-southeast-1"
bucket_name = "replace-with-unique-iac-lab-dev-name"
~~~

Root configuration của prod có cùng cấu trúc, nhưng dùng giá trị production:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }

  backend "s3" {}
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "prod"
      ManagedBy   = "terraform"
      Project     = "iac-two-environments"
    }
  }
}

module "environment" {
  source = "../../modules/environment"

  bucket_name = var.bucket_name
  environment = "prod"
}

output "bucket_name" {
  value = module.environment.bucket_name
}

output "bucket_arn" {
  value = module.environment.bucket_arn
}
~~~

File environments/prod/variables.tf khai báo cùng hai biến. File environments/prod/terraform.tfvars:

~~~hcl
aws_region = "ap-southeast-1"
bucket_name = "replace-with-unique-iac-lab-prod-name"
~~~

Hai tên bucket phải khác nhau và không trùng với tên bucket của tổ chức khác. Trong thực tế, root configuration production có thể có thêm cấu hình backup, logging, retention và policy phù hợp với yêu cầu dịch vụ.

Nên khóa phiên bản provider bằng dependency lock file được commit cùng mã. Ví dụ trên dùng ràng buộc phiên bản để minh họa; sau khi init, kiểm tra và review file .terraform.lock.hcl. Vì hai root có thể có lock file riêng, cần bảo đảm cả hai cùng chọn provider version đã được kiểm thử và commit lock file tương ứng.

## 6. Tách backend state cho dev và prod

State chứa mapping giữa resource address và resource ID, cùng các thuộc tính mà provider quản lý. Nó có thể chứa dữ liệu nhạy cảm, vì vậy cần tách quyền đọc/ghi theo môi trường.

Ví dụ cả hai môi trường dùng cùng một S3 bucket chuyên lưu state, nhưng có key riêng.

File environments/dev/backend.hcl:

~~~hcl
bucket       = "org-terraform-state"
key          = "iac-lab/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

File environments/prod/backend.hcl:

~~~hcl
bucket       = "org-terraform-state"
key          = "iac-lab/prod/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Backend bucket phải được tạo và bảo vệ trước, thông qua quy trình bootstrap riêng. Không dùng state của chính môi trường dev/prod để tạo bucket backend mà nó đang phụ thuộc.

Hai key khác nhau giúp state dev và prod độc lập. Với S3 backend hỗ trợ lock file, Terraform sử dụng lock object riêng tương ứng với state. Cần cấp quyền cho đúng state object và lock object. Phiên bản Terraform và backend phải hỗ trợ cấu hình locking được chọn; nếu tổ chức dùng cơ chế locking khác, áp dụng theo backend đã chuẩn hóa.

Nên bật versioning, mã hóa, audit/access logging và chính sách retention cho bucket state. Quyền đọc state cũng phải được giới hạn vì state có thể chứa secret hoặc dữ liệu nhạy cảm khác.

## 7. Tách cloud identity cho dev và prod

Backend state và tài nguyên cloud là hai miền quyền khác nhau. Một identity có thể được phép đọc state nhưng không được phép tạo resource; ngược lại, một role có thể thao tác cloud nhưng không có quyền truy cập state cần thiết.

Với AWS, có thể dùng AWS IAM Identity Center/SSO hoặc cơ chế federation để nhận role theo môi trường. Ví dụ tên profile:

- iac-dev: role dành cho thao tác dev.
- iac-prod-plan: role chỉ phục vụ đọc và lập kế hoạch production.
- iac-prod-apply: role thực hiện thay đổi production sau approval.

Đăng nhập bằng SSO theo cấu hình do quản trị viên cung cấp:

~~~powershell
aws sso login --profile iac-dev
aws sts get-caller-identity --profile iac-dev
~~~

Lệnh thứ hai giúp xác nhận account và principal đang được sử dụng. Trước khi plan hoặc apply, luôn kiểm tra danh tính và account ID.

Không ghi access key hoặc secret key trực tiếp vào provider block, terraform.tfvars, repository hay command line. Ưu tiên SSO, OIDC hoặc credential ngắn hạn.

## 8. Phân quyền truy cập state backend

Ví dụ với S3 backend, quyền của role dev chỉ nên bao gồm các thao tác cần thiết trên object state dev và lock file dev.

Các phạm vi cần xem xét:

| Tác vụ | Dev identity | Prod plan identity | Prod apply identity |
|---|---|---|---|
| Đọc dev state | Có | Không cần | Không cần |
| Ghi dev state | Có trong phạm vi dev | Không | Không |
| Lock dev state | Có trong phạm vi dev | Không | Không |
| Đọc prod state | Không | Có theo nhiệm vụ | Có |
| Ghi prod state | Không | Không; chỉ thao tác lock object riêng theo backend | Có sau approval |
| Thay đổi dev resource | Có | Không | Không |
| Thay đổi prod resource | Không | Không | Có sau approval |

Trong S3 backend dùng lock file, một plan có thể cần tạo và xóa lock object dù không thay đổi resource. Vì vậy, quyền backend cần được thiết kế theo thao tác thực tế của Terraform, không chỉ theo tên plan hoặc apply.

Với S3, policy thường giới hạn object ARN theo prefix môi trường và cấp quyền list bucket với điều kiện prefix tương ứng. Role dev không được đọc object prod hoặc lock object prod. Role production plan có quyền đọc state production và các thao tác lock cần thiết; role apply có thêm quyền ghi state.

Nếu cần cô lập mạnh hơn, dùng bucket riêng, account riêng hoặc KMS key riêng cho production. Chỉ tách key trong cùng bucket là chưa đủ nếu IAM policy vẫn cho phép mọi role đọc toàn bộ bucket.

## 9. Phân quyền trên cloud resource

Quyền backend không thay thế quyền AWS API. Cần giới hạn role provider theo account, resource và hành động cần thiết.

Một mô hình phù hợp:

- Dev role chỉ được tạo, đọc, cập nhật và xóa các resource lab trong account hoặc project dev.
- Prod plan role có quyền đọc và mô tả resource production để tạo plan.
- Prod apply role có quyền thay đổi các resource production thuộc module được phê duyệt.
- Không cấp quyền quản trị toàn account nếu pipeline chỉ cần quản lý một nhóm resource.
- Không cho dev role assume prod apply role.
- Tách quyền thay đổi IAM, KMS, network nền tảng hoặc state backend nếu chúng có mức ảnh hưởng cao hơn.

Nếu dev và prod dùng chung một AWS account, phải giới hạn theo ARN, tag, permission boundary, SCP hoặc cơ chế policy phù hợp. Tuy nhiên, account riêng thường tạo ranh giới rõ ràng hơn cho production.

## 10. Khởi tạo state độc lập

Sau khi backend và identity đã được chuẩn bị, khởi tạo từng root configuration.

Trong PowerShell, chọn profile dev:

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev init -backend-config=backend.hcl
terraform -chdir=environments/dev workspace show
~~~

Lệnh init được chạy trong thư mục dev nên backend config sẽ chọn key dev. Workspace mặc định thường là default; state vẫn được tách bởi backend key.

Khởi tạo prod bằng identity phù hợp:

~~~powershell
$env:AWS_PROFILE = "iac-prod-plan"
aws sts get-caller-identity

terraform -chdir=environments/prod init -backend-config=backend.hcl
terraform -chdir=environments/prod workspace show
~~~

Nếu hai root đã được init trước đó với backend khác, cần xem xét quy trình migration state trước khi init lại. Không dùng tùy chọn migrate hoặc reconfigure một cách tùy tiện vì có thể chuyển hoặc thay đổi nơi lưu state.

Sau init, kiểm tra backend metadata và xác nhận key đúng môi trường. Không cần in nội dung state để kiểm tra.

## 11. Tạo plan riêng cho dev và prod

Lập plan là bước dự đoán hành động Terraform muốn thực hiện. Plan cần được tạo với đúng root, backend, biến và cloud identity.

Dev:

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev fmt -check -recursive
terraform -chdir=environments/dev validate
terraform -chdir=environments/dev plan -var-file=terraform.tfvars -out=dev.tfplan
~~~

Prod:

~~~powershell
$env:AWS_PROFILE = "iac-prod-plan"
aws sts get-caller-identity

terraform -chdir=environments/prod fmt -check -recursive
terraform -chdir=environments/prod validate
terraform -chdir=environments/prod plan -var-file=terraform.tfvars -out=prod.tfplan
~~~

Trước khi apply, review plan để xác nhận:

- Backend và môi trường đúng.
- Account ID và role đúng.
- Resource address nằm trong module mong đợi.
- Không có destroy hoặc replace ngoài dự kiến.
- Tags và biến đầu vào đúng môi trường.
- Plan không chứa thay đổi tới resource thuộc môi trường kia.

Saved plan có thể chứa dữ liệu nhạy cảm. Bảo vệ file plan như state: không commit vào Git, không tải lên artifact công khai và giới hạn thời gian lưu.

## 12. Apply dev và kiểm chứng prod không thay đổi

Sau khi review plan dev, apply đúng saved plan:

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev apply dev.tfplan
~~~

Sau đó kiểm tra state dev:

~~~powershell
terraform -chdir=environments/dev state list
terraform -chdir=environments/dev output
~~~

Chọn lại profile prod plan để xác minh trạng thái production:

~~~powershell
$env:AWS_PROFILE = "iac-prod-plan"
aws sts get-caller-identity

terraform -chdir=environments/prod state list
terraform -chdir=environments/prod plan -var-file=terraform.tfvars
~~~

Plan prod nên không có thay đổi nếu không có drift và không có thay đổi mã hoặc biến production. Nếu plan có thay đổi, phải xác định nguyên nhân trước khi kết luận dev đã ảnh hưởng prod. Có thể có drift từ nguồn khác hoặc một thay đổi cấu hình độc lập.

Không dựa vào việc lệnh dev thành công để suy ra prod an toàn. Phải kiểm tra account, backend key và plan của prod bằng identity chỉ có quyền phù hợp.

## 13. Thực hiện một thay đổi chỉ ở dev

Để chứng minh hai môi trường độc lập, thay đổi một tag hoặc biến chỉ trong environments/dev/terraform.tfvars hoặc module input riêng của dev.

Ví dụ bổ sung một biến purpose cho module và thêm tag tương ứng. Chỉ cập nhật root/module theo pull request được review. Sau đó:

1. Chọn profile iac-dev.
2. Tạo plan dev mới.
3. Xác nhận plan chỉ thay đổi resource dev.
4. Apply saved plan dev.
5. Chọn profile iac-prod-plan.
6. Tạo plan prod mới.
7. Xác nhận plan prod không có thay đổi do chỉnh sửa dev.

Không sửa file dùng chung theo cách làm thay đổi mặc định production ngoài dự kiến. Nếu thay đổi module chung ảnh hưởng cả hai root, plan của cả dev và prod cần được review riêng; thay đổi mã dùng chung không có nghĩa được phép apply cả hai môi trường cùng lúc.

## 14. Phân biệt workspace với ranh giới môi trường

Terraform workspace cho phép nhiều state riêng trong một backend/configuration. Đây là cơ chế hữu ích cho một số trường hợp, nhưng không tự tạo ranh giới quyền truy cập mạnh.

Các workspace có thể vẫn dùng chung:

- Cùng một root configuration.
- Cùng backend bucket và quyền truy cập backend.
- Cùng provider configuration hoặc credential.
- Cùng pipeline và quyền apply.
- Cùng vòng đời và quy trình vận hành.

Nếu dev và prod cần IAM role, account, approval, backend access hoặc policy khác nhau, nên cân nhắc root configuration/backend và identity tách biệt. Workspace chỉ nên được dùng khi mức cô lập phù hợp với mô hình vận hành.

Không giả định workspace tên prod tự động được bảo vệ khỏi một pipeline đang dùng quyền dev. Quyền thực tế đến từ backend, cloud identity và policy.

## 15. Tổ chức pipeline CI/CD theo môi trường

Pipeline có thể dùng cùng source code và module nhưng chạy các job riêng.

Luồng đề xuất:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Format / Validate / Test"]
    B --> C["Plan dev"]
    C --> D{"Review dev"}
    D -- "Approved" --> E["Apply dev"]
    E --> F["Integration test"]
    F --> G["Promotion request"]
    G --> H["Plan prod bằng prod-plan identity"]
    H --> I{"Production approval"}
    I -- "Approved" --> J["Apply prod bằng prod-apply identity"]
    I -- "Rejected" --> K["Không apply"]
    J --> L["Verify production"]
~~~

Một pipeline an toàn nên:

- Dùng OIDC hoặc federation để cấp identity ngắn hạn.
- Dùng credential khác nhau cho dev plan/apply và prod plan/apply.
- Tách state backend permission theo môi trường.
- Chỉ tạo production apply job sau approval.
- Ràng buộc approval với commit, plan artifact và environment.
- Tạo plan mới nếu mã, state hoặc actual state đã thay đổi.
- Không cho pull request từ nguồn không tin cậy truy cập secret production.
- Lưu log và audit event để truy vết người phê duyệt, role và plan đã apply.

Không tái sử dụng production credential trong job dev. Không để người review plan phải tải state hoặc secret về máy cá nhân nếu quy trình có thể cung cấp plan report an toàn hơn.

## 16. Kiểm chứng quyền truy cập bằng các phép thử âm tính

Kiểm thử thành công chỉ chứng minh thao tác được phép hoạt động. Cần kiểm tra cả thao tác phải bị từ chối.

Các phép thử nên thực hiện trong môi trường lab:

| Phép thử | Kết quả mong đợi |
|---|---|
| Dev role đọc dev state | Được phép |
| Dev role ghi dev state trong quy trình Terraform | Được phép |
| Dev role đọc prod state | Bị từ chối |
| Dev role ghi prod state | Bị từ chối |
| Dev role tạo resource dev được cấp | Được phép |
| Dev role thay đổi resource prod | Bị từ chối |
| Prod plan role đọc resource production | Được phép |
| Prod plan role thay đổi resource production | Bị từ chối |
| Prod apply role chạy khi chưa approval | Pipeline không cho phép |
| Consumer không thuộc quyền đọc secret | Bị từ chối |

Phép thử từ chối cần được thực hiện bằng identity và tài nguyên lab được kiểm soát. Không thử thao tác phá hủy trên production thật để chứng minh policy hoạt động.

## 17. Xác minh state và resource không bị trộn lẫn

Sau mỗi lần apply, cần xác nhận mapping state và cloud identity.

Có thể kiểm tra:

- State dev chỉ chứa resource của dev root.
- State prod chỉ chứa resource của prod root.
- Resource ID và ARN tương ứng đúng account/region.
- Tag Environment phản ánh đúng môi trường.
- Backend key đúng prefix.
- Lock object được tạo trong đúng prefix khi Terraform đang thao tác.
- Dev role không đọc hoặc ghi được prod state.
- Prod role không được dùng trong job dev.

Không dùng terraform state push, state rm hoặc copy state giữa hai môi trường để “đồng bộ”. Mỗi môi trường cần state riêng phản ánh đúng resource mà nó sở hữu. Nếu cần chuyển resource giữa môi trường, phải có quy trình migration/ownership riêng.

## 18. Xử lý khi chọn nhầm môi trường hoặc backend

Nếu phát hiện pipeline đang dùng sai profile, root directory hoặc backend:

1. Dừng trước khi apply nếu có thể.
2. Xác định lệnh đã chạy và thao tác nào đã hoàn tất.
3. Kiểm tra account identity và backend key.
4. Đối chiếu state với actual resource.
5. Không xóa state hoặc resource để che dấu lỗi.
6. Nếu resource đã tạo sai môi trường, đánh giá owner, dependency và dữ liệu trước khi di chuyển hoặc thu hồi.
7. Tạo incident/change record và sửa pipeline guard.
8. Chạy plan mới bằng identity đúng và review lại.

Nếu đã apply nhầm, không tự động destroy resource ngay. Resource có thể đã được workload khác sử dụng hoặc chứa dữ liệu. Phải xác định tác động và lập kế hoạch phục hồi.

## 19. Cleanup môi trường dev

Trong lab, có thể cần hủy resource dev sau khi hoàn thành. Chọn đúng identity và backend trước khi lập destroy plan.

~~~powershell
$env:AWS_PROFILE = "iac-dev"
aws sts get-caller-identity

terraform -chdir=environments/dev plan -destroy -var-file=terraform.tfvars -out=dev-cleanup.tfplan
~~~

Review plan để bảo đảm chỉ có resource dev. Sau đó mới apply:

~~~powershell
terraform -chdir=environments/dev apply dev-cleanup.tfplan
terraform -chdir=environments/dev state list
~~~

Không chạy destroy trong thư mục prod. Không dùng credential có quyền production để cleanup dev. Backend state bucket và các resource nền tảng phục vụ lưu state phải có vòng đời riêng; không xóa chúng như một phần cleanup của lab.

Trong môi trường thật, production resource có thể cần retention, backup, deletion protection và quy trình retirement riêng.

## 20. Các lỗi thường gặp

**Dùng chung một state cho dev và prod.** Hai môi trường bị trộn resource mapping và một plan có thể tác động tới cả hai. Hãy tách backend key hoặc backend độc lập.

**Chỉ đổi biến environment nhưng giữ quyền giống nhau.** Cấu hình có thể khác nhưng một identity vẫn có thể thay đổi cả dev lẫn prod. Cần tách IAM role và backend access.

**Cho dev role đọc toàn bộ state bucket.** State có thể chứa dữ liệu nhạy cảm của production. Giới hạn quyền theo object prefix và lock object.

**Dùng workspace như ranh giới bảo mật.** Workspace không tự tạo IAM policy hoặc tách credential. Cần kiểm soát backend và cloud identity.

**Chạy apply bằng profile không xác minh.** Kiểm tra caller identity và account trước plan/apply.

**Dùng một saved plan cũ.** State hoặc mã có thể đã thay đổi sau khi plan được tạo. Tạo lại plan và review khi có thay đổi.

**Dùng cùng bucket name cho hai môi trường.** Tên bucket S3 phải duy nhất toàn cầu. Cần giá trị riêng và rõ ràng cho dev/prod.

**Đưa secret vào tfvars.** File biến có thể bị commit hoặc lưu trong artifact. Dùng secret manager hoặc identity federation.

**Không kiểm tra quyền bị từ chối.** Quyền thừa có thể không được phát hiện nếu chỉ thử thao tác hợp lệ. Thêm negative test cho state và cloud API.

**Cleanup bằng quyền production.** Một lỗi chọn nhầm backend có thể gây thiệt hại lớn. Cleanup dev phải dùng identity dev và review destroy plan.

## 21. Checklist hoàn thành bài thực hành

### Mã nguồn và cấu hình

- Dev và prod có root directory riêng không?
- Hai môi trường có dùng chung module đã kiểm thử không?
- Biến đầu vào có giá trị riêng không?
- Provider version có được khóa qua dependency lock file không?
- Có secret nào bị hardcode trong HCL hoặc tfvars không?

### State backend

- Dev và prod có backend key riêng không?
- State bucket có mã hóa, versioning và audit không?
- State access có giới hạn theo môi trường không?
- Locking có hoạt động không?
- Dev identity có bị từ chối khi truy cập prod state không?

### Cloud identity và IAM

- Dev và prod có role riêng không?
- Caller identity và account ID đã được xác minh trước apply chưa?
- Dev role có bị chặn khỏi production resource không?
- Prod plan và apply có tách vai trò không?
- Production apply có approval không?

### Vận hành

- Plan dev chỉ chứa thay đổi dev không?
- Thay đổi dev có để prod không thay đổi không?
- Có negative test cho quyền state và cloud không?
- Saved plan và state có được bảo vệ không?
- Cleanup dev có dùng đúng backend và identity không?
- Có runbook khi chọn nhầm môi trường không?

## 22. Bài tập mở rộng

Sau khi hoàn thành mô phỏng cơ bản, có thể thực hiện các bài tập sau trong account lab:

1. Thay đổi tag chỉ ở dev và chứng minh plan prod không đổi.
2. Thử đọc prod state bằng dev role và xác nhận bị từ chối.
3. Thử dùng dev role tạo resource trong account prod lab và xác nhận IAM từ chối.
4. Tạo plan production bằng role chỉ đọc, sau đó xác nhận không thể apply.
5. Thử thay đổi module dùng chung và review plan riêng của cả hai môi trường.
6. Mô phỏng pipeline bị hủy sau khi tạo resource dev và kiểm tra cleanup.
7. Thêm policy yêu cầu tag Environment và ManagedBy trên resource.
8. Tạo runbook xử lý khi profile hoặc backend bị chọn nhầm.

Chỉ thực hiện các phép thử có chủ đích trong môi trường lab được cấp quyền. Không thử truy cập trái phép vào account production hoặc dùng thao tác phá hủy để kiểm tra policy.

Mô phỏng hai môi trường chỉ hoàn tất khi cả state và quyền truy cập đều được cô lập. Dùng chung module giúp giảm trùng lặp cấu hình; root, backend, cloud identity và approval riêng giúp kiểm soát phạm vi thay đổi. Khi kiểm chứng được cả thao tác được phép lẫn thao tác phải bị từ chối, nhóm có bằng chứng rằng dev và prod được vận hành độc lập theo đúng ranh giới đã thiết kế.

