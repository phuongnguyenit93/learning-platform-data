# Giá trị cục bộ để đặt tên và tránh lặp biểu thức

Trong Terraform, khi nhiều tài nguyên cùng sử dụng một quy tắc đặt tên, bộ nhãn hoặc một biểu thức được tính từ biến đầu vào, việc viết lại biểu thức ở từng nơi dễ tạo ra cấu hình dài và thiếu nhất quán. **Local values** cho phép đặt tên cho những biểu thức dùng nội bộ trong một module để có thể tái sử dụng, đọc dễ hơn và thay đổi tại một nơi.

Local values không tạo tài nguyên mới. Chúng là các giá trị được tính từ biểu thức HCL, có thể tham chiếu biến đầu vào, dữ liệu đọc từ provider, thuộc tính tài nguyên, output của module con và local value khác. Khi cần dùng giá trị, tham chiếu qua tiền tố **local.**. Đây là cách tổ chức mã hữu ích khi xây dựng IaC có nhiều tài nguyên và cần duy trì quy ước đặt tên nhất quán.

## 1. Local values là gì?

Một local value là tên do người viết đặt cho một biểu thức trong phạm vi module hiện tại. Các giá trị này được khai báo trong khối **locals**.

Ví dụ:

~~~hcl
variable "project_name" {
  type        = string
  description = "Tên dự án"
}

variable "environment" {
  type        = string
  description = "Môi trường triển khai"
}

locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)
}
~~~

Sau khi khai báo, có thể tham chiếu giá trị bằng:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.name_prefix)
}
~~~

Trong ví dụ, biểu thức tạo tiền tố tên được định nghĩa một lần rồi dùng trong tài nguyên. Nếu quy tắc đặt tên thay đổi, chỉ cần cập nhật local value tương ứng và các nơi tham chiếu sẽ nhận giá trị mới trong lần đánh giá cấu hình tiếp theo.

Một khối locals có thể chứa nhiều local value:

~~~hcl
locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)
  log_bucket  = format("%s-logs", local.name_prefix)
  app_bucket  = format("%s-app", local.name_prefix)
}
~~~

Có thể khai báo nhiều khối locals trong cùng một module để nhóm các giá trị theo mục đích. Tuy nhiên, mỗi tên local chỉ được khai báo một lần trong module đó; không thể định nghĩa lại cùng tên ở một khối locals khác.

## 2. Vì sao nên dùng local values?

Local values giải quyết ba nhu cầu thường gặp trong mã IaC:

**Tránh lặp biểu thức.** Khi nhiều tài nguyên cùng cần một tiền tố tên, một tập tag hoặc một phép chuyển đổi chuỗi, ta chỉ cần khai báo biểu thức một lần.

**Làm rõ ý nghĩa.** Một biểu thức dài có thể khó hiểu khi đặt trực tiếp trong thuộc tính tài nguyên. Gán biểu thức đó cho tên có ý nghĩa giúp người đọc hiểu mục đích mà không phải phân tích lại từng hàm.

**Giữ quy tắc nhất quán.** Các tài nguyên tham chiếu cùng một local value sẽ sử dụng cùng cách tính. Khi đổi quy tắc, việc sửa ở một nơi giảm nguy cơ bỏ sót.

Ví dụ, nếu một nhóm tài nguyên cần cùng bộ tag:

~~~hcl
locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
    Owner       = var.owner
  }
}

resource "aws_instance" "app" {
  # Các thuộc tính khác được lược bỏ
  tags = merge(local.common_tags, {
    Name = format("%s-%s-app", var.project_name, var.environment)
    Tier = "application"
  })
}

resource "aws_s3_bucket" "logs" {
  # Các thuộc tính khác được lược bỏ
  bucket = format("%s-%s-logs", var.project_name, var.environment)
  tags   = local.common_tags
}
~~~

Nhóm tag dùng chung được đặt tại một nơi. Tài nguyên có thể bổ sung tag riêng bằng hàm merge. Với merge, các map được truyền sau sẽ ghi đè khóa trùng với map đứng trước; vì vậy thứ tự các đối số quyết định giá trị cuối cùng khi có khóa trùng.

## 3. Cú pháp và cách tham chiếu

Cú pháp cơ bản:

~~~hcl
locals {
  local_name = expression
  another    = another_expression
}
~~~

