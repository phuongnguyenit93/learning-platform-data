# Default credential

Default credential là thông tin xác thực được nhà cung cấp, nhà phát triển hoặc hệ thống triển khai đặt sẵn để cho phép truy cập ban đầu vào thiết bị, ứng dụng, dịch vụ hoặc môi trường. Credential mặc định có thể là username/password, API key, token, private key, certificate, shared secret hoặc tài khoản service. Một số sản phẩm dùng credential chung cho mọi bản cài đặt; một số tạo credential ban đầu theo thiết bị; một số khác yêu cầu người vận hành tự thiết lập nhưng vẫn có tài khoản mẫu hoặc secret trong image.

Default credential tạo rủi ro khi giá trị mặc định được giữ nguyên sau khi triển khai, có thể đoán được, được chia sẻ giữa nhiều instance hoặc không được quản lý vòng đời. Attacker có thể thử credential công khai trong tài liệu, credential phổ biến của nhà sản xuất, thông tin được nhúng trong firmware/image hoặc secret bị lộ từ repository. Nếu tài khoản đó có quyền quản trị, việc truy cập có thể dẫn tới thay đổi cấu hình, đọc dữ liệu, cài mã độc, tạo tài khoản mới hoặc chiếm quyền thiết bị.

Không phải mọi credential được tạo lúc provisioning đều là credential mặc định yếu. Một secret ngẫu nhiên, duy nhất cho từng instance, được bảo vệ và buộc thay đổi theo quy trình đã kiểm soát có thể là bootstrap credential hợp lệ. Điểm quyết định là credential có được dự đoán hoặc tái sử dụng hay không, quyền của nó rộng đến đâu, thời gian tồn tại bao lâu và có thể bị thu hồi hay không.

Trong quản lý configuration attack surface, cần kiểm kê mọi tài khoản và secret ban đầu; xác định nguồn tạo, quyền, phạm vi và owner; loại bỏ shared/default value khỏi production; dùng provisioning identity có thời hạn; bắt buộc thay đổi hoặc vô hiệu hóa credential ban đầu; lưu secret trong vault; giám sát login và thay đổi credential; đồng thời kiểm thử việc credential mặc định còn hiệu lực trong môi trường được phép.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích default credential và phân biệt với bootstrap credential duy nhất.
- Nhận diện credential mặc định trong thiết bị, firmware, appliance, cloud image, container, database và ứng dụng.
- Phân loại tài khoản human, service, installer, vendor, support và emergency.
- Kiểm kê username, secret source, scope, privilege, owner và lifecycle.
- Thiết kế quy trình provisioning không để shared default secret tồn tại trong production.
- Tạo credential ngẫu nhiên, duy nhất và có thời hạn.
- Bảo vệ password, API key, token, certificate và private key.
- Loại bỏ, disable hoặc rotate tài khoản mặc định theo khả năng sản phẩm.
- Phát hiện credential hardcoded trong source, image, config và log.
- Giám sát login mặc định, password spraying và credential reuse.
- Xử lý sự cố khi phát hiện credential mặc định đang hoạt động.
- Kiểm thử credential inventory an toàn, không brute force hoặc truy cập ngoài scope.

## 1. Default credential trong attack surface

Credential là bằng chứng xác thực mà một principal dùng để chứng minh danh tính hoặc quyền truy cập. Default credential là credential được thiết lập sẵn trong quá trình phát triển, đóng gói hoặc cài đặt.

Ví dụ:

- Tài khoản admin với password in trên nhãn hoặc trong tài liệu.
- Username/password chung cho mọi thiết bị cùng model.
- Database account được tạo trong image với password cố định.
- API key được nhúng trong sample application.
- SSH private key hoặc certificate dùng chung trong image.
- Tài khoản setup hoặc installer không bị vô hiệu hóa sau cài đặt.
- Service account với secret được commit trong repository.
- Management console dùng password mặc định của nhà cung cấp.
- Tài khoản vendor support còn hiệu lực sau khi bàn giao.

### 1.1. Các dạng credential mặc định

| Dạng | Ví dụ | Rủi ro |
|---|---|---|
| Shared default password | Cùng username/password trên nhiều thiết bị | Một giá trị lộ có thể ảnh hưởng cả fleet |
| Predictable password | Tạo từ serial, MAC hoặc tên thiết bị | Có thể suy đoán từ metadata |
| Hardcoded secret | Key nằm trong source hoặc binary | Không thể bảo vệ bằng cách ẩn UI |
| Installer account | Tài khoản setup không bị disable | Còn đường truy cập sau deployment |
| Vendor support account | Tài khoản bảo trì dùng chung | Khó quy trách nhiệm và kiểm soát |
| Default API key | Key mẫu trong SDK/demo | Có thể bị lạm dụng nếu môi trường thật dùng lại |
| Bootstrap credential | Secret ban đầu cấp cho instance | Nguy hiểm nếu không rotate/expire |
| Factory reset credential | Giá trị được khôi phục sau reset | Thiết bị trở lại trạng thái dễ đoán |
| Certificate/private key reuse | Cùng key trên nhiều node | Compromise một node ảnh hưởng nhiều node |

