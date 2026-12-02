# Quan hệ giữa tài nguyên mới và dữ liệu tra cứu từ tài nguyên có sẵn

Trong Infrastructure as Code (IaC), một tài nguyên thường không hoạt động độc lập. Máy chủ cần mạng con và nhóm bảo mật; mạng con cần mạng ảo; bộ cân bằng tải cần nhóm máy chủ; ứng dụng có thể cần địa chỉ, tên DNS hoặc thông tin cấu hình từ các thành phần khác. Khi viết mã IaC, ta phải mô tả được những mối quan hệ này để công cụ tạo đúng thứ tự và truyền đúng thông tin giữa các thành phần.

Có hai tình huống thường gặp:

- **Tài nguyên mới phụ thuộc vào tài nguyên khác được quản lý bằng IaC.** Mã có thể tham chiếu trực tiếp thuộc tính của tài nguyên đó, chẳng hạn ID của mạng con vừa được tạo.
- **Tài nguyên mới cần thông tin từ tài nguyên đã tồn tại bên ngoài phạm vi quản lý hiện tại.** Công cụ có thể tra cứu tài nguyên bằng data source hoặc cơ chế đọc tương đương. Việc tra cứu cung cấp dữ liệu để cấu hình tài nguyên mới, nhưng không đồng nghĩa với việc nhận quyền sở hữu hay quản lý vòng đời của tài nguyên được tra cứu.

Hiểu đúng hai quan hệ này giúp mã IaC thể hiện rõ phụ thuộc, giảm giá trị cấu hình viết cứng và tránh vô tình thay đổi tài nguyên đang được hệ thống khác quản lý.

## 1. Tài nguyên là thành phần có thuộc tính và vòng đời

Tài nguyên (resource) đại diện cho một đối tượng hạ tầng mà cấu hình IaC có trách nhiệm quản lý, ví dụ máy ảo, mạng con, ổ đĩa, cơ sở dữ liệu hoặc bản ghi DNS.

Một khai báo tài nguyên thường xác định:

- **Loại tài nguyên:** loại đối tượng mà provider có thể tạo hoặc quản lý.
- **Tên định danh trong cấu hình:** tên dùng để tham chiếu tài nguyên ở những phần khác của mã.
- **Thuộc tính đầu vào:** các giá trị cần thiết để tạo hoặc cấu hình đối tượng.
- **Thuộc tính đầu ra:** thông tin do nền tảng trả về sau khi tài nguyên được tạo hoặc đọc, ví dụ ID, địa chỉ IP hoặc hostname.
- **Vòng đời:** quy tắc tạo, cập nhật, thay thế và hủy tài nguyên.

Ví dụ dưới đây tạo một mạng con trong một mạng ảo đã có:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name        = "application-subnet"
    Environment = var.environment
  }
}
~~~

Trong khai báo này, mạng con là tài nguyên mới được IaC quản lý. Giá trị vpc_id lấy từ kết quả tra cứu mạng ảo dùng chung. Mã không cần biết trước ID cụ thể của mạng ảo, miễn là truy vấn xác định được đúng đối tượng.

Khi tài nguyên được tạo thành công, provider có thể trả về các thuộc tính như ID hoặc địa chỉ. Những thuộc tính đó trở thành đầu vào cho tài nguyên khác. Ví dụ, máy chủ có thể dùng ID mạng con do cấu hình vừa tạo trả về.

## 2. Tham chiếu trực tiếp đến tài nguyên được quản lý

Khi hai tài nguyên cùng nằm trong phạm vi quản lý của một cấu hình IaC, cách rõ ràng nhất thường là tham chiếu trực tiếp thuộc tính của tài nguyên nguồn.

Với Terraform, dạng tham chiếu phổ biến là:

~~~text
resource_type.local_name.attribute
~~~

Ví dụ:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone
}

resource "aws_security_group" "application" {
  name   = format("application-%s", var.environment)
  vpc_id = data.aws_vpc.shared.id
}

resource "aws_instance" "application" {
  ami                    = data.aws_ami.linux.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]
}
~~~

Máy chủ tham chiếu ID của mạng con và nhóm bảo mật. Hai ID này là kết quả của các tài nguyên do cùng cấu hình quản lý. Người viết mã không cần tự sắp xếp thứ tự tạo máy chủ sau mạng con và nhóm bảo mật: công cụ có thể suy ra phụ thuộc từ các biểu thức tham chiếu.

