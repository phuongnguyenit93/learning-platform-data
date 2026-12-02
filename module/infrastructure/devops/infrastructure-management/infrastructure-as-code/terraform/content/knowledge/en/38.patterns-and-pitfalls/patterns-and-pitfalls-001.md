# Áp dụng module composition thay cho cây module lồng quá sâu

Terraform module giúp đóng gói resource, input và output thành một giao diện có thể tái sử dụng. Khi một hệ thống lớn dần, các module thường được lồng vào nhau: root gọi platform module, platform gọi foundation module, foundation gọi network module, rồi network lại gọi subnet và route modules. Một mức lồng có thể hữu ích để đóng gói một capability, nhưng cây quá sâu làm luồng dữ liệu, dependency, provider và ownership khó theo dõi.

**Module composition** tổ chức root module thành lớp kết hợp các module theo năng lực. Root gọi các module ngang hàng như network, identity, compute và database; sau đó truyền output của module này thành input của module khác. Mỗi module tập trung vào một trách nhiệm rõ, còn root thể hiện kiến trúc tổng thể và thứ tự phụ thuộc.

Mục tiêu không phải xóa mọi module lồng nhau. Một module có thể dùng child module bên trong để triển khai một thành phần phức tạp. Điều cần tránh là tạo nhiều tầng wrapper khiến người đọc phải lần qua nhiều file mới biết resource nào được tạo, dữ liệu đi đâu và module nào sở hữu vòng đời của hạ tầng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thuộc chương **Mẫu thiết kế và lỗi thường gặp**. Nội dung trình bày cách nhận diện cây module quá sâu, thiết kế root module như composition layer, định nghĩa input/output contract, truyền provider, giữ dependency graph rõ ràng, chọn state boundary và chuyển đổi cấu trúc cũ an toàn.

## 1. Module composition giải quyết vấn đề nào?

Một Terraform module là một tập file HCL trong cùng thư mục. Root module là module tại working directory nơi Terraform chạy; các module khác được gọi bằng block `module`.

Module composition là cách kết hợp các module chuyên trách thông qua input và output. Ví dụ, một ứng dụng có thể cần:

- Network module tạo VPC/VNet, subnet và security boundary.
- Identity module tạo role, policy hoặc service account.
- Compute module tạo instance, cluster hoặc workload.
- Database module tạo database và quyền kết nối.
- Observability module tạo log group, metric, alert hoặc dashboard.

Root module gọi các thành phần này và truyền giá trị cần thiết giữa chúng. Network công bố subnet IDs; compute nhận các IDs đó. Identity công bố role ARN; compute gắn role vào workload. Database công bố endpoint; application nhận endpoint hoặc secret reference theo contract.

### 1.1. Composition làm rõ trách nhiệm

Mỗi module có một ranh giới trách nhiệm và một giao diện công khai:

| Module | Trách nhiệm | Ví dụ input | Ví dụ output |
|---|---|---|---|
| network | Tạo network và subnet | CIDR, AZ, subnet map | VPC ID, subnet IDs |
| identity | Tạo workload identity | Tên service, policy scope | Role ARN, service account |
| compute | Tạo máy hoặc workload | Subnet IDs, role ARN, image | Instance IDs, service name |
| database | Tạo database | Network ID, subnet IDs, sizing | Endpoint, database ID |
| observability | Tạo monitoring resources | Resource IDs, labels | Dashboard URL, log group name |

Các module không cần biết implementation bên trong nhau. Chúng chỉ cần hiểu contract đầu vào và đầu ra.

### 1.2. Root module là composition layer

Root module thể hiện quan hệ giữa các thành phần. Nó là nơi thích hợp để:

- Chọn module source và version.
- Cung cấp biến theo môi trường.
- Kết nối output với input.
- Chọn provider configuration và alias.
- Khai báo dependency không thể hiện qua dữ liệu.
- Công bố output ở cấp stack.
- Tạo ranh giới state và workflow triển khai.

Root module vẫn có thể khai báo resource trực tiếp khi resource đó thuộc trách nhiệm của stack. Composition không yêu cầu mọi resource phải được đóng gói thành module riêng.

## 2. Nhận diện cây module lồng quá sâu

Cây module sâu thường xuất hiện khi mỗi nhóm resource đều được bọc trong một module nhỏ, rồi module đó lại được bọc trong module khác dù không có giao diện hoặc quy tắc nghiệp vụ mới.

