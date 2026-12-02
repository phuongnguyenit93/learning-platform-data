# Phạm vi hiển thị và cách truyền cấu hình theo môi trường

Trong Infrastructure as Code (IaC), đầu vào xác định môi trường cần tạo và các tham số của tài nguyên; đầu ra công bố những thông tin mà thành phần khác cần sử dụng sau khi triển khai. Khi dự án được chia thành nhiều module và nhiều môi trường, cách tổ chức các giá trị này quyết định mức độ tái sử dụng, khả năng kiểm thử và độ an toàn của cấu hình.

Một thiết kế tốt cần làm rõ ba điều:

- **Giá trị thuộc phạm vi nào?** Biến, local và output được khai báo ở module nào, ai có thể đọc chúng và chúng có được truyền sang module khác hay không?
- **Cấu hình đi qua ranh giới nào?** Module nhận dữ liệu qua input rõ ràng, công bố kết quả qua output và không phụ thuộc vào biến nội bộ của module khác.
- **Môi trường cung cấp giá trị ra sao?** Development, staging và production có thể dùng cùng mã nhưng nhận các biến, danh tính, backend và bí mật phù hợp với từng môi trường.

Bài viết sử dụng Terraform để minh họa các khái niệm. Các nguyên tắc về giao diện module, phạm vi dữ liệu và quản lý cấu hình cũng áp dụng cho những công cụ IaC khác.

## 1. Đầu vào và đầu ra trong một mô hình IaC

Đầu vào (input) là dữ liệu mà cấu hình cần để mô tả hoặc tạo hạ tầng. Ví dụ: môi trường triển khai, region, CIDR, loại máy chủ, số replica, ID image đã được phê duyệt hoặc tên mạng dùng chung.

Đầu ra (output) là thông tin mà cấu hình công bố sau khi đọc hoặc tạo tài nguyên. Ví dụ: ID mạng con, địa chỉ IP, hostname, tên bucket hoặc endpoint của dịch vụ.

Một luồng đơn giản:

~~~mermaid
flowchart LR
    ENV["Cấu hình môi trường"] --> ROOT["Root module"]
    ROOT --> INPUT["Input variables"]
    INPUT --> CHILD["Child module"]
    CHILD --> RESOURCE["Tài nguyên hạ tầng"]
    RESOURCE --> CHILD_OUT["Module outputs"]
    CHILD_OUT --> ROOT_OUT["Root outputs"]
    ROOT_OUT --> NEXT["Pipeline hoặc hệ thống tiêu thụ"]
~~~

Trong Terraform, các thành phần chính có phạm vi khác nhau:

| Thành phần | Mục đích | Phạm vi |
|---|---|---|
| Input variable | Nhận giá trị từ người gọi hoặc môi trường | Module khai báo biến |
| Local value | Tạo giá trị dẫn xuất để dùng lại trong cấu hình | Chỉ module khai báo local |
| Resource | Khai báo tài nguyên được quản lý | Module khai báo resource |
| Data source | Đọc thông tin từ đối tượng có sẵn | Module khai báo data source |
| Output | Công bố một giá trị của module cho bên gọi | Output của module được bên gọi truy cập |

Cần nhớ rằng một module không tự động nhìn thấy biến, local hoặc resource được khai báo ở module khác. Giá trị chỉ đi qua ranh giới module khi được truyền qua input hoặc công bố qua output.

## 2. Phạm vi của root module và child module

Root module là cấu hình tại thư mục làm việc mà người vận hành hoặc pipeline gọi các lệnh Terraform. Child module là module được gọi từ một module khác bằng khối module.

Mỗi module có không gian tên riêng. Một biến khai báo trong root module không tự xuất hiện trong child module. Muốn child module sử dụng giá trị đó, root module phải truyền nó qua đối số tương ứng.

Ví dụ cấu trúc:

~~~text
infrastructure/
├── main.tf
├── variables.tf
├── outputs.tf
├── env/
│   ├── dev.tfvars
│   ├── staging.tfvars
│   └── prod.tfvars
└── modules/
    └── web/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

