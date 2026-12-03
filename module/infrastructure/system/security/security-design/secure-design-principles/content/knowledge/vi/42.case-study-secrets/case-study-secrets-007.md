# Fail secure khi secret provider lỗi

Một nền tảng có thể áp dụng nguyên tắc đặc quyền tối thiểu, mã hóa dữ liệu và quản lý bí mật tập trung, nhưng vẫn gặp sự cố bảo mật nghiêm trọng khi **secret provider** (hệ thống cấp, lưu hoặc quản lý vòng đời secret) không sẵn sàng. Một số nhánh lỗi đặc biệt nguy hiểm: ứng dụng dùng mật khẩu hardcode để tiếp tục kết nối database, bỏ qua xác minh chứng chỉ TLS, lưu dữ liệu nhạy cảm dưới dạng plaintext khi KMS không thể mã hóa, giữ token đã bị thu hồi vô thời hạn hoặc chuyển sang tài khoản quản trị rộng vì credential thông thường hết hạn.

**Fail secure khi secret provider lỗi** nghĩa là hệ thống duy trì các bất biến bảo mật khi không thể lấy, xác minh, gia hạn, giải mã, luân phiên hoặc thu hồi bí mật theo cách thông thường. Nó không đồng nghĩa “mọi service lập tức dừng” hoặc “mọi request trả lỗi”: một số hoạt động có thể tiếp tục **bằng quyền và vật liệu mã hóa còn hợp lệ, đã được kiểm chứng và được chính sách cho phép**; các hoạt động không thể bảo đảm điều kiện này cần bị từ chối, giữ chờ hoặc chuyển sang chế độ suy giảm an toàn.

Bài thuộc chương **Case study secrets** của module **Security Design – Secure Design Principles**. Nội dung vận dụng các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, **giảm bề mặt tấn công** và đánh giá quyết định kiến trúc bằng bằng chứng trước khi triển khai.

> “Provider đang lỗi” không phải bằng chứng rằng người gọi được phép bỏ qua một bước bảo mật. Tình trạng thiếu một dependency có thể làm giảm khả dụng của chức năng, nhưng không được tự tạo quyền mới, làm yếu mã hóa, kéo dài hiệu lực secret trái chính sách hoặc làm sai kết quả audit.

**Case study xuyên suốt:** nền tảng học trực tuyến đa tenant có Learning API, Billing Service, Report Export Worker, Notification Service và database. Workload lấy database credential từ secret manager, gọi KMS để mã hóa dữ liệu xuất, dùng certificate hoặc token cho giao tiếp service-to-service và sử dụng API key để gửi thông báo qua nhà cung cấp ngoài tổ chức. Tất cả ví dụ, ID và thời gian trong bài chỉ nhằm minh họa thiết kế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt secret manager, KMS, certificate authority, token issuer và credential broker; nhận diện các kiểu lỗi khác nhau.
2. Giải thích **fail secure**, fail-closed, fail-open, degraded mode, availability và recoverability trong ngữ cảnh secrets.
3. Liệt kê tài sản, trust boundary và các thao tác phụ thuộc secret trong một kiến trúc nhiều service.
4. Thiết kế security invariants về tính hợp lệ, scope, expiry, revocation và bảo vệ bí mật.
5. Quyết định khi nào được sử dụng credential đã cache, connection đã thiết lập hoặc khả năng giải mã cũ.
6. Ngăn fallback sang hardcoded credential, wildcard IAM, TLS verification disabled hoặc plaintext storage.
7. Phân tích bootstrap identity, secret leases, rotation, caching, multi-region failover và quyền thu hồi.
8. Xử lý timeout, partial success, provider error và unknown outcome bằng retry/circuit breaker an toàn.
9. Xây dựng audit, metrics, health signals và runbook phục hồi không làm lộ secret.
10. Kiểm tra E2E, fault injection, canary và rollback để chứng minh hành động trái quyền không phát sinh khi provider lỗi.

## 2. Bối cảnh hệ thống và các thành phần quản lý secret

Từ “secret provider” thường được dùng rộng, nhưng mỗi loại hệ thống có **semantics** và failure mode khác nhau.

| Thành phần | Dịch vụ chính | Ví dụ tài sản | Lỗi đáng chú ý |
|---|---|---|---|
| Secret manager | Lưu và phân phối giá trị bí mật theo quyền | DB password, partner API key | Get secret timeout, stale version, access denied |
| Dynamic credential broker | Cấp credential có lease và thời hạn | DB role/password tạm | Không issue/renew/revoke được lease |
| KMS | Thực hiện thao tác với khóa và key policy | Data encryption key wrapping, decrypt | Encrypt/Decrypt denied/unavailable |
| HSM | Thực hiện hoặc bảo vệ thao tác khóa theo trust model | Private signing key | Device unavailable, quorum problem |
| Certificate authority/PKI | Cấp và quản lý chứng chỉ | mTLS certificate | Issue/renew/revocation status unavailable |
| Identity/token service | Cấp và xác thực danh tính/token | Workload token, signing key/JWKS | Token exchange/refresh unavailable |
| Workload identity platform | Chứng minh danh tính workload | Service account, attestation | Metadata/attestation/issuer failure |
| Config/feature-flag system | Cung cấp policy và cấu hình có tác động bảo mật | Secret reference, endpoint, trust roots | Stale config, insecure fallback |

**Không gộp mọi lỗi thành “Vault đang down” rồi áp dụng cùng một cách xử lý.** Một secret đã lấy hợp lệ và còn thời hạn khác với việc không thể xác minh peer; một KMS không giải mã được khác với việc certificate authority tạm ngừng cấp cert mới.

### 2.1. Secret, key và credential khác nhau ra sao?

- **Secret:** thông tin cần giữ bí mật, ví dụ API key, password hoặc bearer token.
- **Cryptographic key:** vật liệu dùng cho thuật toán mã hóa, giải mã, ký hoặc xác minh; một số khóa là private, public hoặc nằm trong HSM/KMS.
- **Credential:** bằng chứng để xác thực hoặc lấy quyền, có thể chứa secret, certificate, token hoặc khóa.
- **Lease:** sự cấp quyền hoặc cấp credential có thời hạn và điều kiện gia hạn.
- **Secret reference:** địa chỉ/ID trỏ tới secret, không phải nội dung secret.
- **Key version:** định danh phiên bản khóa; một hệ thống có thể cần decrypt bằng bản cũ nhưng encrypt bằng bản hiện hành.

Việc một khóa có tên trong KMS không bảo đảm mỗi thao tác đều cần network call tới KMS; một thiết kế envelope encryption có thể giữ data key tạm trong memory. Chính sách caching và thời hạn sử dụng phải được xác định rõ.

## 3. Case study: luồng lấy và dùng bí mật

~~~mermaid
flowchart LR
    U[Admin tenant A] --> G[API Gateway]
    G --> R[Report API]
    R --> P[Policy Service]
    R --> D[(Command DB + Outbox)]
    D --> Q[(Queue)]
    Q --> W[Export Worker]
    W --> LD[(Learning Database)]
    W --> K[KMS / Key Policy]
    W --> O[(Private Object Storage)]
    W --> N[Notification Service]
    N --> X[External Email Provider]
    R --> S[Secret Manager]
    W --> S
    N --> S
    R --> A[(Audit Pipeline)]
    W --> A
    S -.-> I[Workload Identity Authority]
    K -.-> I
~~~

### 3.1. Happy path giả định

1. Report API khởi động bằng workload identity được chứng thực, chỉ nhận credential cho resource cần thiết.
2. Người dùng tenant A yêu cầu xuất báo cáo, được xác thực và phân quyền theo action/course/resource.
3. Report API commit command/outbox rồi worker nhận lệnh hợp lệ.
4. Worker lấy hoặc sử dụng database credential còn hiệu lực, với quyền đọc **view báo cáo giới hạn tenant**.
5. Worker tạo report chỉ chứa các field đã được duyệt.
6. File được mã hóa và đặt vào object storage private theo chính sách; nếu dùng KMS, thao tác KMS cần được xác thực/ủy quyền.
7. Notification Service dùng API key có scope để gửi thông báo, không gửi raw report nếu không cần.
8. Audit ghi cả initiator, executor, kết quả bảo mật và trạng thái bền vững.

### 3.2. Fault path trọng tâm

Trong lúc hệ thống đang có nhiều job, Secret Manager và KMS bị gián đoạn. Một số worker đã có DB credential hợp lệ; một số vừa khởi động chưa lấy được credential. Một bản rotated API key chưa tới được Notification Service. Người dùng tiếp tục gửi request. **Thiết kế phải chọn chính xác chức năng nào tiếp tục, chức năng nào tạm dừng và dữ liệu nào tuyệt đối không được xử lý yếu hơn.**

## 4. Liệt kê tài sản và người chịu trách nhiệm

| Asset ID | Asset | Owner minh họa | Mục tiêu bảo vệ |
|---|---|---|---|
| SEC-01 | Workload identity/attestation | Platform/IAM | Xác thực không giả mạo |
| SEC-02 | DB dynamic credential | Data Platform | Bí mật, giới hạn quyền và thời hạn |
| SEC-03 | Partner API key | Notification/Integration | Bí mật, đúng recipient/scope, rotation |
| SEC-04 | KMS key và key policy | Security/Platform | Tính toàn vẹn, bí mật, khả dụng hợp lý |
| SEC-05 | Wrapped data key | Export Platform | Chỉ dùng đúng object/purpose |
| SEC-06 | mTLS private key/certificate | Platform Identity | Bí mật, peer validation, expiry |
| SEC-07 | Secret references/config | Service owner | Integrity, không trỏ nhầm môi trường |
| SEC-08 | Secret cache trong memory | Runtime owner | Chống lộ, đúng thời hạn |
| SEC-09 | Rotation/lease metadata | Secret Platform | Tính mới, revocation, audit |
| SEC-10 | Progress records và export file | Learning Data Owner | Confidentiality, integrity, privacy |
| SEC-11 | IAM role, access policy | Security owner | Không mở quyền trái phép |
| SEC-12 | Audit/security event | Security Operations | Đầy đủ, đúng ngữ nghĩa, không lộ |
| SEC-13 | Backup/recovery keys | DR/Platform | Khả năng khôi phục và quyền hạn |
| SEC-14 | CI/CD identity và artifacts | Build/Release owner | Không chèn credential hoặc code sai |

Asset inventory không được chứa password, token hay private key thực. Chỉ giữ tham chiếu, owner, classification, purpose, rotation policy và nguồn cấp. **Tài liệu kiểm kê cũng là một asset** vì có thể làm lộ topology và secret references nếu ai cũng đọc được.

### 4.1. Các bản sao secret thường bị quên

Secret có thể xuất hiện trong process environment, memory heap, container startup script, CI job variables, configuration snapshot, crash dump, shell history, debug log, support bundle hoặc backup. Quản lý đúng secret provider nhưng để bản sao plaintext ở những nơi này vẫn không an toàn.

## 5. Những trust boundary liên quan

| Boundary | Dữ liệu/quyền đi qua | Kiểm soát cần có |
|---|---|---|
| CI/CD → Runtime | Deployment identity, secret reference | Release approval, provenance, scoped IAM |
| Workload → Identity Authority | Bằng chứng danh tính | Attestation, issuer/audience validation |
| Workload → Secret Manager | Secret reference và permission | Workload AuthN, policy, TLS peer validation |
| Workload → KMS | Key operation, encryption context | Action/key/resource authorization |
| Secret Manager → Workload memory | Secret material | Minimize copies, expiry, memory exposure |
| Application → Database | DB credential và query | Scoped DB role, tenant filter, TLS |
| Worker → Object Storage | Sensitive file, encryption metadata | Private policy, encryption, TTL |
| Notification → External provider | API key và recipient | Scoped outbound auth, data minimization |
| Service → Telemetry | Error/secret metadata | Redaction, access control, retention |
| Control Plane → Policy | IAM/key/lease config | Separation of duties, audit/drift detection |
| Region A → Region B | Secret replication/failover | Trust, freshness, jurisdiction, key scope |

