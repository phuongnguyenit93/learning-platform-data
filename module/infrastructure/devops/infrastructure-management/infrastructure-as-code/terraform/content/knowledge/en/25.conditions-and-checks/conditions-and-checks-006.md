# Thiết kế thông báo lỗi có ngữ cảnh và hướng sửa cụ thể

## Vì sao thông báo lỗi cần có ngữ cảnh?

Terraform có thể kiểm tra giá trị đầu vào, điều kiện trước khi thao tác tài nguyên, kết quả sau khi provider xử lý và một số điều kiện vận hành cần theo dõi. Khi một điều kiện không đạt, thông báo lỗi hoặc cảnh báo là phần giao tiếp giữa module với người sử dụng nó. Một thông báo chỉ ghi `Invalid configuration` không giúp người vận hành biết biến nào sai, giá trị nào đang được dùng, kỳ vọng là gì hoặc nên sửa ở đâu.

Một thông báo có ích cần gắn với ngữ cảnh của cấu hình: tên biến, resource hoặc môi trường liên quan; giá trị hay điều kiện đã được kiểm tra; quy tắc mong đợi; và hành động tiếp theo có thể thực hiện. Ví dụ, thay vì báo “CIDR không hợp lệ”, hãy cho biết `vpc_cidr` nhận giá trị nào, định dạng nào được chấp nhận và nơi cần cập nhật giá trị đó.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, thông báo có ngữ cảnh giúp giảm thời gian chẩn đoán khi chạy `terraform plan`, làm module dễ dùng hơn và giúp pipeline CI/CD đưa ra phản hồi có thể hành động. Tuy nhiên, cần chọn đúng cơ chế kiểm tra: một số điều kiện phải chặn plan/apply, trong khi một số điều kiện chỉ nên tạo cảnh báo để nhóm vận hành theo dõi.

## Ba thành phần của một thông báo có thể hành động

Một thông báo lỗi rõ ràng thường trả lời ba câu hỏi:

1. **Điều gì đang được kiểm tra?** Nêu tên biến, resource, module, endpoint hoặc môi trường.
2. **Vấn đề cụ thể là gì?** Nêu giá trị hiện tại hoặc điều kiện không đạt và quy tắc mong đợi.
3. **Người dùng nên làm gì tiếp theo?** Chỉ ra biến, file, module, resource hoặc quy trình cần kiểm tra.

Ví dụ thông báo yếu:

```hcl
error_message = "Invalid port."
```

Thông báo tốt hơn:

```hcl
error_message = "app_port nhận giá trị ${var.app_port}; cổng TCP phải nằm trong khoảng 1 đến 65535. Hãy sửa app_port trong file tfvars hoặc module call của môi trường đang triển khai."
```

Thông báo thứ hai giúp người đọc biết giá trị hiện tại, miền giá trị hợp lệ và vị trí có thể sửa. Nếu không thể xác định chính xác file nguồn vì module được dùng theo nhiều cách, hãy chỉ rõ tên input variable hoặc module call thay vì đoán một đường dẫn.

Không đưa secret, token, password, private key hoặc dữ liệu cá nhân vào thông báo. Một lỗi có ngữ cảnh không có nghĩa là phải in toàn bộ dữ liệu đầu vào; chỉ hiển thị những giá trị không nhạy cảm thực sự cần cho chẩn đoán.

## Chọn đúng cơ chế kiểm tra trong Terraform

Terraform có một số cơ chế kiểm tra với thời điểm đánh giá và mức độ tác động khác nhau.

| Cơ chế | Nơi khai báo | Khi nào được đánh giá? | Khi điều kiện sai |
|---|---|---|---|
| Variable validation | `validation` bên trong `variable` | Khi Terraform kiểm tra giá trị đầu vào | Báo lỗi và chặn tiếp tục thao tác |
| Preconditions | `precondition` trong `lifecycle` | Trước khi Terraform thực hiện thao tác liên quan đến resource/data/module | Báo lỗi và chặn thao tác phụ thuộc vào điều kiện |
| Postconditions | `postcondition` trong `lifecycle` | Sau khi Terraform đọc hoặc thao tác resource/data tương ứng | Báo lỗi; các bước phụ thuộc có thể bị chặn, nhưng thao tác trước đó có thể đã xảy ra |
| Check assertions | `assert` bên trong `check` block | Ở cuối plan/apply khi dữ liệu cần thiết đã sẵn sàng | Phát cảnh báo; không dùng như điều kiện bắt buộc để chặn apply |

