# Khai báo resource và xác định tài nguyên do Terraform quản lý

Resource là khai báo trung tâm để Terraform tạo và quản lý vòng đời của một đối tượng hạ tầng. Một resource có thể đại diện cho máy ảo, mạng, subnet, bucket lưu trữ, bản ghi DNS, database hoặc một thành phần dịch vụ được provider hỗ trợ. Khi đọc một cấu hình, cần xác định resource nào đang đại diện cho đối tượng thực tế, địa chỉ Terraform của nó là gì và state đang liên kết địa chỉ đó với đối tượng nào.

Bài học này hướng dẫn cú pháp khai báo resource, cách chọn provider, cách Terraform nhận diện tài nguyên được quản lý, cách tạo nhiều instance, mô hình phụ thuộc và các quy tắc vòng đời. Bài học cũng trình bày cách tiếp nhận tài nguyên đã tồn tại bằng import và cách đọc plan để phát hiện sai lệch giữa cấu hình với hạ tầng thực tế.

## 1. Resource trong mô hình Terraform

Terraform mô tả hạ tầng bằng cấu hình khai báo. Người viết nêu trạng thái mong muốn; Terraform so sánh cấu hình với state và trạng thái đọc được từ nền tảng, sau đó lập kế hoạch thay đổi.

Một resource có ba thành phần cơ bản:

- **Resource type:** loại đối tượng do provider định nghĩa, ví dụ aws_vpc hoặc aws_instance.
- **Local name:** tên cục bộ do người viết chọn để tham chiếu trong module.
- **Arguments:** các thuộc tính đầu vào dùng để cấu hình đối tượng.

Cú pháp tổng quát:

~~~hcl
resource "RESOURCE_TYPE" "LOCAL_NAME" {
  argument = value
}
~~~

Ví dụ khai báo một VPC:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"

  tags = {
    Name        = "learning-vpc"
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}
~~~

Trong ví dụ:

- **aws_vpc** là resource type do AWS provider cung cấp.
- **main** là local name trong module hiện tại.
- **cidr_block** và **tags** là các arguments.
- Địa chỉ resource trong cấu hình là **aws_vpc.main**.

Resource type và local name kết hợp thành một địa chỉ phải duy nhất trong module. Tên cục bộ không bắt buộc giống tên đối tượng trên cloud. Ví dụ resource có local name **main** có thể tạo VPC có tag Name là **learning-vpc**.

### 1.1. Resource và data source khác nhau thế nào?

Resource block khai báo một đối tượng mà Terraform quản lý vòng đời: tạo, đọc, cập nhật, thay thế hoặc xóa theo khả năng của provider. Data source block dùng để truy vấn thông tin từ đối tượng hoặc hệ thống đã có; bản thân khai báo data source không yêu cầu Terraform tạo hay xóa đối tượng được truy vấn.

Ví dụ tạo một bucket bằng resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs"
}
~~~

Ví dụ tra cứu AMI có sẵn bằng data source:

~~~hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.micro"
}
~~~

Trong ví dụ thứ hai, Terraform đọc AMI qua data source rồi dùng ID đó để cấu hình EC2 instance. AMI được truy vấn không trở thành tài nguyên do cấu hình này tạo và quản lý. Kết quả data source vẫn có thể được ghi nhận trong state để Terraform dùng ở các lần chạy sau; khác biệt nằm ở trách nhiệm vòng đời.

## 2. Provider định nghĩa loại resource được hỗ trợ

Terraform Core điều phối quá trình đọc cấu hình, lập plan và apply. Provider cung cấp schema và các thao tác API dành cho nền tảng cụ thể. Vì vậy, resource type luôn gắn với một provider.

Trước khi khai báo resource, module cần xác định provider và phiên bản cần dùng:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

Khối **required_providers** chỉ ra nguồn plugin và ràng buộc phiên bản. Khối **provider "aws"** cấu hình một instance của provider, ở đây là region AWS.

Khi chạy **terraform init**, Terraform tải provider theo ràng buộc và ghi lựa chọn phiên bản vào **.terraform.lock.hcl**. Nên commit lock file để các môi trường cài cùng lựa chọn provider.

