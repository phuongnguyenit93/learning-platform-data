# Bảo vệ token SCM, khóa ký, credential cloud và secret trong cấu hình

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo cổng thông tin tự phục vụ cho lập trình viên. Portal thường kết nối GitHub/GitLab, hệ thống CI/CD, Kubernetes và các cloud provider. Những tích hợp này cần token, khóa riêng, webhook secret và cloud credential. Nếu các giá trị đó bị đưa vào Git, frontend bundle, log hoặc container image, kẻ tấn công có thể dùng chúng để đọc source code, sửa repository, phát hành artifact giả hoặc truy cập hạ tầng cloud.

Bài học tập trung vào bốn nhóm thông tin xác thực:

- **SCM token và GitHub App credentials:** cho phép Backstage đọc repository, đồng bộ Catalog hoặc publish project từ Software Templates.
- **Signing key:** dùng ký artifact, container image, release manifest hoặc dữ liệu cần chứng minh nguồn gốc.
- **Cloud credentials:** cho phép backend truy cập AWS, Azure, Google Cloud hoặc Kubernetes.
- **Secret trong cấu hình:** API key, client secret, webhook secret, private key, database password và các giá trị nhạy cảm khác.

Sau bài học, người học có thể:

1. Nhận diện secret và phân loại theo mục đích, phạm vi truy cập và mức độ ảnh hưởng.
2. Đưa secret ra khỏi source control và build artifact.
3. Dùng secret manager, environment injection hoặc mounted file đúng cách với Backstage configuration.
4. Giới hạn quyền của SCM token và ưu tiên GitHub App khi phù hợp.
5. Bảo vệ signing key bằng KMS/HSM hoặc quy trình keyless signing.
6. Dùng workload identity và short-lived credential cho cloud access.
7. Giữ secret ở backend, không đưa vào frontend config, Catalog metadata hoặc log.
8. Thiết kế rotation, revocation và quy trình xử lý khi secret bị lộ.

## 2. Secret là gì và vì sao Backstage cần bảo vệ?

Secret là dữ liệu mà người hoặc workload không được phép có quyền truy cập vẫn có thể sử dụng để giả mạo danh tính hoặc vượt qua kiểm soát truy cập. Một secret thường không cần có định dạng password. Token, private key, certificate key, webhook signing secret và cloud access key đều là credential nhạy cảm.

Trong Backstage, secret có thể xuất hiện ở nhiều lớp:

| Vị trí | Ví dụ | Rủi ro khi bị lộ |
| --- | --- | --- |
| SCM integration | GitHub PAT, GitLab token, GitHub App private key | Đọc hoặc ghi repository, truy cập organization |
| Authentication provider | OAuth client secret | Giả mạo hoặc can thiệp luồng xác thực |
| Webhook | Webhook secret | Giả mạo event từ SCM/CI |
| Artifact signing | Private signing key | Ký artifact hoặc image giả |
| Cloud integration | AWS access key, service account key | Truy cập tài nguyên cloud |
| Kubernetes | Kubeconfig, bearer token, service account token | Đọc hoặc thay đổi workload/secret trong cluster |
| Database | Password hoặc connection string | Đọc, sửa hoặc xóa dữ liệu Catalog/plugin |
| Backend plugin | API key của hệ thống nội bộ | Truy cập dữ liệu hoặc thực hiện hành động thay plugin |

Một secret có thể được sao chép và sử dụng ngoài hệ thống đã tạo ra nó. Xóa dòng cấu hình khỏi file không thu hồi credential; credential đã lộ vẫn có thể hoạt động cho đến khi provider revoke hoặc expire.

### 2.1. Ví dụ về tác động

Giả sử Backstage dùng GitHub token có quyền ghi repository để Software Templates tạo project:

1. Token bị commit nhầm vào `app-config.yaml`.
2. Một người có quyền đọc repository lấy được token.
3. Token được dùng từ máy khác để sửa workflow hoặc thêm mã độc vào repository.
4. Pipeline tin tưởng repository và build artifact từ mã đã bị thay đổi.

Một secret SCM tưởng như chỉ dùng để tạo repository có thể trở thành đường đi vào chuỗi cung ứng phần mềm. Tương tự, signing key bị lộ cho phép kẻ tấn công tạo chữ ký hợp lệ về mặt mật mã cho artifact giả; cloud key bị lộ có thể mở rộng ảnh hưởng sang production infrastructure.

## 3. Threat model và ranh giới tin cậy

Trước khi chọn cách lưu secret, hãy xác định:

- **Secret owner:** nhóm chịu trách nhiệm cấp, duyệt, rotate và revoke credential.
- **Secret consumer:** backend plugin, worker, pipeline hoặc signing service cần dùng credential.
- **Privilege:** credential có thể đọc, ghi, deploy, ký hay quản trị tài nguyên nào.
- **Exposure surface:** nơi secret có thể đi qua như environment, file, process memory, log, trace, build artifact hoặc browser.
- **Lifetime:** credential tồn tại bao lâu và có thể tự hết hạn không.
- **Audit:** ai lấy secret, lúc nào, từ workload nào và đã dùng vào hành động gì.

