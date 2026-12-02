# Sử dụng for_each với map hoặc set có định danh ổn định

Khi một cấu hình cần tạo nhiều resource hoặc module cùng loại, Terraform cung cấp `for_each` để tạo một instance cho mỗi phần tử của map hoặc set string. Mỗi instance được nhận diện bằng một khóa có ý nghĩa, chẳng hạn tên dịch vụ, môi trường hoặc mã subnet. Khóa này trở thành một phần địa chỉ resource trong state, giúp Terraform theo dõi từng instance độc lập khi danh sách cấu hình thay đổi.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, `for_each` là cách quan trọng để mô tả hạ tầng có cấu trúc lặp lại như dịch vụ, subnet, rule, bucket hoặc module ứng dụng. Bài học tập trung vào cách chọn map hoặc set, thiết kế khóa ổn định, sử dụng `each.key` và `each.value`, hiểu điều kiện đánh giá ở thời điểm plan và thay đổi địa chỉ instance an toàn.

## Mục tiêu

Sau bài học, người học có thể:

- Sử dụng `for_each` với map hoặc set(string) cho resource và module.
- Phân biệt vai trò của `each.key` và `each.value`.
- Chọn khóa có ý nghĩa và ổn định để giữ nguyên identity của instance.
- Nhận biết các giới hạn về giá trị phải biết tại thời điểm plan, sensitive và hàm không thuần.
- Đọc địa chỉ instance trong state và hiểu tác động khi thêm, xóa hoặc đổi khóa.
- Chuyển cấu hình từ `count` sang `for_each` hoặc đổi khóa bằng `moved` block an toàn.

## 1. Vì sao dùng for_each?

Một cách đơn giản để tạo nhiều resource tương tự là khai báo từng resource block riêng. Cách đó nhanh chóng trở nên khó bảo trì khi số lượng đối tượng tăng hoặc cấu hình giữa các môi trường khác nhau.

`for_each` cho phép một resource hoặc module block tạo nhiều instance dựa trên dữ liệu đầu vào:

```hcl
variable "service_names" {
  type    = set(string)
  default = ["api", "worker", "scheduler"]
}

resource "terraform_data" "service" {
  for_each = var.service_names

  input = each.key
}
```

Terraform tạo ba instance với địa chỉ:

```text
terraform_data.service["api"]
terraform_data.service["worker"]
terraform_data.service["scheduler"]
```

Mỗi instance có identity riêng dựa trên phần tử string của set. Khi thêm `reporting` vào set, Terraform thêm một instance mới. Khi xóa `worker`, Terraform đề xuất xóa instance tương ứng. Những instance còn lại giữ nguyên địa chỉ vì khóa của chúng không thay đổi.

Điểm cốt lõi là `for_each` gắn identity với khóa có ý nghĩa. Đây là lợi thế khi danh sách phần tử có thể thay đổi, vì thêm hoặc xóa một phần tử không làm dịch chuyển chỉ số của các phần tử còn lại.

## 2. for_each chấp nhận map hoặc set(string)

Giá trị của `for_each` phải là một map hoặc một set gồm các chuỗi. Không thể truyền trực tiếp một list vào `for_each`.

| Kiểu đầu vào | Ví dụ | Khóa instance |
| --- | --- | --- |
| `map(T)` | `{ api = {...}, worker = {...} }` | Khóa map như `api`, `worker`. |
| `set(string)` | `toset(["api", "worker"])` | Mỗi chuỗi trong set. |
| `list(string)` | `["api", "worker"]` | Không được chấp nhận trực tiếp; cần chuyển thành set nếu mỗi giá trị là duy nhất. |
| `list(object(...))` | Danh sách object có trường `name` | Không được chấp nhận trực tiếp; thường cần chuyển thành map với khóa được chọn rõ ràng. |

### Dùng set(string) khi giá trị cũng là định danh

Set phù hợp khi mỗi phần tử vừa là dữ liệu cần dùng vừa là identity của instance:

```hcl
variable "regions" {
  description = "Các region cần tạo cấu hình kiểm tra"
  type        = set(string)
  default     = ["ap-southeast-1", "ap-northeast-1"]
}

resource "terraform_data" "region" {
  for_each = var.regions

  input = {
    region = each.key
  }
}
```

Với set, `each.key` và `each.value` có cùng giá trị. Ví dụ trên tạo một instance cho mỗi region. Set loại bỏ phần tử trùng và không bảo đảm thứ tự, vì vậy chỉ dùng khi thứ tự không mang ý nghĩa.

### Dùng map khi mỗi instance có cấu hình riêng

Map phù hợp khi cần một khóa ổn định cùng các thuộc tính cấu hình:

```hcl
variable "services" {
  description = "Cấu hình từng dịch vụ"
  type = map(object({
    port     = number
    replicas = number
    enabled  = bool
  }))

  default = {
    api = {
      port     = 8080
      replicas = 2
      enabled  = true
    }
    worker = {
      port     = 9090
      replicas = 1
      enabled  = true
    }
    scheduler = {
      port     = 9091
      replicas = 1
      enabled  = false
    }
  }
}

resource "terraform_data" "service" {
  for_each = var.services

  input = {
    name     = each.key
    port     = each.value.port
    replicas = each.value.replicas
    enabled  = each.value.enabled
  }
}
```

Trong ví dụ:

- `each.key` là khóa map như `api` hoặc `worker`.
- `each.value` là object chứa cấu hình của instance đó.
- `each.value.port` và `each.value.replicas` truy cập các thuộc tính trong object.

Map thường là lựa chọn tốt khi cần tạo nhiều resource có cấu hình khác nhau nhưng muốn identity của chúng ổn định theo tên hoặc mã định danh.

## 3. Thiết kế khóa ổn định

Khóa map hoặc phần tử của set được đưa vào địa chỉ resource trong state. Vì vậy, khóa cần mô tả identity của đối tượng và không nên thay đổi chỉ vì một thuộc tính cấu hình thay đổi.

Ví dụ khóa phù hợp:

- Tên dịch vụ: `api`, `worker`, `scheduler`.
- Tên môi trường: `dev`, `test`, `prod`.
- Mã subnet được quản lý theo thiết kế: `private-a`, `private-b`.
- Tên nhóm chính sách: `web-ingress`, `admin-access`.

Ví dụ khóa không phù hợp:

- Chỉ số được tạo từ vị trí hiện tại trong list nếu thứ tự có thể thay đổi.
- Giá trị ngẫu nhiên hoặc timestamp thay đổi giữa các lần plan.
- Thuộc tính mô tả có thể được chỉnh sửa thường xuyên nhưng không phải identity.
- Secret hoặc dữ liệu nhạy cảm có thể xuất hiện trong địa chỉ resource và log.

Giả sử map ban đầu có khóa `api` và `worker`:

```hcl
services = {
  api = {
    port = 8080
  }
  worker = {
    port = 9090
  }
}
```

Nếu đổi khóa `api` thành `orders-api`, Terraform xem đó là một instance cũ bị loại bỏ và một instance mới được thêm vào, trừ khi có chỉ dẫn di chuyển state phù hợp. Nếu chỉ đổi `port` của khóa `api`, identity vẫn giữ nguyên; Terraform lập kế hoạch cập nhật hoặc thay thế theo schema của resource thực tế.

Quy tắc thiết kế nên là: khóa đại diện cho đối tượng, còn `each.value` chứa các thuộc tính có thể thay đổi của đối tượng đó.

## 4. Chuyển list thành set bằng toset

Khi đầu vào là list string và mỗi phần tử có thể dùng làm identity, có thể chuyển list thành set bằng `toset`:

```hcl
variable "service_names" {
  type    = list(string)
  default = ["api", "worker", "scheduler"]
}

resource "terraform_data" "service" {
  for_each = toset(var.service_names)

  input = each.value
}
```

`toset` chuyển list thành tập hợp:

- Loại bỏ các giá trị trùng lặp.
- Không giữ cam kết thứ tự của list ban đầu.
- Mỗi chuỗi trở thành khóa của một instance.

Ví dụ, `toset(["api", "worker", "api"])` chỉ còn hai phần tử. Nếu các phần tử trùng là dữ liệu cần giữ riêng, không dùng cách chuyển đổi này. Hãy chọn một khóa duy nhất cho từng đối tượng và tạo map.

Không nên dùng `toset` chỉ để làm cho một list bất kỳ tương thích với `for_each`. Trước khi chuyển, cần xác nhận mỗi phần tử string thực sự là identity ổn định.

## 5. Chuyển list(object) thành map có khóa rõ ràng

Khi đầu vào là danh sách object, hãy dùng `for` expression để tạo map theo một thuộc tính định danh như `name`:

```hcl
variable "service_definitions" {
  type = list(object({
    name     = string
    port     = number
    replicas = number
  }))

  default = [
    { name = "api", port = 8080, replicas = 2 },
    { name = "worker", port = 9090, replicas = 1 },
  ]
}

locals {
  services_by_name = {
    for service in var.service_definitions : service.name => service
  }
}

resource "terraform_data" "service" {
  for_each = local.services_by_name

  input = each.value
}
```

Map tạo ra có khóa `api` và `worker`. Các thuộc tính còn lại được giữ trong `each.value`. Cách này phù hợp khi định dạng đầu vào tự nhiên là list nhưng Terraform cần identity theo tên.

Nếu hai object có cùng `name`, biểu thức map comprehension sẽ gặp khóa trùng và Terraform báo lỗi. Không nên âm thầm bỏ một object. Hãy kiểm tra tính duy nhất bằng validation hoặc chuẩn hóa dữ liệu tại nguồn.

## 6. Lọc instance theo điều kiện

Có thể dùng `for` expression với điều kiện `if` để chỉ đưa các phần tử cần thiết vào `for_each`:

```hcl
resource "terraform_data" "enabled_service" {
  for_each = {
    for name, service in var.services : name => service
    if service.enabled
  }

  input = {
    name = each.key
    port = each.value.port
  }
}
```

Chỉ các dịch vụ có `enabled = true` được tạo instance. Khóa của dịch vụ vẫn được giữ nguyên. Nếu một dịch vụ chuyển từ `enabled = true` sang `false`, instance tương ứng sẽ bị loại khỏi tập `for_each` và Terraform dự kiến xóa resource đang được quản lý cho khóa đó.

Điều kiện lọc vì vậy là một phần quan trọng của vòng đời resource. Không dùng cờ `enabled` như một cách tắt tạm thời nếu hành vi mong muốn là giữ resource và chỉ ngừng sử dụng nó. Trong trường hợp đó, cần mô hình hóa trạng thái vận hành bằng thuộc tính của resource hoặc một cơ chế riêng.

## 7. each.key và each.value

Trong block dùng `for_each`, Terraform cung cấp object `each` với hai thuộc tính:

| Thuộc tính | Với map | Với set(string) |
| --- | --- | --- |
| `each.key` | Khóa của phần tử map | Giá trị string của phần tử set |
| `each.value` | Giá trị tương ứng với khóa | Cũng là giá trị string đó |

Ví dụ map:

```hcl
resource "terraform_data" "service" {
  for_each = var.services

  input = {
    service_name = each.key
    port         = each.value.port
  }
}
```

Ví dụ set:

```hcl
resource "terraform_data" "region" {
  for_each = toset(["ap-southeast-1", "ap-northeast-1"])

  input = {
    region = each.value
  }
}
```

Với set, dùng `each.key` hoặc `each.value` đều cho cùng chuỗi. Với map, `each.key` thường dùng để đặt tên hoặc tạo địa chỉ liên quan; `each.value` dùng để đọc cấu hình của đối tượng.

## 8. Yêu cầu biết khóa tại thời điểm plan

