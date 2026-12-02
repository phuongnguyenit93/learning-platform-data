# Thiết kế khóa for_each ổn định và tránh dùng dữ liệu chưa biết

## 1. Vì sao khóa for_each quan trọng?

Terraform có thể tạo nhiều instance của cùng một resource hoặc module bằng hai meta-argument phổ biến là `count` và `for_each`. Với `for_each`, mỗi instance được nhận diện bằng một khóa. Khóa đó trở thành một phần của địa chỉ resource trong state, ví dụ:

```text
aws_instance.app["api"]
aws_instance.app["worker"]
module.network["production"]
```

Khóa không chỉ giúp truy cập một instance trong expression. Nó còn xác định danh tính mà Terraform dùng để đối chiếu cấu hình với state ở các lần plan tiếp theo. Nếu khóa thay đổi, Terraform có thể xem instance cũ đã bị loại bỏ và một instance mới cần được tạo.

Vì vậy, khóa của `for_each` cần có hai đặc tính:

- **Ổn định:** giữ nguyên khi thứ tự danh sách hoặc các thuộc tính không liên quan thay đổi.
- **Biết được tại thời điểm plan:** Terraform phải xác định được tập khóa trước khi bắt đầu các thao tác tạo tài nguyên từ xa.

Một giá trị có thể chỉ xuất hiện sau `apply`, chẳng hạn ID do cloud provider cấp. Giá trị đó có thể dùng làm argument hoặc dữ liệu của resource khác, nhưng không thể làm khóa `for_each` nếu Terraform chưa biết nó trong giai đoạn plan.

Bài học này giải thích cách chọn khóa ổn định, cách tách khóa đã biết khỏi các giá trị có thể unknown, và cách tránh những lỗi thường gặp khi dùng `for_each` trong cấu hình Terraform.

## 2. for_each tạo danh tính instance như thế nào?

Với resource hoặc module, `for_each` nhận một map hoặc một set gồm các chuỗi. Terraform tạo một instance cho mỗi khóa của map hoặc cho mỗi phần tử của set.

Ví dụ với map:

```hcl
variable "services" {
  type = map(object({
    instance_type = string
    port          = number
  }))
}

resource "aws_instance" "service" {
  for_each = var.services

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Nếu `var.services` có hai khóa `api` và `worker`, Terraform tạo hai instance:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Trong body của resource:

- `each.key` là khóa của instance hiện tại.
- `each.value` là giá trị tương ứng với khóa đó.

Với set chuỗi, mỗi phần tử vừa là khóa vừa là giá trị:

```hcl
variable "environments" {
  type = set(string)
}

resource "aws_s3_bucket" "logs" {
  for_each = var.environments

  bucket = "company-${each.key}-logs"
}
```

Nếu set có các phần tử `dev`, `test`, `prod`, địa chỉ resource tương ứng dùng chính các chuỗi đó làm khóa.

Điểm quan trọng là Terraform quản lý mỗi instance dựa trên khóa, không dựa vào vị trí của nó trong một danh sách. Đây là lý do `for_each` thường phù hợp khi mỗi đối tượng có một tên hoặc định danh ổn định.

## 3. Quy tắc biết trước khóa tại thời điểm plan

Terraform cần biết các khóa của `for_each` trước khi thực hiện các thao tác thay đổi hạ tầng. Với map, các khóa phải xác định được trong plan. Với set chuỗi, tất cả phần tử dùng làm khóa cũng phải biết được trong plan.

Ví dụ sau không hợp lệ nếu ID của VPC chỉ được tạo trong cùng lần apply:

```hcl
resource "aws_vpc" "network" {
  cidr_block = "10.80.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = toset([
    aws_vpc.network.id
  ])

  vpc_id     = each.key
  cidr_block = "10.80.1.0/24"
}
```

`aws_vpc.network.id` thường là giá trị unknown trong plan đầu tiên. Vì nó được dùng làm phần tử của set, Terraform không thể xác định địa chỉ instance của subnet trước khi apply. Terraform sẽ báo lỗi vì không biết tập khóa cần tạo.

Cách sửa là dùng một khóa cấu hình ổn định đã biết trước, rồi đặt ID chưa biết vào giá trị của map:

```hcl
locals {
  private_subnets = {
    private_a = {
      cidr_block = "10.80.1.0/24"
      vpc_id     = aws_vpc.network.id
    }
  }
}

