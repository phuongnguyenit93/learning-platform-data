# Thiết kế quyền tối thiểu cho provider và quyền riêng cho backend

Terraform cần truy cập hai phạm vi khác nhau khi quản lý hạ tầng: provider gọi API của nền tảng cloud để đọc, tạo, cập nhật hoặc xóa resource; backend lưu và khóa Terraform state để các lần chạy cùng làm việc trên một nguồn trạng thái nhất quán. Hai phạm vi này có mục đích, dữ liệu và quyền cần thiết khác nhau.

Nếu dùng một credential quản trị rộng cho cả provider và backend, một lỗi trong cấu hình hoặc pipeline có thể ảnh hưởng đến nhiều tài nguyên và state không liên quan. Thiết kế an toàn tách identity, giới hạn quyền theo môi trường và phạm vi resource, dùng credential ngắn hạn, đồng thời kiểm soát riêng quyền đọc/ghi state, lock file và khóa mã hóa.

Sau bài học này, người học có thể:

- Phân biệt quyền provider với quyền backend trong Terraform.
- Thiết kế identity riêng cho thao tác cloud API và thao tác state.
- Áp dụng least privilege theo account, region, resource type, state key và môi trường.
- Dùng OIDC/workload identity và assume role thay cho credential dài hạn.
- Tách quyền plan và apply khi quy trình vận hành yêu cầu.
- Cấp quyền tối thiểu cho S3 backend, state lock file và KMS key.
- Bảo vệ state, saved plan, backend metadata và log.
- Kiểm soát provider alias, workspace, CI concurrency và audit trail.
- Kiểm thử quyền bằng các thao tác dự kiến và xác nhận quyền ngoài phạm vi bị từ chối.

## 1. Hai mặt phẳng quyền trong Terraform

Một lần chạy Terraform thường tương tác với ít nhất hai hệ thống:

1. **Provider:** plugin gọi API của AWS, Azure, Google Cloud hoặc nền tảng khác để đọc và quản lý resource.
2. **Backend:** hệ thống lưu state, cung cấp state locking và đôi khi lưu metadata liên quan đến lần khởi tạo.

Ví dụ một root module triển khai VPC trên AWS và lưu state trong S3:

```mermaid
flowchart TD
    CI[Terraform runner / OIDC identity]
    CI -->|Assume role: provider| PR[Provider role]
    PR -->|EC2, VPC, IAM APIs| CLOUD[Cloud resources]
    CI -->|Backend authentication| BR[Backend state role]
    BR -->|Read/write state and lock object| S3[S3 state bucket]
    BR -->|Encrypt/decrypt data key| KMS[KMS key]
```

Provider role cần quyền API để quản lý các resource được khai báo. Backend role cần quyền đọc/ghi đúng state object, quản lý lock file và sử dụng khóa mã hóa nếu backend dùng SSE-KMS. Provider role không cần quyền đọc raw state chỉ vì Terraform đang dùng backend S3; backend role cũng không cần quyền tạo VPC hoặc instance.

### Vì sao phải tách?

- **Giảm blast radius:** provider role bị lộ không tự động có quyền đọc mọi state; backend role bị lộ không tự động có quyền sửa cloud resource.
- **Phân quyền theo nhiệm vụ:** nhóm platform có thể quản lý state storage, còn nhóm workload chỉ quản lý resource thuộc phạm vi của mình.
- **Audit rõ:** log có thể phân biệt hành động trên cloud API với hành động đọc/ghi state.
- **Tách vòng đời:** thay đổi role provider không nhất thiết làm thay đổi quyền backend.
- **Dễ kiểm soát production:** backend và provider có thể yêu cầu approval, identity và policy khác nhau.

Tách role không có nghĩa mọi tổ chức bắt buộc phải có hai tài khoản đăng nhập thủ công. Một CI workload identity có thể được phép assume hai role riêng biệt, nhưng mỗi role vẫn có policy và trust condition độc lập.

## 2. Phân biệt quyền provider và quyền backend

