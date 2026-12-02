# Sử dụng OIDC hoặc cơ chế danh tính liên kết cho thông tin xác thực ngắn hạn

Terraform trong CI/CD cần xác thực với cloud provider để đọc và quản lý tài nguyên, đồng thời có thể cần xác thực với backend để đọc, ghi và khóa state. Lưu access key hoặc service principal secret dài hạn trong repository và CI variables tạo ra rủi ro bị lộ, khó xoay vòng và khó giới hạn theo từng workflow.

OpenID Connect (OIDC) và các cơ chế workload identity federation cho phép runner chứng minh danh tính của workflow với cloud identity provider. Cloud Security Token Service (STS) hoặc hệ thống tương đương xác minh token rồi cấp credential có thời hạn ngắn cho role/service account được phép. Pipeline có thể dùng credential đó để chạy `terraform init`, `plan` và `apply` mà không cần lưu một cloud secret dài hạn trong repository.

Một cấu hình an toàn cần ràng buộc chính xác issuer, audience, subject, repository, branch hoặc protected environment; giới hạn role theo môi trường và nhiệm vụ; đồng thời bảo vệ plan artifact, state và log. OIDC không tự cấp quyền quản trị: trust policy xác định workflow nào được nhận credential, còn IAM/RBAC policy xác định credential đó được làm gì.

Sau bài học này, người học có thể:

- Giải thích luồng OIDC token exchange và sự khác nhau giữa ID token với cloud access credential.
- Cấu hình trust policy theo issuer, audience và subject claim.
- Sử dụng workload identity federation trong GitHub Actions hoặc nền tảng CI tương đương.
- Thiết kế role riêng cho dev, staging, production và cho từng nhiệm vụ.
- Cấu hình Terraform provider và backend sử dụng credential ngắn hạn.
- Phân biệt quyền OIDC token request với quyền truy cập cloud resource.
- Bảo vệ plan, state, log và workflow khỏi credential leakage.
- Kiểm thử trust condition, thời hạn credential và quyền bị từ chối ngoài phạm vi.
- Xử lý lỗi token, audience, subject, role assumption và backend authentication.

## 1. Vì sao nên dùng thông tin xác thực ngắn hạn?

Credential dài hạn như access key hoặc client secret có thể tồn tại nhiều tháng nếu không có quy trình xoay vòng. Khi được lưu trong CI secret store, credential có thể được nhiều workflow sử dụng; nếu một workflow bị xâm nhập, kẻ tấn công có thêm thời gian để tái sử dụng credential ngoài job ban đầu.

Credential ngắn hạn giảm khoảng thời gian có thể sử dụng một thông tin xác thực bị lộ. Với OIDC federation, runner nhận một token gắn với danh tính workflow đang chạy. Cloud kiểm tra token và chỉ cấp credential trong thời hạn được cấu hình.

Lợi ích chính:

- **Không lưu cloud secret dài hạn:** workflow nhận token từ identity provider của CI.
- **Ràng buộc theo workflow:** trust policy có thể giới hạn repository, branch, environment hoặc workload.
- **Thời hạn ngắn:** credential tự hết hạn sau thời gian của phiên.
- **Phân quyền theo nhiệm vụ:** dev, staging, production và backend có thể dùng role riêng.
- **Audit tốt hơn:** log cloud ghi nhận role session, principal và thời điểm truy cập.
- **Thu hồi qua trust policy:** có thể ngăn workflow nhận phiên mới bằng cách sửa trust condition hoặc tắt role.

OIDC không loại bỏ mọi rủi ro. Nếu workflow được tin cậy có thể chạy mã không an toàn, token vẫn có thể bị sử dụng trong thời gian hiệu lực. Cần bảo vệ branch, pull request workflow, action dependencies và quyền runner.

## 2. OIDC và workload identity federation hoạt động như thế nào?

OIDC là giao thức xác thực dựa trên token. Trong CI/CD, identity provider của nền tảng runner phát hành ID token chứa các claim mô tả workflow hoặc workload. Cloud identity provider xác minh chữ ký và claim, sau đó cho phép đổi token lấy credential tạm thời.