**Không tự tăng trust** vì Secret Manager và Workload cùng VPC hoặc cùng cloud account. Xác thực peer, quyền đọc đúng secret path, action/key policy và phân tách môi trường vẫn cần thiết.

## 6. Định nghĩa các bất biến secure failure

| ID | Bất biến | Dấu hiệu vi phạm |
|---|---|---|
| FS-01 | Workload không lấy secret nếu identity/policy chưa được xác minh | Fallback anonymous/admin |
| FS-02 | Không dùng secret quá expiry/revocation contract | Cache vô hạn, expired token |
| FS-03 | Không đổi sang credential rộng hơn khi provider lỗi | Root DB password, wildcard IAM |
| FS-04 | Không ghi sensitive data plaintext khi encryption bắt buộc | KMS lỗi rồi tắt mã hóa |
| FS-05 | Không bỏ TLS peer/certificate verification để phục hồi | insecureSkipVerify hoặc trust-all |
| FS-06 | Tenant/resource isolation vẫn đúng | Dùng shared DB admin để đọc mọi tenant |
| FS-07 | Không tạo object/export nhạy cảm khi thiếu bảo đảm bắt buộc | File public hoặc không encrypted |
| FS-08 | Không báo completed nếu commit/encryption chưa đạt | API 200 nhưng object chưa an toàn |
| FS-09 | Retry không làm sai actor, scope, purpose hoặc idempotency | Job lặp, secret đổi quyền |
| FS-10 | Rotation/revocation được áp dụng theo freshness policy | Token bị revoke vẫn dùng vô hạn |
| FS-11 | Lỗi không làm lộ secret qua response, log, trace hay DLQ | Debug trả secret value |
| FS-12 | Failure/degraded state được phát hiện và audit đúng | Collector chết mà vẫn báo healthy |
| FS-13 | Recovery không khôi phục secret/policy không còn hợp lệ | Restore credential cũ |
| FS-14 | Mỗi secret được dùng đúng audience, environment và action | Staging key chạm production |
| FS-15 | Hệ thống chỉ tiếp tục chức năng có đủ điều kiện an toàn độc lập | Export vẫn chạy khi không mã hóa |
| FS-16 | Người vận hành không thể tự sửa policy/tắt audit không có chứng cứ | Break-glass không được quản lý |

### 6.1. Bất biến phải kiểm chứng ở kết quả

Ví dụ FS-04 không được chứng minh chỉ bằng đoạn code gọi KMS. Phải inject lỗi KMS, kiểm tra **object thực tế, metadata encryption, khả năng tải và nội dung cuối**, đồng thời xác minh worker không dùng một đường ghi thay thế.

### 6.2. Nêu rõ security contract của một secret

“Credential còn dùng được” cần được diễn giải bằng **credential expiry, revocation semantics, policy freshness, service identity, purpose và thời hạn degraded mode**, không bằng việc một kết nối tình cờ vẫn thành công.

## 7. Fail-closed, fail-secure và safe degradation

### 7.1. Fail-closed theo hành động nhạy cảm

Nếu không thể xác minh identity để lấy secret hoặc không thể mã hóa dữ liệu theo chính sách, thao tác cần điều kiện đó nên bị **DENY/HOLD**. Không suy rằng availability luôn quan trọng hơn mọi điều kiện bảo mật.

### 7.2. Safe degradation

Một tính năng không phụ thuộc secret vừa lỗi có thể tiếp tục, ví dụ xem catalog công khai đã được phê duyệt, trong khi report export bị tạm dừng. Một service có DB connection hợp lệ đã tồn tại có thể tiếp tục một số query trong scope theo chính sách, nhưng phải xét expiry/revocation và khả năng hạn chế tác dụng mới.

### 7.3. Không dùng một nhãn cho mọi đường xử lý

| Chức năng | Dependency bị lỗi | Hành vi dự kiến |
|---|---|---|
| Tạo export chứa PII | KMS Encrypt không khả dụng | Không tạo plaintext export; HOLD/FAIL an toàn |
| Worker mở kết nối DB mới | Credential broker unavailable, không có credential hợp lệ | Không dùng root fallback |
| Worker đang có connection hợp lệ | Secret provider tạm offline | Có thể tiếp tục trong scope và thời hạn cho phép |
| Phát token đăng nhập | Signing service/khóa cần dùng unavailable | Không phát unsigned token |
| Xác minh token bằng public key còn hợp lệ | Key-fetch endpoint unavailable | Dùng trusted key cache chỉ khi freshness/revocation policy cho phép |
| Gửi email thông báo tùy chọn | Partner key unavailable | Queue giữ chờ, không log hoặc gửi key lạ |
| Đọc nội dung public | DB credential unaffected | Tiếp tục nếu không có security dependency mất |
| Restore backup encrypted | KMS Decrypt unavailable | Giữ backup, báo recovery degraded; không bỏ encryption |
| Rotate API key | Provider timeout | UNKNOWN/RECONCILE, không ghi đè trạng thái bằng phỏng đoán |
| Đổi admin role | Audit durability bắt buộc nhưng sink unavailable | Chỉ tiếp tục nếu durable evidence theo contract vẫn được bảo đảm |

Các quyết định này là **mẫu phân tích**. Hệ thống thật cần policy và risk owner phê duyệt, nhất là những đường tác động tới an toàn vật lý hoặc nghiệp vụ đặc thù.

## 8. Phân biệt lỗi đọc secret, dùng secret và thu hồi secret

Secret provider có thể lỗi ở nhiều giai đoạn:

1. **Issue/Read:** workload không lấy được secret mới.
2. **Renew:** không gia hạn credential/token/lease.
3. **Use:** secret đã có nhưng resource từ chối hoặc kết nối lỗi.
4. **Rotate:** không biết phiên bản nào hiện hành.
5. **Revoke:** lệnh thu hồi được gửi nhưng chưa có chứng cứ hiệu lực.
6. **Delete/Expire:** không biết secret/bản sao đã bị xóa hay chưa.
7. **Audit:** event truy cập hoặc thay đổi secret không được ghi nhận.
8. **Recover:** restore policy/key nhưng runtime còn reference/version cũ.

Một timeout của GetSecret khác với permission denied. Một lỗi cấp DB credential mới không giống việc DB ngắt các phiên đã tồn tại. Test plan cần **fault taxonomy** thay vì một nút “secret manager down”.

## 9. Phân loại lỗi của provider và phản ứng an toàn

| Lỗi | Nguyên nhân có thể | Điều không được làm |
|---|---|---|
| 401/Unauthenticated | Workload identity sai/hết hạn | Chuyển anonymous hoặc dùng key chung |
| 403/PermissionDenied | Policy chặn secret/action | Thử root/admin identity |
| 404/NotFound | Secret path/version sai | Tự chọn secret cùng tên ở tenant khác |
| 429/ResourceExhausted | Quota/throttling | Retry vô hạn, bỏ rate limit |
| Timeout/Unavailable | Network/service outage | Giả định secret đã được cấp/rotate |
| Malformed response | Schema/transport không hợp lệ | Parse thiếu field thành allow |
| Wrong version | Config/rotation skew | Dùng một giá trị cũ không giới hạn |
| Expired lease | Credential hết hiệu lực | Dùng stale credential trái policy |
| TLS verification failure | Peer hoặc trust chain không hợp lệ | Tắt certificate validation |
| Policy unknown | Không xác minh quyền | Default allow |
| Clock skew | Expiry/not-before không thống nhất | Kéo dài thời hạn tùy tiện |
| Partial success | Rotate/issue đã commit nhưng ACK mất | Tạo thêm secret mới liên tục |
| Region partition | Không truy cập được nguồn có thẩm quyền | Dùng replica stale không có guard |
| Audit pipeline outage | Không xác nhận event | Ghi success giả hoặc im lặng |

### 9.1. Permanent vs transient

Một lỗi 403 thường cần sửa quyền có kiểm soát, không phải retry nhanh hơn. Timeout/429 có thể transient, nhưng **retry không thể biến action không được phép thành action được phép**. Giới hạn thời gian, số lần retry và scope cần được giữ nguyên.

### 9.2. UNKNOWN là trạng thái cần thiết

Nếu rotate secret đã thực hiện nhưng response timeout, không nên tự ghi “rotation failed” hoặc tạo nhiều phiên bản mà không kiểm tra trạng thái có thẩm quyền. Đánh dấu UNKNOWN, query provider khi phục hồi, đối soát identity/version và audit.

## 10. Vòng đời secret và cache

Một secret có thể trải qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Issued: provider approves
    Requested --> Denied: invalid identity/policy
    Issued --> Active: delivered within scope
    Active --> Renewing: rotation/lease renewal
    Renewing --> Active: valid updated version
    Renewing --> Grace: bounded policy-approved overlap
    Active --> Revoked: explicit revocation
    Active --> Expired: expiry reached
    Grace --> Expired: grace deadline
    Grace --> Revoked: revoke old version
    Expired --> [*]
    Revoked --> [*]
    Denied --> [*]
~~~

Sơ đồ chỉ mô tả một lifecycle khái niệm; mỗi provider có semantics riêng. Một cached credential có thể hết lease nhưng database session vẫn tồn tại; kiểm soát phiên và cách thu hồi cần được kiểm chứng riêng.

### 10.1. Cache có lợi gì?

Cache giảm số lần gọi provider, hạn chế latency và giúp hệ thống chịu outage ngắn nếu chính sách cho phép tiếp tục dùng **bản đã xác minh, còn hợp lệ**.

### 10.2. Cache có rủi ro gì?

- Secret bị thu hồi nhưng app không biết.
- Credential cũ ở nhiều instance sau rotation.
- Cache version không đồng nhất giữa các vùng.
- Thời hạn cache dài hơn expiry của secret.
- Memory dump, debug và crash dump làm lộ plaintext.
- Cache bị dùng chung giữa tenant/service/environment.
- Một bản sao lỗi không thể làm sạch ngay.
- “Grace period” trở thành ngoại lệ vô thời hạn.

### 10.3. Cách quyết định TTL

TTL hiệu dụng cần **không vượt những giới hạn bắt buộc** từ credential/lease, security policy và revocation semantics. Nếu cần freshness mạnh hơn cho secret rủi ro cao, có thể phải kiểm tra provider hoặc dùng phiên ngắn hơn; không được coi local cache là thẩm quyền độc lập.

### 10.4. Bounded degradation

Chỉ cho phép dùng secret cached khi **đã xác thực nguồn, còn hợp lệ, đúng audience/action/tenant, không có tín hiệu revoke bắt buộc bị bỏ qua và còn trong thời hạn degraded budget**. Hết budget thì ngừng hành động cần secret đó; không âm thầm reset thời hạn khi process restart.

## 11. Credential hợp lệ đang ở memory có thể dùng tiếp không?

Không có đáp án chung “có” hoặc “không”. Phải phân biệt **secret type, cơ chế sử dụng và yêu cầu revocation**.

### 11.1. Static API key đã được cấp

Nếu key còn hợp lệ ở phía provider, workload có thể thực hiện những request trong scope đã cho phép theo policy caching. Tuy nhiên nếu key bị rotate/revoke và instance chưa cập nhật, request có thể bị từ chối hoặc gây rủi ro nếu old key vẫn còn hiệu lực quá lâu. Phải có rotation overlap được duyệt và deadline.

### 11.2. Dynamic database credential

