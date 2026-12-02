# Thực hành đọc lỗi kiểu dữ liệu và xác định vị trí cấu hình sai

Terraform dùng HCL để mô tả tài nguyên, biến đầu vào, giá trị cục bộ và các biểu thức tính toán. Khi một giá trị không phù hợp với kiểu mà cấu hình hoặc provider yêu cầu, Terraform phát ra diagnostic để chỉ ra vấn đề. Đọc đúng diagnostic giúp xác định lỗi nằm ở khai báo kiểu, giá trị đầu vào, biểu thức trung gian hay thuộc tính của resource.

Trong quy trình quản lý hạ tầng bằng Terraform, lỗi kiểu dữ liệu thường xuất hiện khi nhiều thành viên cùng xây dựng module, truyền biến qua các module con hoặc kết nối cấu hình HCL với schema của provider. Một giá trị có thể trông hợp lý khi đọc bằng mắt nhưng vẫn sai kiểu, sai cấu trúc hoặc nằm ở sai vị trí. Vì vậy, cần kiểm tra cả thông báo lỗi lẫn đường đi của giá trị trong cấu hình.

Sau bài học này, người học có thể:

- Nhận biết các kiểu dữ liệu nguyên thủy và kiểu phức hợp trong HCL.
- Đọc phần thông báo, vị trí tệp, dòng, cột và đường dẫn thuộc tính trong diagnostic.
- Phân biệt lỗi cú pháp, lỗi kiểu, lỗi ràng buộc biến và lỗi schema của provider.
- Lần theo giá trị từ tệp `.tfvars` qua biến đầu vào, local, module và resource.
- Dùng `terraform validate`, `terraform plan` và `terraform console` để khoanh vùng lỗi.
- Sửa lỗi bằng cách làm cho cấu trúc dữ liệu đúng với hợp đồng kiểu đã khai báo.

## 1. Những kiểu dữ liệu thường gặp trong HCL

Terraform có các kiểu nguyên thủy và kiểu phức hợp. Kiểu dữ liệu của biến hoặc biểu thức quyết định giá trị nào được chấp nhận và cách Terraform xử lý giá trị đó.

| Nhóm | Kiểu | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| Nguyên thủy | `string` | Chuỗi ký tự | `"web-server"` |
| Nguyên thủy | `number` | Số nguyên hoặc số thực | `3`, `2.5` |
| Nguyên thủy | `bool` | Giá trị đúng hoặc sai | `true`, `false` |
| Giá trị đặc biệt | `null` | Không có giá trị; thường dùng để biểu thị thuộc tính không được cung cấp | `null` |
| Phức hợp | `list(T)` | Danh sách có thứ tự, các phần tử cùng kiểu `T` | `["api", "worker"]` |
| Phức hợp | `set(T)` | Tập hợp các phần tử cùng kiểu `T`, không bảo đảm thứ tự và không giữ phần tử trùng | `toset(["api", "worker"])` |
| Phức hợp | `map(T)` | Tập hợp cặp khóa và giá trị cùng kiểu `T` | `{dev = "small", prod = "large"}` |
| Phức hợp | `tuple([...])` | Dãy có vị trí cố định, mỗi vị trí có thể có kiểu riêng | `["api", 3, true]` |
| Phức hợp | `object({...})` | Đối tượng có tên thuộc tính và kiểu riêng cho từng thuộc tính | `{name = "api", replicas = 3}` |

Ví dụ khai báo các biến:

```hcl
variable "service_name" {
  type = string
}

variable "replicas" {
  type = number
}

variable "enabled" {
  type = bool
}

variable "ports" {
  type = list(number)
}

variable "labels" {
  type = map(string)
}
```

Hợp đồng kiểu của biến cho Terraform biết dữ liệu đầu vào cần có hình dạng nào. Ví dụ, `ports` là một danh sách số; `labels` là một map mà mọi giá trị đều là chuỗi. Nếu dữ liệu không thể chuyển đổi về kiểu yêu cầu, Terraform sẽ báo lỗi.

### List, tuple, map và object khác nhau thế nào?

