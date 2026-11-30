# Đánh giá ảnh hưởng của thay đổi thứ tự danh sách tới địa chỉ tài nguyên

## 1. Vì sao thứ tự danh sách có thể ảnh hưởng đến tài nguyên?

Terraform cần một địa chỉ ổn định để nhận diện từng resource instance trong state. Địa chỉ này giúp Terraform biết một đối tượng đã được tạo từ lần triển khai trước tương ứng với khai báo nào trong cấu hình hiện tại. Khi địa chỉ hoặc dữ liệu gắn với địa chỉ thay đổi, kế hoạch có thể đề xuất cập nhật, thay thế hoặc xóa rồi tạo lại tài nguyên.

Với `count`, Terraform nhận diện từng instance bằng chỉ số trong danh sách instance: `[0]`, `[1]`, `[2]`... Nếu cấu hình lấy dữ liệu từ một list, chỉ số đó thường gắn với vị trí của phần tử. Khi chèn, xóa hoặc sắp xếp lại phần tử, một chỉ số có thể đại diện cho đối tượng khác so với lần triển khai trước. Terraform không tự hiểu rằng hai phần tử đã đổi chỗ nhưng vẫn là cùng một máy chủ theo ý nghĩa nghiệp vụ.

Với `for_each`, Terraform nhận diện instance bằng khóa của map hoặc phần tử của set. Nếu khóa ổn định, thay đổi thứ tự hiển thị của dữ liệu không làm thay đổi địa chỉ tài nguyên. Vì vậy, khi mỗi phần tử có danh tính riêng như `web`, `api`, `worker` hoặc `database`, `for_each` thường phù hợp hơn `count` kết hợp với một list có thể thay đổi thứ tự.

## 2. Địa chỉ resource instance trong Terraform

Địa chỉ của resource không có `count` hoặc `for_each` thường có dạng:

```text
aws_instance.web
```

Khi resource dùng `count`, mỗi instance có chỉ số:

```text
aws_instance.web[0]
aws_instance.web[1]
```

Khi resource dùng `for_each` với map hoặc set, mỗi instance có khóa:

```text
aws_instance.web["frontend"]
aws_instance.web["backend"]
```

Địa chỉ là một phần quan trọng trong state. Khi Terraform đánh giá cấu hình mới, nó đối chiếu địa chỉ và thuộc tính của instance với state để xác định cần làm gì. Đổi địa chỉ có thể khiến Terraform hiểu rằng instance cũ đã biến mất và một instance mới xuất hiện, trừ khi có chỉ dẫn di chuyển địa chỉ như `moved` block hoặc thao tác state migration phù hợp.

## 3. Dùng count với list: danh tính gắn với chỉ số

Giả sử module nhận danh sách máy chủ cần tạo:

```hcl
variable "servers" {
  type = list(object({
    name          = string
    instance_type = string
  }))
}

resource "aws_instance" "server" {
  count = length(var.servers)

  ami           = var.ami_id
  instance_type = var.servers[count.index].instance_type

  tags = {
    Name = var.servers[count.index].name
  }
}
```

Giá trị đầu vào ban đầu:

```hcl
servers = [
  {
    name          = "web"
    instance_type = "t3.small"
  },
  {
    name          = "worker"
    instance_type = "t3.medium"
  }
]
```

Terraform tạo hai địa chỉ:

| Địa chỉ | Phần tử được dùng |
| --- | --- |
| `aws_instance.server[0]` | `web` |
| `aws_instance.server[1]` | `worker` |

`count.index` là chỉ số của instance trong phạm vi resource. Instance `[0]` lấy phần tử đầu tiên; instance `[1]` lấy phần tử thứ hai. Chỉ số là danh tính mà Terraform dùng để đối chiếu state, không phải thuộc tính `name` trong dữ liệu.

## 4. Điều gì xảy ra khi đảo thứ tự list?

Giả sử list được đổi thành:

```hcl
servers = [
  {
    name          = "worker"
    instance_type = "t3.medium"
  },
  {
    name          = "web"
    instance_type = "t3.small"
  }
]
```

Các địa chỉ vẫn là `[0]` và `[1]`, nhưng dữ liệu tại mỗi địa chỉ đã đổi:

| Địa chỉ | Trước khi đảo | Sau khi đảo |
| --- | --- | --- |
| `aws_instance.server[0]` | `web`, `t3.small` | `worker`, `t3.medium` |
| `aws_instance.server[1]` | `worker`, `t3.medium` | `web`, `t3.small` |

