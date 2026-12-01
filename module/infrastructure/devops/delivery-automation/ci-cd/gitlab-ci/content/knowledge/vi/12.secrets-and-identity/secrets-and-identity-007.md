# Kết nối kho bí mật theo khả năng của GitLab và hệ thống đích

Pipeline CI/CD thường cần token để truy cập registry, mật khẩu để chạy migration, khóa ký gói hoặc thông tin xác thực để triển khai. Đưa các giá trị này vào repository hay ghi trực tiếp trong file `.gitlab-ci.yml` khiến chúng dễ xuất hiện trong lịch sử Git, log và bản sao cấu hình. Một kho bí mật (secrets manager) giúp lưu trữ, phân quyền, ghi audit và xoay vòng thông tin xác thực tập trung.

GitLab CI/CD có thể lấy secrets từ các nhà cung cấp bên ngoài thông qua từ khóa `secrets`. Các tích hợp chính thức hỗ trợ HashiCorp Vault, AWS Secrets Manager, Azure Key Vault và Google Cloud Secret Manager. Các tích hợp này dùng ID token theo chuẩn OpenID Connect (OIDC) để xác thực job. Với hệ thống hỗ trợ OIDC khác, job có thể tự dùng ID token để đổi lấy quyền truy cập ngắn hạn thông qua API hoặc CLI của nhà cung cấp.

Bài học này hướng dẫn cách chọn mô hình kết nối theo hạ tầng hiện có, cấu hình quyền tối thiểu và kiểm tra secret được cấp đúng cho job cần dùng.

## 1. Phân biệt CI/CD variable và secret từ kho bên ngoài

CI/CD variable là một biến được GitLab cung cấp cho job theo cấu hình của project, group hoặc instance. Biến có thể chứa cấu hình thông thường hoặc một secret. Secret từ kho bên ngoài được lưu trong hệ thống chuyên trách và job phải yêu cầu rõ ràng bằng từ khóa `secrets`.

| Tiêu chí | CI/CD variable | Secret từ kho bên ngoài |
| --- | --- | --- |
| Nơi lưu giá trị | GitLab CI/CD settings | Vault hoặc dịch vụ quản lý secrets của nhà cung cấp |
| Cách job nhận | GitLab cung cấp theo phạm vi và điều kiện biến | Job khai báo secret cần lấy trong `secrets` |
| Xác thực | Theo quyền và chính sách của GitLab | Thường dùng OIDC ID token hoặc IAM role/workload identity |
| Phân quyền | Protected, masked, environment scope và quyền quản lý biến | Policy, role, IAM và điều kiện claim của danh tính |
| Audit và vòng đời | Theo khả năng quản lý biến của GitLab | Theo khả năng audit, versioning, rotation và policy của kho bí mật |

Không phải mọi biến đều cần đưa sang một secrets manager. Những giá trị không nhạy cảm như tên registry, tên môi trường hoặc cờ bật tính năng có thể tiếp tục là CI/CD variables. Password, private key, access token và credential có quyền truy cập hệ thống nên được lưu trong kho bí mật phù hợp.

## 2. Cách GitLab lấy secret bằng OIDC

OIDC cho phép job chứng minh danh tính với hệ thống đích mà không cần lưu một mật khẩu dài hạn trong GitLab. Luồng tổng quát:

1. Job khai báo `id_tokens` và chỉ định audience (`aud`) cho dịch vụ đích.
2. GitLab cấp một ID token dạng JSON Web Token (JWT) có thời hạn ngắn cho job.
3. Job hoặc GitLab Runner gửi token đến dịch vụ đích theo cơ chế tích hợp.
4. Dịch vụ đích kiểm tra issuer, chữ ký, audience, thời hạn và các claim được ràng buộc trong trust policy.
5. Nếu danh tính hợp lệ, dịch vụ cấp quyền hoặc credential tạm thời theo role/policy.
6. GitLab Runner dùng quyền đó để lấy đúng secret mà job yêu cầu.
7. Secret được cung cấp cho job dưới dạng file hoặc giá trị biến theo cấu hình.

~~~mermaid
sequenceDiagram
    participant J as GitLab Job
    participant G as GitLab CI/CD
    participant R as GitLab Runner
    participant S as Secrets Manager
    J->>G: Khai báo id_tokens và secrets
    G->>J: Cấp ID token có audience
    R->>S: Xác thực bằng ID token
    S->>S: Kiểm tra issuer, aud và claims
    S-->>R: Cấp quyền ngắn hạn
    R->>S: Đọc secret theo policy
    S-->>R: Trả giá trị secret
    R-->>J: Cung cấp file hoặc biến cho job
