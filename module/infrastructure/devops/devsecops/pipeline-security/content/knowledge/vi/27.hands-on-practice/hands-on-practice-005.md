# Thiết kế cấp thông tin xác thực ngắn hạn theo nguồn và môi trường

Bài thực hành này xây dựng một mô hình cấp credential triển khai theo đúng nguồn mã và môi trường đích. Thay vì lưu access key hoặc password dùng lâu dài trong repository, workflow xác thực bằng workload identity/OIDC, đổi token lấy phiên truy cập có thời hạn ngắn, và chỉ nhận quyền trên tài nguyên cần triển khai. Staging và production có trust policy, role, approval và audit riêng. Một request từ fork, branch không được bảo vệ hoặc workflow ngoài allowlist phải bị từ chối trước khi nhận credential.

Trong module DEVSECOPS_PIPELINE_SECURITY, nội dung thuộc phần **Thực hành tổng hợp** và tập trung vào **thiết kế cấp thông tin xác thực ngắn hạn theo nguồn và môi trường**. Kết quả mong đợi là một thiết kế có thể kiểm thử: xác định caller và source, ánh xạ environment, cấu hình trust policy, giới hạn quyền và TTL, truyền credential an toàn, xử lý thu hồi/hết hạn, rồi thu thập bằng chứng chứng minh các trường hợp hợp lệ được phép và các trường hợp sai bị chặn.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, người học có thể:

- Vẽ luồng từ source repository, workflow, environment approval tới credential broker và hệ thống đích.
- Phân biệt identity của workflow với quyền truy cập tài nguyên.
- Ràng buộc token với issuer, audience, repository, ref, workflow hoặc environment theo khả năng của identity provider.
- Tách role và trust policy cho staging, production và từng mục đích triển khai.
- Cấp credential ngắn hạn với scope nhỏ, TTL rõ và cơ chế hết hạn phía server.
- Giữ credential trong đúng job/tiến trình; không đưa vào log, output, cache hoặc artifact.
- Kiểm tra trạng thái artifact và approval ngay trước hành động có side effect.
- Thu hồi dynamic lease, xử lý session còn hiệu lực và điều tra qua audit log.
- Viết test âm để chứng minh nguồn hoặc environment không hợp lệ không thể lấy credential.

## 2. Tình huống và phạm vi lab

Một nhóm phát triển duy trì repository ứng dụng `acme/payments-api`. Repository có workflow build chạy trên pull request và workflow release chạy trên protected branch/tag. Artifact container được push vào registry bằng digest bất biến. Deployment pipeline cần cập nhật service trong hai môi trường:

| Môi trường | Tài nguyên mục tiêu | Quyền cần thiết | Điều kiện cấp quyền |
|---|---|---|---|
| Development | Service thử nghiệm trong account dev | Cập nhật service dev và đọc metadata cần thiết | Workflow được phép trên branch phát triển |
| Staging | Service staging trong account staging | Cập nhật đúng service/cluster staging | Protected source, artifact đã verify và staging policy |
| Production | Service production trong account production | Cập nhật đúng service/cluster production | Release workflow, protected ref, environment approval và artifact digest đã xác minh |

Lab sử dụng GitHub Actions làm ví dụ CI và AWS STS/OIDC làm ví dụ credential broker. Các nguyên tắc tương tự áp dụng cho Vault, Azure Workload Identity Federation, Google Workload Identity Federation hoặc broker nội bộ. Tên organization, repository, account, region, role, cluster/service và digest trong ví dụ đều là placeholder; thay bằng giá trị của sandbox được phê duyệt.

**Giới hạn lab:** dùng account thử nghiệm và service không chứa dữ liệu thật. Không tạo access key production, không đưa secret thật vào workflow, và không thử trust policy trên tài khoản đang vận hành nếu chưa có change approval.

## 3. Sơ đồ luồng và ranh giới tin cậy

Luồng mục tiêu:

```mermaid
flowchart LR
    A["Protected source + reviewed workflow"] --> B["Build and scan without deploy credentials"]
    B --> C["Artifact digest + provenance"]
    C --> D["Environment approval"]
    D --> E["Isolated deploy job"]
    E --> F["OIDC workload identity"]
    F --> G["Trust policy / STS broker"]
    G --> H["Short-lived scoped session"]
    H --> I["Deploy exact digest to target"]
    I --> J["Audit and session expiry"]
    G --> K["Deny if source or environment mismatches"]
```

Các ranh giới cần giữ:

1. **Build và deploy:** build job không có credential triển khai; deploy job không chạy script do pull request kiểm soát.
2. **Source và environment:** staging identity không thể assume production role; production role chỉ chấp nhận nguồn và workflow đã bảo vệ.
3. **Caller và broker:** token phải do issuer tin cậy cấp, có audience đúng và claims khớp trust policy.
4. **Broker và tài nguyên:** session chỉ có action/resource cần thiết, thời hạn ngắn và được ghi audit.
5. **Artifact và hành động:** deployment dùng digest đã xác minh, không tự resolve tag mutable sau approval.

Không dùng tên branch, label hoặc input do người gọi tự gửi làm bằng chứng duy nhất. Broker phải xác minh token và policy; workflow cũng phải kiểm tra artifact/approval trước khi yêu cầu credential.

## 4. Chuẩn bị inventory và ma trận trust

Trước khi cấu hình, ghi rõ danh tính, nguồn và quyền dự kiến. Ví dụ:

| Thành phần | Staging | Production |
|---|---|---|
| Repository | `acme/payments-api` | `acme/payments-api` |
| Source condition | Protected branch `main` hoặc release candidate đã được policy cho phép | Protected release tag/ref |
| Environment | `staging` | `production` |
| Workflow | Workflow deploy đã review/pin | Workflow release/deploy đã review/pin |
| OIDC audience | `sts.amazonaws.com` | `sts.amazonaws.com` |
| Role | `PaymentsStagingDeployRole` | `PaymentsProductionDeployRole` |
| Session duration | 900 giây hoặc theo thời gian cần thiết | 900 giây; yêu cầu revalidation nếu cần phiên mới |
| Resource scope | Một service staging | Một service production |
| Approval | Theo staging policy | Required reviewer độc lập |
| Audit | CloudTrail và CI run record | CloudTrail, CI run, environment approval và deployment record |

Ma trận cần ghi thêm owner, account ID, role ARN, cluster/service ARN, policy revision, workflow revision và ngày review. Không sao chép trust policy staging sang production rồi chỉ đổi tên role; điều kiện source và approval phải được đánh giá riêng.

## 5. Thiết kế claims và audience

OIDC token là bằng chứng workload identity theo issuer. Broker cần xác minh chữ ký, issuer, audience và thời hạn token trước khi đánh giá authorization.

Các claim thường hữu ích, tùy issuer/provider:

- `iss`: issuer đã cấu hình.
- `aud`: audience dành riêng cho broker/dịch vụ đích.
- `sub`: subject định danh repository, workflow, ref hoặc environment theo cấu hình issuer.
- `repository_id` hoặc tenant/repository identifier: định danh ổn định nếu issuer cung cấp.
- `ref` và event type: branch/tag hoặc loại trigger.
- `workflow_ref`, `job_workflow_ref` hoặc workflow identity: nguồn định nghĩa job nếu provider phát hành claim đó.
- `environment`: environment được workflow yêu cầu nếu claim có mặt.
- `iat`, `nbf`, `exp`: thời điểm token có hiệu lực.

Không giả định mọi identity provider hỗ trợ mọi claim làm điều kiện trust. Kiểm tra tài liệu của provider và kiểm tra token claims trong sandbox mà không ghi token đầy đủ vào log. Với AWS IAM OIDC, trust condition cần dùng các claim mà AWS hỗ trợ làm condition key; ví dụ phổ biến là `aud` và `sub`. Nếu cần ràng buộc workflow identity chi tiết hơn, dùng thêm kiểm soát được nền tảng hỗ trợ như protected environment, branch/ruleset, reusable workflow được pin và CODEOWNERS. Với broker hỗ trợ custom claims như Vault JWT auth, có thể ràng buộc trực tiếp repository/workflow/ref/environment claims đã xác minh.