Root module nhận cấu hình môi trường rồi truyền các giá trị cần thiết cho module web:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "approved_ami_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

module "web" {
  source = "./modules/web"

  environment     = var.environment
  instance_type   = var.instance_type
  approved_ami_id = var.approved_ami_id
  subnet_id       = var.subnet_id
}
~~~

Child module tự khai báo giao diện đầu vào của nó:

~~~hcl
variable "environment" {
  description = "Tên môi trường triển khai"
  type        = string
}

variable "instance_type" {
  description = "Loại máy chủ web"
  type        = string
}

variable "approved_ami_id" {
  description = "ID image đã được kiểm thử"
  type        = string
}

variable "subnet_id" {
  description = "ID mạng con do module gọi cung cấp"
  type        = string
}
~~~

Trong main.tf của child module, các biến này được dùng để khai báo tài nguyên:

~~~hcl
resource "aws_instance" "web" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "web"
    Environment = var.environment
  }
}
~~~

Child module không cần biết giá trị subnet_id đến từ file nào, data source nào hoặc module mạng nào. Nó chỉ cần hợp đồng đầu vào được định nghĩa rõ. Cách này giúp module có thể được tái sử dụng ở nhiều dự án mà không phụ thuộc cấu trúc nội bộ của nơi gọi.

### Giá trị không tự truyền qua module

Giả sử root module có local:

~~~hcl
locals {
  common_tags = {
    ManagedBy = "Terraform"
    Team      = "platform"
  }
}
~~~

Child module không thể tham chiếu trực tiếp local common_tags của root. Root phải truyền giá trị đó:

~~~hcl
module "web" {
  source = "./modules/web"

  common_tags = local.common_tags
}
~~~

Child module khai báo biến nhận:

~~~hcl
variable "common_tags" {
  type = map(string)
}
~~~

Sau đó child module có thể kết hợp với tag riêng:

~~~hcl
locals {
  resource_tags = merge(var.common_tags, {
    Environment = var.environment
    Component   = "web"
  })
}
~~~

Việc truyền rõ ràng giúp người đọc nhận biết dữ liệu nào là phụ thuộc của module. Nếu module cần một giá trị nhưng không có input tương ứng, đó thường là dấu hiệu giao diện module chưa được thiết kế đầy đủ.

## 3. Input variable, local và output có trách nhiệm khác nhau

### Input variable: dữ liệu đi vào module

Input variable xác định giá trị mà module cần từ bên ngoài. Biến nên có tên mô tả ý nghĩa, kiểu dữ liệu rõ ràng và description giúp người gọi hiểu cách sử dụng.

Ví dụ:

~~~hcl
variable "environment" {
  description = "Môi trường đích của cấu hình"
  type        = string
}

variable "replica_count" {
  description = "Số lượng máy chủ web mong muốn"
  type        = number
  default     = 2

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10
    error_message = "replica_count phải nằm trong khoảng từ 1 đến 10."
  }
}
~~~

Biến có default phù hợp khi có giá trị mặc định an toàn và hợp lý cho hầu hết trường hợp. Biến bắt buộc nên được dùng khi người gọi cần quyết định rõ, chẳng hạn tài khoản, vùng hoặc ID image đã phê duyệt. Tránh đặt default cho giá trị nhạy cảm hoặc giá trị production quan trọng nếu điều đó có thể khiến triển khai nhầm môi trường.

Kiểu dữ liệu giúp Terraform kiểm tra cấu trúc đầu vào. Với cấu hình phức tạp, có thể dùng object, map, list và set thay vì nhiều biến rời rạc.

~~~hcl
variable "web_settings" {
  description = "Cấu hình máy chủ web"
  type = object({
    instance_type = string
    min_size      = number
    max_size      = number
    subnet_ids    = list(string)
  })

  validation {
    condition = (
      var.web_settings.min_size >= 1 &&
      var.web_settings.max_size >= var.web_settings.min_size
    )
    error_message = "max_size phải lớn hơn hoặc bằng min_size và min_size phải ít nhất là 1."
  }
}
~~~

