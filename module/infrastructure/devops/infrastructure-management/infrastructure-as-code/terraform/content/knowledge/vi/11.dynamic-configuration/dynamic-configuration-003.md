# Phân biệt count.index với each.key và each.value

## Mục tiêu

Terraform có thể tạo nhiều instance từ cùng một resource hoặc module bằng hai meta-argument phổ biến là `count` và `for_each`. Cả hai đều giúp tránh lặp lại các block HCL, nhưng định danh mỗi instance theo cách khác nhau. `count` đánh số instance bằng chỉ mục số nguyên; `for_each` định danh instance bằng key của map hoặc phần tử của set.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong cấu hình động, lựa chọn đúng giữa `count.index` và `each.key`/`each.value` giúp địa chỉ resource dễ hiểu, ổn định khi dữ liệu thay đổi và giảm nguy cơ Terraform thay thế nhầm tài nguyên.

Sau khi hoàn thành, bạn có thể:

- Giải thích `count.index` là chỉ mục bắt đầu từ 0 của từng instance.
- Phân biệt `each.key` và `each.value` khi `for_each` nhận map hoặc set.
- Chọn `count` cho các instance đồng nhất theo số lượng và `for_each` cho các instance có định danh riêng.
- Dự đoán địa chỉ resource trong state khi dùng `count` hoặc `for_each`.
- Nhận biết rủi ro khi thay đổi thứ tự phần tử của list dùng với `count`.
- Kiểm tra điều kiện đầu vào phải được biết trước khi Terraform lập kế hoạch.
- Lập kế hoạch chuyển từ `count` sang `for_each` mà không tạo lại tài nguyên ngoài ý muốn.

## Hai cách Terraform tạo nhiều instance

`count` và `for_each` đều là meta-argument có thể dùng trong resource, data source và module call. Chúng quyết định số instance và cách Terraform định địa chỉ cho từng instance.

| Đặc điểm | `count` | `for_each` |
|---|---|---|
| Đầu vào | Số nguyên không âm | Map hoặc set(string) |
| Định danh instance | Chỉ mục số nguyên | Key của map hoặc giá trị của set |
| Biểu thức trong block | `count.index` | `each.key`, `each.value` |
| Địa chỉ trong state | `resource.name[0]` | `resource.name["key"]` |
| Phù hợp khi | Các instance gần như đồng nhất, chỉ khác vị trí hoặc số lượng | Mỗi instance có tên hoặc key riêng và có thể mang cấu hình khác nhau |

Không khai báo đồng thời `count` và `for_each` trong cùng một block. Hãy chọn một cách nhân bản phù hợp với cấu trúc dữ liệu và vòng đời tài nguyên.

## Hiểu `count.index`

`count` nhận một số nguyên không âm. Terraform tạo đúng số instance đó và cung cấp `count.index` bên trong block để xác định vị trí của từng instance. Chỉ mục bắt đầu từ `0`.

Ví dụ, tạo một máy chủ cho mỗi subnet trong danh sách:

```hcl
variable "subnet_ids" {
  description = "Danh sách subnet dùng cho máy chủ ứng dụng."
  type        = list(string)
}

variable "ami_id" {
  description = "AMI ID cho máy chủ."
  type        = string
}

resource "aws_instance" "app" {
  count         = length(var.subnet_ids)
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = var.subnet_ids[count.index]

  tags = {
    Name = "app-${count.index}"
  }
}
```

Nếu `subnet_ids` có ba phần tử, Terraform tạo ba instance:

| Giá trị `count.index` | Biểu thức subnet | Địa chỉ resource |
|---:|---|---|
| `0` | `var.subnet_ids[0]` | `aws_instance.app[0]` |
| `1` | `var.subnet_ids[1]` | `aws_instance.app[1]` |
| `2` | `var.subnet_ids[2]` | `aws_instance.app[2]` |

`count.index` là chỉ mục của instance trong collection do `count` tạo ra, không phải ID của tài nguyên cloud và cũng không phải chỉ mục của mọi list trong cấu hình. Bạn có thể dùng nó để truy cập phần tử tương ứng trong list khi hai collection được thiết kế cùng thứ tự.

Một trường hợp khác phù hợp với `count` là bật hoặc tắt một resource tùy chọn:

```hcl
variable "enable_monitoring" {
  description = "Có tạo tài nguyên giám sát hay không."
  type        = bool
  default     = true
}

resource "example_monitor" "app" {
  count = var.enable_monitoring ? 1 : 0

  name = "app-monitor"
}
```

