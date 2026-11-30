# Hiểu workspace tách state nhưng không tự tách thông tin xác thực

Tên workspace trong Terraform thường khiến người dùng liên tưởng đến một môi trường hoàn toàn độc lập. Thực tế, Terraform CLI workspace tạo một state riêng cho mỗi workspace trong cùng một cấu hình root module và backend. Các workspace vẫn dùng chung mã HCL, cấu hình provider và cách xác thực mà tiến trình Terraform đang sử dụng.

Điều này có nghĩa `dev` và `prod` có thể có state khác nhau nhưng vẫn dùng cùng credential của người chạy lệnh. Chọn workspace `prod` không tự cấp quyền production, không tự chuyển sang cloud account khác và không tạo ranh giới bảo mật. Muốn cô lập quyền truy cập, cần cấu hình identity, role, backend permissions và pipeline riêng phù hợp.

Bài học này giúp phân biệt state isolation với credential isolation, sử dụng workspace đúng mục đích và chọn cách tổ chức môi trường an toàn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích workspace của Terraform CLI tạo ra state riêng như thế nào.
- Phân biệt workspace với root module, backend, cloud account và môi trường triển khai.
- Nhận biết những thành phần được chia sẻ giữa các workspace trong cùng root module.
- Phân biệt credential truy cập backend với credential của provider.
- Giải thích vì sao chọn workspace không tự thay đổi danh tính hoặc quyền truy cập cloud.
- Tạo, liệt kê, chọn và xóa workspace bằng Terraform CLI.
- Sử dụng `terraform.workspace` đúng phạm vi.
- Cấp provider identity và backend access theo nguyên tắc quyền tối thiểu.
- Chọn giữa workspace, thư mục root module riêng hoặc backend riêng cho từng môi trường.
- Thiết kế CI để xác nhận workspace, identity và state trước khi plan/apply.

## 2. Workspace của Terraform CLI là gì?

### 2.1. Một cấu hình, nhiều state

Từ cùng một root module, Terraform CLI có thể duy trì nhiều workspace. Mỗi workspace có state riêng, nên Terraform theo dõi một tập resource instance riêng cho workspace đó.

Ví dụ một cấu hình dùng workspace `dev`, `staging` và `prod`:

```text
Root module: infrastructure/application

Configuration (HCL):
  main.tf
  variables.tf
  outputs.tf

Workspaces:
  default  -> state A
  dev      -> state B
  staging  -> state C
  prod     -> state D
```

Các workspace dùng cùng source configuration. Khi chọn workspace khác, Terraform đọc state tương ứng và tính plan cho cấu hình hiện tại với state đó.

Workspace không tạo bản sao riêng của thư mục `.tf`, không tạo một bản provider configuration riêng và cũng không tự sinh một bộ credentials riêng.

### 2.2. State được tách, cấu hình được chia sẻ

| Thành phần | Giữa các CLI workspace trong cùng root module |
|---|---|
| State binding và resource instance được theo dõi | Riêng theo workspace |
| Các file `.tf` và module source | Dùng chung |
| `required_providers` và provider version selection | Dùng chung trong root module |
| Provider blocks và alias | Dùng chung |
| Backend configuration | Dùng chung cấu hình backend; backend lưu state theo workspace |
| Credentials từ environment/profile của tiến trình | Thường dùng chung nếu không chủ động thay đổi |
| Input variables | Cùng khai báo; giá trị có thể khác nếu caller cấp khác |
| Quyền truy cập cloud | Không tự tách theo workspace |

State riêng giúp Terraform không trộn binding giữa các workspace. Nhưng state separation không đồng nghĩa với security boundary.

### 2.3. Workspace không phải một cloud account

Workspace `prod` chỉ là tên một state context. Nó không tự:

- Tạo AWS account, Azure subscription hoặc Google Cloud project.
- Chuyển `AWS_PROFILE`, workload identity hoặc service principal.
- Cấp IAM role hoặc quyền truy cập tài nguyên production.
- Thay đổi provider alias hoặc region nếu cấu hình không làm điều đó.
- Tách backend credentials hoặc quyền đọc/ghi state.
- Ngăn một người có quyền truy cập backend và cloud thao tác lên workspace khác.

