# Phân biệt nullable với giá trị mặc định và dữ liệu bị bỏ trống

Biến đầu vào (input variable) tạo ra giao diện để người gọi truyền dữ liệu vào một module Terraform. Một biến có thể có kiểu, giá trị mặc định, quy tắc kiểm tra và chính sách cho phép `null`. Khi cấu hình nhận dữ liệu từ nhiều môi trường, cần phân biệt trường hợp người gọi không truyền giá trị, truyền `null`, truyền chuỗi rỗng hoặc truyền một collection rỗng. Các trường hợp này có ý nghĩa khác nhau và có thể làm thay đổi cách Terraform lập kế hoạch tài nguyên.

Trong quy trình quản lý hạ tầng bằng Terraform, thiết kế biến đầu vào rõ ràng giúp module dễ tái sử dụng, tránh tạo tài nguyên với dữ liệu thiếu và giữ hành vi nhất quán giữa máy phát triển với CI/CD. `default` xác định giá trị được dùng khi không có đầu vào phù hợp; `nullable` quy định biến có được phép nhận `null` hay không; còn validation thể hiện điều kiện nghiệp vụ mà kiểu dữ liệu đơn thuần chưa diễn đạt được.

Sau bài học này, người học có thể:

- Phân biệt giá trị không được truyền, `null`, chuỗi rỗng và collection rỗng.
- Giải thích vai trò của `default` và `nullable` trong khai báo biến.
- Chọn khi nào biến nên chấp nhận `null` hoặc bắt buộc có giá trị.
- Thiết kế thuộc tính tùy chọn trong kiểu `object` bằng `optional`.
- Dùng `validation`, `coalesce`, `coalescelist`, `lookup`, `try` và `can` đúng mục đích.
- Kiểm tra giá trị đầu vào bằng `terraform console`, `terraform validate` và `terraform plan`.

## 1. Bốn trạng thái dữ liệu thường bị nhầm lẫn

Một biến kiểu `string` có thể nhận một chuỗi bình thường, chuỗi rỗng hoặc `null` nếu cho phép. Một biến kiểu collection có thể nhận list hoặc map rỗng. Nếu chỉ nhìn thấy “không có nội dung”, người đọc dễ xem các trường hợp này là giống nhau, nhưng Terraform xử lý chúng theo quy tắc khác nhau.

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Không được truyền (omitted) | Không khai báo biến trong tệp `.tfvars`, không truyền `-var` và không có nguồn đầu vào khác | Terraform tìm giá trị mặc định; nếu biến không có default thì biến bắt buộc chưa được cung cấp. |
| `null` | `service_name = null` | Giá trị biểu thị không có giá trị. Việc có được chấp nhận hay không phụ thuộc vào `nullable`. |
| Chuỗi rỗng | `service_name = ""` | Đã truyền một giá trị kiểu chuỗi, nhưng chuỗi không có ký tự. Đây không phải `null`. |
| Collection rỗng | `ports = []`, `tags = {}` | Đã truyền một list hoặc map hợp lệ nhưng không có phần tử. Đây không phải `null`. |

Các giá trị `0` và `false` cũng là giá trị được truyền hợp lệ cho biến kiểu `number` và `bool`. Không được xem `0`, `false`, `[]`, `{}` hoặc `""` là “chưa cung cấp” nếu hợp đồng biến không nói như vậy.

Ví dụ:

```hcl
variable "description" {
  type    = string
  default = "Managed by Terraform"
}
```

Nếu người gọi bỏ qua `description`, Terraform sử dụng chuỗi mặc định. Nếu người gọi truyền `description = ""`, giá trị nhận được là chuỗi rỗng. Nếu người gọi truyền `description = null` và biến cho phép null, giá trị nhận được là `null`; Terraform không tự thay mọi giá trị rỗng bằng default.

Điểm quan trọng là phải xác định module muốn diễn đạt điều gì: “không cung cấp để dùng mặc định”, “cố ý không có giá trị”, hay “có giá trị nhưng hiện đang rỗng”.

## 2. `default`: giá trị được dùng khi không có đầu vào

