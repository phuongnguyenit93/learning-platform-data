# Sử dụng splat expression và hiểu hình dạng kết quả

## Mục tiêu

Splat expression là cú pháp rút gọn trong HCL để lấy cùng một thuộc tính hoặc phần tử lồng nhau từ nhiều phần tử của một collection. Thay vì viết một vòng lặp riêng cho từng thuộc tính, bạn có thể dùng toán tử [*] để chiếu dữ liệu từ list, tuple hoặc set thành một tuple kết quả.

Bài học thuộc module DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc; đồng thời giúp bạn hiểu cách bảo vệ state, dùng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong module này, splat expression giúp đọc output từ nhiều resource, xử lý resource được tạo bằng count và chuẩn hóa dữ liệu đầu ra để module khác hoặc pipeline có thể sử dụng.

Sau khi hoàn thành, bạn có thể:

- Nhận biết cú pháp full splat expression và cách nó chiếu thuộc tính của từng phần tử.
- Dự đoán hình dạng kết quả khi splat list, tuple, set, một object hoặc null.
- Phân biệt splat expression hiện đại [*] với cú pháp attribute-only splat cũ .*.
- Chọn for expression khi dữ liệu có dạng map hoặc cần tạo list/object với hình dạng rõ ràng.
- Sử dụng splat để xuất thuộc tính từ resource hoặc module được tạo bằng count.
- Kiểm tra biểu thức và kiểu kết quả bằng terraform console.

## Splat expression giải quyết vấn đề gì?

Giả sử một cấu hình có nhiều máy ảo và bạn cần lấy địa chỉ IP của tất cả máy. Nếu dùng for expression, bạn có thể viết:

~~~hcl
[for instance in aws_instance.web : instance.private_ip]
~~~

Với splat expression, cách viết ngắn hơn là:

~~~hcl
aws_instance.web[*].private_ip
~~~

Cả hai biểu thức đều duyệt từng phần tử của collection và lấy thuộc tính private_ip. Splat đặc biệt thuận tiện khi cần chiếu một thuộc tính đơn giản từ danh sách resource được tạo bằng count.

Một splat expression hiện đại có dạng tổng quát:

~~~hcl
collection[*].attribute
collection[*].nested.attribute
collection[*].map_key
collection[*][index]
~~~

Phần nằm sau [*] được áp dụng cho từng phần tử trong collection. Kết quả là một tuple chứa các giá trị được lấy ra theo thứ tự của collection đầu vào. Nếu collection có ba phần tử, kết quả thường có ba phần tử tương ứng.

## Cấu hình ví dụ với list object

Hãy xem một danh sách máy chủ được mô tả bằng input variable:

~~~hcl
variable "servers" {
  description = "Danh sách máy chủ ứng dụng."
  type = list(object({
    name       = string
    private_ip = string
    role       = string
  }))

  default = [
    {
      name       = "api-01"
      private_ip = "10.0.1.10"
      role       = "api"
    },
    {
      name       = "api-02"
      private_ip = "10.0.1.11"
      role       = "api"
    },
    {
      name       = "worker-01"
      private_ip = "10.0.2.20"
      role       = "worker"
    }
  ]
}
~~~

Có thể lấy tên và địa chỉ IP bằng locals:

~~~hcl
locals {
  server_names = var.servers[*].name
  private_ips  = var.servers[*].private_ip
  server_roles = var.servers[*].role
}
~~~

Các biểu thức lần lượt trả về:

~~~hcl
server_names = ["api-01", "api-02", "worker-01"]
private_ips  = ["10.0.1.10", "10.0.1.11", "10.0.2.20"]
server_roles = ["api", "api", "worker"]
~~~

Mỗi vị trí trong kết quả tương ứng với cùng vị trí trong collection đầu vào. Ví dụ, phần tử thứ hai của private_ips thuộc về phần tử thứ hai của servers, tức api-02. Splat không tự sắp xếp hoặc nhóm dữ liệu; nó giữ thứ tự của list hoặc tuple nguồn.