**Audience phải riêng cho mục đích.** Token cấp cho deployment broker không nên được chấp nhận bởi một dịch vụ khác. Không dùng audience chung cho mọi account và mọi hành động nếu có thể tách theo environment/service.

## 6. Tạo trust policy riêng cho staging và production

Ví dụ trust policy AWS IAM cho staging:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyStagingEnvironment",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::STAGING_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:acme/payments-api:environment:staging"
        }
      }
    }
  ]
}
```

Trust policy production dùng provider/account và subject riêng:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyProtectedProductionEnvironment",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::PRODUCTION_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:acme/payments-api:environment:production"
        }
      }
    }
  ]
}
```

Hai policy chỉ minh họa điều kiện `aud` và `sub`. Cần kiểm tra subject format thực tế của issuer, đặc biệt khi job dùng GitHub Environment. Nếu repository hoặc environment có tên chứa ký tự đặc biệt, dùng subject format đã được issuer quy định. Không dùng wildcard rộng như toàn organization cho role production.

Trust policy không tự bảo vệ định nghĩa workflow. Bổ sung các kiểm soát ở source-control/CI platform:

- Chỉ workflow được review trong protected branch mới có thể tham chiếu environment production.
- Bảo vệ workflow file và reusable workflow bằng CODEOWNERS/ruleset.
- Environment production giới hạn branch/tag và yêu cầu reviewer độc lập.
- Không cho workflow PR/fork truy cập runner group đặc quyền hoặc environment production.
- Pin reusable workflow/action bên ngoài bằng commit SHA.
- Chỉ cấp `id-token: write` cho deploy job cần lấy token.
- Review mọi thay đổi trust policy và mapping role bằng owner độc lập.

Nếu identity provider hỗ trợ ràng buộc claim workflow revision, repository ID hoặc event type, thêm các điều kiện đó. Nếu không, dùng lớp kiểm soát platform được bảo vệ và ghi rõ residual risk.

## 7. Giới hạn quyền của role

Role chỉ nên cho phép đúng hành động và resource cần deploy. Ví dụ policy minh họa cho một ECS service staging:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "UpdateOneStagingService",
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeServices",
        "ecs:DescribeTaskDefinition",
        "ecs:RegisterTaskDefinition",
        "ecs:UpdateService"
      ],
      "Resource": [
        "arn:aws:ecs:REGION:STAGING_ACCOUNT_ID:service/STAGING_CLUSTER/payments-api"
      ]
    },
    {
      "Sid": "PassOnlyApprovedTaskRole",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": [
        "arn:aws:iam::STAGING_ACCOUNT_ID:role/PaymentsTaskRuntimeRole"
      ],
      "Condition": {
        "StringEquals": {
          "iam:PassedToService": "ecs-tasks.amazonaws.com"
        }
      }
    }
  ]
}
```

Đây là khung minh họa; một số API ECS có yêu cầu resource-level permission khác nhau và có thể cần thêm read-only resource scope hoặc condition theo service. Kiểm tra IAM Service Authorization Reference của dịch vụ trước khi dùng. Không giải quyết lỗi AccessDenied bằng cách gắn AdministratorAccess.

Kiểm tra riêng các quyền có thể mở rộng privilege:

- `iam:PassRole` chỉ tới task/service role được duyệt.
- Không cho phép tạo role, sửa trust policy hoặc gắn policy mới.
- Không cho phép đọc mọi secret nếu deploy không cần.
- Không cho phép thay đổi network, IAM hoặc logging.
- Không cho phép deploy sang account/region/cluster khác.
- Không cho phép ghi registry nếu job chỉ cần pull artifact.

Production có role riêng trong production account. Không dùng một role đa account có quyền rộng cho cả staging và production.

## 8. Cấp phiên STS ngắn hạn và giới hạn thời gian

Job dùng OIDC token để đổi lấy STS session credential. Chọn thời hạn ngắn nhất vẫn đủ cho thao tác bình thường; ví dụ lab bắt đầu với 900 giây. Thời hạn thực tế còn phụ thuộc API, role maximum session duration và thời gian deploy.

Ví dụ job cấu hình AWS credential:

```yaml
- name: Configure short-lived AWS session
  uses: aws-actions/configure-aws-credentials@<40_HEX_COMMIT_SHA>
  with:
    role-to-assume: arn:aws:iam::STAGING_ACCOUNT_ID:role/PaymentsStagingDeployRole
    aws-region: ap-southeast-1
    role-session-name: payments-staging-${{ github.run_id }}
    role-duration-seconds: 900
