# Sử dụng toán tử số học, so sánh, logic và biểu thức điều kiện

**Chương: Biểu thức và hàm**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Biểu thức là phần giúp cấu hình phản ánh quy tắc của hệ thống: tính số lượng tài nguyên, so sánh môi trường, bật hoặc tắt một thành phần và chọn giá trị theo điều kiện. Dùng biểu thức đúng kiểu và dễ đọc giúp plan có thể dự đoán, giảm lỗi khi thay đổi đầu vào và hỗ trợ triển khai hạ tầng có kiểm soát.

Bài học này tập trung vào bốn nhóm cú pháp: toán tử số học, toán tử so sánh, toán tử logic và biểu thức điều kiện. Các ví dụ sử dụng HCL trong tệp cấu hình Terraform và minh họa cách kết hợp biểu thức với input variable, locals, resource và validation.

## 1. Biểu thức trong Terraform là gì?

Biểu thức là một phần cấu hình được Terraform đánh giá để tạo ra một giá trị. Giá trị đó có thể là số, chuỗi, boolean, danh sách, map, object hoặc giá trị chưa xác định tại thời điểm plan.

Ví dụ:

~~~hcl
variable "environment" {
  type    = string
  default = "staging"
}

locals {
  instance_count = 2 + 1
  is_production  = var.environment == "prod"
  instance_type  = var.environment == "prod" ? "t3.large" : "t3.small"
}
~~~

Trong ví dụ trên:

- Biểu thức số học tính ra số lượng instance.
- Biểu thức so sánh trả về giá trị boolean.
- Biểu thức điều kiện chọn một trong hai loại instance dựa trên môi trường.

Terraform đánh giá biểu thức trong ngữ cảnh của cấu hình. Một biểu thức có thể tham chiếu biến đầu vào bằng **var.region**, giá trị cục bộ bằng **local.resource_name**, thuộc tính resource bằng **aws_instance.web.id**, hoặc kết quả từ data source và module. Các tham chiếu này cũng tạo ra quan hệ phụ thuộc để Terraform xây dựng đồ thị thực thi.

Kiểu dữ liệu là yếu tố quan trọng. Toán tử số học cần giá trị số; toán tử logic cần giá trị boolean; điều kiện của biểu thức điều kiện phải là boolean. Terraform có thể thực hiện một số chuyển đổi kiểu tự động khi các kiểu tương thích, nhưng nên khai báo kiểu biến rõ ràng và giữ các nhánh biểu thức cùng kiểu để cấu hình dễ hiểu.

## 2. Toán tử số học

Toán tử số học thực hiện phép tính trên các giá trị số. Chúng thường được dùng để tính dung lượng, số lượng máy, kích thước volume, số bản sao hoặc ngưỡng tài nguyên.

