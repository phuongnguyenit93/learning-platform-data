# Giữ cấu hình dễ đọc khi số lượng biến thể tài nguyên tăng

**Chương: Nhân bản và cấu hình động**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi hệ thống phát triển, một cấu hình có thể cần nhiều subnet, security group, rule, instance hoặc module với những khác biệt nhỏ về tên, vùng, kích thước và chính sách. Sao chép từng block làm cấu hình dài, khó đồng bộ và dễ tạo sai lệch giữa các biến thể.

Terraform cung cấp các biểu thức lặp và cấu trúc dữ liệu để mô tả nhiều biến thể từ một mẫu chung. Dùng **for_each** cho các resource hoặc module có danh tính riêng; dùng **dynamic block** khi cần tạo lặp lại các block lồng nhau bên trong một resource; dùng **locals** và **for expressions** để chuẩn hóa dữ liệu trước khi sử dụng. Chọn đúng cơ chế giúp cấu hình ngắn gọn nhưng vẫn cho thấy rõ mỗi tài nguyên được tạo ra từ dữ liệu nào.

## 1. Vì sao cấu hình cần được tổ chức động?

Giả sử một ứng dụng có ba subnet: public, private cho ứng dụng và private cho dữ liệu. Nếu mỗi subnet được khai báo bằng một resource block riêng, nhiều thuộc tính như VPC ID, tag chung và chính sách mã hóa có thể bị lặp lại. Khi thêm subnet thứ tư, người viết phải sao chép thêm block và nhớ cập nhật đúng từng thuộc tính.

Một cấu hình động tách hai phần:

- **Mẫu tài nguyên:** mô tả những thuộc tính dùng chung cho các biến thể.
- **Dữ liệu biến thể:** mô tả các giá trị khác nhau như CIDR, availability zone, tên và tag.

Ví dụ dữ liệu có thể được biểu diễn bằng map:

~~~hcl
subnets = {
  public_a = {
    cidr_block        = "10.90.1.0/24"
    availability_zone = "ap-southeast-1a"
  }
  private_app_a = {
    cidr_block        = "10.90.11.0/24"
    availability_zone = "ap-southeast-1a"
  }
  private_data_b = {
    cidr_block        = "10.90.22.0/24"
    availability_zone = "ap-southeast-1b"
  }
}
~~~

Mỗi phần tử có một khóa ổn định và một nhóm thuộc tính. Terraform có thể duyệt map này để tạo các subnet theo cùng một mẫu. Khi cần thêm biến thể, người vận hành bổ sung dữ liệu thay vì sao chép toàn bộ resource block.

Tổ chức động không có nghĩa mọi thứ đều phải đưa vào vòng lặp. Nếu hai tài nguyên khác nhau về hành vi, vòng đời hoặc yêu cầu bảo mật, việc khai báo riêng có thể dễ đọc và dễ review hơn.

## 2. Chọn đúng mức lặp: resource, module hay nested block

Terraform có nhiều cơ chế lặp, nhưng mỗi cơ chế giải quyết một loại cấu trúc:

| Cơ chế | Dùng khi | Kết quả |
|---|---|---|
| **for_each** trên resource | Có nhiều tài nguyên cùng loại, mỗi tài nguyên có khóa định danh | Một resource instance cho mỗi phần tử |
| **for_each** trên module | Có nhiều bản triển khai cùng một module | Một module instance cho mỗi phần tử |
| **dynamic block** | Một resource hoặc data source cần số lượng block con thay đổi | Nhiều nested block trong cùng một cấu hình |
| **count** | Cần số lượng instance theo một số nguyên, thường là bật/tắt một thành phần | Các instance được đánh chỉ số từ 0 |
| **for expression** | Cần biến đổi, lọc hoặc tạo map/list từ dữ liệu hiện có | Một giá trị mới để dùng trong cấu hình |

Ví dụ, nhiều subnet là nhiều tài nguyên độc lập nên phù hợp với resource-level **for_each**. Nhiều rule ingress nằm bên trong một security group nên phù hợp với **dynamic block**. Nhiều môi trường triển khai cùng một module có thể phù hợp với module-level **for_each**.

Không dùng dynamic block để tạo các resource độc lập. Dynamic block chỉ sinh block lồng nhau theo schema của provider, không tạo địa chỉ resource riêng trong state.

## 3. Thiết kế dữ liệu đầu vào bằng map và object

