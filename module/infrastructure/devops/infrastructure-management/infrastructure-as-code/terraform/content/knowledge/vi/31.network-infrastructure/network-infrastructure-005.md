# Xuất đầu ra mạng để module máy chủ hoặc dịch vụ sử dụng

Network module thường tạo ra nhiều tài nguyên mà module máy chủ hoặc dịch vụ cần dùng: VPC/VNet, subnet, security group hoặc network security group, route, endpoint và các định danh liên quan. Module consumer không nên phải biết cách network module tạo từng resource. Thay vào đó, network module công bố một **output contract** rõ ràng, ổn định và đủ dùng; module máy chủ nhận các giá trị đó qua input variables.

Trong Terraform, output là giao diện công khai của child module và là cách root module đưa thông tin cần thiết ra bên ngoài. Output tốt giúp các module kết hợp được với nhau mà không phụ thuộc vào cấu trúc nội bộ, giảm coupling và giúp thay đổi network implementation có kiểm soát.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thuộc chương **Mạng và kết nối**. Nội dung tập trung vào cách thiết kế output contract cho hạ tầng mạng, xuất ID và thuộc tính cần thiết, truyền output sang module compute/service, xử lý dependency, công bố dữ liệu giữa workspace và kiểm tra tính tương thích của contract.

## 1. Vai trò của output trong kiến trúc module

Terraform module có thể chứa nhiều resource, data source, local value và module con. Từ bên ngoài, caller chỉ truy cập được những giá trị mà module công bố bằng output.

Ví dụ, network module có thể tạo:

- Một VPC hoặc VNet.
- Public subnet và private subnet.
- Route table, route và association.
- Security group hoặc network security group.
- NAT gateway, internet gateway hoặc network endpoint.
- Các thông tin định tuyến và DNS cần thiết.

Module máy chủ hoặc dịch vụ thường chỉ cần một tập nhỏ các giá trị như:

- VPC/VNet ID để xác định network boundary.
- Danh sách subnet ID để đặt workload.
- Security group ID để gắn rule phù hợp.
- Map subnet theo availability zone hoặc zone.
- Endpoint hoặc DNS name của dịch vụ mạng khi consumer thực sự cần.

Output là hợp đồng giữa producer module và consumer module. Producer chịu trách nhiệm tạo và công bố giá trị; consumer khai báo input với kiểu dữ liệu và validation phù hợp.

### 1.1. Luồng dữ liệu giữa các module

```mermaid
flowchart LR
    A["Network module"]
    B["VPC / VNet"]
    C["Private subnets"]
    D["Application security group"]
    E["Network outputs"]
    F["Service module inputs"]
    G["Compute / application resources"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> E
    D --> E
    E --> F
    F --> G
```

Root module kết nối các module bằng expression tham chiếu output. Consumer không cần truy cập trực tiếp resource address nội bộ của network module.

### 1.2. Output không phải bản sao toàn bộ resource

Một output nên công bố dữ liệu mà caller cần để tích hợp. Tránh xuất toàn bộ object lớn hoặc mọi thuộc tính provider trả về chỉ vì chúng có sẵn.

Ví dụ, module service thường cần `vpc_id` và `private_subnet_ids`; nó không nhất thiết cần biết route table được đặt tên thế nào hoặc network module dùng bao nhiêu local values để tạo subnet.

Giữ output nhỏ và có ý nghĩa giúp module ít phụ thuộc vào implementation details.

## 2. Thiết kế output contract trước khi viết HCL

Trước khi khai báo output, hãy xác định consumer cần làm gì. Cùng một network có thể phục vụ nhiều loại consumer: compute instance, Kubernetes cluster, database, load balancer hoặc managed service.

Tạo bảng contract:

| Output | Ý nghĩa | Kiểu dữ liệu mong muốn | Consumer |
|---|---|---|---|
| `vpc_id` | ID của network boundary | `string` | Compute, database, load balancer |
| `private_subnet_ids` | Các subnet dành cho workload nội bộ | `list(string)` | Compute, service |
| `private_subnet_ids_by_az` | Subnet private được ánh xạ theo AZ | `map(string)` | Workload cần phân bố theo AZ |
| `public_subnet_ids` | Các subnet public | `list(string)` | Public load balancer hoặc edge service |
| `application_security_group_id` | Security group cho application tier | `string` | Compute/service |
| `vpc_cidr` | CIDR của VPC | `string` | Rule, route hoặc kiểm tra kết nối |
| `private_dns_zone_id` | ID của private DNS zone nếu module sở hữu | `string` | Service cần liên kết DNS |

Không phải network module nào cũng cần tất cả các output trên. Chỉ công bố những giá trị có consumer thực tế và có ý nghĩa ổn định trong contract.

### 2.1. Chọn list, map hay object

- Dùng `string` cho một resource ID hoặc một DNS name.
- Dùng `list(string)` khi consumer chỉ cần tập ID và không cần biết quan hệ với zone.
- Dùng `map(string)` khi key có ý nghĩa, ví dụ AZ/zone hoặc subnet role.
- Dùng object khi nhiều giá trị liên quan cần được truyền như một nhóm có cấu trúc.

Nếu consumer cần chọn subnet theo availability zone, map thường phù hợp hơn list vì giữ được mối liên hệ giữa key và ID.

### 2.2. Giữ key có ý nghĩa ổn định

Không nên dùng vị trí trong list như một quy ước ngầm, chẳng hạn phần tử đầu tiên luôn là subnet của AZ-a. Thứ tự list có thể thay đổi khi thêm hoặc xóa phần tử.

Nếu vị trí mạng có ý nghĩa, hãy xuất map:

```hcl
output "private_subnet_ids_by_az" {
  description = "Map subnet private theo availability zone"
  value = {
    for az, subnet in aws_subnet.private : az => subnet.id
  }
}
```

Consumer có thể chọn subnet bằng key rõ ràng hoặc lấy `values(...)` khi chỉ cần danh sách.

## 3. Xuất các định danh mạng từ child module

Ví dụ network module AWS tạo VPC và subnet private bằng `for_each`. Các output nên tham chiếu trực tiếp resource attribute để Terraform tự nhận biết dependency.

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.key

  tags = {
    Name = format("%s-private-%s", var.name, each.key)
    Tier = "private"
  }
}

resource "aws_subnet" "public" {
  for_each = var.public_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.key

  tags = {
    Name = format("%s-public-%s", var.name, each.key)
    Tier = "public"
  }
}

resource "aws_security_group" "application" {
  name        = format("%s-application", var.name)
  description = "Security group for application workloads"
  vpc_id      = aws_vpc.main.id
}
```

Khai báo output trong cùng module:

```hcl
output "vpc_id" {
  description = "ID của VPC do module tạo"
  value       = aws_vpc.main.id
}

output "vpc_cidr" {
  description = "CIDR block của VPC"
  value       = aws_vpc.main.cidr_block
}

output "private_subnet_ids" {
  description = "Danh sách ID của các private subnet"
  value       = [for subnet in values(aws_subnet.private) : subnet.id]
}

output "private_subnet_ids_by_az" {
  description = "Map private subnet ID theo availability zone"
  value = {
    for az, subnet in aws_subnet.private : az => subnet.id
  }
}

output "public_subnet_ids" {
  description = "Danh sách ID của các public subnet"
  value       = [for subnet in values(aws_subnet.public) : subnet.id]
}

