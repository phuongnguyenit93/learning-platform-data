# Truyền giá trị bằng terraform.tfvars và tệp .auto.tfvars

Input variable giúp một cấu hình Terraform có thể chạy ở nhiều môi trường mà không phải sửa trực tiếp các file `.tf`. Người viết khai báo tên, kiểu dữ liệu và các quy tắc của biến trong cấu hình; giá trị thực tế được truyền khi chạy Terraform. Hai cách phổ biến để cung cấp giá trị là file `terraform.tfvars` và các file có hậu tố `.auto.tfvars`.

Hiểu cách Terraform tự nạp các file này, cách chúng được kết hợp với biến môi trường và tham số dòng lệnh sẽ giúp tránh triển khai nhầm môi trường hoặc ghi đè giá trị ngoài dự kiến. Bài học cũng hướng dẫn cách tổ chức file theo môi trường, xử lý dữ liệu nhạy cảm và làm cho quy trình CI/CD có thể lặp lại.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt khai báo `variable` trong file `.tf` với việc gán giá trị trong file `.tfvars`.
- Tạo và sử dụng `terraform.tfvars`, `terraform.tfvars.json`, `*.auto.tfvars` và `*.auto.tfvars.json`.
- Giải thích thứ tự ưu tiên khi một biến nhận giá trị từ nhiều nguồn.
- Chọn giữa file tự nạp, `-var-file`, `-var` và biến môi trường `TF_VAR_`.
- Tổ chức giá trị theo môi trường mà không vô tình nạp đồng thời cấu hình development và production.
- Truyền input từ root module xuống child module.
- Bảo vệ giá trị nhạy cảm và kiểm tra biến trước khi chạy `plan` hoặc `apply`.

## 2. Khai báo biến và truyền giá trị là hai việc khác nhau

Trong Terraform, khối `variable` khai báo một input mà module chấp nhận. File `.tfvars` cung cấp giá trị cho các input đã khai báo. File giá trị không tạo ra biến mới và không thay thế phần khai báo kiểu dữ liệu.

Ví dụ khai báo trong `variables.tf`:

```hcl
variable "region" {
  type        = string
  description = "Region triển khai tài nguyên"
}

variable "instance_type" {
  type        = string
  description = "Loại máy ảo cần tạo"
  default     = "t3.micro"
}

variable "instance_count" {
  type        = number
  description = "Số lượng máy ảo"
  default     = 1
}

variable "availability_zones" {
  type        = list(string)
  description = "Các availability zone được sử dụng"
}

variable "common_tags" {
  type        = map(string)
  description = "Tags áp dụng cho tài nguyên"
  default     = {}
}
```

Các biến `region` và `availability_zones` không có `default`, vì vậy người chạy phải cung cấp giá trị. `instance_type`, `instance_count` và `common_tags` có mặc định, nên cấu hình vẫn có giá trị nếu không có nguồn input nào ghi đè.

Giá trị được gán trong file biến phải tương thích với kiểu đã khai báo. Terraform có thể chuyển đổi một số kiểu tương thích, nhưng nên viết rõ kiểu mong muốn, đặc biệt với `number`, `bool`, `list`, `set`, `map` và `object` để tránh kết quả khó đoán.

## 3. File `terraform.tfvars`

### 3.1. Tên file và cách tự động nạp

Terraform tự động đọc file `terraform.tfvars` nếu file đó tồn tại trong thư mục root module đang chạy. File này dùng cú pháp gán giá trị của HCL. Mỗi mục là tên một input variable và giá trị tương ứng:

```hcl
region        = "ap-southeast-1"
instance_type = "t3.small"
instance_count = 2

availability_zones = [
  "ap-southeast-1a",
  "ap-southeast-1b",
]

common_tags = {
  Environment = "dev"
  ManagedBy   = "terraform"
  Team        = "platform"
}
```

Không viết khối `variable {}` trong file `.tfvars`; chỉ gán giá trị. Các tên bên trái dấu `=` phải trùng với tên biến được khai báo trong root module. Nếu file gán một tên chưa được khai báo, Terraform có thể cảnh báo rằng giá trị đó không được sử dụng.

