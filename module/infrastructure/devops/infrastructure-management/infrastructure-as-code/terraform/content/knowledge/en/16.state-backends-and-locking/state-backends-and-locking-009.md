# Quản lý thông tin xác thực backend tách biệt với provider

## 1. Vì sao cần tách thông tin xác thực?

Terraform sử dụng hai loại kết nối có mục đích khác nhau trong quá trình quản lý hạ tầng:

- **Backend** lưu trữ và truy cập Terraform state, đồng thời có thể cung cấp cơ chế khóa state khi nhiều tiến trình cùng thao tác.
- **Provider** giao tiếp với nền tảng hoặc dịch vụ đích để đọc, tạo, cập nhật và xóa tài nguyên, chẳng hạn máy ảo, mạng, database hoặc bucket.

Hai thành phần có thể cùng kết nối đến một nhà cung cấp cloud nhưng cần những quyền khác nhau. Backend chỉ cần quyền truy cập vào vùng lưu state và cơ chế lock liên quan. Provider cần quyền quản lý các tài nguyên hạ tầng trong phạm vi module.

Ví dụ, một nhóm triển khai AWS có thể dùng một IAM role riêng để đọc/ghi state trong S3 và một IAM role khác để tạo VPC, subnet, EC2 hoặc database. Nếu dùng chung một credential có quyền quản trị rộng cho cả hai mục đích, sự cố ở một luồng có thể ảnh hưởng cả dữ liệu state lẫn hạ tầng.

Tách credential giúp:

- Áp dụng nguyên tắc quyền tối thiểu cho từng nhiệm vụ.
- Giới hạn tác động nếu một credential bị lộ.
- Dễ kiểm toán ai hoặc tiến trình nào truy cập state và ai thay đổi hạ tầng.
- Luân chuyển credential độc lập.
- Chẩn đoán lỗi xác thực nhanh hơn vì biết lỗi xảy ra ở backend hay provider.
- Thiết kế CI/CD với danh tính riêng cho bước truy cập state và bước triển khai tài nguyên.

Trong module Terraform, backend và provider được khai báo ở những vị trí khác nhau và có vòng đời khởi tạo khác nhau. Hiểu rõ ranh giới này giúp cấu hình an toàn hơn, nhất là khi dùng remote backend và runner tự động.

## 2. Backend và provider đảm nhiệm hai vai trò riêng

Backend là thành phần Terraform dùng để lưu state. Backend có thể là local backend trên máy chạy hoặc remote backend như S3, Azure Blob Storage, Google Cloud Storage, Terraform Cloud hay một dịch vụ hỗ trợ backend phù hợp.

Provider là plugin kết nối đến API của nền tảng để quản lý tài nguyên. Một cấu hình có thể dùng nhiều provider, kể cả nhiều cấu hình của cùng provider thông qua alias.

| Khía cạnh | Backend | Provider |
|---|---|---|
| Mục đích | Lưu, đọc và ghi Terraform state; hỗ trợ locking nếu backend có | Quản lý tài nguyên hạ tầng và đọc dữ liệu từ API |
| Khai báo | Block `backend` trong block `terraform` | Block `provider` và `required_providers` |
| Thời điểm | Được cấu hình trong quá trình `terraform init` và được dùng trong các lệnh cần state | Được cài đặt/khởi tạo trong `terraform init`, sau đó dùng trong plan/apply |
| Credential cần có | Quyền truy cập backend và thao tác lock nếu cần | Quyền API để đọc hoặc thay đổi tài nguyên |
| Phạm vi | Một backend cho root module tại một thời điểm | Có thể có nhiều provider và provider alias |
| Ví dụ | Đọc/ghi object state trong bucket | Tạo VPC, EC2, IAM role hoặc database |

Backend không phải provider. Việc khai báo AWS provider không tự động cấu hình credential cho S3 backend. Ngược lại, credential truy cập S3 backend không mặc nhiên cấp quyền cho AWS provider tạo EC2 hoặc VPC.

