# Trao đổi dữ liệu giữa các state bằng đầu ra hoặc cơ chế công bố phù hợp

Khi hạ tầng được chia thành nhiều Terraform root module và state, các nhóm cần trao đổi thông tin giữa những phạm vi quản lý độc lập. Ví dụ, state mạng quản lý VPC và subnet; state ứng dụng cần VPC ID và subnet IDs để tạo workload. State nền tảng có thể công bố endpoint, role ARN hoặc định danh secret để các stack khác sử dụng.

Terraform hỗ trợ đọc output của state khác bằng data source `terraform_remote_state`. Cách này thuận tiện khi các stack có cùng hệ thống quản lý và quyền truy cập phù hợp. Tuy nhiên, quyền đọc remote state thường cho phép truy cập toàn bộ snapshot state, không chỉ các output được công bố. Với dữ liệu cần chia sẻ rộng, dữ liệu nhạy cảm hoặc hợp đồng cần tồn tại độc lập với Terraform, nên cân nhắc cơ chế công bố chuyên biệt như Parameter Store, service discovery, DNS, secret manager hoặc artifact có version.

Thiết kế tốt xác định rõ ai sở hữu dữ liệu, ai được đọc, dữ liệu có ổn định không, khi nào được cập nhật và consumer xử lý ra sao khi dữ liệu chưa sẵn sàng. Việc tách state giảm phạm vi quản lý và blast radius, nhưng cũng tạo ranh giới điều phối: dependency giữa hai state không tự động xuất hiện trong dependency graph của một lần Terraform plan.

Sau bài học này, người học có thể:

- Giải thích cách trao đổi dữ liệu giữa các root module/state độc lập.
- Công bố output ở root module và đọc bằng `terraform_remote_state`.
- Nhận biết rủi ro khi cấp quyền đọc state chỉ để lấy một vài output.
- Chọn cơ chế công bố phù hợp như Parameter Store, DNS, service discovery, secret manager hoặc artifact versioned.
- Thiết kế hợp đồng dữ liệu ổn định, có kiểu, version và quyền truy cập rõ ràng.
- Điều phối thứ tự triển khai và xử lý dữ liệu stale giữa producer và consumer.
- Tránh dependency cycle, duplicate ownership và lưu secret không cần thiết vào state.
- Kiểm thử và vận hành quy trình trao đổi dữ liệu trong CI/CD.

## 1. Vì sao cần trao đổi dữ liệu giữa các state?

Một state thường quản lý một phạm vi hạ tầng có chủ sở hữu và vòng đời tương đối độc lập. Ví dụ:

- State network quản lý VPC, subnet, route table và security group dùng chung.
- State database quản lý database, subnet group và các chính sách truy cập.
- State application quản lý workload, load balancer và autoscaling.
- State observability quản lý log destination, metric, dashboard và alert.

Các phạm vi này có quan hệ dữ liệu. Application cần subnet IDs từ network; monitoring cần endpoint hoặc log destination từ application; database có thể cần network ID và security group từ network.

```mermaid
flowchart TD
    N[Network state<br/>VPC, subnets, routes]
    D[Database state<br/>Database, subnet group]
    A[Application state<br/>Workload, load balancer]
    O[Observability state<br/>Logs, metrics, alerts]
    N -->|VPC ID, subnet IDs| D
    N -->|VPC ID, subnet IDs| A
    A -->|Endpoint, service name| O
    D -->|Database endpoint/secret ARN| A
```

Mỗi state giữ quyền quản lý resource của chính nó. State khác chỉ nhận dữ liệu cần thiết để cấu hình resource của mình. Mô hình này tránh việc nhiều state cùng khai báo một remote resource, nhưng đòi hỏi cơ chế công bố và tiêu thụ dữ liệu rõ ràng.

### Ví dụ dữ liệu cần chia sẻ

| Producer state | Dữ liệu công bố | Consumer state | Mục đích |
| --- | --- | --- | --- |
| Network | VPC ID, subnet IDs, route table IDs | Application | Gắn workload vào mạng. |
| Identity | Role ARN, policy reference | Application | Gán quyền cho workload. |
| Database | Endpoint, port, secret ARN | Application | Cấu hình kết nối database. |
| Application | Service endpoint, DNS name | Observability | Thiết lập health check và monitor. |
| Security baseline | KMS key ARN, log destination | Database, Application | Dùng chính sách mã hóa và log chung. |

Không phải mọi giá trị đều nên truyền trực tiếp từ state này sang state khác. Hãy chọn cơ chế dựa trên tính nhạy cảm, vòng đời, tần suất cập nhật và quyền truy cập cần thiết.

## 2. Producer, consumer và hợp đồng dữ liệu

