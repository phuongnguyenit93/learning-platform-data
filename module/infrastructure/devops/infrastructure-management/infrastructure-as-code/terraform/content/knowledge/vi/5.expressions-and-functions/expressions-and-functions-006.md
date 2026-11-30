# Dùng lookup, try, can và coalesce đúng mục đích

## 1. Vì sao cần các hàm xử lý giá trị?

Cấu hình Terraform thường nhận dữ liệu từ biến đầu vào, module khác, tệp JSON hoặc YAML, và thông tin do provider truy vấn. Dữ liệu có thể thiếu khóa, có giá trị `null`, chứa chuỗi rỗng hoặc có hình dạng không đúng như cấu hình mong đợi. Nếu tham chiếu trực tiếp đến một thuộc tính không tồn tại hoặc chuyển đổi một giá trị sai kiểu, Terraform có thể báo lỗi khi đánh giá cấu hình.

Terraform cung cấp nhiều hàm để xử lý các trường hợp đó. Bốn hàm `lookup`, `try`, `can` và `coalesce` thường xuất hiện trong cấu hình module, nhưng chúng giải quyết những vấn đề khác nhau:

- `lookup` lấy giá trị theo khóa của map và có thể trả về giá trị mặc định khi khóa không tồn tại.
- `try` lần lượt đánh giá các biểu thức và trả về biểu thức đầu tiên không phát sinh lỗi.
- `can` kiểm tra một biểu thức có thể được đánh giá thành công hay không, kết quả là `true` hoặc `false`.
- `coalesce` chọn giá trị đầu tiên không phải `null` và không phải chuỗi rỗng.

Chọn đúng hàm giúp cấu hình thể hiện rõ ý định, xử lý dữ liệu thiếu có kiểm soát và tránh che giấu lỗi. Các hàm này không thay thế việc khai báo kiểu dữ liệu, validation, `terraform plan` hoặc kiểm tra tác động lên hạ tầng.

## 2. `lookup`: lấy giá trị theo khóa của map

`lookup(map, key, default)` tìm một khóa trong map. Nếu khóa tồn tại, hàm trả về giá trị tương ứng; nếu khóa không tồn tại, hàm trả về giá trị mặc định được truyền vào tham số thứ ba.

Ví dụ, module nhận các thẻ quản lý từ người gọi nhưng vẫn cần một giá trị mặc định cho môi trường:

```hcl
variable "tags" {
  description = "Các thẻ quản lý tài nguyên"
  type        = map(string)
  default     = {}
}

locals {
  environment = lookup(var.tags, "Environment", "development")
  owner       = lookup(var.tags, "Owner", "platform-team")
}
```

Nếu `var.tags` không có khóa `Environment`, `local.environment` nhận giá trị `development`. Nếu khóa tồn tại với giá trị `production`, kết quả là `production`. Tham số mặc định phải tương thích về kiểu với các giá trị có thể trả về.

### 2.1. Dùng lookup với map lồng nhau

Map có thể chứa map khác. Có thể gọi `lookup` theo từng cấp để cung cấp mặc định ở mỗi cấp:

```hcl
variable "service_settings" {
  type    = map(map(string))
  default = {}
}

locals {
  api_settings = lookup(var.service_settings, "api", {})
  api_region   = lookup(local.api_settings, "region", "ap-southeast-1")
  api_tier     = lookup(local.api_settings, "tier", "standard")
}
```

Nếu không có khóa `api`, `api_settings` nhận map rỗng. Hai lần tra cứu tiếp theo có thể dùng map đó để lấy vùng và tier mặc định. Cách viết tách từng cấp giúp người đọc thấy rõ dữ liệu nào có thể vắng mặt.

### 2.2. Lookup xử lý khóa thiếu, không tự thay thế giá trị rỗng

`lookup` chỉ dùng giá trị mặc định khi khóa không tồn tại. Nếu khóa tồn tại và có giá trị chuỗi rỗng `""`, hàm trả về chuỗi rỗng. Nếu khóa tồn tại nhưng giá trị là `null`, kết quả là `null` nếu kiểu dữ liệu cho phép giá trị đó. Vì vậy, `lookup` không phải hàm chọn giá trị đầu tiên có nội dung.

Ví dụ:

```hcl
locals {
  tags = {
    Environment = ""
  }

  environment = lookup(local.tags, "Environment", "development")
}
```

`local.environment` vẫn là chuỗi rỗng vì khóa đã tồn tại. Nếu mục tiêu là bỏ qua cả `null` lẫn chuỗi rỗng, hãy cân nhắc `coalesce` sau khi lấy giá trị.

## 3. `try`: chọn biểu thức đầu tiên không lỗi

`try(expr1, expr2, ...)` đánh giá các biểu thức từ trái sang phải và trả về kết quả của biểu thức đầu tiên không phát sinh lỗi. Nếu tất cả biểu thức đều lỗi, Terraform báo lỗi. Hàm thường hữu ích khi chuẩn hóa dữ liệu đầu vào có thể thiếu thuộc tính hoặc có kiểu chưa đồng nhất.

Ví dụ, một tệp YAML được giải mã có thể không chứa thuộc tính `app.name`:

```hcl
locals {
  raw_config = yamldecode(file("${path.module}/environment.yaml"))

  app_name = try(
    tostring(local.raw_config.app.name),
    "practice-app"
  )

  region = try(
    tostring(local.raw_config.region),
    "ap-southeast-1"
  )
}
```

Nếu đường dẫn `local.raw_config.app.name` không tồn tại hoặc không thể chuyển thành chuỗi, Terraform thử biểu thức tiếp theo và dùng `practice-app`. Cách này hữu ích khi dữ liệu đến từ nguồn ngoài và cấu trúc có thể thay đổi.

### 3.1. Dùng try để chuẩn hóa dữ liệu lồng nhau

Giả sử tệp cấu hình có thể thiếu `network.subnets` hoặc `tags`. Ta có thể chuẩn hóa các thuộc tính trước khi truyền chúng vào resource:

```hcl
locals {
  raw_config = yamldecode(file("${path.module}/environment.yaml"))

  normalized = {
    name = try(
      tostring(local.raw_config.name),
      "practice-environment"
    )

    cidr_block = try(
      tostring(local.raw_config.network.cidr_block),
      "10.20.0.0/16"
    )

    subnets = try(
      tomap(local.raw_config.network.subnets),
      tomap({})
    )

    tags = try(
      tomap(local.raw_config.tags),
      tomap({})
    )
  }
}
```

`try` xử lý lỗi khi truy cập các thuộc tính lồng nhau hoặc khi chuyển đổi kiểu. Các giá trị dự phòng ở đây là lựa chọn minh họa; trong module thực tế, cần chọn mặc định phù hợp với chính sách mạng và bảo mật. Nếu thiếu CIDR phải là lỗi cấu hình, hãy để Terraform báo lỗi hoặc dùng validation thay vì tự động đưa vào một mạng mặc định.

### 3.2. Try không phải cách bỏ qua mọi lỗi

`try` chủ yếu bắt các lỗi phát sinh khi Terraform đánh giá biểu thức, chẳng hạn thuộc tính không tồn tại, chỉ số không hợp lệ hoặc chuyển đổi kiểu thất bại. Nó không làm cho một tham chiếu sai về mặt cú pháp hay một lỗi tĩnh trong cấu hình trở nên hợp lệ. Những lỗi Terraform có thể phát hiện trước khi đánh giá biểu thức vẫn được báo.

Không nên bọc toàn bộ cấu hình trong một chuỗi `try` dài hoặc dùng `try` để che mọi lỗi bằng giá trị mặc định. Làm như vậy có thể biến lỗi chính tả tên thuộc tính, dữ liệu sai hoặc thay đổi cấu trúc ngoài dự kiến thành một cấu hình có vẻ hợp lệ. Hãy giới hạn `try` ở những điểm dữ liệu thực sự có thể thiếu hoặc không đồng nhất, thường là bước chuẩn hóa đầu vào trong `locals`.

## 4. `can`: kiểm tra biểu thức có hợp lệ hay không

`can(expression)` thử đánh giá biểu thức. Nếu biểu thức không phát sinh lỗi, kết quả là `true`; nếu có lỗi khi đánh giá, kết quả là `false`. Hàm không trả về giá trị của biểu thức, mà chỉ trả về một giá trị boolean.