File `terraform.tfvars` được nạp tự động khi chạy `plan`, `apply` và các lệnh Terraform cần input trong root module đó. Vì vậy, nếu file chứa giá trị riêng của development, không nên dùng nguyên file đó cho một root module production.

### 3.2. File `terraform.tfvars.json`

Có thể dùng JSON thay cho cú pháp HCL bằng tên `terraform.tfvars.json`. Terraform cũng tự động nạp file này từ thư mục root module:

```json
{
  "region": "ap-southeast-1",
  "instance_type": "t3.small",
  "instance_count": 2,
  "availability_zones": [
    "ap-southeast-1a",
    "ap-southeast-1b"
  ],
  "common_tags": {
    "Environment": "dev",
    "ManagedBy": "terraform",
    "Team": "platform"
  }
}
```

File JSON phải tuân thủ cú pháp JSON chuẩn: tên thuộc tính và chuỗi dùng dấu nháy kép, không có dấu phẩy thừa ở cuối danh sách hoặc object và không có comment. Dùng JSON khi hệ thống sinh file tự động hoặc khi nhóm muốn chuẩn hóa dữ liệu đầu vào bằng công cụ xử lý JSON.

### 3.3. Nếu có cả hai file mặc định

Khi cả `terraform.tfvars` và `terraform.tfvars.json` cùng tồn tại, Terraform nạp cả hai theo thứ tự: `terraform.tfvars` trước, sau đó `terraform.tfvars.json`. Nếu cùng gán một biến, giá trị trong file JSON được nạp sau sẽ ghi đè giá trị trước đó.

Để tránh gây nhầm lẫn khi review, thông thường một root module nên có một nguồn file mặc định chính. Chỉ giữ đồng thời hai file nếu nhóm có lý do rõ ràng và hiểu các biến nào đang bị ghi đè.

## 4. Các file `*.auto.tfvars`

### 4.1. Quy tắc tự động nạp

Ngoài hai tên mặc định, Terraform tự động nạp mọi file trong thư mục root module có tên kết thúc bằng `.auto.tfvars` hoặc `.auto.tfvars.json`. Các file này được xử lý theo thứ tự từ điển (lexical order) của tên file.

Ví dụ:

```text
terraform-project/
  main.tf
  variables.tf
  00-common.auto.tfvars
  10-region.auto.tfvars
  20-environment.auto.tfvars
```

`00-common.auto.tfvars`:

```hcl
common_tags = {
  ManagedBy = "terraform"
  Team      = "platform"
}
```

`10-region.auto.tfvars`:

```hcl
region = "ap-southeast-1"
```

`20-environment.auto.tfvars`:

```hcl
instance_type  = "t3.small"
instance_count = 2
common_tags = {
  ManagedBy   = "terraform"
  Team        = "platform"
  Environment = "staging"
}
```

Vì `20-environment.auto.tfvars` được nạp sau `00-common.auto.tfvars`, giá trị `common_tags` trong file sau thay thế toàn bộ giá trị map trước đó. Terraform không tự động gộp hai map cùng biến thành một map duy nhất. Nếu muốn kết hợp các map, hãy khai báo các biến riêng rồi dùng `merge()` trong cấu hình Terraform, hoặc đặt map hoàn chỉnh trong một file.

### 4.2. Dùng tiền tố để thể hiện thứ tự

Tiền tố số như `00-`, `10-`, `20-` giúp người đọc nhận biết thứ tự nạp và mục đích từng file. Đây là quy ước đặt tên, không phải cú pháp bắt buộc. Nếu hai file cùng gán một biến, file có tên đứng sau theo thứ tự từ điển sẽ có giá trị cuối cùng.

Không nên dựa vào thứ tự tên file để tạo một hệ thống cấu hình quá phức tạp. Khi nhiều file cùng gán một biến, việc tìm nguồn giá trị cuối cùng sẽ khó hơn. Hãy giữ mỗi biến ở một nguồn chính nếu có thể và chỉ override khi có lý do được ghi rõ.

### 4.3. Cẩn thận khi có nhiều file môi trường

