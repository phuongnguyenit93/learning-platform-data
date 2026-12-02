# Phân biệt phụ thuộc giữa resource, data source và module

Terraform xây dựng đồ thị phụ thuộc (dependency graph) từ các tham chiếu và khai báo trong cấu hình để xác định thao tác nào cần thực hiện trước, thao tác nào có thể chạy song song và khi nào một giá trị có thể được đọc. Resource, data source và module đều tham gia vào đồ thị, nhưng mỗi loại đại diện cho một vai trò khác nhau.

Resource mô tả đối tượng mà Terraform quản lý vòng đời. Data source truy vấn thông tin từ hệ thống hoặc đối tượng có sẵn. Module nhóm các khai báo thành một đơn vị cấu hình có giao diện input và output. Hiểu đúng sự khác nhau này giúp bạn dự đoán thứ tự plan/apply, tránh phụ thuộc dư thừa và xử lý các trường hợp Terraform trì hoãn việc đọc dữ liệu.

## 1. Đồ thị phụ thuộc mô tả điều gì?

Đồ thị phụ thuộc là mô hình các quan hệ cần thiết giữa những thành phần trong một lần chạy Terraform. Một nút có thể đại diện cho resource, data source, module, cấu hình provider hoặc một thao tác liên quan. Một cạnh thể hiện rằng một thành phần cần thành phần khác được xử lý trước.

Ví dụ, subnet cần VPC ID để được tạo. Nếu cấu hình subnet tham chiếu **aws_vpc.main.id**, Terraform hiểu rằng VPC phải sẵn sàng trước subnet:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.1.0/24"
}
~~~

Quan hệ có thể biểu diễn như sau:

~~~mermaid
flowchart TD
    VPC["resource aws_vpc.main"] -->|"id được tham chiếu"| SUBNET["resource aws_subnet.application"]
~~~

Trong sơ đồ, mũi tên đi từ thành phần cần được xử lý trước tới thành phần phụ thuộc vào nó. Terraform dùng đồ thị để sắp xếp các thao tác, không dựa đơn thuần vào thứ tự các block xuất hiện trong tệp HCL.

Nếu hai resource không phụ thuộc nhau, Terraform có thể thực hiện các thao tác tương ứng song song, trong giới hạn song song được cấu hình. Vì vậy, đồ thị không chỉ xác định thứ tự mà còn giúp Terraform tận dụng khả năng chạy đồng thời.

## 2. Phụ thuộc giữa các resource

Resource đại diện cho đối tượng mà Terraform chịu trách nhiệm quản lý như VPC, subnet, security group, máy ảo hoặc bucket. Một resource có thể phụ thuộc vào resource khác thông qua thuộc tính đầu ra của resource đó.

### 2.1. Phụ thuộc ngầm qua tham chiếu thuộc tính

Đây là cách khai báo nên ưu tiên. Khi argument của resource tham chiếu thuộc tính của resource khác, Terraform tự suy ra quan hệ phụ thuộc.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.10.0/24"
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

Các quan hệ được suy ra:

- Subnet phụ thuộc VPC qua **aws_vpc.main.id**.
- Security group phụ thuộc VPC qua **aws_vpc.main.id**.
- EC2 instance phụ thuộc subnet qua **aws_subnet.application.id**.
- EC2 instance phụ thuộc security group qua **aws_security_group.application.id**.

Đồ thị tương ứng:

~~~mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.application"]
    VPC --> SG["aws_security_group.application"]
    SUBNET --> EC2["aws_instance.application"]
    SG --> EC2
~~~

Terraform có thể tạo VPC trước, sau đó tạo subnet và security group. Khi cả subnet và security group đã sẵn sàng, EC2 instance mới có đủ các giá trị cần thiết để tạo.

Tham chiếu vừa cung cấp dữ liệu, vừa thể hiện quan hệ thứ tự. Nhờ vậy, cấu hình mô tả được lý do phụ thuộc thay vì chỉ ép một thứ tự chạy.

### 2.2. Phụ thuộc tường minh bằng depends_on

Có trường hợp một resource cần chờ resource khác hoàn tất nhưng không sử dụng thuộc tính của resource đó. Terraform không thể suy ra quan hệ này từ dữ liệu, vì vậy có thể khai báo **depends_on**.

Ví dụ, ứng dụng cần IAM policy attachment hoàn tất trước khi tạo instance, dù resource instance không tham chiếu thuộc tính của attachment:

~~~hcl
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "application" {
  name               = "application-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.micro"
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

EC2 instance tham chiếu instance profile nên Terraform đã suy ra phụ thuộc tới role thông qua profile. Tuy nhiên, tham chiếu profile không thể hiện rằng policy attachment cũng phải hoàn tất trước khi instance được tạo. **depends_on** bổ sung đúng quan hệ vận hành còn thiếu này.

**depends_on** nhận danh sách tham chiếu tĩnh tới resource hoặc module. Không dùng nó để thay thế mọi tham chiếu thuộc tính. Khi có thể biểu diễn phụ thuộc bằng một giá trị thực sự được sử dụng, hãy dùng tham chiếu trực tiếp.

### 2.3. Vì sao depends_on quá rộng gây bất lợi?

Một phụ thuộc tường minh có thể khiến Terraform phải chờ toàn bộ thao tác của đối tượng được tham chiếu, kể cả khi một số thao tác không ảnh hưởng trực tiếp đến giá trị cần dùng. Điều này có thể:

- Làm giảm số thao tác có thể chạy song song.
- Khiến Terraform phải chờ tới apply mới đọc được một số giá trị.
- Làm plan xuất hiện nhiều giá trị **known after apply** hơn.
- Che khuất quan hệ dữ liệu thực sự giữa các resource.

Hãy chỉ thêm **depends_on** khi có một quan hệ vận hành cụ thể mà tham chiếu thuộc tính không thể thể hiện.

## 3. Phụ thuộc liên quan đến data source

Data source dùng để truy vấn dữ liệu từ hệ thống hoặc đối tượng đã có. Khác resource, khai báo data source không yêu cầu Terraform tạo, cập nhật hoặc xóa đối tượng được truy vấn. Tuy vậy, data source vẫn là một thành phần trong đồ thị vì kết quả đọc có thể là đầu vào cho resource hoặc module khác.

### 3.1. Resource phụ thuộc vào kết quả data source

Ví dụ, EC2 instance cần AMI ID được truy vấn từ AWS:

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

Resource **aws_instance.web** sử dụng kết quả **data.aws_ami.ubuntu.id**. Vì thế, Terraform cần có kết quả data source trước khi có thể xác định đầy đủ cấu hình instance.

Đồ thị dữ liệu và thao tác:

~~~mermaid
flowchart TD
    QUERY["data.aws_ami.ubuntu"] -->|"id của AMI"| EC2["aws_instance.web"]
~~~

Data source thường được đọc trong giai đoạn plan nếu các đối số truy vấn đã biết và không có phụ thuộc đang chờ thay đổi. Khi đó, plan có thể hiển thị AMI ID cụ thể trước apply.

### 3.2. Data source phụ thuộc vào resource

Một data source có thể cần giá trị do resource tạo ra. Khi đó data source tham chiếu thuộc tính resource trong đối số truy vấn.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
~~~

Data source **aws_subnets.in_vpc** cần VPC ID do **aws_vpc.main** tạo. Trong lần triển khai đầu tiên, VPC ID chưa tồn tại ở thời điểm plan. Terraform có thể trì hoãn việc đọc data source tới apply, sau khi VPC được tạo và ID đã có.

Đây là điểm quan trọng khi đọc plan: data source có thể được đánh dấu là sẽ đọc trong apply hoặc có các thuộc tính chưa biết trước khi apply. Điều đó không nhất thiết là lỗi; nó phản ánh thứ tự dữ liệu cần được tạo ra trước khi truy vấn.

### 3.3. Khi nào Terraform đọc data source ở plan hoặc apply?

Thông thường, Terraform đọc data source trong plan khi:

- Tất cả đối số truy vấn đã biết.
- Data source không phụ thuộc vào resource đang được tạo hoặc thay đổi trong cùng kế hoạch.
- Không có phụ thuộc tường minh khiến thao tác đọc phải chờ.

Terraform có thể hoãn việc đọc tới apply khi:

- Một đối số của data source phụ thuộc vào giá trị chỉ có sau khi resource được tạo.
- Data source có **depends_on** trỏ tới resource đang thay đổi trong kế hoạch.
- Một điều kiện hoặc tham chiếu khác làm cho việc đọc chưa thể thực hiện an toàn trong plan.

Ví dụ:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
~~~

Ở đây, tham chiếu **aws_vpc.main.id** đã tạo phụ thuộc ngầm. Vì VPC ID chỉ có sau khi VPC được tạo, Terraform có thể trì hoãn việc đọc data source tới apply. Không cần thêm **depends_on** vì quan hệ dữ liệu đã thể hiện đầy đủ thứ tự cần thiết.

### 3.4. Data source cũng có thể dùng depends_on

Data source hỗ trợ meta-argument **depends_on**. Có thể cần dùng khi việc đọc dữ liệu phải chờ một thay đổi khác dù đối số truy vấn không trực tiếp tham chiếu thuộc tính của resource đó.

Ví dụ, sau khi tạo subnet, cấu hình cần truy vấn danh sách subnet theo tag. Data source dùng bộ lọc tĩnh nên không tham chiếu thuộc tính của resource; **depends_on** thể hiện rằng subnet phải được tạo trước khi truy vấn:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.20.0/24"

  tags = {
    Name = "application-subnet"
  }
}

