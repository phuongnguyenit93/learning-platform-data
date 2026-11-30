# Áp dụng validation để phát hiện giá trị đầu vào không hợp lệ

Biến đầu vào (input variable) là giao diện để người sử dụng cung cấp dữ liệu cho một cấu hình hoặc module Terraform. Thay vì ghi cố định tên môi trường, vùng triển khai, kích thước máy chủ hay danh sách thẻ vào resource, người viết module khai báo biến và sử dụng giá trị qua biểu thức `var.<tên>`. Cách tổ chức này giúp cùng một cấu hình có thể triển khai ở nhiều môi trường, đồng thời làm rõ dữ liệu nào người gọi phải cung cấp và dữ liệu nào được module đặt mặc định.

Trong quản lý hạ tầng bằng Terraform và HCL, thiết kế biến cần đi cùng kiểu dữ liệu, mô tả, giá trị mặc định và điều kiện hợp lệ. Một giao diện biến tốt giúp phát hiện đầu vào sai sớm, giới hạn những cấu hình không mong muốn và làm cho plan dễ review trước khi thay đổi hạ tầng.

## 1. Khai báo input variable

Một biến đầu vào được khai báo bằng block `variable`:

```hcl
variable "environment" {
  type        = string
  description = "Môi trường triển khai ứng dụng"
  default     = "development"
}
```

Tên biến là `environment`; trong phần còn lại của cấu hình, giá trị được truy cập bằng `var.environment`. Block `variable` có thể nằm trong bất kỳ file `.tf` nào thuộc cùng module. Tách khai báo vào `variables.tf` là quy ước tổ chức phổ biến, giúp người đọc tìm giao diện đầu vào nhanh hơn; Terraform không yêu cầu file phải có tên đó.

Các thuộc tính thường dùng trong block biến:

| Thuộc tính | Mục đích |
|---|---|
| `type` | Ràng buộc kiểu dữ liệu của giá trị đầu vào |
| `description` | Giải thích ý nghĩa, đơn vị, định dạng và phạm vi giá trị |
| `default` | Giá trị dùng khi người gọi không cung cấp biến |
| `validation` | Đặt điều kiện kiểm tra giá trị |
| `sensitive` | Đánh dấu giá trị nhạy cảm để hạn chế hiển thị thông thường |
| `nullable` | Quy định biến có chấp nhận giá trị `null` hay không |

`description` nên đủ cụ thể để người gọi biết cần truyền gì. Với giá trị số, hãy ghi đơn vị; với chuỗi, hãy mô tả định dạng; với danh sách, hãy nói rõ thứ tự có ý nghĩa hay không. Tên biến nên theo quy ước nhất quán, thường dùng `snake_case`.

## 2. Biến bắt buộc và giá trị mặc định

Nếu một biến không khai báo `default`, người gọi module phải cung cấp giá trị. Đây là cách phù hợp cho những thông tin thiết yếu mà module không thể tự quyết định an toàn, chẳng hạn ID ảnh máy, tên dự án hoặc dải mạng cần triển khai.

```hcl
variable "image_id" {
  type        = string
  description = "ID image dùng để tạo máy chủ"
}
```

Nếu không có giá trị cho `image_id`, Terraform sẽ báo thiếu biến khi cần đánh giá cấu hình. Biến có `default` cho phép người gọi bỏ qua đầu vào đó:

```hcl
variable "instance_type" {
  type        = string
  description = "Loại máy chủ mặc định cho môi trường development"
  default     = "t3.micro"
}
```

Khi người gọi không cung cấp `instance_type`, Terraform dùng `t3.micro`. Nếu người gọi truyền giá trị khác, giá trị được cung cấp sẽ thay thế mặc định. `default` trong variable block là giá trị đầu vào do người viết module chọn; nó khác với mặc định của một đối số trong schema provider hoặc hành vi mặc định của dịch vụ đích.

Giá trị `default` phải được xác định tĩnh trong khai báo biến. Không dùng biến khác, resource hoặc output để tính giá trị mặc định. Nếu một giá trị phụ thuộc vào đầu vào khác, hãy tính nó bằng `locals`:

```hcl
variable "project_name" {
  type = string
}

locals {
  resource_prefix = "${var.project_name}-app"
}
```

