# Cân bằng giữa cấu hình trùng lặp và lớp trừu tượng quá phức tạp

Trong Infrastructure as Code (IaC), cấu hình có thể được tái sử dụng bằng local values, vòng lặp, module và các thành phần dùng chung. Tái sử dụng giúp giảm việc sao chép, giữ quy tắc nhất quán và làm thay đổi dễ kiểm soát hơn. Tuy nhiên, mỗi lớp trừu tượng cũng tạo thêm giao diện, tham số, phụ thuộc, phiên bản và chi phí tìm hiểu.

Nếu trích xuất quá ít, cùng một quy tắc xuất hiện ở nhiều nơi và dần lệch nhau. Nếu trích xuất quá nhiều, một thay đổi nhỏ có thể phải đi qua nhiều module và tham số tùy chọn khó hiểu. Thiết kế tốt cần cân bằng giữa hai chi phí: **chi phí duy trì cấu hình trùng lặp** và **chi phí duy trì lớp trừu tượng**.

## 1. Cấu hình trùng lặp và lớp trừu tượng là gì?

**Cấu hình trùng lặp** xuất hiện khi nhiều phần của mã khai báo cùng một quy tắc hoặc cùng một cấu trúc. Ví dụ, nhiều nhóm tài nguyên tự định nghĩa lại tag Project, Environment, Owner; nhiều môi trường sao chép cùng một cấu hình mạng; hoặc nhiều security group lặp lại cùng quy tắc truy cập.

Không phải mọi đoạn mã giống nhau đều là trùng lặp cần loại bỏ. Hai tài nguyên có thể giống nhau hôm nay nhưng có vòng đời, chủ sở hữu hoặc yêu cầu thay đổi khác nhau trong tương lai. Nếu gom chúng vào một thành phần chung quá sớm, việc thay đổi riêng một tài nguyên có thể trở nên khó khăn.

**Lớp trừu tượng** là một cấu trúc được tạo ra để che giấu chi tiết và cung cấp giao diện đơn giản hơn. Trong Terraform, các ví dụ phổ biến gồm local values, module, module registry, biến đầu vào, output và cấu trúc dữ liệu dùng chung. Trong các công cụ khác, lớp trừu tượng có thể là template, component, stack hoặc thư viện cấu hình.

Một lớp trừu tượng hữu ích khi nó gom được một trách nhiệm ổn định, giảm lặp lại có ý nghĩa và làm người dùng dễ hiểu kết quả. Nó trở thành gánh nặng khi giao diện phức tạp hơn cấu hình ban đầu, phải hỗ trợ nhiều ngoại lệ hoặc che giấu những khác biệt quan trọng.

## 2. Vì sao không nên áp dụng nguyên tắc DRY một cách máy móc?

