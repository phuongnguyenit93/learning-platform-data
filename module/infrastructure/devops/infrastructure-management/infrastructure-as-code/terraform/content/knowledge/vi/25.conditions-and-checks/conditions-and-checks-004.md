# Áp dụng postcondition để kiểm tra kết quả sau khi đọc hoặc tạo

Terraform có thể kiểm tra điều kiện trước khi thực hiện một thao tác và kiểm tra lại kết quả sau khi provider đọc hoặc tạo tài nguyên. `postcondition` dùng cho bước kiểm tra sau: nó xác nhận dữ liệu provider trả về hoặc thuộc tính của resource sau thao tác có đáp ứng yêu cầu hay không. Nhờ đó, cấu hình có thể thể hiện các bất biến quan trọng như AMI phải thuộc publisher được chấp thuận, database phải bật encryption hoặc resource phải nằm trong subnet đúng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, các điều kiện là một phần của quy trình triển khai có kiểm soát. Bài học này tập trung vào `postcondition` trong resource và data source, cách tham chiếu `self`, thời điểm Terraform đánh giá điều kiện, hành vi khi điều kiện thất bại và cách phân biệt postcondition với precondition cùng `check` block.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vai trò của postcondition trong việc xác minh kết quả provider.
- Khai báo postcondition trong `lifecycle` của resource và data source.
- Dùng `self` để kiểm tra thuộc tính của đối tượng vừa được đọc hoặc tạo.
- Xác định thời điểm điều kiện được đánh giá khi giá trị chỉ biết sau apply.
- Hiểu ảnh hưởng của postcondition thất bại tới resource và các dependency phía sau.
- Phân biệt postcondition, precondition và `check` block.
- Thiết kế thông báo lỗi hữu ích và quy trình xử lý sau khi kiểm tra thất bại.

## 1. Postcondition là gì?

Postcondition là điều kiện mà Terraform đánh giá sau khi có kết quả từ provider. Điều kiện phải trả về giá trị boolean:

- `true`: kết quả đáp ứng yêu cầu đã khai báo.
- `false`: kết quả không đáp ứng yêu cầu; Terraform báo lỗi với nội dung `error_message`.

Postcondition phù hợp để xác minh những thuộc tính mà provider trả về sau khi đọc hoặc tạo resource. Ví dụ:

- AMI được chọn phải thuộc đúng AWS account/publisher đã phê duyệt.
- AMI phải có kiến trúc `x86_64`.
- Database được tạo phải bật mã hóa lưu trữ.
- Instance phải nằm trong subnet đã chỉ định.
- Endpoint hoặc định danh trả về phải đáp ứng quy tắc của hệ thống.

Postcondition biến các yêu cầu sau thao tác thành một phần của cấu hình Terraform. Khi người khác thay đổi input, provider hoặc môi trường, các điều kiện này tiếp tục được đánh giá trong các lần plan/apply phù hợp.

## 2. Cấu trúc postcondition trong lifecycle

Postcondition được khai báo bên trong block `lifecycle` của resource hoặc data source. Một block có hai thuộc tính quan trọng:

- `condition`: biểu thức boolean mô tả yêu cầu cần thỏa mãn.
- `error_message`: thông báo Terraform hiển thị khi điều kiện trả về `false`.

Ví dụ tổng quát:

```hcl
resource "example_resource" "sample" {
  # Các thuộc tính cấu hình resource

  lifecycle {
    postcondition {
      condition     = self.status == "ready"
      error_message = "Resource phải ở trạng thái ready sau khi tạo."
    }
  }
}
```

Trong postcondition, `self` đại diện cho đối tượng mà provider vừa cung cấp thông tin. Với resource, đó là resource đang được quản lý; với data source, đó là kết quả được đọc từ hệ thống đích.

Ví dụ trên chỉ minh họa cấu trúc. Khi dùng resource/provider thật, hãy chọn thuộc tính có trong schema của resource và có ý nghĩa với yêu cầu vận hành.