Các cơ chế này được bổ sung qua nhiều phiên bản Terraform: precondition và postcondition có từ Terraform 1.2; `check` block có từ Terraform 1.5; variable validation tham chiếu các biến khác trong cùng module có từ Terraform 1.9. Hãy đặt `required_version` phù hợp với tính năng cấu hình đang sử dụng và đồng bộ phiên bản CLI giữa máy phát triển với CI/CD.

Chọn validation cho hợp đồng đầu vào, precondition cho điều kiện phải đúng trước khi thao tác, postcondition để xác nhận kết quả sau thao tác, và check block cho các kiểm tra vận hành mang tính cảnh báo. Không dùng check block thay cho validation hoặc precondition nếu điều kiện sai phải ngăn thay đổi hạ tầng.

## Viết variable validation với thông báo cụ thể

Variable validation kiểm tra giá trị đầu vào trước khi Terraform dùng chúng để lập kế hoạch. Đây là nơi phù hợp để kiểm tra miền giá trị, định dạng, tên hoặc giới hạn mà module yêu cầu.

### Kiểm tra số cổng

```hcl
variable "app_port" {
  description = "Cổng TCP mà ứng dụng sử dụng."
  type        = number

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port nhận giá trị ${var.app_port}; cổng TCP phải nằm trong khoảng 1 đến 65535. Hãy sửa app_port trong file tfvars hoặc module call."
  }
}
```

Điều kiện là biểu thức boolean. Nếu giá trị ngoài miền cho phép, Terraform dừng với thông báo chỉ rõ biến, giá trị và phạm vi hợp lệ.

### Kiểm tra định dạng CIDR

```hcl
variable "vpc_cidr" {
  description = "Dải IPv4 CIDR của VPC."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr '${var.vpc_cidr}' không phải CIDR IPv4 hợp lệ. Hãy nhập dải theo dạng ví dụ 10.20.0.0/16."
  }
}
```

Hàm `cidrnetmask` trả về subnet mask của một CIDR IPv4 hợp lệ và báo lỗi nếu chuỗi không phù hợp; `can` chuyển lỗi đánh giá đó thành kết quả boolean để dùng trong validation. Thông báo nên hướng người dùng tới đúng input và đưa ví dụ định dạng, nhưng không khẳng định dải CIDR đó chắc chắn không chồng lấn với mạng khác nếu module chưa kiểm tra điều kiện chồng lấn.

### Kiểm tra danh sách giá trị được hỗ trợ

```hcl
variable "instance_type" {
  description = "Loại EC2 instance được module hỗ trợ."
  type        = string

  validation {
    condition = contains([
      "t3.micro",
      "t3.small",
      "t3.medium"
    ], var.instance_type)

    error_message = "instance_type '${var.instance_type}' chưa được module hỗ trợ. Chọn một trong các giá trị: t3.micro, t3.small hoặc t3.medium."
  }
}
```

Danh sách trong validation phải phản ánh hợp đồng module thực tế. Nếu module hỗ trợ nhiều loại instance theo region hoặc account, không nên đưa ra một danh sách cố định gây hiểu nhầm; hãy kiểm tra theo dữ liệu và quy tắc mà module thực sự có thể xác định.

## Kiểm tra quan hệ giữa nhiều giá trị

Một giá trị riêng lẻ có thể hợp lệ nhưng kết hợp với giá trị khác lại không hợp lệ. Ví dụ, `max_size` phải lớn hơn hoặc bằng `min_size`; subnet phải thuộc VPC được chọn; hoặc cổng ứng dụng phải nằm trong phạm vi mà security group cho phép.

Với Terraform 1.9 trở lên, variable validation có thể tham chiếu các biến khác trong cùng module. Ví dụ:

```hcl
variable "min_size" {
  type    = number
  default = 1
}

variable "max_size" {
  type    = number
  default = 3

  validation {
    condition     = var.max_size >= var.min_size
    error_message = "max_size (${var.max_size}) phải lớn hơn hoặc bằng min_size (${var.min_size}). Hãy kiểm tra cặp biến min_size/max_size của môi trường."
  }
}
```

