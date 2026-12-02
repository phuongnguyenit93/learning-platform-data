# Viết validation cho ràng buộc dữ liệu đầu vào

Input variable là giao diện để người dùng cung cấp dữ liệu cho một Terraform module. Khai báo type giúp Terraform hiểu cấu trúc dữ liệu, nhưng chỉ type constraint thường chưa đủ để bảo đảm giá trị có ý nghĩa với hạ tầng. Một biến có thể đúng kiểu string nhưng chứa tên rỗng; một biến number có thể là số âm; một danh sách CIDR có thể chứa phần tử trùng; một object có thể có các cổng không hợp lệ.

**Variable validation** cho phép đặt các điều kiện nghiệp vụ ngay tại nơi khai báo input. Terraform kiểm tra giá trị được truyền vào module và dừng với thông báo rõ ràng khi điều kiện không đạt. Nhờ đó, lỗi được phát hiện gần giao diện module, trước khi một cấu hình sai đi sâu vào resource hoặc tạo ra thay đổi hạ tầng không mong muốn.

Bài học này trình bày cách kết hợp type constraint với validation, kiểm tra chuỗi, số, danh sách, map và object, viết điều kiện giữa nhiều input, xử lý null, chọn thông báo lỗi hữu ích và phân biệt input validation với precondition, postcondition và check block.

## 1. Vì sao cần validation cho input?

Một module Terraform thường nhận các giá trị như:

- Tên resource, môi trường và tag.
- CIDR của VPC/subnet.
- Kích thước instance hoặc dung lượng lưu trữ.
- Số lượng replica, node hoặc subnet.
- Cổng mạng, protocol và danh sách nguồn truy cập.
- Tên bucket, database hoặc service.
- Các object mô tả cấu hình workload.

Nếu chỉ kiểm tra kiểu dữ liệu, nhiều giá trị không hợp lệ vẫn có thể đi vào cấu hình.

Ví dụ:

~~~hcl
variable "environment" {
  type = string
}
~~~

Khai báo trên chấp nhận bất kỳ chuỗi nào, bao gồm "prodution" bị gõ sai, chuỗi rỗng hoặc một giá trị không nằm trong danh sách môi trường được hỗ trợ.

Có thể bổ sung validation:

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}
~~~

Giờ đây, giá trị phải vừa là string vừa thuộc tập giá trị cho phép.

### 1.1. Validation giúp bảo vệ giao diện module

Input là hợp đồng giữa module và người gọi. Nếu hợp đồng chỉ mô tả tên biến mà không mô tả điều kiện hợp lệ, người dùng phải tự đoán giới hạn.

Validation có thể:

- Chặn giá trị sai trước khi Terraform thực hiện thay đổi.
- Đưa quy tắc nghiệp vụ về gần input liên quan.
- Giải thích rõ giá trị nào được chấp nhận.
- Giảm lỗi lặp lại giữa nhiều root module.
- Làm cho module tái sử dụng dễ dự đoán hơn.
- Hỗ trợ CI/CD kiểm tra cấu hình trước khi apply.

Validation không thay thế review plan, quyền truy cập hoặc kiểm thử provider. Nó chỉ kiểm tra các điều kiện được khai báo trong cấu hình.

## 2. Cấu trúc variable validation

Một variable block có thể chứa type, default, description, nullable, sensitive và một hoặc nhiều validation block.

~~~hcl
variable "instance_name" {
  description = "Tên logic của instance"
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.instance_name)) > 0
    error_message = "instance_name không được để trống."
  }
}
~~~

Hai thuộc tính quan trọng trong validation:

- **condition:** biểu thức phải trả về giá trị boolean true khi input hợp lệ.
- **error_message:** thông báo Terraform hiển thị khi condition không đạt.

Nếu condition là false, Terraform báo lỗi validation và không tiếp tục thao tác theo cấu hình đó. Nếu biểu thức chưa thể xác định vì giá trị còn unknown, việc đánh giá có thể được trì hoãn cho tới khi Terraform biết giá trị.

### 2.1. Validation thuộc về variable đang khai báo

Trong validation của biến, có thể tham chiếu chính biến đó qua `var.<name>`:

~~~hcl
variable "project_name" {
  type = string

  validation {
    condition     = length(var.project_name) >= 3
    error_message = "project_name phải có ít nhất 3 ký tự."
  }
}
~~~

Quy tắc này gắn trực tiếp với input `project_name`. Khi đọc module, người dùng có thể thấy type và điều kiện chấp nhận của biến ở cùng một nơi.

### 2.2. Có thể khai báo nhiều validation block

Một biến có thể có nhiều điều kiện độc lập để thông báo lỗi tập trung vào từng quy tắc:

~~~hcl
variable "project_name" {
  type = string

  validation {
    condition     = length(trimspace(var.project_name)) > 0
    error_message = "project_name không được để trống."
  }

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,31}$", var.project_name))
    error_message = "project_name phải bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}
~~~

Tách các quy tắc giúp người đọc hiểu điều kiện nào đang được kiểm tra. Tránh gom quá nhiều logic vào một condition dài khó đọc.

## 3. Phân biệt type constraint và validation

Type constraint xác định hình dạng dữ liệu. Validation xác định giá trị có đáp ứng quy tắc nghiệp vụ hay không.