| Nội dung | Provider | Backend |
| --- | --- | --- |
| Mục đích | Đọc và quản lý resource qua API dịch vụ. | Đọc, ghi và khóa state. |
| Ví dụ quyền AWS | `ec2:DescribeVpcs`, `ec2:CreateVpc`, `ec2:DeleteVpc`, `iam:PassRole` khi cần. | `s3:ListBucket`, `s3:GetObject`, `s3:PutObject` và quyền lock file. |
| Dữ liệu truy cập | Thuộc tính resource, data source, metadata dịch vụ. | State snapshot, state history/version, lock metadata. |
| Phạm vi nên giới hạn | Account, region, resource ARN/type, tag hoặc điều kiện dịch vụ. | Bucket, state key, workspace path và lock object. |
| Khóa mã hóa | Quyền KMS nếu provider trực tiếp gọi dịch vụ mã hóa. | Quyền KMS để backend đọc/ghi state mã hóa. |
| Rủi ro chính | Tạo, sửa hoặc xóa sai tài nguyên. | Đọc lộ state, ghi đè state, mất locking hoặc phá vỡ mapping. |

Một số provider có thể truy cập dịch vụ lưu trữ hoặc secret như một resource được quản lý. Khi đó provider role cần quyền dịch vụ tương ứng cho resource đó. Điều này vẫn độc lập với quyền backend mà Terraform dùng để lưu state.

### Backend được khởi tạo trước provider

Terraform cần truy cập backend trong quá trình `terraform init` để cấu hình state location. Backend authentication được cấu hình theo cơ chế riêng của backend; nó không kế thừa một cách tự động khối `provider` trong HCL.

Vì vậy, một `assume_role` trong AWS provider không tự động cấp quyền cho S3 backend. Nếu backend cũng cần assume role, hãy cấu hình identity/role cho backend theo tài liệu backend tương ứng.

## 3. Thiết kế identity riêng cho mỗi môi trường

Không nên dùng một role có quyền quản trị toàn bộ organization cho mọi root module. Hãy xác định môi trường và ownership trước khi tạo role.

Ví dụ phân tách:

| Identity | Phạm vi | Mục đích |
| --- | --- | --- |
| `terraform-dev-provider` | Dev account/project và resource được phép | Plan/apply hạ tầng phát triển. |
| `terraform-staging-provider` | Staging account/project | Kiểm thử trước production. |
| `terraform-prod-provider-plan` | Production resource read scope | Refresh, data lookup và tạo plan theo policy. |
| `terraform-prod-provider-apply` | Production resource mutation scope | Thực hiện thay đổi đã được phê duyệt. |
| `terraform-prod-state` | Production state key và lock file | Đọc/ghi state và khóa đúng phạm vi. |

Tên role chỉ là quy ước. Điều quan trọng là policy thực tế và trust policy phải giới hạn được principal, môi trường và hành động.

### Tách theo account/project

Nếu dev, staging và production ở các cloud account/project riêng, dùng role riêng trong từng account. Cách này tạo ranh giới mạnh hơn so với việc chỉ đổi `var.environment` trong một account.

Nếu nhiều môi trường cùng account, cần giới hạn theo resource ARN, tag, naming convention, network boundary và state key. Không phải API nào cũng hỗ trợ resource-level permission; một số thao tác `Describe`/`List` cần `Resource: "*"`. Khi buộc phải dùng wildcard, hãy giới hạn các điều kiện có thể áp dụng và tách role theo nhiệm vụ.

## 4. Dùng OIDC và credential ngắn hạn

CI runner thường không nên lưu access key dài hạn trong repository hoặc secret chung. Với nền tảng hỗ trợ OIDC federation, runner có thể nhận token ngắn hạn và assume role theo trust policy.

Luồng tổng quát:

1. Workflow chạy trong repository/branch/environment được cho phép.
2. Runner nhận OIDC token có issuer, audience và subject claims.
3. Cloud IAM kiểm tra trust policy.
4. Runner assume role được cấp cho môi trường và công việc đó.
5. Credential tạm thời được sử dụng trong job và hết hạn sau thời gian quy định.

Trust policy nên giới hạn:

- OIDC issuer và audience chính xác.
- Repository/organization hoặc project được phép.
- Branch, tag hoặc protected environment được phép.
- Workflow identity nếu nền tảng cung cấp claim tương ứng.
- Role chỉ dành cho dev, staging hoặc production theo chính sách.

Không dùng wildcard subject quá rộng nếu có thể ràng buộc chính xác. Ví dụ, cho phép mọi repository trong organization assume production role sẽ làm mất phần lớn lợi ích của OIDC federation.

### Ví dụ AWS provider assume role