Một nguyên tắc quan trọng là secret chỉ được cấp cho thành phần thực sự cần dùng. Frontend của Backstage không cần biết GitHub App private key hoặc cloud deploy credential. Browser chỉ nên nhận thông tin public cần để hiển thị giao diện và gọi API được bảo vệ.

### 3.1. Rủi ro theo đường đi của secret

| Đường đi | Cách secret bị lộ | Kiểm soát |
| --- | --- | --- |
| Source control | Commit, PR, fork hoặc Git history | Secret scanning, pre-commit, revoke ngay khi lộ |
| Configuration | YAML được commit hoặc chia sẻ rộng | Secret manager, file mount, environment reference |
| Frontend | Config visibility sai, bundle hoặc browser response | Backend-only visibility, không truyền secret tới UI |
| Build/deploy | Docker layer, CI output, artifact hoặc build args | Inject lúc runtime, không bake vào image |
| Logs/traces | Log config, headers, exception hoặc request body | Redaction, structured logging, test log output |
| Catalog/TechDocs | Annotation, entity YAML hoặc tài liệu chứa credential | Chỉ lưu reference/identifier, scan tài liệu và metadata |
| Backup/support bundle | Backup, crash dump, diagnostic archive | Mã hóa, phân quyền, retention và quy trình xóa |

Secret manager giảm nguy cơ lưu trữ và phân phối sai, nhưng không tự động ngăn ứng dụng log secret hoặc gửi secret tới frontend. Cần bảo vệ toàn bộ đường đi từ lúc cấp phát tới lúc revoke.

## 4. Quản lý secret trong Backstage configuration

Backstage lưu cấu hình mặc định trong `app-config.yaml` và có thể dùng `app-config.local.yaml` cho local override. File cấu hình thường được lưu trong repository, vì vậy chỉ nên commit giá trị không nhạy cảm hoặc reference tới secret. Đưa `app-config.local.yaml` và file credential local vào `.gitignore`; nếu có build context riêng, thêm chúng vào `.dockerignore` để tránh bị đóng gói vào image.

Backstage hỗ trợ:

- Environment variable substitution với cú pháp `${VARIABLE_NAME}`.
- `$env` để đọc trực tiếp một environment variable.
- `$file` để đọc nội dung một file.
- `$include` để nạp một file cấu hình khác.

Các include và environment substitution được resolve khi Backstage tải cấu hình lúc startup. Biến môi trường được tham chiếu phải có mặt khi process khởi động; nếu thiếu, giá trị cấu hình có thể không được resolve đúng. Thay đổi environment variable hoặc file sau khi process đã chạy không tự cập nhật config đang dùng; cần restart/reload theo cơ chế triển khai.

### 4.1. Không hard-code token trong app-config.yaml

Không nên viết:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ghp_actual_personal_access_token
~~~

Thay vào đó, tham chiếu environment variable:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Backend deployment nhận `GITHUB_TOKEN` từ secret manager hoặc cơ chế inject secret của môi trường. Không lưu giá trị thật trong repository, `.env` được commit, Dockerfile, build argument hoặc container image.

Environment variable là phương tiện truyền secret vào process, không phải secret manager. Cần bảo vệ manifest triển khai, quyền đọc environment của process, shell history, diagnostic output và log của CI/CD.

### 4.2. Đọc secret từ file được mount

Nếu secret manager hoặc Vault Agent/External Secrets/CSI driver tạo file trong runtime, Backstage có thể đọc file bằng `$file` hoặc `$include`.

Ví dụ đọc một giá trị PEM:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          privateKey:
            $file: /run/secrets/github-app-private-key.pem
~~~

Ví dụ trên minh họa cách đọc file cho một trường secret. Với cấu hình GitHub App đầy đủ, `clientSecret`, `webhookSecret` và các credential khác cũng phải được cấp qua secret store. File được mount cần quyền đọc tối thiểu cho user chạy Backstage; không để file trong image layer hoặc thư mục được phục vụ công khai.

Có thể dùng `$include` để tách một nhóm credential khỏi file cấu hình chính:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./runtime-secrets/github-app.yaml
~~~

File include phải được cấp từ hệ thống triển khai và không được commit vào Git. Đường dẫn `$include` được resolve theo file cấu hình nguồn; hãy kiểm tra working directory và mount path trong container.

### 4.3. Phân biệt secret reference và secret value

Nên commit:

- Tên secret trong secret manager.
- Tên environment variable.
- Đường dẫn file mount.
- KMS key ID hoặc alias.
- Tên GitHub App hoặc cloud role.
- Các URL endpoint không chứa credential.

Không commit:

- Token hoặc password.
- Private key PEM.
- Client secret.
- Webhook signing secret.
- Kubeconfig có credential.
- JSON service account key.
- Connection string có username/password.

Ví dụ cấu hình signing service chỉ cần key reference:

~~~yaml
releaseSigning:
  provider: cloud-kms
  keyRef: projects/platform/locations/global/keyRings/releases/cryptoKeys/artifact-signing