data "aws_subnets" "application" {
  depends_on = [
    aws_subnet.application
  ]

  filter {
    name   = "tag:Name"
    values = ["application-subnet"]
  }
}
~~~

Ở đây data source chờ resource subnet hoàn tất rồi mới truy vấn theo tag. Trong cấu hình thật, chỉ đặt **depends_on** nếu thao tác đọc thực sự cần chờ một thay đổi có liên quan. Không thêm phụ thuộc cho một data source chỉ vì muốn các block chạy theo thứ tự văn bản.

## 4. Phụ thuộc liên quan đến module

Module là tập hợp các tệp Terraform trong một thư mục. Root module hoặc module khác có thể gọi module đó qua block **module**. Module giúp nhóm resource, data source, biến và output thành một đơn vị có giao diện rõ ràng.

Module không phải một resource cloud độc lập. Khi nói một module phụ thuộc vào module khác, ý nghĩa là các resource hoặc data source bên trong module gọi cần kết quả hoặc cần chờ các thành phần của module được gọi.

### 4.1. Phụ thuộc giữa module qua output

Cách phổ biến nhất để thể hiện phụ thuộc giữa hai module là module sau tham chiếu output của module trước.

Module mạng công bố VPC ID:

~~~hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID VPC được tạo"
  value       = aws_vpc.main.id
}
~~~

Root module gọi module mạng và truyền output cho module compute:

~~~hcl
module "network" {
  source = "./modules/network"
}

module "compute" {
  source = "./modules/compute"
  vpc_id = module.network.vpc_id
}
~~~

Module **compute** cần giá trị **module.network.vpc_id** để cấu hình các resource bên trong. Terraform hiểu rằng giá trị đó phụ thuộc vào VPC do module network quản lý.

Đồ thị ở mức module và resource:

~~~mermaid
flowchart TD
    N["module.network"] -->|"output vpc_id"| C["module.compute"]
    V["aws_vpc.main trong network"] --> N
    C --> I["resource compute dùng vpc_id"]
~~~

Tham chiếu output thể hiện rõ dữ liệu được trao đổi giữa hai module. Nó cũng cho Terraform biết phần nào của module được sử dụng để tạo giá trị đầu vào cho module tiếp theo.

### 4.2. Resource ở root module phụ thuộc vào output module

Không nhất thiết phải có hai module mới hình thành phụ thuộc module. Một resource ở root module có thể sử dụng output của child module:

~~~hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = module.network.private_subnet_id
}
~~~

Resource **aws_instance.application** phụ thuộc vào output **private_subnet_id**. Terraform sẽ chờ các thao tác bên trong module network cần thiết để tạo ra output đó.

Cách này tốt hơn việc để root module tự đoán resource address bên trong module con. Output tạo thành giao diện công khai, giúp module có thể thay đổi cách triển khai nội bộ mà không buộc module gọi phải biết chi tiết.

### 4.3. Phụ thuộc module bằng depends_on

Module block hỗ trợ **depends_on**. Có thể dùng khi toàn bộ module cần chờ một resource hoặc module khác hoàn tất, nhưng không có output nào được dùng trực tiếp để thể hiện quan hệ đó.

~~~hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  depends_on = [
    module.network
  ]
}
~~~

Khai báo này tạo phụ thuộc tường minh từ module application tới module network. Terraform có thể phải chờ các thao tác của module network trước khi xử lý các resource và data source bên trong application.

