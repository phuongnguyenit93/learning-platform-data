# Hiểu chuyển đổi kiểu tự động và các trường hợp không chuyển đổi được

Trong Terraform, giá trị trong HCL có kiểu dữ liệu như `string`, `number`, `bool`, `list`, `set`, `map`, `tuple` và `object`. Khi một biểu thức được dùng ở nơi đã xác định kiểu cần nhận, Terraform có thể tự chuyển đổi giá trị sang kiểu đó. Cơ chế này giúp cấu hình linh hoạt hơn, nhưng cũng có thể làm một giá trị trông hợp lệ dù kiểu ban đầu khác với kiểu mà module mong đợi.

Người viết module cần hiểu **chuyển đổi tự động xảy ra khi nào, chuyển đổi nào được hỗ trợ và điều kiện nào khiến chuyển đổi thất bại**. Đây là kỹ năng cần thiết khi thiết kế input variable, truyền dữ liệu giữa module, đọc giá trị từ tệp `.tfvars` và chẩn đoán lỗi kiểu trong cấu hình hạ tầng.

## 1. Kiểu dữ liệu và ngữ cảnh chuyển đổi

HCL phân biệt kiểu của giá trị. Một số ví dụ cơ bản:

| Biểu thức | Kiểu | Ví dụ |
| --- | --- | --- |
| `"ap-southeast-1"` | `string` | Chuỗi ký tự |
| `8080` | `number` | Số |
| `true`, `false` | `bool` | Giá trị logic |
| `["dev", "prod"]` | `tuple` | Danh sách có vị trí và kiểu phần tử xác định |
| `{ name = "api", port = 8080 }` | `object` | Tập thuộc tính có tên và kiểu có thể khác nhau |

Các kiểu collection có ràng buộc riêng. `list(T)` là danh sách có thứ tự với các phần tử cùng kiểu `T`; `set(T)` là tập hợp các phần tử duy nhất cùng kiểu `T`; `map(T)` là tập các cặp khóa-giá trị, trong đó các giá trị có cùng kiểu `T`. Ngược lại, `tuple([...])` và `object({...})` mô tả cấu trúc có thể chứa nhiều kiểu phần tử hoặc thuộc tính khác nhau.

Chuyển đổi tự động thường được thực hiện khi Terraform có một kiểu đích rõ ràng, chẳng hạn:

- Giá trị truyền vào một input variable có khai báo `type`.
- Giá trị truyền vào một module qua đối số của `module` block.
- Giá trị được gán cho thuộc tính có kiểu do schema của provider xác định.
- Các nhánh của biểu thức điều kiện cần một kiểu kết quả chung.

Terraform không chuyển mọi giá trị sang một kiểu tùy ý ở mọi vị trí. Một chuỗi `"8080"` vẫn là `string` nếu chưa có ngữ cảnh yêu cầu nó là `number`. Việc một giá trị có thể chuyển đổi hay không phụ thuộc vào kiểu đích và nội dung thực tế của giá trị.

## 2. Chuyển đổi tự động giữa các kiểu nguyên thủy

Ba kiểu nguyên thủy thường gặp là `string`, `number` và `bool`. Terraform hỗ trợ các hướng chuyển đổi sau khi ngữ cảnh yêu cầu:

| Kiểu nguồn | Kiểu đích | Điều kiện |
| --- | --- | --- |
| `number` | `string` | Có thể biểu diễn số thành chuỗi |
| `bool` | `string` | Có thể biểu diễn `true` hoặc `false` thành chuỗi |
| `string` | `number` | Nội dung chuỗi phải là biểu diễn số hợp lệ |
| `string` | `bool` | Nội dung chuỗi phải biểu diễn `true` hoặc `false` |

Terraform không tự chuyển trực tiếp `number` thành `bool` hoặc `bool` thành `number`. Ví dụ, `1` không mặc nhiên có nghĩa là `true`, và `0` không mặc nhiên có nghĩa là `false`.

### Chuỗi được chuyển thành số

Giả sử module yêu cầu số lượng máy ảo là `number`:

```hcl
variable "instance_count" {
  description = "Số máy ảo cần triển khai"
  type        = number
}
```

Tệp `terraform.tfvars` có thể truyền giá trị số trực tiếp:

```hcl
instance_count = 3
```

