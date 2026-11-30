# Thiết kế đầu ra ổn định và giới hạn phụ thuộc vào chi tiết nội bộ

Module Terraform là một đơn vị cấu hình có giao diện đầu vào và đầu ra. Module gọi chỉ nên cần biết những giá trị phục vụ công việc của nó, chẳng hạn network ID, subnet IDs, endpoint hoặc identity ARN. Khi module xuất toàn bộ đối tượng resource hoặc để consumer dựa vào cấu trúc nội bộ, một thay đổi triển khai nhỏ có thể buộc nhiều module khác sửa theo.

Thiết kế đầu ra ổn định giúp module thay đổi cách triển khai bên trong mà không làm vỡ consumer. Giao diện tốt đặt tên theo ý nghĩa nghiệp vụ, có kiểu dữ liệu rõ ràng, chỉ xuất thông tin cần thiết và giữ dependency graph đi theo luồng dữ liệu thực tế. Đây là nền tảng để tái sử dụng module, nâng cấp phiên bản và tổ chức nhiều stack Terraform mà không tạo liên kết chặt giữa các chi tiết triển khai.

Sau bài học này, người học có thể:

- Xác định input/output là hợp đồng công khai của một module Terraform.
- Thiết kế output có tên, kiểu và ý nghĩa ổn định theo nhu cầu của consumer.
- Giới hạn dữ liệu xuất ra, tránh để module khác phụ thuộc vào resource object hoặc thuộc tính nội bộ.
- Tổ chức input thành kiểu dữ liệu rõ ràng và xác thực hợp đồng bằng validation.
- Hiểu cách tham chiếu module output tạo dependency trong Terraform graph.
- Đánh giá thay đổi output theo mức độ tương thích và chiến lược versioning.
- Refactor resource nội bộ mà vẫn giữ giao diện module và state mapping có kiểm soát.
- Kiểm thử giao diện module bằng ví dụ consumer và các kiểm tra Terraform phù hợp.

## 1. Module có giao diện công khai

Một module Terraform có thể chứa nhiều resource, data source, local value và module con. Consumer sử dụng module qua các input variables và outputs được khai báo. Các file, tên resource và cách bố trí nội bộ thuộc quyền triển khai của module, trừ khi module chủ động đưa một phần thông tin đó ra thành output.

Ví dụ root module gọi module mạng:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.40.0.0/16"
}

module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

Module application chỉ cần network ID và danh sách subnet ID. Nó không cần biết module network dùng resource tên `aws_vpc.this`, `aws_subnet.private` hay một module con nào để tạo chúng.

```mermaid
flowchart LR
    subgraph NetworkModule[Module network]
        VPC[aws_vpc.this]
        SUB[aws_subnet.private]
        O1[output network_id]
        O2[output private_subnet_ids]
        VPC --> O1
        VPC --> SUB
        SUB --> O2
    end
    O1 --> I1[Input network_id]
    O2 --> I2[Input subnet_ids]
    subgraph AppModule[Module application]
        I1 --> SG[Security group]
        I2 --> EC2[Application instances]
        SG --> EC2
    end
```

Giao diện công khai đóng vai trò ranh giới giữa hai module. Consumer phụ thuộc vào ý nghĩa của output; module sở hữu quyền thay đổi cách tạo resource bên trong miễn là vẫn đáp ứng hợp đồng đó.

## 2. Thiết kế output theo ý nghĩa, không theo cấu trúc nội bộ

Tên output nên mô tả giá trị mà consumer cần, chẳng hạn:

- `network_id`: định danh mạng mà workload cần tham gia.
- `private_subnet_ids`: các subnet riêng tư theo khóa ổn định.
- `service_endpoint`: địa chỉ kết nối tới dịch vụ.
- `service_identity_arn`: định danh role hoặc identity dành cho workload.
- `database_connection_secret_arn`: định danh secret trong secret manager, không phải mật khẩu thô.

Các tên này diễn tả hợp đồng và mục đích sử dụng. Chúng không yêu cầu consumer biết resource bên trong có tên gì hoặc module dùng bao nhiêu resource.

### Ví dụ output ổn định

Trong `modules/network/outputs.tf`:

```hcl
output "network_id" {
  description = "ID của mạng mà workload có thể sử dụng"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Subnet riêng tư, ánh xạ theo khóa logic ổn định"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

Consumer chỉ sử dụng các giá trị cần thiết:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

Nếu module network thay resource `aws_vpc.this` bằng một cách triển khai khác nhưng vẫn xuất cùng network ID, consumer không cần sửa. Tương tự, subnet có thể được tạo bằng resource khác hoặc được cung cấp từ một nguồn đã tồn tại, miễn là module vẫn đáp ứng ý nghĩa của output.

### Tránh xuất toàn bộ resource object

Một output như sau có thể tạo giao diện quá rộng:

```hcl
# Ví dụ không nên dùng làm giao diện mặc định
output "vpc" {
  value = aws_vpc.this
}
```

Consumer có thể bắt đầu tham chiếu nhiều thuộc tính provider-specific:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.vpc.id
  dns_support = module.network.vpc.enable_dns_support
  owner_id    = module.network.vpc.owner_id
}
```

Khi consumer dựa vào nhiều thuộc tính của object, module network khó thay đổi provider, resource type hoặc cách cấu hình mà không ảnh hưởng consumer. Một thuộc tính có thể bị loại bỏ, đổi kiểu hoặc có ý nghĩa khác khi provider nâng cấp.

Hãy xuất các thuộc tính có chủ đích:

```hcl
output "network_id" {
  value = aws_vpc.this.id
}

output "network_owner_id" {
  value = aws_vpc.this.owner_id
}
```

Chỉ thêm `network_owner_id` nếu consumer thực sự cần nó. Không tạo output cho mọi thuộc tính chỉ vì provider có cung cấp.

## 3. Chọn kiểu dữ liệu đầu ra phù hợp

Kiểu output ảnh hưởng đến cách consumer sử dụng module. Giá trị đơn giản như `string`, `number` hoặc `bool` phù hợp khi module chỉ cần công bố một thuộc tính. Collection hoặc object phù hợp khi các giá trị có quan hệ và cần được truyền cùng nhau.

| Dạng output | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Scalar | `network_id = "vpc-..."` | Một định danh hoặc giá trị đơn. |
| List | `private_subnet_ids = ["subnet-a", "subnet-b"]` | Danh sách có thứ tự và consumer không cần tên logic cho từng phần tử. |
| Map | `{ app_a = "subnet-a", app_b = "subnet-b" }` | Consumer cần khóa ổn định để chọn phần tử. |
| Object | `{ id = "...", private_subnet_ids = {...} }` | Một nhóm dữ liệu có quan hệ tạo thành hợp đồng chung. |

### Map với khóa logic ổn định

Khi tạo resource bằng `for_each`, nên dùng khóa có ý nghĩa như `app_a`, `app_b` hoặc `private_data`. Output map giữ các khóa đó để consumer không phụ thuộc vào vị trí phần tử.

```hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

output "private_subnet_ids" {
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

Consumer có thể chọn subnet theo khóa:

```hcl
subnet_id = module.network.private_subnet_ids["app_a"]
```

Khóa map trở thành một phần hợp đồng công khai. Nếu đổi `app_a` thành `application_a`, consumer đang tham chiếu khóa cũ có thể lỗi. Hãy chọn khóa theo vai trò ổn định, không dùng tên resource nội bộ hoặc chỉ số có thể thay đổi ngoài ý muốn.

### Object để nhóm dữ liệu liên quan

Khi consumer cần nhiều giá trị cùng mô tả một capability, có thể xuất object:

```hcl
output "network_contract" {
  description = "Thông tin mạng cần thiết cho workload"
  value = {
    id = aws_vpc.this.id
    private_subnet_ids = {
      for key, subnet in aws_subnet.private : key => subnet.id
    }
  }
}
```

Module application khai báo input có kiểu dữ liệu tương ứng:

```hcl
variable "network" {
  description = "Mạng và subnet dành cho workload"
  type = object({
    id                 = string
    private_subnet_ids = map(string)
  })
}
```

Root module truyền contract:

```hcl
module "application" {
  source = "./modules/application"

