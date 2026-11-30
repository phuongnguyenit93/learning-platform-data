# Truyền giá trị qua -var, -var-file và biến môi trường TF_VAR

## 1. Vì sao cần nhiều cách truyền biến đầu vào?

Terraform dùng input variable để nhận những giá trị có thể thay đổi giữa các lần triển khai hoặc giữa các môi trường. Ví dụ, cùng một module có thể tạo mạng cho môi trường phát triển, kiểm thử và sản xuất, nhưng mỗi môi trường dùng region, CIDR, loại máy chủ, số lượng subnet và thẻ quản lý khác nhau.

Khai báo biến giúp tách cấu hình có thể tái sử dụng khỏi giá trị cụ thể của từng lần chạy. Terraform cung cấp nhiều cách truyền các giá trị đó:

- `-var` truyền một giá trị trực tiếp trên dòng lệnh.
- `-var-file` nạp nhiều giá trị từ một tệp biến.
- Biến môi trường có tiền tố `TF_VAR_` cung cấp giá trị từ shell, hệ thống CI/CD hoặc môi trường chạy.

Ba cách này đều cung cấp giá trị cho các biến đã khai báo trong cấu hình Terraform. Chúng khác nhau ở cách lưu trữ, khả năng tái sử dụng, mức độ thuận tiện khi tự động hóa và thứ tự ưu tiên khi cùng một biến được gán ở nhiều nơi.

## 2. Khai báo input variable

Trước khi truyền giá trị, module cần khai báo biến bằng khối `variable`. Có thể chỉ định kiểu, mô tả, giá trị mặc định, tính nhạy cảm và các điều kiện validation.

```hcl
variable "aws_region" {
  description = "Region triển khai hạ tầng"
  type        = string
  default     = "ap-southeast-1"
}

variable "instance_type" {
  description = "Loại máy chủ cho workload"
  type        = string
  default     = "t3.small"
}

variable "environment" {
  description = "Tên môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment chỉ được là dev, test hoặc prod."
  }
}
```

`aws_region` và `instance_type` có giá trị mặc định nên người dùng có thể bỏ qua nếu chấp nhận mặc định. `environment` không có default, vì vậy Terraform cần nhận giá trị từ một nguồn khác hoặc hỏi người dùng khi chạy tương tác. Trong CI/CD, nên truyền rõ mọi biến bắt buộc để pipeline không bị dừng chờ nhập dữ liệu.

Tên biến trong cấu hình được tham chiếu bằng `var.<ten_bien>`, ví dụ `var.aws_region`. Tên biến trong lệnh `-var`, trong tệp `.tfvars` và phần sau tiền tố `TF_VAR_` phải khớp chính xác với tên khai báo.

## 3. Truyền một giá trị bằng `-var`

Tùy chọn `-var` truyền một cặp `tên_biến=giá_trị` trực tiếp cho lệnh Terraform. Có thể truyền nhiều tùy chọn `-var` trong cùng một lệnh:

```bash
terraform plan \
  -var='aws_region="ap-southeast-1"' \
  -var='instance_type="t3.medium"' \
  -var='environment="test"'
```

Trong ví dụ, ba biến được gán cho lần lập kế hoạch hiện tại. Giá trị sau dấu `=` được Terraform phân tích như biểu thức HCL; với chuỗi, đặt giá trị trong dấu nháy kép bên trong đối số để biểu diễn rõ kiểu chuỗi. Với số và boolean, có thể truyền biểu thức tương ứng như `-var='replicas=3'` hoặc `-var='enable_monitoring=true'`.

Có thể dùng `-var` với `terraform plan`, `terraform apply` và các lệnh Terraform khác có hỗ trợ input variable. Cách này phù hợp khi thử nhanh một giá trị hoặc ghi đè một vài biến trong lần chạy cụ thể.

### 3.1. Truyền kiểu phức hợp bằng `-var`

Giá trị của list, map và object được viết dưới dạng biểu thức HCL:

```bash
terraform plan \
  -var='availability_zones=["ap-southeast-1a","ap-southeast-1b"]' \
  -var='tags={Environment="test",ManagedBy="Terraform"}'
```

Đối với object lồng nhau, biểu thức có thể trở nên dài và khó đọc. Khi giá trị gồm nhiều thuộc tính, dùng `-var-file` thường dễ bảo trì hơn.

### 3.2. Lưu ý khi dùng trên PowerShell

