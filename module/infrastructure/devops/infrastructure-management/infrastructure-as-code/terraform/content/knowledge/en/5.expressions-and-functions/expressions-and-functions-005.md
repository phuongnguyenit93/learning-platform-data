# Kết hợp các hàm xử lý chuỗi, số và tập hợp

Terraform sử dụng biểu thức HCL để tính giá trị cho biến cục bộ, thuộc tính resource, output và module input. Các hàm dựng sẵn giúp chuẩn hóa chuỗi, tính toán số, lọc hoặc biến đổi tập hợp và kết hợp dữ liệu từ nhiều nguồn. Khi ghép các hàm theo từng bước, cấu hình có thể chuyển dữ liệu đầu vào chưa chuẩn hóa thành giá trị nhất quán để triển khai hạ tầng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, biểu thức thường xuất hiện trong tên resource, tags, CIDR, cấu hình mạng, số lượng bản sao, danh sách subnet và điều kiện tạo tài nguyên. Bài học này tập trung vào cách dùng các hàm xử lý chuỗi, số và tập hợp, sau đó kết hợp chúng trong một ví dụ HCL gần với tình huống vận hành.

## Mục tiêu

Sau bài học, người học có thể:

- Dùng các hàm chuỗi để chuẩn hóa, tách, ghép và định dạng dữ liệu.
- Dùng các hàm số để tính tổng, giới hạn, làm tròn và chuyển đổi giá trị.
- Dùng các hàm tập hợp để lọc, loại trùng, sắp xếp, làm phẳng và tra cứu dữ liệu.
- Kết hợp nhiều hàm trong `locals`, variable validation và thuộc tính resource.
- Kiểm tra biểu thức bằng Terraform Console và xử lý các trường hợp đầu vào không hợp lệ.

## 1. Cách gọi hàm trong biểu thức HCL

Hàm HCL có dạng `ten_ham(tham_so_1, tham_so_2, ...)`. Các hàm nhận giá trị đầu vào và trả về một giá trị; có hàm trả về string hoặc number, có hàm trả về list, set hay map. Có thể lồng một hàm bên trong hàm khác:

```hcl
locals {
  normalized_name = lower(replace(trimspace("  Catalog API  "), " ", "-"))
}
```

Terraform đánh giá biểu thức để xác định giá trị cuối cùng. Với biểu thức lồng nhiều hàm, hãy đọc từ trong ra ngoài: `trimspace` bỏ khoảng trắng ở hai đầu, `replace` thay dấu cách bằng dấu gạch ngang, rồi `lower` chuyển thành chữ thường. Kết quả là `catalog-api`.

Hàm không thay đổi trực tiếp biến đầu vào. Muốn dùng kết quả, hãy gán nó vào `locals`, output hoặc thuộc tính resource. Tách biểu thức phức tạp thành các local có tên rõ nghĩa thường giúp cấu hình dễ đọc, kiểm thử và xem xét trong `terraform plan`.

## 2. Hàm xử lý chuỗi

Chuỗi thường được dùng cho tên resource, tên môi trường, tags, mô tả, đường dẫn file và dữ liệu đầu ra. Các hàm chuỗi giúp xử lý dữ liệu nhập từ người dùng hoặc từ module khác trước khi đưa vào provider.

