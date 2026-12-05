# Xác định tài sản bảo vệ trong thiết kế token security

Thiết kế bảo mật token bắt đầu bằng câu hỏi: **hệ thống đang bảo vệ những gì, ai có thể làm thay đổi hoặc sử dụng chúng, và hậu quả sẽ ra sao nếu từng tài sản bị lộ, sửa, mất hoặc không truy cập được?** Nếu chỉ liệt kê endpoint OAuth hoặc chọn JWT/opaque token trước khi nhận diện tài sản, nhóm thiết kế dễ bỏ sót refresh token, thông tin grant, credential dùng gọi introspection, khóa HMAC, dữ liệu tenant, cache, bản sao trong log và các dependency vận hành.

Trong OAuth 2.0 dùng **opaque access token**, chuỗi token thường không tự mang claims có thể đọc được. Điều đó không làm token trở nên vô hại: một opaque bearer token còn hiệu lực có thể cho phép người giữ nó gọi API. Resource Server (RS) cần hỏi Authorization Server (AS) qua introspection để biết trạng thái và metadata được phép sử dụng. Vì vậy, tài sản cần bảo vệ trải dài qua client, AS, RS, token store, secret manager, mạng, cache, telemetry, backup và quy trình vận hành.

Bài **“Xác định tài sản bảo vệ”** thuộc chương **“Thiết kế token security”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun học cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT và cách RS xác minh hiệu lực qua introspection; đồng thời quản lý scope, audience, expiration, revocation, caching và resilience. Bài này tập trung vào **asset identification**: xác định tài sản, chủ sở hữu, giá trị, thuộc tính bảo mật, vị trí lưu/truyền, lifecycle, phụ thuộc và mức ưu tiên để làm đầu vào cho threat modeling và security architecture.

**Phạm vi ví dụ:** OAuth 2.0 Authorization Server/Resource Server, RFC 6749/6750/7009/7662, resource indicators và sender-constrained tokens; ví dụ triển khai có thể dùng Java 17, Spring Boot 3.x và Spring Security 6.5+. Tên client, token, endpoint, tenant và dữ liệu trong bài là giả lập. Bài không giả định một vendor AS, cloud provider hoặc token format cụ thể.

## 1. Asset là gì trong token security?

**Tài sản (asset)** là dữ liệu, credential, capability, thành phần hệ thống hoặc hoạt động có giá trị đối với tổ chức và cần được bảo vệ. Giá trị có thể đến từ:

- Khả năng truy cập tài nguyên hoặc thực hiện hành động.
- Quyền quyết định ai được phép truy cập.
- Khả năng xác minh danh tính, token và trạng thái grant.
- Bí mật mật mã giúp phát hành, tra cứu, ký, mã hóa hoặc xác thực.
- Tính liên tục của dịch vụ authentication/authorization.
- Dữ liệu cá nhân, dữ liệu tenant và bằng chứng phục vụ điều tra.
- Niềm tin giữa client, AS, RS, gateway và các workload.

Trong thiết kế token security, asset **không chỉ là token**. Ví dụ, opaque access token là credential; refresh token là credential khác có thể cấp access token mới; introspection client secret cho phép RS gọi AS; token database chứa trạng thái và liên kết grant; HMAC lookup key có thể cần để tìm digest của token; AS policy quyết định scope/audience được cấp.

### 1.1. Phân biệt asset, component và control

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Asset** | Điều gì có giá trị và cần bảo vệ? | Refresh token, grant state, HMAC key |
| **Component** | Tài sản được tạo/lưu/xử lý ở đâu? | AS, Redis, database, KMS, RS |
| **Trust boundary** | Ranh giới nào thay đổi mức tin cậy? | Client → gateway, RS → AS |
| **Threat** | Điều gì có thể xảy ra với asset? | Token theft, unauthorized introspection |
| **Vulnerability** | Điều kiện nào khiến threat khả thi? | Log Authorization header, IAM quá rộng |
| **Control** | Giảm khả năng hoặc tác động bằng cách nào? | Redaction, least privilege, short TTL |
| **Evidence** | Làm sao biết control có hoạt động? | Test, audit event, metric, policy review |

Không ghi “Redis là tài sản” rồi dừng lại. Redis là component; **token verdict cache, refresh-token family state, revocation marker và cache encryption key** là các asset hoặc asset instances được Redis lưu giữ. Mỗi loại có giá trị và hậu quả khác nhau.

### 1.2. Asset có thể là dữ liệu hoặc capability

Một secret có thể không chứa dữ liệu người dùng nhưng vẫn là asset rất quan trọng vì nó cấp capability:

- RS client credential cho phép gọi introspection endpoint.
- OAuth client secret cho phép client xác thực tại AS token endpoint.
- Private key dùng cho mTLS hoặc private_key_jwt.
- HMAC key dùng để tra cứu token digest.
- KMS key dùng để giải mã token records hoặc secrets.
- Workload identity có quyền đọc secret hoặc truy cập AS.

**Quyền truy cập (capability) cũng cần được inventory**, vì một attacker có thể không cần lấy database nếu đã chiếm identity được phép đọc dữ liệu hoặc gọi API nhạy cảm.

## 2. Mục tiêu khi lập danh mục tài sản

Một asset inventory tốt phải trả lời được các câu hỏi:

1. Tài sản nào tồn tại trong từng OAuth flow?
2. Tài sản thuộc owner/business domain nào?
3. Nó nằm ở đâu, đi qua đâu, được copy đến đâu?
4. Ai tạo, đọc, sửa, revoke, rotate hoặc xóa được?
5. Nó có thể được dùng để làm gì nếu bị đánh cắp?
6. Confidentiality, integrity, availability, authenticity, accountability và privacy quan trọng ở mức nào?
7. Nó có lifecycle/expiry/rotation/retention nào?
8. Tài sản phụ thuộc vào key, service, identity, network hoặc policy nào?
9. Có cách nào phát hiện việc truy cập/sử dụng trái phép?
10. Có test hoặc evidence chứng minh controls hoạt động không?

Inventory không phải một danh sách cố định mãi mãi. Nó cần được cập nhật khi:

- Thêm grant type, client, resource server hoặc tenant.
- Thay token format hoặc issuer.
- Bật introspection cache, token exchange hoặc sender-constrained tokens.
- Thay secret manager, database, KMS, gateway hoặc region.
- Thêm batch jobs, queues, mobile clients, partner integrations.
- Thay đổi retention, revocation SLA hoặc disaster recovery.

## 3. Bắt đầu từ OAuth actors và luồng dữ liệu

Trước khi ghi asset, vẽ sơ đồ các actor và luồng chính. Ví dụ:

```mermaid
flowchart LR
    U[Resource Owner / User] --> C[OAuth Client]
    C -->|Authorization / Token Request| AS[Authorization Server]
    AS -->|Opaque Access Token| C
    C -->|Bearer Token| RS[Resource Server]
    RS -->|Authenticated Introspection Request| AS
    AS --> TS[(Token and Grant Store)]
    AS --> SM[Secret Manager / KMS]
    RS --> CACHE[(Introspection Cache)]
    AS --> AUDIT[(Audit Events)]
    RS --> OBS[Logs / Metrics / Traces]
    C --> SEC[Client Secure Storage]
```

Sơ đồ cho thấy một request API có thể chạm vào nhiều asset:

- Client lưu access token.
- Client gửi bearer token qua mạng.
- RS giữ token tạm trong memory/filter context.
- RS dùng credential riêng để gọi AS.
- AS tra cứu token/grant state.
- AS trả introspection metadata.
- RS có thể cache verdict.
- Gateway, proxy, APM và logs có thể nhìn thấy request metadata.

**Mỗi mũi tên là một nơi cần xem xét data exposure, authentication, authorization, integrity và availability.** Đừng chỉ inventory database và secret manager mà quên đường truyền hoặc process memory.

### 3.1. Phân biệt actor với asset

| Actor | Vai trò | Asset liên quan |
|---|---|---|
| Resource Owner | Người dùng/chủ tài nguyên | Identity, consent, session |
| OAuth Client | Xin token và gọi API | Client credential, AT, RT |
| Authorization Server | Phát hành, quản lý token và introspection | Token store, signing/HMAC keys, policies |
| Resource Server | Bảo vệ API và xác minh AT | Introspection credential, cache, authorization context |
| Gateway/Proxy | Điều phối request | Header, routing config, TLS identity |
| Secret Manager/KMS | Lưu và bảo vệ key/secret | Secret versions, key policies, audit |
| Operator/CI workload | Triển khai và vận hành | Workload identity, deployment credentials |
| Monitoring platform | Thu thập telemetry | Logs, traces, metrics, alert data |

Actor có thể sở hữu hoặc truy cập asset, nhưng actor không tự động là owner của mọi dữ liệu nó xử lý. Ví dụ, RS là consumer của introspection response; AS là authority quyết định trạng thái token.

## 4. Phân loại tài sản theo nhóm

Một cách thực dụng là chia asset thành các nhóm, sau đó mở rộng thành từng asset instance có owner và location cụ thể.

### 4.1. Credentials và bearer tokens

