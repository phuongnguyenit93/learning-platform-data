# Tách state theo môi trường và giới hạn phạm vi thay đổi

## 1. Mục tiêu học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành hạ tầng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, database đến container, serverless và quan sát vận hành. Bài thuộc chương **IaC và tự động hóa**, giải quyết câu hỏi: **làm thế nào để một thay đổi hạ tầng ở dev không vô tình tác động tới staging, production hoặc các thành phần không liên quan?**

Sau bài học, người học có thể:

1. Giải thích Terraform state là gì, vì sao một state quá lớn làm tăng phạm vi tác động (*blast radius*) của thay đổi.
2. Thiết kế ranh giới state theo **môi trường** và **vòng đời thành phần** như network, compute, data.
3. Cấu hình remote backend trên **Alibaba Cloud OSS** và khóa state bằng **Tablestore**, đồng thời bảo vệ state khỏi đọc/sửa trái phép.
4. Tổ chức module tái sử dụng và root module riêng để thực thi dev, staging, prod; không nhầm Terraform workspace với ranh giới bảo mật.
5. Xây dựng quy trình `init → validate → plan → review → apply` có định danh rõ môi trường, tài khoản cloud, state key và vùng địa lý.
6. Di chuyển tài nguyên giữa các state, xử lý drift hoặc state lock theo quy trình an toàn, không tạo tài nguyên trùng hay xóa nhầm.
7. Kiểm chứng bằng bài lab rằng thay đổi của một môi trường không xuất hiện trong kế hoạch áp dụng của môi trường khác.

## 2. Bài toán: một state quản lý mọi thứ

Giả sử nền tảng học tập chạy trên Alibaba Cloud có ba môi trường:

- **dev:** ECS kích thước nhỏ, mạng phục vụ phát triển và kiểm thử nhanh.
- **staging:** gần giống production, dùng chạy migration và kiểm thử tích hợp.
- **prod:** có ECS/ACK, ApsaraDB RDS, OSS và tài nguyên mạng quan trọng.

Nhóm mới triển khai IaC đôi khi dùng cùng một root Terraform, cùng backend và cùng danh tính có quyền rộng để quản lý cả ba môi trường. Một lần sửa module hoặc biến đầu vào có thể khiến Terraform tạo kế hoạch thay đổi vượt ngoài phạm vi dự kiến. Khi có người chạy nhầm `terraform apply` từ thư mục không đúng, rủi ro càng tăng.

**Terraform state** là dữ liệu Terraform dùng để ánh xạ các resource address trong cấu hình tới tài nguyên thực trên cloud, cùng thông tin thuộc tính và quan hệ phụ thuộc. State **không phải** danh sách yêu cầu khai báo; các tệp `.tf` thể hiện cấu hình mong muốn, còn state thể hiện những gì Terraform đã ghi nhận đang quản lý.

Ví dụ đơn giản:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Resource address | `module.network.alicloud_vpc.main` | Định danh logic bên trong một state |
| Resource ID trên Alibaba Cloud | `vpc-example-id` | Định danh tài nguyên thật do provider đọc/ghi |
| Backend | OSS bucket + object key | Nơi lưu state |
| State lock | Khóa trong Tablestore | Ngăn hai tiến trình ghi cùng state đồng thời |
| Root module | `environments/prod/network` | Đơn vị thực thi `plan/apply` |
| Provider credentials | RAM role hoặc STS session của CI | Quyền thực sự để thay đổi API Alibaba Cloud |

Một state chung cho cả VPC, RDS, ECS của dev và prod tạo ra các vấn đề:

- Quyền của người áp dụng cấu hình thường đủ sửa nhiều thành phần không liên quan.
- File state có thể chứa thông tin nhạy cảm của toàn bộ phạm vi được quản lý.
- Một bản `plan` dài, nhiều nguồn thay đổi, khó xác minh có lệnh xóa thay tài nguyên quan trọng hay không.
- Tác vụ `apply` giữ lock trên cả state, làm chậm công việc độc lập của nhiều nhóm.
- Khi cần rollback/di chuyển/import, thao tác trên state có phạm vi lớn và khó kiểm soát.

**Ranh giới state quyết định Terraform đang quản lý những tài nguyên nào trong một lần chạy.** Nó giúp thu nhỏ phạm vi thay đổi, nhưng **không tự giới hạn quyền IAM/RAM của người chạy**. Cần đồng thời tách state, quyền, pipeline, tài khoản cloud và quy trình phê duyệt.

## 3. Nguyên tắc thiết kế ranh giới state

### 3.1. Tách trước hết theo môi trường

Ví dụ phân vùng:

~~~text
Alibaba Cloud organization
├── Dev account
│   ├── dev/network/terraform.tfstate
│   ├── dev/compute/terraform.tfstate
│   └── dev/data/terraform.tfstate
├── Staging account
│   ├── staging/network/terraform.tfstate
│   ├── staging/compute/terraform.tfstate
│   └── staging/data/terraform.tfstate
└── Prod account
    ├── prod/network/terraform.tfstate
    ├── prod/compute/terraform.tfstate
    └── prod/data/terraform.tfstate
~~~

Cây trên mô tả **logic phân tách**, không bắt buộc các state phải lưu chung một bucket. Với các môi trường cần cô lập cao, nên bố trí **tài khoản Alibaba Cloud khác nhau**, role thực thi khác nhau và thường là bucket/namespace lưu state cũng khác nhau. Dù chỉ có một tài khoản để làm lab, mỗi môi trường vẫn phải có **object key state riêng** và role/policy được giới hạn.

Không được dùng chung một `key` cho dev và prod. Hai root độc lập trỏ vào cùng một object state có thể cùng "sở hữu" một tập tài nguyên, tạo kế hoạch sai lệch hoặc ghi đè kết quả lẫn nhau.

### 3.2. Tách thêm theo vòng đời và nhóm sở hữu