Các kiểu này đều có thể được biểu diễn bằng cú pháp dấu ngoặc trong HCL, nhưng chúng có ý nghĩa khác nhau:

- `list(string)` chứa nhiều phần tử cùng kiểu và truy cập phần tử theo chỉ số, ví dụ `var.names[0]`.
- `tuple([string, number])` có số vị trí và kiểu của từng vị trí được xác định, ví dụ `var.settings[0]` là chuỗi còn `var.settings[1]` là số.
- `map(string)` truy cập bằng khóa, ví dụ `var.labels["team"]`.
- `object({ name = string, replicas = number })` truy cập bằng tên thuộc tính, ví dụ `var.service.name`.

Terraform có thể tự chuyển đổi giữa một số kiểu tương thích trong ngữ cảnh cần thiết. Ví dụ, một chuỗi biểu diễn được số có thể được chuyển thành `number` khi gán vào biến có kiểu số. Tuy nhiên, chuyển đổi không phải lúc nào cũng thực hiện được và việc chuyển đổi thành công cũng không bảo đảm giá trị có ý nghĩa đúng với nghiệp vụ. Nên khai báo và truyền đúng kiểu ngay từ nguồn.

## 2. Cách đọc một diagnostic của Terraform

Diagnostic thường có các thành phần sau:

1. **Tiêu đề lỗi:** tên nhóm lỗi, chẳng hạn `Invalid value for input variable` hoặc `Incorrect attribute value type`.
2. **Vị trí:** tên tệp, số dòng và đôi khi cả khoảng cột, ví dụ `on variables.tf line 12`.
3. **Ngữ cảnh:** đoạn cấu hình liên quan và dấu chỉ vị trí mà Terraform xác định.
4. **Giải thích:** kiểu Terraform mong đợi, kiểu hoặc cấu trúc nhận được, cùng đường dẫn đến phần tử không phù hợp nếu có.
5. **Gợi ý:** cách kiểm tra hoặc hướng sửa trong một số loại lỗi.

Ví dụ minh họa:

```text
Error: Invalid value for input variable

  on terraform.tfvars line 4:
   4: replicas = "many"

The given value is not suitable for var.replicas declared at
variables.tf:1,1-20: a number is required.
```

Khi đọc ví dụ này, có thể lần theo thông tin như sau:

- Terraform đang báo lỗi với biến `replicas`.
- Giá trị được truyền từ `terraform.tfvars`, dòng 4.
- Giá trị hiện tại là chuỗi `"many"`.
- Khai báo biến trong `variables.tf` yêu cầu `number`.
- Cần kiểm tra cả nơi truyền giá trị và nơi khai báo kiểu, sau đó sửa nguồn dữ liệu theo ý nghĩa thực tế của biến.

Đừng chỉ đọc dòng đầu tiên của lỗi. Phần đường dẫn, dòng và tên biến thường cho biết nơi cần bắt đầu điều tra. Với lỗi cấu trúc lồng nhau, phần giải thích có thể nêu `attribute "network"`, `element 0` hoặc một khóa cụ thể để chỉ ra vị trí sâu hơn trong giá trị.

## 3. Phân biệt nơi phát sinh lỗi

Một giá trị thường đi qua nhiều lớp trước khi đến resource. Lỗi có thể xuất hiện ở một trong các lớp sau:

```mermaid
flowchart TD
    A[Tệp .tfvars hoặc biến môi trường] --> B[Input variable của module]
    B --> C[Local và biểu thức HCL]
    C --> D[Input variable của module con]
    D --> E[Thuộc tính resource hoặc data source]
    E --> F[Schema của provider]
```