Phụ thuộc module có phạm vi rộng hơn một tham chiếu output cụ thể. Nó có thể làm nhiều data source trong module application bị trì hoãn tới apply và khiến plan ít xác định hơn. Nếu module application chỉ cần một VPC ID hoặc subnet ID, hãy truyền output đó qua input để mô tả quan hệ chính xác hơn.

### 4.4. Module con có thể dùng nhiều module khác

Một module có thể gọi nhiều module con và kết nối chúng bằng output:

~~~hcl
module "network" {
  source = "./network"
}

module "database" {
  source = "./database"
  subnet_ids = module.network.database_subnet_ids
}

module "application" {
  source   = "./application"
  subnet_id = module.network.application_subnet_id
  db_endpoint = module.database.endpoint
}
~~~

Trong ví dụ, database phụ thuộc output subnet từ network; application phụ thuộc subnet từ network và endpoint từ database. Terraform có thể suy ra các quan hệ từ input được truyền vào các module.

Đồ thị ở cấp module:

~~~mermaid
flowchart TD
    NETWORK["module.network"] --> DATABASE["module.database"]
    NETWORK --> APP["module.application"]
    DATABASE --> APP
~~~

Module application phải chờ cả network và database cung cấp các output cần thiết. Network có thể được xử lý trước database và application; một số thao tác độc lập trong database và application có thể chạy song song nếu không có quan hệ dữ liệu khác.

## 5. So sánh phụ thuộc resource, data source và module

Ba loại cấu hình tham gia đồ thị theo những cách khác nhau:

| Thành phần | Vai trò trong đồ thị | Cách thể hiện phụ thuộc thường dùng | Tác động chính |
|---|---|---|---|
| Resource | Quản lý vòng đời đối tượng hạ tầng | Tham chiếu thuộc tính resource khác; **depends_on** khi cần | Xác định thứ tự tạo, cập nhật, thay thế và xóa |
| Data source | Đọc dữ liệu từ hệ thống hoặc đối tượng có sẵn | Tham chiếu thuộc tính trong đối số truy vấn; **depends_on** khi cần | Xác định thời điểm đọc dữ liệu và khi nào kết quả có thể biết |
| Module | Nhóm các resource/data source thành đơn vị cấu hình | Truyền output vào input module khác; **depends_on** ở module block khi cần | Điều phối phụ thuộc giữa các thành phần bên trong module |

Một vài tình huống tiêu biểu:

| Quan hệ | Ví dụ | Kết quả |
|---|---|---|
| Resource → resource | Subnet tham chiếu VPC ID | VPC được xử lý trước subnet |
| Data source → resource | EC2 dùng AMI ID từ data source | AMI được đọc trước khi EC2 cần giá trị |
| Resource → data source | Data source lọc theo ID của resource mới | Data source có thể được đọc sau khi resource tạo xong |
| Module → module | Module compute nhận VPC ID từ module network | Module network cung cấp output trước khi compute dùng |
| Module → resource root | Resource root nhận subnet ID từ child module | Resource root chờ output module |
| Explicit dependency | Block có **depends_on** | Terraform chờ thành phần được chỉ định, kể cả khi không có tham chiếu dữ liệu |

Mũi tên trong bảng thể hiện thành phần cung cấp dữ liệu hoặc phải được xử lý trước. Cần xem chính xác biểu thức để xác định chiều phụ thuộc, vì chỉ nhìn hai block đứng gần nhau trong tệp không đủ để kết luận chúng có quan hệ.

## 6. Phụ thuộc ảnh hưởng đến plan như thế nào?

Plan hiển thị các thay đổi dự kiến và những giá trị Terraform chưa thể biết tại thời điểm lập kế hoạch. Quan hệ phụ thuộc quyết định khi nào Terraform có thể đọc data source hoặc xác định thuộc tính của resource.

### 6.1. Giá trị đã biết trong plan

Nếu data source có đủ đầu vào và không phải chờ resource đang thay đổi, Terraform có thể đọc nó trong plan:

~~~hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}
~~~

Nếu truy vấn thành công, plan có thể hiển thị AMI ID cụ thể. Resource sử dụng ID đó có thể được lập kế hoạch với giá trị đã biết.

### 6.2. Giá trị chỉ biết sau apply

Nếu data source cần resource mới tạo, Terraform không thể đọc dữ liệu trước khi resource đó có ID:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
~~~

Trong plan, Terraform có thể đánh dấu data source sẽ được đọc trong apply và các thuộc tính của nó là chưa biết. Sau khi VPC được tạo, provider đọc danh sách subnet phù hợp và các bước tiếp theo mới dùng kết quả.