Một chuỗi biểu diễn số cũng có thể được chuyển thành `number` khi Terraform kiểm tra kiểu của biến:

```hcl
instance_count = "3"
```

Trong ngữ cảnh này, Terraform nhận được số `3`. Nhưng nếu truyền `instance_count = "ba"`, Terraform không thể phân tích chuỗi thành số và sẽ báo lỗi chuyển đổi kiểu. Cần phân biệt việc chuỗi có chứa chữ số với việc chuỗi có biểu diễn một số hợp lệ: các giá trị như `"3.5"` cũng là biểu diễn số, dù không phải số nguyên.

### Chuỗi được chuyển thành boolean

Với input variable kiểu `bool`:

```hcl
variable "enable_monitoring" {
  description = "Bật giám sát cho môi trường"
  type        = bool
  default     = true
}
```

Giá trị chuỗi `"false"` có thể được chuyển thành boolean `false` khi truyền vào biến này. Chuỗi `"enabled"` hoặc `"yes"` không phải biểu diễn boolean hợp lệ trong phép chuyển đổi tự động đó và sẽ gây lỗi.

### Số hoặc boolean được chuyển thành chuỗi

Khi module yêu cầu `string`, Terraform có thể chuyển số hoặc boolean sang chuỗi:

```hcl
variable "release_label" {
  type = string
}
```

Nếu đầu vào là `release_label = 2026`, giá trị được chuyển thành chuỗi `"2026"`. Nếu đầu vào là `release_label = true`, giá trị được chuyển thành chuỗi `"true"`.

Việc chuyển đổi thành công không có nghĩa dữ liệu đã mang đúng ý nghĩa nghiệp vụ. Nếu một biến cần tên phiên bản, truyền số `2026` có thể hợp lệ về kiểu nhưng chưa chắc đúng định dạng mà hệ thống phát hành yêu cầu. Khi cần ràng buộc ý nghĩa, hãy bổ sung `validation` cho biến.

## 3. Chuyển đổi giữa các kiểu collection

Terraform có thể chuyển đổi giữa một số kiểu collection có cấu trúc tương tự. Khi chuyển đổi, Terraform phải xác định kiểu phần tử đích và kiểm tra từng phần tử có thể chuyển được hay không.

### List và tuple

`list` yêu cầu mọi phần tử có cùng kiểu. `tuple` cho phép mỗi vị trí có một kiểu riêng và số lượng phần tử cố định theo định nghĩa kiểu.

Ví dụ, một tuple chứa hai chuỗi số có thể được chuyển thành `list(number)`:

```hcl
variable "ports" {
  type = list(number)
}
```

Giá trị đầu vào:

```hcl
ports = ["80", "443"]
```

Terraform chuyển từng chuỗi thành số, nên module nhận danh sách số `[80, 443]`. Nếu một phần tử là `"https"`, toàn bộ phép chuyển đổi sang `list(number)` thất bại vì phần tử đó không thể chuyển thành số.

Khi chuyển một list sang tuple có kiểu đích cụ thể, số phần tử phải khớp với số vị trí trong tuple và từng phần tử phải chuyển được sang kiểu tương ứng. Ví dụ, tuple có kiểu `tuple([number, string])` cần đúng hai phần tử; phần tử thứ nhất phải chuyển được thành số và phần tử thứ hai phải chuyển được thành chuỗi.

### List và set

`list` có thứ tự và có thể chứa phần tử trùng lặp; `set` không duy trì thứ tự và chỉ giữ các phần tử duy nhất. Terraform có thể chuyển đổi giữa list và set nếu kiểu phần tử tương thích.

```hcl
variable "availability_zones" {
  type = set(string)
}
```

Giá trị đầu vào:

```hcl
availability_zones = [
  "ap-southeast-1a",
  "ap-southeast-1b",
  "ap-southeast-1a",
]
```

Khi chuyển thành set, phần tử `"ap-southeast-1a"` bị trùng nên chỉ còn một lần xuất hiện. Không dựa vào thứ tự phần tử khi dùng set; nếu thứ tự là yêu cầu nghiệp vụ, hãy dùng list hoặc tuple.

### Map và object

`map(T)` yêu cầu các giá trị trong map có cùng kiểu `T`. `object` mô tả tập thuộc tính cụ thể; mỗi thuộc tính có thể có kiểu khác nhau.

