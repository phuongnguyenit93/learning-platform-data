# Hiểu thứ tự ưu tiên của các nguồn giá trị biến

## 1. Vì sao cần hiểu thứ tự ưu tiên?

Terraform dùng input variable để nhận các giá trị thay đổi theo môi trường hoặc theo lần triển khai, chẳng hạn khu vực đám mây, kích thước máy chủ, CIDR của mạng, tên bucket hoặc số lượng instance. Nhờ biến đầu vào, cùng một cấu hình HCL có thể được dùng cho môi trường phát triển, kiểm thử và production mà không phải sửa trực tiếp từng resource.

Một biến có thể nhận giá trị từ nhiều nơi: giá trị mặc định trong block `variable`, biến môi trường `TF_VAR_`, các tệp `.tfvars` và tham số trên dòng lệnh. Khi cùng một biến được cung cấp ở nhiều nguồn, Terraform cần một quy tắc xác định giá trị nào được sử dụng.

Hiểu thứ tự ưu tiên giúp người vận hành giải thích tại sao một lần `plan` dùng giá trị khác với dự kiến, thiết kế cấu hình môi trường rõ ràng và tránh việc một giá trị production bị ghi đè bởi nguồn cấu hình khác. Đây cũng là kiến thức cần thiết khi tổ chức module, quản lý state và tích hợp Terraform vào CI/CD.

## 2. Khai báo input variable và giá trị mặc định

Input variable được khai báo bằng block `variable`. Ví dụ:

```hcl
variable "region" {
  description = "Khu vực triển khai tài nguyên AWS"
  type        = string
  default     = "ap-southeast-1"
}

variable "instance_type" {
  description = "Loại máy chủ web"
  type        = string
  default     = "t3.micro"
}

variable "replica_count" {
  description = "Số máy chủ cần tạo"
  type        = number
  default     = 1
}
```

Trong ví dụ:

- `region`, `instance_type` và `replica_count` là tên biến.
- `type` khai báo kiểu dữ liệu mong đợi.
- `default` cung cấp giá trị được dùng khi không có nguồn khác gán giá trị cho biến.
- `description` giải thích mục đích của biến cho người dùng module.

Nếu một biến không có `default`, Terraform yêu cầu người vận hành cung cấp giá trị bằng một nguồn đầu vào phù hợp. Với lệnh chạy tương tác, Terraform có thể hỏi giá trị khi chưa được cung cấp. Trong quy trình tự động, nên cấp biến tường minh hoặc dùng `-input=false` để tránh pipeline dừng lại chờ nhập liệu.

Giá trị mặc định là mức ưu tiên thấp nhất. Nó đóng vai trò dự phòng, không phải nguồn có quyền ghi đè các giá trị được truyền từ môi trường, tệp biến hoặc dòng lệnh.

## 3. Thứ tự ưu tiên tổng quát

Với một lần chạy Terraform CLI thông thường, các nguồn giá trị biến được xét theo thứ tự từ thấp đến cao như sau:

1. **Giá trị mặc định** trong block `variable`.
2. **Biến môi trường** có tiền tố `TF_VAR_`.
3. **Tệp `terraform.tfvars`** nếu tồn tại.
4. **Tệp `terraform.tfvars.json`** nếu tồn tại.
5. **Các tệp `*.auto.tfvars` và `*.auto.tfvars.json`**, được xử lý theo thứ tự tên tệp từ điển.
6. **Các tùy chọn `-var` và `-var-file` trên dòng lệnh**, theo đúng thứ tự xuất hiện trong lệnh.

Nguồn xuất hiện sau có quyền ghi đè giá trị của cùng biến từ nguồn trước. Vì vậy, tham số dòng lệnh thường có mức ưu tiên cao nhất trong danh sách trên.

```mermaid
flowchart TD
    A[default trong variable] --> B[Biến môi trường TF_VAR_]
    B --> C[terraform.tfvars]
    C --> D[terraform.tfvars.json]
    D --> E[Các *.auto.tfvars theo thứ tự tên]
    E --> F[-var-file và -var theo thứ tự CLI]
    F --> G[Giá trị cuối cùng của biến]
```

