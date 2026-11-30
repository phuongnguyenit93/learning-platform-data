# Hiểu thời điểm đọc data source trong plan và apply

Terraform dùng resource để quản lý vòng đời tài nguyên và dùng data source để đọc thông tin từ provider hoặc hệ thống bên ngoài. Một data source có thể được đọc ngay trong giai đoạn lập kế hoạch (plan), hoặc được trì hoãn đến giai đoạn thực hiện (apply). Thời điểm đọc phụ thuộc vào việc Terraform đã biết đủ các đối số của data source hay chưa và các phụ thuộc của nó có thay đổi trong kế hoạch hay không.

Hiểu thời điểm đọc data source giúp người vận hành giải thích vì sao một giá trị xuất hiện ngay trong plan, vì sao giá trị khác hiển thị là chưa biết cho đến apply, và vì sao resource phụ thuộc vào dữ liệu đó cũng có thuộc tính chưa xác định. Đây là kiến thức quan trọng khi xây dựng hạ tầng Terraform có nhiều resource phụ thuộc, nhiều module và dữ liệu được truy vấn từ cloud API.

Sau bài học này, người học có thể:

- Phân biệt resource với data source và hiểu vai trò của thao tác đọc dữ liệu.
- Giải thích khi nào Terraform có thể đọc data source trong plan.
- Nhận biết các điều kiện khiến data source bị trì hoãn đến apply.
- Hiểu cách giá trị unknown lan truyền sang resource, output, `count` và `for_each`.
- Dùng tham chiếu ngầm và `depends_on` đúng mục đích để mô tả thứ tự phụ thuộc.
- Đọc thông báo plan và kiểm tra kết quả data source sau apply.

## 1. Resource và data source khác nhau thế nào?

Resource mô tả một đối tượng mà Terraform quản lý vòng đời, chẳng hạn tạo, cập nhật hoặc hủy máy ảo, mạng, bucket hay tài khoản dịch vụ. Data source mô tả một truy vấn để đọc thông tin đã tồn tại hoặc do hệ thống khác quản lý.

Ví dụ resource:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}
```

Terraform quản lý VPC này. Khi apply, provider có thể tạo VPC và trả về ID do AWS cấp.

Ví dụ data source:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}
```