Terraform không tự ghép lại theo thuộc tính `name`. Nó thấy cấu hình của instance `[0]` và `[1]` thay đổi. Kết quả thực tế phụ thuộc vào schema và hành vi của provider: một số thuộc tính có thể cập nhật tại chỗ, một số thuộc tính có thể buộc thay thế máy ảo. Với AWS EC2, thay đổi `instance_type` thường dẫn đến thay thế instance theo schema của AWS provider; thẻ Name có thể được cập nhật tại chỗ.

Vì vậy, đảo list có thể dẫn đến các thao tác thay đổi hoặc thay thế ngoài dự kiến dù số lượng máy chủ không đổi. Khi tài nguyên có ổ đĩa, địa chỉ IP, dữ liệu cục bộ hoặc phụ thuộc mạng, việc thay thế có thể gây gián đoạn hoặc làm phát sinh thêm chi phí.

## 5. Thêm hoặc xóa phần tử ở giữa list

Tác động của list không chỉ xảy ra khi đảo toàn bộ thứ tự. Giả sử list ban đầu có ba phần tử:

```hcl
servers = [
  { name = "web",    instance_type = "t3.small" },
  { name = "api",    instance_type = "t3.small" },
  { name = "worker", instance_type = "t3.medium" }
]
```

Địa chỉ tương ứng:

```text
aws_instance.server[0] -> web
aws_instance.server[1] -> api
aws_instance.server[2] -> worker
```

Nếu xóa phần tử `api` ở giữa, list còn `web` và `worker`. Terraform đối chiếu theo chỉ số:

| Địa chỉ | Trước khi xóa | Sau khi xóa |
| --- | --- | --- |
| `[0]` | `web` | `web` |
| `[1]` | `api` | `worker` |
| `[2]` | `worker` | Không còn |

Terraform có thể đề xuất cập nhật hoặc thay thế instance `[1]` do dữ liệu chuyển từ `api` sang `worker`, đồng thời hủy instance `[2]`. Nếu thuộc tính thay đổi buộc thay thế, một thay đổi nhỏ ở giữa list có thể tác động đến nhiều tài nguyên phía sau vị trí đó.

Khi thêm phần tử vào giữa, hiện tượng tương tự xảy ra: các phần tử sau vị trí chèn nhận chỉ số mới. Terraform có thể xem các địa chỉ cũ là những instance khác với cấu hình mới. Điều này khiến thao tác thêm một máy chủ có khả năng kéo theo thay đổi trên nhiều máy chủ hiện hữu.

## 6. count phù hợp trong trường hợp nào?

`count` phù hợp khi các instance gần như đồng nhất và danh tính riêng của từng phần tử không quan trọng. Ví dụ, tạo một số lượng worker giống nhau, không cần gắn một tên nghiệp vụ ổn định cho từng instance.

```hcl
variable "worker_count" {
  type    = number
  default = 3
}

resource "aws_instance" "worker" {
  count = var.worker_count

  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Role = "worker"
  }
}
```

Khi giảm `worker_count` từ 3 xuống 2, Terraform thường loại instance có chỉ số cao nhất `[2]`, giữ `[0]` và `[1]`. Đây là hành vi phù hợp nếu các instance có thể thay thế lẫn nhau và không gắn với danh tính cụ thể.

Nếu từng phần tử có thuộc tính riêng, được tham chiếu từ tài nguyên khác hoặc cần giữ nguyên danh tính qua các lần sắp xếp, hãy cân nhắc `for_each` với khóa ổn định.

## 7. Dùng for_each với map: danh tính gắn với khóa

`for_each` nhận map hoặc set(string). Với map, khóa trở thành một phần của địa chỉ instance; giá trị chứa dữ liệu cấu hình. Ví dụ:

```hcl
variable "servers" {
  type = map(object({
    instance_type = string
  }))
}

resource "aws_instance" "server" {
  for_each = var.servers

  ami           = var.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Giá trị đầu vào:

```hcl
servers = {
  web = {
    instance_type = "t3.small"
  }
  worker = {
    instance_type = "t3.medium"
  }
}
```

Địa chỉ resource:

```text
aws_instance.server["web"]
aws_instance.server["worker"]
```

Nếu đổi thứ tự các mục trong map nhưng giữ nguyên khóa `web` và `worker`, địa chỉ tài nguyên không đổi. Terraform vẫn nhận diện mỗi máy chủ theo khóa, dù cách trình bày các mục trong tệp đã khác.

Nếu thêm khóa `scheduler`, Terraform chỉ cần tạo instance mới cho `scheduler`. Nếu xóa khóa `worker`, Terraform sẽ hủy instance tương ứng với `worker`; các khóa còn lại không bị dịch chuyển chỉ số. Đây là ưu điểm quan trọng khi dữ liệu đại diện cho các đối tượng có danh tính riêng.

## 8. Dùng for_each với set(string)

Khi mỗi phần tử chỉ cần một chuỗi định danh, có thể dùng set:

```hcl
variable "bucket_names" {
  type = set(string)
}

