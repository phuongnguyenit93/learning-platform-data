# Xây dựng dự án Terraform đầu tiên có biến, locals, output và tài liệu

Một dự án Terraform dễ vận hành cần nhiều hơn một resource chạy được. Cấu hình nên tách đầu vào thành biến, gom các giá trị dẫn xuất vào `locals`, công bố kết quả qua `output` và giải thích cách khởi tạo, kiểm tra, áp dụng cũng như dọn dẹp trong tài liệu. Khi các phần này được tổ chức rõ ràng, người khác có thể hiểu dự án cần gì, thay đổi tham số nào và kiểm tra kết quả ra sao mà không phải đọc từng dòng HCL để suy đoán.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`, bài thực hành này thuộc chương **Thực hành tổng hợp**. Chúng ta sẽ xây dựng một dự án nhỏ tạo một S3 bucket riêng tư trên AWS, bật versioning, mã hóa phía máy chủ và chặn truy cập công khai. Dự án sử dụng biến cho vùng triển khai, tên dự án, môi trường và tag; dùng `locals` để tạo tên bucket và tag thống nhất; dùng output để công bố thông tin cần thiết; đồng thời có README và quy tắc Git để bảo vệ state cùng các tệp nhạy cảm.

## Mục tiêu và sản phẩm cần hoàn thành

Sau bài thực hành, bạn có thể:

- Tạo cấu trúc dự án Terraform có thể khởi tạo và kiểm tra độc lập.
- Khai báo phiên bản Terraform và provider rõ ràng, quản lý dependency lock file.
- Dùng input variables để nhận cấu hình theo môi trường và kiểm tra giá trị đầu vào.
- Dùng `locals` để tạo tên tài nguyên và bộ tag nhất quán.
- Dùng data source để đọc danh tính tài khoản và vùng AWS hiện tại.
- Tạo resource có quan hệ phụ thuộc được thể hiện qua tham chiếu thuộc tính.
- Dùng output để công bố kết quả mà người vận hành cần.
- Viết tài liệu chạy dự án, giải thích quyết định bảo mật và hướng dẫn dọn dẹp.
- Thực hiện quy trình `init`, `fmt`, `validate`, `plan`, `apply`, kiểm tra output và `destroy` có kiểm soát.

Kết quả cuối cùng là một thư mục dự án gồm các tệp:

```text
terraform-private-bucket/
├── versions.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
├── .gitignore
└── README.md
```

Sau lần chạy `terraform init`, Terraform tạo thêm `.terraform/` và `.terraform.lock.hcl`. Thư mục `.terraform/` chứa dữ liệu làm việc cục bộ và không đưa vào Git. Lock file ghi nhận phiên bản provider đã được chọn và nên được commit để các lần khởi tạo sau có thể dùng cùng dependency đã khóa.

## 1. Thiết kế dự án trước khi viết HCL

### Bài toán

Một nhóm cần một bucket để lưu artifact thử nghiệm. Bucket phải có tên xác định theo dự án, môi trường, AWS account và region; bật versioning để giữ các phiên bản object; mã hóa object ở phía máy chủ; và chặn các cấu hình truy cập công khai.

Dự án không tạo object và không cấp quyền truy cập cho ứng dụng. Nó chỉ tạo nền tảng lưu trữ ban đầu với các thiết lập bảo vệ mặc định. Quyền IAM cho workload hoặc người dùng sẽ được thiết kế ở bài học về danh tính và phân quyền.

### Đầu vào, giá trị dẫn xuất và đầu ra

| Thành phần | Dữ liệu trong dự án | Vai trò |
|---|---|---|
| Input variables | AWS region, project, environment, common tags | Cho phép thay đổi cấu hình mà không sửa resource |
| Data sources | AWS caller identity và region hiện tại | Đọc account ID và vùng provider đang sử dụng |
| Local values | Bucket name và bộ tag chung | Tính giá trị dẫn xuất tại một nơi |
| Resources | S3 bucket, versioning, encryption, public access block | Khai báo hạ tầng cần tạo |
| Outputs | Bucket name, ARN, region, trạng thái versioning | Công bố kết quả cho người vận hành hoặc cấu hình khác |
| Documentation | README và ví dụ tfvars | Hướng dẫn chuẩn bị, triển khai, xác minh và dọn dẹp |

Tên bucket được ghép từ tiền tố `tf-lab`, tên dự án, môi trường, account ID và region. Sự kết hợp này giảm nguy cơ trùng tên bucket giữa các tài khoản và vùng khác nhau. Tên vẫn được kiểm soát độ dài để phù hợp giới hạn tên bucket S3.

### Luồng xử lý

```mermaid
flowchart TD
  A[Input variables] --> B[Provider AWS]
  B --> C[Data sources: account và region]
  A --> D[Locals: bucket name và tags]
  C --> D
  D --> E[S3 bucket]
  E --> F[Versioning]
  E --> G[Server-side encryption]
  E --> H[Public access block]
  F --> I[Outputs]
  G --> I
  H --> I
  E --> I