Các file `.auto.tfvars` trong cùng root module đều được nạp. Nếu repository chứa cả `dev.auto.tfvars` và `prod.auto.tfvars` trong cùng thư mục, Terraform sẽ đọc cả hai; file đứng sau theo thứ tự tên sẽ ghi đè biến trùng tên. Điều này dễ dẫn đến chạy nhầm môi trường.

Với các cấu hình môi trường loại trừ lẫn nhau, nên dùng một trong hai cách:

- Tách mỗi môi trường thành một root module/thư mục làm việc riêng, mỗi thư mục có file giá trị riêng.
- Lưu file như `dev.tfvars` và `prod.tfvars` rồi chỉ định chính xác một file bằng `-var-file` khi chạy.

Không đổi tên tất cả file môi trường thành `.auto.tfvars` trong cùng thư mục với hy vọng Terraform tự chọn đúng môi trường. Terraform không có quy tắc tự nhận biết môi trường theo tên file.

## 5. So sánh các cách cung cấp input

| Nguồn | Cách sử dụng | Tự động nạp? |
|---|---|---|
| Giá trị `default` | Khai báo trong khối `variable` | Có, khi không có nguồn khác ghi đè |
| Biến môi trường `TF_VAR_name` | Đặt biến môi trường trước khi chạy Terraform | Có |
| `terraform.tfvars` | File HCL có tên mặc định | Có |
| `terraform.tfvars.json` | File JSON có tên mặc định | Có |
| `*.auto.tfvars` | File HCL có hậu tố `.auto.tfvars` | Có, theo thứ tự từ điển |
| `*.auto.tfvars.json` | File JSON có hậu tố `.auto.tfvars.json` | Có, theo thứ tự từ điển |
| `-var-file` | `terraform plan -var-file="staging.tfvars"` | Không, phải chỉ định |
| `-var` | `terraform plan -var="region=ap-southeast-1"` | Không, phải chỉ định |

File `dev.tfvars` hoặc `staging.tfvars` không tự động được nạp chỉ vì nó có đuôi `.tfvars`. Chỉ những tên mặc định và file có hậu tố `.auto.tfvars` hoặc `.auto.tfvars.json` mới được tự nạp.

## 6. Thứ tự ưu tiên khi nhiều nguồn cùng gán một biến

Terraform có thể nhận giá trị cho cùng một biến từ nhiều nguồn. Nguồn được nạp sau có độ ưu tiên cao hơn và ghi đè giá trị trước đó. Theo thứ tự từ thấp đến cao:

1. Giá trị `default` trong khai báo `variable`.
2. Biến môi trường có tiền tố `TF_VAR_`.
3. File `terraform.tfvars`.
4. File `terraform.tfvars.json`.
5. Các file `*.auto.tfvars` và `*.auto.tfvars.json`, theo thứ tự từ điển.
6. Các tham số `-var` và `-var-file` trên dòng lệnh, theo thứ tự được truyền vào.

Ví dụ, giả sử `instance_type` có `default = "t3.micro"`, biến môi trường đặt thành `t3.small`, `terraform.tfvars` đặt thành `t3.medium`, `10-prod.auto.tfvars` đặt thành `t3.large`, và lệnh chạy thêm `-var="instance_type=t3.xlarge"`. Giá trị cuối cùng là `t3.xlarge` vì tham số dòng lệnh được xử lý sau các nguồn còn lại.

Bảng minh họa:

| Nguồn | Giá trị `instance_type` |
|---|---|
| `default` | `t3.micro` |
| `TF_VAR_instance_type` | `t3.small` |
| `terraform.tfvars` | `t3.medium` |
| `10-prod.auto.tfvars` | `t3.large` |
| `-var` trên dòng lệnh | `t3.xlarge` |
| **Giá trị Terraform sử dụng** | **`t3.xlarge`** |

Khi nhiều tham số `-var` hoặc `-var-file` cùng gán một biến, tham số xuất hiện sau cùng trong lệnh sẽ thắng. Vì thế, thứ tự trong script CI/CD là một phần của hành vi cấu hình và cần được review.

## 7. Dùng `-var-file` và `-var`

