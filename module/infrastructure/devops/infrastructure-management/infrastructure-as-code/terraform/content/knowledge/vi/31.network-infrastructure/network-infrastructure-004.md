# Tham chiếu tài nguyên mạng có sẵn qua data source

## Mục tiêu

Trong nhiều hệ thống, Terraform không sở hữu toàn bộ hạ tầng mạng. Một nhóm platform có thể đã tạo VPC, subnet, route table, security group hoặc private DNS zone; các nhóm ứng dụng chỉ cần triển khai workload vào mạng dùng chung đó. Tạo lại những tài nguyên này trong từng module sẽ gây trùng lặp, sai lệch cấu hình và xung đột ownership.

Terraform data source cho phép đọc thông tin của tài nguyên hoặc dữ liệu đã tồn tại từ provider rồi dùng kết quả trong cấu hình. Data source giúp module tham chiếu VPC, subnet, security group hoặc hosted zone mà không nhận trách nhiệm tạo hay quản lý vòng đời của chúng. Để dùng an toàn, cần chọn tiêu chí truy vấn ổn định, kiểm tra số lượng kết quả, hiểu thời điểm provider đọc dữ liệu và bảo đảm quyền đọc của identity chạy Terraform.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Mạng và kết nối`, bài này tập trung tham chiếu tài nguyên mạng có sẵn qua data source để các module có thể tích hợp với mạng dùng chung mà vẫn giữ ranh giới ownership rõ ràng.

Sau khi hoàn thành, bạn có thể:

- Phân biệt `data` block với `resource` block và `terraform import`.
- Truy vấn VPC, subnet, security group, route table và DNS zone đã tồn tại.
- Chọn giữa tra cứu bằng ID, filter hoặc tag.
- Xác minh truy vấn trả về đúng số lượng tài nguyên mong muốn.
- Dùng `for_each` để đọc thuộc tính của nhiều subnet đã tìm được.
- Tham chiếu kết quả data source trong resource, module và output.
- Giải thích thời điểm data source được đọc trong plan/apply và tác động của dependency.
- Tránh truy vấn mơ hồ, phụ thuộc tên không ổn định hoặc quyền đọc quá rộng.
- Thiết kế module nhận ID mạng qua input và công bố output có hợp đồng rõ ràng.
- Xử lý lỗi không tìm thấy, nhiều kết quả, dữ liệu cũ và provider permission.

## Data source là gì?

Data source là một cấu hình chỉ đọc do provider cung cấp. Terraform gọi provider để tìm hoặc đọc dữ liệu, sau đó đưa các thuộc tính trả về vào biểu thức HCL. Data source thường được khai báo bằng `data` block:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
```

Trong ví dụ, `aws_vpc` là data source type do AWS provider định nghĩa, còn `shared` là local name trong module. Thuộc tính trả về có thể được tham chiếu qua `data.aws_vpc.shared`, ví dụ `data.aws_vpc.shared.cidr_block` hoặc `.id`.

Data source không tạo VPC mới và không nhận ownership quản lý VPC. Nó yêu cầu provider đọc một VPC đã có trong account/region mà provider đang sử dụng. Nếu VPC bị thay đổi bên ngoài Terraform, data source có thể trả về giá trị mới ở lần refresh tiếp theo.

### Data source và resource khác nhau thế nào?

| Tiêu chí | Data source (`data`) | Managed resource (`resource`) |
|---|---|---|
| Mục đích | Đọc dữ liệu đã tồn tại | Tạo, cập nhật hoặc xóa tài nguyên do state quản lý |
| Ownership | Không nhận ownership vòng đời | Terraform state theo dõi resource address và lifecycle |
| Hành động chính | Read/query | Create, read/refresh, update, delete hoặc replace tùy provider |
| Thay đổi cấu hình | Thay điều kiện truy vấn hoặc cách sử dụng kết quả | Có thể tạo plan thay đổi resource thật |
| Ví dụ | Đọc VPC theo ID | Tạo VPC mới |
| Khi không tìm thấy | Provider thường trả lỗi hoặc kết quả rỗng tùy data source | Terraform có thể tạo resource nếu plan yêu cầu |