Ví dụ cấu trúc khó theo dõi:

```text
root
└── platform
    └── foundation
        ├── network
        │   └── connectivity
        │       ├── vpc
        │       └── subnets
        └── workloads
            └── application
                └── compute
```

Để tìm nơi tạo subnet, người đọc phải lần qua nhiều tầng. Để truyền subnet ID tới compute, giá trị có thể phải đi qua nhiều output/input chỉ để chuyển tiếp.

Các dấu hiệu cần xem xét:

- Một giá trị phải đi qua nhiều module chỉ để tới consumer cuối.
- Module wrapper gần như chỉ khai báo một block `module` và chuyển tiếp toàn bộ biến/output.
- Root không thể hiện được network, identity, compute và database phụ thuộc nhau thế nào.
- Provider alias bị khai báo hoặc ánh xạ ở nhiều tầng.
- Thay đổi một input phải sửa nhiều file chỉ để chuyển tiếp giá trị.
- Không rõ module nào sở hữu resource và vòng đời của nó.
- Debug lỗi phải mở nhiều tầng module mới tìm được resource address.
- Một module chứa nhiều năng lực không liên quan và có nhiều consumer khác nhau.

Không có một con số độ sâu tối đa áp dụng cho mọi hệ thống. Một module lồng một hoặc hai tầng có thể hợp lý khi nó đóng gói một capability nội bộ. Vấn đề nằm ở chi phí hiểu, thay đổi, kiểm thử và vận hành mà các tầng đó tạo ra.

### 2.1. Phân biệt abstraction hữu ích và wrapper dư thừa

Một module con hữu ích thường có ít nhất một lý do rõ:

- Đóng gói nhiều resource cùng thực hiện một capability.
- Bảo vệ invariant hoặc quy tắc cấu hình.
- Chuẩn hóa input/output cho nhiều stack.
- Tái sử dụng một cấu trúc có vòng đời độc lập.
- Che implementation phức tạp bằng contract ổn định.

Một wrapper dư thừa thường chỉ chuyển tiếp input/output mà không thêm quy tắc, validation, ownership hoặc giá trị tái sử dụng đáng kể.

Trước khi thêm module mới, hãy hỏi: nếu bỏ lớp này, consumer có phải biết thêm chi tiết nội bộ hoặc lặp lại logic không? Nếu câu trả lời là không, module đó có thể không cần thiết.

## 3. Chuyển từ nested tree sang root composition

Giả sử một module platform đang tạo network và application bên trong:

```hcl
module "platform" {
  source = "./modules/platform"

  name     = var.name
  vpc_cidr = var.vpc_cidr
  app_ami  = var.app_ami
}
```

Bên trong platform module, network và application được gọi lồng nhau:

```hcl
module "network" {
  source = "../network"

  name     = var.name
  vpc_cidr = var.vpc_cidr
}

module "application" {
  source = "../application"

  name            = var.name
  vpc_id          = module.network.vpc_id
  private_subnets = module.network.private_subnet_ids
}
```

Cấu trúc này không sai nếu platform là một sản phẩm hoàn chỉnh, có owner và lifecycle riêng. Nhưng nếu root cần kết hợp network với nhiều stack khác, hoặc cần điều khiển riêng module network/application, có thể đưa các module lên cùng một tầng:

```hcl
module "network" {
  source = "./modules/network"

  name     = var.name
  vpc_cidr = var.vpc_cidr
}

module "application" {
  source = "./modules/application"

  name            = var.name
  vpc_id          = module.network.vpc_id
  private_subnets = module.network.private_subnet_ids
}
```

Root giờ thể hiện trực tiếp quan hệ producer/consumer. Network và application vẫn được đóng gói; chỉ thay đổi nơi kết hợp chúng.

### 3.1. Sơ đồ trước và sau

```mermaid
flowchart TD
    subgraph Before["Cây lồng nhiều tầng"]
        R1["Root"]
        P["Platform"]
        F["Foundation"]
        N["Network"]
        C["Connectivity"]
        S["Subnets"]
        A["Application"]
        W["Workloads"]
        R1 --> P --> F --> N --> C --> S
        F --> A --> W
    end
    subgraph After["Root composition"]
        R2["Root"]
        N2["Network module"]
        I2["Identity module"]
        A2["Application module"]
        D2["Database module"]
        R2 --> N2
        R2 --> I2
        R2 --> A2
        R2 --> D2
        N2 --> A2
        I2 --> A2
        N2 --> D2
    end
```