Trong đó:

- **local_name** là tên do người viết đặt, theo quy ước đặt tên của module.
- **expression** là biểu thức Terraform, có thể là chuỗi, số, boolean, list, map, object, phép toán hoặc lời gọi hàm.
- Tham chiếu giá trị bằng **local.local_name**.

Ví dụ với các kiểu dữ liệu:

~~~hcl
locals {
  app_port       = 8080
  enable_metrics = true
  allowed_ports  = [80, 443, 8080]

  labels = {
    service = "web"
    layer   = "frontend"
  }
}
~~~

Các tham chiếu tương ứng:

~~~hcl
resource "example_service" "web" {
  port            = local.app_port
  metrics_enabled = local.enable_metrics
  allowed_ports   = local.allowed_ports
  labels          = local.labels
}
~~~

Tên local value nên thể hiện vai trò của dữ liệu. Ví dụ, **name_prefix**, **common_tags**, **private_subnet_ids** hoặc **is_production** có ý nghĩa hơn những tên chung như **value1**, **temp** hay **data**.

Local values chỉ có hiệu lực trong module nơi chúng được khai báo. Một module con không thể tham chiếu trực tiếp local value của module cha, và module cha cũng không thể truy cập local value bên trong module con. Nếu cần truyền dữ liệu qua ranh giới module, hãy dùng input variables và outputs.

## 4. Dùng local values để chuẩn hóa tên tài nguyên

Tên tài nguyên thường được ghép từ tên dự án, môi trường, vùng và vai trò. Nếu mỗi resource tự ghép chuỗi theo cách riêng, tên có thể không thống nhất hoặc bỏ sót thành phần.

Có thể tạo các local value cho từng phần của quy tắc:

~~~hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "region" {
  type = string
}

locals {
  project_slug = lower(replace(var.project_name, " ", "-"))
  name_prefix  = join("-", [
    local.project_slug,
    var.environment,
    var.region
  ])

  resource_names = {
    network = format("%s-network", local.name_prefix)
    app     = format("%s-app", local.name_prefix)
    logs    = format("%s-logs", local.name_prefix)
  }
}
~~~

Có thể sử dụng các tên đã chuẩn hóa:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = local.resource_names.network
  }
}

resource "aws_s3_bucket" "logs" {
  bucket = local.resource_names.logs
}
~~~

Trong ví dụ này:

- project_slug chuẩn hóa tên dự án bằng cách chuyển chữ thường và thay dấu cách bằng dấu gạch ngang.
- name_prefix kết hợp tên dự án, môi trường và vùng.
- resource_names gom các tên tài nguyên theo vai trò để có thể tham chiếu rõ ràng.

Cần kiểm tra giới hạn tên của từng dịch vụ cloud. Một số dịch vụ yêu cầu tên toàn cục duy nhất, chỉ chấp nhận một số ký tự hoặc giới hạn độ dài. Local value giúp áp dụng quy tắc chung nhưng không tự bảo đảm tên tạo ra hợp lệ với mọi loại tài nguyên.

## 5. Dùng local values để tránh lặp tag

Tag thường được dùng để phân loại tài nguyên, tính chi phí, tìm chủ sở hữu và áp dụng chính sách. Một tập tag dùng chung có thể được đặt trong local value.

~~~hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "owner" {
  type = string
}

variable "extra_tags" {
  type    = map(string)
  default = {}
}

locals {
  default_tags = {
    Project     = var.project_name
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "terraform"
  }

  resource_tags = merge(local.default_tags, var.extra_tags)
}
~~~

Sau đó, nhiều tài nguyên có thể dùng cùng bộ tag:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = merge(local.resource_tags, {
    Name = format("%s-%s-app", var.project_name, var.environment)
    Tier = "application"
  })
}

resource "aws_s3_bucket" "logs" {
  bucket = format("%s-%s-logs", var.project_name, var.environment)
  tags   = merge(local.resource_tags, {
    Name = format("%s-%s-logs", var.project_name, var.environment)
    Tier = "logging"
  })
}
~~~

Ở đây, local.resource_tags cung cấp các tag chung; mỗi resource bổ sung Name và Tier. Vì map ở cuối merge có độ ưu tiên cao hơn, các giá trị Name hoặc Tier trong map riêng sẽ ghi đè khóa trùng nếu có.

