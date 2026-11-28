# Secret manager: quản lý vòng đời và quyền truy cập bí mật

Secret manager là dịch vụ hoặc hệ thống chuyên lưu trữ, cấp phát, kiểm soát và theo dõi các giá trị nhạy cảm mà ứng dụng hoặc người vận hành cần dùng. Secret có thể là mật khẩu database, API key, OAuth client secret, access token, refresh token, SSH private key, certificate private key, webhook signing secret, connection string hoặc credential của tài khoản dịch vụ. Thay vì nhúng các giá trị này vào source code, file cấu hình, container image hay pipeline log, workload lấy secret từ một kho được bảo vệ bằng danh tính và policy.

Secret manager là một tài sản có giá trị cao trong **admin và operations attack surface**. Nếu attacker có quyền đọc secret, họ có thể truy cập database, cloud API, mailbox, hệ thống CI/CD hoặc dịch vụ đối tác. Nếu attacker có quyền ghi secret hoặc tạo version mới, họ có thể thay credential mà ứng dụng sử dụng. Nếu attacker có quyền quản trị secret store, họ có thể sửa policy, thay đổi replication, tắt audit hoặc xóa dữ liệu khôi phục. Vì vậy, secret manager cần được bảo vệ như một control plane riêng, có danh tính, quyền, quy trình thay đổi và audit độc lập.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê secret theo owner, mục đích, consumer, scope, loại credential, nơi lưu, cách cấp phát, thời hạn, rotation, audit và khả năng thu hồi. Mục tiêu là biết secret nào tồn tại, workload nào cần dùng, principal nào có thể đọc hoặc sửa, secret đã được phân phối đến đâu và cách thay/thu hồi khi có sự cố. Secret manager giảm nguy cơ rò rỉ do lưu trữ tùy tiện, nhưng không tự bảo vệ được secret sau khi một workload đã nhận plaintext hoặc token.

## 1. Secret là gì và secret manager giải quyết vấn đề nào?

Secret là thông tin mà người hoặc hệ thống có thể dùng để chứng minh quyền truy cập, xác thực danh tính, ký dữ liệu hoặc giải mã tài nguyên. Một secret có thể tồn tại dưới nhiều dạng:

- **Password:** mật khẩu database, tài khoản dịch vụ hoặc tài khoản tích hợp.
- **API key:** credential cho email provider, payment gateway, SaaS hoặc API nội bộ.
- **OAuth client secret và refresh token:** credential dùng để lấy hoặc làm mới access token.
- **Access token:** token mang quyền truy cập đến API hoặc tài nguyên.
- **Private key:** khóa dùng để ký, xác thực SSH/TLS hoặc mã hóa.
- **Certificate material:** certificate chain và private key tương ứng.
- **Webhook secret:** khóa xác minh HMAC hoặc chữ ký event.
- **Connection string:** chuỗi có thể chứa hostname, username, password và database name.
- **Recovery code hoặc bootstrap credential:** thông tin dùng để khôi phục hoặc khởi tạo trust.

Secret manager cung cấp một điểm quản lý tập trung cho các giá trị này. Tùy sản phẩm, dịch vụ có thể hỗ trợ encryption at rest, IAM/RBAC, versioning, rotation, replication, audit log, secret lease, dynamic credential và API/SDK để workload truy cập.

### 1.1. Secret, configuration và encryption key khác nhau thế nào?

| Loại dữ liệu | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Configuration thông thường | Feature flag, log level, public endpoint, tên service | Configuration store hoặc config file có version control |
| Secret | Database password, API key, OAuth client secret | Secret manager, giới hạn quyền đọc và rotation |
| Encryption/signing key | KMS key, HSM key, certificate private key | KMS/HSM hoặc certificate/key management; có thể chỉ lưu reference trong secret manager |
| Public material | Public certificate, public key, CA bundle | Có thể phân phối rộng hơn nhưng vẫn cần kiểm soát integrity và version |

Không phải mọi giá trị có tên “key” đều là secret. Public key không cần bảo mật như private key, nhưng vẫn cần đảm bảo tính toàn vẹn. Encryption key có vòng đời và thao tác quản trị đặc biệt; không nên lưu private key hoặc master key như một chuỗi secret thông thường nếu có KMS/HSM phù hợp.

Một config file có thể chứa cả giá trị công khai và secret. Cần tách phần nhạy cảm để quyền truy cập và quy trình rotation không bị phụ thuộc vào toàn bộ file.

### 1.2. Secret manager không phải password manager cá nhân

Password manager dành cho cá nhân hoặc nhóm lưu thông tin đăng nhập có giao diện người dùng. Secret manager cho workload thường cung cấp API, identity integration, policy, audit và version lifecycle. Một tổ chức có thể cần cả hai loại, nhưng không nên dùng vault cá nhân làm kho credential production cho ứng dụng nếu không có khả năng kiểm soát tự động và audit phù hợp.

## 2. Secret manager nằm ở đâu trong kiến trúc?

Một luồng truy cập secret điển hình:

~~~mermaid
flowchart LR
    Admin["Security / platform admin"] --> Policy["Secret manager control plane"]
    Policy --> Store["Encrypted secret versions"]
    Workload["Application / job / CI runner"] --> Identity["Workload identity"]
    Identity --> Authz["Authentication + authorization"]
    Authz --> Store
    Store -->|Secret value or lease| Workload
    Store --> Audit["Access and admin audit"]
    Audit --> SIEM["Independent logging / SIEM"]
    Admin --> Rotation["Rotation workflow"]
    Rotation --> Store
    Rotation --> Consumer["Database / API / downstream service"]
~~~

Kiến trúc có hai loại hoạt động:

- **Control plane:** tạo secret, sửa metadata, gán quyền, cấu hình replication, rotation, version state và policy.
- **Data plane:** đọc secret value, tạo lease, renew/revoke credential hoặc thực hiện thao tác lấy dữ liệu nhạy cảm.

Một số sản phẩm hợp nhất hai mặt phẳng trong cùng API hoặc giao diện. Dù vậy, cần phân biệt principal nào có quyền quản trị secret store và principal nào chỉ có quyền đọc một secret cụ thể. Người có quyền sửa policy hoặc tạo version mới có thể ảnh hưởng tới nhiều consumer, ngay cả khi họ không đọc secret value trực tiếp.

### 2.1. Secret flow cần được vẽ đầy đủ

Một secret có thể đi qua nhiều điểm:

1. Quản trị viên hoặc automation tạo secret trong secret manager.
2. Secret manager mã hóa và lưu version.
3. Workload xác thực bằng workload identity, service principal, certificate hoặc bootstrap credential.
4. Workload gọi API để lấy secret.
5. Secret được đưa vào memory, environment variable, file, sidecar hoặc SDK cache.
6. Ứng dụng dùng secret để kết nối database/API.
7. Secret có thể xuất hiện trong crash dump, debug log, process listing, trace hoặc support bundle nếu xử lý sai.
8. Rotation workflow tạo credential mới và cập nhật consumer.
9. Credential cũ được revoke sau khi xác minh consumer đã chuyển đổi.

Ranh giới tin cậy không kết thúc ở secret manager. Khi plaintext rời kho, mọi tiến trình, node, operator và hệ thống quan sát có thể truy cập nó đều thuộc phạm vi cần bảo vệ.

## 3. Kiểm kê secret và consumer

Một secret không có owner hoặc consumer rõ ràng rất khó rotation và thu hồi. Inventory cần mô tả secret cùng mọi nơi sử dụng, không chỉ tên secret trong vault.

| Trường | Nội dung cần ghi |
|---|---|
| Secret ID | Định danh/reference trong secret manager |
| Secret type | Password, API key, token, private key, certificate hoặc webhook secret |
| Business purpose | Dịch vụ và nghiệp vụ cần secret |
| Owner | Business owner, technical owner và nhóm vận hành |
| Environment | Development, test, staging, production hoặc sandbox |
| Consumer | Workload, job, pipeline, service hoặc user được phép dùng |
| Identity | Principal dùng để đọc secret |
| Access scope | Secret/version cụ thể, operation và điều kiện truy cập |
| Source system | Nơi credential được phát hành, ví dụ database hoặc SaaS provider |
| Secret reference | Resource path/identifier, không lưu plaintext |
| Version state | Current, pending, disabled, revoked hoặc destroyed |
| Created/expiry | Thời điểm tạo, expiry và ngày review |
| Rotation | Cách xoay, cadence, trigger và người chịu trách nhiệm |
| Revocation | Cách vô hiệu hóa ở hệ thống nguồn và secret manager |
| Distribution | API, SDK, CSI, sidecar, file mount hoặc pipeline |
| Replication | Region/account/project/tenant đích và policy |
| Audit | Data access, admin change, alert và retention |
| Recovery | Backup/recovery owner, dependency và quy trình khôi phục |
| Evidence | Policy snapshot, access review, rotation test và ngày xác minh |

Không ghi giá trị secret, token, private key hoặc connection string có password vào inventory. Dùng secret resource ID, key ID, version ID, credential owner và link đến hệ thống quản lý chính thức.

### 3.1. Tìm secret ở đâu?

- Secret manager của cloud, Vault hoặc hệ thống quản lý credential nội bộ.
- CI/CD secret variables, deployment environment và runner configuration.
- Repository, commit history, pull request, issue và wiki.
- Container image, build artifact, Helm values và Kubernetes Secret.
- VM startup script, user data, cloud-init và environment file.
- Configuration management, backup, snapshot và state file của IaC.
- Monitoring, tracing, crash dump, debug output và support bundle.
- Mail/chat/ticket dùng để chia sẻ credential thủ công.
- Service account key, SSH authorized key, certificate và webhook integration.
- Local developer machine, shell history và credential cache.

Secret scanning giúp phát hiện một số mẫu credential, nhưng không chứng minh không còn secret bị lộ. Một secret có thể đã bị mã hóa, chia nhỏ, đổi tên hoặc nằm trong binary. Khi phát hiện secret trong repository, cần xử lý như credential có thể đã bị lộ: xác định nguồn, thu hồi/rotate và rà soát lịch sử truy cập.

## 4. Threat model cho secret manager

Secret manager là mục tiêu hấp dẫn vì một quyền đọc rộng có thể mở ra nhiều hệ thống downstream. Threat model cần xem cả việc đọc, sửa, phát hành, phân phối, xóa và che giấu dấu vết.

| Tài sản/đường truy cập | Mối đe dọa | Tác động |
|---|---|---|
| Admin identity | Phishing, token theft hoặc quyền quá rộng | Đọc secret, sửa policy, tạo version hoặc xóa kho |
| Workload identity | SSRF, runtime compromise hoặc token theft | Đọc secret ngoài nhu cầu của workload |
| CI/CD identity | Runner/repository bị chiếm | Lộ secret production hoặc sửa secret trong deployment |
| Secret value | Log, crash dump, env dump hoặc file permission sai | Credential bị sao chép và dùng lại |
| Rotation workflow | Consumer không được cập nhật hoặc credential cũ chưa revoke | Gián đoạn hoặc duy trì quyền truy cập của attacker |
| Secret manager API | Endpoint, token scope hoặc authorization sai | Truy cập trái phép hoặc lạm dụng API |
| Replication/backup | Destination policy yếu hoặc key không khả dụng | Lộ dữ liệu hoặc mất khả năng khôi phục |
| Audit pipeline | Log bị tắt, xóa hoặc ghi thiếu | Không phát hiện/không điều tra được truy cập |
| Bootstrap identity | Secret đầu tiên dùng để truy cập secret manager bị lộ | Vòng lặp compromise khó phá vỡ |
| Vendor/provider | Credential tích hợp hoặc quyền support quá rộng | Truy cập ngoài phạm vi tổ chức |

### 4.1. Các câu hỏi cốt lõi

- Ai có thể đọc secret value và ai có thể thay đổi policy?
- Workload xác thực với secret manager bằng danh tính nào?
- Workload có thể đọc secret của môi trường hoặc tenant khác không?
- Secret có bị xuất ra khỏi kho thành file, env var hoặc log không?
- Rotation có cập nhật cả hệ thống nguồn và consumer không?
- Credential cũ có bị thu hồi thật sự không?
- Audit có được lưu ở phạm vi quản trị độc lập không?
- Khi secret manager hoặc KMS gặp sự cố, dịch vụ phục hồi thế nào?

## 5. Identity và least privilege

Secret manager nên xác thực principal bằng identity của nền tảng hoặc cơ chế federation thay vì yêu cầu workload giữ một master password để đọc mọi secret. Quyền đọc cần gắn với workload và secret cụ thể.

### 5.1. Tách identity theo workload

Không dùng một service account chung cho tất cả ứng dụng. Nếu nhiều workload cùng đọc một identity hoặc credential, một workload bị xâm phạm có thể truy cập secret của workload khác và khó xác định nguồn truy cập.

