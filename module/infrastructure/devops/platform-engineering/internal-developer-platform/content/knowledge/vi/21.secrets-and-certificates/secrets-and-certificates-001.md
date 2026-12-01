# Tách giá trị bí mật khỏi metadata hiển thị trong catalog

Service catalog của Internal Developer Platform (IDP) cần giúp lập trình viên tìm dịch vụ, hiểu ownership, biết cách kết nối và theo dõi vòng đời tài nguyên. Một service entry có thể cần thông tin về endpoint, môi trường, owner, loại database, trạng thái backup và tham chiếu đến credential. Tuy nhiên, nếu catalog lưu hoặc hiển thị trực tiếp password, access token, private key hay connection string có chứa credential, catalog sẽ trở thành một nơi tập trung bí mật với phạm vi truy cập rộng và khó kiểm soát.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, catalog nên lưu metadata cần thiết để khám phá và vận hành, còn giá trị bí mật phải được lưu trong hệ thống quản lý secrets hoặc certificate chuyên dụng. Workload lấy secret khi cần bằng danh tính được cấp quyền, còn người xem catalog chỉ nhìn thấy reference và thông tin không nhạy cảm theo policy. Bài viết trình bày cách phân tách hai loại dữ liệu, thiết kế contract, cấp phát và sử dụng secret an toàn, quản lý rotation/revocation và tránh rò rỉ qua API, log, IaC state hoặc giao diện.

## 1. Phân biệt secret value và catalog metadata

Secret value là dữ liệu mà người có được nó có thể dùng để xác thực, giải mã, ký hoặc truy cập tài nguyên. Ví dụ gồm database password, API token, private key, signing key, client secret, recovery code và credential của tài khoản dịch vụ.

Catalog metadata mô tả một tài nguyên hoặc cách sử dụng nó. Metadata có thể gồm tên dịch vụ, owner, môi trường, endpoint, protocol, trạng thái, thời hạn chứng chỉ, thuật toán, issuer, secret reference và hướng dẫn kết nối. Metadata không nên chứa giá trị có thể trực tiếp cấp quyền truy cập.

| Dữ liệu | Phân loại | Có thể hiển thị trong catalog? |
|---|---|---|
| Service ID, owner team, environment | Metadata | Có, theo quyền truy cập catalog |
| Database engine/version và endpoint nội bộ | Metadata có thể nhạy cảm theo môi trường | Có điều kiện, cần authorization phù hợp |
| Secret name hoặc secret reference | Metadata tham chiếu | Có điều kiện; không phải mọi người xem đều cần biết |
| Database username | Có thể là metadata định danh hoặc credential tùy hệ thống | Chỉ hiển thị nếu cần và policy cho phép; không mặc định coi là vô hại |
| Database password | Secret value | Không hiển thị hoặc lưu trong catalog |
| API token | Secret value | Không hiển thị hoặc lưu trong catalog |
| TLS certificate public | Dữ liệu công khai có thể có metadata | Có thể công bố phần public nếu phù hợp |
| TLS private key | Secret value | Không hiển thị hoặc lưu trong catalog |
| Certificate subject, SAN, issuer, serial, expiry | Metadata chứng chỉ | Có thể hiển thị theo policy |
| Secret rotation timestamp/version | Metadata vận hành | Có thể hiển thị nếu không làm lộ thông tin nhạy cảm |

### 1.1. Nguyên tắc phân tách

- Catalog mô tả tài nguyên và cách tham chiếu đến secret.
- Secret manager giữ giá trị bí mật, mã hóa và kiểm soát quyền truy cập.
- Workload hoặc actor lấy secret trực tiếp từ secret manager theo danh tính được xác thực.
- Catalog không cung cấp endpoint kiểu “show secret value” cho người dùng thông thường.
- Log, trace, event, notification và audit record chỉ ghi reference hoặc trạng thái, không ghi giá trị secret.
- Quyền xem metadata và quyền đọc secret là hai quyền riêng biệt.

Phân tách này làm giảm số hệ thống phải xử lý plaintext và giúp thu hẹp blast radius nếu catalog bị truy cập trái phép.

### 1.2. Metadata cũng có thể nhạy cảm

Không phải mọi metadata đều công khai. Tên secret, endpoint nội bộ, account ID, certificate subject hoặc tên hệ thống có thể tiết lộ kiến trúc và tài sản của tổ chức. Cần phân loại metadata và áp dụng quyền xem phù hợp. “Không phải secret value” không đồng nghĩa “được phép công khai cho mọi người”.

## 2. Vì sao không lưu secret value trong service catalog?

Catalog thường được nhiều nhóm sử dụng để tìm dịch vụ, xem owner, đọc tài liệu và theo dõi trạng thái. Phạm vi người xem catalog có thể rộng hơn nhiều so với nhóm được phép đọc credential.

