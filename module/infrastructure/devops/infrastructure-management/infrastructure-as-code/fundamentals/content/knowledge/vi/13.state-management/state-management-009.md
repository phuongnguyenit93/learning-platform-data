# Đọc trạng thái liên thành phần và nguy cơ phụ thuộc chặt

Khi hạ tầng được chia thành nhiều root module hoặc state độc lập, các thành phần vẫn cần trao đổi thông tin để kết nối với nhau. Ví dụ, module mạng tạo VPC và subnet; module ứng dụng cần ID của subnet để triển khai máy chủ. Một cách thường gặp là công bố output từ state của thành phần nền tảng rồi đọc output đó trong cấu hình của thành phần phụ thuộc.

Việc đọc state liên thành phần giúp tái sử dụng tài nguyên đã có và phân chia quyền sở hữu. Tuy nhiên, nếu một thành phần phụ thuộc trực tiếp vào cấu trúc state của thành phần khác, hai bên có thể bị ràng buộc chặt về backend, tên output, quyền truy cập và thứ tự triển khai. Cần phân biệt dữ liệu nào là giao diện cần công bố với dữ liệu nào chỉ là chi tiết nội bộ của state.

## 1. Vì sao các state cần trao đổi dữ liệu?

Một hệ thống có thể được chia thành nhiều root module để tách vòng đời, quyền sở hữu, backend hoặc nhóm vận hành. Việc chia state tạo ranh giới quản lý, nhưng các tài nguyên vẫn có quan hệ trong kiến trúc.

Ví dụ:

- State mạng quản lý VPC, subnet và route.
- State bảo mật quản lý một số policy hoặc danh tính dùng chung.
- State ứng dụng quản lý máy chủ, load balancer và cấu hình triển khai.
- State DNS quản lý zone hoặc bản ghi công khai.

Ứng dụng cần biết subnet ID do state mạng quản lý; bản ghi DNS cần biết hostname hoặc địa chỉ đầu ra từ load balancer; workload cần biết ARN của role được quản lý ở một thành phần khác.

Trao đổi dữ liệu giúp mỗi state quản lý tài nguyên thuộc trách nhiệm của nó trong khi thành phần phụ thuộc nhận được những giá trị cần thiết. Dữ liệu được chia sẻ thường là mã định danh, endpoint, tên tài nguyên, dải mạng hoặc các thông số cấu hình không nhạy cảm.

## 2. Phân biệt module output và output giữa các state

Trong Terraform, module con có thể công bố output để module cha hoặc module khác trong cùng root module sử dụng. Ví dụ:

~~~hcl
module "network" {
  source     = "./modules/network"
  cidr_block = var.network_cidr
}

module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_ids[0]
}
~~~

Tham chiếu module.network.private_subnet_ids[0] tạo quan hệ phụ thuộc trong cùng một cấu hình. Terraform có thể xây dựng đồ thị và xác định thứ tự thao tác. Hai module con cùng thuộc một root module và được theo dõi trong cùng state.

Khi hai thành phần nằm trong các root module độc lập, output của root module có thể được đọc qua một giao diện chia sẻ. Một cách Terraform hỗ trợ là data source terraform_remote_state. Ví dụ:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source    = "./modules/application"
  subnet_id = data.terraform_remote_state.network.outputs.private_subnet_ids[0]
}
~~~

Root module mạng cần công bố output:

~~~hcl
output "private_subnet_ids" {
  description = "IDs of private subnets for workload deployment"
  value       = aws_subnet.private[*].id
}
~~~

Trong ví dụ, cấu hình ứng dụng đọc output của state mạng từ backend S3. State mạng và state ứng dụng vẫn độc lập; tham chiếu output không chuyển quyền sở hữu các subnet sang state ứng dụng.

terraform_remote_state cung cấp cách truy cập các root outputs của một state khác. Dù cấu hình chỉ tham chiếu outputs, danh tính thực thi thường cần quyền đọc đối tượng state ở backend. Vì vậy, không nên xem data source này như một cơ chế chỉ cấp quyền đọc một vài output. Người có thể đọc state có thể có khả năng truy cập dữ liệu nhạy cảm khác trong state đó tùy backend và cơ chế bảo vệ.

## 3. Output là hợp đồng giữa các thành phần

Khi một state công bố output cho state khác, output trở thành một phần giao diện tích hợp. Bên cung cấp và bên tiêu thụ cần thống nhất:

- Tên output và ý nghĩa của nó.
- Kiểu dữ liệu và cấu trúc, ví dụ string, list(string) hoặc object.
- Giá trị có thể rỗng hoặc chưa sẵn sàng trong trường hợp nào.
- Đơn vị, định dạng và phạm vi môi trường của giá trị.
- Thời điểm output được cập nhật và bên tiêu thụ cần đọc lại khi nào.
- Chính sách tương thích khi đổi tên hoặc thay đổi kiểu output.

Ví dụ, output private_subnet_ids nên luôn có ý nghĩa là danh sách ID subnet riêng dành cho workload. Nếu một phiên bản sau đổi output thành một chuỗi đơn, hoặc thay đổi thứ tự phần tử mà không thông báo, cấu hình tiêu thụ có thể lỗi hoặc triển khai vào subnet không mong muốn.

Một giao diện output ổn định nên công bố đúng giá trị mà bên khác cần, tránh xuất toàn bộ thuộc tính nội bộ của resource. Có thể thêm mô tả và một phiên bản giao diện:

~~~hcl
output "network_interface" {
  description = "Stable non-secret interface for workload consumers"
  value = {
    interface_version = 1
    vpc_id             = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
  }
}
~~~

Phiên bản giao diện không thay thế quản lý phiên bản module hoặc state, nhưng giúp bên tiêu thụ nhận biết thay đổi hợp đồng. Khi cần thay đổi không tương thích, có thể duy trì output cũ trong một giai đoạn chuyển tiếp, công bố output mới và cập nhật các consumer theo kế hoạch.

## 4. Nguy cơ phụ thuộc chặt vào state khác

Đọc output từ state khác tạo một liên kết giữa hai cấu hình. Liên kết này có thể trở thành phụ thuộc chặt nếu consumer cần biết nhiều chi tiết nội bộ của producer.

Các dạng phụ thuộc thường gặp:

| Dạng phụ thuộc | Biểu hiện | Hệ quả |
|---|---|---|
| Phụ thuộc backend | Consumer cần biết bucket, key, region hoặc workspace của state khác | Thay backend hoặc di chuyển state có thể làm consumer không đọc được |
| Phụ thuộc tên output | Consumer tham chiếu trực tiếp output cụ thể | Đổi tên hoặc xóa output có thể làm cấu hình consumer lỗi |
| Phụ thuộc cấu trúc dữ liệu | Consumer giả định output luôn có một kiểu hoặc thứ tự nhất định | Thay đổi kiểu, cấu trúc hoặc thứ tự có thể tạo lỗi hoặc chọn nhầm tài nguyên |
| Phụ thuộc quyền truy cập | Consumer cần quyền đọc state của producer | Khó giới hạn quyền ở mức một output và tăng phạm vi dữ liệu có thể bị lộ |
| Phụ thuộc thời điểm | Consumer chạy trước khi producer tạo hoặc cập nhật output | Plan có thể thất bại, dùng giá trị cũ hoặc cần chạy lại |
| Phụ thuộc vòng đời | Producer không thể thay đổi nếu consumer chưa cập nhật | Triển khai và refactor cần điều phối nhiều nhóm |
| Phụ thuộc dây chuyền | State A đọc B, B đọc C, C lại đọc nhiều state khác | Sự cố hoặc thay đổi lan truyền qua nhiều hệ thống |

Ví dụ, nếu state ứng dụng đọc trực tiếp 15 output từ state mạng, cấu hình ứng dụng đang phụ thuộc vào nhiều chi tiết của mạng. Khi chỉ cần đổi cách tổ chức subnet, nhóm mạng có thể phải phối hợp sửa nhiều consumer.

Một giao diện nhỏ, ổn định làm giảm số lượng liên kết. Consumer nên nhận những thông tin cần thiết cho trách nhiệm của nó, không cần biết toàn bộ resource graph hoặc cấu trúc state nội bộ của producer.

## 5. Quyền truy cập và rủi ro bảo mật khi đọc remote state

State có thể lưu thuộc tính nhạy cảm do provider trả về, kể cả khi một số giá trị đã được đánh dấu sensitive trong cấu hình. Đánh dấu sensitive chủ yếu kiểm soát cách giá trị được hiển thị trong một số đầu ra của Terraform; nó không tự loại bỏ giá trị khỏi state.

Do đó, khi dùng terraform_remote_state, cần cân nhắc rằng quyền đọc state có thể rộng hơn quyền đọc các output được tham chiếu trong mã nguồn. Một consumer chỉ cần subnet ID nhưng có thể phải được cấp quyền đọc đối tượng state chứa nhiều thông tin khác.