Nếu một contributor có credential đủ quyền production, việc họ chọn workspace `dev` không làm credential đó yếu đi. Tương tự, chọn workspace `prod` không thể giúp một identity thiếu quyền production triển khai thành công.

## 3. Các lớp xác thực cần phân biệt

Terraform thường cần xác thực với ít nhất hai hệ thống độc lập: backend lưu state và provider quản lý hạ tầng.

### 3.1. Backend credentials

Backend là nơi Terraform lưu state và có thể cung cấp locking. Ví dụ backend có thể là object storage, dịch vụ Terraform từ xa hoặc một hệ thống lưu trữ khác.

Backend credentials quyết định tiến trình Terraform có thể:

- Đọc state cần thiết.
- Ghi state sau apply hoặc thao tác state.
- Tạo và giải phóng state lock nếu backend hỗ trợ.
- Truy cập đúng bucket, container, workspace hoặc key.

Các credentials này được cấu hình qua cơ chế backend tương ứng, environment, workload identity hoặc cấu hình xác thực được backend hỗ trợ.

### 3.2. Provider credentials

Provider credentials được dùng để gọi API của nền tảng, ví dụ AWS, Azure, Google Cloud hoặc dịch vụ SaaS.

Provider credentials quyết định Terraform có thể:

- Đọc resource và data source.
- Tạo, cập nhật hoặc xóa tài nguyên.
- Giả định role hoặc impersonate identity khác nếu provider được cấu hình và identity gốc có quyền.
- Đọc thông tin account, project, subscription và region.

Provider credentials thường đến từ environment variables, profile, workload identity, service principal, instance identity hoặc một cơ chế xác thực khác của provider.

### 3.3. Hai credential không tự đồng bộ

Có thể backend và provider cùng dùng một nền tảng identity, nhưng đó là do cấu hình xác thực của chúng, không phải do workspace.

Ví dụ, một tiến trình có thể dùng identity A để đọc state trong storage và identity B (hoặc role được assume từ A) để thay đổi tài nguyên cloud. Quyền đọc/ghi state và quyền quản lý resource cần được cấp riêng theo yêu cầu vận hành.

Không đưa secret trực tiếp vào backend block hoặc provider block trong file `.tf` được commit. Dùng cơ chế credential an toàn do backend, provider và CI hỗ trợ.

## 4. Ví dụ: workspace tách state nhưng dùng cùng provider identity

Giả sử một root module triển khai ứng dụng ở nhiều workspace:

```hcl
variable "aws_region" {
  description = "AWS region triển khai"
  type        = string
}

variable "instance_type" {
  description = "Loại EC2 instance"
  type        = string
}

variable "ami_id" {
  description = "AMI đã được kiểm thử cho ứng dụng"
  type        = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "application-${terraform.workspace}"
    Environment = terraform.workspace
  }
}
```

Ví dụ cần khai báo thêm input `ami_id` để hoàn chỉnh root module. Khi chọn workspace `dev` hoặc `prod`, giá trị `terraform.workspace` có thể làm tên/tag khác nhau, nhưng provider vẫn dùng credential mà tiến trình Terraform đã nạp.

Giả sử người dùng chạy:

```bash
terraform workspace select prod
terraform plan
```

Terraform chọn state `prod` và dùng provider config của root module. Nếu environment đang cung cấp credential của tài khoản dev, Terraform vẫn xác thực bằng credential dev. Workspace name không tự chuyển account.

### 4.1. Dùng workspace để thay đổi tên hoặc tham số

Có thể dùng `terraform.workspace` trong biểu thức để đặt tên tài nguyên hoặc chọn một giá trị cấu hình không nhạy cảm:

```hcl
locals {
  environment = terraform.workspace

  instance_sizes = {
    dev     = "t3.small"
    staging = "t3.medium"
    prod    = "m6i.large"
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = lookup(local.instance_sizes, local.environment, "t3.small")

  tags = {
    Environment = local.environment
  }
}
```

Đây là cách thay đổi input cấu hình dựa trên tên workspace. Nó không thay credential, role hoặc quyền truy cập. Với thuộc tính ảnh hưởng chi phí hoặc availability, cần review default và plan của từng workspace.

### 4.2. Tránh dùng workspace name như cơ chế bảo mật