Nếu cần hỗ trợ Terraform cũ hơn, có thể đặt kiểm tra quan hệ ở một precondition phù hợp thay vì tham chiếu chéo trong variable validation. Dù đặt ở đâu, thông báo cần nêu cả hai giá trị vì chỉ hiển thị `max_size` sẽ không giải thích được nguyên nhân.

## Dùng precondition để chặn thao tác khi điều kiện nền không đạt

Precondition phù hợp với điều kiện phải đúng trước khi Terraform tạo hoặc cập nhật resource. Nó có thể kiểm tra quan hệ giữa resource, data source và input đã chọn.

Ví dụ, một ứng dụng nhận `vpc_id` và `subnet_id`. Cả hai đều có thể là chuỗi hợp lệ nhưng subnet có thể thuộc một VPC khác.

```hcl
variable "vpc_id" {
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
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.vpc_id
      error_message = "Subnet '${var.subnet_id}' thuộc VPC '${data.aws_subnet.selected.vpc_id}', nhưng module yêu cầu VPC '${var.vpc_id}'. Hãy chọn subnet thuộc đúng VPC hoặc sửa vpc_id trong module call."
    }
  }
}
```

Nếu quan hệ không đúng, Terraform báo lỗi trước khi thực hiện thao tác tạo instance. Thông báo chỉ ra subnet được chọn, VPC thực tế của subnet và VPC mà module mong đợi.

Precondition nên kiểm tra điều kiện có ý nghĩa với resource. Không lặp lại các kiểm tra đơn giản đã được variable validation xử lý nếu điều đó chỉ tạo thêm thông báo trùng lặp. Dùng precondition khi cần dữ liệu từ data source, resource khác hoặc một quan hệ chỉ có thể đánh giá trong ngữ cảnh resource.

## Dùng postcondition để kiểm tra kết quả sau thao tác

Postcondition xác minh một thuộc tính sau khi Terraform đọc hoặc thực hiện thao tác với resource/data. Nó phù hợp khi module cần đảm bảo provider trả về kết quả đáp ứng một điều kiện.

Ví dụ, một load balancer phải có DNS name sau khi được tạo:

```hcl
resource "aws_lb" "application" {
  name               = "orders-api"
  internal           = true
  load_balancer_type = "application"
  subnets            = var.private_subnet_ids

  lifecycle {
    postcondition {
      condition     = self.dns_name != ""
      error_message = "Load balancer '${self.name}' không trả về DNS name sau khi provider đọc trạng thái. Kiểm tra trạng thái load balancer, subnet và quyền truy cập của provider."
    }
  }
}
```

Trong postcondition, `self` tham chiếu thuộc tính của resource hoặc data object đang được kiểm tra. Nếu điều kiện thất bại sau khi provider đã tạo hoặc cập nhật resource, thao tác đó có thể đã xảy ra; Terraform không tự động rollback tài nguyên vừa tạo. Các bước phụ thuộc vào resource có thể bị chặn để tránh tiếp tục triển khai dựa trên kết quả không đạt.

Thông báo postcondition nên nói rõ đây là lỗi ở kết quả sau thao tác. Đừng hướng dẫn người dùng “sửa input” nếu nguyên nhân thực tế có thể là provider, quyền, API hoặc trạng thái dịch vụ.

## Dùng check block cho cảnh báo vận hành

`check` block chứa một hoặc nhiều assertion để kiểm tra điều kiện ở cuối plan/apply. Nếu assertion không đạt, Terraform phát cảnh báo nhưng vẫn cho phép quy trình tiếp tục. Đây là điểm khác biệt quan trọng so với variable validation, precondition và postcondition.

Ví dụ kiểm tra endpoint ứng dụng:

```hcl
terraform {
  required_providers {
    http = {
      source  = "hashicorp/http"
      version = "~> 3.0"
    }
  }
}

variable "application_url" {
  description = "URL health endpoint của ứng dụng."
  type        = string
}

check "application_health" {
  data "http" "application" {
    url = var.application_url
  }

  assert {
    condition     = data.http.application.status_code == 200
    error_message = "Health endpoint '${var.application_url}' trả HTTP ${data.http.application.status_code}; kỳ vọng HTTP 200. Kiểm tra service, route, security group và trạng thái rollout."
  }
}
```