DRY (Don't Repeat Yourself) khuyến khích tránh lặp lại cùng một tri thức hoặc quy tắc. Trong IaC, điều cần tránh là lặp lại **quyết định cần được duy trì thống nhất**, chẳng hạn chính sách mã hóa, quy tắc gắn nhãn bắt buộc hoặc cấu trúc mạng tiêu chuẩn.

Nhưng sao chép hai đoạn mã không tự động có nghĩa chúng đại diện cho cùng một quyết định. Ví dụ, hai nhóm ứng dụng có thể cùng dùng một loại máy ảo hôm nay, nhưng một nhóm cần tối ưu chi phí còn nhóm kia cần hiệu năng cao. Nếu gom chúng vào module với nhiều cờ và điều kiện để xử lý mọi khả năng, lớp trừu tượng có thể trở nên khó hiểu hơn hai cấu hình riêng.

Hãy phân biệt ba trường hợp:

- **Lặp cú pháp:** cùng một biểu thức hoặc đoạn cấu hình được viết lại ở nhiều nơi. Local value, vòng lặp hoặc hàm có thể giúp giảm lặp.
- **Lặp quy tắc:** cùng một quyết định kỹ thuật hoặc chính sách phải được duy trì nhất quán. Nên có một nguồn quản lý có thẩm quyền, ví dụ module dùng chung hoặc policy as code.
- **Tương đồng bề ngoài:** các đoạn mã giống nhau nhưng phục vụ mục đích, vòng đời hoặc nhóm sở hữu khác nhau. Có thể giữ riêng để mỗi bên thay đổi độc lập.

Mục tiêu là giảm số nơi phải sửa khi một quy tắc thay đổi, đồng thời giữ cho các khác biệt có ý nghĩa được thể hiện rõ.

## 3. Chi phí của cấu hình trùng lặp

Khi cùng một quy tắc được sao chép, mỗi lần thay đổi cần tìm và sửa tất cả bản sao. Một nơi bị bỏ sót có thể tạo ra môi trường không nhất quán.

Các chi phí thường gặp:

- **Sai lệch theo thời gian:** một môi trường được cập nhật bản vá hoặc chính sách, môi trường khác vẫn giữ cấu hình cũ.
- **Review khó khăn:** pull request phải sửa nhiều đoạn giống nhau, khiến người review khó nhận ra khác biệt thực sự.
- **Kiểm thử phân tán:** mỗi bản sao có thể cần được kiểm tra riêng; một bản sao ít được dùng dễ bị lỗi thời.
- **Khó truy nguyên:** không rõ đoạn cấu hình nào là chuẩn và đoạn nào chỉ là bản sao.
- **Rủi ro bảo mật:** một chính sách quyền, mã hóa hoặc network rule được cập nhật ở phần lớn nhưng không phải tất cả tài nguyên.

Ví dụ, ba nhóm tài nguyên tự khai báo tag Owner và Environment. Khi tổ chức đổi tên tag hoặc bổ sung tag CostCenter, nhóm vận hành phải tìm mọi vị trí. Nếu có một nơi bị bỏ sót, báo cáo chi phí hoặc chính sách tuân thủ có thể không nhận diện được tài nguyên đó.

## 4. Chi phí của lớp trừu tượng

Trích xuất module cũng có chi phí. Mỗi module bổ sung một giao diện cần thiết kế, tài liệu cần duy trì và phiên bản cần quản lý.

| Chi phí | Biểu hiện | Hệ quả |
|---|---|---|
| Giao diện đầu vào | Nhiều biến, cờ boolean và giá trị mặc định | Người gọi khó biết cần truyền gì |
| Logic điều kiện | Nhiều nhánh theo môi trường hoặc loại tài nguyên | Module khó đọc và khó kiểm thử |
| Phụ thuộc | Module gọi module khác hoặc phụ thuộc vào cấu trúc nội bộ | Thay đổi lan qua nhiều lớp |
| Khó tùy chỉnh | Module không thể biểu diễn trường hợp đặc biệt | Người dùng phải thêm workaround hoặc fork |
| Che giấu hành vi | Một input đơn giản tạo ra nhiều tài nguyên hoặc quyền | Plan khó được hiểu nếu không đọc sâu module |
| Quản lý phiên bản | Nhiều repository hoặc nguồn module khác nhau | Cần nâng cấp và tương thích phiên bản |
| Debug | Lỗi phát sinh trong module lồng nhau | Khó xác định đầu vào hoặc lớp gây lỗi |
| Chi phí học tập | Người mới phải hiểu nhiều abstraction trước khi hiểu tài nguyên | Tăng thời gian onboarding và review |

Một module có quá nhiều cờ như enable_public, enable_private, use_special_mode, create_extra_route, allow_legacy_access và skip_validation thường là dấu hiệu phạm vi trách nhiệm đã quá rộng. Những cờ này có thể đại diện cho các kiến trúc khác nhau đang bị ép vào cùng một giao diện.

## 5. Chọn mức tái sử dụng phù hợp

Không phải lúc nào cũng cần tạo module. Có thể đi từ cơ chế đơn giản đến cấu trúc dùng chung có phạm vi rộng hơn.

| Cơ chế | Phù hợp khi | Ví dụ |
|---|---|---|
| Biến và local values | Muốn đặt tên cho biểu thức hoặc quy tắc nội bộ | Tiền tố tên, common tags |
| for_each hoặc count | Nhiều tài nguyên cùng loại có cấu trúc giống nhau | Tạo nhiều subnet hoặc bucket từ map |
| Dynamic block | Lặp các block lồng nhau theo dữ liệu đầu vào | Nhiều ingress rule trong một security group |
| Child module | Một nhóm tài nguyên tạo thành đơn vị có trách nhiệm rõ | Module mạng, module database |
| Module dùng chung có phiên bản | Nhiều root configuration hoặc nhóm cần cùng một năng lực ổn định | Module mạng tiêu chuẩn trong private registry |
| Policy as code | Một quy tắc cần được kiểm tra xuyên suốt nhiều module và repository | Bắt buộc mã hóa, tag và giới hạn vùng |

Hãy chọn cơ chế nhỏ nhất giải quyết đúng vấn đề. Nếu chỉ cần tính một tiền tố tên, local value là đủ. Nếu cần tạo nhiều resource cùng loại từ dữ liệu, for_each thường dễ hiểu hơn việc sao chép resource. Nếu cần đóng gói một nhóm tài nguyên có giao diện và vòng đời rõ, module có thể phù hợp.

## 6. Ví dụ: từ cấu hình lặp sang for_each

Giả sử cần tạo hai bucket lưu log và artifact. Nếu hai resource có cùng cấu trúc và chỉ khác tên, tag hoặc một vài thuộc tính, có thể khai báo riêng:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "payments-prod-logs"

  tags = {
    Project     = "payments"
    Environment = "prod"
    Purpose     = "logs"
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "payments-prod-artifacts"

  tags = {
    Project     = "payments"
    Environment = "prod"
    Purpose     = "artifacts"
  }
}
~~~

Đoạn mã dễ đọc, nhưng cấu trúc resource và các tag chung đang được lặp lại. Nếu số lượng bucket tăng, có thể chuyển sang map đầu vào và for_each:

~~~hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "buckets" {
  type = map(object({
    purpose = string
  }))
}

locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket" "this" {
  for_each = var.buckets

  bucket = format("%s-%s-%s", var.project_name, var.environment, each.key)

  tags = merge(local.common_tags, {
    Purpose = each.value.purpose
  })
}
~~~

