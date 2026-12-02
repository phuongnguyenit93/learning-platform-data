# Kiểu dữ liệu, đối tượng, danh sách và ánh xạ

Trong Infrastructure as Code (IaC), đầu vào và đầu ra là giao diện trao đổi dữ liệu giữa người sử dụng module, cấu hình hạ tầng và các thành phần triển khai. Chọn kiểu dữ liệu phù hợp giúp công cụ kiểm tra cấu hình sớm, biểu diễn được quan hệ giữa các tài nguyên và tạo ra kết quả dễ tái sử dụng.

Một giá trị đơn như tên môi trường có thể dùng kiểu chuỗi; số lượng máy chủ phù hợp với kiểu số; một nhóm máy chủ có thể biểu diễn bằng danh sách; còn tập cấu hình có tên riêng thường phù hợp với ánh xạ hoặc đối tượng. Khi các kiểu dữ liệu được khai báo rõ, người đọc hiểu cấu trúc dữ liệu ngay tại giao diện module và pipeline có thể phát hiện đầu vào không hợp lệ trước khi thay đổi hạ tầng.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, việc thiết kế đầu vào và đầu ra cần hỗ trợ mô tả trạng thái mong muốn, quản lý phụ thuộc, state và quy trình CI/CD có thể kiểm tra. Bài viết sử dụng cú pháp Terraform/HCL để minh họa; công cụ IaC khác có thể có cách khai báo tương đương nhưng khác cú pháp và quy tắc chuyển đổi kiểu.

## 1. Đầu vào và đầu ra trong một module IaC

**Đầu vào (input)** là dữ liệu mà người gọi cung cấp cho một cấu hình hoặc module. Đầu vào có thể xác định môi trường, vùng triển khai, kích thước tài nguyên, danh sách subnet, quy tắc truy cập hoặc các tùy chọn vận hành.

**Đầu ra (output)** là dữ liệu mà cấu hình công bố sau khi tính toán hoặc tạo tài nguyên. Đầu ra có thể là ID, địa chỉ IP, endpoint, tên tài nguyên hoặc một cấu trúc dữ liệu để module khác hay pipeline sử dụng.

Trong Terraform, biến đầu vào được khai báo bằng khối `variable`, còn giá trị công bố ra ngoài được khai báo bằng khối `output`.

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

resource "example_network" "main" {
  name = "${var.environment}-network"
}

output "network_id" {
  description = "ID của mạng được tạo"
  value       = example_network.main.id
}
```

Người gọi cung cấp `environment`; module dùng biến đó để cấu hình tài nguyên. Sau khi provider trả về ID mạng, output `network_id` công bố giá trị này. ID có thể chưa biết trong lúc lập kế hoạch và chỉ có giá trị cụ thể sau khi áp dụng.

## 2. Các kiểu dữ liệu nguyên thủy

Kiểu dữ liệu nguyên thủy biểu diễn một giá trị đơn. Trong Terraform, các kiểu thường dùng gồm:

| Kiểu | Ý nghĩa | Ví dụ |
|---|---|---|
| `string` | Văn bản | `"production"`, `"10.70.0.0/16"` |
| `number` | Số nguyên hoặc số thực | `3`, `0.75`, `1024` |
| `bool` | Giá trị đúng hoặc sai | `true`, `false` |
| `null` | Không có giá trị theo ngữ nghĩa của biểu thức hoặc thuộc tính | `null` |

Ví dụ khai báo các biến cơ bản:

```hcl
variable "environment" {
  type    = string
  default = "development"
}

variable "instance_count" {
  type    = number
  default = 2
}

