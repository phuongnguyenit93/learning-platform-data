# Bí mật đám mây (Cloud secret)

Cloud secret là dữ liệu xác thực hoặc dữ liệu mật mà ứng dụng, người dùng hay workload cần để chứng minh danh tính, thiết lập kết nối hoặc thực hiện thao tác được cấp quyền. Ví dụ gồm mật khẩu database, API key, access token, refresh token, webhook signing secret, private key, credential của dịch vụ bên thứ ba và thông tin bootstrap. Nếu secret bị lộ, người khác có thể sử dụng nó như chính chủ thể hợp lệ cho tới khi credential bị thu hồi, hết hạn hoặc bị vô hiệu hóa.

Trên cloud, secret thường đi qua nhiều hệ thống: secret manager, key management service (KMS), CI/CD, container image, workload, log, backup, cache, support tool và quy trình vận hành. Chỉ mã hóa dữ liệu tại nơi lưu không đủ nếu quá nhiều principal có thể đọc plaintext, nếu secret bị in ra log hoặc nếu bản sao cũ còn tồn tại sau khi credential đã được xoay vòng.

Quản trị cloud secret cần kiểm soát toàn bộ vòng đời: kiểm kê, phân loại, tạo, lưu trữ, cấp phát, sử dụng, xoay vòng, thu hồi, xóa và điều tra khi lộ lọt. Bài học này tập trung vào thiết kế và vận hành secret management trên cloud, bao gồm kho lưu trữ, mã hóa, quyền truy cập, phân phối cho workload, CI/CD, dynamic secret, certificate, audit, scanning, backup và incident response.

## 1. Cloud secret là gì?

Secret là giá trị cần được giữ kín vì người sở hữu có thể dùng nó để xác thực, ký, giải mã hoặc truy cập tài nguyên. Secret có thể là một chuỗi, một file, một cặp khóa hoặc một đối tượng credential có nhiều thành phần.

Ví dụ:

- Mật khẩu kết nối database hoặc cache.
- API key của nhà cung cấp thanh toán, email hoặc analytics.
- Access token và refresh token.
- Private key dùng ký request, JWT hoặc artifact.
- Webhook signing secret.
- Credential của service account hoặc tài khoản tích hợp.
- Client secret của OAuth application.
- Password hoặc key dùng cho backup, replication và data transfer.
- Secret bootstrap được dùng khi khởi tạo workload.
- Certificate private key và dữ liệu cần thiết để xác thực TLS.

Một giá trị không nhất thiết phải có tên `secret` mới cần bảo vệ. Connection string có thể chứa username và password; file cấu hình có thể chứa token; URL có thể nhúng credential; biến môi trường có thể chứa private key. Cần phân loại theo khả năng xác thực hoặc cấp quyền, không chỉ theo tên trường.

## 2. Phân biệt secret, encryption key và certificate

Các loại dữ liệu mật có vai trò khác nhau và cần vòng đời phù hợp.

| Loại | Vai trò | Ví dụ | Kiểm soát trọng tâm |
|---|---|---|---|
| Application secret | Xác thực ứng dụng với dịch vụ | API key, client secret | Secret manager, scope, rotation |
| User/service credential | Xác thực một principal | DB password, service password | Identity lifecycle, least privilege |
| Token | Mang quyền truy cập trong thời hạn | Access/refresh token | TTL, audience, revocation |
| Signing key | Ký dữ liệu để bên khác xác minh | Private key ký JWT | Key custody, signing policy |
| Encryption key | Mã hóa hoặc giải mã dữ liệu | Data encryption key | KMS/HSM, key policy, rotation |
| TLS private key | Chứng minh quyền sở hữu certificate | Private key của server | Certificate lifecycle, restricted use |
| Certificate | Chứa public key và thông tin danh tính | TLS certificate | Issuance, validation, renewal |

Secret manager thường lưu và phân phối credential. KMS quản lý key dùng cho mã hóa, giải mã hoặc ký. HSM có thể bảo vệ key material trong phần cứng chuyên dụng. Certificate authority (CA) phát hành và quản lý certificate. Các dịch vụ có thể tích hợp với nhau nhưng không nên nhầm vai trò.

Xoay vòng encryption key không đồng nghĩa đã đổi password database hoặc API key. Gia hạn certificate cũng không tự động thu hồi private key cũ nếu key đó vẫn còn được chấp nhận ở nơi khác.

## 3. Cloud secret trong bề mặt tấn công

Một secret có thể bị lộ tại bất kỳ điểm nào trong vòng đời:

~~~mermaid
flowchart TD
    G[Secret generation or issuance] --> V[Secret manager / vault]
    V --> A[Authenticated workload]
    A --> P[Process memory or mounted file]
    P --> S[Target service or API]
    V --> R[Rotation and versioning]
    R --> A
    V --> L[Audit events]
    P --> X[Logs, traces, crash dumps]
    V --> B[Backup or replica]
    L --> M[Central monitoring]
    X --> M
~~~

Các đường rủi ro phổ biến:

- Secret được commit vào Git hoặc lưu trong ticket, chat và tài liệu.
- Credential nằm trong image, build artifact, user data hoặc IaC state.
- Principal có quyền đọc secret rộng hơn nhu cầu.
- Workload lấy secret qua một identity không được ràng buộc chặt.
- Secret được truyền qua log, trace, exception hoặc URL.
- Cache hoặc file tạm giữ bản sao sau khi rotation.
- Backup hoặc replica còn secret đã thu hồi.
- Secret cũ không được vô hiệu hóa ở hệ thống đích.
- Secret manager hoặc KMS policy bị thay đổi trái phép.
- Secret bị lộ nhưng không có inventory để tìm consumer và thu hồi đầy đủ.

## 4. Lập inventory cloud secret

Không thể bảo vệ một secret mà tổ chức không biết nó tồn tại, được dùng ở đâu hoặc ai chịu trách nhiệm. Inventory nên bao phủ secret trong cloud secret manager, CI/CD, ứng dụng, workload, hệ thống bên thứ ba và các kho lưu trữ liên quan.

### 4.1. Nguồn phát hiện

Đối chiếu:

- Cloud secret manager và vault.
- KMS key inventory và key usage.
- Application configuration và deployment manifest.
- CI/CD variable, environment, protected file và pipeline configuration.
- Infrastructure-as-code state và plan artifact.
- Container image, build artifact và package.
- Kubernetes Secret và external secret integration.
- Database user, service credential và integration account.
- Certificate manager và private key store.
- Repository history và secret scanning result.
- Backup, snapshot, cache và disaster recovery environment.
- Vendor portal và credential do bên thứ ba cấp.

Không đọc hoặc xuất plaintext chỉ để lập inventory. Thu thập metadata, owner, loại secret, nơi lưu, consumer và trạng thái. Với nơi không thể kiểm kê tự động, ghi nhận giới hạn và owner chịu trách nhiệm.

### 4.2. Trường thông tin cần ghi

| Trường | Nội dung |
|---|---|
| Secret ID | Mã tham chiếu không chứa giá trị bí mật |
| Secret name | Tên theo quy ước |
| Type | API key, password, token, private key... |
| Provider / account | Nền tảng và account sở hữu |
| Store / path | Secret manager, vault hoặc secret path |
| Owner | Nhóm kỹ thuật và owner nghiệp vụ |
| Consumer | Workload, pipeline hoặc service sử dụng |
| Principal | Identity được phép đọc hoặc dùng secret |
| Target system | Hệ thống chấp nhận credential |
| Scope | Action, resource, tenant hoặc environment |
| Version | Phiên bản hiện tại và trạng thái |
| Created / rotated | Ngày tạo và lần xoay vòng gần nhất |
| Expiry | Hạn dùng hoặc ngày review |
| Rotation method | Tự động, dynamic hoặc thủ công |
| Classification | Mức nhạy cảm và tác động khi lộ |
| Backup / replica | Nơi có bản sao |
| Revocation method | Cách vô hiệu hóa tại hệ thống đích |
| Evidence | Policy, audit event và test record |

Không đưa secret value, password, recovery code hoặc private key vào inventory, ticket hay báo cáo. Dùng ID hoặc reference để liên kết với kho quản lý.

## 5. Phân loại và ưu tiên bảo vệ

Không phải mọi secret có mức tác động như nhau. Ưu tiên theo quyền mà secret mở ra, thời gian có thể sử dụng, khả năng thu hồi và phạm vi hệ thống phụ thuộc.

Có thể phân loại:

- **Critical:** root/emergency credential, signing key có ảnh hưởng rộng, credential quản trị production hoặc key giải mã dữ liệu quan trọng.
- **High:** database credential production, payment API key, cloud automation credential và token có quyền nhạy cảm.
- **Moderate:** credential của service nội bộ với scope giới hạn và khả năng thu hồi nhanh.
- **Low:** secret thử nghiệm đã giới hạn trong sandbox, không chứa dữ liệu thật và có TTL ngắn.

Mức phân loại cần xét:

1. Quyền và tài nguyên mà secret cho phép truy cập.
2. Số workload hoặc tenant sử dụng chung.
3. Secret có thể được dùng từ Internet hay chỉ trong mạng riêng?
4. Thời hạn và khả năng phát hiện việc sử dụng trái phép.
5. Hệ thống có hỗ trợ revoke ngay không?
6. Có bản sao ở log, cache, backup hoặc thiết bị người dùng không?
7. Secret có cho phép thay đổi IAM, logging hoặc security policy không?

Một secret có scope hẹp nhưng được dùng bởi hàng trăm workload có thể có blast radius lớn. Secret quản trị có TTL ngắn vẫn cần kiểm soát nghiêm vì hành động trong khoảng hiệu lực có thể gây tác động cao.

## 6. Thiết kế secret manager và vault

Secret manager là dịch vụ lưu trữ, quản lý phiên bản và phân phối secret tới principal được phép. Tùy nền tảng, dịch vụ có thể tích hợp KMS, audit, rotation, replication và policy.

Một thiết kế tốt cần:

- Dùng secret manager hoặc vault được tổ chức phê duyệt.
- Tách secret theo ứng dụng, môi trường, tenant và mức nhạy cảm.
- Dùng path hoặc naming convention có owner và purpose.
- Giới hạn principal có thể đọc, ghi, version, delete hoặc administer.
- Bật encryption at rest và bảo vệ transport.
- Bật audit cho read, write, rotate, delete và policy change.
- Quản lý version và trạng thái current/previous/disabled.
- Có cơ chế rotation và revocation rõ ràng.
- Giới hạn replication và backup theo phân loại.
- Có phương án availability, recovery và break-glass.

