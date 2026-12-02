# Vai trò quy ước của main.tf, variables.tf, outputs.tf và versions.tf

Một dự án Terraform có thể chứa nhiều file HCL để mô tả hạ tầng, đầu vào, đầu ra và các ràng buộc phiên bản. Những tên file như `main.tf`, `variables.tf`, `outputs.tf` và `versions.tf` là quy ước tổ chức giúp người đọc nhanh chóng tìm đúng phần cấu hình. Terraform không xem chúng là các file có thứ tự thực thi đặc biệt: mọi file `.tf` trong cùng một thư mục module được ghép thành một cấu hình duy nhất.

Vì vậy, cách chia file nên giúp nhóm hiểu cấu hình và review thay đổi dễ dàng. `main.tf` thường chứa tài nguyên và lời gọi module chính; `variables.tf` khai báo đầu vào; `outputs.tf` công bố kết quả; `versions.tf` đặt yêu cầu về phiên bản Terraform và provider. Các file này phối hợp với nhau để tạo thành một module có giao diện rõ ràng, dễ tái sử dụng và quản lý trong quy trình Infrastructure as Code.

## 1. Cấu trúc thư mục và vai trò từng file

Một root module đơn giản có thể được tổ chức như sau:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
└── .terraform.lock.hcl
```

| File | Vai trò thường dùng | Nội dung tiêu biểu |
|---|---|---|
| `main.tf` | Phần triển khai chính của module | `resource`, `data`, `locals`, lời gọi `module` |
| `variables.tf` | Khai báo giao diện đầu vào | `variable`, kiểu dữ liệu, mô tả, giá trị mặc định và validation |
| `outputs.tf` | Khai báo dữ liệu đầu ra | `output`, giá trị cần xuất, mô tả và cờ `sensitive` |
| `versions.tf` | Khai báo yêu cầu phiên bản | `required_version`, `required_providers` và ràng buộc phiên bản |
| `providers.tf` | Cấu hình kết nối provider | `provider`, region hoặc cấu hình theo môi trường |
| `.terraform.lock.hcl` | Ghi nhận lựa chọn provider đã được giải quyết | Phiên bản provider cụ thể và checksum |

`providers.tf` là một quy ước bổ sung thường gặp. Dự án nhỏ có thể đặt khối `provider` trong file khác, nhưng tách riêng giúp phân biệt yêu cầu phiên bản với cấu hình kết nối. Tương tự, nhóm có thể tạo `data.tf`, `locals.tf`, `network.tf` hoặc `compute.tf` khi cấu hình lớn lên. Không cần tạo mọi file ngay từ đầu; chỉ nên chia khi việc phân nhóm giúp định vị và review dễ hơn.

## 2. `main.tf` — mô tả tài nguyên và cấu trúc chính

`main.tf` thường là nơi người đọc bắt đầu tìm hiểu module. File này chứa các thành phần trực tiếp mô tả hạ tầng mà module quản lý, chẳng hạn:

- `resource`: tạo hoặc quản lý tài nguyên trên nền tảng đích.
- `data`: đọc thông tin về tài nguyên hoặc dữ liệu có sẵn.
- `locals`: đặt tên cho biểu thức được dùng lại trong cấu hình.
- `module`: gọi module con để nhóm một phần hạ tầng thành đơn vị có thể tái sử dụng.

Ví dụ, module tạo một S3 bucket có thể đặt resource trong `main.tf`:

```hcl
resource "aws_s3_bucket" "app_data" {
  bucket = var.bucket_name

  tags = merge(var.tags, {
    ManagedBy = "Terraform"
  })
}
```

Địa chỉ resource trong Terraform là `aws_s3_bucket.app_data`. `var.bucket_name` và `var.tags` tham chiếu tới đầu vào được khai báo trong `variables.tf`. Khi module khác gọi module này, lời gọi có thể nằm trong `main.tf` của module gọi:

```hcl
module "app_storage" {
  source      = "./modules/app-storage"
  bucket_name = var.app_bucket_name
  tags        = local.common_tags
}
```

Đoạn mã trên minh họa cách một module sử dụng giao diện đầu vào của module con. `source` trỏ tới thư mục module con; các giá trị truyền vào phải khớp với những biến module con khai báo.

Tên `main.tf` không khiến Terraform chạy file này trước. Nếu `resource` trong `main.tf` tham chiếu một thuộc tính được khai báo ở file khác cùng thư mục, Terraform vẫn phân tích được quan hệ đó. Thứ tự tạo, cập nhật và xóa tài nguyên được xác định từ đồ thị phụ thuộc, không dựa trên tên hoặc thứ tự file.

## 3. `variables.tf` — định nghĩa đầu vào của module

`variables.tf` thường tập trung khai báo các giá trị mà người gọi module có thể cung cấp. Mỗi `variable` có thể quy định kiểu dữ liệu, mô tả, giá trị mặc định, điều kiện hợp lệ và mức độ nhạy cảm.

Ví dụ:

```hcl
variable "bucket_name" {
  type        = string
  description = "Tên duy nhất của S3 bucket cần tạo"

  validation {
    condition     = length(var.bucket_name) >= 3 && length(var.bucket_name) <= 63
    error_message = "bucket_name phải có độ dài từ 3 đến 63 ký tự."
  }
}

