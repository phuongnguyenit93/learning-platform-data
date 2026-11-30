# Khai báo kiểu dữ liệu lồng nhau cho cấu hình hạ tầng

## 1. Vì sao cấu hình hạ tầng cần kiểu dữ liệu lồng nhau?

Một tài nguyên hạ tầng thường có nhiều nhóm thuộc tính liên quan với nhau. Một mạng ảo có thể gồm tên, dải địa chỉ, các subnet, thẻ quản lý và danh sách quy tắc truy cập. Mỗi subnet lại có dải địa chỉ, vùng khả dụng, chế độ công khai và thẻ riêng. Nếu khai báo từng thuộc tính thành một biến độc lập, cấu hình nhanh chóng có nhiều biến rời rạc, khó đọc và khó bảo đảm chúng luôn đi cùng nhau.

HCL cho phép ghép các kiểu dữ liệu thành cấu trúc lồng nhau. Ta có thể mô tả một đối tượng mạng bằng `object`, danh sách subnet bằng `map(object(...))`, danh sách máy chủ bằng `list(object(...))` hoặc tập hợp vùng triển khai bằng `set(string)`. Kiểu dữ liệu cho biết hình dạng và loại giá trị mà cấu hình mong đợi, giúp Terraform kiểm tra đầu vào trước khi tạo hoặc thay đổi tài nguyên.

Trong module Terraform, kiểu dữ liệu lồng nhau giúp:

- Gom các thuộc tính thuộc cùng một khái niệm vào một biến có cấu trúc.
- Mô tả rõ ràng đầu vào của module và hợp đồng giữa module gọi với module được gọi.
- Kiểm tra kiểu và thuộc tính bắt buộc, giảm lỗi do truyền thiếu hoặc truyền sai dữ liệu.
- Lặp qua các phần tử để tạo nhiều tài nguyên có cùng mẫu cấu hình.
- Cho phép bổ sung thuộc tính tùy chọn mà vẫn giữ giao diện module ổn định.

Kiểu dữ liệu không tự xác nhận rằng một cấu hình an toàn hay phù hợp với kiến trúc. Ví dụ, `string` xác nhận một giá trị là chuỗi nhưng không đảm bảo chuỗi đó là CIDR hợp lệ hoặc không mở cổng quản trị ra Internet. Cần kết hợp ràng buộc kiểu với validation và đánh giá kế hoạch triển khai.

## 2. Các nhóm kiểu dữ liệu trong HCL

Terraform sử dụng các kiểu nguyên thủy, kiểu tập hợp và kiểu cấu trúc. Các kiểu phức hợp có thể chứa kiểu khác, do đó có thể tạo ra nhiều cấp lồng nhau.

| Nhóm | Cú pháp | Ý nghĩa |
| --- | --- | --- |
| Chuỗi | `string` | Văn bản, tên, vùng triển khai hoặc CIDR được biểu diễn dưới dạng chuỗi |
| Số | `number` | Số nguyên hoặc số thập phân, ví dụ cổng và dung lượng |
| Boolean | `bool` | Giá trị đúng hoặc sai |
| Danh sách | `list(T)` | Một dãy có thứ tự, các phần tử cùng kiểu `T` |
| Tập hợp | `set(T)` | Các phần tử cùng kiểu `T`, không trùng lặp và không có thứ tự ổn định |
| Ánh xạ | `map(T)` | Các cặp khóa chuỗi và giá trị cùng kiểu `T` |
| Đối tượng | `object({ ... })` | Tập thuộc tính có tên, mỗi thuộc tính có thể có kiểu riêng |
| Bộ giá trị | `tuple([ ... ])` | Dãy có vị trí cố định, mỗi vị trí có thể có kiểu riêng |

`any` là một kiểu ràng buộc đặc biệt cho phép Terraform suy luận kiểu cụ thể từ giá trị được truyền vào. Nó hữu ích khi module thực sự cần chấp nhận nhiều hình dạng dữ liệu, nhưng nếu biết trước cấu trúc đầu vào thì nên khai báo kiểu cụ thể để người dùng module nhận được kiểm tra rõ ràng hơn.

