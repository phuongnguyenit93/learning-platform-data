# Tránh hard-code thông tin môi trường, thông tin xác thực và định danh thay đổi

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Nhận diện các giá trị phụ thuộc môi trường, bí mật và định danh có thể thay đổi đang bị hard-code trong cấu hình Terraform.
- Chọn đúng cơ chế để truyền cấu hình: input variable, `*.tfvars`, biến môi trường, local value, output hoặc data source.
- Tách cấu hình dùng chung khỏi cấu hình dev, staging và production mà vẫn giữ module có giao diện rõ ràng.
- Cung cấp thông tin xác thực an toàn bằng danh tính ngắn hạn hoặc secret manager, đồng thời hiểu dữ liệu nhạy cảm có thể xuất hiện trong state.
- Dùng định danh ổn định và tham chiếu tài nguyên qua dependency graph để giảm lỗi khi môi trường thay đổi.
- Kiểm tra cấu hình để phát hiện giá trị hard-code, sai tài khoản, sai vùng và thay đổi định danh ngoài dự kiến.

## Hard-code gây ra vấn đề gì?

Hard-code là đưa một giá trị cụ thể trực tiếp vào cấu hình ở nơi đáng lẽ cần một tham số có thể thay đổi. Ví dụ, module tạo máy ảo luôn dùng một subnet ID của production, một region cố định hoặc một access key được ghi ngay trong file `.tf`.

Một số giá trị cố định là hợp lý: tên thuộc tính, cổng giao thức theo thiết kế, nhãn mặc định hoặc hằng số nghiệp vụ thực sự không đổi. Rủi ro xuất hiện khi giá trị phụ thuộc môi trường, tài khoản, vùng, người dùng, vòng đời tài nguyên hoặc bí mật lại bị gắn chặt vào mã nguồn.

Hard-code các giá trị này tạo ra một số vấn đề:

- **Khó tái sử dụng:** cùng module không thể triển khai cho nhiều môi trường nếu phải sửa nội dung module mỗi lần.
- **Sai môi trường:** một giá trị production có thể vô tình được dùng trong dev, hoặc ngược lại.
- **Khó review:** thay đổi cấu hình nhỏ có thể ẩn một ID, endpoint hay quyền truy cập khác với ý định.
- **Rò rỉ bí mật:** credential trong repository có thể xuất hiện trong lịch sử Git, log CI hoặc bản sao của file.
- **Tham chiếu mong manh:** ID được chép thủ công có thể đổi sau khi resource bị thay thế, gây lỗi hoặc liên kết nhầm tài nguyên.
- **Khó khôi phục và kiểm toán:** người vận hành không biết giá trị nào là nguồn chính xác, ai cập nhật và môi trường nào đang sử dụng.

Thiết kế tốt đưa giá trị thay đổi ra thành đầu vào có tên, có kiểu, có kiểm tra và được cấp từ một nguồn có thẩm quyền. Với tài nguyên được Terraform quản lý, nên tham chiếu trực tiếp output hoặc thuộc tính của resource để Terraform xây dựng dependency graph.

## Phân loại giá trị trước khi chọn cách quản lý

Không phải mọi giá trị nên được xử lý giống nhau. Hãy xác định giá trị thuộc nhóm nào trước khi quyết định vị trí lưu và cách truyền.

| Nhóm giá trị | Ví dụ | Cách quản lý thường phù hợp |
|---|---|---|
| Cấu hình theo môi trường | Region, project, account, CIDR, kích thước máy, số replica | Input variable và file `*.tfvars` theo môi trường |
| Bí mật và thông tin xác thực | API token, mật khẩu database, private key | Danh tính ngắn hạn, OIDC, credential chain hoặc secret manager |
| Định danh tài nguyên được Terraform tạo | VPC ID, subnet ID, security group ID, database endpoint | Tham chiếu resource, module output hoặc remote state có kiểm soát |
| Định danh do hệ thống ngoài quản lý | AMI/image ID, hosted zone ID, KMS key ID, tên secret | Data source, input variable có kiểm tra hoặc registry cấu hình được quản lý |
| Giá trị dẫn xuất | Tên tài nguyên, tag chuẩn, prefix, tên DNS | `locals` tính từ input đã xác thực |
| Hằng số thực sự ổn định | Protocol, port chuẩn theo hợp đồng, nhãn kỹ thuật cố định | Hằng số trong module hoặc biến có default nếu cần ghi đè |