Ví dụ, module nhận một object:

```hcl
variable "service" {
  type = object({
    name = string
    port = number
  })
}
```

Đầu vào sau có thể chuyển đổi thành kiểu object yêu cầu:

```hcl
service = {
  name  = "catalog-api"
  port  = "8080"
  debug = true
}
```

Terraform chuyển `"8080"` thành số cho thuộc tính `port`. Thuộc tính `debug` không nằm trong kiểu object đích nên bị loại khỏi giá trị sau chuyển đổi; module không thể truy cập thuộc tính này qua `var.service.debug`. Nếu thiếu thuộc tính bắt buộc `name` hoặc `port`, phép chuyển đổi thất bại.

Khi chuyển object thành map, Terraform phải tìm được một kiểu chung cho tất cả giá trị thuộc tính vì map chỉ có một kiểu phần tử. Chẳng hạn, một object có `name = "api"` và `port = 8080` có thể được chuyển thành map chuỗi bằng cách chuyển `8080` thành `"8080"`. Nếu các giá trị không thể quy về một kiểu chung phù hợp, phép chuyển đổi không thực hiện được.

## 4. Quy tắc và hệ quả cần nhớ khi chuyển collection

| Phép chuyển đổi | Điều kiện hoặc hệ quả |
| --- | --- |
| Tuple sang list | Các phần tử phải có thể chuyển thành cùng một kiểu phần tử của list |
| List sang tuple | Số phần tử phải khớp với tuple đích; từng phần tử phải chuyển được sang kiểu tại vị trí tương ứng |
| List sang set | Phần tử phải chuyển được sang kiểu phần tử đích; phần tử trùng bị gộp |
| Set sang list | Phần tử phải tương thích với kiểu list; không nên phụ thuộc vào thứ tự của set |
| Map sang object | Các thuộc tính bắt buộc của object phải có và giá trị phải chuyển được; khóa dư có thể bị loại |
| Object sang map | Các giá trị thuộc tính phải quy về một kiểu phần tử chung |

Các phép chuyển đổi collection có thể chuyển đổi từng phần tử bên trong. Ví dụ, list các chuỗi số có thể trở thành set số nếu mỗi chuỗi đều hợp lệ. Nhưng chỉ một phần tử không chuyển đổi được cũng đủ làm toàn bộ giá trị đầu vào không đáp ứng kiểu đích.

Không nên dùng chuyển đổi kiểu để che giấu sự không nhất quán của dữ liệu. Nếu một biến được thiết kế là `list(number)`, hãy cung cấp danh sách số rõ ràng ở nơi tạo dữ liệu; chuyển đổi tự động nên là tiện ích tương thích ở ranh giới module, không phải cách thay thế cho thiết kế đầu vào rõ ràng.

## 5. Giá trị null và kiểu any

### Giá trị null

`null` biểu thị sự vắng mặt của một giá trị. Khi có kiểu đích, Terraform có thể xem `null` là giá trị null của kiểu đó. Ví dụ, nếu một input variable có kiểu `string` nhận `null`, biến vẫn có kiểu chuỗi nhưng không có giá trị cụ thể.

Trong cấu hình resource, gán `null` cho một thuộc tính thường tương đương với việc không cung cấp thuộc tính đó; provider có thể dùng giá trị mặc định hoặc báo lỗi nếu thuộc tính bắt buộc. Vì vậy, `null` không phải chuỗi rỗng `""`, số `0` hay boolean `false`.

Ví dụ:

```hcl
variable "description" {
  type    = string
  default = null
}
```

Người gọi có thể bỏ qua biến `description` hoặc truyền `null`. Module cần xử lý trường hợp không có mô tả, thay vì giả định luôn nhận một chuỗi có nội dung.

### Kiểu any

`any` là từ khóa đại diện cho một kiểu chưa xác định trong khai báo type constraint; nó không phải một kiểu dữ liệu cụ thể mà người viết dùng để ép mọi giá trị thành cùng một dạng.

Ví dụ:

```hcl
variable "policy_document" {
  description = "Dữ liệu chính sách có cấu trúc linh hoạt"
  type        = any
}
```