Trong trao đổi dữ liệu giữa các state, cần phân biệt hai vai trò:

- **Producer:** state hoặc hệ thống sở hữu dữ liệu, chịu trách nhiệm tạo, cập nhật và công bố dữ liệu.
- **Consumer:** state hoặc ứng dụng đọc dữ liệu đã công bố để cấu hình tài nguyên hoặc hành vi của mình.

Producer là nguồn có thẩm quyền. Consumer không nên tự tạo lại resource mà producer đang sở hữu chỉ vì cần một thuộc tính của resource đó.

Ví dụ, network state tạo VPC và xuất `network_id`. Application state đọc ID để tạo instance trong VPC. Application state không nên khai báo lại `aws_vpc` với cùng ID để Terraform “quản lý chung” VPC đó.

### Hợp đồng dữ liệu nên mô tả điều gì?

Một contract tối thiểu cần nêu:

- Tên và ý nghĩa của từng giá trị.
- Kiểu dữ liệu, định dạng và quy tắc đặt tên.
- Môi trường, account/project và region áp dụng.
- Phiên bản contract hoặc schema.
- Producer sở hữu và cập nhật dữ liệu.
- Consumer được phép đọc và mục đích sử dụng.
- Thời điểm dữ liệu có hiệu lực và cách xử lý khi chưa có dữ liệu.
- Quy trình thay đổi, deprecation và tương thích ngược.

Ví dụ contract mạng:

```hcl
output "network_contract" {
  description = "Thông tin mạng công bố cho workload trong cùng môi trường"
  value = {
    contract_version = 1
    environment      = var.environment
    region           = var.aws_region
    vpc_id           = aws_vpc.this.id
    private_subnet_ids = {
      for key, subnet in aws_subnet.private : key => subnet.id
    }
  }
}
```

Consumer dựa vào các trường công khai như `vpc_id` và `private_subnet_ids`, không dựa vào tên resource nội bộ như `aws_vpc.this`. Producer có thể thay đổi cách triển khai bên trong nếu vẫn duy trì contract.

### Không xuất nhiều dữ liệu hơn nhu cầu

Nếu consumer chỉ cần VPC ID, không cần xuất toàn bộ object VPC hoặc toàn bộ state. Dữ liệu công bố càng rộng thì consumer càng dễ phụ thuộc vào chi tiết nội bộ, đồng thời phạm vi thông tin bị lộ khi cấp quyền đọc càng lớn.

Ưu tiên output có ý nghĩa và kiểu ổn định. Với dữ liệu có quan hệ, có thể dùng object hoặc map với khóa logic ổn định. Tránh dùng vị trí phần tử trong list làm định danh nếu thứ tự không phải một phần của contract.

## 3. Cách 1: Công bố root output và đọc bằng `terraform_remote_state`

`terraform_remote_state` là data source cho phép một root module đọc root outputs từ state được lưu ở backend khác hoặc một state location khác. Producer cần khai báo output ở root module. Output chỉ nằm trong child module không tự động xuất hiện ở cấp root; root module phải re-export nếu muốn consumer đọc được.

### Producer: khai báo output ở root module

Giả sử network root module gọi child module:

```hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}
```

Trong root module `environments/production/network`, tạo `outputs.tf`:

```hcl
output "network_id" {
  description = "VPC ID được các stack cùng môi trường sử dụng"
  value       = module.network.network_id
}

output "private_subnet_ids" {
  description = "Subnet IDs theo khóa logic"
  value       = module.network.private_subnet_ids
}

output "network_contract_version" {
  description = "Phiên bản hợp đồng dữ liệu mạng"
  value       = 1
}
```

Các output này thuộc root module và được ghi vào state sau khi producer apply thành công. `terraform_remote_state` đọc root outputs của state đó.

### Consumer: cấu hình remote state data source

Trong application root module:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "platform/production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Consumer sử dụng output:

```hcl
module "application" {
  source = "../../modules/application"

  network_id = data.terraform_remote_state.network.outputs.network_id
  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

`config` phải phù hợp với backend mà producer sử dụng. Ví dụ trên chỉ minh họa S3 backend; backend khác có cấu trúc cấu hình riêng. Credential để đọc state cần được cấp từ môi trường chạy theo chính sách bảo mật.

### Đọc contract object

Nếu producer xuất một object duy nhất:

```hcl
output "network_contract" {
  value = {
    contract_version = 1
    environment      = var.environment
    vpc_id           = module.network.network_id
    subnet_ids       = module.network.private_subnet_ids
  }
}
```

Consumer có thể tham chiếu:

```hcl
locals {
  network_contract = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network_contract.subnet_ids["app_a"]
}
```

Object giúp nhóm các giá trị liên quan, nhưng vẫn cần quản lý schema. Khi đổi tên trường, kiểu dữ liệu hoặc ý nghĩa, consumer có thể bị ảnh hưởng.

## 4. Giới hạn bảo mật của `terraform_remote_state`

Đây là điểm quan trọng nhất khi lựa chọn remote state làm kênh chia sẻ: data source chỉ cung cấp giao diện truy cập các root outputs trong Terraform, nhưng quyền truy cập backend thường cho phép đọc toàn bộ snapshot state.

State có thể chứa:

- Thuộc tính resource và data source.
- Giá trị biến hoặc output nhạy cảm.
- ID, ARN, endpoint và thông tin nội bộ.
- Giá trị secret mà provider/resource đã lưu trong state.
- Metadata và các thuộc tính khác không được công bố trong output.

Đánh dấu output bằng `sensitive = true` giúp che giá trị trong một số đầu ra CLI. Nó không mã hóa state và không làm cho giá trị biến mất khỏi state. Vì vậy, không coi `terraform_remote_state` là cơ chế phân quyền theo từng output.

### Khi nào remote state phù hợp?

Có thể cân nhắc khi:

- Producer và consumer thuộc cùng một tổ chức hoặc ranh giới tin cậy.
- Consumer được phép đọc toàn bộ state snapshot theo chính sách.
- State không chứa dữ liệu vượt quá mức consumer được phép truy cập.
- Các stack cần chia sẻ một số output tương đối ổn định.
- Quy trình triển khai có thể bảo đảm producer được apply trước consumer.

### Khi nào nên chọn cơ chế khác?

Tránh dùng remote state chỉ để chia sẻ một giá trị khi:

- Consumer chỉ được phép đọc một vài thông tin công khai nhưng không được đọc toàn bộ state.
- State chứa secret hoặc dữ liệu nhạy cảm của nhiều resource không liên quan.
- Producer và consumer thuộc các nhóm hoặc tài khoản có ranh giới bảo mật khác nhau.
- Dữ liệu cần được tiêu thụ bởi ứng dụng runtime hoặc hệ thống không dùng Terraform.
- Dữ liệu cần lifecycle, ACL, audit hoặc versioning độc lập với state.

Trong các trường hợp này, hãy công bố giá trị cần thiết qua dịch vụ được thiết kế cho mục đích chia sẻ dữ liệu.

## 5. Cách 2: Công bố dữ liệu qua Parameter Store hoặc configuration store

Parameter Store phù hợp với các giá trị cấu hình có tên ổn định như VPC ID, subnet ID, endpoint, feature setting hoặc tên tài nguyên. Producer tạo hoặc cập nhật parameter; consumer đọc bằng data source hoặc ứng dụng đọc tại runtime.

Ví dụ AWS Systems Manager Parameter Store:

### Producer: công bố VPC ID

```hcl
resource "aws_ssm_parameter" "network_vpc_id" {
  name        = "/platform/production/network/vpc-id"
  description = "VPC ID do network stack công bố"
  type        = "String"
  value       = module.network.network_id
}
```

Producer sở hữu parameter này. Quyền tạo/cập nhật thuộc producer role; consumer chỉ cần quyền đọc parameter tương ứng.

### Consumer: đọc VPC ID

```hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/production/network/vpc-id"
}

module "application" {
  source = "../../modules/application"

