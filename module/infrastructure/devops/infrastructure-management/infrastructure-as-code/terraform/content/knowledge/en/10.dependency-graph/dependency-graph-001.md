# Hiểu đồ thị phụ thuộc và lý do thứ tự viết tệp không quyết định thứ tự tạo

## 1. Vì sao Terraform cần đồ thị phụ thuộc?

Một hệ thống hạ tầng thường gồm nhiều tài nguyên có quan hệ với nhau. Máy ảo cần một subnet; subnet cần một mạng ảo; một dịch vụ có thể cần role và policy trước khi khởi động; bản ghi DNS cần địa chỉ của load balancer. Nếu tạo tài nguyên theo thứ tự không phù hợp, thao tác có thể thất bại vì tài nguyên nền tảng chưa tồn tại hoặc thông tin cần thiết chưa sẵn sàng.

Terraform giải quyết vấn đề này bằng **đồ thị phụ thuộc** (dependency graph). Đồ thị biểu diễn các tài nguyên và quan hệ thứ tự giữa chúng. Từ những quan hệ đó, Terraform xác định thao tác nào phải hoàn thành trước, thao tác nào có thể chạy song song và thứ tự phù hợp khi hủy tài nguyên.

Đồ thị phụ thuộc cũng giải thích vì sao thứ tự viết các khối `resource`, thứ tự đặt tên tệp `.tf` hoặc vị trí của một khối trong tệp không quyết định thứ tự tạo hạ tầng. Terraform đọc các tệp cấu hình trong cùng một thư mục root module như một cấu hình thống nhất, sau đó suy ra quan hệ phụ thuộc từ tham chiếu và các khai báo phụ thuộc.

## 2. Đồ thị phụ thuộc là gì?

Đồ thị là tập hợp các **nút** (node) và **cạnh** (edge). Trong ngữ cảnh Terraform, nút thường đại diện cho resource instance, data source, module hoặc một bước xử lý cần thiết trong quá trình lập kế hoạch và thực thi. Cạnh thể hiện một quan hệ phụ thuộc: một thao tác cần chờ một thao tác khác hoàn tất.

Ví dụ một ứng dụng cần mạng, subnet và máy ảo:

```mermaid
flowchart TD
  VPC[aws_vpc.main]
  SUBNET[aws_subnet.app]
  INSTANCE[aws_instance.web]
  VPC -->|phải tạo trước| SUBNET
  SUBNET -->|phải tạo trước| INSTANCE
```

Trong sơ đồ, mạng ảo phải sẵn sàng trước khi tạo subnet; subnet phải sẵn sàng trước khi tạo máy ảo. Terraform có thể thực hiện theo thứ tự đó mà không cần người viết cấu hình sắp xếp các khối resource theo đúng trình tự trong tệp.

Một đồ thị có thể có nhiều nhánh độc lập. Nếu hai subnet cùng phụ thuộc vào một VPC nhưng không phụ thuộc lẫn nhau, Terraform có thể tạo chúng song song sau khi VPC sẵn sàng. Đồ thị giúp Terraform vừa bảo đảm thứ tự cần thiết vừa tận dụng khả năng thực hiện đồng thời.

## 3. Terraform đọc cấu hình như một đơn vị

Các tệp `.tf` trong cùng một thư mục làm việc được ghép thành một root module. Ví dụ:

```text
terraform/
  versions.tf
  providers.tf
  variables.tf
  network.tf
  compute.tf
  outputs.tf
```

Các tệp trên thường được chia theo mục đích để con người dễ tìm và bảo trì. Terraform không coi `network.tf` là phải chạy trước `compute.tf` chỉ vì tên tệp hoặc vị trí của chúng. Các khai báo trong cùng thư mục được đánh giá như một cấu hình chung.

Có thể viết resource máy ảo trong `compute.tf` trước khi khai báo VPC trong `network.tf`; nếu máy ảo tham chiếu subnet và subnet tham chiếu VPC, Terraform vẫn xây dựng được thứ tự cần thiết. Tương tự, đổi tên `network.tf` thành `01-network.tf` không tạo ra một cơ chế điều phối mới.

Tách tệp là quy ước tổ chức mã nguồn. Đồ thị phụ thuộc mới là cơ chế xác định thứ tự thao tác. Nên đặt tên tệp và chia nhóm theo chức năng để người đọc hiểu cấu hình, nhưng không dựa vào thứ tự từ điển của tên tệp để điều khiển triển khai.

