# Khi nào nên tách thành phần hạ tầng dùng lại

Khi một dự án Infrastructure as Code (IaC) phát triển, nhiều cấu hình bắt đầu có những đoạn giống nhau: mạng con, nhóm bảo mật, máy chủ, bucket, cơ sở dữ liệu hoặc quy tắc giám sát. Sao chép cấu hình giúp triển khai nhanh lúc đầu, nhưng về sau mỗi bản sao có thể thay đổi theo một hướng khác nhau. Khi cần sửa một chính sách chung, nhóm phải tìm và cập nhật nhiều nơi, đồng thời kiểm tra xem có nơi nào bị bỏ sót hay không.

Tách thành phần hạ tầng dùng lại thành module hoặc component có thể giảm lặp và tạo ranh giới trách nhiệm rõ ràng. Tuy nhiên, không phải đoạn mã giống nhau nào cũng nên trở thành module. Một module chỉ có ích khi nó gom được một trách nhiệm có ý nghĩa, có giao diện ổn định và giúp việc thay đổi, kiểm thử hoặc vận hành dễ hơn.

Bài viết tập trung vào câu hỏi: khi nào nên tách một thành phần hạ tầng dùng lại, khi nào nên giữ cấu hình tại nơi sử dụng và làm thế nào để thực hiện việc tách mà không gây thay đổi ngoài dự kiến.

## 1. Thành phần dùng lại là gì?

Thành phần dùng lại là một đơn vị cấu hình mô tả một trách nhiệm hạ tầng có thể được gọi từ nhiều nơi hoặc quản lý như một phần riêng. Trong Terraform, cách phổ biến là child module. Trong Pulumi, có thể dùng component resource hoặc package. Trong CloudFormation, có thể dùng nested stack hoặc module. Trong Ansible, có thể dùng role để đóng gói tác vụ cấu hình.

Ví dụ, một dịch vụ web nội bộ có thể cần:

- Một nhóm bảo mật với quy tắc truy cập theo chính sách của tổ chức.
- Một hoặc nhiều máy chủ hoặc một nhóm compute.
- Các tag chuẩn để nhận diện môi trường và chủ sở hữu.
- Cấu hình giám sát cơ bản.
- Các output như ID tài nguyên hoặc địa chỉ nội bộ.

Nếu nhiều dịch vụ cần cùng mô hình này, nhóm có thể tạo một module web-service nhận các tham số như tên dịch vụ, môi trường, subnet, loại máy chủ và dải mạng được phép truy cập. Module công bố những thông tin mà root configuration cần dùng.

Thành phần dùng lại không nhất thiết là một tập hợp lớn. Nó có thể là một nhóm tài nguyên nhỏ, miễn là nhóm tài nguyên đó có trách nhiệm rõ ràng và được thay đổi như một đơn vị.

## 2. Vì sao cần cân nhắc tách module?

Việc tách module có thể đem lại các lợi ích sau:

**Giảm lặp cấu hình.** Một quy tắc chung được định nghĩa một lần và dùng ở nhiều nơi. Khi cần sửa, nhóm có một nơi rõ ràng để cập nhật.

**Giữ hành vi nhất quán.** Các dịch vụ có cùng yêu cầu về tag, mã hóa, logging hoặc quyền truy cập có thể dùng chung một cách triển khai.

**Tạo giao diện rõ ràng.** Người gọi biết module cần những đầu vào nào và nhận được những đầu ra nào mà không phải hiểu toàn bộ chi tiết bên trong.

**Kiểm thử độc lập.** Module có thể có ví dụ, test và chính sách riêng. Lỗi trong thành phần dùng chung được phát hiện trước khi lan đến nhiều môi trường.

**Phân định trách nhiệm.** Một nhóm có thể sở hữu module nền tảng, trong khi nhóm ứng dụng sử dụng module qua giao diện được công bố.

**Giảm chi phí thay đổi dài hạn.** Khi cùng một hành vi được dùng ở nhiều nơi, cập nhật một module thường dễ kiểm soát hơn sửa nhiều bản sao.

Tuy nhiên, module cũng tạo ra chi phí: phải thiết kế input/output, viết tài liệu, quản lý phiên bản, kiểm thử tương thích và hỗ trợ người dùng module. Nếu module chỉ được gọi một lần, có rất ít logic và không có ranh giới trách nhiệm riêng, chi phí này có thể lớn hơn lợi ích.

