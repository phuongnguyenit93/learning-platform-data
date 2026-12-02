# Cú pháp block, argument, label, comment và biểu thức trong HCL

## 1. HCL trong cấu hình Terraform

HCL (HashiCorp Configuration Language) là ngôn ngữ cấu hình mà Terraform sử dụng để mô tả hạ tầng. Thay vì viết một chuỗi lệnh yêu cầu nền tảng thực hiện từng thao tác, người vận hành khai báo các thành phần cần quản lý, thuộc tính của chúng và mối quan hệ giữa các thành phần đó. Terraform đọc cấu hình HCL, kết hợp với provider và state để lập kế hoạch thay đổi hạ tầng.

Một tệp Terraform thường có phần mở rộng `.tf` hoặc `.tf.json`. Định dạng HCL dạng văn bản với phần mở rộng `.tf` được dùng phổ biến vì dễ đọc và thuận tiện cho việc review. Trong cùng một thư mục, Terraform ghép các tệp cấu hình thành một module; cách chia nội dung thành `main.tf`, `variables.tf`, `outputs.tf` hay tên tệp khác chỉ nhằm tổ chức mã nguồn.

Để đọc và viết cấu hình hiệu quả, cần nhận biết năm thành phần cú pháp cơ bản:

- **Block:** nhóm một phần cấu hình có cấu trúc, chẳng hạn `resource`, `provider`, `module` hoặc `variable`.
- **Label:** tên định danh đặt sau loại block, dùng để xác định đối tượng hoặc vai trò của block theo quy ước của loại block đó.
- **Argument:** thuộc tính được gán giá trị bên trong block bằng dấu `=`.
- **Comment:** chú thích giúp người đọc hiểu mục đích và bối cảnh của cấu hình.
- **Expression:** biểu thức tạo ra giá trị được gán cho argument hoặc dùng trong một cấu trúc HCL khác.

Các thành phần này xuất hiện xuyên suốt khi khai báo provider, resource, module, biến, output và các thiết lập Terraform. Nắm được chúng giúp người học đọc cấu hình của dự án, hiểu dữ liệu được truyền giữa các thành phần và phát hiện lỗi cú pháp trước khi lập kế hoạch triển khai.

## 2. Cấu trúc block

Block là đơn vị cấu trúc dùng để nhóm các argument và block con có liên quan. Một block cơ bản có dạng:

```hcl
block_type "label_1" "label_2" {
  argument_name = expression

  nested_block {
    another_argument = expression
  }
}
```

Cấu trúc gồm:

1. **Block type:** từ khóa đầu tiên xác định loại block, ví dụ `resource`, `data`, `provider`, `module`, `variable` hoặc `output`.
2. **Labels:** không bắt buộc với mọi loại block; số lượng và ý nghĩa do schema của block quy định.
3. **Dấu ngoặc nhọn:** `{` bắt đầu phần thân và `}` kết thúc block.
4. **Body:** chứa các argument và có thể chứa các block lồng nhau.

Ví dụ khai báo một resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name        = "web"
    Environment = var.environment
  }
}
```

Ở đây, `resource` là block type. Hai label là `"aws_instance"` và `"web"`. Phần body chứa các argument `ami`, `instance_type` và `tags`. Giá trị của `ami` và `Environment` là các expression tham chiếu biến; chuỗi `"t3.micro"` và `"web"` là giá trị literal.

Một block có thể chứa block con. Ví dụ, resource có thể chứa block `lifecycle` để mô tả một số quy tắc về vòng đời:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Trong ví dụ này, `lifecycle` là block lồng trong resource. `create_before_destroy` là argument của block `lifecycle`, không phải argument trực tiếp của resource.

Không phải mọi tên nằm trong body đều là block. Một tên theo sau dấu `=` là tên argument; một tên mở đầu một cấu trúc có dấu ngoặc nhọn là block hoặc một biểu thức object tùy ngữ cảnh cú pháp. Cần đọc cả dấu phân cách và vị trí để phân biệt.

### Một số block thường gặp trong Terraform

| Block type | Mục đích | Số label thường dùng |
|---|---|---:|
| `terraform` | Thiết lập yêu cầu và hành vi chung của Terraform | 0 |
| `provider` | Cấu hình kết nối đến một nền tảng | 1 |
| `resource` | Khai báo tài nguyên cần quản lý | 2 |
| `data` | Đọc thông tin từ một nguồn dữ liệu | 2 |
| `module` | Gọi một module khác | 1 |
| `variable` | Khai báo đầu vào của module | 1 |
| `output` | Công bố giá trị đầu ra của module | 1 |
| `locals` | Gom các giá trị cục bộ để tái sử dụng | 0 |

Bảng này mô tả các dạng block phổ biến trong Terraform. Cú pháp và số label hợp lệ được xác định bởi loại block cụ thể; không thể tùy ý thêm hoặc bỏ label chỉ vì một block khác có cấu trúc tương tự.

## 3. Label: định danh của block

Label là chuỗi đặt sau block type và thường được viết trong dấu ngoặc kép. Label giúp Terraform hoặc người đọc phân biệt các block cùng loại và tham chiếu đến chúng trong expression.

Ví dụ:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}

resource "aws_s3_bucket" "assets" {
  bucket = var.assets_bucket_name
}
```