| Asset | Công dụng | Hậu quả nếu bị lộ |
|---|---|---|
| Opaque access token (AT) | Gọi protected API | Attacker replay token khi còn hiệu lực |
| Refresh token (RT) | Xin access token mới | Có thể duy trì truy cập lâu dài hoặc tạo AT mới |
| Authorization code | Hoàn tất authorization-code flow | Có thể bị redeem trái phép nếu điều kiện binding không đủ |
| OAuth client secret | Xác thực confidential client | Attacker mạo danh client tại AS |
| RS introspection credential | Xác thực RS khi gọi introspection | Attacker có thể mạo danh RS caller hoặc enumerate token state theo quyền |
| Device/user session credential | Duy trì phiên đăng nhập/consent | Chiếm phiên hoặc xin token trái phép |
| DPoP proof/key reference | Chứng minh possession của key | Lộ private key có thể phá sender constraint |
| mTLS client private key/certificate | Xác thực workload/client | Mạo danh client hoặc dùng token bound sai identity |

Không gộp các credential này thành một mục “OAuth token”. Chúng có **audience, holder, verifier, lifetime, revocation và blast radius** khác nhau.

### 4.2. Token state và authorization data

| Asset | Ví dụ nội dung | Vì sao nhạy cảm |
|---|---|---|
| Token record | Digest/reference, format, issued_at, exp, state | Quyết định token còn hợp lệ không |
| Grant record | Client, subject, consent, scopes, resources | Liên kết nhiều token với một quyền cấp |
| Refresh-token family state | Parent/child, rotation, reuse status | Phát hiện replay và thu hồi phiên |
| Revocation marker | Token/grant revoked_at, reason code | Bảo đảm token bị vô hiệu hóa |
| Authorization policy | Client-resource-scope allowlist | Quyết định quyền được cấp |
| Consent record | User đã chấp thuận resource/scope nào | Privacy và legal evidence |
| Client registration | Redirect URIs, auth method, keys, grants | Tin cậy client và cấu hình token |
| Resource registration | Identifier/audience, policy | Phân tách API và chống confused deputy |
| Tenant mapping | Subject/client ↔ tenant/resource | Cách ly tenant và dữ liệu |
| Introspection metadata | active, scope, aud, sub, exp, client_id | RS dùng để xác thực và authorize |

### 4.3. Cryptographic material và key management

- JWT signing private keys (nếu AS còn phát JWT).
- Public JWK/JWKS và issuer trust metadata.
- HMAC key/pepper dùng tạo token lookup digest.
- Encryption/decryption keys cho token store hoặc secret envelopes.
- KMS/HSM root keys, wrapping keys và key policies.
- DPoP private keys.
- mTLS private keys, certificates và trust anchors.
- Database TLS certificates và workload identity credentials.
- Key version metadata, rotation/retirement/revocation records.

Public key thường không cần confidentiality như private key, nhưng **integrity/authenticity** của JWKS và issuer metadata vẫn rất quan trọng. Attacker thay public key/trust metadata có thể làm RS tin token giả.

### 4.4. Identity và personal data

- Subject identifier, username, email, phone hoặc account reference.
- Tenant ID, organization, role, group và relationship data.
- Device/session identifiers, authentication time, authentication method.
- Consent history, account status và risk signals.
- Claims hoặc introspection attributes có thể liên kết đến một người.

Một số thuộc tính không phải secret theo nghĩa mật mã nhưng vẫn nhạy cảm về privacy. Cần phân loại theo data protection policy và giới hạn exposure.

### 4.5. Service, endpoint và configuration

- Token endpoint, introspection endpoint, revocation endpoint.
- Issuer identifier, discovery metadata, JWKS URI.
- AS/RS network policies, DNS, service mesh routing.
- TLS truststore, certificate chain, mTLS trust configuration.
- Introspection timeout/retry/cache configuration.
- Allowed algorithms, audience allowlists, scope mapping.
- Client registration và workload IAM policies.
- Feature flags, rollout cohort và migration settings.

Endpoint URL có thể không phải secret, nhưng **thay đổi endpoint hoặc trust config** có thể chuyển credential đến attacker-controlled destination. Vì vậy integrity và authenticity của configuration là tài sản.

### 4.6. Operational và evidence assets

- Authentication/authorization audit events.
- Security logs, traces, metrics và alert history.
- Deployment artifacts, Helm/Terraform state, CI/CD variables.
- Backup/snapshot của token store, secret manager và KMS metadata.
- Incident records, revocation decisions và change approvals.
- Runbooks, break-glass procedure và recovery credentials.
- Capacity/availability data của AS, DB, Redis và secret manager.

Logs và backups thường bị xem nhẹ vì “không dùng để gọi API trực tiếp”. Nhưng chúng có thể chứa bearer tokens, identifiers, key versions hoặc trạng thái cho phép attacker khôi phục credential.

## 5. Phân biệt asset theo CIA và thuộc tính bảo mật bổ sung

CIA là điểm khởi đầu:

- **Confidentiality:** chỉ chủ thể được phép mới đọc được asset.
- **Integrity:** chỉ thay đổi hợp lệ mới được chấp nhận.
- **Availability:** asset/service sẵn sàng đúng mức cần thiết.

Trong token security cần thêm:

- **Authenticity:** xác minh đúng issuer, caller, key và nguồn metadata.
- **Authorization correctness:** scope, audience, tenant và policy không bị mở rộng.
- **Accountability:** hành động quan trọng có audit evidence đủ để điều tra.
- **Privacy:** dữ liệu định danh được tối thiểu hóa, giới hạn truy cập và retention.
- **Freshness:** token state/revocation/policy version không stale vượt mức chấp nhận.

### 5.1. Ma trận thuộc tính theo asset

| Asset | Confidentiality | Integrity | Availability | Thuộc tính nổi bật |
|---|---|---|---|---|
| Opaque AT | Rất cao | Cao | Trung bình/cao | Freshness, bearer replay |
| RT | Rất cao | Rất cao | Cao | Rotation/reuse detection |
| RS introspection secret | Rất cao | Rất cao | Cao | Authenticity, least privilege |
| Token/grant state | Cao | Rất cao | Rất cao | Freshness, accountability |
| HMAC lookup key | Rất cao | Rất cao | Cao | Key lifecycle |
| JWT private signing key | Rất cao | Rất cao | Cao | Authenticity, non-repudiation context |
| JWKS/public trust config | Thấp về secrecy | Rất cao | Cao | Authenticity, integrity |
| Scope/audience policy | Trung bình/cao | Rất cao | Cao | Authorization correctness |
| User/tenant mapping | Rất cao | Rất cao | Cao | Privacy, isolation |
| Audit logs | Cao | Rất cao | Cao | Accountability, retention |
| Introspection cache | Cao | Cao | Cao | Freshness, consistency |
| AS endpoint/config | Thấp/trung bình | Rất cao | Rất cao | Authenticity, routing integrity |

Mức “rất cao/cao/trung bình” là ví dụ định tính. Tổ chức phải xác định theo business impact, threat model, regulatory requirements và SLO thực tế.

### 5.2. Một asset có nhiều security objectives

Opaque AT cần confidentiality vì holder có thể replay. Nhưng integrity của token value cũng quan trọng: nếu attacker sửa một ký tự, AS phải không nhầm sang một token khác hợp lệ. Token record cần integrity để attacker không thể đổi active, scope, audience, exp hoặc grant reference. Availability của token store quan trọng vì RS cần introspection để xác minh token mới.

### 5.3. Không đồng nhất confidentiality với secrecy

Một số asset công khai vẫn cần integrity/authenticity:

- Issuer metadata có thể công khai nhưng cần HTTPS và trusted issuer binding.
- JWKS public keys có thể đọc công khai nhưng không được attacker thay thế.
- API resource identifiers không phải secret nhưng cần được AS/RS so khớp chính xác.
- Scope names có thể công khai nhưng authorization policy mapping phải được bảo vệ.

## 6. Xác định asset theo từng OAuth flow

Không phải flow nào cũng có cùng assets. Hãy đi qua từng flow để tìm credentials, state và dữ liệu được tạo.

### 6.1. Authorization Code Flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Start sign-in
    C->>AS: Authorization request + state + PKCE challenge
    AS->>U: Authenticate / consent
    U->>AS: Approve
    AS-->>C: Redirect with authorization code + state
    C->>AS: Token request + code verifier + client auth if applicable
    AS-->>C: Access token + optional refresh token
    C->>RS: Bearer access token
    RS->>AS: Introspection request
    AS-->>RS: active + authorized metadata
