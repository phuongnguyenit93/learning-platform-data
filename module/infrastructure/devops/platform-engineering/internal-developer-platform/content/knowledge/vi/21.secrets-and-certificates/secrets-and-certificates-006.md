# Quản lý chứng chỉ, khóa và danh tính kết nối theo vòng đời

## 1. Chứng chỉ, khóa và danh tính kết nối là tài sản có vòng đời

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Một ứng dụng mới có thể được tạo từ software template, đăng ký trong service catalog, cấp database, thiết lập secret binding và triển khai qua self-service API. Để các dịch vụ giao tiếp an toàn, nền tảng còn phải quản lý **chứng chỉ số, khóa mật mã và danh tính kết nối** trong suốt vòng đời.

Hãy xét một dịch vụ **orders-api** gọi một dịch vụ payments qua HTTPS và kết nối PostgreSQL. Nó có thể cần:

- Một danh tính workload để chứng minh đây là orders-api staging.
- Một certificate server TLS nếu dịch vụ nhận kết nối HTTPS.
- Một certificate client mTLS nếu đối tác hoặc dịch vụ đích yêu cầu xác thực hai chiều.
- Private key tương ứng, cần được bảo vệ và sử dụng đúng phạm vi.
- CA/trust bundle để xác minh danh tính peer.
- Database credential hoặc token riêng cho kết nối dữ liệu.
- Quy trình gia hạn, xoay khóa, thu hồi và xác minh mọi replica đã chuyển phiên bản.

Những tài sản này có quan hệ nhưng không đồng nhất. **Certificate** là một chứng thư ràng buộc public key với một danh tính và được issuer ký. **Private key** là vật liệu mật dùng để chứng minh quyền sở hữu key hoặc thực hiện thao tác mật mã. **Workload identity** xác định một workload trong một trust domain. **Connection identity** là danh tính mà peer nhìn thấy trong một kết nối cụ thể, có thể được chứng minh bằng certificate, token hoặc cơ chế khác.

Một certificate được cấp thành công không bảo đảm ứng dụng đang dùng nó. Một private key được lưu trong HSM không tự bảo đảm quyền gọi ký đúng. Một workload có identity hợp lệ cũng không tự động được quyền gọi mọi dịch vụ. Quản lý vòng đời phải nối **issuance, distribution, trust, use, renewal, rotation, revocation và retirement** với owner, policy và bằng chứng ở runtime.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt certificate, public/private key, CA, trust bundle, workload identity và connection identity.
2. Thiết kế inventory và ownership cho chứng chỉ/khóa theo service, environment và mục đích.
3. Mô tả PKI hierarchy, certificate profile, CSR, SAN, key usage và trust chain.
4. Chọn cách tạo, lưu và sử dụng khóa phù hợp với workload, KMS/HSM và runtime.
5. Tự động hóa issuance, renewal, rotation, revocation và kiểm tra kết nối.
6. Giải thích TLS/mTLS handshake và các điều kiện xác minh peer.
7. Xử lý certificate expiry, key compromise, CA rollover và outage.
8. Đưa lifecycle vào service catalog, template, self-service API, observability và SLO của IDP.

## 2. Phân biệt tài sản mật mã và danh tính

### 2.1. Certificate không phải private key

| Thành phần | Nội dung | Có được công khai? | Cách quản lý |
| --- | --- | --- | --- |
| **Public key** | Thành phần công khai của cặp khóa | Thường có thể phân phối | Gắn với certificate/identity và thuật toán |
| **Private key** | Thành phần bí mật dùng ký hoặc giải mã tùy thuật toán | Không | Keystore, workload secret store, KMS/HSM; quyền sử dụng hẹp |
| **X.509 certificate** | Public key, subject/SAN, issuer, validity, extensions và chữ ký CA | Có thể phân phối theo mục đích | Inventory, validation, renewal, revoke |
| **CSR** | Yêu cầu chứng chỉ, public key và thông tin subject/SAN do requester đề xuất | Không phải secret theo mặc định | Kiểm ownership và profile trước khi ký |
| **CA certificate** | Public certificate của CA, dùng xác minh chain | Thường phân phối cho trust store | Quản lý trust anchor và rollover |
| **CA private signing key** | Khóa ký chứng chỉ | Tuyệt đối không xuất bừa bãi | HSM/CA boundary và dual control phù hợp |
| **Trust bundle** | Tập CA certificates được client tin | Có thể phân phối, nhưng thay đổi có ảnh hưởng lớn | Versioning, review, rollout và rollback |
| **Key handle/reference** | Định danh key trong KMS/HSM | Có thể lưu theo quyền | Không tự cấp quyền; authorization riêng cho crypto operation |
| **Workload identity** | Danh tính workload được runtime xác thực | Metadata theo quyền | Identity provider/broker, trust domain, audience và TTL |

Certificate X.509 thường không chứa private key. Tuy vậy, file bundle như **PKCS#12/PFX** có thể chứa cả certificate và private key; một PEM file cũng có thể chứa private key. Phải phân loại theo nội dung thật, không theo tên file hoặc phần mở rộng.

### 2.2. Danh tính kết nối là kết quả của trust

Trong TLS, server thường chứng minh danh tính với client bằng certificate. Trong **mutual TLS (mTLS)**, client cũng trình certificate để server xác thực. Peer không nên tin chỉ vì certificate tồn tại hoặc được ký bởi một CA bất kỳ; nó cần kiểm:

- Chain dẫn tới trust anchor được cấu hình.
- Thời hạn certificate.
- Tên server/hostname hoặc SAN phù hợp.
- Key usage/extended key usage phù hợp vai trò.
- Chính sách revocation hoặc trạng thái hiệu lực theo mô hình triển khai.
- Danh tính/claims được phép gọi tài nguyên trong authorization layer.

**TLS authentication không đồng nghĩa authorization ứng dụng.** Một client certificate có thể chứng minh client là payments-worker, nhưng policy vẫn phải quyết định workload đó được gọi endpoint hoặc thao tác nào.

### 2.3. Workload identity khác service name trong catalog

Service catalog có thể lưu service_id là orders-api, nhưng chuỗi này chỉ là metadata. Runtime identity phải được cấp hoặc xác minh bởi một nguồn tin cậy, chẳng hạn:

- Cloud workload identity federation.
- Kubernetes service account được liên kết với identity provider.
- SPIFFE/SPIRE hoặc một workload identity broker.
- Certificate-based workload identity theo trust domain nội bộ.

Không tin header X-Service-Name do client tự gửi nếu không có bằng chứng xác thực. IDP có thể dùng service catalog để tra owner/policy, nhưng **principal phải được xác thực độc lập**.

### 2.4. Một tài sản có nhiều identity context

Một dịch vụ có thể có:

- Identity của repository/pipeline.
- Identity của workload khi chạy.
- Identity của service ở tầng ứng dụng.
- Identity TLS server khi nhận kết nối.
- Identity TLS client khi gọi dịch vụ khác.
- Identity của database user.

Không nên gộp tất cả thành một certificate hoặc một service account có quyền rộng. Tách identity theo mục đích giúp giới hạn blast radius và thu hồi từng đường kết nối khi có sự cố.

## 3. PKI và trust hierarchy

**Public Key Infrastructure (PKI)** là tập hợp chính sách, tổ chức, quy trình và hệ thống mật mã để tạo, phát hành, phân phối, xác minh, gia hạn và thu hồi chứng chỉ. Một IDP có thể tích hợp PKI nội bộ, public CA hoặc certificate service của cloud, nhưng vẫn cần quy định rõ **ai được yêu cầu loại certificate nào và ai có quyền sử dụng key**.

### 3.1. Root CA, intermediate CA và issuer

Mô hình phân cấp phổ biến:

~~~mermaid
flowchart TD
    R[Offline Root CA / Trust Anchor] --> I1[Intermediate CA - Production]
    R --> I2[Intermediate CA - Non-production]
    I1 --> S1[Service TLS Issuer]
    I1 --> C1[Workload mTLS Issuer]
    I2 --> S2[Staging Issuer]
    S1 --> A[orders-api production certificate]
    C1 --> B[payments-worker production certificate]
    S2 --> D[orders-api staging certificate]
~~~

Root CA thường được bảo vệ nghiêm ngặt, ít khi trực tiếp ký leaf certificate. Intermediate CA tách môi trường hoặc mục đích, giảm ảnh hưởng nếu một issuer bị compromise. Một hierarchy thực tế có thể phức tạp hơn và cần trust path phù hợp với client.

### 3.2. Trust anchor và certificate chain

Một certificate leaf thường được xác minh qua intermediate certificate tới trust anchor đã cài trong client. Việc phân phối chain phải đúng thứ tự và đúng CA; một chain hợp lệ về chữ ký vẫn có thể bị từ chối nếu:

- Trust anchor không nằm trong trust store.
- Issuer/intermediate bị thiếu hoặc không đúng.
- Certificate hết hạn hoặc chưa đến thời điểm hiệu lực.
- SAN không khớp hostname hoặc service identity.
- Key usage/EKU không phù hợp client/server.
- Algorithm/key size không được policy chấp nhận.
- Revocation status bị đánh giá không đạt theo policy.

### 3.3. Tách trust domain và môi trường

Không nên để certificate staging được chấp nhận như production identity nếu hai môi trường cần ranh giới độc lập. Có thể tách:

- Trust domain/issuer cho development và staging.
- Issuer/profile production với điều kiện review cao hơn.
- Certificate purpose: server TLS, client mTLS, signing, device identity.
- Namespace/cluster/account hoặc tenant.
- Allowed SAN patterns và thời hạn.

Một CA dùng chung có thể vẫn phục vụ nhiều môi trường nếu policy, name constraints, issuer profile và authorization được thiết kế chặt. Nhưng chỉ đổi tên alias staging/prod trong catalog không tạo ra ranh giới cryptographic.

### 3.4. Trust bundle là tài sản cần lifecycle riêng

Client cần trust bundle để xác minh peer. Khi thêm hoặc loại CA, có thể ảnh hưởng nhiều dịch vụ cùng lúc. Vì vậy trust bundle cần:

- Owner và nguồn phát hành rõ.
- Version, checksum/fingerprint và lịch sử thay đổi.
- Kiểm chứng chain tương thích trước rollout.
- Phân phối tới client/cluster/agent theo cohort.
- Theo dõi client nào đã nhận version mới.
- Kế hoạch overlap và rollback khi CA rollover.

