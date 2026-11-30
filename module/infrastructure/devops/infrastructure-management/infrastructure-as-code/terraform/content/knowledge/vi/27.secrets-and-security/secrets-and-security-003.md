# Cấp thông tin xác thực qua danh tính workload hoặc kho bí mật phù hợp

Terraform cần xác thực với nền tảng đích để đọc và thay đổi hạ tầng. Ứng dụng chạy trên hạ tầng cũng cần thông tin xác thực để truy cập database, API hoặc dịch vụ khác. Hai nhu cầu này thuộc hai thời điểm và hai danh tính khác nhau: **danh tính thực thi Terraform** dùng khi plan/apply; **danh tính workload** dùng khi ứng dụng đang chạy. Bí mật của ứng dụng có thể được lưu trong secret manager và chỉ được workload đọc khi cần.

Một thiết kế an toàn ưu tiên danh tính workload và credential ngắn hạn, giới hạn quyền theo nhiệm vụ, đồng thời dùng kho bí mật phù hợp cho những giá trị không thể thay bằng danh tính. Terraform nên tạo hoặc cấu hình ranh giới quyền, policy và tham chiếu secret; không nên biến state, plan hoặc HCL thành nơi lưu trữ password và access key lâu dài.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, provider, resource và module đều có thể cần thông tin xác thực ở các giai đoạn khác nhau. Bài thuộc chương **Bảo mật và bí mật**, hướng dẫn cấp credential cho Terraform runner và workload, tích hợp workload identity/OIDC, truy cập secret manager, giới hạn dữ liệu nhạy cảm đi qua state, và tổ chức rotation cùng CI/CD.

## 1. Phân biệt danh tính Terraform và danh tính workload

Một hệ thống thường có ít nhất hai nhóm danh tính:

- **Terraform execution identity:** danh tính mà runner, máy phát triển hoặc dịch vụ chạy Terraform dùng để gọi API cloud, đọc backend và tạo/cập nhật resource.
- **Workload identity:** danh tính mà ứng dụng, container, VM hoặc job dùng để gọi API và đọc dữ liệu trong lúc vận hành.

Không nên dùng một credential chung cho cả hai mục đích. Nếu ứng dụng bị xâm nhập, credential triển khai hạ tầng có thể cho phép thay đổi network, IAM hoặc xóa resource. Ngược lại, credential chỉ đọc một secret của ứng dụng không nên có quyền sửa toàn bộ hạ tầng.

| Thuộc tính | Terraform execution identity | Workload identity |
|---|---|---|
| Chủ thể | CI runner, Terraform Cloud/Enterprise agent hoặc operator | VM, container, pod, function hoặc application |
| Thời điểm | init, plan, refresh, apply, đọc/ghi backend | Khi ứng dụng hoặc job thực thi |
| Quyền điển hình | Đọc và thay đổi resource trong phạm vi triển khai | Đọc đúng secret/API mà workload cần |
| Vòng đời | Theo job hoặc phiên triển khai | Theo workload instance hoặc phiên chạy |
| Nguồn credential ưu tiên | OIDC federation, workload identity của runner, credential ngắn hạn | Managed identity, service account identity, role gắn với workload |
| Điều cần tránh | Access key dài hạn trong HCL hoặc repository | Dùng chung credential quản trị hạ tầng |

Có thể có thêm danh tính cho backend state, secret rotation job, monitoring agent hoặc deployment controller. Hãy xác định mỗi danh tính theo nhiệm vụ và cấp quyền riêng.

### 1.1. Hai đường đi xác thực

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A["CI runner hoặc Terraform agent"]
    B["OIDC identity provider"]
    C["Cloud IAM: đổi token lấy credential ngắn hạn"]
    D["Terraform provider"]
    E["Cloud control plane và backend"]
    F["Workload: VM, pod hoặc service"]
    G["Workload identity endpoint"]
    H["Cloud IAM: cấp token theo role"]
    I["Secret manager hoặc API đích"]
    A --> B --> C --> D --> E
    F --> G --> H --> I
