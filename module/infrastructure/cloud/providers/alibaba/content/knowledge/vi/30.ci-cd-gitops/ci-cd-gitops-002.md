# Cấp quyền cho pipeline bằng danh tính tạm thời

## 1. Vì sao pipeline không nên giữ AccessKey dài hạn?

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học thực hành triển khai và vận hành ứng dụng trên Alibaba Cloud: từ tài khoản, RAM, VPC, ECS, OSS, RDS, container, serverless, giám sát đến kiểm soát chi phí. Ở chương **CI/CD và GitOps**, hệ thống build/deploy tự động thường cần quyền **đẩy image lên Container Registry (ACR)**, **cập nhật ứng dụng trên Container Service for Kubernetes (ACK)** hoặc **đọc/ghi các artifact trong OSS**. Câu hỏi chính là: *làm sao cấp đủ quyền cho một lần chạy pipeline mà không phải lưu khóa truy cập vĩnh viễn?*

Ví dụ: nhóm phát triển `orders-api` bằng Spring Boot, chạy trên ACK. Mỗi lần merge vào nhánh phát hành, workflow trên GitHub Actions cần build image, push tới ACR và cập nhật manifest GitOps. Một phương án cũ là tạo RAM user có `AliyunContainerRegistryFullAccess`, đưa `AccessKeyId` và `AccessKeySecret` vào CI secrets. Khóa có thể tồn tại nhiều năm; nếu một job chạy script độc hại hoặc logs tiết lộ secret, kẻ tấn công có thể sử dụng khóa **ngoài khoảng thời gian workflow**, có thể ngoài cả repository.

Phương án an toàn hơn là **danh tính tạm thời (temporary identity)**:

1. Pipeline chứng minh nó đến từ repository/nhánh/environment được tin cậy thông qua **OpenID Connect (OIDC)**, hoặc chạy trên hạ tầng Alibaba Cloud đã gắn **RAM role**.
2. **Alibaba Cloud Security Token Service (STS)** xác minh quyền giả định role rồi cấp `AccessKeyId`, `AccessKeySecret` và `SecurityToken` **có hạn sử dụng**.
3. Pipeline dùng bộ credentials tạm để gọi API cần thiết; chỉ được làm những việc mà **RAM policy** của role cho phép.
4. Khi job kết thúc, credentials hết hạn theo phiên; không cần lưu một AccessKey dài hạn trong repository/secret store.

Mục tiêu bài học:

- Phân biệt RAM user, RAM role, **trust policy**, **permission policy**, OIDC token và STS credentials.
- Thiết kế quyền theo **job, môi trường và tài nguyên** với principle of least privilege.
- Thiết lập OIDC federation giữa một CI provider và Alibaba Cloud RAM, đặc biệt với **GitHub Actions**.
- Giải thích `iss`/`aud`/`sub`, cách tránh tin cậy mọi branch, fork hoặc workflow không được phê duyệt.
- Dùng `aliyun/configure-aliyun-credentials-action` và Alibaba Cloud CLI xác minh role tạm thời.
- Phân chia trách nhiệm giữa CI build/push, CD deploy và **GitOps reconciliation** trên ACK One.
- Quản lý TTL, credential exposure, audit/ActionTrail, emergency revocation và sự cố STS.
- Tự kiểm chứng access denial, thử nghiệm phân quyền staging/production và thiết lập runbook.

Ví dụ dùng Alibaba Cloud RAM/STS, ACR Enterprise Edition, ACK/ACK One và GitHub Actions. Với GitLab/Jenkins/CI khác, **nguyên lý giữ nguyên** nhưng claim, runner, OIDC issuer và credential plugin khác; không sao chép mẫu GitHub vào nhà cung cấp CI khác.

## 2. Threat model: pipeline là một principal có quyền cao

Một pipeline có thể xử lý source code chưa được kiểm duyệt, dependencies từ Internet, container build steps, shell scripts, tokens của Git hosting và cloud credentials. Một bước `npm install`/`mvn package`, Dockerfile `RUN` hay third-party action có thể thực thi mã tùy ý trong runner.

| Rủi ro | Hậu quả | Biện pháp chính |
| --- | --- | --- |
| AccessKey cố định bị lộ trong logs/CI variables | Kẻ tấn công tái sử dụng sau khi job kết thúc | OIDC/STS short-lived, không cấp permanent AK cho pipeline. |
| Workflow từ fork/PR không tin cậy được cấp role production | Chiếm quyền push image hoặc triển khai mã độc | Không cấp `id-token: write` cho untrusted jobs; giới hạn `oidc:sub` và GitHub environment protection. |
| Trust policy quá rộng (`sub=*`, chỉ kiểm tra issuer) | Bất kỳ repo/workflow thuộc IdP có thể nhận role | Match chính xác issuer, audience, subject; tách role theo environment. |
| Role có `AdministratorAccess`/`cr:*` mọi repo | Lỗi một pipeline thành quyền phá hủy tài nguyên | Chỉ cấp verbs/resources tối thiểu; tách build, push, deploy. |
| STS token có TTL quá dài | Cửa sổ lạm dụng khi token rò rỉ | TTL ngắn đủ job, bảo vệ logs, mask và xóa cấu hình credentials khi xong. |
| Build job có thể sửa approval/trust policy | Bỏ qua kiểm soát phát hành | Phân tách IAM admin, CI, CD; dùng protected branches/environments. |
| Kubeconfig cố định được commit vào CI | Truy cập cluster còn hiệu lực ngoài thời gian job | Dùng danh tính tạm/short-lived kubeconfig, thu hồi khi không sử dụng. |
| Third-party action hoặc artifact không kiểm soát | Supply-chain compromise và exfiltrate credentials | Pin action bằng commit SHA, scan code, protected dependencies, hạn chế egress. |
| GitOps controller được cấp cluster-admin không cần thiết | Một repo sai có thể đổi toàn bộ cluster | Repo/project/RBAC theo namespace, bảo vệ deployment repo và controller. |

**Credentials ngắn hạn không có nghĩa “không thể lộ”.** STS vẫn gồm AccessKey ID, AccessKey Secret và SecurityToken có thể bị đánh cắp trong khoảng hiệu lực. OIDC giảm thời gian sử dụng và bỏ bí mật dài hạn, nhưng trust configuration, quyền role, tính toàn vẹn workflow và sự bảo vệ runner vẫn là các lớp quan trọng.

## 3. Cấu trúc quyền Alibaba Cloud: danh tính, trust và permissions

### 3.1. RAM role không chứa AccessKey vĩnh viễn

**RAM user** có thể có AccessKey dài hạn. **RAM role** không tự sở hữu khóa dài hạn: trusted principal phải **assume role** để nhận credentials tạm do STS cấp.

| Khái niệm | Vai trò | Câu hỏi phải trả lời |
| --- | --- | --- |
| **OIDC Identity Provider (IdP)** | Nguồn phát hành JWT đáng tin cậy | Token do GitHub/CI issuer thật phát hành hay không? |
| **Trust policy** của RAM role | Chọn ai được assume role và theo điều kiện nào | Repository, environment, audience nào được tin cậy? |
| **Permission policy** gắn trên role | Chọn vai trò có thể gọi API nào trên resource nào | Chỉ push repo ACR cụ thể hay được xóa cả ACK cluster? |
| **STS session policy** (tùy chọn) | Thu hẹp quyền trong một phiên | Job phát hành cụ thể chỉ cần subset quyền nào? |
| **STS credentials** | Cặp khóa tạm và security token hết hạn | Credentials còn hiệu lực bao lâu, thuộc role/session nào? |
| **Kubernetes RBAC** | Kiểm soát thao tác trong cluster ACK | Pipeline có được `patch deployments` trong namespace `orders`? |

