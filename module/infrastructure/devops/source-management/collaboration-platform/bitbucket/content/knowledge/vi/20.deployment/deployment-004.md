# Sử dụng OIDC để truy cập dịch vụ đám mây bằng thông tin xác thực tạm thời

## 1. Mục tiêu và bối cảnh

Trong **Bitbucket Cloud**, một nhóm có thể xây dựng ứng dụng bằng Git, tạo pull request (PR), chạy Bitbucket Pipelines, review mã và triển khai sau khi merge. Để một pipeline truy cập **AWS S3, ECR, ECS**, **Google Cloud**, một secret manager hoặc dịch vụ nội bộ, nhóm thường cần cấp quyền cho công việc CI/CD. Cách đơn giản nhưng rủi ro là lưu **access key dài hạn** trong repository/workspace variable rồi chuyển nó vào mọi step. Khi secret bị lộ trong log, artifact, cache, image hoặc script PR chưa đáng tin, kẻ khác có thể tiếp tục dùng credential đó đến khi bị thu hồi.

**OpenID Connect (OIDC) trong Bitbucket Pipelines** cho phép một step nhận **ID token được Bitbucket ký** để chứng minh danh tính workload. Dịch vụ đám mây xác minh token và, khi chính sách cho phép, trao đổi nó lấy **credential tạm thời, giới hạn quyền**. Ví dụ trên AWS, API `AssumeRoleWithWebIdentity` của **AWS Security Token Service (STS)** cấp một phiên IAM role có thời hạn, thay vì yêu cầu lưu `AWS_ACCESS_KEY_ID` và `AWS_SECRET_ACCESS_KEY` dài hạn trong Bitbucket.

Bài thuộc chương **Triển khai** của module **COLLABORATION_BITBUCKET**, kết nối quản trị workspace/repository, branching, PR, code review, merge checks, deployment environments, Pipelines, webhook, runner và bảo mật phát hành.

Sau bài, bạn có thể:

1. Phân biệt **OIDC ID token**, **AWS STS temporary credentials**, **IAM role trust policy** và **IAM permissions policy**.
2. Tìm **Identity provider URL**, **Audience** và UUID của workspace/repository/deployment environment trong Bitbucket Cloud.
3. Bật `oidc: true` trên **step** cần truy cập cloud; dùng `BITBUCKET_STEP_OIDC_TOKEN` mà **không in hoặc đưa token vào artifact**.
4. Thiết lập một **AWS IAM OIDC provider** và một role **chỉ dành cho repository + môi trường staging** với điều kiện `aud` và `sub` phù hợp.
5. Viết `bitbucket-pipelines.yml` để AWS CLI nhận credential tạm thời qua **web identity provider chain**, rồi xác minh bằng một lệnh **chỉ đọc**.
6. Hiểu vì sao **Bitbucket deployment permission, branch restrictions và cloud IAM** đều cần thiết: **`oidc: true` không tự giới hạn quyền production**.
7. Áp dụng nguyên tắc này cho GCP Workload Identity Federation, Azure federated credentials hoặc Vault theo tài liệu của nhà cung cấp, không sao chép trust policy AWS.
8. Chẩn đoán các lỗi `AccessDenied`, `InvalidIdentityToken`, sai audience, sai `sub` hoặc credential provider chain lấy nhầm khóa cũ.
9. Thực hành trong repository/cloud sandbox với **vai trò read-only** và có báo cáo bằng chứng, không triển khai production.

> **Phạm vi:** Hướng dẫn dành cho **Bitbucket Cloud Pipelines**, không áp dụng nguyên xi cho Bitbucket Data Center. Mọi tên workspace, AWS account, bucket, role và UUID trong ví dụ là **placeholder**; không phải hệ thống hay credential thực. Không tự tạo IAM trust/role trên tài khoản sản xuất khi chưa được người quản trị ủy quyền.

## 2. Vấn đề OIDC giải quyết: bỏ khóa dài hạn ra khỏi pipeline

### 2.1. So sánh hai cách cấp quyền

| Tiêu chí | Access key dài hạn lưu trong variable | OIDC + STS/Workload Identity |
| --- | --- | --- |
| Thông tin lưu ở Bitbucket | Thường có secret truy cập cloud tồn tại lâu. | Chủ yếu lưu **role ARN/định danh không bí mật**; ID token được cấp cho step. |
| Thời hạn sử dụng | Phụ thuộc thời hạn và rotation riêng, có thể dài. | **OIDC token và credential cấp đổi có hạn dùng** do issuer/cloud kiểm soát. |
| Phạm vi quyền | Theo service user/key, dễ bị dùng lại giữa nhiều repo. | Theo **trust conditions** + **role permissions** và phiên làm việc. |
| Khi bị lộ | Có thể tiếp tục dùng tới khi revoke/expire. | Thời gian khai thác thường ngắn hơn, **nhưng vẫn nguy hiểm khi còn hiệu lực**. |
| Quản lý quyền | Rotation/thay key, cập nhật variables. | Cấu hình identity provider, audience, IAM trust và role policy. |
| Truy vết | Audit theo key/service principal. | Audit theo assumed role/session và sự kiện cloud. |
| Nguy cơ còn tồn tại | Secret exfiltration, quyền quá rộng. | Token tạm thời bị lấy cắp, role quá quyền, trust policy quá rộng. |

**OIDC không khiến CI/CD trở thành “không có credential”.** Step vẫn có một **ID token nhạy cảm**, và sau trao đổi vẫn nhận **credential tạm thời** có thể gọi API. OIDC giảm nhu cầu **lưu, chia sẻ và xoay vòng khóa dài hạn**, nhưng không thay thế bảo vệ code, token, log, runner hay cloud permissions.

### 2.2. Ví dụ trước và sau

**Thiết kế cũ, nên thay thế:** Pipeline đọc `AWS_ACCESS_KEY_ID` và `AWS_SECRET_ACCESS_KEY` từ repository variables, dù chỉ cần xem một bucket sandbox. PR code có thể bị sửa để sử dụng biến ngoài mục đích mong muốn nếu step nhận secret.

**Thiết kế mới:** Step sau merge vào `main`, có `deployment: staging`, nhận OIDC ID token. AWS chấp nhận token **chỉ khi** issuer/audience/repository/deployment environment phù hợp; role chỉ có `s3:ListBucket` với bucket lab. Khi step kết thúc và credential hết hạn, không còn khóa IAM user dài hạn được lưu trong YAML.

**Lưu ý:** Nếu một script đã không đáng tin nhưng được chạy bên trong step có role AWS, nó **vẫn có thể dùng quyền tạm thời đó**. Vì vậy một thay đổi trong YAML, dependency hoặc runner có thể là thay đổi bảo mật cần review.

## 3. Ba thành phần danh tính và một phiên cloud

~~~mermaid
sequenceDiagram
    participant Dev as Người phát triển/Reviewer
    participant BB as Bitbucket Pipelines
    participant IDP as Bitbucket OIDC issuer
    participant AWS as AWS IAM / STS
    participant S3 as Tài nguyên AWS
    Dev->>BB: Merge / chạy deployment step được phép
    BB->>IDP: Yêu cầu ID token của step có oidc: true
    IDP-->>BB: JWT đã ký: iss, aud, sub, exp...
    BB->>AWS: AssumeRoleWithWebIdentity + token
    AWS->>AWS: Xác minh issuer, signature/JWKS, aud, sub, thời hạn và trust policy
    alt Hợp lệ và được trust
        AWS-->>BB: Session credentials tạm thời của IAM role
        BB->>S3: Gọi API bằng session credentials
        S3-->>BB: Kết quả theo permissions policy
    else Không thỏa trust
        AWS-->>BB: AccessDenied / InvalidIdentityToken
    end
~~~

| Thành phần | Được tạo/quản lý bởi ai? | Vai trò |
| --- | --- | --- |
| **OIDC issuer/identity provider** | Bitbucket Cloud. | Phát hành JWT ID token, công bố issuer/discovery/JWKS để hệ thống đích xác minh. |
| **OIDC ID token** | Bitbucket cấp **cho step** có OIDC. | Chứng minh danh tính và ngữ cảnh thực thi (`iss`, `aud`, `sub`, `exp`...). |
| **IAM OIDC provider** | Quản trị viên AWS cấu hình. | Cho AWS biết **issuer nào** và **audience nào** được tin cậy. |
| **IAM role trust policy** | Quản trị viên AWS cấu hình. | Quy định **ai có thể assume role** bằng `sts:AssumeRoleWithWebIdentity`. |
| **IAM permissions policy** | Quản trị viên AWS cấu hình. | Quy định **role được làm gì** sau khi assume, ví dụ chỉ `s3:ListBucket`. |
| **STS session credentials** | AWS STS cấp khi exchange thành công. | Thông thường gồm access key ID, secret access key và session token có hạn dùng. |
| **AWS resource policy** | Dịch vụ/bucket/kho tài nguyên đích. | Có thể giới hạn thêm theo tài nguyên; IAM allow không luôn đồng nghĩa thao tác sẽ được chấp nhận. |

**Hai câu hỏi không được nhập làm một:** “Step nào được nhận role?” là **trust policy**; “Sau khi nhận role, step được phép gọi API nào?” là **permissions policy/resource policy**. Một trust policy rất chặt nhưng role có quyền `AdministratorAccess` vẫn nguy hiểm nếu code trong step bị chiếm quyền.

