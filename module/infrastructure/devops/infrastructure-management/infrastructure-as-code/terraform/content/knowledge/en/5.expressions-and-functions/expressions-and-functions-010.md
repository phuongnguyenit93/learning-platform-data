# Kiểm tra biểu thức tương tác bằng terraform console

Terraform dùng biểu thức HCL để kết hợp biến đầu vào, giá trị cục bộ, thuộc tính tài nguyên và hàm thành những giá trị cấu hình cần thiết. Khi một biểu thức trả về kết quả khác mong đợi, việc đọc lại mã nguồn đôi khi chưa đủ để xác định lỗi nằm ở kiểu dữ liệu, toán tử, điều kiện hay cấu trúc collection. `terraform console` cung cấp một môi trường tương tác để nhập biểu thức và quan sát kết quả ngay trong ngữ cảnh của dự án.

Trong quy trình quản lý hạ tầng bằng Terraform, console giúp người phát triển thử nghiệm cách tính tên tài nguyên, lọc danh sách, ghép map, tạo subnet CIDR hoặc kiểm tra điều kiện trước khi đưa biểu thức vào resource và module. Công cụ này đặc biệt hữu ích khi cấu hình sử dụng nhiều biến, biểu thức `for`, hàm chuyển đổi hoặc giá trị lồng nhau.

Sau bài học này, người học có thể:

- Khởi chạy `terraform console` với đúng thư mục cấu hình và bộ biến của môi trường.
- Đánh giá biến, local, toán tử, biểu thức điều kiện và hàm HCL trong phiên tương tác.
- Kiểm tra kiểu và cấu trúc của một giá trị bằng `type`.
- Thử biểu thức `for`, hàm collection và các hàm xử lý chuỗi, số, CIDR.
- Nhận biết giá trị `null`, lỗi đánh giá và giá trị chưa xác định.
- Dùng console để khoanh vùng lỗi trước khi chạy `terraform plan` và review thay đổi.

## 1. `terraform console` dùng để làm gì?

`terraform console` mở một REPL (Read-Eval-Print Loop): người dùng nhập một biểu thức, Terraform đánh giá biểu thức đó rồi in kết quả. Có thể nhập nhiều biểu thức trong cùng một phiên và sử dụng kết quả để kiểm tra từng phần của một phép tính phức tạp.

Ví dụ, sau khi mở console:

```text
$ terraform console
> 1 + 2
3
> upper("terraform")
"TERRAFORM"
> length(["api", "worker"])
2
```

Console đánh giá biểu thức theo ngôn ngữ Terraform. Vì vậy, người học có thể thử toán tử, tham chiếu biến, truy cập thuộc tính, biểu thức điều kiện, biểu thức `for` và các hàm có sẵn mà không cần tạo một resource chỉ để xem kết quả.

Console phù hợp với các câu hỏi như:

- Biểu thức này trả về `string`, `number`, `list`, `map` hay `object`?
- Vì sao điều kiện không chọn nhánh mà tôi mong đợi?
- Danh sách sau khi lọc còn những phần tử nào?
- Hàm `merge`, `flatten`, `lookup` hoặc `cidrsubnet` tạo ra kết quả gì?
- Giá trị của local được tính từ nhiều biến có đúng cấu trúc không?
- Thuộc tính resource đã có giá trị trong state hay vẫn chưa xác định?

`terraform console` chỉ phục vụ việc đánh giá biểu thức và quan sát giá trị. Nó không thay thế `terraform plan` để xem thay đổi hạ tầng và không thực hiện `terraform apply`.

## 2. Chuẩn bị thư mục và dữ liệu đầu vào

Console làm việc trong thư mục cấu hình hiện tại. Nó có thể đọc các khai báo `variable`, `locals`, module và thông tin state có sẵn trong ngữ cảnh dự án. Trước khi chạy, hãy chuyển tới đúng thư mục root module mà bạn muốn kiểm tra.

Ví dụ cấu trúc tối giản:

```text
network-config/
├── main.tf
├── variables.tf
├── locals.tf
└── development.tfvars
```

**variables.tf**