Không nên viết chính sách bảo mật với giả định workspace `prod` chỉ có thể được truy cập bởi người có quyền production. Tên workspace là context do người dùng hoặc pipeline chọn; nó không phải cơ chế xác thực.

Quyền truy cập cần được thực thi ở backend, cloud IAM, CI environment và hệ thống phê duyệt. Nếu các lớp đó cho phép identity truy cập production, Terraform workspace không thể tự ngăn identity đó.

## 5. Tạo và quản lý workspace bằng CLI

### 5.1. Xem workspace hiện tại

```bash
terraform workspace show
```

Lệnh hiển thị workspace hiện đang được chọn trong root module và backend đã khởi tạo. Trước khi chạy plan/apply, kiểm tra kết quả này thay vì giả định Terraform đang ở đúng môi trường.

### 5.2. Liệt kê workspace

```bash
terraform workspace list
```

Workspace đang chọn được đánh dấu bằng dấu `*`. Ví dụ:

```text
  default
  dev
* staging
  prod
```

Danh sách phụ thuộc backend và workspace context đang được sử dụng. Một workspace cùng tên trong backend hoặc root module khác không nhất thiết là cùng một state.

### 5.3. Tạo workspace

```bash
terraform workspace new dev
```

Lệnh tạo workspace mới và chuyển sang workspace đó. Nếu tên đã tồn tại, lệnh báo lỗi; khi cần dùng workspace có sẵn, dùng `terraform workspace select`.

### 5.4. Chọn workspace có sẵn

```bash
terraform workspace select prod
```

Lệnh chuyển sang workspace đã tồn tại. Nó không tạo workspace mới và không thay đổi credentials.

### 5.5. Xóa workspace

```bash
terraform workspace delete dev
```

Terraform thường từ chối xóa workspace còn resource trong state. Tùy chọn `-force` có thể bỏ qua kiểm tra này và xóa workspace/state mà không destroy hạ tầng thật. Khi đó tài nguyên có thể vẫn tồn tại nhưng Terraform mất binding để quản lý chúng.

Không dùng `workspace delete -force` như cách dọn môi trường. Nếu mục tiêu là xóa hạ tầng, review và apply destroy plan theo quy trình; nếu mục tiêu là chuyển ownership, thực hiện state migration có kiểm soát.

### 5.6. Workspace `default`

Mỗi root module bắt đầu với workspace `default`. Workspace này không thể bị xóa. Nếu nhóm dùng named workspace, cần quy định rõ `default` có được dùng để triển khai hay phải để trống.

Trong CI, nên kiểm tra workspace hiện tại và dừng nếu không đúng giá trị mong muốn. Điều này giúp tránh việc một lệnh chạy trong `default` ngoài ý muốn.

## 6. Cấp giá trị riêng cho từng workspace

Workspace tách state, nhưng các input variables vẫn được khai báo trong cùng một cấu hình. Giá trị thực tế có thể được cấp bằng variable files, environment variables hoặc CLI arguments.

### 6.1. Dùng variable files

Ví dụ cấu trúc:

```text
infrastructure/application/
  main.tf
  variables.tf
  environments/
    dev.tfvars
    staging.tfvars
    prod.tfvars
```

`dev.tfvars`:

```hcl
aws_region    = "ap-southeast-1"
ami_id        = "ami-0123456789abcdef0"
instance_type = "t3.small"
```

`prod.tfvars` có thể chứa giá trị cấu hình khác. Terraform CLI không tự chọn file theo tên workspace; pipeline hoặc người chạy cần truyền đúng `-var-file`.

```bash
terraform workspace select dev
terraform plan -var-file=environments/dev.tfvars
```

Với production, cần bảo đảm file được chọn khớp workspace, backend, cloud identity và môi trường triển khai. Một file tên `prod.tfvars` không tự xác thực rằng người chạy đang ở production.

### 6.2. Dùng biến môi trường TF_VAR_

Terraform có thể nhận input variables từ environment variables có tiền tố `TF_VAR_`. Ví dụ:

```bash
export TF_VAR_aws_region="ap-southeast-1"
export TF_VAR_instance_type="t3.small"
```

Biến môi trường có thể được cấp bởi CI environment hoặc secret manager. Giá trị này là input cho cấu hình; nó không tự thay đổi danh tính cloud nếu không được provider config sử dụng cho mục đích đó.