| Cơ chế | Kiểm tra | Ví dụ |
|---|---|---|
| `type = string` | Giá trị có thể được chuyển thành string theo quy tắc kiểu | Tên môi trường |
| `type = number` | Giá trị có thể được chuyển thành number | Số lượng instance |
| `type = list(string)` | Danh sách các phần tử string | Danh sách CIDR |
| `type = object({...})` | Object có các thuộc tính theo schema | Cấu hình ingress rule |
| `validation` | Quy tắc về nội dung, giới hạn và quan hệ giá trị | Port nằm trong khoảng hợp lệ |

Type conversion của Terraform có thể chuyển đổi một số giá trị tương thích. Vì vậy, không nên coi việc khai báo type là kiểm tra nghiệp vụ đầy đủ.

Ví dụ `number` vẫn có thể là số âm hoặc số thập phân trong khi module chỉ chấp nhận số nguyên dương.

~~~hcl
variable "replica_count" {
  description = "Số replica cần triển khai"
  type        = number

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10 && var.replica_count == floor(var.replica_count)
    error_message = "replica_count phải là số nguyên từ 1 đến 10."
  }
}
~~~

Trong ví dụ này:

- Type constraint yêu cầu giá trị dạng number.
- Điều kiện thứ nhất đặt giới hạn từ 1 đến 10.
- Điều kiện thứ hai yêu cầu số nguyên.

## 4. Kiểm tra chuỗi

Chuỗi thường được dùng cho tên, environment, region, identifier và tag. Các điều kiện phổ biến gồm không rỗng, độ dài, prefix, suffix và tập ký tự.

### 4.1. Không cho phép chuỗi rỗng hoặc chỉ có khoảng trắng

~~~hcl
variable "service_name" {
  description = "Tên dịch vụ"
  type        = string

  validation {
    condition     = length(trimspace(var.service_name)) > 0
    error_message = "service_name phải có ít nhất một ký tự không phải khoảng trắng."
  }
}
~~~

`trimspace` loại bỏ khoảng trắng ở hai đầu trước khi kiểm tra độ dài. Cách này ngăn các giá trị như "   " được xem là tên hợp lệ.

### 4.2. Kiểm tra độ dài

~~~hcl
variable "bucket_prefix" {
  type = string

  validation {
    condition     = length(var.bucket_prefix) >= 3 && length(var.bucket_prefix) <= 20
    error_message = "bucket_prefix phải có độ dài từ 3 đến 20 ký tự."
  }
}
~~~

Độ dài hợp lệ phụ thuộc quy ước naming của tổ chức hoặc giới hạn dịch vụ. Nếu provider/service có giới hạn riêng, nên đối chiếu tài liệu nền tảng thay vì tự đặt con số tùy ý.

### 4.3. Kiểm tra định dạng bằng regex

~~~hcl
variable "resource_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,31}$", var.resource_name))
    error_message = "resource_name phải dài 3-32 ký tự, bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}
~~~

`regex` trả về lỗi nếu chuỗi không khớp. `can` chuyển việc kiểm tra đó thành boolean để dùng trong condition.

Biểu thức trên có ý nghĩa:

- `^` bắt đầu chuỗi.
- `[a-z]` ký tự đầu là chữ thường.
- `[a-z0-9-]{2,31}` có thêm 2 tới 31 ký tự hợp lệ.
- `$` kết thúc chuỗi.

Không dùng regex phức tạp khi một hàm đơn giản như `contains`, `startswith` hoặc `length` đã diễn đạt đủ quy tắc. Regex khó đọc sẽ làm việc bảo trì validation tốn kém hơn.

### 4.4. Giới hạn tập giá trị

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment chỉ nhận dev, staging hoặc production."
  }
}
~~~

Cách này phù hợp với enum nhỏ và ổn định. Nếu tập giá trị được dùng ở nhiều nơi, hãy duy trì một quy ước thống nhất trong module hoặc tổ chức.

### 4.5. Kiểm tra prefix hoặc suffix

~~~hcl
variable "log_group_name" {
  type = string

  validation {
    condition     = startswith(var.log_group_name, "/platform/")
    error_message = "log_group_name phải bắt đầu bằng /platform/."
  }
}
~~~

Có thể dùng `endswith` để kiểm tra hậu tố. Chỉ dùng quy tắc prefix/suffix khi nó phản ánh naming policy thực sự, không phải để tạo thêm ràng buộc tùy tiện.

## 5. Kiểm tra số và khoảng giá trị

Các biến số thường mô tả capacity, timeout, port, replica, số node hoặc phần trăm.

### 5.1. Giới hạn dưới và trên

~~~hcl
variable "disk_size_gb" {
  description = "Dung lượng đĩa tính bằng GB"
  type        = number

  validation {
    condition     = var.disk_size_gb >= 20 && var.disk_size_gb <= 2048
    error_message = "disk_size_gb phải nằm trong khoảng 20-2048 GB."
  }
}
~~~

Giới hạn trong ví dụ chỉ mang tính minh họa. Giá trị thực tế phải phù hợp loại volume, region và dịch vụ mà module hỗ trợ.

### 5.2. Yêu cầu số nguyên

~~~hcl
variable "node_count" {
  type = number

  validation {
    condition     = var.node_count >= 1 && var.node_count == floor(var.node_count)
    error_message = "node_count phải là số nguyên lớn hơn hoặc bằng 1."
  }
}
~~~

Terraform dùng kiểu `number`, không có kiểu integer riêng trong HCL. Có thể kiểm tra số nguyên bằng cách so sánh giá trị với `floor` của nó.

### 5.3. Kiểm tra port

