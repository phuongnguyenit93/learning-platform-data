# Thiết kế luồng dữ liệu rõ ràng thay cho phụ thuộc cưỡng ép không cần thiết

Terraform xây dựng dependency graph từ các tham chiếu giữa resource, data source, module và biểu thức trong cấu hình. Đồ thị này quyết định thứ tự Terraform đọc dữ liệu, tạo, cập nhật hoặc hủy tài nguyên. Khi một resource sử dụng trực tiếp output của resource khác, Terraform có thể suy ra quan hệ phụ thuộc từ luồng dữ liệu đó. Ngược lại, `depends_on` tạo một quan hệ thứ tự tường minh, kể cả khi không có giá trị nào được truyền từ đối tượng này sang đối tượng kia.

Trong module Terraform dễ bảo trì, nên mô tả dữ liệu cần dùng ngay tại nơi sử dụng: module ứng dụng nhận VPC ID và subnet ID từ module mạng; resource máy ảo tham chiếu subnet; output tổng hợp giá trị từ resource đã tạo. Các tham chiếu này vừa truyền dữ liệu vừa cho Terraform biết thứ tự cần thiết. `depends_on` vẫn cần trong một số trường hợp có quan hệ phụ thuộc thực sự nhưng không thể biểu diễn bằng dữ liệu, chẳng hạn phải chờ một policy attachment hoàn tất trước khi máy ảo khởi động. Dùng đúng hai cơ chế giúp dependency graph chính xác, giảm các giá trị unknown không cần thiết và làm plan dễ đọc.

Sau bài học này, người học có thể:

- Giải thích cách Terraform suy ra dependency graph từ tham chiếu dữ liệu.
- Phân biệt phụ thuộc ngầm qua biểu thức với phụ thuộc tường minh bằng `depends_on`.
- Thiết kế input và output của module để thể hiện luồng dữ liệu cần thiết.
- Nhận biết `depends_on` dư thừa và tác động của nó đến data source, unknown values và plan.
- Xác định các trường hợp cần phụ thuộc tường minh vì có thứ tự nghiệp vụ ẩn.
- Phát hiện dependency cycle và kiểm tra đồ thị bằng `terraform graph`.

## 1. Dependency graph mô tả điều gì?

Dependency graph là đồ thị có hướng mà Terraform dùng để biểu diễn quan hệ giữa các thao tác trong cấu hình. Một nút có thể đại diện cho resource, data source, module, provider configuration hoặc thao tác nội bộ. Một cạnh có hướng biểu thị rằng một thao tác cần chờ thông tin hoặc kết quả từ thao tác khác.

Ví dụ, subnet cần VPC ID:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.70.1.0/24"
}
```

Biểu thức `aws_vpc.application.id` tạo ra quan hệ phụ thuộc. Terraform hiểu rằng phải có VPC ID trước khi gửi yêu cầu tạo subnet. Không cần viết thêm `depends_on` chỉ để nhắc lại quan hệ này.

```mermaid
flowchart LR
    VPC[aws_vpc.application]
    SUBNET[aws_subnet.private]
    VPC -->|id được truyền vào vpc_id| SUBNET
```

Terraform không thực hiện resource theo thứ tự xuất hiện trong file. Việc đặt `aws_subnet` trước hay sau `aws_vpc` trong mã không quyết định thứ tự thực thi. Thứ tự được xác định từ dependency graph và các giới hạn song song của Terraform.

### Dependency không đồng nghĩa với mọi thao tác phải chạy tuần tự

Nếu hai resource không có quan hệ phụ thuộc, Terraform có thể xử lý chúng song song trong giới hạn cấu hình. Ví dụ hai bucket độc lập có thể được tạo đồng thời. Nếu một resource cần thuộc tính do resource khác cung cấp, Terraform phải chờ phần dữ liệu đó sẵn sàng.

Đồ thị vì vậy vừa thể hiện thứ tự bắt buộc vừa cho phép Terraform tận dụng tính song song. Thêm cạnh không cần thiết có thể làm giảm khả năng thực thi song song và khiến các thao tác downstream phải chờ lâu hơn.

## 2. Phụ thuộc ngầm được suy ra từ luồng dữ liệu

Phụ thuộc ngầm (implicit dependency) hình thành khi một biểu thức tham chiếu đến thuộc tính của resource, data source, module hoặc một giá trị được tính từ chúng. Terraform phân tích tham chiếu để biết dữ liệu đến từ đâu và thao tác nào phải hoàn thành trước.

Ví dụ resource tham chiếu VPC:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = var.private_subnet_cidr
}
```

