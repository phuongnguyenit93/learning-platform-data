# Giảm phụ thuộc quá rộng và tra cứu dữ liệu lặp lại

Terraform lập kế hoạch dựa trên đồ thị phụ thuộc giữa các resource, data source và module. Đồ thị càng phản ánh chính xác quan hệ thực tế, Terraform càng có thể tính toán nhiều nhánh độc lập song song và xác định sớm những giá trị có thể biết ngay ở giai đoạn plan. Ngược lại, một phụ thuộc được khai báo quá rộng có thể buộc Terraform chờ cả một nhóm tài nguyên, trì hoãn việc đọc data source hoặc đánh dấu nhiều giá trị là chưa xác định. Những data source trùng lặp còn làm tăng số lần gọi API, thời gian chờ và nguy cơ chạm giới hạn của nhà cung cấp.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`, nội dung này thuộc chương **Hiệu năng và quy mô**. Tối ưu ở đây bắt đầu từ cách mô tả quan hệ dữ liệu và thứ tự thực thi: giữ các cạnh phụ thuộc cần thiết, loại bỏ cạnh dư thừa, tra cứu dữ liệu bên ngoài đúng một lần trong phạm vi cần thiết rồi tái sử dụng kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cách tham chiếu thuộc tính tạo phụ thuộc ngầm trong đồ thị Terraform.
- Nhận diện `depends_on` ở phạm vi resource hoặc module có thể làm đồ thị rộng hơn nhu cầu thực tế.
- Tổ chức data source để tránh truy vấn lặp lại cùng một đối tượng.
- Truyền kết quả tra cứu qua output và input của module mà vẫn giữ ranh giới module rõ ràng.
- Đánh giá tác động tới thời gian plan/apply, số lần gọi API và khả năng song song hóa.
- Chọn cách đo và điều chỉnh có căn cứ thay vì dựa vào các mẹo như tăng song song hoặc dùng `-target` thường xuyên.

## 1. Terraform sử dụng đồ thị phụ thuộc như thế nào?

Terraform phân tích cấu hình để xây dựng đồ thị các thao tác cần thực hiện. Một node có thể đại diện cho resource, data source hoặc module. Các cạnh thể hiện rằng một thao tác cần thông tin hoặc kết quả từ thao tác khác.

Khi một resource tham chiếu thuộc tính của resource khác, Terraform tạo phụ thuộc ngầm. Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.40.1.0/24"
  availability_zone = var.availability_zone
}
```

Terraform biết subnet cần VPC tồn tại trước vì thuộc tính `vpc_id` tham chiếu trực tiếp `aws_vpc.main.id`. Không cần khai báo thêm `depends_on` cho quan hệ này.

Các nhánh không có quan hệ phụ thuộc có thể được xử lý song song, trong giới hạn song song và các ràng buộc của provider. Vì vậy, đồ thị chính xác vừa giúp bảo đảm thứ tự đúng vừa mở ra cơ hội thực thi đồng thời.

### Phụ thuộc ngầm và phụ thuộc tường minh

Có hai cách biểu diễn quan hệ:

- **Phụ thuộc ngầm:** Terraform suy ra từ biểu thức tham chiếu như `aws_vpc.main.id`, `module.network.subnet_ids` hoặc một output.
- **Phụ thuộc tường minh:** cấu hình `depends_on` để mô tả quan hệ mà biểu thức đầu vào không thể hiện được.

Chỉ dùng phụ thuộc tường minh khi có lý do về thứ tự thực thi mà Terraform không thể suy ra từ dữ liệu. Nếu đã có tham chiếu tạo đúng cạnh, khai báo thêm cùng một phụ thuộc thường không đem lại thông tin mới.

## 2. Vì sao phụ thuộc quá rộng làm chậm plan và apply?

### `depends_on` ở cấp resource

`depends_on` yêu cầu Terraform hoàn tất thao tác trên các đối tượng được liệt kê trước khi xử lý đối tượng hiện tại. Khi danh sách chứa nhiều đối tượng hơn yêu cầu thực tế, Terraform phải tuân theo các cạnh bổ sung đó.

