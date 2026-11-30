# Sử dụng thư mục hoặc root module riêng cho các môi trường

Một hệ thống thường có nhiều môi trường như development, staging và production. Mỗi môi trường có thể dùng tài khoản cloud, region, kích thước tài nguyên, network, quyền truy cập và vòng đời triển khai khác nhau. Khi dùng Terraform, một cách tổ chức rõ ràng là tạo thư mục hoặc root module riêng cho từng môi trường, đồng thời tái sử dụng các child module dùng chung.

Mỗi root module là một điểm bắt đầu độc lập cho một lần chạy Terraform. Cách tổ chức này giúp tách cấu hình, backend, state, biến đầu vào và quyền triển khai giữa các môi trường. Nhóm có thể giữ cùng một cách triển khai ở module dùng chung, nhưng kiểm soát riêng giá trị và phạm vi tài nguyên của từng môi trường.

Sau bài học này, người học có thể:

- Giải thích root module và cách Terraform xác định thư mục cấu hình đang chạy.
- Tổ chức repository theo thư mục hoặc root module riêng cho từng môi trường.
- Tái sử dụng child module mà không chia sẻ state giữa các môi trường.
- Cấu hình backend và state key riêng cho development, staging và production.
- Quản lý biến, provider configuration, credential và version module theo môi trường.
- Thiết kế quy trình promote cùng một phiên bản module qua nhiều môi trường.
- Nhận biết rủi ro khi chạy nhầm thư mục, backend, workspace hoặc bộ biến.
- Tạo pipeline CI/CD có phạm vi và quyền thực thi được kiểm soát.

## 1. Root module và môi trường Terraform

Root module là tập hợp các file cấu hình Terraform trong thư mục làm việc mà lệnh Terraform đang chạy. Các file `.tf` trong cùng thư mục được xử lý như một cấu hình root module. Khi root module gọi một module khác bằng khối `module`, module được gọi là child module.

Ví dụ:

```text
terraform-live/
├── modules/
│   ├── network/
│   ├── application/
│   └── database/
└── environments/
    ├── dev/
    ├── staging/
    └── production/
```

Trong cấu trúc này, mỗi thư mục môi trường là một root module độc lập. Các thư mục `modules/` chứa child module được nhiều root module gọi lại.

```mermaid
flowchart TD
    M[Shared child modules]
    D[Root module: dev]
    S[Root module: staging]
    P[Root module: production]
    D --> M
    S --> M
    P --> M
    D --> DS[State: dev]
    S --> SS[State: staging]
    P --> PS[State: production]
```

Ba root module có thể dùng cùng module source, nhưng mỗi root module có backend/state riêng và tập biến riêng. Vì vậy, việc sửa module dùng chung có thể ảnh hưởng đến nhiều môi trường ở lần plan tiếp theo, nhưng state của các môi trường không bị gộp thành một state duy nhất.

## 2. Vì sao nên dùng thư mục riêng cho từng môi trường?

Thư mục riêng giúp thể hiện sự khác biệt môi trường ngay trong cấu trúc repository. Người vận hành nhìn thấy rõ root module nào đang đại diện cho dev, staging hoặc production.

Các lợi ích chính:

- **Tách biệt cấu hình:** mỗi môi trường có thể có backend, provider, biến và module version phù hợp.
- **Tách biệt state:** mỗi root module có state riêng, giảm nguy cơ một lần apply ảnh hưởng nhầm môi trường khác.
- **Phân quyền:** pipeline production có thể dùng credential riêng và yêu cầu approval cao hơn.
- **Review rõ ràng:** pull request có thể chỉ ra thư mục và môi trường bị ảnh hưởng.
- **Triển khai theo giai đoạn:** cùng một module version có thể được kiểm tra ở dev, staging rồi mới promote lên production.
- **Giảm nhầm lẫn khi vận hành:** lệnh Terraform được chạy trong thư mục đã xác định, với file biến và backend tương ứng.