Giá trị `null` biểu thị sự vắng mặt của một giá trị. Nó khác với chuỗi rỗng `""`, số `0`, danh sách rỗng `[]` hoặc bản đồ rỗng `{}`. Khi truyền `null` cho một thuộc tính tài nguyên, Terraform thường xem thuộc tính đó như chưa được cung cấp và để provider áp dụng hành vi mặc định nếu có.

## 3. Kiểu tập hợp: list, set và map

Ba kiểu tập hợp thường dùng để mô tả nhiều giá trị cùng loại. Chọn đúng kiểu giúp thể hiện ý nghĩa dữ liệu và cách Terraform xử lý phần tử.

### 3.1. `list(T)` — danh sách có thứ tự

Danh sách phù hợp khi thứ tự phần tử có ý nghĩa hoặc khi cần lưu một dãy phần tử cùng kiểu. Ví dụ, danh sách CIDR được phép truy cập, danh sách tên máy chủ hoặc danh sách cổng.

```hcl
variable "allowed_cidrs" {
  description = "Các dải địa chỉ được phép truy cập"
  type        = list(string)
  default     = ["203.0.113.0/24", "198.51.100.0/24"]
}
```

Có thể truy cập phần tử theo chỉ số bắt đầu từ `0`, dùng `length` để lấy số phần tử và dùng biểu thức `for` để biến đổi danh sách. Phần tử trùng lặp vẫn có thể tồn tại trong list.

### 3.2. `set(T)` — tập hợp không trùng lặp

Set phù hợp khi thứ tự không quan trọng và mỗi giá trị chỉ nên xuất hiện một lần, chẳng hạn danh sách vùng triển khai hoặc tập giao thức được hỗ trợ.

```hcl
variable "availability_zones" {
  type    = set(string)
  default = ["ap-southeast-1a", "ap-southeast-1b"]
}
```

Set không giữ thứ tự phần tử như list. Khi chuyển list sang set, các phần tử trùng nhau bị loại bỏ. Không nên dựa vào vị trí của một phần tử trong set. Nếu cần thứ tự xác định để hiển thị, có thể chuyển đổi bằng `tolist` và sắp xếp với `sort`.

### 3.3. `map(T)` — ánh xạ khóa và giá trị

Map phù hợp khi mỗi phần tử có một tên định danh ổn định, ví dụ subnet `public-a`, `private-a`, hoặc môi trường `dev`, `test`, `prod`.

```hcl
variable "instance_sizes" {
  type = map(string)
  default = {
    web = "t3.small"
    api = "t3.medium"
  }
}
```

Có thể truy cập giá trị bằng khóa như `var.instance_sizes["web"]`. Khi dùng `for_each`, map giúp Terraform tạo địa chỉ tài nguyên theo khóa có ý nghĩa. Khi cần thêm một phần tử mới, các địa chỉ hiện có thường vẫn ổn định nếu khóa của chúng không đổi.

## 4. Kiểu cấu trúc: object và tuple

### 4.1. `object({...})` — đối tượng có thuộc tính được định nghĩa

Object mô tả một thực thể có nhiều thuộc tính mang tên. Các thuộc tính có thể dùng các kiểu khác nhau và bản thân mỗi thuộc tính có thể là một kiểu phức hợp.

```hcl
variable "database" {
  type = object({
    name             = string
    engine           = string
    engine_version   = string
    allocated_storage = number
    multi_az         = bool
  })
}
```

Giá trị truyền vào phải có các thuộc tính tương thích với cấu trúc object đã khai báo. Object phù hợp với cấu hình có hình dạng xác định như máy chủ, cơ sở dữ liệu, mạng hoặc chính sách truy cập.

### 4.2. `tuple([...])` — bộ giá trị theo vị trí

Tuple là một dãy có số vị trí và kiểu của từng vị trí được xác định trước. Ví dụ:

```hcl
variable "maintenance_window" {
  type    = tuple([string, number, number])
  default = ["Sunday", 2, 4]
}
```