```hcl
variable "environment" {
  type = string
}

variable "application_name" {
  type = string
}

variable "subnet_cidrs" {
  type = list(string)
}

variable "common_tags" {
  type    = map(string)
  default = {}
}
```

**development.tfvars**

```hcl
environment      = "development"
application_name = "catalog"
subnet_cidrs     = ["10.20.1.0/24", "10.20.2.0/24", "10.20.3.0/24"]
common_tags = {
  owner      = "platform"
  managed_by = "terraform"
}
```

**locals.tf**

```hcl
locals {
  name_prefix = "${var.application_name}-${var.environment}"

  subnet_names = [
    "private-a",
    "private-b",
    "private-c",
  ]

  subnet_map = {
    for index, cidr in var.subnet_cidrs :
    local.subnet_names[index] => cidr
  }
}
```

Trước khi dùng console trong một dự án mới, khởi tạo thư mục làm việc:

```bash
terraform init
```

`init` chuẩn bị backend, provider và module mà cấu hình khai báo. Nếu dự án chưa cần provider hoặc module ngoài, bước khởi tạo vẫn giúp chuẩn bị thư mục làm việc Terraform. Khi làm việc với repository của nhóm, hãy tuân thủ lock file và quy trình khởi tạo đã thống nhất.

Khởi chạy console với bộ biến phát triển:

```bash
terraform console -var-file="development.tfvars"
```

Nếu dự án dùng các tệp biến tự động như `terraform.tfvars` hoặc `*.auto.tfvars`, Terraform sẽ nạp theo quy tắc đặt tên của nó. Với môi trường có nhiều tệp biến, truyền rõ `-var-file` giúp tránh kiểm tra nhầm dữ liệu. Có thể truyền thêm biến bằng `-var`, nhưng cần chú ý cách đặt dấu nháy theo shell đang dùng.

Để kết thúc phiên, nhập `exit` hoặc nhấn `Ctrl+D` trên terminal hỗ trợ EOF. Trên một số terminal Windows, tổ hợp phím kết thúc có thể khác; dùng `exit` là cách dễ nhớ và nhất quán.

## 3. Đọc giá trị biến, local và kiểu dữ liệu

Trong console, có thể tham chiếu biến đầu vào bằng `var.<tên>` và local bằng `local.<tên>`.

Với ví dụ ở trên:

```hcl
> var.environment
"development"

> var.application_name
"catalog"

> local.name_prefix
"catalog-development"

> local.subnet_names
[
  "private-a",
  "private-b",
  "private-c",
]
```

Khi một biểu thức trả về object hoặc map, console hiển thị các thuộc tính và giá trị để người dùng quan sát cấu trúc:

```hcl
> local.subnet_map
{
  "private-a" = "10.20.1.0/24"
  "private-b" = "10.20.2.0/24"
  "private-c" = "10.20.3.0/24"
}
```

### Dùng `type` để kiểm tra kiểu

Hàm `type` là tiện ích chỉ dùng trong Terraform console để xem kiểu của một biểu thức. Nó không phải hàm có thể gọi trong cấu hình `.tf` thông thường.

```hcl
> type(var.environment)
string

> type(var.subnet_cidrs)
list(string)

> type(var.common_tags)
map(string)

> type(local.subnet_map)
object({
    "private-a": string,
    "private-b": string,
    "private-c": string,
})
```

Kết quả cụ thể có thể được trình bày theo cách khác tùy phiên bản Terraform và giá trị đang kiểm tra. Điều quan trọng là xác nhận được kiểu ngoài cùng và cấu trúc lồng nhau. Nếu một giá trị dự kiến là map nhưng thực tế lại là list hoặc object, hãy kiểm tra biểu thức tạo ra giá trị đó trước khi truyền vào resource.

## 4. Thử toán tử và biểu thức điều kiện

HCL hỗ trợ các phép toán số học, so sánh, logic và nối chuỗi. Console cho phép thử một phép tính nhỏ để xác nhận thứ tự và kết quả trước khi sử dụng trong cấu hình.

### Toán tử số học và so sánh