variable "tags" {
  type        = map(string)
  description = "Các thẻ gắn với tài nguyên"
  default     = {}
}

variable "aws_region" {
  type        = string
  description = "AWS region dùng để cấu hình provider"
}

variable "api_token" {
  type        = string
  description = "Token dùng cho một tích hợp cần xác thực"
  sensitive   = true
}
```

Trong ví dụ, `bucket_name` và `aws_region` là đầu vào bắt buộc vì không có `default`. `tags` có giá trị mặc định là map rỗng nên người gọi có thể bỏ qua. Khối `validation` cho phép kiểm tra điều kiện của đầu vào và trả thông báo dễ hiểu khi giá trị không hợp lệ. Điều kiện minh họa về độ dài chưa bao quát mọi quy tắc đặt tên của AWS; provider và dịch vụ đích vẫn có thể từ chối tên không hợp lệ.

Một số thuộc tính quan trọng của khai báo biến:

| Thuộc tính | Ý nghĩa |
|---|---|
| `type` | Kiểu dữ liệu mong đợi như `string`, `number`, `bool`, `list`, `map`, `object` |
| `description` | Giải thích mục đích và đơn vị hoặc định dạng của giá trị |
| `default` | Giá trị được dùng khi người gọi không cung cấp biến |
| `validation` | Điều kiện kiểm tra giá trị đầu vào |
| `sensitive` | Đánh dấu giá trị nhạy cảm để Terraform hạn chế hiển thị trong đầu ra thông thường |
| `nullable` | Quy định biến có chấp nhận giá trị `null` hay không |

Đặt `sensitive = true` không mã hóa biến và không loại bỏ giá trị khỏi state hoặc plan. Bí mật vẫn cần được cấp từ hệ thống quản lý secret, giới hạn quyền đọc state và bảo vệ artifact. Không commit token, mật khẩu hoặc khóa truy cập trong file `.tfvars` dùng thật.

Giá trị đầu vào có thể được cung cấp bằng file biến, tham số dòng lệnh, biến môi trường theo quy ước `TF_VAR_name` hoặc qua hệ thống CI/CD. File `terraform.tfvars` và các file `*.auto.tfvars` trong thư mục làm việc được Terraform tự nạp theo quy tắc của nó; file khác có thể được truyền rõ bằng `-var-file`. Nên commit file mẫu không chứa bí mật như `terraform.tfvars.example`, đồng thời đưa file biến riêng tư vào `.gitignore` theo chính sách dự án.

## 4. `outputs.tf` — công bố kết quả của module

`outputs.tf` khai báo những giá trị module muốn cung cấp cho người dùng hoặc module gọi. Output có thể là ID, ARN, địa chỉ endpoint, tên tài nguyên hoặc thông tin được tính toán từ nhiều resource.

Ví dụ:

```hcl
output "bucket_id" {
  description = "Tên của S3 bucket được tạo"
  value       = aws_s3_bucket.app_data.id
}