Nguồn chính thức: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) và [AWS — AssumeRoleWithWebIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html).

## 4. Hiểu JWT claims do Bitbucket phát hành

### 4.1. Nhóm claim quan trọng

| Claim | Cách hiểu | Kiểm tra ở đâu? |
| --- | --- | --- |
| `iss` | URL issuer của workspace Bitbucket. | Khớp OIDC provider được đăng ký trên cloud. |
| `aud` | Đối tượng nhận token (audience); có thể cấu hình audience tùy chỉnh. | Khớp client ID/audience cloud trust yêu cầu. |
| `sub` | Subject gắn với repository, tùy chọn environment và step UUID. | **Điều kiện trust** để không cấp role cho mọi repo/step. |
| `iat` | Thời điểm token được phát hành. | Kiểm tra tính hợp lệ theo thời gian. |
| `exp` | Thời điểm token hết hạn. | Không reuse token sau khi hết hạn. |
| `repositoryUuid` | Repository UUID. | Dùng xác định repo, không chỉ slug/name có thể thay đổi. |
| `workspaceUuid` | Workspace UUID. | Phân biệt workspace trong danh tính. |
| `stepUuid` / `pipelineUuid` | Định danh step/run. | Dùng cho điều tra và audit khi hệ thống đích hỗ trợ. |
| `deploymentEnvironment` | Tên môi trường nếu step là deployment. | Metadata hữu ích, nhưng **AWS IAM không hỗ trợ tùy ý mọi claim làm condition**. |
| `branchName` | Branch theo ngữ cảnh token. | Không mặc định dùng được như điều kiện IAM role trust của AWS. |

**ID token là JWT được ký**, không phải đoạn JSON không bảo vệ. Việc chỉ Base64-decode payload để xem claim **không phải xác minh chữ ký**. Resource server phải xác minh issuer, audience, signature theo JWKS, thời hạn và chính sách subject. **Không tải token thật lên trang JWT decoder bên thứ ba** để debug.

### 4.2. Cấu trúc `sub` của Bitbucket

Atlassian mô tả hai dạng subject:

~~~text
Không phải deployment step:
  {REPOSITORY_UUID}:{STEP_UUID}

Là deployment step:
  {REPOSITORY_UUID}:{ENVIRONMENT_UUID}:{STEP_UUID}
~~~

**Dấu ngoặc nhọn `{ }` ở trên phản ánh cách UUID xuất hiện trong giá trị mẫu của Bitbucket.** Khi viết IAM trust policy thật, hãy sao chép đúng UUID/subject format mà Bitbucket công bố, không tự xóa dấu ngoặc nhọn hoặc thay bằng tên `production`.

**Vì sao environment UUID quan trọng?** Nếu một role chỉ chấp nhận subject dạng `{repo}:{environment}:*`, một step ở **repository đó nhưng không được gắn deployment environment tương ứng** sẽ không khớp. Điều này giúp tách role staging/prod. Tuy nhiên nếu một developer có thể tạo step `deployment: production` mà không bị hạn chế, chỉ dựa vào UUID đó **chưa đủ** để ngăn truy cập production. Cần deployment permissions, branch restrictions và review.

### 4.3. Token ví dụ — chỉ metadata giả lập

~~~json
{
  "iss": "https://api.bitbucket.org/2.0/workspaces/example-workspace/pipelines-config/identity/oidc",
  "aud": "ari:cloud:bitbucket::workspace/EXAMPLE_WORKSPACE_UUID",
  "sub": "{EXAMPLE_REPOSITORY_UUID}:{EXAMPLE_ENVIRONMENT_UUID}:{EXAMPLE_STEP_UUID}",
  "repositoryUuid": "{EXAMPLE_REPOSITORY_UUID}",
  "workspaceUuid": "{EXAMPLE_WORKSPACE_UUID}",
  "deploymentEnvironment": "staging",
  "branchName": "main",
  "iat": 1700000000,
  "exp": 1700000900
}
~~~

Đây là **JSON minh họa**, không phải một JWT hợp lệ. Giá trị timestamp, UUID, URL workspace, signature đều giả định; **không** dùng JSON này thay cho token do Bitbucket phát hành. Để lấy giá trị thật cho cấu hình, dùng trang OIDC settings của repository và phía cloud, không chép từ ví dụ.

### 4.4. Audience tùy chỉnh

Bitbucket Cloud có thể cấu hình **OIDC audiences** tại step/global options theo tài liệu. Khi thay audience, **IAM OIDC provider client ID/trust policy phía AWS hoặc cấu hình WIF/Vault phải khớp giá trị thực được phát hành**. Không tạo audience tùy ý trong YAML rồi mong AWS vẫn nhận audience mặc định.

Một số resource server giới hạn số lượng/độ dài audiences; tài liệu Atlassian mô tả giới hạn khi tùy chỉnh. Bài lab dùng **audience do trang OIDC của Bitbucket hiển thị**, tránh thêm nhiều audiences không có nhu cầu.

Nguồn: [Atlassian — Bitbucket OIDC configuration and claims](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/) và [Atlassian — Deploy on AWS with OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/).

## 5. Chuẩn bị trước khi kết nối cloud

### 5.1. Checklist phân vai

| Vai trò | Quyền và trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Bitbucket repository admin/CI owner** | Bật Pipelines, xem OIDC identity, cấu hình deployment environment và YAML theo quy trình. | Phát tán registration token, cấp quyền write quá rộng. |
| **AWS IAM administrator** | Tạo OIDC provider, trust policy, IAM role và permissions policy giới hạn tài nguyên. | Tạo role chung cho mọi repo/step nếu chỉ một pipeline cần. |
| **Reviewer/security owner** | Review thay đổi YAML, trust conditions, scope, branch rules và bằng chứng test. | Phê duyệt dựa trên một build xanh mà chưa xem trust policy. |
| **Deployment operator** | Vận hành staging/prod theo runbook, theo dõi rollback, audit. | Dùng credential cá nhân dài hạn trong CI. |
| **Developer/learner** | Chạy lab read-only, ghi evidence, báo lỗi cấu hình. | Tự cấp quyền production hoặc thử khai thác role ngoài phạm vi. |

### 5.2. Những thứ cần có

1. Repository **Bitbucket Cloud** có Pipelines và `bitbucket-pipelines.yml` được review.
2. Một **deployment environment** (ví dụ `staging`) cấu hình trong **Repository settings → Pipelines → Deployments** nếu dùng role theo environment UUID.
3. Quyền xem **Repository settings → Pipelines → OpenID Connect** để lấy **Identity provider URL** và **Audience**.
4. Một **AWS account sandbox** hoặc cloud project thí nghiệm; owner IAM được phép tạo role/identity federation.
5. Một IAM role **chỉ đọc**, ví dụ xem tên role đang sử dụng hoặc liệt kê một bucket thử nghiệm.
6. Một step CI dùng image có **AWS CLI**, với log có kiểm soát và không có long-lived AWS credentials.
7. Branch restrictions/merge checks/deployment permissions phù hợp mức tin cậy, đặc biệt nếu có PR từ fork hoặc contributor không đáng tin.
8. Cloud audit logs và người chịu trách nhiệm sửa trust policy khi bị từ chối.

Không cần đăng nhập AWS bằng private key trong `bitbucket-pipelines.yml`. Nếu đội không có quyền quản trị AWS, bạn có thể hoàn thành bài bằng cách **phân tích trust policy giả lập** và ghi `NOT RUN` cho phần triển khai thật.

## 6. Lấy thông tin issuer, audience, UUID trong Bitbucket

### 6.1. Thao tác trên giao diện

1. Đăng nhập tài khoản được cấp quyền vào **repository chính xác**.
2. Mở **Repository settings**.
3. Trong phần **Pipelines**, chọn **OpenID Connect**.
4. Sao chép **Identity provider URL** và **Audience** vào kênh cấu hình được tổ chức phê duyệt.
5. Quan sát các **UUID/claims mẫu** của workspace, repository và deployment environment trong trang này.
6. Nếu phân biệt staging/production, chọn đúng deployment environment trong phần dữ liệu mẫu và đối chiếu **environment UUID**, không nhầm với tên hiển thị.
7. Ghi lại issuer/audience/UUID đã dùng trong IAM change request; những thông tin định danh này **không phải access token**, nhưng vẫn có thể là metadata nội bộ cần kiểm soát chia sẻ.

URL issuer thường có dạng:

~~~text
https://api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc
~~~

**Không tự suy ra issuer chỉ từ tên workspace.** Lấy **đúng URL** Bitbucket hiển thị và sử dụng nguyên vẹn tại cloud. Nếu workspace slug đổi hoặc cấu hình thay đổi, cần kiểm tra lại provider/trust.

### 6.2. Hai tên cần phân biệt

| Giá trị | Ví dụ minh họa | Mục đích |
| --- | --- | --- |
| **Issuer URL đầy đủ** | `https://api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc` | AWS đăng ký IAM OIDC provider và kiểm tra issuer. |
| **Provider path không gồm https://** | `api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc` | Xuất hiện trong AWS provider ARN và **condition-key prefix**. |
| **Audience** | Giá trị `ari:cloud:bitbucket::workspace/...` thật từ Bitbucket. | Dùng ở IAM OIDC provider client ID và điều kiện `:aud`. |
| **Repository UUID** | `{REPOSITORY_UUID}`. | Phần đầu của subject `sub`. |
| **Environment UUID** | `{ENVIRONMENT_UUID}`. | Phần giữa của `sub` ở deployment step. |