Nếu tổ chức yêu cầu tag bắt buộc không được ghi đè, cần chọn thứ tự merge phù hợp hoặc kiểm tra bằng policy as code. Chỉ sử dụng merge không có nghĩa là mọi tag bắt buộc đã được bảo vệ.

## 6. Dùng local values với điều kiện và biểu thức

Local values có thể chứa biểu thức điều kiện, hàm chuyển đổi và phép tính. Điều này giúp gom logic dùng chung thành một tên có ý nghĩa.

Ví dụ, lựa chọn cấu hình theo môi trường:

~~~hcl
variable "environment" {
  type = string
}

variable "production_instance_type" {
  type = string
}

variable "nonproduction_instance_type" {
  type = string
}

locals {
  is_production = var.environment == "prod"

  selected_instance_type = local.is_production ? var.production_instance_type : var.nonproduction_instance_type
}
~~~

Tài nguyên có thể tham chiếu giá trị đã lựa chọn:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = local.selected_instance_type
}
~~~

Biểu thức điều kiện giúp gom quy tắc lựa chọn vào một nơi. Tuy nhiên, không nên dựa vào một chuỗi môi trường không được xác thực để quyết định những thiết lập nhạy cảm. Input variable cần có validation để giới hạn các giá trị được phép, đặc biệt khi chúng ảnh hưởng đến quyền, vùng triển khai hoặc cấu hình production.

Local values cũng hỗ trợ for expression để biến đổi dữ liệu:

~~~hcl
variable "subnet_cidrs" {
  type = map(string)
}

locals {
  subnet_definitions = {
    for subnet_name, cidr in var.subnet_cidrs :
    subnet_name => {
      name       = format("%s-%s", local.name_prefix, subnet_name)
      cidr_block = cidr
    }
  }
}
~~~

Ở đây, mỗi phần tử trong map đầu vào được chuyển thành một object chứa tên và CIDR. Nhiều tài nguyên hoặc module có thể sử dụng cấu trúc đã chuẩn hóa mà không phải lặp lại cùng biểu thức biến đổi.

## 7. Local values có thể phụ thuộc vào tài nguyên và dữ liệu

Local value không chỉ được tính từ input variables. Nó cũng có thể tham chiếu data source, resource attribute, output của module con và local value khác.

Ví dụ, lấy DNS name từ load balancer rồi ghép thành URL nội bộ:

~~~hcl
data "aws_region" "current" {}

resource "aws_lb" "app" {
  name               = format("%s-lb", local.name_prefix)
  internal           = true
  load_balancer_type = "application"
  subnets            = var.private_subnet_ids
}

locals {
  application_endpoint = format("https://%s", aws_lb.app.dns_name)
  deployment_region    = data.aws_region.current.name
}
~~~

Local application_endpoint phụ thuộc vào thuộc tính dns_name của load balancer. Terraform sẽ nhận biết quan hệ phụ thuộc từ tham chiếu trong biểu thức và sắp xếp thứ tự thực hiện phù hợp.

Một số giá trị chưa thể biết khi chạy plan vì phụ thuộc vào kết quả được provider trả về trong quá trình apply. Khi đó Terraform biểu diễn chúng dưới dạng giá trị chưa biết (unknown) cho đến khi có đủ dữ liệu. Không nên giả định mọi local value đều có thể in ra hoặc dùng làm điều kiện quyết định ngay từ đầu.

## 8. Phân biệt locals, input variables và outputs

Ba cơ chế này đều giúp đặt tên hoặc truyền dữ liệu, nhưng có vai trò khác nhau.

| Cơ chế | Vai trò | Ai cung cấp hoặc sử dụng? | Phạm vi |
|---|---|---|---|
| Input variable | Nhận cấu hình từ bên ngoài module | Người gọi module, file tfvars, CLI hoặc môi trường theo quy tắc Terraform | Đầu vào của module |
| Local value | Đặt tên cho biểu thức và dữ liệu tính toán dùng nội bộ | Mã trong module hiện tại | Nội bộ module |
| Output value | Công bố một giá trị để bên ngoài module hoặc người vận hành sử dụng | Module cha, pipeline hoặc người dùng Terraform | Giao diện đầu ra của module |

Ví dụ kết hợp:

~~~hcl
variable "environment" {
  type = string
}

variable "project_name" {
  type = string
}

locals {
  resource_prefix = format("%s-%s", var.project_name, var.environment)
}

resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.resource_prefix)
}

output "logs_bucket_name" {
  description = "Tên bucket lưu log"
  value       = aws_s3_bucket.logs.bucket
}
~~~

Input variables nhận tên dự án và môi trường từ bên ngoài. Local value kết hợp hai đầu vào thành tiền tố nội bộ. Output công bố tên bucket thực tế cho module cha hoặc pipeline.

Không nên dùng local value thay cho input variable khi một giá trị cần được người gọi module cấu hình. Ngược lại, không nên tạo quá nhiều input variables chỉ để truyền những biểu thức trung gian mà module có thể tự tính từ đầu vào hiện có.

## 9. Local values và ranh giới module

Local values không tự động chia sẻ giữa các module. Mỗi module có phạm vi riêng để giữ tính đóng gói.

Ví dụ:

~~~hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  project     = var.project_name
}

module "application" {
  source          = "./modules/application"
  environment     = var.environment
  network_id      = module.network.vpc_id
  private_subnets = module.network.private_subnet_ids
}
~~~

Module network có thể tạo local value riêng để đặt tên VPC và subnet. Module application có thể tạo local value riêng để đặt tên tài nguyên ứng dụng. Nếu cả hai cần dùng cùng một quy tắc, có thể:

- Truyền cùng input variables vào từng module.
- Đóng gói logic dùng chung trong một module hoặc cấu trúc dữ liệu phù hợp.
- Dùng output của module tạo trước làm input cho module tiếp theo khi có quan hệ phụ thuộc.

Không nên cố truy cập local value của module khác bằng cách dùng một cú pháp suy đoán. Chỉ output mới là giao diện công khai của module; local value vẫn là chi tiết triển khai nội bộ.

## 10. Tổ chức local values dễ bảo trì

Khi module lớn dần, một khối locals có thể chứa nhiều biểu thức. Nên nhóm các giá trị theo mục đích để người đọc tìm được quy tắc nhanh chóng.

Ví dụ:

~~~hcl
locals {
  # Naming
  project_slug = lower(replace(var.project_name, " ", "-"))
  name_prefix  = format("%s-%s", local.project_slug, var.environment)

  # Tags
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  # Network
  private_subnet_ids = [
    for subnet in aws_subnet.private : subnet.id
  ]

  # Feature selection
  enable_backup = var.environment == "prod"
}
~~~

Một số quy tắc hữu ích:

- Chọn tên thể hiện mục đích hoặc ý nghĩa nghiệp vụ.
- Đặt biểu thức dùng chung ở một nơi thay vì sao chép giữa các resource.
- Nhóm các giá trị liên quan như naming, tags, network và feature flags.
- Giữ biểu thức đủ ngắn để người đọc có thể hiểu; tách biểu thức phức tạp thành các bước trung gian có tên rõ ràng.
- Thêm comment khi ý nghĩa không thể hiện đầy đủ qua tên.
- Không tạo local chỉ để đổi tên một biến đơn giản nếu không giúp mã dễ đọc hơn.
- Không gom các giá trị không liên quan vào một map lớn chỉ vì muốn giảm số dòng.
- Không tạo nhiều tầng local tham chiếu lẫn nhau nếu một biểu thức trực tiếp đã đủ rõ.

Có thể khai báo nhiều khối locals trong các file HCL khác nhau của cùng module. Terraform tổng hợp chúng trong cùng phạm vi module. Tên local phải duy nhất trong phạm vi đó, kể cả khi được khai báo ở các file khác nhau.

## 11. Các giới hạn và lỗi thường gặp

**Nhầm local value với biến đầu vào.** Local value không phải giao diện để người gọi module truyền giá trị. Nếu cần cấu hình từ bên ngoài, hãy khai báo input variable.

**Nhầm local value với output.** Local value không tự động được công bố ra ngoài module. Nếu module cha hoặc pipeline cần nhận một giá trị, hãy tạo output.

**Khai báo trùng tên local.** Các khối locals trong cùng module dùng chung namespace. Khai báo cùng tên ở hai nơi sẽ khiến cấu hình không hợp lệ.

