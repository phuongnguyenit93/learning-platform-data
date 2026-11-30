# Đánh dấu output nhạy cảm và kiểm soát nơi kết quả được ghi lại

Output trong Terraform công bố những giá trị mà root module hoặc module gọi cần sử dụng sau khi cấu hình được đánh giá. Output thường dùng để chia sẻ ID, ARN, địa chỉ endpoint, tên tài nguyên hoặc thông tin kết nối giữa các module và giữa các bước triển khai. Một số giá trị có thể chứa bí mật như mật khẩu, token hoặc chuỗi kết nối; vì vậy, người viết cần xác định rõ giá trị nào được phép hiển thị và nơi nào được phép lưu trữ.

Terraform cung cấp thuộc tính **sensitive** để đánh dấu dữ liệu nhạy cảm trong đầu ra hiển thị. Thuộc tính này giúp che giá trị trong một số thông báo CLI, nhưng không mã hóa hoặc tự loại bỏ giá trị khỏi state và plan. Với các giá trị tạm thời cần tránh ghi vào state và plan, Terraform còn hỗ trợ **ephemeral** trong những ngữ cảnh được phép. Hiểu rõ hai cơ chế này giúp thiết kế output an toàn và tránh đưa bí mật vào log, artifact hoặc state dùng chung.

## 1. Output trong Terraform dùng để làm gì?

Khối **output** công bố một biểu thức đã được Terraform đánh giá. Một output thường có tên, giá trị, mô tả và có thể có metadata như **sensitive** hoặc **ephemeral**.

Cú pháp cơ bản:

~~~hcl
output "OUTPUT_NAME" {
  description = "Mô tả giá trị được công bố"
  value       = EXPRESSION
}
~~~

Ví dụ root module tạo một S3 bucket và công bố tên cùng ARN:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-application-logs"
}

output "bucket_name" {
  description = "Tên bucket lưu log ứng dụng"
  value       = aws_s3_bucket.logs.bucket
}

output "bucket_arn" {
  description = "ARN của bucket lưu log ứng dụng"
  value       = aws_s3_bucket.logs.arn
}
~~~

Sau khi apply thành công, Terraform hiển thị các output này và lưu giá trị output của root module trong state. Có thể truy vấn lại bằng:

~~~bash
terraform output
terraform output bucket_name
~~~

Output giúp người vận hành hoặc hệ thống tự động hóa lấy kết quả từ một lần triển khai mà không phải tìm thủ công trong state hoặc gọi API riêng.

### 1.1. Output của root module và child module

Mọi module có thể khai báo output. Tuy nhiên, cách sử dụng có khác nhau:

- **Child module** công bố giá trị cho module gọi nó.
- **Root module** công bố giá trị cho người vận hành, CLI hoặc hệ thống bên ngoài đọc qua Terraform.

Ví dụ child module mạng:

~~~hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID của VPC do module tạo"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách ID subnet riêng"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
~~~

Root module sử dụng output của child module thông qua tên lần gọi module:

~~~hcl
module "network" {
  source = "./modules/network"
}

output "application_vpc_id" {
  value = module.network.vpc_id
}
~~~

Root module có thể công bố lại một giá trị để người dùng hoặc pipeline đọc. Đây cũng là nơi cần quyết định giá trị có nhạy cảm hay không và có nên công bố ra bên ngoài hay không.

### 1.2. Output không phải nơi lưu trữ bí mật chuyên dụng

Output phù hợp với các giá trị cần được công bố như ID, ARN, endpoint hoặc tên tài nguyên. Mật khẩu, private key, access token và chuỗi kết nối có chứa thông tin xác thực nên được giữ trong hệ thống quản lý bí mật phù hợp.

Nếu một hệ thống tiêu thụ cần bí mật, hãy cân nhắc cơ chế cấp phát trực tiếp từ secret manager hoặc một luồng truyền dữ liệu tạm thời. Chỉ tạo output cho bí mật khi có nhu cầu cụ thể, người đọc được giới hạn và nơi lưu trữ được bảo vệ.

## 2. Đánh dấu output nhạy cảm bằng sensitive

Thuộc tính **sensitive = true** đánh dấu output chứa dữ liệu nhạy cảm. Terraform sẽ che giá trị trong những đầu ra CLI được hỗ trợ và hiển thị nhãn **(sensitive value)** hoặc một dạng che tương đương.

