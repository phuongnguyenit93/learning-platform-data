# Đầu ra của cấu hình và hợp đồng trao đổi giữa các phần hạ tầng

Một hệ thống IaC thường được chia thành nhiều module hoặc đơn vị triển khai. Module mạng tạo VPC và subnet; module dữ liệu tạo cơ sở dữ liệu; module ứng dụng triển khai dịch vụ sử dụng mạng và dữ liệu đó. Để các phần này phối hợp, chúng cần trao đổi những giá trị như ID mạng, danh sách subnet, endpoint dịch vụ hoặc tên tài nguyên.

Trong Terraform, **output** là cơ chế công bố giá trị từ một module. Output giúp module gọi sử dụng kết quả của module con, giúp người vận hành xem thông tin sau triển khai và có thể tạo giao diện trao đổi giữa các đơn vị hạ tầng. Khi các nhóm dựa vào những giá trị này, output trở thành một phần của **hợp đồng (contract)**: nó cần có tên, kiểu dữ liệu, ý nghĩa, phạm vi, quy tắc bảo mật và cách thay đổi được thống nhất.

Một hợp đồng đầu ra được thiết kế tốt giúp các module ít phụ thuộc vào chi tiết nội bộ của nhau. Nhóm có thể thay đổi cách tạo tài nguyên bên trong module mà vẫn giữ giao diện ổn định cho các bên tiêu thụ.

## Output trong Terraform là gì?

Output block khai báo một giá trị mà module muốn công bố. Giá trị này thường được lấy từ thuộc tính tài nguyên, local value, biến đầu vào hoặc kết quả của biểu thức.

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

output "vpc_id" {
  description = "ID của mạng VPC được tạo"
  value       = aws_vpc.main.id
}
```

Trong ví dụ, `vpc_id` là tên output và `aws_vpc.main.id` là giá trị được công bố. Terraform không tạo thêm tài nguyên khi khai báo output; output chỉ cung cấp thông tin về kết quả của cấu hình.

Một output có thể chứa chuỗi, số, boolean, list, map hoặc object. Khi cần trao đổi nhiều thuộc tính có quan hệ với nhau, có thể công bố một object có cấu trúc thay vì nhiều giá trị rời rạc.

```hcl
output "network_summary" {
  description = "Thông tin kết nối mạng cho các workload"
  value = {
    network_id = aws_vpc.main.id
    region     = var.region
    cidr_block = aws_vpc.main.cidr_block
  }
}
```

Output có thể chưa biết ở giai đoạn `plan` nếu nó phụ thuộc vào một tài nguyên chưa được tạo. Sau khi apply thành công, Terraform có thể lưu giá trị cuối cùng vào state để hiển thị hoặc cung cấp cho module gọi.

## Output của module con và module gốc

Terraform phân biệt module con (child module) và module gốc (root module) theo cách cấu hình được gọi.

### Output của module con

Module con công bố các giá trị để module gọi sử dụng. Ví dụ, module `network` có thể tạo VPC và subnet, sau đó công bố ID của chúng:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID của VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Danh sách ID subnet riêng"
  value       = aws_subnet.private[*].id
}
```

Biểu thức `aws_subnet.private[*].id` giả định các subnet được khai báo bằng `count`. Nếu tài nguyên dùng `for_each`, cách lấy danh sách có thể là `values(aws_subnet.private)[*].id` hoặc một biểu thức `for` phù hợp với cấu trúc dữ liệu.

Module gọi truy cập output qua tên module và tên output:

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  region      = var.region
}

module "application" {
  source            = "./modules/application"
  vpc_id            = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
}
```

`module.network.vpc_id` và `module.network.private_subnet_ids` là tham chiếu đến output của module con. Các tham chiếu này vừa truyền dữ liệu cho module ứng dụng, vừa giúp Terraform nhận biết quan hệ phụ thuộc giữa hai module.

### Output của module gốc

Module gốc là điểm vào của một cấu hình Terraform. Output của module gốc có thể được xem sau khi apply bằng CLI, dùng trong bước vận hành tiếp theo hoặc được một hệ thống bên ngoài đọc theo cơ chế được cấp quyền.

```hcl
output "application_endpoint" {
  description = "Địa chỉ truy cập dịch vụ ứng dụng"
  value       = module.application.service_endpoint
}

