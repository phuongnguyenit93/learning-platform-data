# Xác định khi nào cần tách child module và khi nào giữ cấu hình trực tiếp

## Root module và child module giải quyết hai nhu cầu khác nhau

Terraform module là một tập hợp các tệp `.tf` trong cùng một thư mục. Thư mục mà người vận hành chạy `terraform plan` hoặc `terraform apply` là **root module**. Khi root module gọi một module khác bằng khối `module`, module được gọi là **child module**.

Mọi cấu hình Terraform đều thuộc về một module. Vì vậy, viết resource trực tiếp trong root module không phải là cách làm tạm thời hay kém chuẩn; đó là cách tự nhiên để mô tả hạ tầng của một root configuration. Tách child module là quyết định tổ chức một phần cấu hình thành một đơn vị có giao diện đầu vào và đầu ra riêng, có thể được gọi lại hoặc quản lý như một thành phần logic.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, chọn đúng ranh giới module giúp cấu hình dễ đọc, dễ tái sử dụng và dễ thay đổi. Tuy nhiên, mỗi child module cũng tạo thêm một giao diện cần thiết kế, kiểm thử và duy trì. Cần cân nhắc tính gắn kết, mức độ lặp lại, vòng đời, độ phức tạp và nhu cầu tái sử dụng trước khi tách.

## Giữ cấu hình trực tiếp trong root module khi nào?

Giữ resource trong root module thường phù hợp khi hạ tầng nhỏ, các thành phần đơn giản và chỉ phục vụ một cấu hình cụ thể. Root module trực tiếp giúp người đọc nhìn thấy toàn bộ resource và quan hệ phụ thuộc trong cùng một phạm vi mà không phải lần theo nhiều lớp module.

