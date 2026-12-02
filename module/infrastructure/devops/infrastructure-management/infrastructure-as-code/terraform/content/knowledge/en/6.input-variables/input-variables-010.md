# Thiết kế giao diện đầu vào dễ hiểu và hạn chế cấu hình khó kiểm soát

Input variable là giao diện mà người dùng root module hoặc module cha sử dụng để truyền dữ liệu vào một cấu hình Terraform. Một giao diện tốt giúp người gọi hiểu cần cung cấp gì, giá trị nào được chấp nhận và phần nào có thể giữ mặc định. Một giao diện thiếu quy ước dễ tạo ra nhiều biến khó hiểu, các giá trị tùy ý và những tổ hợp cấu hình không thể vận hành an toàn.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, input variables kết nối cấu hình HCL với nhu cầu triển khai hạ tầng. Bài học tập trung thiết kế hợp đồng đầu vào rõ ràng: đặt tên có nghĩa, khai báo kiểu cụ thể, chọn default hợp lý, nhóm các thuộc tính liên quan, kiểm tra giới hạn và bảo vệ dữ liệu nhạy cảm. Mục tiêu là để người dùng cấu hình được điều cần thiết mà không phải điều khiển mọi chi tiết nội bộ của module.

## Mục tiêu

Sau bài học, người học có thể:

- Thiết kế tên biến, mô tả và kiểu dữ liệu để người gọi hiểu cách sử dụng.
- Quyết định khi nào cần giá trị mặc định, khi nào phải yêu cầu đầu vào.
- Dùng object để nhóm các thuộc tính có quan hệ và giảm số lượng biến rời rạc.
- Áp dụng `validation`, `nullable` và `sensitive` phù hợp với mục đích.
- Giới hạn các giá trị được phép để tránh cấu hình mơ hồ hoặc khó kiểm soát.
- Kiểm tra giao diện đầu vào bằng `terraform validate`, `terraform plan` và Terraform Console.

## 1. Input variable là hợp đồng của module

Một module Terraform nên công khai những lựa chọn mà người gọi thực sự cần quyết định. Ví dụ, module triển khai một dịch vụ có thể cần tên dịch vụ, môi trường, kích thước triển khai, cấu hình mạng và tags. Người gọi thường không cần tự cung cấp từng thuộc tính cấp thấp của mọi resource nếu module có thể xác định chúng từ các lựa chọn ở mức nghiệp vụ.

Một khai báo variable thường có dạng:

```hcl
variable "environment" {
  description = "Môi trường triển khai: dev, test hoặc prod"
  type        = string
  default     = "dev"
}
```

Các thành phần quan trọng:

| Thành phần | Vai trò trong giao diện |
| --- | --- |
| Tên variable | Cho biết ý nghĩa của giá trị và cách tham chiếu trong cấu hình. |
| `description` | Giải thích người gọi cần truyền gì, đơn vị hoặc giới hạn nào cần biết. |
| `type` | Xác định hình dạng dữ liệu mà module chấp nhận. |
| `default` | Xác định giá trị dùng khi người gọi không cung cấp đầu vào. |
| `nullable` | Quy định biến có chấp nhận giá trị `null` hay không. |
| `sensitive` | Đánh dấu giá trị cần được che trong một số đầu ra của Terraform. |
| `validation` | Kiểm tra quy tắc nghiệp vụ và báo lỗi có hướng dẫn. |

Không phải variable nào cũng cần mọi thuộc tính. Tuy nhiên, tên, mô tả và kiểu rõ ràng là nền tảng của một giao diện có thể sử dụng và bảo trì.

## 2. Đặt tên và mô tả để người gọi hiểu ngay

Tên biến nên mô tả nội dung hoặc mục đích của giá trị. Dùng danh từ rõ nghĩa và thống nhất quy ước snake_case trong HCL:

```hcl
variable "service_name" {}
variable "environment" {}
variable "instance_count" {}
variable "private_subnet_ids" {}
variable "resource_tags" {}
```