**Tạo vòng tham chiếu.** Local A tham chiếu local B trong khi local B lại tham chiếu local A tạo thành chu trình phụ thuộc. Terraform không thể xác định thứ tự đánh giá. Hãy thiết kế biểu thức theo một chiều và tách các giá trị nền tảng khỏi giá trị dẫn xuất.

**Tạo local quá phức tạp.** Một local chứa nhiều phép biến đổi lồng nhau có thể khó kiểm tra hơn biểu thức ban đầu. Hãy tách thành các local trung gian có tên rõ hoặc dùng biến/module khi logic đã trở thành một thành phần có thể tái sử dụng.

**Cho rằng local value luôn được biết ở plan.** Nếu local tham chiếu thuộc tính của resource được tạo trong cùng lần apply, giá trị có thể là unknown trong plan. Điều này là bình thường trong mô hình đánh giá của Terraform.

**Đưa bí mật vào local rồi nghĩ rằng đã an toàn.** Local value chỉ đặt tên cho biểu thức; nó không phải kho lưu bí mật. Nếu giá trị bắt nguồn từ secret, cần lấy qua cơ chế quản lý bí mật phù hợp, giới hạn nơi sử dụng và tránh đưa ra output hoặc log. Giá trị nhạy cảm vẫn có thể xuất hiện trong state tùy cách provider và tài nguyên lưu dữ liệu.

**Dùng local để che giấu logic quan trọng.** Tên local không thay thế việc kiểm tra biểu thức. Các quy tắc liên quan đến quyền, mã hóa, mạng hoặc môi trường production cần được thể hiện rõ và kiểm tra bằng validation hoặc policy as code.

## 12. Kiểm tra và gỡ lỗi local values

Khi thêm hoặc thay đổi local value, có thể dùng các bước sau:

1. Chạy terraform fmt để chuẩn hóa định dạng HCL.
2. Chạy terraform validate để kiểm tra cấu trúc và tham chiếu hợp lệ trong cấu hình.
3. Dùng terraform console để thử biểu thức và quan sát giá trị local có thể đánh giá trong ngữ cảnh hiện tại.
4. Chạy terraform plan để xem các tài nguyên bị ảnh hưởng bởi thay đổi biểu thức.
5. Kiểm tra plan xem việc đổi tên hoặc tag có làm thay đổi thuộc tính, thay thế tài nguyên hoặc gây cập nhật ngoài dự kiến hay không.

Ví dụ kiểm tra trong Terraform console:

~~~text
> local.name_prefix
"payments-staging-ap-southeast-1"

> local.resource_names.logs
"payments-staging-ap-southeast-1-logs"
~~~

Terraform console cần được mở trong đúng thư mục cấu hình và workspace/backend tương ứng. Một biểu thức tham chiếu thuộc tính chưa được biết cho tới apply có thể hiển thị giá trị chưa biết hoặc không thể đánh giá đầy đủ trong console.

Sau khi thay đổi local value, hãy xem plan thay vì giả định đây chỉ là refactor không ảnh hưởng. Nếu local được dùng để tạo tên resource, thay đổi kết quả có thể làm Terraform đề xuất đổi tên hoặc thay thế tài nguyên. Nếu local được dùng trong tag, thay đổi có thể cập nhật hàng loạt tài nguyên. Cần đánh giá tác động theo loại thuộc tính và hành vi của provider.

## 13. Ghi nhớ

Local values đặt tên cho biểu thức dùng nội bộ trong một module Terraform. Chúng giúp tránh lặp mã, làm rõ ý nghĩa và giữ quy tắc đặt tên, tag hoặc dữ liệu dẫn xuất nhất quán. Tham chiếu chúng bằng tiền tố local. và có thể kết hợp với biến đầu vào, data source, resource attribute, module output cùng các local value khác.

Hãy dùng input variables cho dữ liệu bên ngoài truyền vào module, local values cho biểu thức nội bộ và outputs cho dữ liệu cần công bố ra ngoài. Giữ namespace local duy nhất, tránh vòng tham chiếu, không gom logic quá phức tạp và không xem locals là nơi lưu bí mật. Cuối cùng, kiểm tra format, validate và plan để xác nhận thay đổi local không tạo ra cập nhật hoặc thay thế tài nguyên ngoài dự kiến.