| Hàm | Công dụng | Ví dụ |
| --- | --- | --- |
| `lower(string)` | Chuyển thành chữ thường | `lower("Prod")` → `"prod"` |
| `upper(string)` | Chuyển thành chữ hoa | `upper("api")` → `"API"` |
| `title(string)` | Viết hoa chữ đầu của từ | `title("catalog service")` → `"Catalog Service"` |
| `trimspace(string)` | Bỏ khoảng trắng ở hai đầu | `trimspace("  api  ")` → `"api"` |
| `trim(string, cutset)` | Bỏ các ký tự thuộc cutset ở hai đầu | `trim("--api--", "-")` → `"api"` |
| `trimprefix(string, prefix)` | Bỏ tiền tố nếu chuỗi bắt đầu bằng tiền tố đó | `trimprefix("env-prod", "env-")` → `"prod"` |
| `trimsuffix(string, suffix)` | Bỏ hậu tố nếu chuỗi kết thúc bằng hậu tố đó | `trimsuffix("api.log", ".log")` → `"api"` |
| `replace(string, search, replacement)` | Thay chuỗi con hoặc mẫu biểu thức chính quy | `replace("api service", " ", "-")` → `"api-service"` |
| `split(separator, string)` | Tách chuỗi thành list | `split(",", "dev,test")` → `["dev", "test"]` |
| `join(separator, list)` | Ghép các phần tử list thành chuỗi | `join(",", ["dev", "test"])` → `"dev,test"` |
| `format(spec, values...)` | Định dạng chuỗi theo placeholder | `format("%s-%02d", "subnet", 3)` → `"subnet-03"` |
| `formatlist(spec, values...)` | Định dạng từng phần tử thành một list string | `formatlist("subnet-%02d", [1, 2])` → `["subnet-01", "subnet-02"]` |
| `substr(string, offset, length)` | Lấy một đoạn chuỗi theo vị trí và độ dài | Dùng để trích một phần mã định danh. |
| `chomp(string)` | Bỏ ký tự xuống dòng cuối chuỗi nếu có | Hữu ích khi xử lý nội dung đọc từ file. |

### Chuẩn hóa tên resource

Tên nhập vào có thể chứa chữ hoa, khoảng trắng hoặc ký tự phân cách không thống nhất. Có thể chuẩn hóa trước khi dùng:

```hcl
variable "service_name" {
  type    = string
  default = "  Catalog API  "
}

locals {
  service_slug = lower(replace(trimspace(var.service_name), " ", "-"))
  display_name = title(replace(trimspace(var.service_name), "-", " "))
}
```

`local.service_slug` có giá trị `catalog-api`; `local.display_name` có giá trị hiển thị dễ đọc. Chuẩn hóa tên giúp thống nhất cách đặt tên, nhưng cần kiểm tra quy tắc tên riêng của từng nền tảng: có provider yêu cầu ký tự, độ dài hoặc định dạng cụ thể. Không giả định một chuỗi hợp lệ với mọi loại resource.

### Tách và ghép dữ liệu

Giả sử một biến chứa các vùng được phân tách bằng dấu phẩy:

```hcl
variable "region_csv" {
  type    = string
  default = "ap-southeast-1, ap-northeast-1, eu-west-1"
}

locals {
  region_list = [
    for region in split(",", var.region_csv) : trimspace(region)
  ]

  region_summary = join(" | ", local.region_list)
}
```

`split` tạo list từ chuỗi; biểu thức `for` gọi `trimspace` cho từng phần tử để bỏ khoảng trắng dư; `join` ghép list thành một chuỗi hiển thị. Kết quả list là ba vùng đã được chuẩn hóa. Nếu dữ liệu đầu vào có phần tử rỗng như `"dev,,prod"`, cần loại phần tử rỗng bằng `compact` ở bước xử lý collection.

### Định dạng và kiểm tra chuỗi

`format` hữu ích khi cần tạo tên có số thứ tự hoặc ghép nhiều thành phần:

```hcl
locals {
  subnet_label = format("%s-subnet-%02d", local.service_slug, 3)
  endpoint     = format("https://%s.%s:%d", "api", "example.internal", 8443)
}
```

Placeholder phổ biến gồm `%s` cho chuỗi, `%d` cho số nguyên và `%f` cho số thực. Có thể thêm độ rộng như `%02d` để đệm số bằng số 0. Đảm bảo kiểu tham số tương ứng với placeholder.

