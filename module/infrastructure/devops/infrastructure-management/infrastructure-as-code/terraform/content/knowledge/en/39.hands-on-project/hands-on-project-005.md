# Tổ chức hai môi trường có state cùng quyền thực thi độc lập

Một nhóm phát triển thường cần ít nhất hai môi trường: staging để kiểm tra thay đổi và production để phục vụ người dùng. Hai môi trường có thể dùng chung mã Terraform, nhưng phải giữ state, thông tin kết nối và quyền thực thi độc lập. Khi cấu hình hoặc pipeline staging gặp lỗi, lỗi đó không được phép đọc, ghi hay thay đổi state production.

Bài thực hành này xây dựng một dự án Terraform nhỏ với hai root module, một module dùng chung, hai S3 backend key và hai danh tính triển khai riêng. Staging và production tạo các tài nguyên cùng loại từ cùng mã nguồn, nhưng mỗi môi trường có state và quyền truy cập riêng. Bạn sẽ thực hành khởi tạo backend, lập plan, kiểm tra danh tính, review thay đổi và áp dụng theo quy trình có kiểm soát.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Tổ chức mã nguồn để tái sử dụng module mà vẫn có root module và state riêng cho từng môi trường.
- Cấu hình backend key khác nhau cho staging và production.
- Phân biệt quyền đọc/ghi backend state với quyền gọi API để tạo tài nguyên.
- Cấp quyền cho pipeline staging chỉ truy cập state staging và chỉ đảm nhận vai trò triển khai staging.
- Cấp quyền tương tự nhưng độc lập cho production.
- Chạy `init`, `validate`, `plan` và `apply` trong đúng thư mục và với đúng danh tính.
- Kiểm tra state, plan, output và danh tính thực thi để phát hiện việc chọn nhầm môi trường.
- Thiết kế pipeline để production cần review và phê duyệt riêng.

## 2. Kiến trúc mục tiêu

Hai môi trường sử dụng cùng module tạo một S3 bucket lưu trữ dữ liệu mẫu. Mỗi môi trường có cấu hình root module riêng, backend key riêng và vai trò AWS riêng.

```mermaid
flowchart TD
    A[Shared Terraform module] --> B[Staging root module]
    A --> C[Production root module]
    B --> D[Staging state key]
    C --> E[Production state key]
    F[Staging pipeline identity] -->|read/write only staging key| D
    G[Production pipeline identity] -->|read/write only production key| E
    F -->|assume role| H[Staging deployment role]
    G -->|assume role| I[Production deployment role]
    H --> J[Staging resources]
    I --> K[Production resources]
```

Thiết kế có bốn ranh giới cần giữ:

1. **Mã nguồn:** module dùng chung mô tả cách tạo tài nguyên. Root module môi trường cung cấp biến, provider và backend tương ứng.
2. **State:** mỗi môi trường có một object state và lock file riêng trong backend.
3. **Danh tính backend:** pipeline staging chỉ được đọc/ghi state staging; pipeline production chỉ được đọc/ghi state production.
4. **Danh tính triển khai:** provider trong root module assume role của đúng môi trường. Role staging không có quyền assume production role và ngược lại.

Backend state và tài nguyên được tạo có thể nằm trong cùng tài khoản AWS hoặc tài khoản riêng tùy kiến trúc. Bài thực hành dùng một bucket backend chung để minh họa việc giới hạn quyền theo key. Dùng bucket riêng cho mỗi môi trường cũng là lựa chọn hợp lệ nếu tổ chức cần ranh giới quản trị mạnh hơn.

## 3. Cấu trúc thư mục dự án

Tạo cấu trúc sau trong repository:

```text
terraform-environments/
├── modules/
│   └── storage/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── environments/
│   ├── staging/
│   │   ├── backend.tf
│   │   ├── backend.hcl
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── staging.tfvars
│   └── production/
│       ├── backend.tf
│       ├── backend.hcl
│       ├── main.tf
│       ├── variables.tf
│       └── production.tfvars
└── .gitignore
```