Tuy nhiên, thư mục riêng không tự động bảo đảm an toàn. Nếu hai thư mục cùng trỏ đến một state key, dùng chung credential rộng hoặc cùng quản lý một remote resource, ranh giới môi trường vẫn có thể bị phá vỡ. Backend, provider và quyền truy cập phải được thiết kế cùng cấu trúc thư mục.

## 3. Thiết kế cấu trúc repository

Một cấu trúc thường dùng là đặt module tái sử dụng ở một vùng riêng và root module ở vùng môi trường:

```text
infrastructure/
├── modules/
│   ├── network/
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
├── environments/
│   ├── dev/
│   │   ├── backend.tf
│   │   ├── providers.tf
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── dev.tfvars
│   ├── staging/
│   │   ├── backend.tf
│   │   ├── providers.tf
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── staging.tfvars
│   └── production/
│       ├── backend.tf
│       ├── providers.tf
│       ├── main.tf
│       ├── variables.tf
│       └── production.tfvars
└── README.md
```

`README.md` trong sơ đồ chỉ là một phần minh họa cấu trúc repository. Mỗi thư mục môi trường là root module riêng; các file `.tf` trong thư mục đó cùng tạo thành một cấu hình.

### Shared module và environment root module

Shared module chứa logic triển khai có thể tái sử dụng. Root module môi trường chịu trách nhiệm cung cấp giá trị cụ thể và kết nối các module.

Ví dụ `environments/dev/main.tf`:

```hcl
module "network" {
  source = "../../modules/network"

  name       = "platform-dev"
  vpc_cidr   = var.vpc_cidr
  subnet_map = var.subnet_map
}

module "application" {
  source = "../../modules/application"

  environment = var.environment
  network_id  = module.network.network_id
  subnet_ids  = module.network.private_subnet_ids
  instance_type = var.instance_type
}
```

`environments/staging/main.tf` và `environments/production/main.tf` có thể gọi cùng module source nhưng truyền giá trị khác. Khi các root module cần cùng một logic, hãy đặt logic đó trong child module thay vì sao chép toàn bộ resource block sang từng môi trường.

### Tránh sao chép cấu hình giữa các môi trường

Sao chép nhiều file `main.tf` giống nhau vào dev, staging và production làm tăng nguy cơ lệch cấu hình. Một môi trường có thể nhận bản sửa lỗi nhưng môi trường khác bị bỏ sót.

Ưu tiên:

- Đặt logic resource dùng chung trong child module.
- Đưa giá trị thay đổi theo môi trường vào input variables.
- Giữ các khác biệt có chủ đích trong root module hoặc tệp biến riêng.
- Dùng version constraint hoặc commit reference để kiểm soát module source.
- Review thay đổi module như một thay đổi có thể ảnh hưởng nhiều consumer.

Không nên trừu tượng hóa mọi khác biệt thành hàng chục biến chỉ để ba root module giống hệt nhau. Nếu một môi trường có kiến trúc hoặc yêu cầu bảo mật khác biệt thực sự, hãy thể hiện khác biệt đó rõ ràng trong cấu hình.

## 4. Backend và state riêng cho từng môi trường

Tách root module nhưng dùng chung một state sẽ làm mất mục tiêu cô lập. Mỗi môi trường cần có state location riêng, ví dụ backend key hoặc workspace phù hợp với thiết kế.

Ví dụ S3 backend trong `environments/dev/backend.tf`:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Trong `environments/staging/backend.tf`, key có thể là:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/staging/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Trong `environments/production/backend.tf`, key có thể là:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Các ví dụ dùng AWS S3 backend với native lock file, được hỗ trợ từ Terraform 1.10 trở lên. Cần xác minh phiên bản Terraform và cơ chế locking của backend thực tế; backend khác có cấu hình riêng.

### State key phải khác nhau

