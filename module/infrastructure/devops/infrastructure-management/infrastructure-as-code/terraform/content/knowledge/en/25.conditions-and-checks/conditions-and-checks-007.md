# Xử lý điều kiện phụ thuộc dữ liệu chưa biết trước apply

**Chương: Điều kiện và kiểm tra**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi viết điều kiện trong Terraform, không phải mọi giá trị đều có sẵn lúc chạy plan. Nhiều thuộc tính chỉ được provider trả về sau khi tạo resource, hoặc chỉ xác định được khi data source được đọc ở giai đoạn apply. Những giá trị đó được Terraform biểu diễn bằng trạng thái **unknown** (chưa biết).

Nếu một validation hoặc biểu thức điều khiển cần kết quả ngay trong plan nhưng dữ liệu đầu vào vẫn unknown, Terraform có thể trì hoãn đánh giá điều kiện hoặc báo lỗi nếu cần giá trị đó để xác định cấu trúc kế hoạch. Người viết cấu hình cần phân biệt điều kiện có thể chờ đến apply với những quyết định bắt buộc phải biết trước khi Terraform lập đồ thị resource.

Bài học này giải thích unknown values, cách điều kiện được đánh giá qua plan/apply, sự khác nhau giữa variable validation, precondition, postcondition và check block, cùng cách thiết kế biểu thức để tránh lỗi khi dữ liệu chỉ có sau apply.

## 1. Vì sao dữ liệu có thể chưa biết trước apply?

Terraform lập kế hoạch trước khi gọi các thao tác tạo hoặc cập nhật resource. Trong plan, provider có thể biết một số thuộc tính từ cấu hình, nhưng nhiều giá trị chỉ được sinh ra bởi nền tảng đích.

Ví dụ:

- ID của VPC mới.
- IP address hoặc DNS name được cloud cấp tự động.
- ARN hoặc endpoint chỉ có sau khi resource được tạo.
- Thuộc tính do provider đọc từ API khi data source bị trì hoãn.
- Giá trị output của module phụ thuộc vào resource chưa được tạo.
- Dữ liệu phụ thuộc vào một thao tác khác trong cùng graph.

Ví dụ resource:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.180.0.0/16"
}

output "vpc_id" {
  value = aws_vpc.main.id
}
~~~

Terraform biết CIDR vì nó được khai báo trong HCL. Tuy nhiên, VPC ID thường do AWS cấp khi tạo resource, nên ở plan đầu tiên giá trị này có thể chưa biết. Terraform vẫn có thể lập kế hoạch tạo VPC và đánh dấu output là known after apply.

## 2. Unknown không giống null

Trong HCL, **null** là một giá trị có nghĩa cụ thể: không có giá trị hoặc biểu thị sự vắng mặt của một thuộc tính. **Unknown** không phải một giá trị HCL mà người dùng có thể gán trực tiếp; đó là trạng thái Terraform dùng để biểu diễn rằng kết quả chưa thể xác định tại thời điểm hiện tại.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Giá trị đã biết | Terraform có thể tính được ngay | "production", true, 10 |
| null | Không cung cấp hoặc không có giá trị | description = null |
| Unknown | Giá trị sẽ được biết sau khi có thêm kết quả | aws_vpc.main.id trước khi VPC được tạo |

Không dùng null để giả lập unknown. Nếu gán một thuộc tính bằng null, Terraform xử lý nó theo quy tắc của thuộc tính và provider, thường như bỏ qua hoặc không đặt giá trị. Điều đó khác với việc chờ một ID được tạo ở apply.

Tương tự, **try()** hoặc **can()** không biến một giá trị unknown thành giá trị đã biết. Chúng xử lý lỗi biểu thức theo mục đích riêng; unknown không đơn giản là một lỗi có thể bắt rồi thay bằng default.

## 3. Terraform đánh giá biểu thức theo thời điểm

Một biểu thức có thể được tính trong plan nếu mọi dữ liệu cần thiết đã biết. Nếu biểu thức phụ thuộc vào giá trị unknown, kết quả có thể tiếp tục unknown.

Ví dụ:

~~~hcl
locals {
  environment = "production"
  vpc_name    = format("network-%s", local.environment)
}
~~~

Hai giá trị trên có thể được tính trong plan vì đầu vào đều đã biết.

Ngược lại:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.180.0.0/16"
}

locals {
  vpc_reference = aws_vpc.main.id
}
~~~

local.vpc_reference phụ thuộc vào ID do AWS cấp, nên có thể unknown cho đến apply.

Terraform truyền trạng thái unknown qua các biểu thức phụ thuộc. Khi dữ liệu trở nên khả dụng, Terraform có thể đánh giá lại điều kiện hoặc phần kế hoạch đã bị trì hoãn.

## 4. Điều kiện phụ thuộc unknown được xử lý ra sao?

Kết quả của một điều kiện thường phải là boolean true hoặc false. Nếu biểu thức điều kiện vẫn unknown trong plan, Terraform không thể kết luận điều kiện đúng hay sai ở thời điểm đó.

Tùy nơi điều kiện được khai báo, Terraform có thể:

- Trì hoãn đánh giá đến khi các giá trị phụ thuộc được xác định.
- Tiếp tục lập plan với điều kiện chưa được kết luận.
- Báo lỗi nếu kết quả cần thiết để quyết định số lượng hoặc cấu trúc resource phải biết ngay trong plan.

Ví dụ, một precondition của resource có thể chờ đến apply nếu nó phụ thuộc vào output của resource khác. Nhưng count phải có giá trị số đã biết trước khi Terraform có thể tạo các instance tương ứng.

Điểm quan trọng là chọn vị trí kiểm tra phù hợp với thời điểm dữ liệu có sẵn, không cố ép mọi điều kiện phải được đánh giá ngay trong plan.

## 5. Phân biệt các cơ chế kiểm tra trong Terraform

Terraform có nhiều cơ chế để kiểm tra dữ liệu. Chúng khác nhau về nơi khai báo, thời điểm đánh giá và mức độ ảnh hưởng đến plan/apply.

| Cơ chế | Dùng để kiểm tra | Khi điều kiện chưa biết |
|---|---|---|
| Variable validation | Giá trị đầu vào của variable | Có thể trì hoãn nếu giá trị đầu vào còn unknown |
| Resource/data precondition | Điều kiện phải đúng trước khi dùng hoặc tạo đối tượng | Có thể chờ dependency được xác định |
| Resource/data postcondition | Kết quả sau khi đọc hoặc tạo đối tượng | Đánh giá khi kết quả của đối tượng khả dụng |
| Output precondition | Điều kiện để công bố output | Có thể chờ giá trị output |
| Check block | Assertion theo dõi một điều kiện hệ thống | Đánh giá khi dữ liệu cần thiết sẵn sàng; thất bại tạo warning |

Không chọn cơ chế chỉ theo tên gọi. Hãy xác định điều kiện kiểm tra dữ liệu nào, vào thời điểm nào và khi thất bại thì cần chặn thao tác hay chỉ cảnh báo.

Các custom conditions được bổ sung theo từng phiên bản Terraform: precondition và postcondition có từ Terraform 1.2; check block có từ Terraform 1.5. Hãy xác nhận phiên bản CLI của dự án hỗ trợ cú pháp đang dùng trước khi đưa ví dụ vào cấu hình thực tế.

## 6. Variable validation phù hợp với đầu vào đã biết

Variable validation giúp kiểm tra input trước khi Terraform sử dụng nó. Đây là nơi phù hợp với các quy tắc như định dạng tên, phạm vi số, danh sách giá trị được chấp nhận hoặc cấu trúc dữ liệu.

Ví dụ:

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment must be development, staging, or production."
  }
}

variable "instance_count" {
  description = "Number of application instances"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}
~~~

Các điều kiện này chỉ phụ thuộc vào input variable, nên thường có thể đánh giá trong plan khi người gọi đã cung cấp giá trị.

Nếu một module nhận giá trị từ resource output và giá trị đó unknown, validation tương ứng có thể chưa kết luận được cho đến khi giá trị khả dụng. Không nên đặt một điều kiện phụ thuộc vào remote resource vào variable validation chỉ vì nó là nơi dễ viết.