variable "enable_public_ip" {
  type    = bool
  default = false
}
```

Kiểu dữ liệu cho biết giá trị được mong đợi và giúp công cụ kiểm tra đầu vào. Không nên dùng chuỗi để biểu diễn dữ liệu vốn có kiểu số hoặc Boolean, ví dụ `"3"` thay cho `3`, trừ khi đang làm việc với giao diện nhận dữ liệu dạng văn bản và có bước chuyển đổi được kiểm soát.

### Chuyển đổi kiểu

Terraform có thể tự chuyển đổi một số giá trị tương thích, chẳng hạn chuỗi số thành `number` trong một số ngữ cảnh. Tuy nhiên, không nên dựa vào chuyển đổi ngầm nếu nó làm giao diện khó hiểu. Có thể dùng hàm chuyển đổi tường minh như `tonumber`, `tostring` hoặc `tobool` khi dữ liệu nguồn cần được chuẩn hóa.

```hcl
locals {
  replica_count = tonumber("3")
  feature_flag  = tobool("true")
}
```

Nếu đầu vào không thể chuyển đổi hợp lệ, công cụ sẽ báo lỗi. Hãy xác thực dữ liệu tại ranh giới nhận đầu vào để lỗi xuất hiện sớm và có thông báo rõ ràng.

## 3. Kiểu tập hợp: list, set và map

Kiểu tập hợp dùng để gom nhiều giá trị cùng loại. Ba kiểu phổ biến có cách tổ chức và quy tắc định danh khác nhau.

### List: danh sách có thứ tự

`list(type)` là tập hợp có thứ tự. Các phần tử được truy cập bằng chỉ số bắt đầu từ `0`; danh sách có thể chứa giá trị trùng lặp.

```hcl
variable "availability_zones" {
  type    = list(string)
  default = ["zone-a", "zone-b", "zone-c"]
}

locals {
  first_zone = var.availability_zones[0]
}
```

List phù hợp khi thứ tự có ý nghĩa, ví dụ danh sách máy chủ ưu tiên, thứ tự bước xử lý hoặc danh sách CIDR cần giữ nguyên trình tự đầu vào. Nếu chèn hoặc xóa phần tử ở giữa, chỉ số của các phần tử sau nó có thể thay đổi.

### Set: tập hợp không có thứ tự và không trùng lặp

`set(type)` là tập hợp không đảm bảo thứ tự và không giữ các phần tử trùng nhau. Nó phù hợp khi chỉ quan tâm một giá trị có thuộc tập hay không, hoặc cần biểu diễn một tập các vùng, nhóm hoặc tên duy nhất.

```hcl
variable "allowed_regions" {
  type    = set(string)
  default = ["region-a", "region-b"]
}

locals {
  deploy_to_region_b = contains(var.allowed_regions, "region-b")
}
```

Không nên dùng chỉ số để truy cập set như list. Nếu cần hiển thị theo thứ tự ổn định, có thể chuyển set thành list đã sắp xếp bằng hàm phù hợp, ví dụ `sort(tolist(var.allowed_regions))`.

### Map: ánh xạ khóa và giá trị

`map(type)` là tập hợp các cặp khóa-giá trị, trong đó khóa là chuỗi và các giá trị có cùng kiểu. Map phù hợp khi mỗi phần tử cần một tên định danh ổn định.

```hcl
variable "subnet_cidrs" {
  type = map(string)

  default = {
    app      = "10.70.1.0/24"
    database = "10.70.2.0/24"
    private  = "10.70.3.0/24"
  }
}

