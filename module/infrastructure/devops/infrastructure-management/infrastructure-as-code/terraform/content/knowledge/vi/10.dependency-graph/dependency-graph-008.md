# Sử dụng terraform graph để khảo sát quan hệ tài nguyên

Terraform xây dựng một đồ thị phụ thuộc để xác định thứ tự cần thiết khi đọc dữ liệu, tạo, cập nhật hoặc xóa tài nguyên. Đồ thị này được hình thành từ các tham chiếu trong biểu thức HCL, các quan hệ phụ thuộc được khai báo tường minh và những bước nội bộ mà Terraform cần thực hiện. Khi cấu hình có nhiều resource, data source và module, việc đọc từng block riêng lẻ có thể chưa đủ để thấy toàn bộ quan hệ.

Lệnh `terraform graph` xuất biểu diễn đồ thị dưới dạng DOT. Kết hợp với Graphviz, người vận hành có thể chuyển DOT thành hình ảnh để khảo sát quan hệ, tìm dependency ngoài dự kiến, hiểu thứ tự thao tác và hỗ trợ điều tra chu trình phụ thuộc. Bài học này tập trung vào cách tạo, đọc và sử dụng đồ thị trong quy trình review Terraform.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích dependency graph và vai trò của nó trong quá trình Terraform thực thi.
- Tạo biểu diễn DOT bằng `terraform graph` từ cấu hình hoặc plan đã lưu.
- Dùng Graphviz để chuyển DOT thành SVG hoặc định dạng hình ảnh khác.
- Nhận biết resource, data source, module, provider và các node nội bộ trong đồ thị.
- Đọc hướng cạnh để hiểu quan hệ phụ thuộc giữa các node.
- Phân biệt dependency ngầm từ tham chiếu với dependency tường minh qua `depends_on`.
- Dùng graph để tìm chu trình, dependency dư thừa và các quan hệ khó hiểu.
- Hiểu giới hạn của đồ thị và kết hợp nó với `terraform plan` khi review thay đổi.

## 2. Dependency graph trong Terraform

### 2.1. Đồ thị biểu diễn điều gì?

Dependency graph là cấu trúc có hướng gồm các node và cạnh. Node có thể đại diện cho resource, data source, module, provider hoặc một bước nội bộ trong quá trình Terraform xử lý cấu hình. Cạnh thể hiện rằng một node cần một node khác hoàn tất hoặc cung cấp dữ liệu trước khi nó có thể được xử lý.