| Toán tử | Ý nghĩa | Ví dụ | Kết quả |
|---|---|---|---|
| **+** | Cộng | 2 + 3 | 5 |
| **-** | Trừ | 8 - 3 | 5 |
| **\*** | Nhân | 4 * 3 | 12 |
| **/** | Chia | 10 / 2 | 5 |
| **%** | Chia lấy phần dư | 10 % 3 | 1 |
| **-** một ngôi | Đổi dấu số | -5 | -5 |

### 2.1. Tính toán trong locals

Giả sử một môi trường có số instance cơ sở và số instance bổ sung cho tác vụ nền. Có thể tính tổng bằng biểu thức:

~~~hcl
variable "web_instance_count" {
  type    = number
  default = 2
}

variable "worker_instance_count" {
  type    = number
  default = 1
}

locals {
  total_instance_count = var.web_instance_count + var.worker_instance_count
  estimated_monthly_hours = 24 * 30
}
~~~

**local.total_instance_count** có thể được tái sử dụng trong nhiều resource hoặc output của cùng module. Việc đặt biểu thức dùng chung trong locals giúp tránh lặp lại công thức và giúp người đọc hiểu ý nghĩa của con số.

### 2.2. Chia lấy phần dư và điều kiện phân nhóm

Toán tử **%** trả về phần dư của phép chia. Ví dụ, nó có thể dùng để kiểm tra một số có chia hết cho 2 hay không:

~~~hcl
locals {
  is_even_worker_count = var.worker_instance_count % 2 == 0
}
~~~

Nếu số worker là 4, biểu thức trả về **true**; nếu số worker là 3, biểu thức trả về **false**. Đây chỉ là ví dụ minh họa phép tính; việc phân bổ worker thực tế còn phụ thuộc kiến trúc và khả năng của dịch vụ.

Phép chia cho 0 không hợp lệ và sẽ gây lỗi khi Terraform đánh giá biểu thức. Nếu mẫu số đến từ input variable, cần kiểm tra miền giá trị của biến bằng validation hoặc thiết kế biểu thức để không thực hiện phép chia khi mẫu số không hợp lệ.

### 2.3. Không dùng dấu cộng để nối chuỗi

Trong Terraform, toán tử **+** dành cho phép cộng số học, không phải toán tử nối chuỗi. Để ghép chuỗi, có thể dùng hàm **format**, template expression hoặc các hàm chuỗi phù hợp.

Ví dụ:

~~~hcl
variable "project" {
  type    = string
  default = "payments"
}

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  resource_prefix = format("%s-%s", var.project, var.environment)
}
~~~

**local.resource_prefix** có giá trị **payments-staging**. Cách dùng format thể hiện rõ mục đích tạo chuỗi và tránh nhầm lẫn với phép cộng số học.

## 3. Toán tử so sánh

Toán tử so sánh đánh giá quan hệ giữa hai giá trị và trả về boolean (true hoặc false). Kết quả thường được dùng trong toán tử logic, biểu thức điều kiện, validation hoặc thuộc tính count và for_each.

| Toán tử | Ý nghĩa | Ví dụ | Kết quả |
|---|---|---|---|
| **==** | Bằng nhau | var.environment == "prod" | true nếu môi trường là prod |
| **!=** | Khác nhau | var.environment != "dev" | true nếu không phải dev |
| **>** | Lớn hơn | var.instance_count > 1 | true nếu số lượng lớn hơn 1 |
| **>=** | Lớn hơn hoặc bằng | var.volume_size >= 100 | true nếu dung lượng ít nhất 100 |
| **<** | Nhỏ hơn | var.instance_count < 5 | true nếu số lượng nhỏ hơn 5 |
| **<=** | Nhỏ hơn hoặc bằng | var.max_connections <= 500 | true nếu giới hạn không vượt 500 |

### 3.1. So sánh số

Có thể dùng phép so sánh để kiểm tra giới hạn tài nguyên:

~~~hcl
variable "volume_size_gb" {
  description = "Requested data volume size in GiB"
  type        = number
  default     = 80
}

locals {
  needs_large_volume = var.volume_size_gb > 100
  is_supported_size  = var.volume_size_gb >= 20 && var.volume_size_gb <= 500
}
~~~

**needs_large_volume** xác định volume có vượt ngưỡng 100 GiB hay không. **is_supported_size** kiểm tra giá trị nằm trong khoảng từ 20 đến 500. Các ngưỡng trong ví dụ là quy tắc minh họa; giới hạn thực tế phải dựa trên loại dịch vụ và yêu cầu của hệ thống.

### 3.2. So sánh chuỗi và boolean

So sánh chuỗi thường dùng để kiểm tra môi trường, vùng hoặc tên tier:

~~~hcl
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

locals {
  is_production = var.environment == "prod"
  is_primary_region = var.aws_region == "ap-southeast-1"
}
~~~

Với boolean, có thể so sánh trực tiếp hoặc dùng chính biến boolean trong điều kiện. Ví dụ **var.enable_backup == true** tương đương với việc dùng **var.enable_backup** trong ngữ cảnh cần boolean. Dùng trực tiếp thường ngắn gọn hơn.

Nên so sánh các giá trị có kiểu rõ ràng và cùng ý nghĩa. Không nên dựa vào chuyển đổi kiểu ngầm giữa chuỗi và số để quyết định cấu hình quan trọng. Nếu dữ liệu đầu vào đến từ một chuỗi cần được diễn giải thành số, hãy chuyển đổi có chủ đích bằng hàm như **tonumber** và kiểm tra giá trị trước khi dùng.

## 4. Toán tử logic

Toán tử logic kết hợp hoặc phủ định các điều kiện boolean. Chúng hữu ích khi một cấu hình phụ thuộc đồng thời vào nhiều tiêu chí, ví dụ môi trường, tính năng được bật và giới hạn tài nguyên.

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| **&&** | AND: đúng khi cả hai vế đều đúng | var.enable_backup && var.environment == "prod" |
| **\|\|** | OR: đúng khi ít nhất một vế đúng | var.environment == "dev" \|\| var.environment == "test" |
| **!** | NOT: đảo giá trị boolean | !var.enable_public_access |

### 4.1. Kết hợp nhiều điều kiện

Giả sử chỉ bật backup nâng cao khi môi trường là production và tính năng backup đã được cho phép:

~~~hcl
variable "environment" {
  type    = string
  default = "prod"
}

variable "enable_backup" {
  type    = bool
  default = true
}

variable "enable_public_access" {
  type    = bool
  default = false
}

locals {
  enable_advanced_backup = var.environment == "prod" && var.enable_backup
  allow_test_endpoint    = var.environment == "dev" || var.environment == "test"
  disable_public_access  = !var.enable_public_access
}
~~~

Biểu thức đầu tiên chỉ đúng khi cả hai điều kiện cùng đúng. Biểu thức thứ hai đúng khi môi trường là dev hoặc test. Biểu thức thứ ba đảo giá trị của biến **enable_public_access**.

### 4.2. Bảng chân trị cơ bản

| A | B | A && B | A \|\| B | ! A |
|---|---|---|---|---|
| true | true | true | true | false |
| true | false | false | true | false |
| false | true | false | true | true |
| false | false | false | false | true |

Bảng chân trị giúp kiểm tra một điều kiện phức hợp có đúng với tất cả trường hợp dự kiến hay không. Khi có nhiều vế, nên tách các điều kiện có ý nghĩa thành locals để biểu thức chính dễ đọc.

### 4.3. Không dùng && hoặc || như cơ chế kiểm tra null

Không nên giả định **&&** và **||** sẽ bỏ qua việc đánh giá vế còn lại khi kết quả đã có thể xác định. Terraform đánh giá các toán hạng logic, vì vậy một biểu thức kiểu sau có thể gây lỗi khi **var.network** là null:

~~~hcl
variable "network" {
  type = object({
    subnet_id = string
  })
  default = null
}

locals {
  network_has_subnet = var.network != null && var.network.subnet_id != ""
}
~~~

Vế phải vẫn có thể truy cập thuộc tính của giá trị null. Hãy dùng biểu thức điều kiện để chọn nhánh phù hợp hoặc dùng hàm **try** để xử lý lỗi truy cập động:

~~~hcl
locals {
  subnet_id  = var.network == null ? null : var.network.subnet_id
  has_subnet = local.subnet_id != null && local.subnet_id != ""
}
~~~

Ở đây, biểu thức điều kiện chọn null khi không có network; chỉ nhánh còn lại mới truy cập subnet_id. Sau đó, has_subnet kết hợp hai phép so sánh trên các giá trị đã được chuẩn hóa. Với cấu trúc dữ liệu không chắc chắn, có thể dùng **try(var.network.subnet_id, null)** để cung cấp giá trị dự phòng khi truy cập thuộc tính phát sinh lỗi động.

## 5. Biểu thức điều kiện

Biểu thức điều kiện (conditional expression) chọn một trong hai giá trị dựa trên kết quả của một điều kiện boolean. Cú pháp tổng quát:

~~~hcl
condition ? true_value : false_value
~~~

Nếu condition là true, Terraform dùng true_value; nếu là false, Terraform dùng false_value. Điều kiện phải là boolean. Hai nhánh kết quả phải có cùng kiểu hoặc có thể chuyển đổi về một kiểu chung.

### 5.1. Chọn giá trị theo môi trường

Một ví dụ phổ biến là dùng loại máy nhỏ cho môi trường phát triển và loại máy lớn hơn cho production:

~~~hcl
variable "environment" {
  type    = string
  default = "dev"
}

locals {
  application_instance_type  = var.environment == "prod" ? "t3.large" : "t3.small"
  application_instance_count = var.environment == "prod" ? 3 : 1
}
~~~

Khi environment là prod, Terraform chọn t3.large và 3 instance. Với môi trường khác, Terraform chọn t3.small và 1 instance. Quy tắc này có thể được tập trung trong locals để nhiều resource dùng chung.

### 5.2. Bật hoặc tắt tài nguyên bằng count

Một biểu thức điều kiện thường được dùng để bật hoặc tắt một resource có số lượng:

~~~hcl
variable "enable_monitoring" {
  description = "Whether to create the monitoring integration"
  type        = bool
  default     = true
}

resource "aws_cloudwatch_log_group" "application" {
  count = var.enable_monitoring ? 1 : 0

  name              = "/application/service"
  retention_in_days = 30
}
~~~

Khi enable_monitoring là true, resource có một instance; khi là false, count bằng 0 và resource không còn instance trong trạng thái mong muốn. Nếu instance đã tồn tại từ lần apply trước, plan sẽ đề xuất xóa nó. Vì count tạo ra danh sách instance, khi tham chiếu resource có count, cần dùng chỉ số như **aws_cloudwatch_log_group.application[0]** và chỉ truy cập phần tử đó khi chắc chắn resource tồn tại.

Với nhiều tài nguyên được bật/tắt cùng nhau, có thể cân nhắc gom chúng vào một module và điều khiển module bằng count hoặc for_each. Cách này giúp giữ các thành phần phụ thuộc trong cùng một đơn vị cấu hình.

### 5.3. Trả về null để bỏ qua một thuộc tính tùy chọn

Một số thuộc tính resource có thể nhận null để biểu thị rằng cấu hình không cung cấp giá trị và Terraform sẽ xử lý theo mặc định hoặc bỏ qua thuộc tính đó theo schema của provider.

~~~hcl
variable "custom_kms_key_arn" {
  description = "Optional KMS key ARN"
  type        = string
  default     = null
}

variable "enable_custom_encryption" {
  type    = bool
  default = false
}

locals {
  selected_kms_key = var.enable_custom_encryption ? var.custom_kms_key_arn : null
}
~~~

Trong ví dụ này, locals chỉ minh họa cách truyền tiếp một giá trị tùy chọn. Nếu bật mã hóa tùy chỉnh, quy trình đầu vào cần bảo đảm ARN của khóa đã được cung cấp. Với resource thực tế, hãy kiểm tra tài liệu provider để biết thuộc tính có chấp nhận null, có giá trị mặc định hay có yêu cầu thay thế tài nguyên hay không. null không có nghĩa là chuỗi rỗng, số 0 hoặc boolean false; đó là biểu diễn của sự vắng mặt giá trị.

### 5.4. Kiểu dữ liệu của hai nhánh

Terraform cần xác định một kiểu kết quả cho biểu thức điều kiện. Ví dụ, hai nhánh cùng là chuỗi hoặc cùng là số sẽ dễ dự đoán:

~~~hcl
locals {
  replica_count = var.environment == "prod" ? 3 : 1
  instance_type = var.environment == "prod" ? "t3.large" : "t3.small"
}
~~~

Nếu hai nhánh có kiểu khác nhau, Terraform có thể chuyển đổi một nhánh sang kiểu chung nếu có thể. Tuy nhiên, không nên dựa vào hành vi chuyển đổi khó nhận ra, vì nó có thể khiến giá trị kết quả khác với điều người viết dự kiến. Hãy làm cho hai nhánh cùng kiểu và khai báo kiểu biến rõ ràng.

## 6. Độ ưu tiên toán tử và dấu ngoặc

Khi một biểu thức có nhiều toán tử, Terraform áp dụng quy tắc độ ưu tiên. Toán tử có độ ưu tiên cao hơn được xử lý trước. Bảng dưới đây liệt kê theo thứ tự từ cao xuống thấp:

| Thứ tự | Toán tử | Nhóm |
|---:|---|---|
| 1 | **!**, **-** một ngôi | Phủ định logic, đổi dấu số |
| 2 | **\***, **/**, **%** | Nhân, chia, chia lấy dư |
| 3 | **+**, **-** | Cộng, trừ |
| 4 | **>**, **>=**, **<**, **<=** | So sánh thứ tự |
| 5 | **==**, **!=** | So sánh bằng và khác |
| 6 | **&&** | Logic AND |
| 7 | **\|\|** | Logic OR |
| 8 | **? :** | Biểu thức điều kiện |

