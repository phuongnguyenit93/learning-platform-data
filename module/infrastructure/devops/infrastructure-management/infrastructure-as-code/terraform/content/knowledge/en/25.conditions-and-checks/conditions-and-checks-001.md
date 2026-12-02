# Phân biệt fmt, validate, validation, precondition, postcondition và check

## 1. Vì sao Terraform có nhiều lớp kiểm tra?

Một cấu hình Terraform cần được kiểm tra ở nhiều thời điểm. Trước khi triển khai, nhóm cần bảo đảm HCL được định dạng nhất quán và cấu hình hợp lệ. Khi người dùng truyền input, cần xác minh dữ liệu đáp ứng các quy tắc của module. Khi Terraform chuẩn bị tạo hoặc đọc resource, cần kiểm tra các giả định về những đối tượng liên quan. Sau khi resource được tạo hoặc đọc, cần xác nhận kết quả đáp ứng điều kiện mong đợi. Ngoài ra, có những điều kiện về sức khỏe hệ thống chỉ có thể đánh giá sau khi các thao tác chính hoàn tất.

Terraform cung cấp các công cụ và cơ chế khác nhau cho từng lớp:

- `terraform fmt`: chuẩn hóa định dạng tệp HCL.
- `terraform validate`: kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình.
- `validation` trong variable block: kiểm tra giá trị đầu vào theo quy tắc do module định nghĩa.
- `precondition`: kiểm tra giả định trước khi Terraform thực hiện thao tác liên quan đến resource hoặc data source.
- `postcondition`: kiểm tra kết quả sau khi resource được tạo/cập nhật hoặc data source được đọc.
- `check` block: đánh giá các điều kiện giám sát ở cấp hệ thống; assertion thất bại tạo cảnh báo nhưng không chặn toàn bộ plan/apply.

Các cơ chế này không thay thế lẫn nhau. Chọn đúng lớp kiểm tra giúp lỗi xuất hiện gần nguyên nhân, thông báo dễ hiểu và giảm nguy cơ triển khai cấu hình sai.

## 2. Bảng phân biệt nhanh

| Cơ chế | Đối tượng kiểm tra | Thời điểm chính | Khi thất bại |
|---|---|---|---|
| `terraform fmt` | Cách trình bày HCL | Khi format hoặc kiểm tra CI | Lệnh báo tệp cần format; không đánh giá logic |
| `terraform validate` | Cú pháp, tham chiếu và cấu trúc cấu hình | Sau khi init dependencies | Lệnh trả lỗi validation cấu hình |
| Variable `validation` | Giá trị input variable | Khi giá trị biến đã có thể đánh giá | Báo lỗi và ngăn tiếp tục plan/apply liên quan |
| `precondition` | Giả định cần đúng trước thao tác | Trước khi tạo/cập nhật resource hoặc đọc data source | Báo lỗi và chặn thao tác liên quan |
| `postcondition` | Kết quả sau thao tác/đọc dữ liệu | Sau khi resource được xử lý hoặc data source được đọc | Báo lỗi; các thao tác phụ thuộc có thể bị chặn |
| `check` block | Điều kiện quan sát/đánh giá ở cấp hệ thống | Trong quá trình plan/apply, thường ở cuối chu kỳ kiểm tra | Cảnh báo; Terraform vẫn tiếp tục |

Cần nhớ:

- `fmt` quan tâm đến hình thức.
- `validate` quan tâm đến tính hợp lệ của cấu hình.
- Variable validation quan tâm đến input.
- Preconditions quan tâm đến giả định trước thao tác.
- Postconditions quan tâm đến kết quả sau thao tác.
- Check blocks quan tâm đến điều kiện giám sát rộng hơn và không phải cổng chặn triển khai.

## 3. terraform fmt: chuẩn hóa cách viết HCL

`terraform fmt` định dạng tệp Terraform theo quy tắc chuẩn của Terraform. Lệnh có thể sắp xếp khoảng trắng, căn chỉnh dấu bằng và trình bày block nhất quán.

Ví dụ trước khi format:

~~~hcl
resource "aws_instance" "web" {
ami="ami-0123456789abcdef0"
instance_type    ="t3.small"
tags={Name="web"}
}
~~~

