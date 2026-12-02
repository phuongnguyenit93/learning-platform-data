# Giá trị thiếu, null và chuỗi rỗng khác nhau thế nào

Khi truyền đầu vào cho cấu hình Infrastructure as Code (IaC), ba trạng thái thường bị nhầm lẫn là **không cung cấp giá trị**, **cung cấp `null`** và **cung cấp chuỗi rỗng `""`**. Chúng có thể dẫn đến kết quả khác nhau: dùng giá trị mặc định, bỏ qua thuộc tính, hoặc gửi một giá trị chuỗi có độ dài bằng không đến provider hay API.

Sự khác biệt này ảnh hưởng trực tiếp đến cấu hình tài nguyên, module dùng chung, biến môi trường, dữ liệu YAML/JSON và đầu ra giữa các module. Trong module **DEVOPS_IAC_FUNDAMENTALS**, hiểu đúng các trạng thái đầu vào giúp mô tả trạng thái hạ tầng mong muốn chính xác, tránh thay đổi ngoài ý muốn và giữ hành vi nhất quán giữa các môi trường.

## Ba trạng thái cần phân biệt

### Giá trị bị thiếu (missing hoặc omitted)

Một giá trị bị thiếu khi trường, thuộc tính hoặc biến không được cung cấp trong nguồn dữ liệu hay lời gọi module. Không có giá trị tường minh nào được gửi cho vị trí đó.

Ví dụ với một object:

```hcl
{
  name = "orders-api"
}
```

Object này có thuộc tính `name`, nhưng không có thuộc tính `description`. Nếu kiểu dữ liệu hoặc hàm xử lý yêu cầu `description`, cần xác định rõ trường này là bắt buộc, có mặc định hay được phép vắng mặt.

Với input variable của Terraform, nếu biến bắt buộc không có giá trị và không có `default`, Terraform báo lỗi khi cần giá trị đó. Nếu biến có `default` và người gọi không truyền biến, Terraform dùng giá trị mặc định.

### Giá trị null

`null` biểu thị sự vắng mặt của một giá trị theo ngữ nghĩa của kiểu dữ liệu hoặc ngôn ngữ cấu hình. Trong Terraform, `null` là một giá trị đặc biệt có thể được gán cho biến, thuộc tính hoặc biểu thức.

Ví dụ:

```hcl
variable "description" {
  type    = string
  default = null
}

locals {
  resource_description = var.description
}
```

Ở đây, biến có giá trị `null` khi không được truyền và không có giá trị mặc định khác. Khi `null` được gán cho một đối số tài nguyên, Terraform thường coi đối số đó như không được cấu hình và để provider hoặc API áp dụng hành vi mặc định của chúng. Ý nghĩa cuối cùng vẫn phụ thuộc schema của resource, provider và API.

`null` không phải chuỗi ký tự `"null"`. Một chuỗi có nội dung `null` vẫn là một giá trị string bình thường.

### Chuỗi rỗng

Chuỗi rỗng `""` là một giá trị string hợp lệ có độ dài bằng không. Nó đã được cung cấp tường minh và có thể mang ý nghĩa “đặt thuộc tính thành chuỗi rỗng”.

```hcl
variable "description" {
  type    = string
  default = ""
}
```

Nếu người gọi truyền `description = ""`, Terraform nhận một chuỗi rỗng. Provider có thể chấp nhận, từ chối hoặc diễn giải nó theo hợp đồng API. Không nên tự giả định rằng chuỗi rỗng tương đương với việc bỏ qua thuộc tính.

Chuỗi chỉ chứa khoảng trắng, ví dụ `"   "`, cũng không phải chuỗi rỗng. Nếu nghiệp vụ coi giá trị chỉ có khoảng trắng là không hợp lệ hoặc tương đương trống, cần chuẩn hóa bằng `trimspace` và xác thực rõ ràng.

## Bảng so sánh nhanh

| Trạng thái | Ví dụ | Ý nghĩa | Hành vi thường gặp |
| --- | --- | --- | --- |
| Thiếu | Không có khóa `description` | Không cung cấp trường | Có thể dùng default, hoặc báo lỗi nếu bắt buộc |
| Null | `description = null` | Giá trị biểu thị sự vắng mặt | Có thể làm thuộc tính bị bỏ qua; tùy ngữ nghĩa của công cụ/provider |
| Chuỗi rỗng | `description = ""` | Đã cung cấp string có độ dài 0 | Có thể được gửi như giá trị tường minh |
| Chuỗi khoảng trắng | `description = "   "` | String có ký tự khoảng trắng | Thường khác chuỗi rỗng cho đến khi chuẩn hóa |
| Chuỗi chữ `null` | `description = "null"` | String chứa bốn ký tự | Không phải giá trị null |

