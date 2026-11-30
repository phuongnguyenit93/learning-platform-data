# Xử lý giá trị chưa biết trước khi apply và phân biệt với null

## Bối cảnh: Terraform đánh giá cấu hình qua nhiều giai đoạn

Khi viết HCL, một biểu thức có thể tham chiếu đến biến đầu vào, local value, thuộc tính của resource hoặc kết quả đọc từ data source. Một số giá trị có sẵn ngay khi Terraform lập kế hoạch; một số chỉ được provider trả về sau khi tạo hoặc cập nhật tài nguyên. Vì vậy, tại thời điểm `terraform plan`, Terraform có thể biết kiểu dữ liệu và quan hệ phụ thuộc của một biểu thức nhưng chưa biết giá trị cụ thể của nó.

Terraform biểu diễn tình huống đó bằng **giá trị chưa biết trước (unknown value)**. Trong đầu ra của `plan`, giá trị này thường được hiển thị là `(known after apply)`. Đây là trạng thái đánh giá trong quá trình lập kế hoạch, không phải một literal mà người viết HCL có thể gõ vào cấu hình.

`null` là một giá trị khác. Nó biểu thị sự vắng mặt của một giá trị trong ngữ cảnh có kiểu dữ liệu phù hợp. Khi gán `null` cho một thuộc tính tùy chọn của resource, Terraform thường xem thuộc tính đó như chưa được cung cấp để provider áp dụng mặc định hoặc xử lý theo schema. Do đó, unknown và `null` không thể thay thế cho nhau.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, hiểu đúng hai khái niệm này giúp đọc `plan`, thiết kế biểu thức HCL, xử lý phụ thuộc giữa resource và kiểm soát thay đổi trước `apply`. Đây cũng là nền tảng để kiểm thử cấu hình và đưa quy trình Terraform vào CI/CD có kiểm soát.

## Giá trị đã biết và giá trị chưa biết trước

Một giá trị được xem là đã biết (known) khi Terraform có thể xác định nội dung của nó tại giai đoạn đang đánh giá. Ví dụ, chuỗi khai báo trực tiếp, số, boolean, biến đầu vào đã được cung cấp và local value chỉ phụ thuộc vào các giá trị đã biết thường có thể được tính trong `plan`.

```hcl
variable "environment" {
  type = string
}

locals {
  service_name = "orders-${var.environment}"
  replica_count = 3
  enable_metrics = true
}
```

Nếu người chạy cung cấp `environment = "staging"`, Terraform có thể tính trước `service_name` thành `orders-staging`, `replica_count` thành `3` và `enable_metrics` thành `true`.

Ngược lại, một giá trị là unknown khi Terraform chưa thể xác định nội dung cụ thể tại thời điểm lập kế hoạch. Những trường hợp thường gặp gồm:

- ID hoặc địa chỉ được nhà cung cấp tạo ra khi resource mới được tạo.
- Thuộc tính chỉ có sau khi API của provider hoàn tất thao tác.
- Kết quả của data source phải đợi đến sau `apply` vì đầu vào của truy vấn phụ thuộc vào một resource chưa được tạo.
- Biểu thức phụ thuộc vào một thuộc tính khác đang unknown; trạng thái unknown có thể lan truyền qua các phép toán và phép nội suy.

Unknown vẫn có kiểu dữ liệu và vị trí trong biểu thức. Chẳng hạn, `aws_vpc.main.id` là một giá trị chuỗi do provider cung cấp, nhưng Terraform có thể chưa biết chuỗi cụ thể đó khi lập kế hoạch tạo VPC. Terraform vẫn có thể xác định resource nào cần tạo và resource nào phụ thuộc vào ID đó.

## Vì sao giá trị có thể unknown trong plan?

Giả sử cấu hình tạo một VPC và một subnet bên trong VPC đó:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