Sau khi chạy:

~~~bash
terraform fmt
~~~

HCL được trình bày nhất quán hơn:

~~~hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"

  tags = {
    Name = "web"
  }
}
~~~

Lệnh format không chứng minh cấu hình đúng về mặt nghiệp vụ. Một resource có thể được format hoàn hảo nhưng vẫn mở cổng mạng sai, dùng sai CIDR hoặc tham chiếu nhầm subnet.

### Các tùy chọn thường dùng

~~~bash
terraform fmt
terraform fmt -recursive
terraform fmt -check
terraform fmt -check -recursive
terraform fmt -diff
~~~

- Không có `-check`: định dạng và ghi lại tệp nếu cần.
- `-recursive`: đi qua các thư mục con.
- `-check`: chỉ kiểm tra; trả trạng thái không thành công nếu có tệp cần format.
- `-diff`: hiển thị khác biệt định dạng.

Trong CI, thường dùng:

~~~bash
terraform fmt -check -recursive
~~~

Như vậy pipeline có thể yêu cầu contributor format trước khi merge mà không tự sửa working tree của họ.

## 4. terraform validate: kiểm tra cấu hình có hợp lệ không?

`terraform validate` kiểm tra cấu hình Terraform về cú pháp, cấu trúc và tính nhất quán nội bộ. Lệnh có thể phát hiện:

- HCL không hợp lệ.
- Resource hoặc data source có tham chiếu sai.
- Thuộc tính không tồn tại trong schema provider đã cài.
- Argument có kiểu dữ liệu không phù hợp.
- Block hoặc argument không được hỗ trợ.
- Một số lỗi cấu trúc giữa các thành phần cấu hình.

Ví dụ:

~~~bash
terraform init
terraform validate
~~~

Terraform cần provider và module dependencies đã được cài để hiểu schema cấu hình. Trong job kiểm tra tĩnh không cần kết nối backend, có thể dùng:

~~~bash
terraform init -backend=false
terraform validate
~~~

`-backend=false` bỏ qua khởi tạo backend; nó không có nghĩa bỏ qua việc tải provider/module cần cho validate.

### validate không làm gì?

`terraform validate` không:

- Tạo hoặc thay đổi hạ tầng.
- Xác minh credential có quyền tạo resource trên cloud.
- Đảm bảo API cloud đang hoạt động.
- Đọc toàn bộ trạng thái thực tế để xác nhận cấu hình đúng.
- Chứng minh giá trị runtime của mọi input variable là hợp lệ.
- Thay thế `terraform plan` hoặc review plan.

Ví dụ, cấu hình có thể validate thành công nhưng khi plan sẽ lỗi do CIDR không phù hợp với VPC hiện có hoặc credential không có quyền đọc resource. Đây là những vấn đề cần đánh giá ở bước có dữ liệu runtime và tương tác provider.

## 5. Phân biệt validate command và validation block

Hai từ gần giống nhau nhưng là hai cơ chế khác nhau:

- `terraform validate` là lệnh CLI kiểm tra cấu trúc và tính hợp lệ của cấu hình.
- `validation` là block bên trong khai báo input variable để kiểm tra giá trị được truyền vào.

Ví dụ:

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.environment
    )
    error_message = "environment phải là dev, staging hoặc prod."
  }
}
~~~

Lệnh `terraform validate` có thể kiểm tra cấu trúc block và expression. Nhưng việc xác định giá trị `var.environment` thực tế có thuộc danh sách hay không cần có giá trị input trong quá trình plan/apply.

Nếu người dùng truyền:

~~~hcl
environment = "production"
~~~

thì validation thất bại vì `production` không nằm trong danh sách được cho phép. Thông báo lỗi giải thích các giá trị hợp lệ.

## 6. Variable validation: bảo vệ giao diện input

Input variables là giao diện giữa module và người gọi. Nếu module nhận giá trị không hợp lệ, Terraform có thể tạo resource sai hoặc chỉ phát hiện lỗi sau khi gọi API.

Variable validation giúp thể hiện các quy tắc ngay tại nơi khai báo biến.