Nếu dev và production cùng dùng key `platform/terraform.tfstate`, cả hai root module có thể đọc/ghi cùng một state. Đây là cấu hình nguy hiểm vì một lần apply từ dev có thể tác động đến mapping của production.

Hãy xác định state identity dựa trên backend, key/path và workspace. Mỗi môi trường phải có state riêng, quyền đọc/ghi riêng theo nhu cầu và state locking phù hợp.

| Môi trường | Ví dụ state key | Mục tiêu |
| --- | --- | --- |
| Dev | `platform/dev/terraform.tfstate` | Thử nghiệm và phát triển. |
| Staging | `platform/staging/terraform.tfstate` | Kiểm tra trước production. |
| Production | `platform/production/terraform.tfstate` | Quản lý hạ tầng production với quyền hạn chế. |

### Bảo vệ state theo môi trường

State có thể chứa dữ liệu nhạy cảm. Ngoài việc tách key, cần:

- Bật mã hóa khi lưu và TLS khi truyền.
- Phân quyền backend theo môi trường hoặc vai trò.
- Bật locking để ngăn các thao tác đồng thời trên cùng state.
- Bật versioning hoặc backup theo chính sách phục hồi.
- Ghi audit log truy cập và thay đổi state khi dịch vụ hỗ trợ.
- Hạn chế quyền đọc raw state và plan artifact.

Không coi việc dùng chung một bucket là sai trong mọi trường hợp. Có thể dùng cùng storage service nhưng phải tách key, quyền, policy và quy trình rõ ràng. Với môi trường có yêu cầu cách ly cao, cân nhắc tài khoản hoặc backend riêng.

## 5. Provider configuration và credential riêng

Các môi trường có thể nằm ở cloud account hoặc project khác nhau. Root module nên cấu hình provider target rõ ràng và để credential được cấp từ môi trường chạy thay vì hard-code vào HCL.