Một cấu hình động dễ đọc thường bắt đầu từ kiểu dữ liệu rõ ràng. Map cung cấp khóa để định danh biến thể; object nhóm các thuộc tính của từng biến thể.

Ví dụ khai báo input variable cho subnet:

~~~hcl
variable "subnets" {
  description = "Subnet definitions keyed by stable names"
  type = map(object({
    cidr_block        = string
    availability_zone = string
    tags              = map(string)
  }))
}

variable "common_tags" {
  description = "Tags applied to every subnet"
  type        = map(string)
  default     = {}
}
~~~

Kiểu dữ liệu này xác định rằng mỗi subnet phải có CIDR, availability zone và map tag. Terraform có thể kiểm tra cấu trúc input trước khi thực hiện thay đổi. Người đọc cũng biết ngay mỗi biến thể cần cung cấp những thông tin gì.

Ví dụ giá trị đầu vào:

~~~hcl
subnets = {
  public_a = {
    cidr_block        = "10.90.1.0/24"
    availability_zone = "ap-southeast-1a"
    tags = {
      Tier = "public"
    }
  }
  private_app_a = {
    cidr_block        = "10.90.11.0/24"
    availability_zone = "ap-southeast-1a"
    tags = {
      Tier = "private"
      Role = "application"
    }
  }
}

common_tags = {
  Project     = "payments"
  Environment = "staging"
  ManagedBy   = "Terraform"
}
~~~

Khóa **public_a** và **private_app_a** là danh tính logic của từng subnet trong cấu hình. Các thuộc tính trong object mô tả sự khác biệt giữa chúng. Nên đặt khóa có ý nghĩa và ổn định thay vì dùng một vị trí danh sách có thể thay đổi khi thêm hoặc sắp xếp phần tử.

## 4. Dùng locals để chuẩn hóa dữ liệu

Locals cho phép đặt tên cho các giá trị tính toán và dùng lại trong nhiều resource. Khi input có nhiều biến thể, locals giúp tách phần chuẩn hóa dữ liệu khỏi phần khai báo tài nguyên.

Ví dụ gộp tag chung với tag riêng của từng subnet:

~~~hcl
locals {
  subnet_tags = {
    for name, subnet in var.subnets :
    name => merge(var.common_tags, subnet.tags)
  }
}
~~~

Biểu thức **for** duyệt từng cặp khóa và giá trị trong map. Hàm **merge** kết hợp tag chung với tag riêng; nếu cùng một khóa xuất hiện ở cả hai map, giá trị ở map đứng sau sẽ ghi đè giá trị trước. Trong ví dụ, tag riêng của subnet có độ ưu tiên cao hơn tag chung.

Có thể dùng kết quả trong resource:

~~~hcl
variable "vpc_id" {
  type = string
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
  tags              = local.subnet_tags[each.key]
}
~~~

Ở đây, **each.key** là khóa subnet và **each.value** là object tương ứng. Locals giúp biểu thức tag chỉ được định nghĩa một lần, trong khi resource block tập trung vào thuộc tính của subnet.

## 5. Tạo nhiều resource bằng for_each

**for_each** nhận một map hoặc một set chuỗi. Terraform tạo một instance riêng cho mỗi phần tử và dùng khóa hoặc giá trị chuỗi làm một phần địa chỉ instance.

Ví dụ hoàn chỉnh:

~~~hcl
variable "vpc_id" {
  description = "VPC ID for application subnets"
  type        = string
}

variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
    tags              = map(string)
  }))
}

variable "common_tags" {
  type    = map(string)
  default = {}
}

locals {
  subnet_tags = {
    for name, subnet in var.subnets :
    name => merge(var.common_tags, subnet.tags)
  }
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
  tags              = local.subnet_tags[each.key]
}
~~~

Với input có hai khóa **public_a** và **private_app_a**, Terraform tạo các địa chỉ:

~~~text
aws_subnet.this["public_a"]
aws_subnet.this["private_app_a"]
~~~

Mỗi instance có state và vòng đời riêng. Thêm một khóa mới tạo thêm instance; thay đổi giá trị của một phần tử chỉ ảnh hưởng đến instance tương ứng nếu thuộc tính thay đổi không yêu cầu thay thế tài nguyên.

Resource-level for_each đặc biệt hữu ích khi mỗi biến thể có tên ổn định, có thể cần cập nhật hoặc xóa riêng và cần hiển thị rõ trong plan.

