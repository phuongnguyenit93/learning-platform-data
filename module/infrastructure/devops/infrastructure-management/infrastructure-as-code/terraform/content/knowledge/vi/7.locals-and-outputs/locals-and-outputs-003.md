# Tổng hợp quy tắc đặt tên, nhãn và cấu hình dùng chung bằng locals

Trong một module Terraform, nhiều resource thường cần dùng chung các giá trị như tiền tố tên, môi trường triển khai, nhãn quản lý, cấu hình mặc định và thuộc tính được tính từ input variable. Nếu lặp lại cùng một biểu thức ở nhiều nơi, cấu hình dễ mất nhất quán khi thay đổi. `locals` giúp đặt tên cho các biểu thức đó một lần rồi tham chiếu lại trong toàn module.

Với module Terraform quản lý hạ tầng từ provider và resource đến module, state và quy trình `plan/apply`, cách tổ chức locals tốt giúp người đọc hiểu quy tắc đặt tên, biết nhãn nào được áp dụng cho tài nguyên và nhận ra cấu hình dùng chung giữa các thành phần. Local value là một phần của cấu hình HCL, không phải tài nguyên độc lập trên nền tảng.

## 1. Local value là gì?

`locals` là block dùng để khai báo một hoặc nhiều local value. Mỗi local value gắn một tên với một biểu thức Terraform. Sau khi khai báo, có thể tham chiếu giá trị đó bằng namespace `local` (số ít), theo dạng `local.ten_local`.

Ví dụ:

```hcl
variable "project_name" {
  description = "Tên dự án"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

locals {
  normalized_project = lower(trimspace(var.project_name))
  name_prefix        = "${local.normalized_project}-${var.environment}"
  service_name       = "${local.name_prefix}-api"
}
```

Trong ví dụ, `normalized_project` bỏ khoảng trắng ở hai đầu và chuyển tên dự án thành chữ thường. `name_prefix` kết hợp tên dự án với môi trường; `service_name` dùng tiền tố đó để tạo tên dịch vụ. Các giá trị được tính từ input variable và local khác.

Một số điểm cần nhớ:

- Block khai báo có tên `locals` (số nhiều), nhưng khi tham chiếu dùng `local` (số ít).
- Một module có thể có nhiều block `locals`; các local trong cùng module dùng chung namespace.
- Tên local phải duy nhất trong module, kể cả khi được khai báo ở các block `locals` khác nhau.
- Local value có thể tham chiếu input variable, data source, resource attribute, output của module con và local value khác.
- Local value chỉ là biểu thức có tên trong cấu hình; nó không tạo resource hay có ID riêng trên nền tảng cloud.

## 2. Phân biệt locals với variables và outputs

Ba cơ chế này có vai trò khác nhau trong thiết kế module:

| Thành phần | Vai trò | Cách sử dụng |
| --- | --- | --- |
| `variable` | Nhận đầu vào để tùy chỉnh module | Người gọi module hoặc người vận hành root module cung cấp |
| `locals` | Tính toán, chuẩn hóa và tái sử dụng giá trị bên trong module | Các biểu thức trong cùng module tham chiếu |
| `output` | Công bố kết quả hoặc thông tin cần thiết ra ngoài module | Người gọi module hoặc quy trình triển khai đọc |

Input variable là giao diện đầu vào. Local value là cách module tổ chức logic nội bộ. Output là giao diện đầu ra:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  service_name = "${lower(trimspace(var.project_name))}-${var.environment}-api"
}