Sơ đồ sau cho thấy các module chuyên trách được gọi từ cùng một root; các mũi tên biểu diễn dependency qua output/input. Đây là dependency giữa các module, không phải thứ tự gọi thủ công.

## 4. Thiết kế root module và thư mục theo stack

Một cấu trúc dễ hiểu có thể tách reusable modules khỏi root configurations:

```text
terraform/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── identity/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── application/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── database/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── stacks/
    ├── development/
    │   ├── main.tf
    │   ├── variables.tf
    │   ├── outputs.tf
    │   └── terraform.tfvars
    └── production/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── terraform.tfvars
```

Mỗi thư mục stack là một root module độc lập. Nếu development và production dùng chung topology, chúng có thể gọi cùng reusable modules nhưng truyền input khác nhau. Nếu lifecycle hoặc quyền sở hữu khác nhau, có thể tách thành nhiều root/state riêng.

Không cần tạo một root module cho mỗi resource. Ranh giới stack nên dựa trên lifecycle, quyền, blast radius, nhịp triển khai và trách nhiệm owner.

### 4.1. Root module điều phối, child module triển khai

Root module nên dễ đọc như bản đồ kiến trúc:

```hcl
module "network" {
  source = "../../modules/network"

  name        = var.name
  environment = var.environment
  cidr_block  = var.vpc_cidr
}

module "identity" {
  source = "../../modules/identity"

  service_name = var.name
  environment  = var.environment
}

module "application" {
  source = "../../modules/application"

  name              = var.name
  subnet_ids        = module.network.private_subnet_ids
  workload_role_arn = module.identity.workload_role_arn
}

module "database" {
  source = "../../modules/database"

  name       = var.name
  subnet_ids = module.network.database_subnet_ids
}
```

Các module được khai báo ngang hàng. Terraform tự xây dựng dependency graph từ các expression tham chiếu output. Application phụ thuộc network và identity; database phụ thuộc network. Network không cần gọi ngược application hoặc database.

### 4.2. Không biến root thành một module khổng lồ

Composition không có nghĩa root phải chứa mọi resource. Root nên tập trung vào wiring và những resource thật sự thuộc stack. Resource group có logic, lifecycle hoặc contract riêng nên nằm trong child module.

Nếu root có hàng trăm block resource, nhiều logic lặp và nhiều nhóm owner, hãy tách module theo capability. Mục tiêu là giảm coupling mà vẫn giữ được luồng kiến trúc rõ.

## 5. Định nghĩa input/output contract giữa các module

Input/output là giao diện của module. Contract tốt mô tả ý nghĩa dữ liệu, kiểu, điều kiện hợp lệ và mức độ ổn định.

Ví dụ network module:

```hcl
variable "name" {
  description = "Tên định danh của network stack"
  type        = string
}

variable "cidr_block" {
  description = "CIDR block của VPC"
  type        = string
}

variable "private_subnets" {
  description = "Map subnet private theo availability zone"
  type = map(object({
    cidr_block = string
  }))
  default = {}
}

output "vpc_id" {
  description = "VPC ID để module consumer sử dụng"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Map subnet ID theo availability zone"
  value = {
    for az, subnet in aws_subnet.private : az => subnet.id
  }
}
```

Consumer module khai báo input tương ứng:

```hcl
variable "subnet_ids" {
  description = "Các subnet mà workload được phép sử dụng"
  type        = map(string)

  validation {
    condition     = length(var.subnet_ids) > 0
    error_message = "Cần cung cấp ít nhất một subnet."
  }
}
```

Root truyền output trực tiếp:

```hcl
module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Không nên dùng tên biến mơ hồ như `value` hoặc `data`. Dùng tên thể hiện semantics như `private_subnet_ids_by_az` hoặc `workload_role_arn` để người đọc biết dữ liệu đại diện cho điều gì.

### 5.1. Chọn kiểu dữ liệu theo nhu cầu consumer

| Kiểu | Khi phù hợp | Ví dụ |
|---|---|---|
| `string` | Một ID, ARN, endpoint hoặc tên | `vpc_id` |
| `list(string)` | Tập giá trị không cần quan hệ key | `subnet_ids` |
| `map(string)` | Tập giá trị có key ổn định | Subnet ID theo AZ |
| `object` | Nhiều thuộc tính thuộc cùng contract | Network interface |
| `set(string)` | Tập giá trị duy nhất, thứ tự không có ý nghĩa | Danh sách feature flags |

Nếu consumer cần biết subnet thuộc AZ nào, map tốt hơn list. Nếu consumer chỉ cần gắn tất cả subnet vào một resource, list có thể đủ.

### 5.2. Không xuất implementation details

Output nên công bố những gì consumer cần, không phải toàn bộ resource object. Ví dụ, application cần subnet ID chứ không cần biết network module dùng resource name `aws_subnet.private` hay một module con khác.

Giữ contract ổn định cho phép thay đổi implementation mà không phải sửa mọi consumer.

### 5.3. Tránh output chỉ để chuyển tiếp

Một chuỗi module wrapper có thể có output chỉ nhận từ child module rồi trả nguyên trạng lên parent, sau đó parent lại chuyển tiếp tiếp. Nếu lớp trung gian không cần dùng hoặc kiểm soát giá trị đó, hãy cân nhắc đưa module consumer lên root composition để rút ngắn đường truyền.

Tuy nhiên, nếu wrapper thật sự là API công khai của một platform module, việc chuyển tiếp output có thể có chủ đích. Hãy xác định module nào là caller bên ngoài và contract nào cần được giữ.

## 6. Để Terraform tự suy ra dependency từ output/input

Khi module A xuất giá trị và module B nhận giá trị đó làm input, Terraform tạo implicit dependency.

Ví dụ:

```hcl
module "network" {
  source = "../../modules/network"
}

module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Terraform biết application cần output của network trước khi hoàn thành các thao tác phụ thuộc. Không cần thêm `depends_on` chỉ để lặp lại dependency đã được expression thể hiện.

### 6.1. Khi nào dùng depends_on ở module?

Có thể có dependency không thể hiện qua input/output, ví dụ một module phải đợi policy attachment hoặc association hoàn tất dù không dùng trực tiếp output của resource đó.

```hcl
module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids

  depends_on = [
    module.identity
  ]
}
```

Chỉ thêm dependency khi có lý do kỹ thuật rõ. Module-level `depends_on` có thể tạo dependency rộng hơn cần thiết, làm giảm parallelism và khiến plan khó hiểu.

Nếu có thể, hãy biểu diễn quan hệ bằng output có ý nghĩa thay vì dùng depends_on như cách che một contract thiếu dữ liệu.

### 6.2. Không tạo dependency vòng

Một module không nên cần output từ module khác trong khi module kia cũng cần output của nó. Ví dụ network cần compute ID để tạo rule, nhưng compute lại cần subnet ID từ network, có thể tạo vòng dependency.

Tách phần dùng chung thành input hoặc module chuyên trách thứ ba. Ví dụ, security rules có thể được quản lý trong module network/identity riêng với input là các selector ổn định, hoặc root module có thể tạo resource kết nối hai phía sau khi cả hai output đã sẵn sàng.

## 7. Quản lý provider ở root và truyền xuống child module

Provider configuration thường thuộc root module vì root biết region, account, subscription, project và credentials của stack. Child module nên khai báo provider requirement và nhận provider configuration từ caller.

Trong child module, khai báo source và version requirement:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
```

Root module cấu hình provider:

```hcl
provider "aws" {
  region = var.region
}
```

Khi child module dùng default provider cùng source, Terraform có thể truyền provider configuration mặc định theo cơ chế inheritance. Với alias hoặc nhiều account/region, truyền rõ provider qua meta-argument `providers`.

Ví dụ root có hai cấu hình:

```hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "replica"
  region = var.replica_region
}

module "replication" {
  source = "../../modules/replication"

  providers = {
    aws.primary = aws
    aws.replica = aws.replica
  }
}
```

Child module khai báo các alias mà nó yêu cầu:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.primary,
        aws.replica
      ]
    }
  }
}
```

Resource trong child module có thể chỉ rõ provider alias phù hợp. Không đặt provider configuration riêng bên trong reusable child module theo kiểu khiến caller mất khả năng điều phối account/region. Root composition nên là nơi quyết định provider context.

### 7.1. Provider alias là một phần của contract vận hành

Nếu module cần hai account hoặc hai region, hãy ghi rõ alias nào dùng cho source/destination, principal/role tương ứng, region/project, ai cấp credential và resource nào được phép tạo ở mỗi phía.