## 6. Lọc và biến đổi tập cấu hình trước khi lặp

Không phải phần tử nào trong input cũng cần được triển khai ở mọi môi trường. Có thể dùng for expression với điều kiện để tạo map con chỉ gồm các phần tử được bật.

Ví dụ:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "services" {
  type = map(object({
    enabled = bool
    port    = number
    path    = string
  }))
}

locals {
  enabled_services = {
    for name, service in var.services :
    name => service if service.enabled
  }
}

resource "aws_lb_target_group" "service" {
  for_each = local.enabled_services

  name        = each.key
  port        = each.value.port
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = var.vpc_id

  health_check {
    path = each.value.path
  }
}
~~~

Điều kiện **if service.enabled** loại các dịch vụ không được bật khỏi map. Resource chỉ được tạo cho những khóa còn lại. Nếu một dịch vụ đang tồn tại bị chuyển từ enabled sang false, Terraform sẽ đề xuất xóa instance tương ứng. Vì vậy, thay đổi cờ enabled là một thay đổi vòng đời thực sự, cần được review trong plan.

Nên đặt tên locals theo ý nghĩa nghiệp vụ như **enabled_services**, **private_subnets** hoặc **replica_regions**. Tên tốt giúp người đọc hiểu tập dữ liệu đã được lọc như thế nào mà không phải phân tích cả biểu thức.

## 7. Phân biệt count và for_each

Hai meta-argument đều có thể tạo nhiều instance, nhưng cách định danh và hành vi khi tập đầu vào thay đổi khác nhau.

| Tiêu chí | count | for_each |
|---|---|---|
| Đầu vào | Số nguyên không âm | Map hoặc set chuỗi |
| Định danh instance | Chỉ số số học | Khóa map hoặc phần tử chuỗi |
| Tham chiếu | resource.name[index] | resource.name[key] |
| Phù hợp | Số lượng đơn giản hoặc bật/tắt | Các biến thể có tên và thuộc tính riêng |
| Tác động khi chèn phần tử | Có thể làm dịch chuyển index | Khóa ổn định giữ nguyên địa chỉ các phần tử khác |

Ví dụ dùng count để bật hoặc tắt một resource tùy chọn:

~~~hcl
variable "enable_dashboard" {
  description = "Whether to create the shared dashboard"
  type        = bool
  default     = false
}

variable "dashboard_body" {
  description = "Dashboard definition in CloudWatch dashboard JSON format"
  type        = string
}

resource "aws_cloudwatch_dashboard" "application" {
  count          = var.enable_dashboard ? 1 : 0
  dashboard_name = "application-overview"
  dashboard_body = var.dashboard_body
}
~~~

Ở ví dụ này chỉ có không hoặc một dashboard, nên count đơn giản và dễ hiểu. Khi cần nhiều dashboard có tên, owner hoặc nội dung khác nhau, map cùng for_each sẽ thể hiện danh tính từng dashboard tốt hơn.

Không nên dùng count cho một danh sách biến thể có thể thêm hoặc xóa ở giữa nếu thứ tự phần tử không mang ý nghĩa định danh. Terraform dùng index làm địa chỉ; việc sắp xếp lại danh sách có thể làm thay đổi ánh xạ giữa instance và dữ liệu.

## 8. Tạo nested block bằng dynamic

Một số resource có các block lồng nhau có thể lặp lại. Ví dụ security group có nhiều block ingress, load balancer có nhiều listener rule hoặc một cấu hình có nhiều nested setting theo schema provider.

Dynamic block tạo các block lồng nhau dựa trên một tập dữ liệu. Cú pháp:

~~~hcl
dynamic "<BLOCK_TYPE>" {
  for_each = <COLLECTION>
  iterator = <ITERATOR_NAME>

  content {
    # Thuộc tính của nested block
  }
}
~~~

Trong đó:

- **BLOCK_TYPE** là tên nested block mà schema của resource hoặc data source hỗ trợ.
- **for_each** là danh sách, map hoặc tập giá trị dùng để sinh các block.
- **iterator** đặt tên biến lặp để truy cập phần tử hiện tại; nếu bỏ qua, tên mặc định là tên dynamic block.
- **content** mô tả nội dung của mỗi block được sinh ra.