## 3. Dùng postcondition để xác minh data source

Data source đọc thông tin từ hệ thống đích thay vì tạo resource. Postcondition có thể xác minh kết quả đọc trước khi các resource phụ thuộc sử dụng dữ liệu đó.

Ví dụ chọn AMI đã được phê duyệt:

```hcl
variable "expected_ami_owner_id" {
  type = string
}

data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.expected_ami_owner_id]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.owner_id == var.expected_ami_owner_id
      error_message = "AMI được đọc phải thuộc owner đã được phê duyệt."
    }

    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI phải sử dụng kiến trúc x86_64."
    }
  }
}
```

Hai postcondition xác minh:

1. `owner_id` của AMI đọc được phải trùng với owner ID đã cấu hình.
2. Kiến trúc AMI phải là `x86_64`.

Nếu data source trả về AMI không thỏa mãn một trong các điều kiện, Terraform báo lỗi thay vì tiếp tục dùng dữ liệu đó như một kết quả hợp lệ. Resource phụ thuộc vào `data.aws_ami.approved` sẽ không được xử lý tiếp khi điều kiện hậu kiểm thất bại.

Điều kiện bổ sung giúp bảo vệ cấu hình khỏi việc chọn nhầm image do filter quá rộng, thay đổi catalog hoặc sai input. Tuy vậy, điều kiện chỉ xác minh thuộc tính được khai báo; nó không thay thế việc review nguồn AMI, quy trình cập nhật image và chính sách bảo mật.

## 4. Dùng postcondition để xác minh resource sau khi tạo

Với managed resource, postcondition kiểm tra kết quả sau khi provider thực hiện thao tác tạo hoặc cập nhật và cung cấp thuộc tính tương ứng.

Ví dụ tạo database có mã hóa lưu trữ:

```hcl
resource "aws_db_instance" "orders" {
  identifier        = "orders-production"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100

  username = var.db_username
  password = var.db_password

  storage_encrypted = true

  lifecycle {
    postcondition {
      condition     = self.storage_encrypted
      error_message = "Database phải bật storage encryption sau khi tạo."
    }

    postcondition {
      condition     = self.engine == "postgres"
      error_message = "Database được tạo phải sử dụng PostgreSQL."
    }
  }
}
```

Terraform đánh giá thuộc tính mà provider trả về để xác minh database đáp ứng yêu cầu. Điều này hữu ích khi một thuộc tính quan trọng cần được xác nhận ở kết quả thực tế, không chỉ dựa vào việc HCL đã khai báo giá trị mong muốn.

Không đưa password hoặc secret vào `error_message`. Thông báo lỗi có thể xuất hiện trong terminal, log CI hoặc hệ thống quan sát; chỉ nên cung cấp thông tin cần thiết để xác định điều kiện thất bại.

## 5. self trong postcondition