### 1.2. Default credential khác bootstrap credential

Bootstrap credential là credential dùng để thiết lập danh tính hoặc cấu hình ban đầu. Nó có thể an toàn nếu:

- Được tạo ngẫu nhiên bằng nguồn entropy phù hợp.
- Duy nhất cho từng thiết bị hoặc instance.
- Chỉ có quyền tối thiểu và chỉ dùng trong bootstrap.
- Có thời hạn ngắn hoặc bị thu hồi sau khi enrollment.
- Được phân phối qua kênh bảo mật.
- Không xuất hiện trong image, source code hoặc log.
- Có audit về việc tạo, nhận, sử dụng và thu hồi.

Một password chung trong tài liệu nhà cung cấp không đáp ứng các điều kiện này. Một password ngẫu nhiên được ghi trên nhãn cũng cần được đánh giá về cách bảo quản, phân phối và thay đổi sau khi cài đặt.

### 1.3. Credential là một phần của cấu hình

Credential mặc định có thể nằm ở nhiều nơi:

- Application configuration.
- Firmware, BIOS/BMC và network appliance.
- Virtual machine image và cloud-init/user-data.
- Container image, Helm chart và Kubernetes manifest.
- Database initialization script.
- Terraform/Ansible/Chef/Puppet configuration.
- CI/CD variable, runner image và deployment script.
- Sample project, test fixture và documentation.
- Backup, snapshot, exported configuration và support bundle.

Chỉ kiểm tra trang đăng nhập không đủ. Cần theo dõi credential từ nơi được tạo tới nơi được lưu, triển khai, sử dụng và thu hồi.

## 2. Kịch bản rủi ro

### 2.1. Shared credential

Một thiết bị mạng được xuất xưởng với cùng username/password cho mọi thiết bị trong một dòng sản phẩm. Nếu tổ chức không đổi password, attacker chỉ cần biết giá trị từ tài liệu hoặc một thiết bị khác. Khi thiết bị quản trị được truy cập từ mạng rộng, phạm vi ảnh hưởng có thể gồm toàn bộ hệ thống.

### 2.2. Credential trong image

Một VM image hoặc container image được tạo với account quản trị và password cố định. Mọi instance triển khai từ image có cùng credential. Xóa password khỏi repository sau khi image được build không sửa được image đã phát hành.

### 2.3. Installer hoặc setup account còn tồn tại

Ứng dụng tạo account setup để hoàn tất cấu hình ban đầu. Nếu account không bị disable, rotate hoặc giới hạn sau setup, nó trở thành một đường truy cập lâu dài mà đội vận hành có thể quên.

### 2.4. Secret dự đoán được

Credential được tạo từ hostname, serial number, ngày cài đặt hoặc một chuỗi có cấu trúc. Kẻ tấn công có thể thu thập một phần metadata và suy ra giá trị. Không dùng thông tin nhận dạng công khai làm entropy cho secret.

### 2.5. Factory reset

Thiết bị bị reset về factory settings và khôi phục credential mặc định. Nếu quy trình bàn giao không yêu cầu enrollment lại hoặc thay secret, reset có thể mở lại tài khoản dùng chung.

### 2.6. Credential của vendor/support

Một tài khoản hỗ trợ được giữ lại để nhà cung cấp xử lý sự cố. Nếu tài khoản dùng chung, không có MFA, không có thời hạn và không ghi audit theo người sử dụng, tổ chức khó xác định ai đã truy cập và khi nào.

## 3. Inventory tài khoản và credential

Inventory là nền tảng để biết credential nào được tạo tự động, credential nào còn hoạt động và ai chịu trách nhiệm.

### 3.1. Trường inventory

| Nhóm | Trường |
|---|---|
| Identity | Principal ID, username/account name, principal type |
| Asset | Device, application, service, image, environment |
| Source | Vendor default, bootstrap, installer, generated, manual |
| Credential type | Password, API key, token, certificate, SSH key |
| Uniqueness | Shared, per-model, per-instance, per-user |
| Privilege | Role, permission, resource scope |
| Lifecycle | Created, activated, rotated, expiry, revoked |
| Owner | Technical owner, business owner, vendor owner |
| Storage | Vault reference, device secure storage, identity provider |
| Distribution | Enrollment channel, operator, provisioning workflow |
| Exposure | Public management, internal network, local console |
| Control | MFA, rotation, lockout, disable, audit |
| Evidence | Scan, configuration, attestation, test result |
| Exception | Risk owner, reason, compensating control, expiry |

