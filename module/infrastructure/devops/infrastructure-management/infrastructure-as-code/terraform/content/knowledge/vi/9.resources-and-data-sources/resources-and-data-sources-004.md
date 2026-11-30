# Sử dụng data source để tra cứu dữ liệu có sẵn

**Chương: Tài nguyên và nguồn dữ liệu**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi triển khai một thành phần mới, cấu hình thường cần biết thông tin của những đối tượng đã tồn tại: VPC dùng chung, subnet, image máy ảo, vùng khả dụng, tài khoản đang kết nối hoặc thông tin từ một module khác. Terraform cung cấp **data source** để đọc những dữ liệu này và dùng chúng làm đầu vào cho cấu hình.

Data source giúp cấu hình tham chiếu hạ tầng hiện có mà không cần khai báo Terraform sở hữu vòng đời của đối tượng đó. Bài học này trình bày cú pháp data block, cách chọn và lọc dữ liệu, cách tham chiếu kết quả, thời điểm Terraform thực hiện truy vấn, quan hệ phụ thuộc, provider alias và những lưu ý khi dùng kết quả trong plan/apply.

## 1. Data source là gì?

Data source là một cơ chế đọc thông tin từ hệ thống bên ngoài thông qua provider. Nó cho phép Terraform truy vấn một đối tượng đã tồn tại hoặc một tập dữ liệu do API của nền tảng cung cấp.

Ví dụ, một cấu hình có thể cần:

- Đọc VPC đã được nhóm mạng tạo trước đó để triển khai subnet hoặc security group.
- Tra cứu các subnet private thuộc một VPC.
- Tìm AMI phù hợp để tạo máy ảo.
- Lấy danh sách availability zone đang hoạt động trong một region.
- Đọc account ID hoặc region của phiên kết nối hiện tại.
- Lấy output được công bố bởi một Terraform state khác khi có nhu cầu chia sẻ dữ liệu giữa các stack.

Data source thực hiện thao tác đọc theo schema của provider. Nó không tạo, cập nhật hoặc xóa đối tượng được tra cứu. Các thuộc tính trả về có thể được tham chiếu trong resource, module, local hoặc output khác.

## 2. Phân biệt resource và data source

Resource và data source đều được khai báo trong cấu hình Terraform, nhưng có vai trò khác nhau:

| Tiêu chí | Resource | Data source |
|---|---|---|
| Cú pháp | Khối **resource** | Khối **data** |
| Mục đích | Tạo và quản lý vòng đời đối tượng | Đọc thông tin đối tượng hoặc dữ liệu có sẵn |
| Thao tác chính | Create, read, update, delete theo khả năng provider | Read/query |
| Quan hệ với đối tượng | Terraform theo dõi đối tượng được resource quản lý trong state | Terraform ghi nhận kết quả truy vấn để dùng trong cấu hình và state |
| Thay đổi cấu hình | Có thể dẫn đến tạo, cập nhật, thay thế hoặc xóa đối tượng | Thường dẫn đến truy vấn lại và thay đổi các giá trị phụ thuộc |
| Ví dụ | Tạo VPC mới | Tra cứu VPC đã tồn tại |

Ví dụ cùng một loại VPC có thể xuất hiện dưới hai cách:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
~~~

Resource khai báo VPC mà cấu hình này cần tạo và quản lý. Data source tra cứu VPC đã có theo ID được cung cấp. Không dùng data source với kỳ vọng Terraform sẽ tạo đối tượng nếu không tìm thấy; truy vấn không có kết quả thường khiến plan hoặc apply thất bại theo hành vi của provider.

Một đối tượng có thể do một stack Terraform khác quản lý nhưng được stack hiện tại đọc bằng data source. Khi đó, mỗi stack có ranh giới sở hữu riêng: stack tạo tài nguyên chịu trách nhiệm vòng đời, còn stack đọc chỉ sử dụng dữ liệu mà API cho phép truy cập.

## 3. Cấu trúc của data block

Cú pháp tổng quát:

~~~hcl
data "<DATA_SOURCE_TYPE>" "<LOCAL_NAME>" {
  # Các đối số truy vấn do provider định nghĩa
}
~~~

Trong đó:

- **DATA_SOURCE_TYPE** là tên data source do provider cung cấp, ví dụ aws_vpc, aws_ami hoặc aws_availability_zones.
- **LOCAL_NAME** là tên cục bộ do người viết cấu hình đặt để tham chiếu kết quả trong module.
- Các đối số trong block xác định đối tượng hoặc tập dữ liệu cần truy vấn. Tên và kiểu đối số phụ thuộc schema của data source cụ thể.

Kết quả được tham chiếu theo dạng:

~~~hcl
data.<DATA_SOURCE_TYPE>.<LOCAL_NAME>.<ATTRIBUTE>
~~~

Ví dụ, nếu khai báo:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
~~~

thì có thể tham chiếu:

- **data.aws_vpc.shared.id** để lấy VPC ID.
- **data.aws_vpc.shared.cidr_block** để lấy CIDR block.
- **data.aws_vpc.shared.tags** để lấy các tag được provider trả về.

Chỉ những thuộc tính được schema của data source công bố mới có thể được tham chiếu. Hãy kiểm tra tài liệu provider theo đúng phiên bản đã khóa trong cấu hình; không tự suy ra tên thuộc tính từ API hoặc từ resource cùng loại.

## 4. Tra cứu một tài nguyên đã tồn tại bằng ID

Khi đã biết định danh của đối tượng, truy vấn theo ID thường rõ ràng và ít mơ hồ. Ví dụ sau đọc một VPC hiện có:

~~~hcl
variable "shared_vpc_id" {
  description = "ID of the shared VPC created by the network team"
  type        = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
~~~

Data source sử dụng AWS provider configuration đang có trong module. Khi Terraform đọc được VPC, thuộc tính CIDR có thể được dùng trong output hoặc làm đầu vào cho resource khác.

Ví dụ, tạo một security group trong VPC đã tra cứu:

~~~hcl
resource "aws_security_group" "application" {
  name        = "application-access"
  description = "Access rules for the application"
  vpc_id      = data.aws_vpc.shared.id
}
~~~

Tham chiếu **data.aws_vpc.shared.id** tạo quan hệ phụ thuộc ngầm: Terraform cần có kết quả data source trước khi xác định giá trị VPC ID cho security group. Việc tra cứu không chuyển quyền sở hữu VPC sang module hiện tại.

## 5. Tra cứu theo filter

Không phải lúc nào cấu hình cũng biết trước ID của đối tượng. Một số data source cho phép tìm theo thuộc tính hoặc filter, ví dụ tag, tên, trạng thái, loại tài nguyên hay quan hệ với đối tượng khác.

Ví dụ tìm các subnet private trong một VPC:

~~~hcl
variable "shared_vpc_id" {
  type = string
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.shared_vpc_id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

output "private_subnet_ids" {
  value = data.aws_subnets.private.ids
}
~~~

Các filter trên yêu cầu provider tìm subnet thuộc VPC được chỉ định và có tag Tier mang giá trị private. Tên filter và cú pháp chính xác phụ thuộc API và data source; hãy đối chiếu tài liệu của provider đang sử dụng.

Khi dùng filter, cần cân nhắc:

- **Độ cụ thể:** lọc đủ thuộc tính để giới hạn đúng tập đối tượng.
- **Tính duy nhất:** nếu data source mong đợi một đối tượng, điều kiện cần xác định được đúng một kết quả.
- **Kết quả rỗng:** kiểm tra điều kiện trước khi dùng thuộc tính hoặc phần tử đầu tiên của danh sách.
- **Quyền đọc:** danh tính của provider phải có quyền gọi API tra cứu.
- **Tính ổn định:** tránh dựa vào tên hoặc tag có thể thay đổi nếu có định danh ổn định hơn.

Không nên dùng một filter rộng rồi mặc định kết quả đầu tiên là đối tượng mong muốn. Nếu API trả về nhiều kết quả, hãy dùng data source dạng danh sách hoặc bổ sung điều kiện lọc rõ ràng.

## 6. Tra cứu AMI để tạo máy ảo

Một tình huống phổ biến là tìm image phù hợp trước khi tạo EC2 instance. Data source aws_ami có thể lọc image theo owner, tên và các thuộc tính khác.

~~~hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }

  filter {
    name   = "root-device-type"
    values = ["ebs"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
~~~

Data source lọc các AMI thuộc owner đã chỉ định, khớp mẫu tên Ubuntu 22.04 và các thuộc tính image mong muốn. Với **most_recent = true**, provider chọn image mới nhất trong tập kết quả.

Cách chọn image mới nhất có ưu điểm là cập nhật bản image theo thời gian, nhưng kết quả có thể thay đổi giữa các lần plan khi nhà phát hành công bố image mới. Điều này ảnh hưởng tính tái lập của triển khai. Nếu cần kiểm soát chặt phiên bản, hãy xác định image ID đã được kiểm thử và truyền qua input variable hoặc một cơ chế phê duyệt riêng. Không chỉ dựa vào tên chung nếu nhiều image có thể cùng khớp mẫu.

Trước khi apply, review AMI ID thực tế trong plan và xác nhận owner, kiến trúc CPU, hệ điều hành, ngày phát hành và chính sách vá lỗi phù hợp.

## 7. Tra cứu thông tin về môi trường provider

Một số data source không cần ID cụ thể mà trả về thông tin của ngữ cảnh đang kết nối. Ví dụ:

~~~hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

output "deployment_context" {
  value = {
    account_id = data.aws_caller_identity.current.account_id
    region     = data.aws_region.current.name
    zones      = data.aws_availability_zones.available.names
  }
}
~~~

Các data source này giúp cấu hình đọc account ID, region và danh sách availability zone khả dụng từ provider context. Chúng có thể được dùng để tạo tag, kiểm tra môi trường triển khai hoặc xây dựng resource theo vùng.

Ví dụ, lấy một số zone để tạo subnet cần được thiết kế cẩn thận: danh sách zone có thể khác nhau giữa tài khoản, vùng và thời điểm. Nếu cấu hình yêu cầu các subnet nằm ở những zone cụ thể, nên truyền danh sách zone đã được phê duyệt thay vì mặc định lấy hai phần tử đầu tiên.

## 8. Dùng kết quả data source trong resource, locals và module

Kết quả data source có thể được tham chiếu ở nhiều vị trí trong cùng module:

~~~hcl
locals {
  network_name = data.aws_vpc.shared.tags["Name"]
  network_cidr = data.aws_vpc.shared.cidr_block
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name    = local.network_name
    Network = local.network_cidr
  }
}

module "application_security" {
  source = "./modules/security"

  vpc_id = data.aws_vpc.shared.id
}
~~~

Trong ví dụ, data source được dùng để lấy tag, CIDR và ID của VPC. Các giá trị được tập trung trong locals hoặc truyền sang module con qua input variable. Cách này giúp tránh lặp lại truy vấn và giữ module con nhận dữ liệu qua giao diện đầu vào rõ ràng.

Nếu thuộc tính được đọc có thể không tồn tại, ví dụ một tag tùy chọn, cần xử lý trường hợp thiếu thay vì truy cập trực tiếp và giả định luôn có giá trị. Có thể dùng hàm **lookup** với giá trị mặc định:

~~~hcl
locals {
  network_name = lookup(data.aws_vpc.shared.tags, "Name", "unnamed-network")
}
~~~

Giá trị mặc định nên phản ánh cách hệ thống xử lý khi metadata thiếu. Nếu tên mạng là yêu cầu bắt buộc, tốt hơn nên kiểm tra và báo lỗi rõ ràng thay vì âm thầm dùng tên dự phòng.

## 9. Data source được đọc khi nào?

Terraform thường đọc data source trong giai đoạn plan nếu các đối số truy vấn đã biết và không có phụ thuộc cần chờ thay đổi ở apply. Điều này cho phép kết quả data source tham gia vào kế hoạch thay đổi tài nguyên.

Có những trường hợp Terraform chưa thể đọc data source trong plan và sẽ trì hoãn truy vấn đến apply, ví dụ:

- Một hoặc nhiều đối số truy vấn phụ thuộc vào thuộc tính resource chưa được tạo hoặc cập nhật.
- Data source có quan hệ phụ thuộc explicit tới resource đang thay đổi.
- Một giá trị cần thiết cho truy vấn chưa xác định tại thời điểm plan.

Khi truy vấn bị trì hoãn, các thuộc tính data source có thể hiển thị là unknown trong plan. Resource hoặc biểu thức phụ thuộc vào chúng cũng có thể chưa có giá trị cuối cùng cho đến khi apply.

Ví dụ:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.50.0.0/16"
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
~~~

ID của VPC mới có thể chưa được biết trước khi provider tạo VPC. Vì vậy, Terraform có thể trì hoãn việc đọc subnet cho đến khi apply. Trong ví dụ này, subnet chưa được tạo bởi resource nào, nên kết quả truy vấn phụ thuộc vào việc API có trả về subnet tương ứng sau khi VPC được tạo hay không.

Không nên nhầm unknown với null. Unknown nghĩa là Terraform chưa thể xác định giá trị tại thời điểm hiện tại; null biểu thị sự vắng mặt của giá trị. Khi đọc plan, cần phân biệt hai trường hợp để hiểu vì sao Terraform chưa thể tính toán các thuộc tính tiếp theo.

## 10. Quan hệ phụ thuộc và depends_on

Terraform tự suy ra dependency khi biểu thức tham chiếu thuộc tính của resource hoặc data source khác. Đây là cách ưu tiên vì quan hệ phụ thuộc được thể hiện ngay trong cấu hình.

Trong một số tình huống, data source cần chờ một thay đổi khác dù không tham chiếu trực tiếp thuộc tính của resource đó. Có thể khai báo **depends_on** để thể hiện phụ thuộc hành vi:

~~~hcl
resource "aws_ssm_parameter" "application_config" {
  name  = "/application/config"
  type  = "String"
  value = "version-2"
}

data "aws_ssm_parameter" "application_config" {
  name = "/application/config"

  depends_on = [aws_ssm_parameter.application_config]
}
~~~

Trong ví dụ, data source đọc parameter sau khi resource đã tạo hoặc cập nhật parameter đó. Vì đối số name là một chuỗi cố định, Terraform không suy ra được quan hệ phụ thuộc từ tham chiếu thuộc tính; depends_on thể hiện yêu cầu đọc sau khi ghi. Đây là ví dụ minh họa, không phải khuyến nghị tạo rồi đọc lại cùng một parameter trong mọi cấu hình. Việc thêm depends_on quá rộng có thể khiến Terraform trì hoãn data source đến apply, làm plan có nhiều giá trị unknown và giảm khả năng review trước khi thay đổi.

Hãy ưu tiên tham chiếu trực tiếp nếu quan hệ phụ thuộc là dữ liệu. Dùng depends_on khi có phụ thuộc hành vi mà Terraform không thể suy ra từ biểu thức.

## 11. Dùng data source với provider alias

Data source cũng có thể chỉ định provider configuration cụ thể thông qua meta-argument **provider**. Điều này hữu ích khi cần đọc dữ liệu ở tài khoản hoặc region khác với cấu hình mặc định.

Root module:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "audit"
  region = "ap-northeast-1"
}

data "aws_caller_identity" "primary" {}

data "aws_caller_identity" "audit" {
  provider = aws.audit
}
~~~

Data source **primary** sử dụng provider mặc định; data source **audit** sử dụng cấu hình alias. Hai kết quả có thể được so sánh hoặc dùng để kiểm tra đúng tài khoản và vùng trước khi triển khai.

Nếu data source nằm trong child module, module con cần khai báo provider requirement và alias cần thiết bằng **configuration_aliases**, sau đó root module truyền cấu hình tương ứng qua đối số **providers** của module. Cách truyền này giống quy tắc áp dụng cho resource; data source không tự tìm provider alias chỉ dựa vào tên region trong biến.

## 12. Data source và Terraform state

Data source là thao tác đọc, nhưng các giá trị truy vấn được Terraform ghi nhận trong state để phục vụ so sánh, tham chiếu và lập kế hoạch. Vì vậy, không nên giả định data source hoàn toàn không liên quan đến state.

Một số điểm cần lưu ý:

- State có thể chứa ID, tên, tag, địa chỉ mạng hoặc các thuộc tính mà data source trả về.
- Nếu provider trả về thuộc tính nhạy cảm và đánh dấu sensitive, Terraform có thể che nó trong đầu ra hiển thị; state vẫn cần được bảo vệ.
- Thay đổi đối tượng bên ngoài có thể làm kết quả truy vấn thay đổi ở lần plan tiếp theo.
- Data source không chuyển quyền sở hữu tài nguyên cho module đang đọc.
- Nếu đọc dữ liệu từ Terraform remote state, quyền truy cập state nguồn có thể rộng hơn những output mà module thực sự cần.

Với data source **terraform_remote_state**, chỉ nên dùng khi cần chia sẻ output giữa các stack và đã đánh giá quyền truy cập backend. Người có quyền đọc remote state có thể có khả năng truy cập toàn bộ state snapshot tùy backend và cơ chế phân quyền, không chỉ các output được công bố. Tránh dùng remote state như một kho bí mật hoặc kênh trao đổi dữ liệu nhạy cảm.

## 13. Lỗi thường gặp khi dùng data source

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không tìm thấy đối tượng | ID sai, filter không khớp hoặc provider đang trỏ sai tài khoản/region | Kiểm tra input, provider configuration và quyền đọc |
| Filter trả về nhiều kết quả | Điều kiện tìm kiếm quá rộng | Bổ sung tiêu chí hoặc dùng data source trả về danh sách |
| Truy cập phần tử đầu tiên khi danh sách rỗng | Không kiểm tra số lượng kết quả | Kiểm tra length và xử lý trường hợp không có dữ liệu |
| Dùng nhầm data source thay cho resource | Mong Terraform tạo đối tượng chưa tồn tại | Khai báo resource nếu module chịu trách nhiệm tạo và quản lý đối tượng |
| Plan có nhiều giá trị unknown | Truy vấn phụ thuộc resource chưa có kết quả hoặc depends_on quá rộng | Xem lại dependency và tách giai đoạn khi cần |
| Đọc dữ liệu ở sai tài khoản hoặc region | Data source dùng provider mặc định ngoài dự kiến | Chỉ định provider alias và kiểm tra account/region |
| Kết quả thay đổi giữa các lần plan | Dùng filter động hoặc most_recent | Pin ID đã phê duyệt hoặc review kết quả mới trước apply |
| Thiếu quyền API | Credential không có quyền đọc đối tượng | Cấp quyền đọc tối thiểu cho API cần thiết |
| Cho rằng data source không ghi gì vào state | Nhầm read-only với không lưu kết quả truy vấn | Bảo vệ state và kiểm tra thuộc tính mà provider trả về |
| Dùng remote state để chia sẻ bí mật | Đánh giá thấp phạm vi quyền đọc state nguồn | Dùng secret manager và chia sẻ dữ liệu tối thiểu cần thiết |

## 14. Quy trình kiểm tra data source trước khi apply

Trước khi dùng kết quả truy vấn để tạo hoặc thay đổi tài nguyên, hãy thực hiện các bước sau:

1. Xác định đối tượng hoặc tập dữ liệu cần đọc và nguồn dữ liệu có thẩm quyền.
2. Kiểm tra provider source, version và provider configuration được dùng.
3. Đọc schema của data source để xác nhận đối số lọc và thuộc tính kết quả.
4. Thu hẹp filter, xác định hành vi khi không có kết quả hoặc có nhiều kết quả.
5. Kiểm tra quyền API đọc cần thiết và xác nhận đúng account, project, subscription hoặc region.
6. Chạy **terraform init**, **terraform validate** và **terraform plan** với đúng bộ input của môi trường.
7. Review các giá trị truy vấn và những resource phụ thuộc vào chúng; đặc biệt chú ý giá trị unknown hoặc thay đổi ngoài dự kiến.
8. Chỉ apply sau khi đã xác nhận kết quả tra cứu phù hợp với mục tiêu triển khai.

Ví dụ lệnh kiểm tra:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

Plan không chỉ cho biết Terraform sẽ tạo hoặc cập nhật resource nào; nó còn giúp phát hiện khi dữ liệu tra cứu làm thay đổi thuộc tính đầu vào của resource. Nếu data source chọn một AMI mới, VPC khác hoặc subnet khác với dự kiến, cần dừng để kiểm tra điều kiện truy vấn trước khi apply.

## 15. Kết luận

Data source cho phép Terraform đọc dữ liệu hạ tầng đã tồn tại và sử dụng kết quả trong cấu hình mà không nhận quyền quản lý vòng đời đối tượng đó. Cú pháp data block, filter và provider configuration xác định dữ liệu nào được truy vấn; các tham chiếu thuộc tính tạo quan hệ phụ thuộc với resource, module và output.

Hãy chọn data source đúng với API của provider, dùng ID hoặc filter đủ cụ thể, kiểm tra trường hợp không có hoặc có nhiều kết quả, và hiểu thời điểm truy vấn có thể diễn ra trong plan hay apply. Kết hợp provider alias, dependency rõ ràng và review plan giúp tận dụng hạ tầng dùng chung mà vẫn giữ thay đổi có thể kiểm soát và tái lập.