Cách làm này có một số lợi ích:

- Giá trị được truyền trực tiếp từ kết quả thực tế của tài nguyên nguồn.
- Khi tài nguyên nguồn được tạo lại và nhận ID mới, tài nguyên phụ thuộc có thể nhận giá trị mới ở lần lập kế hoạch tiếp theo.
- Quan hệ phụ thuộc thể hiện ngay trong mã, giúp người đọc hiểu vì sao một tài nguyên cần tài nguyên khác.
- Giảm lỗi do sao chép ID hoặc cập nhật thủ công ở nhiều nơi.

Tên định danh cục bộ như application chỉ có ý nghĩa trong cấu hình. Nó không nhất thiết trùng với tên hiển thị của tài nguyên trên nền tảng cloud. Khi đổi tên định danh, cần đánh giá ảnh hưởng đến địa chỉ tài nguyên trong state và các tham chiếu hiện có.

## 3. Tra cứu tài nguyên có sẵn bằng data source

Không phải mọi thành phần mà hệ thống cần đều được tạo trong cùng một lần triển khai. Một tổ chức có thể có mạng dùng chung do đội nền tảng quản lý, image chuẩn do đội bảo mật phát hành hoặc vùng DNS được quản trị ở một dự án riêng.

Data source là cơ chế đọc thông tin từ một đối tượng bên ngoài phạm vi quản lý của cấu hình hiện tại. Với Terraform, data source thường được khai báo bằng khối data:

~~~hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "tag:NetworkPurpose"
    values = ["shared"]
  }
}
~~~

Sau khi truy vấn, mã có thể tham chiếu thuộc tính của kết quả bằng dạng:

~~~text
data.data_source_type.local_name.attribute
~~~

Ví dụ mạng con và nhóm bảo mật mới có thể dùng ID của mạng ảo được tra cứu:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone
}

resource "aws_security_group" "application" {
  name   = format("application-%s", var.environment)
  vpc_id = data.aws_vpc.shared.id
}
~~~

Data source có vai trò đọc dữ liệu. Nó không tạo mạng ảo, không tự nhận quyền sở hữu mạng ảo và cũng không tự xóa mạng ảo khi cấu hình bị hủy. Vòng đời của đối tượng được tra cứu vẫn thuộc hệ thống hoặc đội đang quản lý nó.

Một ví dụ khác là tra cứu image máy chủ:

~~~hcl
data "aws_ami" "linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.linux.id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.application.id
}
~~~

Truy vấn này tìm image phù hợp với bộ lọc và chọn image mới nhất trong kết quả. Đây là cách giảm việc viết cứng ID image, nhưng cũng có rủi ro: khi image mới xuất hiện, kết quả tra cứu có thể đổi ở lần lập kế hoạch sau. Với production, nhóm nên cân nhắc ghim phiên bản image, giới hạn bộ lọc theo ngày phát hành hoặc truyền ID image đã được kiểm thử qua biến triển khai.

## 4. Phân biệt tham chiếu tài nguyên và tra cứu tài nguyên

Hai cách đều giúp lấy thuộc tính để cấu hình thành phần khác, nhưng chúng thể hiện hai ranh giới quản lý khác nhau.

| Tiêu chí | Tham chiếu resource | Tra cứu data source |
|---|---|---|
| Đối tượng | Tài nguyên được cấu hình hiện tại quản lý | Đối tượng có sẵn được đọc từ provider hoặc hệ thống bên ngoài |
| Mục đích | Dùng kết quả của một tài nguyên trong cùng mô hình quản lý | Tìm và đọc thuộc tính của một đối tượng theo điều kiện |
| Cú pháp Terraform | resource_type.name.attribute | data.data_type.name.attribute |
| Tác động vòng đời | Có thể tạo, cập nhật, thay thế hoặc hủy theo cấu hình | Chỉ đọc thông tin; không quản lý vòng đời đối tượng được tra cứu |
| Quan hệ phụ thuộc | Thường được suy ra từ biểu thức tham chiếu | Có thể tạo phụ thuộc khi đối số truy vấn tham chiếu tài nguyên khác |
| Ví dụ | Máy chủ dùng ID mạng con vừa tạo | Máy chủ mới dùng ID mạng ảo dùng chung đã tồn tại |