Nên:

- Tạo workload identity riêng theo ứng dụng, chức năng hoặc ranh giới quyền.
- Tách identity production khỏi staging/development.
- Cấp quyền đọc đúng secret/version và đúng operation.
- Không cấp quyền list toàn bộ vault nếu workload chỉ cần một resource reference.
- Tách quyền đọc secret khỏi quyền tạo, sửa, rotate hoặc xóa secret.
- Dùng short-lived token/federation thay cho access key tĩnh khi có thể.
- Rà soát quyền impersonation và khả năng mint token.
- Thu hồi identity khi workload decommission.

### 5.2. Quyền quản trị và quyền sử dụng

Tách các vai trò:

- **Secret consumer:** chỉ đọc secret cần thiết.
- **Secret publisher:** tạo version mới theo quy trình được phép.
- **Secret administrator:** quản lý metadata, policy và lifecycle.
- **Security auditor:** đọc audit/policy và xác minh tuân thủ, không cần đọc value.
- **KMS administrator:** quản lý key policy và key lifecycle.
- **Break-glass operator:** xử lý sự cố theo quy trình có audit.

Một người hoặc service có thể cần nhiều vai trò trong một số trường hợp, nhưng quyền kết hợp phải được review. Đặc biệt, người có thể sửa access policy và xóa audit không nên đồng thời là người duy nhất kiểm soát bằng chứng truy cập.

### 5.3. Kiểm soát quyền list và metadata

Quyền list secret names hoặc đọc metadata có thể tiết lộ tên hệ thống, môi trường, tenant, database và tích hợp. Dù metadata không phải secret value, nó vẫn có thể hỗ trợ reconnaissance. Cấp quyền list chỉ khi consumer thực sự cần discovery; ứng dụng thường nên dùng resource reference cố định.

### 5.4. Just-in-time và break-glass

Quyền admin đọc secret production nên được cấp tạm thời khi có nhiệm vụ rõ ràng, approval và audit nếu nền tảng hỗ trợ. Break-glass identity cần credential bảo vệ riêng, MFA mạnh, owner, alert mỗi lần sử dụng và kiểm tra định kỳ. Không tạo một tài khoản master dùng hằng ngày để vượt qua policy.

## 6. Secret manager và KMS/HSM

Secret manager thường mã hóa dữ liệu lưu trữ và có thể tích hợp với Key Management Service (KMS) hoặc Hardware Security Module (HSM). Secret và encryption key có mục đích khác nhau:

- Secret manager quản lý giá trị credential và cách cấp phát.
- KMS quản lý key dùng để encrypt/decrypt hoặc ký dữ liệu theo policy.
- HSM cung cấp môi trường bảo vệ key material và thao tác mật mã trong một số kiến trúc.

### 6.1. Tách quyền secret và key

Một principal có thể có quyền đọc secret mà không có quyền quản trị key; một principal khác quản trị key nhưng không cần đọc secret. Tách quyền này giúp giảm blast radius và hỗ trợ separation of duties.

Kiểm tra:

- Secret manager dùng provider-managed hay customer-managed encryption key.
- Ai có quyền dùng key, thay đổi key policy, disable hoặc schedule destruction.
- KMS key có ở cùng region/account/project với secret không.
- Replication secret có yêu cầu key ở destination không.
- Key rotation có ảnh hưởng đến khả năng đọc version cũ không.
- Audit key usage có được gửi đến hệ thống độc lập không.

Không tắt hoặc xóa key chỉ vì secret manager báo lỗi. Một key bị disable có thể khiến toàn bộ secret phụ thuộc không đọc được. Cần có recovery plan và kiểm thử khả năng khôi phục.

### 6.2. Encryption at rest không giải quyết mọi rủi ro

Encryption at rest bảo vệ dữ liệu khi lưu trên storage, nhưng secret manager cần giải mã để trả value cho principal được phép. Nếu workload identity bị xâm phạm hoặc ứng dụng ghi plaintext vào log, encryption at rest không ngăn được rò rỉ đó.

### 6.3. Client-side encryption

Một số kiến trúc mã hóa secret trước khi gửi đến kho lưu trữ. Cách này có thể giảm quyền của storage provider nhưng làm phức tạp key distribution, rotation, recovery và khả năng tìm kiếm. Cần đánh giá ai giữ wrapping key và làm thế nào workload giải mã mà không tạo ra một secret bootstrap yếu hơn.

## 7. Versioning và vòng đời secret

Secret thường thay đổi theo thời gian. Versioning giúp tạo phiên bản mới mà không phải ghi đè ngay giá trị cũ, đồng thời hỗ trợ rollout và rollback có kiểm soát.

Các trạng thái thường gặp (tên gọi tùy sản phẩm):

- **Current/active:** phiên bản đang được consumer sử dụng.
- **Pending:** phiên bản mới đã tạo nhưng chưa được xác minh hoặc chuyển consumer.
- **Disabled:** phiên bản không còn được cấp phát mới nhưng có thể được giữ để rollback.
- **Revoked:** credential đã bị vô hiệu hóa tại hệ thống nguồn.
- **Destroyed:** dữ liệu/version đã bị xóa theo semantics của nhà cung cấp.

Không phải mọi secret manager đều có cùng state machine. Một số sản phẩm dùng version number, label/stage, lease hoặc rotation status. Inventory cần ghi trạng thái thực tế và hiểu hành vi của provider.

### 7.1. Quy trình tạo version mới

1. Xác định lý do thay đổi và consumer bị ảnh hưởng.
2. Tạo credential mới ở hệ thống nguồn nếu credential được phát hành bên ngoài.
3. Lưu version mới vào secret manager qua workflow có quyền giới hạn.
4. Kiểm tra consumer có thể đọc và xác thực bằng version mới.
5. Chuyển traffic/workload sang credential mới.
6. Theo dõi lỗi authentication, connection pool và provider response.
7. Thu hồi credential cũ ở hệ thống nguồn sau khi xác nhận không còn consumer.
8. Đánh dấu version cũ disabled/destroyed theo retention policy.
9. Ghi audit, ticket, owner và kết quả.

Chỉ tạo version mới trong secret manager không tự làm credential cũ mất hiệu lực. Nếu password database cũ vẫn được chấp nhận, attacker giữ bản cũ vẫn có thể đăng nhập. Rotation phải bao gồm hệ thống phát hành credential và consumer.

### 7.2. Rotation định kỳ và rotation theo sự kiện

Rotation có thể diễn ra theo lịch, trước expiry hoặc khi có trigger:

- Nhân sự/vendor rời tổ chức.
- Secret xuất hiện trong repository, log hoặc support ticket.
- Credential được dùng từ nguồn bất thường.
- Phát hiện malware hoặc compromise workload.
- Thay đổi quyền, ownership hoặc provider.
- Certificate sắp hết hạn.
- Chính sách compliance yêu cầu thời hạn tối đa.

Không có một chu kỳ rotation phù hợp cho mọi secret. Credential ngắn hạn có thể tự hết hạn; password database legacy có thể khó rotate vì nhiều consumer. Xác định cadence theo threat model, khả năng tự động hóa và tác động vận hành.

### 7.3. Overlap và zero-downtime rotation

Một số hệ thống cho phép hai credential cùng hợp lệ trong giai đoạn chuyển đổi. Khi đó:

1. Tạo credential mới.
2. Cập nhật secret manager và consumer.
3. Xác minh mọi instance/pod/job đã chuyển.
4. Theo dõi việc sử dụng credential cũ.
5. Revoke credential cũ sau thời gian overlap đã định.

Overlap cần có deadline. Nếu giữ credential cũ vô thời hạn để tránh gián đoạn, rotation chưa hoàn tất và credential bị lộ vẫn còn hiệu lực.

## 8. Dynamic secrets và lease

Dynamic secret là credential được tạo theo yêu cầu và có thời hạn, thường được phát hành bởi secret manager thông qua plugin hoặc integration với database, cloud provider hay hệ thống khác. Thay vì lưu một password dùng chung lâu dài, workload yêu cầu credential riêng và nhận lease có TTL.

Ví dụ:

- Secret manager tạo database user có quyền chỉ đọc một schema.
- Workload nhận username/password và lease 30 phút.
- Khi workload hoàn tất hoặc lease hết hạn, secret manager revoke user hoặc credential.

### 8.1. Lợi ích

- Credential có thời hạn ngắn.
- Mỗi workload hoặc phiên làm việc có thể dùng credential riêng.
- Dễ truy vết principal/lease tạo credential.
- Giảm chia sẻ password tĩnh giữa nhiều ứng dụng.
- Có thể revoke theo lease hoặc policy.

### 8.2. Rủi ro và giới hạn

- Backend secret manager cần quyền tạo/revoke user ở hệ thống nguồn.
- Nếu revoke không hoạt động, credential có thể còn hiệu lực sau TTL.
- Consumer có thể cache credential lâu hơn lease.
- Connection pool có thể giữ session đã xác thực bằng credential cũ.
- Hệ thống nguồn có giới hạn số user/credential hoặc API rate.
- Secret manager outage có thể ngăn workload lấy credential mới.
- TTL quá ngắn có thể gây churn và ảnh hưởng availability.

Dynamic secret không tự bảo đảm least privilege. Role được tạo ở database/cloud vẫn phải giới hạn theo nhu cầu workload. Cần kiểm tra lease renewal, revoke, orphan credential và khả năng khôi phục khi plugin gặp lỗi.

## 9. Secret distribution đến ứng dụng

Secret manager có thể cung cấp giá trị cho workload qua API/SDK, environment variable, file mount, CSI driver, sidecar agent hoặc platform integration. Mỗi cách có đặc điểm riêng.

| Cách phân phối | Ưu điểm | Rủi ro/cần kiểm soát |
|---|---|---|
| API/SDK trực tiếp | Workload chủ động lấy đúng secret và version | Token identity, cache, retry, logging và xử lý lỗi |
| Environment variable | Dễ tích hợp với ứng dụng cũ | Có thể lộ qua process inspection, dump, debug, child process hoặc crash diagnostics |
| File mount | Ứng dụng đọc file theo quyền filesystem | File permission, symlink, mount scope, backup và rotation/reload |
| CSI driver | Mount secret từ provider vào Pod qua volume | Driver/node identity, sync behavior, RBAC và rotation propagation |
| Sidecar/agent | Tách logic lấy secret khỏi ứng dụng | Sidecar trust, local endpoint, shared volume, token và dependency |
| CI/CD injection | Cấp secret trong bước build/deploy | Runner log, artifact, forked PR, cache và quyền pipeline |

Không có phương thức phân phối nào hoàn toàn an toàn nếu workload hoặc node đã bị chiếm quyền. Chọn cách phân phối dựa trên runtime, khả năng reload, quyền truy cập và yêu cầu rotation.

### 9.1. API/SDK trực tiếp

Workload xác thực bằng identity của nền tảng rồi gọi secret manager API. Đây thường là cách rõ ràng để giới hạn resource scope và tránh lưu một credential dài hạn trong workload.

Thực hành:

- Dùng endpoint TLS và SDK chính thức được cập nhật.
- Xác minh identity và policy trước khi đọc secret.
- Chỉ yêu cầu secret cần thiết, không tải toàn bộ vault.
- Không ghi response hoặc exception chứa secret vào log.
- Có cache với TTL phù hợp; không cache vô thời hạn.
- Xử lý throttling, timeout và retry có backoff.
- Có hành vi an toàn khi secret manager tạm thời không sẵn sàng.

### 9.2. Environment variable

Environment variable tiện cho ứng dụng, nhưng secret có thể được thừa hưởng bởi child process và xuất hiện trong một số công cụ debug, process inspection, crash dump hoặc diagnostic bundle. Rủi ro tùy hệ điều hành, quyền user và cách runtime quản lý process.

Nếu buộc dùng:

- Giới hạn quyền truy cập host/container và process inspection.
- Không dump environment trong log hoặc error report.
- Không truyền secret sang child process không cần thiết.
- Tách secret theo process/service.
- Tránh dùng env var cho secret cần rotation tức thời nếu ứng dụng không reload được.

### 9.3. File mount

Nếu dùng file:

- Mount read-only khi phù hợp.
- Đặt owner/group và permission tối thiểu.
- Tránh mount vào thư mục có thể được web server phục vụ public.
- Không đưa file secret vào image layer hoặc backup không bảo vệ.
- Dùng atomic update/reload strategy khi version thay đổi.
- Xác minh ứng dụng không ghi secret ra file tạm hoặc log.
- Giới hạn container khác có thể truy cập cùng volume.

### 9.4. Kubernetes Secret và external secret store

Kubernetes Secret object lưu dữ liệu dạng base64 trong manifest/API representation; base64 không phải encryption. Cần bật encryption at rest cho etcd theo cấu hình cluster, giới hạn RBAC, bảo vệ backup và hạn chế ai có thể list/watch Secret.