resource "aws_subnet" "private" {
  for_each = local.private_subnets

  vpc_id     = each.value.vpc_id
  cidr_block = each.value.cidr_block
}
```

Khóa `private_a` đã biết từ cấu hình nên Terraform có thể xác định địa chỉ `aws_subnet.private["private_a"]`. Thuộc tính `vpc_id` bên trong giá trị map có thể unknown cho đến khi VPC được tạo. Terraform vẫn có thể lập kế hoạch vì danh tính instance đã rõ ràng.

Đây là nguyên tắc quan trọng: **khóa phải biết trước, còn giá trị của map có thể chứa thuộc tính chưa biết**. Hãy tách định danh khỏi kết quả được tạo trong lúc apply.

## 4. Chọn khóa từ dữ liệu cấu hình ổn định

Một khóa tốt thường là định danh logic do nhóm kiểm soát, chẳng hạn tên dịch vụ, tên subnet, mã môi trường hoặc tên thành phần. Khóa nên phản ánh danh tính mà nhóm muốn duy trì qua các lần triển khai.

Ví dụ:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
  }))
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.zone

  tags = {
    Name = each.key
  }
}
```

Giá trị đầu vào:

```hcl
subnets = {
  public_a = {
    cidr_block = "10.90.1.0/24"
    zone       = "ap-southeast-1a"
  }
  private_a = {
    cidr_block = "10.90.2.0/24"
    zone       = "ap-southeast-1a"
  }
}
```

Các khóa `public_a` và `private_a` được chọn theo vai trò logic của subnet. Nếu sau này thêm một subnet khác, các instance cũ vẫn giữ nguyên địa chỉ.

Nên ưu tiên khóa có các đặc điểm:

- Dễ hiểu với người vận hành.
- Duy nhất trong phạm vi resource hoặc module.
- Được biết trước khi apply.
- Không phụ thuộc vào thuộc tính do provider tạo ra.
- Không thay đổi chỉ vì thứ tự input hoặc một thuộc tính mô tả được cập nhật.

Không nhất thiết phải dùng tên hiển thị làm khóa nếu tên đó thường xuyên thay đổi. Có thể dùng mã định danh logic riêng, còn tên hiển thị được truyền trong `each.value`.

## 5. Tránh dùng chỉ số list làm khóa

List có thứ tự và có thể chứa phần tử trùng lặp. Nếu biến list thành map bằng chỉ số, danh tính instance sẽ phụ thuộc vào vị trí phần tử.

Ví dụ:

```hcl
variable "service_names" {
  type = list(string)
}

locals {
  services_by_index = {
    for index, name in var.service_names :
    tostring(index) => name
  }
}

resource "aws_instance" "service" {
  for_each = local.services_by_index

  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = each.value
  }
}
```

Với list:

```hcl
service_names = ["api", "worker", "scheduler"]
```

Terraform tạo các địa chỉ dùng khóa `"0"`, `"1"`, `"2"`. Nếu chèn một phần tử mới ở đầu list, các phần tử phía sau đổi chỉ số. Terraform có thể hiểu rằng các địa chỉ cũ nay đại diện cho nội dung khác và đề xuất thay thế hoặc cập nhật nhiều instance.

Với các đối tượng có danh tính riêng, nên dùng một thuộc tính định danh ổn định để tạo map:

```hcl
locals {
  services_by_name = {
    for service in var.services :
    service.name => service
  }
}
```

Khi đó, thêm một phần tử vào đầu hay cuối list không làm thay đổi khóa của các dịch vụ hiện có, miễn là `service.name` giữ nguyên và duy nhất.

Nếu thứ tự thực sự là danh tính của từng phần tử, chẳng hạn một danh sách bước xử lý có vị trí cố định, `count` có thể phù hợp hơn. Nhưng với tài nguyên hạ tầng tồn tại lâu dài, cần cân nhắc rủi ro khi chèn, xóa hoặc sắp xếp lại list.

## 6. Dùng set khi chỉ cần các giá trị duy nhất

Nếu input chỉ là danh sách tên cần tạo và không cần giữ thứ tự, có thể chuyển list thành set bằng `toset`:

```hcl
variable "environments" {
  type = list(string)
}

resource "aws_s3_bucket" "audit" {
  for_each = toset(var.environments)

  bucket = "audit-${each.key}"
}
```

