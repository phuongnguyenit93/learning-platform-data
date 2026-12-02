# Dùng dynamic block cho các nested block lặp lại

Trong Terraform, một resource đôi khi có nhiều nested block cùng loại. Ví dụ, security group có nhiều quy tắc ingress, listener có nhiều hành động, hoặc một cấu hình dịch vụ có nhiều mục con. Nếu viết từng block thủ công, cấu hình sẽ dài và khó mở rộng khi số lượng phần tử thay đổi.

**dynamic block** cho phép Terraform sinh các nested block từ một collection như list, map hoặc set. Bạn mô tả cấu trúc block một lần trong phần **content**, rồi dùng **for_each** để tạo số lượng block tương ứng với dữ liệu đầu vào. Cách này giúp cấu hình HCL ngắn gọn, nhất quán và phù hợp với module cần hỗ trợ nhiều biến thể hạ tầng.

Bài học tập trung vào cách khai báo dynamic block, cách dùng iterator và content, cách sinh block tùy chọn hoặc lồng nhau, và cách chọn giữa dynamic block với **for_each** trên resource. Ví dụ chính sử dụng AWS security group để tạo nhiều quy tắc ingress từ một map đầu vào.

## 1. Nested block và dynamic block

Một số resource có các nested block được lặp lại bên trong. Chúng là một phần schema của resource do provider định nghĩa.

Ví dụ, resource security group có thể chứa nhiều block **ingress**:

~~~hcl
resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group cho ứng dụng"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTP từ mạng nội bộ"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }

  ingress {
    description = "HTTPS từ mạng nội bộ"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
~~~

Hai block **ingress** có cùng cấu trúc nhưng khác giá trị. Khi số quy tắc tăng, việc lặp thủ công dễ gây sai lệch hoặc bỏ sót thuộc tính.

Dynamic block thay phần lặp thủ công bằng một collection:

~~~hcl
dynamic "ingress" {
  for_each = var.ingress_rules

  content {
    from_port = ingress.value.from_port
    to_port   = ingress.value.to_port
    protocol  = ingress.value.protocol
  }
}
~~~

Terraform duyệt từng phần tử trong **var.ingress_rules** và sinh một block **ingress** cho mỗi phần tử. Tên trong **dynamic "ingress"** phải là loại nested block mà resource cha hỗ trợ.

Dynamic block không tạo một resource độc lập. Những block được sinh ra thuộc cấu hình của resource cha và được provider xử lý theo schema của resource đó.

## 2. Cấu trúc và các thành phần của dynamic block

Cú pháp tổng quát:

~~~hcl
dynamic "BLOCK_TYPE" {
  for_each = COLLECTION
  iterator = ITERATOR_NAME
  labels   = LABEL_EXPRESSIONS

  content {
    # Các arguments và nested block của BLOCK_TYPE
  }
}
~~~

Trong đó:

- **BLOCK_TYPE** là tên nested block được provider hỗ trợ.
- **for_each** là collection mà Terraform duyệt để sinh block.
- **iterator** đặt tên cho đối tượng đại diện phần tử đang được xử lý.
- **labels** cung cấp nhãn cho block nếu schema của nested block yêu cầu.
- **content** mô tả nội dung của mỗi block được sinh.

Trong nhiều trường hợp, chỉ cần **for_each** và **content**. **iterator** và **labels** được dùng khi cần làm rõ phạm vi hoặc đáp ứng schema có nhãn.

### 2.1. for_each xác định số lượng block

**for_each** có thể nhận list, tuple, set, map hoặc object tương thích. Mỗi phần tử tạo một block.

Ví dụ với list:

Các ví dụ dưới đây đặt dynamic block trong **aws_security_group**, resource có schema hỗ trợ block **ingress**.

~~~hcl
variable "vpc_id" {
  type = string
}

variable "allowed_ports" {
  type    = list(number)
  default = [80, 443, 8080]
}

resource "aws_security_group" "example" {
  name   = "example-sg"
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.allowed_ports

    content {
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }
  }
}
~~~