Tuple trên biểu diễn ngày trong tuần, giờ bắt đầu và thời lượng. Truy cập bằng chỉ số như `var.maintenance_window[0]`. Tuple phù hợp với dữ liệu có số vị trí cố định, nhưng với cấu hình hạ tầng cần dễ đọc và dễ mở rộng, object thường rõ nghĩa hơn vì dùng tên thuộc tính thay cho vị trí.

### 4.3. Phân biệt object với map, tuple với list

Map yêu cầu các giá trị có cùng kiểu phần tử, còn object cho phép từng thuộc tính có kiểu riêng và tên thuộc tính được xác định trong cấu trúc. List là dãy các phần tử cùng kiểu; tuple là dãy có kiểu riêng theo từng vị trí.

Ví dụ, danh sách các máy ảo có cùng cấu trúc nên dùng `list(object({...}))` hoặc `map(object({...}))`. Một thông tin tọa độ cố định gồm tên, vĩ độ và kinh độ có thể biểu diễn bằng object để các trường có tên rõ ràng. Chỉ dùng tuple khi thứ tự vị trí là một phần tự nhiên của dữ liệu.

## 5. Kết hợp kiểu dữ liệu để tạo cấu trúc lồng nhau

Các constructor có thể lồng vào nhau ở nhiều cấp. Một số kiểu thường gặp trong module hạ tầng:

```hcl
# Mỗi subnet có các thuộc tính riêng.
map(object({
  cidr_block        = string
  availability_zone = string
  public            = bool
}))

# Một danh sách máy chủ, mỗi máy chủ có danh sách ổ đĩa.
list(object({
  name = string
  size = string
  disks = list(object({
    device_name = string
    size_gb     = number
    encrypted   = bool
  }))
}))

# Các môi trường, mỗi môi trường có map thẻ và set vùng.
map(object({
  tags = map(string)
  zones = set(string)
}))
```

Đọc kiểu từ ngoài vào trong sẽ dễ hiểu hơn: `map(...)` là một ánh xạ; giá trị của mỗi khóa là một `object`; object lại có các thuộc tính con. Với `list(object(...))`, mỗi phần tử trong danh sách là một object có cùng hình dạng.

## 6. Ví dụ thực tế: mô tả một mạng và các subnet

Giả sử module cần tạo một mạng ảo, nhiều subnet và các quy tắc truy cập. Thay vì tạo một biến riêng cho từng subnet hoặc từng thuộc tính của quy tắc, ta gom dữ liệu vào một object cấp cao.

```hcl
variable "network" {
  description = "Cấu hình mạng và các subnet của môi trường"

  type = object({
    name       = string
    cidr_block = string
    tags       = optional(map(string), {})

    subnets = map(object({
      cidr_block        = string
      availability_zone = string
      public            = optional(bool, false)
      tags              = optional(map(string), {})
    }))

    ingress_rules = optional(map(object({
      description = string
      protocol    = string
      from_port   = number
      to_port     = number
      cidr_blocks = list(string)
    })), {})
  })

  validation {
    condition     = can(cidrhost(var.network.cidr_block, 0))
    error_message = "network.cidr_block phải là một dải CIDR hợp lệ."
  }

  validation {
    condition = alltrue([
      for subnet in values(var.network.subnets) :
      can(cidrhost(subnet.cidr_block, 0))
    ])
    error_message = "cidr_block của từng subnet phải là một dải CIDR hợp lệ."
  }

  validation {
    condition = alltrue([
      for rule in values(var.network.ingress_rules) :
      rule.from_port >= 0 &&
      rule.to_port <= 65535 &&
      rule.from_port <= rule.to_port
    ])
    error_message = "Cổng của mỗi ingress rule phải nằm trong khoảng 0 đến 65535 và from_port không lớn hơn to_port."
  }
}
```

Trong cấu trúc này:

- `network` là object cấp cao với tên, CIDR, thẻ, subnet và quy tắc truy cập.
- `subnets` là map, trong đó mỗi khóa như `public-a` hoặc `private-a` định danh một subnet.
- Giá trị của mỗi khóa `subnets` là object có CIDR, vùng khả dụng và các thuộc tính tùy chọn.
- `ingress_rules` là map các object quy tắc; mỗi quy tắc chứa giao thức, khoảng cổng và danh sách CIDR.
- `optional(map(string), {})` cho phép bỏ qua thẻ và dùng map rỗng làm mặc định.
- `optional(bool, false)` cho phép bỏ qua `public`; khi đó subnet mặc định không công khai.

Các thuộc tính `optional(...)` trong object type constraint được hỗ trợ từ Terraform 1.3. Nếu module sử dụng cú pháp này, cần khai báo `required_version` phù hợp để người dùng không chạy module bằng phiên bản Terraform quá cũ.

Một giá trị đầu vào có thể được cung cấp trong tệp `terraform.tfvars`:

```hcl
network = {
  name       = "training-network"
  cidr_block = "10.20.0.0/16"

  tags = {
    Environment = "practice"
    ManagedBy   = "Terraform"
  }

  subnets = {
    public-a = {
      cidr_block        = "10.20.1.0/24"
      availability_zone = "ap-southeast-1a"
      public            = true
    }

    private-a = {
      cidr_block        = "10.20.2.0/24"
      availability_zone = "ap-southeast-1a"
    }
  }

  ingress_rules = {
    https = {
      description = "HTTPS từ dải mạng văn phòng"
      protocol    = "tcp"
      from_port   = 443
      to_port     = 443
      cidr_blocks = ["203.0.113.0/24"]
    }
  }
}
```

Ở đây, `private-a` không khai báo `public`, nên Terraform sử dụng giá trị mặc định `false`. Tương tự, các subnet không khai báo `tags` sẽ nhận map rỗng. `ingress_rules` là thuộc tính tùy chọn; nếu bỏ qua hoàn toàn thì module nhận map rỗng và không tạo các khối ingress tương ứng.

## 7. Dùng dữ liệu lồng nhau để tạo tài nguyên

Sau khi khai báo đầu vào, có thể dùng các biểu thức tham chiếu để đưa dữ liệu vào resource. Ví dụ sau sử dụng AWS provider và minh họa cách tạo VPC cùng các subnet từ map lồng nhau:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.network.cidr_block

  tags = merge(var.network.tags, {
    Name = var.network.name
  })
}