Ví dụ, nếu một instance chỉ cần đợi chính sách IAM gắn vào role của nó, hãy thể hiện đúng quan hệ này:

```hcl
data "aws_iam_policy" "read_only" {
  arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

resource "aws_iam_role" "app" {
  name = "app-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "app_read" {
  role       = aws_iam_role.app.name
  policy_arn = data.aws_iam_policy.read_only.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "app-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  # Đây là quan hệ hành vi cần thiết: policy phải được gắn trước khi máy khởi động.
  depends_on = [aws_iam_role_policy_attachment.app_read]
}
```

Instance đã tham chiếu instance profile nên Terraform tự biết profile cần được tạo trước. Tuy nhiên, việc instance dùng role thông qua profile không tự thể hiện rằng policy attachment phải hoàn tất trước. Trong ví dụ này, phụ thuộc tường minh trỏ tới đúng attachment cần thiết.

### `depends_on` ở cấp module

Một module có thể khai báo `depends_on` tới resource hoặc module khác. Khi đặt ở cấp module, Terraform áp dụng quan hệ đó cho các resource và data source bên trong module được phụ thuộc. Phạm vi rộng này có thể khiến các thao tác độc lập phải chờ nhau.

Ví dụ dưới đây tạo một phụ thuộc toàn module:

```hcl
module "application" {
  source = "./modules/application"

  depends_on = [module.foundation]
}
```