Không thay trust anchor toàn bộ tổ chức bằng một thay đổi manifest không có đánh giá blast radius. Thay trust bundle có thể gây outage hoặc mở rộng trust nếu CA ngoài dự kiến được thêm vào.

## 4. Certificate profile: xác định certificate được phép đại diện cho điều gì

**Certificate profile** là tập quy tắc cho loại chứng chỉ: subject/SAN, key algorithm, key usage, extended key usage, TTL, issuer, name constraints và điều kiện phê duyệt.

### 4.1. Những trường quan trọng

| Trường/extension | Ý nghĩa | Cần kiểm |
| --- | --- | --- |
| Subject | Danh tính được ghi trong certificate | Không dùng làm căn cứ duy nhất nếu SAN là chuẩn xác minh |
| Subject Alternative Name (SAN) | DNS/IP/URI/other names được chứng thực | Requester có quyền sở hữu/được đại diện cho SAN |
| Issuer | CA phát hành | Nằm trong trust path được phép |
| Not Before/Not After | Khoảng thời gian hiệu lực | TTL phù hợp profile và renewal window |
| Key Usage | Hoạt động mật mã được phép | Digital signature, key encipherment, key agreement... theo thuật toán/mục đích |
| Extended Key Usage (EKU) | Mục đích TLS client/server hoặc usage khác | Không cấp usage rộng hơn nhu cầu |
| Basic Constraints | CA hay end-entity | Leaf certificate không được có quyền CA |
| Signature algorithm | Thuật toán CA dùng ký | Phù hợp crypto policy |
| Public key algorithm/size | Thuật toán và kích thước public key | Phù hợp yêu cầu hiện hành |

### 4.2. SAN là điểm kiểm soát danh tính quan trọng

Với TLS server, client thường xác minh hostname theo SAN DNS/IP. Với workload mTLS, SAN URI có thể biểu diễn identity trong một trust domain, tùy hệ thống. Người yêu cầu certificate không được tự chọn SAN bất kỳ rồi nhận certificate từ issuer có quyền rộng.

Ví dụ profile minh họa:

~~~yaml
profile: internal-service-mtls
issuer: workload-intermediate-production
subject_alt_names:
  uri_prefix: spiffe://corp.example/ns/
  allowed_namespace: orders
key:
  algorithm: ECDSA
  curve: P-256
usage:
  extended_key_usage:
    - clientAuth
validity:
  maximum_ttl: 24h
approval:
  mode: owner_and_policy
~~~

Đây là ví dụ chính sách, không phải cấu hình CA cụ thể. Giá trị trust domain, key algorithm, TTL và SAN phải theo crypto policy của tổ chức.

### 4.3. Không cấp certificate với quyền sử dụng quá rộng

Một certificate có cả clientAuth và serverAuth, wildcard SAN hoặc thời hạn quá dài có thể tăng blast radius. Nếu service chỉ cần client mTLS, profile nên giới hạn usage đó. Nếu một workload có nhiều endpoint, cân nhắc certificate riêng theo identity/purpose thay vì wildcard quá rộng.

### 4.4. CSR là yêu cầu, không phải sự thật đã được xác minh

Certificate Signing Request (CSR) mang public key và thông tin subject/SAN do requester đề xuất. Issuer cần kiểm:

- Principal gửi CSR là ai.
- Service/owner nào được phép yêu cầu.
- SAN có nằm trong phạm vi sở hữu hay không.
- Profile và environment có cho phép không.
- Public key và thuật toán có đáp ứng policy không.
- Approval có ràng buộc target và thời hạn không.

Không ký nguyên CSR chỉ vì chữ ký CSR hợp lệ. Chữ ký chứng minh requester có private key tương ứng với public key trong CSR, **không chứng minh requester sở hữu hostname hoặc service identity được yêu cầu**.

## 5. Tạo và bảo vệ khóa riêng

Private key là tài sản cần được bảo vệ ở mức cao hơn certificate công khai. Cách tạo và nơi giữ key quyết định liệu hệ thống có thể bảo đảm key không bị sao chép, dùng sai hoặc tồn tại lâu hơn workload hay không.

### 5.1. Tạo khóa ở nơi phù hợp

Các lựa chọn thường gặp:

| Cách tạo | Khi phù hợp | Rủi ro/điều cần kiểm |
| --- | --- | --- |
| **Trong workload hoặc host** | Workload cần giữ private key cục bộ và môi trường có bảo vệ phù hợp | Memory, filesystem, backup, image, crash dump và quyền operator |
| **Trong agent/sidecar** | Agent được tin cậy tạo key/CSR và chuyển key vào keystore/runtime | Agent identity, socket permissions, volume, lifecycle và compromise boundary |
| **KMS/HSM tạo key** | Key cần không export hoặc dùng cho signing/crypto operations | API authorization, key policy, region/availability và audit |
| **External CA/managed PKI** | Tổ chức dùng issuer dịch vụ và cần tự động hóa issuance | Trust, requester auth, API credentials, CA policy và service dependency |

Không có một phương án tối ưu cho mọi key. Một certificate server TLS có thể cần private key được nạp vào proxy; một signing key có thể phù hợp hơn khi giữ trong HSM và chỉ expose thao tác ký. Phải xét **thuật toán, latency, availability, exportability, runtime support và threat model**.

### 5.2. Nguyên tắc key generation

- Dùng cryptographically secure random number generator của nền tảng đáng tin cậy.
- Chọn algorithm/key size/curve theo crypto policy và khả năng tương thích.
- Không tạo private key từ password hoặc chuỗi dễ đoán.
- Không dùng chung một private key cho nhiều workload không cùng trust boundary.
- Tránh sinh key trong build stage rồi đóng gói vào image.
- Giới hạn quyền đọc file/keystore và quyền gọi key operation.
- Có quy trình backup/recovery nếu loại key và policy cho phép; không tự sao chép mọi key vào backup.
- Lưu metadata về key owner, purpose, algorithm, creation time và rotation state.

### 5.3. Private key có thể không export được

KMS/HSM có thể giữ private key và chỉ cho phép workload gọi một operation như sign, decrypt hoặc key agreement. Cách này giảm nguy cơ lộ raw key, nhưng **không loại bỏ quyền sử dụng key**.

Nếu một principal có thể ký bất kỳ payload nào bằng signing key production, nó có thể tạo token/artifact/chữ ký giả hợp lệ mà không cần đọc private key. Vì vậy phải giới hạn:

- Principal nào được gọi operation.
- Operation type, key ID và algorithm.
- Payload/digest hoặc context nếu dịch vụ hỗ trợ ràng buộc.
- Environment và artifact/release scope.
- Quota/rate limit, approval và audit.

### 5.4. Không đưa private key vào nơi chỉ cần metadata

Không lưu key material trong:

- Service catalog và template parameters.
- Git repository, pull request, Helm values và deployment manifests.
- Dockerfile, image layer, build cache và artifact.
- CI job outputs, environment dump và workflow history.
- Logs, traces, metrics, support ticket hoặc notification.

Nếu một ứng dụng cần private key lúc runtime, dùng keystore hoặc secret delivery có kiểm soát. Nếu chỉ cần ký, cân nhắc crypto operation qua KMS/HSM thay vì export key.

## 6. Lưu trữ và sử dụng khóa: KMS, HSM, keystore và runtime

### 6.1. Chọn nơi giữ key theo nhu cầu

| Nơi giữ | Cách dùng | Kiểm soát cần có |
| --- | --- | --- |
| OS keystore/TPM | Khóa gắn với host hoặc thiết bị | Host admin, hardware trust, backup/recovery |
| Container/Pod volume | Key file được mount vào runtime | Volume permissions, node isolation, rotation và cleanup |
| Secret manager | Quản lý private key như secret có lifecycle | Workload identity, read scope, TTL, audit |
| Cloud KMS | Key handle và crypto APIs | IAM key policy, service identity, region/availability |
| HSM | Key được bảo vệ trong phần cứng | Operator roles, quorum/dual control, backup ceremony |
| Service mesh identity agent | Cấp certificate ngắn hạn cho workload | Agent trust, workload attestation, socket/file access |

Không chọn HSM chỉ vì nghe có vẻ an toàn hơn. Nếu ứng dụng cần handshake TLS ở tốc độ cao, cần hiểu cách HSM/engine tích hợp, latency và HA. Nếu chọn file key, phải kiểm soát node/Pod và khả năng copy.

### 6.2. Tách quyền quản lý key khỏi quyền sử dụng key

Một số action nên được phân biệt:

- key:create/generate.
- key:read/export nếu được phép.
- key:use/sign/decrypt.
- key:rotate/version.
- key:disable/revoke/delete.
- policy:edit và key:admin.

Người vận hành một service có thể được quyền yêu cầu certificate hoặc xem trạng thái, nhưng không nhất thiết được export private key. Workload có thể được quyền dùng một key để ký một loại payload, nhưng không được đổi key policy hoặc tạo key mới.

### 6.3. KMS/HSM có dependency vận hành

Nếu workload cần KMS mỗi request, outage hoặc rate limit có thể ảnh hưởng trực tiếp đến ứng dụng. Cần thiết kế:

- Multi-zone/region strategy phù hợp với key semantics và quy định dữ liệu.
- Quota/rate limit và latency budget.
- Retry/backoff và circuit breaker.
- Cache public certificate/chain khi hợp lệ; không cache private key tùy tiện.
- Quy trình khi key disabled/revoked.
- Backup/recovery và kiểm thử restore/availability theo loại key.

Không tự tạo fallback bằng cách xuất private key sang file plaintext chỉ vì KMS không sẵn sàng. Cần có kiến trúc HA/DR và decision record trước.

### 6.4. File permission và runtime hardening

Nếu private key cần tồn tại ở file:

- Chỉ process/UID cần dùng mới đọc được.
- Directory/volume không được mount rộng cho container không liên quan.
- Không lưu vào writable layer của container nếu không cần.
- Hạn chế exec/debug/node access.
- Tránh dump environment, filesystem và memory trong hỗ trợ thường ngày.
- Có cơ chế reload/reopen key khi rotation.
- Xử lý file cũ, volume snapshot và node cache theo policy.

Permission kiểu 0600 chỉ là một phần; cần xem ai kiểm soát owner, node, container runtime, CSI driver và backup.

## 7. Cấp phát certificate tự động

Một IDP có thể cung cấp hành trình certificate qua portal, CLI hoặc template. Developer khai báo **mục đích và danh tính cần chứng thực**; hệ thống kiểm ownership/policy, tạo key/CSR theo profile và yêu cầu issuer cấp certificate.