~~~

Điểm quan trọng là kho bí mật cần tin cậy đúng danh tính của GitLab và giới hạn quyền cho danh tính đó. Chỉ kiểm tra issuer là chưa đủ. Nên ràng buộc thêm project hoặc namespace, ref được bảo vệ, môi trường triển khai và audience để một token từ pipeline khác không thể dùng cùng role.

## 3. Từ khóa `secrets` và cách GitLab cung cấp giá trị

`secrets` là từ khóa cấp job. Mỗi mục con là tên biến mà job sẽ dùng, còn phần cấu hình bên dưới xác định nhà cung cấp và secret cần lấy.

Ví dụ tổng quát:

~~~yaml
deploy:
  stage: deploy
  id_tokens:
    DEPLOY_ID_TOKEN:
      aud: https://secrets.example.com
  secrets:
    DEPLOY_CONFIG:
      # Cấu hình provider tương ứng được đặt tại đây.
      file: true
  script:
    - ./scripts/deploy.sh
~~~

Đây là cấu trúc minh họa, chưa phải cấu hình hoàn chỉnh của một provider. Tên provider và trường bắt buộc khác nhau giữa Vault, AWS, Azure và GCP.

### Mặc định secret được cung cấp dưới dạng file

Theo mặc định, `secrets:file` là `true`. GitLab Runner ghi giá trị secret vào một file tạm; biến môi trường mang tên khai báo trong `secrets` chứa đường dẫn đến file đó. Ví dụ, nếu secret tên `DATABASE_PASSWORD`, script nhận `$DATABASE_PASSWORD` là đường dẫn file, không phải nội dung mật khẩu.

~~~yaml
database-migration:
  stage: deploy
  secrets:
    DATABASE_PASSWORD:
      # Phần provider được cấu hình trong job thực tế.
      file: true
  script:
    - ./scripts/migrate.sh --password-file "$DATABASE_PASSWORD"
~~~

Nếu phần mềm cần nhận trực tiếp giá trị trong biến môi trường, có thể đặt `file: false` bên trong cấu hình của secret:

~~~yaml
secrets:
  DATABASE_PASSWORD:
    # Phần provider được cấu hình trong job thực tế.
    file: false
~~~

Chọn file khi công cụ nhận được đường dẫn đến certificate, private key hoặc file cấu hình. Chỉ dùng `file: false` khi chương trình thật sự cần giá trị trực tiếp. Dù ở dạng nào, không in nội dung secret ra log.

### Chỉ job cần mới yêu cầu secret

Không cần khai báo secret ở cấp toàn pipeline. Hãy đặt `secrets` trong đúng job sử dụng nó. Job build không cần password production thì không nên nhận password đó. Cách khai báo tường minh giúp giảm phạm vi truy cập và giúp reviewer thấy job nào đang cần thông tin nhạy cảm.

Tài liệu GitLab hiện ghi các tích hợp external secrets chính thức ở tier Premium và Ultimate; OIDC ID tokens có phạm vi hỗ trợ rộng hơn. Kiểm tra tier, phiên bản GitLab và phiên bản Runner trước khi chọn tích hợp. AWS Secrets Manager tích hợp sẵn yêu cầu GitLab Runner 18.3 trở lên.

## 4. Chọn kho bí mật theo hệ thống đích

| Hệ thống đang dùng | Kho bí mật phù hợp | Cơ chế danh tính thường dùng |
| --- | --- | --- |
| Hạ tầng tự quản lý hoặc đa đám mây | HashiCorp Vault | JWT/OIDC auth, Vault role và policy |
| AWS | AWS Secrets Manager | IAM role của Runner hoặc OIDC assume role |
| Microsoft Azure | Azure Key Vault | Federated identity credential qua OIDC |
| Google Cloud | Google Cloud Secret Manager | Workload Identity Federation |
| Hệ thống khác có OIDC | Secrets manager hoặc API của nhà cung cấp | Job tự đổi ID token lấy quyền truy cập ngắn hạn |