  network_id = data.aws_ssm_parameter.network_vpc_id.value
}
```

Consumer không cần quyền đọc Terraform state của network stack. IAM có thể giới hạn quyền `ssm:GetParameter` vào đúng parameter path.

### Tổ chức tên parameter

Tên nên phản ánh môi trường, hệ thống, capability và thuộc tính:

```text
/platform/dev/network/vpc-id
/platform/staging/network/vpc-id
/platform/production/network/vpc-id
/platform/production/application/service-endpoint
```

Quy ước tên là một phần contract. Nếu đổi path, cần có giai đoạn chuyển đổi để consumer cập nhật trước khi xóa parameter cũ.

### Lưu ý về tính nhất quán

Parameter Store chỉ phản ánh giá trị đã được producer ghi thành công. Nếu VPC vừa được thay thế nhưng parameter chưa được cập nhật, consumer có thể đọc ID cũ. Hãy bảo đảm parameter được cập nhật trong cùng quy trình release với producer, rồi mới cho consumer plan/apply.

Nếu parameter được quản lý bằng Terraform, resource parameter thuộc state producer. Consumer chỉ dùng data source để đọc. Không khai báo cùng một parameter resource trong cả hai state.

## 6. Cách 3: Dùng DNS hoặc service discovery cho endpoint

Khi dữ liệu cần chia sẻ là endpoint của dịch vụ, DNS hoặc service discovery thường phù hợp hơn việc truyền địa chỉ IP hoặc hostname nội bộ qua remote state.

Ví dụ producer quản lý DNS record:

```hcl
resource "aws_route53_record" "application" {
  zone_id = var.private_zone_id
  name    = "application.internal.example.com"
  type    = "CNAME"
  ttl     = 60
  records = [aws_lb.application.dns_name]
}
```

Consumer có thể dùng hostname đã được công bố trong cấu hình:

```hcl
variable "application_hostname" {
  type    = string
  default = "application.internal.example.com"
}
```

Hoặc dùng data source DNS phù hợp với provider để truy vấn thông tin khi plan cần biết. Ứng dụng runtime thường chỉ cần hostname và có thể phân giải DNS theo cơ chế cập nhật endpoint mà không cần Terraform state của producer.

### Khi nào DNS phù hợp?

- Endpoint cần ổn định trong khi địa chỉ IP phía sau có thể thay đổi.
- Nhiều ứng dụng hoặc hệ thống cần truy cập cùng một service.
- Việc phân giải endpoint nên diễn ra ở runtime.
- Nhóm muốn quản lý routing, failover hoặc health-based discovery ở một lớp chuyên dụng.

DNS không phải kho lưu trữ cho mọi loại metadata. Không đưa secret, token hoặc cấu hình phức tạp vào tên record. Cần xác định TTL, private/public zone, quyền cập nhật record và cách xử lý khi service chưa sẵn sàng.

## 7. Cách 4: Dùng secret manager cho dữ liệu bí mật

Không nên chia sẻ password, token hoặc private key qua output thông thường hoặc `terraform_remote_state`. State và saved plan có thể lưu dữ liệu nhạy cảm, còn quyền đọc backend thường rộng hơn quyền đọc một secret cụ thể.

Với AWS Secrets Manager, producer có thể tạo secret metadata và công bố ARN:

```hcl
resource "aws_secretsmanager_secret" "database" {
  name        = "/platform/production/database/application"
  description = "Secret runtime cho application database"
}

output "database_secret_arn" {
  description = "ARN của secret database"
  value       = aws_secretsmanager_secret.database.arn
}
```

Consumer có thể đọc metadata để lấy ARN:

```hcl
data "aws_secretsmanager_secret" "database" {
  name = "/platform/production/database/application"
}

