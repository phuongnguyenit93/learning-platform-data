# Thiết kế giao diện module với kiểu dữ liệu và validation phù hợp

Giao diện của Terraform module là hợp đồng giữa module và người gọi. Hợp đồng này quyết định người dùng phải cung cấp những input nào, dữ liệu có hình dạng ra sao, giá trị nào được phép, module trả về thông tin gì và thay đổi nào có thể làm hỏng tương thích.

Một module dễ tái sử dụng cần có kiểu dữ liệu đủ cụ thể, default có chủ đích và validation giải thích rõ lỗi đầu vào. Nếu dùng `any` cho mọi biến, nhận dữ liệu không có cấu trúc hoặc để provider báo lỗi quá muộn, người gọi khó biết cách sử dụng module và khó review thay đổi.

Bài học này hướng dẫn thiết kế input/output contract bằng các kiểu dữ liệu Terraform, tổ chức validation, xử lý giá trị tùy chọn và nhạy cảm, cũng như duy trì tương thích khi module phát triển.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của variables, locals và outputs trong giao diện module.
- Chọn kiểu primitive, collection, tuple hoặc object phù hợp với dữ liệu đầu vào.
- Thiết kế object type cho cấu hình lồng nhau và dùng optional attributes có default.
- Phân biệt giá trị bắt buộc, giá trị mặc định, `null` và thuộc tính bị bỏ qua.
- Viết validation block để kiểm tra định dạng, miền giá trị và cấu trúc input.
- Dùng `can`, `contains`, `alltrue`, `length` và biểu thức for để kiểm tra dữ liệu.
- Đánh dấu dữ liệu nhạy cảm và hiểu giới hạn của `sensitive`.
- Thiết kế outputs ổn định, có mô tả và không làm lộ dữ liệu không cần thiết.
- Quản lý thay đổi interface theo hướng tương thích và có tài liệu.

## 2. Interface của một Terraform module

### 2.1. Input variables là tham số công khai

Input variable cho phép caller truyền dữ liệu vào module. Mỗi biến nên có tên, kiểu dữ liệu, mô tả và default khi thực sự có giá trị mặc định hợp lý.

```hcl
variable "name" {
  description = "Tên định danh của ứng dụng"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  default     = "dev"
}
```

`name` là input bắt buộc vì không có default. `environment` có thể bỏ qua khi gọi module; Terraform dùng giá trị `"dev"`.

### 2.2. Locals là chi tiết triển khai nội bộ

Local value giúp đặt tên cho biểu thức hoặc giá trị dẫn xuất trong module. Nó không phải tham số mà caller truyền trực tiếp:

```hcl
locals {
  name_prefix = "${var.name}-${var.environment}"
  common_tags = {
    Application = var.name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Dùng locals để tránh lặp biểu thức và giữ cấu hình dễ đọc. Không tạo input variable cho một giá trị mà module có thể tính ổn định từ các input khác, trừ khi caller thật sự cần quyền quyết định giá trị đó.

### 2.3. Outputs là dữ liệu module công bố

Output cho phép caller hoặc root module sử dụng kết quả của module:

```hcl
output "name_prefix" {
  description = "Tiền tố tên tài nguyên của ứng dụng"
  value       = local.name_prefix
}
```

Output là một phần của public interface. Chỉ công bố các giá trị mà caller cần để kết nối module khác, cấu hình ứng dụng hoặc quan sát kết quả. Tránh xuất toàn bộ resource object nếu caller chỉ cần ID hoặc hostname.

### 2.4. Tổ chức file không làm thay đổi interface

Có thể chia module thành `variables.tf`, `main.tf`, `outputs.tf` và `versions.tf` để dễ đọc. Terraform ghép các file `.tf` trong cùng thư mục thành một module; tên file không quyết định phạm vi biến hoặc output.

```text
modules/application/
  versions.tf
  variables.tf
  main.tf
  outputs.tf
  README.md
```

Điều quan trọng là interface nhất quán và được tài liệu hóa, không phải module có bao nhiêu file.

## 3. Chọn kiểu dữ liệu phù hợp

### 3.1. Primitive types

Tất cả input nên khai báo kiểu rõ ràng. Ba kiểu primitive cơ bản là:

| Kiểu | Dữ liệu | Ví dụ |
|---|---|---|
| `string` | Văn bản | `"ap-southeast-1"` |
| `number` | Số nguyên hoặc thập phân | `3`, `0.75` |
| `bool` | Đúng hoặc sai | `true` |

Ví dụ:

```hcl
variable "region" {
  description = "Region triển khai"
  type        = string
}

variable "instance_count" {
  description = "Số lượng instance"
  type        = number
  default     = 2
}

variable "enable_monitoring" {
  description = "Bật giám sát cho ứng dụng"
  type        = bool
  default     = true
}
```

Không dùng `string` cho giá trị chỉ có ý nghĩa đúng/sai hoặc số lượng nếu module cần kiểm tra và tính toán chúng. Kiểu rõ ràng giúp Terraform phát hiện input sai sớm hơn.

### 3.2. Collection types

Tập hợp dữ liệu cùng kiểu có thể được biểu diễn bằng list, set hoặc map:

| Kiểu | Đặc điểm | Trường hợp phù hợp |
|---|---|---|
| `list(T)` | Có thứ tự, có thể có phần tử trùng | Danh sách subnet theo thứ tự ưu tiên |
| `set(T)` | Không có thứ tự, phần tử duy nhất | Tập CIDR hoặc danh sách AZ không cần thứ tự |
| `map(T)` | Key dạng string, mọi value cùng kiểu | Cấu hình theo tên môi trường hoặc tên subnet |

Ví dụ:

```hcl
variable "availability_zones" {
  description = "Các AZ được phép sử dụng"
  type        = set(string)
}