Khi biến là `true`, Terraform tạo instance ở địa chỉ `example_monitor.app[0]`; khi là `false`, resource collection có zero instance. `example_monitor` là loại resource minh họa; trong dự án thật, thay bằng resource do provider cung cấp.

## Rủi ro của `count` khi list thay đổi

Địa chỉ của instance dùng `count` gắn với vị trí, không gắn với ý nghĩa của phần tử. Giả sử list ban đầu là:

```hcl
subnet_ids = [
  "subnet-api",
  "subnet-worker",
  "subnet-batch",
]
```

Terraform ánh xạ các vị trí lần lượt thành `app[0]`, `app[1]`, `app[2]`. Nếu xóa phần tử ở giữa, list mới là:

```hcl
subnet_ids = [
  "subnet-api",
  "subnet-batch",
]
```

`app[1]` giờ nhận `subnet-batch` thay vì `subnet-worker`, còn `app[2]` không còn tồn tại. Terraform có thể cập nhật hoặc thay thế instance tùy theo thuộc tính và schema của provider. Kết quả là một thay đổi dữ liệu tưởng như nhỏ có thể làm thay đổi nhiều địa chỉ hoặc vòng đời tài nguyên.

Rủi ro này đặc biệt đáng chú ý khi list được tạo từ dữ liệu có thể thêm, xóa hoặc sắp xếp lại. Nếu từng phần tử có danh tính riêng, hãy cân nhắc map hoặc set với `for_each` để Terraform gắn địa chỉ instance với key ổn định.

## Hiểu `each.key` và `each.value` với map

`for_each` có thể nhận một map. Terraform tạo một instance cho mỗi cặp key-value. Bên trong block:

- `each.key` là key của phần tử map hiện tại.
- `each.value` là value tương ứng với key đó; value có thể là string, number, object hoặc kiểu dữ liệu phù hợp khác.

Ví dụ, mỗi máy chủ có tên, subnet và loại instance riêng:

```hcl
variable "instances" {
  description = "Cấu hình máy chủ theo tên định danh."
  type = map(object({
    subnet_id     = string
    instance_type = string
  }))
}

variable "ami_id" {
  description = "AMI ID dùng cho các máy chủ."
  type        = string
}

resource "aws_instance" "app" {
  for_each      = var.instances
  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.key
  }
}
```

File biến có thể cung cấp:

```hcl
instances = {
  api = {
    subnet_id     = "subnet-0123api"
    instance_type = "t3.small"
  }
  worker = {
    subnet_id     = "subnet-0456worker"
    instance_type = "t3.medium"
  }
}
```

Terraform tạo hai địa chỉ:

```text
aws_instance.app["api"]
aws_instance.app["worker"]
```

Trong instance `api`, `each.key` là chuỗi `"api"`, còn `each.value` là object có `subnet_id` và `instance_type`. Trong instance `worker`, key là `"worker"` và value là object tương ứng. Khi thêm một key mới, Terraform tạo instance mới tại địa chỉ key đó; khi xóa một key, Terraform dự kiến xóa instance tương ứng.

Key map nên là định danh có ý nghĩa và ổn định, chẳng hạn `api`, `worker`, `monitoring`. Tránh dùng một giá trị có thể thay đổi thường xuyên làm key, vì đổi key tương đương đổi địa chỉ instance trong state.

## Hiểu `each.key` và `each.value` với set

`for_each` cũng có thể nhận một set các string. Với set, mỗi phần tử đồng thời là key và value:

```hcl
variable "enabled_services" {
  description = "Tên các dịch vụ cần tạo cấu hình."
  type        = set(string)
  default     = ["api", "worker", "scheduler"]
}

resource "example_service_config" "service" {
  for_each = var.enabled_services

  service_name = each.key
  label        = each.value
}
```

Trong ví dụ này, khi `each.key` là `"api"` thì `each.value` cũng là `"api"`. Tương tự, `worker` và `scheduler` là key và value của chính phần tử đó. Địa chỉ instance có dạng `example_service_config.service["api"]`.

Set chỉ lưu các phần tử duy nhất, vì vậy các giá trị trùng nhau bị loại bỏ. Set không biểu diễn thứ tự có ý nghĩa; hãy dùng key để nhận diện instance thay vì dựa vào vị trí. `example_service_config` là loại resource minh họa, cần thay bằng resource thật trong cấu hình của bạn.