~~~hcl
variable "application_port" {
  description = "TCP port của ứng dụng"
  type        = number

  validation {
    condition     = var.application_port >= 1 && var.application_port <= 65535 && var.application_port == floor(var.application_port)
    error_message = "application_port phải là số nguyên từ 1 đến 65535."
  }
}
~~~

Port 0 có thể có ý nghĩa trong một số ngữ cảnh hệ thống, nhưng module ứng dụng thường cần một port dịch vụ cụ thể. Hãy chọn giới hạn theo ngữ nghĩa input.

### 5.4. Kiểm tra phần trăm

~~~hcl
variable "cpu_threshold_percent" {
  type    = number
  default = 80

  validation {
    condition     = var.cpu_threshold_percent >= 1 && var.cpu_threshold_percent <= 100
    error_message = "cpu_threshold_percent phải nằm trong khoảng 1-100."
  }
}
~~~

Nếu input có default, default cũng cần thỏa mãn validation. Nếu default vi phạm condition, người dùng module sẽ gặp lỗi ngay cả khi không truyền giá trị.

## 6. Kiểm tra danh sách

List validation thường cần kiểm tra số lượng phần tử, tính duy nhất, phần tử rỗng và tính hợp lệ của từng giá trị.

### 6.1. Danh sách không được rỗng

~~~hcl
variable "availability_zones" {
  type = list(string)

  validation {
    condition     = length(var.availability_zones) > 0
    error_message = "availability_zones phải có ít nhất một phần tử."
  }
}
~~~

### 6.2. Kiểm tra phần tử duy nhất

~~~hcl
variable "subnet_names" {
  type = list(string)

  validation {
    condition     = length(distinct(var.subnet_names)) == length(var.subnet_names)
    error_message = "subnet_names không được chứa phần tử trùng lặp."
  }
}
~~~

`distinct` giữ lại một lần xuất hiện của mỗi giá trị. So sánh độ dài trước và sau giúp phát hiện phần tử trùng.

### 6.3. Kiểm tra mọi phần tử

~~~hcl
variable "allowed_cidrs" {
  description = "Các IPv4 CIDR được phép truy cập"
  type        = list(string)

  validation {
    condition = length(var.allowed_cidrs) > 0 && alltrue([
      for cidr in var.allowed_cidrs : can(cidrnetmask(cidr))
    ])
    error_message = "allowed_cidrs phải có ít nhất một CIDR IPv4 hợp lệ."
  }
}
~~~

`alltrue` trả về true khi tất cả biểu thức trong danh sách đều true. `can(cidrnetmask(...))` kiểm tra từng giá trị có thể được phân tích thành IPv4 CIDR hay không.

Nếu danh sách được phép rỗng theo nghiệp vụ, bỏ điều kiện `length(...) > 0` và chỉ giữ kiểm tra phần tử.

### 6.4. Kiểm tra ít nhất một phần tử thỏa điều kiện

~~~hcl
variable "enabled_regions" {
  type = list(string)

  validation {
    condition = anytrue([
      for region in var.enabled_regions : startswith(region, "ap-")
    ])
    error_message = "enabled_regions phải có ít nhất một region thuộc khu vực ap-."
  }
}
~~~

`anytrue` hữu ích khi chỉ cần một phần tử đáp ứng quy tắc. Nếu mục tiêu là mọi phần tử phải hợp lệ, dùng `alltrue`.

### 6.5. Kiểm tra chuỗi trong list

~~~hcl
variable "private_subnet_names" {
  type = list(string)

  validation {
    condition = alltrue([
      for name in var.private_subnet_names :
      length(trimspace(name)) > 0
    ])
    error_message = "Mỗi private subnet phải có tên không rỗng."
  }
}
~~~

Nên viết validation phản ánh đúng quy tắc nghiệp vụ. Nếu list được phép chứa phần tử rỗng để biểu diễn một trạng thái đặc biệt, không áp dụng điều kiện này.

## 7. Kiểm tra map

Map thường dùng để mô tả nhiều resource theo key ổn định, ví dụ subnet theo tên logic hoặc node theo vai trò.

### 7.1. Map phải có phần tử

~~~hcl
variable "subnets" {
  type = map(string)

  validation {
    condition     = length(var.subnets) > 0
    error_message = "subnets phải chứa ít nhất một subnet."
  }
}
~~~

### 7.2. Kiểm tra key của map