### 7.1. Hành trình issuance chuẩn

~~~mermaid
sequenceDiagram
    participant Dev as Developer / Service Owner
    participant IDP as IDP Self-service API
    participant IAM as Identity and Policy
    participant Agent as Workload Key Agent
    participant CA as PKI Issuer
    participant Runtime as Workload Runtime
    Dev->>IDP: Request certificate profile and identity
    IDP->>IAM: Verify requester, owner, environment, SAN scope
    IAM-->>IDP: Allow or require approval
    IDP->>Agent: Request key/CSR for verified workload
    Agent->>CA: Submit CSR and authenticated request
    CA->>CA: Validate profile, SAN, key and issuer policy
    CA-->>Agent: Certificate chain and metadata
    Agent->>Runtime: Install certificate/key through protected path
    Runtime-->>IDP: Report status and handshake verification
    IDP-->>Dev: Status, expiry and next action
~~~

Sơ đồ là mô hình tham khảo. Với key không export, key có thể được tạo trong HSM và issuer chỉ nhận public key/CSR. Với agent-based issuance, private key được giữ tại agent/keystore và không đi qua control plane.

### 7.2. Input của self-service API

Một request có thể gồm:

- Service ID và environment.
- Certificate profile, purpose và consumer workload identity.
- SAN/hostname/URI trong phạm vi được phép.
- TTL hoặc renewal policy trong giới hạn profile.
- Owner và change/request reference khi cần.

Không nên cho caller tự chọn issuer tùy ý, CA root, key usage, wildcard SAN hoặc TTL vượt profile. Các trường đặc quyền phải do policy quyết định.

### 7.3. Kiểm ownership của SAN

Issuer hoặc IDP phải xác minh requester có quyền đại diện cho:

- DNS name/domain.
- IP address nếu profile cho phép.
- URI identity trong trust domain.
- Service account/namespace/cluster mapping.
- Mục đích clientAuth/serverAuth.

Một CSR hợp lệ về mật mã không thay thế ownership check. Nếu certificate chứa SAN không đúng, nó có thể làm giả danh một service khác dù key được bảo vệ tốt.

### 7.4. ACME và các giao thức tự động hóa

**ACME (Automatic Certificate Management Environment)** là giao thức tự động hóa issuance/renewal phổ biến cho certificate, đặc biệt trong các use case domain validation. Nó có thể giảm thao tác thủ công nhưng vẫn cần:

- Account identity và quyền tạo order.
- Challenge method được kiểm soát.
- Domain/hostname ownership validation.
- Rate limits và renewal scheduling.
- Account key protection.
- Kiểm tra certificate được cấp đúng profile/issuer.

ACME không tự giải quyết mọi workload mTLS nội bộ. Với workload identity, có thể dùng SPIFFE/SPIRE hoặc certificate service tích hợp identity attestation; lựa chọn phụ thuộc trust model.

### 7.5. SPIFFE/SPIRE và workload identity

SPIFFE mô tả cách biểu diễn workload identity trong trust domain; SVID có thể được dùng để chứng minh danh tính, bao gồm X.509-SVID cho mTLS. SPIRE là một triển khai cung cấp attestation và cấp SVID cho workload.

Mô hình này có thể giúp workload nhận certificate ngắn hạn mà không cần developer lưu private key hoặc bootstrap token dài hạn. Tuy nhiên, phải bảo vệ:

- SPIRE server/agent và node attestation.
- Registration entries và selectors.
- Trust domain, audience và identity path.
- Socket/endpoint mà workload dùng để lấy SVID.
- Quyền sửa registration và impersonation.
- Renewal, rotation và trust bundle distribution.

Đừng coi URI identity trong certificate là authorization hoàn chỉnh. Service đích vẫn cần policy cho biết identity nào được gọi API nào.

## 8. TLS và mTLS: xác minh kết nối thực tế

### 8.1. TLS server authentication

Trong kết nối HTTPS thông thường:

1. Client bắt đầu TLS handshake và thương lượng phiên bản/cipher phù hợp.
2. Server gửi certificate và chain cần thiết.
3. Client xác minh chain, validity, hostname/SAN, usage và trust policy.
4. Server chứng minh quyền sở hữu private key tương ứng trong handshake.
5. Hai bên thiết lập session keys theo giao thức.
6. Ứng dụng tiếp tục authorization ở tầng HTTP/API.

TLS 1.3 có chi tiết handshake khác TLS 1.2; không cần coi mọi bước trên là packet sequence cố định. Điều quan trọng là client phải **xác minh certificate và danh tính server**. Tắt hostname verification hoặc trust mọi certificate tự ký sẽ làm mất mục tiêu xác thực peer.

### 8.2. Mutual TLS

Trong mTLS, server có thể yêu cầu client certificate. Server xác minh chain và identity của client theo trust domain, sau đó policy ứng dụng quyết định quyền. mTLS hữu ích cho service-to-service, nhưng certificate không nên được dùng như một quyền truy cập không giới hạn.

~~~mermaid
sequenceDiagram
    participant Client as orders-api
    participant Server as payments-api
    Client->>Server: ClientHello
    Server-->>Client: Server certificate and proof
    Client->>Client: Validate chain, SAN, expiry and trust
    Server-->>Client: Request client certificate
    Client->>Server: Client certificate and proof
    Server->>Server: Validate client identity and policy
    Server-->>Client: Handshake success or reject
    Client->>Server: Application request
    Server->>Server: Authorize service action
    Server-->>Client: Application response
~~~

### 8.3. Các kiểm tra không nên bỏ qua

- Trust chain đầy đủ và đúng trust anchor.
- SAN đúng hostname hoặc workload identity.
- Validity period và clock synchronization.
- Key usage/EKU phù hợp.
- Protocol/cipher/algorithm policy.
- Revocation semantics phù hợp với hệ thống.
- Client/server không bỏ qua lỗi validation.
- Authorization ở tầng ứng dụng sau handshake.

### 8.4. Kiểm tra bằng công cụ

Trong môi trường được phép, có thể dùng công cụ TLS client/server để kiểm handshake, certificate chain, hostname và protocol. Ví dụ lệnh OpenSSL có thể xem certificate từ endpoint:

~~~bash
openssl s_client -connect api.internal.example:443 -servername api.internal.example -showcerts
~~~

Lệnh minh họa này mở kết nối TLS và hiển thị certificate chain; nó không tự chứng minh ứng dụng có authorization đúng. Với mTLS, cần cung cấp client certificate/key từ keystore được bảo vệ và không đưa private key vào command history hoặc log. Không copy key production vào terminal chỉ để chạy thử.

## 9. Renewal, rotation và chuyển đổi certificate

Certificate có thời hạn; việc chờ tới sát expiry rồi mới xử lý tạo nguy cơ outage. **Renewal** phát hành certificate mới theo danh tính/profile tương tự. **Rotation** có thể thay keypair, certificate hoặc cả hai. **Rollover** thường mô tả chuyển trust/key/issuer giữa phiên bản hoặc CA. Cần dùng đúng ngữ nghĩa trong state machine.

### 9.1. Lịch renewal cần dựa vào expiry và thời gian phục hồi

Không có một mốc chung cho mọi certificate. Lịch cần tính:

- TTL và policy của issuer.
- Thời gian CA/provider xử lý.
- Thời gian rollout đến mọi replica/region.
- Tần suất deploy/restart và khả năng reload nóng.
- Consumer/peer cache và trust propagation.
- Cửa sổ bảo trì, lịch batch và criticality.
- Thời gian cần để retry, khôi phục hoặc chuyển issuer.

Certificate ngắn hạn giảm thời gian key bị lộ nhưng tăng nhu cầu automation và độ tin cậy của control plane. Certificate dài hạn giảm tần suất renewal nhưng kéo dài exposure. Chọn TTL theo risk model, không theo thói quen.

### 9.2. State machine lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validated
    validated --> issued
    issued --> distributed
    distributed --> active
    active --> renewal_due
    renewal_due --> issuing_new
    issuing_new --> new_version_ready
    new_version_ready --> deploying
    deploying --> verifying
    verifying --> active_new: consumers verified
    verifying --> blocked: verification failed
    blocked --> deploying: remediation
    active_new --> retiring_old
    retiring_old --> retired
    active --> revocation_pending: compromise or policy
    revocation_pending --> revoked
    issued --> failed
    validated --> denied
~~~

Đây là state model minh họa. Một hệ thống có thể cần trạng thái partially_deployed, unknown, reconciling, expired hoặc superseded. Không chuyển sang active_new chỉ vì issuer đã trả certificate.

### 9.3. Safe rotation với overlap

Nếu backend, peer và policy cho phép, quy trình chuyển đổi có thể:

1. Tạo keypair/certificate mới.
2. Kiểm certificate profile, chain, SAN và expiry.
3. Phân phối tới một canary/replica.
4. Reload/restart và xác minh handshake.
5. Mở rộng tới các consumer/replica còn lại.
6. Theo dõi lỗi TLS, auth và SLO.
7. Khi tất cả consumer đã chuyển, retire/revoke certificate/key cũ theo policy.

Overlap không phải lúc nào cũng an toàn. Nếu key cũ bị nghi compromise, cần incident response có thể yêu cầu revoke ngay thay vì chờ overlap. Nếu issuer hoặc peer chỉ cho phép một certificate, cần migration plan khác.

### 9.4. Certificate renewal không nhất thiết rotate key

Một số policy cho phép tái sử dụng key khi renew; policy khác yêu cầu tạo keypair mới. Tái sử dụng key giảm thay đổi nhưng kéo dài thời gian key tồn tại. Key rotation thay public key và yêu cầu private key mới, có thể tác động tới pinning, trust cache và consumer.

Quyết định phụ thuộc:

- Key compromise hoặc nghi ngờ lộ.
- Crypto policy và tuổi key.
- Khả năng tạo key không export.
- Certificate pinning hoặc allowlist public key.
- Khả năng phân phối đồng thời nhiều phiên bản.
- Yêu cầu compliance và quy trình issuer.

Không gọi mọi renewal là key rotation; inventory phải thể hiện key fingerprint/version để biết điều gì thực sự thay đổi.

## 10. Revocation, expiry và xử lý key compromise

**Revocation** là hành động làm certificate hoặc credential không còn được tin cậy trước thời điểm hết hạn tự nhiên. Nó thường được dùng khi private key bị lộ, certificate cấp sai danh tính, service ngừng hoạt động hoặc policy yêu cầu thu hồi.

### 10.1. Các tình huống cần xem xét revoke