```

Đường của Terraform phục vụ thao tác quản lý hạ tầng. Đường của workload phục vụ ứng dụng khi chạy. Một workload có thể dùng identity trực tiếp để truy cập secret manager mà không cần Terraform đọc secret value.

## 2. Ưu tiên workload identity và credential ngắn hạn

Workload identity cho phép một workload chứng minh danh tính bằng cơ chế do nền tảng cấp, sau đó nhận token hoặc credential có thời hạn. Nhóm không phải tạo và phân phối một access key tĩnh cho từng instance hoặc pod.

Các mô hình phổ biến:

- **AWS:** IAM role cho EC2 instance profile, EKS Pod Identity hoặc IAM Roles for Service Accounts (IRSA).
- **Azure:** Managed Identity cho VM, App Service, Function hoặc workload được hỗ trợ; Workload Identity cho Kubernetes.
- **Google Cloud:** service account gắn với workload, Workload Identity Federation cho workload bên ngoài Google Cloud.
- **Kubernetes và nền tảng khác:** service account token được liên kết với identity provider hoặc secret broker có kiểm soát.

Credential ngắn hạn thường được cấp tự động, có thời gian sống giới hạn và được làm mới theo cơ chế của SDK hoặc runtime. Nếu token bị lộ, khoảng thời gian sử dụng bị giới hạn hơn so với access key dài hạn, nhưng vẫn cần thu hồi hoặc vô hiệu hóa quyền khi có sự cố.

### 2.1. Lợi ích của identity federation

Identity federation thiết lập niềm tin giữa identity provider và cloud IAM. Ví dụ, CI runner nhận OIDC token từ hệ thống CI; cloud kiểm tra issuer, audience và claims trước khi cho phép token assume một role.

Các lợi ích:

- Không cần lưu access key cloud dài hạn trong CI secret store.
- Có thể ràng buộc quyền vào repository, branch, environment hoặc workflow cụ thể.
- Credential cloud được cấp ngắn hạn cho một job.
- Audit log có thể liên kết hoạt động với role và workload identity.
- Thu hồi quyền bằng cách cập nhật trust policy hoặc role assignment.

Federation không có nghĩa mọi job đều đáng tin cậy. Cần giới hạn chính xác token nào được chấp nhận và không cho pull request từ nguồn không tin cậy assume role production.

### 2.2. Ràng buộc trust policy

Trust policy nên giới hạn:

- Issuer chính xác của identity provider.
- Audience mà token được phát hành cho.
- Repository hoặc project được phép.
- Branch, tag hoặc protected environment được phép.
- Workflow hoặc service account nếu nền tảng cung cấp claim phù hợp.
- Vai trò và phạm vi cloud account/subscription/project.

Không chỉ kiểm tra rằng token được ký hợp lệ. Token hợp lệ từ một repository khác hoặc một branch không được bảo vệ vẫn có thể là rủi ro nếu trust policy quá rộng.

### 2.3. Phân biệt xác thực và phân quyền

Authentication xác định workload hoặc runner là ai. Authorization xác định danh tính đó được phép làm gì.

Một token hợp lệ không đồng nghĩa có quyền truy cập mọi resource. Cần cấu hình IAM role, policy, role assignment hoặc ACL theo least privilege. Không cấp quyền administrator chỉ để xử lý lỗi access denied mà chưa xác định API action và resource scope cần thiết.

## 3. Cấp credential cho Terraform provider qua OIDC hoặc workload identity

Terraform provider thường sử dụng credential chain của SDK hoặc cơ chế xác thực riêng của provider. Hãy ưu tiên để runner nhận credential ngắn hạn trước khi chạy Terraform, sau đó provider sử dụng credential chain phù hợp.

### 3.1. AWS provider với role ngắn hạn

Ví dụ cấu hình provider:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  assume_role {
    role_arn = var.terraform_deploy_role_arn
  }
}
```

Trong mô hình OIDC của CI, runner nhận token từ identity provider và dùng cơ chế assume role phù hợp để lấy credential AWS tạm thời. Provider sử dụng credential chain của AWS SDK hoặc role assumption đã cấu hình. Chi tiết thiết lập token phụ thuộc hệ thống CI và phiên bản provider.

Không đưa `aws_access_key` hoặc `aws_secret_key` vào HCL. Tránh tạo IAM user key dài hạn cho pipeline khi nền tảng CI có hỗ trợ OIDC federation.

### 3.2. AzureRM provider với OIDC

AzureRM provider hỗ trợ các phương thức xác thực dựa trên service principal và OIDC. Một cấu hình có thể khai báo:

```hcl
provider "azurerm" {
  features {}

  use_oidc        = true
  client_id       = var.deployment_client_id
  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}
```

Runner cần có OIDC token phù hợp với federated credential đã cấu hình trong Microsoft Entra ID. Các biến môi trường và thuộc tính provider cần theo đúng tài liệu của phiên bản AzureRM đang sử dụng.

Không nhúng client secret vào provider block nếu có thể dùng federated identity. Kiểm tra federated credential ràng buộc đúng issuer, subject và audience của pipeline.

### 3.3. Google provider với Application Default Credentials

Google provider có thể dùng Application Default Credentials (ADC). Với CI bên ngoài Google Cloud, cấu hình Workload Identity Federation để runner đổi OIDC token lấy credential được Google Cloud chấp nhận.

