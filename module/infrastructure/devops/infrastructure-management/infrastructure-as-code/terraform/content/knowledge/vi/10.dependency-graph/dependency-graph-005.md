# Nhận diện phụ thuộc quá rộng làm nhiều giá trị chưa biết trong plan

Terraform xây dựng đồ thị phụ thuộc để xác định thứ tự đọc dữ liệu, tạo, cập nhật và xóa tài nguyên. Khi cấu hình thể hiện đúng quan hệ giữa các thành phần, Terraform có thể lập kế hoạch chính xác và thực hiện những nhánh độc lập song song. Nếu khai báo phụ thuộc rộng hơn mức cần thiết, Terraform phải thận trọng hơn: nhiều thao tác bị trì hoãn, data source có thể chỉ được đọc trong apply và nhiều thuộc tính hiển thị là `(known after apply)` dù một số giá trị có thể xác định sớm hơn.

Trong quản lý hạ tầng bằng Terraform và HCL, phụ thuộc là một phần của cách mô tả kiến trúc. Người viết cần biết khi nào tham chiếu trực tiếp đã đủ để Terraform suy ra thứ tự, khi nào cần `depends_on` cho một quan hệ ẩn và vì sao phụ thuộc ở cấp module có thể làm phạm vi ảnh hưởng lớn hơn dự kiến.

## 1. Dependency graph điều khiển thứ tự thực thi

Terraform biểu diễn các thành phần cần đánh giá hoặc thao tác thành những node trong đồ thị. Quan hệ phụ thuộc tạo ra cạnh có hướng: thành phần cần dữ liệu hoặc cần một thao tác khác hoàn tất sẽ được xử lý sau thành phần mà nó phụ thuộc.

Ví dụ, subnet cần VPC ID:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"
}
```

Biểu thức `aws_vpc.main.id` tạo phụ thuộc ngầm (implicit dependency). Terraform biết subnet cần ID của VPC nên phải tạo VPC trước. Khi ID chưa tồn tại, plan có thể hiển thị `vpc_id` là `(known after apply)`. Giá trị unknown ở đây là cần thiết vì AWS chỉ cấp ID khi VPC được tạo; quan hệ phụ thuộc vẫn chính xác và hẹp.

Đồ thị cũng cho phép các node không phụ thuộc nhau được xử lý song song, trong giới hạn song song do Terraform cấu hình. Vì vậy, mỗi cạnh phụ thuộc bổ sung đều có thể làm giảm số thao tác có thể chạy đồng thời hoặc làm một số dữ liệu chỉ được xác định muộn hơn.

## 2. Phụ thuộc ngầm qua tham chiếu biểu thức

Phần lớn quan hệ nên được thể hiện bằng tham chiếu trực tiếp tới output của resource, data source hoặc module. Terraform phân tích biểu thức để suy ra phụ thuộc mà không cần người viết khai báo thêm `depends_on`.

Ví dụ, security group nhận VPC ID trực tiếp:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_security_group" "app" {
  name   = "application-sg"
  vpc_id = aws_vpc.main.id
}
```

`aws_security_group.app` phụ thuộc vào `aws_vpc.main` vì biểu thức `vpc_id` đọc thuộc tính ID của VPC. Đây là phụ thuộc chính xác: Terraform chỉ cần bảo đảm VPC sẵn sàng trước khi tạo security group.

Tham chiếu trực tiếp còn làm cấu hình tự mô tả. Người đọc thấy rõ giá trị nào được truyền giữa các thành phần và Terraform có thể tính toán thứ tự dựa trên dữ liệu thực sự được sử dụng.

## 3. Phụ thuộc tường minh bằng `depends_on`

Đôi khi có quan hệ thứ tự thật nhưng không xuất hiện trong biểu thức HCL. Ví dụ, một resource cần IAM policy được gắn vào role trước khi ứng dụng bắt đầu sử dụng role đó, trong khi resource ứng dụng không tham chiếu thuộc tính của policy. Khi Terraform không thể suy ra quan hệ từ biểu thức, có thể khai báo phụ thuộc tường minh:

```hcl
resource "aws_iam_role" "app" {
  name               = "application-role"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

data "aws_iam_policy_document" "assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "app_access" {
  statement {
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::example-assets-bucket/*"]
  }
}

resource "aws_iam_policy" "app" {
  name   = "application-access"
  policy = data.aws_iam_policy_document.app_access.json
}

resource "aws_iam_role_policy_attachment" "app_access" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "application-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [aws_iam_role_policy.app_access]
}
```

Trong ví dụ, instance nhận instance profile qua tham chiếu trực tiếp; profile lại tham chiếu role. Những biểu thức đó đã tạo các phụ thuộc cần thiết cho role và profile. Instance còn cần chờ policy attachment hoàn tất trước khi khởi động workload sử dụng quyền của role, nhưng không đọc thuộc tính nào từ attachment. `depends_on` bổ sung quan hệ ẩn cụ thể này.

`depends_on` nhận danh sách tham chiếu tới resource hoặc module trong phạm vi hợp lệ. Nó chỉ nên được dùng khi có một phụ thuộc ẩn đã xác định rõ. Nếu quan hệ đã được thể hiện bằng một biểu thức, thêm `depends_on` lặp lại thường không tăng độ chính xác mà có thể làm đồ thị khó hiểu hơn.

## 4. Phụ thuộc quá rộng là gì?

Phụ thuộc quá rộng xuất hiện khi một thành phần được yêu cầu chờ toàn bộ resource hoặc module khác dù nó chỉ cần một giá trị cụ thể hoặc chỉ phụ thuộc vào một phần nhỏ của thành phần đó.

Một ví dụ thường gặp là đặt `depends_on` ở block gọi module:

```hcl
module "foundation" {
  source = "./modules/foundation"
}

module "application" {
  source = "./modules/application"

  depends_on = [module.foundation]
}
```

Khai báo này yêu cầu module `application` chờ module `foundation` theo phạm vi phụ thuộc của module. Những resource và data source bên trong module ứng dụng có thể bị trì hoãn dù một số thành phần chỉ cần một output cụ thể từ foundation. Các truy vấn data source có thể chuyển từ plan sang apply; các thuộc tính phụ thuộc vào kết quả đó trở thành unknown trong plan.

Nếu module ứng dụng chỉ cần VPC ID, cách truyền output cụ thể thường thể hiện quan hệ hẹp hơn:

```hcl
module "foundation" {
  source = "./modules/foundation"
}

module "application" {
  source = "./modules/application"

  vpc_id = module.foundation.vpc_id
}
```

Ở đây đầu vào `vpc_id` thể hiện rõ dữ liệu ứng dụng cần từ foundation. Terraform có thể xây dựng quan hệ dựa trên giá trị được tham chiếu thay vì buộc toàn bộ module ứng dụng phụ thuộc vào toàn bộ module foundation. Module con vẫn cần khai báo biến `vpc_id` tương ứng.

Không phải mọi module-level `depends_on` đều sai. Nó phù hợp khi toàn bộ module thực sự cần chờ một module khác vì một quan hệ ẩn không thể biểu đạt bằng đầu vào/đầu ra. Vấn đề là phạm vi phụ thuộc rộng hơn yêu cầu thực tế.

## 5. Vì sao phụ thuộc rộng làm nhiều giá trị unknown?

Terraform phải bảo đảm plan không giả định dữ liệu ổn định khi một dependency có thể thay đổi trước khi thành phần phụ thuộc được xử lý. Khi một data source hoặc resource bị ràng buộc phải chờ một thao tác khác, Terraform có thể không đọc hoặc tính giá trị đó ở giai đoạn plan.

Giá trị unknown thường lan truyền qua các biểu thức sử dụng nó. Ví dụ:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.approved.id
  instance_type = var.instance_type
}
```

Nếu tiêu chí truy vấn AMI đã biết và data source không phải chờ một dependency đang thay đổi, Terraform thường có thể đọc data source trong plan. Khi đó AMI ID đã biết và có thể hiển thị rõ trong plan.

Nếu thêm một phụ thuộc tường minh không cần thiết:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  depends_on = [module.foundation]
}
```