Không in toàn bộ environment vào log CI vì có thể làm lộ token, password hoặc secret.

### 6.3. Kiểm soát thứ tự và nguồn input

Terraform có nhiều nguồn cấp biến, gồm default trong variable declaration, environment `TF_VAR_`, auto-loaded tfvars và CLI `-var`/`-var-file`. Khi nhiều nguồn cùng cấp một biến, thứ tự ưu tiên của Terraform quyết định giá trị cuối cùng.

Để plan có thể tái lập, CI cần chỉ rõ file biến và các input đặc biệt. Khi plan khác dự kiến, kiểm tra lệnh thực tế, working directory và các nguồn biến đã được nạp.

### 6.4. Không đặt secret trong tfvars được commit

File tfvars có thể chứa cấu hình không nhạy cảm, nhưng không nên commit password, API token, private key hoặc credential. Cung cấp secret từ secret manager, protected CI variables hoặc cơ chế xác thực không cần secret dài hạn.

Đánh dấu variable `sensitive = true` giúp Terraform che giá trị trong nhiều đầu ra, nhưng không loại bỏ giá trị khỏi state hoặc plan file. Bảo vệ backend và artifact riêng.

## 7. Provider credentials không được workspace tự tách

### 7.1. AWS example

Provider AWS có thể nhận credentials từ environment, profile, workload identity hoặc assume role. Ví dụ dùng một role được truyền tường minh:

```hcl
variable "aws_region" {
  type = string
}

variable "deployment_role_arn" {
  description = "Role mà provider sẽ assume"
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
```

Role ARN là cấu hình provider; workspace không tự tạo role hoặc cấp quyền assume role. Identity gốc mà runner sử dụng vẫn phải được phép assume role đó.

Pipeline có thể chọn `deployment_role_arn` theo environment sau khi kiểm tra workspace. Việc ánh xạ phải được thực hiện tường minh trong CI hoặc input configuration và phải có policy ngăn job dev sử dụng role production ngoài ý muốn.

### 7.2. Credential nguồn và role đích

Khi provider assume role, cần phân biệt:

- Identity nguồn: credential mà tiến trình Terraform ban đầu sử dụng.
- Role đích: role provider yêu cầu assume.
- Trust policy: quyết định identity nguồn có được phép assume role hay không.
- Permission policy: quyết định role đích được phép thao tác những tài nguyên nào.

Chỉ thay đổi biến `deployment_role_arn` không tạo ra quyền. Nếu trust policy hoặc identity nguồn không cho phép, provider sẽ thất bại khi xác thực.

### 7.3. Các cloud provider khác

Nguyên tắc tương tự áp dụng cho các nền tảng khác:

- Azure provider sử dụng service principal, managed identity hoặc workload identity theo cấu hình.
- Google provider sử dụng Application Default Credentials, service account impersonation hoặc workload identity federation.
- Provider SaaS dùng token hoặc credential riêng theo cơ chế của dịch vụ.

Trong mọi trường hợp, chọn workspace không tự chuyển identity. Cần cấu hình identity trong môi trường chạy hoặc provider block và xác minh quyền ở hệ thống đích.

## 8. Backend credentials và state access

### 8.1. Backend có cấu hình riêng