Nếu ứng dụng chỉ cần VPC ID và danh sách subnet từ module nền tảng, hãy truyền các giá trị đó qua input:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.foundation.vpc_id
  subnet_ids = module.foundation.private_subnet_ids
}
```

Các tham chiếu output tạo cạnh phụ thuộc cụ thể tới những giá trị cần thiết. Terraform vẫn biết ứng dụng phải đợi các giá trị đó sẵn sàng, nhưng không bị buộc phải chờ mọi thao tác trong module nền tảng nếu chúng không liên quan.

Một module-level `depends_on` vẫn có thể cần thiết khi toàn bộ module thật sự phụ thuộc vào một hành vi bên ngoài không được biểu diễn bằng dữ liệu đầu vào. Hãy giữ nó trong trường hợp có căn cứ, ghi rõ lý do và kiểm tra tác động tới các data source bên trong module.

### Tác động tới data source và giá trị chưa xác định

Data source thường được đọc trong giai đoạn plan nếu các đối số cần thiết đã biết và không có phụ thuộc buộc nó phải chờ. Nếu Terraform không thể biết đầu vào cho tới apply, hoặc data source có `depends_on` tới một resource đang thay đổi, việc đọc có thể bị trì hoãn tới apply.

Khi một data source bị trì hoãn, các thuộc tính của nó có thể trở thành giá trị chưa xác định trong plan. Các resource sử dụng những thuộc tính đó cũng có thể hiển thị nhiều giá trị `known after apply` hơn. Kết quả là plan kém cụ thể, việc xem xét thay đổi khó hơn và một số thao tác phải chờ thêm.

Một phụ thuộc rộng ở cấp module có thể tạo hiệu ứng này cho nhiều data source không thực sự cần chờ. Do đó, hãy xem các dòng `Reading...`, thời điểm đọc data source và những giá trị bị đánh dấu chưa biết khi phân tích plan.

## 3. Nhận diện tra cứu dữ liệu lặp lại

Data source cho phép Terraform đọc thông tin về đối tượng do hệ thống bên ngoài quản lý, chẳng hạn AMI, VPC có sẵn, subnet, policy hoặc danh tính tài khoản. Mỗi khối data source có địa chỉ riêng trong cấu hình và có thể dẫn tới một lần đọc qua provider trong quá trình plan/apply.

Một số dấu hiệu truy vấn lặp:

- Nhiều module con cùng khai báo data source để tìm một VPC, AMI hoặc policy giống nhau.
- Root module và module con cùng truy vấn một thông tin mà root đã có.
- Cấu hình đọc danh sách lớn từ API rồi lọc ở phía Terraform, trong khi provider hỗ trợ bộ lọc cụ thể.
- Cùng một data source được khai báo nhiều lần với cùng điều kiện chỉ vì nhiều resource cần kết quả đó.
- Một resource do chính cấu hình hiện tại quản lý lại được tra cứu qua data source thay vì tham chiếu trực tiếp.

Không phải mọi data source đều tương ứng với đúng một request HTTP đơn lẻ. Provider có thể thực hiện nhiều request để hoàn tất một lần đọc, và hành vi phụ thuộc vào API. Mục tiêu là giảm các lần tra cứu logic không cần thiết và tránh gọi lặp cùng một thông tin.

### Một data source, nhiều nơi sử dụng

Ví dụ, nếu nhiều module cần cùng một AMI đã được chọn theo bộ lọc, khai báo một lần ở root:

```hcl
data "aws_ami" "application" {
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "name"
    values = ["application-*"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

module "api" {
  source  = "./modules/api"
  ami_id  = data.aws_ami.application.id
}

module "worker" {
  source  = "./modules/worker"
  ami_id  = data.aws_ami.application.id
}
```

Cả hai module dùng cùng kết quả tra cứu. Terraform không cần một data source khác chỉ vì có thêm một consumer. Nếu module API và worker có yêu cầu AMI khác nhau, chúng nên dùng các data source hoặc input riêng với điều kiện rõ ràng thay vì dùng chung một kết quả sai ngữ nghĩa.

### Truyền dữ liệu qua ranh giới module

Nếu root module đã tra cứu VPC và subnet, có thể truyền ID cần thiết cho module con:

```hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

module "application" {
  source = "./modules/application"

  vpc_id     = data.aws_vpc.shared.id
  subnet_ids = data.aws_subnets.private.ids
}
```

Module con nhận những giá trị cần để tạo tài nguyên. Nó không phải tự tìm lại cùng VPC và subnet nếu không có nhu cầu tra cứu độc lập.

Trong module con, khai báo input tương ứng:

```hcl
variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}
```

Thiết kế này làm rõ trách nhiệm: module gọi quyết định đối tượng hạ tầng nào sẽ được dùng; module con triển khai thành phần của nó trên các đầu vào đã nhận.

Không nên truyền cả một object lớn nếu module con chỉ cần hai ID. Đầu vào hẹp giúp giao diện module dễ hiểu, dễ kiểm thử và ít phụ thuộc vào cấu trúc nội bộ của data source.

### Tham chiếu resource đang được quản lý

Nếu một resource được khai báo và quản lý trong cùng cấu hình, hãy tham chiếu trực tiếp thuộc tính của nó thay vì tra cứu lại bằng data source.

Ví dụ:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.log_bucket_name
}

resource "aws_s3_bucket_lifecycle_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    id     = "expire-old-objects"
    status = "Enabled"

    expiration {
      days = 90
    }
  }
}
```

Tham chiếu `aws_s3_bucket.logs.id` thể hiện cả giá trị cần dùng lẫn phụ thuộc. Nếu tạo thêm data source để tìm bucket vừa tạo, cấu hình sẽ phải tra cứu một đối tượng đã có địa chỉ resource trong state và có thể thêm một lần gọi API không cần thiết.

Data source phù hợp khi đối tượng được quản lý bên ngoài phạm vi cấu hình hiện tại, hoặc khi cần đọc thông tin do hệ thống khác sở hữu.

## 4. Tái sử dụng kết quả mà vẫn giữ cấu hình dễ hiểu

### Dùng local values cho biểu thức được lặp lại

Local value giúp đặt tên cho một biểu thức hoặc kết quả đã có để nhiều phần cấu hình sử dụng nhất quán:

```hcl
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name

  common_tags = {
    Environment = var.environment
    AccountId   = local.account_id
    Region      = local.region
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "${var.name_prefix}-artifacts-${local.account_id}"

  tags = local.common_tags
}

resource "aws_s3_bucket" "backups" {
  bucket = "${var.name_prefix}-backups-${local.account_id}"

  tags = local.common_tags
}
```

Ở đây, hai data source được khai báo một lần và local values đặt tên cho thuộc tính được tái sử dụng. `locals` không phải cache bền vững giữa các lần chạy Terraform và không biến một truy vấn lặp thành dữ liệu được lưu vĩnh viễn. Nếu khai báo hai data source giống nhau ở hai địa chỉ khác nhau, việc gán kết quả vào local sau đó không xóa bỏ hai lần tra cứu đó.

### Dùng output để công bố dữ liệu module sở hữu

Module nên công bố những giá trị mà consumer cần thông qua output:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID của VPC do module quản lý"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách subnet riêng"
  value       = aws_subnet.private[*].id
}
```

Root module có thể dùng các output này làm input cho module khác. Cách này giúp consumer không cần biết resource nội bộ có tên gì và không phải tra cứu lại các tài nguyên mà module sở hữu.

Output không nên công bố dữ liệu nhạy cảm nếu consumer không cần. Hãy thiết kế giao diện module với các giá trị tối thiểu cần thiết.

### Chọn nơi thực hiện data lookup

Có hai lựa chọn thường gặp:

| Vị trí tra cứu | Phù hợp khi | Cần lưu ý |
|---|---|---|
| Root module | Nhiều module con dùng chung một đối tượng hoặc cùng một kết quả tra cứu | Root chịu trách nhiệm chọn đối tượng và truyền đầu vào |
| Module con | Module tự chịu trách nhiệm tìm một đối tượng bên ngoài theo hợp đồng riêng | Nhiều instance của module có thể lặp lại cùng truy vấn nếu không thiết kế đầu vào phù hợp |

Không có quy tắc rằng mọi data source đều phải đặt ở root. Nếu module là một đơn vị độc lập và tự xác định đối tượng tích hợp bên ngoài, tra cứu bên trong có thể làm giao diện module đơn giản hơn. Nhưng nếu nhiều module cùng tìm một đối tượng giống nhau, hãy cân nhắc đưa kết quả lên tầng gọi và truyền xuống.

## 5. Thu hẹp truy vấn ngay tại provider

Một data source có thể trả về nhiều kết quả. Nếu chỉ cần một đối tượng, hãy dùng bộ lọc cụ thể mà provider hỗ trợ để giảm lượng dữ liệu trả về và công việc lọc ở phía Terraform.

Ví dụ, thay vì lấy danh sách instance rộng rồi lọc theo tag trong local, hãy dùng filter ở data source:

```hcl
data "aws_instances" "web" {
  instance_tags = {
    Role        = "web"
    Environment = var.environment
  }

  instance_state_names = ["running"]
}