Ví dụ, subnet cần VPC ID để được tạo. Khi cấu hình viết `vpc_id = aws_vpc.application.id`, Terraform suy ra subnet phụ thuộc vào VPC. Quan hệ đó được đưa vào đồ thị để Terraform biết phải xử lý VPC trước subnet khi tạo.

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.40.1.0/24"
}
```

Đồ thị giúp Terraform sắp xếp các thao tác theo dependency và thực hiện song song những node không phụ thuộc lẫn nhau, trong giới hạn concurrency và các quy tắc thực thi.

### 2.2. Đồ thị không chỉ gồm tài nguyên cloud

Khi xem graph, có thể thấy nhiều node không tương ứng trực tiếp với một đối tượng trên cloud. Terraform có thể đưa vào đồ thị các node như:

- Resource instance hoặc bước mở rộng resource có `count`/`for_each`.
- Data source được provider truy vấn.
- Provider configuration cần thiết để gọi API.
- Module expansion hoặc các node đại diện cho ranh giới module.
- Node gốc và node nội bộ phục vụ xử lý, kiểm tra hoặc điều phối.

Vì vậy, một sơ đồ `terraform graph` có thể phức tạp hơn sơ đồ kiến trúc hạ tầng. Nó mô tả cách Terraform xử lý cấu hình và quan hệ phụ thuộc mà Terraform nhận biết, không chỉ vẽ các máy chủ, mạng hoặc dịch vụ theo cách nhìn của kiến trúc sư.

### 2.3. Dependency ngầm và dependency tường minh

Terraform thường suy ra dependency ngầm từ biểu thức tham chiếu. Ví dụ `aws_subnet.application` tham chiếu `aws_vpc.application.id`, nên Terraform tự tạo quan hệ phụ thuộc.

Khi có dependency thực tế không thể hiện qua biểu thức, có thể khai báo `depends_on`. Ví dụ VPC và subnet ở trên đã thể hiện dependency ngầm: thuộc tính `vpc_id` tham chiếu ID của VPC. Nếu một thao tác thực sự phụ thuộc vào resource khác nhưng không có thuộc tính nào thể hiện quan hệ đó, `depends_on` có thể biểu đạt dependency ẩn. Không thêm dependency chỉ để “chắc chắn”; dependency dư thừa làm đồ thị khó đọc và có thể khiến Terraform trì hoãn một số thao tác.

## 3. Chuẩn bị trước khi tạo graph

Để đồ thị phản ánh đúng cấu hình cần khảo sát, hãy:

1. Chuyển vào đúng thư mục root module.
2. Kiểm tra phiên bản Terraform và xác nhận workspace/backend hoặc môi trường đang dùng.
3. Chạy `terraform init` nếu cấu hình chưa được khởi tạo.
4. Xác thực cấu hình và các provider/module cần thiết.
5. Nếu muốn khảo sát thay đổi cụ thể, tạo plan và lưu thành file.

Ví dụ:

```bash
terraform version
terraform init
terraform validate
terraform plan -out=tfplan
```

`terraform graph` cần chạy trong ngữ cảnh cấu hình Terraform phù hợp. Khi cấu hình có backend từ xa hoặc provider cần xác thực, bảo đảm danh tính hiện tại và quyền truy cập đúng môi trường. Việc tạo graph không thay thế bước review tài khoản, region hoặc nội dung plan.

## 4. Tạo DOT bằng `terraform graph`

### 4.1. Xuất graph mặc định

Lệnh cơ bản là:

```bash
terraform graph
```

Lệnh xuất nội dung theo ngôn ngữ DOT ra standard output. Để lưu lại thành file, chuyển hướng output:

```bash
terraform graph > dependency-graph.dot
```

File `.dot` là văn bản mô tả node, cạnh, nhãn và cách trình bày. Có thể mở bằng trình soạn thảo để kiểm tra hoặc chuyển sang Graphviz để render thành hình ảnh.

### 4.2. Chọn loại graph

Lệnh `terraform graph` hỗ trợ các loại đồ thị khác nhau thông qua `-type`. Loại mặc định là `plan`. Một số loại thường gặp:

| Loại | Mục đích khảo sát |
|---|---|
| `plan` | Đồ thị phục vụ lập kế hoạch thay đổi thông thường; đây là loại mặc định |
| `plan-destroy` | Đồ thị cho kế hoạch hủy tài nguyên |
| `apply` | Đồ thị thực thi apply |
| `validate` | Đồ thị phục vụ kiểm tra cấu hình |
| `refresh` | Đồ thị phục vụ refresh |
| `input` | Đồ thị liên quan đến việc xử lý input |

Ví dụ xuất graph cho plan và destroy:

```bash
terraform graph -type=plan > plan-graph.dot
terraform graph -type=plan-destroy > destroy-graph.dot
```

Các loại graph có thể khác nhau về node và cạnh vì chúng mô tả các giai đoạn xử lý khác nhau. Dùng `terraform graph -help` trên phiên bản CLI đang cài để xem các lựa chọn được hỗ trợ và cú pháp tương ứng.

### 4.3. Tạo graph từ plan đã lưu

Khi cần khảo sát đúng một plan đã được review, lưu plan trước:

```bash
terraform plan -out=tfplan
terraform graph -type=plan -plan=tfplan > reviewed-plan.dot
```

Tùy chọn `-plan` cho phép tạo graph từ plan đã lưu thay vì chỉ dựa vào cấu hình và trạng thái hiện tại khi chạy lệnh. Cần bảo vệ file plan vì nó có thể chứa dữ liệu nhạy cảm; file DOT được sinh ra cũng có thể tiết lộ tên tài nguyên, cấu trúc module và thông tin kiến trúc.

### 4.4. Hiển thị chu trình

Khi cần khảo sát chu trình dependency, dùng tùy chọn `-draw-cycles` để yêu cầu Terraform đánh dấu các cạnh thuộc chu trình trong DOT:

```bash
terraform graph -draw-cycles > graph-with-cycles.dot
```

Tùy chọn này giúp làm nổi bật quan hệ vòng tròn trong hình ảnh. Nó không sửa cấu hình, không loại bỏ chu trình và không khiến plan hợp lệ. Khi Terraform phát hiện dependency cycle, cần quay lại HCL để xác định và phá vòng phụ thuộc.

## 5. Render DOT bằng Graphviz

### 5.1. Cài và kiểm tra Graphviz

`terraform graph` chỉ xuất DOT; để tạo hình ảnh cần một công cụ hiểu định dạng này. Graphviz cung cấp chương trình dòng lệnh `dot` để render đồ thị.

Kiểm tra chương trình có sẵn:

```bash
dot -V
```

Nếu hệ thống không tìm thấy `dot`, cần cài Graphviz theo cách quản lý phần mềm của hệ điều hành hoặc môi trường phát triển. Sau khi cài, mở terminal mới nếu cần để PATH nhận được chương trình.

### 5.2. Xuất SVG

SVG phù hợp để phóng to, tìm node và đưa vào tài liệu kỹ thuật:

```bash
terraform graph -type=plan > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