Mỗi thư mục trong `environments` là một root module. Terraform tạo thư mục làm việc riêng `.terraform` và lock file cho từng root module. Module trong `modules/storage` được gọi từ cả hai root module, nhưng state của module con vẫn thuộc state của root module gọi nó.

Không dùng chung một thư mục làm việc để lần lượt đổi backend từ staging sang production. Hai thư mục root riêng giúp tránh nhầm backend key, workspace và artifact plan. Nếu cần thay đổi backend config trong một root module, phải review kỹ tác động của `terraform init`; không dùng `-migrate-state` để chuyển state staging sang production.

## 4. Tạo module dùng chung

Module `storage` tạo bucket riêng cho mỗi môi trường, bật versioning, mã hóa phía server và chặn public access. Tên bucket được truyền từ root module nên staging và production có tên khác nhau.

**modules/storage/main.tf**

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

resource "aws_s3_bucket" "this" {
  bucket = var.bucket_name

  tags = {
    Name        = var.bucket_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket = aws_s3_bucket.this.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

**modules/storage/variables.tf**

```hcl
variable "bucket_name" {
  type        = string
  description = "Tên S3 bucket duy nhất trên toàn AWS"
}

variable "environment" {
  type        = string
  description = "Tên môi trường sở hữu bucket"

  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment phải là staging hoặc production."
  }
}
```

**modules/storage/outputs.tf**

```hcl
output "bucket_name" {
  description = "Tên bucket được tạo cho môi trường"
  value       = aws_s3_bucket.this.bucket
}

output "bucket_arn" {
  description = "ARN của bucket"
  value       = aws_s3_bucket.this.arn
}
```

Module không khai báo backend. Backend được chọn bởi root module vì state thuộc về lần triển khai root module, không thuộc riêng module con. Module con cũng không chứa credentials; thông tin xác thực được cung cấp qua provider ở root module.

## 5. Cấu hình root module staging

**environments/staging/backend.tf**

```hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {}
}
```

Ví dụ này dùng S3 native lock file, được hỗ trợ từ Terraform 1.10.0. Nếu phiên bản Terraform hoặc backend thực tế của tổ chức dùng cơ chế khóa khác, hãy điều chỉnh cấu hình và quyền tương ứng theo tài liệu phiên bản đó. Không bỏ khóa state để đơn giản hóa bài thực hành.

**environments/staging/backend.hcl**

```hcl
bucket       = "company-terraform-state"
key          = "terraform/staging/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Backend file chỉ chứa cấu hình định tuyến state, không chứa access key, secret key hoặc token. Bucket backend cần được tạo và bảo vệ trước bằng quy trình nền tảng. Bật versioning cho bucket state giúp phục hồi phiên bản state khi có sự cố; quyền truy cập và mã hóa phải được cấu hình theo chính sách của tổ chức.

**environments/staging/main.tf**

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

data "aws_caller_identity" "effective" {}

module "storage" {
  source = "../../modules/storage"

  bucket_name = var.bucket_name
  environment = var.environment
}

output "execution_identity_arn" {
  description = "Danh tính mà AWS provider thực sự sử dụng"
  value       = data.aws_caller_identity.effective.arn
}

output "storage_bucket_name" {
  description = "Bucket của môi trường staging"
  value       = module.storage.bucket_name
}
```

Provider assume role staging sau khi nhận credentials nguồn từ AWS profile hoặc cơ chế workload identity của runner. Data source `aws_caller_identity.effective` cho biết danh tính mà provider đang sử dụng sau khi áp dụng cấu hình assume role.

**environments/staging/variables.tf**

```hcl
variable "aws_region" {
  type        = string
  description = "AWS region triển khai staging"
}

variable "deployment_role_arn" {
  type        = string
  description = "ARN của role chỉ triển khai tài nguyên staging"
}

variable "bucket_name" {
  type        = string
  description = "Tên bucket staging, phải duy nhất toàn AWS"
}

variable "environment" {
  type        = string
  description = "Tên môi trường"
  default     = "staging"
}
```

**environments/staging/staging.tfvars**

```hcl
aws_region          = "ap-southeast-1"
deployment_role_arn = "arn:aws:iam::111122223333:role/TerraformStagingDeploymentRole"
bucket_name         = "company-demo-staging-unique-name"
environment         = "staging"
```

Các ARN và tên bucket ở trên là giá trị minh họa. Thay bằng tài khoản, role và tên bucket được cấp cho môi trường của bạn. ARN role không phải secret, nhưng vẫn cần được review vì nó xác định đích triển khai.

## 6. Cấu hình root module production

Root module production có cấu trúc và mã nguồn tương tự staging. Sự khác biệt nằm ở backend key, role, bucket name và biến môi trường.

**environments/production/backend.tf**

```hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {}
}
```

**environments/production/backend.hcl**

```hcl
bucket       = "company-terraform-state"
key          = "terraform/production/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

**environments/production/main.tf**

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

data "aws_caller_identity" "effective" {}

module "storage" {
  source = "../../modules/storage"

  bucket_name = var.bucket_name
  environment = var.environment
}

output "execution_identity_arn" {
  description = "Danh tính mà AWS provider thực sự sử dụng"
  value       = data.aws_caller_identity.effective.arn
}

output "storage_bucket_name" {
  description = "Bucket của môi trường production"
  value       = module.storage.bucket_name
}
```

**environments/production/variables.tf**

```hcl
variable "aws_region" {
  type        = string
  description = "AWS region triển khai production"
}

variable "deployment_role_arn" {
  type        = string
  description = "ARN của role chỉ triển khai tài nguyên production"
}

variable "bucket_name" {
  type        = string
  description = "Tên bucket production, phải duy nhất toàn AWS"
}

variable "environment" {
  type        = string
  description = "Tên môi trường"
  default     = "production"
}
```

**environments/production/production.tfvars**

```hcl
aws_region          = "ap-southeast-1"
deployment_role_arn = "arn:aws:iam::111122223333:role/TerraformProductionDeploymentRole"
bucket_name         = "company-demo-production-unique-name"
environment         = "production"
```

Không dùng chung bucket name giữa hai môi trường. Dù module giống nhau, tên bucket là định danh toàn cục và mỗi state cần quản lý một đối tượng khác nhau.

## 7. Thiết kế quyền backend và quyền triển khai độc lập

Đây là phần quan trọng nhất của bài thực hành. Có hai hoạt động xác thực riêng:

- **Backend xác thực khi Terraform init và truy cập state.** Với S3 backend, Terraform CLI sử dụng AWS credential chain của tiến trình đang chạy để đọc/ghi object state và lock file.
- **AWS provider xác thực khi refresh, plan và apply resource.** Provider có thể dùng cùng credential nguồn rồi assume role môi trường đã khai báo trong HCL.

Khối `provider "aws"` không tự cấp quyền cho backend. Vì vậy, cấu hình `assume_role` trong provider không thay thế quyền S3 mà runner cần có để khởi tạo và truy cập backend.

### Danh tính cho từng môi trường

| Thành phần | Staging | Production |
| --- | --- | --- |
| Runner identity | `TerraformStagingRunner` | `TerraformProductionRunner` |
| Backend key được phép | `terraform/staging/terraform.tfstate` và lock file tương ứng | `terraform/production/terraform.tfstate` và lock file tương ứng |
| Deployment role được assume | `TerraformStagingDeploymentRole` | `TerraformProductionDeploymentRole` |
| Quyền tài nguyên | Chỉ tài nguyên staging cần quản lý | Chỉ tài nguyên production cần quản lý |
| Pipeline | Có thể chạy sau commit hoặc theo lịch kiểm thử | Yêu cầu review và phê duyệt riêng |

Runner staging cần quyền liệt kê bucket theo prefix staging và các thao tác cần thiết trên state object cùng lock object của staging. Với S3 native lock file, lock object có hậu tố `.tflock`; runner cần quyền đọc, ghi và xóa lock object để hoàn tất vòng đời khóa. Runner không được có quyền đọc hoặc ghi object state production.

Runner production có quyền tương ứng nhưng chỉ trên prefix production. Chính sách bucket/IAM nên giới hạn:

- `s3:ListBucket` theo prefix state của môi trường tương ứng.
- `s3:GetObject` và `s3:PutObject` trên đúng state object.
- Các quyền cần thiết cho lock object, gồm đọc, ghi và xóa lock file.
- Quyền KMS phù hợp nếu bucket dùng khóa KMS do khách hàng quản lý.
- `sts:AssumeRole` chỉ tới deployment role của chính môi trường đó.

Deployment role staging và production cần trust policy chỉ cho runner identity tương ứng assume. Quyền tài nguyên của deployment role phải được giới hạn theo loại API, account, region, tên hoặc tag tài nguyên khi dịch vụ hỗ trợ. Không cấp `AdministratorAccess` chỉ để làm cho ví dụ chạy được.

Mô hình luồng xác thực:

```mermaid
flowchart LR
    A[Staging runner] -->|S3 staging key| B[Staging state]
    A -->|STS AssumeRole| C[Staging deployment role]
    C --> D[Staging AWS resources]
    E[Production runner] -->|S3 production key| F[Production state]
    E -->|STS AssumeRole| G[Production deployment role]
    G --> H[Production AWS resources]
    A -. no access .-> F
    E -. no access .-> B
    C -. cannot assume .-> G
    G -. cannot assume .-> C
```

Nếu bucket backend dùng một vai trò backend riêng, có thể cấu hình assume role ở backend theo khả năng của S3 backend. Khi đó phải phân biệt thêm danh tính backend role với deployment role. Trong bài này, runner identity trực tiếp truy cập state của môi trường mình và provider assume deployment role tương ứng để giữ mô hình dễ kiểm tra.

### Kiểm tra quyền theo nguyên tắc từ chối mặc định

Trước khi chạy Terraform, xác nhận:

- Runner staging không đọc được state key production.
- Runner production không đọc được state key staging.
- Runner staging chỉ assume được staging deployment role.
- Runner production chỉ assume được production deployment role.
- Deployment role không có quyền thay đổi tài nguyên thuộc môi trường còn lại.
- Người review production có thể xem plan nhưng quyền apply vẫn được giới hạn theo quy trình phê duyệt.

Có thể dùng IAM policy simulator, kiểm tra trust policy và CloudTrail để xác minh quyền. Không cần thử ghi vào state production bằng danh tính staging; phép thử quyền đọc hoặc mô phỏng policy là đủ để xác nhận ranh giới mà không gây thay đổi.

## 8. Cấu hình AWS profile cho môi trường local

Khi thực hành trên máy cá nhân, AWS CLI có thể khai báo hai profile dùng hai danh tính nguồn khác nhau:

```ini
[profile terraform-staging]
role_arn = arn:aws:iam::111122223333:role/TerraformStagingRunner
source_profile = developer
region = ap-southeast-1

[profile terraform-production]
role_arn = arn:aws:iam::111122223333:role/TerraformProductionRunner
source_profile = developer
region = ap-southeast-1
```

Ví dụ này giả định profile `developer` có quyền xác thực ban đầu và chỉ được phép assume các runner role đã được cấp. Trong CI/CD, nên dùng OIDC/workload identity hoặc cơ chế credential ngắn hạn của nền tảng thay vì lưu access key dài hạn.

Profile chỉ là cách chọn credential. Quyền độc lập được bảo đảm bởi IAM policy, trust policy và quyền backend thực tế. Đặt tên profile là `terraform-staging` không tự ngăn profile đó truy cập production nếu IAM vẫn cấp quyền.

## 9. Khởi tạo và lập plan cho staging

Mở terminal tại thư mục staging:

```shell
cd environments/staging
export AWS_PROFILE=terraform-staging

terraform init -backend-config=backend.hcl
terraform validate
terraform plan -var-file=staging.tfvars -out=staging.tfplan
terraform show staging.tfplan
```

Lần `init` đầu tiên sẽ cấu hình backend theo key staging và tải provider. Lock file `.terraform.lock.hcl` được tạo trong root module; hãy review và commit lock file để các lần chạy sau dùng cùng dependency đã chọn. Nếu dự án đã có lock file được review, giữ nguyên và không nâng cấp provider ngoài kế hoạch.

Trước khi apply, kiểm tra:

1. Backend key là `terraform/staging/terraform.tfstate`.
2. Workspace là workspace dự kiến, thông thường là `default` trong mô hình này.
3. Plan chỉ tạo bucket có tên staging.
4. Output `execution_identity_arn` cho biết provider đang dùng staging deployment role.
5. Không có resource production hoặc state key production xuất hiện trong plan.

Chỉ sau khi review plan và xác nhận tài khoản, role, region và tài nguyên đích, mới áp dụng:

```shell
terraform apply staging.tfplan
terraform output
terraform state list
```

Giữ nguyên `AWS_PROFILE=terraform-staging` trong toàn bộ lần chạy. Không tạo plan bằng profile staging rồi áp dụng trong terminal đã chuyển sang profile production.

## 10. Khởi tạo và lập plan cho production

Mở terminal riêng tại thư mục production:

```shell
cd environments/production
export AWS_PROFILE=terraform-production

terraform init -backend-config=backend.hcl
terraform validate
terraform plan -var-file=production.tfvars -out=production.tfplan
terraform show production.tfplan
```

Trước khi apply, xác nhận:

1. Backend key là `terraform/production/terraform.tfstate`.
2. Provider assume đúng production deployment role.
3. Plan chỉ tác động bucket production.
4. Không có thay đổi ngoài dự kiến hoặc thao tác thay thế/xóa.
5. Plan được review và phê duyệt theo quy trình production.

Sau phê duyệt, dùng đúng credential production để áp dụng:

```shell
terraform apply production.tfplan
terraform output
terraform state list
```

Trong CI, mỗi pipeline nên có runner identity và secret/credential binding riêng. Không truyền profile hoặc credential staging sang job production. Artifact plan production cần được lưu ở nơi được bảo vệ và chỉ được áp dụng theo đúng commit, cấu hình và danh tính đã tạo plan.

## 11. Kiểm tra hai môi trường thực sự độc lập

Hoàn thành triển khai chưa đủ để chứng minh ranh giới an toàn. Cần xác minh cả state lẫn quyền:

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| State staging | Chứa địa chỉ resource của bucket staging |
| State production | Chứa địa chỉ resource của bucket production |
| Backend key staging | Chỉ runner staging được phép truy cập theo policy |
| Backend key production | Chỉ runner production được phép truy cập theo policy |
| Provider identity staging | ARN kết thúc bằng role staging đã khai báo |
| Provider identity production | ARN kết thúc bằng role production đã khai báo |
| Plan staging | Không đề xuất thay đổi resource production |
| Plan production | Không đề xuất thay đổi resource staging |
| Trust policy | Mỗi runner chỉ assume role tương ứng |
| Pipeline | Production có bước review/phê duyệt riêng |

Chạy các lệnh đọc trong đúng thư mục và profile để xem state:

```shell
# Tại environments/staging
export AWS_PROFILE=terraform-staging
terraform workspace show
terraform state list
terraform output execution_identity_arn

# Tại environments/production
export AWS_PROFILE=terraform-production
terraform workspace show
terraform state list
terraform output execution_identity_arn
```

Các lệnh trên chỉ đọc thông tin state và output. Không dùng `terraform state pull` để chia sẻ state thô; state có thể chứa bí mật. Nếu cần kiểm tra nội dung state, thực hiện trong môi trường được kiểm soát và chỉ trích xuất dữ liệu tối thiểu.

Để kiểm tra từ chối truy cập, dùng policy simulator hoặc một danh tính kiểm thử không có quyền đọc key còn lại. Kết quả mong đợi là AccessDenied khi truy cập state của môi trường kia. Không đổi backend production trong thư mục staging để thử nghiệm, vì `terraform init` có thể thay đổi cấu hình backend cục bộ và gây nhầm lẫn trong các lần chạy tiếp theo.

## 12. Quy trình pipeline và phê duyệt

Pipeline nên có các bước giống nhau về kỹ thuật nhưng khác nhau về danh tính, backend config và cổng phê duyệt:

```mermaid
flowchart TD
    A[Commit thay đổi] --> B[Format và validate]
    B --> C{Môi trường}
    C -->|Staging| D[Staging runner identity]
    C -->|Production| E[Production runner identity]
    D --> F[Init staging backend]
    F --> G[Plan staging]
    G --> H[Review staging]
    H --> I[Apply staging]
    E --> J[Init production backend]
    J --> K[Plan production]
    K --> L[Approval production]
    L --> M[Apply production]
```

Các nguyên tắc:

- Mỗi job chỉ nhận credential của môi trường mà job quản lý.
- Backend key và var-file được chọn rõ ràng từ cấu hình pipeline, không suy ra từ chuỗi tùy ý do người dùng nhập.
- Production plan phải được lưu và review trước apply.
- Apply sử dụng đúng saved plan đã được duyệt và cùng phiên bản mã nguồn.
- Pipeline không tự động fallback sang credential môi trường khác khi xác thực thất bại.
- Log ghi lại commit, pipeline run, workspace, backend key đã che thông tin, execution role và artifact plan.
- Hạn chế người có thể tải state hoặc saved plan.
- Khi provider hoặc module được nâng cấp, kiểm tra cả staging và production plan trước khi mở cổng triển khai.

Nếu pipeline chạy đồng thời cho cùng một state, backend locking sẽ tuần tự hóa thao tác ghi. Tuy nhiên, khóa state không thay thế kiểm soát release. Pipeline vẫn cần tránh việc hai plan cũ cùng chờ rồi áp dụng trong bối cảnh hạ tầng đã thay đổi; plan cần được tạo và review trong cùng quy trình phát hành.

## 13. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `terraform init` báo AccessDenied | Runner thiếu quyền đọc/ghi state hoặc lock file | Kiểm tra policy theo đúng bucket, key và hậu tố `.tflock` |
| Staging đọc được state production | Prefix policy hoặc bucket policy cấp quyền quá rộng | Thu hẹp ListBucket condition và quyền object; kiểm tra trust/role của runner |
| Provider báo AccessDenied khi plan | Deployment role thiếu quyền API tài nguyên | Kiểm tra ARN role thực tế, trust policy và policy của role đích |
| Provider dùng sai account | Sai profile nguồn hoặc assume role ARN | Đối chiếu `execution_identity_arn`, biến tfvars và cấu hình runner |
| Hai môi trường cùng tạo một bucket | Tên bucket bị dùng chung hoặc module nhận sai biến | Đặt tên duy nhất và review plan từng môi trường |
| Plan staging hiển thị thay đổi production | Backend key hoặc thư mục root module bị chọn sai | Dừng trước apply; kiểm tra thư mục, backend config và state identity |
| State lock không được giải phóng | Job bị dừng hoặc lock object còn tồn tại | Xác minh không còn tiến trình chạy và xử lý theo quy trình backend; không xóa lock tùy tiện |
| Provider version khác giữa hai môi trường | Lock file không đồng bộ hoặc init upgrade ngoài kế hoạch | Review lock file, chuẩn hóa dependency và tạo lại plan |
| Output hoặc remote state bị lộ | Consumer được cấp quyền đọc state quá rộng | Thu hẹp quyền hoặc công bố dữ liệu tối thiểu qua parameter store/secret manager |

Nếu một lệnh chạy trong môi trường không đúng, dừng trước apply. Không sửa state bằng tay hoặc xóa object state để ép Terraform khởi tạo lại. Xác định backend key, backup và quyền sở hữu trước khi thực hiện bất kỳ thao tác khôi phục nào.

## 14. Dọn dẹp môi trường thực hành

Nếu đã tạo bucket thử nghiệm, chỉ dọn dẹp tài nguyên do bài thực hành tạo và sau khi xác nhận môi trường được phép xóa. Dùng đúng root module và đúng credential của môi trường:

```shell
# Chỉ dùng trong môi trường lab đã được xác nhận có thể xóa.
cd environments/staging
export AWS_PROFILE=terraform-staging
terraform plan -destroy -var-file=staging.tfvars -out=staging-destroy.tfplan
terraform show staging-destroy.tfplan
```

Chỉ chạy `terraform apply staging-destroy.tfplan` sau khi review và xác nhận không còn dữ liệu cần giữ. Thực hiện tương tự với production lab nếu được phép. Không xóa bucket backend state trong quá trình dọn dẹp; backend chứa state và lock file của các môi trường. Không xóa state object để thay thế cho quy trình destroy.

Nếu bucket có object, version hoặc dữ liệu, thao tác destroy có thể thất bại hoặc cần quy trình xóa dữ liệu riêng. Bài thực hành dùng bucket versioning, vì vậy phải xử lý dữ liệu và phiên bản theo chính sách lưu giữ trước khi xóa bucket.

## 15. Tiêu chí hoàn thành bài thực hành

- [ ] Có một module dùng chung và hai root module riêng.
- [ ] Staging và production có backend key riêng.
- [ ] Mỗi backend dùng cơ chế locking được hỗ trợ.
- [ ] Có hai runner identity độc lập.
- [ ] Mỗi runner chỉ truy cập state key của môi trường tương ứng.
- [ ] Có hai deployment role với trust policy giới hạn đúng runner.
- [ ] Provider assume đúng deployment role.
- [ ] Plan staging và production chỉ tác động tài nguyên của môi trường tương ứng.
- [ ] Đã review plan trước apply.
- [ ] Đã xác minh state, output và danh tính provider sau triển khai.
- [ ] Production có cổng review/phê duyệt riêng.
- [ ] State, saved plan và log được bảo vệ như dữ liệu nhạy cảm.

## 16. Câu hỏi tự kiểm tra

1. Vì sao hai root module có thể dùng cùng module con nhưng vẫn cần hai state độc lập?
2. Backend S3 dùng key và lock file riêng giúp tách staging và production như thế nào?
3. Vì sao `assume_role` trong AWS provider không tự cấp quyền truy cập S3 backend?
4. Runner identity và deployment role có trách nhiệm khác nhau ra sao?
5. Những quyền nào cần giới hạn để runner staging không đọc state hoặc assume role production?
6. Vì sao workspace không tự tạo ranh giới bảo mật tương đương với backend key và IAM policy riêng?
7. Khi nào cần review và phê duyệt production plan?
8. Nếu staging plan hiển thị resource production, cần kiểm tra điều gì trước khi làm tiếp?

Một hệ thống hai môi trường chỉ thực sự độc lập khi mã nguồn dùng chung không kéo theo state hoặc quyền thực thi dùng chung. Hãy xem state key, runner identity, provider role, pipeline và cổng phê duyệt như các phần của cùng một thiết kế. Khi mỗi môi trường có phạm vi sở hữu và quyền hạn rõ ràng, nhóm có thể kiểm thử staging thường xuyên mà vẫn giữ production trong quy trình thay đổi riêng.