Không lưu password, token hoặc private key dạng rõ trong inventory. Ghi secret reference, key ID hoặc certificate fingerprint phù hợp.

### 3.2. Nguồn phát hiện

Đối chiếu:

- Asset inventory và CMDB.
- Account list từ identity provider và directory.
- Device configuration và firmware manifest.
- VM image, container image và package inventory.
- IaC, deployment template và bootstrap script.
- Secret manager và key management inventory.
- Database users và service accounts.
- CI/CD variables và runner configuration.
- Vendor documentation và security advisory.
- Authentication log và management-plane telemetry.
- Backup, snapshot và exported configuration.

### 3.3. Phân loại mức ưu tiên

Ưu tiên cao khi credential:

- Có quyền admin hoặc quyền truy cập dữ liệu nhạy cảm.
- Dùng chung trên nhiều asset.
- Có thể truy cập từ Internet hoặc mạng rộng.
- Không có MFA hoặc không có giới hạn thử.
- Không có owner hoặc không biết ai đang dùng.
- Nằm trong image/source/log có thể tải xuống.
- Không thể rotate/revoke nhanh.
- Được dùng bởi nhiều môi trường hoặc nhiều tenant.

Credential có quyền thấp vẫn cần kiểm soát nếu nó có thể nâng quyền, đọc secret khác hoặc truy cập management plane.

## 4. Xác định nguồn credential mặc định

Một quy trình review cần tìm nơi credential được tạo và nơi nó được áp dụng.

### 4.1. Vendor default

Đọc tài liệu cài đặt và security guide của đúng model/version. Xác định:

- Credential factory default có tồn tại không.
- Có account nào được bật mặc định không.
- Có yêu cầu đổi password lần đầu không.
- Credential có chung giữa các thiết bị không.
- Có account support hoặc maintenance không.
- Reset/firmware update có khôi phục default không.
- Có cách disable account hoặc đổi username không.
- Vendor có cung cấp advisory về default account không.

Không dựa vào một tài liệu cũ nếu firmware hoặc model đã thay đổi.

### 4.2. Application default

Tìm account được tạo bởi migration, seed data, startup script, sample configuration hoặc first-run wizard. Kiểm tra cả production build và test profile. Một account được tạo cho test có thể bị đóng gói nhầm vào release.

### 4.3. Image và infrastructure default

Kiểm tra:

- VM image và cloud marketplace image.
- Container base image và application layer.
- Golden image và configuration management.
- Cloud-init, user-data, startup script.
- Kubernetes Secret, ConfigMap và Helm values.
- Database initialization script.
- IaC variable default và local override.
- SSH authorized_keys, certificate và bootstrap token.

Image cần được kiểm tra trước khi publish và sau khi build. Một image sạch ở source có thể nhận secret qua build argument hoặc layer history.

### 4.4. Sample và documentation

Credential trong README, tutorial, example app hoặc test fixture không được dùng lại trong production. Cần đánh dấu rõ placeholder và dùng secret manager hoặc environment injection theo quy trình phù hợp. Tránh sample có password trông như credential thật.

## 5. Loại bỏ credential mặc định

Mục tiêu là không để shared hoặc predictable default credential hoạt động trong production.

### 5.1. Đổi password lần đầu

Nếu sản phẩm hỗ trợ first-login password change:

- Bắt buộc thay đổi trước khi bật management access.
- Không cho skip bằng query parameter hoặc API khác.
- Không cho thay bằng password phổ biến hoặc yếu.
- Yêu cầu password policy phù hợp.
- Ghi trạng thái hoàn tất.
- Vô hiệu hóa credential cũ ngay sau khi thay.
- Không tiết lộ password mới qua log hoặc notification không an toàn.

Một màn hình yêu cầu đổi password không đủ nếu API, SSH, alternate port hoặc local management interface vẫn chấp nhận giá trị cũ.

### 5.2. Disable hoặc xóa account

Nếu account mặc định không cần thiết, disable hoặc xóa theo hướng dẫn vendor. Trước khi xóa, xác minh dependency, service, support workflow và recovery path. Không xóa account hệ thống bắt buộc mà không hiểu tác động; dùng account riêng, quyền tối thiểu và kiểm soát bù trừ nếu không thể disable.

### 5.3. Unique per-instance credential