Sơ đồ thể hiện chiều tăng của độ ưu tiên. Nếu một nguồn không gán giá trị cho biến đang xét, Terraform tiếp tục sử dụng giá trị đã nhận từ nguồn trước đó. Nếu không có nguồn nào cung cấp và biến không có `default`, biến là bắt buộc và Terraform cần người dùng cung cấp giá trị.

## 4. Biến môi trường TF_VAR_

Terraform đọc các biến môi trường có tên bắt đầu bằng `TF_VAR_` để gán cho input variable tương ứng. Phần tên sau tiền tố phải khớp với tên biến trong cấu hình.

Với khai báo:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "replica_count" {
  type    = number
  default = 1
}
```

Có thể cung cấp giá trị qua môi trường trước khi chạy Terraform:

```bash
export TF_VAR_instance_type="t3.small"
export TF_VAR_replica_count=2

terraform plan
```

Trong phiên chạy này, nếu không có nguồn ưu tiên cao hơn, Terraform dùng `t3.small` cho `instance_type` và `2` cho `replica_count`.

Biến môi trường thuận tiện khi một hệ thống CI/CD hoặc môi trường thực thi cần truyền giá trị mà không đặt chúng trực tiếp trong lệnh. Tuy nhiên, biến môi trường vẫn là một nguồn cấu hình cần được quản lý cẩn thận: giá trị có thể được kế thừa từ shell, runner hoặc cấu hình máy chạy và khiến kết quả khác giữa các phiên.

Với collection hoặc object, giá trị môi trường cần được biểu diễn theo cú pháp mà Terraform có thể phân tích cho kiểu biến đó. Ví dụ:

```bash
export TF_VAR_allowed_zones='["ap-southeast-1a","ap-southeast-1b"]'
```

```hcl
variable "allowed_zones" {
  type = list(string)
}
```

Không nên cho rằng mọi giá trị môi trường đều là chuỗi thuần có thể gán cho mọi kiểu biến. Terraform kiểm tra và chuyển đổi giá trị theo type constraint; giá trị không tương thích có thể gây lỗi.

## 5. Các tệp biến tự động được nạp

Terraform CLI tự động đọc một số tệp biến trong thư mục làm việc của root module. Hai tệp có tên cố định là:

- `terraform.tfvars`
- `terraform.tfvars.json`

Ngoài ra, Terraform tự động đọc các tệp có phần mở rộng:

- `*.auto.tfvars`
- `*.auto.tfvars.json`

Các tệp này giúp tách giá trị theo môi trường hoặc theo mục đích chạy khỏi cấu hình resource.

### Tệp terraform.tfvars

Đây là tệp HCL thường dùng để cung cấp giá trị cho một lần chạy của dự án:

```hcl
# terraform.tfvars
region        = "ap-southeast-1"
instance_type = "t3.small"
replica_count = 2
```

Nếu tệp tồn tại trong thư mục root module, Terraform tự động nạp nó khi chạy các lệnh phù hợp như `plan` hoặc `apply`.

### Tệp terraform.tfvars.json

Có thể dùng JSON thay cho HCL:

```json
{
  "region": "ap-southeast-1",
  "instance_type": "t3.small",
  "replica_count": 2
}
```

Tệp JSON có tên `terraform.tfvars.json` cũng được tự động nạp. Cần bảo đảm giá trị JSON phù hợp với kiểu biến đã khai báo.

### Các tệp auto.tfvars

Các tệp `*.auto.tfvars` và `*.auto.tfvars.json` được tự động nạp sau hai tệp có tên cố định. Nếu có nhiều tệp, Terraform xử lý chúng theo thứ tự tên tệp từ điển.

Ví dụ:

```text
terraform-project/
├── main.tf
├── variables.tf
├── terraform.tfvars
├── 10-common.auto.tfvars
├── 20-dev.auto.tfvars
└── 30-local.auto.tfvars
```

Nếu cả ba tệp `auto.tfvars` cùng gán một biến, tệp được xử lý sau có thể ghi đè giá trị của tệp trước. Với tên ở trên, `30-local.auto.tfvars` có ưu tiên cao hơn `20-dev.auto.tfvars`, còn `20-dev.auto.tfvars` có ưu tiên cao hơn `10-common.auto.tfvars`.

Nên đặt tên tệp thể hiện vai trò và thứ tự rõ ràng. Không nên phụ thuộc vào cách sắp xếp không được thể hiện trong tên tệp, vì người vận hành cần dự đoán được nguồn nào sẽ thắng khi có giá trị trùng nhau.

## 6. Tham số -var và -var-file trên dòng lệnh

Có thể truyền giá trị trực tiếp bằng tùy chọn `-var`:

```bash
terraform plan -var="region=ap-southeast-1" -var="instance_type=t3.large"
```

Tùy chọn `-var-file` cho phép nạp một tệp biến cụ thể mà không cần đổi tên thành tệp tự động:

```bash
terraform plan -var-file="production.tfvars"
```

Có thể kết hợp nhiều tệp và giá trị trực tiếp:

```bash
terraform plan -var-file="production.tfvars" -var="instance_type=t3.2xlarge"
```

Các tùy chọn `-var` và `-var-file` được xử lý theo thứ tự xuất hiện trong lệnh. Nếu cùng một biến được gán nhiều lần qua các tùy chọn này, giá trị từ lần xuất hiện sau cùng sẽ được dùng. Do đó, trong ví dụ trên, giá trị `instance_type` truyền bằng `-var` ghi đè giá trị cùng tên trong `production.tfvars`.

Điều này có ý nghĩa trong pipeline: một bước dùng tệp biến chung, sau đó truyền một vài giá trị override theo lần triển khai. Cần ghi lại chính xác lệnh và thứ tự các tham số để có thể giải thích hoặc tái tạo kết quả.

### Ví dụ với nhiều nguồn trên cùng một biến

Giả sử cấu hình khai báo:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.micro"
}
```