locals {
  app_subnet_cidr = var.subnet_cidrs["app"]
}
```

Map phù hợp với `for_each`, vì khóa map có thể trở thành địa chỉ định danh của từng thể hiện. Khi thêm hoặc xóa một khóa, công cụ có thể xác định chính xác phần tử tương ứng. Khóa nên ổn định, dễ đọc và không chứa bí mật.

### So sánh list, set và map

| Tiêu chí | `list(type)` | `set(type)` | `map(type)` |
|---|---|---|---|
| Thứ tự | Có | Không đảm bảo | Truy cập bằng khóa; không nên dựa vào thứ tự |
| Trùng lặp | Có thể có | Bị loại bỏ | Khóa phải duy nhất |
| Cách truy cập | Chỉ số | Kiểm tra thành viên hoặc chuyển đổi | Khóa chuỗi |
| Trường hợp phù hợp | Dữ liệu mà thứ tự có ý nghĩa | Tập giá trị duy nhất | Dữ liệu có tên hoặc khóa riêng |
| Dùng với `for_each` | Có thể cần chuyển đổi sang set hoặc map | Có thể dùng trực tiếp nếu là set chuỗi | Dùng trực tiếp |

Chọn kiểu theo ý nghĩa dữ liệu. Nếu thứ tự quan trọng, dùng list; nếu cần loại bỏ trùng lặp và không quan tâm thứ tự, dùng set; nếu cần định danh từng mục, dùng map.

## 4. Kiểu cấu trúc: object và tuple

Kiểu cấu trúc biểu diễn một giá trị gồm nhiều thành phần có thể có kiểu khác nhau.

### Object: các thuộc tính có tên

`object({...})` mô tả một cấu trúc có các thuộc tính được đặt tên và có kiểu cụ thể. Object phù hợp khi các giá trị liên quan cần được truyền cùng nhau như một đơn vị.

```hcl
variable "network" {
  type = object({
    name        = string
    cidr_block  = string
    enable_ipv6 = bool
  })

  default = {
    name        = "application-network"
    cidr_block  = "10.70.0.0/16"
    enable_ipv6 = false
  }
}
```

Các thuộc tính được truy cập bằng dấu chấm, ví dụ `var.network.cidr_block`. Object phù hợp với cấu hình có nhiều trường liên quan như thông tin mạng, cấu hình máy ảo hoặc tham số kết nối dịch vụ.

Có thể kết hợp object với map hoặc list để mô tả cấu trúc lồng nhau:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
    public     = bool
  }))

  default = {
    app_a = {
      cidr_block = "10.70.1.0/24"
      zone       = "zone-a"
      public     = false
    }
    app_b = {
      cidr_block = "10.70.2.0/24"
      zone       = "zone-b"
      public     = false
    }
  }
}
```

Mỗi khóa của map là một subnet; giá trị của khóa là object có cấu trúc thống nhất. Cách khai báo này giúp người gọi biết chính xác mỗi subnet cần cung cấp thuộc tính nào.

### Tuple: các phần tử theo vị trí

`tuple([...])` mô tả một tập hợp có số phần tử và kiểu của từng vị trí được xác định trước. Khác với list, các phần tử trong tuple có thể có kiểu khác nhau.

```hcl
variable "service_binding" {
  type = tuple([string, number, bool])

  default = ["api", 8080, true]
}
```

Trong ví dụ, vị trí thứ nhất là tên dịch vụ, vị trí thứ hai là cổng và vị trí thứ ba là cờ bật/tắt. Tuple có thể hữu ích khi làm việc với dữ liệu có cấu trúc vị trí cố định, nhưng object thường dễ đọc hơn trong giao diện module vì mỗi trường có tên.

### So sánh object và tuple

| Tiêu chí | `object({...})` | `tuple([...])` |
|---|---|---|
| Cách định danh | Tên thuộc tính | Vị trí phần tử |
| Kiểu dữ liệu | Khai báo theo từng thuộc tính | Khai báo theo từng vị trí |
| Truy cập | `value.name` | `value[0]` |
| Phù hợp | Cấu hình có ý nghĩa theo tên trường | Dữ liệu có cấu trúc vị trí cố định |
| Khả năng đọc | Thường dễ hiểu với cấu hình nhiều trường | Cần nhớ ý nghĩa của từng vị trí |

## 5. Thiết kế biến đầu vào có hợp đồng rõ ràng

Một biến đầu vào tốt cần cho người gọi biết giá trị nào được chấp nhận, giá trị mặc định là gì và dữ liệu được dùng vào mục đích nào.

Ví dụ:

```hcl
variable "instance_count" {
  description = "Số máy chủ ứng dụng cần tạo"
  type        = number
  default     = 2
  nullable    = false

  validation {
    condition     = var.instance_count >= 1 && floor(var.instance_count) == var.instance_count
    error_message = "instance_count phải là số nguyên từ 1 trở lên."
  }
}
```

Các thành phần đáng chú ý:

- `description` giải thích ý nghĩa và đơn vị hoặc phạm vi sử dụng của biến.
- `type` xác định kiểu dữ liệu mong đợi.
- `default` cung cấp giá trị khi người gọi không truyền biến.
- `nullable` kiểm soát việc biến có thể nhận `null` hay không.
- `validation` kiểm tra điều kiện nghiệp vụ và đưa ra thông báo dễ hiểu.

