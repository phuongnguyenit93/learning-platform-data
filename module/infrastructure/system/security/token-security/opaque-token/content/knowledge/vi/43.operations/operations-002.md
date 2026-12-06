# Quản lý secret trong hệ thống OAuth 2.0 opaque access token

Trong hệ thống sử dụng **opaque access token**, Resource Server (RS) không tự đọc claims trong token như với JWT. RS thường gọi **token introspection endpoint** của Authorization Server (AS) theo RFC 7662, dùng một cơ chế **xác thực chính RS** như client secret, mTLS hoặc cơ chế mạnh hơn được AS hỗ trợ. Đồng thời, AS lưu trạng thái access token, refresh token, grant và có thể sử dụng các **khóa mật mã, key-value store credentials, secret của dịch vụ và khóa quản lý dữ liệu**. Rò rỉ bất kỳ credential nào trong chuỗi này có thể gây hậu quả khác nhau: mạo danh RS, phát hành token trái phép, đọc trạng thái token, trộm phiên hoặc làm gián đoạn xác thực.

Bài **“Quản lý secret”** thuộc chương **“Operations”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun tìm hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt JWT, xác minh qua introspection và vận hành scope, audience, thời hạn, thu hồi, caching, resilience. Bài này tập trung vào **vòng đời vận hành bí mật**: phân loại, lưu trữ, cấp phát, phân quyền, phân phối, rotation, thu hồi, giám sát, kiểm thử và ứng phó sự cố trong AS, RS, gateway, workload, CI/CD và môi trường nhiều tenant.

> **Bất biến cốt lõi:** Không có “một secret chung” cho toàn bộ hệ thống. **Mỗi secret phải có chủ sở hữu, phạm vi sử dụng, nơi lưu, quyền đọc, thời điểm hết hạn/rotation, quy trình thu hồi và dấu vết kiểm toán riêng**. Không gửi bearer token, client secret, refresh token, key material hoặc introspection request body vào log/metric/tracing. Khi secret bị lộ, rotation và revocation phải được đánh giá theo đúng **loại credential**; thay AS introspection client secret không đồng nghĩa thu hồi các access token đã bị đánh cắp.

**Phạm vi ví dụ:** Java 17, Spring Boot 3.x, Spring Security 6.5+, Kubernetes, secret manager/KMS và OAuth 2.0. Các tên miền `example.test`, credential placeholders, paths và hạn mức là **minh họa**, không phải cấu hình được đảm bảo sẵn. Tùy phiên bản Spring Security, API configuration và secret-refresh support có thể khác; xác nhận BOM/provider trước khi triển khai. Bài không sử dụng secret thật.

## 1. “Secret” là gì và có quan hệ gì với opaque token?

**Secret** là thông tin mà người sở hữu có thể dùng để chứng minh danh tính, ký/xác thực dữ liệu, giải mã, truy cập hệ thống hoặc thực hiện hành động được cấp quyền. Không phải mọi secret đều có cùng tính chất.

| Nhóm | Ví dụ | Ai sử dụng | Nguy cơ khi lộ |
|---|---|---|---|
| **Bearer credential** | Opaque access token (AT) | OAuth client → RS | Kẻ có token có thể gọi API trong phạm vi hiệu lực |
| **Refresh credential** | Refresh token (RT) | OAuth client → AS token endpoint | Có thể xin AT mới, mức độ tùy RT rotation/binding/policy |
| **Client authentication secret** | `client_secret` | Confidential client → token endpoint hoặc RS → introspection endpoint | Mạo danh client trong phạm vi grant/endpoint được cho phép |
| **Asymmetric private key** | `private_key_jwt` ký assertion, mTLS client key | Client/RS workload | Mạo danh workload nếu private key và điều kiện liên quan bị lộ |
| **Sender-constrained key** | DPoP private key | OAuth client | Kẻ có token + key có thể tạo proof giả; chỉ key không tự là AT |
| **Token-store protection key** | HMAC lookup/pepper, encryption key | AS token service | Tra cứu/correlation hoặc đọc dữ liệu tùy thiết kế |
| **Data-plane secret** | Database/Redis password | AS/RS infrastructure | Đọc/sửa token/grant/cache và metadata |
| **Operations secret** | Secret manager bootstrap token, CI deploy credential | Platform team/workload | Chiếm quyền cấp secret mới, deploy hoặc phá vỡ phân tách |
| **Certificate/private key** | TLS server key, signing key nếu hệ có JWT | Edge/AS/workload | Mạo danh endpoint, ký token giả trong profile phù hợp |

**Opaque access token bản thân là bearer secret** dù chuỗi của nó không có claims đọc được. “Opaque” không có nghĩa là không nhạy cảm, không thể replay hay tự chống lộ. Nếu kẻ tấn công giữ AT vẫn còn hiệu lực, chỉ cần biết cách trình nó (và sender proof nếu có) là có thể truy cập API theo quyền của AT.

### 1.1. Phân biệt một token với secret tạo/sử dụng token

- **AT** là credential được AS phát hành, thường có lifetime ngắn và audience/scope. Thu hồi AT/grant theo AS policy.
- **RT** là credential để xin AT mới; cần storage/rotation/reuse-detection riêng.
- **RS introspection client secret** dùng để RS xác thực khi hỏi AS, **không phải** AT của người dùng.
- **AS signing/JWE key** không tự tồn tại trong mọi opaque-token deployment. Nếu AS đồng thời phát JWT, đó là quản lý khóa **riêng**.
- **HMAC key tra cứu token trong store** bảo vệ index/lookup; rotation nó không giống đổi OAuth client secret.

Một incident có thể đòi thu hồi **nhiều credential types**, nhưng phải dựa trên ảnh hưởng thật chứ không mặc định “đổi secret là xong”.

## 2. Secret khác configuration, identifier và certificate public

| Thành phần | Bí mật? | Cách xử lý |
|---|---|---|
| OAuth `client_id` | Thường **không** | Identifier; không dùng thay authentication |
| OAuth `client_secret` | **Có** | Secret store, rotation, hạn chế quyền |
| RS `introspection-uri` | Thường là configuration | Allowlist và TLS verification; không nhận endpoint từ untrusted header |
| `audience` / `scope` strings | Thường không | Validation policy, không phải credential |
| Public certificate / JWK public key | Không theo nghĩa private key | Publish/rotate theo trust policy, vẫn xác thực nguồn |
| mTLS private key | **Có** | Non-exportable key nếu có thể, cert lifecycle |
| Kubernetes Secret object | **Chứa bí mật** | Base64 không phải encryption |
| Token fingerprint/HMAC digest | Có tính nhạy cảm theo thiết kế | Hạn chế lưu/đọc/correlation, không biến thành metric label |
| `sub` / `tenant_id` | Thông tin định danh có thể nhạy cảm | Data minimization/authorization; không tự gọi là secret |

**Bảo mật không chỉ là giấu giá trị.** Cho dù `client_id` không bí mật, attacker vẫn có thể lợi dụng nó để chọn client context sai, gây enumeration hoặc confuse routing nếu API tin vào untrusted identifier mà không xác thực caller.

## 3. Trust boundaries: secret đi qua đâu?

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer AT| G[API Gateway]
    G -->|Forward Bearer AT| R[Resource Server]
    R -->|AS caller credential + token| A[Authorization Server / Introspection]
    A --> S[(Token / Grant Store)]
    M[Secret Manager / KMS] -->|Scoped secret delivery| R
    M -->|Scoped key access| A
    P[Platform Workload Identity] -->|Authenticate workload| M
    O[Operations / CI-CD] -->|Controlled deploy or rotation| M
```

Mỗi mũi tên là một **trust boundary**:

1. Client → gateway/RS: bearer AT có thể bị đọc trong reverse-proxy/APM logs nếu không redaction.
2. Gateway → RS: cần TLS nội bộ hoặc mTLS theo threat model, không tin headers tự do từ client.
3. RS → AS: chứa cả **AT đang introspect** trong body và **credential của RS** trong client auth.
4. AS → token store: DB/Redis access cần quyền đọc/ghi tối thiểu, backup encryption.
5. Secret manager → workload: cần workload identity và authorization ràng buộc service/account/environment.
6. Operator/CI → secret manager: cần phân tách creator/approver/reader, break-glass có kiểm toán.

> **Bài học vận hành:** Vụ rò `Authorization: Bearer` trong gateway logs và vụ rò `client_secret` trong RS environment **khác nguồn, mức độ tác động và hành động khắc phục**. Chỉ có inventory/trust-boundary map mới chỉ đúng cần rotate hay revoke cái gì.

## 4. Sơ đồ vòng đời của một secret

```mermaid
flowchart TD
    A[Define purpose, owner and policy] --> B[Generate with strong randomness or KMS]
    B --> C[Store in approved secret manager]
    C --> D[Grant least-privilege workload access]
    D --> E[Distribute via trusted channel]
    E --> F[Use in memory, never telemetry]
    F --> G[Monitor age, access and misuse]
    G --> H{Rotation / compromise?}
    H -->|Scheduled| I[Staged rotation and validation]
    H -->|Leak detected| J[Incident response and rapid revocation]
    I --> K[Retire old version after safe cutover]
    J --> K
    K --> L[Revoke access, audit and securely expire copies]
```

Secret cần quản lý từ lúc **phát sinh** đến khi **không còn khả năng sử dụng**, không chỉ cất giá trị vào Vault/Kubernetes Secret. Một secret được “đánh dấu deleted” ở secret manager nhưng vẫn hoạt động trên AS/token endpoint cho đến khi revoke ở hệ đích là **chưa thu hồi trên thực tế**.

### 4.1. Những thuộc tính inventory bắt buộc

| Thuộc tính | Ví dụ | Lý do |
|---|---|---|
| `secret_id` / alias | `orders-rs-introspection` | Định danh không chứa raw giá trị |
| Owner | Platform Identity Team | Có người chịu trách nhiệm |
| Consumer | `orders-api` workloads | Biết cần phối hợp khi rotate |
| Producer / verifier | AS introspection endpoint | Biết nơi revoke |
| Environment | prod / staging riêng | Không reuse cross-env |
| Scope / privilege | Introspect tokens cho Orders audience | Giới hạn blast radius |
| Authentication method | client_secret_basic / mTLS / private_key_jwt | Chuẩn bị đúng rotation flow |
| Storage location | Secret manager path alias | Truy vết quyền đọc |
| Delivery method | CSI volume / env injection / dynamic SDK | Cách refresh tại runtime |
| Current version | `v42` | Xác minh rollout |
| Created / last rotated | Time metadata | Theo dõi tuổi |
| Expiry / rotation policy | Provider-managed schedule | Không dùng secret vô thời hạn |
| Revocation dependency | AS credential registry | Biết khi nào bản cũ hết tác dụng |
| Rollback constraints | Có hay không dual-active support | Không lên kế hoạch rollback ảo |
| Incident playbook | Runbook reference | Phản ứng khi lộ |

Không đưa **giá trị** secret, key material, AT/RT hoặc unredacted secret path chứa dữ liệu khách hàng vào inventory/dashboard public.

## 5. Phân loại theo tác động (blast radius)

Hai secret cùng 256 bit có thể có rủi ro khác nhau do **quyền** khác nhau:

| Cấp rủi ro | Ví dụ | Biện pháp nổi bật |
|---|---|---|
| **Cục bộ cho một client** | Confidential client secret chỉ có một grant | Bound audiences/grants, rotate riêng |
| **Cục bộ cho một RS** | RS introspection caller credential | Caller allowlist, least privilege, per-RS secret |
| **Cho một tenant** | Tenant-specific connector secret | Tenant isolation, per-tenant RBAC, riêng key |
| **Nhiều RS/tenant** | Shared all-RS introspection credential | Tách danh tính và scope, giảm phạm vi |
| **Hạ tầng xác thực toàn hệ** | AS admin credential, token-store DB superuser, master KMS key | Tách quyền, dual control, HSM/KMS, kiểm toán nghiêm |

**Không dùng một `client_secret` chung cho tất cả RS** chỉ vì cấu hình đơn giản. Khi Orders bị compromise, không nên tự động mất luôn quyền riêng của Payments/Inventory.

### 5.1. Secret “mạnh” nhưng phân quyền rộng vẫn nguy hiểm

Secret random khó đoán không ngăn attacker sử dụng nó sau khi đọc được. Cần đồng thời:

- Độ mạnh/entropy phù hợp (AS/provider generate nếu có).
- Ràng buộc identity, endpoint, audience, grant và policy.
- Giới hạn quyền đọc secret cho workload cần dùng.
- TLS để chống nghe lén trên đường truyền.
- Rotation/revocation có thể thực thi và kiểm chứng.
- Audit access/misuse để phát hiện sớm.

## 6. OAuth client authentication tại token endpoint và introspection

Trong OAuth 2.0, **client authentication** và **bearer token presentation** là hai lớp khác nhau:

```text
OAuth Client:
   POST /token
   client authenticates (if confidential and configured)
   grant/RT/other credentials according to flow
   => receives AT

Resource Server:
   POST /introspect
   RS authenticates to AS as authorized caller
   submits AT to be checked
   => receives active true/false metadata
```

Một confidential client có thể dùng `client_secret_basic` tại token endpoint, còn RS dùng một **client riêng** với quyền introspect tại AS. **Không dùng token-endpoint client secret của storefront làm chung secret cho Orders RS** nếu không có thiết kế delegation/least privilege rõ.

### 6.1. Những phương thức xác thực phổ biến

| Phương thức | Credential cần quản lý | Lưu ý rotation |
|---|---|---|
| `client_secret_basic` | Client ID + client secret | Secret rotate phía AS và RS; Basic auth phải qua TLS |
| `client_secret_post` | Client secret trong form body | Dễ lọt vào body logs; chỉ dùng nếu profile cho phép và review |
| `private_key_jwt` | Client private signing key + registered public key | Rotate key/JWK mapping, assertion `aud`/`exp`/`jti` |
| mTLS client auth | Client cert + private key | Rotate cert/key và AS trust/identity binding |
| Workload federation (nếu AS hỗ trợ) | Short-lived identity assertion | Giảm static shared secrets, vẫn quản lý trust config |

**Không mặc định mọi Authorization Server hỗ trợ tất cả phương thức**. AS cần có client registration, token endpoint/introspection policy và transport tương ứng. Migrate từ client secret sang private key/mTLS là **thay authentication model**, không đơn thuần thay biến môi trường.

### 6.2. Public client và confidential client

SPA/mobile distributed to end users thường **không thể giữ lâu dài một client secret bí mật** trong bundle/app. Không nhúng RS introspection secret vào mobile app, browser JavaScript hoặc client-side network requests. Introspection endpoint phải được gọi từ **trusted server workload** với authorization phù hợp; client có thể dùng OAuth2 public client flow với PKCE theo policy, nhưng **PKCE không biến client-side code thành nơi giữ secret an toàn**.

## 7. Kết quả introspection và cách chẩn đoán credential lỗi

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_OF_RS_ID_AND_SECRET_REDACTED>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_AT_REDACTED>&token_type_hint=access_token
```

Đây là **mẫu minh họa RFC 7662**. `token_type_hint` chỉ là gợi ý lookup, không phải cách cho qua kiểm soát token type.

