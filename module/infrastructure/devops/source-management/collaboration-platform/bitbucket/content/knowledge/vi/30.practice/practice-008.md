# Triển khai staging qua OIDC và kiểm tra quyền production

Một nhóm phát triển đã có pipeline build/test trên Bitbucket Cloud. Nhóm muốn tự động triển khai bản build đã kiểm thử lên môi trường **Staging**, nhưng chỉ cho phép một nhóm release được tiếp tục triển khai lên **Production**. Tài khoản cloud không được lưu dưới dạng access key dài hạn trong repository variables; pipeline cần nhận quyền truy cập cloud tạm thời, có thể xác minh nguồn phát hành và giới hạn theo môi trường.

Bài thực hành này xây dựng luồng triển khai qua **OpenID Connect (OIDC)** của Bitbucket Pipelines. Mỗi step cần truy cập AWS nhận một OIDC token từ Bitbucket và dùng token đó để assume một IAM role. AWS trust policy giới hạn role theo repository và deployment environment UUID. Ở phía Bitbucket, Deployment permissions, branch restrictions và manual step bảo vệ luồng production. Hai lớp kiểm soát này bổ sung cho nhau: Bitbucket xác định ai/branch nào được khởi chạy deployment; AWS xác định token từ repository/environment nào được nhận role và được phép thao tác trên tài nguyên cloud.

Bài thuộc chương **Thực hành** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật. Nội dung tập trung vào **Bitbucket Cloud Pipelines** tích hợp AWS; nếu dùng Data Center/Server, cần triển khai OIDC từ CI provider bên ngoài theo kiến trúc riêng, không giả định có biến `BITBUCKET_STEP_OIDC_TOKEN`.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Tạo deployment environments cho Staging và Production trong Bitbucket Cloud.
2. Xác định Identity Provider URL, Audience, Workspace UUID, Repository UUID và Environment UUID.
3. Cấu hình Bitbucket Cloud làm OIDC identity provider trong AWS IAM.
4. Tạo hai IAM roles riêng cho Staging và Production với quyền tối thiểu.
5. Giới hạn AWS trust policy bằng `aud` và `sub` claim của OIDC token.
6. Hiểu cấu trúc `sub` chứa repository UUID, environment UUID và step UUID.
7. Bật `oidc: true` trên đúng deployment step.
8. Dùng `BITBUCKET_STEP_OIDC_TOKEN` để nhận temporary AWS credentials mà không lưu access key dài hạn.
9. Tách staging deployment variables khỏi production deployment variables.
10. Cấu hình branch restrictions, manual production step và deployment permissions.
11. Chứng minh user không được phép, branch sai hoặc token staging không thể nhận production role.
12. Kiểm tra CloudTrail/STS identity và ghi bằng chứng triển khai.
13. Khắc phục lỗi OIDC issuer, audience, subject, role trust policy và environment mapping.
14. Hoàn thành một change record với kết quả Go/No-Go.

## 2. Bối cảnh và kiến trúc bài lab

### 2.1. Tình huống giả định

Một repository `orders-api` nằm trong workspace `acme-platform`. Nhóm dùng:

- `main`: branch tích hợp đã qua pull request và merge checks.
- `Staging`: môi trường kiểm thử tích hợp, cho phép pipeline từ `main` triển khai tự động.
- `Production`: môi trường khách hàng, chỉ Release Managers được phép tiếp tục deployment.
- AWS account riêng cho ứng dụng, có S3 bucket hoặc tài nguyên triển khai tương ứng.

Các giá trị `acme-platform`, `orders-api`, UUID, AWS account ID, role ARN và bucket trong bài chỉ là placeholder. Thay bằng giá trị của sandbox; không copy nguyên placeholder vào môi trường thật.

### 2.2. Luồng triển khai

```mermaid
flowchart TD
    A["Developer push feature branch"] --> B["Pull request + review"]
    B --> C["Merge checks pass"]
    C --> D["Merge into main"]
    D --> E["Build and test"]
    E --> F["Staging deployment step"]
    F --> G["OIDC token: repo UUID + staging UUID"]
    G --> H["AWS STS assumes Staging role"]
    H --> I["Deploy to Staging"]
    I --> J["Smoke / acceptance tests"]
    J --> K["Manual Production step"]
    K --> L["Bitbucket Production permission gate"]
    L --> M["OIDC token: repo UUID + production UUID"]
    M --> N["AWS STS assumes Production role"]
    N --> O["Deploy to Production"]
    O --> P["Verify deployment + audit evidence"]
```

Nếu bước kiểm thử Staging thất bại, pipeline dừng trước Production. Nếu người chạy không được phép deploy Production, bước Production bị chặn hoặc chờ người được phép tiếp tục. Nếu token Staging được dùng để thử assume Production role, AWS trust policy phải từ chối vì environment UUID không khớp.

### 2.3. Hai lớp authorization

| Lớp | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Bitbucket deployment permission | Ai được trigger/resume deployment trong môi trường? | Chỉ nhóm `release-managers` được tiếp tục Production. |
| Bitbucket branch restriction | Pipeline được chạy từ branch nào? | Production chỉ nhận deployment từ `main`. |
| AWS OIDC trust policy | Token của repository/environment nào được assume role? | Chỉ repository `orders-api` và environment Production. |
| AWS IAM permission policy | Role được làm gì trên AWS? | Chỉ ghi vào bucket Production hoặc cập nhật một stack cụ thể. |

Không dùng một lớp để thay thế lớp khác. Cho phép một user deploy trong Bitbucket không tự cấp quyền AWS; AWS role trust policy hợp lệ cũng không tự cho user quyền bấm nút Production trong Bitbucket.

## 3. Chuẩn bị trước khi cấu hình

### 3.1. Quyền và tài nguyên cần có

Người thực hành cần:

- Quyền quản trị repository để cấu hình Pipelines, deployments và variables.
- Quyền quản lý deployment permissions nếu dùng custom user/group allowlist.
- Quyền quản trị AWS IAM để tạo OIDC provider, role trust relationship và permission policy.
- Một repository Bitbucket Cloud đã bật Pipelines.
- Một branch `main` có thể chạy build/test.
- Hai deployment environments: Staging và Production.
- Hai tài nguyên đích riêng biệt, ví dụ bucket `orders-staging` và `orders-production`.
- Một nhóm người dùng giả lập Developers và Release Managers.