Nếu một tài nguyên được tạo và quản lý trong cùng cấu hình, nên tham chiếu trực tiếp tài nguyên đó. Việc tra cứu lại chính tài nguyên vừa tạo thường làm mô hình khó đọc hơn và có thể khiến truy vấn phụ thuộc vào thời điểm tài nguyên đã sẵn sàng để đọc.

Nếu đối tượng do một nhóm hoặc hệ thống khác quản lý, data source có thể là ranh giới phù hợp: cấu hình hiện tại chỉ tiêu thụ thông tin cần thiết và không can thiệp vòng đời của đối tượng đó.

## 5. Đồ thị phụ thuộc và thứ tự thực thi

Các tham chiếu giữa tài nguyên tạo thành một đồ thị phụ thuộc. Mỗi tài nguyên hoặc thao tác đọc là một nút; một quan hệ phụ thuộc thể hiện rằng nút này cần kết quả từ nút khác.

Ví dụ:

~~~mermaid
flowchart TD
    VPC["Mạng ảo có sẵn"] --> LOOKUP["Data source tra cứu mạng ảo"]
    AMI["Image có sẵn"] --> AMI_LOOKUP["Data source tra cứu image"]
    LOOKUP --> SUBNET["Tạo mạng con"]
    LOOKUP --> SG["Tạo nhóm bảo mật"]
    AMI_LOOKUP --> VM["Tạo máy chủ"]
    SUBNET --> VM
    SG --> VM
    VM --> OUTPUT["Xuất thông tin máy chủ"]
~~~

Trong đồ thị này, mạng ảo và image đã tồn tại trước khi cấu hình chạy. Data source đọc các đối tượng đó. Mạng con và nhóm bảo mật mới sử dụng ID mạng ảo. Máy chủ chỉ có thể được cấu hình đầy đủ khi có image, mạng con và nhóm bảo mật.

Công cụ IaC sử dụng đồ thị để xác định thứ tự thao tác phù hợp. Những nhánh không phụ thuộc nhau có thể được xử lý song song. Khi hủy tài nguyên, thứ tự thường được đảo ngược để thành phần phụ thuộc được hủy trước thành phần mà nó cần.

### Phụ thuộc ngầm định

Phụ thuộc ngầm định được suy ra từ tham chiếu thuộc tính. Ví dụ, nếu máy chủ dùng ID của mạng con, công cụ biết rằng cần có kết quả mạng con trước khi tạo máy chủ.

~~~hcl
resource "aws_instance" "application" {
  subnet_id = aws_subnet.application.id
}
~~~

Đây thường là cách biểu đạt tốt nhất vì quan hệ dữ liệu và quan hệ thứ tự được thể hiện cùng một chỗ.

### Phụ thuộc tường minh

Đôi khi tài nguyên phụ thuộc vào một thao tác khác nhưng không sử dụng trực tiếp thuộc tính của thao tác đó. Khi đó có thể cần khai báo phụ thuộc tường minh bằng depends_on:

~~~hcl
resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application.arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.linux.id
  instance_type = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

Ví dụ này minh họa trường hợp cần bảo đảm thao tác gắn chính sách IAM hoàn tất trước khi tạo máy chủ, dù cấu hình máy chủ không tham chiếu trực tiếp thuộc tính của attachment. Cách triển khai thực tế còn phụ thuộc cơ chế cấp quyền và cách dịch vụ sử dụng role.

Chỉ nên dùng depends_on khi có quan hệ thực sự mà công cụ không thể suy ra từ dữ liệu. Khai báo quá rộng có thể làm giảm khả năng chạy song song và khiến nhiều giá trị chỉ xác định được ở giai đoạn apply. Nó cũng không bảo đảm một dịch vụ bên ngoài đã sẵn sàng về mặt nghiệp vụ; readiness check hoặc cơ chế chờ của dịch vụ vẫn có thể cần thiết.

### Tránh phụ thuộc vòng

Một đồ thị hợp lệ phải có thứ tự thực hiện. Nếu A cần thuộc tính của B trong khi B lại cần thuộc tính của A, cấu hình tạo thành phụ thuộc vòng.