## So sánh trực tiếp ba biểu thức

| Biểu thức | Xuất hiện khi | Giá trị nhận được | Ví dụ |
|---|---|---|---|
| `count.index` | Block dùng `count` | Số nguyên vị trí của instance, bắt đầu từ 0 | `1` cho instance thứ hai |
| `each.key` | Block dùng `for_each` | Key map hoặc chính phần tử string của set | `"api"` |
| `each.value` | Block dùng `for_each` | Value map hoặc chính phần tử string của set | `{ subnet_id = "...", instance_type = "t3.small" }` hoặc `"api"` |

Hãy tự hỏi: “Tôi cần biết instance đang ở vị trí nào, hay cần biết instance đại diện cho đối tượng nào?”. Nếu câu trả lời là vị trí trong một dãy đồng nhất, `count.index` thường phù hợp. Nếu câu trả lời là một tên hoặc key có ý nghĩa, `each.key` và `each.value` thường phù hợp hơn.

## Chọn count hay for_each?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tạo một số lượng bản sao đồng nhất và không cần danh tính riêng | `count` | Cấu hình ngắn, số lượng là thông tin chính |
| Bật hoặc tắt một resource tùy chọn | `count = condition ? 1 : 0` | Điều kiện trực tiếp tạo một hoặc zero instance |
| Mỗi resource có tên, cấu hình hoặc thuộc tính riêng | `for_each` với map | Key mô tả danh tính; value chứa cấu hình |
| Tạo resource cho từng tên duy nhất | `for_each` với set(string) | Từng phần tử là key ổn định và không trùng |
| Danh sách có thể thay đổi thứ tự hoặc xóa phần tử giữa danh sách | Thường chọn `for_each` | Địa chỉ dựa trên key thay vì vị trí list |

Không có quy tắc rằng mọi resource đều phải dùng `for_each`. Với một tập hợp thật sự đồng nhất, số lượng ổn định và không cần ánh xạ theo tên, `count` là cách diễn đạt đơn giản. Ngược lại, khi từng phần tử có danh tính riêng, `for_each` làm rõ ý nghĩa và giảm tác động của việc chèn hoặc xóa phần tử ở giữa.

## Điều kiện đầu vào phải được biết khi plan

Terraform cần biết số lượng instance và key của `for_each` trước khi thực hiện các thao tác tạo tài nguyên. Vì vậy:

- Giá trị `count` phải là số nguyên không âm có thể xác định tại thời điểm plan.
- Map hoặc set dùng cho `for_each` phải có key/phần tử xác định tại thời điểm plan.
- Không thể dùng một ID chỉ được provider trả về sau khi apply làm key chưa biết của `for_each` trong cùng kế hoạch.
- Giá trị `each.value` có thể chứa thuộc tính chưa biết trước apply trong một số trường hợp, miễn là tập key định danh đã biết.

Ví dụ, Terraform có thể tạo resource từ map có key cố định nhưng value lấy từ output của resource khác. Ngược lại, nếu chính key được tạo ngẫu nhiên sau apply, Terraform không thể biết trước cần tạo những instance nào.

Nếu gặp lỗi yêu cầu giá trị phải biết trước, hãy xác định phần nào đang chưa biết: số lượng, key hay chỉ một thuộc tính của value. Có thể tách quy trình thành hai lần apply có kiểm soát, hoặc thiết kế key từ input đã biết trước thay vì dùng ID sinh ra trong cùng lượt triển khai.

## Truy cập output và địa chỉ instance

Khi resource dùng `count`, tham chiếu tới toàn bộ collection có thể dùng splat:

```hcl
output "instance_ids_by_count" {
  value = aws_instance.app[*].id
}
```

Khi resource dùng `for_each`, kết quả là map theo key. Có thể truy cập một instance cụ thể hoặc tạo danh sách từ các giá trị:

```hcl
output "api_instance_id" {
  value = aws_instance.app["api"].id
}

output "instance_ids_by_name" {
  value = {
    for name, instance in aws_instance.app : name => instance.id
  }
}
```

Địa chỉ resource là một phần quan trọng của state. Với `count`, địa chỉ có chỉ mục số như `aws_instance.app[0]`; với `for_each`, địa chỉ có key như `aws_instance.app["api"]`. Khi xem state, dùng đúng địa chỉ để tránh nhầm lẫn giữa các instance.

## Chuyển từ count sang for_each