output "application_security_group_id" {
  description = "Security group ID dành cho application workload"
  value       = aws_security_group.application.id
}
```

Các expression tham chiếu `aws_vpc.main`, `aws_subnet.private` và `aws_security_group.application` tạo implicit dependency. Terraform biết các giá trị output chỉ có thể được xác định sau khi resource tương ứng được xử lý.

### 3.1. Output từ resource dùng count

Nếu resource dùng `count`, có thể xuất danh sách ID bằng splat expression:

```hcl
output "private_subnet_ids" {
  description = "ID của các private subnet"
  value       = aws_subnet.private[*].id
}
```

Danh sách phản ánh thứ tự instance theo index của `count`. Khi index có ý nghĩa trong consumer, cần xác định rõ contract và cách xử lý khi số lượng subnet thay đổi.

### 3.2. Output từ resource dùng for_each

Với `for_each`, resource instances được lưu theo key. Nếu key biểu diễn AZ hoặc subnet role, xuất map để không mất quan hệ đó:

```hcl
output "subnet_ids_by_zone" {
  description = "Map subnet ID theo zone"
  value = {
    for zone, subnet in aws_subnet.private : zone => subnet.id
  }
}
```

Nếu cần list, `values(aws_subnet.private)` trả về các instance theo thứ tự key được sắp xếp. Tuy nhiên, consumer không nên dựa vào vị trí trong list để suy ra zone; hãy dùng map khi quan hệ key/value là một phần của yêu cầu.

## 4. Truyền network outputs sang module máy chủ hoặc dịch vụ

Root module gọi network module và chuyển các output sang input của module compute/service. Đây là nơi contract giữa hai module được thể hiện rõ nhất.

Ví dụ cấu trúc:

```text
.
├── main.tf
├── variables.tf
├── outputs.tf
└── modules
    ├── network
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── application
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Root module:

```hcl
module "network" {
  source = "./modules/network"

  name            = var.name
  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
  public_subnets  = var.public_subnets
}

module "application" {
  source = "./modules/application"

  name                           = var.name
  vpc_id                         = module.network.vpc_id
  private_subnet_ids_by_az       = module.network.private_subnet_ids_by_az
  application_security_group_id = module.network.application_security_group_id
}
```

Module application khai báo input tương ứng:

```hcl
variable "vpc_id" {
  description = "VPC ID nơi application được triển khai"
  type        = string
}

variable "private_subnet_ids_by_az" {
  description = "Private subnet ID theo availability zone"
  type        = map(string)

  validation {
    condition     = length(var.private_subnet_ids_by_az) > 0
    error_message = "Cần ít nhất một private subnet."
  }
}

variable "application_security_group_id" {
  description = "Security group ID cho application workload"
  type        = string
}
```

Consumer module có thể dùng map để đặt workload theo zone:

```hcl
resource "aws_instance" "application" {
  for_each = var.private_subnet_ids_by_az

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value

  vpc_security_group_ids = [
    var.application_security_group_id
  ]

  tags = {
    Name = format("%s-%s", var.name, each.key)
    Zone = each.key
  }
}
```

Ví dụ minh họa cách truyền output và input. Cấu hình production cần bổ sung image, key, IAM profile, storage, monitoring và các thuộc tính phù hợp workload.

### 4.1. Tránh truy cập resource nội bộ của module khác

Không thể tham chiếu trực tiếp resource address bên trong một child module từ caller như thể resource đó nằm trong root module. Caller truy cập qua `module.<name>.<output_name>`.

Điều này tạo ranh giới rõ: module network có thể thay đổi cách tạo subnet hoặc security group mà không bắt buộc consumer biết implementation mới, miễn output contract vẫn được giữ.

### 4.2. Không truyền dữ liệu qua biến toàn cục ngầm

Tránh để module application tự đọc một file output do network module ghi ra, hoặc dựa vào biến môi trường không được khai báo. Truyền dependency bằng input/output giúp Terraform xây dựng graph và thể hiện quan hệ trong code review.

## 5. Thiết kế output object cho network interface

Khi consumer cần một nhóm thông tin liên quan, có thể công bố một object output thay vì nhiều output rời rạc.

Ví dụ:

```hcl
output "network_contract" {
  description = "Các thông tin mạng công khai cho module consumer"

  value = {
    vpc_id                        = aws_vpc.main.id
    vpc_cidr                      = aws_vpc.main.cidr_block
    private_subnet_ids_by_az      = {
      for az, subnet in aws_subnet.private : az => subnet.id
    }
    public_subnet_ids_by_az       = {
      for az, subnet in aws_subnet.public : az => subnet.id
    }
    application_security_group_id = aws_security_group.application.id
  }
}
```