```

Các resource cấu hình versioning, mã hóa và public access block tham chiếu bucket ID. Những tham chiếu này tạo phụ thuộc ngầm trong đồ thị Terraform, nên không cần thêm `depends_on` chỉ để buộc chúng chờ bucket.

## 2. Khai báo phiên bản Terraform và provider

Tạo file `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

`required_version` nêu phiên bản Terraform tối thiểu mà dự án hỗ trợ. Khối `required_providers` xác định provider AWS từ namespace chính thức và giới hạn dải phiên bản tương thích. Ràng buộc `~> 5.0` cho phép các bản phát hành tương thích trong nhánh 5.x, nhưng không tự động chuyển sang 6.x.

Provider sử dụng `var.aws_region`, vì vậy vùng được điều khiển từ input variable. Không ghi access key hoặc secret key trực tiếp vào cấu hình provider. AWS provider có thể lấy danh tính từ AWS CLI profile, biến môi trường, IAM role của máy hoặc cơ chế danh tính được nền tảng CI/CD cấp.

Sau lần `terraform init` đầu tiên, hãy xem `.terraform.lock.hcl` và commit file này cùng mã nguồn. Lock file giúp nhóm thống nhất phiên bản provider đã được chọn và checksum đã xác minh. Khi chủ động nâng provider, hãy cập nhật lock file trong một thay đổi có review.

## 3. Khai báo input variables và kiểm tra đầu vào

Tạo file `variables.tf`:

```hcl
variable "aws_region" {
  description = "AWS region triển khai bucket"
  type        = string
  default     = "ap-southeast-1"
}

variable "project" {
  description = "Tên ngắn của dự án, chỉ dùng chữ thường, số và dấu gạch ngang"
  type        = string
  default     = "starter"

  validation {
    condition = (
      length(var.project) >= 3 &&
      length(var.project) <= 12 &&
      can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.project))
    )
    error_message = "project phải dài 3-12 ký tự, bắt đầu và kết thúc bằng chữ thường hoặc số, chỉ chứa chữ thường, số và dấu gạch ngang."
  }
}

variable "environment" {
  description = "Tên môi trường, ví dụ dev, test hoặc prod"
  type        = string
  default     = "dev"

  validation {
    condition = (
      length(var.environment) >= 3 &&
      length(var.environment) <= 8 &&
      can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.environment))
    )
    error_message = "environment phải dài 3-8 ký tự, bắt đầu và kết thúc bằng chữ thường hoặc số, chỉ chứa chữ thường, số và dấu gạch ngang."
  }
}

variable "common_tags" {
  description = "Các tag bổ sung áp dụng cho tài nguyên"
  type        = map(string)
  default     = {}
}
```

Một input variable có thể có kiểu, mô tả, giá trị mặc định và validation. Kiểu dữ liệu giúp Terraform phát hiện đầu vào không phù hợp; validation diễn đạt ràng buộc riêng của bài toán. Ví dụ, tên project không được chứa dấu cách hoặc chữ hoa vì sẽ được dùng trong tên bucket.

Với `aws_region`, giá trị mặc định là region Singapore. Có thể thay bằng region mà tài khoản được phép sử dụng. Không cần đưa credential vào biến Terraform: credential thuộc cơ chế xác thực của AWS CLI, môi trường chạy hoặc role được cấp.

Nếu một biến không có giá trị mặc định, Terraform sẽ yêu cầu người chạy cung cấp qua `-var`, `-var-file`, biến môi trường `TF_VAR_...` hoặc prompt tương tác. Trong dự án này, các biến đều có mặc định để người học có thể bắt đầu nhanh, nhưng có thể ghi đè bằng tfvars cho từng môi trường.

## 4. Dùng locals và data sources để tạo cấu hình nhất quán

Tạo file `main.tf` với phần đọc thông tin AWS và tính các giá trị dùng chung:

```hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

locals {
  bucket_name = lower(
    "tf-lab-${var.project}-${var.environment}-${data.aws_caller_identity.current.account_id}-${data.aws_region.current.name}"
  )

  common_tags = merge(var.common_tags, {
    Project     = var.project
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}
```

Data source `aws_caller_identity.current` đọc account ID của danh tính mà provider đang sử dụng. Data source `aws_region.current` đọc region hiện tại. Đây là dữ liệu do AWS cung cấp, không phải resource mà dự án tạo ra.

Local value `bucket_name` gom quy tắc đặt tên vào một biểu thức duy nhất. `lower(...)` chuyển tên thành chữ thường. `common_tags` dùng `merge` để kết hợp tag do người chạy cung cấp với các tag bắt buộc của dự án. Các giá trị ở map thứ hai ghi đè key trùng trong map đầu tiên, do đó `Project`, `Environment` và `ManagedBy` luôn giữ giá trị chuẩn của dự án.

`locals` không phải input mới và không lưu dữ liệu bền vững. Chúng là tên cho biểu thức được tính trong quá trình đánh giá cấu hình. Khi cần thay đổi region, project hoặc environment, hãy thay input; Terraform sẽ tính lại local tương ứng.

## 5. Khai báo các resource S3

Tiếp tục trong `main.tf`, thêm resource bucket:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket        = local.bucket_name
  force_destroy = false

  tags = local.common_tags
}
```

`force_destroy = false` yêu cầu bucket phải rỗng trước khi xóa. Đây là lựa chọn phù hợp cho bài thực hành vì tránh xóa object ngoài ý muốn nếu bucket đã được sử dụng. Khi có dữ liệu, cần có quy trình sao lưu và dọn dẹp riêng.

### Bật versioning

```hcl
resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

Versioning giữ các phiên bản object khi object được ghi đè hoặc xóa theo cơ chế versioning của S3. Nó giúp khôi phục một số thay đổi dữ liệu, nhưng không thay thế backup độc lập, retention policy hoặc kiểm soát quyền xóa phiên bản.

### Bật mã hóa phía máy chủ

```hcl
resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

Cấu hình này yêu cầu S3 mã hóa object phía máy chủ bằng SSE-S3. Nếu tổ chức yêu cầu khóa do khách hàng quản lý, có thể chọn SSE-KMS và bổ sung cấu hình KMS, quyền sử dụng key, vòng đời key cùng quy trình phục hồi. Bài thực hành dùng SSE-S3 để tập trung vào cấu trúc dự án và các thành phần Terraform cơ bản.

### Chặn truy cập công khai

```hcl
resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
```

Bốn thiết lập này chặn hoặc vô hiệu hóa các cơ chế có thể làm bucket hoặc object trở nên công khai thông qua ACL hay bucket policy. Chúng không tự tạo quyền truy cập cho ứng dụng. Nếu sau này workload cần đọc hoặc ghi object, hãy cấp quyền IAM tối thiểu cho đúng danh tính và đúng ARN.

Các resource cấu hình versioning, encryption và public access block đều tham chiếu `aws_s3_bucket.artifacts.id`. Terraform suy ra thứ tự tạo từ các tham chiếu này. Khi thay đổi bucket, đồ thị cũng cho phép Terraform xác định các cấu hình liên quan cần cập nhật.

## 6. Công bố kết quả bằng outputs

Tạo file `outputs.tf`:

```hcl
output "bucket_name" {
  description = "Tên bucket artifact được tạo"
  value       = aws_s3_bucket.artifacts.bucket
}

output "bucket_arn" {
  description = "ARN của bucket artifact"
  value       = aws_s3_bucket.artifacts.arn
}

output "bucket_region" {
  description = "AWS region đang triển khai"
  value       = data.aws_region.current.name
}

output "bucket_versioning_status" {
  description = "Trạng thái versioning của bucket"
  value       = aws_s3_bucket_versioning.artifacts.versioning_configuration[0].status
}