Trong một môi trường, không nên gom mọi thứ vào một state nếu chúng có vòng đời và người chịu trách nhiệm khác nhau:

| State | Tài nguyên điển hình | Nhóm sở hữu | Nhịp thay đổi |
| --- | --- | --- | --- |
| `network` | VPC, vSwitch, route, NAT, security group nền tảng | Platform/network | Ít thay đổi |
| `data` | RDS, OSS bucket dữ liệu, cơ chế backup | Database/platform | Thay đổi được kiểm soát |
| `compute` | ECS, SLB/ALB, tài nguyên chạy ứng dụng | Application/platform | Thường xuyên hơn |
| `container` | ACK cluster và một số tài nguyên cấp cụm | Platform/SRE | Trung bình |
| `observability` | SLS, CloudMonitor alarm, dashboard hạ tầng | SRE | Theo vận hành |
| `shared` | Tài nguyên dùng chung thật sự | Platform/security | Riêng biệt, giới hạn quyền |

Tách theo vòng đời giúp không phải mở rộng kế hoạch `apply` của ứng dụng chỉ để sửa một security group cốt lõi hoặc database. Tuy nhiên tách quá nhỏ thành hàng trăm state gây ra nhiều phụ thuộc, nhiều đầu việc vận hành và thứ tự triển khai phức tạp. Lựa chọn ranh giới dựa vào **quyền sở hữu, vòng đời, mức rủi ro, khả năng triển khai độc lập và luồng phụ thuộc**.

**Nguyên tắc sở hữu:** một tài nguyên thật chỉ do **một state** quản lý trực tiếp tại một thời điểm. Hai root cùng khai báo cùng một resource ID là tình trạng phải sửa trước khi apply tiếp.

### 3.3. Blast radius là tập hợp nhiều lớp bảo vệ

~~~mermaid
flowchart TB
    A["Pull request thay đổi hạ tầng"] --> B["Chọn environment + stack"]
    B --> C["Root module + state key riêng"]
    C --> D["RAM role giới hạn môi trường"]
    D --> E["terraform plan của đúng stack"]
    E --> F{"Chính sách và người duyệt chấp nhận?"}
    F -->|Có| G["apply đúng saved plan<br/>trong runner có lock"]
    F -->|Không| H["Sửa lại / từ chối"]
    G --> I["Kiểm tra tài nguyên và drift"]
~~~

Ngay cả khi code đã tách state, credential có quyền xóa mọi RDS trong tài khoản prod vẫn là rủi ro. Phạm vi thay đổi thực tế chịu ảnh hưởng đồng thời bởi:

1. **Phạm vi state:** tài nguyên có trong graph Terraform của root.
2. **Phạm vi API:** quyền Alibaba Cloud RAM của role thực thi.
3. **Phạm vi triển khai:** pipeline chỉ cho phép root, môi trường, branch/commit và sự phê duyệt phù hợp.
4. **Phạm vi mạng và tổ chức:** tài khoản, VPC, region, resource group và các guardrail khác.
5. **Phạm vi review:** có đọc kỹ các action `create/update/delete/replace` trước `apply` hay không.

## 4. Remote state trên Alibaba Cloud: OSS + Tablestore

### 4.1. Vì sao không dùng state local cho team?

Mặc định, Terraform có thể lưu dữ liệu vào `terraform.tfstate` trên máy chạy. Nếu mỗi người có bản state local riêng, người này không biết người khác đã tạo tài nguyên gì. File bị mất, ghi đè hoặc vô tình commit lên git cũng gây nguy hiểm.

**OSS backend** lưu state vào một object theo `bucket + prefix + key`. **Tablestore** hỗ trợ khóa state để tránh hai tiến trình cùng sửa cùng một state. Đây là mô hình được Alibaba Cloud hướng dẫn cho Terraform dùng chung. <https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend>

~~~mermaid
sequenceDiagram
    participant CI1 as CI job A
    participant TS as Tablestore Lock
    participant OSS as OSS State
    participant API as Alibaba Cloud APIs
    participant CI2 as CI job B
    CI1->>TS: Yêu cầu lock state dev/network
    TS-->>CI1: Cấp lock
    CI1->>OSS: Đọc state
    CI2->>TS: Yêu cầu lock cùng state
    TS-->>CI2: Từ chối / chờ
    CI1->>API: Plan/Apply trên tài nguyên đã chọn
    CI1->>OSS: Ghi state mới
    CI1->>TS: Mở khóa
    CI2->>TS: Thử lại theo timeout đã cấu hình
~~~

Nếu job A thao tác `dev/network` và job B thao tác `prod/data` trên **hai key state khác nhau**, chúng có thể tiến hành độc lập theo chính sách khóa và hạn mức backend. Việc dùng cùng một Tablestore lock table không có nghĩa toàn bộ state bị khóa chung một lần; lock được xác định theo state cụ thể.

**Lock không bảo vệ khỏi người dùng có quyền Alibaba Cloud sửa tài nguyên trực tiếp qua Console/API.** Nó chỉ điều phối các thao tác Terraform trên state qua backend hỗ trợ.

### 4.2. Chuẩn bị backend trước khi chạy Terraform

Trong lab, chuẩn bị:

- Một OSS bucket riêng để lưu state, ACL `private`, Block Public Access nếu khả dụng, bật mã hóa và versioning/giữ bản sao theo chính sách.
- Một Tablestore instance và bảng dùng để khóa state. Với backend OSS hiện hành, bảng có primary key `LockID` kiểu `String`.
- RAM role dành cho pipeline với quyền tối thiểu trên object state cần quản lý và thao tác khóa Tablestore.
- Cấu hình endpoint OSS/Tablestore và region chính xác; nếu truy cập qua mạng riêng, kiểm tra route/DNS.
- Quy tắc không xóa bucket, object state hoặc lock table bằng chính root Terraform đang phụ thuộc vào chúng.

