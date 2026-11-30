# Áp dụng precondition cho điều kiện cần trước thao tác tài nguyên

Terraform có thể tạo hoặc thay đổi tài nguyên thật sau khi đánh giá cấu hình, state và thông tin provider. Một cấu hình hợp lệ về cú pháp vẫn có thể vi phạm giả định quan trọng của hệ thống: subnet thuộc sai VPC, provider đang trỏ nhầm account, kích thước tài nguyên không nằm trong danh sách được phép hoặc một dependency chưa đáp ứng điều kiện cần thiết.

`precondition` cho phép khai báo điều kiện phải đúng trước khi Terraform thực hiện thao tác liên quan đến resource hoặc đọc data source. Khi điều kiện sai, Terraform báo lỗi với thông điệp do người viết cấu hình cung cấp và dừng thao tác bị bảo vệ. Cơ chế này đặt các giả định vận hành ngay cạnh đối tượng sử dụng chúng, giúp người review nhìn thấy vì sao một resource chỉ được phép triển khai trong một số điều kiện nhất định.

Sau bài học này, người học có thể:

- Giải thích vai trò của `precondition` trong vòng đời resource Terraform.
- Khai báo `precondition` trong `lifecycle` của resource hoặc data source.
- Chọn điều kiện phù hợp để kiểm tra account, region, network, quota và input phụ thuộc.
- Hiểu thời điểm đánh giá precondition và cách xử lý giá trị chưa biết (unknown).
- Dùng `count` và `for_each` trong các điều kiện áp dụng theo từng instance.
- Phân biệt precondition với variable validation, postcondition và `check` block.
- Thiết kế thông điệp lỗi có thể hành động và tránh tạo dependency cycle.
- Kiểm thử cả trường hợp điều kiện đạt và không đạt trước khi đưa module vào sử dụng.

## 1. Precondition bảo vệ điều gì?

Precondition là một điều kiện tiên quyết mà Terraform phải xác nhận trước khi tiếp tục thao tác với đối tượng được cấu hình. Nó thường bảo vệ một giả định mà nếu sai sẽ khiến thao tác không an toàn hoặc tạo ra hạ tầng không đúng môi trường.

Ví dụ, application chỉ được triển khai vào subnet thuộc VPC đã chọn. Nếu người vận hành truyền nhầm subnet của một VPC khác, Terraform không nên tiếp tục tạo instance chỉ vì subnet ID có định dạng hợp lệ.

Một resource có thể khai báo:

```hcl
data "aws_subnet" "selected" {
  id = var.subnet_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_subnet.selected.id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.expected_vpc_id
      error_message = "Subnet được chọn phải thuộc VPC đã khai báo cho application."
    }
  }
}
```

Terraform đọc thông tin subnet qua data source. Trước khi thực hiện thao tác với instance, precondition kiểm tra `vpc_id` thực tế có khớp với VPC mong đợi hay không. Nếu sai, plan/apply dừng với thông điệp rõ ràng thay vì tiếp tục tạo instance trong mạng không đúng.

Precondition đặc biệt hữu ích khi điều kiện phụ thuộc vào nhiều giá trị, dữ liệu đọc từ provider hoặc một giả định kiến trúc mà không thể kiểm tra chỉ bằng kiểu dữ liệu của biến.

## 2. Cú pháp precondition trong lifecycle

Với resource và data source, `precondition` được khai báo bên trong khối `lifecycle`:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = var.instance_type != "t2.nano"
      error_message = "Không được dùng instance type t2.nano cho application."
    }
  }
}
```

Một precondition có hai thành phần bắt buộc:

- `condition`: biểu thức phải trả về giá trị boolean `true` để Terraform tiếp tục.
- `error_message`: thông điệp giải thích vì sao điều kiện không đạt và người vận hành nên kiểm tra gì.

Có thể khai báo nhiều `precondition` trong cùng `lifecycle` nếu resource cần bảo vệ nhiều giả định độc lập:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = contains(var.allowed_instance_types, var.instance_type)
      error_message = "Instance type phải nằm trong danh sách được nền tảng cho phép."
    }

    precondition {
      condition     = var.environment != "production" || var.enable_encryption
      error_message = "Môi trường production bắt buộc bật encryption."
    }
  }
}
```

Mỗi điều kiện nên có một thông điệp riêng. Tránh gộp quá nhiều kiểm tra không liên quan vào một biểu thức phức tạp vì người vận hành sẽ khó xác định giả định nào đã thất bại.