## 7. Precondition: kiểm tra điều kiện trước khi sử dụng resource

Precondition diễn đạt điều kiện phải đúng trước khi Terraform thực hiện hành động liên quan đến resource hoặc data source. Với resource, precondition nằm trong khối lifecycle.

Ví dụ một instance chỉ được tạo trong subnet thuộc VPC dự kiến:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.180.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.180.10.0/24"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.application.id

  lifecycle {
    precondition {
      condition = (
        aws_subnet.application.vpc_id == aws_vpc.main.id
      )
      error_message = "The application subnet must belong to the configured VPC."
    }
  }
}
~~~

Trong plan đầu tiên, VPC ID có thể chưa biết. Precondition phụ thuộc vào hai giá trị được tạo hoặc đọc trong quá trình apply, nên Terraform có thể trì hoãn kiểm tra. Khi các dependency đã sẵn sàng, Terraform đánh giá điều kiện trước khi tạo instance.

Precondition phù hợp với điều kiện mang tính bắt buộc. Nếu điều kiện đã biết là false, Terraform báo lỗi và không tiếp tục thao tác bị bảo vệ bởi precondition.

## 8. Thứ tự đánh giá precondition

Với resource sử dụng count hoặc for_each, Terraform cần xác định instance address trước. Precondition được đánh giá sau khi các instance được xác định và trước khi Terraform thực hiện hành động tương ứng với resource.

Điều này cho phép precondition sử dụng each.key hoặc count.index trong các trường hợp phù hợp.

Ví dụ:

~~~hcl
variable "subnets" {
  type = map(string)
}

resource "aws_subnet" "application" {
  for_each = var.subnets

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value

  lifecycle {
    precondition {
      condition     = can(cidrnetmask(each.value))
      error_message = "Each subnet value must be a valid IPv4 CIDR block."
    }
  }
}
~~~

Ở ví dụ này, CIDR là input đã biết nên điều kiện có thể được đánh giá sớm. Precondition là lớp bảo vệ gần resource, nhưng nếu chỉ kiểm tra định dạng input, variable validation thường làm giao diện module rõ hơn.

Không dùng precondition để thay thế yêu cầu Terraform phải biết for_each keys hoặc count trước plan. Nếu chính các khóa hoặc số lượng instance phụ thuộc vào resource ID chưa biết, Terraform không thể tạo graph ổn định chỉ bằng cách trì hoãn precondition.

## 9. Postcondition: kiểm tra kết quả sau khi đọc hoặc tạo resource

Postcondition kiểm tra kết quả mà resource hoặc data source cung cấp. Với resource, nó nằm trong khối lifecycle và có thể tham chiếu self.

Ví dụ, nhóm yêu cầu database phải báo đúng engine version sau khi tạo:

~~~hcl
resource "aws_db_instance" "application" {
  identifier        = "application-production"
  engine            = "postgres"
  engine_version    = var.engine_version
  instance_class    = "db.t3.medium"
  allocated_storage = 50

  lifecycle {
    postcondition {
      condition     = self.engine_version == var.engine_version
      error_message = "The database engine version does not match the requested version."
    }
  }
}
~~~

Nếu provider chỉ xác định giá trị thực tế sau khi tạo hoặc refresh, postcondition được đánh giá khi kết quả khả dụng. Khi điều kiện sai, Terraform báo lỗi và ngăn các thao tác phụ thuộc tiếp tục như thể resource đã đạt yêu cầu.

Postcondition không phải giao dịch rollback. Nếu resource đã được tạo trước khi postcondition thất bại, Terraform không tự động xóa resource đó để hoàn tác. Người vận hành cần kiểm tra trạng thái thực tế và quyết định bước khắc phục.

## 10. Data source có thể được đọc ở apply

Thông thường Terraform đọc data source trong plan nếu mọi input cần thiết đã biết. Nếu input phụ thuộc vào resource sẽ được tạo hoặc một dependency chưa hoàn tất, Terraform có thể trì hoãn việc đọc data source đến apply.

Ví dụ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.180.0.0/16"
}