**Trust policy** và **permission policy** là **hai tài liệu khác nhau**. Một role có thể tin cậy đúng GitHub repo nhưng vẫn bị cấp quyền quá rộng. Ngược lại, role chỉ cho phép push đúng ACR repository nhưng nếu trust policy chấp nhận mọi GitHub repo, attacker có thể dùng chính quyền push hẹp đó để thay image của bạn.

### 3.2. AssumeRole và AssumeRoleWithOIDC

| Cơ chế | Principal chứng minh danh tính bằng gì? | Khi thích hợp |
| --- | --- | --- |
| `AssumeRole` | Một RAM user/role đã có credentials và được trust policy cho phép | Self-hosted runner trên ECS, delegated role, cross-account từ một principal Alibaba Cloud hợp lệ. |
| `AssumeRoleWithOIDC` | JWT do external OIDC IdP phát hành | GitHub Actions/GitLab CI/OIDC-capable workload không có AccessKey Alibaba Cloud. |
| **ECS instance RAM role** | Instance metadata/credential provider của ECS cấp STS tạm | Runner self-hosted trên ECS có identity riêng được gắn sẵn. |
| **ACK RRSA/OIDC** | ServiceAccount projected OIDC token để assume RAM role | Runner/automation chạy trong Pod ACK với service account tách biệt. |

Lệnh **`AssumeRoleWithOIDC` không yêu cầu ký request bằng AccessKey**: danh tính được chứng minh bằng JWT của IdP, role ARN, provider ARN và trust conditions. RAM/STS sẽ trả bộ credentials tạm khi tất cả điều kiện hợp lệ. Với `AssumeRole` thông thường, principal gọi phải có quyền `sts:AssumeRole` theo policy và được role trust.

Theo tài liệu API STS hiện hành, thời lượng `DurationSeconds` mặc định **3600 giây**, thấp nhất **900 giây**, cao nhất theo `MaxSessionDuration` của role; ví dụ `1800` phù hợp job ngắn. Session policy chỉ **giảm**, không tăng quyền của role: quyền hiệu lực là giao của role policies và session policy. Một token STS mới không tự vô hiệu token cũ; các token cùng role có thể cùng tồn tại tới khi hết hạn.

## 4. Luồng OIDC từ GitHub Actions tới Alibaba Cloud

```mermaid
sequenceDiagram
    participant GH as GitHub Actions trusted job
    participant IDP as GitHub OIDC provider
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role / policies
    participant ACR as Container Registry
    GH->>IDP: Request OIDC JWT with audience
    IDP-->>GH: Signed short-lived JWT (iss/aud/sub)
    GH->>STS: AssumeRoleWithOIDC (JWT, provider ARN, role ARN, session)
    STS->>RAM: Validate IdP, trust policy, conditions
    RAM-->>STS: Trusted + role permissions
    STS-->>GH: STS AccessKeyId/Secret/SecurityToken + expiry
    GH->>ACR: API GetAuthorizationToken using STS
    ACR-->>GH: Temporary registry username/password
    GH->>ACR: Docker push according to role permissions
    Note over GH,ACR: Logs must never expose JWT/STS/registry password
```

Một GitHub Actions job xin ID token bằng quyền `permissions: id-token: write`. Điều này cho phép job **nhận JWT từ GitHub OIDC provider**, **không** mặc nhiên cấp quyền ghi tài nguyên trên Alibaba Cloud. Phía Alibaba Cloud quyết định có chấp nhận JWT cho RAM role hay không; role permission policy quyết định phạm vi sau khi assume.

Claims quan trọng:

| Claim | Giá trị minh họa | Cách sử dụng |
| --- | --- | --- |
| `iss` | `https://token.actions.githubusercontent.com` | Phải bằng issuer URL trong OIDC IdP và `oidc:iss` trust policy. |
| `aud` | `sts.aliyuncs.com` | Phải khớp audience mà action yêu cầu và client ID trong IdP/`oidc:aud`. |
| `sub` | `repo:example-org/orders-api:environment:production` | Match đúng workload context được cho phép; định dạng phụ thuộc GitHub repository và job environment. |
| `iat`, `exp` | Mốc phát hành/hết hạn JWT | STS chỉ chấp nhận token hợp lệ về thời gian. |
| `repository`, `ref`, `environment` | GitHub metadata theo job | Có ích cho audit và policy; Alibaba Cloud trust conditions hỗ trợ khóa `oidc:iss`, `oidc:aud`, `oidc:sub`. |

### 4.1. Chi tiết quan trọng năm 2026: GitHub `sub` có thể có ID bất biến

Theo [GitHub OIDC reference](https://docs.github.com/en/actions/reference/security/oidc), repository **tạo từ ngày 15/07/2026** có dạng subject mặc định **chứa owner ID và repository ID**; repo cũ giữ format cũ trừ khi bật thay đổi, và repository được đổi tên/chuyển chủ có thể chuyển format. Do đó **không giả định mọi GitHub repo đều dùng `repo:owner/name:...`**.

| Ngữ cảnh | Ví dụ subject cũ | Ví dụ dạng mới có ID |
| --- | --- | --- |
| Push branch `main` | `repo:example-org/orders-api:ref:refs/heads/main` | `repo:example-org@123456/orders-api@789012:ref:refs/heads/main` |
| Job dùng environment `production` | `repo:example-org/orders-api:environment:production` | `repo:example-org@123456/orders-api@789012:environment:production` |
| Job từ pull request | `repo:example-org/orders-api:pull_request` | Tương tự nhưng có phần owner/repo ID trong namespace. |

Các ID trong bảng là **ví dụ**, không phải ID của tổ chức thật. Trước khi chốt trust policy, xác minh cấu hình OIDC subject thực tế của repo trong GitHub; nếu phải kiểm tra token trong job test, **chỉ giải mã claims đã được phép xem, không lưu/print raw JWT**. Nên dùng **`StringEquals` với một `sub` chính xác** (và issuer/audience), tránh wildcard mở cho cả organization. Khi một job sử dụng environment, giá trị `sub` thường dựa trên environment thay vì branch; khi đó phải dùng **GitHub environment protection/branch restrictions/required reviewers** để ngăn branch không tin cậy chiếm quyền production.

## 5. Cấu hình OIDC Identity Provider và trust policy trong RAM

### 5.1. Tạo IdP

Một RAM administrator thực hiện trong **RAM console → Integrations → SSO → Role-based SSO → OIDC → Create IdP**, hoặc API tương ứng:

1. **Issuer URL:** `https://token.actions.githubusercontent.com`.
2. **Client ID/audience:** `sts.aliyuncs.com` nếu GitHub action được cấu hình yêu cầu audience này. Một organization có thể chọn audience khác như `github-actions`, nhưng **IdP + trust policy + action input** phải thống nhất.
3. **Fingerprint/CA thumbprint:** lấy và kiểm tra theo cơ chế console RAM; theo dõi khi issuer cập nhật certificates.
4. Ghi lại **OIDC provider ARN** từ console, ví dụ `acs:ram::1234567890123456:oidc-provider/github-ci`.

Chỉ người quản trị được phép tạo/chỉnh sửa trust provider; pipeline thông thường **không** cần quyền tạo OIDC IdP hoặc thay trust policies.

### 5.2. Tạo role có trusted entity là IdP

Trong RAM → Roles, tạo một role dành riêng cho production push, ví dụ `orders-acr-push-prod`, chọn **OIDC identity provider** làm trusted entity. Sau đó cấu hình trust policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "acs:ram::1234567890123456:oidc-provider/github-ci"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "oidc:iss": "https://token.actions.githubusercontent.com",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "repo:example-org/orders-api:environment:production"
        }
      }
    }
  ]
}
```

**Đây là mẫu cho repository dùng `sub` cũ**. Với repository mới có immutable IDs, thay `oidc:sub` bằng giá trị thực như `repo:example-org@123456/orders-api@789012:environment:production`. Thay account ID, IdP name, repo/environment bằng giá trị thật đã xác minh, không sao chép placeholder. Alibaba Cloud dùng `Action: "sts:AssumeRole"` cho OIDC trust policy theo tài liệu tạo RAM role cho IdP, trong khi **API được gọi bên ngoài là `AssumeRoleWithOIDC`**.

**Không** cấu hình chỉ có `oidc:iss` và `oidc:aud` mà bỏ `oidc:sub`: bất kỳ GitHub repo/job nào có thể xin JWT với cùng audience sẽ có cơ hội thử assume role. Không dùng `StringLike: {"oidc:sub":"repo:example-org/*"}` cho role production khi không có yêu cầu và kiểm soát bổ sung thật sự.

### 5.3. Trust role production không thay thế bảo vệ GitHub environment

Trong GitHub repository settings:

- Tạo **environment `production`**, đặt required reviewers, hạn chế branch/tag được deploy, bật các protection rules mà gói GitHub hỗ trợ.
- Dùng **protected main** và review bắt buộc để không thể sửa workflow rồi chạy mã độc.
- Job deploy chạy với `environment: production`; phần OIDC `sub` phải tương ứng chính xác.
- Chỉ **job cần cloud role** có `id-token: write`, không cấp cả workflow untrusted PR quyền này.
- Chặn workflow từ fork/PR hoặc `pull_request_target` execute code không tin cậy với quyền cloud; tách build/test PR với release/publish.
- Pin third-party actions theo **full commit SHA** đã thẩm định trong production; tag `@v1` chỉ nên dùng để minh họa, có thể thay đổi khi upstream tag được cập nhật.

**Giới hạn cần nhớ:** nếu subject khớp environment, nhánh `main` không nhất thiết được mã hóa trong `sub` mặc định. Chính sách môi trường, branch protection và workflow trigger là lớp bắt buộc. Khi cần chính sách chặt hơn, cân nhắc custom OIDC subject claims theo GitHub và khả năng `oidc:sub` matching của RAM.

## 6. Gắn permission policy tối thiểu theo nhiệm vụ

### 6.1. Quyền ACR push không cần quản trị registry

Với ACR, **`cr:GetAuthorizationToken`** cấp thông tin login tạm cho registry, còn **`cr:PushRepository`** cho phép đẩy image vào repository. Theo tài liệu API `GetAuthorizationToken` của ACR Enterprise Edition, action này có `Resource: "*"`; push repository có thể được giới hạn theo repository ARN dựa trên edition/region.

Ví dụ **minh họa để quản trị viên chuyển thành policy chính thức**:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["cr:GetAuthorizationToken"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": ["cr:PushRepository"],
      "Resource": [
        "<REPOSITORY_ARN_MATCHING_YOUR_ACR_EDITION_AND_REGION>"
      ]
    }
  ]
}
```