Một object gom các giá trị liên quan thành một hợp đồng có cấu trúc. Tuy nhiên, không nên gom mọi biến của hệ thống vào một object lớn nếu các phần đó thuộc trách nhiệm hoặc vòng đời khác nhau. Hãy chia theo thành phần và ý nghĩa vận hành.

### Local value: giá trị dẫn xuất nội bộ

Local value dùng để đặt tên cho biểu thức hoặc giá trị được tính từ input, data source hay resource. Local giúp giảm lặp và làm cấu hình dễ đọc hơn.

~~~hcl
locals {
  name_prefix = format("%s-web", var.environment)

  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

Local không phải input và cũng không phải output. Nó không tạo ra một giao diện công khai cho module khác. Khi cần chia sẻ giá trị, module phải công bố output hoặc truyền nó qua input của module được gọi.

Không nên dùng local để che giấu một giá trị đầu vào quan trọng mà người vận hành cần kiểm soát. Ví dụ, region production hoặc ID image đã phê duyệt thường nên được khai báo thành input rõ ràng thay vì bị cố định sâu trong biểu thức.

### Output: dữ liệu đi ra khỏi module

Output công bố một giá trị mà module gọi hoặc người vận hành cần sử dụng. Trong child module, output được root module truy cập qua tên module và tên output.

~~~hcl
output "instance_id" {
  description = "ID máy chủ web"
  value       = aws_instance.web.id
}

output "private_ip" {
  description = "Địa chỉ IP nội bộ của máy chủ web"
  value       = aws_instance.web.private_ip
}
~~~

Ở root module:

~~~hcl
output "web_instance_id" {
  description = "ID máy chủ được module web tạo"
  value       = module.web.instance_id
}
~~~

Root output có thể được đọc bằng lệnh:

~~~bash
terraform output
terraform output web_instance_id
~~~

Output nên được xem như hợp đồng dữ liệu công khai của module. Chỉ công bố những thuộc tính thực sự cần thiết. Nếu công bố quá nhiều chi tiết nội bộ, module sẽ khó thay đổi mà không ảnh hưởng người gọi.

## 4. Thiết kế giao diện module ổn định

Một module dễ tái sử dụng có giao diện đầu vào và đầu ra nhỏ, rõ nghĩa và có kiểm tra.

Một giao diện nên trả lời:

- Module tạo hoặc quản lý thành phần nào?
- Những giá trị nào người gọi bắt buộc phải cung cấp?
- Giá trị nào có default và vì sao default đó an toàn?
- Những ràng buộc nào cần kiểm tra trước khi tạo tài nguyên?
- Module công bố ID, endpoint hoặc thuộc tính nào?
- Giá trị nào nhạy cảm và cần hạn chế hiển thị?
- Những phụ thuộc nào do module tự tạo và những phụ thuộc nào do người gọi cung cấp?

Ví dụ, module web nên nhận subnet ID nếu mạng con thuộc module khác quản lý. Nó có thể tự tạo security group nếu đó là một phần trách nhiệm của module. Ranh giới này cần được thể hiện trong tên biến, description và tài liệu.

### Truyền tài nguyên qua thuộc tính

Nếu root module gọi module mạng và module web, có thể nối output của module mạng vào input của module web:

~~~hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

module "web" {
  source      = "./modules/web"
  environment = var.environment
  subnet_id   = module.network.application_subnet_id
}
~~~

Tham chiếu module.network.application_subnet_id vừa truyền dữ liệu vừa thể hiện phụ thuộc. Terraform có thể suy ra module web cần kết quả từ module network trước khi hoàn thành thao tác phụ thuộc.

Không nên truyền cả một tập hợp thuộc tính nội bộ nếu module web chỉ cần một ID. Một giao diện hẹp làm giảm liên kết giữa các module và giúp thay đổi cấu trúc mạng mà ít ảnh hưởng đến ứng dụng.

### Output không tự động được chia sẻ giữa các root module

Output của child module được truy cập trong module gọi. Root output có thể được đọc từ state của root module, nhưng một root module độc lập khác không tự động nhìn thấy output đó.

Nếu hai root module cần trao đổi dữ liệu, có thể dùng:

- Pipeline truyền output cần thiết qua biến đầu vào của lần triển khai kế tiếp.
- Một kho cấu hình hoặc parameter store có quyền truy cập giới hạn.
- Data source của provider để tra cứu tài nguyên.
- Remote state output khi hai cấu hình có quan hệ tin cậy và quyền đọc state phù hợp.

Remote state thuận tiện, nhưng quyền đọc state có thể cho phép tiếp cận nhiều dữ liệu hơn output cần dùng. Nếu chỉ cần một ID mạng con, một giao diện công bố hẹp có thể an toàn hơn việc cấp quyền đọc toàn bộ state của một hệ thống khác.

## 5. Truyền cấu hình theo môi trường

Một module dùng chung nên nhận giá trị môi trường qua input. Cấu hình dev, staging và production có thể dùng cùng mã nhưng cung cấp các giá trị khác nhau.

Ví dụ cấu trúc file:

~~~text
env/
├── dev.tfvars
├── staging.tfvars
└── prod.tfvars
~~~

dev.tfvars:

~~~hcl
environment     = "dev"
instance_type   = "t3.small"
approved_ami_id = "ami-dev-approved"
subnet_id       = "subnet-dev"
~~~

staging.tfvars:

~~~hcl
environment     = "staging"
instance_type   = "t3.medium"
approved_ami_id = "ami-staging-approved"
subnet_id       = "subnet-staging"
~~~

prod.tfvars:

~~~hcl
environment     = "prod"
instance_type   = "m6i.large"
approved_ami_id = "ami-prod-approved"
subnet_id       = "subnet-prod"
~~~

Pipeline hoặc người vận hành chọn đúng file biến khi tạo plan:

~~~bash
terraform plan -var-file="env/prod.tfvars"
terraform apply -var-file="env/prod.tfvars"
~~~

Trong quy trình production, nên tạo plan có lưu file, review và apply chính file plan đã được phê duyệt. File plan và các file biến có thể chứa thông tin nhạy cảm; cần quản lý quyền đọc, lưu trữ và thời hạn sử dụng.

### Không để mã tự đoán môi trường

Một số cấu hình suy ra môi trường từ tên branch, tên máy hoặc giá trị mặc định. Cách này dễ dẫn đến việc pipeline chạy sai môi trường nếu quy ước thay đổi.

Nên truyền environment một cách tường minh và kiểm tra giá trị hợp lệ:

~~~hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment chỉ nhận dev, staging hoặc prod."
  }
}
~~~