Điểm cần nhớ là “không có dữ liệu”, “không có giá trị theo ngữ nghĩa” và “có giá trị nhưng nội dung rỗng” là ba ý định khác nhau. Hợp đồng đầu vào cần quy định rõ ý định nào được phép.

## Cách Terraform xử lý input variable

Một input variable có thể có `default` và thuộc tính `nullable`.

```hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "description" {
  type     = string
  default  = null
  nullable = true
}

variable "environment" {
  type     = string
  nullable = false
}
```

Các trường hợp quan trọng:

- `region` không được truyền: Terraform dùng `"ap-southeast-1"`.
- `description` không được truyền: Terraform dùng `null` vì đó là default.
- `description` được truyền là `""`: Terraform nhận chuỗi rỗng.
- `description` được truyền là `null` và `nullable = true`: biến có thể nhận `null`.
- `environment` không có default và không được truyền: Terraform báo thiếu giá trị bắt buộc.
- `environment` được truyền là `null` trong khi `nullable = false`: Terraform từ chối giá trị null.

`nullable = false` kiểm soát việc biến có được phép nhận `null` hay không. Nó không biến chuỗi rỗng thành giá trị hợp lệ theo nghiệp vụ; nếu chuỗi rỗng không được chấp nhận, cần thêm validation.

Ví dụ kiểm tra một chuỗi bắt buộc:

```hcl
variable "environment" {
  type     = string
  nullable = false

  validation {
    condition     = trimspace(var.environment) != ""
    error_message = "environment phải là chuỗi không rỗng và không chỉ chứa khoảng trắng."
  }
}
```

Ở đây có hai lớp kiểm soát: `nullable = false` chặn null; `validation` chặn chuỗi rỗng và chuỗi chỉ có khoảng trắng. Điều này giúp thông báo lỗi xuất hiện gần nguồn đầu vào thay vì thất bại muộn khi provider gọi API.

## Thuộc tính tùy chọn trong object

Terraform hỗ trợ thuộc tính tùy chọn trong object type constraint. Có thể dùng `optional(type)` hoặc `optional(type, default)`.

```hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string)
    port        = optional(number, 8080)
  })
}
```

Với kiểu trên:

- `name` là bắt buộc.
- Nếu `description` bị bỏ qua, thuộc tính nhận `null`.
- Nếu `description = null`, thuộc tính vẫn nhận `null` vì không khai báo giá trị mặc định riêng.
- Nếu `port` bị bỏ qua hoặc được truyền là `null`, giá trị mặc định `8080` được sử dụng.
- Nếu `description = ""`, đó là chuỗi rỗng tường minh và vẫn khác `null`.

Ví dụ gọi module:

```hcl
module "orders_api" {
  source = "./modules/service"

  service = {
    name = "orders-api"
    # description bị bỏ qua
    port = 9000
  }
}
```

Thiết kế object type rõ ràng giúp module có hợp đồng đầu vào ổn định. Dùng `optional(string)` khi thuộc tính có thể vắng mặt và phần xử lý phía sau cần phân biệt null. Dùng `optional(string, "...")` khi muốn một giá trị mặc định được áp dụng cho cả trường hợp bị bỏ qua và trường hợp được truyền null.

## Kiểm tra khóa bị thiếu và khóa có giá trị null

Với map, cần phân biệt một khóa không tồn tại với khóa tồn tại nhưng có giá trị null. Hàm `lookup` trả về default khi khóa không có trong map; nếu khóa tồn tại với giá trị null, kết quả vẫn là null.

```hcl
variable "settings" {
  type = map(string)
  default = {
    # region không được khai báo
    description = ""
    owner       = null
  }
}

locals {
  has_region = contains(keys(var.settings), "region")
  region     = lookup(var.settings, "region", "ap-southeast-1")
  description = lookup(var.settings, "description", "default description")
  owner       = lookup(var.settings, "owner", "platform-team")
}
```

Trong ví dụ:

- `region` không có khóa nên `lookup` trả về default.
- `description` có khóa với chuỗi rỗng nên kết quả vẫn là `""`, không dùng default.
- `owner` có khóa với giá trị null nên kết quả là null, không dùng default của `lookup`.
- `contains(keys(...), "region")` cho phép xác định khóa có tồn tại hay không.