Trong policy AWS, **provider ARN không có tiền tố `https://`**, còn trường giá trị issuer khi tạo Identity provider là URL HTTPS đầy đủ. Nhập nhầm hai định dạng là nguyên nhân phổ biến khiến cloud không xác thực được.

### 6.3. Không lưu token thật như dữ liệu cấu hình

Trang OpenID Connect có thể hiển thị **example payload** các claims. Chỉ cần lưu các UUID/định danh được cho phép. Không in `BITBUCKET_STEP_OIDC_TOKEN` vào log, PR comment, Jira hoặc công cụ decode JWT trực tuyến. **ID token có hạn dùng vẫn là credential** và có thể bị sử dụng trong cửa sổ hiệu lực.

## 7. Tạo AWS IAM OIDC provider và role an toàn

> **Chỉ người có quyền IAM trên AWS sandbox được thực hiện các bước thay đổi cấu hình dưới đây.** Người học không có quyền IAM hãy đọc và giải thích policy, không yêu cầu token admin hoặc tự áp dụng vào production.

### 7.1. Đăng ký provider

Trong AWS console:

1. Vào **IAM → Identity providers → Add provider**.
2. Chọn **OpenID Connect**.
3. Điền **Provider URL** từ trang Bitbucket OIDC; giữ đúng issuer/workspace.
4. Điền **Audience** từ Bitbucket thành client ID.
5. Tạo provider và kiểm tra ARN của nó:

~~~text
arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc
~~~

`123456789012` là account ID giả định; `WORKSPACE_SLUG` là placeholder. Không sửa đường dẫn `pipelines-config/identity/oidc` bằng một URL API chung khác. Với TLS/trust certificate, làm theo hướng dẫn hiện hành của AWS/Atlassian; không sao chép một thumbprint tĩnh từ bài học vào production rồi bỏ qua kiểm tra nhà cung cấp.

### 7.2. Tạo IAM role và hai chính sách riêng

Tạo role tên ví dụ `bb-lab-staging-readonly`. Khi tạo, đặt trusted entity là **Web identity**, chọn đúng OIDC provider và audience, rồi gắn một **permissions policy ít quyền**. Sau đó siết chặt **trust relationship** của role. Một role chỉ nên phục vụ một phạm vi rõ ràng, ví dụ staging read-only, thay vì role chung cho test và production deployment.

**Trust policy** trả lời “step nào có thể assume role?”. **Permissions policy** trả lời “role đó được gọi API nào?”. Các phần tiếp theo minh họa riêng hai policy.

### 7.3. Trust policy ví dụ: chỉ repository và staging environment

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc:aud": "BITBUCKET_AUDIENCE_FROM_UI"
        },
        "StringLike": {
          "api.bitbucket.org/2.0/workspaces/WORKSPACE_SLUG/pipelines-config/identity/oidc:sub": "{REPOSITORY_UUID}:{STAGING_ENVIRONMENT_UUID}:*"
        }
      }
    }
  ]
}
~~~

**Không sao chép nguyên JSON này vào AWS**: phải thay các placeholder bằng account ID, workspace slug, audience, **UUID thật có dấu ngoặc nhọn** và environment UUID lấy từ Bitbucket. Đây là **mẫu policy có hạn chế repository + environment**, không phải role production đã được kiểm toán.

Cách đọc:

- `Principal.Federated` chỉ tin **OIDC provider của workspace cụ thể** đã đăng ký.
- `Action=sts:AssumeRoleWithWebIdentity` cho phép đổi ID token thành STS session khi điều kiện phù hợp.
- `StringEquals ...:aud` buộc audience chính xác.
- `StringLike ...:sub` yêu cầu **repository UUID và staging environment UUID** chính xác; `*` chỉ đại diện phần **step UUID**, không nới rộng tùy ý sang repository/môi trường khác.

**Đừng dùng `sub: "*"` hoặc chỉ kiểm tra `aud`** để cho mọi repo cùng audience assume role. Và đừng nghĩ rằng có thể viết tùy ý `...:branchName` trong AWS condition: AWS IAM chỉ hỗ trợ **tập claim có thể sử dụng làm condition keys**. Với Bitbucket, Atlassian thiết kế `sub` để mã hóa repo/environment cho các ràng buộc phù hợp AWS.

### 7.4. Vai trò deployment UUID trong trust policy

Giả sử:

~~~text
Repo: checkout-api
Repo UUID: {R}
Staging environment UUID: {S}
Production environment UUID: {P}

sub của staging step:    {R}:{S}:{STEP1}
sub của production step: {R}:{P}:{STEP2}
sub của step thường:     {R}:{STEP3}
~~~

Trust pattern `{R}:{S}:*` chỉ khớp trường hợp **staging step** trong ví dụ. Không khớp step thường hoặc production step, ngay cả khi chúng xuất phát cùng repository. Mẫu dùng `{R}:*` **rộng hơn**, có thể chấp nhận cả các deployment environments khác của repo; vì vậy **không phù hợp để bảo vệ role production** khi có thể ràng buộc môi trường.

**Quan trọng:** Chỉ yêu cầu `deployment: staging` trong YAML không đủ an toàn nếu bất kỳ người có quyền sửa/chạy pipeline nào cũng có thể tạo một staging step. Ràng buộc AWS theo `sub` phải đi cùng **Bitbucket deployment permissions/branch restrictions** và kiểm soát người sửa YAML. **Không đồng nhất environment UUID với authorization của con người.**

### 7.5. Permissions policy ví dụ: chỉ liệt kê một bucket lab

Role staging read-only có thể gắn policy:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListLabBucketOnly",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::training-oidc-lab-bucket"
    }
  ]
}
~~~

Đây là **policy minh họa**, bucket là giả định. Nó không cho phép `s3:PutObject`, `s3:DeleteObject` hay `iam:*`; cũng không cho phép đọc object bằng `s3:GetObject`. Trong thực tế, yêu cầu kỹ thuật cụ thể có thể cần thêm permissions/resource conditions, nhưng phải review độc lập, không mặc định cấp `s3:*` hoặc `AdministratorAccess`.

### 7.6. Lưu ý về nhiều lớp policy ở AWS

STS role session còn chịu các ràng buộc của **AWS Organizations SCP, permission boundaries, session policies, resource-based policies, explicit denies** và điều kiện dịch vụ. Vì vậy:

- **Assume role thành công nhưng S3 bị `AccessDenied`** thường là vấn đề **authorization/resource** — khác lỗi OIDC trust.
- **Assume role bị `AccessDenied`** thường cần xem **trusted principal/issuer/aud/sub** trước.
- CloudTrail/AWS audit giúp xác định assumed role/session và API đã gọi.
- Session duration do AWS role/STS giới hạn; đừng yêu cầu thời hạn vượt chính sách hoặc copy credentials sang job chạy lâu hơn.

Nguồn: [Atlassian — Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/), [AWS — IAM role trust policies](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles.html), [AWS — IAM permissions](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html).

## 8. Cấu hình Bitbucket Pipelines dùng AWS web identity

### 8.1. `oidc: true` thuộc **step**, không phải secret variable

Để Bitbucket phát hành OIDC token cho step, khai báo:

~~~yaml
pipelines:
  custom:
    oidc-lab:
      - step:
          name: OIDC enabled for this step
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC token is present; its value was not printed"
~~~

Trong các ví dụ cơ bản, nên **khai báo `oidc: true` tường minh** ở từng step thực sự cần token. Nếu không cấp OIDC cho step, `BITBUCKET_STEP_OIDC_TOKEN` có thể không tồn tại và request trao đổi sẽ không thành công. Không dùng `echo "$BITBUCKET_STEP_OIDC_TOKEN"` để kiểm tra kết quả; **`test -n` chỉ xác nhận token tồn tại**, không cho biết AWS đã chấp nhận.

**Điểm cần phân biệt:** Token này **không phải AWS credential**. Muốn gọi AWS API, phải cấu hình một OIDC provider và IAM role phía AWS, rồi dùng SDK/CLI đổi token thành STS session.

### 8.2. YAML thực hành chỉ đọc trong AWS sandbox

Đoạn `bitbucket-pipelines.yml` dưới đây là **một cấu hình đầy đủ** cho repository thử nghiệm. Nó dùng image có **AWS CLI**, branch `main` và deployment environment `staging`. Không thực hiện deploy và không sửa tài nguyên cloud.

~~~yaml
image: amazon/aws-cli

pipelines:
  branches:
    main:
      - step:
          name: Verify staging OIDC role
          deployment: staging
          oidc: true
          max-time: 5
          script:
            - export AWS_DEFAULT_REGION="ap-southeast-1"
            - export AWS_REGION="$AWS_DEFAULT_REGION"
            - export AWS_ROLE_ARN="arn:aws:iam::123456789012:role/bb-lab-staging-readonly"
            - umask 077
            - export AWS_WEB_IDENTITY_TOKEN_FILE="$(mktemp)"
            - trap 'rm -f "$AWS_WEB_IDENTITY_TOKEN_FILE"' EXIT
            - printf '%s' "$BITBUCKET_STEP_OIDC_TOKEN" > "$AWS_WEB_IDENTITY_TOKEN_FILE"
            - aws sts get-caller-identity --query Arn --output text