Terraform phải xác định số instance và địa chỉ của từng instance khi lập kế hoạch. Vì vậy, khóa của map hoặc các giá trị của set phải biết được trước khi Terraform thực hiện các thao tác tạo resource.

Ví dụ không phù hợp:

```hcl
resource "terraform_data" "generated" {
  for_each = toset([for item in terraform_data.source : item.id])

  input = each.value
}
```

Nếu `item.id` chỉ được biết sau khi tạo resource nguồn, Terraform không thể xác định trước tập khóa cần lập kế hoạch cho `generated`.

Với map, tập khóa phải biết tại plan time. Giá trị map có thể chứa thuộc tính chưa biết nếu khóa đã xác định được và Terraform có thể lập kế hoạch cho các instance. Với set(string), từng giá trị đồng thời là khóa, nên tất cả giá trị phải biết trước.

Thiết kế tốt là giữ danh tính trong input do người gọi cung cấp, còn các ID do provider tạo ra được tham chiếu bên trong `each.value` hoặc thuộc tính resource sau khi instance đã được xác định.

Ví dụ map có khóa tĩnh và một thuộc tính sẽ được tính sau:

```hcl
locals {
  service_targets = {
    api = {
      name = "orders-api"
      # Một thuộc tính tham chiếu ID được tạo bởi resource khác có thể unknown.
    }
  }
}

resource "terraform_data" "target" {
  for_each = local.service_targets

  input = each.value
}
```

Trong thực tế, nếu giá trị map chứa output của resource khác, Terraform vẫn có thể xác định instance từ khóa `api`; phần giá trị chưa biết sẽ được hoàn thiện khi dependency sẵn sàng.

## 9. Tránh khóa nhạy cảm và hàm không thuần

Terraform không cho phép dùng trực tiếp collection nhạy cảm cho `for_each`, vì khóa instance xuất hiện trong địa chỉ resource, plan và thông tin state. Không dùng password, token, private key hoặc dữ liệu cá nhân làm khóa.

Nếu cần truyền secret cho từng instance, hãy tách identity không nhạy cảm khỏi dữ liệu bí mật. Ví dụ, dùng map service name không nhạy cảm làm `for_each`, rồi tham chiếu secret tương ứng trong thuộc tính resource được đánh dấu sensitive theo schema provider. Không đưa secret vào tên resource hoặc key.

Các hàm không thuần như `uuid`, `timestamp` hoặc `bcrypt` không phù hợp để tạo khóa `for_each`. Chúng có thể trả kết quả khác nhau giữa các lần đánh giá hoặc bị trì hoãn tới thời điểm apply. Khóa instance phải ổn định để Terraform có thể xác định địa chỉ trước khi thực hiện thay đổi.

Không nên tạo khóa từ giá trị ngẫu nhiên, thời gian hiện tại hoặc một thuộc tính computed chỉ xuất hiện sau khi tạo resource. Nếu đối tượng chưa có mã định danh ổn định, hãy xác định một khóa nghiệp vụ từ đầu vào.

## 10. Địa chỉ resource và tác động tới state

Khi dùng `for_each`, Terraform lưu từng instance dưới địa chỉ có khóa:

```text
terraform_data.service["api"]
terraform_data.service["worker"]
```

Địa chỉ này khác với resource dùng `count`, vốn dùng chỉ số số nguyên:

```text
terraform_data.service[0]
terraform_data.service[1]
```

Sự khác biệt ảnh hưởng tới cách Terraform xác định instance giữa các lần plan. Với `count`, khi list thay đổi vị trí, các chỉ số phía sau có thể gắn với phần tử khác. Với `for_each`, nếu khóa không đổi thì identity vẫn giữ nguyên dù thứ tự dữ liệu đầu vào thay đổi.

Các lệnh quan sát state:

```bash
terraform state list
terraform state show 'terraform_data.service["api"]'
```

Khi một khóa bị xóa khỏi map/set, Terraform xem instance có địa chỉ khóa đó không còn trong cấu hình và đề xuất destroy. Khi một khóa mới xuất hiện, Terraform đề xuất create instance mới. Khi khóa đổi tên, Terraform thường xem đó là xóa địa chỉ cũ và tạo địa chỉ mới nếu không có chỉ dẫn di chuyển state.