Một trường hợp dùng phổ biến là kiểm tra đầu vào trong khối `validation` của biến. Ví dụ, `cidrhost` sẽ báo lỗi nếu chuỗi truyền vào không phải CIDR hợp lệ; dùng `can` giúp biến kết quả thành điều kiện đúng/sai:

```hcl
variable "network_cidr" {
  description = "Dải địa chỉ của mạng ảo"
  type        = string

  validation {
    condition     = can(cidrhost(var.network_cidr, 0))
    error_message = "network_cidr phải là một dải CIDR hợp lệ, ví dụ 10.20.0.0/16."
  }
}
```

Nếu biểu thức `cidrhost(var.network_cidr, 0)` có thể được đánh giá, điều kiện hợp lệ. Nếu chuỗi sai định dạng, `can` trả về `false` và Terraform hiển thị thông báo trong `error_message`.

### 4.1. Kiểm tra định dạng bằng can và regex

`regex` báo lỗi khi mẫu không khớp chuỗi. Có thể dùng `can(regex(...))` để biến việc khớp mẫu thành điều kiện boolean:

```hcl
variable "environment_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]*$", var.environment_name))
    error_message = "environment_name phải bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}
```

Kiểm tra bằng regex phù hợp với quy tắc tên đơn giản. Với dữ liệu có cấu trúc như CIDR, ngày tháng hoặc biểu thức số, nên dùng hàm chuyên biệt nếu Terraform cung cấp, vì biểu thức chính quy không nhất thiết xác nhận đầy đủ ý nghĩa của dữ liệu.

### 4.2. Can và try khác nhau như thế nào?

Hai hàm đều có thể liên quan đến biểu thức có khả năng lỗi, nhưng kết quả phục vụ mục đích khác nhau. `can` trả lời câu hỏi “biểu thức này có đánh giá được không?” và thường được dùng trong validation. `try` trả về giá trị của biểu thức đầu tiên đánh giá thành công và thường được dùng để chuẩn hóa dữ liệu.

```hcl
locals {
  has_custom_name = can(local.raw_config.app.name)
  app_name        = try(tostring(local.raw_config.app.name), "practice-app")
}
```

`has_custom_name` là boolean; `app_name` là giá trị chuỗi. Nếu cần giá trị để cấu hình resource, `can` một mình không cung cấp giá trị đó.

## 5. `coalesce`: chọn giá trị đầu tiên không null hoặc rỗng

`coalesce(value1, value2, ...)` trả về đối số đầu tiên không phải `null` và không phải chuỗi rỗng `""`. Hàm báo lỗi nếu tất cả đối số đều là `null` hoặc chuỗi rỗng. Các đối số cần có kiểu tương thích để Terraform chuyển đổi về một kiểu chung.

Ví dụ, tên môi trường có thể được lấy từ cấu hình riêng, biến môi trường hoặc giá trị mặc định:

```hcl
variable "project_name" {
  type     = string
  default  = null
  nullable = true
}

variable "environment_name" {
  type    = string
  default = ""
}

locals {
  deployment_name = coalesce(
    var.project_name,
    var.environment_name,
    "practice"
  )
}
```

Nếu `project_name` là `null`, Terraform xét `environment_name`. Nếu giá trị đó là chuỗi rỗng, Terraform tiếp tục và dùng `practice`. Nếu `project_name` có nội dung, giá trị đó được chọn.

### 5.1. Coalesce không kiểm tra mọi dạng rỗng

`coalesce` bỏ qua `null` và chuỗi rỗng. Nó không xem các giá trị sau là rỗng:

- Số `0` là một số hợp lệ.
- Boolean `false` là một giá trị hợp lệ.
- List rỗng `[]` vẫn là một list có giá trị.
- Map rỗng `{}` vẫn là một map có giá trị.
- Chuỗi chỉ chứa khoảng trắng như `"   "` không phải chuỗi rỗng.

Nếu cần bỏ qua list rỗng, dùng `coalescelist`, hàm chọn list đầu tiên có ít nhất một phần tử:

```hcl
locals {
  effective_subnets = coalescelist(
    var.custom_subnets,
    var.default_subnets
  )
}
```

Nếu cần xử lý chuỗi chỉ có khoảng trắng, hãy chuẩn hóa có chủ đích, ví dụ `trimspace` trước khi đưa vào `coalesce`:

```hcl
locals {
  effective_owner = coalesce(
    trimspace(var.owner == null ? "" : var.owner),
    "platform-team"
  )
}
```

Biểu thức điều kiện chuyển `null` thành chuỗi rỗng trước khi gọi `trimspace`. Nhờ đó, cả giá trị null, chuỗi rỗng và chuỗi chỉ chứa khoảng trắng đều dẫn đến `platform-team`.

## 6. So sánh đúng mục đích của bốn hàm

| Hàm | Câu hỏi mà hàm giải quyết | Kết quả | Trường hợp sử dụng phù hợp |
| --- | --- | --- | --- |
| `lookup` | Khóa này có trong map không? | Giá trị theo khóa hoặc mặc định nếu thiếu khóa | Đọc cấu hình theo tên khóa |
| `try` | Biểu thức nào trong danh sách có thể đánh giá thành công đầu tiên? | Giá trị của biểu thức thành công đầu tiên | Chuẩn hóa dữ liệu lồng nhau hoặc dữ liệu bên ngoài |
| `can` | Biểu thức này có đánh giá được không? | `true` hoặc `false` | Validation cho CIDR, regex hoặc thuộc tính có thể thiếu |
| `coalesce` | Giá trị nào đầu tiên không null và không phải chuỗi rỗng? | Giá trị được chọn | Chọn tên, vùng hoặc nhãn dự phòng |

Một cách ghi nhớ ngắn gọn: `lookup` xử lý khóa thiếu; `try` xử lý biểu thức có thể lỗi; `can` kiểm tra khả năng đánh giá; `coalesce` chọn giá trị có nội dung theo quy tắc null/chuỗi rỗng.

## 7. Kết hợp các hàm trong một module Terraform

Trong một module thực tế, các hàm có thể được dùng ở những bước khác nhau. Ví dụ, module nhận map thẻ, dữ liệu cấu hình đã giải mã và một số biến tùy chọn:

```hcl
variable "tags" {
  type    = map(string)
  default = {}
}

variable "project_name" {
  type     = string
  default  = null
  nullable = true
}

variable "network_cidr" {
  type = string

  validation {
    condition     = can(cidrhost(var.network_cidr, 0))
    error_message = "network_cidr phải là CIDR hợp lệ."
  }
}

locals {
  raw_config = yamldecode(file("${path.module}/environment.yaml"))

  # try chuẩn hóa các thuộc tính có thể thiếu hoặc sai kiểu.
  raw_app_name = try(tostring(local.raw_config.app.name), null)

  # coalesce chọn tên đầu tiên có giá trị.
  effective_name = coalesce(
    var.project_name,
    local.raw_app_name,
    "practice"
  )

  # lookup dùng giá trị mặc định khi khóa thẻ không tồn tại.
  environment = lookup(var.tags, "Environment", "development")
  owner       = lookup(var.tags, "Owner", "platform-team")
}

resource "aws_vpc" "main" {
  cidr_block = var.network_cidr

  tags = {
    Name        = local.effective_name
    Environment = local.environment
    Owner       = local.owner
  }
}
```

Trong ví dụ:

1. `can` kiểm tra CIDR trong validation và tạo thông báo rõ nếu đầu vào sai.
2. `try` đọc `app.name` từ YAML, chuyển thành chuỗi và trả về `null` nếu thuộc tính thiếu hoặc không thể chuyển đổi.
3. `coalesce` chọn tên từ biến, dữ liệu YAML hoặc giá trị mặc định.
4. `lookup` lấy thẻ `Environment` và `Owner`, dùng giá trị dự phòng khi khóa không tồn tại.

Ví dụ minh họa các vai trò khác nhau của từng hàm. Khi triển khai thực tế, cần kiểm tra định dạng và quyền truy cập của tệp cấu hình, phiên bản provider, và chính sách bảo mật của VPC. Giá trị mặc định phải phù hợp với mục tiêu môi trường; không dùng fallback để che một trường bắt buộc đang thiếu.

## 8. Những lỗi thường gặp và cách tránh