Data source này truy vấn AMI phù hợp từ AWS. Terraform không tạo AMI và cũng không quản lý vòng đời của AMI được tìm thấy. Nó nhận kết quả đọc từ provider để cấu hình khác có thể tham chiếu, ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
```

Data source thực hiện thao tác đọc thông qua provider. Terraform thường có thể đọc nó trong plan khi đã biết đầy đủ đầu vào. Nếu dữ liệu chỉ có thể truy vấn sau khi một thay đổi khác được thực hiện, Terraform sẽ trì hoãn lần đọc đến apply.

## 2. Khi nào data source được đọc trong plan?

Terraform có thể đọc data source trong giai đoạn plan khi các đối số cần cho truy vấn đã biết và không có phụ thuộc đang thay đổi buộc thao tác đọc phải chờ. Provider thực hiện truy vấn để trả về các thuộc tính mà cấu hình có thể sử dụng trong kế hoạch.

Ví dụ, data source AMI ở phần trước có các đầu vào cố định:

- `most_recent` là `true`.
- `owners` chứa một account ID đã biết.
- Bộ lọc tên AMI là một chuỗi đã biết.

Terraform có đủ thông tin để gửi truy vấn tới AWS ngay trong plan. Nếu truy vấn thành công, `data.aws_ami.ubuntu.id` có thể được biết trước khi apply.

Có thể thấy quá trình này trong đầu ra plan, với thông báo tương tự:

```text
data.aws_ami.ubuntu: Reading...
data.aws_ami.ubuntu: Read complete after 1s [id=ami-0123456789abcdef0]
```

Định dạng và thời gian hiển thị thay đổi theo provider, phiên bản Terraform và môi trường. Ý nghĩa của thông báo là provider đã đọc data source trong lúc lập kế hoạch và trả kết quả để Terraform tính các thay đổi phụ thuộc.

### Ví dụ sử dụng dữ liệu đã tồn tại

Một cấu hình có thể tìm subnet theo tag trong một VPC đã có sẵn:

```hcl
variable "existing_vpc_id" {
  type = string
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.existing_vpc_id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

output "private_subnet_ids" {
  value = data.aws_subnets.private.ids
}
```

Nếu `existing_vpc_id` đã được cung cấp và các điều kiện truy vấn khác đều xác định, Terraform có thể đọc danh sách subnet trong plan. Resource hoặc output sử dụng `data.aws_subnets.private.ids` có thể nhận danh sách cụ thể ngay trong kế hoạch.

Điều này hữu ích khi một module cần tra cứu tài nguyên do nhóm khác hoặc một hệ thống khác quản lý. Cần bảo đảm truy vấn đủ chính xác để chọn đúng tài nguyên, vì thay đổi tag hoặc tài nguyên bên ngoài có thể làm kết quả khác giữa các lần plan.

## 3. Khi nào data source bị trì hoãn đến apply?

Terraform trì hoãn thao tác đọc data source đến apply khi chưa thể thực hiện truy vấn một cách đáng tin cậy trong plan. Hai tình huống phổ biến là:

1. Một hoặc nhiều đối số của data source phụ thuộc vào giá trị chưa biết cho đến khi resource được tạo hoặc cập nhật.
2. Data source có `depends_on` tới managed resource đang có thay đổi cần thực hiện trong plan, khiến Terraform phải chờ resource đó hoàn tất trước khi đọc.

Khi bị trì hoãn, Terraform vẫn ghi nhận data source trong kế hoạch. Các thuộc tính của data source được đánh dấu là chưa biết cho đến khi thao tác đọc thực sự diễn ra ở apply.

### Trường hợp 1: đối số phụ thuộc vào ID được tạo trong apply

Xét cấu hình:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

data "aws_subnets" "in_application_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
```

`aws_vpc.application.id` là ID do AWS cấp khi VPC được tạo. Trong plan đầu tiên, Terraform chưa biết ID thực tế này. Vì đối số `values` của data source chưa hoàn chỉnh, Terraform không thể gửi truy vấn subnet với một VPC ID cụ thể.

Terraform sẽ lên kế hoạch tạo VPC trước, sau đó đọc data source khi ID đã được biết trong apply. Đầu ra plan có thể hiển thị thông báo tương tự:

```text
# data.aws_subnets.in_application_vpc will be read during apply
# (config refers to values not yet known)
```

Sau khi VPC được tạo, provider mới có thể truy vấn subnet theo ID đó. Trong plan, `data.aws_subnets.in_application_vpc.ids` là unknown; sau apply, Terraform lưu kết quả đọc vào state và các biểu thức phụ thuộc có thể sử dụng giá trị cụ thể.

### Trường hợp 2: có phụ thuộc tường minh bằng `depends_on`

Đôi khi các đối số của data source đều đã biết, nhưng dữ liệu chỉ có ý nghĩa sau khi một resource khác hoàn tất thay đổi. Khi đó có thể dùng `depends_on` để khai báo quan hệ phụ thuộc mà Terraform không thể suy ra trực tiếp từ biểu thức.

Ví dụ, một module cần truy vấn danh sách subnet trong VPC sau khi các subnet do một thành phần khác tạo đã sẵn sàng:

```hcl
data "aws_subnets" "available_after_network_setup" {
  filter {
    name   = "vpc-id"
    values = [var.vpc_id]
  }

  depends_on = [module.network_subnets]
}
```

Nếu `module.network_subnets` có thay đổi trong plan, Terraform có thể trì hoãn thao tác đọc data source đến apply để bảo đảm truy vấn diễn ra sau khi module hoàn thành. Khi đó các thuộc tính của data source chưa thể dùng như giá trị đã biết trong plan.

`depends_on` nên được dùng khi tồn tại một phụ thuộc thực sự mà tham chiếu dữ liệu không thể biểu đạt. Nếu có thể tham chiếu trực tiếp thuộc tính của resource, nên ưu tiên tham chiếu đó vì Terraform tự xây dựng dependency graph từ biểu thức. Thêm `depends_on` rộng hoặc không cần thiết có thể làm nhiều thao tác đọc bị trì hoãn và khiến plan có ít thông tin hơn.

## 4. Trình tự đọc data source qua plan và apply

Terraform xây dựng dependency graph từ các tham chiếu trong cấu hình và những quan hệ `depends_on` được khai báo. Từ đồ thị này, Terraform xác định thao tác nào có thể thực hiện trong plan và thao tác nào cần chờ đến apply.

```mermaid
flowchart TD
    A[Đọc cấu hình và dependency graph] --> B{Đối số data source đã biết?}
    B -- Có --> C{Có dependency đang thay đổi cần chờ?}
    C -- Không --> D[Đọc data source trong plan]
    C -- Có --> E[Đánh dấu sẽ đọc trong apply]
    B -- Không --> E
    D --> F[Đưa giá trị đã đọc vào kế hoạch]
    E --> G[Apply các resource phụ thuộc trước]
    G --> H[Đọc data source bằng provider]
    H --> I[Cập nhật state và tính tiếp các bước apply]
    F --> J[Review plan]
    I --> K[Hoàn tất apply]
    J --> K
```

Quy trình có thể hiểu theo các bước:

1. Terraform đọc cấu hình, biến đầu vào, provider requirements và state hiện tại.
2. Terraform phân tích các tham chiếu để xây dựng thứ tự phụ thuộc.
3. Với data source có đủ đầu vào và không phải chờ dependency đang thay đổi, Terraform đọc dữ liệu trong plan.
4. Với data source có đầu vào unknown hoặc phải chờ resource phụ thuộc, Terraform ghi nhận thao tác đọc sẽ diễn ra trong apply.
5. Khi apply, Terraform thực hiện các thay đổi cần thiết trước, rồi đọc data source khi các điều kiện phụ thuộc đã được đáp ứng.
6. Kết quả được ghi vào state và được sử dụng cho các thao tác hoặc output tiếp theo.

Khi chạy `terraform apply` trực tiếp, Terraform vẫn lập kế hoạch rồi mới thực hiện. Nếu dùng saved plan, ví dụ `terraform plan -out=tfplan` và `terraform apply tfplan`, apply thực hiện kế hoạch đã được tạo và review trước đó; các thao tác đọc bị trì hoãn trong plan sẽ diễn ra trong giai đoạn apply.

## 5. Giá trị unknown lan truyền như thế nào?

Nếu data source chưa được đọc, các thuộc tính của nó chưa có giá trị cụ thể. Terraform biểu diễn chúng là unknown trong plan. Một biểu thức hoặc resource sử dụng những thuộc tính này cũng có thể trở thành unknown.

Ví dụ:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.50.0.0/16"
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}