Bạn cũng có thể lấy thuộc tính nằm sâu hơn trong object. Giả sử mỗi server có thêm một map tags, biểu thức var.servers[*].tags["owner"] sẽ lấy giá trị owner của từng server. Nếu có phần tử không chứa key owner, việc truy cập key có thể gây lỗi; hãy bảo đảm dữ liệu đầu vào đầy đủ hoặc dùng biểu thức kiểm tra phù hợp.

## Hình dạng kết quả theo kiểu đầu vào

Splat expression áp dụng trực tiếp cho list, tuple và set. Nó tạo ra một tuple gồm các kết quả được chiếu từ từng phần tử.

| Giá trị đầu vào | Cách splat xử lý | Hình dạng kết quả |
|---|---|---|
| List | Duyệt từng phần tử theo thứ tự list | Tuple, giữ thứ tự phần tử |
| Tuple | Duyệt từng phần tử theo thứ tự tuple | Tuple |
| Set | Duyệt các phần tử của set | Tuple; thứ tự không được bảo đảm |
| Object đơn lẻ | Xem object như một phần tử duy nhất | Tuple có một phần tử |
| null | Xem như không có phần tử | Tuple rỗng |

Điểm cần nhớ là splat không giữ nguyên kiểu collection đầu vào. Kết quả của nó là tuple. Với list, tuple và set, mỗi phần tử đầu ra là kết quả của biểu thức được áp dụng lên phần tử tương ứng.

Với set, không nên dựa vào vị trí của một phần tử trong kết quả vì set không bảo đảm thứ tự ổn định như list. Nếu cần thứ tự xác định, hãy chuyển dữ liệu thành dạng có thứ tự và sắp xếp theo một thuộc tính rõ ràng trước khi sử dụng.

## Splat với resource dùng count

Khi một resource có meta-argument count, Terraform tạo các instance resource được đánh chỉ số. Resource dạng count có thể được tham chiếu như một collection; splat expression là cách phổ biến để lấy một thuộc tính từ tất cả instance.

Ví dụ sau minh họa cấu hình AWS EC2. Cần có provider AWS và các biến mạng phù hợp trong một dự án thực tế:

~~~hcl
variable "worker_count" {
  description = "Số lượng máy worker."
  type        = number
  default     = 2
}

resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = var.subnet_id
}

output "worker_ids" {
  description = "ID của tất cả máy worker."
  value       = aws_instance.worker[*].id
}

output "worker_private_ips" {
  description = "Địa chỉ IP riêng của tất cả máy worker."
  value       = aws_instance.worker[*].private_ip
}
~~~

Khi worker_count bằng 2, worker_ids có hai ID và worker_private_ips có hai địa chỉ IP. Khi worker_count bằng 0, resource collection rỗng và hai output tương ứng là tuple rỗng. Nếu số lượng tăng hoặc giảm, hình dạng kết quả thay đổi theo số instance thực tế.

Trong ví dụ minh họa, ami_id và subnet_id là các input cần khai báo trong cấu hình hoàn chỉnh. Đừng sao chép ví dụ vào môi trường thật nếu chưa xác định AMI, subnet, vùng triển khai, quyền IAM, giới hạn chi phí và các thuộc tính bảo mật cần thiết.

## Splat với object đơn lẻ và null

Một hành vi hữu ích của splat là cách xử lý một giá trị không phải collection. Nếu biểu thức bên trái là một object đơn lẻ, Terraform xem nó như một collection có đúng một phần tử. Nếu giá trị là null, Terraform xem nó như collection rỗng.

Điều này hữu ích khi một đầu vào có thể là object tùy chọn:

~~~hcl
variable "primary_server" {
  description = "Máy chủ chính tùy chọn."
  type = object({
    id   = string
    name = string
  })
  default = null
}

output "primary_server_ids" {
  value = var.primary_server[*].id
}
~~~

Nếu primary_server là null, output là tuple rỗng. Nếu primary_server chứa một object, output là tuple có một ID. Nhờ vậy, một biểu thức có thể xử lý cả trường hợp không có object và có một object mà không cần viết điều kiện riêng chỉ để tạo collection.