Tên môi trường có thể dùng để đặt tag hoặc chọn chính sách, nhưng không nên chỉ dựa vào tên này để quyết định tài khoản hoặc quyền truy cập. Danh tính thực thi và phạm vi tài nguyên cần được cấu hình, xác minh riêng.

### Workspace không thay thế ranh giới bảo mật

Terraform workspace có thể giúp quản lý nhiều state instance từ cùng một cấu hình. Tuy nhiên, workspace không tự tạo tài khoản cloud riêng, không tự giới hạn quyền provider và không tự bảo vệ dữ liệu state khỏi người có quyền truy cập backend.

Với production, cần xem xét tách backend key, tài khoản/project, role, quyền truy cập và quy trình phê duyệt. Ranh giới môi trường cần được thể hiện trong cả cấu hình và hệ thống cấp quyền.

## 6. Nguồn cấp giá trị và thứ tự ưu tiên

Terraform có thể nhận input variable từ nhiều nguồn: default trong khai báo biến, biến môi trường có tiền tố TF_VAR_, file biến tự động nạp và tham số dòng lệnh như -var hoặc -var-file.

Nhiều nguồn cùng gán một biến có thể khiến người vận hành khó biết giá trị cuối cùng đến từ đâu. Vì vậy:

- Chọn một cơ chế chính cho từng loại cấu hình, ví dụ file tfvars theo môi trường trong pipeline.
- Ghi rõ file biến nào được sử dụng trong log triển khai.
- Tránh đặt cùng một biến ở nhiều nơi nếu không có lý do.
- Dùng default cho giá trị an toàn, ổn định; bắt buộc truyền các giá trị quan trọng.
- Kiểm tra giá trị đầu vào trước khi plan và apply.
- Tránh in toàn bộ biến môi trường hoặc biến nhạy cảm ra log.