Một mặc định tốt nên an toàn, dễ hiểu và phù hợp với trường hợp phổ biến. Không đặt mặc định cho thông tin nhạy cảm hoặc giá trị phụ thuộc môi trường nếu việc tự chọn có thể tạo tài nguyên sai tài khoản, sai vùng hay sai cấu hình bảo mật.

## 3. Các kiểu dữ liệu cơ bản

Terraform dùng kiểu dữ liệu để kiểm tra và chuyển đổi đầu vào trước khi biểu thức sử dụng chúng. Các kiểu cơ bản gồm:

| Kiểu | Mô tả | Ví dụ |
|---|---|---|
| `string` | Chuỗi ký tự | `"production"` |
| `number` | Số nguyên hoặc số thực | `3`, `0.75` |
| `bool` | Giá trị logic | `true`, `false` |

Ví dụ khai báo:

```hcl
variable "region" {
  type        = string
  description = "AWS region triển khai"
}

variable "replica_count" {
  type        = number
  description = "Số lượng bản sao cần tạo"
  default     = 2
}

variable "enable_monitoring" {
  type        = bool
  description = "Có bật giám sát nâng cao hay không"
  default     = true
}
```

Kiểu dữ liệu giúp Terraform phát hiện trường hợp truyền nhầm, chẳng hạn đưa chuỗi vào biến số hoặc truyền một object vào biến boolean. Terraform có thể thực hiện một số chuyển đổi kiểu tương thích, ví dụ chuyển một giá trị số thành chuỗi trong ngữ cảnh phù hợp; tuy nhiên, không nên dựa vào chuyển đổi ngầm để thay thế việc khai báo đúng kiểu và kiểm tra dữ liệu.

## 4. Kiểu collection: list, set và map

Collection chứa nhiều phần tử. Kiểu phần tử được đặt trong ngoặc của type constraint:

```hcl
variable "availability_zones" {
  type        = list(string)
  description = "Danh sách Availability Zone theo thứ tự ưu tiên"
}

variable "allowed_ports" {
  type        = set(number)
  description = "Tập các cổng mạng được phép"
  default     = [80, 443]
}

variable "common_tags" {
  type        = map(string)
  description = "Các thẻ key-value dùng chung"
  default     = {}
}
```

Ba kiểu thường dùng có đặc điểm khác nhau:

| Kiểu | Đặc điểm | Dùng khi |
|---|---|---|
| `list(T)` | Có thứ tự, cho phép phần tử trùng lặp | Thứ tự phần tử có ý nghĩa hoặc cần truy cập theo chỉ số |
| `set(T)` | Không có thứ tự ổn định và loại bỏ phần tử trùng lặp | Chỉ cần tập giá trị duy nhất |
| `map(T)` | Ánh xạ khóa chuỗi tới các giá trị cùng kiểu | Cần tra cứu theo tên, chẳng hạn tags hoặc cấu hình theo vùng |

Có thể truy cập phần tử list bằng chỉ số, ví dụ `var.availability_zones[0]`; map được truy cập bằng khóa, ví dụ `var.common_tags["Owner"]`. Không nên dựa vào thứ tự hiển thị của set. Nếu thứ tự triển khai quan trọng, hãy chọn list.

Khi cung cấp giá trị collection, tất cả phần tử cần phù hợp với kiểu `T`. Ví dụ `list(string)` là danh sách các chuỗi; `map(number)` là ánh xạ các khóa chuỗi tới giá trị số.

## 5. Kiểu cấu trúc: object và tuple

Kiểu cấu trúc mô tả các trường hoặc vị trí có kiểu khác nhau. `object` xác định tên thuộc tính và kiểu tương ứng; `tuple` xác định kiểu của từng phần tử theo vị trí.

Ví dụ object mô tả cấu hình máy chủ:

```hcl
variable "server" {
  type = object({
    name          = string
    instance_type = string
    disk_size_gb  = number
    monitoring    = bool
  })

  description = "Cấu hình máy chủ ứng dụng"
}
```

Giá trị truyền vào phải có các thuộc tính được khai báo và các giá trị tương thích kiểu:

```hcl
server = {
  name          = "api-dev"
  instance_type = "t3.small"
  disk_size_gb  = 40
  monitoring    = true
}
```

Sau đó cấu hình có thể tham chiếu `var.server.name`, `var.server.disk_size_gb` hoặc thuộc tính khác. Object phù hợp khi các giá trị có tên và ý nghĩa riêng, giúp lời gọi module tự mô tả.

Tuple phù hợp với cấu trúc cố định theo vị trí:

```hcl
variable "health_check" {
  type        = tuple([string, number, bool])
  description = "Đường dẫn, chu kỳ kiểm tra và cờ bật kiểm tra"
  default     = ["/health", 30, true]
}
```

Trong tuple trên, phần tử thứ nhất là string, phần tử thứ hai là number và phần tử thứ ba là bool. Khi đọc, có thể dùng `var.health_check[0]`, `var.health_check[1]` và `var.health_check[2]`. Vì ý nghĩa phụ thuộc vị trí, tuple thường kém dễ đọc hơn object khi có nhiều trường.

Object type cũng hỗ trợ thuộc tính tùy chọn bằng `optional()` trong các phiên bản Terraform hỗ trợ tính năng này. Ví dụ:

```hcl
variable "service" {
  type = object({
    name        = string
    port        = optional(number, 8080)
    annotations = optional(map(string), {})
  })
}
```

Ở đây `name` là bắt buộc; `port` và `annotations` có thể được bỏ qua và nhận giá trị mặc định. Cần đặt ràng buộc phiên bản Terraform tương ứng trong `required_version` nếu module sử dụng tính năng này.

## 6. Kiểu `any` và lựa chọn type constraint

`any` là một placeholder trong type constraint để Terraform suy ra kiểu phù hợp từ giá trị thực tế. Nó không phải một kiểu dữ liệu động mà người viết nên dùng cho mọi biến. `any` có thể hữu ích khi module chỉ chuyển tiếp một giá trị tới một nơi chấp nhận cấu trúc linh hoạt mà không cần đọc hoặc biến đổi các phần tử bên trong.

Ví dụ:

```hcl
variable "document" {
  type        = any
  description = "Dữ liệu cấu hình được chuyển tiếp nguyên dạng"
}

output "encoded_document" {
  value = jsonencode(var.document)
}
```

Nếu module cần truy cập `var.document.name`, kiểm tra các thuộc tính hoặc áp dụng logic theo từng trường, nên khai báo `object({...})` với kiểu cụ thể. Kiểu rõ ràng giúp Terraform báo lỗi sớm và giúp người gọi hiểu giao diện cần truyền.

Khi lựa chọn kiểu, hãy tự hỏi module cần biết điều gì về dữ liệu. Nếu chỉ cần một chuỗi thì dùng `string`; nếu cần tập khóa và giá trị thì dùng `map(T)`; nếu cần một cấu trúc có các trường xác định thì dùng `object`; chỉ dùng `any` khi thật sự cần tính linh hoạt đó.

## 7. Cung cấp biến cho root module và child module

Root module là module tại thư mục nơi người vận hành chạy Terraform. Giá trị đầu vào của root module có thể được cung cấp qua file biến, tham số dòng lệnh, biến môi trường hoặc cơ chế của pipeline. Ví dụ file `terraform.tfvars`:

```hcl
region      = "ap-southeast-1"
environment = "development"
replica_count = 2
```

Một file biến có thể được truyền rõ ràng bằng `-var-file`:

```bash
terraform plan -var-file="development.tfvars"
```

Biến môi trường theo quy ước `TF_VAR_<tên_biến>` cũng có thể cấp giá trị, ví dụ `TF_VAR_region`. Không nên ghi secret trực tiếp trong file biến được commit hoặc trong lệnh có thể lưu vào lịch sử shell.

Với child module, root module truyền giá trị qua các đối số của block `module`:

```hcl
module "application" {
  source = "./modules/application"

  name        = var.application_name
  region      = var.region
  environment = var.environment
}
```

Các tên `name`, `region` và `environment` phải khớp với biến mà child module khai báo. Biến trong child module không tự động kế thừa biến cùng tên từ root module; root module phải truyền giá trị rõ ràng. Điều này tạo ra giao diện module có thể đọc, kiểm thử và tái sử dụng độc lập.

## 8. Kiểm tra giá trị bằng block `validation`

Khai báo đúng kiểu chưa đủ để bảo đảm giá trị phù hợp với yêu cầu nghiệp vụ. Ví dụ, `string` vẫn có thể là chuỗi rỗng, tên môi trường không hợp lệ hoặc CIDR sai định dạng. Block `validation` đặt điều kiện cho giá trị biến và thông báo lỗi khi điều kiện không đạt.

```hcl
variable "environment" {
  type        = string
  description = "Môi trường triển khai"

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment phải là development, staging hoặc production."
  }
}
```