Mỗi thiết bị/instance nên có credential duy nhất. Credential cần được tạo bằng cryptographically secure random generator hoặc cơ chế cấp phát identity phù hợp. Không dùng serial number, MAC address, timestamp hoặc hostname làm secret.

Nếu sản phẩm hỗ trợ secure enrollment, ưu tiên enrollment dựa trên certificate hoặc hardware-backed identity. Bootstrap secret cần giới hạn scope, thời hạn và số lần sử dụng.

### 5.4. Tắt tài khoản không sử dụng

Tài khoản installer, guest, demo, sample, vendor support hoặc maintenance cần được disable khi không cần. Nếu phải giữ, ghi owner, purpose, scope, authentication strength, expiry và alert khi được sử dụng.

## 6. Password policy và password storage

Default credential thường dẫn đến vấn đề password yếu hoặc tái sử dụng. Cần áp dụng password policy hiện đại và lưu password theo cơ chế an toàn.

### 6.1. Password selection

- Dùng password dài và khó đoán.
- Chặn password phổ biến, đã lộ hoặc theo mẫu mặc định.
- Không bắt buộc quy tắc ký tự phức tạp một cách máy móc nếu nó khiến người dùng chọn password dễ đoán.
- Cho phép password manager và paste.
- Không dùng password chung giữa người dùng hoặc thiết bị.
- Không dùng thông tin công khai như tên thiết bị hoặc ngày triển khai.
- Không yêu cầu người dùng ghi password vào tài liệu chia sẻ.

### 6.2. Password storage

Ứng dụng không nên lưu password dạng rõ hoặc mã hóa có thể giải mã khi không cần. Dùng password hashing chuyên dụng với salt riêng, tham số cost phù hợp và cơ chế nâng cấp hash theo thời gian. Có thể dùng Argon2id, scrypt, bcrypt hoặc lựa chọn được nền tảng hỗ trợ và cấu hình đúng.

Không dùng SHA-256 đơn thuần làm password hash. Không hardcode salt chung cho mọi account. Bảo vệ pepper nếu hệ thống sử dụng pepper và quản lý nó trong secret/key manager.

### 6.3. Password reset

- Token reset có entropy cao và dùng một lần.
- Token có expiry ngắn và được lưu an toàn.
- Không tiết lộ account tồn tại qua response.
- Revoke session hoặc refresh token theo policy sau reset.
- Gửi thông báo bảo mật phù hợp.
- Audit reset request và completion.
- Không dùng default password làm password reset tạm thời cho nhiều user.
- Nếu cần mật khẩu tạm, tạo duy nhất, thời hạn ngắn và buộc đổi trước khi truy cập chức năng nhạy cảm.

## 7. API key, token và service credential

Default credential không chỉ là password. API key, bearer token và service secret cũng có thể được đóng gói sẵn.

### 7.1. API key

- Không nhúng secret key vào mobile app hoặc browser bundle.
- Nếu client cần public identifier, giới hạn domain/app, API scope, quota và abuse protection.
- Cấp key riêng cho từng app, environment và integration.
- Không dùng một key chung cho nhiều customer hoặc tenant.
- Có thể revoke/rotate mà không cần phát hành lại toàn bộ hệ thống.
- Không ghi key vào URL, log hoặc analytics.
- Ghi owner và purpose cho mỗi key.

### 7.2. Service token

- Dùng workload identity hoặc federation khi có thể.
- Token ngắn hạn, audience và scope cụ thể.
- Tách dev/staging/production.
- Không dùng admin token người thật trong automation.
- Không lưu token dài hạn trong image hoặc repository.
- Xác minh token issuer, signature, expiry và audience.
- Theo dõi token issue, use và revoke.

### 7.3. SSH key và certificate

Không đóng gói private key chung trong golden image hoặc firmware. Tạo key riêng theo instance hoặc cấp certificate từ CA được quản lý. Có quy trình rotate, revoke, expiry và inventory. SSH authorized_keys cần gắn owner và xóa khi nhân sự hoặc workload không còn cần truy cập.

## 8. Credential trong firmware, appliance và IoT

Thiết bị mạng, camera, router, firewall, NAS, BMC, printer và IoT thường có nhiều giao diện quản trị khác nhau.

Rà soát:

- Web admin interface.
- SSH, Telnet hoặc console.
- SNMP community và management protocol.
- API/CLI và remote support.
- Debug port và maintenance mode.
- Local service account.
- Recovery/reset mechanism.
- Firmware update account và certificate.
- Cloud management identity.
- Default Wi-Fi hoặc provisioning secret.

### 8.1. Firmware và secret hardcoded

Firmware có thể chứa username/password, API key, certificate hoặc private key dùng chung. Khi credential nằm trong firmware, thay đổi password trên một thiết bị không xóa được bản sao trong firmware image hoặc thiết bị khác.