Thay ARN placeholder bằng tài nguyên thực từ [ACR repository access control](https://www.alibabacloud.com/help/en/acr/user-guide/repository-access-control) và công cụ kiểm tra policy. Với ACR Enterprise Edition có thể cần quyền đọc metadata hoặc thao tác khác cho flow của bạn; **tăng từng action theo lỗi thực sự và API docs**, không gán `AliyunContainerRegistryFullAccess` chỉ để sửa một lỗi push. Nếu pipeline cũng cần **pull** image private làm base, cấp `cr:PullRepository` đúng repository nguồn (hoặc dùng mirror/credentials riêng).

Đối với ACR Enterprise Edition, `GetAuthorizationToken` trả `TempUsername` và `AuthorizationToken`, token registry thường có thời hạn mặc định khoảng **1 giờ**; nếu API được gọi bằng STS, hiệu lực không dài hơn STS được dùng. Bộ registry username/password **không đồng nhất** với STS AccessKey; không dùng trực tiếp `ALIBABA_CLOUD_ACCESS_KEY_SECRET` làm password Docker.

### 6.2. Vai trò tách theo môi trường và giai đoạn

| Role | Principal được trust | Quyền tối thiểu điển hình | Không nên có |
| --- | --- | --- | --- |
| `ci-read-pr` | Workflow từ PR không tin cậy; thường **không cấp cloud role** | Build/test public deps với token Git chỉ đọc | `cr:PushRepository`, ACK deploy, KMS secret admin. |
| `ci-acr-push-staging` | Protected staging workflow | Push repo staging, đọc registry metadata cần thiết | Production deploy, delete registry instance. |
| `ci-acr-push-prod` | Environment production có approval | Push đúng repo production hoặc promote digest được duyệt | Cấp/quản trị RAM policies, cluster-admin. |
| `cd-ack-deploy-prod` | Protected deploy workflow hoặc CD controller phù hợp | ACK cluster access + namespace-level RBAC để update Deployment | Sửa Node/CRD/cluster roles, đọc mọi Kubernetes Secrets. |
| `ci-oss-artifact` | Build job riêng | `oss:PutObject` đúng artifact prefix/bucket | `oss:*` trên mọi bucket hoặc quyền xóa production data. |

Một STS role có **permission policy trên tài nguyên cloud**, một phiên nếu có **session policy** thì chỉ hẹp hơn. Tách role cho staging và production giúp tránh một workflow bị lợi dụng để vượt qua kiểm soát phát hành. Pipeline không cần quyền `ram:CreateRole`, `ram:AttachPolicyToRole` hoặc `ram:UpdateAssumeRolePolicy`.

### 6.3. ACK yêu cầu đồng thời RAM và Kubernetes RBAC

Trong ACK, quyền deploy không chỉ là gán `AliyunCSFullAccess`. Cần phân biệt:

1. **RAM cloud permissions:** vai trò có thể truy cập ACK API/kubeconfig, truy vấn cluster theo phạm vi được cấp.
2. **Kubernetes RBAC:** user/role được làm gì trong cluster, namespace nào, với resources/verbs nào.

Một deployer thường chỉ cần `get/list/watch/patch/update` **Deployments** trong namespace `orders`, xem Pods/events và có thể cập nhật ConfigMaps tùy quy trình. Không được mặc định cấp `cluster-admin` hoặc quyền đọc mọi Kubernetes Secrets. **ACK console có mô hình quản lý custom ClusterRoles/RBAC theo RAM identities**; nếu thiết kế cần custom RoleBindings, kiểm tra chức năng được cluster/edition hỗ trợ thay vì tự giả định một RoleBinding tiêu chuẩn sẽ map đúng identity từ kubeconfig.

**Kubeconfig cũng là credential.** ACK có thể cấp kubeconfig có thời hạn hoặc credential material riêng; chỉ dùng `AssumeRoleWithOIDC` không tự động khiến một kubeconfig tĩnh hiện có trở thành short-lived. Ưu tiên kubeconfig tạm trong pipeline và xác minh kubeconfig được phát hành cho **đúng assumed role**, không lưu trong repository/artifact hay GitHub Actions caches. Khi cần revoke, thực hiện riêng theo [ACK kubeconfig management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubeconfig-operation-guide/).

## 7. GitHub Actions: xin STS theo job, không lưu AccessKey

### 7.1. Điều kiện trước khi chạy workflow

Nhóm bảo mật/platform tạo trước:

1. OIDC IdP từ `https://token.actions.githubusercontent.com`, đăng ký audience `sts.aliyuncs.com`.
2. RAM role `orders-acr-push-prod` với trust policy khớp `sub` thực của GitHub `production` environment.
3. Role policy `GetAuthorizationToken` và push đúng ACR repo.
4. GitHub environment `production` có required approvals và branch restrictions.
5. GitHub repository variables `ALIBABA_OIDC_PROVIDER_ARN`, `ALIBABA_ROLE_ARN` và `ACR_INSTANCE_ID` (các ARN/ID có thể là non-secret metadata nhưng vẫn cần hạn chế xem/sửa theo chính sách). Không tạo `ALIBABA_CLOUD_ACCESS_KEY_SECRET` lâu dài.

### 7.2. Workflow xác nhận danh tính tạm thời

Ví dụ workflow chỉ thực hiện **STS identity check**; không push hoặc deploy thật. Chỉ áp dụng sau khi đã có trust policy và environment protection:

```yaml
name: Verify temporary Alibaba Cloud identity

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-identity:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - uses: aliyun/setup-aliyun-cli-action@v1
      - name: Assume Alibaba Cloud role using OIDC
        uses: aliyun/configure-aliyun-credentials-action@v1
        with:
          oidc-provider-arn: ${{ vars.ALIBABA_OIDC_PROVIDER_ARN }}
          role-to-assume: ${{ vars.ALIBABA_ROLE_ARN }}
          role-session-name: ci-prod-${{ github.run_id }}
          role-session-expiration: 1800
          audience: sts.aliyuncs.com
      - name: Verify caller role (never print credentials)
        run: aliyun sts GetCallerIdentity --region ap-southeast-1
```

Phải thay `@v4`/`@v1` bằng **full commit SHA đã được duyệt** ở production và xác minh action version/SDK hỗ trợ Node runtime của GitHub. Ở đây dùng các tag để người học dễ theo dõi tài liệu public. `role-session-name` chỉ nên chứa ký tự mà RAM chấp nhận và có thể giúp ActionTrail tương quan workflow run.

Kết quả `GetCallerIdentity` cho thấy assumed-role ARN/session mà job đang dùng, **không in AccessKey Secret hoặc SecurityToken**. Không cố kiểm thử bằng cách `echo` toàn bộ environment; action có thể export STS credentials vào biến môi trường của những bước sau, vốn có thể bị đọc bởi code trong job. Vì vậy **chỉ đặt bước build/deploy đáng tin cậy sau khi credentials đã được cấp**, kiểm soát dependencies/scripts/third-party actions.

### 7.3. Vì sao `id-token: write` không cần có ở PR job?

Một mẫu chia jobs an toàn:

- `test-pr` chạy unit tests, SCA, linter và xây dựng image **không push**, không có `id-token: write` và không được truy cập production environment.
- `publish-staging` chạy sau merge vào protected branch, có OIDC role chỉ push staging.
- `publish-prod` hoặc `promote-prod` chạy sau approval environment, nhận production role với scope hẹp và ghi nhận image digest.

Ngay cả khi `id-token: write` chỉ cấp JWT từ GitHub, tin cậy role ở phía Alibaba Cloud mới là điểm quyết định; **tránh cho untrusted PR tiếp cận role có side effect**, vì một branch trong repo có thể chạy script không tin cậy nếu workflow thiếu kiểm soát.

## 8. Đẩy image ACR bằng token ngắn hạn sau khi assume role

### 8.1. Có hai lớp credentials, không phải một

Ngay sau OIDC role assumption, pipeline nhận **STS temporary credentials** để gọi Alibaba Cloud API. Docker Registry protocol lại cần **registry username/password**. Với ACR Enterprise Edition, API `GetAuthorizationToken` cấp thông tin login tạm, có trường `TempUsername` và `AuthorizationToken`; thời hạn hiệu lực bị giới hạn bởi TTL của STS nếu gọi qua STS. Vì vậy một luồng push dùng hai bước:

1. OIDC JWT → STS credentials → gọi API `cr:GetAuthorizationToken` với đúng ACR instance.
2. Lấy registry username/password tạm → `docker login --password-stdin` → `docker push` đúng repository được role cho phép.

Không dùng `ALIBABA_CLOUD_ACCESS_KEY_SECRET` (STS secret) làm password của Docker Registry và không nhầm registry password tạm với API key để gọi ACK/KMS. Đặc biệt, `cr:GetAuthorizationToken` là một quyền cho phép tạo thông tin login registry, nhưng **vẫn cần `cr:PushRepository`** để được thực hiện push trên tài nguyên được phép.

### 8.2. Ví dụ bước publish trong GitHub Actions

Giả sử job publish đã **chạy build/test/scan trước khi nhận cloud credentials**, đã có image local với tag `orders-api:candidate` và bước `aliyun/configure-aliyun-credentials-action` đã assume thành công. Đoạn sau đặt dưới `steps` của **job đã được phê duyệt**; biến `ACR_REGISTRY` là domain chính xác lấy từ ACR console:

```yaml
- name: Publish vetted image to ACR
  shell: bash
  env:
    ACR_INSTANCE_ID: ${{ vars.ACR_INSTANCE_ID }}
    ACR_REGISTRY: ${{ vars.ACR_REGISTRY_DOMAIN }}
    CLOUD_REGION: ap-southeast-1
    IMAGE_TAG: ${{ github.sha }}
  run: |
    set -euo pipefail
    set +x

    # STS credentials đã được action OIDC cung cấp cho CLI.
    # Cần Alibaba Cloud CLI và jq có sẵn trong runner.
    response="$(aliyun cr GetAuthorizationToken \
      --InstanceId "$ACR_INSTANCE_ID" \
      --region "$CLOUD_REGION")"
    username="$(printf '%s' "$response" | jq -r '.TempUsername')"
    password="$(printf '%s' "$response" | jq -r '.AuthorizationToken')"
    test -n "$username"
    test -n "$password"
    test "$username" != null
    test "$password" != null

    printf '%s' "$password" | docker login \
      "$ACR_REGISTRY" --username "$username" --password-stdin
    unset response username password

    docker tag orders-api:candidate \
      "$ACR_REGISTRY/team/orders-api:$IMAGE_TAG"
    docker push "$ACR_REGISTRY/team/orders-api:$IMAGE_TAG"
    docker logout "$ACR_REGISTRY"
```

Đây là **mảnh pipeline minh họa**, chưa phải workflow xây dựng/kiểm thử đầy đủ. Xác minh API name, CLI version, cách truyền `--region` và response schema theo ACR instance/edition đã dùng. Không in biến `response` vì chứa password; runner container/VM cũng phải được bảo vệ khỏi dump hoặc log tracing. Khi dùng self-hosted runner, bảo vệ Docker credentials/cache và xóa workspace sau job; nếu command fail trước `docker logout`, phải có **cleanup/finally step** hoặc `trap` bảo đảm logout/cleanup.

**Không push với tag `latest` mutable** làm định danh phát hành duy nhất. Đẩy image được tag theo commit SHA hoặc release version, ghi lại **OCI digest** của artifact sau push và sử dụng **chính digest** cho manifest staging/production. ACR scan, SBOM, signing và admission gate nên tham chiếu digest; pipeline phải đợi scan completed/approved trước khi đưa digest sang production.

### 8.3. Chọn TTL theo độ dài thao tác

Trong ví dụ OIDC action dùng `role-session-expiration: 1800`, tức 30 phút. Nếu build/test kéo dài 25 phút rồi mới assume role, còn đủ thời gian để push; nếu **assume ngay từ đầu** rồi dành 40 phút chạy integration tests, STS có thể hết hạn trước khi gọi ACR.

Quy tắc vận hành:

- Thực hiện compile/test/scan **trước** bước nhận credentials production.
- Assume role **gần thời điểm sử dụng**, chọn TTL ngắn nhưng đủ thao tác, không cần đặt 12 giờ chỉ vì job đôi khi chậm.
- Với job kéo dài vượt TTL, chia thành jobs/stages và xin STS phiên mới tại stage kế tiếp. Nếu cơ chế credential provider có auto-refresh, **kiểm chứng thực tế**, không giả định mọi action hoặc CLI tự refresh.
- Theo dõi hạn session; lỗi `InvalidSecurityToken.Expired`/`ExpiredToken` cần xem lại thời gian, đồng hồ và refresh, không tự fallback sang static AccessKey.
- Khi job kết thúc, Docker logout, xóa file cấu hình credentials tạm và hủy runner tạm theo chính sách. STS token có thể vẫn hiệu lực đến thời hạn, vì vậy **không** coi cleanup như một thao tác revoke token ngay lập tức.

## 9. Self-hosted runner trên ECS/ACK và các CI provider khác

Không phải pipeline nào cũng chạy trên GitHub-hosted runner. Một số tổ chức dùng Jenkins, GitLab CI hoặc GitHub self-hosted runner trên ECS/ACK:

| Runner | Phương thức ưu tiên | Kiểm soát quan trọng |
| --- | --- | --- |
| **ECS self-hosted runner** | ECS instance RAM role + SDK/CLI credential provider, hoặc AssumeRole tách quyền | Không để nhiều project không tin cậy chia sẻ một instance có role mạnh; bảo vệ metadata endpoint. |
| **ACK Pod runner** | RAM Roles for Service Accounts (RRSA)/OIDC từ đúng ServiceAccount | Quyền riêng theo namespace/SA, hạn chế hostPath/privileged/pod escape, tránh node role rộng. |
| **GitHub-hosted runner** | GitHub OIDC → `AssumeRoleWithOIDC` | Bảo vệ repo/branch/environment, kiểm tra `iss/aud/sub` và action supply chain. |
| **GitLab/Jenkins có OIDC issuer** | Tạo RAM OIDC IdP đúng issuer/audience/subject mà runner cấp | Không copy GitHub issuer/subject; xác minh claims thực và trust policy. |
| **Runner bên ngoài không hỗ trợ OIDC** | Xem xét federation hoặc credential broker có quản trị; tạm dùng role assumption từ principal ít quyền khi bắt buộc | Không chấp nhận permanent root AccessKey; có roadmap loại bỏ key bootstrap và rotation. |

### 9.1. ECS instance role không tự giải quyết shared-runner isolation

Một ECS instance RAM role cấp credentials tạm thông qua instance metadata. Bất kỳ process nào trên máy có khả năng lấy credentials từ metadata hoặc credential broker đều có thể tranh quyền đó nếu không có isolation bổ sung. Do đó:

- Dùng **ephemeral runner theo project/trust level**, không chạy fork PR vô danh cùng runner có production role.
- Tách OS user/process namespace/container isolation và network egress.
- Chỉ gắn role **ít quyền**, không để CI runner có `AdministratorAccess`.
- Hạn chế truy cập instance metadata từ container không cần; kiểm tra SDK behavior khi metadata request thất bại.
- Không cho job tùy ý gọi RAM `AssumeRole` sang production role nếu không có trust policy/approval chặt.

### 9.2. ACK RRSA cho job chạy trong Pod

Với runner chạy trên ACK:

1. Bật/cấu hình OIDC issuer và RRSA theo ACK version được hỗ trợ.
2. Tạo RAM role có trust cho **ServiceAccount xác định**, không cho toàn namespace/cluster trừ khi có nhu cầu.
3. Gắn policy chỉ phục vụ bước cần thực hiện (ACR push, OSS artifact hoặc ACK read).
4. Cho runner dùng SDK/CLI credential provider hỗ trợ OIDC token file; tránh tạo RAM user AccessKey trong Kubernetes Secret.
5. Hạn chế container privileges, volume mounts, service account token automount và việc scheduler ghép job tin cậy với job không tin cậy.

**Pod ServiceAccount token** và **Alibaba Cloud STS** là hai loại token khác nhau; RRSA trao đổi token OIDC của workload để có STS credentials. Một identity đã được pod dùng thành công không đồng nghĩa có quyền gọi API mỗi sản phẩm: RAM policies vẫn quyết định.

### 9.3. So sánh OIDC và AssumeRole chaining

Trong hệ có runner ECS role, SDK có thể lấy STS từ ECS rồi thực hiện `AssumeRole` sang role công việc hẹp. Điều này hữu ích cho **cross-account**, tách môi trường và audit theo session. Tuy nhiên mỗi lần role chaining cần trust hai phía, TTL phù hợp và policy ít quyền; chuỗi quá dài làm debug khó và có thể gây giảm thời hạn phiên.

**OIDC federation** trực tiếp từ CI job thường là lựa chọn tốt hơn nếu nhà cung cấp CI cho phép, vì **không cần một RAM user AccessKey làm bootstrap**.

## 10. Phân quyền cho CI và GitOps CD là hai bài toán khác nhau

**CI (build & publish)** tạo và kiểm tra artifact. **CD/GitOps** khiến cluster thực thi version đã được phê duyệt. Với **ACK One GitOps**, Argo CD được quản lý sẽ theo dõi khai báo Git repository và reconcile trạng thái mong muốn tới cluster.

```mermaid
flowchart TD
    C["Developer PR"] --> T["CI tests + SCA + image scan<br/>không có production credentials"]
    T --> B["Build image + SBOM"]
    B --> P["Trusted publish job<br/>OIDC → STS ACR push role"]
    P --> A["ACR image@sha256:digest<br/>scan/sign policy"]
    A --> G["Update GitOps desired manifest<br/>through reviewed PR"]
    G --> H["Protected GitOps main<br/>approved release"]
    H --> R["ACK One GitOps / Argo CD<br/>reconcile with independent identity"]
    R --> K["ACK namespace-scoped deployment"]
    K --> V["Verify image digest, health and SLO"]
```

### 10.1. GitOps theo pull model

Mô hình khuyến nghị khi dùng ACK One GitOps:

1. CI dùng **STS role chỉ push ACR**, không cần kubeconfig production.
2. Pipeline ghi nhận image digest, tạo PR thay đổi manifest/Helm/Kustomize version trong **deployment Git repository**.
3. Người được phép review phê duyệt PR và protected branch; policy admission/scan/signing kiểm tra artifact.
4. **Argo CD/ACK One GitOps** sử dụng **danh tính riêng** để reconcile vào namespace/cluster, không dùng lại STS token của job CI vốn đã hết hạn.
5. Nếu rollout lỗi, rollback bằng commit/GitOps state được quản lý và chọn digest đã được bảo mật chấp nhận; theo dõi SLO.

Điểm mạnh: **developer chỉ cần quyền Git**, không nhất thiết có quyền truy cập Kubernetes API. Tuy nhiên Git deployment repo và Argo CD token là bề mặt bảo mật nhạy cảm: phải bảo vệ branch rules, project permissions, repository credentials, admission policies và quyền của GitOps controller.

Mẫu manifest trong deployment repo:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: my-registry.example.invalid/team/orders-api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
```

`my-registry.example.invalid` và `<approved-digest>` là placeholder; chỉ dùng digest thật từ artifact đã scan và được phê duyệt. GitOps repo không được chứa STS credentials, ACR registry password, kubeconfig, API token, OSS keys hoặc Kubernetes Secret plaintext. Dùng External Secrets/Secrets Manager/secret references phù hợp nếu ứng dụng cần secrets tại runtime.

### 10.2. Pipeline trực tiếp `kubectl apply` (push model)

Một hệ thống chưa dùng GitOps có thể cho **deploy job** quyền tạm để lấy kubeconfig theo quy trình ACK, rồi chạy `kubectl apply`. Khi đó:

- Role `cd-ack-deploy-prod` **khác** role `ci-acr-push-prod`.
- Identity có RAM quyền xem/lấy access tới **đúng cluster**, đồng thời có **RBAC namespace-scoped**.
- Ưu tiên kubeconfig tạm; lưu trong workspace kín, không in hoặc upload artifact, xóa khi kết thúc.
- Kiểm tra `kubectl auth can-i patch deployments -n orders` và lệnh thực tế với identity đã assume. Cẩn thận: `kubectl` có thể đang dùng một **kubeconfig khác** với assumed role trên CLI, nên kiểm tra identity/credential thực của kubeconfig.
- Áp dụng dry-run/policy-as-code, review manifests, canary/rollout status và audit.

Đây là một lựa chọn vận hành, nhưng nếu tổ chức chọn **GitOps là source of truth**, tránh cho pipeline trực tiếp `kubectl apply` rồi để Argo CD lập tức ghi đè; các thay đổi production nên đi qua Git khi không có break-glass process.

### 10.3. Cross-account deployment

Nếu CI chạy ở account A, ACR/ACK production ở account B, dùng **RAM role thuộc account B** với trust policy chặt cho IdP hoặc principal phù hợp. Role permissions gắn tài nguyên account B, người quản trị account B giữ quyền phê duyệt; không chia sẻ permanent AccessKey của account B cho team build.

**Một OIDC issuer không tự giải quyết cross-account:** phải thiết lập provider/trust role trong account đích theo mô hình federated access được hỗ trợ, kiểm tra audience và issuer, resource policy bổ sung của OSS/ACR nếu cần. Hạn chế role chaining/TTL và ghi session name rõ nguồn workflow.

## 11. Thiết kế vòng đời và cách sử dụng STS credentials

### 11.1. Những gì thực sự có trong một phiên STS

Kết quả `AssumeRoleWithOIDC` có thể chứa:

```json
{
  "Credentials": {
    "AccessKeyId": "STS.EXAMPLE_ONLY",
    "AccessKeySecret": "REDACTED_NOT_A_REAL_SECRET",
    "SecurityToken": "REDACTED_NOT_A_REAL_TOKEN",
    "Expiration": "2026-11-29T10:30:00Z"
  },
  "AssumedRoleUser": {
    "Arn": "acs:sts::1234567890123456:assumed-role/orders-acr-push-prod/ci-prod-123"
  }
}
```

Đây là JSON **mô phỏng để học**, không phải response đầy đủ hay credential thật. SDK/CLI phải sử dụng **cả ba**: ID, secret, security token. Chỉ export `ALIBABA_CLOUD_ACCESS_KEY_ID` và `ALIBABA_CLOUD_ACCESS_KEY_SECRET` mà thiếu `ALIBABA_CLOUD_SECURITY_TOKEN` khiến STS authentication thất bại.

Alibaba Cloud CLI nhận các biến môi trường:

```text
ALIBABA_CLOUD_ACCESS_KEY_ID
ALIBABA_CLOUD_ACCESS_KEY_SECRET
ALIBABA_CLOUD_SECURITY_TOKEN
```

Không in giá trị ba biến này. Với CLI v3, hỗ trợ `StsToken` và cấu hình theo default credential chain tùy mode; tính năng auto-refresh **không áp dụng cho mọi mode**. Nếu token hết hạn giữa job, yêu cầu **phiên mới**; không lưu trữ lâu dài bộ STS đã hết hạn để “dùng lại” ở job khác.

### 11.2. Quy tắc an toàn trong runner

- Giữ token trong memory/environment của **job cần thiết**, không xuất sang outputs/artifacts có thể đọc bởi jobs khác.
- Không bật `set -x` hoặc debug trace shell trong step đang giữ credentials; mask cả các biến token không mặc định được runner masking.
- Không commit `~/.aliyun/config.json`, kubeconfig, `~/.docker/config.json` hoặc GitHub OIDC JWT. Dùng secret masking không thay thế việc **không in**.
- Bảo vệ build logs, process list, dump files, artifacts, CI cache, workspace và self-hosted runner filesystem.
- Pin actions/containers theo digest/SHA, hạn chế quyền sửa workflow và deployment repo, dùng ephemeral runners cho job nhạy cảm.
- Kiểm soát dependency supply chain: build scripts, Dockerfile và third-party Actions có thể đọc secrets được cấp sau đó trong cùng job.
- Xóa credentials local sau job và theo dõi expiry; cleanup không lập tức hủy STS còn hợp lệ.

### 11.3. Sự cố token bị lộ

Nếu STS bị lộ, cần **chặn khả năng sử dụng ngay** theo mức nghiêm trọng: thu hồi/thu hẹp permission của RAM role, sửa trust conditions hoặc vô hiệu role theo quy trình IR; sau đó tạo role mới/khôi phục chính sách với approvals thích hợp. Việc chỉ cấp token mới **không hủy token cũ**. Theo FAQ của RAM, xóa role hoặc gỡ quyền của role có thể làm các session chưa hết hạn mất quyền; tác động này có thể ảnh hưởng cả những pipeline hợp lệ đang chạy.

Đồng thời, rà soát ActionTrail/ACR/ACK events, xác định image/repository/cluster bị ảnh hưởng, audit các image digests vừa push và rotate **các token registry/kubeconfig riêng** khi có nguy cơ bị lộ. Không suy đoán rằng chỉ vì STS TTL là 30 phút thì không cần điều tra việc đã thực hiện trong khoảng 30 phút đó.

## 12. Quan sát, audit và phân định trách nhiệm

### 12.1. Role session name giúp truy tìm nguồn phát hành

Đặt `RoleSessionName` theo CI provider và pipeline run, ví dụ `ci-prod-583102`; chỉ sử dụng ký tự RAM chấp nhận (chữ, số, dấu chấm, `@`, `-`, `_`) và giới hạn độ dài theo API. Có thể liên kết `AssumedRoleUser.Arn` với **ActionTrail** và GitHub Actions run ID để điều tra hành động cụ thể.

| Dữ liệu | Nguồn | Câu hỏi |
| --- | --- | --- |
| STS `AssumeRoleWithOIDC` succeeded/failed | RAM/STS API events qua ActionTrail theo phạm vi hỗ trợ | Ai cố assume role lúc nào? |
| `GetCallerIdentity` | CLI output không nhạy cảm | Job đang dùng role/account nào? |
| ACR token issue/push/digest | ACR logs/events và API audit | Ai đã đẩy digest nào vào repo? |
| ACK kubeconfig access và RBAC failures | ACK audit/control-plane và API events | Role nào thay Deployment/ConfigMap nào? |
| Git branch/environment approval | GitHub Actions/repository audit | Ai phê duyệt production release? |
| GitOps reconciliation | ACK One GitOps/Argo CD logs/events | Desired commit nào được sync đến cluster? |
| Pod imageID và SLO metrics | ACK/ARMS/Prometheus/SLS | Cluster thực sự chạy digest nào, có hồi quy không? |

Từng nguồn có retention/độ phủ khác nhau; không mặc định mọi KMS/ACR/STS/ACK event đều xuất hiện trong cùng log. Bật trails, bảo vệ SLS/OSS audit logs, đồng bộ UTC và dùng request IDs/sessions làm khóa điều tra. Tránh log cả OIDC JWT, STS response hoặc Docker registry AuthorizationToken.

### 12.2. Các chỉ số/cảnh báo nên có

- Số lần OIDC assume thất bại theo repo/environment/error category; phát hiện token từ chủ thể không tin cậy.
- `AccessDenied`/`Unauthorized` tăng trên ACR/ACK sau thay đổi policy.
- Tỷ lệ pipeline thất bại vì **STS expiration** hoặc không kịp cấp registry token.
- Số production deployments dùng role không đúng hoặc thiếu environment approvals.
- Số image digest chưa scan/sign được promote, số image tag mutable dùng trong manifest.
- Số session/credential sử dụng ngoài khung giờ pipeline và các thay đổi policy/trust bất thường.
- Tỷ lệ rollout lỗi, Pod imageID khác digest được duyệt, p95/p99/error rate tăng sau release.

**Đừng** dùng session token, JWT, full commit ID hoặc request ID làm metric label cardinality cao; để thông tin tra cứu chi tiết trong logs/audit có kiểm soát, dùng các nhãn thấp cardinality như `environment`, `service`, `error_type`.

## 13. Troubleshooting: role assumption, ACR và ACK

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `AssumeRoleWithOIDC` thất bại: issuer không hợp lệ | `oidc:iss` khác token issuer/IdP URL | GitHub issuer chính xác, RAM IdP URL và certificate/fingerprint. |
| Audience không khớp | Action dùng `sts.aliyuncs.com` nhưng IdP/trust dùng `github-actions` hoặc ngược lại | Cùng một audience tại action input, IdP client IDs và `oidc:aud`. |
| Subject không khớp | Nhầm branch với environment, repo mới dùng immutable owner/repo IDs | Kiểm tra định dạng `sub` thực và `oidc:sub` chính xác; protected environment. |
| Job không xin được OIDC JWT | Thiếu `id-token: write`, trigger/untrusted context hoặc job permissions sai | GitHub Actions job permissions, event, environment settings, Action logs đã che token. |
| `AccessDenied` khi gọi ACR | Role đã assume nhưng thiếu `cr:GetAuthorizationToken` hoặc `cr:PushRepository` | `GetCallerIdentity`, role policies, target repo ARN, resource constraints. |
| `docker login` 401 | Dùng STS AccessKey thay registry token, URL sai hoặc token hết hạn | GetAuthorizationToken result metadata, registry domain, time/region, không log password. |
| `docker push` denied/403 | Đã login nhưng role không có quyền push repo hoặc repo/namespace sai | Policy PushRepository, repo tồn tại, ACR edition/region. |
| STS `InvalidSecurityToken.Expired` | Assume role quá sớm, stage kéo dài | Kiểm tra Expiration, đồng hồ, TTL role; xin token mới gần bước dùng. |
| `kubectl` 403 nhưng Alibaba CLI gọi ACK được | Chỉ có RAM cloud permissions, thiếu Kubernetes RBAC | ACK Authorizations, namespace role, kubeconfig identity. |
| `kubectl` dùng nhầm quyền admin | Runner giữ kubeconfig tĩnh cũ hoặc `KUBECONFIG` trỏ sai file | Xác minh kubeconfig context/user, bỏ credential admin, cấp tạm đúng role. |
| GitOps revert thay đổi thủ công | Direct `kubectl apply` mâu thuẫn Git desired state | Đưa thay đổi qua deployment Git repo; kiểm tra Argo CD sync. |
| STS token rò rỉ ở logs | Debug mode/`set -x` hoặc in toàn bộ env | Ngừng pipeline, khóa quyền role theo IR, bảo vệ logs và điều tra. |
| `InvalidIdentityToken` do thời gian | JWT hết hạn, runner clock sai, pipeline delay dài | Xin JWT mới và assume ngay, đồng bộ thời gian runner, kiểm tra issuance/expiration. |

### Quy trình chẩn đoán nhanh

```mermaid
flowchart TD
    A["Pipeline denied/failed"] --> B{"Có nhận được OIDC JWT?"}
    B -->|Không| C["id-token permission, CI event,<br/>environment policy"]
    B -->|Có| D{"STS assume role thành công?"}
    D -->|Không| E["OIDC IdP: iss/aud/sub,<br/>trust role, immutable subject"]
    D -->|Có| F{"GetCallerIdentity đúng role?"}
    F -->|Không| G["Wrong role ARN, stale CLI profile<br/>or leaked/static credentials"]
    F -->|Có| H{"ACR hay ACK action bị từ chối?"}
    H -->|ACR| I["GetAuthorizationToken, resource ARN,<br/>registry login, PushRepository"]
    H -->|ACK| J["RAM access + Kubernetes RBAC,<br/>kubeconfig identity/expiry"]
```

**Không sửa bằng cách tạm cấp `AdministratorAccess` cho pipeline** rồi quên thu hồi. Hãy xác định chính xác API/verb/resource thiếu, điều chỉnh policy và thêm negative tests xác minh những thao tác không được phép vẫn bị từ chối.

## 14. Case study: một đợt triển khai bị chặn

**Bối cảnh:** repository `example-org/orders-api` được tạo trong tháng 11/2026. RAM trust policy dùng `oidc:sub = repo:example-org/orders-api:environment:production` và CI job có `environment: production`. Khi job gọi `aliyun/configure-aliyun-credentials-action`, STS từ chối.

**Dữ liệu:** issuer `https://token.actions.githubusercontent.com` và audience `sts.aliyuncs.com` đều đúng. Repo mới dùng **immutable subject** có `owner ID/repo ID`, khác chuỗi cũ. Đây là thay đổi định dạng GitHub OIDC, không phải lỗi KMS, ACR hay STS outage.

**Khắc phục:** kiểm chứng `sub` thật trong môi trường được bảo vệ (không in JWT), cập nhật `oidc:sub` bằng chuỗi có IDs, giữ `StringEquals` chính xác và GitHub environment protection. Chạy lại job `GetCallerIdentity`, sau đó negative test từ một repo/branch không được phép; xác nhận STS **từ chối**.

**Tình huống tiếp:** STS assume thành công và ACR `GetAuthorizationToken` thành công, nhưng `docker push` bị `denied`. Kiểm tra role permission policy thấy chưa có `cr:PushRepository` trên ARN repo đích. Thêm **đúng action và resource**, không gắn `AliyunContainerRegistryFullAccess`. Cuối cùng ghi image digest, scan, chuyển qua GitOps PR và verify production Pod imageID.

**Bài học:** OIDC có nhiều tầng—token issuance, trust, role permissions, registry login và GitOps/RBAC. Một tầng hoạt động không chứng minh các tầng còn lại đã đúng.

## 15. Bài thực hành có kiểm chứng

Chỉ thực hành trên **Alibaba Cloud account/ACR/ACK test** được cấp quyền, repository CI test và image giả. Không triển khai lên production nếu chưa có approval của tổ chức. Nếu bật ACK One GitOps hoặc ACR Enterprise Edition cho lab, kiểm tra phí tài nguyên trước và dọn khi hoàn tất.

### Bài A — Trust policy OIDC an toàn

1. Tạo GitHub repository test và một **environment `staging`** có quy tắc bảo vệ phù hợp.
2. Tạo OIDC IdP trong Alibaba RAM với GitHub issuer và audience `sts.aliyuncs.com`.
3. Tạo RAM role chỉ dành cho lab, khai báo `oidc:iss`, `oidc:aud` và `oidc:sub` chính xác; xác minh repo của mình dùng subject cũ hay mới có immutable IDs.
4. Chạy workflow với `aliyun/configure-aliyun-credentials-action@v1` và `GetCallerIdentity`, ghi **role ARN/session name**, không lưu token.
5. Chạy negative test từ repo khác, branch/PR không hợp lệ hoặc environment khác; chứng minh không nhận STS production role.
6. Nếu có GitHub environment approvals, chứng minh job không thể lấy role trước khi approval có hiệu lực.

### Bài B — ACR push với quyền tối thiểu

1. Tạo một ACR repository test và một image demo không chứa secrets.
2. Gắn role policy chỉ có `cr:GetAuthorizationToken` và `cr:PushRepository` đúng repo ARN theo edition.
3. Trong job protected, sau khi build/test, assume role 30 phút, gọi `GetAuthorizationToken` và `docker login --password-stdin` để push image theo commit SHA.
4. Xác minh repo đích xuất hiện digest; thử push một repository **không được phép**, xác nhận `denied`.
5. Thử khi STS hết hạn trên test (không cố kéo dài job production); giải thích vì sao cần xin token mới thay vì lưu static key.
6. Xóa artifact demo và registry credentials local, kiểm tra policy/chi phí liên quan.

### Bài C — Phân tách CI và GitOps

1. Tạo deployment repo có `orders-api` Deployment dùng digest được duyệt.
2. Cho CI job **chỉ có quyền ACR push**, không có kubeconfig/ACK cluster-admin.
3. Mở PR thay `image@sha256` trong deployment repo; thêm review và required checks.
4. Với ACK One GitOps/Argo CD trên môi trường test đã cấu hình, sync manifest và xem Pod imageID.
5. Thử thay đổi trực tiếp `kubectl` ngoài Git nếu được phép trên test và quan sát reconciliation/drift; giải thích vì sao push-based deploy có thể xung đột GitOps.
6. Vẽ trust boundaries giữa Git hosting, CI OIDC role, ACR repo, GitOps controller và Kubernetes namespace RBAC.

### Bài D — Audit và incident token leak giả lập

1. Tạo giả thuyết `STS credentials bị lộ 10 phút sau khi phát hành`, **không dùng token thật** để demo lộ dữ liệu.
2. Lập timeline từ `RoleSessionName`, GitHub run ID và các API events được ActionTrail/ACR ghi nhận.
3. Đánh giá thao tác đã xảy ra trong thời gian token hợp lệ; xác định image digests hoặc config cần review.
4. Diễn tập gỡ role permission/sửa trust role ở test, kiểm tra tác động với session đang chạy và recovery workflow.
5. Viết runbook thông báo incident, rollback artifact không tin cậy, phê duyệt cấp role lại và kiểm tra không có persistent keys.

### Bài E — So sánh ECS/ACK self-hosted với GitHub-hosted runner

1. Thiết kế 3 cách chứng minh danh tính: GitHub OIDC, ECS instance RAM role, ACK RRSA.
2. Nêu nơi JWT/STS được phát hành, ai gán quyền và thời hạn tồn tại.
3. Với self-hosted runner, xác định cách một job không tin cậy có thể đọc instance metadata/Pod token.
4. Lập chính sách cách ly runners, chống SSRF, quản lý container privileges và cleanup.
5. Chọn phương án phù hợp với mô hình hạ tầng và quy định dữ liệu của tổ chức, có bảng đối chiếu rủi ro.

### Tiêu chí nghiệm thu

- [ ] Không có Alibaba Cloud permanent AccessKey trong repo, CI variables, Dockerfile, GitOps repo hoặc log.
- [ ] Role trust policy kiểm tra đúng OIDC `iss/aud/sub`, kể cả immutable GitHub subject nếu dùng repo mới.
- [ ] Job `id-token: write` chỉ có ở bước đáng tin cậy, environment/branch được bảo vệ và có approval cần thiết.
- [ ] STS credentials có TTL phù hợp và `GetCallerIdentity` xác minh đúng assumed role, không in token.
- [ ] Quyền ACR chỉ cho phép push repo test được giao; thử push repo khác bị từ chối.
- [ ] CI role tách biệt CD role, RAM cloud permissions và ACK Kubernetes RBAC được phân biệt.
- [ ] Không dùng kubeconfig tĩnh admin hoặc credentials làm artifact/caches; chứng minh Pod chạy đúng image digest.
- [ ] Có logging/audit theo session, alert lỗi STS và runbook thu hồi credential bị lộ.
- [ ] Đã kiểm tra negative tests, cleanup runner/tài nguyên lab, phí dịch vụ và chính sách fallback an toàn.

## 16. Câu hỏi tự kiểm tra

1. RAM role khác RAM user AccessKey ở điểm nào? Vì sao role cần **trust policy** và **permission policy** riêng?
2. JWT OIDC và STS credentials khác nhau về nơi phát hành, mục đích và thời hạn thế nào?
3. Vì sao không thể chỉ cấu hình `oidc:iss` mà bỏ `oidc:sub` khi tin cậy GitHub Actions?
4. Nếu job dùng `environment: production`, có thể giả định `sub` chứa `refs/heads/main` không? Cần cơ chế bổ sung nào?
5. GitHub repository mới tạo tháng 11/2026 có định dạng `sub` khác repo tạo tháng 01/2026 ở điểm nào?
6. Vì sao `permissions: id-token: write` không tự trao quyền ACR push?
7. Đã assume đúng role nhưng Docker push bị denied: cần kiểm tra những quyền/tài nguyên gì?
8. Vì sao `cr:GetAuthorizationToken` và `cr:PushRepository` có trách nhiệm khác nhau?
9. Nếu build job mất 45 phút còn STS TTL là 30 phút, nên bố trí bước assume role khi nào?
10. Vì sao token STS mới không lập tức làm token STS cũ mất hiệu lực?
11. Nếu chạy Jenkins trên ECS với instance RAM role, mã do PR không tin cậy có thể tạo rủi ro gì?
12. Vì sao ACK cần cả RAM và RBAC, và vì sao kubeconfig có thể vẫn là credential dài hạn?
13. Trong GitOps, pipeline có nhất thiết phải có quyền `kubectl apply` tới production không? Ai thực hiện reconcile?
14. Khi một image đã push theo tag mutable nhưng GitOps manifest chưa đổi digest, Pod production có tự nhận bản vá không?
15. Những bằng chứng nào cần giữ để biết workflow run nào đã push digest và người nào phê duyệt production?

## 17. Tài liệu tham khảo

Các tài liệu chính thức và repository công khai nên được đối chiếu theo **ngày, edition, region, phiên bản CI provider và RAM/STS API** khi triển khai:

1. [Alibaba Cloud RAM — Overview of OIDC-based SSO](https://www.alibabacloud.com/help/en/ram/overview-of-oidc-based-sso) — federation giữa IdP và temporary RAM role.
2. [Alibaba Cloud RAM — Manage OIDC identity providers](https://www.alibabacloud.com/help/en/ram/manage-an-oidc-idp) — issuer URL, audience/client ID và fingerprint.
3. [Alibaba Cloud RAM — Create a RAM role for a trusted IdP](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-idp) — trust policy `oidc:iss/aud/sub`.
4. [Alibaba Cloud STS — AssumeRoleWithOIDC API](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc) — OIDC JWT exchange, session policy và token TTL.
5. [Alibaba Cloud RAM — RAM roles and STS FAQ](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens) — effective permissions, session validity và revocation.
6. [Alibaba Cloud CLI — Environment variables](https://www.alibabacloud.com/help/en/cli/environment-variables) — cách CLI dùng STS `AccessKeyId/Secret/SecurityToken`.
7. [Alibaba Cloud CLI — StsToken credentials](https://www.alibabacloud.com/help/en/cli/temporary-security-credentials-sts-token) — cấu hình, token expiration và không tự refresh.
8. [Alibaba Cloud ACR — Repository access control](https://www.alibabacloud.com/help/en/acr/user-guide/repository-access-control) — RAM policies cho push/pull theo repository.
9. [Alibaba Cloud ACR — GetAuthorizationToken API](https://www.alibabacloud.com/help/en/acr/developer-reference/api-cr-2018-12-01-getauthorizationtoken) — registry username/password tạm và TTL khi dùng STS.
10. [Alibaba Cloud ACK — RAM and Kubernetes RBAC](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles) — phân tầng quyền cloud/cluster.
11. [Alibaba Cloud ACK — Kubeconfig management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubeconfig-operation-guide/) — quyền, thời hạn, revoke credentials.
12. [Alibaba Cloud ACK One — GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — Argo CD pull-based reconciliation.
13. [Alibaba Cloud ACK One — GitOps pipeline](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/fast-multi-cluster-cd-with-ack-one-gitops) — CI/CD và multi-environment deployment.
14. [Alibaba Cloud — configure-aliyun-credentials-action](https://github.com/aliyun/configure-aliyun-credentials-action) — GitHub OIDC/STS action, input names và ví dụ.
15. [Alibaba Cloud — setup-aliyun-cli-action](https://github.com/aliyun/setup-aliyun-cli-action) — cài CLI trong GitHub Actions runner.
16. [GitHub Docs — OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc) — JWT claims, issuer, subject mới có immutable IDs và môi trường.
17. [GitHub Docs — OpenID Connect deployment security](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-docker) — OIDC workflow permissions, subject/branch/environment.