Một chuỗi nhìn giống ID chưa chắc là định danh ổn định. Ví dụ, subnet ID thường khác giữa hai tài khoản và có thể đổi khi tái tạo mạng. Ngược lại, một mã phân loại hoặc cổng giao thức theo chuẩn có thể giữ nguyên qua nhiều môi trường. Hãy quản lý theo ý nghĩa và vòng đời của giá trị, không chỉ theo kiểu dữ liệu.

## Dùng input variable cho cấu hình có thể thay đổi

Input variable tạo giao diện rõ ràng giữa module và nơi gọi module. Module khai báo tên, kiểu, mô tả, giá trị mặc định nếu có và các quy tắc validation.

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "region" {
  description = "Vùng triển khai"
  type        = string
}

variable "instance_type" {
  description = "Loại máy cho workload"
  type        = string
  default     = "small"
}

variable "private_subnet_ids" {
  description = "Các subnet riêng được chọn cho workload"
  type        = list(string)
}
```

Module sử dụng `var.environment`, `var.region` và các biến khác thay vì chèn giá trị cụ thể vào nhiều resource. Validation giúp từ chối input không hợp lệ sớm. Với các điều kiện liên quan nhiều biến hoặc thuộc tính từ data source, có thể dùng precondition/postcondition hoặc kiểm tra ở pipeline tùy trường hợp.

Không nên tạo biến cho mọi hằng số nhỏ. Nếu một giá trị là một phần cố định của hợp đồng module và không có lý do cần thay đổi, giữ nó trong module có thể làm giao diện đơn giản hơn. Mục tiêu là biến hóa những gì thực sự thay đổi và xác thực chúng ở ranh giới.

### Chọn giá trị theo môi trường bằng tfvars

Có thể đặt các giá trị không bí mật theo từng môi trường trong file riêng:

```text
environments/
  dev/
    terraform.tfvars
  staging/
    terraform.tfvars
  production/
    terraform.tfvars
modules/
  application/
  network/
```

Ví dụ `environments/dev/terraform.tfvars`:

```hcl
environment         = "dev"
region              = "ap-southeast-1"
instance_type       = "small"
private_subnet_ids  = ["subnet-dev-a", "subnet-dev-b"]
```

Ví dụ `environments/production/terraform.tfvars`:

```hcl
environment         = "production"
region              = "ap-southeast-1"
instance_type       = "large"
private_subnet_ids  = ["subnet-prod-a", "subnet-prod-b"]
```

Đây là các giá trị minh họa; ID thực tế cần được lấy từ output của stack mạng hoặc nguồn cấu hình đáng tin cậy. Nếu các subnet được tạo trong cùng một cấu hình, hãy tham chiếu trực tiếp `aws_subnet.private[*].id` hoặc output của module mạng thay vì chép ID vào tfvars.

Terraform tự động nạp `terraform.tfvars` và các file `*.auto.tfvars` trong thư mục làm việc. File khác có thể được truyền rõ ràng bằng `-var-file`. Cần quy định thứ tự và nguồn biến trong pipeline để tránh việc một file tự động nạp ghi đè ngoài dự kiến. File tfvars không phải kho bí mật: chỉ commit các giá trị không nhạy cảm và tuân theo chính sách repository.

Ví dụ pipeline có thể chọn file theo môi trường đã được phê duyệt:

```bash
terraform plan -var-file="environments/dev/terraform.tfvars" -out=dev.tfplan
terraform apply dev.tfplan
```

Không để tên môi trường do người dùng không tin cậy nhập tự do quyết định đường dẫn hoặc backend production. Pipeline cần ràng buộc môi trường, quyền phê duyệt và danh tính thực thi tương ứng.

## Tách module dùng chung khỏi cấu hình môi trường

Một module tái sử dụng nên nhận những đầu vào có ý nghĩa và trả về những output mà module gọi cần. Nó không nên tự đoán tài khoản, region hoặc ID resource của một môi trường cụ thể.

Ví dụ module ứng dụng:

```hcl
module "application" {
  source = "../../modules/application"