~~~hcl
variable "subnet_cidrs" {
  type = map(string)

  validation {
    condition = alltrue([
      for name, cidr in var.subnet_cidrs :
      can(regex("^[a-z][a-z0-9-]*$", name))
    ])
    error_message = "Mỗi key của subnet_cidrs phải bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}
~~~

Map key thường được dùng làm `for_each` key, do đó nên chọn tên ổn định. Tránh dùng key phụ thuộc thứ tự hoặc giá trị có thể đổi thường xuyên nếu việc đổi key làm thay đổi resource address.

### 7.3. Kiểm tra cả key và value

~~~hcl
variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  validation {
    condition = alltrue([
      for name, subnet in var.subnets :
      length(trimspace(name)) > 0 &&
      can(cidrnetmask(subnet.cidr_block)) &&
      length(trimspace(subnet.availability_zone)) > 0
    ])
    error_message = "Mỗi subnet cần key, IPv4 CIDR và availability zone hợp lệ."
  }
}
~~~

Điều kiện này kiểm tra mỗi entry có tên, CIDR IPv4 hợp lệ và availability zone không rỗng. Nó chưa kiểm tra subnet có nằm trong VPC CIDR hay có overlap với subnet khác; các quy tắc đó cần logic riêng hoặc kiểm tra ở tầng khác.

## 8. Kiểm tra object và cấu trúc lồng nhau

Object phù hợp khi các input liên quan tạo thành một cấu hình có cấu trúc. Type constraint xác định schema; validation kiểm tra quan hệ giữa các thuộc tính.

### 8.1. Kiểm tra object đơn giản

~~~hcl
variable "database_config" {
  type = object({
    engine         = string
    storage_gb     = number
    backup_enabled = bool
  })

  validation {
    condition = contains(["postgres", "mysql"], var.database_config.engine) &&
      var.database_config.storage_gb >= 20 &&
      var.database_config.backup_enabled

    error_message = "database_config cần engine postgres/mysql, storage tối thiểu 20 GB và bật backup."
  }
}
~~~

Trong ví dụ, validation kiểm tra đồng thời engine, dung lượng và backup. Một object có thể đúng cấu trúc nhưng vẫn sai nghiệp vụ; đây là lý do cần cả type và validation.

### 8.2. Kiểm tra quan hệ giữa hai thuộc tính

~~~hcl
variable "ingress_rule" {
  type = object({
    protocol  = string
    from_port = number
    to_port   = number
  })

  validation {
    condition = contains(["tcp", "udp"], var.ingress_rule.protocol) &&
      var.ingress_rule.from_port >= 1 &&
      var.ingress_rule.to_port <= 65535 &&
      var.ingress_rule.from_port <= var.ingress_rule.to_port

    error_message = "ingress_rule cần protocol tcp/udp và khoảng port hợp lệ từ 1 đến 65535."
  }
}
~~~

Điều kiện `from_port <= to_port` bảo đảm khoảng port không bị đảo. Vì cả hai thuộc tính nằm trong cùng một object variable, validation có thể kiểm tra chúng cùng nhau.

### 8.3. Dùng optional attribute có default

Terraform hỗ trợ optional object attributes trong type constraint. Ví dụ:

Optional object attributes được hỗ trợ từ Terraform 1.3.0 trở lên.

~~~hcl
variable "workload" {
  type = object({
    name               = string
    instance_type      = string
    monitoring_enabled = optional(bool, true)
    tags               = optional(map(string), {})
  })
}
~~~

Nếu người gọi không cung cấp `monitoring_enabled`, Terraform dùng giá trị mặc định true; nếu không cung cấp tags, dùng map rỗng.

Optional attribute giúp giảm input lặp lại, nhưng default phải có ý nghĩa và an toàn. Không đặt default cho thuộc tính mà người triển khai bắt buộc phải quyết định theo môi trường hoặc yêu cầu bảo mật.

### 8.4. Kiểm tra object lồng nhau

~~~hcl
variable "workload" {
  type = object({
    name = string
    scaling = object({
      min = number
      max = number
    })
  })

  validation {
    condition = var.workload.scaling.min >= 1 &&
      var.workload.scaling.max >= var.workload.scaling.min &&
      var.workload.scaling.max <= 50

    error_message = "scaling cần min >= 1, max >= min và max không vượt quá 50."
  }
}
~~~

Điều kiện kiểm tra quan hệ giữa các trường trong cùng object. Khi object có nhiều tầng, giữ schema vừa đủ sâu để người gọi vẫn hiểu cấu trúc.

## 9. Kiểm tra CIDR và dữ liệu mạng

Input mạng cần được kiểm tra cẩn thận vì giá trị sai có thể khiến cấu hình không hợp lệ hoặc mở rộng phạm vi truy cập ngoài ý muốn.

### 9.1. Kiểm tra IPv4 CIDR

~~~hcl
variable "vpc_cidr" {
  description = "IPv4 CIDR của VPC"
  type        = string
  nullable    = false

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là IPv4 CIDR hợp lệ, ví dụ 10.20.0.0/16."
  }
}
~~~

`cidrnetmask` chỉ xử lý IPv4 CIDR. Nếu module cần hỗ trợ IPv6, dùng hàm phù hợp và tách rõ quy tắc cho từng loại địa chỉ.

### 9.2. Kiểm tra prefix length

Có thể dùng `split` và `tonumber` để kiểm tra prefix trong một chuỗi CIDR, nhưng cần tránh tự viết parser không đầy đủ. Một cách đơn giản là kiểm tra CIDR parse được và dùng `cidrnetmask` hoặc `cidrhost` cho phần xác thực phù hợp.

Ví dụ kiểm tra subnet IPv4 có prefix nằm trong phạm vi dự án chấp nhận:

~~~hcl
variable "subnet_cidr" {
  type = string

  validation {
    condition = can(cidrnetmask(var.subnet_cidr)) ? (
      tonumber(split("/", var.subnet_cidr)[1]) >= 16 &&
      tonumber(split("/", var.subnet_cidr)[1]) <= 28
    ) : false

    error_message = "subnet_cidr phải là IPv4 CIDR có prefix từ /16 đến /28."
  }
}
~~~

Điều kiện trên dùng `&&` để chỉ đánh giá prefix khi CIDR hợp lệ. Nếu module cần chấp nhận CIDR có dạng chuẩn hóa khác, hãy kiểm thử các trường hợp đầu vào thực tế với Terraform.

### 9.3. Kiểm tra danh sách CIDR duy nhất