variable "subnet_cidrs" {
  description = "CIDR subnet theo tên logic"
  type        = map(string)
}

variable "allowed_ports" {
  description = "Các cổng ứng dụng cần mở theo thứ tự"
  type        = list(number)
}
```

Chọn `list` khi thứ tự là một phần ý nghĩa của dữ liệu. Chọn `set` khi chỉ quan tâm thành viên và không cần thứ tự. Chọn `map` khi mỗi phần tử có một khóa định danh ổn định mà module có thể dùng với `for_each`.

### 3.3. Tuple và object

`tuple` mô tả một tập phần tử có kiểu và vị trí xác định. `object` mô tả một cấu trúc có tên thuộc tính và kiểu riêng cho từng thuộc tính.

```hcl
variable "health_check" {
  description = "Cấu hình health check theo thứ tự path, interval, timeout"
  type        = tuple([string, number, number])
}

variable "application" {
  description = "Cấu hình ứng dụng"
  type = object({
    name          = string
    instance_type = string
    monitoring    = bool
  })
}
```

`object` thường phù hợp hơn cho cấu hình module vì người đọc truy cập theo tên thuộc tính như `var.application.instance_type`. `tuple` phù hợp với dữ liệu có số phần tử và vị trí cố định, nhưng ít dễ đọc hơn nếu dùng làm cấu hình nghiệp vụ.

### 3.4. Khi nào dùng `any`?

`any` là một placeholder type để Terraform suy luận kiểu phù hợp khi nhận giá trị. Nó không có nghĩa mọi giá trị đều được xử lý an toàn như nhau.

Chỉ dùng `any` khi module thực sự cần nhận dữ liệu linh hoạt và chuyển tiếp nguyên trạng cho một nơi khác, ví dụ một cấu trúc JSON động. Nếu module cần truy cập thuộc tính, lặp qua phần tử hoặc kiểm tra từng trường, hãy khai báo object/map/list với kiểu cụ thể.

```hcl
variable "policy_document" {
  description = "Cấu trúc policy động được chuyển tiếp cho module con"
  type        = any
}
```

Với input dạng policy có cấu trúc ổn định, object type hoặc chuỗi JSON đã được kiểm tra thường dễ hiểu và an toàn hơn. Không dùng `any` chỉ để tránh suy nghĩ về interface.

## 4. Thiết kế object type cho cấu hình module

### 4.1. Gom các thuộc tính liên quan

Khi một nhóm thuộc tính cùng mô tả một thực thể, có thể gom vào object thay vì tạo quá nhiều biến độc lập.

```hcl
variable "application" {
  description = "Thông tin và cấu hình triển khai ứng dụng"
  type = object({
    name          = string
    environment   = string
    instance_type = string
    min_size      = number
    max_size      = number
  })
}
```

Caller truyền một object có cấu trúc rõ ràng:

```hcl
module "application" {
  source = "./modules/application"

  application = {
    name          = "orders-api"
    environment   = "staging"
    instance_type = "t3.small"
    min_size      = 2
    max_size      = 5
  }
}
```

Object type làm interface dễ nhóm và mở rộng. Tuy nhiên, đừng gom các thuộc tính không liên quan vào một object lớn chỉ để giảm số lượng variables; cấu trúc cần phản ánh domain mà caller hiểu được.

### 4.2. Dùng map khi caller cần mở rộng key

Nếu số lượng phần tử không cố định và caller cần thêm tên mới, map là lựa chọn phù hợp:

```hcl
variable "subnets" {
  description = "Các subnet theo tên logic"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = each.key
  }
}
```

Caller có thể thêm key `private-a`, `private-b` mà không cần thay đổi type contract. Key map cũng trở thành một phần resource address khi dùng `for_each`; nên chọn tên ổn định và có ý nghĩa.

### 4.3. Tránh interface phụ thuộc vị trí

Ví dụ dùng list các tuple để truyền thông tin subnet:

```hcl
variable "subnets" {
  type = list(tuple([string, string, string]))
}
```

Người gọi phải nhớ phần tử thứ nhất là tên, thứ hai là CIDR, thứ ba là AZ. Khi interface phát triển, việc thêm trường dễ làm thay đổi cấu trúc và gây lỗi ở nhiều nơi.

Object type giúp mô tả ý nghĩa rõ ràng hơn:

```hcl
variable "subnets" {
  type = list(object({
    name              = string
    cidr_block        = string
    availability_zone = string
  }))
}
```

Ưu tiên tên thuộc tính thể hiện ý nghĩa thay vì vị trí khi dữ liệu là một cấu trúc có nhiều trường.

## 5. Thuộc tính tùy chọn và giá trị mặc định

### 5.1. `optional` trong object type

Từ Terraform 1.3, object type hỗ trợ khai báo thuộc tính tùy chọn bằng `optional(...)`.

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string)
    monitoring    = optional(bool)
  })
}
```