Có thể tích hợp external secret manager bằng CSI driver hoặc controller đồng bộ Secret. Khi đó cần kiểm tra:

- Node/workload identity nào được dùng để đọc secret.
- Pod service account có thể truy cập secret nào.
- Secret có bị copy thành Kubernetes Secret object hay chỉ mount trực tiếp.
- RBAC có cho phép đọc/list/watch Secret trong namespace rộng không.
- Driver/controller có quyền trên toàn cluster hay chỉ namespace cần thiết.
- File mount có tự cập nhật khi version đổi không.
- Ứng dụng có reload secret và connection pool không.
- Secret có xuất hiện trong Helm values, rendered manifest hoặc GitOps diff không.

External store không loại bỏ rủi ro nếu controller đồng bộ plaintext vào Kubernetes Secret với quyền truy cập rộng. Cần kiểm tra toàn bộ đường phân phối đến Pod.

## 10. Secret zero và bootstrap identity

Để đọc secret manager, workload cần một danh tính hoặc credential ban đầu. Đây là bài toán **secret zero**: làm sao cấp credential đầu tiên mà không phải nhúng một secret lâu dài khác vào code hoặc image?

Các lựa chọn:

- Managed identity/service account của cloud runtime.
- Workload identity federation từ Kubernetes hoặc CI provider.
- Instance identity/document được nền tảng ký và workload xác minh.
- TPM/HSM-backed identity hoặc certificate bootstrap trong môi trường phù hợp.
- Short-lived certificate được cấp bởi internal CA.
- Credential khởi tạo một lần, lưu trong hệ thống provision an toàn và thu hồi sau bootstrap.

### 10.1. Workload identity federation

Federation cho phép workload dùng identity từ một issuer được tin cậy để đổi lấy credential ngắn hạn ở secret manager/cloud. Không cần nhúng long-lived API key vào container.

Cần giới hạn:

- Issuer và signing key được tin cậy.
- Audience của token.
- Subject, namespace, service account, repository, branch hoặc environment.
- Token lifetime và thời gian chấp nhận.
- Ai có quyền sửa trust relationship.
- Quy trình rotate issuer key/certificate.

Một federation rule chấp nhận mọi subject từ issuer có thể cho nhiều workload ngoài dự kiến lấy credential. Trust condition cần cụ thể và được audit.

### 10.2. Bootstrap credential có vòng đời

Nếu không thể dùng managed identity/federation, credential bootstrap cần:

- Phạm vi chỉ đủ để đăng ký hoặc lấy một identity cụ thể.
- Thời hạn ngắn và có owner.
- Được cấp qua kênh provisioning được bảo vệ.
- Không xuất hiện trong image, repository hoặc log.
- Được thu hồi sau khi workload đã có identity bền vững.
- Có cảnh báo nếu credential bootstrap tiếp tục được sử dụng sau thời hạn.

Không giải quyết secret zero bằng cách tạo một master key dùng chung cho mọi workload; điều đó chỉ chuyển rủi ro từ một secret sang một secret có blast radius lớn hơn.

## 11. CI/CD và secret manager

Pipeline thường cần credential để publish artifact, deploy workload, migrate database hoặc gọi provider API. Pipeline có thể chạy trên runner do tổ chức quản lý hoặc runner bên ngoài, vì vậy secret distribution cần được giới hạn theo repository, branch, environment và job.

Kiểm soát:

- Dùng OIDC/workload federation thay cho static cloud key khi có thể.
- Tách credential theo repository, project và environment.
- Không cấp production secret cho pull request từ fork hoặc branch không tin cậy.
- Chỉ inject secret vào job cần sử dụng.
- Không bật shell tracing hoặc command echo có thể lộ argument/environment.
- Masking log chỉ là lớp giảm rủi ro, không phải bảo đảm tuyệt đối.
- Hạn chế quyền đọc secret trong runner và xóa workspace/cache sau job.
- Không đóng gói secret vào build artifact, container image hoặc test report.
- Review ai có quyền sửa workflow, pipeline variable và environment approval.
- Audit secret access theo pipeline run ID và commit.

### 11.1. Build-time và runtime secret

Secret cần khi build và secret cần khi ứng dụng chạy có vòng đời khác nhau. Không đưa runtime database password vào build image chỉ để tiện cấu hình. Image nên chứa code và cấu hình không nhạy cảm; runtime identity lấy secret khi triển khai hoặc khởi động.

Nếu build cần package registry token, chỉ cấp trong build step, dùng credential read-only và thu hồi/rotate theo chính sách. Không để token trong layer cache hoặc build log.

## 12. Secret trong source code, IaC và artifact

Secret có thể bị ghi vào repository, Terraform state, Helm values, deployment manifest, image layer, package, log hoặc backup. Xóa một dòng secret khỏi file mới không làm secret biến mất khỏi Git history hoặc artifact đã phát hành.

### 12.1. Ngăn secret đi vào repository

- Dùng secret manager reference thay vì plaintext trong config.
- Bật secret scanning ở local hook, pull request và repository server.
- Có policy chặn commit chứa credential đã nhận diện.
- Không đưa secret vào example config hoặc test fixture có thể bị nhầm với giá trị thật.
- Dùng fake/test credential cho tài liệu và automated test.
- Hạn chế quyền truy cập repository và artifact.

### 12.2. Nếu secret đã bị commit

1. Xác định loại secret, hệ thống nguồn, scope và thời điểm có thể đã bị lộ.
2. Thu hồi hoặc rotate credential tại hệ thống phát hành; không chỉ xóa dòng khỏi Git.
3. Kiểm tra audit log và hoạt động sử dụng trong khoảng thời gian liên quan.
4. Tìm bản sao trong branch, tag, fork, cache, build artifact và issue/PR.
5. Loại bỏ secret khỏi lịch sử theo quy trình repository nếu cần, nhưng vẫn coi credential cũ đã bị lộ.
6. Cập nhật secret manager và consumer.
7. Ghi nhận incident, owner và biện pháp ngăn tái diễn.

Việc rewrite Git history có thể ảnh hưởng người dùng khác và không thay thế rotation. Không tự ý xóa lịch sử hoặc force-push repository dùng chung nếu chưa theo quy trình quản trị.

### 12.3. IaC state và plan

Một số IaC tool có thể lưu giá trị nhạy cảm trong state hoặc plan file ngay cả khi biến được đánh dấu sensitive. Cần:

- Dùng remote state backend được bảo vệ bằng IAM, encryption, versioning và audit.
- Giới hạn ai có thể đọc state/plan.
- Tránh đưa plaintext secret vào resource attribute nếu provider hỗ trợ secret reference.
- Không đính kèm plan/state vào ticket hoặc chat công khai.
- Có retention và cleanup cho file tạm.
- Kiểm tra state backup và replication.

## 13. Dynamic configuration, cache và reload

Workload có thể đọc secret khi khởi động rồi giữ trong memory. Khi secret được rotate, ứng dụng cần biết lúc nào lấy version mới và cập nhật connection/client.

Các chiến lược:

- **Read on startup:** đơn giản nhưng secret cũ có thể tồn tại đến lần restart tiếp theo.
- **Periodic refresh:** workload đọc lại theo TTL, cân bằng giữa freshness và API load.
- **Watch/event notification:** provider báo version mới; consumer vẫn cần xác minh và xử lý event tin cậy.
- **Lease-based:** consumer renew lease hoặc nhận credential mới trước khi lease cũ hết hạn.
- **On-demand:** đọc khi cần, nhưng tăng latency và phụ thuộc availability của secret manager.

### 13.1. Cache an toàn

- Đặt TTL phù hợp với loại secret và khả năng revoke.
- Không cache lâu hơn thời hạn credential nếu không có lý do.
- Giới hạn memory/process access.
- Không dump cache trong diagnostics.
- Xóa cache khi logout, tenant change hoặc identity revocation nếu áp dụng.
- Có cách invalidate cache khi incident.
- Không dùng một cache key chung khiến secret giữa tenant bị trộn.

Cache TTL ngắn giúp cập nhật nhanh hơn nhưng tăng request và phụ thuộc dịch vụ. TTL dài giảm tải nhưng kéo dài thời gian credential cũ có thể còn được dùng. Chọn dựa trên yêu cầu availability, rotation và revocation.

### 13.2. Reload không gây gián đoạn

Khi secret đổi, ứng dụng có thể cần tạo connection pool mới, kiểm tra credential mới, chuyển traffic rồi đóng connection cũ. Với TLS certificate, có thể cần reload listener. Không ghi đè file hoặc biến trong khi process đọc dở; dùng atomic file replacement hoặc API reload an toàn.

## 14. Rotation orchestration và dependency

Rotation là thay đổi nhiều hệ thống, không chỉ cập nhật một value. Một secret database có thể được dùng bởi web service, background worker, analytics job, migration pipeline và disaster recovery tool. Nếu chỉ cập nhật một consumer, các consumer còn lại sẽ lỗi.

Trước rotation:

- Liệt kê tất cả consumer và owner.
- Xác định hệ thống nguồn phát hành credential.
- Kiểm tra có thể giữ hai credential đồng thời không.
- Xác định downtime/connection drain cần thiết.
- Kiểm tra backup, failover và disaster recovery.
- Chọn thời gian và phương án rollback.

Sau rotation:

- Xác minh consumer mới hoạt động.
- Kiểm tra authentication failure và connection pool.
- Xác nhận credential cũ không còn được sử dụng.
- Revoke credential cũ ở source system.
- Đóng version cũ hoặc đánh dấu disabled.
- Cập nhật inventory và rotation evidence.

Không rollback bằng cách kích hoạt lại credential đã bị nghi ngờ compromise nếu chưa đánh giá nguyên nhân. Có thể cần phát hành credential thứ ba thay vì quay lại credential cũ.

## 15. Audit và giám sát secret manager

Secret manager cần ghi nhận cả hoạt động đọc value và thay đổi control plane. Audit log giúp trả lời ai truy cập secret nào, qua identity nào, lúc nào và thao tác có thành công hay không.

### 15.1. Sự kiện cần ghi

- Tạo secret và metadata.
- Đọc secret value hoặc tạo lease.
- Tạo version mới, disable, enable, destroy hoặc schedule deletion.
- Thay đổi IAM/RBAC, policy, ACL hoặc access condition.
- Thay đổi replication, region hoặc KMS key reference.
- Cấu hình rotation schedule và rotation function.
- Tạo/thu hồi service identity, federation trust hoặc API credential.
- Secret access denied, throttling và anomalous request.
- Thay đổi audit configuration, sink, retention và export.
- Break-glass access và administrative override.

### 15.2. Bảo vệ audit

- Gửi audit đến account/project security riêng.
- Tách quyền đọc secret khỏi quyền sửa/xóa audit.
- Giới hạn quyền thay đổi log sink và retention.
- Bật immutability/retention lock khi phù hợp.
- Đồng bộ thời gian và lưu principal, secret ID, version ID, request ID và result.
- Không ghi secret value, token hoặc private key vào audit log.
- Theo dõi việc tắt audit hoặc thay đổi destination.

### 15.3. Tín hiệu bất thường

- Workload đọc secret ngoài danh sách consumer.
- Một identity đọc nhiều secret hoặc nhiều environment trong thời gian ngắn.
- Human admin đọc production secret ngoài change window.
- Tạo secret/version mới không có ticket hoặc owner.
- Quyền đọc/list được mở rộng hoặc policy bị nới lỏng.
- Secret bị export hàng loạt hoặc truy cập từ region/source bất thường.
- Credential cũ tiếp tục được sử dụng sau rotation.
- KMS key bị disable hoặc policy thay đổi.
- Audit log bị tắt, retention bị giảm hoặc sink bị chuyển.
- CI runner đọc secret production từ branch/repository không được phê duyệt.
- Secret access tăng đột biến sau khi workload bị khai thác.

Một workload mới có thể cần đọc secret khi deploy. Kết hợp pipeline run, identity, resource, time window và change record trước khi kết luận. Cần có alert theo mức độ nhạy cảm của secret và hành vi từng principal.

## 16. Replication, backup và recovery

Secret manager có thể hỗ trợ replication đa vùng hoặc backup/export. Điều này giúp availability nhưng cũng mở rộng phạm vi dữ liệu nhạy cảm và yêu cầu key/policy ở destination.

Kiểm soát:

- Chỉ replicate secret đến region/account/project được phê duyệt.
- Kiểm tra destination IAM và KMS key policy.
- Tách quyền quản lý replication khỏi quyền đọc secret.
- Ghi nhận data residency và yêu cầu compliance.
- Bảo vệ backup bằng encryption, access policy và retention.
- Kiểm tra backup có bao gồm version history và metadata cần thiết không.
- Thử restore trong môi trường kiểm soát.
- Đảm bảo restore không vô tình kích hoạt credential cũ đã bị revoke.