~~~hcl
variable "private_subnet_cidrs" {
  type = list(string)

  validation {
    condition = length(distinct(var.private_subnet_cidrs)) == length(var.private_subnet_cidrs) &&
      alltrue([
        for cidr in var.private_subnet_cidrs : can(cidrnetmask(cidr))
      ])

    error_message = "private_subnet_cidrs phải chứa các IPv4 CIDR hợp lệ và không trùng nhau."
  }
}
~~~

Điều kiện trên kiểm tra tính hợp lệ cú pháp và giá trị trùng chính xác. Nó không phát hiện hai CIDR khác chuỗi nhưng có vùng địa chỉ overlap. Nếu cần kiểm tra overlap, hãy dùng giải pháp chuyên biệt hoặc thiết kế input/plan review để bảo đảm các dải mạng không giao nhau.

### 9.4. Không nhầm cú pháp hợp lệ với chính sách mạng

Một CIDR có thể hợp lệ về cú pháp nhưng không phù hợp kiến trúc. Ví dụ, dải mạng có thể trùng với mạng on-premises hoặc VPC khác. Những quy tắc phụ thuộc inventory và môi trường nên được kiểm tra ở cấp kiến trúc hoặc pipeline có đủ dữ liệu, không nên giả định một validation đơn giản có thể phát hiện mọi xung đột.

## 10. Kiểm tra quan hệ giữa nhiều input variables

Nhiều quy tắc chỉ có ý nghĩa khi so sánh các biến với nhau. Ví dụ:

- `min_size` không được lớn hơn `max_size`.
- `environment` production phải dùng cấu hình backup.
- `public_subnets` phải có ít nhất một phần tử khi bật public ingress.
- `instance_type` phải thuộc nhóm được phép cho môi trường.
- `retention_days` phải đáp ứng policy của environment.

Từ Terraform 1.9.0, variable validation có thể tham chiếu các đối tượng khác trong cấu hình, bao gồm biến đầu vào khác. Nếu dùng khả năng này, hãy khai báo required_version phù hợp.

~~~hcl
terraform {
  required_version = ">= 1.9.0, < 2.0.0"
}

variable "min_size" {
  type = number
}

variable "max_size" {
  type = number

  validation {
    condition     = var.max_size >= var.min_size
    error_message = "max_size phải lớn hơn hoặc bằng min_size."
  }
}
~~~

Validation của `max_size` tham chiếu `min_size` để kiểm tra quan hệ. Đây là cách thể hiện invariant của input ngay trong giao diện biến.

### 10.1. Kiểm tra môi trường với cấu hình backup

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment không hợp lệ."
  }
}

variable "backup_enabled" {
  type = bool

  validation {
    condition     = var.environment != "production" || var.backup_enabled
    error_message = "Môi trường production bắt buộc bật backup."
  }
}
~~~

Quy tắc này yêu cầu backup khi environment là production. Trước Terraform 1.9.0, variable validation không thể tham chiếu biến khác theo cách này; khi cần hỗ trợ CLI cũ hơn, có thể đặt invariant ở precondition của resource hoặc data source phù hợp, hoặc nâng mức Terraform tối thiểu.

### 10.2. Kiểm tra nhiều biến có thể tạo thành một hợp đồng

~~~hcl
variable "enable_public_access" {
  type    = bool
  default = false
}

variable "public_subnet_ids" {
  type    = list(string)
  default = []

  validation {
    condition     = !var.enable_public_access || length(var.public_subnet_ids) > 0
    error_message = "Khi bật public access, phải cung cấp ít nhất một public subnet."
  }
}
~~~

Khi bật public access, danh sách subnet không được rỗng. Validation giúp phát hiện cấu hình mâu thuẫn trước khi resource phụ thuộc vào danh sách được tạo.

### 10.3. Nếu hỗ trợ Terraform trước 1.9.0

Ở các phiên bản trước 1.9.0, variable validation bị giới hạn trong việc tham chiếu biến đang được xác thực. Không nên khai báo required_version thấp hơn rồi sử dụng cross-variable validation.

Có thể chọn một trong các hướng:

- Nâng required_version lên 1.9.0 trở lên.
- Chuyển quy tắc quan hệ sang `precondition` của resource hoặc data source phù hợp.
- Tổ chức input thành một object duy nhất để các trường liên quan được kiểm tra trong cùng variable validation.

Khi chuyển sang precondition, cần nhớ nó được đánh giá ở nơi gắn điều kiện và có thể muộn hơn input validation. Chọn vị trí sao cho thông báo lỗi xuất hiện trước hành động có rủi ro.

## 11. Xử lý null, default và nullable

Giá trị null có thể làm cấu hình trở nên không rõ nghĩa nếu module không xác định rõ input nào bắt buộc và input nào được bỏ qua.

### 11.1. Dùng nullable = false cho input bắt buộc

~~~hcl
variable "region" {
  description = "Region triển khai"
  type        = string
  nullable    = false
}
~~~

`nullable = false` ngăn giá trị của chính biến ở cấp cao nhất là null. Nó không tự cấm mọi thuộc tính lồng nhau trong object hoặc mọi phần tử collection có giá trị null.

Nếu cần cấm null trong trường con, hãy dùng type/validation phù hợp cho cấu trúc đó.

### 11.2. Default và validation phải nhất quán

~~~hcl
variable "retention_days" {
  type        = number
  default     = 30
  nullable    = false

  validation {
    condition     = var.retention_days >= 7 && var.retention_days <= 365
    error_message = "retention_days phải nằm trong khoảng 7-365 ngày."
  }
}
~~~