Caller có thể bỏ qua `instance_type` và `monitoring`. Khi không có default thứ hai, giá trị thuộc tính tùy chọn có thể là `null`; module cần quyết định cách xử lý giá trị đó.

### 5.2. Đặt default cho thuộc tính tùy chọn

Có thể cung cấp default ngay trong `optional(type, default)`:

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
    monitoring    = optional(bool, true)
    tags          = optional(map(string), {})
  })
}
```

Khi caller bỏ qua thuộc tính hoặc truyền `null` cho thuộc tính có default, Terraform sử dụng giá trị mặc định đó. Điều này giúp phần còn lại của module làm việc với một giá trị cụ thể thay vì phải xử lý nhiều trường hợp null.

Chỉ đặt default khi module có lựa chọn an toàn và phù hợp với đa số caller. Default có thể ảnh hưởng chi phí, hiệu năng hoặc bảo mật; những thuộc tính quan trọng như mã hóa, retention hay public access cần được cân nhắc kỹ.

### 5.3. Default của variable và optional attribute khác nhau

| Cơ chế | Phạm vi | Ý nghĩa |
|---|---|---|
| `default` của variable | Toàn bộ input variable | Caller có thể bỏ qua cả biến |
| `optional(type)` | Một thuộc tính trong object | Caller có thể bỏ qua trường đó; giá trị có thể là null |
| `optional(type, default)` | Một thuộc tính trong object | Bỏ qua hoặc truyền null sẽ nhận default chỉ định |

Ví dụ variable có default object:

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
  })

  default = {
    name = "sample-app"
  }
}
```

Ở đây caller có thể bỏ qua cả biến `application`; Terraform dùng object default, đồng thời điền default cho thuộc tính tùy chọn `instance_type`.

### 5.4. `nullable` và ý nghĩa của null

Variable có thể nhận `null` theo mặc định. Đặt `nullable = false` nếu module yêu cầu caller cung cấp giá trị không null:

```hcl
variable "vpc_id" {
  description = "ID VPC cần sử dụng"
  type        = string
  nullable    = false
}
```

`nullable = false` áp dụng cho giá trị của variable ở cấp cao nhất. Nó không tự động cấm mọi thuộc tính lồng nhau trong object có giá trị null; dùng type và optional defaults phù hợp để kiểm soát các trường bên trong.

Không đồng nhất null với chuỗi rỗng, số 0 hoặc false. Mỗi giá trị có ý nghĩa khác nhau và có thể dẫn đến hành vi khác nhau trong provider.

## 6. Viết validation cho input variables

### 6.1. Cấu trúc validation block

Validation block đặt trong khai báo variable. `condition` phải là biểu thức boolean; nếu kết quả false, Terraform hiển thị `error_message` để giải thích input không hợp lệ.

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
```

Validation nên mô tả quy tắc nghiệp vụ rõ ràng. Thông báo lỗi cần chỉ ra giá trị được phép hoặc cách sửa, thay vì chỉ ghi “invalid input”.

### 6.2. Kiểm tra miền số

Ví dụ giới hạn số lượng instance:

```hcl
variable "instance_count" {
  description = "Số lượng instance ứng dụng"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 20."
  }
}
```

Với cổng mạng, có thể kiểm tra miền từ 1 đến 65535. Với phần trăm hoặc tỷ lệ, xác định rõ có chấp nhận số thập phân hay không và dùng kiểu `number` phù hợp.

### 6.3. Kiểm tra chuỗi và định dạng

Có thể dùng `length` và `can(regex(...))` để kiểm tra tên theo quy ước:

```hcl
variable "name" {
  description = "Tên ứng dụng dùng trong resource name"
  type        = string

  validation {
    condition = (
      length(var.name) >= 3 &&
      length(var.name) <= 30 &&
      can(regex("^[a-z][a-z0-9-]*$", var.name))
    )
    error_message = "name phải dài 3-30 ký tự, bắt đầu bằng chữ thường và chỉ gồm chữ thường, số hoặc dấu gạch ngang."
  }
}
```

`can` trả về false khi biểu thức bên trong tạo lỗi, giúp validation trả thông báo do module kiểm soát thay vì dừng bởi lỗi regex hoặc hàm chuyển đổi.

Regex ở đây là quy ước của module; nếu dịch vụ đích có giới hạn tên riêng, phải điều chỉnh theo tài liệu dịch vụ đó.

### 6.4. Kiểm tra CIDR

Có thể dùng `cidrhost` trong `can` để xác nhận chuỗi có thể được diễn giải như một CIDR:

```hcl
variable "vpc_cidr" {
  description = "CIDR block của VPC"
  type        = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr phải là một CIDR IPv4 hoặc IPv6 hợp lệ."
  }
}
```

Đây là kiểm tra định dạng. Nó chưa chứng minh CIDR không trùng với mạng khác, được cloud provider hỗ trợ trong ngữ cảnh cụ thể hoặc đủ subnet cho thiết kế. Các quy tắc đó cần kiểm tra bổ sung.

### 6.5. Validation cho collection

Với set/list, có thể kiểm tra số phần tử hoặc thành viên hợp lệ:

```hcl
variable "availability_zones" {
  description = "Danh sách AZ được phép dùng"
  type        = set(string)

  validation {
    condition     = length(var.availability_zones) >= 2
    error_message = "Cần cung cấp ít nhất hai availability zone."
  }
}