Hai resource có cùng block type `resource` và cùng loại tài nguyên `aws_s3_bucket`, nhưng có label thứ hai khác nhau: `logs` và `assets`. Trong địa chỉ Terraform, hai resource được tham chiếu lần lượt bằng:

```hcl
aws_s3_bucket.logs.id
aws_s3_bucket.assets.id
```

Với block `resource`, label thứ nhất là loại resource do provider định nghĩa; label thứ hai là tên cục bộ trong module. Tên cục bộ không nhất thiết trùng với tên tài nguyên hiển thị trên nền tảng đám mây.

Một số block có cách dùng label khác:

```hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

output "bucket_id" {
  value = aws_s3_bucket.logs.id
}

module "network" {
  source = "./modules/network"
}
```

Trong các ví dụ trên, `region`, `bucket_id` và `network` là label của các block tương ứng. Chúng trở thành tên dùng để tham chiếu biến, output hoặc lần gọi module trong cấu hình.

**Quy tắc quan trọng:** label không phải argument. Label nằm trên dòng khai báo block, trước dấu ngoặc nhọn; argument nằm trong body và được gán bằng dấu `=`. Label hợp lệ, số lượng label và cách Terraform diễn giải chúng phụ thuộc vào schema của từng loại block.

## 4. Argument: thuộc tính được gán giá trị

Argument là một cặp tên và giá trị được khai báo bên trong body của block. Cú pháp cơ bản:

```hcl
argument_name = expression
```

Ví dụ:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type
  monitoring    = true
}
```

Các tên `region`, `ami`, `instance_type` và `monitoring` là argument. Phần bên phải dấu `=` là expression tạo ra giá trị cho argument đó.

Argument có thể nhận nhiều dạng giá trị: chuỗi, số, boolean, collection, object, tham chiếu, phép toán hoặc kết quả hàm. Giá trị phải phù hợp với kiểu và quy tắc mà block hoặc provider yêu cầu. Ví dụ, `monitoring` trong cấu hình trên cần giá trị boolean; gán chuỗi `"true"` sẽ không tương đương với giá trị boolean `true`.

### Argument và block lồng nhau khác nhau thế nào?

Xem ví dụ:

```hcl
resource "aws_instance" "api" {
  instance_type = "t3.small"

  root_block_device {
    volume_size = 30
    volume_type = "gp3"
  }
}
```

- `instance_type = "t3.small"` là argument trực tiếp của resource.
- `root_block_device` là block lồng nhau.
- `volume_size` và `volume_type` là argument bên trong block lồng nhau.

Cấu trúc block lồng nhau được provider hoặc Terraform định nghĩa theo schema. Không thể tự tạo một block tùy ý bên trong resource nếu schema không hỗ trợ block đó.

## 5. Comment: chú thích trong HCL

Comment giải thích lý do lựa chọn cấu hình, lưu ý vận hành hoặc bối cảnh của một giá trị. Comment không phải argument và không được Terraform dùng làm giá trị cấu hình.

HCL hỗ trợ ba cách viết comment phổ biến:

**Comment một dòng bằng dấu `#`:**

```hcl
# Khu vực triển khai của môi trường phát triển
provider "aws" {
  region = "ap-southeast-1"
}
```

**Comment một dòng bằng dấu `//`:**