### 6.3. depends_on có thể làm plan ít cụ thể hơn

Một **depends_on** ở cấp module hoặc data source có thể buộc Terraform chờ nhiều thao tác hơn mức cần thiết. Khi đó, data source vốn có thể đọc ở plan lại bị trì hoãn vì Terraform không thể khẳng định dữ liệu chưa bị ảnh hưởng bởi các thao tác đang chờ.

Nếu plan có nhiều giá trị **known after apply** bất thường, hãy kiểm tra các phụ thuộc tường minh, nhất là **depends_on** ở module block. Thay phụ thuộc rộng bằng việc truyền output cụ thể khi có thể.

## 7. Phụ thuộc trong quá trình destroy

Đồ thị phụ thuộc cũng quyết định thứ tự xóa. Nếu subnet phụ thuộc VPC, Terraform cần xóa subnet trước khi xóa VPC. Nếu EC2 phụ thuộc subnet và security group, các instance cần được xử lý trước những thành phần nền tảng mà chúng sử dụng.

Với quan hệ:

~~~mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnet"]
    SUBNET --> EC2["EC2 instance"]
~~~

Thứ tự tạo là VPC, subnet, EC2. Thứ tự hủy đi theo hướng ngược lại: EC2, subnet, VPC.

Data source không có vòng đời tạo/xóa đối tượng như resource. Nó có thể được đọc lại khi cần, nhưng Terraform không xóa đối tượng được data source truy vấn trong quá trình destroy.

Module cũng không phải một tài nguyên cloud đơn lẻ cần xóa. Khi destroy, Terraform xử lý các resource bên trong module theo đồ thị phụ thuộc, với thứ tự ngược lại so với các thao tác tạo tương ứng.

## 8. Nhận diện vòng phụ thuộc

Đồ thị phụ thuộc cần có thể sắp xếp theo thứ tự hợp lệ. Nếu A cần B trước khi thực hiện, đồng thời B lại cần A trước khi thực hiện, cấu hình tạo thành vòng phụ thuộc (dependency cycle).

Ví dụ minh họa:

~~~hcl
resource "example_resource" "a" {
  peer_id = example_resource.b.id
}

resource "example_resource" "b" {
  peer_id = example_resource.a.id
}
~~~

Mỗi resource cần ID của resource còn lại để tạo. Nếu provider không có cơ chế cho phép tạo trước rồi cập nhật sau, Terraform không thể tìm thứ tự hợp lệ và báo lỗi cycle.

Khi gặp lỗi cycle:

1. Đọc danh sách địa chỉ được nêu trong thông báo lỗi.
2. Xác định tham chiếu nào tạo cạnh phụ thuộc.
3. Kiểm tra **depends_on** có khai báo dư thừa hoặc tạo vòng không.
4. Xem có thể tách thao tác thành các bước hoặc resource riêng để loại bỏ vòng hay không.
5. Nếu API hỗ trợ tạo trước với giá trị tạm thời rồi cập nhật sau, thiết kế lại cấu hình theo đúng khả năng của provider.

Không nên xóa tham chiếu hoặc thêm điều kiện tùy tiện để làm biến mất lỗi cycle. Cần giữ đúng quan hệ dữ liệu và bảo đảm tài nguyên vẫn được cấu hình hợp lệ.

## 9. Quan sát đồ thị bằng terraform graph

Có thể dùng lệnh **terraform graph** để xuất đồ thị phụ thuộc dưới dạng DOT:

~~~bash
terraform graph
~~~

Để xem đồ thị của kế hoạch:

~~~bash
terraform graph -type=plan
~~~

Kết quả là văn bản DOT. Có thể dùng Graphviz để chuyển thành ảnh:

~~~bash
terraform graph -type=plan | dot -Tsvg -o dependency-graph.svg
~~~

Ảnh giúp kiểm tra những node Terraform đưa vào đồ thị và các quan hệ thứ tự. Với module lớn, đồ thị có thể chứa nhiều node nội bộ và khó đọc; hãy tập trung vào các resource address hoặc module liên quan tới thay đổi đang review.

Có thể kết hợp với các lệnh kiểm tra:

~~~bash
terraform validate
terraform plan
terraform graph -type=plan
~~~