### 5.3. Xuất PNG hoặc PDF

Có thể chọn định dạng khác bằng tham số `-T` của Graphviz:

```bash
dot -Tpng dependency-graph.dot -o dependency-graph.png
dot -Tpdf dependency-graph.dot -o dependency-graph.pdf
```

PNG phù hợp cho tài liệu hoặc công cụ chỉ hỗ trợ ảnh raster. PDF tiện cho tài liệu nhiều trang hoặc chia sẻ bản in. Với graph lớn, SVG thường dễ phóng to và xem chi tiết hơn.

### 5.4. Quy trình tổng quát

```mermaid
flowchart TD
  A[Chọn root module] --> B[Init và validate]
  B --> C[Tạo plan nếu cần khảo sát thay đổi]
  C --> D[terraform graph xuất DOT]
  D --> E[Graphviz dot render SVG]
  E --> F[Đọc node và cạnh]
  F --> G[Đối chiếu HCL và plan]
  G --> H[Điều chỉnh dependency nếu cần]
```

## 6. Cách đọc DOT và hình ảnh graph

### 6.1. Node và nhãn

Trong file DOT, mỗi node có định danh và có thể có nhãn hiển thị. Tên node có thể chứa tiền tố `[root]`, đường dẫn module hoặc ký hiệu nội bộ. Ví dụ minh họa:

```dot
digraph {
  "aws_subnet.application" -> "aws_vpc.application"
  "aws_vpc.application" -> "provider.aws"
}
```

Đây là DOT rút gọn để giải thích cách đọc. Graph do Terraform sinh thực tế có thể chứa tên node đầy đủ, thuộc tính hiển thị, subgraph và các node nội bộ bổ sung.

Các loại node thường nhận diện được qua địa chỉ:

| Dạng node | Cách nhận biết | Ý nghĩa |
|---|---|---|
| Resource | `aws_vpc.application` | Resource trong module hiện tại |
| Data source | `data.aws_vpc.shared` | Dữ liệu được provider truy vấn |
| Child module | Có tiền tố `module.<name>` | Thành phần cấu hình ở module con |
| Provider | `provider["registry.../aws"]` hoặc nhãn tương tự | Cấu hình provider được sử dụng |
| Node nội bộ | Có thể chứa `(expand)`, `(close)`, `root` hoặc metadata | Bước điều phối của Terraform |

Không nên mặc định mọi node là tài nguyên được tạo trên cloud. Hãy đọc địa chỉ và ngữ cảnh của node trước khi diễn giải nó.

### 6.2. Hướng cạnh

Trong graph của Terraform, cạnh thường được vẽ từ node phụ thuộc đến node mà nó cần. Ví dụ:

```dot
"aws_subnet.application" -> "aws_vpc.application"
```

Có nghĩa subnet phụ thuộc vào VPC. Khi tạo, VPC cần được xử lý trước subnet. Khi hủy, thứ tự phụ thuộc được đảo ngược để đối tượng phụ thuộc được gỡ trước đối tượng nền tảng.

Khi đọc một graph lớn, hãy lần theo cạnh từ resource đang quan tâm để xác định nó cần những node nào. Sau đó lần ngược từ các node nền tảng để xem những resource nào phụ thuộc vào chúng.