## 11. Chaining for_each giữa các resource

Một resource dùng `for_each` tạo ra một map các instance. Có thể dùng map này làm `for_each` cho resource khác khi hai tập đối tượng có quan hệ một-một:

```hcl
resource "terraform_data" "service" {
  for_each = var.services

  input = each.value
}

resource "terraform_data" "monitoring" {
  for_each = terraform_data.service

  input = {
    service_id = each.value.id
    service    = each.key
  }
}
```

`terraform_data.monitoring` dùng cùng khóa với `terraform_data.service`. Terraform có thể suy ra dependency graph từ tham chiếu resource và tạo một instance monitoring tương ứng cho mỗi service.

Trong ví dụ, các khóa của resource nguồn đến từ `var.services` nên đã biết ở plan time. Giá trị `each.value.id` có thể unknown cho tới khi resource service được tạo; điều này không cản trở Terraform xác định khóa của monitoring.

Chaining hữu ích khi mỗi service có một policy, monitor hoặc cấu hình phụ trợ riêng. Không dùng chaining nếu hai tập có quan hệ nhiều-nhiều hoặc cần khóa khác; khi đó hãy tạo map trung gian thể hiện rõ quan hệ.

## 12. Dùng for_each với module

`for_each` cũng áp dụng cho module block. Điều này giúp triển khai cùng một module cho nhiều đối tượng có cấu hình khác nhau:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"

  service_name = each.key
  service_port = each.value.port
  replicas     = each.value.replicas
}
```

Địa chỉ module instance có dạng:

```text
module.service["api"]
module.service["worker"]
```

Resource bên trong child module sẽ thuộc địa chỉ có tiền tố module tương ứng, ví dụ `module.service["api"].terraform_data.app`. Khóa ổn định vì vậy quan trọng ở cả resource và module. Đổi khóa module có thể khiến toàn bộ resource nằm trong instance đó cần được di chuyển địa chỉ state hoặc bị xem như instance mới.

Child module cần khai báo input variables và provider requirements phù hợp. Root module truyền dữ liệu theo từng khóa, đồng thời có thể truyền provider configuration qua `providers` map nếu child module cần cấu hình provider cụ thể.

## 13. Phân biệt for_each với count và dynamic block

| Cơ chế | Đầu vào | Identity hoặc kết quả | Khi nên dùng |
| --- | --- | --- | --- |
| `count` | Số nguyên | Instance có chỉ số `[0]`, `[1]`, ... | Số lượng instance đơn giản, có thể biểu diễn bằng số lượng. |
| `for_each` | Map hoặc set(string) | Instance có khóa string ổn định | Đối tượng có tên hoặc cấu hình riêng theo khóa. |
| `dynamic` block | Collection trong một resource | Sinh các nested block trong cùng một resource | Schema resource có danh sách block lồng như ingress rule hoặc disk block. |

`for_each` tạo nhiều resource hoặc module instance độc lập trong state. `dynamic` block chỉ sinh các block lồng bên trong một resource; nó không tạo địa chỉ resource độc lập.

Ví dụ, một security group là một resource, còn các ingress rule có thể là nested block do `dynamic` sinh ra. Nếu provider mô hình hóa mỗi rule thành resource riêng, có thể dùng `for_each` ở resource đó. Hãy xem schema provider để chọn đúng cơ chế.

## 14. Chuyển từ count sang for_each

Khi một resource đang dùng `count`, đổi trực tiếp sang `for_each` có thể khiến Terraform thấy địa chỉ instance thay đổi từ số nguyên sang khóa chuỗi. Nếu không di chuyển state, plan có thể đề xuất destroy các địa chỉ cũ và create các địa chỉ mới.

Giả sử trước đây có:

```hcl
resource "terraform_data" "service" {
  count = length(var.service_names)

  input = var.service_names[count.index]
}
```

Sau khi đổi sang map:

```hcl
resource "terraform_data" "service" {
  for_each = var.services

  input = each.value
}
```

Nếu instance cũ tại index `0` thực sự tương ứng với khóa `api`, có thể khai báo `moved` block:

```hcl
moved {
  from = terraform_data.service[0]
  to   = terraform_data.service["api"]
}
```

Khai báo tương tự cho các instance còn lại. `moved` block thông báo cho Terraform rằng địa chỉ state cũ đã được đổi tên sang địa chỉ mới; nó không tự chuyển đổi nội dung resource hoặc xác minh ánh xạ nghiệp vụ đúng. Người thực hiện phải bảo đảm mỗi index cũ được ghép với đúng khóa mới.

Với thay đổi một lần cần thao tác trực tiếp, `terraform state mv` cũng có thể chuyển địa chỉ:

```bash
terraform state mv 'terraform_data.service[0]' 'terraform_data.service["api"]'
```

Ưu tiên `moved` block trong thay đổi cấu hình được review và chia sẻ qua Git. Trước khi di chuyển state, sao lưu state theo quy trình backend, xác nhận workspace và backend đúng, rồi chạy plan để kiểm tra Terraform không đề xuất thay thế ngoài dự kiến.

## 15. Đổi khóa hoặc đổi cấu trúc map an toàn

Nếu đổi khóa `api` thành `orders-api`, Terraform mặc định nhận diện một địa chỉ bị xóa và một địa chỉ mới được tạo. Nếu đây chỉ là đổi tên identity và resource thực tế cần được giữ, hãy dùng `moved` block:

```hcl
moved {
  from = terraform_data.service["api"]
  to   = terraform_data.service["orders-api"]
}
```

Sau khi thêm block, chạy plan và xác nhận Terraform hiển thị việc di chuyển state thay vì destroy/create resource. Giữ các `moved` block đủ lâu theo chính sách tương thích của module để người dùng nâng cấp từ phiên bản cũ có thể chuyển state.

Nếu khóa thay đổi vì đối tượng thực sự được thay bằng một đối tượng khác, không dùng `moved` để che replacement. Khi đó, destroy/create có thể là hành vi đúng. Quyết định phụ thuộc identity thực tế, dữ liệu và vòng đời tài nguyên.

## 16. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `for_each` không chấp nhận list | `for_each` chỉ nhận map hoặc set(string) | Dùng map có khóa rõ ràng hoặc `toset` nếu phần tử là identity duy nhất. |
| Hai object tạo cùng một khóa map | Thuộc tính định danh bị trùng | Kiểm tra uniqueness và sửa dữ liệu nguồn. |
| Plan báo khóa chưa biết tại thời điểm apply | Khóa phụ thuộc ID hoặc output được tạo trong cùng lần apply | Dùng khóa tĩnh từ input; để giá trị computed nằm trong `each.value`. |
| Terraform từ chối collection sensitive | Khóa có thể lộ trong địa chỉ resource | Tách identity công khai khỏi secret; chỉ tham chiếu secret ở thuộc tính cần thiết. |
| Instance bị destroy/create sau khi đổi tên khóa | Địa chỉ state thay đổi | Dùng `moved` block hoặc `terraform state mv` khi identity không đổi. |
| Chuyển từ count sang for_each tạo nhiều replacement | Chưa ánh xạ địa chỉ số sang khóa mới | Xác định ánh xạ từng instance và thêm moved blocks. |
| Thứ tự tạo resource khác mong đợi | Map/set không biểu diễn thứ tự thực thi | Dùng dependency reference hoặc `depends_on` khi có phụ thuộc thực sự; không dựa vào thứ tự collection. |
| Instance biến mất sau khi đặt `enabled = false` | Bộ lọc loại khóa khỏi `for_each` | Chỉ lọc nếu muốn Terraform destroy instance đó; nếu muốn giữ, mô hình hóa trạng thái khác. |

## 17. Quy trình kiểm tra for_each

Khi thêm hoặc thay đổi `for_each`, thực hiện các bước sau:

1. Xác định identity của đối tượng và chọn map key hoặc set element ổn định.
2. Xác nhận map/set và tập khóa đã biết ở thời điểm plan.
3. Kiểm tra khóa duy nhất, không nhạy cảm và không sinh từ hàm không thuần.
4. Dùng `terraform fmt` và `terraform validate` để kiểm tra cấu hình.
5. Chạy `terraform plan` và đọc địa chỉ từng instance được tạo, cập nhật hoặc xóa.
6. Nếu đổi địa chỉ hiện có, thêm `moved` block hoặc lập kế hoạch `state mv` có kiểm soát.
7. Kiểm tra workspace, backend, resource phụ thuộc và dữ liệu trước khi apply.
8. Sau apply, dùng `terraform state list` và `terraform state show` để xác nhận identity.

Ví dụ lệnh kiểm tra:

```bash
terraform fmt -check
terraform validate
terraform plan
terraform state list
```

Plan là bước quan trọng để xác minh Terraform hiểu đúng mapping giữa khóa và instance. Nếu một khóa không còn trong cấu hình, hãy chắc chắn việc destroy instance đó là chủ đích trước khi apply.

## 18. Bài thực hành

Tạo root module dùng `terraform_data` để quản lý danh sách dịch vụ bằng map. Không cần tài khoản cloud.

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "services" {
  type = map(object({
    port     = number
    replicas = number
    enabled  = bool
  }))
  default = {
    api = {
      port     = 8080
      replicas = 2
      enabled  = true
    }
    worker = {
      port     = 9090
      replicas = 1
      enabled  = true
    }
    scheduler = {
      port     = 9091
      replicas = 1
      enabled  = false
    }
  }
}

resource "terraform_data" "service" {
  for_each = {
    for name, service in var.services : name => service
    if service.enabled
  }

  input = {
    name     = each.key
    port     = each.value.port
    replicas = each.value.replicas
  }
}

output "service_ids" {
  value = {
    for name, service in terraform_data.service : name => service.id
  }
}
```