`condition` phải trả về giá trị boolean. Nếu điều kiện là `false`, Terraform báo lỗi kèm `error_message`. Thông báo nên nêu rõ giá trị mong đợi hoặc cách sửa để người gọi có thể xử lý mà không phải đoán.

### Kiểm tra chuỗi

Có thể kiểm tra chuỗi không rỗng, độ dài và định dạng:

```hcl
variable "project_name" {
  type        = string
  description = "Tên dự án dùng làm tiền tố tài nguyên"

  validation {
    condition     = length(trimspace(var.project_name)) >= 3
    error_message = "project_name phải có ít nhất 3 ký tự không tính khoảng trắng ở hai đầu."
  }

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.project_name))
    error_message = "project_name phải dài 3 đến 20 ký tự, bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}
```

`trimspace()` loại bỏ khoảng trắng ở đầu và cuối trước khi tính độ dài. `regex()` kiểm tra biểu thức chính quy; `can()` biến lỗi đánh giá biểu thức thành kết quả boolean để điều kiện validation có thể báo lỗi thân thiện.

### Kiểm tra số

```hcl
variable "replica_count" {
  type        = number
  description = "Số bản sao của dịch vụ"
  default     = 2

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10
    error_message = "replica_count phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Điều kiện có thể kết hợp nhiều phép so sánh bằng `&&` hoặc `||`. Nếu cần số nguyên, có thể kiểm tra thêm `var.replica_count == floor(var.replica_count)`.

### Kiểm tra collection

```hcl
variable "availability_zones" {
  type        = list(string)
  description = "Các Availability Zone sử dụng cho hệ thống"

  validation {
    condition     = length(var.availability_zones) >= 2
    error_message = "Cần cung cấp ít nhất hai Availability Zone."
  }

  validation {
    condition     = length(var.availability_zones) == length(toset(var.availability_zones))
    error_message = "availability_zones không được chứa phần tử trùng lặp."
  }
}
```

Với `list`, có thể kiểm tra số lượng phần tử, phần tử trùng lặp hoặc tập giá trị được phép. Nếu thứ tự không có ý nghĩa và trùng lặp không được phép, cân nhắc khai báo kiểu `set(string)` ngay từ đầu.

### Kiểm tra định dạng mạng

```hcl
variable "network_cidr" {
  type        = string
  description = "Dải CIDR IPv4 của mạng"

  validation {
    condition     = can(cidrnetmask(var.network_cidr))
    error_message = "network_cidr phải là một dải CIDR IPv4 hợp lệ."
  }
}
```

`cidrnetmask()` chuyển CIDR IPv4 thành subnet mask; `can()` giúp điều kiện trả về `false` khi chuỗi không phải CIDR IPv4 hợp lệ. Kiểm tra cú pháp không thay thế việc xác minh dải mạng có phù hợp với kiến trúc, không chồng lấn với mạng khác và được nền tảng đích hỗ trợ hay không.

## 9. Kết hợp kiểu dữ liệu và validation cho object

Với cấu hình nhiều thuộc tính có quan hệ với nhau, object giúp gom chúng thành một đầu vào có cấu trúc. Validation có thể kiểm tra thuộc tính hoặc quan hệ giữa các trường trong object:

```hcl
variable "service" {
  type = object({
    name        = string
    port        = number
    min_replicas = number
    max_replicas = number
  })

  description = "Cấu hình triển khai dịch vụ"

  validation {
    condition     = var.service.port >= 1 && var.service.port <= 65535
    error_message = "service.port phải nằm trong khoảng cổng TCP/UDP hợp lệ từ 1 đến 65535."
  }

  validation {
    condition     = var.service.min_replicas >= 1 && var.service.max_replicas >= var.service.min_replicas
    error_message = "max_replicas phải lớn hơn hoặc bằng min_replicas và min_replicas phải ít nhất là 1."
  }
}
```

Khi validation chứa nhiều điều kiện, nên tách thành nhiều block nếu chúng kiểm tra các quy tắc độc lập. Cách này giúp thông báo lỗi chỉ rõ vấn đề. Với các biểu thức có thể phát sinh lỗi như truy cập thuộc tính tùy chọn hoặc phân tích chuỗi, dùng `can()` hoặc `try()` phù hợp để tránh lỗi đánh giá ngoài ý muốn.

## 10. Phân biệt validation của biến với các điều kiện khác

Terraform có nhiều cơ chế kiểm tra, mỗi cơ chế gắn với một giai đoạn và đối tượng khác nhau:

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| `variable` `validation` | Giá trị đầu vào của module | Từ chối dữ liệu đầu vào không hợp lệ |
| `precondition` | Resource, data source hoặc output hỗ trợ điều kiện | Kiểm tra giả định trước khi thực hiện hoặc công bố giá trị |
| `postcondition` | Resource hoặc data source hỗ trợ điều kiện | Kiểm tra thuộc tính sau khi đọc hoặc tạo đối tượng |
| `check` block | Điều kiện cần giám sát trong cấu hình | Đánh giá assertion; cảnh báo khi điều kiện không đạt thay vì chặn plan/apply như validation |

Ví dụ, biến `network_cidr` có thể xác minh chuỗi là CIDR hợp lệ. Nhưng nếu subnet phải nằm bên trong một VPC cụ thể, điều kiện đó có thể phụ thuộc vào thuộc tính của resource hoặc data source. Khi đó, precondition có thể phù hợp hơn vì nó kiểm tra quan hệ tại nơi resource được khai báo.

Không nên dùng validation của biến để cố kiểm tra trạng thái bên ngoài mà biến không đại diện. Hãy đặt quy tắc ở lớp có đủ thông tin và có ý nghĩa đúng với thời điểm kiểm tra.

## 11. `sensitive`, `nullable` và dữ liệu đầu vào an toàn

Biến chứa token, mật khẩu hoặc dữ liệu không nên hiển thị công khai có thể được đánh dấu `sensitive = true`:

```hcl
variable "database_password" {
  type        = string
  description = "Mật khẩu tài khoản ứng dụng kết nối database"
  sensitive   = true
}
```

Terraform sẽ hạn chế hiển thị giá trị nhạy cảm trong một số đầu ra CLI và thông báo. Tuy nhiên, `sensitive` không mã hóa giá trị và không tự ngăn giá trị được lưu trong state hoặc plan. Vì vậy, cần bảo vệ backend, file state, plan artifact và log; cấp secret từ secret manager hoặc danh tính workload; không commit bí mật trong `.tfvars`.

Thuộc tính `nullable` kiểm soát biến có chấp nhận `null` hay không. Mặc định biến cho phép `null`. Có thể đặt `nullable = false` để yêu cầu giá trị không-null:

```hcl
variable "deployment_region" {
  type        = string
  description = "Region triển khai, không được để null"
  nullable    = false
}
```

`nullable = false` chỉ ngăn giá trị null; nó không tự ngăn chuỗi rỗng hoặc chuỗi chỉ chứa khoảng trắng. Nếu những giá trị đó không hợp lệ, cần thêm validation như `length(trimspace(var.deployment_region)) > 0`.

Với secret, nên tránh đặt default. Biến bắt buộc giúp người vận hành hoặc pipeline cấp bí mật từ nguồn được kiểm soát. Không in biến nhạy cảm bằng output để tiện debug; nếu cần xác minh, chỉ kiểm tra sự hiện diện hoặc trạng thái đã được che giấu.

## 12. Ví dụ hoàn chỉnh: module triển khai dịch vụ

Ví dụ dưới đây kết hợp biến cơ bản, collection, object, giá trị mặc định và validation. File `variables.tf`:

```hcl
variable "project_name" {
  type        = string
  description = "Tên dự án dùng làm tiền tố tài nguyên"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.project_name))
    error_message = "project_name phải dài 3 đến 20 ký tự, bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}