Ví dụ security group với nhiều rule ingress:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "security_groups" {
  type = map(object({
    description = string
    ingress = list(object({
      description = string
      from_port   = number
      to_port     = number
      protocol    = string
      cidr_blocks = list(string)
    }))
  }))
}

resource "aws_security_group" "this" {
  for_each = var.security_groups

  name        = each.key
  description = each.value.description
  vpc_id      = var.vpc_id

  dynamic "ingress" {
    for_each = each.value.ingress
    iterator = rule

    content {
      description = rule.value.description
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      protocol    = rule.value.protocol
      cidr_blocks = rule.value.cidr_blocks
    }
  }
}
~~~

Ở đây có hai mức lặp:

1. **for_each** trên resource tạo một security group cho mỗi khóa trong map.
2. **dynamic ingress** tạo nhiều nested ingress block bên trong từng security group theo danh sách rule của nó.

Iterator **rule** giúp phân biệt phần tử rule hiện tại với **each** của resource bên ngoài. Cách đặt tên này đặc biệt hữu ích khi có lồng nhiều vòng lặp.

Dynamic block chỉ hoạt động với nested block được provider công bố trong schema. Nó không tạo resource độc lập và không thể dùng để sinh meta-argument như lifecycle hoặc depends_on. Nếu một cấu trúc cần địa chỉ, vòng đời hoặc quyền quản lý riêng, hãy khai báo resource riêng thay vì gom vào dynamic block.

## 9. Kết hợp for_each và dynamic trong một mô hình

Khi có nhiều nhóm tài nguyên, mỗi nhóm có nhiều cấu hình lồng nhau, có thể dùng map of objects làm mô hình dữ liệu chính. Ví dụ mỗi security group có một tập ingress rule:

~~~hcl
security_groups = {
  web = {
    description = "Ingress for web tier"
    ingress = [
      {
        description = "HTTPS from approved clients"
        from_port   = 443
        to_port     = 443
        protocol    = "tcp"
        cidr_blocks = ["203.0.113.0/24"]
      }
    ]
  }
  admin = {
    description = "Administrative access"
    ingress = [
      {
        description = "SSH from operations network"
        from_port   = 22
        to_port     = 22
        protocol    = "tcp"
        cidr_blocks = ["198.51.100.0/24"]
      },
      {
        description = "HTTPS from operations network"
        from_port   = 443
        to_port     = 443
        protocol    = "tcp"
        cidr_blocks = ["198.51.100.0/24"]
      }
    ]
  }
}
~~~

Resource-level for_each dùng các khóa **web** và **admin** để tạo hai security group. Dynamic block duyệt danh sách ingress riêng của từng nhóm. Thêm một rule vào web chỉ làm thay đổi nested configuration của web; không cần sao chép toàn bộ resource block.

Trong thực tế, cần thiết kế egress, nguồn truy cập và chính sách bảo mật phù hợp. Không dùng ví dụ CIDR minh họa như một allowlist production nếu chưa được phê duyệt.

## 10. Lặp qua module để chuẩn hóa nhiều thành phần

Module cũng hỗ trợ **for_each**. Cách này phù hợp khi một nhóm dịch vụ có cùng cấu trúc nhưng cần triển khai nhiều lần với các input khác nhau.

~~~hcl
variable "services" {
  type = map(object({
    port        = number
    instance_type = string
    subnet_ids  = list(string)
  }))
}

module "service" {
  for_each = var.services
  source   = "./modules/service"

  name          = each.key
  port          = each.value.port
  instance_type = each.value.instance_type
  subnet_ids    = each.value.subnet_ids
}
~~~

Terraform tạo một module instance cho mỗi service key. Các resource bên trong module được nhân bản theo từng module instance và có địa chỉ state chứa khóa tương ứng. Vì vậy, khóa service cũng cần ổn định và có ý nghĩa.

Khi module được lặp, mỗi instance vẫn có thể dùng input khác nhau nhưng dùng cùng source code. Đây là cách giữ một mẫu triển khai nhất quán cho nhiều dịch vụ, đồng thời cho phép thay đổi số lượng dịch vụ bằng dữ liệu đầu vào.

## 11. Giữ khóa for_each ổn định

Với for_each, khóa map hoặc phần tử set trở thành một phần địa chỉ của instance trong Terraform state. Ví dụ:

~~~text
aws_subnet.this["public_a"]
aws_subnet.this["private_app_a"]
~~~