Thực hiện các yêu cầu:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`; liệt kê các địa chỉ instance dự kiến.
2. Apply trong thư mục lab và chạy `terraform state list`.
3. Thêm khóa `reporting` vào map; xác nhận chỉ một instance mới được tạo.
4. Thay đổi `port` của `api`; xác định instance nào bị ảnh hưởng.
5. Đổi `enabled` của `worker` thành `false`; giải thích vì sao instance `worker` bị loại khỏi cấu hình và plan đề xuất destroy.
6. Thử đổi khóa `api` thành `orders-api`; quan sát địa chỉ cũ và mới trong plan.
7. Thêm `moved` block nếu mục tiêu chỉ là đổi tên khóa mà vẫn giữ resource hiện có; chạy plan và kiểm tra hành động di chuyển.
8. Tạo một biến `set(string)` cho danh sách region, dùng `toset` với list có phần tử trùng và giải thích kết quả.
9. Dùng `terraform destroy` để dọn các resource thử nghiệm sau khi hoàn thành.

Trong báo cáo, giải thích vì sao map key được chọn làm identity, khi nào nên dùng set, và điều gì xảy ra với state nếu thay đổi khóa mà không có `moved` block.

## Tự kiểm tra

- `for_each` nhận những kiểu dữ liệu nào?
- Với map và set(string), `each.key` và `each.value` khác nhau ra sao?
- Vì sao map key nên ổn định và có ý nghĩa nghiệp vụ?
- Khi nào nên chuyển list thành set và khi nào cần tạo map từ list(object)?
- Vì sao khóa của `for_each` phải biết được tại thời điểm plan?
- Tại sao không dùng secret hoặc UUID sinh động làm khóa?
- Đổi khóa có thể ảnh hưởng state như thế nào?
- `moved` block giúp chuyển từ `count` sang `for_each` ra sao?
- `for_each` khác `dynamic` block ở phạm vi tạo instance như thế nào?
