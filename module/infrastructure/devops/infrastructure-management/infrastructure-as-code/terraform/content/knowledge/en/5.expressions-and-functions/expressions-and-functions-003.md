# Dùng for expression để biến đổi list, set và map

## 1. Vì sao cần for expression?

Trong cấu hình Terraform, dữ liệu hạ tầng thường được biểu diễn dưới dạng collection: danh sách subnet, tập hợp khu vực triển khai, hoặc map chứa cấu hình của từng dịch vụ. Khi đầu vào thay đổi, việc khai báo thủ công từng giá trị đầu ra dễ tạo ra cấu hình dài, lặp lại và khó đồng bộ.

HCL cung cấp **for expression** để duyệt qua các phần tử của một collection và tạo ra một collection mới. Có thể dùng nó để chuẩn hóa tên, trích xuất thuộc tính, lọc phần tử theo điều kiện, đổi cấu trúc dữ liệu hoặc nhóm nhiều phần tử theo cùng một khóa.

Trong Terraform, for expression thường xuất hiện trong block `locals`, giá trị của input variable, argument của resource hoặc khi chuẩn bị dữ liệu cho `for_each`. Nó giúp mô tả cách chuyển đổi dữ liệu ngay trong cấu hình, đồng thời để Terraform theo dõi các tham chiếu và quan hệ phụ thuộc liên quan.

Bài học này tập trung vào cách dùng for expression với ba collection phổ biến:

- **list:** danh sách có thứ tự, có thể chứa giá trị trùng lặp.
- **set:** tập hợp không có thứ tự cố định và không giữ các phần tử trùng lặp.
- **map:** tập hợp các cặp khóa và giá trị, mỗi khóa là duy nhất.

## 2. Cú pháp cơ bản của for expression

For expression có hai dạng kết quả chính: dạng dấu ngoặc vuông tạo tuple và dạng dấu ngoặc nhọn tạo object.

**Dạng tạo tuple:**

```hcl
[for value in collection : result_expression]
```

**Dạng tạo object:**

```hcl
{
  for key, value in collection : result_key => result_value
}
```

Trong đó:

- `collection` là list, tuple, set, map hoặc object cần duyệt.
- `value` nhận giá trị của phần tử hiện tại.
- `key` nhận chỉ số hoặc khóa của phần tử khi collection có chỉ số hoặc khóa.
- `result_expression` xác định giá trị được thêm vào tuple kết quả.
- `result_key => result_value` xác định khóa và giá trị của object kết quả.

Có thể thêm mệnh đề `if` ở cuối để chỉ giữ những phần tử thỏa mãn điều kiện:

```hcl
[for value in collection : result_expression if condition]
```

Với object expression, mệnh đề lọc được đặt sau biểu thức giá trị:

```hcl
{
  for key, value in collection : result_key => result_value
  if condition
}
```

For expression không thực hiện lệnh thay đổi tài nguyên. Nó chỉ tạo ra giá trị từ dữ liệu đầu vào; Terraform sử dụng giá trị đó trong các phần cấu hình khác.

## 3. Biến đổi list

List lưu các phần tử theo thứ tự. Khi duyệt list, có thể nhận cả chỉ số và giá trị:

```hcl
locals {
  services = ["Web", "API", "Worker"]

  normalized_services = [
    for service in local.services : lower(service)
  ]

  numbered_services = [
    for index, service in local.services : "${index + 1}-${service}"
  ]
}
```

Kết quả:

- `normalized_services` là `["web", "api", "worker"]`.
- `numbered_services` là `["1-Web", "2-API", "3-Worker"]`.

Chỉ số của list bắt đầu từ 0. Trong ví dụ, cộng thêm 1 để hiển thị số thứ tự theo cách đếm thông thường.

### Trích xuất thuộc tính từ list object

Trong cấu hình hạ tầng, một list thường chứa nhiều object có cùng cấu trúc. Ví dụ, mỗi subnet có tên, dải CIDR và khu vực:

```hcl
variable "subnets" {
  type = list(object({
    name = string
    cidr = string
    zone = string
  }))
}

locals {
  subnet_names = [
    for subnet in var.subnets : subnet.name
  ]

  subnet_cidrs = [
    for subnet in var.subnets : subnet.cidr
  ]
}
```

Với đầu vào:

```hcl
subnets = [
  {
    name = "public-a"
    cidr = "10.20.1.0/24"
    zone = "ap-southeast-1a"
  },
  {
    name = "private-a"
    cidr = "10.20.2.0/24"
    zone = "ap-southeast-1a"
  }
]
```

Hai expression tạo ra danh sách tên subnet và danh sách CIDR tương ứng. Thứ tự phần tử trong kết quả giữ nguyên thứ tự của list đầu vào.

### Lọc phần tử trong list

Đặt điều kiện `if` sau expression để loại bỏ những phần tử không phù hợp:

```hcl
variable "services" {
  type = list(object({
    name    = string
    enabled = bool
  }))
}

locals {
  enabled_service_names = [
    for service in var.services : service.name
    if service.enabled
  ]
}
```

Chỉ những dịch vụ có `enabled = true` mới xuất hiện trong kết quả. Thứ tự của các phần tử được giữ theo list đầu vào.

### Biến đổi đồng thời và lọc

Có thể kết hợp function và điều kiện trong cùng một expression:

```hcl
locals {
  normalized_names = [
    for service in var.services : lower(trimspace(service.name))
    if service.enabled && trimspace(service.name) != ""
  ]
}
```

Mỗi tên được loại bỏ khoảng trắng ở hai đầu bằng `trimspace`, chuyển thành chữ thường bằng `lower`, và chỉ giữ lại khi dịch vụ được bật và tên không rỗng.

## 4. Biến đổi set

Set là collection chỉ giữ các phần tử duy nhất và không cam kết thứ tự như list. Set thường hữu ích khi chỉ quan tâm một giá trị có xuất hiện hay không, chẳng hạn danh sách các khu vực hoặc nhóm bảo mật cần áp dụng.

Có thể tạo set bằng function `toset`:

```hcl
locals {
  requested_zones = toset([
    "ap-southeast-1b",
    "ap-southeast-1a",
    "ap-southeast-1b"
  ])

  upper_zones = [
    for zone in local.requested_zones : upper(zone)
  ]
}
```

Set đầu vào chỉ giữ một lần xuất hiện của mỗi khu vực. `upper_zones` là tuple chứa các khu vực đã chuyển thành chữ hoa.

Với set, chỉ cần một biến lặp để nhận giá trị hiện tại. Không có chỉ số ổn định như list và cũng không có khóa như map.

### Lọc set và tạo set kết quả

For expression với dấu ngoặc vuông tạo tuple. Nếu muốn kết quả là set, có thể bọc expression bằng `toset`:

```hcl
variable "allowed_regions" {
  type = set(string)
}

locals {
  selected_regions = toset([
    for region in var.allowed_regions : region
    if startswith(region, "ap-southeast-")
  ])
}
```

Kết quả chỉ gồm các khu vực có tiền tố `ap-southeast-` và không chứa phần tử trùng lặp.

### Lưu ý về thứ tự

List giữ thứ tự đầu vào. Set không giữ thứ tự do người viết khai báo. Khi Terraform chuyển set thành một collection có thứ tự để hiển thị kết quả của for expression, thứ tự được xác định theo quy tắc của Terraform: set chuỗi được sắp xếp theo thứ tự từ điển; set các kiểu khác có thể có thứ tự không được bảo đảm. Vì vậy, không nên dựa vào vị trí phần tử khi dữ liệu nguồn là set.

Nếu thứ tự có ý nghĩa đối với cấu hình, hãy dùng list. Nếu chỉ cần tập hợp các giá trị duy nhất, dùng set và không phụ thuộc vào thứ tự của nó.

## 5. Biến đổi map

Map lưu dữ liệu theo cặp khóa và giá trị. Khi duyệt map, có thể nhận cả khóa và giá trị:

```hcl
locals {
  instance_types = {
    dev     = "t3.micro"
    staging = "t3.small"
    prod    = "t3.large"
  }

  normalized_types = {
    for environment, instance_type in local.instance_types :
    environment => upper(instance_type)
  }
}
```

Kết quả là object có cùng khóa môi trường, còn giá trị loại máy được chuyển thành chữ hoa. Với map hoặc object, Terraform duyệt theo thứ tự khóa từ điển khi cần tạo kết quả có thứ tự.

### Chọn một thuộc tính từ map object

Một map thường lưu cấu hình nhiều tài nguyên theo tên định danh:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    enabled    = bool
    zone       = string
  }))
}