~~~

Đây là cấu hình minh họa cho plugin nội bộ, không phải key cấu hình có sẵn của Backstage. `keyRef` xác định key cần dùng; private key material vẫn được giữ trong KMS/HSM.

## 5. Config schema và visibility của secret

Backstage config schema hỗ trợ các mức visibility:

| Visibility | Ý nghĩa |
| --- | --- |
| `frontend` | Có thể được frontend và backend đọc |
| `backend` | Chỉ backend đọc; là mặc định |
| `secret` | Chỉ backend đọc và có thể được loại khỏi một số log/context nhạy cảm |

Đánh dấu trường secret trong schema giúp Backstage xử lý cấu hình nhạy cảm phù hợp hơn. Nó không mã hóa giá trị trong file, không thay secret manager và không tự thu hồi credential.

Ví dụ config interface cho plugin:

~~~ts
export interface Config {
  releaseSigning: {
    /**
     * Legacy signing key. Prefer a KMS key reference instead.
     * @visibility secret
     */
    privateKey?: string;

    /**
     * Identifier of the KMS key used by the signing service.
     */
    keyRef?: string;
  };
}
~~~

Nếu plugin cần một secret, khai báo rõ visibility là `secret`; nếu chỉ là cấu hình backend không nhạy cảm, dùng `backend`. Không đánh dấu secret là `frontend` để tiện dùng trong component React. Frontend bundle và browser response là vùng công khai đối với người dùng có thể truy cập ứng dụng.

Kiểm tra schema và tài liệu config bằng CLI:

~~~sh
yarn backstage-cli config:check
yarn backstage-cli config:docs
~~~

`config:check` giúp phát hiện cấu hình không hợp lệ so với schema; `config:docs` tạo tài liệu về các config key trong workspace. Hãy review visibility của các trường có tên như token, secret, privateKey, password, credential và webhookSecret.

## 6. Bảo vệ SCM token

SCM integration cho phép Backstage đọc repository, phát hiện Catalog entity, tải TechDocs hoặc publish project từ Software Templates. Credential cần được cấp đúng quyền với từng tác vụ.

### 6.1. Ưu tiên GitHub App khi phù hợp

GitHub App thường phù hợp hơn một Personal Access Token dùng chung cho tổ chức:

- Có danh tính ứng dụng riêng, không gắn với tài khoản cá nhân của nhân viên.
- Có thể giới hạn repository hoặc organization được cài đặt.
- Có permission rõ ràng theo loại tài nguyên và hành động.
- Backstage có thể tạo/cached installation token theo vòng đời của credential provider.
- Giảm phụ thuộc vào tài khoản bot hoặc PAT tồn tại lâu.

GitHub App credentials có thể gồm:

- `appId`
- `clientId`
- `clientSecret`
- `privateKey`
- `webhookSecret` nếu sử dụng webhook

Các giá trị nhạy cảm phải được lấy từ secret manager hoặc runtime injection. Không commit file credential do công cụ tạo GitHub App sinh ra.

Ví dụ cấu hình tham chiếu environment variables:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_APP_CLIENT_ID}
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey: ${GITHUB_APP_PRIVATE_KEY}
          webhookSecret: ${GITHUB_APP_WEBHOOK_SECRET}
          allowedInstallationOwners:
            - my-business-shop
~~~

Tên organization trong `allowedInstallationOwners` chỉ là ví dụ. Hãy cấu hình đúng installation owner của tổ chức và chỉ cấp permission cần thiết trong GitHub App settings.

### 6.2. Nếu phải dùng Personal Access Token

Một số integration hoặc môi trường chưa hỗ trợ GitHub App có thể cần PAT. Khi đó:

1. Dùng machine/bot identity được quản lý, không dùng PAT cá nhân của kỹ sư.
2. Chọn loại token và quyền tối thiểu theo tác vụ.
3. Tách token đọc repository khỏi token tạo repository hoặc chạy workflow.
4. Giới hạn organization/repository nếu provider hỗ trợ.
5. Đặt expiration và lịch rotation.
6. Theo dõi audit log, usage và rate limit.
7. Revoke token cũ sau khi xác minh token mới hoạt động.

Các scope GitHub thường khác nhau theo nhu cầu. Đọc component từ repository private có thể cần `repo`; đọc dữ liệu organization có thể cần các quyền như `read:org`, `read:user` hoặc `user:email`; publish template có thể cần quyền ghi repository và `workflow` nếu tạo GitHub Actions workflow. Những scope này có thể khá rộng với PAT cổ điển, vì vậy nên xem xét GitHub App permissions trước khi cấp.

### 6.3. Phân biệt backend integration credential và user credential

Backend integration credential thường đại diện cho Backstage service hoặc một GitHub App. Mọi request được thực hiện bằng credential đó có thể mang cùng quyền ứng dụng.

User credential đại diện cho người đang đăng nhập và được dùng trong các luồng delegated access. Không lấy một backend token có quyền rộng rồi giả định nó tương đương quyền của user. Nếu endpoint cần phân quyền theo người gọi, plugin phải dùng Backstage auth/permission flow và kiểm tra quyền ở backend.