| AS response | Ý nghĩa vận hành | Hành động |
|---|---|---|
| HTTP 200, `{"active":true,...}` | Caller đã được xử lý, AT active theo AS/caller policy | RS kiểm tra aud/scope/tenant/expiry |
| HTTP 200, `{"active":false}` | Token không active/không hiển thị cho caller | RS reject AT; **chưa biết lý do chính xác** |
| **HTTP 401** từ AS | RS caller authentication có vấn đề | Kiểm tra rotation secret, client_id, AS registry |
| HTTP 403 từ AS | RS caller không đủ quyền | Kiểm tra entitlement/caller policy |
| HTTP 429 | AS/caller bị rate-limit | Bounded retry/throttle, không suy token invalid |
| HTTP 5xx/timeout | AS/transport unavailable | Fail closed, bảo vệ capacity và điều tra dependency |
| TLS handshake/hostname error | Trust channel/cert configuration sai | Không tắt TLS verification để “chữa” |

**Đừng nhầm HTTP 401 từ AS với HTTP 401 mà RS trả API client**. RS có thể trả 401 `invalid_token` cho một token inactive, trong khi AS HTTP 401 thường là caller credentials lỗi. Không tăng metric `expired_token_total` khi RS secret không hợp lệ.

### 7.1. Không dùng `active:false` để kiểm tra secret rotation thành công

Muốn xác nhận **RS credential mới** hoạt động, dùng test token/flow được kiểm soát và đối chiếu:

- AS caller authentication pass (không HTTP 401/403).
- AS thực hiện introspection theo caller policy.
- AT test active trả metadata hợp lệ cho đúng audience.
- AT test inactive trả `active:false` đúng.
- Không lộ raw token/client secret trong logs.

AS có thể trả `active:false` cho unknown token **dù caller credential đúng**; chỉ thấy HTTP 200 inactive không đủ chứng minh end-to-end route/authorization đúng cho tất cả AT.

## 8. Secret manager là điểm phân phối, không phải toàn bộ bảo mật

Một secret manager/KMS giúp kiểm soát **storage, authorization, audit và version**, nhưng vẫn còn các đường rò:

- Workload với quyền quá rộng có thể đọc mọi secrets.
- CI pipeline có quyền export secret ra console artifact.
- Env var có thể lọt vào process dump/support bundle/monitoring.
- Application debug HTTP wire logs có thể ghi Basic header hoặc form body.
- Agent/APM instrumentation có thể chụp cả request.
- Secret được rotate trong manager nhưng application vẫn giữ bản cũ trong memory.
- AS chưa revoke credential cũ dù secret manager đã mark version disabled.

**Cấp quyền secret theo workload identity và mục đích, không theo tên namespace hoặc vai trò “mọi pod prod”.**

### 8.1. Kiến trúc tham khảo

```mermaid
sequenceDiagram
    autonumber
    participant W as Orders RS Workload
    participant I as Platform Workload Identity
    participant M as Secret Manager
    participant A as Authorization Server
    W->>I: Prove workload identity (short lived)
    I-->>W: Scoped identity/assertion
    W->>M: Fetch orders-rs-introspection secret
    M-->>W: Approved secret version through TLS
    W->>A: POST /introspect + scoped RS credential
    A-->>W: active verdict or caller/auth error
    Note over W,M: Rotate by version; verify application actually reloads
```

### 8.2. Cần tách ba loại quyền

1. **Read credential:** workload Orders RS đọc được secret phiên bản đang active.
2. **Update/rotate credential:** automation/operator được quyền tạo version mới theo change policy.
3. **Revoke credential ở AS:** identity team/automation thực hiện vô hiệu hóa phương thức xác thực cũ.

Không cấp cả ba quyền cho mỗi pod. Kẻ chiếm một RS chỉ nên có khả năng sử dụng những credentials mà RS hợp lệ cần, **không được tùy ý tạo secret quyền cao hoặc disable AS registrations**.

## 9. Nơi lưu secret: so sánh lựa chọn

| Cách lưu | Ưu điểm | Nguy cơ/giới hạn | Phạm vi khuyến nghị |
|---|---|---|---|
| Secret manager chuyên dụng | Version, audit, IAM, rotation workflow, đôi khi dynamic credentials | Phụ thuộc service/control plane; runtime vẫn cần tải/nạp | Production workloads |
| KMS/HSM | Hạn chế truy cập khóa, cryptographic operations, có thể non-exportable | Không thay secret manager cho mọi ứng dụng/plain credentials | Keys có tác động lớn |
| Kubernetes Secret + encryption at rest/RBAC | Tích hợp Pod/volume và API server | Base64 không encryption; RBAC/etcd/backups phải bảo vệ | Delivery layer có kiểm soát |
| Mounted secret volume từ external provider | Update dữ liệu volume, hạn chế env exposure | App phải reload; CSI sync semantics khác nhau | Container workloads |
| Environment variable từ Secret | Đơn giản, Spring properties đọc thuận tiện | Có thể lộ qua process diagnostics; không tự cập nhật | Đã review risk và restart orchestration |
| OS protected file/keystore | Hỗ trợ filesystem ACL, cert/private key và permissions | File copies/backups và runtime access cần kiểm soát | VM/bare metal/PKI |
| Source code/config repo | Dễ deploy | **Nguy cơ lộ qua Git, build artifacts, code review** | **Không đặt raw secret** |
| Client mobile/browser app | Dễ phân phối | Người nhận có thể đọc/reverse engineer | **Không lưu confidential client secret** |

**Không có lựa chọn “bất khả xâm phạm”.** Secret manager giúp giảm rủi ro nhưng secret đã được giải mật để dùng tại RS thường tồn tại trong memory, qua TLS client hoặc trong process context. Nếu workload bị compromise, cần giả định attacker có thể sử dụng/đọc credential mà workload có quyền.

### 9.1. Ưu tiên “không tạo long-lived secret” nếu kiến trúc cho phép

Thứ tự cân nhắc:

1. **Workload identity federation / short-lived identity token** với AS/secret manager hỗ trợ.
2. **mTLS / private_key_jwt** dùng private key non-exportable hoặc key store được bảo vệ.
3. **Dynamic short-lived credentials** có policy/rate giới hạn khi provider hỗ trợ.
4. **Static client secret** nhưng quản lý/version/rotate thường xuyên, scope tối thiểu.

Không có nghĩa private-key auth luôn tốt hơn trong mọi hoàn cảnh; nó tạo PKI/JWK/key-rotation complexity. Chỉ chọn khi AS/client support, vận hành đủ khả năng và threat model chứng minh lợi ích.

## 10. Dùng KMS/HSM đúng mục đích

### 10.1. KMS khác secret manager

**KMS** quản lý cryptographic keys và operations (encrypt/decrypt/sign/verify tùy provider). **Secret manager** lưu/phiên bản hóa credential values và cấp quyền lấy chúng. Một provider có thể tích hợp cả hai, nhưng interface khác:

```text
AS token metadata
  -> envelope encryption using data key
  -> KMS protects wrapping key

RS introspection client secret
  -> Secret manager stores versioned secret
  -> Workload identity grants read
  -> RS uses secret to authenticate AS call
```

Với key có thể thực hiện thao tác bên trong HSM/KMS, **không cần export private key** xuống application nếu provider/protocol hỗ trợ sign/decrypt từ xa. Với OAuth `client_secret_basic`, RS cuối cùng phải có khả năng trình secret cho AS; chỉ encrypt-at-rest không giải quyết runtime compromise.

### 10.2. Envelope encryption

Một mô hình phổ biến:

```mermaid
flowchart LR
    A[Token store sensitive data] --> B[Encrypt using data encryption key]
    B --> C[Ciphertext in datastore]
    D[KMS key] --> E[Wrap/unwrap data key]
    E --> B
    C --> F[AS read]
    F --> G[Authorize decrypt through KMS]
    G --> H[Decrypt only when needed]
```

Quản trị thêm:

- KMS key policy chỉ cấp quyền cho AS workloads.
- Key usage audit và rate/concurrency limits.
- Backup/recovery cho key hierarchy, tránh mất khóa làm token store không đọc được.
- Key rotation/rewrap theo định dạng ciphertext và version metadata, không “xóa master key cũ ngay” trước khi migrate.
- Không đưa decrypted values vào debug traces hoặc dump.

### 10.3. HSM không tự xác minh quyền OAuth

HSM có thể ký assertion hoặc bảo vệ khóa, nhưng **AS phải xác minh `aud`, `iss`, `sub`, thời hạn, jti/replay và client registration** theo protocol nếu dùng `private_key_jwt`. Crypto-valid assertion không đồng nghĩa grant/access policy hợp lệ.

## 11. Workload identity: cấp secret đúng cho từng runtime

Trong Kubernetes/cloud, một workload có thể được xác thực với secret manager dựa trên **service account identity**, token ngắn hạn và trust configuration, thay vì lưu một “bootstrap vault token” lâu dài trong Pod.

```text
orders-rs-prod service identity
    can read secret/orders-rs-prod-introspection/current
    cannot read secret/payments-rs-prod-introspection
    cannot list all secrets
    cannot update, rotate, delete or revoke AS client credentials
```

### 11.1. Workload identity phải ràng buộc nhiều ngữ cảnh

- Cluster/project/account được tin cậy.
- Namespace và service account cụ thể (nếu provider dùng).
- Environment prod khác staging.
- Audience/issuer của identity token phù hợp secret manager.
- Token lifetime và issuer key rotation.
- Không tự cho phép wildcard service accounts chỉ vì namespace là `prod`.

### 11.2. Metadata service / identity token không phải tài nguyên công khai

Một SSRF hoặc compromise của Pod có thể khai thác workload identity để gọi secret manager theo quyền của workload. Vì vậy **IAM least privilege** và egress controls vẫn quan trọng, ngay cả khi không còn static secrets. Không quảng bá “không dùng secret nên không thể bị lộ credential”.

### 11.3. Đo quyền hạn bằng test âm

Kiểm tra workload Orders:

```text
read orders-rs-introspection current => allowed
read payments-rs-introspection    => denied
read AS root key                  => denied
create/update secrets             => denied
list all tenant secrets           => denied
```

Nếu một rule mới cho phép Orders đọc secret Payments, đó là **privilege escalation**, không chỉ lỗi cấu hình nhỏ.

## 12. Kubernetes Secret: base64 không phải mã hóa

Kubernetes Secret object giúp inject dữ liệu vào Pod, nhưng trường `data` thường là **base64 encoding**, không cung cấp bảo mật nếu người khác đọc được manifest hoặc etcd. Cần bảo vệ:

- Encryption at rest cho Kubernetes Secret storage/etcd theo cluster/provider.
- Kubernetes RBAC trên `get/list/watch` Secret, namespace/service account isolation.
- etcd backups/snapshots và administrative access.
- Secret manifests **không commit raw values** vào Git.
- Pod security, exec/debug/ephemeral containers và permissions.
- Audit secret reads, không log API response body.
- Rotation/rollout và kiểm chứng ứng dụng đã dùng version mới.

### 12.1. Mẫu Deployment tham khảo dùng `secretKeyRef`

Manifest sau **chỉ tham chiếu** một Secret đã được một hệ trusted provisioning tạo. Không chứa raw secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-rs-prod
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:approved-release
          env:
            - name: ORDERS_RS_INTROSPECTION_CLIENT_ID
              value: orders-rs-prod
            - name: ORDERS_RS_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
          ports:
            - containerPort: 8080
```

**Điểm yếu cần chấp nhận nếu dùng env:** Khi Secret được update, **process environment của container đang chạy không tự thay đổi**. Cần orchestrated rolling restart/redeployment và xác minh rằng RS thực sự dùng credential mới. Không commit file chứa actual `client-secret` value vào GitOps repo.

### 12.2. Mounted volume và CSI

Một số external secret providers/CSI drivers có thể refresh file trong volume. Tuy nhiên:

1. **Provider cập nhật file** không đồng nghĩa Spring Boot bean đang giữ secret đã nạp lại.
2. Tùy provider, volume có thể update bằng symlink/atomic rename; consumer nên xử lý đọc lại và permission đúng.
3. `subPath` mounts và một số cơ chế sync có **giới hạn cập nhật**.
4. App phải hỗ trợ hot reload atomically hoặc rollout restart có kiểm soát.
5. Nếu secret là private key/cert, client connection pool/TLS context có thể cần rebuild.

**Không hứa “Kubernetes Secret rotate thì mọi ứng dụng lập tức dùng credential mới”.** Test từng delivery adapter và runtime.

### 12.3. Tránh shell echo secret

Không sử dụng lệnh minh họa kiểu `kubectl get secret ... -o jsonpath=... | base64 -d` trong pipeline logs, vì có thể lộ raw secret. Kiểm chứng rotation bằng **version metadata và AS authentication canary**, không bằng in secret ra console.

## 13. Spring Boot: cấu hình RS introspection credential

Trong Spring Security Resource Server (Servlet opaque token), các properties thường là:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
```

Trong đoạn YAML, `ORDERS_RS_INTROSPECTION_CLIENT_SECRET` là **tên biến/secret reference**, không phải giá trị secret. Không đặt credential literal trong `application-prod.yml`, Helm values công khai, test snapshots hay pull request.