**Deployment permissions tùy chỉnh trong Bitbucket Cloud yêu cầu Premium plan.** Người dùng cần ít nhất Repository Write để chạy pipeline; danh sách deployment permissions bổ sung quyền kiểm soát người nào được deploy vào environment. Nếu workspace không có tính năng này, dùng cơ chế admin-only deployment hiện có hoặc quy trình phê duyệt tương đương, đồng thời vẫn giữ AWS IAM trust policy độc lập.

### 3.2. Quy ước placeholder

| Placeholder | Thay bằng |
| --- | --- |
| `<WORKSPACE_SLUG>` | Workspace slug trong URL OIDC issuer. |
| `<WORKSPACE_UUID>` | Workspace UUID trong example token payload. |
| `<REPOSITORY_UUID>` | Repository UUID, giữ nguyên dấu ngoặc nhọn nếu giá trị hiển thị có chúng. |
| `<STAGING_ENV_UUID>` | UUID của deployment environment Staging. |
| `<PRODUCTION_ENV_UUID>` | UUID của deployment environment Production. |
| `<OIDC_ISSUER_URL>` | Identity provider URL hiển thị trong Bitbucket. |
| `<OIDC_AUDIENCE>` | Audience hiển thị trong Bitbucket. |
| `<AWS_ACCOUNT_ID>` | AWS account ID của sandbox. |
| `<STAGING_ROLE_ARN>` | ARN của IAM role Staging. |
| `<PRODUCTION_ROLE_ARN>` | ARN của IAM role Production. |

Không tự ghép UUID, issuer hoặc audience từ tên workspace. Sao chép các giá trị chính xác từ phần OpenID Connect của repository và example payload.

### 3.3. Không dùng credential dài hạn

OIDC giúp pipeline nhận temporary credentials qua federation. Không thêm `AWS_ACCESS_KEY_ID` hoặc `AWS_SECRET_ACCESS_KEY` dài hạn vào YAML, commit, artifacts hay log. Nếu repository trước đây đã lưu các khóa này, hãy revoke/rotate chúng theo quy trình quản lý secrets sau khi xác nhận các consumer khác đã được chuyển.

## 4. Tạo deployment environments trong Bitbucket

### 4.1. Mở phần Deployments

1. Mở repository `orders-api`.
2. Chọn menu More actions (…) cạnh tên repository.
3. Mở **Settings → Pipelines → Deployments**.
4. Xác nhận có các environments `Staging` và `Production`.
5. Nếu chưa có, tạo environment và chọn đúng loại Staging hoặc Production.
6. Ghi lại tên environment dùng trong YAML.

Khi bật Pipelines, Bitbucket Cloud thường tạo sẵn các environment cơ bản Test, Staging và Production. Có thể đổi tên hoặc tạo thêm environment theo nhu cầu. Trong YAML, trường `deployment` phải tham chiếu đúng tên environment đã cấu hình; các tên mặc định thường được dùng là `test`, `staging` và `production`.

### 4.2. Thiết lập branch restrictions

Nếu plan hỗ trợ environment branch restrictions:

- Staging: cho phép branch `main` hoặc branch tích hợp đã được nhóm chọn.
- Production: chỉ cho phép `main`.
- Không cho branch feature hoặc pull request branch triển khai thẳng Production.

Branch restriction ở deployment environment là một lớp kiểm soát bổ sung. YAML chỉ khai báo pipeline cho `main` cũng chưa thay thế việc kiểm tra branch tại environment settings nếu tổ chức cần enforce ở phía Bitbucket.

### 4.3. Thiết lập Deployment permissions cho Production

Với Premium plan:

1. Chọn environment **Production** trong Deployments settings.
2. Mở phần **Deployment permissions**.
3. Chọn cho phép các user/group được chỉ định deploy.
4. Thêm nhóm `release-managers`.
5. Xác nhận và lưu.
6. Kiểm tra Developers không nằm trong allowlist Production.
7. Giữ Staging theo chính sách phù hợp; có thể để pipeline tự động triển khai nếu môi trường không cần phê duyệt người dùng.

Các giới hạn cần nhớ:

- Mỗi environment hỗ trợ tối đa 100 users và groups cộng lại.
- Có thể dùng admin-only deployment behavior hiện có hoặc custom deployment permissions; không kết hợp hai chế độ như hai allowlist độc lập.
- User chỉ có Read access dù được thêm vào permission list vẫn không thể trigger deployment; cần ít nhất Write access trên repository.
- Khi cấu hình deployment permissions, scheduled hoặc automatically triggered deployments tới environment đó cũng có thể bị halt/pause và yêu cầu một user được phép resume.

Điểm cuối rất quan trọng trong bài lab: nếu Production được bảo vệ bằng deployment permissions, pipeline tự động có thể dừng tại Production gate. Đây là hành vi bảo vệ, không nhất thiết là lỗi YAML hoặc OIDC.

## 5. Lấy OIDC issuer, audience và UUID

### 5.1. Mở trang OpenID Connect

1. Mở repository trong Bitbucket Cloud.
2. Chọn More actions (…) → **Settings**.
3. Trong Pipelines, mở **OpenID Connect**.
4. Sao chép **Identity provider URL**.
5. Sao chép **Audience**.
6. Chọn deployment environment trong danh sách để xem example payload tương ứng.
7. Ghi lại repository UUID, workspace UUID và environment UUID từ payload.

Atlassian hiển thị các UUID ngay dưới phần Example payload để dùng cấu hình resource server. Nếu chọn environment khác nhau, payload phản ánh environment tương ứng. Dùng Staging payload để lấy Staging UUID và Production payload để lấy Production UUID.

### 5.2. Hiểu các OIDC claims quan trọng

Ví dụ payload rút gọn:

```json
{
  "sub": "{REPOSITORY_UUID}:{ENVIRONMENT_UUID}:{STEP_UUID}",
  "aud": "ari:cloud:bitbucket::workspace/WORKSPACE_UUID",
  "iss": "https://api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc",
  "repositoryUuid": "{REPOSITORY_UUID}",
  "workspaceUuid": "{WORKSPACE_UUID}",
  "deploymentEnvironment": "production",
  "branchName": "main",
  "stepUuid": "{STEP_UUID}"
}
```

Payload trên là ví dụ đã rút gọn; token thực có thêm claims và giá trị thật. Đặc biệt:

- `iss`: identity provider URL.
- `aud`: audience của token.
- `repositoryUuid`: UUID repository.
- `workspaceUuid`: UUID workspace.
- `deploymentEnvironment`: tên environment.
- `branchName`: branch của pipeline.
- `sub`: subject được AWS dùng trong trust policy.

Theo cấu trúc Atlassian mô tả, `sub` có dạng:

```text
{REPOSITORY_UUID}[:{ENVIRONMENT_UUID}]:{STEP_UUID}
```

Nếu step không được gắn deployment environment, phần Environment UUID không xuất hiện. Vì vậy, để role AWS giới hạn theo Production, step phải có `deployment: production`; chỉ bật `oidc: true` mà không gắn environment thì chưa tạo được subject theo environment mong muốn.

### 5.3. Bảo vệ token

OIDC token là bearer credential trong thời gian hiệu lực. Không:

- In `BITBUCKET_STEP_OIDC_TOKEN` ra log.
- Lưu token vào artifact hoặc cache.
- Commit token vào Git.
- Dán token thật vào website decode JWT công cộng.
- Gửi token trong ticket/chat.

Nếu cần kiểm tra claims, dùng Example payload trong Bitbucket hoặc công cụ nội bộ đã được phê duyệt. Không cần lộ token thật để kiểm tra cấu hình role.

## 6. Tạo AWS OIDC identity provider

### 6.1. Thêm provider trong IAM

1. Đăng nhập AWS console bằng administrator được ủy quyền.
2. Mở **IAM → Identity providers**.
3. Chọn **Add provider**.
4. Chọn loại provider **OpenID Connect**.
5. Dán Provider URL đã sao chép từ Bitbucket.
6. Dán Audience chính xác từ Bitbucket.
7. Hoàn tất tạo provider.
8. Xác nhận provider URL và audience hiển thị đúng.

Không tự nhập issuer theo trí nhớ hoặc dùng audience của một repository/workspace khác. Nếu OIDC provider đã tồn tại, kiểm tra nó có đúng issuer và audience của workspace/repository hiện tại không trước khi tái sử dụng.

### 6.2. Xác minh provider

Đối chiếu:

| Giá trị AWS | Nguồn Bitbucket |
| --- | --- |
| Provider URL | Identity provider URL |
| Client ID/Audience | Audience |
| Workspace path trong provider ARN | Workspace slug trong issuer URL |
| Repository UUID | Example payload |
| Environment UUID | Example payload của Staging/Production |

AWS phải tin đúng issuer và audience. Chỉ một ký tự khác cũng có thể làm `AssumeRoleWithWebIdentity` bị AccessDenied.

## 7. Tạo hai IAM roles riêng

### 7.1. Vì sao tách role?

Tạo:

- `BitbucketOrdersStagingDeployRole`: chỉ thao tác trên tài nguyên Staging.
- `BitbucketOrdersProductionDeployRole`: chỉ thao tác trên tài nguyên Production.

Tách role giúp:

- Token Staging không thể nhận role Production.
- IAM permissions của staging có thể rộng hơn hoặc khác production theo nhu cầu nhưng vẫn bị giới hạn.
- CloudTrail cho biết role nào được assume.
- Có thể thu hồi hoặc sửa quyền Production mà không ảnh hưởng staging.

Không dùng chung một role có quyền AdministratorAccess cho cả hai environment. IAM permission policy phải giới hạn đúng resource ARN và actions cần thiết, ví dụ chỉ upload object vào một bucket hoặc cập nhật một stack đã chỉ định.

### 7.2. Permission policy Staging

Ví dụ một role triển khai nội dung tĩnh chỉ cần ghi vào bucket Staging:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::orders-staging"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::orders-staging/*"
    }
  ]
}
```

Đây là policy minh họa cho một use-case S3 đơn giản. Nếu deployment cần CloudFormation, ECS, ECR, Lambda hoặc dịch vụ khác, chỉ thêm actions và resource cụ thể cần thiết; không gắn quyền quản trị toàn account.

### 7.3. Permission policy Production

Production role dùng tài nguyên riêng:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::orders-production"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::orders-production/*"
    }
  ]
}
```

Không gắn quyền truy cập bucket Staging vào Production role trừ khi có yêu cầu rõ ràng. Nếu production cần rollback artifact, giới hạn quyền đọc artifact repository/bucket đúng phạm vi.

## 8. Giới hạn role bằng OIDC trust policy

### 8.1. Tại sao phải kiểm tra cả audience và subject?

- **aud** xác định token được phát hành cho audience/resource server nào.
- **sub** xác định subject cụ thể của token; Bitbucket Cloud tạo subject có repository UUID và, nếu step gắn environment, environment UUID.
- AWS chỉ cho assume role khi token hợp lệ và mọi điều kiện trong trust policy đều thỏa mãn.

Không để trust policy chỉ tin toàn workspace nếu role có quyền Production. Atlassian lưu ý trust policy ban đầu có thể cho mọi repository trong workspace assume role; cần giới hạn thêm **sub** để chỉ chấp nhận repository/environment mong muốn.

### 8.2. Trust policy cho Staging

Ví dụ trust relationship cho Staging role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:aud": "<OIDC_AUDIENCE>"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:sub": "<REPOSITORY_UUID>:<STAGING_ENV_UUID>:*"
        }
      }
    }
  ]
}
```

Thay các placeholder bằng giá trị thật. Với REPOSITORY_UUID và STAGING_ENV_UUID, dùng nguyên giá trị từ example payload, kể cả dấu ngoặc nhọn UUID nếu có. Phần wildcard cuối cho phép step UUID thay đổi giữa các lần chạy nhưng vẫn giữ nguyên repository và environment.

### 8.3. Trust policy cho Production

Production role dùng cùng issuer và audience, nhưng thay environment UUID bằng UUID Production:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:aud": "<OIDC_AUDIENCE>"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/<WORKSPACE_SLUG>/pipelines-config/identity/oidc:sub": "<REPOSITORY_UUID>:<PRODUCTION_ENV_UUID>:*"
        }
      }
    }
  ]
}
```

