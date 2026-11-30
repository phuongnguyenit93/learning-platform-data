# Tạo phụ thuộc ngầm thông qua tham chiếu thuộc tính

## 1. Vì sao Terraform cần biết quan hệ phụ thuộc?

Một hệ thống hạ tầng thường gồm nhiều tài nguyên có quan hệ với nhau. Máy ảo cần một subnet để gắn mạng; subnet cần một VPC; bộ cân bằng tải cần tham chiếu đến các target; ứng dụng có thể cần một IAM role hoặc một nhóm bảo mật đã được tạo trước. Nếu các tài nguyên được tạo sai thứ tự, thao tác triển khai có thể thất bại vì đối tượng được tham chiếu chưa tồn tại.

Terraform giải quyết vấn đề này bằng **đồ thị phụ thuộc** (dependency graph). Khi đọc cấu hình HCL, Terraform phân tích các tham chiếu giữa resource, data source, module và các giá trị khác để xác định thành phần nào cần sẵn sàng trước thành phần nào. Từ đồ thị đó, Terraform lập kế hoạch và sắp xếp các thao tác tạo, cập nhật hoặc xóa tài nguyên.

Một cách phổ biến để khai báo quan hệ này là **tham chiếu thuộc tính**. Khi một resource sử dụng thuộc tính của resource khác trong expression, Terraform tự suy ra rằng resource đang được tham chiếu phải được xử lý trước. Đây được gọi là phụ thuộc ngầm (implicit dependency).

Trong module Terraform, cách khai báo này giúp cấu hình thể hiện quan hệ dữ liệu trực tiếp. Người viết mô tả giá trị cần dùng, còn Terraform suy ra thứ tự thực thi từ các tham chiếu đó.

## 2. Tham chiếu thuộc tính tạo ra phụ thuộc ngầm như thế nào?

Một resource có địa chỉ cơ bản theo dạng:

```text
<resource_type>.<local_name>
```

Khi cần đọc một thuộc tính của resource, expression thường có dạng:

```hcl
<resource_type>.<local_name>.<attribute>
```

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}
```

Trong ví dụ:

- `aws_vpc.main` là địa chỉ resource VPC.
- `aws_vpc.main.id` là expression đọc thuộc tính `id` của VPC.
- `aws_subnet.app` sử dụng giá trị đó trong argument `vpc_id`.

Vì subnet cần ID của VPC, Terraform suy ra VPC phải được tạo trước khi tạo subnet. Người viết không cần tự liệt kê thứ tự thao tác.

Có thể diễn đạt quan hệ tạo tài nguyên như sau:

```mermaid
flowchart LR
    VPC["aws_vpc.main"] -->|id| SUBNET["aws_subnet.app"]
```

Mũi tên trong sơ đồ biểu thị quan hệ triển khai: VPC cần sẵn sàng trước subnet. Đây là cách nhìn khái niệm về thứ tự phụ thuộc; đồ thị nội bộ của Terraform có thể biểu diễn các cạnh theo chiều từ node phụ thuộc về node mà nó cần.

### Phụ thuộc được suy ra từ expression

Terraform không cần tên thuộc tính phải là `id` mới nhận biết được dependency. Bất kỳ expression hợp lệ nào tham chiếu đến một thuộc tính của resource khác đều có thể tạo quan hệ phụ thuộc.

Ví dụ:

```hcl
resource "aws_security_group" "app" {
  name   = "app-security-group"
  vpc_id = aws_vpc.main.id
}
```

Security group tham chiếu đến `aws_vpc.main.id`, nên Terraform biết VPC phải được xử lý trước security group.

Tương tự, một resource có thể tham chiếu đến thuộc tính như `arn`, `name`, `subnet_id`, `endpoint` hoặc thuộc tính được provider tính toán sau khi tạo. Điều quan trọng là expression có tham chiếu đến đối tượng cần phụ thuộc.

## 3. Chuỗi phụ thuộc trong một hệ thống thực tế

Giả sử một ứng dụng web cần VPC, subnet, security group và máy ảo. Ta có thể khai báo các resource như sau:

```hcl
variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "subnet_cidr" {
  type    = string
  default = "10.20.1.0/24"
}