### 7.1. Chọn một file theo môi trường

Với file có tên không thuộc nhóm tự động nạp, truyền rõ ràng bằng `-var-file`:

```text
terraform-project/
  main.tf
  variables.tf
  environments/
    dev.tfvars
    staging.tfvars
    prod.tfvars
```

Ví dụ chạy plan với staging:

```bash
terraform plan -var-file="environments/staging.tfvars"
```

Áp dụng cũng có thể dùng cùng file:

```bash
terraform apply -var-file="environments/staging.tfvars"
```

Khi cần một plan có thể review trước, lưu plan cùng lần chạy đã chỉ định file biến:

```bash
terraform plan -var-file="environments/staging.tfvars" -out=staging.tfplan
terraform show staging.tfplan
terraform apply staging.tfplan
```

Plan đã lưu chứa các giá trị input đã được sử dụng tại thời điểm tạo plan. Bảo vệ file plan như một artifact nhạy cảm và áp dụng đúng plan đã review trong cùng môi trường.

### 7.2. Ghi đè một giá trị bằng `-var`

`-var` phù hợp cho một vài giá trị cần thay đổi nhanh hoặc cho tham số được pipeline truyền trực tiếp:

```bash
terraform plan \
  -var-file="environments/staging.tfvars" \
  -var="instance_count=3"
```

Ví dụ này lấy phần lớn giá trị từ file staging và ghi đè `instance_count` thành `3`. Khi truyền chuỗi có dấu cách, dấu nháy hoặc cấu trúc phức tạp, cách quote phụ thuộc shell. Với danh sách hoặc object, dùng file biến thường dễ đọc và ít lỗi hơn.

### 7.3. Không dựa vào prompt trong CI

Nếu một biến bắt buộc không có default và không được cung cấp từ bất kỳ nguồn nào, Terraform có thể hỏi người chạy nhập giá trị. Trong pipeline tự động, dùng `-input=false` để Terraform không chờ nhập tương tác:

```bash
terraform plan -input=false -var-file="environments/staging.tfvars"
```

Nếu thiếu biến bắt buộc, lệnh sẽ báo lỗi thay vì dừng chờ nhập. Điều này giúp pipeline thất bại sớm và tránh dùng giá trị nhập thủ công ngoài quy trình.

## 8. Cung cấp giá trị qua biến môi trường `TF_VAR_`

Tên biến môi trường có dạng `TF_VAR_<tên_biến>`. Ví dụ, input `region` có thể nhận giá trị từ `TF_VAR_region`:

```bash
# Linux/macOS shell
export TF_VAR_region="ap-southeast-1"
export TF_VAR_instance_count=2
terraform plan
```

Trong PowerShell:

```powershell
$env:TF_VAR_region = "ap-southeast-1"
$env:TF_VAR_instance_count = "2"
terraform plan
```

Biến môi trường tiện lợi khi CI lấy giá trị từ secret store hoặc khi công cụ chạy Terraform đã quản lý environment variables. Tuy nhiên, biến môi trường có độ ưu tiên thấp hơn các file tfvars tự động nạp và tham số dòng lệnh. Một file `.auto.tfvars` có thể ghi đè giá trị `TF_VAR_` mà người chạy tưởng đang được sử dụng.

Với kiểu phức hợp, giá trị `TF_VAR_` cần được biểu diễn theo cú pháp mà Terraform có thể phân tích. Ví dụ một danh sách có thể được truyền dưới dạng chuỗi biểu thức HCL. Do việc quote và escape khác nhau giữa shell, nên dùng file biến cho cấu trúc phức tạp nếu quy trình cho phép.

## 9. Tổ chức file biến theo môi trường

### 9.1. Một root module cho mỗi môi trường

Một cách dễ kiểm soát là đặt mỗi môi trường trong thư mục riêng, mỗi thư mục có root module và backend tương ứng:

```text
infrastructure/
  modules/
    application/
      main.tf
      variables.tf
      outputs.tf
  environments/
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
```