Trên Windows PowerShell, có thể viết lệnh trên một dòng hoặc dùng dấu backtick để xuống dòng:

```powershell
terraform plan `
  -var 'aws_region="ap-southeast-1"' `
  -var 'instance_type="t3.medium"' `
  -var 'environment="test"'
```

PowerShell dùng dấu backtick để nối dòng. Khi sao chép lệnh, không để khoảng trắng sau backtick vì ký tự đó phải là ký tự cuối cùng trên dòng. Cần chú ý quy tắc trích dẫn của shell để giá trị được chuyển nguyên vẹn tới Terraform.

## 4. Truyền nhiều biến bằng `-var-file`

`-var-file` yêu cầu Terraform đọc các giá trị biến từ một tệp. Tệp có phần mở rộng `.tfvars` hoặc `.tfvars.json` và chứa các giá trị theo tên biến đã khai báo.

Ví dụ tệp `environments/test.tfvars`:

```hcl
aws_region    = "ap-southeast-1"
instance_type = "t3.medium"
environment   = "test"
replicas      = 2

tags = {
  Environment = "test"
  ManagedBy   = "Terraform"
  Owner       = "platform-team"
}
```

Chạy Terraform với tệp đó:

```bash
terraform plan -var-file="environments/test.tfvars"
```

Tệp `.tfvars` dùng cú pháp gán giá trị HCL, không phải một tệp cấu hình Terraform đầy đủ. Không đặt khối `variable`, `resource` hoặc `provider` trong tệp này. Tệp chỉ chứa các phép gán như `aws_region = "..."`.

### 4.1. Dùng tệp JSON

Terraform cũng đọc tệp biến JSON có phần mở rộng `.tfvars.json`. Ví dụ `environments/test.tfvars.json`:

```json
{
  "aws_region": "ap-southeast-1",
  "instance_type": "t3.medium",
  "environment": "test",
  "replicas": 2,
  "tags": {
    "Environment": "test",
    "ManagedBy": "Terraform",
    "Owner": "platform-team"
  }
}
```

Tệp JSON hữu ích khi giá trị được sinh tự động bởi công cụ khác hoặc được quản lý trong pipeline. JSON phải hợp lệ, dùng dấu nháy kép cho tên thuộc tính và chuỗi, đồng thời không hỗ trợ comment như HCL.

### 4.2. Truyền nhiều tệp biến

Có thể chỉ định nhiều `-var-file` trong cùng một lệnh:

```bash
terraform plan \
  -var-file="environments/common.tfvars" \
  -var-file="environments/test.tfvars"
```

Terraform đọc các tệp theo thứ tự xuất hiện trên dòng lệnh. Nếu một biến được gán nhiều lần, giá trị từ nguồn có độ ưu tiên cao hơn sẽ được sử dụng; giữa các tùy chọn cùng loại, giá trị được cung cấp sau cùng ghi đè giá trị trước đó. Vì vậy, có thể đặt cấu hình chung trong tệp đầu tiên và ghi đè một số biến theo môi trường trong tệp tiếp theo.

## 5. Truyền giá trị qua biến môi trường `TF_VAR_`

Terraform nhận giá trị đầu vào từ biến môi trường có tên theo mẫu `TF_VAR_<tên_biến>`. Ví dụ, biến Terraform `aws_region` có thể được cung cấp bằng biến môi trường `TF_VAR_aws_region`.

Trên Bash hoặc shell tương thích:

```bash
export TF_VAR_aws_region="ap-southeast-1"
export TF_VAR_instance_type="t3.medium"
export TF_VAR_environment="test"

terraform plan
```

Trên Windows PowerShell:

```powershell
$env:TF_VAR_aws_region = "ap-southeast-1"
$env:TF_VAR_instance_type = "t3.medium"
$env:TF_VAR_environment = "test"