```

Assets cần nhận diện:

- state để chống CSRF/mix-up theo client design.
- PKCE code_verifier và challenge binding.
- Authorization code và code redemption state.
- Redirect URI registration và callback route.
- User authentication session và consent.
- Client credential nếu confidential client.
- Access token/refresh token sau token exchange.
- Issuer/client/resource context để chống code/token substitution.

Authorization code thường sống ngắn nhưng vẫn là credential dùng một lần. Nếu bị lộ trước khi redeem và các binding không đủ, attacker có thể đổi code lấy token. Không coi “one-time” là bằng chứng nó không cần bảo vệ.

### 6.2. Client Credentials Flow

Client credentials flow không có resource owner end-user trong grant. Assets chính:

- Client ID và client authentication credential.
- Private key/certificate/workload identity.
- Client registration và allowed scopes/resources.
- Access token gắn client subject/actor.
- Token/grant state và introspection metadata.
- Rate limit, service identity mapping và audit events.

Không gán user subject giả để “lấp” introspection response. RS cần phân biệt token đại diện user với token đại diện workload để áp authorization policy phù hợp.

### 6.3. Refresh Token Flow

Assets:

- Refresh token value và token family reference.
- RT rotation state, reuse detection markers.
- Grant/session status, client binding.
- Scope/resource constraints của refresh.
- New AT và old AT lifecycle.
- Client secure storage và refresh concurrency lock.

RT thường có lifetime dài hơn AT và có thể cấp nhiều AT mới. Vì vậy **RT có blast radius cao hơn một AT ngắn hạn**. Nếu RT bị lộ, attacker có thể duy trì truy cập đến khi family/session bị revoke hoặc hết hạn.

### 6.4. Token Introspection Flow

Assets:

- RS workload identity hoặc introspection client credential.
- Introspection endpoint và TLS trust.
- Raw opaque token trong request body.
- Token store lookup key/digest và state.
- Introspection response (active, scope, aud, sub, exp, v.v.).
- RS local cache và principal/authentication object.
- AS audit event cho caller/token lookup.

Một introspection request có **hai credential domains**: token đang được kiểm tra và credential của RS caller. Chúng không cùng mục đích và không nên dùng chung secret. AS phải xác thực caller trước khi trả metadata.

### 6.5. Revocation Flow

Assets:

- Token/grant identifier và revocation endpoint.
- Client authentication hoặc token ownership proof.
- Token family/session state.
- Revocation event và propagation channel.
- RS introspection cache/invalidation.
- Audit evidence và operator permissions.

Revocation không chỉ là update một row. Phải xác định RS nào đang cache active:true, invalidation có đến được không, và JWT/offline consumers có biết state mới không.

## 7. Asset theo vị trí trong hệ thống

Một asset có thể tồn tại ở nhiều bản sao và nhiều trạng thái. Cần inventory theo **data lifecycle**:

```mermaid
flowchart LR
    ISSUE[AS issues token] --> RESP[HTTP token response]
    RESP --> CLIENT[Client memory / secure storage]
    CLIENT --> NET[Network request]
    NET --> EDGE[Gateway / proxy]
    EDGE --> RS[RS process memory]
    RS --> INTROSPECT[AS introspection]
    INTROSPECT --> STORE[Token store]
    RS --> CACHE[RS cache]
    RESP --> LOGS[Potential response / debug logs]
    NET --> TRACE[Potential traces / APM]
    STORE --> BACKUP[Snapshots / backups]
```

### 7.1. At rest

Xác định:

- Database tables/columns.
- Redis keys/values và persistence/snapshot.
- Secret manager versions.
- KMS/HSM key objects.
- Filesystem volumes, Kubernetes Secrets, mounted files.
- Client secure storage.
- Backups, exports, data warehouse và support bundles.

### 7.2. In transit

Xác định:

- Browser/mobile → gateway.
- Gateway → RS.
- RS → AS introspection.
- Client → AS token endpoint.
- AS → database/Redis/KMS.
- AS/RS → logs, traces, metrics exporters.
- Region-to-region replication.

TLS bảo vệ đường truyền nhưng không ngăn ứng dụng/proxy log dữ liệu sau khi terminate TLS. Cần inventory cả nơi TLS được terminate và nơi plaintext có thể xuất hiện.

### 7.3. In use

Xác định:

- Heap/process memory.
- HTTP request/response buffers.
- SecurityContext/principal/claims maps.
- Thread-local/context propagation.
- Heap dumps, crash dumps và diagnostic snapshots.
- Debugger, remote management, profilers.
- Sidecars/agents đọc process hoặc network.

Không có cách nào tránh hoàn toàn việc bearer token xuất hiện trong memory nếu ứng dụng phải xử lý nó. Mục tiêu là giảm thời gian sống, quyền đọc memory, dump exposure và bản sao không cần thiết.

### 7.4. Derived data

Derived data gồm:

- HMAC token digest.
- Token fingerprint.
- Cache key.
- Principal/authority object.
- Authorization decision cache.
- Aggregated metrics và audit correlation IDs.
- Token issuance/validation counters.

Derived data có thể vẫn nhạy cảm. Hash/digest không tự động trở thành dữ liệu vô hại; nó có thể cho phép correlation, enumeration hoặc lookup nếu attacker có key/nguồn dữ liệu phù hợp.

## 8. Asset owner, custodian, consumer và authority

Một inventory cần phân biệt ít nhất bốn vai trò:

- **Business/data owner:** chịu trách nhiệm về giá trị, mục đích sử dụng, classification và risk acceptance.
- **Technical custodian:** vận hành hệ thống lưu/xử lý asset, thực hiện backup, access control và recovery.
- **Consumer:** component/actor được phép đọc hoặc sử dụng asset.
- **Authority/verifier:** hệ thống có quyền quyết định tính hợp lệ hoặc cấp phép cho asset.

Ví dụ với opaque AT:

| Vai trò | Ví dụ |
|---|---|
| Owner | API/product owner của Orders |
| Custodian | Identity Platform vận hành AS/token store |
| Consumer | Orders RS |
| Authority | AS quyết định token active và metadata |
| Holder | OAuth client/user session được cấp token |

Không mặc định người vận hành database có quyền thay đổi authorization policy. Tách nhiệm vụ giúp giảm nguy cơ một account duy nhất có thể đọc token, sửa grant, thay key và xóa audit.

### 8.1. Ma trận quyền theo asset

| Asset | Read | Write/update | Revoke/rotate | Audit |
|---|---|---|---|---|
| Opaque AT | Holder và AS processing path | Không sửa token value | AS/token owner theo policy | AS issuance/revocation |
| RT | Client holder và AS | AS rotation flow | AS/session owner | Refresh/reuse events |
| RS introspection secret | RS workload qua secret delivery | Secret manager automation | AS registration + secret owner | Secret manager và AS |
| Token/grant state | AS services có nhu cầu | AS authorization services | AS grant authority | AS audit |
| HMAC lookup key | AS token lookup service | KMS/key rotation workflow | Key custodian theo approval | KMS audit |
| Scope/audience policy | AS/authorized operators | Policy deployment pipeline | Security/product owner | Change management |
| Introspection cache | RS process | RS cache code | TTL/invalidation logic | Metrics, không log token |
| Audit logs | Security/audit roles | Logging pipeline append-only | Retention authority | Immutable access/change logs |

Quyền ở bảng là ví dụ. Mỗi tổ chức cần thay bằng service account, human role và policy thực tế. Nếu không xác định được owner hoặc quyền, ghi rõ **unknown** để xử lý; không tự đoán.

### 8.2. Ownership không đồng nghĩa độc quyền kỹ thuật

Một asset có thể do nhiều team cùng sử dụng nhưng chỉ nên có **một owner chịu trách nhiệm cuối cùng** cho quyết định classification/risk. Technical custodian có thể là platform team; API owner quyết định scope cần thiết; security team review threat model; AS vẫn là authority phát hành/revoke token.

## 9. Phân loại mức nhạy cảm và mức quan trọng

Không dùng một nhãn duy nhất “secret” cho tất cả assets. Có thể xây dựng hai trục độc lập:

1. **Data sensitivity:** hậu quả nếu nội dung bị đọc/lộ.
2. **Operational criticality:** hậu quả nếu asset không sẵn sàng, bị sửa hoặc mất.

Ví dụ:

| Asset | Sensitivity | Criticality | Lý do |
|---|---|---|---|
| Opaque AT | Restricted | High | Có thể replay để truy cập API |
| RT | Restricted | Very high | Có thể tạo AT mới trong thời gian dài |
| RS introspection secret | Restricted | High | Mạo danh RS caller hoặc làm gián đoạn introspection |
| HMAC lookup key | Restricted | High | Ảnh hưởng token lookup và digest migration |
| Token/grant database | Confidential/restricted | Very high | Trạng thái quyền và revocation |
| JWKS public keys | Public | High integrity | Bị thay có thể làm giả trust |
| Scope names | Internal/public tùy tổ chức | High integrity | Mapping sai gây privilege escalation |
| Audit logs | Confidential | High | Điều tra, compliance, accountability |
| AS endpoint metadata | Internal/public tùy tổ chức | High integrity | Thay endpoint có thể chuyển secret/token đến attacker |

### 9.1. Ví dụ classification scheme

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| Public | Được công bố rộng | Public API documentation |
| Internal | Dùng nội bộ, lộ có tác động thấp/vừa | Service inventory không chứa secret |
| Confidential | Lộ có thể ảnh hưởng business/privacy | Tenant mapping, audit logs |
| Restricted | Lộ có thể trực tiếp cấp quyền hoặc phá trust | AT, RT, client secret, private key, HMAC key |

Classification phải gắn với **handling requirements**: encryption, access approval, storage, transport, redaction, retention và deletion. Nhãn mà không kéo theo control cụ thể không giúp giảm rủi ro.

### 9.2. Dữ liệu public nhưng integrity-critical

Public JWKS không cần giấu, nhưng cần:

- TLS và issuer binding.
- Trusted source/discovery configuration.
- Kiểm soát quyền publish/update.
- Cache policy và key rotation.
- Monitoring khi key set thay đổi bất thường.

Một attacker thay JWKS có thể khiến RS tin chữ ký giả. Do đó, asset classification không thể chỉ dựa trên confidentiality.

## 10. Asset lifecycle: từ tạo đến xóa

Mỗi asset cần được gắn lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Provisioned
    Provisioned --> Active
    Active --> Rotating
    Rotating --> Active
    Active --> Revoked
    Active --> Expired
    Revoked --> Retained
    Expired --> Retained
    Retained --> Destroyed
    Destroyed --> [*]
```

Không phải mọi asset có đủ các trạng thái. Access token thường đi từ issued/active đến expired hoặc revoked; HMAC key có thể active, retiring, retired; audit record có thể retained rồi destroyed theo retention policy.