  environment        = var.environment
  instance_type      = var.instance_type
  private_subnet_ids = module.network.private_subnet_ids
}
```

Module mạng có thể cung cấp output:

```hcl
output "private_subnet_ids" {
  description = "ID của các subnet riêng"
  value       = aws_subnet.private[*].id
}
```

Tham chiếu `module.network.private_subnet_ids` tạo dependency giữa module ứng dụng và module mạng. Terraform biết cần tạo hoặc đọc các subnet trước khi sử dụng ID. Cách này an toàn hơn việc chép ID vào một file cấu hình khác rồi phải cập nhật thủ công khi mạng thay đổi.

Với các stack tách biệt, có thể dùng remote state hoặc một registry cấu hình được quản lý để trao đổi output. Remote state cần quyền đọc state nguồn, mà state có thể chứa nhiều dữ liệu nhạy cảm hơn output cần thiết. Nếu chỉ cần một vài thông tin công khai như subnet ID, cân nhắc xuất chúng qua parameter store, service catalog hoặc một giao diện dữ liệu hẹp hơn. Chỉ cấp quyền truy cập state khi phạm vi dữ liệu và quyền đọc đã được đánh giá.

### Tránh gắn cứng môi trường vào module

Không nên viết logic như sau trong module dùng chung:

```hcl
locals {
  subnet_id = "subnet-0prod123456"
  region    = "ap-southeast-1"
}
```

Module đó sẽ chỉ phù hợp với một môi trường. Thay vào đó, nhận giá trị qua input và để root module của từng môi trường kết nối đúng nguồn dữ liệu.

```hcl
locals {
  resource_prefix = "${var.environment}-${var.application_name}"
  common_tags = {
    Environment = var.environment
    Application = var.application_name
    ManagedBy   = "Terraform"
  }
}
```

Local value phù hợp để tính toán giá trị dẫn xuất từ input đã có. Nó không phải nơi lưu bí mật hoặc cơ chế tự động lấy thông tin môi trường.

## Quản lý region, account và project an toàn

Region, account ID và project ID là những giá trị có ảnh hưởng lớn. Một cấu hình hợp lệ nhưng chạy nhầm tài khoản có thể tạo, sửa hoặc xóa tài nguyên sai môi trường.

### Region và provider configuration

Provider có thể lấy region từ input variable hoặc biến môi trường theo cơ chế của provider. Ví dụ với AWS:

```hcl
variable "aws_region" {
  description = "AWS region của stack"
  type        = string
}

provider "aws" {
  region = var.aws_region
}
```

Root module của môi trường truyền region đã được phê duyệt. Với provider có alias, khai báo rõ từng vùng hoặc tài khoản và truyền provider phù hợp vào module con. Không để module con tự cấu hình credential hoặc chọn một tài khoản cố định.

```hcl
provider "aws" {
  alias  = "primary"
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}

module "replica" {
  source = "../../modules/replica"

  providers = {
    aws = aws.dr
  }
}
```

Ví dụ này minh họa việc chọn provider alias cho module; provider thực tế còn cần danh tính và quyền phù hợp ở tài khoản đích.

### Kiểm tra danh tính tài khoản trước khi thay đổi

Có thể dùng data source của provider để đọc danh tính hiện tại rồi kiểm tra với account ID mong đợi:

```hcl
data "aws_caller_identity" "current" {}