Root module truy cập các field:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id                         = module.network.network_contract.vpc_id
  private_subnet_ids_by_az       = module.network.network_contract.private_subnet_ids_by_az
  application_security_group_id = module.network.network_contract.application_security_group_id
}
```

Object giúp nhóm các giá trị thuộc cùng một contract. Tuy nhiên, nếu consumer chỉ cần một phần dữ liệu hoặc các output có vòng đời khác nhau, output riêng có thể dễ hiểu hơn.

### 5.1. Giữ contract dễ nâng cấp

Khi thêm field vào object, consumer hiện tại thường có thể tiếp tục hoạt động nếu không giả định object chỉ chứa tập field cố định. Khi đổi tên hoặc đổi ý nghĩa field, caller có thể bị lỗi.

Quy ước:

- Tên field mô tả ý nghĩa, không mô tả implementation.
- Không tái sử dụng tên cũ cho giá trị có semantics khác.
- Không đổi list thành map hoặc string thành object mà không đánh giá consumer.
- Bổ sung field mới theo cách tương thích nếu có thể.
- Ghi rõ breaking change khi cần đổi cấu trúc.

## 6. Dùng output để thể hiện dependency trong graph

Terraform xây dựng dependency graph từ các expression tham chiếu. Khi output của network module được dùng làm input cho application module, Terraform hiểu application cần giá trị từ network trước khi thực hiện thao tác phụ thuộc.

Ví dụ:

```hcl
module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Tham chiếu `module.network.private_subnet_ids` tạo dependency giữa hai module. Không cần thêm `depends_on` chỉ để lặp lại quan hệ đã được biểu diễn bằng reference.

### 6.1. Khi nào cần depends_on?

Có những dependency mang tính vận hành nhưng không thể hiện trực tiếp trong giá trị output. Ví dụ, một module cần đợi một policy attachment hoặc association hoàn tất dù input của consumer không tham chiếu trực tiếp resource đó.

Có thể khai báo explicit dependency ở module call:

```hcl
module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids

  depends_on = [
    module.network
  ]
}
```

Chỉ dùng `depends_on` khi dependency không được thể hiện qua expression và thực sự cần thiết. Phụ thuộc quá rộng có thể làm Terraform phải chờ nhiều resource không liên quan, giảm khả năng parallelism và khiến plan khó hiểu.

### 6.2. Output không tự bảo đảm service đã sẵn sàng

Một output chứa subnet ID chỉ chứng minh Terraform có giá trị ID trong state/plan. Nó không chứng minh route, DNS, firewall hoặc application endpoint đã hoạt động đúng.

Readiness cần được xác minh bằng health check, integration test hoặc kiểm tra vận hành riêng. Không dùng việc output tồn tại làm bằng chứng duy nhất cho connectivity.

## 7. Công bố output ở root module

Output của child module chỉ có thể được caller trực tiếp sử dụng trong cấu hình cha. Nếu muốn người vận hành xem giá trị sau khi apply, root module cần khai báo output riêng.

Ví dụ:

```hcl
output "network_vpc_id" {
  description = "VPC ID của stack hiện tại"
  value       = module.network.vpc_id
}

output "application_private_subnet_ids" {
  description = "Private subnet IDs dành cho application"
  value       = module.network.private_subnet_ids
}

output "application_security_group_id" {
  description = "Security group ID dành cho application"
  value       = module.network.application_security_group_id
}
```

Sau khi apply, người vận hành có thể xem output bằng Terraform CLI:

```shell
terraform output
terraform output network_vpc_id
```

`terraform output` hiển thị root outputs. Nó không phải cơ chế để truy cập mọi local value hoặc mọi thuộc tính resource trong module.

### 7.1. Output dành cho người dùng và output dành cho module consumer

Hai mục đích này có thể khác nhau:

- Output dành cho consumer nên ổn định, có type/shape rõ và chỉ chứa giá trị cần tích hợp.
- Output dành cho operator nên có description dễ hiểu, tên có ngữ nghĩa và không tiết lộ dữ liệu nhạy cảm.