Các nguồn sau cùng gán `instance_type`:

| Nguồn | Giá trị |
|---|---|
| `default` trong block variable | `t3.micro` |
| `TF_VAR_instance_type` | `t3.small` |
| `terraform.tfvars` | `t3.medium` |
| `20-dev.auto.tfvars` | `t3.large` |
| `-var-file="release.tfvars"` | `t3.xlarge` |
| `-var="instance_type=t3.2xlarge"` | `t3.2xlarge` |

Khi tất cả các nguồn trên cùng được áp dụng trong một lần chạy theo thứ tự ưu tiên tương ứng, giá trị cuối cùng là `t3.2xlarge`. Giá trị này đến từ tùy chọn `-var` ở cuối dòng lệnh.

Bảng giúp xác định nguồn thắng trong trường hợp các nguồn cùng cung cấp một biến. Nếu một nguồn không có biến đó, nó không ghi đè giá trị từ nguồn khác.

## 7. Cách Terraform dùng giá trị cuối cùng

Sau khi nhận giá trị từ các nguồn theo thứ tự ưu tiên, Terraform kiểm tra kiểu dữ liệu và sử dụng giá trị cuối cùng trong expression và resource.

Ví dụ:

```hcl
variable "environment" {
  type    = string
  default = "dev"
}

variable "instance_type_by_environment" {
  type = map(string)

  default = {
    dev  = "t3.micro"
    test = "t3.small"
    prod = "t3.large"
  }
}

locals {
  selected_instance_type = var.instance_type_by_environment[var.environment]
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = local.selected_instance_type

  tags = {
    Environment = var.environment
  }
}
```

Giá trị `environment` có thể đến từ `TF_VAR_environment`, tệp biến hoặc dòng lệnh. Terraform dùng giá trị cuối cùng để tra cứu `instance_type_by_environment`. Nếu `environment` là `prod`, loại máy được chọn là `t3.large`.

Nếu giá trị cuối cùng không có trong map, expression tra cứu sẽ báo lỗi. Vì vậy, kiểm soát nguồn giá trị và xác thực đầu vào là hai việc cần phối hợp.

## 8. Xác thực input variable để kiểm soát giá trị

Thứ tự ưu tiên quyết định **nguồn nào thắng**, nhưng không tự bảo đảm giá trị đó hợp lệ về mặt nghiệp vụ. Có thể dùng `type` và `validation` để ràng buộc đầu vào:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  default     = "dev"

  validation {
    condition      = contains(["dev", "test", "prod"], var.environment)
    error_message  = "environment phải là dev, test hoặc prod."
  }
}

