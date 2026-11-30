# Phân biệt list, set, map, tuple và object

Trong HCL, một giá trị có kiểu dữ liệu xác định cách Terraform lưu trữ, truy cập và kiểm tra giá trị đó. Năm kiểu thường gặp là `list`, `set`, `map`, `tuple` và `object`. Chúng có vẻ gần nhau vì đều có thể chứa nhiều giá trị, nhưng khác nhau ở thứ tự phần tử, khả năng trùng lặp, cách truy cập và cấu trúc dữ liệu.

Khi viết cấu hình Terraform, chọn đúng kiểu giúp khai báo đầu vào rõ ràng, phát hiện dữ liệu sai sớm và tạo biểu thức dễ đọc. Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, các kiểu này xuất hiện trong input variable, local value, output, module interface và biểu thức lặp để mô tả hạ tầng có thể tái sử dụng.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt collection types (`list`, `set`, `map`) với structural types (`tuple`, `object`).
- Chọn kiểu phù hợp với dữ liệu có thứ tự, dữ liệu duy nhất hoặc dữ liệu có thuộc tính định danh.
- Khai báo type constraint cho variable và output bằng HCL.
- Truy cập, chuyển đổi và lặp qua các giá trị đúng cách.
- Tránh lỗi thường gặp do ép kiểu, thứ tự không xác định hoặc cấu trúc đầu vào không khớp.

## 1. Nhìn tổng thể năm kiểu dữ liệu

Terraform chia năm kiểu này thành hai nhóm chính:

- **Collection types:** `list`, `set`, `map`. Các phần tử thuộc cùng một kiểu phần tử; cách tổ chức khác nhau.
- **Structural types:** `tuple`, `object`. Kiểu dữ liệu mô tả cấu trúc và kiểu của từng vị trí hoặc từng thuộc tính.

| Kiểu | Nhóm | Đặc điểm | Cách truy cập phổ biến |
| --- | --- | --- | --- |
| `list(T)` | Collection | Dãy có thứ tự, cho phép phần tử trùng lặp; mọi phần tử có kiểu `T`. | Chỉ số bắt đầu từ `0`. |
| `set(T)` | Collection | Tập phần tử duy nhất, không đảm bảo thứ tự; mọi phần tử có kiểu `T`. | Kiểm tra thành viên hoặc lặp qua tập hợp. |
| `map(T)` | Collection | Các cặp khóa chuỗi và giá trị kiểu `T`; khóa là duy nhất. | Truy cập bằng khóa hoặc dấu chấm với khóa hợp lệ. |
| `tuple([T1, T2, ...])` | Structural | Dãy có số vị trí và kiểu riêng cho từng vị trí; có thể chứa các kiểu khác nhau. | Chỉ số bắt đầu từ `0`. |
| `object({ ... })` | Structural | Tập thuộc tính có tên; mỗi thuộc tính có kiểu được khai báo riêng. | Truy cập bằng tên thuộc tính. |

Điểm cần nhớ: `list` và `tuple` đều có thứ tự; `set` không có thứ tự; `map` và `object` đều có khóa/tên thuộc tính nhưng khác ở tính đồng nhất của kiểu giá trị và cách khai báo cấu trúc.

## 2. List: dãy phần tử có thứ tự

`list(T)` phù hợp khi cần giữ thứ tự và có thể có phần tử trùng lặp. Mọi phần tử trong list phải có cùng kiểu `T` sau khi Terraform áp dụng các chuyển đổi kiểu hợp lệ.

Ví dụ khai báo một danh sách vùng triển khai:

```hcl
variable "regions" {
  description = "Các vùng cần xử lý theo thứ tự ưu tiên"
  type        = list(string)
  default     = ["ap-southeast-1", "ap-northeast-1", "ap-southeast-1"]
}
```

Giá trị trên giữ cả ba phần tử theo đúng thứ tự, kể cả vùng `ap-southeast-1` xuất hiện hai lần. Truy cập phần tử bằng chỉ số:

```hcl
locals {
  primary_region   = var.regions[0]
  secondary_region = var.regions[1]
  region_count     = length(var.regions)
}
```