```hcl
resource "aws_instance" "web" {
  // Dùng loại máy nhỏ cho ví dụ học tập
  instance_type = "t3.micro"
}
```

**Comment nhiều dòng bằng `/* ... */`:**

```hcl
/*
  Các nhãn này giúp phân biệt tài nguyên giữa
  môi trường phát triển và môi trường production.
*/
locals {
  common_tags = {
    ManagedBy = "Terraform"
    Project   = "demo"
  }
}
```

Nên viết comment để giải thích **vì sao** một lựa chọn được đưa ra, nhất là khi quyết định đó không thể hiện rõ qua tên biến hoặc giá trị. Tránh lặp lại nguyên văn cấu hình bằng comment, vì comment dễ trở nên lỗi thời khi mã thay đổi.

Ví dụ, comment `# đặt instance_type thành t3.micro` ít hữu ích hơn `# Dùng loại máy nhỏ để giữ chi phí thấp trong môi trường thử nghiệm`. Comment tốt bổ sung bối cảnh mà bản thân expression không thể hiện.

## 6. Expression: cách HCL tạo ra giá trị

Expression là phần cú pháp biểu diễn một giá trị. Argument thường nhận expression ở bên phải dấu `=`. Expression có thể là giá trị cố định hoặc được tính từ biến, local, resource, module, hàm và các phép toán.

### Giá trị literal

Một số giá trị cơ bản:

```hcl
name        = "api-server"
instance_no = 2
enabled     = true
description = null
```

- Chuỗi được đặt trong dấu ngoặc kép.
- Số có thể là số nguyên hoặc số thập phân.
- Boolean là `true` hoặc `false`.
- `null` biểu thị không có giá trị; ý nghĩa cụ thể phụ thuộc vào argument đang nhận nó.

### Tham chiếu biến và local

Terraform cho phép expression tham chiếu đến các giá trị đã khai báo ở nơi khác:

```hcl
variable "environment" {
  type    = string
  default = "dev"
}

locals {
  name_prefix = "app-${var.environment}"
  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
  tags   = local.common_tags
}
```

Các tiền tố thường gặp gồm:

- `var.<name>`: tham chiếu input variable.
- `local.<name>`: tham chiếu giá trị trong block `locals`.
- `module.<name>.<output>`: tham chiếu output của một lần gọi module.
- `data.<type>.<name>.<attribute>`: tham chiếu thuộc tính của data source.
- `<resource_type>.<resource_name>.<attribute>`: tham chiếu thuộc tính resource.

Các tham chiếu này vừa cung cấp dữ liệu, vừa giúp Terraform suy ra quan hệ phụ thuộc giữa những thành phần liên quan.

### Phép toán

Expression có thể kết hợp giá trị bằng các toán tử. Ví dụ:

```hcl
locals {
  subnet_count = var.private_subnet_count + 1
  is_production = var.environment == "prod"
  create_backup = var.enable_backup && local.is_production
}
```

Một số nhóm toán tử thường dùng:

| Nhóm | Toán tử | Ví dụ |
|---|---|---|
| Số học | `+`, `-`, `*`, `/`, `%` | `var.disk_size + 10` |
| So sánh | `==`, `!=`, `<`, `<=`, `>`, `>=` | `var.environment == "prod"` |
| Logic | `&&`, `||`, `!` | `var.enabled && var.public` |
| Điều kiện | `condition ? true_value : false_value` | `var.is_prod ? "large" : "small"` |

Biểu thức điều kiện trả về một trong hai giá trị tùy kết quả của điều kiện. Ví dụ:

```hcl
instance_type = var.environment == "prod" ? "t3.large" : "t3.small"
```

Cả hai nhánh của biểu thức điều kiện cần có kiểu tương thích để Terraform xác định được kiểu kết quả.

### Gọi function

Function nhận các đối số và trả về một giá trị. Ví dụ:

```hcl
locals {
  name        = lower(var.project_name)
  bucket_name = join("-", [local.name, var.environment, "logs"])
  subnet_ids  = concat(var.public_subnet_ids, var.private_subnet_ids)
}
```

Trong ví dụ:

- `lower` chuyển chuỗi thành chữ thường.
- `join` ghép các phần tử chuỗi bằng dấu phân cách.
- `concat` nối các collection tương thích.

