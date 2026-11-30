# Phân biệt string, number, bool và giá trị null

## Mục tiêu

HCL (HashiCorp Configuration Language) là ngôn ngữ khai báo mà Terraform dùng để mô tả cấu hình hạ tầng. Mỗi giá trị trong HCL có một kiểu dữ liệu. Kiểu dữ liệu cho Terraform biết giá trị đó là văn bản, số hay trạng thái đúng/sai, từ đó xác định những phép toán và phép chuyển đổi hợp lệ.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Việc chọn đúng kiểu dữ liệu ngay trong cấu hình và biến đầu vào giúp Terraform diễn giải giá trị nhất quán, hạn chế lỗi khi lập kế hoạch hoặc áp dụng thay đổi.

Sau khi hoàn thành, bạn có thể:

- Nhận biết giá trị `string`, `number`, `bool` và `null` trong HCL.
- Phân biệt giá trị có dấu ngoặc kép với literal không có dấu ngoặc kép.
- Khai báo biến Terraform với type constraint phù hợp.
- Giải thích cách `null` biểu thị sự vắng mặt của một giá trị.
- Dùng các hàm `tostring`, `tonumber` và `tobool` khi cần chuyển kiểu rõ ràng.
- Kiểm tra kiểu và giá trị bằng `terraform console`.

## Bốn dạng giá trị cần phân biệt

Trong Terraform, `string`, `number` và `bool` là ba kiểu nguyên thủy. `null` là một giá trị đặc biệt biểu thị sự vắng mặt của giá trị; nó không phải kiểu nguyên thủy thứ tư. Bảng sau tóm tắt cách viết và cách sử dụng:

| Dạng | Cách viết trong HCL | Ví dụ | Ý nghĩa |
|---|---|---|---|
| `string` | Đặt trong dấu ngoặc kép | `"web-api"`, `"8080"` | Văn bản hoặc chuỗi ký tự |
| `number` | Viết số trực tiếp, không đặt trong ngoặc kép | `3`, `0`, `3.14`, `-2` | Giá trị số dùng cho tính toán hoặc cấu hình số lượng |
| `bool` | Dùng literal chữ thường `true` hoặc `false` | `true`, `false` | Giá trị logic đúng hoặc sai |
| `null` | Viết literal `null`, không có ngoặc kép | `null` | Không cung cấp giá trị; thường dùng để bỏ qua một thuộc tính tùy chọn |

Chỉ cần thêm hoặc bỏ dấu ngoặc kép, ý nghĩa của một giá trị có thể thay đổi hoàn toàn:

```hcl
service_name = "billing-api" # string
replica_count = 3             # number
monitoring_enabled = true     # bool
description = null            # giá trị vắng mặt

port_as_text = "8080"         # string, không phải number
enabled_as_text = "true"      # string, không phải bool
null_as_text = "null"         # string có bốn ký tự, không phải null
```

Hãy kiểm tra kiểu dữ liệu theo mục đích sử dụng. Một cổng mạng có thể được biểu diễn bằng số `8080` khi dùng cho phép tính, hoặc bằng chuỗi `"8080"` khi một giao diện hay API yêu cầu văn bản. Không nên chọn kiểu chỉ dựa vào hình thức của giá trị.

## String: dữ liệu văn bản

Kiểu `string` biểu diễn văn bản như tên dịch vụ, vùng triển khai, nhãn, đường dẫn, mô tả hoặc mã định danh. String trong HCL được đặt trong dấu ngoặc kép:

```hcl
service_name = "orders-api"
environment = "staging"
region = "ap-southeast-1"
description = "API xử lý đơn hàng"
```

Bạn có thể dùng chuỗi nhiều dòng bằng heredoc:

```hcl
user_data = <<-EOT
  #!/bin/sh
  echo "Starting service"
  echo "Environment: staging"
EOT
```

Heredoc hữu ích khi nội dung dài hoặc cần giữ cấu trúc dòng. Với chuỗi ngắn, dùng dấu ngoặc kép giúp cấu hình gọn và dễ đọc.

Terraform hỗ trợ template string để chèn biểu thức vào chuỗi. Biểu thức nằm trong `${...}`:

```hcl
locals {
  service_name = "orders-api"
  environment  = "staging"
  resource_tag = "${local.service_name}-${local.environment}"
}
```

Giá trị `local.resource_tag` là `orders-api-staging`. Khi nội suy một giá trị số hoặc boolean vào template, Terraform chuyển giá trị đó thành chuỗi để tạo nội dung văn bản. Nếu cần chuyển kiểu ở một vị trí khác trong biểu thức, hãy dùng hàm chuyển đổi tương ứng để thể hiện ý định rõ ràng.