Ví dụ kiểm tra CIDR IPv4:

~~~hcl
variable "vpc_cidr" {
  description = "Dải CIDR IPv4 của VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là CIDR IPv4 hợp lệ."
  }
}
~~~

Hàm `cidrnetmask` sẽ báo lỗi nếu chuỗi không phải CIDR IPv4 hợp lệ; `can` chuyển lỗi đánh giá thành kết quả boolean để dùng trong điều kiện.

Ví dụ giới hạn số lượng subnet:

~~~hcl
variable "subnet_cidrs" {
  description = "Danh sách CIDR subnet"
  type        = list(string)

  validation {
    condition = length(var.subnet_cidrs) >= 1 && length(var.subnet_cidrs) <= 6
    error_message = "Cần khai báo từ 1 đến 6 subnet CIDR."
  }

  validation {
    condition = alltrue([
      for cidr in var.subnet_cidrs : can(cidrnetmask(cidr))
    ])
    error_message = "Mọi phần tử của subnet_cidrs phải là CIDR IPv4 hợp lệ."
  }
}
~~~

Một variable có thể có nhiều validation block nếu mỗi điều kiện kiểm tra một quy tắc riêng. Tách điều kiện giúp thông báo lỗi dễ hiểu và bảo trì.

### Validation nên kiểm tra điều gì?

- Tập giá trị cho phép.
- Độ dài tên.
- Định dạng CIDR, hostname hoặc mã định danh.
- Giới hạn số lượng.
- Cấu trúc object.
- Quan hệ giữa các thuộc tính trong cùng input.
- Giá trị không được để trống nếu module yêu cầu.

Không nên lặp lại toàn bộ logic provider trong validation. Hãy kiểm tra quy tắc mà module có thể xác định từ input, còn những điều kiện phụ thuộc trạng thái cloud nên được kiểm tra bằng precondition, data source hoặc plan.

## 7. Kiểu dữ liệu và nullable cũng là lớp bảo vệ input

Type constraint kiểm tra hình dạng và kiểu của giá trị:

~~~hcl
variable "instance_config" {
  description = "Cấu hình máy chủ ứng dụng"
  type = object({
    instance_type = string
    subnet_id     = string
    monitoring    = bool
  })
}
~~~

Terraform kiểm tra object được truyền có các thuộc tính và kiểu tương thích. Điều này khác với validation nghiệp vụ: một chuỗi có thể đúng kiểu nhưng không phải giá trị được phép.

Ví dụ, `instance_type = "unknown.large"` vẫn là string hợp lệ về kiểu nhưng có thể không phải instance type tồn tại ở region đã chọn.

Có thể dùng `nullable = false` để không chấp nhận giá trị null:

~~~hcl
variable "environment" {
  type     = string
  nullable = false
}
~~~

Nếu biến có default, cần cân nhắc default có thực sự an toàn cho mọi môi trường hay không. Với giá trị quan trọng như CIDR, account hoặc production deletion policy, yêu cầu caller truyền tường minh thường giúp tránh cấu hình ngoài ý muốn.

## 8. Khi nào validation được đánh giá?

Terraform đánh giá variable validation khi giá trị input đã có thể xác định. Giá trị có thể đến từ:

- Default trong variable block.
- Tệp `.tfvars` hoặc `.auto.tfvars`.
- Đối số `-var` hoặc `-var-file`.
- Biến môi trường `TF_VAR_...`.
- Giá trị được module cha truyền vào child module.

Nếu biểu thức validation phụ thuộc giá trị chưa biết ở thời điểm plan, Terraform có thể trì hoãn việc đánh giá cho đến khi giá trị trở nên xác định.

Validation thất bại là lỗi, vì module không thể tiếp tục an toàn với input không thỏa mãn hợp đồng đã công bố.

Từ Terraform 1.9, variable validation có thể tham chiếu thêm các đối tượng cấu hình khác trong một số trường hợp, thay vì chỉ biến đang được khai báo. Tuy nhiên, khi viết module dùng cho nhiều phiên bản CLI, cần bảo đảm `required_version` phù hợp với cú pháp và khả năng thực sự sử dụng.