## 4. Phụ thuộc ngầm định qua tham chiếu

Phần lớn quan hệ phụ thuộc được Terraform suy ra tự động từ tham chiếu giữa các giá trị. Đây là **phụ thuộc ngầm định** (implicit dependency).

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = aws_subnet.app.id
}
```

Các biểu thức `aws_vpc.main.id` và `aws_subnet.app.id` tạo ra quan hệ phụ thuộc. Terraform biết subnet cần ID của VPC nên phải đợi VPC được tạo; máy ảo cần ID subnet nên phải đợi subnet sẵn sàng.

Tham chiếu cũng truyền giá trị giữa resource. Khi resource A sử dụng thuộc tính của resource B, Terraform vừa có dữ liệu cần thiết cho cấu hình A vừa biết A phụ thuộc vào B. Vì vậy, nên ưu tiên tham chiếu trực tiếp tới thuộc tính cần dùng thay vì tự đoán ID hoặc ghi cứng một giá trị có thể thay đổi.

Phụ thuộc ngầm định thường là cách thể hiện tốt nhất vì nó gắn quan hệ thứ tự với chính dữ liệu mà resource cần. Khi thay đổi cấu hình, Terraform có thể cập nhật đồ thị dựa trên các tham chiếu mới.

## 5. Phụ thuộc tường minh bằng `depends_on`

Không phải mọi quan hệ thứ tự đều thể hiện qua một giá trị được tham chiếu. Đôi khi resource cần chờ một thao tác khác hoàn tất vì lý do vận hành hoặc tác dụng phụ, dù cấu hình không sử dụng đầu ra của thao tác đó. Khi ấy có thể dùng meta-argument `depends_on` để khai báo **phụ thuộc tường minh** (explicit dependency).

Ví dụ, một máy ảo dùng instance profile để nhận quyền truy cập S3. Cấu hình máy ảo tham chiếu instance profile, nhưng có thể cần bảo đảm policy đã được gắn vào role trước khi workload khởi động:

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

resource "aws_iam_role_policy_attachment" "app_read" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess"
}

resource "aws_iam_instance_profile" "app" {
  name = "app-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [aws_iam_role_policy_attachment.app_read]
}
```

Resource máy ảo tham chiếu instance profile nên đã có phụ thuộc ngầm định tới profile và role. `depends_on` bổ sung yêu cầu máy ảo phải chờ thao tác gắn policy hoàn tất. Quan hệ này thể hiện một điều kiện sẵn sàng mà tham chiếu dữ liệu thông thường chưa mô tả.

`depends_on` có thể được dùng trong resource, data source và module block theo quy tắc của Terraform. Giá trị phải là tham chiếu tĩnh đến resource hoặc module cần chờ, không phải một chuỗi tên tùy ý.

### 5.1. Dùng depends_on vừa đủ

Không nên thêm `depends_on` cho mọi resource. Nếu một tham chiếu đã thể hiện quan hệ dữ liệu, Terraform đã suy ra phụ thuộc cần thiết. Khai báo trùng lặp làm cấu hình dài hơn mà không tăng độ chính xác.

Phụ thuộc tường minh quá rộng có thể khiến Terraform phải lập kế hoạch thận trọng hơn, trì hoãn việc đọc data source đến apply hoặc làm nhiều giá trị chỉ xác định được sau khi apply. Điều đó khiến plan có nhiều giá trị `known after apply` và giảm khả năng chạy song song.

Chỉ dùng `depends_on` khi có một quan hệ thực sự cần bảo đảm nhưng không thể thể hiện tự nhiên qua tham chiếu giá trị. Nên đặt ghi chú ngắn giải thích lý do nếu quan hệ đó không hiển nhiên với người đọc.

## 6. Terraform thực hiện các thao tác theo đồ thị

Khi chạy `terraform plan` hoặc `terraform apply`, Terraform xây dựng đồ thị phù hợp với thao tác đang thực hiện. Các bước cần thiết phải tuân theo quan hệ phụ thuộc. Nếu một nút có nhiều phụ thuộc, các phụ thuộc đó phải sẵn sàng trước khi Terraform thực hiện nút đó.

Ví dụ, một VPC có thể có hai subnet độc lập:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.2.0/24"
}
```

Sơ đồ quan hệ:

```mermaid
flowchart TD
  VPC[VPC]
  PUB[Public subnet]
  PRIV[Private subnet]
  VPC --> PUB
  VPC --> PRIV