Nếu đổi khóa **private_app_a** thành **application_private_a**, Terraform có thể xem địa chỉ cũ bị xóa và địa chỉ mới được tạo. Dù CIDR và các thuộc tính khác không đổi, thay đổi khóa vẫn ảnh hưởng đến danh tính state.

Với Terraform 1.1 trở lên, khi cần đổi khóa nhưng muốn giữ lại đối tượng hiện có, có thể dùng moved block để thông báo cho Terraform về việc chuyển địa chỉ:

~~~hcl
moved {
  from = aws_subnet.this["private_app_a"]
  to   = aws_subnet.this["application_private_a"]
}
~~~

Mỗi lần đổi khóa cần được review cẩn thận. Moved block phải phản ánh đúng địa chỉ cũ và mới, đồng thời được giữ trong cấu hình đủ lâu để các workspace hoặc môi trường áp dụng thay đổi có thể xử lý việc di chuyển state.

Các khóa for_each phải xác định được trước khi Terraform thực hiện thao tác từ xa. Không dùng ID chỉ có sau khi tạo resource làm khóa nếu Terraform chưa thể biết map key ở giai đoạn plan. Cũng không dùng dữ liệu sensitive làm khóa, vì khóa xuất hiện trong địa chỉ resource và có thể được hiển thị trong plan hoặc state.

## 12. Điều kiện tùy chọn và xử lý dữ liệu thiếu

Một số biến thể có thể không có thuộc tính tùy chọn hoặc không cần sinh nested block. Có thể biểu diễn danh sách rỗng để không tạo block nào:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "ingress_rules" {
  type = list(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))
  default = []
}