**Bootstrap** kho state cần là tác vụ có vòng đời riêng: tạo thủ công theo quy trình kiểm soát hoặc bằng một root bootstrap có state độc lập. Không nên tạo bucket/backend bằng cùng state đang cần bucket đó để khởi tạo.

### 4.3. Backend block và cấu hình theo môi trường

Tại mỗi **root module** có tệp `backend.tf`:

~~~hcl
terraform {
  backend "oss" {}
}
~~~

Backend **không nhận trực tiếp biến `var.environment`** như provider hay resource. Thay vì cố viết `key = var.env`, dùng **partial backend configuration** và cung cấp tệp cấu hình của đúng root lúc `terraform init`.

Ví dụ tại `environments/dev/network/backend.tfbackend`:

~~~hcl
# Cấu hình backend cho dev/network, KHÔNG chứa AccessKey hay mật khẩu
bucket              = "example-company-terraform-state"
region              = "ap-southeast-1"
prefix              = "learning-platform"
key                 = "dev/network/terraform.tfstate"
acl                 = "private"
encrypt             = true
tablestore_endpoint = "https://<ots-instance>.ap-southeast-1.ots.aliyuncs.com"
tablestore_table    = "terraform-state-locks"
~~~

Object state theo cách ghép của OSS backend ở ví dụ là:

~~~text
oss://example-company-terraform-state/learning-platform/dev/network/terraform.tfstate
~~~

Ví dụ tương ứng cho `environments/prod/network/backend.tfbackend` phải dùng một key khác, và có thể dùng **bucket/account/role prod riêng**:

~~~hcl
bucket              = "example-company-prod-tfstate"
region              = "ap-southeast-1"
prefix              = "learning-platform"
key                 = "prod/network/terraform.tfstate"
acl                 = "private"
encrypt             = true
tablestore_endpoint = "https://<prod-ots-instance>.ap-southeast-1.ots.aliyuncs.com"
tablestore_table    = "terraform-state-locks"
~~~

Các hostname/bucket ở đây chỉ là placeholder: phải thay bằng giá trị thực trong tài khoản được phép. Không sử dụng trực tiếp địa chỉ có dấu `<...>`.

Khả năng `encrypt = true` của OSS backend dùng mã hóa phía máy chủ theo lựa chọn backend, không tự thay thế yêu cầu phân quyền. Nếu tổ chức có yêu cầu SSE-KMS, áp chính sách bucket và KMS phù hợp sau khi xác nhận cách backend tương tác. **State có thể chứa dữ liệu nhạy cảm dưới dạng plaintext JSON về mặt nội dung**; mã hóa object không làm nó an toàn khi người dùng đã được cấp quyền đọc state.

### 4.4. Phân quyền và bảo vệ state

| Lớp bảo vệ | Thiết kế |
| --- | --- |
| Bucket/namespace | Dev và prod dùng key khác nhau; môi trường nhạy cảm nên dùng bucket/account riêng |
| RAM | Role CI dev không đọc/ghi state prod; role prod tách quyền đọc, sửa, xóa |
| Tablestore | Chỉ runner được phép thao tác lock table tương ứng |
| Mã hóa | OSS SSE phù hợp, HTTPS/TLS, kiểm soát quyền KMS nếu sử dụng |
| Phục hồi | Bật versioning, quản lý retention, sao lưu và diễn tập khôi phục bản state |
| Chống rò rỉ | Không commit `*.tfstate`, `*.tfstate.backup`, `*.tfplan` hoặc log chứa secret |
| Audit | Theo dõi truy cập OSS, hành động API qua ActionTrail và lịch sử pipeline |
| Độ ổn định | Chặn thay đổi trực tiếp bucket/backend khi đang có `plan/apply` |

**Không đưa AccessKey cố định vào `backend.tfbackend`, `backend.tf` hoặc câu lệnh CLI.** Terraform có thể lưu thông tin backend trong `.terraform/` và saved plan. Sử dụng RAM role hoặc danh tính tạm thời (STS/OIDC được tổ chức cấu hình) cho runner, với secret được cấp qua cơ chế bí mật phù hợp.

## 5. Cấu trúc repository cho nhiều môi trường

Một mẫu dễ kiểm soát là root module tách biệt, còn định nghĩa tài nguyên được tái sử dụng bằng module chung:

~~~text
infra/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── ecs-app/
│       ├── main.tf
│       └── variables.tf
├── environments/
│   ├── dev/
│   │   ├── network/
│   │   │   ├── main.tf
│   │   │   ├── backend.tf
│   │   │   ├── backend.tfbackend
│   │   │   └── dev.tfvars
│   │   └── compute/
│   │       ├── main.tf
│   │       └── backend.tfbackend
│   ├── staging/
│   │   └── network/
│   │       ├── main.tf
│   │       ├── backend.tf
│   │       └── backend.tfbackend
│   └── prod/
│       ├── network/
│       │   ├── main.tf
│       │   ├── backend.tf
│       │   └── backend.tfbackend
│       └── data/
│           ├── main.tf
│           ├── backend.tf
│           └── backend.tfbackend
└── .gitignore
~~~

Ở ví dụ này, từng thư mục dưới `environments/<env>/<stack>` là **một root module độc lập**, có trạng thái riêng. Module dùng chung trong `modules/` **không sở hữu state riêng** nếu nó chỉ được gọi từ các root.

### 5.1. Module network tái sử dụng

`modules/network/main.tf`:

~~~hcl
variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

resource "alicloud_vpc" "main" {
  vpc_name   = format("learning-%s-vpc", var.environment)
  cidr_block = var.vpc_cidr

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

output "vpc_id" {
  value = alicloud_vpc.main.id
}
~~~

Root của dev ở `environments/dev/network/main.tf`:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type = string
}

variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

provider "alicloud" {
  region = var.region
}

