# Phân biệt vòng đời tài nguyên với phụ thuộc thực thi

## 1. Hai câu hỏi khác nhau khi Terraform quản lý hạ tầng

Khi triển khai hạ tầng bằng Terraform, người vận hành cần trả lời hai câu hỏi:

- **Vòng đời tài nguyên:** một đối tượng được tạo, cập nhật, thay thế hoặc xóa theo quy tắc nào?
- **Phụ thuộc thực thi:** Terraform phải thực hiện các thao tác đó theo thứ tự nào giữa những đối tượng có quan hệ với nhau?

Hai khái niệm có liên quan nhưng không đồng nhất. Vòng đời mô tả cách Terraform xử lý một resource khi cấu hình hoặc trạng thái thay đổi. Đồ thị phụ thuộc xác định thứ tự thao tác giữa các resource, data source và module để các giá trị cần thiết có sẵn đúng lúc.

Ví dụ, một máy ảo có thể cần được tạo mới trước khi máy cũ bị xóa để giảm thời gian gián đoạn. Đây là quyết định về vòng đời, thường được cấu hình bằng `lifecycle.create_before_destroy`. Đồng thời, máy ảo cần subnet và security group tồn tại trước khi tạo. Đây là quan hệ phụ thuộc thực thi được Terraform suy ra từ tham chiếu thuộc tính.

Nếu nhầm hai khái niệm, cấu hình có thể có thứ tự tạo đúng nhưng vẫn thay thế tài nguyên theo cách gây gián đoạn; hoặc có lifecycle rule phù hợp nhưng thiếu dependency cần thiết giữa các resource.

## 2. Vòng đời của một resource trong Terraform

Một resource Terraform đại diện cho một đối tượng mà provider có thể tạo, đọc, cập nhật hoặc xóa trên nền tảng đích. Trong các lần chạy, Terraform đối chiếu cấu hình mong muốn với state và thông tin provider đọc được để xác định hành động cần thực hiện.

Các hành động phổ biến gồm:

| Hành động | Ý nghĩa |
|---|---|
| Create | Tạo đối tượng mới khi resource chưa có trong state hoặc cần được tạo |
| Read | Đọc trạng thái đối tượng từ provider để làm mới thông tin |
| Update | Cập nhật đối tượng hiện có nếu provider hỗ trợ thay đổi tại chỗ |
| Delete | Xóa đối tượng khi cấu hình không còn yêu cầu hoặc khi cần thay thế |
| Replace | Xóa và tạo lại đối tượng khi một thay đổi không thể áp dụng tại chỗ hoặc lifecycle yêu cầu thay thế |

Không phải mọi thay đổi argument đều dẫn đến cùng một hành động. Hành vi phụ thuộc vào schema và cách triển khai của provider. Một thuộc tính có thể được cập nhật tại chỗ; thuộc tính khác có thể buộc provider thay thế resource.

Ví dụ, khi thay đổi kích thước máy ảo, provider có thể hỗ trợ cập nhật tại chỗ. Nhưng khi đổi một thuộc tính chỉ được xác định lúc tạo tài nguyên, provider có thể yêu cầu thay thế máy ảo. Terraform thể hiện điều này trong kế hoạch bằng hành động update hoặc replace.

Có thể xem lifecycle là tập quy tắc ảnh hưởng đến cách Terraform xử lý resource trong những tình huống đó.

## 3. Phụ thuộc thực thi và dependency graph

Dependency graph là đồ thị có hướng mà Terraform xây dựng từ cấu hình. Các tham chiếu thuộc tính thường tạo implicit dependency. Nếu resource B dùng giá trị từ resource A, Terraform biết cần xử lý A trước khi có thể thực hiện B.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.110.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.110.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.app.id
}
```

Các tham chiếu tạo chuỗi phụ thuộc:

```mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.app"]
    SUBNET --> EC2["aws_instance.app"]