variable "expected_account_id" {
  description = "Account ID được phép triển khai"
  type        = string
}

resource "aws_s3_bucket" "application_logs" {
  bucket = "${var.environment}-${var.application_name}-logs"

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "AWS account hiện tại không khớp account được phê duyệt."
    }
  }
}
```

Precondition là một lớp kiểm tra bổ sung. Pipeline vẫn cần kiểm soát role, backend, workspace, account và phê duyệt theo môi trường. Nếu có nhiều provider alias, cần kiểm tra đúng danh tính tương ứng với provider quản lý resource đó.

## Tham chiếu định danh thay đổi thay vì chép ID

Một resource ID thường được sinh ra khi tạo tài nguyên và có thể đổi khi resource bị thay thế, di chuyển hoặc dựng lại ở môi trường khác. Nếu resource thuộc cùng Terraform graph, tham chiếu trực tiếp thuộc tính của resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  count      = length(var.private_subnet_cidrs)
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidrs[count.index]
}

resource "aws_security_group" "application" {
  name   = "${var.environment}-application"
  vpc_id = aws_vpc.main.id
}
```

`aws_subnet.private` và `aws_security_group.application` phụ thuộc vào VPC thông qua tham chiếu `aws_vpc.main.id`. Khi VPC được thay thế, Terraform có thể lập kế hoạch cho các resource phụ thuộc theo đồ thị. Không cần chép VPC ID vào cấu hình từng resource.

Với tài nguyên do hệ thống khác quản lý, dùng data source để tra cứu theo thuộc tính ổn định đã được xác định. Ví dụ, tìm AMI theo owner và filter có thể phù hợp hơn việc giữ một AMI ID cố định qua mọi vùng. Tuy nhiên, filter phải đủ chặt để kết quả không bất ngờ thay đổi. Nếu cần triển khai tái lập chính xác, có thể truyền image ID đã được phê duyệt như input theo từng vùng và kiểm tra owner/metadata.

### Dùng for_each với khóa ổn định

Khi quản lý nhiều đối tượng, khóa của `for_each` trở thành một phần của resource address trong state. Dùng khóa có ý nghĩa và ổn định giúp thêm/bớt phần tử mà không làm các instance khác bị đánh số lại.

```hcl
variable "subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))
}

resource "aws_subnet" "private" {
  for_each = var.subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
  tags = {
    Name = "${var.environment}-private-${each.key}"
  }
}
```

Ví dụ input có các khóa `az-a` và `az-b`. Resource address sẽ là `aws_subnet.private["az-a"]` và `aws_subnet.private["az-b"]`. Nếu dùng `count` với danh sách rồi chèn phần tử vào đầu danh sách, index của các phần tử sau có thể đổi và gây nhiều thay đổi state hơn mong muốn. Chọn `count` khi vị trí/index thực sự là định danh phù hợp; chọn `for_each` khi phần tử có khóa ổn định.

Không dùng một tên có vẻ ổn định nhưng thực chất phụ thuộc thứ tự không xác định của API. Hãy chuẩn hóa input và chọn khóa phản ánh danh tính logic của đối tượng.

## Không hard-code thông tin xác thực

Thông tin xác thực là trường hợp rủi ro cao nhất của hard-code. Không ghi access key, secret key, mật khẩu, token, private key hoặc kubeconfig chứa credential trực tiếp vào:

- File `.tf`, `*.tfvars`, module example hoặc file cấu hình commit vào Git.
- `locals`, output hoặc giá trị `default` của variable.
- `user_data`, cloud-init, provisioner command hoặc metadata có thể đọc lại từ API.
- URL có username/password hoặc query parameter chứa token.
- Lệnh CLI được ghi vào log pipeline hoặc script có lịch sử lưu trữ rộng.