List thích hợp cho danh sách subnet theo thứ tự, các bước triển khai, danh sách CIDR cần giữ nguyên vị trí hoặc cấu hình cần truy cập theo chỉ số. Nếu thứ tự không có ý nghĩa và các phần tử cần duy nhất, hãy cân nhắc `set`.

Các thao tác thường dùng:

```hcl
locals {
  first_region = var.regions[0]
  all_regions  = concat(var.regions, ["eu-west-1"])
  has_singapore = contains(var.regions, "ap-southeast-1")
}
```

`concat` nối các list tương thích; `contains` kiểm tra một giá trị có nằm trong collection hay không. Cần kiểm tra list có phần tử trước khi truy cập một chỉ số cụ thể, nếu không biểu thức có thể lỗi vì index nằm ngoài phạm vi.

## 3. Set: tập phần tử duy nhất

`set(T)` phù hợp khi thứ tự không quan trọng và mỗi giá trị chỉ cần xuất hiện một lần. Terraform loại bỏ phần tử trùng khi chuyển đổi sang set.

Ví dụ:

```hcl
locals {
  requested_regions = [
    "ap-southeast-1",
    "ap-northeast-1",
    "ap-southeast-1",
  ]

  unique_regions = toset(local.requested_regions)
}
```

`local.unique_regions` chỉ chứa hai vùng duy nhất. Không nên dựa vào vị trí của một phần tử trong set: set không cung cấp cam kết về thứ tự. Vì vậy, không truy cập set bằng chỉ số như `local.unique_regions[0]`.

Khai báo variable có kiểu set:

```hcl
variable "allowed_cidrs" {
  description = "Các CIDR được phép; thứ tự không có ý nghĩa"
  type        = set(string)
  default = [
    "10.20.0.0/16",
    "192.168.10.0/24",
    "10.20.0.0/16",
  ]
}
```

Terraform có thể chuyển giá trị mặc định dạng list sang set theo type constraint; giá trị trùng sẽ được loại bỏ. Dùng set cho danh sách security group ID, tên nhóm, feature flag hoặc tập giá trị được phép khi thứ tự không ảnh hưởng kết quả.

Các hàm và biểu thức thường dùng:

```hcl
locals {
  cidr_count = length(var.allowed_cidrs)
  has_lab_cidr = contains(var.allowed_cidrs, "10.20.0.0/16")
  cidr_list = tolist(var.allowed_cidrs)
}
```

`tolist` chuyển set thành list để dùng trong ngữ cảnh cần list. Vì set không có thứ tự được bảo đảm, không dùng vị trí của list sau chuyển đổi làm định danh nghiệp vụ. Nếu cần thứ tự ổn định theo ý muốn, hãy khai báo list và sắp xếp dữ liệu một cách tường minh.

## 4. Map: tập cặp khóa và giá trị

`map(T)` là tập các cặp khóa chuỗi và giá trị cùng kiểu `T`. Khóa phải duy nhất. Map phù hợp khi cần tra cứu theo tên, chẳng hạn ánh xạ môi trường tới vùng hoặc ánh xạ tên dịch vụ tới cấu hình.

Ví dụ map các môi trường tới region:

```hcl
variable "region_by_environment" {
  description = "Vùng triển khai theo tên môi trường"
  type        = map(string)
  default = {
    dev  = "ap-southeast-1"
    test = "ap-northeast-1"
    prod = "ap-southeast-1"
  }
}

locals {
  deployment_region = var.region_by_environment["prod"]
  environment_names = keys(var.region_by_environment)
  selected_regions  = values(var.region_by_environment)
}
```

Có thể truy cập map bằng dấu ngoặc vuông với khóa chuỗi. Với khóa là tên định danh hợp lệ, cũng có thể dùng cú pháp dấu chấm, ví dụ `var.region_by_environment.prod`. Dấu ngoặc vuông rõ ràng hơn khi khóa được tính từ biến hoặc chứa ký tự đặc biệt.

Giá trị của một map phải cùng kiểu. Nếu mỗi dịch vụ có các thuộc tính khác kiểu như port dạng number, enabled dạng bool và tags dạng map, hãy dùng `map(object({...}))` thay vì cố khai báo một map có giá trị không đồng nhất.

Ví dụ map các dịch vụ tới object cấu hình:

```hcl
variable "services" {
  type = map(object({
    port    = number
    enabled = bool
  }))

  default = {
    api = {
      port    = 8080
      enabled = true
    }
    worker = {
      port    = 9090
      enabled = false
    }
  }
}
```

Ở đây giá trị của map cùng có kiểu `object` với hai thuộc tính đã khai báo. Mỗi object có thể chứa giá trị port và enabled khác nhau, nhưng cấu trúc của các object phải đáp ứng cùng type constraint.

## 5. Tuple: dãy có kiểu riêng theo vị trí

`tuple([T1, T2, ...])` mô tả một dãy có số vị trí xác định và kiểu riêng cho từng vị trí. Khác với list, các phần tử của tuple không bắt buộc cùng kiểu.

Ví dụ:

```hcl
variable "service_descriptor" {
  description = "Tên dịch vụ, số cổng và trạng thái bật"
  type        = tuple([string, number, bool])
  default     = ["catalog-api", 8080, true]
}

locals {
  service_name = var.service_descriptor[0]
  service_port = var.service_descriptor[1]
  is_enabled   = var.service_descriptor[2]
}
```

Phần tử thứ nhất phải phù hợp với `string`, phần tử thứ hai với `number`, phần tử thứ ba với `bool`. Tuple có thể chứa các kiểu khác nhau nhưng vị trí và độ dài là một phần của kiểu. Truy cập sai chỉ số hoặc truyền thiếu/thừa phần tử sẽ không đáp ứng type constraint.

Tuple hữu ích cho cấu trúc cố định, dữ liệu trả về có số vị trí nhỏ hoặc biểu thức cần ghép các giá trị có kiểu khác nhau. Trong giao diện module dùng lâu dài, object thường dễ đọc và ít gây nhầm hơn tuple vì tên thuộc tính thể hiện ý nghĩa của từng giá trị.

Ví dụ cùng dữ liệu nhưng dùng tuple:

```hcl
locals {
  endpoint_parts = ["https", "api.example.internal", 443]
  protocol       = local.endpoint_parts[0]
  hostname       = local.endpoint_parts[1]
  port           = local.endpoint_parts[2]
}
```

Biểu thức tuple literal có thể chứa các kiểu khác nhau. Khi cần bảo đảm cấu trúc chính xác cho đầu vào từ người dùng module, hãy khai báo type constraint tường minh thay vì chỉ dựa vào giá trị literal.

## 6. Object: tập thuộc tính có tên

`object({ ... })` mô tả một cấu trúc có tên thuộc tính và kiểu riêng cho từng thuộc tính. Object phù hợp với cấu hình có nhiều trường liên quan nhưng khác kiểu, ví dụ thông tin một máy ảo hoặc một dịch vụ.

Ví dụ khai báo cấu hình máy ảo:

```hcl
variable "vm_profile" {
  description = "Thông số máy ảo cho môi trường thực hành"
  type = object({
    name          = string
    instance_type = string
    disk_size_gb  = number
    public        = bool
    tags          = map(string)
  })

  default = {
    name          = "lab-web-01"
    instance_type = "small"
    disk_size_gb  = 30
    public        = false
    tags = {
      Environment = "lab"
      ManagedBy   = "terraform"
    }
  }
}

locals {
  vm_name       = var.vm_profile.name
  vm_disk_size  = var.vm_profile.disk_size_gb
  vm_is_private = !var.vm_profile.public
}
```

Các thuộc tính được truy cập bằng tên, giúp biểu thức dễ hiểu hơn việc ghi nhớ vị trí trong tuple. Type constraint yêu cầu các thuộc tính đã khai báo có giá trị tương thích với kiểu tương ứng.

Với Terraform hiện đại, có thể dùng `optional(...)` để khai báo thuộc tính object không bắt buộc. Ví dụ:

```hcl
variable "application" {
  type = object({
    name            = string
    replicas        = optional(number, 1)
    allowed_sources = optional(set(string), [])
  })
}
```

Khi người gọi không truyền `replicas`, Terraform dùng giá trị mặc định `1`; khi không truyền `allowed_sources`, Terraform dùng set rỗng. Nếu dùng `optional(T)` mà không có giá trị mặc định, thuộc tính bị bỏ qua sẽ nhận `null`. Hãy chọn phiên bản Terraform phù hợp với cú pháp đang dùng và mô tả rõ giá trị mặc định trong tài liệu module.