Ví dụ data source nhận ID từ resource:

```hcl
data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
```

Nếu VPC đang được tạo mới trong plan, ID chưa biết và data source phải chờ đến khi ID có giá trị. Nếu VPC đã tồn tại trong state và ID đã biết, Terraform có thể đọc data source ngay trong plan. Trong cả hai trường hợp, quan hệ phụ thuộc được biểu diễn trực tiếp bằng dữ liệu.

Tham chiếu có thể đi qua biểu thức trung gian mà vẫn giữ được dependency:

```hcl
locals {
  application_vpc_id = aws_vpc.application.id
}

resource "aws_subnet" "private" {
  vpc_id     = local.application_vpc_id
  cidr_block = var.private_subnet_cidr
}
```

Local chỉ đặt tên cho giá trị và làm biểu thức dễ đọc. Nó không xóa quan hệ phụ thuộc với `aws_vpc.application`.

### Output module cũng truyền dependency

Khi một module xuất thuộc tính resource và module khác sử dụng output đó làm input, Terraform có thể nối dependency xuyên qua ranh giới module.

**modules/network/outputs.tf**

```hcl
output "vpc_id" {
  description = "ID của VPC do module tạo"
  value       = aws_vpc.application.id
}

output "private_subnet_ids" {
  description = "ID các subnet riêng tư theo khóa ổn định"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

**root/main.tf**

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
}
```

Module `application` nhận giá trị do module `network` cung cấp. Terraform suy ra rằng phần thao tác cần các giá trị đó phải chờ module mạng tạo xong tài nguyên liên quan. Đây là luồng dữ liệu có ý nghĩa rõ ràng: ứng dụng cần ID VPC và subnet để cấu hình tài nguyên của nó.

## 3. Phụ thuộc tường minh bằng `depends_on`

`depends_on` khai báo rằng một resource hoặc module phải chờ một resource hoặc module khác hoàn tất các thao tác liên quan trước khi Terraform tiếp tục. Cơ chế này dùng khi quan hệ thứ tự là có thật nhưng không thể biểu diễn qua tham chiếu dữ liệu trực tiếp.

Ví dụ:

```hcl
data "aws_iam_policy_document" "assume_role" {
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
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy_attachment" "read_config" {
  role       = aws_iam_role.application.name
  policy_arn = var.read_config_policy_arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [aws_iam_role_policy_attachment.read_config]
}
```

Instance tham chiếu instance profile, và instance profile tham chiếu IAM role. Tuy nhiên, các tham chiếu đó không tự biểu đạt rằng policy cụ thể `read_config` phải được gắn trước khi instance khởi động. Nếu ứng dụng cần quyền đọc cấu hình ngay trong bootstrap, việc instance được tạo trước khi policy attachment hoàn tất có thể làm bootstrap thất bại. `depends_on` biểu đạt yêu cầu nghiệp vụ ẩn đó.

### Phạm vi của `depends_on`

Có thể dùng `depends_on` trong resource và module block. Giá trị của nó là danh sách tham chiếu tĩnh đến resource hoặc module cần chờ. Không dùng nó để truyền giá trị; nếu đối tượng downstream cần ID, ARN, tên hoặc cấu hình từ đối tượng upstream, hãy truyền giá trị bằng biểu thức.