~~~

**Phải thay** `123456789012` và role name theo **AWS sandbox được quản trị viên phê duyệt**; `ap-southeast-1` chỉ là vùng minh họa. Muốn chạy được, Bitbucket phải có environment `staging`, role AWS phải trust **repo + staging UUID**, runner/image phải dùng được AWS CLI và mạng tới AWS STS.

**Không có khóa AWS dài hạn trong YAML.** `AWS_ROLE_ARN` chỉ là định danh role; nó **không phải secret**. Vai trò được nhận phụ thuộc ID token và trust policy, không phải vì script ghi một ARN là AWS sẽ tự cấp quyền.

### 8.3. Tại sao lại có một file token tạm?

AWS CLI/SDK hỗ trợ **web identity provider** khi có:

~~~text
AWS_ROLE_ARN
AWS_WEB_IDENTITY_TOKEN_FILE
AWS_DEFAULT_REGION / AWS_REGION khi dịch vụ yêu cầu
~~~

CLI đọc **OIDC ID token từ file**, gọi STS AssumeRoleWithWebIdentity để lấy session credentials và tự ký các API request tiếp theo. Nhờ đó script không phải in kết quả `AssumeRoleWithWebIdentity` chứa `SecretAccessKey`/`SessionToken`.

Trong YAML:

- `mktemp` tạo một file tạm; `umask 077` hạn chế quyền file.
- `printf '%s'` đưa token vào file mà **không in ra build log**; không bật shell trace.
- `trap ... EXIT` xóa file khi shell kết thúc theo cách thông thường. **Không coi trap là bảo đảm xóa dữ liệu khỏi ổ đĩa trong mọi tình huống crash/host compromise**.
- File tạm được tạo trong thư mục OS tạm, **không được khai báo artifact/cache**.
- AWS SDK/CLI có thể đọc file nhiều lần nếu cần refresh/retry; đừng xóa file trước khi tất cả AWS commands hoàn tất.

**Quan trọng về precedence:** Nếu trong môi trường còn `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` hoặc `AWS_SESSION_TOKEN` do cấu hình cũ, AWS credential provider chain có thể chọn **credential khác OIDC**. Hãy **gỡ bỏ các biến khóa dài hạn khỏi phạm vi step/repository/workspace**, tránh kết luận sai rằng OIDC đã hoạt động chỉ vì `aws sts get-caller-identity` thành công.

### 8.4. Lệnh kiểm chứng kết quả đúng mức

~~~bash
aws sts get-caller-identity --query Arn --output text
~~~

Lệnh này cho biết **ARN của phiên AWS identity hiện tại**, thường chứa `assumed-role/bb-lab-staging-readonly/...` khi web identity thành công. ARN là thông tin định danh, **không phải secret key**, nhưng vẫn có thể là metadata nội bộ nên chỉ in ở môi trường lab/log có quyền. Không dùng lệnh:

~~~text
Không nên in:
- aws sts assume-role-with-web-identity (toàn bộ JSON response)
- env hoặc printenv toàn bộ biến
- cat file chứa ID token
- Debug/verbose SDK có thể chứa request headers hoặc credentials
~~~

**Để chứng minh quyền tối thiểu**, IAM owner có thể cho phép lab gọi `aws s3 ls s3://training-oidc-lab-bucket` nếu bucket thử nghiệm tồn tại và policy đã cấp `s3:ListBucket`. Không thử với bucket của khách hàng hoặc production; không cần ghi object để hoàn thành bài.

### 8.5. Cách gọi STS trực tiếp và khi nào không nên dùng

Atlassian cũng minh họa:

~~~bash
aws sts assume-role-with-web-identity \
  --role-arn "arn:aws:iam::123456789012:role/bb-lab-staging-readonly" \
  --role-session-name "bitbucket-lab" \
  --web-identity-token "$BITBUCKET_STEP_OIDC_TOKEN" \
  --duration-seconds 900
~~~

**Lưu ý đây là cú pháp minh họa, không phải lệnh cần thực thi trong bài lab.** Theo cách gọi trực tiếp này, phản hồi API có **temporary access key, secret key và session token**: nếu chạy trong CI mà để CLI in JSON, các giá trị có thể đi vào build log. Vì vậy **ưu tiên web identity provider chain qua token file** như mẫu 8.2, hoặc xử lý response trong chương trình bảo mật không log credentials.

`--duration-seconds` phải thỏa giới hạn STS/role thực tế. Credential tạm thời vẫn nhạy cảm trong thời hạn sử dụng; không đưa vào artifacts/cache, Docker layers hoặc external logs.

