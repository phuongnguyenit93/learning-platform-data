# Giới hạn quan hệ tin cậy OIDC theo repository và môi trường

**OpenID Connect (OIDC)** cho phép một step của **Bitbucket Pipelines** chứng minh danh tính với hệ thống bên ngoài để nhận quyền truy cập **ngắn hạn**, thay vì phải lưu access key cloud sống lâu trong repository variables hoặc máy chủ runner. Tuy nhiên, **bật OIDC không tự giới hạn quyền**: nếu cloud IAM role chấp nhận mọi token do OIDC provider của cả workspace phát hành, một pipeline ở repository khác cũng có thể xin quyền mà role đó cấp. Tương tự, nếu chỉ giới hạn theo repository, một step dành cho thử nghiệm có thể được phép nhận vai trò triển khai production khi thiếu kiểm tra **deployment environment**.

Bài học thuộc chương **Triển khai** của mô-đun **`COLLABORATION_BITBUCKET`**. Trong bối cảnh cộng tác qua workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, self-hosted runner và bảo mật, mục tiêu là thiết kế **quan hệ tin cậy OIDC theo đúng repository và đúng môi trường triển khai**, bảo đảm *nguyên tắc ít quyền nhất* và kiểm thử được các trường hợp truy cập bị từ chối.

> **Phạm vi:** Tập trung vào **Bitbucket Cloud Pipelines OIDC** và dùng **AWS IAM/STS** làm ví dụ cụ thể. GCP Workload Identity Federation, Vault JWT auth và resource server khác có cơ chế ánh xạ claims riêng; không sao chép IAM JSON của AWS vào sản phẩm khác. Những account ID, workspace, UUID, bucket và role trong bài đều là dữ liệu **minh họa**, không phải cấu hình có thể dùng nguyên vẹn. Việc cấp quyền triển khai production phải theo phê duyệt và chính sách của tổ chức.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả luồng Bitbucket Pipelines tạo OIDC ID token, resource server xác minh token và cấp quyền tạm thời.
2. Phân biệt **issuer**, **audience**, **subject**, **repository UUID**, **deployment environment UUID**, **step UUID** và **tên branch**.
3. Giải thích vì sao AWS IAM role tin cậy một OIDC provider ở cấp workspace **chưa đủ** để chỉ cho phép một repository.
4. Thiết kế trust policy chỉ cho phép **một repository cụ thể** sử dụng role staging hoặc production.
5. Thu hẹp policy thêm một bước: role production chỉ nhận token của **deployment environment production** được xác định bằng UUID.
6. Phân biệt **role trust policy** (ai có thể assume role) với **role permission policy** (sau khi assume được phép làm gì).
7. Viết `bitbucket-pipelines.yml` có `oidc: true`, `deployment` và cách dùng credential ngắn hạn.
8. Hiểu giới hạn của ràng buộc theo `sub`: chính sách này **không tự chứng minh PR đã review**, branch được bảo vệ hay artifact đã được kiểm thử.
9. Kiểm thử positive/negative cases, xử lý `AccessDenied`, token hết hạn và cập nhật UUID/environment.
10. Bảo vệ runner, secret, pipeline logs và artifact khi triển khai.

## 2. OIDC giải quyết vấn đề gì trong CI/CD?

### 2.1. Trước OIDC: credential cố định

Cách tiếp cận cũ thường dùng:

~~~text
Bitbucket Pipelines variable:
  AWS_ACCESS_KEY_ID
  AWS_SECRET_ACCESS_KEY

Pipelines step --> dùng key --> AWS API
~~~

Vấn đề:
- Key có thể tồn tại nhiều tháng và cần xoay vòng thủ công.
- Nếu repo variable được cấp cho nhiều step, script của PR hoặc dependency bị thay đổi có thể cố đọc giá trị.
- Runner hoặc log có thể vô tình lưu credential.
- Một key có quyền rộng rất khó ràng buộc với một lần chạy, repository và môi trường cụ thể.
- Thu hồi key bị lộ có thể ảnh hưởng nhiều pipeline dùng chung.

### 2.2. Với OIDC: xác thực danh tính workload

~~~mermaid
sequenceDiagram
    participant P as "Bitbucket Pipelines step"
    participant O as "Bitbucket OIDC IdP"
    participant S as "AWS STS / Resource server"
    participant A as "AWS Resource"
    O->>P: "ID token cho step (JWT)"
    P->>S: "AssumeRoleWithWebIdentity + ID token"
    S->>S: "Xác minh chữ ký, iss, aud, sub, exp"
    alt "Đúng repository + environment"
        S-->>P: "Temporary role credentials"
        P->>A: "Gọi API trong quyền của role"
        A-->>P: "Kết quả thao tác"
    else "Sai ranh giới tin cậy"
        S-->>P: "AccessDenied / InvalidIdentityToken"
    end
~~~

Các bước quan trọng:
1. Pipeline step được cấu hình OIDC sẽ nhận **ID token** do Bitbucket phát hành.
2. Token là **JWT có chữ ký**, gồm claims mô tả issuer, audience, subject, thời gian và context.
3. AWS IAM đã đăng ký **Bitbucket OIDC provider** theo Identity provider URL và Audience tương ứng.
4. Step gọi **AWS STS AssumeRoleWithWebIdentity**; AWS xác minh token và trust relationship.
5. Nếu **mọi điều kiện trust policy** khớp, AWS phát credential tạm thời của IAM role.
6. Credential đó chỉ có những quyền mà role IAM được cấp; role có thể bị giới hạn tài nguyên và hành động cụ thể.
7. Credential hết hạn theo thời gian phiên role; không cần lưu access key AWS dài hạn trong Bitbucket.

**OIDC là cơ chế chứng minh danh tính, không phải cơ chế tự động cấp quyền.** Server bên ngoài mới quyết định token từ repository/environment nào được phép đổi lấy quyền gì.

Nguồn: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/).

## 3. Phân biệt issuer, audience, subject và các UUID

### 3.1. Claims thường gặp của ID token

Ví dụ mô tả payload JWT đã rút gọn; các UUID đều là giả lập:

~~~json
{
  "iss": "https://api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc",
  "aud": "ari:cloud:bitbucket::workspace/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "sub": "{11111111-1111-4111-8111-111111111111}:{22222222-2222-4222-8222-222222222222}:{33333333-3333-4333-8333-333333333333}",
  "repositoryUuid": "{11111111-1111-4111-8111-111111111111}",
  "workspaceUuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}",
  "deploymentEnvironment": "production",
  "branchName": "main",
  "stepUuid": "{33333333-3333-4333-8333-333333333333}",
  "pipelineUuid": "{44444444-4444-4444-8444-444444444444}",
  "iat": 1700000000,
  "exp": 1700001800
}
~~~

Đây là **payload minh họa** để học cú pháp, không phải token thật. Giá trị `iat`/`exp` chỉ minh họa timestamp; không phải thời điểm hiện tại. **Không** tạo token thực bằng cách copy JSON này: chữ ký JWT do Bitbucket OIDC provider phát hành và được resource server xác minh.