### 6.4. Giới hạn SCM credential theo plugin

Không cung cấp một token quản trị tổ chức cho tất cả plugin nếu chỉ một plugin cần quyền đó. Hãy tách:

- Token đọc source cho Catalog ingestion.
- Credential publish repository cho Scaffolder.
- Credential webhook cho xác minh event.
- Credential bot cho automation cụ thể.

Nếu sử dụng Backstage Connections framework, có thể giới hạn connection cho plugin consumer theo cấu hình `match.plugins`. Tài liệu hiện hành đánh dấu cấu hình Connections là experimental; cần kiểm tra phiên bản Backstage và mức ổn định trước khi áp dụng trong production. Plugin scoping kiểm soát plugin nào nhận static credential, không tự cấp quyền trên GitHub và không thay authorization cho user.

## 7. Bảo vệ signing key

Signing key thường có giá trị cao vì chữ ký được dùng để xác nhận nguồn gốc và tính toàn vẹn của artifact. Nếu private key bị lộ, kẻ tấn công có thể ký image hoặc release giả để vượt qua bước kiểm tra chữ ký ở downstream.

### 7.1. Phân biệt private key và public key

| Thành phần | Có thể chia sẻ? | Mục đích |
| --- | --- | --- |
| Private signing key | Không | Tạo chữ ký |
| Public verification key | Có | Xác minh chữ ký |
| Key ID/version | Có thể | Xác định key dùng ký hoặc verify |
| Certificate/attestation | Có thể theo policy | Gắn danh tính và thông tin xác minh |

Private key phải được giữ trong phạm vi ký được kiểm soát. Public key có thể phân phối tới hệ thống verify, nhưng cần bảo đảm người nhận tin đúng public key hoặc certificate chain.

### 7.2. Ưu tiên KMS hoặc HSM

Với signing key có ảnh hưởng production:

- Tạo key trong cloud KMS hoặc HSM được tổ chức phê duyệt.
- Đặt key ở chế độ non-exportable nếu dịch vụ hỗ trợ.
- Cấp quyền `sign` cho signing service cụ thể; không cấp quyền quản trị key cho Backstage runtime.
- Ghi audit log cho thao tác ký, key version và principal gọi.
- Giới hạn loại dữ liệu/algorithm được phép ký theo policy.
- Giữ quyền verify tách biệt với quyền sign.
- Dùng key riêng theo môi trường và mục đích; không dùng chung signing key với TLS hoặc GitHub App.

Backstage plugin có thể gửi yêu cầu ký tới signing service bằng workload identity. Signing service gọi KMS/HSM để thực hiện thao tác; private key không cần đi vào `app-config.yaml`, frontend hoặc process memory của Backstage.

### 7.3. Keyless signing

Với quy trình build artifact, có thể dùng keyless signing như Sigstore Cosign:

1. CI workload lấy OIDC identity token từ provider tin cậy.
2. Dịch vụ signing xác minh issuer và identity claims.
3. Một signing key tạm thời được gắn với identity đó.
4. Artifact được ký và signature bundle/certificate/transparency evidence được lưu cùng release.
5. Downstream verify signature và kiểm tra identity/issuer theo policy.

Keyless không có nghĩa là bỏ xác minh danh tính. Trust policy phải giới hạn repository, workflow, branch, environment hoặc workload được phép ký. Nếu chấp nhận mọi identity từ một issuer, một workflow không đáng tin có thể ký artifact được downstream tin cậy.

Ví dụ lệnh minh họa ký blob với Sigstore:

~~~sh
cosign sign-blob --yes release-manifest.json --bundle release-manifest.sigstore.json
~~~

Lệnh trên minh họa keyless signing trong môi trường đã cấu hình OIDC. Với key tự quản, Cosign cũng hỗ trợ KMS và hardware token; không nên đưa file private key vào CI variable lâu dài nếu có thể dùng KMS hoặc keyless.

### 7.4. Rotation và xác minh chữ ký cũ

Signing key rotation cần giữ khả năng verify artifact đã phát hành:

1. Tạo key version mới và công bố public key/certificate tương ứng.
2. Cập nhật signing service để dùng key mới cho chữ ký mới.
3. Cập nhật verifier để tin key mới trong thời gian chuyển tiếp.
4. Giữ public key cũ để verify artifact đã ký trước đó theo retention policy.
5. Theo dõi chữ ký theo key ID/version.
6. Thu hồi quyền sign của key cũ sau khi chuyển đổi.

Nếu key bị compromise, cần đánh giá khoảng thời gian và artifact đã ký bằng key đó; có thể phải revoke certificate, loại key khỏi trust policy, ký lại artifact và phát cảnh báo tới hệ thống tiêu thụ. Không xóa public key lịch sử một cách máy móc nếu vẫn cần verify artifact hợp lệ đã phát hành trước đó.

## 8. Bảo vệ cloud credentials