Hai role phải có hai subject pattern khác nhau. Nếu lấy token Staging và gọi assume Production role, subject có Staging UUID nên không match Production trust policy.

### 8.4. Hiểu giới hạn của subject

Subject cho phép giới hạn repository và deployment environment. Không nên giả định AWS có thể dùng mọi claim hiển thị trong payload như branchName hoặc deploymentEnvironment làm condition key. Atlassian mô tả AWS chỉ hỗ trợ một tập claim nhất định trong trust policy và tạo subject để đưa repository/environment identity vào trường AWS có thể kiểm tra.

Vì vậy:

- Dùng AWS trust policy để giới hạn repository + environment.
- Dùng Bitbucket environment branch restrictions để giới hạn branch.
- Dùng Bitbucket Deployment permissions để giới hạn người được trigger/resume.
- Dùng AWS permission policy để giới hạn actions/resources sau khi assume role.

Nếu repository được chuyển workspace, environment bị xóa/tạo lại hoặc OIDC provider thay đổi, hãy lấy lại UUID/issuer/audience và cập nhật trust policy. Không dựa vào UUID cũ sau khi identity resource đã thay đổi.

## 9. Cấu hình pipeline YAML

### 9.1. Chuẩn bị deployment variables

Trong **Repository settings → Pipelines → Deployments**, chọn từng environment và tạo variables:

| Environment | Variable | Ví dụ giá trị |
| --- | --- | --- |
| Staging | AWS_STAGING_ROLE_ARN | ARN của Staging IAM role |
| Staging | AWS_REGION | ap-southeast-1 |
| Staging | STAGING_BUCKET | orders-staging |
| Production | AWS_PRODUCTION_ROLE_ARN | ARN của Production IAM role |
| Production | AWS_REGION | ap-southeast-1 |
| Production | PRODUCTION_BUCKET | orders-production |

Deployment variables chỉ có sẵn trong step/stage gắn với environment tương ứng. Chúng override repository và workspace variables. Không tạo cùng tên role ARN ở workspace level nếu muốn tách role Staging và Production rõ ràng.

### 9.2. Ví dụ bitbucket-pipelines.yml

Ví dụ sau:

- Chỉ chạy release flow khi có push vào main.
- Build/test tạo artifact dist/.
- Deploy Staging tự động qua OIDC.
- Deploy Production là manual step, cũng dùng OIDC nhưng nhận role khác.

```yaml
image: amazon/aws-cli:latest

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          image: node:20
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            - dist/**

      - step:
          name: Deploy to Staging
          deployment: staging
          oidc: true
          script:
            - |
              set -eu
              umask 077
              token_file="$(mktemp)"
              trap 'rm -f "$token_file"' EXIT
              printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$token_file"
              export AWS_ROLE_ARN="$AWS_STAGING_ROLE_ARN"
              export AWS_WEB_IDENTITY_TOKEN_FILE="$token_file"
              export AWS_ROLE_SESSION_NAME="bb-staging-$BITBUCKET_BUILD_NUMBER"
              export AWS_DEFAULT_REGION="$AWS_REGION"
              aws sts get-caller-identity
              aws s3 sync dist/ "s3://$STAGING_BUCKET/"

      - step:
          name: Deploy to Production
          deployment: production
          trigger: manual
          oidc: true
          script:
            - |
              set -eu
              umask 077
              token_file="$(mktemp)"
              trap 'rm -f "$token_file"' EXIT
              printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$token_file"
              export AWS_ROLE_ARN="$AWS_PRODUCTION_ROLE_ARN"
              export AWS_WEB_IDENTITY_TOKEN_FILE="$token_file"
              export AWS_ROLE_SESSION_NAME="bb-production-$BITBUCKET_BUILD_NUMBER"
              export AWS_DEFAULT_REGION="$AWS_REGION"
              aws sts get-caller-identity
              aws s3 sync dist/ "s3://$PRODUCTION_BUCKET/"
```

Đây là skeleton để luyện luồng; thay npm commands và deploy command theo ứng dụng. amazon/aws-cli:latest chỉ để minh họa; ở môi trường thật hãy pin image tag/digest đã được kiểm tra và quản lý nâng cấp image có kiểm soát.

### 9.3. Vì sao step cần cả deployment và oidc?

- deployment: staging hoặc deployment: production gắn step vào deployment environment và cho Bitbucket cấp deployment variables/metadata tương ứng.
- oidc: true bật OIDC cho step và tạo biến BITBUCKET_STEP_OIDC_TOKEN.
- Khi step có deployment environment, subject token có environment UUID để AWS trust policy phân biệt Staging và Production.
- trigger: manual yêu cầu người dùng chủ động chạy Production step sau khi Staging hoàn tất.

Nếu bỏ deployment, AWS token không có environment UUID trong subject; Production trust policy ở phần 8 sẽ không match. Nếu bỏ oidc: true, biến token không được cấp và AWS CLI không thể assume role theo luồng này.

### 9.4. Vì sao tạo token file tạm?

AWS CLI hỗ trợ web identity thông qua các biến:

- AWS_ROLE_ARN
- AWS_WEB_IDENTITY_TOKEN_FILE
- AWS_ROLE_SESSION_NAME
- AWS_DEFAULT_REGION

Pipeline ghi token vào file tạm với quyền file hạn chế (umask 077), để AWS CLI đọc token, sau đó xóa file khi step kết thúc. Không in token ra log và không upload file token thành artifact.

aws sts get-caller-identity là bước kiểm tra danh tính role đã được assume. Đối chiếu ARN trả về với role Staging hoặc Production mong đợi trước khi gọi lệnh triển khai.

## 10. Kiểm tra quyền deploy Production trong Bitbucket