```hcl
> 3 * 4 + 2
14

> 10 % 3
1

> 5 >= 3
true

> "production" == "development"
false
```

### Toán tử logic

```hcl
> true && false
false

> true || false
true

> !false
true
```

Toán tử `&&` và `||` thường được dùng để kết hợp điều kiện. Hãy kiểm tra từng vế riêng trong console nếu một biểu thức dài trả về kết quả bất ngờ.

### Biểu thức điều kiện

Biểu thức điều kiện có dạng:

```hcl
condition ? true_value : false_value
```

Ví dụ xác định số lượng instance:

```hcl
> var.environment == "production" ? 3 : 1
1
```

Hoặc tạo hậu tố theo môi trường:

```hcl
> var.environment == "production" ? "prod" : "nonprod"
"nonprod"
```

Hai nhánh kết quả cần có kiểu tương thích để Terraform xác định được kiểu chung. Nếu một nhánh trả về list còn nhánh kia trả về chuỗi đơn, biểu thức có thể lỗi hoặc dẫn tới chuyển đổi không như ý. Hãy kiểm tra kiểu của từng nhánh và giữ cùng cấu trúc khi đó là yêu cầu của cấu hình.

## 5. Thử biểu thức `for` với list, map và object

Biểu thức `for` tạo collection mới từ một collection hiện có. Đây là công cụ quan trọng để chuẩn hóa đầu vào, lọc phần tử hoặc chuyển list thành map trước khi dùng với `for_each`.

### Biến đổi list

Giả sử `var.subnet_cidrs` chứa danh sách CIDR:

```hcl
> [for name in local.subnet_names : upper(name)]
[
  "PRIVATE-A",
  "PRIVATE-B",
  "PRIVATE-C",
]
```

Ví dụ trên cho thấy cách biến đổi từng phần tử từ tên subnet sang chữ hoa. Có thể dùng `for` để tạo nhãn hoặc chuỗi tên:

```hcl
> [for name in local.subnet_names : "${local.name_prefix}-${name}"]
[
  "catalog-development-private-a",
  "catalog-development-private-b",
  "catalog-development-private-c",
]
```

### Lọc phần tử bằng điều kiện `if`

```hcl
> [for name in local.subnet_names : name if endswith(name, "-a")]
[
  "private-a",
]
```

Phần `if` ở cuối biểu thức giữ lại những phần tử thỏa điều kiện. Nếu kết quả rỗng, hãy kiểm tra dữ liệu nguồn và điều kiện lọc riêng biệt.

### Tạo map từ list

```hcl
> {for index, name in local.subnet_names : name => index}
{
  "private-a" = 0
  "private-b" = 1
  "private-c" = 2
}
```

Trong biểu thức trên, `index` là chỉ số và `name` là giá trị của từng phần tử. Dạng `{ key => value }` tạo map hoặc object tùy cấu trúc kết quả. Nếu nhiều phần tử tạo cùng một khóa, Terraform sẽ báo lỗi trùng khóa; trong trường hợp muốn gom nhiều giá trị theo khóa, có thể dùng dấu `...` để bật grouping mode.

Ví dụ grouping mode:

```hcl
> {for name in ["api-a", "api-b", "worker-a"] : substr(name, length(name) - 1, 1) => name...}
{
  "a" = [
    "api-a",
    "worker-a",
  ]
  "b" = [
    "api-b",
  ]
}
```

Khi thử biểu thức tạo map, hãy xác nhận khóa là duy nhất hoặc grouping mode đã được dùng đúng mục đích. Điều này đặc biệt quan trọng nếu kết quả được truyền cho `for_each`, vì khóa góp phần xác định địa chỉ instance trong state.

## 6. Thử các hàm xử lý collection

Terraform có nhiều hàm để biến đổi list, map, set và object. Console giúp xem chính xác cấu trúc sau từng bước.