output "service_name" {
  description = "Tên dịch vụ đã chuẩn hóa"
  value       = local.service_name
}
```

Người gọi module không thể ghi đè `local.service_name` như cách truyền giá trị cho input variable. Nếu cần cho phép tùy chỉnh, hãy tạo variable phù hợp rồi để local tính giá trị dẫn xuất. Nếu muốn module khác dùng kết quả, hãy công bố output và truyền output đó qua module call.

## 3. Đặt tên local value rõ ràng và nhất quán

Tên local nên mô tả ý nghĩa của giá trị, không chỉ mô tả phép tính. Các tên như `name_prefix`, `common_tags`, `bucket_name` hoặc `service_config` giúp người đọc hiểu giá trị được dùng để làm gì.

Một số quy ước thực tế:

- Dùng `snake_case` cho tên local, nhất quán với cách đặt tên biến và resource trong Terraform.
- Đặt tên theo vai trò hoặc nội dung, ví dụ `normalized_project_name`, `required_tags`, `application_settings`.
- Tránh tên quá chung như `value`, `data`, `temp` nếu không thể hiện được ý nghĩa.
- Không dùng cùng một tên cho hai local khác nhau trong cùng module.
- Nhóm các local có liên quan trong một hoặc vài block `locals` có cấu trúc dễ đọc.

| Tên local | Ý nghĩa |
| --- | --- |
| `normalized_project_name` | Tên dự án sau chuẩn hóa |
| `name_prefix` | Tiền tố dùng chung cho tên tài nguyên |
| `required_tags` | Các tag bắt buộc do module quản lý |
| `common_tags` | Bộ tag áp dụng cho nhiều resource |
| `application_config` | Cấu hình dùng chung của ứng dụng |
| `private_subnet_ids` | Danh sách ID subnet riêng được tổng hợp |

Không cần đặt tên local giống hệt tên resource hoặc variable. Local nên thể hiện rõ rằng đó là giá trị dẫn xuất hoặc giá trị dùng chung.

## 4. Chuẩn hóa quy tắc đặt tên tài nguyên

Tên tài nguyên thường được tạo từ các thành phần như dự án, môi trường, vai trò và vùng triển khai. Đưa quy tắc đó vào một local giúp các resource dùng cùng một quy ước.

Ví dụ:

```hcl
variable "project_name" {
  description = "Tên ngắn của dự án"
  type        = string
}

variable "environment" {
  description = "Môi trường dev, staging hoặc prod"
  type        = string
}

locals {
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix  = format("%s-%s", local.project_slug, lower(var.environment))

  api_name    = "${local.name_prefix}-api"
  worker_name = "${local.name_prefix}-worker"
  queue_name  = "${local.name_prefix}-queue"
}
```

Với `project_name = "Payments Core"` và `environment = "Dev"`, các local tạo ra tiền tố `payments-core-dev`, sau đó tạo các tên `payments-core-dev-api`, `payments-core-dev-worker` và `payments-core-dev-queue`.

`lower`, `trimspace`, `replace` và `format` là các hàm chuỗi có thể kết hợp để thể hiện quy tắc đặt tên. Tuy nhiên, mỗi nền tảng có giới hạn khác nhau về độ dài, ký tự được phép và tính duy nhất của tên. Ví dụ trên chỉ thay khoảng trắng thành dấu gạch nối; nó không bảo đảm tên hợp lệ cho mọi loại tài nguyên. Module thực tế cần validation hoặc quy tắc chuẩn hóa phù hợp với hợp đồng tên của provider và dịch vụ đích.

Không nên tự ý biến đổi tên định danh theo cách làm mất ý nghĩa hoặc tạo xung đột. Nếu hai tên đầu vào khác nhau sau chuẩn hóa có thể trở thành cùng một tên, cần kiểm tra tính duy nhất trước khi triển khai.

## 5. Tạo nhãn và tag dùng chung

Tag hoặc label là metadata giúp phân loại, truy vấn, phân bổ chi phí, áp dụng chính sách và xác định quyền sở hữu tài nguyên. Nhiều resource trong cùng môi trường thường cần một tập tag chung.

Ví dụ:

```hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "owner" {
  type = string
}

variable "extra_tags" {
  description = "Tag bổ sung do người gọi cung cấp"
  type        = map(string)
  default     = {}
}