Resource có thể chọn một cấu hình provider cụ thể bằng meta-argument **provider**:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

resource "aws_s3_bucket" "archive" {
  provider = aws.secondary
  bucket   = "example-archive-bucket"
}
~~~

Trong ví dụ này, resource archive sử dụng provider instance có alias **secondary**. Việc chọn đúng provider quan trọng khi một cấu hình quản lý nhiều region hoặc tài khoản.

Thông tin xác thực nên được cung cấp qua profile, biến môi trường, role hoặc cơ chế danh tính phù hợp. Không ghi access key, secret key hay token trực tiếp trong resource hoặc tệp cấu hình được quản lý bằng Git.

## 3. Arguments và attributes của resource

Trong một resource, **argument** là giá trị cấu hình người viết truyền vào; **attribute** là giá trị mà provider công bố để cấu hình khác có thể đọc. Một số thuộc tính có thể vừa là đầu vào vừa được provider chuẩn hóa hoặc trả về sau khi tạo.

Ví dụ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"
}
~~~

Ở đây **cidr_block** là argument cấu hình. Sau khi tạo, provider cũng công bố các thuộc tính như **id**, **arn** và các thông tin khác theo schema của resource.

Có thể dùng thuộc tính của resource làm đầu vào cho resource khác:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}
~~~

**aws_vpc.main.id** là tham chiếu tới thuộc tính ID của VPC. Giá trị này do provider trả về sau khi tạo hoặc đọc VPC.

Không phải mọi argument đều có thể thay đổi tại chỗ. Provider định nghĩa thuộc tính nào có thể cập nhật, thuộc tính nào cần thay thế resource và thuộc tính nào chỉ được đọc. Hãy đọc tài liệu schema của resource type và kiểm tra plan trước khi apply.

## 4. Địa chỉ resource và cách Terraform nhận diện tài nguyên

Terraform dùng địa chỉ để phân biệt từng đối tượng được quản lý. Địa chỉ cơ bản của resource có dạng:

~~~text
RESOURCE_TYPE.LOCAL_NAME
~~~

Ví dụ:

~~~text
aws_vpc.main
aws_subnet.application
aws_instance.web
~~~

Nếu resource nằm trong child module, địa chỉ có thêm tiền tố module:

~~~text
module.network.aws_vpc.main
module.compute.aws_instance.web
~~~

Nếu resource sử dụng **count**, địa chỉ của từng instance có chỉ số:

~~~text
aws_instance.web[0]
aws_instance.web[1]
~~~

Nếu resource sử dụng **for_each**, địa chỉ chứa khóa:

~~~text
aws_instance.service["api"]
aws_instance.service["worker"]
~~~

Địa chỉ đầy đủ là định danh Terraform dùng trong state, lệnh state, import và refactor. Khi đổi local name hoặc chuyển resource sang module khác, địa chỉ thay đổi; Terraform có thể hiểu đó là resource cũ bị xóa và resource mới cần tạo nếu không khai báo việc di chuyển địa chỉ.

### 4.1. Local name và tên thực tế trên nền tảng

Hai tên sau có ý nghĩa khác nhau:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-app-logs-2026"
}
~~~

- **aws_s3_bucket.application_logs** là địa chỉ Terraform.
- **company-app-logs-2026** là tên bucket thực tế trên AWS.

Đổi local name có thể làm thay đổi địa chỉ trong state mà không nhất thiết phải đổi tên bucket. Đổi argument **bucket** có thể làm thay đổi định danh đối tượng và có thể buộc provider thay thế resource, tùy schema.

Không nên nhầm tên trong state với tên hiển thị hoặc tên thực tế trên nền tảng.

## 5. State xác định tài nguyên nào đang được Terraform quản lý

State là dữ liệu Terraform dùng để liên kết địa chỉ resource trong cấu hình với đối tượng thực tế trên nền tảng. State cũng lưu các thuộc tính và metadata cần thiết cho những lần plan/apply tiếp theo.

Ví dụ, sau khi apply resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs-2026"
}
~~~