Ví dụ provider không chứa service account key:

```hcl
provider "google" {
  project = var.project_id
  region  = var.region
}
```

Runner thiết lập ADC theo cấu hình external account được tạo cho Workload Identity Federation. Google provider dùng ADC để xác thực.

Tránh lưu file service account key JSON trong repository hoặc image runner. Nếu hệ thống cũ bắt buộc dùng key, giới hạn quyền, thời hạn, lưu trữ và rotation; lập kế hoạch chuyển sang federation.

### 3.4. Kiểm tra đúng danh tính trước khi plan/apply

Trước khi triển khai, xác minh:

- Account, tenant, subscription hoặc project đích.
- Role hoặc service principal được assume.
- Quyền đọc/ghi backend state.
- Quyền của provider đối với resource cần quản lý.
- Job hoặc branch có được phép triển khai môi trường đó.
- Credential có thời hạn và được cấp lại đúng cách.

Có thể dùng lệnh identity của cloud CLI trong bước preflight CI. Không in access token, secret hoặc nội dung credential vào log. Nếu danh tính không khớp môi trường dự kiến, dừng pipeline trước khi chạy plan/apply.

## 4. Cấp danh tính cho workload khi chạy ứng dụng

Terraform có thể tạo resource và gán identity cho workload. Sau đó ứng dụng dùng SDK hoặc metadata/token endpoint của nền tảng để lấy credential ngắn hạn.

### 4.1. AWS: role gắn với compute hoặc pod

Với EC2, instance profile liên kết IAM role với instance. Ứng dụng dùng AWS SDK để lấy credential tạm thời qua cơ chế do nền tảng cung cấp.

Với EKS, có thể dùng EKS Pod Identity hoặc IRSA để gắn IAM role vào Kubernetes service account. Pod chỉ nhận quyền của role đã liên kết, thay vì dùng chung node role có quyền rộng.

Nguyên tắc:

- Mỗi ứng dụng hoặc nhóm workload có role phù hợp.
- Trust policy giới hạn service account, cluster và namespace cần thiết.
- IAM policy chỉ cho phép thao tác cần thiết trên secret/API.
- Không mount access key tĩnh vào container.
- Không dùng node role làm quyền mặc định cho mọi pod nếu có cơ chế identity riêng.

### 4.2. Azure: Managed Identity và Workload Identity

Managed Identity cho phép tài nguyên Azure nhận danh tính do nền tảng quản lý. Workload có thể được cấp quyền truy cập Key Vault hoặc dịch vụ Azure thông qua role assignment.

Với Kubernetes trên Azure, Workload Identity liên kết Kubernetes service account với federated identity credential trong Microsoft Entra ID. Pod lấy token theo cơ chế federation, sau đó dùng SDK để truy cập dịch vụ.

Không lưu client secret trong manifest hoặc ConfigMap. Nếu ứng dụng cần secret, hãy cấp quyền đọc đúng secret hoặc secret scope cho identity của ứng dụng.

### 4.3. Google Cloud: service account và Workload Identity

Trên Google Cloud, workload có thể chạy dưới service account được gắn với compute resource. Với GKE, Workload Identity Federation for GKE cho phép Kubernetes service account đại diện cho Google Cloud service account hoặc được cấp quyền trực tiếp theo mô hình hỗ trợ.

Ứng dụng dùng ADC và Google client library để lấy credential. Không cần phân phối service account key JSON cho từng pod.

### 4.4. Không chia sẻ identity giữa workload không liên quan

Nếu nhiều ứng dụng dùng cùng một identity, audit log khó xác định workload nào thực hiện thao tác và phạm vi sự cố sẽ rộng hơn.

Tách identity theo:

- Ứng dụng hoặc service.
- Môi trường development, staging và production.
- Nhiệm vụ đọc secret, ghi dữ liệu hoặc quản trị.
- Namespace hoặc service account.
- Mức độ nhạy cảm của dữ liệu.

Chỉ dùng identity chung khi các workload thực sự có cùng ranh giới tin cậy và cùng yêu cầu quyền.

## 5. Chọn secret manager phù hợp

Workload identity giải quyết danh tính; secret manager lưu trữ và phân phối giá trị bí mật khi cần. Những giá trị thường được lưu gồm password database, API token, private key, webhook secret và credential của hệ thống bên ngoài.

Các lựa chọn phổ biến:

| Nền tảng | Dịch vụ | Cách workload truy cập |
|---|---|---|
| AWS | AWS Secrets Manager hoặc Systems Manager Parameter Store (SecureString) | IAM role và AWS SDK/API |
| Azure | Azure Key Vault | Managed Identity hoặc Workload Identity |
| Google Cloud | Secret Manager | Service account/Workload Identity và API |
| Đa nền tảng | HashiCorp Vault hoặc secret broker phù hợp | Workload auth method và policy |

Chọn kho bí mật dựa trên:

- Nơi workload chạy và identity provider hỗ trợ.
- Yêu cầu rotation, versioning và audit.
- Quyền truy cập theo secret/path.
- Khả năng đồng bộ với runtime hoặc orchestrator.
- Availability, latency, quota và chi phí.
- Cách backup, recovery và xử lý sự cố.
- Yêu cầu lưu trữ theo vùng hoặc quy định dữ liệu.

Không chọn secret manager chỉ vì Terraform có data source cho dịch vụ đó. Điều quan trọng là workload có thể truy cập an toàn khi chạy và secret không bị sao chép không cần thiết qua Terraform state.

## 6. Để Terraform quản lý tham chiếu và quyền, workload đọc secret lúc runtime

Một mẫu kiến trúc thường phù hợp là Terraform tạo secret container, IAM policy và workload identity; quy trình bảo mật riêng ghi secret value; ứng dụng dùng identity để đọc secret khi chạy.

Ví dụ Terraform tạo một secret container trên AWS:

```hcl
resource "aws_secretsmanager_secret" "database" {
  name                    = "production/application/database"
  description             = "Thông tin kết nối database của application"
  recovery_window_in_days = 30
}

resource "aws_iam_policy" "read_database_secret" {
  name = "application-read-database-secret"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = aws_secretsmanager_secret.database.arn
    }]
  })
}
```

Ví dụ chỉ minh họa secret metadata và policy. Role cần được gắn với workload identity theo cơ chế triển khai của nền tảng. Secret value được ghi bởi quy trình bảo mật riêng, không truyền qua HCL.

Terraform có thể đưa ARN hoặc resource identifier vào cấu hình workload:

```hcl
resource "aws_ecs_task_definition" "app" {
  family = "application"

  container_definitions = jsonencode([
    {
      name  = "app"
      image = var.application_image
      secrets = [{
        name      = "DATABASE_CREDENTIAL"
        valueFrom = aws_secretsmanager_secret.database.arn
      }]
    }
  ])
}
```

Ở ví dụ này, task execution role hoặc task role cần có quyền phù hợp tùy cách nền tảng lấy secret và cách ứng dụng sử dụng secret. Xác định rõ thành phần nào gọi Secrets Manager: agent/runtime của nền tảng hay chính ứng dụng.

### 6.1. Phân biệt secret reference và secret value

- **Secret reference:** ARN, resource ID, tên secret hoặc path; thường có thể đưa vào HCL nếu không chứa thông tin nhạy cảm.
- **Secret value:** password, token, private key hoặc chuỗi nhạy cảm; cần tránh đưa vào Terraform state và plan.
- **Secret metadata:** tên, description, tags, rotation policy; có thể được Terraform quản lý tùy yêu cầu.
- **Secret version:** phiên bản của giá trị bí mật; cần xác định hệ thống nào sở hữu việc tạo và rotation.

Tham chiếu secret thường đủ để workload biết nơi cần lấy dữ liệu. Không cần Terraform đọc secret value chỉ để chuyển nó tiếp vào một cấu hình khác nếu runtime có thể tự truy cập secret manager.

### 6.2. Khi nào Terraform cần đọc secret value?

Có trường hợp provider hoặc API yêu cầu một giá trị bí mật tại thời điểm provisioning. Trước khi dùng data source đọc secret, hãy xác định:

- Giá trị có được ghi vào Terraform state không?
- Giá trị có xuất hiện trong saved plan hoặc plan JSON không?
- Provider có hỗ trợ write-only argument hoặc ephemeral value không?
- Có thể để workload đọc secret lúc runtime thay thế không?
- Có thể dùng một quy trình chuyên biệt ngoài Terraform để cấp giá trị không?

Nếu không có cơ chế ngăn lưu trữ phù hợp, không đọc secret value qua Terraform chỉ để tiện truyền dữ liệu.

## 7. Hiểu rủi ro secret trong variable, data source, state và plan

Đánh dấu một biến là `sensitive` giúp Terraform che giá trị trong một số output CLI, nhưng không tự loại giá trị khỏi state hoặc saved plan.