module "network" {
  source      = "../../../modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

output "vpc_id" {
  value = module.network.vpc_id
}
~~~

Tệp `environments/dev/network/dev.tfvars`:

~~~hcl
region      = "ap-southeast-1"
environment = "dev"
vpc_cidr    = "10.20.0.0/16"
~~~

Root staging/prod có thể gọi cùng module, nhưng dùng `staging.tfvars` hoặc `prod.tfvars` và backend của chúng. Để tránh lệch provider, áp dụng quy định pin/kiểm tra phiên bản Terraform và provider, commit `.terraform.lock.hcl` của root vào source control sau khi chọn phiên bản được hỗ trợ.

**Lưu ý:** `terraform.lock.hcl` là lock dependency provider, **không phải lock của Terraform state**. Hai loại khóa giải quyết hai vấn đề khác nhau.

### 5.2. Vì sao thư mục riêng thường rõ ràng hơn một root chung với nhiều tfvars?

Nếu dùng một root chung và lần lượt `plan -var-file=dev.tfvars` rồi `plan -var-file=prod.tfvars` nhưng **không đổi backend state**, Terraform vẫn dùng một state cũ. Việc đổi file biến không tự đổi key backend. Khi người vận hành quên `terraform init` sang state tương ứng, một `plan` có thể đề xuất thay đổi lớn hoặc xóa tài nguyên sai môi trường.

Root module riêng tạo ranh giới ở filesystem, backend config và pipeline, giúp hệ thống CI xác định rõ nơi nào được quyền chạy. Có thể dùng một root chung với bootstrap lựa chọn backend chặt chẽ, nhưng đòi hỏi quy trình nghiêm ngặt và tự động hóa mạnh hơn; với hệ thống có production quan trọng, **root riêng + module tái sử dụng** là mẫu dễ kiểm soát.

## 6. Quy trình init, plan và apply có xác nhận phạm vi

### 6.1. Thao tác ở dev/network

Chạy từ thư mục `infra` trong repository:

~~~bash
# Chỉ khởi tạo backend của root dev/network
terraform -chdir=environments/dev/network init \
  -backend-config=backend.tfbackend

# Kiểm tra cấu hình
terraform -chdir=environments/dev/network validate

# Tạo plan có giá trị biến rõ ràng
terraform -chdir=environments/dev/network plan \
  -var-file=dev.tfvars \
  -out=review.tfplan

# Review đầu ra của chính plan đã lưu
terraform -chdir=environments/dev/network show review.tfplan

# Sau khi xác nhận người và hệ thống đúng scope
terraform -chdir=environments/dev/network apply review.tfplan
~~~

Các câu lệnh dùng dấu `\` để xuống dòng cho shell Bash. Trong PowerShell, đặt lệnh trên một dòng hoặc dùng cách xuống dòng của PowerShell. Terraform CLI dùng tham số `-chdir` để chọn root; tuyệt đối không dựa vào thư mục hiện tại một cách mơ hồ.

**Quan trọng:** `review.tfplan` có thể chứa bí mật hoặc giá trị nhạy cảm. Chỉ lưu trong CI artifact bảo vệ, đặt thời hạn ngắn, không commit và không công bố tự do. Saved plan cũng có thể trở nên **stale** nếu state đổi giữa lúc plan và apply; khi đó phải tạo plan mới và duyệt lại.

### 6.2. Preflight trước mọi lần apply

Đầu pipeline, in ra thông tin **không nhạy cảm** để người duyệt nhận biết:

~~~text
Environment: prod
Stack:       network
Repository:  infrastructure
Commit:      3a4f... (mã commit minh họa)
Account:     prod-account-alias
Region:      ap-southeast-1
State:       oss://<prod-bucket>/learning-platform/prod/network/terraform.tfstate
Role:        ci-terraform-prod-network
Plan:        0 add, 1 change, 0 destroy (ví dụ)
~~~

Không in AccessKey, STS token, plaintext password, toàn bộ nội dung state hoặc plan nhạy cảm. ID thực của tài khoản có thể được pipeline kiểm tra bằng API nhận diện danh tính dưới role đã assume; từ chối chạy khi khác tài khoản/region mong đợi.

### 6.3. Các bước bắt buộc trong CI/CD

| Giai đoạn | Kiểm soát | Điều kiện chấp nhận |
| --- | --- | --- |
| Pull request | Format, validate, lint, scan IaC/security | Cấu hình hợp lệ, không lộ secret |
| Plan | Chạy từ root đúng env/stack, bằng RAM role đúng phạm vi | Backend key/account/region trùng khai báo pipeline |
| Review | Hiển thị resource addresses và các thao tác update/replace/delete | Chủ sở hữu xác nhận phạm vi |
| Policy gate | Phân tích plan JSON bằng policy engine nếu có | Thay đổi nhạy cảm được phê duyệt |
| Apply | Một runner được ủy quyền, sử dụng chính saved plan | State lock hợp lệ; không dùng bản kế hoạch khác |
| Verification | Đối chiếu tài nguyên thực, health và giám sát | Không phát sinh drift/lỗi ngoài kế hoạch |
| Audit | Lưu commit, người duyệt, pipeline run, plan summary | Truy xuất được ai thay gì, khi nào |

Cho production, chỉ cho phép pipeline đã được phê duyệt gọi `apply`; hạn chế chạy tay bằng workstation. Tổ chức có thể áp điều kiện duyệt theo môi trường, bảo vệ branch và yêu cầu chủ sở hữu hệ thống data/network xác nhận với thay đổi nhạy cảm.

### 6.4. Giới hạn nguy cơ bằng cấu hình lẫn quyền

Một kế hoạch chỉ có thay đổi trong `prod/network` vẫn có thể ảnh hưởng tới dịch vụ khác **do phụ thuộc kiến trúc** (đổi route, CIDR, ACL). State nhỏ giúp giới hạn đối tượng Terraform sở hữu; nó không phủ nhận blast radius trên hệ thống thật. Review phải xét cả tác động gián tiếp của các resource networking/data.

## 7. Vì sao không dùng workspace làm ranh giới bảo mật duy nhất?

`terraform workspace` cho phép nhiều bản state gắn với cùng một cấu hình/backend; nó hữu ích cho một số môi trường thử nghiệm hoặc cấu hình tương đồng. Tuy nhiên:

- Workspace không tự tạo một **tài khoản Alibaba Cloud** mới.
- Workspace không tạo role RAM riêng hoặc ràng buộc quyền truy cập.
- Một người có quyền backend rộng có thể thấy/sửa state của nhiều workspace.
- Dùng cùng root dễ dẫn tới nhầm workspace hiện tại nếu không có bước xác nhận.
- Các môi trường có kiến trúc khác nhau (prod nhiều subnet, HA database, quy trình phê duyệt chặt) thường cần cấu hình root và quyền rõ hơn.

| Lựa chọn | Phù hợp | Rủi ro / giới hạn |
| --- | --- | --- |
| Một state chung, đổi `tfvars` | Demo nhỏ, không có yêu cầu cô lập | Không tách phạm vi thay đổi, rất dễ nhầm |
| Một root, nhiều workspaces | Thử nghiệm với cấu hình giống nhau, tự động hóa nghiêm ngặt | Workspace không thay thế phân quyền tài khoản |
| Root riêng + state key riêng | Nhiều môi trường, nhóm triển khai độc lập | Cần quản lý module và quy trình chung |
| Root riêng + account/bucket/role riêng | Production cần cô lập cao | Chi phí và vận hành identity nhiều hơn |
| Alibaba Cloud IaC Service với state được quản lý theo task/stack | Muốn thực thi Terraform qua dịch vụ quản lý và kiểm soát template | Phải hiểu ranh giới task, stack, account và nơi lưu state; khi khai báo backend riêng thì trách nhiệm bảo vệ backend theo cấu hình đó |

**Khuyến nghị thực hành:** dev/staging/prod có ít nhất **state key và pipeline riêng**. Production trọng yếu nên có thêm **tài khoản cloud, danh tính runner và quyền state riêng**.

## 8. Giới hạn phạm vi thay đổi: các kỹ thuật cần và không nên lạm dụng

### 8.1. Tách root/module theo quyền sở hữu

Nếu đội ứng dụng thường đổi ECS image hoặc instance type, đừng để họ phải apply state chứa RDS production. Chia root `compute` và `data`; cấp cho role compute quyền API liên quan tới compute, không tự cấp quyền xóa RDS.

### 8.2. Dùng `plan` như hợp đồng review

Đọc kỹ plan:

- `+ create`: có tạo tài nguyên mới không, chi phí và quota thế nào?
- `~ update`: có thay thuộc tính gây mất kết nối không?
- `-/+ replace`: Terraform sẽ tạo lại resource; phải xem dữ liệu, downtime và phụ thuộc.
- `- destroy`: có xóa RDS, OSS bucket, security group hoặc vSwitch đang dùng không?
- Có thay đổi **output** được các stack khác tiêu thụ hay không?

Không duyệt chỉ theo dòng tổng kết nếu plan có thay đổi replacement. Với database, OSS bucket hoặc VPC có dữ liệu/quyền rộng, cần chủ sở hữu phê duyệt cụ thể.

### 8.3. Các flag `-target` và `-replace`

`terraform plan -target=...` thu hẹp graph cho một lần thực thi, nhưng chỉ nên dùng **ngoại lệ để phục hồi hoặc xử lý trường hợp đặc biệt**, không làm quy trình triển khai thường ngày. Target có thể làm kế hoạch không phản ánh toàn bộ cấu hình mong muốn, gây thay đổi dở dang hoặc drift ở phần còn lại.

`-replace` buộc thay một resource cụ thể; có thể gây destroy/create và gián đoạn. Không dùng như cách "thử nhanh" trên production.

Sau thao tác ngoại lệ, chạy một **full plan** trên root liên quan và xử lý các chênh lệch còn lại. Khi muốn giảm phạm vi thường xuyên, hãy **chia state/root hợp lý** thay vì liên tục dùng `-target`.

### 8.4. Không tắt state locking để "chạy cho nhanh"

Khi backend hỗ trợ khóa, Terraform dùng state lock cho thao tác có thể ghi. Nếu không lấy được lock do pipeline khác đang chạy, cần điều tra và chờ/điều phối. Không mặc định thêm `-lock=false` cho `plan/apply`.

Chỉ dùng `terraform force-unlock <LOCK_ID>` sau khi chắc chắn job giữ khóa đã kết thúc, xác nhận đúng state và quy trình vận hành cho phép. Force unlock khi một writer còn chạy có thể tạo hai writer đồng thời và làm hỏng state.

## 9. Phụ thuộc giữa các state: network, compute và data

Giả sử `prod/network` tạo VPC và vSwitch. `prod/compute` cần VPC ID để tạo ECS. Vì hai root có state riêng, không thể dùng tham chiếu `module.network.vpc_id` trực tiếp từ root compute.

Có ba hướng chính:

1. **Provider data source:** truy vấn VPC/vSwitch theo ID hoặc tag ổn định qua Alibaba Cloud API, với quyền đọc tối thiểu.
2. **Truyền đầu vào có kiểm soát:** pipeline lấy output của network và cung cấp ID qua kho cấu hình/parameter catalog nội bộ, không hardcode trong code ứng dụng.
3. **`terraform_remote_state`:** đọc outputs của state network qua backend OSS.

Ví dụ ở root compute:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "oss"

  config = {
    bucket = "example-company-prod-tfstate"
    region = "ap-southeast-1"
    prefix = "learning-platform"
    key    = "prod/network/terraform.tfstate"
  }
}

locals {
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}
~~~

**Lưu ý bảo mật:** người dùng `terraform_remote_state` cần quyền truy cập state nguồn qua backend, không chỉ được xem output mà không xem nội dung state. Vì state nguồn có thể chứa dữ liệu nhạy cảm, ưu tiên provider data source hoặc công bố output đã chọn qua cơ chế cấu hình được phân quyền nếu yêu cầu cô lập cao.

**Phụ thuộc triển khai:** state `network` phải tạo và công bố VPC trước khi `compute` dùng. Khi muốn thay VPC, phải đánh giá downstream consumers trước khi apply, dù Terraform ở root network không trực tiếp quản lý compute.

Không được khai báo cùng VPC trong cả network state và compute state để "cho tiện"; tài nguyên chỉ có một state sở hữu.

## 10. Di chuyển backend hoặc tách state đang dùng

Tách state từ một repository cũ là thao tác có rủi ro. Cần phân biệt hai tình huống:

### 10.1. Chỉ đổi vị trí lưu state, không đổi chủ sở hữu resource

Ví dụ chuyển state local sang OSS, hoặc đổi bucket/key theo một kế hoạch được duyệt:

1. Dừng toàn bộ pipeline/áp dụng cùng root.
2. Sao lưu state hiện tại qua kênh an toàn, kiểm tra có thể phục hồi; không đưa file backup lên git.
3. Cấu hình backend OSS và bảng khóa.
4. Chạy `terraform init -migrate-state` khi đang sử dụng backend cũ và muốn **di chuyển nội dung state** sang backend mới. Kiểm tra các câu hỏi/xác nhận trước khi chấp thuận.
5. Chạy `terraform state list` để xác nhận các resource address vẫn đúng.
6. Chạy `terraform plan`; kỳ vọng **không** xuất hiện create/destroy không chủ đích.
7. Chỉ sau khi nghiệm thu mới ngừng sử dụng backend cũ, cập nhật CI và quyền truy cập.

Nếu chỉ muốn Terraform **kết nối lại cấu hình backend đã có** mà không di chuyển state, có thể dùng `terraform init -reconfigure` theo tình huống tương ứng. **Không dùng `-reconfigure` thay cho `-migrate-state`** khi cần mang state cũ sang nơi mới.

### 10.2. Tách resource ownership từ một state lớn thành nhiều state

Ví dụ trước đây state `prod/all` sở hữu VPC, RDS và ECS; nay muốn chuyển RDS sang `prod/data`. Đây là **di chuyển quyền sở hữu quản lý**, không đơn thuần sao chép object state:

1. Chốt ranh giới resource address và lập bảng mapping từ root cũ sang root mới.
2. Freeze thay đổi, sao lưu state cả nguồn và đích, xác minh không có writer khác.
3. Đảm bảo cấu hình root mới mô tả **đúng tài nguyên đang tồn tại**; xác định các ID thật, attribute và dependency.
4. Dùng quy trình di chuyển state được Terraform version hỗ trợ, hoặc quy trình **remove khỏi quản lý ở nguồn rồi import vào đích** có kiểm soát. Một số phiên bản Terraform hỗ trợ cấu hình `removed` với `destroy = false` và block `import`; phải đối chiếu phiên bản khi thực hiện.
5. Kiểm tra source plan **không đề xuất xóa** tài nguyên vừa chuyển; target plan **không đề xuất tạo trùng hoặc thay thế** tài nguyên.
6. Hoàn tất thay đổi nguồn/đích theo trình tự đã duyệt, đối chiếu resource IDs và ownership, rồi mở lại pipeline.
7. Cập nhật các consumer dùng data source hoặc remote_state output mới.

**Không** copy file state sang hai backend rồi để cả hai cùng quản lý tài nguyên. Cũng không tự ý chạy `terraform state rm` rồi `terraform apply` nếu chưa xác định quá trình import sang state mới; các thao tác này có thể khiến Terraform coi resource đang tồn tại là đối tượng mới phải tạo hoặc đối tượng cũ phải xóa.

### 10.3. Sửa địa chỉ resource trong cùng state

Khi chỉ đổi tên module hoặc resource address trong cùng một state, có thể dùng `moved` block hoặc `terraform state mv` theo phiên bản và quy trình phù hợp. Đây là một trường hợp khác với chuyển resource qua **hai state độc lập**. Sau khi sửa, luôn review plan để chắc chắn Terraform nhận đây là thao tác di chuyển địa chỉ, không phải xóa/tạo lại tài nguyên.

## 11. Drift, locking và phục hồi state

**Drift** xảy ra khi cấu hình thực trên Alibaba Cloud bị sửa ngoài Terraform hoặc trạng thái thực đã thay đổi so với state. Ví dụ, nhân viên sửa security group trực tiếp từ console rồi quên cập nhật HCL.

Cần có quy trình:

- Chạy `terraform plan` định kỳ ở chế độ đọc/đánh giá theo quyền thích hợp; báo cáo thay đổi dự kiến, tránh tự động apply mọi drift.
- Dùng `terraform plan -refresh-only` khi cần phân tích việc đồng bộ **state từ thực tế**, nhưng hiểu rằng thao tác `apply -refresh-only` có thể cập nhật state. Không nhầm thao tác này với việc sửa hạ tầng để khớp lại HCL.
- Đưa các thay đổi hợp lệ phát sinh ngoài Terraform vào source code, qua PR và phê duyệt.
- Cảnh báo khi state lock tồn tại bất thường, quyền OSS/Tablestore thay đổi, object state bị xóa hoặc versioning bất thường.
- Sao lưu/khôi phục có kiểm soát: nếu gặp lỗi persist state, dừng mọi apply và đối chiếu tài nguyên thực trước khi phục hồi phiên bản state.

### Phân biệt các tình huống

| Tình huống | Phản ứng đúng |
| --- | --- |
| `Error acquiring the state lock` | Tìm job đang giữ lock; không áp dụng song song; chỉ force unlock khi chắc chắn stale |
| `AccessDenied` đọc OSS state | Kiểm tra role, bucket policy, object key, region; không mở bucket public |
| `AccessDenied` vào Tablestore | Kiểm tra quyền table và endpoint; không tắt locking để né lỗi |
| Plan đòi tạo lại resource đang tồn tại | Kiểm tra đúng state key/account, import/mapping và drift trước khi apply |
| Plan dev hiển thị resource prod | Dừng chạy, kiểm tra backend, workspace, provider role, biến và target account |
| State hỏng hoặc mất object | Dừng writer, dùng versioning/backup và quy trình phục hồi; xác minh resource IDs thật |
| Resource bị sửa ngoài console | Đánh giá drift, quyết định hợp thức hóa trong code hay đưa thực tế về desired state |
| Một state chứa secret vô tình bị chia sẻ | Thu hồi quyền, xử lý lộ bí mật, xoay vòng credential liên quan nếu cần |

## 12. Bài thực hành: dev và prod có kế hoạch độc lập

### 12.1. Bối cảnh lab

Một nhóm học có quyền tạo hai VPC thử nghiệm trong một hoặc hai tài khoản Alibaba Cloud. Để giảm chi phí, bài lab dùng **VPC** làm tài nguyên demo thay vì RDS/ACK thật. Chọn một region có hỗ trợ dịch vụ và còn quota.

Đặt tên logic:

- `dev/network`: VPC `learning-dev-vpc`, CIDR `10.20.0.0/16`.
- `prod/network`: VPC `learning-prod-vpc`, CIDR `10.30.0.0/16`.

Dù tên có chữ prod, **đây vẫn là môi trường lab**; không kết nối với production thật. Cần tạo backend và lock table trước. Kiểm tra CLI/Alibaba Cloud account/region chính xác, không sử dụng RAM credential có quyền toàn tài khoản nếu không cần.

### 12.2. Các bước thực hiện

**Bước 1: Chuẩn bị hai root.** Dùng cấu trúc ở phần 5. Tạo `backend.tfbackend` cho dev và prod với object key riêng.

**Bước 2: Khởi tạo dev.**

~~~bash
terraform -chdir=environments/dev/network init \
  -backend-config=backend.tfbackend
terraform -chdir=environments/dev/network validate
terraform -chdir=environments/dev/network plan \
  -var-file=dev.tfvars \
  -out=review.tfplan
~~~

Kiểm tra plan chỉ chứa resource của `dev/network`, region/account mong đợi và không có hạng mục liên quan prod. Áp dụng sau khi có quyền và phê duyệt lab.

**Bước 3: Khởi tạo prod lab.** Chạy các lệnh tương tự từ `environments/prod/network` với `prod.tfvars` và backend config của prod. Không sao chép thư mục `.terraform` từ dev sang prod.

**Bước 4: Thực hiện thay đổi ở dev.** Sửa một tag hoặc tên hiển thị của VPC dev, chạy `plan`. Không sửa module theo cách thay đổi cùng lúc cả hai root mà không kiểm tra ảnh hưởng.

**Bước 5: So sánh hai kế hoạch.**

| Lệnh | Kỳ vọng |
| --- | --- |
| `plan` trên `dev/network` | Chỉ VPC dev có thay đổi theo cấu hình mới |
| `plan` trên `prod/network` | Không có thay đổi nếu cấu hình prod chưa đổi và không có drift |
| `state list` ở dev | Chỉ resource do dev/network sở hữu |
| `state list` ở prod | Chỉ resource do prod/network sở hữu |
| Kiểm tra object OSS | Hai state nằm ở hai key/bucket xác định |
| Kiểm tra lock | Hai job cùng state không được ghi đồng thời; khác state độc lập |

**Bước 6: Tập tình huống lỗi an toàn.** Tạo một phiên `plan/apply` thử nghiệm đã được kiểm soát trong sandbox để quan sát lock; không cố gây race trên production và không dùng `-lock=false`. Quan sát phản hồi của job thứ hai khi lock của cùng state đang được giữ.

**Bước 7: Dọn lab.** Chỉ sau khi xác minh đúng root, tài khoản và resource IDs mới chạy kế hoạch `destroy` với phê duyệt lab. Không xóa backend bucket/Tablestore khi còn state khác đang sử dụng. Dọn tài nguyên và quyền tạm theo quy trình.

### 12.3. Tiêu chí đạt

- Hai môi trường có **backend key khác nhau** và người vận hành chứng minh được đường dẫn state.
- Cấu hình dùng cùng module tái sử dụng nhưng input, root và quyền truy cập được phân biệt.
- Thay đổi dev không xuất hiện trong plan prod; prod không tự sửa đổi vì lần apply dev.
- Một tài nguyên thật chỉ xuất hiện trong một state quản lý.
- Có lock phù hợp với mỗi state; không chạy apply đồng thời lên cùng state.
- Có bản plan được review và bằng chứng workflow; không commit plan/state/secret lên git.

## 13. Các lỗi thiết kế phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng một backend `key` cho tất cả môi trường | Ghi đè/sở hữu chồng lấn, plan sai | Key/bucket/role riêng theo env và stack |
| Chỉ đổi `-var-file` và tưởng đã đổi state | Terraform dùng state cũ | Root/`init` backend đúng, xác minh state key |
| Chỉ dùng workspace để tách production | Ranh giới quyền yếu, dễ nhầm workspace | Tách root, role, account/bucket theo yêu cầu |
| Đưa password vào backend config | Rò rỉ qua git, `.terraform` hoặc saved plan | RAM role/STS và kho bí mật |
| Không bật lock TableStore | Hai pipeline có thể ghi state cùng lúc | Khai báo và cấp quyền Tablestore lock table |
| Dùng `-target` làm thói quen | Plan thiếu thay đổi phụ thuộc | Tách state hợp lý, full plan định kỳ |
| Dùng `-lock=false` khi backend lỗi | Mất bảo vệ ghi đồng thời | Khắc phục lock/backend, chờ job |
| Copy state sang root mới rồi chạy cả hai | Hai owner trên một resource | Di chuyển ownership có kiểm soát |
| Cho CI dev quyền xóa RDS prod | Tách state nhưng không giới hạn API | RAM role và account separation |
| Chỉ review tổng số thay đổi | Bỏ sót replacement/destroy nhạy cảm | Review resource address, tác động gián tiếp, plan JSON |
| Xóa bucket state cùng với stack đang quản lý | Mất nguồn sự thật và khả năng quản trị | Bootstrap backend độc lập |
| Truyền output qua remote_state vô tội vạ | Lộ quyền đọc toàn bộ state nguồn | Dùng data source/parameter catalog được phân quyền |

## 14. Checklist áp dụng cho đội vận hành

- [ ] Đã có danh sách môi trường và root stack; mỗi resource có đúng một chủ sở hữu state.
- [ ] Dev, staging, prod không dùng chung cùng backend object key.
- [ ] Production dùng account/role và state storage được bảo vệ theo phân loại rủi ro.
- [ ] OSS bucket private, HTTPS, mã hóa, versioning/backup và chính sách retention phù hợp.
- [ ] Tablestore lock table tồn tại, đúng schema `LockID: String` và CI có quyền sử dụng.
- [ ] Backend config không chứa AccessKey/password; không commit `.terraform`, state, plan hoặc thông tin nhạy cảm.
- [ ] Root modules tách biệt; modules dùng chung có version/dependency được quản lý.
- [ ] Pipeline xác minh environment, account, region, root, state key và role trước `plan/apply`.
- [ ] Plan hiển thị create/update/replace/delete, có reviewer và chính sách approval tương ứng.
- [ ] Production apply bằng saved plan, một runner có quyền; state locking không bị vô hiệu hóa.
- [ ] Đã định nghĩa thứ tự phụ thuộc network → compute/data và cách truyền output an toàn.
- [ ] Có quy trình migrate state, force unlock, drift, backup và recovery đã diễn tập.
- [ ] Người vận hành biết dừng triển khai khi plan xuất hiện tài nguyên ngoài phạm vi cho phép.

## 15. Câu hỏi tự kiểm tra

1. Vì sao chạy `terraform plan -var-file=prod.tfvars` trong cùng root đang trỏ vào state dev có thể gây lỗi nghiêm trọng?
2. Remote backend OSS và Tablestore làm gì, và state locking **không** ngăn được dạng thay đổi nào?
3. Một nhóm đã tách `prod/network` và `prod/data` thành hai state. Như vậy đã đủ bảo đảm RAM role network không thể xóa RDS hay chưa?
4. Khi `prod/compute` cần VPC ID từ `prod/network`, tại sao `terraform_remote_state` có thể gây rủi ro phân quyền?
5. Tại sao `terraform workspace` không đồng nghĩa với một ranh giới bảo mật giữa dev và production?
6. Đổi backend của state cũ khác gì với chuyển tài nguyên từ state lớn sang state mới?
7. Khi thấy plan đề xuất tạo lại một ECS đã tồn tại, những thông tin nào cần kiểm tra trước khi apply?
8. Vì sao nên tránh `-target` trong quy trình triển khai thường xuyên?

**Gợi ý trả lời:** (1) Biến không làm đổi state key; Terraform có thể đối chiếu sai tài nguyên. (2) OSS lưu state, Tablestore khóa ghi; không ngăn sửa trực tiếp từ Console/API. (3) Chưa; phải hạn chế quyền RAM, pipeline, tài khoản. (4) Người đọc outputs thường cần quyền đọc toàn bộ state nguồn. (5) Không tách danh tính và quyền. (6) Một bên đổi nơi lưu của cùng tập resource; bên kia thay quyền sở hữu giữa các root/state. (7) Kiểm tra root, backend, account/region, state list, ID thực và drift/import. (8) Có thể bỏ sót các phụ thuộc/đổi trạng thái khác; nên thiết kế ranh giới state rõ.

## 16. Tài liệu tham khảo

Tài liệu chính thức để tra cứu và kiểm tra theo phiên bản Terraform, Alibaba Cloud và tổ chức đang dùng:

1. [Alibaba Cloud Terraform — Quick start for Alibaba Cloud OSS Backend for Terraform](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend) — cấu hình OSS, Tablestore và remote state.
2. [Alibaba Cloud Terraform — Terraform state](https://www.alibabacloud.com/help/en/terraform/introduction-to-terraform-state) — khái niệm state, versioning, locking và các rủi ro.
3. [Alibaba Cloud Terraform — Storage and security of Terraform state files](https://www.alibabacloud.com/help/en/terraform/storage-and-security-of-terraform-state-file) — IAM/RAM, mã hóa, phân vùng, state nhạy cảm và IaC Service.
4. [Alibaba Cloud Terraform — IaC Service overview](https://www.alibabacloud.com/help/en/terraform/iac-service-overview) — môi trường, template version, stack và managed state.
5. [HashiCorp Terraform — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss) — tham số `bucket/prefix/key`, `tablestore_table` và bảng có khóa `LockID`.
6. [HashiCorp Terraform — Backend configuration](https://developer.hashicorp.com/terraform/language/backend) — partial backend configuration và `-backend-config`.
7. [HashiCorp Terraform — State locking](https://developer.hashicorp.com/terraform/language/state/locking) — khóa state và lưu ý khi `force-unlock`.
8. [HashiCorp Terraform — Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces) — tính chất của workspace và giới hạn khi tách môi trường.
9. [HashiCorp Terraform — Resource targeting](https://developer.hashicorp.com/terraform/tutorials/state/resource-targeting) — giới hạn và cách sử dụng `-target`.
10. [HashiCorp Terraform — Import existing resources](https://developer.hashicorp.com/terraform/language/import) — cơ chế import tài nguyên đã tồn tại khi thay đổi ownership.