Tránh tên chung chung như `value`, `data`, `config`, `option1` hoặc viết tắt chỉ người tạo module mới hiểu. Khi cần đơn vị, thể hiện ngay trong tên hoặc description, ví dụ `disk_size_gb`, `timeout_seconds` hay `retention_days`. Không dùng một biến cho nhiều ý nghĩa khác nhau tùy theo môi trường.

Description nên trả lời được ba câu hỏi: giá trị đại diện cho điều gì, định dạng hoặc đơn vị là gì, và giới hạn nào người gọi phải tuân thủ. Ví dụ:

```hcl
variable "disk_size_gb" {
  description = "Dung lượng đĩa dữ liệu tính bằng GiB; chấp nhận số nguyên từ 20 đến 500."
  type        = number
  default     = 50
}
```

Mô tả như `"Disk size"` không cung cấp đơn vị hay giới hạn. Một description cụ thể giúp người dùng module, reviewer và pipeline hiểu cùng một hợp đồng đầu vào.

## 3. Chọn kiểu dữ liệu cụ thể

Khai báo kiểu dữ liệu giúp Terraform phát hiện đầu vào sai sớm và giúp người gọi biết hình dạng dữ liệu cần truyền. Ưu tiên kiểu cụ thể thay vì dùng `any` khi module biết rõ dữ liệu sẽ được sử dụng như thế nào.

| Nhu cầu | Kiểu thường phù hợp | Ví dụ |
| --- | --- | --- |
| Một tên, vùng hoặc chế độ | `string` | `environment = "dev"` |
| Số lượng, kích thước hoặc timeout | `number` | `instance_count = 2` |
| Bật/tắt một hành vi | `bool` | `enable_monitoring = true` |
| Danh sách có thứ tự | `list(string)` hoặc `list(T)` | Danh sách subnet theo thứ tự. |
| Tập giá trị duy nhất | `set(string)` | Danh sách security group ID không trùng. |
| Tra cứu theo khóa | `map(string)` hoặc `map(T)` | Tags hoặc map cấu hình theo tên. |
| Một cấu trúc gồm nhiều thuộc tính | `object({...})` | Cấu hình mạng hoặc cấu hình compute. |

Ví dụ khai báo kiểu rõ ràng:

```hcl
variable "private_subnet_ids" {
  description = "Các subnet ID dành cho workload riêng tư"
  type        = set(string)
  default     = []
}

variable "resource_tags" {
  description = "Tags bổ sung cho tài nguyên"
  type        = map(string)
  default     = {}
}
```

Type constraint cũng có thể thực hiện chuyển đổi kiểu tương thích. Tuy nhiên, không nên dựa vào chuyển đổi ngầm để chấp nhận dữ liệu thiếu chuẩn. Ví dụ, nếu số lượng máy phải là number, hãy khai báo `number` thay vì nhận string rồi chuyển đổi ở nhiều vị trí.

## 4. Chọn default có chủ đích

Default giảm số lượng giá trị người gọi phải cung cấp và giúp module hoạt động với cấu hình tối thiểu. Một default tốt là giá trị an toàn, phổ biến và có ý nghĩa trong đa số trường hợp sử dụng.

Nên dùng default khi:

- Giá trị có lựa chọn thông thường rõ ràng, chẳng hạn số bản sao mặc định trong môi trường phát triển.
- Bỏ qua đầu vào không làm module mất thông tin bắt buộc.
- Giá trị mặc định không phụ thuộc bí mật hoặc tài nguyên chỉ tồn tại trong một môi trường cụ thể.

Không nên đặt default tùy tiện khi:

- Giá trị xác định ranh giới bảo mật hoặc tài khoản đích mà người gọi phải chủ động chọn.
- Không có một lựa chọn chung an toàn cho mọi môi trường.
- Giá trị phải được cấp từ hệ thống bên ngoài như secret manager hoặc pipeline.

