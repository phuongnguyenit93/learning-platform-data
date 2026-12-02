# Phân biệt đối số cấu hình với thuộc tính do provider tính toán

Khi khai báo resource hoặc data source trong Terraform, HCL có thể chứa những giá trị người viết cấu hình phải cung cấp và những giá trị chỉ được provider trả về sau khi đọc hoặc tạo tài nguyên. Phân biệt hai nhóm này giúp tránh gán nhầm thuộc tính chỉ đọc, hiểu đúng nội dung execution plan và biết khi nào một giá trị chỉ có thể sử dụng sau khi apply.

Trong quản lý hạ tầng bằng Terraform và HCL, resource mô tả một đối tượng mà Terraform quản lý vòng đời, còn data source truy vấn thông tin từ một đối tượng hoặc dịch vụ có sẵn. Provider định nghĩa schema cho từng resource và data source. Schema quy định trường nào cần cấu hình, trường nào có thể bỏ qua và trường nào do provider tính toán.

## 1. Đối số cấu hình và thuộc tính đầu ra

Một block resource có dạng:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Các biểu thức `ami` và `instance_type` là những đối số cấu hình mà người viết cung cấp cho resource. Terraform chuyển các giá trị này qua provider để tạo hoặc điều chỉnh máy ảo. Sau khi provider làm việc với API của nền tảng, nó có thể trả về các thông tin như ID, ARN, địa chỉ IP hoặc trạng thái hiện tại.

Có thể đọc những giá trị do provider trả về bằng cách tham chiếu resource:

```hcl
output "instance_id" {
  description = "ID của máy ảo được quản lý"
  value       = aws_instance.web.id
}

output "instance_public_ip" {
  description = "Địa chỉ IPv4 công khai của máy ảo"
  value       = aws_instance.web.public_ip
}
```

`aws_instance.web.id` và `aws_instance.web.public_ip` là các thuộc tính đầu ra được đọc từ state sau khi provider cung cấp giá trị. Người cấu hình không tự đặt ID hay địa chỉ IP được AWS cấp cho máy ảo. Terraform dùng các thuộc tính đó để nối dữ liệu giữa các resource, tạo output và xây dựng dependency graph.

Trong tài liệu Terraform, từ *argument* thường chỉ giá trị cấu hình mà người dùng truyền vào block; từ *attribute* thường chỉ giá trị có thể đọc từ resource hoặc data source. Về cú pháp HCL, cả hai đều xuất hiện dưới dạng thuộc tính `tên = biểu_thức`, nhưng quyền ghi và ý nghĩa của chúng do schema provider quyết định.

## 2. Schema provider: Required, Optional và Computed

Provider định nghĩa schema cho mỗi resource và data source. Với resource, các trạng thái thường gặp là:

| Trạng thái schema | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Required | Người cấu hình phải cung cấp giá trị | Bỏ qua trường sẽ khiến cấu hình không hợp lệ |
| Optional | Người cấu hình có thể cung cấp hoặc bỏ qua | Provider xử lý theo schema và API khi trường không được đặt |
| Computed | Provider xác định và trả về giá trị | Chỉ đọc từ resource hoặc data source, không gán trong cấu hình |
| Optional + Computed | Có thể cấu hình giá trị; nếu bỏ qua, provider có thể tự xác định | Dùng khi trường vừa cho phép người dùng đặt vừa có thể được provider/API điền |

Các nhãn `Required`, `Optional` và `Computed` là đặc điểm schema của provider, không phải từ khóa mà người dùng tự thêm vào block HCL. Một trường cụ thể là required hay computed phụ thuộc loại resource, data source và phiên bản provider đang dùng. Cần đọc tài liệu đúng phiên bản trước khi viết cấu hình.

Ví dụ minh họa với `aws_instance`:

- `ami` và `instance_type` là các đối số cần cấu hình để xác định máy ảo.
- `id` và `arn` là các thuộc tính do AWS/provider trả về.
- `public_ip` có thể chỉ có giá trị sau khi máy ảo được tạo và có địa chỉ IP công khai.