### 10.1. Kiểm tra user/group allowlist

Trong **Repository settings → Pipelines → Deployments → Production**:

1. Xác nhận Deployment permissions đang bật.
2. Xác nhận nhóm release-managers nằm trong danh sách.
3. Xác nhận nhóm Developers không có trong danh sách.
4. Xác nhận người thực hành có Repository Write nếu cần chạy pipeline.
5. Kiểm tra branch restriction của environment chỉ cho phép main.

Deployment permissions là lớp kiểm soát người dùng. Nó không thay đổi IAM trust policy và không tự giới hạn quyền AWS role.

### 10.2. Thử với user được phép

1. Merge một PR đã qua review vào main.
2. Chờ build/test và Staging deployment hoàn tất.
3. Mở Production manual step.
4. Đăng nhập bằng thành viên release-managers.
5. Chọn Run/Resume theo trạng thái pipeline.
6. Xác nhận production step được tiếp tục.
7. Xác nhận aws sts get-caller-identity trả về Production role ARN.

### 10.3. Thử với user không được phép

1. Dùng một user Developers không thuộc allowlist Production.
2. Mở cùng pipeline và thử tiếp tục Production step.
3. Xác nhận Bitbucket không cho user đó trigger/resume deployment.
4. Ghi lại trạng thái blocked/paused và tên environment.
5. Không thêm user vào allowlist chỉ để làm cho bài lab pass.

Nếu Deployment permissions được cấu hình, automated/scheduled deployments cũng có thể bị pause và yêu cầu user được phép resume. Đây là hành vi đã được Atlassian mô tả; phân biệt nó với lỗi AWS AccessDenied.

## 11. Kiểm tra quyền branch, PR và merge

### 11.1. Chỉ cho main triển khai

Thiết lập branch restrictions:

- Feature branches có thể push và mở PR theo policy của repository.
- main chỉ nhận thay đổi qua PR.
- PR cần approvals và build status pass theo merge checks.
- Production environment chỉ cho phép branch main triển khai.

Merge checks kiểm tra điều kiện của PR; deployment permissions kiểm tra ai được deploy; AWS trust policy kiểm tra token có được assume role. Không nhầm ba cơ chế này thành một policy duy nhất.

### 11.2. Positive và negative branch tests

- **Positive:** PR từ feature/login vào main có đủ approval/build status; merge thành công và pipeline staging chạy.
- **Negative:** cố gắng chạy Production từ feature/login; branch/environment restriction phải chặn.
- **Negative:** PR thiếu approval hoặc build fail; merge check phải ngăn merge theo cấu hình.

### 11.3. Không đặt AWS production role ở workspace variables

Không đặt Production role ARN hoặc production deploy secrets ở phạm vi workspace nếu không cần thiết. Đặt role ARN và bucket ở Deployment variables của Production environment; tránh để step không gắn Production environment truy cập các biến này.

## 12. Thực hiện bài lab theo từng giai đoạn

### Giai đoạn A — Chuẩn bị Bitbucket

1. Bật Pipelines cho repository.
2. Xác nhận bitbucket-pipelines.yml nằm ở root.
3. Tạo Staging và Production environments.
4. Thiết lập branch restriction để Production chỉ nhận main.
5. Thêm nhóm release-managers vào Production deployment permissions nếu dùng Premium.
6. Tạo deployment variables riêng cho từng environment.

**Checkpoint A:** Có thể xem hai environment và phân biệt variables của Staging/Production.

### Giai đoạn B — Cấu hình OIDC/AWS

1. Mở OpenID Connect settings trong Bitbucket.
2. Sao chép issuer URL và audience.
3. Ghi lại repository UUID, Staging UUID và Production UUID từ example payload.
4. Tạo AWS IAM OIDC provider.
5. Tạo Staging role với Staging trust policy và S3 permissions tối thiểu.
6. Tạo Production role với Production trust policy và Production permissions tối thiểu.
7. Ghi hai role ARN vào deployment variables đúng environment.

**Checkpoint B:** Staging và Production có hai IAM role riêng; hai subject patterns khác nhau ở Environment UUID.

### Giai đoạn C — Cấu hình pipeline

1. Thêm build/test step.
2. Thêm Staging deployment step có deployment: staging và oidc: true.
3. Thêm Production step có deployment: production, trigger: manual và oidc: true.
4. Commit YAML lên branch thử nghiệm hoặc main theo quy trình review.
5. Xác nhận YAML được Bitbucket validator chấp nhận.

**Checkpoint C:** Pipeline hiển thị Staging và Production theo đúng thứ tự; Production là manual step.

### Giai đoạn D — Chạy staging

1. Merge thay đổi vào main.
2. Quan sát build/test.
3. Quan sát Staging deployment.
4. Mở log và xác nhận không có token value.
5. Kiểm tra aws sts get-caller-identity trả về Staging role.
6. Kiểm tra nội dung đích Staging được cập nhật.

**Checkpoint D:** Staging deployment pass và CloudTrail ghi nhận assume role Staging.

### Giai đoạn E — Kiểm tra Production

1. Dùng user không được phép thử resume Production; xác nhận bị chặn.
2. Dùng user release-managers thử resume.
3. Xác nhận Production step assume Production role.
4. Xác nhận AWS role chỉ ghi vào Production resource.
5. Thử dùng Staging token/subject với Production trust policy trong môi trường kiểm thử IAM; xác nhận bị AccessDenied.

**Checkpoint E:** Bitbucket chặn user không đủ quyền; AWS chặn token sai environment; Production deployment thành công với user/branch/role hợp lệ.

## 13. Chẩn đoán lỗi OIDC và quyền Production