Nếu cần phân biệt đủ cả ba trường hợp, hãy kiểm tra sự tồn tại của khóa trước, sau đó kiểm tra null và cuối cùng kiểm tra chuỗi rỗng. Đừng dùng một phép fallback duy nhất nếu nghiệp vụ cần giữ lại sự khác biệt đó.

## Các hàm thường dùng và những bẫy ngữ nghĩa

### `lookup`

`lookup(map, key, default)` dùng giá trị mặc định khi khóa không tồn tại. Nó không thay thế null hoặc chuỗi rỗng ở một khóa đã tồn tại.

```hcl
lookup(var.tags, "owner", "unknown")
```

Nếu `owner` không có trong map, kết quả là `"unknown"`. Nếu `owner = ""`, kết quả là chuỗi rỗng. Nếu `owner = null` và kiểu dữ liệu cho phép, kết quả là null.

### `coalesce`

`coalesce` trả về giá trị đầu tiên khác null và khác chuỗi rỗng. Do đó, nó hữu ích khi muốn dùng giá trị fallback cho cả null lẫn `""`:

```hcl
locals {
  effective_name = coalesce(var.name, "unnamed-service")
}
```

Không dùng `coalesce` nếu cần phân biệt null với chuỗi rỗng, vì hàm này coi cả hai là trường hợp cần bỏ qua. Chuỗi chỉ có khoảng trắng không phải chuỗi rỗng; dùng `trimspace` nếu muốn loại bỏ khoảng trắng trước khi chọn fallback.

### `try` và `can`

`try` trả về biểu thức đầu tiên không phát sinh lỗi; `can` kiểm tra một biểu thức có thể được đánh giá mà không lỗi hay không. Chúng hữu ích khi xử lý cấu trúc đầu vào không đồng nhất, nhưng **không phải phép kiểm tra null**.

```hcl
locals {
  optional_name = try(var.config.name, null)
  has_name_path = can(var.config.name)
  name_is_null  = local.has_name_path ? local.optional_name == null : false
}
```

Nếu `var.config.name` tồn tại và có giá trị null, `try` vẫn trả về null vì biểu thức không lỗi. Nếu thuộc tính không tồn tại và truy cập gây lỗi, `try` mới chuyển sang giá trị dự phòng.

### `trimspace` và kiểm tra chuỗi rỗng

`trimspace` loại bỏ khoảng trắng ở hai đầu chuỗi. Có thể kết hợp với validation để từ chối chuỗi rỗng hoặc chỉ chứa khoảng trắng:

```hcl
condition = trimspace(var.owner) != ""
```

Hãy chỉ chuẩn hóa như vậy khi hợp đồng dữ liệu cho phép. Có những trường hợp khoảng trắng có ý nghĩa và cần được giữ nguyên.

## Null trong thuộc tính tài nguyên

Trong Terraform, đặt đối số tài nguyên thành null thường có ý nghĩa như không cấu hình đối số đó. Provider có thể bỏ qua trường và để API dùng default, hoặc áp dụng hành vi riêng được định nghĩa trong schema.

Ví dụ minh họa:

```hcl
variable "service_description" {
  type    = string
  default = null
}

resource "example_service" "api" {
  name        = "orders-api"
  description = var.service_description
}
```

`example_service` là resource minh họa, không phải resource thuộc provider cụ thể. Nếu `service_description` là null, cách provider xử lý trường `description` cần được kiểm tra trong tài liệu provider/API. Có API phân biệt trường bị bỏ qua với trường được gửi null; có API xem null là yêu cầu xóa hoặc reset thuộc tính. Không thể suy ra toàn bộ hành vi chỉ từ cú pháp HCL.

Chuỗi rỗng lại có thể được gửi như một giá trị tường minh:

```hcl
description = ""
```

API có thể chấp nhận chuỗi rỗng, từ chối vì không hợp lệ hoặc coi nó là yêu cầu xóa nội dung. Hãy thử trong môi trường an toàn và đọc hợp đồng API trước khi dùng làm quy ước cho module dùng chung.

## Khác biệt khi biểu diễn trong YAML và JSON

Nguồn cấu hình bên ngoài cũng có cách biểu diễn khác nhau. Với YAML:

```yaml
service:
  name: orders-api
  description: ""
  owner: null
  # region bị bỏ qua
```