variable "availability_zone" {
  type    = string
  default = "ap-southeast-1a"
}

variable "ami_id" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "app-vpc"
  }
}

resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name = "app-subnet"
  }
}

resource "aws_security_group" "app" {
  name   = "app-security-group"
  vpc_id = aws_vpc.main.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name = "app-server"
  }
}
```

Trong cấu hình này, các quan hệ được Terraform suy ra từ tham chiếu:

- Subnet tham chiếu VPC qua `aws_vpc.main.id`.
- Security group tham chiếu VPC qua `aws_vpc.main.id`.
- Máy ảo tham chiếu subnet qua `aws_subnet.app.id`.
- Máy ảo tham chiếu security group qua `aws_security_group.app.id`.

Đồ thị triển khai rút gọn:

```mermaid
flowchart TD
    VPC["aws_vpc.main"]
    SUBNET["aws_subnet.app"]
    SG["aws_security_group.app"]
    EC2["aws_instance.app"]

    VPC -->|vpc_id| SUBNET
    VPC -->|vpc_id| SG
    SUBNET -->|subnet_id| EC2
    SG -->|security_group_ids| EC2
```

Terraform có thể tạo subnet và security group song song sau khi VPC sẵn sàng, vì hai resource này độc lập với nhau trong cấu hình. Máy ảo cần cả subnet và security group, nên chỉ có thể được tạo sau khi cả hai dependency hoàn tất.

Đây là lợi ích quan trọng của đồ thị phụ thuộc: Terraform có thể thực hiện song song những thao tác độc lập, đồng thời vẫn tôn trọng các quan hệ cần thiết.

## 4. Thuộc tính chưa biết trước khi apply

Nhiều thuộc tính của resource chỉ được provider trả về sau khi tài nguyên được tạo. Ví dụ, ID của VPC, địa chỉ IP công khai hoặc endpoint của một dịch vụ thường chưa biết khi lập kế hoạch lần đầu.

Terraform biểu diễn các giá trị này dưới dạng **unknown value** trong giai đoạn plan. Dù giá trị cụ thể chưa có, Terraform vẫn biết expression đang tham chiếu đến resource nào và có thể xây dựng dependency.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.10.0/24"
}
```

Trong lần plan đầu tiên, `aws_vpc.main.id` có thể được hiển thị là giá trị chưa biết cho đến khi apply. Tuy nhiên, Terraform vẫn xác định subnet phụ thuộc VPC. Khi VPC được tạo và provider trả ID, Terraform dùng ID đó để tạo subnet.

Điều này giải thích vì sao không cần biết trước mọi ID để viết cấu hình khai báo. Tham chiếu trong HCL cung cấp cả giá trị cần truyền và thông tin dependency cho Terraform.

### Unknown value không phải lỗi

Giá trị unknown trong plan là điều bình thường khi phụ thuộc vào kết quả của một thao tác chưa thực hiện. Nó khác với lỗi cú pháp hoặc lỗi cấu hình.

Cần phân biệt:

- **Known value:** Terraform có thể xác định giá trị trong lúc plan, ví dụ một chuỗi literal hoặc biến đã được cung cấp.
- **Unknown value:** giá trị sẽ do provider trả về hoặc được xác định sau khi dependency hoàn tất.
- **Invalid reference:** cấu hình tham chiếu đến resource, data source hoặc thuộc tính không tồn tại hay không hợp lệ.

Nếu một thuộc tính unknown được dùng trong resource khác, Terraform vẫn có thể lập kế hoạch dependency. Nếu expression sai tên thuộc tính hoặc không tương thích kiểu, quá trình validate hoặc plan có thể báo lỗi.