Ví dụ:

~~~hcl
variable "instance_count" {
  type    = number
  default = 2
}

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  result_a = 2 + 3 * 4
  result_b = (2 + 3) * 4
  is_valid = var.instance_count >= 1 && var.instance_count <= 10
  use_large = var.environment == "prod" || var.environment == "staging"
}
~~~

result_a bằng 14 vì phép nhân được thực hiện trước phép cộng. result_b bằng 20 vì dấu ngoặc buộc phép cộng được thực hiện trước. Dấu ngoặc cũng hữu ích khi kết hợp điều kiện phức tạp:

~~~hcl
variable "environment" {
  type    = string
  default = "staging"
}

variable "backup_supported" {
  type    = bool
  default = true
}

locals {
  should_enable_backup = (var.environment == "prod" || var.environment == "staging") && var.backup_supported
}
~~~

Ở đây, backup chỉ được bật nếu môi trường là production hoặc staging, đồng thời dịch vụ hỗ trợ backup. Dấu ngoặc giúp thể hiện rõ nhóm điều kiện và giảm nguy cơ hiểu nhầm.

## 7. Kết hợp toán tử, conditional và hàm Terraform

Các toán tử có thể kết hợp với hàm Terraform để tạo biểu thức ngắn gọn. Hàm thực hiện một phép biến đổi hoặc truy vấn giá trị; toán tử và conditional quyết định cách dùng kết quả đó.