```

Terraform phải tạo VPC trước. Sau đó, hai subnet không phụ thuộc lẫn nhau nên có thể được xử lý đồng thời. Terraform điều phối mức độ song song theo giới hạn thực thi và các phụ thuộc trong đồ thị.

Tùy chọn `-parallelism` của lệnh plan/apply có thể giới hạn số thao tác đồng thời, ví dụ `terraform apply -parallelism=1`. Giá trị nhỏ hơn làm giảm mức song song nhưng không thay đổi quan hệ phụ thuộc và không cho phép bỏ qua thứ tự bắt buộc. Tăng mức song song cũng không giúp hai thao tác chạy đồng thời nếu một thao tác cần kết quả của thao tác kia.

## 7. Thứ tự tạo và thứ tự hủy là ngược nhau

Nếu resource A phụ thuộc resource B, Terraform cần tạo B trước A. Khi hủy, Terraform thường phải hủy A trước B để không xóa tài nguyên nền tảng trong khi tài nguyên phụ thuộc vẫn còn.

Ví dụ:

```mermaid
flowchart TD
  subgraph Create[Thứ tự tạo]
    V1[VPC] --> S1[Subnet] --> I1[Instance]
  end
  subgraph Destroy[Thứ tự hủy]
    I2[Instance] --> S2[Subnet] --> V2[VPC]
  end
```

Đồ thị phụ thuộc cho phép Terraform xác định cả hai chiều dựa trên cùng một quan hệ. Người vận hành không cần viết riêng một quy trình xóa theo thứ tự ngược cho từng resource.

Một số thuộc tính `lifecycle` có thể thay đổi cách Terraform xử lý vòng đời. Ví dụ `create_before_destroy = true` yêu cầu Terraform tạo đối tượng thay thế trước khi xóa đối tượng cũ khi có thể. Điều này có thể giúp giảm gián đoạn nhưng cũng có thể không thực hiện được nếu nền tảng yêu cầu tên duy nhất hoặc tài nguyên không thể cùng tồn tại. Hãy đọc plan để hiểu thứ tự thực tế và tác động của thay đổi.

## 8. Phụ thuộc giữa module

Module cũng có thể tạo ra quan hệ phụ thuộc. Cách phổ biến nhất là module gọi truyền output của module nền tảng vào input của module ứng dụng:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_id = module.network.private_subnet_id
}
```

Tham chiếu `module.network.private_subnet_id` tạo quan hệ phụ thuộc giữa hai module. Terraform biết module application cần giá trị từ module network và phải chờ module network tạo ra giá trị đó.

Nếu module ứng dụng cần chờ một thao tác trong module mạng nhưng không có output nào thể hiện quan hệ đó, có thể khai báo `depends_on` trên module block:

```hcl
module "application" {
  source = "./modules/application"

  depends_on = [module.network]
}
```

Khai báo này làm module application phụ thuộc vào module network ở cấp module. Vì phạm vi phụ thuộc rộng, Terraform có thể phải chờ nhiều thao tác trong module mạng hơn mức tối thiểu cần thiết. Nếu có thể, nên truyền output cụ thể để mô tả quan hệ dữ liệu rõ ràng.

## 9. Data source cũng tham gia vào đồ thị

Data source không tạo tài nguyên được quản lý như resource, nhưng thời điểm đọc dữ liệu của nó vẫn có thể phụ thuộc vào đồ thị. Nếu các đối số truy vấn đã biết trong lúc plan, Terraform thường có thể đọc data source ngay khi lập kế hoạch. Nếu đối số phụ thuộc vào một resource chưa được tạo hoặc một thao tác được khai báo trong `depends_on`, việc đọc có thể được trì hoãn đến apply.

Ví dụ:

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
  instance_type = "t3.small"
}
```

Resource máy ảo cần ID AMI do data source cung cấp. Terraform phải có kết quả truy vấn trước khi tạo máy ảo. Nếu data source được đọc trong plan, giá trị AMI có thể xuất hiện ngay trong kế hoạch; nếu việc đọc bị trì hoãn, một số giá trị có thể chỉ được biết sau apply.

## 10. Chu trình phụ thuộc và lỗi cycle

Một đồ thị phụ thuộc hợp lệ phải cho phép Terraform xác định thứ tự thao tác. Nếu A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A, ta có một chu trình (cycle). Không có nút nào trong chu trình có thể được thực hiện trước các nút còn lại.

Ví dụ khái niệm:

```mermaid
flowchart LR
  A[Resource A] --> B[Resource B]
  B --> C[Resource C]
  C --> A