output "subnet_ids" {
  value = data.aws_subnets.application.ids
}
```

Trong plan đầu tiên:

- ID của VPC chưa biết vì VPC chưa được tạo.
- Data source chưa thể truy vấn subnet và sẽ được đọc trong apply.
- Danh sách `data.aws_subnets.application.ids` chưa biết.
- Output `subnet_ids` cũng chưa có giá trị cụ thể trong plan.

Đây là hành vi bình thường, không nhất thiết là lỗi cấu hình. Sau khi apply tạo VPC và data source đọc xong, Terraform có thể lưu danh sách subnet vào state.

### Unknown khác với null và collection rỗng

| Giá trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Giá trị cụ thể | Terraform đã biết dữ liệu | `"subnet-123"` |
| `null` | Không có giá trị theo cấu hình | Một thuộc tính tùy chọn được đặt null |
| Collection rỗng | Đã biết collection không có phần tử | `[]` hoặc `{}` |
| Unknown | Terraform chưa thể xác định giá trị tại thời điểm hiện tại | ID resource chỉ được cấp khi apply |

Không nên thay unknown bằng chuỗi rỗng hoặc danh sách rỗng để làm plan trông rõ hơn. Những giá trị đó có ý nghĩa khác và có thể khiến cấu hình tạo ra hành vi sai.

## 6. Tác động đến `count` và `for_each`

Một resource có thể nhận một thuộc tính chưa biết trong plan nếu Terraform có thể xác định địa chỉ resource cần quản lý. Tuy nhiên, `count` và các khóa của `for_each` cần được biết đủ sớm để Terraform xác định số lượng và địa chỉ instance.

Ví dụ dưới đây có thể gặp lỗi khi danh sách subnet chỉ được đọc trong apply:

```hcl
resource "aws_instance" "worker" {
  for_each = toset(data.aws_subnets.application.ids)

  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
  subnet_id     = each.value
}
```

Nếu `data.aws_subnets.application.ids` là unknown cho đến apply, Terraform không thể xác định các khóa `for_each` trong plan. Terraform cần biết trước các instance nào sẽ tồn tại để lập kế hoạch địa chỉ resource.

Tương tự, `count = length(data.aws_subnets.application.ids)` cũng không thể dùng khi độ dài danh sách chỉ được biết sau apply, vì Terraform cần biết số instance ngay trong plan.

Nếu data source chỉ được đọc trong apply, Terraform không thể biết số instance cần lập kế hoạch.

Các cách thiết kế thường phù hợp hơn:

- Nếu tài nguyên được tạo trong cùng cấu hình, tham chiếu trực tiếp resource thay vì truy vấn lại bằng data source.
- Nếu cần `for_each`, dùng map hoặc set có khóa đã biết trong plan.
- Nếu cần tra cứu dữ liệu bên ngoài để xác định số lượng instance, bảo đảm data source có thể được đọc trong plan bằng các đầu vào đã biết.
- Nếu dữ liệu chỉ tồn tại sau apply, chia quy trình thành các lần apply có chủ đích hoặc thay đổi thiết kế để không cần quyết định số lượng instance từ giá trị unknown.

Ví dụ, nếu Terraform đã tạo subnet trong cùng module, có thể dùng trực tiếp map resource:

```hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
}
```

Các khóa trong `var.private_subnets` được biết trước, dù `aws_vpc.application.id` chưa biết. Terraform có thể xác định địa chỉ từng subnet và đưa ID VPC unknown vào thuộc tính sẽ được giải quyết khi apply.

## 7. Tham chiếu ngầm và `depends_on`

Terraform tự suy ra dependency khi một cấu hình tham chiếu thuộc tính của resource hoặc module khác. Đây là dependency ngầm (implicit dependency).

Ví dụ:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = var.private_subnet_cidr
}
```