Không nên suy luận rằng mọi trường có tên giống nhau giữa các provider đều có cùng trạng thái schema. Hãy kiểm tra tài liệu resource cụ thể.

## 3. Đối số Required: giá trị cấu hình bắt buộc

Một đối số Required phải được khai báo với giá trị tương thích kiểu. Giá trị có thể là hằng số, input variable, local value hoặc tham chiếu tới một resource khác.

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID dùng để tạo máy chủ"
}

variable "instance_type" {
  type        = string
  description = "Loại EC2 instance"
  default     = "t3.micro"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Trong ví dụ, `ami` nhận giá trị qua `var.ami_id`; người gọi module phải cung cấp biến này vì nó không có default. `instance_type` cũng được gán vào resource, nhưng module cung cấp default cho biến đầu vào nên người gọi có thể bỏ qua biến đó.

Đối số Required không nhất thiết phải có giá trị đã biết ngay tại thời điểm plan. Nếu giá trị phụ thuộc vào một resource sẽ được tạo, Terraform có thể đánh dấu giá trị là unknown trong plan và xác định sau apply. Điều kiện quan trọng là Terraform có thể suy ra dependency và provider chấp nhận giá trị đó ở giai đoạn thực thi tương ứng.

## 4. Đối số Optional: có thể bỏ qua hoặc đặt tường minh

Đối số Optional cho phép cấu hình lược bỏ một trường. Khi bỏ qua, provider có thể để API áp dụng mặc định, đọc giá trị hiện tại hoặc dùng hành vi riêng được mô tả trong tài liệu provider. Không phải mọi đối số Optional đều có một giá trị mặc định cố định.

Ví dụ, resource có thể cho phép bỏ qua tags:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Nếu muốn đặt tags rõ ràng, có thể cung cấp một map:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "web-server"
    Environment = "development"
    ManagedBy   = "Terraform"
  }
}
```

Khi cần phân biệt việc bỏ qua với việc đặt giá trị rỗng, hãy đọc tài liệu của provider. Với một số thuộc tính, bỏ qua và gán `[]`, `{}` hoặc `null` có thể dẫn tới hành vi khác nhau. Đặc biệt với các thuộc tính ảnh hưởng đến mạng, mã hóa, sao lưu hoặc quyền truy cập, nên đặt giá trị có chủ đích và xem plan trước khi apply.

## 5. Thuộc tính Computed: provider trả về, người dùng chỉ đọc

Thuộc tính Computed được provider xác định dựa trên dữ liệu từ API, kết quả tạo tài nguyên hoặc trạng thái hiện tại. Người dùng có thể tham chiếu thuộc tính này trong biểu thức, nhưng không được gán một giá trị tùy ý vào block resource.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

output "instance_arn" {
  value       = aws_instance.web.arn
  description = "ARN do AWS cấp cho EC2 instance"
}
```

`arn` là giá trị do provider trả về. Nếu cố viết `arn = "arn:aws:ec2:..."` trong block `aws_instance`, Terraform sẽ báo đối số không được hỗ trợ hoặc cấu hình không hợp lệ vì thuộc tính đó không phải đầu vào có thể cấu hình.

Thuộc tính Computed có thể chứa:

- Định danh do nền tảng cấp, như ID hoặc ARN.
- Địa chỉ mạng được gán sau khi tạo.
- Endpoint, hostname hoặc thông tin kết nối do dịch vụ trả về.
- Trạng thái hoặc metadata mà provider đọc từ API.

Các giá trị này thường được lưu trong state sau khi provider đọc hoặc tạo đối tượng. Cấu hình có thể dùng chúng để nối resource, ví dụ đưa subnet ID vào một resource khác hoặc công bố endpoint qua output.

## 6. Thuộc tính Optional và Computed

Một số trường vừa có thể được người dùng cấu hình, vừa có thể do provider xác định khi người dùng bỏ qua. Schema đánh dấu chúng là Optional và Computed. Trạng thái này thường dùng khi dịch vụ có thể tự chọn giá trị nhưng vẫn cho phép người dùng ghi đè.