variable "environments" {
  description = "Các môi trường được module hỗ trợ"
  type        = list(string)

  validation {
    condition = alltrue([
      for environment in var.environments :
      contains(["dev", "staging", "prod"], environment)
    ])
    error_message = "Mỗi environment phải là dev, staging hoặc prod."
  }
}
```

`alltrue` trả true khi mọi phần tử đều thỏa điều kiện. Với collection rỗng, `alltrue` trả true; nếu module yêu cầu ít nhất một phần tử, kết hợp thêm kiểm tra `length(...) > 0`.

### 6.6. Validation cho object lồng nhau

Validation có thể kiểm tra từng thuộc tính của object:

```hcl
variable "network" {
  description = "Cấu hình mạng cho module"
  type = object({
    cidr_block = string
    subnets    = map(string)
    enable_nat = optional(bool, false)
    tags       = optional(map(string), {})
  })

  validation {
    condition     = can(cidrhost(var.network.cidr_block, 0))
    error_message = "network.cidr_block phải là CIDR hợp lệ."
  }

  validation {
    condition = alltrue([
      for cidr in values(var.network.subnets) :
      can(cidrhost(cidr, 0))
    ])
    error_message = "Mỗi giá trị trong network.subnets phải là CIDR hợp lệ."
  }
}
```

Khi validation có nhiều điều kiện độc lập, tách thành các block để thông báo lỗi dễ hiểu. Nếu dùng một biểu thức quá dài, người gọi khó biết trường nào cần sửa.

### 6.7. Kiểm tra tập giá trị và key

Ví dụ kiểm tra danh sách tier được hỗ trợ:

```hcl
variable "tier" {
  description = "Tier triển khai"
  type        = string

  validation {
    condition     = contains(["standard", "performance"], var.tier)
    error_message = "tier phải là standard hoặc performance."
  }
}
```

Với map, có thể kiểm tra key bắt buộc bằng `contains(keys(var.settings), "retention_days")`. Nếu thuộc tính nên có mặt và có kiểu cố định, object type thường phù hợp hơn map.

### 6.8. Kiểm tra input liên quan với nhau

Khi nhiều giá trị có quan hệ, cân nhắc gom chúng vào cùng một object để validation có thể kiểm tra toàn bộ quy tắc trong một biến. Ví dụ `min_size` và `max_size` nên nằm trong cùng object nếu module luôn cần kiểm tra min không vượt max.

```hcl
variable "scaling" {
  description = "Giới hạn số instance của ứng dụng"
  type = object({
    min_size = number
    max_size = number
  })

  validation {
    condition = (
      var.scaling.min_size >= 0 &&
      var.scaling.max_size >= var.scaling.min_size &&
      var.scaling.max_size <= 100
    )
    error_message = "scaling cần thỏa 0 <= min_size <= max_size <= 100."
  }
}
```

Gom các trường liên quan không chỉ để viết validation; nó còn thể hiện rằng caller đang cung cấp một cấu hình logic thống nhất.

## 7. Phân biệt validation với precondition và postcondition

Variable validation kiểm tra dữ liệu caller truyền vào module. Có những điều kiện chỉ có thể kiểm tra sau khi Terraform đã tính toán resource hoặc đọc dữ liệu từ provider.

### 7.1. Preconditions

Precondition kiểm tra điều kiện trước khi Terraform thực hiện hành động liên quan đến resource hoặc output. Ví dụ:

```hcl
variable "environment" {
  type = string
}

variable "enable_flow_logs" {
  type    = bool
  default = false
}

variable "vpc_id" {
  type = string
}

variable "subnet_cidr" {
  type = string
}

resource "aws_subnet" "application" {
  vpc_id     = var.vpc_id
  cidr_block = var.subnet_cidr

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.enable_flow_logs
      error_message = "Môi trường prod phải bật VPC flow logs."
    }
  }
}
```

Điều kiện này phụ thuộc ngữ cảnh resource và chính sách triển khai. Nếu chỉ kiểm tra định dạng một input độc lập, variable validation là vị trí dễ hiểu hơn.

### 7.2. Postconditions

Postcondition kiểm tra thuộc tính sau khi resource được đọc hoặc tạo. Ví dụ:

```hcl
variable "bucket_name" {
  type = string
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  lifecycle {
    postcondition {
      condition     = self.arn != ""
      error_message = "Bucket phải có ARN sau khi được provider đọc hoặc tạo."
    }
  }
}
```

Postcondition phù hợp khi module cần bảo đảm kết quả resource thỏa một điều kiện sau khi provider trả dữ liệu. Nó không thay thế validation cho input sai định dạng.

## 8. Sensitive values và dữ liệu đầu vào bí mật

### 8.1. Đánh dấu input nhạy cảm

Khi variable chứa password, token hoặc private key, đánh dấu `sensitive = true`:

```hcl
variable "database_password" {
  description = "Mật khẩu database do secret manager cấp"
  type        = string
  sensitive   = true
}
```

Tính nhạy cảm truyền theo biểu thức sử dụng giá trị đó và giúp Terraform che giá trị trong nhiều output CLI/UI. Tuy nhiên, `sensitive` không xóa giá trị khỏi state, plan file hoặc log do công cụ khác ghi lại. Phải bảo vệ backend, plan artifact và quyền truy cập CI.

### 8.2. Không dùng output để công bố secret

Không tạo output password hoặc token chỉ để tiện truy cập từ module khác. Nếu thực sự cần truyền dữ liệu nhạy cảm qua output, phải đánh dấu output `sensitive = true` và bảo vệ state nơi output được lưu.

```hcl
output "database_endpoint" {
  description = "Endpoint kết nối database"
  value       = aws_db_instance.main.address
}