Nếu một resource đã được quản lý bằng `count` và bạn muốn chuyển sang `for_each`, hãy lập bản đồ rõ ràng từ chỉ mục cũ sang key mới. Nếu không, Terraform có thể xem các địa chỉ mới là resource mới và đề xuất xóa các địa chỉ cũ.

Giả sử trước đây có:

```hcl
resource "aws_instance" "app" {
  count = length(var.instance_names)
  # Các thuộc tính khác...
}
```

Bạn chuyển sang map với key có ý nghĩa:

```hcl
resource "aws_instance" "app" {
  for_each = var.instances
  # Các thuộc tính khác lấy từ each.value...
}
```

Nếu instance cũ ở `aws_instance.app[0]` chính là instance mới có key `api`, có thể khai báo `moved` block:

```hcl
moved {
  from = aws_instance.app[0]
  to   = aws_instance.app["api"]
}
```

Thêm một `moved` block cho từng địa chỉ cần ánh xạ. Trước khi apply, kiểm tra plan để xác nhận Terraform nhận diện các địa chỉ đã di chuyển thay vì tạo mới hoặc xóa instance. Với thao tác chuyển state bằng CLI, `terraform state mv` cũng có thể đổi địa chỉ, nhưng cần thực hiện theo quy trình có backup và khóa thay đổi phù hợp.

Không tự suy ra key mới từ thứ tự list nếu dữ liệu đã bị thay đổi hoặc không còn biết chắc instance nào tương ứng. Hãy đối chiếu state, ID thật và danh tính nghiệp vụ trước khi tạo mapping.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `count.index` không được nhận diện | Block đang dùng `for_each` hoặc không khai báo `count` | Dùng `each.key`/`each.value` trong `for_each`, hoặc khai báo `count` đúng mục đích |
| `each.value` không được nhận diện | Block không dùng `for_each` | Kiểm tra meta-argument của block; `each` chỉ có trong block dùng `for_each` |
| `for_each` nhận list và báo kiểu không hợp lệ | `for_each` yêu cầu map hoặc set(string) | Chuyển list tên duy nhất thành `toset(...)` hoặc tạo map có key rõ ràng |
| Thay đổi thứ tự list làm resource bị đổi | Địa chỉ `count` gắn với index | Dùng `for_each` nếu phần tử có danh tính riêng và kiểm tra kế hoạch chuyển địa chỉ |
| Key `for_each` bị thay đổi | Terraform xem key mới là instance mới và key cũ bị xóa | Duy trì key ổn định hoặc khai báo `moved` block cho việc đổi địa chỉ có chủ đích |
| `for_each` hoặc `count` chưa biết ở plan time | Số lượng hoặc tập key phụ thuộc vào giá trị chỉ có sau apply | Dùng input/key xác định trước hoặc chia quy trình thành các giai đoạn |
| Set làm thứ tự output thay đổi | Set không biểu diễn thứ tự ổn định | Không dựa vào index; sắp xếp khi cần danh sách có thứ tự |

## Bài tự kiểm tra

1. `count.index` bắt đầu từ số nào và đại diện cho điều gì?
2. Khi `for_each` nhận map, `each.key` và `each.value` lần lượt chứa dữ liệu nào?
3. Khi `for_each` nhận set(string), vì sao `each.key` bằng `each.value`?
4. Điều gì có thể xảy ra khi xóa một phần tử ở giữa list đang được dùng với `count`?
5. Vì sao map với key ổn định thường phù hợp hơn list khi từng resource có danh tính riêng?
6. Những thông tin nào phải được biết tại thời điểm plan để Terraform dùng `count` hoặc `for_each`?
7. Cần làm gì khi chuyển địa chỉ từ `aws_instance.app[0]` sang `aws_instance.app["api"]`?

Bạn hoàn thành bài khi có thể đọc một block Terraform và xác định đúng biến lặp, dự đoán địa chỉ từng instance, giải thích tác động khi dữ liệu đầu vào thay đổi và chọn được meta-argument phù hợp với vòng đời tài nguyên.

Trong các module Terraform, hãy ưu tiên key phản ánh danh tính nghiệp vụ khi tài nguyên có tên hoặc cấu hình riêng. Dùng `count.index` khi thứ tự và số lượng thực sự là mô hình mong muốn. Trước khi apply thay đổi tập hợp, hãy review địa chỉ resource và kế hoạch tạo, cập nhật, thay thế hoặc xóa để tránh thay đổi ngoài dự kiến.