locals {
  web_instance_ids = data.aws_instances.web.ids
}
```

Ví dụ này giới hạn tập instance theo tag và trạng thái ngay tại truy vấn. Cú pháp filter cụ thể phụ thuộc data source và phiên bản provider; hãy chọn những thuộc tính được tài liệu của provider hỗ trợ.

Các nguyên tắc hữu ích:

- Lọc theo ID, tag, trạng thái, vùng hoặc thuộc tính định danh ngay trong data source nếu API/provider hỗ trợ.
- Tránh đọc tất cả đối tượng rồi lọc cục bộ khi có thể truy vấn chính xác hơn.
- Chỉ yêu cầu các trường cần thiết nếu API/provider có khả năng chọn trường.
- Không thực hiện một lookup cho mỗi phần tử nếu một truy vấn có thể trả về tập kết quả cần dùng.
- Không dùng một kết quả tra cứu chung cho các môi trường, vùng hoặc tài khoản khác nhau nếu điều kiện lựa chọn không giống nhau.

## 6. Những trường hợp phụ thuộc và tra cứu cần được giữ lại

Tối ưu đồ thị không có nghĩa là loại bỏ mọi phụ thuộc hoặc gom mọi lookup thành một. Cạnh và data source cần được giữ khi chúng biểu diễn điều kiện thật.

### Phụ thuộc hành vi không thể biểu diễn bằng giá trị

Có những trường hợp một thao tác cần chờ một thao tác khác dù không đọc trực tiếp thuộc tính của nó. Ví dụ instance phải đợi policy attachment hoàn tất trước khi khởi động để có quyền cần thiết. Đây là lý do hợp lệ cho một `depends_on` hẹp.

Hãy đặt comment giải thích hành vi cần bảo đảm. Người đọc sau này sẽ biết tại sao cạnh này tồn tại và có thể đánh giá lại khi kiến trúc thay đổi.

### Lookup phụ thuộc vào tài nguyên vừa được tạo

Một data source có thể cần đọc đối tượng được tạo hoặc cập nhật trong cùng lần apply. Khi đó, phụ thuộc và việc trì hoãn đọc có thể là cần thiết để nhận dữ liệu mới nhất. Đừng cố ép data source đọc ở plan nếu đầu vào chưa tồn tại hoặc chưa ổn định.

### Lookup có điều kiện khác nhau

Hai data source cùng loại nhưng dùng region, account, environment hoặc filter khác nhau không phải truy vấn trùng. Chúng đại diện cho các đối tượng khác nhau và cần được giữ riêng.

### Ranh giới sở hữu khác nhau

Nếu module khác hoặc một nhóm khác sở hữu resource, data source có thể là giao diện đọc phù hợp. Không nên thay data source bằng một tham chiếu resource không tồn tại trong state của cấu hình hiện tại.

## 7. Đo hiệu quả sau khi chỉnh sửa

Đừng đánh giá thành công chỉ bằng số dòng HCL ít hơn. Hãy so sánh hành vi trước và sau với cùng workspace, cùng phiên bản Terraform/provider và cùng đầu vào.

Có thể ghi nhận:

| Chỉ số | Cách quan sát | Điều cần tìm |
|---|---|---|
| Thời gian plan | Đo thời gian lệnh plan | Có giảm sau khi loại bỏ phụ thuộc dư thừa không? |
| Thời gian apply | Đo thời gian hoàn thành apply | Các nhánh độc lập có được chạy song song hơn không? |
| Số lần đọc data source | Quan sát log Terraform/provider và dấu vết API | Cùng đối tượng còn bị tra cứu nhiều lần không? |
| Giá trị chưa xác định | So sánh plan trước và sau | Có ít giá trị `known after apply` do lookup bị trì hoãn hơn không? |
| Lỗi throttling hoặc retry | Đọc lỗi provider và log API | Số request lặp hoặc áp lực API có giảm không? |
| Độ rõ của plan | Review plan | Thay đổi có dễ hiểu và dự đoán hơn không? |

Một quy trình đo có thể thực hiện như sau:

1. Lưu lại thời gian plan/apply, các dòng đọc data source và các giá trị chưa xác định ở bản hiện tại.
2. Chọn một cụm phụ thuộc hoặc lookup có dấu hiệu dư thừa.
3. Thay đổi một nhóm nhỏ: bỏ cạnh trùng, thu hẹp `depends_on`, hoặc dùng chung một data source.
4. Chạy `terraform validate` và tạo plan mới trong cùng điều kiện.
5. So sánh số thao tác, thứ tự, giá trị plan và thời gian.
6. Xác nhận các điều kiện thứ tự cần thiết vẫn được giữ và thay đổi không làm mất đối tượng cần quản lý.

Không dùng `-target` như cách tối ưu thường xuyên để né một đồ thị phụ thuộc rộng. Targeted operation chỉ tác động tới một phần đồ thị và có thể để lại thay đổi chưa được xử lý ở nơi khác. Nó hữu ích trong một số tình huống khôi phục hoặc thao tác có chủ đích, nhưng không thay thế việc sửa quan hệ phụ thuộc trong cấu hình.

Tương tự, giảm `-parallelism` có thể giúp hạn chế áp lực lên API hoặc xử lý throttling trong môi trường cụ thể, nhưng không làm giảm số lookup trùng lặp. Tăng `-parallelism` cũng không thể vượt qua một cạnh phụ thuộc bắt buộc. Hãy xử lý nguyên nhân trước khi điều chỉnh tham số thực thi.

Không tắt refresh hoặc bỏ qua dữ liệu mới nhất chỉ để rút ngắn thời gian plan mà chưa hiểu rủi ro. Plan cần thông tin đủ mới để đánh giá thay đổi. Nếu provider hoặc API chậm, hãy đo riêng thời gian đọc và xác định lookup nào thực sự cần thiết.

## 8. Ví dụ tổng hợp: dùng chung thông tin mạng cho nhiều module

Giả sử một hệ thống có module mạng, API và worker. Root module tra cứu một VPC hiện hữu, sau đó dùng output hoặc input để chia sẻ ID và subnet:

```hcl
data "aws_vpc" "selected" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.selected.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