locals {
  required_tags = {
    Project     = lower(trimspace(var.project_name))
    Environment = lower(var.environment)
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }

  common_tags = merge(var.extra_tags, local.required_tags)
}
```

`local.required_tags` chứa các tag chuẩn của module. `merge` kết hợp map từ trái sang phải; nếu cùng một khóa xuất hiện nhiều lần, giá trị ở map phía sau sẽ ghi đè giá trị trước. Trong ví dụ, các tag bắt buộc được đặt sau `var.extra_tags` để người gọi không vô tình ghi đè `Project`, `Environment`, `Owner` hoặc `ManagedBy`.

Có thể sử dụng cùng bộ tag cho nhiều resource:

```hcl
resource "aws_s3_bucket" "assets" {
  bucket = local.assets_bucket_name
  tags   = local.common_tags
}

resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = var.instance_type

  tags = merge(local.common_tags, {
    Name = local.api_name
    Role = "application"
  })
}
```

Ví dụ minh họa cách dùng tag trong provider AWS; các biến và local được tham chiếu cần được khai báo trong module thực tế. Bộ tag chung giảm lặp lại, còn tag riêng như `Name` và `Role` giúp nhận diện từng tài nguyên.

### Chọn thứ tự merge theo chính sách sở hữu

Thứ tự đối số của `merge` thể hiện chính sách ưu tiên:

```hcl
variable "extra_tags" {
  type    = map(string)
  default = {}
}

locals {
  default_tags = {
    Team = "platform"
  }

  required_tags = {
    ManagedBy = "Terraform"
  }

  # Tag do người gọi cung cấp có thể ghi đè tag mặc định.
  tags_flexible = merge(local.default_tags, var.extra_tags)

  # Tag bắt buộc của module luôn được ưu tiên.
  tags_enforced = merge(var.extra_tags, local.required_tags)
}
```

Hãy quyết định rõ tag nào người gọi được phép tùy chỉnh. Với tag dùng cho kiểm soát chi phí, tuân thủ hoặc tự động hóa, cần giữ các khóa bắt buộc ở phía sau của `merge` hoặc kiểm tra xung đột bằng validation.

Không phải mọi provider đều dùng thuộc tính `tags` hoặc `labels` với cùng kiểu và hành vi. Hãy kiểm tra schema resource cụ thể trước khi tái sử dụng một local map.

## 6. Tổng hợp cấu hình dùng chung bằng locals

Ngoài tên và tag, locals có thể gom các giá trị cấu hình thường được sử dụng cùng nhau: tên dịch vụ, số bản sao, cổng, mức log, cấu hình backup hoặc các tùy chọn theo môi trường.

Ví dụ:

```hcl
variable "environment" {
  type = string
}

variable "replicas" {
  type    = number
  default = 2
}

variable "app_port" {
  type    = number
  default = 8080
}

locals {
  is_production = lower(var.environment) == "prod"

  application_config = {
    port       = var.app_port
    replicas   = local.is_production ? max(var.replicas, 3) : var.replicas
    log_level  = local.is_production ? "WARN" : "DEBUG"
    enable_tls = local.is_production
  }
}
```

`application_config` là object được tổng hợp từ input variable và điều kiện môi trường. Các resource có thể tham chiếu `local.application_config.port`, `local.application_config.replicas` hoặc `local.application_config.enable_tls`. Nếu nhiều resource cùng dùng cấu hình này, thay đổi quy tắc ở một chỗ sẽ được áp dụng nhất quán.

Ví dụ này minh họa quy tắc giả định của một ứng dụng; yêu cầu thực tế về số bản sao, TLS và mức log phải được xác định theo kiến trúc và chính sách vận hành của hệ thống.

### Dùng locals để tổng hợp danh sách và map

Local value cũng có thể là kết quả của biểu thức `for`, `merge`, `concat`, `distinct`, `toset` hoặc các hàm collection khác:

```hcl
variable "subnet_names" {
  type    = list(string)
  default = ["app-a", "app-b", "data-a"]
}