output "database_password" {
  description = "Mật khẩu database"
  value       = var.database_password
  sensitive   = true
}
```

Trong thiết kế tốt, module thường xuất endpoint hoặc identifier cần thiết; secret được lấy từ secret manager bởi ứng dụng hoặc pipeline có quyền phù hợp.

### 8.3. Không đặt secret trong default hoặc ví dụ

Không gán password thật vào `default`, `.tfvars` được commit, ví dụ README hoặc test fixture công khai. Hướng dẫn caller lấy secret từ nguồn bảo mật và truyền qua biến môi trường, secret manager hoặc cơ chế CI được kiểm soát.

## 9. Thiết kế outputs như một hợp đồng ổn định

### 9.1. Chỉ xuất dữ liệu caller cần

Output nên trả về identifier hoặc thuộc tính có ý nghĩa ổn định:

```hcl
output "vpc_id" {
  description = "ID VPC do module mạng quản lý"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Map ID subnet riêng theo tên logic"
  value = {
    for name, subnet in aws_subnet.private :
    name => subnet.id
  }
}
```

Map theo tên logic thường hữu ích hơn list theo vị trí nếu caller cần nối subnet cụ thể. Output ổn định giúp module triển khai nội bộ thay đổi mà consumer ít phải sửa.

### 9.2. Mô tả output rõ ràng

Mỗi output công khai nên có description giải thích:

- Giá trị đại diện cho điều gì.
- Đơn vị hoặc định dạng nếu cần.
- Key của map/list có ý nghĩa gì.
- Caller nên dùng nó trong tình huống nào.

Không đặt tên output chung chung như `result`, `value` hoặc `data` nếu có thể dùng tên miền cụ thể như `vpc_id`, `database_endpoint` hoặc `private_subnet_ids`.

### 9.3. Tránh xuất resource object nội bộ

Xuất toàn bộ resource object có thể làm consumer phụ thuộc vào nhiều thuộc tính triển khai và schema provider. Khi provider thay đổi hoặc module refactor, interface của caller cũng có thể bị ảnh hưởng.

Ưu tiên xuất các thuộc tính module cam kết duy trì, ví dụ ID, ARN, hostname, subnet ID hoặc map có schema đã được tài liệu hóa. Chỉ xuất object phức tạp nếu cấu trúc đó thật sự là hợp đồng cần thiết.

### 9.4. Output nhạy cảm và ephemeral

Output chứa secret cần được đánh dấu `sensitive = true`. Từ Terraform 1.10, ephemeral input variables và ephemeral outputs trong child module có thể dùng cho các luồng dữ liệu tạm thời cần tránh ghi vào state/plan. Ephemeral values chỉ được phép đi qua những ngữ cảnh Terraform hỗ trợ; module phải khai báo `required_version` phù hợp và tuân thủ các ràng buộc của provider. Không coi `sensitive` và `ephemeral` là tương đương: sensitive che hiển thị, còn ephemeral được thiết kế để không lưu giá trị trong state/plan ở các luồng được hỗ trợ.

Chỉ dùng ephemeral khi toàn bộ chuỗi sử dụng giá trị thỏa điều kiện ephemeral của Terraform và provider. Nếu module chưa cần luồng dữ liệu này, dùng secret manager và quyền truy cập tối thiểu là cách tổ chức đơn giản hơn.

## 10. Thiết kế interface dễ sử dụng và dễ nâng cấp

### 10.1. Đặt tên theo domain

Tên variable nên mô tả mục đích thay vì cách triển khai nội bộ:

| Tên khó hiểu | Tên rõ nghĩa hơn |
|---|---|
| `value` | `vpc_cidr_block` |
| `type` | `instance_type` hoặc `database_engine` |
| `flag` | `enable_monitoring` |
| `items` | `private_subnet_cidrs` |
| `config` | `application_scaling` nếu đúng phạm vi |

Tránh tên quá dài hoặc lặp tên module trong mọi biến. Tên nên rõ khi caller sử dụng trong HCL.

### 10.2. Giảm số input phải truyền

Không yêu cầu caller truyền những giá trị module có thể xác định an toàn từ provider, resource hoặc một input cấp cao hơn. Tuy nhiên, không ẩn những quyết định có ảnh hưởng lớn như region, public exposure, encryption, backup hoặc retention trong các default khó nhận biết.

### 10.3. Chọn default an toàn

Default nên:

- Có ý nghĩa rõ và phù hợp với trường hợp phổ biến.
- Không mở rộng quyền truy cập hoặc bề mặt tấn công ngoài dự kiến.
- Không gây chi phí lớn mà caller không nhận ra.
- Có thể được ghi rõ trong README.
- Được kiểm tra khi nâng phiên bản module.

Với thuộc tính quan trọng, yêu cầu caller truyền tường minh có thể an toàn hơn việc chọn một default chung.

### 10.4. Tách input theo trách nhiệm

Không tạo một object khổng lồ chứa tên ứng dụng, networking, database, monitoring, IAM và backup nếu các nhóm cấu hình có vòng đời độc lập. Có thể tách thành object nhỏ:

```hcl
variable "network" {
  type = object({
    vpc_id     = string
    subnet_ids = set(string)
  })
}