module "api" {
  source = "./modules/api"

  vpc_id     = data.aws_vpc.selected.id
  subnet_ids = data.aws_subnets.private.ids
}

module "worker" {
  source = "./modules/worker"

  vpc_id     = data.aws_vpc.selected.id
  subnet_ids = data.aws_subnets.private.ids
}
```

Trong cấu trúc này, root module thực hiện lookup VPC và subnet một lần trong cấu hình. Cả API và worker nhận cùng dữ liệu đầu vào. Các tham chiếu tạo phụ thuộc ngầm tới kết quả tra cứu, do đó không cần thêm `depends_on = [data.aws_vpc.selected, data.aws_subnets.private]` cho từng module.

Nếu worker cần một subnet riêng với tiêu chí khác, hãy bổ sung lookup phù hợp hoặc truyền một danh sách đã chọn theo hợp đồng rõ ràng. Không ép hai module dùng cùng tập subnet chỉ để giảm số data source nếu điều đó làm sai yêu cầu kiến trúc.

## 9. Lỗi thường gặp khi tối ưu

- **Xóa mọi `depends_on`:** có thể làm mất quan hệ hành vi mà Terraform không suy ra được. Chỉ loại bỏ cạnh dư thừa sau khi xác định lý do tồn tại của nó.
- **Thay mọi data source bằng local:** local chỉ đặt tên và tái sử dụng biểu thức; nó không đọc tài nguyên bên ngoài và không cache API qua các lần chạy.
- **Đưa tất cả lookup lên root:** có thể khiến module con phụ thuộc vào quá nhiều chi tiết của root. Chỉ chia sẻ kết quả khi có nhiều consumer hoặc cần kiểm soát lựa chọn ở tầng gọi.
- **Dùng data source để tìm resource do chính cấu hình quản lý:** làm mất lợi ích của tham chiếu trực tiếp và có thể thêm một lần đọc API.
- **Tra cứu tập dữ liệu quá rộng:** gây tải API và xử lý thừa. Hãy thu hẹp filter tại provider.
- **Thêm `depends_on` ở cấp module để chữa lỗi thứ tự:** có thể trì hoãn nhiều data source và làm plan kém cụ thể. Xác định đúng hành vi cần chờ rồi thu hẹp cạnh.
- **Chạy targeted plan/apply như thói quen:** có thể bỏ sót thay đổi liên quan trong đồ thị. Hãy sửa cấu hình và xem toàn bộ plan trong quy trình bình thường.
- **Chỉ đo tổng thời gian:** không chỉ ra nút thắt nằm ở provider, data source, dependency hay API. Hãy quan sát từng nhóm thao tác.

## Tự kiểm tra

1. Vì sao tham chiếu `module.network.private_subnet_ids` thường tốt hơn khai báo `depends_on = [module.network]` nếu ứng dụng chỉ cần danh sách subnet?
2. Một root module và ba module con cùng tra cứu một VPC theo cùng tag. Bạn sẽ tổ chức lookup và input như thế nào?
3. Vì sao local value không phải bộ nhớ cache cho data source?
4. Khi nào một data source bị trì hoãn tới apply, và điều đó ảnh hưởng thế nào tới giá trị trong plan?
5. Một nhóm đã giảm số data source nhưng thời gian apply không thay đổi. Bạn cần đo thêm điều gì trước khi kết luận tối ưu không hiệu quả?

Một câu trả lời tốt cần nêu rõ quan hệ dữ liệu thực tế, cạnh phụ thuộc nào cần giữ, lookup nào có thể tái sử dụng và bằng chứng dùng để so sánh hiệu năng.