Ví dụ, `environment` có thể mặc định là `dev`, nhưng `production_account_id` thường nên được truyền rõ ràng theo cấu hình triển khai. Một secret như mật khẩu cơ sở dữ liệu không nên có default giả hoặc giá trị dùng chung.

### Phân biệt default với giá trị rỗng và null

Terraform dùng `null` để biểu thị không có giá trị. Giá trị rỗng như `""`, `[]` hoặc `{}` vẫn là giá trị có cấu trúc cụ thể và không tương đương `null`.

```hcl
variable "description" {
  description = "Mô tả tùy chọn của dịch vụ"
  type        = string
  default     = ""
  nullable    = false
}

variable "extra_tags" {
  description = "Tags bổ sung; mặc định không có tag bổ sung"
  type        = map(string)
  default     = {}
  nullable    = false
}
```

Với `nullable = false`, người gọi không thể truyền `null` cho variable. Giá trị rỗng vẫn được chấp nhận nếu kiểu dữ liệu và validation cho phép. Nếu biến không có default và bắt buộc người gọi cung cấp, hãy cân nhắc `nullable = false` để tránh trường hợp đầu vào `null` làm cấu hình khó hiểu.

## 5. Nhóm các đầu vào liên quan bằng object

Một module có quá nhiều biến rời rạc sẽ khó đọc và khó truyền dữ liệu. Nếu nhiều thuộc tính cùng mô tả một khái niệm, hãy nhóm chúng trong một object. Ví dụ, thay vì tạo các biến riêng cho CIDR VPC, subnet và danh sách vùng, có thể tạo một biến `network`.

```hcl
variable "network" {
  description = "Cấu hình mạng cho dịch vụ"
  type = object({
    vpc_cidr             = string
    availability_zones   = list(string)
    private_subnet_cidrs = list(string)
  })
}
```

Người gọi truyền một object có cấu trúc thống nhất:

```hcl
network = {
  vpc_cidr = "10.40.0.0/16"
  availability_zones = [
    "ap-southeast-1a",
    "ap-southeast-1b",
  ]
  private_subnet_cidrs = [
    "10.40.1.0/24",
    "10.40.2.0/24",
  ]
}
```

Trong module, các thuộc tính được truy cập bằng tên:

```hcl
locals {
  vpc_range       = var.network.vpc_cidr
  private_subnets = var.network.private_subnet_cidrs
  zone_count      = length(var.network.availability_zones)
}
```

Object có lợi khi các thuộc tính có quan hệ và thường được cấu hình cùng nhau. Không nên gom mọi đầu vào của module vào một object khổng lồ chỉ để giảm số biến. Hãy chia theo các miền có ý nghĩa như `network`, `compute`, `storage` hoặc `observability`, để người gọi chỉ cần đọc phần liên quan.

### Dùng optional attributes cho lựa chọn không bắt buộc

Terraform 1.3 trở lên hỗ trợ `optional(...)` trong object type constraint. Cách này cho phép module cung cấp default cho một thuộc tính mà không buộc người gọi phải truyền nó.

```hcl
variable "compute" {
  description = "Cấu hình năng lực tính toán cho dịch vụ"
  type = object({
    instance_type = optional(string, "t3.small")
    min_size      = optional(number, 1)
    max_size      = optional(number, 3)
    public_ip     = optional(bool, false)
  })

  default = {}
}
```

Nếu người gọi chỉ truyền `{}`, Terraform áp dụng các giá trị mặc định cho thuộc tính tùy chọn. Người gọi có thể ghi đè một phần:

```hcl
compute = {
  instance_type = "t3.medium"
  max_size      = 5
}
```

Trong ví dụ, `min_size` vẫn là `1` và `public_ip` vẫn là `false`. Giá trị default của optional attribute giúp giao diện ngắn gọn mà vẫn giữ hành vi nhất quán. Với object lồng nhau, hãy cân nhắc default ở từng cấp để tránh bắt người gọi truyền một object đầy đủ khi họ chỉ muốn thay đổi một thuộc tính.

## 6. Giới hạn lựa chọn thay vì mở mọi cấu hình