Khi cần kiểm tra một mẫu, dùng `regex` hoặc `regexall`. `regex` trả về kết quả khớp đầu tiên và báo lỗi nếu không khớp; `regexall` trả về list các kết quả khớp, có thể là list rỗng. `can` thường được dùng để biến thao tác có thể lỗi thành điều kiện boolean:

```hcl
locals {
  has_env_suffix = can(regex("-(dev|test|prod)$", local.service_slug))
  digits_in_name = regexall("[0-9]+", "api-v2-worker-03")
}
```

Biểu thức chính quy của Terraform sử dụng cú pháp RE2. Nếu dùng regex trong chuỗi HCL, cần chú ý escape dấu gạch chéo ngược theo quy tắc chuỗi HCL. Không dùng regex để thay thế một bộ phân tích dữ liệu phức tạp khi định dạng có cấu trúc rõ ràng như JSON hoặc YAML; với dữ liệu đó, dùng hàm giải mã tương ứng.

## 3. Hàm xử lý số

Hàm số thường được dùng để tính số lượng bản sao, kích thước đĩa, timeout, giới hạn tài nguyên hoặc làm tròn kết quả tính toán.

| Hàm | Công dụng | Ví dụ |
| --- | --- | --- |
| `abs(number)` | Giá trị tuyệt đối | `abs(-5)` → `5` |
| `ceil(number)` | Làm tròn lên số nguyên gần nhất | `ceil(2.1)` → `3` |
| `floor(number)` | Làm tròn xuống số nguyên gần nhất | `floor(2.9)` → `2` |
| `max(numbers...)` | Lấy giá trị lớn nhất | `max(2, 5, 3)` → `5` |
| `min(numbers...)` | Lấy giá trị nhỏ nhất | `min(2, 5, 3)` → `2` |
| `pow(number, exponent)` | Lũy thừa | `pow(2, 3)` → `8` |
| `log(number, base)` | Logarithm theo cơ số | `log(8, 2)` → `3` |
| `signum(number)` | Trả về dấu của số: -1, 0 hoặc 1 | `signum(-7)` → `-1` |
| `sum(list)` | Tính tổng các số trong list | `sum([2, 3, 4])` → `9` |
| `parseint(string, base)` | Phân tích số nguyên theo cơ số | `parseint("ff", 16)` → `255` |
| `tonumber(string)` | Chuyển chuỗi số thành number | `tonumber("42")` → `42` |

Ví dụ tính số replica từ các mức tải dự kiến:

```hcl
variable "replica_counts" {
  type    = list(number)
  default = [2, 3, 4]
}

locals {
  replica_total   = sum(var.replica_counts)
  replica_average = local.replica_total / length(var.replica_counts)
  replica_target  = ceil(local.replica_average)
  replica_minimum = min(var.replica_counts...)
  replica_maximum = max(var.replica_counts...)
}
```

Trong ví dụ, toán tử `...` mở rộng list thành các tham số riêng cho hàm `min` hoặc `max`. `sum` nhận trực tiếp list số. Cần bảo đảm list có ít nhất một phần tử trước khi tính trung bình hoặc mở rộng list vào hàm cần tham số; list rỗng không cung cấp dữ liệu để tính toán.

### Giới hạn và làm tròn

Khi tính một giá trị triển khai, thường cần giới hạn kết quả trong một khoảng hợp lệ:

```hcl
locals {
  raw_replicas      = ceil(sum(var.replica_counts) / length(var.replica_counts))
  bounded_replicas  = min(10, max(1, local.raw_replicas))
  disk_size_gb      = max(20, ceil(var.requested_disk_gb))
}
```

`max(1, value)` đặt mức tối thiểu; `min(10, value)` đặt mức tối đa. Cách ghép này có thể hữu ích cho cấu hình giới hạn, nhưng không thay thế validation. Nếu người dùng nhập dữ liệu ngoài phạm vi cho phép, cần quyết định rõ là từ chối đầu vào hay chủ động điều chỉnh. Không âm thầm clamp giá trị nếu điều đó có thể che giấu cấu hình sai.