## 3. Những dấu hiệu cho thấy nên tách thành phần dùng lại

Không có một con số cố định về số lần lặp để quyết định tách module. Hai bản sao nhỏ chưa chắc cần trừu tượng hóa; một thành phần chỉ xuất hiện một lần vẫn có thể cần module nếu nó phức tạp, có vòng đời riêng hoặc được đội khác quản lý. Hãy xem xét nhiều tín hiệu cùng lúc.

### Cùng một trách nhiệm xuất hiện ở nhiều nơi

Nếu nhiều cấu hình tạo cùng một loại thành phần và tuân theo cùng một chính sách, việc trích xuất có thể có lợi.

Ví dụ, các dịch vụ catalog, payments và search đều cần nhóm máy chủ web với:

- Tag theo môi trường và nhóm sở hữu.
- Quy tắc bảo mật theo chuẩn chung.
- Cấu hình logging giống nhau.
- Các thuộc tính đầu vào tương tự.

Nếu các đoạn cấu hình này thay đổi cùng nhau mỗi khi chính sách nền tảng cập nhật, chúng có thể thuộc về một module dùng chung.

### Các thành phần thay đổi cùng nhau

Câu hỏi quan trọng là: khi yêu cầu thay đổi, các phần này có thường phải được cập nhật cùng nhau không?

Một nhóm tài nguyên có cùng mục đích và cùng vòng đời thường là ứng viên tốt. Ví dụ, máy chủ ứng dụng và nhóm bảo mật chuyên dụng của nó có thể được tạo, kiểm thử và thay đổi như một đơn vị.

Ngược lại, nếu mạng dùng chung có vòng đời riêng và được đội nền tảng quản lý, không nên đưa mạng đó vào module ứng dụng chỉ vì máy chủ cần ID mạng. Module ứng dụng nên nhận subnet ID qua input hoặc dùng một giao diện tra cứu được kiểm soát.

### Có thể xác định giao diện đầu vào và đầu ra ổn định

Một module có thể được gọi lại khi người thiết kế xác định được:

- Các giá trị người gọi phải cung cấp.
- Các giá trị có thể dùng mặc định an toàn.
- Các quy tắc kiểm tra đầu vào.
- Những thuộc tính module cần công bố.
- Những phụ thuộc bên ngoài mà người gọi phải chuẩn bị.

Nếu module cần đọc biến nội bộ của root module, phụ thuộc vào tên file của môi trường hoặc tự đoán tài khoản triển khai, ranh giới chưa rõ. Đây là dấu hiệu cần thiết kế lại giao diện trước khi tái sử dụng.

### Có nhu cầu kiểm thử hoặc phát hành độc lập

Một thành phần có thể đáng tách nếu nhóm muốn kiểm thử nó trong môi trường riêng, phát hành phiên bản riêng hoặc thay đổi nó theo lịch khác với phần còn lại.

Ví dụ, module tạo database có thể có yêu cầu kiểm thử bảo mật, backup, mã hóa và nâng cấp schema riêng. Tách module giúp tập trung các kiểm tra đó ở một nơi, dù chỉ một root configuration sử dụng nó.

### Có chủ sở hữu và trách nhiệm vận hành rõ ràng

Module thường hữu ích khi một nhóm chịu trách nhiệm duy trì nó và các nhóm khác sử dụng thông qua giao diện ổn định. Người sở hữu cần biết ai tiếp nhận yêu cầu thay đổi, ai review, ai phát hành phiên bản và cách thông báo thay đổi có ảnh hưởng.

Nếu không ai chịu trách nhiệm cho module dùng chung, nó có thể trở thành một điểm nghẽn hoặc một lớp trừu tượng lỗi thời.

## 4. Khi nào nên giữ cấu hình tại nơi sử dụng?

Không nên tách module chỉ để làm file ngắn hơn. Một số trường hợp nên giữ cấu hình trực tiếp trong root module:

- Tài nguyên nhỏ, đơn giản và chỉ được sử dụng ở một nơi.
- Đoạn cấu hình chỉ có vài thuộc tính và không có chính sách hoặc vòng đời riêng.
- Hai đoạn trông giống nhau nhưng biểu đạt các yêu cầu nghiệp vụ khác nhau.
- Việc tạo module buộc phải thêm nhiều cờ tùy chọn hoặc nhánh điều kiện.
- Người dùng module phải hiểu nhiều lớp gián tiếp mới biết tài nguyên nào được tạo.
- Giao diện chưa ổn định vì yêu cầu vẫn đang thay đổi nhanh.

Ví dụ, hai bucket có cùng loại resource nhưng một bucket chứa log tạm, bucket còn lại lưu dữ liệu nghiệp vụ. Chúng có thể giống nhau về cú pháp, nhưng chính sách lưu trữ, thời hạn, mã hóa, quyền truy cập và vòng đời rất khác nhau. Gộp chúng vào một module tổng quát với nhiều cờ có thể khiến chính sách khó hiểu hơn.

Cũng cần phân biệt lặp cú pháp với lặp kiến thức. Hai đoạn mã giống nhau chưa chắc đại diện cho cùng một quy tắc. Ngược lại, hai đoạn có cú pháp khác nhau vẫn có thể thực hiện cùng một chính sách cần được quản lý thống nhất.

## 5. Khung quyết định trước khi tách module

Có thể dùng bảng câu hỏi sau trong quá trình review:

| Câu hỏi | Tín hiệu thuận lợi cho việc tách |
|---|---|
| Có nhiều nơi dùng cùng hành vi không? | Có cấu hình lặp và các nơi cần cùng chính sách |
| Các tài nguyên có cùng trách nhiệm không? | Chúng cùng phục vụ một mục đích vận hành |
| Chúng có cùng vòng đời không? | Thường được tạo, thay đổi và hủy cùng nhau |
| Có giao diện ổn định không? | Có thể xác định input, output và validation rõ |
| Có thể kiểm thử độc lập không? | Có ví dụ và tiêu chí kiểm tra riêng |
| Có người sở hữu không? | Nhóm chịu trách nhiệm duy trì và hỗ trợ |
| Việc tái sử dụng giảm chi phí không? | Lợi ích dài hạn lớn hơn chi phí versioning và hỗ trợ |
| Có thể tránh phụ thuộc ngầm không? | Module chỉ dùng input, output và provider được khai báo |

Nếu nhiều câu trả lời là có, việc tách có cơ sở. Nếu chỉ có một đoạn mã trùng lặp nhỏ và không có nhu cầu thay đổi cùng nhau, có thể tiếp tục giữ mã tại nơi sử dụng.

Một cách đánh giá hữu ích là so sánh hai chi phí:

- **Chi phí giữ nguyên:** sửa nhiều bản sao, kiểm tra các nơi sử dụng, nguy cơ lệch cấu hình và khó chia sẻ cải tiến.
- **Chi phí tách:** thiết kế giao diện, kiểm thử, tài liệu, quản lý phiên bản, tương thích ngược và hỗ trợ người dùng.

Không cần tính thành con số chính xác. Mục đích là làm rõ lý do và tránh tách module chỉ vì cảm giác mã nguồn cần được trừu tượng hóa.

## 6. Ranh giới module: cohesion, coupling và vòng đời

Một module tốt thường có tính gắn kết nội bộ cao (high cohesion) và phụ thuộc bên ngoài thấp (low coupling).

**Cohesion** thể hiện mức độ các tài nguyên trong module cùng phục vụ một trách nhiệm. Ví dụ, nhóm máy chủ ứng dụng, nhóm bảo mật và cấu hình giám sát cơ bản có thể cùng thuộc module service-node nếu chúng được vận hành như một đơn vị.

**Coupling** thể hiện mức độ module phụ thuộc vào chi tiết của module hoặc môi trường khác. Nếu module cần hàng chục input để điều khiển từng thuộc tính nhỏ của mọi resource, hoặc phải biết cấu trúc thư mục của người gọi, coupling đang cao.

Một ranh giới hợp lý thường có:

- Một mục đích dễ mô tả bằng một câu.
- Tập hợp tài nguyên thay đổi cùng nhau.
- Số lượng input vừa đủ để biểu diễn các khác biệt có chủ đích.
- Output nhỏ và có ý nghĩa với người gọi.
- Không đọc file hoặc local của root module.
- Không sở hữu tài nguyên do module khác quản lý.
- Có thể kiểm thử bằng một ví dụ đại diện.

### Đừng gộp các vòng đời khác nhau

Giả sử mạng dùng chung do đội nền tảng quản lý, còn máy chủ ứng dụng do đội sản phẩm quản lý. Hai thành phần có quan hệ phụ thuộc nhưng không nhất thiết cùng một module.

Mạng có thể được thay đổi theo lịch bảo trì riêng, trong khi máy chủ ứng dụng được triển khai thường xuyên. Gộp chúng vào một module làm tăng liên kết và khiến một thay đổi nhỏ của ứng dụng có thể kéo theo plan ở phạm vi mạng.

Trong trường hợp này, module ứng dụng nhận subnet ID do root module truyền vào. Mối quan hệ dữ liệu vẫn rõ mà quyền sở hữu và vòng đời được tách biệt.

## 7. Ví dụ: từ cấu hình lặp đến module dùng chung

Giả sử hai dịch vụ catalog và payments đều cần một máy chủ ứng dụng cùng nhóm bảo mật. Ban đầu, mỗi dịch vụ khai báo resource riêng:

~~~hcl
resource "aws_security_group" "catalog" {
  name        = "catalog"
  description = "Security group for catalog"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from approved networks"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidr_blocks
  }
}

resource "aws_instance" "catalog" {
  ami                    = var.catalog_ami_id
  instance_type          = var.catalog_instance_type
  subnet_id              = var.catalog_subnet_id
  vpc_security_group_ids = [aws_security_group.catalog.id]

  tags = {
    Name        = "catalog"
    Environment = var.environment
  }
}
~~~

Dịch vụ payments có một nhóm resource tương tự, với các biến và tên khác. Khi chính sách HTTPS, tag hoặc cấu hình máy chủ thay đổi, cả hai phần phải được rà soát.

Nếu hai dịch vụ thực sự tuân theo cùng một mô hình vận hành, có thể trích xuất thành module service-node.

Cấu trúc module:

~~~text
modules/service-node/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── README.md
~~~

File variables.tf định nghĩa giao diện:

~~~hcl
variable "name" {
  description = "Tên định danh của dịch vụ"
  type        = string
}

variable "environment" {
  description = "Môi trường triển khai"
  type        = string
}

variable "vpc_id" {
  description = "ID mạng ảo chứa máy chủ"
  type        = string
}

variable "subnet_id" {
  description = "ID mạng con dành cho máy chủ"
  type        = string
}

variable "ami_id" {
  description = "ID image đã được kiểm thử"
  type        = string
}

variable "instance_type" {
  description = "Loại máy chủ"
  type        = string
}

variable "allowed_cidr_blocks" {
  description = "Các dải mạng được phép truy cập HTTPS"
  type        = list(string)
}

variable "tags" {
  description = "Các tag bổ sung"
  type        = map(string)
  default     = {}
}
~~~

File main.tf chứa các tài nguyên thuộc trách nhiệm của module:

~~~hcl
resource "aws_security_group" "service" {
  name        = format("%s-%s", var.name, var.environment)
  description = format("Security group for %s", var.name)
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from approved networks"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidr_blocks
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name        = format("%s-%s", var.name, var.environment)
    Environment = var.environment
  })
}

resource "aws_instance" "service" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.service.id]

  tags = merge(var.tags, {
    Name        = format("%s-%s", var.name, var.environment)
    Environment = var.environment
  })
}
~~~

File outputs.tf chỉ công bố những thông tin người gọi cần:

~~~hcl
output "instance_id" {
  description = "ID máy chủ của dịch vụ"
  value       = aws_instance.service.id
}

output "private_ip" {
  description = "Địa chỉ IP nội bộ của máy chủ"
  value       = aws_instance.service.private_ip
}

output "security_group_id" {
  description = "ID nhóm bảo mật của dịch vụ"
  value       = aws_security_group.service.id
}
~~~

Root module gọi cùng module cho hai dịch vụ:

~~~hcl
module "catalog" {
  source = "../../modules/service-node"