| Hàm | Công dụng | Ví dụ biểu thức |
| --- | --- | --- |
| `length` | Đếm phần tử hoặc độ dài chuỗi | `length(var.subnet_cidrs)` |
| `concat` | Nối nhiều list | `concat(["web"], ["api", "worker"])` |
| `flatten` | Làm phẳng các list lồng nhau | `flatten([["a"], ["b", "c"]])` |
| `distinct` | Loại phần tử trùng, giữ thứ tự xuất hiện đầu tiên | `distinct(["a", "b", "a"])` |
| `sort` | Sắp xếp list chuỗi | `sort(["worker", "api"])` |
| `compact` | Loại các chuỗi rỗng khỏi list chuỗi | `compact(["api", "", "worker"])` |
| `toset` | Chuyển collection thành set, loại phần tử trùng | `toset(["api", "api", "worker"])` |
| `keys` | Lấy danh sách khóa của map/object | `keys(var.common_tags)` |
| `values` | Lấy danh sách giá trị của map/object | `values(var.common_tags)` |
| `merge` | Ghép nhiều map/object; khóa phía sau ghi đè khóa trùng | `merge({team = "ops"}, {team = "platform"})` |

Thử một số biểu thức:

```hcl
> length(var.subnet_cidrs)
3

> concat(["web"], ["api", "worker"])
[
  "web",
  "api",
  "worker",
]

> flatten([["a"], ["b", "c"]])
[
  "a",
  "b",
  "c",
]

> distinct(["api", "worker", "api"])
[
  "api",
  "worker",
]

> merge({team = "ops"}, {team = "platform", cost_center = "42"})
{
  "cost_center" = "42"
  "team" = "platform"
}
```

Trong biểu thức `merge`, map đứng sau có độ ưu tiên khi trùng khóa. Nếu kết quả cuối không như dự kiến, hãy thử từng map riêng rồi ghép dần để xác định nguồn ghi đè.

### Chuyển đổi list, set, map

```hcl
> toset(["api", "worker", "api"])
toset([
  "api",
  "worker",
])

> tomap({development = "small", production = "large"})
{
  "development" = "small"
  "production" = "large"
}
```

Set không giữ thứ tự và không chứa phần tử trùng. Không nên chuyển list thành set nếu thứ tự hoặc số lần xuất hiện có ý nghĩa. Khi dùng collection cho `for_each`, hãy xác nhận khóa ổn định và không chứa dữ liệu chưa xác định.

## 7. Thử hàm xử lý chuỗi và định dạng tên

Tên resource, tag và tên module thường được tạo từ nhiều phần. Có thể thử các hàm chuỗi trực tiếp trong console.

| Hàm | Công dụng | Ví dụ |
| --- | --- | --- |
| `lower` / `upper` | Chuyển chữ thường / chữ hoa | `lower("PROD")` |
| `trimspace` | Loại khoảng trắng ở đầu và cuối | `trimspace(" api ")` |
| `replace` | Thay thế đoạn chuỗi | `replace("api_service", "_", "-")` |
| `join` | Ghép list chuỗi thành một chuỗi | `join("-", ["catalog", "prod"])` |
| `split` | Tách chuỗi thành list | `split(",", "web,api,worker")` |
| `format` | Định dạng chuỗi theo mẫu | `format("%s-%02d", "node", 3)` |
| `substr` | Lấy một phần chuỗi | `substr("terraform", 0, 4)` |
| `startswith` / `endswith` | Kiểm tra tiền tố / hậu tố | `startswith("prod-api", "prod")` |

Ví dụ xây dựng tên tài nguyên:

```hcl
> lower(replace("${var.application_name}_${var.environment}", "_", "-"))
"catalog-development"

> join("-", [var.application_name, var.environment, "private"])
"catalog-development-private"

> format("%s-%02d", "worker", 3)
"worker-03"
```

Nếu tên tài nguyên phải tuân theo giới hạn ký tự của nền tảng, console có thể giúp kiểm tra độ dài và dạng chuỗi trước khi đưa vào thuộc tính resource:

```hcl
> length(local.name_prefix)
19

> can(regex("^[a-z0-9-]+$", local.name_prefix))
true
```

