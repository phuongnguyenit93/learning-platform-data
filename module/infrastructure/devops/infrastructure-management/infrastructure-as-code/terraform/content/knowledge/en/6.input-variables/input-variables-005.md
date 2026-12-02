# Thiết kế biến object và map cho cấu hình nhiều tài nguyên

Khi một dự án Terraform quản lý nhiều tài nguyên có cấu trúc tương tự, việc tạo một biến riêng cho từng tài nguyên khiến cấu hình dài, khó mở rộng và dễ thiếu nhất quán. Biến kiểu **object** và **map** cho phép gom các giá trị liên quan thành một cấu trúc có thể kiểm tra kiểu, truyền vào module và duyệt bằng **for_each**.

Bài học này tập trung vào cách chọn giữa object và map, thiết kế các kiểu lồng nhau như **map(object(...))**, khai báo thuộc tính tùy chọn, kiểm tra dữ liệu đầu vào và dùng các cấu trúc đó để quản lý nhiều tài nguyên. Ví dụ xuyên suốt sử dụng một object triển khai chứa thông tin môi trường và một map các dịch vụ cần tạo.

## 1. Vì sao cần object và map?

Giả sử một hệ thống cần tạo nhiều máy ảo. Mỗi máy có tên, loại instance, subnet và một số tag riêng. Nếu khai báo biến riêng cho từng máy, cấu hình sẽ nhanh chóng phình to:

~~~hcl
variable "api_instance_type" {
  type = string
}

variable "api_subnet_id" {
  type = string
}

variable "worker_instance_type" {
  type = string
}

variable "worker_subnet_id" {
  type = string
}
~~~

Cách này buộc người viết phải thêm nhiều biến mỗi khi có tài nguyên mới. Các giá trị cùng mô tả một đối tượng cũng bị tách rời, khiến việc truyền dữ liệu vào module và lặp resource trở nên phức tạp.

Thay vào đó, có thể gom các thuộc tính của một máy vào object, rồi dùng map để lưu nhiều máy theo tên:

~~~hcl
variable "instances" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))
}
~~~

Một giá trị đầu vào có thể chứa nhiều instance:

~~~hcl
instances = {
  api = {
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
  }

  worker = {
    instance_type = "t3.medium"
    subnet_id     = "subnet-0abcdef0123456789"
  }
}
~~~

Map cung cấp khóa để định danh từng instance; object cung cấp cấu trúc thuộc tính thống nhất cho mỗi phần tử. Terraform có thể duyệt map để tạo một resource cho mỗi khóa.

## 2. Phân biệt map và object

Map và object đều lưu dữ liệu theo cặp khóa – giá trị, nhưng chúng phục vụ hai mục đích khác nhau.

| Tiêu chí | map | object |
|---|---|---|
| Khóa | Các khóa chuỗi có thể thay đổi theo dữ liệu đầu vào | Tên thuộc tính được xác định trong kiểu |
| Cấu trúc | Mọi giá trị trong map phải có cùng một kiểu phần tử | Mỗi thuộc tính có thể có kiểu riêng |
| Số lượng thuộc tính | Có thể có nhiều khóa tùy dữ liệu | Có tập thuộc tính được khai báo trước |
| Mục đích | Lưu tập hợp phần tử cùng loại được định danh bằng khóa | Mô tả một cấu trúc dữ liệu có schema rõ ràng |
| Ví dụ | Tên dịch vụ ánh xạ tới cấu hình dịch vụ | Cấu hình triển khai gồm region, environment và tags |

### 2.1. map(T): tập hợp khóa có giá trị cùng kiểu

Cú pháp kiểu tổng quát:

~~~hcl
map(TYPE)
~~~

Ví dụ map các chuỗi:

~~~hcl
variable "subnet_ids" {
  description = "Subnet ID theo tên khu vực"
  type        = map(string)

  default = {
    public_a  = "subnet-0123456789abcdef0"
    private_a = "subnet-0abcdef0123456789"
  }
}
~~~

Cấu hình có thể truy cập một giá trị theo khóa:

~~~hcl
locals {
  public_subnet_id = var.subnet_ids["public_a"]
}
~~~

Các giá trị của **map(string)** đều phải chuyển đổi được về kiểu string. Một map không phù hợp nếu mỗi khóa cần chứa một cấu trúc có nhiều thuộc tính với kiểu khác nhau.

### 2.2. object({...}): cấu trúc có thuộc tính được định nghĩa trước

Cú pháp:

~~~hcl
object({
  ATTRIBUTE_NAME = TYPE
  ...
})
~~~

Ví dụ:

~~~hcl
variable "deployment" {
  type = object({
    region      = string
    environment = string
    replica     = number
    enabled     = bool
  })
}
~~~

Một giá trị object tương ứng:

~~~hcl
deployment = {
  region      = "ap-southeast-1"
  environment = "dev"
  replica     = 2
  enabled     = true
}
~~~

Mỗi thuộc tính có kiểu riêng. Cấu trúc này phù hợp khi module cần một hợp đồng đầu vào ổn định, ví dụ thông tin môi trường, cấu hình kết nối hoặc thông số triển khai.

Tên thuộc tính và kiểu dữ liệu phải được khai báo trong type constraint. Khi Terraform chuyển đổi dữ liệu đầu vào sang object có kiểu cụ thể, các thuộc tính không có trong schema đích có thể bị loại bỏ. Vì vậy, cần khai báo đầy đủ những thuộc tính mà module thực sự sử dụng và không dựa vào các khóa ngoài schema.

### 2.3. map(object({...})): nhiều phần tử cùng một cấu trúc

Đây là kiểu rất hữu ích khi cần tạo nhiều tài nguyên cùng loại:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
    port          = number
  }))
}
~~~

Map cho phép thêm hoặc xóa dịch vụ bằng cách thay đổi dữ liệu đầu vào. Mỗi phần tử vẫn phải tuân theo object schema đã khai báo.

Ví dụ:

~~~hcl
services = {
  api = {
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
    port          = 8080
  }

  worker = {
    instance_type = "t3.medium"
    subnet_id     = "subnet-0abcdef0123456789"
    port          = 9090
  }
}
~~~

Kiểu **map(object(...))** kết hợp hai đặc tính: khóa map linh hoạt để định danh nhiều phần tử, còn schema object giữ cấu trúc của từng phần tử nhất quán.

### 2.4. object lồng map

Có thể dùng object cho cấu trúc cấp cao và map cho nhóm tài nguyên có số lượng linh hoạt:

~~~hcl
variable "deployment" {
  type = object({
    region      = string
    environment = string
    tags        = map(string)
    services    = map(object({
      instance_type = string
      subnet_id     = string
    }))
  })
}
~~~

Trong ví dụ này, **region**, **environment** và **tags** là các thuộc tính cố định của một lần triển khai. **services** là map có thể chứa số lượng dịch vụ khác nhau.

Đây là mẫu thiết kế thường gặp: object bên ngoài xác định hợp đồng cấu hình của module; map bên trong đại diện cho tập tài nguyên cần lặp.

## 3. Khai báo thuộc tính tùy chọn với optional()

Không phải mọi phần tử đều cần cung cấp tất cả thuộc tính. Terraform hỗ trợ **optional()** trong object type constraint để khai báo thuộc tính có thể bỏ qua.

Cú pháp:

~~~hcl
optional(TYPE)
optional(TYPE, DEFAULT)
~~~

- **optional(TYPE)** cho phép bỏ qua thuộc tính; nếu không có giá trị, thuộc tính nhận **null**.
- **optional(TYPE, DEFAULT)** cho phép bỏ qua thuộc tính và dùng giá trị mặc định đã khai báo. Giá trị mặc định cũng được dùng khi thuộc tính nhận **null**.

Tính năng optional object attributes có từ Terraform 1.3.0. Dự án sử dụng cú pháp này cần đặt ràng buộc phiên bản Terraform tương ứng.

Ví dụ:

~~~hcl
variable "service" {
  type = object({
    name        = string
    instance_type = optional(string, "t3.micro")
    enabled     = optional(bool, true)
    description = optional(string)
  })
}
~~~