### 10.1. Lifecycle questions

Với mỗi asset, hỏi:

- Ai tạo và theo điều kiện nào?
- Có entropy/cryptographic generation requirement không?
- Có binding đến client, subject, tenant, resource hoặc device không?
- Khi nào được đọc/sử dụng?
- Có thể rotate không? Nếu rotate, token cũ xử lý ra sao?
- Revocation xảy ra ở authority nào?
- Expiry được kiểm tra tại component nào?
- Có grace/overlap window không?
- Backup chứa bản cũ trong bao lâu?
- Khi xóa, có cần crypto-shredding hoặc evidence không?

### 10.2. AT, RT và client credentials có lifecycle khác nhau

| Asset | Issuance | Expiry/rotation | Revocation authority |
|---|---|---|---|
| Opaque AT | AS | TTL thường ngắn | AS token/grant state |
| RT | AS | Rotation/reuse detection | AS token family/session |
| OAuth client secret | AS/client registration | Planned/emergency rotation | AS client registration |
| RS introspection credential | AS RS registration/secret manager | Planned/emergency rotation | AS caller registration |
| HMAC lookup key | Key management system | Versioned migration | AS token store/key owner |
| mTLS certificate | PKI/CA | Certificate renewal | PKI trust/revocation policy |

Không dùng thời hạn AT làm rotation schedule cho HMAC/KMS/client keys. Mỗi loại có dependency và recovery khác nhau.

## 11. Trust boundaries và asset crossing

Trust boundary là nơi dữ liệu hoặc request đi từ một security domain sang domain khác. Mỗi lần asset vượt boundary, cần xác định:

- Sender được xác thực bằng gì?
- Receiver có kiểm tra integrity/authenticity không?
- Có mã hóa in transit không?
- Có thể log/cache/copy asset không?
- Receiver có thực sự cần toàn bộ dữ liệu không?
- Error/redirect/retry có làm lộ hoặc gửi asset sai nơi không?

### 11.1. Boundary inventory mẫu

| Boundary | Asset đi qua | Rủi ro cần xem |
|---|---|---|
| Browser/mobile → gateway | AT, cookie/session, request metadata | Theft, XSS, proxy logs |
| Client → token endpoint | RT, authorization code, client auth | Credential leakage, replay |
| Gateway → RS | AT, headers, tenant context | Header spoofing, route confusion |
| RS → AS introspection | AT + RS credential | Credential exfiltration, caller abuse |
| AS → token database | Token digest, grant state | Unauthorized read/write |
| AS → KMS/secret manager | Key reference, workload identity | IAM abuse, key misuse |
| RS → cache | Introspection verdict/metadata | Stale authorization, cache poisoning |
| Workload → telemetry | Error/claims/request metadata | Secret/PII leakage |
| Primary → DR region | Token/grant/secret metadata | Stale revocation, trust drift |

### 11.2. Token crossing gateway/proxy

Bearer AT thường nằm trong Authorization header. Gateway có thể terminate TLS và nhìn thấy header ở plaintext trong process memory. Cần inventory:

- Header forwarding rules.
- Header/body logging configuration.
- Redirect behavior.
- Retry/replay behavior.
- WAF/API analytics capture.
- Downstream propagation.
- Debug/tracing instrumentation.

Không coi TLS là control duy nhất: TLS bảo vệ transport segment, nhưng token vẫn hiện diện tại endpoint và proxy đã terminate TLS.

### 11.3. Introspection boundary

RS gửi token đến AS, đồng thời authenticate chính RS. Asset inventory cần ghi:

- Fixed AS URL và issuer binding.
- RS client ID và credential/key reference.
- TLS certificate trust.
- Request body field chứa raw token.
- Response metadata và error classes.
- Rate limits, timeout, retry budget.
- Audit event và cache invalidation path.

Nếu RS có thể tự chọn URL introspection từ request header, attacker có thể biến RS thành credential/token forwarder. Endpoint phải đến từ trusted server-side configuration.

## 12. Asset dependencies và blast radius

Một asset có thể phụ thuộc vào asset khác. Ví dụ:

```mermaid
flowchart TD
    AT[Opaque Access Token] --> DIGEST[Token Lookup Digest]
    DIGEST --> HMAC[HMAC Lookup Key]
    DIGEST --> DB[Token Store Index]
    DB --> GRANT[Grant / Consent State]
    GRANT --> POLICY[Scope / Audience Policy]
    RS[Resource Server] --> RSSECRET[Introspection Credential]
    RSSECRET --> SM[Secret Manager]
    SM --> KMS[KMS / Wrapping Key]
    RS --> AS[AS Introspection Endpoint]
    AS --> DB
```

Dependency graph giúp trả lời: nếu một key bị compromise hoặc service bị outage, những assets/flows nào bị ảnh hưởng?

### 12.1. Blast radius questions

- Một credential được dùng bởi bao nhiêu clients/services?
- Một HMAC key bảo vệ bao nhiêu token records?
- Một KMS key unwrap bao nhiêu secrets?
- Một RS introspection client có quyền introspect mọi audience hay chỉ một resource?
- Một database role có thể sửa cả token state và audit events không?
- Một gateway header có thể ảnh hưởng bao nhiêu downstream services?
- Một issuer/JWKS trust config được bao nhiêu RS dùng?

### 12.2. Shared asset làm tăng blast radius

Một client secret dùng chung cho nhiều RS khiến rotation/incident ảnh hưởng rộng. Một admin identity có quyền đọc tất cả tenant secrets làm suy yếu isolation. Một signing key dùng cho nhiều issuers có thể biến một compromise thành trust-domain-wide incident.

Ưu tiên **per-client/per-service credentials**, narrowly scoped workload identities, key separation theo purpose và tenant isolation phù hợp. Nếu buộc phải share, ghi rõ lý do, consumers, compensating controls và owner.

### 12.3. Dependency failure khác asset compromise

AS outage làm opaque introspection unavailable nhưng không đồng nghĩa token bị lộ. Secret manager outage có thể ngăn workload lấy credential mới nhưng không tự chứng minh credential cũ bị compromise. Phân biệt:

- Confidentiality incident: asset bị đọc/lộ.
- Integrity incident: asset/policy/state bị sửa.
- Availability incident: asset/service không truy cập được.
- Authenticity incident: không xác minh được issuer/caller/source.
- Freshness incident: verdict hoặc revocation state bị stale.

## 13. Asset inventory template

Inventory cần đủ chi tiết để team khác hiểu asset, location, owner, trust boundary và control. Mẫu tối thiểu:

| Field | Nội dung |
|---|---|
| Asset ID | ID ổn định, không chứa secret |
| Asset name/type | Opaque AT, RT, HMAC key, grant state... |
| Description/purpose | Vì sao asset tồn tại |
| Owner | Business/data owner |
| Custodian | Team/service vận hành |
| Consumers | Workloads/actors được phép sử dụng |
| Authority/verifier | AS, RS, KMS, PKI... |
| Classification | Public/Internal/Confidential/Restricted |
| Security objectives | C/I/A/authenticity/privacy/freshness |
| Location | System, database, path, namespace, region |
| Data flow | Nguồn, đích, transport, copies |
| Access policy | Human/workload roles và permissions |
| Lifecycle | Issued, active, rotated, revoked, expired, deleted |
| Dependencies | Keys, services, policies, network |
| Retention/backup | TTL, snapshots, restore semantics |
| Threat scenarios | Theft, tampering, outage, misuse |
| Controls/evidence | RBAC, encryption, test, audit, metric |
| Risk/priority | Impact, likelihood, risk owner |
| Review date | Ngày kiểm kê/review tiếp theo |

### 13.1. Quy tắc đặt Asset ID

Asset ID phải:

- Ổn định qua rename hoặc deployment.
- Không chứa raw token, secret, email hoặc tenant identifier.
- Có thể map đến CMDB/service inventory nếu tổ chức có.
- Phân biệt asset type và instance.
- Dùng được trong audit/risk tracking.

Ví dụ: `ASSET-OAUTH-AT-ORDERS-PROD` hoặc `ASSET-KEY-HMAC-TOKEN-LOOKUP-V3`. Tên ví dụ chỉ là identifier giả lập.

### 13.2. Không lưu secret vào inventory

Inventory ghi **reference/alias/version**, không ghi giá trị:

```yaml
asset_id: ASSET-RS-CREDENTIAL-ORDERS-PROD
asset_type: introspection_client_credential
secret_reference: secret-manager://prod/orders-rs/introspection
version_alias: current
owner: identity-platform
consumer: orders-api
classification: restricted
rotation_policy: managed
```

URI và alias ở ví dụ là giả lập. Không đưa token, client secret, private key, password, HMAC material hoặc plaintext backup key vào spreadsheet, wiki hay issue tracker.

## 14. Cách khám phá tài sản theo từng bước

Một workshop asset identification có thể triển khai theo thứ tự sau:

### Bước 1 — Xác định scope hệ thống

Ghi rõ:

- AS/issuer nào nằm trong scope.
- RS/API/resource nào được bảo vệ.
- Client types: web, mobile, service-to-service, partner, batch.
- Grant types và OAuth extensions được sử dụng.
- Token formats: opaque, JWT coexistence nếu có.
- Environments, regions, tenants và external providers.

Không bắt đầu với toàn bộ enterprise nếu mục tiêu chỉ là một resource server. Chọn boundary đủ rõ rồi mở rộng theo dependencies.

### Bước 2 — Vẽ flows và trust boundaries