Ví dụ `providers.tf`:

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

  default_tags {
    tags = {
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}
```

Credential được cấp qua môi trường chạy, ví dụ workload identity/OIDC hoặc role của runner. Không ghi access key hoặc secret key trực tiếp trong `provider` block hay tệp `.tfvars` được commit.

### Tách account hoặc project theo môi trường

Một mô hình thường dùng:

| Môi trường | Cloud account/project | Quyền của pipeline |
| --- | --- | --- |
| Dev | Account/project phát triển | Có thể cấp quyền tạo và xóa tài nguyên thử nghiệm trong phạm vi giới hạn. |
| Staging | Account/project tiền production | Quyền thay đổi theo phê duyệt và policy kiểm thử. |
| Production | Account/project production | Executor riêng, quyền tối thiểu và approval gate. |

Nếu tổ chức dùng chung account, cần ít nhất phân tách role, network, naming, tag, quota và quyền backend. Tách account thường tạo ranh giới mạnh hơn cho credential và tài nguyên.

### Provider alias cho nhiều account

Một root module đôi khi cần truy cập nhiều account, ví dụ tạo tài nguyên trong account ứng dụng và đọc thông tin từ account mạng trung tâm. Có thể dùng provider alias:

```hcl
provider "aws" {
  alias  = "network"
  region = var.aws_region

  assume_role {
    role_arn = var.network_read_role_arn
  }
}

data "aws_vpc" "shared" {
  provider = aws.network
  id       = var.shared_vpc_id
}
```

Chỉ dùng alias khi root module thực sự cần nhiều provider configuration. Hãy đặt tên alias theo vai trò, truyền provider vào child module một cách rõ ràng và xác nhận mỗi data source/resource dùng đúng account. Không dựa vào tên thư mục để suy ra provider target.

## 6. Biến và khác biệt cấu hình theo môi trường

Root module có thể dùng cùng tên input variable nhưng nhận giá trị khác nhau qua tệp `.tfvars` riêng.

`variables.tf`:

```hcl
variable "environment" {
  description = "Tên môi trường triển khai"
  type        = string
}

variable "aws_region" {
  description = "AWS region cho môi trường"
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block của VPC"
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance cho workload"
  type        = string
}
```

`dev.tfvars`:

```hcl
environment   = "dev"
aws_region    = "ap-southeast-1"
vpc_cidr      = "10.10.0.0/16"
instance_type = "t3.small"
```

`staging.tfvars`:

```hcl
environment   = "staging"
aws_region    = "ap-southeast-1"
vpc_cidr      = "10.20.0.0/16"
instance_type = "t3.medium"
```

`production.tfvars`:

```hcl
environment   = "production"
aws_region    = "ap-southeast-1"
vpc_cidr      = "10.30.0.0/16"
instance_type = "m7i.large"
```

Các giá trị trên là minh họa. CIDR, instance type và region phải phù hợp kiến trúc thực tế, quota và yêu cầu dịch vụ. Tệp biến production nên được review kỹ vì có thể làm thay đổi đáng kể chi phí và năng lực hệ thống.

### Tệp biến không phải nơi lưu secret mặc định

Các tệp `.tfvars` có thể được commit nếu chỉ chứa cấu hình không nhạy cảm và được review. Nếu có secret, không commit file đó. Dùng secret manager, workload identity hoặc biến môi trường được bảo vệ. `sensitive = true` che hiển thị trong một số đầu ra Terraform nhưng không loại giá trị khỏi state hoặc saved plan.

### Không để default che giấu môi trường

Các giá trị quan trọng như `environment`, account ID, region hoặc state key không nên có default dễ làm người chạy vô tình triển khai nhầm. Có thể yêu cầu truyền rõ input hoặc kiểm tra bằng validation:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}
```

Validation kiểm tra giá trị đầu vào, nhưng không xác minh credential đang trỏ đúng account. Pipeline cần kiểm tra identity thực tế trước khi plan/apply.

## 7. Gọi cùng module từ các root module khác nhau

Root module có thể gọi shared module bằng đường dẫn tương đối:

```hcl
module "network" {
  source = "../../modules/network"

  name       = "platform-${var.environment}"
  vpc_cidr   = var.vpc_cidr
  subnet_map = var.subnet_map
}
```

Khi cấu trúc thư mục thay đổi, cần kiểm tra lại đường dẫn `source`. Terraform giải quyết local module source dựa trên vị trí cấu hình root module. Không giả định đường dẫn được tính từ thư mục repository hoặc thư mục shell bất kỳ.

### Dùng module version được kiểm soát

Khi module được phát hành qua Registry hoặc Git, root module có thể ghim version hoặc ref:

```hcl
module "network" {
  source  = "app.terraform.io/company/network/aws"
  version = "~> 2.4"

  name     = "platform-${var.environment}"
  vpc_cidr = var.vpc_cidr
}
```

Với local module dùng chung trong cùng repository, thay đổi source code có thể ảnh hưởng đến tất cả root module sử dụng đường dẫn đó ở lần init/plan kế tiếp. Nếu muốn promote từng phiên bản module qua dev, staging và production, có thể phát hành module có version, tag hoặc commit SHA bất biến và cập nhật từng root module theo lộ trình.

Không nên để production tự động nhận mọi thay đổi trên nhánh module đang phát triển. Hãy xác định revision được kiểm thử và dùng cùng revision đó khi promote.

## 8. Thư mục riêng và Terraform workspaces khác nhau thế nào?

Terraform CLI workspace cho phép một cấu hình root module sử dụng nhiều state độc lập trong cùng backend hỗ trợ workspace. Đây là một cơ chế khác với việc tạo thư mục/root module riêng.

| Tiêu chí | Thư mục/root module riêng | CLI workspace |
| --- | --- | --- |
| Cấu hình HCL | Có thể có cấu hình riêng theo môi trường | Thường dùng cùng một cấu hình root module |
| State | Tách theo backend key/location và cấu hình của từng root | Tách theo workspace trong cùng backend |
| Khác biệt môi trường lớn | Thể hiện rõ trong file và cấu hình | Có thể cần nhiều điều kiện/biến theo workspace |
| Provider/account | Có thể cấu hình riêng theo root module | Có thể thay đổi theo biến, nhưng cần kiểm soát chặt |
| Quyền triển khai | Dễ gắn pipeline và credential riêng cho từng root | Cần ánh xạ workspace với quyền và approval tương ứng |
| Rủi ro chạy nhầm | Chạy nhầm thư mục hoặc backend | Chọn nhầm workspace |

### Khi nào nên chọn thư mục riêng?

Ưu tiên root module riêng khi môi trường có một hoặc nhiều khác biệt lớn:

- Cloud account hoặc project khác nhau.
- Backend/state location hoặc quyền truy cập khác nhau.
- Kiến trúc, resource set hoặc provider configuration khác nhau.
- Quy trình approval, release và executor khác nhau.
- Production cần ranh giới review và vận hành rõ ràng.

### Khi nào workspace có thể phù hợp?

CLI workspace có thể phù hợp khi các môi trường là những bản triển khai tương tự của cùng một cấu hình, chỉ khác một số biến và có cùng mô hình backend/quyền vận hành. Ví dụ tạo các bản môi trường thử nghiệm ngắn hạn từ một root module.

Workspace không phải cơ chế cách ly bảo mật. Người có quyền truy cập backend và provider vẫn có thể thao tác nhiều workspace. Không dùng workspace như ranh giới thay thế cho cloud account, IAM hoặc chính sách approval.

### Có thể kết hợp cả hai

Một repository có thể dùng thư mục riêng cho dev, staging và production, trong khi mỗi thư mục có workspace `default` riêng. Hoặc một root module cho môi trường thử nghiệm có thể dùng nhiều workspace tạm thời. Điều quan trọng là state identity và quyền truy cập phải được hiểu rõ, tránh dùng nhiều lớp state selection khiến người vận hành khó xác định đích triển khai.

## 9. Chạy Terraform đúng thư mục và đúng môi trường

Với cấu trúc thư mục riêng, người vận hành cần chuyển vào đúng root module trước khi chạy Terraform.

Ví dụ cho dev:

```bash
cd environments/dev
terraform init
terraform workspace show
terraform plan -var-file="dev.tfvars"
```

Ví dụ cho staging:

```bash
cd environments/staging
terraform init
terraform workspace show
terraform plan -var-file="staging.tfvars"
```

Ví dụ cho production:

```bash
cd environments/production
terraform init
terraform workspace show
terraform plan -var-file="production.tfvars"
```

Các lệnh trên chỉ minh họa luồng thao tác. Trước khi apply, hãy kiểm tra backend, workspace, account/project, region, biến và plan. Không dùng cùng một saved plan cho nhiều môi trường; plan gắn với state và ngữ cảnh đã tạo ra nó.

### Kiểm tra trước khi plan/apply

Một bước xác nhận ngữ cảnh có thể gồm:

```bash
terraform version
terraform workspace show
terraform providers
```

Đồng thời xác minh cloud identity bằng công cụ chính thức của provider. Ví dụ với AWS, kiểm tra account ID và role hiện tại trước khi thực hiện plan hoặc apply production. Không suy luận account chỉ từ tên thư mục `production`.

### Không chia sẻ working directory giữa các job không được phối hợp

Mỗi job CI nên có workspace filesystem riêng hoặc cơ chế checkout an toàn. Không để hai job ghi đè file `.terraform`, saved plan hoặc file biến tạm trong cùng một thư mục làm việc. State locking bảo vệ backend state, không bảo vệ các file local bị hai job cùng sửa.

## 10. Quy trình promote từ dev qua staging đến production

Tách root module giúp nhóm triển khai cùng một phiên bản module qua các môi trường theo thứ tự có kiểm soát.

```mermaid
flowchart TD
    A[Thay đổi module hoặc root configuration] --> B[Plan và kiểm tra ở dev]
    B --> C{Dev đạt yêu cầu?}
    C -- Không --> A
    C -- Có --> D[Promote cùng revision sang staging]
    D --> E[Plan, kiểm thử tích hợp và review staging]
    E --> F{Staging đạt yêu cầu?}
    F -- Không --> A
    F -- Có --> G[Approval production]
    G --> H[Plan production với state và biến production]
    H --> I[Review tác động production]
    I --> J[Executor apply saved plan]
    J --> K[Post-deployment checks]
```

Promote cùng revision không có nghĩa dùng chung plan file. Mỗi môi trường có state, biến và provider target riêng, nên phải tạo plan riêng cho từng môi trường.

### Cùng module version, khác environment inputs

Một quy trình tốt cố gắng dùng cùng module version ở cả ba môi trường. Khác biệt về kích thước instance, số replica, CIDR hoặc feature flag được truyền qua input đã kiểm soát.

Ví dụ:

| Thuộc tính | Dev | Staging | Production |
| --- | --- | --- | --- |
| Module version | `2.4.1` | `2.4.1` | `2.4.1` |
| Instance type | `t3.small` | `t3.medium` | `m7i.large` |
| Replicas | 1 | 2 | 4 |
| Approval | Nhẹ hoặc tự động | Review nhóm | Approval production |
| Executor | Dev identity | Staging identity | Production identity |

Giá trị chỉ minh họa. Nếu production cần hotfix riêng, cần ghi nhận revision đó và đồng bộ trở lại các nhánh hoặc phiên bản chung theo quy trình release.

### Plan phải được tạo riêng cho mỗi môi trường

Không tạo saved plan ở dev rồi apply lên staging hoặc production. Plan bao gồm thông tin state, provider và biến của môi trường đã tạo nó. Pipeline cần tạo saved plan mới trong root module tương ứng, lưu artifact với quyền phù hợp và gắn approval với đúng environment.

## 11. CI/CD cho nhiều root module

Pipeline nên xác định root module dựa trên thay đổi trong repository và policy của dự án. Khi module dùng chung thay đổi, có thể cần chạy plan cho tất cả môi trường sử dụng module đó. Khi chỉ thay đổi `environments/dev`, không nhất thiết phải plan production nếu không có dependency hoặc policy yêu cầu.

### Pipeline theo môi trường

Một job có thể nhận environment rõ ràng và chạy trong thư mục tương ứng:

```yaml
jobs:
  plan-dev:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: environments/dev
    steps:
      - uses: actions/checkout@v4
      - run: terraform init -lockfile=readonly
      - run: terraform validate
      - run: terraform plan -input=false -var-file=dev.tfvars -out=dev.tfplan
```

Job staging và production cần working directory, biến, credential, backend và approval tương ứng. Ví dụ chỉ minh họa cách chọn root module; pipeline thật cần bảo vệ artifact và approval, đồng thời không in state hoặc JSON plan có dữ liệu nhạy cảm ra log.

### Phân quyền theo môi trường

- Dev có thể dùng role cho phép tạo/xóa tài nguyên thử nghiệm trong account riêng.
- Staging dùng role có quyền gần production nhưng phạm vi account/project staging.
- Production chỉ dùng executor identity được bảo vệ bởi approval gate và quyền tối thiểu.

Nếu cùng một role có quyền quản trị tất cả account, việc tách thư mục không mang lại ranh giới bảo mật tương ứng. Credential và quyền backend phải được phân tách thực chất.

### Concurrency theo state

Mỗi root module/state cần concurrency group ổn định. Ví dụ hai workflow cùng apply `environments/production` phải dùng chung group, dù chúng có tên workflow khác nhau. Backend locking vẫn phải bật vì người dùng có thể chạy Terraform từ máy cá nhân hoặc một pipeline khác.

Nếu hai root module có state riêng nhưng cùng quản lý một remote resource, state lock và concurrency group riêng không ngăn xung đột. Hãy xác định một state owner cho mỗi resource và dùng output hoặc data source để chia sẻ thông tin.

## 12. Drift và khác biệt ngoài dự kiến giữa các môi trường

Dev, staging và production có thể lệch nhau theo thời gian vì thay đổi thủ công, hotfix, khác biệt provider version hoặc module revision. Cần theo dõi drift riêng cho từng state.

Một lần plan ở dev không cho biết production có drift hay không. Hãy chạy plan với backend, workspace, provider và biến đúng cho từng môi trường. Nếu production có thay đổi ngoài Terraform, xác định nguyên nhân trước khi apply để tránh ghi đè hotfix hợp lệ.

### Giữ module version đồng nhất

Ghi nhận module version hoặc Git commit được sử dụng ở mỗi môi trường. Nếu dev dùng phiên bản mới nhưng production vẫn ở phiên bản cũ, sự khác biệt đó có thể là chủ đích trong giai đoạn promote. Tuy nhiên, cần có release record và lộ trình rõ ràng để tránh môi trường bị lệch không kiểm soát.

### So sánh môi trường mà không trộn state

Có thể so sánh cấu hình, module version, input và plan summary giữa các môi trường. Không nên lấy state raw của môi trường này để thay thế hoặc chỉnh state của môi trường khác. Mỗi state là nguồn dữ liệu riêng, có lineage và vòng đời riêng.

## 13. Di chuyển từ một root module dùng nhiều workspace sang thư mục riêng

Một nhóm có thể bắt đầu với một root module và các CLI workspace `dev`, `staging`, `production`, rồi sau đó muốn tách thành thư mục riêng. Đây là thay đổi cấu trúc có ảnh hưởng đến backend và state; không chỉ đơn giản sao chép file `.tf`.

Quy trình migration cần:

1. Lập inventory các resource trong từng workspace.
2. Ghi lại backend, workspace, provider configuration và input hiện tại.
3. Tạo thư mục root module mới cho từng môi trường.
4. Tái cấu trúc HCL và chuyển các khác biệt thành input rõ ràng.
5. Giữ nguyên resource address hoặc chuẩn bị `moved` block khi địa chỉ thay đổi.
6. Xác định state location đích cho từng root module.
7. Sao lưu state trước khi migration.
8. Thực hiện chuyển state theo quy trình backend/Terraform phù hợp, không để hai root module cùng quản lý một remote resource.
9. Chạy plan ở từng root module mới và kiểm tra không có replacement hoặc destroy ngoài ý muốn.
10. Chỉ mở lại pipeline sau khi xác nhận ownership, backend và workspace.

Không chạy apply từ thư mục mới với state rỗng trước khi mapping được chuyển hoặc import đúng. Terraform có thể đề xuất tạo lại toàn bộ hạ tầng đang tồn tại.

### Địa chỉ resource thay đổi khi chuyển root module

Resource address trong state có thể bao gồm module path. Nếu resource chuyển từ root module cũ sang module con hoặc root module mới, địa chỉ có thể khác. Cần dùng state move/import hoặc quy trình migration đã kiểm thử để giữ mapping. `moved` block hữu ích cho việc đổi địa chỉ trong phạm vi cấu hình/state mà Terraform hỗ trợ; nó không tự chuyển resource giữa hai backend state độc lập trong mọi trường hợp.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plan ở production đề xuất tạo lại toàn bộ resource | Đang dùng state rỗng, sai backend/key hoặc sai workspace. | Dừng apply; xác minh backend, workspace và state mapping. |
| Dev và staging ghi đè state của nhau | Hai root module dùng chung state key. | Tách state identity và kiểm tra lại backend configuration. |
| Chạy lệnh trong sai môi trường | Working directory hoặc `-var-file` không đúng. | In/kiểm tra root path, workspace, biến và provider identity trong pipeline. |
| Module local thay đổi làm production đổi theo ngay | Root module dùng chung source path đang thay đổi. | Ghim revision hoặc phát hành module version để promote có kiểm soát. |
| Staging và production lệch cấu hình không rõ lý do | Tệp biến, module version hoặc hotfix không được ghi nhận. | So sánh release record, input và plan theo từng môi trường. |
| Credential dev có thể thay đổi production | Dùng chung role có quyền quá rộng. | Tách service identity và quyền backend/provider theo môi trường. |
| Saved plan dev được dùng ở production | Pipeline không gắn artifact với environment. | Tạo plan riêng theo state, biến và provider của từng môi trường. |
| Hai pipeline cùng thay đổi một state | Thiếu concurrency group hoặc backend locking. | Dùng chung concurrency key theo state và bật backend lock. |
| Tách thư mục làm resource bị replacement | Resource address hoặc state mapping thay đổi. | Sao lưu state, lập kế hoạch migration và review plan trước apply. |

## 15. Quy trình vận hành theo môi trường

1. **Chọn root module:** xác định thư mục đúng với môi trường cần triển khai.
2. **Kiểm tra backend:** xác nhận state key/location và locking.
3. **Kiểm tra workspace:** xác nhận workspace trong root module nếu có sử dụng.
4. **Kiểm tra provider identity:** xác minh account/project, region và role thực tế.
5. **Nạp biến:** sử dụng tệp biến đúng môi trường và secret store được bảo vệ.
6. **Khởi tạo:** chạy `terraform init` với lock file theo quy trình dự án.
7. **Kiểm tra cấu hình:** chạy fmt/validate và các kiểm tra tự động.
8. **Tạo plan riêng:** lưu plan theo environment và commit cụ thể.
9. **Review:** kiểm tra resource actions, drift, replacement, quota và bảo mật.
10. **Approval:** yêu cầu mức phê duyệt phù hợp với môi trường.
11. **Apply:** executor dùng đúng saved plan và credential riêng.
12. **Xác minh:** kiểm tra state, output, health check và metric.
13. **Ghi nhận:** lưu module version, commit, plan artifact, approval và kết quả triển khai.

## 16. Checklist thiết kế thư mục và root module

**Cấu trúc**

- Mỗi môi trường có root module rõ ràng chưa?
- Logic dùng chung có được đóng gói thành child module không?
- Có sao chép HCL quá nhiều giữa các môi trường không?
- Các khác biệt có chủ đích được biểu diễn bằng input hoặc cấu hình riêng không?

**State và backend**

- Mỗi môi trường có state identity riêng không?
- Backend key/path và workspace có rõ ràng không?
- State locking, encryption, backup và quyền truy cập đã được cấu hình chưa?
- Có remote resource nào bị quản lý từ nhiều state không?

**Provider và biến**

- Provider target đúng account/project và region không?
- Credential có được tách theo môi trường và least privilege không?
- Tệp biến có đúng root module và không chứa secret được commit không?
- Các giá trị quan trọng có được xác nhận trước plan/apply không?

**Release và CI/CD**

- Module version/revision có được ghi nhận và promote có kiểm soát không?
- Saved plan có được tạo riêng cho từng môi trường không?
- Approval gate và executor identity có khác nhau theo mức rủi ro không?
- Concurrency group có dựa trên state identity không?
- Có post-deployment check và audit record không?

## Kết luận

Thư mục hoặc root module riêng giúp thể hiện ranh giới giữa dev, staging và production trong cấu hình Terraform. Khi kết hợp shared modules, backend/state riêng, provider identity và biến theo môi trường, nhóm có thể tái sử dụng logic mà vẫn kiểm soát độc lập việc triển khai. Cần giữ state identity rõ ràng, promote cùng module revision qua từng môi trường, tạo plan riêng cho mỗi state và bảo vệ quyền apply. Cấu trúc thư mục chỉ có ý nghĩa khi backend, credential, ownership và pipeline cũng được tách đúng phạm vi.