- Private key bị lộ hoặc nghi đã bị sao chép.
- Certificate chứa SAN/identity sai hoặc được cấp trái phép.
- Workload/service bị compromise hoặc identity bị thu hồi.
- Key algorithm/profile không còn được chấp nhận.
- Service đã ngừng và certificate không còn cần thiết.
- Issuer/CA bị compromise và trust cần được thay đổi.
- Certificate được cấp cho consumer không còn owner hoặc purpose hợp lệ.

Không phải mọi certificate expiry đều cần explicit revoke. Nhưng khi key compromise, chỉ chờ NotAfter có thể để attacker tiếp tục giả danh trong thời gian còn lại.

### 10.2. CRL và OCSP

Hai cơ chế phổ biến để công bố trạng thái thu hồi:

| Cơ chế | Cách hoạt động | Điều cần lưu ý |
| --- | --- | --- |
| **CRL (Certificate Revocation List)** | CA công bố danh sách serial number đã bị revoke | Client cần tải/cập nhật CRL; kích thước và độ trễ cập nhật có thể ảnh hưởng |
| **OCSP (Online Certificate Status Protocol)** | Client hỏi responder về trạng thái certificate | Availability, latency, privacy và cách client xử lý responder lỗi |
| **OCSP stapling** | Server gửi kèm OCSP response đã ký để giảm client query | Cần refresh response và xử lý expiry/status |
| **Short-lived certificates** | TTL ngắn làm giảm thời gian còn hiệu lực sau sự cố | Cần renewal tự động, đồng hồ chính xác và control plane sẵn sàng |

Không phải mọi client/runtime đều kiểm revocation giống nhau. Một số có thể soft-fail khi responder không sẵn sàng; một số không kiểm CRL/OCSP mặc định. Phải xác định **semantics thực tế của từng consumer** và test.

### 10.3. Revoke certificate không tự xóa private key

Revoke thay đổi trạng thái trust, nhưng bản private key có thể còn ở:

- Pod/VM filesystem hoặc memory.
- Node-local cache và volume.
- Backup/snapshot.
- Image hoặc artifact cũ.
- Keystore, HSM/KMS key version.
- Developer workstation hoặc bản sao ngoài quy trình.

Khi key compromise, cần xử lý cả **trust state và key material**. Nếu key nằm trong HSM, có thể disable key handle hoặc ngăn crypto operation; nếu key đã export, cần đánh giá mọi bản sao và thay keypair.

### 10.4. Revoke khẩn cấp và ảnh hưởng vận hành

Một certificate client mTLS bị revoke có thể làm các kết nối mới bị từ chối. Nhưng kết nối TLS đã thiết lập có thể tiếp tục tới khi đóng hoặc hết session tùy hệ thống. Session resumption, connection pooling và cache cũng ảnh hưởng thời điểm revoke có hiệu lực.

Runbook cần chỉ rõ:

- Thao tác revoke tại issuer/CA/KMS nào.
- Peer kiểm trạng thái bằng cách nào và với độ trễ nào.
- Có cần đóng connection/pool, restart hoặc rollout workload không.
- Cách kiểm mọi replica và vùng đã ngừng chấp nhận certificate cũ.
- Người chịu trách nhiệm và điều kiện hoàn tất.

## 11. CA rollover và trust migration

Thay CA hoặc trust anchor là thay đổi có blast radius rộng hơn renew một leaf certificate. Nếu client tin CA cũ nhưng server chuyển sang chain mới chưa được phân phối, handshake có thể thất bại. Nếu client tin thêm CA không đúng, trust boundary có thể bị mở rộng.

### 11.1. Quy trình rollover có overlap

Khi CA cũ chưa bị compromise và có thể overlap:

1. Tạo hoặc chuẩn bị CA/intermediate mới theo policy.
2. Phân phối trust bundle chứa CA cũ và CA mới tới client.
3. Xác minh client đã nhận và tin chain mới.
4. Bắt đầu cấp leaf certificate từ issuer mới cho canary.
5. Kiểm handshake server/client và mTLS authorization.
6. Chuyển dần các service, region và consumer.
7. Kiểm inventory không còn certificate leaf phụ thuộc CA cũ.
8. Loại CA cũ khỏi trust bundle theo change plan.
9. Revoke/retire issuer cũ và lưu audit/metadata theo retention.

### 11.2. Nếu CA hoặc intermediate bị compromise

Không nên áp dụng overlap như routine rollover một cách máy móc. Trust anchor/intermediate bị compromise có thể khiến mọi certificate dưới nó không còn đáng tin. Incident response cần đánh giá:

- CA/key nào bị ảnh hưởng và chain nào phụ thuộc.
- Certificate nào được cấp trong khoảng thời gian rủi ro.
- Client trust store nào chấp nhận CA đó.
- Khả năng phát hành lại certificate và chuyển keypair.
- Cách phân phối trust change khẩn cấp.
- Tác động tới service-to-service, external partners và thiết bị không được quản lý tập trung.
- Bằng chứng audit và thông tin cần thông báo cho owner/peer.

Có thể cần **distrust CA ngay**, dù điều đó gây gián đoạn. Đây là quyết định incident cấp tổ chức, không phải thao tác tự phục vụ của một developer.

### 11.3. Trust bundle versioning

Một trust bundle nên có:

- Bundle ID và version.
- Fingerprint của CA certificates.
- Issuer/source và owner.
- Thời điểm phát hành, hiệu lực và trạng thái.
- Consumer cohort được yêu cầu nhận.
- Trạng thái rollout/verification.
- Change/incident reference và rollback plan.

Không dùng chỉ một tên file ca-bundle.pem để theo dõi vòng đời. Cần biết consumer đang dùng **phiên bản nội dung nào**, không chỉ file name.

## 12. Inventory và ownership của certificate/key

Không thể gia hạn hoặc thu hồi đúng hạn nếu tổ chức không biết certificate nào tồn tại, service nào sử dụng và ai chịu trách nhiệm.

### 12.1. Trường inventory tối thiểu

| Nhóm | Metadata cần có |
| --- | --- |
| Identity | Certificate ID, service ID, owner group, environment, SAN/profile |
| Issuance | Issuer, CA chain, serial number, issued_at, not_before, not_after |
| Key | Key reference/fingerprint, algorithm, size/curve, exportability |
| Purpose | serverAuth/clientAuth/signing hoặc mục đích được duyệt |
| Consumer | Workload/endpoint/replica/cluster hoặc trust bundle cohort |
| Lifecycle | requested/issued/active/renewal_due/revoked/retired |
| Policy | Profile version, TTL, approval/change reference |
| Operations | Last renewal, last verification, failure state, correlation ID |

Không lưu private key hoặc credential trong inventory. Key reference không được trở thành bearer token; quyền đọc key hoặc gọi crypto operation vẫn do KMS/HSM/secret store thực thi.

### 12.2. Owner không chỉ là người yêu cầu

Một certificate có thể được tạo bởi automation nhưng service owner chịu trách nhiệm về endpoint; platform/PKI team chịu trách nhiệm issuer; SRE có thể chịu trách nhiệm rollout; security/IAM định nghĩa policy. Inventory nên phân biệt:

- Business/service owner.
- Technical consumer owner.
- PKI/issuer operator.
- Runtime/rotation controller owner.
- Security policy owner.

Nếu một certificate không có owner rõ, nó có nguy cơ hết hạn mà không ai xử lý hoặc bị revoke mà không ai biết consumer nào phụ thuộc.

### 12.3. Khám phá certificate không được quản lý

Inventory có thể kết hợp:

- Catalog và self-service binding records.
- CA issuance records.
- Cloud certificate managers/KMS/HSM.
- Kubernetes secrets, ingress/gateway configuration và service mesh.
- Endpoint discovery/TLS scanning trong phạm vi được phép.
- Repository/manifest metadata và CMDB nếu phù hợp.

Quét endpoint chỉ phát hiện certificate đang được trình bày; nó không chắc tìm được certificate dự phòng, private key nằm ngoài runtime hoặc certificate không được dùng thường xuyên. Cần đối chiếu với issuer records và owner.

### 12.4. Orphan và unmanaged certificates

Định nghĩa trạng thái cần review:

- Không có owner hoặc service đã xóa.
- Certificate còn hiệu lực nhưng không có consumer hợp lệ.
- SAN trỏ tới domain/hostname không còn được sở hữu.
- Key reference không có workload binding.
- Certificate hết hạn nhưng endpoint vẫn trình bày.
- Issuer không còn được policy tin cậy.
- Certificate xuất hiện trong runtime nhưng không có issuance record.

Không tự động revoke tất cả orphan theo một job chung nếu chưa xác định dependency và môi trường. Có thể dùng trạng thái quarantined/needs_review, gán owner và thời hạn khắc phục.

## 13. Tự động hóa lifecycle qua IDP

Một IDP nên làm cho việc yêu cầu, gia hạn và kiểm tra certificate trở thành capability có thể tự phục vụ, nhưng quyền thực thi được giữ ở issuer/controller phù hợp.

### 13.1. Các thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| Service catalog | Hiển thị owner, profile, expiry/status và consumer metadata theo quyền |
| Template | Đăng ký identity, profile và binding cần thiết khi tạo service |
| Self-service API | Nhận request, xác thực caller và kiểm policy |
| Identity provider | Xác minh user/workload và trust domain |
| PKI issuer/CA | Ký và phát hành certificate theo profile |
| Key agent/KMS/HSM | Tạo, giữ hoặc sử dụng private key |
| Runtime integration | Cài certificate/key hoặc cung cấp key operation |
| Rotation controller | Theo dõi expiry, renewal, distribution và verification |
| Policy engine | Quyết định SAN, profile, TTL, approval và scope |
| Observability | Log metadata, metric, alert và audit không chứa key material |

### 13.2. API contract metadata-only

~~~yaml
request:
  service_id: orders-api
  environment: staging
  certificate_profile: internal-service-mtls
  workload_identity_ref: orders-api-staging
  requested_san:
    uri: spiffe://corp.example/ns/orders/sa/orders-api
  renewal_policy: automatic
response:
  request_id: cert-req-194
  certificate_ref: cert-orders-staging-v3
  key_ref: key-orders-staging-v3
  state: issued_pending_installation
  expires_at: "2026-12-02T10:00:00Z"
~~~

Ví dụ minh họa. API trả reference và trạng thái, không trả private key. Certificate công khai có thể được phân phối tới consumer, nhưng vẫn cần quản lý trust, SAN và metadata theo quyền.