Với `type = any`, Terraform giữ kiểu thực tế của giá trị được truyền vào để module sử dụng. Trong các ràng buộc như `list(any)`, Terraform vẫn phải suy ra một kiểu phần tử chung cho toàn bộ list. Nếu các phần tử có kiểu khác nhau nhưng có thể chuyển đổi về cùng kiểu, Terraform có thể chuyển chúng; nếu không có kiểu chung phù hợp thì phép chuyển đổi thất bại.

Chỉ dùng `any` khi module thực sự cần nhận cấu trúc linh hoạt và có cách xử lý các dạng giá trị đó. Nếu module luôn cần một object với các thuộc tính cụ thể, khai báo `object({...})` sẽ giúp người gọi biết chính xác cấu trúc đầu vào và giúp Terraform kiểm tra lỗi sớm hơn.

## 6. Chuyển đổi tường minh bằng hàm chuyển kiểu

Khi muốn thể hiện rõ ý định chuyển đổi trong biểu thức, có thể dùng các hàm chuyển kiểu:

| Hàm | Kết quả |
| --- | --- |
| `tostring(value)` | Chuyển giá trị tương thích thành `string` |
| `tonumber(value)` | Chuyển giá trị tương thích thành `number` |
| `tobool(value)` | Chuyển giá trị tương thích thành `bool` |
| `tolist(value)` | Chuyển collection tương thích thành `list` |
| `toset(value)` | Chuyển collection tương thích thành `set` |
| `tomap(value)` | Chuyển collection tương thích thành `map` |

Ví dụ, một hệ thống bên ngoài cung cấp số lượng bản sao dưới dạng chuỗi:

```hcl
variable "replicas_text" {
  description = "Số bản sao nhận từ hệ thống triển khai"
  type        = string
}

locals {
  replicas = tonumber(var.replicas_text)
}
```

Việc gọi `tonumber` làm ý định chuyển chuỗi thành số hiển thị ngay trong cấu hình. Nếu chuỗi không biểu diễn số hợp lệ, biểu thức sẽ phát sinh lỗi. Hàm chuyển kiểu không tự sửa dữ liệu sai và không cung cấp giá trị dự phòng.

Nếu cần kiểm tra đầu vào trước khi dùng, có thể kết hợp `can` trong validation:

```hcl
variable "replicas_text" {
  description = "Số bản sao nhận từ hệ thống triển khai"
  type        = string

  validation {
    condition     = can(tonumber(var.replicas_text)) ? tonumber(var.replicas_text) >= 1 : false
    error_message = "replicas_text phải biểu diễn một số hợp lệ lớn hơn hoặc bằng 1."
  }
}
```

`can` kiểm tra xem biểu thức có thể được đánh giá mà không phát sinh lỗi hay không. Phần so sánh tiếp theo kiểm tra thêm quy tắc nghiệp vụ. Với đầu vào phức tạp, hãy tách kiểm tra kiểu và kiểm tra miền giá trị thành các điều kiện dễ đọc.

## 7. Các trường hợp không thể chuyển đổi

Một phép chuyển đổi thất bại khi giá trị không thể biểu diễn theo kiểu đích hoặc không đáp ứng cấu trúc mà kiểu đích yêu cầu. Các tình huống thường gặp gồm:

| Đầu vào | Kiểu đích | Vì sao thất bại |
| --- | --- | --- |
| `"three"` | `number` | Chuỗi không biểu diễn số hợp lệ |
| `"yes"` | `bool` | Chuỗi không phải biểu diễn boolean được hỗ trợ |
| `1` | `bool` | Terraform không tự chuyển số thành boolean |
| `true` | `number` | Terraform không tự chuyển boolean thành số |
| `["80", "https"]` | `list(number)` | Phần tử thứ hai không chuyển được thành số |
| `["api"]` | `tuple([string, number])` | List chỉ có một phần tử trong khi tuple đích yêu cầu hai |
| `{ port = 8080 }` | `object({ name = string, port = number })` | Thiếu thuộc tính bắt buộc `name` |

Ngoài nội dung giá trị, các lỗi có thể đến từ cấu trúc sai: truyền một object khi module yêu cầu list, truyền list khi module cần map, hoặc truyền một collection có phần tử không thể quy về kiểu chung. Khi đọc thông báo lỗi, hãy xác định kiểu đích mà Terraform yêu cầu, giá trị thực tế nhận được và phần tử hoặc thuộc tính gây lỗi.