State sẽ có một địa chỉ tương ứng là **aws_s3_bucket.logs** và thông tin định danh bucket được provider trả về.

Có thể xem các địa chỉ đang được quản lý:

~~~bash
terraform state list
~~~

Xem chi tiết một resource:

~~~bash
terraform state show aws_s3_bucket.logs
~~~

State giúp Terraform biết resource nào thuộc phạm vi quản lý của root module và backend hiện tại. Nếu một đối tượng tồn tại trên cloud nhưng chưa có liên kết trong state, Terraform không tự động biết rằng đối tượng đó thuộc về resource block mới khai báo.

### 5.1. Cấu hình, state và hạ tầng thực tế

Ba thành phần này có vai trò khác nhau:

| Thành phần | Nội dung | Vai trò |
|---|---|---|
| Configuration | Resource block và các giá trị mong muốn | Mô tả hạ tầng cần có |
| State | Địa chỉ Terraform và thông tin liên kết với đối tượng thực tế | Theo dõi những đối tượng Terraform đang quản lý |
| Remote infrastructure | Các đối tượng đang tồn tại trên nền tảng | Trạng thái thực tế của hệ thống |

Khi chạy plan, Terraform dùng cấu hình và state, đồng thời provider đọc trạng thái từ hệ thống đích theo quy trình refresh. Từ đó Terraform xác định khác biệt và đề xuất thao tác.

Với một đối tượng đã tồn tại, Terraform theo dõi nó như managed resource khi resource address trong cấu hình được liên kết với đối tượng đó trong state. Một resource block mới cũng có thể mô tả đối tượng chưa được tạo; plan sẽ đề xuất tạo nó và state bắt đầu theo dõi sau khi apply thành công. Chỉ nhìn thấy một resource trong cloud console chưa đủ để kết luận Terraform đang quản lý nó.

### 5.2. Một đối tượng nên được quản lý bởi một địa chỉ

Không nên liên kết cùng một đối tượng thực tế với nhiều địa chỉ resource độc lập. Nếu hai resource address cùng đại diện một bucket hoặc một máy ảo, các lần plan/apply có thể xung đột, gây cập nhật ngoài dự kiến hoặc xóa nhầm đối tượng.

Nếu muốn chuyển quyền quản lý từ địa chỉ này sang địa chỉ khác, hãy dùng quy trình refactor địa chỉ hoặc state move phù hợp, không khai báo trùng đối tượng.

## 6. Tạo nhiều resource bằng count và for_each

Khi cần nhiều đối tượng cùng loại, Terraform hỗ trợ hai meta-argument **count** và **for_each**.

### 6.1. Dùng count khi các instance có thể định danh bằng chỉ số

~~~hcl
variable "web_instance_count" {
  type    = number
  default = 2
}

resource "aws_instance" "web" {
  count         = var.web_instance_count
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = format("web-%02d", count.index + 1)
  }
}
~~~

Terraform tạo số lượng instance theo biến **web_instance_count**. Mỗi instance được truy cập qua **count.index**, bắt đầu từ 0.

Địa chỉ resource sẽ có dạng:

~~~text
aws_instance.web[0]
aws_instance.web[1]
~~~

Count phù hợp khi các instance tương đối đồng nhất và chỉ số là cách định danh chấp nhận được. Khi giảm số lượng, Terraform có thể loại bỏ các instance ở cuối danh sách chỉ số; nếu danh sách đầu vào thay đổi thứ tự, địa chỉ theo chỉ số có thể gắn với cấu hình khác.

### 6.2. Dùng for_each khi mỗi instance có khóa ổn định

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    ami_id        = string
  }))
}

resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
~~~

Dữ liệu đầu vào:

~~~hcl
services = {
  api = {
    instance_type = "t3.small"
    ami_id        = "ami-0123456789abcdef0"
  }

  worker = {
    instance_type = "t3.medium"
    ami_id        = "ami-0abcdef0123456789"
  }
}
~~~

Terraform tạo hai instance với địa chỉ:

~~~text
aws_instance.service["api"]
aws_instance.service["worker"]
~~~