Ví dụ một root module dùng S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "application/terraform.tfstate"
    region               = "ap-southeast-1"
    workspace_key_prefix = "workspaces"
  }
}
```

Backend này lưu các workspace state theo cơ chế key của S3 backend. Tên workspace giúp backend xác định state tương ứng, nhưng credential dùng để truy cập bucket vẫn đến từ cơ chế xác thực AWS của backend.

Provider block `aws` trong cấu hình không tự động cấu hình credential cho backend S3. Backend được khởi tạo trước khi provider thực hiện các thao tác quản lý resource và có thể dùng cùng hoặc khác identity tùy cách cấu hình.

### 8.2. Backend access không phải provider access

Một identity có thể được cấp quyền đọc/ghi state nhưng không có quyền tạo resource cloud. Một identity khác có thể có quyền provider nhưng không được phép truy cập state backend.

Thiết kế quyền tối thiểu nên xem xét riêng:

| Quyền | Phạm vi |
|---|---|
| Backend read | Đọc state đúng root module/workspace |
| Backend write | Ghi state khi apply hoặc state operation |
| State lock | Tạo/giải phóng lock nếu backend hỗ trợ |
| Provider read | Đọc resource/data source từ cloud API |
| Provider write | Tạo/cập nhật/xóa resource theo plan được duyệt |

Nếu backend chỉ cấp quyền ở mức bucket/container rộng, workspace name không tự giới hạn người dùng vào một state. Cần policy ở backend hoặc tách backend/storage boundary nếu yêu cầu cách ly mạnh hơn.

### 8.3. Workspace permissions phụ thuộc backend

Một số dịch vụ Terraform từ xa có thể cung cấp RBAC hoặc quyền theo workspace riêng. Đó là khả năng của dịch vụ/backend được cấu hình, không phải thuộc tính bảo mật tự động của tên CLI workspace.

Khi dùng backend có workspace-level permissions, kiểm tra rõ ai được đọc, ghi, plan và apply từng workspace. Không suy ra quyền từ tên workspace hoặc từ việc state file có key khác nhau.

## 9. Workspace phù hợp với trường hợp nào?

### 9.1. Trường hợp phù hợp

Workspace thường hữu ích khi:

- Cùng một cấu hình triển khai nhiều bản sao tương tự nhau.
- Các bản sao có cùng mô hình quyền truy cập và cùng nhóm vận hành.
- Khác biệt chủ yếu là input values và state instance.
- Cần tạo nhanh state riêng cho sandbox hoặc preview environment.
- Người vận hành hiểu rõ workspace hiện tại trước khi plan/apply.

Ví dụ: một nhóm tạo nhiều môi trường thử nghiệm cho các nhánh tính năng, cùng cấu trúc mạng và cùng phạm vi quyền hạn.

### 9.2. Trường hợp nên tách root module hoặc backend

Workspace thường không phải ranh giới phù hợp khi:

- Production cần identity hoặc approval khác biệt rõ với dev.
- Các môi trường do nhóm khác nhau quản lý.
- Backend access phải được giới hạn theo môi trường.
- Các môi trường có provider configuration, module graph hoặc vòng đời khác nhau đáng kể.
- Cần tách quyền đọc state và quyền apply ở mức bảo mật.
- Có yêu cầu compliance hoặc audit yêu cầu ranh giới quản trị độc lập.

Trong trường hợp đó, cân nhắc root module riêng theo thư mục và backend/state boundary riêng, cùng pipeline/identity riêng. Việc tách cấu trúc làm tăng số lượng cấu hình cần duy trì nhưng giúp quyền và phạm vi thay đổi rõ hơn.

### 9.3. So sánh cách tổ chức

| Tiêu chí | CLI workspaces | Root module riêng | Backend riêng |
|---|---|---|---|
| Cấu hình HCL | Dùng chung | Có thể dùng module chung nhưng root config riêng | Có thể dùng chung hoặc riêng |
| State | Riêng theo workspace | Thường riêng theo root/backend | Riêng theo backend boundary |
| Provider configuration | Dùng chung trong root module | Có thể khác theo root module | Có thể khác |
| Credential | Không tự tách | Có thể cấp riêng qua pipeline/provider | Có thể cấp riêng cho backend và provider |
| Quyền truy cập | Không tự tạo boundary | Dễ gắn với pipeline và root module | Có thể tách quyền backend rõ hơn |
| Phù hợp | Bản sao cùng mô hình vận hành | Môi trường có cấu hình/lifecycle khác nhau | Môi trường cần state access isolation |

Các cách tổ chức có thể kết hợp. Ví dụ một root module dev dùng một backend, một root module prod dùng backend khác và mỗi root module vẫn có thể dùng workspace cho các bản sao tương tự trong phạm vi của nó.

## 10. Không nhầm CLI workspace với workspace trên dịch vụ Terraform từ xa

Terraform CLI workspace là state context được chọn bằng `terraform workspace` trong root module. Một dịch vụ như HCP Terraform cũng có khái niệm workspace, nhưng workspace trên dịch vụ có thể đại diện cho một đơn vị quản trị với variables, runs, permissions và policy riêng.

Không suy luận rằng hai khái niệm có cùng tính năng chỉ vì cùng tên. Khi dùng remote execution hoặc remote backend, đọc mô hình workspace, quyền và cách ánh xạ state của dịch vụ đang sử dụng.

Nếu dịch vụ cung cấp workspace-level RBAC, hãy cấu hình quyền đó trực tiếp và kiểm thử bằng identity thực tế. CLI workspace selection tự nó vẫn không cấp hoặc thu hồi quyền cloud.

## 11. Quy trình an toàn khi chạy plan/apply

### 11.1. Xác nhận bốn context

Trước khi plan hoặc apply, xác nhận tối thiểu:

1. Root module: đang ở đúng thư mục cấu hình.
2. Workspace: state context đang được chọn.
3. Backend: state được đọc/ghi ở đúng nơi.
4. Provider identity: cloud account/project/subscription, role và region đúng.

Không chỉ dựa vào tên workspace. In hoặc kiểm tra account identity bằng công cụ/provider phù hợp trước khi triển khai production.

### 11.2. Ví dụ quy trình local

```bash
terraform init
terraform workspace list
terraform workspace select dev
terraform workspace show
terraform plan -var-file=environments/dev.tfvars
```

Trước khi apply, review toàn bộ plan và xác nhận provider identity. Trong production, thực hiện qua pipeline có approval và audit trail.

### 11.3. Không để workspace cũ ảnh hưởng job mới

Một shell hoặc runner có thể giữ context workspace từ lệnh trước. Biến môi trường `TF_WORKSPACE` cũng có thể ảnh hưởng workspace mà Terraform sử dụng trong automation.

CI nên thiết lập workspace rõ ràng cho từng job, kiểm tra bằng `terraform workspace show` và dừng nếu không khớp mục tiêu. Không dựa vào workspace được chọn tương tác từ phiên terminal trước.

### 11.4. Guardrail cho production

Có thể thêm các kiểm tra trong pipeline:

- Chỉ workflow production được chạy với protected environment production.
- Chỉ identity production được assume role production.
- Kiểm tra workspace và backend trước plan.
- Xác minh cloud account/project/subscription bằng lệnh identity của provider.
- Yêu cầu approval trước apply.
- Lưu plan artifact an toàn và apply đúng plan đã duyệt nếu quy trình sử dụng saved plan.
- Ghi audit log cho người phê duyệt, commit, workspace, identity và kết quả apply.

Các guardrail cần được thực thi bởi CI, IAM và backend policy. Một điều kiện HCL dựa trên `terraform.workspace` có thể giúp cảnh báo cấu hình sai, nhưng không thay thế authorization ở hệ thống bên ngoài.

## 12. Ví dụ CI: workspace và identity được chọn tường minh

Ví dụ sau minh họa ý tưởng pipeline cho môi trường dev. Workflow thực tế cần lấy credentials từ protected environment hoặc workload identity, không hardcode secret trong YAML:

```yaml
jobs:
  plan-dev:
    environment: dev
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8

      - name: Configure cloud identity
        run: |
          # Cấu hình OIDC/workload identity theo nền tảng và tổ chức
          echo "Identity được cấp qua protected environment"

      - name: Initialize backend
        run: terraform init

      - name: Select and verify workspace
        run: |
          terraform workspace select dev
          test "$(terraform workspace show)" = "dev"

      - name: Verify provider identity
        run: |
          # Chạy lệnh identity tương ứng với cloud provider
          echo "Kiểm tra account/project trước khi plan"

      - name: Plan
        run: terraform plan -var-file=environments/dev.tfvars