Provider alias không phải secret. Credential thực tế nên được cấp qua environment, workload identity hoặc cơ chế an toàn của runner.

## 8. Chọn module boundary theo capability và lifecycle

Không nên chia module chỉ theo số lượng resource hoặc file. Hãy nhóm resource có trách nhiệm, thay đổi và vòng đời liên quan.

Một module network có thể sở hữu VPC, subnet, route table và gateway vì chúng cùng tạo network foundation. Một module application có thể sở hữu compute, load balancer attachment và service configuration nếu chúng cùng phục vụ một workload.

Cần xem xét tách module khi:

- Hai nhóm resource có owner khác nhau.
- Chúng có nhịp triển khai hoặc cửa sổ bảo trì khác nhau.
- Một phần cần quyền apply cao hơn phần còn lại.
- Một phần được tái sử dụng bởi nhiều stack.
- State chung làm blast radius quá lớn.
- Module có quá nhiều input không liên quan vì phục vụ nhiều trường hợp khác nhau.

Ngược lại, tránh tách một resource đơn lẻ thành module chỉ để tạo thêm một tầng. Nếu module không có abstraction hoặc contract có ích, giữ resource ở module hiện tại có thể đơn giản hơn.

### 8.1. Tách composition khỏi state boundary

Module boundary và state boundary không nhất thiết giống nhau. Nhiều module có thể được compose trong một root module và cùng một state. Ngược lại, hai root module có thể dùng chung reusable module nhưng giữ state riêng.

Quyết định state boundary nên dựa trên lifecycle, owner, quyền đọc state và quyền apply, blast radius, mức độ phụ thuộc giữa stack, nhu cầu triển khai độc lập và cách chia sẻ output.

Không tách workspace chỉ vì hai thành phần nằm trong hai module khác nhau. Cũng không gộp hai stack chỉ vì chúng có dependency dữ liệu.

## 9. Khi các stack có state riêng

Khi network và application nằm trong hai root module/workspace khác nhau, root composition không còn trực tiếp truyền `module.network.output`. Cần một contract liên stack.

Có thể dùng `terraform_remote_state` nếu consumer được phép đọc state producer. Tuy nhiên, data source này có thể yêu cầu quyền đọc toàn bộ state snapshot, không chỉ các output công bố.

Với nhiều team hoặc ranh giới bảo mật khác nhau, cân nhắc công bố dữ liệu cần thiết qua Parameter Store/secret manager, DNS/service discovery, API nội bộ có authentication, service catalog hoặc kho metadata có schema và quyền truy cập riêng.

Chỉ dùng remote state khi quyền truy cập state phù hợp với consumer và tổ chức chấp nhận ranh giới bảo mật đó.

### 9.1. Không tạo module composition xuyên workspace bằng cách giả lập

Một module call chỉ kết hợp module trong cùng root configuration và state context. Không thể gọi một module block trong workspace khác như một child module đang chạy độc lập.

Nếu hai stack có state riêng, hãy thiết kế contract chia sẻ rõ ràng và pipeline orchestration riêng. Không dùng file local tạm hoặc biến môi trường không được khai báo để truyền output ngầm.

### 9.2. Quản lý thứ tự phát hành

Nếu application cần network trước khi triển khai, pipeline nên thể hiện thứ tự đó. Khi network output đổi, cần biết consumer nào phải plan lại.

Ghi nhận owner, contract version và quy trình thông báo breaking change. Remote state read không tự tạo release dependency hoặc bảo đảm consumer được triển khai lại sau producer.

## 10. Version hóa module và kiểm soát thay đổi contract

Reusable module nên có version hoặc source reference ổn định. Root module cần chủ động nâng version và review thay đổi.

Ví dụ module registry:

```hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 3.0"

  name       = var.name
  cidr_block = var.vpc_cidr
}
```

Với Git source, có thể pin tag hoặc commit reference đã review. Tránh trỏ production vào branch thay đổi liên tục nếu không có quy trình kiểm soát tương ứng.

### 10.1. Thay đổi tương thích và breaking change

Thường ít phá vỡ consumer hơn khi thêm output mới, thêm input optional có default an toàn, bổ sung validation không loại bỏ input hợp lệ hiện có, hoặc bổ sung resource nội bộ mà không đổi contract.