Với JSON:

```json
{
  "service": {
    "name": "orders-api",
    "description": "",
    "owner": null
  }
}
```

Trong hai ví dụ:

- Không có khóa `region` nghĩa là khóa bị thiếu.
- `description: ""` là chuỗi rỗng.
- `owner: null` là giá trị null.

Trong YAML, một khai báo như `owner:` thường được parser diễn giải thành null; viết `owner: ""` để biểu thị chuỗi rỗng. Viết `owner: "null"` để biểu thị chuỗi gồm các ký tự `null`. Khi dữ liệu đi qua nhiều lớp parser hoặc template, cần kiểm tra kiểu dữ liệu sau khi parse thay vì chỉ nhìn văn bản hiển thị.

JSON không có cú pháp `undefined`. Một thuộc tính không được đưa vào object khác với thuộc tính có giá trị null. Khi serialize dữ liệu, hãy xác định rõ có cần loại bỏ khóa hay cần giữ khóa với giá trị null. Sự khác biệt này đặc biệt quan trọng với API dạng PATCH, nơi bỏ trường có thể có nghĩa “giữ nguyên”, còn gửi null có thể có nghĩa “xóa giá trị hiện tại”. Quy tắc cụ thể phải theo API đích.

## Đầu ra module và hợp đồng giữa các thành phần

Output của Terraform module công bố một giá trị để module cha hoặc quy trình bên ngoài tham chiếu. Giá trị output có thể là một chuỗi, số, object, collection hoặc null tùy biểu thức và hợp đồng của module.

```hcl
output "service_endpoint" {
  value = var.publish_endpoint ? aws_lb.api.dns_name : null
}
```

Trong ví dụ này, output có thể là null khi không công bố endpoint. Module tiêu thụ cần xử lý trường hợp đó trước khi dùng giá trị làm URL hoặc đầu vào cho tài nguyên khác.

Nếu muốn công bố một object với thuộc tính tùy chọn, có thể định nghĩa hợp đồng rõ ràng:

```hcl
output "service_info" {
  value = {
    name     = "orders-api"
    endpoint = var.publish_endpoint ? aws_lb.api.dns_name : null
  }
}
```

Object trên luôn có khóa `endpoint`, nhưng giá trị có thể null. Điều đó khác với một object không có khóa `endpoint`. Nếu bên tiêu thụ cần phân biệt hai trường hợp, phải thiết kế schema và cách tạo object tương ứng một cách tường minh.

Output nhạy cảm cần được đánh dấu bằng `sensitive = true` khi phù hợp:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

`sensitive` giúp Terraform che giá trị trong một số hiển thị CLI, nhưng không có nghĩa giá trị được loại khỏi state hoặc tự động mã hóa mọi nơi lưu trữ. Backend state vẫn cần mã hóa, phân quyền, logging an toàn và chính sách sao lưu phù hợp.

## Thiết kế hợp đồng đầu vào rõ ràng

Một module dễ dùng nên quy định cho từng trường:

1. Trường có bắt buộc hay không?
2. Nếu bị bỏ qua, dùng default nào?
3. Có cho phép null hay không?
4. Chuỗi rỗng có hợp lệ không?
5. Chuỗi chỉ có khoảng trắng có hợp lệ không?
6. Null có nghĩa bỏ qua thuộc tính, reset giá trị hay xóa cấu hình trên API đích?
7. Output có thể null hoặc thiếu thuộc tính không, và module tiêu thụ phải xử lý ra sao?

Ví dụ bảng hợp đồng:

| Thuộc tính | Bắt buộc | Cho phép null | Cho phép `""` | Hành vi khi thiếu |
| --- | --- | --- | --- | --- |
| `name` | Có | Không | Không | Báo lỗi |
| `description` | Không | Có | Có nếu API chấp nhận | Dùng null để bỏ qua thuộc tính |
| `port` | Không | Theo kiểu và default | Không áp dụng cho number | Dùng 8080 |
| `owner` | Theo chính sách tổ chức | Có thể không | Thường không | Dùng giá trị mặc định hoặc báo lỗi |

Đây là ví dụ chính sách, không phải quy tắc chung cho mọi module. Hợp đồng phải dựa trên ý nghĩa nghiệp vụ và hành vi thực tế của provider/API.

## Kiểm thử ba trạng thái

Đừng chỉ kiểm thử trường hợp đầu vào có giá trị bình thường. Với mỗi thuộc tính tùy chọn, nên có các trường hợp sau:

| Trường hợp kiểm thử | Đầu vào | Điều cần xác minh |
| --- | --- | --- |
| Bị thiếu | Không truyền khóa hoặc biến | Default hoặc lỗi bắt buộc được áp dụng đúng |
| Null | Truyền `null` | Biến/thuộc tính có cho phép null; hành vi bỏ qua/reset đúng hợp đồng |
| Chuỗi rỗng | Truyền `""` | Không bị vô tình đổi thành null hoặc default |
| Chỉ khoảng trắng | Truyền `"   "` | Validation hoặc chuẩn hóa theo quy định |
| Giá trị hợp lệ | Truyền giá trị cụ thể | Giá trị được chuyển đúng đến tài nguyên |
| Kiểu sai | Truyền number cho string hoặc object sai cấu trúc | Lỗi được phát hiện sớm và dễ hiểu |

Với Terraform, có thể dùng `terraform validate`, `terraform plan` và test framework phù hợp để kiểm tra từng trường hợp. Dùng môi trường thử nghiệm hoặc mock/provider test khi thao tác có thể tạo tài nguyên thật. Đọc plan để xác nhận null và chuỗi rỗng tạo ra hành vi dự kiến; không chỉ kiểm tra rằng cấu hình vượt qua kiểm tra cú pháp.

## Những nhầm lẫn thường gặp

- **Cho rằng thiếu và null luôn giống nhau.** Chúng có thể cùng dẫn đến một default trong một số cấu trúc, nhưng vẫn khác nhau trong map, object và API.
- **Cho rằng null và `""` tương đương.** Null biểu thị không có giá trị theo ngữ nghĩa; chuỗi rỗng là một giá trị string tường minh.
- **Cho rằng `lookup` thay null bằng default.** Default chỉ dùng khi khóa không tồn tại; khóa tồn tại với null vẫn trả về null.
- **Dùng `coalesce` khi cần phân biệt null và chuỗi rỗng.** `coalesce` bỏ qua cả hai.
- **Cho rằng `try` phát hiện null.** `try` bắt lỗi đánh giá biểu thức; biểu thức trả về null mà không lỗi vẫn là kết quả hợp lệ.
- **Cho rằng `nullable = false` cấm chuỗi rỗng.** Cần validation riêng để cấm chuỗi rỗng hoặc chỉ có khoảng trắng.
- **Cho rằng output `sensitive` không nằm trong state.** Sensitive chủ yếu kiểm soát hiển thị; state vẫn cần được bảo vệ.
- **Cho rằng API PATCH luôn xử lý null giống nhau.** Phải kiểm tra hợp đồng của API cụ thể.

## Bài tập tự kiểm tra

Một module nhận object `service` gồm `name`, `description` và `port`. `name` bắt buộc; `description` có thể bỏ qua; `port` mặc định là 8080. Hãy xác định kết quả mong muốn cho các đầu vào sau:

| Đầu vào | Câu hỏi cần trả lời |
| --- | --- |
| `{ name = "api" }` | `description` nhận null hay chuỗi rỗng? `port` nhận giá trị nào? |
| `{ name = "api", description = null }` | Có khác trường hợp bỏ qua `description` không với kiểu `optional(string)`? |
| `{ name = "api", description = "" }` | Giá trị nào được truyền cho module con? |
| `{ name = "api", port = null }` | `optional(number, 8080)` xử lý null thế nào? |
| `{ name = "api", description = "   " }` | Có cần validation hoặc trimspace không? |

Gợi ý: với `optional(string)` không có default, thuộc tính bị bỏ qua và thuộc tính được truyền null đều trở thành null; chuỗi rỗng vẫn được giữ nguyên. Với `optional(number, 8080)`, giá trị mặc định được dùng khi thuộc tính bị bỏ qua hoặc được truyền null. Chuỗi chỉ chứa khoảng trắng vẫn là string khác rỗng nếu chưa chuẩn hóa.

Khi thiết kế đầu vào và đầu ra IaC, hãy quy định riêng ý nghĩa của **thiếu**, **null** và **chuỗi rỗng**. Kiểm tra chúng ở ranh giới module, xác thực kiểu và nội dung, đồng thời xác nhận cách provider/API chuyển các giá trị đó thành thay đổi tài nguyên. Hợp đồng rõ ràng giúp cấu hình dễ tái sử dụng, plan dễ dự đoán và giảm sai lệch giữa các môi trường.