Ví dụ kiểm tra số lượng replica bằng validation:

```hcl
variable "replica_count" {
  description = "Số bản sao của dịch vụ"
  type        = number
  default     = 2

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10 && floor(var.replica_count) == var.replica_count
    error_message = "replica_count phải là số nguyên từ 1 đến 10."
  }
}
```

Điều kiện trên kiểm tra giá trị nằm trong khoảng và không có phần thập phân. Nếu cần một số nguyên trong HCL, hãy nhớ rằng Terraform dùng kiểu `number`; không có kiểu `integer` riêng trong type constraint.

## 4. Hàm xử lý tập hợp

Collection functions làm việc với list, tuple, set và map. Chúng giúp kết hợp dữ liệu, loại phần tử dư, tra cứu theo khóa và tạo cấu trúc mới.

| Hàm | Công dụng | Lưu ý |
| --- | --- | --- |
| `length(value)` | Đếm phần tử hoặc độ dài chuỗi | Với list/set/map, trả số phần tử. |
| `concat(list1, list2, ...)` | Nối nhiều list | Giữ thứ tự các phần tử được nối. |
| `flatten(list)` | Làm phẳng các list lồng nhau | Chỉ làm phẳng các list lồng; không biến map thành list. |
| `distinct(list)` | Loại phần tử trùng | Giữ lần xuất hiện đầu tiên trong list. |
| `compact(list)` | Loại chuỗi rỗng khỏi list string | Giá trị `null` trong list string cũng được xử lý như chuỗi rỗng. |
| `sort(list)` | Sắp xếp list string theo thứ tự từ điển | Không dùng để sắp xếp số như số học nếu giá trị đã chuyển thành string. |
| `reverse(list)` | Đảo thứ tự list | Không làm thay đổi list đầu vào. |
| `slice(list, start, end)` | Lấy đoạn list | `end` là vị trí kết thúc không bao gồm. |
| `contains(collection, value)` | Kiểm tra có phần tử | Trả về boolean. |
| `index(list, value)` | Tìm chỉ số đầu tiên của giá trị | Báo lỗi nếu không tìm thấy. |
| `keys(map)` | Lấy list khóa | Khóa được trả theo thứ tự từ điển. |
| `values(map)` | Lấy list giá trị | Thứ tự tương ứng với list từ `keys`. |
| `lookup(map, key, default)` | Tra cứu khóa có giá trị mặc định | Tránh lỗi khi khóa không tồn tại. |
| `merge(map1, map2, ...)` | Gộp nhiều map | Map đứng sau ghi đè khóa trùng của map đứng trước. |
| `zipmap(keys, values)` | Tạo map từ hai list | Hai list nên có cùng số phần tử. |
| `setunion`, `setintersection`, `setsubtract` | Hợp, giao, hiệu của các set | Đầu vào cần là set tương thích. |

### Làm phẳng, loại trùng và sắp xếp

Một module có thể nhận subnet theo nhóm availability zone. Dữ liệu ban đầu là list lồng nhau:

```hcl
locals {
  subnet_groups = [
    ["10.10.1.0/24", "10.10.2.0/24"],
    ["10.10.3.0/24", "10.10.2.0/24"],
  ]

  all_subnets = flatten(local.subnet_groups)
  unique_subnets = distinct(local.all_subnets)
  sorted_subnets = sort(local.unique_subnets)
}
```

`flatten` chuyển list lồng thành một list phẳng; `distinct` loại CIDR trùng; `sort` sắp xếp chuỗi để kết quả có thứ tự ổn định. Kết quả có ba CIDR duy nhất. Thứ tự ổn định hữu ích khi tạo báo cáo hoặc danh sách có index, nhưng không nên dùng index của list làm định danh resource nếu danh sách có thể thay đổi.

### Lọc phần tử rỗng và chọn đoạn list