Ngay cả khi cả hai cùng dùng AWS SDK và cùng đọc profile trên máy, chúng vẫn là hai cấu hình xác thực độc lập. Nên chủ động chỉ rõ danh tính cần dùng cho mỗi vai trò.

## 3. Thời điểm Terraform cần xác thực backend

Terraform cần truy cập backend để đọc state, ghi state hoặc thực hiện các thao tác liên quan đến lock. Một số thao tác backend diễn ra ngay trong `terraform init`, trong khi các thao tác đọc/ghi state tiếp tục diễn ra trong `plan`, `apply` và các lệnh state.

Quy trình tổng quát:

1. Terraform đọc cấu hình backend trong block `terraform`.
2. `terraform init` cấu hình hoặc khởi tạo backend.
3. Terraform xác thực với backend theo cơ chế mà backend hỗ trợ.
4. Khi chạy plan/apply, Terraform truy cập state và khóa state nếu backend hỗ trợ.
5. Terraform khởi tạo provider và dùng credential của provider để gọi API quản lý tài nguyên.
6. Khi apply hoàn tất, Terraform ghi state mới qua backend.

Có thể hình dung hai luồng:

```mermaid
flowchart TD
    A["Terraform CLI"] --> B["Backend authentication"]
    B --> C["Remote state storage / lock"]
    A --> D["Provider authentication"]
    D --> E["Cloud or service API"]
    C --> F["State read/write"]
    E --> G["Read / create / update / delete resources"]
```

Backend thường phải được cấu hình và truy cập được trước khi Terraform có thể làm việc bình thường với state. Provider credential được sử dụng khi Terraform cần giao tiếp với dịch vụ đích. Một lỗi xác thực backend có thể khiến `init` hoặc thao tác state thất bại; lỗi provider thường xuất hiện khi provider cần đọc hoặc thay đổi tài nguyên.

Không nên chẩn đoán mọi lỗi credential là lỗi provider. Hãy xem lệnh nào thất bại và thông báo cho biết endpoint/backend hay API resource đang bị từ chối.

## 4. Khai báo backend và provider trong HCL

Ví dụ một root module dùng S3 backend và AWS provider:

```hcl
terraform {
  required_version = ">= 1.5.0"

  backend "s3" {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
    profile = "terraform-state"
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

Trong ví dụ:

- Backend S3 dùng profile `terraform-state` để truy cập bucket chứa state.
- AWS provider dùng profile `infrastructure-deployer` để gọi API quản lý hạ tầng.
- Hai profile có thể ánh xạ đến hai IAM role hoặc hai danh tính khác nhau.
- Bucket, key và region là thông tin định tuyến backend; profile là tên cấu hình credential, không phải secret trực tiếp.

Cấu hình này minh họa việc tách danh tính ở cấp profile. Tài khoản thực thi phải có cả hai profile và các profile cần được cấp quyền riêng theo nhiệm vụ. Nếu môi trường chạy đặt các biến credential toàn cục, cần kiểm tra cách SDK chọn nguồn credential để tránh vô tình dùng cùng một danh tính cho cả hai luồng.

Không đặt access key, secret key hoặc session token trực tiếp trong HCL. Tệp cấu hình thường được commit vào source control và có thể được lưu trong artifact hoặc log.

## 5. Backend không thể dùng biến Terraform như provider

Block backend có giới hạn riêng. Backend được khởi tạo trước khi Terraform đánh giá đầy đủ input variables, locals, data sources và resource expressions. Vì vậy, không thể tham chiếu các giá trị Terraform như `var.*`, `local.*`, data source hoặc thuộc tính resource bên trong cấu hình backend.

Ví dụ không hợp lệ:

```hcl
variable "state_bucket" {
  type = string
}

