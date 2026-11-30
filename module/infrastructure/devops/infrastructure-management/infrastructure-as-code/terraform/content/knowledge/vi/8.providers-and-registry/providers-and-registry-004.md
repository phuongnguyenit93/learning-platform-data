# Cấu hình provider và tách cấu hình khỏi thông tin xác thực

## Provider kết nối Terraform với nền tảng

Terraform dùng provider để giao tiếp với API của nền tảng hoặc dịch vụ mà cấu hình quản lý. Provider cung cấp các loại resource để tạo, cập nhật, đọc và xóa tài nguyên, cùng các data source để truy vấn thông tin. Ví dụ, AWS provider làm việc với các dịch vụ AWS; Kubernetes provider làm việc với Kubernetes API; DNS provider có thể quản lý bản ghi của một nhà cung cấp DNS.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, provider là cầu nối giữa cấu hình HCL và hạ tầng thực tế. Khi khai báo provider, cần phân biệt hai nhóm thông tin: cấu hình vận hành như region, endpoint hoặc project cần thao tác; và thông tin xác thực chứng minh Terraform được phép truy cập. Tách hai nhóm này giúp cùng một cấu hình có thể chạy ở máy phát triển, pipeline CI/CD và môi trường production mà không phải nhúng bí mật vào mã nguồn.

Một cấu hình provider thường được đặt trong root module:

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
  description = "Region AWS dùng để triển khai tài nguyên."
  type        = string
}

provider "aws" {
  region = var.aws_region
}
```

Khối `required_providers` khai báo provider cần cài và nguồn phiên bản của nó. Khối `provider "aws"` cấu hình cách provider hoạt động, ở ví dụ này là region. Hai khối có vai trò khác nhau: `required_providers` xác định plugin; `provider` cung cấp các tham số cấu hình cho plugin đó.

## Phân biệt cấu hình provider và thông tin xác thực

Không phải mọi thuộc tính trong khối provider đều là bí mật. Có thể chia chúng thành hai nhóm:

| Nhóm | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Tham số vận hành | Region, project ID, endpoint, namespace, default tags | Khai báo trong HCL hoặc truyền qua biến đầu vào theo môi trường |
| Thông tin xác thực | Access key, secret key, token, mật khẩu, nội dung service-account key | Lấy từ credential chain, workload identity, secret store hoặc môi trường chạy được bảo vệ |

Ví dụ, `region = "ap-southeast-1"` thường không phải bí mật. Nó xác định nơi provider thao tác. Ngược lại, `secret_access_key` hoặc bearer token là thông tin xác thực; không nên ghi trực tiếp vào khối provider, tệp `.tfvars`, tệp cấu hình được commit hoặc lệnh chạy có thể lưu trong shell history.

Một cách viết không an toàn là:

```hcl
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "AKIA..."
  secret_key = "plain-text-secret"
}
```

Đoạn mã này khiến bí mật có nguy cơ xuất hiện trong lịch sử Git, bản sao repository, code review, log và các bản lưu cấu hình. Xóa bí mật khỏi phiên bản mới nhất của file cũng không xóa được nó khỏi lịch sử đã commit. Nếu khóa đã bị lộ, cần thu hồi hoặc xoay vòng khóa qua hệ thống IAM và kiểm tra nơi bí mật có thể đã bị sao chép.

## Để provider tự tìm thông tin xác thực

Nhiều provider dùng thư viện SDK hoặc cơ chế xác thực chuẩn của nền tảng. Khi không truyền thông tin xác thực trực tiếp trong HCL, provider có thể tìm credential từ môi trường chạy, hồ sơ người dùng, token tạm thời hoặc danh tính gắn với workload. Cách cụ thể phụ thuộc provider và SDK; hãy xem tài liệu của provider đang sử dụng.

Với AWS provider, một cấu hình đơn giản có thể chỉ khai báo region:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Terraform không cần chứa access key trong cấu hình. Khi chạy ở máy cá nhân, AWS SDK có thể sử dụng hồ sơ đã thiết lập bằng AWS CLI hoặc các biến môi trường được cung cấp cho tiến trình. Trong môi trường AWS, provider có thể nhận danh tính từ IAM role gắn với EC2 instance hoặc ECS task. Trong CI/CD, có thể dùng OIDC hoặc cơ chế workload identity để lấy thông tin xác thực tạm thời.

### Dùng named profile khi phát triển cục bộ

Một named profile cho phép người phát triển chọn tài khoản hoặc role đã được cấu hình trong AWS CLI. HCL chỉ tham chiếu tên profile, không chứa access key:

```hcl
variable "aws_profile" {
  description = "Tên profile AWS đã cấu hình trên máy phát triển."
  type        = string
  default     = "dev"
}

provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile
}
```

Thông tin xác thực của profile được lưu ngoài repository theo cơ chế của AWS CLI, thường trong thư mục cấu hình người dùng. Không commit các file credentials cá nhân. Trong pipeline, không giả định profile trên máy phát triển tồn tại; hãy cấu hình danh tính của runner theo cơ chế dành cho CI.

Có thể đặt `AWS_PROFILE` trong môi trường chạy để chọn profile mà SDK sử dụng. Nếu HCL đã chỉ định `profile`, cần hiểu rõ cách provider và SDK ưu tiên cấu hình; tránh đặt nhiều nguồn cấu hình mâu thuẫn khiến việc xác định danh tính trở nên khó đoán.

## Dùng biến môi trường và secret store

Khi provider hỗ trợ đọc credential từ biến môi trường, hệ thống CI hoặc công cụ quản lý bí mật có thể cấp thông tin xác thực cho tiến trình Terraform lúc chạy. Với AWS SDK, các biến thường gặp gồm `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` và `AWS_SESSION_TOKEN` đối với credential tạm thời. Tên biến và cách ưu tiên có thể khác giữa các provider.

Ví dụ provider vẫn không chứa bí mật:

```hcl
provider "aws" {
  region = var.aws_region
}
```

Trong môi trường phát triển, người dùng có thể thiết lập biến môi trường trong phiên terminal hoặc dùng AWS CLI profile. Trong CI/CD, secret store của nền tảng pipeline có thể cấp credential cho job. Không in giá trị biến ra log, không bật chế độ debug chứa header xác thực nếu chưa kiểm soát nơi log được lưu và ai có quyền đọc.

Không nên nhầm biến môi trường của provider với biến đầu vào Terraform. `TF_VAR_name` dùng để gán giá trị cho input variable tên `name`; còn `AWS_ACCESS_KEY_ID` hoặc biến tương đương là cơ chế mà AWS SDK/provider có thể đọc để xác thực. Hai cơ chế có thể cùng tồn tại nhưng phục vụ mục đích khác nhau.

Nếu buộc phải truyền một bí mật qua input variable, đặt `sensitive = true` để Terraform che giá trị trong một số đầu ra:

```hcl
variable "api_token" {
  description = "Token dùng để xác thực với dịch vụ ngoài."
  type        = string
  sensitive   = true
}
```

Thuộc tính `sensitive` chỉ kiểm soát cách Terraform hiển thị giá trị trong một số giao diện và thông báo. Nó không mã hóa biến, không ngăn giá trị được ghi vào state hoặc plan file, và không thay thế secret manager. Ưu tiên để provider lấy credential từ cơ chế xác thực của môi trường thay vì chuyển bí mật qua biến cấu hình nếu provider hỗ trợ.

## Ưu tiên danh tính tạm thời và workload identity

Khóa dài hạn thường có phạm vi tác động lớn và phải được bảo vệ, luân chuyển định kỳ. Với hệ thống hỗ trợ, nên ưu tiên danh tính ngắn hạn gắn với người dùng hoặc workload:

- **Máy phát triển:** người dùng đăng nhập bằng công cụ SSO hoặc CLI của nền tảng, sau đó provider dùng profile hoặc token ngắn hạn.
- **Máy ảo hoặc container chạy trong cloud:** gắn IAM role hoặc workload identity với workload, cấp đúng quyền cần thiết và để SDK lấy credential tạm thời.
- **CI/CD:** dùng OIDC federation hoặc cơ chế tương đương để runner đổi token của job lấy quyền tạm thời ở cloud. Tránh lưu access key dài hạn như secret tĩnh nếu có thể.

Ví dụ AWS provider dùng một role triển khai:

```hcl
variable "deployment_role_arn" {
  description = "ARN role mà danh tính hiện tại được phép assume."
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.deployment_role_arn
    session_name = "terraform-deployment"
  }
}
```

Trong ví dụ này, `role_arn` và `session_name` là thông tin định tuyến và định danh phiên làm việc, không phải secret. Provider vẫn cần một danh tính nguồn hợp lệ từ profile, môi trường hoặc workload identity để được phép assume role. Role đích cần trust policy cho phép danh tính nguồn đảm nhiệm role, và policy của role nên chỉ cấp quyền cần thiết cho phạm vi triển khai.

OIDC không có nghĩa là Terraform tự tạo ra danh tính. Nền tảng CI cấp token cho job, cloud xác minh issuer, audience và claims theo trust policy, rồi cấp credential tạm thời. Cần giới hạn repository, branch, environment hoặc workflow được phép nhận quyền; không cấp quyền production cho mọi pipeline hoặc mọi nhánh.

## Cấu hình nhiều tài khoản hoặc nhiều region bằng alias

Một root module có thể cần nhiều cấu hình của cùng provider, ví dụ triển khai ở hai region hoặc hai tài khoản. Dùng `alias` để tạo các provider configuration riêng:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-northeast-1"
}

resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "secondary" {
  provider = aws.secondary
  bucket   = var.secondary_bucket_name
}
```