## 3. Thời điểm Terraform đánh giá precondition

Thời điểm đánh giá rất quan trọng vì nó quyết định precondition có thể ngăn thao tác trước khi provider thực hiện thay đổi hay không.

Với resource:

1. Terraform đánh giá các giá trị cần thiết để xác định `count` hoặc `for_each`.
2. Terraform đánh giá các precondition của resource instance.
3. Nếu điều kiện đạt, Terraform tiếp tục đánh giá các đối số resource và xây dựng kế hoạch thao tác.
4. Khi apply, provider thực hiện các thao tác theo plan đã được chấp thuận.

Thứ tự này cho phép precondition kiểm tra các giá trị từ biến, local, data source và các resource khác trước khi resource được tạo hoặc cập nhật. Do `count`/`for_each` phải được xác định trước, điều kiện có thể sử dụng `count.index`, `each.key` và `each.value` trong phạm vi phù hợp.

### Precondition trong data source

Data source cũng có thể có `lifecycle` với precondition. Điều kiện được kiểm tra trước khi Terraform đọc dữ liệu từ provider. Điều này hữu ích để ngăn một truy vấn được thực hiện khi các tham số hoặc ngữ cảnh không đáp ứng chính sách.

```hcl
data "aws_ami" "approved" {
  owners      = [var.approved_ami_owner]
  most_recent = true

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }

  lifecycle {
    precondition {
      condition     = var.approved_ami_owner != ""
      error_message = "Phải chỉ định owner của AMI đã được phê duyệt trước khi tra cứu."
    }
  }
}
```

Ví dụ trên kiểm tra input trước khi data source thực hiện truy vấn. Nó không chứng minh AMI trả về là an toàn về mặt nội dung; việc phê duyệt AMI vẫn cần tiêu chí và quy trình riêng.

### Điều kiện chưa biết tại thời điểm plan

Một số giá trị chỉ có sau khi resource upstream được tạo hoặc data source được đọc trong apply. Khi biểu thức precondition chứa giá trị unknown, Terraform có thể trì hoãn đánh giá đến khi giá trị được xác định.

Ví dụ, ID của một resource mới tạo có thể chưa biết ở plan. Nếu precondition phụ thuộc vào thuộc tính đó, Terraform chưa thể kết luận ngay. Khi giá trị trở nên xác định, Terraform mới có thể đánh giá điều kiện.

Nếu điều kiện đã biết là `false`, Terraform báo lỗi trong plan. Nếu còn unknown, plan có thể tiếp tục với phần điều kiện được trì hoãn; khi Terraform có đủ dữ liệu ở giai đoạn sau, điều kiện vẫn phải đạt trước khi thao tác được bảo vệ tiếp tục.

Không nên cố ép mọi giá trị unknown thành một giá trị mặc định bằng `coalesce`, `try` hoặc `can` nếu điều đó làm mất ý nghĩa kiểm tra. Hãy xác định rõ dữ liệu nào có thể biết ở plan và dữ liệu nào chỉ có sau khi provider thực hiện thao tác.

## 4. Chọn đúng loại điều kiện

Terraform có nhiều cơ chế kiểm tra. Chọn đúng nơi khai báo giúp lỗi xuất hiện đúng thời điểm và người dùng hiểu được đối tượng chịu trách nhiệm.

| Cơ chế | Phạm vi | Thời điểm/mục đích | Khi thất bại |
| --- | --- | --- | --- |
| Variable validation | Input variable | Kiểm tra giá trị đầu vào ngay tại ranh giới module. | Plan/apply dừng với lỗi validation. |
| `precondition` | Resource, data source hoặc output | Kiểm tra giả định cần đúng trước khi tiếp tục thao tác/đánh giá đối tượng. | Terraform báo lỗi và chặn thao tác được bảo vệ. |
| `postcondition` | Resource, data source hoặc output | Kiểm tra kết quả sau khi đối tượng được đọc hoặc thao tác. | Đối tượng có thể đã được tạo/cập nhật; Terraform chặn các đối tượng downstream phụ thuộc. |
| `check` block | Assertion ở phạm vi cấu hình | Kiểm tra điều kiện tổng thể hoặc trạng thái hệ thống. | Thông thường tạo warning; không chặn plan/apply. |

### Dùng variable validation cho input thuần túy