Ví dụ:

~~~hcl
variable "subnet_cidrs" {
  type    = list(string)
  default = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "environment" {
  type    = string
  default = "dev"
}

locals {
  subnet_count = length(var.subnet_cidrs)
  has_subnets  = length(var.subnet_cidrs) > 0
  selected_subnet_cidr = local.has_subnets ? var.subnet_cidrs[0] : null
  is_production = contains(["prod", "production"], lower(var.environment))
}
~~~

Trong ví dụ, **length** trả về số phần tử của danh sách; phép so sánh kiểm tra danh sách có phần tử hay không; conditional chỉ truy cập phần tử đầu tiên khi danh sách không rỗng; **contains** kiểm tra môi trường có thuộc tập giá trị được hỗ trợ hay không; **lower** chuẩn hóa chuỗi trước khi so sánh.

Hai hàm **try** và **can** đặc biệt hữu ích khi xử lý dữ liệu có thể thiếu hoặc không đúng định dạng:

- **try(expr1, expr2, ...)** trả về kết quả của biểu thức đầu tiên không phát sinh lỗi động.
- **can(expr)** trả về true nếu biểu thức có thể được đánh giá mà không phát sinh lỗi; thường hữu ích trong validation.

Ví dụ kiểm tra CIDR:

~~~hcl
variable "network_cidr" {
  description = "Network range in CIDR notation"
  type        = string

  validation {
    condition     = can(cidrhost(var.network_cidr, 0))
    error_message = "network_cidr must be a valid CIDR range."
  }
}
~~~

can không thay thế việc kiểm tra ý nghĩa nghiệp vụ của CIDR; nó chỉ xác định biểu thức gọi hàm có đánh giá được hay không. Sau khi cú pháp hợp lệ, hệ thống vẫn cần kiểm tra phạm vi mạng có phù hợp với kiến trúc và không xung đột với các mạng khác.

## 8. Giá trị chưa xác định trong plan

Không phải biểu thức nào cũng có thể tính ra giá trị cuối cùng ngay khi chạy terraform plan. Một thuộc tính chỉ có sau khi provider tạo resource có thể được biểu diễn là unknown, thường hiển thị dưới dạng **(known after apply)**.

Ví dụ, ARN của một resource mới tạo chưa tồn tại trước apply. Nếu một biểu thức khác phụ thuộc ARN đó, Terraform có thể giữ kết quả ở trạng thái chưa xác định trong plan và tính toán khi có kết quả từ provider.

Điều này không nhất thiết là lỗi. Nó phản ánh thứ tự phụ thuộc của tài nguyên. Tuy nhiên, nếu giá trị unknown được dùng ở nơi cần biết trước số lượng instance hoặc khóa for_each, Terraform có thể không lập được kế hoạch vì không thể xác định cấu trúc tài nguyên cần tạo. Khi đó, cần thiết kế đầu vào ổn định và tách các giai đoạn triển khai nếu thực sự cần.

Với conditional expression, nếu điều kiện chưa xác định tại thời điểm plan, Terraform có thể chưa biết nhánh nào được chọn và kết quả cũng có thể chưa xác định. Vì vậy, các điều kiện quyết định số lượng hoặc danh tính resource nên dựa trên input variable hoặc dữ liệu có sẵn trước khi apply, khi có thể.

## 9. Ví dụ tổng hợp: cấu hình một môi trường ứng dụng

Ví dụ sau kết hợp toán tử số học, so sánh, logic và biểu thức điều kiện để chọn cấu hình theo môi trường:

~~~hcl
variable "environment" {
  type = string
}

variable "base_instance_count" {
  type    = number
  default = 1

  validation {
    condition     = var.base_instance_count >= 1 && var.base_instance_count <= 10
    error_message = "base_instance_count must be between 1 and 10."
  }
}

variable "enable_backup" {
  type    = bool
  default = true
}

locals {
  is_production    = var.environment == "prod"
  is_preproduction = var.environment == "staging"

  instance_count = var.base_instance_count + (local.is_production ? 2 : 0)
  instance_type  = local.is_production ? "t3.large" : "t3.small"

  backup_enabled     = (local.is_production || local.is_preproduction) && var.enable_backup
  monitoring_enabled = local.is_production || local.is_preproduction
}
~~~

Giả sử input là environment = prod và base_instance_count = 2, Terraform tính:

| Biểu thức | Kết quả | Giải thích |
|---|---:|---|
| local.is_production | true | Môi trường bằng prod |
| local.instance_count | 4 | 2 instance cơ sở cộng 2 instance bổ sung |
| local.instance_type | t3.large | Nhánh production được chọn |
| local.backup_enabled | true nếu enable_backup là true | Production cho phép backup và input đã bật |
| local.monitoring_enabled | true | Production thuộc nhóm cần monitoring |

Nếu môi trường là dev, số instance bổ sung bằng 0, loại máy là t3.small, còn backup và monitoring theo logic ví dụ sẽ tắt. Trong hệ thống thực tế, các chính sách này cần được thiết kế dựa trên yêu cầu vận hành, chi phí và độ sẵn sàng.

## 10. Kiểm tra và gỡ lỗi biểu thức

Khi biểu thức trả về kết quả ngoài dự kiến, có thể kiểm tra theo trình tự:

1. Xác nhận kiểu của từng biến và giá trị thực tế mà pipeline truyền vào.
2. Tách biểu thức phức tạp thành nhiều locals có tên mô tả.
3. Thêm dấu ngoặc để làm rõ thứ tự đánh giá.
4. Kiểm tra toán hạng null, giá trị unknown và các phép chia có mẫu số bằng 0.
5. Kiểm tra điều kiện logic có đang truy cập thuộc tính có thể vắng mặt hay không.
6. Dùng **terraform console** để thử biểu thức trong ngữ cảnh module.
7. Chạy **terraform validate** và **terraform plan** với đúng bộ biến của môi trường.

Ví dụ có thể mở console trong thư mục root module:

~~~bash
terraform console
~~~

Sau đó nhập các biểu thức đơn giản để xem kết quả:

~~~hcl
2 + 3 * 4
var.environment == "prod"
var.instance_count >= 1 && var.instance_count <= 10
var.environment == "prod" ? 3 : 1
~~~

terraform console giúp thử cách Terraform đánh giá biểu thức, nhưng không thay thế việc review plan. Plan mới cho thấy tác động của biểu thức lên tài nguyên thực tế và những giá trị còn unknown.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dùng **=** thay cho **==** | Nhầm phép gán trong cấu hình với phép so sánh | Dùng **==** trong biểu thức kiểm tra bằng nhau |
| Dùng **+** để nối chuỗi | Hiểu + như toán tử nối chuỗi | Dùng format, template hoặc hàm chuỗi |
| Phép chia gây lỗi | Mẫu số bằng 0 hoặc không phải số | Kiểm tra input bằng validation và bảo đảm mẫu số hợp lệ |
| Biểu thức logic lỗi khi giá trị là null | Dùng && như cơ chế short-circuit để bảo vệ truy cập thuộc tính | Dùng conditional hoặc try để xử lý thuộc tính có thể vắng mặt |
| Conditional báo lỗi kiểu | Hai nhánh kết quả không tương thích | Chuyển hai nhánh về cùng kiểu một cách tường minh |
| Biểu thức quá khó đọc | Kết hợp nhiều phép tính và điều kiện trong một dòng | Chia thành locals có tên rõ ràng và thêm dấu ngoặc |
| count không xác định được trong plan | Giá trị quyết định số lượng chỉ có sau apply | Dùng input ổn định có trước plan hoặc chia quy trình thành các giai đoạn |
| Tham chiếu phần tử resource không tồn tại | Resource dùng count bằng 0 nhưng vẫn truy cập chỉ số 0 | Điều khiển tham chiếu bằng điều kiện và bảo đảm không truy cập instance vắng mặt |

## 12. Kết luận

Toán tử số học giúp tính toán thông số hạ tầng; toán tử so sánh tạo ra các điều kiện; toán tử logic kết hợp điều kiện; biểu thức điều kiện chọn giá trị hoặc bật/tắt thành phần theo trạng thái đầu vào. Khi kết hợp với locals, input variable và hàm Terraform, các biểu thức này giúp cấu hình dùng lại được giữa nhiều môi trường mà vẫn thể hiện rõ quy tắc triển khai.

Hãy chú ý kiểu dữ liệu, độ ưu tiên, giá trị null và unknown, cũng như giới hạn của toán tử logic khi truy cập thuộc tính có thể vắng mặt. Tách biểu thức phức tạp thành các bước dễ đọc, kiểm tra bằng console, validate và plan trước khi apply để giữ quy trình quản lý hạ tầng có thể kiểm soát và dự đoán.