  network = module.network.network_contract
}
```

Object gom các giá trị liên quan và giúp input của consumer thể hiện rõ cấu trúc cần thiết. Không nên gom mọi output không liên quan vào một object lớn; object cũng là hợp đồng công khai và cần được giữ ổn định.

## 4. Thiết kế input để giới hạn phụ thuộc ngược

Một module không nên yêu cầu consumer cung cấp toàn bộ object resource mà module khác xuất ra nếu chỉ cần vài thuộc tính. Input nên mô tả chính xác dữ liệu module cần để thực hiện trách nhiệm của nó.

Ví dụ module application cần network ID và subnet IDs:

```hcl
variable "network_id" {
  description = "ID mạng mà ứng dụng sẽ sử dụng"
  type        = string
}

variable "subnet_ids" {
  description = "Các subnet được phép triển khai workload"
  type        = map(string)
}
```

Không nên yêu cầu một object provider-specific như `aws_vpc` chỉ để truy cập `.id`, `.owner_id` và `.enable_dns_support`. Input kiểu `string` hoặc object nhỏ giúp module có thể được sử dụng với nhiều nguồn mạng khác nhau.

### Dùng validation cho hợp đồng đầu vào

Validation giúp phát hiện dữ liệu không hợp lệ gần nơi khai báo module:

```hcl
variable "subnet_ids" {
  description = "Map subnet ID theo khóa logic"
  type        = map(string)

  validation {
    condition     = length(var.subnet_ids) > 0
    error_message = "Phải cung cấp ít nhất một subnet ID."
  }
}
```

Nếu module cần các khóa cụ thể, có thể xác thực tập khóa đầu vào:

```hcl
variable "subnet_ids" {
  type = map(string)

  validation {
    condition = alltrue([
      contains(keys(var.subnet_ids), "app_a"),
      contains(keys(var.subnet_ids), "app_b")
    ])
    error_message = "Cần có subnet cho app_a và app_b."
  }
}
```

Validation nên kiểm tra điều kiện thuộc hợp đồng module, không lặp lại toàn bộ quy tắc của provider. Nếu provider là nơi có thẩm quyền xác nhận một ID thực sự tồn tại, để provider/API thực hiện kiểm tra đó.

## 5. Giới hạn dependency vào những giá trị consumer thực sự dùng

Khi consumer tham chiếu output của module, Terraform suy ra dependency qua biểu thức. Ví dụ:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

Các giá trị này tạo dependency từ module application đến module network. Terraform biết application cần output của network và sắp xếp thao tác phù hợp.

Không cần thêm dependency tường minh chỉ để lặp lại quan hệ dữ liệu:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids

  # Thường dư thừa vì các input đã tham chiếu output của network
  depends_on = [module.network]
}
```

Dependency dư thừa ở phạm vi module có thể khiến Terraform phải chờ các thao tác rộng hơn cần thiết, trì hoãn data source hoặc làm nhiều giá trị trở thành unknown trong plan. Hãy dùng tham chiếu dữ liệu để thể hiện quan hệ thực sự.

### Khi nào cần dependency tường minh?

Chỉ dùng `depends_on` khi có quan hệ thứ tự thật sự nhưng không thể biểu diễn bằng dữ liệu. Ví dụ module ứng dụng phải chờ một baseline IAM hoàn tất dù không nhận output nào từ module đó:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.identity_baseline]
}
```

Quan hệ ẩn cần có lý do vận hành rõ ràng và nên được ghi chú. Nếu dependency chỉ phục vụ một resource hoặc data source, hãy giới hạn phạm vi ở đúng đối tượng thay vì khóa cả module.

### Output không nên tạo dependency rộng ngoài ý muốn

Output có thể có `depends_on` khi giá trị công bố cần chờ một thao tác không được biểu diễn bằng dữ liệu. Tuy nhiên, việc thêm dependency vào output ảnh hưởng đến consumer sử dụng output đó. Chỉ dùng khi điều kiện readiness là một phần hợp đồng công khai.

```hcl
output "service_role_name" {
  description = "Tên role đã được gắn policy truy cập cấu hình"
  value       = aws_iam_role.application.name

  depends_on = [aws_iam_role_policy_attachment.read_config]
}
```

Output trên có ý nghĩa mạnh hơn “role đã được tạo”: nó cam kết policy attachment liên quan đã hoàn tất theo thứ tự Terraform. Nếu module chỉ cần xuất role name và consumer không cần chờ policy, không thêm dependency này.

## 6. Giữ consumer không phụ thuộc vào tên resource nội bộ

Tên resource như `aws_vpc.this` hoặc `aws_subnet.private` là chi tiết triển khai bên trong module. Consumer không nên phải biết tên đó. Khi consumer chỉ sử dụng `module.network.network_id`, module network có thể đổi tên resource mà không đổi giao diện công khai.

Ví dụ refactor nội bộ:

```hcl
# Trước refactor
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