| Lỗi hoặc cách dùng sai | Vì sao có vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `lookup` để thay chuỗi rỗng | Giá trị rỗng vẫn được trả về nếu khóa tồn tại | Kết hợp `coalesce` nếu cần bỏ qua `null` và `""` |
| Dùng `try` cho mọi tham chiếu | Có thể che lỗi chính tả hoặc thay đổi cấu trúc ngoài dự kiến | Giới hạn `try` ở bước chuẩn hóa dữ liệu có thể thiếu |
| Dùng `can` để lấy giá trị dự phòng | `can` chỉ trả về boolean | Dùng `try` để nhận giá trị hoặc `coalesce` để chọn giá trị không null/rỗng |
| Dùng `coalesce` cho list rỗng | List rỗng không bị coi là chuỗi rỗng | Dùng `coalescelist` hoặc kiểm tra `length` |
| Cho rằng `coalesce` bỏ qua `false` hoặc `0` | Đây là các giá trị hợp lệ, không bị bỏ qua | Viết điều kiện riêng nếu chính sách cần xem chúng là chưa được cung cấp |
| Dùng fallback cho CIDR, quyền hoặc kích thước máy chủ bắt buộc | Cấu hình sai có thể được triển khai âm thầm | Dùng validation và thông báo lỗi thay vì mặc định tùy tiện |
| Gộp nhiều lớp `try` lồng nhau | Khó biết lỗi nào đang bị bỏ qua | Chuẩn hóa từng thuộc tính trong `locals` có tên rõ ràng |

Đặc biệt, không nên xem bốn hàm này là cơ chế xử lý lỗi tổng quát. Nếu dữ liệu bắt buộc phải có, hãy để validation báo lỗi. Nếu một khóa tùy chọn có mặc định rõ ràng, dùng `lookup`. Nếu đường dẫn dữ liệu có thể thiếu hoặc cần chuyển đổi an toàn, dùng `try`. Nếu cần kiểm tra biểu thức, dùng `can`. Nếu cần chọn giữa các giá trị chuỗi có thể null hoặc rỗng, dùng `coalesce`.

## 9. Kiểm tra cấu hình sau khi áp dụng các hàm

Sau khi thêm biểu thức và hàm, hãy định dạng và xác thực cấu hình:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan
```

`terraform validate` kiểm tra cú pháp và tính nhất quán của cấu hình. `terraform plan` đánh giá biểu thức với các giá trị đầu vào của môi trường và cho biết thay đổi dự kiến. Hãy xem lại các giá trị đã được chuẩn hóa và các mặc định được chọn, đặc biệt là tên tài nguyên, CIDR, vùng triển khai, thẻ và quyền truy cập.

Khi cần quan sát một giá trị hoặc kiểu dữ liệu trong quá trình gỡ lỗi, có thể dùng `terraform console`:

```bash
terraform console
```

Ví dụ biểu thức có thể kiểm tra trong console:

```hcl
lookup(tomap({ Environment = "test" }), "Environment", "dev")
lookup(tomap({ Environment = "test" }), "Owner", "platform")
try(jsondecode("{\"app\":{\"name\":\"catalog\"}}").app.name, "practice")
can(cidrhost("10.20.0.0/16", 0))
coalesce(null, "", "practice")
```

Các kết quả giúp xác nhận hành vi từng hàm với trường hợp bình thường và trường hợp thiếu dữ liệu. Nên kiểm tra thêm các tình huống biên như khóa không tồn tại, giá trị null, chuỗi rỗng, dữ liệu sai kiểu và mọi biểu thức dự phòng đều thất bại.

## 10. Kết luận

`lookup`, `try`, `can` và `coalesce` đều giúp cấu hình Terraform xử lý dữ liệu linh hoạt, nhưng mỗi hàm có một trách nhiệm riêng. `lookup` tra cứu map và thay thế khóa không tồn tại; `try` trả về biểu thức đầu tiên không lỗi; `can` kiểm tra biểu thức có thể đánh giá; `coalesce` chọn giá trị đầu tiên không null và không phải chuỗi rỗng.

Khi dùng đúng mục đích, các hàm này làm cho module dễ sử dụng và có khả năng xử lý đầu vào tùy chọn tốt hơn. Hãy kết hợp chúng với type constraints, validation và xem xét `terraform plan`; tránh đặt giá trị mặc định cho dữ liệu bắt buộc hoặc dùng xử lý lỗi để che giấu cấu hình sai.