Khi người dùng chỉ truyền:

~~~hcl
service = {
  name = "api"
}
~~~

Terraform áp dụng giá trị mặc định cho **instance_type** và **enabled**. Thuộc tính **description** không có default nên nhận **null**.

Có thể dùng giá trị tùy chọn trong biểu thức:

~~~hcl
locals {
  description = var.service.description == null ? "No description" : var.service.description
}
~~~

Nếu có thể, nên khai báo default ngay trong **optional()** để các biểu thức phía sau đơn giản hơn:

~~~hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string, "No description")
  })
}
~~~

### 3.1. Thuộc tính tùy chọn lồng nhau

Một object có thể chứa map tùy chọn, hoặc map có các phần tử là object với thuộc tính tùy chọn:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
    enabled       = optional(bool, true)
    tags          = optional(map(string), {})
  }))

  default = {}
}
~~~

Mỗi dịch vụ bắt buộc khai báo **instance_type** và **subnet_id**. Nếu không truyền **enabled**, Terraform xem dịch vụ là được bật. Nếu không truyền **tags**, Terraform dùng map rỗng.

Nhờ đặt default cho thuộc tính tùy chọn, resource có thể tham chiếu trực tiếp **each.value.enabled** và **each.value.tags** mà không cần xử lý riêng trường hợp null.

## 4. Kiểm tra dữ liệu đầu vào bằng validation

Type constraint kiểm tra hình dạng và kiểu dữ liệu. Tuy nhiên, một giá trị có kiểu đúng vẫn có thể không hợp lệ về nghiệp vụ. Ví dụ, tên môi trường có thể là một chuỗi bất kỳ nhưng hệ thống chỉ cho phép **dev**, **staging** và **prod**.

Khối **validation** trong biến đầu vào giúp kiểm tra các quy tắc đó và trả về thông báo dễ hiểu.

### 4.1. Kiểm tra thuộc tính của object

~~~hcl
variable "deployment" {
  type = object({
    environment = string
    region      = string
  })

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.deployment.environment
    )
    error_message = "environment phải là dev, staging hoặc prod."
  }

  validation {
    condition     = length(trimspace(var.deployment.region)) > 0
    error_message = "region không được để trống."
  }
}
~~~

**contains(list, value)** kiểm tra một giá trị có nằm trong danh sách hay không. **trimspace()** loại bỏ khoảng trắng ở hai đầu chuỗi trước khi kiểm tra độ dài.

### 4.2. Kiểm tra mọi phần tử trong map(object)

Có thể dùng biểu thức **for** để duyệt từng phần tử, sau đó dùng **alltrue()** để xác nhận tất cả điều kiện đều đúng:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))

  default = {}

  validation {
    condition = alltrue([
      for name, service in var.services :
      length(trimspace(name)) > 0 &&
      try(length(trimspace(service.instance_type)) > 0, false) &&
      try(length(trimspace(service.subnet_id)) > 0, false)
    ])

    error_message = "Mỗi service phải có tên, instance_type và subnet_id hợp lệ."
  }
}
~~~

Cách kiểm tra hoạt động như sau:

1. Biểu thức **for** duyệt từng cặp khóa và object trong map.
2. Mỗi phần tử tạo ra một kết quả boolean.
3. **alltrue()** trả về true khi mọi kết quả đều true.
4. Nếu có phần tử không đạt điều kiện, Terraform báo **error_message**.

**alltrue([])** trả về true. Vì vậy, map rỗng được chấp nhận trong ví dụ này. Nếu module yêu cầu ít nhất một dịch vụ, hãy bổ sung điều kiện **length(var.services) > 0**.

### 4.3. Kết hợp nhiều validation

Một biến có thể có nhiều khối **validation**, mỗi khối kiểm tra một nhóm quy tắc. Nên tách các điều kiện độc lập để thông báo lỗi chỉ rõ vấn đề, thay vì gộp tất cả thành một biểu thức khó đọc.

Có thể kiểm tra:

- Giá trị thuộc một danh sách được cho phép.
- Chuỗi không rỗng sau khi loại bỏ khoảng trắng.
- Số lượng phần tử nằm trong giới hạn.
- Mỗi phần tử trong map có các thuộc tính bắt buộc.
- CIDR hoặc định dạng dữ liệu phù hợp với yêu cầu.

Validation kiểm tra dữ liệu đầu vào trong Terraform. Nó không thay thế kiểm tra quyền truy cập, khả năng tồn tại của subnet hoặc sự hỗ trợ của loại instance trên region đích.

## 5. Dùng map(object) để tạo nhiều tài nguyên với for_each

Khi một map có các khóa ổn định, **for_each** có thể tạo một instance resource cho mỗi phần tử. Mỗi instance được truy cập qua **each.key** và **each.value**.

Ví dụ khai báo biến:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
    enabled       = optional(bool, true)
    tags          = optional(map(string), {})
  }))

  default = {}
}

variable "ami_id" {
  description = "AMI ID dùng cho các EC2 instance"
  type        = string
}

variable "common_tags" {
  description = "Tag áp dụng cho mọi dịch vụ"
  type        = map(string)
  default     = {}
}
~~~

Dùng **for_each** để tạo instance:

~~~hcl
resource "aws_instance" "service" {
  for_each = {
    for name, service in var.services :
    name => service
    if service.enabled
  }

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = merge(var.common_tags, each.value.tags, {
    Name = each.key
  })
}
~~~

Trong resource:

- **for_each** nhận một map chỉ gồm những dịch vụ có **enabled = true**.
- **each.key** là tên dịch vụ, ví dụ **api** hoặc **worker**.
- **each.value.instance_type** lấy loại EC2 instance.
- **each.value.subnet_id** chọn subnet cho instance.
- **merge()** kết hợp tag chung, tag riêng và tag **Name** theo khóa map.

Kết quả được lưu trong state với địa chỉ dạng **aws_instance.service["api"]**. Khóa map trở thành một phần của địa chỉ resource, vì vậy tên khóa nên ổn định và mang ý nghĩa nghiệp vụ. Đổi khóa có thể khiến Terraform xem instance cũ bị loại bỏ và instance mới được tạo, trừ khi thực hiện quy trình chuyển địa chỉ state phù hợp.

Các khóa của **for_each** phải xác định được ở thời điểm plan. Không dùng ID chỉ có sau apply làm khóa map; hãy dùng tên hoặc định danh đã biết trước để Terraform xác định tập instance cần tạo.

### 5.1. Lấy kết quả thành map output

Có thể công bố ID của tất cả instance qua output:

~~~hcl
output "service_instance_ids" {
  description = "EC2 instance ID theo tên dịch vụ"
  value = {
    for name, instance in aws_instance.service :
    name => instance.id
  }
}
~~~

Output trả về map có cùng khóa dịch vụ và giá trị là ID của instance tương ứng. Module gọi có thể dùng output này để kết nối với các thành phần khác.

### 5.2. Kết hợp map với merge và biểu thức for

Ngoài tạo resource, biểu thức **for** có thể chuyển đổi dữ liệu trước khi truyền vào module:

~~~hcl
locals {
  service_names = keys(var.services)

  enabled_services = {
    for name, service in var.services :
    name => service
    if service.enabled
  }

  service_tags = {
    for name, service in var.services :
    name => merge(var.common_tags, service.tags, {
      Name = name
    })
  }
}
~~~

**keys()** lấy danh sách khóa; **for** lọc phần tử hoặc tạo map mới; **merge()** kết hợp các map tag. Nên dùng local có tên rõ ràng để diễn đạt từng bước biến đổi và tái sử dụng kết quả.

## 6. Ví dụ hoàn chỉnh: cấu hình triển khai nhiều dịch vụ

Ví dụ này dùng một object cấp cao chứa region, môi trường, tag chung và map dịch vụ. Mỗi dịch vụ có cấu hình EC2 riêng và có thể được bật hoặc tắt.

### 6.1. Khai báo biến