Ví dụ:

~~~hcl
variable "database_password" {
  description = "Mật khẩu database được cấp từ hệ thống bí mật"
  type        = string
  sensitive   = true
}

output "database_password" {
  description = "Mật khẩu dùng để kết nối database"
  value       = var.database_password
  sensitive   = true
}
~~~

Khi apply, Terraform có thể hiển thị:

~~~text
database_password = <sensitive>
~~~

Giá trị thật vẫn được dùng trong biểu thức và có thể được truyền tới những thành phần cần nó. Việc đánh dấu sensitive giúp giảm khả năng vô tình hiển thị dữ liệu trong CLI, nhưng không thay thế việc bảo vệ state, plan hoặc quyền truy cập.

### 2.1. Sensitivity được lan truyền qua biểu thức

Nếu một biểu thức sử dụng dữ liệu nhạy cảm, Terraform thường giữ dấu nhạy cảm trên kết quả của biểu thức đó.

Ví dụ:

~~~hcl
variable "database_username" {
  type = string
}

variable "database_password" {
  type      = string
  sensitive = true
}

variable "database_endpoint" {
  type = string
}

locals {
  connection_uri = format(
    "postgresql://%s:%s@%s/app",
    var.database_username,
    var.database_password,
    var.database_endpoint
  )
}

output "database_connection_uri" {
  value     = local.connection_uri
  sensitive = true
}
~~~

Local **connection_uri** chứa mật khẩu nên cần được xem là nhạy cảm. Output đánh dấu **sensitive = true** để công bố đúng mức độ nhạy cảm của giá trị.

Nếu một output tham chiếu dữ liệu nhạy cảm mà không khai báo **sensitive = true**, Terraform thường báo lỗi để người viết xác nhận rằng việc công bố giá trị đó là có chủ đích. Không nên gỡ cảnh báo chỉ để làm cho plan hoặc apply chạy qua.

### 2.2. Truyền sensitivity qua nhiều tầng module

Khi child module công bố một output nhạy cảm, module gọi cần giữ metadata nhạy cảm nếu công bố lại giá trị đó.

Child module:

~~~hcl
variable "service_token" {
  type      = string
  sensitive = true
}

output "service_token" {
  description = "Token được dùng nội bộ bởi dịch vụ"
  value       = var.service_token
  sensitive   = true
}
~~~

Root module:

~~~hcl
variable "service_token" {
  type      = string
  sensitive = true
}

module "service" {
  source = "./modules/service"

  service_token = var.service_token
}

output "service_token" {
  description = "Token dịch vụ"
  value       = module.service.service_token
  sensitive   = true
}
~~~

Việc đánh dấu ở root output là quan trọng vì đây là ranh giới công bố giá trị ra khỏi root module. Nếu giá trị không cần cho người vận hành hoặc hệ thống bên ngoài, không cần tạo root output chỉ để chuyển tiếp nó.

### 2.3. Dùng nonsensitive() một cách có chủ đích

Hàm **nonsensitive(value)** loại bỏ nhãn sensitive khỏi giá trị được truyền vào. Chỉ dùng hàm này khi phần dữ liệu thực sự an toàn để công bố và đã được tách khỏi bí mật.

Ví dụ, nếu một object nhạy cảm chứa cả thông tin công khai lẫn thông tin bí mật, hãy trích xuất trường công khai một cách rõ ràng trước khi công bố:

~~~hcl
variable "database_settings" {
  type = object({
    endpoint = string
    username = string
    password = string
  })
  sensitive = true
}

output "database_endpoint" {
  description = "Endpoint công khai của database"
  value       = nonsensitive(var.database_settings.endpoint)
}
~~~

Chỉ sử dụng cách này nếu endpoint thực sự không phải thông tin cần bảo vệ theo chính sách của hệ thống. Không áp dụng **nonsensitive()** cho toàn bộ object hoặc chuỗi kết nối chỉ để làm mất nhãn sensitive. Việc loại bỏ nhãn không xóa bí mật khỏi state và không làm cho dữ liệu vốn nhạy cảm trở nên an toàn.

## 3. Sensitive không ngăn Terraform lưu giá trị