```mermaid
sequenceDiagram
    participant W as CI workflow
    participant I as CI OIDC issuer
    participant C as Cloud STS / federation
    participant R as Cloud role
    participant T as Terraform
    W->>I: Yêu cầu OIDC ID token
    I-->>W: Token có issuer, audience, subject và claims
    W->>C: Gửi token để trao đổi credential
    C->>C: Xác minh chữ ký và trust conditions
    C->>R: Kiểm tra role / service account được phép
    R-->>C: Quyền IAM/RBAC gắn với identity
    C-->>W: Credential ngắn hạn
    W->>T: Chạy init, plan hoặc apply
    T->>C: Gọi API bằng credential tạm thời
```

Luồng có thể khác đôi chút giữa AWS, Azure, Google Cloud và các nền tảng CI, nhưng các khái niệm cốt lõi tương tự: issuer đáng tin, token hợp lệ, audience đúng, subject được phép và quyền cloud được giới hạn.

### ID token không phải cloud access key

ID token chứng minh danh tính của workload với bên nhận token. Nó không tự động chứa quyền tạo VPC hoặc xóa database. Cloud STS xác minh token rồi cấp credential hoặc access token theo role/service account đã được trust.

Không nhầm lẫn:

- **OIDC ID token:** bằng chứng danh tính do CI identity provider phát hành.
- **Federated credential:** cấu hình tin cậy token issuer/subject trong cloud identity platform.
- **Cloud access credential:** token/key tạm thời mà SDK/provider dùng để gọi API sau khi exchange.
- **IAM/RBAC policy:** quyền được gắn với role hoặc service account.

### Các claim quan trọng

| Claim | Ý nghĩa | Cách dùng trong trust policy |
| --- | --- | --- |
| `iss` | Issuer phát hành token. | Chỉ tin đúng OIDC issuer của CI platform. |
| `aud` | Audience, bên nhận token dự kiến. | Chỉ chấp nhận audience được cấu hình cho cloud STS. |
| `sub` | Subject, danh tính workload hoặc workflow. | Giới hạn repository, branch, tag hoặc environment. |
| `exp` | Thời điểm token hết hạn. | Từ chối token đã hết hạn. |
| `iat` | Thời điểm token được phát hành. | Hỗ trợ kiểm tra tính mới của token. |
| Các claim bổ sung | Organization, repository, workflow, ref, environment hoặc project. | Tăng độ chính xác của trust condition nếu nền tảng cung cấp. |

Tên và định dạng claim phụ thuộc identity provider. Hãy đọc token claims được nền tảng thực tế phát hành và cấu hình trust policy theo đúng issuer, audience và subject; không tự đoán chuỗi `sub`.

## 3. Trust policy và permission policy là hai lớp khác nhau

Một role liên kết OIDC cần ít nhất hai quyết định độc lập:

1. **Trust policy:** principal/workload nào được phép assume role hoặc đổi token lấy phiên của role?
2. **Permission policy:** sau khi có role, principal được phép gọi những API nào và trên tài nguyên nào?

Ví dụ, trust policy có thể chỉ cho phép workflow production của một repository assume role. Permission policy của role đó vẫn cần giới hạn vào resource production mà workflow được quản lý.

Nếu trust policy quá rộng, nhiều workflow không mong muốn có thể nhận role. Nếu permission policy quá rộng, workflow hợp lệ vẫn có thể gây tác động ngoài phạm vi. Cả hai đều phải được review.

### Nguyên tắc thiết kế trust

- Khóa issuer vào OIDC provider chính xác.
- Khóa audience vào giá trị cloud STS mong đợi.
- Giới hạn subject theo repository và branch hoặc protected environment.
- Không dùng wildcard cho toàn organization nếu chỉ một repository cần quyền.
- Dùng role riêng cho production và yêu cầu protected environment/approval.
- Xem xét claim về workflow/ref nếu nền tảng cung cấp và có thể ràng buộc.
- Không cho phép pull request từ fork nhận production credential.

### Nguyên tắc thiết kế quyền

- Chỉ cấp quyền API mà module cần.
- Giới hạn resource ARN, project, subscription, account hoặc region khi hỗ trợ.
- Tách quyền read/plan khỏi quyền mutate/apply khi có ích.
- Tách backend state access khỏi provider resource access.
- Giới hạn `PassRole`, service account impersonation và quyền IAM administration.
- Đặt session duration ngắn theo thời gian công việc cần thiết.