Tệp **variables.tf**:

~~~hcl
variable "ami_id" {
  description = "AMI ID hợp lệ trong AWS region được chọn"
  type        = string
}

variable "deployment" {
  description = "Cấu hình triển khai và danh sách dịch vụ"
  nullable    = false

  type = object({
    region      = string
    environment = string
    common_tags = optional(map(string), {})

    services = map(object({
      instance_type = string
      subnet_id     = string
      enabled       = optional(bool, true)
      tags          = optional(map(string), {})
    }))
  })

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.deployment.environment
    )
    error_message = "environment phải là dev, staging hoặc prod."
  }

  validation {
    condition     = length(trimspace(var.deployment.region)) > 0
    error_message = "region không được để trống."
  }

  validation {
    condition = alltrue([
      for name, service in var.deployment.services :
      length(trimspace(name)) > 0 &&
      try(length(trimspace(service.instance_type)) > 0, false) &&
      try(length(trimspace(service.subnet_id)) > 0, false)
    ])

    error_message = "Mỗi dịch vụ phải có tên, instance_type và subnet_id hợp lệ."
  }
}
~~~

**nullable = false** yêu cầu toàn bộ biến **deployment** phải có giá trị. Các thuộc tính **common_tags**, **enabled** và **tags** có default nên người gọi có thể bỏ qua chúng.

### 6.2. Cấu hình provider và resource

Tệp **main.tf**:

~~~hcl
terraform {
  required_version = ">= 1.3.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.deployment.region
}

locals {
  enabled_services = {
    for name, service in var.deployment.services :
    name => service
    if service.enabled
  }
}

resource "aws_instance" "service" {
  for_each = local.enabled_services

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = merge(var.deployment.common_tags, each.value.tags, {
    Name        = each.key
    Environment = var.deployment.environment
    ManagedBy   = "terraform"
  })
}

output "instance_ids" {
  description = "Instance ID theo tên dịch vụ đang bật"
  value = {
    for name, instance in aws_instance.service :
    name => instance.id
  }
}
~~~

Resource **aws_instance.service** chỉ tạo instance cho các phần tử có **enabled = true**. Khi thay đổi cấu hình map, Terraform có thể thêm, cập nhật hoặc loại bỏ instance tương ứng trong plan.

### 6.3. Cung cấp dữ liệu trong terraform.tfvars

Tệp **terraform.tfvars**:

~~~hcl
ami_id = "ami-0123456789abcdef0"

deployment = {
  region      = "ap-southeast-1"
  environment = "dev"

  common_tags = {
    Project = "commerce"
    Owner   = "platform-team"
  }

  services = {
    api = {
      instance_type = "t3.small"
      subnet_id     = "subnet-0123456789abcdef0"

      tags = {
        Component = "api"
      }
    }

    worker = {
      instance_type = "t3.medium"
      subnet_id     = "subnet-0abcdef0123456789"
      enabled       = false
    }
  }
}
~~~

Các ID trong ví dụ là giá trị minh họa. Khi thực hành, thay AMI ID và subnet ID bằng giá trị thực sự tồn tại trong tài khoản và region đang dùng. Terraform cần thông tin xác thực AWS có quyền phù hợp. Lệnh **terraform plan** giúp xem trước instance nào sẽ được tạo; chỉ apply sau khi xác nhận tài khoản, region, chi phí và thay đổi dự kiến.

Với dữ liệu mẫu, **api** được bật nên xuất hiện trong map resource sau khi lọc. **worker** có **enabled = false** nên không được tạo. Nếu bỏ thuộc tính **enabled** khỏi **api**, giá trị mặc định **true** được sử dụng.

## 7. Truyền object và map vào module con

Module giúp đóng gói logic hạ tầng và tái sử dụng giữa nhiều root module. Biến object và map tạo thành giao diện đầu vào rõ ràng cho module.

Ví dụ root module truyền cấu hình triển khai cho module **compute**:

~~~hcl
module "compute" {
  source = "./modules/compute"

  ami_id     = var.ami_id
  deployment = var.deployment
}
~~~