resource "aws_security_group" "application" {
  name   = "application"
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

Khi danh sách rỗng, dynamic block không sinh ingress block nào. Cách này rõ ràng hơn việc tạo một rule giả chỉ để thỏa mãn cấu trúc lặp.

Nếu cần dùng một giá trị dự phòng, có thể chuẩn hóa bằng locals, conditional hoặc các hàm phù hợp. Không nên để nhiều biểu thức xử lý null lặp lại ở từng thuộc tính resource. Hãy quyết định chính sách khi thiếu dữ liệu tại một điểm và đặt tên cho kết quả đã chuẩn hóa.

## 13. Kiểm tra dữ liệu đầu vào trước khi nhân bản

Khi một input tạo ra nhiều tài nguyên, một lỗi dữ liệu có thể ảnh hưởng đến nhiều instance. Nên kiểm tra các điều kiện quan trọng ở biến đầu vào.

Ví dụ xác nhận cổng nằm trong miền hợp lệ:

~~~hcl
variable "service_ports" {
  description = "Ports exposed by application services"
  type        = map(number)

  validation {
    condition = alltrue([
      for port in values(var.service_ports) :
      port >= 1 && port <= 65535
    ])
    error_message = "Every service port must be between 1 and 65535."
  }
}
~~~

Có thể dùng validation để kiểm tra định dạng, miền giá trị hoặc các quy tắc nghiệp vụ có thể đánh giá từ input. Với quan hệ giữa nhiều thuộc tính, hãy dùng condition dễ đọc và error_message mô tả cách sửa.

Ngoài validation, cần kiểm tra:

- Các khóa map có duy nhất và ổn định không.
- CIDR có hợp lệ và không chồng lấn theo yêu cầu mạng không.
- Tag chung và tag riêng có quy tắc ưu tiên rõ ràng không.
- Danh sách lặp có thể rỗng hay bắt buộc có phần tử.
- Các giá trị dùng làm khóa đã biết tại plan chưa.
- Việc bỏ một phần tử khỏi map có dẫn tới xóa tài nguyên ngoài ý muốn không.

## 14. Giữ cấu hình dễ đọc và tránh trừu tượng hóa quá mức

Cấu hình động có ích khi các biến thể thực sự cùng một mẫu. Nếu một resource có nhiều ngoại lệ, điều kiện lồng nhau hoặc nhiều nhánh dynamic, người review có thể khó hiểu kết quả cuối cùng.

Một số nguyên tắc tổ chức:

1. Dùng map of objects khi mỗi biến thể có tên và nhiều thuộc tính.
2. Đặt tên khóa thể hiện vai trò, ví dụ **public_a**, **private_app_b** hoặc **worker_batch**.
3. Dùng locals để chuẩn hóa hoặc lọc dữ liệu, không nhồi toàn bộ logic vào một thuộc tính.
4. Tách module khi một nhóm tài nguyên có giao diện, vòng đời hoặc trách nhiệm riêng.
5. Dùng dynamic block cho nested block lặp lại theo schema provider; giữ block tĩnh khi số lượng ít và cấu trúc rõ ràng hơn.
6. Hạn chế conditional lồng nhau; nếu quy tắc có nhiều trường hợp, biểu diễn các trường hợp trong map dữ liệu hoặc locals có tên.
7. Đọc plan để xác nhận mỗi khóa tạo ra đúng địa chỉ và đúng thuộc tính.

Một cấu hình ngắn hơn không tự động dễ bảo trì hơn. Mục tiêu là làm cho quan hệ giữa dữ liệu đầu vào, instance và hành vi triển khai có thể hiểu được khi review.

## 15. Các lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Dùng count cho danh sách có danh tính riêng | Index thay đổi khi thêm hoặc sắp xếp phần tử | Dùng map và for_each với khóa ổn định |
| Khóa for_each chưa biết trong plan | Khóa phụ thuộc vào thuộc tính chỉ có sau apply | Dùng khóa đầu vào ổn định, đã biết trước |
| Dùng dữ liệu sensitive làm khóa | Khóa xuất hiện trong địa chỉ instance | Dùng định danh không nhạy cảm |
| Dynamic block không được chấp nhận | Tên block không có trong schema provider | Kiểm tra tài liệu resource và dùng đúng nested block |
| Nhầm dynamic với resource for_each | Muốn tạo tài nguyên riêng bằng nested block | Dùng resource-level for_each |
| Đổi khóa làm Terraform đề xuất destroy/create | Địa chỉ instance thay đổi | Giữ khóa ổn định hoặc khai báo moved block đúng |
| Map thiếu thuộc tính bắt buộc | Kiểu object hoặc dữ liệu đầu vào không đầy đủ | Khai báo type và validation phù hợp |
| Điều kiện lặp quá phức tạp | Trộn lọc, chuẩn hóa và tạo resource trong cùng biểu thức | Tách thành locals có tên rõ ràng |
| Bỏ phần tử khỏi map mà không xem plan | Instance tương ứng sẽ bị loại khỏi cấu hình mong muốn | Review thao tác destroy trước khi apply |
| Dùng dynamic cho cấu trúc không cần lặp | Trừu tượng hóa làm khó đọc | Giữ block tĩnh khi nó đơn giản hơn |

## 16. Quy trình kiểm tra cấu hình động

Trước khi apply một thay đổi có nhiều biến thể:

1. Kiểm tra kiểu và cấu trúc input map/list/object.
2. Xác nhận khóa for_each ổn định, không sensitive và biết được trong plan.
3. Kiểm tra locals và for expressions có tạo đúng tập phần tử mong muốn.
4. Xác nhận dynamic block sinh đúng nested block theo schema provider.
5. Chạy **terraform fmt -check** và **terraform validate**.
6. Chạy **terraform plan** với input của đúng môi trường.
7. Review địa chỉ resource/module instance, đặc biệt khi thêm, xóa hoặc đổi khóa.
8. Kiểm tra các thay đổi destroy, replacement và thay đổi chính sách bảo mật.
9. Chỉ apply khi tập biến thể và tác động vòng đời đã được xác nhận.

Ví dụ lệnh:

~~~bash
terraform fmt -check
terraform validate
terraform plan
~~~

Plan là nơi kiểm tra kết quả sau khi Terraform mở rộng for_each và dynamic block. Hãy xem cả địa chỉ instance và thuộc tính cuối cùng, thay vì chỉ review phần input map.

## 17. Kết luận

Khi số lượng biến thể tài nguyên tăng, map và object giúp mô tả dữ liệu có cấu trúc; locals và for expressions giúp chuẩn hóa hoặc lọc dữ liệu; for_each tạo các resource hoặc module instance có danh tính riêng; dynamic block tạo các nested block lặp lại theo schema provider.

Hãy chọn cơ chế lặp theo đúng cấp cấu hình, giữ khóa for_each ổn định, kiểm tra kiểu dữ liệu và review plan sau khi Terraform mở rộng cấu hình. Cấu trúc động có tên gọi rõ ràng và ranh giới module hợp lý giúp giảm sao chép, duy trì tính nhất quán và giữ thay đổi hạ tầng có thể kiểm soát khi hệ thống phát triển.