variable "compute" {
  type = object({
    instance_type = string
    min_size      = number
    max_size      = number
  })
}

variable "monitoring" {
  type = object({
    enabled = bool
    log_days = number
  })
}
```

Caller có thể đọc cấu hình theo từng mối quan tâm và module có thể phát triển từng phần với contract rõ hơn.

## 11. Ví dụ tổng hợp: module application có interface rõ ràng

### 11.1. Định nghĩa input

```hcl
variable "application" {
  description = "Thông tin và cấu hình cơ bản của ứng dụng"
  type = object({
    name          = string
    environment   = string
    instance_type = optional(string, "t3.small")
    tags          = optional(map(string), {})
  })

  validation {
    condition = (
      length(var.application.name) >= 3 &&
      can(regex("^[a-z][a-z0-9-]*$", var.application.name))
    )
    error_message = "application.name phải bắt đầu bằng chữ thường và chỉ gồm chữ thường, số hoặc dấu gạch ngang."
  }

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.application.environment
    )
    error_message = "application.environment phải là dev, staging hoặc prod."
  }

}

variable "subnet_ids" {
  description = "Các subnet ID dành cho ứng dụng"
  type        = set(string)

  validation {
    condition     = length(var.subnet_ids) >= 2
    error_message = "Cần cung cấp ít nhất hai subnet ID."
  }
}

variable "ami_id" {
  description = "AMI ID đã được kiểm thử cho ứng dụng"
  type        = string
  nullable    = false
}
```

Ví dụ này gom cấu hình ứng dụng vào object, đặt default cho các thuộc tính tùy chọn và kiểm tra tên cùng environment. `subnet_ids` dùng set vì module chỉ cần tập subnet duy nhất, không phụ thuộc thứ tự.

### 11.2. Dùng input trong resource

```hcl
locals {
  common_tags = merge(
    var.application.tags,
    {
      Name        = var.application.name
      Environment = var.application.environment
      ManagedBy   = "Terraform"
    }
  )
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.application.instance_type
  subnet_id     = sort(tolist(var.subnet_ids))[0]

  tags = local.common_tags
}
```

Ví dụ chọn subnet đầu tiên sau khi sort để minh họa chuyển set thành thứ tự xác định. Trong module thực tế, nếu cần triển khai nhiều instance trên nhiều subnet, hãy dùng map/for_each hoặc cơ chế phân phối rõ ràng thay vì phụ thuộc vào phần tử đầu tiên.

### 11.3. Công bố outputs

```hcl
output "instance_id" {
  description = "ID của instance ứng dụng"
  value       = aws_instance.app.id
}

output "private_ip" {
  description = "Địa chỉ IP riêng của instance ứng dụng"
  value       = aws_instance.app.private_ip
}

output "application_name" {
  description = "Tên ứng dụng được truyền vào module"
  value       = var.application.name
}
```

Caller có thể dùng các output này mà không cần biết module đặt resource label nội bộ như thế nào.

### 11.4. Gọi module từ root module

```hcl
module "orders_application" {
  source = "./modules/application"

  application = {
    name        = "orders-api"
    environment = "staging"
    tags = {
      Team = "commerce"
    }
  }

  subnet_ids = [
    "subnet-0123456789abcdef0",
    "subnet-0abcdef1234567890",
  ]

  ami_id = var.approved_ami_id
}