# Sau refactor
resource "aws_vpc" "primary" {
  cidr_block = var.vpc_cidr
}

moved {
  from = aws_vpc.this
  to   = aws_vpc.primary
}

output "network_id" {
  value = aws_vpc.primary.id
}
```

`moved` block khai báo việc đổi địa chỉ state từ `aws_vpc.this` sang `aws_vpc.primary`, giúp Terraform nhận biết cùng một resource được đổi địa chỉ thay vì mặc định hủy và tạo lại. Cần xác minh việc di chuyển phù hợp với resource type và phiên bản Terraform, đồng thời review plan sau refactor.

Consumer vẫn tham chiếu `module.network.network_id`; không cần thay đổi theo tên resource mới. Nếu thay đổi làm khác loại resource hoặc thay đổi remote object, cần quy trình migration riêng; `moved` không biến mọi thay đổi triển khai thành một lần đổi tên an toàn.

### Không biến output thành bản sao của cấu trúc state

State là dữ liệu nội bộ phục vụ Terraform quản lý resource. Không nên xuất nguyên state hoặc một object lớn chứa mọi resource chỉ để consumer tự chọn thuộc tính. Cách đó khiến consumer phụ thuộc vào schema provider, địa chỉ resource và các chi tiết có thể thay đổi.

Nếu một stack khác cần dữ liệu, hãy công bố output tối thiểu ở root module hoặc dùng data source phù hợp. Khi dùng `terraform_remote_state`, cần nhớ quyền đọc output thông qua backend thường đồng nghĩa với quyền đọc snapshot state tương ứng; không dùng nó như cơ chế chia sẻ dữ liệu công khai cho bên không được phép đọc state.

## 7. Giữ ý nghĩa output ổn định qua các lần nâng cấp

Một output là hợp đồng công khai. Khi module được sử dụng bởi nhiều stack, thay đổi output có thể ảnh hưởng đến nhiều consumer dù resource nội bộ không thay đổi.

Các thay đổi thường gặp:

| Thay đổi output | Mức độ tương thích thường gặp | Hướng xử lý |
| --- | --- | --- |
| Thêm output mới | Tương thích nếu không làm thay đổi output cũ. | Có thể phát hành trong minor version theo quy ước module. |
| Thêm phần tử vào object output | Có thể tương thích với consumer chỉ đọc trường cũ, nhưng cần xem kiểu và cách sử dụng. | Kiểm tra consumer và tài liệu trước khi phát hành. |
| Đổi tên output | Breaking change với consumer đang tham chiếu tên cũ. | Giữ output cũ trong giai đoạn deprecation và thêm output mới. |
| Xóa output | Breaking change. | Thông báo trước, chuyển consumer và chỉ xóa ở major version. |
| Đổi kiểu `string` thành `object` | Thường là breaking change. | Thêm output mới hoặc phát hành major version. |
| Giữ kiểu nhưng đổi ý nghĩa | Có thể gây lỗi logic khó phát hiện. | Không thay đổi ngữ nghĩa âm thầm; định nghĩa contract mới. |
| Đổi thứ tự phần tử list | Có thể làm consumer chọn nhầm phần tử. | Dùng map với khóa logic nếu thứ tự không mang ý nghĩa. |

### Thêm output mới thay vì đổi output đang dùng

Giả sử module cũ có:

```hcl
output "subnet_ids" {
  value = [for subnet in aws_subnet.private : subnet.id]
}
```

Nhóm muốn chuyển sang map để consumer chọn subnet theo khóa. Có thể thêm output mới:

```hcl
output "private_subnet_ids" {
  description = "Subnet ID theo khóa logic"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

Giữ `subnet_ids` trong giai đoạn chuyển đổi, cập nhật consumer sang `private_subnet_ids`, kiểm tra tất cả nơi sử dụng rồi mới lên kế hoạch loại bỏ output cũ ở phiên bản major tiếp theo. Không đổi kiểu output cũ tại chỗ khi consumer chưa được chuyển.

### Versioning module

Với module Registry hoặc kho Git, dùng version/tag rõ ràng và ghi release note về thay đổi giao diện. Consumer nên đặt version constraint có chủ đích thay vì luôn theo nhánh thay đổi liên tục.

Ví dụ:

```hcl
module "network" {
  source  = "app.terraform.io/company/network/aws"
  version = "~> 2.4"

  vpc_cidr = var.vpc_cidr
}
```

Constraint trên giới hạn việc nâng cấp trong dải minor/patch phù hợp với quy tắc semantic versioning của module được phát hành. Cần review release note và plan khi nâng cấp; version constraint không thay thế kiểm thử tương thích.

## 8. Output nhạy cảm và dữ liệu tối thiểu

Module chỉ nên xuất secret khi consumer thực sự cần giá trị đó. Trong nhiều trường hợp, output định danh secret trong secret manager tốt hơn output mật khẩu thô.

Ví dụ:

```hcl
output "database_secret_arn" {
  description = "ARN của secret chứa thông tin kết nối database"
  value       = aws_secretsmanager_secret.database.arn
}
```

Consumer dùng ARN để cấp quyền đọc secret hoặc cấu hình ứng dụng lấy secret khi runtime. Module không cần xuất password trực tiếp.

Nếu bắt buộc xuất một giá trị nhạy cảm:

```hcl
output "bootstrap_token" {
  description = "Token bootstrap tạm thời"
  value       = var.bootstrap_token
  sensitive   = true
}
```

`sensitive = true` giúp Terraform che giá trị trong các đầu ra hỗ trợ; nó không loại bỏ giá trị khỏi state hoặc saved plan. Cần bảo vệ backend, plan artifact và quyền đọc output. Chỉ xuất dữ liệu consumer cần và ưu tiên cơ chế secret manager hoặc ephemeral/write-only khi phù hợp với phiên bản Terraform và provider.

## 9. Tránh phụ thuộc vào output không ổn định

Một output có thể hợp lệ về cú pháp nhưng không ổn định về ý nghĩa. Ví dụ:

- Output `first_subnet_id` được tính bằng `values(aws_subnet.private)[0].id` trong khi thứ tự map không phải hợp đồng mà consumer nên dựa vào.
- Output trả về tên resource được ghép từ `count.index`, khiến việc đổi số lượng hoặc thứ tự làm thay đổi ý nghĩa.
- Output công bố ARN của resource nội bộ mà consumer chỉ cần một capability như “role cho ứng dụng”.
- Output chứa danh sách tất cả resource con, buộc consumer phải tự chọn phần tử theo quy tắc triển khai.

Ưu tiên map với khóa ổn định, output có ý nghĩa rõ và dữ liệu tối thiểu. Nếu consumer cần chọn một capability, hãy xuất đúng capability đó thay vì bắt consumer tái hiện logic nội bộ.

### Không để consumer tự suy luận từ tên

Không nên yêu cầu consumer tự dựng ARN, URL hoặc tên resource từ prefix, account ID và region nếu module sở hữu resource có thể xuất giá trị chính xác. Tự ghép chuỗi ở consumer có thể làm lộ cấu trúc nội bộ và sai khi provider thay đổi quy tắc định danh.

Thay vào đó, xuất giá trị cần thiết:

```hcl
output "service_endpoint" {
  description = "Endpoint kết nối tới service"
  value       = aws_lb.application.dns_name
}
```

Consumer sử dụng endpoint như một giá trị hợp đồng, không cần biết load balancer có tên resource nào hoặc cách provider tạo DNS name.

## 10. Kiểm thử hợp đồng module

Một module nên có ví dụ consumer thể hiện cách sử dụng output và input được hỗ trợ. Khi refactor nội bộ, chạy các kiểm tra để bảo đảm giao diện công khai không bị thay đổi ngoài ý muốn.

### Kiểm tra cấu hình và kiểu dữ liệu

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

`init -backend=false` phù hợp cho kiểm tra cấu hình không cần kết nối backend state; provider và module vẫn cần được khởi tạo theo yêu cầu. Trong pipeline thực tế, dùng quy trình init phù hợp với lock file và nguồn module của dự án.

### Dùng module consumer fixture

Tạo một root module nhỏ gọi module được kiểm tra:

```hcl
module "network_under_test" {
  source = "../modules/network"

  vpc_cidr = "10.60.0.0/16"
}

output "consumer_network_id" {
  value = module.network_under_test.network_id
}

output "consumer_private_subnets" {
  value = module.network_under_test.private_subnet_ids
}
```

Fixture giúp phát hiện việc đổi tên hoặc xóa output mà consumer đang sử dụng. Có thể kết hợp `terraform test` (Terraform 1.6 trở lên) để kiểm thử module và mock provider nếu phù hợp, nhưng test cần xác nhận hành vi contract chứ không chỉ lặp lại chính biểu thức output.

### Kiểm tra tương thích khi nâng cấp

Với module được nhiều stack sử dụng, nên có danh sách consumer hoặc ví dụ đại diện. Khi thay đổi output:

1. Tìm các consumer đang sử dụng output cũ.
2. Xác định thay đổi là additive hay breaking.
3. Thêm output mới nếu cần chuyển đổi dần.
4. Chạy validate/test cho module và fixture consumer.
5. Tạo plan cho các consumer đại diện.
6. Ghi release note và hướng dẫn migration.

Không thể chỉ kiểm tra module nội bộ rồi kết luận mọi consumer đều tương thích. Hợp đồng chỉ thực sự ổn định khi được kiểm tra từ góc nhìn người sử dụng module.

## 11. Ví dụ tổng hợp: module mạng có thể thay đổi implementation

Giả sử nhóm có module network cung cấp VPC và private subnets. Consumer chỉ cần network ID và subnet IDs.

**modules/network/main.tf**

```hcl
variable "vpc_cidr" {
  description = "CIDR block của mạng"
  type        = string
}

variable "private_subnets" {
  description = "Subnet riêng tư theo khóa logic"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
  default = {}
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}
```

**modules/network/outputs.tf**

```hcl
output "network_id" {
  description = "ID mạng dành cho các workload"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Subnet ID theo khóa logic"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

**modules/application/variables.tf**

```hcl
variable "network_id" {
  type = string
}

variable "subnet_ids" {
  type = map(string)
}
```

**root/main.tf**

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.60.0.0/16"

  private_subnets = {
    app_a = {
      cidr_block        = "10.60.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    app_b = {
      cidr_block        = "10.60.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }
}

module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

Nếu module network đổi tên resource `aws_vpc.this` thành `aws_vpc.primary`, chỉ cần cập nhật output bên trong module và khai báo `moved` block phù hợp cho state. Root module và application module tiếp tục sử dụng `network_id` cùng `private_subnet_ids` như trước.

Nếu nhóm thay implementation bằng một VPC có sẵn được truy vấn qua data source, module vẫn có thể giữ output `network_id` và `private_subnet_ids`. Consumer không cần biết nguồn ID là resource do module tạo hay data source đọc được. Module cần xác minh các điều kiện đầu vào và quyền truy cập tương ứng.

## 12. Lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Consumer đọc toàn bộ resource object | Output công bố schema provider quá rộng. | Xuất các thuộc tính cần thiết với tên có ý nghĩa. |
| Đổi tên resource nội bộ làm consumer phải sửa | Consumer phụ thuộc vào chi tiết triển khai hoặc module không có output ổn định. | Tạo output contract và dùng state migration khi refactor địa chỉ. |
| Output list thay đổi thứ tự | Consumer dựa vào index thay vì khóa logic. | Dùng map với key ổn định. |
| Xóa output làm nhiều stack lỗi | Output đã là API công khai nhưng bị loại bỏ đột ngột. | Deprecate, thêm output mới, chuyển consumer và phát hành breaking change có kiểm soát. |
| Output đổi kiểu nhưng không có migration | Thay đổi contract không tương thích. | Thêm output mới hoặc major version. |
| Output có tên đúng nhưng ý nghĩa đổi | Semantic contract không được ghi rõ. | Giữ ý nghĩa cũ hoặc công bố contract mới. |
| Module có nhiều `depends_on` ở root | Quan hệ dữ liệu chưa được thể hiện qua input/output hoặc dependency quá rộng. | Truyền dữ liệu cần thiết và chỉ giữ dependency ẩn có lý do. |
| Consumer tự dựng ARN/endpoint | Module không xuất capability cần thiết. | Xuất giá trị đã được module xác định. |
| Output chứa secret thô | Giao diện xuất nhiều dữ liệu hơn consumer cần. | Ưu tiên secret ARN/reference; nếu cần giá trị nhạy cảm thì đánh dấu sensitive và bảo vệ state/plan. |
| Refactor làm resource bị destroy/create | State address thay đổi nhưng không có migration phù hợp. | Dùng `moved` block hoặc quy trình state migration đã review. |

## 13. Quy trình thiết kế và nâng cấp module

1. **Xác định consumer:** module sẽ được gọi bởi ai và cần cung cấp capability nào?
2. **Liệt kê input tối thiểu:** chỉ nhận dữ liệu cần thiết để thực hiện trách nhiệm của module.
3. **Thiết kế output có ngữ nghĩa:** tên theo mục đích, kiểu rõ ràng và giá trị ổn định.
4. **Ẩn implementation:** không xuất toàn bộ resource object, local hoặc cấu trúc state nếu consumer không cần.
5. **Xác định dependency:** dùng tham chiếu output/input để Terraform suy ra quan hệ dữ liệu.
6. **Giới hạn dependency ẩn:** chỉ dùng `depends_on` khi có yêu cầu thứ tự không thể biểu diễn bằng dữ liệu.
7. **Phân loại dữ liệu:** đánh dấu sensitive, tránh xuất secret và bảo vệ state/plan.
8. **Định nghĩa tương thích:** xác định thay đổi nào additive, deprecation hoặc breaking.
9. **Kiểm thử consumer:** dùng fixture, test và plan cho các trường hợp đại diện.
10. **Migration state:** nếu refactor resource address, chuẩn bị `moved` block hoặc quy trình migration phù hợp.
11. **Phát hành có tài liệu:** ghi version, release note, ví dụ và hướng dẫn chuyển đổi.
12. **Theo dõi consumer:** kiểm tra việc nâng cấp và loại bỏ output cũ theo lộ trình đã công bố.

## 14. Checklist review giao diện module

**Input**

- Input có mô tả rõ dữ liệu module cần không?
- Kiểu dữ liệu có đơn giản và ổn định không?
- Có validation cho các điều kiện thuộc hợp đồng không?
- Consumer có phải truyền cả resource object chỉ để lấy một thuộc tính không?

**Output**

- Tên output có mô tả ý nghĩa công khai không?
- Output chỉ chứa dữ liệu consumer thực sự cần không?
- Có tránh xuất toàn bộ resource object hoặc state không?
- Map có khóa logic ổn định khi consumer cần định danh phần tử không?
- Secret có được hạn chế xuất và đánh dấu sensitive khi cần không?

**Dependency**

- Consumer có nhận giá trị qua output/input rõ ràng không?
- Có `depends_on` dư thừa ở phạm vi module không?
- Dependency ẩn có lý do nghiệp vụ và phạm vi nhỏ không?
- Output có bị trì hoãn rộng hơn mức cần thiết không?

**Tương thích và refactor**

- Thay đổi output có làm vỡ consumer hiện tại không?
- Có thể thêm output mới trước khi loại output cũ không?
- Version và release note có phản ánh mức độ breaking không?
- Refactor resource address có `moved` block hoặc kế hoạch migration phù hợp không?
- Fixture consumer và plan đại diện đã được kiểm tra chưa?

## Kết luận

Đầu ra ổn định là hợp đồng công khai giúp module Terraform thay đổi implementation mà không buộc consumer thay đổi theo. Hãy xuất các giá trị có ý nghĩa, kiểu dữ liệu rõ và phạm vi tối thiểu; giữ tên resource, cấu trúc state và thuộc tính provider-specific bên trong module. Tham chiếu output/input thể hiện dependency cần thiết cho Terraform, còn `depends_on` chỉ dành cho quan hệ thứ tự ẩn. Khi nâng cấp, cần đánh giá tương thích, versioning, state migration và kiểm thử từ góc nhìn consumer để giữ module dễ tái sử dụng và an toàn khi refactor.