Ví dụ module-level dependency:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.identity_baseline]
}
```

Ở ví dụ này, các input đã tạo dependency đến `module.network`. `depends_on` bổ sung quan hệ chờ `module.identity_baseline` vì module ứng dụng cần nền tảng danh tính được thiết lập trước, dù không nhận output trực tiếp từ module đó. Chỉ giữ dependency này nếu yêu cầu nghiệp vụ thực sự tồn tại.

### Output có thể mang dependency ẩn

Một output có thể cần chờ nhiều thao tác bên trong module hoàn tất trước khi được xem là sẵn sàng cho module gọi. Ví dụ, module identity xuất role ARN nhưng ứng dụng chỉ được khởi động sau khi policy attachment hoàn tất:

```hcl
output "role_name" {
  value = aws_iam_role.application.name

  depends_on = [aws_iam_role_policy_attachment.read_config]
}
```

Giá trị output vẫn là tên role, nhưng dependency của output yêu cầu Terraform chờ policy attachment. Khi root module truyền `module.identity.role_name` vào module application, quan hệ chờ này được truyền theo output. Cách làm này phù hợp khi readiness là một phần của hợp đồng module; cần ghi rõ ý nghĩa để người dùng module hiểu vì sao output phải chờ.

## 4. Thiết kế luồng dữ liệu rõ ràng qua module

Module nên nhận những giá trị nó cần qua input variables và xuất những giá trị module khác cần qua outputs. Cách thiết kế này tạo giao diện rõ ràng và cho Terraform thông tin cần thiết để suy ra dependency.

### Ví dụ module mạng

**modules/network/variables.tf**

```hcl
variable "vpc_cidr" {
  type = string
}

variable "private_subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))
}
```

**modules/network/main.tf**

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
}
```

**modules/network/outputs.tf**

```hcl
output "vpc_id" {
  value = aws_vpc.application.id
}

output "private_subnet_ids" {
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

### Ví dụ module ứng dụng

**modules/application/variables.tf**

```hcl
variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = map(string)
}

variable "ami_id" {
  type = string
}

variable "role_name" {
  type = string
}
```

**modules/application/main.tf**

```hcl
resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = var.vpc_id
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = var.role_name
}

resource "aws_instance" "application" {
  for_each = var.subnet_ids

  ami                    = var.ami_id
  instance_type          = "t3.small"
  subnet_id              = each.value
  vpc_security_group_ids = [aws_security_group.application.id]
  iam_instance_profile   = aws_iam_instance_profile.application.name
}
```

**root/main.tf**

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.80.0.0/16"

  private_subnets = {
    app_a = {
      cidr = "10.80.1.0/24"
      az   = "ap-southeast-1a"
    }
    app_b = {
      cidr = "10.80.2.0/24"
      az   = "ap-southeast-1b"
    }
  }
}

module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
  ami_id     = var.application_ami_id
  role_name  = var.application_role_name
}
```

Module application nhận VPC ID, subnet ID, AMI ID và tên IAM role qua input. Resource trong module ứng dụng dùng các giá trị này để tạo security group, instance profile và instance. Terraform có thể suy ra dependency cần thiết mà không cần thêm `depends_on = [module.network]`.

### Chọn giao diện module vừa đủ

Input module nên phản ánh đúng giao diện cần thiết. Nếu module ứng dụng chỉ cần subnet ID, truyền map ID thay vì truyền cả một object lớn chứa CIDR, tag, tên hiển thị và các trường không được sử dụng. Giao diện nhỏ giúp dependency và hợp đồng dữ liệu dễ hiểu hơn.

Ngược lại, không nên tách một cấu trúc thành quá nhiều input rời rạc nếu các trường luôn đi cùng nhau và có ý nghĩa như một object. Chọn kiểu dữ liệu phù hợp để thể hiện quan hệ giữa các giá trị.

## 5. Vì sao `depends_on` dư thừa làm plan kém rõ ràng?

Giả sử module application đã nhận VPC ID và subnet ID từ module network:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.network]
}
```

`depends_on` ở đây lặp lại dependency đã được tạo bởi hai tham chiếu input. Terraform đã biết module application cần output từ module network. Cạnh bổ sung không cung cấp thêm thông tin dữ liệu nào.

Khi module có nhiều resource, data source hoặc thao tác đọc, dependency tường minh ở phạm vi module có thể khiến Terraform phải bảo thủ hơn khi xác định thời điểm đọc. Một số data source trong module có thể bị trì hoãn đến apply dù các đối số riêng của chúng đã biết, bởi module-level dependency yêu cầu chờ các thao tác trong module upstream.

Hệ quả có thể gặp:

- Data source bị đánh dấu sẽ đọc trong apply thay vì đọc trong plan.
- Giá trị data source trở thành unknown trong plan.
- Các resource downstream nhận thêm thuộc tính unknown.
- `count` hoặc khóa `for_each` phụ thuộc vào dữ liệu bị trì hoãn có thể không xác định được.
- Người review thấy ít giá trị cụ thể hơn trong plan và khó đánh giá thay đổi.

Nếu không có quan hệ thứ tự bổ sung, hãy bỏ `depends_on` dư thừa và giữ lại các input/output thể hiện luồng dữ liệu.

### Không dùng `depends_on` để thay cho output

Ví dụ chưa tốt:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  depends_on = [module.network]
}
```