Khi VPC chưa tồn tại, provider chưa thể cung cấp ID thật của nó. Vì vậy, trong `terraform plan`, thuộc tính `aws_vpc.main.id` có thể xuất hiện là `(known after apply)`. `vpc_id` của subnet và output `vpc_id` cũng phụ thuộc vào giá trị đó nên có thể unknown trong cùng kế hoạch.

Điều này không có nghĩa cấu hình sai. Terraform đã biết subnet phụ thuộc vào VPC vì biểu thức `aws_vpc.main.id` tạo ra một cạnh trong đồ thị phụ thuộc. Khi `apply`, Terraform tạo VPC trước, nhận ID từ provider, rồi dùng ID đó để tạo subnet. Sau khi thao tác hoàn tất, output có thể hiển thị ID cụ thể.

Một local value cũng có thể trở thành unknown nếu nó phụ thuộc vào thuộc tính chưa có:

```hcl
locals {
  api_url = "https://${aws_instance.api.public_dns}:8443"
}

output "api_url" {
  value = local.api_url
}
```

Nếu máy ảo mới chưa được tạo, `public_dns` chưa biết và `local.api_url` cũng chưa thể tính thành một chuỗi hoàn chỉnh. Terraform vẫn giữ được quan hệ phụ thuộc và sẽ tính lại khi có giá trị từ provider.

Data source cũng có thể bị trì hoãn. Nếu tất cả đầu vào đã biết và không có phụ thuộc cần chờ, Terraform thường có thể đọc data source trong `plan`. Nếu truy vấn cần một ID chỉ được tạo khi `apply`, Terraform có thể hoãn việc đọc đến giai đoạn áp dụng; các thuộc tính của data source khi đó cũng unknown trong kế hoạch.

## Terraform xử lý unknown trong biểu thức HCL

Unknown có thể truyền qua nhiều biểu thức. Ví dụ, nếu `aws_instance.api.public_ip` chưa biết thì phép nội suy, phép so sánh hoặc phép tính phụ thuộc vào nó cũng có thể cho kết quả unknown.

```hcl
locals {
  endpoint = "https://${aws_instance.api.public_ip}"
  has_ip   = aws_instance.api.public_ip != null
}
```

Trong `plan`, cả `endpoint` và `has_ip` có thể chưa xác định. Terraform không tự coi một giá trị unknown là `null`, cũng không thể kết luận phép so sánh trên là `true` hay `false` trước khi biết địa chỉ IP.

Điều kiện trong biểu thức điều kiện cũng có thể unknown. Nếu Terraform chưa biết điều kiện, kết quả của biểu thức có thể tiếp tục unknown cho đến khi điều kiện được xác định. Vì thế, không nên dựa vào một phép so sánh với thuộc tính chưa được tạo để quyết định số lượng resource cần mở rộng trong cùng kế hoạch.

### Ranh giới quan trọng: count và for_each

Terraform cần biết trước địa chỉ các instance resource mà nó sẽ quản lý trong một kế hoạch. Do đó:

- `count` phải được xác định trước khi áp dụng. Nếu số lượng được tính từ một thuộc tính unknown, Terraform không thể xác định số instance cần tạo.
- Với `for_each` dạng map, các khóa phải biết trước để Terraform xác định địa chỉ từng instance. Giá trị map có thể unknown nếu các khóa đã biết.
- Với `for_each` dạng set, các phần tử của set đồng thời là khóa instance nên phải biết trước.

Ví dụ sau có thể không lập được kế hoạch khi số subnet chỉ được biết sau khi tạo hạ tầng:

```hcl
resource "aws_instance" "worker" {
  count = length(aws_subnet.private[*].id)

  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.private[count.index].id
}
```

Nếu số phần tử của `aws_subnet.private` chưa biết tại thời điểm lập kế hoạch, Terraform không thể xác định `count` và các địa chỉ instance `aws_instance.worker[0]`, `aws_instance.worker[1]`, v.v. Cần thiết kế số lượng hoặc danh sách khóa từ dữ liệu đã biết trước, chẳng hạn biến đầu vào hoặc cấu trúc cấu hình cố định.