`self` là đối tượng hiện tại mà postcondition đang xác minh. Nó cho phép điều kiện truy cập các thuộc tính do provider cung cấp mà không phải tham chiếu lại resource bằng địa chỉ đầy đủ.

Ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = data.aws_ami.approved.id
  instance_type = "t3.small"
  subnet_id     = var.private_subnet_id

  lifecycle {
    postcondition {
      condition     = self.subnet_id == var.private_subnet_id
      error_message = "Instance phải nằm trong private subnet đã chọn."
    }

    postcondition {
      condition     = self.ami == data.aws_ami.approved.id
      error_message = "Instance phải sử dụng AMI đã được xác minh."
    }
  }
}
```

Trong mỗi điều kiện:

- `self.subnet_id` là subnet ID của instance đang được kiểm tra.
- `self.ami` là AMI ID mà provider ghi nhận cho instance.
- `var.private_subnet_id` và `data.aws_ami.approved.id` là các giá trị đầu vào/đầu ra dùng để so sánh.

`self` chỉ có ý nghĩa trong ngữ cảnh postcondition, nơi Terraform đã có đối tượng để xác minh. Precondition được đánh giá trước thao tác nên không dùng `self` để tham chiếu kết quả chưa tồn tại.

## 6. Nhiều postcondition trong cùng một resource

Một resource có thể có nhiều postcondition để kiểm tra các yêu cầu độc lập. Mỗi điều kiện cần có `error_message` rõ ràng.

```hcl
resource "aws_s3_bucket" "audit" {
  bucket = var.audit_bucket_name

  tags = {
    Environment = var.environment
    DataClass   = "restricted"
  }

  lifecycle {
    postcondition {
      condition     = self.bucket == var.audit_bucket_name
      error_message = "Tên bucket thực tế phải khớp tên đã cấu hình."
    }

    postcondition {
      condition     = self.tags["DataClass"] == "restricted"
      error_message = "Bucket audit phải có DataClass=restricted."
    }
  }
}
```

Terraform cần tất cả postcondition liên quan phải đạt. Khi một điều kiện thất bại, thông báo của điều kiện đó giúp người vận hành biết yêu cầu nào không được đáp ứng.

Nên chia điều kiện theo từng invariant có ý nghĩa. Tránh gộp quá nhiều phép so sánh vào một biểu thức dài vì thông báo lỗi sẽ khó chỉ ra nguyên nhân.

## 7. Khi nào Terraform đánh giá postcondition?

Postcondition chỉ có thể được đánh giá khi các giá trị cần thiết đã sẵn sàng.

- Với data source, provider đọc đối tượng rồi Terraform đánh giá postcondition trên dữ liệu trả về.
- Với resource, Terraform đánh giá postcondition sau khi có kết quả từ thao tác provider và các thuộc tính liên quan đã biết.
- Nếu biểu thức phụ thuộc vào thuộc tính chỉ được xác định khi apply, việc đánh giá có thể được trì hoãn tới apply.
- Nếu giá trị đã biết ở plan time, Terraform có thể phát hiện điều kiện không thỏa mãn sớm hơn, tùy dependency và dữ liệu có sẵn.

Ví dụ `self.id`, `self.endpoint` hoặc thuộc tính computed có thể chưa biết khi plan. Terraform không thể kết luận điều kiện cho tới khi provider trả về giá trị.

```hcl
resource "aws_db_instance" "orders" {
  # Các thuộc tính tạo database

  lifecycle {
    postcondition {
      condition     = self.endpoint != ""
      error_message = "Database phải trả về endpoint sau khi tạo."
    }
  }
}
```

Trong ví dụ, endpoint thường chỉ được provider biết sau khi database được tạo. Terraform sẽ kiểm tra khi giá trị có thể đánh giá được.

## 8. Điều gì xảy ra khi postcondition thất bại?

Postcondition thất bại là lỗi trong quá trình plan/apply, không phải một cảnh báo thông thường. Terraform báo `error_message` và ngăn các thao tác phụ thuộc phía sau tiếp tục khi kết quả cần thiết chưa vượt qua điều kiện.

Với data source:

- Provider đã thực hiện thao tác đọc.
- Kết quả đọc không đạt điều kiện.
- Terraform báo lỗi và không tiếp tục xử lý các resource phụ thuộc vào kết quả không hợp lệ.

Với managed resource:

- Provider có thể đã tạo hoặc cập nhật resource thành công ở hệ thống đích.
- Sau đó postcondition mới phát hiện kết quả không đạt yêu cầu.
- Terraform báo lỗi và ngăn các dependency phía sau tiếp tục.
- Terraform không tự động rollback hoặc xóa resource chỉ vì postcondition thất bại.

Vì thao tác tạo có thể đã thành công trước khi hậu kiểm thất bại, không nên giả định rằng không có resource nào tồn tại. Hãy kiểm tra state và hệ thống đích trước khi chạy lại apply hoặc thực hiện cleanup.

## 9. Ví dụ luồng phụ thuộc bị chặn bởi postcondition

Giả sử module ứng dụng cần database endpoint. Database được tạo trước, sau đó Terraform kiểm tra encryption và endpoint trước khi xử lý resource phụ thuộc.

```hcl
resource "aws_db_instance" "orders" {
  identifier        = "orders-production"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100
  storage_encrypted = true

  username = var.db_username
  password = var.db_password

  lifecycle {
    postcondition {
      condition     = self.storage_encrypted
      error_message = "Không tiếp tục triển khai nếu database chưa được mã hóa."
    }
  }
}