Trong một khối `variable`, thuộc tính `default` xác định giá trị Terraform sử dụng khi người gọi không cung cấp giá trị cho biến. Có `default` thì biến là tùy chọn đối với người gọi; không có `default` thì người gọi phải cung cấp giá trị, trừ khi biến được gán thông qua một nguồn đầu vào khác.

Ví dụ:

```hcl
variable "instance_type" {
  description = "Loại máy mặc định cho môi trường thử nghiệm"
  type        = string
  default     = "small"
}
```

Nếu không có giá trị khác được truyền vào, `var.instance_type` là `"small"`.

Một biến không có default:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}
```

Người gọi phải cung cấp `environment` bằng một nguồn đầu vào hợp lệ. Nếu không, Terraform báo thiếu giá trị bắt buộc khi cần đánh giá cấu hình.

### Default không phải quy tắc thay thế mọi giá trị rỗng

Default không có nghĩa là “nếu giá trị không hữu ích thì dùng giá trị mặc định”. Nó được dùng theo quy tắc đầu vào của biến. Ví dụ với biến `replicas`:

```hcl
variable "replicas" {
  type    = number
  default = 2
}
```

- Không truyền `replicas`: dùng `2`.
- Truyền `replicas = 0`: nhận `0`.
- Truyền `replicas = null`: xử lý theo chính sách `nullable`.

Nếu `0` không hợp lệ về mặt nghiệp vụ, hãy thêm validation. Không dựa vào default để thay thế số 0.

### Default cần là giá trị xác định sẵn

Giá trị mặc định phải được xác định ngay trong khai báo biến; không thể dùng default để tham chiếu một biến đầu vào khác hoặc một resource được tạo trong cùng cấu hình. Nếu giá trị dự phòng phụ thuộc vào biến khác, hãy dùng `locals` hoặc biểu thức tại nơi sử dụng.

Ví dụ:

```hcl
variable "application_name" {
  type    = string
  default = "catalog"
}

variable "resource_name" {
  type    = string
  default = null
}