output "public_access_blocked" {
  description = "Cho biết cả bốn thiết lập chặn truy cập công khai đang bật"
  value = (
    aws_s3_bucket_public_access_block.artifacts.block_public_acls &&
    aws_s3_bucket_public_access_block.artifacts.ignore_public_acls &&
    aws_s3_bucket_public_access_block.artifacts.block_public_policy &&
    aws_s3_bucket_public_access_block.artifacts.restrict_public_buckets
  )
}
```

Output tạo giao diện có tên cho kết quả quan trọng. Người vận hành có thể đọc bucket name hoặc ARN mà không phải tra cứu resource trong state. Một module gọi dự án này cũng có thể nhận output nếu dự án được chuyển thành module con.

Chỉ công bố các giá trị consumer thực sự cần. Không đưa password, token hoặc private key vào output. Đánh dấu output là `sensitive = true` có thể ẩn giá trị trong một số đầu ra CLI, nhưng giá trị vẫn có thể tồn tại trong state và saved plan; không xem thuộc tính đó là cơ chế mã hóa.

## 7. Tạo file giá trị mẫu và Git ignore

Tạo `terraform.tfvars.example`:

```hcl
aws_region  = "ap-southeast-1"
project     = "starter"
environment = "dev"

common_tags = {
  Owner       = "platform-team"
  CostCenter  = "training"
  DataClass   = "non-production"
}
```

Đây là file ví dụ để người khác sao chép và chỉnh sửa. Terraform không tự động nạp file có hậu tố `.example`. Khi chạy cục bộ, sao chép thành `terraform.tfvars` rồi sửa các giá trị phù hợp.

Tạo `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
terraform.tfvars
*.auto.tfvars
!terraform.tfvars.example
```

Các tệp state, saved plan và tfvars có thể chứa dữ liệu nhạy cảm hoặc thông tin nội bộ, vì vậy không commit chúng. Giữ `.terraform.lock.hcl` trong Git: đây là lock file dependency cần review và chia sẻ giữa các thành viên. Không thêm quy tắc ignore cho lock file.

Trong dự án học tập, Terraform mặc định dùng local backend nếu không khai báo backend khác. State local vẫn cần được bảo vệ và không commit. Khi chuyển sang nhóm hoặc pipeline dùng chung, hãy cấu hình remote backend được tổ chức phê duyệt, mã hóa, phân quyền và cơ chế locking phù hợp. Backend configuration có thể cần xử lý riêng vì Terraform khởi tạo backend trong `terraform init`.

## 8. Viết README để người khác có thể vận hành dự án

Tạo file `README.md` ở thư mục dự án. Một README tối thiểu nên giải thích mục đích, tài nguyên được tạo, yêu cầu, biến đầu vào, cách triển khai, cách xác minh và cách dọn dẹp.

Ví dụ nội dung:

````markdown
# Terraform Private Bucket

## Mục đích

Tạo một S3 bucket riêng tư cho artifact thử nghiệm. Bucket bật versioning,
mã hóa SSE-S3 và chặn truy cập công khai.

## Tài nguyên

- S3 bucket với tên dựa trên project, environment, AWS account và region
- S3 versioning
- Server-side encryption bằng SSE-S3
- Public access block

## Yêu cầu

- Terraform >= 1.5.0
- AWS CLI đã cấu hình danh tính được phép tạo và quản lý S3 bucket
- AWS provider 5.x theo ràng buộc trong versions.tf

## Đầu vào

| Biến | Mặc định | Mô tả |
|---|---|---|
| aws_region | ap-southeast-1 | AWS region |
| project | starter | Tên ngắn của dự án |
| environment | dev | Môi trường |
| common_tags | {} | Tag bổ sung |

## Triển khai

1. Sao chép terraform.tfvars.example thành terraform.tfvars.
2. Chọn AWS profile hoặc cơ chế danh tính phù hợp.
3. Chạy terraform init.
4. Chạy terraform fmt -recursive và terraform validate.
5. Tạo plan bằng terraform plan -out=tfplan.
6. Đọc plan bằng terraform show tfplan.
7. Sau khi review, chạy terraform apply tfplan.

## Kiểm tra

- Đọc bucket name bằng terraform output -raw bucket_name.
- Đọc ARN bằng terraform output -raw bucket_arn.
- Xác nhận versioning status là Enabled.
- Xác nhận public_access_blocked là true.
- Có thể kiểm tra cấu hình trên AWS Console hoặc AWS CLI bằng danh tính chỉ đọc.

## Dọn dẹp

Sau khi chắc chắn bucket không chứa object cần giữ, chạy terraform destroy
và review plan trước khi xác nhận. force_destroy=false yêu cầu bucket rỗng.
Không xóa state thủ công để thay cho quy trình destroy.
````

README cần phản ánh cấu hình thực tế của repository. Khi thêm biến, resource, backend hoặc yêu cầu mới, cập nhật tài liệu cùng thay đổi đó. Một README cũ có thể khiến người vận hành dùng sai region, thiếu biến hoặc bỏ qua điều kiện dọn dẹp.

## 9. Khởi tạo và kiểm tra dự án

Trước khi chạy Terraform, hãy chuẩn bị AWS identity có quyền tối thiểu cần thiết để tạo và cấu hình S3 bucket. Trong môi trường cá nhân có thể dùng AWS CLI profile. Trong CI/CD nên ưu tiên cơ chế danh tính ngắn hạn hoặc role được cấp cho runner thay vì lưu access key lâu dài.

Ví dụ trên Bash:

```bash
export AWS_PROFILE="training"
aws sts get-caller-identity
```

Ví dụ trên PowerShell:

```powershell
$env:AWS_PROFILE = "training"
aws sts get-caller-identity
```

Các lệnh trên giúp xác nhận AWS CLI đang dùng danh tính nào trước khi Terraform thực hiện thay đổi. Chúng không thay thế việc review quyền của identity.

### Bước 1: Chuẩn bị tfvars

Sao chép file mẫu:

```bash
cp terraform.tfvars.example terraform.tfvars
```

Trên PowerShell:

```powershell
Copy-Item terraform.tfvars.example terraform.tfvars
```

Chỉnh `terraform.tfvars` nếu cần thay region, project, environment hoặc tag. Không đưa credential vào file này.

### Bước 2: Khởi tạo provider

```bash
terraform init
```

Terraform đọc cấu hình, tải provider theo ràng buộc và tạo hoặc cập nhật `.terraform.lock.hcl`. Kiểm tra thay đổi lock file trước khi commit. Nếu làm việc trong nhóm, mọi thành viên nên dùng lock file được review chung.

### Bước 3: Format và validate

```bash
terraform fmt -recursive
terraform validate
```

`fmt` chuẩn hóa cách trình bày HCL. `validate` kiểm tra cấu trúc, kiểu và tính hợp lệ nội bộ của cấu hình sau khi khởi tạo provider. Hai lệnh này không chứng minh identity có quyền tạo tài nguyên trên AWS và cũng không thay thế plan.

### Bước 4: Tạo và review plan

```bash
terraform plan -out=tfplan
terraform show tfplan
```

Plan dự kiến tạo bucket cùng ba resource cấu hình liên quan: versioning, mã hóa và public access block. Data source đọc account identity và region để tính tên bucket. Hãy kiểm tra region, tên bucket, tag, các thiết lập bảo vệ và mọi thao tác destroy hoặc replace ngoài dự kiến.

Saved plan có thể chứa giá trị nhạy cảm và dữ liệu cấu hình. Bảo vệ `tfplan` như một artifact nhạy cảm; không commit hoặc tải lên kho chia sẻ rộng.

### Bước 5: Apply plan đã review

```bash
terraform apply tfplan
```

Khi truyền một saved plan, Terraform áp dụng các hành động đã ghi trong plan đó. Nếu cấu hình hoặc điều kiện môi trường thay đổi sau khi tạo plan, plan có thể không còn hợp lệ và cần tạo lại. Không dùng `-auto-approve` để bỏ qua bước xem xét trong quy trình học tập này.

### Bước 6: Đọc outputs và kiểm tra state

```bash
terraform output
terraform output -raw bucket_name
terraform output -raw bucket_arn
terraform state list
```

Kết quả cần có tên bucket, ARN, region, versioning là `Enabled` và `public_access_blocked` là `true`. State list nên thể hiện bucket và ba resource cấu hình. State là dữ liệu quản lý quan trọng; không sửa trực tiếp file state bằng trình soạn thảo.

Có thể xác minh thêm bằng AWS Console hoặc AWS CLI với identity chỉ đọc. Hãy kiểm tra bucket có public access block bật đủ bốn thuộc tính, versioning đang Enabled và encryption mặc định là AES256.

## 10. Dọn dẹp và quản lý vòng đời dự án

Khi không còn cần bucket, trước tiên xác nhận không có object hoặc version cần giữ. Vì resource đặt `force_destroy = false`, Terraform không tự xóa bucket đang chứa object. Nếu bucket đã có dữ liệu, hãy thực hiện quy trình lưu trữ hoặc xóa dữ liệu theo chính sách của tổ chức.

Tạo plan destroy để review:

```bash
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
```

Nếu plan chỉ xóa đúng bucket thử nghiệm và các cấu hình liên quan, thực hiện:

```bash
terraform apply destroy.tfplan
```

Không xóa file state trước khi destroy. Terraform cần state để biết những đối tượng nào đang được quản lý và ánh xạ chúng với resource trong cấu hình. Sau khi hạ tầng đã được dọn dẹp, có thể xóa bản tfvars và saved plan tạm theo quy định của môi trường.

Nếu dự án được dùng lâu dài, cần cân nhắc remote backend, versioning cho state, phân quyền truy cập, locking, backup và quy trình khôi phục state. Đừng chuyển một dự án nhóm sang backend dùng chung chỉ bằng cách sao chép file state; hãy thực hiện migration có kế hoạch và review.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Bucket name đã tồn tại | Tên S3 bucket có phạm vi toàn cầu hoặc tên đầu vào trùng | Kiểm tra account, region, project và environment; điều chỉnh đầu vào để tạo tên khác |
| AccessDenied khi plan/apply | Identity thiếu quyền đọc data source hoặc tạo resource | Xác nhận caller identity và cấp quyền tối thiểu cần thiết |
| Validation báo project/environment không hợp lệ | Có chữ hoa, dấu cách, ký tự khác hoặc độ dài vượt giới hạn | Sửa tfvars theo thông báo validation |
| Provider không khởi tạo | Chưa cấu hình credential, profile sai hoặc thiếu quyền truy cập | Kiểm tra AWS profile và cơ chế cấp danh tính |
| Plan hiển thị nhiều giá trị chưa biết | Dữ liệu phụ thuộc chỉ có sau khi resource được tạo | Xem lại data source và tham chiếu; xác định đây có phải hành vi mong muốn |
| Không xóa được bucket | Bucket còn object hoặc object version | Kiểm tra dữ liệu và thực hiện quy trình lưu trữ/xóa được phê duyệt |
| Khác biệt giữa máy cá nhân và CI | Khác profile, region, biến môi trường, provider lock hoặc workspace | So sánh identity, input, phiên bản Terraform/provider và lock file |

Khi chẩn đoán, ghi lại phiên bản Terraform, provider, region, identity đã dùng, lệnh thực thi và phần lỗi liên quan. Không đưa credential, state hoặc saved plan vào ticket công khai.

## 12. Mở rộng bài thực hành

Sau khi dự án cơ bản chạy được, có thể mở rộng theo các hướng sau:

1. Thêm biến `bucket_name_suffix` hoặc `data_retention_days` với validation phù hợp, rồi giải thích vì sao cần biến đó.
2. Thêm lifecycle configuration để quản lý vòng đời object theo yêu cầu lưu trữ. Review tác động trước khi áp dụng vì lifecycle có thể chuyển hoặc xóa dữ liệu.
3. Tạo module con cho bucket và truyền `project`, `environment`, `common_tags` qua input.
4. Thêm output có cấu trúc cho consumer, nhưng chỉ công bố dữ liệu thực sự cần thiết.
5. Tích hợp pipeline gồm `fmt`, `validate`, `plan`, lưu plan an toàn và bước phê duyệt trước apply.
6. Chuyển state sang remote backend được phê duyệt, thiết lập locking và phân quyền theo nhóm vận hành.

Với mỗi phần mở rộng, hãy cập nhật README, kiểm tra plan và mô tả cách dọn dẹp. Không thêm resource chỉ để làm dự án lớn hơn; mỗi thành phần cần có mục đích và chủ sở hữu rõ ràng.

## Tự kiểm tra

1. Vì sao region, project và environment nên là input variables thay vì viết trực tiếp vào resource?
2. Giá trị nào phù hợp để đặt trong `locals`, và vì sao không nên dùng local để lưu bí mật?
3. Các tham chiếu bucket ID trong resource versioning, encryption và public access block tạo ra quan hệ gì trong đồ thị Terraform?
4. Vì sao `.terraform.lock.hcl` nên được commit nhưng `.terraform/`, state và saved plan không nên commit?
5. Khi nào cần dùng remote backend và locking thay vì để state local?
6. Trước khi chạy `terraform destroy`, cần kiểm tra những gì để tránh mất dữ liệu?

Một dự án được xem là hoàn thành khi người khác có thể đọc README, cung cấp đầu vào, khởi tạo provider, validate, review plan, apply, xác minh outputs và dọn dẹp tài nguyên theo đúng trình tự mà không cần đoán các bước còn thiếu.