### 6.3. Cạnh không phải lúc nào cũng là quan hệ trực tiếp giữa hai dịch vụ

Một cạnh có thể nối resource với provider, module boundary hoặc node mở rộng nội bộ. Đó là quan hệ trong mô hình thực thi Terraform, không nhất thiết là kết nối mạng hoặc lời gọi API trực tiếp giữa hai dịch vụ.

Ví dụ, resource phụ thuộc vào provider configuration để Terraform biết dùng plugin và thông tin xác thực nào. Cạnh đó không có nghĩa resource cloud “kết nối” với provider như một dịch vụ runtime.

## 7. Khảo sát dependency ngầm

Dependency ngầm xuất hiện khi biểu thức tham chiếu thuộc tính của một node khác. Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
}
```

Graph thể hiện cả subnet và route table đều phụ thuộc vào VPC. Hai nhóm resource này không nhất thiết phụ thuộc lẫn nhau, nên Terraform có thể xử lý chúng song song khi các điều kiện khác cho phép.

Khi một resource có nhiều thuộc tính tham chiếu, graph giúp nhìn thấy các dependency đã được suy ra mà không cần đọc từng biểu thức riêng lẻ. Đây là cách hữu ích để kiểm tra xem HCL có thể hiện đúng các quan hệ cần thiết hay không.

## 8. Khảo sát dependency tường minh qua `depends_on`

Có trường hợp hai resource có thứ tự cần thiết nhưng không có tham chiếu dữ liệu trực tiếp. Khi đó `depends_on` có thể thêm cạnh vào graph:

```hcl
resource "aws_iam_role" "application" {
  name = "application-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_policy" "application" {
  name = "application-read-artifacts"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = "arn:aws:s3:::application-artifacts/*"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application.arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.micro"
  iam_instance_profile = aws_iam_instance_profile.application.name

  # Instance cần được tạo sau khi policy đã gắn vào role.
  depends_on = [aws_iam_role_policy_attachment.application]
}
```

Trong ví dụ, instance tham chiếu instance profile nên Terraform tự suy ra dependency với profile và role. Tuy nhiên, instance không tham chiếu trực tiếp resource gắn policy vào role. `depends_on` biểu đạt yêu cầu ẩn: policy cần được gắn trước khi instance khởi động để workload có quyền cần thiết. Trong hệ thống thật, IAM có thể cần thời gian lan truyền; dependency graph chỉ kiểm soát thứ tự thao tác Terraform, không bảo đảm dịch vụ bên ngoài đã đồng bộ tức thì.

Khi graph có nhiều cạnh tường minh, hãy kiểm tra xem chúng có biểu đạt dependency ẩn thật sự hay chỉ được thêm để khắc phục một giả định sai về thứ tự. Tham chiếu dữ liệu cụ thể thường cho graph chính xác và dễ bảo trì hơn.

## 9. Dùng graph để tìm dependency cycle

### 9.1. Chu trình là gì?

Chu trình xảy ra khi một node phụ thuộc vào node khác theo một chuỗi quan hệ rồi quay trở lại chính node ban đầu. Ví dụ về mặt logic: A cần B hoàn tất, B cần C hoàn tất và C lại cần A. Terraform không thể tìm thứ tự hợp lệ để xử lý các node đó.

Chu trình thường xuất phát từ:

- Hai resource tham chiếu lẫn nhau qua thuộc tính.
- Các khối `depends_on` tạo quan hệ hai chiều.
- Module A phụ thuộc module B trong khi module B lại phụ thuộc module A.
- Cấu trúc module hoặc resource được chia ranh giới chưa hợp lý.

### 9.2. Hiển thị cạnh chu trình

Xuất graph với `-draw-cycles` rồi render:

```bash
terraform graph -draw-cycles > cycles.dot
dot -Tsvg cycles.dot -o cycles.svg
```

Quan sát các cạnh được đánh dấu để tìm nhóm node tham gia vòng phụ thuộc. Kết quả giúp thu hẹp phạm vi điều tra, nhưng vẫn cần đọc lại biểu thức HCL và các `depends_on` của những node liên quan.

### 9.3. Cách phá chu trình

Khi đã xác định vòng phụ thuộc, hãy xem lại ranh giới dữ liệu và trách nhiệm của từng resource:

1. Xác định thuộc tính nào thực sự cần được tạo trước.
2. Kiểm tra liệu một resource có thể nhận input độc lập thay vì tham chiếu ngược resource kia không.
3. Tách phần cấu hình chung thành một resource hoặc module nền tảng có thể được tạo trước.
4. Thay dependency hai chiều bằng quan hệ một chiều có ý nghĩa.
5. Nếu cần, tách một resource thành các resource con theo mô hình provider hỗ trợ.
6. Chạy lại `terraform validate` và `terraform plan` để xác nhận chu trình đã được loại bỏ.

Không xóa `depends_on` một cách máy móc để làm graph hết vòng. Cần giữ lại các quan hệ thực sự cần thiết để Terraform không chạy sai thứ tự.

## 10. Khảo sát module và ranh giới cấu hình

Khi dự án dùng nhiều child module, graph có thể cho thấy các quan hệ đi qua module. Ví dụ:

```hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = var.vpc_cidr
}