Ví dụ map dưới đây có khóa `api` và `worker` đã biết, dù các giá trị subnet ID có thể chỉ biết sau `apply`:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api    = aws_subnet.api.id
    worker = aws_subnet.worker.id
  }

  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = each.value
}
```

Terraform có thể xác định trước hai địa chỉ `aws_instance.service["api"]` và `aws_instance.service["worker"]`. Thuộc tính `subnet_id` của mỗi instance vẫn có thể unknown trong `plan`, sau đó được điền khi các subnet đã được tạo. Đây là khác biệt giữa việc cần biết danh tính instance và việc có thể chờ một giá trị thuộc tính đến lúc áp dụng.

## null biểu thị sự vắng mặt của giá trị

`null` là một giá trị đặc biệt của ngôn ngữ Terraform. Nó biểu thị không có giá trị trong vị trí đang xét. HCL không dùng một kiểu `null` riêng biệt giống `string` hay `number`; ngữ cảnh biểu thức và ràng buộc kiểu xác định cách Terraform diễn giải giá trị này.

Ví dụ, một biến có thể dùng `null` làm giá trị mặc định để biểu thị rằng người gọi không cung cấp tùy chọn:

```hcl
variable "user_data" {
  type        = string
  default     = null
  description = "Script khởi tạo tùy chọn cho máy ảo"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  user_data     = var.user_data
}
```

Nếu `var.user_data` là `null`, Terraform xem đối số tùy chọn `user_data` như không được cung cấp. Provider có thể dùng mặc định của nó hoặc xử lý thuộc tính theo schema. Nếu một thuộc tính bắt buộc nhận `null`, cấu hình có thể không hợp lệ hoặc provider có thể trả lỗi. Cần kiểm tra schema và tài liệu của resource để biết thuộc tính nào chấp nhận việc bỏ trống.

`null` cũng có thể xuất hiện trong object. Với thuộc tính tùy chọn của object type, Terraform có thể tự gán `null` khi người gọi không cung cấp thuộc tính đó:

```hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string)
  })
}

locals {
  service_description = var.service.description
}
```

Nếu giá trị đầu vào là `{ name = "orders-api" }`, thuộc tính `description` không được cung cấp và được chuẩn hóa thành `null`. Có thể đặt giá trị mặc định cho thuộc tính tùy chọn bằng cú pháp `optional(string, "Dịch vụ ứng dụng")`; khi đó giá trị mặc định được dùng nếu người gọi bỏ qua thuộc tính hoặc truyền `null` cho thuộc tính đó.

## Phân biệt unknown và null

| Tiêu chí | Unknown value | `null` |
|---|---|---|
| Ý nghĩa | Terraform chưa xác định được giá trị cụ thể ở giai đoạn hiện tại | Giá trị thể hiện sự vắng mặt trong ngữ cảnh đang xét |
| Thời điểm thường gặp | Khi lập kế hoạch có thuộc tính chỉ được provider trả về sau thao tác | Khi biến hoặc thuộc tính tùy chọn không được cung cấp, hoặc biểu thức chủ động trả về `null` |
| Có phải literal HCL? | Không; `(known after apply)` là cách hiển thị trong plan | Có thể viết trực tiếp bằng từ khóa `null` |
| Terraform có biết giá trị không? | Chưa biết nội dung cuối cùng | Biết rằng giá trị hiện tại là `null` |
| Hành vi khi truyền cho thuộc tính resource | Terraform giữ phụ thuộc và chờ giá trị được xác định | Thường xem như không cung cấp đối số tùy chọn; kết quả cụ thể phụ thuộc schema/provider |
| Có thể dùng để thay thế nhau? | Không | Không |

Một ví dụ ngắn làm rõ khác biệt:

```hcl
variable "custom_message" {
  type    = string
  default = null
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  user_data     = var.custom_message
}