Một số lưu ý khi làm việc với string:

- String rỗng `""` vẫn là một chuỗi có độ dài bằng không, không phải `null`.
- String phân biệt chữ hoa và chữ thường trong nhiều phép so sánh và xử lý văn bản.
- Nếu chuỗi chứa dấu ngoặc kép hoặc ký tự đặc biệt, hãy dùng cú pháp escape phù hợp, chẳng hạn `\"` để biểu diễn dấu ngoặc kép bên trong string.
- Không đặt secret trực tiếp trong HCL hoặc file `.tfvars` được commit. Dùng cơ chế quản lý secret của môi trường triển khai.

## Number: dữ liệu số

Kiểu `number` dùng cho số lượng, dung lượng, thời gian, cổng hoặc các giá trị cần tính toán. HCL không tách riêng kiểu số nguyên và số thực; cả hai đều thuộc `number`:

```hcl
replica_count = 3
disk_size_gb = 50
cpu_limit = 2.5
retry_delay_seconds = 0
temperature_offset = -1.25
```

Bạn có thể dùng các phép toán số học trong biểu thức Terraform:

```hcl
locals {
  total_replicas = 2 + 3
  disk_size_mb   = 20 * 1024
  remaining      = 10 - 4
  average_load   = 7 / 2
}
```

Kết quả lần lượt là `5`, `20480`, `6` và `3.5`. Các toán tử số học thường dùng gồm `+`, `-`, `*`, `/` và `%` (phần dư). Khi viết biểu thức phức tạp, hãy dùng dấu ngoặc để làm rõ thứ tự tính toán.

Không đặt số trong dấu ngoặc kép nếu biến hoặc thuộc tính cần kiểu `number`:

```hcl
replica_count = 3     # number
replica_count = "3"   # string
```

Hai giá trị trông giống nhau khi hiển thị, nhưng có kiểu khác nhau. Nếu cần tính `replica_count + 1`, giá trị phải được xử lý như số. Nếu đầu vào là văn bản, hãy chuyển đổi nó có chủ đích và kiểm tra rằng chuỗi thực sự biểu diễn một số hợp lệ.

## Bool: giá trị đúng hoặc sai

Kiểu `bool` chỉ có hai literal: `true` và `false`, viết bằng chữ thường và không đặt trong dấu ngoặc kép. Bool phù hợp với các cờ bật/tắt như bật giám sát, cho phép truy cập hoặc bật sao lưu:

```hcl
enable_monitoring = true
public_access = false
backup_enabled = true
```

Các toán tử logic thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `&&` | AND: cả hai biểu thức phải đúng | `var.environment == "prod" && var.enable_backup` |
| `||` | OR: ít nhất một biểu thức đúng | `var.is_test || var.allow_maintenance` |
| `!` | NOT: đảo giá trị logic | `!var.public_access` |

Ví dụ dùng bool trong biểu thức:

```hcl
variable "enable_backup" {
  description = "Có bật sao lưu cho môi trường này hay không."
  type        = bool
  default     = true
}

variable "environment" {
  description = "Tên môi trường triển khai."
  type        = string
  default     = "staging"
}

locals {
  backup_policy = var.enable_backup && var.environment == "prod"
}
```

Trong ví dụ này, chính sách sao lưu chỉ được bật khi `enable_backup` là `true` và môi trường là `prod`. `"true"` là string, không phải bool; tránh dùng chuỗi để thay thế literal logic nếu thuộc tính mong đợi kiểu boolean.

## Null: biểu thị sự vắng mặt của giá trị

`null` là literal đặc biệt để chỉ ra rằng không có giá trị được cung cấp. Khi gán `null` cho một đối số tùy chọn của resource hoặc module, Terraform thường xử lý nó như thể đối số đó không được khai báo và để provider hoặc module áp dụng hành vi mặc định của mình.

Ví dụ, một module có thể nhận mô tả tùy chọn:

```hcl
variable "description" {
  description = "Mô tả tùy chọn cho tài nguyên."
  type        = string
  default     = null
}

resource "example_resource" "service" {
  # Các thuộc tính bắt buộc khác được khai báo tại đây.
  description = var.description
}
```

`example_resource` chỉ là tên minh họa cho một resource có thuộc tính `description` tùy chọn; hãy thay bằng resource và provider thực tế khi sử dụng. Nếu người gọi không truyền mô tả, `var.description` là `null`, nên đối số tùy chọn được xem như không được đặt. Nếu thuộc tính là bắt buộc, truyền `null` có thể khiến cấu hình không hợp lệ hoặc thao tác thất bại.