`regex` tìm mẫu khớp và có thể báo lỗi nếu không khớp; `can` biến việc đánh giá thành công hay thất bại thành boolean để kiểm tra. Biểu thức kiểm tra ở đây chỉ minh họa quy tắc ký tự chữ thường, chữ số và dấu gạch ngang; giới hạn thực tế phụ thuộc loại tài nguyên và nhà cung cấp.

## 8. Thử hàm tra cứu, giá trị mặc định và xử lý lỗi

Các hàm `lookup`, `try`, `can` và `coalesce` thường dùng khi dữ liệu đầu vào có thể thiếu hoặc cần kiểm tra trước khi sử dụng.

### `lookup`: tra cứu khóa trong map

```hcl
> lookup(var.common_tags, "owner", "unknown")
"platform"

> lookup(var.common_tags, "cost_center", "unassigned")
"unassigned"
```

Cú pháp `lookup(map, key, default)` trả về giá trị theo khóa nếu tồn tại, nếu không thì trả về mặc định. Hàm này hữu ích khi một tag là tùy chọn và module cần giá trị dự phòng.

### `coalesce`: chọn giá trị đầu tiên không null hoặc không rỗng

```hcl
> coalesce(null, "", "development")
"development"
```

`coalesce` phù hợp khi các giá trị được phép có `null` hoặc chuỗi rỗng. Các đối số cần có kiểu tương thích. Không dùng giá trị mặc định tùy tiện nếu việc thiếu dữ liệu phải được xem là lỗi cấu hình.

### `try`: chọn biểu thức đầu tiên không phát sinh lỗi động

```hcl
> try(var.common_tags["owner"], "unknown")
"platform"

> try(var.common_tags["missing"], "unknown")
"unknown"
```

`try` hữu ích khi truy cập thuộc tính hoặc khóa có thể không tồn tại, hoặc khi cần xử lý lỗi đánh giá động. Tuy nhiên, không nên bọc mọi biểu thức trong `try` để che lỗi. Hãy dùng nó cho trường hợp dữ liệu thực sự tùy chọn và đặt giá trị dự phòng có ý nghĩa.

### `can`: kiểm tra biểu thức có đánh giá được không

```hcl
> can(regex("^catalog-", local.name_prefix))
true

> can(var.common_tags["missing"])
false
```

`can` trả về `true` nếu biểu thức có thể đánh giá thành công và `false` nếu biểu thức phát sinh lỗi động. Nó thường xuất hiện trong khối `validation` của biến để viết thông báo lỗi có chủ đích.

## 9. Thử các hàm số và mạng

Trong module hạ tầng, biểu thức số và CIDR thường dùng để tính số lượng, kích thước hoặc phân chia mạng.

### Hàm số

```hcl
> max(2, 5, 3)
5

> min(2, 5, 3)
2

> ceil(2.2)
3

> floor(2.8)
2

> abs(-7)
7
```

Có thể thử công thức để tính số bản sao hoặc dung lượng:

```hcl
> max(1, 3 - 1)
2

> ceil(10 / 3)
4
```

Hãy kiểm tra kiểu đầu vào và quy tắc làm tròn. Với số lượng resource, kết quả cuối phải thỏa yêu cầu của đối số nhận giá trị đó.

### Hàm CIDR

Terraform cung cấp các hàm mạng để tính subnet:

- `cidrhost(prefix, hostnum)` trả về địa chỉ IP tại chỉ số host trong dải.
- `cidrnetmask(prefix)` trả về subnet mask dạng IPv4.
- `cidrsubnet(prefix, newbits, netnum)` tạo subnet con từ một dải mạng.
- `cidrsubnets(prefix, newbits...)` tạo một chuỗi subnet con theo các độ dài bit bổ sung.

Thử trong console:

```hcl
> cidrhost("10.20.1.0/24", 10)
"10.20.1.10"

> cidrnetmask("10.20.1.0/24")
"255.255.255.0"

> cidrsubnet("10.20.0.0/16", 8, 1)
"10.20.1.0/24"

> cidrsubnet("10.20.0.0/16", 8, 2)
"10.20.2.0/24"
```