Các nguyên tắc bảo vệ:

- Chỉ công bố output không nhạy cảm và thực sự cần cho consumer.
- Không dùng remote state để phân phối mật khẩu, private key, token hoặc secret.
- Giới hạn quyền đọc backend theo danh tính và môi trường.
- Bật mã hóa, kiểm soát truy cập và audit log cho backend.
- Bảo vệ bản sao lưu và phiên bản state như dữ liệu nhạy cảm.
- Tránh in toàn bộ output hoặc state vào log pipeline.

Nếu consumer chỉ cần một giá trị công khai hoặc một mã định danh, hãy cân nhắc công bố giá trị đó qua một hệ thống có thể cấp quyền ở mức hẹp hơn.

## 6. Các cách chia sẻ dữ liệu ngoài remote state

Không phải mọi liên kết giữa các root module đều cần đọc trực tiếp state. Có thể chọn kênh trao đổi dựa trên loại dữ liệu, quyền truy cập và yêu cầu vòng đời.

### Truy vấn tài nguyên bằng data source

Nếu consumer biết một định danh ổn định, nó có thể dùng data source của provider để truy vấn tài nguyên thực tế. Ví dụ:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
~~~

Cách này giúp consumer đọc thuộc tính từ API của nền tảng mà không cần quyền đọc state của producer. Tuy nhiên, consumer vẫn phụ thuộc vào loại tài nguyên, ID và quyền truy vấn API. Data source không tự bảo đảm rằng tài nguyên được tìm thấy thuộc đúng môi trường; cần xác thực định danh và điều kiện lựa chọn.

### Công bố giá trị qua parameter store hoặc cấu hình dùng chung

Một root module có thể công bố các giá trị tích hợp không nhạy cảm vào một kho tham số, registry hoặc hệ thống cấu hình có phân quyền riêng. Ví dụ, AWS Systems Manager Parameter Store có thể lưu VPC ID hoặc subnet ID theo đường dẫn môi trường.

~~~hcl
resource "aws_ssm_parameter" "private_subnet_ids" {
  name  = "/platform/production/network/private-subnet-ids"
  type  = "String"
  value = jsonencode(aws_subnet.private[*].id)
}
~~~

Consumer có thể đọc tham số bằng data source của provider:

~~~hcl
data "aws_ssm_parameter" "private_subnet_ids" {
  name = "/platform/production/network/private-subnet-ids"
}

locals {
  private_subnet_ids = jsondecode(data.aws_ssm_parameter.private_subnet_ids.value)
}
~~~

Kênh công bố này có thể cấp quyền đọc theo tham số hoặc đường dẫn thay vì cấp quyền đọc toàn bộ state. Cần xác định ai chịu trách nhiệm cập nhật giá trị, cách xử lý giá trị cũ và quy trình khi thay đổi định dạng.

### Truyền đầu vào qua pipeline

Pipeline có thể lấy output từ bước triển khai nền tảng rồi truyền giá trị cần thiết vào bước triển khai ứng dụng dưới dạng input hoặc artifact đã kiểm tra. Cách này tạo liên kết rõ trong quy trình release, nhưng artifact cần có nguồn gốc, commit, môi trường và thời hạn sử dụng được xác định.

Không nên truyền secret qua artifact thường hoặc biến pipeline có phạm vi quá rộng. Giá trị nhạy cảm cần đi qua secret manager và danh tính có quyền tối thiểu.

## 7. So sánh các phương thức tích hợp

| Phương thức | Ưu điểm | Ràng buộc cần quản lý |
|---|---|---|
| Module output trong cùng root module | Đồ thị phụ thuộc được Terraform theo dõi trực tiếp; ít cơ chế bàn giao | Cùng root module và cùng state; thay đổi ảnh hưởng cùng phạm vi apply |
| terraform_remote_state | Truy cập root outputs từ state khác; đơn giản với Terraform | Cần đọc backend state; phụ thuộc backend, key và output contract |
| Provider data source | Đọc trạng thái tài nguyên qua API; không cần đọc state producer | Phụ thuộc provider, ID, quyền API và khả năng truy vấn |
| Parameter store/config registry | Có thể cấp quyền theo từng giá trị hoặc namespace; giao diện tách khỏi state | Cần quản lý publish, cập nhật, schema và dữ liệu cũ |
| Pipeline input/artifact | Thể hiện thứ tự giữa các bước và gắn dữ liệu với lần chạy | Cần bảo đảm tính toàn vẹn, nguồn gốc, thời hạn và bảo mật artifact |