```

Action cần được pin bằng commit SHA đầy đủ đã review. Không dùng version tag mutable trong workflow đặc quyền. Role session name nên có run ID để hỗ trợ audit; không đưa secret hoặc dữ liệu cá nhân vào session name.

Một STS session sẽ hết hiệu lực khi hết thời hạn. Khả năng thu hồi ngay một session đang hoạt động phụ thuộc dịch vụ và cơ chế IAM của provider; không giả định xóa role session name sẽ vô hiệu hóa token đã cấp. Khi nghi lộ credential:

1. Chặn workflow/identity tiếp tục lấy session mới.
2. Sửa trust/permission policy hoặc áp dụng cơ chế deny/revoke session được provider hỗ trợ.
3. Thu hồi hoặc disable credential nguồn nếu bị lộ.
4. Kiểm tra CloudTrail và audit của hệ thống đích để tìm hành động đã thực hiện.
5. Chờ hoặc xác minh session hết hiệu lực theo provider; không coi cleanup của runner là thu hồi.
6. Cấp lại quyền chỉ sau khi source, workflow và incident đã được xử lý.

Không tự động gia hạn phiên nếu job chạy lâu. Nếu cần phiên mới, yêu cầu xác minh lại identity, artifact, approval và target.

## 9. Tách workflow build khỏi deploy

Build job xử lý mã không tin cậy nên không được nhận credential triển khai. Deploy job phải chạy trên môi trường sạch và chỉ xử lý artifact đã xác minh.

Một workflow minh họa:

```yaml
name: deploy-staging

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-24.04
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify approved artifact digest
        env:
          IMAGE_DIGEST: ${{ vars.STAGING_IMAGE_DIGEST }}
          SOURCE_SHA: ${{ vars.STAGING_SOURCE_SHA }}
        run: |
          set -euo pipefail
          ./trusted-tools/verify-release.sh \
            --digest "$IMAGE_DIGEST" \
            --source-sha "$SOURCE_SHA"

      - name: Configure short-lived AWS session
        uses: aws-actions/configure-aws-credentials@<40_HEX_COMMIT_SHA>
        with:
          role-to-assume: arn:aws:iam::STAGING_ACCOUNT_ID:role/PaymentsStagingDeployRole
          aws-region: ap-southeast-1
          role-session-name: payments-staging-${{ github.run_id }}
          role-duration-seconds: 900

      - name: Deploy the verified digest
        env:
          IMAGE_DIGEST: ${{ vars.STAGING_IMAGE_DIGEST }}
        run: |
          set -euo pipefail
          ./trusted-tools/deploy-service.sh \
            --environment staging \
            --image-digest "$IMAGE_DIGEST"