resource "aws_ssm_parameter" "database_endpoint" {
  name  = "/orders/database/endpoint"
  type  = "String"
  value = aws_db_instance.orders.endpoint
}
```

Resource parameter tham chiếu endpoint từ database, nên phụ thuộc vào database. Nếu postcondition database thất bại, Terraform không tiếp tục xử lý resource phụ thuộc như thể database đã đạt yêu cầu.

Tuy nhiên, database có thể đã được tạo. Người vận hành cần xác minh resource và state, sau đó quyết định sửa cấu hình, điều chỉnh chính sách hoặc xử lý resource đã tồn tại theo quy trình an toàn.

## 10. Phân biệt postcondition và precondition

Precondition xác minh điều kiện đầu vào trước khi Terraform thực hiện thao tác. Postcondition xác minh kết quả sau khi provider đọc hoặc tạo đối tượng.

| Tiêu chí | `precondition` | `postcondition` |
| --- | --- | --- |
| Thời điểm | Trước thao tác hoặc trước khi dùng kết quả | Sau khi provider đọc/tạo/cập nhật và có kết quả để kiểm tra |
| Mục tiêu | Kiểm tra giả định và đầu vào | Kiểm tra invariant của kết quả |
| Dữ liệu thường dùng | Variable, local, thuộc tính dependency đã biết | `self` và thuộc tính do provider trả về |
| Khi thất bại | Ngăn thao tác tương ứng bắt đầu/tiếp tục | Báo lỗi sau khi có kết quả, chặn dependency phía sau |
| Ví dụ | CIDR phải nằm trong dải cho phép | Instance thực tế phải nằm trong subnet được chọn |

Ví dụ kết hợp:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_id

  lifecycle {
    precondition {
      condition     = contains(["t3.small", "t3.medium"], var.instance_type)
      error_message = "Instance type phải thuộc danh sách được phê duyệt."
    }

    postcondition {
      condition     = self.subnet_id == var.private_subnet_id
      error_message = "Instance được tạo phải nằm trong private subnet đã chọn."
    }
  }
}
```

Precondition xác minh input instance type trước khi tạo. Postcondition xác minh subnet ID mà provider trả về sau khi tạo.

## 11. Phân biệt postcondition với check block

`check` block là cơ chế assertion ở cấp cấu hình, thường dùng để theo dõi hoặc kiểm tra các giả định rộng hơn. `check` block có thể chứa một hoặc nhiều `assert` block.

Ví dụ kiểm tra region đang sử dụng:

```hcl
variable "expected_region" {
  type = string
}

data "aws_region" "current" {}

check "deployment_region" {
  assert {
    condition     = data.aws_region.current.name == var.expected_region
    error_message = "AWS provider đang dùng region khác region mong đợi."
  }
}
```

Điểm khác biệt quan trọng là khi assertion trong `check` block thất bại, Terraform phát ra warning và vẫn có thể tiếp tục các thao tác khác. Postcondition thất bại tạo lỗi và ngăn các dependency phía sau tiếp tục.

| Cơ chế | Thời điểm | Khi điều kiện sai | Phạm vi thường dùng |
| --- | --- | --- | --- |
| Precondition | Trước thao tác | Error, chặn thao tác | Đầu vào hoặc giả định của resource/data source |
| Postcondition | Sau khi đọc/tạo/cập nhật | Error, chặn dependency phía sau | Kết quả cụ thể của resource/data source |
| `check` block | Cuối plan/apply theo cơ chế check | Warning, không chặn toàn bộ workflow | Giám sát và xác minh giả định rộng hơn |