Không gom mọi secret vào một kho với một role đọc toàn bộ. Tách boundary để một workload hoặc team bị xâm nhập không thể lấy credential của hệ thống không liên quan.

### 6.1. Naming convention

Tên secret nên giúp nhận biết purpose mà không tiết lộ giá trị:

~~~text
/prod/payments/database/credential
/prod/notifications/provider-api
/staging/catalog/search-service
/security/artifact-signing/private-key
~~~

Quy ước cần nhất quán giữa provider, account, region và môi trường. Không đưa password hoặc token vào tên, tag hay description.

### 6.2. Metadata và ownership

Mỗi secret nên có metadata về owner, consumer, environment, classification, rotation policy, expiry và target service. Metadata không phải secret value nhưng vẫn cần quyền đọc phù hợp vì nó có thể tiết lộ topology hoặc nhà cung cấp.

## 7. Mã hóa khi lưu và quản lý khóa

Secret manager thường mã hóa dữ liệu khi lưu bằng khóa do provider quản lý hoặc khóa khách hàng quản lý. Một số hệ thống dùng envelope encryption: dữ liệu được mã hóa bằng data encryption key (DEK), sau đó DEK được bảo vệ bằng key-encryption key (KEK) trong KMS.

~~~mermaid
flowchart LR
    P[Plaintext secret] --> E[Encrypt with DEK]
    K[KMS / KEK] --> W[Wrap DEK]
    E --> C[Ciphertext secret]
    W --> D[Encrypted DEK]
    C --> S[(Secret store)]
    D --> S
    S --> R[Authorized retrieval]
    R --> K
    K --> U[Unwrap DEK]
    U --> X[Decrypt for authorized consumer]
~~~

Các nguyên tắc:

- Dùng encryption service và thư viện được duy trì.
- Bảo vệ KEK bằng KMS/HSM theo nhu cầu.
- Tách quyền đọc secret khỏi quyền quản trị key khi nền tảng hỗ trợ.
- Hạn chế workload nào có thể yêu cầu decrypt.
- Bật audit cho decrypt và key policy change.
- Xác định cách xoay vòng KEK và tái mã hóa dữ liệu.
- Bảo vệ backup của key metadata và recovery process.
- Không lưu key plaintext cạnh ciphertext.
- Không tự thiết kế thuật toán hoặc protocol mã hóa.

Mã hóa at rest giảm rủi ro khi storage media hoặc bản sao bị truy cập trái phép. Nó không ngăn một ứng dụng có quyền hợp lệ đọc secret plaintext. Access policy, workload identity và kiểm soát runtime vẫn là lớp thiết yếu.

## 8. KMS, HSM và ranh giới quản lý khóa

KMS quản lý key object và cung cấp thao tác mật mã qua API. HSM bảo vệ key material trong phần cứng chuyên dụng và có thể được dùng cho yêu cầu kiểm soát hoặc compliance cao hơn.

Cần phân biệt:

- **Secret manager:** lưu credential và cung cấp phiên bản.
- **KMS:** quản lý key dùng mã hóa, giải mã hoặc ký.
- **HSM:** bảo vệ key material và thực hiện thao tác mật mã trong phần cứng.
- **CA / certificate manager:** phát hành, gia hạn và thu hồi certificate.

Rà soát key policy:

- Ai có thể tạo, disable, schedule deletion hoặc thay đổi key policy?
- Workload nào có thể encrypt/decrypt?
- Có thể dùng key từ account hoặc region khác không?
- Có điều kiện theo encryption context, resource hoặc principal không?
- Có separation of duties giữa key admin và secret consumer không?
- Audit event có được gửi tới log archive độc lập không?
- Key deletion có thời gian chờ và quy trình khôi phục không?

Không cấp quyền quản trị KMS chỉ vì workload cần đọc một secret. Dùng quyền decrypt hẹp theo key và context; không cho consumer sửa key policy hoặc xóa key.

## 9. Kiểm soát truy cập secret

Quyền đọc secret thường tương đương quyền sử dụng credential. Vì vậy, secret read là hành động nhạy cảm và cần được giới hạn như một quyền đặc biệt.

Thiết kế access policy cần trả lời:

- Principal nào cần secret?
- Workload hoặc pipeline nào thực sự dùng nó?
- Secret dùng cho môi trường và tenant nào?
- Có cần quyền đọc mọi version hay chỉ version hiện hành?
- Principal có cần quyền tạo, cập nhật, xóa hoặc đổi policy không?
- Có điều kiện theo account, region, network, workload identity hoặc context không?
- Session và credential truy cập secret có thời hạn bao lâu?
- Làm sao thu hồi quyền khi workload hoặc nhân sự kết thúc?

Nguyên tắc:

- Mỗi workload có identity riêng khi phù hợp.
- Chỉ cấp quyền đọc secret cụ thể.
- Tách quyền read, write, rotate, delete và administer.
- Không cấp quyền list toàn bộ secret nếu consumer chỉ cần một path.
- Không dùng wildcard resource hoặc principal rộng.
- Giới hạn cross-account access và external integration.
- Review quyền theo owner và consumer định kỳ.
- Dùng just-in-time access cho thao tác đọc thủ công nhạy cảm.