Trong `cidrsubnet`, `newbits` là số bit mượn thêm để tạo subnet con và `netnum` xác định subnet con nào trong dải. Khi thử địa chỉ mạng, hãy kiểm tra prefix, số bit bổ sung và giới hạn của dải cha để tránh tạo subnet chồng lấn hoặc vượt phạm vi.

## 10. Kiểm tra `null`, giá trị chưa xác định và kết quả phụ thuộc resource

Không phải mọi biểu thức đều có thể trả về một giá trị cụ thể ngay khi mở console. Terraform phân biệt giá trị đã biết, `null` và giá trị chưa xác định (unknown).

### `null` là giá trị không được cung cấp

```hcl
> null
null

> coalesce(null, "fallback")
"fallback"
```

`null` có thể được dùng để biểu thị một thuộc tính không được cung cấp. Khi truyền vào đối số resource, Terraform thường xem `null` như việc bỏ qua thuộc tính để áp dụng hành vi mặc định của cấu hình hoặc provider, nhưng kết quả cụ thể tùy schema.

### Giá trị chưa xác định

Một thuộc tính resource có thể chỉ được biết sau khi provider tạo hoặc đọc tài nguyên. Ví dụ, địa chỉ IP được cấp tự động hoặc ID do nền tảng tạo ra có thể chưa có giá trị tại thời điểm plan.

Trong console, biểu thức tham chiếu tới thuộc tính chưa biết có thể hiển thị dạng `(known after apply)` hoặc biểu diễn unknown tương ứng với phiên bản Terraform. Đây không nhất thiết là lỗi. Terraform đang thông báo rằng chưa đủ thông tin để tính kết quả cụ thể.

Có thể phân biệt ba tình huống:

| Kết quả | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Giá trị cụ thể | Biểu thức đã được đánh giá đầy đủ. | Đối chiếu với kết quả mong muốn. |
| `null` | Giá trị không được cung cấp hoặc được biểu thức trả về có chủ đích. | Kiểm tra default, nullable và schema của thuộc tính. |
| Unknown | Giá trị phụ thuộc vào thông tin chỉ có trong quá trình plan/apply hoặc từ tài nguyên chưa được biết. | Xem xét dùng console với `-plan` hoặc kiểm tra sau khi tài nguyên đã tồn tại. |

### Dùng `terraform console -plan`

Mặc định, console đánh giá trong ngữ cảnh cấu hình và state hiện tại. Khi cần xem biểu thức theo trạng thái dự kiến của một plan, có thể chạy:

```bash
terraform console -plan -var-file="development.tfvars"
```

Chế độ `-plan` yêu cầu Terraform tạo một kế hoạch trước khi mở console. Vì vậy, nó có thể cần backend, credential, provider và kết nối tới nền tảng để refresh hoặc tính toán thay đổi. Đây là thao tác lập kế hoạch, không phải apply; tuy nhiên, cần dùng đúng workspace và môi trường vì quá trình plan có thể truy vấn hạ tầng thực tế.

Ví dụ, nếu một local được tính từ thuộc tính resource:

```hcl
locals {
  service_endpoint = "https://${example_service.api.hostname}"
}
```

Nếu `hostname` chưa được biết trong state hiện tại, console thường không thể hiển thị endpoint cụ thể. Khi plan có đủ thông tin để dự đoán giá trị đó, `terraform console -plan` có thể cho kết quả hữu ích hơn. Nếu thuộc tính vẫn chỉ được cấp sau khi apply, giá trị vẫn có thể unknown.

## 11. Lần theo biểu thức phức tạp từng bước

Khi một local kết hợp nhiều hàm và collection, không nên kiểm tra toàn bộ biểu thức như một khối duy nhất. Hãy tách thành các biểu thức nhỏ và kiểm tra kết quả trung gian.

Ví dụ cấu hình:

```hcl
locals {
  enabled_services = [
    "api",
    "worker",
    "scheduler",
  ]

  service_tags = {
    owner       = "platform"
    environment = var.environment
  }

  service_names = [
    for name in local.enabled_services :
    "${var.application_name}-${var.environment}-${name}"
  ]

  service_config = {
    for name in local.enabled_services : name => {
      full_name = "${var.application_name}-${var.environment}-${name}"
      tags      = local.service_tags
    }
  }
}
```

