# Quản lý tệp biến theo môi trường mà không sao chép bí mật

## Mục tiêu

Một cấu hình Terraform thường được triển khai ở nhiều môi trường như development, staging và production. Mỗi môi trường có thể dùng tên dịch vụ, số lượng instance, vùng triển khai hoặc kích thước tài nguyên khác nhau. Tệp biến giúp tách các giá trị cấu hình khỏi phần HCL mô tả resource, nhờ đó có thể tái sử dụng cùng một cấu hình mà không phải sao chép toàn bộ thư mục `.tf` cho từng môi trường.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Bài này tập trung vào cách tổ chức file biến theo môi trường và đưa thông tin nhạy cảm vào lúc chạy từ nguồn quản lý bí mật.

Sau khi hoàn thành, bạn có thể:

- Tách cấu hình dùng chung và giá trị riêng của từng môi trường.
- Phân biệt `terraform.tfvars`, `*.auto.tfvars` và file được truyền bằng `-var-file`.
- Hiểu thứ tự ưu tiên khi Terraform nhận giá trị cho input variable.
- Truyền secret vào Terraform khi chạy mà không lưu secret trong file biến được commit.
- Hiểu giới hạn của `sensitive = true` và rủi ro secret xuất hiện trong state hoặc plan.
- Thiết lập `.gitignore`, file mẫu và quy trình review để giảm nguy cơ rò rỉ bí mật.

## Tách cấu hình khỏi giá trị theo môi trường

Giả sử một dịch vụ web được triển khai ở ba môi trường. Tên dịch vụ và cấu trúc resource có thể giống nhau, nhưng số lượng instance hoặc loại máy có thể khác nhau. Thay vì tạo ba bản sao của `main.tf`, hãy khai báo input variable một lần và truyền giá trị tương ứng khi chạy Terraform.

Ví dụ cấu hình `variables.tf`:

```hcl
variable "environment" {
  description = "Tên môi trường triển khai."
  type        = string
}

variable "instance_count" {
  description = "Số instance của dịch vụ."
  type        = number
  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count phải là số nguyên lớn hơn hoặc bằng 1."
  }
}

variable "instance_type" {
  description = "Loại instance cần sử dụng."
  type        = string
}

variable "service_name" {
  description = "Tên logic của dịch vụ."
  type        = string
  default     = "orders-api"
}
```

Các giá trị được sử dụng trong `main.tf`:

```hcl
locals {
  common_tags = {
    Service     = var.service_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "example_instance" "app" {
  count        = var.instance_count
  instance_type = var.instance_type
  tags          = local.common_tags
}
```

`example_instance` là tên resource minh họa; trong dự án thực tế, thay bằng resource do provider bạn sử dụng cung cấp. Ý chính là cùng một cấu hình đọc các giá trị thông qua `var.environment`, `var.instance_count` và `var.instance_type`. Những giá trị đó có thể thay đổi giữa các lần chạy mà không cần sửa resource block.

## Tạo file biến riêng cho từng môi trường

Tạo các file `dev.tfvars`, `staging.tfvars` và `prod.tfvars` trong thư mục gốc của cấu hình. Ví dụ:

`dev.tfvars`:

```hcl
environment    = "dev"
instance_count = 1
instance_type  = "small"
service_name   = "orders-api"
```

`staging.tfvars`:

```hcl
environment    = "staging"
instance_count = 2
instance_type  = "medium"
service_name   = "orders-api"
```

`prod.tfvars`:

```hcl
environment    = "prod"
instance_count = 3
instance_type  = "large"
service_name   = "orders-api"
```

Các giá trị `small`, `medium` và `large` chỉ là ví dụ minh họa. Hãy thay chúng bằng loại instance hợp lệ của provider thực tế. Những file này chỉ chứa cấu hình không bí mật, nên có thể review và quản lý trong Git nếu chính sách của dự án cho phép.

Chạy plan cho từng môi trường bằng cách chỉ rõ file biến:

```shell
terraform plan -var-file="dev.tfvars"
terraform plan -var-file="staging.tfvars"
terraform plan -var-file="prod.tfvars"
```

Khi đã review đúng môi trường và đúng thay đổi, áp dụng bằng cùng file biến:

```shell
terraform apply -var-file="dev.tfvars"
```

Nếu tạo plan đã lưu, hãy áp dụng đúng plan file đó:

```shell
terraform plan -var-file="prod.tfvars" -out="prod.tfplan"
terraform show "prod.tfplan"
terraform apply "prod.tfplan"
```