resource "aws_s3_bucket" "logs" {
  for_each = var.bucket_names

  bucket = each.key
}
```

Ví dụ đầu vào:

```hcl
bucket_names = [
  "app-logs",
  "audit-logs",
  "metrics-logs"
]
```

Terraform tạo các địa chỉ theo từng giá trị:

```text
aws_s3_bucket.logs["app-logs"]
aws_s3_bucket.logs["audit-logs"]
aws_s3_bucket.logs["metrics-logs"]
```

Set không có thứ tự ổn định và loại bỏ giá trị trùng lặp. Điều này phù hợp khi thứ tự không mang ý nghĩa và mỗi giá trị chính là danh tính. Nếu cần lưu các thuộc tính khác nhau cho từng đối tượng, dùng map(object) thường phù hợp hơn.

Không thể truyền trực tiếp một list vào `for_each` của resource. Có thể chuyển list chuỗi sang set bằng `toset(var.names)` nếu chấp nhận loại bỏ trùng lặp và không cần thứ tự.

## 9. Chuyển list object thành map có khóa ổn định

Đôi khi dữ liệu nguồn tự nhiên là list object, nhưng resource cần danh tính ổn định. Có thể tạo map bằng biểu thức `for`, dùng một thuộc tính định danh như `name` làm khóa:

```hcl
variable "servers" {
  type = list(object({
    name          = string
    instance_type = string
    subnet_id     = string
  }))
}

locals {
  servers_by_name = {
    for server in var.servers : server.name => server
  }
}

resource "aws_instance" "server" {
  for_each = local.servers_by_name

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.key
  }
}
```

Địa chỉ instance sử dụng `server.name`, ví dụ `aws_instance.server["web"]`. Nếu list được sắp xếp lại nhưng tên không đổi, địa chỉ vẫn ổn định.

Khóa cần duy nhất và ổn định. Nếu hai phần tử có cùng `name`, biểu thức tạo map sẽ báo lỗi trùng khóa. Có thể thêm validation để kiểm tra tên không trùng:

```hcl
variable "servers" {
  type = list(object({
    name          = string
    instance_type = string
    subnet_id     = string
  }))

  validation {
    condition = length(var.servers) == length(toset([
      for server in var.servers : server.name
    ]))
    error_message = "Mỗi server phải có name duy nhất."
  }
}
```

Không nên dùng vị trí của phần tử làm khóa nếu mục tiêu là bảo toàn danh tính qua thay đổi thứ tự. Ví dụ `{ for index, server in var.servers : tostring(index) => server }` vẫn tạo danh tính dựa trên chỉ số và mang lại rủi ro tương tự `count`.

## 10. So sánh tác động của count và for_each

| Thay đổi đầu vào | `count` với list | `for_each` với map/set có khóa ổn định |
| --- | --- | --- |
| Đảo thứ tự phần tử | Giá trị gắn với các chỉ số có thể đổi, dẫn đến cập nhật hoặc thay thế instance | Địa chỉ không đổi nếu khóa/phần tử định danh giữ nguyên |
| Thêm phần tử ở cuối | Thêm instance có chỉ số mới ở cuối | Thêm instance cho khóa mới |
| Chèn phần tử vào giữa | Các phần tử phía sau có thể nhận chỉ số khác | Chỉ thêm instance có khóa mới |
| Xóa phần tử ở giữa | Các phần tử phía sau có thể dịch chỉ số | Chỉ xóa instance có khóa bị loại bỏ |
| Đổi thuộc tính nhưng giữ danh tính | Terraform đánh giá thay đổi tại địa chỉ chỉ số | Terraform đánh giá thay đổi tại địa chỉ khóa tương ứng |
| Đổi khóa map | Không áp dụng theo cách này | Địa chỉ cũ biến mất và địa chỉ mới xuất hiện, trừ khi có migration |

`for_each` không đảm bảo mọi thay đổi đều không gây thay thế. Nếu thuộc tính của resource thay đổi và provider yêu cầu thay thế, Terraform vẫn có thể tạo mới và hủy cũ. Lợi ích của khóa ổn định là Terraform biết đúng instance nào tương ứng với đối tượng nào, tránh nhầm lẫn chỉ vì vị trí phần tử thay đổi.

## 11. Thay đổi khóa for_each cũng làm thay đổi địa chỉ

Với `for_each`, thứ tự không quan trọng nhưng khóa lại rất quan trọng. Ví dụ địa chỉ cũ là:

```text
aws_instance.server["web"]
```

Nếu đổi khóa từ `web` thành `frontend`, Terraform thường xem đó là một instance cũ bị loại bỏ và một instance mới được thêm vào:

```text
aws_instance.server["frontend"]
```

Ngay cả khi giá trị cấu hình khác không đổi, địa chỉ state đã thay đổi. Nếu đây chỉ là đổi tên định danh và muốn giữ nguyên tài nguyên hiện hữu, cần khai báo migration địa chỉ bằng `moved` block hoặc dùng `terraform state mv` theo quy trình phù hợp.

## 12. Di chuyển địa chỉ bằng moved block

`moved` block cho Terraform biết một địa chỉ cũ được chuyển sang địa chỉ mới trong cùng state. Ví dụ resource trước đây dùng `count`:

```hcl
resource "aws_instance" "server" {
  count = length(var.servers)
  # ...
}
```

Sau khi chuyển sang `for_each`, khai báo các ánh xạ địa chỉ tương ứng:

```hcl
moved {
  from = aws_instance.server[0]
  to   = aws_instance.server["web"]
}