Backup của secret value không nên được coi là credential còn hợp lệ. Khi restore, phải đối chiếu trạng thái tại hệ thống nguồn và xác minh secret chưa bị thu hồi. Nếu password cũ đã bị rotate, khôi phục bản secret cũ có thể làm ứng dụng thất bại hoặc tái tạo một credential không còn được chấp nhận.

### 16.1. Recovery khi secret manager unavailable

Thiết kế availability cần xác định:

- Workload đang chạy có tiếp tục dùng credential đã cache hay không.
- Workload mới có được phép khởi động khi không lấy được secret không.
- Có replica/region khác và cách xác minh consistency.
- KMS hoặc identity provider có phụ thuộc chung không.
- Cách vận hành break-glass và ai phê duyệt.
- Cách khôi phục secret version mà không kích hoạt credential đã bị thu hồi.

Không nên fallback sang một plaintext file hoặc environment variable dùng chung chỉ vì secret manager tạm lỗi. Nếu cần emergency credential, phải có owner, scope, expiry và audit.

## 17. Các nền tảng secret management phổ biến

Tên gọi và tính năng cụ thể thay đổi theo provider, nhưng các nhóm giải pháp thường gặp:

| Nền tảng | Dịch vụ/công cụ | Điểm cần rà soát |
|---|---|---|
| AWS | AWS Secrets Manager, Systems Manager Parameter Store SecureString, IAM, KMS | Secret resource policy, rotation Lambda, resource policy, cross-account access, CloudTrail và replication |
| Google Cloud | Secret Manager, IAM, Cloud KMS, Workload Identity Federation | Secret version, IAM binding, replication policy, audit log, access level và service account |
| Microsoft Azure | Key Vault secrets, managed identity, Azure RBAC/access policy, Key Vault diagnostic logs | Vault scope, secret version, soft delete/purge protection, private endpoint, role assignment và diagnostic setting |
| HashiCorp Vault | KV, dynamic secrets, auth methods, policies, leases và audit devices | Auth method, token TTL, policy path, lease revoke, seal/unseal, HA, audit device và storage backend |
| Kubernetes ecosystem | External Secrets Operator, Secrets Store CSI Driver và native Secret | Controller/driver identity, namespace scope, sync behavior, etcd encryption, RBAC và node access |

Không mặc định một sản phẩm hỗ trợ mọi tính năng trong bảng. Ví dụ, dynamic database credential phụ thuộc plugin/provider; rotation có thể cần function hoặc workflow riêng; replication có thể có giới hạn theo region hoặc loại secret. Xác minh phiên bản, service tier và cấu hình đang dùng.

## 18. Quy trình review secret manager có kiểm soát

Một đợt review nên đi từ inventory và identity đến consumer, rotation và audit:

1. **Chốt phạm vi:** vault/secret store, account/project/tenant, environment, workload và provider được phép kiểm tra.
2. **Lập inventory:** secret ID, type, owner, purpose, consumer, source system, version, expiry và replication.
3. **Kiểm tra identity:** human, service account, managed identity, CI runner, federation và break-glass.
4. **Đánh giá effective access:** quyền đọc value, list metadata, tạo version, sửa policy, rotate và destroy.
5. **Kiểm tra encryption:** KMS/HSM, key policy, region, replication và recovery.
6. **Theo dõi distribution:** API/SDK, env, file, CSI, sidecar, pipeline, cache và diagnostics.
7. **Kiểm tra rotation:** source credential, consumer coverage, overlap, revoke và orphan credential.
8. **Kiểm tra dynamic secret:** lease TTL, renew, revoke, connection pool và orphan user.
9. **Kiểm tra CI/CD/IaC:** OIDC, secret scope, state file, log masking, artifact và forked PR.
10. **Kiểm tra audit:** read event, admin change, sink, retention, alert và redaction.
11. **Kiểm tra recovery:** replication, backup, restore, KMS dependency và break-glass.
12. **Mô hình hóa attack path:** identity → secret manager → secret → downstream system → data/control plane.
13. **Khắc phục và xác minh:** thu hẹp quyền, rotate credential thử nghiệm và xác nhận consumer dùng version mới.

Ưu tiên thao tác đọc policy, metadata và audit. Chỉ thực hiện rotation hoặc revoke trên secret thử nghiệm thuộc phạm vi được cho phép; không đọc/export plaintext production chỉ để chứng minh quyền truy cập. Không cố tình disable KMS key hoặc làm secret manager production unavailable.

## 19. Ví dụ: ứng dụng dùng database password trong production

Một ứng dụng web và worker cùng kết nối đến một database. Ban đầu, database password được lưu trong file cấu hình, copy vào container image và dùng chung giữa development, staging và production. Khi nhân sự cần debug, password được gửi qua chat. Không có lịch rotation và mọi workload dùng cùng một service account để đọc vault.

Review xác định:

- Secret xuất hiện trong image và có thể tồn tại trong registry/cache.
- Credential dùng chung giữa nhiều môi trường.
- Workload có quyền đọc nhiều secret ngoài nhu cầu.
- Rotation có thể làm gián đoạn cả web và worker vì không biết consumer nào dùng password.
- Việc chia sẻ qua chat tạo thêm bản sao không kiểm soát.

Thiết kế cải thiện:

1. Tạo secret riêng theo môi trường và workload, có owner.
2. Dùng workload identity riêng cho web service và worker.
3. Cấp quyền chỉ đọc secret database tương ứng; không cấp quyền list toàn vault.
4. Ứng dụng lấy secret qua SDK hoặc file mount được bảo vệ, không nhúng vào image.
5. Nếu database hỗ trợ, dùng dynamic credential hoặc hai credential overlap để rotation không gây gián đoạn.
6. Rotation workflow cập nhật secret manager, xác minh cả web/worker, drain connection cũ rồi revoke password cũ.
7. Bật audit read event và gửi log đến security project độc lập.
8. Chặn secret trong repository/CI log và quét image/artifact.
9. Đặt cache TTL và reload strategy phù hợp; không ghi plaintext khi debug.
10. Định kỳ review identity, version, consumer và credential không còn sử dụng.

Khi workload bị xâm phạm, attacker chỉ có thể yêu cầu secret nằm trong scope của identity đó. Credential của môi trường khác và quyền quản trị vault không tự động được cấp. Secret manager cũng cung cấp bằng chứng để xác định workload nào đã đọc version nào.

## 20. Baseline bảo mật cho secret manager