```

Terraform cần VPC trước subnet, rồi cần subnet trước máy ảo. Mối quan hệ này được suy ra từ các expression `aws_vpc.main.id` và `aws_subnet.app.id`.

Đồ thị phụ thuộc giúp Terraform:

- Sắp xếp thao tác tạo và cập nhật theo quan hệ dữ liệu.
- Xác định thứ tự xóa ngược với thứ tự tạo khi các resource phụ thuộc nhau.
- Thực hiện song song những thao tác độc lập.
- Phát hiện vòng phụ thuộc khiến không thể xác định thứ tự hợp lệ.

Dependency graph trả lời câu hỏi “thao tác nào phải chờ thao tác nào?”. Nó không tự quyết định mọi resource phải được tạo mới hay cập nhật tại chỗ; quyết định đó còn phụ thuộc vào khác biệt cấu hình, state, provider và lifecycle rules.

## 4. So sánh lifecycle và dependency

| Khía cạnh | Vòng đời tài nguyên | Phụ thuộc thực thi |
|---|---|---|
| Phạm vi | Hành vi của một resource khi thay đổi hoặc bị xóa | Quan hệ thứ tự giữa các resource hoặc module |
| Câu hỏi chính | Tạo, cập nhật, thay thế hay xóa như thế nào? | Thành phần nào phải được xử lý trước? |
| Cơ chế thường gặp | Block `lifecycle` | Tham chiếu thuộc tính và `depends_on` |
| Ví dụ | `create_before_destroy`, `prevent_destroy`, `ignore_changes` | Resource subnet tham chiếu VPC ID |
| Ảnh hưởng đến plan | Thay đổi hành động hoặc điều kiện cho phép hành động | Thay đổi thứ tự và khả năng song song |
| Ví dụ lỗi | Thay thế tài nguyên gây gián đoạn hoặc bị chặn | Tài nguyên được tạo khi dependency chưa sẵn sàng |

Hai cơ chế có thể phối hợp. Ví dụ, máy ảo cần subnet trước khi tạo (dependency), và khi phải thay thế máy ảo, nhóm muốn tạo máy mới trước khi xóa máy cũ (lifecycle). Cả hai yêu cầu đều có thể xuất hiện trong cùng một cấu hình.

## 5. Block lifecycle điều khiển hành vi resource

Terraform cung cấp meta-argument `lifecycle` bên trong resource để điều chỉnh cách xử lý vòng đời. Một số quy tắc phổ biến:

- `create_before_destroy`: tạo resource thay thế trước khi xóa resource cũ.
- `prevent_destroy`: từ chối kế hoạch xóa resource khi quy tắc này vẫn được khai báo.
- `ignore_changes`: bỏ qua thay đổi của các thuộc tính được chỉ định khi lập kế hoạch cập nhật.
- `replace_triggered_by`: yêu cầu thay thế resource khi resource hoặc thuộc tính được tham chiếu có hành động thay đổi phù hợp.
- `precondition` và `postcondition`: kiểm tra điều kiện trước hoặc sau thao tác resource.

Ví dụ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  lifecycle {
    create_before_destroy = true
    prevent_destroy       = true

    ignore_changes = [
      tags["ManagedByExternalTool"]
    ]
  }
}
```

Trong ví dụ:

- Tham chiếu `aws_subnet.app.id` tạo dependency để subnet được xử lý trước máy ảo.
- `create_before_destroy` thay đổi thứ tự khi máy ảo cần thay thế.
- `prevent_destroy` chặn thao tác xóa khi resource vẫn còn trong cấu hình với quy tắc này.
- `ignore_changes` bỏ qua khác biệt của tag được chỉ định trong quá trình lập kế hoạch cập nhật.

Như vậy, một resource có thể vừa tham gia dependency graph vừa có lifecycle rules riêng. Hai cơ chế giải quyết hai khía cạnh khác nhau của cùng một quy trình triển khai.

## 6. create_before_destroy: thứ tự khi thay thế

Theo hành vi mặc định, khi một resource cần thay thế, Terraform thường xóa đối tượng cũ rồi tạo đối tượng mới. Với `create_before_destroy = true`, Terraform cố gắng tạo đối tượng thay thế trước, sau đó mới xóa đối tượng cũ.

Ví dụ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Nếu thay đổi một thuộc tính buộc phải thay thế máy ảo, quy trình khái niệm là:

```mermaid
flowchart TD
    A["Bắt đầu thay thế"] --> B["Tạo máy ảo mới"]
    B --> C{"Tạo mới thành công?"}
    C -- Có --> D["Xóa máy ảo cũ"]
    C -- Không --> E["Giữ máy ảo cũ"]
    D --> F["Hoàn tất"]
```

Cách này có thể giảm thời gian gián đoạn vì đối tượng cũ vẫn tồn tại trong lúc đối tượng mới được tạo. Tuy nhiên, nó chỉ hữu ích nếu nền tảng cho phép hai đối tượng cùng tồn tại trong giai đoạn chuyển tiếp.

Cần xem xét các giới hạn:

- Tên tài nguyên có thể phải duy nhất, khiến không thể tạo bản mới khi bản cũ vẫn tồn tại.
- Hạn mức tài khoản có thể không đủ để chạy đồng thời hai đối tượng.
- Địa chỉ IP, DNS, volume hoặc các liên kết bên ngoài có thể cần bước chuyển đổi riêng.
- Ứng dụng có thể cần health check hoặc cơ chế chuyển traffic trước khi xóa bản cũ.
- Chi phí có thể tăng tạm thời vì hai tài nguyên cùng tồn tại.

`create_before_destroy` chỉ thay đổi thứ tự trong thao tác thay thế. Nó không tự động xác nhận máy mới đã phục vụ tốt, không chuyển traffic và không thay thế quy trình deployment hoặc health check.

### Ảnh hưởng đến resource phụ thuộc

Terraform có thể truyền hành vi `create_before_destroy` sang các dependency cần thiết để duy trì thứ tự hợp lệ. Khi hành vi này được lan truyền, không thể tùy tiện tắt nó ở một dependency nếu làm như vậy phá vỡ thứ tự mà graph cần.

Vì vậy, khi bật `create_before_destroy`, hãy xem xét toàn bộ chuỗi tài nguyên liên quan, không chỉ resource có block lifecycle. Một thay đổi tưởng như chỉ ảnh hưởng máy ảo có thể ảnh hưởng cách Terraform xử lý các resource phụ thuộc.

## 7. prevent_destroy: bảo vệ khỏi thao tác xóa ngoài ý muốn

`prevent_destroy = true` yêu cầu Terraform báo lỗi nếu kế hoạch cần xóa resource trong khi quy tắc này còn được áp dụng.

```hcl
resource "aws_db_instance" "production" {
  identifier        = "production-db"
  allocated_storage = 100
  engine            = "postgres"
  instance_class    = "db.t3.medium"

  lifecycle {
    prevent_destroy = true
  }
}
```

Nếu một thay đổi cấu hình buộc phải thay thế database hoặc resource bị loại khỏi cấu hình trong khi block vẫn còn, Terraform có thể từ chối kế hoạch phá hủy tương ứng.

Quy tắc này hữu ích với database, bucket lưu trữ dữ liệu hoặc tài nguyên có chi phí khôi phục cao. Tuy nhiên, nó không phải cơ chế backup hay bảo vệ toàn diện:

- Nó không ngăn người khác xóa tài nguyên trực tiếp trên cloud console.
- Nó không thay thế backup, retention policy hoặc quyền IAM.
- Nếu xóa hẳn block resource khỏi cấu hình, quy tắc `prevent_destroy` cũng không còn trong cấu hình để bảo vệ resource khỏi thao tác xóa do resource không còn được khai báo.
- Nó không bảo vệ state khỏi mất mát hoặc sửa đổi.

Với tài nguyên quan trọng, cần kết hợp lifecycle rule với backup, chính sách xóa ở nền tảng, phân quyền và quy trình review plan.

## 8. ignore_changes: chia sẻ quyền quản lý thuộc tính

`ignore_changes` yêu cầu Terraform bỏ qua thay đổi của một số thuộc tính khi lập kế hoạch cập nhật. Cơ chế này hữu ích khi một công cụ khác được giao quyền quản lý một phần thuộc tính của resource.