output "network_id" {
  description = "ID mạng phục vụ triển khai"
  value       = module.network.vpc_id
}
```

Các output của module con không tự động xuất hiện như output cấp gốc. Nếu muốn người vận hành hoặc hệ thống bên ngoài đọc được chúng qua root module, cần khai báo output ở root để chuyển tiếp các giá trị cần công bố.

## Output như một hợp đồng trao đổi

Khi một module chỉ được dùng bởi chính tác giả, tên output có thể chỉ cần dễ hiểu trong phạm vi nhỏ. Nhưng khi nhiều module, repository hoặc nhóm cùng tiêu thụ giá trị, output trở thành giao diện cần được quản lý như một hợp đồng.

Một hợp đồng đầu ra nên mô tả ít nhất:

| Thành phần | Nội dung cần xác định | Ví dụ |
| --- | --- | --- |
| Tên | Tên ổn định, có ý nghĩa | `private_subnet_ids` |
| Kiểu dữ liệu | Kiểu và cấu trúc giá trị | `list(string)` |
| Ý nghĩa | Giá trị đại diện cho điều gì | ID của các subnet không gán IP công cộng |
| Phạm vi | Thuộc môi trường, vùng hoặc tài khoản nào | Subnet trong `staging`, vùng `ap-southeast-1` |
| Vòng đời | Khi nào giá trị được tạo, thay đổi hoặc mất hiệu lực | Thay đổi khi subnet được thay thế |
| Tính tùy chọn | Có thể rỗng hoặc không tồn tại không | List có thể rỗng nếu môi trường không tạo subnet riêng |
| Bảo mật | Có chứa dữ liệu nhạy cảm không | Endpoint công khai; không chứa mật khẩu |
| Phiên bản | Cách nhận diện thay đổi cấu trúc | `schema_version = 1` |
| Chủ sở hữu | Nhóm chịu trách nhiệm duy trì giao diện | Nhóm nền tảng |

Hợp đồng cần giúp bên tiêu thụ biết cách dùng giá trị và hiểu tác động khi giá trị thay đổi. Chỉ ghi tên output mà không giải thích phạm vi hoặc vòng đời có thể khiến bên gọi sử dụng nhầm ID của môi trường khác, hoặc giữ lại một endpoint đã hết hiệu lực.

### Công bố các giá trị cần thiết

Module nên công bố thông tin mà bên tiêu thụ thực sự cần. Module ứng dụng có thể cần ID mạng và danh sách subnet, nhưng không nhất thiết cần toàn bộ thuộc tính nội bộ của từng tài nguyên mạng.

```hcl
output "network_contract" {
  description = "Giao diện mạng dành cho workload sử dụng"
  value = {
    schema_version     = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
    region             = var.region
  }
}
```

Object trên gom các giá trị liên quan vào một cấu trúc có thể được truyền như một đầu vào duy nhất. `schema_version` giúp bên tiêu thụ nhận biết cấu trúc mà nó đang sử dụng. Nếu chỉ có một hoặc hai giá trị đơn giản, các output riêng lẻ vẫn có thể dễ đọc hơn; không cần gom object chỉ để tăng độ phức tạp.

### Tiếp nhận hợp đồng ở module tiêu thụ

Module ứng dụng có thể khai báo biến đầu vào với kiểu object tương ứng:

```hcl
variable "network" {
  description = "Thông tin mạng do module nền tảng công bố"
  type = object({
    schema_version     = number
    network_id         = string
    private_subnet_ids = list(string)
    region             = string
  })

  validation {
    condition     = var.network.schema_version == 1
    error_message = "Module ứng dụng chỉ hỗ trợ network contract phiên bản 1."
  }
}
```

Module gốc nối hai phần:

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  region      = var.region
}

module "application" {
  source  = "./modules/application"
  network = module.network.network_contract
}
```

Khi hợp đồng đầu vào được khai báo bằng kiểu object, Terraform có thể kiểm tra cấu trúc và kiểu dữ liệu. Validation bổ sung quy tắc phiên bản mà module tiêu thụ hỗ trợ. Nếu bên cung cấp thay đổi cấu trúc không tương thích, lỗi được phát hiện sớm hơn thay vì chỉ xuất hiện ở một thuộc tính sâu bên trong quá trình triển khai.