Ví dụ, hai tài nguyên cùng cần ID do tài nguyên kia tạo ra có thể không có thứ tự khởi tạo khả thi. Cần thiết kế lại ranh giới tài nguyên, tách cấu hình, dùng đầu vào độc lập hoặc thay đổi cách biểu diễn quan hệ. Thêm depends_on không giải quyết được phụ thuộc vòng vì nó chỉ bổ sung cạnh vào đồ thị.

## 6. Khi nào nên dùng output, module và state dùng chung?

Trong một cấu hình, tham chiếu trực tiếp là cách nối các tài nguyên. Khi chia mã thành module, nên dùng output để công bố những thuộc tính mà module khác cần.

Ví dụ module mạng xuất ID mạng con:

~~~hcl
output "application_subnet_id" {
  description = "ID mạng con dành cho ứng dụng"
  value       = aws_subnet.application.id
}
~~~

Module ứng dụng có thể nhận ID đó qua input variable. Cách này giúp module mạng giữ quyền kiểm soát cấu trúc nội bộ, trong khi module ứng dụng chỉ phụ thuộc vào giao diện đã công bố.

Nếu hai phần hạ tầng được quản lý bởi hai state độc lập, có thể trao đổi thông tin qua một giao diện được kiểm soát, chẳng hạn remote state output hoặc một cơ chế tra cứu từ nền tảng. Cần cân nhắc:

- **Remote state:** thuận tiện khi một state cần đọc output của state khác, nhưng quyền đọc state có thể rộng hơn mức cần thiết vì state có thể chứa nhiều dữ liệu nhạy cảm.
- **Data source của provider:** phù hợp khi muốn tìm một đối tượng qua thuộc tính hoặc bộ lọc của nền tảng, đồng thời giữ ranh giới quản lý giữa các nhóm.
- **Đầu vào được công bố:** phù hợp khi pipeline hoặc hệ thống cấu hình đã có cơ chế truyền ID, tên hoặc endpoint đã được xác minh.

Không nên để nhiều state cùng quản lý một tài nguyên theo cách chồng lấn. Một tài nguyên cần có ranh giới sở hữu rõ ràng; các cấu hình khác nên tiêu thụ thuộc tính đã công bố hoặc tra cứu nó theo cách chỉ đọc.

## 7. Thiết kế truy vấn ổn định và có thể dự đoán

Một data source chỉ hữu ích khi truy vấn xác định đúng đối tượng. Truy vấn quá rộng có thể trả về nhiều kết quả, chọn nhầm tài nguyên hoặc thay đổi kết quả theo thời gian.

Các nguyên tắc nên áp dụng:

**Dùng điều kiện định danh đủ chặt.** Ưu tiên ID, tên có quy ước, tag, project/account, region, trạng thái và loại tài nguyên phù hợp. Nếu truy vấn dựa trên tag, cần có quy ước đặt tag thống nhất và tránh dùng tag chung chung có thể trùng.

**Kiểm tra tính duy nhất.** Nếu yêu cầu đúng một mạng ảo, truy vấn phải xác định được một mạng ảo. Nếu không tìm thấy hoặc có nhiều kết quả, nên để quá trình lập kế hoạch thất bại rõ ràng và xử lý dữ liệu đầu vào, thay vì chọn kết quả tùy tiện.

**Giới hạn phạm vi provider.** Xác nhận tài khoản, project, subscription, region và provider alias. Một truy vấn đúng tên nhưng chạy nhầm tài khoản hoặc vùng có thể trả về đối tượng không mong muốn.

**Kiểm soát thay đổi theo thời gian.** Những truy vấn như lấy image mới nhất, phiên bản mới nhất hoặc tài nguyên có tag thay đổi thường xuyên có thể khiến cùng một mã cho kết quả khác nhau ở các lần chạy. Với môi trường quan trọng, hãy ghim phiên bản hoặc đưa kết quả đã kiểm duyệt thành đầu vào rõ ràng.

**Không dùng giá trị tra cứu như một cam kết về trạng thái sẵn sàng.** Data source xác nhận có thể đọc được thuộc tính của đối tượng tại thời điểm truy vấn. Điều đó không chứng minh ứng dụng đã sẵn sàng, quyền đã có hiệu lực ở mọi nơi hoặc dịch vụ phụ thuộc đã khỏe mạnh.

## 8. Thời điểm đọc dữ liệu và giá trị chưa xác định