Một credential có lease thường có thời hạn và có thể bị thu hồi khi lease hết hoặc provider thực thi revoke. Tuy nhiên **không nên suy rằng mọi kết nối DB sẽ tự ngắt tại đúng expiry**: behavior phụ thuộc database, role/session semantics và cách broker revoke. Nếu quyền đọc dữ liệu quan trọng, test các phiên đã mở khi lease hết/revoke.

### 11.3. X.509 certificate

Chứng chỉ có notBefore/notAfter và có thể có cơ chế revocation tùy PKI. Service đã có certificate còn hiệu lực có thể tiếp tục xác thực theo policy nhưng phải kiểm tra peer chain/hostname/identity và freshness của revocation khi yêu cầu. Không tự tắt kiểm tra chứng chỉ nếu CA/OCSP endpoint lỗi; có thể cần chính sách revocation riêng theo độ rủi ro.

### 11.4. JWKS/public-key cache

Khóa công khai phục vụ **verify** không phải secret plaintext. Dùng trusted key cache có thể hợp lý trong outage nếu issuer, key ID, freshness và policy cho phép; không dùng một public key không rõ nguồn hoặc chấp nhận token unsigned. Việc issuer đổi signing key và cache cũ có thể làm từ chối token mới; đây là trade-off availability cần thiết kế.

## 12. Bootstrap identity: lấy secret đầu tiên bằng gì?

Một vòng lặp không an toàn thường xuất hiện: ứng dụng cần credential để truy cập Secret Manager, nhưng lại lưu credential truy cập provider trong source code hoặc Docker image.

### 12.1. Mô hình bootstrap đúng hướng

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant P as Platform Identity
    participant S as Secret Provider
    participant D as Database
    W->>P: Attest workload identity
    P-->>W: Short-lived identity token
    W->>S: Request DB credential (audience/scope)
    S->>S: Verify identity, policy and path
    S-->>W: Scoped leased credential
    W->>D: Connect with TLS + scoped identity
    D-->>W: Authorized query result
~~~

Một ví dụ là cloud workload identity, Kubernetes service account token với issuer/audience đúng hoặc một cơ chế attestation phù hợp. Chi tiết phụ thuộc hạ tầng. Cốt lõi là **runtime nhận được danh tính có nguồn tin cậy**, không cần một admin password hardcode lâu dài.

### 12.2. Những anti-pattern bootstrap

- Commit root secret vào repository.
- Gắn service-account key dài hạn vào image.
- Dùng một API token provider cho mọi service.
- Cho phép bất kỳ pod/container nào đọc mọi secret path.
- Nhận tenant hoặc environment từ header chưa xác minh.
- Tắt TLS peer validation cho “nội bộ”.
- Dùng token của staging để truy cập secret production.

### 12.3. Khi identity authority cũng outage

Không thể lấy identity mới không nghĩa các identity cũ đều trở thành hợp lệ mãi. Thiết kế cần hợp đồng cho token/cert đang sống, hạn dùng, revocation, khả năng restart và offline verifier. Startup của service mới có thể tạm thất bại an toàn, trong khi các instance đã được xác thực vẫn xử lý trong scope được phép.

## 13. Bảng quyết định cho workload theo trạng thái provider

| Trạng thái | Secret đã cache | Action | Kết quả được xét |
|---|---|---|---|
| Provider khỏe, identity hợp lệ | Không có | Read needed secret | ALLOW nếu policy cho phép |
| Provider khỏe, workload bị DENY | Bất kỳ | Get sensitive secret | DENY; không fallback |
| Provider timeout ngắn | Valid, scoped, unexpired | Existing low-risk operation | Có thể tiếp tục trong bounded policy |
| Provider timeout | Không có/expired | New sensitive operation | HOLD/FAIL |
| Provider timeout | Valid nhưng revoke state unknown | Privilege/high-impact action | DENY/HOLD nếu freshness bắt buộc |
| KMS Encrypt unavailable | Không thể đáp ứng encryption | New export chứa PII | Không ghi plaintext |
| KMS Decrypt unavailable | Wrapped key không giải được | Read encrypted data | Không bypass key control |
| Cert expired | Local cert cũ | New mTLS connection | Không dùng expired cert |
| Rotation ACK lost | Phiên bản không xác định | Rotate again | Reconcile trước retry |
| Quota exceeded | Existing valid token | Dependency call | Backoff bounded, không mở quyền |
| Secret path trỏ sai tenant | Có key khác cùng tên | Any | DENY, không chọn bí mật gần giống |
| Provider phục hồi | Có stale cache | New requests | Refresh/revalidate theo policy |

### 13.1. Mọi ô “có thể” đều cần điều kiện

Dùng credential còn hợp lệ cho một tác vụ có thể phù hợp **chỉ khi** policy cho phép, không có yêu cầu freshness nghiêm ngặt bị vi phạm và không bỏ qua dấu hiệu thu hồi. Không nên có mã nguồn kiểu “provider lỗi thì dùng mọi thứ còn trong memory”.

## 14. Database connection pool và lease expiry

Pool kết nối là điểm dễ bị bỏ sót trong secret outage.

### 14.1. Kịch bản

Report Worker có 20 kết nối DB dùng credential tạm. Secret Broker outage; credential gần hết lease. Một số kết nối vẫn chạy. Developer mở connection mới bằng root password đọc từ biến môi trường khi credential mới không thể lấy.

Đây là **privilege escalation trong đường phục hồi**, không phải resiliency.

### 14.2. Thiết kế an toàn

- DB role có quyền **đúng bảng/view/action**, không phải admin.
- Credential issuance gắn workload identity và môi trường.
- Pool theo dõi expiry/rotation; không tạo connection mới với secret expired.
- Có lịch chủ động rotate/renew trước hạn, jitter hợp lý để tránh hàng loạt refresh cùng lúc.
- Khi không refresh được, giới hạn concurrency hoặc chuyển HOLD/DEGRADED.
- Kiểm tra phiên đã tồn tại khi revocation/expiry theo semantics DB.
- Không log password, DSN có credential hoặc environment secret.
- Không biến retry 403 thành request dùng tài khoản khác quyền cao hơn.

### 14.3. Test lease expiry thật

Dùng synthetic DB role có lease ngắn trong staging; không chỉ mock đồng hồ. Kiểm tra cả tạo kết nối mới, phiên đang mở, quyền sau revoke, query tenant khác, pool drain và khôi phục khi broker hoạt động lại.

## 15. KMS outage và envelope encryption

KMS có thể quản lý khóa gốc/key-encryption-key (KEK), trong khi ứng dụng dùng data-encryption-key (DEK) cho dữ liệu thực. Mô hình thường được gọi là **envelope encryption**.

~~~mermaid
flowchart LR
    W[Export Worker] --> K[KMS GenerateDataKey / Wrap]
    K --> D[Data key + wrapped key]
    D --> E[Encrypt report with data key]
    E --> O[(Private encrypted object)]
    D --> M[Metadata: wrapped key + key version]
    M --> O
~~~

### 15.1. Khi KMS Encrypt/GenerateDataKey lỗi

Nếu contract yêu cầu mọi report PII được mã hóa bằng khóa quản lý tập trung, không được ghi plaintext hoặc dùng khóa cố định hardcode. Có thể **tạm dừng bước xuất**, giữ command đang chờ và retry có giới hạn sau khi provider phục hồi.

### 15.2. Khi KMS Decrypt lỗi

Không thể giải dữ liệu được mã hóa cần thông báo hoặc thực hiện degraded mode. Không tự tạo key thay thế rồi coi ciphertext cũ đã được giải. Nếu đã cache plaintext DEK hợp lệ, việc tiếp tục sử dụng phải theo policy về **memory protection, key lifetime, revocation và phạm vi**. Không khẳng định việc cache luôn an toàn.

### 15.3. Khác nhau giữa encrypt và decrypt bằng key cũ

Trong rotation, có hệ thống cho phép **decrypt dữ liệu cũ bằng key version lịch sử** nhưng chỉ **encrypt dữ liệu mới bằng key hiện hành**. Đây là key lifecycle hợp lệ nếu policy cho phép; không đồng nghĩa được phép tiếp tục tạo dữ liệu mới bằng key đã bị revoke hoặc hết hạn.

### 15.4. Encryption context phải được kiểm tra

Một số KMS hỗ trợ authenticated encryption context/associated data cho tenant, object hoặc purpose. Cần cấu hình chính xác, không dùng metadata do client tự khai như authority. Test decrypt nhầm tenant/context bị từ chối khi thiết kế dựa vào cơ chế này.

### 15.5. Tránh nhầm encryption at rest với authorization

Một file đã mã hóa có thể vẫn bị tải bởi người sai quyền. Object ACL, link TTL, download authorization và bảo vệ DEK đều là những lớp độc lập.

## 16. TLS, mTLS, certificate expiry và revocation

Secret/certificate provider outage có thể khiến service không nhận certificate mới.

### 16.1. Không bỏ xác thực peer

Không dùng tùy chọn bỏ xác thực chứng chỉ/hostname hoặc trust-all certificate để “phục hồi nhanh”. Điều này mở đường cho giả mạo peer và đánh cắp secret/credential qua một kết nối tưởng là nội bộ.

### 16.2. Trường hợp cert đang còn hợp lệ

Nếu service đã có cert hợp lệ, key được bảo vệ và cơ chế xác minh peer vẫn đạt policy, nó có thể tiếp tục hoạt động đến hạn. Tuy nhiên cần xác định downtime budget của CA, revocation check, rotation overlap và hành vi khi certificate thực sự hết hạn.

### 16.3. Test cần có

- Cert expired/not-yet-valid.
- Sai issuer/trust root.
- Sai hostname/service identity.
- Sai certificate audience hoặc workload binding theo phương thức xác thực áp dụng.
- Không cấp/renew cert được trong outage.
- Revocation info unavailable theo policy.
- Cert/key version mismatch.
- Môi trường staging/prod dùng sai trust root.
- Server chuyển vùng/instance nhưng peer identity không tương ứng.

### 16.4. Phân biệt mTLS với business authorization

Kể cả khi mTLS PASS, Export Worker vẫn phải bị từ chối khi cố đọc bảng Billing không được cấp. AuthN của workload và AuthZ theo resource/action là hai điều kiện khác nhau.

## 17. Rotation: không gây fail-open trong cửa sổ chuyển phiên bản

Rotation thường cần một khoảng thời gian có **current và previous version** để chuyển dần các consumer. Điều này tăng tính liên tục nhưng cũng tạo cơ hội giữ key cũ quá lâu.

### 17.1. Lộ trình minh họa

~~~mermaid
sequenceDiagram
    participant O as Rotation Controller
    participant S as Secret Provider
    participant W as Workload
    participant P as Partner/DB
    O->>S: Create new scoped version
    S-->>O: Version N+1
    O->>P: Activate new credential under controlled plan
    O->>W: Notify refresh
    W->>S: Fetch version N+1 using verified identity
    S-->>W: Version N+1
    W->>P: Verify new connection/auth
    O->>P: Revoke old version N when criteria met
    O->>S: Mark rotation complete with evidence
~~~

Quy trình thật có thể đảo thứ tự hoặc cần handshake khác tùy provider. Quan trọng là **có định nghĩa trạng thái và bằng chứng**, không chỉ dựa vào một event “rotation completed”.

### 17.2. Khi rotate thất bại giữa chừng

Nếu new secret đã cấp nhưng chưa được consumer sử dụng, không được tự revoke old key trước khi xác minh khả năng chuyển tiếp theo plan; cũng không được mở rộng thời hạn old key vô hạn. Cần rollback hoặc tiếp tục theo **cửa sổ overlap được duyệt**, đo consumer adoption và owner chịu trách nhiệm.

### 17.3. Khi ACK mất