## Output tạo quan hệ phụ thuộc giữa các thành phần

Khi một module tiêu thụ output của module khác, Terraform có thể xây dựng đồ thị phụ thuộc từ các tham chiếu đó. Ví dụ, module ứng dụng nhận `network_id` do module mạng tạo ra. Terraform biết thông tin mạng cần sẵn sàng trước khi có thể cấu hình tài nguyên ứng dụng phụ thuộc vào nó.

```text
module.network
   |
   | network_id, private_subnet_ids
   v
module.application
   |
   | service_endpoint
   v
root output / hệ thống vận hành
```

Tham chiếu output thường đủ để Terraform suy ra phụ thuộc dữ liệu. Không cần thêm `depends_on` chỉ để lặp lại một quan hệ đã được thể hiện qua giá trị đầu vào. Chỉ khai báo phụ thuộc tường minh khi có quan hệ vận hành thực sự mà Terraform không thể suy ra từ tham chiếu.

Output có thể là một phần của giao diện mà nhiều module tiêu thụ. Nếu một output bị xóa hoặc đổi tên, tất cả nơi đang tham chiếu đến nó có thể lỗi khi validate hoặc plan. Do đó, cần tìm và cập nhật các bên tiêu thụ trước khi loại bỏ một output đã công bố.

## Đọc output sau khi triển khai

Terraform CLI cung cấp lệnh `terraform output` để xem các output của module gốc trong state hiện tại.

```bash
# Liệt kê các output của root module
terraform output

# Lấy một output dạng chuỗi
terraform output -raw application_endpoint

# Xuất cấu trúc output dưới dạng JSON
terraform output -json
```

`-raw` phù hợp với một số giá trị đơn giản như chuỗi. `-json` hữu ích khi script hoặc công cụ khác cần đọc output có cấu trúc. Hệ thống tiêu thụ JSON cần kiểm tra kiểu và xử lý trường hợp output chưa tồn tại hoặc chưa được tạo.

Lệnh `terraform output` đọc dữ liệu từ state hiện tại. Nếu cấu hình vừa thay đổi nhưng chưa apply, output trong state có thể vẫn phản ánh lần triển khai trước. Vì vậy, không nên dùng output cũ như bằng chứng rằng một kế hoạch mới đã được áp dụng thành công.

Các output được lưu trong state. Người có quyền đọc state có thể truy cập những giá trị đó theo cơ chế của backend. Cần bảo vệ state và các bản sao của nó, đặc biệt khi output chứa thông tin nội bộ hoặc dữ liệu nhạy cảm.

## Trao đổi giữa các root module hoặc hệ thống độc lập

Tham chiếu `module.network.vpc_id` hoạt động trong cùng một cấu hình Terraform, nơi module gọi biết module con. Khi hai đơn vị triển khai là hai root module độc lập, chúng không thể tham chiếu trực tiếp module của nhau. Cần một kênh trao đổi được công bố rõ ràng.

### Dùng `terraform_remote_state`