module "application" {
  source     = "./modules/application"
  subnet_ids = module.network.private_subnet_ids
}

module "monitoring" {
  source       = "./modules/monitoring"
  service_name = module.application.service_name
}
```

Các tham chiếu output tạo quan hệ giữa module application với network và giữa monitoring với application. Graph giúp nhìn ra luồng phụ thuộc giữa các phần cấu hình, từ đó đánh giá module nào đang trở thành điểm nền tảng cho nhiều thành phần.

Nếu một module có quá nhiều dependency vào các module khác, hãy kiểm tra xem giao diện input/output có quá rộng hay các trách nhiệm đã bị trộn lẫn không. Có thể cần tách module nền tảng, giới hạn output hoặc truyền dữ liệu qua một giao diện rõ ràng hơn.

Không nên dùng graph như công cụ duy nhất để quyết định ranh giới module. Kết hợp nó với mục đích module, quyền sở hữu state, vòng đời triển khai và nhu cầu tái sử dụng.

## 11. Dùng graph trong review plan và điều tra sự cố

### 11.1. Graph và plan trả lời hai câu hỏi khác nhau

`terraform plan` cho biết những thay đổi cụ thể Terraform dự định thực hiện: tạo, cập nhật, thay thế hoặc xóa resource. `terraform graph` cho thấy quan hệ phụ thuộc và cấu trúc xử lý Terraform sử dụng để tổ chức các thao tác.

| Công cụ | Câu hỏi chính |
|---|---|
| `terraform plan` | Terraform dự định thay đổi điều gì? |
| `terraform graph` | Các bước và tài nguyên liên hệ, phụ thuộc vào nhau như thế nào? |
| Graphviz | Làm thế nào để xem đồ thị DOT dưới dạng hình ảnh? |

Graph không thay thế plan và không tự xác nhận thay đổi an toàn. Một graph hợp lệ vẫn có thể đi cùng một plan xóa nhầm database hoặc thay thế một resource quan trọng. Luôn review plan để đánh giá hành động thực tế.

### 11.2. Dùng graph để giải thích thứ tự thực thi

Khi một resource chỉ có thể được tạo sau một resource khác, graph giúp giải thích vì sao Terraform sắp xếp thứ tự đó. Điều này hữu ích khi điều tra lỗi tạo tài nguyên do dependency bị thiếu hoặc khi cần hiểu tại sao một data source chỉ được đọc trong apply.

Ví dụ, nếu data source phụ thuộc vào ID chỉ có sau khi resource được tạo, Terraform có thể trì hoãn truy vấn data source. Graph và plan cùng giúp xác định node nào làm kết quả chưa biết ở giai đoạn plan.

### 11.3. Dùng graph để review thay đổi cấu trúc

Khi tách resource sang module mới, đổi output hoặc thay đổi `depends_on`, tạo graph trước và sau thay đổi để so sánh cấu trúc dependency. Hãy chú ý:

- Node nào mới xuất hiện hoặc biến mất?
- Cạnh dependency nào được thêm hoặc loại bỏ?
- Có module nào trở thành phụ thuộc của nhiều thành phần hơn không?
- Có cạnh tường minh nào làm giảm khả năng thực hiện song song không?
- Có chu trình hoặc quan hệ khó giải thích nào xuất hiện không?

Đồ thị trước/sau chỉ hỗ trợ review cấu trúc. Vẫn cần xem diff HCL và plan để xác định thay đổi có tác động đến state hoặc hạ tầng thực tế.

## 12. Graph lớn và cách trình bày

### 12.1. Bắt đầu từ một câu hỏi cụ thể

Graph của module lớn có thể có hàng trăm hoặc hàng nghìn node. Thay vì cố đọc toàn bộ sơ đồ cùng lúc, hãy bắt đầu từ một câu hỏi:

- Resource này phụ thuộc vào những gì?
- Data source nào cung cấp dữ liệu cho module này?
- Vì sao một nhóm resource bị trì hoãn đến apply?
- Module nào là dependency nền tảng của workload?
- Chu trình nằm giữa những node nào?

Chọn loại graph phù hợp, sau đó phóng to vùng liên quan trong SVG hoặc đọc file DOT để tìm địa chỉ node. Nếu cần trích lọc graph để trình bày, giữ lại các cạnh liên quan và ghi rõ đây là hình đã lọc, không phải toàn bộ đồ thị Terraform.

### 12.2. Lưu artifact có kiểm soát

Có thể lưu DOT và SVG làm artifact phục vụ review hoặc tài liệu kiến trúc. Nên đặt tên theo module, môi trường, loại graph và thời điểm hoặc revision để tránh nhầm các bản:

```text
artifacts/
  dependency-graph-plan.dot
  dependency-graph-plan.svg
  dependency-graph-destroy.svg