Ưu tiên kho bí mật mà tổ chức đã vận hành, có quy trình cấp quyền, audit, backup và rotation. Tránh dựng thêm một hệ thống chỉ để chứa một token nếu hệ thống hiện có đã đáp ứng yêu cầu. Nếu hệ thống đích không hỗ trợ OIDC, hãy đánh giá khả năng dùng credential ngắn hạn, broker trung gian hoặc một cơ chế tích hợp được quản trị; không mặc định chuyển sang lưu credential dài hạn trong YAML.

## 5. Kết nối HashiCorp Vault

Vault phù hợp khi tổ chức cần quản lý secrets tập trung, phân quyền theo path và dùng chung cho nhiều môi trường. GitLab tích hợp Vault qua JWT authentication. Trước khi khai báo job, quản trị viên Vault cần cấu hình auth method, policy và role.

### Chuẩn bị Vault

Ở mức khái niệm, cấu hình phía Vault cần:

- Bật JWT auth method.
- Cấu hình OIDC discovery URL trỏ đến GitLab instance để Vault xác minh token.
- Tạo policy chỉ cho phép đọc các path cần thiết, ví dụ secrets của ứng dụng trong môi trường staging.
- Tạo role gắn policy và ràng buộc claims như project, namespace, protected ref hoặc environment.
- Cấp cho GitLab job thông tin kết nối như URL Vault và role được phép dùng.

Ví dụ policy chỉ cấp quyền đọc một nhánh secret KV v2:

~~~hcl
path "ops/data/myapp/staging/*" {
  capabilities = ["read"]
}
~~~

Không cấp quyền đọc toàn bộ kho nếu job chỉ cần một vài secret. Role production nên tách khỏi role staging để một pipeline thử nghiệm không thể đọc credential production.

### Khai báo job lấy secret từ Vault

~~~yaml
variables:
  VAULT_SERVER_URL: https://vault.example.com
  VAULT_AUTH_ROLE: myapp-staging
  VAULT_AUTH_PATH: jwt

deploy-staging:
  stage: deploy
  environment:
    name: staging
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
  secrets:
    DATABASE_PASSWORD:
      vault: myapp/staging/database/password@ops
      token: $VAULT_ID_TOKEN
      file: true
  script:
    - ./scripts/migrate.sh --password-file "$DATABASE_PASSWORD"
    - ./scripts/deploy-staging.sh
~~~

Trong cú pháp ngắn `path/field@mount`:

- `myapp/staging/database` là path của secret.
- `password` là field chứa giá trị.
- `ops` là mount path của secrets engine.
- Nếu không khai báo engine, GitLab Runner mặc định dùng KV version 2.

`VAULT_SERVER_URL`, `VAULT_AUTH_ROLE` và `VAULT_AUTH_PATH` là thông tin định tuyến/xác định role, không phải secret. ID token được phát hành với audience trùng với cấu hình tin cậy phía Vault. Nếu dùng Vault Enterprise hoặc HCP Vault, có thể cần cấu hình thêm namespace.

## 6. Kết nối AWS Secrets Manager

AWS Secrets Manager lưu secret theo tên hoặc ARN, có thể chứa một chuỗi hay JSON gồm nhiều field. GitLab tích hợp với AWS bằng IAM role của Runner hoặc OIDC để assume role tạm thời. Với OIDC, trust policy của IAM role phải tin cậy GitLab issuer và giới hạn audience, project/ref claims phù hợp.

Ví dụ dùng OIDC:

~~~yaml
variables:
  AWS_REGION: us-east-1
  AWS_ROLE_ARN: arn:aws:iam::123456789012:role/gitlab-secrets-role

database-migration:
  stage: deploy
  id_tokens:
    AWS_ID_TOKEN:
      aud: sts.amazonaws.com
  secrets:
    DATABASE_PASSWORD:
      aws_secrets_manager:
        secret_id: myapp/staging/database
        field: password
      file: true
  script:
    - ./scripts/migrate.sh --password-file "$DATABASE_PASSWORD"
~~~

`AWS_REGION` xác định vùng chứa secret; `AWS_ROLE_ARN` là IAM role cần assume. `secret_id` chỉ secret cần đọc, còn `field` chọn field bên trong secret nếu giá trị được lưu dưới dạng JSON. Nếu không khai báo version, tích hợp sử dụng phiên bản hiện hành theo mặc định của AWS; có thể chọn version stage hoặc version ID khi quy trình phát hành cần cố định phiên bản.