Một giao diện dễ dùng không nhất thiết phải cung cấp mọi tùy chọn mà provider hỗ trợ. Nếu module chỉ được thiết kế cho ba môi trường, hãy chấp nhận ba giá trị đó. Nếu workload chỉ cần một số loại máy đã được kiểm thử, hãy dùng allowlist thay vì nhận mọi chuỗi tùy ý.

Ví dụ:

```hcl
variable "environment" {
  description = "Môi trường triển khai: dev, test hoặc prod"
  type        = string
  default     = "dev"
  nullable    = false

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment chỉ nhận một trong các giá trị dev, test hoặc prod."
  }
}

variable "instance_type" {
  description = "Loại instance đã được module hỗ trợ và kiểm thử"
  type        = string
  default     = "t3.small"

  validation {
    condition     = contains(["t3.small", "t3.medium", "t3.large"], var.instance_type)
    error_message = "instance_type phải là t3.small, t3.medium hoặc t3.large."
  }
}
```

Allowlist giúp reviewer biết module đã hỗ trợ những lựa chọn nào. Khi cần thêm loại instance, người duy trì module có thể cập nhật danh sách cùng kiểm thử tương ứng. Cách này giảm nguy cơ người gọi chọn một giá trị hợp lệ về cú pháp nhưng không phù hợp với thiết kế hoặc chưa được kiểm thử.

## 7. Dùng validation để kiểm tra quy tắc nghiệp vụ

`validation` trong variable block cho phép kiểm tra giá trị ngay khi Terraform nhận đầu vào. Một thông báo lỗi hữu ích cần nói rõ biến nào sai và giá trị được phép.

### Kiểm tra tên và độ dài

```hcl
variable "name_prefix" {
  description = "Tiền tố dùng để đặt tên tài nguyên; 3 đến 20 ký tự chữ thường, số hoặc dấu gạch ngang"
  type        = string
  nullable    = false

  validation {
    condition = (
      length(var.name_prefix) >= 3 &&
      length(var.name_prefix) <= 20 &&
      can(regex("^[a-z0-9][a-z0-9-]*$", var.name_prefix))
    )
    error_message = "name_prefix phải dài từ 3 đến 20 ký tự, bắt đầu bằng chữ thường hoặc số và chỉ chứa chữ thường, số, dấu gạch ngang."
  }
}
```

### Kiểm tra số lượng và đơn vị

```hcl
variable "instance_count" {
  description = "Số instance cần triển khai; số nguyên từ 1 đến 10"
  type        = number
  default     = 2

  validation {
    condition = (
      var.instance_count >= 1 &&
      var.instance_count <= 10 &&
      floor(var.instance_count) == var.instance_count
    )
    error_message = "instance_count phải là số nguyên trong khoảng từ 1 đến 10."
  }
}
```

Terraform dùng kiểu `number` cho cả số nguyên và số thập phân; không có type constraint `integer`. Vì vậy, nếu nghiệp vụ yêu cầu số nguyên, hãy kiểm tra bằng `floor(value) == value` hoặc quy tắc tương đương.

### Kiểm tra cấu trúc mạng

```hcl
variable "private_subnet_cidrs" {
  description = "Các CIDR IPv4 hợp lệ của subnet riêng tư"
  type        = list(string)

  validation {
    condition = (
      length(var.private_subnet_cidrs) > 0 &&
      alltrue([for cidr in var.private_subnet_cidrs : can(cidrnetmask(cidr))])
    )
    error_message = "private_subnet_cidrs phải có ít nhất một CIDR hợp lệ."
  }
}
```

`alltrue` kiểm tra tất cả phần tử đều thỏa điều kiện; `can` biến lỗi khi phân tích CIDR thành kết quả `false`. Validation này kiểm tra định dạng CIDR, nhưng chưa chứng minh các subnet không chồng lấn hoặc nằm trong VPC đích. Các ràng buộc liên quan nhiều tài nguyên cần được kiểm tra thêm ở cấp cấu hình hoặc bằng công cụ phù hợp.