Đầu vào có thể là:

~~~hcl
buckets = {
  logs = {
    purpose = "logs"
  }
  artifacts = {
    purpose = "artifacts"
  }
}
~~~

Cách này giữ một định nghĩa resource và dùng dữ liệu để tạo nhiều instance. Nó phù hợp khi các bucket có cùng vòng đời và cùng tập thuộc tính được quản lý.

Tuy nhiên, nếu bucket logs cần retention, lifecycle và quyền truy cập khác hẳn bucket artifacts, việc thêm nhiều thuộc tính tùy chọn và điều kiện vào một resource có thể làm cấu hình khó hiểu. Khi khác biệt trở nên đáng kể, tách thành hai resource hoặc hai module có thể rõ ràng hơn.

Khi chuyển từ resource riêng lẻ sang for_each, địa chỉ resource trong state cũng thay đổi. Cần dùng moved block hoặc quy trình state migration thích hợp để Terraform nhận biết tài nguyên cũ tương ứng với instance mới. Không coi refactor cấu trúc là thay đổi không có tác động; luôn xem plan để tránh đề xuất xóa và tạo lại tài nguyên.

## 7. Khi nào nên trích xuất thành module?

Một module có giá trị khi nó đại diện cho một năng lực hoặc một đơn vị hạ tầng có ranh giới rõ ràng. Các dấu hiệu tốt:

- Có một trách nhiệm mà người dùng có thể mô tả bằng một câu.
- Nhóm tài nguyên thường được tạo, thay đổi và thu hồi cùng nhau.
- Có giao diện đầu vào ổn định, với số lượng tham số vừa phải.
- Có đầu ra hữu ích cho thành phần gọi.
- Có thể kiểm thử và tài liệu hóa độc lập.
- Nhiều môi trường hoặc nhóm thực sự cần cùng hành vi.
- Có một nhóm hoặc chủ sở hữu chịu trách nhiệm duy trì.

Ví dụ, module mạng có thể chịu trách nhiệm tạo VPC, subnet, route table và các liên kết cần thiết. Người gọi cung cấp CIDR, vùng, cấu hình subnet và tag; module trả về VPC ID, subnet ID và các thông tin cần thiết cho module khác.

Một module tốt giúp người gọi hiểu rõ kết quả từ tên và giao diện. Người gọi không cần biết từng chi tiết nội bộ, nhưng phải biết module tạo những tài nguyên gì, có quyền gì, chi phí nào có thể phát sinh và những thay đổi nào có thể thay thế tài nguyên.

### Ví dụ về giao diện module mạng