```

Graph có thể tiết lộ tên resource, module, account alias, cấu trúc môi trường và quan hệ nội bộ. Trước khi chia sẻ ra ngoài nhóm, kiểm tra nội dung và giới hạn quyền truy cập. Không đưa file plan hoặc graph chứa metadata nhạy cảm lên nơi công khai.

### 12.3. Tạo graph trong CI khi có ích

Pipeline có thể tạo DOT hoặc SVG trong bước kiểm tra để reviewer xem dependency sau một thay đổi lớn. Tuy nhiên, không nhất thiết phải tạo ảnh ở mọi lần chạy: graph lớn có thể khó đọc và artifact có thể gây nhiễu nếu không có mục tiêu review cụ thể.

Với thay đổi module hoặc dependency quan trọng, pipeline có thể:

1. Khởi tạo cấu hình bằng phiên bản provider đã khóa.
2. Validate và tạo plan theo môi trường được chọn.
3. Sinh DOT từ cấu hình hoặc saved plan.
4. Render SVG và đính kèm vào artifact nội bộ có kiểm soát.
5. Yêu cầu reviewer đối chiếu graph với HCL và plan.

Không dùng ảnh graph làm cổng phê duyệt duy nhất. Các thay đổi resource vẫn phải được đánh giá bằng plan và chính sách triển khai của môi trường.

## 13. Các lỗi thường gặp khi dùng terraform graph

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Chạy graph từ sai thư mục | Terraform đọc root module khác với cấu hình cần khảo sát | Chuyển vào đúng thư mục và xác minh workspace/backend |
| Không render được DOT | Graphviz chưa được cài hoặc `dot` không có trong PATH | Kiểm tra `dot -V` và cài Graphviz |
| Nghĩ mọi node là resource cloud | Graph có provider và node nội bộ | Nhận diện loại node qua địa chỉ và nhãn |
| Đọc sai hướng cạnh | Hiểu cạnh như thứ tự tạo thay vì quan hệ phụ thuộc | Đọc cạnh từ node phụ thuộc đến node nó cần |
| Dùng graph thay cho plan | Graph không trình bày đầy đủ thay đổi thực tế theo dạng review plan | Dùng plan để đánh giá create/update/replace/destroy |
| Thêm `depends_on` quá nhiều | Muốn ép thứ tự dù biểu thức đã thể hiện dependency | Ưu tiên tham chiếu trực tiếp và chỉ thêm dependency ẩn thực sự |
| Cố sửa cycle bằng cách xóa cạnh tùy tiện | Chưa hiểu nguyên nhân quan hệ vòng | Xem lại input/output và ranh giới resource/module |
| Graph quá lớn khó đọc | Cấu hình có nhiều resource và node nội bộ | Chọn graph type, câu hỏi và vùng cần khảo sát |
| Chia sẻ graph không kiểm tra | DOT/SVG có thể tiết lộ cấu trúc hạ tầng | Kiểm tra metadata và giới hạn quyền truy cập |

## 14. Quy trình thực hành

Có thể luyện tập trong một root module sandbox:

| Chặng | Thực hành | Kết quả cần quan sát |
|---|---|---|
| 1. Tạo dependency ngầm | Tạo VPC, subnet và route table có tham chiếu VPC ID | Graph thể hiện các resource phụ thuộc vào VPC |
| 2. Xuất DOT | Chạy `terraform graph -type=plan` và lưu file | Nhận được file DOT không rỗng |
| 3. Render SVG | Dùng `dot -Tsvg` chuyển DOT thành ảnh | Có thể phóng to và đọc nhãn node/cạnh |
| 4. Thử module | Nối module application với output của module network | Graph cho thấy dependency qua module |
| 5. Thử dependency tường minh | Thêm một `depends_on` cần thiết trong sandbox | Quan sát cạnh bổ sung và đánh giá tính hợp lý |
| 6. Khảo sát destroy | Xuất graph `plan-destroy` | Nhận ra hướng phụ thuộc ảnh hưởng đến thứ tự hủy |
| 7. Thử chu trình | Tạo dependency vòng có chủ đích trong bản thử nghiệm riêng | Graph với `-draw-cycles` làm nổi bật chu trình; plan báo lỗi |
| 8. So sánh trước/sau | Thay đổi một tham chiếu hoặc module boundary | Nhận biết node/cạnh thay đổi và đối chiếu plan |

Không apply cấu hình cố ý tạo chu trình. Dùng môi trường sandbox, lưu bản sao cấu hình hợp lệ và hoàn nguyên bài tập sau khi quan sát lỗi.

## 15. Checklist review dependency graph

- [ ] Đã chạy graph từ đúng root module và môi trường.
- [ ] Đã xác định loại graph đang xem (`plan`, `plan-destroy`, `apply` hoặc loại phù hợp khác).
- [ ] Đã dùng đúng plan đã lưu nếu cần khảo sát một plan cụ thể.
- [ ] Đã phân biệt resource, data source, module, provider và node nội bộ.
- [ ] Đã đọc cạnh theo quan hệ node phụ thuộc đến node mà nó cần.
- [ ] Các dependency ngầm được thể hiện qua tham chiếu rõ ràng.
- [ ] `depends_on` chỉ xuất hiện khi có dependency ẩn thực sự.
- [ ] Không có chu trình dependency chưa được giải quyết.
- [ ] Các module có ranh giới và hướng phụ thuộc dễ giải thích.
- [ ] Đã đối chiếu graph với HCL và `terraform plan`.
- [ ] Đã kiểm tra metadata trước khi chia sẻ DOT/SVG.
- [ ] Graph được lưu kèm thông tin môi trường/revision nếu dùng làm artifact review.

## 16. Câu hỏi tự đánh giá

1. Dependency graph biểu diễn điều gì trong Terraform?
2. Vì sao graph có thể chứa node không tương ứng với resource cloud?
3. `terraform graph` xuất ra định dạng gì và công cụ nào thường dùng để render?
4. Cạnh `aws_subnet.application -> aws_vpc.application` biểu thị quan hệ nào?
5. Khi nào Terraform suy ra dependency ngầm từ biểu thức?
6. Khi nào nên dùng `depends_on` và vì sao không nên lạm dụng?
7. `-draw-cycles` giúp ích gì và không giải quyết điều gì?
8. Graph khác `terraform plan` ở mục đích nào?
9. Vì sao một graph hợp lệ không chứng minh plan an toàn?
10. Khi graph quá lớn, làm thế nào để khảo sát một quan hệ cụ thể?

Người học sẵn sàng sử dụng `terraform graph` trong công việc khi có thể tạo DOT từ đúng cấu hình, render và đọc được quan hệ node/cạnh, phát hiện dependency khó hiểu hoặc chu trình, rồi đối chiếu kết quả với HCL và plan trước khi đưa ra quyết định thay đổi.
