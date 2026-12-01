# Quản lý chứng chỉ, khóa và danh tính kết nối theo vòng đời

Một dịch vụ nội bộ không chỉ cần endpoint để kết nối. Nó còn cần chứng minh danh tính với dịch vụ khác, xác minh bên đối tác, bảo vệ dữ liệu truyền qua mạng và quản lý những vật liệu mật mã có thời hạn sử dụng. Certificate hết hạn có thể làm gián đoạn kết nối; private key bị lộ có thể cho phép giả mạo dịch vụ; workload identity cấp quyền quá rộng có thể biến một lỗi ứng dụng thành sự cố lan sang nhiều hệ thống.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, chứng chỉ, khóa và danh tính kết nối cần được quản lý như các tài nguyên có vòng đời, owner, policy và trạng thái quan sát được. Bài viết trình bày cách thiết kế lifecycle từ tạo/cấp phát đến gia hạn, rotation, thu hồi và hủy; phân biệt certificate, cryptographic key và connection identity; tích hợp chúng vào service catalog, runtime, workload identity và quy trình vận hành của IDP.

## 1. Ba loại tài nguyên cần quản lý riêng

Certificate, key và connection identity liên quan chặt chẽ nhưng không đồng nghĩa. Một certificate thường chứa public key và thông tin ràng buộc danh tính; private key là vật liệu bí mật dùng để chứng minh quyền sở hữu key; connection identity là danh tính mà một workload hoặc service dùng khi kết nối và được hệ thống đích authorize.

| Loại tài nguyên | Vai trò | Ví dụ | Rủi ro chính |
|---|---|---|---|
| Certificate | Ràng buộc public key với một danh tính theo trust model | TLS server certificate cho `orders-api` | Hết hạn, sai SAN, chain không tin cậy, bị revoke |
| Cryptographic key | Thực hiện ký, giải mã, mã hóa hoặc dẫn xuất key | TLS private key, signing key, data encryption key | Lộ key, dùng sai mục đích, mất key, thuật toán lỗi thời |
| Connection identity | Xác định workload/service đang kết nối | SPIFFE ID, cloud workload identity, service account | Giả mạo, scope quá rộng, token sống quá lâu, quyền không được thu hồi |

### 1.1. Quan hệ giữa ba loại tài nguyên

Trong TLS, server có certificate chứa public key. Server chứng minh quyền sở hữu private key tương ứng trong handshake. Client xác minh certificate chain, validity, hostname/SAN và trust policy. Sau khi kênh được thiết lập, ứng dụng vẫn cần authorization để quyết định client được gọi API nào.

Với mTLS, cả client và server đều trình certificate để xác thực lẫn nhau. Tuy vậy, certificate identity không tự động quyết định mọi quyền nghiệp vụ; hệ thống vẫn cần ánh xạ identity sang principal và policy.

### 1.2. Không gộp lifecycle vào một trạng thái chung

Certificate có thể được renewed trong khi private key được giữ nguyên hoặc được thay mới theo policy. Workload identity có thể tiếp tục hoạt động qua nhiều certificate version nếu mapping principal không đổi. Ngược lại, revoke một certificate không nhất thiết thu hồi mọi token hoặc session đã được cấp trước đó.

Mỗi loại tài nguyên cần trạng thái và sự kiện riêng, đồng thời có liên kết để điều phối thay đổi liên quan.

## 2. Lifecycle tổng thể và các trạng thái

Quản lý theo vòng đời nghĩa là biết tài nguyên được yêu cầu bởi ai, được tạo ở đâu, đang được workload nào dùng, khi nào cần thay mới và cách thu hồi an toàn.

### 2.1. Lifecycle tham khảo

```mermaid
flowchart TD
    A[Request and policy validation] --> B[Generate or allocate key/identity]
    B --> C[Issue certificate or credential]
    C --> D[Bind to service and workload]
    D --> E[Distribute reference and trust configuration]
    E --> F[Monitor usage, expiry and health]
    F --> G{Lifecycle event?}
    G -->|Renew/rotate| H[Create new version]
    H --> I[Deploy and verify new version]
    I --> J[Retire old version]
    J --> F
    G -->|Compromise/ownership change| K[Revoke identity/certificate/key access]
    K --> L[Contain, replace and audit]
    G -->|Service retirement| M[Revoke, archive metadata and destroy per policy]
```

### 2.2. Trạng thái certificate

| Trạng thái | Ý nghĩa |
|---|---|
| `requested` | Có yêu cầu cấp certificate |
| `pending_validation` | Đang xác minh domain, identity hoặc approval |
| `issued` | CA đã phát hành certificate |
| `deployed` | Certificate đã được cài vào endpoint/workload |
| `active` | Endpoint đang phục vụ certificate và validation đạt |
| `renewal_due` | Đến ngưỡng cần gia hạn |
| `renewing` | Đang phát hành và triển khai version mới |
| `expired` | Hết thời hạn hiệu lực |
| `revoked` | CA hoặc trust system đã đánh dấu không còn tin cậy |
| `retired` | Không còn được sử dụng và đã được gỡ khỏi consumer |

`issued` không đồng nghĩa `active`: certificate có thể đã được CA phát hành nhưng chưa được deploy, hoặc endpoint vẫn phục vụ certificate cũ.

### 2.3. Trạng thái key

