# Tách cấu hình lặp thành module có examples và kiểm thử

Khi nhiều môi trường hoặc ứng dụng cần cùng một kiểu hạ tầng, việc sao chép các resource block giữa nhiều thư mục Terraform tạo ra cấu hình lặp và khó duy trì. Một thay đổi bảo mật có thể phải sửa ở nhiều nơi; nếu một môi trường bị bỏ sót, các cấu hình dần khác nhau dù ban đầu được tạo từ cùng một mẫu. Terraform module giúp đóng gói phần cấu hình dùng chung thành một giao diện có input, output và hành vi được kiểm thử.

Bài thực hành này xây dựng một module S3 bucket có baseline bảo mật dùng lại được. Module cung cấp mã hóa server-side, chặn public access, kiểm soát ownership, versioning và lifecycle expiration tùy chọn. Hai ví dụ dev và production tiêu thụ cùng module với input khác nhau. Bộ kiểm thử dùng mock provider để kiểm tra contract, default values và validation mà không cần tạo tài nguyên cloud.

Mục tiêu không phải biến mọi dòng HCL thành module. Một module tốt có ranh giới trách nhiệm rõ, input chỉ đại diện cho những khác biệt thực sự cần cấu hình, output có ý nghĩa với consumer và examples cho thấy cách sử dụng. Tests bảo vệ hành vi công khai của module; chúng không thay thế integration test hoặc review plan trên cloud thật.

Sau bài học này, người học có thể:

- Nhận diện cấu hình lặp phù hợp để tách thành module.
- Phân biệt module root và child module.
- Thiết kế input/output contract và defaults có chủ đích.
- Tách resource implementation khỏi cấu hình của từng môi trường.
- Tạo examples để minh họa cách consumer gọi module.
- Viết Terraform tests với mock provider.
- Kiểm tra default behavior, optional resources và variable validation.
- Refactor resource hiện có sang module mà không vô tình tạo replacement.
- Pin module source/version và quản lý dependency trong CI.
- Đánh giá khi nào nên dùng module, khi nào nên giữ cấu hình trực tiếp.

## 1. Bài toán: cùng một cấu hình được sao chép nhiều lần

Giả sử ba ứng dụng cần S3 bucket để lưu artifact, log hoặc dữ liệu xuất. Mỗi bucket đều cần:

- Chặn public access ở cả bốn tùy chọn.
- Bật server-side encryption.
- Áp dụng bucket owner enforced để tránh ACL ownership ambiguity.
- Bật versioning theo chính sách của môi trường.
- Gắn tags để phân bổ chi phí và xác định owner.
- Có thể cấu hình expiration cho prefix chứa dữ liệu tạm.

Nếu mỗi môi trường tự khai báo toàn bộ resource, cùng một baseline được lặp lại. Khi tổ chức thay đổi encryption hoặc public access policy, mọi bản sao cần được cập nhật đồng bộ.

Ví dụ cấu hình lặp rút gọn:

```hcl
resource "aws_s3_bucket" "dev_assets" {
  bucket = "orders-dev-assets-example"
}

resource "aws_s3_bucket_public_access_block" "dev_assets" {
  bucket                  = aws_s3_bucket.dev_assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket" "prod_assets" {
  bucket = "orders-prod-assets-example"
}

resource "aws_s3_bucket_public_access_block" "prod_assets" {
  bucket                  = aws_s3_bucket.prod_assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Hai môi trường có cùng cấu trúc nhưng khác tên bucket và các tham số riêng. Nếu phải lặp thêm versioning, encryption, ownership controls và lifecycle, chi phí bảo trì tăng nhanh.

### Khi nào cấu hình lặp đáng được tách?

Nên cân nhắc module khi:

- Nhiều root modules có cùng nhóm resource và cùng lifecycle.
- Các resource thường được thay đổi cùng nhau.
- Có một contract đầu vào ổn định, có thể diễn đạt bằng variables.
- Cần chuẩn hóa security, tags, naming hoặc observability.
- Có thể mô tả hành vi mong đợi bằng examples và tests.

Không nên tạo module chỉ vì hai block có vài dòng giống nhau. Nếu resource có lifecycle, owner hoặc policy khác nhau, ép chúng vào một module tổng quát có thể tạo nhiều flags khó hiểu và làm module khó bảo trì hơn.

## 2. Thiết kế ranh giới module

Trong dự án này, module `secure_bucket` chịu trách nhiệm tạo một bucket cùng các cấu hình bảo vệ đi kèm. Consumer quyết định tên bucket, environment, tags, có bật versioning hay không và có cần lifecycle expiration hay không.

Ranh giới trách nhiệm:

| Thành phần | Trách nhiệm |
| --- | --- |
| Module `secure_bucket` | Tạo bucket và áp dụng baseline encryption, public access block, ownership controls, versioning. |
| Example `dev` | Chọn tên, region, tags và lifecycle cho môi trường phát triển. |
| Example `production` | Chọn tên, region, retention/lifecycle và tags cho production. |
| Tests | Xác minh contract và các hành vi được module cam kết. |
| CI | Chạy format, validate, tests và plan cho examples theo dependency đã pin. |

### Một module nên có một mục đích dễ mô tả

`secure_bucket` tạo một bucket có baseline bảo mật. Module không tự tạo VPC, IAM users, application deployment hoặc toàn bộ account. Nếu thêm nhiều trách nhiệm không liên quan, module sẽ trở thành một mini-platform khó tái sử dụng.

### Inputs nên thể hiện khác biệt có ý nghĩa

Inputs của module:

- `bucket_name`: tên bucket bắt buộc.
- `environment`: môi trường triển khai.
- `tags`: tags do consumer cung cấp.
- `versioning_enabled`: bật versioning, mặc định `true`.
- `force_destroy`: cho phép xóa bucket còn object, mặc định `false`.
- `expiration_days`: số ngày giữ object trong lifecycle rule; `null` nghĩa là không tạo rule expiration.
- `lifecycle_prefix`: prefix áp dụng expiration.

Không đưa mọi thuộc tính provider thành input ngay từ đầu. Chỉ mở input khi consumer thật sự cần điều khiển khác biệt đó. Defaults phải an toàn và dễ hiểu.

## 3. Cấu trúc repository cho module, examples và tests

Một layout tham khảo:

```text
terraform-module-lab/
├── modules/
│   └── secure_bucket/
│       ├── versions.tf
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── tests/
│           └── secure_bucket.tftest.hcl
├── examples/
│   ├── dev/
│   │   ├── versions.tf
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── terraform.tfvars.example
│   └── production/
│       ├── versions.tf
│       ├── main.tf
│       ├── variables.tf
│       └── terraform.tfvars.example
└── .gitignore
```

Module là child module khi được gọi từ example root module. Mỗi thư mục trong `examples` là một root module riêng, có thể có backend, provider configuration và lock file riêng khi được khởi tạo.

### Vì sao examples là root modules riêng?

Examples cho thấy consumer thực sự sử dụng module như thế nào. Chúng giúp người review nhìn được:

- Source path hoặc registry source.
- Provider requirements và cấu hình region.
- Inputs cần thiết.
- Outputs mà consumer sử dụng.
- Cách các môi trường khác nhau dùng chung module.

Examples cũng có thể được validate/plan trong CI. Không nên để ví dụ chỉ là các snippet rời rạc không thể khởi tạo trong một root module.

## 4. Tạo module `secure_bucket`

Các ví dụ sau dùng AWS provider 5.x để minh họa. Trong dự án thực tế, pin Terraform CLI/provider theo phiên bản tổ chức đã kiểm thử và commit `.terraform.lock.hcl` của từng root module.

### `modules/secure_bucket/versions.tf`

```hcl
terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
```

Terraform 1.7 trở lên hỗ trợ mock providers trong Terraform tests. Constraint provider cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc `~>`; lock file sẽ ghi phiên bản cụ thể đã được chọn.

### `modules/secure_bucket/variables.tf`

```hcl
variable "bucket_name" {
  description = "Tên S3 bucket duy nhất trên phạm vi AWS partition."
  type        = string

  validation {
    condition = (
      length(var.bucket_name) >= 3 &&
      length(var.bucket_name) <= 63 &&
      can(regex("^[a-z0-9][a-z0-9.-]*[a-z0-9]$", var.bucket_name)) &&
      !strcontains(var.bucket_name, "..")
    )
    error_message = "bucket_name phải dài 3-63 ký tự, dùng chữ thường, số, dấu chấm hoặc gạch nối và không có hai dấu chấm liên tiếp."
  }
}