Vì subnet sử dụng `aws_vpc.application.id`, Terraform biết phải tạo VPC trước khi tạo subnet. Không cần thêm `depends_on` cho quan hệ này.

`depends_on` là dependency tường minh, dùng khi cần khai báo thứ tự mà tham chiếu thuộc tính không thể thể hiện. Ví dụ, một data source cần được đọc sau khi module thiết lập mạng hoàn thành một thay đổi phụ trợ:

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.vpc_id]
  }

  depends_on = [module.network_setup]
}
```

Nếu module có thay đổi trong plan, thao tác đọc có thể được trì hoãn đến apply để bảo đảm thứ tự. Điều này có thể làm kết quả data source unknown trong plan dù `var.vpc_id` đã biết.

### Vì sao không nên lạm dụng `depends_on`?

Khi thêm dependency tường minh, Terraform phải bảo đảm thứ tự theo yêu cầu đó. Với data source, nếu dependency có thay đổi trong plan, Terraform có thể không đọc dữ liệu ngay được. Hệ quả có thể gồm:

- Giá trị data source chuyển từ known sang unknown trong plan.
- Resource sử dụng dữ liệu đó cũng có thêm thuộc tính unknown.
- Terraform không thể xác định `count` hoặc `for_each` nếu chúng phụ thuộc vào kết quả bị trì hoãn.
- Plan ít thông tin hơn, khiến người review khó dự đoán một số giá trị.

Ưu tiên tham chiếu trực tiếp thuộc tính cần thiết. Chỉ dùng `depends_on` khi có quan hệ phụ thuộc thực sự nhưng không được biểu đạt bằng tham chiếu dữ liệu.

## 8. Đọc thông báo data source trong plan

Khi chạy:

```bash
terraform plan
```

Hãy chú ý các thông báo liên quan data source.

**Đọc trong plan:**

```text
data.aws_ami.ubuntu: Reading...
data.aws_ami.ubuntu: Read complete after 1s [id=ami-0123456789abcdef0]
```

Điều này cho biết Terraform đã gọi provider để đọc data source và có kết quả trong giai đoạn plan.

**Đọc trong apply:**

```text
# data.aws_subnets.application will be read during apply
# (config refers to values not yet known)
```

Điều này cho biết Terraform chưa thể đọc data source trong plan. Các thuộc tính của data source sẽ được xác định sau khi những giá trị phụ thuộc có sẵn trong apply.

Một số phiên bản Terraform hoặc provider có thể trình bày thông báo khác nhau. Hãy tập trung vào ý nghĩa: thao tác đọc đã hoàn tất trong plan hay còn được lên lịch cho apply.

### Dùng saved plan để kiểm tra

Có thể lưu plan rồi xem lại:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

`terraform show` hiển thị kế hoạch đã lưu, gồm các thay đổi resource và các thao tác data source sẽ được đọc trong apply. Có thể dùng định dạng JSON cho công cụ tự động:

```bash
terraform show -json tfplan
```

Đầu ra JSON có thể chứa giá trị cấu hình hoặc dữ liệu nhạy cảm tùy module và provider. Không đưa plan file hoặc JSON plan lên nơi lưu trữ công khai; hãy bảo vệ chúng theo chính sách bảo mật state và artifact của tổ chức.

## 9. Thực hành tổng hợp: tạo VPC rồi truy vấn subnet

Giả sử một module cần tạo VPC và một số subnet nội bộ. Sau khi các subnet đã được tạo, một data source truy vấn lại danh sách subnet trong VPC để hiển thị thông tin tổng hợp. Ví dụ này minh họa cả dependency ngầm qua VPC ID và dependency tường minh để chờ subnet hoàn tất.

**variables.tf**

```hcl
variable "vpc_cidr" {
  type    = string
  default = "10.60.0.0/16"
}