terraform {
  backend "s3" {
    bucket = var.state_bucket
    key    = "network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Backend không thể dùng `var.state_bucket` theo cách trên vì Terraform cần biết backend trước khi xử lý input variables.

Có thể dùng partial backend configuration và cung cấp các tham số không bí mật trong lúc init:

```hcl
terraform {
  backend "s3" {}
}
```

Sau đó:

```bash
terraform init \
  -backend-config="bucket=company-terraform-state" \
  -backend-config="key=network/production.tfstate" \
  -backend-config="region=ap-southeast-1"
```

Có thể dùng tệp cấu hình backend riêng:

```bash
terraform init -backend-config="production.backend.hcl"
```

Tệp backend config thường chứa các tham số định tuyến và tùy chọn không bí mật. Không nên đặt password, access key, secret hoặc token trong tệp này vì cấu hình backend đã hợp nhất có thể được lưu trong thư mục dữ liệu Terraform và saved plan.

## 6. Nguồn credential cho backend

Cơ chế xác thực phụ thuộc backend cụ thể. Terraform không có một credential duy nhất dùng cho tất cả backend. Các backend thường tích hợp với cơ chế xác thực chuẩn của nền tảng.

Một số nguồn phổ biến:

- Biến môi trường được nền tảng SDK hỗ trợ.
- Profile hoặc credentials file của CLI cloud.
- IAM role gắn với máy ảo hoặc runner.
- Workload identity hoặc OIDC federation.
- Managed identity của nền tảng cloud.
- Application default credentials.
- Token được quản lý trong Terraform CLI configuration đối với Terraform Cloud hoặc Terraform Enterprise.
- Cơ chế xác thực riêng do backend hỗ trợ.

Nên ưu tiên danh tính ngắn hạn như role hoặc workload identity khi nền tảng hỗ trợ. Cách này giảm nhu cầu lưu access key dài hạn trong runner.

Ví dụ, một runner chạy trên AWS có thể nhận role thông qua instance profile hoặc cơ chế OIDC của CI/CD. Backend S3 và AWS provider có thể được cấu hình để sử dụng danh tính hoặc profile phù hợp theo chính sách của tổ chức.

Với AzureRM backend, cơ chế xác thực có thể dùng Azure CLI, service principal, managed identity hoặc workload identity tùy môi trường và phiên bản hỗ trợ. Với GCS backend, có thể dùng Application Default Credentials hoặc cơ chế impersonation phù hợp. Cần đọc tài liệu backend tương ứng thay vì giả định mọi backend đều nhận cùng tên biến môi trường.

## 7. Tách AWS profile cho backend S3 và AWS provider

Một cách dễ hiểu để tách credential là dùng hai profile riêng trong AWS shared config/credentials.

Ví dụ trong tệp AWS shared config (thường là `~/.aws/config`):

```ini
[profile terraform-state]
role_arn = arn:aws:iam::111122223333:role/TerraformStateAccess
source_profile = developer

[profile infrastructure-deployer]
role_arn = arn:aws:iam::444455556666:role/InfrastructureDeployment
source_profile = developer
```

Đây là ví dụ về profile assume-role. Profile nguồn `developer` cần có cơ chế xác thực hợp lệ và quyền assume đúng các role được chỉ định. Trong CI/CD, profile nguồn có thể được thay bằng danh tính runner hoặc credential federation phù hợp.

Nếu dùng shared credentials file, profile nguồn có thể được khai báo riêng trong `~/.aws/credentials` dưới section `[developer]`; nếu runner dùng credential process, instance role hoặc web identity thì cấu hình nguồn tương ứng theo cơ chế AWS hỗ trợ.

Backend:

```hcl
terraform {
  backend "s3" {
    bucket  = "company-terraform-state"
    key     = "application/production.tfstate"
    region  = "ap-southeast-1"
    profile = "terraform-state"
  }
}
```

Provider:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

Hai profile ánh xạ đến hai role khác nhau. Role backend có thể chỉ được phép truy cập đúng bucket/prefix và cơ chế lock. Role provider có quyền quản lý các resource cần thiết cho module.

### Lưu ý về biến môi trường AWS

AWS SDK có thứ tự ưu tiên credential provider chain. Các biến như `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` hoặc `AWS_SESSION_TOKEN` được thiết lập trong môi trường có thể ảnh hưởng đến danh tính mà SDK sử dụng, tùy cách cấu hình và phiên bản SDK.

Khi muốn dùng hai profile riêng, cần kiểm tra môi trường runner không vô tình cung cấp credential toàn cục làm cả backend và provider dùng chung một danh tính. Không nên chỉ đặt hai giá trị `profile` trong HCL rồi bỏ qua biến môi trường đã được inject.

Nếu cần hai danh tính hoàn toàn độc lập trong một tiến trình, hãy dùng cơ chế credential mà backend và provider hỗ trợ để cấu hình rõ từng luồng. Kiểm tra danh tính thực tế bằng công cụ xác minh của cloud và log audit, không suy luận chỉ từ tên profile.

## 8. Credential của provider được cấu hình riêng

Provider thường có nhiều cách nhận credential. Với AWS provider, ví dụ có thể dùng profile:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

Hoặc để SDK lấy danh tính từ role của runner, biến môi trường hay web identity theo cấu hình nền tảng. Không cần nhúng access key vào block provider.

Nếu một root module cần nhiều tài khoản hoặc vai trò, provider alias có thể biểu diễn các cấu hình provider khác nhau:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}

provider "aws" {
  alias   = "security"
  region  = "ap-southeast-1"
  profile = "security-auditor"
}
```

Resource có thể chọn provider alias phù hợp:

```hcl
resource "aws_security_group" "audit" {
  provider = aws.security

  name   = "audit-access"
  vpc_id = var.audit_vpc_id
}
```

Provider alias không cấu hình backend. Backend không có alias theo cơ chế provider; root module có một backend được cấu hình tại một thời điểm. Nếu cần state riêng cho các phần hạ tầng, hãy thiết kế root module/workspace/backend key phù hợp thay vì cố dùng provider alias để chọn state store.

## 9. Terraform Cloud và Terraform Enterprise credentials

Khi dùng remote backend với Terraform Cloud hoặc Terraform Enterprise, Terraform CLI cần token để kết nối đến hostname tương ứng. Token này là credential của dịch vụ lưu state và chạy workspace, không phải credential của provider cloud.

Có thể đăng nhập bằng:

```bash
terraform login
```

Lệnh này mở quy trình tạo hoặc nhập token và lưu thông tin xác thực trong Terraform CLI credentials file theo môi trường người dùng. Với tự động hóa, có thể cấp token qua biến môi trường theo hostname, ví dụ:

```bash
export TF_TOKEN_app_terraform_io="..."
```

Tên biến môi trường phải tương ứng hostname của Terraform Cloud/Enterprise theo quy ước Terraform CLI. Trên Windows PowerShell, cách đặt biến môi trường trong phiên hiện tại là:

```powershell
$env:TF_TOKEN_app_terraform_io = "..."
```

Không commit token vào repository hoặc đưa vào đối số lệnh được ghi trong shell history. Token nên được lưu trong secret manager của CI/CD và chỉ cấp cho job cần truy cập workspace/state.

Nếu provider cũng cần credential cho AWS, Azure hoặc GCP, hãy cấp riêng credential đó. Token Terraform Cloud chỉ xác thực với Terraform Cloud/Enterprise; nó không thay thế IAM role, service principal hoặc cloud identity của provider.

## 10. Không đưa secret vào backend config hoặc command line

Terraform có thể lưu cấu hình backend đã hợp nhất trong thư mục dữ liệu của root module, thường dưới `.terraform`. Saved plan cũng có thể chứa cấu hình và dữ liệu liên quan đến backend. Nếu secret được truyền trực tiếp trong backend block hoặc qua `-backend-config`, nó có thể bị lưu trong những tệp này.

Ví dụ không nên làm:

```hcl
terraform {
  backend "http" {
    address  = "https://state.example.internal"
    username = "terraform"
    password = "plain-text-password"
  }
}
```

Cũng không nên truyền secret qua dòng lệnh:

```bash
terraform init \
  -backend-config="access_key=AKIA..." \
  -backend-config="secret_key=..."
```

Đối số lệnh có thể xuất hiện trong shell history, process listing, log hoặc hệ thống ghi nhận lệnh của runner. Backend config cũng có thể được lưu trong `.terraform` hoặc saved plan.

Thay vào đó:

- Dùng biến môi trường theo tài liệu backend.
- Dùng profile/credentials file được bảo vệ.
- Dùng role hoặc workload identity ngắn hạn.
- Dùng Terraform CLI credentials cho Terraform Cloud/Enterprise.
- Giữ các tham số không bí mật như bucket, key, region và hostname trong backend config.
- Bảo vệ thư mục `.terraform`, saved plan và log như dữ liệu có thể chứa thông tin nhạy cảm.

Không phải backend nào cũng hỗ trợ cùng một cách truyền credential. Hãy dùng cơ chế xác thực được tài liệu backend chỉ định.

## 11. Quyền tối thiểu cho backend và provider

Backend và provider nên được cấp quyền riêng theo chức năng.

### Quyền backend

Tùy backend, danh tính backend có thể cần:

- Đọc state hiện tại.
- Ghi state sau apply.
- Đọc metadata hoặc version của object.
- Tạo, đọc và xóa lock record nếu backend dùng cơ chế locking riêng.
- Truy cập đúng bucket/container/key hoặc workspace được chỉ định.

Không nên cấp quyền quản trị toàn bộ cloud chỉ để đọc/ghi một object state. Hãy giới hạn tài nguyên và hành động theo backend cụ thể.

### Quyền provider

Danh tính provider cần các quyền API tương ứng với resource/data source trong module. Ví dụ, module tạo VPC và EC2 cần quyền đọc và thay đổi các đối tượng mạng, máy ảo, security group và các dịch vụ liên quan.

Không nên cấp quyền backend rộng cho provider nếu provider không cần thao tác state. Cũng không nên dùng role backend để quản lý tài nguyên chỉ vì role đó có quyền truy cập cloud.

### Bảng phân tách trách nhiệm

| Danh tính | Nhiệm vụ | Quyền nên có |
|---|---|---|
| Backend identity | Đọc/ghi state và lock | Chỉ vùng lưu state và cơ chế khóa liên quan |
| Provider identity | Đọc/ghi tài nguyên cloud | Chỉ API và resource cần quản lý |
| CI/CD orchestration identity | Khởi chạy job, lấy secret hoặc assume role | Chỉ quyền cấp danh tính cần thiết |
| Human reviewer | Xem plan và phê duyệt | Quyền đọc artifact và thực hiện approval theo quy trình |

Tách danh tính không nhất thiết yêu cầu bốn user tĩnh. Có thể dùng federation và role ngắn hạn để cấp các quyền khác nhau theo job hoặc giai đoạn.

## 12. Tích hợp backend và provider credentials trong CI/CD

Trong pipeline, backend credential và provider credential thường được cấp từ secret manager hoặc workload identity. Nên tách rõ biến, profile hoặc role theo từng mục đích.

Một pipeline khái niệm:

```mermaid
flowchart TD
    A["CI job starts"] --> B["Obtain backend identity"]
    B --> C["terraform init / access state"]
    C --> D["Obtain provider identity"]
    D --> E["terraform plan"]
    E --> F["Review and approval"]
    F --> G["terraform apply"]
    G --> H["Backend writes updated state"]
```

Một số môi trường có thể cấp cả hai danh tính khi job bắt đầu, nhưng cần giữ phạm vi quyền và cách sử dụng tách biệt. Nếu pipeline dùng một role duy nhất cho cả hai, hãy xác nhận đây là lựa chọn có chủ đích và quyền của role không vượt quá nhu cầu.

Các nguyên tắc thực tế:

- Dùng secret variables hoặc workload identity, không lưu credential trong repository.
- Chỉ cấp credential cho job và thời gian cần thiết.
- Dùng role ngắn hạn thay cho access key dài hạn nếu có thể.
- Giới hạn quyền backend theo state key/workspace.
- Giới hạn quyền provider theo tài nguyên và môi trường.
- Không in biến môi trường hoặc cấu hình xác thực vào log.
- Bảo vệ `.terraform`, state snapshot và saved plan.
- Đảm bảo plan và apply sử dụng đúng backend, workspace và danh tính dự kiến.
- Audit các lần assume role và truy cập state.
- Thu hồi credential khi job hoàn tất nếu cơ chế cấp phát yêu cầu.

Nếu plan và apply chạy ở hai job khác nhau, cần thiết kế cách chuyển saved plan và credential an toàn. Job apply phải có quyền truy cập backend và provider phù hợp để áp dụng đúng kế hoạch, nhưng không nên nhận nhiều secret hơn mức cần thiết.

## 13. Chẩn đoán lỗi xác thực backend và provider

Khi Terraform báo lỗi credential, trước tiên xác định lệnh và thành phần bị lỗi.

| Dấu hiệu | Khu vực cần kiểm tra | Câu hỏi |
|---|---|---|
| `terraform init` không truy cập được state bucket | Backend | Profile, role, bucket policy, endpoint và network có đúng không? |
| Init báo token hoặc quyền Terraform Cloud | Backend/CLI credentials | Token có đúng hostname và còn hiệu lực không? |
| Init không cấu hình được backend | Backend config | Block backend, partial config và tệp CLI có hợp lệ không? |
| Plan không đọc được resource từ cloud API | Provider | Provider đang dùng profile/role nào? |
| Apply bị AccessDenied khi tạo resource | Provider | Role có quyền API cần thiết không? |
| Backend lock operation bị từ chối | Backend locking | Danh tính backend có quyền thao tác lock không? |
| Local chạy được nhưng CI thất bại | Môi trường thực thi | CI có profile, token, OIDC trust và quyền đúng không? |

### Quy trình kiểm tra

1. Xác nhận đúng root module, backend và workspace.
2. Xác định lỗi xảy ra trong `init`, khi đọc/khóa state, trong plan hay khi provider gọi API.
3. Kiểm tra source credential mà backend được cấu hình sử dụng.
4. Kiểm tra danh tính thực tế của backend bằng công cụ xác minh chính thức của nền tảng.
5. Kiểm tra provider profile/role độc lập với backend.
6. Kiểm tra policy, bucket/container permission, network và token scope.
7. Chạy lại thao tác đọc/plan phù hợp sau khi sửa credential.
8. Không vô hiệu hóa locking hoặc mở rộng quyền quản trị chỉ để làm lỗi biến mất.

Tránh đưa token, access key hoặc toàn bộ environment dump vào báo cáo sự cố. Chỉ ghi tên profile/role, loại lỗi và mã request cần thiết theo chính sách bảo mật.

## 14. Di chuyển backend và thay đổi credential

Đổi credential backend không đồng nghĩa với di chuyển state. Nếu backend location không đổi và chỉ thay danh tính truy cập, thường chỉ cần cập nhật cơ chế cấp credential rồi xác minh Terraform vẫn truy cập đúng state.

Nếu thay đổi backend configuration, Terraform có thể yêu cầu khởi tạo lại:

```bash
terraform init -reconfigure
```

Tùy tình huống, `-reconfigure` yêu cầu Terraform cấu hình lại backend hiện tại mà không cố di chuyển state. Nếu cần chuyển state từ backend cũ sang backend mới, dùng quy trình migration phù hợp và xem xét:

```bash
terraform init -migrate-state
```

Không dùng hai tùy chọn này thay thế lẫn nhau. Trước khi migrate:

- Xác minh backend nguồn và đích.
- Xác minh credential đọc được state nguồn và ghi được state đích.
- Sao lưu state theo cơ chế backend.
- Kiểm tra workspace và state key.
- Dừng các pipeline hoặc người dùng khác đang thao tác cùng state.
- Đọc thông báo Terraform và xác nhận đúng đích.
- Sau migration, xác minh state mới và chạy plan để kiểm tra liên kết resource.

Nếu chỉ luân chuyển token/role, không nên thực hiện migration state không cần thiết. Nếu thay đổi backend location hoặc workspace mapping, cần quy trình migration có kiểm soát.

## 15. Những hiểu lầm thường gặp

- **“Khai báo AWS provider là S3 backend tự dùng credential đó.”** Không đúng. Backend được cấu hình và xác thực riêng.
- **“Credential backend có quyền quản lý EC2.”** Không nhất thiết. Quyền backend chỉ cần truy cập state và lock; quyền provider quản lý resource.
- **“Provider alias chọn backend khác nhau.”** Không đúng. Provider alias chọn cấu hình provider; root module có một backend được cấu hình tại một thời điểm.
- **“Có thể dùng var hoặc data source trong backend block.”** Không đúng. Backend được khởi tạo trước khi Terraform đánh giá các biểu thức đầu vào thông thường.
- **“Đặt secret trong -backend-config là an toàn vì không nằm trong HCL.”** Không đúng. Secret có thể xuất hiện trong command history, process list, log, thư mục `.terraform` hoặc saved plan.
- **“Token Terraform Cloud thay thế credential AWS/Azure/GCP.”** Không đúng. Token xác thực với Terraform Cloud/Enterprise; provider cần danh tính riêng để gọi API cloud.
- **“Init thành công nghĩa là provider có đủ quyền.”** Không đúng. Backend và provider có thể xác thực ở các thời điểm và quyền khác nhau.
- **“Lỗi AccessDenied nên cấp AdministratorAccess.”** Không nên. Hãy xác định API và tài nguyên cần thiết rồi cấp quyền tối thiểu.
- **“Đổi credential là phải migrate state.”** Không đúng. Thay credential và thay backend location là hai thay đổi khác nhau.

## 16. Checklist triển khai an toàn

Trước khi chạy Terraform:

- Xác định backend đang dùng và nơi lưu state.
- Xác định danh tính backend và quyền đọc/ghi/lock.
- Xác định danh tính provider và quyền quản lý tài nguyên.
- Kiểm tra profile, role, token và nguồn credential trên runner.
- Bảo đảm backend config không chứa secret.
- Bảo vệ thư mục `.terraform`, state, saved plan và log.
- Xác nhận đúng workspace và state key.
- Dùng state locking nếu backend hỗ trợ.

Trong CI/CD:

- Cấp credential qua secret manager hoặc workload identity.
- Tách quyền backend và provider theo nhiệm vụ.
- Tránh credential dài hạn và quyền quá rộng.
- Không log token, access key hoặc environment dump.
- Audit quyền truy cập state và thao tác cloud.
- Dùng đúng saved plan đã review khi apply.

Khi đổi credential hoặc backend:

- Phân biệt thay credential với migration state.
- Xác minh quyền ở backend cũ và mới.
- Backup và dừng thao tác đồng thời trước migration.
- Chọn `-reconfigure` hoặc `-migrate-state` theo đúng mục tiêu.
- Kiểm tra state và chạy plan sau thay đổi.

## 17. Ghi nhớ

Backend lưu và bảo vệ Terraform state; provider quản lý tài nguyên trên nền tảng đích. Hai thành phần có cấu hình và credential riêng, kể cả khi cùng kết nối đến một cloud. Backend cần quyền đọc/ghi state và lock; provider cần quyền API phù hợp với resource/data source mà module sử dụng.

Không nhúng secret vào backend block, tệp backend config hoặc đối số dòng lệnh vì thông tin này có thể bị lưu trong thư mục Terraform, saved plan, shell history hoặc log. Hãy dùng profile, credential chain, role, workload identity, managed identity hoặc token CLI theo cơ chế backend hỗ trợ. Tách danh tính, cấp quyền tối thiểu và kiểm tra đúng luồng xác thực giúp Terraform vận hành an toàn hơn trong máy phát triển lẫn CI/CD.