Ví dụ resource tạo VPC mới:

```hcl
resource "aws_vpc" "application" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
}
```

Ví dụ data source đọc VPC có sẵn:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
```

Không khai báo cả resource và data source cho cùng một mục tiêu với ý định để Terraform “nhận ra” ownership tự động. Nếu muốn Terraform quản lý một resource đã tồn tại, cần dùng quy trình import phù hợp; nếu chỉ cần tham chiếu read-only, dùng data source.

### Data source không thay thế import

`terraform import` gắn một resource đang tồn tại vào một resource address trong state để Terraform bắt đầu quản lý lifecycle của nó. Data source chỉ đọc dữ liệu và không chuyển ownership.

| Nhu cầu | Cách phù hợp |
|---|---|
| Ứng dụng cần biết VPC ID để tạo subnet riêng | Data source hoặc input VPC ID |
| Platform team tiếp tục sở hữu VPC | Data source/reference contract |
| Chuyển một VPC cũ sang Terraform ownership | Resource block và quy trình import |
| Chỉ cần lấy CIDR của subnet có sẵn | Data source subnet |
| Muốn Terraform cập nhật route table hiện có | Import resource phù hợp rồi quản lý bằng resource block |

Ranh giới này rất quan trọng trong mô hình shared network: một nhóm sở hữu network foundation, các nhóm consumer tham chiếu output/ID thay vì cùng quản lý một tài nguyên trong nhiều state.

## Chọn cách truy vấn tài nguyên mạng

Provider thường cung cấp một hoặc nhiều cách tra cứu:

- **ID trực tiếp:** ổn định và rõ ràng nếu ID đã được truyền từ workspace/module khác.
- **Filter:** tìm theo thuộc tính như VPC ID, CIDR, trạng thái hoặc loại tài nguyên.
- **Tag/label:** tìm theo metadata do tổ chức quản lý, ví dụ `Environment=prod` hoặc `NetworkRole=shared`.
- **Tên hoặc domain:** phù hợp với dịch vụ có tên định danh, nhưng cần xác định rõ account, region và private/public scope.

Ưu tiên ID rõ ràng khi đã có contract giữa các module hoặc workspace. Dùng filter/tag khi cần discovery có kiểm soát. Tránh tìm theo tên chung như `default`, `main` hoặc một phần chuỗi không duy nhất.

### Tra cứu VPC bằng ID

```hcl
variable "shared_vpc_id" {
  description = "ID của VPC do platform team quản lý."
  type        = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
```

Đây là cách trực tiếp và dễ review. Provider phải được cấu hình đúng account và region chứa VPC. Một VPC ID hợp lệ ở account khác hoặc region khác sẽ không được tìm thấy bằng provider hiện tại.

### Tra cứu VPC bằng tag

Khi ID không được truyền sẵn, có thể tìm VPC theo tag và trạng thái:

```hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:NetworkRole"
    values = ["shared"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}
```

Ví dụ dùng filter theo AWS provider. Cần bảo đảm tag `NetworkRole=shared` là duy nhất trong phạm vi account/region đang truy vấn. Nếu có nhiều VPC phù hợp, data source có thể báo lỗi do kết quả không đơn nhất. Không dùng tag tự do do nhiều nhóm có thể đặt trùng hoặc thay đổi ngoài quy trình quản trị.

### Filter theo nhiều thuộc tính

Filter thường kết hợp theo logic AND giữa các filter block; mỗi `values` có thể chứa một hoặc nhiều giá trị phù hợp với quy tắc của provider/API. Đọc tài liệu data source của provider để hiểu chính xác semantics, wildcard và thuộc tính được hỗ trợ.

Ví dụ, tìm subnet thuộc VPC cụ thể và có tag Tier là private:

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}
```

Kết quả `data.aws_subnets.private.ids` là danh sách subnet ID. Data source này tìm nhiều kết quả, phù hợp khi một VPC có nhiều private subnet ở các Availability Zone.

## Tham chiếu nhiều subnet từ VPC dùng chung

Trong nhiều hệ thống, module ứng dụng cần danh sách subnet riêng để gắn load balancer hoặc compute. Có thể kết hợp data source danh sách với data source đọc từng subnet.

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

data "aws_subnet" "private" {
  for_each = toset(data.aws_subnets.private.ids)

  id = each.value
}

output "private_subnet_ids" {
  description = "Các subnet private hiện có trong shared VPC."
  value       = sort(tolist(data.aws_subnets.private.ids))
}

output "private_subnet_cidrs" {
  description = "CIDR của từng private subnet."
  value = {
    for subnet_id, subnet in data.aws_subnet.private :
    subnet_id => subnet.cidr_block
  }
}
```

`aws_subnets` trả về tập ID. `toset` loại bỏ trùng lặp và cung cấp key ổn định cho `for_each`; mỗi instance `data.aws_subnet.private` đọc thêm CIDR, Availability Zone và các thuộc tính khác. Output đầu tiên sắp xếp ID để kết quả ổn định khi hiển thị; output thứ hai trả map từ subnet ID tới CIDR.

Không dùng chỉ số của danh sách làm key `for_each` nếu thứ tự kết quả từ API có thể thay đổi. Dùng ID hoặc một định danh ổn định để tránh Terraform xem cùng subnet như một instance khác khi thứ tự danh sách thay đổi.

### Kiểm tra số lượng subnet

Một ứng dụng có thể yêu cầu ít nhất hai private subnet ở các Availability Zone khác nhau. Có thể kiểm tra điều kiện này bằng `check` hoặc precondition phù hợp. Ví dụ `check` để cảnh báo:

```hcl
check "private_subnet_count" {
  assert {
    condition     = length(data.aws_subnets.private.ids) >= 2
    error_message = "Shared VPC cần ít nhất hai private subnet."
  }
}
```

Check block phát cảnh báo khi assertion sai và không phải hard gate. Nếu số lượng subnet là điều kiện bắt buộc trước khi tạo workload, đặt precondition tại resource hoặc data source downstream phù hợp, hoặc dùng validation/policy gate có hành vi chặn rõ ràng.

Ngoài số lượng, kiểm tra subnet thuộc đúng VPC, đúng Tier, đúng Availability Zone và không trùng CIDR theo yêu cầu kiến trúc. Không giả định hai subnet khác ID đồng nghĩa chúng ở hai AZ khác nhau.

## Đọc security group đã tồn tại

Ứng dụng thường cần tham chiếu security group do network/security team quản lý thay vì tạo rule mới. Có thể truy vấn security group theo VPC và tag:

```hcl
data "aws_security_group" "application" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Purpose"
    values = ["application-ingress"]
  }
}