Key lifecycle có thể gồm `planned`, `generated`, `active`, `rotation_pending`, `retiring`, `revoked`, `destroyed` và `compromised`. Một key có thể vẫn được giữ để decrypt dữ liệu cũ sau khi không còn được dùng để encrypt dữ liệu mới. Do đó, trạng thái key cần thể hiện mục đích và operation được phép, không chỉ một cờ enabled/disabled.

### 2.4. Trạng thái connection identity

Identity có thể là `provisioning`, `active`, `suspended`, `rotation_pending`, `revoked` hoặc `retired`. Token/session được phát hành từ identity có vòng đời riêng. Khi identity bị thu hồi, cần xác định token, certificate, session hoặc connection đã cấp trước đó sẽ mất hiệu lực khi nào.

## 3. Thiết kế certificate lifecycle

Certificate lifecycle bắt đầu từ nhu cầu xác thực và trust boundary, không chỉ từ thao tác tạo CSR. Trước khi cấp, cần xác định subject, SAN, key usage, extended key usage, CA, validity, owner và endpoint sẽ sử dụng certificate.

### 3.1. Xác định loại certificate

| Loại | Mục đích | Nội dung cần kiểm tra |
|---|---|---|
| TLS server | Client xác minh server | DNS SAN/IP SAN, EKU serverAuth, chain và validity |
| TLS client | Server xác minh client | Subject/SAN hoặc identity URI, EKU clientAuth, mapping principal |
| mTLS workload | Xác thực service-to-service hai chiều | Trust domain, workload identity, audience/policy và rotation |
| Code signing | Xác minh nguồn gốc phần mềm | Key usage, signing policy, timestamp và trust store |
| Document signing | Chứng minh nguồn ký tài liệu | Identity, key protection, validity và verification policy |
| Internal CA/intermediate | Cấp certificate cho hệ thống nội bộ | CA key protection, path length, constraints và trust distribution |

Không dùng một certificate/key cho nhiều mục đích nếu policy và cryptographic design không cho phép. Tách key usage giúp giảm hậu quả khi một credential bị lộ và làm rõ quy trình thu hồi.

### 3.2. CSR và xác minh danh tính

Certificate Signing Request (CSR) chứa public key cùng thông tin đề nghị CA cấp certificate. CSR không chứa private key. Private key nên được tạo tại nơi sử dụng hoặc trong HSM/KMS khi cần bảo vệ chặt; chỉ public key được gửi đến CA.

Trước khi ký, CA hoặc issuance service cần xác minh requester có quyền yêu cầu danh tính đó. Ví dụ, team chỉ được xin certificate cho domain/service thuộc quyền sở hữu, environment được phép và loại EKU được policy chấp nhận.

### 3.3. SAN và hostname verification

Client TLS hiện đại cần xác minh tên host với Subject Alternative Name (SAN). Không nên dựa vào Common Name như cơ chế duy nhất. Certificate server phải có DNS SAN hoặc IP SAN phù hợp với endpoint mà client kết nối.

Certificate hợp lệ về chữ ký và thời hạn nhưng thiếu SAN đúng vẫn có thể bị client từ chối. Catalog nên lưu endpoint và certificate reference để kiểm tra tính nhất quán giữa tên dịch vụ, SAN và cấu hình kết nối.

### 3.4. Trust chain

Client xác minh certificate chain từ leaf certificate qua intermediate CA đến trust anchor. Cần phân phối trust bundle đúng cách, quản lý thay đổi CA/intermediate và kiểm tra chain trên client thực tế.

Không nên tắt certificate validation hoặc dùng `insecureSkipVerify` để xử lý lỗi chain. Cần xác định CA thiếu, intermediate sai, hostname không khớp hay certificate đã hết hạn rồi sửa trust configuration.

### 3.5. Validity và issuance policy

Thời hạn certificate phụ thuộc loại certificate, CA policy và khả năng tự động renewal. Certificate có validity ngắn giúp giảm cửa sổ sử dụng nếu bị lộ nhưng yêu cầu automation và monitoring đáng tin cậy. Certificate dài hạn dễ vận hành hơn trong hệ thống cũ nhưng tăng thời gian rủi ro.

Catalog nên hiển thị `notBefore`, `notAfter`, issuer, serial/fingerprint, owner và trạng thái renewal. Không nên tự đặt validity dài hoặc ngắn chỉ vì tiện lợi; dùng policy đã được tổ chức phê duyệt.

## 4. Bảo vệ và quản lý cryptographic key

Key là tài sản có giá trị cao. Vòng đời key cần bao gồm tạo, lưu, phân quyền, sử dụng, rotate, backup/recovery nếu được phép, revoke và destroy.

### 4.1. Tạo key ở đúng ranh giới

Private key nên được tạo bằng cryptographic random generator đáng tin cậy và ở nơi có thể kiểm soát quyền truy cập. Với key quan trọng, ưu tiên HSM/KMS hoặc thiết bị bảo mật phù hợp để key không phải xuất ra dưới dạng plaintext.

Không tạo key bằng timestamp, random generator không an toàn hoặc giá trị do người dùng tự chọn. Không commit private key vào source, lưu trong catalog hoặc bake vào container image.

### 4.2. Key purpose và usage

Mỗi key cần có metadata:

- Key ID và version.
- Algorithm và key size/curve theo policy.
- Purpose: sign, encrypt, decrypt, wrap, unwrap hoặc TLS.
- Owner/service/environment.
- Storage boundary: HSM, KMS, secret manager hoặc workload.
- Allowed operations và principal được phép gọi.
- Creation time, activation time, rotation schedule và retirement state.

Không tái sử dụng cùng key cho encryption, signing và TLS chỉ để giảm số lượng key. Key purpose cần được ràng buộc trong policy và API.

### 4.3. HSM, KMS và software key store

| Nơi quản lý | Đặc điểm | Phù hợp khi |
|---|---|---|
| HSM | Key được bảo vệ trong phần cứng; operation có thể diễn ra bên trong thiết bị | Signing key, CA key hoặc key có yêu cầu bảo vệ cao |
| KMS | Quản lý key và cryptographic operations qua service API | Envelope encryption, key wrapping và tích hợp cloud workload |
| Secrets manager | Lưu secret/key material với policy, version và audit | Credential ứng dụng hoặc key cần phân phối đến workload |
| Software keystore | Key lưu trong file/store được bảo vệ bởi OS hoặc runtime | Workload có yêu cầu thấp hơn hoặc môi trường local/dev |

Lựa chọn cần xét threat model, performance, availability, backup/recovery, portability và chi phí. HSM/KMS không tự động làm mọi ứng dụng an toàn; quyền gọi `decrypt` hoặc `sign` vẫn cần scope và audit.

### 4.4. Envelope encryption

Với dữ liệu lớn, ứng dụng thường dùng data encryption key (DEK) để mã hóa dữ liệu; key encryption key (KEK) trong KMS dùng để wrap/unwrap DEK. Cách này giảm số lượng thao tác KMS trên từng byte dữ liệu và cho phép rotate KEK bằng cách rewrap DEK trong một số thiết kế.

Phải phân biệt rotate KEK với rotate DEK. Nếu chỉ rewrap DEK, ciphertext dữ liệu có thể không cần mã hóa lại. Nếu rotate DEK, dữ liệu cần được re-encrypt hoặc có cơ chế migration phù hợp. Catalog chỉ nên lưu key reference, algorithm metadata và trạng thái; không lưu plaintext DEK/KEK.

### 4.5. Backup, recovery và destruction

Không phải key nào cũng được phép export hoặc backup. Với key không thể tái tạo, cần recovery plan phù hợp, dual control và kiểm thử. Với key có thể tái tạo, cần biết dữ liệu hoặc chữ ký cũ sẽ bị ảnh hưởng thế nào khi key bị mất.

Destroy key là hành động có thể làm dữ liệu không thể giải mã hoặc chữ ký không thể xác minh theo một số mô hình. Cần kiểm tra retention, legal hold, backup và dependency trước khi destroy. Thu hồi quyền sử dụng key có thể cần thực hiện trước khi xóa vật liệu key.

## 5. Quản lý connection identity cho workload

Connection identity xác định workload hoặc service khi truy cập tài nguyên. Nó có thể được biểu diễn bằng certificate subject/SAN, SPIFFE ID, cloud workload principal, Kubernetes service account hoặc token federation.

### 5.1. Identity phải gắn với workload, không chỉ host

Một VM hoặc node có thể chạy nhiều workload. Nếu mọi workload dùng cùng identity của host, việc xâm nhập một ứng dụng có thể cho phép truy cập tài nguyên của ứng dụng khác. Nên cấp identity theo service, workload, environment và purpose.

Ví dụ identity logic:

```text
spiffe://prod.example.internal/ns/orders/sa/orders-api
```

Đây là ví dụ URI identity theo mô hình SPIFFE; trust domain và path thực tế cần được tổ chức định nghĩa. Identity không phải password và không nên được dùng như một chuỗi bí mật; nó là principal được xác minh qua trust mechanism.

### 5.2. Authentication và authorization

- Authentication trả lời: peer là ai?
- Authorization trả lời: peer được phép làm gì trên resource nào?

mTLS có thể xác thực workload identity, nhưng service đích vẫn phải map identity sang role/policy và kiểm tra quyền theo API, tenant, data scope hoặc operation. Không cấp quyền admin chỉ vì handshake thành công.

### 5.3. Short-lived credential và token audience

Credential ngắn hạn giảm cửa sổ rủi ro. Token cần có issuer, audience, subject, expiry và scope phù hợp. Token phát cho secret manager không nên được chấp nhận như token truy cập mọi API nội bộ.

Workload cần xử lý refresh trước khi token hết hạn, clock skew và lỗi identity provider. Nếu token hết hạn, ứng dụng nên lấy credential mới qua cơ chế hợp lệ thay vì fallback sang static key dài hạn.

### 5.4. Identity federation

Federation cho phép workload dùng identity từ môi trường chạy để nhận credential ở hệ thống khác mà không cần lưu secret bootstrap lâu dài. Ví dụ, cloud workload identity có thể được federation với secrets manager hoặc service account khác dựa trên issuer, subject và audience.

Trust policy phải giới hạn đúng cluster, namespace, service account, repository hoặc environment. Không chấp nhận mọi token từ cùng issuer mà không kiểm tra subject và audience.

### 5.5. Identity lifecycle