Nếu điều kiện chỉ kiểm tra một giá trị do caller truyền vào, hãy ưu tiên validation ngay tại variable:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}
```

Điều này giúp lỗi được gắn với input sai, thay vì chờ đến khi một resource cụ thể sử dụng biến đó.

### Dùng precondition cho giả định gắn với resource

Nếu điều kiện phụ thuộc vào resource hoặc data source khác, hoặc chỉ áp dụng cho một thao tác cụ thể, precondition ở resource phù hợp hơn:

```hcl
data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "production_logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Provider phải xác thực vào AWS account production đã cấu hình."
    }
  }
}
```

Variable validation có thể xác nhận `expected_account_id` không rỗng, nhưng chỉ precondition có tham chiếu caller identity mới so sánh được account mà provider đang thực sự sử dụng.

## 5. Bảo vệ account và region trước khi tạo resource

Một lỗi nghiêm trọng là chạy Terraform với credential hợp lệ nhưng trỏ nhầm account hoặc region. Provider vẫn có thể tạo tài nguyên thành công, chỉ là ở sai phạm vi.

Có thể dùng data source để xác định identity hiện tại và precondition để so sánh:

```hcl
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

resource "aws_kms_key" "application" {
  description             = "KMS key cho application"
  deletion_window_in_days = 30

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Sai AWS account. Hãy kiểm tra role hoặc credential của pipeline."
    }

    precondition {
      condition     = data.aws_region.current.name == var.expected_region
      error_message = "Sai AWS region. Hãy kiểm tra provider configuration."
    }
  }
}
```

Các data source identity cho biết provider configuration đang được sử dụng. Nếu module có provider alias, cần tham chiếu data source được cấu hình với đúng alias tương ứng. Không so sánh với một data source dùng default provider nếu resource thực tế dùng alias khác.

Precondition là lớp bảo vệ bổ sung. IAM, account boundary, policy và credential separation vẫn là kiểm soát chính. Một người có quyền rộng vẫn có thể chạy lệnh khác ngoài Terraform hoặc thay đổi cấu hình để vượt qua điều kiện trong module.

## 6. Kiểm tra quan hệ giữa các tài nguyên

Precondition có thể kiểm tra một resource chỉ được tạo khi dữ liệu từ resource khác đáp ứng yêu cầu.

Ví dụ application phải nằm trong VPC dự kiến:

```hcl
variable "expected_vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

data "aws_subnet" "selected" {
  id = var.subnet_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_subnet.selected.id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.expected_vpc_id
      error_message = "Subnet không thuộc VPC mong đợi; hãy kiểm tra subnet_id và expected_vpc_id."
    }
  }
}
```

Tham chiếu `data.aws_subnet.selected.vpc_id` tạo dependency trong graph. Terraform cần đọc subnet trước khi có thể kết luận precondition của instance. Nếu data source không tìm thấy subnet hoặc thiếu quyền đọc, Terraform báo lỗi truy vấn trước khi tạo instance.

### Tránh dependency cycle

Không để precondition của resource A tham chiếu một giá trị từ resource B trong khi B lại phụ thuộc vào A. Khi đó dependency graph có thể tạo cycle và Terraform không thể xác định thứ tự thao tác.

Ví dụ về thiết kế cần tránh:

- Resource A có precondition kiểm tra output của B.
- Resource B dùng thuộc tính của A để xác định đối số hoặc precondition của chính nó.

Hãy tìm một nguồn dữ liệu độc lập, tách resource nền tảng thành module riêng hoặc đưa điều kiện lên một ranh giới cấu hình cao hơn. Precondition không phải công cụ để phá vỡ dependency cycle.

## 7. Dùng `can` và `try` để tạo điều kiện an toàn

Một biểu thức có thể phát sinh lỗi khi dữ liệu không đúng định dạng hoặc thiếu thuộc tính. `can` giúp kiểm tra một biểu thức có thể đánh giá thành công hay không; `try` giúp chọn biểu thức thay thế khi một biểu thức lỗi.

Ví dụ kiểm tra CIDR:

```hcl
variable "vpc_cidr" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = can(cidrhost(var.vpc_cidr, 0))
      error_message = "vpc_cidr phải là một CIDR IPv4 hợp lệ."
    }
  }
}
```

Tuy nhiên, nếu đây chỉ là kiểm tra định dạng input, variable validation thường phù hợp hơn:

```hcl
variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr phải là một CIDR IPv4 hợp lệ."
  }
}
```

Dùng `can` khi muốn biểu thức trả về boolean thay vì phát sinh lỗi đánh giá. Không dùng `try` để che mọi lỗi thành giá trị mặc định mà không có lý do; một điều kiện bảo vệ phải thất bại rõ ràng khi dữ liệu không đáp ứng yêu cầu.

## 8. Áp dụng precondition cho từng instance với `for_each`

Khi resource dùng `for_each`, precondition được đánh giá theo từng instance. Có thể sử dụng `each.key` và `each.value` để kiểm tra dữ liệu riêng của từng phần tử.

```hcl
variable "ingress_rules" {
  type = map(object({
    from_port = number
    to_port   = number
    protocol  = string
    cidr      = string
  }))
}