| Nơi phát sinh | Dấu hiệu thường gặp | Cách bắt đầu kiểm tra |
| --- | --- | --- |
| Tệp `.tfvars` hoặc `-var` | Diagnostic chỉ tới tệp giá trị đầu vào, nhắc tên `var.x`. | So sánh giá trị thực tế với `type` của biến. |
| Khai báo `variable` | Diagnostic nhắc kiểu của biến hoặc giá trị mặc định. | Kiểm tra `type`, `default`, `nullable` và `validation`. |
| Biểu thức trong `locals` | Diagnostic trỏ vào biểu thức, hàm hoặc phép truy cập thuộc tính. | Kiểm tra kiểu của từng toán hạng và kiểu kết quả mong muốn. |
| Lời gọi module | Diagnostic nhắc input của module con hoặc vị trí gọi module. | Đối chiếu giá trị truyền vào với khai báo biến ở module được gọi. |
| Thuộc tính resource/data source | Diagnostic nhắc thuộc tính không nhận kiểu đang truyền. | Đọc schema và tài liệu của resource trong đúng phiên bản provider. |
| Hàm HCL | Diagnostic nhắc tên hàm và đối số không hợp lệ. | Kiểm tra số lượng đối số, kiểu đầu vào và kiểu trả về của hàm. |

Một module con có thể khai báo biến đúng kiểu nhưng module cha truyền dữ liệu sai hình dạng. Trong trường hợp đó, vị trí lỗi có thể trỏ tới lời gọi module hoặc phần khai báo input của module con. Cần đọc cả hai phía của hợp đồng: nơi khai báo biến và nơi cung cấp giá trị.

## 4. Thực hành 1: giá trị chuỗi được truyền vào biến số

Tạo một cấu hình tối giản để quan sát lỗi.

**variables.tf**

```hcl
variable "replicas" {
  description = "Số lượng instance cần tạo"
  type        = number
}
```

**terraform.tfvars**

```hcl
replicas = "many"
```

Chạy:

```bash
terraform init
terraform plan
```

Terraform không thể chuyển chuỗi `"many"` thành một số nên báo lỗi khi kiểm tra giá trị của biến. Đường dẫn trong diagnostic cho biết biến nào không hợp lệ và tệp nào đã cung cấp giá trị.

Nếu nghiệp vụ thật sự cần số lượng instance, sửa giá trị đầu vào thành số:

```hcl
replicas = 3
```

Nếu giá trị ban đầu là chuỗi chứa chữ số, chẳng hạn `"3"`, Terraform có thể chuyển đổi chuỗi đó thành số trong ngữ cảnh tương thích. Dù vậy, với tệp cấu hình do nhóm quản lý, nên viết `3` để thể hiện đúng kiểu và tránh nhầm lẫn.

**Cách suy luận:** biến khai báo `number`, vì vậy cần kiểm tra kiểu và ý nghĩa của giá trị ở nguồn. Không nên đổi biến sang `string` chỉ để làm biến mất thông báo lỗi nếu module thực sự cần một con số để tính toán `count`, kích thước hoặc số lượng bản sao.

## 5. Thực hành 2: lỗi nằm sâu trong list hoặc map

Với kiểu phức hợp, giá trị ngoài cùng có thể đúng dạng nhưng một phần tử bên trong lại sai kiểu.

### Ví dụ list(number)

Khai báo:

```hcl
variable "ports" {
  type = list(number)
}
```

Giá trị đầu vào:

```hcl
ports = [80, "https"]
```

Terraform có thể chuyển chuỗi biểu diễn số thành số, nhưng không thể chuyển `"https"` thành `number`. Diagnostic thường mô tả phần tử không phù hợp, chẳng hạn `element 1`, vì chỉ số list bắt đầu từ 0.

Nếu biến này đại diện cho cổng mạng, giá trị đúng phải là các số cổng:

```hcl
ports = [80, 443]
```

Nếu mục đích là lưu tên giao thức, hãy dùng một biến khác có kiểu `list(string)` thay vì trộn số cổng và tên giao thức trong cùng danh sách.

### Ví dụ map(number)

Khai báo:

```hcl
variable "instance_sizes" {
  type = map(number)
}
```

Giá trị đầu vào:

```hcl
instance_sizes = {
  development = 1
  production  = "large"
}
```