variable "private_subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))

  default = {
    private_a = {
      cidr = "10.60.1.0/24"
      az   = "ap-southeast-1a"
    }
    private_b = {
      cidr = "10.60.2.0/24"
      az   = "ap-southeast-1b"
    }
  }
}
```

**main.tf**

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "application-vpc"
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az

  tags = {
    Name = each.key
    Tier = "private"
  }
}

data "aws_subnets" "all_private" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }

  depends_on = [aws_subnet.private]
}

output "queried_private_subnet_ids" {
  value = data.aws_subnets.all_private.ids
}
```

Phân tích thời điểm đọc:

1. Terraform biết trước CIDR của VPC và map `private_subnets`, nên có thể lập kế hoạch địa chỉ các resource.
2. ID của `aws_vpc.application` chưa biết trước khi VPC được tạo. Đối số filter của data source phụ thuộc vào ID này.
3. Các subnet phụ thuộc vào VPC ID và được tạo trong apply.
4. `depends_on` yêu cầu data source chờ các subnet hoàn tất. Khi apply, Terraform đọc danh sách subnet sau các thao tác tạo subnet.
5. Trong plan, danh sách ID của data source có thể hiển thị unknown hoặc được ghi rõ sẽ đọc trong apply. Sau apply, output có danh sách ID cụ thể.

Trong một module sản xuất, nếu chỉ cần ID của các subnet do chính cấu hình tạo, nên tham chiếu trực tiếp `aws_subnet.private[*].id` hoặc một biểu thức map phù hợp. Data source trong ví dụ có ý nghĩa khi mục tiêu là truy vấn lại tập tài nguyên theo điều kiện, bao gồm cả tài nguyên có thể được tạo bởi thành phần khác. Không nên thêm data source chỉ để đọc lại những giá trị mà resource đã cung cấp trực tiếp.

Các lệnh kiểm tra:

```bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan
```

Sau khi review plan và được phép triển khai, chạy apply theo quy trình của môi trường:

```bash
terraform apply
```

Khi apply hoàn tất, kiểm tra output:

```bash
terraform output queried_private_subnet_ids
```

Không cần thực hiện apply trên tài khoản thật chỉ để học cơ chế đọc data source; có thể quan sát bằng ví dụ giả lập hoặc môi trường thực hành được cấp quyền.

## 10. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plan hiển thị `will be read during apply` | Đối số data source chứa giá trị unknown hoặc dependency có thay đổi cần chờ. | Lần theo các đối số và dependency để tìm resource/module tạo ra giá trị chưa biết. |
| Data source không được đọc trong plan dù biến đầu vào đã biết | Có `depends_on` tới managed resource đang thay đổi. | Xác định dependency có cần thiết không; bỏ dependency thừa hoặc giữ lại nếu dữ liệu phải được đọc sau thay đổi. |
| Resource dùng dữ liệu data source bị unknown | Data source bị trì hoãn, nên thuộc tính đầu ra cũng chưa biết. | Xác nhận đây là unknown hợp lệ; tránh dùng giá trị đó làm khóa `for_each` hoặc `count` trong cùng plan. |
| `for_each` báo không xác định được khóa | Collection được dùng làm khóa phụ thuộc data source chỉ đọc trong apply. | Dùng khóa đã biết từ input hoặc tham chiếu trực tiếp resource; cân nhắc tách thành các giai đoạn triển khai. |
| Data source trả về danh sách rỗng | Không có tài nguyên phù hợp, filter sai hoặc truy vấn xảy ra trước khi tài nguyên xuất hiện. | Kiểm tra filter, vùng, tài khoản, tag và dependency; xác nhận dữ liệu có tồn tại. |
| Data source đọc được trong plan nhưng kết quả khác khi chạy plan lần sau | Dữ liệu bên ngoài thay đổi giữa các lần truy vấn. | Xác định nguồn dữ liệu có ổn định không; review lại plan mới trước khi apply. |
| Apply lỗi khi đọc data source | Credential, quyền API, endpoint hoặc dependency chưa sẵn sàng. | Kiểm tra quyền đọc, cấu hình provider và thứ tự dependency; không giả định data source chỉ cần quyền đọc state cục bộ. |