resource "aws_instance" "api" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_id
  vpc_security_group_ids = [data.aws_security_group.application.id]
}
```

Data source chỉ lấy ID của security group. Terraform không quản lý hay tự sửa ingress/egress rule của security group đó. Nếu rule cần thay đổi, hãy trao đổi với owner hoặc dùng quy trình ownership/import phù hợp; không tạo một resource security group khác chỉ để “ghi đè” resource đang được nhóm khác quản lý.

Filter cần đủ hẹp để xác định đúng một security group. Nếu tag không duy nhất, hãy thêm điều kiện hoặc chuyển sang truyền ID qua module input. Tránh chọn phần tử đầu tiên của một tập kết quả không xác định.

## Tham chiếu route table và DNS zone

### Route table

Khi module cần đọc route table có sẵn, dùng data source theo ID hoặc tiêu chí provider hỗ trợ:

```hcl
variable "private_route_table_id" {
  description = "Route table do network team quản lý."
  type        = string
}

data "aws_route_table" "private" {
  route_table_id = var.private_route_table_id
}

output "private_route_table_routes" {
  value = data.aws_route_table.private.routes
}
```

Ví dụ đọc thuộc tính route để hiển thị hoặc dùng trong điều kiện. Nếu cần thay đổi route, phải xác định resource owner và cơ chế quản lý route; data source không tạo quyền ghi hoặc ownership cho module consumer.

### Route 53 hosted zone

Với DNS, data source có thể tìm hosted zone theo tên và phạm vi private/public:

```hcl
data "aws_route53_zone" "internal" {
  name         = "internal.example.com."
  private_zone = true
}