Khóa `production` có giá trị không chuyển đổi được thành số. Khi diagnostic nhắc khóa hoặc phần tử của map, hãy mở đúng nhánh dữ liệu đó. Nếu `large` là tên loại máy, cấu trúc biến cần được thiết kế lại thành `map(string)` hoặc thành `map(object(...))` với thuộc tính biểu diễn riêng kích thước và số lượng.

Ví dụ dùng object để tách các thuộc tính có ý nghĩa khác nhau:

```hcl
variable "instance_profiles" {
  type = map(object({
    size     = string
    replicas = number
  }))
}
```

Giá trị tương ứng:

```hcl
instance_profiles = {
  production = {
    size     = "large"
    replicas = 3
  }
}
```

Thiết kế này giúp Terraform kiểm tra từng thuộc tính và diagnostic có thể chỉ rõ thuộc tính nào không phù hợp.

## 6. Thực hành 3: object thiếu hoặc sai thuộc tính

Object phù hợp khi một giá trị có nhiều thuộc tính với ý nghĩa và kiểu khác nhau. Ví dụ:

```hcl
variable "service" {
  type = object({
    name     = string
    replicas = number
    enabled  = bool
  })
}
```

Giá trị đúng:

```hcl
service = {
  name     = "catalog-api"
  replicas = 2
  enabled  = true
}
```

Giá trị sai kiểu:

```hcl
service = {
  name     = "catalog-api"
  replicas = "two"
  enabled  = true
}
```

Diagnostic có thể chỉ tới `attribute "replicas"` và yêu cầu `number`. Hãy đối chiếu tên thuộc tính với kiểu được khai báo trong object. Nếu thuộc tính được gõ sai tên, ví dụ `replica` thay vì `replicas`, Terraform có thể báo thiếu thuộc tính bắt buộc hoặc bỏ qua thuộc tính không thuộc cấu trúc mong đợi tùy phép chuyển đổi object đang thực hiện. Cần so sánh toàn bộ tên thuộc tính, không chỉ sửa kiểu của giá trị.

### Thuộc tính tùy chọn

Khi một thuộc tính thực sự có thể vắng mặt, có thể khai báo `optional` trong kiểu object:

```hcl
variable "service" {
  type = object({
    name        = string
    replicas    = number
    description = optional(string)
  })
}
```

Nếu không truyền `description`, Terraform đặt thuộc tính tùy chọn này thành `null`. Có thể cung cấp giá trị mặc định cho thuộc tính tùy chọn:

```hcl
description = optional(string, "Managed by Terraform")
```

Chỉ dùng thuộc tính tùy chọn khi việc vắng mặt có ý nghĩa hợp lệ trong thiết kế module. Không biến một trường bắt buộc thành tùy chọn chỉ để che một lỗi dữ liệu đầu vào.

## 7. Thực hành 4: nhầm lẫn giữa map, list và object

Một lỗi phổ biến là dùng đúng giá trị nhưng sai cấu trúc. Ví dụ, cấu hình cần map theo tên môi trường:

```hcl
variable "regions" {
  type = map(string)
}
```

Giá trị phù hợp:

```hcl
regions = {
  development = "ap-southeast-1"
  production  = "ap-southeast-2"
}
```

Nếu truyền list:

```hcl
regions = ["ap-southeast-1", "ap-southeast-2"]
```

Terraform có thể chuyển đổi một số cấu trúc tương thích, nhưng list không thể hiện khóa môi trường như hợp đồng map mong muốn. Không nên dựa vào chuyển đổi ngầm để giữ một cấu trúc mơ hồ. Hãy sửa đầu vào thành map hoặc đổi kiểu biến và cách truy cập nếu dữ liệu thật sự là danh sách.

So sánh cách truy cập:

```hcl
locals {
  # List: truy cập bằng chỉ số
  first_region = var.region_list[0]

  # Map: truy cập bằng khóa
  prod_region = var.regions["production"]

  # Object: truy cập bằng tên thuộc tính
  service_name = var.service.name
}
```

Khi diagnostic nhắc `Invalid index` hoặc `Unsupported attribute`, lỗi có thể nằm ở cách truy cập giá trị chứ không phải giá trị đầu vào. Hãy xác định kiểu của biểu thức bên trái trước khi sửa chỉ số hoặc tên thuộc tính.