output "database_secret_arn" {
  value = data.aws_secretsmanager_secret.database.arn
}
```

Ứng dụng nên lấy secret value khi runtime bằng identity riêng có quyền đọc đúng secret. Nếu Terraform đọc secret value qua data source và đưa nó vào resource argument, giá trị có thể xuất hiện trong state hoặc plan tùy schema provider và resource. Cần tránh đưa bí mật vào Terraform nếu ứng dụng có thể lấy trực tiếp từ secret manager.

### Phân quyền secret

- Producer tạo secret, quản lý rotation và policy.
- Consumer nhận ARN hoặc tên secret.
- Runtime identity chỉ có quyền đọc secret cụ thể.
- Người duyệt plan không cần quyền đọc secret value nếu không phục vụ mục tiêu review.
- Audit log theo dõi hoạt động đọc, cập nhật và rotation.

`sensitive = true` chỉ hạn chế hiển thị trong Terraform; nó không thay thế secret manager, IAM policy hoặc mã hóa.

## 8. Cách 5: Công bố artifact hoặc manifest có version

Với dữ liệu cần được promote qua pipeline hoặc nhiều công cụ, có thể công bố manifest dạng JSON/YAML vào artifact store hoặc object storage có kiểm soát quyền. Manifest mô tả contract và các giá trị không nhạy cảm mà consumer cần.

Ví dụ manifest:

```json
{
  "schema_version": 1,
  "environment": "production",
  "network": {
    "vpc_id": "vpc-0123456789abcdef0",
    "private_subnet_ids": {
      "app_a": "subnet-0123456789abcdef0",
      "app_b": "subnet-0abcdef0123456789"
    }
  },
  "published_by": "network-stack",
  "release": "network-2026.11.30.3"
}
```

Manifest nên được tạo sau khi producer apply thành công và kiểm tra trạng thái. Consumer tải đúng phiên bản manifest đã được phê duyệt. Không đưa secret hoặc raw state vào manifest.

### Ưu điểm

- Tách dữ liệu công bố khỏi cấu trúc state.
- Có thể version hóa và lưu lịch sử phát hành.
- Consumer có thể đọc mà không cần quyền truy cập backend state.
- Phù hợp cho pipeline cần artifact bất biến gắn với một release.
- Có thể xác thực schema trước khi consumer sử dụng.

### Những điểm cần kiểm soát

- Ai có quyền ghi và đọc manifest?
- Manifest được gắn với environment, commit và release nào?
- Làm sao ngăn consumer dùng nhầm manifest cũ?
- Khi schema thay đổi, consumer xử lý version mới ra sao?
- Artifact có thời hạn lưu và audit log không?
- Có xác thực tính toàn vẹn hoặc chữ ký artifact theo yêu cầu không?

Artifact store không tự động là configuration registry. Cần quy định rõ đường dẫn, version, schema, retention và nguồn phát hành có thẩm quyền.

## 9. So sánh các cơ chế trao đổi dữ liệu

| Cơ chế | Dữ liệu phù hợp | Quyền truy cập | Điểm cần chú ý |
| --- | --- | --- | --- |
| `terraform_remote_state` | Root outputs giữa các stack Terraform cùng ranh giới tin cậy | Thường cần quyền đọc toàn bộ state snapshot | Không phân quyền theo từng output; có thể lộ dữ liệu nhạy cảm trong state. |
| Parameter Store/config store | ID, endpoint, tên, cấu hình nhỏ có path ổn định | Có thể giới hạn quyền đọc theo parameter/path | Cần cập nhật đồng bộ và quản lý version/path. |
| DNS/service discovery | Hostname, endpoint dịch vụ | Quyền đọc DNS hoặc discovery registry | Phù hợp cho runtime discovery; cần TTL và health/failover semantics. |
| Secret manager | Password, token, key và secret runtime | Quyền đọc secret cụ thể theo identity | Không nên đưa secret value vào state/plan nếu tránh được. |
| Artifact/manifest versioned | Contract nhiều trường, release metadata | Quyền theo artifact/version | Cần schema, version, integrity và retention. |
| API/registry nội bộ | Metadata có lifecycle hoặc truy vấn phức tạp | API identity và policy | Cần quản lý availability, schema và compatibility. |

Không có cơ chế duy nhất phù hợp cho mọi dữ liệu. Hãy chọn theo nguyên tắc: chia sẻ ít nhất có thể, dùng đúng hệ thống cho đúng loại dữ liệu và giới hạn quyền ở mức cần thiết.

## 10. Dependency giữa các state không nằm trong một Terraform graph

Terraform xây dependency graph trong phạm vi một lần chạy root module. Nếu application state đọc `network_id` từ network state, Terraform biết application phụ thuộc vào giá trị đã đọc nhưng không tự biết rằng network pipeline phải apply trước application pipeline.

Quan hệ giữa các state cần được điều phối ở cấp hệ thống:

```mermaid
flowchart TD
    A[Network pipeline] --> B[Apply network state]
    B --> C[Publish network contract]
    C --> D[Application pipeline reads contract]
    D --> E[Plan application state]
    E --> F[Review and approval]
    F --> G[Apply application state]