Provider không có alias là cấu hình mặc định. Resource dùng cấu hình mặc định nếu không chỉ định `provider`; resource `secondary` chọn rõ `aws.secondary`. Alias chỉ định cấu hình provider nào được dùng, không tạo một provider plugin mới và không thay đổi địa chỉ nguồn provider trong `required_providers`.

Với nhiều tài khoản, mỗi alias có thể assume một role khác nhau:

```hcl
provider "aws" {
  region = var.primary_region

  assume_role {
    role_arn = var.primary_role_arn
  }
}

provider "aws" {
  alias  = "security"
  region = var.security_region

  assume_role {
    role_arn = var.security_role_arn
  }
}
```

Các role ARN có thể được truyền qua biến theo môi trường; credential nguồn vẫn được cấp từ profile, môi trường hoặc workload identity. Cần review rõ resource nào thuộc tài khoản và region nào để tránh tạo nhầm tài nguyên ở môi trường không mong muốn.

## Truyền provider configuration cho child module

Thông thường, root module khai báo và sở hữu các provider configuration rồi truyền chúng xuống child module. Child module khai báo provider mà nó yêu cầu trong `required_providers`; nó không nên tự quản lý credential riêng hoặc nhúng thông tin xác thực vào mã module.

Ví dụ child module `modules/storage` chỉ dùng AWS provider mặc định:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_s3_bucket" "this" {
  bucket = var.bucket_name
}
```

Root module truyền provider đã cấu hình:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws = aws
  }

  bucket_name = var.bucket_name
}
```

Khi child module cần nhiều cấu hình cùng loại provider, nó khai báo `configuration_aliases` trong `required_providers`, sau đó root module ánh xạ từng alias qua đối số `providers`. Cách truyền tường minh giúp module cha quyết định tài khoản, region và danh tính được dùng cho từng module con.

Không nên đặt access key hoặc token trong source code của child module. Module có thể được tái sử dụng bởi nhiều nhóm và môi trường; việc nhận provider configuration từ module gọi giúp mỗi môi trường áp dụng cơ chế xác thực riêng mà không sửa nội dung module.

## Provider configuration phải sẵn sàng trước khi tạo resource

Terraform cần cấu hình provider để đọc data source và lập kế hoạch cho resource. Vì vậy, các tham số cấu hình provider phải có sẵn ở giai đoạn Terraform khởi tạo và đánh giá provider. Không thể lấy một thuộc tính chỉ được tạo bởi resource trong cùng lần apply rồi dùng nó để cấu hình provider cần thiết cho chính lần apply đó.

Ví dụ, region nên đến từ biến đầu vào hoặc cấu hình môi trường:

```hcl
variable "aws_region" {
  type = string
}

provider "aws" {
  region = var.aws_region
}
```

Không thiết kế provider dựa vào `aws_ssm_parameter.region.value` nếu data source hoặc resource đó chỉ có thể được đọc sau khi provider AWS đã được cấu hình. Hãy đưa thông tin định tuyến cần thiết vào đầu vào của root module hoặc tách quy trình thành các bước/module có cấu hình rõ ràng.

## Kiểm soát quyền và phạm vi credential

Tách credential khỏi HCL chỉ là một phần của bảo mật. Danh tính được provider sử dụng vẫn cần có quyền phù hợp:

- Cấp quyền tối thiểu cho các thao tác resource và data source thực sự cần.
- Phân biệt role dùng để đọc thông tin, role triển khai và role quản trị; tránh dùng một credential toàn quyền cho mọi pipeline.
- Giới hạn trust policy của role assume theo nguồn danh tính, tài khoản, repository, branch hoặc môi trường được phép.
- Xoay vòng và thu hồi credential khi nghi ngờ bị lộ; ưu tiên token ngắn hạn thay cho khóa dài hạn.
- Theo dõi audit log của nền tảng để biết danh tính nào đã thực hiện thao tác và vào thời điểm nào.
- Không chia sẻ profile cá nhân hoặc credential của người dùng cho cả nhóm.

Nếu một provider dùng nhiều nguồn xác thực, cần kiểm tra rõ danh tính cuối cùng mà Terraform đang sử dụng. Có thể xác minh bằng lệnh CLI hoặc công cụ identity của nền tảng trước khi chạy `terraform plan`. Điều này đặc biệt quan trọng khi máy phát triển có nhiều profile hoặc runner có sẵn role mặc định.

## Bảo vệ state, plan và log