## 8. Thực hành 5: sai kiểu ở count, for_each và biểu thức điều kiện

Một số đối số meta-argument có yêu cầu kiểu riêng. Đây là các vị trí thường gặp lỗi khi người học nhầm giá trị đúng về mặt nội dung với giá trị đúng về mặt kiểu.

### `count` cần một số nguyên không âm

Ví dụ sai:

```hcl
variable "create_instance" {
  type    = bool
  default = true
}

resource "example_instance" "app" {
  count = var.create_instance
}
```

`count` cần số lượng instance, trong khi `var.create_instance` là boolean. Nếu chỉ cần tạo 0 hoặc 1 instance, chuyển boolean thành số bằng biểu thức điều kiện:

```hcl
resource "example_instance" "app" {
  count = var.create_instance ? 1 : 0
}
```

### `for_each` cần map hoặc set(string)

Ví dụ sai:

```hcl
variable "instance_count" {
  type    = number
  default = 3
}

resource "example_instance" "app" {
  for_each = var.instance_count
}
```

`for_each` cần một map hoặc set chuỗi để tạo địa chỉ instance ổn định theo khóa hoặc phần tử. Nếu mục đích là tạo một số lượng instance xác định, dùng `count`. Nếu mỗi instance có cấu hình riêng, truyền map hoặc set phù hợp cho `for_each`.

### Hai nhánh conditional cần có kiểu kết quả tương thích

Biểu thức điều kiện có dạng `condition ? true_value : false_value`. Terraform phải xác định một kiểu kết quả có thể dùng cho cả hai nhánh. Ví dụ sau trộn một list chuỗi với một chuỗi đơn:

```hcl
locals {
  targets = var.enabled ? ["api", "worker"] : "disabled"
}
```

Hai nhánh không biểu diễn cùng một cấu trúc. Nếu `targets` luôn phải là danh sách, hãy trả về list ở cả hai nhánh:

```hcl
locals {
  targets = var.enabled ? ["api", "worker"] : []
}
```

Khi đọc lỗi conditional, hãy so sánh kiểu của nhánh đúng và nhánh sai, sau đó xác định kiểu mà phần cấu hình phía sau cần nhận.

## 9. Thực hành 6: lỗi kiểu trong biểu thức và hàm HCL

Hàm HCL có yêu cầu về kiểu đối số. Ví dụ, `keys` nhận map và trả về danh sách khóa:

```hcl
locals {
  service_names = keys(var.services)
}
```

Nếu `var.services` được khai báo là `list(string)`, biểu thức truyền list vào hàm yêu cầu map. Diagnostic có thể chỉ tới lời gọi `keys(...)`. Hãy kiểm tra khai báo biến và ý định của biểu thức:

- Nếu dữ liệu cần khóa và giá trị, khai báo `map(...)`.
- Nếu dữ liệu chỉ là danh sách tên, dùng trực tiếp list hoặc các hàm dành cho collection phù hợp.

Các hàm chuyển đổi như `tostring`, `tonumber`, `tolist`, `toset` và `tomap` có thể làm rõ ý định chuyển kiểu:

```hcl
locals {
  port_number = tonumber(var.port_text)
  name_text   = tostring(var.service_id)
  unique_tags = toset(var.tags)
}
```

Chuyển đổi tường minh chỉ phù hợp khi giá trị nguồn có thể chuyển đổi và ngữ nghĩa của kiểu đích là đúng. `tonumber("web")` vẫn không thể tạo ra một số. `toset` loại bỏ phần tử trùng và không giữ thứ tự, nên không được dùng thay `list` nếu thứ tự hoặc số lần lặp có ý nghĩa.

Với dữ liệu không đáng tin cậy hoặc được đọc từ tệp ngoài, có thể kiểm tra khả năng chuyển đổi bằng `can` trong biểu thức validation:

```hcl
variable "port_text" {
  type = string

  validation {
    condition     = can(tonumber(var.port_text))
    error_message = "port_text phải là chuỗi biểu diễn được một số."
  }
}
```