Một root module có thể đọc output của state khác thông qua data source `terraform_remote_state`:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  network_id = data.terraform_remote_state.network.outputs.network_id
}
```

Ví dụ giả định state của mạng được lưu ở S3. Bên tiêu thụ cần cấu hình đúng backend và có quyền truy cập state. Tên bucket, key và vùng phải khớp với cấu hình thực tế của bên cung cấp.

`terraform_remote_state` cung cấp giao diện thuận tiện để đọc root outputs, nhưng quyền truy cập backend thường cho phép đọc toàn bộ snapshot state chứ không chỉ các output được tham chiếu. Vì state có thể chứa nhiều dữ liệu nhạy cảm, không nên xem remote state như một kênh chia sẻ công khai hoặc cấp quyền đọc rộng cho các nhóm không cần thiết.

### Dùng hệ thống công bố cấu hình hoặc dịch vụ dùng chung

Với các nhóm độc lập hoặc ranh giới bảo mật khác nhau, có thể công bố giá trị cần thiết qua Parameter Store, secret manager, DNS, service registry, API nội bộ hoặc kho cấu hình có kiểm soát. Bên tiêu thụ chỉ nhận các giá trị được phép thay vì quyền đọc state của toàn bộ hệ thống cung cấp.

Ví dụ, nhóm nền tảng có thể công bố ID mạng dưới một đường dẫn cấu hình có quy ước như `/platform/prod/network/vpc-id`; nhóm ứng dụng được cấp quyền đọc đúng đường dẫn đó. Endpoint dịch vụ có thể được công bố qua DNS hoặc service discovery để bên gọi không phải phụ thuộc vào cấu trúc state của nhóm triển khai.

Kênh trao đổi cần xác định người sở hữu, quyền đọc/ghi, thời gian hiệu lực, quy tắc cập nhật và cách xử lý khi giá trị không tồn tại. Không dùng một kho cấu hình chung mà mọi nhóm đều có quyền ghi, vì điều đó làm mất tính tin cậy của hợp đồng.

## Bảo mật output và dữ liệu nhạy cảm

Output có thể chứa endpoint nội bộ, địa chỉ mạng, ARN, tên tài khoản hoặc thông tin vận hành. Một số giá trị có thể được coi là nhạy cảm, ví dụ mật khẩu hoặc token. Cần đánh giá dữ liệu trước khi công bố.

### Đánh dấu output nhạy cảm

Terraform cho phép đánh dấu output là `sensitive = true`:

```hcl
output "database_password" {
  description = "Mật khẩu kết nối cơ sở dữ liệu"
  value       = var.database_password
  sensitive   = true
}
```

Đánh dấu này giúp Terraform che giá trị trong một số hiển thị thông thường, nhưng không mã hóa output trong state và không thay thế việc bảo vệ backend. Một số cách xuất như `terraform output -json` hoặc `terraform output -raw` có thể hiển thị giá trị nhạy cảm dưới dạng rõ; chỉ dùng trong môi trường được bảo vệ và không đưa kết quả vào log công khai.

### Hạn chế công bố bí mật

Ưu tiên công bố tham chiếu đến bí mật hoặc tên định danh trong secret manager thay vì chính giá trị bí mật. Ví dụ, module có thể công bố ARN hoặc tên secret; ứng dụng lấy giá trị bí mật trực tiếp từ secret manager bằng danh tính runtime của nó.

```hcl
output "database_secret_arn" {
  description = "ARN của secret chứa thông tin đăng nhập database"
  value       = aws_secretsmanager_secret.database.arn
}
```

ARN hoặc tên secret không phải mật khẩu, nhưng vẫn có thể tiết lộ cấu trúc hệ thống và cần quyền truy cập phù hợp. Ứng dụng chỉ nên được cấp quyền đọc secret cần thiết tại thời điểm chạy. Không đưa mật khẩu vào output chỉ vì module khác cần kết nối database.

### Kiểm soát output trong CI/CD

Không in toàn bộ `terraform output -json` vào log pipeline nếu chưa biết chắc dữ liệu nào được chứa trong đó. Khi cần chuyển output sang bước sau, hãy chọn đúng trường cần thiết, lọc dữ liệu, giới hạn quyền artifact và đặt thời hạn lưu phù hợp. Không truyền bí mật qua command-line argument nếu hệ điều hành hoặc CI có thể ghi chúng vào process list hoặc log.

## Quản lý thay đổi và tương thích hợp đồng

Một output đã được module khác sử dụng là một phần giao diện công khai. Thay đổi nó có thể ảnh hưởng đến nhiều repository hoặc pipeline.

### Thay đổi tương thích và không tương thích

Các thay đổi sau thường có rủi ro tương thích khác nhau:

| Thay đổi | Tác động có thể có | Cách quản lý |
| --- | --- | --- |
| Thêm output mới | Bên tiêu thụ cũ thường không bị ảnh hưởng | Công bố mô tả và cập nhật tài liệu hợp đồng |
| Thêm trường tùy chọn vào object | Bên tiêu thụ linh hoạt có thể tiếp tục hoạt động; nơi kiểm tra cấu trúc nghiêm ngặt có thể cần cập nhật | Định nghĩa rõ mặc định và cách xử lý trường mới |
| Đổi tên output | Tham chiếu cũ bị lỗi | Tạo tên mới song song, chuyển bên tiêu thụ rồi mới loại bỏ tên cũ |
| Đổi kiểu dữ liệu | Bên tiêu thụ có thể không còn hợp lệ | Xem là thay đổi phá vỡ tương thích và phát hành phiên bản hợp đồng mới |
| Đổi ý nghĩa của giá trị nhưng giữ nguyên tên | Có thể gây lỗi khó phát hiện vì cấu hình vẫn hợp lệ | Không tái sử dụng tên cho ý nghĩa khác; công bố thay đổi ngữ nghĩa rõ ràng |
| Thay đổi vòng đời tài nguyên | ID hoặc endpoint có thể đổi, dịch vụ tiêu thụ cần cập nhật | Thông báo tác động, hỗ trợ chuyển đổi và kiểm tra thứ tự triển khai |

Không chỉ kiểu dữ liệu mới quyết định tương thích. Một output vẫn là `string` nhưng chuyển từ URL nội bộ sang URL công khai đã thay đổi ý nghĩa và rủi ro bảo mật. Hợp đồng phải mô tả ngữ nghĩa và phạm vi, không chỉ kiểu.

### Phiên bản hóa hợp đồng

Với giao diện được nhiều nhóm tiêu thụ, có thể thêm trường `schema_version` hoặc dùng phiên bản module để biểu thị thay đổi. Thay đổi tương thích có thể được bổ sung trong cùng phiên bản hợp đồng nếu bên tiêu thụ được thiết kế để bỏ qua trường chưa biết. Thay đổi phá vỡ tương thích nên có phiên bản mới và kế hoạch chuyển đổi.

Ví dụ object đầu ra có phiên bản:

```hcl
output "network_contract" {
  value = {
    schema_version = 2
    network_id     = aws_vpc.main.id
    region          = var.region
    dns_zone_id     = aws_route53_zone.internal.zone_id
  }
}
```

Nếu bên tiêu thụ chỉ hỗ trợ phiên bản `1`, validation cần từ chối phiên bản `2` cho đến khi nhóm tiêu thụ được nâng cấp. Trong giai đoạn chuyển đổi, bên cung cấp có thể duy trì output cũ và mới song song nếu chi phí vận hành cho phép.

### Quy trình thay đổi output

Khi cần sửa hợp đồng, nhóm có thể thực hiện theo trình tự:

1. Tìm tất cả module, root module và pipeline đang tiêu thụ output.
2. Xác định thay đổi là bổ sung tương thích hay thay đổi phá vỡ.
3. Cập nhật mô tả, kiểu dữ liệu, ví dụ và phiên bản hợp đồng.
4. Thêm output mới song song nếu cần thời gian chuyển đổi.
5. Cập nhật và kiểm thử bên tiêu thụ trong môi trường phù hợp.
6. Triển khai bên cung cấp, sau đó chuyển các bên tiêu thụ theo kế hoạch.
7. Chỉ xóa output cũ khi đã xác nhận không còn bên nào sử dụng.

Kế hoạch cần xét cả thời điểm apply và vòng đời tài nguyên. Nếu output thay đổi vì tài nguyên được thay thế, bên tiêu thụ có thể cần được cập nhật cùng đợt hoặc theo một thứ tự đã thống nhất.

## Kiểm thử output và hợp đồng trao đổi

Kiểm thử không chỉ xác nhận output có giá trị. Nó cần xác nhận giá trị có đúng kiểu, đúng ý nghĩa, đúng môi trường và không để lộ dữ liệu không được phép.

Một số kiểm tra có thể đưa vào quy trình:

- **Kiểm tra kiểu:** output có đúng chuỗi, số, list hoặc object như hợp đồng công bố không?
- **Kiểm tra cấu trúc:** object có đủ trường bắt buộc và `schema_version` được hỗ trợ không?
- **Kiểm tra phạm vi:** ID, endpoint hoặc ARN thuộc đúng account, project, region và environment không?
- **Kiểm tra phụ thuộc:** module tiêu thụ nhận đúng output và Terraform xây dựng được thứ tự triển khai hợp lệ không?
- **Kiểm tra bảo mật:** output có chứa mật khẩu, token hoặc dữ liệu nhạy cảm không cần thiết không?
- **Kiểm tra tương thích:** bên tiêu thụ hiện tại vẫn hoạt động khi bên cung cấp thêm hoặc thay đổi output không?
- **Kiểm tra sau apply:** giá trị đọc từ state có khớp với tài nguyên thực tế và dịch vụ đã sẵn sàng không?

Ví dụ các bước kiểm tra cơ bản cho một module Terraform:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform plan
```