  name                 = "catalog"
  environment          = var.environment
  vpc_id               = module.network.vpc_id
  subnet_id            = module.network.catalog_subnet_id
  ami_id               = var.catalog_ami_id
  instance_type        = var.catalog_instance_type
  allowed_cidr_blocks = var.application_cidr_blocks
  tags                 = local.common_tags
}

module "payments" {
  source = "../../modules/service-node"

  name                 = "payments"
  environment          = var.environment
  vpc_id               = module.network.vpc_id
  subnet_id            = module.network.payments_subnet_id
  ami_id               = var.payments_ami_id
  instance_type        = var.payments_instance_type
  allowed_cidr_blocks = var.application_cidr_blocks
  tags                 = local.common_tags
}
~~~

Hai lần gọi dùng chung cách triển khai nhưng nhận các giá trị khác nhau. Module giữ các quy tắc chung; root module quyết định tên dịch vụ, subnet, image và kích thước máy chủ.

Các quy tắc mạng trong ví dụ chỉ nhằm minh họa cấu trúc module. Cấu hình thực tế cần được điều chỉnh theo kiến trúc, chính sách bảo mật và yêu cầu truy cập của từng dịch vụ.

## 8. Dùng for_each khi nhiều instance có cùng cấu trúc

Nếu có nhiều thành phần cùng loại, root module có thể dùng for_each để tạo nhiều instance của một module từ một map cấu hình. Cách này hữu ích khi các thành phần có cùng giao diện và khác nhau chủ yếu ở dữ liệu đầu vào.

Ví dụ:

~~~hcl
variable "services" {
  type = map(object({
    vpc_id               = string
    subnet_id            = string
    ami_id               = string
    instance_type        = string
    allowed_cidr_blocks = list(string)
  }))
}

module "service" {
  for_each = var.services
  source   = "../../modules/service-node"

  name                 = each.key
  environment          = var.environment
  vpc_id               = each.value.vpc_id
  subnet_id            = each.value.subnet_id
  ami_id               = each.value.ami_id
  instance_type        = each.value.instance_type
  allowed_cidr_blocks = each.value.allowed_cidr_blocks
  tags                 = local.common_tags
}

output "service_instance_ids" {
  value = {
    for name, service in module.service :
    name => service.instance_id
  }
}
~~~

Cách này giảm lặp ở root module khi danh sách dịch vụ có cùng cấu trúc. Tuy nhiên, không nên dùng for_each để ép các thành phần khác bản chất vào cùng một schema với nhiều trường tùy chọn hoặc giá trị null. Nếu catalog và payments có yêu cầu vòng đời hoặc cấu trúc khác nhau đáng kể, hai lời gọi module riêng có thể dễ đọc hơn.

Cần nhớ rằng for_each trên module tạo nhiều instance của module trong cùng root configuration và state. Nó không tự tạo một state độc lập cho từng instance.

## 9. Module không đồng nghĩa với state riêng

Đây là điểm dễ nhầm khi bắt đầu tổ chức mã IaC.

Trong Terraform, child module tạo ranh giới tổ chức và giao diện, nhưng các resource bên trong vẫn được quản lý bởi state của root module gọi nó. Ví dụ, resource được chuyển từ root module vào module service-node có địa chỉ state mới theo dạng module.catalog.aws_instance.service.

Nếu mục tiêu chỉ là tái sử dụng mã, child module thường là đủ. Nếu mục tiêu là tách quyền triển khai, vòng đời, backend hoặc blast radius, có thể cần một root configuration độc lập với backend state riêng.

Hai quyết định này nên được xem xét riêng:

| Quyết định | Câu hỏi | Cơ chế |
|---|---|---|
| Tách module | Thành phần có giao diện và trách nhiệm dùng lại riêng không? | Child module hoặc component |
| Tách state | Thành phần có cần vòng đời, quyền và phạm vi triển khai độc lập không? | Root configuration và backend/state riêng |

Chia state quá nhỏ làm tăng công việc truyền output, đồng bộ phụ thuộc và điều phối pipeline. Gộp state quá lớn làm tăng phạm vi ảnh hưởng và quyền truy cập. Ranh giới nên dựa trên vòng đời và trách nhiệm vận hành, không chỉ dựa trên cấu trúc thư mục.