Khi service được tạo, IDP tạo identity và policy cần thiết. Khi workload đổi environment, owner hoặc runtime, policy cần được cập nhật. Khi service decommission, identity bị disable/revoke, token issuance bị chặn và các quyền downstream được thu hồi.

Identity cần owner và resource reference trong catalog để phát hiện principal không còn workload sử dụng hoặc quyền tồn tại sau khi service bị retire.

## 6. Thiết kế mTLS và trust giữa các dịch vụ

Mutual TLS (mTLS) cung cấp xác thực hai chiều và mã hóa kênh giữa client/server. Nó thường được dùng trong service-to-service communication, service mesh hoặc API nội bộ yêu cầu xác minh workload.

### 6.1. Luồng kết nối mTLS

```mermaid
sequenceDiagram
    participant C as orders-api client
    participant S as inventory-api server
    participant CA as Trust/Certificate system
    C->>CA: Obtain workload certificate
    CA-->>C: Client certificate and chain
    S->>CA: Obtain server certificate
    CA-->>S: Server certificate and chain
    C->>S: TLS ClientHello
    S-->>C: Server certificate and proof of key possession
    C->>C: Validate server chain and SAN
    C->>S: Client certificate and proof of key possession
    S->>S: Validate client chain and map identity
    S-->>C: TLS established
    C->>S: Authenticated application request
    S->>S: Authorize operation and resource scope
```

### 6.2. Trust domain và CA hierarchy

Tổ chức cần định nghĩa trust domain, root/intermediate CA, issuance boundary và cách phân phối trust bundle. Một trust domain có thể đại diện cho môi trường hoặc miền quản trị. Không nên gộp development và production vào cùng trust boundary nếu policy yêu cầu cách ly.

Root CA private key thường cần được bảo vệ nghiêm ngặt và ít được sử dụng; intermediate CA có thể thực hiện issuance thường ngày theo policy. CA hierarchy cần quy trình rotation, compromise response và trust bundle update.

### 6.3. Map certificate identity sang principal

Service đích cần xác định claim nào là identity ổn định: URI SAN, SPIFFE ID hoặc một extension được kiểm soát. Tránh map quyền chỉ dựa trên Common Name hoặc chuỗi có thể bị trùng. Mapping phải được quản lý cùng authorization policy.

### 6.4. mTLS không thay thế authorization nghiệp vụ

mTLS chứng minh peer thuộc một trust domain và có key tương ứng. Nó không tự quyết định peer được đọc customer nào, gọi API admin nào hoặc truy cập database schema nào. Ứng dụng vẫn cần authorization theo principal và resource.

### 6.5. Connection pooling và certificate rotation

Certificate mới có thể được cấp nhưng connection pool vẫn giữ TLS session hoặc kết nối lâu dài đã thiết lập bằng certificate cũ. Rotation cần xác định:

- Client và server reload certificate theo cơ chế nào.
- Kết nối mới dùng certificate version nào.
- Session resumption/ticket có ảnh hưởng đến thời gian chuyển đổi không.
- Connection pool được drain hoặc tái tạo khi nào.
- Certificate cũ được revoke sau khi consumer đã chuyển hay ngay lập tức theo incident policy.

Không coi việc file certificate đã được cập nhật là bằng chứng mọi kết nối đang dùng certificate mới.

## 7. Tích hợp lifecycle vào service catalog và IDP

Catalog cần giúp người dùng hiểu danh tính và certificate nào gắn với service, trạng thái hiện tại ra sao và ai chịu trách nhiệm. Nó chỉ giữ metadata/reference; private key và secret value được quản lý trong hệ thống chuyên dụng.

### 7.1. Metadata nên lưu

- Certificate ID, serial number và fingerprint.
- Subject, SAN, issuer, EKU và key usage.
- `notBefore`, `notAfter` và trạng thái renewal.
- Key ID/reference, algorithm và key purpose.
- Connection identity/principal và trust domain.
- Service ID, environment, owner team và endpoint.
- Workload consumer, namespace hoặc runtime reference.
- CA/secret manager/KMS reference.
- Rotation policy, runbook và audit link.

### 7.2. Dữ liệu không nên lưu trong catalog

- Private key plaintext hoặc passphrase.
- Token có thể dùng trực tiếp để truy cập service.
- Secret bootstrap dài hạn.
- HSM/KMS credential.
- Nội dung secret version.

Public certificate có thể được lưu hoặc hiển thị nếu cần, nhưng cần xem xét classification và mục đích. Private key luôn cần nằm trong boundary được bảo vệ.

### 7.3. Ví dụ catalog record

```yaml
apiVersion: platform.example.io/v1
kind: ConnectionIdentity
metadata:
  serviceId: orders-api
  environment: production
  ownerTeam: team-order-platform
spec:
  principal:
    type: spiffe
    id: spiffe://prod.example.internal/ns/orders/sa/orders-api
    trustDomain: prod.example.internal
  certificate:
    certificateRef: certref://orders-api/production/workload-mtls
    issuer: internal-workload-ca
    sanType: uri
    renewalPolicy: automatic
    notAfter: "2027-01-15T00:00:00Z"
  key:
    keyRef: keyref://orders-api/production/workload-mtls
    algorithm: ECDSA-P256
    storage: hsm-backed
    exportable: false
  authorization:
    policyRef: policyref://inventory-api/allow-orders-read
```