Provider có thể assume role dành riêng cho cloud resource:

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.provider_role_arn
    session_name = "terraform-${var.environment}"
  }
}
```

Credential nguồn được cung cấp bởi OIDC/web identity hoặc credential chain phù hợp của AWS SDK. Không ghi access key hoặc secret key vào provider block, `terraform.tfvars`, module source hoặc file được commit.

`assume_role` trong provider chỉ áp dụng cho provider configuration đó. Nếu có provider alias, mỗi alias có thể cần role và phạm vi khác nhau.

## 5. Cấu hình backend với identity riêng

Ví dụ S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Backend block không thể tham chiếu `var.*`, `local.*`, resource hoặc output. Những giá trị backend cần được cung cấp qua cấu hình backend tĩnh, partial backend config hoặc cơ chế credential được hỗ trợ. Không đưa secret vào backend config vì thông tin cấu hình có thể được lưu trong thư mục `.terraform` và xuất hiện trong artifact/log.

### Backend role assume role

S3 backend có cấu hình assume role riêng. Ví dụ cấu trúc:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true

    assume_role {
      role_arn = "arn:aws:iam::111122223333:role/terraform-prod-state"
    }
  }
}
```

Role ARN ở đây là định danh cấu hình, không phải secret. Trong tổ chức nhiều môi trường, có thể dùng partial backend configuration hoặc cách tổ chức root module riêng để chọn role/key phù hợp. Xác nhận cú pháp với phiên bản Terraform đang sử dụng.

Provider assume role và backend assume role là hai cấu hình độc lập. Thay đổi provider role không tự thay đổi quyền backend role.

## 6. Quyền tối thiểu cho S3 backend

Với S3 backend sử dụng native state locking bằng lock file (`use_lockfile = true`, Terraform 1.10 trở lên), quyền thường cần được giới hạn vào bucket, state object và lock object cụ thể.

Các quyền cơ bản:

| Tài nguyên | Hành động | Mục đích |
| --- | --- | --- |
| Bucket | `s3:ListBucket` | Liệt kê/xác định object trong phạm vi prefix cần thiết. |
| State object | `s3:GetObject` | Đọc state hiện tại. |
| State object | `s3:PutObject` | Ghi state mới sau thao tác thay đổi. |
| Lock object (`<key>.tflock`) | `s3:GetObject` | Đọc trạng thái lock. |
| Lock object (`<key>.tflock`) | `s3:PutObject` | Tạo lock file. |
| Lock object (`<key>.tflock`) | `s3:DeleteObject` | Xóa lock file khi giải phóng khóa. |

Không cấp `s3:DeleteObject` trên state object chỉ vì backend cần xóa lock file. State object và lock object là hai ARN khác nhau. Cần xác minh policy thực tế theo backend options, workspace path và cách tổ chức state.

### Ví dụ policy theo một state key

Ví dụ policy khung cho state key production network:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListOnlyNetworkStatePrefix",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::company-terraform-state",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "platform/production/network/terraform.tfstate",
            "platform/production/network/terraform.tfstate.tflock"
          ]
        }
      }
    },
    {
      "Sid": "ReadWriteOnlyNetworkState",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::company-terraform-state/platform/production/network/terraform.tfstate"
    },
    {
      "Sid": "ManageOnlyNetworkLockFile",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::company-terraform-state/platform/production/network/terraform.tfstate.tflock"
    }
  ]
}
```

Đây là policy minh họa cho một state key, không phải policy hoàn chỉnh cho mọi backend deployment. Nếu dùng workspace khác `default`, S3 backend có thể đặt state dưới workspace key prefix; cần mở rộng resource ARN và `s3:prefix` đúng các workspace được phép. Kiểm tra thêm bucket policy, VPC endpoint policy, permission boundary và SCP vì các lớp này có thể giới hạn hoặc từ chối quyền đã cấp trong identity policy.

### Phân biệt quyền plan và apply ở backend

Plan thường cần đọc state và tạo/giải phóng lock. Apply cần các quyền đó và cần ghi state sau khi thao tác hoàn tất. Vì vậy, nếu tách backend identity cho plan/apply, không được bỏ quyền lock chỉ vì job plan không ghi state. Ngược lại, role plan có thể không cần quyền ghi state object nếu quy trình và backend thực tế không yêu cầu thao tác đó; phải kiểm chứng bằng backend/provider version và workflow đã dùng.

Trong nhiều triển khai, một backend role theo state key được dùng cho cả plan và apply, còn provider roles được tách quyền đọc và thay đổi resource. Đây là lựa chọn đơn giản hơn nếu tách backend role gây phức tạp mà không tạo thêm ranh giới hữu ích.

## 7. Bảo vệ state bằng KMS và bucket controls

Terraform state có thể chứa giá trị nhạy cảm từ resource, data source và biến. Mã hóa là yêu cầu quan trọng nhưng không thay thế kiểm soát truy cập.

Với S3 SSE-KMS, backend identity cần quyền KMS tương ứng để mã hóa/giải mã object. Các quyền thường gặp gồm `kms:Encrypt`, `kms:Decrypt` và `kms:GenerateDataKey`; quyền chính xác phụ thuộc cơ chế sử dụng khóa và policy.

Ví dụ backend:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "platform/production/network/terraform.tfstate"
    region               = "ap-southeast-1"
    encrypt              = true
    kms_key_id           = "arn:aws:kms:ap-southeast-1:111122223333:key/00000000-0000-0000-0000-000000000000"
    use_lockfile         = true
  }
}
```