| Claim | Ý nghĩa | Vai trò trong trust |
| --- | --- | --- |
| **`iss`** | Địa chỉ OIDC issuer thuộc workspace Bitbucket. | Đăng ký đúng Identity provider trên resource server. |
| **`aud`** | Audience mà token hướng tới. | Phải khớp audience được provider/resource server chấp nhận. |
| **`sub`** | Subject của step, được Bitbucket tạo từ repository và có thể gồm environment UUID, step UUID. | **Chìa khóa chính** để giới hạn role AWS theo repository và environment. |
| **`repositoryUuid`** | UUID ổn định của repository theo Bitbucket. | Nhận diện repo; được đưa vào đầu `sub`. |
| **`workspaceUuid`** | UUID của workspace. | Nhận diện phạm vi issuer/audience. |
| **`deploymentEnvironment`** | Tên deployment environment như `production`. | Hữu ích kiểm tra thông tin, nhưng **không thay UUID trong `sub`** ở policy AWS minh họa. |
| **`branchName`** | Tên branch liên quan step. | Không mặc định khả dụng làm IAM condition key trong AWS. |
| **`stepUuid`** | UUID riêng của step. | Thành phần cuối của `sub`; thay đổi giữa các step. |
| **`pipelineUuid`** | UUID lần chạy pipeline. | Audit/correlation, không phải ranh giới environment trong policy mẫu. |
| **`iat` / `exp`** | Thời điểm cấp/hết hạn ID token. | Resource server phải xác minh tính hợp lệ thời gian. |

**Không lấy tên repository hoặc tên environment làm định danh duy nhất khi chính sách cần UUID.** Tên có thể đổi, trùng hoặc bị dùng ở context khác. UUID và issuer/audience là căn cứ ổn định hơn, nhưng **UUID vẫn phải được lấy từ đúng Bitbucket UI** chứ không đoán.

### 3.2. Hình thức của `sub`

Theo tài liệu Atlassian dành cho AWS, `sub` có mẫu:

~~~text
{REPOSITORY_UUID}[:{ENVIRONMENT_UUID}]:{STEP_UUID}
~~~

Dấu ngoặc vuông biểu thị phần **environment UUID là tùy chọn** — **không** phải ký tự thực sự trong JWT.

Hai trường hợp:

~~~text
# Step thông thường (không gắn deployment environment):
{REPO_UUID}:{STEP_UUID}

# Step được gắn deployment environment:
{REPO_UUID}:{ENVIRONMENT_UUID}:{STEP_UUID}
~~~

Ví dụ:

~~~text
# PR lint không phải deployment:
{11111111-1111-4111-8111-111111111111}:{33333333-3333-4333-8333-333333333333}

# Production deployment:
{11111111-1111-4111-8111-111111111111}:{22222222-2222-4222-8222-222222222222}:{33333333-3333-4333-8333-333333333333}
~~~

Chính **thành phần environment UUID ở giữa** giúp phân biệt production deployment step với build step bình thường hoặc staging deployment.