Plan đã lưu chứa các giá trị đầu vào được dùng khi tạo kế hoạch. Không cần truyền lại `-var-file` khi áp dụng plan file; Terraform áp dụng chính kế hoạch đã lưu và kiểm tra tính hợp lệ của nó trước khi thực hiện.

Đặt tên file rõ ràng và dùng `-var-file` tường minh giúp người review biết cấu hình nào đang được dùng. Tránh đặt file dành riêng cho production với hậu tố `.auto.tfvars` trong thư mục làm việc chung nếu bạn không muốn Terraform tự động nạp file đó ở mọi lần chạy trong thư mục.

## Phân biệt các loại file biến

Terraform có nhiều cách nạp giá trị cho input variable:

| Cách cung cấp | Cách hoạt động | Khi nên dùng |
|---|---|---|
| `terraform.tfvars` | Tự động nạp nếu file tồn tại trong thư mục làm việc | Giá trị mặc định chung của một working directory |
| `terraform.tfvars.json` | Tự động nạp, sử dụng cú pháp JSON | Khi giá trị được sinh từ hệ thống dùng JSON |
| `*.auto.tfvars` | Tự động nạp các file khớp mẫu, theo thứ tự tên từ điển | Các giá trị không bí mật luôn cần có trong working directory |
| `*.auto.tfvars.json` | Tự động nạp biến ở định dạng JSON | Cấu hình tự động sinh không bí mật |
| `-var-file="name.tfvars"` | Chỉ nạp file được chỉ định trên command line | Chọn rõ môi trường khi chạy plan/apply |
| `-var="name=value"` | Truyền một giá trị trực tiếp trên command line | Thử nghiệm hoặc ghi đè một giá trị nhỏ, không nhạy cảm |
| `TF_VAR_name` | Đọc giá trị từ biến môi trường có tiền tố `TF_VAR_` | Tích hợp runtime hoặc CI/CD, đặc biệt khi secret được inject từ secret store |

Terraform áp dụng thứ tự ưu tiên cho các nguồn biến. Giá trị truyền qua command line bằng `-var` hoặc `-var-file` có ưu tiên cao nhất; tiếp theo là các file `*.auto.tfvars`/`*.auto.tfvars.json` theo thứ tự tên; rồi `terraform.tfvars.json`, `terraform.tfvars`, biến môi trường `TF_VAR_` và cuối cùng là `default` trong khai báo variable. Với nhiều tùy chọn command line, thứ tự truyền cũng ảnh hưởng giá trị cuối cùng. Khi có nhiều nguồn cùng đặt một biến, hãy kiểm tra nguồn có ưu tiên cao hơn để tránh nhầm lẫn.

Ví dụ, nếu `instance_count` có default là 1, `TF_VAR_instance_count` đặt là 2 và `dev.tfvars` đặt là 3, khi chạy `terraform plan -var-file="dev.tfvars"` giá trị từ file biến được chỉ định sẽ thắng các nguồn có ưu tiên thấp hơn. Vì vậy, không nên để nhiều nguồn cùng đặt một biến nếu không có lý do rõ ràng.

## Giữ secret ngoài các file biến được commit

Không đặt mật khẩu cơ sở dữ liệu, token API, private key hoặc thông tin xác thực cloud trong `dev.tfvars`, `prod.tfvars`, `terraform.tfvars` hay file `*.auto.tfvars` được đưa vào Git. File biến thường được đọc như văn bản thuần; bất kỳ ai có quyền đọc repository hoặc artifact chứa file đều có thể xem giá trị bí mật.

Khai báo biến bí mật trong HCL và đánh dấu `sensitive = true` để Terraform che giá trị trong một số thông báo CLI:

```hcl
variable "database_password" {
  description = "Mật khẩu dùng để kết nối cơ sở dữ liệu."
  type        = string
  sensitive   = true
}
```

Thuộc tính `sensitive = true` giúp giảm nguy cơ hiển thị giá trị trong output thông thường, nhưng không phải cơ chế lưu trữ hoặc mã hóa secret. Giá trị vẫn có thể được ghi vào state và plan file nếu Terraform hoặc provider cần lưu nó. Người có quyền đọc state hoặc plan có thể lấy được giá trị đó. Vì vậy, hãy bảo vệ backend state, artifact plan và log như các dữ liệu có thể chứa bí mật.

Trong CI/CD, lưu secret trong secret store được nền tảng hỗ trợ và inject vào môi trường của tiến trình Terraform tại thời điểm chạy. Với input variable dạng string, Terraform có thể đọc biến môi trường có tên `TF_VAR_database_password`:

```shell
# Ví dụ minh họa: giá trị được cấp từ secret store của CI/CD.
export TF_VAR_database_password="$DB_PASSWORD_FROM_SECRET_STORE"
terraform plan -var-file="prod.tfvars"
```

Trong PowerShell, có thể đặt biến môi trường cho phiên hiện tại như sau:

```powershell
$env:TF_VAR_database_password = $env:DB_PASSWORD_FROM_SECRET_STORE
terraform plan -var-file="prod.tfvars"
```

`DB_PASSWORD_FROM_SECRET_STORE` trong ví dụ là biến môi trường do môi trường chạy cung cấp; không thay bằng một mật khẩu viết trực tiếp vào script hoặc repository. Cần bảo đảm secret được cấp trước lệnh Terraform và không bị in ra log. Không truyền secret bằng `-var="database_password=..."` trong môi trường tự động nếu có thể tránh, vì command line có thể bị lưu trong shell history hoặc quan sát bởi tiến trình có quyền phù hợp.

Biến môi trường `TF_VAR_` là một kênh truyền đầu vào, không tự động làm cho secret an toàn. Quyền đọc môi trường tiến trình, log CI và các bước debug cũng cần được kiểm soát. Nếu provider hỗ trợ lấy credential trực tiếp từ biến môi trường hoặc workload identity, ưu tiên cơ chế xác thực đó thay vì chuyển credential qua input variable của Terraform.

## Bảo vệ state và plan

Ngay cả khi secret được inject từ secret store và khai báo `sensitive = true`, Terraform hoặc provider vẫn có thể ghi giá trị vào state. Ví dụ, một resource có thuộc tính password hoặc một provider trả về giá trị nhạy cảm có thể làm state chứa dữ liệu bí mật. Plan file đã lưu cũng có thể chứa giá trị đầu vào và thông tin nhạy cảm.

Áp dụng các nguyên tắc sau:

- Dùng backend từ xa có cơ chế mã hóa khi lưu trữ, kiểm soát truy cập và audit phù hợp.
- Giới hạn người và pipeline được phép đọc state; không coi state là file cấu hình thông thường.
- Không commit `terraform.tfstate`, file backup state hoặc `*.tfplan` vào Git.
- Không in secret bằng `output`, `terraform console`, lệnh debug hoặc câu lệnh shell trong pipeline.
- Che log ở bước chạy CI/CD và không bật debug log kéo dài trong môi trường có secret.
- Bật state locking nếu backend hỗ trợ để tránh nhiều tiến trình đồng thời ghi state.
- Xoay vòng hoặc thu hồi credential nếu nghi ngờ secret đã bị commit, ghi log hoặc chia sẻ sai phạm vi.

Đánh dấu `sensitive` ở variable và output giúp Terraform che giá trị trong các vị trí hiển thị được hỗ trợ, nhưng không thay thế mã hóa state, quyền truy cập hay quản lý vòng đời secret.

## Thiết lập .gitignore và file mẫu

Một `.gitignore` cơ bản có thể loại các file làm việc và file biến cục bộ:

```gitignore
# Terraform working directory and local state
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log

# Local variable files
*.tfvars
*.tfvars.json
```

Các file mẫu như `dev.tfvars.example` hoặc `prod.tfvars.example` không khớp mẫu `*.tfvars`, nên có thể được commit. File mẫu chỉ chứa giá trị giả hoặc placeholder, tuyệt đối không chứa secret thật:

```hcl
# prod.tfvars.example
environment    = "prod"
instance_count = 3
instance_type  = "replace-with-approved-instance-type"
service_name   = "orders-api"
```

Khi thành viên mới tham gia, họ có thể sao chép file mẫu thành `dev.tfvars` hoặc `prod.tfvars`, rồi điền giá trị cấu hình được phép. Nếu dự án cần file secret cục bộ để thử nghiệm, hãy giữ file đó trong `.gitignore`, giới hạn quyền truy cập và xóa khi không còn cần thiết.

Lưu ý: `.gitignore` không tự xóa file đã được Git theo dõi trước đó. Nếu một file chứa secret đã từng được commit, thêm mẫu ignore là chưa đủ. Hãy thu hồi hoặc xoay vòng secret ngay, gỡ file khỏi tracking theo quy trình của nhóm và xử lý lịch sử repository nếu chính sách yêu cầu.

## Quy trình chọn môi trường trong CI/CD