Trong console, kiểm tra lần lượt:

```hcl
> local.enabled_services
> type(local.enabled_services)
> local.service_tags
> local.service_names
> type(local.service_names)
> local.service_config
> type(local.service_config)
```

Nếu `local.service_names` không đúng, kiểm tra `var.application_name` và `var.environment` trước. Nếu `service_config` có khóa không mong đợi, kiểm tra danh sách nguồn và biểu thức tạo khóa. Cách chia nhỏ giúp xác định phép biến đổi đầu tiên tạo ra kết quả sai.

Một quy trình thực hành hiệu quả:

1. Đánh giá từng biến đầu vào để xác nhận giá trị và kiểu.
2. Đánh giá local đơn giản trước local phụ thuộc.
3. Thử từng hàm với dữ liệu nhỏ, dễ dự đoán.
4. Thử biểu thức `for` với một collection nhỏ.
5. Ghép các phần lại và so sánh kiểu kết quả với thuộc tính đích.
6. Sau khi biểu thức đúng, chạy `terraform validate` và `terraform plan`.

## 12. Các lỗi thường gặp khi dùng console

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy lệnh `terraform` | CLI chưa được cài hoặc thư mục cài chưa nằm trong `PATH`. | Kiểm tra `terraform version` và đường dẫn thực thi trước khi mở console. |
| Console báo cần chạy init | Thư mục làm việc chưa được khởi tạo hoặc dependency chưa sẵn sàng. | Chạy `terraform init` trong đúng root module rồi thử lại. |
| Biến không có giá trị như mong đợi | Chưa nạp đúng tệp `.tfvars`, biến môi trường hoặc đối số `-var`. | Mở lại console với `-var-file` phù hợp và kiểm tra giá trị `var.<name>`. |
| `Unsupported attribute` | Truy cập thuộc tính không tồn tại hoặc nhầm object với map/list. | Dùng `type(...)` và in giá trị cha để xem cấu trúc thật. |
| `Invalid index` | Chỉ số ngoài phạm vi hoặc dùng khóa không có trong collection. | Kiểm tra `length`, `keys` và giá trị chỉ số/khóa. |
| `Invalid function argument` | Hàm nhận kiểu hoặc số lượng đối số không phù hợp. | Thử từng đối số riêng, kiểm tra kiểu bằng `type(...)` và đọc mô tả hàm. |
| Kết quả là unknown | Biểu thức phụ thuộc thuộc tính chưa được biết. | Xem state, thử `terraform console -plan` nếu phù hợp hoặc kiểm tra sau khi tài nguyên tồn tại. |
| Kết quả khác giữa hai môi trường | Khác workspace, state, bộ biến, phiên bản CLI hoặc provider. | Xác nhận thư mục, workspace, biến đầu vào và phiên bản dependency trước khi so sánh. |

Khi gặp lỗi, hãy ghi lại lệnh khởi chạy console, thư mục làm việc, workspace và tệp biến đã dùng. Các yếu tố này là một phần của ngữ cảnh đánh giá biểu thức.

## 13. Console trong quy trình phát triển và CI/CD

Console chủ yếu là công cụ tương tác dành cho phát triển và chẩn đoán. Nó giúp người viết thử biểu thức trước khi commit, nhưng pipeline CI/CD cần các bước kiểm tra có thể chạy tự động và cho kết quả nhất quán.

Một quy trình có thể kết hợp các bước sau:

```mermaid
flowchart TD
    A[Chỉnh sửa biểu thức HCL] --> B[Thử biểu thức trong terraform console]
    B --> C[terraform fmt và validate]
    C --> D[Review diff cấu hình]
    D --> E[CI chạy terraform plan]
    E --> F[Review plan]
    F --> G{Được phê duyệt?}
    G -- Chưa --> A
    G -- Rồi --> H[Apply theo quy trình của môi trường]
```