Validate kiểm tra cấu hình; plan cho biết thay đổi dự kiến; graph giúp quan sát quan hệ phụ thuộc mà Terraform xây dựng. Ba công cụ trả lời các câu hỏi khác nhau và bổ sung cho nhau.

## 10. Các lỗi thường gặp khi thiết kế phụ thuộc

### Dựa vào thứ tự block trong tệp

Terraform không bảo đảm block khai báo trước sẽ được thực hiện trước. Hãy dùng tham chiếu thuộc tính hoặc **depends_on** khi có quan hệ thứ tự thực sự.

### Thêm depends_on dù đã có tham chiếu

Nếu resource đã dùng **aws_vpc.main.id**, phụ thuộc tới VPC đã được suy ra. Thêm **depends_on = [aws_vpc.main]** thường không đem lại lợi ích và có thể làm cấu hình nhiễu hơn.

### Dùng depends_on ở cấp module quá rộng

Module dependency có thể ảnh hưởng tới mọi resource và data source bên trong module gọi. Nếu chỉ cần một output, truyền output qua input để Terraform suy ra quan hệ chính xác hơn.

### Cho rằng data source luôn được đọc trước apply

Data source có thể bị trì hoãn nếu đối số phụ thuộc vào resource chưa được tạo hoặc có phụ thuộc tường minh tới thay đổi đang chờ. Đọc thông báo trong plan để biết data source được đọc lúc nào.

### Nhầm module với một resource

Module là phạm vi tổ chức cấu hình. Các resource bên trong module mới đại diện cho đối tượng hạ tầng. Phụ thuộc module thường được thể hiện qua input/output hoặc **depends_on** trên module block.

### Tạo vòng phụ thuộc giữa các resource hoặc module

Các tham chiếu hai chiều hoặc phụ thuộc tường minh chéo có thể tạo cycle. Thiết kế lại luồng dữ liệu và tách các thao tác nếu cần.

### Dùng phụ thuộc để thay thế kiểm tra readiness của ứng dụng

Terraform dependency chủ yếu điều phối thứ tự thao tác quản lý hạ tầng. Việc một resource đã được tạo không luôn đồng nghĩa dịch vụ bên trong đã sẵn sàng phục vụ request. Nếu cần kiểm tra readiness, hãy dùng health check, provisioner chỉ khi thật sự phù hợp, hoặc cơ chế triển khai/kiểm thử chuyên biệt.

## 11. Nguyên tắc thiết kế đồ thị dễ hiểu

- Thể hiện phụ thuộc bằng tham chiếu thuộc tính khi có dữ liệu thực sự được truyền.
- Dùng output làm giao diện giữa các module; tránh tham chiếu trực tiếp vào chi tiết nội bộ của module con.
- Chỉ dùng **depends_on** khi có quan hệ thứ tự không thể thể hiện bằng dữ liệu.
- Giữ phạm vi phụ thuộc hẹp để các thao tác độc lập vẫn có thể chạy song song.
- Kiểm tra các data source bị trì hoãn tới apply và xác định nguyên nhân.
- Tránh phụ thuộc vòng; tách tài nguyên hoặc giai đoạn cấu hình nếu API yêu cầu.
- Đọc plan trước apply và kiểm tra cả thứ tự tạo, thay thế, xóa.
- Dùng **terraform graph** khi cần quan sát quan hệ phức tạp.
- Phân biệt thứ tự tạo tài nguyên với readiness của dịch vụ chạy bên trong tài nguyên.

## 12. Ghi nhớ

Resource tham chiếu resource khác tạo phụ thuộc ngầm qua thuộc tính và quyết định thứ tự quản lý vòng đời. Data source là thao tác đọc; nó có thể được đọc trong plan khi dữ liệu đầu vào đã biết, hoặc bị trì hoãn tới apply khi phải chờ resource hay phụ thuộc khác. Module nhóm các thành phần cấu hình; output truyền dữ liệu giữa module thường tạo quan hệ phụ thuộc chính xác, còn **depends_on** trên module block tạo phụ thuộc rộng hơn.

Khi phân tích một đồ thị, hãy hỏi thành phần nào cung cấp dữ liệu, thành phần nào cần dữ liệu đó, dữ liệu đã biết ở plan hay chỉ có sau apply và phạm vi phụ thuộc có rộng hơn mức cần thiết không. Trả lời được những câu hỏi này giúp cấu hình Terraform có thứ tự thực thi rõ ràng, plan dễ dự đoán và ít phụ thuộc dư thừa.