`validate` kiểm tra cấu hình và các biểu thức trong ngữ cảnh module/provider đã khởi tạo; `plan` giúp kiểm tra các tham chiếu và giá trị phụ thuộc khi có đầu vào và quyền truy cập phù hợp. Để kiểm tra hợp đồng tích hợp, cần có một root module kiểm thử gọi module cung cấp và module tiêu thụ, sau đó xác nhận các output được truyền đúng.

Trong CI/CD, có thể tạo kiểm tra tự động cho `schema_version`, các trường bắt buộc và account/region mong đợi. Nếu output được công bố qua Parameter Store hoặc API, cần kiểm tra quyền đọc/ghi và cách xử lý khi phiên bản mới được phát hành.

## Ví dụ tổng hợp: mạng công bố thông tin cho ứng dụng

Giả sử nhóm nền tảng sở hữu module mạng và nhóm ứng dụng sử dụng mạng đó. Module mạng công bố một hợp đồng gồm ID mạng, subnet riêng và vùng triển khai. Module ứng dụng nhận hợp đồng này để cấu hình workload.

```hcl
# modules/network/outputs.tf
output "network_contract" {
  description = "Hợp đồng kết nối dành cho workload"
  value = {
    schema_version     = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
    region             = var.region
  }
}
```

```hcl
# modules/application/variables.tf
variable "network" {
  type = object({
    schema_version     = number
    network_id         = string
    private_subnet_ids = list(string)
    region             = string
  })

  validation {
    condition     = var.network.schema_version == 1
    error_message = "Network contract phải có schema_version bằng 1."
  }
}
```