Nguồn: [Atlassian — Deploy on AWS using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/), [AWS CLI — Credential provider chain](https://docs.aws.amazon.com/cli/latest/userguide/cli-chap-configure.html), [AWS CLI — AssumeRoleWithWebIdentity](https://docs.aws.amazon.com/cli/latest/reference/sts/assume-role-with-web-identity.html).

## 9. Bảo vệ môi trường staging và production

### 9.1. OIDC trust chỉ là **một lớp** quyền

Một pipeline có `oidc: true` không mặc nhiên có quyền truy cập AWS. Tuy nhiên, **nếu IAM trust policy cho phép quá rộng**, một step không được kỳ vọng có thể assume role. Hãy kết hợp:

| Lớp | Trách nhiệm | Không làm được một mình |
| --- | --- | --- |
| **Bitbucket branch restrictions** | Giới hạn push/merge vào `main`, `release/*`. | Không kiểm soát API cloud nếu role trust rộng. |
| **Pull request review/merge checks** | Kiểm tra test, approvals, tasks trước merge. | Không bảo vệ secret nếu một PR step đã chạy với role. |
| **Deployment environment** | Phân biệt `testing`, `staging`, `production` và gắn UUID vào OIDC `sub`. | Tên environment không tự thay IAM/ACL. |
| **Deployment permissions** | Giới hạn actor/branch được deploy theo khả năng gói. | Không tự giới hạn cloud permissions. |
| **AWS IAM trust** | Giới hạn provider, audience, repository, environment có thể assume role. | Không quy định chi tiết từng API dịch vụ đích. |
| **AWS IAM permissions** | Chỉ cấp các hành động/tài nguyên thật sự cần. | Không kiểm soát ai sửa YAML ở Bitbucket. |
| **Runner và network policy** | Cô lập host, secrets, egress và build context. | Không xác minh ý định nghiệp vụ của người deploy. |
| **Cloud audit and monitoring** | Ghi lại role session và hành động đáng ngờ. | Không thay preventive access controls. |

### 9.2. Môi trường staging và production dùng **hai role riêng**

Ví dụ quy ước:

| Environment | AWS role | Quyền | Ai được chạy? |
| --- | --- | --- | --- |
| `staging` | `bb-checkout-staging-readonly` | Đọc bucket test, kiểm tra danh tính. | CI actor được phép tại staging. |
| `production` | `bb-checkout-production-deploy` | Chỉ deploy đúng artifact/resource production đã duyệt. | Operator/nhóm được phép theo deployment policy. |

**Không** dùng role production để kiểm tra một bài lab chỉ đọc. Mỗi role phải trust **environment UUID tương ứng**, có permissions policy riêng và được review bởi owner môi trường.

### 9.3. Manual deployment step — chỉ là ví dụ cấu trúc

Trong một repository có quy trình phát hành được phê duyệt, pipeline có thể tổ chức:

~~~yaml
image: amazon/aws-cli

pipelines:
  branches:
    main:
      - step:
          name: Validate merged main
          script:
            - echo "Run approved build and tests here"

      - step:
          name: Manually verify production identity
          trigger: manual
          deployment: production
          oidc: true
          script:
            - echo "This is an illustrative protected step"
            - echo "No deployment or token exchange is performed"
~~~

Ví dụ **không deploy production**: nó chỉ trình bày **vị trí** của manual step, deployment context và OIDC. Muốn chạy cloud thật phải cấu hình role riêng, trust policy, credential handling, artifact integrity, environment permissions, rollback và kiểm tra bảo mật.

**Manual step không được là step đầu tiên của pipeline**; toàn bộ pipeline chạy thủ công nên được định nghĩa dưới `pipelines.custom`. Và manual trigger **không thay quyền**: người nào được bấm, policy nào chặn, có cần approval và môi trường nào thực sự nhận role phải được cấu hình ngoài YAML theo tính năng hiện hành.

### 9.4. Premium deployment permissions và giới hạn

Tài liệu Atlassian nêu **custom deployment permissions theo users/groups** là tính năng **Premium**. Khi bật, nhóm có thể chỉ định ai được khởi chạy deployment trong môi trường nhất định; các pipeline tự động có thể bị **pause** chờ người đủ quyền tiếp tục theo cấu hình. Cần kiểm tra gói đang sử dụng trước khi dựa vào tính năng này như một policy bắt buộc.

Với gói hoặc cấu hình không hỗ trợ đầy đủ, hãy sử dụng **cloud-side IAM trust/permissions**, branch restrictions và quy trình release được duyệt; không giả định mọi cảnh báo trên UI đều ngăn deploy.

Nguồn: [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) và [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/).

## 10. Bảo vệ từ PR đến runner và source code

### 10.1. OIDC không tự phân biệt code tốt với code xấu

Bitbucket phát hành token để mô tả **danh tính/ngữ cảnh step**, không đánh giá xem code được chạy có an toàn về nghiệp vụ hoặc supply chain không. Nếu YAML hoặc dependency bị thay đổi để gọi một endpoint ngoài, một step đã assume role vẫn có thể sử dụng temporary credentials trong giới hạn role policy.

**Không nên:**

- Bật `oidc: true` và cấp production role cho mọi `pull-requests: '**'`.
- Chạy PR từ fork hoặc source chưa tin cậy trên self-hosted runner có network tới production.
- Đặt cloud role quá rộng chỉ để tránh phải thêm một quyền đọc cụ thể.
- Tin rằng environment UUID trong `sub` tự cấm mọi người tạo deployment step.
- Chỉ kiểm tra build status xanh mà không review thay đổi `bitbucket-pipelines.yml`, Docker image, external pipe và scripts được gọi.

### 10.2. PR pipeline và merge result

Theo tài liệu Bitbucket Cloud, PR pipelines thường kiểm tra **code sau khi mô phỏng merge destination vào source**. Bởi vậy:

- `BITBUCKET_COMMIT` là commit kích hoạt pipeline.
- `git rev-parse HEAD` trong job có thể phản ánh merge result, không phải chỉ source tip.
- `BITBUCKET_PR_DESTINATION_COMMIT` ghi lại destination được dùng trong ngữ cảnh PR.
- Một report kết quả quét PR **không nên được gán nhầm** cho một source SHA/tree khác khi publish.

Đối với deployment, thường lựa chọn **artifact đã build/được xác minh trên commit được phê duyệt**, tránh compile lại mã thay đổi không kiểm soát ngay trước production. OIDC giải quyết **cloud authentication**, không giải quyết **artifact provenance**, nên cần CI test, release tags/commit SHA, approvals và integrity checks riêng.

### 10.3. Runner, logs và token path

| Đường rò rỉ | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| `BITBUCKET_STEP_OIDC_TOKEN` bị in trong logs | ID token có thể được dùng khi còn hạn. | Không `echo` token, không bật `set -x`/verbose auth logging. |
| File token bị đưa vào artifact | Người có quyền artifact có thể đọc dữ liệu. | Dùng temp file ngoài thư mục clone, không upload, xóa sau khi dùng. |
| STS JSON bị in ra output | Session credentials bị lộ. | Dùng credential provider chain; chỉ in ARN/trạng thái không nhạy cảm. |
| Docker build args/layers | Secret/session có thể tồn tại trong image history/cache. | Không truyền token bằng `ARG` hay copy vào build context. |
| Shared output variables | Credential có thể đi qua bước khác. | Chỉ chia sẻ metadata không bí mật, không shared JWT/session. |
| Self-hosted runner có host access | Mã step có thể đọc host/environment/network nhạy cảm. | Tách runner/tenant, hạn chế egress, credential và quyền host. |
| Webhook/notification bot | Bot sao chép logs/headers tới nơi khác. | Chỉ gửi run ID, link có phân quyền và trạng thái. |
| Legacy AWS keys vẫn tồn tại | SDK chọn credential dài hạn thay OIDC. | Xóa/rotate key cũ, xác minh assumed role bằng STS. |

**Hãy xử lý temporary credential như secret thật.** Mặc dù có hạn dùng, credential có thể đủ thời gian để đọc dữ liệu hoặc thực hiện tác vụ có hại nếu IAM permissions rộng.

### 10.4. Token trong file tạm và vòng đời step

Lệnh `trap` giúp cleanup khi step hoàn tất bình thường, nhưng không thể bảo đảm xóa file sau **kill -9**, sự cố host, backup hoặc runner compromise. Với self-hosted runner:

- Dùng host/worker được quản lý và cleanup theo policy.
- Hạn chế đọc `/tmp` và filesystem giữa các tenants/jobs.
- Không giữ lại credential trong workspace sau build.
- Không mở debug shell truy cập step chứa secret cho nhiều người.
- Cân nhắc ephemeral runner hoặc cơ chế cô lập thích hợp nếu workload rủi ro cao.

Nguồn: [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/), [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 11. Ngoài AWS: cách ánh xạ OIDC cho GCP, Azure và Vault

OIDC là chuẩn chung; **cách đổi token và cấu hình quyền phụ thuộc dịch vụ đích**. Không copy nguyên AWS IAM JSON sang GCP hoặc Azure.

| Dịch vụ | Thành phần federation đích | Quy trình mức cao | Điểm cần giới hạn |
| --- | --- | --- | --- |
| **AWS** | IAM OIDC provider, IAM role, STS. | ID token → `AssumeRoleWithWebIdentity` → temporary AWS session. | `iss`, `aud`, `sub` repo/environment, IAM permissions. |
| **Google Cloud** | Workload Identity Pool/Provider, service account hoặc trực tiếp resource access. | OIDC token → Google STS/WIF → credential có thời hạn, sử dụng qua SDK/CLI. | Issuer, audience, attribute mappings/conditions, resource/service account IAM. |
| **Microsoft Azure / Entra ID** | Federated identity credential của app/service principal hoặc managed identity phù hợp. | OIDC assertion → token endpoint/federation → Azure access token. | Issuer, subject, audience, app/role/RBAC và quyền deploy. |
| **HashiCorp Vault** | JWT/OIDC auth method cùng role và policy. | Bitbucket JWT → Vault JWT auth → Vault token có hạn dùng. | Bound issuer/audience/claims, Vault policies, TTL, secret paths. |

### 11.1. Google Cloud Workload Identity Federation

Trong GCP, một administrator thiết lập **Workload Identity Pool/Provider** tin cậy Bitbucket issuer, cấu hình **attribute mapping** của claims và **attribute conditions** phù hợp. Workload có thể được cấp quyền trực tiếp vào tài nguyên hoặc impersonate một service account nếu policy cho phép.

Những điểm cần xác minh:

1. `issuer_uri` trùng chính xác issuer từ Bitbucket OIDC.
2. Audience/token exchange đúng theo yêu cầu provider.
3. Repository identity, environment và provenance được ánh xạ rõ, không cho toàn workspace tùy ý lấy quyền.
4. Service account có IAM roles tối thiểu; không dùng `Owner` chỉ để upload artifact.
5. Credential configuration file không chứa long-lived private key nhưng vẫn cần bảo vệ token/short-lived output nếu có.

Không khẳng định mọi claim Bitbucket đều có thể dùng trực tiếp trong mọi **Google IAM condition**: cách attribute mapping và policy có cú pháp riêng. Hãy tham chiếu tài liệu GCP hiện hành để cấu hình cụ thể.

### 11.2. Azure/Entra federated credentials

Với Azure, cần một **federated identity credential** ràng buộc issuer, subject và audience cho danh tính ứng dụng hoặc managed identity thích hợp; sau đó RBAC quyết định quyền lên subscription/resource group. Kiểm tra Azure có hỗ trợ chính xác **subject format Bitbucket** đã chọn, và cách cấu hình token exchange cho workload. Không phát triển bằng một long-lived client secret chỉ vì federation ban đầu bị từ chối.

### 11.3. HashiCorp Vault JWT authentication

Với Vault, role có thể kiểm tra JWT issuer/audience/bound claims, rồi cấp Vault token có TTL và policies giới hạn secret paths. Vault token phát hành **vẫn là secret**; không xuất vào logs hoặc artifacts. Đây là mẫu hữu ích khi nhóm dùng Vault để cấp **credential động** cho cơ sở dữ liệu, cloud hoặc service API.

**Mẫu chung:** Identity proof (`iss/aud/sub`) → federation policy → short-lived credential → resource permission. Bốn nền tảng khác nhau về cú pháp và lifecycle, nhưng không nền tảng nào biến một **role quá quyền** thành an toàn chỉ nhờ OIDC.

Nguồn: [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/), [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation), [Microsoft — Workload identity federation](https://learn.microsoft.com/entra/workload-id/workload-identity-federation), [Vault — JWT/OIDC auth](https://developer.hashicorp.com/vault/docs/auth/jwt).

## 12. Chẩn đoán lỗi OIDC và AWS STS theo từng lớp

### 12.1. Bước chẩn đoán an toàn

Khi một job `oidc: true` bị lỗi, **không bật verbose output chứa token hoặc temporary credential**. Hãy xác minh từ ngoài vào trong:

1. **Trigger/step:** Job chạy đúng branch, repository và deployment environment? Step có `oidc: true` và có được cấp quyền chạy deployment?
2. **OIDC token existence:** `BITBUCKET_STEP_OIDC_TOKEN` có tồn tại trong step không? Không cần xem giá trị.
3. **Issuer/audience:** Identity provider URL và Audience ở Bitbucket có khớp AWS IAM OIDC provider không?
4. **Trust conditions:** `sub` của deployment step có đúng **repo UUID + environment UUID + step UUID** không? Pattern có dùng dấu ngoặc nhọn không?
5. **Role identity:** `AWS_ROLE_ARN` có trỏ đúng account/role; `AWS_WEB_IDENTITY_TOKEN_FILE` có trỏ tới file đọc được không?
6. **Credential provider chain:** AWS CLI có đang sử dụng **static keys còn sót**, profile hoặc instance credentials thay vì web identity không?
7. **STS success:** Nếu đã assume role, `aws sts get-caller-identity` cho thấy đúng **assumed role** chưa?
8. **Resource permission:** Nếu STS thành công nhưng API resource fail, kiểm tra permissions policy, resource policy, SCP/explicit deny và region.
9. **Network/tooling:** Runner, image, DNS/TLS, proxy và AWS CLI/SDK có truy cập được endpoints cần thiết không?
10. **Audit:** Liên hệ owner IAM để đối chiếu CloudTrail; ghi pipeline ID, step ID, thời điểm, role ARN và error category, **không đính kèm JWT/temporary secrets**.

### 12.2. Bảng lỗi phổ biến

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra/khắc phục |
| --- | --- | --- |
| `BITBUCKET_STEP_OIDC_TOKEN` rỗng | Step chưa bật OIDC, YAML sai cấp, chạy không đúng Pipelines step. | Kiểm tra `oidc: true` tại step, trigger và file YAML của commit thực tế. |
| AWS trả `InvalidIdentityToken: Incorrect token audience` | Audience trong token không khớp client ID của AWS IAM OIDC provider. | Sao chép **Audience từ trang OIDC Bitbucket**, rà soát audiences tùy chỉnh. |
| AWS trả `InvalidIdentityToken` khác | Issuer sai, token quá hạn, chữ ký/JWKS/TLS không được xác minh. | Kiểm tra provider URL, thời gian, endpoint và lỗi AWS; không decode token bằng web công khai. |
| `AccessDenied` tại `AssumeRoleWithWebIdentity` | `sub`/`aud`/principal không khớp trust conditions, hoặc policy từ chối. | So repository/environment UUID và role trust; không nới `sub` thành `*` để “chạy được”. |
| Role có staging UUID nhưng step thiếu `deployment: staging` | Subject token có dạng **không chứa environment UUID**, nên không khớp. | Gắn đúng deployment step và kiểm soát quyền actor. |
| Đã gắn `deployment: production` nhưng nhận staging role | `AWS_ROLE_ARN` hoặc trust policy/env variable đang trỏ sai. | Kiểm tra role ARN và environment scope; dùng role riêng từng môi trường. |
| `NoCredentialProviders` / `Unable to locate credentials` | Không có token file/role ARN hoặc SDK không hỗ trợ/config sai. | Xác minh biến bằng `test -n`, file path, AWS CLI/SDK và cấu hình. |
| `AWS_WEB_IDENTITY_TOKEN_FILE` không đọc được | Đường dẫn sai, file đã xóa, permissions sai hoặc shell khác. | Dùng `mktemp`, quyền file phù hợp và giữ file đến hết lệnh AWS. |
| AWS CLI chạy nhưng principal là IAM user cũ | SDK/CLI chọn `AWS_ACCESS_KEY_ID`/profile tồn đọng. | Xóa static creds cũ khỏi CI và xác minh assumed-role identity. |
| `aws sts get-caller-identity` trả đúng role nhưng `aws s3 ls` bị từ chối | Assume thành công, **IAM/resource permissions không cho thao tác**. | Kiểm tra `s3:ListBucket` và bucket ARN/policy, không sửa trust bừa bãi. |
| AWS role ARN sai account | Copy role của môi trường khác. | Xác minh IAM owner, account ID và namespace role. |
| `ExpiredToken`/token invalid sau job lâu | Token/STS credentials hết hạn hoặc TTL không đủ. | Thiết kế bước ngắn, dùng refresh qua SDK theo cơ chế hỗ trợ; không cache token qua steps. |
| OIDC token exchange fail trên self-hosted runner | DNS/proxy/firewall/TLS tới AWS/Bitbucket không đúng. | Kiểm tra network đúng domain, không tắt TLS certificate verification. |
| `aws: command not found` | Image/runner không có AWS CLI. | Dùng image được duyệt có AWS CLI hoặc cài dependency theo chính sách. |
| Pipeline xanh dù chưa assume role | Step chỉ chạy `echo`/test sự hiện diện, chưa gọi STS. | Dùng `get-caller-identity` trong lab, xác minh AWS principal thật. |
| Production role assume được từ step không mong muốn | Trust quá rộng, actor có quyền khai báo deployment step. | Thu hẹp `sub`/`aud`, deployment permissions và branch review; mở sự cố nếu cần. |
| Thêm audience mới rồi chỉ AWS fail | Cloud provider client ID chưa khớp OIDC `aud` thực tế. | Rà soát cả issuer, audience và nơi cấu hình lại ở AWS. |
| Job dùng credential tạm nhưng vẫn bị lộ qua artifact | File token/STS response bị thu thập bởi artifact/cache/log collector. | Cô lập, giảm quyền, xóa bản sao theo quy trình và đánh giá session đang còn hạn. |

**Không “sửa” `AccessDenied` bằng cách** gắn `AdministratorAccess` hoặc thay mọi condition thành wildcard. Đây là lỗi cấu hình/trust cần xác định nguyên nhân, không phải tín hiệu role phải có quyền lớn.

Nguồn: [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/) và [Atlassian — Incorrect token audience](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-pipeline-build-failing-with-an-error-occurred-invalididentitytoken-when-calling-the-assumerolewithwebidentity-operation-incorrect-token-audience/).

## 13. Kiểm chứng và quan sát một lần assume role thành công

### 13.1. Bằng chứng tối thiểu từ Bitbucket

Sau khi chạy **repository lab có quyền**:

~~~text
Workspace/repository: training-team/checkout-oidc-lab
Trigger: branches.main
Deployment environment: staging
Pipeline run/build number: ...
Commit SHA: ...
Step OIDC enabled: Yes
OIDC token printed: No
Cloud provider: AWS
Expected IAM role: bb-lab-staging-readonly
AWS get-caller-identity result: assumed-role/... (redacted if needed)
Resource operation: read-only / NOT RUN
Runner/image used: ...
Final status and evidence link: ...
~~~

Thông tin `run ID`, `source/merge commit`, `deployment environment` và assumed-role ARN giúp phân biệt test đúng phiên bản với một build cũ. Không ghi `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, OIDC JWT hay toàn bộ HTTP headers vào biên bản.

### 13.2. Bằng chứng tối thiểu từ AWS

IAM/cloud owner có thể kiểm tra:

- OIDC identity provider đã đăng ký đúng issuer/audience.
- Role trust có điều kiện `sub` cụ thể thay vì wildcard quá rộng.
- IAM role permissions chỉ cho phép tài nguyên sandbox dự kiến.
- CloudTrail hoặc cơ chế audit tương ứng ghi nhận **STS role assumption** và những API calls phát sinh.
- Không còn IAM access key dài hạn được dùng từ repo lab cho cùng nhiệm vụ.
- Không có API writes hay vượt quyền trong lần thử chỉ đọc.

CloudTrail có thời gian ghi nhận/khả năng hiển thị tùy cấu hình; đừng hứa tất cả sự kiện đều hiện ngay lập tức ở một màn hình cụ thể.

### 13.3. Khi một lệnh cho thấy role đúng nhưng test vẫn không đạt

`get-caller-identity` có thể chạy thành công mà không có nghĩa role được phép truy cập S3/ECR. Ngược lại, thao tác S3 `AccessDenied` không chứng minh OIDC thất bại. Hãy báo riêng:

~~~text
IDENTITY_EXCHANGE = PASS / FAIL / NOT RUN
ROLE_MATCH = PASS / FAIL / NOT RUN
RESOURCE_PERMISSION = PASS / FAIL / NOT RUN
ENVIRONMENT_RESTRICTION = PASS / FAIL / NOT RUN
CI_MERGE_CHECKS = PASS / FAIL / NOT RUN
~~~

Đây là **các trạng thái đánh giá của bài lab**, không phải kết quả hay trạng thái chính thức của API Bitbucket/AWS.

## 14. Quản lý vòng đời và xử lý sự cố credential tạm thời

### 14.1. Credential ngắn hạn vẫn cần ứng phó sự cố

Một OIDC token hoặc STS session credential có thể bị lộ qua:

- Dòng `echo`/`printenv`/shell trace/debug log.
- Lệnh gọi STS trực tiếp in JSON chứa `SecretAccessKey` và `SessionToken`.
- File `AWS_WEB_IDENTITY_TOKEN_FILE` nằm trong artifact/cache hoặc thư mục chia sẻ.
- Dependency/pipeline script/third-party pipe không đáng tin được chạy cùng quyền cloud.
- Runner host hoặc external log collector bị xâm phạm.
- Pipeline được lặp bằng code tại SHA khác sau khi role trust bị nới rộng.

Hạn dùng ngắn **giảm cửa sổ bị lạm dụng**, không loại bỏ nguy cơ. Khi nghi ngờ role production bị cấp nhầm hoặc token lộ, cần hành động ngay chứ không chờ token hết hạn trong im lặng.

### 14.2. Quy trình phản ứng

1. **Ghi nhận sự cố qua kênh nội bộ được phê duyệt:** build ID, role ARN, thời gian, môi trường, nguồn phát hiện; **không gửi token thật**.
2. **Cô lập nguồn:** dừng pipeline/runner hoặc tạm khóa trigger đang tạo token ngoài dự kiến theo quyền.
3. **Thu hẹp hoặc tạm chặn role/trust:** owner IAM có thể thay trust/permissions, áp dụng explicit deny hoặc cơ chế **revoke role sessions** được AWS hỗ trợ khi cần, theo runbook cloud.
4. **Kiểm tra các phiên còn hiệu lực:** không giả định xóa variable hoặc xóa YAML sẽ thu hồi tức thì một STS session đã cấp; xác minh cơ chế AWS session revocation thực tế.
5. **Rà soát audit:** CloudTrail, build logs, artifacts, caches, runner host, external collectors, API calls, object changes và quyền resource.
6. **Sửa root cause:** cập nhật trust `sub/aud`, deployment permissions, branch policies, CI YAML, runner isolation và cách xử lý token file.
7. **Phục hồi có kiểm soát:** thử lại với sandbox/read-only role trước, kiểm tra negative tests, rồi mới mở quyền deployment cần thiết.
8. **Hậu kiểm:** owner, thời gian phát hiện/xử lý, tác động, bằng chứng, hành động phòng ngừa và trạng thái credential cũ.

**Điểm khác với static IAM access keys:** Với khóa dài hạn, ta thường **deactivate/delete key** ngay ở nguồn cấp. Với STS credentials, session đã cấp có thể còn hợp lệ trong thời gian hiệu lực và cần **biện pháp revoke/deny riêng**; không tuyên bố chỉ sửa `oidc: false` ở YAML là đã vô hiệu hóa mọi credential tồn tại.

### 14.3. Vệ sinh quyền định kỳ

| Việc cần rà soát | Câu hỏi |
| --- | --- |
| **OIDC providers** | Có issuer/audience cũ hoặc workspace không còn dùng? |
| **Trust policies** | Có wildcard cho mọi repo hoặc mọi môi trường? |
| **IAM roles** | Role staging có quyền write/delete/production không cần thiết? |
| **Cloud audit** | Có role assumptions ngoài branch/khung giờ/quy trình dự kiến? |
| **Legacy variables** | AWS keys dài hạn đã được xóa/rotate ở nguồn chưa? |
| **Deployment permissions** | Người đã rời nhóm còn quyền deploy không? |
| **YAML/runner changes** | Có image, scripts, pipes hoặc runners mới cần review? |
| **Token handling** | Có lệnh debug/print/token file còn trong artifact? |
| **Branch/PR gates** | Mọi thay đổi cloud deployment có qua review đúng owner? |

OIDC nên được triển khai như **một phần của least-privilege CI/CD architecture**, không chỉ là thay một biến môi trường.

Nguồn: [AWS — Revoke IAM role temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html) và [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 15. Bài thực hành: dùng OIDC để nhận AWS role **chỉ đọc**

### 15.1. Môi trường và nguyên tắc

Sử dụng repository **private lab** giả định `training-team/checkout-oidc-lab`, branch `main`, environment `staging` và AWS account sandbox. Người học có quyền đọc cấu hình Bitbucket, chạy pipeline được duyệt và xem logs; IAM owner cấu hình provider/role.

**Không được**:

- Dùng cloud production account hoặc role `AdministratorAccess` cho lab.
- Tạo biến chứa `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` dài hạn để “đi tắt”.
- In OIDC ID token hoặc STS session JSON vào logs.
- Dán token vào JWT decoder trên website hoặc ticket.
- Xóa/mở rộng trust policy production chỉ để chứng minh một negative test.
- Deploy thật lên staging/prod nếu nhiệm vụ lab chỉ yêu cầu xác minh danh tính.

Nếu không có quyền thay IAM provider/role, người học phải **phân tích policy dưới dạng JSON giả lập**, hoàn thành phần read-only và ghi `NOT RUN — no authorized AWS IAM sandbox` cho phần thực thi.

### 15.2. Phần A — Thu thập định danh Bitbucket

1. Mở đúng repository lab, vào **Repository settings → Pipelines → OpenID Connect**.
2. Ghi **Issuer URL**, **Audience**, repository UUID và staging environment UUID theo kênh được phép.
3. Phân biệt **workspace slug** trong URL và **UUID** trong subject/audience.
4. Trong **Repository settings → Pipelines → Deployments**, xác nhận environment staging tồn tại.
5. Đánh dấu nguồn mã nào được phép sửa `bitbucket-pipelines.yml` và ai được chạy deployment step.

**Bằng chứng:** URL/UUID được ghi một cách kiểm soát, không sao chép JWT.

### 15.3. Phần B — Rà soát policy trước khi chạy

Người học và IAM owner đối chiếu trust policy:

| Điều kiện | Expected | Vì sao cần? |
| --- | --- | --- |
| `Principal.Federated` | OIDC provider của workspace lab. | Không trust issuer khác. |
| `aud` | Chính xác Audience từ Bitbucket. | Token được phát hành cho đúng resource server. |
| `sub` | `{REPO_UUID}:{STAGING_UUID}:*`. | Chỉ staging step thuộc repo lab. |
| Role permissions | Read-only trên bucket/nguồn test đã định. | Không có deploy/write/delete. |
| Branch/actor | Chỉ chạy từ nhánh/actor đã được phê duyệt. | Ngăn mọi người khai báo staging step để lấy role. |

**Không đủ điều kiện nào thì chưa chạy**. Nếu không có quyền xem policy, ghi `BLOCKED — IAM policy not reviewed`.

### 15.4. Phần C — Chạy pipeline dùng OIDC

1. Tạo/sửa `bitbucket-pipelines.yml` trong repo lab theo YAML phần 8.2 và review thay đổi.
2. IAM owner thay đúng AWS account/role bằng sandbox role đã phê duyệt.
3. Kiểm tra YAML có `deployment: staging` và `oidc: true` **cùng trong step nhận role**.
4. Xác nhận **không có long-lived AWS credentials** ở workspace/repository/deployment variables có thể override web identity.
5. Sau khi merge theo quyền và policy lab, chạy/quan sát branch `main` pipeline.
6. Xác nhận step tạo file token tạm, AWS CLI tự assume role và `get-caller-identity` trả đúng assumed-role ARN.
7. Xem logs: không có ID token, SecretAccessKey, SessionToken, toàn bộ environment hoặc response STS chưa lọc.
8. Nếu run fail, dùng bảng chẩn đoán phần 12; **không nới trust policy vô điều kiện**.

### 15.5. Phần D — Kiểm tra quyền tối thiểu và negative cases

**Kiểm tra dương tính (được phép):**

- `get-caller-identity` trả đúng staging role.
- Nếu IAM owner cấp `s3:ListBucket` cho bucket lab, gọi một read-only listing tại bucket đó.
- Build log cho thấy thao tác được thực hiện trên đúng source commit/step.

**Kiểm tra âm tính (theo phương án an toàn):**

- Trên giấy, chứng minh subject của production step `{REPO_UUID}:{PROD_UUID}:*` không khớp trust staging `{REPO_UUID}:{STAGING_UUID}:*`.
- Trên giấy, chứng minh một repository khác với `{OTHER_REPO_UUID}:...` không khớp trust.
- Nếu IAM owner cho phép thử trong **AWS sandbox**, xác minh bằng một step thử không có quyền đến role; **không dùng role production** hoặc tạo job cố tình khai thác quyền ngoài phạm vi.
- Ghi expected `AccessDenied` nhưng nếu không chạy thật thì phải ghi **EXPECTED ONLY**, không tuyên bố đã thấy lỗi.

**Tiêu chí quan trọng:** Một negative test thành công là khi **cloud không cấp role cho danh tính không được phép**, chứ không phải khi pipeline giả mạo kết quả test thành `PASSED`.

### 15.6. Phần E — Đánh giá production readiness mà không deploy

Trả lời:

1. Nếu một contributor sửa YAML để thêm `deployment: production`, policy nào ngăn họ chạy?
2. IAM production role có `sub` giới hạn **repo + production env** chưa?
3. Có tách production role khỏi staging role không?
4. Ai phê duyệt release, build artifact và thay đổi IAM/YAML?
5. Pipeline chạy trên Bitbucket-hosted hay self-hosted runner? Có rủi ro network/secrets nào?
6. Token/session không bị xuất qua log, artifact, cache và webhook bằng cách nào?
7. Nếu AWS session credentials bị lộ, ai có quyền chặn/revoke sessions và kiểm tra CloudTrail?
8. Merge checks có kiểm tra build đúng commit trước deployment không?

### 15.7. Mẫu báo cáo thực hành

~~~text
Workspace/repository: ...
Branch / PR / source SHA: ...
Pipelines build ID / step ID: ...
Deployment environment: staging
OIDC issuer/audience source: Bitbucket repository settings
Repository UUID / environment UUID: ... (metadata only)
IAM OIDC provider / role ARN: ... (metadata allowed by policy)
Trust aud restricted: PASS / FAIL / NOT RUN
Trust repo + env sub restricted: PASS / FAIL / NOT RUN
Role permissions least-privilege: PASS / FAIL / NOT RUN
OIDC step enabled: PASS / FAIL / NOT RUN
get-caller-identity result: ... (ARN only / NOT RUN)
Read-only resource operation: PASS / FAIL / NOT RUN
Unexpected AWS static keys removed: PASS / FAIL / NOT RUN
Logs/artifacts do not expose credentials: PASS / FAIL / NOT RUN
Negative test: DENIED / EXPECTED ONLY / NOT RUN
Branch/deployment/merge checks: ...
CloudTrail/audit reviewed: PASS / FAIL / NOT RUN
Blockers and owner: ...
Decision: sandbox proof complete / remediation required
~~~

### 15.8. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Hiểu luồng** | Phân biệt Bitbucket ID token → STS exchange → temporary AWS session. |
| **Đúng claims** | Hiểu `iss`, `aud`, `sub` và repo/environment/step UUID. |
| **Đúng IAM** | Trust policy giới hạn repo + staging env; permission chỉ read-only lab. |
| **Đúng YAML** | `oidc: true` trong đúng deployment step và dùng token qua file tạm. |
| **Không lộ secret** | Không in JWT/STS JSON, không cache/artifact token file. |
| **Không nhầm credential** | Xác minh CLI nhận đúng assumed role, không dùng static keys cũ. |
| **Bảo vệ deployment** | Có branch/review/deployment gates ngoài AWS trust. |
| **Negative check** | Chứng minh policy dự kiến từ chối repo/env khác, không giả vờ chạy thật. |
| **Bằng chứng** | Có build ID, SHA, role metadata và trạng thái PASS/FAIL/NOT RUN trung thực. |

## 16. Chuyển đổi từ access key dài hạn sang OIDC trong dự án thật

Đừng xóa ngay mọi secret cũ rồi mới nghĩ tới rollback; nên dùng **chuyển đổi có kiểm soát**, nhưng không giữ hai cơ chế quyền cao cùng hoạt động lâu hơn cần thiết.

### 16.1. Kế hoạch tám bước

1. **Inventory:** Liệt kê tên biến, owner, quyền dịch vụ, step nào sử dụng và IAM users/keys liên quan; không trích xuất giá trị secret vào tài liệu.
2. **Phân loại môi trường:** PR tests, staging, production, packaging và release jobs cần quyền nào?
3. **Thiết kế federation:** Chọn issuer/audience, repo/env subject constraints và role riêng từng môi trường.
4. **Cấp quyền tối thiểu:** Tạo cloud roles trong sandbox, thử với read-only operations và security review.
5. **Triển khai ở staging:** Thay step staging dùng OIDC, xác minh assumed-role identity và logs.
6. **Chặn dùng key cũ:** Loại legacy AWS environment variables/profiles khỏi step và xác nhận cloud audit cho thấy role session mới.
7. **Thu hồi static keys:** IAM owner deactivate/revoke khóa cũ khi luồng mới ổn định; xác minh không còn consumer hợp lệ cần chúng, xử lý rollback qua IAM change process.
8. **Chuyển production có phê duyệt:** Dùng IAM role/permissions riêng, branch/deployment checks, artifact provenance và runbook rollback.

### 16.2. Những điều không nên làm trong migration

- Dùng cùng một role `AdministratorAccess` cho cả staging và production để migration “nhanh”.
- Đặt AWS access keys cũ làm fallback vĩnh viễn cho mọi step khi OIDC fail.
- Tin rằng `aws sts get-caller-identity` thành công là do OIDC, trong khi CLI đang đọc environment static keys.
- Đưa JWT vào log để giải quyết audience mismatch.
- Bật OIDC cho tất cả PR pipelines rồi cho assume role production theo repo-only trust.
- Xem `max-time: 5` là bảo đảm STS credential không còn giá trị sau đúng 5 phút.
- Bỏ branch restriction/merge check khi yêu cầu tách OIDC environments.

### 16.3. Khi nào migration đạt yêu cầu?

| Kiểm tra | Bằng chứng |
| --- | --- |
| Pipeline staging sử dụng web identity | AWS CLI assumed-role identity, AWS audit và YAML `oidc: true`. |
| Không phụ thuộc static AWS keys | Không còn IAM user key ở CI variables/profiles liên quan; key cũ đã revoke. |
| Trust đủ hẹp | Issuer/audience/sub đúng repo/env, deny các trường hợp ngoài phạm vi. |
| Permissions đủ hẹp | Chỉ resources/actions cần thiết; không dùng role chung quá quyền. |
| Production guard tồn tại | Review, release approval, deployment permissions, branch policy và runner isolation. |
| Có khả năng phục hồi | Cloud IAM owner, rollback, audit và incident response rõ ràng. |

## 17. Checklist review OIDC trước khi cho phép deployment

- [ ] Repository và workspace trên Bitbucket Cloud đã được xác nhận chính xác.
- [ ] Lấy **issuer URL** và **audience** từ trang OIDC thật, không tự đoán.
- [ ] Có repository UUID, environment UUID và hiểu định dạng `sub`.
- [ ] AWS IAM OIDC provider khớp issuer/audience, không dùng provider từ workspace khác.
- [ ] Role trust bắt buộc `sts:AssumeRoleWithWebIdentity` với `aud` chính xác và `sub` giới hạn repo + môi trường.
- [ ] Không có wildcard tùy ý cho mọi repository, mọi environment.
- [ ] Trust không giả định AWS IAM hỗ trợ `branchName` như condition key tùy ý.
- [ ] IAM permissions chỉ cho phép đúng tài nguyên/hành động; có kiểm tra explicit deny và resource policies.
- [ ] Staging/production có **IAM roles khác nhau** với quyền tương ứng.
- [ ] Step có `oidc: true` và `deployment` đúng nơi; không bật production OIDC role cho mọi PR.
- [ ] AWS CLI/SDK được cấu hình `AWS_ROLE_ARN` và `AWS_WEB_IDENTITY_TOKEN_FILE` đúng.
- [ ] Không còn static keys/profile khác khiến credential chain lấy sai danh tính.
- [ ] Token file đặt ngoài artifacts/cache, hạn chế quyền, cleanup theo step.
- [ ] Không in JWT, STS temporary keys, toàn bộ env hay verbose auth headers vào logs.
- [ ] Pipeline dùng image/runner đã được review; không chạy mã chưa tin cậy với production role.
- [ ] PR review, branch restrictions, merge checks, deployment permissions được cấu hình và kiểm chứng.
- [ ] Cloud audit/CloudTrail có chủ sở hữu, biết cách phát hiện role assumption bất thường.
- [ ] Có runbook xử lý khi token/session/role bị lộ hoặc assume ngoài phạm vi.
- [ ] Đã thử ít nhất một **positive sandbox read-only check**, có planned negative check và ghi kết quả trung thực.
- [ ] Có người chịu trách nhiệm quay lại chế độ an toàn nếu migration thất bại.

## 18. Ghi nhớ

- **OIDC là cơ chế chứng minh danh tính của Pipeline step**, không phải IAM permission và không tự xác nhận mã nguồn an toàn.
- Step cần `oidc: true` để nhận `BITBUCKET_STEP_OIDC_TOKEN`; **không in token** hoặc đưa vào artifact/cache.
- **Bitbucket JWT và AWS STS credentials là hai loại khác nhau**: token xác thực được đổi lấy một **phiên IAM role có hạn dùng**.
- AWS trust policy kiểm tra **issuer, audience và subject**; với Bitbucket, `sub` chứa **repository UUID**, và thêm **environment UUID** cho deployment step.
- Role **staging/prod phải tách** và chỉ cấp quyền cloud thực sự cần. Không dùng wildcard repo/env hoặc `AdministratorAccess` để xử lý lỗi federation.
- AWS CLI có thể dùng `AWS_ROLE_ARN` + `AWS_WEB_IDENTITY_TOKEN_FILE` để tự assume role; không cần lưu static `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`.
- `get-caller-identity` xác minh AWS identity, **không chứng minh** role có đủ quyền dùng dịch vụ; lỗi assume và lỗi resource permission phải điều tra riêng.
- **Deployment permissions, branch restrictions, merge checks, review và runner isolation** vẫn bắt buộc theo rủi ro; environment UUID không thay phê duyệt của con người.
- OIDC có thể tích hợp AWS, GCP, Azure hoặc Vault, nhưng **federation policy và cú pháp đổi token khác nhau**.
- Credential tạm thời vẫn có thể bị khai thác khi còn hiệu lực. Khi nghi lộ, **cô lập workload, chặn/revoke sessions theo chính sách cloud, rà soát audit và khắc phục nguyên nhân gốc**.

## Tài liệu tham khảo chính thức

- [Atlassian — Integrate Pipelines with resource servers using OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Atlassian — Deploy on AWS using Bitbucket Pipelines OpenID Connect](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/)
- [Atlassian — OIDC authentication issues troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/oidc-authentication-issues-troubleshooting/)
- [Atlassian — OIDC incorrect audience troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-pipeline-build-failing-with-an-error-occurred-invalididentitytoken-when-calling-the-assumerolewithwebidentity-operation-incorrect-token-audience/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Step options, including oidc](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [AWS — AssumeRoleWithWebIdentity API](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html)
- [AWS CLI — Web identity and credentials](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-role.html)
- [AWS — IAM roles and trust](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles.html)
- [AWS — Revoke temporary IAM role credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)
- [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation)
- [Microsoft — Workload identity federation](https://learn.microsoft.com/entra/workload-id/workload-identity-federation)
- [HashiCorp Vault — JWT/OIDC authentication](https://developer.hashicorp.com/vault/docs/auth/jwt)