```

Nếu producer chưa apply, consumer có thể đọc output cũ, parameter cũ hoặc không tìm thấy dữ liệu. Vì vậy, pipeline nên mô tả thứ tự phụ thuộc và điều kiện readiness rõ ràng.

### Không dùng `depends_on` để nối hai Terraform state

`depends_on` chỉ mô tả dependency giữa resource/module trong cùng một cấu hình graph. Không thể dùng nó để yêu cầu một root module khác chạy apply trước. Quan hệ cross-state cần được điều phối bằng pipeline, orchestration tool, release process hoặc một hệ thống công bố có trạng thái.

### Thứ tự triển khai

Một thứ tự thường gặp:

1. Apply network producer.
2. Kiểm tra VPC/subnet đã sẵn sàng và publish contract.
3. Consumer đọc contract mới và tạo plan.
4. Review plan consumer.
5. Apply consumer.
6. Kiểm tra service và ghi nhận release dependency.

Nếu consumer có thể hoạt động với phiên bản contract trước đó, cần xác định rõ tương thích. Nếu thay đổi producer phá vỡ consumer, phải phối hợp migration theo giai đoạn thay vì apply producer trước rồi mới phát hiện consumer không tương thích.

## 11. Tránh dependency cycle giữa các state

Một thiết kế nguy hiểm là state A cần output của state B trong khi state B lại cần output của state A. Khi đó không có thứ tự triển khai tuyến tính rõ ràng.

Ví dụ:

- Network state cần application endpoint để tạo route hoặc policy.
- Application state lại cần subnet ID từ network state.

Nếu cả hai phụ thuộc lẫn nhau, pipeline có thể rơi vào vòng lặp: không thể apply A trước vì thiếu B, cũng không thể apply B trước vì thiếu A.

### Cách xử lý

- Tách phần nền tảng ít phụ thuộc thành state riêng, ví dụ network base.
- Đưa giá trị dùng chung vào một contract trung gian có vòng đời độc lập.
- Thay phụ thuộc hai chiều bằng một chiều nếu có thể.
- Dùng DNS/service discovery để trao đổi endpoint runtime thay vì tham chiếu chéo state.
- Chia resource theo ownership đúng, không tách state chỉ theo nhóm người dùng nếu các resource phụ thuộc chặt.

Hãy vẽ dependency giữa các state trước khi chia nhỏ root module. Mục tiêu là giảm blast radius nhưng vẫn giữ đồ thị triển khai có hướng rõ ràng.

## 12. Dữ liệu stale và cập nhật contract

Consumer thường đọc giá trị được publish ở lần apply gần nhất của producer. Giá trị đó có thể stale nếu producer đã thay đổi hạ tầng nhưng chưa cập nhật contract, hoặc consumer plan trước khi producer release mới.

Ví dụ, producer thay subnet cũ bằng subnet mới nhưng parameter store vẫn giữ subnet ID cũ. Consumer plan có thể đề xuất tạo workload vào subnet đã bị xóa hoặc không còn phù hợp.

### Xác định freshness

Contract có thể chứa metadata:

```hcl
output "network_contract" {
  value = {
    schema_version = 1
    environment    = var.environment
    vpc_id         = module.network.network_id
    published_at   = timestamp()
  }
}
```

Trong thực tế, timestamp được tạo trong Terraform có thể thay đổi theo lần đánh giá và làm phát sinh diff tùy cách dùng. Với release metadata, thường tốt hơn nếu pipeline truyền commit SHA, release ID hoặc timestamp phát hành bất biến sau khi apply. Không nên dùng `timestamp()` trong output như một dấu hiệu freshness nếu nó khiến mỗi plan đều thay đổi.

Consumer có thể kiểm tra:

- Môi trường trong contract có khớp không.
- Schema version có được hỗ trợ không.
- Producer release có được phê duyệt không.
- Resource ID còn tồn tại và thuộc đúng account/region không.
- Contract có nằm trong thời hạn freshness theo yêu cầu không.

### Publish sau khi producer apply thành công

Không công bố ID dự kiến trước khi resource được tạo thành công. Output từ Terraform có thể unknown trước apply; parameter hoặc manifest nên được cập nhật sau khi producer state đã ghi nhận kết quả. Pipeline cần dừng nếu apply thất bại hoặc post-check không đạt.

### Xử lý breaking change

Khi contract cần đổi tên hoặc kiểu dữ liệu:

1. Tăng schema version hoặc thêm trường mới mà vẫn giữ trường cũ.
2. Cập nhật consumer để hiểu cả phiên bản chuyển tiếp nếu cần.
3. Deploy consumer tương thích.
4. Promote producer công bố trường mới.
5. Xác minh mọi consumer đã chuyển.
6. Ngừng công bố trường cũ theo lộ trình deprecation.

Không xóa ngay một output hoặc parameter đang được consumer production sử dụng.

## 13. Quản lý quyền truy cập theo producer và consumer

Quyền đọc dữ liệu cần phản ánh đúng loại dữ liệu và mục đích sử dụng.

### Với `terraform_remote_state`

Consumer cần quyền đọc backend state. Vì quyền này có thể cho phép đọc toàn bộ state snapshot, chỉ dùng khi consumer thuộc cùng ranh giới tin cậy và được phép xem tất cả dữ liệu trong state. Không cấp quyền đọc state production rộng chỉ để lấy một VPC ID nếu có thể công bố VPC ID qua parameter hoặc registry.

### Với Parameter Store

- Producer có quyền tạo/cập nhật các parameter thuộc namespace của mình.
- Consumer có quyền đọc đúng parameter path cần thiết.
- Quyền ghi và xóa parameter được tách khỏi quyền đọc.
- Có audit log và policy bảo vệ namespace production.

### Với DNS/service discovery

- Chỉ owner service hoặc pipeline được phép cập nhật record/registration.
- Consumer được quyền truy vấn tên dịch vụ cần thiết.
- Không cho mọi consumer thay đổi record của dịch vụ khác.

### Với secret manager

- Producer/secret owner quản lý secret và rotation.
- Consumer runtime identity chỉ đọc secret cần thiết.
- Người review plan không cần quyền đọc secret value.
- Không công bố secret value trong output hoặc manifest.

### Với artifact/manifest

- Producer pipeline có quyền publish version mới.
- Consumer pipeline chỉ đọc release đã được phê duyệt.
- Artifact có integrity check, version và retention.
- Không cho consumer ghi đè manifest của producer.

## 14. Ví dụ tổng hợp: network state công bố subnet cho application state

Giả sử network state tạo VPC và private subnets. Application state cần VPC ID và subnet ID để tạo workload.

### Phía network producer

```hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