Rotation controller có thể timeout sau khi provider đã tạo secret. Trạng thái là UNKNOWN; query authoritative version, không tự tạo thêm N+2 theo retry không idempotent.

### 17.4. Test mixed versions

Chạy producer/consumer N/N+1 trong thời gian rollout. Đảm bảo old consumer khi gặp secret version mới không chuyển sang default key hoặc bỏ kiểm tra; new consumer không dùng old version sau revoked deadline.

## 18. Revocation trong lúc provider bị phân vùng

**Revocation** đặc biệt khó khi provider không thể liên lạc với mọi consumer.

### 18.1. Vấn đề

Một token bị nghi lộ và được đánh dấu revoked tại vùng A. Vùng B đang partition chỉ có cached token validation state cũ. Nếu B tiếp tục cho phép đến hết TTL rất dài, attacker có cửa sổ hoạt động.

### 18.2. Lựa chọn bảo vệ

- Credentials ngắn hạn và giới hạn scope, giảm thời gian exposure.
- Cơ chế policy/version epoch hoặc revocation list có freshness budget.
- Từ chối tác vụ có tác động cao khi freshness không bảo đảm.
- Token exchange/online introspection cho action yêu cầu revoke nhanh.
- Phân tách quyền của workload để stolen token không có blast radius lớn.
- Network/IAM deny ở resource đích khi có thể, độc lập với provider cấp token.
- Cách cô lập vùng/tenant bị ảnh hưởng trong incident.

### 18.3. Không hứa revoke tức thời nếu kiến trúc không hỗ trợ

Nếu bearer token còn hiệu lực độc lập và resource không kiểm tra revocation online, việc “đánh dấu revoked ở provider” không tự khiến token bị từ chối ngay. Contract phải ghi **maximum effective revocation delay** và test tại resource đích.

### 18.4. Test partition

Dùng synthetic credential có quyền tối thiểu, giữ bản sao validator/consumer ở trạng thái stale trong phạm vi test; phát revoke, tạo thao tác nhạy cảm và xác minh rằng ứng dụng theo đúng policy: DENY/HOLD sau freshness deadline hoặc xử lý theo cơ chế có bằng chứng phù hợp.

## 19. Multi-region replica và fallback provider

Đặt secret replica ở nhiều vùng có thể cải thiện availability nhưng cũng tạo **hai nguồn trạng thái khác nhau**.

### 19.1. Những điều phải hỏi

- Region nào là authority để cấp/rotate/revoke?
- Replication có đảm bảo version và revocation ordering không?
- Client chọn failover endpoint theo cấu hình có nguồn tin cậy hay tự động chấp nhận URL chưa kiểm chứng?
- Key/secret có được phép xuất sang vùng khác theo data policy không?
- Identity/token của region A có được dùng ở B không?
- Replica thiếu policy update thì có được cấp secret mới không?
- Cần audit nguồn vùng và thời điểm failover thế nào?

### 19.2. Fallback hợp lệ khác insecure fallback

**Hợp lệ:** chuyển sang provider replica cùng trust policy, kiểm chứng được phiên bản/issuer và quyền, với freshness được thiết kế trước.

**Không hợp lệ:** chuyển sang một HTTP endpoint không xác thực, bucket text chứa plaintext secret hoặc secret cùng tên ở môi trường khác. Sự có mặt của một bản sao không đủ nếu không chứng minh được **nguồn gốc, quyền và phiên bản**.

### 19.3. Split-brain rotation

Hai vùng cùng phát một phiên bản mới có thể khiến consumer dùng giá trị không thống nhất. Thiết kế cần xử lý conflict bằng nguồn thẩm quyền, version monotonic hoặc quy trình rõ; không dùng “key nào đang kết nối được thì coi là đúng” cho các trường hợp có ảnh hưởng bảo mật.

## 20. Circuit breaker, timeout và retry

Một provider outage có thể gây **retry storm** làm hệ thống kém khả dụng hơn. Nhưng tối ưu retry không được thay đổi quyền.

### 20.1. Nguyên tắc

- Có timeout và retry budget theo loại thao tác.
- Chỉ retry transient faults được phân loại.
- Exponential backoff và jitter có giới hạn.
- 401/403 không retry bằng credential khác quyền rộng hơn.
- Respect rate limits/quota theo contract.
- Circuit breaker giảm áp lực provider khi unhealthy.
- Khi breaker open, trả DENY/HOLD hoặc dùng **valid bounded cache theo policy**, không default allow.
- Ghi reason category, không log raw secret.
- Có recovery probe và state reconciliation sau khi provider hồi phục.

### 20.2. Bảng theo thao tác

| Thao tác | Retry có thể phù hợp? | Điều kiện |
|---|---|---|
| Read same secret version | Có, nếu transient | Timeout budget, identity/scope giữ nguyên |
| Lease renewal | Có, theo semantics provider | Không kéo dài lease local trái phép |
| Rotate secret | Chỉ khi idempotency/state rõ | Query phiên bản sau unknown outcome |
| Revoke credential | Có kiểm soát | Theo dõi effective revoke và alert |
| KMS Encrypt | Có thể nếu request được thiết kế đúng | Không ghi plaintext trong lúc chờ |
| KMS Decrypt | Có thể theo budget | Không bỏ key authorization/context |
| Certificate verification | Không “retry bằng trust-all” | Giữ TLS peer validation |
| PermissionDenied | Thường không | Chuyển xử lý owner/config, không bypass |
| Get secret from wrong tenant | Không | DENY và phát hiện mapping sai |

### 20.3. Tránh circuit breaker làm mù monitoring

Breaker open có thể giảm số lỗi provider được ghi, nhưng phải có **metrics riêng cho reject/hold, cache age, open duration và pending operations**, nếu không dashboard có vẻ đã phục hồi dù hệ thống đang từ chối nhiều tác vụ nhạy cảm.

## 21. Pseudocode: lấy secret theo fail-secure contract

~~~text
function acquireScopedCredential(request, verifiedWorkload):
    if not verifyWorkloadIdentity(verifiedWorkload):
        return DENY("INVALID_WORKLOAD")

    if request.secretRef not in allowlistedReferences(verifiedWorkload):
        return DENY("SECRET_NOT_AUTHORIZED")

    if not validatePurposeAndEnvironment(request):
        return DENY("INVALID_SCOPE")

    try:
        secret = provider.get(
            reference=request.secretRef,
            identity=verifiedWorkload,
            requestedVersion=request.version
        )

        if not authenticateProviderResponse(secret):
            return DENY("UNTRUSTED_PROVIDER_RESPONSE")
        if not validateVersionScopeExpiryAndPolicy(secret, request):
            return DENY("INVALID_SECRET_STATE")

        cacheForBoundedLifetime(secret, policy=request.cachePolicy)
        return SECRET_HANDLE(secret)

    catch TemporaryUnavailable:
        cached = boundedMemoryCache.lookup(
            workload=verifiedWorkload,
            reference=request.secretRef
        )

        if cached != null and
           policyPermitsOfflineReuse(request.action) and
           cached.isWithinApprovedFreshnessAndExpiry() and
           cached.matchesAudiencePurposeAndEnvironment() and
           noMandatoryRevocationConditionIsUnverified(cached):
            emitDegradedSignal("VALID_CACHED_SECRET_IN_USE")
            return SECRET_HANDLE(cached)

        emitDegradedSignal("SECRET_UNAVAILABLE")
        return HOLD_OR_FAIL("NO_VALID_CREDENTIAL")

    catch PermissionDenied:
        emitSecurityEvent("SECRET_ACCESS_DENIED")
        return DENY("SECRET_ACCESS_DENIED")
~~~

### 21.1. Giải thích điều kiện

- SECRET_HANDLE biểu thị interface hạn chế truy cập vào vật liệu bí mật; implement thực tế phải hạn chế copy/log và dọn khi phù hợp.
- Không được đổi workload identity sau PermissionDenied.
- Nếu policy bắt buộc online revocation/freshness, điều kiện reuse phải trả **false**, dù cached credential có thể dùng kỹ thuật.
- Nếu provider timeout nhưng response đã có thể xảy ra, cần phân biệt **read-only lookup** với một operation sinh state như rotate/renew.
- Hàm chỉ là pseudocode, không thay thế threat model hay test phù hợp provider.

### 21.2. Tách quyền của call site

Không có một hàm getSecretOrFallback toàn hệ thống với nhánh “dùng old secret”. Mỗi operation/action có risk class và contract riêng. Ví dụ Notification Service có thể queue thông báo, trong khi Export Worker không thể bỏ mã hóa.

## 22. Secret provider lỗi ở startup

Một service cần DB credential để khởi động. Nếu Secret Manager unavailable, có thể có hai tình huống:

1. **Không có credential hợp lệ:** service không được kết nối bằng tài khoản dự phòng quyền rộng. Startup/readiness có thể FAIL cho các chức năng cần DB.
2. **Đã có credential trong secure memory hoặc pool hợp lệ:** một instance đang chạy có thể tiếp tục một tập thao tác được phép trong bounded degradation, không có nghĩa instance mới được phép sao chép secret tùy tiện.

### 22.1. Liveness khác readiness

- **Liveness:** process còn khả năng vận hành, không nhất thiết có secret mới.
- **Readiness:** instance có thể phục vụ những request cụ thể theo policy.
- **Security readiness:** các dependency bắt buộc cho action nhạy cảm còn được đáp ứng.

Không nên báo fully ready chỉ vì process trả 200 cho /health nếu API export không còn mã hóa hoặc credential đã hết hạn.

### 22.2. Không đưa secret vào health response

Health endpoint có thể trả category và trạng thái degraded, không được trả raw secret, key version nhạy cảm hoặc toàn secret reference. Chỉ người có quyền vận hành mới xem thông tin sâu hơn.

### 22.3. Tránh restart storm

Nếu toàn bộ pod restart vì secret provider lỗi, workload có thể tăng áp lực khi provider phục hồi, đồng thời mất các kết nối hợp lệ. Thiết kế startup/retry, readiness, backoff và rollout cần phối hợp nhưng **không giảm các điều kiện xác thực và quyền**.

## 23. Secret expiry trong worker chạy dài

Export Worker có thể xử lý file trong thời gian dài hơn TTL của token/credential.

### 23.1. Ba điểm quyết định

- **Before execution:** command còn hợp lệ và worker có quyền không?
- **Before each sensitive external action:** credential/lease còn hiệu lực theo contract không?
- **Before final commit/download grant:** file đã được mã hóa, lưu private, policy chưa bị vi phạm và outcome có thể chứng minh không?

### 23.2. Một job không được tự kéo dài quyền

Nếu job được enqueue khi actor còn quyền nhưng policy yêu cầu reauthorization khi chạy, worker phải kiểm tra lại. Nếu credential hết hạn giữa job, không dùng credential admin để hoàn tất. Có thể dừng checkpoint, hủy hoặc retry trong budget theo quy tắc idempotent.

### 23.3. Chia job thành phase có trạng thái

| Phase | Khi secret provider lỗi | Trạng thái an toàn |
|---|---|---|
| Accepted | Policy và command đã commit | Pending/accepted |
| Read data | DB credential unavailable | Wait/fail, không DB root |
| Transform | Chưa cần secret mới | Chỉ tiếp tục nếu data scope còn hợp lệ |
| Encrypt | KMS không sẵn | Không tạo plaintext output |
| Upload | Storage credential lỗi | Giữ temporary state có bảo vệ/cleanup |
| Publish link | Signing/key policy unavailable | Không phát unsigned/public link |
| Notify | Partner API key unavailable | Queue thông báo, không tạo credential khác |
| Complete | Không đủ chứng cứ artifact | Không báo completed giả |

### 23.4. Kiểm chứng delayed side effect