AWS Secrets Manager có thể dùng IAM role được gắn cho GitLab Runner. Với Kubernetes executor hoặc autoscaling, cần kiểm tra role được gắn vào Runner manager theo hướng dẫn của GitLab; gắn role chỉ vào pod thực thi job có thể không đủ vì bước resolve secret được Runner manager xử lý.

## 7. Kết nối Azure Key Vault

Azure Key Vault phù hợp với tổ chức dùng Microsoft Entra ID và Azure. Cấu hình thường cần:

- URL của Key Vault.
- Client ID của ứng dụng hoặc managed identity liên quan.
- Tenant ID.
- Federated identity credential tin cậy issuer và audience của GitLab ID token.
- Quyền đọc secret phù hợp trên Key Vault.

Ví dụ:

~~~yaml
variables:
  AZURE_KEY_VAULT_SERVER_URL: https://my-vault.vault.azure.net
  AZURE_CLIENT_ID: 11111111-2222-3333-4444-555555555555
  AZURE_TENANT_ID: aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee

deploy-staging:
  stage: deploy
  id_tokens:
    AZURE_JWT:
      aud: https://gitlab.com
  secrets:
    DATABASE_PASSWORD:
      token: $AZURE_JWT
      azure_key_vault:
        name: DATABASE-PASSWORD
        version: 00000000000000000000000000000000
      file: true
  script:
    - ./scripts/deploy.sh --password-file "$DATABASE_PASSWORD"
~~~

Audience trong ví dụ là giá trị minh họa cho GitLab.com. Với GitLab Self-Managed hoặc cấu hình federated credential riêng, audience phải khớp chính xác giá trị đã đăng ký trong Azure. `name` là tên secret trong Key Vault; `version` là version ID do Azure cấp. Có thể bỏ version nếu quy trình muốn dùng version hiện hành và tích hợp hỗ trợ cách gọi đó.

## 8. Kết nối Google Cloud Secret Manager

Google Cloud dùng Workload Identity Federation (WIF) để tin cậy ID token của GitLab và đổi token đó thành access token ngắn hạn. Cách này tránh phải lưu service account key dài hạn trong GitLab.

Các bước cấu hình phía Google Cloud:

1. Tạo Workload Identity Pool và OIDC Provider nhận token từ GitLab instance.
2. Cấu hình issuer và allowed audience tương ứng với ID token.
3. Ánh xạ claim GitLab sang thuộc tính principal của Google, ví dụ `project_id`.
4. Ràng buộc điều kiện để chỉ project hoặc ref được phép mới được nhận danh tính.
5. Cấp role Secret Manager Secret Accessor cho principal trên đúng secret cần đọc.

Ví dụ khai báo trong GitLab:

~~~yaml
variables:
  GCP_PROJECT_NUMBER: "123456789012"
  GCP_WORKLOAD_IDENTITY_FEDERATION_POOL_ID: gitlab-pool
  GCP_WORKLOAD_IDENTITY_FEDERATION_PROVIDER_ID: gitlab-provider

deploy-staging:
  stage: deploy
  id_tokens:
    GCP_ID_TOKEN:
      aud: https://iam.googleapis.com/projects/$GCP_PROJECT_NUMBER/locations/global/workloadIdentityPools/$GCP_WORKLOAD_IDENTITY_FEDERATION_POOL_ID/providers/$GCP_WORKLOAD_IDENTITY_FEDERATION_PROVIDER_ID
  secrets:
    DATABASE_PASSWORD:
      gcp_secret_manager:
        name: myapp-staging-db-password
        version: 1
      token: $GCP_ID_TOKEN
      file: true
  script:
    - ./scripts/deploy.sh --password-file "$DATABASE_PASSWORD"
~~~

`GCP_PROJECT_NUMBER` là project number, không phải project ID. Pool ID và provider ID phải trùng cấu hình WIF. `version` có thể là số phiên bản cụ thể hoặc `latest` nếu muốn lấy phiên bản hiện hành. Hãy cấp quyền cho principal ở đúng secret; tránh cấp quyền đọc tất cả secrets của project nếu job chỉ cần một secret.

## 9. Dùng ID token với hệ thống không có tích hợp dựng sẵn

Nếu hệ thống đích hỗ trợ OIDC/JWT nhưng chưa có resolver riêng trong GitLab, job có thể khai báo ID token rồi dùng CLI hoặc API của nhà cung cấp để đổi token lấy quyền tạm thời.