Tham số dòng lệnh thường được dùng để ghi đè giá trị từ các nguồn cấu hình khác. Điều này hữu ích cho thử nghiệm, nhưng trong pipeline cần cố định lệnh và tham số để lần chạy có thể tái lập.

Có thể dùng biến môi trường TF_VAR_environment để cấp biến environment, nhưng không nên trộn cách cấp này với nhiều file tfvars và tham số CLI mà không có quy ước rõ. Một bản ghi triển khai cần chỉ ra nguồn giá trị đã được chọn.

## 7. Phạm vi provider và truyền danh tính theo môi trường

Provider xác định cách công cụ kết nối đến nền tảng và tài khoản đích. Chọn đúng biến môi trường nhưng cấu hình provider sai vẫn có thể triển khai vào tài khoản hoặc region không mong muốn.

Ví dụ:

~~~hcl
variable "aws_region" {
  description = "Region triển khai"
  type        = string
}

provider "aws" {
  region = var.aws_region
}
~~~

Nếu cần nhiều tài khoản hoặc region, có thể khai báo provider alias và truyền provider phù hợp vào module:

~~~hcl
variable "network_region" {
  type = string
}

provider "aws" {
  alias  = "primary"
  region = var.aws_region
}

provider "aws" {
  alias  = "shared_network"
  region = var.network_region
}

module "network_lookup" {
  source = "./modules/network-lookup"

  providers = {
    aws = aws.shared_network
  }
}
~~~

Child module có thể khai báo yêu cầu provider tương ứng. Cách truyền provider tường minh giúp người đọc thấy module dùng danh tính và phạm vi nào.

Không nên đặt access key hoặc secret key trực tiếp trong file tfvars. Ưu tiên role, workload identity, OIDC hoặc cơ chế xác thực do nền tảng CI/CD hỗ trợ. Bí mật nên được cấp tại thời điểm chạy từ secret manager hoặc hệ thống danh tính phù hợp.

## 8. Bảo vệ input và output nhạy cảm

Một biến có thể chứa mật khẩu, token, private key, connection string hoặc thông tin không được phép hiển thị rộng rãi. Terraform hỗ trợ đánh dấu biến và output là sensitive để giảm nguy cơ vô tình in giá trị ra giao diện CLI.

Ví dụ:

~~~hcl
variable "database_password" {
  description = "Mật khẩu database được cấp từ secret manager"
  type        = string
  sensitive   = true
}

output "database_password" {
  description = "Chỉ công bố nếu module gọi thực sự cần giá trị này"
  value       = var.database_password
  sensitive   = true
}
~~~

Đánh dấu sensitive giúp Terraform che giá trị trong một số đầu ra hiển thị, nhưng không đồng nghĩa giá trị được loại khỏi state hoặc file plan. Người có quyền đọc state vẫn có thể tiếp cận dữ liệu nhạy cảm. Vì vậy:

- Không lưu secret trực tiếp trong Git hoặc file tfvars được commit.
- Dùng secret manager và danh tính workload để cấp giá trị khi chạy.
- Hạn chế quyền đọc state, plan và log.
- Mã hóa backend state và artifact lưu trữ.
- Chỉ công bố output nhạy cảm khi thực sự cần thiết.
- Tránh dùng output để chuyển secret giữa các module nếu có thể truyền qua cơ chế an toàn hơn.

Một output nhạy cảm vẫn là dữ liệu được công bố bởi module. Nếu module không cần để người gọi đọc secret, không nên tạo output đó. Cần ưu tiên truyền dữ liệu theo luồng tối thiểu cần thiết.

## 9. Kiểm tra đầu vào trước khi tạo tài nguyên