Không cần xuất mọi ID nội bộ ra root chỉ để thuận tiện debug. Chỉ công bố những giá trị có người sử dụng và có mục đích vận hành rõ.

## 8. Output và dữ liệu nhạy cảm

Network output thường là resource ID, CIDR, DNS name hoặc endpoint. Những giá trị này không nhất thiết là secret, nhưng vẫn có thể tiết lộ topology hoặc thông tin nội bộ và cần được chia sẻ đúng phạm vi.

Không xuất password, token, private key hoặc credential thông qua output chỉ vì consumer cần chúng.

Ví dụ đánh dấu output nhạy cảm:

```hcl
output "service_token" {
  description = "Token của dịch vụ"
  value       = var.service_token
  sensitive   = true
}
```

`sensitive = true` giúp Terraform che giá trị trong một số hiển thị CLI, nhưng không loại bỏ giá trị khỏi state hoặc saved plan. Người có quyền đọc state vẫn có thể truy cập dữ liệu đó.

Đối với secret, ưu tiên công bố secret reference hoặc identifier; workload dùng identity để đọc secret từ secret manager lúc runtime. Không dùng output làm secret distribution mechanism.

## 9. Chia sẻ network output giữa các workspace

Khi network và application được quản lý bởi các root module/workspace riêng, `module.network.output` không còn trực tiếp có sẵn trong cấu hình application. Có thể dùng `terraform_remote_state` để đọc output từ state của workspace network, nếu backend và quyền truy cập cho phép.

Ví dụ khái niệm với remote backend:

```hcl
data "terraform_remote_state" "network" {
  backend = "remote"

  config = {
    organization = "acme-platform"

    workspaces = {
      name = "network-prod"
    }
  }
}

module "application" {
  source = "./modules/application"

  vpc_id             = data.terraform_remote_state.network.outputs.vpc_id
  private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

Tên backend và cấu hình phải khớp cách workspace lưu state. Consumer cần credential và quyền truy cập state producer theo backend tương ứng.

### 9.1. Rủi ro bảo mật của terraform_remote_state

Data source `terraform_remote_state` chỉ trình bày outputs trong expression, nhưng quyền truy cập backend thường cho phép đọc toàn bộ state snapshot. State có thể chứa nhiều thuộc tính nhạy cảm hơn các output được công bố.

Vì vậy:

- Chỉ cấp quyền state access cho consumer thực sự được phép.
- Không dùng remote state như API công khai cho nhiều team.
- Không đặt secret value vào output của producer.
- Cân nhắc Parameter Store, Secret Manager, DNS, service catalog hoặc API nội bộ khi consumer chỉ cần một số giá trị hẹp.
- Ghi rõ owner và contract của dữ liệu chia sẻ.

### 9.2. Quản lý freshness và dependency giữa workspace

Workspace producer có thể thay đổi state sau khi consumer đọc output. Cần xác định:

- Khi nào consumer phải cập nhật lại dữ liệu.
- Có cần triển khai network trước application không.
- Ai thông báo breaking change.
- Consumer xử lý khi subnet hoặc security group được thay thế thế nào.
- Có pipeline orchestration hoặc release sequence không.

Remote state data source không tự tạo workflow orchestration giữa hai workspace. Dependency triển khai cần được tổ chức ở pipeline hoặc quy trình phát hành.

## 10. Thiết kế input validation ở module consumer

Network module công bố output; consumer module cần xác nhận input đáp ứng contract mà nó yêu cầu.

Ví dụ:

```hcl
variable "subnet_ids" {
  description = "Danh sách subnet nơi workload được triển khai"
  type        = list(string)

  validation {
    condition     = length(var.subnet_ids) > 0
    error_message = "subnet_ids phải có ít nhất một subnet."
  }
}