Không có phương thức nào phù hợp cho mọi dữ liệu. Chọn phương thức dựa trên quyền truy cập tối thiểu, mức độ ổn định của giao diện, số lượng consumer và cách các thành phần được triển khai.

## 8. Quản lý thứ tự triển khai giữa các state

Terraform chỉ xây dựng đồ thị phụ thuộc trong phạm vi cấu hình mà một lần chạy quản lý. Khi state ứng dụng đọc output từ state mạng, công cụ có thể đọc dữ liệu đó trong quá trình plan, nhưng không tự điều phối toàn bộ vòng đời triển khai của hai root module độc lập.

Vì vậy, quy trình cần xác định thứ tự:

1. Triển khai hoặc cập nhật state nền tảng.
2. Xác minh output đã được cập nhật và có giá trị hợp lệ.
3. Truyền hoặc công bố giao diện cho consumer.
4. Chạy plan của state ứng dụng với dữ liệu mới.
5. Rà soát và apply consumer theo quy trình.
6. Nếu producer thay đổi output không tương thích, dừng consumer và thực hiện kế hoạch chuyển đổi trước.

Có thể điều phối các bước bằng pipeline nhiều stage hoặc workflow orchestration. Cần tránh để một pipeline consumer tự động chạy trước khi producer hoàn thành hoặc khi output chưa sẵn sàng.

## 9. Xử lý thay đổi và lỗi trong hợp đồng output

Khi producer thay đổi output, cần đánh giá tất cả consumer đang sử dụng nó. Một số thay đổi có mức độ ảnh hưởng khác nhau:

| Thay đổi | Mức ảnh hưởng tiềm năng | Cách xử lý |
|---|---|---|
| Thêm output mới | Thường ít ảnh hưởng nếu không đổi output cũ | Công bố và cho consumer nâng cấp khi cần |
| Đổi tên output | Có thể làm consumer hiện tại lỗi | Duy trì output cũ trong giai đoạn chuyển tiếp hoặc cập nhật đồng bộ |
| Đổi kiểu dữ liệu | Có thể làm biểu thức consumer không hợp lệ | Công bố giao diện phiên bản mới và chuyển đổi có kiểm soát |
| Thay đổi ý nghĩa output | Có thể khiến consumer dùng sai tài nguyên | Đổi tên hoặc phiên bản hóa để thể hiện ngữ nghĩa mới |
| Xóa output | Consumer tham chiếu sẽ lỗi | Tìm consumer, cập nhật và chỉ xóa sau khi không còn sử dụng |
| Output tạm thời không có giá trị | Consumer có thể plan/apply thất bại | Xác định điều kiện sẵn sàng và chính sách retry |

Một thay đổi có thể hợp lệ ở producer nhưng vẫn phá vỡ consumer. Do đó, output cần được xem như API: có tài liệu, quy ước tương thích, chủ sở hữu và quy trình thông báo thay đổi.

## 10. Tránh phụ thuộc dây chuyền và phụ thuộc vòng

Một đồ thị liên kết state có thể trở nên khó vận hành nếu các thành phần đọc lẫn nhau theo nhiều hướng:

~~~mermaid
flowchart TD
    A["Network state"] --> B["Application state"]
    A --> C["Security state"]
    C --> B
    B --> D["DNS state"]
    D -. "tham chiếu ngược không cần thiết" .-> A
~~~

Nếu DNS state cần output từ ứng dụng, điều đó có thể hợp lý. Nhưng nếu network state lại cần output từ DNS chỉ để tạo mạng nền tảng, hệ thống có thể hình thành phụ thuộc vòng hoặc buộc triển khai theo thứ tự khó hiểu.

Để giảm coupling:

- Thiết kế hướng phụ thuộc một chiều từ nền tảng đến workload.
- Đưa thông tin dùng chung vào một thành phần nền tảng có giao diện ổn định.
- Không để state nền tảng phụ thuộc vào output của ứng dụng mà nó cung cấp hạ tầng.
- Giảm số output được công bố và số consumer cần đọc.
- Tránh để consumer phụ thuộc trực tiếp vào nhiều tầng state trung gian.
- Khi có nhiều consumer, cân nhắc một registry hoặc parameter store làm điểm công bố chung.