### Phân biệt lỗi chuyển kiểu với lỗi validation

Hai lớp lỗi này có ý nghĩa khác nhau:

- **Lỗi chuyển kiểu:** Terraform không thể biến giá trị đầu vào thành kiểu đã khai báo. Ví dụ, chuỗi `"abc"` không thể trở thành `number`.
- **Lỗi validation:** giá trị đã có đúng kiểu nhưng vi phạm quy tắc nghiệp vụ. Ví dụ, `-1` là `number` hợp lệ nhưng không hợp lệ nếu số lượng máy chủ phải lớn hơn hoặc bằng 1.

Có thể kết hợp type constraint và validation để kiểm tra cả hai lớp. Type constraint bảo đảm hình dạng và kiểu dữ liệu; validation bảo đảm miền giá trị có ý nghĩa đối với module.

## 8. Biểu thức điều kiện và kiểu kết quả chung

Biểu thức điều kiện có dạng `condition ? true_value : false_value`. Hai nhánh cần có kiểu kết quả tương thích để Terraform xác định kiểu của toàn biểu thức. Trong một số trường hợp, Terraform tự chuyển một nhánh sang kiểu chung.

Ví dụ:

```hcl
variable "use_numeric_name" {
  type    = bool
  default = false
}

locals {
  resource_label = var.use_numeric_name ? 8080 : "web"
}
```

Hai nhánh là `number` và `string`. Terraform có thể chuyển số `8080` thành chuỗi để tạo kiểu kết quả chung `string`; vì vậy `local.resource_label` là chuỗi dù một nhánh được viết dưới dạng số.

Điều này có thể gây bất ngờ nếu người viết cho rằng kiểu kết quả được quyết định riêng bởi nhánh được chọn lúc chạy. Terraform cần xác định kiểu của biểu thức trong quá trình phân tích cấu hình, nên các nhánh phải có khả năng quy về một kiểu chung ngay cả khi chỉ một nhánh được chọn ở một lần chạy cụ thể.

Nếu hai nhánh có cấu trúc không tương thích và không thể chuyển đổi về cùng kiểu, Terraform báo lỗi. Cách dễ bảo trì nhất là viết hai nhánh với kiểu nhất quán hoặc chuyển đổi tường minh để người đọc thấy rõ kiểu kết quả dự kiến.

## 9. Cách chẩn đoán lỗi chuyển đổi kiểu

Khi gặp lỗi kiểu dữ liệu, hãy lần lượt kiểm tra:

1. **Kiểu đích:** xem khai báo `type` của input variable, kiểu collection hoặc thuộc tính resource đang yêu cầu gì.
2. **Giá trị nguồn:** kiểm tra giá trị thực tế từ `.tfvars`, biến môi trường, đối số dòng lệnh hoặc biểu thức.
3. **Khả năng chuyển đổi:** với chuỗi số hoặc boolean, kiểm tra nội dung có biểu diễn hợp lệ không; với collection, kiểm tra từng phần tử và cấu trúc.
4. **Nguồn ghi đè:** nếu giá trị không như dự kiến, kiểm tra thứ tự ưu tiên của các nguồn biến và đối số truyền vào module.
5. **Quy tắc nghiệp vụ:** nếu kiểu đã hợp lệ, kiểm tra validation để tìm điều kiện về miền giá trị.

Ví dụ, nếu biến khai báo `type = number` nhưng plan báo không chuyển được chuỗi, hãy kiểm tra tệp biến và các nguồn truyền giá trị. Có thể một biến môi trường `TF_VAR_instance_count` đang cung cấp `"many"` và ghi đè giá trị số trong tệp `.tfvars`.

`terraform console` có thể giúp thử biểu thức trong ngữ cảnh của cấu hình đã khởi tạo. Trong console, có thể dùng `type(...)` để xem kiểu của một biểu thức và thử các hàm như `tonumber`, `tobool`, `tolist` hoặc `tomap`. Việc thử chuyển đổi riêng giúp xác định lỗi nằm ở giá trị nguồn hay ở cấu trúc kiểu đích.

## 10. Thực hành thiết kế input variable an toàn

Một module triển khai dịch vụ có thể khai báo input rõ ràng như sau:

```hcl
variable "service" {
  description = "Cấu hình dịch vụ cần triển khai"
  type = object({
    name     = string
    replicas = number
    enabled  = bool
    ports    = set(number)
  })

  validation {
    condition = (
      length(var.service.name) > 0 &&
      var.service.replicas >= 1 &&
      alltrue([for port in var.service.ports : port >= 1 && port <= 65535])
    )
    error_message = "Tên dịch vụ không được rỗng, replicas phải từ 1 trở lên và port phải trong khoảng 1-65535."
  }
}
```

Giá trị truyền vào:

```hcl
service = {
  name     = "catalog-api"
  replicas = "3"
  enabled  = "true"
  ports    = ["8080", "8443", "8080"]
}
```

Terraform có thể chuyển `replicas` thành số, `enabled` thành boolean và các phần tử của `ports` thành số rồi tạo set. Phần tử port trùng lặp được gộp vì kiểu đích là set. Sau khi chuyển đổi, validation kiểm tra tên không rỗng, số bản sao ít nhất là một và từng port nằm trong miền hợp lệ.

Trong module dùng chung, nên ưu tiên type constraint cụ thể, mô tả biến bằng `description`, cung cấp `default` khi có giá trị mặc định an toàn và dùng validation cho quy tắc nghiệp vụ. Tránh khai báo `any` chỉ để né lỗi kiểu; điều đó chuyển gánh nặng kiểm tra sang phần thân module và khiến lỗi xuất hiện muộn hơn.

## 11. Những nhầm lẫn thường gặp

**“Terraform sẽ chuyển mọi chuỗi thành số.”** Không đúng. Chỉ chuỗi có biểu diễn số hợp lệ mới chuyển được sang `number`.

**“Số 0 và 1 có thể dùng thay cho false và true.”** Không đúng. Terraform không tự chuyển `number` thành `bool`.

**“List và set giống nhau.”** Không đúng. List có thứ tự và giữ phần tử trùng; set không giữ thứ tự và loại phần tử trùng.

**“Object có thể chứa thuộc tính nào cũng được dù kiểu đích không khai báo.”** Không đúng. Khi chuyển sang object có kiểu cụ thể, thuộc tính bắt buộc phải có; thuộc tính dư có thể bị loại khỏi giá trị sau chuyển đổi.

**“Chuyển đổi thành công nghĩa là dữ liệu hợp lệ về nghiệp vụ.”** Không đúng. Giá trị `-1` vẫn là number hợp lệ về kiểu, nhưng có thể vi phạm yêu cầu số lượng tài nguyên.

**“`any` là kiểu dữ liệu dùng để bỏ qua mọi kiểm tra.”** Không đúng. `any` là chỗ giữ chỗ trong type constraint; Terraform vẫn cần suy ra kiểu cụ thể khi cấu trúc như `list(any)` yêu cầu một kiểu phần tử chung.

## 12. Tự kiểm tra mức độ hiểu bài

1. Một input variable có `type = number` nhận giá trị chuỗi `"4"`. Terraform có thể xử lý thế nào? Điều gì xảy ra nếu giá trị là `"four"`?
2. Vì sao `1` không thể tự chuyển thành `true`, dù nhiều ngôn ngữ lập trình dùng quy ước truthy/falsy?
3. Khi chuyển list thành set, điều gì xảy ra với phần tử trùng lặp và thứ tự?
4. Một biến yêu cầu `object({ name = string, port = number })` nhận thêm thuộc tính `debug`. Module có thể truy cập thuộc tính đó sau chuyển đổi không? Điều gì xảy ra nếu thiếu `name`?
5. Phân biệt lỗi chuyển đổi kiểu với lỗi validation khi một biến số lượng nhận giá trị `-1`.
6. Vì sao hai nhánh của biểu thức điều kiện cần có kiểu tương thích ngay cả khi mỗi lần chạy chỉ chọn một nhánh?
7. Khi nào nên khai báo `object({...})` cụ thể thay vì dùng `any`?

Khi trả lời được các câu hỏi này, người học có thể dự đoán cách Terraform xử lý đầu vào khác kiểu, nhận diện giới hạn chuyển đổi và thiết kế type constraint cùng validation để module nhận dữ liệu rõ ràng, ổn định.