### 13.3. Kiểm tra authorization ở mỗi boundary

- Developer có quyền request profile cho service thuộc owner group.
- Control plane xác thực workload identity hoặc registration.
- Policy engine kiểm SAN, environment, purpose và TTL.
- Issuer kiểm profile và quyền ký của request.
- Key service kiểm principal/action/key reference cho crypto operation.
- Runtime chỉ nhận certificate/key đúng workload.
- Rotation controller chỉ xử lý certificate được giao.

Không giả định IDP đã kiểm quyền một lần thì issuer/KMS có thể bỏ qua authorization của chính nó. Các boundary có thể bị gọi trực tiếp hoặc bị thay đổi request trên đường truyền.

### 13.4. Event contract cho lifecycle

Event nên chứa:

- Certificate reference và version.
- Service/environment/profile.
- Principal/action và policy decision.
- Issuer/result/reason code.
- Expiry, renewal_due và consumer verification state.
- Operation/correlation ID.

Không ghi private key, CSR có dữ liệu nhạy cảm không cần thiết, token issuer, raw provider response hoặc keystore password. Nếu CSR cần lưu, kiểm soát quyền và retention riêng; thường chỉ cần fingerprint/public key metadata để truy vết.

## 14. Theo dõi expiry, renewal window và SLO

Một certificate lifecycle service phải phát hiện renewal sớm đủ để phục hồi nếu issuer, agent hoặc runtime integration bị lỗi.

### 14.1. Metric và cảnh báo

| Chỉ số | Ý nghĩa |
| --- | --- |
| Certificates expiring by window | Số certificate sắp hết hạn theo cohort |
| Renewal success rate | Tỷ lệ renewal hoàn tất đúng policy |
| Time to renewed-and-verified | Thời gian từ lúc renewal_due tới consumer verification |
| Renewal backlog age | Thời gian certificate chờ xử lý |
| Distribution failures | Lỗi cài đặt/reload/propagation |
| Handshake failures | Lỗi TLS/mTLS theo stage/reason |
| Revocation propagation time | Thời gian peer ngừng chấp nhận credential đã revoke |
| Unowned certificate count | Certificate không có owner hợp lệ |
| Trust bundle rollout coverage | Tỷ lệ consumer nhận version được yêu cầu |

Metric label nên dùng profile, environment, issuer class, result và reason code đã chuẩn hóa. Tránh đưa private key, full SAN/secret path hoặc mọi certificate ID vào metric labels gây cardinality và lộ topology.

### 14.2. Cảnh báo theo thời gian còn lại

Có thể phân loại:

- Renewal due: cần controller bắt đầu xử lý.
- Renewal at risk: còn ít thời gian so với thời gian phục hồi.
- Critical expiry: nguy cơ ảnh hưởng endpoint/consumer.
- Expired but still served: runtime vẫn trình certificate đã hết hạn.
- Issued but not installed: certificate mới chưa tới consumer.
- Trust rollout incomplete: client chưa nhận CA bundle mới.

Ngưỡng cần dựa vào TTL, issuer SLA, số consumer và khả năng rollout; không áp một số ngày giống nhau cho mọi certificate.

### 14.3. Định nghĩa hoàn tất

Một certificate được xem là **renewed and usable** khi:

1. Certificate mới đúng profile, SAN, issuer, validity và key.
2. Key/reference được cài hoặc sử dụng ở đúng workload.
3. Mọi consumer/replica trong scope đã nhận phiên bản.
4. TLS/mTLS handshake và application authorization đạt.
5. Certificate cũ được giữ hoặc thu hồi theo policy.
6. Inventory/catalog và audit phản ánh trạng thái thực.

Issuer trả trạng thái issued chỉ là một bước trung gian. Không lấy tỷ lệ issue thành công làm tỷ lệ lifecycle hoàn tất.

## 15. Kubernetes, service mesh và runtime certificate delivery

Kubernetes là một môi trường phổ biến cho IDP, nhưng quản lý certificate trong cluster cần xét nhiều boundary: API server, etcd, node, Pod, ServiceAccount, CSI driver, ingress controller và service mesh.

### 15.1. Những mô hình tích hợp

| Mô hình | Cách hoạt động | Điểm cần quản lý |
| --- | --- | --- |
| **Kubernetes Secret** | Certificate/key được lưu dưới dạng Secret và mount/env vào Pod | RBAC, encryption at rest, backup, node access và rollout |
| **cert-manager** | Controller quản lý Certificate resources và issuer integrations | RBAC/CRD, issuer credentials, renewal, secret target và status |
| **Secrets Store CSI Driver** | Mount dữ liệu từ external secret store vào Pod volume | Node plugin, provider identity, volume permissions và refresh |
| **Service mesh** | Mesh cấp workload certificates và mTLS tự động | Control plane identity, trust bundle, proxy/sidecar và policy |
| **SPIRE integration** | Agent cấp SVID theo workload attestation | Node/workload attestation, registration và trust domain |
| **Ingress/gateway controller** | Nhận certificate để terminate TLS | Secret access, reload, HA và endpoint verification |

Mỗi mô hình có threat model và semantics riêng. Không giả định controller nào cũng tự cập nhật certificate cho process đang chạy hoặc mọi ứng dụng đều reload file tự động.

### 15.2. Kubernetes Secret không phải vault đầy đủ

Kubernetes Secret là object API để phân phối dữ liệu nhạy cảm tới workload. Base64 encoding không phải encryption. Cần đánh giá:

- Encryption at rest cho etcd và backup.
- RBAC tối thiểu; tránh list/watch secrets toàn namespace nếu không cần.
- Node, kubelet, exec/debug và privileged Pod access.
- Namespace isolation và quyền tạo Pod sử dụng ServiceAccount.
- CSI/External Secret controller scope.
- Secret sync copies, snapshots và retention.
- Process reload/restart khi certificate/key thay đổi.

Một người không có quyền get Secret trực tiếp vẫn có thể tạo Pod/Deployment đọc secret nếu quyền workload/ServiceAccount không được kiểm soát. Cần xét **effective access path** chứ không chỉ verb get.

### 15.3. cert-manager và issuer boundary

cert-manager có thể tự động tạo, renew và quản lý certificate resources. Tuy nhiên:

- Người tạo Certificate object không được tùy ý chọn mọi issuer hoặc SAN.
- ClusterIssuer có quyền rộng cần được bảo vệ.
- Private key trong Secret target cần RBAC và mount permissions phù hợp.
- Issuer credentials và webhook provider cần scope riêng.
- Status conditions không được chứa raw private key/provider secrets.
- Renewal thành công phải được xác minh tại ingress/workload/peer.

Một template có thể tạo Certificate resource chuẩn nhưng vẫn cần admission/policy kiểm soát namespace, issuerRef, DNS names, usages và TTL.

### 15.4. Service mesh identity

Service mesh có thể cấp certificate ngắn hạn cho workload và tự động thiết lập mTLS. Điều này giảm công việc ứng dụng nhưng chuyển một phần trust vào mesh control plane, agent và proxy. Cần kiểm:

- Mesh CA và trust domain.
- Cách proxy xác thực workload.
- Authorization policy theo service identity.
- Trust bundle distribution/rotation.
- Sidecar/ambient data plane health.
- Behavior khi control plane hoặc certificate issuer outage.
- Workload nào được bypass mesh và vì sao.

Mesh mTLS không thay thế authorization ở tầng ứng dụng nếu service cần kiểm quyền theo API, tenant hoặc resource.

### 15.5. Reload và connection lifecycle

Certificate file được thay đổi không bảo đảm process đã nạp certificate mới. Tùy runtime:

- Process có thể chỉ đọc file lúc startup.
- Sidecar có thể reload nhưng upstream connection pool còn session cũ.
- Ingress controller có thể cần cập nhật Secret và reload worker.
- TLS session resumption có thể giữ trạng thái cũ trong một khoảng thời gian.
- Một số ứng dụng cache trust bundle lâu hơn dự kiến.

Acceptance test phải xác minh **certificate fingerprint/version đang được endpoint trình bày**, handshake từ client thật và trạng thái mọi replica.

## 16. Danh tính kết nối tới hệ thống bên ngoài

IDP thường quản lý cả kết nối nội bộ và kết nối tới đối tác, SaaS, payment provider hoặc database managed. Mỗi peer có trust model và khả năng rotation khác nhau.

### 16.1. Phân loại kết nối

| Kiểu kết nối | Danh tính có thể dùng | Quản lý vòng đời |
| --- | --- | --- |
| Internal service-to-service | Workload identity, mTLS certificate | Issuer nội bộ, short TTL, auto renewal |
| Public HTTPS client | TLS server identity của peer; token/API credential riêng | Public CA trust, endpoint verification và token lifecycle |
| Partner mTLS | Client certificate và partner trust bundle | CSR/approval, partner onboarding, renewal/revocation coordination |
| Database TLS | Server certificate của DB, client identity tùy kiến trúc | Trust store, hostname verification và DB auth riêng |
| Cloud API | Workload federation hoặc cloud identity | IAM trust policy, token TTL và audience |
| Legacy appliance | Certificate/file keystore hoặc account tĩnh | Inventory, controlled rollout và migration plan |

Không dùng một certificate client để thay thế mọi API token/password. TLS certificate chứng minh danh tính ở tầng kết nối; API authorization hoặc credential nghiệp vụ có thể vẫn cần cơ chế riêng.

### 16.2. Onboarding đối tác mTLS

Một hành trình chuẩn có thể gồm:

1. Đăng ký partner và technical owner.
2. Trao đổi trust requirements, CA chain, SAN format, key algorithms và TTL.
3. Xác minh partner identity và domain/account ownership.
4. Cấp certificate client theo profile và approval.
5. Cài trust bundle/certificate tại đúng endpoint.
6. Kiểm handshake, authorization và test traffic.
7. Thiết lập expiry notification, renewal contact và incident channel.
8. Diễn tập revoke/rotate trước khi production.

Partner onboarding cần ghi rõ ai chịu trách nhiệm nếu certificate sắp hết hạn hoặc private key bị compromise. Không đợi đến ngày hết hạn mới tìm đầu mối bên ngoài.

### 16.3. Certificate pinning và trust migration

Một số client pin public key hoặc certificate fingerprint. Pinning có thể tăng kiểm soát nhưng làm rotation/CA rollover phức tạp nếu không có cơ chế cập nhật pin. Cần:

- Phân biệt pin leaf certificate, public key hay CA.
- Có overlap/pin set mới trước khi thay key.
- Test app version cũ và mới.
- Xác định client update cadence và offline devices.
- Có incident path nếu pin cũ cần loại bỏ khẩn cấp.