`check` block được giới thiệu trong Terraform 1.5. Precondition và postcondition được hỗ trợ từ Terraform 1.2. Hãy khai báo `required_version` phù hợp nếu cấu hình sử dụng các tính năng này.

## 12. Chọn thuộc tính phù hợp để hậu kiểm

Một postcondition tốt kiểm tra thuộc tính có ý nghĩa và có thể xác minh bằng dữ liệu provider trả về.

Ví dụ yêu cầu phù hợp:

- `self.storage_encrypted == true` để xác minh database đã bật encryption.
- `self.subnet_id == var.private_subnet_id` để xác minh instance nằm trong subnet mong muốn.
- `self.owner_id == var.expected_ami_owner_id` để xác minh nguồn image.
- `self.architecture == "x86_64"` để xác minh kiến trúc image.
- `self.tags["Environment"] == var.environment` để xác minh metadata quan trọng.

Tránh những điều kiện:

- Luôn đúng hoặc chỉ kiểm tra giá trị đã biết từ chính input mà không xác minh kết quả.
- Phụ thuộc vào thuộc tính không có trong schema provider.
- Dùng giá trị ngẫu nhiên hoặc thời gian làm điều kiện khó tái lập.
- Kiểm tra một trạng thái dịch vụ bên ngoài mà provider không thực sự quan sát được.
- Đưa secret hoặc thông tin nhạy cảm vào thông báo lỗi.

Postcondition chỉ xác minh các thuộc tính Terraform/provider có thể cung cấp. Ví dụ, `self.endpoint != ""` xác nhận endpoint có giá trị, nhưng không chứng minh ứng dụng có thể kết nối thành công hoặc database đã sẵn sàng phục vụ truy vấn. Kiểm tra readiness cần health check hoặc cơ chế kiểm thử phù hợp ở tầng ứng dụng.

## 13. Thiết kế error_message hữu ích

Thông báo lỗi nên giúp người vận hành biết invariant nào thất bại và cần kiểm tra ở đâu.

Thông báo quá chung:

```hcl
postcondition {
  condition     = self.storage_encrypted
  error_message = "Invalid resource."
}
```

Thông báo cụ thể hơn:

```hcl
postcondition {
  condition     = self.storage_encrypted
  error_message = "Database orders phải bật storage encryption theo chính sách dữ liệu."
}
```

Một thông báo tốt nên:

- Nêu yêu cầu bị vi phạm.
- Chỉ rõ resource hoặc thuộc tính liên quan khi có ích.
- Gợi ý hướng điều tra, ví dụ kiểm tra provider, account, region hoặc policy.
- Không tiết lộ password, token, private key hoặc dữ liệu nhạy cảm.
- Tránh đổ lỗi cho người vận hành hoặc dùng nội dung khó hiểu.

## 14. Postcondition và dependency graph

Postcondition có thể làm thay đổi tiến trình xử lý dependency graph. Terraform phải đánh giá điều kiện trước khi cho các resource phụ thuộc tiếp tục.

```mermaid
flowchart TD
    A[Đọc AMI bằng data source] --> B[Postcondition xác minh owner và architecture]
    B --> C{Kết quả hợp lệ?}
    C -->|Có| D[Tạo EC2 instance]
    C -->|Không| E[Báo lỗi, không xử lý resource phụ thuộc]
    D --> F[Postcondition xác minh subnet]
    F --> G{Subnet đúng?}
    G -->|Có| H[Tiếp tục resource phụ thuộc]
    G -->|Không| I[Báo lỗi, chặn dependency phía sau]
```

Khi điều kiện tham chiếu thuộc tính của một resource khác, các tham chiếu đó cũng có thể tạo dependency ngầm. Hãy tránh tạo vòng phụ thuộc khi thiết kế điều kiện.

Ví dụ không nên để postcondition của resource A tham chiếu output của resource B trong khi B lại phụ thuộc A. Nếu xuất hiện cycle, hãy tách trách nhiệm hoặc chuyển invariant tới nơi có đủ dữ liệu mà không tạo dependency vòng.