Mỗi thư mục môi trường có thể gọi module dùng chung từ `../../modules/application`, nhưng có file biến, provider và backend riêng. Chạy Terraform từ đúng thư mục môi trường giúp file `terraform.tfvars` và các file `.auto.tfvars` được nạp trong phạm vi dự kiến.

### 9.2. Một root module với file biến được chọn rõ ràng

Với dự án nhỏ hoặc cấu trúc repository đã thống nhất, có thể dùng một root module và nhiều file biến bên ngoài:

```text
infrastructure/
  main.tf
  variables.tf
  environments/
    dev.tfvars
    staging.tfvars
    prod.tfvars
```

Khi chạy, chỉ định đúng file cần dùng bằng `-var-file`. Đây là cách minh bạch khi các môi trường loại trừ nhau. Tránh đặt tất cả các file môi trường dưới tên `.auto.tfvars` trong cùng thư mục root vì Terraform sẽ nạp tất cả.

### 9.3. Không trộn file ví dụ với file tự nạp

File `terraform.tfvars.example` hoặc `dev.tfvars.example` thường được commit để minh họa các biến cần thiết. Các tên này không khớp quy tắc tự động nạp, vì vậy người dùng phải sao chép thành tên phù hợp hoặc chỉ định bằng `-var-file` sau khi điền giá trị.

Không đặt một file mẫu có hậu tố `.auto.tfvars` trong thư mục làm việc đang chạy. File mẫu phải có tên không bị Terraform tự động nạp, ví dụ `terraform.tfvars.example`.

## 10. Biến nhạy cảm và quản lý bí mật

Các file `.tfvars` là file văn bản thuần. Terraform không tự mã hóa nội dung của chúng. Nếu file chứa mật khẩu, token, private key hoặc thông tin truy cập, bất kỳ người nào có quyền đọc file đều có thể đọc giá trị đó.

Đánh dấu biến `sensitive = true` để hạn chế hiển thị giá trị trong một số đầu ra của CLI:

```hcl
variable "database_password" {
  type        = string
  description = "Mật khẩu kết nối database"
  sensitive   = true
}
```

`sensitive` không mã hóa file `.tfvars`, không xóa giá trị khỏi state và không bảo đảm giá trị không xuất hiện trong mọi log hoặc artifact. Cần bảo vệ cả nguồn cấp giá trị, state, file plan và hệ thống CI.

Các thực hành nên áp dụng:

- Không commit file `.tfvars` chứa bí mật vào Git.
- Dùng secret manager hoặc cơ chế secrets của CI để cung cấp giá trị khi chạy.
- Giới hạn quyền đọc file biến, log, state và artifact plan.
- Dùng danh tính ngắn hạn hoặc cơ chế federation khi nền tảng hỗ trợ.
- Không in biến nhạy cảm ra output, debug log hoặc lệnh shell.
- Xoay vòng bí mật nếu file hoặc log đã bị đưa vào nơi không được phép.

Ví dụ `.gitignore` cơ bản:

```gitignore
*.tfvars
*.tfvars.json
!*.tfvars.example
!*.tfvars.json.example
*.tfstate
*.tfstate.*
*.tfplan
.terraform/
```

File mẫu có thể commit nếu chỉ chứa giá trị giả lập, không nhạy cảm. Hãy kiểm tra các ngoại lệ `.gitignore` phù hợp với cách nhóm đặt tên file thực tế.

## 11. Input variable trong child module

File `terraform.tfvars` và các file tự nạp cung cấp giá trị cho input variable của root module đang chạy. Chúng không tự động gán giá trị cho input variable của mọi child module.

Ví dụ root module có biến `region` và `instance_type`, rồi truyền chúng cho child module:

```hcl
variable "region" {
  type = string
}

variable "instance_type" {
  type = string
}

provider "aws" {
  region = var.region
}

module "application" {
  source        = "../../modules/application"
  instance_type = var.instance_type
  region        = var.region
}
```

Child module cần khai báo các biến mà nó nhận trong file `.tf` của chính nó. Root module quyết định giá trị truyền xuống thông qua các thuộc tính trong khối `module`. Nếu child module có `default`, giá trị đó được sử dụng khi root module không truyền input tương ứng.