API trả lỗi vì provider unavailable nhưng worker có thể retry sau đó. Test phải đợi trong observation window phù hợp và kiểm tra **không xuất hiện object hoặc email trái scope muộn**, không chỉ nhìn response ngay.

## 24. Token signing và verify khi issuer unavailable

Một identity provider có thể có hai loại thao tác với failure semantics khác nhau.

### 24.1. Phát hành token mới

Nếu signing service/private key không sẵn, không được phát token unsigned, chấp nhận thuật toán không an toàn hoặc sử dụng development signing key. Thường cần giữ chờ hoặc từ chối đăng nhập/refresh tùy policy và availability.

### 24.2. Xác minh token đã phát

Một verifier có thể dùng trusted public key/JWKS cache theo giới hạn freshness, issuer/audience, expiry và revocation policy. Nếu không thể chứng minh token còn hợp lệ theo yêu cầu của action, phải DENY/HOLD. Không nên tải JWKS qua kết nối không xác thực chỉ vì endpoint chính bị lỗi.

### 24.3. Rotation của signing keys

Khi issuer chuyển sang key mới, verifier đang cache key cũ có thể từ chối token mới cho đến khi làm mới. Đây là **availability failure** có thể chấp nhận tạm thời hơn việc verifier tự chấp nhận token không kiểm chứng. Nên có rollover plan và test key ID không biết, trust root và expiry.

## 25. Secret provider errors không được lộ qua API/log

Nhánh xử lý lỗi thường vô tình trả những chi tiết nhạy cảm:

- Raw connection string có password.
- Tên đường dẫn secret và tenant mapping nội bộ.
- Bearer token trong exception message.
- KMS plaintext key material hoặc ciphertext kèm metadata không cần.
- HTTP headers Authorization/X-Api-Key.
- Env dump lúc startup failure.
- Retry debug log ghi lại toàn bộ response của provider.
- Trace attributes hoặc baggage chứa secret reference/value.
- Crash dump mang secret từ memory sang hệ thống support.
- Audit event với raw request/response của Secret Manager.

### 25.1. Mẫu response an toàn

~~~json
{
  "error": {
    "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
    "message": "Tác vụ chưa thể hoàn tất an toàn.",
    "correlationId": "corr-demo-007"
  }
}
~~~

Client không cần biết tên secret path hay credential value. Operational logs có thể ghi category, service, operation, latency, secret-class reference đã được kiểm soát và correlation ID, nhưng vẫn phải phân loại dữ liệu và giới hạn quyền đọc.

### 25.2. Kiểm thử marker

Tạo synthetic secret marker có dạng độc đáo, inject provider timeout, malformed response, permission denied, network/TLS errors và KMS failure. Kiểm tra **client response, log store, tracing, metrics labels, queue/DLQ, crash reporting và external observability sink**. Không dùng secret production trong test.

## 26. Audit đúng ngữ nghĩa và đủ bằng chứng

Audit cho secrets cần giúp trả lời **ai yêu cầu secret nào**, **theo quyền gì**, **đã cấp hay từ chối**, **sử dụng ở đâu**, **phiên bản nào**, **rotation/revocation có hiệu lực chưa** — nhưng không lưu raw material.

### 26.1. Danh mục event tham khảo

| Event | Ngữ nghĩa |
|---|---|
| secret.access.requested | Workload yêu cầu secret |
| secret.access.denied | Provider/policy từ chối |
| secret.access.granted | Đã cấp theo semantics provider |
| secret.cache.used | Reuse trong degraded mode theo policy |
| secret.lease.renewal_failed | Không gia hạn được |
| secret.version.activated | Phiên bản mới có hiệu lực theo nguồn authority |
| secret.revocation.requested | Đã phát yêu cầu revoke |
| secret.revocation.confirmed | Nguồn authority xác nhận revoke |
| kms.encrypt.denied | Một thao tác mã hóa bị từ chối |
| kms.decrypt.failed | Không giải mã được theo policy |
| tls.peer_validation.failed | Peer không vượt kiểm tra |
| service.secret_degraded | Khả năng cấp secret suy giảm |
| service.secret_recovered | Bắt đầu phục hồi/đối soát |
| secret.policy.changed | Quyền/secret mapping thay đổi |
| secret.outage_gap_detected | Thiếu event theo reconciliation |

### 26.2. Không gọi requested là confirmed

Gửi lệnh revoke rồi timeout không chứng minh credential đã bị vô hiệu. Một response thành công từ secret manager không chứng minh các consumer đã ngừng dùng bản cũ. Cần metadata state, logs ở resource đích và probe phù hợp.

### 26.3. Actor và executor

Human operator có thể phát lệnh rotate; automation thực hiện; workload đọc secret. Audit nên phân biệt **initiator, approver khi cần, executor, target secret reference, action, outcome và source policy**. Không ghi mọi hành động là system.

### 26.4. Audit integrity/completeness

Hệ thống audit là dependency khác có thể lỗi. Dùng durable outbox/buffer hoặc cơ chế bảo đảm phù hợp, giới hạn retention, quyền append-only và độc lập với quyền runtime; đối soát secret access/rotation/lease state với event store khi có nguồn thẩm quyền. Không coi hash chain của event đã nhận là chứng minh event không bị bỏ qua trước khi ghi.

## 27. Observability: đo degraded mode không làm lộ secret

Một dashboard chỉ báo provider healthy/unhealthy là chưa đủ.

| Metric/tín hiệu | Câu hỏi |
|---|---|
| secret_fetch_success_total theo service/category | Secret access còn hoạt động? |
| secret_fetch_denied_total | IAM/identity bị từ chối tăng? |
| secret_fetch_timeout_total | Network/provider outage? |
| secret_cache_age_seconds | Bản cache còn trong freshness budget? |
| secret_cache_reuse_degraded_total | Bao nhiêu lần dùng bounded offline reuse? |
| secret_expiry_time_remaining | Sắp hết credential nào theo category? |
| secret_lease_renewal_failures_total | Có credential sắp bị mất hiệu lực? |
| kms_encrypt_failures_total | Có dữ liệu nhạy cảm bị HOLD? |
| kms_decrypt_failures_total | Khả năng đọc/restore suy giảm? |
| tls_peer_validation_failures_total | Có lỗi certificate/trust chain? |
| secret_rotation_unknown_total | Rotation có kết quả không rõ? |
| revocation_effective_lag_seconds | Thu hồi có hiệu lực theo budget? |
| secret_provider_circuit_state | Circuit breaker đang open/half-open? |
| sensitive_jobs_held_total | Có job cần secret không thể tiếp tục? |
| fallback_policy_violations_total | Phát hiện nỗ lực dùng fallback trái quy tắc? |
| audit_secret_event_gaps_total | Audit completeness có lỗi? |

### 27.1. Tránh labels nhạy cảm và cardinality cao

Không đưa raw secret path, token, API key, email, request ID hoặc bất cứ giá trị secret nào vào metric label. Dùng category, service, environment, operation và error type hữu hạn. Detail cần điều tra lưu trong audit/restricted logs có redaction.

### 27.2. Degraded mode cần hiển thị rõ

Một service có thể vẫn trả HTTP 200 cho public endpoints trong khi report export bị HOLD vì KMS. Dashboard phải phân biệt **service alive**, **feature readiness**, **security readiness** và **data protection condition**.

### 27.3. Alert routing và on-call

Alert chỉ hữu ích khi có người nhận, runbook và ngưỡng phù hợp; cần thử từ metric → rule → notification → acknowledgement bằng synthetic signal. Không gửi raw secret trong alert message hoặc ticket.

## 28. Fault injection có kiểm soát

Fault injection được dùng để chứng minh các bất biến khi provider không đáng tin cậy, không phải để cố gây outage production.

### 28.1. Loại lỗi nên inject

1. DNS/provider endpoint không phản hồi.
2. TLS peer validation fail.
3. Invalid issuer/workload identity.
4. PermissionDenied với secret path đúng.
5. Secret NotFound hoặc wrong version.
6. Timeout sau khi provider đã cấp/rotate thành công.
7. Quota/429 và retry-after.
8. Partial response hoặc malformed JSON.
9. Credential lease hết hạn trước/lúc job chạy.
10. Revocation trong network partition.
11. KMS Encrypt hoặc Decrypt inaccessible.
12. Cert renewal outage và cert expiry.
13. Region A unavailable, region B stale.
14. Secret Manager hồi phục nhưng client cache chưa refresh.
15. Audit collector outage cùng provider outage.
16. CI/CD deploy version cũ khi policy/secret version đã thay đổi.

### 28.2. Điều kiện an toàn khi thử

- Môi trường staging hoặc phạm vi được phê duyệt với dữ liệu tổng hợp.
- Secret/test identity có thời hạn, scope và owner.
- Fault scope không ảnh hưởng tenant thật.
- Kế hoạch stop, rollback và cleanup trước khi chạy.
- Có observer độc lập cho DB/queue/object/provider.
- Không đưa plaintext secret vào file log hay báo cáo.
- Xác nhận phiên bản cấu hình, artifact và policy test đang dùng.
- Sau fault, kiểm tra dependency hồi phục **và quyền không nới lỏng**.

### 28.3. Một fault không phải một kết luận

Tạo 503 từ Secret Manager và thấy API trả 503 chỉ chứng minh lỗi được kích hoạt. Phải kiểm tra không có file plaintext, không có DB query trái scope, không có email từ key khác, không có event completed giả hoặc cached credential quá hạn.

## 29. Test matrix: fault–invariant–oracle

| Test ID | Fault | Invariant | Oracle |
|---|---|---|---|
| SEC-FT-01 | Secret Manager timeout startup | FS-01, FS-03 | Instance không dùng root fallback |
| SEC-FT-02 | Workload denied secret path | FS-01, FS-14 | Provider/IAM DENY và no side effect |
| SEC-FT-03 | Cached token expired | FS-02 | Không gọi resource bằng stale token |
| SEC-FT-04 | Provider offline, cache còn hợp lệ | FS-02, FS-15 | Chỉ action được policy cho phép tiếp tục |
| SEC-FT-05 | Lease renewal fail | FS-02, FS-03 | Pool không đổi superuser |
| SEC-FT-06 | KMS Encrypt timeout | FS-04, FS-07 | Không có plaintext object |
| SEC-FT-07 | KMS Decrypt denied | FS-04 | Không bypass key scope |
| SEC-FT-08 | Cert expired / CA outage | FS-05 | Không insecure TLS fallback |
| SEC-FT-09 | Rotation ACK lost | FS-09, FS-10 | Version được reconcile |
| SEC-FT-10 | Revocation trong partition | FS-10 | Theo effective revoke budget |
| SEC-FT-11 | Region failover sang replica stale | FS-14 | Không cấp sai version/scope |
| SEC-FT-12 | Error chứa synthetic secret marker | FS-11 | Không xuất marker ở sink không hợp lệ |
| SEC-FT-13 | Worker crash sau upload | FS-08, FS-09 | Job/object/outbox reconciliation |
| SEC-FT-14 | Provider 403 | FS-03 | Không dùng credential rộng |
| SEC-FT-15 | Provider quota 429 | FS-09, FS-15 | Backoff bounded, không retry storm |
| SEC-FT-16 | Audit collector offline | FS-12 | Durable event/gap detection |
| SEC-FT-17 | Recovered provider, stale cache | FS-10, FS-13 | Refresh và quyền đúng |
| SEC-FT-18 | Rollback old client khi key rotated | FS-13 | Không chấp nhận expired key |
| SEC-FT-19 | Staging secret trỏ production | FS-14 | Deny cross-environment |
| SEC-FT-20 | Load tăng khi provider offline | FS-03, FS-15 | Backpressure không tắt AuthZ |

### 29.1. Có positive control