### 13.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không có biến BITBUCKET_STEP_OIDC_TOKEN. | Step thiếu oidc: true hoặc đang dùng CI không phải Bitbucket Cloud Pipelines. | Kiểm tra đúng sản phẩm và OIDC option trên step. |
| AWS báo AccessDenied khi AssumeRoleWithWebIdentity. | Trust policy không match issuer, audience hoặc subject. | So sánh issuer URL, aud và sub với OIDC settings/example payload. |
| Staging assume được role nhưng Production bị từ chối. | Production UUID sai, subject pattern dùng nhầm Staging UUID hoặc step thiếu deployment: production. | Chọn đúng Production payload; kiểm tra deployment field và trust policy. |
| Cả Staging và Production đều bị từ chối. | AWS OIDC provider sai URL/audience hoặc provider ARN trong Principal sai. | Đối chiếu provider URL, audience, workspace slug và AWS account ID. |
| Token hợp lệ nhưng role không có quyền deploy. | IAM permission policy thiếu action hoặc resource ARN không đúng. | Kiểm tra role policy và bucket/stack ARN. |
| aws sts get-caller-identity trả role khác mong đợi. | AWS_ROLE_ARN bị override hoặc biến deployment sai scope. | Kiểm tra Deployment variables, Repository variables và Workspace variables. |
| Production step không cho chạy/resume. | User không thuộc deployment allowlist hoặc branch không được phép. | Kiểm tra Deployment permissions, Repository Write và branch restrictions. |
| Pipeline dừng tại Production dù được trigger tự động. | Deployment permissions tạm dừng automated/scheduled deployment để chờ người được phép resume. | Xác minh behavior của permission gate; user được phép tiếp tục. |
| AWS CLI không tìm thấy credentials. | AWS_WEB_IDENTITY_TOKEN_FILE không tồn tại/không đọc được hoặc role env vars thiếu. | Kiểm tra file tạm, quyền file, AWS_ROLE_ARN và AWS_DEFAULT_REGION. |
| Token hết hạn giữa deployment. | Step chạy quá lâu hoặc token không còn hợp lệ khi gọi STS. | Rút ngắn step; yêu cầu token mới bằng step mới nếu cần. |
| Pipeline dùng nhầm bucket. | Deployment variables bị thiếu hoặc cùng tên bị override. | Xem variable scope/precedence và kiểm tra bucket trước lệnh ghi. |
| Production role được assume từ branch ngoài dự kiến. | Branch/environment gate chưa được cấu hình hoặc pipeline YAML có deployment step ở branch khác. | Hạn chế environment theo branch và chỉ khai báo Production deployment trong branch được duyệt. |

### 13.2. Phân biệt lỗi Bitbucket và lỗi AWS

| Lỗi | Lớp phát sinh | Dấu hiệu |
| --- | --- | --- |
| User không được trigger/resume | Bitbucket Deployment permissions | Pipeline step bị blocked/paused trước khi chạy script. |
| Branch không được deploy | Bitbucket environment branch restriction | Deployment step không được phép chạy từ branch đó. |
| Không có OIDC token | Pipeline step config/runtime | Biến BITBUCKET_STEP_OIDC_TOKEN không tồn tại. |
| AssumeRoleWithWebIdentity AccessDenied | AWS trust policy | AWS STS từ chối token trước khi cấp credentials. |
| AccessDenied khi gọi S3/CloudFormation | AWS permission policy hoặc resource policy | Role đã được assume nhưng API thao tác tài nguyên bị từ chối. |

Không sửa IAM permission policy nếu lỗi thực tế là Bitbucket chưa cho user resume deployment. Không thêm user vào allowlist nếu AWS đang từ chối subject sai environment.

### 13.3. Checklist kiểm tra OIDC claim

1. Mở Bitbucket Repository settings → Pipelines → OpenID Connect.
2. Xác nhận issuer URL và audience.
3. Chọn đúng deployment environment trong danh sách.
4. Ghi repository UUID và environment UUID từ Example payload.
5. Xác nhận step YAML có đúng deployment name.
6. Xác nhận oidc: true ở chính step gọi AWS.
7. Đối chiếu subject pattern trong AWS trust policy.
8. Xác nhận role ARN trong deployment variable đúng environment.
9. Chạy lại trên sandbox và kiểm tra caller identity.

Không dán token thật vào log để debug. UUID, issuer và audience từ Example payload đủ để đối chiếu cấu hình.

## 14. Audit và bằng chứng triển khai

### 14.1. Bằng chứng phía Bitbucket

Lưu:

- Repository, branch và commit SHA.
- Pull request URL, reviewer/approvals và merge check result.
- Pipeline run URL và step name.
- Deployment environment và trạng thái Staging/Production.
- User đã trigger/resume Production.
- Deployment variables name và scope; không lưu giá trị secret vào change record.
- Kết quả branch/environment restriction.

### 14.2. Bằng chứng phía AWS

Lưu:

- IAM OIDC provider URL và audience.
- Role ARN của Staging/Production.
- Trust policy version đã triển khai.
- Permission policy và resource ARN được phép truy cập.
- CloudTrail event liên quan tới AssumeRoleWithWebIdentity.
- Role session name và caller identity.
- Thời gian assume role và deployment.
- Kết quả kiểm tra tài nguyên sau deployment.

AWS STS trả về temporary credentials; CloudTrail có thể ghi nhận subject của web identity token. Trong bài lab, subject dùng UUID của workspace/repository/environment/step, không đưa dữ liệu cá nhân vào token hoặc session name.

### 14.3. Change record mẫu

```yaml
change:
  repository: orders-api
  branch: main
  commit: "<COMMIT_SHA>"
  deployment:
    staging:
      environment: staging
      role: "<STAGING_ROLE_ARN>"
      result: pass
      caller_identity_verified: true
    production:
      environment: production
      role: "<PRODUCTION_ROLE_ARN>"
      approval_group: release-managers
      result: pass
      caller_identity_verified: true
  negative_tests:
    unauthorized_user: blocked_by_bitbucket
    staging_subject_to_production_role: denied_by_aws
    non_main_branch_to_production: blocked_by_branch_policy
  rollback:
    tested: true
    owner: platform-on-call
```

Đây là record giả định để luyện tập. Trong môi trường thật, dùng commit, run URL, event ID và người phê duyệt của deployment tương ứng.

## 15. Rollback và phục hồi

### 15.1. Rollback Staging

Nếu Staging deploy lỗi:

1. Dừng bước tiếp theo; không tiếp tục Production.
2. Lưu pipeline logs và caller identity.
3. Khôi phục artifact hoặc cấu hình Staging về phiên bản trước theo runbook.
4. Chạy smoke tests.
5. Ghi nhận nguyên nhân và tạo PR sửa lỗi.

### 15.2. Rollback Production

Nếu Production deploy lỗi:

1. Kích hoạt incident/change procedure của tổ chức.
2. Dùng role Production đã được phê duyệt để rollback theo runbook.
3. Xác minh version đang chạy và health checks.
4. Kiểm tra log, metric và CloudTrail.
5. Thông báo cho owner theo quy trình nội bộ.
6. Khóa tiếp các lần deploy cho tới khi có quyết định tiếp tục.

Không dùng Staging role để rollback Production. Production role chỉ được dùng qua environment Production và user/group được phép.

### 15.3. Khi cần thu hồi quyền

Nếu nghi ngờ role hoặc pipeline bị sử dụng sai:

- Thu hồi hoặc sửa trust policy để chặn repository/environment không còn hợp lệ.
- Gỡ user/group khỏi Production deployment permissions.
- Thu hồi token/credential dài hạn nếu còn tồn tại ở nơi khác.
- Kiểm tra CloudTrail để xác định các role session và actions đã thực hiện.
- Xoay các secret ứng dụng có nguy cơ bị lộ.
- Lưu bằng chứng trước khi xóa log hoặc thay đổi cấu hình.

## 16. Ma trận kiểm thử nghiệm thu

| ID | Kịch bản | Kết quả mong đợi | Lớp được kiểm tra |
| --- | --- | --- | --- |
| O01 | Pipeline step có oidc: true và deployment: staging. | Có OIDC token và subject chứa Staging UUID. | Bitbucket OIDC |
| O02 | Staging token assume Staging role. | STS trả temporary credentials. | AWS trust policy |
| O03 | Staging role ghi vào staging bucket. | Thao tác được cho phép. | AWS permission policy |
| O04 | Staging role ghi vào production bucket. | AccessDenied. | AWS permission policy |
| O05 | Production step dùng Production UUID. | Subject match Production role trust policy. | Bitbucket OIDC/AWS |
| O06 | Staging subject thử assume Production role. | AccessDenied. | AWS trust policy |
| O07 | Token từ repository khác thử assume Production role. | AccessDenied. | AWS trust policy |
| O08 | User Developers thử resume Production. | Bitbucket chặn. | Deployment permissions |
| O09 | User release-managers resume Production. | Bitbucket cho tiếp tục nếu các điều kiện khác đạt. | Deployment permissions |
| O10 | Branch feature thử deploy Production. | Branch/environment restriction chặn. | Bitbucket branch policy |
| O11 | PR thiếu approval/build check. | Không merge theo policy. | Merge checks |
| O12 | AWS_ROLE_ARN trỏ nhầm Staging role trong Production step. | Caller identity không đúng expected; test fail. | Deployment variables |
| O13 | OIDC option bị bỏ khỏi step. | Không có token; assume role thất bại. | Pipeline YAML |
| O14 | Audience sai trong AWS provider/trust policy. | STS từ chối token. | OIDC provider |
| O15 | Environment bị tạo lại và UUID thay đổi. | Trust policy cũ không match; cần cập nhật UUID. | Identity lifecycle |
| O16 | Production deployment permission pause automated step. | Step chờ user được phép resume. | Bitbucket deployment gate |

**Điều kiện nghiệm thu:** O01–O16 có kết quả và bằng chứng. Các negative tests O04, O06, O07, O08, O10, O11, O13 và O14 phải bị từ chối đúng lớp kiểm soát; không đánh dấu đạt nếu chỉ có pipeline xanh mà chưa chứng minh các trường hợp bị cấm.

## 17. Checklist trước khi bật Production

**Bitbucket repository và pipeline**

- [ ] Repository là Bitbucket Cloud và Pipelines đã bật.
- [ ] File `bitbucket-pipelines.yml` nằm ở root của branch được dùng.
- [ ] Build/test và PR merge checks hoạt động.
- [ ] Staging/Production environments tồn tại và đúng tên.
- [ ] Deployment steps khai báo đúng environment.
- [ ] OIDC được bật trên từng step cần gọi AWS.
- [ ] Production step là manual hoặc có approval gate tương đương.

**OIDC identity**

- [ ] Identity Provider URL được sao chép từ Bitbucket.
- [ ] Audience được sao chép chính xác.
- [ ] Workspace UUID và Repository UUID được ghi lại.
- [ ] Staging Environment UUID và Production Environment UUID được phân biệt.
- [ ] AWS OIDC provider dùng đúng issuer/audience.
- [ ] Staging và Production có trust policy riêng.
- [ ] Subject pattern giới hạn đúng repository và environment.
- [ ] Không dùng token thật trong log, artifacts, cache hoặc ticket.

**AWS IAM**

- [ ] Staging role chỉ có quyền trên tài nguyên Staging.
- [ ] Production role chỉ có quyền trên tài nguyên Production.
- [ ] Không dùng AdministratorAccess cho pipeline deployment.
- [ ] Role trust policy giới hạn đúng audience và subject.
- [ ] Caller identity được xác minh trước lệnh deploy.
- [ ] CloudTrail có thể truy vết AssumeRoleWithWebIdentity.
- [ ] Role session name có thể liên kết với pipeline run/build number.

**Production permissions**

- [ ] Production environment chỉ cho branch được phê duyệt.
- [ ] Production Deployment permissions chỉ có nhóm/user được phép.
- [ ] User có ít nhất Repository Write để chạy pipeline.
- [ ] Nhóm Developers không thể trigger/resume Production.
- [ ] Nhóm Release Managers có thể tiếp tục deployment khi được phê duyệt.
- [ ] Đã hiểu scheduled/automated deployment có thể pause khi custom permissions được bật.

**Kiểm thử và rollback**