Quyền quản lý secret store và quyền sử dụng secret nên được tách biệt. Người có thể tạo hoặc cập nhật secret có thể thay đổi credential mà workload nhận; người có thể xóa secret hoặc key có thể gây gián đoạn lớn.

## 10. Phân phối secret cho workload

Workload nên lấy secret bằng identity đã xác thực và qua kênh bảo mật. Tránh nhúng secret vào source code, container image, startup script hoặc file cấu hình được phân phối rộng.

Mô hình thường dùng:

1. Workload khởi động bằng workload identity hoặc credential bootstrap có scope hẹp.
2. Workload xác thực với secret manager.
3. Secret manager kiểm tra principal, policy và điều kiện.
4. Workload nhận đúng secret/version cần thiết.
5. Secret được giữ trong memory hoặc file được bảo vệ trong thời gian tối thiểu.
6. Ứng dụng dùng secret để kết nối target service.
7. Workload refresh hoặc reload theo rotation policy.
8. Audit event ghi nhận truy cập mà không ghi plaintext.

Ví dụ pseudocode:

~~~python
# Minh họa luồng; API thực tế phụ thuộc cloud provider.
identity = get_workload_identity()
secret = secret_manager.read(
    name="prod/payments/database/credential",
    identity=identity
)
database.connect(password=secret.value)
~~~

Không hardcode giá trị secret hoặc ghi nó ra console. Nếu workload không thể lấy secret do store tạm thời không khả dụng, cần có hành vi fail-safe và chính sách cache rõ ràng; không tự động fallback sang credential cũ không được quản lý.

## 11. Environment variable, file mount và process memory

Các cách đưa secret vào process có ưu nhược điểm khác nhau. Không có phương thức nào tự động an toàn nếu quyền hệ điều hành, diagnostics và logging quá rộng.

| Phương thức | Lợi ích | Rủi ro cần kiểm soát |
|---|---|---|
| Environment variable | Dễ tích hợp với ứng dụng | Process dump, diagnostics, child process, debug output |
| File mount | Có thể giới hạn quyền filesystem | File permission, backup, container volume và bản sao |
| In-memory retrieval | Giảm lưu trữ bền vững | Memory dump, crash report, debug tooling |
| Sidecar / agent | Tách logic lấy secret khỏi ứng dụng | Agent privilege, local endpoint và file lifecycle |
| SDK retrieval | Lấy trực tiếp theo identity | Dependency, cache, retry và error handling |

Nếu dùng environment variable, không in toàn bộ environment trong log hoặc debug endpoint. Hạn chế quyền đọc process và child process. Nếu dùng file, đặt permission tối thiểu, thư mục riêng và cleanup. Nếu dùng sidecar, bảo vệ socket hoặc endpoint local để process khác không thể đọc secret.

Không giữ secret trong memory lâu hơn cần thiết nếu ứng dụng có thể reload an toàn. Tuy nhiên, xóa chuỗi trong runtime được quản lý có thể không bảo đảm mọi bản sao memory đã biến mất; cần xem khả năng thực tế của ngôn ngữ và runtime.

## 12. CI/CD và build pipeline

CI/CD thường có quyền đọc repository, artifact, registry và môi trường triển khai. Nếu pipeline log hoặc runner bị xâm nhập, secret có thể bị lộ hoặc bị dùng để thay đổi production.

Kiểm soát:

- Dùng OIDC/workload federation từ CI provider khi nền tảng hỗ trợ.
- Ràng buộc trust theo repository, organization, branch, tag, workflow và environment.
- Ưu tiên credential ngắn hạn thay cho static cloud key.
- Tách quyền build, publish artifact và deploy.
- Dùng protected environment và approval cho production.
- Mask secret trong log nhưng không xem masking là bảo vệ duy nhất.
- Không đưa secret vào build argument hoặc image layer.
- Không lưu secret trong artifact hoặc cache build.
- Giới hạn quyền runner và cô lập job.
- Hạn chế quyền fork hoặc pull request không tin cậy truy cập secret.
- Audit secret access và deployment identity.
- Thu hồi credential khi runner, repository hoặc integration bị compromise.

Không dùng một cloud key có quyền quản trị cho tất cả pipeline. Mỗi workflow cần quyền đúng repository, môi trường và nhiệm vụ.

## 13. Secret trong source code, IaC và container image

Secret có thể xuất hiện trong nhiều nơi ngoài file cấu hình ứng dụng:

- Git working tree, commit history, branch và fork.
- Terraform state, plan file và provider debug log.
- Cloud-init, user data và launch template.
- Dockerfile, build argument, image layer và build cache.
- Helm values, Kubernetes manifest và GitOps repository.
- CI artifact, test report và package.
- IDE workspace, local environment file và developer backup.

Nguyên tắc:

- Dùng reference tới secret manager thay cho plaintext.
- Bảo vệ IaC state bằng encryption, access policy và audit.
- Không đưa secret vào build argument; dùng secret mount hoặc cơ chế được thiết kế cho build khi thật sự cần.
- Không commit file secret; dùng ignore rule và secret scanning.
- Không coi việc xóa secret khỏi commit mới là thu hồi.
- Không ghi plan hoặc debug output chứa sensitive value vào nơi chia sẻ rộng.
- Quét cả history, artifact và image registry.
- Khi phát hiện secret thật, revoke/rotate trước rồi mới xử lý bản sao.