Ví dụ tổng quát:

```hcl
resource "example_service" "app" {
  name = "catalog-api"
  # service_class có thể được provider hoặc dịch vụ xác định
  # nếu cấu hình không cung cấp giá trị.
}
```

`example_service` là tên resource minh họa, không phải resource của provider cụ thể. Nếu tài liệu provider xác nhận `service_class` là Optional và Computed, người dùng có thể bỏ qua để provider/API chọn giá trị, hoặc gán giá trị tường minh khi cần kiểm soát.

Không nên tự xem một thuộc tính Optional là Optional + Computed. Nếu schema chỉ đánh dấu Optional, giá trị khi bỏ qua có thể được xử lý khác với một trường mà provider chủ động tính toán. Tài liệu provider và kết quả plan là nguồn xác định hành vi thực tế.

## 7. Data source: đối số truy vấn và thuộc tính kết quả

Data source dùng block `data` để đọc thông tin từ một đối tượng hoặc dịch vụ có sẵn. Nó không tạo hay quản lý vòng đời đối tượng như resource. Schema data source cũng phân biệt các giá trị đầu vào cần cho truy vấn và các thuộc tính kết quả do provider trả về.

Ví dụ tìm một AMI phù hợp trên AWS:

```hcl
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
```

Trong data source:

- `most_recent`, `owners` và các điều kiện trong `filter` là dữ liệu đầu vào cho truy vấn.
- `data.aws_ami.ubuntu.id` là giá trị kết quả được provider trả về sau khi tìm thấy AMI phù hợp.
- Resource EC2 sử dụng ID do data source trả về làm đối số `ami`.

Đây là ví dụ về cách kết hợp dữ liệu được đọc với resource được quản lý. Người viết cấu hình chỉ định tiêu chí tìm kiếm; provider thực hiện truy vấn và cung cấp kết quả. Nếu có nhiều AMI khớp, `most_recent = true` yêu cầu chọn bản mới nhất theo cách provider định nghĩa.

## 8. Giá trị unknown trong execution plan

Khi Terraform chưa thể biết giá trị cho tới lúc provider thực hiện thao tác, plan hiển thị giá trị đó là `(known after apply)`. Đây là trạng thái unknown, khác với `null` hoặc một thuộc tính bị bỏ qua.

Ví dụ:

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

`aws_vpc.main.id` chỉ được AWS cấp sau khi VPC được tạo. Vì vậy, khi plan một lần tạo mới, giá trị `vpc_id` của subnet có thể hiện là `(known after apply)`. Terraform vẫn biết subnet phụ thuộc vào VPC nhờ tham chiếu trực tiếp, nên có thể sắp xếp thứ tự tạo đúng.

Các giá trị unknown thường xuất hiện khi:

- Resource mới chưa được tạo nên ID hoặc ARN chưa tồn tại.
- Thuộc tính phụ thuộc kết quả của một thao tác apply.
- Data source chỉ có thể đọc sau khi một resource phụ thuộc được tạo hoặc cập nhật.
- Provider chỉ xác định một trường khi truy vấn hoặc cập nhật đối tượng.

Không nên thay giá trị unknown bằng chuỗi rỗng hoặc giá trị giả chỉ để plan hiển thị đầy đủ. Hãy giữ tham chiếu dữ liệu để Terraform xây dựng dependency graph và nhận giá trị thực từ provider.

## 9. Thời điểm Terraform đọc data source

Terraform cố gắng đọc data source trong giai đoạn plan nếu mọi đối số truy vấn đã biết. Nếu một đối số phụ thuộc vào giá trị chỉ có sau apply, việc đọc có thể được trì hoãn tới giai đoạn apply; khi đó các thuộc tính kết quả cũng có thể unknown trong plan.

Ví dụ tổng quát:

```hcl
resource "example_network" "main" {
  name = "application-network"
}

data "example_network_details" "main" {
  network_id = example_network.main.id
}
```

Hai resource và data source trên là minh họa schema. Vì `network_id` phụ thuộc ID của network mới, Terraform có thể chưa đọc được data source trong plan. Sau khi network được tạo, provider mới có thể thực hiện truy vấn và trả về các thuộc tính kết quả.