**for_each** phù hợp khi từng đối tượng có tên hoặc khóa ổn định. Thêm một khóa tạo instance mới; xóa một khóa khỏi map khiến Terraform dự kiến xóa instance tương ứng.

Các khóa của **for_each** phải xác định được tại thời điểm plan. Không dùng giá trị chưa biết sau apply làm khóa. Tập hợp khóa cũng không được nhạy cảm vì Terraform cần dùng chúng để xác định địa chỉ instance và có thể hiển thị chúng trong plan.

### 6.3. Chọn count hay for_each

| Tiêu chí | count | for_each |
|---|---|---|
| Định danh instance | Chỉ số 0, 1, 2... | Khóa map hoặc phần tử set |
| Phù hợp với | Nhiều instance gần như giống nhau | Các instance có tên hoặc cấu hình riêng |
| Thêm instance | Thay đổi số lượng | Thêm khóa |
| Rủi ro khi xóa giữa danh sách | Chỉ số có thể làm dịch chuyển định danh logic | Khóa còn lại ổn định hơn |
| Tham chiếu | resource.name[index] | resource.name["key"] |

Nên ưu tiên **for_each** khi mỗi tài nguyên có định danh nghiệp vụ ổn định. Dùng **count** khi số lượng là thuộc tính chính và các instance có thể được quản lý theo chỉ số.

## 7. Đồ thị phụ thuộc giữa các resource

Terraform xây dựng dependency graph từ các tham chiếu trong cấu hình. Nếu resource B cần thuộc tính của resource A, Terraform hiểu A phải được xử lý trước B.

Ví dụ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}

resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = aws_vpc.main.id
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]
}
~~~

Luồng phụ thuộc được suy ra:

~~~mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.application"]
    VPC --> SG["aws_security_group.application"]
    SUBNET --> EC2["aws_instance.application"]
    SG --> EC2
~~~

Terraform có thể tạo subnet và security group sau VPC. EC2 chỉ được tạo khi subnet và security group đã có ID. Những resource không phụ thuộc lẫn nhau có thể được xử lý song song theo giới hạn song song của Terraform.

### 7.1. Phụ thuộc ngầm và depends_on

Tham chiếu thuộc tính tạo ra phụ thuộc ngầm (implicit dependency). Đây là cách nên dùng vì nó thể hiện quan hệ dữ liệu thực tế:

~~~hcl
vpc_id = aws_vpc.main.id
~~~

Trong một số trường hợp, có quan hệ thứ tự nhưng resource không đọc thuộc tính của resource kia. Khi đó có thể khai báo phụ thuộc tường minh bằng **depends_on**. Ví dụ dưới đây giả định module đã khai báo resource attachment được tham chiếu:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

Chỉ dùng **depends_on** khi cần thiết. Khai báo quá nhiều phụ thuộc tường minh khiến Terraform phải chờ những thao tác không cần thiết và có thể làm nhiều giá trị chỉ xác định được ở apply thay vì plan.

## 8. Điều chỉnh vòng đời resource bằng lifecycle

Khối **lifecycle** chứa các quy tắc ảnh hưởng đến cách Terraform tạo, cập nhật, thay thế hoặc xóa resource. Các quy tắc này không thay thế việc review plan.

### 8.1. create_before_destroy

Mặc định, nếu thay đổi buộc phải thay thế resource, thứ tự có thể là xóa resource cũ rồi tạo resource mới. **create_before_destroy = true** yêu cầu Terraform cố gắng tạo resource mới trước khi xóa resource cũ:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Cách này có thể giảm thời gian gián đoạn, nhưng chỉ khả thi nếu nền tảng cho phép hai đối tượng cùng tồn tại trong lúc thay thế. Ví dụ, tên resource duy nhất hoặc giới hạn quota có thể khiến việc tạo trước thất bại.

### 8.2. prevent_destroy

**prevent_destroy = true** làm Terraform báo lỗi khi một kế hoạch định xóa hoặc thay thế resource trong khi khai báo này còn hiện diện:

~~~hcl
resource "aws_db_instance" "production" {
  identifier = "production-db"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Đây là lớp bảo vệ bổ sung cho các resource quan trọng. Nó không thay thế backup, quyền IAM, phê duyệt thay đổi hoặc kiểm tra plan. Khi xóa hẳn resource block khỏi cấu hình, quy tắc lifecycle cũng không còn để bảo vệ resource trong lần plan đó; do vậy không nên coi **prevent_destroy** là cơ chế khóa xóa tuyệt đối.

### 8.3. ignore_changes

**ignore_changes** yêu cầu Terraform bỏ qua một số thuộc tính khi so sánh thay đổi trong quá trình cập nhật:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "application"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScanned"]
    ]
  }
}
~~~

Ví dụ này cho phép một hệ thống khác cập nhật tag **LastScanned** mà Terraform không cố đưa tag đó trở về giá trị trong cấu hình khi cập nhật resource.

Chỉ bỏ qua các thuộc tính có chủ đích. Nếu dùng **ignore_changes = all**, Terraform sẽ không đề xuất cập nhật các thuộc tính của resource sau khi tạo, khiến drift có thể bị che khuất. Hãy ghi rõ hệ thống nào chịu trách nhiệm cho thuộc tính được bỏ qua và cách kiểm soát giá trị đó.

### 8.4. precondition và postcondition

Lifecycle có thể chứa các điều kiện kiểm tra trước và sau thao tác. **precondition** kiểm tra giả định cần đúng trước khi Terraform thực hiện thao tác; **postcondition** kiểm tra kết quả sau khi provider đọc hoặc tạo resource.

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = length(var.bucket_name) >= 3
      error_message = "Tên bucket phải có ít nhất 3 ký tự."
    }

    postcondition {
      condition     = self.bucket == var.bucket_name
      error_message = "Tên bucket được provider trả về không khớp cấu hình."
    }
  }
}
~~~

**self** trong postcondition tham chiếu thuộc tính của chính resource đang khai báo. Các điều kiện giúp chuyển giả định thành kiểm tra có thông báo cụ thể, nhưng không thay thế kiểm tra đầy đủ về quy tắc đặt tên hoặc chính sách của nền tảng.

## 9. Import tài nguyên đã tồn tại vào Terraform

Trong môi trường thực tế, có thể có resource được tạo thủ công hoặc bởi hệ thống khác. Muốn Terraform tiếp quản resource đó, cần liên kết đối tượng hiện tại với một resource address trong state thông qua import.

Trước khi import:

1. Xác định chính xác đối tượng và định danh mà provider dùng để import.
2. Viết resource block mô tả cấu hình mong muốn.
3. Xác nhận resource chưa được liên kết với một địa chỉ khác trong state.
4. Kiểm tra tài liệu import của provider vì mỗi resource type có thể dùng định dạng ID khác nhau.
5. Sao lưu state và review thay đổi trước khi thực hiện.

### 9.1. Dùng import block

Từ Terraform 1.5, có thể khai báo import block trong cấu hình:

~~~hcl
resource "aws_s3_bucket" "existing_logs" {
  bucket = "company-existing-logs"
}

import {
  to = aws_s3_bucket.existing_logs
  id = "company-existing-logs"
}
~~~

Khi chạy **terraform plan**, Terraform hiển thị kế hoạch import. Sau khi review, **terraform apply** thực hiện import và ghi liên kết vào state. Resource block cần mô tả cấu hình mong muốn; sau import, plan có thể đề xuất thay đổi nếu cấu hình chưa khớp với đối tượng hiện tại.

Import block phù hợp khi muốn lưu quy trình tiếp nhận tài nguyên trong repository và review như một thay đổi cấu hình.

### 9.2. Dùng lệnh terraform import

Có thể dùng lệnh CLI:

~~~bash
terraform import aws_s3_bucket.existing_logs company-existing-logs
~~~

Lệnh này liên kết đối tượng hiện tại với địa chỉ **aws_s3_bucket.existing_logs** trong state. Lệnh CLI import không tự sinh resource block đầy đủ; người vận hành vẫn cần viết cấu hình tương ứng.

Sau khi import, chạy:

~~~bash
terraform plan
~~~