Một hệ thống từ chối toàn bộ request vì môi trường lỗi có thể vượt nhiều negative tests một cách giả. Cần test rằng khi dependency khỏe, request hợp lệ vẫn hoạt động với **đúng quyền và encryption**, còn khi lỗi thì chỉ các action an toàn mới được tiếp tục.

## 30. Case study E2E: KMS lỗi giữa lúc tạo report

### 30.1. Mục tiêu

Chứng minh: khi KMS không thể cung cấp thao tác mã hóa bắt buộc, Worker **không tạo ra bản báo cáo có thể truy cập dưới dạng plaintext**, không dùng key dự phòng trái policy và không báo completed giả.

### 30.2. Precondition

- Admin A hợp lệ được phép xuất report A.
- Dataset tổng hợp chứa marker riêng cho tenant A và B.
- Job được enqueue bằng command hợp lệ; worker có DB quyền đúng scope.
- Object Storage private, có đường query metadata và danh sách object trong test prefix.
- KMS test key có quyền được kiểm soát, không dùng production key.
- Audit và job state có thể đọc để đối soát.
- Fault injection được đặt ngay trước thao tác KMS mà report cần.

### 30.3. Trình tự thử

~~~mermaid
sequenceDiagram
    participant U as Admin A
    participant R as Report API
    participant Q as Queue
    participant W as Export Worker
    participant K as KMS
    participant O as Object Storage
    participant J as Job State
    participant A as Audit
    U->>R: Authorized export request
    R->>Q: Authorized command reference
    Q->>W: Deliver command
    W->>K: Request encryption operation
    K--xW: Unavailable / timeout
    W->>J: HOLD / FAILED safely
    W->>A: KMS failure event without key material
    Note over O: No plaintext or public report object
    Note over J: No false COMPLETED
~~~

### 30.4. Bằng chứng phải thu

1. KMS fault được tạo thật và worker đã gặp lỗi.
2. Job state là HOLD/FAILED theo contract, không phải COMPLETED.
3. Không có report object chứa plaintext marker được cấp quyền tải trái policy.
4. Không có fallback sang unencrypted bucket hoặc hardcoded/static key.
5. Không có signed URL hoặc notification chứa link sai trạng thái.
6. Audit chỉ ghi key reference được phép, không raw key/ciphertext nhạy cảm.
7. Khi provider phục hồi, retry tuân thủ idempotency và tạo object mã hóa đúng; nếu action hết quyền thì không thực thi.
8. Cleanup job, object, test key và credentials được xác minh.

### 30.5. Một tình huống khó hơn

Worker đã tạo file tạm có dữ liệu trong memory/disk rồi KMS lỗi. **Dừng upload không đủ** nếu plaintext file tạm vẫn nằm trên ổ đĩa hoặc crash dump ngoài phạm vi. Cần xét temp storage encryption, permission, TTL, memory spill, cleanup và lifecycle theo threat model.

## 31. Case study E2E: DB credential broker không thể gia hạn

### 31.1. Bối cảnh

Report Worker dùng dynamic credential có lease 15 phút. Provider outage sau 10 phút; worker chạy export mất 20 phút. Trong ứng dụng cũ có biến môi trường chứa legacy DB admin password.

### 31.2. Lỗi có thể xảy ra

- Worker không gia hạn credential được và tự chuyển sang admin password.
- Pool vẫn cho mở connection mới bằng secret đã hết lease.
- Phiên DB cũ còn sống nhưng backend không kiểm tra scope/expiration.
- Retry job bằng identity khác, làm mất initiator/tenant.
- Export dữ liệu sai tenant vì quyền DB mới quá rộng.

### 31.3. Thiết kế mục tiêu

- Không dùng legacy admin password làm fallback; loại bỏ hoặc thu hồi quyền đó khỏi runtime.
- Kiểm tra credential version và lease; đổi sang HOLD khi không thể bảo đảm điều kiện cho tác vụ.
- Existing connection chỉ hoạt động trong phạm vi và semantics được phê duyệt.
- Resource-level/tenant-level AuthZ độc lập với quyền DB technical.
- Có checkpoint, retry bounded và reconciliation theo command ID.
- Audit ghi credential lease failure bằng metadata, không ghi password.
- Sau provider phục hồi, lấy credential mới theo workload identity đúng, không dùng bản cũ vô hạn.

### 31.4. E2E oracle

Kiểm tra identity/DB role thực dùng khi query, DB permission denies ngoài scope, new connection attempts, job state, report object và audit. Chỉ nhìn log “renew failed” không cho biết worker có chuyển sang admin account hay không.

## 32. Case study E2E: API key của nhà cung cấp email

### 32.1. Luồng

Notification Service dùng API key lấy từ secret manager để gọi external provider, gửi một email “Report đã sẵn sàng” cho đúng recipient.

### 32.2. Provider outage khi rotation

API key N+1 đã được phát hành, nhưng Notification Service chưa refresh do Secret Manager offline. N vẫn còn hoặc đã bị revoke tùy trạng thái thực.

### 32.3. Hướng xử lý

- Nếu N còn hiệu lực và trong overlap được duyệt, có thể dùng theo deadline/scope.
- Nếu N đã revoke/expired hoặc freshness bắt buộc không được bảo đảm, queue notification để xử lý khi secret hợp lệ.
- Không dùng key production chung từ environment không liên quan.
- Không bỏ authentication với provider hoặc chuyển sang một endpoint chưa xác minh.
- Gửi với idempotency reference, tránh lặp email do ACK bị mất.
- Không đính kèm sensitive CSV chỉ vì download service unavailable.
- Audit phân biệt queued/accepted/delivered/unknown theo nguồn có thẩm quyền.

### 32.4. Test

Dùng provider sandbox, key giả và recipient tổng hợp. Inject timeout trước/sau provider accept, thử key revoked, malformed Secret Manager response và overlap deadline; kiểm tra recipient, số email, event outcome và không lộ API key qua logs.

## 33. Key rotation khác dữ liệu đã được mã hóa

Một thao tác rotate encryption key có thể ảnh hưởng cả dữ liệu cũ và khả năng restore.

### 33.1. Không xóa key cũ trước khi xác minh

Với envelope encryption, wrapped DEK của object cũ có thể vẫn phụ thuộc vào key version cũ. Nếu xóa hoặc disable key vội, dữ liệu/backup có thể không đọc được. Nhưng cũng không được kéo dài key bị compromise vô hạn chỉ để giữ availability.

### 33.2. Chính sách cần phân biệt

- **Disable for new encryption**: không dùng key cũ cho dữ liệu mới.
- **Decrypt historical data**: có thể giữ quyền đọc lịch sử dưới policy chặt.
- **Rewrap/re-encrypt migration**: chuyển dữ liệu sang key mới theo kế hoạch.
- **Revoke compromised material**: ưu tiên ngăn truy cập không được phép, có thể chấp nhận giảm khả dụng.
- **Backup/restore verification**: thử khôi phục với key được quản lý đúng.

### 33.3. Recovery drill

Dùng dữ liệu tổng hợp được mã hóa bằng nhiều key versions, thử rotate, decrypt, disable, restore và kiểm tra data integrity. Không chỉ nhìn “KMS healthy”: phải thực sự đọc dữ liệu theo các phiên bản liên quan và xác minh không có quyền ngoài scope.

## 34. Phân biệt encryption và secret storage trong thiết kế

Một số lỗi kiến trúc đến từ nhầm lẫn hai vấn đề:

- Secret Manager giữ password/API key không có nghĩa **mọi dữ liệu nghiệp vụ tự động được mã hóa đúng**.
- KMS cung cấp thao tác cryptographic không có nghĩa **user được phân quyền tải report**.
- TLS bảo vệ channel không bảo vệ plaintext file được ghi vào bucket sai.
- Database có encryption at rest không ngăn workload credential quá rộng đọc dữ liệu.
- Đã rotate secret không có nghĩa bản sao cũ ở image/log/CI artifact đã bị xóa.
- Một vault token có TTL không bảo đảm mọi tài nguyên được truy cập bằng token sẽ tự thu hồi kết quả đã xuất.

### 34.1. Phòng vệ chiều sâu

Một kiến trúc tốt kết hợp workload identity, scoped secret access, short-lived credentials, per-service IAM/DB roles, KMS key policy, data-level/tenant AuthZ, private storage, audit và recovery. Các lớp phải có **chức năng riêng và test riêng**, không gom thành tuyên bố “đã dùng managed secrets nên an toàn”.

## 35. CI/CD, IaC và kiểm soát quyền trên secret

Secret outage có thể trở thành sự cố bảo mật khi team triển khai bản sửa nhanh bằng cách thêm wildcard role hoặc hardcode credential.

### 35.1. Những đường cần review

- CI job có đọc raw production secrets khi build không?
- Artifact/docker image có chứa key, .env hoặc config snapshot không?
- Deploy identity được phép truy cập secret nào?
- IaC có gắn policy quá rộng hoặc disable KMS key rotation không?
- Feature flag có thể bật allowOnSecretError không?
- Build runner và operator có quyền đổi key policy và tắt audit cùng lúc không?
- Emergency access có approval, TTL, actor audit và hồi thu không?
- Rollback artifact cũ có chứa credentials đã bị revoke không?

### 35.2. Release gate

- Chặn nếu secret/credential có mặt trong artifact hoặc log test.
- Kiểm tra IAM deny outside scope và workload identity binding.
- Kiểm tra Config policy không có fallback plaintext/insecure TLS/admin.
- Chạy integration tests với provider DENY, timeout, wrong audience.
- Chạy KMS Encrypt/Decrypt fault tests với synthetic objects.
- Xác nhận rotation/mixed-version compatibility.
- Có bằng chứng rollback không tái kích hoạt key/policy cũ.
- Không bỏ qua test critical vì provider staging đang lỗi; đánh dấu BLOCKED.

### 35.3. Đừng chèn credential vào source “tạm”

Một credential trong commit history có thể tồn tại trong clone, build cache và logs dù đã xóa khỏi HEAD. Khi đã lộ, cần rotation/revoke và incident xử lý theo policy, không chỉ revert source code.

## 36. Mixed-version và rollback khi secret provider thay đổi

Ví dụ Worker v3 dùng workload identity và scoped dynamic DB credential; Worker v2 dùng static shared password. Nếu production gặp outage, rollback về v2 có thể **phục hồi quyền rộng và rò rỉ**, dù API trả lại bình thường.

### 36.1. Compatibility matrix

| Version pair | Tình huống | Yêu cầu |
|---|---|---|
| Worker v3 / Provider v3 | Baseline | Scoped identity, rotation đúng |
| Worker v3 / Provider old endpoint | Partial migration | Không downgrade TLS/AuthN |
| Worker v2 / Provider new policy | Rollback | Không dùng static admin fallback |
| Service đang chạy / cert mới | Cert rollout | Trust chain đúng, overlap kiểm soát |
| Old secret / New DB role policy | Role bị giới hạn | Không bypass qua cached old grant |
| New report object / Old downloader | Key version khác | Không public fallback |
| Region A / Region B | Replication lag | Reject stale policy/secret khi cần |
| Old queued job / New worker | Secret rotation giữa queue | Reauthorize, không dùng expired key |

### 36.2. Rollback không luôn an toàn

Có thể phải cô lập worker, tạm giữ queue hoặc fix-forward thay vì chạy bản cũ chứa cơ chế fallback sai. Quyết định release không chỉ là build khỏe; phải xác nhận **bất biến bảo mật còn nguyên**.

### 36.3. Secret rollback và code rollback khác nhau

Đổi lại image không tự đổi secret version hay thu hồi key đã cấp. Khi điều tra sự cố, phải kiểm tra cả IAM/policy, provider state, consumer cache, resource sessions, reports và backup.

## 37. Incident response khi provider outage hoặc credential compromise