Ví dụ:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}
```

Khi giá trị được truyền vào một resource argument thông thường, provider có thể ghi giá trị đó vào state. Saved plan cũng có thể chứa dữ liệu nhạy cảm. Vì vậy:

- Không xem `sensitive = true` là mã hóa.
- Không commit state, plan hoặc plan JSON.
- Hạn chế quyền đọc state và artifact.
- Dùng backend có encryption at rest và TLS.
- Không in secret qua output, debug hoặc shell trace.
- Không lưu secret trong `.tfvars` được commit.
- Ưu tiên ephemeral/write-only khi provider và Terraform hỗ trợ đúng trường hợp.

### 7.1. Data source đọc secret không làm secret biến mất khỏi state

Ví dụ về cách đọc secret value bằng data source:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}
```

Thuộc tính `secret_string` có thể được dùng trong cấu hình, nhưng giá trị đọc được có thể xuất hiện trong state hoặc plan tùy đường đi và schema provider. Gắn `sensitive` vào output hoặc biến chỉ che một số hiển thị; không tự ngăn Terraform lưu giá trị.

Nếu ứng dụng có thể đọc secret trực tiếp bằng IAM role của nó, nên truyền secret ARN/reference và để ứng dụng lấy value lúc runtime.

### 7.2. Không truyền secret qua output

Không tạo output chứa password hoặc token chỉ để module caller nhận giá trị:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Output sensitive vẫn có thể được lưu trong state. Chỉ xuất reference không nhạy cảm nếu caller cần biết secret nằm ở đâu.

### 7.3. State và plan phải được bảo vệ như dữ liệu nhạy cảm

State có thể chứa nhiều thuộc tính do provider đọc, bao gồm giá trị secret nếu resource schema lưu chúng. Saved plan và JSON plan cũng có thể chứa dữ liệu cấu hình hoặc giá trị nhạy cảm.

Áp dụng:

- Backend remote có encryption at rest, TLS và kiểm soát IAM.
- Quyền đọc state tách khỏi quyền đọc source code thông thường.
- Audit access và thay đổi state.
- Versioning/backup có retention và quyền truy cập phù hợp.
- Artifact plan chỉ chia sẻ với reviewer được phép.
- Không tải state/plan vào issue, chat hoặc log công khai.
- Xử lý state backup như bản sao nhạy cảm; không commit vào Git.

## 8. Ephemeral values và write-only arguments

Các phiên bản Terraform mới bổ sung cơ chế giảm việc lưu dữ liệu tạm thời trong state và plan. Chỉ dùng khi phiên bản CLI và provider resource thực sự hỗ trợ.

### 8.1. Ephemeral variable và ephemeral resource

Terraform hỗ trợ ephemeral values từ phiên bản 1.10. Ephemeral variable có thể được khai báo để giá trị không được lưu trong state hoặc plan:

```hcl
variable "temporary_api_token" {
  type      = string
  sensitive = true
  ephemeral = true
}
```

Ephemeral value chỉ được dùng trong các ngữ cảnh Terraform cho phép. Nó không phải cách biến mọi biến Terraform thành dữ liệu không lưu trữ; cần tuân thủ giới hạn tham chiếu của ngôn ngữ.

Terraform cũng hỗ trợ ephemeral resources khi provider có triển khai schema tương ứng. Chúng phù hợp với dữ liệu chỉ cần trong một thao tác, chẳng hạn token ngắn hạn được lấy trong lúc apply.

### 8.2. Write-only resource arguments

Terraform 1.11 bổ sung hỗ trợ write-only arguments trong resource schema. Provider có thể cung cấp một argument nhận giá trị khi tạo/cập nhật nhưng không đọc ngược giá trị đó vào state.

Ví dụ khái niệm:

```hcl
resource "example_database" "main" {
  name        = "application"
  password_wo = var.temporary_database_password
}
```

`password_wo` ở đây là tên minh họa cho một write-only argument; tên thực tế phụ thuộc provider và resource. Không tự đặt hậu tố `_wo` nếu schema provider không định nghĩa nó.

Write-only argument có thể cần một trường version hoặc trigger bổ sung để Terraform biết khi nào cần gửi lại giá trị mới. Đọc tài liệu đúng resource và kiểm tra plan behavior trước khi dùng.

### 8.3. Không nhầm sensitive, ephemeral và write-only

| Cơ chế | Tác dụng | Có tự ngăn lưu trong state/plan? |
|---|---|---|
| `sensitive = true` | Che một số giá trị trong output CLI | Không |
| `ephemeral = true` | Đánh dấu giá trị tạm thời, chỉ dùng ở ngữ cảnh được phép | Có, theo giới hạn ephemeral |
| Write-only argument | Gửi giá trị tới provider nhưng không đọc ngược vào state | Có, nếu provider triển khai đúng schema |
| Secret manager reference | Cung cấp vị trí để workload lấy secret | Không chứa secret value nếu chỉ truyền reference |