Bạn cũng có thể kiểm tra null trước khi chọn giá trị thay thế:

```hcl
locals {
  description = var.description == null ? "Chưa cung cấp mô tả" : var.description
}
```

Biểu thức điều kiện dùng `? :`. Nếu `var.description` là `null`, local nhận chuỗi mặc định; nếu có mô tả, local giữ nguyên chuỗi người dùng cung cấp.

Phân biệt các trường hợp sau:

| Giá trị | Ý nghĩa |
|---|---|
| `null` | Không cung cấp giá trị |
| `""` | Có cung cấp một string rỗng |
| `0` | Giá trị số bằng không |
| `false` | Giá trị logic sai |
| `"null"` | String chứa chữ `null` |

Các giá trị này không thể thay thế tùy tiện cho nhau. Ví dụ, `false` có thể là lựa chọn cấu hình có chủ ý để tắt một tính năng; `null` lại thường biểu thị rằng người gọi không đưa ra lựa chọn và cho phép thành phần nhận quyết định cách xử lý.

## Khai báo kiểu dữ liệu cho input variables

Trong Terraform, `type` của input variable là một type constraint. Nó xác định kiểu mà giá trị đầu vào phải đáp ứng. Khai báo kiểu giúp phát hiện dữ liệu không phù hợp sớm và làm rõ giao diện của module.

Tạo tệp `variables.tf`:

```hcl
variable "service_name" {
  description = "Tên dịch vụ cần cấu hình."
  type        = string
  default     = "orders-api"
}

variable "replica_count" {
  description = "Số bản sao cần triển khai."
  type        = number
  default     = 3

  validation {
    condition     = var.replica_count >= 1 && floor(var.replica_count) == var.replica_count
    error_message = "replica_count phải là số nguyên lớn hơn hoặc bằng 1."
  }
}

variable "enable_monitoring" {
  description = "Có bật giám sát hay không."
  type        = bool
  default     = true
}

variable "description" {
  description = "Mô tả tùy chọn của dịch vụ."
  type        = string
  default     = null
}
```

Trong ví dụ:

- `service_name` nhận string và có giá trị mặc định là `orders-api`.
- `replica_count` nhận number. Khối `validation` bổ sung điều kiện nghiệp vụ: số bản sao phải là số nguyên và ít nhất bằng một.
- `enable_monitoring` nhận bool để biểu diễn trạng thái bật/tắt giám sát.
- `description` nhận string hoặc `null`; giá trị mặc định `null` cho phép người gọi bỏ qua mô tả.

Các biến có thể được ghi đè bằng tệp `terraform.tfvars`:

```hcl
service_name       = "catalog-api"
replica_count      = 4
enable_monitoring  = false
description        = null
```

Các giá trị trong file này lần lượt có kiểu string, number, bool và null. Khi dùng trong dự án thật, hãy quản lý các file biến theo môi trường và kiểm tra nội dung trước khi commit; không đặt mật khẩu, token hay khóa riêng vào file được chia sẻ.

Nếu truyền giá trị sai, type constraint hoặc validation sẽ báo lỗi. Ví dụ `replica_count = "many"` không thể chuyển thành số; `enable_monitoring = "sometimes"` không thể chuyển thành bool; `replica_count = 2.5` không thỏa điều kiện số nguyên trong validation. Thông báo lỗi giúp xác định biến và điều kiện cần sửa.

## Chuyển đổi giữa các kiểu nguyên thủy

Terraform có thể tự chuyển đổi một số giá trị nguyên thủy trong ngữ cảnh có kiểu đích rõ ràng, chẳng hạn khi gán đầu vào cho variable có type constraint. Tuy nhiên, không phải mọi giá trị đều có thể chuyển đổi và việc phụ thuộc vào chuyển đổi ngầm có thể khiến ý định của cấu hình khó đọc.

Khi cần chuyển đổi rõ ràng, dùng các hàm sau:

| Hàm | Chuyển sang | Ví dụ | Kết quả |
|---|---|---|---|
| `tostring(value)` | `string` | `tostring(42)` | `"42"` |
| `tonumber(value)` | `number` | `tonumber("3.5")` | `3.5` |
| `tobool(value)` | `bool` | `tobool("false")` | `false` |

Ví dụ trong `locals`:

```hcl
locals {
  replica_count_text = tostring(3)
  parsed_disk_size   = tonumber("50")
  monitoring_flag    = tobool("true")
}
```