## 5. Tham chiếu qua locals vẫn giữ dependency

Local value giúp đặt tên cho expression và tránh lặp lại logic. Việc đưa tham chiếu vào `locals` không làm mất quan hệ phụ thuộc.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

locals {
  application_vpc_id = aws_vpc.main.id
}

resource "aws_subnet" "app" {
  vpc_id     = local.application_vpc_id
  cidr_block = "10.40.1.0/24"
}
```

Mặc dù subnet tham chiếu đến `local.application_vpc_id`, expression của local lại tham chiếu đến `aws_vpc.main.id`. Terraform phân tích chuỗi tham chiếu này và vẫn suy ra subnet phụ thuộc VPC.

Có thể dùng locals để:

- Chuẩn hóa tên và tag.
- Tập hợp thuộc tính từ resource khác.
- Tạo object cấu hình dùng chung.
- Giảm lặp lại expression trong nhiều resource.
- Làm rõ ý nghĩa của một giá trị được truyền qua nhiều thành phần.

Local value không phải một resource độc lập và không tạo ra thao tác cấp phát. Nó là một giá trị được tính từ expression. Dependency của các resource sử dụng local được suy ra từ các tham chiếu trong expression của local.

## 6. Phụ thuộc qua data source

Data source dùng để đọc thông tin từ provider thay vì trực tiếp tạo một resource do Terraform quản lý. Data source cũng có thể tham gia dependency graph.

Ví dụ, một data source cần ID của VPC vừa được tạo:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.50.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
```

Data source tham chiếu đến `aws_vpc.main.id`, vì vậy Terraform biết cần VPC trước khi thực hiện truy vấn data source. Nếu ID chỉ có sau khi tạo VPC, việc đọc data source có thể được trì hoãn đến giai đoạn apply.

Khi các argument của data source đều đã biết và không có dependency chưa hoàn tất, Terraform thường có thể đọc data source trong lúc plan. Nếu đầu vào phụ thuộc vào resource sẽ được tạo hoặc thay đổi, Terraform có thể đánh dấu kết quả data source là unknown trong plan và đọc nó khi apply.

Data source không phải cách thay thế resource. Hãy dùng resource khi muốn Terraform quản lý vòng đời đối tượng; dùng data source khi cần truy vấn một đối tượng hoặc dữ liệu đã tồn tại.

## 7. Phụ thuộc giữa các module thông qua output

Module có thể tạo ra tài nguyên và công bố thuộc tính cần thiết bằng output. Module gọi có thể tham chiếu output đó để truyền giá trị cho module khác.

Ví dụ, module mạng xuất VPC ID:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID của VPC được module tạo"
  value       = aws_vpc.main.id
}
```

Root module gọi module mạng và module ứng dụng:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  vpc_id = module.network.vpc_id
}
```

Trong ví dụ, `module.application` nhận giá trị `module.network.vpc_id`. Vì output của module mạng phụ thuộc vào `aws_vpc.main.id`, Terraform suy ra module ứng dụng cần module mạng hoàn tất phần tạo VPC trước khi sử dụng giá trị đó.

Dependency giữa các module được tạo thông qua dữ liệu truyền qua input và output. Cách này thể hiện rõ giao diện của module và giúp quan hệ giữa các module dễ đọc.

Một module nên công bố những output thực sự cần thiết cho module gọi. Không nên xuất toàn bộ thuộc tính nội bộ nếu người dùng module chỉ cần một số giá trị ổn định.

## 8. Phân biệt phụ thuộc ngầm với depends_on

Terraform hỗ trợ hai cách khai báo quan hệ phụ thuộc:

- **Implicit dependency:** Terraform tự suy ra từ tham chiếu trong expression.
- **Explicit dependency:** người viết khai báo rõ bằng meta-argument `depends_on`.

