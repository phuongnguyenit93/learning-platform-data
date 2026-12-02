# Phụ thuộc ngầm qua tham chiếu và phụ thuộc khai báo tường minh

Khi mô tả hạ tầng bằng Terraform, các tài nguyên thường cần được tạo hoặc cập nhật theo một thứ tự nhất định. Máy chủ ứng dụng cần mạng con và nhóm bảo mật trước khi khởi tạo; một instance profile cần IAM role; ứng dụng có thể cần chính sách quyền đã được gắn vào role trước khi chạy script khởi động.

Terraform xây dựng đồ thị phụ thuộc để xác định thứ tự thực hiện các thao tác. Phần lớn quan hệ được suy ra tự động từ tham chiếu thuộc tính trong cấu hình. Khi một quan hệ tồn tại về mặt hành vi nhưng không thể hiện qua tham chiếu dữ liệu, người viết có thể khai báo rõ bằng `depends_on`.

Hiểu sự khác nhau giữa phụ thuộc ngầm và phụ thuộc tường minh giúp cấu hình ngắn gọn, đúng thứ tự, dễ review và tránh các lỗi như tài nguyên được tạo quá sớm hoặc đồ thị có chu trình.

## 1. Đồ thị phụ thuộc trong Terraform

Một cấu hình IaC có thể khai báo nhiều tài nguyên độc lập và tài nguyên có quan hệ với nhau. Terraform biểu diễn các quan hệ đó thành đồ thị có hướng. Mỗi nút đại diện cho một tài nguyên hoặc một bước cần thực hiện; cạnh biểu thị một nút phải được xử lý trước nút khác.

Ví dụ, một máy chủ web cần có mạng con và security group. Terraform phải tạo các thành phần mạng trước khi tạo máy chủ sử dụng chúng. Nếu hai tài nguyên không có quan hệ phụ thuộc, Terraform có thể thực hiện chúng song song.

Đồ thị phụ thuộc giúp Terraform:

- Xác định thứ tự tạo và cập nhật tài nguyên.
- Tìm những thao tác có thể chạy đồng thời.
- Xác định thứ tự hủy tài nguyên theo chiều ngược lại để tránh xóa một thành phần khi thành phần khác vẫn cần nó.
- Tính toán kế hoạch thay đổi dựa trên các quan hệ giữa tài nguyên.
- Phát hiện chu trình phụ thuộc khiến không thể xác định thứ tự hợp lệ.

Đối với một cạnh A → B, có thể hiểu A là điều kiện tiên quyết của B: Terraform phải xử lý A trước khi xử lý B trong thao tác tạo hoặc cập nhật có liên quan.

## 2. Phụ thuộc ngầm qua tham chiếu thuộc tính

Phụ thuộc ngầm (implicit dependency) xuất hiện khi cấu hình của một tài nguyên tham chiếu đến thuộc tính của tài nguyên khác. Terraform nhìn thấy tham chiếu và tự tạo quan hệ thứ tự trong đồ thị.

Ví dụ:

```hcl
resource "aws_security_group" "web" {
  name        = "orders-web"
  description = "Allow HTTPS to the orders web tier"
  vpc_id      = aws_vpc.main.id
}

resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.web.id]
}
```

Trong ví dụ:

- Security group tham chiếu `aws_vpc.main.id`, vì vậy VPC phải sẵn sàng trước khi tạo security group.
- Instance tham chiếu `aws_subnet.app.id`, vì vậy subnet phải sẵn sàng trước khi tạo instance.
- Instance tham chiếu `aws_security_group.web.id`, vì vậy security group phải sẵn sàng trước khi tạo instance.

Terraform có thể suy ra các quan hệ này mà không cần người viết thêm `depends_on`.

Một đồ thị đơn giản tương ứng:

```mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SG["aws_security_group.web"]
    VPC --> SUBNET["aws_subnet.app"]
    SG --> EC2["aws_instance.web"]
    SUBNET --> EC2
```

Tham chiếu thuộc tính vừa cung cấp dữ liệu cần thiết, vừa biểu đạt quan hệ phụ thuộc. Đây là cách nên ưu tiên khi tài nguyên sau thực sự cần một giá trị từ tài nguyên trước.

### 2.1. Tham chiếu qua biến và output của module