Credential đã commit cần được xem là có khả năng đã lộ. Xóa dòng khỏi commit mới không xóa nó khỏi lịch sử Git, bản clone, cache hoặc artifact. Cần thu hồi/rotate credential, kiểm tra audit log và xử lý lịch sử repository theo quy trình bảo mật của tổ chức.

### Ưu tiên danh tính ngắn hạn

Với CI/CD, ưu tiên federation/OIDC hoặc cơ chế danh tính workload của nền tảng để runner nhận credential ngắn hạn. Ví dụ, pipeline có thể nhận token OIDC từ hệ thống CI, đổi token lấy role session có thời hạn và quyền giới hạn cho đúng môi trường.

Với máy ảo hoặc container, dùng instance profile, workload identity hoặc service account gắn với IAM phù hợp. Ứng dụng lấy credential qua SDK hoặc credential provider chain tại runtime. Cách này giảm nhu cầu truyền secret dài hạn qua Terraform.

Nếu provider hỗ trợ credential chain, cấu hình provider mà không đặt key trực tiếp trong HCL:

```hcl
provider "aws" {
  region = var.aws_region
  # Credential được lấy từ role/OIDC hoặc credential chain của runner.
}
```

Ví dụ trên không tạo danh tính tự động; runner cần được cấu hình federation hoặc role phù hợp trước khi chạy Terraform. Hãy giới hạn quyền theo tài khoản, môi trường và loại thao tác.

### Lấy secret từ secret manager

Khi một giá trị bí mật thực sự cần được Terraform cung cấp cho resource, dùng secret manager hoặc cơ chế tích hợp phù hợp thay vì commit giá trị. Tuy nhiên, phải hiểu dữ liệu có thể được ghi vào state.

Ví dụ minh họa tra cứu một secret từ AWS Secrets Manager:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}

resource "example_application" "api" {
  name = "${var.environment}-catalog-api"

  database_password = data.aws_secretsmanager_secret_version.database.secret_string
}
```

Đây là ví dụ khái niệm; `example_application` không phải resource của provider cụ thể. Data source đọc secret có thể đưa giá trị secret vào Terraform state nếu provider/resource lưu thuộc tính đó. Việc lấy secret từ secret manager không tự động làm nó biến mất khỏi state.

Nếu ứng dụng có thể lấy secret trực tiếp lúc runtime bằng danh tính workload, thường nên để Terraform chỉ cấu hình tham chiếu như ARN/tên secret và quyền truy cập. Ứng dụng đọc nội dung secret khi cần, nhờ đó Terraform không phải xử lý plaintext. Với resource hỗ trợ write-only hoặc ephemeral value, có thể dùng cơ chế đó theo tài liệu và phiên bản Terraform/provider tương ứng; phải xác minh hành vi lưu state trước khi triển khai.

### Sensitive không đồng nghĩa với được mã hóa hoặc không lưu

Khai báo `sensitive = true` giúp Terraform che giá trị trong một số đầu ra CLI/UI, nhưng không đảm bảo giá trị không được lưu trong state hoặc plan file. Backend cần mã hóa, quyền truy cập tối thiểu, audit và backup được bảo vệ. Plan artifact cũng cần được kiểm soát như dữ liệu nhạy cảm.

```hcl
variable "database_password" {
  description = "Mật khẩu database được cấp từ hệ thống bí mật"
  type        = string
  sensitive   = true
}
```

Không in secret ra output, `local-exec`, `remote-exec` hoặc debug log. Nếu cần hiển thị trạng thái, chỉ xuất thông tin không nhạy cảm như tên secret, version ID hoặc trạng thái đã cấu hình, tùy chính sách.

## Quản lý tên và tag theo quy tắc nhất quán

Tên tài nguyên thường khác nhau giữa môi trường và có thể cần tính duy nhất trong phạm vi toàn cục. Tạo tên từ các thành phần có ý nghĩa và đã được chuẩn hóa:

```hcl
variable "application_name" {
  type = string
}