Cần kiểm tra firmware theo quy trình vendor và policy; ưu tiên thiết kế unique device identity, hardware-backed key storage và secure enrollment. Không phát hành image có private key chung.

### 8.2. Management protocol

Tắt Telnet, insecure management interface hoặc service không cần. Dùng giao thức mã hóa và identity riêng. Thay SNMP community mặc định bằng credential riêng hoặc SNMPv3 phù hợp. Giới hạn management plane trong network segment riêng và xác thực từng principal.

### 8.3. Factory reset và RMA

Xác định reset có khôi phục password mặc định hay không. Quy trình RMA/repair cần xóa dữ liệu và credential của chủ sở hữu cũ, sau đó enrollment lại. Không để thiết bị trả về kho với secret của khách hàng hoặc shared vendor password.

## 9. Credential trong VM, container và cloud image

Image là nguồn nhân bản cấu hình. Một secret trong image có thể lan ra mọi instance được tạo từ image đó.

### 9.1. Golden image

- Không chứa human account password hoặc shared SSH private key.
- Không chứa API key production.
- Không lưu secret trong shell history hoặc image layer.
- Xóa cloud-init state và temporary bootstrap file sau provisioning.
- Kiểm tra user account, sudoers, SSH config và service account.
- Quét filesystem và image metadata trước khi publish.
- Ghi image digest và build provenance.
- Dùng identity riêng khi instance khởi động.

### 9.2. Container image

- Không dùng ENV hoặc ARG để nhúng secret vào image layer.
- Không copy credential vào build context.
- Dùng runtime secret injection hoặc workload identity.
- Kiểm tra image history, layer và config.
- Không để default admin password trong entrypoint script.
- Tạo user runtime không đặc quyền.
- Tách secret theo deployment và environment.
- Rebuild image sau khi secret bị lộ; rotate secret cũ.

### 9.3. Cloud-init và user-data

User-data có thể lưu script bootstrap và secret. Xác định ai có thể đọc metadata/user-data, log và console output. Truyền secret qua kênh bảo mật, dùng token ngắn hạn, hạn chế quyền metadata và xóa bootstrap artifact sau khi hoàn tất. Không giả định user-data là nơi lưu password an toàn.

### 9.4. Kubernetes

Không đặt default credential trong ConfigMap hoặc manifest công khai. Dùng Secret với encryption at rest, RBAC hạn chế và secret manager integration phù hợp. Dùng service account riêng theo workload, tắt automount token nếu không cần và không cấp quyền cluster-admin mặc định.

## 10. Secrets management và provisioning

Secrets manager cung cấp nơi quản lý secret, access policy, version, rotation và audit. Nó không tự bảo vệ nếu mọi workload đều có quyền đọc toàn bộ secret.

### 10.1. Provisioning flow

~~~mermaid
flowchart LR
    A[Approved asset or workload] --> B[Enrollment identity]
    B --> C[Provisioning service]
    C --> D[Generate unique credential]
    D --> E[Store in secret manager or secure device store]
    E --> F[Deliver short-lived bootstrap proof]
    F --> G[Workload enrolls]
    G --> H[Issue scoped operational identity]
    H --> I[Revoke bootstrap credential]
    J[Audit and monitoring] <-->|Events| C
    J <-->|Events| H
    J <-->|Events| I
~~~

Quy trình nên đảm bảo bootstrap credential chỉ dùng để đăng ký và bị thu hồi sau khi workload có identity vận hành riêng.

### 10.2. Secret manager controls

- Authentication theo workload/user identity.
- Access policy theo secret path, purpose và environment.
- Secret ngắn hạn nếu hệ thống hỗ trợ.
- Audit read/write/rotate/revoke.
- Rotation có kiểm tra compatibility.
- Backup và recovery được bảo vệ.
- Break-glass access riêng, có phê duyệt.
- Alert khi secret được đọc từ principal hoặc location bất thường.

### 10.3. Rotation strategy

Rotation cần có kế hoạch tránh outage:

1. Tạo version mới.
2. Cấp cho consumer theo thứ tự.
3. Xác minh consumer đã chuyển sang version mới.
4. Theo dõi lỗi xác thực và usage cũ.
5. Thu hồi version cũ.
6. Xác minh không còn consumer sử dụng credential cũ.
7. Cập nhật inventory và evidence.

Không chỉ thay giá trị trong vault rồi giả định mọi service đã reload. Một số service giữ secret trong memory hoặc cache.

## 11. Configuration as Code và CI/CD

Default credential có thể xuất hiện trong IaC, pipeline và build script.

Rà soát:

- Terraform variables và tfvars.
- Ansible inventory/group vars.
- Helm values và Kubernetes manifests.
- Dockerfile, compose file và entrypoint.
- Cloud-init và provisioning scripts.
- CI/CD variables và environment files.
- Test fixtures và sample config.
- Database seed/migration.
- Git history và release artifact.
- Build cache và generated package.

### 11.1. Policy gate

CI có thể chặn:

- Password phổ biến hoặc known default trong config.
- Secret literal trong source hoặc manifest.
- Shared SSH key/private key.
- API key mẫu bị dùng trong production.
- Account admin không có owner.
- Secret nằm trong image layer.
- Service account có quyền rộng bất thường.
- Bootstrap credential không có expiry/revocation.
- Public management endpoint dùng credential mặc định.

Secret scanner có thể tạo false positive và không phát hiện mọi dạng credential. Kết hợp policy, review, inventory và runtime evidence.

### 11.2. IaC secret handling

Không đặt password trực tiếp trong Terraform state hoặc output nếu không có bảo vệ phù hợp. State file có thể chứa giá trị nhạy cảm. Dùng secret reference, remote state được bảo vệ, encryption, access control và audit. Không in secret ra pipeline log.

### 11.3. Image build

Build pipeline không nên nhận production secret chỉ để tạo image. Tách build identity khỏi runtime identity. Nếu cần artifact signing, chỉ signing job được bảo vệ mới có quyền dùng signing key.

## 12. Detection và monitoring

Cần phát hiện credential mặc định còn hoạt động, credential được dùng bất thường và thay đổi credential không được phê duyệt.

### 12.1. Authentication signals

- Login thành công với known default username.
- Login từ IP, ASN, device hoặc region bất thường.
- Nhiều thiết bị dùng cùng credential.
- Login vào tài khoản installer hoặc vendor support.
- Login sau khi account đã được đánh dấu disable.
- Nhiều lần thử credential phổ biến.
- Đăng nhập từ network segment không được phép.
- Service account dùng ngoài thời gian hoặc workload baseline.
- Credential cũ vẫn được sử dụng sau rotation.

Không lưu password thử hoặc raw secret trong log. Ghi principal, asset, auth method, source metadata, result và correlation ID.

### 12.2. Configuration drift

Theo dõi:

- Account được bật lại.
- Password rotation bị bỏ qua.
- Secret mới được tạo ngoài workflow.
- Image mới có user/secret khác baseline.
- SSH key hoặc certificate thay đổi.
- Admin port được mở.
- Default configuration được khôi phục sau firmware update.
- Factory reset hoặc RMA event.
- Secret manager policy mở rộng.

### 12.3. Metrics

| Chỉ số | Mục đích |
|---|---|
| Assets with default accounts | Đo phạm vi còn credential mặc định |
| Shared credentials in production | Phát hiện reuse |
| Bootstrap credentials past expiry | Phát hiện credential chưa thu hồi |
| Accounts without owner | Tìm identity không quản lý |
| Secrets without rotation policy | Tìm secret lifecycle gap |
| Successful default-account logins | Phát hiện truy cập thực tế |
| Images containing credentials | Đánh giá rủi ro image |
| Privileged accounts without MFA | Theo dõi authentication weakness |
| Rotation completion rate | Đo hiệu quả remediation |
| Revoked credentials still used | Phát hiện consumer chưa chuyển đổi |

## 13. Kiểm thử default credential an toàn

Kiểm thử phải dùng asset, environment và account được phê duyệt. Không thử credential mặc định trên thiết bị, dịch vụ hoặc mạng không thuộc quyền kiểm tra.

### 13.1. Inventory review

- Đối chiếu vendor documentation với model và version thực tế.
- Xác định account factory, setup, installer, support và maintenance.
- Kiểm tra image, manifest, IaC và provisioning script.
- Xác minh secret có unique per-instance hay dùng chung.
- Kiểm tra owner, scope, expiry và rotation.
- Xác minh bootstrap credential bị revoke sau enrollment.

### 13.2. Configuration verification

Ưu tiên đọc cấu hình qua giao diện quản trị hoặc API inventory được cấp quyền. Xác minh:

- Default account đã disable hoặc đổi credential.
- Không có shared password trong production.
- Không có key chung trong firmware/image.
- Management interface chỉ reachable từ network được phê duyệt.
- Password change được áp dụng cho mọi interface.
- Factory reset/recovery có quy trình enrollment an toàn.
- Service account có quyền tối thiểu.

### 13.3. Authentication test

Nếu test đăng nhập được phê duyệt, dùng một test asset cô lập và một danh sách credential test do owner cung cấp. Thực hiện số request giới hạn, không brute force, không password spray trên user thật và không thử trên public system. Xác minh credential factory/sample đã bị từ chối sau khi onboarding hoàn tất.