Vẽ authorization, token issuance, API call, introspection, refresh, revocation, key rotation và backup/restore. Ghi sender/receiver, authentication method, protocol, data fields và nơi TLS terminate.

### Bước 3 — Liệt kê data/capabilities tại từng bước

Với mỗi bước, hỏi:

- Credential nào được gửi hoặc kiểm tra?
- Metadata nào được tạo/đọc/sửa?
- Quyết định authorization nào được đưa ra?
- Key/secret nào cho phép thao tác?
- Có cache, queue, log, trace hoặc backup không?
- Có identity/role nào có quyền quản lý?

### Bước 4 — Theo dõi copies và derived assets

Một token có thể có nhiều bản sao: response buffer, client secure storage, Authorization header, gateway memory, RS SecurityContext, trace attributes, support dump. Inventory phải ghi các nơi có thể xuất hiện, kể cả nơi chỉ được phép lưu trong thời gian rất ngắn.

### Bước 5 — Gán owner và classification

Mỗi asset cần owner, custodian, consumers, classification và handling requirements. Nếu chưa rõ, đánh dấu owner unknown và giao action để xác định.

### Bước 6 — Ghi lifecycle và dependency

Xác định issuance, expiry, rotation, revocation, retention, backup, recovery và deletion. Vẽ dependency đến key, identity, database, network, policy và service.

### Bước 7 — Đánh giá impact và ưu tiên

Đánh giá hậu quả confidentiality/integrity/availability/authenticity/privacy/freshness. Xem khả năng exploit, exposure và blast radius.

### Bước 8 — Liên kết với control và evidence

Với từng risk, ghi preventive/detective/recovery controls và evidence: IAM policy, tests, audit events, metrics, backup restore drills hoặc access reviews.

### Bước 9 — Review với đúng owners

AS team xác nhận token/grant lifecycle; RS team xác nhận local cache và authorization; platform xác nhận secret manager/KMS; product/data owner xác nhận privacy/business impact; security xác nhận threat coverage.

### Bước 10 — Version và duy trì inventory

Gắn version, review date, change reference và owner. Khi thêm client/resource/tenant hoặc thay key/storage, cập nhật inventory trong cùng change process.

## 15. Worked example: Orders API dùng opaque access token

Giả sử hệ thống có:

- OAuth client: orders-web.
- Authorization Server: identity.example.test.
- Resource Server: orders-api.
- Introspection endpoint: /oauth2/introspect.
- Token store: database, có Redis cache cho lookup.
- RS positive introspection cache.
- Secret manager/KMS quản lý RS caller credential và HMAC lookup key.

Luồng:

1. User đăng nhập và consent.
2. Client nhận opaque AT và RT.
3. Client gọi Orders API bằng bearer AT.
4. RS gửi AT cùng RS caller credential đến AS introspection endpoint.
5. AS xác thực RS caller, tra token/grant state và trả active, scope, audience, expiry và metadata cần thiết.
6. RS kiểm tra audience/scope/tenant/object authorization.
7. RS có thể cache verdict trong TTL policy.
8. Khi logout/revoke, AS đổi token/grant state và RS phải nhìn thấy kết quả theo revocation SLA.

### 15.1. Inventory rút gọn

| ID | Asset | Owner | Location | Classification | Primary risk |
|---|---|---|---|---|---|
| A01 | Opaque AT | Identity/Orders | Client, network, RS memory | Restricted | Bearer replay |
| A02 | RT | Identity | Client secure storage, AS store | Restricted | Long-lived account/session takeover |
| A03 | RS introspection credential | Identity Platform | Secret manager, RS runtime | Restricted | Caller impersonation |
| A04 | Grant/token state | Identity | AS database/Redis | Confidential/Restricted | Unauthorized authorization state change |
| A05 | HMAC lookup key | Identity Crypto | KMS/HSM | Restricted | Token lookup compromise/availability loss |
| A06 | Introspection cache | Orders | RS memory/Redis | Confidential | Stale active verdict |
| A07 | Scope/audience policy | Identity + Orders | AS config, RS config | Internal/Confidential | Privilege escalation |
| A08 | Tenant mapping | Orders | Application database | Confidential | Cross-tenant access |
| A09 | Audit events | Security | Audit platform | Confidential | Evidence tampering/leakage |
| A10 | AS endpoint/trust config | Platform | Deployment config | Internal | Credential forwarding to wrong endpoint |
| A11 | KMS wrapping key | Platform/Security | KMS/HSM | Restricted | Secret/token record decryption |
| A12 | Backup snapshot | Platform/Identity | Backup storage | Restricted | Restore old state or expose credentials |

### 15.2. Tại sao từng asset quan trọng?

**A01 Opaque AT:** Nếu token bị lộ, attacker có thể gọi Orders API đến khi token hết hạn, bị revoke hoặc sender-binding policy ngăn replay. Vì vậy AT phải được redact, transport qua TLS, có audience restriction và TTL phù hợp.

**A02 RT:** Có thể tạo access token mới. Cần client binding, rotation/reuse detection, secure storage và family revocation.

**A03 RS introspection credential:** Không đại diện user. Nó chứng minh workload nào đang hỏi AS. Cần quyền hẹp, rotation và audit.

**A04 Token/grant state:** Đây là authority data. Nếu attacker sửa active, exp, scope hoặc grant relation, AS có thể trả verdict sai cho mọi RS.

**A05 HMAC lookup key:** Không phải bearer token. Nó giúp AS tra digest. Lộ key có thể hỗ trợ token lookup/correlation; mất key có thể làm token records không còn tra cứu được.

**A06 Introspection cache:** Không cần lưu raw token nếu có thể dùng fingerprint an toàn, nhưng phải bảo vệ verdict/metadata và TTL. active:true stale có thể cho phép token đã revoke tiếp tục qua.

**A07 Scope/audience policy:** Một lỗi policy có thể phát token cho resource sai hoặc quyền rộng hơn dự định. Cần review, change approval và negative tests.

**A08 Tenant mapping:** Một lỗi mapping có thể biến token hợp lệ của tenant A thành quyền đọc dữ liệu tenant B. Cần integrity, isolation và object-level authorization.

**A09 Audit events:** Hỗ trợ điều tra ai phát/revoke token hoặc đọc secret. Cần append-only/tamper resistance, retention và access control.

**A10 AS endpoint/trust config:** Nếu bị sửa, RS có thể gửi raw token và credential đến endpoint giả. Cần trusted configuration, TLS verification và change audit.

**A11 KMS wrapping key:** Bảo vệ secret/ciphertext. Mất hoặc compromise ảnh hưởng khả năng decrypt và confidentiality; rotation cần rewrap/recovery plan.

**A12 Backup:** Có thể chứa token/grant state cũ, secret versions và audit evidence. Restore phải reconcile revocation ledger để không hồi sinh credential đã revoke.

## 16. Asset identification cho các thành phần opaque-token chuyên biệt

### 16.1. Token lookup storage

Nếu AS lưu HMAC digest thay raw AT, inventory ít nhất:

- Raw token ở thời điểm issue/response/lookup.
- HMAC digest và database index.
- HMAC key alias/version và KMS permissions.
- Token record state/expiry/revocation.
- Migration strategy khi rotate HMAC key.
- Backups/replicas của digest và key metadata.

**Không kết luận DB read vô hại chỉ vì không lưu raw token.** Token metadata/grant/subject vẫn nhạy cảm; nếu attacker có HMAC key hoặc access vào process memory, risk khác đáng kể.

### 16.2. Introspection response

Response có thể chứa:

- active.
- scope.
- client_id.
- username hoặc sub.
- aud.
- iss.
- exp, iat, nbf.
- cnf hoặc sender-binding metadata nếu profile dùng.

Chỉ inventory các field AS thực sự trả. Xác định field nào RS cần để authorize, field nào là personal data và field nào có thể được cache. Không đưa toàn bộ response vào debug logs.

### 16.3. Introspection cache

Cache asset gồm:

- Cache key/fingerprint.
- Active/inactive verdict.
- Scope/audience/subject metadata.
- Cache TTL và insertion timestamp.
- Invalidation channel/event.
- Eviction/size policy.
- Encryption/replication nếu distributed.

Cache key cần tách context theo issuer/resource hoặc policy nếu cùng token có thể được hỏi từ nhiều RS. Positive cache TTL phải phù hợp exp và revocation SLA. Negative cache cũng có TTL để không giữ trạng thái inactive vĩnh viễn nếu AS có eventual consistency hoặc token record mới.

### 16.4. Client token cache

Client cache có thể giữ AT/RT theo resource, scope, issuer, format và sender-binding key reference. Asset inventory cần ghi:

- Secure storage technology.
- Backup/sync behavior.
- Device migration/restore.
- App logs/crash reporting.
- Logout/delete behavior.
- Concurrent refresh and token replacement.

Không giả định OS secure storage tự bảo vệ khi thiết bị đã bị root/jailbreak hoặc process bị compromise.

## 17. Asset valuation: định giá hậu quả thay vì chỉ đếm số lượng

Giá trị asset có thể được ước lượng qua:

- **Business impact:** doanh thu, vận hành, dịch vụ khách hàng, partner.
- **Security impact:** account takeover, privilege escalation, lateral movement.
- **Privacy impact:** số người/tenant bị ảnh hưởng, loại dữ liệu.
- **Regulatory/legal impact:** nghĩa vụ thông báo, retention, audit.
- **Recovery impact:** thời gian khôi phục, key loss, reissue tokens.
- **Blast radius:** số clients, resources, tenants, regions, systems phụ thuộc.