data "aws_vpc" "selected" {
  id = aws_vpc.main.id

  lifecycle {
    postcondition {
      condition     = self.cidr_block == "10.180.0.0/16"
      error_message = "The selected VPC must use the approved CIDR block."
    }
  }
}
~~~

VPC ID chỉ có sau khi resource được tạo, nên data source có thể được đọc trong apply. Postcondition kiểm tra dữ liệu provider trả về sau lần đọc đó.

Một data source bị trì hoãn không nhất thiết là lỗi. Tuy nhiên, nó có thể khiến nhiều giá trị downstream unknown trong plan. Hãy kiểm tra graph và dependency để hiểu vì sao data source không thể được đọc sớm hơn.

## 11. Check block dùng cho assertion và cảnh báo

Check block được thiết kế để theo dõi các điều kiện ở phạm vi rộng hơn một resource cụ thể. Nó có thể chứa data block và một hoặc nhiều assert block.

Ví dụ kiểm tra endpoint dịch vụ:

~~~hcl
terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = ">= 3.0.0"
    }
  }
}

check "application_endpoint" {
  data "http" "health" {
    url = var.health_check_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "The application health endpoint did not return HTTP 200."
  }
}
~~~

Check block phù hợp với assertion quan sát hoặc kiểm tra liên tục. Nếu assertion thất bại, Terraform phát cảnh báo nhưng không dùng check block như một rào chắn bắt buộc tương đương precondition hoặc postcondition.

Nếu một điều kiện phải chặn việc tạo resource hoặc công bố output, hãy dùng validation hoặc precondition/postcondition phù hợp. Không dựa vào check block để bảo đảm thao tác bị dừng khi assertion sai.

## 12. Khi điều kiện unknown trong plan, điều gì xảy ra?

Giả sử điều kiện là:

~~~hcl
condition = aws_subnet.application.vpc_id == aws_vpc.main.id
~~~

Nếu cả hai ID chưa được provider trả về, kết quả so sánh cũng unknown. Terraform chưa thể nói điều kiện đúng hoặc sai trong plan.

Nếu điều kiện thuộc precondition của resource phụ thuộc vào hai resource trên, Terraform có thể chờ đến khi dependency được tạo và các giá trị được biết. Khi đó điều kiện được đánh giá trước hành động của resource được bảo vệ.

Ngược lại, nếu unknown được dùng để xác định số lượng resource:

~~~hcl
resource "aws_instance" "application" {
  count = aws_vpc.main.id != "" ? 1 : 0

  ami           = var.ami_id
  instance_type = "t3.micro"
}
~~~

Terraform không thể biết count bằng 0 hay 1 khi VPC ID unknown. Vì count quyết định số resource address phải tạo trong plan, Terraform thường báo lỗi thay vì trì hoãn toàn bộ cấu trúc graph đến apply.

Giải pháp là dùng input đã biết để quyết định số lượng instance, hoặc tách cấu hình thành các bước/module có ranh giới rõ. Không dùng condition hoặc precondition để né giới hạn plan-time của count và for_each.

## 13. count và for_each cần dữ liệu nào đã biết?

Terraform cần biết trước các resource instance sẽ tồn tại để xây dựng dependency graph.

- count cần một số nguyên đã biết trong plan.
- for_each cần map keys hoặc set elements đã biết trong plan.
- Giá trị bên trong map có thể chứa dữ liệu unknown trong nhiều trường hợp, miễn các khóa định danh instance đã biết.

Ví dụ hợp lệ về nguyên tắc:

~~~hcl
variable "subnet_names" {
  type = set(string)
}

variable "subnet_cidrs" {
  type = map(string)
}

resource "aws_vpc" "main" {
  cidr_block = "10.190.0.0/16"
}

resource "aws_subnet" "application" {
  for_each = var.subnet_names

  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidrs[each.key]
}
~~~

Các subnet names đến từ input nên có thể biết trong plan; VPC ID có thể unknown nhưng chỉ là giá trị cấu hình của từng resource.