locals {
  subnet_name_map = {
    for name in var.subnet_names :
    name => "${local.name_prefix}-${name}"
  }

  unique_subnet_names = toset(var.subnet_names)
}
```

`subnet_name_map` tạo map từ tên logic sang tên đã gắn tiền tố. `unique_subnet_names` tạo set để loại phần tử trùng khi tính duy nhất là yêu cầu. Chỉ dùng set khi thứ tự và số lần xuất hiện lặp lại không còn ý nghĩa đối với dữ liệu.

## 7. Local value có phạm vi trong một module

Local value chỉ thuộc module nơi nó được khai báo. Root module không tự động nhìn thấy local của module con, và module con cũng không thể tham chiếu trực tiếp local của root module.

Nếu module con cần tên hoặc tag đã chuẩn hóa, root module phải truyền chúng qua input variable của module call:

```hcl
locals {
  name_prefix = "${lower(var.project_name)}-${lower(var.environment)}"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

module "application" {
  source = "./modules/application"

  name_prefix = local.name_prefix
  common_tags = local.common_tags
}
```

Trong module con, khai báo input tương ứng:

```hcl
variable "name_prefix" {
  type = string
}

variable "common_tags" {
  type    = map(string)
  default = {}
}

locals {
  service_name = "${var.name_prefix}-api"
}
```

Cách truyền tường minh này giúp giao diện module rõ ràng, dễ kiểm thử và không tạo phụ thuộc ngầm vào cấu trúc nội bộ của module khác. Nếu module con cần dữ liệu, hãy khai báo input variable và để module gọi chịu trách nhiệm truyền giá trị.

## 8. Quan hệ phụ thuộc và tham chiếu giữa các locals

Local value có thể tham chiếu local khác. Terraform phân tích các tham chiếu để xác định thứ tự đánh giá và quan hệ phụ thuộc cần thiết.

Ví dụ hợp lệ:

```hcl
locals {
  project_slug = lower(trimspace(var.project_name))
  name_prefix  = "${local.project_slug}-${var.environment}"
  api_name     = "${local.name_prefix}-api"
}
```

Trong ví dụ, `name_prefix` phụ thuộc vào `project_slug`, còn `api_name` phụ thuộc vào `name_prefix`. Terraform có thể xác định quan hệ này từ tham chiếu trong biểu thức; không cần sắp xếp các local thành một chuỗi lệnh thực thi thủ công.

Không tạo tham chiếu vòng:

```hcl
locals {
  first_name  = "${local.second_name}-a"
  second_name = "${local.first_name}-b"
}
```

Hai local trên phụ thuộc lẫn nhau nên Terraform không thể xác định giá trị để đánh giá. Cần thay đổi biểu thức để mỗi local được tính từ input variable, giá trị độc lập hoặc một local có thể xác định trước.

Local value có thể phụ thuộc vào thuộc tính resource hoặc data source. Nếu thuộc tính đó chỉ được biết sau khi tạo tài nguyên, giá trị local tương ứng cũng có thể chưa xác định trong lúc lập kế hoạch. Việc đặt biểu thức trong `locals` không làm cho dữ liệu chưa có trở thành dữ liệu biết trước và cũng không loại bỏ phụ thuộc giữa các resource.

## 9. Tổ chức nhiều block locals để dễ bảo trì

Terraform cho phép có nhiều block `locals` trong cùng một module. Có thể nhóm theo mục đích thay vì dồn tất cả biểu thức vào một block rất dài:

```hcl
locals {
  # Naming
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  name_prefix  = "${local.project_slug}-${var.environment}"
}

locals {
  # Tags
  required_tags = {
    Project     = local.project_slug
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  common_tags = merge(var.extra_tags, local.required_tags)
}

locals {
  # Application settings
  application_config = {
    name       = "${local.name_prefix}-api"
    port       = var.app_port
    enable_tls = var.environment == "prod"
  }
}
```

Các block trên vẫn thuộc cùng namespace local của module. Vì vậy, không được khai báo lại cùng một tên ở block khác. Việc chia block chỉ phục vụ tổ chức mã nguồn; nó không tạo phạm vi riêng hay thay đổi thứ tự phụ thuộc.

Với module nhỏ, một block `locals` là đủ. Với module có nhiều nhóm tài nguyên hoặc cấu hình dùng chung, nhóm theo naming, tags, network, application hoặc policy có thể giúp review dễ hơn. Nên giữ các local gần với nhóm logic liên quan và dùng tên thể hiện ý nghĩa.

## 10. Những việc không nên đưa vào locals

Local value hữu ích để đặt tên cho biểu thức, nhưng không nên biến `locals` thành nơi chứa mọi loại dữ liệu:

- Không khai báo thông tin cần người gọi tùy chỉnh trong locals nếu không có input variable tương ứng.
- Không lặp lại resource block trong local; resource phải được khai báo bằng `resource`.
- Không dùng locals để giả lập một kho bí mật. Giá trị nhạy cảm vẫn có thể xuất hiện trong state, plan hoặc log khi được sử dụng.
- Không tạo nhiều tầng local chỉ để đổi tên biểu thức đơn giản nếu điều đó làm người đọc phải lần theo quá nhiều tham chiếu.
- Không dùng local cho giá trị cần được module khác đọc trực tiếp; hãy công bố output.
- Không lưu dữ liệu cần giữ nguyên thứ tự vào set hoặc collection khác làm mất ý nghĩa thứ tự.

Local value không thể được ghi đè trực tiếp bằng `-var` hay tệp `.tfvars`. Nếu muốn thay đổi một local theo đầu vào triển khai, hãy tạo variable và tính local từ variable đó.

## 11. Ví dụ tổng hợp: quy ước tên, tag và cấu hình cho nhiều resource

Ví dụ dưới đây kết hợp chuẩn hóa tên, tag chung và cấu hình ứng dụng trong một module:

```hcl
variable "project_name" {
  description = "Tên dự án"
  type        = string
}

variable "environment" {
  description = "Tên môi trường"
  type        = string
}

variable "owner" {
  description = "Nhóm chịu trách nhiệm"
  type        = string
}

variable "extra_tags" {
  description = "Tag tùy chọn"
  type        = map(string)
  default     = {}
}

variable "app_port" {
  type    = number
  default = 8080
}

locals {
  project_slug = lower(replace(trimspace(var.project_name), " ", "-"))
  environment  = lower(trimspace(var.environment))
  name_prefix  = format("%s-%s", local.project_slug, local.environment)

  api_name    = "${local.name_prefix}-api"
  worker_name = "${local.name_prefix}-worker"

  required_tags = {
    Project     = local.project_slug
    Environment = local.environment
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }

  common_tags = merge(var.extra_tags, local.required_tags)

  application_config = {
    port       = var.app_port
    log_level  = local.environment == "prod" ? "WARN" : "DEBUG"
    enable_tls = local.environment == "prod"
  }
}

output "api_name" {
  description = "Tên API đã chuẩn hóa"
  value       = local.api_name
}

output "common_tags" {
  description = "Các tag chung của module"
  value       = local.common_tags
}
```

Khi thêm resource, có thể dùng `local.api_name`, `local.worker_name`, `local.common_tags` và `local.application_config` làm nguồn giá trị. Việc thay đổi quy tắc tên hoặc tag sẽ tập trung tại một nơi, còn các output công bố một phần kết quả mà module muốn chia sẻ ra bên ngoài.

Trong triển khai thực tế, cần bổ sung validation cho `project_name`, `environment`, `owner` và `app_port` theo quy tắc của tổ chức và provider. Ví dụ này minh họa cấu trúc locals, không thay thế việc kiểm tra giới hạn tên hoặc thuộc tính của từng loại resource.

## 12. Quy trình kiểm tra locals trước khi áp dụng

Khi thêm hoặc thay đổi locals, hãy kiểm tra theo trình tự:

1. Xác định giá trị nào là đầu vào do người gọi kiểm soát và khai báo thành `variable`.
2. Xác định biểu thức nào là giá trị dẫn xuất hoặc dùng chung và đặt thành local có tên rõ ràng.
3. Kiểm tra kiểu dữ liệu của map, list, object và các thuộc tính mà resource sẽ nhận.
4. Kiểm tra thứ tự `merge` để xác định khóa nào được quyền ghi đè.
5. Kiểm tra phạm vi module và truyền dữ liệu qua input/output khi cần chia sẻ giữa module.
6. Kiểm tra tham chiếu vòng và các giá trị chỉ xác định sau khi resource được tạo.
7. Review `plan` để xác nhận thay đổi tên, tag và cấu hình tạo ra đúng hành động dự kiến.

Các lệnh thường dùng:

```bash
terraform fmt -check
terraform validate
terraform plan
```

`terraform fmt -check` kiểm tra định dạng; `terraform validate` kiểm tra cấu trúc và tính nhất quán nội bộ; `terraform plan` cho thấy các giá trị locals ảnh hưởng đến kế hoạch tài nguyên như thế nào. Cần đọc kỹ kế hoạch nếu thay đổi local dùng chung có thể ảnh hưởng đến nhiều resource cùng lúc.

## 13. Những nhầm lẫn thường gặp

**“`locals` và `local` là cùng một cú pháp.”** Không đúng. Khai báo dùng block `locals`; tham chiếu dùng namespace `local`.

**“Local value là biến đầu vào có thể ghi đè bằng `-var`.”** Không đúng. Người gọi chỉ truyền giá trị qua input variable; local được tính từ các biểu thức trong module.

**“Mỗi block `locals` có namespace riêng.”** Không đúng. Các block trong cùng module dùng chung namespace và không được trùng tên local.

**“Module con có thể đọc `local` của module cha.”** Không đúng. Dữ liệu phải được truyền qua input variable của module con, hoặc được công bố qua output nếu cần trả ra ngoài.

**“Đưa biểu thức vào locals sẽ làm resource phụ thuộc ít hơn.”** Không đúng. Terraform vẫn suy ra phụ thuộc từ các tham chiếu bên trong biểu thức local.

**“Dùng `merge` không cần quan tâm thứ tự.”** Không đúng. Map đứng sau ghi đè khóa trùng ở map đứng trước; thứ tự thể hiện chính sách ưu tiên tag.

## 14. Tự kiểm tra mức độ hiểu bài

1. Vì sao block khai báo là `locals` nhưng tham chiếu lại dùng `local.name`?
2. Phân biệt input variable, local value và output trong giao diện của một module.
3. Khi `merge(map_a, map_b)` có cùng khóa trong cả hai map, giá trị nào được giữ lại?
4. Vì sao nên chuẩn hóa tên và tag dùng chung tại một nơi thay vì lặp lại biểu thức trong từng resource?
5. Module con cần nhận `local.name_prefix` của root module bằng cách nào?
6. Điều gì xảy ra nếu hai local tham chiếu vòng lẫn nhau?
7. Vì sao cần review `plan` sau khi sửa một local được nhiều resource sử dụng?

Khi trả lời được các câu hỏi này, người học có thể thiết kế locals có tên rõ ràng, tổng hợp quy tắc đặt tên và tag nhất quán, chia sẻ cấu hình nội bộ giữa nhiều resource và truyền dữ liệu qua ranh giới module bằng input/output đúng cách.