Khi đọc plan, cần phân biệt data source đã được đọc và có kết quả ngay trong plan với data source được đánh dấu sẽ đọc trong apply. Nếu dữ liệu kết quả được dùng trong resource khác, giá trị unknown có thể lan truyền tới các đối số phụ thuộc; đó là hành vi bình thường khi dependency chưa hoàn thành.

Không nên thêm `depends_on` một cách máy móc cho mọi data source. Tham chiếu trực tiếp tới output của resource thường đủ để Terraform suy ra phụ thuộc. Chỉ dùng phụ thuộc tường minh khi có quan hệ thực tế mà biểu thức không thể thể hiện, và hiểu rằng điều đó có thể khiến data source bị đọc muộn hơn.

## 10. Quan sát schema và kiểm tra tài liệu provider

Khi chưa rõ một trường là đối số cấu hình hay thuộc tính computed, hãy tra tài liệu của đúng resource hoặc data source và đúng phiên bản provider. Tài liệu thường phân chia nội dung thành:

- **Argument Reference:** các đối số người dùng có thể hoặc phải cấu hình.
- **Attribute Reference:** các thuộc tính có thể đọc từ đối tượng sau khi provider truy vấn hoặc tạo tài nguyên.

Có thể xem schema provider mà Terraform đã cài bằng lệnh:

```bash
terraform providers schema -json
```

Lệnh này xuất schema dưới dạng JSON, gồm thông tin resource, data source và các thuộc tính tương ứng. Đây là đầu ra máy đọc được, hữu ích cho công cụ kiểm tra hoặc tra cứu tự động. Không nên suy luận quyền ghi chỉ từ tên thuộc tính; hãy xem các cờ schema và tài liệu provider.

Một quy trình kiểm tra một trường cụ thể:

1. Xác định trường thuộc resource hay data source.
2. Mở tài liệu của đúng provider và phiên bản đã khóa.
3. Tìm trường trong phần Argument Reference hoặc Attribute Reference.
4. Xác định trường là Required, Optional, Computed hay Optional + Computed.
5. Viết HCL phù hợp, chạy `terraform validate` và tạo plan để quan sát kết quả.

## 11. Ảnh hưởng tới state và tham chiếu giữa resource

Provider đọc và ghi các giá trị của đối tượng vào state. State giữ ánh xạ giữa địa chỉ Terraform và đối tượng thực tế, cùng các thuộc tính mà provider cần để tiếp tục quản lý. Các thuộc tính computed là một phần quan trọng của dữ liệu này.

Ví dụ resource có thể cung cấp subnet ID cho một resource khác:

```hcl
resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"
}

resource "aws_security_group" "app" {
  name   = "application-sg"
  vpc_id = aws_subnet.app.vpc_id
}
```

Trong trường hợp này, `aws_subnet.app.vpc_id` là thuộc tính có thể đọc từ resource subnet. Terraform nhận biết quan hệ phụ thuộc qua tham chiếu và dùng dữ liệu đã được provider ghi nhận trong state.

State có thể chứa thông tin nhạy cảm ngay cả khi một giá trị được đánh dấu `sensitive`. Vì vậy, cần bảo vệ backend, quyền truy cập, mã hóa và bản sao lưu state. Không chỉnh sửa state trực tiếp để thay đổi giá trị computed; nếu cần thay đổi hạ tầng, hãy sửa đối số cấu hình phù hợp và review plan.