resource "aws_security_group_rule" "ingress" {
  for_each = var.ingress_rules

  type              = "ingress"
  from_port         = each.value.from_port
  to_port           = each.value.to_port
  protocol          = each.value.protocol
  cidr_blocks       = [each.value.cidr]
  security_group_id = var.security_group_id

  lifecycle {
    precondition {
      condition     = each.value.from_port <= each.value.to_port
      error_message = "Cổng bắt đầu phải nhỏ hơn hoặc bằng cổng kết thúc cho từng ingress rule."
    }
  }
}
```

Nếu một phần tử có khoảng cổng không hợp lệ, precondition của instance tương ứng sẽ thất bại. Tên key giúp người vận hành xác định rule nào cần sửa.

Với kiểm tra chỉ dựa trên cấu trúc input, có thể dùng variable validation để phát hiện lỗi sớm hơn. Precondition phù hợp khi điều kiện gắn với resource instance hoặc cần dữ liệu phụ thuộc chỉ có trong ngữ cảnh resource.

## 9. Áp dụng precondition với `count`

Resource dùng `count` có thể tham chiếu `count.index` trong precondition vì Terraform xác định số instance trước khi đánh giá điều kiện:

```hcl
variable "subnet_ids" {
  type = list(string)
}

resource "aws_instance" "worker" {
  count = length(var.subnet_ids)

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_ids[count.index]

  lifecycle {
    precondition {
      condition     = length(var.subnet_ids) > 0
      error_message = "Phải cung cấp ít nhất một subnet cho worker."
    }
  }
}
```

Ví dụ trên minh họa phạm vi instance. Vì `count = length(var.subnet_ids)`, khi list rỗng Terraform không tạo instance nào để đánh giá precondition. Do đó, điều kiện “phải có ít nhất một subnet” nên được đặt ở variable validation hoặc một kiểm tra ở module boundary, không chỉ dựa vào precondition của resource lặp.

Đây là điểm cần nhớ: precondition của resource không thể bảo vệ một thao tác không tồn tại khi `count = 0`. Hãy đặt điều kiện ở nơi luôn được đánh giá nếu nó phải đúng cho toàn bộ module.

## 10. Precondition trên data source

Data source đọc thông tin từ provider, thường trong plan nếu mọi đối số đã biết. Precondition trong `lifecycle` có thể kiểm tra tham số truy vấn hoặc điều kiện cần trước khi đọc.

Ví dụ chỉ cho phép truy vấn AMI từ owner đã phê duyệt:

```hcl
data "aws_ami" "application" {
  most_recent = true
  owners      = [var.ami_owner_id]

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }

  lifecycle {
    precondition {
      condition     = can(regex("^[0-9]{12}$", var.ami_owner_id))
      error_message = "ami_owner_id phải là AWS account ID gồm 12 chữ số."
    }
  }
}
```

Precondition xác nhận định dạng owner ID trước khi data source truy vấn. Nó không xác nhận owner đó thuộc danh sách tin cậy; danh sách tin cậy phải được cấu hình từ nguồn policy có thẩm quyền.

Nếu điều kiện cần kiểm tra kết quả trả về từ data source, hãy dùng postcondition hoặc một kiểm tra phù hợp sau khi data source đã đọc. Precondition chạy trước khi đọc nên không thể kiểm tra thuộc tính do chính lần đọc đó tạo ra.

## 11. Phân biệt precondition với postcondition

Precondition kiểm tra điều phải đúng trước thao tác; postcondition kiểm tra kết quả sau khi đối tượng đã được đọc hoặc thao tác.

Ví dụ, trước khi tạo load balancer, có thể yêu cầu ít nhất hai subnet ở các Availability Zone khác nhau. Sau khi tạo, có thể kiểm tra DNS name đã được provider trả về.

```hcl
resource "aws_lb" "application" {
  name               = var.load_balancer_name
  load_balancer_type = "application"
  subnets            = var.subnet_ids

  lifecycle {
    precondition {
      condition     = length(var.subnet_ids) >= 2
      error_message = "Application Load Balancer cần ít nhất hai subnet."
    }

    postcondition {
      condition     = self.dns_name != ""
      error_message = "Load balancer phải có DNS name sau khi được tạo."
    }
  }
}
```

`self` dùng trong postcondition để truy cập thuộc tính của chính resource. Không dùng `self` trong precondition của resource vì precondition được đánh giá trước khi Terraform xử lý các đối số và trạng thái của chính resource đó.

Nếu postcondition thất bại, resource có thể đã được tạo hoặc cập nhật. Terraform ngăn các resource downstream phụ thuộc tiếp tục, nhưng không tự động hoàn tác thao tác đã xảy ra. Vì vậy, điều kiện cần ngăn một thao tác ngay từ đầu phải đặt ở precondition.

## 12. Phân biệt precondition với `check` block

`check` block phù hợp cho các assertion tổng thể hoặc kiểm tra trạng thái hệ thống mà nhóm muốn quan sát trong quá trình plan/apply. Khi assertion trong check block thất bại, Terraform thường phát cảnh báo và tiếp tục thay vì chặn thao tác.

Ví dụ kiểm tra endpoint bằng provider HTTP:

```hcl
check "application_endpoint" {
  data "http" "application" {
    url = var.application_health_url
  }

  assert {
    condition     = data.http.application.status_code == 200
    error_message = "Application health endpoint chưa trả về HTTP 200."
  }
}
```

Kiểm tra này hữu ích để quan sát health của endpoint, nhưng không phải hàng rào chặn tạo resource. Nếu một điều kiện phải đúng để resource được phép triển khai, dùng precondition hoặc một cơ chế policy/approval có khả năng chặn tương ứng.

## 13. Thông điệp lỗi cần giúp người vận hành hành động

Một precondition tốt phải nói rõ:

- Điều kiện nào không đạt.
- Giá trị hoặc đối tượng nào cần kiểm tra.
- Vì sao điều kiện quan trọng.
- Người vận hành nên sửa input, provider hay dependency nào.

Thông điệp quá chung:

```hcl
precondition {
  condition     = var.environment == "production"
  error_message = "Invalid configuration."
}
```

Thông điệp hữu ích hơn:

```hcl
precondition {
  condition     = var.environment != "production" || var.enable_encryption
  error_message = "Production yêu cầu enable_encryption=true; hãy kiểm tra file tfvars và policy môi trường."
}
```

Không đưa secret, token, private key hoặc dữ liệu nhạy cảm vào `error_message`. Thông điệp có thể xuất hiện trong terminal, CI log và pull request check.

## 14. Những giới hạn cần hiểu

Precondition là kiểm tra trong quá trình đánh giá Terraform, không phải transaction lock đối với toàn bộ hệ thống.

Các giới hạn chính:

- Điều kiện chỉ kiểm tra những dữ liệu mà Terraform có thể truy cập trong graph.
- Giá trị unknown có thể khiến đánh giá bị trì hoãn.
- Thay đổi ngoài Terraform sau khi plan được tạo có thể làm giả định không còn đúng.
- Precondition không thay thế IAM, SCP, policy engine hoặc kiểm soát cloud account.
- Precondition không bảo đảm provider API sẽ chấp nhận thao tác.
- Precondition không tự hoàn tác thao tác khác đã thực hiện trước đó.
- Điều kiện tham chiếu resource khác có thể tạo dependency hoặc cycle.
- Một precondition đặt trên resource có `count = 0` không được đánh giá cho instance nào.

Với môi trường production, cần kết hợp precondition với saved plan được review, backend locking, approval gate, credential riêng và policy ở nền tảng cloud.

### Plan có thể trở nên cũ

Nếu precondition dựa trên dữ liệu đọc ở plan, trạng thái bên ngoài có thể thay đổi trong khoảng thời gian chờ approval. Saved plan gắn với state và dữ liệu đã được đánh giá tại thời điểm tạo plan; nó không phải khóa toàn bộ remote infrastructure.

Nếu có thay đổi quan trọng giữa plan và apply, hãy tạo plan mới, review lại điều kiện và approval. Không dùng saved plan cũ khi đã biết giả định môi trường không còn đúng.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Precondition không ngăn lỗi input sớm | Điều kiện thuần túy của biến được đặt ở resource thay vì variable validation. | Chuyển kiểm tra input sang `validation` ở variable. |
| Điều kiện luôn unknown trong plan | Biểu thức phụ thuộc thuộc tính chỉ có sau apply. | Xác định liệu điều kiện có thể kiểm tra bằng input hoặc data source sớm hơn không. |
| Dùng `self` trong precondition | Nhầm precondition với postcondition. | Dùng input hoặc reference tới resource khác; chỉ dùng `self` trong postcondition. |
| Không có lỗi dù list rỗng | Resource dùng `count = 0`, không có instance để đánh giá precondition. | Đặt điều kiện ở variable validation hoặc module-level check phù hợp. |
| Plan bị cycle | Precondition tham chiếu resource phụ thuộc ngược lại resource đang kiểm tra. | Tách dependency, dùng dữ liệu nền độc lập hoặc chuyển kiểm tra lên ranh giới module. |
| Thông điệp lỗi không hữu ích | `error_message` quá chung hoặc không chỉ ra hành động. | Viết thông điệp nêu input/resource và bước khắc phục. |
| Dùng `check` để chặn apply | Check assertion thất bại thường chỉ tạo warning. | Dùng precondition cho điều kiện bắt buộc hoặc policy gate có khả năng chặn. |
| Precondition đạt nhưng provider vẫn từ chối | Điều kiện chỉ kiểm tra một giả định, không xác nhận mọi quy tắc API/quota/quyền. | Xử lý diagnostic provider và bổ sung kiểm tra/policy cần thiết. |
| Apply dùng plan cũ sau khi môi trường thay đổi | Giả định được kiểm tra ở plan đã stale. | Tạo plan mới và review lại trước apply. |

## 16. Quy trình thiết kế precondition

1. **Xác định rủi ro:** thao tác nào sẽ nguy hiểm nếu một giả định không đúng?
2. **Chọn chủ thể:** điều kiện thuộc input, resource, data source hay toàn hệ thống?
3. **Chọn cơ chế:** variable validation, precondition, postcondition hay check block.
4. **Xác định nguồn dữ liệu:** biến, local, data source hoặc resource upstream nào cung cấp giá trị?
5. **Kiểm tra thời điểm:** điều kiện có biết được ở plan không, hay sẽ unknown đến apply?
6. **Viết biểu thức rõ:** trả về boolean, xử lý null/unknown và tránh che lỗi.
7. **Viết error message:** giải thích nguyên nhân và hành động khắc phục.
8. **Kiểm tra dependency graph:** tránh cycle và dependency quá rộng.
9. **Kiểm thử hai nhánh:** điều kiện đúng phải cho phép plan; điều kiện sai phải dừng với thông điệp mong đợi.
10. **Review giới hạn:** xác nhận precondition không thay thế quyền IAM, policy hoặc provider validation.
11. **Theo dõi sau triển khai:** lưu plan và lỗi điều kiện trong audit trail theo chính sách.

## 17. Kiểm thử precondition

Không chỉ kiểm tra trường hợp thành công. Mỗi precondition nên có ít nhất một trường hợp đạt và một trường hợp không đạt.

Ví dụ kiểm thử logic cho VPC account guard:

| Trường hợp | Account thực tế | Account mong đợi | Kết quả |
| --- | --- | --- | --- |
| Đúng account | `111122223333` | `111122223333` | Precondition đạt. |
| Sai account | `444455556666` | `111122223333` | Precondition thất bại và dừng thao tác. |
| Thiếu account ID mong đợi | `111122223333` | Rỗng | Input validation nên thất bại trước. |

Với Terraform test framework (Terraform 1.6 trở lên), có thể xây test case dùng fixture hoặc mock provider để xác minh điều kiện đạt và thất bại. Cần bảo đảm test xác nhận hành vi chặn đúng đối tượng, không chỉ xác nhận biểu thức HCL có thể parse.

### Checklist kiểm thử

- Test với giá trị hợp lệ.
- Test với giá trị sai có chủ đích.
- Test với giá trị null/rỗng nếu kiểu dữ liệu cho phép.
- Test với dữ liệu unknown nếu graph có thể tạo tình huống đó.
- Xác nhận thông điệp lỗi có thể hành động.
- Xác nhận resource không được tạo/cập nhật khi precondition thất bại.
- Xác nhận các resource không liên quan không bị phụ thuộc quá rộng.
- Test khi dùng `count` hoặc `for_each` với nhiều instance.

## 18. Ví dụ tổng hợp: chỉ tạo database khi điều kiện môi trường đạt

Giả sử database production chỉ được tạo khi:

- Provider đang dùng đúng account.
- Encryption được bật.
- Subnet group thuộc đúng VPC.
- Có ít nhất hai subnet private.

Ví dụ cấu hình:

```hcl
data "aws_caller_identity" "current" {}