locals {
  name_prefix = "${var.environment}-${var.application_name}"

  common_tags = {
    Environment = var.environment
    Application = var.application_name
    ManagedBy   = "Terraform"
  }
}
```

Sau đó tái sử dụng local:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "${local.name_prefix}-logs"
  tags   = local.common_tags
}
```

Nếu nhà cung cấp yêu cầu tên duy nhất toàn cục, có thể dùng hậu tố ngẫu nhiên được quản lý bằng resource như `random_id`, hoặc nhận suffix từ hệ thống cấp phát tên. Không dùng `timestamp()` để tạo tên resource thường xuyên: mỗi lần plan có thể tạo giá trị khác và gây thay đổi liên tục. Khi tên đã được tạo, giữ tính ổn định qua state hoặc input được quản lý.

Tag chuẩn giúp tìm chủ sở hữu, môi trường, chi phí và mục đích tài nguyên. Đừng dùng tag làm cơ chế bảo mật duy nhất; quyền truy cập cần được kiểm soát bằng IAM/RBAC và policy của nền tảng.

## Những cách làm dễ tạo hard-code trá hình

### Dùng default cho giá trị production

Một biến có `default = "production"` có thể khiến người chạy quên chỉ định môi trường. Với giá trị có tác động lớn như account, region hoặc project, cân nhắc bắt buộc truyền input và kiểm tra danh tính. Default phù hợp hơn với giá trị an toàn, có thể dùng chung và ít gây nhầm lẫn.

### Dùng workspace như ranh giới bảo mật

Terraform CLI workspaces tạo các state riêng cho cùng cấu hình. Chúng hữu ích khi các bản triển khai có vòng đời và quyền truy cập tương tự, nhưng bản thân workspace không phải ranh giới bảo mật giữa dev và production. Nếu môi trường cần quyền, backend, chính sách phê duyệt hoặc credential khác nhau, nên tách root configuration/backend hoặc stack theo quy trình rõ ràng.

### Tra cứu bằng tên quá rộng

Data source lọc theo một phần tên có thể trả về nhiều kết quả hoặc chọn nhầm tài nguyên. Bổ sung owner, account, region, tag hoặc điều kiện phù hợp; kiểm tra số lượng và thuộc tính kết quả trước khi sử dụng. Nếu cần định danh bất biến đã được phê duyệt, truyền ID như input và xác thực metadata thay vì tìm kiếm mơ hồ.

### Chép output qua nhiều file

Khi một stack tạo VPC và stack khác cần subnet ID, chép ID vào file tfvars tạo thêm bước cập nhật thủ công. Ưu tiên giao diện output có kiểm soát, remote state với quyền phù hợp hoặc parameter store. Ghi rõ ai xuất bản và ai tiêu thụ giá trị.

### Đưa secret vào user_data hoặc log

`user_data` và cloud-init thường có thể được lưu trong metadata, state hoặc truy cập bởi người có quyền quản trị máy. Không chèn password/token vào script bootstrap. Hãy để workload dùng danh tính của nó để lấy secret khi runtime và tránh echo giá trị nhạy cảm ra log.

## Kiểm tra cấu hình trước khi plan/apply

Một số bước kiểm tra có thể được đưa vào quy trình review:

1. Chạy `terraform fmt -check` và `terraform validate` trong đúng root module.
2. Kiểm tra input bắt buộc, validation, kiểu dữ liệu và file tfvars của môi trường.
3. Xác nhận backend, workspace, account/project, region và danh tính runner.
4. Kiểm tra provider alias được truyền đúng cho từng module.
5. Tìm credential hoặc chuỗi nhạy cảm bị ghi trực tiếp trong file cấu hình, ví dụ bằng secret scanning của repository.
6. Kiểm tra ID resource có được tham chiếu qua resource/output/data source phù hợp và data source có filter đủ chặt.
7. Chạy plan, review mọi hành động create/update/delete/replace và xác nhận resource đích thuộc đúng môi trường.
8. Kiểm tra plan artifact, state backend và log pipeline không làm lộ secret.