| Miền | Baseline khuyến nghị |
|---|---|
| Ownership | Mỗi secret có owner, purpose, consumer và review date |
| Identity | Workload identity riêng, short-lived credential và federation condition hẹp |
| Access | Least privilege theo secret/version/operation; tách read, write, admin và audit |
| Secret values | Không lưu trong source, image, log, ticket hoặc plaintext config |
| Encryption | At-rest encryption, TLS và KMS/HSM policy có separation of duties |
| Versioning | Version state rõ ràng, current version và rollback được kiểm soát |
| Rotation | Workflow cập nhật source system, consumer và revoke credential cũ |
| Dynamic secrets | Lease TTL, renew/revoke và orphan credential monitoring |
| Distribution | API/SDK hoặc mount an toàn; hạn chế env, file, cache và diagnostics |
| CI/CD | OIDC/federation, scope theo repo/branch/environment, không cấp secret cho fork không tin cậy |
| Kubernetes | etcd encryption, RBAC hẹp, node/driver identity và namespace scope |
| Audit | Read/admin event gửi đến nơi độc lập; không ghi plaintext |
| Replication | Destination, region, IAM và KMS được phê duyệt |
| Recovery | Backup/restore test và xác minh credential vẫn hợp lệ ở source |
| Incident response | Thu hồi, rotate, rà soát access và persistence |
| Lifecycle | Decommission consumer, revoke identity và destroy version theo retention |

Ngoại lệ cần owner, lý do, phạm vi, thời hạn và biện pháp bù trừ. Không dùng một master secret chung cho mọi ứng dụng hoặc môi trường.

## 21. Sai lầm thường gặp

- **Coi secret manager giải quyết toàn bộ rủi ro:** plaintext vẫn có thể lộ sau khi workload nhận secret.
- **Dùng một identity chung cho nhiều workload:** một compromise có thể mở quyền đọc nhiều secret.
- **Cấp quyền list/read toàn vault:** tăng khả năng reconnaissance và exfiltration.
- **Tách secret store nhưng không tách credential:** cùng một password vẫn được dùng ở mọi môi trường.
- **Chỉ tạo version mới mà không revoke credential cũ:** secret cũ vẫn có thể đăng nhập vào hệ thống nguồn.
- **Rotation không biết consumer:** một số workload tiếp tục dùng credential cũ hoặc bị gián đoạn.
- **Cache secret vô thời hạn:** revocation và rotation không có hiệu lực nhanh ở consumer.
- **Nhúng secret vào image hoặc build artifact:** secret tồn tại trong registry và cache lâu hơn vòng đời workload.
- **Tin masking log tuyệt đối:** shell tracing, exception hoặc custom logger có thể làm lộ value.
- **Dùng Kubernetes Secret mà không bảo vệ etcd/RBAC:** base64 không phải encryption.
- **Dùng env var mà không đánh giá process diagnostics:** secret có thể xuất hiện trong dump hoặc child process.
- **Dùng dynamic secret nhưng không theo dõi lease:** credential có thể còn tồn tại sau expiry.
- **Để người quản trị secret đồng thời xóa audit:** giảm khả năng phát hiện và điều tra.
- **Replicate secret đến region/account chưa được duyệt:** mở rộng data residency và access scope.
- **Fallback sang plaintext file khi vault outage:** tạo một đường secret distribution yếu hơn.
- **Không kiểm tra Git history và artifact sau secret leak:** xóa file mới nhưng credential cũ vẫn còn hiệu lực.

## 22. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Workload A đọc secret của workload B | Bị từ chối |
| Developer đọc production secret ngoài nhiệm vụ | Bị từ chối hoặc yêu cầu JIT/approval |
| Consumer chỉ cần một secret nhưng được quyền list toàn vault | Phát hiện và thu hẹp |
| Secret bị commit vào repository | Credential được rotate/revoke và history/artifact được rà soát |
| Pipeline từ fork request secret production | Không được cấp secret |
| Secret version mới được tạo | Consumer chuyển sang version mới và xác minh thành công |
| Credential cũ sau rotation | Bị revoke tại hệ thống nguồn |
| Dynamic lease hết hạn | Credential được revoke hoặc có cảnh báo khi revoke thất bại |
| Secret manager tạm unavailable | Workload xử lý theo availability policy, không fallback plaintext tùy tiện |
| KMS key policy bị thay đổi | Có audit/alert và separation of duties |
| Secret read từ region/identity lạ | Có cảnh báo theo baseline |
| Secret được mount vào Pod | Chỉ container/workload được phép truy cập |
| Kubernetes Secret được lưu trong etcd | Encryption at rest và RBAC được xác minh |
| Log/trace/crash dump | Không chứa secret value hoặc token |
| Replication destination | Có owner, region, IAM và KMS policy được phê duyệt |
| Backup restore | Không kích hoạt credential đã bị revoke |
| Break-glass access | Có MFA, alert, approval/evidence và post-review |
| Secret consumer decommission | Identity và credential không còn được sử dụng bị thu hồi |

Lưu secret ID giả, test identity, version ID, request ID, policy result và thời điểm. Không lưu secret value, token hoặc private key vào bằng chứng.

## 23. Tự kiểm tra

1. Secret manager giải quyết vấn đề nào và vì sao nó vẫn không bảo vệ plaintext sau khi workload nhận secret?
2. Secret, configuration và encryption key khác nhau như thế nào?
3. Vì sao cần tách secret consumer, publisher, administrator và auditor?
4. Workload identity federation giải quyết bài toán secret zero ra sao?
5. Vì sao tạo version mới trong secret manager chưa hoàn tất rotation?
6. Dynamic secret và lease có lợi ích và giới hạn nào?
7. Environment variable, file mount, CSI và API/SDK có các rủi ro phân phối nào?
8. Kubernetes Secret base64 khác encryption at rest như thế nào?
9. CI/CD cần kiểm soát secret theo repository, branch và environment ra sao?
10. Cache TTL và reload strategy ảnh hưởng thế nào đến rotation/revocation?
11. Audit log cần ghi sự kiện nào và vì sao cần nơi lưu độc lập?
12. Backup/replication secret cần xác minh điều gì trước khi restore?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê secret theo owner và consumer, thiết kế quyền truy cập tối thiểu, xử lý secret zero, triển khai rotation có kiểm chứng và theo dõi việc phân phối đến runtime/CI. Secret manager hiệu quả cần được quản lý như một tài sản vận hành đặc quyền, với audit độc lập, quy trình khôi phục và khả năng thu hồi credential xuyên suốt vòng đời.