## 9. Precondition: kiểm tra giả định trước thao tác

Precondition diễn đạt một điều kiện phải đúng trước khi Terraform thực hiện thao tác với resource hoặc data source. Nó thường nằm trong block `lifecycle`.

Ví dụ, một instance chỉ được phép triển khai khi AMI được chọn có kiến trúc x86_64:

~~~hcl
data "aws_ami" "selected" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.selected.id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = data.aws_ami.selected.architecture == "x86_64"
      error_message = "AMI phải hỗ trợ kiến trúc x86_64."
    }
  }
}
~~~

Precondition được đánh giá trước khi Terraform thực hiện thao tác tương ứng trên resource. Nếu điều kiện sai, Terraform báo lỗi và không thực hiện thao tác đó.

Precondition phù hợp khi điều kiện cần kiểm tra phụ thuộc nhiều hơn một input variable, chẳng hạn:

- Data source trả về đối tượng có trạng thái phù hợp.
- Một subnet thuộc đúng VPC.
- Kích thước volume đáp ứng giới hạn của workload.
- Một feature chỉ được bật khi môi trường hỗ trợ.
- Một resource phụ thuộc vào đầu vào đã tồn tại và đáp ứng yêu cầu.

Không dùng precondition để thay thế mọi variable validation. Nếu điều kiện chỉ liên quan đến input của một biến, đặt validation trong variable block thường giúp thông báo gần nơi khai báo và tái sử dụng hơn.

## 10. Postcondition: kiểm tra kết quả sau thao tác

Postcondition kiểm tra một điều kiện sau khi Terraform tạo/cập nhật resource hoặc đọc data source. Trong resource postcondition, `self` đại diện cho các thuộc tính của chính resource đó.

Ví dụ:

~~~hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.selected.id
  instance_type = var.instance_type

  lifecycle {
    postcondition {
      condition     = self.id != ""
      error_message = "Provider phải trả về instance ID sau khi tạo."
    }
  }
}
~~~

Điều kiện được kiểm tra sau thao tác. Nếu postcondition thất bại, Terraform báo lỗi và có thể chặn các resource phụ thuộc tiếp tục thực hiện.

Cần hiểu một điểm quan trọng: postcondition thất bại không tự động rollback thao tác cloud đã xảy ra. Ví dụ, instance có thể đã được tạo thành công nhưng kết quả không thỏa mãn điều kiện. Nhóm cần điều tra trạng thái thực tế và xử lý theo quy trình phù hợp.

Postcondition phù hợp để xác nhận:

- Provider trả về thuộc tính quan trọng.
- Data source đọc được đối tượng đúng loại hoặc trạng thái.
- Resource sau khi tạo có cấu hình đầu ra mong muốn.
- Một thuộc tính quan trọng của resource không rỗng hoặc nằm trong phạm vi hợp lệ.
- Output được công bố chỉ khi một điều kiện liên quan đã đạt.

## 11. Precondition và postcondition trong data source

Data source đọc thông tin từ đối tượng đã tồn tại. Có thể dùng postcondition để xác nhận kết quả đọc đúng giả định.

Ví dụ:

~~~hcl
data "aws_ami" "selected" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI được truy vấn phải có kiến trúc x86_64."
    }
  }
}
~~~

Nếu data source trả về AMI không đúng kiến trúc, Terraform báo lỗi trước khi resource sử dụng dữ liệu đó tiếp tục.

Có thể dùng precondition trên data source để kiểm tra giả định trước khi đọc, nhưng cần tránh kiểm tra một điều kiện đã được bảo đảm bởi chính cách truy vấn. Chọn điều kiện có giá trị thực tế đối với module.

## 12. Preconditions và postconditions trong output

Output block có thể có precondition để bảo vệ dữ liệu được công bố cho module gọi hoặc người dùng.

Ví dụ:

~~~hcl
output "application_endpoint" {
  description = "DNS endpoint của load balancer"

  value = aws_lb.application.dns_name

  precondition {
    condition     = aws_lb.application.zone_id != ""
    error_message = "Không công bố endpoint khi load balancer chưa có zone ID."
  }
}
~~~