Backstage backend có thể cần truy cập Kubernetes cluster, object storage, cloud API hoặc dịch vụ deploy. Tránh lưu access key dài hạn trong `app-config.yaml` nếu nền tảng có workload identity.

### 8.1. Ưu tiên workload identity

Chọn cơ chế phù hợp với môi trường chạy:

| Môi trường | Cơ chế ưu tiên |
| --- | --- |
| AWS workload trên EC2/ECS/EKS | IAM role gắn với workload/Pod identity |
| AWS workload ngoài AWS | OIDC federation hoặc IAM Roles Anywhere khi phù hợp |
| Azure workload | Managed Identity hoặc Workload Identity |
| Google Cloud workload trên GCP | Attached service account / Workload Identity for GKE |
| Workload ngoài GCP | Workload Identity Federation |
| CI/CD | OIDC federation từ pipeline tới cloud provider |

Các cơ chế này cho phép workload nhận credential ngắn hạn từ danh tính đã được xác minh, thay vì lưu access key hoặc service account key lâu dài.

### 8.2. Ràng buộc OIDC trust policy

Khi pipeline dùng OIDC:

- Chỉ tin issuer được phê duyệt.
- Giới hạn `audience` theo cloud provider.
- Kiểm tra claims như repository, organization, branch, tag, workflow, environment hoặc subject.
- Không cho repository fork hoặc workflow không tin cậy lấy production role.
- Cấp IAM role theo tác vụ và môi trường.
- Dùng token ngắn hạn và audit việc exchange token.

Ví dụ GitHub Actions cần `id-token: write` để xin OIDC token. Quyền này cho phép job yêu cầu token; bản thân nó không cấp quyền ghi tài nguyên cloud. Cloud provider vẫn phải xác minh trust condition và role policy trước khi cấp access token.

### 8.3. Nếu buộc phải dùng static cloud key

Một số SDK hoặc hệ thống cũ có thể chưa hỗ trợ federation. Khi chưa có phương án khác:

1. Tạo service identity riêng cho Backstage hoặc từng plugin.
2. Chỉ cấp quyền vào resource và API cần thiết.
3. Lưu key trong secret manager.
4. Inject lúc runtime qua environment hoặc mounted file.
5. Đặt expiration, rotation schedule và owner.
6. Bật audit log cho hoạt động sử dụng credential.
7. Có quy trình revoke khẩn cấp.
8. Lập kế hoạch chuyển sang workload identity.

Không dùng cloud administrator key cho backend plugin chỉ cần đọc trạng thái cluster hoặc tải object. Tách role đọc, deploy và quản trị để giảm blast radius.

## 9. Kubernetes credentials và quyền truy cập theo user

Kubernetes plugin của Backstage có hai mô hình authentication quan trọng:

- **Server-side providers:** Backstage backend dùng credential để truy cập cluster. Người dùng đã đăng nhập vào portal có thể nhìn thấy dữ liệu mà credential phía server được phép đọc.
- **Client-side providers:** từng người dùng xác thực với cluster bằng danh tính của họ; quyền truy cập phụ thuộc Kubernetes RBAC của user.

Nếu dùng server-side identity, một service account có quyền rộng có thể khiến nhiều người dùng Backstage cùng nhìn thấy cùng phạm vi workload. Đây không phải authorization theo từng user.

Khi dùng server-side provider:

- Cấp ClusterRole/Role chỉ có `get`, `list`, `watch` trên resource cần hiển thị nếu chỉ quan sát.
- Giới hạn namespace/cluster và tránh quyền `create`, `update`, `delete`, `secrets` nếu không cần.
- Dùng credential riêng cho từng cluster hoặc trust boundary.
- Bảo vệ token/kubeconfig bằng secret manager hoặc workload identity.
- Đánh giá kỹ nếu plugin hiển thị logs, exec hoặc resource nhạy cảm.

Khi yêu cầu người dùng có quyền cluster riêng, chọn client-side provider và xác thực user theo cơ chế được cluster hỗ trợ. Không đặt kubeconfig cá nhân vào Catalog entity hoặc app config dùng chung.

## 10. Không để secret rò rỉ qua frontend, Catalog và TechDocs

`app-config.yaml` là cấu hình dùng chung giữa frontend và backend. Chỉ những key được đánh dấu frontend visibility mới được chuyển tới frontend; secret phải giữ ở backend.

Không đưa credential vào:

- React component hoặc frontend plugin config.
- `app.extensions` hoặc public config.
- Catalog entity annotation/label.
- Software Template parameter được ghi vào output repository.
- TechDocs page, Markdown, code sample hoặc screenshot.
- URL query string hoặc HTTP response.
- Error message, stack trace hoặc structured log.

Catalog annotation chỉ nên lưu identifier hoặc reference không nhạy cảm, ví dụ tên secret trong secret manager hoặc tên cloud role. Không lưu secret value trong annotation, vì Catalog metadata có thể được đọc qua API và hiển thị cho nhiều người dùng.

### 10.1. Secret reference trong entity metadata

Ví dụ an toàn hơn:

~~~yaml
metadata:
  annotations:
    platform.example.com/deploy-role: backstage-release-reader
    platform.example.com/secret-reference: secret://platform/release-insights/github-app
~~~

Các annotation trên chỉ là quy ước nội bộ minh họa. Plugin backend cần kiểm tra quyền của caller trước khi resolve secret reference; biết tên secret không đồng nghĩa được quyền đọc secret.

### 10.2. Không log config hoặc request header

Tránh:

~~~ts
logger.info('Loaded app config', {
  githubToken: config.getString('integrations.github.0.token'),
});
~~~

Nên log metadata không nhạy cảm:

~~~ts
logger.info('GitHub integration configured', {
  host: 'github.com',
  authMethod: 'app',
});
~~~

Không log `Authorization`, `Cookie`, `privateKey`, `clientSecret`, webhook payload chưa redacted hoặc toàn bộ object config. Khi cần debug, log secret reference/key ID, provider, scope, expiry và correlation ID; không log secret value.

## 11. Quản lý secret lifecycle

Secret cần có vòng đời từ lúc tạo tới lúc hủy:

~~~mermaid
flowchart LR
  A["Create<br/>owner + least privilege"] --> B["Store<br/>secret manager / KMS"]
  B --> C["Deliver<br/>runtime identity"]
  C --> D["Use<br/>audit + no logging"]
  D --> E["Rotate / renew"]
  E --> C
  D --> F["Revoke / expire"]
  F --> G["Remove old copies<br/>and verify"]
~~~

### 11.1. Inventory secret

Không ghi secret value vào inventory. Chỉ lưu thông tin quản trị:

| Trường | Ví dụ |
| --- | --- |
| Secret ID | `github-app-prod-private-key` |
| Purpose | GitHub App authentication |
| Owner | Platform Engineering |
| Consumer | Catalog backend |
| Scope | Read repositories in approved orgs |
| Storage | Vault / cloud secret manager |
| Delivery | Mounted file |
| Expiration/rotation | Theo policy credential |
| Last rotated | Ngày rotation gần nhất |
| Emergency revoke | Provider console/API và owner on-call |

### 11.2. Rotation định kỳ

Rotation định kỳ giúp giảm thời gian một credential bị lộ vẫn có thể sử dụng. Lịch cụ thể phụ thuộc loại credential, khả năng tự động rotation, mức độ rủi ro và yêu cầu tổ chức; không áp một chu kỳ giống nhau cho mọi secret.

Quy trình rotation thông thường:

1. Tạo credential mới trong provider.
2. Cấp quyền tối thiểu và lưu vào secret manager.
3. Cập nhật reference/environment/file mount cho Backstage.
4. Rollout hoặc restart backend theo cơ chế config đang dùng.
5. Kiểm tra integration hoạt động bằng credential mới.
6. Revoke credential cũ.
7. Kiểm tra audit log và xác nhận không còn consumer dùng credential cũ.
8. Cập nhật inventory và rotation record.

Nếu provider hỗ trợ overlap hai credential, hãy giữ credential cũ trong thời gian chuyển đổi ngắn để giảm downtime. Với signing key, phải cập nhật verifier/trust store trước hoặc cùng thời điểm key mới bắt đầu ký.

### 11.3. Rotation khẩn cấp khi secret bị lộ

Khi phát hiện secret bị lộ:

1. **Contain:** xác định secret ID, loại credential, quyền và phạm vi tài nguyên có thể bị ảnh hưởng.
2. **Revoke:** thu hồi credential đã lộ ngay theo quy trình incident; không chờ deploy xong mới revoke nếu đang có nguy cơ bị khai thác.
3. **Rotate:** tạo credential mới với quyền tối thiểu và cập nhật consumer.
4. **Invalidate:** xóa token cache/session nếu provider hỗ trợ; restart workload khi cần để bỏ giá trị cũ khỏi process.
5. **Investigate:** kiểm tra audit log, repository history, CI log, artifact, image và outbound activity.
6. **Remove copies:** xóa secret khỏi file, image, artifact và log theo chính sách lưu trữ; xử lý Git history nếu cần nhưng không coi việc rewrite history là thay thế revoke.
7. **Verify:** xác nhận credential cũ không còn dùng được và credential mới hoạt động.
8. **Review:** cập nhật incident report, nguyên nhân gốc và biện pháp phòng ngừa.

Không chỉ xóa secret khỏi commit mới nhất. Nếu token vẫn còn hiệu lực, người đã sao chép token vẫn có thể sử dụng nó.

## 12. Secret scanning và CI/CD controls

Để ngăn secret lọt vào repository hoặc artifact:

- Bật secret scanning trên SCM nếu provider hỗ trợ.
- Dùng pre-commit scanner để phát hiện secret trước khi commit.
- Chạy scanner trong CI trên diff và repository history theo policy.
- Quét container image, package artifact và deployment manifest.
- Chặn merge/release khi phát hiện secret thật.
- Không in giá trị secret trong log của scanner hoặc pipeline.
- Có quy trình false-positive suppression được review, không tắt scanner toàn repository.
- Quét cả TechDocs, Catalog YAML và Software Template output.