Nếu catalog lưu secret value, một lỗi authorization, export, backup, API response hoặc log có thể làm lộ bí mật đến nhiều đối tượng hơn dự kiến.

### 2.1. Các đường rò rỉ phổ biến

- Trang chi tiết tài nguyên hiển thị password hoặc token trong trường cấu hình.
- API catalog trả secret trong JSON dù frontend không render trường đó.
- Search index hoặc cache lưu bản sao của secret.
- Audit log ghi request/response chứa credential.
- Export CSV/JSON hoặc tài liệu onboarding đưa secret vào file tải xuống.
- Notification gửi qua email/chat chứa connection string có password.
- Browser history, analytics hoặc error reporting ghi lại URL/token.
- Backup catalog tạo thêm bản sao secret ngoài secret manager.
- Secret xuất hiện trong IaC state, plan artifact hoặc CI output.

### 2.2. Giảm blast radius

Khi secret value chỉ tồn tại trong secret manager và được workload lấy theo identity, việc lộ catalog có thể vẫn tiết lộ metadata nhưng không tự động cung cấp credential. Đội bảo mật có thể thu hồi quyền đọc secret hoặc rotate secret mà không cần xóa catalog entry.

### 2.3. Tránh tạo bản sao không có vòng đời

Secret manager thường có khả năng versioning, rotation, lease, revocation và audit. Catalog không được thiết kế để thực hiện những chức năng này. Lưu secret ở cả hai nơi tạo ra bản sao khó đồng bộ, khiến rotation một nơi nhưng credential cũ vẫn tồn tại ở nơi khác.

## 3. Kiến trúc tham chiếu: catalog giữ reference, secret manager giữ value

Một kiến trúc đơn giản có bốn thành phần:

1. **Service catalog:** lưu metadata, owner, endpoint và secret reference.
2. **Secrets manager:** lưu secret value, version, policy và audit.
3. **Identity provider:** xác thực user hoặc workload và cấp identity/token ngắn hạn.
4. **Workload hoặc developer tooling:** lấy secret từ secret manager khi được cấp quyền.

```mermaid
flowchart TD
    DEV[Developer / Platform workflow] --> CAT[Service catalog]
    CAT --> META[Non-secret metadata and secret reference]
    META --> DEV
    APP[Application workload] --> IDP[Workload identity provider]
    IDP --> TOKEN[Short-lived identity assertion]
    TOKEN --> SM[Secrets manager]
    SM --> VALUE[Secret value]
    VALUE --> APP
    CAT -. never returns secret value .-> SM
    SM --> AUDIT[Secret access audit]
    CAT --> CAUDIT[Catalog metadata audit]
```

Catalog có thể điều phối việc tạo secret hoặc cấp policy, nhưng không cần đọc secret value để thực hiện việc đó. Nếu provisioning service phải nhận một giá trị bí mật do người dùng nhập, cần thiết kế đường truyền riêng, tránh ghi request body vào log và chuyển giá trị trực tiếp đến secret manager.

### 3.1. Phân chia trách nhiệm

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| Service catalog | Metadata, ownership, discovery, reference và trạng thái | Lưu hoặc trả secret value |
| Secrets manager | Lưu trữ, mã hóa, version, policy, rotation và audit secret | Làm catalog thay thế cho discovery và ownership |
| Identity provider | Xác thực actor/workload và phát identity có scope | Dùng credential dùng chung không truy vết |
| Provisioning service | Tạo secret, policy và reference; điều phối workflow | In secret ra log hoặc response |
| Workload | Lấy secret theo quyền tối thiểu và xử lý an toàn | Đưa secret vào image, source hoặc telemetry |
| Observability/audit | Ghi sự kiện truy cập và trạng thái | Ghi plaintext hoặc token đầy đủ |

### 3.2. Catalog có thể hiển thị điều gì?

Một service detail có thể hiển thị:

- Database endpoint và protocol nếu actor được phép xem.
- Secret reference hoặc tên logical như `orders-api/database/credentials`.
- Trạng thái secret: configured, rotation due, access denied hoặc unavailable.
- Version hiện hành hoặc thời điểm rotation gần nhất nếu policy cho phép.
- Hướng dẫn lấy secret bằng workload identity.
- Owner, support route và runbook.

Catalog không cần hiển thị password, token, private key hoặc nội dung secret. Ngay cả một nút “copy connection string” cũng cần xem xét vì connection string có thể chứa credential.

## 4. Thiết kế secret reference ổn định

Secret reference là định danh để workload hoặc workflow yêu cầu secret từ hệ thống quản lý. Nó không phải secret value và cũng không tự cấp quyền truy cập.

### 4.1. Thuộc tính của reference

Một reference có thể chứa:

- Secret manager/provider hoặc logical backend.
- Secret path/name hoặc resource ID.
- Project/service và environment scope.
- Secret purpose, ví dụ `database-credentials`.
- Version policy: pinned version hoặc current/active version.
- Rotation policy reference nếu cần.
- Owner và metadata classification.