moved {
  from = aws_instance.server[1]
  to   = aws_instance.server["worker"]
}
```

Khai báo này nói rằng instance `[0]` trước đây chính là `web`, còn `[1]` là `worker`. Terraform có thể chuyển địa chỉ trong state khi lập kế hoạch, thay vì hiểu rằng các instance cũ bị xóa và instance mới phải tạo.

Các `moved` block được khai báo ở cấp module, ngoài các khối resource. Chúng được hỗ trợ từ Terraform 1.1.0. Giữ lại các chỉ dẫn di chuyển trong mã nguồn khi cần hỗ trợ người dùng nâng cấp từ địa chỉ cũ; xóa chúng quá sớm có thể khiến một state chưa được nâng cấp không còn biết cách chuyển địa chỉ.

Việc di chuyển địa chỉ không bảo đảm resource sẽ không bị thay thế vì lý do khác. Sau khi áp dụng ánh xạ, Terraform vẫn so sánh các thuộc tính và provider có thể yêu cầu replacement nếu cấu hình thực sự thay đổi thuộc tính bất biến.

## 13. Di chuyển địa chỉ bằng terraform state mv

Trong một số quy trình quản trị state, có thể dùng `terraform state mv` để di chuyển địa chỉ trực tiếp:

```bash
terraform state mv \
  'aws_instance.server[0]' \
  'aws_instance.server["web"]'