locals {
  subnet_cidrs = {
    for subnet_name, subnet in var.subnets :
    subnet_name => subnet.cidr_block
  }
}
```

Mỗi khóa trong map đầu vào trở thành khóa của object kết quả; giá trị được chuyển thành CIDR của subnet tương ứng.

### Lọc map theo thuộc tính

Có thể dùng `if` để chỉ giữ các mục thỏa điều kiện:

```hcl
locals {
  enabled_subnets = {
    for subnet_name, subnet in var.subnets :
    subnet_name => subnet
    if subnet.enabled
  }
}
```

Kết quả vẫn giữ cấu trúc khóa và object của các subnet được bật. Đây là mẫu hữu ích khi chỉ muốn tạo tài nguyên từ những mục đã được đánh dấu hoạt động.

### Đổi khóa và giá trị

Phần trước dấu `=>` xác định khóa đầu ra, phần sau xác định giá trị đầu ra. Vì vậy, có thể đổi cách biểu diễn dữ liệu:

```hcl
locals {
  service_ports = {
    api    = 8080
    web    = 80
    worker = 9000
  }

  ports_by_number = {
    for service_name, port in local.service_ports :
    tostring(port) => service_name
  }
}
```

Object kết quả dùng số cổng đã chuyển thành chuỗi làm khóa, còn tên dịch vụ làm giá trị. Cần bảo đảm các khóa tạo ra là duy nhất; nếu hai dịch vụ cùng cổng thì expression này sẽ gây lỗi trùng khóa.

## 6. Tạo object từ list và nhóm phần tử trùng khóa

For expression không chỉ chuyển map thành object. Dạng object expression cũng cho phép biến list thành cấu trúc tra cứu theo khóa:

```hcl
locals {
  services = [
    { name = "api", port = 8080 },
    { name = "web", port = 80 },
    { name = "worker", port = 9000 }
  ]

  services_by_name = {
    for service in local.services :
    service.name => service
  }
}
```

Kết quả là object có các khóa `api`, `web`, `worker`. Mỗi giá trị là object dịch vụ tương ứng. Cấu trúc này thuận tiện khi cần tra cứu bằng tên thay vì duyệt toàn bộ list.

### Khi khóa đầu ra bị trùng

Nếu hai phần tử tạo ra cùng một khóa, object expression thông thường sẽ báo lỗi. Ví dụ, nhóm người dùng theo vai trò có thể có nhiều người cùng vai trò:

```hcl
variable "users" {
  type = map(object({
    role = string
  }))
}

locals {
  users_by_role = {
    for username, user in var.users :
    user.role => username...
  }
}
```

Dấu ba chấm `...` sau expression giá trị bật **grouping mode**. Thay vì yêu cầu mỗi khóa chỉ xuất hiện một lần, Terraform gom các giá trị có cùng khóa vào một tuple.

Ví dụ, nếu `alice` và `minh` cùng có vai trò `developer`, kết quả có cấu trúc tương tự:

```hcl
{
  developer = ["alice", "minh"]
  operator  = ["linh"]
}
```

Grouping mode hữu ích khi cần tổng hợp nhiều phần tử theo một thuộc tính như vai trò, khu vực hoặc loại tài nguyên. Nếu không có nhu cầu gom nhóm, hãy bảo đảm khóa đầu ra là duy nhất.

## 7. Kết hợp nhiều collection và biến đổi lồng nhau

Một collection có thể chứa các object mà bên trong lại có list hoặc map. Có thể lồng for expression để chuyển đổi từng tầng dữ liệu.

Ví dụ, một dự án có nhiều mạng; mỗi mạng chứa nhiều subnet:

```hcl
variable "networks" {
  type = map(object({
    subnets = map(object({
      cidr_block = string
      zone       = string
    }))
  }))
}