### 17.1. Impact dimensions

| Dimension | Câu hỏi |
|---|---|
| Confidentiality | Nếu đọc được, attacker biết hoặc replay được gì? |
| Integrity | Nếu sửa được, attacker thay đổi quyết định authorization nào? |
| Availability | Nếu mất, bao nhiêu API/client không hoạt động? |
| Authenticity | Nếu giả mạo, hệ thống tin nhầm ai hoặc issuer nào? |
| Privacy | Có thể nhận diện/liên kết người dùng/tenant không? |
| Freshness | State stale bao lâu trước khi bị phát hiện/chặn? |
| Recoverability | Có thể rotate/reissue/restore trong bao lâu? |

### 17.2. Ví dụ so sánh hai asset

Một public JWKS endpoint có confidentiality thấp nhưng integrity rất cao. Nếu bị thay key, RS có thể chấp nhận JWT giả. Một RT có confidentiality rất cao vì holder có thể dùng nó để xin AT mới; integrity của RT family state cũng rất cao vì sửa reuse status có thể phá revocation.

Do đó, không xếp hạng asset chỉ dựa trên việc nó “có phải secret không”.

## 18. Ưu tiên risk: asset value, threat likelihood và exposure

Asset inventory chưa phải risk assessment. Sau khi nhận diện, nhóm cần kết hợp:

- Asset value/impact.
- Threat scenario.
- Vulnerability/exposure.
- Likelihood.
- Existing controls và control effectiveness.
- Residual risk và owner.

Một scoring model đơn giản có thể dùng:

```text
Impact:     1 (low) .. 5 (critical)
Likelihood: 1 (rare) .. 5 (frequent)
Exposure:   1 (isolated) .. 3 (internet/reusable/shared)

Illustrative risk score = Impact x Likelihood x Exposure
```

Ví dụ phân mức:

| Score | Priority gợi ý | Hành động |
|---:|---|---|
| 1–10 | Low | Theo dõi và xử lý theo kế hoạch |
| 11–25 | Medium | Có owner và remediation date |
| 26–40 | High | Ưu tiên control và review |
| 41–75 | Critical | Escalate, giảm exposure ngay |

Đây là **thang minh họa**, không phải chuẩn bắt buộc. Nếu tổ chức có risk framework chính thức, dùng framework đó. Không cộng điểm một cách máy móc nếu threat scenario có hậu quả catastrophic nhưng likelihood thấp.

### 18.1. Ví dụ scoring

| Scenario | Impact | Likelihood | Exposure | Score | Vì sao |
|---|---:|---:|---:|---:|---|
| RT lộ trong mobile crash report | 5 | 3 | 3 | 45 | Credential dài hạn, dễ replay |
| RS secret đọc được từ một pod | 4 | 2 | 2 | 16 | Scope hẹp nhưng có thể mạo danh RS |
| JWKS public endpoint outage | 3 | 2 | 3 | 18 | JWT validation có thể fail khi cache miss |
| Scope mapping bị sửa | 5 | 3 | 2 | 30 | Có thể cấp quyền vượt dự định |
| Audit log mất một phần | 3 | 2 | 2 | 12 | Giảm khả năng điều tra |

Điểm giúp sắp thứ tự review, không thay thế phân tích threat, control và business owner.

## 19. Từ asset đến threat scenario

Với mỗi asset quan trọng, viết threat scenario theo cấu trúc:

```text
Actor:
  Who could cause the event?

Action:
  What can the actor read, change, delete, forge, replay or deny?

Asset:
  Which asset is affected?

Precondition:
  What exposure or weakness makes it possible?

Impact:
  What business/security/privacy outcome follows?

Existing control:
  What currently prevents, detects or limits it?

Evidence:
  How do we test the control?
```

### 19.1. Ví dụ: opaque AT bị log

```text
Actor: attacker with access to log platform
Action: read and replay a bearer token
Asset: opaque AT
Precondition: Authorization header is recorded in gateway logs
Impact: unauthorized Orders API access until revocation/expiry
Controls: header redaction, short TTL, revocation, least-privilege log access
Evidence: sentinel test verifies token never appears in logs/traces
```

### 19.2. Ví dụ: RS introspection credential bị lộ

```text
Actor: compromised workload or insider
Action: call introspection as Orders RS
Asset: RS client credential and introspection metadata
Precondition: credential shared across services or broad AS permission
Impact: token-state enumeration or abuse within caller authorization scope
Controls: per-RS identity, narrow introspection policy, rate limits, audit, rotation
Evidence: Payments identity cannot introspect Orders-only test token
```

### 19.3. Ví dụ: token store state bị sửa

```text
Actor: attacker with write access to token database
Action: change revoked/expired record to active or widen scope
Asset: token/grant state and authorization metadata
Precondition: DB role has excessive write permissions or weak integrity controls
Impact: previously revoked token may be accepted by RS
Controls: service-only writes, DB audit, integrity checks, append-only revocation events
Evidence: unauthorized DB role cannot alter state; revoked-token test remains inactive
```

## 20. Phân biệt crown jewels và supporting assets

**Crown jewels** là tài sản mà compromise có thể gây tác động lớn nhất đến business/security. Trong opaque-token platform, crown jewels thường gồm:

- RT và token families.
- RS/AS credentials có quyền cao.
- HMAC/cryptographic keys.
- Token/grant/revocation state.
- Scope/audience/client registration policy.
- Identity/tenant mapping.
- AS issuer/trust configuration.

Supporting assets có thể gồm:

- CI/CD pipeline và deployment identity.
- Secret manager/KMS administration plane.
- Database/Redis infrastructure.
- Gateway, service mesh và DNS.
- Logs, traces, audit platform.
- Backup/DR environment.

Supporting asset không có nghĩa ít quan trọng. CI/CD identity có thể thay config hoặc deploy code đọc crown jewels. KMS administrator có thể giải mã nhiều secrets. DNS/config integrity có thể chuyển traffic đến endpoint giả.

### 20.1. Capability path đến crown jewel

Vẽ đường đi từ actor đến asset:

```text
Untrusted pull request
  -> CI job identity
  -> deployment secret read permission
  -> RS introspection credential
  -> AS caller impersonation
  -> introspection metadata within allowed policy
```

Một actor không cần quyền trực tiếp lên AS nếu nó có thể chiếm một workload được phép đọc credential. Inventory nên ghi **indirect access paths** và transitive dependencies.

## 21. Asset identification và privacy

Identity/token metadata có thể chứa personal data hoặc dữ liệu nhạy cảm theo context:

- Subject ID có thể link về một người.
- username, email, tenant, group/role có thể tiết lộ quan hệ tổ chức.
- Consent và authentication time có thể phản ánh hành vi.
- Device/session identifiers có thể theo dõi người dùng.
- Introspection logs có thể liên kết người dùng với API usage.

### 21.1. Data minimization

Với từng field, hỏi:

- RS có thật sự cần field này để authorize không?
- Có thể dùng stable opaque reference thay PII không?
- Có thể bỏ username/email khỏi introspection response không?
- Field có cần cache không? Nếu có, TTL bao lâu?
- Ai có thể đọc log/trace?
- Retention có mục đích hợp lệ không?

### 21.2. Không biến audit thành data lake không giới hạn

Audit phải đủ để biết actor, action, target alias, result, time và correlation reference. Tránh log raw AT/RT, client secret, full claims hoặc full introspection response. Dùng IDs đã được thiết kế cho audit và retention policy.

### 21.3. Privacy và security có thể cùng yêu cầu data minimization

Không lưu thêm personal data trong token chỉ vì JWT có thể mang claims. Khi chuyển sang opaque, introspection response cũng không nên trả mọi thuộc tính AS đang biết. RS chỉ nhận metadata cần thiết để thực thi policy của nó.

## 22. Asset availability và business continuity

Một asset có thể không cần confidentiality cao nhưng rất quan trọng với availability:

- AS introspection endpoint.
- Token database/Redis.
- KMS/HSM.
- Secret manager.
- DNS/service discovery.
- JWKS endpoint nếu JWT vẫn tồn tại.
- Revocation event bus/cache invalidation.

### 22.1. Business impact questions

- AS mất kết nối thì RS nào không thể xác minh token mới?
- KMS mất kết nối thì AS có thể issue/introspect token không?
- Secret manager outage ảnh hưởng startup hay cả request path?
- Token DB failover có giữ revocation state mới nhất không?
- Redis mất thì AS có fallback DB không?
- DR region có cùng issuer/client registration/key versions không?
- RTO/RPO có phù hợp với token/revocation risk không?

### 22.2. RPO đặc biệt quan trọng với revocation

Nếu backup token database được chụp trước khi revoke, restore snapshot cũ có thể hồi sinh token/grant state. Cần tách **data recovery** khỏi **security revocation ledger reconciliation**. RPO thấp vẫn chưa đủ nếu revocation events chưa replicate hoặc restore procedure không replay chúng.

### 22.3. Fail closed không có nghĩa mọi dependency phải đồng bộ

RS có thể dùng positive introspection cache có TTL bounded trong lúc AS tạm unavailable, nếu policy chấp nhận. Nhưng asset inventory phải ghi rõ cache là một bản sao của authorization decision, TTL/invalidation là gì và token expiry có được enforce tại RS không. Không coi cache như authority source vĩnh viễn.

## 23. Access matrix: ai được làm gì với tài sản?

Asset inventory nên có một ma trận actor-to-asset để phát hiện quyền quá rộng:

| Actor/identity | Đọc AT/RT | Introspect AT | Sửa grant | Đọc HMAC key | Sửa policy | Đọc audit |
|---|---|---|---|---|---|---|
| OAuth client | Token của chính grant được cấp | Không mặc định | Không | Không | Không | Không |
| Orders RS workload | AT request đang xử lý | Có, theo caller policy | Không | Không | Không | Chỉ event của service nếu cần |
| Payments RS workload | AT request của Payments | Theo policy Payments | Không | Không | Không | Chỉ event của service nếu cần |
| AS token service | Cần thiết theo flow | Internal authority | Theo service role | HMAC operation qua KMS | Không nhất thiết | Ghi event |
| AS policy admin | Không mặc định | Không mặc định | Policy/grant admin theo nhiệm vụ | Không | Có qua approved workflow | Có |
| DB operator | Không cần plaintext token | Không | Không sửa authorization fields tùy tiện | Không | Không | Hạ tầng DB audit |
| KMS operator | Không đọc raw key nếu HSM/non-exportable | Không | Không sửa grant | Quản trị key policy theo dual control | Không | KMS audit |
| Security auditor | Không | Không | Không | Không | Không | Có theo scope |

Đây là mẫu phân quyền, không phải quy định phổ quát. Thực tế có thể có thêm support role, break-glass, backup operator và automation identities.

### 23.1. Least privilege phải xét cả indirect permissions

Một identity có thể không có quyền đọc secret trực tiếp nhưng có quyền:

- Deploy container chạy dưới service account có quyền đọc secret.
- Sửa environment variable hoặc command line để exfiltrate secret.
- Tạo debug/heap dump từ process đang giữ token.
- Thay AS endpoint hoặc DNS config.
- Sửa pipeline để đọc environment variables.
- Thay policy bundle hoặc database migration.

Vì vậy inventory không nên chỉ dựa trên danh sách IAM actions. Cần ghi **quyền điều khiển workload, code, config và execution context**.

### 23.2. Human access và workload access

Tách:

- Human identity: engineer, operator, DBA, auditor, incident responder.
- Workload identity: AS pod, RS service account, CI job, batch worker.
- External identity: partner client, federated workload, SaaS integration.

Mỗi loại có authentication, approval, lifetime và audit khác nhau. Không dùng shared human account hoặc long-lived static secret cho workload nếu có workload identity phù hợp.

## 24. Asset inventory theo môi trường và tenant

Một asset type có thể có nhiều instances:

```text
orders-rs-introspection-credential:
  dev
  staging
  production-ap-southeast
  production-eu-west

orders-token-store:
  tenant-blue
  tenant-red
  shared-system-records
```

Đừng ghi một dòng “Orders RS secret” nếu production và staging dùng credentials khác nhau hoặc nhiều region có version state khác nhau.

### 24.1. Environment isolation

Inventory cần thể hiện:

- Dev/test/prod có tách secret, key, issuer và token store không?
- Staging workload có thể đọc production secret không?
- CI job từ pull request không tin cậy có quyền nào?
- Backup/test fixture có chứa dữ liệu production?
- Local developer environment có dùng token thật không?
- Test AS có trust relationship hoặc network access tới production không?

### 24.2. Tenant isolation

Với multi-tenant AS/RS:

- Tenant-specific credentials có cần tách không?
- Một RS caller được introspect token của tenant nào?
- Token store key/index có tenant namespace không?
- Cache key có tenant/resource context phù hợp không?
- Audit có phân tách quyền đọc tenant data không?
- Backup/restore có thể trộn trạng thái tenant không?
- Support role có thể truy cập mọi tenant hay chỉ assigned tenant?

Không đưa tenant ID từ header không xác thực vào secret path hoặc authorization lookup. Tenant context phải được xác minh từ grant, client/resource registration hoặc trusted server-side mapping.

### 24.3. Region và disaster recovery

Một region DR có thể chứa:

- Secret version cũ.
- Client registration chưa sync.
- JWKS cũ.
- Token store snapshot trước revocation.
- Cache không được invalidated.
- KMS key version hoặc trust anchor khác.

Inventory phải ghi source-of-truth, replication mode, recovery owner, RPO/RTO và quy trình reconcile revocation sau restore.

## 25. Phân biệt primary asset với metadata và evidence

Không phải mọi dữ liệu đều có giá trị như bearer credential. Tuy nhiên, metadata có thể giúp attacker tìm, sử dụng hoặc khôi phục asset.

| Data | Vai trò | Handling |
|---|---|---|
| Raw AT/RT | Credential | Restricted, never log, secure transport/storage |
| HMAC digest | Lookup reference | Confidential/restricted tùy thiết kế, protect key separately |
| Token record ID | Internal reference | Access-controlled, avoid public exposure |
| Active verdict | Authorization decision copy | Protect integrity/freshness, bounded TTL |
| Client ID | Identifier, thường không phải secret | Protect integrity, limit enumeration where needed |
| Issuer URL | Trust metadata | Pin/allowlist trusted issuer |
| Scope string | Permission label | Protect policy mapping and grant calculation |
| Audit correlation ID | Evidence reference | Avoid embedding PII/token, access control |
| Metric labels | Aggregate telemetry | Bounded cardinality, no secret/PII |
| Secret alias/version | Key reference | Internal, avoid revealing unnecessary topology |

### 25.1. Metadata có thể hỗ trợ enumeration

Introspection endpoint không nên trả metadata cho caller không được phép. Ngay cả active:false/active:true cũng có thể tiết lộ token existence. AS cần xác thực caller và áp response privacy policy.

### 25.2. Digest và fingerprint không phải lúc nào cũng anonymous

Một fingerprint ổn định có thể liên kết nhiều sự kiện về cùng token. Nếu attacker có token candidates hoặc key, fingerprint có thể hỗ trợ correlation hoặc guessing. Chọn HMAC keyed digest nếu cần index token, giới hạn access và không đưa fingerprint vào public telemetry.

## 26. Những anti-pattern khi xác định tài sản

### 26.1. Chỉ liệt kê server và database

Hậu quả: bỏ sót bearer token, client secret, HMAC/KMS key, response metadata, process memory, CI/CD và backups. Hãy inventory theo **flow + data lifecycle**, không chỉ topology.

### 26.2. Gộp mọi token thành một asset

AT, RT, authorization code, ID token và RS introspection credential có semantics khác nhau. Hãy ghi riêng holder, verifier, audience, expiry, rotation và revocation.

### 26.3. Chỉ đánh dấu secret, bỏ qua integrity

JWKS public, AS endpoint, scope policy, client registration và tenant mapping có thể không bí mật nhưng nếu bị sửa sẽ gây trust/authorization failure.

### 26.4. Coi log và backup là out-of-scope

Raw AT/RT, Authorization header, Basic header, token response hoặc introspection response có thể bị copy vào log, trace, support bundle và snapshot. Cần kiểm tra cả automated pipelines.

### 26.5. Ghi owner là “Platform” hoặc “Security”

Đây thường là quá chung. Ghi team/role cụ thể, accountable owner, custodian và escalation path.

### 26.6. Ghi control nhưng không có evidence

“Có encryption”, “có RBAC”, “có monitoring” chưa đủ. Inventory nên trỏ đến policy, test, audit hoặc evidence cụ thể.

### 26.7. Chỉ xét compromise, bỏ qua outage

Opaque-token RS phụ thuộc introspection. AS, token DB, KMS, secret manager, DNS và cache invalidation đều có thể là availability assets.

### 26.8. Đánh giá mọi asset bằng cùng một score

AT bị lộ và AS outage có impact khác nhau. Phân tích CIA, freshness, privacy, blast radius và recoverability thay vì một nhãn chung.

### 26.9. Coi hash là dữ liệu vô hại

Digest, token fingerprint và stable IDs vẫn có thể hỗ trợ correlation, enumeration hoặc lookup. Ghi rõ key dependency và access boundary.

### 26.10. Inventory không có lifecycle

Không ghi expiry, rotation, revoke, retention và deletion khiến asset cũ tiếp tục tồn tại trong backup, cache, key store hoặc client device.

## 27. Workshop asset identification: agenda và đầu ra

Một workshop 60–90 phút cho một OAuth resource domain có thể gồm:

| Thời gian | Hoạt động | Output |
|---:|---|---|
| 0–10 phút | Xác định scope, owners, clients/resources | Boundary và participant list |
| 10–25 phút | Vẽ authorization/token/introspection/revocation flows | Data-flow diagram |
| 25–40 phút | Liệt kê assets theo flow và lifecycle | Draft asset inventory |
| 40–55 phút | Gán owner, classification, C/I/A và dependencies | Asset metadata |
| 55–70 phút | Viết threat scenarios và blast radius | Top threat/impact list |
| 70–85 phút | Xác định gaps, evidence và actions | Control/evidence backlog |
| 85–90 phút | Confirm owner, due date và review date | Accepted inventory version |

Đầu ra cần bao gồm:

1. Sơ đồ actors/data flows/trust boundaries.
2. Asset inventory có IDs ổn định.
3. Classification và security objectives.
4. Owner/custodian/consumer/authority mapping.
5. Lifecycle, dependency và backup/DR notes.
6. Top risks/threat scenarios.
7. Control gaps và evidence links.
8. Action owner, due date và review trigger.

### 27.1. Ai nên tham gia?