~~~yaml
fetch-external-config:
  stage: deploy
  id_tokens:
    EXTERNAL_SECRETS_TOKEN:
      aud: https://secrets.example.com
  script:
    - ./ci/fetch-secret.sh
    - ./ci/deploy.sh
~~~

Script `fetch-secret.sh` đọc `EXTERNAL_SECRETS_TOKEN` từ môi trường, gửi token đến endpoint xác thực theo giao thức của nhà cung cấp, rồi lấy secret cần thiết. Không viết token ra file log, không truyền token qua tham số dòng lệnh nếu công cụ có thể ghi lại command line, và không lưu access token tạm thời vào cache hoặc artifact.

Cách này cần đội ngũ tự triển khai và bảo trì logic đổi token, kiểm tra audience/claims, đọc secret và cleanup. Nếu provider không hỗ trợ OIDC, cần một cơ chế xác thực khác được quản trị an toàn; không nên giả định `secrets` có thể kết nối trực tiếp tới mọi sản phẩm.

## 10. Chọn đúng phiên bản secret và quản lý rotation

Kho bí mật thường lưu nhiều phiên bản của cùng một secret. Việc chọn version ảnh hưởng đến khả năng tái lập và quá trình đổi credential:

| Cách chọn | Khi phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| Phiên bản hiện hành hoặc `latest` | Muốn pipeline tự dùng secret mới sau rotation | Kiểm thử tương thích trước khi chuyển version hiện hành. |
| Version ID cụ thể | Release cần dùng một giá trị cố định đã được kiểm thử | Cập nhật cấu hình khi phê duyệt version mới. |
| Version stage/label | Nhà cung cấp hỗ trợ nhãn như current hoặc pending | Xác định rõ khi nào nhãn được chuyển sang version mới. |

Quy trình rotation nên có các bước: tạo credential mới, cấp quyền cho hệ thống đích, cập nhật version trong kho bí mật, chạy kiểm thử bằng pipeline, chuyển alias/version hiện hành, rồi thu hồi credential cũ sau khi xác nhận hệ thống ổn định. Không xóa version cũ trước khi các job đang chạy hoặc quy trình rollback không còn cần nó.

## 11. Nguyên tắc bảo vệ khi job nhận secret

- **Cấp quyền tối thiểu:** mỗi role chỉ đọc đúng secret và đúng path cần cho job.
- **Ràng buộc danh tính:** giới hạn issuer, audience, project, namespace, protected ref và environment trong trust policy.
- **Tách môi trường:** dùng role và secret riêng cho development, staging và production.
- **Dùng token ngắn hạn:** ưu tiên OIDC hoặc workload identity thay cho access key dài hạn.
- **Chỉ yêu cầu ở job cần:** không khai báo secrets ở job build/test không liên quan.
- **Giữ file mặc định khi phù hợp:** dùng `file: true` cho certificate, private key và dữ liệu có thể truyền bằng file path.
- **Không ghi ra log:** tránh `echo`, `printenv`, shell tracing (`set -x`) và chế độ debug có thể in biến.
- **Không lưu vào artifact/cache:** kiểm tra thư mục output, report và cache để bảo đảm không chứa secret.
- **Hạn chế pipeline không tin cậy:** không cấp quyền production cho job chạy mã từ fork hoặc branch chưa được kiểm soát.
- **Theo dõi audit:** kiểm tra lịch sử đọc secret, danh tính role và thời điểm rotation trong hệ thống đích.

Masked variable hoặc log masking không thể ngăn một script có quyền đọc secret gửi dữ liệu ra ngoài. Ranh giới bảo vệ thực sự nằm ở việc job nào được cấp secret, token có claim nào và policy của hệ thống đích cho phép thao tác gì.

## 12. Chẩn đoán lỗi khi resolve secret

Secret thường được resolve trước khi lệnh trong `script` bắt đầu. Nếu job thất bại ở bước lấy secret, log có thể dừng ở giai đoạn **Resolving secrets**. Hãy kiểm tra theo trình tự:

1. **Provider và phiên bản:** tích hợp có được GitLab tier, phiên bản GitLab và Runner hiện tại hỗ trợ không?
2. **Tên secret và version:** path, mount, field, secret ID, key name và version có đúng không?
3. **Audience:** giá trị `aud` trong ID token có khớp audience mà provider tin cậy không?
4. **Issuer và chữ ký:** provider có nhận đúng GitLab URL và OIDC discovery/JWKS endpoint không?
5. **Claims và trust policy:** project, namespace, branch/tag, protected ref hoặc environment có thỏa điều kiện không?
6. **Quyền truy cập:** Vault policy, AWS IAM, Azure role hoặc GCP IAM có cấp quyền đọc đúng secret không?
7. **Kết nối mạng:** Runner manager có thể kết nối đến endpoint provider, DNS và TLS certificate có hợp lệ không?
8. **Dạng dữ liệu:** script có hiểu biến đang chứa đường dẫn file hay nội dung secret không?

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `The secrets provider can not be found` | Thiếu biến cấu hình provider hoặc Runner chưa hỗ trợ resolver | Kiểm tra biến cấu hình bắt buộc và phiên bản Runner. |
| Token bị từ chối | Sai audience, issuer, thời hạn hoặc claim không khớp | So sánh `aud`, GitLab URL và trust policy; không in token để debug. |
| `permission denied` hoặc `access denied` | Role/policy chưa có quyền đọc secret hoặc sai path | Kiểm tra quyền trên đúng secret và role được job sử dụng. |
| Secret không tìm thấy | Sai tên, path, mount, field hoặc version | Đối chiếu tên trong kho bí mật và cú pháp provider. |
| AWS báo không tìm thấy role từ metadata | Runner manager thiếu IAM role trong cấu hình dùng instance role | Gắn role vào đúng Runner manager theo hướng dẫn AWS/GitLab. |
| Azure báo JWT invalid | Federated credential hoặc audience không khớp; có thể do phiên bản Runner | Kiểm tra audience/issuer, phiên bản Runner và hướng dẫn troubleshooting của GitLab. |
| Script báo không đọc được password | Biến chứa đường dẫn file nhưng script xem như giá trị trực tiếp | Dùng tham số file hoặc đặt `file: false` nếu ứng dụng bắt buộc nhận giá trị. |

Không khắc phục lỗi bằng cách in ID token hoặc secret ra log. Nếu cần chẩn đoán, chỉ in tên provider, tên role, tên secret không nhạy cảm, mã lỗi và trạng thái cấu hình; che mọi token và giá trị xác thực.

## 13. Thực hành

Chọn một môi trường lab có Vault, AWS Secrets Manager, Azure Key Vault hoặc GCP Secret Manager. Tạo một secret thử nghiệm không có quyền truy cập production. Cấu hình OIDC provider và role chỉ cho phép một project/ref cụ thể đọc secret đó.

Tạo job `read-staging-secret` với `id_tokens` có audience đúng và khai báo secret trong `secrets`. Để mặc định `file: true`, sau đó cho script kiểm tra file tồn tại và truyền đường dẫn file vào chương trình thử nghiệm. Chạy pipeline trên ref được phép và xác nhận job đọc được secret mà không in nội dung.

Tiếp theo, thay đổi một điều kiện trust policy, ví dụ audience hoặc project claim, rồi chạy lại để quan sát provider từ chối token. Khôi phục điều kiện đúng và thử giới hạn role chỉ đọc một path khác để quan sát lỗi quyền. Cuối cùng, tạo version mới của secret thử nghiệm, chuyển alias/version hiện hành và xác nhận pipeline nhận phiên bản mới theo chính sách đã chọn.

Ghi lại các thông tin sau trong tài liệu vận hành của nhóm: provider, audience, role, claim được ràng buộc, path/secret được phép đọc, version policy, Runner cần kết nối mạng, người sở hữu và quy trình rotation. Không ghi giá trị secret hoặc token vào tài liệu.

## Tài liệu tham khảo

- [GitLab Docs: Use external secrets in CI/CD](https://docs.gitlab.com/ci/secrets/)
- [GitLab Docs: OIDC authentication using ID tokens](https://docs.gitlab.com/ci/secrets/id_token_authentication/)
- [GitLab Docs: HashiCorp Vault](https://docs.gitlab.com/ci/secrets/hashicorp_vault/)
- [GitLab Docs: AWS Secrets Manager](https://docs.gitlab.com/ci/secrets/aws_secrets_manager/)
- [GitLab Docs: Azure Key Vault](https://docs.gitlab.com/ci/secrets/azure_key_vault/)
- [GitLab Docs: Google Cloud Secret Manager](https://docs.gitlab.com/ci/secrets/gcp_secret_manager/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