```

Trước khi dùng:

- `verify-release.sh` và `deploy-service.sh` phải đến từ revision/tool image tin cậy, không checkout hoặc chạy từ PR head.
- `STAGING_IMAGE_DIGEST` phải là digest bất biến từ release record đã xác minh, không phải tag do người gọi tự nhập.
- Workflow phải truy vấn provenance/signature/scan result và kiểm tra chúng gắn với đúng digest.
- Environment staging phải có branch/ref rule phù hợp; production dùng environment riêng và reviewer độc lập.
- Chỉ job deploy có `id-token: write`; job build/test không được kế thừa quyền này.
- Không đưa credential vào workflow output, artifact, cache hoặc file dùng chung.
- Nếu verification hoặc STS exchange thất bại, dừng deploy; không fallback sang access key tĩnh.

Ví dụ chỉ minh họa flow. Script nội bộ phải kiểm tra input, xác minh digest và trả lỗi khác 0 khi bất kỳ điều kiện bắt buộc nào không đạt.

## 10. Thiết kế Vault dynamic credential theo source và environment

Nếu dùng Vault thay vì STS, có thể tạo JWT auth role riêng cho staging và production. Broker cần ràng buộc audience, issuer và claims phù hợp. Ví dụ cấu hình khái niệm:

```hcl
resource "vault_jwt_auth_backend_role" "payments_staging" {
  backend         = "jwt"
  role_name       = "payments-staging-deploy"
  role_type       = "jwt"
  user_claim      = "sub"
  bound_audiences = ["vault://payments-staging"]

  bound_claims = {
    repository_id = "98765"
    ref           = "refs/heads/main"
    environment   = "staging"
  }

  token_policies = ["payments-staging-deploy"]
  token_ttl      = 900
  token_max_ttl  = 900
}
```

Ví dụ này chỉ áp dụng nếu issuer thực sự phát hành các claim trên và Vault JWT auth backend có thể kiểm tra chúng theo cấu hình. Cần xác minh claim names, audience và giá trị trong token của nền tảng. Không tự tạo claim bằng input của workflow rồi coi đó là bằng chứng. Với production, tạo role/policy riêng, ràng buộc environment production và protected ref; thêm approval ở CI platform hoặc policy broker.

Nếu Vault cấp database credential động:

- Policy chỉ cho phép đúng database role/path.
- Lease TTL ngắn và max TTL được giới hạn.
- Job giữ lease ID để yêu cầu revoke.
- Vault audit ghi role, accessor/lease reference và issue/revoke time.
- Secret value không được ghi vào output/log/artifact.
- Nếu cleanup không chạy, Vault vẫn tự hết lease theo TTL.
- Khi phát hiện lạm dụng, revoke lease hoặc disable role/identity theo incident procedure.

Không dùng cùng một Vault policy cho staging và production chỉ vì hai môi trường dùng cùng repository.

## 11. Ánh xạ source và environment thành quyền

Xây dựng một bảng quyết định mà broker/CI policy có thể kiểm tra. Ví dụ:

| Nguồn | Environment yêu cầu | Quyết định |
|---|---|---|
| Fork pull request | Staging hoặc production | Deny; chỉ chạy validation sandbox |
| Feature branch trong repository chính | Development | Cho phép role dev giới hạn |
| Protected main | Staging | Cho phép sau khi artifact và gate được xác minh |
| Protected main | Production | Deny nếu policy yêu cầu release tag |
| Protected release tag | Staging | Cho phép nếu release policy đáp ứng |
| Protected release tag | Production | Chỉ cho phép sau approval độc lập và verification |
| Workflow từ repository khác | Bất kỳ | Deny trừ khi repository/workflow identity được allowlist rõ |

Không suy ra environment từ tên branch. Một branch tên production không tự tạo quyền production. Không để caller chọn role ARN, cloud account, namespace hoặc Vault policy bằng input tự do. Hãy map enum environment sang cấu hình đã bảo vệ ở phía workflow/broker.

Nếu một reusable workflow được dùng chung, trust policy cần nhận diện đúng caller/reusable workflow theo khả năng claim của provider. Khi không thể kiểm tra claim đó ở broker, bảo vệ workflow definition, repository permission và environment rules; ghi rõ giới hạn trong threat model.

## 12. Thu hồi, hết hạn và xử lý thất bại

Một thiết kế tốt phải hoạt động khi job thành công, thất bại, timeout, bị cancel hoặc runner mất kết nối.

**Với STS/cloud session:**

- Đặt session duration ngắn ở role và request.
- Giới hạn policy/session scope theo resource.
- Dùng CloudTrail hoặc audit tương đương để quan sát session.
- Khi nghi lộ, áp dụng deny/revoke mechanism của provider và ngăn cấp session mới.
- Không giả định có thể revoke tức thì mọi token đã cấp; thiết kế blast radius nhỏ và chờ expiry khi cần.

**Với Vault dynamic lease:**

- Lưu lease ID trong bộ nhớ/biến tiến trình bảo vệ.
- Gọi revoke trong cleanup/finally khi hoàn tất.
- Đặt TTL/max TTL phía Vault để tự hết hạn.
- Theo dõi lease không revoke đúng hạn và cảnh báo.
- Có quyền incident responder để revoke lease khẩn cấp.

**Với cả hai:**

- Cleanup step là lớp hỗ trợ, không phải cơ chế hết hạn duy nhất.
- Không ghi credential value để phục vụ cleanup; dùng session/lease reference.
- Nếu broker không truy cập được, không fallback sang secret tĩnh.
- Nếu revoke thất bại, ghi incident/request ID, retry an toàn và xác minh expiry.
- Nếu job bị hủy, server-side TTL vẫn phải vô hiệu hóa quyền trong thời gian đã định.

## 13. Kiểm thử dương và âm

Tạo một ma trận kiểm thử trước khi đưa policy vào sử dụng.

| Test | Thay đổi đầu vào | Kết quả mong đợi |
|---|---|---|
| T1 | Protected main, environment staging, artifact hợp lệ | Nhận staging session, TTL đúng |
| T2 | Protected release tag, production approval hợp lệ | Nhận production session đúng scope |
| T3 | Fork PR yêu cầu staging role | Deny |
| T4 | Feature branch yêu cầu production role | Deny |
| T5 | Repository ID khác allowlist | Deny |
| T6 | Audience sai | Deny |
| T7 | Subject/environment claim không khớp | Deny |
| T8 | Token hết hạn hoặc chưa có hiệu lực | Deny |
| T9 | Artifact digest không khớp provenance | Dừng trước credential/deploy |
| T10 | Approval bị thu hồi trước deploy | Deny hoặc yêu cầu approval mới |
| T11 | Job bị cancel sau khi nhận Vault lease | Lease được revoke hoặc tự hết hạn |
| T12 | STS/Vault broker lỗi | Fail closed; không dùng static fallback |
| T13 | Session scope thử truy cập service khác | AccessDenied |
| T14 | Runner khác hoặc workflow ngoài allowlist | Không thể assume role |

Ghi lại request ID, run ID, role, session/lease reference, TTL, decision và audit event. Không ghi token hoặc secret. Đối với test deny, xác nhận broker trả lỗi authorization và không tạo session/lease; chỉ thấy workflow fail là chưa đủ bằng chứng.

## 14. Xác minh bằng chứng sau mỗi lần chạy

Sau test, thu thập bằng chứng từ cả CI và hệ thống đích:

1. CI run: repository, workflow, event, ref, environment, run ID và approval.
2. OIDC/broker: issuer, audience, subject đã xác minh, role/lease được cấp và thời hạn.
3. IAM/Vault policy: trust policy revision và permission scope tại thời điểm cấp.
4. CloudTrail/Vault audit: assume-role/lease issuance, session identity và revoke/expiry.
5. Deployment platform: target resource, deployment ID và artifact digest thực tế.
6. Registry/attestation: digest, signature, provenance và trust state.
7. Runner: image/instance identity, job isolation và lifecycle/cleanup.

So sánh thời điểm issue, deploy và expiry. Nếu session sống lâu hơn dự kiến hoặc một role được dùng từ workflow khác, điều tra trust policy. Nếu audit không liên kết được session với run ID, cải thiện session naming/metadata và broker receipt; không ghi token để nối dữ liệu.

## 15. Checklist thiết kế trước khi triển khai thật

- **Source:** Repository ID, workflow identity, ref/event và commit có được xác minh?
- **Environment:** Staging và production có trust policy, role, account và approval riêng?
- **Issuer/audience:** Issuer được pin/allowlist và audience dành riêng cho broker?
- **Claims:** Chỉ dùng claims thật sự được issuer phát hành và broker hỗ trợ?
- **Workflow:** Workflow definition/reusable workflow được bảo vệ và pin?
- **Permissions:** Chỉ deploy job nhận quyền lấy OIDC token?
- **Scope:** Role chỉ có action/resource cần thiết; PassRole/secret access bị giới hạn?
- **TTL:** Session/lease có thời hạn ngắn, max TTL và expiry phía server?
- **Delivery:** Credential không xuất hiện trong log, output, artifact, cache hoặc workspace dùng chung?
- **Isolation:** Build/PR runner tách khỏi privileged deploy runner?
- **Artifact:** Digest, signature, provenance và scan result khớp đúng artifact?
- **Approval:** Approval độc lập gắn với digest và target, được kiểm tra ngay trước side effect?
- **Revocation:** Có revoke dynamic lease, xử lý session đang hoạt động và incident procedure?
- **Audit:** Có thể nối CI run, identity, session/lease, target và deployment digest mà không lưu secret?
- **Failure:** Broker/API outage, verification failure hoặc cleanup failure không dẫn tới static fallback?

## 16. Mẫu báo cáo kết quả lab

Sau khi thực hành, ghi kết quả theo mẫu:

```yaml
lab:
  name: short-lived-credential-by-source-and-environment
  repository_id: "98765"
  workflow_revision: "<WORKFLOW_COMMIT_SHA>"
  environments:
    staging:
      role: PaymentsStagingDeployRole
      allowed_source: protected-main
      session_ttl_seconds: 900
      positive_test: pass
      negative_fork_test: denied
    production:
      role: PaymentsProductionDeployRole
      allowed_source: protected-release
      approval_required: true
      session_ttl_seconds: 900
      positive_test: pass
      negative_feature_branch_test: denied
  evidence:
    ci_run_ids:
      - "<RUN_ID>"
    broker_request_ids:
      - "<REQUEST_ID>"
    audit_event_refs:
      - "<AUDIT_REFERENCE>"
    deployed_digest: "sha256:<DIGEST>"
  checks:
    static_secret_fallback: absent
    secret_in_logs: absent
    session_expiry_verified: true
    least_privilege_verified: true
    source_environment_binding_verified: true
  findings: []