Input validation giúp lỗi được phát hiện sớm trước khi công cụ gọi API tạo tài nguyên. Nên kiểm tra kiểu dữ liệu, giá trị cho phép, giới hạn và mối quan hệ giữa các biến.

Ví dụ:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Môi trường phải là dev, staging hoặc prod."
  }
}

variable "min_size" {
  type = number
}

variable "max_size" {
  type = number

  validation {
    condition     = var.max_size >= 1 && var.max_size <= 10
    error_message = "max_size phải nằm trong khoảng từ 1 đến 10."
  }
}
~~~

Validation nên tập trung vào các quy tắc mà module có thể kiểm tra từ đầu vào. Những điều kiện phụ thuộc trạng thái thực tế, chẳng hạn subnet có tồn tại hoặc role có quyền phù hợp, cần được xác minh bằng data source, policy check hoặc kiểm thử tích hợp.

Với object đầu vào, có thể dùng type constraint để yêu cầu các trường cần thiết và tránh cấu hình thiếu. Với giá trị tùy chọn, cần xác định rõ hành vi khi không truyền: dùng default, bỏ qua thuộc tính hay không tạo tài nguyên. Tránh để giá trị null hoặc chuỗi rỗng có ý nghĩa không rõ ràng.

## 10. Đầu ra phục vụ pipeline và module khác

Output có thể được dùng để nối các module, cung cấp thông tin cho bước triển khai tiếp theo hoặc hiển thị thông tin vận hành.

Ví dụ module mạng công bố subnet ID:

~~~hcl
output "application_subnet_id" {
  description = "ID mạng con dành cho ứng dụng"
  value       = aws_subnet.application.id
}
~~~

Module ứng dụng nhận giá trị đó:

~~~hcl
module "application" {
  source    = "./modules/application"
  subnet_id = module.network.application_subnet_id
}
~~~

Root output có thể công bố endpoint:

~~~hcl
output "application_endpoint" {
  description = "Endpoint của ứng dụng"
  value       = module.application.endpoint
}
~~~

Pipeline có thể đọc output sau khi apply để chạy smoke test hoặc cập nhật bước triển khai tiếp theo. Cần tránh để pipeline phụ thuộc vào việc phân tích văn bản hiển thị không ổn định. Nếu cần tích hợp máy đọc, dùng định dạng có cấu trúc và chỉ xuất những giá trị cần thiết.

Output nên được thiết kế ổn định về tên và kiểu. Khi đổi tên output hoặc đổi kiểu dữ liệu, các module và pipeline tiêu thụ có thể bị ảnh hưởng. Hãy xem output như API: thay đổi cần được rà soát, ghi nhận và kiểm thử.

## 11. Cùng nguyên tắc trong các công cụ khác

Tên gọi và cơ chế cụ thể khác nhau, nhưng nhiều công cụ đều có cách khai báo đầu vào và công bố kết quả.

| Công cụ | Đầu vào | Phạm vi / cách truyền | Đầu ra |
|---|---|---|---|
| Terraform/OpenTofu | Input variables, tfvars, environment variables | Root module truyền biến vào child module | Module outputs và root outputs |
| Pulumi | Config của project/stack, arguments của component | Stack config và tham số constructor | Stack outputs hoặc component properties |
| Ansible | Variables, inventory, group_vars, host_vars, extra vars | Inventory group/host và play/task scope | Registered variables, facts và callback output |
| AWS CloudFormation | Parameters, mappings, dynamic references | Stack parameters và nested stack parameters | Outputs của stack |
| Azure Bicep/ARM | Parameters, parameter files | Module parameters và deployment scope | Outputs của deployment hoặc module |

Trong Ansible, ví dụ inventory có thể chia theo môi trường:

~~~ini
[web_dev]
dev-web-01

[web_staging]
staging-web-01
staging-web-02
~~~

Các biến dùng chung hoặc riêng theo nhóm có thể được đặt trong group_vars. Cần hiểu thứ tự ưu tiên biến của Ansible vì extra vars, play vars, host vars và group vars có precedence khác nhau. Nếu cùng một biến được khai báo ở nhiều scope, giá trị cuối cùng có thể không giống điều người đọc dự đoán.