## 4. Cấu hình OIDC trong GitHub Actions

GitHub Actions có thể phát hành OIDC ID token cho workflow khi workflow được cấp permission `id-token: write`. Permission này cho phép job yêu cầu token từ GitHub; nó không cấp quyền ghi repository và cũng không tự cấp quyền cloud.

Ví dụ workflow tối giản cho AWS:

```yaml
name: Terraform plan

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  id-token: write

jobs:
  plan:
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS credentials through OIDC
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::111122223333:role/terraform-staging-ci-entry
          aws-region: ap-southeast-1

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3

      - name: Terraform init
        working-directory: infrastructure/staging
        run: terraform init -lockfile=readonly

      - name: Terraform plan
        working-directory: infrastructure/staging
        run: terraform plan -input=false
```

Đây là ví dụ cấu trúc. Workflow thực tế nên ghim action theo commit SHA hoặc chính sách dependency của tổ chức, định nghĩa Terraform version, cấu hình backend và quyền provider theo đúng môi trường. Trust policy của AWS role phải khớp GitHub OIDC issuer, audience và subject thực tế của workflow.

### `id-token: write` không phải quyền cloud

Workflow có thể yêu cầu ID token, nhưng cloud vẫn phải xác minh trust policy. Nếu subject hoặc audience không khớp, cloud STS từ chối exchange. Nếu exchange thành công nhưng permission policy không cho phép thao tác, API resource vẫn trả AccessDenied.

### Bảo vệ pull request

Workflow chạy từ pull request không đáng tin cậy không nên nhận production credential. Với pull request từ fork, không cấp quyền assume production role. Có thể dùng job kiểm tra tĩnh và mock provider cho pull request; chỉ job sau approval trên protected branch/environment mới được nhận credential để plan/apply với cloud.

## 5. Ví dụ trust policy AWS cho GitHub OIDC

AWS cần OIDC identity provider trỏ tới issuer GitHub Actions. Role trust policy kiểm tra audience và subject.

Ví dụ subject gắn với protected environment `production`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/infrastructure:environment:production"
        }
      }
    }
  ]
}
```

Nếu workflow dùng branch subject thay vì environment subject, `sub` sẽ có dạng khác, chẳng hạn `repo:example-org/infrastructure:ref:refs/heads/main`. Không dùng ví dụ này nguyên trạng nếu repository, environment hoặc subject format khác.

### Subject theo branch và environment

Có hai cách ràng buộc thường gặp:

- **Branch:** chỉ cho phép workflow từ branch được chỉ định, ví dụ branch release đã bảo vệ.
- **Environment:** chỉ cho phép job gắn với GitHub Environment được bảo vệ; environment có thể yêu cầu reviewer và giới hạn branch được deploy.

Environment subject giúp kết hợp trust policy với approval gate. Cần bảo vệ cấu hình environment trong repository settings và giới hạn ai được sửa workflow.

### Permission policy của role

Trust policy chỉ cho phép workflow assume role. Role vẫn cần permission policy riêng để đọc hoặc thay đổi tài nguyên. Ví dụ role plan staging có thể chỉ có quyền đọc các resource cần refresh và data source; role apply staging có quyền mutate đúng resource scope.

Không gắn `AdministratorAccess` vào role chỉ vì trust policy đã giới hạn repository. Một repository được tin cậy vẫn có thể bị xâm nhập qua dependency, workflow injection hoặc người có quyền sửa branch.

## 6. Tách identity cho backend và provider khi dùng OIDC

Terraform có hai mặt phẳng xác thực:

- Backend dùng credential để truy cập state và lock.
- Provider dùng credential để gọi cloud API quản lý resource.

Với S3 backend và AWS provider, có thể để một CI identity ban đầu chỉ có quyền `sts:AssumeRole` vào hai role đích riêng. Backend assume role dành cho state; provider assume role dành cho resource.

Ví dụ backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/staging/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true

    assume_role {
      role_arn = "arn:aws:iam::111122223333:role/terraform-staging-state"
    }
  }
}
```