Nguồn: [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect, Using claims](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

### 3.3. Vì sao không khóa vào một step UUID cụ thể?

Step UUID có thể khác ở những lần chạy sau. Nếu role trust policy yêu cầu chính xác một step UUID của lần chạy đầu tiên, pipeline hợp lệ ở lần kế tiếp có thể bị từ chối. Vì vậy ví dụ AWS dùng:

~~~text
{REPO_UUID}:{ENVIRONMENT_UUID}:*
~~~

Trong đó:
- **Repo UUID phải chính xác**.
- **Environment UUID phải chính xác**.
- Dấu `*` chỉ wildcard cho **step UUID** ở cuối.

Đây là **nới lỏng có chủ đích**, không có nghĩa “bất cứ repository nào hoặc environment nào cũng được phép”. Tuy nhiên, nhiều step hợp lệ trong **cùng repository và cùng deployment environment** vẫn có thể khớp; vì thế phải bảo vệ quyền tạo/kích hoạt deployment step qua Bitbucket.

## 4. Xác định một quan hệ tin cậy OIDC an toàn

### 4.1. Quyết định cần trả lời trước khi cấu hình

| Câu hỏi | Ví dụ nhóm Payments | Ý nghĩa |
| --- | --- | --- |
| Nguồn token nào được tin? | Bitbucket OIDC provider của `acme-engineering`. | Chọn `iss` đúng workspace. |
| Token hướng tới ai? | Audience do Bitbucket cung cấp cho workspace. | Chọn `aud` khớp. |
| Repo nào được deploy? | Repository `payments-api` có UUID `{1111...}`. | Khóa phần đầu `sub`. |
| Môi trường nào? | Deployment `production` có UUID `{2222...}`. | Khóa phần giữa `sub`. |
| Step nào? | Bất kỳ step được cấp phép trong đúng deployment environment. | Wildcard chỉ step UUID cuối. |
| Được làm gì? | Ghi artifact tới đúng bucket/prefix release hoặc gọi deployment API đã chỉ định. | Dùng **role permission policy** riêng. |
| Ai có quyền phát động? | Nhóm release được phê duyệt, branch được bảo vệ. | Dùng Bitbucket deployment permissions, branch policy và quy trình review. |

**Không sử dụng duy nhất “role thuộc tài khoản AWS của công ty” để làm biện pháp bảo mật.** Phải giới hạn **ai được assume role** và **những quyền role có thể sử dụng**.

### 4.2. Ba cấp độ trust policy

| Cấp | Điều kiện | Rủi ro còn lại |
| --- | --- | --- |
| **L0 — Chỉ OIDC provider/Audience** | Tin issuer của workspace và audience. | Nhiều repo trong workspace có thể assume role. |
| **L1 — Provider + repo UUID** | `sub` bắt đầu bằng repo UUID. | Build/test step của cùng repo có thể assume role, kể cả không phải deployment. |
| **L2 — Provider + repo UUID + environment UUID** | `sub` theo `{REPO}:{ENV}:*`. | Chỉ step gắn đúng environment khớp, nhưng **không tự bảo đảm** branch/PR/approval hoặc nội dung script đáng tin. |

**L2 là cấu hình trọng tâm của bài.** Nó giảm đáng kể bề mặt tấn công so với L0/L1 nhưng **vẫn cần** bảo vệ deployment environment và Git workflow.

## 5. Bước 1 — Lấy issuer, audience và UUID từ Bitbucket

### 5.1. Chuẩn bị trong Bitbucket Cloud

1. Đăng nhập vào repository có quyền quản trị phù hợp.
2. Mở **Repository settings → Pipelines → OpenID Connect** (tên menu có thể đổi nhẹ theo giao diện).
3. Sao chép **Identity provider URL** và **Audience** từ giao diện; không tự suy chuỗi theo tên workspace.
4. Trong phần **Example payload / Deployment environments**, lấy **repository UUID** và chọn environment `production` để lấy **deployment environment UUID**.
5. Ghi lại **workspace**, **repository slug**, **repository UUID**, **environment name** và **environment UUID** trong hồ sơ cấu hình nội bộ.
6. Xác minh environment `production` đúng đối tượng được quản trị và không bị nhầm với `staging` hoặc `testing`.
7. Nếu environment chưa tồn tại, tạo và đặt permission phù hợp trước khi cấp quyền IAM.

**Lưu ý:** API/UI có thể hiển thị UUID kèm dấu `{ }`. Trong mẫu `sub` của Atlassian, chúng xuất hiện nguyên dấu ngoặc nhọn. Khi đưa vào IAM condition, dùng đúng chuỗi thực từ token/tài liệu hiện hành, không tự bỏ ngoặc hay cắt bớt UUID.

### 5.2. Mẫu hồ sơ cấu hình

~~~yaml
# Hồ sơ MINH HỌA, không phải file import vào Bitbucket hay AWS.
owner: payments-platform
bitbucket:
  workspace: acme-engineering
  repository: payments-api
  issuer: https://api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc
  audience: ari:cloud:bitbucket::workspace/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
  repository_uuid: "{11111111-1111-4111-8111-111111111111}"
  environment_name: production
  environment_uuid: "{22222222-2222-4222-8222-222222222222}"
aws:
  account: "123456789012"
  role: payments-production-deployer
  allow_only_repository_and_environment: true
review:
  owner: security-and-platform
  requires_deployment_permission: true
  protected_branch: main
~~~

Không lưu **OIDC token thực, access token, secret hoặc AWS session credential** trong hồ sơ. Issuer/audience/UUID là metadata dùng để cấu hình, nhưng không nên công khai không cần thiết thông tin hạ tầng.

## 6. Bước 2 — Đăng ký OIDC identity provider trên AWS

Trên tài khoản AWS **được phép**:

1. Vào **IAM → Identity providers → Add provider**.
2. Chọn loại **OpenID Connect**.
3. Dán **Provider URL** đúng giá trị Bitbucket cung cấp ở bước 1.
4. Dán **Audience** mà Bitbucket cung cấp. Nếu dùng custom audience, cần cấu hình thống nhất cả hai phía và kiểm tra loại audience IAM hỗ trợ.
5. Tạo provider; kiểm tra identifier trong AWS trùng với issuer (không có tiền tố `https://` trong ARN provider).
6. Tạo **IAM role** tin cậy **Web identity** với provider này.
7. Trước khi cấp quyền production, áp trust policy **repo + environment** như bước tiếp theo.

Ví dụ ARN provider theo dữ liệu giả:

~~~text
arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc
~~~

**Đừng tạo nhiều OIDC provider trùng chỉ để thử lỗi**; việc quản lý nhiều provider có cùng mục đích dễ sinh cấu hình tin cậy sai. Người tạo phải hiểu rõ hệ thống IAM và sở hữu quyền AWS tương ứng. Thao tác này nên được review hoặc triển khai bằng IaC đã phê duyệt.

### 6.1. Ba giá trị phải khớp

- Issuer ở JWT: URL HTTPS thật của Bitbucket provider.
- Provider ARN ở AWS: mô tả đúng identity provider đã đăng ký.
- Audience ở role trust policy: khớp `aud` từ token mà AWS chấp nhận.

Nếu một trong ba không khớp, việc assume role có thể thất bại dù repository và environment UUID đúng.

## 7. Bước 3 — Trust policy AWS giới hạn repository và environment

### 7.1. Mẫu policy có cả `aud` và `sub`

Ví dụ AWS IAM role trust policy dưới đây **chỉ là mẫu cấu trúc**; các UUID và account ID là giả. Trước khi dùng cần thay **mọi** giá trị bằng dữ liệu thật và review ở tài khoản test.

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:aud": "ari:cloud:bitbucket::workspace/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:sub": "{11111111-1111-4111-8111-111111111111}:{22222222-2222-4222-8222-222222222222}:*"
        }
      }
    }
  ]
}
~~~

Giải thích:

| Thành phần | Giá trị | Tại sao cần |
| --- | --- | --- |
| `Principal.Federated` | ARN Bitbucket OIDC provider đúng AWS account. | Chỉ token của provider được tin mới có thể xét tiếp. |
| `Action` | `sts:AssumeRoleWithWebIdentity`. | Cho phép đổi web identity token lấy role credential nếu điều kiện khớp. |
| `StringEquals(...:aud)` | Audience của Bitbucket provider. | Chống nhận token gửi cho đối tượng khác. |
| `StringLike(...:sub)` | `{repoUuid}:{environmentUuid}:*`. | Chỉ nhận step trong **đúng repo và deployment environment**. |
| Wildcard `*` | Step UUID cuối. | Cho phép nhiều lần chạy hợp lệ, không mở rộng repo/environment. |

Đây là **role trust relationship**, không phải role permission policy. Trust role **không cần** quyền quản trị toàn AWS để triển khai một artifact.

**Rủi ro tránh được:** Nếu chỉ dùng `StringLike ...:sub = "{repoUuid}:*"`, token từ **nondeployment step** hoặc deployment environment khác của cùng repo vẫn có thể khớp. Nếu chỉ kiểm tra issuer/audience, **repo khác trong workspace** cũng có thể xin assume role.

### 7.2. Mẫu policy chỉ giới hạn repository (để so sánh)

Đối với một **role đọc thử nghiệm** không có quyền production, team có thể dùng điều kiện repo-only:

~~~json
{
  "StringLike": {
    "api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:sub": "{11111111-1111-4111-8111-111111111111}:*"
  }
}
~~~

Đây là **mảnh `Condition`** của một policy, **không phải tài liệu IAM hoàn chỉnh**. Nó cho phép cả subject `{REPO}:{STEP}` và `{REPO}:{ENV}:{STEP}`. Không nên dùng repo-only cho quyền production nếu tổ chức cần phân biệt staging và production.

### 7.3. Tại sao không dùng `repositoryUuid` và `deploymentEnvironment` như hai IAM keys tùy ý?

JWT Bitbucket có những claim như `repositoryUuid`, `branchName` và `deploymentEnvironment`. Tuy nhiên AWS IAM **không bảo đảm mọi custom JWT claim đều được đưa thành condition key** cho trust policy. Atlassian thiết kế `sub` chứa repository UUID và environment UUID chính để sử dụng các condition keys OIDC mà AWS hỗ trợ.

Vì vậy **không tự đặt**:

~~~text
api.bitbucket.org/.../oidc:repositoryUuid
api.bitbucket.org/.../oidc:deploymentEnvironment
api.bitbucket.org/.../oidc:branchName
~~~

vào IAM policy rồi coi chúng đã được kiểm tra. Nếu cần chính sách theo branch, dùng **Bitbucket branch restrictions + deployment permissions** hoặc một broker được thiết kế để xác minh toàn bộ JWT claims theo cách tương thích. Không phụ thuộc vào việc AWS tự đánh giá claim mà AWS chưa công bố hỗ trợ.