Không phải biến nào cũng nên có giá trị mặc định. Với dữ liệu bắt buộc như CIDR sản xuất, vùng triển khai hoặc tên môi trường, buộc người gọi cung cấp giá trị có thể giảm nguy cơ vô tình triển khai với cấu hình không phù hợp.

### Kiểm tra cấu trúc và miền giá trị

Kiểu dữ liệu chỉ kiểm tra hình dạng tổng quát. Ví dụ, `string` không bảo đảm chuỗi đó là CIDR hợp lệ; `number` không bảo đảm số lượng là số nguyên dương. Dùng validation để kiểm tra quy tắc cụ thể.

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment phải là development, staging hoặc production."
  }
}

variable "service_ports" {
  type = list(number)

  validation {
    condition = alltrue([
      for port in var.service_ports : port >= 1 && port <= 65535 && floor(port) == port
    ])
    error_message = "Mỗi cổng phải là số nguyên từ 1 đến 65535."
  }
}
```

Validation nên kiểm tra những điều kiện có ý nghĩa với module và thông báo lỗi cần hướng người gọi đến cách sửa. Với các ràng buộc liên quan đến tài nguyên đã tạo hoặc thuộc tính được provider trả về, có thể cần thêm precondition, postcondition hoặc bước kiểm tra trong pipeline.

## 6. Dùng object, list và map để truyền cấu hình tài nguyên

Khi module quản lý nhiều tài nguyên cùng loại, một map các object thường tạo giao diện dễ hiểu và ổn định.

```hcl
variable "subnets" {
  description = "Các subnet cần tạo, khóa map là tên logic của subnet"
  type = map(object({
    cidr_block = string
    zone       = string
    public     = bool
  }))

  validation {
    condition = alltrue([
      for name, subnet in var.subnets : length(name) > 0 && length(subnet.cidr_block) > 0
    ])
    error_message = "Tên subnet và cidr_block không được để trống."
  }
}

resource "example_subnet" "this" {
  for_each = var.subnets

  name       = each.key
  cidr_block = each.value.cidr_block
  zone       = each.value.zone
  public     = each.value.public
}

output "subnet_ids" {
  description = "Ánh xạ tên logic sang ID subnet được tạo"
  value = {
    for name, subnet in example_subnet.this : name => subnet.id
  }
}
```

Trong ví dụ:

- Người gọi truyền map có khóa là tên logic của subnet.
- Mỗi giá trị map là object với CIDR, zone và cờ public.
- `for_each` tạo một thể hiện cho mỗi khóa.
- Output trả về map có cùng khóa nhưng giá trị là ID do provider cấp.

Thiết kế này giữ danh tính tài nguyên gắn với tên logic. Khi thêm một subnet mới, người rà soát có thể nhận biết rõ khóa nào được thêm; khi xóa một khóa, kế hoạch thể hiện tài nguyên tương ứng bị xóa.

## 7. Đầu ra: công bố dữ liệu cần thiết

Output giúp module hoặc cấu hình gốc công bố kết quả cho người dùng và các thành phần phụ thuộc. Một output có thể trả về giá trị đơn, list, set, map hoặc object.

Ví dụ công bố endpoint và thông tin kết nối không nhạy cảm:

```hcl
output "application" {
  description = "Thông tin định tuyến đến ứng dụng"
  value = {
    endpoint = example_load_balancer.app.dns_name
    port     = 443
    scheme   = "https"
  }
}
```

Khi module con được gọi từ cấu hình gốc, output của module có thể được tham chiếu qua `module.<module_name>.<output_name>`. Ví dụ:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_ids = module.network.subnet_ids
}
```

Module `application` nhận map ID subnet do module `network` công bố. Tham chiếu này tạo luồng dữ liệu giữa các module và cho phép công cụ xác định quan hệ phụ thuộc khi giá trị đầu ra được tạo từ tài nguyên khác.

Output ở module con chỉ có thể được sử dụng từ bên ngoài module nếu nó được khai báo công khai. Tài nguyên hoặc local nội bộ không tự động trở thành giao diện của module.

### Chọn output có ý nghĩa

Nên công bố những giá trị mà người gọi thật sự cần:

- ID tài nguyên để tham chiếu từ module khác;
- endpoint, hostname hoặc địa chỉ dịch vụ để kiểm thử;
- map tên logic sang ID để giữ quan hệ rõ ràng;
- thông tin trạng thái hoặc cấu hình đã được chuẩn hóa.

Tránh xuất toàn bộ thuộc tính của mọi tài nguyên. Output quá rộng tạo giao diện khó duy trì và có thể vô tình công bố dữ liệu nhạy cảm.

## 8. Bảo vệ dữ liệu nhạy cảm trong input và output

Đầu vào và đầu ra có thể chứa mật khẩu, token, private key, connection string hoặc thông tin định danh. Cần đánh dấu và quản lý chúng theo mức độ nhạy cảm.

Trong Terraform, thuộc tính `sensitive = true` giúp che giá trị trong một số đầu ra hiển thị của CLI và giao diện tích hợp:

```hcl
variable "database_password" {
  description = "Mật khẩu cơ sở dữ liệu lấy từ secret manager"
  type        = string
  sensitive   = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

`sensitive` chủ yếu kiểm soát cách hiển thị. Nó không tự mã hóa mọi nơi lưu trữ, không thay thế secret manager và không có nghĩa giá trị không xuất hiện trong state. Cần bảo vệ backend state, plan artifact, log, biến CI/CD và quyền truy cập của người dùng.

Các nguyên tắc nên áp dụng:

- Lấy bí mật từ secret manager hoặc cơ chế danh tính phù hợp; không commit giá trị thật vào repository.
- Giới hạn ai có thể đọc biến nhạy cảm, state, plan và output.
- Không in bí mật ra log hoặc thông báo pipeline.
- Dùng thông tin xác thực ngắn hạn khi nền tảng hỗ trợ; xoay vòng khóa dài hạn khi cần.
- Chỉ công bố output nhạy cảm khi có nhu cầu thực sự và có cơ chế bảo vệ đầu ra.

## 9. Null, giá trị mặc định và thuộc tính tùy chọn

`null` biểu thị việc không có giá trị trong ngữ cảnh của Terraform. Với một số thuộc tính tùy chọn, truyền `null` có thể khiến công cụ xử lý thuộc tính như chưa được cấu hình và sử dụng mặc định của provider. Với thuộc tính bắt buộc hoặc schema không cho phép, `null` có thể gây lỗi.

Giá trị mặc định của biến được dùng khi người gọi không cung cấp giá trị. Nếu biến có `default`, người gọi thường có thể bỏ qua đầu vào đó. Nếu không có `default`, người gọi phải cung cấp giá trị, trừ trường hợp có cơ chế truyền giá trị khác.

Ví dụ:

```hcl
variable "instance_type" {
  type    = string
  default = "small"
}