Không đặt file `terraform.tfvars` bên trong child module với kỳ vọng Terraform tự nạp file đó khi root module chạy. Muốn cấu hình child module, hãy truyền input từ root module hoặc gọi nó như một root module độc lập trong một lần chạy khác.

## 12. Kiểm tra giá trị được Terraform sử dụng

Khi một biến có thể được gán từ nhiều nguồn, cần xác minh giá trị cuối cùng trước khi áp dụng thay đổi.

Các bước kiểm tra cơ bản:

1. Tìm khai báo `variable` để biết kiểu, default, validation và liệu biến có nhạy cảm không.
2. Liệt kê file tự nạp trong đúng thư mục root module: `terraform.tfvars`, `terraform.tfvars.json` và mọi `*.auto.tfvars*` phù hợp.
3. Kiểm tra tên file và thứ tự từ điển của các file `.auto.tfvars`.
4. Kiểm tra script hoặc pipeline có truyền `-var`, `-var-file` hay `TF_VAR_` không.
5. Chạy `terraform plan` và đọc phần input ảnh hưởng đến thay đổi dự kiến; không suy đoán từ tên file.

Có thể dùng `terraform console` để đánh giá một biểu thức tham chiếu biến trong cấu hình, hoặc dùng output không nhạy cảm để quan sát giá trị đã chuẩn hóa. Không tạo output debug cho bí mật chỉ để kiểm tra input.

## 13. Quy trình đề xuất cho nhóm và CI/CD

Một quy trình có thể lặp lại nên xác định rõ root module, file biến, backend và danh tính được dùng:

```bash
# Ví dụ trong pipeline staging
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -input=false \
  -var-file="environments/staging.tfvars" \
  -out="staging.tfplan"
terraform show "staging.tfplan"
```

Sau khi plan được review và phê duyệt, pipeline áp dụng đúng file plan đã lưu trong cùng workspace và backend:

```bash
terraform apply -input=false "staging.tfplan"
```

Không tạo plan với file biến của một môi trường rồi áp dụng sang môi trường khác. Không chỉnh sửa file biến giữa bước plan và apply rồi kỳ vọng plan cũ tự cập nhật. Nếu input, state hoặc cấu hình thay đổi, hãy tạo plan mới và review lại.

Trong CI, dùng `-input=false` để ngăn prompt và cấu hình rõ ràng file biến cần dùng. Không dựa vào file `.auto.tfvars` tình cờ có trên runner vì điều đó làm kết quả phụ thuộc vào trạng thái thư mục. Giữ phiên bản provider trong lock file và dùng backend/locking để tránh các job cùng ghi một state.

## 14. Các lỗi thường gặp

| Tình huống | Nguyên nhân | Cách khắc phục |
|---|---|---|
| `dev.tfvars` không được tự nạp | Tên file không phải tên mặc định và không có hậu tố `.auto.tfvars` | Truyền bằng `-var-file` hoặc đổi tên theo quy ước có chủ đích |
| File `prod.auto.tfvars` ghi đè biến development | Mọi file `.auto.tfvars` trong root module đều được nạp | Tách root module hoặc dùng file môi trường với `-var-file` |
| Giá trị `TF_VAR_` không có hiệu lực | File tfvars hoặc tham số CLI có độ ưu tiên cao hơn | Kiểm tra toàn bộ nguồn input theo thứ tự ưu tiên |
| Map trong file sau làm mất key ở file trước | Giá trị biến map bị ghi đè toàn bộ, không tự merge | Dùng `merge()` trong cấu hình hoặc đặt map hoàn chỉnh ở một nguồn |
| Biến trong child module vẫn dùng default | File tfvars chỉ gán biến của root module | Truyền giá trị qua thuộc tính của khối `module` |
| CI chờ nhập biến | Biến bắt buộc chưa được cung cấp và input tương tác vẫn bật | Cung cấp file/giá trị và dùng `-input=false` |
| File tfvars chứa bí mật bị commit | File văn bản thuần không tự bảo vệ dữ liệu | Thêm ignore, dùng secret manager và kiểm tra lịch sử Git |
| File mẫu bị nạp ngoài ý muốn | File mẫu được đặt tên khớp quy tắc tự nạp | Dùng tên `.tfvars.example` không khớp `.auto.tfvars` |