Khi một resource sử dụng thuộc tính của resource khác, nên ưu tiên tham chiếu trực tiếp:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}
```

Tham chiếu `aws_vpc.main.id` đã đủ để Terraform biết subnet phụ thuộc VPC. Không cần thêm:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}
```

Nếu chỉ muốn khai báo quan hệ tường minh, `depends_on = [aws_vpc.main]` phải nằm bên trong body của resource. Trong ví dụ này, nó là dư thừa vì `vpc_id` đã tham chiếu trực tiếp đến VPC.

Ngược lại, có những quan hệ về mặt vận hành không được thể hiện bằng giá trị truyền giữa các resource. Ví dụ, một máy ảo cần được tạo sau khi policy IAM đã được gắn vào role, nhưng cấu hình máy ảo chỉ tham chiếu đến instance profile. Nếu không có tham chiếu nào nối máy ảo với resource policy attachment, Terraform không tự suy ra quan hệ đó.

Trong trường hợp dependency thực sự tồn tại nhưng không thể biểu diễn qua một thuộc tính, có thể khai báo rõ. Ví dụ đầy đủ dưới đây tạo role, gắn policy, tạo instance profile và yêu cầu máy ảo chờ policy attachment hoàn tất:

```hcl
resource "aws_iam_role" "app" {
  name = "app-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "app" {
  name = "app-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.micro"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
```

Ví dụ giả định role policy attachment cần hoàn tất trước khi máy ảo được tạo. Tham chiếu đến instance profile tạo dependency giữa máy ảo và profile; `depends_on` bổ sung quan hệ vận hành với policy attachment.

Nên dùng `depends_on` ở phạm vi hẹp và chỉ khi quan hệ không thể biểu đạt qua tham chiếu dữ liệu. Dependency tường minh quá rộng có thể khiến Terraform phải chờ thêm các thao tác không cần thiết, làm kế hoạch kém song song và khiến một số giá trị data source chỉ được đọc khi apply.

## 9. Tham chiếu không đồng nghĩa với bảo đảm ứng dụng đã sẵn sàng

Dependency graph điều khiển thứ tự các thao tác mà Terraform thực hiện thông qua provider. Nó không tự bảo đảm dịch vụ bên ngoài đã sẵn sàng phục vụ ứng dụng.

Ví dụ, Terraform tạo máy ảo xong và provider trả kết quả thành công. Điều đó không nhất thiết có nghĩa:

- Hệ điều hành đã khởi động hoàn toàn.
- Ứng dụng đã cài đặt xong.
- Tiến trình web đã lắng nghe cổng.
- DNS đã cập nhật và được truyền đến mọi resolver.
- Dịch vụ bên ngoài đã hoàn tất đồng bộ.

Tham chiếu `aws_instance.app.id` trong một resource khác chỉ thể hiện resource đó cần instance được tạo theo góc nhìn của provider. Nếu cần đợi ứng dụng sẵn sàng, hãy dùng cơ chế health check, readiness probe, deployment orchestration hoặc công cụ kiểm tra trạng thái phù hợp.

Không nên tạo một dependency giả chỉ để cố chờ một khoảng thời gian. `depends_on` chỉ sắp xếp thứ tự thao tác giữa các đối tượng Terraform; nó không phải cơ chế xác nhận readiness của ứng dụng.

## 10. Khi nào một tham chiếu không tạo ra dependency như mong đợi?

Terraform chỉ có thể suy ra quan hệ khi cấu hình có expression tham chiếu đến đối tượng liên quan. Một chuỗi văn bản chứa ID trông giống tài nguyên không tự tạo ra dependency.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "app" {
  # Đây là chuỗi cố định, không tham chiếu aws_vpc.main
  vpc_id     = "vpc-0123456789abcdef0"
  cidr_block = "10.70.1.0/24"
}
```

Trong trường hợp này, Terraform không suy ra subnet phụ thuộc vào resource `aws_vpc.main`, vì `vpc_id` là literal string. Việc hai giá trị có thể trỏ đến cùng một VPC trong môi trường thực tế không được thể hiện trong cấu hình.

Cách khai báo có dependency rõ ràng:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.1.0/24"
}
```