terraform plan
```

Các biến môi trường này tồn tại trong môi trường shell hiện tại và thường được truyền cho tiến trình Terraform được chạy từ shell đó. Khi mở một terminal mới, các giá trị được gán tạm trong terminal cũ có thể không còn. Điều này hữu ích khi script hoặc pipeline cần truyền giá trị mà không phải ghi chúng vào dòng lệnh.

### 5.1. Truyền kiểu phức hợp qua TF_VAR

Với biến kiểu list, map hoặc object, giá trị môi trường cần được biểu diễn dưới dạng cú pháp tương thích với HCL. JSON là một tập con phù hợp cho nhiều cấu trúc đơn giản.

Bash:

```bash
export TF_VAR_tags='{"Environment":"test","ManagedBy":"Terraform"}'
export TF_VAR_availability_zones='["ap-southeast-1a","ap-southeast-1b"]'
```

PowerShell:

```powershell
$env:TF_VAR_tags = '{"Environment":"test","ManagedBy":"Terraform"}'
$env:TF_VAR_availability_zones = '["ap-southeast-1a","ap-southeast-1b"]'
```

Với object lồng nhau, cần giữ đúng cấu trúc thuộc tính và kiểu mà biến khai báo yêu cầu. Nếu giá trị đến từ JSON, có thể tạo JSON bằng công cụ phù hợp rồi truyền chuỗi JSON đó vào biến môi trường. Khi cấu trúc phức tạp hoặc cần lưu cấu hình có thể review, tệp `.tfvars` thường dễ đọc hơn.

### 5.2. Xóa biến môi trường sau khi sử dụng

Để tránh giá trị của lần chạy trước vô tình ảnh hưởng đến lần chạy sau, xóa biến môi trường tạm khi không còn cần:

Bash:

```bash
unset TF_VAR_aws_region
unset TF_VAR_instance_type
unset TF_VAR_environment
```

PowerShell:

```powershell
Remove-Item Env:TF_VAR_aws_region
Remove-Item Env:TF_VAR_instance_type
Remove-Item Env:TF_VAR_environment
```

Nếu biến đã được đặt ở cấp người dùng hoặc hệ thống, cách xóa cần phù hợp với nơi đã tạo biến. Các lệnh trên chỉ xóa giá trị trong phiên shell hiện tại.

## 6. Thứ tự ưu tiên khi một biến được truyền từ nhiều nguồn

Terraform có quy tắc ưu tiên để quyết định giá trị cuối cùng khi cùng một biến được gán từ nhiều nguồn. Theo thứ tự từ thấp đến cao:

1. Biến môi trường `TF_VAR_<name>`.
2. Tệp `terraform.tfvars`, nếu tồn tại.
3. Tệp `terraform.tfvars.json`, nếu tồn tại.
4. Các tệp `*.auto.tfvars` và `*.auto.tfvars.json`, được xử lý theo thứ tự tên từ điển.
5. Các tùy chọn `-var` và `-var-file` trên dòng lệnh, theo thứ tự xuất hiện.

Nếu một biến được khai báo nhiều lần trong cùng một nhóm nguồn, giá trị xuất hiện sau cùng theo thứ tự xử lý sẽ ghi đè giá trị trước đó. Các tùy chọn `-var` và `-var-file` được xử lý theo thứ tự mà chúng xuất hiện trên dòng lệnh.

Giá trị `default` trong khai báo `variable` được dùng khi không có giá trị nào được cung cấp từ các nguồn trên. Khi biến không có default và không được gán, Terraform có thể yêu cầu nhập tương tác; trong pipeline không tương tác, thiếu biến bắt buộc sẽ làm lệnh thất bại.

Ví dụ, giả sử cùng biến `aws_region` có các giá trị:

| Nguồn | Giá trị |
| --- | --- |
| `default` trong `variable` | `us-east-1` |
| `TF_VAR_aws_region` | `ap-southeast-1` |
| `terraform.tfvars` | `ap-southeast-2` |
| `test.auto.tfvars` | `ap-southeast-3` |
| `-var-file="environments/test.tfvars"` | `ap-southeast-4` |
| `-var='aws_region="ap-southeast-5"'` | `ap-southeast-5` |

Khi tất cả các nguồn cùng được áp dụng, giá trị cuối cùng là `ap-southeast-5` vì `-var` trên dòng lệnh có độ ưu tiên cao nhất. Trong thực tế, không nên cố tình đặt cùng một biến ở quá nhiều nguồn vì sẽ khó truy vết giá trị đang được dùng.

## 7. Kết hợp các cách truyền biến theo môi trường

Một cách tổ chức thường gặp là lưu các giá trị không nhạy cảm, ít thay đổi trong tệp biến theo môi trường; dùng `TF_VAR_` để truyền giá trị từ môi trường chạy; và dùng `-var` để ghi đè có chủ đích một giá trị khi thử nghiệm hoặc trong bước triển khai.

Ví dụ cấu trúc thư mục:

```text
terraform/
  main.tf
  variables.tf
  outputs.tf
  environments/
    dev.tfvars
    test.tfvars
    prod.tfvars