```hcl
# Root module
module "network" {
  source      = "./modules/network"
  environment = var.environment
  region      = var.region
}

module "application" {
  source  = "./modules/application"
  network = module.network.network_contract
}

output "application_endpoint" {
  description = "Endpoint ứng dụng sau triển khai"
  value       = module.application.service_endpoint
}
```

Module ứng dụng có thể dùng `var.network.network_id`, `var.network.private_subnet_ids` và `var.network.region` để cấu hình tài nguyên của nó. Root module công bố endpoint sau triển khai để người vận hành hoặc hệ thống tiếp theo sử dụng.

Nhờ hợp đồng này, nhóm nền tảng có thể thay đổi cách tạo VPC hoặc subnet bên trong module mà không buộc nhóm ứng dụng biết cấu trúc tài nguyên nội bộ. Miễn là output vẫn giữ đúng tên, kiểu, ý nghĩa và vòng đời đã cam kết, bên tiêu thụ không cần thay đổi. Nếu hợp đồng cần thay đổi, hai nhóm có cơ sở rõ ràng để lên phiên bản và phối hợp triển khai.

## Checklist thiết kế output

Trước khi công bố output để module hoặc nhóm khác sử dụng, hãy rà soát:

- Giá trị này có thực sự cần cho bên tiêu thụ không?
- Tên output có mô tả đúng ý nghĩa và ổn định không?
- Kiểu dữ liệu và cấu trúc có được xác định rõ không?
- Giá trị thuộc môi trường, tài khoản, project và vùng nào?
- Vòng đời của giá trị có gắn với tài nguyên nào và khi nào nó thay đổi?
- Bên tiêu thụ có thể xử lý trường hợp rỗng, null hoặc chưa có giá trị không?
- Output có chứa bí mật hoặc dữ liệu nội bộ cần giới hạn quyền không?
- Nếu dùng giữa root module, kênh trao đổi có giới hạn quyền phù hợp không?
- Thay đổi hợp đồng có phiên bản và kế hoạch chuyển đổi không?
- Có kiểm thử xác nhận output đúng với tài nguyên thực tế sau apply không?

Output là giao diện để các phần hạ tầng trao đổi dữ liệu. Khi nhóm công bố đúng giá trị cần thiết, mô tả rõ hợp đồng, bảo vệ dữ liệu và quản lý thay đổi có phiên bản, các module có thể phối hợp mà không phụ thuộc quá sâu vào cách triển khai nội bộ của nhau. Đây là cơ sở để tổ chức IaC theo các đơn vị độc lập, tái sử dụng được và vận hành nhất quán qua quy trình CI/CD.