- AS/Identity engineer.
- RS/API owner.
- Client/mobile/web owner nếu có client apps.
- Platform/cloud/secret manager/KMS owner.
- Database/Redis operator.
- Security architect/threat model facilitator.
- Privacy/data owner.
- SRE/on-call/incident response.
- CI/CD owner nếu deployment identity có quyền truy cập asset.

Không cần mọi người có mặt trong mọi phiên, nhưng người hiểu lifecycle và quyền truy cập phải xác nhận inventory của mình.

## 28. Từ inventory sang security architecture

Asset inventory là đầu vào, không phải security architecture hoàn chỉnh. Sau inventory, chuyển mỗi risk thành yêu cầu/control:

| Asset/risk | Security requirement | Control candidate | Evidence |
|---|---|---|---|
| AT bị lộ | Bearer token không xuất hiện trong telemetry | Header/body redaction, short TTL | Sentinel log/trace test |
| RT bị lộ | Reuse bị phát hiện và family bị revoke | Rotation, reuse detection | Replay integration test |
| RS secret bị lộ | Caller credential có blast radius hẹp | Per-RS credential, AS caller authorization | Cross-service deny test |
| Token store bị sửa | Unauthorized state change bị chặn/phát hiện | Least-privilege DB role, audit, integrity controls | DB role test |
| Cache stale | Revoked token bị từ chối trong SLA | Bounded positive TTL/invalidation | Revoke-to-denial test |
| HMAC key mất | Token lookup có recovery plan | Versioned key ring, backup/rewrap | Key rotation/recovery drill |
| Scope policy sai | Token không nhận quyền ngoài grant | Policy review, deny-by-default | Scope/audience negative tests |
| Tenant mapping sai | Không cross-tenant access | Server-side mapping, object authorization | Tenant isolation tests |
| AS outage | RS không fail-open | HA, timeout, bounded cache, fail closed | Chaos/fault injection |
| Audit bị sửa | Evidence đáng tin cậy | Append-only storage, RBAC | Tamper/access review |

### 28.1. Một asset có thể cần nhiều controls

Opaque AT cần:

- Confidentiality: secure storage, TLS, redaction.
- Integrity: token lookup/record integrity.
- Availability: AS/token store availability.
- Freshness: expiry/revocation/cache TTL.
- Accountability: issuance/revocation audit.

Không cố gắng tìm một control duy nhất cho mọi thuộc tính.

### 28.2. Control có thể tạo asset mới

Ví dụ, thêm cache để tăng availability tạo thêm:

- Cache key/fingerprint.
- Cached active verdict.
- Cache encryption key nếu cần.
- Invalidation event.
- Cache administration permission.

Thêm audit logging tạo log data, storage, retention policy và quyền truy cập. Mỗi control mới cần được đưa lại vào inventory nếu nó tạo dữ liệu/capability có giá trị.

## 29. Asset validation: kiểm tra inventory có đúng không

Inventory chỉ đáng tin nếu có thể kiểm chứng. Một số cách:

### 29.1. Data-flow walkthrough

Chọn một request thật trong môi trường test và lần theo:

1. Token được phát ở đâu?
2. Response đi qua proxy/logging nào?
3. Client lưu ở đâu?
4. Authorization header đi qua gateway nào?
5. RS process/cache giữ dữ liệu gì?
6. Introspection request gửi raw token/credential đến endpoint nào?
7. AS đọc token/grant record và key nào?
8. Audit/metrics/traces ghi những trường gì?

### 29.2. Access review

- Kiểm tra workload IAM.
- Kiểm tra AS client registrations.
- Kiểm tra database roles và Redis ACL.
- Kiểm tra secret manager policies.
- Kiểm tra KMS key policies.
- Kiểm tra human break-glass access.
- Kiểm tra CI/CD environment protection.

### 29.3. Telemetry sentinel

Dùng test-only token và test-only client secret có marker rõ để kiểm tra:

- Không xuất hiện trong application logs.
- Không xuất hiện trong gateway/proxy logs.
- Không xuất hiện trong traces/APM.
- Không xuất hiện trong metrics labels.
- Không xuất hiện trong CI output/artifacts.

Marker phải là credential giả trong môi trường test, không lấy token production làm sentinel.

### 29.4. Backup/restore validation

- Restore vào isolated environment.
- Kiểm tra token/grant records.
- Reconcile revocation events sau snapshot.
- Kiểm tra key version/ciphertext mapping.
- Kiểm tra audit evidence và retention.
- Xác nhận revoked token không được active lại.

## 30. Asset inventory review triggers

Không chỉ review theo lịch; cần cập nhật khi có thay đổi:

- Thêm OAuth client hoặc partner.
- Thêm API/resource/audience.
- Thay scope hoặc consent policy.
- Thay grant type hoặc refresh token behavior.
- Thêm opaque/JWT dual-validation path.
- Thêm introspection cache hoặc distributed cache.
- Rotate/revoke signing, HMAC, DPoP, mTLS hoặc KMS key.
- Thay AS/RS endpoint, DNS, gateway hoặc service mesh.
- Thay secret manager, database, Redis hoặc backup platform.
- Thêm tenant/region/DR site.
- Thay logging/APM/analytics vendor.
- Thêm CI/CD identity hoặc deployment privilege.
- Có incident, audit finding hoặc policy exception.

Mỗi review cần ghi người thực hiện, ngày, version và assets đã thay đổi.

## 31. Checklist thực hành: đã xác định đủ tài sản chưa?

### Scope và flows

1. Đã xác định AS, RS, clients, resources, tenants và environments.
2. Đã vẽ authorization, token, refresh, introspection và revocation flows.
3. Đã đánh dấu trust boundaries và nơi TLS terminate.
4. Đã inventory batch jobs, gateway, downstream và partner integrations.

### Credentials và data

5. AT, RT, authorization code và client credentials được ghi riêng.
6. RS introspection credential được tách khỏi user AT.
7. Token/grant/session/revocation state được inventory.
8. Scope, audience, consent, client/resource registration được ghi.
9. Identity/tenant mapping và introspection metadata được phân loại.
10. HMAC, signing, encryption, DPoP, mTLS và KMS keys được ghi theo purpose.

### Storage và data lifecycle

11. Có vị trí at-rest, in-transit và in-use.
12. Có log, trace, metric, crash dump, support bundle và CI artifact copies.
13. Có backup/replica/snapshot và restore behavior.
14. Có cache key, verdict, TTL, invalidation và eviction policy.
15. Có derived data/fingerprint/digest và key dependencies.

### Ownership và access

16. Mỗi asset có business/data owner.
17. Mỗi asset có technical custodian.
18. Consumers và authority/verifier được xác định.
19. Human/workload/external identities được phân biệt.
20. Có access matrix và indirect capability paths.
21. Có least privilege cho RS introspection caller.
22. Có tenant/environment/region isolation review.

### Classification và risk

23. Có classification và handling requirements.
24. Đánh giá C/I/A cùng authenticity, privacy, accountability, freshness.
25. Có impact, likelihood, exposure và blast radius.
26. Crown jewels và supporting assets được phân biệt.
27. Có threat scenarios cho asset quan trọng.
28. Có residual risk owner và remediation plan.

### Lifecycle và evidence

29. Có issuance/provisioning, rotation, revocation, expiry, retention, deletion.
30. Có dependency graph và key/service recovery plan.
31. Có evidence: IAM review, tests, audit, metrics, restore drills.
32. Có review triggers và next review date.
33. Inventory không chứa raw tokens, passwords hoặc private key material.

## 32. Kết luận

**Xác định tài sản bảo vệ là bước đầu của thiết kế token security**, vì mọi threat model, control và recovery plan đều cần biết điều gì đang có giá trị và cần giữ thuộc tính nào. Với OAuth 2.0 opaque token, tài sản không dừng ở chuỗi access token. Cần nhận diện refresh token, authorization code, client credential, RS introspection credential, token/grant state, scope/audience policy, HMAC/KMS/PKI keys, identity/tenant mapping, introspection cache, AS endpoint/config, audit logs, telemetry, CI/CD identity và backups.

Một inventory có ích phải mô tả **asset instance, owner, custodian, consumers, authority, classification, location, data flow, access policy, lifecycle, dependencies, backup/retention, threats, controls và evidence**. Vẽ flow và trust boundaries giúp tìm bản sao của credential trong client, network, gateway, process memory, cache, log và backup. Phân tích CIA cùng authenticity, privacy, accountability và freshness giúp tránh lỗi chỉ bảo vệ confidentiality trong khi bỏ quên policy integrity hoặc revocation freshness.

Cuối cùng, inventory phải được xác minh bằng walkthrough, access review, sentinel tests, restore drills và review triggers. Khi một control mới tạo cache, key, log hoặc capability mới, hãy cập nhật inventory. **Tài sản được xác định đúng và có owner rõ ràng** sẽ giúp nhóm thiết kế ưu tiên controls theo blast radius và business impact, thay vì chọn giải pháp dựa trên token format hoặc component name.

## 33. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles, grants, authorization code, access/refresh tokens và token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer credential semantics, token presentation và security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation endpoint và token/grant lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS authorization, introspection metadata, active state và privacy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS credentials và certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof-of-possession key và sender-constrained tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth threat mitigation và current security practices.
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): asset, threat, trust boundary và risk analysis.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret inventory, access, rotation, storage và incident response.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log data minimization, sensitive data exclusion và access controls.
- [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): key/data storage and cryptographic controls.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): likelihood, impact và risk assessment.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, audit, identification, contingency planning và system integrity controls.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle và management.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): privacy risk identification và data processing context.