Có thể dùng quy tắc static analysis hoặc policy-as-code để chặn một số mẫu phổ biến: access key dạng literal, mật khẩu trong variable default, region production bị cố định trong module dùng chung, hoặc resource không có tag bắt buộc. Quy tắc cần hiểu ngữ cảnh để không chặn nhầm giá trị cố định hợp lệ.

## Ví dụ tình huống: cùng module triển khai dev và production

Một nhóm có module `application` tạo security group, máy ảo và role cho dịch vụ. Ban đầu module chứa subnet ID production và region cố định. Khi dùng module trong dev, máy ảo được tạo sai mạng hoặc pipeline phải sửa module trước mỗi lần chạy.

Nhóm tái cấu trúc theo các bước:

1. Khai báo `environment`, `region`, `instance_type` và `private_subnet_ids` thành input có kiểu và validation.
2. Chuyển các giá trị không nhạy cảm theo môi trường vào `terraform.tfvars` của từng root module.
3. Để module mạng xuất subnet ID và truyền output đó vào module ứng dụng.
4. Cấu hình provider ở root module, dùng credential chain/OIDC theo danh tính của pipeline.
5. Kiểm tra account ID mong đợi trước khi tạo resource.
6. Dùng secret manager hoặc workload identity để ứng dụng lấy mật khẩu ở runtime; không truyền plaintext qua Terraform nếu không cần.
7. Chạy plan riêng cho dev và production, review account, region, subnet, tên và hành động thay thế trước khi apply.

Kết quả là cùng một module có thể được tái sử dụng với input rõ ràng. Mỗi môi trường giữ cấu hình và danh tính riêng, còn các định danh do Terraform tạo được truyền qua output để tránh sao chép thủ công.

## Checklist rà soát hard-code

- [ ] Region, account, project và workspace/backend được xác định rõ theo môi trường.
- [ ] Không có access key, token, mật khẩu hoặc private key trong mã nguồn và file tfvars được commit.
- [ ] Credential CI/CD dùng danh tính ngắn hạn hoặc credential chain được kiểm soát.
- [ ] Module nhận input có kiểu, mô tả và validation cho các giá trị thực sự thay đổi.
- [ ] Giá trị mặc định không vô tình trỏ tới production hoặc tài nguyên có tác động lớn.
- [ ] Resource ID được tham chiếu qua resource/module output hoặc data source có filter rõ ràng.
- [ ] Khóa `for_each` phản ánh định danh logic ổn định; việc thêm/bớt phần tử không làm đổi address ngoài ý muốn.
- [ ] Secret không bị in ra log, output, user_data hoặc artifact không được bảo vệ.
- [ ] State và plan artifact được mã hóa, phân quyền và lưu giữ theo chính sách.
- [ ] Plan đã được kiểm tra để bảo đảm thao tác nhắm đúng môi trường và không có thay thế ngoài dự kiến.

## Kết luận

Tránh hard-code bắt đầu từ việc phân loại giá trị theo vòng đời và mức độ nhạy cảm. Cấu hình theo môi trường nên đi qua input có kiểu và file biến được quản lý; định danh của tài nguyên nên được tham chiếu qua resource, module output hoặc data source có điều kiện rõ ràng; tên dẫn xuất nên được chuẩn hóa bằng local value. Thông tin xác thực cần được cấp bằng danh tính ngắn hạn hoặc lấy từ secret manager theo cách không làm lộ plaintext vào state và log.

Một module tốt có giao diện đầu vào rõ ràng, không phụ thuộc ngầm vào một tài khoản hoặc môi trường cụ thể. Khi kết hợp validation, kiểm tra danh tính, state được bảo vệ và review plan, nhóm có thể triển khai lặp lại an toàn hơn giữa dev, staging và production.