Reference không nên nhúng token, password, encryption key hoặc credential tạm thời. Nó cũng không nên mang quyền truy cập kiểu bearer token chỉ vì người dùng biết URL.

### 4.2. Ví dụ catalog record

```yaml
apiVersion: platform.example.io/v1
kind: ServiceResource
metadata:
  serviceId: orders-api
  environment: production
  ownerTeam: team-order-platform
spec:
  database:
    engine: postgresql
    endpoint: postgres-prod.internal.example:5432
    databaseName: orders
    connectionSecretRef:
      provider: secrets-platform
      path: kv/platform/orders-api/production/database
      purpose: database-credentials
      versionPolicy: current
      accessMode: workload-identity
      classification: restricted
```

Ví dụ chỉ mô tả reference và metadata. Trường `path` cũng có thể nhạy cảm trong một số tổ chức; cần áp dụng quyền đọc catalog tương ứng. Không đưa giá trị username/password vào record nếu chúng không cần thiết để khám phá dịch vụ.

### 4.3. Logical reference và provider-specific reference

Có thể chọn một trong hai cách:

- **Provider-specific:** catalog lưu path/ARN/resource ID trực tiếp của secret manager.
- **Logical reference:** catalog lưu một ID trung lập, provisioning layer ánh xạ ID đó sang backend và path cụ thể.

Logical reference giúp thay secret manager hoặc di chuyển backend mà không buộc mọi service entry đổi cấu trúc. Provider-specific reference đơn giản hơn khi tổ chức chỉ có một backend ổn định. Dù chọn cách nào, reference cần được version hóa và có owner.

### 4.4. Reference không thay thế authorization

Người dùng có thể nhìn thấy reference nhưng vẫn không được đọc secret. Secrets manager phải xác thực identity, kiểm tra policy và scope tại thời điểm truy cập. Không dựa vào việc reference khó đoán để bảo vệ bí mật.

## 5. Phân loại dữ liệu cấu hình và secret

Không phải mọi cấu hình đều cần secret manager. Cần phân loại để tránh vừa đưa dữ liệu không nhạy cảm vào secret manager gây phức tạp, vừa vô tình để credential trong catalog hoặc config repository.

| Loại dữ liệu | Ví dụ | Nơi lưu phù hợp |
|---|---|---|
| Public configuration | Port, log level, feature name | Config file hoặc catalog |
| Internal metadata | Service ID, endpoint nội bộ, owner | Catalog/config store có authorization |
| Sensitive configuration | Tenant identifier nhạy cảm, internal topology | Config store hạn chế quyền hoặc metadata store phù hợp |
| Secret | Password, token, private key, signing key | Secrets manager/HSM/KMS-backed service tùy loại |
| Certificate public data | Public certificate, issuer, SAN, expiry | Certificate inventory/catalog theo policy |
| Certificate private key | Private key dùng để ký hoặc TLS handshake | Certificate manager/HSM/secret store phù hợp |

### 5.1. Quy tắc phân loại

Hãy đặt câu hỏi: nếu dữ liệu bị lộ, người nhận có thể xác thực, ký, giải mã, giả mạo danh tính hoặc truy cập tài nguyên không? Nếu có, xử lý nó như secret hoặc key material. Nếu dữ liệu không trực tiếp cấp quyền nhưng tiết lộ kiến trúc, thông tin khách hàng hoặc topology, vẫn có thể cần classification và access control.

### 5.2. Connection string cần được tách

Một connection string như:

```text
postgresql://orders_user:REDACTED@postgres.internal:5432/orders
```

chứa cả metadata và secret. Catalog có thể lưu endpoint, database name và protocol thành các trường riêng. Credential được tham chiếu qua secret reference và ghép vào cấu hình runtime ở thời điểm sử dụng. Không lưu toàn bộ connection string có password trong README, catalog, issue hoặc deployment annotation.

## 6. Cấp secret bằng workload identity

Workload identity cho phép ứng dụng chứng minh danh tính với secret manager mà không cần nhúng một credential dài hạn vào image hoặc repository.

### 6.1. Luồng truy cập

1. Workload chạy trong runtime đã được cấu hình identity.
2. Runtime hoặc identity provider cấp assertion/token có audience và scope phù hợp.
3. Workload dùng identity đó để xác thực với secrets manager.
4. Secrets manager kiểm tra issuer, audience, subject, environment và policy.
5. Nếu được phép, secrets manager trả secret value hoặc lease ngắn hạn.
6. Workload sử dụng secret trong bộ nhớ hoặc qua file/agent được bảo vệ.
7. Access event được ghi nhận mà không ghi plaintext.

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity Provider
    participant S as Secrets Manager
    participant A as Audit Service
    W->>I: Request workload identity
    I-->>W: Short-lived signed token
    W->>S: Authenticate and request secret reference
    S->>S: Validate identity and access policy
    S-->>W: Secret value or short-lived lease
    S->>A: Record principal, path, version and result
    W->>W: Use secret without logging it