Ví dụ chỉ lưu reference và metadata. Giá trị key, token và credential không xuất hiện trong catalog record.

### 7.4. Service catalog liên kết tới lifecycle operation

Từ service detail, người có quyền có thể xem certificate expiry, rotation status, identity policy, consumer và lịch sử cấp phát. Hành động renew/revoke phải gọi workflow chuyên dụng có authorization và audit, không sửa trực tiếp metadata để giả lập trạng thái.

## 8. Tự động hóa issuance, renewal và distribution

IDP có thể cung cấp self-service request để cấp certificate hoặc connection identity theo profile đã được phê duyệt.

### 8.1. Issuance workflow

1. Developer hoặc provisioning workflow chọn service, environment và identity purpose.
2. IDP xác thực owner, domain/resource ownership và policy.
3. Key được tạo ở workload, agent hoặc HSM/KMS theo policy.
4. CSR hoặc identity request được gửi đến issuance service.
5. CA xác minh requester và phát certificate.
6. Certificate reference, key reference và trust bundle được cấu hình cho workload.
7. Runtime tải/reload certificate theo cơ chế hỗ trợ.
8. Health check xác minh handshake và authorization.
9. Catalog cập nhật metadata và trạng thái `active`.

### 8.2. Renewal tự động

Renewal nên bắt đầu trước thời điểm hết hạn với khoảng đệm đủ cho retry, approval và deploy. Thời điểm bắt đầu cần tính đến certificate lifetime, CA availability, workload rollout và mức độ quan trọng của service.

Renewal workflow cần theo dõi riêng:

- Request đã được tạo chưa.
- CA đã issue certificate mới chưa.
- Certificate đã được phân phối chưa.
- Workload đã reload chưa.
- Endpoint đã phục vụ certificate mới chưa.
- Client đã xác minh chain và hostname thành công chưa.
- Certificate cũ đã được retire/revoke chưa.

### 8.3. Phân phối trust bundle

Khi root/intermediate CA thay đổi, client cần trust bundle mới trước khi server chuyển sang chain mới nếu không sẽ gây lỗi handshake. Có thể dùng giai đoạn overlap: phân phối trust anchor mới, xác minh client đã cập nhật, sau đó chuyển certificate chain và cuối cùng loại bỏ CA cũ theo kế hoạch.

### 8.4. Idempotency và partial failure

Nếu certificate đã được issue nhưng bước deploy thất bại, retry không nên tạo vô hạn certificate mới. Workflow cần lưu issuance ID, serial, key reference và deployment state. Nếu catalog update thất bại, reconcile metadata từ CA/secret manager thay vì yêu cầu cấp lại key một cách mù quáng.

## 9. Rotation certificate và key không gây gián đoạn

Rotation là thay key/certificate đang sử dụng bằng version mới. Cần thiết kế thứ tự để consumer chuyển sang version mới trước khi version cũ bị thu hồi, trừ trường hợp compromise đòi hỏi revoke ngay.

### 9.1. Quy trình overlap

1. Tạo key mới theo policy.
2. Phát hành certificate mới gắn với public key mới.
3. Phân phối certificate và trust material cần thiết.
4. Cập nhật server/client hoặc workload agent.
5. Reload/restart/drain connection theo cơ chế runtime.
6. Kiểm tra handshake, SAN, chain và principal mapping.
7. Xác minh traffic mới sử dụng certificate mới.
8. Retire certificate/key cũ sau thời gian overlap.
9. Cập nhật catalog, audit và rotation status.

### 9.2. Giữ nguyên key hay tạo key mới?

Renew certificate có thể tái sử dụng key hoặc tạo key mới. Tái sử dụng key giảm thay đổi consumer nhưng kéo dài thời gian sử dụng key. Tạo key mới cải thiện crypto hygiene và hỗ trợ thay key nghi ngờ compromise, nhưng cần triển khai public key mới và có thể ảnh hưởng client pinning.

Policy cần quy định khi nào bắt buộc rekey, khi nào được reuse key và thời hạn tối đa của key. Với key compromise, chỉ renew certificate dùng lại key cũ là không đủ.

### 9.3. Client certificate pinning

Nếu client pin certificate fingerprint hoặc public key, rotation có thể làm kết nối thất bại dù certificate mới hợp lệ theo CA. Nên ưu tiên pin trust anchor hoặc public key set có overlap nếu kiến trúc cho phép, và có quy trình cập nhật pinning trước khi chuyển certificate.

### 9.4. Connection draining

Kết nối TLS đã thiết lập có thể tiếp tục sống sau khi certificate mới được cài. Cần xác định thời gian drain, max connection age và cách đóng connection pool. Đừng terminate mọi connection đồng thời nếu có thể gây gián đoạn; nhưng cũng không giữ connection cũ vô hạn khiến rotation không hoàn tất.

## 10. Revocation, compromise và incident response

Khi private key hoặc credential bị nghi ngờ lộ, cần containment và thay thế theo mức độ rủi ro. Revoke certificate không đảm bảo mọi client lập tức ngừng tin cậy nếu chúng không kiểm tra revocation hoặc cache trust status.

### 10.1. Certificate revocation