Với ba phần tử trong list, Terraform sinh ba block **ingress**. Ở đây mỗi phần tử là một số nên có thể dùng trực tiếp **ingress.value**.

Ví dụ với map:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "rule_ports" {
  type = map(number)

  default = {
    http  = 80
    https = 443
  }
}

resource "aws_security_group" "example" {
  name   = "example-sg"
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.rule_ports

    content {
      description = ingress.key
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }
  }
}
~~~

Map cho phép sử dụng **ingress.key** làm tên hoặc mô tả quy tắc, còn **ingress.value** chứa số cổng.

### 2.2. Iterator mặc định

Nếu không khai báo **iterator**, Terraform dùng tên của dynamic block làm tên iterator. Với **dynamic "ingress"**, có thể truy cập:

- **ingress.key**: khóa hoặc chỉ số của phần tử.
- **ingress.value**: giá trị của phần tử.

Khi collection là map, **key** là khóa. Khi là list hoặc tuple, **key** là chỉ số. Với set, **key** và **value** có cùng giá trị.

Nên dùng iterator tường minh khi block phức tạp hoặc có nhiều dynamic block lồng nhau. Điều này giúp phân biệt rõ phần tử hiện tại ở từng cấp.

### 2.3. Đặt tên iterator bằng iterator

Ví dụ đổi tên iterator thành **rule**:

~~~hcl
dynamic "ingress" {
  for_each = var.ingress_rules
  iterator = rule

  content {
    from_port = rule.value.from_port
    to_port   = rule.value.to_port
    protocol  = rule.value.protocol
  }
}
~~~

Tên iterator chỉ có hiệu lực trong dynamic block tương ứng và phần **content** của nó. Có thể chọn tên gần với ý nghĩa dữ liệu như **rule**, **listener**, **volume** hoặc **environment_variable**.

### 2.4. content mô tả từng block được sinh

Khối **content** chứa các arguments và nested block hợp lệ của loại block đang sinh. Nội dung được đánh giá cho từng phần tử trong collection.

Ví dụ:

~~~hcl
dynamic "ingress" {
  for_each = var.ingress_rules
  iterator = rule

  content {
    description = rule.value.description
    from_port   = rule.value.from_port
    to_port     = rule.value.to_port
    protocol    = rule.value.protocol
    cidr_blocks = rule.value.cidr_blocks
  }
}
~~~

Nếu map có hai phần tử, Terraform đánh giá phần **content** hai lần, mỗi lần với **rule.value** khác nhau. Các thuộc tính trong content vẫn phải tuân thủ kiểu và quy tắc mà provider định nghĩa cho nested block.

Dynamic block không cho phép viết tùy ý một schema mới. Nếu provider không hỗ trợ block hoặc argument được khai báo trong **content**, Terraform sẽ báo lỗi khi validate hoặc plan.

## 3. Ví dụ thực tế: sinh nhiều quy tắc ingress

Giả sử ứng dụng có các endpoint HTTP, HTTPS và cổng quản trị nội bộ. Thay vì viết nhiều block ingress, ta định nghĩa một map chứa cấu hình từng quy tắc.

### 3.1. Khai báo biến đầu vào

Tệp **variables.tf**:

~~~hcl
variable "vpc_id" {
  description = "VPC ID chứa security group"
  type        = string
}