Nguồn: [Atlassian — Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/), [AWS — IAM and STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html).

## 8. Bước 4 — Role permission policy phải giới hạn tài nguyên

Một trust policy chặt vẫn nguy hiểm nếu IAM role có quyền `AdministratorAccess`. Sau khi STS cho assume role, mọi hành động mà role được phép thực hiện đều có thể được gọi trong thời hạn session.

### 8.1. Ví dụ quyền tối thiểu

Giả sử deployment cần **chỉ ghi** package đã kiểm tra lên một S3 prefix cụ thể:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteApprovedReleaseObjects",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::payments-release-example/releases/payments-api/*"
      ]
    }
  ]
}
~~~

Đây chỉ là ví dụ quyền **upload object**. Triển khai thật qua ECS, EKS, Lambda hoặc dịch vụ khác cần các action khác nhau; phải thiết kế scope theo workload, account, resource tag, KMS, IAM PassRole và policy khác tương ứng. Không thêm wildcard `"*": "*"` để “chữa” `AccessDenied`.

### 8.2. Hai tầng kiểm soát bắt buộc

~~~text
OIDC TRUST POLICY                ROLE PERMISSION POLICY
Ai được AssumeRole?             Khi đã AssumeRole, được làm gì?
- đúng issuer                   - service/action cụ thể
- đúng audience                 - resource ARN cụ thể
- đúng repo UUID                - condition/time/resource tags
- đúng env UUID                 - không admin mặc định
            \                  /
             \                /
              Temporary role session
~~~

Cần xét thêm **permission boundaries, SCP, resource policies và explicit deny** ở AWS nếu tổ chức dùng AWS Organizations. Assume role thành công không bảo đảm mọi lệnh AWS tiếp theo đều được phép.

## 9. Bước 5 — Kích hoạt OIDC đúng deployment step

### 9.1. Pipeline minh họa với staging và production

~~~yaml
# MẪU HỌC TẬP: scripts là file do dự án tự xây dựng.
# Image production cần pin digest được phê duyệt thay cho tag động.
image: amazon/aws-cli:2

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR validation (no production OIDC)
          script:
            - ./scripts/ci/validate-pr.sh

  branches:
    main:
      - step:
          name: Build and test
          script:
            - ./scripts/ci/build-and-test.sh
          artifacts:
            - "dist/**"
      - step:
          name: Deploy to staging
          deployment: staging
          oidc: true
          script:
            - ./scripts/ci/deploy-staging.sh

  custom:
    release-production:
      - step:
          name: Deploy approved artifact to production
          deployment: production
          oidc: true
          trigger: manual
          script:
            - test "$BITBUCKET_BRANCH" = "main"
            - ./scripts/ci/deploy-production.sh
~~~

**Các điều kiện phải thực hiện ngoài YAML:**

1. `deployment: production` phải trỏ đúng **Bitbucket deployment environment** có UUID được đưa vào trust policy của AWS.
2. `staging` và `production` phải sử dụng **hai AWS role/tập permission khác nhau**, và mỗi role tin đúng environment UUID của nó.
3. Repository phải có **branch restrictions**, code review và merge checks được kiểm tra thực tế.
4. Giới hạn người có quyền thực hiện production deployment qua **deployment permissions** nếu gói dịch vụ hỗ trợ; tính năng custom deployment permissions thuộc gói **Premium** của Bitbucket Cloud.
5. Production step chỉ được chạy từ revision/artifact đã phê duyệt. Dòng `test "$BITBUCKET_BRANCH" = "main"` chỉ là **defense-in-depth ở script**, có thể bị bỏ qua nếu tác giả sửa được script.
6. Các script và thư mục `dist/**` là ví dụ. Cấu hình chỉ hoạt động sau khi repository có script phù hợp và xác minh artifact của cùng commit.
7. Production deployment phải có cơ chế review/approval do tổ chức thực thi, không chỉ dựa vào tính năng `trigger: manual`.

**Lưu ý cú pháp:** `trigger: manual` là cách mô tả step chạy thủ công trong cấu hình Pipelines; behavior cụ thể của custom pipeline/manual steps nên được xác minh với cấu hình hiện tại. Không coi việc “thủ công” là kiểm tra IAM hoặc là phê duyệt bảo mật tự động.

### 9.2. Vì sao `oidc: true` nên được khai báo tường minh?

Cấu hình `oidc: true` trên step giúp Bitbucket cấp ID token cho step đó. Biến:

~~~text
BITBUCKET_STEP_OIDC_TOKEN
~~~

chứa OIDC token mà step dùng để kết nối resource server. Với step không cần cloud identity, **đừng bật OIDC một cách vô ích**. Điều này làm giảm số bề mặt mà script có thể cố sử dụng để xin cloud role.

Ở step có `deployment: production`, subject có thành phần environment UUID tương ứng. Ở step không khai báo deployment environment, đừng giả định token có cùng subject ba thành phần. Nếu policy production yêu cầu repo + env, nondeployment step phải bị từ chối.