Default 30 đáp ứng validation. Khi thay default, cần kiểm tra lại điều kiện để không tạo một cấu hình mặc định tự mâu thuẫn.

### 11.3. Phân biệt optional object attribute và null

Optional attribute với default giúp gán giá trị khi người gọi không cung cấp trường. Nếu cần phân biệt “không cung cấp” với “cố ý đặt null”, hãy thiết kế type và default cẩn thận, vì optional attribute có thể chuyển giá trị thiếu/null về default tùy cách khai báo.

Đừng dựa vào sự khác biệt này nếu module không thực sự cần nó. Giao diện đơn giản sẽ dễ dùng và dễ kiểm tra hơn.

## 12. Viết error_message hữu ích

Thông báo lỗi là một phần của giao diện module. Người dùng cần biết điều kiện nào thất bại và cách sửa.

Một thông báo tốt nên:

- Nêu tên input liên quan.
- Nêu giới hạn hoặc tập giá trị được chấp nhận.
- Dùng đơn vị rõ ràng nếu có.
- Tránh thuật ngữ nội bộ không được giải thích.
- Không chứa secret hoặc giá trị nhạy cảm.
- Có thể hành động được.

Ví dụ tốt:

~~~hcl
validation {
  condition     = var.port >= 1 && var.port <= 65535
  error_message = "port phải nằm trong khoảng 1-65535."
}
~~~

Ví dụ kém:

~~~hcl
validation {
  condition     = var.port >= 1 && var.port <= 65535
  error_message = "Invalid input."
}
~~~

Thông báo “Invalid input” không cho người dùng biết input nào sai và cần sửa ra sao.

### 12.1. Không đưa secret vào error message

Nếu biến chứa password, token hoặc private key, không nội suy giá trị đó vào error message. Đánh dấu `sensitive = true` giúp che giá trị trong một số đầu ra, nhưng không thay thế việc bảo vệ state và plan.

Validation nên mô tả quy tắc mà không tiết lộ giá trị:

~~~hcl
variable "api_token" {
  type      = string
  sensitive = true

  validation {
    condition     = length(trimspace(var.api_token)) > 0
    error_message = "api_token phải được cung cấp."
  }
}
~~~

## 13. Validation được đánh giá khi nào?

Terraform đánh giá variable validation khi giá trị của biến đã biết. Trong trường hợp giá trị còn unknown vì được truyền từ output của một resource hoặc một module khác, việc kiểm tra có thể được trì hoãn tới khi giá trị được xác định.

Điều này có nghĩa:

- Giá trị literal hoặc tfvars thường được kiểm tra trong plan.
- Giá trị lấy từ biểu thức phụ thuộc resource có thể chỉ biết ở giai đoạn sau.
- Validation không phải lúc nào cũng có thể báo lỗi ngay khi bắt đầu lệnh.
- Nếu điều kiện phụ thuộc trạng thái resource, precondition/postcondition có thể diễn đạt đúng vị trí hơn.

Không nên viết validation giả định mọi input luôn known tại thời điểm parse cấu hình.

### 13.1. Giá trị unknown và biểu thức an toàn

Khi dùng hàm có thể lỗi như `regex`, `cidrnetmask` hoặc truy cập phần tử list, dùng `can` hoặc cấu trúc điều kiện phù hợp để condition không phát sinh lỗi không cần thiết khi input không hợp lệ.

Ví dụ:

~~~hcl
validation {
  condition     = can(cidrnetmask(var.vpc_cidr))
  error_message = "vpc_cidr phải là IPv4 CIDR hợp lệ."
}
~~~

Với biểu thức phức tạp, tách thành nhiều validation block hoặc dùng local value khi phù hợp để dễ đọc. Không biến một condition thành đoạn xử lý dài khó kiểm thử.

## 14. Phân biệt validation, precondition, postcondition và check

Terraform có nhiều cơ chế kiểm tra, nhưng mỗi cơ chế có đối tượng và thời điểm khác nhau.

| Cơ chế | Đặt ở đâu | Kiểm tra điều gì | Khi thất bại |
|---|---|---|---|
| Variable validation | Trong variable block | Input người dùng truyền vào | Terraform báo lỗi và dừng thao tác liên quan |
| Preconditions | Trong lifecycle của resource/data source; output có precondition riêng | Giả định cần đúng trước khi thao tác hoặc công bố giá trị | Terraform báo lỗi |
| Postconditions | Trong lifecycle của resource/data source; output có postcondition riêng | Kết quả sau khi đọc/tạo/cập nhật đối tượng | Terraform báo lỗi |
| Check block | Ở cấp module | Điều kiện giám sát hoặc assertion về hệ thống | Phát cảnh báo; không chặn workflow như precondition |

### 14.1. Variable validation kiểm tra input

Dùng khi quy tắc gắn với giá trị người gọi truyền vào:

~~~hcl
variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1
    error_message = "instance_count phải lớn hơn hoặc bằng 1."
  }
}
~~~

### 14.2. Precondition kiểm tra giả định trước thao tác

Dùng khi điều kiện phụ thuộc vào resource hoặc data source:

~~~hcl
data "aws_subnet" "selected" {
  id = var.subnet_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_subnet.selected.id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.expected_vpc_id
      error_message = "Subnet phải thuộc VPC đã khai báo."
    }
  }
}
~~~