Trong Terraform, data source thường được đọc khi lập kế hoạch nếu các đối số truy vấn đã biết. Nếu đối số của data source phụ thuộc vào một giá trị chỉ có sau khi tạo tài nguyên, việc đọc có thể được hoãn đến giai đoạn apply.

Khi đó, plan có thể hiển thị một số thuộc tính là chưa xác định (known after apply). Đây không nhất thiết là lỗi; công cụ chưa có đủ dữ liệu để biết kết quả trước khi thực thi. Tuy nhiên, plan có nhiều giá trị chưa xác định làm giảm khả năng xem xét trước thay đổi. Nên thiết kế đầu vào sao cho các truy vấn quan trọng có thể được xác định sớm khi khả thi.

Ví dụ, nếu truy vấn image cần một ID được tạo từ một tài nguyên khác trong cùng lần chạy, hãy cân nhắc liệu có thể tham chiếu trực tiếp tài nguyên đó hoặc truyền một giá trị ổn định hơn hay không. Tránh tạo chuỗi tra cứu qua nhiều lớp khi một tham chiếu trực tiếp đã diễn đạt đúng quan hệ.

## 9. Quyền truy cập, bí mật và state

Tra cứu chỉ đọc vẫn cần quyền truy cập phù hợp. Danh tính dùng bởi máy phát triển hoặc pipeline cần có quyền đọc đúng loại tài nguyên trong đúng phạm vi. Không nên cấp quyền quản trị toàn tài khoản chỉ để lấy một ID mạng hoặc thông tin image.

Ngoài ra, kết quả data source có thể được lưu trong state hoặc xuất hiện trong plan và log tùy provider và thuộc tính. Vì vậy:

- Bảo vệ state và file plan bằng phân quyền, mã hóa và chính sách lưu trữ phù hợp.
- Không in token, mật khẩu, private key hoặc dữ liệu nhạy cảm ra log.
- Dùng cơ chế quản lý bí mật chuyên dụng và quyền truy cập ngắn hạn khi nền tảng hỗ trợ.
- Chỉ công bố output cần thiết; đánh dấu giá trị nhạy cảm theo khả năng của công cụ.
- Kiểm tra quyền đọc data source khi thay đổi danh tính chạy pipeline hoặc chuyển môi trường.

Không nên giả định rằng vì một khối là data source nên kết quả của nó không nhạy cảm. Một truy vấn đọc có thể lấy được dữ liệu mà người có quyền xem state hoặc plan cũng có thể tiếp cận.

## 10. Ví dụ tổng hợp: tạo ứng dụng trên mạng dùng chung

Giả sử đội nền tảng đã tạo mạng ảo dùng chung và gắn tag theo môi trường. Đội ứng dụng có nhiệm vụ tạo mạng con, nhóm bảo mật và máy chủ web. Đội ứng dụng không sở hữu mạng ảo, nhưng cần dùng ID của mạng đó.

~~~hcl
variable "environment" {
  type = string
}

variable "application_subnet_cidr" {
  type = string
}

variable "availability_zone" {
  type = string
}

variable "instance_type" {
  type = string
}

data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "tag:NetworkPurpose"
    values = ["shared"]
  }
}

data "aws_ami" "linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name        = format("application-%s", var.environment)
    Environment = var.environment
  }
}

resource "aws_security_group" "application" {
  name   = format("application-%s", var.environment)
  vpc_id = data.aws_vpc.shared.id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "application" {
  ami                    = data.aws_ami.linux.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]

  tags = {
    Name        = format("application-%s", var.environment)
    Environment = var.environment
  }
}

output "application_instance_id" {
  value = aws_instance.application.id
}
~~~

Luồng phụ thuộc được hình thành như sau:

1. Data source mạng ảo tìm mạng có tag phù hợp với môi trường.
2. Data source image tìm image thỏa điều kiện về chủ sở hữu, tên và trạng thái.
3. Mạng con và nhóm bảo mật mới sử dụng ID mạng ảo đã tra cứu.
4. Máy chủ mới sử dụng ID image, ID mạng con và ID nhóm bảo mật.
5. Output công bố ID máy chủ để hệ thống hoặc module khác sử dụng.