Nếu endpoint không trả HTTP 200, assertion tạo cảnh báo để người vận hành xem xét. Vì check assertion không chặn apply, không dùng nó cho điều kiện bắt buộc như “subnet phải thuộc đúng VPC” hoặc “không được triển khai nếu encryption bị tắt”. Những điều kiện bắt buộc cần dùng validation hoặc precondition.

Lưu ý: lỗi khi truy vấn data source hoặc lỗi provider có thể tạo diagnostic riêng; tính chất cảnh báo của check áp dụng cho assertion không đạt. Cần phân biệt cảnh báo assertion với lỗi không thể đọc dữ liệu đầu vào của assertion.

## Viết error_message có ngữ cảnh nhưng không làm lộ bí mật

Terraform cho phép nội suy biểu thức vào `error_message`. Điều này hữu ích để hiển thị giá trị thực tế, nhưng không nên đưa mọi biến vào thông báo một cách tự động.

Nên hiển thị:

- Tên input variable hoặc resource address liên quan.
- Giá trị không nhạy cảm đang gây lỗi.
- Miền giá trị hoặc điều kiện được mong đợi.
- Tên môi trường hoặc thành phần nếu đã biết và cần thiết.
- Hướng sửa cụ thể ở mức module call, file biến hoặc cấu hình resource.

Không hiển thị:

- Password, token, private key, access key hoặc connection string có secret.
- Toàn bộ object đầu vào nếu chỉ một thuộc tính cần chẩn đoán.
- Nội dung state, provider response hoặc payload lớn có thể chứa dữ liệu riêng tư.
- Giá trị chưa được xác minh như thể đó là nguyên nhân chắc chắn.

Ví dụ với một biến nhạy cảm, thông báo chỉ nên nêu rằng secret chưa được cấp hoặc không đáp ứng điều kiện cần thiết; không nội suy chính giá trị secret vào `error_message`.

```hcl
variable "database_password" {
  description = "Mật khẩu database được cấp từ secret manager."
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.database_password) >= 16
    error_message = "database_password phải có ít nhất 16 ký tự. Hãy kiểm tra secret trong hệ thống quản lý bí mật; không đưa giá trị secret vào log hoặc file tfvars."
  }
}
```

Thông báo này cho biết yêu cầu và nơi cần kiểm tra mà không tiết lộ password. `sensitive = true` giúp hạn chế hiển thị một số giá trị trong CLI, nhưng không thay thế việc bảo vệ state, log, plan artifact và backend.

## Dùng can và try đúng mục đích

`can` hữu ích khi muốn kiểm tra một biểu thức có thể được đánh giá thành công hay không, ví dụ xác thực cú pháp CIDR hoặc định dạng chuỗi. Nó phù hợp với variable validation vì lỗi của biểu thức được chuyển thành `false`.

`try` hữu ích khi chuẩn hóa dữ liệu có cấu trúc không đồng nhất hoặc chọn giá trị dự phòng có chủ đích. Không nên dùng `try` để âm thầm thay mọi input sai bằng một giá trị mặc định rồi tiếp tục triển khai.

Ví dụ không nên che giấu lỗi:

```hcl
variable "config" {
  type = map(any)
}

locals {
  # Không nên nếu app_port là bắt buộc: thiếu key sẽ âm thầm dùng 8080.
  selected_port = try(var.config["app_port"], 8080)
}
```

Nếu `app_port` là input bắt buộc, hãy khai báo kiểu và validation để chỉ rõ giá trị nào được chấp nhận. Giá trị mặc định chỉ nên được dùng khi đó thực sự là hành vi được thiết kế và mô tả trong contract module. `try` không thay thế việc kiểm tra miền giá trị: nếu key tồn tại nhưng chứa port không hợp lệ, validation vẫn cần phát hiện điều đó.

## Xử lý giá trị chưa biết tại thời điểm plan

Một số giá trị chỉ được provider trả về sau khi tạo resource. Trong quá trình plan, điều kiện dùng các giá trị này có thể chưa xác định. Terraform có thể trì hoãn đánh giá precondition/postcondition hoặc assertion cho đến khi dữ liệu cần thiết đã biết.

Khi thiết kế điều kiện:

- Ưu tiên kiểm tra input đã biết trước plan bằng variable validation.
- Dùng precondition cho quan hệ cần data source hoặc thuộc tính resource, chấp nhận rằng một số điều kiện có thể được đánh giá muộn hơn nếu phụ thuộc unknown values.
- Dùng postcondition khi cần kiểm tra thuộc tính do provider trả về.
- Viết thông báo không giả định một giá trị đã biết nếu Terraform có thể chỉ xác định nó ở apply.
- Không dùng giá trị được tạo sau apply làm khóa `for_each` hoặc điều kiện cần biết để lập kế hoạch.

Nếu condition phụ thuộc vào một data source, kiểm tra xem data source có thể đọc trong plan hay bị trì hoãn vì dependency chưa sẵn sàng. Một thông báo lỗi nên phản ánh điều kiện thực sự thất bại thay vì gán lỗi cho một input mà người dùng không thể kiểm soát.

## Đặt điều kiện ở đúng ranh giới module

Một module dùng lại ở nhiều môi trường cần kiểm tra những điều kiện thuộc hợp đồng của nó. Ví dụ, module network có thể xác nhận CIDR hợp lệ; module application có thể xác nhận port trong miền cho phép; root module có thể xác minh VPC và subnet được chọn thuộc đúng môi trường.

Không nên đặt mọi điều kiện vào một root module hoặc lặp lại cùng một validation ở mọi tầng. Phân chia hợp lý:

| Phạm vi | Ví dụ điều kiện | Cơ chế phù hợp |
|---|---|---|
| Input module | CIDR đúng định dạng, port hợp lệ, instance type được hỗ trợ | Variable validation |
| Quan hệ resource | Subnet thuộc VPC được chọn, encryption key cùng region | Precondition |
| Kết quả provider | Endpoint hoặc thuộc tính bắt buộc đã được trả về | Postcondition |
| Theo dõi vận hành | Endpoint health, trạng thái phụ trợ hoặc chỉ số không bắt buộc chặn apply | Check assertion |
| Tích hợp giữa module | Root module truyền đúng ID và output theo contract | Input validation và precondition tại nơi sở hữu quan hệ |

Module nên đưa ra thông báo theo góc nhìn của người gọi. Nếu lỗi do input của module, nêu tên input; nếu lỗi do resource quan hệ, nêu các resource/ID liên quan; nếu lỗi do dịch vụ sau khi tạo, nêu kết quả provider và hướng kiểm tra vận hành.

## Ví dụ kết hợp nhiều loại condition

Một module ứng dụng có thể kết hợp validation cho input, precondition cho quan hệ subnet/VPC, postcondition cho resource được tạo và check block cho health endpoint.

```hcl
variable "app_port" {
  description = "Cổng TCP của ứng dụng."
  type        = number

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port=${var.app_port} không hợp lệ; hãy chọn cổng từ 1 đến 65535 trong cấu hình ứng dụng."
  }
}

variable "vpc_id" {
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
  subnet_id     = var.subnet_id

  lifecycle {
    precondition {
      condition     = data.aws_subnet.selected.vpc_id == var.vpc_id
      error_message = "subnet_id '${var.subnet_id}' thuộc VPC '${data.aws_subnet.selected.vpc_id}', không phải vpc_id '${var.vpc_id}'. Hãy chọn subnet trong đúng VPC."
    }

    postcondition {
      condition     = self.id != ""
      error_message = "Provider không trả về instance ID sau thao tác tạo. Kiểm tra trạng thái instance và quyền đọc của AWS provider trước khi triển khai các thành phần phụ thuộc."
    }
  }
}

check "application_endpoint" {
  data "http" "health" {
    url = var.application_url
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Endpoint '${var.application_url}' trả HTTP ${data.http.health.status_code}; kỳ vọng 200. Kiểm tra health service và network path."
  }
}
```

Trong ví dụ, validation chặn port không hợp lệ trước khi triển khai; precondition ngăn tạo instance trong subnet thuộc sai VPC; postcondition kiểm tra provider trả về instance ID; check assertion cảnh báo nếu endpoint chưa khỏe. Các thông báo nêu đúng thành phần và bước kiểm tra tiếp theo.

Ví dụ là minh họa cấu trúc. Cấu hình thực tế cần khai báo các input còn lại, provider requirements và data source phù hợp; health endpoint cũng cần có thể truy cập từ môi trường chạy Terraform. Không dùng check assertion thay cho kiểm tra bắt buộc nếu endpoint phải khỏe trước khi pipeline được phép tiếp tục.