Đây là điểm quan trọng nhất khi thiết kế output nhạy cảm: **sensitive kiểm soát cách hiển thị, không kiểm soát việc lưu trữ**.

Khi root output có **sensitive = true**, Terraform vẫn có thể lưu giá trị thật trong:

- State local hoặc state của remote backend.
- Plan file được lưu bằng **terraform plan -out=...**.
- Các bản sao lưu state do backend hoặc quy trình vận hành tạo ra.
- Đầu ra có cấu trúc hoặc công cụ được gọi với tùy chọn cho phép đọc giá trị nhạy cảm.

Ví dụ, output mật khẩu được đánh dấu sensitive vẫn xuất hiện trong dữ liệu state cần thiết để Terraform quản lý root output. Người có quyền đọc state có thể tiếp cận dữ liệu đó tùy theo quyền và cách backend lưu trữ.

Vì vậy, cần bảo vệ state như một kho dữ liệu nhạy cảm, ngay cả khi tất cả output có vẻ đã được che trong terminal.

### 3.1. State local và remote backend

Với local backend, state thường nằm trong tệp **terraform.tfstate** trong thư mục làm việc. Tệp này có thể chứa dữ liệu nhạy cảm và không nên commit vào Git.

Với remote backend, state được lưu ở dịch vụ bên ngoài, ví dụ object storage hoặc nền tảng quản lý Terraform. Cần cấu hình:

- Mã hóa khi lưu trữ và truyền tải theo khả năng của backend.
- Quyền đọc/ghi tối thiểu cho người dùng và pipeline.
- Khóa state nếu backend hỗ trợ, tránh nhiều lần ghi đồng thời.
- Versioning hoặc cơ chế backup để khôi phục khi có sự cố.
- Audit log để biết ai đã truy cập hoặc thay đổi state.

Không nên cho mọi thành viên chỉ cần đọc output quyền tải toàn bộ state nếu có cách thiết kế giao diện dữ liệu an toàn hơn. Quyền truy cập state thường rộng hơn quyền xem một output riêng lẻ.

### 3.2. Plan file cũng cần được bảo vệ

Khi chạy:

~~~bash
terraform plan -out=tfplan
~~~

Terraform tạo một plan file có thể chứa dữ liệu đầu vào và giá trị nhạy cảm cần cho quá trình apply. Thuộc tính **sensitive** không có nghĩa plan file đã loại bỏ giá trị đó.

Không commit plan file vào repository. Nếu cần lưu plan để review hoặc chuyển giữa các job CI/CD, hãy dùng artifact có kiểm soát quyền truy cập, thời hạn lưu ngắn và cơ chế mã hóa phù hợp. Xóa artifact theo chính sách sau khi hoàn tất quy trình triển khai.

## 4. Kiểm soát những lệnh có thể hiển thị output

Terraform có các lệnh đọc output ở những định dạng khác nhau. Người vận hành cần biết lệnh nào che giá trị sensitive và lệnh nào có thể trả về giá trị thật.

| Lệnh | Công dụng | Lưu ý với dữ liệu sensitive |
|---|---|---|
| **terraform output** | Hiển thị các output của root module | Che các output được đánh dấu sensitive |
| **terraform output NAME** | Đọc một output cụ thể | Giá trị sensitive được che trong đầu ra thông thường |
| **terraform output -raw NAME** | Trả về giá trị đơn giản như string hoặc number | Có thể in giá trị sensitive ở dạng rõ |
| **terraform output -json** | Xuất các output dưới dạng JSON | Có thể chứa giá trị sensitive ở dạng rõ cùng metadata |
| **terraform state pull** | Đọc state hiện tại | Có thể trả về toàn bộ dữ liệu state, bao gồm bí mật |
| **terraform show -json** | Xuất thông tin state hoặc plan ở dạng JSON | Cần bảo vệ kết quả như dữ liệu nhạy cảm |

Ví dụ:

~~~bash
terraform output
~~~

Lệnh này phù hợp để kiểm tra các output thông thường vì Terraform che các giá trị đã đánh dấu sensitive.

Hai lệnh sau có thể tiết lộ giá trị thật:

~~~bash
terraform output -raw database_password
terraform output -json
~~~

Chỉ chạy chúng trong ngữ cảnh đã được kiểm soát, khi người hoặc tiến trình gọi có quyền đọc bí mật. Tránh chạy trên terminal được ghi lại, phiên chia sẻ màn hình, log CI công khai hoặc hệ thống thu thập lịch sử lệnh.