## 15. Lộ trình thực hành

Có thể luyện tập theo các bước sau trong một root module sandbox:

| Chặng | Thực hành | Kết quả cần xác nhận |
|---|---|---|
| 1. Khai báo input | Tạo biến string, number, bool, list và map | `terraform validate` nhận cấu hình hợp lệ |
| 2. Tạo file mặc định | Gán giá trị trong `terraform.tfvars` | Plan sử dụng đúng các giá trị đã khai báo |
| 3. Thử file JSON | Tạo `terraform.tfvars.json` và quan sát thứ tự ghi đè | Hiểu file HCL mặc định và JSON mặc định được nạp ra sao |
| 4. Thử auto files | Tạo hai file `.auto.tfvars` có tiền tố thứ tự | Xác định được file nào cung cấp giá trị cuối |
| 5. Thử CLI override | Truyền `-var-file` và `-var` | Giá trị dòng lệnh có độ ưu tiên cao nhất |
| 6. Thử môi trường | Đặt `TF_VAR_region` rồi so sánh với tfvars | Giải thích được vì sao file có thể ghi đè biến môi trường |
| 7. Tách môi trường | Tạo dev và staging với file được chọn rõ ràng | Không nạp nhầm hai bộ giá trị trong cùng một root module |
| 8. Thử child module | Truyền biến root xuống module con | Module con nhận đúng input và output mong muốn |

Khi thực hành, dùng `plan` và các giá trị không nhạy cảm để quan sát kết quả. Không cần tạo tài nguyên thật chỉ để xác nhận quy tắc nạp file biến.

## 16. Checklist trước khi chạy plan/apply

- [ ] Đang chạy từ đúng thư mục root module.
- [ ] Các input variable được khai báo với type, description, default và validation phù hợp.
- [ ] Đã biết file `terraform.tfvars` hoặc `terraform.tfvars.json` nào được tự nạp.
- [ ] Đã kiểm tra tất cả file `.auto.tfvars` và thứ tự từ điển của chúng.
- [ ] Không đặt file dev và prod tự động nạp cạnh nhau trong cùng root module nếu chúng loại trừ nhau.
- [ ] Các file có tên tùy chọn được chỉ định rõ bằng `-var-file`.
- [ ] Đã kiểm tra biến môi trường `TF_VAR_` và các tham số `-var`/`-var-file` trong script.
- [ ] Đã hiểu nguồn nào ghi đè nguồn nào nếu một biến xuất hiện nhiều lần.
- [ ] Input của child module được truyền tường minh từ root module.
- [ ] File chứa bí mật, state và plan được bảo vệ; file mẫu không có dữ liệu thật.
- [ ] CI dùng `-input=false` và chọn file biến theo môi trường một cách rõ ràng.
- [ ] Đã review plan trước khi apply.

## 17. Câu hỏi tự đánh giá

1. Khối `variable` và file `terraform.tfvars` có trách nhiệm khác nhau như thế nào?
2. Những tên file nào được Terraform tự động nạp trong root module?
3. Vì sao `dev.tfvars` không tự được nạp nhưng `dev.auto.tfvars` lại được nạp?
4. Nếu hai file `.auto.tfvars` cùng gán `region`, Terraform chọn giá trị nào?
5. Thứ tự ưu tiên giữa `TF_VAR_region`, `terraform.tfvars`, `.auto.tfvars` và `-var` là gì?
6. Vì sao không nên đặt cả `dev.auto.tfvars` và `prod.auto.tfvars` trong cùng một root module?
7. Làm thế nào để truyền giá trị từ root module xuống child module?
8. Đánh dấu `sensitive = true` có đủ để bảo vệ bí mật trong file tfvars và state không? Vì sao?

Người học sẵn sàng cho bài thực hành tiếp theo khi có thể dự đoán chính xác giá trị cuối cùng của từng input variable, giải thích nguồn tạo ra giá trị đó và cấu hình một lần chạy riêng cho môi trường mong muốn.