```

Các lệnh `echo` trong bước identity chỉ là chỗ giữ chỗ để mô tả. Pipeline thực tế phải gọi lệnh xác minh identity thật của nền tảng và làm job thất bại nếu account/project không đúng.

Workspace `dev` cần được tạo trước hoặc được provision theo một bước có kiểm soát; `terraform workspace select` chỉ chọn workspace đã tồn tại và không tự tạo workspace mới.

Với production, dùng protected environment, identity và approval riêng. Không chỉ thay `workspace select dev` thành `workspace select prod` mà giữ nguyên credential dev hoặc credential dùng chung toàn quyền.

## 13. Các lỗi vận hành thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Nghĩ workspace prod tự chuyển sang account prod | Workspace chỉ chọn state | Cấp provider identity/role production tường minh |
| Nghĩ state riêng đồng nghĩa quyền riêng | Backend credentials có thể đọc nhiều workspace | Thiết lập backend RBAC hoặc tách backend/storage boundary |
| Dùng cùng credential toàn quyền cho dev và prod | Cùng identity có thể tác động cả hai môi trường | Dùng identity và protected pipeline riêng |
| Chạy plan ở workspace cũ | Runner giữ workspace từ lần trước | Select và verify workspace trong từng job |
| Không truyền đúng tfvars | Terraform dùng default hoặc input khác | Chỉ rõ `-var-file` và kiểm tra input |
| Nhầm backend credential với provider credential | Một bước có quyền nhưng bước khác bị từ chối | Kiểm tra riêng quyền state và quyền cloud API |
| Dùng `terraform.workspace` làm authorization | Tên workspace không phải security control | Enforce quyền bằng IAM, backend và CI |
| Xóa workspace bằng `-force` | State bị xóa nhưng hạ tầng vẫn còn | Xác minh ownership và migration trước khi xóa |
| Dùng workspace cho môi trường có quyền hoàn toàn khác | Cấu hình và provider context bị chia sẻ | Tách root module, backend và pipeline theo ranh giới bảo mật |
| Cho rằng HCP Terraform workspace và CLI workspace giống nhau | Hai khái niệm có mô hình quản trị khác nhau | Đọc tài liệu và cấu hình RBAC của dịch vụ cụ thể |

## 14. Quy trình lựa chọn mô hình môi trường

1. Liệt kê môi trường cần triển khai và xác định ai chịu trách nhiệm từng môi trường.
2. Xác định yêu cầu tách state, quyền đọc/ghi backend và quyền cloud API.
3. So sánh provider configuration, module graph và lifecycle giữa các môi trường.
4. Nếu các môi trường cùng cấu hình và cùng mô hình quyền, cân nhắc CLI workspaces.
5. Nếu cần identity, approval hoặc backend access khác biệt, cân nhắc root module/backend/pipeline riêng.
6. Cấp credential qua workload identity, role hoặc secret manager phù hợp.
7. Kiểm tra quyền thực tế bằng identity của từng pipeline.
8. Ghi rõ workspace, backend, account/project và cách chọn input trong README.
9. Tạo plan thử nghiệm ở từng môi trường và xác nhận không có state hoặc identity nhầm.
10. Đưa các bước xác nhận workspace/identity thành guardrail bắt buộc trong CI.

## 15. Checklist trước khi plan/apply

- [ ] Đúng root module và backend đã được khởi tạo.
- [ ] `terraform workspace show` trả về workspace mong muốn.
- [ ] Không có `TF_WORKSPACE` cũ hoặc context runner ngoài dự kiến.
- [ ] Đúng variable file và các input của môi trường.
- [ ] Backend identity có quyền tối thiểu để đọc/ghi đúng state và lock.
- [ ] Provider identity/role là account/project/subscription dự kiến.
- [ ] Identity nguồn được phép assume role đích theo trust policy.
- [ ] Workspace không bị xem nhầm là ranh giới bảo mật.
- [ ] Plan đã được review đầy đủ, gồm replacement và destroy.
- [ ] Production có protected environment và approval trước apply.
- [ ] Plan artifact, state và log được bảo vệ.
- [ ] Quyền backend và provider đã được kiểm thử riêng.

## 16. Câu hỏi tự đánh giá

1. Terraform CLI workspace tách thành phần nào và chia sẻ thành phần nào?
2. Vì sao workspace `prod` không tự chuyển provider sang cloud account production?
3. Backend credentials khác provider credentials ở mục đích nào?
4. Một identity có thể đọc state nhưng không có quyền tạo resource không? Giải thích.
5. `terraform.workspace` phù hợp để dùng cho những loại biểu thức nào?
6. Khi nào CLI workspace phù hợp với nhiều môi trường?
7. Khi nào nên dùng root module hoặc backend riêng thay vì workspace?
8. Vì sao CI phải chọn và xác minh workspace trong từng job?
9. Điều gì có thể xảy ra khi xóa workspace có state bằng `-force`?
10. Cần kiểm tra những gì trước khi apply vào production?

Người học sẵn sàng vận hành nhiều môi trường khi có thể giải thích rõ state context, backend access và provider identity, chọn đúng workspace hoặc ranh giới root module, đồng thời xác minh quyền thực tế trước mọi lần plan/apply.