```hcl
locals {
  raw_names = ["api", "", "worker", "api", " "]
  non_empty = compact(local.raw_names)
  unique_names = distinct(local.non_empty)
  first_two = slice(local.unique_names, 0, min(2, length(local.unique_names)))
}
```

`compact` loại chuỗi rỗng `""`, nhưng không tự loại chuỗi chỉ chứa khoảng trắng. Nếu cần loại giá trị như `" "`, hãy chuẩn hóa từng phần tử trước:

```hcl
locals {
  cleaned_names = compact([
    for name in local.raw_names : trimspace(name)
  ])
}
```

Kết hợp `trimspace`, `compact` và `distinct` giúp chuẩn hóa danh sách tên trước khi sử dụng.

### Tra cứu và gộp map

```hcl
locals {
  base_tags = {
    ManagedBy = "Terraform"
    Service   = "catalog-api"
    Team      = "platform"
  }

  environment_tags = {
    Environment = "dev"
    Team        = "application"
  }

  final_tags = merge(local.base_tags, local.environment_tags)
  team_name  = lookup(local.final_tags, "Team", "unassigned")
}
```

Khi khóa `Team` xuất hiện trong cả hai map, giá trị ở map đứng sau sẽ được dùng. Do đó `local.team_name` là `application`. Thứ tự truyền vào `merge` rất quan trọng; đặt map mặc định trước và map override sau để thể hiện rõ ưu tiên cấu hình.

### Phép toán trên tập hợp

```hcl
locals {
  required_features = toset(["logging", "metrics", "backup"])
  enabled_features  = toset(["logging", "metrics", "tracing"])

  all_features       = setunion(local.required_features, local.enabled_features)
  common_features   = setintersection(local.required_features, local.enabled_features)
  missing_features  = setsubtract(local.required_features, local.enabled_features)
}
```

`setunion` trả tập hợp tất cả giá trị có trong ít nhất một set; `setintersection` trả các giá trị chung; `setsubtract(A, B)` trả các giá trị có trong A nhưng không có trong B. Những hàm này phù hợp khi so sánh tập tính năng, tập quyền hoặc tập CIDR được phép.

## 5. Kết hợp hàm chuỗi, số và tập hợp trong một cấu hình

Trong thực tế, một giá trị thường đi qua nhiều bước xử lý. Ví dụ: nhận tên dịch vụ và môi trường từ input, chuẩn hóa chuỗi, làm phẳng danh sách subnet, loại trùng, tính số replica và gộp tags. Hãy tách mỗi bước thành local có tên mô tả mục đích.

Ví dụ root module dưới đây chỉ tính toán dữ liệu và xuất kết quả; không tạo tài nguyên cloud:

```hcl
variable "service_name" {
  description = "Tên dịch vụ do người dùng nhập"
  type        = string
  default     = " Catalog API "
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  default     = "Prod"

  validation {
    condition     = contains(["dev", "test", "prod"], lower(trimspace(var.environment)))
    error_message = "environment phải là dev, test hoặc prod."
  }
}

variable "replica_counts" {
  type    = list(number)
  default = [2, 3, 4]

  validation {
    condition     = length(var.replica_counts) > 0 && alltrue([for count in var.replica_counts : count >= 1 && floor(count) == count])
    error_message = "replica_counts phải chứa ít nhất một số nguyên dương."
  }
}

variable "subnet_groups" {
  description = "Các nhóm CIDR subnet có thể có phần tử trùng"
  type        = list(list(string))
  default = [
    ["10.10.1.0/24", "10.10.2.0/24"],
    ["10.10.3.0/24", "10.10.2.0/24"],
  ]
}

variable "custom_tags" {
  description = "Tags bổ sung có thể ghi đè tags mặc định"
  type        = map(string)
  default = {
    Owner = "platform-team"
  }
}

locals {
  # Chuẩn hóa chuỗi đầu vào.
  service_slug = lower(replace(trimspace(var.service_name), " ", "-"))
  environment  = lower(trimspace(var.environment))
  deployment_id = format("%s-%s", local.environment, local.service_slug)

  # Tính toán số lượng bản sao.
  replica_total   = sum(var.replica_counts)
  replica_average = local.replica_total / length(var.replica_counts)
  replica_target  = ceil(local.replica_average)
  replica_peak    = max(var.replica_counts...)

  # Chuẩn hóa và loại CIDR trùng.
  flat_subnets   = flatten(var.subnet_groups)
  unique_subnets = distinct(local.flat_subnets)
  subnet_cidrs   = sort(local.unique_subnets)

  # Tạo nhãn subnet có số thứ tự.
  subnet_names = [
    for index, cidr in local.subnet_cidrs : format("%s-subnet-%02d", local.service_slug, index + 1)
  ]

  # Map sau có quyền ghi đè khóa trùng trong map trước.
  default_tags = {
    Service     = local.service_slug
    Environment = local.environment
    ManagedBy   = "Terraform"
  }
  resource_tags = merge(local.default_tags, var.custom_tags)
}

output "deployment_summary" {
  value = {
    deployment_id  = local.deployment_id
    replica_total  = local.replica_total
    replica_target = local.replica_target
    replica_peak   = local.replica_peak
    subnet_count   = length(local.subnet_cidrs)
    subnet_cidrs   = local.subnet_cidrs
    subnet_names   = local.subnet_names
    tags           = local.resource_tags
  }
}
```

Khi đánh giá cấu hình:

1. `trimspace`, `replace` và `lower` tạo slug nhất quán từ tên dịch vụ.
2. `sum`, `length`, phép chia và `ceil` tính số replica trung bình làm tròn lên; toán tử `...` đưa các phần tử list vào `max` để tìm mức cao nhất.
3. `flatten`, `distinct` và `sort` tạo danh sách CIDR phẳng, duy nhất và ổn định.
4. `format` tạo nhãn subnet có số thứ tự hai chữ số.
5. `merge` gộp tags mặc định với tags người dùng, trong đó giá trị tùy chỉnh ghi đè khóa trùng.

`output` giúp quan sát kết quả tính toán sau khi Terraform đánh giá cấu hình. Trong dự án thực tế, có thể sử dụng các local này trong thuộc tính resource hoặc truyền sang module con.

## 6. Dùng hàm trong validation và xử lý giá trị thiếu

Hàm có thể được dùng trong `validation` để kiểm tra đầu vào ngay tại variable. Ví dụ ở trên dùng `lower`, `trimspace` và `contains` để cho phép cách viết `Prod`, ` prod ` hoặc `prod` nhưng chuẩn hóa giá trị trong local.

Với giá trị có thể là `null` hoặc chuỗi rỗng, có thể dùng `coalesce` để chọn giá trị đầu tiên khác `null` và khác chuỗi rỗng:

```hcl
variable "optional_region" {
  type     = string
  default  = null
  nullable = true
}

locals {
  selected_region = coalesce(var.optional_region, "ap-southeast-1")
}
```

Nếu muốn coi chuỗi chỉ chứa khoảng trắng là không có giá trị, hãy chuẩn hóa trước:

```hcl
locals {
  region_input    = var.optional_region == null ? "" : trimspace(var.optional_region)
  selected_region = coalesce(local.region_input, "ap-southeast-1")
}
```

`coalesce` không bỏ qua chuỗi chỉ chứa khoảng trắng nếu chưa `trimspace`. Với list, `coalescelist` chọn list khác rỗng đầu tiên. Nếu một biểu thức có thể gây lỗi và cần giá trị dự phòng, `try` có thể chọn biểu thức đầu tiên không lỗi; `can` trả về boolean cho biết biểu thức có đánh giá thành công hay không. Dùng chúng có mục đích rõ ràng, tránh che lỗi cấu hình thực sự.