Nếu một secret đã xuất hiện trong Git, có thể tồn tại trong clone, fork, cache, CI log và backup. Xóa file khỏi branch hiện tại không làm credential cũ mất hiệu lực.

## 14. Rotation và versioning

Rotation là thay secret bằng credential mới và cập nhật consumer để dùng credential đó. Mục tiêu là giới hạn thời gian credential có thể bị lạm dụng và giảm tác động khi secret bị lộ.

Một quy trình rotation cần:

1. Xác định owner, consumer và target service.
2. Tạo credential mới với scope tương đương hoặc hẹp hơn.
3. Lưu phiên bản mới trong secret manager.
4. Cập nhật workload theo thứ tự đã định.
5. Xác minh mọi consumer hoạt động với credential mới.
6. Vô hiệu hóa credential cũ tại target service.
7. Kiểm tra cache, job và instance chưa cập nhật.
8. Ghi audit và trạng thái rotation.
9. Xóa hoặc disable version cũ theo retention policy.
10. Cập nhật inventory và lần rotation tiếp theo.

### 14.1. Overlap window

Một số target service cho phép hai credential hoạt động đồng thời trong thời gian chuyển đổi. Overlap giúp tránh downtime nhưng phải có giới hạn thời gian, theo dõi việc dùng credential cũ và lịch revoke rõ ràng.

Không để hai phiên bản cùng hoạt động vô thời hạn. Nếu target không hỗ trợ overlap, cần quy trình cutover, rollback và cửa sổ thay đổi phù hợp.

### 14.2. Versioning

Mỗi lần cập nhật secret cần có version ID, trạng thái, thời điểm và owner. Workload nên dùng version alias hoặc cơ chế current được quản lý, tránh pin vĩnh viễn vào version đã hết hạn. Với ứng dụng yêu cầu thay đổi có kiểm soát, có thể pin version nhưng phải có quy trình cập nhật và cảnh báo.

### 14.3. Rotation encryption key khác credential rotation

Xoay vòng KEK trong KMS có thể chỉ thay key bảo vệ DEK hoặc tạo version key mới. Nó không tự động đổi API key, DB password hay token tại target system. Cần xác định chính xác đối tượng đang được xoay.

## 15. Dynamic secrets và credential ngắn hạn

Dynamic secret là credential được tạo theo yêu cầu, có scope và thời hạn xác định, sau đó tự hết hạn hoặc bị thu hồi. Ví dụ, vault có thể tạo database user tạm thời hoặc cấp token với TTL ngắn.

Lợi ích:

- Không cần dùng chung một password lâu dài.
- Credential gắn với consumer hoặc nhiệm vụ.
- Giảm thời gian sử dụng khi bị lộ.
- Có thể thu hồi theo lease.
- Audit dễ liên kết secret với principal và thời điểm.

Điều kiện cần:

- Target service hỗ trợ tạo và thu hồi credential.
- Có quyền quản trị riêng để cấp credential.
- TTL phù hợp với thời gian job.
- Workload xử lý renew và expiry.
- Có cleanup khi job kết thúc hoặc thất bại.
- Có kiểm soát số credential đồng thời.
- Có fallback khi secret broker không khả dụng.
- Audit không ghi plaintext.

Credential ngắn hạn vẫn có thể bị đánh cắp và replay trong thời gian hiệu lực. Cần scope nhỏ, audience phù hợp, bảo vệ runtime và giám sát hành vi sử dụng.

## 16. Database secret và service credential

Database credential thường có quyền đọc hoặc thay đổi dữ liệu nhạy cảm. Không dùng chung một tài khoản quản trị database cho mọi ứng dụng.

Nguyên tắc:

- Tạo user riêng theo workload và môi trường.
- Giới hạn database, schema, table và action.
- Tách read-only, read-write, migration và administration.
- Dùng managed identity hoặc IAM database authentication khi hỗ trợ.
- Ưu tiên dynamic credential nếu target service hỗ trợ.
- Xoay password theo lịch hoặc sự kiện rủi ro.
- Không đưa connection string plaintext vào log.
- Giới hạn connection pool và cache credential.
- Thu hồi user hoặc password khi workload kết thúc.
- Kiểm tra backup, replica và job có còn sử dụng credential cũ không.

Tài khoản migration có thể cần quyền cao hơn ứng dụng runtime. Không dùng cùng một credential cho cả deployment pipeline và hoạt động request thường ngày.

## 17. Private key, signing secret và certificate

Private key có thể tạo chữ ký hoặc giải mã, vì vậy lộ key có thể gây giả mạo lâu dài hoặc ảnh hưởng dữ liệu đã mã hóa.

Kiểm soát:

- Ưu tiên KMS/HSM signing API để private key không rời vùng bảo vệ nếu use case hỗ trợ.
- Hạn chế principal có thể yêu cầu ký hoặc giải mã.
- Tách key theo môi trường, ứng dụng và mục đích.
- Không dùng chung signing key cho nhiều trust domain.
- Theo dõi key version, algorithm, expiry và consumer.
- Có quy trình rotate key và phân phối public key mới.
- Duy trì overlap giữa public key cũ/mới khi cần xác minh chữ ký trong thời gian chuyển tiếp.
- Thu hồi certificate hoặc key khi compromise.
- Bảo vệ backup và recovery.
- Không gửi private key vào log, ticket hoặc chat.