variable "public_ip" {
  type     = string
  default  = null
  nullable = true
}
```

Trong ví dụ, `instance_type` dùng giá trị mặc định nếu không được truyền; `public_ip` có thể không có giá trị. Cách sử dụng `null` trong thuộc tính tài nguyên cần dựa trên schema cụ thể của provider.

Không nên dùng chuỗi rỗng (`""`) thay cho `null` nếu ý nghĩa mong muốn là không có giá trị. Chuỗi rỗng vẫn là một giá trị chuỗi và có thể được provider hiểu là tên hoặc cấu hình rỗng.

## 10. Quy tắc thiết kế giao diện dữ liệu dễ bảo trì

Khi thiết kế input và output cho module IaC, nên tuân theo các nguyên tắc sau:

1. **Dùng kiểu cụ thể.** Chọn `string`, `number`, `bool`, `list`, `set`, `map`, `object` hoặc `tuple` theo cấu trúc dữ liệu thực tế. Hạn chế dùng `any` nếu không thật sự cần giao diện tổng quát.
2. **Đặt tên có ý nghĩa.** Tên biến và output nên thể hiện mục đích, đơn vị và phạm vi, ví dụ `worker_count`, `subnet_cidrs`, `enable_private_endpoint`.
3. **Mô tả cấu trúc lồng nhau bằng object.** Dùng object để nhóm các thuộc tính liên quan thay vì tạo nhiều danh sách song song phải ghép bằng chỉ số.
4. **Chọn collection theo danh tính.** Dùng list khi thứ tự quan trọng, set khi cần phần tử duy nhất, map khi từng phần tử có khóa riêng.
5. **Xác thực ở ranh giới module.** Kiểm tra kiểu, miền giá trị, tên khóa và ràng buộc nghiệp vụ trước khi tạo tài nguyên.
6. **Đặt mặc định có chủ ý.** Chỉ dùng default khi giá trị thực sự an toàn và hợp lý cho mọi trường hợp sử dụng dự kiến.
7. **Giữ output tối thiểu và ổn định.** Công bố dữ liệu cần thiết, tránh ràng buộc người gọi vào cấu trúc nội bộ không cần thiết.
8. **Bảo vệ dữ liệu nhạy cảm.** Đánh dấu sensitive và kiểm soát nơi lưu, nơi hiển thị, nơi truyền dữ liệu.
9. **Tránh phụ thuộc vào giá trị chưa biết để quyết định cấu trúc.** Các khóa `for_each` và số lượng `count` cần xác định được ở giai đoạn lập kế hoạch.
10. **Kiểm tra thay đổi giao diện.** Đổi tên, xóa hoặc thay kiểu input/output có thể ảnh hưởng module gọi; cần xem xét tương thích và kế hoạch chuyển đổi.

## 11. Lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng `list` khi mỗi phần tử cần danh tính riêng ổn định | Thêm hoặc xóa giữa danh sách có thể làm thay đổi chỉ số | Dùng `map(object(...))` với khóa logic và `for_each` |
| Dùng `set` nhưng lại phụ thuộc thứ tự | Kết quả có thể không theo thứ tự mong đợi | Dùng list hoặc sắp xếp rõ ràng trước khi sử dụng |
| Dùng `map(string)` cho dữ liệu có nhiều trường khác kiểu | Cấu trúc khó biểu diễn và dễ mất ý nghĩa | Dùng `map(object({...}))` |
| Dùng `tuple` cho cấu hình có nhiều trường có tên | Người đọc phải nhớ ý nghĩa từng vị trí | Dùng object với tên thuộc tính rõ ràng |
| Chỉ khai báo type mà không validation | Dữ liệu có đúng kiểu nhưng sai miền nghiệp vụ vẫn được chấp nhận | Thêm validation cho các điều kiện quan trọng |
| Xuất toàn bộ thông tin tài nguyên | Giao diện module rộng và có nguy cơ lộ dữ liệu | Chỉ xuất ID, endpoint hoặc cấu trúc mà người gọi cần |
| Cho rằng `sensitive` bảo vệ hoàn toàn bí mật | State hoặc artifact vẫn có thể chứa giá trị | Bảo vệ backend, plan, log và quyền truy cập; dùng secret manager |
| Dùng chuỗi rỗng thay cho giá trị không có | Provider có thể nhận một giá trị cấu hình rỗng | Dùng `null` nếu schema và ngữ nghĩa cho phép |

## 12. Tự kiểm tra

Với một module tạo mạng và subnet cho ứng dụng, hãy trả lời:

- Đầu vào nào là chuỗi, số, Boolean? Đầu vào nào cần list, set, map hoặc object?
- Nếu thứ tự subnet không quan trọng nhưng mỗi subnet có tên riêng, kiểu dữ liệu nào phù hợp?
- Làm thế nào để kiểm tra CIDR, số lượng và tên khóa trước khi tạo tài nguyên?
- Output nào cần thiết để module ứng dụng sử dụng subnet đã tạo?
- Giá trị nào có thể là `null`, giá trị nào nên có default và giá trị nào phải bắt buộc?
- Bí mật và output nhạy cảm được bảo vệ trong state, plan, log và pipeline như thế nào?
- Nếu thay đổi cấu trúc input hoặc output, các module đang gọi sẽ bị ảnh hưởng ra sao?

Khi xác định đúng kiểu dữ liệu và thiết kế hợp đồng input/output rõ ràng, module IaC sẽ dễ sử dụng, dễ kiểm tra và có thể kết hợp với module khác mà vẫn giữ được khả năng tái tạo, kiểm soát thay đổi và bảo vệ thông tin nhạy cảm.