variable "vpc_id" {
  description = "ID của VPC chứa các subnet"
  type        = string

  validation {
    condition     = length(trimspace(var.vpc_id)) > 0
    error_message = "vpc_id không được để trống."
  }
}
```

Validation ở consumer kiểm tra hình dạng và điều kiện input có thể xác minh trong Terraform. Nó không chứng minh subnet thuộc đúng VPC hoặc có route phù hợp; các thuộc tính đó có thể cần data source/provider lookup hoặc integration test.

Nếu consumer nhận map subnet theo zone:

```hcl
variable "private_subnet_ids_by_az" {
  description = "Map private subnet ID theo AZ"
  type        = map(string)

  validation {
    condition = (
      length(var.private_subnet_ids_by_az) >= 2 &&
      alltrue([for id in values(var.private_subnet_ids_by_az) : length(trimspace(id)) > 0])
    )
    error_message = "Cần ít nhất hai subnet ID hợp lệ theo AZ."
  }
}
```

Số lượng subnet tối thiểu phải dựa trên yêu cầu thực tế của workload. Không ép mọi ứng dụng phải chạy nhiều AZ nếu môi trường hoặc dịch vụ không yêu cầu.

## 11. Kiểm thử output contract

Output là API của module nên cần được kiểm tra khi module thay đổi.

Các trường hợp nên có:

- Output tồn tại và trả đúng resource identifier.
- Map key phản ánh đúng AZ/zone.
- List không chứa giá trị rỗng hoặc trùng ngoài dự kiến.
- Output thay đổi khi input network thay đổi theo contract.
- Consumer module nhận đúng type và shape.
- Input validation từ chối dữ liệu không hợp lệ.
- Root output công bố đúng giá trị từ child module.
- Thay đổi output không phá vỡ consumer hiện tại.

Có thể dùng `terraform test` với plan assertions để kiểm tra expression và contract mà không tạo hạ tầng thật, tùy provider/mock support. Integration test trên môi trường cô lập có thể xác nhận subnet, route và security group thực tế hoạt động.

Ví dụ test plan:

```hcl
run "exports_requested_network_values" {
  command = plan

  variables {
    name     = "test-network"
    vpc_cidr = "10.80.0.0/16"
  }

  assert {
    condition     = output.vpc_cidr == "10.80.0.0/16"
    error_message = "Output vpc_cidr phải khớp CIDR đầu vào."
  }
}
```

Test cụ thể cần phù hợp với input và resource của module thực tế. Nếu output phụ thuộc giá trị chỉ được biết sau apply, dùng mock provider hoặc test apply trong môi trường an toàn theo chiến lược kiểm thử của nhóm.

### 11.1. Kiểm tra tương thích khi nâng version module

Khi phát hành module network mới:

- Thêm output mới thường ít phá vỡ consumer hơn đổi output hiện có.
- Đổi tên output sẽ làm caller tham chiếu tên cũ lỗi.
- Đổi list sang map có thể phá vỡ kiểu input và expression.
- Thay ý nghĩa subnet public/private có thể gây lỗi vận hành dù type không đổi.
- Xóa output cần xác định toàn bộ consumer đang dùng.

Quản lý module version và ghi release notes. Với thay đổi lớn, giữ output alias trong giai đoạn chuyển tiếp nếu phù hợp.

## 12. Lỗi thường gặp khi xuất output mạng

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Module application không đọc được VPC ID | Network module chưa khai báo output | Thêm output công khai và truyền qua module call |
| Output list không giữ quan hệ với AZ | Dùng list nhưng consumer cần key | Xuất map theo AZ/zone |
| Thứ tự subnet thay đổi giữa các lần plan | Consumer dựa vào vị trí list | Dùng map key có ý nghĩa |
| Consumer phải biết resource name nội bộ | Contract chưa được thiết kế | Công bố output abstraction ổn định |
| Terraform tạo application trước network | Dependency không được thể hiện trong expression | Truyền output làm input hoặc thêm depends_on khi cần |
| Thêm depends_on làm plan chậm | Dependency đã được implicit expression thể hiện | Bỏ phụ thuộc dư thừa |
| Output hiển thị nhưng service không kết nối | Output chỉ là ID, không chứng minh readiness | Kiểm tra route, DNS, SG/NSG và health |
| Remote state consumer đọc được quá nhiều dữ liệu | Quyền backend cho phép đọc toàn bộ state | Giới hạn state access hoặc dùng kênh output hẹp |
| Secret xuất hiện trong output/state | Dùng output để chuyển credential | Chuyển sang secret manager và workload identity |
| Đổi output làm nhiều module lỗi | Breaking change không được quản lý | Version contract, alias chuyển tiếp và cập nhật consumer |
| Output map thiếu zone | Input producer hoặc resource creation không đầy đủ | Kiểm tra map keys và validation |
| Root module không hiển thị child output | Chưa tạo root output | Khai báo output tại root module |

## 13. Quy trình thiết kế và phát hành network outputs

Có thể thực hiện theo trình tự:

1. **Liệt kê consumer:** xác định module máy chủ, database, cluster hoặc service cần dữ liệu mạng.
2. **Xác định nhu cầu:** ghi rõ ID, subnet, security group, CIDR, endpoint hoặc DNS cần thiết.
3. **Chọn data shape:** string, list, map hoặc object theo cách consumer sử dụng.
4. **Định nghĩa contract:** đặt tên, description, semantics, sensitivity và version compatibility.
5. **Khai báo child outputs:** tham chiếu resource attribute hoặc local value có ý nghĩa.
6. **Truyền qua root module:** ánh xạ output sang input của consumer.
7. **Validate consumer input:** dùng type constraint và validation phù hợp.
8. **Kiểm tra dependency graph:** xác nhận resource phụ thuộc được xử lý đúng thứ tự.
9. **Công bố root outputs:** chỉ xuất các giá trị cần cho operator hoặc hệ thống bên ngoài.
10. **Kiểm tra bảo mật:** không đưa secret value vào output; đánh giá state access.
11. **Test contract:** plan assertions, mock provider và integration test khi cần.
12. **Version và phát hành:** ghi breaking change, cập nhật consumer và theo dõi rollout.

## Checklist

- [ ] Đã xác định module consumer và các giá trị mạng thực sự cần.
- [ ] Output có tên và description thể hiện đúng semantics.
- [ ] ID VPC/VNet, subnet và security group được xuất từ resource attribute phù hợp.
- [ ] Dùng map khi consumer cần quan hệ subnet với AZ/zone.
- [ ] Không dựa vào list index để suy ra vị trí mạng nếu thứ tự không phải contract.
- [ ] Consumer nhận output qua input variables có type rõ ràng.
- [ ] Input validation phản ánh yêu cầu thật của workload.
- [ ] Root outputs chỉ công bố dữ liệu cần cho operator hoặc hệ thống khác.
- [ ] Implicit dependency được tạo qua expression tham chiếu output.
- [ ] `depends_on` chỉ dùng khi dependency không thể hiện qua expression.
- [ ] Không coi output ID là bằng chứng network/service đã sẵn sàng.
- [ ] Không đưa password, token hoặc private key vào output.
- [ ] Đã đánh giá rủi ro state access khi dùng `terraform_remote_state`.
- [ ] Output contract có kiểm thử và được version hóa.
- [ ] Thay đổi tên, type hoặc semantics được đánh giá với mọi consumer.
- [ ] Có integration/acceptance check cho route, DNS, firewall và connectivity cần thiết.

## Tài liệu tham khảo

- [Terraform: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform: Module Composition](https://developer.hashicorp.com/terraform/language/modules/develop/composition)
- [Terraform: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform: Type Constraints](https://developer.hashicorp.com/terraform/language/expressions/type-constraints)
- [Terraform: Named Values and Module Outputs](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform: depends_on Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on)
- [Terraform: Remote State Data Source](https://developer.hashicorp.com/terraform/language/state/remote-state-data)
- [Terraform CLI: output](https://developer.hashicorp.com/terraform/cli/commands/output)
- [Terraform CLI: test](https://developer.hashicorp.com/terraform/cli/commands/test)