Cơ chế mới không thay thế quyền truy cập, encryption, audit hoặc rotation. Cần kiểm tra phiên bản Terraform CLI, provider và resource trước khi thiết kế dựa vào tính năng đó.

## 9. Cấp secret cho workload qua runtime, không qua provisioner

Tránh truyền password, token hoặc private key vào `user_data`, provisioner `local-exec`/`remote-exec`, template file hoặc command line nếu workload có thể lấy secret trực tiếp bằng identity.

Ví dụ không nên làm:

```hcl
resource "aws_instance" "app" {
  user_data = var.bootstrap_script
}
```

Không nội suy secret value vào `bootstrap_script`. Giá trị có thể bị ghi vào state, plan, metadata instance, cloud-init log hoặc hệ thống quan sát. Việc xóa khỏi HCL sau đó không bảo đảm mọi bản sao đã biến mất.

Mẫu an toàn hơn:

1. Terraform gắn workload identity cho instance hoặc service.
2. Terraform truyền secret reference không nhạy cảm vào cấu hình runtime.
3. Ứng dụng dùng SDK để xác thực bằng identity.
4. Ứng dụng lấy secret từ secret manager khi cần.
5. Secret được giữ trong memory theo thời gian cần thiết và không ghi vào log.
6. Runtime refresh hoặc reload secret khi rotation diễn ra.

Nếu workload buộc phải nhận secret lúc khởi động, dùng cơ chế secret injection của nền tảng hoặc secret volume có kiểm soát. Tránh đưa secret vào image, source repository, environment dump hoặc process argument có thể bị quan sát.

## 10. Least privilege và tách quyền theo nhiệm vụ

Quyền của Terraform deployer và workload nên được tách.

Ví dụ ma trận quyền:

| Danh tính | Quyền cần thiết | Quyền nên tránh |
|---|---|---|
| Terraform CI deployer | Đọc backend, quản lý resource thuộc stack được giao, gán role theo phạm vi được phép | Đọc mọi application secret nếu không cần |
| Workload application | Đọc đúng secret và gọi API cần thiết | Tạo/xóa network, IAM role hoặc backend state |
| Secret rotation job | Tạo secret version mới và cập nhật metadata/rotation state | Quyền quản trị toàn bộ cloud account |
| Operator break-glass | Quyền khẩn cấp có kiểm soát và audit | Dùng credential này trong pipeline thông thường |

### 10.1. Giới hạn quyền đọc secret

Policy nên giới hạn tới đúng secret ARN, Key Vault secret hoặc Secret Manager resource cần thiết. Tránh cấp wildcard cho toàn bộ secret store nếu ứng dụng chỉ cần một vài giá trị.

Nếu workload chỉ cần đọc một secret, không cấp quyền tạo, sửa hoặc xóa secret. Quyền rotation nên thuộc một danh tính riêng.

### 10.2. Hạn chế quyền tạo và gán identity

Terraform deployer có thể cần tạo role hoặc gắn policy, nhưng đây là quyền nhạy cảm. Hạn chế quyền iam:PassRole, role assignment hoặc service account impersonation vào các role được cho phép.

Nếu deployer có thể tự gán một role quản trị rộng cho workload, ranh giới least privilege sẽ bị phá vỡ. Kiểm soát cả quyền tạo identity lẫn quyền gắn identity vào resource.

### 10.3. Tách môi trường

Development, staging và production nên dùng identity, secret path và policy riêng. Không dùng secret production trong test hoặc pull request preview.

Tên secret nên thể hiện scope môi trường và ứng dụng, nhưng tránh đưa dữ liệu bí mật vào tên hoặc tag. Quyền truy cập phải được xác minh bằng policy chứ không chỉ dựa vào naming convention.

## 11. Rotation, versioning và thu hồi credential

Credential an toàn cần vòng đời rõ ràng. Rotation không chỉ là tạo giá trị mới; workload phải nhận giá trị mới và credential cũ phải được thu hồi theo kế hoạch.

Quy trình rotation tham khảo:

1. Tạo secret version mới trong secret manager.
2. Cập nhật hoặc chuyển alias/stage sang version mới theo cơ chế dịch vụ.
3. Xác nhận workload có thể đọc và dùng credential mới.
4. Theo dõi lỗi xác thực và health check.
5. Thu hồi credential cũ sau khi xác nhận chuyển đổi thành công.
6. Ghi audit event và thời điểm rotation.
7. Xác nhận Terraform không cố ghi đè version do rotation service quản lý.