KMS key ARN là định danh khóa, không phải bí mật. Key policy phải cho phép backend role dùng khóa trong đúng ngữ cảnh; đồng thời giới hạn người có thể thay đổi key policy hoặc schedule deletion.

### Các lớp bảo vệ bổ sung

- Bật bucket versioning để hỗ trợ phục hồi object version.
- Bật block public access và tắt ACL nếu kiến trúc cho phép.
- Dùng bucket policy buộc TLS và yêu cầu encryption phù hợp.
- Hạn chế truy cập qua VPC endpoint nếu phù hợp với kiến trúc runner.
- Ghi audit log truy cập object và thay đổi policy.
- Dùng retention/backup theo yêu cầu phục hồi.
- Hạn chế quyền xóa bucket, object version và KMS key.
- Kiểm tra quyền khôi phục độc lập với quyền apply thông thường.

Không cấp quyền quản trị bucket hoặc KMS key cho provider role chỉ để Terraform quản lý resource khác. Nếu Terraform cần quản lý chính bucket state, nên dùng một bootstrap stack/role riêng để tránh vòng phụ thuộc và tự khóa quyền truy cập state của chính nó.

## 8. Quyền provider theo hành động và resource

Provider role cần các quyền mà Terraform và provider sử dụng để refresh, đọc data source, lập plan và thực hiện thay đổi. Quyền không chỉ là create/update/delete; plan cũng cần đọc trạng thái hiện tại.

Một cách thiết kế:

1. Liệt kê resource type mà module quản lý.
2. Xác định API read/describe/list cần cho refresh và data source.
3. Xác định API create/update/delete cần cho apply.
4. Xác định quyền phụ trợ như pass role, attach policy, create tag hoặc đọc KMS key.
5. Giới hạn resource ARN và điều kiện theo account/region/tag khi dịch vụ hỗ trợ.
6. Loại quyền không còn cần sau khi module thay đổi.

Ví dụ một module quản lý VPC có thể cần các hành động đọc VPC, subnet, route table và security group; khi apply, nó cần thêm các hành động tạo/sửa/xóa tương ứng. Một module EC2 có thể cần quyền đọc AMI, subnet, security group và instance profile; nếu gắn IAM instance profile, có thể cần `iam:PassRole` với role ARN cụ thể.

Không nên lấy một policy `AdministratorAccess` làm baseline rồi chỉ đổi tên thành `TerraformRole`. Hãy tạo policy theo resource types và operations thật sự cần. Tuy nhiên, một số API đọc của cloud provider không hỗ trợ resource-level ARN; khi đó wildcard có thể cần thiết cho hành động đọc, nhưng không nên mở rộng wildcard sang quyền ghi nếu không cần.

### Quyền tag và điều kiện theo tag

Một số dịch vụ hỗ trợ giới hạn thao tác theo tag hoặc request tag. Điều này có thể giúp role chỉ quản lý resource thuộc một ứng dụng hoặc môi trường. Cần lưu ý rằng thao tác tạo resource có thể chưa có tag trước khi resource tồn tại; policy phải dùng đúng condition key cho create request và resource-level action.

Không dựa hoàn toàn vào tag nếu principal có quyền tự sửa tag để vượt policy. Kết hợp tag conditions với account separation, naming, permission boundary và quyền quản lý tag.

## 9. Tách quyền đọc/plan và quyền apply

Trong pipeline có approval gate, có thể tách provider identity cho bước plan và apply:

| Job | Provider permissions | Backend permissions | Mục đích |
| --- | --- | --- | --- |
| Pull request plan | Đọc resource và data source cần refresh; không có quyền mutate nếu provider/API cho phép tách rõ. | Đọc state và quản lý lock; có thể không cần ghi state object tùy backend flow. | Review tác động của thay đổi. |
| Approved apply | Quyền mutate đúng resource scope và các thao tác phụ trợ cần thiết. | Đọc/ghi state, quản lý lock và KMS. | Thực hiện plan đã được phê duyệt. |
| Drift/read-only audit | Quyền đọc cần thiết cho refresh và data source. | Đọc state và lock theo quy trình kiểm tra. | Phát hiện khác biệt mà không thay đổi hạ tầng. |

Plan không luôn đồng nghĩa với một vai trò read-only hoàn hảo. Một số provider có hành vi API phụ trợ, data source hoặc tính năng cần quyền ngoài thao tác đọc thuần túy. Hãy xác minh permission bằng log và thử nghiệm trong môi trường test.

### Saved plan là artifact nhạy cảm

Saved plan có thể chứa giá trị cấu hình và dữ liệu nhạy cảm. Khi pipeline tạo plan để chờ approval:

- Lưu artifact trong kho riêng tư có quyền truy cập giới hạn.
- Gắn artifact với commit, root module, workspace, backend state và môi trường.
- Giới hạn thời gian lưu và không đăng plan thô vào log công khai.
- Apply đúng artifact đã được review; nếu state hoặc input thay đổi, tạo plan mới.
- Dùng provider identity apply đã được phê duyệt.

Saved plan không phải một cơ chế phân quyền. Người có quyền apply và credential phù hợp vẫn có thể thực hiện thao tác theo plan; cần bảo vệ cả artifact lẫn identity.

## 10. Provider alias và nhiều account