Ví dụ:

```hcl
locals {
  requested_port = try(tonumber(var.port_text), 8080)
  has_valid_port = can(tonumber(var.port_text))
}
```

Ở đây `try` cung cấp port mặc định nếu chuỗi không chuyển được thành số; `can` cho phép kiểm tra tính hợp lệ. Trong module dùng cho triển khai thật, thường nên báo lỗi validation cho đầu vào sai thay vì âm thầm dùng giá trị mặc định.

## 7. Nguyên tắc khi ghép nhiều hàm

Biểu thức có nhiều lớp xử lý có thể khó đọc nếu viết tất cả trên một dòng. Hãy chia thành các bước trung gian:

```hcl
locals {
  trimmed_name = trimspace(var.service_name)
  slug_name    = lower(replace(local.trimmed_name, " ", "-"))
  name_parts   = split("-", local.slug_name)
  final_name   = join("-", distinct(local.name_parts))
}
```

Một số nguyên tắc hữu ích:

- **Giữ đúng kiểu:** kiểm tra kiểu trả về của từng hàm trước khi truyền sang hàm tiếp theo.
- **Xử lý dữ liệu thiếu:** kiểm tra list rỗng, khóa map không tồn tại, `null` và chuỗi rỗng trước khi truy cập.
- **Không giả định thứ tự:** set không có thứ tự; map có quy tắc thứ tự khi chuyển sang list qua `keys`/`values`; dùng `sort` khi cần thứ tự hiển thị ổn định.
- **Không che lỗi:** chỉ dùng `try` hoặc giá trị mặc định khi hành vi dự phòng là chủ đích.
- **Tôn trọng quy tắc provider:** chuỗi đã chuẩn hóa vẫn phải đáp ứng giới hạn tên, kích thước và định dạng của dịch vụ đích.
- **Dễ xem xét:** đặt biểu thức phức tạp trong `locals` có tên thể hiện ý nghĩa thay vì lặp lại ở nhiều resource.

## 8. Kiểm tra biểu thức bằng Terraform Console

`terraform console` cho phép đánh giá trực tiếp biểu thức trong ngữ cảnh cấu hình hiện tại. Từ thư mục root module đã khai báo các biến và local, chạy:

```bash
terraform console
```

Thử một số biểu thức độc lập:

```hcl
lower(replace(trimspace(" Catalog API "), " ", "-"))
ceil(7 / 3)
max([2, 5, 3]...)
distinct(["api", "worker", "api"])
sort(flatten([["b", "a"], ["c", "a"]]))
merge({Team = "platform"}, {Team = "app", Env = "dev"})
```

Console giúp quan sát kiểu và giá trị trả về trước khi dùng biểu thức trong resource. Nếu biểu thức phụ thuộc variable bắt buộc, hãy cung cấp giá trị đầu vào bằng file biến hoặc tham số phù hợp. Sau khi kiểm tra, chạy `terraform fmt -check` và `terraform validate` để phát hiện lỗi định dạng và cấu hình.

## 9. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `lower` hoặc `trimspace` báo sai kiểu | Đầu vào không phải string hoặc đang là `null` | Kiểm tra type constraint và xử lý null trước khi gọi hàm. |
| `split` tạo phần tử rỗng | Chuỗi có dấu phân cách liên tiếp hoặc ở đầu/cuối | Dùng `trimspace` và `compact` sau khi tách. |
| `tonumber` báo lỗi | Chuỗi không biểu diễn được thành số | Dùng validation hoặc `can` để kiểm tra; chỉ dùng `try` khi có giá trị dự phòng hợp lệ. |
| `max` hoặc `min` không nhận list | Hàm cần các tham số số riêng lẻ | Dùng cú pháp mở rộng `max(var.values...)` hoặc `min(var.values...)`. |
| `sum` không hoạt động với list string | Hàm yêu cầu list number | Chuyển đổi có kiểm soát từng phần tử bằng `tonumber` và xác thực dữ liệu. |
| `slice` vượt phạm vi | Chỉ số cuối lớn hơn độ dài list hoặc start không hợp lệ | Dùng `min`/`max` để giới hạn chỉ số và kiểm tra list rỗng. |
| `lookup` trả về mặc định | Khóa không tồn tại hoặc viết sai chính tả | Kiểm tra `keys(map)` và tên khóa đầu vào. |
| `merge` cho kết quả khác dự kiến | Map đứng sau ghi đè khóa trùng | Đổi thứ tự tham số hoặc tách map mặc định và map override rõ ràng. |
| `distinct` không loại chuỗi có khoảng trắng khác nhau | `"api"` và `" api "` là hai chuỗi khác nhau | Chuẩn hóa từng phần tử bằng `trimspace` trước `distinct`. |