Không triển khai pinning nếu không có quy trình cập nhật và recovery rõ ràng; nó có thể biến một rotation bình thường thành outage kéo dài.

### 16.4. Đồng hồ và thời gian

Certificate validity phụ thuộc thời gian. Clock drift có thể khiến certificate bị coi là chưa hiệu lực hoặc hết hạn. Cần:

- Đồng bộ thời gian đáng tin trên node, VM, container host và control plane.
- Theo dõi clock skew.
- Định nghĩa renewal buffer đủ lớn.
- Xử lý thời gian trong test/DR.
- Không sửa thời gian hệ thống tùy tiện để bỏ qua lỗi certificate.

## 17. Availability, disaster recovery và outage của PKI

PKI là dependency quan trọng. Nếu issuer/CA, KMS/HSM, identity provider hoặc trust bundle service ngừng hoạt động, workload có thể không lấy được certificate mới hoặc không xác minh được peer.

### 17.1. Phân loại dependency

- **Issuance dependency:** cần để cấp certificate mới.
- **Renewal dependency:** cần để duy trì workload identity ngắn hạn.
- **Handshake dependency:** thường client xác minh chain cục bộ; có thể phụ thuộc OCSP/CRL hoặc network.
- **Key-use dependency:** workload gọi KMS/HSM mỗi lần ký/giải mã.
- **Trust distribution dependency:** client nhận CA bundle và policy.
- **Control-plane dependency:** IDP cập nhật binding/catalog/owner.

Không phải outage PKI nào cũng làm mọi TLS connection hiện hữu ngừng ngay. Tác động phụ thuộc cache, TTL, handshake mới, revocation mode và cách ứng dụng sử dụng key.

### 17.2. Thiết kế availability

| Lớp | Biện pháp |
| --- | --- |
| CA/issuer | HA phù hợp, backup/recovery và kiểm soát quyền |
| KMS/HSM | Multi-zone/region theo key semantics, quota và failover đã thử |
| Identity provider | Availability, token TTL và federation fallback được thiết kế |
| Trust bundle | Versioned distribution, cache hợp lệ và rollout status |
| Rotation controller | Durable queue, idempotency, reconciliation và retry |
| Runtime | Graceful handling, reload/reconnect và health checks |
| Observability | Alert expiry backlog, issuer failures, handshake errors |

Không sao chép root CA private key sang nhiều nơi để đạt HA nếu chưa có mô hình HSM/ceremony và dual control. Availability không được đổi thành key exposure.

### 17.3. Hành vi khi issuer tạm thời không sẵn sàng

- Không tự tạo private key/certificate bằng một CA không được tin cậy.
- Không tắt hostname verification hoặc mTLS để “khôi phục nhanh”.
- Không dùng certificate hết hạn như fallback không giới hạn.
- Dùng retry/backoff và trạng thái reconciling.
- Theo dõi certificate còn bao lâu trước expiry.
- Ưu tiên renew workload theo criticality và thời gian còn lại.
- Kích hoạt DR/failover đã kiểm thử nếu điều kiện đạt.
- Báo owner biết tác động và thời gian còn lại, không gửi private key.

### 17.4. Disaster recovery và key backup

Backup CA/KMS/HSM key là chủ đề có rủi ro cao. Cần xác định:

- Key nào được backup và key nào không export.
- Ai có quyền thực hiện backup/restore.
- Quorum/dual control và custody.
- Bảo vệ backup encryption keys.
- Vị trí, region và access control của backup.
- Quy trình khôi phục và bằng chứng audit.
- Test restore định kỳ trong môi trường phù hợp.

Không sao lưu mọi leaf private key chỉ để “phòng khi cần”. Với workload có thể tái tạo identity/keypair, cấp mới có thể an toàn và dễ quản lý hơn restore key cũ.

### 17.5. RTO/RPO và certificate lifecycle

RTO/RPO cho PKI/identity services nên được xác định theo impact:

- Nếu issuer ngừng trong 30 phút, certificate nào sắp hết hạn?
- Có thể duy trì workload hiện tại mà không cấp credential mới không?
- KMS outage ảnh hưởng request nào?
- Nếu CA bị compromise, có thể phân phối trust change tới client trong bao lâu?
- Nếu mất inventory, có thể tái dựng certificate-owner-consumer map từ nguồn nào?

Đừng đặt một RTO cho toàn bộ PKI mà không phân biệt issuance, trust distribution và crypto operation dependencies.

## 18. Incident response: key compromise, sai certificate và trust failure

Sự cố certificate/identity có thể gây giả danh, chặn kết nối hoặc lạm dụng ký. Runbook phải phân biệt **private key compromise, certificate mis-issuance, CA compromise, trust bundle error và identity impersonation**.

### 18.1. Key compromise

1. Xác định key reference/fingerprint, owner, purpose, certificate và consumer liên quan.
2. Đánh giá khả năng attacker sử dụng key, quyền crypto operation và các bản sao.
3. Chặn hoặc disable key operation nếu cần và có thẩm quyền.
4. Revoke certificate/identity theo semantics của CA/peer.
5. Tạo keypair mới từ nguồn tin cậy, cấp certificate mới.
6. Cài lên consumer, xác minh handshake và authorization.
7. Xử lý key cũ ở file, volume, backup, image, cache và HSM/KMS.
8. Kiểm audit/usage để xác định hành vi đáng ngờ.
9. Cập nhật inventory, policy và test để tránh tái diễn.

### 18.2. Certificate cấp sai SAN hoặc identity

- Chặn sử dụng certificate và xác định endpoint/peer đã tin nó.
- Revoke certificate sai.
- Kiểm nguồn CSR, ownership validation, issuer profile và approval.
- Xác định có certificate khác được cấp cùng lỗi không.
- Cấp lại đúng SAN/profile và kiểm handshake.
- Sửa policy/admission/registration để ngăn yêu cầu tương tự.

### 18.3. Trust bundle sai

Một trust bundle thiếu CA có thể gây lỗi handshake; thêm CA không đúng có thể khiến client tin peer ngoài dự kiến. Cần:

- Xác định bundle version và consumer cohort.
- Dừng rollout nếu chưa phát tán rộng.
- Rollback hoặc phát bundle sửa theo quy trình.
- Kiểm các client/replica đã nạp nội dung nào.
- Kiểm handshake và authorization sau phục hồi.
- Ghi lại fingerprint và policy version.

### 18.4. Workload identity bị giả mạo

Nếu attacker có thể lấy SVID/certificate hoặc token của workload, nó có thể giả danh service. Phải:

- Thu hồi registration/identity binding bị ảnh hưởng.
- Disable hoặc giới hạn workload principal.
- Reissue identity cho workload sạch.
- Kiểm quyền node/agent/ServiceAccount và attestation source.
- Kiểm logs truy cập dịch vụ và hành động đã thực hiện.
- Đảm bảo service đích không chỉ tin tên identity mà bỏ authorization.

### 18.5. Incident record metadata-only

Incident record nên lưu:

- Incident ID, severity, detected_at và owner.
- Certificate/key reference và fingerprint có phân quyền.
- Service, environment, issuer và trust domain.
- Action đã thực hiện, policy/approval và timestamp.
- Consumer verification và revocation status.
- Known impact, unresolved copies và next review.

Không lưu private key, token issuer hoặc raw CSR/request nếu không có nhu cầu đã đánh giá.

## 19. Kiểm thử certificate và key lifecycle

Test không chỉ kiểm issuer trả certificate. Cần kiểm cả identity, trust, runtime install, handshake, renewal và revoke.

### 19.1. Test matrix

| Nhóm | Test | Kết quả mong đợi |
| --- | --- | --- |
| Issuance | Principal hợp lệ yêu cầu đúng profile | Issue đúng SAN/usage/TTL |
| Ownership | Requester xin SAN ngoài scope | Deny |
| CSR | CSR signature đúng nhưng SAN không được sở hữu | Deny |
| Key | Workload không có quyền đọc/export key | Deny |
| KMS/HSM | Principal gọi operation không được cấp | Deny và audit |
| Trust | Client không tin CA chain | Handshake fail |
| Hostname | SAN không khớp endpoint | Client reject |
| EKU | Client certificate dùng sai purpose | Reject theo policy |
| Expiry | Certificate hết hạn | Không được chấp nhận |
| Renewal | Certificate mới được cấp và cài | Fingerprint mới xuất hiện ở mọi consumer |
| Rotation | Một replica chưa reload | Chưa đánh dấu completed |
| Revocation | Certificate bị revoke | Consumer áp dụng trạng thái theo semantics đã định |
| CA rollover | Bundle mới rollout từng cohort | Client trust đúng chain trước leaf switch |
| Outage | Issuer timeout | Retry/reconcile, không tạo duplicate hoặc fallback không tin |
| Inventory | Certificate không có owner | Alert/review, không tự xóa mù |

### 19.2. Negative tests quan trọng

- Workload staging không lấy được certificate profile production.
- Developer không thể yêu cầu SAN của service khác.
- Pipeline không export private key hoặc gọi signing key ngoài release scope.
- Certificate issuer không ký CA certificate nếu profile chỉ cấp leaf.
- Client không được phép tắt hostname verification trong golden path.
- Rotation controller không retire certificate đang được consumer dùng ngoài plan.
- Người biết certificate ID không tự xem key reference/secret.
- Một certificate revoked không được xem như active chỉ vì catalog cache cũ.

### 19.3. Dùng fixture và key test

Không dùng private key production hoặc certificate có quyền thật trong test. Dùng:

- Test CA/trust domain riêng.
- Keypair và certificate fixture không được trust production.
- Hostname thuộc domain test.
- Workload identity test và policy sandbox.
- Marker giả cho secret/key references.
- Issuer/provider simulator để kiểm lỗi timeout, invalid SAN và revoke.

Test data không nên vô tình được cài vào trust store production hoặc dùng chung với workload thật.

### 19.4. Kiểm consumer thực tế

Khi kiểm certificate version:

- Đọc fingerprint/certificate metadata đang được endpoint trình bày.
- Kiểm SAN, issuer, validity và EKU.
- Test handshake từ client/peer đúng môi trường.
- Kiểm mọi replica/region/ingress node.
- Xác minh application authorization sau handshake.
- Kiểm old certificate không còn được sử dụng theo policy.

Không lấy thông báo từ issuer làm bằng chứng duy nhất. **Issuer biết nó đã cấp gì; runtime verification chứng minh ứng dụng đang dùng gì.**