Ví dụ, một hệ thống bên ngoài tự gắn tag vận hành:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Environment = var.environment
    Owner       = "platform"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScannedAt"]
    ]
  }
}
```

Terraform vẫn quản lý các thuộc tính khác và các tag không nằm trong danh sách bỏ qua. Tag `LastScannedAt` có thể được một công cụ kiểm kê cập nhật mà không khiến Terraform liên tục đề xuất khôi phục giá trị.

Có thể dùng `ignore_changes = all` để Terraform không đề xuất cập nhật resource dựa trên thay đổi thuộc tính sau khi tạo. Cách này làm giảm đáng kể khả năng Terraform điều chỉnh resource theo cấu hình và cần được cân nhắc rất kỹ.

Một số điểm cần nhớ:

- `ignore_changes` áp dụng cho quá trình cập nhật; khi tạo resource mới, Terraform vẫn dùng cấu hình để cung cấp giá trị ban đầu.
- Bỏ qua một thuộc tính không có nghĩa Terraform không quản lý resource đó nữa.
- Nếu bỏ qua quá nhiều thuộc tính, drift có thể tồn tại lâu mà không được thể hiện rõ trong plan.
- Không nên dùng `ignore_changes` để che lỗi cấu hình hoặc né review những thay đổi không mong muốn.

Hãy chỉ bỏ qua các thuộc tính có ranh giới ownership rõ ràng, ghi lại công cụ nào quản lý chúng và kiểm tra định kỳ trạng thái thực tế.

## 9. replace_triggered_by: thay thế theo thay đổi của resource khác

Một số tình huống yêu cầu thay thế resource khi một resource hoặc thuộc tính khác thay đổi, ngay cả khi argument trực tiếp của resource hiện tại không tự buộc phải thay thế.

`replace_triggered_by` có thể biểu diễn quy tắc đó:

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "app-"
  image_id      = var.ami_id
  instance_type = var.instance_type
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      aws_launch_template.app.latest_version
    ]
  }
}
```

Khi phiên bản launch template có hành động thay đổi phù hợp trong plan, Terraform có thể yêu cầu thay thế máy ảo được khai báo với `replace_triggered_by`.

Cơ chế này dựa trên tham chiếu đến managed resource hoặc thuộc tính của nó. Nếu muốn kích hoạt thay thế từ một giá trị thuần như input variable, có thể dùng resource `terraform_data` để đưa giá trị đó vào mô hình resource rồi tham chiếu resource này trong `replace_triggered_by`.

Không nên dùng trigger thay thế nếu cập nhật tại chỗ là đủ. Thay thế resource có thể gây gián đoạn, tăng chi phí và tạo thêm thao tác trên các tài nguyên phụ thuộc.

## 10. precondition và postcondition kiểm tra điều kiện

Lifecycle cũng hỗ trợ `precondition` và `postcondition` để kiểm tra giả định của cấu hình.

- **Precondition** được đánh giá trước khi Terraform thực hiện thao tác tương ứng. Nó giúp từ chối cấu hình nếu điều kiện đầu vào hoặc giả định không đúng.
- **Postcondition** được đánh giá sau khi Terraform có kết quả cần thiết. Nó giúp kiểm tra thuộc tính thực tế của đối tượng sau thao tác.