Terraform phải chờ module foundation hoàn tất theo phụ thuộc khai báo trước khi đọc data source. Nếu foundation có thay đổi cần apply, việc đọc data source có thể bị trì hoãn tới apply; `data.aws_ami.approved.id` khi đó trở thành unknown trong plan và thuộc tính `ami` của EC2 cũng có thể hiển thị `(known after apply)`.

Data source trong ví dụ không thực sự cần module foundation để tìm AMI. `depends_on` đã tạo một ràng buộc không cần thiết, khiến Terraform mất khả năng xác định AMI sớm và làm plan kém thông tin hơn.

## 6. Data source bị trì hoãn từ plan sang apply

Terraform thường đọc data source trong giai đoạn plan nếu các đối số truy vấn đã biết và các dependency cần thiết không có thay đổi đang chờ apply. Nếu đối số truy vấn chưa biết, hoặc data source có dependency cần chờ một thay đổi, việc đọc có thể được lên lịch ở apply.

Trong plan, data source bị trì hoãn thường được thể hiện bằng thông báo cho biết nó sẽ được đọc trong apply. Các thuộc tính kết quả của nó trở thành unknown. Khi resource khác sử dụng các thuộc tính đó, unknown có thể lan sang đối số cấu hình hoặc output tương ứng.

Một số nguyên nhân thường gặp:

- Data source nhận ID từ một resource mới, ID chỉ có sau khi resource được tạo.
- Data source có `depends_on` tới resource đang được cập nhật hoặc thay thế.
- Data source phụ thuộc module-level `depends_on` có phạm vi lớn.
- Một giá trị truy vấn được tính từ output chưa biết của thành phần khác.

Không phải mọi dòng `(known after apply)` đều là dấu hiệu lỗi. ID của resource mới thường unknown một cách tự nhiên. Cần xem xét liệu unknown có xuất phát từ dữ liệu thật sự chưa tồn tại hay do một dependency thừa khiến Terraform phải trì hoãn thao tác có thể thực hiện sớm hơn.

## 7. Dấu hiệu nhận biết phụ thuộc quá rộng trong plan

Khi review plan, hãy chú ý các dấu hiệu sau:

| Dấu hiệu | Điều có thể đang xảy ra | Cách kiểm tra |
|---|---|---|
| Nhiều data source chuyển sang “will be read during apply” | Data source đang chờ dependency thay đổi hoặc chưa biết | Xem `depends_on` trực tiếp và phụ thuộc kế thừa từ module |
| Nhiều thuộc tính trước đây đã biết chuyển thành `(known after apply)` | Một giá trị upstream hoặc data source bị trì hoãn | Lần theo biểu thức tạo ra giá trị và node đầu tiên bị unknown |
| Thay đổi một module khiến nhiều module khác có plan rộng | Có module-level dependency hoặc output phụ thuộc quá nhiều | Kiểm tra các block `module` và đầu vào/đầu ra giữa chúng |
| Plan cập nhật nhiều resource dù cấu hình của chúng không đổi | Một phụ thuộc rộng làm Terraform phải tính toán lại hoặc chờ dữ liệu | So sánh dependency graph trước/sau và xác định cạnh không cần thiết |
| Plan khó review vì nhiều giá trị chỉ biết sau apply | Quan hệ dữ liệu chưa được thể hiện rõ hoặc bị trì hoãn | Kiểm tra input, output, data source và explicit dependency |

Một plan có nhiều unknown không tự động chứng minh cấu hình có phụ thuộc quá rộng. Hãy phân loại từng giá trị: giá trị do API cấp sau khi tạo, giá trị phụ thuộc vào thay đổi thực sự, giá trị của data source bị trì hoãn và giá trị bị unknown do cạnh phụ thuộc dư thừa.

## 8. Phân tích dependency graph

Có thể xuất đồ thị phụ thuộc để xem các quan hệ Terraform đã xây dựng:

```bash
terraform graph
```

Lệnh tạo biểu diễn DOT của dependency graph. Có thể lưu và chuyển qua Graphviz để xem trực quan:

```bash
terraform graph > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

Đồ thị có thể chứa nhiều node nội bộ như biến, output, provider, resource và module. Khi điều tra, tập trung vào nhánh liên quan tới data source hoặc resource có nhiều giá trị unknown. Tìm các cạnh đi từ module hoặc resource không liên quan tới node đang bị trì hoãn.

Có thể xem plan đã lưu để đối chiếu với đồ thị:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Plan cho biết hành động và giá trị dự kiến; đồ thị giúp giải thích quan hệ thứ tự. Kết hợp hai nguồn giúp xác định unknown có phải do dependency thật hay do cấu hình `depends_on` quá rộng.

## 9. Thiết kế module với đầu vào và đầu ra hẹp

Module dễ kết hợp khi nó công bố các output đúng với dữ liệu mà module khác cần và nhận các input rõ ràng. Nếu module ứng dụng cần VPC ID, subnet ID và security group ID, hãy truyền các giá trị đó thay vì đặt toàn bộ module phụ thuộc vào module mạng.

Ví dụ module mạng công bố output:

```hcl
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách ID subnet riêng"
  value       = aws_subnet.private[*].id
}
```

Root module truyền đúng dữ liệu cho module ứng dụng:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  vpc_id            = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
}
```

Trong module ứng dụng, khai báo input tương ứng:

```hcl
variable "vpc_id" {
  type        = string
  description = "VPC ID để triển khai ứng dụng"
}

variable "private_subnet_ids" {
  type        = list(string)
  description = "Các subnet riêng dùng cho ứng dụng"
}
```

Giao diện này thể hiện quan hệ dữ liệu rõ ràng. Nếu module ứng dụng còn cần chờ một thao tác ẩn khác trong module mạng, hãy xác định đúng resource hoặc module có trách nhiệm cho thao tác đó rồi bổ sung phụ thuộc tường minh ở phạm vi nhỏ nhất có thể.

## 10. Thu hẹp `depends_on` đúng cách

Khi đã xác định có phụ thuộc ẩn, hãy đặt `depends_on` trên resource hoặc module thực sự cần chờ. Tránh đặt ở cấp module nếu chỉ một resource con cần quan hệ đó.

Ví dụ phụ thuộc hẹp ở resource:

```hcl
resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "application-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [aws_iam_role_policy_attachment.app]
}
```

Nếu chỉ resource EC2 cần chờ policy attachment, khai báo tại resource đó giúp các resource khác trong module không phải nhận thêm cùng một cạnh phụ thuộc.

Trước khi giữ `depends_on`, hãy tự hỏi:

1. Có một quan hệ thứ tự thật sự mà tham chiếu biểu thức không thể thể hiện không?
2. Thành phần nào thực sự phải chờ?
3. Có thể thay bằng cách truyền output cụ thể hoặc tham chiếu trực tiếp không?
4. Việc thêm cạnh có khiến data source bị trì hoãn hoặc nhiều giá trị thành unknown không?

Nếu không xác định được quan hệ ẩn cụ thể, không nên thêm `depends_on` chỉ để “chắc chắn”. Phụ thuộc thừa có thể làm giảm song song và làm plan khó đọc.

## 11. Phân biệt unknown hợp lý và unknown do thiết kế

Khi xem plan, hãy so sánh thời điểm Terraform có thể biết một giá trị với dependency graph của giá trị đó.

| Loại giá trị | Ví dụ | Unknown có hợp lý không? |
|---|---|---|
| ID của resource mới | `aws_vpc.main.id` trước khi tạo VPC | Có, nền tảng chưa cấp ID |
| Thuộc tính từ API sau khi tạo | Endpoint của dịch vụ mới | Có, provider chưa nhận kết quả |
| Data source có đối số phụ thuộc resource mới | Truy vấn chi tiết theo ID vừa tạo | Có thể, cần đọc sau khi resource sẵn sàng |
| Data source có tiêu chí truy vấn đã biết nhưng bị `depends_on` tới module không liên quan | Tra AMI nhưng chờ module logging | Thường là dependency thừa cần xem lại |
| Output phụ thuộc vào nhiều resource đang thay đổi | Tổng hợp endpoint từ các module đang triển khai | Có thể hợp lý, cần xác định nguồn unknown upstream |

Không nên tối ưu bằng cách ép mọi giá trị phải biết trong plan. Mục tiêu là để Terraform biết sớm những gì có thể biết và chỉ trì hoãn những thao tác thực sự phụ thuộc vào kết quả apply.