CA có thể công bố trạng thái revoke qua CRL hoặc OCSP tùy hệ thống và loại certificate. Một số workload nội bộ dựa vào certificate lifetime ngắn và trust bundle/identity control thay vì kiểm tra OCSP cho mọi handshake. Cần biết client thực tế áp dụng cơ chế nào.

### 10.2. Khi key bị compromise

- Xác định key ID, certificate serial/fingerprint, service và consumer.
- Chặn issuance hoặc operation dùng key bị ảnh hưởng.
- Revoke certificate/identity theo incident policy.
- Tạo key mới trong boundary an toàn.
- Issue certificate/credential mới và cập nhật workload.
- Kiểm tra log/audit để xác định truy cập bất thường.
- Cập nhật trust policy, allowlist hoặc dependent service nếu cần.
- Theo dõi các consumer chưa chuyển sang identity mới.

### 10.3. Phân biệt revoke certificate và revoke identity

Revoke certificate làm certificate đó không còn được trust theo cơ chế được hỗ trợ. Revoke identity cần chặn việc principal tiếp tục nhận token hoặc truy cập resource. Nếu certificate chỉ là một phương thức chứng minh identity, có thể cần vô hiệu hóa cả mapping hoặc policy để tránh principal nhận credential mới ngay sau khi certificate cũ bị revoke.

### 10.4. Emergency rotation

Emergency rotation có thể bỏ qua overlap nếu rủi ro compromise cao. Khi đó cần chuẩn bị ảnh hưởng availability, xác định consumer, cập nhật trust và phối hợp thời điểm. IDP nên hỗ trợ workflow có owner, incident ID, approval/break-glass, trạng thái từng consumer và xác minh hoàn tất.

## 11. Trust store và certificate distribution

Trust store là tập CA certificate hoặc trust anchor mà client dùng để xác minh chain. Quản lý trust store quan trọng không kém việc cấp leaf certificate.

### 11.1. Phân phối trust anchor

Trust bundle có thể được phân phối qua base image, runtime configuration, service mesh, OS trust store hoặc một agent. Cần xác định nguồn có thẩm quyền, version và cách reload.

### 11.2. CA rollover

Khi thay root/intermediate CA, quy trình an toàn thường có overlap:

1. Phân phối trust bundle chứa CA mới cùng CA cũ.
2. Xác minh các client quan trọng đã nhận trust bundle mới.
3. Bắt đầu issue certificate chain mới.
4. Theo dõi handshake và lỗi trust.
5. Ngừng issue bằng CA cũ.
6. Chỉ loại CA cũ sau khi consumer đã chuyển và policy cho phép.

Nếu xóa CA cũ quá sớm, client chưa cập nhật có thể mất kết nối. Nếu giữ CA cũ quá lâu sau compromise, trust boundary vẫn còn rủi ro.

### 11.3. Certificate transparency và inventory

Với certificate public-facing, certificate transparency logs có thể giúp phát hiện certificate được issue ngoài dự kiến. Với certificate nội bộ, inventory tập trung giúp tìm certificate sắp hết hạn, SAN bất thường hoặc owner không rõ. Không đưa private key vào inventory.

## 12. Authorization cho kết nối service-to-service

Sau khi xác thực certificate hoặc workload identity, hệ thống đích cần áp dụng authorization. Nên xây dựng policy dựa trên principal ổn định, service relationship và operation scope.

### 12.1. Policy dimensions

- Source principal/workload identity.
- Destination service và environment.
- Operation/API method.
- Resource/tenant/data scope.
- Network zone hoặc trust domain nếu cần.
- Token/certificate claims được xác minh.
- Time, risk và approval condition cho thao tác đặc biệt.

### 12.2. Ví dụ policy logic

```yaml
policy:
  id: inventory-read-from-orders
  effect: allow
  when:
    sourceIdentity: spiffe://prod.example.internal/ns/orders/sa/orders-api
    destinationService: inventory-api
    environment: production
  permissions:
    - inventory.items.read
  constraints:
    tenantScope: orders-owned
    requireMutualTLS: true
    maxCredentialAge: 15m
```

Đây là policy minh họa, không phải cú pháp của một authorization engine cụ thể. `maxCredentialAge` và các claim cần được đánh giá theo semantics thực tế của identity provider.

### 12.3. Không dựa riêng vào network location

Việc hai service nằm cùng VPC, cluster hoặc subnet không đủ để xác minh danh tính. Network policy là một lớp bảo vệ bổ sung; authorization vẫn nên dựa trên identity và operation scope.

### 12.4. Kiểm tra cả identity lẫn resource ownership

Một service có thể có identity hợp lệ nhưng không còn thuộc owner hoặc environment được phép. Policy cần cập nhật khi team chuyển quyền sở hữu, service được clone sang environment khác hoặc workload bị decommission.

## 13. Certificate/key/identity cho các môi trường khác nhau

Development, staging và production cần trust boundary, principal và quyền phù hợp. Không nên dùng chung private key hoặc client certificate giữa mọi môi trường.

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Identity | Developer/local hoặc workload dev | Workload staging | Workload production |
| Trust domain | Tách biệt hoặc scope riêng | Tách biệt theo policy | Trust boundary được kiểm soát chặt |
| Certificate | Có thể dùng certificate ngắn hạn/dev CA | CA/profile gần production | Issuance policy và audit nghiêm ngặt |
| Key storage | Local protected store hoặc managed service | KMS/secret manager theo policy | HSM/KMS hoặc key boundary được phê duyệt |
| Secret access | Synthetic/limited credential | Scoped non-production secret | Least privilege và access review |
| Approval | Thường tự động | Theo criticality | Theo change/security policy |
| Audit | Theo yêu cầu phát triển | Đầy đủ cho release | Đầy đủ, retention theo policy |