Terraform có nhiều function để xử lý chuỗi, số, collection, mã hóa, file và dữ liệu khác. Nên chọn function theo kiểu đầu vào và kiểu kết quả cần dùng; có thể kiểm tra nhanh một expression bằng lệnh `terraform console` trong thư mục cấu hình đã khởi tạo.

### Collection và object expression

HCL hỗ trợ các biểu thức collection để nhóm nhiều giá trị:

```hcl
variable "availability_zones" {
  type = list(string)
}

locals {
  ports = [80, 443]

  tags = {
    Environment = var.environment
    Owner       = "platform-team"
  }
}
```

Dấu ngoặc vuông `[ ]` tạo tuple/list expression; dấu ngoặc nhọn `{ }` trong ngữ cảnh object tạo object/map expression. Kiểu chính xác được Terraform suy luận hoặc kiểm tra theo type constraint của biến và schema của argument.

Có thể dùng `for` expression để biến đổi collection:

```hcl
locals {
  upper_zones = [for zone in var.availability_zones : upper(zone)]

  normalized_tags = {
    for key, value in local.tags : key => lower(value)
  }
}
```

Expression đầu tiên tạo collection mới từ từng phần tử trong `availability_zones`. Expression thứ hai tạo object với các value đã chuyển thành chữ thường.

### Template và nội suy chuỗi

Trong chuỗi HCL, cú pháp `${...}` nội suy kết quả của expression vào nội dung chuỗi:

```hcl
locals {
  resource_name = "${var.project}-${var.environment}-api"
}
```

Có thể dùng template directive để tạo nội dung có điều kiện hoặc lặp:

```hcl
locals {
  startup_message = <<-EOT
    Environment: ${var.environment}
    %{ if var.enable_debug ~}
    Debug mode is enabled.
    %{ else ~}
    Debug mode is disabled.
    %{ endif ~}
  EOT
}
```

Dấu `<<-EOT` mở một heredoc template và `EOT` kết thúc nó. Template hữu ích khi một argument cần nhận văn bản nhiều dòng, chẳng hạn nội dung script khởi tạo. Cần chú ý rằng expression nội suy và directive được xử lý trong chuỗi template; chúng không phải cú pháp argument hay label.

## 7. Kết hợp các thành phần trong một cấu hình thực tế

Ví dụ sau kết hợp block, label, argument, comment và expression để khai báo một máy ảo. Ví dụ dùng biến đầu vào và local để tránh lặp lại giá trị:

```hcl
variable "ami_id" {
  description = "AMI hợp lệ trong khu vực triển khai"
  type        = string
}

variable "environment" {
  description = "Tên môi trường"
  type        = string
  default     = "dev"
}

locals {
  instance_name = "web-${var.environment}"

  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Máy chủ web của môi trường hiện tại
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.environment == "prod" ? "t3.large" : "t3.small"

  tags = merge(local.common_tags, {
    Name = local.instance_name
  })

  lifecycle {
    # Không xóa máy cũ trước khi máy thay thế sẵn sàng
    create_before_destroy = true
  }
}

output "web_instance_id" {
  description = "ID máy chủ web"
  value       = aws_instance.web.id
}
```

Có thể đọc ví dụ theo thứ tự sau:

1. `variable`, `locals`, `resource` và `output` là các block.
2. `ami_id`, `environment`, `web` và `web_instance_id` là label của những block có yêu cầu label.
3. `description`, `type`, `default`, `ami`, `instance_type`, `tags`, `value` và `create_before_destroy` là argument.
4. Các dòng bắt đầu bằng `#` là comment.
5. `var.ami_id`, `var.environment == "prod" ? ... : ...`, `local.common_tags`, `merge(...)` và `aws_instance.web.id` là expression.

Các tham chiếu trong expression cũng tạo ra quan hệ dữ liệu. Output `web_instance_id` đọc thuộc tính của resource `aws_instance.web`; Terraform biết output phụ thuộc vào resource đó.

Ví dụ chỉ minh họa cấu trúc HCL. Để triển khai thực tế cần cấu hình provider AWS, thông tin xác thực hợp lệ, AMI phù hợp với khu vực và các điều kiện mạng, quyền truy cập cần thiết. Hãy đọc kế hoạch trước khi áp dụng để biết Terraform dự kiến tạo hoặc thay đổi tài nguyên nào.

## 8. Lỗi cú pháp và cách đọc thông báo lỗi