Với database, có thể cần chiến lược hai credential hoặc giai đoạn overlap để tránh downtime. Với API token, xác nhận provider bên ngoài cho phép hai token cùng tồn tại trong khoảng chuyển đổi.

### 11.1. Rotation tự động và Terraform

Nếu secret manager có rotation lambda/job, hãy xác định hệ thống nào sở hữu secret value và version. Terraform có thể quản lý rotation schedule, policy và secret metadata; rotation service quản lý value nếu đó là thiết kế được chọn.

Không để Terraform apply liên tục đặt lại secret value cũ sau mỗi lần rotation. Tránh đưa giá trị đã rotate vào HCL hoặc biến dài hạn chỉ để làm plan sạch.

### 11.2. Thu hồi khi có sự cố

Khi nghi ngờ credential bị lộ:

- Thu hồi hoặc disable credential và session liên quan.
- Tạo credential mới và cập nhật workload.
- Xem audit log để xác định phạm vi sử dụng.
- Kiểm tra state, plan, CI logs, artifacts và các bản sao có thể đã chứa secret.
- Hạn chế truy cập hoặc xóa bản sao theo quy trình retention/incident response.
- Xem lại trust policy, IAM permission và pipeline access.
- Ghi nhận nguyên nhân và biện pháp phòng ngừa tái diễn.

Xóa secret khỏi source code không tự xóa secret khỏi Git history, state version, backup hoặc artifact. Xử lý toàn bộ nơi đã lưu và rotate giá trị bị lộ.

## 12. Quản lý credential trong CI/CD

CI/CD là một ranh giới tin cậy quan trọng vì pipeline có thể đọc source, nhận token và thay đổi hạ tầng.

Một pipeline nên:

- Dùng OIDC federation hoặc credential ngắn hạn nếu có thể.
- Chỉ cho protected branch/environment triển khai production.
- Không cấp production identity cho pull request từ fork hoặc nguồn không tin cậy.
- Tách job kiểm tra source khỏi job có quyền apply.
- Giới hạn quyền token theo job và audience.
- Dùng runner được quản lý và cập nhật.
- Không bật shell tracing khi xử lý secret.
- Không in environment variables hoặc token ra log.
- Bảo vệ plan/state artifact và giới hạn retention.
- Ghi nhận commit, workflow, actor và cloud role trong audit.

### 12.1. Phân tách plan và apply

Có thể tách pipeline:

```mermaid
flowchart TD
    A["Pull request"]
    B["fmt, validate, static scan"]
    C["Plan với identity chỉ đọc hoặc quyền tối thiểu"]
    D["Review plan và policy"]
    E["Protected approval"]
    F["Apply job nhận OIDC token"]
    G["Cloud IAM cấp credential ngắn hạn"]
    H["Terraform provider thực hiện thay đổi"]
    A --> B --> C --> D --> E --> F --> G --> H
```

Quyền plan không phải lúc nào cũng chỉ đọc: provider có thể cần quyền đọc nhiều resource và data source, backend cần quyền đọc state, một số API refresh có hành vi đặc thù. Xác định quyền thực tế theo provider/backend và không giả định mọi plan đều chỉ cần quyền read đơn giản.

Apply job chỉ nhận credential sau khi approval và policy gate thành công. Không tái sử dụng credential của job kiểm tra source code.

### 12.2. Bảo vệ token trong log và artifact

Không dùng các cách sau:

- `set -x` hoặc shell debug khi biến môi trường chứa secret.
- `terraform output -raw` để in secret vào log.
- Lưu token trong command-line argument nếu process list có thể hiển thị.
- Đưa file credential JSON vào artifact.
- Ghi secret vào debug log của provider.
- Đăng plan JSON lên nơi không có kiểm soát quyền.

Masking của CI log là lớp hỗ trợ, không phải bảo đảm tuyệt đối. Một secret bị encode, cắt chuỗi hoặc biến đổi có thể không được masking nhận diện.