output "network_contract" {
  value = {
    schema_version = 1
    environment    = var.environment
    vpc_id         = aws_vpc.this.id
    private_subnet_ids = {
      for key, subnet in aws_subnet.private : key => subnet.id
    }
  }
}
```

### Phía application consumer dùng remote state

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "platform/production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  network = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network.private_subnet_ids["app_a"]

  tags = {
    Environment = local.network.environment
  }
}
```

Trước khi dùng, consumer cần kiểm tra contract version và environment. Nếu có nhiều môi trường, backend key phải được cấu hình theo đúng môi trường, không hard-code nhầm production vào root module staging.

### Thứ tự pipeline

1. Network pipeline chạy plan, review và apply.
2. Pipeline xác minh VPC và subnet tồn tại.
3. Network state được cập nhật; root outputs phản ánh ID hiện tại.
4. Application pipeline đọc state mới, tạo plan và review.
5. Application apply sau approval.
6. Post-check xác nhận instance nằm trong đúng subnet và service hoạt động.

Nếu network apply thay subnet hoặc backend key, application cần plan mới. Không dùng saved plan application được tạo trước thay đổi producer.

## 15. Ví dụ thay remote state bằng Parameter Store

Nếu consumer không được phép đọc toàn bộ network state, producer có thể publish các giá trị cần thiết vào Parameter Store.

Producer:

```hcl
resource "aws_ssm_parameter" "network_vpc_id" {
  name  = "/platform/production/network/vpc-id"
  type  = "String"
  value = aws_vpc.this.id
}

resource "aws_ssm_parameter" "application_subnet_a" {
  name  = "/platform/production/network/subnets/app-a"
  type  = "String"
  value = aws_subnet.private["app_a"].id
}
```

Consumer:

```hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/production/network/vpc-id"
}

data "aws_ssm_parameter" "application_subnet_a" {
  name = "/platform/production/network/subnets/app-a"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_ssm_parameter.application_subnet_a.value
}
```

Consumer có thể được cấp quyền đọc hai parameter cụ thể thay vì quyền đọc state snapshot. Nếu cần VPC ID để tạo security group hoặc kiểm tra policy, có thể đọc parameter tương ứng.

Parameter vẫn cần được publish và cập nhật sau producer apply. Nếu producer xóa subnet, pipeline phải xử lý parameter cũ và consumer dependency theo thứ tự. Không để parameter cũ tiếp tục được hiểu là subnet hợp lệ.

## 16. Kiểm thử hợp đồng trao đổi dữ liệu

Cross-state contract nên được kiểm thử ở cả producer và consumer.

### Kiểm tra phía producer

- Output hoặc parameter có tên và kiểu đúng contract không?
- Giá trị có thuộc đúng environment/account/region không?
- Output chỉ công bố dữ liệu cần thiết không?
- Có secret hoặc thuộc tính nhạy cảm không cần thiết không?
- Publish chỉ xảy ra sau khi resource sẵn sàng không?
- Schema version và release metadata có hợp lệ không?

### Kiểm tra phía consumer

- Consumer đọc đúng backend key, parameter path hoặc artifact version không?
- Contract version có nằm trong dải được hỗ trợ không?
- Các trường bắt buộc có tồn tại và đúng kiểu không?
- Resource ID có thể truy cập bằng provider identity của consumer không?
- Khi dữ liệu chưa tồn tại hoặc stale, pipeline có dừng với lỗi rõ ràng không?
- Consumer có vô tình khai báo lại resource producer đang sở hữu không?

### Kiểm tra tích hợp

Có thể tạo fixture hoặc môi trường test để:

1. Apply producer stack trong một account/môi trường test.
2. Xác minh output hoặc publication record.
3. Chạy consumer plan với quyền chỉ đọc contract.
4. Kiểm tra consumer dùng đúng ID và dependency.
5. Thay đổi contract theo phiên bản mới để kiểm tra tương thích.
6. Xóa fixture theo quy trình và xác minh không còn resource hoặc publication record mồ côi.