Việc dùng cùng CA root không tự động có nghĩa các môi trường có cùng quyền. Cần xem xét trust domain, issuance constraints, principal mapping và authorization. Tách trust boundary có thể giảm khả năng credential từ dev được dùng ở production.

## 14. Quan sát và cảnh báo lifecycle

Certificate/key/identity cần được đưa vào inventory và telemetry. Nếu chỉ phát hiện khi handshake thất bại hoặc secret hết hạn, quy trình vận hành đã phản ứng quá muộn.

### 14.1. Chỉ số certificate

- Số certificate còn hiệu lực và sắp hết hạn theo ngưỡng.
- Renewal success rate và renewal lead time.
- Số certificate đã issue nhưng chưa deploy.
- Số endpoint vẫn phục vụ certificate version cũ.
- Handshake failure theo reason: expired, SAN mismatch, unknown CA, revoked.
- Certificate không có owner hoặc service reference.

### 14.2. Chỉ số key

- Key theo algorithm/purpose/storage boundary.
- Key rotation overdue và key không còn consumer.
- Số key operation denied hoặc bất thường.
- Key compromise/revocation event.
- Key không có owner hoặc không có rotation/recovery policy.

Không thu thập key material hoặc plaintext trong metrics/logs. Chỉ dùng key ID/reference và operation metadata.

### 14.3. Chỉ số identity/kết nối

- Token issuance/refresh success và latency.
- Identity access denied theo principal/destination.
- Credential age và số token quá hạn.
- mTLS handshake success/failure.
- Service-to-service authorization denial.
- Identity còn active sau khi service retired.

### 14.4. Alert theo thời hạn và owner

Alert certificate sắp hết hạn cần có certificate ID, service owner, endpoint, issuer, expiry và renewal runbook. Alert identity không còn owner cần route đến platform/security team. Alert rotation thất bại cần phân biệt issuance, distribution, reload và verification để người trực biết bước đang bị kẹt.

## 15. Kiểm thử và xác minh trước khi đưa vào golden path

Tích hợp certificate/key/identity cần được kiểm tra cả happy path và failure path.

### 15.1. Certificate tests

- SAN khớp endpoint và hostname verification thành công.
- Chain đầy đủ và trust bundle đúng.
- EKU/key usage phù hợp với vai trò client/server.
- Certificate hết hạn hoặc revoked bị từ chối theo policy.
- Renewal tạo version mới và workload reload thành công.
- CA rollover có overlap và không làm client mất trust.
- Endpoint thực tế phục vụ certificate mới sau rotation.

### 15.2. Key tests

- Key được tạo trong storage boundary đúng policy.
- Workload chỉ được gọi operation được phép.
- Key không exportable khi yêu cầu.
- Rotation và rewrap/re-encryption được phân biệt đúng.
- Backup/recovery được kiểm thử theo policy.
- Revoke/destroy không làm mất dữ liệu còn cần giữ.

### 15.3. Identity tests

- Workload identity đúng subject, issuer, audience và expiry.
- Token từ development không truy cập được production.
- Identity không thuộc service/namespace được từ chối.
- Authorization scope giới hạn đúng operation và resource.
- Identity bị revoke không thể nhận credential mới.
- Token/session cũ được xử lý theo revocation semantics đã định nghĩa.

### 15.4. Failure injection

Mô phỏng CA unavailable, secret manager timeout, renewal race, workload restart, trust bundle chưa cập nhật, connection pool giữ certificate cũ và identity provider lỗi. Kiểm tra workflow có retry, cảnh báo, trạng thái `pending/manual intervention` và không tạo certificate/key trùng ngoài kiểm soát.

## 16. Ví dụ end-to-end: cấp mTLS identity cho orders-api

Giả sử `orders-api` cần gọi `inventory-api` trong production bằng mTLS. IDP cần cấp workload identity, certificate và authorization policy.

### 16.1. Request ở cấp sản phẩm

```yaml
apiVersion: platform.example.io/v1
kind: ConnectionIdentityRequest
metadata:
  requestId: req-orders-mtls-1042
spec:
  serviceId: orders-api
  environment: production
  identityPurpose: service-to-service-mtls
  trustDomain: prod.example.internal
  destinationServices:
    - inventory-api
  permissions:
    - inventory.items.read
```

Developer yêu cầu capability kết nối và quyền nghiệp vụ cần thiết. Họ không tự chọn CA admin, private key path hoặc credential dùng chung.

### 16.2. Provisioning

1. IDP xác thực owner, environment và entitlement.
2. Identity service cấp principal ổn định cho workload.
3. Key được tạo trong workload agent hoặc HSM/KMS theo policy.
4. CSR được gửi đến internal workload CA.
5. CA xác minh requester và issue client certificate với URI SAN phù hợp.
6. Trust bundle được phân phối cho client/server.
7. Authorization policy cho phép identity `orders-api` gọi đúng operation đọc inventory.
8. Runtime nhận certificate reference và cấu hình mTLS.
9. Health check thực hiện handshake và kiểm tra authorization.
10. Catalog lưu identity/certificate/key references, expiry, owner và rotation policy.