Nếu subnet_names được lấy từ một resource attribute chỉ có sau apply, Terraform không thể xác định trước số lượng và address của subnet instances. Hãy đưa danh sách định danh thành input đã biết hoặc tổ chức quy trình triển khai thành các giai đoạn.

## 14. Biểu thức điều kiện không tự làm unknown biến mất

Một số hàm HCL thường được dùng để xử lý dữ liệu chưa chắc chắn, nhưng chúng không phải công cụ tổng quát để chuyển unknown thành giá trị cụ thể.

### 14.1. try()

try() trả về kết quả của biểu thức đầu tiên không phát sinh dynamic error:

~~~hcl
locals {
  application_name = try(var.application.name, "default-app")
}
~~~

Nếu var.application.name thực sự thiếu hoặc gây dynamic error, biểu thức sau có thể được chọn. Nhưng nếu giá trị tồn tại mà đang unknown, try() không thể kết luận nó là lỗi để chuyển sang default; kết quả có thể vẫn unknown.

### 14.2. can()

can() trả về boolean cho biết biểu thức có thể được đánh giá mà không phát sinh dynamic error:

~~~hcl
variable "network_cidr" {
  type = string

  validation {
    condition     = can(cidrnetmask(var.network_cidr))
    error_message = "network_cidr must be a valid IPv4 CIDR."
  }
}
~~~

Đây là cách hữu ích để kiểm tra một hàm có chấp nhận input hay không. Nếu biểu thức phụ thuộc vào giá trị unknown, kết quả của can() cũng có thể unknown cho đến khi dữ liệu sẵn sàng.

### 14.3. Conditional expression

Biểu thức điều kiện condition ? true_value : false_value cần đánh giá điều kiện để chọn nhánh. Nếu điều kiện unknown, kết quả thường cũng unknown, trừ trường hợp Terraform có thể xác định kết quả từ các nhánh.

Không dùng conditional expression để che một dependency chưa biết khi kết quả cần cho count, for_each hoặc một quyết định cấu trúc khác trong plan.

## 15. depends_on không làm dữ liệu known sớm hơn

depends_on bổ sung quan hệ thứ tự trong dependency graph. Nó có thể khiến Terraform trì hoãn đọc data source hoặc thao tác cho đến khi dependency hoàn thành, nhưng không làm cho một giá trị chỉ được tạo ở apply trở thành known trong plan.

Ví dụ:

~~~hcl
data "aws_ami" "application" {
  most_recent = true

  filter {
    name   = "name"
    values = ["company-application-*"]
  }

  depends_on = [aws_vpc.main]
}
~~~

Dependency tường minh có thể cần thiết nếu kết quả data source phụ thuộc vào một thay đổi hành vi không thể biểu diễn bằng tham chiếu trực tiếp. Tuy nhiên, dùng depends_on quá rộng có thể làm data source bị đọc muộn hơn và tăng số giá trị unknown trong plan.

Ưu tiên biểu diễn dependency bằng tham chiếu dữ liệu trực tiếp. Chỉ dùng depends_on khi có quan hệ phụ thuộc thực sự mà Terraform không thể suy ra từ expression.

## 16. Chọn đúng nơi đặt điều kiện

Một cách chọn nhanh:

| Câu hỏi cần kiểm tra | Cơ chế nên xem xét |
|---|---|
| Input có đúng định dạng hoặc nằm trong phạm vi không? | Variable validation |
| Điều kiện phải đúng trước khi tạo hoặc dùng resource? | Precondition |
| Kết quả provider trả về có đáp ứng yêu cầu không? | Postcondition |
| Muốn cảnh báo khi một điều kiện hệ thống không đạt? | Check block |
| Output chỉ được công bố khi thỏa điều kiện? | Output precondition |
| Số lượng hoặc danh tính resource phụ thuộc dữ liệu? | Đảm bảo dữ liệu cấu trúc đã biết trong plan; điều kiện không thay thế được yêu cầu này |

Đặt điều kiện gần nơi dữ liệu có ý nghĩa. Input validation nên kiểm tra input; precondition kiểm tra điều kiện trước hành động; postcondition kiểm tra kết quả; check block quan sát điều kiện mà không đóng vai trò chặn apply.