output "internal_zone_id" {
  value = data.aws_route53_zone.internal.zone_id
}
```

Tên domain có dấu chấm cuối theo dạng FQDN. Với private hosted zone, cần xác minh zone được liên kết với VPC mong muốn bằng inventory hoặc API/provider data phù hợp. Nếu có nhiều zone cùng tên trong account, thu hẹp truy vấn bằng zone ID hoặc tag nếu data source/provider version hỗ trợ.

Data source đọc zone không đồng nghĩa module có quyền tạo record. Resource record cần quyền API riêng và phải tuân theo ownership của nhóm DNS.

## Dùng data source trong resource và module

Kết quả data source là biểu thức HCL bình thường. Có thể truyền ID vào resource:

```hcl
resource "aws_lb" "application" {
  name               = "orders-api"
  internal           = true
  load_balancer_type = "application"
  subnets            = data.aws_subnets.private.ids
  security_groups    = [data.aws_security_group.application.id]
}
```

Hoặc truyền qua module:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id             = data.aws_vpc.shared.id
  private_subnet_ids = data.aws_subnets.private.ids
  security_group_id  = data.aws_security_group.application.id
}
```

Module consumer chỉ cần contract input: VPC ID, subnet IDs và security group ID. Module không cần biết platform team tìm những tài nguyên đó bằng ID, tag hay service catalog. Điều này giúp module tái sử dụng và kiểm thử dễ hơn.

### Chọn nơi thực hiện discovery

Có hai kiểu thiết kế phổ biến:

| Thiết kế | Cách làm | Phù hợp khi |
|---|---|---|
| Discovery trong root module | Root dùng data source, sau đó truyền ID/list vào child module | Muốn child module đơn giản, dễ test và không tự truy vấn account |
| Discovery bên trong module | Child module nhận tiêu chí và tự đọc data source | Module được thiết kế rõ ràng để tích hợp provider/account cụ thể |

Ưu tiên để root module hoặc lớp composition thực hiện discovery rồi truyền ID vào module dùng chung. Nếu child module tự tìm tài nguyên bằng tag, cần mô tả rõ tag contract, provider alias và yêu cầu quyền đọc trong tài liệu module.

## Thời điểm data source được đọc

Terraform thường đọc data source trong giai đoạn plan nếu các đối số truy vấn đã biết. Khi kết quả phụ thuộc vào giá trị chỉ có sau apply hoặc có dependency chưa hoàn tất, Terraform có thể hoãn việc đọc tới apply. Khi đó thuộc tính data source trong plan có thể hiện unknown.