Nguồn: [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/), [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 10. Bước 6 — Sử dụng AWS STS bằng token ngắn hạn

### 10.1. Cách dùng AWS CLI/SDK tự nhận Web Identity

AWS CLI có thể dùng `AWS_ROLE_ARN` và `AWS_WEB_IDENTITY_TOKEN_FILE` để tự lấy session credentials thông qua STS. Ví dụ trong **step có `oidc: true`**:

~~~bash
set -eu

umask 077
TOKEN_FILE="$(mktemp)"
trap 'rm -f "$TOKEN_FILE"' EXIT

# Chỉ ghi token vào file permission hẹp; không echo ra stdout.
printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$TOKEN_FILE"

export AWS_ROLE_ARN="arn:aws:iam::123456789012:role/payments-production-deployer"
export AWS_WEB_IDENTITY_TOKEN_FILE="$TOKEN_FILE"
export AWS_DEFAULT_REGION="ap-southeast-1"

# Kiểm tra read-only: role/session đã được AWS nhận hay chưa.
aws sts get-caller-identity

# Khi role và artifact đã được duyệt, script triển khai riêng mới thực hiện mutation.
# ./scripts/ci/deploy-approved-artifact.sh
~~~

Lệnh **`aws sts get-caller-identity`** chỉ xác nhận caller AWS sau khi credential được cấp; nó **không triển khai** và không chứng minh permission policy chỉ cho đúng những thao tác dự kiến. Phải kiểm thử policy riêng bằng IAM tooling và môi trường staging/test.

Trong triển khai thực tế:
- Lưu token file trong phạm vi step và xóa khi kết thúc.
- Không đưa token file vào `artifacts`, `caches`, Docker layer hoặc log.
- Không dùng `set -x` khi xử lý token/credential.
- Nếu script tạo child process, bảo đảm token chỉ được cấp cho tiến trình cần thiết.
- Đặt session duration phù hợp với công việc và giới hạn của AWS role/STS.
- Không truyền ID token tới service không được audience/resource server chấp nhận.

### 10.2. Dùng `AssumeRoleWithWebIdentity` trực tiếp khi cần

Atlassian cũng minh họa gọi `aws sts assume-role-with-web-identity` với ID token. Cách này trả về temporary access key, secret và session token. Nếu phải dùng cách trực tiếp:
- Không in JSON credentials ra log.
- Không lưu vào artifact hoặc environment variable phạm vi rộng hơn cần thiết.
- Dùng credential chỉ trong step phù hợp, xóa sau khi hoàn tất.
- Ghi thời gian hết hạn và không retry mãi với token đã hết hạn.

Ưu tiên để AWS SDK/CLI xử lý trao đổi và làm mới credential theo cơ chế hỗ trợ, giảm số bước mã tự quản lý secret.

Nguồn: [Atlassian — Deploy on AWS using Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

## 11. OIDC trust theo environment không thay thế bảo vệ branch

### 11.1. Ngộ nhận phổ biến

Sai lầm:

> “Role AWS chỉ nhận `{repoUuid}:{productionEnvUuid}:*`, vì vậy chắc chắn chỉ code đã merge vào `main` mới deploy được.”

**Không chính xác.** Trust policy mẫu chỉ xác nhận **repository và deployment environment**. Nó **không tự xác nhận**:
- Branch hiện tại có phải `main` không.
- Pull request đã có bao nhiêu approval.
- CI/security scan có pass không.
- Người kích hoạt step có đủ quyền theo chính sách tổ chức không.
- Artifact được deploy có phải artifact đã test không.
- Script trong `bitbucket-pipelines.yml` có bị chỉnh sửa bởi contributor không.

Một actor có khả năng thay đổi YAML và khởi động một deployment step vào environment hợp lệ có thể tạo token chứa **đúng repository UUID và environment UUID**. AWS sẽ đánh giá token theo trust policy, nên **Bitbucket deployment permissions và branch restrictions** là lớp bảo vệ rất quan trọng.

### 11.2. Defense in depth theo bốn lớp

| Lớp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Git/PR controls** | Ai được đổi script/deployment config trong nhánh dùng để release? | Branch restrictions, reviewer approvals, merge checks, CODEOWNERS nếu tổ chức áp dụng. |
| **Bitbucket Deployments** | Ai được kích hoạt step gắn environment production? | Deployment permissions, branch allowlist, approvals theo gói. |
| **AWS trust policy** | Token của repo/env nào được assume role? | `iss`, `aud`, `sub = repo:env:*`. |
| **AWS IAM permission policy** | Role được dùng tài nguyên nào? | Chỉ upload artifact vào prefix hoặc deploy resource được duyệt. |

Cộng thêm **provenance/verification**: artifact ký hoặc checksum gắn với source commit, image digest, build/test results, và policy ở hệ thống triển khai.

**Không trao toàn bộ quyền deployment cho một bot chỉ vì role OIDC bị giới hạn repo/environment**. Quyền cấp cho bot có thể làm vô hiệu những bước approval nếu cấu hình sai.

### 11.3. Custom deployment permissions theo gói dịch vụ

Tài liệu Atlassian hiện mô tả **custom deployment permissions chỉ có trong Bitbucket Cloud Premium**. Người quản trị repository có thể giới hạn user/group được deploy từng environment. Người chỉ có read permission không thể tự deploy chỉ vì được đưa vào danh sách; còn cần write access phù hợp.

Trong tổ chức không có tính năng Premium, **không được giả định chính sách custom deployment permission đang được cưỡng chế**. Cần cơ chế tương đương bên ngoài Bitbucket, chẳng hạn hệ thống phê duyệt phát hành hoặc deployment broker, kết hợp branch restrictions/IAM trust và kiểm thử tình huống unauthorized.

Nguồn: [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/).

## 12. Tách staging và production bằng các role độc lập

### 12.1. Mẫu phân tách

| Thuộc tính | Staging | Production |
| --- | --- | --- |
| Bitbucket environment | `staging` | `production` |
| Environment UUID | `{STAGING_UUID}` | `{PRODUCTION_UUID}` |
| AWS role | `payments-staging-deployer` | `payments-production-deployer` |
| AWS account/tài nguyên | Test/staging account hoặc resource riêng | Production account/resource |
| Trust `sub` | `{REPO}:{STAGING}:*` | `{REPO}:{PRODUCTION}:*` |
| Permission | Chỉ API và resource staging | Chỉ API và resource production |
| Ai được kích hoạt | Nhóm phát triển theo policy | Nhóm release/người được phê duyệt |
| Credential lifespan | Ngắn hạn | Ngắn hạn, review chặt |
| Audit | Build, deploy, role session | Build, approval, artifact, AWS event logs |

Có thể tách **AWS account** cho staging/production, giảm blast radius. Trường hợp cùng AWS account vẫn cần resource policy và IAM role riêng cho mỗi môi trường.

### 12.2. Không dùng một role rộng rồi kiểm tra environment bằng script

Một thiết kế thiếu an toàn là:

~~~text
Trust policy = repo-only
Role permissions = cả staging + production
Shell script = if environment == production then...
~~~

Script trong repository có thể bị sửa hoặc điều kiện có thể bị cấu hình sai. **Role production phải tự kiểm tra environment UUID ở trust relationship**; script chỉ là lớp điều khiển bổ sung. Mỗi role chỉ có quyền tới đúng môi trường.

### 12.3. Nếu environment bị xóa và tạo lại

Tên hiển thị `production` có thể giữ nguyên, nhưng **environment UUID mới** có thể khác. Khi đó:
1. Trust policy cũ có thể từ chối token mới.
2. Không được chữa lỗi bằng cách đổi sang wildcard môi trường.
3. Xác minh environment hiện tại trong Bitbucket UI.
4. Sửa repo/env UUID chính xác qua IaC/pull request được phê duyệt.
5. Test lại staging và production positive/negative cases.
6. Ghi lý do và lưu dấu vết thay đổi IAM policy.

Tương tự, di chuyển, tạo lại hoặc fork repository có thể thay UUID; **không coi repo cùng slug là cùng danh tính**.

## 13. Kiểm thử trust policy trước khi cấp quyền production

### 13.1. Môi trường kiểm thử

Dùng AWS **test account hoặc test role không có quyền mutation production**, repository thử nghiệm được phép và environment thử nghiệm giả lập staging/production. Không cần cố tạo sự cố ở tài khoản production để chứng minh role trust policy hoạt động.

### 13.2. Ma trận positive/negative

| Ca | Token từ đâu? | Trust policy giả định | Kỳ vọng |
| --- | --- | --- | --- |
| **T1** | Đúng repository, đúng production environment. | L2 repo+env, đúng issuer/aud. | **Cho assume role** test tương ứng. |
| **T2** | Repo khác cùng workspace, cùng tên environment. | L2 yêu cầu UUID repo nguồn. | **Từ chối**. |
| **T3** | Đúng repo nhưng environment staging. | L2 yêu cầu production UUID. | **Từ chối**. |
| **T4** | Đúng repo, step không gắn deployment environment. | L2 yêu cầu ba thành phần `sub`. | **Từ chối**. |
| **T5** | Đúng repo/env nhưng issuer khác workspace. | Principal Federated không khớp. | **Từ chối**. |
| **T6** | Đúng repo/env nhưng audience khác. | `StringEquals(...:aud)`. | **Từ chối**. |
| **T7** | Token hết hạn/không hợp chữ ký. | Xác thực JWT của STS. | **Từ chối**. |
| **T8** | Step khác của đúng repo/env. | Wildcard step UUID. | Có thể **được phép**, nếu Bitbucket cho thực hiện deployment đó. |
| **T9** | Actor không có deployment permission. | Bitbucket environment policy. | **Không được kích hoạt/tiếp tục** deployment theo policy áp dụng. |
| **T10** | Assume role đúng nhưng gọi resource ngoài prefix được phép. | IAM permission policy. | **Bị từ chối** ở resource API. |
| **T11** | Token của repo fork/clone. | Repo UUID khác, dù tên tương tự. | **Từ chối**. |
| **T12** | Environment bị tạo lại, UUID đổi. | Policy vẫn giữ UUID cũ. | **Từ chối** cho đến khi review và cập nhật chính xác. |

**T8 rất quan trọng:** Role trust policy **không phân biệt được các bước cùng repo/environment chỉ bằng mẫu `sub` này**. Hàng rào bảo vệ phải có chính sách triển khai và quản lý script/branch.

### 13.3. Các bước kiểm chứng

1. Xác nhận IAM role trust relationship có **issuer provider đúng**, **audience chính xác** và `sub` đủ ba thành phần.
2. Kiểm tra IAM role permission policy không vượt phạm vi tài nguyên test.
3. Dùng step test có `oidc: true` và `deployment` phù hợp.
4. Trong step chỉ chạy `aws sts get-caller-identity` sau khi đổi token; kiểm tra ARN caller.
5. Trên môi trường test, chạy các ca negative với repository/environment được phép kiểm thử.
6. Ghi HTTP/CLI error code an toàn, không log ID token hoặc temporary credentials.
7. Xem AWS CloudTrail với sự kiện STS và API phù hợp, đối chiếu pipeline ID/commit khi có metadata.
8. Kiểm tra deployment permissions bằng tài khoản test không được cấp quyền.
9. Xác nhận đúng artifact source commit/digest mới được đưa vào luồng release.
10. Chỉ sau khi tất cả ca quan trọng đạt, đưa chính sách qua review để áp dụng production.

**Cần phân biệt hai kết quả:** Assume role thất bại là vấn đề **trust/authentication**; assume role thành công nhưng một lệnh S3/ECS bị `AccessDenied` là vấn đề **role permission/resource policy**.

## 14. Đọc và xác minh token an toàn

### 14.1. Không đưa JWT thật lên website công khai

OIDC ID token là **bearer credential có thời hạn**. Dù payload có thể giải mã base64url để xem, việc upload token thật lên một website decoder công khai có thể làm lộ credential còn dùng được. Không dán token vào ticket, PR comment, chat, ảnh màn hình hay job artifact.

Nên ưu tiên:
- Xem **Example payload** tại Bitbucket Repository settings → Pipelines → OpenID Connect.
- So sánh các claims cần thiết với cấu hình provider và IAM trust.
- Nếu bắt buộc debug JWT thật, dùng công cụ **offline được duyệt** và chỉ in các **claim đã khử thông tin nhạy cảm**, không in chữ ký/token.
- Để resource server xác minh **chữ ký JWT qua JWKS**, không tin vào chuỗi đã giải mã nhưng chưa kiểm chứng.
- Kiểm tra `iss`, `aud`, `sub`, `exp` và các giới hạn thuật toán/token type theo hệ thống nhận.
- Không copy public key cố định mãi; provider có thể rotate signing keys.

### 14.2. Không làm nhầm IAM policy key với URL thật

Trong AWS condition key:

~~~text
api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc:sub
~~~

phần **không có `https://`** vì AWS dùng tên OIDC provider làm tiền tố condition key. Trong JWT, `iss` vẫn là URL HTTPS đầy đủ:

~~~text
https://api.bitbucket.org/2.0/workspaces/acme-engineering/pipelines-config/identity/oidc
~~~

Sai một ký tự trong workspace/provider path có thể khiến AWS không nhận condition hoặc role trust không khớp. **Đừng chỉnh IAM bằng cách thử nhiều wildcard domain/provider**; lấy URL chính thức và so chính xác.

## 15. Tích hợp runner, artifact và bảo vệ chuỗi cung ứng

OIDC làm giảm nhu cầu lưu AWS static keys, nhưng không làm script trở nên đáng tin. Một self-hosted runner có Docker socket, private network hoặc filesystem chứa credential vẫn có thể tạo rủi ro không liên quan đến IAM OIDC.

### 15.1. Những lớp bảo vệ bổ sung

| Thành phần | Rủi ro | Biện pháp |
| --- | --- | --- |
| **PR/fork code** | Script sửa để gọi AWS STS hoặc đưa dữ liệu ra ngoài. | Không cấp production environment token cho PR chưa duyệt; review YAML/scripts. |
| **Self-hosted runner** | Host có secret/mạng production sẵn có. | Tách runner theo trust zone, service account ít quyền, hạn chế socket/mount/egress. |
| **Dependency install** | Package scripts có thể thực thi lệnh tùy ý. | Pin lockfile, kiểm tra nguồn, registry và scan. |
| **Docker image** | Image tag trôi hoặc image độc hại. | Pin digest và patch có kiểm soát. |
| **Artifact** | Deploy khác artifact đã test. | Ghi SHA, checksum/chữ ký, digest và provenance. |
| **Deployment logs** | OIDC JWT/STS credentials bị in ra. | Tắt shell trace, mask và tránh dump env. |
| **IAM policy** | Role có quyền rộng hoặc wildcard resource. | Chỉ những action/resource cần, review IAM/SCP. |
| **Deployment config** | Bị sửa để chọn environment production ở luồng sai. | Repo permission, branch restrictions, deployment permissions, approval. |

### 15.2. Build một lần, triển khai đúng artifact

Thực hành tốt:

~~~text
Commit SHA được duyệt
   -> build/test/scan (không có quyền production)
   -> artifact + checksum/digest + provenance
   -> review/approval
   -> production deployment step (OIDC đúng repo+env)
   -> verify artifact digest tại đích
   -> audit deployment
~~~

Không nên chạy lại `npm install` và build lại source trong một step mang quyền production nếu có thể triển khai **artifact đã được xác minh**. Giới hạn OIDC đúng repo/env và artifact provenance cần hoạt động cùng nhau để chống **đổi mã giữa kiểm thử và triển khai**.

## 16. Chẩn đoán lỗi OIDC và quyền AWS

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| `BITBUCKET_STEP_OIDC_TOKEN` không có. | Step chưa khai báo `oidc: true` hoặc chạy ở môi trường không hỗ trợ. | Xem cấu hình step/runner và tài liệu OIDC. |
| `InvalidIdentityToken` | Token hết hạn, issuer/JWKS/audience không khớp hoặc định dạng sai. | Kiểm tra provider URL, audience, token lifetime, trust phía resource server. |
| `AccessDenied` ở `AssumeRoleWithWebIdentity` | `sub` không khớp repo UUID hoặc env UUID, provider/aud sai. | So AWS trust và Bitbucket Example payload, dùng test role. |
| Staging assume được production role. | IAM trust chỉ ràng buộc repo hoặc dùng wildcard quá rộng. | Thu hẹp `sub` sang `{repo}:{productionEnv}:*`. |
| Repo khác trong workspace assume được role. | Chỉ có issuer/aud, thiếu `sub` repo condition. | Thêm điều kiện repository UUID chính xác. |
| Nondeployment step assume được production role. | Condition chỉ có repo-only. | Yêu cầu environment UUID trong `sub`. |
| Role được assume nhưng `aws s3 cp` bị AccessDenied. | IAM permission policy, S3 bucket policy, KMS hoặc SCP không cho phép. | So action/resource/context; không mở rộng quyền bừa bãi. |
| Policy đúng tên environment nhưng token không khớp. | Policy dùng tên thay UUID hoặc environment đã tạo lại. | Lấy UUID mới từ Bitbucket UI rồi cập nhật qua review. |
| Role chỉ chạy được ở lần pipeline đầu. | Policy khóa step UUID cụ thể. | Dùng wildcard **chỉ ở phần step cuối** của `sub`. |
| Muốn khóa role theo branch nhưng thêm `:branchName` không hoạt động. | Claim không thuộc IAM OIDC condition keys được hỗ trợ. | Dùng branch/deployment permissions; cân nhắc broker xác minh claims. |
| Người không được duyệt vẫn deploy. | Deployment permission chưa cấu hình, gói không hỗ trợ hoặc workflow có lỗ hổng. | Kiểm tra user/group, branch policy, trigger và quyền IAM. |
| OIDC token rò trong pipeline log. | Script in env/token, shell trace hoặc artifact. | Thu hồi quyền liên quan, giới hạn session và xử lý sự cố, không log token. |
| Pipeline chạy trên runner đặc quyền. | `runs-on`/runner scope sai hoặc trust zone dùng chung. | Tách host, quyền mạng và credential độc lập với OIDC. |
| Role ngừng hoạt động sau đổi workspace/repo. | Issuer/audience hoặc repository UUID thay đổi. | Đối chiếu cấu hình mới, cập nhật IAM qua IaC/approval. |

### 16.1. Thứ tự chẩn đoán phù hợp

1. **Token có được cấp không?** — OIDC enabled đúng step.
2. **Provider đúng không?** — issuer, URL, audience, AWS Identity provider ARN.
3. **Subject đúng không?** — repo UUID, environment UUID, số thành phần trong `sub`.
4. **STS có cấp session không?** — phân biệt `AccessDenied` ở AssumeRole và API sau đó.
5. **Role có quyền cần thiết không?** — permission policy, bucket/resource policy, permission boundaries, SCP.
6. **Deployment policy có cưỡng chế không?** — người kích hoạt, branch, pipeline YAML, approval.
7. **Runner và artifact an toàn chưa?** — host, token file, log, cache, checksum và provenance.

Không sửa đồng thời mọi policy để khắc phục lỗi một lần; như vậy sẽ khó biết điều kiện nào đã bị nới rộng ngoài ý muốn.

## 17. Vận hành và xử lý sự cố

### 17.1. Thay đổi chính sách có kiểm soát

Mỗi thay đổi IAM trust/permission cần:
- Chủ sở hữu role và người phê duyệt thay đổi.
- Tham chiếu Jira issue/change ticket và PR IaC.
- Những UUID/issuer/audience đang dùng, phương án đối chiếu.
- Negative tests chứng minh repo khác/staging/nondeployment không thể assume role.
- Impact assessment cho pipeline staging và production.
- Kế hoạch rollback về trust policy đã review trước đó.
- Giám sát CloudTrail/Bitbucket audit theo quy định.

Không cập nhật IAM trust sang `"*": "*"` hoặc xóa `sub` chỉ để chữa một lỗi production khẩn cấp. Việc đó có thể làm **mọi repository cùng issuer** được xin production role.

### 17.2. Khi nghi ngờ token hoặc role bị lạm dụng

1. Dừng/cô lập pipeline hoặc runner nghi vấn.
2. Thu hẹp hoặc tạm vô hiệu trust relationship/role theo quy trình incident response.
3. Ghi lại pipeline ID, source commit, environment, role session và CloudTrail events.
4. Kiểm tra **temporary sessions đã được cấp**: thay trust policy không nhất thiết thu hồi ngay credentials đã phát hành; dùng cơ chế AWS revoke/deny và session expiration phù hợp.
5. Thu hồi các credential phụ, key tĩnh hoặc secret bị lộ nếu có.
6. Kiểm tra artifact, registry, log và resource thay đổi bất thường.
7. Tái tạo self-hosted runner nếu không còn tin cậy trạng thái host.
8. Sửa ranh giới: scope, environment permissions, branch restrictions, IAM role permission, artifact verification.
9. Test lại các negative cases trước khi mở deploy trở lại.

**Không đưa OIDC JWT, AWS temporary keys hoặc secret thật vào ticket điều tra**. Dùng metadata, ARN, IDs và log đã khử dữ liệu nhạy cảm.

## 18. Bài tập thực hành: Payments API triển khai staging và production

### 18.1. Bối cảnh

Nhóm Payments có:
- Workspace Bitbucket `acme-engineering`.
- Repository `payments-api`.
- Môi trường `staging` và `production` trong Bitbucket Deployments.
- AWS test account hoặc một tài khoản thử nghiệm được phép để mô phỏng cả hai môi trường.
- Pipeline có bước build/test/scan và một bước release có approval.

Mục tiêu: **Chỉ step deployment production của đúng repository `payments-api` được assume role production**, còn PR validation, staging deployment và repository khác phải bị từ chối.

### 18.2. Nhiệm vụ

1. Vẽ sơ đồ issuer → token claims → AWS IAM provider → role trust → role permission → resource.
2. Ghi issuer/audience và repo/environment UUID từ Bitbucket OpenID Connect settings trên môi trường được phép.
3. Tạo trust policy thử nghiệm với `StringEquals(...:aud)` và `StringLike(...:sub)` theo `{repo}:{productionEnv}:*`.
4. Tạo role permission chỉ cho một resource test, không cấp `AdministratorAccess`.
5. Tạo step `oidc: true` có `deployment: production` trong repository thử nghiệm.
6. Dùng AWS CLI/SDK đổi token và gọi `sts get-caller-identity`; không thực hiện triển khai thật.
7. Tạo step thử ở `staging` và xác nhận không thể assume production role.
8. Thử role trust với một repository khác được phép và xác nhận từ chối.
9. Thử step không gắn deployment environment; xác nhận thiếu thành phần env UUID và bị từ chối.
10. Xác minh deployment permissions ngăn người không được phép kích hoạt production step, không chỉ chặn ở AWS.
11. Kiểm tra branch restrictions/merge checks, quyền sửa pipeline YAML và quy trình approval.
12. Ghi bằng chứng: cấu hình **đã ẩn metadata nhạy cảm**, kết quả STS thành công/thất bại, ARN caller và ma trận.
13. Thử đổi environment UUID trong cấu hình **test** rồi đưa về đúng giá trị theo review; tuyệt đối không nới wildcard environment.
14. Mô tả cách thu hồi role/session và khôi phục nếu nghi ngờ token bị lộ.

### 18.3. Tiêu chí đánh giá

| Tiêu chí | Kết quả cần có |
| --- | --- |
| **Đúng identity provider** | Issuer/Audience/ARN được lấy từ Bitbucket và khớp AWS. |
| **Đúng repo** | `sub` khóa chính xác repository UUID. |
| **Đúng environment** | `sub` chứa production environment UUID, không chỉ tên environment. |
| **Step thay đổi được** | Wildcard chỉ ở step UUID, không mở rộng repo/env. |
| **Tách quyền** | Trust relationship và role permission là hai policy riêng. |
| **Negative tests** | Wrong repo, wrong env, nondeployment, wrong aud/issuer bị từ chối. |
| **Bitbucket controls** | Quyền branch, reviewer, merge checks và deployment permissions được kiểm chứng. |
| **An toàn token** | Token không vào log, artifact, cache, ticket hoặc website công khai. |
| **Artifact provenance** | Release tham chiếu commit SHA/digest đã được kiểm thử. |
| **Khả năng vận hành** | Có owner, audit, rollback và incident response. |

## 19. Checklist trước khi cấp quyền OIDC production

**Nhận diện**
- [ ] Xác minh đang dùng **Bitbucket Cloud Pipelines OIDC**, không nhầm với API token hoặc Jira OIDC.
- [ ] Lấy Identity provider URL và Audience từ Bitbucket UI.
- [ ] Lấy repository UUID và deployment environment UUID thật.
- [ ] Không dùng repository slug hoặc tên `production` thay cho UUID trong policy.
- [ ] Xác minh environment được tạo và quản lý đúng repository.

**AWS Trust relationship**
- [ ] Principal Federated tham chiếu đúng OIDC provider ARN.
- [ ] `aud` khớp audience mà AWS chấp nhận.
- [ ] `sub` dùng đúng mẫu **`{REPO_UUID}:{ENV_UUID}:*`**.
- [ ] Không dùng repo-only subject cho production role.
- [ ] Không wildcard workspace, repository hoặc environment UUID.
- [ ] Không giả định AWS đánh giá tùy ý claim `branchName` hoặc `deploymentEnvironment`.

**Phân quyền**
- [ ] Role permission policy chỉ chứa action/resource cần thiết.
- [ ] Staging/production dùng role khác nhau và nếu có thể dùng account riêng.
- [ ] Branch restrictions và code review/merge checks được áp dụng.
- [ ] Deployment permissions được kiểm chứng; nếu cần custom permissions, xác nhận gói Premium hoặc cơ chế tương đương.
- [ ] Không dùng credential admin tĩnh trên runner hoặc repository variables.

**Pipeline và bảo mật**
- [ ] OIDC chỉ bật tại step cần sử dụng.
- [ ] Deployment step gắn đúng environment, không chỉ đặt tên trong script.
- [ ] Có kiểm tra branch nhưng không coi shell check là ranh giới IAM.
- [ ] JWT và temporary credentials không bị ghi ra stdout/log/artifact/cache.
- [ ] Image, dependency, artifact, checksum và SHA được xác minh.
- [ ] Self-hosted runner được tách trust zone, có quyền tối thiểu.
- [ ] Có policy xoay vòng, giới hạn session, audit và ứng phó sự cố.

**Kiểm thử**
- [ ] Positive: đúng repo + đúng env có thể assume role test.
- [ ] Negative: sai repo, staging, nondeployment, sai issuer/audience đều bị từ chối.
- [ ] Actor không được phép không thể deploy theo policy Bitbucket.
- [ ] Assume role thành công không tự cấp quyền resource ngoài phạm vi.
- [ ] Các thay đổi environment/repository UUID được review trước khi cập nhật IAM.
- [ ] Kế hoạch rollback và xử lý STS session đang tồn tại đã được chuẩn bị.

## 20. Tài liệu tham khảo

1. [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): bật OIDC, tìm issuer/audience, lấy UUID và thiết kế access policy theo repo/environment.
2. [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): AWS IAM IdP, `AssumeRoleWithWebIdentity`, claim `sub` và mẫu trust policy theo repository/environment.
3. [Atlassian — Bitbucket Pipelines step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `oidc: true`, deployment và các thuộc tính step.
4. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_STEP_OIDC_TOKEN`, repo/env UUID, deployment variables và rủi ro lưu secret.
5. [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): tạo staging/production environment và cấu hình deployments.
6. [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): giới hạn người được phép deploy, yêu cầu gói Premium.
7. [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/): chẩn đoán token vắng mặt, AWS role/credentials và `AccessDenied`.
8. [AWS — IAM and AWS STS condition context keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html): điều kiện `aud`, `sub` và key được hỗ trợ.
9. [AWS — Roles for OIDC federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_oidc.html): cơ chế tạo OIDC identity provider và role trust trong IAM.
10. [AWS — Temporary credentials and STS](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html): credential ngắn hạn, quyền IAM và giới hạn session.

## 21. Ghi nhớ

**OIDC không có nghĩa “mọi pipeline trong workspace được deploy”.** Hãy đăng ký **đúng Bitbucket issuer**, kiểm tra **audience**, và trên AWS IAM role trust policy giới hạn **`sub = {REPOSITORY_UUID}:{DEPLOYMENT_ENVIRONMENT_UUID}:*`**. Điều kiện này chỉ cho phép token của step thuộc đúng repository và deployment environment được xin role; wildcard chỉ dành cho step UUID động. **Role trust policy** quyết định ai có thể assume role, còn **role permission policy** quyết định role được làm gì. Vì `sub` không tự chứng minh branch, approval hoặc chất lượng artifact, phải bổ sung **branch restrictions, code review, merge checks, deployment permissions, runner isolation và artifact provenance**. Cuối cùng, sử dụng credential ngắn hạn, không log JWT và luôn kiểm thử **sai repo, sai environment và nondeployment step bị từ chối** trước khi trao quyền production thật.