locals {
  effective_resource_name = coalesce(
    var.resource_name,
    "${var.application_name}-service",
  )
}
```

Trong ví dụ này, default của `resource_name` là `null`; local mới tính tên dự phòng từ `application_name`. Cách làm này tách giá trị đầu vào khỏi quy tắc tạo giá trị hiệu lực.

## 3. `nullable`: biến có được nhận `null` hay không

Thuộc tính `nullable` trong khai báo biến kiểm soát việc người gọi có được gán `null` cho toàn bộ biến hay không. Mặc định, `nullable` là `true`.

### `nullable = true`

Khi `nullable = true`, người gọi được phép truyền `null`. Nếu giá trị biến là `null`, biểu thức sử dụng biến sẽ nhận `null`. Đây là cách biểu diễn rõ ràng rằng người gọi chủ động không cung cấp giá trị cho biến.

```hcl
variable "description" {
  type     = string
  default  = "Managed by Terraform"
  nullable = true
}
```

Với khai báo này:

- Không truyền `description`: dùng `"Managed by Terraform"`.
- Truyền `description = "Production API"`: dùng chuỗi được truyền.
- Truyền `description = null`: biến có giá trị `null`.
- Truyền `description = ""`: biến có chuỗi rỗng.

Điều đó hữu ích khi `null` mang ý nghĩa riêng, ví dụ muốn bỏ qua một thuộc tính tùy chọn để provider hoặc cấu hình áp dụng hành vi mặc định.

### `nullable = false`

Khi `nullable = false`, biến không được nhận `null`. Nếu người gọi truyền `null`, Terraform sử dụng default của biến nếu có; nếu không có default, Terraform báo lỗi vì không thể tạo ra giá trị khác null.

```hcl
variable "environment" {
  description = "Môi trường bắt buộc phải xác định"
  type        = string
  default     = "development"
  nullable    = false
}
```

Với khai báo này:

- Không truyền `environment`: dùng `"development"`.
- Truyền `environment = "production"`: dùng `"production"`.
- Truyền `environment = null`: dùng default `"development"`.
- Truyền `environment = ""`: chuỗi rỗng vẫn là một giá trị string; cần validation nếu không cho phép.

Nếu biến không có default và người gọi truyền `null` trong khi `nullable = false`, Terraform báo lỗi. Nếu người gọi không truyền biến và biến cũng không có default, Terraform cũng báo thiếu biến bắt buộc.

### So sánh nhanh

| Cấu hình | Không truyền giá trị | Truyền `null` | Truyền `""` |
| --- | --- | --- | --- |
| Có default, `nullable = true` | Dùng default | Giữ `null` | Giữ chuỗi rỗng |
| Có default, `nullable = false` | Dùng default | Dùng default | Giữ chuỗi rỗng |
| Không default, `nullable = true` | Thiếu biến bắt buộc | Giữ `null` | Giữ chuỗi rỗng |
| Không default, `nullable = false` | Thiếu biến bắt buộc | Lỗi vì không có giá trị thay thế | Giữ chuỗi rỗng |

Trong mọi trường hợp, `nullable = false` chỉ cấm giá trị null ở cấp biến. Nó không tự cấm chuỗi rỗng, list rỗng, map rỗng, số 0 hoặc `false`.

## 4. `nullable` áp dụng cho toàn bộ biến, không thay thế kiểu object

Một biến có kiểu object có thể không null ở cấp ngoài nhưng vẫn chứa các thuộc tính tùy chọn. Đây là hai cấp khác nhau:

- `nullable` quyết định toàn bộ biến có thể là `null` hay không.
- `optional(...)` trong kiểu object quyết định một thuộc tính bên trong có thể bị bỏ qua hay không.

Ví dụ:

```hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string)
    replicas    = optional(number, 2)
  })

  nullable = false
}
```

Với khai báo này, `service` phải là một object không null. Thuộc tính `name` là bắt buộc. `description` có thể bị bỏ qua và trở thành `null`; `replicas` có thể bị bỏ qua và nhận giá trị mặc định `2`.

Ví dụ giá trị đầu vào:

```hcl
service = {
  name = "catalog-api"
}
```

Giá trị hiệu lực tương đương:

```hcl
{
  name        = "catalog-api"
  description = null
  replicas    = 2
}
```

Nếu truyền rõ `description = null`, thuộc tính optional không có default vẫn là `null`. Với `replicas = optional(number, 2)`, Terraform dùng giá trị mặc định `2` khi thuộc tính bị bỏ qua hoặc được truyền null. Nếu người gọi truyền `replicas = 0`, giá trị vẫn là `0`; default không ghi đè một giá trị số đã được cung cấp.

Nếu muốn cả object `service` không thể null, giữ `nullable = false`. Nếu muốn cho phép người gọi bỏ qua toàn bộ object, có thể để `nullable = true` hoặc đặt default phù hợp, nhưng cần xác định rõ hành vi của các thuộc tính phụ thuộc vào object đó.

## 5. Chuỗi rỗng và collection rỗng cần được kiểm tra riêng

Một giá trị rỗng có thể hợp lệ về kiểu nhưng không hợp lệ về nghiệp vụ. Ví dụ:

```hcl
variable "service_name" {
  type = string
}

variable "allowed_cidrs" {
  type = list(string)
}