`can` giúp kiểm tra liệu biểu thức có đánh giá thành công hay không trong ngữ cảnh phù hợp. Nó không thay thế việc khai báo kiểu chính xác và không sửa được lỗi cú pháp hoặc mọi lỗi tĩnh trong cấu hình.

## 10. `null`, giá trị mặc định và thuộc tính không được cung cấp

`null` biểu thị không có giá trị. Trong nhiều ngữ cảnh, Terraform hiểu `null` như việc bỏ qua một đối số hoặc thuộc tính tùy chọn để provider hoặc cấu hình áp dụng hành vi mặc định. Tuy nhiên, điều này phụ thuộc vào vị trí và schema của thuộc tính.

Ví dụ:

```hcl
variable "description" {
  type    = string
  default = null
}
```

Biến trên có thể nhận `null` theo mặc định. Nếu khai báo `nullable = false`, biến không được nhận giá trị null:

```hcl
variable "environment" {
  type     = string
  nullable = false
}
```

Khi diagnostic nhắc giá trị null không hợp lệ, hãy kiểm tra:

- Biến có `default = null` hay không.
- Nguồn truyền biến có thực sự cung cấp giá trị hay không.
- Biến có `nullable = false` hay không.
- Thuộc tính ở resource có chấp nhận bỏ trống theo schema provider hay không.
- Một local hoặc biểu thức điều kiện có trả về `null` trong một nhánh hay không.

Không tự động thay `null` bằng chuỗi rỗng `""`, số `0` hoặc `false`. Mỗi giá trị có ý nghĩa riêng. Chọn giá trị thay thế dựa trên quy tắc nghiệp vụ của module.

## 11. Dùng công cụ để khoanh vùng lỗi

Các lệnh Terraform cung cấp góc nhìn khác nhau. Chọn lệnh theo câu hỏi cần trả lời.

| Lệnh | Giúp kiểm tra | Giới hạn cần nhớ |
| --- | --- | --- |
| `terraform fmt -check` | Định dạng tệp HCL. | Không kiểm tra đầy đủ tính đúng đắn về kiểu hoặc nghiệp vụ. |
| `terraform validate` | Cú pháp, cấu trúc và tính nhất quán nội bộ của cấu hình trong thư mục đã khởi tạo. | Không thay thế việc kiểm tra với giá trị đầu vào và môi trường thực tế bằng plan. |
| `terraform plan` | Đánh giá cấu hình với biến đầu vào, state và provider để lập kế hoạch thay đổi. | Có thể cần backend, credential và kết nối tới nền tảng; không thực hiện apply. |
| `terraform console` | Thử biểu thức và quan sát giá trị hoặc kiểu trong ngữ cảnh cấu hình. | Không thay thế plan hoặc kiểm tra schema từ provider trong mọi trường hợp. |

### Bước 1: kiểm tra cú pháp và cấu trúc

```bash
terraform fmt -check -recursive
terraform init
terraform validate
```

`fmt` kiểm tra định dạng. `init` chuẩn bị provider và module. `validate` kiểm tra cấu hình sau khi thư mục làm việc được khởi tạo. Nếu validate báo lỗi, đọc file và dòng trước khi chuyển sang kiểm tra dữ liệu runtime.

### Bước 2: chạy plan với đúng bộ biến

```bash
terraform plan -var-file="development.tfvars"
```

Nếu lỗi chỉ xuất hiện khi chạy plan, hãy kiểm tra tệp biến, biến môi trường `TF_VAR_...`, đối số `-var` và giá trị mặc định. Đảm bảo lệnh đang dùng đúng workspace và đúng tệp biến của môi trường cần kiểm tra.

### Bước 3: quan sát biểu thức trong console

```bash
terraform console -var-file="development.tfvars"
```

Trong console, có thể đánh giá một biểu thức hoặc xem kiểu của giá trị:

```hcl
var.service
type(var.service)
var.service.replicas
type(var.service.replicas)
```