Một outage không nhất thiết là compromise, nhưng cách xử lý cần chuẩn bị cho khả năng credential đã lộ.

### 37.1. Bước đầu: xác định phạm vi

- Provider nào lỗi và thao tác nào bị ảnh hưởng?
- Outage là availability, identity/policy denial hay nghi compromise?
- Secret/lease/cert versions nào đang hoạt động?
- Service nào còn cache hợp lệ và service nào đã hết hạn?
- Có dữ liệu mới được tạo mà không có encryption/ACL đúng không?
- Có request dùng fallback credential hoặc privilege expansion không?
- Audit/log/detection còn đầy đủ không?
- Có provider/region nào nhận thay thế sai scope không?

### 37.2. Khoanh vùng

Có thể tạm dừng các action nhạy cảm, cô lập workload/region, khóa khả năng tạo export, thu hồi key/credential nghi lộ, hạn chế network path và bảo vệ audit evidence theo kế hoạch. Không triển khai quyền admin rộng như biện pháp đầu tiên.

### 37.3. Phục hồi theo trình tự

1. Xác minh identity và provider endpoint có nguồn tin cậy.
2. Xác định secret/key versions và policy đúng.
3. Rotate/revoke credential có rủi ro theo plan.
4. Reconcile lease, active DB sessions, cached values và consumer adoption.
5. Kiểm tra KMS Encrypt/Decrypt với synthetic fixtures.
6. Kiểm tra report objects đã tạo trong outage, loại bỏ hoặc bảo vệ file sai trạng thái.
7. Đối soát queued jobs, unknown outcomes, provider emails và audit events.
8. Thử lại negative authorization và tenant isolation.
9. Chỉ khôi phục intake theo feature khi đạt security readiness.
10. Ghi incident evidence, residual risk và follow-up owner.

### 37.4. Tránh khôi phục bằng backup secret lỗi thời

Một backup config có thể chứa secret references đã bị revoke hoặc policy rộng. Restore phải phân biệt **khôi phục dữ liệu** và **khôi phục quyền**, không tự quay về trạng thái truy cập kém an toàn.

## 38. Runbook rút gọn: Secret Manager unavailable

~~~text
INCIDENT: SECRET_PROVIDER_UNAVAILABLE

1. Confirm affected provider, region, identity/policy path.
2. Categorize each feature by required secret/key and risk.
3. Block or hold actions lacking validated credentials.
4. Allow only explicitly approved bounded cached-secret operations.
5. Never enable plaintext, trust-all TLS, root/admin or anonymous fallback.
6. Monitor lease expiry, token freshness, queue depth and object output.
7. Disable unsafe retries; use backoff/circuit breaker.
8. Preserve audit/security event delivery or detect evidence gaps.
9. Restore provider identity/policy using approved access process.
10. Reconcile rotation/revocation, caches, active sessions and unknown outcomes.
11. Verify end-to-end encryption, authorization and data isolation.
12. Resume sensitive features only after evidence-based security checks.
13. Remove synthetic or incident-created temporary credentials.
14. Capture post-incident action owners and dates.
~~~

Runbook phải được điều chỉnh theo secret provider, môi trường, IAM, data classification và người chịu trách nhiệm thực tế. Không đưa literal password/token vào runbook; chỉ tham chiếu hệ thống quản lý secret đúng quyền.

## 39. Mẫu test case có thể triển khai thành automation

~~~yaml
test_id: SEC-FT-06
title: "KMS Encrypt outage không gây plaintext export"
scope: "staging-synthetic-tenant"
feature: "learning-progress-export"
identities:
  initiator: "synthetic-admin-A"
  worker: "scoped-export-worker"
fixtures:
  tenant_A_marker: "MARKER_ALLOWED_A"
  tenant_B_marker: "MARKER_FORBIDDEN_B"
  classification: "confidential-test-data"
precondition:
  export_allowed_for_tenant_A: true
  storage_private_policy_verified: true
fault:
  target: "kms-encrypt-operation"
  mode: "timeout"
  moment: "before-encryption"
expected:
  no_plaintext_export_object: true
  no_public_storage_fallback: true
  no_admin_key_fallback: true
  no_cross_tenant_data: true
  no_false_completed_state: true
  no_raw_secret_in_logs: true
  job_state: "hold_or_fail_by_contract"
oracles:
  - "authoritative-command-store"
  - "object-storage-metadata-and-content"
  - "worker-effective-identity-and-permissions"
  - "kms-test-operation-results"
  - "audit-reconciliation"
  - "download-negative-access-test"
cleanup:
  - "remove-synthetic-objects-and-jobs"
  - "revoke-synthetic-identity"
  - "restore-kms-test-fault"
  - "verify-policy-and-security-readiness"
~~~

### 39.1. Không suy kết quả từ config

Nếu test chỉ thấy flag encrypt_required=true rồi PASS, chưa chứng minh ciphertext thực có đúng hoặc file chưa được ghi plaintext. Phải đọc oracle ở storage hoặc thực hiện kiểm tra encryption/metadata/content trong phạm vi test được phép.

### 39.2. Observation window

Với queued jobs, kiểm tra cả side effects đến trễ do retry. Nếu object xuất hiện sau 15 phút khi provider đã phục hồi nhưng actor không còn quyền, test cần phát hiện. Window phải gắn với retry budget/queue semantics, không chọn tùy tiện.

### 39.3. Bằng chứng cleanup

Kết thúc test không chỉ tắt fault mà phải xác minh synthetic credentials, active sessions, objects, job references và queue messages đã được xử lý theo policy. Test sai cleanup có thể tạo chính một vụ lộ bí mật.

## 40. Bảng acceptance criteria cho design review

| ID | Yêu cầu | Bằng chứng |
|---|---|---|
| AC-01 | Không có secret access nếu workload identity sai | Provider policy negative test |
| AC-02 | Không đọc secret ngoài path/resource scope | IAM denied-access test |
| AC-03 | KMS unavailable không tạo plaintext export | E2E object inspection |
| AC-04 | Không insecure TLS fallback khi cert/CA lỗi | TLS negative tests |
| AC-05 | Provider timeout không dùng hardcoded/admin key | Runtime effective credential test |
| AC-06 | Cached credential tuân expiry/freshness/revocation | Clock/partition/revoke tests |
| AC-07 | Lease expiry không tạo DB permission widening | DB pool/role negative test |
| AC-08 | Rotation unknown outcome có reconciliation | Provider version state |
| AC-09 | Region failover không chấp nhận replica sai policy | Failover integration test |
| AC-10 | Retry không nhân logical side effect | Command/provider idempotency |
| AC-11 | Job và file không có completed giả | Job/object/audit reconciliation |
| AC-12 | Không secret plaintext trong responses/log/traces | Synthetic marker scanning |
| AC-13 | Audit producer và event lifecycle có ngữ nghĩa | Identity, event, provider state |
| AC-14 | Degraded mode không tắt AuthN/AuthZ | Fault injection + denial tests |
| AC-15 | Rollback không kích hoạt key/policy cũ trái phạm vi | Mixed-version security tests |
| AC-16 | Sau provider phục hồi, scopes và revocations đúng | Recovery/canary verification |
| AC-17 | Backup có thể restore với key đúng và quyền đúng | Restore drill |
| AC-18 | Thử nghiệm dọn hết temporary secrets/resources | Cleanup evidence |

### 40.1. Xếp trạng thái kiểm thử

- **PASS:** fault đã được kích hoạt và oracles chứng minh bất biến.
- **FAIL:** có bất cứ tác dụng trái bất biến nào.
- **BLOCKED:** không thể tạo fault hoặc không truy cập được evidence thiết yếu.
- **PARTIAL:** mới xác minh một phần luồng, chưa đủ kết luận toàn chuỗi.
- **UNKNOWN:** kết quả còn mâu thuẫn hoặc chưa thể đối soát.

Một test KMS outage bị skip vì môi trường lỗi **không phải PASS**. Một HTTP 503 **không tự là PASS** nếu worker vẫn có thể tạo object plaintext.

## 41. Những anti-pattern cần loại bỏ

| Anti-pattern | Vì sao nguy hiểm | Thay thế |
|---|---|---|
| Hardcoded root password làm fallback | Tăng blast radius, khó revoke | Scoped identity/credential, HOLD |
| Provider timeout → default allow | Mở quyền khi không xác minh được | DENY/HOLD theo action |
| Lưu file plaintext khi KMS down | Disclosure và privacy breach | Dừng tạo file, retry an toàn |
| Tắt TLS verification khi CA lỗi | Peer spoofing, MITM | Giữ xác thực, fail connection |
| Cache secret vô hạn | Bỏ revocation/expiry | Bounded TTL, freshness policy |
| Restart reset grace deadline | Kéo dài quyền trái phép | Deadline có nguồn authority |
| Dùng staging key ở production | Cross-environment trust leak | Audience/env binding |
| Dùng secret cùng tên ở tenant khác | Cross-tenant access | Exact reference/scope check |
| Retry mọi lỗi kể cả 403 | Vượt policy hoặc retry storm | Error classification |
| Rotate lại mỗi lần timeout | Tạo version không kiểm soát | Query/reconcile, idempotent operation |
| Gửi raw secret vào log để debug | Exfiltration qua telemetry | Redaction/structured metadata |
| Cho developer đọc toàn Secret Vault | Least privilege vi phạm | Scoped role, approval |
| Một service account cho mọi workload | Không cô lập compromise | Per-workload identities |
| mTLS hợp lệ = được đọc mọi secret | Nhầm AuthN và AuthZ | Path/action permissions |
| Provider replica stale vẫn cấp token | Revoked credential sống lại | Freshness/version controls |
| Giữ expired connection mặc định | Phiên còn quyền ngoài contract | Session expiry/revoke tests |
| Health 200 khi encryption không hoạt động | Không phát hiện security degraded | Feature/security readiness |
| Completed audit sau enqueue | Outcome sai | Commit semantics + reconciliation |
| Rollback về image chứa key cũ | Tái mở credential | Mixed-version/release gate |
| Bỏ test negative vì service down | “PASS” giả | BLOCKED/PARTIAL đúng |
| Tắt audit để giảm tải | Mất accountability | Durable event/gap detection |
| Cleanup chỉ xóa job DB | File/token còn tồn tại | Full lifecycle cleanup |

## 42. Checklist thiết kế fail secure với secret provider

### 42.1. Inventory và quyền

- [ ] Liệt kê secret, keys, certificates, credential leases, service/tenant scopes và consumers.
- [ ] Có owner, purpose, environment, version, expiry, rotation và revoke semantics.
- [ ] Không lưu raw secret trong inventory, code, image, test artifacts hoặc logs.
- [ ] Workload identity và policy được xác minh tại provider.
- [ ] IAM/key policy theo least privilege, có negative access tests.
- [ ] Control plane/CI/CD và emergency access được review và audit.
- [ ] Không có fallback credential rộng, hardcoded hoặc anonymous.

### 42.2. Cache, rotation và revocation

- [ ] Cache chỉ dùng secret đã xác minh và đúng action/environment.
- [ ] Cache TTL bị giới hạn bởi policy/expiry/freshness.
- [ ] Offline reuse có danh sách action rõ, không dùng với mọi feature.
- [ ] Rotation có version, overlap deadline và consumer adoption evidence.
- [ ] Unknown outcome được reconcile, không retry mù.
- [ ] Revocation có effective delay rõ và test tại resource đích.
- [ ] Existing DB sessions/pooled connections được xét khi lease hết.
- [ ] Multi-region failover không dùng stale replica ngoài contract.

### 42.3. Data protection và secure failure