Trong thực tế, chọn biểu thức tham chiếu phù hợp với dependency và khả năng đánh giá của data source. Mục tiêu là xác nhận giả định về đối tượng được đọc trước khi cấu hình dựa vào nó.

### 14.3. Postcondition kiểm tra kết quả

Postcondition phù hợp khi cần xác nhận thuộc tính sau khi Terraform đọc hoặc tạo resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    postcondition {
      condition     = self.bucket == var.bucket_name
      error_message = "Tên bucket sau khi tạo phải khớp bucket_name."
    }
  }
}
~~~

Postcondition có thể dùng `self` để tham chiếu đối tượng đang được kiểm tra. Chọn điều kiện có ý nghĩa thực tế; không lặp lại những điều kiện mà provider schema đã bảo đảm nếu không tạo thêm giá trị.

### 14.4. Check block cho điều kiện giám sát

Check block phù hợp với assertion về hệ thống mà nhóm muốn quan sát:

~~~hcl
check "service_endpoint" {
  data "http" "health" {
    url = var.health_check_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Health endpoint không trả về HTTP 200."
  }
}
~~~

Check block có hành vi cảnh báo khi assertion thất bại và không thay thế validation/precondition cần chặn thao tác. Với điều kiện an toàn bắt buộc trước khi tạo resource, dùng cơ chế có tính chặn phù hợp.

## 15. Ví dụ hoàn chỉnh: validation cho module network

Ví dụ dưới đây kết hợp nhiều kiểu input và quy tắc. Nó yêu cầu Terraform 1.9.0 trở lên vì validation của `public_subnet_cidrs` tham chiếu biến `enable_public_subnets`.

~~~hcl
terraform {
  required_version = ">= 1.9.0, < 2.0.0"
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "vpc_cidr" {
  description = "IPv4 CIDR của VPC"
  type        = string
  nullable    = false

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là IPv4 CIDR hợp lệ."
  }
}

variable "enable_public_subnets" {
  description = "Có tạo public subnet hay không"
  type        = bool
  default     = false
}

variable "public_subnet_cidrs" {
  description = "CIDR của public subnet"
  type        = list(string)
  default     = []

  validation {
    condition = !var.enable_public_subnets || (
      length(var.public_subnet_cidrs) > 0 &&
      alltrue([
        for cidr in var.public_subnet_cidrs : can(cidrnetmask(cidr))
      ])
    )
    error_message = "Khi bật public subnet, cần ít nhất một IPv4 CIDR hợp lệ."
  }

  validation {
    condition     = length(distinct(var.public_subnet_cidrs)) == length(var.public_subnet_cidrs)
    error_message = "public_subnet_cidrs không được có CIDR trùng lặp."
  }
}

variable "tags" {
  description = "Tag áp dụng cho tài nguyên"
  type        = map(string)
  default     = {}

  validation {
    condition = alltrue([
      for key, value in var.tags :
      length(trimspace(key)) > 0 && length(trimspace(value)) > 0
    ])
    error_message = "Mỗi tag cần key và value không rỗng."
  }
}
~~~

Các validation trong ví dụ có vai trò riêng:

- `environment` giới hạn tập môi trường.
- `vpc_cidr` kiểm tra cú pháp IPv4 CIDR.
- `public_subnet_cidrs` kiểm tra điều kiện phụ thuộc vào cờ bật subnet và từng phần tử.
- Validation thứ hai kiểm tra CIDR trùng.
- `tags` không cho phép key/value rỗng.

Ví dụ chưa kiểm tra subnet nằm trong VPC CIDR hoặc không overlap với nhau. Đây là các quy tắc mạng cần kiểm tra bổ sung nếu module yêu cầu; không nên hiểu rằng CIDR parse thành công đồng nghĩa topology mạng đã hợp lệ.

## 16. Kiểm thử validation

Validation nên được kiểm thử với cả input hợp lệ và input không hợp lệ. Chỉ chạy `terraform validate` chưa đủ để chứng minh mọi giá trị đầu vào đều đáp ứng quy tắc.

### 16.1. Kiểm tra cấu hình

~~~bash
terraform fmt -recursive
terraform init -backend=false
terraform validate
~~~

Các lệnh này giúp kiểm tra định dạng, tải dependency cần thiết và tính hợp lệ của cấu hình. Chúng không thay thế việc chạy plan với các giá trị input đại diện.

### 16.2. Chạy plan với input hợp lệ

~~~bash
terraform plan -var-file="dev.tfvars"
~~~

Dùng tfvars đại diện cho môi trường. Nếu input validation đạt, Terraform tiếp tục lập plan; reviewer vẫn cần kiểm tra nội dung plan.

### 16.3. Kiểm tra input không hợp lệ

Có thể tạo bộ biến thử nghiệm chứa các trường hợp sai:

- Environment không nằm trong tập cho phép.
- Tên rỗng hoặc sai pattern.
- Số lượng bằng 0, âm hoặc không nguyên.
- CIDR sai cú pháp.
- List rỗng khi module yêu cầu có phần tử.
- List có phần tử trùng.
- `min_size` lớn hơn `max_size`.
- Production tắt backup.

Khi plan với các input đó, Terraform cần báo lỗi validation tương ứng. Không cần apply để kiểm tra input.

### 16.4. Dùng Terraform test

Terraform có framework `terraform test` để kiểm thử module bằng test file. Có thể tổ chức test cho trường hợp hợp lệ và kỳ vọng thất bại theo khả năng của phiên bản Terraform đang dùng.

Một bộ test nên xác nhận:

- Input hợp lệ được chấp nhận.
- Input sai bị từ chối.
- Error message đủ rõ.
- Default cũng thỏa mãn validation.
- Các tổ hợp biến quan trọng được kiểm tra.
- Thay đổi schema không vô tình làm nới hoặc siết quy tắc.

Khi dùng test, tránh kiểm thử chỉ một happy path. Các trường hợp biên thường phát hiện lỗi validation tốt hơn.

### 16.5. Đưa kiểm tra vào CI/CD

Một pipeline có thể chạy:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
terraform plan -var-file="dev.tfvars"
~~~

Cần chọn các bước phù hợp với repository và phiên bản Terraform. `terraform test` có thể cần provider/plugin và môi trường kiểm thử riêng. Plan cần credential nếu cấu hình truy cập cloud.

CI nên kiểm tra input ở các môi trường đại diện, nhưng không đưa secret vào log. Plan production vẫn cần approval theo chính sách triển khai.

## 17. Các lỗi thường gặp khi viết validation

### Chỉ dùng type constraint

`type = string` không bảo đảm tên có định dạng hợp lệ. Thêm validation cho quy tắc nội dung.

### Condition không trả về boolean

Condition phải là biểu thức boolean. Nếu hàm có thể lỗi, bọc bằng `can` hoặc dùng biểu thức phù hợp để tránh lỗi đánh giá không mong muốn.

### Regex quá phức tạp

Regex khó đọc và khó sửa. Dùng hàm chuyên dụng như `contains`, `startswith`, `length` khi đủ diễn đạt quy tắc.

### Error message không có hướng sửa

Thông báo chung chung khiến người dùng phải đọc HCL để đoán. Nêu input, giới hạn và đơn vị cụ thể.

### Default vi phạm validation

Khi thêm validation mới, kiểm tra cả default hiện có. Một module có thể tự lỗi ngay cả khi người dùng không truyền biến.

### Nhầm validation của biến với precondition

Quy tắc về giá trị input nên ở variable validation. Điều kiện về resource hoặc dữ liệu provider trả về nên ở precondition/postcondition phù hợp.

### Dùng cross-variable validation nhưng required_version quá thấp

Cross-variable references trong variable validation được hỗ trợ từ Terraform 1.9.0. Nếu module cần khả năng này, khai báo mức tối thiểu tương ứng hoặc chuyển quy tắc sang cơ chế phù hợp với phiên bản cũ.

### Giả định validation luôn chạy ngay lúc plan bắt đầu

Giá trị unknown có thể làm validation bị trì hoãn. Nếu điều kiện cần đánh giá sau khi resource được đọc hoặc tạo, xem xét precondition/postcondition.

### Coi check block như điều kiện chặn

Check block phát cảnh báo khi assertion thất bại và không thay thế variable validation hoặc precondition cần dừng thao tác.

### Validation trùng lặp hoặc quá chặt

Quy tắc lặp lại ở nhiều tầng dễ lệch nhau. Đặt điều kiện gần input sở hữu nó và chỉ thêm kiểm tra ở tầng khác khi có lý do.

### Dùng validation để thay thế chính sách bảo mật

Kiểm tra một port hoặc CIDR không chứng minh cấu hình an toàn. Cần kết hợp policy, IAM, network review và kiểm thử thực tế.

## 18. Checklist review input validation

Trước khi merge module có input mới hoặc thay đổi validation, kiểm tra:

- [ ] Type constraint phản ánh đúng hình dạng dữ liệu.
- [ ] Mọi input bắt buộc có mô tả rõ.
- [ ] String được kiểm tra rỗng, độ dài hoặc pattern khi cần.
- [ ] Number có giới hạn và yêu cầu số nguyên khi phù hợp.
- [ ] List/map kiểm tra số lượng, key và phần tử.
- [ ] Object kiểm tra quan hệ giữa các thuộc tính.
- [ ] CIDR và port được kiểm tra theo đúng loại dữ liệu.
- [ ] Cross-variable validation yêu cầu Terraform 1.9.0+ nếu được dùng.
- [ ] nullable/default nhất quán với validation.
- [ ] Error message nêu rõ điều kiện và cách sửa.
- [ ] Error message không tiết lộ secret.
- [ ] Có test cho giá trị hợp lệ, không hợp lệ và trường hợp biên.
- [ ] Không nhầm variable validation với precondition, postcondition hoặc check.
- [ ] CI kiểm tra cấu hình và input đại diện trước khi apply.

## 19. Ghi nhớ

Type constraint xác định hình dạng dữ liệu; variable validation kiểm tra nội dung và quy tắc nghiệp vụ. Dùng validation cho tên, tập giá trị, giới hạn số, tính duy nhất của list, key/value của map, cấu trúc object, CIDR và quan hệ giữa các input.

Condition phải trả về boolean và error_message cần nói rõ cách sửa. `nullable = false` kiểm soát null ở cấp biến, còn default cũng phải đáp ứng mọi validation. Từ Terraform 1.9.0, variable validation có thể tham chiếu biến khác; với phiên bản cũ, dùng object input hoặc đặt quy tắc ở precondition phù hợp.

Chọn cơ chế kiểm tra theo đúng đối tượng: variable validation cho input, precondition cho giả định trước thao tác, postcondition cho kết quả và check block cho điều kiện giám sát. Kiểm thử cả trường hợp hợp lệ lẫn không hợp lệ bằng plan/test trong CI, sau đó review plan trước khi apply hạ tầng.