Một số lỗi thường gặp khi mới viết HCL:

| Lỗi | Ví dụ không hợp lệ | Cách sửa |
|---|---|---|
| Thiếu dấu `=` giữa argument và expression | `region "ap-southeast-1"` | `region = "ap-southeast-1"` |
| Thiếu dấu ngoặc kép cho chuỗi | `instance_type = t3.micro` | `instance_type = "t3.micro"` |
| Dùng sai tên argument | Gõ sai tên thuộc tính mà schema không hỗ trợ | Đối chiếu tài liệu của resource hoặc provider |
| Thiếu hoặc thừa dấu ngoặc nhọn | Block không đóng đúng | Kiểm tra cặp `{` và `}` |
| Sai số lượng label | Khai báo resource thiếu label tên cục bộ | Dùng đúng cấu trúc label của block |
| Dùng sai kiểu dữ liệu | `monitoring = "true"` khi cần boolean | Dùng `monitoring = true` |
| Tham chiếu sai tên | `var.enviroment` | Sửa thành đúng tên biến đã khai báo |

Khi Terraform báo lỗi, hãy đọc vị trí file và số dòng trước, sau đó xác định block hoặc expression liên quan. Thông báo có thể chỉ ra token không hợp lệ, tên argument không được hỗ trợ, biến chưa khai báo hoặc kiểu dữ liệu không tương thích. Một lỗi ở dòng trước cũng có thể khiến parser hiểu sai cấu trúc của những dòng tiếp theo.

### Quy trình kiểm tra cấu hình

Trong thư mục root module, có thể sử dụng các lệnh:

```bash
# Chuẩn hóa định dạng các tệp Terraform
terraform fmt -recursive

# Kiểm tra cú pháp và cấu trúc cấu hình
terraform validate

# Xem các thay đổi Terraform dự kiến
terraform plan
```

`terraform fmt` định dạng lại tệp theo quy tắc chuẩn của Terraform. `terraform validate` kiểm tra tính hợp lệ của cấu hình trong module sau khi môi trường làm việc đã được khởi tạo phù hợp. `terraform plan` đánh giá thay đổi dự kiến dựa trên cấu hình, state và thông tin từ provider. Các bước này phục vụ những mục đích khác nhau; định dạng thành công không chứng minh cấu hình đúng về logic hoặc an toàn để áp dụng.

## 9. Nguyên tắc viết HCL dễ đọc và dễ bảo trì

- **Dùng tên có ý nghĩa:** đặt label, argument, variable và local thể hiện đúng vai trò của chúng.
- **Giữ một phong cách định dạng:** dùng `terraform fmt` để các thành viên làm việc trên cùng quy ước.
- **Chia block theo trách nhiệm:** mỗi block nên mô tả một đối tượng hoặc một nhóm thiết lập có quan hệ rõ ràng.
- **Tách giá trị cần tái sử dụng:** dùng variable cho đầu vào và local cho giá trị tính toán nội bộ.
- **Viết comment có mục đích:** giải thích lý do, giới hạn hoặc quyết định vận hành quan trọng.
- **Tránh expression quá phức tạp:** tách thành local có tên rõ ràng khi một biểu thức dài khó đọc hoặc khó kiểm tra.
- **Dùng đúng kiểu dữ liệu:** phân biệt chuỗi với boolean, số, list và object; khai báo type constraint cho input variable khi phù hợp.
- **Review kế hoạch:** cú pháp hợp lệ chưa đảm bảo thay đổi phù hợp với môi trường. Đọc kỹ `terraform plan` trước khi `apply`.

## 10. Ghi nhớ

Block xác định một cấu trúc cấu hình; label định danh block theo quy tắc của loại block; argument gán giá trị cho thuộc tính bằng dấu `=`; comment bổ sung thông tin cho người đọc; expression tạo ra giá trị từ literal, tham chiếu, phép toán, function hoặc collection.

Khi đọc một đoạn HCL, hãy xác định block type trước, xem các label để hiểu đối tượng đang được khai báo, sau đó đọc từng argument và expression bên trong body. Nhận diện được các thành phần này giúp người vận hành hiểu cấu hình provider, resource, module và các phần còn lại của Terraform, đồng thời dễ tìm nguyên nhân khi `terraform validate` hoặc `terraform plan` báo lỗi.