Module con khai báo biến có cùng cấu trúc cần thiết:

~~~hcl
variable "deployment" {
  type = object({
    region      = string
    environment = string
    common_tags = optional(map(string), {})

    services = map(object({
      instance_type = string
      subnet_id     = string
      enabled       = optional(bool, true)
      tags          = optional(map(string), {})
    }))
  })
}
~~~

Việc truyền toàn bộ object giúp module con nhận một cấu hình nhất quán. Nếu module con chỉ cần một phần dữ liệu, có thể thiết kế input nhỏ hơn để giảm phụ thuộc vào cấu trúc bên ngoài. Không nên sao chép quá nhiều thuộc tính không sử dụng vào giao diện module.

## 8. Chọn cấu trúc dữ liệu phù hợp

Có thể dùng các quy tắc sau để chọn kiểu:

| Nhu cầu | Kiểu phù hợp | Ví dụ |
|---|---|---|
| Một tập hợp khóa có giá trị cùng kiểu | **map(string)** hoặc **map(number)** | Map subnet ID, port, CIDR |
| Một đối tượng có các thuộc tính cố định, khác kiểu | **object({...})** | Region, environment, replica |
| Nhiều tài nguyên cùng schema | **map(object({...}))** | Nhiều EC2 instance hoặc dịch vụ |
| Một cấu hình cấp cao chứa nhiều nhóm dữ liệu | **object({...})** với map lồng nhau | Deployment có services và common_tags |
| Một danh sách có thứ tự và có thể lặp giá trị | **list(TYPE)** | Danh sách CIDR hoặc tên AZ |
| Một tập hợp không cần thứ tự và không lặp | **set(TYPE)** | Tập tên nhóm hoặc ID duy nhất |

Không nên chọn **map(any)** chỉ vì muốn chấp nhận mọi cấu trúc. Trong type constraint, **any** là một placeholder để Terraform tìm kiểu phù hợp cho giá trị; nó không biến map thành một vùng chứa tùy ý các kiểu không liên quan. Khi cấu trúc đã biết, hãy khai báo kiểu cụ thể để lỗi đầu vào được phát hiện sớm và giao diện module dễ hiểu.

## 9. Các lỗi thường gặp khi thiết kế object và map

### Các phần tử trong map không cùng cấu trúc

Nếu khai báo **map(object({...}))**, mỗi phần tử cần đáp ứng object schema. Một dịch vụ thiếu thuộc tính bắt buộc hoặc có kiểu sai sẽ làm Terraform từ chối giá trị đầu vào. Hãy dùng **optional()** cho thuộc tính thực sự có thể bỏ qua và đặt default có chủ đích.

### Dùng map khi cần một cấu trúc có schema cố định

Nếu cấu hình luôn có các thuộc tính **region**, **environment** và **services**, một object cấp cao thường thể hiện hợp đồng rõ hơn một map không mô tả được kiểu từng trường.

### Dùng object cho danh sách khóa thay đổi thường xuyên

Nếu mỗi khóa là một tài nguyên mới do người dùng thêm hoặc xóa, map thường phù hợp hơn. Object phù hợp với một tập thuộc tính cố định.

### Quên xử lý thuộc tính optional nhận null

Với **optional(TYPE)** không có default, thuộc tính bị bỏ qua sẽ nhận **null**. Nếu resource cần giá trị cụ thể, hãy dùng **optional(TYPE, DEFAULT)** hoặc xử lý null bằng biểu thức điều kiện hay hàm phù hợp.

### Dùng khóa map không ổn định cho for_each

Khóa map trở thành một phần địa chỉ resource trong state. Nếu khóa thay đổi theo ID được tạo sau apply hoặc theo dữ liệu dễ thay đổi, Terraform có thể xem đó là resource khác. Ưu tiên khóa có ý nghĩa nghiệp vụ và ổn định như **api**, **worker**, **database**.

### Không kiểm tra dữ liệu trước khi tạo resource