variable "ingress_rules" {
  description = "Các quy tắc ingress theo tên"
  type = map(object({
    description = string
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  default = {
    http = {
      description = "HTTP từ mạng ứng dụng"
      from_port   = 80
      to_port     = 80
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }

    https = {
      description = "HTTPS từ mạng ứng dụng"
      from_port   = 443
      to_port     = 443
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }

    admin = {
      description = "SSH từ subnet quản trị"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = ["10.30.5.0/24"]
    }
  }
}
~~~

Mỗi khóa map là tên logic của quy tắc. Object tương ứng cung cấp mô tả, cổng bắt đầu, cổng kết thúc, giao thức và dải CIDR được phép.

Dùng **map(object(...))** giúp Terraform kiểm tra cấu trúc đầu vào. Nếu một quy tắc thiếu thuộc tính bắt buộc hoặc có kiểu không phù hợp, lỗi sẽ xuất hiện trước khi provider thực hiện thay đổi hạ tầng.

### 3.2. Sinh nested block bằng dynamic

Tệp **main.tf**:

~~~hcl
resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group cho ứng dụng"
  vpc_id      = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules
    iterator = rule

    content {
      description = rule.value.description
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      protocol    = rule.value.protocol
      cidr_blocks = rule.value.cidr_blocks
    }
  }

  tags = {
    Name      = "application-sg"
    ManagedBy = "terraform"
  }
}
~~~

Terraform sinh ba block ingress tương ứng với các khóa **http**, **https** và **admin**. Các block này là thành phần bên trong **aws_security_group.application**.

Số lượng quy tắc thay đổi theo dữ liệu đầu vào. Khi thêm một khóa vào **ingress_rules**, cấu hình sinh thêm một nested block; khi xóa khóa, block tương ứng không còn trong cấu hình mong muốn và plan sẽ phản ánh thay đổi đối với security group.

Ví dụ này minh họa cách khai báo inline ingress block trong AWS security group. Trong dự án thực tế, cần chọn một mô hình quản lý quy tắc security group nhất quán theo tài liệu phiên bản AWS provider đang dùng; tránh quản lý cùng một quy tắc đồng thời bằng inline block và resource rule độc lập.

### 3.3. Truyền dữ liệu từ tệp tfvars

Tệp **terraform.tfvars** có thể ghi đè map mặc định:

~~~hcl
vpc_id = "vpc-0123456789abcdef0"

ingress_rules = {
  web = {
    description = "HTTP từ load balancer subnet"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["10.40.0.0/20"]
  }

  tls = {
    description = "HTTPS từ mạng đối tác"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["192.0.2.0/24"]
  }
}
~~~

Terraform chỉ sinh hai nested block từ map mới này. Dữ liệu minh họa cần được thay bằng VPC ID và CIDR phù hợp với môi trường triển khai thực tế.

## 4. Lọc phần tử trước khi sinh block

Không phải mọi phần tử đầu vào đều cần sinh nested block. Có thể thêm điều kiện **if** trong biểu thức **for** để lọc collection trước khi truyền cho **for_each**.

Ví dụ biến đầu vào có trường **enabled**:

~~~hcl
variable "ingress_rules" {
  type = map(object({
    enabled     = bool
    description = string
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  default = {
    http = {
      enabled     = true
      description = "HTTP"
      from_port   = 80
      to_port     = 80
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }

    debug = {
      enabled     = false
      description = "Cổng debug"
      from_port   = 9000
      to_port     = 9000
      protocol    = "tcp"
      cidr_blocks = ["10.30.0.0/16"]
    }
  }
}
~~~

Có thể lọc các quy tắc đã bật:

~~~hcl
dynamic "ingress" {
  for_each = {
    for name, rule in var.ingress_rules :
    name => rule
    if rule.enabled
  }

  iterator = rule

  content {
    description = rule.value.description
    from_port   = rule.value.from_port
    to_port     = rule.value.to_port
    protocol    = rule.value.protocol
    cidr_blocks = rule.value.cidr_blocks
  }
}
~~~

Biểu thức **for** tạo map mới chỉ chứa phần tử có **enabled = true**. Dynamic block chỉ sinh nested block cho những phần tử còn lại.

Cách lọc này hữu ích khi một module hỗ trợ nhiều cấu hình nhưng một môi trường chỉ bật một phần. Điều kiện nên đơn giản và có tên thuộc tính rõ ràng để người review dễ xác định block nào sẽ được tạo.

## 5. Sinh block tùy chọn: không có hoặc có một block

Một số resource có nested block tùy chọn. Có thể dùng dynamic block với collection rỗng hoặc list một phần tử để điều khiển việc sinh block.

Ví dụ biến **health_check** có thể là null hoặc một object:

~~~hcl
variable "health_check" {
  description = "Cấu hình health check tùy chọn"
  type = object({
    path                = string
    healthy_threshold   = number
    unhealthy_threshold = number
    timeout             = number
    interval            = number
  })
  default = null
}
~~~

Dùng dynamic block để sinh 0 hoặc 1 nested block:

Đặt đoạn dynamic block này bên trong resource có schema định nghĩa nested block **health_check**.

~~~hcl
dynamic "health_check" {
  for_each = var.health_check == null ? [] : [var.health_check]
  iterator = check

  content {
    path                = check.value.path
    healthy_threshold   = check.value.healthy_threshold
    unhealthy_threshold = check.value.unhealthy_threshold
    timeout             = check.value.timeout
    interval            = check.value.interval
  }
}
~~~

Nếu **var.health_check** là **null**, biểu thức trả về list rỗng và không có block nào được sinh. Nếu có object, biểu thức trả về list một phần tử và dynamic block sinh một block **health_check**.

Mẫu này có thể áp dụng cho các nested block tùy chọn như cấu hình health check, encryption, logging hoặc một nhóm tham số phụ thuộc schema của provider.

Không truyền **null** trực tiếp vào **for_each**. Hãy chuẩn hóa thành collection rỗng khi không có phần tử, hoặc dùng list một phần tử khi có cấu hình.

## 6. Dynamic block lồng nhau

Một nested block có thể chứa một nested block khác cũng được lặp lại. Khi đó có thể đặt một dynamic block bên trong **content** của dynamic block bên ngoài.

Ví dụ khái quát dưới đây minh họa cấu trúc cho một resource provider có block **listener** chứa các block **target**. Tên block và arguments phải được điều chỉnh theo schema của resource thực tế:

~~~hcl
dynamic "listener" {
  for_each = var.listeners
  iterator = listener

  content {
    port     = listener.value.port
    protocol = listener.value.protocol

    dynamic "target" {
      for_each = listener.value.targets
      iterator = target

      content {
        arn    = target.value.arn
        weight = target.value.weight
      }
    }
  }
}
~~~

Có hai phạm vi iterator:

- **listener.value** là object listener đang được xử lý.
- **target.value** là target hiện tại thuộc listener đó.

Iterator bên trong không thay thế iterator bên ngoài. Có thể tiếp tục truy cập **listener.value** trong block con để lấy dữ liệu từ phần tử cha.

### 6.1. Khai báo dữ liệu lồng nhau

Một biến có thể mô tả cấu trúc tương ứng:

~~~hcl
variable "listeners" {
  type = map(object({
    port     = number
    protocol = string

    targets = list(object({
      arn    = string
      weight = number
    }))
  }))
}
~~~

Dữ liệu ví dụ:

~~~hcl
listeners = {
  https = {
    port     = 443
    protocol = "HTTPS"

    targets = [
      {
        arn    = "arn:aws:elasticloadbalancing:ap-southeast-1:111122223333:targetgroup/app-a/0123456789abcdef"
        weight = 70
      },
      {
        arn    = "arn:aws:elasticloadbalancing:ap-southeast-1:111122223333:targetgroup/app-b/abcdef0123456789"
        weight = 30
      }
    ]
  }
}
~~~

Một listener được sinh ra, bên trong có hai target. Việc lồng dynamic block giúp biểu diễn cấu hình có nhiều cấp dữ liệu, nhưng cũng làm HCL phức tạp hơn.

Chỉ dùng dynamic block lồng nhau khi schema của provider thực sự có các nested block tương ứng và số lượng phần tử cần thay đổi theo input. Nếu cấu trúc quá sâu, cân nhắc tách module hoặc chuẩn hóa dữ liệu đầu vào thành các phần nhỏ có tên rõ ràng.

## 7. Dùng labels khi nested block có nhãn

Một số nested block trong HCL sử dụng nhãn (labels) bên cạnh tên block. Khi schema yêu cầu nhãn, dynamic block có thể đặt giá trị bằng thuộc tính **labels**.

Cấu trúc:

~~~hcl
dynamic "BLOCK_TYPE" {
  for_each = var.items
  iterator = item
  labels   = [item.key]

  content {
    # Arguments của block
  }
}
~~~

Ví dụ trên chỉ minh họa cú pháp. Block type thực tế phải được provider định nghĩa là block có số lượng nhãn phù hợp. Nếu schema không yêu cầu nhãn, không cần khai báo **labels**.

Biểu thức **labels** được đánh giá cho từng phần tử. Có thể sử dụng iterator để lấy khóa hoặc giá trị làm nhãn. Nhãn phải có kiểu string và số lượng phải khớp với schema của block.

## 8. Khác biệt giữa dynamic block và for_each trên resource

Cả dynamic block và **for_each** trên resource đều duyệt collection, nhưng tạo ra những kết quả khác nhau.

| Tiêu chí | dynamic block | for_each trên resource |
|---|---|---|
| Mục tiêu | Sinh nested block bên trong resource hoặc data block | Tạo nhiều resource instance độc lập |
| Địa chỉ Terraform | Không tạo resource address riêng cho từng nested block | Mỗi instance có địa chỉ riêng chứa khóa |
| State | Là một phần trạng thái của resource cha theo schema provider | Mỗi resource instance được theo dõi theo địa chỉ riêng |
| Lifecycle | Tuân theo vòng đời resource cha và schema provider | Có thể quản lý từng instance resource theo địa chỉ |
| Dữ liệu lặp | Cấu hình block con như ingress, setting, action | Các đối tượng như EC2, bucket, subnet |
| Thay đổi một phần tử | Terraform cập nhật cấu hình của resource cha theo schema | Terraform có thể tạo, cập nhật hoặc xóa instance tương ứng |

Ví dụ **for_each** trên resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  for_each = var.log_buckets

  bucket = each.value.bucket_name

  tags = {
    Name = each.key
  }
}
~~~

Mỗi bucket có địa chỉ riêng như **aws_s3_bucket.logs["application"]**. Đây là các resource độc lập.

Ngược lại, dynamic block:

~~~hcl
resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules

    content {
      from_port   = ingress.value.from_port
      to_port     = ingress.value.to_port
      protocol    = ingress.value.protocol
      cidr_blocks = ingress.value.cidr_blocks
    }
  }
}
~~~

Các ingress rule không có địa chỉ resource độc lập. Chúng là nested block của **aws_security_group.application**.

Hãy chọn dynamic block khi provider định nghĩa một nested block có thể lặp. Chọn **for_each** trên resource khi mỗi phần tử là một đối tượng hạ tầng cần được quản lý độc lập.

## 9. Giới hạn của dynamic block

Dynamic block hữu ích nhưng không thể thay thế mọi cấu trúc HCL.

### 9.1. Chỉ sinh nested block được provider hỗ trợ

Dynamic block phải có tên khớp với một nested block trong schema của resource, data source hoặc provider block. Không thể dùng dynamic block để tạo một argument tùy ý.

Nếu provider định nghĩa **ingress** là nested block, có thể sinh **dynamic "ingress"**. Nếu provider chỉ định nghĩa **tags** là một map argument, cần gán map trực tiếp:

~~~hcl
tags = {
  Environment = var.environment
  ManagedBy   = "terraform"
}
~~~

Không dùng dynamic block để tạo các khóa map trong **tags**.

### 9.2. Không sinh meta-argument như lifecycle hoặc depends_on

Terraform phải xử lý một số meta-argument trước khi có thể mở rộng dynamic block. Vì vậy, dynamic block không thể được dùng để sinh các cấu trúc như **lifecycle**, **provisioner** hoặc **depends_on**.

Ví dụ, không thể tạo nhiều lifecycle block theo từng phần tử bằng cách viết:

~~~hcl
dynamic "lifecycle" {
  for_each = var.lifecycle_rules

  content {
    prevent_destroy = lifecycle.value.prevent_destroy
  }
}
~~~

Cấu trúc này không hợp lệ vì **lifecycle** là meta-argument được Terraform xử lý đặc biệt, không phải nested block thông thường mà dynamic block có thể sinh.

### 9.3. Không tạo resource address riêng

Một block được sinh không thể được quản lý bằng lệnh như **terraform state show** với địa chỉ độc lập của từng phần tử. Nếu cần import, di chuyển, thay thế hoặc áp dụng lifecycle riêng cho từng phần tử, hãy cân nhắc chuyển chúng thành resource độc lập nếu provider hỗ trợ.

### 9.4. Collection cần có cấu trúc phù hợp

Dữ liệu đầu vào nên có kiểu rõ ràng và phù hợp schema. Nếu một phần tử thiếu thuộc tính bắt buộc hoặc truyền sai kiểu, Terraform sẽ báo lỗi khi đánh giá cấu hình hoặc provider kiểm tra block.

Nên dùng **map(object(...))** hoặc **list(object(...))** thay cho dữ liệu không có cấu trúc rõ ràng. Kiểu dữ liệu cụ thể giúp phát hiện lỗi sớm và làm giao diện module dễ sử dụng.

### 9.5. Giữ collection xác định được khi lập plan

Số lượng và cấu trúc block cần được xác định đủ để Terraform lập kế hoạch. Nếu collection phụ thuộc vào dữ liệu chỉ biết sau apply, Terraform có thể không mở rộng được cấu trúc như mong muốn hoặc phải trì hoãn các thao tác liên quan.

Ưu tiên lấy tập phần tử từ biến đầu vào, local value hoặc dữ liệu đã có ở plan. Giá trị của từng thuộc tính bên trong block vẫn có thể phụ thuộc vào resource khác, nhưng tập block và nhãn cần rõ ràng để Terraform lập kế hoạch.

## 10. Thứ tự phần tử và tính ổn định của cấu hình

Dynamic block duyệt collection để sinh block. Cách collection được định nghĩa ảnh hưởng tới thứ tự:

- List và tuple có thứ tự phần tử.
- Map có khóa và Terraform sử dụng thứ tự khóa xác định khi duyệt.
- Set không cam kết thứ tự nghiệp vụ; không nên dựa vào vị trí của phần tử trong set.

Nếu thứ tự nested block có ý nghĩa với provider, dùng list để biểu diễn thứ tự đó. Nếu phần tử được định danh bằng tên và thứ tự không quan trọng, map thường dễ đọc hơn.

Không dùng index của list như định danh bền vững nếu phần tử có thể thêm hoặc xóa ở giữa. Dynamic block không tạo resource address riêng, nhưng việc thay đổi danh sách vẫn có thể làm provider cập nhật cấu hình resource cha.

## 11. Kiểm tra dữ liệu trước khi sinh block

Nên xác thực input trước khi đưa vào dynamic block. Ví dụ kiểm tra port nằm trong khoảng hợp lệ:

~~~hcl
variable "ingress_rules" {
  type = map(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  validation {
    condition = alltrue([
      for rule in values(var.ingress_rules) :
      rule.from_port >= 0 &&
      rule.from_port <= 65535 &&
      rule.to_port >= rule.from_port &&
      rule.to_port <= 65535
    ])

    error_message = "Mỗi quy tắc ingress phải có cổng từ 0 đến 65535 và to_port không nhỏ hơn from_port."
  }
}
~~~

Validation kiểm tra các quy tắc có thể xác định từ dữ liệu đầu vào. Provider và nền tảng vẫn có thể áp dụng thêm giới hạn riêng, ví dụ giao thức hoặc CIDR được phép.

Có thể kiểm tra chuỗi giao thức và map rỗng bằng validation riêng:

~~~hcl
variable "ingress_rules" {
  type = map(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  validation {
    condition = alltrue([
      for rule in values(var.ingress_rules) :
      contains(["tcp", "udp", "icmp"], rule.protocol)
    ])

    error_message = "protocol phải là tcp, udp hoặc icmp trong module này."
  }
}
~~~

Danh sách giao thức hợp lệ phụ thuộc mục tiêu cấu hình và provider. Hãy chọn tập giá trị theo yêu cầu thực tế thay vì sao chép một danh sách chung cho mọi môi trường.

## 12. Lỗi thường gặp khi dùng dynamic block

### Dùng sai tên nested block

Tên sau **dynamic** phải khớp schema provider. Nếu resource không hỗ trợ block **ingress**, Terraform không thể sinh block đó dù HCL đúng cú pháp.

### Tham chiếu nhầm iterator

Nếu khai báo **iterator = rule** nhưng trong content lại dùng **ingress.value**, biểu thức không trỏ tới iterator đã định nghĩa. Dùng một tên nhất quán trong toàn bộ content.

### Bỏ qua khác biệt giữa key và value

Với map, **key** là khóa và **value** là object hoặc giá trị. Với list, **key** là chỉ số. Xác định đúng cấu trúc đầu vào trước khi dùng iterator.

### Truyền null vào for_each

Collection null không phải tập block rỗng. Dùng biểu thức điều kiện để chuyển null thành **[]** hoặc map rỗng trước khi lặp.

### Dùng dynamic block để tạo resource độc lập

Dynamic block chỉ sinh nested block. Nếu mỗi phần tử cần địa chỉ, lifecycle hoặc import riêng, hãy dùng resource block với **for_each**.

### Sinh quá nhiều block không cần thiết

Một dynamic block với nhiều điều kiện lồng nhau có thể khó đọc. Tách dữ liệu thành local value hoặc module con, đặt tên trường rõ ràng và giữ logic lọc đơn giản.

### Bỏ qua schema và phiên bản provider

Nested block có thể thay đổi theo phiên bản provider. Luôn kiểm tra tài liệu đúng phiên bản đã khóa trong **.terraform.lock.hcl** và chạy **terraform validate**.

### Dùng dynamic block cho argument dạng collection

Nếu schema yêu cầu list, set hoặc map argument, gán trực tiếp collection. Dynamic block chỉ dành cho nested block, không phải cú pháp thay thế cho mọi cấu trúc lặp.

## 13. Quy trình triển khai dynamic block

Khi cần chuyển cấu hình lặp thủ công sang dynamic block, thực hiện theo trình tự:

1. Xác định nested block trong schema của resource hoặc data source.
2. Xác định phần dữ liệu nào thay đổi giữa các block.
3. Thiết kế biến đầu vào thành list, map hoặc object có kiểu cụ thể.
4. Chọn iterator có tên rõ ràng.
5. Viết một **content** đại diện cho một nested block hợp lệ.
6. Dùng biểu thức lọc hoặc collection rỗng nếu cần block tùy chọn.
7. Kiểm tra các block lồng nhau và nhãn nếu schema yêu cầu.
8. Chạy **terraform fmt** và **terraform validate**.
9. Chạy **terraform plan** để kiểm tra số block và giá trị provider nhận được.
10. Review thay đổi trên resource cha trước khi apply.

Trong review, cần kiểm tra cả trường hợp collection rỗng, chỉ có một phần tử và nhiều phần tử. Điều này giúp phát hiện lỗi khi module được sử dụng ở các môi trường khác nhau.

## 14. Ghi nhớ

Dynamic block sinh nested block theo một collection. **for_each** xác định số phần tử, **iterator** đại diện phần tử hiện tại và **content** mô tả block được sinh. Có thể dùng **labels** khi schema yêu cầu, lọc phần tử bằng biểu thức **for**, tạo block tùy chọn từ list rỗng hoặc một phần tử, và lồng dynamic block khi provider có nested schema nhiều cấp.

Dynamic block khác **for_each** trên resource: nó không tạo resource address riêng và không cung cấp lifecycle độc lập cho từng block. Chỉ dùng nó cho nested block mà provider hỗ trợ; với đối tượng hạ tầng độc lập, hãy khai báo resource riêng. Kiểu dữ liệu đầu vào rõ ràng, iterator dễ hiểu và plan được review cẩn thận sẽ giúp cấu hình động dễ bảo trì hơn.