variable "environment" {
  description = "Môi trường sử dụng bucket."
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "tags" {
  description = "Tags bổ sung do consumer cung cấp."
  type        = map(string)
  default     = {}
}

variable "versioning_enabled" {
  description = "Bật S3 bucket versioning."
  type        = bool
  default     = true
}

variable "force_destroy" {
  description = "Cho phép xóa bucket còn object; production nên giữ false."
  type        = bool
  default     = false
}

variable "expiration_days" {
  description = "Số ngày trước khi expiration rule xóa object; null để không tạo rule."
  type        = number
  default     = null

  validation {
    condition = (
      var.expiration_days == null ||
      (var.expiration_days >= 1 && var.expiration_days <= 3650)
    )
    error_message = "expiration_days phải là null hoặc nằm trong khoảng 1-3650."
  }
}

variable "lifecycle_prefix" {
  description = "Prefix object được áp dụng expiration rule; chuỗi rỗng áp dụng toàn bucket."
  type        = string
  default     = ""
}
```

Validation của `bucket_name` trong ví dụ là kiểm tra cơ bản, chưa bao quát toàn bộ quy tắc đặt tên S3 như reserved prefixes/suffixes, IP-style names hoặc các hạn chế theo partition. Với module production, cần bổ sung validation theo quy tắc dịch vụ đang sử dụng hoặc dùng naming policy đã được tổ chức chuẩn hóa.

### `modules/secure_bucket/main.tf`

```hcl
locals {
  common_tags = merge(var.tags, {
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}

resource "aws_s3_bucket" "this" {
  bucket        = var.bucket_name
  force_destroy = var.force_destroy
  tags          = local.common_tags
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket = aws_s3_bucket.this.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "this" {
  bucket = aws_s3_bucket.this.id

  rule {
    object_ownership = "BucketOwnerEnforced"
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

resource "aws_s3_bucket_versioning" "this" {
  bucket = aws_s3_bucket.this.id

  versioning_configuration {
    status = var.versioning_enabled ? "Enabled" : "Suspended"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "this" {
  count  = var.expiration_days == null ? 0 : 1
  bucket = aws_s3_bucket.this.id

  rule {
    id     = "expire-selected-objects"
    status = "Enabled"

    filter {
      prefix = var.lifecycle_prefix
    }

    expiration {
      days = var.expiration_days
    }
  }
}
```

Terraform tự suy ra dependency từ các tham chiếu `aws_s3_bucket.this.id`. Các cấu hình public access, ownership, encryption, versioning và lifecycle chỉ được tạo sau khi bucket tồn tại.

Module cố định baseline bảo mật thay vì cho consumer tùy ý tắt public access block hoặc encryption. Nếu tổ chức có use case đặc biệt cần thay đổi baseline, hãy thiết kế một module/contract khác có review riêng thay vì thêm nhiều boolean khiến module hiện tại mất ý nghĩa.

### `modules/secure_bucket/outputs.tf`

```hcl
output "bucket_id" {
  description = "ID của S3 bucket."
  value       = aws_s3_bucket.this.id
}

output "bucket_arn" {
  description = "ARN của S3 bucket."
  value       = aws_s3_bucket.this.arn
}

output "bucket_domain_name" {
  description = "Regional domain name của S3 bucket."
  value       = aws_s3_bucket.this.bucket_regional_domain_name
}
```

Outputs là một phần của module contract. Chỉ xuất thông tin consumer thực sự cần. Không output secret hoặc giá trị nhạy cảm nếu không có nhu cầu và biện pháp bảo vệ phù hợp.

## 5. Tạo example cho môi trường dev

Example dev cho thấy module được gọi từ một root module độc lập. Consumer chỉ truyền input khác biệt, còn resource implementation nằm trong module.

### `examples/dev/versions.tf`

```hcl
terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
```

### `examples/dev/variables.tf`

```hcl
variable "aws_region" {
  description = "AWS region cho dev environment."
  type        = string
  default     = "ap-southeast-1"
}

variable "bucket_name" {
  description = "Tên bucket duy nhất cho dev."
  type        = string
}
```

### `examples/dev/main.tf`

```hcl
provider "aws" {
  region = var.aws_region
}

module "assets" {
  source = "../../modules/secure_bucket"

  bucket_name        = var.bucket_name
  environment        = "dev"
  versioning_enabled = true
  force_destroy      = false
  expiration_days    = 90
  lifecycle_prefix   = "temporary/"

  tags = {
    Application = "orders"
    Owner       = "orders-platform"
    CostCenter  = "engineering"
  }
}
```

### `examples/dev/terraform.tfvars.example`

```hcl
aws_region = "ap-southeast-1"
bucket_name = "orders-dev-assets-unique-suffix"
```

Consumer có thể copy file mẫu thành `terraform.tfvars` trong môi trường local riêng. Không commit tên bucket chưa được xác nhận hoặc file chứa credential.

### `examples/dev/outputs.tf`

```hcl
output "assets_bucket_arn" {
  value = module.assets.bucket_arn
}

output "assets_bucket_domain_name" {
  value = module.assets.bucket_domain_name
}
```

## 6. Tạo example cho production

Production dùng cùng module nhưng chọn retention và naming khác. Module implementation không cần copy lại.

### `examples/production/versions.tf`

```hcl
terraform {
  required_version = ">= 1.7.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
```

### `examples/production/variables.tf`

```hcl
variable "aws_region" {
  description = "AWS region cho production."
  type        = string
  default     = "ap-southeast-1"
}

variable "bucket_name" {
  description = "Tên bucket production duy nhất."
  type        = string
}
```

### `examples/production/main.tf`

```hcl
provider "aws" {
  region = var.aws_region
}

module "assets" {
  source = "../../modules/secure_bucket"

  bucket_name        = var.bucket_name
  environment        = "production"
  versioning_enabled = true
  force_destroy      = false
  expiration_days    = null

  tags = {
    Application = "orders"
    Owner       = "orders-platform"
    CostCenter  = "production-platform"
    DataClass   = "business"
  }
}
```

Production không cấu hình expiration mặc định để tránh xóa object theo một retention assumption chưa được xác nhận. Chính sách retention thực tế cần được thống nhất với data owner và compliance requirements.

### `examples/production/terraform.tfvars.example`

```hcl
aws_region  = "ap-southeast-1"
bucket_name = "orders-production-assets-unique-suffix"
```

### `examples/production/outputs.tf`

```hcl
output "assets_bucket_arn" {
  value = module.assets.bucket_arn
}

output "assets_bucket_domain_name" {
  value = module.assets.bucket_domain_name
}
```

## 7. So sánh hai examples

| Input | Dev | Production | Lý do |
| --- | --- | --- | --- |
| `environment` | `dev` | `production` | Tag và ownership context. |
| `bucket_name` | Tên riêng dev | Tên riêng production | Bucket name phải duy nhất. |
| `versioning_enabled` | `true` | `true` | Bảo vệ khả năng khôi phục object. |
| `force_destroy` | `false` | `false` | Tránh xóa bucket còn dữ liệu ngoài ý muốn. |
| `expiration_days` | `90` | `null` | Dev có prefix tạm; production giữ retention theo policy riêng. |
| Tags | Engineering cost center | Production cost center/data class | Phân bổ chi phí và phân loại dữ liệu. |

Hai examples dùng cùng một module contract. Khác biệt được thể hiện bằng input thay vì copy resource blocks. Nếu có thay đổi baseline encryption hoặc public access, chỉ cần cập nhật module và chạy tests/examples để phát hiện tác động.

## 8. Viết Terraform tests với mock provider

Terraform test files có thể dùng `mock_provider` để tạo provider responses giả lập. Điều này giúp kiểm tra plan và module behavior mà không tạo bucket thật hoặc cần AWS credentials.

Đặt file tại `modules/secure_bucket/tests/secure_bucket.tftest.hcl`:

```hcl
mock_provider "aws" {}

run "secure_defaults" {
  command = plan

  variables {
    bucket_name = "orders-test-assets"
    environment = "dev"
  }

  assert {
    condition     = aws_s3_bucket.this.bucket == "orders-test-assets"
    error_message = "Module phải dùng đúng bucket_name do consumer truyền vào."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.block_public_acls == true
    error_message = "Public ACLs phải bị block."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.block_public_policy == true
    error_message = "Public bucket policies phải bị block."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.ignore_public_acls == true
    error_message = "Public ACLs phải bị ignore."
  }

  assert {
    condition     = aws_s3_bucket_public_access_block.this.restrict_public_buckets == true
    error_message = "Public buckets phải bị restrict."
  }

  assert {
    condition     = aws_s3_bucket_ownership_controls.this.rule[0].object_ownership == "BucketOwnerEnforced"
    error_message = "Bucket ownership phải dùng BucketOwnerEnforced."
  }

  assert {
    condition     = aws_s3_bucket_server_side_encryption_configuration.this.rule[0].apply_server_side_encryption_by_default[0].sse_algorithm == "AES256"
    error_message = "Bucket phải bật server-side encryption AES256."
  }

  assert {
    condition     = aws_s3_bucket_versioning.this.versioning_configuration[0].status == "Enabled"
    error_message = "Versioning phải được bật theo default."
  }

  assert {
    condition     = length(aws_s3_bucket_lifecycle_configuration.this) == 0
    error_message = "Lifecycle expiration không được tạo khi expiration_days là null."
  }
}

run "lifecycle_can_be_configured" {
  command = plan

  variables {
    bucket_name      = "orders-test-expiration"
    environment      = "staging"
    expiration_days  = 90
    lifecycle_prefix = "temporary/"
  }

  assert {
    condition     = length(aws_s3_bucket_lifecycle_configuration.this) == 1
    error_message = "Phải tạo một lifecycle configuration khi expiration_days được đặt."
  }

  assert {
    condition     = aws_s3_bucket_lifecycle_configuration.this[0].rule[0].expiration[0].days == 90
    error_message = "Lifecycle expiration phải dùng đúng số ngày."
  }

  assert {
    condition     = aws_s3_bucket_lifecycle_configuration.this[0].rule[0].filter[0].prefix == "temporary/"
    error_message = "Lifecycle rule phải giới hạn đúng prefix."
  }
}

run "versioning_can_be_suspended" {
  command = plan

  variables {
    bucket_name        = "orders-test-no-versioning"
    environment        = "dev"
    versioning_enabled = false
  }

  assert {
    condition     = aws_s3_bucket_versioning.this.versioning_configuration[0].status == "Suspended"
    error_message = "Khi versioning_enabled false, module phải đặt status Suspended."
  }
}

run "reject_invalid_bucket_name" {
  command = plan

  variables {
    bucket_name = "Orders_Invalid"
    environment = "dev"
  }

  expect_failures = [var.bucket_name]
}

run "reject_unknown_environment" {
  command = plan

  variables {
    bucket_name = "orders-test-invalid-env"
    environment = "qa"
  }

  expect_failures = [var.environment]
}

run "reject_invalid_expiration" {
  command = plan

  variables {
    bucket_name     = "orders-test-invalid-expiration"
    environment     = "dev"
    expiration_days = 0
  }

  expect_failures = [var.expiration_days]
}
```

Các assertion trên kiểm tra giá trị trong Terraform plan với provider giả lập. Chúng không chứng minh AWS đã tạo bucket, policy thực tế có hiệu lực hoặc encryption được áp dụng trong một account thật. Đó là phạm vi của integration test và post-apply verification.

## 9. Chạy tests và kiểm tra examples

Các lệnh dưới đây minh họa quy trình làm việc từ repository root:

```bash
terraform -chdir=modules/secure_bucket init -backend=false
terraform -chdir=modules/secure_bucket fmt -check -recursive
terraform -chdir=modules/secure_bucket validate
terraform -chdir=modules/secure_bucket test
```

`terraform test` chạy các test files trong module directory. `mock_provider` cho phép test plan mà không gọi AWS thật. Terraform CLI cần phiên bản hỗ trợ mock provider.

Kiểm tra example dev:

```bash
terraform -chdir=examples/dev init -backend=false
terraform -chdir=examples/dev validate
terraform -chdir=examples/dev plan -var-file=terraform.tfvars
```

Kiểm tra example production:

```bash
terraform -chdir=examples/production init -backend=false
terraform -chdir=examples/production validate
terraform -chdir=examples/production plan -var-file=terraform.tfvars
```

Các file `terraform.tfvars` trong ví dụ phải được tạo từ file `.example` với bucket name hợp lệ và duy nhất. `plan` có thể cần AWS credentials để đọc data/provider information tùy cấu hình; tests dùng mock provider thì không cần credentials AWS.

Không chạy `apply` production chỉ để kiểm tra example. Integration apply nên dùng account test, budget và cleanup plan riêng.

## 10. Refactor cấu hình hiện có sang module

Nếu root module đã quản lý bucket resource trước khi tách module, thay đổi address từ `aws_s3_bucket.assets` sang `module.assets.aws_s3_bucket.this` có thể khiến Terraform nghĩ resource cũ cần destroy và resource mới cần create.

Để giữ remote object, có thể dùng `moved` block trong root module khi chuyển address:

```hcl
moved {
  from = aws_s3_bucket.assets
  to   = module.assets.aws_s3_bucket.this
}

moved {
  from = aws_s3_bucket_public_access_block.assets
  to   = module.assets.aws_s3_bucket_public_access_block.this
}
```

Địa chỉ `from` phải khớp resource address cũ trong state; địa chỉ `to` phải khớp address thật bên trong module mới. Ví dụ chỉ minh họa nguyên tắc; nếu resource cũ khác tên hoặc module có `for_each`, địa chỉ đích sẽ khác.

### Quy trình refactor an toàn

1. Tạo backup state theo backend/workspace policy.
2. Ghi nhận resource addresses và remote IDs hiện tại.
3. Tạo module với behavior tương đương cấu hình cũ.
4. Tạo example/consumer gọi module.
5. Thêm `moved` blocks cho các address được chuyển.
6. Chạy plan và xác nhận Terraform chỉ ghi nhận address move, không destroy/create ngoài ý muốn.
7. Review các default mới và khác biệt về provider schema.
8. Apply migration theo quy trình được duyệt.
9. Chạy plan lại và xác nhận state ổn định.

Không xóa resource cũ khỏi HCL rồi apply trước khi xử lý address migration. Với resource có dữ liệu hoặc lifecycle nhạy cảm, phải xác minh plan không tạo replacement.

### Khi nào cần `terraform state mv`?

`moved` blocks thường giúp migration address được lưu trong code và review cùng pull request. `terraform state mv` là thao tác trực tiếp lên state, có thể cần trong tình huống migration đặc biệt hoặc phiên bản Terraform/loại address không hỗ trợ moved block theo cách mong muốn. Nếu dùng, phải khóa state, backup, kiểm tra source/destination address và review plan ngay sau thao tác.

## 11. Module contract và tương thích ngược

Khi module được nhiều consumer sử dụng, thay đổi input/output có thể ảnh hưởng nhiều root modules.

Các thay đổi thường tương đối an toàn:

- Thêm output mới không bắt buộc.
- Thêm input có default phù hợp.
- Thêm resource phụ trợ không thay đổi resource identity hiện tại.
- Bổ sung validation không làm mất tính hợp lệ của input hiện có.

Các thay đổi có thể phá vỡ consumer:

- Đổi tên input hoặc output.
- Đổi type hoặc default làm thay đổi behavior.
- Thay resource address mà không có migration.
- Siết validation khiến input cũ không hợp lệ.
- Thay provider constraint theo cách không tương thích.
- Bật lifecycle/destruction behavior mới.

### Versioning module

Với module Registry, phát hành version mới theo semantic versioning policy của tổ chức. Consumer pin version và nâng cấp có chủ đích. Với module source nội bộ trong cùng repository, CI nên kiểm tra mọi consumer bị ảnh hưởng khi module thay đổi.

Không tự động cập nhật tất cả production consumers lên module version mới chỉ vì module test pass. Cần plan review theo từng environment.

## 12. Tổ chức CI cho module và examples

Một CI pipeline có thể chia thành các nhóm:

```mermaid
flowchart TD
    A[Pull request] --> B[Format and static validation]
    B --> C[Module unit tests with mock provider]
    C --> D[Validate dev and production examples]
    D --> E[Plan impacted consumers]
    E --> F[Review module contract and plan]
    F --> G[Approve and merge]
    G --> H[Publish module version or promote commit]
```

Các bước nên có:

- Format HCL.
- Validate module và examples.
- Chạy Terraform tests với mock provider.
- Kiểm tra module source references và provider lock files.
- Tạo plan cho examples hoặc consumers bị ảnh hưởng.
- Lưu test/plan evidence và commit SHA.
- Yêu cầu review khi thay đổi module contract hoặc resource lifecycle.

### Ví dụ CI commands

```bash
terraform -chdir=modules/secure_bucket fmt -check -recursive
terraform -chdir=modules/secure_bucket init -backend=false -lockfile=readonly
terraform -chdir=modules/secure_bucket validate
terraform -chdir=modules/secure_bucket test

terraform -chdir=examples/dev init -backend=false -lockfile=readonly
terraform -chdir=examples/dev validate

terraform -chdir=examples/production init -backend=false -lockfile=readonly
terraform -chdir=examples/production validate
```

Trong repository thật, mỗi root module example cần lock file riêng được tạo và commit. Không copy `.terraform.lock.hcl` của module child sang example root; provider selections được khóa theo root module.

### Chạy plan có chọn lọc trong monorepo

Nếu module được nhiều consumer dùng, thay đổi module có thể ảnh hưởng mọi consumer. CI có thể xác định root modules phụ thuộc vào module và chạy validate/plan cho các consumer đó. Không chỉ chạy example dev nếu production và các ứng dụng khác cũng dùng module.

## 13. Khi nào nên dùng `for_each` trong consumer?

Nếu một root module cần nhiều bucket cùng contract, có thể dùng `for_each` để gọi module nhiều lần:

```hcl
locals {
  buckets = {
    artifacts = {
      name            = var.artifacts_bucket_name
      expiration_days = 180
    }
    temporary = {
      name            = var.temporary_bucket_name
      expiration_days = 30
    }
  }
}

module "storage" {
  for_each = local.buckets
  source   = "../../modules/secure_bucket"

  bucket_name     = each.value.name
  environment     = var.environment
  expiration_days = each.value.expiration_days

  tags = {
    Application = "orders"
    Purpose     = each.key
  }
}
```

Module instances có address như `module.storage["artifacts"]` và `module.storage["temporary"]`. Key trong `for_each` nên ổn định; thay key có thể đổi Terraform address và cần state migration.

Không dùng `count` hoặc `for_each` chỉ để làm code ngắn hơn nếu từng module instance có ownership, lifecycle hoặc approval khác nhau. Đặt key theo identity ổn định thay vì index phụ thuộc thứ tự.

## 14. Outputs, sensitivity và dependency giữa modules

Output là contract cho consumer. Ví dụ `bucket_arn` giúp module khác tạo IAM policy hoặc logging destination mà không hard-code ARN.

Consumer có thể dùng:

```hcl
module "application_policy" {
  source = "../../modules/application_policy"

  asset_bucket_arn = module.assets.bucket_arn
}
```

Reference output tạo dependency trong Terraform graph. Không cần thêm `depends_on` nếu dependency đã được biểu diễn bằng giá trị output/input.

### Không output quá nhiều implementation details

Output nên thể hiện thông tin cần thiết cho consumer, không nhất thiết expose mọi resource attribute. Khi output trở thành contract công khai, thay đổi hoặc xóa output có thể phá consumer.

### Sensitive outputs

Nếu module có output chứa credential hoặc secret, đánh dấu `sensitive = true` và đánh giá liệu có nên output giá trị đó hay không. `sensitive` chỉ che hiển thị trong một số output/log; giá trị vẫn có thể nằm trong state. Không dùng output để truyền secret nếu có secret manager hoặc cơ chế identity phù hợp hơn.

## 15. Test contract, không test implementation details không cần thiết

Tests nên kiểm tra behavior mà consumer dựa vào:

- Bucket name được truyền đúng.
- Public access block luôn bật.
- Encryption algorithm đúng baseline.
- Ownership controls đúng.
- Versioning theo input/default.
- Lifecycle rule chỉ xuất hiện khi được cấu hình.
- Validation từ chối input không hợp lệ.
- Tags được merge theo precedence đã định nghĩa.

Không cần assert mọi thuộc tính provider default hoặc internal local nếu chúng không thuộc contract. Tests quá chặt với implementation details khiến module khó refactor dù behavior không đổi.

### Kiểm tra tag precedence

Trong ví dụ, `merge(var.tags, { Environment = ..., ManagedBy = ... })` khiến hai tag chuẩn của module ghi đè giá trị trùng tên do consumer truyền vào. Nếu muốn consumer được ưu tiên, đổi thứ tự merge. Quy tắc này phải được document và test.

Có thể thêm assertion:

```hcl
assert {
  condition     = aws_s3_bucket.this.tags["ManagedBy"] == "Terraform"
  error_message = "Module phải giữ ManagedBy là Terraform."
}
```

Nếu consumer truyền `ManagedBy = "Manual"`, test cần xác nhận module vẫn giữ giá trị chuẩn. Đây là contract chứ không phải chi tiết ngẫu nhiên.

## 16. Test negative cases và validation

Một module tốt kiểm tra input không hợp lệ sớm bằng validation hoặc precondition phù hợp.

Ví dụ trong bài test:

- Bucket name có chữ hoa hoặc dấu gạch dưới bị từ chối.
- Environment không thuộc danh sách được hỗ trợ bị từ chối.
- `expiration_days = 0` bị từ chối.
- `expiration_days = null` không tạo lifecycle resource.

Negative tests giúp ngăn consumer cấu hình sai contract. Tuy nhiên, validation của module không thay thế validation đầy đủ của cloud API. Ví dụ tên bucket hợp lệ theo regex đơn giản vẫn có thể bị AWS từ chối do quy tắc bổ sung hoặc vì tên đã được sử dụng.

## 17. Module test khác integration test như thế nào?

| Loại kiểm thử | Kiểm tra | Có cần cloud thật? |
| --- | --- | --- |
| `terraform fmt` | Formatting và style. | Không. |
| `terraform validate` | Cấu trúc HCL, type và provider schema đã init. | Không cần tạo resource. |
| Terraform test với mock provider | Contract, defaults, validation và planned values. | Không. |
| Plan integration | Provider đọc context thật và tạo plan theo account/region. | Thường cần credentials và truy cập provider API tùy data sources. |
| Apply integration | Resource thực sự được tạo và cấu hình đúng. | Có. |
| Post-deploy verification | Cloud API và hành vi ứng dụng đạt yêu cầu. | Có. |

Mock provider không kiểm tra IAM permissions, quota, bucket name availability, organization SCP hoặc behavior của AWS API thật. Cần một integration stage có scope và budget rõ ràng nếu module sẽ được dùng cho production.

## 18. Quản lý provider và lock files ở module/examples

Child module khai báo `required_providers` để mô tả provider source và compatibility constraints. Root module consumer có provider configuration thực tế và dependency lock file của chính nó.

Ví dụ:

- `modules/secure_bucket/versions.tf` khai báo AWS provider source và version range.
- `examples/dev/versions.tf` khai báo provider requirements cho dev root.
- `examples/production/versions.tf` khai báo provider requirements cho production root.
- Mỗi root module có `.terraform.lock.hcl` riêng sau init.

Không commit `.terraform/` cache. Commit lock file của các root modules được CI khởi tạo và triển khai. Nếu module được phát hành qua Registry, consumer quản lý provider selection theo root module của họ.

## 19. Refactor không tạo module quá tổng quát

Một anti-pattern phổ biến là tạo module có hàng chục boolean như:

```hcl
enable_encryption        = true
enable_public_block      = true
enable_versioning        = false
enable_ownership_control = true
enable_logging           = false
enable_replication       = false
enable_policy            = true
```

Một số flags có thể cần thiết, nhưng nếu module có nhiều nhánh điều kiện để hỗ trợ những use case không liên quan, hãy cân nhắc tách module theo capability hoặc tạo module composition ở root.

Ví dụ:

- `secure_bucket`: bucket baseline bảo mật.
- `archive_bucket`: bucket có retention/lifecycle chuyên biệt.
- `replicated_bucket`: bucket có replication và IAM dependencies.

Không nhất thiết phải tạo ba module nếu các khác biệt chỉ là một vài input ổn định. Quyết định dựa trên lifecycle, ownership và contract, không dựa trên số lượng dòng code.

## 20. Versioning và phát hành module

Khi module được nhiều nhóm dùng, versioning giúp consumer nâng cấp có kiểm soát.

Một quy trình release:

1. Thay đổi module trên branch riêng.
2. Cập nhật tests và examples.
3. Chạy CI cho mọi consumer liên quan.
4. Review module contract và breaking changes.
5. Tạo release/tag theo version policy.
6. Publish lên private/public Terraform Registry nếu sử dụng.
7. Consumer cập nhật version pin trong pull request riêng.
8. Chạy plan theo từng environment trước apply.

Không dùng branch mutable như `main` làm module source cho production nếu cần reproducibility. Với Git source, pin commit SHA hoặc ref bất biến theo policy. Với Registry source, pin version cụ thể.

## 21. Bảo mật và vận hành của module

Module là code có thể tạo, sửa và xóa hạ tầng. Trước khi tái sử dụng, review:

- Resource nào được tạo và resource nào có thể bị destroy?
- Có default nào mở public access hoặc bật force destroy không?
- Encryption và ownership controls có được áp dụng không?
- Có lifecycle rule xóa dữ liệu ngoài ý muốn không?
- Module có output secret hoặc sensitive data không?
- Provider permissions có cần rộng quá mức không?
- Version pin và nguồn module có đáng tin không?
- Có migration path khi resource address thay đổi không?
- Có owner và support policy cho module không?

Trong ví dụ, `force_destroy` mặc định false và production không bật. `expiration_days` mặc định null để không tự đặt retention. Đây là quyết định an toàn cho dữ liệu, nhưng vẫn cần policy cụ thể từ data owner.

## 22. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Module không tìm thấy source | Relative path tính từ root module sai. | Kiểm tra source path từ thư mục example. |
| Provider version conflict | Module và root khai báo constraints không tương thích. | Chọn version range tương thích và cập nhật lock file có review. |
| Example chạy được nhưng production fail | Inputs, permissions, region hoặc policy khác. | Validate và plan từng environment với context tương ứng. |
| Refactor tạo destroy/create | Resource address thay đổi khi chuyển vào module. | Dùng moved block hoặc state migration có backup. |
| Test không tìm thấy provider schema | Chưa init module hoặc provider requirement sai. | Init root module test và kiểm tra required_providers. |
| Mock test vẫn gọi cloud thật | Test không dùng mock provider hoặc cấu hình test sai. | Kiểm tra mock_provider và test execution context. |
| Assertion nested attribute lỗi | Sai index/schema path của provider version. | Đối chiếu provider schema và lock version đã chọn. |
| Lifecycle rule xóa object không mong muốn | Prefix/expiration assumption không được review. | Đặt retention theo data owner và kiểm tra rule plan. |
| Bucket name bị AWS từ chối dù validation pass | Regex chưa bao quát toàn bộ naming rules hoặc tên đã tồn tại. | Bổ sung validation và dùng unique naming policy. |
| Consumer phụ thuộc output đã bị xóa | Module contract thay đổi không tương thích. | Giữ output cũ trong giai đoạn chuyển tiếp hoặc version major. |
| Module thay đổi làm nhiều root plan khác nhau | Shared module có nhiều consumers. | Xác định affected roots và chạy plan có chọn lọc cho tất cả. |
| `force_destroy` xóa dữ liệu | Consumer bật flag hoặc default bị thay đổi. | Giữ default false, approval riêng và backup/retention policy. |

## 23. Bài tập mở rộng

Sau khi hoàn thành module baseline, có thể mở rộng theo các hướng:

1. Thêm optional KMS encryption với input `kms_key_arn` và test cả nhánh AES256/KMS.
2. Thêm lifecycle transition sang storage class khác, nhưng phải làm rõ chi phí retrieval và retention.
3. Thêm access logging bucket hoặc output để consumer cấu hình logging.
4. Thêm precondition kiểm tra environment và naming convention theo tổ chức.
5. Tạo example cho staging với retention policy khác dev/production.
6. Phát hành module version `1.0.0` và pin trong consumer root module.
7. Tạo integration test trong AWS sandbox để xác minh bucket policy, encryption và versioning thật.
8. Thử refactor một bucket hiện có sang module bằng moved block và chứng minh plan không tạo replacement.

Mỗi phần mở rộng cần có input/output contract, example và test tương ứng. Tránh thêm feature mà không có consumer hoặc policy rõ ràng.

## 24. Quy trình thực hành end-to-end

1. **Inventory cấu hình lặp:** xác định resource blocks giống nhau và khác biệt giữa environments.
2. **Chọn boundary:** gom các resource có cùng purpose và lifecycle vào module.
3. **Thiết kế contract:** định nghĩa variables, defaults, validation và outputs.
4. **Tạo module files:** versions, main, variables và outputs.
5. **Tạo examples:** dev và production gọi cùng source module.
6. **Viết tests:** mock provider, default assertions, optional behavior và negative cases.
7. **Chạy static checks:** fmt, init, validate và test.
8. **Review module contract:** kiểm tra security defaults, naming, lifecycle và output scope.
9. **Refactor consumer cũ:** thêm module call và moved blocks nếu cần giữ state address.
10. **Review plan:** xác nhận không có destroy/replacement ngoài dự kiến.
11. **Kiểm tra examples:** validate/plan từng environment với input riêng.
12. **Tích hợp CI:** chạy tests và validate/plan consumers bị ảnh hưởng.
13. **Version module:** publish/tag và pin source cho consumer.
14. **Theo dõi:** quan sát drift, upgrade provider và feedback từ consumer teams.

## 25. Checklist review

**Module boundary và contract**

- Module có một mục đích rõ không?
- Resource trong module có cùng owner/lifecycle không?
- Inputs có đại diện cho khác biệt cần thiết không?
- Defaults có an toàn và được document không?
- Validation có phát hiện input sai quan trọng không?
- Outputs có đủ cho consumer nhưng không expose implementation details không?

**Examples**

- Có ít nhất một example consumer hoàn chỉnh không?
- Examples có thể init/validate độc lập không?
- Dev và production có dùng cùng module source không?
- Khác biệt giữa environments có được thể hiện qua inputs không?
- Có file `.tfvars.example` mà không chứa credential không?

**Tests**

- Tests có dùng mock provider khi không cần cloud thật không?
- Có kiểm tra baseline security defaults không?
- Có kiểm tra optional resources và variable validation không?
- Assertions có tập trung vào public contract không?
- Có phân biệt mock tests với integration tests không?

**Refactor và release**

- Resource address migration có được xử lý bằng moved/state migration không?
- Plan có tránh destroy/replacement ngoài ý muốn không?
- Provider constraints và lock files có được quản lý theo root module không?
- Module source/version có được pin không?
- CI có kiểm tra tất cả consumer bị ảnh hưởng không?
- Có owner và release policy cho module không?

## Kết luận

Tách cấu hình lặp thành module giúp chuẩn hóa hạ tầng và giảm chi phí bảo trì khi nhiều môi trường cùng dùng một contract. Module cần có mục đích rõ, inputs/outputs ổn định, defaults an toàn, examples thể hiện cách consumer sử dụng và tests bảo vệ behavior. Khi refactor resource đang tồn tại, phải giữ mapping state bằng migration phù hợp và review plan để tránh destroy/create ngoài ý muốn. CI nên kiểm tra module cùng các examples và consumers liên quan; mock tests kiểm tra contract nhanh, còn integration tests xác minh hành vi trên cloud thật. Một module chỉ thực sự dễ tái sử dụng khi người dùng hiểu được nó nhận gì, tạo gì, bảo đảm điều gì và thay đổi version sẽ ảnh hưởng consumer ra sao.