## 15. Giá trị unknown và thời điểm đánh giá

Trong plan, nhiều thuộc tính chỉ biết sau khi provider tạo resource. Terraform biểu diễn chúng là giá trị chưa biết (unknown) cho tới khi apply.

Ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    postcondition {
      condition     = self.private_ip != ""
      error_message = "Instance phải có private IP sau khi tạo."
    }
  }
}
```

Nếu private IP chưa có trong plan, Terraform không thể kết luận điều kiện ngay. Khi provider trả về private IP sau thao tác tạo, Terraform mới đánh giá được.

Do đó, một plan không báo lỗi postcondition chưa chắc đã chứng minh mọi điều kiện sẽ đạt ở apply nếu giá trị cần thiết vẫn unknown. Reviewer cần đọc plan để biết điều kiện nào có thể được xác minh trước và điều kiện nào sẽ được kiểm tra trong apply.

## 16. Xử lý khi postcondition thất bại

Khi Terraform báo postcondition failed:

1. Đọc chính xác resource address và `error_message`.
2. Xác định điều kiện đang kiểm tra thuộc tính nào.
3. Kiểm tra output plan/apply và provider diagnostic.
4. Xác minh resource thực tế trên cloud hoặc hệ thống đích.
5. Kiểm tra state bằng `terraform state list` và `terraform state show ADDRESS` khi phù hợp.
6. Xác định lỗi do input, provider, API, eventual consistency hay resource thực tế không đạt chính sách.
7. Sửa nguyên nhân hoặc điều chỉnh điều kiện sau khi xác minh yêu cầu nghiệp vụ.
8. Chạy plan mới để hiểu tác động tiếp theo.
9. Chỉ apply lại sau khi biết resource hiện có và state đang ở trạng thái nào.
10. Xử lý resource đã tạo dở theo quy trình cleanup/recovery được phê duyệt nếu cần.

Không xóa state hoặc chạy import/remove chỉ để làm mất thông báo lỗi. Những thao tác state có thể làm Terraform mất liên kết với resource đang tồn tại.

## 17. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `self` không hợp lệ | Đang dùng self ngoài postcondition hoặc sai block context | Dùng self trong postcondition của resource/data source tương ứng. |
| Condition không trả về boolean | Biểu thức có kiểu dữ liệu không phải bool | Viết phép so sánh hoặc biểu thức boolean rõ ràng. |
| Postcondition thất bại sau khi resource được tạo | Provider đã tạo resource nhưng thuộc tính thực tế không đạt invariant | Kiểm tra remote object và state; không giả định Terraform đã rollback. |
| Data source không đạt postcondition | Kết quả đọc không thuộc phạm vi được chấp nhận | Kiểm tra filter, provider/account/region và chính sách dữ liệu. |
| Condition unknown trong plan | Thuộc tính chỉ biết khi apply | Đọc plan và chờ Terraform đánh giá khi provider trả kết quả. |
| Resource phụ thuộc không được tạo | Postcondition của dependency thất bại | Sửa nguyên nhân ở resource trước, sau đó plan/apply lại. |
| Check block chỉ phát warning | `check` assertion không phải postcondition | Dùng postcondition nếu invariant cần chặn dependency khi sai. |
| Condition tạo dependency cycle | Tham chiếu vòng giữa resource | Tách invariant hoặc điều chỉnh module/resource boundary. |
| Error message làm lộ dữ liệu | Chèn secret hoặc thuộc tính nhạy cảm vào thông báo | Dùng thông báo tĩnh, chỉ nêu invariant và resource phù hợp. |
| Hậu kiểm endpoint đạt nhưng ứng dụng không hoạt động | Có endpoint không đồng nghĩa service healthy | Bổ sung health check ở tầng ứng dụng hoặc hệ thống giám sát. |

## 18. Quy trình review postcondition

Khi review pull request có postcondition, kiểm tra:

- Điều kiện có diễn đạt một invariant nghiệp vụ hoặc bảo mật cụ thể không?
- Thuộc tính được tham chiếu có trong schema của provider/resource không?
- `self` đang trỏ tới đúng resource/data source không?
- Giá trị điều kiện có thể biết ở plan hay chỉ biết sau apply?
- Nếu điều kiện sai, resource có thể đã được tạo hoặc thay đổi chưa?
- Các resource phụ thuộc nào sẽ bị chặn?
- `error_message` có đủ rõ và không chứa secret không?
- Điều kiện có trùng lặp với precondition hoặc `check` block không?
- Có tạo dependency cycle không?
- Có cần health check ở tầng ứng dụng thay vì chỉ kiểm tra thuộc tính provider không?

Postcondition nên được dùng cho các yêu cầu có thể xác minh và có hậu quả rõ ràng khi không đạt. Nếu một kiểm tra chỉ mang tính cảnh báo hoặc giám sát, `check` block có thể phù hợp hơn.

## 19. Bài thực hành

Tạo một data source đọc AMI và một resource EC2 trong môi trường lab. Mục tiêu là xác minh kết quả đọc trước khi tạo instance và kiểm tra thuộc tính sau khi tạo.

Ví dụ cấu hình:

```hcl
variable "expected_ami_owner_id" {
  type = string
}