## 12. Lỗi thường gặp khi nhầm đối số và thuộc tính computed

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Unsupported argument` | Gán một thuộc tính computed hoặc tên không tồn tại trong schema vào resource | Kiểm tra Argument Reference và xóa phép gán không được hỗ trợ |
| Thiếu required argument | Không cung cấp đối số mà schema yêu cầu | Cấp giá trị trực tiếp hoặc qua biến đầu vào |
| Giá trị hiện `(known after apply)` | Provider chỉ trả về giá trị sau khi tạo hoặc đọc đối tượng | Giữ tham chiếu và để Terraform xác định sau apply |
| Data source bị đọc trong apply | Đối số truy vấn phụ thuộc giá trị chưa biết tại plan | Kiểm tra dependency và chấp nhận việc đọc sau khi resource sẵn sàng |
| Plan đề xuất thay đổi ngoài dự kiến | Đặt tường minh một trường optional có hành vi mặc định khác, hoặc provider/API trả về giá trị khác | Đọc diff từng thuộc tính và tài liệu provider trước khi apply |
| Giá trị computed không cập nhật như mong đợi | Provider chưa refresh hoặc đối tượng ngoài Terraform đã thay đổi | Tạo plan/refresh theo quy trình và kiểm tra trạng thái thực tế |

Không dùng `ignore_changes` để che mọi khác biệt giữa cấu hình và thuộc tính do provider tính toán. Lifecycle rule này chỉ phù hợp khi có lý do vận hành cụ thể và đã xác định rõ thuộc tính nào được một hệ thống khác quản lý. Dùng sai có thể làm Terraform bỏ qua drift cần xử lý.

## 13. Ví dụ tổng hợp: truy vấn AMI và tạo EC2

Ví dụ dưới đây cho thấy rõ dữ liệu đầu vào của data source, giá trị computed của kết quả truy vấn và đối số cấu hình của resource:

```hcl
variable "instance_type" {
  type        = string
  description = "Loại EC2 instance"
  default     = "t3.micro"
}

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
  instance_type = var.instance_type

  tags = {
    Name = "web-server"
  }
}

output "selected_ami_id" {
  value       = data.aws_ami.ubuntu.id
  description = "AMI ID được data source tìm thấy"
}

output "created_instance_id" {
  value       = aws_instance.web.id
  description = "EC2 instance ID do AWS cấp sau khi tạo"
}
```

Luồng dữ liệu:

1. Data source nhận tiêu chí truy vấn `most_recent`, `owners` và `filter`.
2. Provider truy vấn AWS và trả về thuộc tính `id` của AMI phù hợp.
3. Resource EC2 nhận `data.aws_ami.ubuntu.id` làm đối số cấu hình `ami`.
4. AWS tạo máy ảo và provider trả về `aws_instance.web.id`.
5. Output công bố các giá trị được provider trả về để người dùng hoặc cấu hình khác tham chiếu.

Trong lần plan đầu tiên, data source thường có thể được đọc ngay vì các tiêu chí truy vấn đã biết. ID AMI sẽ xuất hiện trong plan nếu truy vấn hoàn tất. ID của EC2 mới thường chỉ biết sau apply. Người review cần phân biệt giá trị nào là đầu vào đã xác định và giá trị nào là kết quả do provider cấp.

## 14. Thực hành tốt

Khi làm việc với resource và data source, hãy:

1. Đọc schema và tài liệu provider trước khi thêm một trường vào HCL.
2. Cung cấp đầy đủ các đối số Required và chỉ đặt các trường Optional khi có chủ đích.
3. Tham chiếu thuộc tính Computed thay vì cố gán giá trị cho chúng.
4. Dùng data source để truy vấn đối tượng hoặc metadata cần thiết; dùng resource để quản lý vòng đời đối tượng.
5. Giữ tham chiếu trực tiếp giữa resource để Terraform xây dựng dependency graph.
6. Hiểu rằng unknown trong plan thường là kết quả bình thường của giá trị chỉ biết sau apply.
7. Review thay đổi trong plan và bảo vệ state vì state có thể chứa thuộc tính nhạy cảm.

Phân biệt đúng đối số cấu hình với thuộc tính do provider tính toán giúp HCL phản ánh đúng giao diện của provider. Người vận hành biết giá trị nào phải nhập, giá trị nào provider sẽ trả về và khi nào dữ liệu có thể được sử dụng. Điều này làm cho dependency graph, execution plan và state dễ hiểu hơn, đồng thời giảm lỗi do cố ghi vào thuộc tính chỉ đọc hoặc giả định dữ liệu đã có trước khi provider hoàn tất thao tác.