Ví dụ giá trị đầu vào:

~~~hcl
primary_server = {
  id   = "i-0123456789abcdef0"
  name = "primary"
}
~~~

Kết quả của biểu thức var.primary_server[*].id là tuple một phần tử chứa ID. Nếu không truyền giá trị và sử dụng default null, kết quả là tuple rỗng.

Cần phân biệt cách xử lý này với việc truy cập trực tiếp var.primary_server.id. Truy cập thuộc tính trực tiếp sẽ không hợp lệ khi giá trị là null; splat cho phép chuyển object tùy chọn thành collection có không hoặc một phần tử.

## Khi nào nên dùng for expression?

Splat chỉ áp dụng cho list, tuple và set. Nó không duyệt trực tiếp map hoặc object theo cặp key-value. Khi nguồn dữ liệu là map, hoặc khi bạn cần biến đổi giá trị phức tạp, hãy dùng for expression.

Ví dụ, một module nhận map máy chủ theo tên:

~~~hcl
variable "servers_by_name" {
  type = map(object({
    id         = string
    private_ip = string
  }))
}

locals {
  server_ids = [
    for name, server in var.servers_by_name : server.id
  ]

  server_ip_by_name = {
    for name, server in var.servers_by_name :
    name => server.private_ip
  }
}
~~~

Biểu thức đầu tiên tạo một tuple các ID. Biểu thức thứ hai tạo một object mới, trong đó key vẫn là tên server và value là địa chỉ IP. For expression cho phép bạn kiểm soát cả giá trị lẫn hình dạng đầu ra.

Dùng splat khi mục tiêu chỉ là lấy cùng một thuộc tính từ từng phần tử của list, tuple hoặc set. Dùng for expression khi cần:

- Duyệt map hoặc object theo key và value.
- Lọc phần tử bằng điều kiện if.
- Tạo object với key do bạn lựa chọn.
- Tính toán nhiều thuộc tính hoặc kết hợp nhiều trường của mỗi phần tử.
- Làm rõ kiểu đầu ra cần là tuple hay object.

Ví dụ lọc chỉ các máy chủ API:

~~~hcl
locals {
  api_server_names = [
    for server in var.servers : server.name
    if server.role == "api"
  ]
}
~~~

Splat tương ứng var.servers[*].name sẽ lấy tên của tất cả server, không lọc theo role. Đây là khác biệt quan trọng: splat là phép chiếu thuộc tính, còn for expression có thể kết hợp chiếu, biến đổi và lọc.

## Phân biệt full splat [*] và legacy splat .*

Terraform vẫn nhận cú pháp splat cũ dùng dấu .*:

~~~hcl
var.servers.*.name
~~~

Với phép truy cập thuộc tính đơn giản như trên, kết quả tương đương với:

~~~hcl
var.servers[*].name
~~~

Tuy nhiên, hai cú pháp có khác biệt khi biểu thức tiếp tục truy cập thuộc tính lồng nhau hoặc index. Full splat áp dụng toàn bộ phần truy cập phía sau cho từng phần tử. Legacy attribute-only splat chỉ lặp ở bước thuộc tính ngay sau dấu .*; các phép truy cập tiếp theo được áp dụng lên kết quả collection đã tạo.

Ví dụ, giả sử mỗi server có một list network_interfaces:

~~~hcl
var.servers[*].network_interfaces[0].private_ip
~~~

Full splat lấy network_interfaces[0].private_ip từ từng server. Đây thường là ý định mong muốn khi truy cập phần tử đầu tiên của danh sách giao diện mạng trên mỗi server.

Với cú pháp cũ:

~~~hcl
var.servers.*.network_interfaces[0].private_ip
~~~

Phần index [0] được áp dụng lên collection network_interfaces đã được chiếu từ các server, thay vì áp dụng độc lập cho từng server. Kết quả vì thế có thể khác với full splat.

Trong cấu hình mới, hãy ưu tiên [*] vì cách diễn giải rõ ràng và nhất quán hơn. Khi gặp .* trong mã cũ, hãy đọc kỹ toàn bộ biểu thức phía sau trước khi thay thế tự động bằng [*]; kiểm tra xem các phép index và attribute lồng nhau có đang phụ thuộc vào ngữ nghĩa cũ hay không.