Cấu trúc thư mục:

~~~text
modules/
  network/
    main.tf
    variables.tf
    outputs.tf
~~~

Đầu vào của module:

~~~hcl
variable "name" {
  type        = string
  description = "Tên mạng"
}

variable "cidr_block" {
  type        = string
  description = "CIDR của VPC"
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
  description = "Các subnet riêng cần tạo"
}

variable "tags" {
  type    = map(string)
  default = {}
}
~~~

Tài nguyên trong module có thể dùng dữ liệu đầu vào:

~~~hcl
resource "aws_vpc" "this" {
  cidr_block = var.cidr_block

  tags = merge(var.tags, {
    Name = var.name
  })
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(var.tags, {
    Name = format("%s-%s", var.name, each.key)
    Tier = "private"
  })
}
~~~

Đầu ra công bố thông tin cần thiết:

~~~hcl
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "ID các subnet riêng theo tên"
  value = {
    for name, subnet in aws_subnet.private :
    name => subnet.id
  }
}
~~~

Root module sử dụng thành phần này:

~~~hcl
module "network" {
  source = "./modules/network"

  name       = format("%s-%s-network", var.project_name, var.environment)
  cidr_block = var.vpc_cidr

  private_subnets = var.private_subnets
  tags            = local.common_tags
}
~~~

Đây là một ranh giới có ý nghĩa: module mạng sở hữu các tài nguyên mạng và cung cấp ID cho thành phần khác. Nếu sau này cách tạo subnet thay đổi nhưng giao diện và ý nghĩa đầu ra được giữ ổn định, người gọi có thể không cần thay đổi.

## 8. Thiết kế giao diện module vừa đủ

Giao diện module nên diễn đạt những quyết định mà người gọi thực sự cần kiểm soát. Không nên phơi bày mọi thuộc tính của provider nếu phần lớn người dùng không cần thay đổi chúng.

Một giao diện tốt thường có:

- **Tên rõ ràng:** biến nói lên ý nghĩa, không chỉ tên thuộc tính của provider.
- **Kiểu dữ liệu cụ thể:** dùng string, number, bool, list, map hoặc object phù hợp.
- **Mô tả và validation:** giải thích yêu cầu, giới hạn giá trị và điều kiện hợp lệ.
- **Giá trị mặc định có chủ đích:** chỉ đặt mặc định khi đó là hành vi an toàn và phù hợp với phần lớn trường hợp.
- **Outputs ổn định:** chỉ công bố thông tin mà module gọi cần dùng.
- **Quyền sở hữu rõ:** module quản lý tài nguyên nào và không quản lý phần nào.

Không nên tạo một biến boolean cho mọi biến thể nhỏ. Ví dụ, module mạng có thể có enable_nat, enable_vpn, enable_firewall, enable_peering, enable_endpoint, enable_flow_logs và nhiều biến khác. Nếu các tính năng này có vòng đời hoặc yêu cầu khác nhau, hãy cân nhắc tách thành module hoặc thành phần riêng để người dùng lắp ghép theo nhu cầu.

### Dùng object để nhóm dữ liệu liên quan

Nếu nhiều giá trị luôn được truyền cùng nhau và có ý nghĩa chung, có thể nhóm thành object:

~~~hcl
variable "network" {
  type = object({
    name       = string
    cidr_block = string
    private_subnets = map(object({
      cidr_block        = string
      availability_zone = string
    }))
  })

  description = "Cấu hình mạng của ứng dụng"
}
~~~

Object giúp thể hiện cấu trúc đầu vào, nhưng không nên gom những giá trị không liên quan chỉ để giảm số biến. Một object khổng lồ chứa cấu hình mạng, database, backup, logging và quyền truy cập sẽ làm giao diện khó hiểu và gắn kết các trách nhiệm độc lập.

## 9. Tránh module tổng hợp quá nhiều trách nhiệm

Một module lớn có thể tạo mạng, database, cluster, IAM role, máy chủ, logging và triển khai ứng dụng chỉ bằng một lần gọi. Ban đầu cách này có vẻ thuận tiện, nhưng một thay đổi nhỏ ở một phần có thể ảnh hưởng tới toàn bộ hệ thống.

Dấu hiệu module đã trở thành một lớp trừu tượng quá rộng:

- Tên module mô tả một sản phẩm hoặc toàn bộ môi trường thay vì một trách nhiệm.
- Có nhiều biến chỉ dùng trong một nhánh điều kiện.
- Outputs chứa nhiều thông tin ít người gọi sử dụng.
- Thay đổi một thành phần buộc phải nâng phiên bản toàn bộ module.
- Module cần biết quá nhiều chi tiết về cấu trúc nội bộ của thành phần khác.
- Người dùng phải bật/tắt nhiều cờ để tránh tạo tài nguyên không cần thiết.
- Khó kiểm thử một tính năng mà không tạo cả hệ thống.

Hãy chia theo ranh giới trách nhiệm và vòng đời. Ví dụ:

~~~mermaid
flowchart TD
    A["Root configuration"] --> B["Network module"]
    A --> C["Database module"]
    A --> D["Compute module"]
    A --> E["Observability module"]
    B --> D
    B --> C
    D --> E
    C --> E
~~~

Root module điều phối các thành phần và truyền đầu ra cần thiết. Mỗi module tập trung vào một nhóm tài nguyên có trách nhiệm rõ. Không nhất thiết mọi dự án đều phải có đúng các module này; ranh giới cần phản ánh kiến trúc và cách tổ chức thực tế.

## 10. Tái sử dụng không đồng nghĩa với chia sẻ mọi thứ

Có những quy tắc nên được dùng chung ở phạm vi rộng, nhưng cũng có những chi tiết nên giữ cục bộ.

| Nội dung | Phạm vi dùng chung phù hợp | Lý do |
|---|---|---|
| Tag bắt buộc và tiêu chuẩn mã hóa | Chính sách hoặc module nền tảng dùng chung | Cần nhất quán và có thể kiểm tra tập trung |
| Quy tắc đặt tên dự án | Local value hoặc thư viện quy ước chung | Dễ tái sử dụng nhưng vẫn cho phép từng module có tên riêng |
| Cấu trúc mạng chuẩn | Module mạng dùng chung | Có trách nhiệm và giao diện tương đối ổn định |
| Tên bucket riêng của ứng dụng | Root/module ứng dụng | Phụ thuộc nghiệp vụ và vòng đời riêng |
| Cấu hình đặc thù của một database | Module database hoặc cấu hình cục bộ | Không nên thêm cờ cho mọi ngoại lệ vào module chung |
| Quy tắc bảo mật bắt buộc | Policy as code và kiểm tra CI | Cần áp dụng xuyên nhiều module, kể cả module bên thứ ba |
| Phiên bản artifact ứng dụng | Pipeline phát hành | Thuộc vòng đời ứng dụng, không phải vòng đời hạ tầng |

Một số quy tắc như mã hóa hoặc giới hạn vùng không nên chỉ dựa vào việc mọi người đều gọi cùng module. Module có thể bị bỏ qua hoặc có phiên bản cũ. Policy as code và kiểm soát quyền ở nền tảng giúp áp dụng quy tắc xuyên suốt ngay cả khi cấu hình được viết theo nhiều cách.

## 11. Tác động tới state, dependency và vòng đời tài nguyên

Module là ranh giới tổ chức mã, không tự động là ranh giới state. Nhiều child module thường cùng nằm trong state của root module gọi chúng. Chia module không có nghĩa là có thể triển khai hoặc khóa từng module độc lập.

Điều này quan trọng khi refactor:

- Đổi vị trí resource vào child module có thể làm thay đổi địa chỉ resource trong state.
- Đổi tên module hoặc resource có thể khiến Terraform xem đó là tài nguyên mới nếu không có moved block hoặc state migration phù hợp.
- Thay đổi input có thể làm resource được cập nhật hoặc thay thế.
- Thay đổi outputs có thể ảnh hưởng tới module gọi và pipeline.
- Tách state tạo ra ranh giới triển khai mới, cần thiết kế dependency và cách truyền dữ liệu giữa state.

Khi tái cấu trúc, hãy xem plan để phát hiện hành động destroy/create ngoài dự kiến. Dùng moved block khi phù hợp để khai báo việc chuyển địa chỉ resource trong cùng state. Với việc chuyển giữa các state khác nhau, cần quy trình migration state có kiểm soát và bảo đảm không để hai state cùng quản lý một tài nguyên.