### 4.1. Không đưa output nhạy cảm vào log

Một lỗi phổ biến là lấy output sensitive rồi in ra để debug:

~~~bash
terraform output -raw database_password
~~~

Nếu shell, terminal hoặc pipeline lưu stdout, mật khẩu có thể bị ghi vào log. Tương tự, các lệnh debug, script trung gian hoặc bước serialize dữ liệu có thể làm lộ giá trị.

Nên:

- Không in secret ra stdout hoặc stderr.
- Không bật shell tracing cho đoạn xử lý secret.
- Không đưa secret vào tên artifact, tên job hoặc thông báo lỗi.
- Hạn chế bật log debug Terraform/provider trong môi trường chứa bí mật.
- Không tải state hoặc plan xuống máy cá nhân nếu không cần.
- Dùng cơ chế secret masking của CI như một lớp hỗ trợ, không coi đó là ranh giới bảo mật duy nhất.

Masking của nền tảng CI có thể không nhận diện được mọi dạng mã hóa, nối chuỗi hoặc biến đổi của secret. Kiểm soát nơi dữ liệu được ghi vẫn là trách nhiệm của thiết kế pipeline.

## 5. Thiết kế output an toàn cho CI/CD

Pipeline thường cần kết quả như ID tài nguyên, endpoint hoặc ARN để truyền sang bước tiếp theo. Những giá trị này thường không phải bí mật, nhưng vẫn cần kiểm soát quyền truy cập và thời gian lưu.

Ví dụ output công bố thông tin hạ tầng không nhạy cảm:

~~~hcl
output "application_endpoint" {
  description = "Endpoint ứng dụng để pipeline kiểm tra sau triển khai"
  value       = aws_lb.application.dns_name
}

output "application_security_group_id" {
  description = "Security group ID của ứng dụng"
  value       = aws_security_group.application.id
}
~~~

Pipeline có thể đọc các output này để chạy smoke test hoặc cập nhật thông tin triển khai. Không nên xuất private key, mật khẩu hoặc token cùng nhóm output tiện dụng đó.

Một quy trình CI/CD an toàn nên phân biệt rõ:

1. **Plan job:** đọc cấu hình, tạo plan và lưu artifact có kiểm soát.
2. **Review/approval:** hiển thị thay đổi cần thiết nhưng tránh đưa giá trị bí mật vào giao diện review.
3. **Apply job:** dùng danh tính có quyền thay đổi hạ tầng, áp dụng plan đã được phê duyệt.
4. **Post-deploy job:** chỉ đọc các output không nhạy cảm cần cho kiểm tra hoặc triển khai ứng dụng.
5. **Secret retrieval:** lấy bí mật trực tiếp từ secret manager bằng danh tính runtime được cấp quyền phù hợp.

Không nên dùng root output làm kênh chuyển mật khẩu từ Terraform sang mọi job. Nếu ứng dụng cần mật khẩu, hãy để ứng dụng hoặc runtime lấy secret từ nơi quản lý bí mật, với quyền và vòng đời riêng.

### 5.1. Output và terraform_remote_state

Data source **terraform_remote_state** cho phép một cấu hình đọc output của một state khác:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "organization-terraform-state"
    key    = "network/dev/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

output "network_vpc_id" {
  value = data.terraform_remote_state.network.outputs.vpc_id
}
~~~

Mẫu này phù hợp để chia sẻ các giá trị như VPC ID hoặc subnet ID giữa các root module. Không nên công bố secret qua remote state output để module khác đọc. Người dùng remote state thường cần quyền truy cập tới state object nền tảng, do đó quyền truy cập có thể cho phép đọc nhiều dữ liệu hơn những output mà cấu hình tiêu thụ.

Nếu nhiều hệ thống cần dùng chung thông tin nhạy cảm, secret manager có kiểm soát truy cập thường là nơi phù hợp hơn remote state.

## 6. Dùng ephemeral output cho giá trị không được ghi vào state và plan

Từ Terraform **1.10.0**, output block trong child module có thể khai báo **ephemeral = true**. Output ephemeral được thiết kế cho giá trị tạm thời không nên được lưu trong state hoặc plan file.