Có thể là breaking change khi đổi tên input/output, đổi type (ví dụ list thành map), đổi semantics, xóa output đang được dùng, thay provider alias/quyền mới hoặc thay đổi resource address/lifecycle gây replacement.

Ghi release notes, cập nhật version constraint và thử consumer trước khi rollout production.

## 11. Refactor từ cây lồng sâu mà giữ nguyên resource

Chuyển module từ nested tree lên root composition có thể làm thay đổi resource address trong state dù remote object không đổi.

Ví dụ address cũ:

```text
module.platform.module.network.aws_vpc.main
```

Sau khi đưa network thành module ngang hàng:

```text
module.network.aws_vpc.main
```

Nếu không có mapping, Terraform có thể xem address cũ bị bỏ và address mới là resource cần tạo. Trước khi apply, kiểm tra plan để bảo đảm không có destroy/create ngoài dự kiến.

### 11.1. Dùng moved block cho refactor address

Có thể mô tả mapping tại root module:

```hcl
moved {
  from = module.platform.module.network.aws_vpc.main
  to   = module.network.aws_vpc.main
}

moved {
  from = module.platform.module.network.aws_subnet.private["app-a"]
  to   = module.network.aws_subnet.private["app-a"]
}
```

Mapping cần phản ánh chính xác address cũ và mới trong từng workspace. Với resource dùng count/for_each, giữ index/key tương ứng. Moved block không di chuyển remote object; nó hướng dẫn Terraform cập nhật địa chỉ quản lý trong state.

### 11.2. Quy trình refactor an toàn

1. Ghi lại workspace, backend và state version hiện tại.
2. Xác định module/resource address trước refactor.
3. Thiết kế root composition và contract mới.
4. Chuyển module call và provider mapping.
5. Thêm moved block cho các address thực sự đổi.
6. Chạy plan trong môi trường được phép và review từng action.
7. Dừng nếu plan đề xuất destroy/recreate ngoài dự kiến.
8. Kiểm tra output và dependency graph sau refactor.
9. Rollout lần lượt các workspace theo thứ tự đã thống nhất.
10. Chỉ xóa moved mapping khi mọi state cần migration đã đi qua giai đoạn chuyển đổi.

Không dùng state mv hàng loạt để che một refactor chưa có mapping hoặc chưa được review. Nếu cần state command, phải có backup và xác minh address source/destination trước.

## 12. Anti-pattern trong module composition

| Anti-pattern | Vì sao gây khó khăn | Cách cải thiện |
|---|---|---|
| Cây module lồng quá sâu | Khó theo dõi input/output và ownership | Đưa module capability lên root composition khi phù hợp |
| Wrapper chỉ chuyển tiếp mọi biến | Tăng tầng mà không thêm abstraction | Bỏ wrapper hoặc xác định contract thực sự |
| Module khổng lồ | Nhiều owner, input và lifecycle trộn lẫn | Chia theo capability và lifecycle |
| Một module cho mỗi resource | Tăng boilerplate và graph phức tạp | Gom resource có trách nhiệm liên quan |
| Child module tự cấu hình provider | Khó điều phối account/region và credential | Cấu hình provider ở root, truyền xuống |
| Dùng depends_on cho mọi module | Dependency rộng, giảm parallelism | Truyền output thành input để tạo implicit dependency |
| Dependency vòng giữa modules | Terraform không thể sắp xếp graph | Tách contract chung hoặc resource kết nối ra root |
| Output chuyển tiếp qua nhiều tầng | Khó biết producer/consumer thực sự | Rút ngắn đường dữ liệu hoặc giữ façade có chủ đích |
| Dùng remote state như API công khai | Consumer có thể cần quyền đọc toàn bộ state | Công bố output qua kênh có scope hẹp |
| Tách module đồng nghĩa tách state | Tạo ranh giới state không cần thiết | Quyết định module và state boundary riêng |
| Source module không pin version | Kết quả có thể thay đổi ngoài review | Pin version/tag/commit phù hợp |
| Refactor mà không moved mapping | Plan có thể đề xuất recreate resource | Lập address mapping và review plan |

## 13. Kiểm thử module và composition

Kiểm thử cần xác nhận cả module riêng lẻ lẫn cách root kết hợp chúng.

### 13.1. Kiểm thử contract của module

Với từng module, kiểm tra required inputs và default, type constraint và validation, output type/semantics, sensitive output, provider alias và module source/version.