## 10. Quản lý provider trong module dùng lại

Module dùng lại nên khai báo provider mà nó cần, bao gồm source và các ràng buộc phiên bản phù hợp. Cấu hình provider thực tế như region, tài khoản và xác thực thường do root module hoặc pipeline cung cấp.

Ví dụ file versions.tf trong module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}
~~~

Root module cấu hình provider:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

Nếu module cần provider alias, root module có thể truyền provider phù hợp qua thuộc tính providers của lời gọi module. Điều này giúp module nhận đúng phạm vi tài khoản hoặc region mà không nhúng thông tin xác thực vào mã module.

Không nên đặt cấu hình backend trong child module. Backend là quyết định của root configuration vì nó xác định nơi và cách lưu state của toàn bộ lần triển khai.

## 11. Phiên bản và tương thích của module

Khi module được dùng ở nhiều root configuration hoặc nhiều repository, thay đổi module có thể ảnh hưởng đến các consumer. Cần quyết định cách phát hành và nâng cấp.

**Module nội bộ bằng đường dẫn tương đối.** Phù hợp khi module và nơi sử dụng nằm trong cùng repository và thường được thay đổi cùng pull request. Thay đổi module có thể tác động ngay đến mọi root configuration gọi nó, vì vậy pipeline cần kiểm tra các consumer liên quan.

**Module từ Git hoặc registry.** Phù hợp khi module được phát hành và sử dụng độc lập. Nên ghim tag hoặc phiên bản cụ thể để lần triển khai không tự động nhận thay đổi mới. Với nguồn Git, có thể chọn ref ổn định như tag hoặc commit đã xác định.

Có thể áp dụng quy ước phiên bản tương thích:

| Loại thay đổi | Ví dụ | Cách phát hành gợi ý |
|---|---|---|
| Sửa lỗi tương thích | Sửa điều kiện hoặc tag mà không đổi giao diện | Patch |
| Bổ sung khả năng tương thích | Thêm input tùy chọn có default an toàn hoặc output mới | Minor |
| Thay đổi phá vỡ giao diện | Xóa/đổi tên input, đổi kiểu hoặc đổi ý nghĩa output | Major |

Đây là quy ước quản lý phiên bản phổ biến; nhóm cần ghi rõ chính sách tương thích của mình. Một input mới bắt buộc hoặc thay đổi default có thể ảnh hưởng consumer và cần được xem xét như thay đổi lớn dù tên biến không đổi.

Không nên cập nhật mọi consumer lên phiên bản mới ngay lập tức nếu chưa có plan, test và thời gian đánh giá phù hợp.

## 12. Kiểm thử module trước khi chia sẻ

Module dùng lại có phạm vi ảnh hưởng lớn hơn một đoạn mã chỉ dùng một lần. Vì vậy, cần kiểm tra cả giao diện lẫn hành vi.

Các lớp kiểm tra có thể gồm:

- **Format và validate:** mã được định dạng thống nhất và cấu hình hợp lệ.
- **Kiểm tra input:** giá trị sai, thiếu hoặc ngoài giới hạn phải tạo lỗi rõ ràng.
- **Kiểm tra output:** output có tên, kiểu và ý nghĩa ổn định.
- **Kiểm tra plan:** module đề xuất đúng resource và không tạo thao tác thay thế ngoài dự kiến.
- **Kiểm thử tích hợp:** triển khai trong tài khoản hoặc môi trường thử nghiệm rồi xác minh hành vi.
- **Kiểm tra bảo mật:** quyền truy cập, mã hóa, logging, public exposure và secret handling tuân theo chính sách.

Ví dụ, module service-node cần kiểm tra rằng:

- Tên và tag được áp dụng nhất quán.
- Máy chủ sử dụng đúng subnet và image được truyền vào.
- Nhóm bảo mật chỉ mở các cổng cần thiết.
- Output trả về ID và private IP của đúng máy chủ.
- Thay đổi một input không làm thay thế tài nguyên ngoài ý muốn.

Nên cung cấp examples để người dùng module hiểu cách gọi. Một ví dụ tối thiểu và một ví dụ có cấu hình thực tế thường hữu ích hơn nhiều ví dụ trùng lặp.

## 13. Tài liệu và trách nhiệm hỗ trợ module