## 13. Các lỗi thường gặp khi cấp thông tin xác thực

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Terraform runner cần access key dài hạn | Chưa cấu hình federation hoặc credential chain | Thiết lập OIDC/workload identity |
| OIDC token bị từ chối | Sai issuer, audience, subject hoặc trust policy | Đối chiếu claims thực tế và giới hạn trust |
| Terraform truy cập nhầm account | Credential chain lấy danh tính mặc định khác | Kiểm tra identity, account allow-list và role |
| Workload đọc được quá nhiều secret | IAM policy dùng wildcard hoặc role dùng chung | Tách identity và giới hạn resource scope |
| Secret xuất hiện trong state | Đọc secret qua data source hoặc truyền vào argument được lưu | Chuyển sang runtime retrieval, ephemeral/write-only nếu hỗ trợ |
| Secret bị che trong CLI nhưng vẫn có trong artifact | Nhầm sensitive với không lưu trữ | Bảo vệ state/plan và thiết kế lại luồng dữ liệu |
| Rotation xong plan muốn ghi lại secret cũ | Terraform và rotation service cùng sở hữu value | Chỉ định một owner cho secret version |
| Pod không lấy được token | Service account hoặc federation mapping sai | Kiểm tra namespace, audience, trust và role binding |
| CI pull request có thể assume role production | Trust policy quá rộng | Ràng buộc branch, repository, environment và workflow |
| Ứng dụng chỉ hoạt động sau khi restart | Runtime không reload secret | Thiết kế refresh/reload hoặc rolling restart |
| Credential bị lộ trong user_data | Secret được nội suy vào bootstrap script | Chuyển sang identity và secret retrieval runtime |
| Access denied sau khi tách role | Thiếu action hoặc resource scope cụ thể | Đọc audit/API error và cấp đúng quyền tối thiểu |

## 14. Quy trình thiết kế và triển khai credential an toàn

Có thể thực hiện theo trình tự:

1. **Liệt kê nhu cầu:** xác định Terraform provider, backend, workload và dịch vụ cần truy cập.
2. **Phân loại dữ liệu:** phân biệt identity, token tạm, secret value, secret reference và metadata.
3. **Chọn identity provider:** dùng OIDC federation, managed identity hoặc service account identity phù hợp nền tảng.
4. **Thiết kế trust:** giới hạn issuer, audience, repository, branch, environment, namespace hoặc service account.
5. **Thiết kế quyền:** tách deployer, workload và rotation job; áp dụng least privilege.
6. **Chọn secret manager:** xác định secret path, owner, audit, versioning, rotation và recovery.
7. **Thiết kế luồng runtime:** workload đọc secret bằng identity khi cần; truyền reference qua Terraform.
8. **Đánh giá state/plan:** kiểm tra provider schema, data source, sensitive, ephemeral và write-only support.
9. **Tích hợp CI/CD:** tách job, bảo vệ branch/environment, token scope và artifact.
10. **Kiểm thử:** xác nhận identity đúng, quyền đủ và không vượt phạm vi; kiểm tra rotation và thu hồi.
11. **Theo dõi:** audit access, secret version, token issuance và lỗi xác thực.
12. **Diễn tập sự cố:** kiểm tra khả năng revoke, rotate và xác định các bản sao dữ liệu nhạy cảm.

## Checklist

- [ ] Đã tách Terraform execution identity khỏi workload identity.
- [ ] Ưu tiên OIDC federation, managed identity hoặc credential ngắn hạn.
- [ ] Trust policy giới hạn issuer, audience và subject/claims phù hợp.
- [ ] Pull request từ nguồn không tin cậy không nhận production credential.
- [ ] Provider dùng credential chain hoặc federation; không chứa access key trong HCL.
- [ ] Workload có identity riêng theo ranh giới tin cậy.
- [ ] Quyền đọc secret giới hạn đúng secret và đúng môi trường.
- [ ] Terraform quản lý secret reference/policy khi phù hợp; workload lấy value lúc runtime.
- [ ] Đã đánh giá việc data source hoặc resource argument có lưu secret vào state/plan không.
- [ ] Không nhầm `sensitive` với cơ chế không lưu trữ.
- [ ] Ephemeral values và write-only arguments chỉ dùng khi Terraform/provider hỗ trợ.
- [ ] Không truyền secret qua user_data, provisioner, output hoặc log.
- [ ] Backend, state, plan và backup được mã hóa và giới hạn quyền truy cập.
- [ ] Có rotation, versioning, audit và quy trình thu hồi credential.
- [ ] CI tách job kiểm tra source khỏi job có quyền apply.
- [ ] Đã kiểm thử đúng identity, least privilege và hành vi sau rotation.
- [ ] Có quy trình xử lý state, artifact và log nếu secret bị lộ.

## Tài liệu tham khảo

- [Terraform: Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Ephemeral Values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
- [Terraform: Provider Configuration](https://developer.hashicorp.com/terraform/language/providers/configuration)
- [AWS: IAM Identity Providers](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers.html)
- [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html)
- [Azure Managed Identities](https://learn.microsoft.com/entra/identity/managed-identities-azure-resources/overview)
- [Azure Key Vault](https://learn.microsoft.com/azure/key-vault/general/overview)
- [Google Cloud Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation)
- [Google Cloud Secret Manager](https://cloud.google.com/secret-manager/docs/overview)
- [HashiCorp Vault: Authentication](https://developer.hashicorp.com/vault/docs/auth)