data "aws_subnet" "private" {
  for_each = toset(var.private_subnet_ids)
  id       = each.value
}

resource "aws_db_subnet_group" "application" {
  name       = "application-${var.environment}"
  subnet_ids = var.private_subnet_ids

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "Database chỉ được tạo trong account đã khai báo cho môi trường này."
    }

    precondition {
      condition     = var.environment != "production" || var.storage_encrypted
      error_message = "Database production bắt buộc bật storage_encrypted."
    }

    precondition {
      condition     = length(var.private_subnet_ids) >= 2
      error_message = "Database subnet group cần ít nhất hai private subnet."
    }
  }
}
```

Để xác nhận mỗi subnet thuộc VPC mong đợi, có thể bổ sung điều kiện phù hợp dựa trên data source `aws_subnet.private` và đảm bảo biểu thức xử lý đúng collection. Ví dụ:

```hcl
resource "aws_db_subnet_group" "application" {
  name       = "application-${var.environment}"
  subnet_ids = var.private_subnet_ids

  lifecycle {
    precondition {
      condition = alltrue([
        for subnet in data.aws_subnet.private : subnet.vpc_id == var.expected_vpc_id
      ])
      error_message = "Tất cả private subnet phải thuộc expected_vpc_id."
    }
  }
}
```

Đây là hai đoạn minh họa cùng ý tưởng; trong cấu hình thật, hợp nhất các điều kiện vào một resource block duy nhất và xác nhận input/data source có cùng tập subnet. Ngoài ra, cần kiểm tra quota, engine version, backup retention và các yêu cầu database khác bằng validation/policy phù hợp.

## 19. Checklist review trước khi đưa precondition vào module

**Mục đích**

- Rủi ro nào được ngăn chặn?
- Điều kiện có thực sự phải đúng trước thao tác không?
- Có nên dùng variable validation thay vì precondition không?

**Biểu thức**

- `condition` có trả về boolean rõ ràng không?
- Có xử lý null, collection rỗng và unknown phù hợp không?
- Có tham chiếu đúng provider alias/account/region không?
- Có vô tình tham chiếu `self` trong precondition không?

**Dependency**

- Điều kiện có tạo dependency hợp lý không?
- Có nguy cơ cycle hoặc dependency quá rộng không?
- Giá trị có biết được ở plan hay phải chờ apply?

**Thông điệp và kiểm thử**

- Error message có chỉ rõ điều kiện thất bại và cách khắc phục không?
- Có test trường hợp đúng và sai không?
- Có xác nhận thao tác được bảo vệ thực sự bị chặn không?
- Có kiểm tra trường hợp nhiều instance với `count`/`for_each` không?

**Vận hành**

- Precondition có được kết hợp với IAM và policy phù hợp không?
- Saved plan có được review và tạo lại khi giả định thay đổi không?
- Log có tránh chứa secret hoặc thông tin nhạy cảm không?

## Kết luận

`precondition` giúp đặt điều kiện bắt buộc ngay cạnh resource hoặc data source cần được bảo vệ. Terraform đánh giá điều kiện trước khi tiếp tục thao tác được bảo vệ; nếu điều kiện sai, nó dừng với thông điệp do nhóm định nghĩa. Hãy dùng variable validation cho input thuần túy, precondition cho giả định cần đúng trước thao tác, postcondition cho kết quả sau thao tác và `check` block cho kiểm tra tổng thể không mang tính chặn. Điều kiện cần có nguồn dữ liệu rõ, xử lý unknown hợp lý, không tạo dependency cycle và được kiểm thử ở cả nhánh thành công lẫn thất bại. Precondition là một lớp bảo vệ trong Terraform; nó cần đi cùng IAM, policy, review plan và kiểm soát triển khai để bảo vệ hạ tầng production.