Provider:

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.provider_role_arn
    session_name = "terraform-staging-application"
  }
}
```

CI entry role được cấp từ OIDC cần được phép assume hai role đích. Backend assume role được cấu hình trong backend block; provider assume role được cấu hình trong provider block. Hai policy đích vẫn độc lập.

### Vì sao không chỉ cấu hình provider `assume_role`?

Provider block không cấu hình backend authentication. `terraform init` cần truy cập backend trước khi provider được dùng để refresh hoặc tạo plan. Vì vậy, provider `assume_role` không tự cấp quyền đọc S3 state.

Nếu CI action trực tiếp assume backend role và xuất credential vào environment, provider có thể dùng credential đó theo default chain. Muốn tách role, hãy thiết kế nguồn credential và assume role rõ ràng cho cả hai lớp; tránh vô tình để provider dùng state role với quyền rộng hoặc backend dùng provider role không có quyền state.

### Backend role có quyền gì?

Với S3 native lock file, backend role thường cần quyền đọc/ghi đúng state object và đọc/tạo/xóa đúng `.tflock` object, cùng quyền KMS cần thiết nếu dùng SSE-KMS. Không cấp quyền tạo VPC hoặc sửa IAM chỉ vì role được Terraform sử dụng.

## 7. Dùng OIDC với AWS SDK credential chain

AWS SDK hỗ trợ web identity credentials. Trong một số môi trường runner hoặc workload, SDK có thể lấy token từ file và dùng role ARN để gọi `AssumeRoleWithWebIdentity`. Các biến môi trường thường gặp gồm:

```text
AWS_ROLE_ARN
AWS_WEB_IDENTITY_TOKEN_FILE
AWS_ROLE_SESSION_NAME
```

Nền tảng CI hoặc action xác thực có thể quản lý việc lấy token và đổi credential thay cho việc tự ghi các biến này. Ưu tiên action hoặc cơ chế chính thức của nền tảng, tránh tự viết script xử lý JWT nếu không cần.

Terraform AWS provider và S3 backend dùng AWS SDK credential chain theo cách triển khai của từng phiên bản. Hãy xác minh backend/provider đang nhận identity nào qua log/audit trong môi trường test. Không in token hoặc secret ra log để kiểm tra.

### Không lưu token file như artifact

OIDC token có thời hạn ngắn nhưng vẫn là bearer token trong thời gian hiệu lực. Không upload token file vào artifact, không cache nó và không ghi nội dung token vào debug log. Chỉ truyền token cho thành phần xác thực cần dùng và để credential hết hạn theo TTL.

## 8. Workload identity federation trên Azure

Azure workload identity federation cho phép một identity bên ngoài, chẳng hạn GitHub Actions, được liên kết với Microsoft Entra application hoặc managed identity mà không cần lưu client secret dài hạn.

Quy trình tổng quát:

1. Tạo federated identity credential trên Entra ID.
2. Chọn issuer của GitHub Actions hoặc CI platform.
3. Cấu hình subject khớp repository/branch/environment.
4. Cấu hình audience theo giá trị mà federation endpoint yêu cầu.
5. Cấp Azure RBAC role cho identity trên subscription/resource group/resource scope cần thiết.
6. Workflow nhận OIDC token và thực hiện đăng nhập liên kết.
7. Terraform AzureRM provider sử dụng OIDC để nhận access token.

Ví dụ workflow:

```yaml
permissions:
  contents: read
  id-token: write

steps:
  - uses: actions/checkout@v4

  - name: Azure login with federated identity
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```

Các ID trên là định danh, không phải client secret. Workflow thực tế cần cấu hình đúng federated credential và phiên bản action theo chính sách tổ chức.

### Terraform AzureRM provider

AzureRM provider hỗ trợ OIDC/workload identity theo cấu hình provider và biến môi trường. Một cấu hình khái niệm:

```hcl
provider "azurerm" {
  features {}

  subscription_id = var.subscription_id
  tenant_id       = var.tenant_id
  client_id       = var.client_id
  use_oidc        = true
}
```

Trong CI, identity provider/action cung cấp token theo cơ chế được hỗ trợ. Cần xác nhận biến môi trường hoặc token source phù hợp với phiên bản AzureRM provider đang ghim. Không thêm `client_secret` khi đã dùng federation.

### Azure backend và provider

Nếu dùng Azure Storage backend, backend authentication cũng phải được cấu hình riêng theo cơ chế AzureRM backend hỗ trợ, chẳng hạn OIDC/workload identity. Đăng nhập Azure cho provider không tự động chứng minh backend đã có quyền đọc/ghi container state. Cấp quyền data-plane phù hợp trên storage container cho backend identity và Azure RBAC/resource permissions riêng cho provider identity.

## 9. Workload identity federation trên Google Cloud

Google Cloud Workload Identity Federation cho phép workload bên ngoài nhận quyền truy cập Google Cloud mà không cần service account key JSON dài hạn. CI identity provider được cấu hình trong Workload Identity Pool/Provider; subject và attribute mapping giới hạn workload được phép impersonate service account.

Quy trình tổng quát:

1. Tạo Workload Identity Pool và OIDC Provider.
2. Cấu hình issuer và allowed audience.
3. Map các claim như repository, branch hoặc environment thành attributes.
4. Tạo attribute condition chỉ cho phép workload được phê duyệt.
5. Cho phép federated principal impersonate service account được chỉ định.
6. Cấp IAM roles cho service account trên project/resource cần thiết.
7. CI exchange OIDC token qua STS và dùng credential ngắn hạn.

Ví dụ GitHub Actions với Google auth action:

```yaml
permissions:
  contents: read
  id-token: write