## 20. Những sai lầm thường gặp trong quản lý vòng đời

| Sai lầm | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Coi certificate là private key | Lộ key hoặc phân loại sai file bundle | Inventory riêng certificate, key reference và exportability |
| Coi SAN do requester khai là danh tính đã xác minh | Issuer cấp certificate cho service/domain khác | Kiểm ownership và identity attestation |
| Ký mọi CSR hợp lệ về chữ ký | CSR có thể yêu cầu SAN ngoài scope | Kiểm principal, profile, SAN và approval |
| Dùng một CA/profile cho mọi môi trường mà không phân ranh giới | Staging identity có thể được tin ở production | Tách trust domain/profile hoặc policy rõ |
| Cấp wildcard SAN rộng | Một key có thể đại diện quá nhiều endpoint | Giới hạn SAN theo service/purpose |
| Để leaf certificate tồn tại quá lâu | Kéo dài thời gian key compromise có thể bị lợi dụng | TTL phù hợp và renewal tự động |
| Certificate ngắn hạn nhưng không có renewal automation | Outage do expiry thường xuyên | Theo dõi renewal backlog và consumer verification |
| Chỉ rotate certificate mà giữ key cũ | Key compromise không được giải quyết | Phân biệt renewal với key rotation; thay key khi cần |
| Copy private key vào Git/CI/image để dễ deploy | Key bị nhân bản ra nhiều hệ thống | Runtime keystore, KMS/HSM hoặc secret delivery |
| Cho KMS key không export nên bỏ authorization | Principal có thể lạm dụng sign/decrypt | Giới hạn crypto operation, context và audit |
| Dùng chung private key cho nhiều service | Blast radius và khó revoke riêng | Key/certificate theo workload và purpose |
| Tin mTLS là authorization hoàn chỉnh | Peer đã xác thực vẫn có thể gọi API trái quyền | Authorization ở application/service layer |
| Tắt hostname verification để xử lý lỗi | Client có thể tin nhầm server | Sửa SAN/chain/trust; không bỏ xác minh |
| Tin certificate issued là service đã chuyển | Process vẫn dùng certificate cũ | Kiểm fingerprint/handshake ở mọi replica |
| Coi xóa Kubernetes Secret là revoke key | Key có thể còn trong Pod, backup, node/cache | Revoke tại issuer/KMS và kiểm các bản sao |
| Không kiểm service account/Pod creation | Workload khác có thể dùng identity đặc quyền | Admission/RBAC và effective access-path review |
| Thêm CA mới mà không kiểm consumer | Trust mở rộng hoặc handshake fail | Versioned trust bundle, rollout theo cohort |
| Xóa CA cũ trước khi client nhận CA mới | Outage diện rộng | Overlap khi an toàn, verify trước khi retire |
| Dùng OCSP/CRL mà không test client semantics | Một số client soft-fail hoặc không kiểm | Kiểm runtime và quyết định fail-open/closed |
| Revoke certificate nhưng không đóng session cũ | Kết nối hiện hữu có thể tiếp tục | Kiểm connection pool, session resumption và restart |
| Không đồng bộ thời gian | Certificate bị coi chưa hiệu lực/hết hạn | Time sync và clock-skew monitoring |
| Tự backup mọi private key | Tạo thêm bản sao nhạy cảm | Backup theo key class và recovery policy |
| Quét endpoint là inventory đầy đủ | Bỏ sót key dự phòng/certificate không đang được trình | Đối chiếu CA records, catalog và owner |
| Xóa orphan certificate tự động | Có thể ngắt dependency chưa biết | Quarantine/review và kiểm consumer |
| Dùng một SLO cho issuance | Bỏ sót rollout/handshake/revoke | Đo renewed-and-verified và trust propagation |

## 21. Tích hợp vòng đời vào service catalog và golden path

Certificate lifecycle nên xuất hiện trong hành trình developer tạo và vận hành service, không phải một portal riêng mà người dùng chỉ nhớ tới khi có cảnh báo hết hạn.

### 21.1. Metadata hiển thị trong catalog

Một catalog entry có thể trình bày:

- Service owner và technical owner.
- Certificate profile và mục đích.
- Certificate reference/fingerprint rút gọn theo quyền.
- Issuer/trust domain.
- NotAfter và renewal status.
- Consumer/endpoint scope.
- Last verified handshake.
- Rotation/renewal operation và người hỗ trợ.

Không hiển thị private key, key export, CA signing credentials hoặc raw provider response. SAN/hostnames nội bộ cũng cần scope phù hợp.

### 21.2. Template khởi tạo certificate đúng cách

Khi tạo service mới, template có thể:

1. Đăng ký workload identity.
2. Chọn certificate profile đã được duyệt.
3. Yêu cầu SAN/URI trong scope.
4. Tạo key/CSR trong agent hoặc KMS/HSM.
5. Cấp certificate từ issuer.
6. Gắn certificate reference vào runtime integration.
7. Đăng ký renewal policy và owner.
8. Thêm metadata vào catalog.

Template không nên yêu cầu developer tự tạo private key trên laptop rồi upload lên Git hoặc paste vào portal.

### 21.3. Self-service renewal

Một developer/service owner cần có thể:

- Xem certificate sắp hết hạn.
- Xem renewal đã bắt đầu hay đang bị chặn.
- Trigger renewal nếu profile cho phép.
- Xem consumer verification.
- Biết cần cập nhật endpoint/partner trust nếu có.
- Yêu cầu hỗ trợ khi policy hoặc issuer không cho phép.

Automation nên xử lý routine renewal. Developer không cần quyền CA admin hoặc quyền export private key để hoàn tất công việc thường ngày.

### 21.4. Policy-as-code và guardrails

Policy có thể kiểm:

- Profile được phép theo service type/environment.
- SAN nằm trong ownership scope.
- Key algorithm/usage phù hợp.
- TTL không vượt giới hạn.
- Issuer/trust domain đúng.
- Approval khi certificate có SAN/usage đặc biệt.
- Không sử dụng private key hoặc trust bundle ngoài scope.

Admission policy, API policy và issuer policy cần nhất quán. Nếu chỉ UI kiểm SAN, caller có thể gọi API trực tiếp. Nếu chỉ API kiểm mà CA cho phép request khác, boundary vẫn có thể bị bypass.

## 22. Tình huống A: tạo service mới với mTLS nội bộ

### 22.1. Bối cảnh

Team orders tạo orders-api staging từ template. Ứng dụng cần gọi payments-api staging qua mTLS. IDP có workload identity provider, PKI issuer nội bộ và service catalog.

### 22.2. Quyết định thiết kế

| Thành phần | Quyết định |
| --- | --- |
| Workload identity | Identity riêng cho orders-api staging |
| Certificate profile | Client mTLS, SAN URI thuộc trust domain staging |
| Key generation | Workload agent tạo key/CSR trong runtime boundary |
| Issuer | Intermediate CA non-production |
| Key storage | Agent/keystore được bảo vệ, không lưu trong repo |
| Trust | Payments-api chỉ tin trust bundle staging phù hợp |
| Authorization | Payments policy chỉ cho identity orders-api gọi API được phép |
| Renewal | Controller tự động renew trước hạn và verify handshake |
| Catalog | Alias, issuer, expiry, owner, state và operation reference |

### 22.3. Hành trình

~~~mermaid
flowchart TD
    A[Developer tạo orders-api staging] --> B[IDP xác minh owner và workload]
    B --> C[Policy chọn profile client mTLS]
    C --> D[Agent tạo key và CSR]
    D --> E[Issuer kiểm SAN/profile và cấp certificate]
    E --> F[Agent cài key/certificate vào runtime]
    F --> G[orders-api gọi payments-api]
    G --> H[payments-api kiểm trust, identity và authorization]
    H --> I[Handshake và API test đạt]
    I --> J[Catalog ghi trạng thái active và expiry]
~~~

### 22.4. Tiêu chí hoàn tất

- Identity runtime được xác minh, không dựa vào service name tự khai.
- SAN đúng workload orders-api staging.
- Key không xuất hiện trong Git, image, CI log hoặc catalog.
- Payments-api tin đúng trust domain và authorization policy.
- Handshake thành công từ workload thật.
- Catalog ghi active sau khi verification đạt.
- Renewal được tự động hóa và có owner.

Nếu issuer trả certificate nhưng workload không reload, trạng thái phải là issued_pending_installation hoặc tương đương, không phải active.

## 23. Tình huống B: gia hạn certificate production có nhiều replica

### 23.1. Bối cảnh

Gateway production có sáu replica và certificate server TLS sẽ hết hạn trong một khoảng thời gian ngắn. Certificate mới được cấp từ issuer hiện tại; mỗi replica có cơ chế reload riêng. Client bên ngoài có thể cache session và trust information.

### 23.2. Lập kế hoạch trước khi renew

- Kiểm inventory: SAN, issuer, key fingerprint, expiry và tất cả endpoint.
- Xác định replica, region, load balancer và ingress controller.
- Xác minh certificate mới đúng chain, SAN, EKU, key algorithm và TTL.
- Kiểm tra có thể overlap hai certificate hay không.
- Chọn canary, health check và điều kiện dừng.
- Chuẩn bị rollback/forward-fix và owner trực.
- Xác định khi nào được retire/revoke certificate cũ.

### 23.3. Thực hiện theo cohort

1. Issue certificate/key version mới.
2. Cài trên một replica canary.
3. Kiểm endpoint trình fingerprint mới và handshake từ client.
4. Theo dõi TLS errors, latency và application health.
5. Rollout các replica còn lại theo cohort.
6. Kiểm mọi region/edge node.
7. Xác nhận không còn traffic dùng certificate cũ theo tiêu chí phù hợp.
8. Retire/revoke certificate cũ khi an toàn và được policy cho phép.

### 23.4. Khi một replica không reload

Không đánh dấu rotation hoàn tất. Xác định:

- Replica còn dùng file/Secret version nào.
- Process có reload được không.
- Proxy/ingress có cache certificate không.
- Node/CSI/agent có lỗi phân phối không.
- Có thể restart/rollout an toàn không.
- Nếu cần, có thể loại replica khỏi traffic trong lúc sửa không.

Catalog phải hiển thị partial rollout/verification pending để owner và SRE hiểu đúng trạng thái.

## 24. Tình huống C: partner mTLS yêu cầu CA rollover

### 24.1. Bối cảnh