Các hàm này yêu cầu đầu vào có thể chuyển đổi. `tonumber("fifty")` hoặc `tobool("enabled")` sẽ báo lỗi vì chuỗi không biểu diễn giá trị số hoặc boolean hợp lệ. Không dùng `tostring` để biến một giá trị thành số; hàm này luôn tạo string. Tương tự, `tonumber` không phải cách xử lý chuỗi tùy ý.

`null` có thể được truyền qua các biểu thức mà ngữ cảnh cho phép, nhưng không phải là một string rỗng hay số không. Trước khi gọi hàm chuyển đổi, hãy xác định hành vi mong muốn khi đầu vào có thể là `null`, ví dụ dùng biểu thức điều kiện để chọn giá trị mặc định.

## Kiểm tra kiểu bằng terraform console

`terraform console` cung cấp giao diện tương tác để đánh giá biểu thức Terraform. Với các biến đã khai báo ở trên, khởi tạo thư mục làm việc rồi mở console:

```shell
terraform init
terraform console
```

Trong console, thử các biểu thức:

```text
> type(var.service_name)
string

> type(var.replica_count)
number

> type(var.enable_monitoring)
bool

> var.description == null
true

> tostring(var.replica_count)
"3"

> tonumber("3.5")
3.5

> tobool("false")
false
```

Các kết quả giúp bạn quan sát kiểu của biến và cách hàm chuyển đổi hoạt động. Nếu muốn kiểm tra giá trị từ một file biến khác, có thể mở console với file đó:

```shell
terraform console -var-file="terraform.tfvars"
```

Kết thúc console bằng `exit` hoặc tổ hợp phím phù hợp với terminal. `terraform console` chỉ đánh giá biểu thức; các phép kiểm tra trong bài này không tạo tài nguyên hạ tầng.

## Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Terraform báo cần number nhưng nhận string | Giá trị số được đặt trong dấu ngoặc kép hoặc đầu vào không chuyển đổi được | Kiểm tra literal; dùng number trực tiếp hoặc `tonumber` với chuỗi số hợp lệ |
| Terraform báo cần bool nhưng nhận string | Dùng `"true"` hoặc `"false"` thay cho bool trong ngữ cảnh không tự chuyển đổi | Dùng `true`/`false` hoặc `tobool` khi đầu vào là chuỗi hợp lệ |
| `tonumber` báo lỗi | Chuỗi chứa chữ hoặc định dạng không phải số | Kiểm tra dữ liệu trước khi chuyển đổi; không giả định mọi string đều là số |
| Validation của số bản sao thất bại | Giá trị nhỏ hơn 1 hoặc có phần thập phân | Cung cấp số nguyên phù hợp với quy tắc nghiệp vụ |
| Thuộc tính tùy chọn nhận giá trị ngoài dự kiến | Nhầm `null` với `""`, `false` hoặc `0` | Xác định rõ muốn bỏ qua thuộc tính hay truyền một giá trị cụ thể |
| Giá trị mặc định không được sử dụng | Người gọi đã truyền một giá trị khác cho biến | Kiểm tra `terraform.tfvars`, file biến theo môi trường và tham số `-var` |

Khi gặp lỗi kiểu, hãy đọc thông báo Terraform để xác định biến hoặc thuộc tính liên quan. Kiểm tra cả nơi khai báo type constraint và nơi cung cấp giá trị. Một biến có thể được khai báo đúng nhưng nhận đầu vào sai từ file `.tfvars` hoặc pipeline CI/CD.

## Bài tự kiểm tra

1. Vì sao `"8080"` là string trong khi `8080` là number?
2. `true` và `"true"` khác nhau như thế nào khi gán cho biến có `type = bool`?
3. `null` khác `""`, `0` và `false` ở điểm nào?
4. Khi nào nên khai báo một biến với `default = null`?
5. Ba hàm `tostring`, `tonumber` và `tobool` dùng để làm gì, và trường hợp nào có thể khiến chúng báo lỗi?

Bạn hoàn thành bài khi có thể đọc một đoạn HCL và xác định đúng kiểu của từng giá trị, khai báo type constraint phù hợp cho biến, giải thích được tác dụng của `null`, và kiểm tra kiểu bằng `terraform console`.

Việc chọn kiểu dữ liệu rõ ràng giúp cấu hình Terraform dễ review và dễ tái sử dụng giữa các môi trường. Khi module được tích hợp vào quy trình CI/CD, type constraint và validation còn giúp phát hiện đầu vào sai trước khi bước `plan` được đưa đi review hoặc `apply` thay đổi hạ tầng.