Output precondition được đánh giá khi Terraform tính output. Nếu điều kiện sai, output không được coi là hợp lệ và Terraform báo lỗi.

Điều này hữu ích khi output là hợp đồng giữa các module hoặc giữa các root module. Tuy nhiên, output precondition không thay thế health check của ứng dụng. Có DNS name không chứng minh service đang phục vụ request thành công.

## 13. Khi điều kiện còn unknown

Trong Terraform, một số giá trị chỉ biết sau khi resource được tạo hoặc sau khi provider đọc dữ liệu. Khi điều kiện chứa giá trị chưa xác định tại plan time, Terraform có thể trì hoãn đánh giá.

Ví dụ, `self.id` chỉ có sau khi provider tạo resource. Terraform không thể xác định postcondition này trong giai đoạn lập kế hoạch nếu ID chưa biết.

Cần phân biệt:

- **Known:** Terraform có thể đánh giá điều kiện ngay.
- **Unknown:** Terraform chưa có đủ dữ liệu; điều kiện được trì hoãn đến khi giá trị xuất hiện.
- **False:** điều kiện đã được đánh giá và không đạt; Terraform xử lý theo semantics của cơ chế tương ứng.

Không nên viết điều kiện dựa trên giả định mọi giá trị đều biết ở plan time. Hãy thiết kế thông báo lỗi để người vận hành hiểu điều kiện nào chưa đạt, thay vì đưa ra thông báo mơ hồ.

## 14. Check block: giám sát điều kiện ở cấp hệ thống

Check block được thiết kế cho các assertion mang tính giám sát hoặc kiểm tra rộng hơn một resource cụ thể. Một check có thể chứa một hoặc nhiều assertion và có thể dùng data source để lấy thông tin cần kiểm tra.

Ví dụ kiểm tra endpoint HTTP:

~~~hcl
check "application_health" {
  data "http" "application" {
    url = var.health_check_url
  }

  assert {
    condition     = data.http.application.status_code == 200
    error_message = "Application health endpoint không trả về HTTP 200."
  }
}
~~~

Trong ví dụ, data source HTTP đọc endpoint và assertion kiểm tra status code.

Cần khai báo provider và dependency phù hợp trong cấu hình. Ví dụ chỉ minh họa cách tổ chức check; endpoint, quyền truy cập và khả năng network phải phù hợp với môi trường thực tế.

### Check thất bại không chặn apply

Đây là khác biệt quan trọng nhất so với variable validation, precondition và postcondition.

Khi assertion trong check block thất bại, Terraform tạo cảnh báo nhưng tiếp tục plan/apply. Check phù hợp để quan sát tình trạng hệ thống, phát hiện vấn đề và cung cấp tín hiệu cho người vận hành. Nó không nên là cơ chế duy nhất để ngăn một thao tác nguy hiểm.

Nếu một điều kiện bắt buộc phải đúng trước khi tạo resource, hãy dùng validation hoặc precondition phù hợp. Nếu phải đúng sau khi tạo resource và trước khi các thao tác phụ thuộc tiếp tục, hãy cân nhắc postcondition.

## 15. Check block có thể kiểm tra điều gì?

Check block hữu ích cho những điều kiện không gắn trực tiếp với một resource lifecycle duy nhất:

- Endpoint ứng dụng trả HTTP status mong đợi.
- Một dịch vụ bên ngoài có thể truy cập.
- DNS record phân giải được.
- Một API health endpoint phản hồi.
- Một tài nguyên dùng chung vẫn đáp ứng điều kiện vận hành.
- Một dependency ngoài Terraform có trạng thái mong đợi.

Check block không thay thế hệ thống monitoring chuyên dụng. Check chỉ chạy khi Terraform thực hiện các hoạt động liên quan; nó không tự trở thành một daemon liên tục giám sát service giữa hai lần chạy.

Nếu cần theo dõi liên tục, hãy dùng monitoring/alerting platform. Terraform check có thể bổ sung một số xác minh khi plan/apply, nhưng không thay thế uptime monitoring, synthetic tests hoặc telemetry.

## 16. So sánh mức độ chặn khi điều kiện thất bại