```

Không điền token, password, private key hoặc credential response vào báo cáo. Dùng ID/reference có thể truy vấn trong hệ thống audit. Nếu một test chưa chạy, ghi `not-run`; không đánh dấu pass chỉ vì cấu hình trông đúng.

## 17. Dọn dẹp sandbox

Kết thúc lab:

1. Hủy workflow run và deployment thử nghiệm còn hoạt động.
2. Revoke Vault lease hoặc credential động còn tồn tại.
3. Xác minh STS session đã hết hạn; nếu cần, áp dụng cơ chế revoke/deny theo provider.
4. Gỡ trust policy/role thử nghiệm sau khi giữ lại policy snapshot và evidence cần thiết.
5. Xóa runner registration, temporary environment và resource thử nghiệm theo change plan.
6. Thu hồi token/certificate test và kiểm tra không có secret trong log/artifact/cache.
7. Giữ audit record và kết quả test theo retention policy.
8. Ghi lại mọi finding, owner và thời hạn khắc phục.

Không xóa audit evidence cùng lúc với sandbox. Bằng chứng cần tồn tại đủ lâu để chứng minh role, TTL, deny test và cleanup đã hoạt động.

## Kết luận

Cấp credential ngắn hạn an toàn đòi hỏi ràng buộc đồng thời nguồn, workload identity, audience, environment, artifact và hành động được phép. Hãy tách staging/production role, dùng OIDC hoặc broker để phát hành session/lease có TTL ngắn, giới hạn quyền theo resource, giữ credential trong đúng deploy job và dựa vào expiry phía server khi cleanup không chạy. Kiểm thử cả luồng hợp lệ lẫn nguồn sai, đối chiếu CI run với broker/cloud/Vault audit và xác minh digest thực tế đã triển khai. Khi mọi quyền được cấp theo nguồn và môi trường đã xác minh, pipeline có thể triển khai mà không cần giữ credential dài hạn trong repository.