Certificate cần quản lý issuer, subject/SAN, chain, expiry, renewal, revocation và nơi cài đặt. Certificate public thường không phải secret; private key đi kèm mới là dữ liệu cần bảo vệ. Tuy nhiên, certificate metadata vẫn có thể tiết lộ hostname và topology.

## 18. Secret cho Kubernetes và container workload

Kubernetes Secret là cơ chế phân phối dữ liệu nhạy cảm tới Pod, nhưng đối tượng Secret không tự động bảo đảm dữ liệu được bảo vệ đầy đủ. Base64 là encoding, không phải encryption.

Rà soát:

- Encryption at rest cho datastore của cluster.
- RBAC giới hạn get/list/watch Secret.
- Tách namespace và service account theo workload.
- Không mount secret vào container không cần.
- Ưu tiên external secret store hoặc workload identity khi phù hợp.
- Hạn chế quyền đọc Secret của node và control plane.
- Tránh secret trong ConfigMap hoặc image.
- Dùng projected volume hoặc cơ chế refresh được hỗ trợ.
- Đặt file permission phù hợp.
- Kiểm tra backup etcd và snapshot.
- Theo dõi secret create, update, read và RBAC change.
- Xóa secret và workload binding khi ứng dụng kết thúc.

Nếu dùng CSI driver hoặc external secret operator, kiểm soát identity của controller, quyền sync, cache, file mount và trạng thái khi secret manager không khả dụng. Không giả định external store loại bỏ mọi bản sao trong cluster.

## 19. Cross-account, region và chia sẻ secret

Secret có thể được chia sẻ giữa account, project, subscription, region hoặc tổ chức. Mỗi liên kết làm tăng phạm vi principal có thể truy cập và số nơi cần revoke khi xảy ra sự cố.

Cần inventory:

- Account sở hữu secret.
- Account và principal consumer.
- Resource policy hoặc cross-account trust.
- KMS key và quyền decrypt.
- Region replica và replication role.
- Secret version được đồng bộ.
- Consumer ở môi trường nào.
- Owner hai phía và mục đích chia sẻ.
- Cách thu hồi và thời hạn.

Nguyên tắc:

- Chỉ chia sẻ cho account và principal cụ thể.
- Tách secret production và non-production.
- Không chia sẻ một credential giữa nhiều tenant nếu không có lý do.
- Giới hạn replication theo data residency và business continuity.
- Bảo vệ quyền xóa hoặc thay đổi replica.
- Kiểm tra policy ở cả secret store và KMS.
- Thu hồi trust khi integration kết thúc.
- Xác minh bản sao ở region khác sau rotation và deletion.

Private connectivity hoặc cùng organization không phải lý do đủ để cấp quyền đọc secret. Mỗi consumer vẫn cần identity và authorization riêng.

## 20. Cache, backup và khả năng sẵn sàng

Ứng dụng có thể cache secret để giảm độ trễ hoặc tiếp tục hoạt động khi secret manager tạm thời không khả dụng. Cache làm tăng số bản sao và có thể kéo dài thời gian sử dụng credential cũ.

Thiết kế cache cần xác định:

- TTL tối đa.
- Nơi lưu cache: memory, file, sidecar hay distributed cache.
- Ai có thể đọc cache.
- Cách invalidate khi rotation hoặc revocation.
- Hành vi khi secret manager unavailable.
- Secret nào được phép dùng offline.
- Cache có được mã hóa và loại khỏi backup không?
- Có log hoặc metric nào vô tình ghi value không?

Không cache vô thời hạn. Với secret nhạy cảm, ưu tiên cache trong memory và TTL ngắn nếu khả thi. Khi revocation xảy ra, có cơ chế invalidation hoặc restart workload phù hợp.

Backup secret store cần mã hóa, kiểm soát quyền và retention. Quy trình restore phải bảo đảm secret đã bị thu hồi không tự động trở thành credential hợp lệ trở lại tại target system.

## 21. Secret scanning và prevention

Secret scanning giúp phát hiện credential bị commit hoặc xuất hiện trong repository, file, artifact và pipeline. Nó là lớp phát hiện, không thay thế quy trình lưu trữ và thu hồi.

Nên quét:

- Pull request và commit mới.
- Repository history và branch.
- CI/CD log và artifact.
- Container image và package.
- IaC, Helm values và deployment manifest.
- Workspace hoặc file cấu hình theo policy.
- Public repository hoặc nơi chia sẻ được tổ chức kiểm soát.

Quy trình xử lý finding:

1. Xác định đây là secret thật, test value hay false positive.
2. Không hiển thị giá trị đầy đủ trong finding.
3. Xác định owner, provider và target system.
4. Nếu là credential thật, revoke hoặc rotate ngay theo mức rủi ro.
5. Xác định nơi đã sao chép secret.
6. Xử lý repository history và artifact theo quy trình.
7. Bổ sung prevention rule hoặc developer guidance.
8. Xác minh credential cũ không còn được chấp nhận.

Không đóng finding chỉ vì đã xóa chuỗi khỏi file. Credential cần được vô hiệu hóa ở nơi xác thực.

## 22. Logging, audit và phát hiện bất thường

Secret access là hành động nhạy cảm. Audit log cần ghi ai hoặc workload nào truy cập secret nào, lúc nào, từ đâu và kết quả ra sao, nhưng tuyệt đối không ghi plaintext secret.

Sự kiện cần theo dõi:

- Secret read, list, create, update, delete và version change.
- KMS decrypt, sign và key policy change.
- Thay đổi access policy hoặc cross-account trust.
- Secret được đọc từ principal, region hoặc workload bất thường.
- Tăng đột biến số lần read hoặc số lượng secret được truy cập.
- Secret bị đọc bởi workload không nằm trong inventory.
- Rotation thất bại hoặc version cũ tiếp tục được sử dụng.
- Secret manager audit log ngừng gửi.
- Replica hoặc backup được tạo ngoài dự kiến.
- Emergency access hoặc break-glass event.

Trường audit nên gồm:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm |
| Secret reference | ID hoặc path, không có value |
| Principal | User hoặc workload identity |
| Account / project | Phạm vi quản lý |
| Action | Read, write, rotate, delete, decrypt |
| Source context | Region, network hoặc workload |
| Result | Allow, deny, failure |
| Request ID | Tương quan sự kiện |
| Policy version | Policy hoặc configuration được áp dụng |

Cảnh báo cần gắn owner và playbook. Không tạo alert chứa secret value hoặc link cho phép người nhận đọc plaintext ngoài quyền của họ.

## 23. Xử lý secret bị lộ

Khi secret xuất hiện trong Git, log, chat, image, artifact, backup không được bảo vệ hoặc thiết bị bị xâm nhập, hãy coi nó có thể đã bị sao chép.

Các bước ứng phó:

1. Xác định loại secret, owner, target service, scope và thời hạn.
2. Xác định secret có quyền gì và consumer nào phụ thuộc.
3. Ưu tiên revoke hoặc disable credential tại target system.
4. Tạo credential mới và lưu vào secret manager.
5. Cập nhật consumer theo thứ tự an toàn.
6. Xác minh credential cũ bị từ chối.
7. Kiểm tra audit log để tìm lần sử dụng bất thường.
8. Tìm bản sao trong repository, CI log, image, cache, backup và support tool.
9. Xử lý bản sao theo retention và evidence policy.
10. Rotate key hoặc certificate liên quan nếu private key bị lộ.
11. Thu hồi session hoặc token được phát hành từ secret bị compromise nếu cần.
12. Cập nhật inventory, incident record và prevention control.

Nếu secret có thể đã được dùng để truy cập cloud control plane, cần kiểm tra thay đổi resource, IAM, network, logging và secret khác. Đừng chỉ thay một password rồi kết thúc sự cố nếu attacker có thể đã tạo persistence.

## 24. Kiểm thử secret management có phạm vi

Kiểm thử nên xác minh policy, lifecycle và đường phân phối bằng secret thử nghiệm. Không xuất plaintext production credential hoặc thử sử dụng credential bị nghi lộ.

### 24.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Inventory | Đối chiếu secret store, consumer và owner | Không có secret mồ côi |
| Access control | Principal không được phép yêu cầu secret test | Request bị từ chối |
| Least privilege | Workload thử đọc secret ngoài scope | Không truy cập được |
| Encryption | Xác minh encryption at rest và key policy | Chỉ principal được phép decrypt |
| Delivery | Workload lấy secret bằng identity | Không cần static key nhúng |
| Logging | Đọc log, trace và error output | Không có plaintext |
| Rotation | Xoay secret thử nghiệm | Consumer dùng version mới |
| Revocation | Vô hiệu hóa credential thử nghiệm | Target từ chối credential cũ |
| Cache | Invalidate sau rotation | Không dùng bản cũ quá policy |
| CI/CD | Pipeline không tin cậy yêu cầu secret | Không được cấp secret production |
| Backup | Restore test theo quy trình | Credential đã revoke không hoạt động lại |
| Cross-account | Principal ngoài allowlist đọc secret test | Bị từ chối |
| Scanner | Commit test marker hoặc fixture được phê duyệt | Finding không lộ giá trị |
| Alerting | Tạo event test read bất thường | Owner nhận cảnh báo đúng |

### 24.2. Phương pháp

- Dùng account, vault path và credential giả lập.
- Ưu tiên read-only policy review và simulator.
- Thử quyền deny bằng principal kiểm thử.
- Dùng secret không có quyền truy cập dữ liệu thật.
- Ghi request ID, policy version và kết quả.
- Xác minh target system từ chối credential cũ trong môi trường test.
- Kiểm tra log đã che value.
- Không đưa secret production vào test report.

### 24.3. Giới hạn an toàn

- Không đọc hoặc export plaintext production secret chỉ để chứng minh quyền.
- Không revoke credential thật trong kiểm thử thông thường.
- Không tạo public resource hoặc mở quyền production.
- Không đưa secret vào chat, ticket hoặc shell history.
- Không xóa backup hoặc version production.
- Dừng khi phát hiện credential hoặc dữ liệu ngoài phạm vi.

## 25. Sai lầm thường gặp

**Lưu secret trong source code.** Credential có thể tồn tại trong history, fork và clone. Dùng secret manager và rotate ngay khi lộ.

**Coi base64 là encryption.** Base64 chỉ mã hóa biểu diễn. Dùng encryption at rest và access control thực sự.

**Một secret dùng cho nhiều workload.** Một workload bị xâm nhập có thể ảnh hưởng nhiều dịch vụ. Tách secret theo consumer và môi trường.