Ví dụ đọc subnet theo VPC ID đã có:

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.shared_vpc_id]
  }
}
```

Nếu `var.shared_vpc_id` được cung cấp trước plan, provider thường có thể truy vấn ngay trong plan. Nếu data source phụ thuộc ID của một VPC resource vừa tạo trong cùng graph, Terraform có thể phải đợi resource được tạo trước khi đọc.

### Dependency ngầm và depends_on

Tham chiếu trực tiếp vào thuộc tính resource thường tạo dependency tự động. Ví dụ `data.aws_subnets.private` dùng `aws_vpc.shared.id` sẽ được sắp xếp sau khi VPC ID sẵn sàng.

Chỉ dùng `depends_on` khi có dependency thực sự nhưng không thể biểu diễn bằng reference. Ví dụ data source phải được đọc sau khi một resource khác cấu hình xong nhưng không có thuộc tính đầu ra nào được tham chiếu:

```hcl
data "aws_subnets" "private" {
  depends_on = [aws_vpc_endpoint.network]

  filter {
    name   = "vpc-id"
    values = [var.shared_vpc_id]
  }
}
```

Ví dụ chỉ minh họa dependency ẩn; không thêm `depends_on` theo thói quen. Explicit dependency có thể khiến data source bị hoãn tới apply, làm thuộc tính chưa biết trong plan và hạn chế khả năng dùng kết quả làm `for_each` hoặc count của resource khác.

Nếu `for_each` cần danh sách subnet để xác định resource instances, các key phải biết trước khi apply. Hãy tránh làm danh sách ID phụ thuộc vào computed value chưa biết nếu có thể truyền ID ổn định từ platform contract.

## Cardinality: không tìm thấy, một hoặc nhiều kết quả

Một trong những lỗi phổ biến là filter quá rộng hoặc quá hẹp. Trước khi dùng kết quả, xác định số lượng mong đợi:

| Kiểu truy vấn | Kết quả mong đợi | Cách xử lý |
|---|---|---|
| VPC theo ID | Chính xác một | Dùng ID cụ thể và kiểm tra provider/account/region |
| VPC theo tag | Chính xác một | Tag phải duy nhất trong scope hoặc bổ sung filter |
| Subnet theo VPC + Tier | Một hoặc nhiều | Xử lý danh sách; kiểm tra số lượng và AZ |
| Security group theo Purpose | Chính xác một hoặc một tập đã định nghĩa | Không chọn ngẫu nhiên nếu có nhiều kết quả |
| Hosted zone theo tên | Chính xác một trong scope | Xác định private/public và VPC association |

Data source dạng singular thường báo lỗi nếu không thể xác định duy nhất một đối tượng. Data source dạng plural có thể trả danh sách rỗng; module phải quyết định danh sách rỗng có hợp lệ không.

### Dùng one() khi cần đúng một phần tử

Hàm `one` nhận collection có không hoặc một phần tử: trả `null` nếu rỗng, trả phần tử nếu có một, và báo lỗi nếu có nhiều hơn một. Ví dụ:

```hcl
locals {
  optional_private_subnet_id = one(data.aws_subnets.private.ids)
}
```

Nếu subnet là bắt buộc, không để `null` trôi vào resource downstream. Hãy thêm điều kiện kiểm tra hoặc precondition để thông báo lỗi có ý nghĩa. Nếu cần nhiều subnet, giữ collection và kiểm tra minimum count thay vì dùng `one`.

Không dùng `try` để âm thầm biến mọi lỗi provider thành danh sách rỗng. `try` phù hợp để xử lý một số biểu thức có thể không tồn tại, nhưng che lỗi truy cập, sai region hoặc quyền thiếu có thể khiến module triển khai với cấu hình không mong muốn.

## Quyền đọc và provider configuration

Data source gọi API của provider bằng identity mà provider đang sử dụng. Job chạy Terraform cần quyền đọc tối thiểu để tìm các tài nguyên mạng liên quan, chẳng hạn mô tả VPC, subnet, security group, route table hoặc hosted zone.

Một số lưu ý:

- Provider phải trỏ đúng account/project và region.
- Provider alias cần được truyền đúng vào child module.
- Identity plan cần quyền đọc các resource được truy vấn.
- Không cấp quyền ghi chỉ vì module cần đọc VPC/subnet.
- Không chia sẻ một credential có quyền đọc toàn bộ network nếu job chỉ cần một VPC.
- Nếu dùng cross-account role, trust policy và external ID/session policy phải giới hạn theo workload.

Ví dụ child module khai báo provider configuration alias:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.network]
    }
  }
}

data "aws_vpc" "shared" {
  provider = aws.network
  id       = var.shared_vpc_id
}
```

Root module truyền alias:

```hcl
module "network_lookup" {
  source = "./modules/network-lookup"

  providers = {
    aws.network = aws.network
  }

  shared_vpc_id = var.shared_vpc_id
}
```

Kiểm tra provider alias và account identity trước khi chạy plan. Một data source đúng cú pháp nhưng đọc nhầm account/region vẫn có thể tham chiếu sai network.

## Data source và Terraform state

Data source là read-only đối với hạ tầng, nhưng kết quả đọc được có thể được lưu trong Terraform state để Terraform biết các thuộc tính đã dùng. State có thể chứa VPC ID, CIDR, subnet ID, security group rules, DNS metadata hoặc các thuộc tính nhạy cảm do provider trả về.

Vì vậy:

- Bảo vệ state backend bằng encryption, IAM/RBAC, locking và audit.
- Không đưa secret hoặc dữ liệu không cần thiết vào output.
- Hạn chế quyền đọc raw state vì state có thể chứa nhiều hơn output công bố.
- Không coi data source là cách tránh lưu dữ liệu trong state.
- Đánh giá provider data source trước khi dùng để đọc secret hoặc metadata nhạy cảm.

Data source được đọc lại theo cơ chế refresh của Terraform. Kết quả mới có thể thay đổi khi tài nguyên mạng bị sửa ngoài Terraform. Điều đó có thể làm plan downstream thay đổi dù cấu hình module không đổi.

## Tính ổn định và tránh discovery mơ hồ

Discovery bằng tag tiện lợi nhưng phụ thuộc chất lượng metadata. Một VPC có thể bị đổi tag, một subnet có thể được thêm vào cùng Tier hoặc một security group có thể được nhân bản. Khi đó data source có thể trả kết quả khác so với lần plan trước.

Để giảm rủi ro:

- Dùng tag contract có owner và quy tắc uniqueness.
- Kết hợp tag với VPC ID/account/region.
- Không dựa vào tên hiển thị có thể đổi nếu có ID ổn định.
- Kiểm tra số lượng kết quả và các thuộc tính quan trọng.
- Ghi rõ module cần subnet private/public, AZ count và CIDR range nào.
- Tránh `most_recent` hoặc chọn phần tử đầu tiên nếu thứ tự không phải contract rõ ràng.
- Nếu discovery cần một snapshot ổn định, cân nhắc truyền ID từ service catalog hoặc output đã được version hóa.

### Tác động của thay đổi ngoài Terraform

Giả sử platform team thêm subnet mới và gắn tag `Tier=private`. Data source `aws_subnets.private` có thể trả thêm ID ở lần refresh tiếp theo. Nếu module dùng danh sách đó cho load balancer hoặc autoscaling group, plan có thể thêm subnet mới dù source code không đổi.

Điều này không nhất thiết là lỗi: module được thiết kế để tự động sử dụng mọi subnet private. Nhưng nếu chỉ cho phép một tập subnet đã duyệt, nên truyền ID rõ ràng hoặc kiểm tra danh sách theo contract. Cần quyết định hành vi discovery là dynamic hay pinned.

| Chiến lược | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Dynamic discovery theo tag | Tự nhận tài nguyên mới theo quy ước | Kết quả có thể thay đổi khi tag/inventory thay đổi |
| Explicit IDs | Rõ ràng, review dễ, ít mơ hồ | Cần cập nhật input khi tài nguyên thay đổi |
| Service catalog/output contract | Có owner và giao diện tích hợp | Cần versioning và quy trình publish/consume |

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| VPC data source không tìm thấy | Sai ID, account, region hoặc identity thiếu quyền đọc | Kiểm tra provider alias, account/region và API permission |
| VPC filter trả nhiều kết quả | Tag không duy nhất hoặc filter quá rộng | Thêm điều kiện, chuẩn hóa tag hoặc truyền ID cụ thể |
| Subnet list rỗng | VPC chưa có subnet, tag sai hoặc filter không khớp | Kiểm tra VPC ID, tag contract và trạng thái resource |
| Subnet mới tự xuất hiện trong plan | Dynamic filter phát hiện resource mới | Xác định đây là hành vi mong muốn hay chuyển sang explicit IDs |
| `for_each` báo key chưa biết | Data source bị hoãn tới apply hoặc IDs phụ thuộc computed value | Đảm bảo key đã biết trước plan; bỏ dependency thừa hoặc truyền ID ổn định |
| Security group sai VPC | Filter chỉ theo tên/tag và không ràng buộc VPC | Thêm filter `vpc-id` hoặc dùng ID rõ ràng |
| Route table không có thuộc tính mong muốn | Data source type/provider version không expose field đó | Kiểm tra provider documentation/schema và chọn resource/data source đúng |
| Hosted zone tìm nhầm public/private zone | Thiếu `private_zone` hoặc VPC association trong query | Bổ sung scope và kiểm tra zone ID trả về |
| Data source đọc trong apply thay vì plan | Input chưa biết hoặc có dependency ẩn | Xem plan graph; giảm dependency không cần thiết hoặc chấp nhận deferred read |
| Plan thay đổi dù HCL không đổi | Tài nguyên mạng bên ngoài đã thay đổi hoặc filter trả kết quả khác | Refresh, review remote change và xác nhận discovery contract |
| Provider AccessDenied | Role chỉ có quyền ghi hoặc thiếu quyền describe/read | Cấp quyền đọc tối thiểu cho API cần thiết; không cấp quyền admin |
| Data source lỗi nhưng bị `try` che mất | Biểu thức fallback nuốt lỗi truy vấn | Bỏ fallback quá rộng, hiển thị lỗi gốc và kiểm tra nguyên nhân |