- [ ] Staging deploy thành công.
- [ ] Production deploy thành công bằng user được phép.
- [ ] User không được phép bị Bitbucket chặn.
- [ ] Staging subject không assume được Production role.
- [ ] Repository khác không assume được Production role.
- [ ] Branch không được phép không thể deploy Production.
- [ ] Rollback runbook đã được thử trên sandbox.
- [ ] Có owner trực và change record trước cutover.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** OIDC giải quyết vấn đề gì khi pipeline cần truy cập AWS?  
**Đáp án:** Cho phép pipeline dùng token định danh ngắn hạn để assume IAM role, không cần lưu AWS access key dài hạn trong Bitbucket.

**Câu 2.** File YAML cần khai báo gì để một step nhận OIDC token?  
**Đáp án:** Khai báo `oidc: true` trong chính step cần truy cập resource server.

**Câu 3.** Token của Bitbucket Pipelines được cung cấp qua biến nào?  
**Đáp án:** `BITBUCKET_STEP_OIDC_TOKEN`.

**Câu 4.** Lấy Identity Provider URL và Audience ở đâu?  
**Đáp án:** Repository settings → Pipelines → OpenID Connect.

**Câu 5.** Vì sao cần chọn deployment environment khi lấy example payload?  
**Đáp án:** Để xác định Environment UUID tương ứng; UUID này xuất hiện trong subject khi step gắn với deployment environment.

**Câu 6.** Subject của Bitbucket OIDC token có cấu trúc tổng quát nào?  
**Đáp án:** Repository UUID, optional Environment UUID và Step UUID.

**Câu 7.** Vì sao nên tạo hai IAM roles riêng cho Staging và Production?  
**Đáp án:** Để tách quyền tài nguyên, giới hạn token theo environment và thu hồi/quản lý quyền độc lập.

**Câu 8.** AWS trust policy nên kiểm tra claims nào?  
**Đáp án:** Audience để xác nhận đúng client/resource server và subject để giới hạn repository/environment.

**Câu 9.** Vì sao không chỉ giới hạn OIDC role theo workspace?  
**Đáp án:** Vì trust policy quá rộng có thể cho mọi repository trong workspace assume role; cần giới hạn thêm repository UUID và environment UUID.

**Câu 10.** Tại sao deployment step phải có cả deployment và oidc?  
**Đáp án:** deployment gắn step với environment để có UUID/variables tương ứng; oidc bật việc cấp OIDC token cho step.

**Câu 11.** Vì sao dùng token file tạm với umask 077?  
**Đáp án:** Để AWS CLI đọc token qua web identity file, giới hạn quyền đọc file và xóa file khi step kết thúc.

**Câu 12.** Có nên in BITBUCKET_STEP_OIDC_TOKEN ra log để debug không?  
**Đáp án:** Không. Đây là bearer token; dùng example payload và kiểm tra issuer/audience/UUID thay vì lộ token thật.

**Câu 13.** Deployment variables có thứ tự ưu tiên thế nào?  
**Đáp án:** Pipeline variables ưu tiên cao nhất, tiếp theo Deployment, Repository rồi Workspace variables.

**Câu 14.** Deployment permissions tùy chỉnh yêu cầu Bitbucket plan nào?  
**Đáp án:** Premium plan.

**Câu 15.** User có Read access nhưng được thêm vào Production deployment allowlist có thể deploy không?  
**Đáp án:** Không. User cần ít nhất Repository Write để chạy pipeline.

**Câu 16.** Deployment permissions có ảnh hưởng automated/scheduled deployment không?  
**Đáp án:** Có. Các deployment này có thể bị halt/pause và yêu cầu user được phép resume.

**Câu 17.** Deployment permissions khác branch restriction ở điểm nào?  
**Đáp án:** Deployment permissions kiểm soát người được deploy; branch restriction kiểm soát branch được phép deploy.

**Câu 18.** Nếu Bitbucket cho user resume Production nhưng AWS trả AccessDenied, cần kiểm tra gì?  
**Đáp án:** AWS OIDC provider, audience, subject pattern, environment UUID, role ARN và permission policy.

**Câu 19.** Nếu STS assume role thành công nhưng S3 trả AccessDenied, lỗi thường nằm ở đâu?  
**Đáp án:** IAM permission policy, resource ARN, bucket policy hoặc region, không phải bước xác thực OIDC ban đầu.

**Câu 20.** Bằng chứng tối thiểu để xác nhận Production gate an toàn là gì?  
**Đáp án:** User được phép deploy thành công; user không được phép bị Bitbucket chặn; token Staging/repository khác không assume được Production role; branch policy và AWS resource permissions đều được kiểm tra.

## 19. Ghi nhớ

Triển khai Staging qua OIDC giúp Bitbucket Pipelines nhận AWS temporary credentials mà không lưu access key dài hạn. Để AWS phân biệt hai môi trường, gắn mỗi deployment step với đúng environment và bật OIDC; subject của token khi đó chứa repository UUID, environment UUID và step UUID. Tạo IAM role riêng cho Staging/Production, kiểm tra audience và subject trong trust policy, rồi giới hạn permission policy theo tài nguyên tương ứng. Ở Bitbucket, bảo vệ Production bằng branch restriction, manual step và Deployment permissions cho nhóm release được duyệt. Bitbucket quyết định ai/branch nào được tiếp tục deployment; AWS quyết định token nào được assume role và role đó được làm gì. Nghiệm thu phải có cả positive tests và negative tests, xác minh caller identity, CloudTrail và rollback evidence.

### Tài liệu tham khảo chính thức

- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc): bật OIDC, lấy issuer/audience/UUID, claims và giới hạn quyền theo repository/environment.
- [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): tạo AWS OIDC provider, IAM role, cấu hình step và trust policy theo subject.
- [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): Premium requirement, user/group allowlist, repository Write prerequisite và behavior với automated deployments.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): environments, deployment variables, branch restrictions và thứ tự Test → Staging → Production.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): cấu hình oidc cho step và deployment environment.
- [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/): lỗi token, AWS environment variables và IAM role setup.
- [AWS — AssumeRoleWithWebIdentity API](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html): cách STS đổi OIDC token thành temporary credentials.
- [AWS — IAM and AWS STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html): dùng audience/subject condition keys trong IAM trust policy.
- [AWS — Request temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp_request.html): quy trình request temporary credentials qua OIDC provider.