Phụ thuộc ngầm cũng có thể đi qua output của module. Ví dụ module mạng xuất subnet ID và module ứng dụng nhận giá trị đó làm đầu vào:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_id
}
```

Biểu thức `module.network.private_subnet_id` tạo quan hệ phụ thuộc từ module mạng đến module ứng dụng. Terraform biết module ứng dụng cần output do module mạng cung cấp.

Điều này giúp cấu trúc module thể hiện luồng dữ liệu rõ ràng. Khi một module cần đầu ra của module khác, hãy truyền output trực tiếp thay vì chỉ cố định thứ tự bằng `depends_on`.

## 3. Phụ thuộc tường minh bằng depends_on

Có những quan hệ phụ thuộc không được biểu diễn bằng giá trị tham chiếu. Một tài nguyên có thể cần một thao tác khác hoàn tất trước vì lý do hành vi hoặc vận hành, dù nó không cần đọc thuộc tính đầu ra của tài nguyên đó.

Trong trường hợp này, Terraform cung cấp meta-argument `depends_on` để khai báo phụ thuộc tường minh (explicit dependency).

Cú pháp cơ bản:

```hcl
resource "some_resource" "later" {
  # Các thuộc tính của tài nguyên

  depends_on = [
    some_resource.prerequisite
  ]
}
```

`depends_on` cho Terraform biết tài nguyên hiện tại phụ thuộc vào tài nguyên được liệt kê. Terraform sẽ sắp xếp thao tác theo quan hệ đó, dù trong cấu hình không có tham chiếu thuộc tính trực tiếp giữa hai tài nguyên.

Dùng `depends_on` khi:

- Có quan hệ điều kiện tiên quyết về hành vi nhưng không có giá trị đầu ra phù hợp để tham chiếu.
- Một tài nguyên cần chờ thao tác cấu hình hoặc gắn quyền ở tài nguyên khác hoàn tất.
- Một module chỉ có thể hoạt động đúng sau khi một module khác hoàn thành một nhóm thao tác không được biểu diễn bằng output.
- Tài liệu của provider hoặc dịch vụ yêu cầu thứ tự rõ ràng cho một trường hợp cụ thể.

Không nên dùng `depends_on` chỉ để “cho chắc” khi một tham chiếu thuộc tính đã thể hiện đủ quan hệ. Phụ thuộc quá rộng có thể làm kế hoạch bảo thủ hơn, khiến Terraform phải chờ nhiều thao tác không cần thiết và làm tăng số thuộc tính chưa xác định tại thời điểm plan.

## 4. Ví dụ: máy chủ cần IAM policy được gắn trước khi khởi động

Giả sử dịch vụ đơn hàng chạy trên EC2. Máy chủ cần một IAM role và instance profile để nhận danh tính AWS. Ngoài ra, script khởi động của máy chủ cần đọc một số object từ S3 ngay khi instance bắt đầu chạy.

Các tài nguyên liên quan gồm:

- IAM role cho EC2.
- Instance profile chứa role.
- Policy attachment gắn quyền đọc S3 vào role.
- EC2 instance sử dụng instance profile và chạy script khởi động.

Có các tham chiếu dữ liệu rõ ràng:

- Instance profile tham chiếu IAM role.
- Policy attachment tham chiếu IAM role.
- EC2 instance tham chiếu instance profile.

Tuy nhiên, EC2 instance không tham chiếu trực tiếp đến resource policy attachment. Nếu chỉ dựa vào các tham chiếu hiện có, Terraform biết instance profile cần role, nhưng không biết việc gắn policy cũng phải hoàn tất trước khi tạo máy chủ.

Ví dụ:

```hcl
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "app" {
  name               = "orders-app-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_instance_profile" "app" {
  name = "orders-app-profile"
  role = aws_iam_role.app.name
}

resource "aws_iam_role_policy_attachment" "app_s3_read" {
  role       = aws_iam_role.app.name
  policy_arn = var.s3_read_policy_arn
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name
  user_data            = file("${path.module}/bootstrap.sh")

  depends_on = [
    aws_iam_role_policy_attachment.app_s3_read
  ]
}
```

Trong ví dụ, `var.s3_read_policy_arn`, `var.ami_id` và `var.instance_type` được cung cấp từ cấu hình môi trường. Role và policy attachment là các thành phần riêng, nên EC2 không có tham chiếu dữ liệu trực tiếp đến attachment. `depends_on` bổ sung quan hệ thứ tự cần thiết: thao tác gắn policy phải hoàn tất trước khi Terraform tạo EC2 instance.

Đồ thị tương ứng:

```mermaid
flowchart TD
    ROLE["aws_iam_role.app"]
    PROFILE["aws_iam_instance_profile.app"]
    ATTACH["aws_iam_role_policy_attachment.app_s3_read"]
    EC2["aws_instance.app"]
    ROLE --> PROFILE
    ROLE --> ATTACH
    PROFILE --> EC2
    ATTACH -. "depends_on tường minh" .-> EC2
```

Nếu bỏ `depends_on`, Terraform vẫn có thể tạo instance profile và policy attachment song song sau khi role sẵn sàng. Instance có thể được tạo ngay sau khi profile sẵn sàng, trong khi thao tác gắn policy vẫn đang chạy. Điều này có thể khiến script khởi động chạy trước khi quyền đã được gắn.

`depends_on` đảm bảo thứ tự các thao tác Terraform theo đồ thị. Nó không bảo đảm mọi dịch vụ bên ngoài đã truyền bá thay đổi quyền tức thời. AWS IAM có thể có độ trễ nhất quán; ứng dụng khởi động vẫn nên có retry phù hợp khi gọi dịch vụ phụ thuộc.

## 5. So sánh phụ thuộc ngầm và phụ thuộc tường minh

| Tiêu chí | Phụ thuộc ngầm | Phụ thuộc tường minh |
|---|---|---|
| Cách khai báo | Tham chiếu thuộc tính hoặc output | Meta-argument `depends_on` |
| Terraform suy ra | Từ luồng dữ liệu trong cấu hình | Từ danh sách tài nguyên/module được chỉ định |
| Truyền giá trị | Có, biểu thức tham chiếu cung cấp giá trị | Không, chỉ khai báo thứ tự |
| Khả năng đọc | Thường thể hiện rõ tài nguyên cần dữ liệu nào | Cần đọc mô tả để hiểu lý do phụ thuộc |
| Khi nên dùng | Có quan hệ dữ liệu thực sự | Có quan hệ hành vi không thể biểu diễn bằng tham chiếu |
| Rủi ro khi lạm dụng | Thường thấp nếu tham chiếu đúng thuộc tính | Có thể tạo ràng buộc rộng, giảm khả năng chạy song song và làm plan ít chính xác hơn |

Một nguyên tắc hữu ích là: nếu tài nguyên B cần giá trị do tài nguyên A tạo ra, hãy tham chiếu giá trị đó. Nếu B chỉ cần A hoàn tất một hành động mà không cần dữ liệu đầu ra, hãy cân nhắc `depends_on` và ghi rõ lý do.

## 6. Ảnh hưởng đến thứ tự tạo, cập nhật và hủy

Terraform sử dụng đồ thị để điều phối các thao tác:

- **Tạo:** xử lý điều kiện tiên quyết trước tài nguyên phụ thuộc.
- **Cập nhật:** xem xét quan hệ phụ thuộc để xác định thứ tự phù hợp với kế hoạch.
- **Thay thế:** nếu một tài nguyên cần thay thế, Terraform có thể phải phối hợp việc tạo mới và xóa cũ với các tài nguyên liên quan.
- **Hủy:** thông thường xử lý tài nguyên phụ thuộc trước, rồi mới hủy tài nguyên mà chúng cần.

Các nút không có quan hệ phụ thuộc có thể được xử lý song song, trong giới hạn song song do Terraform cấu hình. Vì vậy, đồ thị không chỉ quyết định thứ tự mà còn ảnh hưởng đến thời gian triển khai.

Không nên dựa vào thứ tự dòng trong file HCL. Việc một resource block xuất hiện trước một block khác trong file không có nghĩa Terraform sẽ luôn xử lý nó trước. Thứ tự được quyết định bởi các quan hệ trong đồ thị.

## 7. Phụ thuộc vòng và cách xử lý

Đồ thị phụ thuộc cần có thứ tự hợp lệ. Nếu A phụ thuộc B và B lại phụ thuộc A, Terraform gặp chu trình (dependency cycle) và không thể xác định nút nào phải chạy trước.

Ví dụ khái niệm:

```mermaid
flowchart LR
    A["Tài nguyên A"] --> B["Tài nguyên B"]
    B --> A
```

Một chu trình có thể xuất hiện khi:

- Hai tài nguyên tham chiếu lẫn nhau qua thuộc tính đầu ra.
- Hai module nhận output của nhau.
- `depends_on` được thêm theo hai chiều.
- Thiết kế tài nguyên ghép hai bước khởi tạo vốn cần được tách rời.

Cách xử lý nên bắt đầu từ thiết kế:

1. Xác định chính xác các nút và cạnh tạo thành chu trình.
2. Kiểm tra liệu một tham chiếu có thể được thay bằng một giá trị đầu vào độc lập hoặc một data source phù hợp hay không.
3. Tách tài nguyên hoặc module thành các giai đoạn có trách nhiệm rõ ràng.
4. Chỉ giữ các quan hệ phụ thuộc thực sự cần thiết.
5. Chạy lại plan để xác nhận đồ thị không còn chu trình và thay đổi dự kiến vẫn đúng.

Không thể giải quyết chu trình bằng cách thêm một `depends_on` khác theo hướng ngược lại. Điều đó chỉ tạo thêm cạnh và giữ nguyên hoặc làm nặng hơn vấn đề.

## 8. Cách thiết kế phụ thuộc dễ hiểu và dễ bảo trì

Đồ thị tốt phản ánh quan hệ thật của hệ thống. Khi thiết kế module và resource, nhóm nên:

- Dùng tham chiếu thuộc tính thay vì ghi cứng ID hoặc tên tài nguyên do một resource khác tạo ra.
- Dùng output của module để truyền dữ liệu cần thiết giữa các module.
- Chỉ khai báo `depends_on` khi tồn tại quan hệ hành vi không thể thể hiện bằng tham chiếu dữ liệu.
- Ghi chú ngắn gọn lý do của phụ thuộc tường minh, đặc biệt khi lý do liên quan đến thứ tự khởi tạo hoặc quyền.
- Tránh phụ thuộc vào toàn bộ module nếu chỉ cần chờ một tài nguyên cụ thể; phụ thuộc quá rộng làm giảm khả năng thực thi song song.
- Tránh dùng `depends_on` để thay thế việc thiết kế interface đầu vào/đầu ra rõ ràng.
- Kiểm tra plan khi thay đổi resource, module hoặc provider vì thay đổi nhỏ có thể ảnh hưởng đến đồ thị.

Ví dụ, nếu một module ứng dụng cần subnet ID, hãy truyền `module.network.private_subnet_id`. Không nên khai báo module ứng dụng phụ thuộc toàn bộ module mạng chỉ để cố định thứ tự nếu output đã tạo được quan hệ dữ liệu cần thiết.

## 9. Đọc và kiểm tra đồ thị phụ thuộc

Terraform cung cấp lệnh `terraform graph` để xuất biểu diễn đồ thị ở định dạng DOT. Có thể dùng lệnh này để kiểm tra các quan hệ và tìm cạnh phụ thuộc không mong đợi:

```bash
terraform init
terraform validate
terraform graph
```

Kết quả DOT có thể được chuyển sang công cụ hỗ trợ Graphviz để hiển thị trực quan. Đồ thị thực tế có thể chứa nhiều nút nội bộ phục vụ đọc dữ liệu, provider, biến và thao tác thay thế; không phải mỗi nút đều tương ứng trực tiếp với một resource block.

Khi review, tập trung vào các câu hỏi:

- Tài nguyên nào cần được tạo trước?
- Quan hệ nào được suy ra từ tham chiếu dữ liệu?
- Có phụ thuộc tường minh nào không giải thích được lý do?
- Có hai tài nguyên nào phụ thuộc lẫn nhau tạo thành chu trình?
- Có nhiều cạnh không cần thiết khiến các tài nguyên độc lập phải chờ nhau không?
- Khi hủy hoặc thay thế, thứ tự có thể ảnh hưởng đến dữ liệu hay dịch vụ đang chạy không?

Trong pipeline CI/CD, có thể lưu kết quả plan và đồ thị như bằng chứng review khi thay đổi có độ phức tạp cao. Không nhất thiết phải trực quan hóa toàn bộ đồ thị cho mọi thay đổi nhỏ; mục tiêu là giúp người review hiểu những quan hệ có ảnh hưởng đến thứ tự và tác động triển khai.

## Kết luận

Terraform suy ra phụ thuộc ngầm khi một tài nguyên tham chiếu thuộc tính hoặc output của tài nguyên khác. Cách này vừa truyền dữ liệu vừa thể hiện quan hệ thứ tự, nên là lựa chọn ưu tiên khi có luồng dữ liệu thực sự. Khi tồn tại phụ thuộc về hành vi nhưng không có tham chiếu dữ liệu để thể hiện, `depends_on` cho phép khai báo thứ tự tường minh. Dùng đúng hai cơ chế giúp đồ thị phản ánh chính xác yêu cầu, tận dụng thực thi song song và tránh lỗi do tài nguyên được tạo trước điều kiện tiên quyết. Nhóm cần review các cạnh phụ thuộc, phát hiện chu trình và kiểm tra plan trước khi áp dụng thay đổi.