resource "aws_subnet" "this" {
  for_each = var.network.subnets

  vpc_id                  = aws_vpc.main.id
  cidr_block              = each.value.cidr_block
  availability_zone       = each.value.availability_zone
  map_public_ip_on_launch = each.value.public

  tags = merge(var.network.tags, each.value.tags, {
    Name = "${var.network.name}-${each.key}"
  })
}
```

`for_each` lặp qua từng cặp khóa và giá trị trong map `subnets`. `each.key` là tên subnet; `each.value` là object chứa các thuộc tính của subnet đó. Nhờ khóa ổn định, địa chỉ tài nguyên có dạng `aws_subnet.this["public-a"]` và `aws_subnet.this["private-a"]`. Khi thêm subnet mới với một khóa mới, các địa chỉ hiện có không phải dịch chuyển như khi dựa vào chỉ số của danh sách.

Map đầu vào giúp thể hiện rõ danh tính của từng phần tử. `for_each` của resource chấp nhận map hoặc set(string), không nhận list trực tiếp. Nếu dữ liệu ban đầu là list, cần cân nhắc cách tạo khóa ổn định trước khi chuyển thành map; tránh lấy một thuộc tính có thể thay đổi làm khóa nếu điều đó khiến Terraform coi tài nguyên cũ là tài nguyên khác.

## 8. Biểu thức for và lọc cấu trúc lồng nhau

Biểu thức `for` cho phép duyệt một collection, tạo collection mới hoặc lọc phần tử theo điều kiện. Nó hữu ích khi module cần phân loại subnet, tạo map đầu ra hoặc chuẩn hóa dữ liệu.

```hcl
locals {
  public_subnets = {
    for name, subnet in var.network.subnets :
    name => subnet
    if subnet.public
  }

  subnet_names = [
    for name, subnet in var.network.subnets : name
  ]
}
```

`public_subnets` giữ lại các phần tử có `public = true`. `subnet_names` tạo một list tên subnet. Biểu thức `for` có thể lồng nhau khi dữ liệu có nhiều cấp, nhưng nên tách thành các local có tên dễ hiểu để tránh biểu thức dài khó kiểm tra.

Có thể dùng `for` để biến đổi dữ liệu trước khi truyền vào resource hoặc output. Cần chú ý kiểu kết quả: dấu ngoặc vuông tạo tuple/list-like result; dấu ngoặc nhọn tạo object/map-like result. Khi cần kiểu collection cụ thể, có thể dùng `tolist`, `toset` hoặc `tomap` để chuyển đổi rõ ràng.

## 9. Dynamic block cho các khối lồng nhau của resource

Một số resource có các khối lồng nhau lặp lại, chẳng hạn nhiều quy tắc ingress trong một security group. `dynamic` block cho phép tạo các khối con dựa trên collection đầu vào.

```hcl
resource "aws_security_group" "app" {
  name   = "${var.network.name}-app"
  vpc_id = aws_vpc.main.id

  dynamic "ingress" {
    for_each = var.network.ingress_rules
    iterator = rule

    content {
      description = rule.value.description
      protocol    = rule.value.protocol
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      cidr_blocks = rule.value.cidr_blocks
    }
  }

  tags = var.network.tags
}
```

`dynamic "ingress"` sinh một khối `ingress` cho mỗi phần tử trong map `ingress_rules`. `iterator = rule` đặt tên biến lặp để nội dung dễ đọc; `rule.key` là khóa và `rule.value` là object của quy tắc.

Dynamic block chỉ sinh các khối lồng nhau bên trong một resource hoặc data source. Nó không tạo ra nhiều resource độc lập. Khi cần tạo nhiều resource, dùng `for_each` hoặc `count` ở cấp resource. Không nên dùng dynamic block nếu chỉ có một hoặc hai khối cố định, vì cấu hình tường minh đôi khi dễ đọc hơn.

## 10. Thuộc tính tùy chọn, giá trị mặc định và null

Trong object type constraint, có thể khai báo thuộc tính bắt buộc hoặc tùy chọn. Cú pháp `optional(T)` cho phép thuộc tính vắng mặt; nếu không chỉ định giá trị mặc định, Terraform sử dụng giá trị `null` có kiểu tương ứng. Cú pháp `optional(T, default)` cung cấp mặc định khi người gọi bỏ qua thuộc tính hoặc truyền `null`.

```hcl
variable "instance" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
    monitoring    = optional(bool, false)
    extra_tags    = optional(map(string), {})
  })
}
```

Trong ví dụ, `name` là bắt buộc. Ba thuộc tính còn lại có mặc định, nên người gọi không cần cung cấp nếu chấp nhận giá trị chuẩn. Dùng mặc định có chủ đích giúp module dễ sử dụng và giảm số lượng giá trị phải truyền.

Không nên dùng một giá trị mặc định tùy tiện cho thuộc tính có ảnh hưởng lớn đến bảo mật hoặc chi phí. Ví dụ, việc mở truy cập công khai hoặc chọn loại máy chủ lớn không nên được ẩn sau mặc định khó nhận biết. Mặc định cần được mô tả trong tài liệu module và phản ánh chính sách của môi trường.

`null` không giống với giá trị rỗng. Một map rỗng nghĩa là có map nhưng không chứa phần tử; `null` nghĩa là không có giá trị. Với các thuộc tính tùy chọn, dùng `optional` để mô tả rõ ý định thay vì tự xử lý nhiều trường hợp thiếu thuộc tính bằng các biểu thức phức tạp.

## 11. Kiểm tra dữ liệu lồng nhau

Khai báo type constraint là lớp kiểm tra đầu tiên. Terraform xác nhận các thuộc tính bắt buộc có mặt và giá trị có thể chuyển đổi về kiểu yêu cầu. Để kiểm tra quy tắc nghiệp vụ, dùng các khối `validation` trong variable.

Ví dụ ở phần mạng đã kiểm tra cú pháp CIDR bằng `can(cidrhost(...))` và kiểm tra khoảng cổng bằng `alltrue`. Một số hàm hữu ích khác gồm:

- `length(value)` kiểm tra số lượng phần tử hoặc độ dài chuỗi.
- `contains(collection, value)` kiểm tra một giá trị có thuộc collection.
- `alltrue(list)` yêu cầu mọi biểu thức trong list đều đúng.
- `anytrue(list)` yêu cầu ít nhất một biểu thức đúng.
- `can(expression)` kiểm tra biểu thức có thể được đánh giá mà không phát sinh lỗi.
- `try(expr1, expr2, ...)` trả về biểu thức đầu tiên không lỗi, hữu ích khi đọc dữ liệu có cấu trúc thay đổi nhưng không nên dùng để che giấu đầu vào sai.

Validation nên đưa ra thông báo cụ thể về trường dữ liệu và điều kiện không đạt. Nếu quy tắc liên quan đến tài nguyên được tạo, có thể bổ sung precondition hoặc postcondition ở nơi phù hợp để kiểm tra điều kiện trước hoặc sau thao tác. Các kiểm tra cấu trúc vẫn cần đi cùng đánh giá plan, vì một CIDR đúng cú pháp vẫn có thể xung đột với mạng hiện hữu.

## 12. Chuyển đổi kiểu và chuẩn hóa dữ liệu

Terraform có thể tự chuyển đổi một số giá trị tương thích khi gán vào biến có type constraint. Ví dụ, một list có thể được chuyển thành set hoặc một object có thể được chuyển về cấu trúc object được yêu cầu nếu các thuộc tính cần thiết phù hợp. Quá trình chuyển đổi giúp cấu hình linh hoạt, nhưng cũng có thể làm mất thông tin như thứ tự hoặc phần tử trùng lặp khi đổi list sang set.

Các hàm chuyển đổi tường minh thường dùng gồm:

```hcl
locals {
  zone_set  = toset(["ap-southeast-1a", "ap-southeast-1b"])
  cidr_list = tolist(var.network.ingress_rules["https"].cidr_blocks)
  labels    = tomap({ Environment = "practice", Owner = "platform" })
  port      = tonumber("443")
  enabled   = tobool("true")
}
```

Chỉ chuyển đổi khi hiểu rõ ý nghĩa dữ liệu. `toset` loại bỏ phần tử trùng và không bảo toàn thứ tự; `tolist` từ set không tạo ra một thứ tự ngữ nghĩa đáng tin cậy nếu không sắp xếp; `tomap` yêu cầu các giá trị có thể quy về một kiểu chung. Với dữ liệu đến từ YAML hoặc JSON, có thể dùng `yamldecode` hoặc `jsondecode`, sau đó đưa kết quả qua biến có type constraint để kiểm tra cấu trúc mong đợi.

Khi cần xử lý dữ liệu không chắc chắn, hãy xác định rõ giá trị thiếu, kiểu dữ liệu và trường hợp lỗi. Tránh dùng `try` hoặc ép kiểu liên tục để biến một cấu trúc sai thành cấu trúc có vẻ hợp lệ mà không thông báo cho người gọi module.

## 13. Tổ chức biến phức hợp trong module

Một module dễ bảo trì nên có giao diện đầu vào thể hiện đúng mô hình hạ tầng. Có thể đặt các biến có cấu trúc theo nhóm trách nhiệm, chẳng hạn `network`, `compute`, `database` và `monitoring`, thay vì gom toàn bộ hệ thống vào một object khổng lồ.

Một số nguyên tắc tổ chức:

- Chọn `object` cho một thực thể có tập thuộc tính được biết trước.
- Chọn `map(object(...))` khi từng thực thể cần khóa định danh ổn định để dùng với `for_each`.
- Chọn `list(object(...))` khi thứ tự phần tử có ý nghĩa hoặc đầu vào tự nhiên là một dãy.
- Chọn `set(string)` cho tập giá trị duy nhất, không phụ thuộc thứ tự.
- Dùng `optional` cho thuộc tính thật sự không bắt buộc và cung cấp mặc định an toàn, có tài liệu.
- Dùng validation để diễn đạt điều kiện nghiệp vụ mà type constraint không thể thể hiện.
- Đặt tên thuộc tính rõ ràng và giữ cấu trúc nhất quán giữa các module.

Tránh lồng quá nhiều cấp chỉ để gom nhóm hình thức. Một cấu trúc sâu khiến người dùng phải truyền nhiều dấu ngoặc và làm biểu thức tham chiếu khó đọc. Chia module hoặc tách biến theo miền trách nhiệm khi các nhóm dữ liệu có vòng đời, quyền truy cập hoặc mục đích sử dụng khác nhau.

## 14. Kiểm tra và gỡ lỗi kiểu dữ liệu

Quy trình kiểm tra cơ bản cho module có kiểu dữ liệu lồng nhau:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
```