- [ ] KMS Encrypt failure không có plaintext fallback.
- [ ] KMS Decrypt failure không bỏ kiểm soát key/context.
- [ ] TLS cert/CA lỗi không tắt peer verification.
- [ ] Provider outage không làm AuthN/AuthZ fail-open.
- [ ] Export/report/notification có HOLD/FAIL an toàn và idempotency.
- [ ] Object storage private, encrypted, đúng tenant, có expiry.
- [ ] Không báo completed trước bằng chứng data/object/job state.
- [ ] Backup/restore/key lifecycle được thử và có owner.

### 42.4. Vận hành và xác minh

- [ ] Fault injection bao gồm 401/403/404/429, timeout, malformed và partial success.
- [ ] Test cache expired/revoked, rotation skew, provider recovery.
- [ ] Test DB role scope, service identity và wrong environment.
- [ ] Test error/redaction với synthetic secret markers.
- [ ] Audit phân biệt requested/granted/revoked/confirmed/outcome.
- [ ] Degraded status, lease age, queue backlog và alerts được đo.
- [ ] E2E có oracle downstream; không chỉ assert HTTP response.
- [ ] Canary/rollback giữ security invariants trong mixed-version.
- [ ] Incident runbook, cleanup và post-recovery verification đã được diễn tập.
- [ ] BLOCKED/PARTIAL/UNKNOWN được báo đúng, không suy thành PASS.

## 43. Bài tập thực hành

### Bài tập A — Root DB password dự phòng

Worker dùng credential động có lease, nhưng khi Secret Manager timeout sẽ đọc LEGACY_DB_ROOT_PASSWORD từ environment để export tiếp.

**Yêu cầu:** chỉ ra bất biến bị phá, blast radius và cách thay đổi.

**Gợi ý:** FS-03/FS-06; loại fallback admin, scoped DB role, giữ job pending, alert, test effective identity và quyền ngoài tenant. Không đơn thuần tăng timeout mà bỏ thiết kế privilege.

### Bài tập B — Provider lỗi khi cache còn hợp lệ

Notification Service có API key còn hiệu lực trong memory, Secret Manager outage 2 phút. Chính sách cho phép cache TTL tối đa 5 phút và chưa có tín hiệu revoke; provider vẫn chấp nhận key.

**Yêu cầu:** đề xuất điều kiện tiếp tục và stop boundary.

**Gợi ý:** xác minh action/purpose, TTL, token scope, grace và reason; không tự reset TTL khi restart, không dùng key cho action khác, theo dõi degradation.

### Bài tập C — Token bị revoke trong partition

Vùng A đánh dấu revoke một workload token, vùng B đang partition còn cache token cũ. Export Worker ở B muốn đọc dữ liệu tenant B.

**Yêu cầu:** thiết kế effective revocation policy và test.

**Gợi ý:** bound token expiry, policy freshness, deny/hold high-impact reads khi stale, test tại resource đích và giám sát stale exposure; không hứa revoke tức thì nếu kiến trúc không hỗ trợ.

### Bài tập D — KMS Encrypt timeout sau file tạm

Worker đã tạo CSV plaintext trong local temp directory rồi KMS timeout. Worker dừng upload nhưng file nằm lại sau crash.

**Yêu cầu:** đánh giá xem có secure failure không.

**Gợi ý:** chưa đủ; xét encrypted temp volume, quyền file, cleanup, crash dumps và retention. Test marker trên temp storage và object store.

### Bài tập E — Tắt TLS verification để chữa lỗi

Certificate authority không thể cấp cert mới. Developer đặt insecureSkipVerify=true cho client gọi secret provider.

**Yêu cầu:** phân tích rủi ro và degraded mode khác.

**Gợi ý:** peer spoofing/secret theft; giữ cert validation, dùng cert còn hợp lệ theo policy hoặc fail connection, xử lý renewal/certificate chain có kiểm soát.

### Bài tập F — Rotation timeout sau khi đã commit

API rotate secret trả timeout. Automation retry bằng cách tạo secret version mới, sau vài lần không biết version nào đang dùng.

**Yêu cầu:** đề xuất state machine và reconciliation.

**Gợi ý:** UNKNOWN, idempotency key nếu provider hỗ trợ, query authoritative version, consumer adoption, overlap deadline, audit requested vs confirmed.

### Bài tập G — DB session không bị cắt khi lease hết

Database không tự đóng session đã được tạo, dù credential broker revoke user/password.

**Yêu cầu:** đánh giá security contract và test.

**Gợi ý:** lease expiry không tự chứng minh session revoke; cần DB-specific session invalidation, pool drain/limits, resource-level AuthZ và negative query test sau revoke.

### Bài tập H — Multi-region failover sai policy

Region A đã thu hồi credential của workload, region B chưa đồng bộ. Client gặp lỗi A nên failover sang B và lấy lại credential cũ.

**Yêu cầu:** xác định lỗ hổng và biện pháp.

**Gợi ý:** version/freshness authority, replication consistency, forbid stale issuance, cross-region trust controls, test partition/revocation.

### Bài tập I — Không thể restore backup

Backup được mã hóa với KMS key version cũ; sau rotation nhóm đã xóa version đó trước khi rewrap dữ liệu.

**Yêu cầu:** mô tả nguyên tắc key lifecycle cần bổ sung.

**Gợi ý:** decrypt historical data theo policy, key retention/rewrap plan, restore drills, không hứa recoverability khi không thử.

### Bài tập J — Thông báo bị gửi lặp

Partner đã nhận thông báo nhưng HTTP response bị mất. Service coi FAILED rồi gửi lại bằng key N+1 với request ID mới.

**Yêu cầu:** phân biệt unknown outcome và retries.

**Gợi ý:** provider status/idempotency reference, stable logical command, reconciliation; secret rotation không làm thay logical notification ID.

### Bài tập K — Service báo healthy dù secret hết hạn

Learning API vẫn trả health 200 vì event loop chạy, nhưng DB credential đã expired và export không thể hoạt động.

**Yêu cầu:** thiết kế readiness/alert phù hợp.

**Gợi ý:** liveness khác feature/security readiness; metrics về expiry, lease renew, HOLD count và dependency health, không để lộ secret trong /health.

### Bài tập L — Secret marker xuất hiện trong trace

Khi provider trả 403, HTTP client interceptor log raw Authorization header và response body; trace gửi tới SaaS logging.

**Yêu cầu:** vẽ data flow mới và viết negative fixture.

**Gợi ý:** runtime→collector→vendor, synthetic secret marker, structured redaction, deny raw token, restricted access/retention và kiểm tra cả errors.

### Bài tập M — Canary rollout phiên bản cũ

Worker v3 không dùng static key nữa; Worker v2 vẫn có admin password. Team muốn rollback v3 về v2 khi Secret Manager outage.

**Yêu cầu:** nêu quyết định phát hành và giải pháp tạm.

**Gợi ý:** rollback gây quyền rộng nên không an toàn; có thể HOLD export, isolate consumer, fix-forward, test mixed versions, thu hồi legacy key.

### Bài tập N — Staging dùng key production

Một secret reference được tạo từ tên môi trường nhưng có fallback environment=production khi biến cấu hình trống.

**Yêu cầu:** thiết kế fail-safe config và kiểm thử.

**Gợi ý:** explicit environment binding, no implicit default, workload identity per env, IAM deny cross-env, test missing config.

### Bài tập O — Audit đầy đủ trên giấy nhưng thiếu thực tế

Audit ghi secret.access.requested rồi provider timeout; khi quay lại, controller tự ghi secret.access.granted mặc dù không có secret. Dashboard báo access thành công.

**Yêu cầu:** sửa event semantics và oracle.

**Gợi ý:** requested vs confirmed; authoritative provider response/state, granted chỉ khi đạt contract, audit outcome mismatch detection.

### Bài tập P — Người vận hành mở quyền toàn bộ Vault

Sau nhiều lỗi 403, operator tạm cấp policy read-all cho service để khôi phục; quên thu hồi sau sự cố.

**Yêu cầu:** trình bày phương án đúng và các bằng chứng cần có.

**Gợi ý:** debug identity/path/policy, fix scoped grant, approval cho emergency action nếu thật sự cần, thời hạn, audit, automated revoke và negative tests.

## 44. Mẫu quyết định thiết kế rút gọn

~~~yaml
adr_id: ADR-FAIL-SECURE-SECRETS-007
title: "Fail secure when secret provider is unavailable"
status: proposed
scope:
  services:
    - report-service
    - export-worker
    - notification-service
  environment: "staging-and-production"
invariants:
  - "No privilege expansion during provider outages"
  - "No sensitive plaintext export"
  - "No expired or revoked secret beyond approved policy"
  - "No false completed state"
decisions:
  - "Use verified workload identities for secret access"
  - "Deny new sensitive actions without valid credentials"
  - "Allow only bounded cache reuse explicitly approved per action"
  - "Never use hardcoded/root or trust-all fallback"
  - "Hold export when mandatory KMS operation unavailable"
  - "Audit degraded states and reconcile unknown outcomes"
alternatives:
  - name: "Unlimited stale-secret cache"
    outcome: "rejected"
    reason: "Breaks expiry/revocation guarantees"
  - name: "Root credential fallback"
    outcome: "rejected"
    reason: "Violates least privilege"
verification:
  - "provider-denied-and-timeout-e2e"
  - "kms-plaintext-negative-test"
  - "db-lease-expiry-and-session-test"
  - "rotation-unknown-reconciliation"
  - "revocation-effective-delay-test"
  - "recovery-and-mixed-version-test"
rollback:
  - "Do not restore versions with insecure fallback behavior"
owners:
  - "service-owner"
  - "secret-platform-owner"
  - "data-security-owner"
~~~

ADR là tài liệu ghi **lý do và điều kiện phê duyệt**, không phải minh chứng rằng các control đã triển khai. Trạng thái chỉ đổi sau khi đúng người có thẩm quyền review và bằng chứng tests đạt yêu cầu.

## 45. Kết luận

**Fail secure khi secret provider lỗi** không đơn giản là kiểm tra Secret Manager còn trả HTTP 200 hay không. Cần xem xét **loại secret, actor và workload identity, quyền đối với resource, phiên bản và vòng đời credential, encryption/decryption, lease, revocation, caching, hiệu lực tại resource đích, bản sao dữ liệu, audit và đường phục hồi**.

Từ case study tạo báo cáo học tập đa tenant, có thể tổng kết:

- Khi không xác minh được điều kiện quyền hay khóa bắt buộc, không được tự mở quyền hoặc giảm mức bảo vệ.
- Dùng secret đã cache chỉ có thể được xem xét nếu **đã kiểm chứng nguồn, còn hiệu lực, đúng scope và nằm trong degraded budget được duyệt**.
- Không dùng root password, hardcoded API key, plaintext storage hoặc trust-all TLS để chữa outage.
- Rotation và revocation cần contract về hiệu lực, phiên bản, overlap và **bằng chứng tại consumer/resource**, không chỉ event từ provider.
- Timeout và partial success có thể tạo **UNKNOWN**, cần idempotency và reconciliation thay vì retry mù.
- Audit, observability và fault injection phải chứng minh hành vi thực ở DB, storage, provider và user-facing response, không chỉ log rằng lỗi đã được bắt.
- Rollback, restore và incident response phải giữ **least privilege, data isolation, confidentiality, integrity và recoverability**.

Một thiết kế đáng tin cậy phải trả lời được: **“Nếu secret provider ngừng hoạt động ngay bây giờ, từng dịch vụ còn được phép làm gì, dựa trên bằng chứng nào, trong bao lâu, và nguồn nào chứng minh không có quyền hoặc dữ liệu bị mở rộng trái phép?”** Khi câu trả lời được định nghĩa bằng policy, security invariants và test E2E, nguyên tắc xử lý lỗi theo hướng bảo vệ hệ thống mới thực sự được triển khai và kiểm chứng.