## 7. So sánh cách truy cập và trường hợp sử dụng

| Nhu cầu | Kiểu nên cân nhắc | Vì sao |
| --- | --- | --- |
| Giữ thứ tự danh sách subnet hoặc bước triển khai | `list(string)` hoặc `list(T)` | Có chỉ số và bảo toàn thứ tự khai báo. |
| Lưu các CIDR hoặc tên duy nhất | `set(string)` | Loại bỏ trùng lặp, không phụ thuộc thứ tự. |
| Tra cứu vùng theo môi trường | `map(string)` | Khóa mô tả tên môi trường, giá trị cùng kiểu string. |
| Lưu một số trường cố định theo vị trí, khác kiểu | `tuple([...])` | Mỗi vị trí có kiểu riêng và độ dài cố định. |
| Mô tả một đối tượng có nhiều thuộc tính khác kiểu | `object({...})` | Tên thuộc tính thể hiện ý nghĩa và kiểu được kiểm tra riêng. |
| Nhiều đối tượng có cùng cấu trúc, tra cứu bằng tên | `map(object({...}))` | Khóa định danh từng đối tượng, object mô tả cấu trúc. |
| Danh sách nhiều đối tượng có cùng cấu trúc và giữ thứ tự | `list(object({...}))` | Phần tử có cùng schema, thứ tự được bảo toàn. |

Ví dụ truy cập theo từng kiểu:

```hcl
locals {
  first_list_item = var.regions[0]
  prod_region     = var.region_by_environment["prod"]
  vm_name         = var.vm_profile.name
  service_name    = var.service_descriptor[0]
}
```

Không áp dụng index cho set; không truy cập thuộc tính object bằng khóa tùy ý không được khai báo; không giả định map có thứ tự theo cách bạn viết trong file. Khi cần thứ tự, hãy dùng list hoặc sắp xếp các khóa trước khi tạo list.

## 8. Chuyển đổi kiểu dữ liệu

Terraform có thể tự chuyển đổi một số kiểu tương thích khi gán giá trị vào biến hoặc thuộc tính có type constraint. Ví dụ, một giá trị số được cung cấp dưới dạng chuỗi có thể được chuyển sang number nếu chuỗi biểu diễn hợp lệ. Việc chuyển đổi giúp cấu hình linh hoạt, nhưng cũng có thể che giấu đầu vào không đúng ý định.

Các hàm chuyển đổi thường dùng:

| Hàm | Chuyển đổi | Lưu ý |
| --- | --- | --- |
| `tolist(value)` | Chuyển thành list | Nếu đầu vào là set, thứ tự không được đảm bảo như thứ tự khai báo ban đầu. |
| `toset(value)` | Chuyển thành set | Phần tử trùng bị loại bỏ; không còn cam kết thứ tự. |
| `tomap(value)` | Chuyển thành map | Các giá trị phải có thể quy về cùng kiểu phần tử. |
| `tostring(value)` | Chuyển thành string | Chỉ dùng khi biểu diễn chuỗi là điều mong muốn. |
| `tonumber(value)` | Chuyển thành number | Giá trị đầu vào phải biểu diễn được thành số. |
| `tobool(value)` | Chuyển thành bool | Giá trị phải chuyển được thành true hoặc false. |

Ví dụ:

```hcl
locals {
  region_set  = toset(["ap-southeast-1", "ap-southeast-1", "eu-west-1"])
  region_list = tolist(local.region_set)
  replica_count = tonumber("3")
  feature_enabled = tobool("true")
}
```

`list` và `tuple` có thể chuyển đổi cho nhau nếu các phần tử đáp ứng được một kiểu chung hoặc kiểu đích. `map` và `object` cũng có thể chuyển đổi khi cấu trúc phù hợp. Khi chuyển một map sang object, các thuộc tính không được khai báo trong object đích có thể bị loại bỏ. Vì vậy, không nên dựa vào chuyển đổi ngầm để giữ lại dữ liệu ngoài schema.

Khai báo type constraint càng cụ thể càng tốt. Nếu module yêu cầu `set(string)`, hãy chuyển list sang set tại ranh giới đầu vào hoặc khai báo kiểu đầu vào đúng ngay từ đầu. Tránh chuyển đổi liên tục giữa nhiều kiểu vì làm mất thông tin về thứ tự hoặc tính duy nhất.