| Cơ chế | Thông báo | Chặn thao tác? | Phạm vi tác động |
|---|---|---|---|
| Variable validation | Error | Có | Input hoặc module sử dụng giá trị không hợp lệ |
| Resource/data precondition | Error | Có | Thao tác liên quan đến đối tượng đó |
| Resource/data postcondition | Error | Có thể chặn các thao tác phụ thuộc tiếp theo | Kết quả resource/data không đạt |
| Output precondition | Error | Output không được coi là hợp lệ | Consumer cần output đó |
| Check assertion | Warning | Không chặn toàn bộ plan/apply | Tín hiệu giám sát và cảnh báo |

Một postcondition thất bại không có nghĩa Terraform tự đảo ngược thay đổi đã xảy ra. Một check thất bại cũng không có nghĩa deployment bị rollback. Cần hiểu rõ hậu quả thực tế và có runbook xử lý.

## 17. Đặt kiểm tra ở đúng lớp

Một cách chọn nhanh:

- Giá trị input có đúng định dạng và nằm trong danh sách cho phép không? Dùng variable validation.
- Cấu hình HCL có cú pháp và tham chiếu hợp lệ không? Dùng `terraform validate`.
- Tệp có theo chuẩn format không? Dùng `terraform fmt`.
- Một giả định phải đúng trước khi tạo resource không? Dùng precondition.
- Provider trả về resource có đáp ứng điều kiện sau thao tác không? Dùng postcondition.
- Muốn kiểm tra endpoint hoặc điều kiện vận hành rộng hơn mà không chặn apply? Dùng check block.

Tránh đặt mọi điều kiện trong check block chỉ vì cú pháp ngắn. Nếu điều kiện là guardrail bắt buộc, check không đủ mạnh vì chỉ phát cảnh báo.

Ngược lại, không nên đặt mọi tín hiệu sức khỏe dịch vụ thành postcondition của resource. Điều đó có thể làm vòng đời resource bị gắn với một hệ thống bên ngoài vốn không được Terraform kiểm soát.

## 18. Ví dụ kết hợp nhiều lớp kiểm tra

Một module triển khai ứng dụng có thể kết hợp các cơ chế:

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "instance_type" {
  description = "Loại EC2 instance"
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]*\\.[a-z0-9]+$", var.instance_type))
    error_message = "instance_type phải có định dạng loại instance hợp lệ."
  }
}

data "aws_ami" "selected" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI được chọn phải hỗ trợ x86_64."
    }
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.selected.id
  instance_type = var.instance_type

  tags = {
    Environment = var.environment
  }

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.instance_type != "t3.nano"
      error_message = "Production không được dùng instance type t3.nano."
    }

    postcondition {
      condition     = self.id != ""
      error_message = "Provider phải trả về instance ID."
    }
  }
}

output "instance_id" {
  description = "ID của instance ứng dụng"
  value       = aws_instance.web.id

  precondition {
    condition     = aws_instance.web.id != ""
    error_message = "Không thể công bố instance ID rỗng."
  }
}
~~~

Ví dụ thể hiện:

1. Variable validation kiểm tra môi trường và định dạng input.
2. Data source postcondition xác nhận AMI đúng kiến trúc.
3. Resource precondition chặn một cấu hình instance không được phép ở production.
4. Resource postcondition kiểm tra provider trả về instance ID.
5. Output precondition bảo vệ giá trị được công bố.

Trong module thực tế, cần dùng danh sách instance type được tổ chức cho phép và kiểm tra khả năng tồn tại theo region. Regex chỉ kiểm tra hình thức tên; nó không chứng minh loại instance thực sự tồn tại hoặc được phép sử dụng.

## 19. Thiết kế error_message hữu ích

Thông báo lỗi là một phần của giao diện module. Một thông báo tốt cần nói rõ:

- Điều kiện nào không đạt.
- Giá trị hoặc quy tắc nào được mong đợi.
- Người dùng cần sửa ở đâu.
- Có giới hạn hoặc lựa chọn hợp lệ nào.

Ví dụ chưa tốt:

~~~hcl
error_message = "Invalid input."
~~~

Thông báo tốt hơn:

~~~hcl
error_message = "environment phải là một trong các giá trị: dev, staging, prod."
~~~

Với precondition:

~~~hcl
error_message = "Subnet được chọn phải thuộc VPC do module network cung cấp."
~~~

Với postcondition:

~~~hcl
error_message = "Load balancer phải trả về DNS name sau khi tạo."
~~~

Với check:

~~~hcl
error_message = "Health endpoint không trả HTTP 200; hãy kiểm tra trạng thái ứng dụng và đường truyền."
~~~

Không đưa access key, token, password, private endpoint nhạy cảm hoặc nội dung state vào error_message. Thông báo có thể xuất hiện trong terminal, CI log hoặc hệ thống quan sát.

## 20. Kết hợp các kiểm tra trong CI/CD

Một pipeline Terraform có thể chia kiểm tra theo giai đoạn:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["terraform fmt -check"]
    B --> C["terraform init -backend=false"]
    C --> D["terraform validate"]
    D --> E["Plan với input test"]
    E --> F["Variable validation / preconditions"]
    F --> G["Review plan"]
    G --> H["Apply sau approval"]
    H --> I["Postconditions"]
    I --> J["Check assertions và cảnh báo"]
~~~

Quy trình tham khảo:

1. Format check bảo đảm HCL nhất quán.
2. Init cài provider/module cần thiết mà không cấu hình backend nếu job chỉ kiểm tra tĩnh.
3. Validate phát hiện lỗi cấu trúc.
4. Plan đánh giá input và các điều kiện có thể xác định.
5. Review xác nhận thay đổi resource.
6. Apply chỉ chạy sau approval theo chính sách môi trường.
7. Postconditions kiểm tra kết quả resource/data.
8. Check blocks cung cấp cảnh báo cho điều kiện vận hành.

Không phải mọi check đều chạy đúng thứ tự như một bước độc lập trong pipeline. Terraform đánh giá custom conditions trong quá trình plan/apply theo dữ liệu sẵn có; sơ đồ chỉ mô tả cách phân lớp trách nhiệm.

CI cần giữ output và log phù hợp để reviewer đọc được cảnh báo. Nếu check thất bại nhưng apply vẫn hoàn tất, pipeline hoặc hệ thống giám sát cần có chính sách xử lý cảnh báo phù hợp với mức rủi ro.

## 21. Kiểm tra khi giá trị chỉ có sau apply

Một số thuộc tính như ID, endpoint hoặc địa chỉ IP chỉ có sau khi resource được tạo. Khi đó:

- Variable validation không phù hợp nếu cần kiểm tra thuộc tính runtime của resource.
- Precondition có thể chưa đánh giá được trước thao tác nếu phụ thuộc giá trị unknown.
- Postcondition phù hợp để kiểm tra thuộc tính sau khi provider trả kết quả.
- Check block có thể thực hiện xác minh bổ sung ở cấp hệ thống.

Ví dụ, Terraform có thể tạo load balancer và nhận DNS name sau apply. Postcondition có thể xác nhận DNS name không rỗng; check block có thể truy cập endpoint để xác minh service trả phản hồi.

Hai kiểm tra này khác nhau: DNS name tồn tại không đảm bảo service khỏe mạnh. Hãy đặt từng điều kiện ở lớp phản ánh đúng ý nghĩa của nó.

## 22. Tránh lạm dụng lifecycle ignore_changes

`ignore_changes` là lifecycle meta-argument để Terraform bỏ qua thay đổi của một số thuộc tính trong quá trình lập kế hoạch cập nhật. Nó không phải một cơ chế kiểm tra.

Ví dụ:

~~~hcl
resource "aws_autoscaling_group" "app" {
  # Các thuộc tính cấu hình khác

  lifecycle {
    ignore_changes = [
      desired_capacity
    ]
  }
}
~~~

Ví dụ này có thể phù hợp nếu một autoscaling controller bên ngoài được giao quyền điều chỉnh `desired_capacity`. Nhưng nó cũng làm Terraform không còn chủ động điều chỉnh thuộc tính đó theo thay đổi cấu hình.