Một root module có thể dùng nhiều provider configuration để đọc network account trung tâm và tạo workload trong account ứng dụng.

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.application_role_arn
  }
}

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

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws
  }

  vpc_id = data.aws_vpc.shared.id
}
```

Provider alias `network` chỉ có quyền đọc network cần thiết; provider mặc định có quyền quản lý workload trong application account. Child module chỉ nhận provider configuration mà nó cần.

### Không truyền provider thừa cho child module

Nếu child module chỉ quản lý resource ứng dụng, không truyền provider có quyền quản trị account mạng hoặc security organization. Provider mapping là một phần của ranh giới quyền; module nên nhận đúng alias cần thiết.

Khi dùng nhiều alias, đặt tên theo vai trò hoặc account, kiểm tra `provider = aws.<alias>` cho từng resource/data source và xác minh identity thực tế. Một alias tên `production` không chứng minh credential đang trỏ tới production account.

## 11. Backend quyền theo workspace và state key

State key nên phản ánh ownership và môi trường. Ví dụ:

```text
platform/dev/network/terraform.tfstate
platform/staging/network/terraform.tfstate
platform/production/network/terraform.tfstate
platform/production/application/terraform.tfstate
```

Backend role cho production network không cần đọc state production application nếu hai state có owner và lifecycle riêng. Hãy cấp quyền đúng object path.

Nếu dùng CLI workspaces với S3 backend, state object có thể được đặt dưới workspace key prefix. Policy cần bao phủ đúng path của các workspace được phép; không mở toàn bộ bucket chỉ vì có nhiều workspace.

Workspace không phải ranh giới bảo mật. Người có quyền đọc bucket/prefix vẫn có thể truy cập object theo quyền IAM; không dùng workspace thay cho account separation hoặc IAM policy.

### Tách state bootstrap

State bucket, KMS key và IAM roles thường nên được tạo bởi bootstrap stack hoặc quy trình nền tảng riêng. Nếu một root module vừa quản lý state bucket của chính nó vừa phụ thuộc vào backend nằm trong bucket đó, việc hỏng hoặc xóa nhầm bucket có thể làm mất khả năng quản lý state.

Bootstrap identity có quyền rộng hơn nhưng chỉ được dùng trong workflow riêng, có approval và audit. Workload Terraform roles không cần quyền xóa bucket state hoặc sửa key policy.

## 12. Các quyền thường bị cấp thừa

| Quyền/phạm vi quá rộng | Rủi ro | Điều chỉnh |
| --- | --- | --- |
| `AdministratorAccess` cho mọi provider job | Có thể sửa hoặc xóa toàn bộ tài nguyên trong account. | Tách role theo module/resource scope và hành động. |
| `s3:*` trên toàn bucket state | Có thể đọc/xóa state của môi trường khác hoặc phá lock. | Giới hạn bucket actions và object ARN theo key. |
| `s3:DeleteObject` trên state object | Có thể xóa snapshot state. | Chỉ cấp DeleteObject cho lock file nếu backend cần. |
| `kms:*` trên mọi key | Có thể giải mã hoặc thay đổi khóa không liên quan. | Giới hạn key ARN và các action cần thiết. |
| Provider role đọc toàn bộ state bucket | Lộ state ngoài phạm vi workload. | Tách backend identity và không cấp quyền state cho provider. |
| Một role dùng cho dev và production | Lỗi workflow có thể tác động nhầm môi trường. | Tách trust, role và account/project. |
| Credential dài hạn trong CI secrets | Khó xoay vòng và có thể bị tái sử dụng ngoài pipeline. | OIDC/workload identity và credential ngắn hạn. |
| `iam:PassRole` trên `*` | Có thể gắn workload với role mạnh hơn dự kiến. | Giới hạn role ARN và điều kiện `iam:PassedToService` khi phù hợp. |
| Quyền sửa trust policy từ provider role | Có thể mở rộng principal được assume role. | Tách IAM administration khỏi workload role. |

## 13. Không tắt state locking để vượt qua quyền thiếu

Backend locking ngăn nhiều Terraform operation cùng sửa một state tại một thời điểm. Với S3 native lock file, Terraform cần quyền đọc, tạo và xóa lock object. Nếu thiếu quyền, hãy sửa policy theo đúng key/lock object hoặc xử lý lỗi backend.

Không dùng `-lock=false` như cách khắc phục mặc định. Tắt locking có thể cho phép hai lần apply ghi state cạnh tranh và gây mất mapping. Nếu backend locking gặp sự cố, dừng các job liên quan, xác minh lock owner và xử lý theo runbook.

`terraform force-unlock` chỉ nên dùng khi đã xác minh lock thực sự stale và người vận hành có quyền xử lý. Không xóa lock object thủ công khi còn một Terraform process đang hoạt động.

## 14. Bảo vệ file và metadata cục bộ

Ngoài backend, Terraform tạo một số file local có thể chứa thông tin cấu hình hoặc metadata:

- `.terraform/` chứa plugin/module cache và metadata backend.
- `.terraform.lock.hcl` ghi provider selections/checksums; file này thường nên được commit.
- Saved plan như `tfplan` có thể chứa giá trị nhạy cảm.
- JSON plan từ `terraform show -json` có thể chứa dữ liệu nhạy cảm.
- Log `TF_LOG` và provider diagnostics có thể chứa request/response metadata.
- File biến tạm và backend config có thể chứa credential nếu được cấu hình sai.

Quy tắc vận hành:

- Không commit `.terraform/`, state file, saved plan hoặc credential.
- Commit `.terraform.lock.hcl` để cố định provider dependency theo chính sách dự án.
- Giới hạn quyền đọc workspace filesystem của runner.
- Xóa artifact tạm theo retention policy sau khi hoàn tất.
- Không in environment variables chứa credential ra log.
- Không chia sẻ raw state hoặc JSON plan trong pull request công khai.
- Dùng secret scanning và artifact access control.

## 15. Kiểm tra quyền theo cách có kiểm soát

Least privilege cần được kiểm chứng bằng hành vi, không chỉ dựa trên tên policy. Một quy trình kiểm tra có thể gồm:

1. Xác nhận principal/role thực tế mà backend sử dụng.
2. Xác nhận principal/role thực tế của từng provider alias.
3. Chạy plan cho một root module test có resource scope nhỏ.
4. Xác nhận provider đọc được resource cần thiết.
5. Xác nhận backend đọc state và tạo/giải phóng lock đúng key.
6. Xác nhận role không đọc được state key ngoài phạm vi.
7. Xác nhận provider role không truy cập bucket state nếu không có yêu cầu.
8. Xác nhận apply role chỉ có quyền mutate resource được giao.
9. Ghi lại AccessDenied và policy adjustment cần thiết.
10. Xóa quyền thử nghiệm không còn cần và lưu bằng chứng review.

Không kiểm thử quyền bằng cách cố tình xóa resource production hoặc thử ghi state thật. Dùng account/project test, state fixture và resource giả lập phù hợp.

### Kiểm tra negative permission

Ngoài xác nhận thao tác hợp lệ thành công, cần xác nhận các thao tác ngoài phạm vi bị từ chối:

- Provider role dev không được sửa resource production.
- Backend role network không được đọc state application nếu không được cấp.
- Provider role không được xóa lock file backend.
- Backend role không được tạo VPC hoặc gắn IAM policy.
- Workload role không được sửa trust policy của chính nó.

Negative tests giúp phát hiện wildcard hoặc policy kế thừa làm quyền rộng hơn thiết kế.

## 16. CI/CD và approval theo quyền

Một pipeline an toàn tách các giai đoạn có mục đích khác nhau:

```mermaid
flowchart TD
    A[Pull request] --> B[Static checks and mock tests]
    B --> C[Plan identity: provider read scope]
    C --> D[Backend identity: read state and lock]
    D --> E[Save protected plan artifact]
    E --> F[Review plan and approval]
    F --> G[Apply identity: provider mutation scope]
    G --> H[Backend identity: state write and lock]
    H --> I[Audit and post-deployment checks]