```

Lệnh này thay đổi địa chỉ trong state, không tạo hoặc hủy tài nguyên vật lý trên nền tảng. Cần dùng đúng backend và workspace, bảo đảm không có tiến trình Terraform khác đang thao tác, đồng thời giữ bản sao lưu state theo quy trình vận hành. Với remote backend, locking cần được bật và hoạt động bình thường.

`moved` block thường dễ review và có thể lưu trong version control; `terraform state mv` là thao tác trực tiếp lên state và cần phối hợp chặt chẽ hơn. Không chạy cả hai cách cho cùng một lần di chuyển mà không hiểu trạng thái hiện tại. Sau khi di chuyển, luôn chạy `terraform plan` để xác nhận Terraform nhận diện đúng các instance.

## 14. Kiểm tra tác động trước khi apply

Khi sửa list, map, `count` hoặc `for_each`, cần xem địa chỉ hiện tại và kế hoạch mới:

```bash
terraform workspace show
terraform state list
terraform plan -out=tfplan
terraform show tfplan
```

`terraform state list` giúp ghi nhận địa chỉ resource instance đang có trong state. `terraform plan` cho biết Terraform dự định tạo, cập nhật, thay thế hoặc xóa instance nào. `terraform show tfplan` giúp xem lại kế hoạch đã lưu trước khi áp dụng.

Trong plan, cần chú ý:

- Địa chỉ instance nào đang được giữ nguyên.
- Địa chỉ nào biến mất và địa chỉ mới nào xuất hiện.
- Thuộc tính nào chỉ cập nhật tại chỗ.
- Thuộc tính nào buộc thay thế resource.
- Có thao tác xóa dữ liệu, ổ đĩa, IP, DNS hoặc tài nguyên phụ thuộc nào không.
- Các `moved` block có tạo ra ánh xạ đúng từ instance cũ sang instance mới hay không.

Không apply chỉ vì số lượng tài nguyên trong plan vẫn bằng nhau. Một plan có thể thay thế nhiều instance dù tổng số lượng trước và sau không đổi. Cần đối chiếu địa chỉ và danh tính nghiệp vụ của từng instance.

## 15. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Đảo list làm nhiều máy chủ bị thay thế | `count.index` gắn danh tính với vị trí phần tử | Dùng `for_each` với khóa ổn định nếu từng máy chủ có danh tính riêng |
| Xóa phần tử giữa list gây thay đổi các instance phía sau | Các phần tử phía sau nhận chỉ số mới | Chuyển sang map/set hoặc lập kế hoạch migration địa chỉ |
| Dùng list trực tiếp cho `for_each` | `for_each` nhận map hoặc set(string), không nhận list trực tiếp | Dùng map có khóa ổn định hoặc `toset` nếu phần tử là chuỗi định danh duy nhất |
| Map có khóa trùng | Hai đối tượng dùng cùng một khóa | Chọn khóa duy nhất và kiểm tra bằng validation |
| Đổi khóa for_each gây destroy/create | Khóa là một phần của địa chỉ state | Dùng `moved` block hoặc `terraform state mv` nếu đó là đổi tên định danh cùng một đối tượng |
| Nghĩ rằng for_each ngăn mọi replacement | Thuộc tính resource vẫn có thể buộc thay thế | Đọc plan và tài liệu provider cho từng thuộc tính |
| Dùng chỉ số list làm khóa map | Khóa vẫn thay đổi khi sắp xếp hoặc chèn/xóa phần tử | Dùng ID nghiệp vụ ổn định như tên service hoặc mã định danh |

## 16. Quy trình thực hành đánh giá thay đổi thứ tự

Có thể thực hành trong một root module thử nghiệm với ba máy chủ có tên `web`, `api` và `worker`:

1. Khai báo `servers` là `list(object(...))` và tạo resource bằng `count`.
2. Chạy `terraform plan`, sau đó apply trong môi trường thực hành được phép và ghi lại các địa chỉ `[0]`, `[1]`, `[2]` bằng `terraform state list`.
3. Đảo thứ tự list rồi chạy plan; so sánh thuộc tính của từng địa chỉ và xác định instance nào sẽ cập nhật hoặc bị thay thế.
4. Khôi phục cấu hình hoặc làm việc trong một state thử nghiệm khác trước khi tiếp tục.
5. Chuyển đầu vào thành `map(object(...))` với khóa `web`, `api`, `worker`, rồi dùng `for_each`.
6. Nếu cần giữ các instance đã tạo, khai báo `moved` block ánh xạ từng chỉ số cũ sang khóa tương ứng.
7. Chạy plan và kiểm tra các thông báo di chuyển địa chỉ; xác nhận không có thao tác xóa/tạo ngoài dự kiến.
8. Đảo thứ tự cách viết các mục trong map và chạy plan lại; địa chỉ theo khóa vẫn ổn định.
9. Thử xóa một khóa rồi thêm khóa khác để quan sát Terraform chỉ tác động đến instance có khóa thay đổi.

Khi thực hành với cloud thật, cần kiểm tra chi phí, dữ liệu và quyền truy cập. Không nên apply một kế hoạch có replacement ngoài dự kiến trên môi trường dùng chung hoặc sản xuất. Có thể dừng ở bước plan để quan sát tác động mà không cần tạo thêm tài nguyên.

## 17. Kết luận

Khi dùng `count` với list, địa chỉ resource instance dựa trên chỉ số. Đảo thứ tự, chèn hoặc xóa phần tử có thể khiến dữ liệu của các instance bị gắn sang địa chỉ khác, dẫn đến cập nhật, thay thế hoặc hủy tài nguyên ngoài dự kiến. `for_each` với map hoặc set giúp nhận diện từng instance bằng khóa ổn định, nên thay đổi thứ tự trình bày không làm thay đổi địa chỉ.

Hãy chọn `count` cho các instance đồng nhất, không cần danh tính riêng; chọn `for_each` khi mỗi phần tử có định danh ổn định. Khi cần chuyển từ địa chỉ cũ sang địa chỉ mới, dùng `moved` block hoặc `terraform state mv` theo quy trình quản trị state. Trước khi apply, luôn đọc plan và đối chiếu địa chỉ, danh tính, thuộc tính bị thay thế cùng các tác động đến dữ liệu và dịch vụ.