variable "tags" {
  type = map(string)
}
```

Các đầu vào sau vẫn đúng kiểu:

```hcl
service_name  = ""
allowed_cidrs = []
tags          = {}
```

Terraform không thể tự suy ra rằng chuỗi rỗng có nghĩa là tên dịch vụ không hợp lệ hoặc danh sách CIDR phải có ít nhất một phần tử. Những quy tắc này thuộc về validation.

Ví dụ cấm tên rỗng hoặc chỉ chứa khoảng trắng:

```hcl
variable "service_name" {
  type     = string
  nullable = false

  validation {
    condition     = trimspace(var.service_name) != ""
    error_message = "service_name phải có ít nhất một ký tự không phải khoảng trắng."
  }
}
```

Ví dụ yêu cầu danh sách CIDR có ít nhất một phần tử:

```hcl
variable "allowed_cidrs" {
  type     = list(string)
  nullable = false

  validation {
    condition     = length(var.allowed_cidrs) > 0
    error_message = "allowed_cidrs phải chứa ít nhất một dải CIDR."
  }
}
```

Nếu list rỗng là một trường hợp hợp lệ, không thêm điều kiện `length(...) > 0`. Hãy để hợp đồng module phản ánh đúng quy tắc nghiệp vụ, không áp đặt điều kiện chỉ vì dữ liệu rỗng trông có vẻ bất thường.

## 6. Dùng validation để diễn đạt điều kiện nghiệp vụ

Kiểu dữ liệu kiểm tra hình dạng tổng quát; validation kiểm tra điều kiện cụ thể của biến. Có thể dùng validation để giới hạn tập giá trị, kiểm tra độ dài hoặc kiểm tra cấu trúc collection.

### Giới hạn môi trường

```hcl
variable "environment" {
  type     = string
  nullable = false

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment,
    )
    error_message = "environment phải là development, staging hoặc production."
  }
}
```

Ở đây, chuỗi rỗng không nằm trong tập giá trị cho phép nên sẽ bị từ chối. `nullable = false` xử lý null, còn validation xử lý nội dung chuỗi.

### Giới hạn số lượng

```hcl
variable "replicas" {
  type     = number
  default  = 2
  nullable = false

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 10
    error_message = "replicas phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Default `2` được dùng khi không có giá trị đầu vào. Nếu người gọi truyền `0`, kiểu vẫn hợp lệ nhưng validation từ chối vì nằm ngoài khoảng cho phép.

### Kiểm tra từng phần tử

```hcl
variable "ports" {
  type     = list(number)
  default  = [80, 443]
  nullable = false

  validation {
    condition = alltrue([
      for port in var.ports : port >= 1 && port <= 65535
    ])
    error_message = "Mỗi port phải nằm trong khoảng 1 đến 65535."
  }
}
```

Ví dụ này cho phép list rỗng vì `alltrue([])` trả về true. Nếu nghiệp vụ yêu cầu ít nhất một port, thêm điều kiện `length(var.ports) > 0` vào validation. Việc tách hai điều kiện giúp người đọc hiểu rõ đâu là giới hạn phần tử và đâu là yêu cầu về số lượng phần tử.

## 7. Chọn hàm xử lý giá trị thiếu phù hợp

Terraform cung cấp các hàm hữu ích khi dữ liệu có thể null, rỗng hoặc thiếu khóa. Mỗi hàm xử lý một tình huống riêng.

| Hàm | Xử lý | Không nên hiểu nhầm là |
| --- | --- | --- |
| `coalesce(a, b, ...)` | Trả về đối số đầu tiên không null và không phải chuỗi rỗng. | Không thay thế số `0`, boolean `false`, list rỗng hoặc map rỗng. |
| `coalescelist(a, b, ...)` | Trả về list đầu tiên không rỗng. | Không dùng để thay thế một map hoặc object rỗng. |
| `lookup(map, key, default)` | Trả về giá trị theo khóa; dùng default nếu khóa không tồn tại. | Không tự thay một giá trị null đang có trong khóa bằng default. |
| `try(expr, fallback)` | Trả về biểu thức đầu tiên không phát sinh lỗi. | Không xem `null` là lỗi; nếu biểu thức trả null thì `try` trả null. |
| `can(expr)` | Trả về boolean cho biết biểu thức có đánh giá được không. | Không tự tạo giá trị mặc định hoặc chuyển null thành giá trị khác. |

### `coalesce`: dự phòng cho null và chuỗi rỗng

```hcl
variable "description" {
  type     = string
  default  = null
  nullable = true
}

locals {
  effective_description = coalesce(
    var.description,
    "No description provided",
  )
}
```

Nếu `description` là null hoặc `""`, local nhận chuỗi dự phòng. Nếu chuỗi có nội dung, local giữ nguyên chuỗi đó. Các đối số `coalesce` cần có kiểu tương thích; hàm báo lỗi nếu không có đối số nào phù hợp.

### `coalescelist`: dự phòng cho list rỗng

```hcl
variable "custom_cidrs" {
  type     = list(string)
  default  = []
  nullable = false
}

locals {
  effective_cidrs = coalescelist(
    var.custom_cidrs,
    ["10.0.0.0/8"],
  )
}
```

Nếu `custom_cidrs` là list rỗng, local dùng list dự phòng. Nếu có phần tử, local dùng list đã truyền. Chỉ dùng cách này khi danh sách dự phòng là hành vi mong muốn của module; với danh sách rỗng mang ý nghĩa “không cho phép CIDR nào”, việc tự thêm dải mặc định có thể làm thay đổi chính sách truy cập.

### `lookup`: phân biệt khóa thiếu và giá trị null

```hcl
variable "settings" {
  type = map(string)
  default = {
    owner = "platform"
  }
}

locals {
  owner = lookup(var.settings, "owner", "unknown")
  team  = lookup(var.settings, "team", "unassigned")
}
```

`lookup` dùng default khi khóa không tồn tại. Nếu khóa tồn tại nhưng giá trị của nó là null trong một kiểu dữ liệu cho phép null, cần xử lý null riêng; không nên nghĩ rằng đối số default sẽ tự thay mọi giá trị null.

### `try`: dự phòng khi truy cập gây lỗi

```hcl
locals {
  optional_owner = try(var.settings["owner"], "unknown")
}
```

`try` phù hợp khi biểu thức có thể lỗi do thiếu thuộc tính hoặc khóa. Nếu khóa tồn tại và giá trị là null, `try` trả về null vì biểu thức không phát sinh lỗi. Nếu cần thay cả null và chuỗi rỗng, kết hợp `try` với `coalesce`:

```hcl
locals {
  effective_owner = coalesce(
    try(var.settings["owner"], null),
    "unknown",
  )
}
```

Không dùng `try` để che mọi lỗi cấu hình. Hãy giữ biểu thức rõ ràng và chỉ xử lý những trường hợp thiếu dữ liệu đã được xác định là hợp lệ.

## 8. Nguồn đầu vào và cách kiểm tra giá trị thực tế

Giá trị biến root module có thể đến từ nhiều nguồn, chẳng hạn đối số `-var`, tệp `-var-file`, các tệp biến tự động, biến môi trường `TF_VAR_name` hoặc default. Thứ tự ưu tiên giữa các nguồn đầu vào ảnh hưởng đến giá trị Terraform nhận được. Với child module, giá trị được truyền qua đối số trong khối `module`.

Ví dụ gọi module:

```hcl
module "application" {
  source = "./modules/application"

  environment = var.environment
  description = var.description
}
```

Nếu `var.description` ở module cha là null, module con sẽ nhận null cho đối số đó. Chính sách `nullable` và default của biến ở module con sẽ quyết định cách xử lý giá trị nhận được. Vì vậy, cần kiểm tra cả khai báo biến của module cha, lời gọi module và khai báo biến của module con.

### Dùng `terraform console`

Trong thư mục root module, khởi tạo dự án nếu cần rồi mở console với đúng bộ biến:

```bash
terraform init
terraform console -var-file="development.tfvars"
```

Kiểm tra giá trị và kiểu:

```hcl
> var.description
> var.description == null
> type(var.description)
> var.environment
> var.replicas
```

Đối với chuỗi, có thể kiểm tra chuỗi rỗng hoặc chỉ có khoảng trắng:

```hcl
> var.description == ""
> trimspace(var.description) == ""
```

Đối với collection:

```hcl
> length(var.allowed_cidrs)
> length(var.tags)
> type(var.allowed_cidrs)
```

`type` là tiện ích trong Terraform console, không phải hàm dùng trong cấu hình `.tf` thông thường. Nếu biến có thể là null, hãy kiểm tra null trước khi gọi các hàm yêu cầu string hoặc collection.

### Đối chiếu với plan

Sau khi xác nhận biểu thức trong console, chạy plan với cùng bộ biến:

```bash
terraform plan -var-file="development.tfvars"
```

Plan cho thấy giá trị đầu vào ảnh hưởng đến resource và data source ra sao. Console giúp kiểm tra biểu thức; plan giúp kiểm tra thay đổi hạ tầng dự kiến. Cả hai đều không thay thế việc review trước khi apply.

## 9. Thực hành tổng hợp: cấu hình mô tả dịch vụ

Giả sử module cần tên dịch vụ, mô tả tùy chọn, số replica và danh sách CIDR cho phép. Yêu cầu nghiệp vụ:

- Tên dịch vụ bắt buộc có nội dung.
- Mô tả có thể không được cung cấp; khi null hoặc chuỗi rỗng thì dùng câu mô tả dự phòng.
- Số replica mặc định là 2 và không được null.
- Danh sách CIDR mặc định rỗng; list rỗng có nghĩa là chưa khai báo quy tắc truy cập và không tự thêm CIDR mặc định.

**variables.tf**

```hcl
variable "service_name" {
  type     = string
  nullable = false

  validation {
    condition     = trimspace(var.service_name) != ""
    error_message = "service_name không được để trống."
  }
}

variable "description" {
  type     = string
  default  = null
  nullable = true
}

variable "replicas" {
  type     = number
  default  = 2
  nullable = false

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 8
    error_message = "replicas phải nằm trong khoảng 1 đến 8."
  }
}

variable "allowed_cidrs" {
  type     = list(string)
  default  = []
  nullable = false
}
```

**locals.tf**

```hcl
locals {
  effective_description = coalesce(
    var.description,
    "No description provided",
  )

  service_summary = {
    name        = var.service_name
    description = local.effective_description
    replicas    = var.replicas
    cidr_count  = length(var.allowed_cidrs)
  }
}
```

**development.tfvars**

```hcl
service_name  = "catalog-api"
description   = "Internal catalog service"
replicas      = 3
allowed_cidrs = []
```

Khởi chạy console:

```bash
terraform console -var-file="development.tfvars"
```

Kiểm tra:

```hcl
> var.service_name
"catalog-api"

> var.description
"Internal catalog service"

> local.effective_description
"Internal catalog service"

> var.replicas
3

> local.service_summary.cidr_count
0
```

Thử thay đổi `description` trong tệp biến thành `null` hoặc `""`. Trong cả hai trường hợp, `local.effective_description` dùng câu dự phòng. Nếu bỏ hẳn dòng `description`, biến có default null nên kết quả cũng là câu dự phòng. Thử truyền `replicas = 0`: Terraform nhận được giá trị kiểu number nhưng validation từ chối vì vi phạm khoảng cho phép.

Thử bỏ `service_name` khỏi tệp biến: vì biến không có default, Terraform yêu cầu người gọi cung cấp. Thử truyền `service_name = ""`: giá trị đã được truyền và đúng kiểu string, nhưng validation từ chối vì chuỗi không có ký tự hữu ích.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Bỏ biến nhưng Terraform báo thiếu giá trị | Biến không có default và không có nguồn đầu vào cung cấp giá trị. | Truyền biến qua nguồn phù hợp hoặc thêm default nếu biến thực sự tùy chọn. |
| Truyền null nhưng giá trị vẫn thành null | Biến cho phép null (`nullable = true`). | Nếu null không hợp lệ, đặt `nullable = false` và xác định default hoặc yêu cầu người gọi cung cấp. |
| Truyền null nhưng Terraform dùng default | Biến có `nullable = false` và có default. | Đây là hành vi thay null bằng default; kiểm tra xem default có đúng với môi trường không. |
| Chuỗi rỗng không kích hoạt default | `""` là giá trị string, không phải biến bị bỏ qua. | Dùng validation để từ chối hoặc dùng `coalesce` nếu chuỗi rỗng được phép coi như thiếu. |
| List rỗng không được thay bằng danh sách dự phòng | `[]` là collection đã được truyền. | Dùng `coalescelist` nếu nghiệp vụ muốn fallback cho list rỗng; nếu không, giữ nguyên ý nghĩa list rỗng. |
| `try` không thay giá trị null | Biểu thức thành công và trả về null nên không có lỗi để `try` xử lý. | Dùng `coalesce` sau `try` nếu cần xử lý cả null hoặc chuỗi rỗng. |
| Validation lỗi khi gọi hàm trên null | Biến cho phép null nhưng điều kiện validation giả định có string hoặc collection. | Quyết định chính sách null; dùng `nullable = false` hoặc viết điều kiện xử lý null rõ ràng. |
| Child module nhận null dù biến cha có default | Module cha đã truyền một giá trị null tường minh. | Kiểm tra giá trị ở module cha, đối số trong khối module và `nullable` của biến module con. |

## 11. Quy trình thiết kế và review biến đầu vào

Khi tạo hoặc review một biến, hãy thực hiện các bước sau:

1. **Xác định ý nghĩa khi không có dữ liệu.** Việc bỏ qua biến có được phép không? Có giá trị mặc định an toàn không?
2. **Chọn kiểu dữ liệu.** Dùng `string`, `number`, `bool`, list, map hoặc object phản ánh đúng dữ liệu cần truyền.
3. **Quyết định chính sách null.** Dùng `nullable = false` nếu module cần bảo đảm biến không null; giữ nullable nếu null là trạng thái hợp lệ có ý nghĩa.
4. **Thiết kế default.** Chọn giá trị dự phòng phù hợp với mọi môi trường được hỗ trợ. Không dùng default có thể vô tình mở quyền truy cập hoặc tạo tài nguyên ngoài dự kiến.
5. **Phân biệt rỗng và thiếu.** Quy định rõ `""`, `[]`, `{}`, `0` hoặc `false` có hợp lệ không.
6. **Thêm validation.** Kiểm tra nội dung, miền giá trị, độ dài, số lượng phần tử hoặc quan hệ giữa các trường.
7. **Kiểm tra giá trị hiệu lực.** Dùng console với đúng tệp biến và kiểm tra các local tạo từ biến.
8. **Chạy validate và plan.** Xác nhận cấu hình hợp lệ và thay đổi dự kiến đúng với ý nghĩa của dữ liệu.
9. **Review theo môi trường.** Đối chiếu default, tệp biến, biến môi trường và cách gọi module giữa development, staging, production và CI/CD.

Sơ đồ quyết định đơn giản:

```mermaid
flowchart TD
    A[Thiết kế input variable] --> B{Người gọi có thể bỏ qua?}
    B -- Không --> C[Không đặt default]
    B -- Có --> D[Chọn default an toàn]
    C --> E{Null có ý nghĩa hợp lệ?}
    D --> E
    E -- Không --> F[nullable = false]
    E -- Có --> G[nullable = true]
    F --> H[Kiểm tra chuỗi hoặc collection rỗng]
    G --> H
    H --> I[Thêm validation theo nghiệp vụ]
    I --> J[Console, validate và plan]
```

## 12. Checklist

Trước khi hoàn tất một biến đầu vào, hãy kiểm tra:

- Biến có kiểu dữ liệu phản ánh đúng ý nghĩa và cấu trúc cần truyền không?
- Đã quyết định rõ biến là bắt buộc hay có thể bỏ qua chưa?
- Default có an toàn và hợp lệ cho các môi trường được hỗ trợ không?
- Chính sách `nullable` có được chọn có chủ đích không?
- Đã phân biệt null với chuỗi rỗng, list rỗng, map rỗng, số 0 và `false` chưa?
- Nếu dùng object, đã phân biệt biến nullable với thuộc tính `optional` bên trong chưa?
- Validation có kiểm tra những điều kiện nghiệp vụ mà kiểu dữ liệu không thể diễn đạt không?
- Các hàm fallback có đúng trường hợp: `coalesce` cho null/chuỗi rỗng, `coalescelist` cho list rỗng, `lookup` cho khóa thiếu, `try` cho lỗi đánh giá không?
- Đã kiểm tra giá trị hiệu lực trong console với đúng tệp biến và workspace chưa?
- Đã chạy `terraform validate` và `terraform plan` trước khi review thay đổi chưa?

## Kết luận

`default`, `nullable` và validation giải quyết ba vấn đề khác nhau trong thiết kế input variable. Default cung cấp giá trị khi người gọi không truyền đầu vào; nullable quyết định biến có thể nhận `null` hay không; validation kiểm tra điều kiện nghiệp vụ như chuỗi không rỗng, số nằm trong khoảng hoặc collection có phần tử hợp lệ. Khi phân biệt rõ dữ liệu bị bỏ trống với null, chuỗi rỗng và collection rỗng, người phát triển có thể thiết kế module Terraform dễ dự đoán, kiểm tra được và an toàn hơn giữa các môi trường.