Module dùng lại cần README mô tả:

- Mục đích và phạm vi trách nhiệm.
- Những tài nguyên module tạo hoặc quản lý.
- Input bắt buộc, input tùy chọn, kiểu dữ liệu và default.
- Output được công bố.
- Provider và phiên bản yêu cầu.
- Phụ thuộc bên ngoài.
- Ví dụ sử dụng.
- Các giới hạn, hành vi phá vỡ tương thích và hướng nâng cấp.

Cần xác định người hoặc nhóm sở hữu module. Quyền sở hữu bao gồm review thay đổi, xử lý lỗi, phát hành phiên bản, cập nhật tài liệu và thông báo cho các consumer.

Với module quan trọng, có thể dùng CODEOWNERS hoặc quy tắc bảo vệ nhánh để yêu cầu nhóm sở hữu review. Tuy nhiên, việc có người review không thay thế kiểm thử tự động; hai cơ chế hỗ trợ nhau.

## 14. Tách module từ mã đang được quản lý: chú ý địa chỉ state

Một refactor có thể chỉ thay đổi vị trí khai báo trong repository nhưng lại thay đổi địa chỉ resource mà Terraform lưu trong state.

Ví dụ, trước khi tách, máy chủ có địa chỉ:

~~~text
aws_instance.catalog
~~~

Sau khi chuyển vào module catalog, địa chỉ có thể thành:

~~~text
module.catalog.aws_instance.service
~~~

Nếu công cụ không nhận biết đây là cùng một tài nguyên, plan có thể đề xuất hủy resource cũ và tạo resource mới. Điều này có thể gây gián đoạn hoặc thay đổi định danh.

Khi refactor, cần dùng cơ chế di chuyển địa chỉ state được Terraform hỗ trợ, chẳng hạn moved block:

~~~hcl
moved {
  from = aws_instance.catalog
  to   = module.catalog.aws_instance.service
}
~~~

Nếu cần di chuyển nhiều resource, mỗi resource cần ánh xạ đúng từ địa chỉ cũ sang địa chỉ mới. Với những trường hợp không phù hợp với moved block, có thể sử dụng lệnh state move theo quy trình kiểm soát.

Quy trình an toàn:

1. Xác nhận resource cũ và state hiện tại.
2. Sao lưu state theo quy trình của backend.
3. Tạo module và chuyển cấu hình mà không thay đổi ý nghĩa resource.
4. Khai báo mapping địa chỉ cũ và mới phù hợp.
5. Tạo plan và kiểm tra xem Terraform nhận diện thao tác move, không đề xuất destroy/create ngoài dự kiến.
6. Review và áp dụng theo quy trình của môi trường.
7. Xác minh resource thực tế, state và lần plan tiếp theo.

Không nên kết hợp refactor module với thay đổi kiến trúc lớn trong cùng một bước nếu có thể tách ra. Khi có sự cố, việc tìm nguyên nhân và phục hồi sẽ dễ hơn nếu mỗi thay đổi có phạm vi rõ.

## 15. Những anti-pattern khi tạo module dùng lại

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| Tạo module chỉ để giảm số dòng | Tăng lớp gián tiếp mà không có lợi ích vận hành | Giữ mã nhỏ tại nơi sử dụng |
| Module tổng quát có quá nhiều cờ | Giao diện khó hiểu, nhiều nhánh và tổ hợp không được kiểm thử | Chia theo trách nhiệm hoặc tạo component chuyên biệt |
| Gộp tài nguyên có vòng đời khác nhau | Thay đổi nhỏ có thể tác động thành phần không liên quan | Tách theo vòng đời và quyền sở hữu |
| Hard-code tài khoản, region hoặc tên môi trường | Module không thể dùng an toàn ở nơi khác | Truyền giá trị qua input và provider |
| Đọc biến hoặc file của root module từ child module | Tạo phụ thuộc ngầm và khó tái sử dụng | Dùng giao diện input/output rõ ràng |
| Công bố quá nhiều output | Ràng buộc consumer vào chi tiết nội bộ | Chỉ công bố thuộc tính cần thiết |
| Dùng module thay cho state boundary | Hiểu sai quyền sở hữu và phạm vi triển khai | Dùng root configuration/backend riêng khi cần |
| Không khóa phiên bản module | Consumer có thể nhận thay đổi ngoài kế hoạch | Ghim version, tag hoặc commit |
| Không kiểm thử consumer | Nâng cấp module có thể phá vỡ nơi sử dụng | Kiểm tra các ví dụ và root configuration liên quan |
| Tách module mà không xử lý state address | Plan có thể đề xuất thay thế resource | Dùng moved block hoặc quy trình state move phù hợp |