Một số tình huống khác cũng cần chú ý:

- Ghi ID vào comment không tạo dependency.
- Ghép chuỗi thủ công từ một ID cố định không tạo dependency.
- Đặt hai resource cạnh nhau trong cùng một tệp không tạo dependency.
- Đặt tên resource theo cùng một quy ước không tạo dependency.
- Một biến nhận literal ID không tự cho Terraform biết resource nào đã tạo ra ID đó.

Muốn Terraform suy ra quan hệ, hãy truyền thuộc tính qua reference expression hoặc khai báo `depends_on` nếu đây là quan hệ ẩn không thể thể hiện bằng dữ liệu.

## 11. Vòng phụ thuộc và lỗi cycle

Đồ thị phụ thuộc của Terraform cần có cấu trúc không chu trình (directed acyclic graph — DAG) để Terraform xác định thứ tự thực thi.

Nếu resource A cần thuộc tính của B, đồng thời B lại cần thuộc tính của A, cấu hình tạo thành vòng phụ thuộc. Terraform không thể tìm thứ tự tạo hợp lệ và sẽ báo lỗi cycle.

Ví dụ HCL giả lập dưới đây minh họa một quan hệ vòng. `example_service` là tên resource tượng trưng để giải thích dependency cycle, không phải resource có sẵn của AWS provider:

```hcl
resource "example_service" "a" {
  peer_id = example_service.b.id
}

resource "example_service" "b" {
  peer_id = example_service.a.id
}
```

Đồ thị:

```mermaid
flowchart LR
    A["example_service.a"] --> B["example_service.b"]
    B --> A
```

Hai resource đều cần ID của nhau trước khi tạo. Nếu provider chỉ cấp ID sau khi tạo, Terraform không thể tạo đối tượng nào trước.

Cách xử lý phụ thuộc vào mô hình tài nguyên:

- Tách phần tạo đối tượng và phần liên kết thành hai resource riêng nếu provider hỗ trợ.
- Tạo một đối tượng trước, sau đó cập nhật quan hệ bằng resource liên kết.
- Thiết kế lại giao diện module để một phía nhận ID đã có.
- Dùng một resource quản lý quan hệ hai chiều nếu provider cung cấp.

Không nên thêm `depends_on` để xử lý cycle khi các tham chiếu đã tạo thành vòng. Thêm dependency tường minh chỉ làm đồ thị có thêm cạnh và không phá được chu trình.

## 12. Đọc và kiểm tra đồ thị phụ thuộc

Có thể xem đồ thị dependency mà Terraform xây dựng bằng lệnh:

```bash
terraform graph
```

Lệnh này xuất biểu diễn DOT của đồ thị. Có thể lưu kết quả vào tệp:

```bash
terraform graph > dependency.dot
```

Nếu máy đã cài Graphviz, có thể tạo hình ảnh:

```bash
dot -Tpng dependency.dot -o dependency.png
```

Đồ thị thực tế có thể chứa nhiều node hơn các resource mà người viết trực tiếp khai báo, ví dụ provider configuration, module, output hoặc các node phục vụ quá trình xử lý nội bộ. Vì vậy, khi xem đồ thị, hãy tập trung vào các cạnh liên quan đến resource hoặc module cần kiểm tra thay vì cố đọc toàn bộ node như một sơ đồ kiến trúc ứng dụng.

Có thể dùng các lệnh sau để kiểm tra cấu hình và kế hoạch:

```bash
terraform fmt -recursive
terraform validate
terraform plan
terraform graph
```

- `terraform fmt` chuẩn hóa định dạng HCL.
- `terraform validate` kiểm tra tính hợp lệ của cấu hình.
- `terraform plan` cho biết các thay đổi dự kiến và giá trị còn unknown.
- `terraform graph` giúp quan sát dependency mà Terraform suy ra.