Ví dụ một child module nhận token tạm thời và chuyển nó tới một module khác trong ngữ cảnh hỗ trợ giá trị ephemeral:

~~~hcl
# modules/temporary-credential/variables.tf
variable "session_token" {
  description = "Token phiên làm việc tạm thời"
  type        = string
  sensitive   = true
  ephemeral   = true
}

# modules/temporary-credential/outputs.tf
output "session_token" {
  description = "Token phiên làm việc được chuyển tiếp trong bộ nhớ"
  value       = var.session_token
  sensitive   = true
  ephemeral   = true
}
~~~

Có hai thuộc tính riêng biệt trong ví dụ:

- **sensitive = true** đánh dấu giá trị nhạy cảm khi hiển thị.
- **ephemeral = true** yêu cầu Terraform không ghi giá trị output này vào state và plan.

Output ephemeral chỉ được khai báo trong child module, không phải root module output để đọc bằng lệnh **terraform output**. Giá trị ephemeral cũng chỉ có thể được dùng trong những ngữ cảnh mà Terraform cho phép sử dụng ephemeral value, chẳng hạn truyền tiếp tới input ephemeral của module khác hoặc dùng với các tham số ghi chỉ (write-only) được hỗ trợ.

### 6.1. Sensitive và ephemeral khác nhau thế nào?

| Tiêu chí | sensitive | ephemeral |
|---|---|---|
| Mục đích | Che giá trị trong đầu ra hiển thị được hỗ trợ | Tránh lưu giá trị vào state và plan |
| Giá trị có thể tồn tại trong state | Có | Không đối với giá trị ephemeral |
| Có thể đọc bằng root output | Có, nếu được công bố và có quyền | Không thể khai báo ephemeral root output |
| Phiên bản tối thiểu | Được hỗ trợ rộng rãi trong Terraform | Terraform 1.10.0 |
| Trường hợp dùng | Mật khẩu cần lưu trong state để quản lý resource | Token phiên, dữ liệu tạm thời không được lưu |

Hai thuộc tính có thể được kết hợp. Tuy nhiên, ephemeral không tự thay thế secret manager hoặc kiểm soát quyền runtime. Giá trị vẫn cần được bảo vệ trong thời gian tồn tại và ở những thành phần nhận nó.

Nếu provider hoặc resource chưa hỗ trợ ngữ cảnh ephemeral cần thiết, không thể tùy ý chuyển một giá trị thông thường thành ephemeral để tránh lưu state. Cần kiểm tra khả năng hỗ trợ của Terraform, provider và vị trí sử dụng giá trị.

## 7. Kiểm tra output trước khi công bố

Output là một giao diện công khai của root module hoặc child module. Trước khi thêm output mới, hãy xem xét các câu hỏi sau:

- Giá trị này có thật sự cần cho module gọi, người vận hành hoặc pipeline không?
- Giá trị có chứa mật khẩu, token, private key hoặc thông tin kết nối bí mật không?
- Nếu cần công bố, output đã được đánh dấu **sensitive** chưa?
- Giá trị có bị lưu trong state hoặc plan không?
- Ai có quyền đọc state và plan artifact?
- Có thể lấy giá trị trực tiếp từ secret manager thay vì output không?
- Có thể dùng ephemeral output nếu giá trị tạm thời và mọi ngữ cảnh đều hỗ trợ không?
- Pipeline có ghi giá trị ra stdout, stderr, log hoặc artifact không?

Một output tốt có tên và mô tả rõ ràng, chỉ công bố giá trị cần thiết, có metadata nhạy cảm đúng mức và có chính sách lưu trữ phù hợp.

### 7.1. Ví dụ rà soát một bộ output

Giả sử module triển khai database và ứng dụng. Bộ output sau phân loại theo mức độ nhạy cảm:

~~~hcl
output "database_endpoint" {
  description = "Địa chỉ endpoint database"
  value       = aws_db_instance.main.address
}

output "database_port" {
  description = "Cổng kết nối database"
  value       = aws_db_instance.main.port
}

output "database_password" {
  description = "Mật khẩu database"
  value       = var.database_password
  sensitive   = true
}
~~~