steps:
  - uses: actions/checkout@v4

  - id: auth
    uses: google-github-actions/auth@v2
    with:
      workload_identity_provider: projects/123456789/locations/global/workloadIdentityPools/ci/providers/github
      service_account: terraform-staging@example-project.iam.gserviceaccount.com
```

Đây là ví dụ minh họa. Cần cấu hình attribute condition của provider, quyền impersonation và IAM roles đúng với repository/environment. Không tạo hoặc lưu service account key JSON nếu federation đã đáp ứng nhu cầu.

### Terraform Google provider

Google provider có thể sử dụng Application Default Credentials (ADC) được tạo bởi federation action hoặc external account credential configuration phù hợp. Ví dụ provider không chứa secret:

```hcl
provider "google" {
  project = var.project_id
  region  = var.region
}
```

Credential được cung cấp từ môi trường CI. Hãy xác minh principal trong audit log và đảm bảo service account chỉ có quyền quản lý resource thuộc module.

## 10. Ràng buộc subject theo repository, branch và environment

Trust policy chỉ nên chấp nhận workload có danh tính cụ thể. Nếu một repository có nhiều workflow, không phải workflow nào cũng nên nhận production role.

Các lựa chọn:

- **Repository scope:** giới hạn đúng organization/repository.
- **Branch scope:** chỉ cho branch được bảo vệ hoặc tag release.
- **Environment scope:** yêu cầu workflow gắn với environment đã cấu hình reviewer.
- **Workflow scope:** nếu issuer cung cấp claim workflow, ràng buộc vào workflow file được phép.
- **Ref scope:** giới hạn ref hoặc event phù hợp với release process.

### Tránh wildcard subject

Một trust condition kiểu `repo:example-org/*` có thể cho phép nhiều repository nhận role. Nếu role quản lý production, đây thường là phạm vi quá rộng. Ưu tiên subject cụ thể và attribute condition tương ứng.

### Bảo vệ workflow file

OIDC trust policy có thể chính xác nhưng workflow file vẫn có thể bị sửa bởi người không được phép. Bảo vệ:

- Branch protection và required review.
- CODEOWNERS cho workflow và Terraform root module.
- Protected environments và required reviewers.
- Action pinning theo commit SHA.
- Không chạy untrusted code trước bước cấp credential.
- Hạn chế quyền token mặc định của workflow.

## 11. Phân tách quyền plan và apply

Một quy trình CI/CD có thể dùng identity khác nhau cho plan và apply:

| Giai đoạn | Identity | Quyền đề xuất |
| --- | --- | --- |
| Static checks / mock tests | Không cần cloud identity | Không cấp quyền cloud. |
| Plan pull request | Plan role | Đọc resource cần refresh/data source; backend đọc state và lock. |
| Apply sau approval | Apply role | Quyền mutate đúng resource scope; backend ghi state và lock. |
| Audit/drift read | Read-only role | Đọc resource và state theo phạm vi kiểm tra. |

Plan role vẫn có thể cần các API read rộng hơn dự kiến do provider refresh. Một số API `List`/`Describe` không hỗ trợ resource-level scope. Hãy kiểm tra policy thực tế trong account test.

### Saved plan và apply identity

Saved plan gắn với cấu hình, state và ngữ cảnh đã tạo ra nó. Khi apply, Terraform vẫn cần credential hợp lệ để gọi provider và backend. Có thể dùng identity apply mạnh hơn identity plan, nhưng phải:

- Gắn plan artifact với commit, environment, root module và state identity.
- Bảo vệ artifact vì nó có thể chứa dữ liệu nhạy cảm.
- Chỉ apply sau approval và từ workflow đáng tin.
- Không sửa cấu hình hoặc input sau khi plan được tạo.
- Tạo plan mới nếu state hoặc giả định môi trường thay đổi.
- Đảm bảo apply role chỉ có quyền cần thiết cho các hành động đã review.

Không coi việc người dùng approve một artifact là bằng chứng credential an toàn; trust policy và permission policy vẫn phải giới hạn.

## 12. Quản lý thời hạn credential và phiên làm việc

Credential ngắn hạn cần đủ dài cho công việc nhưng không nên tồn tại lâu hơn cần thiết. Một Terraform apply lớn có thể mất nhiều thời gian; nếu session hết hạn giữa chừng, provider hoặc backend có thể không thực hiện được API tiếp theo.

Thiết kế thời hạn cần cân nhắc:

- Thời lượng plan/apply thường gặp.
- Thời gian chờ approval giữa plan và apply.
- Session duration tối đa của role/service account.
- Khả năng SDK tự refresh credential từ OIDC source.
- Cách backend giữ và làm mới credential trong quá trình chạy.
- Quy trình xử lý khi token hết hạn giữa một thao tác.

Không kéo dài credential vô hạn để tránh lỗi hết hạn. Nếu workflow cần thời gian dài, dùng cơ chế refresh được hỗ trợ hoặc chia công việc thành các bước có ranh giới rõ ràng.

### Không lưu credential để dùng lại ở job sau

Credential tạm thời không nên được serialize vào artifact hoặc cache. Job apply nên nhận token mới theo trust policy tại thời điểm chạy. Nếu plan artifact cần được giữ chờ approval, chỉ giữ plan đã bảo vệ, không giữ OIDC token hoặc cloud credential.

## 13. Bảo vệ state, plan và log trong pipeline

OIDC giảm nhu cầu lưu cloud secret dài hạn nhưng không làm state và plan trở nên công khai.

State có thể chứa:

- Secret value được provider/resource lưu lại.
- Database endpoint, internal hostname và resource metadata.
- IAM role ARN, policy document và cấu hình network.
- Giá trị biến hoặc output nhạy cảm.

Saved plan và JSON plan cũng có thể chứa giá trị nhạy cảm. Vì vậy:

- Dùng backend remote có encryption, versioning và locking.
- Giới hạn quyền đọc state theo key và môi trường.
- Lưu plan artifact trong kho riêng tư, có retention.
- Không upload raw state hoặc plan JSON vào pull request công khai.
- Không in OIDC JWT, cloud token hoặc environment variables chứa credential.
- Hạn chế `TF_LOG=TRACE` trong CI; nếu cần debug, làm trong môi trường kiểm soát và làm sạch log.
- Dùng secret manager cho secret runtime và tránh truyền secret qua output nếu không cần.
- Xóa file credential tạm theo quy trình runner sau khi job kết thúc.

## 14. CI workflow theo môi trường

Dev, staging và production nên có trust condition, role và approval riêng. Ví dụ:

| Môi trường | Subject/trust | Provider role | Approval |
| --- | --- | --- | --- |
| Dev | Repository + branch development | Dev provider role | Có thể tự động trong phạm vi giới hạn. |
| Staging | Repository + protected staging environment | Staging provider role | Review hoặc gate theo release. |
| Production | Repository + protected production environment | Production apply role | Required reviewers và protected deployment. |

Không chỉ dựa vào tên biến `environment=production` trong Terraform để xác định quyền. Trust policy phải ràng buộc identity của workflow và cloud role.

### Một pipeline tham khảo

```mermaid
flowchart TD
    A[Pull request] --> B[fmt, validate, mock tests]
    B --> C[Plan with staging identity]
    C --> D[Protected plan artifact]
    D --> E[Review and approval]
    E --> F[Fresh OIDC token]
    F --> G[Assume apply role]
    G --> H[Apply reviewed plan]
    H --> I[Post-deployment checks]
    I --> J[Audit record]
```

Workflow production nên có protected environment. Khi job được approve, runner nhận OIDC token mới theo environment subject, rồi assume production role. Không chuyển credential từ job plan sang job apply qua artifact.

## 15. Xử lý fork, reusable workflow và self-hosted runner

### Pull request từ fork

Không cấp production OIDC role cho workflow chạy mã từ fork. Chạy static checks và mock tests mà không cần cloud identity. Nếu cần plan integration, dùng environment test và dữ liệu không nhạy cảm với quyền rất giới hạn.

### Reusable workflow

Nếu dùng reusable workflow, subject/claim có thể phản ánh repository caller, workflow được gọi hoặc các claim bổ sung tùy nền tảng. Cần kiểm tra token claims thực tế để trust policy không vô tình tin mọi caller có thể gọi workflow dùng chung.

Reusable workflow nên:

- Được ghim version hoặc commit cụ thể.
- Có interface input rõ ràng.
- Không nhận secret hoặc token tùy ý rồi ghi log.
- Giới hạn repository caller bằng policy.
- Dùng environment/approval tương ứng với thao tác.

### Self-hosted runner

Self-hosted runner có thể tồn tại lâu hơn một job và giữ file, process hoặc credential còn sót. Cần dùng ephemeral runner hoặc cleanup mạnh, cô lập job, hạn chế quyền máy chủ và không cho workload không tin cậy chạy trên runner có thể nhận production identity.

OIDC token vẫn có thể bị lấy nếu process khác trên cùng runner truy cập được endpoint/token request context. Cô lập runner là một phần của mô hình bảo vệ identity.

## 16. Kiểm tra và audit federation

Một lần xác thực thành công chưa đủ chứng minh trust policy đúng. Cần kiểm tra cả positive và negative cases.

### Positive checks

- Workflow đúng repository/branch/environment nhận được token.
- Audience khớp cloud STS.
- Role assumption thành công.
- Provider đọc được resource cần thiết.
- Backend đọc state và quản lý lock đúng key.
- Apply role thực hiện được thao tác đã được phê duyệt.

### Negative checks

- Repository khác không assume được role.
- Branch không được bảo vệ không nhận production role.
- Workflow không gắn protected environment bị từ chối.
- Audience sai không được exchange.
- Token hết hạn hoặc chữ ký sai bị từ chối.
- Role không đọc được state key ngoài phạm vi.
- Provider role không có quyền quản trị backend.
- Plan role không có quyền mutate nếu policy thiết kế yêu cầu read-only.

### Audit cần lưu

- Repository, workflow, ref và environment đã được xác thực.
- OIDC issuer/audience/subject hoặc principal attributes.
- Role/service account được assume.
- Session name, session duration và thời điểm.
- API/resource được truy cập.
- State key/backend operation nếu log có hỗ trợ.
- Commit SHA, pull request/change request và plan artifact reference.
- Người approve và người thực hiện apply.

Không ghi nội dung ID token hoặc cloud access token vào audit record. Lưu claims cần thiết đã được làm sạch hoặc principal/session identifiers.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| CI không lấy được OIDC token | Thiếu `id-token: write` hoặc job không hỗ trợ OIDC. | Kiểm tra workflow permissions và CI platform configuration. |
| STS từ chối token | Issuer, audience, subject hoặc chữ ký không khớp. | Đối chiếu token claims với trust policy và provider registration. |
| Role assumption thành công nhưng Terraform bị AccessDenied | Permission policy của role thiếu quyền provider/backend. | Xác định principal và API bị từ chối; cấp quyền hẹp đúng scope. |
| `terraform init` lỗi dù provider login thành công | Backend authentication độc lập và chưa được cấu hình. | Cấu hình backend OIDC/role riêng và kiểm tra quyền state/lock. |
| Plan thành công nhưng apply hết hạn credential | Session TTL quá ngắn hoặc không refresh được. | Dùng token/credential refresh được hỗ trợ và đặt duration phù hợp. |
| Workflow từ fork nhận được role | Trust subject hoặc workflow permissions quá rộng. | Thu hẹp subject, bảo vệ environment và không cấp credential cho fork. |
| Production role bị assume từ branch tùy ý | Trust policy chỉ giới hạn repository mà không giới hạn ref/environment. | Ràng buộc branch hoặc protected environment cụ thể. |
| Reusable workflow có thể được caller không tin cậy dùng | Trust condition không ràng buộc caller claims. | Kiểm tra claims và giới hạn repository caller. |
| Plan artifact bị lộ | Artifact lưu ở nơi công khai hoặc retention/quyền quá rộng. | Chuyển sang artifact store riêng tư và giới hạn quyền đọc. |
| Provider dùng nhầm role backend | Credential chain và assume role không được tách rõ. | Xác minh role session cho từng lớp và cấu hình provider/backend độc lập. |
| Self-hosted runner giữ credential cũ | Runner không được làm sạch hoặc tái sử dụng giữa workload. | Dùng ephemeral runner, cleanup và cô lập job. |

## 18. Quy trình triển khai OIDC cho một Terraform root module

1. **Xác định scope:** root module, environment, backend key và resource ownership.
2. **Chọn issuer:** GitHub Actions, Azure DevOps hoặc CI identity provider được tổ chức hỗ trợ.
3. **Kiểm tra claims:** xác định `iss`, `aud`, `sub` và claims bổ sung thực tế.
4. **Đăng ký federation:** tạo OIDC provider/federated credential/workload identity provider ở cloud.
5. **Viết trust policy:** chỉ cho phép repository, branch, workflow hoặc protected environment được phê duyệt.
6. **Tạo role/service account:** phân biệt provider, backend, plan và apply nếu cần.
7. **Gắn permission policy:** giới hạn API, resource, account/project, state key, lock file và KMS.
8. **Cấu hình CI permissions:** chỉ cấp quyền yêu cầu OIDC token cho job cần thiết.
9. **Cấu hình Terraform:** provider và backend dùng đúng credential source/role.
10. **Kiểm thử plan:** xác nhận role đọc được resource và backend truy cập state đúng scope.
11. **Kiểm thử negative:** xác nhận branch/repository/state/resource ngoài phạm vi bị từ chối.
12. **Bảo vệ apply:** dùng protected environment, approval và credential mới cho apply.
13. **Bảo vệ artifact:** giới hạn plan/state/log và không lưu token.
14. **Audit:** ghi nhận principal, session, commit, plan và kết quả.
15. **Rà soát định kỳ:** kiểm tra trust condition, action pinning, role permissions và credential TTL.

## 19. Checklist review

**Identity và trust**

- OIDC issuer có đúng nền tảng CI không?
- Audience có đúng cloud STS mong đợi không?
- Subject có giới hạn repository và branch/environment không?
- Workflow từ fork hoặc repository khác có bị từ chối không?
- Reusable workflow và self-hosted runner có được bảo vệ không?

**Credential**

- Credential có thời hạn ngắn và refresh theo cơ chế được hỗ trợ không?
- Có lưu OIDC token/cloud token trong artifact, cache hoặc log không?
- CI có còn cần long-lived client secret/access key không?
- Session duration có phù hợp thời gian plan/apply không?

**Terraform**

- Backend và provider có dùng đúng identity riêng không?
- Backend role có quyền state/lock/KMS đúng key không?
- Provider role có quyền API tối thiểu không?
- Plan và apply identity có được kiểm soát theo approval không?
- Saved plan có gắn commit, environment và state identity không?

**Vận hành**

- Có positive và negative trust tests không?
- Có audit principal/session và change reference không?
- Có protected branch, environment và action pinning không?
- Có cleanup runner và credential tạm không?
- Có quy trình thu hồi trust và xử lý incident không?

## Kết luận

OIDC và workload identity federation cho phép Terraform trong CI/CD nhận credential cloud ngắn hạn dựa trên danh tính workflow, thay vì lưu access key hoặc client secret dài hạn. Trust policy phải giới hạn issuer, audience, subject và môi trường; permission policy phải giới hạn hành động trên resource và state. Provider và backend cần được xác thực đúng phạm vi, còn plan/apply phải gắn với workflow đáng tin, approval và artifact được bảo vệ. Khi kiểm thử cả quyền được phép lẫn quyền bị từ chối, ghi audit và cô lập runner, nhóm có thể triển khai Terraform tự động với credential ngắn hạn và blast radius được kiểm soát.