Đọc kỹ mọi thay đổi Terraform đề xuất. Nếu cấu hình khác với trạng thái thực tế, Terraform có thể đề xuất cập nhật hoặc thay thế resource. Không apply cho tới khi hiểu và chấp nhận kế hoạch.

### 9.3. Một đối tượng chỉ import vào một địa chỉ

Không import cùng một đối tượng thực tế vào nhiều resource address khác nhau. Điều đó tạo ra hai liên kết quản lý độc lập cho cùng một đối tượng và có thể dẫn đến xung đột.

Nếu cần đổi địa chỉ resource sau khi import, dùng quy trình refactor state phù hợp, chẳng hạn **moved block** hoặc lệnh **terraform state mv**, và review plan sau khi thay đổi.

## 10. Refactor địa chỉ resource bằng moved block

Khi đổi tên local name hoặc chuyển resource vào module, địa chỉ Terraform thay đổi. Nếu không báo cho Terraform biết đây là cùng một resource, plan có thể đề xuất xóa địa chỉ cũ và tạo địa chỉ mới.

Ví dụ ban đầu:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs"
}
~~~

Sau đó chuyển resource vào module **storage**. Có thể dùng moved block ở root module:

~~~hcl
moved {
  from = aws_s3_bucket.logs
  to   = module.storage.aws_s3_bucket.logs
}
~~~

Mục tiêu của moved block là thông báo địa chỉ cũ và mới đại diện cho cùng một đối tượng được quản lý. Cấu hình resource đích phải tồn tại và tương thích. Khi plan, Terraform thể hiện thao tác chuyển địa chỉ thay vì tạo mới hoặc xóa đối tượng chỉ vì thay đổi cách tổ chức mã.

Giữ lại moved block trong thời gian cần hỗ trợ nâng cấp từ phiên bản cấu hình cũ. Với các dự án chia sẻ module, việc lưu lịch sử di chuyển giúp người dùng module nâng cấp an toàn hơn.

## 11. Phát hiện drift và đọc kế hoạch thay đổi

Drift là sai lệch giữa cấu hình Terraform, state và trạng thái thực tế trên nền tảng. Drift có thể xuất hiện khi người dùng chỉnh sửa thủ công, hệ thống tự động khác thay đổi resource hoặc một thao tác bên ngoài Terraform cập nhật thuộc tính.

Chạy plan thông thường:

~~~bash
terraform plan
~~~

Terraform làm mới thông tin từ provider theo quy trình refresh và so sánh với cấu hình để tạo kế hoạch. Các thao tác thường gặp trong plan:

| Ký hiệu | Ý nghĩa |
|---|---|
| **+** | Tạo resource |
| **~** | Cập nhật resource tại chỗ |
| **-** | Xóa resource |
| **-/+** | Thay thế resource |
| **<=** | Đọc data source |

Khi phát hiện drift, hãy xác định nguyên nhân trước khi apply:

- Nếu thay đổi bên ngoài là hợp lệ và cần được giữ lại, cập nhật cấu hình hoặc điều chỉnh quyền sở hữu thuộc tính.
- Nếu thay đổi bên ngoài không được phép, đánh giá kế hoạch để đưa hạ tầng trở về trạng thái mong muốn.
- Nếu resource bị xóa ngoài Terraform, plan có thể đề xuất tạo lại.
- Nếu thuộc tính bị thay đổi và có thể cập nhật tại chỗ, plan có thể đề xuất một thao tác update.

Có thể dùng chế độ refresh-only để xem và cập nhật state theo trạng thái thực tế mà không yêu cầu Terraform thay đổi hạ tầng nhằm khớp cấu hình:

~~~bash
terraform plan -refresh-only
terraform apply -refresh-only
~~~

Refresh-only hữu ích khi muốn ghi nhận những thay đổi bên ngoài vào state sau khi đã xác minh chúng được chấp nhận. Nó không tự sửa cấu hình và không giải quyết nguyên nhân gây drift. Sau đó, chạy plan thông thường để xem cấu hình còn khác với hạ tầng thực tế ở điểm nào.

## 12. Quy trình làm việc an toàn với resource

Một quy trình có kiểm soát nên gồm:

1. Khai báo provider và ràng buộc phiên bản.
2. Viết resource block với arguments cần thiết và tên cục bộ dễ hiểu.
3. Dùng tham chiếu thuộc tính để thể hiện phụ thuộc giữa các resource.
4. Chọn **count** hoặc **for_each** theo cách định danh instance.
5. Dùng lifecycle meta-arguments khi có yêu cầu vận hành cụ thể.
6. Chạy **terraform fmt** và **terraform validate**.
7. Chạy **terraform plan**, kiểm tra tài khoản, region, địa chỉ và thao tác dự kiến.
8. Review các thay đổi tạo, cập nhật, thay thế và xóa; chỉ apply khi đã hiểu tác động.
9. Bảo vệ state, dùng remote backend và khóa state khi nhiều người cùng làm việc.
10. Theo dõi drift và kiểm tra plan định kỳ.

Với resource quan trọng như database, network hoặc bucket chứa dữ liệu, cần bổ sung backup, quyền truy cập tối thiểu, quy trình phê duyệt và kiểm soát phục hồi. Lifecycle meta-arguments chỉ là một phần của mô hình bảo vệ.

## 13. Những lỗi thường gặp

### Nhầm local name với tên đối tượng thực tế

Local name chỉ tạo địa chỉ trong Terraform. Tên thực tế thường nằm trong argument của resource. Đổi một bên không đồng nghĩa đổi bên còn lại.

### Cho rằng khai báo resource tự động tiếp quản đối tượng đã tồn tại

Nếu state chưa liên kết resource address với đối tượng thực tế, Terraform có thể dự kiến tạo đối tượng mới. Dùng import để tiếp nhận tài nguyên có sẵn.

### Import cùng một đối tượng nhiều lần

Mỗi đối tượng cần một địa chỉ quản lý duy nhất. Kiểm tra state trước khi import và dùng moved block hoặc state move khi refactor.

### Dùng count cho tập tài nguyên có định danh riêng

Khi các instance có tên nghiệp vụ ổn định, **for_each** thường giúp địa chỉ rõ ràng hơn và giảm rủi ro thay đổi do thứ tự danh sách.

### Dùng depends_on cho mọi quan hệ

Ưu tiên tham chiếu thuộc tính để Terraform suy ra phụ thuộc. Chỉ thêm **depends_on** khi quan hệ thứ tự không thể thể hiện bằng dữ liệu.

### Bật prevent_destroy nhưng nghĩ resource được bảo vệ tuyệt đối

**prevent_destroy** chỉ có hiệu lực khi resource block với lifecycle rule còn trong cấu hình. Cần kết hợp backup, quyền nền tảng, review plan và quy trình phê duyệt.

### Bỏ qua drift bằng ignore_changes quá rộng

Chỉ bỏ qua thuộc tính do một hệ thống khác chịu trách nhiệm cập nhật. Nếu bỏ qua toàn bộ thay đổi, cấu hình có thể không còn phản ánh đúng hạ tầng.

### Apply mà chưa xem thao tác thay thế hoặc xóa

Plan có thể chứa thao tác ảnh hưởng dữ liệu hoặc gây gián đoạn. Kiểm tra nguyên nhân, tác động và phương án phục hồi trước khi thực thi.

## 14. Ghi nhớ

Resource block mô tả một đối tượng hạ tầng mà Terraform cần quản lý. Provider định nghĩa loại resource và thao tác API; local name cùng resource type tạo nên địa chỉ; state liên kết địa chỉ đó với đối tượng thực tế. Các tham chiếu thuộc tính tạo phụ thuộc ngầm, còn **count** và **for_each** giúp quản lý nhiều instance theo chỉ số hoặc khóa ổn định.

Khi gặp một resource trong cấu hình, hãy xác định provider, địa chỉ, đối tượng thực tế, state ownership, dependencies và lifecycle. Trước mỗi lần apply, đọc plan để biết Terraform định tạo, cập nhật, thay thế hay xóa tài nguyên nào. Với tài nguyên đã tồn tại, import đúng địa chỉ và giữ một liên kết quản lý duy nhất để Terraform có thể tiếp quản có kiểm soát.