Ví dụ:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  lifecycle {
    precondition {
      condition     = can(cidrnetmask(var.subnet_cidr))
      error_message = "subnet_cidr phải là một CIDR hợp lệ."
    }

    postcondition {
      condition     = self.vpc_id == aws_vpc.main.id
      error_message = "Subnet phải thuộc VPC được chỉ định."
    }
  }
}
```

Precondition kiểm tra CIDR đầu vào có thể phân tích được. Postcondition kiểm tra subnet được tạo thuộc VPC mong muốn.

Các condition giúp kiểm tra giả định trong quá trình plan/apply. Chúng không thay thế dependency graph. Tham chiếu `aws_vpc.main.id` trong `vpc_id` vẫn tạo dependency; condition chỉ bổ sung kiểm tra về tính hợp lệ của kết quả.

## 11. depends_on chỉ định quan hệ thực thi

`depends_on` khai báo explicit dependency khi quan hệ cần thiết không thể hiện qua một tham chiếu thuộc tính.

Ví dụ, một máy ảo cần đợi policy attachment hoàn tất trước khi được tạo, nhưng không có argument nào của máy ảo tham chiếu trực tiếp đến policy attachment:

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

Tham chiếu `aws_iam_instance_profile.app.name` tạo dependency đến instance profile. `depends_on` bổ sung quan hệ với policy attachment để Terraform chờ attachment hoàn tất trước khi tạo máy ảo.

`depends_on` điều khiển thứ tự thực thi. Nó không tự yêu cầu resource thay thế, không bỏ qua thuộc tính và không bảo vệ resource khỏi bị xóa. Các hành vi đó thuộc về lifecycle rules hoặc các quy tắc khác của Terraform/provider.

Nên ưu tiên implicit dependency thông qua tham chiếu thuộc tính. Chỉ dùng `depends_on` khi có quan hệ thực sự nhưng không thể biểu đạt bằng luồng dữ liệu.

## 12. Thứ tự tạo và xóa khác với cách thay thế

Dependency graph thường tạo thứ tự thao tác ngược nhau giữa tạo và xóa. Nếu subnet phụ thuộc VPC, Terraform cần tạo VPC trước subnet; khi xóa cả hai, subnet phải được xóa trước VPC.

```mermaid
flowchart TD
    subgraph Create["Khi tạo"]
      A["Tạo VPC"] --> B["Tạo subnet"] --> C["Tạo máy ảo"]
    end
    subgraph Destroy["Khi xóa"]
      F["Xóa máy ảo"] --> E["Xóa subnet"] --> D["Xóa VPC"]
    end
```

Khi cần thay thế một resource, Terraform phải phối hợp hai loại quy tắc:

1. Dependency xác định những resource liên quan cần được tạo hoặc xóa theo thứ tự nào.
2. Lifecycle xác định đối tượng cũ hay mới được xử lý trước trong thao tác replace, nếu có rule như `create_before_destroy`.

Ví dụ, nếu thay subnet buộc máy ảo phải thay thế, Terraform cần tuân thủ quan hệ giữa subnet và máy ảo, đồng thời áp dụng lifecycle rule của từng resource. Không thể chỉ nhìn vào một dòng `depends_on` để kết luận thứ tự tạo mới/xóa cũ trong mọi tình huống.

## 13. Một ví dụ kết hợp lifecycle và dependency

Giả sử hệ thống gồm VPC, subnet và máy ảo web. Máy ảo tham chiếu subnet, nên có implicit dependency. Khi thay đổi AMI, nhóm muốn tạo máy ảo mới trước khi xóa máy cũ.

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.120.0.0/16"
}

resource "aws_subnet" "web" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.120.1.0/24"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.web.id

  lifecycle {
    create_before_destroy = true
  }
}
```

Hai loại quy tắc phối hợp như sau:

- VPC phải được xử lý trước subnet do tham chiếu `aws_vpc.main.id`.
- Subnet phải được xử lý trước máy ảo do tham chiếu `aws_subnet.web.id`.
- Khi máy ảo cần thay thế, Terraform áp dụng `create_before_destroy` để tạo máy mới trước khi xóa máy cũ, nếu nền tảng cho phép hai instance cùng tồn tại.

Đồ thị quan hệ dữ liệu:

```mermaid
flowchart LR
    VPC["VPC"] --> SUBNET["Subnet"] --> WEB["Web instance"]
```

Thứ tự thay thế của máy ảo:

```mermaid
flowchart TD
    A["Máy ảo cũ đang chạy"] --> B["Tạo máy ảo mới"]
    B --> C["Kiểm tra kết quả tạo"]
    C --> D["Xóa máy ảo cũ"]
```

Trong thực tế, cần bổ sung cơ chế health check và chuyển traffic nếu muốn giảm gián đoạn ở cấp ứng dụng. Terraform chỉ đảm bảo thứ tự thao tác resource theo graph và lifecycle, không tự xác nhận người dùng đã truy cập thành công máy mới.

## 14. Những hiểu lầm thường gặp