Các lệnh có mục đích khác nhau. Cấu hình hợp lệ về cú pháp vẫn có thể thiếu một dependency về mặt nghiệp vụ; vì vậy cần review cả expression và đồ thị khi thứ tự triển khai quan trọng.

## 13. Quy trình thiết kế dependency bằng tham chiếu thuộc tính

Khi viết cấu hình cho một hệ thống có nhiều resource, có thể làm theo quy trình:

1. Liệt kê các tài nguyên và dữ liệu đầu vào cần thiết.
2. Xác định thuộc tính nào của tài nguyên trước được tài nguyên sau sử dụng.
3. Khai báo resource trước theo mô hình mong muốn; thứ tự văn bản không quyết định thứ tự thực thi.
4. Dùng expression tham chiếu thuộc tính thay vì chép ID cố định.
5. Dùng locals khi cần đặt tên hoặc tái sử dụng expression, đồng thời giữ nguyên các reference bên trong local.
6. Dùng output và input để truyền dữ liệu giữa các module.
7. Xác định những quan hệ vận hành không thể biểu diễn bằng dữ liệu; chỉ bổ sung `depends_on` cho các quan hệ đó.
8. Chạy validate, plan và kiểm tra đồ thị khi cần.
9. Xem xét cycle, unknown value và các thao tác có thể thay thế tài nguyên.
10. Review kế hoạch trước khi apply.

Quy trình này giúp cấu hình thể hiện được luồng dữ liệu và thứ tự triển khai mà không phải quản lý thủ công một danh sách lệnh tạo tài nguyên.

## 14. Những hiểu lầm thường gặp

- **“Resource viết trước trong tệp sẽ được tạo trước.”** Không đúng. Terraform quyết định thứ tự dựa trên dependency graph, không dựa vào vị trí văn bản.
- **“Chỉ tham chiếu thuộc tính ID mới tạo dependency.”** Không đúng. Reference đến thuộc tính của resource khác nói chung có thể tạo dependency.
- **“Dùng locals sẽ làm mất dependency.”** Không đúng. Terraform phân tích các expression bên trong local và giữ quan hệ tham chiếu.
- **“ID hard-code giống ID resource thì Terraform hiểu quan hệ.”** Không đúng. Literal string không thể hiện nguồn gốc của ID.
- **“Mọi quan hệ về nghiệp vụ đều được Terraform tự nhận ra.”** Không đúng. Terraform suy ra quan hệ từ các tham chiếu có trong cấu hình; quan hệ ẩn cần được khai báo tường minh khi thực sự cần.
- **“depends_on bảo đảm ứng dụng đã sẵn sàng.”** Không đúng. Nó chỉ điều khiển thứ tự thao tác Terraform, không kiểm tra readiness của dịch vụ.
- **“Thêm depends_on sẽ sửa được mọi lỗi cycle.”** Không đúng. Dependency bổ sung có thể làm đồ thị phức tạp hơn; cần thiết kế lại các quan hệ vòng.

## 15. Ghi nhớ

Tham chiếu thuộc tính là cách tự nhiên để tạo phụ thuộc ngầm trong Terraform. Khi một resource sử dụng expression như `aws_vpc.main.id`, Terraform vừa lấy được giá trị cần truyền vừa biết resource đó phải được xử lý trước. Cơ chế này hoạt động qua resource, data source, locals và output của module.

Các giá trị có thể unknown trong lúc plan nhưng dependency vẫn được xác định từ cấu hình. Hãy dùng tham chiếu thay cho ID hard-code, truyền dữ liệu giữa module bằng input/output, và chỉ dùng `depends_on` khi có quan hệ thật sự không thể biểu diễn bằng dữ liệu. Đồ thị phụ thuộc rõ ràng giúp Terraform sắp xếp thao tác, thực hiện song song các phần độc lập và giảm lỗi do triển khai sai thứ tự.