### 13.2. Kiểm thử root composition

Root configuration cần được kiểm tra để xác nhận:

- Network output được truyền tới đúng consumer.
- Identity output được dùng cho đúng workload.
- Dependency graph không có vòng.
- Provider mapping đúng account/region.
- Environment variables và tfvars không bị trộn giữa các stack.
- Plan không tạo resource duplicate hoặc replacement ngoài ý muốn.
- Output ở root chỉ công bố giá trị cần thiết.

Có thể dùng `terraform validate`, `terraform test`, plan review và integration test theo môi trường. Không nên coi việc từng child module chạy riêng thành công là bằng chứng root composition đúng.

### 13.3. Kiểm thử migration

Khi refactor module address, test cần xác nhận plan nhận diện moved resource thay vì tạo mới. Dùng workspace thử nghiệm hoặc state fixture phù hợp, kiểm tra mapping cho resource đơn, count và for_each.

Sau migration, đối chiếu state address, provider ID và remote object. Không apply nếu plan vẫn đề xuất destroy/create ngoài dự kiến.

## 14. Quy trình thiết kế module composition

1. **Liệt kê capability:** network, identity, compute, database, observability và các phần liên quan.
2. **Xác định owner/lifecycle:** nhóm nào sở hữu, ai review và phần nào triển khai độc lập.
3. **Chọn module boundary:** gom resource theo trách nhiệm và contract.
4. **Thiết kế input/output:** chọn type, semantics, validation và output tối thiểu.
5. **Xây root composition:** gọi module chuyên trách ở cùng tầng khi có thể.
6. **Truyền dependency:** nối output producer với input consumer.
7. **Quản lý provider:** cấu hình ở root và truyền alias cần thiết.
8. **Chọn state boundary:** dựa trên lifecycle, quyền và blast radius, không dựa riêng vào module boundary.
9. **Pin module source:** dùng registry version hoặc Git ref ổn định.
10. **Kiểm tra graph:** tìm dependency vòng và depends_on dư thừa.
11. **Refactor có mapping:** dùng moved block cho address thay đổi.
12. **Review plan:** kiểm tra create/update/destroy/replace trước apply.
13. **Rollout theo stack:** triển khai theo dependency và owner.
14. **Theo dõi contract:** cập nhật release notes, consumer và version constraint.

## Checklist

- [ ] Root module thể hiện rõ các capability chính của stack.
- [ ] Module boundary dựa trên trách nhiệm, lifecycle và contract.
- [ ] Không có wrapper chỉ chuyển tiếp dữ liệu mà không thêm giá trị.
- [ ] Không chia module quá nhỏ chỉ để bọc một resource.
- [ ] Input/output có tên, type, description và validation rõ.
- [ ] Consumer nhận dữ liệu qua output/input thay vì biến ngầm hoặc file tạm.
- [ ] Dependency graph được thể hiện bằng expression khi có thể.
- [ ] `depends_on` chỉ dùng cho dependency không thể biểu diễn bằng dữ liệu.
- [ ] Không có dependency vòng giữa module.
- [ ] Provider configuration thuộc root và alias được truyền rõ.
- [ ] Module source/version được pin và review.
- [ ] Module boundary được đánh giá riêng với state boundary.
- [ ] Remote state chỉ được dùng khi quyền truy cập phù hợp.
- [ ] Refactor address có moved block hoặc migration plan tương ứng.
- [ ] Plan không có destroy/recreate ngoài dự kiến.
- [ ] Đã kiểm thử từng module và root composition.
- [ ] Có owner và quy trình phát hành khi contract thay đổi.

## Tài liệu tham khảo

- [Terraform: Module Composition](https://developer.hashicorp.com/terraform/language/modules/develop/composition)
- [Terraform: Module Structure](https://developer.hashicorp.com/terraform/language/modules/develop/structure)
- [Terraform: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform: Module Sources](https://developer.hashicorp.com/terraform/language/modules/sources)
- [Terraform: Module Requirements](https://developer.hashicorp.com/terraform/language/modules/develop/providers)
- [Terraform: Providers Within Modules](https://developer.hashicorp.com/terraform/language/modules/develop/providers)
- [Terraform: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform: depends_on Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on)
- [Terraform: Refactoring Modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
- [Terraform: Testing](https://developer.hashicorp.com/terraform/language/tests)