Thông tin xác thực của provider thường được lấy từ môi trường hoặc SDK, nhưng các giá trị nhạy cảm khác mà provider đọc hoặc tạo ra vẫn có thể được lưu trong state. Plan file cũng có thể chứa dữ liệu cấu hình và giá trị nhạy cảm. Đánh dấu `sensitive` không loại bỏ dữ liệu khỏi các artifact này.

Vì vậy, khi vận hành Terraform:

- Dùng remote backend có mã hóa và kiểm soát truy cập; bật state locking nếu backend hỗ trợ.
- Hạn chế quyền đọc state, plan file và artifact pipeline theo nguyên tắc tối thiểu.
- Không commit `terraform.tfstate`, bản sao state, plan file, file credentials hoặc token.
- Không in environment variables chứa credential hoặc bật log debug ở môi trường có dữ liệu thật nếu chưa bảo vệ log.
- Xóa hoặc hết hạn artifact có chứa dữ liệu nhạy cảm theo chính sách lưu trữ của tổ chức.
- Kiểm tra cả output, error message và log của chương trình ngoài; chúng có thể vô tình chứa token hoặc thông tin tài khoản.

## Quy trình thực hành kiểm tra provider configuration

Một quy trình phù hợp cho dự án có thể gồm:

1. Khai báo `required_providers` với địa chỉ nguồn và version constraint đã chọn.
2. Đưa tham số không bí mật như region hoặc project vào biến đầu vào theo môi trường.
3. Khai báo provider ở root module và dùng credential chain, profile hoặc workload identity để xác thực.
4. Với môi trường nhiều tài khoản hoặc region, tạo alias và truyền provider rõ ràng cho child module.
5. Xác minh danh tính hiện tại bằng CLI của nền tảng trước khi chạy Terraform.
6. Chạy `terraform init`, `terraform fmt -check`, `terraform validate` và `terraform plan`.
7. Review tài khoản, region, quyền và các thay đổi dự kiến; chỉ apply qua pipeline hoặc quy trình phê duyệt đã định.

Ví dụ lệnh kiểm tra tổng quát:

```bash
terraform init
terraform fmt -check
terraform validate
terraform providers
terraform plan
```

Các lệnh trên không tự chứng minh credential có quyền thực hiện mọi thao tác. Plan có thể cần truy cập API để refresh state hoặc đọc data source; quyền bị thiếu sẽ xuất hiện dưới dạng lỗi provider/API. Hãy xác minh danh tính và quyền truy cập trong môi trường đích trước khi phê duyệt apply.

## Lỗi thường gặp và cách xử lý

**Provider không tìm thấy credential.** Kiểm tra profile, biến môi trường, phiên đăng nhập CLI hoặc workload identity của runner. Xác nhận tiến trình Terraform thực sự nhận được nguồn credential đó và không có cấu hình profile sai.

**Provider xác thực bằng nhầm tài khoản.** Kiểm tra profile đang chọn, role được assume và danh tính hiện tại bằng CLI của nền tảng. Trong cấu hình nhiều alias, xác nhận từng alias trỏ đến đúng role và region.

**Access denied khi plan hoặc apply.** Xác định API và hành động bị từ chối, sau đó cấp quyền tối thiểu cần thiết cho role tương ứng. Không giải quyết lỗi bằng cách cấp quyền quản trị toàn phần nếu không có lý do rõ ràng.

**Credential bị lộ trong Git hoặc log.** Thu hồi hoặc xoay vòng credential ngay, kiểm tra lịch sử repository và artifact/log liên quan, sau đó chuyển sang secret store hoặc danh tính tạm thời. Chỉ xóa dòng bí mật trong commit mới là chưa đủ.

**Child module không nhận được provider alias.** Kiểm tra child module đã khai báo `configuration_aliases` và root module đã ánh xạ đúng các cấu hình qua đối số `providers` chưa.

**Provider không thể dùng giá trị từ resource mới.** Provider cần được cấu hình trước khi Terraform tạo resource. Đưa tham số cần thiết vào biến hoặc tách quá trình triển khai thành các giai đoạn có đầu vào rõ ràng.

## Kết luận

Khối `provider` cấu hình cách Terraform kết nối với nền tảng, còn thông tin xác thực nên được cấp từ profile, credential chain, secret store hoặc danh tính tạm thời của môi trường chạy. Region, endpoint và project là tham số vận hành có thể khai báo bằng HCL hoặc biến đầu vào; access key, token và mật khẩu cần được bảo vệ ngoài mã nguồn. Root module nên sở hữu provider configuration và truyền xuống child module, dùng alias khi cần nhiều tài khoản hoặc region. Kết hợp quyền tối thiểu, state được bảo vệ, plan được review và xác minh danh tính giúp Terraform triển khai hạ tầng có kiểm soát ở máy phát triển lẫn CI/CD.