output "bucket_arn" {
  description = "ARN của S3 bucket được tạo"
  value       = aws_s3_bucket.app_data.arn
}
```

Sau khi apply, người vận hành có thể xem các output bằng:

```bash
terraform output
terraform output bucket_arn
```

Module gọi có thể tham chiếu output của module con bằng cú pháp `module.<tên_module>.<tên_output>`, ví dụ:

```hcl
resource "aws_iam_policy" "read_app_bucket" {
  name = "read-app-bucket"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = "${module.app_storage.bucket_arn}/*"
    }]
  })
}
```

Output tạo thành một phần giao diện của module. Nên chọn những giá trị thật sự có ích cho người gọi và đặt tên ổn định, dễ hiểu. Khi đổi tên output được module khác sử dụng, cần cập nhật các tham chiếu liên quan.

Nếu output chứa dữ liệu nhạy cảm, có thể đánh dấu:

```hcl
output "service_password" {
  description = "Mật khẩu dịch vụ do module quản lý"
  value       = var.api_token
  sensitive   = true
}
```

Cờ `sensitive` giúp che giá trị trong một số đầu ra CLI và giao diện Terraform, nhưng không biến output thành nơi lưu bí mật an toàn. Giá trị nhạy cảm vẫn có thể được lưu trong state; cần tránh xuất bí mật nếu module gọi không thực sự cần.

## 5. `versions.tf` — khai báo phiên bản Terraform và provider

`versions.tf` thường chứa khối `terraform` với các yêu cầu phiên bản áp dụng cho module. Ví dụ:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Hai loại ràng buộc trong ví dụ có mục đích khác nhau:

- `required_version` giới hạn phiên bản Terraform CLI có thể sử dụng để làm việc với cấu hình.
- `required_providers` khai báo provider mà module cần, nguồn tải provider và khoảng phiên bản tương thích.

Trong cú pháp ràng buộc Terraform, `~> 5.0` chấp nhận các phiên bản từ `5.0.0` trở lên nhưng nhỏ hơn `6.0.0`. Ràng buộc `~> 5.0.0` hẹp hơn, chấp nhận từ `5.0.0` nhưng nhỏ hơn `5.1.0`. Chọn khoảng phiên bản phù hợp với mức độ tương thích đã kiểm thử của dự án.

`versions.tf` thường không chứa cấu hình kết nối cụ thể của provider. Cấu hình như region có thể đặt trong `providers.tf`:

```hcl
provider "aws" {
  region = var.aws_region
}
```

Thông tin xác thực nên được cung cấp qua credential chain, biến môi trường hoặc danh tính workload của nền tảng chạy. Không ghi access key trực tiếp vào khối `provider` hay đưa bí mật vào Git.

`versions.tf` cũng không thay thế `.terraform.lock.hcl`. File lock được Terraform tạo hoặc cập nhật khi khởi tạo provider; nó ghi lại phiên bản provider cụ thể đã được chọn cùng checksum để các lần cài đặt sau có tính nhất quán. Dự án thường commit `.terraform.lock.hcl` vào version control. Khi chủ động nâng cấp provider, dùng quy trình nâng cấp có review, chẳng hạn `terraform init -upgrade`, sau đó kiểm tra diff của lock file và chạy lại plan.

## 6. Cách các file phối hợp trong một module

Bốn file chính tạo thành một vòng dữ liệu thống nhất:

```mermaid
flowchart TD
    A[versions.tf<br/>Yêu cầu Terraform và provider] --> E[Terraform khởi tạo module]
    B[variables.tf<br/>Khai báo đầu vào] --> C[main.tf<br/>Tài nguyên và lời gọi module]
    D[providers.tf<br/>Cấu hình kết nối] --> C
    E --> C
    C --> F[outputs.tf<br/>Công bố kết quả]
    F --> G[Người dùng hoặc module gọi]
```

Khi chạy `terraform init`, Terraform kiểm tra yêu cầu phiên bản, tải provider và module cần thiết, đồng thời khởi tạo backend. Khi chạy `plan` hoặc `apply`, Terraform đọc toàn bộ cấu hình của module, kết hợp giá trị biến, cấu hình provider và state để tính toán hành động. Sau khi apply, output cung cấp những giá trị đã khai báo cho người vận hành hoặc module gọi.

Ví dụ, với module bucket:

1. `versions.tf` yêu cầu Terraform CLI và AWS provider ở các khoảng phiên bản đã chọn.
2. `variables.tf` định nghĩa `bucket_name`, `aws_region`, `tags` và kiểu dữ liệu của chúng.
3. `providers.tf` cấu hình AWS provider bằng `var.aws_region`.
4. `main.tf` tạo `aws_s3_bucket.app_data` từ `var.bucket_name` và `var.tags`.
5. `outputs.tf` xuất ID và ARN để module gọi có thể sử dụng.

Không có bước nào được kích hoạt chỉ vì tên file đứng trước hoặc sau file khác. Terraform phân tích biểu thức và tham chiếu để xây dựng đồ thị phụ thuộc. Nếu một resource tham chiếu output hoặc thuộc tính của resource khác, quan hệ phụ thuộc được suy ra từ tham chiếu đó.

## 7. Ranh giới module và cách mở rộng cấu trúc

Mỗi thư mục cấu hình Terraform là một module. Thư mục đang chạy lệnh Terraform thường được gọi là root module; thư mục module được gọi từ cấu hình khác là child module. Mỗi module có thể có `main.tf`, `variables.tf`, `outputs.tf` và `versions.tf` riêng để mô tả phần trách nhiệm của nó.

Ví dụ:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── variables.tf
├── main.tf
├── outputs.tf
└── modules/
    └── app-storage/
        ├── versions.tf
        ├── variables.tf
        ├── main.tf
        └── outputs.tf
```