variable "environment" {
  type        = string
  description = "Môi trường triển khai"

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment phải là development, staging hoặc production."
  }
}

variable "service_config" {
  type = object({
    port         = number
    replica_count = number
    monitoring   = optional(bool, true)
  })

  description = "Cấu hình cổng và số bản sao của dịch vụ"

  validation {
    condition     = var.service_config.port >= 1 && var.service_config.port <= 65535
    error_message = "service_config.port phải nằm trong khoảng từ 1 đến 65535."
  }

  validation {
    condition     = var.service_config.replica_count >= 1 && var.service_config.replica_count <= 10
    error_message = "service_config.replica_count phải nằm trong khoảng từ 1 đến 10."
  }
}

variable "tags" {
  type        = map(string)
  description = "Các thẻ gắn với tài nguyên"
  default     = {}
}
```

File `main.tf` có thể sử dụng các biến như sau:

```hcl
locals {
  service_name = "${var.project_name}-${var.environment}"

  common_tags = merge(var.tags, {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}

output "service_summary" {
  description = "Tóm tắt cấu hình dịch vụ đã chuẩn hóa"
  value = {
    name           = local.service_name
    port           = var.service_config.port
    replica_count  = var.service_config.replica_count
    monitoring     = var.service_config.monitoring
    tags           = local.common_tags
  }
}
```

Một file biến `development.tfvars`:

```hcl
project_name = "catalog"
environment = "development"

service_config = {
  port          = 8080
  replica_count = 2
}

tags = {
  Owner = "platform-team"
}
```

Trong ví dụ, `monitoring` được bỏ qua nên nhận giá trị mặc định `true`; `tags` được cung cấp một phần và được ghép với các thẻ chuẩn trong `locals`. Nếu `replica_count` là `0` hoặc `environment` là `test`, validation sẽ báo lỗi trước khi triển khai. Khi dùng ví dụ trong module thực tế, cần đặt `required_version` tương thích với thuộc tính object `optional()`.

## 13. Kiểm tra và sử dụng biến trong quy trình làm việc

Một quy trình kiểm tra đầu vào cơ bản có thể thực hiện như sau:

```bash
# Chuẩn hóa định dạng HCL
terraform fmt -recursive

# Kiểm tra cú pháp và cấu trúc cấu hình
terraform validate

# Lập kế hoạch với bộ giá trị của môi trường development
terraform plan -var-file="development.tfvars"
```

`terraform validate` kiểm tra tính hợp lệ của cấu hình trong ngữ cảnh đã khởi tạo. Khi giá trị biến được cung cấp, các điều kiện validation được đánh giá khi Terraform có đủ thông tin; một số biểu thức phụ thuộc giá trị chỉ biết sau apply có thể được kiểm tra muộn hơn. `terraform plan` cho thấy giá trị đầu vào tác động ra sao tới resource và giúp review thay đổi trước khi apply.

Khi kiểm thử module, nên có trường hợp hợp lệ và không hợp lệ cho từng quy tắc quan trọng. Kiểm tra giá trị biên như số nhỏ nhất, lớn nhất, chuỗi rỗng, phần tử trùng lặp và cấu trúc object thiếu thuộc tính. Có thể dùng Terraform test hoặc các pipeline kiểm thử module để tự động hóa những trường hợp này; thông báo lỗi cần đủ rõ để người dùng biết cách sửa đầu vào.

## 14. Lỗi thường gặp và cách xử lý

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| No value for required variable | Biến không có default và không được cấp giá trị | Truyền biến qua file biến, CLI, môi trường hoặc lời gọi module |
| Invalid value for input variable | Giá trị không phù hợp kiểu hoặc validation không đạt | Đọc thông báo lỗi, kiểm tra type constraint và điều kiện |
| Incorrect attribute value type | Giá trị collection hoặc object có phần tử sai kiểu | Kiểm tra cấu trúc và kiểu của từng trường, phần tử |
| Giá trị chuỗi rỗng vẫn được chấp nhận | Chỉ khai báo `nullable = false` | Thêm validation kiểm tra `trimspace()` và độ dài |
| Child module thiếu biến | Root module chưa truyền đối số cần thiết | Bổ sung giá trị trong block `module` hoặc khai báo default phù hợp trong child module |
| Biến nhạy cảm xuất hiện trong log/state | Chỉ đánh dấu sensitive nhưng chưa bảo vệ nơi lưu trữ và log | Dùng secret manager, giới hạn quyền và bảo vệ state/plan |
| Validation khó hiểu hoặc báo sai | Điều kiện phức tạp, lỗi hàm chưa được xử lý | Tách quy tắc thành nhiều block và dùng `can()`/`try()` khi phù hợp |

Khi thiết kế giao diện module, hãy chọn kiểu cụ thể nhất có thể, dùng default cho những lựa chọn thực sự có giá trị chuẩn, giữ đầu vào cốt lõi ở trạng thái bắt buộc và viết validation cho quy tắc nghiệp vụ. Mô tả biến phải nói rõ ý nghĩa và giới hạn; secret cần được cấp từ nguồn an toàn; mọi thay đổi đầu vào nên được kiểm tra qua plan. Các thực hành này giúp Terraform triển khai hạ tầng nhất quán và giảm lỗi do cấu hình sai.