- **“depends_on làm resource được tạo trước khi resource khác bị xóa.”** Không chính xác. `depends_on` khai báo quan hệ thực thi; thứ tự tạo/xóa được Terraform suy ra từ dependency graph.
- **“create_before_destroy tạo dependency giữa hai resource.”** Không phải mục đích chính. Nó điều chỉnh thứ tự tạo và xóa khi thay thế resource; dependency giữa các resource vẫn được xác định bằng tham chiếu hoặc `depends_on`.
- **“prevent_destroy bảo vệ tài nguyên trong mọi trường hợp.”** Không đúng. Nó chỉ chặn kế hoạch xóa khi lifecycle rule vẫn còn trong cấu hình và không thay thế backup hay quyền bảo vệ ở nền tảng.
- **“ignore_changes ngừng quản lý toàn bộ resource.”** Không đúng. Nó bỏ qua các thuộc tính được chỉ định trong quá trình lập kế hoạch cập nhật; Terraform vẫn quản lý những phần còn lại.
- **“create_before_destroy đảm bảo không gián đoạn.”** Không đúng. Tên duy nhất, hạn mức, chuyển traffic và readiness có thể vẫn gây gián đoạn.
- **“Có dependency nghĩa là ứng dụng đã sẵn sàng.”** Không đúng. Dependency chỉ sắp xếp thao tác Terraform; readiness cần cơ chế kiểm tra phù hợp.
- **“Mọi thay đổi resource đều là update.”** Không đúng. Provider có thể yêu cầu replace nếu thuộc tính thay đổi không hỗ trợ cập nhật tại chỗ.
- **“Lifecycle rule thay thế được dependency graph.”** Không đúng. Lifecycle và dependency giải quyết hai câu hỏi khác nhau và thường cần phối hợp.

## 15. Quy trình kiểm tra trước khi apply

Khi review một thay đổi Terraform, nên kiểm tra riêng hai khía cạnh.

**Về vòng đời:**

1. Thuộc tính nào thay đổi?
2. Provider dự kiến update tại chỗ hay replace?
3. Có lifecycle rule nào thay đổi hành vi không?
4. Nếu replace, tài nguyên cũ và mới có thể cùng tồn tại không?
5. `prevent_destroy` hoặc `ignore_changes` có đang chặn hay che thay đổi cần thấy không?
6. Có cần kiểm tra precondition/postcondition không?

**Về phụ thuộc thực thi:**

1. Resource nào tham chiếu thuộc tính của resource khác?
2. Có quan hệ ẩn nào cần `depends_on` không?
3. Thứ tự xóa có an toàn và đúng với quan hệ phụ thuộc không?
4. Có resource độc lập nào có thể chạy song song không?
5. Có vòng phụ thuộc hoặc dependency quá rộng không?
6. Dependency có bị nhầm với readiness của ứng dụng không?

Có thể dùng các lệnh:

```bash
terraform fmt -recursive
terraform validate
terraform plan
terraform graph
```

`terraform plan` cho biết hành động dự kiến trên resource, còn `terraform graph` giúp quan sát quan hệ phụ thuộc. Hai kết quả bổ sung cho nhau: plan giúp review create/update/delete/replace; graph giúp hiểu thứ tự và quan hệ giữa các thành phần.

Không nên chỉ dựa vào việc `terraform validate` thành công để kết luận thay đổi an toàn. Cần review plan, xác minh state/workspace/backend và đánh giá tác động vận hành trước khi apply.

## 16. Ghi nhớ

Vòng đời tài nguyên mô tả cách Terraform tạo, cập nhật, thay thế hoặc xóa một resource. Dependency graph mô tả thứ tự thao tác giữa các resource dựa trên tham chiếu thuộc tính hoặc `depends_on`. Lifecycle meta-arguments như `create_before_destroy`, `prevent_destroy`, `ignore_changes` và `replace_triggered_by` điều chỉnh hành vi của resource; chúng không thay thế việc khai báo quan hệ dữ liệu và thứ tự thực thi.

Khi thiết kế cấu hình, hãy xác định riêng hành vi lifecycle và dependency. Dùng tham chiếu thuộc tính để thể hiện luồng dữ liệu, chỉ thêm `depends_on` cho quan hệ ẩn, và chọn lifecycle rule phù hợp với yêu cầu thay thế, bảo vệ hoặc chia sẻ quyền quản lý thuộc tính. Review cả plan lẫn dependency graph trước khi apply để hiểu Terraform sẽ làm gì và làm theo thứ tự nào.