### 16.3. Kết quả catalog

Catalog hiển thị principal, certificate serial/fingerprint, issuer, expiry, key reference, trust domain, policy reference và trạng thái `active`. Private key và token không xuất hiện trong response.

### 16.4. Rotation định kỳ

Trước expiry, workflow tạo key/certificate mới, phân phối trust/configuration, reload workload và xác minh handshake. Sau khi traffic dùng certificate mới, version cũ được retire theo overlap policy. Catalog cập nhật version và trạng thái rotation.

### 16.5. Khi workload bị decommission

IDP thu hồi identity issuance, certificate hoặc trust mapping theo policy, xóa authorization binding, thu hồi quyền key operation và cập nhật catalog lifecycle. Audit giữ lại bằng chứng cần thiết nhưng không giữ private key plaintext.

## 17. Những sai lầm thường gặp

- **Coi certificate, key và identity là một tài nguyên:** renewal certificate không tự động rotate private key hoặc revoke principal. Quản lý từng lifecycle và quan hệ giữa chúng.
- **Chỉ kiểm tra certificate đã issue:** endpoint có thể vẫn phục vụ certificate cũ. Xác minh certificate thực tế và handshake.
- **Dựa vào Common Name thay vì SAN:** hostname verification có thể thất bại hoặc mapping identity không ổn định. Dùng SAN và policy rõ.
- **Tắt TLS verification để khắc phục lỗi:** làm mất khả năng xác minh peer. Sửa chain, trust bundle, SAN hoặc clock.
- **Dùng một key cho nhiều mục đích:** tăng blast radius và làm rotation phức tạp. Tách key theo purpose.
- **Để private key trong catalog, image hoặc source:** tạo bản sao khó thu hồi. Dùng HSM/KMS/secret manager và reference.
- **Chỉ rotate certificate nhưng giữ key đã compromise:** không loại bỏ rủi ro private key bị lộ. Tạo key mới và cập nhật trust.
- **Revoke certificate nhưng giữ identity policy:** workload có thể nhận certificate/token mới ngay. Thu hồi cả issuance/mapping khi cần.
- **Không tính đến connection pool:** kết nối cũ tiếp tục tồn tại sau rotation. Drain/recycle theo policy.
- **Dùng chung identity giữa dev và production:** credential dev có thể vượt trust boundary. Tách principal và policy theo environment.
- **Coi mTLS là authorization đầy đủ:** xác thực peer không quyết định quyền nghiệp vụ. Áp dụng policy theo operation và resource.
- **Không có inventory và owner:** certificate hết hạn hoặc identity mồ côi không được phát hiện. Đồng bộ metadata vào catalog.
- **Xóa key ngay khi retire certificate:** có thể làm mất khả năng decrypt hoặc verify dữ liệu cũ. Kiểm tra retention và key usage trước destroy.

## 18. Checklist quản lý certificate, key và connection identity

Trước khi đưa một capability vào golden path, hãy xác nhận:

- [ ] Certificate, key và connection identity có model và lifecycle riêng.
- [ ] Mỗi tài nguyên có service ID, environment, owner và purpose rõ ràng.
- [ ] Issuance policy xác minh requester, domain, SAN, EKU và trust boundary.
- [ ] Private key được tạo/lưu trong boundary phù hợp; không xuất hoặc commit ngoài policy.
- [ ] Key có algorithm, purpose, allowed operations và rotation/recovery policy.
- [ ] Workload identity có subject, issuer, audience, expiry và scope rõ.
- [ ] Authentication tách biệt với authorization nghiệp vụ.
- [ ] mTLS client/server validation và trust bundle được kiểm thử.
- [ ] Catalog chỉ lưu metadata và reference, không lưu private key hoặc token.
- [ ] Renewal/rotation có overlap, reload, connection draining và verification.
- [ ] Revocation xử lý cả certificate, identity mapping, token/session và quyền downstream khi cần.
- [ ] CA rollover có kế hoạch phân phối trust bundle và gỡ CA cũ.
- [ ] Key destruction xem xét retention, decrypt/verify dependency và recovery.
- [ ] CI/runtime có identity riêng; development và production được tách trust boundary.
- [ ] Audit ghi principal, resource, operation và result nhưng không ghi key material.
- [ ] Inventory theo dõi expiry, owner, rotation status và orphaned identity.
- [ ] Có runbook cho renewal failure, CA outage, key compromise và identity revocation.
- [ ] Có kiểm thử SAN, chain, rotation, token expiry, access denial và failure injection.

Quản lý chứng chỉ, khóa và danh tính kết nối theo vòng đời giúp IDP cung cấp kết nối tin cậy như một năng lực nền tảng có thể tự phục vụ. Certificate chứng minh danh tính theo trust model; key thực hiện operation mật mã trong boundary được bảo vệ; connection identity xác định workload và được authorization theo scope. Khi các tài nguyên này có owner, reference, policy, rotation, revocation, audit và telemetry rõ ràng, nhóm ứng dụng có thể kết nối an toàn mà không phải tự quản lý credential dài hạn hoặc xử lý certificate hết hạn bằng thao tác thủ công trong production.