Một đối tác sẽ thay CA intermediate. orders-api dùng client certificate để kết nối partner endpoint; partner cũng xác minh certificate của client. Hai bên cần phối hợp chuyển trust mà không làm gián đoạn giao dịch.

### 24.2. Những dependency cần ghi nhận

- Partner trust bundle hiện tại và phiên bản mới.
- CA chain mới và thời điểm bắt đầu tin cậy.
- Client certificate hiện tại, issuer và expiry.
- Client pinning hoặc allowlist public key nếu có.
- Lịch rollout partner/client và cửa sổ test.
- Contact security/operations hai bên.
- Quy trình revoke khẩn cấp nếu CA cũ bị compromise.

### 24.3. Kế hoạch chuyển đổi

1. Nhận fingerprint/chain mới qua kênh xác minh độc lập.
2. Kiểm certificate chain và policy với partner.
3. Thêm CA mới vào trust bundle client theo change plan.
4. Xác minh client đã nhận trust bundle mới.
5. Test handshake với endpoint dùng chain mới.
6. Phối hợp partner chuyển dần certificate/issuer.
7. Theo dõi giao dịch thật và handshake errors.
8. Loại CA cũ khi mọi consumer đã chuyển và không còn dependency.

Nếu CA cũ bị compromise, không dùng kế hoạch overlap thông thường; incident owner cần quyết định distrust và chuyển đổi khẩn cấp.

## 25. Workshop: thiết kế certificate lifecycle cho IDP

### 25.1. Bối cảnh

Một tổ chức có ba nhu cầu:

**A. orders-api staging:** service mới gọi payments-api qua mTLS, được tạo từ software template.

**B. public-gateway production:** gateway có certificate server TLS, sáu replica và yêu cầu renew tự động.

**C. partner-connector production:** kết nối mTLS với đối tác, đang dùng certificate từ CA sắp rollover.

Platform có service catalog, self-service API, workload identity provider, PKI issuer và secret manager. Đội vận hành chưa có inventory thống nhất và thường chỉ phát hiện certificate hết hạn qua sự cố.

### 25.2. Nhiệm vụ A — lập inventory

Với từng workload, xác định:

- Service/technical owner và môi trường.
- Certificate purpose/profile, SAN, issuer và trust domain.
- Key reference, algorithm, exportability và nơi lưu.
- Consumer/replica/peer và trust bundle version.
- Issued_at, not_after, renewal window và status.
- Renewal/revoke controller và incident owner.

Không đưa private key vào inventory.

### 25.3. Nhiệm vụ B — thiết kế state machine

Vẽ các trạng thái từ request tới active, renewal_due, issuing_new, deploying, verifying, retiring_old, revoked và retired. Bổ sung trạng thái partial/unknown/reconciling khi phù hợp. Nêu rõ sự kiện nào cho phép chuyển trạng thái và principal nào được thực hiện.

### 25.4. Nhiệm vụ C — viết policy profile

Tạo profile cho:

- Client mTLS staging của orders-api.
- Server TLS production của public-gateway.
- Partner client mTLS production.

Mỗi profile phải nêu issuer, SAN scope, algorithm/key usage, TTL, approval, key storage, renewal và revocation. Dùng domain/trust domain giả trong bài tập.

### 25.5. Nhiệm vụ D — kiểm thử

Thiết kế tối thiểu tám test:

1. Requester hợp lệ nhận đúng certificate profile.
2. Requester xin SAN ngoài scope bị deny.
3. Workload staging không nhận certificate production.
4. Client reject certificate sai hostname.
5. Workload không export được key khi policy yêu cầu non-exportable.
6. Rotation chưa complete khi một replica còn certificate cũ.
7. CA rollover chỉ retire CA cũ sau khi consumer verification đạt.
8. Revoked certificate không còn được chấp nhận theo semantics đã định.

Thêm test issuer outage, clock skew, KMS quota và trust bundle rollout incomplete.

### 25.6. Mẫu decision record

~~~yaml
# Mẫu workshop, không phải cấu hình PKI production.
decision_id: orders-api-staging-mtls
service:
  id: orders-api
  environment: staging
  owner: orders-team
identity:
  trust_domain: spiffe://corp.example
  workload_ref: orders-api-staging
certificate:
  profile: internal-service-mtls
  issuer: nonproduction-intermediate
  san_scope: orders-namespace-only
  key_algorithm: ECDSA-P256
  key_exportable: false
  renewal: automatic
  rotation_verification: runtime_handshake
trust:
  peer: payments-api-staging
  bundle_version: staging-trust-v4
guardrails:
  - "No private key in Git, image, CI output or catalog"
  - "SAN ownership is verified"
  - "Cross-environment issuance is denied"
  - "Active state requires consumer handshake verification"
status: proposed_for_pilot
~~~

### 25.7. Câu hỏi tự kiểm tra

1. Certificate và private key khác nhau thế nào?
2. Vì sao chữ ký CSR hợp lệ không chứng minh requester sở hữu SAN?
3. Trust anchor và intermediate CA có vai trò gì?
4. Vì sao trust bundle cần version và rollout verification?
5. KMS/HSM không export private key nhưng vẫn cần authorization ra sao?
6. TLS authentication khác application authorization như thế nào?
7. Vì sao certificate issued không có nghĩa runtime đã sử dụng certificate mới?
8. Renewal khác key rotation và CA rollover như thế nào?
9. CRL và OCSP có giới hạn vận hành gì?
10. Revoke certificate có tự đóng connection hiện hữu không?
11. Khi nào overlap an toàn và khi nào phải revoke khẩn?
12. Vì sao certificate ngắn hạn cần control plane đáng tin cậy?
13. Làm thế nào inventory phát hiện orphan certificate?
14. Kubernetes Secret/CSI/service mesh có những trust boundary nào?
15. Nếu CA bị compromise, vì sao không nên chỉ áp dụng routine rollover?

## 26. Checklist nghiệm thu quản lý certificate, key và connection identity

### 26.1. Inventory và ownership

- [ ] Có inventory certificate, key reference, issuer, SAN, purpose, owner và consumer.
- [ ] Certificate và private key được phân loại riêng; bundle chứa key được nhận diện đúng.
- [ ] Mọi certificate production có service owner và technical consumer owner.
- [ ] Có nguồn đối chiếu giữa catalog, CA issuance records, KMS/HSM, runtime và endpoint scans.
- [ ] Có quy trình xử lý orphan/unmanaged/expired certificates.
- [ ] Trust bundle có version, fingerprint, owner và rollout state.

### 26.2. PKI, profile và key protection

- [ ] Root/intermediate/issuer hierarchy có trust boundary và owner rõ.
- [ ] Certificate profile giới hạn SAN, key usage/EKU, algorithm và TTL.
- [ ] CSR được kiểm principal, ownership và profile trước khi ký.
- [ ] Private key được tạo bằng nguồn random đáng tin cậy.
- [ ] Key storage phù hợp workload và exportability policy.
- [ ] KMS/HSM operation permissions được giới hạn theo principal/action/key/purpose.
- [ ] CA private signing key có protection, dual control và recovery policy phù hợp.
- [ ] Không có private key trong Git, image, artifact, CI output, log hoặc catalog.

### 26.3. Identity, TLS và runtime

- [ ] Workload identity được xác thực, không dựa vào service name tự khai.
- [ ] Trust domain và issuer được phân tách theo môi trường/mục đích khi cần.
- [ ] Client xác minh chain, SAN/hostname, validity, EKU và trust.
- [ ] TLS/mTLS không bị tắt hostname verification hoặc bỏ qua validation để chữa cháy.
- [ ] Authorization tầng ứng dụng được thực hiện sau TLS authentication.
- [ ] Kubernetes/CSI/service mesh/controller RBAC và effective access paths được kiểm tra.
- [ ] Runtime có cách reload/restart/reconnect và xác minh certificate version.
- [ ] Trust bundle được phân phối và xác minh ở mọi consumer trong scope.

### 26.4. Renewal, rotation, revoke và resilience

- [ ] Có renewal window dựa trên TTL, issuer latency, rollout và recovery time.
- [ ] Rotation state machine phân biệt issued, distributed, active, verified và retired.
- [ ] Routine rotation có canary/overlap khi an toàn và rollback/forward-fix plan.
- [ ] Key compromise có incident path và revoke khẩn cấp.
- [ ] CRL/OCSP/short-lived certificate semantics được kiểm ở client thực tế.
- [ ] CA rollover có trust bundle rollout, consumer verification và kế hoạch retire.
- [ ] KMS/HSM/issuer/identity outage có HA/DR, retry và reconciliation.
- [ ] Backup/recovery của key tuân policy; không tạo bản sao private key tùy tiện.
- [ ] Có cảnh báo expiry backlog, renewal failure, handshake errors và trust rollout incomplete.

### 26.5. Kiểm thử và trải nghiệm developer

- [ ] Có positive và negative tests cho issuance, SAN ownership, trust, TLS/mTLS và authorization.
- [ ] Có test certificate expiry, key rotation, revocation và CA rollover.
- [ ] Có test mọi replica/endpoint đã dùng certificate version mới.
- [ ] Test dùng CA/key/identity riêng, không dùng private key production.
- [ ] Catalog hiển thị owner, profile, expiry và state theo quyền.
- [ ] Developer có thể request/renew và theo dõi mà không cần CA admin hoặc export private key.
- [ ] Completion dựa trên runtime handshake/consumer verification, không chỉ issuer response.
- [ ] Có runbook, owner, support path và incident communication với partner khi cần.

## 27. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, certificate, private key và connection identity phải được quản lý như **một lifecycle có owner và consumer**, không phải những file được tạo một lần rồi quên. Service catalog giữ metadata và trạng thái; template/self-service API nhận ý định; policy kiểm requester, SAN, purpose và môi trường; PKI issuer cấp certificate; KMS/HSM hoặc runtime agent bảo vệ key; workload sử dụng identity để thiết lập kết nối; rotation controller gia hạn và xác minh consumer.

Một thiết kế tốt phân biệt **certificate issuance, key generation/use, TLS trust, application authorization, renewal, rotation, revocation và CA rollover**. Nó kiểm chứng endpoint thật đang trình đúng certificate, mọi replica đã chuyển và peer vẫn xác minh đúng trust chain. Khi key hoặc CA bị compromise, tổ chức có thể thu hồi danh tính, chuyển key/trust, khôi phục consumer và lưu audit mà không phát tán private key.

Đây là cách biến quản lý PKI từ một công việc thủ công, dễ quên hạn thành capability tự phục vụ có guardrails, có thể quan sát và vận hành được trong IDP.