```

### 6.2. Policy theo service và environment

Policy nên ràng buộc:

- Service ID và workload identity subject.
- Environment và namespace/cluster/account.
- Secret path hoặc secret resource ID.
- Operation: read, create, rotate, revoke hoặc administer.
- Audience, token TTL và điều kiện xác thực.
- Owner và approval requirement cho thao tác đặc biệt.

Một workload `orders-api` ở development không nên đọc secret production chỉ vì cùng service ID. Environment là một phần quan trọng của authorization boundary.

### 6.3. Developer access và workload access là hai nhu cầu khác nhau

Developer có thể cần xem metadata, kiểm tra trạng thái hoặc lấy credential local trong một số trường hợp. Workload cần lấy secret khi chạy. Không nên dùng quyền của developer để thay cho quyền runtime hoặc dùng một service account chung cho mọi developer.

Local development nên dùng cơ chế đăng nhập có kiểm soát, credential tạm thời hoặc secret giả. Quyền đọc secret production nên bị giới hạn và có step-up authentication/approval nếu tổ chức cho phép truy cập khẩn cấp.

### 6.4. Tránh bootstrap credential dài hạn

Nếu workload cần một master token dài hạn để lấy secret khác, master token đó trở thành “secret zero”. Cần ưu tiên identity federation, platform-issued workload identity, node/cluster identity hoặc cơ chế bootstrap có thời hạn ngắn và khả năng rotate/revoke. Nếu không thể tránh credential bootstrap, scope và vòng đời của nó phải được quản lý đặc biệt.

## 7. Cấp và tiêu thụ secret qua các hình thức khác nhau

Secret manager có thể cung cấp secret qua API, agent, sidecar, CSI driver hoặc environment/file injection. Mỗi cách có ưu nhược điểm và ảnh hưởng đến cách ứng dụng nhận rotation.

| Cách tiêu thụ | Cách hoạt động | Cân nhắc |
|---|---|---|
| Direct API/SDK | Ứng dụng gọi secret manager khi cần | Kiểm soát tốt, nhưng ứng dụng cần xử lý cache, retry và refresh |
| Agent/sidecar | Agent lấy secret và cung cấp cho workload | Giảm code tích hợp, cần quản lý agent lifecycle và file permissions |
| CSI/volume mount | Secret được mount vào filesystem | Tránh đưa secret vào image; cần hiểu refresh semantics và quyền đọc file |
| Environment injection | Secret được đặt vào environment lúc start | Đơn giản nhưng có thể lộ qua process inspection, crash dump hoặc diagnostic tooling |
| Short-lived credential | Secret/credential có lease và expiry ngắn | Giảm thời gian lộ nhưng ứng dụng phải xử lý renewal và expiry |

### 7.1. Ưu tiên cách phù hợp với runtime

Không có một cách phân phối phù hợp cho mọi workload. Với ứng dụng có SDK hỗ trợ secret manager, direct API có thể giúp refresh linh hoạt. Với workload legacy, agent hoặc file mount có thể giảm thay đổi code. Với credential ngắn hạn, cần bảo đảm ứng dụng biết khi nào phải lấy mới và xử lý khi lease hết hạn.

### 7.2. Quyền trên file và process

Nếu secret được mount vào file, cần giới hạn owner/group/mode, mount read-only nếu phù hợp và tránh chia sẻ volume giữa container không cần quyền. Nếu secret được đưa vào environment, cần xem xét process listing, debug endpoint, crash dump và công cụ support có thể đọc environment hay không.

### 7.3. Không bake secret vào image hoặc artifact

Container image, package và build artifact có thể được lưu lâu dài, copy giữa môi trường và tải xuống bởi nhiều hệ thống. Secret không được đưa vào image layer, build argument, source map, package metadata hoặc artifact manifest. Build pipeline nên dùng secret ngắn hạn chỉ để truy cập dependency khi cần và tránh để giá trị xuất hiện trong layer/cache.

## 8. Rotation, versioning và thu hồi secret

Secret có vòng đời: tạo, phân phối, sử dụng, rotate, revoke và xóa theo retention. Catalog chỉ cần phản ánh trạng thái hoặc reference phù hợp, không cần lưu các giá trị cũ.

### 8.1. Vì sao cần rotation?

Rotation giảm thời gian một credential bị lộ có thể bị lạm dụng. Nó cũng hỗ trợ yêu cầu định kỳ, thay đổi nhân sự, nghi ngờ compromise hoặc thay đổi hệ thống phụ thuộc.

### 8.2. Rotation không gây downtime

Một quy trình rotation an toàn thường gồm:

1. Tạo credential/version mới ở hệ thống đích.
2. Lưu giá trị mới trong secret manager dưới version mới.
3. Cấp quyền để workload có thể lấy version mới.
4. Workload refresh hoặc khởi động lại theo cơ chế hỗ trợ.
5. Xác minh kết nối/operation bằng credential mới.
6. Thu hồi credential cũ sau khi consumer đã chuyển đổi.
7. Ghi version và thời điểm rotation vào metadata vận hành.

Với hệ thống chỉ cho phép một password active, có thể cần chiến lược dual credential, user phụ hoặc khoảng chuyển tiếp được thiết kế riêng. Không thu hồi credential cũ trước khi xác minh consumer đã chuyển, trừ khi incident security yêu cầu revoke ngay.

### 8.3. Version policy

Reference có thể trỏ đến:

- `current` hoặc `active`: lấy version hiện hành theo policy.
- Một version cụ thể: dùng khi cần kiểm soát tương thích, nhưng phải có quy trình nâng version.
- Một alias như `previous` hoặc `candidate`: chỉ dùng nếu secret manager hỗ trợ semantics rõ.

Không nên pin version cũ vô thời hạn nếu mục tiêu là tự động rotation. Ngược lại, không nên dùng `current` cho mọi tình huống mà không kiểm tra tương thích của ứng dụng.

### 8.4. Revoke và incident response

Khi nghi ngờ secret bị lộ:

- Xác định secret, version, consumer và quyền truy cập liên quan.
- Thu hồi hoặc rotate theo mức độ rủi ro.
- Kiểm tra audit log để xác định principal và thời điểm truy cập.
- Xác minh workload đã chuyển sang credential hợp lệ.
- Tìm và loại bỏ bản sao trong log, artifact, ticket hoặc repository theo quy trình xử lý dữ liệu.
- Cập nhật incident và owner; không ghi giá trị secret vào báo cáo.

Revocation có thể làm ứng dụng mất kết nối ngay. Cần cân bằng tính sẵn sàng và containment theo incident policy; với credential bị xác định compromise, ưu tiên chặn khả năng lạm dụng.

## 9. Metadata chứng chỉ và private key

Chứng chỉ số có phần public và phần private. Certificate public thường chứa subject, SAN, issuer, serial number, validity period và public key. Private key dùng để ký hoặc chứng minh danh tính phải được bảo vệ như secret/key material.

### 9.1. Metadata chứng chỉ có thể hiển thị

Catalog hoặc certificate inventory có thể hiển thị:

- Certificate ID và owner service.
- Subject và Subject Alternative Names (SAN).
- Issuer/CA và serial number.
- Not Before/Not After và số ngày còn hiệu lực.
- Public certificate fingerprint.
- Environment, domain và trạng thái renewal.
- Private key reference hoặc key handle nếu policy cho phép.

Không hiển thị private key PEM/DER, passphrase hoặc nội dung HSM key. Nếu certificate được cấp từ một CA nội bộ, metadata issuer và expiry giúp service owner theo dõi renewal mà không cần xem key.

### 9.2. Private key trong HSM/KMS hoặc certificate manager

Với key có giá trị cao, có thể lưu và thực hiện thao tác ký bên trong HSM/KMS thay vì xuất private key ra workload. Workload chỉ được cấp quyền gọi operation cần thiết, ví dụ sign hoặc decrypt, với key ID và policy scope. Đây là cách giảm nguy cơ key material bị sao chép.

### 9.3. Renewal và rotation chứng chỉ

Certificate renewal thường cần tạo hoặc sử dụng key theo policy, phát hành certificate mới, cập nhật workload/ingress, xác minh handshake rồi thu hồi certificate cũ khi an toàn. Catalog có thể hiển thị expiry, renewal status và owner để cảnh báo trước khi hết hạn.

Không coi certificate đã được cấp là đã được triển khai. Cần kiểm tra certificate thực tế mà endpoint đang phục vụ, chain trust và hostname validation.

## 10. Thiết kế API catalog và secrets manager

API cần duy trì ranh giới giữa metadata và secret value ngay cả khi provisioning workflow cần tạo hoặc rotate credential.

### 10.1. Catalog API chỉ trả metadata/reference

Ví dụ response service detail:

```json
{
  "serviceId": "orders-api",
  "environment": "production",
  "database": {
    "engine": "postgresql",
    "endpoint": "postgres-prod.internal.example:5432",
    "databaseName": "orders",
    "connectionSecretRef": {
      "provider": "secrets-platform",
      "path": "kv/platform/orders-api/production/database",
      "versionPolicy": "current"
    },
    "secretStatus": "configured",
    "lastRotationAt": "2026-11-25T03:00:00Z"
  }
}
```

Response không có username/password hoặc connection string chứa credential. Catalog API nên có schema allowlist để ngăn field bí mật được thêm vào response ngoài ý muốn.

### 10.2. Secret retrieval là API riêng

Workload gọi secrets manager bằng identity đã xác thực, không gọi catalog để lấy value. API secret có thể trả credential một lần hoặc lease có expiry; mọi request cần được authorize theo principal và secret path.

### 10.3. Provisioning API

Khi tạo service instance, provisioning service có thể:

1. Tạo resource database hoặc broker.
2. Tạo secret/version trong secrets manager.
3. Tạo policy cho workload identity đọc secret.
4. Lưu secret reference vào catalog.
5. Trả endpoint và reference cho client.

Secret value không cần đi qua browser hoặc catalog response. Nếu provider trả credential một lần cho provisioning service, service cần chuyển trực tiếp vào secret manager qua channel được bảo vệ, tắt body logging và xóa khỏi bộ nhớ theo thiết kế phù hợp.

### 10.4. Idempotency và partial failure

Nếu database được tạo nhưng bước tạo secret thất bại, operation phải ghi nhận trạng thái từng bước. Retry không được tạo database thứ hai. Nếu secret được tạo nhưng catalog update lỗi, cần reconcile reference hoặc thực hiện compensation theo policy. Không ghi secret value vào operation state để phục hồi; dùng secret ID/version reference.

### 10.5. Error response không tiết lộ bí mật

Lỗi nên trả mã như `SECRET_ACCESS_DENIED`, `SECRET_VERSION_NOT_FOUND`, `IDENTITY_INVALID` hoặc `ROTATION_PENDING`. Không trả provider response có chứa credential, path nội bộ nhạy cảm hoặc raw request body cho client không được phép.

## 11. Bảo vệ secret trong CI/CD và IaC

Secret thường đi qua pipeline build/deploy, nơi có nhiều log, cache và artifact. Cần thiết kế cách cấp credential mà không làm lộ qua đầu ra tự động.

### 11.1. CI workload identity

Pipeline nên dùng identity ngắn hạn để truy cập registry hoặc secret manager. Tránh lưu cloud key dài hạn trong repository variables nếu nền tảng hỗ trợ OIDC/workload federation. Scope của identity cần giới hạn theo repository, branch, environment và job.

### 11.2. Không in secret ra log

- Không bật debug output cho lệnh có thể in environment hoặc request body chứa secret.
- Không dùng `set -x` hoặc verbose mode mà không đánh giá tác động.
- Masking là lớp bảo vệ bổ sung, không thay thế việc không ghi secret.
- Không đặt secret trong command-line argument nếu process list hoặc shell history có thể lưu lại.
- Không đính kèm environment dump hoặc crash dump chứa secret vào artifact.

### 11.3. IaC state và plan artifact

Một số IaC tool có thể lưu giá trị nhạy cảm trong state dù output được đánh dấu sensitive. Cần bảo vệ state backend bằng encryption, access control, audit và retention phù hợp. Không đưa state/plan vào artifact công khai hoặc gửi cho người không có quyền.

Ưu tiên truyền secret reference hoặc dynamic credential cho provider nếu được hỗ trợ. Nếu secret value bắt buộc phải đi qua IaC, phải hiểu rõ nơi nó xuất hiện trong plan/state và kiểm soát quyền đọc tương ứng.

### 11.4. Container build và package registry

Không truyền secret qua Docker build argument thông thường nếu giá trị có thể được lưu trong image history hoặc layer. Dùng secret mount/build secret mechanism phù hợp và kiểm tra image sau build. Secret scanning nên chạy trên source, config và artifact theo khả năng của công cụ.

## 12. Quyền truy cập, audit và phân tách nhiệm vụ

Quyền xem catalog và quyền đọc secret cần được cấp riêng. Một team có thể xem metadata dịch vụ nhưng chỉ workload identity được phép đọc password runtime.

### 12.1. Ma trận quyền tham khảo

| Vai trò | Xem catalog metadata | Đọc secret value | Quản lý secret/policy |
|---|---|---|---|
| Catalog viewer | Theo phạm vi được cấp | Không mặc định | Không |
| Service owner | Metadata của service | Chỉ khi có nhu cầu và policy cho phép | Có thể yêu cầu rotation, không mặc định admin |
| Workload identity | Không nhất thiết cần UI catalog | Chỉ secret được gán cho workload | Không |
| Platform secret operator | Metadata vận hành cần thiết | Truy cập theo break-glass/role được kiểm soát | Theo phạm vi nhiệm vụ |
| Security auditor | Metadata và audit evidence | Không cần plaintext trong đa số trường hợp | Review policy và access history |
| CI workload | Reference cần thiết cho job | Chỉ credential scoped và thời hạn ngắn | Không quản trị secret tổng thể |

### 12.2. Audit event cần ghi gì?

Secret access audit có thể ghi:

- Principal/workload identity.
- Secret resource ID hoặc path theo mức được phép.
- Version được truy cập.
- Operation (read, create, rotate, revoke, policy change).
- Timestamp, source context và result.
- Correlation ID hoặc deployment/incident ID.
- Policy decision hoặc reason code.

Audit không ghi secret value, token hoặc private key. Catalog audit và secret access audit nên có correlation để điều tra nhưng vẫn giữ dữ liệu ở đúng hệ thống.

### 12.3. Access review và quyền dư thừa

Định kỳ rà soát workload identity, user/group entitlement và secret policy. Khi service chuyển owner hoặc bị decommission, thu hồi quyền cũ, chuyển ownership và xử lý secret theo lifecycle. Không để secret path tồn tại với policy mở cho một nhóm đã không còn chịu trách nhiệm.

## 13. Phát hiện và ngăn rò rỉ secret

Tách secret khỏi catalog là một lớp kiểm soát. Cần thêm biện pháp ngăn secret lọt vào các hệ thống khác.

### 13.1. Secret scanning

Có thể quét:

- Git commit và pull request.
- Repository history theo quy trình xử lý phù hợp.
- IaC configuration và plan artifact.
- Container image và package.
- CI logs/artifacts nếu công cụ hỗ trợ.
- Catalog API response và exported data.
- Documentation/template và sample configuration.

Khi phát hiện secret, chỉ xóa dòng khỏi commit mới chưa đủ vì giá trị có thể còn trong history, fork, cache hoặc artifact. Cần revoke/rotate secret trước hoặc song song với việc loại bỏ bản sao, sau đó xác minh phạm vi ảnh hưởng.

### 13.2. DLP và redaction

Log pipeline, tracing middleware và error reporting có thể áp dụng redaction theo tên field hoặc pattern. Tuy nhiên, redaction dựa trên regex có thể bỏ sót format mới. Tốt nhất là không đưa secret vào telemetry ngay từ đầu, sau đó dùng redaction như defense in depth.

### 13.3. Kiểm tra catalog contract

CI có thể kiểm tra schema của catalog entry và API response để từ chối field như `password`, `privateKey`, `clientSecret` hoặc `accessToken` trong vùng metadata. Cần tránh false positive với trường reference có tên chứa từ `secret`; validation nên dựa vào schema và classification, không chỉ từ khóa.

### 13.4. Quy trình xử lý khi catalog bị lộ

Nếu catalog hoặc export có thể chứa secret:

1. Xác định loại dữ liệu và phạm vi bản sao bị lộ.
2. Xác định credential/key nào còn hiệu lực.
3. Revoke/rotate theo mức độ rủi ro.
4. Thu hồi quyền và bảo vệ đường truy cập catalog.
5. Xóa hoặc hạn chế bản sao theo quy trình retention/legal hold.
6. Kiểm tra access log và artifact đã tải xuống.
7. Cập nhật schema, tests và quy trình để ngăn tái diễn.

## 14. Ví dụ end-to-end: cấp PostgreSQL cho orders-api

Giả sử developer tạo môi trường production cho `orders-api`. IDP cần cấp database, workload identity và secret reference.

### 14.1. Request ở cấp sản phẩm

```yaml
apiVersion: platform.example.io/v1
kind: DatabaseRequest
metadata:
  requestId: req-orders-db-1042