### 13.4. Image and repository scan

- Scan source, image layer, manifest và build artifact.
- Kiểm tra git history theo quy trình secret scanning.
- Xác minh không có private key chung.
- Kiểm tra output log và build cache.
- Xác minh secret injection runtime.
- Rebuild test image từ pipeline sạch và so sánh kết quả.

### 13.5. Rotation test

Dùng test secret để xác minh:

- Version mới được cấp.
- Consumer chuyển đổi thành công.
- Credential cũ bị từ chối sau revoke.
- Audit ghi nhận rotation và actor.
- Rollback không khôi phục secret đã compromise.
- Không còn consumer đọc secret cũ.

### 13.6. Điều kiện dừng

Dừng kiểm thử nếu gặp thiết bị hoặc account ngoài scope, phát hiện credential có vẻ thuộc người dùng thật, có nguy cơ lockout, gián đoạn service hoặc thay đổi production. Không thử danh sách password phổ biến trên nhiều tài khoản. Ghi asset ID, test principal, credential reference đã redacted, thời điểm và kết quả; không ghi secret. Báo đầu mối theo Rules of Engagement.

## 14. Ứng phó khi phát hiện default credential còn hoạt động

Nếu credential mặc định vẫn hoạt động trên production, cần xác định phạm vi và loại bỏ an toàn.

### 14.1. Containment

1. Xác định asset, account, credential type và privilege.
2. Giới hạn management network hoặc tạm chặn entry point nếu phù hợp.
3. Disable account hoặc đổi credential theo change/incident process.
4. Thu hồi session, token, API key, certificate hoặc SSH key liên quan.
5. Bảo toàn authentication log, configuration history và network evidence.
6. Kiểm tra credential có được dùng trên asset khác không.
7. Không xóa log hoặc image trước khi thu thập evidence.

### 14.2. Scope analysis

- Xác định credential có dùng chung không.
- Tìm asset và environment sử dụng cùng secret.
- Xác định thời điểm credential có thể truy cập.
- Tìm login thành công và admin action liên quan.
- Kiểm tra account mới, key mới, persistence hoặc config drift.
- Xác định dữ liệu, tenant và service bị ảnh hưởng.
- Kiểm tra source/image/backup có chứa credential không.

### 14.3. Recovery

- Tạo credential duy nhất và scope tối thiểu.
- Rotate tất cả instance dùng chung credential.
- Rebuild image nếu secret nằm trong image.
- Cập nhật provisioning và IaC.
- Revoke credential cũ ở mọi interface.
- Xác minh service account và consumer đã chuyển đổi.
- Tăng monitoring trong thời gian theo dõi.
- Cập nhật inventory và remediation record.

Nếu credential được nhúng trong firmware, chỉ đổi password runtime có thể chưa đủ. Cần đánh giá khả năng thay firmware, cấp device identity mới hoặc thay thế thiết bị theo hướng dẫn vendor.

## 15. Ví dụ: provisioning thiết bị mới

Một thiết bị quản trị mạng được triển khai trong môi trường production. Nhà sản xuất cung cấp tài khoản setup để enrollment ban đầu.

Quy trình mục tiêu:

1. Thiết bị được ghi nhận vào asset inventory với serial, model, firmware và owner.
2. Thiết bị chỉ kết nối tới provisioning network được kiểm soát.
3. Enrollment service xác minh identity thiết bị bằng certificate hoặc proof duy nhất.
4. Credential bootstrap duy nhất được cấp qua kênh bảo mật và có thời hạn.
5. Operator hoàn tất setup, thay hoặc disable account factory.
6. Thiết bị nhận certificate/service identity dùng cho quản trị thường ngày.
7. Bootstrap credential bị revoke.
8. Management interface chỉ cho phép từ management network và identity được phép.
9. Audit ghi asset, principal, enrollment, credential rotation và kết quả.
10. Health check xác minh default account không còn hoạt động.

Ví dụ inventory:

~~~yaml
device_credential:
  asset_id: network-appliance-042
  owner: network-operations
  vendor_default:
    account_present: true
    production_enabled: false
    disabled_after_enrollment: true
  bootstrap:
    type: one_time_credential
    unique_per_asset: true
    expiry: short_lived
    secret_reference: vault/device-042/bootstrap
    revoked_after_enrollment: true
  operational_identity:
    type: device_certificate
    issuer: enterprise-device-ca
    scope: network-management
    rotation: managed
  management_access:
    network: restricted_management_segment
    mfa_for_human_admin: required
  audit:
    enrollment: required
    credential_change: required
    login: required