Ví dụ quyền API cần được cấu hình riêng:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResourceServerSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApiChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(resource -> resource
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

Đây là **một cấu hình route mẫu**, chưa phải toàn bộ production setup: CSRF/CORS/session behavior, actuator management endpoints, audience/tenant/object checks, HTTP client TLS/timeouts và secrets runtime refresh cần được review riêng.

### 13.1. Cấu hình mối quan hệ “secret + audience”

Một secret được xác thực thành công tại `/introspect` **không có nghĩa mọi AT active đều dùng được ở Orders API**. AS có thể trả:

```json
{
  "active": true,
  "aud": "https://api.example.test/payments",
  "scope": "payments:read"
}
```

RS phải có **audience validator/authorization policy** cho Orders riêng. Đừng dùng quyền `client_id` của RS làm quyền truy cập data plane. Việc rotation introspection secret **không nên nới audience/scope rules**.

### 13.2. Khi dùng custom introspector bean

Một số ứng dụng khai báo `OpaqueTokenIntrospector` tùy chỉnh để kiểm tra audience/exp/tenant hoặc đo metrics. Nếu thay default bean, cần giữ **trusted delegation** tới AS và phương thức xác thực RS đúng. Nếu code khởi tạo một custom principal mà không introspect AT thật, secret manager chuẩn cũng không cứu được hệ.

### 13.3. Không log Spring `Environment`/`@ConfigurationProperties`

Property binding và exception handling có thể đưa secret vào:

- Application startup failure messages.
- `/actuator/env`, `/actuator/configprops` nếu chưa được bảo vệ/sanitized.
- Diagnostics/support bundles.
- `@ToString` của configuration object.
- Debug logs lúc auto-configure HTTP client.

Đảm bảo management endpoints được bảo vệ, sanitization được test, và không viết `log.info("config={}", config)` với raw client secret.

## 14. Lấy secret động và reload runtime một cách an toàn

Một phương pháp là workload lấy **secret version mới** từ manager rồi rebuild client credential provider. Nhưng những điều phải giải quyết:

| Vấn đề | Test cần chứng minh |
|---|---|
| Nạp value mới | In-memory credential thực đổi, không chỉ manager metadata |
| Atomic replacement | Không gửi một nửa value cũ, nửa value mới |
| In-flight calls | Một request đang chạy dùng một credential version nhất quán |
| Connection pools | HTTP client/TLS context dùng key/cert version mới khi cần |
| Fallback | Nếu version mới sai, xử lý theo rollback/overlap policy, không fail-open |
| Observability | Log version alias, không log raw secret |
| Cache | Principal/positive introspection cache không che lỗi credential mới |
| Cleanup | Secret version cũ hết dùng được đưa khỏi active provider, không giữ mãi |

**Không tự giả định `@RefreshScope` hoặc file mount update sẽ làm mọi HTTP client hot reload.** Nhiều beans/built clients capture secret một lần trong constructor. Phải test chính xác vòng đời bean và client.

### 14.1. Mô hình provider được version hóa

```text
CredentialProvider:
    version = v42
    credentialReference = secret-manager://orders-rs/current

    snapshotForRequest():
        get immutable (clientId, secretVersionHandle) pair

On rotation:
    load and validate v43 from secret manager
    build new HTTP auth/client state
    atomic swap v42 -> v43
    retire v42 when approved; audit event
```

Đây là **pseudocode thiết kế**, không phải một API Spring Security mặc định. Nếu một AS chỉ cho phép **một active client secret** tại một thời điểm, atomic swap trong một RS **không giải quyết được cửa sổ rolling deployment** của nhiều pods; phải có phối hợp AS-side cutover hoặc thiết kế không gián đoạn khác.

### 14.2. Restart-based rotation vẫn có thể đúng

Với số lượng workloads vừa phải, **rolling restart** và canary thường đơn giản, audit dễ hơn hot reload tùy biến. Điều kiện:

- AS chấp nhận credential version phù hợp trong thời gian rollout hoặc có kế hoạch cutover.
- Readiness probe chỉ báo ready khi RS có thể xác thực với AS theo quy trình canary đã thiết kế.
- Không log secret trong startup errors.
- Có cách rollback thực tế, được AS hỗ trợ.
- Mọi replicas/regions xác nhận dùng version mới trước khi revoke version cũ.

Không coi “Secret object updated” là trạng thái hoàn tất; **chỉ coi xong khi AS chấp nhận bản mới và bản cũ bị vô hiệu hóa theo kế hoạch**.

## 15. Sinh client secret: entropy, length và serialization

Nếu AS/provider cho phép tự tạo client secret, dùng **CSPRNG**/provider-approved generator, không dùng thời gian hiện tại, UUID predictable, password thủ công hoặc chuỗi cố định trong code.

### 15.1. Java 17: ví dụ CSPRNG chỉ dùng trong test/provisioning được kiểm soát

```java
package com.example.security.provisioning;

import java.security.SecureRandom;
import java.util.Base64;

public final class SecretGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    private SecretGenerator() {}

    // Demo only: do not print production secrets in CI logs.
    public static String generateOpaqueClientSecret() {
        byte[] value = new byte[32]; // 256 random bits before Base64url encoding
        RNG.nextBytes(value);
        try {
            return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(value);
        } finally {
            java.util.Arrays.fill(value, (byte) 0);
        }
    }
}
```

Lưu ý: Xóa `byte[]` là biện pháp hạn chế **một bản copy**, nhưng `String` kết quả immutable vẫn có thể nằm trong JVM memory cho đến khi GC. Với Java/Spring, không tuyên bố có thể **zeroize tuyệt đối** mọi secret memory. Một secret manager/AS có thể tự generate secret theo chuẩn và an toàn hơn việc mỗi workload sinh giá trị.

### 15.2. Bảo đảm secret phù hợp method/provider

Không phải AS nào cũng chấp nhận arbitrary base64url secret hoặc chiều dài giống nhau. Kiểm tra:

- Endpoint đăng ký credential hỗ trợ loại/độ dài/format nào.
- AS có hash/encode secret phía server đúng policy không.
- Client dùng Basic auth có encode `client_id`/`client_secret` đúng chuẩn OAuth không (không tự ghép Basic string tùy tiện).
- Secret được truyền qua TLS và redaction.
- Non-ASCII/encoding/URL escaping được test nếu provider cho phép.

**Base64 encoding không tạo thêm entropy**; độ mạnh đến từ nguồn random và số bytes ngẫu nhiên.

## 16. Kiểm soát quyền (least privilege) cho secret đọc/ghi/revoke

Thiết kế phân quyền theo **subject, action, resource, environment**:

```text
Subject: workload/production/orders-rs
Actions: read
Resource: secret/production/orders-rs-introspection/current
Conditions: trusted cluster + approved workload identity

Denied:
  write, delete, list-all, read/payments-rs, read/as-root-key
```

Với người vận hành:

- Người tạo/rotate secret có thể cần approval từ owner khác.
- Người được xem audit không mặc định được đọc secret values.
- Incident responder có thể disable credential ở AS theo break-glass workflow có logging.
- Quản trị cloud/K8s cluster có rủi ro rộng hơn ứng dụng; cần MFA, time-bound privilege, audit.
- Không share credential trực tiếp qua chat, ticket hoặc email để “cho tiện hỗ trợ”.

### 16.1. Định kỳ xác minh access policy

Test không chỉ hỏi “workload Orders đọc được secret không” mà còn hỏi:

1. Workload Payments **không** đọc được secret Orders.
2. Staging identity **không** đọc được prod secret.
3. Old/deleted service account **không** đọc được sau offboarding.
4. CI build job **không** có production secret read nếu chỉ compile/test.
5. Secrets backup operator không được tự sử dụng AS client credential tùy ý.
6. Admin access có trace và approvals theo policy.

### 16.2. Secret path không đồng nghĩa permission

Nếu IAM policy có `secret/prod/*`, việc đặt tên `orders-rs-only` không tự hạn chế. Secret manager path là **locator**, còn quyền thực nằm ở authn/authz của provider và AS verifying endpoint.

## 17. Nguyên tắc rotation: phải đổi được mà không hạ cấp bảo mật

**Rotation** thay một credential bằng credential mới, xác nhận mọi consumer đã chuyển và vô hiệu hóa credential cũ. Rotation không hoàn chỉnh khi chỉ:

- Tạo secret manager version mới.
- Cập nhật Kubernetes Secret object.
- Restart một pod.
- Thấy một lần HTTP 200 từ AS.
- Đổi string trong `application.yml`.

Thành công khi **producer/verifier chấp nhận credential mới**, **mọi consumer dự kiến thực sự sử dụng nó**, **credential cũ không còn sử dụng được** và **không có request nào được chấp nhận theo nhánh fail-open**.

### 17.1. Vì sao “zero downtime” cần điều kiện tiên quyết?

Một cluster có 10 RS pods; khi thay secret:

```text
T0: AS accepts v42, all 10 RS pods use v42
T1: secret manager publishes v43
T2: 3 pods use v43, 7 pods still use v42
T3: AS disables v42
T4: 7 old pods receive AS HTTP 401
```

Nếu AS không cho đồng thời `v42` và `v43` hoạt động, **không thể mặc nhiên rolling-rotate zero downtime bằng một `client_id` và một secret slot**. Các lựa chọn phải được **kiểm tra hỗ trợ thực tế**:

1. AS hỗ trợ **hai active credentials** trong overlap window.
2. Dùng **hai RS caller identities/client registrations** tạm thời với quyền tương đương, rotate consumer giữa chúng.
3. AS hỗ trợ mTLS/key set nhiều public keys hoặc `private_key_jwt` với overlapping JWKs.
4. Phối hợp atomic cutover/maintenance window có bounded impact nếu hạ tầng **chỉ hỗ trợ một credential**.

Không tuyên bố “dual-secret rotation” chuẩn RFC 7662. **RFC 7662 không bắt buộc AS hỗ trợ nhiều client secrets cho một client**. Đây là capability của AS/provider/registration.

### 17.2. Nguyên tắc ưu tiên khi rotation

- **Không fail-open:** AS 401/503/timeout không được tạo OAuth principal giả.
- **Không hồi sinh revoked AT/RT:** rotation RS credential không kéo dài token.
- **Không sao chép quyền quá rộng:** new caller identity phải giữ scope/audience tương đương hoặc hẹp hơn.
- **Không log secret để đối chiếu:** dùng version aliases + AS canary.
- **Không kéo dài overlap vô hạn:** càng lâu giữ v42 thì blast radius nếu v42 lộ càng lớn.
- **Không tự động rollback v42 nếu v42 đã bị compromise:** khác planned rotation.

## 18. Runbook rotation RS introspection client secret — có overlap

Ví dụ: Orders RS hiện dùng credential `orders-rs-client:v42`, cần chuyển sang `v43`. **Giả định AS hỗ trợ hai active secret versions hoặc hai client identities hoạt động song song**, và quyền introspection mới đã được kiểm tra.

### 18.1. Bước 0 — Chuẩn bị và đánh giá tác động

1. Xác định **AS endpoint, caller registration, AS provider capability**.
2. Lập danh sách **tất cả consumers**: Orders prod pods/regions, batch jobs, failover/dr test cluster, gateway nếu có.
3. Kiểm tra những services có thể đang share secret v42 trái thiết kế.
4. Xác định plan rollback, overlap duration, change freeze và quyền revoke.
5. Đảm bảo AS/RS metrics phân biệt `active:false` với **AS HTTP 401**.
6. Chuẩn bị synthetic AT test đúng audience/scope để xác minh authn + policy.
7. Xác định phương thức secret delivery và restart/hot-reload thực tế.

### 18.2. Bước 1 — Tạo credential mới không làm hỏng credential cũ

- Tạo `v43` trong AS/secret manager qua approved automation.
- Duy trì `v42` active **chỉ nếu overlap đã được AS hỗ trợ**.
- Gắn version alias/createdAt/owner, không in secret ra logs.
- Kiểm tra caller v43 có quyền introspect **đúng tập resources**.
- Từ môi trường test riêng, xác minh v43 có thể gọi introspection theo policy.

Không tạo v43 với quyền `introspect:any` chỉ để tránh 403; đó là privilege escalation.

### 18.3. Bước 2 — Deploy canary

Chuyển một Orders RS pod/instance canary sang v43:

```mermaid
sequenceDiagram
    autonumber
    participant O as Rotation Operator
    participant M as Secret Manager
    participant C as Orders RS Canary
    participant A as AS
    O->>M: Publish approved secret version v43
    O->>C: Deploy/reload v43 into canary
    C->>A: Introspect test AT using v43
    A-->>C: 200 active=true (known test AT)
    C->>A: Introspect inactive test AT
    A-->>C: 200 active=false
    C-->>O: Canary auth/metrics passed
```

**Với HTTP 200 active:false**, caller có thể đã được xác thực nhưng chưa chắc đúng permission scope; phải dùng cả **known active test AT** thuộc đúng caller-audience context. Kiểm tra local audience/scope enforcement và no credential leakage.

### 18.4. Bước 3 — Rolling deploy toàn cluster

1. Chuyển từng availability zone/replica set, giữ min-ready pods theo SLO.
2. Kiểm tra AS caller 401/403/429/5xx và introspection latency theo region.
3. Theo dõi tỷ lệ fresh AS verdicts, cache hit/miss và authorized API requests.
4. Mỗi replica báo **nonsecret version alias** trong deployment metadata/health status nội bộ.
5. Xác minh không còn process, job hoặc DR instance phụ thuộc v42.
6. Chạy positive/negative AT tests trên mỗi region trước khi đi tiếp.

**Không tự tin từ readiness của load balancer** nếu health check chỉ là `/health` và không xác minh AS caller auth. Cần canary có giới hạn quyền/traffic và tránh gửi AT thực vào synthetic probe.

### 18.5. Bước 4 — Thu hồi v42 có kiểm chứng

Sau khi tất cả consumers dùng v43:

- Disable/revoke v42 tại **AS credential registry**.
- Chặn read/distribution v42 tại secret manager theo retention/audit policy.
- Kiểm chứng v42 bị AS từ chối (ở test/protected verification workflow), v43 vẫn hoạt động.
- Kiểm tra logs/audit không còn AS calls dùng v42; không ghi secret để xác định.
- Kết thúc overlap và ghi change/audit metadata.

Nếu AS cho phép nhiều secrets nhưng **không phân biệt được version trên access logs**, cần thêm caller identity versioning hoặc inventory/provisioning records để xác minh. Không kết luận “v42 retired” chỉ dựa trên việc không thấy lỗi.

### 18.6. Bước 5 — Sau rotation

Đo:

```text
AS caller authentication error rate
Introspection valid response rate
RS authentication dependency failure rate
Protected API latency p95/p99
RS replicas with approved credential version
Old credential acceptance: expected = denied after retirement
```

Ghi timestamp revoke thật ở AS, không chỉ timestamp secret manager version change. Review bất kỳ user-facing 401/503 spike có liên quan; không suy client AT hết hạn nếu AS caller auth lỗi.

## 19. Runbook nếu AS **không** hỗ trợ dual-active secret

Phải xác minh capability từ AS admin/client-registration interface. Không thể triển khai dual-secret bằng assumption.

### 19.1. Lựa chọn A — Hai client registrations

```text
orders-rs-old-client  -> introspection allowed for Orders
orders-rs-new-client  -> introspection allowed for Orders
```

Đây là cách overlap theo **identity** chứ không phải theo secret của một client, nếu AS cho phép **nhiều authorized introspection callers** với quyền tương đương. Khi cutover xong, disable old client registration. Cần audit rằng AS không cấp thêm scopes/grants ngoài mục đích.

### 19.2. Lựa chọn B — Maintenance/cutover có gián đoạn giới hạn

Nếu AS chỉ cho một caller registration/secret và không hỗ trợ nhiều identities, có thể buộc:

1. Thông báo và chọn change window.
2. Đảm bảo AS/RS monitor đầy đủ và capacity phù hợp.
3. Chuẩn bị new secret tại hệ đích và consumer deployment.
4. Thực hiện cutover có điều phối ở AS và RS càng atomically càng tốt.
5. Đưa traffic trở lại **chỉ sau khi canary auth pass**, không fail-open.
6. Nếu lỗi, dùng recovery procedure được AS hỗ trợ; không tự giả định old secret còn valid.

**Bảo mật hơn là thừa nhận downtime giới hạn** thay vì âm thầm chấp nhận AT khi AS caller authentication thất bại.

### 19.3. Lựa chọn C — Chuyển cơ chế xác thực

Nếu yêu cầu zero downtime thường xuyên mà AS không cho secret overlap, cân nhắc client authentication phù hợp hơn như `private_key_jwt` với multiple registered public keys hoặc mTLS cert rotation theo provider. Đây là **dự án migration có tests riêng**, không chỉ config toggle.

## 20. Phân biệt planned rotation với emergency rotation

| Khía cạnh | Planned rotation | Suspected compromise |
|---|---|---|
| Lịch | Có change window | Theo incident severity, ưu tiên containment |
| Overlap | Có thể cho nếu risk chấp nhận và AS hỗ trợ | **Hạn chế tối đa**, không duy trì leaked version vì thuận tiện |
| Quyền cũ | Retire sau cutover | Revoke sớm theo incident containment |
| Rollback | Có thể nếu old version chưa compromise và policy cho | Không quay lại version bị nghi lộ |
| Communication | Ops/Identity/clients | Security incident commander, legal/compliance nếu cần |
| Evidence | Change logs/deploy audit | Forensic evidence, access logs/credential-use history |
| Scope | Chủ yếu credential đích | Điều tra AT/RT/DB/keys/workloads liên quan |

### 20.1. Một secret bị lộ có thể đã bị copy nhiều lần

Xóa file khỏi repository hoặc secret manager **không khiến các bản sao trước đó biến mất**. Cần revoke ở AS/target verifier và đánh giá mọi hệ tiêu thụ. Rewriting Git history có thể giảm exposure mới nhưng không đảm bảo xóa khỏi forks/caches/CI logs.

### 20.2. Ưu tiên containment khi secret đang bị lợi dụng

Không chờ hoàn tất rolling deploy nếu old credential đang bị dùng trái phép và nguy cơ cao. Incident response có thể chấp nhận gián đoạn có kiểm soát để revoke ngay; mọi bước vẫn phải ghi rõ quyền người thực hiện và kiểm chứng AS đã từ chối leaked credential.

## 21. Rollback và cách tránh “two-phase rotation” giả

Một kế hoạch rollback hợp lệ phải trả lời:

- AS có **còn chấp nhận** credential cũ không?
- Credential cũ có **bị compromise** không?
- Có cần rollback cả **application code / secret references / AS registration**?
- Có thể re-enable old version mà vẫn đáp ứng security policy không?
- Ai được phê duyệt rollback?
- Canary nào chứng minh hồi phục mà không mở rộng quyền?

### 21.1. State machine rotation gợi ý

```mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> PREPARED: approved new credential
    PREPARED --> CANARY: deploy/test new
    CANARY --> ROLLOUT: positive + negative tests pass
    ROLLOUT --> VALIDATE: all consumers migrated
    VALIDATE --> RETIRE_OLD: old credential revoked at verifier
    RETIRE_OLD --> COMPLETED: audit + post-check
    CANARY --> RECOVER: failure (planned and old safe)
    ROLLOUT --> RECOVER: failure (planned and old safe)
    RECOVER --> PREPARED: safe retry
    PREPARED --> EMERGENCY_REVOKE: compromise suspected
    CANARY --> EMERGENCY_REVOKE: compromise suspected
    ROLLOUT --> EMERGENCY_REVOKE: compromise suspected
    EMERGENCY_REVOKE --> INCIDENT_REVIEW
```

Trong **emergency path**, không được ép quay lại `RECOVER` với leaked credential. Thực hiện containment và recovery bằng **credential mới không bị compromise**.

### 21.2. Idempotency và concurrency trong automation

Rotation automation có thể bị retry nếu CI job timeout. Cần:

1. **Rotation operation ID** không chứa secret, dùng để deduplicate.
2. Version transition được ghi atomically trong manager/AS khi khả thi.
3. Không tạo 10 secrets vì pipeline retry cùng một job.
4. Không retire old credential trước khi consumer readiness đạt, trừ emergency.
5. Khi hai operators cùng rotate, lock/approval policy tránh race.
6. Audit log ghi **actor, action, approved version alias**, không raw value.

## 22. Hạn dùng, thời gian overlap và vòng quay rotation

Không có một chu kỳ OAuth bắt buộc như “30 ngày cho mọi secret”. Tần suất phụ thuộc loại credential, provider support, exposure risk, automation và khả năng khôi phục.

| Credential | Hướng tiếp cận |
|---|---|
| RS static introspection secret | Tự động/định kỳ rotation theo risk và AS support; revocation khi compromise |
| Token endpoint client secret | Theo client owner, grant scope và deployed consumers |
| RT của user/client | Rotation/reuse detection và inactivity/absolute lifetime policy riêng |
| mTLS cert/private key | Theo certificate validity, PKI controls và cert/key rollover |
| Private-key JWT signing key | Key set/JWK rotation và assertion lifetime/replay checks |
| HMAC token-store lookup key | Versioned lookup migration, không cắt lookup token đang sống |
| DB password | Provider-supported dual user/dynamic credential rotation |
| KMS wrapping key | Rewrap/migration và backup recovery dependency |

### 22.1. Overlap window phải là một risk decision

```text
overlap_window >= maximum safe rollout time + verification buffer
overlap_window <= security policy exposure budget
```

Đây là **định hướng lập kế hoạch**, không phải công thức RFC. Nếu rollout thực tế dài hơn exposure budget, phải **thiết kế cách triển khai khác**; đừng đơn giản kéo overlap dài vô hạn. Với secret bị leak, exposure budget có thể gần như bằng 0.

### 22.2. Theo dõi “age” bằng metadata, không đếm ngày trong password

Secret names hoặc password suffix như `secret_2026_12_05` không đủ để xác minh actual rotation; dùng version metadata + AS verification logs. Đừng tiết lộ expiry/rotation schedule vào public app responses nếu không cần thiết.

## 23. Client secret phía Authorization Server: không lưu plaintext tùy tiện

Nếu tổ chức **sở hữu AS** và phải xác thực `client_secret`:

- Dùng framework/AS provider đã được đánh giá bảo mật, **không tự viết authentication protocol ad hoc**.
- Không lưu raw client secret/plaintext trong client registration database nếu có thể tránh.
- Nếu dùng verifier từ secret có entropy cao, dùng **approved one-way secret hash/verifier** với key management/rate limiting phù hợp; với human passwords, dùng adaptive password hashing. Cách lưu cụ thể phụ thuộc AS provider, performance và threat model.
- Nếu AS buộc giữ plaintext để thực hiện protocol nào đó, encrypt at rest, giảm access và làm rõ vì sao không thể hash.
- Thực thi **constant-time comparison ở lớp verifier phù hợp** để tránh timing leaks, nhưng đừng tuyên bố constant-time một bước chữa toàn bộ side-channel.
- Giới hạn attempts, audit failed caller auth mà không log secret.
- Cho phép **nhiều credential versions** chỉ khi AS thực sự hỗ trợ và theo policy.
- Không reuse secret của AS admin cho RS caller.

### 23.1. Đừng hash client secret bằng `SHA256(secret)` rồi coi đủ mọi trường hợp

Chiến lược hash cần xét entropy/guesses, breach impact, rate limits và provider design. Một client secret CSPRNG 256-bit khác mật khẩu người dùng 8 ký tự; nhưng bare hash có thể tạo tương quan/copy và thường thiếu key version/secret lifecycle. Nên dựa vào AS provider/credential registry được harden và review security.

### 23.2. Authentication failure phải khác inactive token verdict

Nếu client secret sai, AS nên xử lý theo API auth semantics (`401` cho unauthenticated caller, hoặc behavior theo AS profile). Không trả `active:false` **chỉ để che việc RS caller authentication thất bại** nếu API contract yêu cầu caller auth trước; nếu AS có deliberate privacy semantics khác, phải ghi rõ và test. Tách telemetry `as_caller_auth_failed` khỏi `token_inactive`.

## 24. HMAC/pepper bảo vệ opaque token store

AS thường nhận bearer AT có entropy cao và cần tra cứu token/grant state. Lưu raw bearer token làm primary key trong DB có thể khiến **database read access biến thành quyền replay mọi token**.

### 24.1. Ý tưởng lưu lookup digest

```text
On issuance:
  rawToken = CSPRNG(32 bytes or approved format)
  lookupDigest = HMAC_SHA256(lookupKey_v7, rawToken)
  persist lookupDigest, keyVersion=v7, metadata, state, exp
  return rawToken once through trusted token response

On introspection:
  receive raw token over TLS
  compute allowed versioned lookup digests
  constant-time or indexed lookup as designed
  read token status/exp/grant/caller policy
  return active true/false
```

**Đây là một kiến trúc ví dụ**, không phải RFC 7662 bắt buộc HMAC. Có hệ dùng hashed random token + DB index khác. Yêu cầu chính: raw AT/RT không phải thứ bất kỳ DB reader nào có thể copy và replay. Với bearer tokens **entropy cao**, keyed HMAC cũng giúp hạn chế precomputed correlation/digest disclosure nhưng cần bảo vệ `lookupKey`.

### 24.2. Java: tạo HMAC lookup digest trong AS

```java
package com.example.authorization.store;

import java.nio.charset.StandardCharsets;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class TokenLookupDigest {
    private TokenLookupDigest() {}

    public static byte[] derive(String rawToken, SecretKey hmacKey) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            return mac.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8));
        } catch (java.security.GeneralSecurityException exception) {
            throw new IllegalStateException(
                "Unable to derive token lookup digest", exception);
        }
    }
}
```

Ví dụ nhận `SecretKey` từ protected key provider, **không** hardcode `byte[] key` trong code. Không ghi `rawToken`/`derive(...)` vào logs hoặc metrics. HMAC output được dùng cho lookup index/record key trong AS, không phải access token mới; **không đưa digest vào `Authorization` header**.

### 24.3. Rotation HMAC key phức tạp hơn đổi RS secret

Giả sử token lưu digest bằng key `K7`, đổi sang `K8`:

```text
Existing active tokens:
  digest = HMAC(K7, rawToken)

Newly issued tokens:
  digest = HMAC(K8, rawToken)
```

Vì AS **không lưu raw token**, không thể tự rehash một chiều `digest(K7)` sang `digest(K8)` mà không có raw token. Có thể:

1. Giữ lookup cả `K7`/`K8` trong khoảng **bounded by surviving token lifetime**.
2. Token issuance mới dùng `K8`; token cũ được tra cứu bằng `K7` nếu AS biết candidate key versions.
3. Retire `K7` sau khi mọi tokens còn dùng K7 đã expired/revoked và state/backup issues được xử lý.
4. Nếu K7 **bị compromise**, thực hiện incident plan có thể revoke tất cả tokens liên quan và yêu cầu re-authorization; không giữ K7 chỉ vì convenience.

**Không đột ngột xóa K7** nếu vẫn còn AT hợp lệ cần introspection, trừ khi đó là quyết định containment. Cũng không giữ vô hạn K7 vì “backward compatibility”.

### 24.4. Lookup digest version không phải token issuer version

`lookup_key_version` là metadata nội bộ AS, không phải claim client đáng tin được gửi kèm AT. Không để attacker chọn HMAC key version từ arbitrary request header khiến AS gọi KMS không giới hạn. Bounded key ring, rate limits và lookup policy là bắt buộc.

## 25. mTLS client private key và certificate rotation

Trong OAuth 2.0, **mTLS** có hai ứng dụng cần phân biệt:

1. **Client authentication**: workload chứng minh sở hữu private key tương ứng certificate đã được AS đăng ký/tin cậy.
2. **Certificate-bound access token**: AT có binding với certificate thumbprint; khi RS nhận request, phải kiểm tra certificate của sender khớp binding theo RFC 8705 và profile.

Hai việc có thể dùng cấu hình liên quan nhưng **không đồng nhất**. RS introspection client mTLS key có thể khác certificate mà OAuth client dùng để gọi resource API.

### 25.1. Certificate không phải secret; private key là secret

| Thành phần | Bảo mật |
|---|---|
| Public certificate chain | Có thể phân phối, nhưng cần validate trust/identity/validity |
| Private key (PKCS#8/PKCS#12/JKS/HSM handle) | Quyền đọc/ký bị giới hạn nghiêm ngặt |
| Truststore | Chính sách tin cậy: kiểm soát integrity/cấu hình |
| Private-key password | Secret bổ sung; không thay OS/HSM permissions |
| Thumbprint trong `cnf` | Token binding metadata; không phải secret |

Không đặt mTLS private key trong container image; dùng protected key store, secret manager/CSI volume hoặc HSM/KMS-backed client nếu provider hỗ trợ.

### 25.2. Rotation khi certificate-bound AT còn sống

```text
AT1 bound to certificate fingerprint F_old
Client presents certificate F_new after rotation
RS compares F_new != F_old
=> AT1 must be rejected under binding policy
```

**Không “sửa” RS để tạm bỏ cert binding trong overlap**. Có thể cần OAuth client xin AT mới gắn `F_new`, đồng thời kiểm soát overlap cert/issuer trust theo policy. Một certificate rotation thành công ở TLS layer không tự bảo đảm existing certificate-bound AT tiếp tục hợp lệ.

### 25.3. Test mTLS rotation

- Private key mới đúng certificate, chain và EKU/profile theo AS policy.
- AS xác thực RS/client bằng certificate mới được đăng ký.
- Certificate cũ bị thu hồi/từ chối đúng hạn.
- Client AT cũ bound với cert cũ **không** được dùng với cert mới.
- Load balancer/proxy không làm mất trusted client certificate identity.
- Không tin `X-Client-Cert` từ Internet; nếu proxy truyền header, cần mạng tin cậy và strip/overwrite.
- Certificate renewal không vô tình làm thay đổi binding mà client chưa reissue AT.

## 26. `private_key_jwt`: rotation public key và assertion lifetime

Một confidential client có thể dùng JWT assertion ký bằng private key thay client secret. AS cần đăng ký **public key/JWKS** và ràng buộc assertion với đúng client/audience, lifetime và replay policy.

### 26.1. Không nhầm ba loại JWT

| JWT | Mục đích | Ai xác minh? |
|---|---|---|
| `private_key_jwt` client assertion | Xác thực client khi gọi token endpoint hoặc endpoint AS hỗ trợ | AS |
| JWT access token | Client gọi RS trong JWT validation profile | RS |
| DPoP proof JWT | Chứng minh sender key cho HTTP request | RS/AS theo endpoint |

Một OAuth stack dùng opaque access token **vẫn có thể** dùng `private_key_jwt` để xác thực RS hoặc OAuth client, nhưng **không vì thế biến AT thành JWT**.

### 26.2. Key-set rollover có overlap

```text
v1 private signing key -> AS trusts public JWK v1
v2 private signing key -> AS trusts public JWK v2
During approved overlap:
  AS recognizes both v1/v2 (if provider supports)
Client switches to v2
After in-flight assertions and rollout:
  AS removes v1 public key
```

Không để `kid` do attacker cung cấp làm AS fetch arbitrary URL/JWKS. AS chỉ dùng registered trusted key set, algorithm allowlist và validate `iss`, `sub`, `aud`, `exp`/`iat`/`jti` theo profile. Assertion phải sống ngắn và hạn chế replay.

### 26.3. Private-key leak khác client secret leak

Nếu private key bị lộ, attacker có thể tạo assertions mới cho đến khi AS loại key/registration theo policy. Xóa public JWK không xóa bản sao private key attacker giữ, nhưng **AS ngừng tin key** sẽ chặn assertions tương ứng. Phải xem xét các tokens/grants đã được cấp trong giai đoạn compromised, không chỉ assertions tương lai.

## 27. DPoP private key và đổi key trong opaque token flow

**DPoP** theo RFC 9449 là cơ chế sender-constraining. AT có thể opaque đối với RS và introspection response có `cnf.jkt` xác nhận public key thumbprint được token binding.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: AT1 + signed DPoP proof with K_old
    R->>A: Introspect AT1
    A-->>R: active=true, cnf.jkt=thumbprint K_old
    R->>R: Verify proof htm/htu/ath/jti/iat and key binding
    R-->>C: Allowed if all checks pass
    Note over C: Client rotates key to K_new
    C->>R: Same AT1 + proof with K_new
    R->>R: K_new thumbprint != AT1 cnf.jkt
    R-->>C: Reject, require newly bound AT
```

Không coi DPoP key là `client_secret`. Rotation key có thể yêu cầu **lấy AT mới bound với key mới**, tùy grant/provider. Không bỏ kiểm tra `cnf.jkt`, `ath`/`htm`/`htu`/`jti` replay chỉ để giảm số 401 trong rollout.

### 27.1. Trách nhiệm của client

- Bảo vệ DPoP private key trong OS keystore/secure enclave nếu khả dụng.
- Chỉ dùng trong đúng OAuth context; không copy key qua tất cả user devices.
- Không đưa private JWK vào logs hoặc frontend debug snapshots.
- Có quy trình rotate/reissue AT theo account/session policy.
- Mất key có thể làm AT hiện tại không sử dụng được; client nên xử lý bằng OAuth flow phù hợp.

### 27.2. Mất cả AT và sender key

DPoP/mTLS giảm rủi ro **chỉ lộ AT**, nhưng không chống được attacker có **cả AT lẫn private key hoặc khả năng ký bằng key**. Incident response phải revoke AT/grant và rotate/revoke key theo khả năng compromise.

## 28. Khóa ký JWT/JWE trong AS hỗn hợp

Trong kiến trúc kết hợp, AS có thể phát:

- Opaque AT cho Orders RS, RS introspect.
- JWT AT cho một API khác, RS xác minh chữ ký.
- JWT ID token cho OIDC.
- JWT client assertion (không phải AT).

**Không trộn lịch rotation** của:

1. AS signing private key/JWKS used for JWT verification.
2. AS HMAC token lookup key used for opaque token datastore.
3. RS introspection client secret/key.
4. Client DPoP/mTLS sender key.

### 28.1. Khi rotate JWT signing key

AS có thể publish overlapping public JWKs với `kid`, bắt đầu ký bằng key mới và giữ key cũ đủ lâu cho tokens hợp lệ đã được ký trước đó, theo policy. RS cần cập nhật JWKS cache đúng, có issuer/audience/algorithm allowlist. Điều này **không trực tiếp thay đổi** cách RS xác thực opaque AT qua introspection.

### 28.2. Nếu signing key bị compromise

Có thể phải loại key khỏi JWKS/trust và revoke/reissue affected tokens theo incident plan, dù gây gián đoạn. Với opaque tokens, phạm vi có thể khác vì chúng không dựa trên key ký JWT để RS verify. Không giả định rotate một signing key sẽ vô hiệu hóa mọi opaque token.

## 29. Secret cho database, Redis và cache

Một RS có thể chỉ cần AS introspection; AS thường cần DB/token store, Redis và KMS. Những credential hạ tầng này có thể có blast radius **rộng hơn** RS client secret.

### 29.1. Database roles

```text
AS token-reader:
  SELECT on token state tables
  no DDL, no superuser

AS token-issuer:
  minimal INSERT/UPDATE on issuance/grant tables

Reporting/analytics:
  aggregate/views only, no raw token credentials

DB administrator:
  break-glass, time-bound access, audit
```

Hệ thực tế có thể cần phân quyền khác theo transaction model, nhưng **không cấp `db_owner` hoặc superuser cho mọi microservice**. Ngay cả khi DB chỉ lưu HMAC digest, metadata token/grant/subject vẫn nhạy cảm.

### 29.2. Redis AUTH/ACL và token cache

- Redis connection TLS và credentials/scope cho RS/AS đúng namespace/key patterns.
- Không đặt raw bearer AT làm Redis key.
- Cân nhắc HMAC token fingerprint/cache key từ trusted key provider.
- Giới hạn TTL theo token `exp` nếu introspection response có `exp`.
- Không cho staging Redis identity truy cập prod.
- Rotate Redis users/passwords theo khả năng dual-user/ACL của provider.
- Không giữ `active:true` stale vô hạn chỉ vì Redis/AS chưa sẵn sàng.

### 29.3. DB secret rotation không đồng nghĩa kết nối cũ biến mất

Connection pool có thể giữ connections đã xác thực trước rotation. Một số databases khi đổi password **không hủy kết nối đang tồn tại**; cần policy đóng/migrate sessions, audit và xác nhận credential cũ không tạo connection mới. Với multi-region, kiểm tra connection pool của từng replica.

## 30. CI/CD và Infrastructure-as-Code không được trở thành nơi phát tán secret

**Nguồn rò thường gặp**:

- `.env` hoặc `application-prod.yml` commit nhầm.
- Helm values chứa raw secret, được lưu trong CI job artifacts.
- Terraform state/plan chứa sensitive values.
- Shell bật `set -x` ghi arguments và environment.
- CI debug attachment, test failure screenshot, build output.
- Developer copy Basic header/secret vào issue tracker.
- Container image layers chứa secret do Dockerfile `ARG`/`ENV` hoặc `COPY`.
- Build provenance/cache chứa config bí mật.

### 30.1. Mô hình provisioning đề xuất

```mermaid
flowchart LR
    A[Reviewed IaC / Git] --> B[Defines secret reference and IAM only]
    B --> C[Deployment]
    D[Approved Identity Automation] --> E[Secret Manager]
    E --> C
    C --> F[Workload with scoped identity]
    F --> G[Authorization Server]
```

GitOps lưu **references, policy templates, IDs không nhạy cảm**, không lưu raw values. Nếu buộc mã hóa secrets trong Git (sealed/encrypted GitOps workflow), phải bảo vệ encryption keys, RBAC, rotation và backup, đồng thời audit decrypt paths; mã hóa file không tự đảm bảo private keys không bị giải lộ trong pipeline.

### 30.2. CI OIDC federation và permissions

Nếu platform hỗ trợ, CI có thể dùng short-lived OIDC workload identity để lấy quyền deploy, thay static cloud keys dài hạn. Nhưng:

- Trust policy phải ràng buộc repository, branch/environment, workflow identity.
- PR từ fork/untrusted code **không** được nhận quyền đọc prod secrets.
- Job build/test thường không cần prod secrets.
- Approval cho production rotation tách khỏi arbitrary build.
- Secrets không xuất hiện trong test artifacts hoặc lệnh debug.

### 30.3. Secret scanning và false confidence

Secret scanning pre-commit/server-side CI giúp phát hiện common credential formats, nhưng opaque tokens có thể trông như random strings. Do vậy:

- Quét theo context/known prefix và allowlist có kiểm toán.
- Dùng sentinel/fake tokens trong test fixtures.
- Review Terraform/Helm/build logs/artifacts và container layers.
- Khi scan báo leak: **treat as exposed until assessed**, không chỉ delete commit.
- Không upload secret nghi lộ tới dịch vụ online không được phép để “kiểm tra có thật không”.

## 31. Logs, tracing và metrics: phải redaction cả request và exception

Với introspection, **hai credential nhạy cảm nằm trên cùng outbound call**:

```http
Authorization: Basic <REDACTED_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<REDACTED_BEARER_AT>
```

Nếu chỉ redact `Authorization`, form body `token=...` vẫn lộ. Nếu chỉ redact request body, Basic header vẫn lộ. Nếu RS dùng mTLS/private_key_jwt, client assertion/private key material cũng cần bảo vệ.

### 31.1. Allowlist những trường được log

```json
{
  "event": "oauth_introspection_attempt",
  "request_id": "req-test-019",
  "resource_server": "orders-api",
  "issuer_alias": "primary-as",
  "caller_alias": "orders-rs",
  "credential_version_alias": "v43",
  "http_status_class": "2xx",
  "duration_ms": 35,
  "outcome": "inactive"
}
```

**Chỉ ghi version alias nếu có nguồn server-trusted**, không ghi actual secret. `active:false` là outcome được RS nhận, không tự giải thích expired/revoked. Với HTTP 401/429/5xx, `outcome` cần là **error class riêng**, không phải inactive.

### 31.2. Phải kiểm tra thư viện HTTP / APM

- Interceptor có log full HTTP request/response bodies không?
- `curl -v`/wire logging trong job production có lộ Authorization không?
- Reverse proxy có log query string/header/body không?
- Exception stacktrace có vô tình bao gồm request URL với `token` parameter không?
- APM instrumentation có capture `Authorization`, `client_assertion` hay request forms không?
- Đã sanitize Actuator `env`/`configprops` chưa?
- Structured logs có bounded labels và retention không?

**Không dùng query string để gửi bearer AT hoặc client secret**. URLs thường bị lưu trong access logs, browser history, referrer và proxy caches.

### 31.3. Metric cardinality và privacy

```text
SAFE:
  oauth_introspection_errors_total{
    resource_server="orders-api",
    issuer_alias="primary-as",
    error_class="as_http_401"
  }

UNSAFE:
  oauth_introspection_errors_total{
    client_secret="<actual_value>",
    token="<raw_at>",
    subject="<user_id>"
  }
```

Không dùng raw token, HMAC digest hay arbitrary tenant ID làm Prometheus label. Nếu cần forensic correlation, dùng event store có ACL và retention, không chuyển full credential lên dashboard.

## 32. Runtime memory, process dump và secret exposure

Khi app cần dùng credential, nó có thể nằm trong RAM hoặc Java `String` immutable. Một kẻ có quyền đọc process memory/debug API có thể lấy secret dù nó xuất phát từ Vault.

### 32.1. Hardening ở runtime

- Không cho untrusted users `exec` vào production containers.
- Hạn chế `ptrace`/debugger/process dump permissions, process namespace và host access.
- Kiểm soát heap dumps, crash dumps, JVM diagnostic endpoints và support bundles.
- Tắt verbose HTTP request body logging.
- Dùng minimal container privileges, seccomp/AppArmor/SELinux theo platform.
- Ngăn startup error logger dump environment/config.
- Giới hạn exception reporting/sentry crash attachments.

### 32.2. GC không phải cơ chế xóa secret được đảm bảo

Với Java, tạo mới một `String` chứa secret rồi set reference thành `null` **không cam kết xóa bytes trong heap**. Thay vì phụ thuộc zeroization hoàn hảo, ưu tiên:

1. Ít bản copy secret và ít nơi nó được truyền.
2. Short-lived credentials/rotation khi có thể.
3. Runtime access isolation, logs redaction và dump controls.
4. Non-exportable key operations khi protocol/provider cho phép.

### 32.3. Không in secret qua health checks

Readiness nên báo **trạng thái nonsecret** (config version loaded, canary auth state, dependency health) chứ không trả secret, hash hoặc Basic header. Endpoint `/health/details` cũng cần authorization phù hợp, vì nó có thể tiết lộ AS endpoint identity và rotation version.

## 33. Backups, disaster recovery và lưu trữ secret cũ

Một vòng rotation có thể thành công ở primary region nhưng thất bại khi failover vì DR environment vẫn chứa bản v42 cũ hoặc backup AS credential registry.

### 33.1. Những thành phần cần kiểm tra DR

| Thành phần | Câu hỏi DR |
|---|---|
| Secret manager version metadata | DR biết version current và revoked status mới nhất? |
| AS client registrations | Có rollback credential disabled thành active sau restore? |
| AS token store | Revoked/expired AT có bị hồi sinh do backup cũ không? |
| HMAC key ring | Token cũ còn cần lookup bằng key version nào? |
| KMS wrapping keys | DR có decrypt dữ liệu hợp lệ, nhưng không mở rộng quyền không? |
| TLS/mTLS private keys | Certificate/key đã bị compromise có được vô tình restore không? |
| DB/Redis credentials | Replica/pool có dùng password đã rotate? |
| Workload IAM | DR deployment có quyền đọc secret đúng scope? |
| Audit trail | Restore có làm mất evidence/rotation history? |

### 33.2. Không “restore” lại credential đã revoke

```text
T0: credential v42 active
T1: v43 issued, v42 revoked at AS
T2: AS database restored from snapshot T0

Danger:
  v42 becomes active again unless revocation state is reconciled
```

**Một restore an toàn cần reconcile credential revocation/rotation ledger**, không chỉ restore database bytes. Nếu AS provider hỗ trợ tamper-resistant/external revocation store, đánh giá thiết kế đó. Test restore phải chứng minh old caller secret vẫn bị từ chối sau failover.

### 33.3. KMS key retention vs destruction

Xóa KMS wrapping key có thể làm dữ liệu được mã hóa bằng key đó **không thể phục hồi**. Ngược lại giữ key compromise vô thời hạn cũng nguy hiểm. Cần:

- Bản đồ ciphertext/key version.
- Migration/rewrap có checksum và rollback plan.
- Recovery tests trên môi trường tách biệt.
- Crypto-shredding khi đáp ứng retention/legal policy, có approvals.
- Không đưa key recovery material vào general-purpose backup có quyền đọc rộng.

### 33.4. Backup retention không được mở rộng runtime quyền

Backup có thể chứa secret history để phục hồi. Quyền giải mã backup cần **tách khỏi runtime service account**, time-bound và có audit. Không mount toàn bộ secret manager backup vào RS pod để “phòng hờ outage”.

## 34. Secret manager outage và chiến lược ứng dụng

Nếu secret manager mất kết nối khi RS đang chạy:

- RS **đã có** credential hợp lệ trong memory có thể tiếp tục dùng cho đến khi AS revoke/expire theo policy.
- RS **khởi động mới** có thể không lấy được credential và nên báo not-ready/fail closed.
- Nếu dynamic lease hết hạn, RS phải xử lý theo provider semantics, không đoán credential vẫn được AS cho phép.
- Không tự động quay về hardcoded/dev fallback secret.
- Không ghi secret vào disk cache plaintext “tạm thời” nếu không có approved encrypted local cache design.

### 34.1. Cần phân biệt hai outage

| Hỏng gì? | Hệ quả | Kiểm soát |
|---|---|---|
| **Secret manager unavailable** | Khó lấy/reload credential mới | Bound startup/reload behavior, cached current credential policy |
| **AS introspection unavailable** | RS không lấy verdict AT mới | Fail closed, bounded positive caching và HA AS |

Một secret manager khỏe không bảo đảm AS có thể trả introspection; ngược lại AS khỏe không giúp RS caller nếu pod không có credential. Monitoring phải tách hai dependency domains.

### 34.2. Caching secret khác caching token introspection

**Credential cache** giữ client secret/key version để RS gọi AS. **Introspection cache** giữ `active`/metadata của AT sau AS verification. TTL và invalidation của hai loại không liên quan trực tiếp. Không dùng expiry của một làm expiry của loại kia.

### 34.3. Rotation gần AS outage

Giả sử v43 đã publish nhưng AS đang 503:

1. Không kết luận v43 sai vì AS không trả response.
2. Không tự revoke v42 chỉ do rollout time đã trôi qua nếu planned rotation chưa được xác minh (trừ emergency compromise).
3. Pause rollout theo change policy, theo dõi dependency health.
4. Khi AS hồi phục, canary xác nhận v43 được chấp nhận.
5. Tránh retry storm với nhiều pods cùng reload/verify.

## 35. Incident response khi secret bị lộ

Một runbook incident phải phân biệt **phát hiện**, **containment**, **eradication**, **recovery**, **hậu kiểm**. Các bước tùy loại secret và mức độ compromise:

### 35.1. Bước 1 — Xác minh mà không nhân bản secret

- Xác định **secret type, alias, provider, version, scope** và khoảng thời gian exposure.
- Không copy actual secret vào issue ticket, group chat, log collector hoặc “test lại” trên môi trường không tin cậy.
- Nếu có thể, xác minh bằng **version metadata, authorized verification/canary hoặc fingerprint nội bộ do provider cấp**.
- Thu thập evidence cần thiết theo incident policy, giới hạn người đọc và retention.
- Đánh giá có AT/RT/private keys hoặc data-plane secrets cùng bị lộ không.

### 35.2. Bước 2 — Containment

| Secret bị lộ | Containment có thể cần |
|---|---|
| **RS introspection client secret** | Revoke/disable AS caller credential, deploy new scoped credential; kiểm tra introspection abuse |
| **OAuth client secret tại token endpoint** | Revoke client authentication credential, điều tra grants/tokens đã được cấp |
| **Opaque AT** | Revoke AT/grant theo policy; bảo vệ caches/deny window; xem sender binding |
| **Refresh token** | Revoke RT/token family, session/grant; điều tra reuse/rotation |
| **DPoP/mTLS private key** | Remove key trust, reissue bound tokens nếu cần, revoke old-bound AT/grants |
| **HMAC lookup key** | Đánh giá token-store digest exposure, version migration hoặc revoke affected tokens |
| **DB/Redis password** | Rotate DB user/ACL, chặn network access và active sessions, kiểm tra tampering |
| **KMS/HSM privileged credential** | Restrict/disable compromised principal, đánh giá key use, ciphertext/key custody |
| **CI deploy secret** | Disable credential, review unauthorized builds/deploys và artifacts |

**Đổi RS introspection secret không tự thu hồi AT bị trộm.** Ngược lại, revoke một AT không xử lý được việc attacker còn AS/DB admin credential.

### 35.3. Bước 3 — Khôi phục có kiểm chứng

1. Cấp new secret/key ở trusted manager/AS.
2. Triển khai consumers sạch từ artifact/identity được xác minh.
3. Chạy canary với test AT hợp lệ và inactive.
4. Xác minh AS/RS caller errors, HTTP latency, protected API behavior.
5. Xác minh old credential **thật sự bị AS từ chối**.
6. Xem token/grant issuance, introspection audit và data access bất thường trong exposure window.
7. Không khôi phục revoked credential từ backup.

### 35.4. Bước 4 — Post-incident

- Root cause: hardcoded value, public logs, misconfigured IAM, CI artifact, insider access, image layer?
- Detection latency, containment time và revoked-credential acceptance time.
- Số consumers bị ảnh hưởng và có cần user notification/legal review không.
- Update secret scanning, access controls, rotations, runbooks và tests.
- Không giữ raw secret trong tài liệu postmortem công khai; dùng alias/version.

## 36. Sự cố: AS HTTP 401 tăng sau secret rotation

**Triệu chứng**:

```text
09:00 version v43 deployed to orders-api canary
09:01 AS /introspect HTTP 401 starts increasing
09:02 Orders 401/503 responses increase
09:03 AS active:false verdict count may decline
```

### 36.1. Giả thuyết kiểm tra theo thứ tự

1. Credential version mới có được **đăng ký/active ở AS** trước canary không?
2. RS có thực sự nạp v43 hay vẫn dùng v42 trong memory?
3. `client_id` và `client_secret` có đúng **cùng registration** không?
4. Secret manager secret payload có thêm newline/whitespace do file formatting không?
5. Client auth method ở AS và RS có cùng loại (Basic vs mTLS vs private_key_jwt) không?
6. AS endpoint/region có cùng credential registry hoặc replication state không?
7. RS HTTP client có làm mất Basic header qua redirect/proxy không?
8. Có secret value bị double-base64 encode/escape sai không?
9. AS đã disable old credential quá sớm trước rolling rollout không?
10. Nhiều beans/introspectors có đang dùng secret khác nhau theo security chain không?

### 36.2. Hành động

- Dừng rollout theo change policy nếu chưa giải quyết.
- Kiểm tra **version alias** từ secret manager và AS registry, không in raw value.
- Nếu v42 chưa compromise và AS cho phép overlap, có thể rollback có kiểm soát.
- Nếu v42 bị compromise, **không re-enable**; xử lý incident/new credential.
- Test `active:true` cho known test AT bằng caller v43 sau khi sửa, không chỉ `active:false`.
- Không tắt introspection/permitAll hoặc map AS HTTP 401 thành “user token expired”.

### 36.3. Phân biệt AS HTTP 401 và API HTTP 401

RS có thể trả API 401 do AuthenticationEntryPoint khi AS caller 401 xảy ra; một số hệ mapping thành 503. **Phải kiểm tra filter/exception translation của chính ứng dụng**, không suy từ outward status. Nếu AS caller lỗi, logs/metrics cần reason `AS_CALLER_AUTH_FAILED`, không `TOKEN_EXPIRED`.

## 37. Sự cố: secret manager version đúng nhưng RS vẫn dùng bản cũ

### 37.1. Triệu chứng

```text
Secret manager current = v43
Kubernetes Secret object = v43
Some RS pods still send AS caller credential v42
AS v42 revoked => HTTP 401 for only some pods
```

### 37.2. Các nguyên nhân thường gặp

- Container dùng environment variable chỉ đọc lúc startup.
- Spring Boot bean/HTTP client capture secret một lần.
- CSI mounted file có update nhưng app không reload.
- `subPath` hoặc provider sync semantics ngăn update.
- Một vùng chưa rollout/DR Pod vẫn chạy image cũ.
- Connection pool/auth interceptor giữ stale credential.
- Cache management/status chỉ báo manager `current` chứ không báo **loaded version**.

### 37.3. Cách xác minh an toàn

Gắn **credential version alias nonsecret** trong deployment metadata và process health details **nội bộ, đã xác thực**, không raw secret. Canary gọi AS với test AT. So số pods còn old alias với audit AS caller auth failure theo region.

### 37.4. Cách sửa

Restart/reload client bằng phương thức đã kiểm thử, giữ capacity và readiness. Nếu cần hot reload, implement atomic immutable credential snapshot và connection/client state rebuild. Không đọc secret mới ở mỗi request không giới hạn nếu secret manager QPS/latency không chịu được.

## 38. Sự cố: lộ opaque token trong log nhưng không lộ client secret

```text
RS/gateway log contains:
  Authorization: Bearer AT_COMPROMISED

AS introspection client secret remains protected.
```

**Rủi ro chính:** AT là bearer credential, attacker có thể replay AT nếu nó còn active và không sender-bound (hoặc nếu đồng thời có key). Không cần biết RS introspection secret để gọi API như client.

### 38.1. Phản ứng

1. Ngăn log tiếp tục capture Authorization header.
2. Xác định token/grant bị ảnh hưởng qua audit có quyền hạn.
3. Revoke AT/grant theo AS policy, kiểm tra RS cache freshness.
4. Nếu cần, rotate RT/session theo compromise scope.
5. Kiểm tra unauthorized API access trong exposure window.
6. Đảm bảo xóa/masking copies trong log platform theo policy mà không làm mất evidence cần giữ.

### 38.2. Vì sao không rotate RS secret để thay AT revocation?

RS secret chỉ xác thực **RS khi hỏi AS**. Kẻ giữ AT vẫn có thể gọi RS; thay RS secret không khiến AS đánh `AT_COMPROMISED` inactive. Phải revoke chính token/grant/credentials liên quan.

## 39. Sự cố: attacker có cả client secret và token-store DB read

Đây là **compound compromise**: attacker có thể mạo danh một RS caller và xem token metadata, trong khi DB read có thể lộ grant/subject/state. Blast radius phụ thuộc:

- DB lưu raw AT/RT hay digest có khóa riêng?
- AS caller được quyền introspect mọi token hay giới hạn audiences?
- Có rate limit, audit và token existence privacy không?
- DB reader có access HMAC/pepper key không?
- Secret manager/KMS roles có tách với DB roles không?

### 39.1. Hướng xử lý

1. Revoke exposed RS caller credential.
2. Restrict compromised DB principal/network, preserve logs.
3. Đánh giá có raw AT/RT/key material bị trích xuất không.
4. Nếu token material bị lộ, revoke affected tokens/grants theo incident plan.
5. Nếu HMAC/pepper key lộ, đánh giá rotation lookup và token lifetime/migration.
6. Kiểm tra AS audit for enumeration/introspection abuse.
7. Sau recovery, tăng phân tách DB/key/RS caller privileges.

Không tự khẳng định “DB chỉ lưu digest nên chắc chắn không có token theft”; cần xem entropy, key access, related backups và live process compromise.

## 40. Metrics/SLO cho secret management

Metrics đề xuất nên có **low-cardinality labels** như `service`, `environment`, `credential_type`, `version_state` và `error_class`, không raw secret hoặc token/user/tenant identifiers.

| Metric đề xuất | Type | Ý nghĩa |
|---|---|---|
| `oauth_secret_rotations_total` | Counter | Số rotation operations completed/failed |
| `oauth_secret_rotation_duration_seconds` | Histogram | Thời gian chuẩn bị → retire old credential |
| `oauth_secret_age_seconds` | Gauge | Tuổi current secret version theo metadata |
| `oauth_secret_version_replicas` | Gauge | Số replicas đã nạp approved version |
| `oauth_as_caller_auth_errors_total` | Counter | AS HTTP 401/403 do caller auth/policy |
| `oauth_introspection_dependency_errors_total` | Counter | 429/5xx/TLS/timeout riêng |
| `oauth_introspection_verdicts_total` | Counter | AS HTTP 200 boolean active/inactive |
| `oauth_secret_manager_fetch_errors_total` | Counter | Secret manager IAM/network/decode failures |
| `oauth_credential_retirement_lag_seconds` | Histogram | Thời gian all-consumers-ready → old credential revoked |
| `oauth_unauthorized_secret_reads_total` | Counter/audit aggregate | Attempt bị deny nếu provider cung cấp, với quyền phù hợp |

**Đây là tên đề xuất**, không phải framework metrics tự có. Đặc biệt `oauth_as_caller_auth_errors_total` **không đồng nghĩa token inactive**. Đừng gắn client_secret, raw AT, JWT assertion, key fingerprint hoặc arbitrary secret path lên Prometheus labels.

### 40.1. SLO/invariants minh họa

```text
Rotation:
  All approved RS replicas load v43 before v42 retirement
  Old caller credential rejected after documented cutoff

Availability:
  AS introspection availability follows defined SLO
  No fail-open on AS caller auth failure

Confidentiality:
  Zero raw bearer/client secrets in logs, traces, metrics or build artifacts

Incident response:
  Containment and revocation time tracked per credential risk tier
```

Không có một SLO phổ quát “rotate mọi secret trong 60 giây”. Với planned rotation và emergency revocation, **mục tiêu và tính khả thi khác nhau**. Chọn ngưỡng dựa threat model, provider capabilities, AS/RS topology và quyền điều phối.

### 40.2. Tín hiệu cảnh báo đáng tin

- Secret version quá tuổi policy mà chưa có lịch/owner rotation.
- Số RS replicas nạp v43 không tăng trong rollout.
- AS HTTP 401/403 spike trùng thời điểm rotation.
- Old credential còn được AS chấp nhận **sau** retirement deadline.
- Secret manager denied-read spike hoặc unusual access từ identity lạ.
- Không còn valid introspection verdicts nhưng lỗi AS tăng.
- CI/observability sentinel lộ credential string.
- Rotation automation chạy đồng thời/trùng operation IDs bất thường.

**Không alert mọi `active:false` như “secret leak”**: đó thường là token inactive theo policy, không phải caller secret hỏng.

## 41. Kiểm thử secret rotation ở ba lớp

Không nên dựa vào duy nhất “secret manager current version=v43”. Cần kiểm tra **provisioning, runtime credential và AS verifying endpoint**:

| Lớp | Test | Bằng chứng |
|---|---|---|
| **Secret manager/IAM** | v43 tồn tại, workload Orders đọc được, Payments/staging không | Quyền phân phối đúng |
| **RS runtime** | Orders pod thực sự nạp v43, request mới dùng version v43 | Ứng dụng không giữ secret v42 |
| **AS credential verifier** | v43 auth succeeds, v42 fails after cutoff | Thu hồi ở hệ đích thật |
| **OAuth data plane** | Valid AT được introspect, inactive AT bị reject; scope/audience giữ nguyên | Rotation không phá bảo mật API |
| **Telemetry** | AS HTTP 401/errors tách khỏi AT inactive | Phân loại sự cố đúng |

### 41.1. Bài test unit: version state machine

Khi rotation automation có state machine, kiểm tra:

```text
Given:
  current version v42
  AS supports approved overlap
  desired v43

When:
  new credential v43 provisioned and canary passes

Then:
  state => ROLLOUT
  old v42 remains allowed only until all consumers have migrated

When:
  all consumers report v43 and AS test passes

Then:
  retire v42 at AS
  state => COMPLETED only after old v42 is rejected
```

Test lỗi:

```text
v43 creation fails         => no new rollout
AS v43 canary HTTP 401     => pause/recover, no fail-open
Secret manager v43 read fails => pod not ready as designed
1 region still uses v42    => do not claim completed
Old v42 still accepted     => retirement verification fails
AS does not support overlap => use alternative plan, not pretend active v42/v43
Credential compromised     => emergency revoke path, not blind rollback
```

**Cần assert state và side effects**, không chỉ exception type hoặc log message. Mọi transition nên có operation ID để test retry idempotency.

### 41.2. Test concurrent rotation

Hai automation invocations cùng đòi rotate `orders-rs`:

```text
rotate request A with operation_id=rot-2030-04
rotate request B with operation_id=rot-2030-04

Expected:
  exactly one generated version and one approved transition
  no double retire / no accidental re-enable old credential
  idempotent replay returns existing operation state
```

Nếu operation IDs khác nhưng cùng secret đang rotate, lock/compare-and-swap/version precondition phải ngăn hai rotations conflict. Nếu không có cơ chế đó, automation dễ vô tình disable credential mà pods mới đang dùng.

## 42. HTTP integration tests cho introspection secret rotation

**Nguyên tắc:** dùng test RS và test AS endpoint/stub có **request authentication behavior** giống contract production; không dùng fake `@WithMockUser` hoặc `MockMvc.with(opaqueToken())` để “test client secret” vì chúng bypass HTTP introspection.

### 42.1. Dữ liệu giả chuẩn

```text
AS endpoint: https://auth.example.test/oauth2/introspect
RS client ID: orders-rs-test
RS credential v42: TEST_ONLY_OLD_SECRET
RS credential v43: TEST_ONLY_NEW_SECRET
Opaque AT: AT_TEST_ONLY_ACTIVE
Expired AT: AT_TEST_ONLY_INACTIVE
```

Đây là **tên fixture**, không dùng trên production và không commit actual AS secret. Trên CI có thể dùng AS stub hoặc isolated test AS đăng ký test credentials riêng.

### 42.2. Ma trận AS auth

| Credential | AS state | Request | Kỳ vọng |
|---|---|---|---|
| v42 | Trước rotation | Active test AT | AS caller auth pass, AT active theo fixture |
| v43 | Chưa được đăng ký | Active test AT | AS caller auth reject (không suy AT expired) |
| v43 | Trong overlap | Active test AT | AS caller auth pass |
| v42 | Trong overlap | Active test AT | Pass **chỉ nếu AS hỗ trợ overlap** |
| v43 | Sau rollout | Inactive test AT | Caller auth pass, `active:false` |
| v42 | Sau retirement | Active test AT | Caller auth **reject** |
| v43 | Sau retirement | Active test AT | Caller auth pass |
| Wrong ID + v43 | Mọi lúc | Active test AT | Caller auth reject |
| Missing client auth | Mọi lúc | Active test AT | AS policy reject |

### 42.3. HTTP-level test assertions

1. RS dùng **HTTPS** (trừ isolated HTTP localhost test stub).
2. POST đúng trusted `/introspect`, `Content-Type: application/x-www-form-urlencoded`.
3. RS caller auth method đúng (Basic/mTLS/private_key_jwt theo AS registration).
4. Test old/new version không được in secret trong assertion failures.
5. `active:true` cho token hợp lệ không tự vượt audience/scope checks ở RS.
6. `active:false` không tạo principal ngay cả khi caller secret mới đúng.
7. AS HTTP 401 từ wrong caller **không tăng `token_inactive`**.
8. AS HTTP 429/5xx/timeout **không tạo fallback principal**.
9. Confirm protected controller không chạy nếu introspection không thể xác minh.
10. Verify outbound retries có budget, không gửi lặp vô hạn cùng client secret.

### 42.4. Mock AS không thay bằng chứng AS provider hỗ trợ overlap

MockWebServer/WireMock có thể được cấu hình trả 200 với v42/v43, nhưng **đó là behavior của stub**. AS conformance test trong môi trường provider/test deployment mới chứng minh actual AS support dual credentials. Đừng release zero-downtime plan chỉ vì một fake stub trả success cho cả hai.

## 43. Unit test HMAC lookup key rotation

Với HMAC digest của mục 24:

```java
package com.example.authorization.store;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class TokenLookupDigestTest {

    @Test
    void sameTokenWithDifferentKeysGetsDifferentDigests() {
        // Keys here are public test fixtures, never production key material.
        byte[] k7Bytes = "TEST_ONLY_KEY_V7_32_BYTES_LONG_AAA"
            .getBytes(StandardCharsets.UTF_8);
        byte[] k8Bytes = "TEST_ONLY_KEY_V8_32_BYTES_LONG_BBB"
            .getBytes(StandardCharsets.UTF_8);

        var key7 = new SecretKeySpec(k7Bytes, "HmacSHA256");
        var key8 = new SecretKeySpec(k8Bytes, "HmacSHA256");

        byte[] d7 = TokenLookupDigest.derive(
            "AT_TEST_ONLY_TOKEN", key7);
        byte[] d8 = TokenLookupDigest.derive(
            "AT_TEST_ONLY_TOKEN", key8);

        assertFalse(Arrays.equals(d7, d8));
        assertArrayEquals(d7, TokenLookupDigest.derive(
            "AT_TEST_ONLY_TOKEN", key7));
        assertEquals(32, d7.length);
    }
}
```

Đoạn test này chỉ chứng minh HMAC deterministic theo key và token, **không** chứng minh token store migration/DB indexes hoạt động. Cần integration test:

```text
AS issues AT1 under K7
AS starts issuing new ATs under K8
AS can still introspect AT1 using bounded K7 lookup
AT1 expires/revoked
AS stops requiring K7
K7 retired
AS rejects AT1; newly issued AT2 under K8 remains valid
```

**Điểm kiểm tra an ninh:** Nếu K7 compromise, không để policy “đợi AT hết hạn” kéo dài việc sử dụng key bị lộ khi threat model yêu cầu emergency revoke.

### 43.1. Không expose HMAC key ring qua AS introspection API

AS client không cần biết `lookup_key_version`, HMAC key aliases hoặc lookup internals. API trả `active` và metadata được cho phép. Test HTTP response không lộ key version/secret store keys để giảm enumeration/correlation.

## 44. Kubernetes/IAM tests: từ permissions đến rollout

Một test môi trường staging có thể xác nhận:

```text
Given workload identity orders-rs-staging:
  read staging/orders-rs-introspection   -> allowed
  read staging/payments-rs-introspection -> denied
  read prod/orders-rs-introspection      -> denied
  list-all-secrets                       -> denied
  write/disable current secret          -> denied
```

Test secret update:

```text
1. Manager current version changes to v43.
2. Kubernetes delivery method reports new data.
3. Orders RS pod is restarted or reloads according to implementation.
4. RS in-memory/current loaded version alias becomes v43.
5. RS canary authenticates AS with v43.
6. Old v42 revoked only when planned cutover requirements met.
7. Recreate pod in a second availability zone: it must load v43.
```

**Không xác minh loaded version bằng cách in secret**. So trusted alias/deployment metadata và AS canary. Với CSI/files, test behavior trên phiên bản driver/provider thực tế, vì volume refresh không đồng nghĩa bean hot reload.

### 44.1. Test backup/failover

- Restore AS credential registry từ snapshot cũ, rồi reconcile retirement ledger; v42 vẫn reject.
- Failover secret manager region, Orders vẫn chỉ đọc đúng scoped secret.
- Restart all RS pods khi manager unavailable; không tự fallback vào dev credentials.
- Restore token store với expired AT records; AS vẫn trả inactive do `exp` và grant policy.
- KMS unavailable; fail closed hoặc degrade đúng provider policy, không log raw ciphertext/keys.

## 45. Chaos/fault test: AS và secret manager cùng gặp sự cố

Vì opaque token authentication thường phụ thuộc AS, khả năng chịu lỗi phải được test mà **không nới quyền**.

| Fault | Kỳ vọng an toàn |
|---|---|
| Manager mất kết nối trước Pod startup | Không có credential thì Pod không giả vờ ready |
| Manager mất kết nối khi Pod đang dùng credential valid | Hành vi cache/reload theo policy, không lộ secret |
| Manager trả version mới chưa active ở AS | Canary detect 401, rollout pause |
| AS HTTP 401 do old client secret | Fail closed; phân loại caller auth error |
| AS HTTP 403 do quyền caller sai | Fail closed; không nới introspection permission |
| AS HTTP 429 do rate-limit | Bounded retry/backoff, không “cache active” vô hạn |
| AS HTTP 503/timeout | Không tạo principal không verified |
| TLS cert lỗi | Không tắt certificate/hostname verification |
| Secret file chỉ đọc nửa chừng | Atomic file/reload protocol; không dùng partial credentials |
| Rotation automation bị kill giữa rollout | Recovery theo state machine, không tự retire old |
| Secret manager old version disabled sớm | Báo lỗi, recovery nếu safe; không fail-open |
| Hai pods nạp hai versions | Allowed chỉ trong planned overlap; monitor mismatch |
| KMS key version cũ bị xóa khi ciphertext còn dùng | Recovery fail được phát hiện; có migration plan |
| HMAC K7 bị revoke khi AT1 chưa expired | Token lookup failure có kiểm soát/incident policy |
| DPoP key đổi nhưng client tiếp tục AT bound với old key | Reject, client reissue AT |
| mTLS cert mới nhưng AS chưa trust | Fail closed, retry/rollback theo policy |
| Hệ telemetry exporter unreachable | Authentication vẫn quyết định đúng, metric capture có giới hạn |

### 45.1. Không “test chaos” bằng secret production thật trên môi trường không tin cậy

Cho test dùng isolated AS, synthetic tokens/certs và non-prod secret manager namespace có policy tương đương. Trên production nếu thực hiện game day, cần change approval, giới hạn blast radius và rollback plan. Không gọi API endpoint với bearer token được copy từ user thật để xác minh rotation.

### 45.2. Kỳ vọng HTTP outward không tự đồng nhất AS error

RS API có thể map AS credential/availability error thành 401/503 tùy SecurityFilterChain/custom error handler. **Phải test HTTP behavior thật của ứng dụng**; nhưng bất kể outward status là gì, **không được tạo authenticated principal hoặc thực thi protected action** khi không có verified status còn hợp lệ.

## 46. Vận hành nhiều tenant, nhiều RS và nhiều region

Một hệ có:

```text
AS: primary-oauth
  orders-rs       -> credential/orders-rs-prod
  payments-rs     -> credential/payments-rs-prod
  inventory-rs    -> credential/inventory-rs-prod

Regions:
  ap-southeast
  eu-west

Tenants:
  tenant-blue, tenant-red, ...
```

Không nên dùng credential `oauth-super-reader` chung cho tất cả RS và tenants. Caller identity ở AS nên ràng buộc quyền introspect cho tài nguyên/registration cần thiết, cùng policy audience/tenant theo provider.

### 46.1. Điều chỉnh rotation theo phạm vi

| Scope | Việc phải phối hợp |
|---|---|
| Một RS / một region | Canary region, traffic shift, AS endpoint của region |
| Một RS / nhiều region | Tất cả replicas và DR failover registrations |
| Một client grant / nhiều RS | Đánh giá tác động tokens/audience và caller policies |
| Một tenant connector | Tenant authorization, secret isolation và privacy |
| AS master credential / KMS | Nhiều services, encrypted data, dual control, DR recovery |

**Rotation không đồng nghĩa thay cả tenant keys**. Nếu secret chỉ thuộc Orders caller, Payments không cần reload credential trừ khi incident chứng minh có chia sẻ hoặc phụ thuộc. Giới hạn blast radius để giảm lỗi vận hành.

### 46.2. Tenant ID do client gửi không phải secret authority

Nếu request có `X-Tenant-ID: tenant-blue`, không dùng giá trị này để tự chọn secret manager path `secret/prod/tenant-blue/*` **trước khi xác thực và authorize**. Attacker có thể thử tenant khác để lấy secret hoặc làm RS thành confused deputy.

Một tenant-specific secret lookup an toàn cần:

1. Caller identity được xác minh.
2. Grant/authorization policy cho tenant đã được kiểm tra.
3. Secret path được chọn từ **trusted server-side mapping**, không từ header thô.
4. IAM/KMS policy enforce tenant/resource isolation.
5. Logs không in arbitrary tenant-specific secret names/values.

### 46.3. Tránh “region split-brain” trong rotation

Một AS region đã chấp nhận `v43`, AS region khác chưa sync registration:

```text
RS AP -> AS AP -> v43 accepted
RS EU -> AS EU -> v43 HTTP 401
```

Kiểm tra:

- AS credential registry replication/update propagation.
- Region-specific IAM/secret manager version distribution.
- AS caller authorization mapping từng region.
- RS loaded version và HTTP client restart.
- Fallback/DR routing có dùng đúng trusted issuer endpoint không.

**Không chuyển raw AT sang AS region lạ chỉ vì một endpoint đang 401**, nếu client/issuer/audience policy không cho. Routing phải do trusted config và architecture quyết định.

## 47. Ma trận kiểm thử Quản lý secret

Ma trận này chỉ rõ **điều kiện, rủi ro và kết quả mong đợi**, bao phủ vòng đời từ cấp quyền đến ứng phó khi lộ.

| Test | Điều kiện | Kỳ vọng |
|---|---|---|
| RS caller secret ban đầu | AS v42 active, RS dùng v42 | Introspection hoạt động đúng |
| Wrong RS `client_id` | Secret đúng nhưng ID sai | AS từ chối caller |
| Wrong RS `client_secret` | ID đúng, secret sai | AS từ chối caller |
| Missing AS caller credentials | POST introspection không auth | AS policy từ chối |
| Wrong AS endpoint | Host không nằm allowlist | RS không gửi AT/secret |
| Invalid TLS cert | AS cert chain/hostname sai | RS fail closed |
| AS HTTP 200 active:false | Caller được xử lý, AT inactive | RS từ chối AT, không báo caller 401 |
| AS HTTP 401 | Caller secret sai | Dependency/caller error riêng |
| AS HTTP 403 | Caller không đủ quyền | Không tăng token inactive do auth failure |
| AS HTTP 429 | Rate limit | Bounded retry, không fail-open |
| AS HTTP 503 | Dependency down | Không tạo principal |
| AS timeout | Không có token verdict | Không tạo principal |
| AS `active:true` sai audience | AT dùng sai API | RS từ chối audience |
| AS `active:true` thiếu scope | AT đúng audience nhưng thiếu quyền | RS 403 theo policy |
| Staging identity đọc prod secret | IAM misconfig | Deny |
| Orders workload đọc Payments secret | Cross-service privilege | Deny |
| Runtime workload cố update secret | IAM write privilege | Deny |
| CI PR untrusted đọc prod secrets | Pipeline trust policy | Deny |
| Operator không có MFA/approval | Admin secret update | Deny |
| Secret manager current v43 | RS chưa reload | Test phát hiện v42 vẫn loaded |
| Environment secret update | Pod không restart | Không giả định tự nạp mới |
| CSI file updated | Bean/HTTP client chưa refresh | Test phát hiện stale client state |
| AS supports dual-active v42/v43 | Planned overlap | Both pass only during approved window |
| AS supports only one secret | Planned rotation | Alternative cutover, không giả lập overlap |
| Canary v43 AS caller 401 | Credential mismatch | Pause rollout |
| Canary v43 AS returns active:false for known active AT | Wrong permissions/policy | Không coi canary success |
| v43 all consumers ready | Planned retirement | Revoke v42 tại AS |
| Old v42 still accepted after cutoff | Retirement incomplete | Test FAIL, alert |
| New v43 rejected after retirement | Bad rollout | Test FAIL, recovery |
| Compromised v42 | Emergency incident | Không re-enable/rollback v42 |
| Rotation retried same operation ID | Automation retry | Idempotent, không tạo nhiều versions |
| Two competing rotation jobs | Concurrent operations | Lock/compare-and-swap prevents race |
| AS 401 after secret rotation | Caller error | Không gán user AT expired |
| Wrong secret version + cache positive hit | RS cache | Test canary phải ép fresh introspection |
| Fresh active AT from AS | New caller secret | Scope/aud/tenant still enforced |
| AT leaked in gateway logs | Bearer stolen | Revoke AT/grant, không chỉ đổi RS secret |
| RT leaked | Refresh credential stolen | Revoke RT/family/session theo policy |
| DPoP private key leaked | Sender key stolen | Rotate key và reissue/revoke bound ATs |
| mTLS cert renewed | Cert fingerprint changed | Old certificate-bound AT not silently accepted |
| private_key_jwt key rotation | AS JWKS contains old/new | Verify trusted keys/algorithm and stop old trust |
| JWT signing key rotation | AS also issues JWT | Doesn't automatically revoke opaque AT |
| DB token store raw AT present | DB reader compromised | Test flags bearer replay exposure |
| DB token store HMAC digest | DB read only | No raw bearer from index; protect HMAC key |
| HMAC K7 → K8 | Old AT still within lifetime | Versioned lookup works during approved overlap |
| HMAC K7 deleted too early | Old AT lookup broken | Test alerts/unplanned auth failures |
| HMAC K7 compromised | Key security incident | Revoke/migrate per incident plan |
| Redis cache token key | Raw AT as key | Test FAIL |
| Cache positive TTL beyond `exp` | Stale active AT | Reject/fix cache |
| DB password updated | Pool still has old sessions | Reconcile sessions/new connections |
| KMS key old version required | Encrypted records remain | Rewrap before destroy |
| AS registry restored before revocation | DR stale snapshot | Old v42 remains disabled after reconciliation |
| DR pod starts with v42 | Failover | Must load approved v43 or fail closed |
| Secret manager down at startup | No cached current secret | Not ready/fail closed |
| Secret manager down after startup | Existing scoped credential valid | Follow bounded cache/lease policy |
| Secret manager serves partial file | Non-atomic write | Reject partial/inconsistent credential |
| Debug HTTP wire logs enabled | Basic header/body present | Redaction tests FAIL if raw secret logged |
| Actuator env/configprops exposed | Secret config | Access control/sanitization tests |
| Heap dump generated | Credential in RAM | Access/retention/encryption controls |
| CI build artifact contains secret | Pipeline leak | Scan FAIL, incident review |
| Terraform state contains secrets | IaC backend | Encrypted/restricted storage + controls |
| Container image layer includes secret | Build stage leak | Scan FAIL; rebuild/rotate |
| Prometheus labels contain secret | Telemetry leak/cardinality | Test FAIL |
| Traces contain AT or Basic header | Telemetry leak | Test FAIL |
| Fake token sentinel | E2E logging test | Sentinel absent from logs, metrics, traces |
| Same secret used in multiple RS | Blast radius | Inventory flags shared credential |
| Tenant chosen from raw header | Secret manager lookup | Reject unauthorized/confused deputy |
| AS region A trusts v43, B trusts only v42 | Replication lag | Canary catches split-brain |
| Secret stored as base64 in Git | Misunderstanding encryption | Test/security review FAIL |
| Private key in frontend app | Untrusted client storage | Security review FAIL |
| Long-lived secret without owner/rotation | Inventory gap | Policy alert |
| Successful rotation but old value not revoked | False completion | Rotation state not COMPLETED |

### 47.1. Nhóm test bắt buộc nên xuất hiện trong pipeline

**A — IAM/Storage:** Workload chỉ đọc đúng secret, không list/update secrets khác; prod/staging tách biệt.

**B — Runtime:** Manager version mới được nạp thật vào HTTP client, canary có authentic introspection request.

**C — Rotation:** New succeeds, old fails sau cutoff; nếu dual-secret support không có, pipeline không giả định.

**D — Security semantics:** AS 401 khác `active:false`; token expired/revoked không được cấp principal; scope/audience/tenant guards không bị bỏ.

**E — Failure/Privacy:** AS/manager/KMS outage fail closed; telemetry, backups, images, logs không lộ raw credentials.

## 48. Những hiểu lầm thường gặp về secret operations

**“Opaque token không cần được bảo mật vì không ai đọc được claims.”** Sai. Opaque bearer token vẫn có thể bị replay.

**“`client_id` là bí mật.”** Không mặc định; `client_secret` hoặc private key mới là credential dùng để authenticate.

**“RS introspection secret và access token của user là cùng một thứ.”** Sai. Chúng xác thực các chủ thể/luồng khác nhau.

**“Đổi RS client secret là các AT bị lộ tự hết hạn.”** Sai. Cần revoke AT/grant riêng.

**“Revoke một AT là đã rotate client secret của OAuth client.”** Sai. Khác cấp và khác verifier.

**“Mọi AS có thể giữ hai `client_secret` cùng lúc.”** Không. Phải kiểm tra provider capability.

**“Zero-downtime rotation luôn thực hiện bằng rolling restart.”** Không nếu AS chỉ cho một active credential và pods đang dùng hai versions.

**“Secret manager current=v43 nghĩa RS pod dùng v43.”** Không. Env var/bean/HTTP client có thể giữ v42.

**“Update Kubernetes Secret tự cập nhật environment variables của Pod.”** Không. Env của process đang chạy thường không đổi.

**“Mount file secret qua CSI là ứng dụng tự nạp khóa mới.”** Không. App/client phải có reload hoặc restart.

**“Kubernetes Secret base64 là encryption.”** Không. Đó là encoding, phải có RBAC/encryption-at-rest và bảo vệ backup.

**“Một secret random dài có thể cấp superuser quyền mà vẫn an toàn.”** Không. Entropy không thay least privilege.

**“Mọi token/keys có cùng rotation period.”** Không. AT, RT, client secret, DPoP key, mTLS cert, HMAC key và KMS key có vòng đời khác.

**“Mất DPoP key có thể tiếp tục dùng AT bằng một key khác.”** Không nếu AT bind với key cũ; cần token mới theo flow.

**“mTLS cert mới có thể tự dùng mọi cert-bound AT cũ.”** Không khi thumbprint binding không khớp.

**“AS ký JWT nên RS introspection client secret cũng là JWT signing key.”** Không. Separate key/credential roles.

**“Một opaque token không cần bất kỳ key nào để AS quản lý.”** Không bắt buộc có signing key, nhưng AS vẫn có thể dùng HMAC/encryption/KMS/DB credentials.

**“HMAC digest cũ có thể rehash sang HMAC key mới mà không cần raw token.”** Không thông thường; phải có migration/dual-lookup/expiry design.

**“Có HMAC token digest trong DB nghĩa DB compromise vô hại.”** Không. Metadata/grants vẫn nhạy cảm, và attacker có thể có key/other access.

**“Hash token là đủ, không cần TTL/revocation status.”** Không. Cần check `exp`/state/grant và caller policy.

**“KMS có nghĩa client secret không bao giờ ở application memory.”** Không nếu protocol yêu cầu app trình shared secret.

**“HSM ký assertion là đã kiểm tra client audience và grant.”** Không. AS vẫn xác minh protocol claims/client policy.

**“Private key được encrypt at rest nên có thể mount nó cho mọi Pods.”** Không. Runtime access vẫn phải giới hạn.

**“Một `.env` bị xóa khỏi Git commit cuối là an toàn.”** Không. Secret có thể trong history, forks, CI cache và logs.

**“Secret scanning không báo gì nghĩa mọi secret đều an toàn.”** Không. Random opaque strings/derived secret formats có thể không match scanner.

**“Có thể test bằng cách echo secret ra CI output.”** Không. Dùng alias, canary và test credentials.

**“AS HTTP 401 nghĩa AT của user expired.”** Không mặc định. Thường RS caller credential sai.

**“AS HTTP 200 `active:false` chứng minh toàn bộ secret rotation thành công.”** Không. Cần known active AT và AS caller permission tests.

**“AS HTTP 429/503 nên cho request qua cache vô hạn để giữ UX.”** Không. Fail-open có thể chấp nhận token revoked/expired.

**“Nếu AS mất kết nối, dùng default test client secret tạm.”** Không. Dev/test credential không được tồn tại trong prod fallback.

**“Đã revoke ở secret manager thì credential cũ không còn được AS chấp nhận.”** Không nhất thiết. Phải revoke tại verifier.

**“Rollback luôn có thể bật lại secret cũ.”** Không nếu secret bị compromise hoặc AS không hỗ trợ rollback.

**“Rotation xong chỉ cần kiểm tra primary region.”** Không. DR, batch jobs và secondary regions có thể giữ v42.

**“Restoring DB backup không thể hồi sinh secret.”** Có thể nếu AS registry state cũ được phục hồi không reconcile revocation.

**“Đổi DB password tự đóng mọi existing connections.”** Không đảm bảo; provider/pool behavior khác nhau.

**“Client-side `X-Tenant-ID` đáng tin để chọn tenant-specific secret.”** Không. Phải authorize server-side mapping.

**“Client-side `X-Issuer` đáng tin để chọn AS URL cho opaque AT.”** Không. Có thể thành SSRF/credential exfiltration.

**“Có TLS nên log Basic header an toàn.”** Không. TLS không bảo vệ dữ liệu sau khi đã log ra nơi khác.

**“Log hash token/secret thay plaintext luôn không rủi ro.”** Không. Hash có thể cho phép correlation, tăng cardinality hoặc mở đường brute force nếu secret yếu.

**“Không có `client_secret` là không có secrets vì dùng mTLS.”** Không. mTLS private key/workload credential vẫn nhạy cảm.

**“Metric inactive thấp nghĩa secret manager an toàn.”** Không. Secret manager exposure và AT inactivity là hai vấn đề khác.

**“Chỉ rotate là đủ, không cần audit và kiểm thử.”** Không. Không biết secret cũ đã thực sự mất quyền hay chưa.

## 49. Checklist production: quản lý secret cho opaque-token platform

### 49.1. Phân loại và sở hữu

1. Có inventory phân biệt **AT, RT, AS/RS client secret, private keys, HMAC lookup key, DB/KMS credentials**.
2. Gắn owner, consumers, producer/verifier, environment, scope, retention và playbook cho từng secret.
3. Không reuse cùng secret giữa Orders, Payments, Inventory nếu có thể tách.
4. Không đưa confidential client secret vào SPA/browser/mobile app.
5. Biết rõ RS nào được quyền introspect token cho audience/resource nào.
6. Mọi credential có version metadata và được phép revoke tại verifier.
7. Có bản đồ trust boundaries và đường di chuyển raw AT/RT/client credentials.
8. Phân biệt secret đang active, retired, compromised và blocked/disabled.

### 49.2. Lưu trữ và quyền truy cập

9. Secret nằm trong approved secret manager/keystore, không hardcode.
10. Kubernetes Secret có encryption-at-rest/etcd backup/RBAC phù hợp; **base64 không được coi là encryption**.
11. Workload identity chỉ đọc đúng secret path/scope; không list-all/write/delete.
12. Staging/build jobs không đọc prod secrets nếu không có nhu cầu được phê duyệt.
13. Secret manager write/rotate/revoke có audit và approvals theo risk tier.
14. KMS/HSM policies tách biệt AS signing/lookup, encryption và RS access.
15. Key material private có permissions, non-exportable path khi provider hỗ trợ.
16. Không dùng static privileged bootstrap token nếu có workload identity federation khả thi.
17. Secret manager/AS access qua TLS có xác minh endpoint/certificate.
18. Introspection AS URLs từ trusted config/allowlist, không từ untrusted headers.
19. Tenant-specific secrets lấy từ server-side authorized mappings, không từ `X-Tenant-ID` thô.
20. Quản lý backups, restore authorization và encryption keys tách biệt runtime.

### 49.3. Delivery và ứng dụng

21. Phân biệt env var injection, file volume và dynamic API secret retrieval.
22. Đã xác minh môi trường runtime **thực sự nạp** version nào.
23. Không kỳ vọng env var tự đổi khi Kubernetes Secret update.
24. Nếu volume refresh, ứng dụng có hot reload/restart path được test.
25. Client auth version và HTTP/TLS contexts được thay nguyên vẹn.
26. Không giữ raw secrets trong startup messages, exceptions hoặc config `toString()`.
27. Actuator `env`/`configprops` và debug endpoints được bảo vệ/sanitized.
28. Readiness/health không in secret, hash, RT hoặc Basic header.
29. Không dùng fallback dev secret/`permitAll` khi secret manager hoặc AS lỗi.
30. Không cho untrusted exec/debug/heap dump đọc secrets production.

### 49.4. Rotation và retirement

31. Đã xác minh **AS có hỗ trợ dual-active credentials hay không**.
32. Nếu không, có alternative two-registration/PKI/maintenance plan thực tế.
33. Planned rotation có rollout inventory đủ tất cả pods/regions/DR/jobs.
34. Có version alias, operation ID và rotation state machine idempotent.
35. New credential v43 được provision với cùng hoặc hẹp hơn introspection rights.
36. Canary với **known active test AT** và inactive test AT.
37. Canary phân biệt AS caller HTTP 401 với `active:false`.
38. Rollout giữ enough healthy replicas và theo dõi dependency errors.
39. Không retire old v42 trước khi consumers migrated, trừ incident containment.
40. Old credential được revoke tại **AS verifier**, không chỉ disable ở manager.
41. Sau cutoff, test old rejected và new accepted từ mọi region.
42. Không rollback credential bị suspected compromised.
43. Overlap window được risk-approve và kết thúc đúng hạn.
44. Secret rotations được ghi audit mà không log raw values.
45. Định kỳ kiểm tra secret age và overdue rotations.

### 49.5. OAuth/certificate/key controls

46. AS credential auth method và client registration được test đúng.
47. AT/RT không dùng chung storage/lifecycle với RS introspection secret.
48. RT rotation/reuse detection và AT revocation có policy riêng.
49. DPoP key rotation đi kèm quy trình reissue AT bound với key mới.
50. mTLS cert rotation xét certificate-bound AT thumbprint và client auth.
51. `private_key_jwt` có trusted registered JWKs, issuer/audience/expiry/replay tests.
52. JWT signing key rotation (nếu AS có JWT) tách khỏi HMAC opaque lookup.
53. Token store tránh raw AT/RT plaintext khi kiến trúc cho phép.
54. HMAC lookup key version migration giữ bounded old-key support cho live tokens.
55. KMS wrapping key rotation/rewrap và backup recovery được kiểm thử.
56. DB/Redis credential rotation xử lý connection pools/ACL/TLS và stale sessions.

### 49.6. Resilience và monitoring

57. AS HTTP 401/403/429/5xx/timeout được phân loại riêng với token inactive.
58. Không fail-open khi AS caller authentication thất bại.
59. Positive introspection cache không giữ `active:true` quá token `exp`.
60. Revocation-to-denial SLO phù hợp cache TTL, AS replication/invalidation.
61. Manager outage lúc startup làm workload fail closed/not ready khi không có credential.
62. Manager outage khi runtime đang dùng credential được xử lý theo lease/cache policy.
63. Retry có deadline/backoff/jitter, không nhân đôi AS calls không kiểm soát.
64. Metrics có labels bounded từ trusted aliases, không secret/user/tenant IDs tùy ý.
65. AS 401 spikes sau rollout tạo cảnh báo cho Identity/Platform, không ép user refresh/login.
66. Có synthetic canary kiểm tra loaded credential/new version và old retirement.
67. Test multi-region split-brain/DR restore không hồi sinh revoked secret.

### 49.7. Privacy, auditing và incident response

68. Logs/traces/APM/HTTP wire logs redact cả **Basic header** và **`token=...` body**.
69. CI/CD/Helm/Terraform/image artifacts không chứa raw secret.
70. Secret scanning và code review áp dụng trên Git, build artifacts, deployment manifests.
71. Có sentinel tests chứng minh bearer/client secret không xuất hiện trong telemetry.
72. Không dùng raw token/digest/`sub` làm Prometheus label.
73. Audit access/rotation có actor, version alias, action và timestamp.
74. Break-glass có MFA/approval/time limit và review sau sử dụng.
75. Incident runbook xác định credential type trước khi revoke/rotate.
76. AT bị lộ → xử lý AT/grant/revocation riêng, không chỉ đổi RS secret.
77. RS secret bị lộ → revoke AS caller credential, điều tra AS introspection abuse.
78. RT/private key/HMAC/KMS/DB leak có playbook theo blast radius.
79. Backups/DR được reconcile trạng thái revoke, không re-enable old credentials.
80. Sau incident/rotation, đánh giá root cause và cập nhật tests/policy theo evidence.

## 50. Kết luận

**Quản lý secret trong OAuth 2.0 opaque-token platform** là công việc **vận hành vòng đời credential có khả năng xác minh**, không chỉ tạo một chuỗi ngẫu nhiên rồi đặt vào Vault. Opaque access token và refresh token bản thân là **bearer credentials**, trong khi RS introspection client secret xác thực một **workload caller** với AS. mTLS/private_key_jwt/DPoP private keys, HMAC token lookup keys, DB passwords và KMS keys có vòng đời và hậu quả compromise riêng. Phân loại đúng quyết định **phải revoke token, rotate RS caller, thay key, hay điều tra backend**.

Thiết kế vận hành tốt bắt đầu từ **inventory, least-privilege IAM, trusted workload identity, secret manager/KMS và giới hạn đường lộ qua CI/CD/logs/metrics/runtime**. Việc tạo credential mới không tự hoàn thành rotation: phải xác minh mọi RS đã nạp version mới, AS chấp nhận caller mới, token policy vẫn được thực thi, rồi **thu hồi phiên bản cũ tại chính AS/verifier**. Không có bảo đảm dual-secret/zero-downtime nếu AS không hỗ trợ; vì vậy cần overlap hoặc cutover plan dựa trên capabilities thực, không giả định.

Khi xảy ra sự cố, nguyên tắc bảo mật vẫn là **không fail-open, không sử dụng stale authentication như phương án chữa lỗi và không quay lại credential đã nghi bị lộ**. Test không được chỉ nhìn status `200`, mà phải bao phủ caller auth, `active` verdict, audience/scope/tenant checks, manager reload, key/cert binding, DR restore và revocation freshness. Có như vậy, rotation mới vừa **giảm nguy cơ rò quyền** vừa **giữ hệ thống opaque-token vận hành ổn định và có thể kiểm toán**.

## 51. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): confidential clients, client authentication, `client_secret`, access/refresh token usage và TLS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS caller authorization, `active`, metadata, caching và privacy.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer semantics, `Authorization` header, `invalid_token` và security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation endpoint và grant/token revocation.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523.html): JWT assertions, caller identity và audience/expiry rules.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591.html): client registration metadata và authentication method registration.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html): AS metadata, endpoints và supported auth methods.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS caller authentication, certificate-bound AT và thumbprint matching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP key/proof, sender-constrained AT và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security recommendations, refresh token and credential risk reduction.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret inventory, least privilege, rotation, storage, logging và incident response.
- [OWASP — Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): cryptographic key lifetime, generation, storage, rotation, retirement.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data minimization, redaction và access control cho logs.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, volumes/environment variables, update behavior và bảo mật.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): least-privilege RBAC, encryption at rest, namespace/application isolation.
- [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): encryption configuration cho Kubernetes API resources.
- [Spring Security 6.5 — Servlet OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): introspection endpoint/client settings và custom introspection.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, environment variables, external secret injection và configuration lifecycle.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): security exposure và management endpoint configuration.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle và security strength considerations.
- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator lifecycle, credential security và identity management context.