```

Terraform sẽ báo lỗi chu trình phụ thuộc vì không thể tìm thứ tự thực thi hợp lệ. Nguyên nhân thường gặp gồm:

- Hai resource tham chiếu lẫn nhau qua các thuộc tính.
- Dùng `depends_on` theo hai chiều hoặc tạo chuỗi phụ thuộc khép kín.
- Module A cần output của module B trong khi module B lại cần output của module A.
- Thiết kế tài nguyên gộp hai giai đoạn tạo thành một vòng tham chiếu.

Để xử lý cycle:

1. Đọc thông báo lỗi để xác định các resource hoặc module tham gia chu trình.
2. Xác định giá trị nào thực sự cần có trước và giá trị nào chỉ cần sau khi tạo.
3. Loại bỏ `depends_on` không cần thiết hoặc thay phụ thuộc tường minh bằng tham chiếu cụ thể.
4. Tách cấu hình thành các bước hoặc module có ranh giới rõ nếu hai tài nguyên cần thông tin của nhau ở các giai đoạn khác nhau.
5. Chạy lại `terraform plan` để xác nhận đồ thị đã không còn chu trình.

Không nên cố khắc phục cycle bằng cách tùy tiện xóa tham chiếu hoặc bỏ dependency cần thiết. Cần hiểu quan hệ thực tế của dịch vụ để tránh triển khai một tài nguyên trước khi điều kiện vận hành của nó sẵn sàng.

## 11. Xem đồ thị bằng `terraform graph`

Terraform có lệnh `terraform graph` để xuất đồ thị dưới định dạng DOT, một định dạng văn bản có thể được Graphviz đọc để vẽ sơ đồ.

```bash
terraform init
terraform graph
```

Đầu ra là các khai báo nút và cạnh. Có thể lưu vào tệp rồi dùng Graphviz để chuyển thành hình:

```bash
terraform graph -type=plan > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

Lệnh `terraform graph -type=plan` tạo đồ thị phục vụ kế hoạch. Tùy phiên bản Terraform và loại đồ thị được hỗ trợ, lệnh có thể nhận các giá trị `-type` khác nhau; dùng `terraform graph -help` để xem các loại có sẵn trong CLI đang cài.

Đồ thị đầy đủ có thể chứa nhiều nút kỹ thuật như provider configuration, module expansion và các bước xử lý nội bộ. Khi đọc, hãy tập trung vào các resource liên quan đến thay đổi đang xem, sau đó lần theo các cạnh phụ thuộc của chúng. Không phải mọi nút đều là một tài nguyên có thể nhìn thấy trong bảng điều khiển cloud.

Nếu chưa cài Graphviz, vẫn có thể đọc đầu ra DOT dưới dạng văn bản hoặc dùng một công cụ hiển thị DOT phù hợp. Việc xuất đồ thị không thay đổi state và không triển khai tài nguyên.

## 12. Vì sao không nên điều khiển thứ tự bằng cách sắp xếp tệp?

Sắp xếp resource theo thứ tự dự định tạo có thể giúp người đọc hiểu cấu hình, nhưng không phải cơ chế bảo đảm thứ tự. Ví dụ, đặt VPC ở đầu `main.tf` và máy ảo ở cuối không tạo ra một quan hệ phụ thuộc nếu cấu hình không có tham chiếu hoặc `depends_on` tương ứng.

Ngược lại, khi quan hệ phụ thuộc đã được khai báo, Terraform vẫn thực hiện đúng thứ tự dù resource phụ thuộc được viết trước trong tệp hoặc nằm trong một tệp khác. Điều này cho phép nhóm chia cấu hình theo trách nhiệm mà không phải sắp xếp toàn bộ tệp theo chuỗi tạo tài nguyên.