variable "replica_count" {
  description = "Số instance cần triển khai"
  type        = number
  default     = 1

  validation {
    condition      = var.replica_count >= 1 && var.replica_count <= 10
    error_message  = "replica_count phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Nếu một nguồn có ưu tiên cao cung cấp giá trị không thỏa điều kiện, Terraform báo lỗi xác thực. Giá trị ưu tiên cao không có nghĩa là được miễn kiểm tra.

Có thể dùng `nullable = false` khi biến không được phép nhận `null`:

```hcl
variable "region" {
  type        = string
  default     = "ap-southeast-1"
  nullable    = false
}
```

Cần phân biệt biến không được cung cấp với biến được gán `null`. Khi không có nguồn nào gán biến, Terraform có thể dùng default. Nếu một nguồn có ưu tiên cao gán `null`, giá trị đó có thể thay thế giá trị trước; hành vi cuối cùng còn phụ thuộc `nullable` và quy tắc của biến. Vì vậy, `null` không nên được dùng như một cách mơ hồ để “để Terraform tự chọn”.

## 9. Tổ chức nguồn biến theo môi trường

Một dự án có thể dùng chung cấu hình nhưng lưu các giá trị riêng theo môi trường:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── environments/
│   ├── dev.tfvars
│   ├── test.tfvars
│   └── prod.tfvars
└── modules/
    └── application/
```

Các tệp trong thư mục `environments` không tự động được nạp chỉ vì có phần mở rộng `.tfvars`. Người vận hành phải truyền tệp phù hợp bằng `-var-file`:

```bash
terraform plan -var-file="environments/dev.tfvars"
terraform plan -var-file="environments/test.tfvars"
terraform plan -var-file="environments/prod.tfvars"
```

Cách tổ chức này giúp phân biệt giá trị môi trường và làm rõ tệp nào được sử dụng trong từng lần chạy. Với môi trường production, nên yêu cầu pipeline hoặc quy trình vận hành chỉ định tệp biến một cách tường minh.

Có thể dùng tệp tự động `*.auto.tfvars` nếu muốn Terraform tự nạp trong thư mục root module. Tuy nhiên, khi có nhiều tệp tự động, cần kiểm soát tên và thứ tự để tránh một tệp cục bộ vô tình ghi đè giá trị của môi trường khác.

## 10. Lưu ý khi dùng input variables trong CI/CD và module

Trong CI/CD, giá trị biến có thể đến từ biến môi trường của runner, tệp biến được tạo trong pipeline hoặc tham số CLI. Để kết quả có thể tái tạo, nên xác định rõ nguồn dữ liệu cho từng biến và giữ cách truyền nhất quán giữa các bước `plan` và `apply`.

Một số nguyên tắc thực tế:

- Dùng tệp biến riêng cho từng môi trường và truyền bằng `-var-file` rõ ràng.
- Tránh đặt nhiều nguồn cùng gán một biến nếu không có lý do cụ thể.
- Ghi nhận thứ tự tham số `-var` và `-var-file` trong script pipeline.
- Dùng validation để từ chối giá trị ngoài phạm vi cho phép.
- Không commit mật khẩu, token hoặc khóa truy cập vào tệp biến thông thường trong Git.
- Dùng cơ chế quản lý secret của CI/CD hoặc nền tảng thực thi khi cần truyền thông tin nhạy cảm.
- Không dựa vào biến môi trường còn sót lại từ phiên shell trước.

Thuộc tính `sensitive = true` của input variable giúp Terraform che giá trị trong một số đầu ra hiển thị, nhưng không phải cơ chế mã hóa hay kho lưu trữ secret. Giá trị nhạy cảm vẫn có thể được lưu trong state hoặc xuất hiện ở nơi khác tùy cách sử dụng. Cần bảo vệ backend, quyền truy cập state và log của pipeline.

Trong module con, input variable nhận giá trị từ khối `module` của module gọi. Các nguồn `TF_VAR_`, tệp biến và tham số CLI chủ yếu cung cấp giá trị cho root module của lần chạy; module gọi truyền giá trị phù hợp xuống module con qua arguments trong block `module`.

Ví dụ:

```hcl
module "application" {
  source = "./modules/application"

  environment   = var.environment
  instance_type = var.instance_type
}
```

Root module quyết định giá trị của `var.environment` và `var.instance_type` theo các nguồn đầu vào. Child module nhận hai giá trị đó qua input variables mà nó khai báo.

## 11. Cách kiểm tra giá trị đang được sử dụng

Khi kết quả không như mong đợi, hãy kiểm tra theo thứ tự:

1. Xác định tên biến và `default` trong block `variable`.
2. Kiểm tra môi trường chạy có đặt `TF_VAR_<tên biến>` hay không.
3. Xác định các tệp `terraform.tfvars`, `terraform.tfvars.json` và `*.auto.tfvars*` trong thư mục root module.
4. Kiểm tra các tùy chọn `-var` và `-var-file` được truyền trong lệnh.
5. So sánh thứ tự các nguồn và xác định lần gán cuối cùng.
6. Kiểm tra type constraint và validation để biết giá trị có hợp lệ không.

Có thể xem các giá trị đã được Terraform đánh giá trong biểu thức hoặc output phù hợp. Ví dụ, trong môi trường phát triển, có thể khai báo output phục vụ kiểm tra:

```hcl
output "selected_environment" {
  value = var.environment
}
```

Không nên công bố biến chứa secret chỉ để debug. Với giá trị nhạy cảm, cần chọn cách kiểm tra không làm lộ dữ liệu vào log hoặc lịch sử pipeline.

`terraform console` có thể giúp kiểm tra expression dựa trên cấu hình và state hiện có, nhưng không phải công cụ liệt kê toàn bộ nguồn đã gán một biến. Để tìm nguồn thắng, cần kiểm tra môi trường, các tệp biến và dòng lệnh thực tế của lần chạy.

## 12. Những hiểu lầm thường gặp

- **“Giá trị default luôn thắng vì nằm trong mã nguồn.”** Không đúng. Default chỉ được dùng khi không có nguồn khác cung cấp giá trị cho biến.
- **“Tệp `.tfvars` nào trong dự án cũng tự động được nạp.”** Không đúng. Terraform tự nạp các tệp có tên cố định và các tệp có hậu tố `.auto.tfvars` hoặc `.auto.tfvars.json` trong thư mục làm việc; tệp khác cần truyền bằng `-var-file`.
- **“Tên tệp auto.tfvars không ảnh hưởng thứ tự.”** Không đúng. Nhiều tệp auto được xử lý theo thứ tự tên tệp từ điển, nên tệp sau có thể ghi đè tệp trước.
- **“`TF_VAR_` luôn có ưu tiên cao hơn tệp biến.”** Không đúng. Tệp biến tự động được nạp sau biến môi trường và có thể ghi đè chúng.
- **“`-var` và `-var-file` có thể đặt ở bất kỳ vị trí nào mà kết quả không đổi.”** Không đúng khi cùng một biến xuất hiện nhiều lần. Các tùy chọn này được xử lý theo thứ tự xuất hiện.
- **“Đặt `sensitive = true` là đã bảo vệ secret hoàn toàn.”** Không đúng. Cần bảo vệ state, quyền truy cập và log; thuộc tính này chủ yếu kiểm soát cách hiển thị giá trị.

## 13. Ghi nhớ

Terraform nhận input variable từ nhiều nguồn. Default là mức ưu tiên thấp nhất; tiếp theo là biến môi trường `TF_VAR_`; các tệp `terraform.tfvars`, `terraform.tfvars.json` và nhóm `*.auto.tfvars*` được nạp theo thứ tự quy định; cuối cùng là các tùy chọn `-var` và `-var-file` trên dòng lệnh theo thứ tự xuất hiện.

Khi một biến được gán nhiều lần, nguồn có mức ưu tiên cao hơn sẽ quyết định giá trị cuối cùng. Người vận hành cần kiểm tra toàn bộ nguồn đầu vào, thứ tự tệp và tham số CLI để giải thích kết quả của `plan`. Kết hợp quy tắc ưu tiên với type constraint, validation, quản lý secret và quy trình CI/CD rõ ràng giúp cấu hình Terraform nhất quán giữa các môi trường.