Một pipeline có thể nhận tên môi trường từ biến cấu hình đã được kiểm soát, chọn đúng file `.tfvars`, rồi tạo plan để review. Ví dụ shell rút gọn:

```shell
case "$DEPLOY_ENV" in
  dev)     VAR_FILE="dev.tfvars" ;;
  staging) VAR_FILE="staging.tfvars" ;;
  prod)    VAR_FILE="prod.tfvars" ;;
  *) echo "Unsupported environment"; exit 1 ;;
esac

terraform init
terraform validate
terraform plan -var-file="$VAR_FILE" -out="${DEPLOY_ENV}.tfplan"
```

Pipeline cần kiểm tra `DEPLOY_ENV` từ nguồn đáng tin cậy, giới hạn ai có thể chạy job production và yêu cầu review/phê duyệt trước apply theo quy trình tổ chức. Không để giá trị do người dùng không tin cậy nhập vào tự quyết định backend hoặc workspace production.

Sau khi plan được review, job apply có thể sử dụng đúng plan artifact đã tạo:

```shell
terraform apply "${DEPLOY_ENV}.tfplan"
```

Artifact plan phải được lưu và truyền giữa các job bằng kênh có quyền truy cập phù hợp, thời hạn lưu ngắn và cơ chế xóa sau khi hoàn thành. Vì plan có thể chứa dữ liệu nhạy cảm, không công khai artifact hoặc đính kèm vào log build.

File `.tfvars` chọn giá trị đầu vào cho cấu hình, nhưng không tự chọn workspace hoặc backend. Hãy quản lý backend, workspace và quyền truy cập state theo môi trường một cách độc lập, để tránh trường hợp dùng đúng file biến nhưng ghi nhầm vào state của môi trường khác.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Terraform dùng giá trị khác mong đợi | Một biến được đặt ở nhiều nguồn và nguồn có ưu tiên cao hơn ghi đè | Kiểm tra `-var`, `-var-file`, file auto-loaded, `terraform.tfvars` và `TF_VAR_` |
| Thay đổi `dev.tfvars` nhưng plan không thay đổi | Chưa truyền `-var-file`, đang chạy sai working directory hoặc biến bị nguồn ưu tiên cao hơn ghi đè | Kiểm tra command, thư mục chạy và nguồn giá trị thực tế |
| File biến production tự động được nạp | File có hậu tố `.auto.tfvars` nằm trong thư mục làm việc | Dùng tên `prod.tfvars` và truyền tường minh bằng `-var-file` |
| CI/CD báo thiếu input variable | Secret chưa được inject hoặc tên `TF_VAR_` không khớp tên variable | Kiểm tra tên biến và bước lấy secret, không in giá trị ra log |
| Secret vẫn xuất hiện trong state hoặc plan | `sensitive` chỉ che hiển thị, không đảm bảo loại bỏ dữ liệu khỏi state/plan | Bảo vệ backend và artifact; giảm việc truyền secret vào resource nếu không cần |
| File biến vẫn xuất hiện trong Git dù đã ignore | File đã được tracking trước khi thêm `.gitignore` | Gỡ khỏi tracking theo quy trình, xoay vòng secret đã lộ và kiểm tra lịch sử |
| Plan đúng file biến nhưng tác động nhầm môi trường | Backend hoặc workspace đang trỏ tới môi trường khác | Kiểm tra workspace, backend và thông tin state trước khi plan/apply |

## Bài tự kiểm tra

1. Vì sao nên dùng một bộ file `.tf` chung và nhiều file `.tfvars` theo môi trường?
2. `terraform.tfvars` và `dev.tfvars` khác nhau như thế nào về cách Terraform nạp tự động?
3. Nếu cùng một biến xuất hiện trong `TF_VAR_`, `terraform.tfvars` và `-var-file`, nguồn nào được ưu tiên?
4. Vì sao đánh dấu `sensitive = true` không đủ để bảo vệ secret?
5. Tại sao cần ignore state và plan file ngay cả khi secret được inject từ CI/CD?
6. File `.tfvars` có chọn backend hoặc workspace hay không? Bạn cần kiểm tra gì trước khi apply production?

Bạn hoàn thành bài khi có thể tổ chức file biến theo môi trường, chọn đúng file bằng `-var-file`, giải thích thứ tự ưu tiên của nguồn biến và mô tả cách secret đi từ secret store vào tiến trình Terraform mà không được ghi vào repository. Bạn cũng cần hiểu rằng state và plan vẫn có thể chứa dữ liệu nhạy cảm, vì vậy phải bảo vệ chúng như tài sản quan trọng của hệ thống.