Module con nên khai báo các biến cần thiết và chỉ xuất những output mà module gọi cần. Provider thường được cấu hình ở root module rồi truyền xuống module con theo cơ chế provider inheritance hoặc cấu hình `providers` trong lời gọi module khi cần ánh xạ rõ ràng. Các ràng buộc provider trong từng module phải tương thích để root module giải quyết được một tập phiên bản dùng chung.

Khi số lượng tài nguyên tăng, có thể chia `main.tf` thành các file theo nhóm chức năng như `network.tf`, `compute.tf`, `storage.tf`; Terraform vẫn xem chúng thuộc cùng module nếu chúng nằm trong cùng thư mục. Tránh chia file quá vụn hoặc đặt cùng một resource block ở nhiều nơi khiến người review khó tìm nguồn khai báo.

## 8. Quy trình thực hành với cấu trúc bốn file

Giả sử tạo một module quản lý bucket lưu trữ cho ứng dụng. Có thể làm theo trình tự:

1. Tạo thư mục module và khai báo `required_version`, `required_providers` trong `versions.tf`.
2. Khai báo đầu vào mà module cần trong `variables.tf`, gồm kiểu dữ liệu, mô tả và điều kiện hợp lệ.
3. Viết resource và quan hệ tham chiếu trong `main.tf`; tách cấu hình provider sang `providers.tf` nếu muốn giữ trách nhiệm rõ ràng.
4. Chọn các giá trị cần cung cấp cho người gọi và khai báo trong `outputs.tf`.
5. Cung cấp giá trị đầu vào bằng file biến phù hợp hoặc môi trường CI/CD; không đưa secret vào Git.
6. Chạy các lệnh kiểm tra và xem xét plan trước khi apply.

```bash
terraform init
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
terraform output
```

`terraform fmt` chuẩn hóa HCL; `terraform validate` kiểm tra cấu trúc và tham chiếu trong cấu hình đã khởi tạo; `terraform plan` cho biết thay đổi dự kiến; `terraform apply` thực thi thay đổi sau khi được review. Trong môi trường nhóm, nên tách plan và apply qua quy trình pull request hoặc bước phê duyệt CI/CD, dùng remote backend có locking và bảo vệ state cùng plan artifact.

## 9. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `main.tf` luôn được chạy đầu tiên | Terraform đọc tất cả file `.tf` trong cùng thư mục module và xây dựng cấu hình chung |
| `variables.tf` chứa giá trị môi trường thực tế | File này chủ yếu khai báo biến; giá trị được cấp qua tfvars, CLI, môi trường hoặc pipeline |
| `outputs.tf` chỉ dùng để in ra màn hình | Output còn là giao diện để module gọi sử dụng giá trị từ module con |
| `versions.tf` khóa chính xác provider đã cài | File này đặt ràng buộc; `.terraform.lock.hcl` ghi nhận lựa chọn phiên bản provider cụ thể |
| Đánh dấu `sensitive` đồng nghĩa dữ liệu đã được mã hóa | Cờ này hạn chế hiển thị; state và plan vẫn cần được bảo vệ |
| Mỗi file `.tf` là một module riêng | Module được xác định theo thư mục, không theo từng file `.tf` |
| Phải tạo đủ mọi file quy ước cho mọi dự án | Chỉ cần cấu trúc giúp module rõ ràng; có thể bổ sung file khi quy mô tăng |

Một cấu trúc tốt giúp người khác biết nơi khai báo đầu vào, nơi triển khai tài nguyên, nơi lấy kết quả và nơi kiểm soát tương thích phiên bản. Giữ các quy ước nhất quán trong nhóm, đặt tên rõ ràng, mô tả biến và output có ý nghĩa, đồng thời review cả cấu hình lẫn plan sẽ giúp module Terraform dễ bảo trì và an toàn hơn khi đưa vào CI/CD.