Không dùng `ignore_changes` để che drift chưa hiểu. Hãy xác định controller nào sở hữu thuộc tính, vì sao giá trị thay đổi và ai chịu trách nhiệm khôi phục nếu controller hoạt động sai.

Precondition, postcondition và check có thể bổ sung các guardrail hoặc tín hiệu, nhưng không làm mất tác động của ignore_changes. Thiết kế ownership phải rõ ràng.

## 23. Các lỗi thường gặp khi dùng conditions

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Nhầm fmt với validate | HCL đẹp nhưng cấu hình vẫn sai | Chạy cả format check và validate |
| Nghĩ validate kiểm tra cloud API | Bỏ sót lỗi credential, quyền hoặc resource thực tế | Dùng plan và kiểm tra trong môi trường phù hợp |
| Dùng validation để kiểm tra thuộc tính runtime | Không có đủ dữ liệu input | Dùng precondition/postcondition hoặc check |
| Đặt guardrail bắt buộc trong check | Assertion chỉ cảnh báo, apply vẫn tiếp tục | Dùng validation hoặc precondition |
| Nghĩ postcondition rollback resource | Resource có thể đã được tạo trước khi lỗi xuất hiện | Có runbook điều tra và phục hồi |
| Thông báo lỗi quá chung chung | Người dùng không biết sửa gì | Viết error_message cụ thể |
| Dùng regex thay cho kiểm tra API | Chuỗi đúng hình thức nhưng giá trị không tồn tại | Kết hợp data source/provider hoặc policy |
| Check health endpoint trong mọi plan mà không cân nhắc mạng | Plan phụ thuộc endpoint bên ngoài và có thể cảnh báo do outage | Thiết kế timeout, endpoint và ngữ cảnh chạy phù hợp |
| Dùng ignore_changes để che drift | Mất khả năng quản lý thuộc tính ngoài băng | Xác định controller và ownership rõ ràng |
| Lặp cùng một điều kiện ở nhiều lớp | Tăng độ phức tạp và thông báo mâu thuẫn | Đặt điều kiện ở lớp gần nhất với dữ liệu cần kiểm tra |

## 24. Checklist thiết kế điều kiện

Trước khi thêm một điều kiện, hãy tự hỏi:

**Đối tượng nào cần được kiểm tra?**

- Định dạng HCL?
- Cấu trúc cấu hình?
- Giá trị input?
- Giả định trước thao tác?
- Kết quả sau thao tác?
- Tình trạng hệ thống bên ngoài?

**Điều kiện cần được đánh giá khi nào?**

- Trước plan?
- Khi input đã có giá trị?
- Trước khi resource được tạo?
- Sau khi provider trả kết quả?
- Sau khi các thao tác chính hoàn tất?

**Nếu thất bại thì phải làm gì?**

- Báo lỗi và dừng?
- Chặn một resource và các dependency liên quan?
- Cảnh báo để người vận hành xử lý?
- Có cần rollback thủ công hoặc quy trình phục hồi?

**Thông báo có đủ rõ không?**

- Nêu điều kiện cụ thể.
- Nêu giá trị hợp lệ hoặc trạng thái mong đợi.
- Không tiết lộ secret.
- Chỉ ra vị trí cấu hình cần sửa.

## 25. Ghi nhớ

`terraform fmt` chuẩn hóa cách trình bày HCL; `terraform validate` kiểm tra cấu trúc và tính nhất quán của cấu hình. Variable `validation` kiểm tra input theo quy tắc module. `precondition` xác nhận giả định trước thao tác; `postcondition` xác nhận kết quả sau thao tác hoặc sau khi đọc data source. `check` block đánh giá điều kiện giám sát rộng hơn và chỉ phát cảnh báo khi assertion thất bại, nên không dùng nó làm guardrail bắt buộc.

Hãy đặt điều kiện ở lớp gần nhất với dữ liệu và thời điểm cần kiểm tra. Kết hợp format, validate, plan, custom conditions, review và monitoring phù hợp giúp cấu hình Terraform dễ hiểu, an toàn và có thể vận hành. Luôn nhớ rằng postcondition thất bại không tự rollback thay đổi cloud, còn check thất bại không tự chặn apply.