Hàm `type` hữu ích trong Terraform console để xem cấu trúc kiểu thực tế của một biểu thức. Nó phục vụ việc chẩn đoán tương tác và không phải hàm để gọi trong cấu hình `.tf` thông thường.

Nếu cấu hình không thể khởi tạo console vì lỗi hiện tại, hãy giảm ví dụ xuống một cấu hình nhỏ, giữ lại biến và biểu thức liên quan, rồi kiểm tra từng phần. Không chỉnh sửa trực tiếp dữ liệu state để thử nghiệm lỗi kiểu.

## 12. Quy trình lần theo lỗi từ thông báo đến dòng cấu hình

Khi gặp lỗi kiểu dữ liệu, thực hiện lần lượt:

1. **Đọc tên diagnostic.** Xác định lỗi liên quan input variable, resource attribute, function argument, index hay conditional expression.
2. **Ghi lại vị trí.** Mở đúng tệp và dòng mà Terraform chỉ ra; nếu lỗi nhắc biến được khai báo ở tệp khác, mở thêm khai báo đó trong cùng phạm vi dự án.
3. **Xác định kiểu mong đợi.** Đọc `type` của variable, kiểu kết quả của biểu thức hoặc schema provider của thuộc tính.
4. **Xác định giá trị thực tế.** Kiểm tra `.tfvars`, biến môi trường, giá trị mặc định, local hoặc input truyền từ module cha.
5. **Lần theo cấu trúc lồng nhau.** Nếu diagnostic nêu `attribute`, `element` hoặc khóa map, đi đúng nhánh đó trong dữ liệu.
6. **Sửa tại nguồn phù hợp.** Chỉnh giá trị đầu vào, khai báo kiểu hoặc biểu thức dựa trên ý nghĩa mong muốn.
7. **Chạy lại kiểm tra.** Dùng `terraform validate` và `terraform plan` với cùng bộ biến để xác nhận lỗi đã hết và thay đổi dự kiến vẫn đúng.
8. **Review diff.** Kiểm tra việc sửa kiểu không làm thay đổi ngoài ý muốn số lượng resource, khóa `for_each`, giá trị mặc định hoặc thuộc tính được gửi tới provider.

Nếu lỗi xuất hiện trong module con, hãy lần theo chuỗi: biến của module cha → biểu thức truyền vào lời gọi module → khai báo biến của module con → biểu thức sử dụng biến trong module con. Cách này giúp tránh sửa nhầm nơi chỉ hiển thị lỗi mà không phải nguồn dữ liệu sai.

## 13. Bài tập tổng hợp: sửa cấu hình dịch vụ

Xét cấu hình sau:

**variables.tf**

```hcl
variable "service" {
  type = object({
    name     = string
    replicas = number
    enabled  = bool
    ports    = list(number)
  })
}
```

**terraform.tfvars**

```hcl
service = {
  name     = "orders-api"
  replicas = "three"
  enabled  = "yes"
  ports    = [80, "https"]
}
```

Hãy phân tích từng thuộc tính:

| Thuộc tính | Kiểu yêu cầu | Giá trị đang truyền | Vấn đề |
| --- | --- | --- | --- |
| `name` | `string` | `"orders-api"` | Phù hợp. |
| `replicas` | `number` | `"three"` | Không thể chuyển thành số. |
| `enabled` | `bool` | `"yes"` | Không phải biểu diễn boolean hợp lệ để chuyển đổi. |
| `ports` | `list(number)` | `[80, "https"]` | Phần tử thứ hai không thể chuyển thành số. |

Một phiên bản sửa nếu mục đích là tạo ba bản sao, bật dịch vụ và mở cổng 80 cùng 443:

```hcl
service = {
  name     = "orders-api"
  replicas = 3
  enabled  = true
  ports    = [80, 443]
}
```