Trong ví dụ, cấu hình ứng dụng chỉ đọc mạng ảo có sẵn; nó không tạo hoặc hủy mạng ảo. Những tài nguyên mới được tạo trong phạm vi cấu hình là mạng con, nhóm bảo mật và máy chủ. Trước khi dùng trong production, nhóm cần bổ sung bộ lọc image phù hợp với kiến trúc và phiên bản đã kiểm thử, quy tắc mạng theo chính sách thực tế, cùng các biến và ràng buộc môi trường cần thiết. CIDR và quy tắc truy cập trong ví dụ chỉ minh họa cách nối dữ liệu, không phải cấu hình bảo mật dùng chung cho mọi hệ thống.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Viết cứng ID của tài nguyên nguồn | Mã khó tái sử dụng giữa tài khoản và môi trường; ID có thể thay đổi | Tham chiếu trực tiếp hoặc tra cứu bằng điều kiện ổn định |
| Dùng data source để đọc lại tài nguyên vừa tạo | Mô hình dài hơn và có thể tạo thời điểm đọc không phù hợp | Dùng trực tiếp thuộc tính của resource |
| Bộ lọc tra cứu quá rộng | Có thể không tìm thấy hoặc chọn nhầm đối tượng | Bổ sung điều kiện định danh và kiểm tra tính duy nhất |
| Chọn phiên bản mới nhất mà không giới hạn | Cùng mã có thể tạo hạ tầng khác nhau ở lần chạy sau | Ghim phiên bản hoặc kiểm duyệt đầu vào |
| Dùng depends_on thay cho tham chiếu dữ liệu | Quan hệ dữ liệu bị che khuất; đồ thị khó hiểu | Tham chiếu thuộc tính thực sự cần dùng |
| Tạo phụ thuộc vòng | Công cụ không thể xác định thứ tự thực thi | Thiết kế lại ranh giới hoặc luồng dữ liệu |
| Nhiều state cùng quản lý một tài nguyên | Trạng thái có thể xung đột và thao tác phá hủy ngoài dự kiến | Xác định một chủ sở hữu, công bố output hoặc tra cứu chỉ đọc |
| Cho pipeline quyền đọc quá rộng | Tăng phạm vi ảnh hưởng khi thông tin xác thực bị lộ | Áp dụng quyền tối thiểu theo tài nguyên và môi trường |
| Cho rằng tra cứu thành công nghĩa là dịch vụ sẵn sàng | Triển khai có thể chạy trước khi dịch vụ phụ thuộc hoạt động | Bổ sung health check, readiness check và kiểm thử tích hợp |

## Danh sách kiểm tra khi nối tài nguyên mới với tài nguyên có sẵn

- [ ] Xác định rõ tài nguyên nguồn thuộc phạm vi quản lý của cấu hình hiện tại hay do hệ thống khác sở hữu.
- [ ] Dùng tham chiếu trực tiếp cho resource đã được quản lý trong cùng cấu hình.
- [ ] Dùng data source hoặc giao diện công bố phù hợp để đọc tài nguyên bên ngoài.
- [ ] Truy vấn có điều kiện đủ chặt, xác định đúng tài khoản, vùng và môi trường.
- [ ] Các thuộc tính đầu ra được dùng đúng kiểu và đúng mục đích.
- [ ] Đồ thị phụ thuộc không có vòng; depends_on chỉ được dùng khi có quan hệ thực sự không thể suy ra từ tham chiếu dữ liệu.
- [ ] Giá trị có thể thay đổi theo thời gian, như image mới nhất, đã được kiểm soát.
- [ ] Quyền đọc và dữ liệu trong state, plan, log được bảo vệ.
- [ ] Ranh giới sở hữu tài nguyên giữa các module, state và đội vận hành được ghi rõ.
- [ ] Plan cho thấy đúng các tài nguyên sẽ được tạo hoặc thay đổi trước khi áp dụng.

Khi mô hình hóa đúng quan hệ giữa tài nguyên mới và dữ liệu tra cứu, mã IaC trở thành một đồ thị phụ thuộc có thể đọc và dự đoán. Mỗi thành phần nhận dữ liệu từ đúng nguồn, được tạo theo đúng thứ tự và giữ đúng ranh giới quản lý. Đây là nền tảng để tái sử dụng cấu hình giữa các môi trường, phối hợp giữa các đội và vận hành hạ tầng nhất quán.