~~~

Các field là metadata minh họa, không phải schema chuẩn cho mọi thiết bị. Cần ánh xạ tới provisioning service, vendor interface, certificate authority, vault và monitoring thực tế.

## 16. Sai lầm thường gặp

**Chỉ đổi password của web admin.** Thiết bị có thể còn SSH, API, console hoặc service account với credential mặc định. Kiểm tra mọi interface.

**Dùng cùng một password mới cho cả fleet.** Credential vẫn có thể bị lộ một lần và ảnh hưởng nhiều asset. Tạo secret riêng theo instance.

**Tạo password từ serial hoặc MAC.** Metadata thường có thể thu thập hoặc đoán. Dùng random generator an toàn hoặc device identity.

**Giữ installer account sau triển khai.** Tài khoản setup có thể trở thành đường vào lâu dài. Disable hoặc thu hẹp theo lifecycle.

**Nhúng secret trong image.** Mọi instance kế thừa cùng secret và image layer có thể bị trích xuất. Dùng runtime injection và rebuild image sạch.

**Xóa secret khỏi source nhưng không rebuild artifact.** Image/release cũ vẫn có credential. Rotate secret và phát hành artifact mới.

**Coi private network là đủ.** Internal host có thể bị compromise. Dùng identity, authorization và segmentation.

**Không xử lý factory reset.** Reset có thể khôi phục default credential. Enrollment lại và verify sau reset.

**Dùng tài khoản support chung.** Không thể truy vết actor. Dùng identity riêng, approval và audit.

**Chỉ quét source code.** Credential có thể nằm trong firmware, image, backup, CI variable hoặc log. Kiểm tra nhiều lớp.

**Không revoke bootstrap credential.** Secret ban đầu tiếp tục có thể dùng sau khi enrollment. Tự động thu hồi và kiểm tra.

**Rotation không có kiểm tra consumer.** Service vẫn dùng secret cũ hoặc downtime xảy ra. Theo dõi chuyển đổi và revoke có kế hoạch.

**Đưa password vào log để debug.** Log có thể lan rộng hơn secret store. Redact và kiểm tra output.

**Thử password mặc định trên diện rộng.** Có thể gây lockout và ảnh hưởng hệ thống. Dùng inventory, cấu hình đã được cấp quyền và test asset.

## 17. Quy trình rà soát default credential

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê thiết bị, application, database, image, service và management interface.
2. Thu thập tài liệu vendor đúng model/version và account được tạo mặc định.
3. Đối chiếu account list, secret manager, IaC, image, firmware và provisioning script.
4. Phân loại shared, predictable, per-instance và bootstrap credential.
5. Ghi owner, privilege, scope, storage, distribution, expiry và rotation.
6. Xác định account không cần thiết và disable theo quy trình.
7. Bắt buộc đổi hoặc revoke factory/setup credential sau onboarding.
8. Tạo unique credential và workload/device identity cho từng asset.
9. Kiểm tra MFA, management network, session, lockout và audit.
10. Scan source, image, firmware, backup và build artifact theo policy.
11. Kiểm thử xác minh bằng test asset và credential test trong scope.
12. Xử lý credential còn hoạt động, rotate/revoke và đánh giá reuse.
13. Theo dõi login, configuration drift và credential lifecycle.
14. Cập nhật inventory sau firmware update, image rebuild, factory reset hoặc thay vendor.

Mỗi asset cần có trạng thái default account, bootstrap credential, operational identity, owner, privilege, storage reference, expiry và bằng chứng xác minh. Khi inventory được nối với provisioning, secret manager, image pipeline và authentication telemetry, tổ chức có thể ngăn credential mặc định tồn tại sau triển khai và phát hiện sớm việc credential cũ được sử dụng lại.

## Kết luận

Default credential là điểm yếu phổ biến vì giá trị ban đầu có thể được biết trước, tái sử dụng hoặc tồn tại lâu hơn mục đích bootstrap. Rủi ro không chỉ nằm ở password của trang admin mà còn ở API key, service token, SSH key, certificate, installer account, firmware, VM/container image và cloud provisioning. Phòng vệ cần inventory đầy đủ, unique credential cho từng asset, loại bỏ hoặc disable account mặc định, thu hồi bootstrap secret, quản lý secret trong vault, giới hạn quyền và thời hạn, đồng thời giám sát login và configuration drift. Kiểm thử cần xác minh trên asset được phê duyệt và tránh brute force hoặc gây lockout. Khi credential được quản lý xuyên suốt vòng đời từ build tới decommission, tổ chức có thể giảm nguy cơ truy cập trái phép bằng thông tin xác thực có sẵn.