## 11. State, saved plan và dữ liệu nhạy cảm

Kết quả data source được Terraform lưu trong state để mô tả dữ liệu mà cấu hình đang tham chiếu. Vì vậy, dù data source chỉ thực hiện thao tác đọc, giá trị trả về vẫn có thể được ghi vào state và plan file.

Nếu data source truy vấn thông tin nhạy cảm, ví dụ secret version, token hoặc cấu hình chứa thông tin xác thực, cần:

- Bảo vệ backend và state bằng quyền truy cập tối thiểu, mã hóa và cơ chế khóa phù hợp.
- Bảo vệ saved plan và artifact CI/CD có chứa kết quả data source.
- Dùng thuộc tính `sensitive` ở nơi phù hợp để giảm hiển thị giá trị trong output CLI, đồng thời hiểu rằng sensitive không xóa dữ liệu khỏi state.
- Tránh in dữ liệu nhạy cảm qua output, debug log hoặc `terraform show -json` trong pipeline dùng chung.
- Cấp quyền đọc tối thiểu cho identity mà provider sử dụng.

Thời điểm đọc không làm thay đổi yêu cầu bảo vệ dữ liệu. Dù đọc trong plan hay apply, kết quả data source vẫn cần được xử lý theo chính sách bảo mật của module và backend.

## 12. Quy trình xác định thời điểm đọc data source

Khi review một data source, thực hiện lần lượt:

1. **Đọc toàn bộ đối số.** Xác định giá trị đến từ biến, local, resource hay module.
2. **Tìm giá trị unknown.** Đặc biệt chú ý ID, ARN, endpoint hoặc thuộc tính chỉ được provider cấp khi apply.
3. **Kiểm tra dependency.** Xem data source có `depends_on` trực tiếp hoặc gián tiếp tới resource đang thay đổi không.
4. **Đọc thông báo plan.** Xác nhận data source đã được đọc trong plan hay được lên lịch đọc trong apply.
5. **Lần theo nơi sử dụng kết quả.** Kiểm tra output, resource arguments, `count`, `for_each` và các module nhận giá trị data source.
6. **Đánh giá dependency graph.** Dùng tham chiếu trực tiếp khi có thể; chỉ thêm `depends_on` khi cần thể hiện quan hệ ẩn.
7. **Review saved plan.** Đảm bảo các giá trị unknown và thao tác đọc trì hoãn là dự kiến, không làm thay đổi ngoài ý muốn số lượng hoặc địa chỉ resource.
8. **Bảo vệ dữ liệu.** Xác nhận state, plan và log được bảo vệ nếu kết quả data source chứa thông tin nhạy cảm.

## 13. Checklist

Trước khi hoàn tất một thay đổi có data source, hãy kiểm tra:

- Data source đang đọc tài nguyên bên ngoài hay đang truy vấn lại tài nguyên Terraform đã quản lý?
- Các đối số của data source đã biết tại thời điểm plan chưa?
- Có thuộc tính resource nào chưa được tạo nên vẫn unknown không?
- Data source có `depends_on` tới resource/module đang thay đổi không?
- Nếu bị trì hoãn đến apply, các resource và output phụ thuộc có được thiết kế để chấp nhận unknown không?
- Có dùng kết quả unknown làm khóa `for_each` hoặc giá trị `count` không?
- Dependency được thể hiện bằng tham chiếu ngầm hay cần `depends_on` tường minh?
- Plan có hiển thị đúng thao tác đọc và đúng vùng/tài khoản/provider không?
- Kết quả data source có thể thay đổi do hệ thống bên ngoài giữa plan và apply không?
- State, saved plan và log có được bảo vệ phù hợp không?

## Kết luận

Terraform đọc data source trong plan khi đã biết đủ các đối số và không phải chờ một dependency đang thay đổi. Nếu đối số phụ thuộc vào giá trị chỉ có sau khi resource được tạo, hoặc có `depends_on` buộc chờ thay đổi khác, thao tác đọc sẽ được trì hoãn đến apply. Khi hiểu cách unknown lan truyền, dùng tham chiếu ngầm và `depends_on` có chủ đích, đồng thời review plan và bảo vệ state, người vận hành có thể xây dựng dependency graph rõ ràng và dự đoán được thời điểm dữ liệu sẵn sàng.