```

Các bước có thể dùng cùng runner hoặc các job riêng, nhưng cần đảm bảo:

- Pull request từ fork không nhận production credential.
- OIDC trust chỉ cho workflow/repository/environment được phép.
- Apply production cần protected environment hoặc approval tương đương.
- Provider apply role chỉ được assume sau approval.
- Backend role chỉ truy cập state key tương ứng.
- Concurrency group gắn với state identity để tránh apply đồng thời.
- Plan artifact được bảo vệ và gắn với commit/environment.
- Audit log ghi principal, session, state key và thời điểm thao tác.

Backend locking vẫn cần thiết vì pipeline concurrency không ngăn người dùng chạy Terraform từ máy cá nhân hoặc workflow khác. Ngược lại, backend locking không thay thế concurrency policy của CI khi cần kiểm soát thứ tự release.

## 17. Ví dụ tổng hợp: tách backend role và provider role

Giả sử root module quản lý network production. Backend là S3, provider là AWS. Có hai role:

- `terraform-prod-state`: chỉ đọc/ghi state key của network và lock file tương ứng.
- `terraform-prod-network-provider`: chỉ quản lý VPC, subnet, route table và security group được giao.

Backend configuration:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Provider configuration:

```hcl
provider "aws" {
  region = "ap-southeast-1"

  assume_role {
    role_arn     = "arn:aws:iam::111122223333:role/terraform-prod-network-provider"
    session_name = "terraform-prod-network"
  }
}
```

Backend identity được cấp qua credential chain/backend assume role riêng theo cấu hình S3 backend. Provider identity được assume từ provider block. Hai role có trust policy và IAM policy độc lập.

### Quyền backend

- List đúng bucket prefix của network state.
- Get/Put đúng state object.
- Get/Put/Delete đúng lock file.
- Dùng đúng KMS key để mã hóa/giải mã object nếu bật SSE-KMS.

### Quyền provider

- Đọc VPC, subnet, route table và security group thuộc account/region được giao.
- Tạo/cập nhật/xóa các loại resource thuộc module theo change policy.
- Không đọc/ghi S3 state bucket nếu không có một resource cụ thể cần quyền đó.
- Không quản trị IAM trust policy hoặc KMS key state nếu không thuộc scope.

### Quy trình

1. CI nhận OIDC token.
2. Backend khởi tạo và assume `terraform-prod-state` để đọc state/lock.
3. Provider assume `terraform-prod-network-provider` để refresh và plan.
4. Plan artifact được lưu trong kho bảo vệ.
5. Reviewer kiểm tra plan và approval production.
6. Apply job dùng provider apply identity đã được phê duyệt và backend identity phù hợp để lock/ghi state.
7. Audit log và post-check xác nhận kết quả.

Đây là mô hình khái niệm. Policy thực tế cần dựa trên resource types, API actions, backend options, workspace path và yêu cầu của phiên bản provider/Terraform đang dùng.

## 18. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider assume role thành công nhưng `terraform init` lỗi | Backend dùng credential chain/role riêng chưa được cấu hình. | Kiểm tra backend authentication và trust policy độc lập. |
| `terraform init` thành công nhưng plan bị AccessDenied | Backend role đúng nhưng provider role thiếu API đọc/data source. | Xác định provider alias và action bị từ chối; bổ sung quyền hẹp cần thiết. |
| Plan chạy được nhưng apply bị AccessDenied | Plan identity chỉ có quyền đọc; apply role thiếu action mutate hoặc role mapping sai. | Kiểm tra provider apply identity và policy theo resource. |
| Plan không tạo được lock file | Backend role thiếu quyền ghi lock object hoặc prefix sai. | Cấp quyền Get/Put/Delete trên đúng `.tflock` object. |
| Apply không ghi được state | Backend role thiếu `s3:PutObject` trên state object hoặc KMS permission. | Kiểm tra state object ARN, bucket policy và KMS key policy. |
| Provider role đọc được state bucket | Provider policy kế thừa quyền S3 không cần thiết. | Loại quyền backend khỏi provider role và dùng backend identity riêng. |
| Backend role có thể sửa cloud resource | Role được gắn policy provider hoặc quyền assume role quá rộng. | Tách trust và permission policy; rà soát role chaining. |
| Workspace mới bị AccessDenied | Policy chỉ cho state path của workspace default. | Cấp quyền chính xác cho workspace path được phê duyệt. |
| KMS AccessDenied dù S3 policy đúng | Key policy hoặc KMS grant không cho backend role sử dụng key. | Kiểm tra key policy, principal và các KMS actions cần thiết. |
| CI có thể apply production từ pull request không tin cậy | OIDC trust hoặc environment protection quá rộng. | Giới hạn subject claims, protected branch và approval. |
| Hai job ghi cùng state | Thiếu backend locking hoặc concurrency theo state. | Bật locking, dùng concurrency group và kiểm tra job đang chạy. |

## 19. Quy trình thiết kế và review quyền

1. **Xác định ranh giới:** account/project, environment, root module, state key và resource ownership.
2. **Liệt kê identity:** runner identity, backend role, provider role, provider aliases và apply role.
3. **Tách mục đích:** provider API và backend state/lock phải có policy độc lập.
4. **Liệt kê API:** xác định read, create, update, delete và auxiliary actions của từng resource type.
5. **Giới hạn scope:** account, region, resource ARN, bucket prefix, state key, lock object và KMS key.
6. **Thiết kế trust:** OIDC issuer/audience/subject, protected branch và environment.
7. **Tách quyền theo giai đoạn:** plan/read, apply/mutate và audit khi có lợi ích rõ ràng.
8. **Bảo vệ dữ liệu:** state, plan, backend metadata, logs và credential.
9. **Kiểm thử quyền:** xác nhận positive và negative permissions trong môi trường test.
10. **Kiểm tra concurrency:** backend locking và CI concurrency group theo state.
11. **Audit:** ghi principal, role session, resource scope, state key và change reference.
12. **Rà soát định kỳ:** loại quyền không còn dùng, xoay trust policy và kiểm tra credential lifetime.

## 20. Checklist review

**Provider identity**

- Provider role có được giới hạn theo account/project và region không?
- Quyền đọc/refresh và quyền mutate có được phân biệt không?
- Provider alias có dùng đúng role và được truyền đúng vào child module không?
- Có `iam:PassRole` hoặc quyền phụ trợ nào đang quá rộng không?
- Provider role có bị cấp quyền truy cập state bucket không cần thiết không?

**Backend identity**

- Backend có identity riêng với provider không?
- Role chỉ truy cập bucket/prefix/state key được giao không?
- State object và lock object có policy riêng không?
- Lock file có đủ Get/Put/Delete theo backend đang dùng không?
- KMS key policy chỉ cho phép principal cần thiết không?
- Quyền xóa state/version và sửa bucket policy có được tách không?

**CI/CD và vận hành**

- OIDC trust có giới hạn repository, branch và environment không?
- Pull request không tin cậy có bị ngăn nhận production credential không?
- Apply production có approval và protected identity không?
- Saved plan/state/log có được bảo vệ không?
- Concurrency và backend locking có cùng được bật không?
- Có kiểm thử quyền bị từ chối ngoài phạm vi không?
- Có audit trail và quy trình thu hồi credential không?

## Kết luận

Provider và backend là hai mặt phẳng quyền độc lập trong Terraform. Provider role cần đúng API để đọc và quản lý resource; backend role cần đúng quyền đọc/ghi state, tạo và giải phóng lock, cùng quyền KMS khi mã hóa. Hãy tách identity theo môi trường và nhiệm vụ, dùng OIDC/credential ngắn hạn, giới hạn quyền theo resource và state key, đồng thời bảo vệ plan, state và log. Khi kết hợp IAM least privilege với approval, backend locking, concurrency và audit, nhóm giảm được phạm vi ảnh hưởng của lỗi cấu hình hoặc credential bị lộ mà vẫn giữ quy trình Terraform vận hành rõ ràng.