Endpoint và port có thể được công bố cho pipeline hoặc module ứng dụng nếu chính sách hệ thống cho phép. Mật khẩu được đánh dấu sensitive, nhưng vẫn cần cân nhắc có cần root output này hay không. Nếu không cần, hãy bỏ output mật khẩu và để ứng dụng lấy secret trực tiếp từ hệ thống quản lý bí mật.

## 8. Những lỗi thường gặp

### Cho rằng sensitive đã mã hóa giá trị

**sensitive = true** chỉ kiểm soát cách Terraform hiển thị giá trị ở những đầu ra được hỗ trợ. State và plan vẫn có thể chứa giá trị thật. Bảo vệ backend, artifact và quyền đọc dữ liệu là yêu cầu riêng.

### Dùng -raw hoặc -json rồi lưu vào log

Các định dạng này có thể trả về giá trị sensitive ở dạng rõ. Không đưa kết quả vào log hoặc artifact công khai; chỉ sử dụng trong tiến trình được cấp quyền và có cách xử lý dữ liệu phù hợp.

### Công bố lại output child module mà quên sensitive

Nếu output child module nhạy cảm, root output chuyển tiếp cũng cần được đánh dấu sensitive. Nếu giá trị không cần ra ngoài root module, không nên tạo output chuyển tiếp.

### Dùng nonsensitive() để bỏ qua cảnh báo

Việc bỏ nhãn sensitive không thay đổi nội dung bí mật. Chỉ dùng khi giá trị thực sự an toàn để công bố và có lý do rõ ràng.

### Đưa secret vào remote state

Remote state là cơ chế chia sẻ trạng thái, không phải kho bí mật chuyên dụng. Công bố secret ở root output có thể mở rộng phạm vi người hoặc hệ thống có thể đọc được dữ liệu đó.

### Nhầm ephemeral với sensitive

Sensitive che khi hiển thị; ephemeral ngăn lưu giá trị trong state và plan trong những ngữ cảnh được hỗ trợ. Chọn đúng cơ chế theo yêu cầu lưu trữ và vòng đời dữ liệu.

### Bật debug log trong môi trường có bí mật

Log debug của Terraform hoặc provider có thể chứa dữ liệu không nên chia sẻ. Chỉ bật khi cần chẩn đoán, bảo vệ log và tắt sau khi hoàn tất.

## 9. Quy trình thiết kế và vận hành output an toàn

Có thể áp dụng quy trình sau cho mỗi module:

1. Xác định những kết quả module gọi hoặc người vận hành thật sự cần.
2. Ưu tiên output ID, ARN, endpoint và metadata không bí mật.
3. Loại bỏ output chứa secret nếu không cần công bố ra khỏi module.
4. Nếu phải công bố secret, đánh dấu **sensitive = true** ở output và mọi tầng module chuyển tiếp.
5. Đánh giá nơi giá trị được lưu: state, plan, artifact, log và hệ thống remote state.
6. Giới hạn quyền đọc state, mã hóa dữ liệu và đặt thời hạn lưu artifact.
7. Dùng **ephemeral = true** cho giá trị tạm thời khi Terraform phiên bản 1.10+ và các ngữ cảnh sử dụng hỗ trợ.
8. Rà soát các lệnh **terraform output -raw**, **terraform output -json**, **terraform state pull** và các script có thể làm lộ dữ liệu.
9. Kiểm tra plan và apply trong môi trường thử nghiệm; xác nhận output hiển thị đúng mức độ nhạy cảm.
10. Ghi lại hợp đồng output và quyền truy cập cho những hệ thống tiêu thụ.

## 10. Ghi nhớ

**Output** là giao diện để module công bố kết quả. **sensitive = true** giúp che giá trị trong đầu ra hiển thị được hỗ trợ, nhưng giá trị vẫn có thể nằm trong state và plan. Những lệnh như **terraform output -raw**, **terraform output -json** và **terraform state pull** có thể làm lộ giá trị thật, vì vậy cần kiểm soát người gọi và nơi lưu kết quả.

**ephemeral = true** dành cho giá trị tạm thời cần tránh ghi vào state và plan, nhưng chỉ hoạt động trong các ngữ cảnh được Terraform hỗ trợ và chỉ dùng cho output của child module. Khi thiết kế output, hãy công bố tối thiểu, đánh dấu đúng mức độ nhạy cảm, giới hạn quyền truy cập và để secret manager quản lý những bí mật có vòng đời riêng.