variable "private_subnet_id" {
  type = string
}

data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.expected_ami_owner_id]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }

  lifecycle {
    postcondition {
      condition     = self.owner_id == var.expected_ami_owner_id
      error_message = "AMI phải thuộc owner đã được phê duyệt."
    }

    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI phải có kiến trúc x86_64."
    }
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.approved.id
  instance_type = "t3.small"
  subnet_id     = var.private_subnet_id

  lifecycle {
    postcondition {
      condition     = self.subnet_id == var.private_subnet_id
      error_message = "Instance phải nằm trong private subnet đã chọn."
    }
  }
}
```

Thực hiện:

1. Khai báo `expected_ami_owner_id` và `private_subnet_id` cho môi trường lab.
2. Chạy `terraform init` và `terraform validate`.
3. Chạy `terraform plan`, xác định thuộc tính nào đã biết và thuộc tính nào còn unknown.
4. Thay filter hoặc owner ID trong lab để quan sát data source postcondition thất bại.
5. Khôi phục owner ID hợp lệ và apply trong môi trường lab được phép.
6. Quan sát postcondition của EC2 sau khi provider trả về subnet ID.
7. Thử tạo một điều kiện sai có chủ đích trong lab; kiểm tra thông báo lỗi và xác minh resource/state trước khi sửa.
8. Viết thêm precondition để xác minh input subnet ID không rỗng.
9. Viết một `check` block để kiểm tra region và so sánh warning với lỗi postcondition.
10. Dùng `terraform destroy` trong state lab để dọn resource thử nghiệm.

Nếu không có tài khoản AWS lab, có thể hoàn thành bài bằng cách phân tích plan giả định, mô tả thời điểm đánh giá từng điều kiện và giải thích vì sao postcondition thất bại không tự rollback resource.

## Tự kiểm tra

- Postcondition xác minh điều gì sau khi provider đọc hoặc tạo đối tượng?
- `condition` và `error_message` có vai trò gì?
- `self` đại diện cho đối tượng nào trong resource và data source?
- Khi nào postcondition có thể được đánh giá ở apply thay vì plan?
- Điều gì xảy ra với resource phụ thuộc khi postcondition thất bại?
- Vì sao không được giả định Terraform tự rollback resource đã tạo?
- Precondition khác postcondition ở thời điểm và mục đích như thế nào?
- `check` block khác postcondition ở cách xử lý assertion thất bại ra sao?
- Vì sao endpoint tồn tại chưa đủ chứng minh dịch vụ khỏe mạnh?
- Cần kiểm tra gì trước khi chạy lại apply sau một postcondition failure?