locals {
  subnet_cidrs_by_network = {
    for network_name, network in var.networks :
    network_name => [
      for subnet_name, subnet in network.subnets :
      subnet.cidr_block
    ]
  }
}
```

Kết quả là object theo tên mạng; mỗi giá trị là một tuple chứa CIDR của các subnet thuộc mạng đó.

Nếu cần đưa các subnet của mọi mạng về một collection phẳng, có thể kết hợp với function `flatten`:

```hcl
locals {
  all_subnets = flatten([
    for network_name, network in var.networks : [
      for subnet_name, subnet in network.subnets : {
        key        = "${network_name}.${subnet_name}"
        network    = network_name
        subnet     = subnet_name
        cidr_block = subnet.cidr_block
        zone       = subnet.zone
      }
    ]
  ])
}
```

Expression bên trong tạo một tuple cho từng mạng. `flatten` làm phẳng các tuple lồng nhau thành một tuple chứa các object subnet. Có thể tiếp tục chuyển tuple đó thành object tra cứu:

```hcl
locals {
  subnets_by_key = {
    for subnet in local.all_subnets :
    subnet.key => subnet
  }
}
```

Khi tạo khóa từ nhiều thành phần, cần chọn cách ghép tránh va chạm và bảo đảm khóa ổn định. Khóa có ý nghĩa giúp người đọc hiểu định danh và hỗ trợ dùng dữ liệu cho `for_each`.

## 8. Dùng for expression để chuẩn bị dữ liệu cho for_each

`for_each` cho phép một resource hoặc module có nhiều instance dựa trên map hoặc set chuỗi. For expression thường được dùng để lọc và chuẩn hóa đầu vào trước khi Terraform tạo các instance.

Ví dụ, chỉ tạo subnet được bật:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
    enabled    = bool
  }))
}

variable "vpc_id" {
  type = string
}

resource "aws_subnet" "this" {
  for_each = {
    for name, subnet in var.subnets :
    name => subnet
    if subnet.enabled
  }

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.zone

  tags = {
    Name = each.key
  }
}
```

For expression tạo map chỉ chứa subnet có `enabled = true`. Terraform tạo một instance cho mỗi khóa trong map đó:

- `each.key` là tên subnet.
- `each.value` là object cấu hình subnet tương ứng.

Khóa map được dùng làm định danh instance trong state. Nên chọn khóa có ý nghĩa và ổn định, chẳng hạn `public-a` hoặc `private-b`, thay vì dùng một vị trí có thể thay đổi khi sắp xếp lại list.

Các khóa của `for_each` phải xác định được trong thời điểm lập kế hoạch. Nếu khóa phụ thuộc vào giá trị chỉ có sau khi apply, Terraform không thể xác định trước tập instance cần tạo. Giá trị nhạy cảm cũng không phù hợp làm khóa vì khóa instance được hiển thị trong địa chỉ tài nguyên và kế hoạch.

Nếu đầu vào ban đầu là list, có thể chuyển thành map bằng for expression khi mỗi phần tử có một thuộc tính định danh duy nhất:

```hcl
locals {
  subnet_map = {
    for subnet in var.subnet_list :
    subnet.name => subnet
  }
}
```

Nếu hai phần tử có cùng `name`, expression sẽ lỗi do khóa bị trùng. Hãy kiểm tra tính duy nhất của định danh hoặc dùng grouping mode nếu mục tiêu thực sự là gom nhiều phần tử vào một khóa.

## 9. Kết hợp for expression với function

For expression thường kết hợp với các function để chuẩn hóa hoặc tổng hợp dữ liệu. Một số function hay dùng:

| Function | Công dụng | Ví dụ |
|---|---|---|
| `lower`, `upper` | Chuẩn hóa chữ hoa/thường | `lower(name)` |
| `trimspace` | Bỏ khoảng trắng ở hai đầu chuỗi | `trimspace(value)` |
| `format` | Tạo chuỗi theo mẫu | `format("%s-%02d", name, index)` |
| `distinct` | Loại phần tử trùng trong list | `distinct(values)` |
| `flatten` | Làm phẳng collection lồng nhau | `flatten(nested_lists)` |
| `toset` | Chuyển thành set, loại phần tử trùng | `toset(values)` |
| `tolist` | Chuyển collection tương thích thành list | `tolist(values)` |
| `tomap` | Chuyển object hoặc collection tương thích thành map | `tomap(values)` |

Ví dụ chuẩn hóa tên tag và loại bỏ giá trị trùng:

```hcl
locals {
  raw_tags = ["Platform", "platform", " Security ", "Security"]

  normalized_tags = distinct([
    for tag in local.raw_tags : lower(trimspace(tag))
  ])
}
```

Kết quả là list `["platform", "security"]`. For expression thực hiện chuẩn hóa từng phần tử; `distinct` loại bỏ các giá trị lặp sau khi chuẩn hóa.