Module application được yêu cầu chờ module network, nhưng cấu hình không thể hiện module application cần giá trị nào từ network. Nếu module ứng dụng cần VPC ID và subnet ID, hãy xuất và truyền chúng:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
}
```

Nếu thật sự chỉ cần chờ một hành động ẩn, ví dụ cấu hình IAM baseline hoàn tất, hãy dùng `depends_on` cho module tương ứng và ghi rõ lý do trong comment hoặc tài liệu thiết kế.

## 6. Dùng locals để tổ chức dữ liệu mà vẫn giữ dependency

`locals` giúp đặt tên cho các biểu thức, chuẩn hóa dữ liệu và tránh lặp lại phép tính. Nếu local tham chiếu resource hoặc module output, dependency được truyền theo biểu thức đó.

```hcl
locals {
  application_network = {
    vpc_id     = module.network.vpc_id
    subnet_ids = module.network.private_subnet_ids
  }

  common_tags = merge(var.default_tags, {
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}

module "application" {
  source = "./modules/application"

  vpc_id     = local.application_network.vpc_id
  subnet_ids = local.application_network.subnet_ids
  tags       = local.common_tags
}
```

Local `application_network` không làm mất quan hệ đến module network. Nó chỉ nhóm các giá trị liên quan thành một object để cấu hình dễ đọc hơn.

### Tránh local tạo vòng tham chiếu

Local phải được tính từ các giá trị đầu vào hoặc giá trị khác không tạo vòng lặp. Ví dụ sau tạo chu trình logic:

```hcl
locals {
  first_name  = local.second_name
  second_name = local.first_name
}
```

Terraform không thể xác định giá trị của hai local vì mỗi local lại cần local còn lại. Tương tự, resource A không thể cần output của resource B trong khi resource B lại cần output của resource A. Hãy tách cấu hình thành các giá trị đầu vào độc lập hoặc thay đổi ranh giới module để loại bỏ vòng tham chiếu.

## 7. Phụ thuộc trong `for_each` và `count`

`for_each` và `count` quyết định số instance Terraform quản lý. Các khóa `for_each` và số lượng `count` cần được biết trong plan để Terraform xác định địa chỉ instance. Vì vậy, thiết kế luồng dữ liệu cho meta-argument này cần đặc biệt chú ý.

### Dùng khóa đầu vào đã biết

```hcl
variable "subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))
}

resource "aws_subnet" "private" {
  for_each = var.subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
}
```

Các khóa `var.subnets` đã biết từ input, nên Terraform xác định được địa chỉ từng subnet. `aws_vpc.application.id` có thể unknown cho đến apply nhưng chỉ được dùng trong thuộc tính `vpc_id`; điều này không ngăn Terraform xác định instance cần tạo.

### Tránh dùng ID chưa biết làm khóa

Không nên dùng một danh sách ID chỉ được provider trả về trong apply làm nguồn khóa `for_each`:

```hcl
resource "aws_instance" "worker" {
  for_each = toset(data.aws_subnets.application.ids)

  subnet_id     = each.value
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Nếu data source chỉ được đọc sau khi apply, Terraform không biết các khóa và không thể lập kế hoạch địa chỉ instance. Nên dùng khóa ổn định từ input hoặc thiết kế data source để có thể đọc trong plan nếu dữ liệu đã tồn tại và các đối số đã biết.

### Dùng count khi số lượng đã biết

```hcl
variable "worker_count" {
  type    = number
  default = 2
}

variable "worker_subnet_ids" {
  type = list(string)
}

resource "aws_instance" "worker" {
  count = var.worker_count

  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.worker_subnet_ids[count.index]
}
```

Số lượng worker được biết từ biến đầu vào. Mỗi instance dùng subnet ID tương ứng. Nên thêm validation để bảo đảm số phần tử `worker_subnet_ids` đủ cho `worker_count` và mọi ID cần thiết có giá trị hợp lệ.

## 8. Khi nào nên dùng `depends_on`?

Hãy dùng `depends_on` khi có một điều kiện thứ tự thật sự mà Terraform không thể suy ra từ tham chiếu dữ liệu. Một số tình huống thường gặp:

- Một resource phải chờ policy attachment hoặc cấu hình quyền hoàn tất trước khi khởi động ứng dụng.
- Một data source phải đọc sau một thao tác thay đổi khác vì cần quan sát trạng thái mới mà không có thuộc tính trực tiếp để tham chiếu.
- Một module cần chờ một module nền tảng hoàn thành hành động phụ trợ không được biểu diễn qua output.
- API của nhà cung cấp có tính nhất quán cuối cùng và quy trình cần một thứ tự thao tác cụ thể đã được xác định, dù không có thuộc tính nào được truyền giữa hai resource.

Trước khi thêm `depends_on`, hãy tự trả lời:

1. Đối tượng downstream cần giá trị cụ thể nào từ upstream?
2. Có thể truyền giá trị đó bằng resource attribute, module output hoặc input variable không?
3. Nếu đã có tham chiếu dữ liệu, dependency hiện tại đã đủ chưa?
4. Quan hệ còn thiếu là thứ tự nghiệp vụ nào không thể biểu diễn bằng dữ liệu?
5. Có thể giới hạn dependency vào đúng resource cần chờ thay vì cả module không?

Nếu câu trả lời cho thấy quan hệ đã được biểu diễn đầy đủ bằng tham chiếu, `depends_on` bổ sung thường không cần thiết.

### Đặt dependency ở phạm vi nhỏ nhất có thể

Nếu chỉ một resource cần chờ policy attachment, đặt `depends_on` trên resource đó thay vì trên toàn bộ module. Nếu nhiều consumer cần chờ cùng một điều kiện readiness, có thể cân nhắc đặt dependency trên output tương ứng để truyền điều kiện qua giao diện module. Cả hai cách đều giữ phạm vi dependency hẹp hơn so với khóa toàn bộ module không liên quan.

## 9. Nhận biết dependency cycle

Dependency graph cần có thứ tự khả thi. Nếu A cần B hoàn thành trước, đồng thời B lại cần A hoàn thành trước, Terraform không thể sắp xếp thao tác và báo lỗi cycle.

Ví dụ minh họa vòng phụ thuộc:

```hcl
resource "example_a" "first" {
  value = example_b.second.id
}

resource "example_b" "second" {
  value = example_a.first.id
}
```

Mỗi resource cần ID của resource còn lại trước khi có thể được tạo. Đây là vòng tham chiếu không thể giải quyết bằng cách đổi thứ tự dòng trong file.

Vòng lặp cũng có thể phát sinh khi thêm `depends_on` không phù hợp:

```hcl
resource "example_a" "first" {
  depends_on = [example_b.second]
}

resource "example_b" "second" {
  depends_on = [example_a.first]
}
```

Để xử lý:

- Xác định cạnh nào tạo ra vòng lặp từ diagnostic.
- Kiểm tra liệu một bên có thực sự cần ID hoặc thuộc tính của bên kia không.
- Tách tài nguyên thành các bước hoặc module có ranh giới hợp lý.
- Dùng một input hoặc giá trị cấu hình độc lập nếu cả hai đối tượng có thể được xác định từ cùng một nguồn đầu vào.
- Xóa `depends_on` không cần thiết và tránh tham chiếu ngược giữa các module.

Không giải quyết cycle bằng cách thêm nhiều `depends_on` hơn. Cần thiết kế lại luồng dữ liệu để đồ thị có thứ tự hợp lệ.

## 10. Kiểm tra dependency graph bằng Terraform

Một số lệnh giúp quan sát cấu hình, dependency và kế hoạch thực tế.

### `terraform validate`

```bash
terraform init
terraform validate
```

`validate` kiểm tra cú pháp và tính nhất quán nội bộ của cấu hình sau khi khởi tạo. Nó phát hiện nhiều lỗi tham chiếu hoặc cấu trúc nhưng không thay thế plan để đánh giá dữ liệu và thay đổi trong môi trường thật.

### `terraform graph`

```bash
terraform graph
```

Lệnh tạo đồ thị ở định dạng DOT. Có thể lưu ra file:

```bash
terraform graph > dependency.dot
```

Nếu đã cài Graphviz, có thể chuyển DOT thành SVG để quan sát:

```bash
dot -Tsvg dependency.dot -o dependency.svg
```

Đồ thị Terraform có thể chứa các nút nội bộ, provider và module expansion nên thường phức tạp hơn sơ đồ khái niệm. Hãy bắt đầu từ resource hoặc module đang điều tra rồi lần theo các cạnh liên quan.

### `terraform plan`

```bash
terraform plan
```

Plan cho biết Terraform dự kiến tạo, cập nhật, hủy tài nguyên nào và data source nào sẽ được đọc trong apply. Nếu một giá trị unknown xuất hiện, lần theo biểu thức tạo giá trị đó và xem nó có đến từ resource chưa được tạo, data source bị trì hoãn hay dependency tường minh quá rộng không.

### So sánh trước và sau khi bỏ dependency dư thừa

Khi nghi ngờ `depends_on` làm plan kém rõ, có thể:

1. Lưu plan hiện tại và ghi lại data source hoặc thuộc tính đang unknown.
2. Xác nhận dependency có được thể hiện bằng output/input hay chưa.
3. Chỉ bỏ cạnh tường minh nếu nó thực sự dư thừa.
4. Chạy lại validate và plan với cùng workspace, biến và state.
5. So sánh các thao tác data source, giá trị unknown và thay đổi resource.

Không dùng việc giảm số lượng dòng `depends_on` làm mục tiêu tự thân. Mục tiêu là đồ thị phản ánh chính xác dữ liệu và thứ tự nghiệp vụ.

## 11. Ví dụ tổng hợp: module mạng và module ứng dụng

Giả sử hạ tầng có ba phần:

- Module `network` tạo VPC và subnet.
- Module `identity` gắn policy cho role ứng dụng.
- Module `application` tạo máy ảo trong subnet và sử dụng role.

Root module có thể thể hiện luồng dữ liệu như sau:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "identity" {
  source = "./modules/identity"

  role_name = var.application_role_name
}

module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
  role_name  = module.identity.role_name
}
```

Module application nhận VPC ID, subnet ID và tên IAM role. Các tham chiếu output tự tạo dependency đến cả network và identity. Trong trường hợp module identity chỉ xuất role name và không có yêu cầu chờ policy attachment, không cần thêm `depends_on = [module.identity]`.

Nếu ứng dụng cần bảo đảm policy attachment hoàn tất trước khi instance khởi động, module identity có thể khai báo `depends_on` ngay trên output `role_name` như ví dụ ở phần trước. Khi đó output vừa truyền giá trị vừa mang điều kiện readiness. Không nên mặc định rằng một output role name luôn chứng minh mọi policy đã được gắn; hợp đồng module phải thể hiện rõ điều kiện này.

```mermaid
flowchart TD
    N[Module network] -->|vpc_id, subnet_ids| A[Module application]
    I[Module identity] -->|role_name| A
    V[Input variables] --> N
    V --> I
```

Sơ đồ cho thấy hai module nền tảng có thể được thực hiện độc lập nếu không có quan hệ ẩn khác. Module application chờ cả hai vì nó cần các giá trị output tương ứng.

## 12. Lỗi thường gặp khi thiết kế dependency

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Nhiều data source bị đọc trong apply | Có `depends_on` ở phạm vi module hoặc dependency tới resource đang thay đổi. | Xem lại dependency có thực sự cần thiết không; giới hạn ở đúng đối tượng cần chờ. |
| Resource có nhiều thuộc tính unknown | Input lấy từ data source bị trì hoãn hoặc module upstream có thay đổi rộng. | Lần theo từng biểu thức input và xác định nguồn unknown đầu tiên. |
| `for_each` không xác định được khóa | Khóa collection phụ thuộc vào ID hoặc dữ liệu chỉ có sau apply. | Dùng khóa ổn định đã biết trong plan; chỉ dùng giá trị unknown ở thuộc tính resource nếu phù hợp. |
| Resource chạy trước thao tác chuẩn bị quyền | Dependency nghiệp vụ ẩn chưa được biểu diễn. | Bổ sung `depends_on` ở resource thực sự cần chờ hoặc thiết kế output readiness rõ ràng. |
| Terraform báo dependency cycle | Tham chiếu hoặc `depends_on` tạo đường đi vòng giữa các đối tượng. | Lần theo chu trình và thiết kế lại ranh giới dữ liệu hoặc thứ tự thao tác. |
| Thay thứ tự file nhưng hành vi không đổi | Terraform dựa trên dependency graph, không dựa trên vị trí dòng. | Tạo tham chiếu dữ liệu hoặc dependency hợp lệ thay vì sắp xếp lại file. |
| Module có quá nhiều input/output khó hiểu | Giao diện module không phản ánh đúng dữ liệu mà module cần. | Nhóm các trường liên quan thành object, bỏ input thừa và xuất đúng giá trị downstream cần. |

## 13. Quy trình review dependency graph

Khi review một thay đổi Terraform có nhiều module hoặc resource, thực hiện theo trình tự:

1. **Xác định dữ liệu đầu vào của từng đối tượng.** Ghi rõ resource hoặc module cần ID, ARN, tên, danh sách hay trạng thái nào.
2. **Lần theo nguồn của từng giá trị.** Xác định giá trị đến từ input variable, resource attribute, data source, local hay module output.
3. **Kiểm tra tham chiếu đã tạo dependency chưa.** Nếu downstream dùng trực tiếp output hoặc attribute của upstream, Terraform thường đã có cạnh cần thiết.
4. **Rà soát `depends_on`.** Với từng dependency tường minh, nêu rõ thứ tự nghiệp vụ cần bảo đảm và lý do tham chiếu dữ liệu không thể thể hiện nó.
5. **Giới hạn phạm vi.** Đặt dependency ở resource hoặc data source cụ thể khi chỉ đối tượng đó cần chờ; tránh khóa toàn bộ module nếu không cần.
6. **Kiểm tra unknown values.** Xem chúng có hợp lệ trong thuộc tính resource hay đang ảnh hưởng đến `count`, khóa `for_each` hoặc điều kiện quan trọng.
7. **Kiểm tra cycle.** Xác nhận không có tham chiếu vòng hoặc cạnh tường minh tạo chu trình.
8. **Quan sát graph và plan.** Dùng `terraform graph`, `terraform validate` và `terraform plan` để kiểm tra mô hình sau khi chỉnh sửa.
9. **Review hành vi thực tế.** Đảm bảo thứ tự khởi tạo, quyền, dữ liệu và tài nguyên phù hợp với yêu cầu vận hành.

## 14. Checklist

Trước khi hoàn tất thiết kế dependency, hãy kiểm tra:

- Các giá trị downstream cần có được truyền bằng input/output hoặc resource attribute rõ ràng chưa?
- Các local chỉ tổ chức biểu thức hay vô tình tạo vòng tham chiếu?
- Module có xuất đúng dữ liệu cần thiết thay vì buộc module khác dùng `depends_on` để chờ không?
- Mỗi `depends_on` có lý do nghiệp vụ cụ thể không?
- Dependency tường minh được đặt ở phạm vi nhỏ nhất có thể chưa?
- Có data source nào bị trì hoãn đến apply chỉ vì dependency rộng không cần thiết không?
- Giá trị unknown có ảnh hưởng đến `count` hoặc khóa `for_each` không?
- Có resource hoặc module nào tạo dependency cycle không?
- Plan có cho thấy thứ tự và thay đổi đúng dự kiến không?
- Đồ thị có giữ được khả năng thực hiện song song giữa các thành phần độc lập không?

## Kết luận

Dependency graph rõ ràng bắt đầu từ luồng dữ liệu rõ ràng. Khi resource tham chiếu thuộc tính cần thiết và module truyền output qua input, Terraform có thể suy ra thứ tự thao tác mà không cần thêm `depends_on` lặp lại. Chỉ dùng dependency tường minh cho quan hệ nghiệp vụ ẩn mà dữ liệu không thể biểu diễn, đặt ở phạm vi hẹp và kiểm tra lại bằng graph cùng plan. Cách thiết kế này giúp giảm unknown values không cần thiết, giữ khả năng thực thi song song và làm thay đổi hạ tầng dễ dự đoán hơn.