Nếu hai thành phần thực sự cần trao đổi dữ liệu hai chiều, hãy xem xét lại ranh giới sở hữu hoặc tách quy trình thành các giai đoạn. Không nên xử lý bằng cách thêm tham chiếu vòng hoặc phụ thuộc tường minh để ép thứ tự.

## 11. Một ví dụ tích hợp giữa network và application

Giả sử nhóm nền tảng quản lý mạng sản xuất trong state riêng, còn nhóm ứng dụng quản lý máy chủ trong state khác.

**Network root module** tạo VPC và subnet, sau đó công bố một giao diện không chứa secret:

~~~hcl
output "workload_network" {
  description = "Network identifiers for production workloads"
  value = {
    interface_version = 1
    vpc_id             = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
  }
}
~~~

**Application root module** nhận subnet ID từ một nguồn được tổ chức lựa chọn. Nếu dùng terraform_remote_state, consumer có thể đọc output như sau:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source    = "./modules/application"
  subnet_id = data.terraform_remote_state.network.outputs.workload_network.private_subnet_ids[0]
}
~~~

Trước khi chạy ứng dụng, pipeline cần xác minh state mạng đã được triển khai, output có interface_version mà consumer hỗ trợ và subnet ID thuộc đúng môi trường. Consumer chỉ dùng giá trị cần thiết để tạo máy chủ; nó không quản lý lại VPC hoặc subnet.

Nếu chính sách bảo mật không cho phép pipeline ứng dụng đọc toàn bộ state mạng, nhóm có thể công bố subnet ID qua parameter store hoặc artifact có kiểm soát. Quyết định này cần được ghi nhận cùng quyền đọc, chủ sở hữu và quy trình cập nhật.

## 12. Quy trình rà soát một liên kết state

Trước khi cho phép consumer đọc state hoặc dữ liệu từ thành phần khác, hãy kiểm tra:

- Consumer thực sự cần giá trị nào và có thể lấy qua API hoặc parameter store không?
- Output có không nhạy cảm, có tên và kiểu ổn định không?
- Danh tính consumer cần quyền gì ở backend hoặc kho dữ liệu?
- Quyền đó có cho phép đọc thêm dữ liệu nhạy cảm không?
- Producer và consumer được triển khai theo thứ tự nào?
- Điều gì xảy ra nếu producer chưa chạy, output cũ hoặc output bị xóa?
- Thay đổi giao diện có được version hóa và thông báo không?
- Có thể phát hiện consumer nào đang sử dụng output trước khi thay đổi không?
- Có nguy cơ tạo phụ thuộc dây chuyền hoặc vòng phụ thuộc không?
- Có log đủ để truy vết phiên bản producer, consumer và dữ liệu được sử dụng không?

Một liên kết tốt cần có chủ sở hữu ở cả phía cung cấp và tiêu thụ. Khi giao diện thay đổi, hai bên phải có cách phối hợp kiểm thử và triển khai.

## 13. Nguyên tắc thiết kế

- Xem output liên state là hợp đồng tích hợp có chủ sở hữu và quy tắc tương thích.
- Chỉ công bố giá trị không nhạy cảm và thực sự cần cho consumer.
- Hiểu rằng terraform_remote_state có thể yêu cầu quyền đọc toàn bộ state ở backend, không chỉ output được tham chiếu.
- Ưu tiên giao diện nhỏ, ổn định và ít phụ thuộc vào cấu trúc nội bộ.
- Cân nhắc data source hoặc parameter store khi cần quyền đọc hẹp hơn.
- Điều phối thứ tự triển khai giữa các root module bằng pipeline hoặc workflow rõ ràng.
- Tránh phụ thuộc hai chiều, dây chuyền dài và việc nhiều state cùng quản lý một tài nguyên.
- Kiểm tra tính hợp lệ, môi trường và phiên bản giao diện trước khi consumer sử dụng dữ liệu.
- Bảo vệ state, output, artifact và log theo mức độ nhạy cảm của dữ liệu.

Đọc trạng thái liên thành phần là một cách tích hợp hữu ích khi hạ tầng được chia thành nhiều root module. Tuy nhiên, state nên được xem là dữ liệu quản lý nội bộ; những giá trị cần chia sẻ nên được công bố qua giao diện nhỏ, ổn định và có phân quyền phù hợp. Thiết kế như vậy giúp các thành phần phối hợp mà không bị ràng buộc quá chặt vào backend, cấu trúc state hoặc vòng đời triển khai của nhau.