**Cho mọi developer quyền đọc toàn bộ secret.** Quyền đọc tương đương khả năng sử dụng credential. Dùng access theo nhiệm vụ và JIT cho thao tác nhạy cảm.

**Chỉ mã hóa storage rồi bỏ qua runtime.** Ứng dụng được phép vẫn nhận plaintext. Giới hạn principal, process và đường quan sát.

**Đưa secret vào image hoặc build artifact.** Image có thể được sao chép và giữ lâu dài. Lấy secret lúc runtime qua identity.

**Tin log masking giải quyết mọi rò rỉ.** Masking có thể bỏ sót định dạng hoặc đường log khác. Không in secret ngay từ đầu.

**Xoay KMS key nhưng không đổi credential ở target.** Hai vòng đời khác nhau. Xác định đúng secret hoặc key đang cần rotate.

**Tạo version mới nhưng không revoke bản cũ.** Credential cũ có thể tiếp tục được dùng. Xác minh tại target service.

**Cache secret vô thời hạn.** Workload tiếp tục dùng credential cũ sau rotation. Đặt TTL và invalidation.

**Không quản lý bản sao backup.** Restore có thể đưa secret cũ trở lại. Kiểm tra revocation và trạng thái target sau restore.

**Dùng static key cho CI/CD.** Runner bị xâm nhập có thể để lại credential lâu dài. Ưu tiên federation và token ngắn hạn.

**Chỉ dựa vào secret scanner.** Scanner phát hiện sau khi secret đã xuất hiện. Kết hợp prevention, vault, rotation và audit.

## 26. Checklist rà soát cloud secret

- [ ] Đã kiểm kê secret manager, KMS, CI/CD, repository, image và consumer.
- [ ] Mỗi secret có owner, purpose, classification và target system.
- [ ] Secret được tách theo workload, tenant và environment.
- [ ] Plaintext không nằm trong source code, IaC state, image hoặc artifact.
- [ ] Secret store mã hóa at rest và bảo vệ transport.
- [ ] KMS/HSM key policy tách biệt với quyền sử dụng secret.
- [ ] Principal chỉ đọc secret cụ thể cần thiết.
- [ ] Read, write, rotate, delete và administer được phân quyền riêng.
- [ ] Workload dùng identity thay cho static cloud credential khi có thể.
- [ ] Secret delivery và cache có TTL, permission và cleanup.
- [ ] CI/CD trust được giới hạn theo repository, workflow và environment.
- [ ] Database credential tách theo service và privilege.
- [ ] Private key được bảo vệ và ký qua KMS/HSM khi phù hợp.
- [ ] Kubernetes Secret có encryption at rest và RBAC hẹp.
- [ ] Cross-account và cross-region sharing có owner và scope.
- [ ] Rotation có consumer inventory, overlap window và revoke bước cuối.
- [ ] Dynamic secret có TTL, renew và cleanup.
- [ ] Backup/replica không làm credential đã revoke hoạt động lại.
- [ ] Audit log ghi secret access nhưng không chứa plaintext.
- [ ] Secret scanning bao phủ repository, history, artifact và image.
- [ ] Có cảnh báo cho read bất thường, policy change và rotation failure.
- [ ] Có playbook xử lý secret leak và xác minh credential cũ bị từ chối.

## 27. Đầu ra cần có

Một hoạt động rà soát cloud secret nên tạo ra:

1. **Secret inventory:** loại, owner, consumer, store, target system, scope và trạng thái.
2. **Secret data-flow map:** nguồn phát hành, nơi lưu, cách phân phối, runtime use và điểm có bản sao.
3. **Classification policy:** mức nhạy cảm, TTL, rotation và yêu cầu bảo vệ theo loại secret.
4. **Vault architecture:** secret store, KMS/HSM, encryption model, availability và recovery.
5. **Access matrix:** principal, secret reference, action, resource scope và điều kiện.
6. **Delivery standard:** workload identity, SDK, file mount, cache và cleanup.
7. **CI/CD secret policy:** federation, protected environment, runner isolation và artifact handling.
8. **Rotation register:** version, lịch, consumer, overlap, revoke và xác minh.
9. **Dynamic credential design:** lease, TTL, renew, revoke và target integration.
10. **Key/certificate lifecycle:** issuer, key owner, expiry, renewal và compromise procedure.
11. **Audit and detection plan:** event coverage, anomaly rule, owner và response.
12. **Backup and replication policy:** bản sao, retention, access và restore test.
13. **Test evidence:** principal test, secret giả lập, policy version, request ID và kết quả.
14. **Incident playbook:** revoke, rotate, consumer update, log review và cleanup.
15. **Exception register:** legacy static secret, consumer chưa hỗ trợ rotation và deadline khắc phục.

Các đầu ra cần liên kết secret với principal, workload, target system, key, backup và owner. Khi thêm ứng dụng hoặc nhà cung cấp mới, nhóm có thể xác định secret nào được tạo, nơi lưu, ai được đọc, cách xoay vòng và cách thu hồi khi tích hợp kết thúc.

Cloud secret là credential có thể mở đường tới tài nguyên và dữ liệu. Khi secret có owner, được lưu trong vault phù hợp, chỉ workload cần thiết mới đọc được, không rò rỉ qua build hoặc log, được xoay vòng và thu hồi có kiểm chứng, tổ chức có thể giảm nguy cơ credential compromise và giới hạn phạm vi ảnh hưởng trên cloud.