Trong CI/CD, không nên phụ thuộc vào việc một người đã thử console bằng tay. Hãy chuyển các quy tắc quan trọng thành `validation` của input variable, điều kiện kiểm tra, test cho module hoặc bước plan phù hợp. Điều này giúp pipeline tự phát hiện lỗi khi cấu hình thay đổi.

Console có thể đọc state và tùy chế độ có thể tạo plan để đánh giá biểu thức. Vì vậy, chỉ mở console trong thư mục và workspace được phép truy cập; tránh đưa đầu ra chứa thông tin nhạy cảm vào log chia sẻ rộng rãi. Không dùng console như nơi lưu bí mật hoặc sửa state thủ công.

## 14. Bài tập thực hành

Giả sử một module nhận các biến sau:

```hcl
variable "environment" {
  type = string
}

variable "services" {
  type = map(object({
    enabled = bool
    port    = number
  }))
}

locals {
  active_services = {
    for name, config in var.services : name => config
    if config.enabled
  }

  active_ports = [
    for name, config in local.active_services : config.port
  ]
}
```

Giá trị mẫu trong `development.tfvars`:

```hcl
environment = "development"

services = {
  api = {
    enabled = true
    port    = 8080
  }
  worker = {
    enabled = false
    port    = 9090
  }
  scheduler = {
    enabled = true
    port    = 7070
  }
}
```

Mở console:

```bash
terraform console -var-file="development.tfvars"
```

Thực hiện các yêu cầu sau:

1. In `var.environment` và `type(var.environment)` để xác nhận giá trị cùng kiểu.
2. In `var.services` và `type(var.services)` để xem cấu trúc object lồng trong map.
3. In `local.active_services` để xác nhận chỉ còn dịch vụ được bật.
4. In `local.active_ports` và `length(local.active_ports)` để kiểm tra danh sách cổng.
5. Dùng biểu thức `for` tạo map tên dịch vụ thành chuỗi `name:port`.
6. Dùng `keys(local.active_services)` để lấy danh sách dịch vụ đang hoạt động.

Biểu thức tham khảo cho yêu cầu 5:

```hcl
{for name, config in local.active_services : name => "${name}:${config.port}"}
```

Kết quả mong đợi của `local.active_ports` là danh sách hai số `8080` và `7070`; thứ tự theo collection nguồn trong biểu thức. Nếu kết quả khác, hãy kiểm tra `var.services`, điều kiện `config.enabled` và kiểu của `port` theo từng bước.

## 15. Checklist trước khi kết thúc phiên console

- Đã mở console trong đúng root module và đúng workspace chưa?
- Đã nạp đúng tệp biến của môi trường đang kiểm tra chưa?
- Đã kiểm tra giá trị và kiểu của các biến đầu vào quan trọng chưa?
- Đã thử từng phần của biểu thức phức tạp, thay vì chỉ kiểm tra kết quả cuối chưa?
- Đã xác nhận kiểu và cấu trúc collection trước khi truyền cho `for_each`, resource hoặc module chưa?
- Đã phân biệt `null` với giá trị unknown chưa?
- Nếu dùng `-plan`, đã hiểu rằng Terraform sẽ lập kế hoạch và có thể truy vấn backend/provider chưa?
- Đã chạy `terraform validate` và `terraform plan` sau khi chỉnh cấu hình chưa?
- Đã review plan và tuân thủ quy trình phê duyệt trước khi apply chưa?

## Kết luận

`terraform console` giúp kiểm tra biểu thức HCL trong ngữ cảnh của dự án bằng cách cho phép nhập biểu thức và quan sát giá trị trả về ngay lập tức. Kết hợp việc kiểm tra biến, local, kiểu dữ liệu, toán tử, biểu thức `for` và các hàm xử lý collection, chuỗi, số hoặc CIDR giúp người phát triển khoanh vùng lỗi theo từng bước. Khi hiểu rõ giới hạn giữa giá trị đã biết, `null` và unknown, đồng thời xác nhận kết quả bằng validate và plan, nhóm có thể xây dựng biểu thức dễ kiểm tra và triển khai hạ tầng có kiểm soát.