## 17. Thiết kế error_message hữu ích

Thông báo lỗi nên giải thích:

- Điều kiện nào không đạt.
- Giá trị hoặc đối tượng nào liên quan.
- Người vận hành cần kiểm tra hoặc thay đổi điều gì.

Ví dụ:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_count" {
  type = number
}

variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.instance_count >= 2
      error_message = "Production requires at least two application instances for availability."
    }
  }
}
~~~

Điều kiện này chỉ dùng input variables nên có thể được đánh giá trong plan khi các input đã biết. Error message cho biết yêu cầu cụ thể và lý do vận hành.

Tránh thông báo chung chung như "invalid configuration". Với điều kiện phụ thuộc unknown, hãy mô tả rõ điều kiện sẽ được xác minh khi dữ liệu được provider trả về, để người vận hành hiểu vì sao plan chưa kết luận được.

## 18. Tránh điều kiện phụ thuộc vòng

Điều kiện không nên tạo dependency cycle giữa các resource.

Ví dụ về thiết kế có vấn đề:

- Resource A cần output của B để thỏa precondition.
- Resource B lại cần output của A để được tạo.
- Không resource nào có thể được tạo trước để cung cấp giá trị cho resource còn lại.

Terraform không thể giải quyết vòng phụ thuộc bằng cách trì hoãn vô hạn điều kiện. Hãy tách phần dữ liệu dùng chung thành input đã biết, resource nền tảng độc lập hoặc một bước triển khai riêng.

Trước khi thêm precondition dựa trên resource khác, kiểm tra graph xem dependency có một chiều và có thể thực hiện được không.

## 19. Ví dụ tổng hợp: kiểm tra subnet sau khi ID được tạo

Ví dụ sau kết hợp input validation, precondition và postcondition. Các resource được giản lược để tập trung vào thời điểm dữ liệu trở nên known.

~~~hcl
variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

variable "subnet_cidr" {
  type = string

  validation {
    condition     = can(cidrnetmask(var.subnet_cidr))
    error_message = "subnet_cidr must be a valid IPv4 CIDR block."
  }
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  lifecycle {
    postcondition {
      condition     = self.vpc_id == aws_vpc.main.id
      error_message = "The created subnet must belong to the main VPC."
    }
  }
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.application.id

  lifecycle {
    precondition {
      condition = (
        aws_subnet.application.vpc_id == aws_vpc.main.id
      )
      error_message = "The application instance must use a subnet in the main VPC."
    }
  }
}
~~~

Hai input CIDR được kiểm tra ngay vì chúng đã biết. VPC ID và subnet ID có thể unknown trong plan. Postcondition của subnet được đánh giá khi subnet được tạo và dữ liệu provider có sẵn. Precondition của instance được đánh giá khi dependency đã cung cấp các ID cần thiết, trước khi instance được tạo.

Ví dụ minh họa thời điểm đánh giá; trong cấu hình thực tế, cần kiểm tra schema và hành vi của đúng provider version. Nếu thuộc tính provider trả về không thể xác định hoặc API không cung cấp, điều kiện cần được thiết kế dựa trên dữ liệu có thể quan sát đáng tin cậy.

## 20. Lỗi thường gặp khi xử lý unknown values

| Lỗi | Vì sao xảy ra | Hướng xử lý |
|---|---|---|
| Dùng resource ID unknown làm count | Terraform cần biết số instance trước plan | Dùng input đã biết để quyết định count |
| Dùng output unknown làm for_each key | Terraform cần biết instance addresses trước plan | Đưa keys thành input ổn định |
| Dùng null thay cho unknown | Null là giá trị vắng mặt, không phải giá trị chờ provider | Giữ nguyên dependency và đặt điều kiện đúng giai đoạn |
| Dùng try để thay unknown bằng default | Unknown không phải dynamic error | Thiết kế expression theo trạng thái dữ liệu |
| Dùng can để ép điều kiện thành true/false | can cũng có thể trả unknown khi biểu thức unknown | Chọn validation/precondition phù hợp |
| Đặt điều kiện phụ thuộc resource vào input validation | Dữ liệu chưa tồn tại ở thời điểm kiểm tra input | Dùng precondition hoặc postcondition |
| Dùng check để chặn resource | Check failure là warning | Dùng precondition/postcondition cho điều kiện bắt buộc |
| Nghĩ depends_on làm giá trị known trong plan | depends_on chỉ điều khiển thứ tự | Không dùng dữ liệu apply-time cho cấu trúc plan-time |
| Dùng điều kiện tạo dependency cycle | Resource chờ lẫn nhau | Tách dữ liệu nền tảng hoặc chia giai đoạn |
| Apply dù postcondition thất bại | Resource có thể đã được tạo trước khi lỗi được phát hiện | Kiểm tra remote object và khắc phục có chủ đích |