Các vị trí cần kiểm tra:

| Asset | Kiểm tra |
| --- | --- |
| Git repository | Token, private key, `.env`, kubeconfig, credential JSON |
| Container image | ENV, layer file, copied config, build artifact |
| CI/CD logs | Shell trace, debug output, action input, exception |
| Helm/Kubernetes manifests | Secret literal, ConfigMap nhầm chứa credential |
| Backstage config | Token, password, privateKey, clientSecret |
| TechDocs/Templates | Sample credential thật, token trong screenshot hoặc generated file |
| Backup/diagnostic bundle | Config dump, crash dump, environment snapshot |

## 13. Ví dụ triển khai an toàn cho DEVOPS_BACKSTAGE

Giả sử portal có ba nhu cầu: đọc GitHub repository, ký release manifest và đọc trạng thái workload trên Kubernetes.

| Nhu cầu | Danh tính | Nơi giữ credential | Quyền |
| --- | --- | --- | --- |
| Catalog đọc SCM | GitHub App | Secret manager, runtime injection | Read-only repository/organization cần thiết |
| Publish repository | GitHub App riêng hoặc token tách biệt | Secret manager | Tạo repo và workflow theo template |
| Ký release | Signing service workload identity | KMS/HSM | Chỉ gọi sign trên key release |
| Đọc Kubernetes | Pod workload identity hoặc client-side user auth | Cloud identity provider | Read-only trên cluster/namespace được duyệt |

Quy trình:

1. Platform tạo GitHub App với permission chỉ đủ đọc source cho Catalog.
2. App private key và client secret được lưu trong secret manager, không commit.
3. Backend nhận credential qua environment hoặc mounted file khi start.
4. Config schema đánh dấu trường nhạy cảm là `secret`; không expose qua frontend.
5. Release pipeline lấy OIDC token để gọi signing service.
6. Signing service dùng KMS/HSM key và ghi audit event theo release identity.
7. Kubernetes integration dùng workload identity và RBAC read-only, hoặc client-side auth nếu cần quyền riêng theo user.
8. CI quét source, image, manifest và TechDocs để phát hiện secret.
9. Rotation runbook xác định owner, cách cấp mới, kiểm thử và revoke cho từng credential.

Kiến trúc này tách quyền đọc SCM, quyền publish, quyền ký và quyền đọc cluster. Nếu một credential bị lộ, phạm vi ảnh hưởng được giới hạn vào chức năng mà credential đó đại diện.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Backstage báo thiếu biến `GITHUB_TOKEN` | Secret chưa được inject vào backend process hoặc tên biến sai | Kiểm tra deployment secret mapping và restart backend |
| GitHub integration trả 401 | Token hết hạn, bị revoke hoặc private key/App config sai | Kiểm tra credential status, App installation và audit log |
| GitHub trả 403 | Token thiếu permission/scope hoặc vượt policy | Xác định API cần dùng và cấp đúng permission tối thiểu |
| App config đọc được nhưng secret xuất hiện ở frontend | Config schema đánh dấu `frontend` hoặc frontend tự nhận secret | Sửa visibility thành `secret`/`backend`, kiểm tra browser bundle và response |
| GitHub App không tạo installation token | App chưa cài vào org/repo hoặc key/client secret sai | Kiểm tra App ID, installation owner, private key và permission |
| Secret file không tìm thấy trong container | Mount path hoặc include path sai | Kiểm tra runtime mount và đường dẫn tương đối của config |
| Secret đã đổi nhưng backend vẫn dùng giá trị cũ | Config được nạp lúc startup | Restart/rollout hoặc dùng secret provider có refresh được thiết kế rõ |
| Cloud API trả AccessDenied | Workload identity trust hoặc IAM role quá hẹp/sai principal | Kiểm tra OIDC claims, audience, role binding và resource policy |
| Mọi user thấy cùng Kubernetes workload | Backend đang dùng server-side shared identity | Kiểm tra mô hình auth; chuyển client-side nếu cần user-specific access |
| Signature verification thất bại sau rotation | Verifier chưa trust public key/certificate mới hoặc key ID sai | Cập nhật trust bundle và kiểm tra signing metadata |
| Signing service từ chối request | Caller không có quyền sign hoặc key policy sai | Kiểm tra workload identity, KMS IAM và audit log |
| Scanner phát hiện secret trong Git history | Secret cũ vẫn nằm trong commit history | Revoke/rotate trước, sau đó xử lý history và artifact theo incident policy |
| Secret bị ghi vào log | Debug output hoặc exception chứa config/header | Tắt log nhạy cảm, redaction, xử lý log retention và rotate credential |

### Quy trình điều tra

1. Xác định secret ID và loại credential; không yêu cầu người báo lỗi gửi secret value.
2. Kiểm tra secret store, expiry, version và access policy.
3. Xác minh consumer thực tế: plugin, backend process, pipeline hoặc signing service.
4. Kiểm tra log đã redacted và audit log của provider.
5. Kiểm tra config schema visibility và runtime injection.
6. Kiểm tra quyền thực tế tại SCM/cloud/Kubernetes.
7. Nếu nghi ngờ lộ secret, revoke/rotate trước khi tiếp tục debug.
8. Xác nhận credential cũ không còn hoạt động và cập nhật inventory.