```

Một lần lập kế hoạch cho môi trường kiểm thử:

```bash
terraform init
terraform plan -var-file="environments/test.tfvars"
```

Nếu cần thay một giá trị cho lần chạy cụ thể, có thể bổ sung `-var`:

```bash
terraform plan \
  -var-file="environments/test.tfvars" \
  -var='instance_type="t3.large"'
```

Trong ví dụ này, `instance_type` lấy giá trị từ `-var`, còn các biến khác lấy từ tệp test hoặc các nguồn có độ ưu tiên thấp hơn. Hãy xem lại `terraform plan` để xác nhận region, loại máy chủ, số lượng bản sao và các giá trị quan trọng trước khi apply.

## 8. Dùng cùng giá trị đầu vào cho plan và apply

Kế hoạch cần được áp dụng với cùng bộ giá trị đã dùng để tạo kế hoạch. Nếu chạy plan với một tệp biến rồi apply bằng một tệp khác, hạ tầng có thể được triển khai theo ý định khác với điều đã được xem xét.

Với quy trình tương tác đơn giản, có thể chỉ định cùng tệp biến ở cả hai lệnh:

```bash
terraform plan -var-file="environments/test.tfvars"
terraform apply -var-file="environments/test.tfvars"
```

Với quy trình có phê duyệt, nên lưu kế hoạch:

```bash
terraform plan \
  -var-file="environments/test.tfvars" \
  -out="test.tfplan"