## Những lỗi thường gặp khi thiết kế thông báo

**Thông báo quá chung chung.** `Invalid value` không nêu biến hoặc quy tắc. Hãy chỉ ra tên input, giá trị không nhạy cảm và miền hợp lệ.

**Chỉ nêu giá trị sai mà không nêu cách sửa.** Người dùng biết `app_port=70000` nhưng không biết giới hạn. Thêm phạm vi hợp lệ và nơi cập nhật input.

**Thông báo nói sai tầng lỗi.** Một postcondition thất bại sau khi provider thao tác không nên được mô tả như thể validation input đã chặn từ đầu. Nêu đúng thời điểm và thành phần liên quan.

**Dùng check cho điều kiện bắt buộc.** Check assertion chỉ cảnh báo khi false. Dùng variable validation hoặc precondition nếu apply phải dừng.

**Dùng precondition cho kết quả sau khi tạo.** Nếu cần xác minh thuộc tính provider trả về, postcondition thường phù hợp hơn.

**Nội suy secret vào error_message.** Không đưa password, token hoặc private key vào diagnostic. Chỉ nêu tên secret và hệ thống cần kiểm tra.

**Dùng try để che input sai.** Fallback không chủ đích làm lỗi biến mất và khiến người vận hành triển khai bằng giá trị không mong đợi. Dùng validation để báo lỗi rõ.

**Lặp lại cùng một điều kiện ở nhiều tầng.** Điều này tạo nhiều thông báo trùng và khiến người dùng khó biết nơi sửa. Đặt điều kiện ở tầng sở hữu dữ liệu hoặc quan hệ đó.

**Thông báo khẳng định nguyên nhân chưa được xác minh.** Nếu lỗi có thể do quyền, region, provider hoặc dữ liệu remote, hãy nêu các điểm cần kiểm tra thay vì kết luận chắc chắn một nguyên nhân.

## Checklist review condition và error message

| Câu hỏi review | Tiêu chí đạt |
|---|---|
| Điều kiện đặt đúng nơi? | Input dùng validation; điều kiện trước thao tác dùng precondition; kết quả dùng postcondition; cảnh báo dùng check |
| Thông báo có ngữ cảnh? | Nêu input/resource/endpoint hoặc môi trường liên quan |
| Có giải thích vấn đề? | Nêu giá trị không nhạy cảm hoặc điều kiện không đạt và quy tắc mong đợi |
| Có hướng sửa? | Chỉ ra biến, module call, file cấu hình hoặc thành phần cần kiểm tra |
| Có đúng mức độ blocking? | Không dùng check cho điều kiện bắt buộc; hiểu postcondition có thể thất bại sau khi resource đã thay đổi |
| Có bảo vệ dữ liệu? | Không in secret, credential hoặc payload nhạy cảm |
| Có xử lý unknown values? | Không giả định mọi giá trị đã biết trong plan |
| Có tránh che giấu lỗi? | Không dùng `try` hoặc `ignore` để bỏ qua input không hợp lệ |
| Có tránh trùng lặp? | Điều kiện có owner rõ và chỉ được kiểm tra ở tầng phù hợp |
| Có thể hành động? | Người đọc biết bước tiếp theo để sửa hoặc điều tra |

## Kết luận

Thông báo lỗi Terraform hữu ích cần nêu rõ thành phần đang được kiểm tra, giá trị hoặc điều kiện không đạt, quy tắc mong đợi và hướng sửa cụ thể. Dùng variable validation cho hợp đồng input, precondition để chặn thao tác khi điều kiện nền không đạt, postcondition để kiểm tra kết quả provider và check assertion cho cảnh báo vận hành không bắt buộc chặn apply. Viết `error_message` có ngữ cảnh nhưng không tiết lộ secret, xử lý cẩn thận giá trị chưa biết tại plan time và đặt mỗi điều kiện ở đúng tầng sở hữu dữ liệu. Khi mức độ blocking, nội dung thông báo và bước khắc phục được thiết kế nhất quán, người vận hành có thể xử lý lỗi nhanh hơn mà vẫn giữ được tính an toàn của quy trình plan/apply.