Cần phân biệt vai trò của hai phần: for expression mô tả cách duyệt và tạo collection; function thực hiện một phép xử lý cụ thể trên giá trị hoặc collection. Chọn function phù hợp giúp expression ngắn và dễ hiểu.

## 10. Kiểu kết quả và các lỗi thường gặp

Dấu ngoặc của for expression quyết định dạng collection kết quả:

- `[for ... : ...]` tạo tuple.
- `{for ... : key => value}` tạo object.
- Có thể dùng `tolist`, `toset` hoặc `tomap` để chuyển sang kiểu collection mong muốn khi các phần tử đáp ứng yêu cầu kiểu.

Terraform suy luận kiểu phần tử từ các expression. Khi các nhánh tạo ra kiểu không tương thích, cấu hình có thể báo lỗi hoặc yêu cầu chuyển đổi tường minh.

| Vấn đề | Nguyên nhân | Cách xử lý |
|---|---|---|
| Trùng khóa object | Nhiều phần tử tạo cùng khóa đầu ra | Chọn khóa duy nhất hoặc dùng grouping mode `...` |
| Kết quả có thứ tự không như mong đợi | Dữ liệu đầu vào là set hoặc map/object | Dùng list nếu thứ tự là yêu cầu; không dựa vào thứ tự của set |
| Thiếu phần tử trong kết quả | Mệnh đề `if` loại phần tử | Kiểm tra điều kiện và dữ liệu đầu vào |
| Sai kiểu kết quả | Expression tạo tuple/object nhưng nơi sử dụng yêu cầu kiểu khác | Dùng function chuyển đổi phù hợp và kiểm tra type constraint |
| Không dùng được for_each | Khóa chưa biết tại thời điểm plan hoặc khóa nhạy cảm | Tạo khóa ổn định, không nhạy cảm và xác định trước khi apply |
| Lỗi thuộc tính không tồn tại | Truy cập sai tên thuộc tính của object | Kiểm tra schema object và chính tả thuộc tính |

Một điểm dễ nhầm là tuple và list, object và map không hoàn toàn đồng nghĩa. Tuple và object là kiểu cấu trúc có thể mang kiểu phần tử hoặc thuộc tính cụ thể; list và map là kiểu collection đồng nhất hơn. For expression với dấu ngoặc vuông hoặc ngoặc nhọn tạo tuple hoặc object trước khi có thể chuyển đổi sang list hoặc map.

## 11. Kiểm tra for expression bằng terraform console

Khi chưa muốn tạo tài nguyên, có thể kiểm tra expression bằng `terraform console` trong thư mục root module đã khởi tạo. Ví dụ nhập:

```hcl
[for name in ["API", "Web", "Worker"] : lower(name)]
```

Terraform trả về collection chứa các chuỗi chữ thường.

Thử lọc list:

```hcl
[for port in [80, 443, 8080] : port if port < 1000]
```

Thử đổi map:

```hcl
{
  for name, port in {
    web = 80
    api = 8080
  } : name => tostring(port)
}
```

Thử grouping mode:

```hcl
{
  for name, role in {
    alice = "developer"
    minh  = "developer"
    linh  = "operator"
  } : role => name...
}
```

Console giúp quan sát trực tiếp giá trị và kiểu kết quả của expression. Nó không thay thế `terraform validate` hoặc `terraform plan`, nhưng hữu ích để thử logic biến đổi dữ liệu trước khi đưa vào cấu hình.

## 12. Ghi nhớ

For expression duyệt một collection và tạo collection mới. Dùng dấu ngoặc vuông để tạo tuple, dấu ngoặc nhọn để tạo object; dùng mệnh đề `if` để lọc; dùng cặp biến lặp phù hợp để nhận chỉ số, khóa và giá trị. Với map expression, có thể đổi khóa và giá trị; khi nhiều phần tử có cùng khóa, grouping mode `...` sẽ gom chúng thành một tuple.

List phù hợp khi thứ tự quan trọng, set phù hợp khi cần các giá trị duy nhất và map phù hợp khi cần tra cứu theo khóa ổn định. Hiểu quy tắc duyệt từng kiểu collection, kiểu kết quả và yêu cầu của `for_each` giúp xây dựng cấu hình Terraform linh hoạt, dễ đọc và có thể mở rộng mà không phải lặp lại các khai báo thủ công.