output "orders_instance_id" {
  value = module.orders_application.instance_id
}
```

Root module chỉ cần cung cấp input theo contract và sử dụng output công khai. Nó không cần biết module đặt tên resource nội bộ ra sao.

## 12. Tương thích khi thay đổi interface

### 12.1. Thêm input bắt buộc là thay đổi phá vỡ

Khi thêm variable không có default, mọi caller hiện tại phải cập nhật để truyền giá trị. Đây thường là breaking change đối với module đã phát hành.

Nếu có lựa chọn an toàn, có thể thêm input tùy chọn với default phù hợp. Tuy nhiên, không đặt default giả chỉ để tránh cập nhật caller nếu giá trị đó làm thay đổi bảo mật hoặc hành vi triển khai.

### 12.2. Đổi tên hoặc xóa input

Đổi tên variable hoặc bỏ một thuộc tính object có thể làm cấu hình caller không còn hợp lệ. Trước khi thay đổi:

1. Tìm các caller đang dùng interface cũ.
2. Xác định có thể giữ alias/tương thích trong một giai đoạn hay không.
3. Cập nhật ví dụ và README.
4. Phát hành version mới theo chính sách semantic versioning của module.
5. Ghi rõ migration path cho caller.

### 12.3. Thay đổi kiểu dữ liệu

Đổi `list(string)` thành `set(string)` có thể làm mất ý nghĩa thứ tự. Đổi `map(string)` thành object cố định có thể khiến caller không còn truyền được key tùy ý. Đổi `number` thành `string` có thể làm các biểu thức và resource argument thay đổi.

Không dựa vào việc Terraform tự chuyển đổi kiểu để xem thay đổi là tương thích. Chuyển đổi tự động có giới hạn và một số chuyển đổi có thể mất thông tin hoặc làm thay đổi ý nghĩa.

### 12.4. Thay đổi default cũng có thể thay đổi hạ tầng

Đổi default `instance_type`, `retention_days` hoặc `enable_public_access` có thể làm nhiều caller nhận giá trị mới dù họ không sửa cấu hình. Plan của từng consumer có thể tạo update hoặc replacement.

Xem thay đổi default như một thay đổi hành vi công khai. Đọc plan của các caller đại diện, ghi migration note và phát hành version phù hợp.

### 12.5. Quản lý phiên bản module

Có thể dùng semantic versioning làm quy ước:

| Loại thay đổi | Phiên bản thường áp dụng |
|---|---|
| Sửa lỗi không phá vỡ contract | Patch |
| Thêm input/output tương thích hoặc tính năng mới | Minor |
| Đổi kiểu, xóa input/output hoặc thay đổi hành vi phá vỡ | Major |

SemVer là chính sách phát hành; nó không tự bảo đảm module tương thích. Cần test, tài liệu và review consumer trước khi nâng version.

## 13. Tài liệu hóa interface

README của module nên mô tả:

- Mục đích module và phạm vi tài nguyên được quản lý.
- Yêu cầu phiên bản Terraform và provider.
- Bảng input: tên, kiểu, bắt buộc/tùy chọn, default và mô tả.
- Quy tắc validation và giá trị hợp lệ.
- Bảng outputs và cách sử dụng.
- Ví dụ gọi module hoàn chỉnh.
- Các quyết định mặc định có ảnh hưởng đến chi phí, bảo mật hoặc availability.
- Những thay đổi interface cần migration.

Ví dụ bảng input:

| Input | Kiểu | Bắt buộc | Default | Mô tả |
|---|---|---|---|---|
| `application.name` | `string` | Có | — | Tên ứng dụng |
| `application.environment` | `string` | Có | — | dev, staging hoặc prod |
| `application.instance_type` | `string` | Không | `t3.small` | Loại instance |
| `subnet_ids` | `set(string)` | Có | — | Tập subnet ID |
| `ami_id` | `string` | Có | — | AMI đã được kiểm thử |

README cần đồng bộ với code. Khi thêm hoặc đổi validation/default, cập nhật tài liệu trong cùng pull request.

## 14. Kiểm thử interface module

### 14.1. Kiểm tra cấu hình

Các bước cơ bản:

```bash
terraform fmt -check
terraform init -backend=false
terraform validate
```

`validate` kiểm tra cú pháp, type constraints và nhiều tham chiếu tĩnh. Nó không chứng minh mọi input runtime đều thỏa validation hoặc provider API chấp nhận cấu hình thực tế.

### 14.2. Kiểm thử input hợp lệ và không hợp lệ

Với từng validation rule, chuẩn bị ít nhất một trường hợp hợp lệ và một trường hợp không hợp lệ. Ví dụ:

| Trường hợp | Input | Kết quả mong đợi |
|---|---|---|
| Environment hợp lệ | `staging` | Chấp nhận |
| Environment không hỗ trợ | `qa` | Validation báo lỗi rõ |
| Instance count hợp lệ | `3` | Chấp nhận |
| Instance count bằng 0 | `0` | Validation báo lỗi |
| CIDR hợp lệ | `10.20.0.0/16` | Chấp nhận |
| CIDR sai định dạng | `10.20.0.999/16` | Validation báo lỗi |

### 14.3. Native Terraform tests

Từ Terraform 1.6, có thể dùng native test framework với file `.tftest.hcl` để kiểm tra module. Test có thể cung cấp input, chạy plan/apply theo cấu hình test và kiểm tra output hoặc điều kiện.

Ví dụ minh họa kiểm tra output qua run block:

```hcl
test {
  name = "application-name-is-preserved"

  run "valid_application" {
    command = plan

    variables {
      application = {
        name        = "orders-api"
        environment = "staging"
      }
      subnet_ids = [
        "subnet-0123456789abcdef0",
        "subnet-0abcdef1234567890",
      ]
      ami_id = "ami-0123456789abcdef0"
    }

    assert {
      condition     = output.application_name == "orders-api"
      error_message = "Module phải giữ nguyên tên ứng dụng đã truyền."
    }
  }
}
```

Đây là ví dụ cấu trúc; test thực tế cần khớp resource/provider và input của module. Có thể dùng mock provider hoặc fixture phù hợp để tránh tạo hạ tầng thật trong test.

### 14.4. Test contract qua nhiều caller

Với module dùng chung, kiểm tra các caller đại diện:

- Caller chỉ truyền các input bắt buộc.
- Caller dùng default cho thuộc tính tùy chọn.
- Caller truyền đầy đủ cấu hình nâng cao.
- Caller truyền giá trị sai và nhận lỗi validation mong muốn.
- Caller sử dụng outputs công khai mà không tham chiếu resource nội bộ.

Đây là cách phát hiện thay đổi interface có thể phá vỡ consumer trước khi phát hành module.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng `any` cho mọi input | Caller không biết cấu trúc và lỗi xuất hiện muộn | Khai báo primitive, collection hoặc object type cụ thể |
| Dùng list khi cần key ổn định | Resource address phụ thuộc vị trí | Dùng map/for_each với key có ý nghĩa |
| Dùng object quá lớn | Các cấu hình không liên quan bị ghép chung | Tách object theo trách nhiệm |
| Không đặt description | Người dùng khó hiểu mục đích input/output | Viết mô tả và ví dụ rõ ràng |
| Dùng default không an toàn | Có thể mở public access hoặc tạo chi phí bất ngờ | Chọn default bảo thủ hoặc yêu cầu caller truyền rõ |
| Không validate input | Lỗi chỉ xuất hiện khi provider gọi API | Kiểm tra định dạng và miền giá trị tại variable |
| Validation có thông báo chung chung | Caller không biết cách sửa | Nêu trường, miền và giá trị hợp lệ trong error message |
| Nhầm null với chuỗi rỗng | Provider hoặc biểu thức xử lý khác dự kiến | Định nghĩa rõ semantics và nullable behavior |
| Xuất toàn bộ resource object | Caller phụ thuộc vào chi tiết provider | Chỉ công bố output ổn định cần thiết |
| Đổi default mà không kiểm tra caller | Consumer có thể tạo update/replacement ngoài dự kiến | Review plan và phát hành migration note |
| Đánh dấu sensitive nhưng commit secret | Secret vẫn lộ trong Git hoặc state | Dùng secret manager và bảo vệ backend/artifact |

## 16. Quy trình thiết kế interface mới

1. Xác định caller là ai và họ cần quyết định điều gì.
2. Liệt kê input bắt buộc, input tùy chọn và output cần công bố.
3. Chọn kiểu dữ liệu cụ thể phù hợp với hình dạng và semantics của dữ liệu.
4. Gom các trường có quan hệ vào object; dùng map khi caller cần key mở rộng.
5. Đặt default chỉ cho giá trị an toàn và có ý nghĩa.
6. Xác định semantics của null, empty và nullable.
7. Viết validation cho format, miền giá trị, tập lựa chọn và cấu trúc.
8. Dùng precondition/postcondition cho điều kiện phụ thuộc resource hoặc kết quả provider.
9. Đánh dấu dữ liệu nhạy cảm và tránh xuất secret không cần thiết.
10. Thiết kế outputs ổn định, có mô tả và không lộ chi tiết nội bộ.
11. Viết README, ví dụ và test cho cả input hợp lệ lẫn không hợp lệ.
12. Review ảnh hưởng tương thích trước khi phát hành module version mới.

## 17. Checklist review

- [ ] Mỗi input công khai có `description` và `type` cụ thể.
- [ ] Không dùng `any` nếu dữ liệu có cấu trúc đã biết.
- [ ] List, set và map được chọn theo đúng semantics của dữ liệu.
- [ ] Object type có tên thuộc tính rõ ràng và chia theo trách nhiệm.
- [ ] Optional attributes có default khi module cần giá trị ổn định.
- [ ] Default không tạo rủi ro bảo mật hoặc chi phí bất ngờ.
- [ ] `null`, empty và `nullable` có hành vi được xác định.
- [ ] Validation bao phủ format, range và tập giá trị quan trọng.
- [ ] Error message chỉ rõ input sai và cách sửa.
- [ ] Điều kiện phụ thuộc resource được đặt ở precondition/postcondition phù hợp.
- [ ] Secret được đánh dấu và lưu trữ qua cơ chế bảo mật.
- [ ] Outputs chỉ công bố các giá trị caller thực sự cần.
- [ ] Output nhạy cảm được đánh dấu `sensitive`.
- [ ] README mô tả input, default, validation, output và ví dụ.
- [ ] Có test cho input hợp lệ, không hợp lệ và default behavior.
- [ ] Thay đổi interface đã được đánh giá về backward compatibility.

## 18. Câu hỏi tự đánh giá

1. Khi nào nên dùng `list`, `set` hoặc `map` cho input module?
2. `object` khác `map` như thế nào trong việc mô tả cấu trúc dữ liệu?
3. Vì sao `any` không nên là lựa chọn mặc định cho mọi variable?
4. `optional(string)` khác `optional(string, "default")` như thế nào?
5. `nullable = false` áp dụng ở phạm vi nào?
6. Validation block cần có hai thành phần nào?
7. Khi nào dùng `can(regex(...))` hoặc `alltrue(...)`?
8. Khác biệt giữa variable validation và resource precondition/postcondition là gì?
9. Vì sao `sensitive = true` không thay thế cơ chế bảo vệ state?
10. Vì sao output nên công bố ID hoặc endpoint ổn định thay vì toàn bộ resource object?
11. Thay đổi default hoặc kiểu dữ liệu có thể ảnh hưởng caller như thế nào?
12. Cần kiểm thử những trường hợp nào trước khi phát hành module?

Người học sẵn sàng thiết kế module khi có thể mô tả input bằng type constraint rõ ràng, xác định default và null có chủ đích, viết validation có thông báo hữu ích, và công bố outputs ổn định để caller sử dụng mà không phụ thuộc vào chi tiết triển khai bên trong.