## 16. Quy trình quyết định và tách module

Có thể dùng quy trình sau trong review thiết kế:

~~~mermaid
flowchart TD
    A["Phát hiện cấu hình lặp hoặc thành phần phức tạp"] --> B["Xác định trách nhiệm và vòng đời"]
    B --> C{"Các phần có cùng mục đích và thay đổi cùng nhau?"}
    C -- "Không" --> D["Giữ riêng hoặc chia theo trách nhiệm"]
    C -- "Có" --> E["Thiết kế input, output và provider"]
    E --> F{"Giao diện ổn định, ít phụ thuộc ngầm?"}
    F -- "Chưa" --> G["Làm rõ ranh giới và dữ liệu trước"]
    G --> E
    F -- "Có" --> H["Tạo module và ví dụ"]
    H --> I["Kiểm thử module và consumer"]
    I --> J["Kiểm tra plan và state address"]
    J --> K["Review, phát hành và cập nhật tài liệu"]
~~~

Các bước thực hiện:

1. Tìm những đoạn cấu hình giống nhau và xác định chúng có thực sự thực hiện cùng một chính sách hay không.
2. Xác định resource nào thuộc cùng trách nhiệm, vòng đời và nhóm sở hữu.
3. Phân biệt phần bất biến với phần khác nhau theo môi trường hoặc dịch vụ.
4. Thiết kế input, output và provider cần thiết.
5. Tạo module với ví dụ sử dụng đơn giản.
6. Chuyển một consumer trước và kiểm tra plan.
7. Kiểm thử các consumer còn lại, đặc biệt các trường hợp có cấu hình khác biệt.
8. Cập nhật tài liệu, phiên bản và quy trình hỗ trợ.
9. Theo dõi các lần triển khai đầu tiên để phát hiện giao diện thiếu hoặc giả định sai.

Nếu việc tách làm module phức tạp hơn, có quá nhiều tham số hoặc buộc phải thêm nhiều ngoại lệ, hãy xem lại ranh giới. Có thể các đoạn mã giống nhau chỉ ở bề ngoài và không nên dùng chung một module.

## Danh sách kiểm tra trước khi trích xuất module

- [ ] Thành phần có một trách nhiệm dễ mô tả.
- [ ] Các resource có cùng vòng đời hoặc được thay đổi như một đơn vị.
- [ ] Có nhu cầu dùng lại, kiểm thử độc lập hoặc quản lý riêng.
- [ ] Đã xác định người hoặc nhóm sở hữu module.
- [ ] Input thể hiện rõ các khác biệt hợp lệ giữa môi trường và consumer.
- [ ] Output chỉ công bố thuộc tính cần thiết.
- [ ] Provider và phụ thuộc bên ngoài được khai báo tường minh.
- [ ] Module không đọc biến hoặc file nội bộ của root module.
- [ ] Không có quá nhiều cờ tùy chọn để ép các trường hợp khác nhau vào một giao diện.
- [ ] Có README và ví dụ sử dụng.
- [ ] Có kiểm tra format, validate, input, output và plan.
- [ ] Các consumer hiện tại được xác định và kiểm tra.
- [ ] Nếu di chuyển resource đang quản lý, state address đã được xử lý.
- [ ] Phiên bản và quy trình nâng cấp được xác định nếu module được phát hành riêng.

Một thành phần hạ tầng nên được tách khi ranh giới trách nhiệm đã rõ và việc dùng chung giúp giảm chi phí thay đổi, kiểm thử hoặc vận hành. Hãy giữ giao diện nhỏ, phụ thuộc tường minh và vòng đời phù hợp. Khi đó, module trở thành một đơn vị có thể hiểu, kiểm tra và duy trì, thay vì chỉ là một lớp bọc quanh những dòng mã giống nhau.