## 9. Lặp qua collection và structural values

`for` expression tạo ra một giá trị mới từ các phần tử của collection hoặc cấu trúc. Dạng dấu ngoặc vuông tạo tuple; dạng dấu ngoặc nhọn tạo object hoặc map tùy cấu trúc kết quả.

Ví dụ chuyển danh sách tên vùng thành danh sách nhãn:

```hcl
locals {
  region_labels = [
    for region in var.regions : upper(region)
  ]
}
```

Ví dụ tạo map từ danh sách dịch vụ:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker"]
}

locals {
  service_enabled = {
    for name in var.service_names : name => true
  }
}
```

Nếu cần loại phần tử, thêm điều kiện `if`:

```hcl
locals {
  enabled_services = [
    for name, service in var.services : name
    if service.enabled
  ]
}
```

`for_each` trong resource hoặc module chấp nhận map hoặc set của string. Nó không nhận list trực tiếp. Nếu đầu vào là list tên duy nhất, có thể chuyển thành set; nếu cần giá trị cấu hình cho mỗi phần tử, dùng map với khóa ổn định:

Ví dụ dưới đây dùng `local_file` để tạo một file cấu hình cho mỗi dịch vụ đang bật. Root module cần khai báo provider `hashicorp/local`; `var.services` là `map(object({...}))` đã khai báo ở phần 4:

```hcl
terraform {
  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "service_config" {
  for_each = {
    for name, service in var.services : name => service
    if service.enabled
  }

  filename = "${path.module}/${each.key}.txt"
  content  = "port=${each.value.port}\n"
}
```

Trong ví dụ, `each.key` là khóa dịch vụ; `each.value` là object cấu hình của dịch vụ đó. Khóa map trở thành một phần địa chỉ resource trong state, vì vậy nên chọn khóa ổn định và có ý nghĩa. Nếu dùng set(string), mỗi phần tử string là một khóa và cũng phải ổn định.

## 10. Null, giá trị rỗng và any

`null` biểu thị không có giá trị hoặc muốn bỏ qua một đối số tùy chọn. Nó không giống collection rỗng:

- `[]` là list hoặc tuple rỗng tùy ngữ cảnh suy luận kiểu.
- `toset([])` là set rỗng.
- `{}` là object hoặc map rỗng tùy ngữ cảnh suy luận kiểu.
- `null` biểu thị không có giá trị.

Trong module, phân biệt rõ `null` và collection rỗng để quyết định có bỏ qua thuộc tính, dùng mặc định hay xử lý không có phần tử. Ví dụ, `length([])` là `0`, còn truy cập thuộc tính của `null` thường gây lỗi nếu không xử lý trước.

`any` trong type constraint không phải một kiểu giá trị cụ thể. Nó là placeholder cho biết Terraform có thể chọn kiểu phù hợp dựa trên giá trị truyền vào. Dùng `any` khi module thực sự không cần hiểu cấu trúc của giá trị, chẳng hạn chuyển tiếp một cấu hình opaque tới nơi khác. Nếu module cần truy cập thuộc tính, phần tử hoặc áp dụng phép toán cụ thể, nên khai báo `object`, `map`, `list` hay kiểu phù hợp để Terraform kiểm tra sớm.

## 11. Kiểm tra giá trị bằng Terraform Console

`terraform console` cho phép đánh giá biểu thức trong ngữ cảnh cấu hình hiện tại. Sau khi khai báo variable hoặc local, chạy:

```bash
terraform console
```

Thử một số biểu thức:

```hcl
var.regions
var.regions[0]
toset(var.regions)
keys(var.region_by_environment)
var.vm_profile.name
length(var.allowed_cidrs)
```

Console hữu ích để kiểm tra kết quả của phép chuyển đổi, truy cập thuộc tính và biểu thức `for` trước khi đưa chúng vào resource. Nếu cấu hình có variable bắt buộc chưa được cấp giá trị, hãy truyền biến phù hợp khi chạy console hoặc dùng file biến của môi trường thực hành.

## 12. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Variable yêu cầu `list(string)` nhưng nhận giá trị không chuyển được sang string | Phần tử không tương thích với kiểu phần tử yêu cầu | Kiểm tra từng phần tử và chuẩn hóa kiểu ở nơi nhập dữ liệu. |
| Set có ít phần tử hơn list ban đầu | Các giá trị trùng đã bị loại bỏ khi chuyển sang set | Đây là hành vi dự kiến; dùng list nếu cần giữ bản sao trùng. |
| Không thể truy cập set bằng `[0]` | Set không hỗ trợ truy cập theo chỉ số | Dùng `for`, `contains` hoặc chuyển sang list nếu thực sự cần thứ tự. |
| Lỗi khi truy cập tuple | Chỉ số vượt độ dài hoặc giá trị đầu vào không đúng cấu trúc | Kiểm tra số phần tử và kiểu từng vị trí. |
| Thiếu thuộc tính object hoặc sai kiểu thuộc tính | Giá trị đầu vào không đáp ứng schema | Bổ sung thuộc tính, sửa kiểu hoặc khai báo `optional(...)` khi phù hợp. |
| `for_each` báo không chấp nhận list | `for_each` cần map hoặc set(string) | Chuyển list tên duy nhất sang `toset(...)` hoặc xây map có khóa ổn định. |
| Kết quả chuyển đổi set sang list đổi vị trí | Set không có thứ tự được bảo đảm | Không dùng index làm định danh; nếu cần thứ tự, khai báo list hoặc sắp xếp rõ ràng. |

Khi gặp lỗi, đọc thông báo Terraform để xác định giá trị nào không đáp ứng type constraint. `terraform validate` kiểm tra tính hợp lệ của cấu hình, còn `terraform plan` giúp kiểm tra biểu thức trong ngữ cảnh giá trị đầu vào và provider. Không giải quyết lỗi bằng cách đổi mọi biến sang `any`; điều đó làm giảm khả năng phát hiện dữ liệu sai.

## 13. Bài thực hành

Tạo một root module nhỏ để mô tả cấu hình dịch vụ. Khai báo các biến sau:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker", "api"]
}

variable "unique_ports" {
  type    = set(number)
  default = [8080, 9090, 8080]
}

variable "ports_by_service" {
  type = map(number)
  default = {
    api    = 8080
    worker = 9090
  }
}

variable "service_profile" {
  type = object({
    name    = string
    replicas = number
    enabled = bool
  })
  default = {
    name     = "catalog"
    replicas = 2
    enabled  = true
  }
}

variable "health_check" {
  type    = tuple([string, number, bool])
  default = ["/health", 30, true]
}
```

Thực hiện các yêu cầu:

1. Dùng `terraform console` để hiển thị `var.service_names` và `toset(var.service_names)`, giải thích vì sao số phần tử thay đổi.
2. Truy cập port của `api` bằng `var.ports_by_service["api"]`.
3. Truy cập tên và số replica từ `var.service_profile` bằng cú pháp thuộc tính.
4. Truy cập đường dẫn health check từ `var.health_check[0]` và thời gian timeout từ `[1]`.
5. Tạo một local map bằng `for` expression để ánh xạ mỗi service name thành `true`.
6. Thử thay đổi một giá trị đầu vào thành kiểu không phù hợp và quan sát lỗi type constraint.
7. Giải thích khi nào nên chọn list, set, map, tuple hoặc object cho dữ liệu trên.

Sau thực hành, chạy `terraform fmt -check` và `terraform validate`. Ghi lại các biểu thức đã thử cùng kết quả mong đợi; không cần tạo tài nguyên cloud cho bài tập về kiểu dữ liệu.

## Tự kiểm tra

- Điểm khác nhau quan trọng nhất giữa list và set là gì?
- Vì sao map phù hợp với dữ liệu tra cứu theo tên, còn object phù hợp với cấu trúc có schema cố định?
- Tuple khác list ở cách xác định kiểu của từng phần tử như thế nào?
- Khi nào nên dùng `map(object({...}))`?
- Điều gì xảy ra với phần tử trùng khi chuyển list sang set?
- Vì sao không nên dựa vào thứ tự của set?
- `any` có phải là kiểu dữ liệu cụ thể giống string hoặc number không?
- Vì sao `for_each` không nhận list trực tiếp và cần khóa ổn định?