Hãy mô tả quan hệ bằng dữ liệu: gán `vpc_id = aws_vpc.main.id`, `subnet_id = aws_subnet.app.id`, hoặc tham chiếu output của module nền tảng. Chỉ dùng `depends_on` khi quan hệ không thể được biểu diễn qua giá trị. Cách này làm cho đồ thị phản ánh đúng kiến trúc thay vì phụ thuộc vào một quy ước đặt tên hoặc thứ tự dòng.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Resource được tạo sai thứ tự mong đợi | Không có tham chiếu hoặc phụ thuộc tường minh thể hiện quan hệ cần thiết | Thêm tham chiếu dữ liệu hoặc `depends_on` có chủ đích |
| Đổi tên tệp nhưng thứ tự triển khai không đổi | Tên tệp không điều khiển dependency graph | Kiểm tra các tham chiếu và quan hệ thực tế giữa resource |
| Terraform báo dependency cycle | Có chu trình tham chiếu hoặc `depends_on` | Lần theo các nút trong lỗi, tách chu trình và chạy plan lại |
| Nhiều thao tác không chạy song song | Chúng có quan hệ phụ thuộc hoặc bị ràng buộc bởi mức parallelism | Kiểm tra graph và tùy chọn `-parallelism` |
| Data source chỉ được đọc khi apply | Đầu vào truy vấn chưa biết trong plan hoặc bị trì hoãn bởi dependency | Kiểm tra các tham chiếu và `depends_on` làm trì hoãn việc đọc |
| Module bị chờ quá nhiều thao tác | Dùng `depends_on` ở cấp module quá rộng | Ưu tiên truyền output cụ thể để thể hiện phụ thuộc chính xác |
| Xóa resource nền tảng khi resource con vẫn còn | Quan hệ phụ thuộc không được mô tả đúng | Bổ sung tham chiếu hoặc phụ thuộc phù hợp và kiểm tra kế hoạch destroy |

Không dùng `-target` như một cách thông thường để ép thứ tự. Tùy chọn này giới hạn phạm vi thao tác và có thể bỏ qua một phần cấu hình cần được đánh giá cùng nhau. Chỉ sử dụng trong tình huống phục hồi đặc biệt khi hiểu rõ tác động, sau đó chạy plan đầy đủ để đồng bộ lại trạng thái.

## 14. Quy trình thực hành kiểm tra dependency graph

Có thể thực hành với ba resource: VPC, hai subnet và một máy ảo. Hãy đặt các khối trong các tệp khác nhau hoặc đảo thứ tự khai báo để quan sát Terraform vẫn dựa vào quan hệ tham chiếu.

```hcl
# compute.tf - máy ảo được viết trước subnet và VPC
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = aws_subnet.public.id
}
```

```hcl
# network.tf - mạng và subnet được khai báo ở tệp khác
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
```

Thực hiện:

1. Chạy `terraform fmt` để định dạng cấu hình.
2. Chạy `terraform init` để khởi tạo provider và module.
3. Chạy `terraform validate` để kiểm tra cấu hình.
4. Chạy `terraform plan` và quan sát các thao tác dự kiến.
5. Chạy `terraform graph -type=plan > dependency-graph.dot` để xuất đồ thị.
6. Mở DOT hoặc chuyển sang SVG bằng Graphviz để lần theo quan hệ VPC, subnet và máy ảo.
7. Thử đảo vị trí các khối hoặc đổi tên hai tệp rồi chạy plan lại; quan hệ phụ thuộc vẫn xuất phát từ tham chiếu.
8. Thử thêm một `depends_on` có lý do rõ ràng, sau đó so sánh đồ thị và kết quả plan.

Ví dụ này chỉ cần lập kế hoạch và xem đồ thị; không bắt buộc apply tài nguyên thật để quan sát thứ tự. Nếu triển khai trên tài khoản cloud, cần kiểm tra chi phí và quyền trước khi apply, rồi dọn tài nguyên theo quy trình của môi trường thực hành.

## 15. Kết luận

Terraform xây dựng dependency graph từ tham chiếu dữ liệu và các khai báo phụ thuộc. Đồ thị cho biết resource nào cần được tạo trước, thao tác nào có thể chạy song song, thứ tự hủy và các chu trình khiến Terraform không thể xác định cách thực thi.

Các tệp `.tf` trong cùng thư mục được xử lý như một cấu hình thống nhất; thứ tự khai báo hoặc tên tệp không quyết định thứ tự tạo. Hãy thể hiện quan hệ bằng tham chiếu trực tiếp, chỉ dùng `depends_on` cho những phụ thuộc không thể suy ra từ dữ liệu và dùng `terraform graph` để quan sát khi cần. Cấu hình có quan hệ phụ thuộc rõ ràng giúp Terraform triển khai nhất quán và giúp người vận hành hiểu được thứ tự thay đổi hạ tầng.