## 21. Quy trình thiết kế điều kiện phụ thuộc dữ liệu unknown

Trước khi thêm điều kiện, hãy làm theo trình tự:

1. Xác định dữ liệu điều kiện cần đọc.
2. Phân loại từng giá trị là known, null hay unknown tại plan.
3. Xác định nguồn tạo ra unknown: resource, data source, module output hay dependency.
4. Xác định quyết định cần kiểm tra là quyết định cấu trúc plan hay điều kiện của một resource cụ thể.
5. Nếu là input đã biết, dùng variable validation.
6. Nếu cần kiểm tra trước hành động của resource, dùng precondition.
7. Nếu cần xác minh kết quả provider trả về, dùng postcondition.
8. Nếu chỉ cần cảnh báo về điều kiện hệ thống, dùng check block.
9. Đảm bảo count và for_each keys được biết trước plan.
10. Kiểm tra dependency graph không có vòng.
11. Đọc plan để xác nhận điều kiện nào đã được đánh giá và điều kiện nào bị trì hoãn.
12. Sau apply, xác minh kết quả thực tế và xử lý mọi điều kiện thất bại.

## 22. Checklist review conditions và unknown values

- [ ] Đã xác định điều kiện đang kiểm tra input, trạng thái trước hành động, kết quả sau hành động hay cảnh báo hệ thống.
- [ ] Đã phân biệt giá trị unknown với null.
- [ ] Đã xác định thời điểm mỗi dependency trở nên known.
- [ ] Không dùng giá trị unknown để xác định count hoặc for_each keys.
- [ ] Variable validation chỉ kiểm tra dữ liệu phù hợp với phạm vi input.
- [ ] Precondition được dùng cho điều kiện bắt buộc trước hành động.
- [ ] Postcondition được dùng để kiểm tra kết quả provider trả về.
- [ ] Check block chỉ dùng cho assertion/cảnh báo, không thay thế gate bắt buộc.
- [ ] Không dùng try/can để che giấu unknown hoặc lỗi cấu hình.
- [ ] depends_on chỉ được thêm khi cần quan hệ thứ tự thực sự.
- [ ] Dependency graph không có cycle.
- [ ] Error message chỉ rõ điều kiện và hướng xử lý.
- [ ] Plan đã được review trước apply.
- [ ] Kết quả sau apply đã được xác minh.

## 23. Kết luận

Terraform dùng unknown values để biểu diễn dữ liệu chưa thể xác định trong plan, thường vì giá trị chỉ có sau khi provider tạo hoặc đọc resource. Unknown khác null và không thể bị biến thành giá trị đã biết chỉ bằng try, can hoặc depends_on.

Hãy đặt điều kiện ở đúng giai đoạn: variable validation cho input, precondition cho yêu cầu trước hành động, postcondition cho kết quả sau khi resource/data source khả dụng và check block cho assertion tạo cảnh báo. Những điều kiện phụ thuộc resource attributes có thể được trì hoãn đến apply, nhưng count và for_each vẫn cần dữ liệu cấu trúc đã biết trong plan.

Khi hiểu rõ thời điểm dữ liệu trở nên khả dụng và giới hạn của từng cơ chế, người viết Terraform có thể kiểm tra các điều kiện phụ thuộc dữ liệu chưa biết mà không làm cấu hình mất khả năng lập kế hoạch hoặc tạo dependency graph không hợp lệ.