`terraform fmt -check` kiểm tra định dạng; `terraform init` chuẩn bị provider và module; `terraform validate` kiểm tra cú pháp và cấu trúc cấu hình; `terraform plan` đánh giá các biểu thức với giá trị đầu vào thực tế và cho biết thay đổi dự kiến. Các bước này không thay thế việc xem xét quyền truy cập, chi phí và tác động của tài nguyên.

Khi cần xem kiểu của một biểu thức hoặc giá trị, mở Terraform console:

```bash
terraform console
```

Trong console, có thể nhập:

```hcl
type(var.network)
type(var.network.subnets)
keys(var.network.subnets)
values(var.network.subnets)
```

Hàm `type` phục vụ việc kiểm tra kiểu trong Terraform console. Nó giúp xác nhận một giá trị được suy luận thành object, map, list hoặc kiểu khác như mong đợi. Các hàm `keys` và `values` giúp quan sát khóa và giá trị của map.

Một số lỗi thường gặp:

| Lỗi | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Thiếu thuộc tính bắt buộc | Object đầu vào không có trường được khai báo trong type constraint | Bổ sung trường hoặc chuyển nó thành `optional` nếu thực sự không bắt buộc |
| Sai kiểu phần tử | Một phần tử trong list hoặc map không tương thích với kiểu yêu cầu | Kiểm tra dữ liệu đầu vào và chuẩn hóa kiểu nhất quán |
| Truy cập khóa không tồn tại | Dùng khóa không có trong map | Dùng `keys`, kiểm tra đầu vào hoặc dùng `lookup` khi có giá trị dự phòng hợp lý |
| Dùng list trực tiếp cho `for_each` | `for_each` của resource cần map hoặc set(string) | Chọn map có khóa ổn định hoặc chuyển đổi dữ liệu có chủ đích |
| Giá trị null ở nơi không chấp nhận null | Thuộc tính tùy chọn không có mặc định nhưng được dùng như giá trị bắt buộc | Dùng `optional(T, default)` hoặc kiểm tra null trước khi tham chiếu |
| Set làm thay đổi thứ tự hiển thị | Set không bảo đảm thứ tự như list | Chuyển sang list và dùng `sort` nếu thứ tự cần xác định |

## 15. Kết luận

Kiểu dữ liệu lồng nhau cho phép HCL mô tả cấu hình hạ tầng theo cấu trúc gần với các thực thể thực tế. Các kiểu `list`, `set`, `map`, `object` và `tuple` giải quyết những nhu cầu khác nhau về thứ tự, khóa định danh và hình dạng thuộc tính. Kết hợp chúng thành các kiểu như `map(object({...}))` hoặc `list(object({...}))` giúp module nhận dữ liệu có tổ chức và dễ tái sử dụng.

Khi thiết kế module Terraform, hãy chọn kiểu phản ánh đúng ý nghĩa dữ liệu, dùng `optional` và mặc định có chủ đích, thêm validation cho quy tắc nghiệp vụ, rồi kiểm tra cấu hình bằng `fmt`, `validate`, `plan` và Terraform console. Cấu trúc rõ ràng giúp người dùng hiểu module cần gì, giúp Terraform phát hiện lỗi đầu vào sớm và giúp quá trình triển khai hạ tầng dễ kiểm soát hơn.