## 12. Quy trình xử lý một plan có nhiều giá trị unknown

Khi plan đột nhiên có nhiều `(known after apply)`, có thể xử lý theo trình tự:

1. Xác định data source hoặc resource nào bị trì hoãn, tìm thông báo “will be read during apply” trong plan.
2. Lần theo các thuộc tính unknown tới biểu thức đầu tiên tạo ra chúng.
3. Kiểm tra đối số truy vấn data source có phụ thuộc ID hoặc output chưa biết hay không.
4. Kiểm tra `depends_on` ở resource và module, đặc biệt các module-level dependency mới được thêm.
5. Xác định quan hệ nào đã được thể hiện bằng tham chiếu trực tiếp và quan hệ nào thật sự là phụ thuộc ẩn.
6. Loại bỏ cạnh không cần thiết hoặc thu hẹp phụ thuộc về đúng resource cần chờ.
7. Tạo plan mới và so sánh số data source được đọc trong plan, số giá trị unknown và phạm vi resource thay đổi.

Không thay đổi state hoặc apply chỉ để làm plan ngắn hơn. Trước hết cần sửa cách mô tả dependency, sau đó xem plan mới có còn bảo toàn đúng thứ tự triển khai và hành vi hệ thống hay không.

## 13. Lỗi thường gặp và cách khắc phục

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Thêm `depends_on` vào cả module | Muốn bảo đảm thứ tự nhưng chưa xác định node cần chờ | Thay bằng tham chiếu input/output hoặc đặt phụ thuộc ở resource cụ thể |
| Data source bị đọc trong apply dù đầu vào đã có | Data source có dependency đang thay đổi hoặc phụ thuộc module-level quá rộng | Kiểm tra `depends_on` trực tiếp và gián tiếp |
| Nhiều output chuyển thành unknown | Output tổng hợp các giá trị từ resource/data source bị trì hoãn | Lần theo từng output và tìm nguồn unknown đầu tiên |
| Thêm `depends_on` để sửa lỗi race condition nhưng plan trở nên rộng | Quan hệ ẩn chưa được giới hạn đúng phạm vi | Xác định thao tác thực sự cần chờ, đặt dependency ở resource nhỏ nhất phù hợp |
| Xóa toàn bộ `depends_on` khiến triển khai sai thứ tự | Một phụ thuộc ẩn là cần thiết | Khôi phục cạnh cần thiết, thay các cạnh còn lại bằng tham chiếu rõ ràng |
| Đồ thị khó đọc hoặc có nhiều cạnh | Module phụ thuộc lẫn nhau hoặc phụ thuộc bị khai báo dư | Phân tách module, thiết kế output/input rõ và xem lại phụ thuộc vòng |

Một số dependency là bắt buộc để bảo đảm thứ tự và an toàn. Không nên xóa phụ thuộc chỉ vì nó làm plan có unknown. Cần giữ lại quan hệ thật, loại bỏ quan hệ thừa và xác minh bằng plan cùng đồ thị sau thay đổi.

## 14. Thực hành tốt khi thiết kế dependency graph

Khi viết Terraform, hãy ưu tiên tham chiếu trực tiếp để Terraform suy ra dependency. Thiết kế module với input/output cụ thể để thể hiện dữ liệu cần trao đổi. Dùng `depends_on` khi có quan hệ ẩn và đặt ở phạm vi hẹp nhất có thể. Khi plan có nhiều giá trị unknown, kiểm tra data source bị trì hoãn và lần theo các cạnh phụ thuộc trước khi thay đổi cấu hình.

Một dependency graph tốt không nhất thiết có ít cạnh nhất; nó có đúng những cạnh cần thiết để Terraform thực hiện thay đổi an toàn và chính xác. Phụ thuộc quá rộng làm mất thông tin có thể xác định sớm, giảm khả năng chạy song song và khiến plan khó review. Khi các quan hệ được mô tả rõ và đúng phạm vi, Terraform có thể tạo kế hoạch dễ hiểu hơn, phát hiện thay đổi đáng tin cậy hơn và triển khai hạ tầng với ít trì hoãn không cần thiết.