Ví dụ một môi trường thử nghiệm chỉ cần một VPC và một subnet:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_vpc" "main" {
  cidr_block = "10.210.0.0/16"

  tags = {
    Name = "sandbox-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.210.1.0/24"

  tags = {
    Name = "sandbox-application"
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

Ở ví dụ này, hai resource có quan hệ trực tiếp và cấu hình chỉ phục vụ một sandbox. Đưa chúng vào child module có thể khiến người đọc phải mở thêm thư mục, khai báo biến, truyền provider và công bố output mà chưa mang lại lợi ích đáng kể.

Root module trực tiếp thường là lựa chọn hợp lý khi:

- Hạ tầng có ít resource và quan hệ giữa chúng dễ hiểu.
- Các resource chỉ phục vụ một ứng dụng hoặc một môi trường cụ thể.
- Chưa có mẫu cấu hình lặp lại cần chuẩn hóa.
- Các thành phần thay đổi cùng nhau và không có ranh giới vòng đời hoặc quyền sở hữu riêng.
- Việc tạo một module API sẽ đòi hỏi nhiều biến và output hơn chính phần cấu hình cần đóng gói.

Không cần đặt mục tiêu mọi root module phải thật ngắn. Một root module có vài chục resource vẫn có thể dễ bảo trì nếu các resource tạo thành một cấu hình thống nhất, tên gọi rõ ràng và các tệp được sắp xếp hợp lý.

## Khi nào nên tách child module?

Child module phù hợp khi một nhóm resource tạo thành một năng lực hạ tầng có ý nghĩa, có đầu vào và đầu ra rõ ràng, hoặc cần được dùng lại ở nhiều nơi. Một module tốt giúp người gọi mô tả điều họ cần, trong khi chi tiết triển khai được giữ bên trong module.

Các dấu hiệu thường ủng hộ việc tách module:

### Có một nhóm resource gắn kết về chức năng

Ví dụ, một network có thể gồm VPC, subnet, route table, route, gateway và association. Các resource này cùng phục vụ một mục tiêu và thường cần được cấu hình, kiểm thử, thay đổi như một thành phần.

### Một mẫu cấu hình được dùng ở nhiều nơi

Nếu nhiều môi trường hoặc ứng dụng cần cùng một cách tạo network, security baseline, logging hoặc IAM role, module giúp chuẩn hóa hành vi và giảm việc sao chép HCL. Người gọi chỉ truyền các khác biệt cần thiết như CIDR, tên hoặc danh sách subnet.

### Có giao diện đầu vào và đầu ra ổn định

Module có thể nhận các giá trị qua input variables và công bố kết quả qua outputs. Ví dụ, network module nhận CIDR và cấu hình subnet rồi trả về VPC ID, subnet IDs. Module gọi không cần biết cách từng resource được khai báo bên trong.

### Có ranh giới trách nhiệm hoặc vòng đời dễ nhận biết

Một nhóm có thể sở hữu network nền, nhóm khác triển khai workload. Module giúp phân định trách nhiệm trong mã nguồn và review thay đổi. Tuy nhiên, child module vẫn thuộc cùng root configuration và state; nó không tự tạo ranh giới bảo mật, quyền truy cập hoặc vòng đời apply độc lập.

### Cần đóng gói quy tắc và mặc định dùng chung

Module có thể áp dụng các quy ước như tag bắt buộc, mã hóa mặc định, logging, cấu hình backup hoặc chính sách mạng. Điều này giúp người gọi không phải lặp lại từng chi tiết và giảm nguy cơ mỗi môi trường cấu hình khác nhau.

## Quyết định theo tính gắn kết, lặp lại và chi phí giao diện

Không nên tách module chỉ vì một tệp `main.tf` dài. Hãy xem xét các yếu tố cùng lúc:

| Tiêu chí | Nên giữ trong root module | Nên cân nhắc child module |
|---|---|---|
| Quy mô | Ít resource, dễ đọc trực tiếp | Nhiều resource tạo thành một năng lực rõ ràng |
| Tính lặp lại | Cấu hình chỉ xuất hiện một lần và ít khả năng dùng lại | Cùng một mẫu được triển khai ở nhiều môi trường hoặc hệ thống |
| Tính gắn kết | Resource thay đổi độc lập hoặc không có giao diện chung | Resource phụ thuộc và thay đổi cùng nhau để cung cấp một chức năng |
| Vòng đời | Cùng triển khai và hủy với toàn bộ root configuration | Có thể xác định một nhóm thành phần logic, dù vẫn cùng state nếu là child module |
| Giao diện | Truyền biến và output sẽ làm cấu hình phức tạp hơn | Có thể mô tả module bằng số lượng input/output nhỏ, rõ nghĩa |
| Quyền sở hữu | Một nhóm quản lý toàn bộ cấu hình | Có lợi ích rõ khi phân chia trách nhiệm phát triển và review |
| Khả năng kiểm thử | Kiểm tra trực tiếp trong root module là đủ | Cần kiểm thử module độc lập với nhiều bộ input hoặc môi trường |

Một module không bắt buộc phải được gọi từ nhiều nơi mới có giá trị. Một thành phần duy nhất nhưng có ranh giới chức năng rõ và giao diện ổn định vẫn có thể đáng tách. Ngược lại, việc lặp lại vài dòng HCL không tự động có nghĩa cần tạo module; nếu phần lặp quá nhỏ hoặc các trường hợp khác nhau quá nhiều, module có thể trở nên khó hiểu hơn mã trực tiếp.

## Ví dụ chuyển nhóm network thành child module

Giả sử một root module đang tạo VPC và nhiều subnet. Khi cấu hình được dùng cho nhiều môi trường, có thể đóng gói network thành child module.

### Cấu trúc thư mục

```text
terraform/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Các tệp `.tf` trong cùng thư mục thuộc cùng một module. `modules/network` là một module riêng vì nó là thư mục khác và được gọi từ root module.

### Khai báo giao diện của child module

Trong `modules/network/variables.tf`:

```hcl
variable "name" {
  description = "Tên logic của mạng."
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block của VPC."
  type        = string
}

variable "private_subnets" {
  description = "Map subnet riêng theo tên logic."
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
  default = {}
}
```

Trong `modules/network/main.tf`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = {
    Name = "${var.name}-${each.key}"
  }
}
```

Trong `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID của VPC được tạo."
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Map ID subnet riêng theo tên logic."
  value = {
    for name, subnet in aws_subnet.private : name => subnet.id
  }
}
```

Child module công bố một giao diện nhỏ: tên mạng, CIDR và map subnet là đầu vào; VPC ID và map subnet IDs là đầu ra. Người gọi không cần biết resource `aws_vpc` có tên cục bộ `this` hay subnet được tạo bằng `for_each`.

### Gọi child module từ root module

Trong `main.tf` của root module:

```hcl
provider "aws" {
  region = var.aws_region
}

module "production_network" {
  source = "./modules/network"

  name     = "production"
  vpc_cidr = "10.220.0.0/16"

  private_subnets = {
    app = {
      cidr_block        = "10.220.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    data = {
      cidr_block        = "10.220.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }
}

output "production_vpc_id" {
  value = module.production_network.vpc_id
}
```

Root module sở hữu provider configuration và truyền cấu hình AWS xuống child module theo cơ chế kế thừa mặc định. Nếu muốn ánh xạ tường minh, có thể thêm:

```hcl
module "production_network" {
  source = "./modules/network"

  providers = {
    aws = aws
  }

  name     = "production"
  vpc_cidr = "10.220.0.0/16"
}
```

Ví dụ ánh xạ provider ở trên chỉ minh họa phần `providers`; trong cấu hình hoàn chỉnh, giữ các đối số input của module như ví dụ trước. Credential được cung cấp cho provider ở root module qua profile, environment, role hoặc workload identity; không nhúng access key vào child module.

## Module có tạo state riêng không?

Child module không tạo backend hoặc state riêng. Resource bên trong child module vẫn được lưu trong state của root module đang gọi nó. Địa chỉ resource sẽ có thêm module path, ví dụ:

```text
module.production_network.aws_vpc.this
module.production_network.aws_subnet.private["app"]
module.production_network.aws_subnet.private["data"]
```

Điều này có một số hệ quả:

- `terraform plan` ở root module vẫn xem xét resource trong child module cùng các resource khác thuộc root configuration.
- `terraform apply` ở root module triển khai các thay đổi theo cùng dependency graph.
- State locking và backend thuộc root configuration, không được child module tạo riêng.
- Xóa module call hoặc bỏ một khóa `for_each` ở module có thể làm Terraform đề xuất xóa các resource bên trong module đó.
- Thay đổi địa chỉ khi chuyển resource từ root vào child module cần được xử lý để tránh Terraform hiểu nhầm là xóa resource cũ và tạo resource mới.

Nếu cần state, quyền truy cập, lịch apply hoặc vòng đời độc lập, đó có thể là dấu hiệu nên dùng một root configuration riêng thay vì chỉ child module. Ranh giới state phải được thiết kế có chủ đích và cần xác định cách truyền output giữa các cấu hình.

## Tách module không đồng nghĩa với chia nhỏ từng resource

Module nên đại diện cho một đơn vị chức năng có ý nghĩa, không phải lớp bọc cho mỗi resource. Ví dụ, một module `network` có thể quản lý VPC, subnet, route và gateway vì các thành phần phối hợp để cung cấp mạng. Tạo riêng module `vpc`, module `subnet`, module `route` chỉ để mỗi module có một resource thường làm tăng số lượng interface và liên kết cần duy trì.

Một module quá nhỏ có thể dẫn đến:

- Root module phải truyền nhiều ID và thuộc tính giữa các module.
- Người đọc phải lần qua nhiều thư mục để hiểu một luồng triển khai đơn giản.
- Thay đổi một chức năng cần sửa đồng thời nhiều module và cập nhật version hoặc source reference.
- Module API bị phình to vì phải chuyển tiếp các biến không mang ý nghĩa độc lập.

Một module quá lớn cũng có rủi ro: giao diện có quá nhiều tùy chọn, nhiều chức năng không liên quan và người gọi khó hiểu tác động của một biến. Hãy tìm ranh giới nơi các resource có tính gắn kết cao và đầu vào/đầu ra có thể mô tả ngắn gọn.

## Dấu hiệu đang over-abstract

Không nên tách module nếu kết quả là một lớp gián tiếp không giúp người dùng hiểu hoặc tái sử dụng cấu hình. Một số dấu hiệu:

- Module chỉ chứa một resource đơn giản và không có lý do tái sử dụng hay đóng gói quy tắc.
- Hầu hết input variables chỉ chuyển tiếp sang module con khác mà không thêm ý nghĩa.
- Module có nhiều cờ boolean để thay đổi hoàn toàn cấu trúc resource thay vì có một mục tiêu rõ ràng.
- Người gọi cần biết quá nhiều chi tiết nội bộ mới truyền được đúng đầu vào.
- Các module phụ thuộc vòng hoặc cần truyền output qua nhiều tầng không cần thiết.
- Việc thay đổi nhỏ trong một resource buộc phải phát hành lại nhiều module wrapper.

Một số trường hợp module một resource vẫn hợp lý, ví dụ resource có cấu hình phức tạp, tiêu chuẩn bảo mật bắt buộc, hoặc được sử dụng lặp lại ở nhiều hệ thống. Quyết định dựa trên giá trị của giao diện và quy tắc được đóng gói, không dựa trên số lượng resource.

## Thiết kế giao diện module để dễ dùng

Khi quyết định tách child module, hãy xem module như một API cấu hình:

### Chỉ công bố đầu vào cần thiết

Input variable nên thể hiện nhu cầu của người gọi, không buộc người gọi điều khiển mọi chi tiết triển khai. Ví dụ `vpc_cidr` và `private_subnets` mô tả mạng cần tạo; người gọi không cần truyền tên mọi resource nội bộ nếu tên đó không phải một phần hợp đồng.

### Chọn kiểu dữ liệu rõ ràng

Dùng `map(object(...))` hoặc `list(object(...))` khi cần mô tả collection có cấu trúc. Thêm `description`, `type`, `validation` và `default` khi phù hợp. Không đặt default cho một giá trị bắt buộc nếu việc thiếu giá trị cần được phát hiện sớm.

### Công bố output có ý nghĩa

Output nên cung cấp ID, endpoint hoặc cấu trúc mà module gọi thực sự cần. Không công bố toàn bộ thuộc tính resource chỉ vì có sẵn; điều đó làm người gọi phụ thuộc vào chi tiết provider và khó thay đổi implementation.

### Giữ trách nhiệm provider ở đúng nơi

Root module thường cấu hình provider và credential. Child module khai báo provider source/version requirement trong `required_providers`, sử dụng provider được truyền hoặc kế thừa, và tránh chứa thông tin xác thực. Nếu child module cần provider alias, khai báo `configuration_aliases` và ánh xạ từ module gọi.

### Giữ source và phiên bản có thể kiểm soát

Module cục bộ có thể dùng source path như `./modules/network`. Module từ registry hoặc Git cần chọn version hoặc revision phù hợp để thay đổi upstream không làm pipeline nhận mã mới ngoài dự kiến. Với module dùng chung giữa nhiều dự án, nên có quy trình review thay đổi giao diện và tương thích ngược.

## Di chuyển resource hiện có vào child module

Nếu resource đã được tạo và lưu trong state root module, sau đó bạn chuyển khối HCL vào child module, địa chỉ của resource thay đổi. Ví dụ:

```text
aws_vpc.main
```

trở thành:

```text
module.network.aws_vpc.this
```

Nếu không chỉ dẫn Terraform về việc đổi địa chỉ, plan có thể đề xuất destroy địa chỉ cũ và create địa chỉ mới. Với phiên bản Terraform hỗ trợ `moved` block, có thể khai báo việc di chuyển:

```hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.this
}
```

Sau đó chạy plan và xác nhận Terraform nhận diện đây là thao tác chuyển địa chỉ trong state, không phải tạo VPC mới. Với migration phức tạp hoặc các phiên bản/cấu trúc không phù hợp với `moved` block, có thể dùng `terraform state mv` theo quy trình có backup và review. Không chạy migration state chỉ dựa trên việc đổi vị trí tệp; hãy kiểm tra địa chỉ cũ và mới trong plan.

## Kiểm tra module trước khi tái sử dụng

Trước khi đưa một child module vào nhiều môi trường, cần kiểm tra:

1. Input variables có kiểu và mô tả rõ ràng không?
2. Output có đủ để module gọi tích hợp mà không lộ chi tiết không cần thiết không?
3. Provider requirements và provider aliases có được khai báo đúng không?
4. Có giá trị mặc định nào tạo tài nguyên nguy hiểm hoặc không phù hợp production không?
5. Resource có tên, tag, mã hóa, logging và chính sách bảo mật theo chuẩn cần thiết không?
6. `for_each`, `count` và khóa instance có ổn định không?
7. Module có phụ thuộc ngầm hoặc `depends_on` quá rộng không?
8. Khi input thay đổi hoặc module bị bỏ khỏi root, plan có hành động destroy/replace nào cần cảnh báo không?

Trong quy trình phát triển, có thể chạy `terraform fmt`, `terraform validate` và plan với các bộ input đại diện. Khi module được dùng lại từ registry hoặc Git, cần kiểm soát version và review thay đổi trước khi nâng cấp. Những kiểm tra này giúp giao diện module đáng tin cậy hơn khi được nhiều root configuration sử dụng.

## Quy trình ra quyết định

Khi gặp một nhóm resource mới, có thể đi theo các bước:

1. **Mô tả chức năng:** nhóm resource này cung cấp năng lực gì cho hệ thống?
2. **Kiểm tra tính gắn kết:** các resource có cùng thay đổi, phụ thuộc và được vận hành như một đơn vị không?
3. **Kiểm tra khả năng dùng lại:** mẫu này có xuất hiện ở nhiều môi trường hoặc dự án không, hoặc có quy tắc chuẩn cần đóng gói không?
4. **Xác định người dùng:** ai sẽ gọi module và họ cần truyền thông tin nào để sử dụng nó?
5. **Ước lượng giao diện:** có thể tạo một tập input/output nhỏ, rõ nghĩa không?
6. **Xác định vòng đời:** thành phần có cần state, quyền hoặc lịch triển khai riêng không? Nếu có, child module có thể chưa phải ranh giới phù hợp.
7. **So sánh chi phí:** lợi ích tái sử dụng, nhất quán và dễ review có lớn hơn chi phí interface, versioning và điều hướng không?
8. **Kiểm tra plan:** nếu di chuyển resource hiện có, xác nhận địa chỉ state và hành động create/destroy/replace trước khi apply.

Một quy tắc thực tế là bắt đầu với cấu hình trực tiếp khi cấu trúc còn đơn giản. Khi một nhóm resource hình thành năng lực rõ ràng, có nhiều nơi sử dụng hoặc cần giao diện ổn định, hãy tách thành child module. Sau khi tách, đánh giá module từ góc nhìn người gọi: họ có hiểu module làm gì và cần cung cấp gì mà không phải biết chi tiết nội bộ không?

## Những nhầm lẫn thường gặp

**Tách file là đã tạo module.** Các tệp `.tf` trong cùng thư mục vẫn thuộc cùng một module. Muốn có child module, cần thư mục riêng và khối `module` gọi thư mục đó.

**Child module có state riêng.** Child module dùng chung backend và state của root module. Muốn state/lifecycle độc lập, cần thiết kế root configuration riêng.

**Mọi resource lặp đều phải nằm trong module.** Có thể dùng `for_each` hoặc `count` trực tiếp trong root module. Chỉ tách module khi có lợi ích về chức năng, giao diện hoặc tái sử dụng.

**Module phải có nhiều resource mới hữu ích.** Một resource phức tạp hoặc có quy tắc dùng chung vẫn có thể đáng đóng gói. Giá trị nằm ở giao diện và trách nhiệm được mô tả rõ.

**Tạo module giúp tách quyền truy cập.** Child module không phải ranh giới bảo mật. Provider configuration, credential, backend và state vẫn do root configuration quản lý theo thiết kế.

**Di chuyển resource vào module không ảnh hưởng state.** Địa chỉ resource thay đổi khi thêm module path hoặc đổi tên nội bộ. Dùng `moved` block hoặc quy trình state migration phù hợp và review plan để tránh thay thế ngoài ý muốn.

## Kết luận

Giữ cấu hình trực tiếp trong root module khi hạ tầng còn nhỏ, chỉ phục vụ một phạm vi và các resource dễ hiểu cùng nhau. Tách child module khi một nhóm resource tạo thành năng lực gắn kết, có thể tái sử dụng, cần chuẩn hóa quy tắc hoặc có giao diện đầu vào/đầu ra ổn định. Đánh giá cả chi phí interface, versioning và độ phức tạp; tránh module wrapper quá nhỏ hoặc quá nhiều tầng. Child module vẫn dùng chung state, backend và quy trình plan/apply của root module. Khi chuyển resource hiện có vào module, xử lý thay đổi địa chỉ bằng `moved` block hoặc state migration có kiểm soát, rồi review plan trước khi apply.