Trong Pulumi, cấu hình stack giúp mỗi môi trường có giá trị riêng; component nhận tham số rõ ràng và stack outputs công bố kết quả. Với CloudFormation hoặc Bicep, parameters và outputs đóng vai trò tương tự giao diện đầu vào/đầu ra giữa stack, module và pipeline.

Dù dùng công cụ nào, nguyên tắc chung vẫn là: đầu vào có nguồn rõ ràng, phạm vi dữ liệu có thể hiểu được, giao diện module tường minh và đầu ra chỉ công bố thông tin cần thiết.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Child module tham chiếu trực tiếp biến của root | Module phụ thuộc ngầm vào nơi gọi và không thể tái sử dụng | Khai báo input và truyền giá trị rõ ràng |
| Dùng local như một giao diện chia sẻ | Module khác không thể truy cập local | Công bố output hoặc truyền qua input |
| Output quá nhiều thuộc tính nội bộ | Tạo liên kết chặt giữa module và người gọi | Chỉ công bố dữ liệu cần thiết |
| Không kiểm tra kiểu và giới hạn input | Lỗi chỉ xuất hiện khi tạo tài nguyên | Dùng type constraint và validation |
| Default production quá dễ dãi | Có thể triển khai bằng giá trị không được phê duyệt | Yêu cầu truyền rõ các giá trị quan trọng |
| Cấp cùng một file biến cho mọi môi trường | Nhầm tài khoản, region hoặc cấu hình | Tách cấu hình và backend theo môi trường |
| Dùng workspace như ranh giới bảo mật | Quyền backend hoặc provider vẫn có thể truy cập nhiều môi trường | Tách quyền, danh tính và backend phù hợp |
| Đưa secret vào tfvars commit lên Git | Lộ thông tin xác thực | Dùng secret manager hoặc workload identity |
| Chỉ đánh dấu sensitive rồi cho rằng state an toàn | Secret vẫn có thể nằm trong state và plan | Mã hóa, phân quyền và hạn chế lưu trữ |
| Dùng output để chia sẻ mọi dữ liệu giữa root module | Tăng quyền đọc và liên kết không cần thiết | Dùng giao diện hẹp hoặc parameter store phù hợp |
| Cấp biến qua nhiều nguồn không có quy ước | Khó truy vết giá trị cuối cùng | Chọn nguồn chính và ghi nhận trong pipeline |

## Danh sách kiểm tra khi thiết kế input và output

- [ ] Mỗi input có tên, kiểu, mô tả và default hoặc yêu cầu bắt buộc rõ ràng.
- [ ] Giá trị quan trọng được kiểm tra bằng validation.
- [ ] Root module truyền input tường minh cho từng child module.
- [ ] Child module chỉ phụ thuộc vào input và provider được khai báo.
- [ ] Local chỉ dùng cho giá trị dẫn xuất trong phạm vi module.
- [ ] Output công bố đúng các thuộc tính cần cho người gọi.
- [ ] Root output được thiết kế như giao diện cho CLI hoặc pipeline.
- [ ] Cấu hình dev, staging và production được tách và có thể truy vết.
- [ ] Backend, tài khoản, region và danh tính thực thi được xác định riêng cho môi trường.
- [ ] Không commit bí mật vào Git hoặc file biến thông thường.
- [ ] Sensitive được dùng đúng mục đích và state/plan vẫn được bảo vệ.
- [ ] Thay đổi tên, kiểu hoặc ý nghĩa output được rà soát như thay đổi API.
- [ ] Pipeline dùng cùng bộ đầu vào cho plan và apply đã được phê duyệt.

Thiết kế phạm vi hiển thị và luồng truyền cấu hình rõ ràng giúp module IaC hoạt động độc lập, dễ kiểm thử và có thể tái sử dụng. Khi mỗi môi trường cung cấp đúng đầu vào, module chỉ công bố những kết quả cần thiết và bí mật được xử lý theo đúng ranh giới, toàn bộ hệ thống sẽ dễ vận hành và ít gặp lỗi do cấu hình truyền sai.