Không cần dùng production state để kiểm tra hợp đồng. Ưu tiên fixture cô lập và dữ liệu giả lập.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `terraform_remote_state` không tìm thấy output | Producer chưa khai báo root output hoặc chỉ khai báo trong child module. | Re-export output ở root module và apply producer. |
| Consumer không đọc được remote state | Sai backend config, key, workspace hoặc credential. | Đối chiếu backend location và quyền đọc state. |
| Consumer đọc được state nhưng không nên có quyền đó | Remote state cấp quyền rộng hơn nhu cầu dữ liệu. | Publish giá trị qua Parameter Store, registry hoặc API có ACL hẹp hơn. |
| Consumer dùng ID cũ | Producer đã thay đổi resource nhưng chưa publish contract mới. | Điều phối publish sau apply và tạo plan consumer mới. |
| Consumer plan trước producer | Pipeline không thể hiện thứ tự phụ thuộc giữa hai state. | Thêm pipeline dependency hoặc release orchestration. |
| Contract đổi tên làm consumer lỗi | Breaking change không có giai đoạn deprecation. | Thêm trường mới, migrate consumer rồi mới xóa trường cũ. |
| Hai state cùng quản lý một resource | Ownership không rõ ràng. | Chọn một producer/state owner và để consumer chỉ đọc dữ liệu. |
| Dependency cycle giữa stack | Hai state phụ thuộc dữ liệu lẫn nhau. | Tách contract trung gian hoặc thiết kế lại dependency một chiều. |
| Secret xuất hiện trong state hoặc plan | Secret value được đọc/đưa vào Terraform resource hoặc output. | Dùng secret manager runtime, chỉ chia sẻ ARN/reference và bảo vệ state. |
| Parameter/manifest còn sót sau khi resource bị xóa | Lifecycle công bố không gắn với producer teardown. | Xác định owner, cleanup order và kiểm tra consumer trước khi xóa. |

## 18. Quy trình vận hành trao đổi dữ liệu giữa các state

1. **Xác định producer:** state hoặc dịch vụ nào sở hữu dữ liệu và chịu trách nhiệm cập nhật?
2. **Xác định consumer:** những stack hoặc ứng dụng nào cần sử dụng dữ liệu?
3. **Phân loại dữ liệu:** public metadata, internal configuration hay secret?
4. **Chọn kênh công bố:** remote state, parameter store, DNS, secret manager, API hoặc artifact.
5. **Định nghĩa contract:** tên, kiểu, schema version, môi trường, quyền và lifecycle.
6. **Cấu hình quyền:** producer được ghi, consumer chỉ đọc phạm vi cần thiết.
7. **Điều phối release:** producer apply và publish trước khi consumer plan.
8. **Kiểm tra freshness:** xác minh version/release và resource ID còn hợp lệ.
9. **Plan consumer:** tạo plan mới sau khi contract cập nhật.
10. **Review và apply:** thực hiện theo approval và state locking của consumer.
11. **Theo dõi:** audit publication, lỗi đọc, contract version và consumer adoption.
12. **Deprecate:** chuyển consumer trước khi loại bỏ field/path/version cũ.

## 19. Checklist thiết kế

**Ownership và contract**

- Producer sở hữu dữ liệu đã được xác định chưa?
- Consumer chỉ đọc dữ liệu và không quản lý lại resource của producer chưa?
- Contract có tên, kiểu, ý nghĩa, version và môi trường rõ ràng không?
- Output chỉ công bố dữ liệu consumer thực sự cần không?

**Bảo mật**

- Consumer có cần quyền đọc toàn bộ remote state không?
- Có thể thay remote state bằng parameter, registry hoặc API có ACL hẹp hơn không?
- Secret value có được giữ trong secret manager và lấy ở runtime không?
- Backend, parameter, artifact và log có quyền truy cập phù hợp không?

**Điều phối và freshness**

- Producer có apply và publish trước consumer không?
- Contract có release/version metadata không?
- Consumer có kiểm tra schema version và environment không?
- Saved plan consumer có được tạo lại sau khi producer thay đổi không?
- Có dependency cycle giữa các state không?

**Vòng đời**

- Ai cập nhật và xóa output/parameter/record?
- Consumer được thông báo khi contract thay đổi bằng cách nào?
- Có deprecation window và migration plan không?
- Có cleanup publication record khi resource bị xóa không?

## Kết luận

Các Terraform state độc lập có thể trao đổi dữ liệu qua root outputs và `terraform_remote_state`, hoặc qua cơ chế công bố phù hợp với loại dữ liệu như Parameter Store, DNS/service discovery, secret manager và manifest versioned. Remote state thuận tiện nhưng quyền đọc backend thường rộng hơn một vài output; không dùng nó để chia sẻ secret hoặc vượt ranh giới bảo mật. Hãy xác định producer/consumer, công bố contract tối thiểu có version, giới hạn quyền đọc, điều phối producer trước consumer và tạo plan mới khi dữ liệu thay đổi. Cách làm này giữ ownership state rõ ràng trong khi các stack vẫn phối hợp được qua những giao diện ổn định.