output "instance_id" {
  value = aws_instance.app.id
}
```

Nếu người gọi không truyền `custom_message`, Terraform biết biến này là `null` ngay khi lập kế hoạch. Ngược lại, nếu instance chưa tồn tại, `aws_instance.app.id` là unknown vì provider chưa cấp ID. Trường hợp thứ nhất là thiếu giá trị theo chủ đích; trường hợp thứ hai là giá trị chưa thể biết cho đến khi thao tác tạo instance hoàn tất.

## Không nhầm unknown với chuỗi rỗng, giá trị mặc định hoặc sensitive

Các giá trị sau có ý nghĩa khác nhau:

- `null`: không có giá trị trong ngữ cảnh hiện tại.
- `""`: một chuỗi đã biết, có độ dài bằng không.
- `0`: một số đã biết có giá trị bằng không.
- `false`: một giá trị boolean đã biết.
- `[]`, `{}`: collection đã biết nhưng không có phần tử hoặc thuộc tính.
- unknown: chưa biết giá trị cụ thể tại giai đoạn đánh giá hiện tại.
- sensitive: giá trị được đánh dấu nhạy cảm và bị che trong một số đầu ra; nó vẫn có thể đã biết.

Đánh dấu `sensitive` không biến một giá trị thành unknown. Ví dụ, mật khẩu được nhập từ secret store có thể đã biết trong lúc lập kế hoạch nhưng Terraform che nội dung khi hiển thị. Ngược lại, một ID resource chưa được tạo có thể unknown dù nó không nhạy cảm.

Không nên dùng chuỗi rỗng để thay thế `null` nếu ý định là bỏ qua một thuộc tính tùy chọn. Provider có thể xem chuỗi rỗng là một giá trị hợp lệ nhưng khác với việc không truyền thuộc tính. Tương tự, một danh sách rỗng có nghĩa là đã biết không có phần tử; nó không có nghĩa Terraform chưa biết danh sách sẽ chứa gì.

## Dùng biểu thức mặc định một cách đúng đắn

Hàm `coalesce` trả về đối số đầu tiên không phải `null` và không phải chuỗi rỗng. Hàm này hữu ích khi muốn chọn giá trị thay thế cho một tùy chọn đã biết là vắng mặt:

```hcl
variable "environment_label" {
  type    = string
  default = null
}