spec:
  serviceId: orders-api
  ownerTeam: team-order-platform
  environment: production
  capability: data.postgresql
  profile: production-ha
  consumers:
    - orders-api
```

Developer yêu cầu capability và profile. Họ không cần nhập password hoặc chọn nơi lưu credential.

### 14.2. Provisioning workflow

1. IDP xác thực actor, owner, environment và quota.
2. Provisioning service tạo PostgreSQL instance.
3. Provider tạo credential hoặc secret manager tạo dynamic credential.
4. Provisioning service ghi secret value trực tiếp vào secrets manager qua channel được bảo vệ.
5. Tạo policy cho workload identity `orders-api` ở production đọc đúng secret path.
6. Catalog lưu endpoint, database name, secret reference, owner và rotation metadata.
7. Deployment workflow cấu hình workload identity và secret retrieval mechanism.
8. Health check xác minh ứng dụng kết nối thành công.
9. IDP trả resource reference và trạng thái operation, không trả password.

### 14.3. Catalog entry sau khi cấp phát

```json
{
  "serviceId": "orders-api",
  "environment": "production",
  "resources": {
    "database": {
      "resourceId": "db-731",
      "engine": "postgresql",
      "endpoint": "postgres-prod.internal.example:5432",
      "databaseName": "orders",
      "connectionSecretRef": "secretref://orders-api/production/database",
      "rotationStatus": "healthy",
      "lastRotationAt": "2026-11-25T03:00:00Z"
    }
  }
}
```

Catalog entry đủ để người vận hành biết database nào được cấp và workload lấy credential từ đâu theo quyền. Không có password trong JSON.

### 14.4. Khi rotate credential

Secrets manager tạo version mới; workload lấy version hiện hành hoặc được agent cập nhật file. Ứng dụng xác minh kết nối mới trước khi credential cũ bị thu hồi. Catalog cập nhật `lastRotationAt` và `rotationStatus`, còn reference vẫn có thể giữ nguyên nếu dùng logical path với version policy `current`.

### 14.5. Khi decommission service

Workflow kiểm tra consumer, retention và data disposition. Sau khi database được archive hoặc xóa theo policy, secret policy bị thu hồi, credential được revoke và secret version được xóa theo retention. Catalog cập nhật lifecycle state và giữ lại metadata audit cần thiết.

## 15. Những sai lầm thường gặp

- **Lưu password trong catalog vì tiện copy:** mở rộng phạm vi người có thể đọc credential. Lưu reference và để workload lấy secret trực tiếp.
- **Cho rằng secret reference tự bảo vệ dữ liệu:** reference không thay authorization. Secret manager phải kiểm tra identity và policy mỗi lần truy cập.
- **Đưa connection string đầy đủ vào annotation:** password có thể lọt vào API response, log hoặc notification. Tách endpoint và secret reference.
- **Dùng một credential cho nhiều service:** khó xác định consumer và tăng blast radius. Cấp identity/secret theo service và environment.
- **Đưa secret vào image hoặc build artifact:** secret tồn tại lâu và được sao chép rộng. Cấp lúc runtime hoặc dùng build secret mechanism.
- **Dùng masking như biện pháp chính:** masking có thể bỏ sót format hoặc đường log khác. Ngăn secret đi vào log ngay từ đầu.
- **Ghi secret vào IaC output/state mà không kiểm soát:** state có thể chứa plaintext. Dùng reference/dynamic credential và bảo vệ backend.
- **Rotate nhưng không xác minh consumer:** credential mới có thể chưa được workload dùng. Kiểm tra kết nối trước khi revoke credential cũ nếu policy cho phép.
- **Không phân biệt quyền xem catalog và quyền đọc secret:** mọi catalog viewer có thể nhận quyền quá rộng. Tách authorization boundary.
- **Hiển thị private key cùng certificate metadata:** làm lộ key material. Chỉ công bố public certificate metadata và key reference.
- **Không thu hồi policy khi đổi owner/decommission:** workload cũ vẫn có thể đọc secret. Gắn policy với lifecycle và ownership.
- **Trả raw provider error:** response có thể chứa path hoặc credential. Chuẩn hóa error code và redaction.

## 16. Checklist thiết kế catalog và secret separation

Trước khi công bố một service package hoặc resource trong IDP, hãy xác nhận:

- [ ] Catalog schema phân biệt metadata, sensitive metadata và secret value.
- [ ] Không có password, token, private key hoặc credential trong catalog record/API response.
- [ ] Secret reference có định danh ổn định, purpose, environment scope và version policy.
- [ ] Secrets manager là nơi lưu trữ và kiểm soát secret value có thẩm quyền.
- [ ] Quyền xem catalog tách biệt với quyền đọc secret.
- [ ] Workload dùng identity riêng và quyền tối thiểu để lấy secret.
- [ ] Credential bootstrap có TTL, scope và quy trình rotation/revocation.
- [ ] Secret delivery mechanism phù hợp với runtime và không đưa secret vào image/artifact.
- [ ] Rotation có quy trình chuyển đổi, xác minh và thu hồi credential cũ.
- [ ] Certificate public metadata được tách khỏi private key.
- [ ] CI/CD, IaC state, logs, traces, events và notifications không ghi plaintext.
- [ ] Secret access audit ghi principal, path/version, operation và result nhưng không ghi value.
- [ ] Secret scanning và catalog schema validation được tích hợp vào CI.
- [ ] Có quy trình xử lý secret exposure và thu hồi credential.
- [ ] Ownership transfer và decommission thu hồi policy/identity đúng thời điểm.
- [ ] Có metrics theo dõi rotation, access denial, stale reference và secret exposure.

Tách giá trị bí mật khỏi metadata hiển thị trong catalog giúp IDP cung cấp trải nghiệm khám phá và tự phục vụ mà không biến catalog thành kho credential. Catalog giữ những thông tin cần thiết để hiểu dịch vụ và tham chiếu đến secret; secrets manager giữ giá trị, policy, version và audit; workload dùng identity có scope để lấy secret đúng lúc. Khi ranh giới này được duy trì trong API, template, CI/CD, IaC và quy trình vận hành, tổ chức giảm bản sao bí mật, thu hẹp blast radius và có thể rotate hoặc revoke credential mà không làm mất khả năng quản lý tài nguyên trong service catalog.