### Kiểm tra thuộc tính trong object

```hcl
variable "compute" {
  description = "Cấu hình số lượng instance"
  type = object({
    min_size = optional(number, 1)
    max_size = optional(number, 3)
  })
  default = {}

  validation {
    condition = (
      var.compute.min_size >= 1 &&
      var.compute.max_size <= 10 &&
      var.compute.min_size <= var.compute.max_size &&
      floor(var.compute.min_size) == var.compute.min_size &&
      floor(var.compute.max_size) == var.compute.max_size
    )
    error_message = "compute cần có min_size và max_size là số nguyên, 1 <= min_size <= max_size <= 10."
  }
}
```

Đặt các thuộc tính có quan hệ trong cùng object giúp kiểm tra quy tắc giữa chúng ngay tại giao diện đầu vào. Hãy giữ điều kiện dễ đọc; nếu validation trở nên quá dài, có thể tách một số phép tính thành local hoặc dùng precondition ở nơi phù hợp.

## 8. Bảo vệ đầu vào nhạy cảm

Một số input variable có thể chứa mật khẩu, token hoặc dữ liệu nhạy cảm. Đánh dấu `sensitive = true` để Terraform che giá trị trong một số thông báo và đầu ra CLI:

```hcl
variable "database_password" {
  description = "Mật khẩu tài khoản ứng dụng của cơ sở dữ liệu"
  type        = string
  sensitive   = true
  nullable    = false
}
```

`sensitive` là nhãn xử lý hiển thị, không phải cơ chế mã hóa. Giá trị nhạy cảm vẫn có thể được lưu trong Terraform state hoặc xuất hiện trong hệ thống log nếu quy trình khác ghi lại nó. Vì vậy:

- Không đặt secret thật trong `default` hoặc file `.tf` được commit.
- Không commit file `.tfvars` chứa secret; thêm các file biến thực tế vào `.gitignore` nếu cần.
- Dùng secret manager hoặc cơ chế cấp thông tin xác thực của CI/CD để truyền giá trị vào lúc chạy.
- Hạn chế quyền đọc state, bật mã hóa tại backend và bảo vệ bản sao lưu state.
- Tránh truyền secret trực tiếp trong dòng lệnh nếu shell history hoặc log có thể lưu lại.
- Không đưa giá trị nhạy cảm vào output, tên resource, tag hoặc thông báo lỗi.

Nếu cần xuất một giá trị nhạy cảm, output tương ứng cũng phải được đánh dấu `sensitive = true`; tuy nhiên, điều đó vẫn không thay thế bảo vệ state và quyền truy cập.

## 9. Tránh giao diện có quá nhiều công tắc

Khi module phát triển, người viết có thể thêm một variable cho mỗi thuộc tính provider. Điều này tạo ra một giao diện lớn, nhiều tổ hợp và khó biết lựa chọn nào tương thích. Hãy cân nhắc các nguyên tắc sau:

1. **Công khai quyết định, giữ chi tiết nội bộ:** chỉ đưa ra biến cho những quyết định người gọi thực sự cần kiểm soát.
2. **Dùng preset có ý nghĩa:** ví dụ `environment = "dev"` hoặc `"prod"` có thể chọn một bộ cấu hình đã được kiểm thử.
3. **Nhóm thuộc tính theo miền:** dùng object như `network`, `compute` hoặc `backup` thay vì hàng chục biến rời rạc.
4. **Giới hạn lựa chọn:** dùng allowlist, range và validation cho những giá trị có miền hợp lệ rõ ràng.
5. **Giữ default nhất quán:** một default phải có ý nghĩa và không thay đổi bất ngờ giữa các phiên bản module.
6. **Không dùng `any` để né thiết kế:** kiểu quá rộng khiến lỗi chỉ xuất hiện ở nơi giá trị được sử dụng.
7. **Tránh biến trùng nghĩa:** không tạo hai biến có thể cùng điều khiển một thuộc tính nếu không có quy tắc ưu tiên rõ ràng.