Kiểu string không đảm bảo subnet ID tồn tại hoặc instance type được hỗ trợ trong region. Dùng validation để kiểm tra quy tắc có thể kiểm tra từ đầu vào; dùng plan và provider để phát hiện các vấn đề liên quan đến nền tảng.

### Gộp map tag sai thứ tự

Trong **merge(map1, map2, ...)**, giá trị ở map sau ghi đè khóa trùng ở map trước. Đặt thứ tự có chủ đích để xác định tag nào có quyền ưu tiên. Ví dụ, tag **Name** do module sinh có thể được đặt cuối để đảm bảo nhất quán.

## 10. Bảo vệ dữ liệu đầu vào và state

Object và map có thể chứa nhiều loại dữ liệu, kể cả thông tin nhạy cảm. Nếu biến chứa secret, có thể đánh dấu **sensitive = true** để Terraform che giá trị trong một số đầu ra CLI:

~~~hcl
variable "service_secrets" {
  description = "Thông tin bí mật được cấp cho dịch vụ"
  type        = map(string)
  sensitive   = true
}
~~~

Nhãn **sensitive** chỉ kiểm soát cách Terraform hiển thị giá trị trong các đầu ra được hỗ trợ. Giá trị vẫn có thể được lưu trong state hoặc plan file. Vì vậy, cần bảo vệ backend, plan artifact và quyền truy cập repository.

Không nên đánh dấu toàn bộ map dùng làm khóa **for_each** là sensitive nếu Terraform cần hiển thị hoặc xác định khóa resource từ map đó. Tách secret thành biến riêng, chỉ truyền vào đúng thuộc tính cần dùng và giới hạn quyền đọc state.

Đối với dữ liệu không bí mật, hãy giới hạn schema, xác thực đầu vào và tránh lưu các trường không cần thiết. Cấu trúc object rõ ràng giúp người gọi biết chính xác dữ liệu nào được module tiếp nhận.

## 11. Quy trình thiết kế biến cho module nhiều tài nguyên

Khi thiết kế giao diện đầu vào, có thể thực hiện theo thứ tự:

1. Xác định thuộc tính dùng chung cho toàn bộ lần triển khai, ví dụ region, environment và common tags.
2. Xác định nhóm tài nguyên có thể tăng hoặc giảm số lượng, rồi mô hình hóa thành map.
3. Mô tả cấu trúc của mỗi phần tử bằng object với type constraint cụ thể.
4. Chọn thuộc tính bắt buộc và thuộc tính tùy chọn; chỉ đặt default khi có giá trị mặc định hợp lý.
5. Viết validation cho quy tắc nghiệp vụ có thể kiểm tra trước khi gọi provider.
6. Dùng **for_each** với khóa ổn định để tạo các resource.
7. Dùng **merge**, **for** và local value để chuẩn hóa dữ liệu chung và dữ liệu riêng.
8. Công bố output dưới dạng map để module gọi có thể tham chiếu theo khóa.
9. Chạy **terraform fmt**, **terraform validate** và **terraform plan** để kiểm tra cấu hình cũng như tác động dự kiến.

Một giao diện tốt cho phép người gọi thêm một phần tử mới bằng cách cập nhật dữ liệu đầu vào, trong khi cấu trúc resource và module vẫn giữ nguyên.

## 12. Ghi nhớ

**object** mô tả một cấu trúc có các thuộc tính và kiểu dữ liệu được xác định trước. **map(T)** mô tả một tập hợp khóa linh hoạt với các giá trị cùng kiểu. **map(object({...}))** kết hợp hai ý tưởng: mỗi khóa định danh một tài nguyên, còn object định nghĩa các thuộc tính mà tài nguyên đó cần.

Khi thiết kế cấu hình nhiều tài nguyên, hãy dùng object cho hợp đồng cấu hình, map cho tập phần tử có số lượng thay đổi, **optional()** cho thuộc tính có thể bỏ qua và validation cho quy tắc đầu vào. Khi kết hợp với **for_each**, các cấu trúc này giúp module Terraform mở rộng dễ dàng mà vẫn giữ kiểu dữ liệu, địa chỉ resource và luồng cấu hình rõ ràng.