## Kiểm tra kết quả bằng terraform console

terraform console cho phép đánh giá biểu thức Terraform mà không cần apply resource. Với biến servers đã khai báo ở phần trước, chạy:

~~~shell
terraform init
terraform console
~~~

Thử các biểu thức sau:

~~~text
> var.servers[*].name
[
  "api-01",
  "api-02",
  "worker-01",
]

> var.servers[*].private_ip
[
  "10.0.1.10",
  "10.0.1.11",
  "10.0.2.20",
]

> length(var.servers[*].name)
3

> type(var.servers[*].name)
tuple([
  string,
  string,
  string,
])
~~~

Kết quả console có thể trình bày tuple giống danh sách trong phần hiển thị, nhưng type(...) cho biết đây là tuple. Nếu thử với một object đơn lẻ, splat tạo tuple một phần tử; nếu thử với null, kết quả là tuple rỗng.

Bạn có thể so sánh splat với for expression:

~~~text
> var.servers[*].name
> [for server in var.servers : server.name]
~~~

Hai biểu thức có cùng kết quả đối với phép chiếu đơn giản trên list này. For expression hữu ích hơn khi cần thêm điều kiện lọc hoặc thay đổi hình dạng kết quả.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Splat không hoạt động với map | Splat chỉ hỗ trợ list, tuple và set | Dùng for expression để duyệt key và value của map |
| Kết quả là tuple rỗng | Collection nguồn rỗng hoặc giá trị đầu vào là null | Kiểm tra count, input variable và giá trị thực tế |
| Kết quả chỉ có một phần tử | Đầu vào là một object đơn lẻ | Kiểm tra kiểu đầu vào; splat chuyển object thành tuple một phần tử |
| Thứ tự phần tử thay đổi | Nguồn là set, vốn không bảo đảm thứ tự | Không dựa vào index; sắp xếp dữ liệu nếu cần thứ tự xác định |
| Kết quả khác dự kiến khi dùng .* | Legacy splat áp dụng index và attribute lồng nhau khác full splat | Phân tích từng bước truy cập; cân nhắc đổi sang [*] sau khi xác minh |
| Lỗi khi truy cập thuộc tính | Một phần tử không có attribute hoặc key được yêu cầu | Kiểm tra schema object và dữ liệu; dùng for expression cùng logic điều kiện nếu cần xử lý thiếu trường |

Khi đọc một biểu thức splat, hãy xác định kiểu của giá trị bên trái, phần tử nào được duyệt và toàn bộ phần truy cập nào được áp dụng cho mỗi phần tử. Sau đó xác định kiểu và số lượng phần tử của tuple kết quả. Cách đọc theo từng bước này giúp tìm lỗi dễ hơn khi biểu thức có nhiều cấp thuộc tính.

## Bài tự kiểm tra

1. Biểu thức var.servers[*].private_ip trả về giá trị gì khi servers có ba object?
2. Vì sao splat expression trả về tuple dù đầu vào là list?
3. Điều gì xảy ra khi splat một object đơn lẻ hoặc null?
4. Vì sao splat không phải lựa chọn phù hợp để duyệt map?
5. Full splat [*] khác legacy splat .* như thế nào khi có index phía sau?
6. Khi nào for expression phù hợp hơn splat expression?

Bạn hoàn thành bài khi có thể đọc một biểu thức splat và dự đoán số lượng, thứ tự cùng kiểu của các phần tử đầu ra; giải thích được hành vi với object đơn lẻ và null; và chọn đúng giữa splat với for expression.

Trong module Terraform, splat expression thường xuất hiện khi xuất output từ resource dùng count hoặc khi một module cần tổng hợp thuộc tính của nhiều resource. Hãy kiểm tra hình dạng dữ liệu trước khi truyền output sang module khác hoặc pipeline CI/CD, vì việc phân biệt tuple, list và map giúp tránh lỗi kiểu và giữ giao diện module rõ ràng.