Ví dụ đầu vào:

```hcl
environments = ["dev", "test", "prod"]
```

Set loại bỏ phần tử trùng lặp và không bảo đảm thứ tự. Các khóa là chính các chuỗi môi trường. Nếu đầu vào có hai giá trị giống nhau, set chỉ giữ một phần tử.

Chỉ dùng cách này khi chuỗi đầu vào vừa là giá trị cần sử dụng vừa là định danh ổn định. Nếu mỗi phần tử còn có nhiều thuộc tính như CIDR, zone, kích thước máy hoặc tags, map thường biểu đạt dữ liệu rõ ràng hơn.

Không nên dùng set để giả vờ tạo khóa ổn định từ những giá trị vốn thay đổi theo môi trường. Ví dụ, tên hiển thị do người dùng tự do nhập có thể không phải định danh tốt nếu nhóm thường xuyên đổi tên.

## 7. Chuyển list object thành map bằng khóa tự nhiên

Nhiều module nhận dữ liệu dạng list object vì thuận tiện cho file YAML/JSON hoặc giao diện đầu vào. Có thể chuyển list đó thành map bằng một thuộc tính định danh.

```hcl
variable "applications" {
  type = list(object({
    name          = string
    instance_type = string
    port          = number
  }))
}

locals {
  applications_by_name = {
    for app in var.applications :
    app.name => app
  }
}

resource "aws_instance" "application" {
  for_each = local.applications_by_name

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Ở đây, `name` trở thành khóa của mỗi instance; các thuộc tính còn lại được giữ trong `each.value`. Thứ tự của list đầu vào không còn ảnh hưởng đến địa chỉ resource.

Cách chuyển đổi này yêu cầu `name` duy nhất. Nếu có hai phần tử cùng tên, object comprehension sẽ báo lỗi do khóa trùng. Không nên dùng grouping mode `...` để che lỗi trùng khóa khi mục tiêu là tạo từng resource riêng biệt; grouping sẽ gom nhiều phần tử thành một giá trị theo khóa và làm mất tính duy nhất của danh tính mong muốn.

### Kiểm tra khóa trùng lặp

Có thể kiểm tra tính duy nhất ngay tại input variable:

```hcl
variable "applications" {
  type = list(object({
    name          = string
    instance_type = string
    port          = number
  }))

  validation {
    condition = length(var.applications) == length(distinct([
      for app in var.applications : app.name
    ]))
    error_message = "Mỗi application phải có name duy nhất."
  }
}
```

Validation này so sánh số phần tử ban đầu với số tên duy nhất. Nếu có tên trùng, Terraform báo lỗi đầu vào trước khi dùng dữ liệu để tạo các instance.

Nếu tên có thể chứa khoảng trắng hoặc khác biệt chữ hoa/thường, hãy quyết định quy tắc chuẩn hóa và áp dụng nhất quán. Tuy nhiên, việc chuẩn hóa cũng có thể khiến hai tên khác nhau trở thành cùng một khóa; cần kiểm tra uniqueness sau khi chuẩn hóa.

## 8. Tách khóa đã biết khỏi giá trị unknown

Một map dùng cho `for_each` có thể chứa các giá trị chưa biết nếu khóa đã xác định. Đây là cách quan trọng để kết nối các module và resource được tạo trong cùng một lần apply.

Ví dụ, module mạng xuất VPC ID chưa biết trước; module ứng dụng nhận map các subnet với khóa cấu hình ổn định:

```hcl
locals {
  application_subnets = {
    api = {
      vpc_id     = module.network.vpc_id
      cidr_block = "10.100.1.0/24"
    }
    worker = {
      vpc_id     = module.network.vpc_id
      cidr_block = "10.100.2.0/24"
    }
  }
}

resource "aws_subnet" "application" {
  for_each = local.application_subnets

  vpc_id     = each.value.vpc_id
  cidr_block = each.value.cidr_block
}
```

Các khóa `api` và `worker` là literal đã biết trong cấu hình. Giá trị `module.network.vpc_id` có thể unknown trong plan, nhưng nó nằm trong value của map chứ không phải khóa.

Terraform có thể tạo địa chỉ:

```text
aws_subnet.application["api"]
aws_subnet.application["worker"]
```

và chờ VPC ID được tạo trước khi gọi provider để tạo subnet.

Ngược lại, nếu dùng VPC ID làm khóa:

```hcl
for_each = {
  (module.network.vpc_id) = {
    cidr_block = "10.100.1.0/24"
  }
}
```

Terraform không thể xác định khóa nếu VPC ID chưa biết trong plan. Chuyển một giá trị unknown sang map key không làm nó trở nên known.

## 9. Lọc phần tử mà không làm khóa trở nên unknown

For expression thường được dùng để lọc map trước khi truyền vào `for_each`:

```hcl
variable "services" {
  type = map(object({
    enabled       = bool
    instance_type = string
  }))
}