## 15. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE dùng GitHub PAT có quyền ghi để Catalog đọc repository và Scaffolder publish project. Backend cũng dùng một service account JSON key để truy cập Google Cloud, còn release pipeline lưu private signing key trong CI secret. Một lần debug, toàn bộ app config được ghi vào log.

**Yêu cầu:**

1. Lập inventory cho PAT, Google service account key, signing key và OAuth client secret.
2. Phân loại consumer, owner, privilege, storage, expiry và revoke procedure.
3. Thiết kế GitHub App read-only riêng cho Catalog.
4. Tạo credential publish riêng cho Scaffolder với permission tối thiểu.
5. Chuyển secret khỏi `app-config.yaml` sang secret manager và runtime injection.
6. Đánh dấu config field nhạy cảm bằng `@visibility secret`.
7. Thay service account key bằng Workload Identity Federation nếu môi trường hỗ trợ.
8. Chuyển private signing key sang KMS/HSM hoặc keyless signing.
9. Bảo đảm frontend, Catalog annotation và TechDocs không chứa secret value.
10. Thêm secret scanning cho Git, CI logs, container image và template output.
11. Xây dựng rotation runbook và thử revoke credential cũ trong staging.
12. Viết incident response khi phát hiện token đã bị commit vào Git.

**Tiêu chí hoàn thành:** Không có credential thật trong repository/image/log/frontend; mỗi credential có owner và privilege rõ; cloud access dùng short-lived identity khi có thể; signing key được bảo vệ bằng KMS/HSM hoặc keyless flow; token cũ có thể revoke và có bằng chứng kiểm tra.

## 16. Checklist trước production

- [ ] Đã lập inventory secret và chỉ lưu reference, không lưu secret value.
- [ ] Không commit token, password, private key, kubeconfig hoặc service account JSON.
- [ ] `app-config.yaml` chỉ chứa cấu hình không nhạy cảm hoặc secret reference.
- [ ] `app-config.local.yaml` và runtime secret file không nằm trong version control.
- [ ] Secret được cấp từ secret manager hoặc workload identity.
- [ ] Config schema đánh dấu secret là `secret`, không phải `frontend`.
- [ ] Đã chạy `backstage-cli config:check` và review config docs.
- [ ] GitHub App/PAT có quyền tối thiểu theo từng consumer.
- [ ] SCM read và publish credential được tách khi cần.
- [ ] GitHub App private key và client secret được bảo vệ riêng.
- [ ] Signing private key nằm trong KMS/HSM hoặc keyless workflow khi phù hợp.
- [ ] Signing service chỉ có quyền ký trên key cần thiết.
- [ ] Public verification key/trust policy có quy trình cập nhật và lưu giữ.
- [ ] Cloud workload dùng managed identity/OIDC federation nếu khả thi.
- [ ] OIDC trust policy giới hạn issuer, audience và workload claims.
- [ ] Kubernetes server-side credential có RBAC tối thiểu; đã hiểu shared identity semantics.
- [ ] Không ghi secret vào log, trace, error response hoặc diagnostic bundle.
- [ ] Catalog annotation, TechDocs và Software Template không chứa secret value.
- [ ] Secret scanning chạy trên source, CI, image và artifact.
- [ ] Có lịch rotation, owner, audit và emergency revoke procedure.
- [ ] Đã thử rotation/revocation trên staging.
- [ ] Có incident runbook khi secret bị lộ.

## 17. Ghi nhớ

Secret là credential có thể đại diện cho quyền truy cập thật, vì vậy phải quản lý từ lúc tạo tới khi revoke. Backstage hỗ trợ tham chiếu secret qua environment variable, `$env`, `$file` và `$include`, nhưng config được nạp lúc startup và những cơ chế này không thay thế secret manager. Giữ SCM token và GitHub App private key ở backend; dùng GitHub App hoặc token scope tối thiểu. Giữ signing private key trong KMS/HSM hoặc dùng keyless signing với OIDC identity. Dùng workload identity và short-lived cloud credential thay static access key khi có thể. Không đưa secret vào frontend, Catalog, TechDocs, build artifact hoặc log. Mỗi credential cần owner, quyền tối thiểu, audit, rotation và quy trình revoke khẩn cấp để bảo vệ chuỗi cung ứng của DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage — Integrations](https://backstage.io/docs/integrations/)
- [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/)
- [Backstage — GitHub Locations and Token Scopes](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — GitHub Apps](https://backstage.io/docs/next/integrations/github/github-apps/)
- [Backstage — Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Backstage — Auth Service](https://backstage.io/docs/next/backend-system/core-services/auth/)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP — Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
- [Sigstore — Signing Blobs and Files](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/)
- [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation)
- [GitHub — Configuring OpenID Connect in Cloud Providers](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-cloud-providers)