Ví dụ, thay vì tạo các biến `enable_public_ip`, `enable_public_subnet`, `enable_nat`, `enable_private_route`, hãy thiết kế lựa chọn theo mục đích mà module hỗ trợ, chẳng hạn `network_exposure = "private"` hoặc `"public"`, rồi triển khai các chi tiết liên quan bên trong module. Chỉ dùng một biến tổng hợp khi các thuộc tính thực sự tạo thành một quyết định thống nhất và các giá trị còn lại có thể suy ra an toàn.

## 10. Ví dụ thiết kế giao diện đầu vào hoàn chỉnh

Ví dụ dưới đây mô tả giao diện đầu vào cho một dịch vụ. Người gọi quyết định môi trường, tên, mạng, năng lực tính toán và tags. Các giá trị có mặc định được chọn cho môi trường lab; các giá trị quan trọng không có default phải được truyền rõ ràng.

```hcl
terraform {
  required_version = ">= 1.3.0"
}

variable "service_name" {
  description = "Tên ngắn của dịch vụ, dùng trong tên tài nguyên"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.service_name)) >= 3 && length(trimspace(var.service_name)) <= 30
    error_message = "service_name phải dài từ 3 đến 30 ký tự sau khi bỏ khoảng trắng đầu và cuối."
  }
}

variable "environment" {
  description = "Môi trường triển khai: dev, test hoặc prod"
  type        = string
  default     = "dev"
  nullable    = false

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment chỉ nhận dev, test hoặc prod."
  }
}

variable "network" {
  description = "Cấu hình mạng của dịch vụ"
  type = object({
    vpc_cidr             = string
    private_subnet_cidrs = list(string)
    availability_zones   = list(string)
  })
  nullable = false

  validation {
    condition = (
      can(cidrhost(var.network.vpc_cidr, 0)) &&
      length(var.network.private_subnet_cidrs) > 0 &&
      length(var.network.private_subnet_cidrs) == length(var.network.availability_zones) &&
      alltrue([for cidr in var.network.private_subnet_cidrs : can(cidrhost(cidr, 0))])
    )
    error_message = "network cần có VPC CIDR hợp lệ, ít nhất một private subnet CIDR hợp lệ và số subnet phải bằng số availability zone."
  }
}

variable "compute" {
  description = "Kích thước triển khai dịch vụ"
  type = object({
    instance_type = optional(string, "t3.small")
    min_size      = optional(number, 1)
    max_size      = optional(number, 3)
    public_ip     = optional(bool, false)
  })
  default  = {}
  nullable = false

  validation {
    condition = (
      contains(["t3.small", "t3.medium", "t3.large"], var.compute.instance_type) &&
      var.compute.min_size >= 1 &&
      var.compute.max_size <= 10 &&
      var.compute.min_size <= var.compute.max_size &&
      floor(var.compute.min_size) == var.compute.min_size &&
      floor(var.compute.max_size) == var.compute.max_size
    )
    error_message = "compute cần dùng instance type được hỗ trợ và min_size/max_size là số nguyên thỏa 1 <= min_size <= max_size <= 10."
  }
}

variable "resource_tags" {
  description = "Tags bổ sung cho tài nguyên; các tag mặc định do module tự thêm"
  type        = map(string)
  default     = {}
  nullable    = false
}

locals {
  service_slug = lower(replace(trimspace(var.service_name), " ", "-"))

  default_tags = {
    Service     = local.service_slug
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  effective_tags = merge(local.default_tags, var.resource_tags)
}

output "service_input_summary" {
  value = {
    name             = local.service_slug
    environment      = var.environment
    instance_type    = var.compute.instance_type
    min_size         = var.compute.min_size
    max_size         = var.compute.max_size
    private_subnets  = length(var.network.private_subnet_cidrs)
    availability_zones = var.network.availability_zones
    tags             = local.effective_tags
  }
}
```

Giao diện này có một số đặc điểm:

- `service_name` là đầu vào bắt buộc vì tên dịch vụ là một phần định danh của triển khai.
- `environment` có default `dev` và allowlist ba môi trường.
- `network` là object bắt buộc vì VPC và subnet phải được chọn theo môi trường thực tế.
- `compute` có các default rõ ràng; người gọi chỉ cần ghi đè những lựa chọn cần thay đổi.
- `resource_tags` là map rỗng theo mặc định; module luôn thêm các tags nền tảng.
- Validation kiểm tra cấu trúc và giới hạn trước khi các giá trị được sử dụng.

Trong một module triển khai thật, cần kiểm tra thêm các quy tắc phụ thuộc nền tảng như subnet có thuộc VPC đã chọn, CIDR không chồng lấn, availability zone có tồn tại ở region đích và loại instance có sẵn trong vùng. Type constraint và variable validation chỉ kiểm tra được những gì có thể đánh giá từ đầu vào; các điều kiện phụ thuộc API hoặc tài nguyên thực tế cần được kiểm tra trong plan, precondition hoặc quy trình triển khai.

## 11. Cách người gọi cung cấp đầu vào

Giao diện variable cần dễ sử dụng từ nhiều ngữ cảnh: máy cá nhân, root module gọi child module và pipeline CI/CD. Một số nguồn giá trị thường gặp:

- File `terraform.tfvars` hoặc `*.auto.tfvars` cho cấu hình theo môi trường.
- Tham số `-var` hoặc `-var-file` khi chạy Terraform.
- Biến môi trường có tiền tố `TF_VAR_`.
- Đối số `module` khi root module truyền giá trị sang child module.

Ví dụ file `terraform.tfvars` không chứa secret:

```hcl
service_name = "orders-api"
environment  = "test"

network = {
  vpc_cidr = "10.50.0.0/16"
  private_subnet_cidrs = [
    "10.50.1.0/24",
    "10.50.2.0/24",
  ]
  availability_zones = [
    "ap-southeast-1a",
    "ap-southeast-1b",
  ]
}

compute = {
  instance_type = "t3.medium"
  min_size      = 2
  max_size      = 4
}

resource_tags = {
  Owner = "platform-team"
  Cost  = "training"
}
```

Root module có thể truyền đầu vào cho child module một cách tường minh:

```hcl
module "service" {
  source = "./modules/service"

  service_name = var.service_name
  environment  = var.environment
  network      = var.network
  compute      = var.compute
  resource_tags = var.resource_tags
}
```

Giữ cách truyền biến rõ ràng giúp reviewer thấy dữ liệu nào đi vào module con. Tránh chuyển cả một object lớn không có kiểm soát nếu child module chỉ cần một phần nhỏ của cấu hình.

## 12. Kiểm tra giao diện trước khi sử dụng

Sau khi khai báo variable, hãy kiểm tra từ cấu hình tĩnh đến kế hoạch:

1. Chạy `terraform fmt` để chuẩn hóa định dạng HCL.
2. Chạy `terraform init` để khởi tạo root module và tải module/provider cần thiết.
3. Chạy `terraform validate` để kiểm tra cú pháp và tính hợp lệ của cấu hình.
4. Chạy `terraform plan` với file biến của môi trường dự kiến.
5. Đọc thông báo validation và kiểm tra các giá trị được đưa vào resource.
6. Thử một vài đầu vào biên có chủ đích trong môi trường an toàn để xác nhận thông báo lỗi hữu ích.