terraform show "test.tfplan"
terraform apply "test.tfplan"
```

Tệp saved plan lưu lại các giá trị đầu vào và kế hoạch đã tính toán. Khi áp dụng saved plan, không truyền lại các tùy chọn `-var` hoặc `-var-file`; Terraform sử dụng thông tin đã lưu trong tệp kế hoạch. Cần bảo vệ tệp plan vì nó có thể chứa dữ liệu nhạy cảm và thông tin về hạ tầng.

Nếu cấu hình, state hoặc môi trường thay đổi làm saved plan không còn hợp lệ, Terraform có thể từ chối áp dụng. Khi đó cần lập kế hoạch mới với đúng bộ biến hiện tại, xem xét lại thay đổi và xin phê duyệt theo quy trình.

## 9. Bảo vệ dữ liệu nhạy cảm khi truyền biến

Không phải mọi input variable đều là dữ liệu công khai. Mật khẩu, token, khóa API, thông tin kết nối và các giá trị bí mật cần được xử lý theo chính sách bảo mật của hệ thống.

Có thể đánh dấu biến là `sensitive`:

```hcl
variable "database_password" {
  description = "Mật khẩu quản trị cơ sở dữ liệu"
  type        = string
  sensitive   = true
}
```

Terraform sẽ hạn chế hiển thị giá trị nhạy cảm trong một số đầu ra CLI. Tuy nhiên, `sensitive = true` không tự mã hóa giá trị trong state hoặc tệp kế hoạch và không ngăn giá trị bị ghi vào log bởi công cụ bên ngoài. Người có quyền đọc state hoặc plan có thể tiếp cận dữ liệu nhạy cảm.

Tránh truyền bí mật bằng `-var` trên dòng lệnh vì lệnh có thể lưu trong lịch sử shell, log CI/CD hoặc xuất hiện trong danh sách tiến trình tùy hệ điều hành. Tệp `.tfvars` chứa bí mật không nên commit vào kho mã nguồn. Nếu dùng `TF_VAR_` cho bí mật, hãy lấy giá trị từ secret manager hoặc cơ chế bảo mật của CI/CD, giới hạn quyền truy cập và xóa biến khỏi môi trường sau khi chạy.

Với dữ liệu bí mật, cần bảo vệ cả backend state, bản sao lưu state, tệp plan và artifact. Cấu hình Terraform có thể che giá trị trên màn hình nhưng không thay thế hệ thống quản lý bí mật.

## 10. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Terraform yêu cầu nhập biến khi chạy | Biến không có default và chưa được truyền từ nguồn nào | Truyền `-var`, `-var-file` hoặc `TF_VAR_` trước khi chạy |
| Giá trị không thay đổi dù đã sửa tệp biến | Một nguồn có độ ưu tiên cao hơn đang ghi đè | Kiểm tra biến môi trường và các tùy chọn dòng lệnh |
| Tệp `dev.tfvars` không được tự nạp | Tên tệp không thuộc nhóm tự động nạp | Dùng `-var-file="dev.tfvars"` hoặc đổi tên thành `dev.auto.tfvars` nếu muốn tự nạp |
| Biến môi trường không được nhận | Sai tiền tố hoặc sai tên biến | Dùng đúng mẫu `TF_VAR_<tên_biến>` và kiểm tra môi trường của tiến trình Terraform |
| Giá trị list hoặc object báo lỗi kiểu | Cú pháp biểu thức hoặc cấu trúc không khớp type constraint | Kiểm tra dấu ngoặc, dấu nháy và kiểu khai báo |
| Giá trị có vẻ bị ghi đè | Cùng biến được gán ở nhiều nguồn | Áp dụng quy tắc ưu tiên và loại bỏ nguồn không cần thiết |
| Apply không dùng cùng giá trị đã plan | Giá trị đầu vào thay đổi giữa hai lần chạy | Dùng cùng tệp biến hoặc áp dụng saved plan đã được xem xét |
| Bí mật xuất hiện trong log | Giá trị được truyền qua dòng lệnh hoặc công cụ in môi trường | Chuyển sang secret manager, hạn chế log và bảo vệ state/plan |

Một lỗi quan trọng là cho rằng Terraform tự nạp mọi tệp có phần mở rộng `.tfvars`. Terraform chỉ tự nạp các tên tệp đặc biệt như `terraform.tfvars`, `terraform.tfvars.json` và các tệp `*.auto.tfvars` hoặc `*.auto.tfvars.json`. Tệp mang tên tùy ý như `dev.tfvars` cần được chỉ định bằng `-var-file`.

## 11. Quy trình kiểm tra và thực hành

Có thể thực hành bằng một biến region, loại máy chủ và một map thẻ. Trước tiên khai báo biến trong `variables.tf`, sau đó tạo `environments/test.tfvars` với giá trị của môi trường kiểm thử.

```hcl
# variables.tf
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "environment" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}
```

```hcl
# environments/test.tfvars
aws_region    = "ap-southeast-1"
instance_type = "t3.medium"
environment   = "test"
tags = {
  Environment = "test"
  ManagedBy   = "Terraform"
}
```

Thực hiện các bước:

1. Chạy `terraform fmt -check` để kiểm tra định dạng.
2. Chạy `terraform init` để khởi tạo thư mục và tải provider/module.
3. Chạy `terraform validate` để kiểm tra cú pháp và cấu trúc cấu hình.
4. Chạy `terraform plan -var-file="environments/test.tfvars"` và kiểm tra các giá trị được sử dụng.
5. Đặt `TF_VAR_environment="dev"`, chạy plan với cùng tệp biến, rồi quan sát giá trị nào được chọn theo thứ tự ưu tiên.
6. Thêm `-var='environment="prod"'` vào lệnh plan và quan sát rằng giá trị trên dòng lệnh ghi đè nguồn có độ ưu tiên thấp hơn.
7. Xóa biến môi trường tạm và bỏ tùy chọn `-var`, chạy lại plan để xác nhận kết quả trở về theo tệp biến.

Ví dụ này chỉ cần lập kế hoạch; không cần apply tài nguyên thật để quan sát cách Terraform nhận giá trị đầu vào. Nếu mở rộng thành thực hành triển khai, hãy kiểm tra chi phí và quyền truy cập trước khi apply.

## 12. Kết luận

`-var`, `-var-file` và biến môi trường `TF_VAR_` là ba cách phổ biến để truyền input variable cho Terraform. `-var` phù hợp với giá trị đơn lẻ hoặc ghi đè nhanh; `-var-file` phù hợp với bộ cấu hình có thể lưu và review theo môi trường; `TF_VAR_` thuận tiện cho script và CI/CD khi giá trị đến từ môi trường chạy hoặc secret manager.

Hiểu đúng thứ tự ưu tiên giúp xác định giá trị thực sự được sử dụng, còn việc dùng cùng bộ biến cho plan và apply giúp triển khai đúng kế hoạch đã được xem xét. Khi kết hợp với type constraint, validation và bảo vệ state, quy trình truyền biến trở nên rõ ràng, có thể lặp lại và an toàn hơn.