Khi lỗi xuất hiện, xác định giá trị và kiểu của từng đối số trước. Đừng nối thêm nhiều hàm để che một đầu vào sai; hãy sửa tại nơi dữ liệu được nhập hoặc chuẩn hóa để các bước phía sau có hợp đồng kiểu rõ ràng.

## 10. Bài thực hành

Tạo root module nhỏ để xử lý dữ liệu đầu vào cho một dịch vụ web. Khai báo các biến sau:

```hcl
variable "service_name" {
  type    = string
  default = "  Orders API  "
}

variable "environment" {
  type    = string
  default = "TEST"
}

variable "regions_csv" {
  type    = string
  default = "ap-southeast-1, ap-northeast-1, ap-southeast-1"
}

variable "replica_counts" {
  type    = list(number)
  default = [2, 3, 5]
}

variable "default_tags" {
  type = map(string)
  default = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}

variable "custom_tags" {
  type = map(string)
  default = {
    Team = "application"
    Cost = "training"
  }
}
```

Thực hiện các yêu cầu:

1. Chuẩn hóa tên dịch vụ thành slug chữ thường, bỏ khoảng trắng đầu/cuối và thay khoảng trắng giữa bằng dấu gạch ngang.
2. Chuẩn hóa môi trường thành chữ thường và kiểm tra chỉ nhận `dev`, `test` hoặc `prod`.
3. Dùng `split`, `trimspace`, `compact` và `distinct` để tạo list vùng duy nhất từ `regions_csv`.
4. Dùng `sort` để tạo thứ tự ổn định cho danh sách vùng.
5. Dùng `sum`, `length`, `ceil`, `min` và `max` để tính tổng, trung bình, số replica mục tiêu và khoảng replica.
6. Dùng `merge` để gộp tags; giải thích vì sao `Team` nhận giá trị từ `custom_tags`.
7. Dùng `format` để tạo nhãn cho từng vùng và xuất kết quả bằng một output object.
8. Thử đầu vào rỗng, chuỗi có khoảng trắng dư và một chuỗi replica không hợp lệ; ghi lại cách validation hoặc `can` phát hiện lỗi.

Kiểm tra kết quả bằng `terraform console`, sau đó chạy `terraform fmt -check` và `terraform validate`. Không cần tạo tài nguyên cloud cho bài thực hành xử lý biểu thức.

## Tự kiểm tra

- Vì sao nên dùng `trimspace` trước `lower` hoặc `replace` khi chuẩn hóa tên?
- `split` và `join` có quan hệ chuyển đổi dữ liệu như thế nào?
- Khi nào cần dùng cú pháp mở rộng `...` cho `max` và `min`?
- `flatten`, `distinct` và `sort` giải quyết ba vấn đề khác nhau nào?
- `merge` xử lý khóa trùng theo thứ tự tham số ra sao?
- Khi nào dùng `try` hoặc `can`, và vì sao không nên dùng chúng để che mọi lỗi đầu vào?
- Vì sao cần kết hợp hàm với variable validation trước khi đưa giá trị vào resource?