## Checklist review data source mạng

- [ ] Xác định tài nguyên do team nào sở hữu và module chỉ cần đọc hay cần quản lý lifecycle.
- [ ] Chọn data source thay cho resource nếu chỉ tham chiếu read-only.
- [ ] Dùng ID rõ ràng hoặc filter/tag đủ hẹp.
- [ ] Scope query theo account/project, region và VPC phù hợp.
- [ ] Xác định cardinality: đúng một, ít nhất một hay nhiều kết quả.
- [ ] Kiểm tra subnet count, Availability Zone, CIDR và Tier khi cần.
- [ ] Dùng ID làm key `for_each`, không dựa vào thứ tự API không ổn định.
- [ ] Tham chiếu data source trực tiếp để Terraform tự tạo dependency.
- [ ] Chỉ dùng `depends_on` khi dependency ẩn thực sự tồn tại.
- [ ] Đảm bảo mọi `for_each` key cần cho plan đều known trước apply.
- [ ] Provider alias trỏ đúng account/region và được truyền đúng qua module.
- [ ] Identity chỉ có quyền đọc resource cần thiết.
- [ ] State backend được bảo vệ vì data source results có thể nằm trong state.
- [ ] Quyết định discovery dynamic theo tag hay pinned bằng explicit IDs.
- [ ] Không dùng `try` để che AccessDenied hoặc query ambiguity.
- [ ] Output của module chỉ công bố ID/metadata consumer cần thiết.

## Bài tự kiểm tra

1. Data source khác managed resource và `terraform import` ở ownership như thế nào?
2. Khi nào nên truy vấn VPC bằng ID, khi nào dùng filter/tag?
3. Vì sao data source singular có thể lỗi khi filter trả nhiều kết quả?
4. Làm thế nào đọc CIDR và Availability Zone của nhiều private subnet?
5. Vì sao `for_each` cần key biết trước khi apply?
6. Khi nào Terraform đọc data source trong plan và khi nào hoãn tới apply?
7. Vì sao không nên thêm `depends_on` cho mọi data source?
8. Data source có thể làm state chứa những thông tin gì dù nó không tạo resource?
9. Dynamic discovery theo tag có thể làm plan thay đổi như thế nào khi platform team thêm subnet?
10. Nên truyền ID từ root module hay để child module tự discovery trong trường hợp nào?

Bạn hoàn thành bài khi có thể tích hợp một workload vào VPC dùng chung bằng data source, chọn tiêu chí tìm đúng subnet/security group, kiểm tra cardinality và quyền đọc, rồi giải thích tác động của kết quả discovery tới plan, state và module dependency.

Trong Terraform, data source tạo cầu nối giữa cấu hình mới và tài nguyên mạng đã có mà không chiếm ownership của tài nguyên đó. Hãy dùng ID hoặc filter/tag có phạm vi rõ, xác minh số lượng và thuộc tính kết quả, giữ provider identity ở quyền đọc tối thiểu và thiết kế module contract ổn định. Nhớ rằng dữ liệu được đọc vẫn có thể nằm trong state và thay đổi ngoài Terraform có thể làm kết quả discovery cùng plan thay đổi ở lần refresh tiếp theo.

## Tài liệu tham khảo

- [Terraform: Data sources](https://developer.hashicorp.com/terraform/language/data-sources)
- [Terraform AWS provider: aws_vpc data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/vpc)
- [Terraform AWS provider: aws_subnets data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/subnets)
- [Terraform AWS provider: aws_security_group data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/security_group)