Sau khi sửa, chạy:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan -var-file="terraform.tfvars"
```

Nếu cấu hình còn resource sử dụng các thuộc tính này, kiểm tra biểu thức tương ứng có đúng ý nghĩa: `replicas` được dùng cho số lượng, `enabled` điều khiển điều kiện tạo tài nguyên và `ports` được truyền vào thuộc tính có schema nhận danh sách số. Một plan không còn lỗi kiểu vẫn cần được review về hành vi hạ tầng trước khi apply.

## 14. Những cách sửa dễ gây lỗi thứ cấp

| Cách sửa vội | Vì sao rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Đổi mọi biến thành `string`. | Làm mất thông tin kiểu; các phép tính và meta-argument vẫn cần số, boolean hoặc collection phù hợp. | Giữ kiểu phản ánh ý nghĩa dữ liệu. |
| Bọc giá trị bằng `tostring` hoặc `tonumber` để hết lỗi. | Có thể tạo chuyển đổi sai ngữ nghĩa hoặc phát sinh lỗi runtime khi dữ liệu không chuyển đổi được. | Xác minh dữ liệu nguồn và chỉ chuyển kiểu khi có lý do rõ ràng. |
| Thay `null` bằng `""`, `0` hoặc `false` tùy tiện. | Thay đổi hành vi mặc định và có thể tạo resource với giá trị không mong muốn. | Xác định ý nghĩa của trường không có giá trị. |
| Đổi list thành set để loại phần tử trùng. | Set không giữ thứ tự và có thể làm thay đổi cách ánh xạ phần tử. | Chọn collection theo yêu cầu về thứ tự, tính duy nhất và khóa. |
| Nới kiểu object hoặc dùng `any` cho tất cả biến. | Làm hợp đồng module yếu đi và lỗi có thể xuất hiện muộn ở nơi sử dụng. | Khai báo kiểu cụ thể; chỉ dùng kiểu động khi module thực sự cần nhận nhiều hình dạng dữ liệu. |
| Sửa resource chỉ vì diagnostic trỏ vào resource. | Giá trị sai có thể bắt nguồn từ tfvars hoặc module cha. | Lần ngược đường đi của giá trị đến nguồn phát sinh. |

`any` là một ràng buộc kiểu động dùng trong một số tình huống cần chấp nhận nhiều dạng dữ liệu; nó không phải lựa chọn mặc định để né việc thiết kế kiểu. Khi dùng `any`, module vẫn cần kiểm tra và sử dụng giá trị một cách nhất quán.

## 15. Checklist khi review lỗi kiểu dữ liệu

Trước khi đánh dấu một lỗi đã được xử lý, hãy tự kiểm tra:

- Đã đọc toàn bộ diagnostic, gồm tên lỗi, file, dòng và phần mô tả kiểu mong đợi chưa?
- Đã xác định giá trị đến từ `.tfvars`, biến môi trường, default, local hay module cha chưa?
- Đã đối chiếu `type` của variable với cấu trúc thực tế của giá trị chưa?
- Với list, map hoặc object lồng nhau, đã kiểm tra đúng phần tử, khóa và thuộc tính được nêu trong lỗi chưa?
- Nếu lỗi nằm ở resource, đã đối chiếu schema của đúng provider và phiên bản provider chưa?
- Việc sửa có giữ đúng ý nghĩa nghiệp vụ và không làm thay đổi ngoài ý muốn `count`, `for_each` hoặc địa chỉ resource không?
- Đã chạy lại `terraform validate` và `terraform plan` với đúng bộ biến chưa?
- Đã review diff cấu hình và plan trước khi yêu cầu apply chưa?

## Kết luận

Đọc lỗi kiểu dữ liệu trong Terraform là quá trình đối chiếu giá trị thực tế với hợp đồng kiểu tại nơi sử dụng. Diagnostic cung cấp tên lỗi, vị trí và đường dẫn tới phần tử không phù hợp; việc lần theo dữ liệu từ tệp biến qua module, local và resource giúp tìm đúng nguồn sai. Kết hợp khai báo kiểu cụ thể, chuyển đổi có chủ đích, `terraform validate`, `terraform plan` và `terraform console` giúp sửa lỗi có căn cứ và giữ cho cấu hình hạ tầng dễ hiểu, dễ kiểm thử và an toàn khi review.