Không nên tách module chỉ vì muốn có nhiều thư mục hơn. Ranh giới nên phản ánh trách nhiệm, quyền sở hữu và nhu cầu thay đổi độc lập.

## 12. Phiên bản và tương thích của module dùng chung

Khi nhiều root configuration cùng dùng một module, thay đổi giao diện có thể ảnh hưởng tới nhiều nhóm. Module dùng chung cần có chính sách phiên bản.

Một số nguyên tắc:

- Pin phiên bản module hoặc commit đã được kiểm tra trong môi trường production.
- Thay đổi bổ sung tương thích nên được phát hành theo quy ước phiên bản của tổ chức.
- Thay đổi tên input, kiểu dữ liệu, default hoặc output cần được đánh giá như thay đổi giao diện.
- Thay đổi có thể phá vỡ người gọi nên có hướng dẫn migration và phiên bản mới phù hợp.
- Không tự động lấy phiên bản mới nhất trong pipeline production nếu chưa có bước review và kiểm thử.
- Duy trì changelog, ví dụ sử dụng và thông tin về hành vi có thể thay thế tài nguyên.

Module dùng chung không nên bị thay đổi chỉ để đáp ứng một ngoại lệ riêng của một dự án. Nếu yêu cầu mới chỉ có ý nghĩa với một nhóm, hãy xem xét cấu hình cục bộ hoặc module chuyên biệt. Nếu nhiều nhóm thực sự cần, có thể thiết kế thay đổi giao diện và kiểm thử trước khi phát hành.

## 13. Kiểm thử và tài liệu hóa mức trừu tượng

Một module được dùng lại nhiều nơi có ảnh hưởng rộng. Vì vậy, mức độ kiểm thử nên tương ứng với phạm vi sử dụng và rủi ro.

Có thể kết hợp:

- **Format và validate:** kiểm tra định dạng và cấu trúc Terraform.
- **Static analysis:** kiểm tra lỗi phổ biến, cấu hình bảo mật và quy ước.
- **Unit-style tests:** kiểm tra logic locals, validation và đầu vào theo các trường hợp.
- **Plan tests:** xác minh module đề xuất đúng tài nguyên và thuộc tính.
- **Integration tests:** triển khai trong môi trường tạm để kiểm tra tương tác với provider.
- **Policy checks:** xác minh các yêu cầu bắt buộc như mã hóa, tag, vùng và quyền.
- **Compatibility tests:** thử module với các đầu vào và phiên bản provider được hỗ trợ.

Tài liệu module cần trả lời: module tạo những gì, cần đầu vào nào, đầu ra nào có thể sử dụng, quyền nào được yêu cầu, tài nguyên nào có thể bị thay thế và cách nâng cấp phiên bản.

Một module ít người dùng nhưng giao diện đơn giản có thể chỉ cần tài liệu ngắn. Một module nền tảng được hàng chục nhóm gọi cần ví dụ, quy ước phiên bản, kiểm thử và hướng dẫn migration đầy đủ hơn.

## 14. Quy trình quyết định có nên trích xuất hay không

Khi thấy một đoạn cấu hình lặp lại, hãy làm theo trình tự:

1. **Xác định điều đang lặp:** là cú pháp, quy tắc, dữ liệu hay chỉ là hai đoạn mã trông giống nhau?
2. **So sánh vòng đời:** các tài nguyên có thường được tạo, thay đổi và thu hồi cùng nhau không?
3. **So sánh lý do thay đổi:** các nhóm sử dụng có cùng chính sách và cùng nhu cầu trong tương lai không?
4. **Chọn cơ chế nhỏ nhất:** local value, for_each, dynamic block, child module hay policy as code.
5. **Thiết kế giao diện:** chỉ đưa ra các input và output cần thiết; tránh cờ và ngoại lệ không có người sở hữu.
6. **Kiểm tra tác động state:** xác định địa chỉ resource có đổi không và có cần migration hay moved block không.
7. **Kiểm thử và review:** so sánh plan trước/sau, kiểm tra tài nguyên được tạo và đánh giá khả năng đọc.
8. **Theo dõi sau khi dùng lại:** nếu module liên tục cần workaround, xem lại ranh giới hoặc giao diện.

Một bảng quyết định đơn giản:

| Câu hỏi | Nếu có | Nếu không |
|---|---|---|
| Các đoạn mã thể hiện cùng một quy tắc cần giữ thống nhất? | Cân nhắc đưa quy tắc vào một nguồn dùng chung | Giữ riêng nếu chỉ giống cú pháp |
| Các tài nguyên cùng loại và khác chủ yếu ở dữ liệu? | Dùng for_each hoặc cấu trúc dữ liệu | Giữ resource riêng hoặc xem xét module khác nhau |
| Nhóm tài nguyên có một trách nhiệm và vòng đời rõ? | Cân nhắc child module | Không gom chỉ để giảm số dòng |
| Nhiều root configuration thực sự cần cùng hành vi? | Cân nhắc module có phiên bản | Dùng module cục bộ hoặc cấu hình riêng |
| Giao diện module cần nhiều cờ ngoại lệ? | Xem lại ranh giới và chia trách nhiệm | Giao diện có thể đủ đơn giản |
| Refactor có thể đổi địa chỉ state hoặc thay tài nguyên? | Lập kế hoạch migration và review plan | Vẫn kiểm tra plan để xác nhận |

## 15. Những lỗi thường gặp

**Trích xuất module ngay khi thấy hai đoạn giống nhau.** Hai đoạn có thể chỉ giống ở hiện tại nhưng có lý do thay đổi khác nhau. Trước khi gom, hãy xác định quy tắc chung và vòng đời.

**Cố loại bỏ mọi dòng lặp.** Một chút lặp lại có thể giúp cấu hình dễ đọc và cho phép hai thành phần tiến hóa độc lập. Không nên tạo module chỉ để giảm số dòng.

**Tạo module với quá nhiều biến tùy chọn.** Nhiều cờ boolean và nhánh điều kiện cho thấy module đang gánh nhiều trách nhiệm. Hãy chia thành các thành phần có giao diện rõ.

**Tạo module quá chung chung.** Một module chỉ chuyển tiếp mọi thuộc tính của provider nhưng không tạo ra quy ước hoặc giá trị dùng chung có thể chỉ thêm một lớp phải đọc và nâng cấp.

**Dùng module để thay thế policy as code.** Module chung có thể bị bỏ qua hoặc dùng phiên bản cũ. Chính sách bắt buộc nên được kiểm tra độc lập ở pipeline hoặc nền tảng.

**Không xem xét state khi refactor.** Di chuyển resource vào module hoặc đổi địa chỉ có thể khiến plan đề xuất xóa và tạo lại. Cần dùng moved block hoặc migration phù hợp và xác minh plan.

**Không quản lý phiên bản module.** Thay đổi module dùng chung có thể ảnh hưởng nhiều môi trường. Pin phiên bản và kiểm thử nâng cấp trước khi áp dụng rộng.

**Gom các thành phần có vòng đời khác nhau.** Ví dụ, tạo mạng và phát hành phiên bản ứng dụng trong cùng một module làm hai quy trình khó thay đổi độc lập. Chia theo trách nhiệm và vòng đời.

**Không có chủ sở hữu cho abstraction.** Module dùng chung mà không có người duy trì dễ tích lũy ngoại lệ và lỗi thời. Mỗi thành phần dùng chung cần chủ sở hữu, tài liệu và quy trình tiếp nhận thay đổi.

## 16. Ghi nhớ

Tái sử dụng cấu hình nhằm duy trì một quy tắc chung tại đúng một nơi và làm các thành phần liên quan nhất quán. Tuy nhiên, lớp trừu tượng cũng tạo chi phí về giao diện, phụ thuộc, kiểm thử, phiên bản và khả năng gỡ lỗi.

Hãy phân biệt lặp cú pháp với lặp quy tắc và sự tương đồng bề ngoài. Dùng local values hoặc vòng lặp cho những mẫu đơn giản; dùng module khi có một trách nhiệm và vòng đời rõ; dùng policy as code cho quy tắc bắt buộc xuyên nhiều thành phần. Giữ khác biệt có ý nghĩa ở nơi chúng thuộc về, thiết kế giao diện module vừa đủ và kiểm tra tác động tới state trước khi refactor.

Một cấu hình tốt không phải là cấu hình có ít dòng nhất. Đó là cấu hình mà người vận hành có thể hiểu, review, kiểm thử, tái sử dụng và thay đổi mà không tạo ra rủi ro không cần thiết.