Ví dụ:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -var-file="terraform.tfvars"
```

Không dùng `terraform apply` chỉ để kiểm tra giao diện đầu vào. Một plan có thể cho biết các giá trị và thay đổi dự kiến mà chưa cần thực hiện thay đổi trên hạ tầng. Nếu cần thử apply, hãy dùng môi trường lab riêng và làm theo quy trình phê duyệt của môi trường đó.

## 13. Lỗi thiết kế thường gặp

| Vấn đề | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tên biến chung chung hoặc viết tắt | Người gọi phải đọc mã nguồn mới hiểu ý nghĩa | Đặt tên theo nội dung, thêm đơn vị vào tên khi cần. |
| Thiếu description | Không rõ định dạng, đơn vị hoặc giới hạn | Mô tả mục đích và quy tắc đầu vào. |
| Dùng `any` cho hầu hết biến | Lỗi kiểu chỉ xuất hiện ở nơi sử dụng | Khai báo type constraint cụ thể. |
| Quá nhiều biến rời rạc có quan hệ | Giao diện dài và khó truyền | Nhóm thuộc tính liên quan trong object. |
| Object quá lớn và lồng quá sâu | Người gọi khó tìm đúng thuộc tính | Chia object theo miền cấu hình có ý nghĩa. |
| Default cho tài khoản hoặc secret | Có thể triển khai nhầm môi trường hoặc dùng thông tin xác thực chung | Yêu cầu truyền rõ ràng qua cơ chế phù hợp. |
| Không có validation | Giá trị sai đi sâu vào plan hoặc provider | Kiểm tra allowlist, range, định dạng và quan hệ thuộc tính. |
| `sensitive = true` được xem như mã hóa | State hoặc log vẫn có thể chứa dữ liệu nhạy cảm | Bảo vệ state, secret store và quyền truy cập. |
| Nhiều biến điều khiển cùng một thuộc tính | Hành vi phụ thuộc quy tắc ưu tiên khó hiểu | Chọn một nguồn sự thật và ghi rõ cách override. |
| Mọi chi tiết provider đều được đưa ra ngoài | Module khó nâng cấp và tạo quá nhiều tổ hợp | Công khai lựa chọn ở mức nhu cầu người dùng. |

## 14. Bài thực hành

Thiết kế giao diện input variable cho một module triển khai dịch vụ nội bộ. Người gọi cần chọn tên dịch vụ và môi trường; cung cấp VPC CIDR cùng subnet; tùy chọn kích thước compute; truyền tags bổ sung.

Hãy thực hiện các yêu cầu:

1. Khai báo `service_name` là string bắt buộc và viết description thể hiện độ dài, định dạng mong muốn.
2. Khai báo `environment` với default `dev` và validation chỉ cho phép `dev`, `test`, `prod`.
3. Nhóm các thuộc tính mạng trong object `network`; dùng list cho subnet CIDR và availability zone.
4. Nhóm cấu hình compute trong object; dùng optional attributes để đặt loại instance và số lượng mặc định.
5. Thêm validation cho CIDR, số lượng subnet và giới hạn min/max instance.
6. Khai báo `resource_tags` là `map(string)` với default `{}`.
7. Thêm một biến secret minh họa có `sensitive = true` và giải thích vì sao state vẫn cần được bảo vệ.
8. Tạo một file biến mẫu không chứa secret thật để người khác có thể hiểu cách gọi module.
9. Chạy `terraform fmt -check`, `terraform validate` và `terraform plan`; ghi lại thông báo lỗi khi cố tình truyền một môi trường không hợp lệ.

Đánh giá thiết kế bằng cách nhờ một người khác chỉ đọc variable declarations và file biến mẫu. Nếu họ có thể xác định giá trị bắt buộc, default và các lựa chọn hợp lệ mà không phải đọc implementation của resource, giao diện đã truyền đạt được phần lớn hợp đồng cần thiết.

## Tự kiểm tra

- Vì sao input variable được xem là giao diện của module?
- Một description tốt cần nêu những thông tin nào?
- Khi nào nên đặt default và khi nào cần yêu cầu người gọi truyền giá trị?
- Vì sao object có thể giúp giảm số lượng biến rời rạc?
- `optional(...)` giúp thiết kế object input như thế nào?
- `validation` khác gì với việc chỉ khai báo `type`?
- `sensitive = true` bảo vệ giá trị ở mức nào và không bảo vệ điều gì?
- Vì sao module không nên công khai mọi thuộc tính của provider?
- Những bước nào giúp xác minh giao diện đầu vào trước khi apply?