resource "aws_instance" "service" {
  for_each = {
    for name, service in var.services :
    name => service
    if service.enabled
  }

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
```

Nếu `enabled` là dữ liệu đầu vào đã biết tại thời điểm plan, Terraform xác định được những khóa nào được giữ lại. Các khóa map đầu ra vẫn là tên dịch vụ.

Nếu điều kiện lọc phụ thuộc vào một thuộc tính unknown, Terraform có thể không biết tập khóa cuối cùng:

```hcl
# Ví dụ ý tưởng: không phù hợp nếu enabled được tính từ
# một giá trị chỉ có sau khi apply.
for_each = {
  for name, service in local.services :
  name => service
  if service.created_id != null
}
```

Khi `created_id` chưa biết, Terraform không thể quyết định phần tử có được giữ lại hay không. Hãy dùng thuộc tính cấu hình đã biết để quyết định instance nào tồn tại; giữ các giá trị do provider tạo trong phần value.

Một nguyên tắc hữu ích: **điều kiện lọc quyết định danh tính cũng phải được tính từ dữ liệu đã biết trong plan**.

## 10. Tránh dùng function không thuần để tạo khóa

Một số function như `uuid`, `timestamp` và `bcrypt` được Terraform xem là impure trong ngữ cảnh expression và có thể được trì hoãn đánh giá. Không nên dùng chúng để tạo khóa `for_each`.

Ví dụ không phù hợp:

```hcl
resource "aws_instance" "worker" {
  for_each = toset([
    uuid(),
    uuid()
  ])

  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Khóa cần ổn định và xác định trước plan. Một giá trị được tạo mới theo lần đánh giá không phải định danh phù hợp cho instance hạ tầng.

Nếu cần ID ngẫu nhiên, hãy dùng một resource hoặc cơ chế sinh giá trị được quản lý riêng, nhưng không lấy giá trị chỉ biết sau apply làm khóa cho một resource khác trong cùng graph. Thay vào đó, tạo khóa logic cố định từ cấu hình và truyền ID ngẫu nhiên qua value hoặc argument.

Ví dụ:

```hcl
variable "workers" {
  type = map(object({
    instance_type = string
  }))
}

resource "random_id" "suffix" {
  for_each    = var.workers
  byte_length = 4
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = "worker-${each.key}-${random_id.suffix[each.key].hex}"
  }
}
```

Khóa của cả hai resource là tên worker đã biết trong `var.workers`. Giá trị suffix ngẫu nhiên được dùng trong tag sau khi resource random tạo ra. Quan hệ giữa các resource được Terraform suy ra qua tham chiếu cùng khóa.

## 11. Không dùng dữ liệu sensitive làm khóa

Khóa của `for_each` xuất hiện trong địa chỉ resource và có thể được hiển thị trong plan, log hoặc thông báo lỗi. Vì vậy, Terraform không cho phép dùng giá trị sensitive làm tập khóa `for_each`.

Ví dụ không phù hợp:

```hcl
variable "account_tokens" {
  type      = map(string)
  sensitive = true
}

resource "example_token_consumer" "this" {
  for_each = var.account_tokens
  token    = each.value
}
```

Trong tình huống này, map vừa chứa khóa vừa chứa dữ liệu nhạy cảm và toàn bộ giá trị được đánh dấu sensitive. Không nên để secret trở thành một phần địa chỉ instance.

Nếu khóa logic không nhạy cảm nhưng object chứa secret được đánh dấu sensitive, có thể tách tập khóa bằng `keys` và dùng `nonsensitive` có chủ đích khi phù hợp với dữ liệu thực tế:

```hcl
variable "service_credentials" {
  type      = map(string)
  sensitive = true
}

locals {
  service_names = toset(nonsensitive(keys(var.service_credentials)))
}

resource "example_service" "this" {
  for_each = local.service_names

  credential = var.service_credentials[each.key]
}
```

Ví dụ giả định tên dịch vụ không phải bí mật còn giá trị credential là bí mật. Việc dùng `nonsensitive` chỉ an toàn khi người thiết kế xác nhận các khóa thực sự không chứa thông tin nhạy cảm. Không được bỏ nhãn sensitive chỉ để vượt qua giới hạn của `for_each`.

## 12. count và for_each: chọn theo danh tính

`count` tạo instance được nhận diện bằng chỉ số số nguyên, còn `for_each` tạo instance được nhận diện bằng khóa map hoặc phần tử set.

| Tiêu chí | count | for_each |
|---|---|---|
| Đầu vào | Số nguyên đã biết trong plan | Map hoặc set chuỗi với khóa/phần tử đã biết |
| Danh tính instance | `count.index` | `each.key` |
| Truy cập dữ liệu instance | Thường theo vị trí | Theo khóa |
| Phù hợp | Nhiều instance tương đương, danh tính theo số lượng | Đối tượng có tên hoặc khóa ổn định |
| Rủi ro khi sắp xếp lại list | Có thể đổi ý nghĩa chỉ số | Không ảnh hưởng nếu khóa giữ nguyên |
| Dữ liệu mỗi instance | Thường lấy từ list theo index | Lấy từ `each.value` |

Ví dụ `count`:

```hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "worker-${count.index}"
  }
}
```

Ví dụ `for_each`:

```hcl
resource "aws_instance" "worker" {
  for_each      = var.workers
  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Dùng `count` khi số lượng là điều quan trọng và các instance có thể xem là tương đương theo vị trí. Dùng `for_each` khi mỗi đối tượng có định danh riêng cần giữ ổn định qua các lần thay đổi cấu hình.

Không nên chọn `for_each` chỉ vì nó mới hơn hoặc linh hoạt hơn. Chọn theo mô hình danh tính của tài nguyên.

## 13. Thay đổi khóa và tác động đến state

Giả sử cấu hình ban đầu:

```hcl
variable "services" {
  type = map(string)

  default = {
    api    = "t3.small"
    worker = "t3.micro"
  }
}

resource "aws_instance" "service" {
  for_each      = var.services
  ami           = var.ami_id
  instance_type = each.value
}
```

Terraform quản lý hai địa chỉ:

```text
aws_instance.service["api"]
aws_instance.service["worker"]
```

Nếu đổi khóa `worker` thành `background-worker`, Terraform có thể xem địa chỉ cũ bị xóa và địa chỉ mới được tạo. Nếu chỉ đổi tên logic mà muốn giữ nguyên đối tượng đang tồn tại, cần thông báo cho Terraform rằng địa chỉ đã di chuyển.

Với Terraform hỗ trợ `moved` block, có thể khai báo:

```hcl
moved {
  from = aws_instance.service["worker"]
  to   = aws_instance.service["background-worker"]
}
```

Sau khi thêm `moved` block, chạy plan và xác nhận Terraform nhận diện thao tác di chuyển địa chỉ state thay vì đề xuất hủy và tạo mới tài nguyên. Chỉ giữ `moved` block theo chính sách tương thích và lịch sử migration của module.

Nếu migration cần thực hiện bằng lệnh, `terraform state mv` cũng có thể di chuyển địa chỉ trong state. Đây là thao tác cần kiểm soát, phải xác minh workspace/backend đúng và nên sao lưu state trước khi thực hiện. Không đổi khóa tùy tiện rồi apply khi chưa hiểu tác động.

## 14. Thiết kế khóa ổn định cho module dùng chung

Khi xây dựng module tái sử dụng, nên coi khóa `for_each` là một phần của giao diện mà người dùng module cần hiểu. Một số nguyên tắc thiết kế:

- Dùng map làm input khi mỗi phần tử có định danh và nhiều thuộc tính.
- Ghi rõ trong description rằng map key được dùng làm instance key.
- Định nghĩa quy tắc tên: chữ thường, dấu gạch ngang hoặc gạch dưới, giới hạn độ dài nếu nền tảng yêu cầu.
- Tránh dùng giá trị được sinh từ provider làm khóa.
- Tránh dùng secret hoặc thông tin nhận dạng nhạy cảm làm khóa.
- Giữ khóa ổn định khi đổi tags, CIDR hoặc cấu hình không làm thay đổi danh tính logic.
- Kiểm tra khóa trùng khi chuyển list object thành map.
- Nếu cần đổi khóa, chuẩn bị migration state bằng `moved` block hoặc quy trình state phù hợp.

Ví dụ input variable có description rõ ràng:

```hcl
variable "instances" {
  description = "Map instance theo khóa định danh ổn định; mỗi key trở thành instance key trong state."

  type = map(object({
    ami_id        = string
    instance_type = string
    subnet_id     = string
  }))
}
```

Trong ví dụ này, map key nên là tên logic như `api`, `batch` hoặc `reporting`. Các ID do provider tạo hoặc lấy từ module khác nằm trong value.

## 15. Kiểm tra for_each trước khi apply

Khi thêm hoặc thay đổi `for_each`, nên kiểm tra:

1. Biểu thức có trả về map hoặc set chuỗi không?
2. Tất cả map key hoặc set member có biết được trong plan không?
3. Khóa có duy nhất và không chứa dữ liệu sensitive không?
4. Khóa có ổn định khi list được sắp xếp lại hoặc thêm phần tử không?
5. Giá trị unknown có nằm trong value thay vì key không?
6. Điều kiện lọc có phụ thuộc vào giá trị đã biết trong plan không?
7. Việc đổi khóa có làm thay đổi địa chỉ state hiện tại không?

Có thể dùng các lệnh:

```bash
terraform fmt -recursive
terraform validate
terraform plan
```

Đọc phần kế hoạch để xem instance nào được tạo, cập nhật, xóa hoặc thay thế. Đặc biệt kiểm tra địa chỉ dạng `resource.name["key"]`; nếu nhiều khóa cũ biến mất và nhiều khóa mới xuất hiện sau một thay đổi nhỏ, hãy kiểm tra xem danh tính có vô tình phụ thuộc vào index hoặc giá trị không ổn định hay không.

Khi cần xem biểu thức trả về gì, có thể dùng `terraform console` trong thư mục module đã khởi tạo. Ví dụ:

```hcl
{
  for app in [
    { name = "api", enabled = true },
    { name = "worker", enabled = false }
  ] :
  app.name => app
  if app.enabled
}
```

Console giúp kiểm tra map kết quả và tập khóa. Nó không thay thế plan, vì plan còn đánh giá state, provider và các giá trị unknown.

## 16. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| `for_each` không xác định được khóa | Key phụ thuộc ID chỉ có sau apply | Dùng khóa logic đã biết; chuyển ID sang value |
| Instance bị thay thế sau khi reorder list | Khóa được tạo từ index | Dùng map key theo định danh tự nhiên |
| Lỗi trùng khóa | Hai phần tử tạo cùng map key | Xác thực uniqueness hoặc sửa dữ liệu đầu vào |
| Lỗi vì sensitive | Biểu thức `for_each` chứa dữ liệu sensitive | Tách khóa không nhạy cảm khỏi secret |
| Lỗi do function impure | Khóa dùng `uuid`, `timestamp` hoặc function bị trì hoãn | Cấp khóa ổn định từ cấu hình |
| Lọc map không xác định được tập khóa | Điều kiện `if` phụ thuộc giá trị unknown | Dùng điều kiện từ input đã biết trong plan |
| Nhiều thay đổi state sau khi đổi key | Khóa logic bị đổi tên | Dùng `moved` block hoặc migration state có kiểm soát |

## 17. Ghi nhớ

`for_each` tạo instance theo khóa map hoặc phần tử set. Những khóa này quyết định địa chỉ resource trong state, vì vậy cần ổn định và biết được tại thời điểm plan. Với map, các giá trị bên trong có thể chứa thuộc tính unknown; hãy giữ ID do provider tạo, output từ module hoặc dữ liệu chỉ biết sau apply ở phần value.

Ưu tiên map key theo tên logic hoặc định danh do cấu hình kiểm soát. Tránh lấy chỉ số list, ID được tạo trong cùng lần apply, giá trị sensitive hoặc function impure làm khóa. Nếu phải đổi khóa của instance đang tồn tại, hãy lập kế hoạch migration state và review plan trước khi apply. Cách thiết kế này giúp Terraform duy trì đúng danh tính tài nguyên khi cấu hình thay đổi và giảm các thao tác tạo/xóa ngoài dự kiến.