locals {
  label = coalesce(var.environment_label, "development")
}
```

Nếu biến là `null` hoặc chuỗi rỗng, `label` nhận `development`. Tuy nhiên, nếu đối số đầu tiên là unknown, Terraform chưa thể biết nó có phải `null` hay chuỗi rỗng hay không; kết quả có thể tiếp tục unknown. Vì vậy, `coalesce` không phải công cụ để ép một giá trị unknown thành giá trị mặc định.

`try` và `can` cũng thường bị hiểu nhầm. `try` chọn biểu thức đầu tiên không phát sinh lỗi; nó không tự thay một giá trị unknown bằng biểu thức dự phòng. `can` kiểm tra một biểu thức có thể được đánh giá mà không phát sinh lỗi hay không; nó không khẳng định giá trị đã biết hoặc khác `null`. Hãy dùng các hàm này để xử lý lỗi biểu thức theo đúng mục đích, không dùng chúng để che giấu phụ thuộc chưa được giải quyết.

Nếu muốn chọn giá trị theo sự có mặt của đầu vào, hãy thiết kế biến và kiểu dữ liệu rõ ràng. Nếu muốn điều kiện hóa một resource theo biến đầu vào đã biết trước, có thể dùng biến boolean hoặc map khóa cố định. Tránh tạo điều kiện `count` hay khóa `for_each` từ thuộc tính chỉ xuất hiện sau khi tạo resource.

## Đọc và xử lý unknown trong quy trình plan/apply

Khi đọc `terraform plan`, cần phân loại các giá trị unknown:

1. Xác định resource hoặc data source tạo ra giá trị đó. Thuộc tính thường là ID, địa chỉ, ARN hoặc kết quả do API trả về.
2. Theo dõi các biểu thức đang tham chiếu thuộc tính đó. Unknown có thể lan sang local, output, đối số resource hoặc data source phụ thuộc.
3. Kiểm tra Terraform có thể xác định địa chỉ instance và đồ thị phụ thuộc trước hay không. Các khóa `for_each` và số lượng `count` là những điểm cần chú ý.
4. Xác định unknown có hợp lý vì tài nguyên mới sẽ được tạo hay xuất phát từ đầu vào chưa được cung cấp hoặc phụ thuộc không mong muốn.
5. Sau khi xem xét kế hoạch, áp dụng đúng kế hoạch đã được phê duyệt theo quy trình của nhóm; đọc lại output và trạng thái thực tế sau khi provider hoàn tất thao tác.

Một pipeline CI/CD có thể chạy `terraform init`, `terraform validate` và `terraform plan` để kiểm tra cấu hình và tạo kế hoạch cho người review. Việc xuất hiện `(known after apply)` tự nó không phải lỗi. Tuy nhiên, nếu unknown khiến Terraform không xác định được `count`, khóa `for_each` hoặc một phần cấu trúc cần thiết của kế hoạch, pipeline sẽ không thể lập kế hoạch thành công và cấu hình cần được thiết kế lại.

Khi áp dụng, Terraform thực hiện các thao tác theo đồ thị phụ thuộc, nhận giá trị thực tế từ provider và tiếp tục đánh giá các phần trước đó chưa biết. Sau đó có thể kiểm tra output, trạng thái resource và các bước kiểm thử sau triển khai. `apply` thành công xác nhận các thao tác trong kế hoạch đã hoàn tất theo phản hồi của provider; nhóm vẫn cần kiểm tra sức khỏe và hành vi của ứng dụng ở tầng vận hành.

## Những nhầm lẫn thường gặp

**Coi `(known after apply)` là lỗi cấu hình.** Đây là cách hiển thị một giá trị chưa thể tính tại thời điểm lập kế hoạch. Nếu Terraform đã xác định được resource cần tạo và quan hệ phụ thuộc, giá trị đó thường sẽ được điền trong quá trình `apply`.

**Coi unknown như `null`.** Unknown có thể trở thành một giá trị cụ thể sau khi provider trả kết quả. `null` đã biểu thị sự vắng mặt. So sánh một giá trị unknown với `null` thường cho kết quả unknown, không chứng minh giá trị đó đang vắng mặt.

**Dùng unknown để xác định số lượng instance.** Terraform cần biết trước địa chỉ các instance. Hãy dùng `count` hoặc khóa `for_each` từ dữ liệu đã biết trước; giữ giá trị phụ thuộc provider ở phần thuộc tính nếu có thể.

**Dùng chuỗi rỗng thay cho null.** Chuỗi rỗng vẫn là một giá trị string. Nếu mục tiêu là để provider xử lý một đối số tùy chọn như không được cung cấp, dùng `null` và xác minh schema của resource.

**Dùng try hoặc can để xử lý giá trị chưa biết.** Hai hàm này xử lý khả năng phát sinh lỗi khi đánh giá biểu thức. Chúng không thay thế cơ chế theo dõi unknown của Terraform.

## Kết luận

Unknown là trạng thái Terraform chưa biết giá trị cụ thể tại giai đoạn hiện tại, thường vì provider chỉ trả kết quả sau khi tạo hoặc cập nhật tài nguyên. `null` là giá trị biểu thị sự vắng mặt và thường khiến thuộc tính tùy chọn được xem như không cung cấp. Terraform theo dõi unknown qua biểu thức và đồ thị phụ thuộc để hoàn thiện giá trị trong `apply`; người viết HCL cần bảo đảm các cấu trúc xác định địa chỉ instance như `count` và khóa `for_each` có thể biết trước. Phân biệt đúng unknown, `null`, chuỗi rỗng và sensitive giúp đọc plan chính xác, thiết kế cấu hình ổn định và kiểm soát triển khai hạ tầng tốt hơn.
