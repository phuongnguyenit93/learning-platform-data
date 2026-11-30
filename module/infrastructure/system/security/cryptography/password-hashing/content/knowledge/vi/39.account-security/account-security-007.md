# Service account: bảo vệ danh tính và credential của tài khoản máy

## 1. Service account là gì?

**Service account** là danh tính được cấp cho một ứng dụng, tiến trình nền, workload, agent, job hoặc thành phần hạ tầng để nó có thể xác thực với một hệ thống khác và thực hiện công việc được giao. Khác với tài khoản người dùng, service account thường được sử dụng **tự động, không có người ngồi nhập mật khẩu ở mỗi lần chạy**.

Ví dụ:

- Một backend gọi dịch vụ thanh toán;
- Một worker đọc message từ queue và ghi kết quả vào database;
- Một cron job tạo báo cáo và lưu vào object storage;
- Một workload Kubernetes gọi API nội bộ;
- Một CI/CD runner triển khai ứng dụng;
- Một agent giám sát gửi metric tới hệ thống monitoring.

Bài **“Service account”** thuộc chương **Account security** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp hiểu cách lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Trong bối cảnh này, service account là một trường hợp quan trọng của **credential lifecycle**: hệ thống phải biết danh tính nào đang kết nối, credential nào được dùng, credential được xác minh ra sao, ai sở hữu nó, nó được cấp quyền gì và khi nào cần thu hồi.

> **Nguyên tắc:** Mỗi workload có danh tính riêng, quyền tối thiểu và credential có vòng đời rõ ràng. Ưu tiên danh tính workload/federation và credential ngắn hạn; nếu bắt buộc dùng secret tĩnh, tạo secret ngẫu nhiên có entropy cao, lưu và phân phối qua secret manager, giới hạn phạm vi và xoay vòng có kiểm soát.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **human account**, **service account**, **service principal**, **workload identity** và **API client**.
2. Chọn giữa workload identity/federation, OAuth client credentials, mTLS, API key và password dựa trên môi trường triển khai.
3. Phân biệt password KDF dành cho mật khẩu con người với cách lưu **token ngẫu nhiên có entropy cao**.
4. Tạo và xác minh API key an toàn; không lưu plaintext token và so sánh digest theo cách phù hợp.
5. Thiết kế schema credential, secret storage, quyền truy cập và audit cho service identity.
6. Quản lý provision, rotation, overlap, revocation, expiration và decommission.
7. Bảo vệ credential trong CI/CD, container, Kubernetes, log, trace và message queue.
8. Phòng credential stuffing, secret leakage, privilege escalation, replay và lateral movement.
9. Xây dựng kiểm thử, giám sát và runbook xử lý khi service account bị lộ.

## 2. Phân biệt tài khoản người dùng và tài khoản dịch vụ

| Đặc điểm | Human account | Service account |
| --- | --- | --- |
| Chủ thể | Một người | Một ứng dụng, workload, job hoặc thành phần máy |
| Cách đăng nhập | Người dùng tương tác | Tự động qua protocol/API |
| Credential thường gặp | Password, passkey, MFA authenticator | Workload identity, certificate, OAuth client credential, API token, private key |
| Độ dài phiên | Theo phiên làm việc | Theo job, workload hoặc policy máy |
| Vòng đời | Joiner/mover/leaver | Provision/deploy/rotate/revoke/decommission |
| Quyền | Theo vai trò của người | Theo đúng tác vụ và resource cần truy cập |
| Phục hồi | Self-service/account recovery | Re-provision, rotate hoặc cấp lại identity qua owner |
| Giám sát | Login, MFA, hành vi người dùng | Workload, issuer, audience, source, scope và hành vi máy |

Không nên tạo một tài khoản người dùng chung tên `admin` rồi nhúng mật khẩu vào nhiều service để dùng như service account. Khi nhiều workload chia sẻ cùng một credential, log không thể xác định chính xác workload nào đã hành động, thu hồi một workload sẽ ảnh hưởng tất cả và secret bị lộ ở một nơi có thể mở rộng sang nhiều hệ thống.

### 2.1. Service account không phải một mật khẩu dùng chung

Một service account cần có:

- **Danh tính duy nhất:** ví dụ `orders-worker-prod`, không dùng chung với `billing-api-prod`.
- **Owner rõ ràng:** team chịu trách nhiệm, kênh liên hệ, ứng dụng và mục đích.
- **Environment tách biệt:** dev, staging, production có identity/credential khác nhau.
- **Quyền cụ thể:** chỉ resource và operation cần thiết.
- **Credential riêng:** không copy cùng secret giữa các môi trường hoặc workload không liên quan.
- **Vòng đời:** ngày tạo, expiration, lần dùng gần nhất, rotation/revocation state.

### 2.2. Service account, service principal và workload identity

Các nền tảng dùng tên khác nhau:

- **Service account:** danh tính máy trong ứng dụng, hệ điều hành, cloud hoặc Kubernetes.
- **Service principal/client:** đại diện một ứng dụng trong hệ thống identity/OAuth.
- **Workload identity:** danh tính được cấp cho workload đang chạy, thường được chứng minh bằng token/certificate do platform phát hành.
- **Machine identity:** thuật ngữ rộng cho danh tính của máy, service, thiết bị hoặc workload.

Tên gọi không quan trọng bằng các câu hỏi: **ai phát hành identity, ai chứng minh identity, credential có thể bị đánh cắp ở đâu và server dựa vào claim nào để cấp quyền?**

## 3. Chọn phương thức xác thực cho workload

Không phải service account nào cũng nên có password. Với workload hiện đại, có những phương thức tránh lưu secret dài hạn trong ứng dụng.

| Phương thức | Cách hoạt động | Phù hợp khi | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| **Workload identity/federation** | Platform cấp identity/token ngắn hạn dựa trên workload/runtime | Cloud, Kubernetes, CI/CD hỗ trợ federation | Issuer, subject, audience, trust policy, TTL và token audience |
| **OAuth 2.0 client credentials** | Client dùng credential để xin access token theo scope | Service-to-service API | Client authentication, scope, audience, expiry và rotation |
| **mTLS** | Hai đầu xác minh certificate trong TLS handshake | Hạ tầng nội bộ, service mesh, hệ thống cần mutual authentication | Private key, CA, certificate expiry, SAN/identity mapping |
| **API key/bearer token** | Client gửi secret token trong header | Tích hợp đơn giản hoặc API chưa có federation | Entropy, storage, scope, expiry, TLS, rate limit và revoke |
| **Service password** | Workload gửi username/password tới auth endpoint | Hệ thống legacy hoặc protocol buộc dùng password | Password ngẫu nhiên, KDF nếu entropy thấp, secret manager, rotation |
| **Asymmetric client assertion** | Workload ký assertion bằng private key; server xác minh public key | OAuth client hoặc hệ thống hỗ trợ signed authentication | Private key storage, algorithm allowlist, audience, expiry, key rotation |

### 3.1. Ưu tiên credential ngắn hạn khi nền tảng hỗ trợ

Nếu workload có thể lấy token ngắn hạn từ cloud metadata service, Kubernetes projected service account token, SPIFFE/SPIRE hoặc cơ chế federation của CI/CD, hãy cân nhắc phương án này trước khi tạo một API key sống nhiều năm.

Lợi ích:

- Secret không cần nằm lâu trong source code hoặc config;
- Token có thời hạn ngắn, giới hạn audience và scope;
- Credential có thể được cấp theo workload identity đang chạy;
- Thu hồi hoặc thay đổi trust policy có thể giảm phạm vi ảnh hưởng;
- Không cần một người vận hành copy secret thủ công tới nhiều nơi.

**Token ngắn hạn không tự động an toàn.** Nếu attacker chiếm workload đang chạy, họ có thể lấy token hoặc gọi API bằng quyền của workload. Cần bảo vệ runtime, giới hạn TTL/scope, kiểm tra audience và giám sát hành vi.

### 3.2. Khi nào vẫn cần static secret?

Một dịch vụ bên thứ ba có thể chỉ hỗ trợ API key; một hệ thống cũ có thể chỉ nhận password; một môi trường on-prem chưa có federation. Khi đó:

1. Sinh secret bằng CSPRNG với entropy cao;
2. Gắn secret với một identity và scope cụ thể;
3. Chỉ lưu secret trong secret manager hoặc kho credential được phê duyệt;
4. Nếu server cần xác minh bearer token, lưu verifier digest/HMAC thay vì plaintext;
5. Có expiration, rotation, revoke và owner;
6. Không ghi secret vào repo, image, log, ticket hoặc tài liệu.

## 4. Service account password khác API token như thế nào?

Hai loại secret có thể đều là chuỗi ký tự, nhưng threat model và cách lưu có thể khác.

### 4.1. Password do con người đặt

Password do con người chọn thường có **entropy thấp hơn đáng kể** so với chuỗi ngẫu nhiên dài. Nếu DB bị đánh cắp, attacker có thể thử từ điển và biến thể. Vì vậy cần password KDF chuyên dụng:

- Ưu tiên **Argon2id** khi thư viện và môi trường hỗ trợ;
- **scrypt** là lựa chọn memory-hard phù hợp khi được phê duyệt;
- **bcrypt** có thể dùng cho hệ thống tương thích legacy, lưu ý giới hạn input 72 byte và behavior của thư viện;
- **PBKDF2** có thể cần trong môi trường có yêu cầu tương thích/tuân thủ cụ thể, với PRF và iterations theo policy.

Mỗi verifier có salt ngẫu nhiên riêng, tham số cost được lưu cùng record/encoded format và được benchmark trên hạ tầng thực.

### 4.2. API token hoặc client secret ngẫu nhiên

API token nên được sinh từ **nguồn ngẫu nhiên mật mã**, có entropy cao, ví dụ 32 byte ngẫu nhiên. Với token 256-bit được tạo đúng, tấn công dò đoán không gian token không giống tấn công password con người. Server thường có thể lưu **SHA-256 digest** hoặc **HMAC-SHA-256** của secret token thay vì dùng Argon2id/bcrypt.

Lý do:

- Token ngẫu nhiên đủ entropy nên không cần KDF chậm để bù cho thói quen chọn mật khẩu;
- Mỗi request có thể cần kiểm tra token; KDF memory-hard trên mọi API request gây tốn CPU/RAM và tạo nguy cơ DoS;
- Digest/HMAC vẫn cho phép so khớp token mà server không lưu plaintext;
- HMAC có thể bổ sung bảo vệ khi DB bị đọc nhưng key HMAC nằm trong KMS/secret manager tách biệt.

**Không áp dụng quy tắc này cho password do con người tự chọn.** Nếu secret có thể đoán được, ngắn hoặc được tái sử dụng, phải xem nó như password và dùng password KDF theo policy.

### 4.3. Bảng chọn cách lưu

| Credential | Nguồn entropy | Cách lưu verifier thường phù hợp | Vì sao |
| --- | --- | --- | --- |
| Human password | Người dùng tự chọn | Argon2id/scrypt/bcrypt/PBKDF2 theo policy | Cần chống dò đoán offline |
| Password service legacy do người đặt | Thường thấp/không chắc chắn | Password KDF như credential người dùng | Không được giả định là random |
| API key random 256-bit | CSPRNG | SHA-256 digest hoặc HMAC-SHA-256 | Entropy cao; kiểm tra nhanh |
| OAuth client secret random | CSPRNG từ authorization server | Hash/HMAC verifier theo thiết kế server | Không cần lưu plaintext nếu server chỉ cần verify |
| Private key mTLS/signing | Key pair bất đối xứng | Không lưu private key như password hash; giữ trong HSM/secret manager | Cần dùng key để ký/handshake, không phải so sánh password |
| Short-lived workload token | Issuer tin cậy | Verify chữ ký/issuer/audience/expiry theo protocol | Token có claims và chữ ký, không phải password verifier |

## 5. Sinh API token có entropy cao

Một API key nên có phần **public identifier/prefix** và phần **secret ngẫu nhiên**:

```text
key-id.secret-value
```

Ví dụ minh họa cấu trúc, không phải credential thật:

```text
svc_live_<public-prefix>.<high-entropy-secret>
```

- Prefix giúp tìm đúng record mà không cần scan toàn bộ bảng;
- Secret là phần bearer credential cần bảo vệ;
- Prefix không được xem là bí mật hoặc dùng làm bằng chứng xác thực;
- Mỗi key gắn một service principal, scope, environment và expiration;
- Không chứa email/password hay dữ liệu dễ đoán trong secret.

### 5.1. Ví dụ Python tạo token và digest

```python
import hashlib
import secrets


def issue_api_secret() -> tuple[str, bytes]:
    # 32 byte từ CSPRNG = 256 bit entropy trước encoding.
    secret = secrets.token_urlsafe(32)
    verifier = hashlib.sha256(secret.encode("ascii")).digest()
    return secret, verifier


secret_once, verifier_digest = issue_api_secret()

# Lưu verifier_digest vào credential store.
# Chỉ trả secret_once cho quy trình cấp credential một lần.
# Không log, không ghi plaintext secret vào DB.
```

Đây là ví dụ cho **token ngẫu nhiên có entropy cao**. Nó không phải cách lưu password do con người tự đặt. Trong ứng dụng thật, token còn cần prefix/key ID, scope, owner, expiration, status và audit; secret chỉ được hiển thị/chuyển tới secret manager đúng một lần qua kênh an toàn.

### 5.2. Xác minh token với digest

```python
import hashlib
import hmac


def verify_api_secret(candidate: str, stored_digest: bytes) -> bool:
    candidate_digest = hashlib.sha256(candidate.encode("ascii")).digest()
    return hmac.compare_digest(candidate_digest, stored_digest)
```

`hmac.compare_digest` hỗ trợ so sánh digest theo cách giảm rò rỉ timing so với so sánh chuỗi thông thường. Hệ thống vẫn phải xử lý input malformed, độ dài, lookup prefix, rate limit và phản hồi lỗi an toàn.

### 5.3. Khi nào dùng HMAC thay SHA-256?

Nếu chỉ lưu SHA-256 của một token ngẫu nhiên 256-bit, attacker có DB vẫn phải đoán một giá trị có entropy rất cao. HMAC thêm một khóa bí mật tách khỏi DB:

```python
import hashlib
import hmac


def token_verifier(secret: str, verifier_key: bytes) -> bytes:
    return hmac.new(
        verifier_key,
        secret.encode("ascii"),
        hashlib.sha256,
    ).digest()
```

**Verifier key** phải ở KMS/HSM hoặc secret manager, không nằm trong cùng DB backup. Record cần lưu **key version/ID không bí mật** để biết dùng khóa nào xác minh. Rotation HMAC key cần hỗ trợ key cũ trong thời gian overlap hoặc buộc cấp lại token; không hủy key cũ trước khi token phụ thuộc nó đã được xử lý.

HMAC không thay thế entropy. Nếu token ngắn/yếu, HMAC có thể hạn chế khả năng kiểm tra offline khi DB-only compromise, nhưng server compromise hoặc key compromise vẫn có thể làm lộ secret. Hãy sinh token đủ ngẫu nhiên ngay từ đầu.

## 6. Nếu service account bắt buộc dùng password

Một số hệ thống legacy dùng `username/password` cho kết nối database, SMTP, LDAP hoặc API nội bộ. Khi không thể thay ngay, áp dụng các biện pháp:

1. Password do hệ thống sinh bằng CSPRNG, dài và không tái sử dụng;
2. Credential riêng cho từng workload/environment;
3. Lưu trong secret manager, không nhúng vào source code, container image hoặc file cấu hình được commit;
4. Nếu hệ thống nhận password và lưu verifier, dùng password KDF phù hợp; nếu chỉ lưu client-side để kết nối, cần quản lý secret như bearer credential và mã hóa at rest;
5. Tắt interactive login/shell nếu không cần;
6. Hạn chế quyền DB/API và network source;
7. Xoay vòng theo lịch hoặc khi có sự kiện compromise;
8. Có thời hạn chuyển sang workload identity hoặc credential ngắn hạn.

**Phân biệt hai phía:** Service client thường cần secret gốc để gửi tới server, nên không thể chỉ giữ hash nếu nó phải chứng minh bằng password protocol. Client cần lấy secret từ secret manager khi runtime. Server, nếu tự xác minh password, lưu password verifier theo KDF. Đừng nhầm **mã hóa secret phía client để sử dụng lại** với **password hashing phía server**.

### 6.1. Không dùng human password của nhân viên cho workload

Không gắn service account vào mật khẩu của một nhân viên hoặc tài khoản admin. Khi nhân viên nghỉ việc, đổi mật khẩu hoặc bị khóa, workload có thể ngừng hoạt động; ngược lại, secret có thể tồn tại sau khi nhân viên không còn trách nhiệm. Tạo danh tính máy độc lập, owner là team/service và credential lifecycle riêng.

## 7. Thiết kế dữ liệu cho service principal và credentials

Nên tách **danh tính workload** khỏi **các credential** của nó. Một service có thể có hai API key luân phiên, nhiều certificate hoặc nhiều credential version cùng lúc.

### 7.1. Mô hình quan hệ minh họa

```sql
CREATE TABLE service_principals (
    principal_id UUID PRIMARY KEY,
    principal_name TEXT NOT NULL UNIQUE,
    owner_team TEXT NOT NULL,
    environment TEXT NOT NULL,
    purpose TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('active', 'suspended', 'retired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE service_credentials (
    credential_id UUID PRIMARY KEY,
    principal_id UUID NOT NULL
        REFERENCES service_principals(principal_id),
    credential_type TEXT NOT NULL
        CHECK (credential_type IN (
            'api_token', 'client_secret', 'mtls_certificate',
            'public_key', 'workload_federation'
        )),
    public_prefix TEXT,
    verifier_digest BYTEA,
    verifier_key_id TEXT,
    public_key_fingerprint TEXT,
    issuer TEXT,
    subject TEXT,
    audience TEXT,
    scopes TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    not_before TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,
    credential_revision BIGINT NOT NULL DEFAULT 1
);
```

Đây là schema minh họa, cần điều chỉnh theo DB và protocol thực tế. Với từng `credential_type`, ứng dụng cần constraint kiểm tra trường bắt buộc: API token phải có prefix và verifier digest; mTLS/public key phải có fingerprint/key metadata; workload federation phải ràng buộc issuer, subject, audience. **Không lưu private key hoặc plaintext client secret trong bảng này.**

### 7.2. Metadata nên quản lý

| Field/thuộc tính | Mục đích |
| --- | --- |
| `principal_id` | Danh tính máy ổn định |
| `owner_team` | Team chịu trách nhiệm |
| `environment` | Tách dev/staging/prod |
| `credential_id` | ID của từng key/certificate/secret |
| `public_prefix` | Lookup token mà không lộ phần secret |
| `verifier_digest` | Digest/HMAC của token ngẫu nhiên |
| `verifier_key_id` | Phiên bản HMAC key nếu dùng |
| `scopes` | Quyền được cấp |
| `not_before/expires_at` | Cửa sổ hiệu lực |
| `revoked_at` | Thời điểm thu hồi |
| `last_used_at` | Phát hiện credential không còn dùng |
| `credential_revision` | CAS khi rotate/revoke |

Không đưa token plaintext, password, private key hoặc HMAC key vào audit metadata. `last_used_at` và metrics nên tránh làm lộ dữ liệu cá nhân không cần thiết.

### 7.3. Một principal, nhiều credential có overlap

Trong rotation, principal có thể tạm thời có:

- Credential A đang được workload dùng;
- Credential B mới được cấp và đang rollout;
- Credential A sẽ hết hiệu lực sau khi xác nhận B hoạt động.

Điều này cho phép zero-downtime rotation, nhưng overlap phải **ngắn, có deadline và được audit**. Không để hàng chục key cũ cùng active vô thời hạn.

## 8. Lưu và phân phối secret an toàn

### 8.1. Secret manager/Vault/KMS

Secret manager giúp:

- Phân quyền theo workload identity;
- Phát hành secret theo environment/scope;
- Version hóa và audit việc đọc secret;
- Rotation/revoke và hạn chế truy cập người dùng;
- Cung cấp secret runtime thay vì nhúng vào image;
- Tách quyền đọc secret khỏi quyền deploy hoặc đọc log.

Secret manager **không tự động giải quyết mọi rủi ro**. Nếu workload bị chiếm quyền, attacker có thể gọi API lấy secret bằng quyền của workload. Cần giới hạn identity, network, TTL, secret scope, runtime và audit.

### 8.2. Tránh hard-code và commit secret

Không đặt API key/password trong:

- Source code, Git commit, pull request hoặc issue;
- Dockerfile, image layer, build argument hoặc artifact;
- File `.env` được commit hoặc đồng bộ cloud drive;
- Helm values, Terraform state hoặc CI variable không được bảo vệ;
- Command-line argument có thể xuất hiện trong process list/log;
- Shell history, notebook, debug output, crash report;
- URL query string hoặc HTTP header bị log toàn bộ.

Nếu secret đã commit vào Git, **xóa file hoặc sửa commit không thu hồi secret**. Cần revoke/rotate credential ngay, sau đó xử lý history/cache/artifacts theo incident policy.

### 8.3. Environment variable không phải secret manager

Environment variable có thể tiện để inject secret vào process, nhưng secret có thể bị lộ qua process inspection, crash dump, debug endpoints, child process inheritance hoặc cấu hình deployment. Nếu dùng:

- Giới hạn quyền đọc process và host;
- Không bật debug/config dump có chứa env;
- Không truyền secret qua command line;
- Ưu tiên mounted secret file hoặc SDK lấy secret theo workload identity khi phù hợp;
- Rotate và restart/reload workload theo quy trình có kiểm soát.

### 8.4. Kubernetes

Khi chạy trên Kubernetes:

- Dùng **projected service account token** có audience và expiration phù hợp khi workload identity hỗ trợ;
- Tắt auto-mount service account token cho Pod không cần gọi Kubernetes API;
- Không dùng một Kubernetes service account quyền cluster-admin cho mọi namespace;
- Giới hạn RBAC theo namespace/resource/verb;
- Bảo vệ Kubernetes Secret bằng encryption at rest cho etcd và RBAC tối thiểu;
- Không coi base64 trong manifest là mã hóa;
- Tránh ghi Secret vào Helm chart, Git hoặc Pod logs;
- Dùng CSI driver/external secret integration theo policy, đồng thời bảo vệ quyền đọc nguồn secret;
- Khi Pod/service account bị compromise, thu hồi token, rotate secret liên quan và kiểm tra lateral movement.

## 9. OAuth 2.0 client credentials và token ngắn hạn

Với service-to-service API, OAuth 2.0 **client credentials grant** là một phương án phổ biến cho confidential client. Workload xác thực với authorization server bằng client secret, private key hoặc phương thức được hỗ trợ, rồi nhận access token có scope/audience/expiry.

### 9.1. Luồng tổng quát

```mermaid
sequenceDiagram
    participant W as Workload A
    participant AS as Authorization Server
    participant API as Resource API B
    W->>AS: Client authentication + token request
    AS->>AS: Verify client identity and policy
    AS-->>W: Short-lived access token (scope, audience, expiry)
    W->>API: HTTPS request + Bearer token
    API->>API: Verify issuer, signature, audience, expiry, scope
    API-->>W: Authorized response
```

### 9.2. Claims cần kiểm tra

Nếu access token là JWT, resource server cần kiểm tra:

- Chữ ký bằng key thuộc issuer tin cậy;
- `iss` (issuer) đúng;
- `aud` (audience) dành cho API này;
- `exp` và `nbf` trong cửa sổ thời gian cho phép;
- `sub` hoặc client identity được ánh xạ đúng;
- Scope/role đủ cho operation;
- `kid` chỉ chọn key thuộc key set tin cậy;
- Thuật toán chữ ký thuộc allowlist; không tin `alg` tùy ý từ token.

Nếu dùng opaque token, resource server có thể introspect qua authorization server theo protocol. Token bearer bị đánh cắp vẫn có thể bị replay trong thời hạn; TLS, TTL ngắn, audience restriction và sender-constrained tokens (ví dụ mTLS/DPoP khi hệ thống hỗ trợ) giúp giảm rủi ro.

### 9.3. Client secret không phải access token

**Client secret** dùng để chứng minh client với authorization server; **access token** cho phép gọi resource API. Không dùng client secret làm bearer token gọi mọi API. Cấp token với scope/audience tối thiểu và thời hạn ngắn.

### 9.4. Workload federation

Thay vì cấp static client secret, authorization server có thể tin một identity provider/workload issuer đã được cấu hình. Workload chứng minh các claim như issuer, subject, audience, namespace, service account hoặc job identity để đổi lấy access token.

Trust policy cần ràng buộc **đúng issuer + subject + audience**, không chỉ tin mọi token do một issuer phát hành. Nếu claim quá rộng, một workload không liên quan trong cùng cluster/CI tenant có thể giả danh identity được phép.

## 10. mTLS và certificate cho service account

Với mTLS, mỗi workload có certificate và private key riêng. Trong handshake TLS, client chứng minh sở hữu private key tương ứng với certificate; server kiểm tra chain/issuer, validity, revocation và ánh xạ SAN/identity tới service principal.

### 10.1. Quy tắc quản lý certificate

- Private key được sinh và giữ trong HSM/TPM/secret manager hoặc runtime được bảo vệ theo threat model;
- Không lưu private key plaintext trong DB, repo hoặc container image;
- Certificate có SAN/identity mapping rõ, không dùng một wildcard identity cho mọi service;
- CA/trust bundle được quản lý và cập nhật an toàn;
- Certificate có thời hạn hữu hạn và quy trình renew tự động;
- Khi workload bị thu hồi, certificate/revocation state và trust mapping phải được cập nhật;
- Kiểm tra hostname/identity; không tắt TLS verification để “fix” lỗi kết nối.

### 10.2. Certificate không phải password hash

Private key dùng để ký/chứng minh quyền sở hữu, nên server cần public key/certificate và cơ chế xác minh chữ ký/handshake. Không chạy Argon2id trên private key rồi kỳ vọng có thể sử dụng nó để ký. **Password KDF, token digest và asymmetric key management là ba cách xử lý credential khác nhau.**

## 11. Least privilege và phạm vi quyền

Service account thường chạy tự động và có thể hoạt động liên tục. Nếu được cấp quyền quá rộng, một credential bị lộ có thể cho attacker di chuyển ngang qua nhiều hệ thống.

### 11.1. Cấp quyền theo tác vụ

Ví dụ:

| Service principal | Công việc | Quyền nên có | Không nên có |
| --- | --- | --- | --- |
| `orders-worker-prod` | Đọc queue đơn hàng, ghi kết quả | Consume queue cụ thể, ghi một schema | Quản lý user, đọc mọi DB |
| `report-job-prod` | Tạo báo cáo | Read-only trên bảng được phép, write vào bucket report | Ghi dữ liệu tài chính gốc |
| `billing-api-prod` | Gọi payment provider | Secret/token của payment scope, network egress cần thiết | Quyền admin cluster |
| `deploy-runner-staging` | Deploy staging | Deploy namespace staging | Đọc secret production |
| `metrics-agent-prod` | Gửi metrics | Write metrics endpoint | Đọc credential DB |

### 11.2. Tách environment và tenant

Một key dev không được gọi production API. Một service account của tenant A không được đọc dữ liệu tenant B chỉ vì hai tenant dùng chung API. Cần ràng buộc:

- Environment (dev/staging/prod);
- Tenant/account/project;
- Audience/resource server;
- Scope/role và action;
- Network/cluster/workload identity;
- Expiry và risk policy.

### 11.3. Không dùng quyền của service account làm quyền con người

Nếu developer cần truy cập production, dùng danh tính người, MFA, approval/JIT access và audit. Không mượn service account có quyền cao vì “script đã có key”. Service account không được trở thành tài khoản admin ẩn dùng chung cho thao tác thủ công.

## 12. Provisioning và vòng đời service identity

### 12.1. Trước khi tạo identity

Ghi rõ:

1. Tên service principal duy nhất;
2. Owner/team và người thay thế khi owner rời dự án;
3. Mục đích kỹ thuật và resource cần truy cập;
4. Environment/tenant;
5. Auth method và issuer;
6. Scope/role, network policy và audience;
7. Expiry/rotation policy;
8. Logging/audit và quy trình incident;
9. Cách decommission khi workload kết thúc.

Không tạo service account chỉ vì một ứng dụng muốn tránh quản lý user; identity phải có **mục đích và owner**.

### 12.2. Cấp credential

- Ưu tiên federation hoặc certificate/token ngắn hạn;
- Nếu dùng API key, sinh ngẫu nhiên bằng CSPRNG;
- Chỉ trả secret một lần qua quy trình an toàn;
- Lưu verifier ở server và secret ở nơi workload có quyền đọc;
- Đặt scope/expiry và credential ID;
- Kiểm tra authentication + authorization ngay sau khi cấp;
- Ghi audit metadata, không ghi secret.

### 12.3. Decommission

Khi service bị xóa hoặc thay thế:

- Disable/revoke principal và mọi credential;
- Thu hồi certificate, token, API key và trust binding;
- Xóa quyền IAM/RBAC, DB grants, queue permissions và network rules;
- Dọn secret manager versions theo retention;
- Tìm credential cũ trong repo, CI variables, image và backup;
- Kiểm tra log/audit cho hành vi sau thời điểm retire;
- Ghi nhận owner và bằng chứng decommission.

Chỉ xóa row service principal khỏi DB mà không thu hồi secret hoặc quyền ở hệ thống khác là **decommission chưa hoàn tất**.

## 13. Rotation không gây downtime

Rotation là thay credential cũ bằng credential mới. Với API key hoặc certificate, có thể dùng **overlap ngắn**:

1. Tạo credential B trong khi A vẫn còn hiệu lực;
2. Cấp B vào secret manager cho workload;
3. Deploy/reload workload để dùng B;
4. Xác nhận request thực tế đã xác thực bằng B;
5. Theo dõi lỗi và lượng dùng A/B;
6. Thu hồi A sau khi hết thời gian overlap được duyệt;
7. Xác nhận A bị từ chối và không còn workload phụ thuộc;
8. Cập nhật inventory/owner/rotation record.

### 13.1. Sơ đồ rotation

```mermaid
flowchart TD
    A["Credential A đang hoạt động"] --> B["Phát hành B và lưu secret manager"]
    B --> C["Deploy workload dùng B"]
    C --> D{"B xác thực thành công trên traffic thật?"}
    D -- "Chưa" --> E["Giữ A trong overlap có deadline; sửa rollout"]
    E --> C
    D -- "Rồi" --> F["Đo A không còn request hợp lệ"]
    F --> G["Revoke A"]
    G --> H["Test A bị từ chối, B vẫn hoạt động"]
    H --> I["Cập nhật inventory và audit"]
```

### 13.2. Overlap phải có giới hạn

Giữ A và B active vô thời hạn làm tăng số credential có thể bị đánh cắp. Đặt:

- Ngày bắt đầu và deadline overlap;
- Owner phê duyệt;
- Số lần dùng A sau khi deploy B;
- Cách xử lý workload offline/cron job lâu chạy;
- Alert nếu A tiếp tục được dùng sau deadline;
- Quy trình force revoke khi A bị compromise.

Nếu A bị lộ, **không giữ overlap để chờ rollout bình thường**. Cần incident response: revoke nhanh, cấp B qua kênh sạch, xác minh workload và đánh giá quyền đã bị sử dụng.

### 13.3. Rotation HMAC verifier key

Nếu API token được lưu bằng HMAC key K1, khi đổi sang K2:

- Record cần biết `verifier_key_id=K1`;
- Server có thể xác minh token cũ bằng K1 trong thời gian được phép;
- Token mới chỉ tạo bằng K2;
- Client nhận token mới và chuyển sang sử dụng;
- Thu hồi token cũ, sau đó retire K1 khi không còn verifier cần K1;
- Nếu K1 bị compromise, overlap thông thường có thể không phù hợp; cần đánh giá và buộc cấp lại token.

## 14. Revocation, expiry và token cache

Một service account bị thu hồi cần mất khả năng xác thực theo **guarantee được thiết kế**, không chỉ cập nhật trạng thái trong một DB mà các node không đọc.

### 14.1. Expiry và revocation khác nhau

- **Expiry:** credential tự hết hiệu lực sau một thời điểm.
- **Revocation:** credential bị vô hiệu trước thời điểm hết hạn vì compromise, owner request hoặc policy.
- **Suspension:** principal tạm ngưng; có thể giữ credential metadata để điều tra.
- **Retirement:** identity không còn được phép dùng, credentials và grants cần được thu hồi.

Access token JWT có thể tự xác minh chữ ký và `exp` mà không hỏi DB mỗi request. Vì vậy revocation tức thì thường cần denylist/introspection/epoch check hoặc TTL ngắn. Nếu chỉ chờ JWT hết hạn, phải nêu rõ **cửa sổ truy cập còn hiệu lực**.

### 14.2. Cache không được làm sống lại credential cũ

Nếu một API gateway cache kết quả xác thực hoặc service credential state:

- TTL phải phù hợp với rủi ro;
- Có invalidation/reconciliation khi revoke;
- Không cho event cũ ghi đè trạng thái mới;
- Kiểm tra epoch/revision hoặc trạng thái authoritative khi operation nhạy cảm;
- Có alert nếu credential bị revoke nhưng vẫn xuất hiện request thành công.

Không tuyên bố “revoke tức thì toàn hệ thống” nếu một số resource server chỉ kiểm tra JWT offline tới khi hết hạn.

## 15. Service account và luồng xác thực password

Nếu hệ thống vẫn dùng password cho service account, không được bỏ các nguyên tắc password hashing chỉ vì chủ thể là máy.

### 15.1. Server-side password verification

Một flow hợp lệ:

1. Service lấy password từ secret manager theo workload identity;
2. Gửi qua TLS tới endpoint xác thực đúng audience;
3. Server tìm credential record theo service principal;
4. Server verify bằng **stored KDF format/cost**;
5. Kiểm tra account status, scope, source policy và credential expiry;
6. Cấp token/connection context có TTL phù hợp;
7. Ghi audit metadata.

Nếu password là chuỗi random high entropy, có thể thiết kế nó như một machine secret/token và lưu verifier tương ứng. Nếu password do con người đặt hoặc entropy không chắc, dùng Argon2id/scrypt/bcrypt/PBKDF2 theo password policy. Không dùng SHA-256 trực tiếp cho human password chỉ vì nó thuộc service account.

### 15.2. Tắt interactive login nếu không cần

Service account không nên có khả năng đăng nhập web console, shell, SSH hoặc remote desktop theo mặc định. Tùy nền tảng:

- Tắt interactive login/shell;
- Không cấp mailbox hoặc recovery email của con người nếu không cần;
- Chặn password reset tự phục vụ kiểu người dùng;
- Giới hạn logon type, host, namespace hoặc network;
- Yêu cầu workload identity/step-up approval cho hành động quản trị;
- Có break-glass riêng cho vận hành, không tái sử dụng service credential.

### 15.3. Tránh MFA giả và bypass rộng

Máy không thể nhập OTP như người, nhưng điều đó không có nghĩa được bỏ toàn bộ kiểm soát bổ sung. Dùng **workload attestation, mTLS, signed client assertion, source policy, short-lived token và least privilege**. Nếu endpoint có `skip_mfa=true` cho service account, phải xác định identity/protocol cụ thể và giới hạn chính xác; không để client tùy ý tự khai báo loại account.

## 16. Bảo vệ service account trước tấn công

### 16.1. Credential leakage

Nguồn rò rỉ thường gặp:

- Git history, package registry và container image;
- CI/CD logs, build artifacts và deployment variables;
- Shell history, process arguments, debug dumps;
- Kubernetes manifests, etcd snapshot và Pod environment;
- APM/tracing/HTTP body/header logs;
- Ticket, chat, wiki và file chia sẻ;
- Backup, export, crash dump và local developer machine.

Nếu secret lộ, hành động đầu tiên là **revoke/rotate credential**, không chỉ xóa dòng log hoặc commit. Sau đó xác định quyền của principal và các tài nguyên có thể đã bị truy cập.

### 16.2. Credential stuffing và replay

Không tái sử dụng API key/password giữa các service hoặc môi trường. Nếu một key bị lộ, attacker sẽ thử ở nhiều endpoint. Dùng audience/scope riêng, token TTL, sender-constrained token khi phù hợp và phát hiện cùng credential xuất hiện từ vị trí/behavior bất thường.

### 16.3. Brute force và rate limiting

- Rate limit token/password authentication theo principal, source, endpoint và risk;
- Giới hạn KDF concurrency nếu password KDF được sử dụng;
- Theo dõi nhiều lần token prefix không hợp lệ;
- Không tạo account lockout dễ bị dùng để DoS một workload;
- Dùng backoff/challenge hoặc revoke policy theo risk;
- Phản hồi lỗi không tiết lộ secret, token prefix có hợp lệ hay identity có tồn tại.

### 16.4. Privilege escalation và lateral movement

Một worker chỉ cần consume queue nhưng nếu credential cho phép đọc toàn bộ database, attacker có thể mở rộng từ một workload sang cả hệ thống. Áp dụng scope hẹp, network egress allowlist, resource policy và tách service account theo workload.

## 17. Audit và observability

Log cần trả lời **service nào đã xác thực, dùng credential nào, truy cập resource gì và kết quả ra sao**, nhưng không được lưu secret.

### 17.1. Audit event gợi ý

| Event | Trường hữu ích | Không ghi |
| --- | --- | --- |
| `service_credential.issued` | principal ID, credential ID, type, owner, expiry | Plaintext key/password |
| `service_credential.used` | principal ID, credential ID, resource, scope, outcome, timestamp | Bearer token |
| `service_credential.rotated` | old/new credential IDs, actor/workload, overlap deadline | Old/new secret |
| `service_credential.revoked` | credential ID, reason category, actor, timestamp | Secret material |
| `service_principal.suspended` | principal, owner, reason, approval ref | Password/token |
| `service_auth.failure` | bounded failure category, source/risk bucket | Candidate secret |
| `workload_identity.exchange` | issuer, subject, audience, policy decision | Raw assertion/token |

### 17.2. Metrics

- Active credentials theo type/environment;
- Credential hết hạn nhưng vẫn có request;
- Key cũ còn được dùng sau rotation;
- Token verification failures và rate-limit events;
- Workload token exchange failures theo issuer/audience;
- Certificate expiry sắp tới và renewal failures;
- Principal không có owner hoặc quá hạn review;
- Credential không được dùng trong thời gian dài;
- Revocation propagation lag;
- API scope denial và hành vi vượt baseline.

Không dùng raw `credential_id`/user identifier làm label không giới hạn nếu gây cardinality hoặc lộ thông tin; dùng aggregate và audit store có phân quyền.

### 17.3. Last-used không chứng minh secret an toàn

Một credential có `last_used_at` gần đây vẫn có thể đã bị sao chép. Ngược lại, một key không dùng 90 ngày có thể thuộc job hàng quý. Dùng last-used làm tín hiệu inventory/review, không tự động xóa hoặc kết luận compromise nếu chưa hiểu lịch workload.

## 18. Xử lý sự cố service account bị lộ

Khi phát hiện secret bị commit, log, image hoặc backup:

1. **Xác định principal/credential** bị ảnh hưởng bằng ID/prefix và inventory; không chia sẻ secret lộ trong ticket.
2. **Revoke/rotate** credential theo mức độ khẩn cấp; nếu cần, tạm suspend principal hoặc chặn network.
3. Cấp credential mới qua kênh tin cậy, cập nhật workload và kiểm tra xác thực.
4. Thu hồi token/session phát hành từ credential cũ theo khả năng hệ thống.
5. Rà soát log truy cập: resource, scope, thời gian, IP/workload, API operations và dữ liệu bị đọc/ghi.
6. Kiểm tra lateral movement: DB, object storage, queue, KMS, cluster, CI/CD và các service khác.
7. Dọn secret khỏi repo/artifact/log/cache theo quy trình, nhưng không coi việc xóa bản sao là thay thế rotation.
8. Cập nhật owner, audit, incident record và kiểm soát ngăn tái diễn.

### 18.1. Phân biệt lộ API key với lộ password verifier

| Sự cố | Rủi ro | Phản ứng |
| --- | --- | --- |
| Lộ plaintext API token | Có thể dùng ngay như bearer credential | Revoke/rotate, audit usage, kiểm tra scope |
| Lộ SHA-256 digest của token random 256-bit | Không trực tiếp cung cấp token; brute force không thực tế nếu token sinh đúng | Bảo vệ DB, đánh giá entropy/source, rotate nếu nghi key/token compromise |
| Lộ HMAC verifier và HMAC key | Có thể kiểm tra/tạo verifier và giả mạo token tùy scheme | Revoke key/credential, cấp lại, đánh giá toàn bộ record phụ thuộc key |
| Lộ password verifier Argon2id | Cho phép dò password offline | Đánh giá cost/password reuse, reset theo risk, bảo vệ backup/DB |
| Lộ service private key | Có thể ký hoặc mTLS dưới identity đó | Revoke certificate/key trust, tạo key mới, kiểm tra token/assertion |
| Lộ workload token còn hiệu lực | Replay trong phạm vi audience/expiry | Revoke/introspection/denylist nếu có, giảm TTL, điều tra workload |

## 19. Kiểm thử service account security

### 19.1. Test matrix

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Workload A dùng credential của B | Bị từ chối do identity/scope mismatch |
| Dev key gọi production API | Bị từ chối theo environment/audience policy |
| Token hết hạn | Bị từ chối |
| Token sai issuer/audience | Bị từ chối |
| JWT dùng algorithm ngoài allowlist | Bị từ chối |
| API token secret đúng | Xác thực thành công, chỉ đúng scope |
| API token secret sai | Mismatch; không lộ prefix/identity status |
| Token prefix không tồn tại | Lỗi công khai trung tính và rate limit |
| API token bị revoke | Bị từ chối trong thời gian guarantee được công bố |
| Key A bị rotate sang B | B hoạt động; A bị từ chối sau overlap |
| HMAC key K1 được retire quá sớm | Readiness test phát hiện token cũ không còn verify |
| Credential không có owner/expiry | Inventory/policy cảnh báo |
| Workload identity subject quá rộng | Trust policy test từ chối |
| mTLS certificate hết hạn | Handshake bị từ chối, renewal alert |
| Service account thử interactive login | Bị chặn nếu policy không cho phép |
| Secret xuất hiện trong logs | Secret scanning/redaction test phát hiện |
| Secret có trong Git history | Incident flow yêu cầu revoke/rotate, không chỉ xóa file |
| Service account bị disable | Không còn cấp token/quyền mới |
| Secret manager/KMS unavailable | Fail-safe, không fallback plaintext hoặc credential yếu |
| Workload bị compromise | Có thể revoke identity/credential và giới hạn blast radius |

### 19.2. Test rotation không downtime

1. Tạo credential B trong test environment;
2. Cấp B vào secret manager và triển khai workload;
3. Chạy request kiểm chứng B;
4. Revoke A;
5. Kiểm tra A bị từ chối, B vẫn hoạt động;
6. Xác nhận cache/replica không tiếp tục chấp nhận A;
7. Kiểm tra audit không chứa plaintext;
8. Thử rollback workload và xác nhận không cần bật A vô thời hạn.

### 19.3. Test password KDF nếu còn service password

- Password sai/đúng được xác minh bằng stored algorithm và cost;
- Salt khác nhau cho cùng một password tạo verifier khác nhau;
- Cost vượt resource bounds không được chạy KDF;
- Rehash chỉ sau MATCH và CAS;
- Password change/revoke làm credential epoch cập nhật theo policy;
- Không dùng SHA-256 nhanh cho human password;
- Bcrypt input dài được xử lý đúng behavior legacy đã lưu;
- KDF outage/pepper unavailable trả lỗi an toàn, không bypass.

## 20. Ví dụ pseudocode xác thực API token

Đây là flow tham khảo cho **token random có entropy cao**, không phải password con người:

```text
PSEUDOCODE — service API authentication:

1. Parse token format:
       public_prefix.secret
   Reject malformed or oversized input.

2. Lookup credential by public_prefix:
       fetch principal, verifier_digest, verifier_key_id,
             status, scopes, expires_at, credential_revision

3. If no record:
       perform bounded dummy comparison if required by threat model
       return generic authentication failure

4. Check:
       principal.status == active
       credential.revoked_at is null
       not_before <= now < expires_at
       requested audience/environment matches policy

5. Compute candidate verifier:
       SHA-256(secret) OR HMAC(K[key_id], secret)
   Use the exact scheme/key version stored for this credential.

6. Constant-time compare candidate verifier and stored digest.

7. On MATCH:
       apply scope/resource policy
       record safe audit metadata
       allow only the requested operation

8. On MISMATCH:
       rate limit and return generic failure

Never:
       log the token
       accept client-selected algorithm/key_id
       fallback to a weaker verifier
       issue a broad session because token matched
```

**Lưu ý:** Trong triển khai thực, `verifier_key_id` phải lấy từ record tin cậy sau lookup; client không được chọn key. Nếu dùng SHA-256 digest, kiểm tra input encoding/canonicalization thống nhất. Nếu dùng HMAC, key version cũ cần được quản lý theo rotation. Authorization phải kiểm tra scope/resource sau authentication.

## 21. Những lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách làm đúng |
| --- | --- | --- |
| Dùng một service account cho mọi workload | Khó quy trách nhiệm, blast radius lớn | Identity riêng theo workload/environment |
| Dùng password admin của nhân viên cho job | Phụ thuộc người, khó rotate, quyền cao | Service principal độc lập |
| Nhúng API key trong Git/Docker image | Secret tồn tại trong history/layer/artifact | Secret manager, rotate khi lộ |
| Lưu plaintext API token trong DB | DB read có thể dùng token ngay | Lưu digest/HMAC của token random |
| Dùng SHA-256 cho password do người đặt | Dễ dò offline | Argon2id/scrypt/bcrypt/PBKDF2 theo policy |
| Dùng Argon2id cho mọi random API request | KDF memory-hard gây tốn tài nguyên và DoS | Digest/HMAC cho token entropy cao |
| Dùng API key ngắn, dễ đoán | Offline/online guessing dễ hơn | CSPRNG, entropy cao, prefix riêng |
| Coi prefix là secret | Lookup/telemetry bị nhầm thành auth | Secret portion mới là bearer credential |
| Gửi client secret làm access token | Mở rộng phạm vi credential | Đổi client credential lấy token scope hẹp |
| JWT chỉ kiểm tra chữ ký, bỏ audience | Token của service khác có thể dùng chéo | Verify iss/aud/exp/nbf/scope/algorithm |
| Không rotate certificate/key | Credential cũ tích tụ, blast radius tăng | Lifecycle, expiry và automated renewal |
| Overlap key vô thời hạn | Nhiều credential cùng active | Deadline và revoke có kiểm chứng |
| KMS lỗi thì dùng secret hard-coded | Downgrade và rò rỉ | Fail-safe, xử lý outage |
| Cho service account interactive login | Tạo đường dùng credential máy như user | Disable nếu không có nhu cầu rõ |
| Cấp cluster-admin cho mọi Pod | Một Pod bị chiếm có thể kiểm soát cluster | RBAC least privilege |
| Tin mọi workload token cùng issuer | Subject/audience quá rộng | Trust policy ràng buộc issuer + subject + audience |
| Revoke DB row nhưng cache còn accept | Credential vẫn dùng được ở node stale | Invalidation, TTL, introspection/epoch |
| Log Authorization header để debug | Bearer token bị lộ trong logs | Redaction tại nguồn, safe audit fields |
| Chỉ xóa secret khỏi Git mà không rotate | Attacker vẫn có bản secret cũ | Revoke/rotate trước, cleanup sau |
| Không có owner/last-used inventory | Credential mồ côi tồn tại lâu | Owner, expiry, periodic review |

## 22. Bài tập tình huống kèm lời giải

### Bài 1 — Một key cho mọi service

**Đề:** `backend`, `worker` và `report-job` dùng cùng API key production. Worker bị compromise. Có thể chỉ rotate worker mà không ảnh hưởng hai service kia không?

**Lời giải:** Không. Credential dùng chung nên không phân biệt được workload. Phải tách identity/key theo workload, cấp scope riêng, rồi rotate credential dùng chung và điều tra các nơi từng nhận secret.

### Bài 2 — API key random có cần Argon2id?

**Đề:** API key được sinh từ 32 byte CSPRNG, mỗi request dùng để xác thực. Team định chạy Argon2id với memory cost lớn trên mỗi request. Hợp lý không?

**Lời giải:** Thường không cần. Token có entropy cao nên SHA-256 digest hoặc HMAC-SHA-256 verifier phù hợp hơn; Argon2id được thiết kế để tăng cost đoán password entropy thấp và có thể tạo KDF DoS ở API throughput cao. Nếu token không thực sự random/đủ entropy, phải sửa cách phát hành.

### Bài 3 — Password do con người đặt cho service

**Đề:** Một operator tự đặt password cho service account rồi DB lưu SHA-256(password). Có an toàn không?

**Lời giải:** Không. Đây vẫn là password entropy thấp. Dùng Argon2id hoặc KDF được duyệt, salt riêng, cost phù hợp; tốt hơn là chuyển sang workload identity hoặc secret random được quản lý.

### Bài 4 — Xóa secret khỏi Git

**Đề:** Một API key bị commit vào repo riêng tư. Developer xóa file và force-push để xóa history. Có đủ không?

**Lời giải:** Không. Secret có thể đã được clone, cache, CI logs hoặc artifact. Revoke/rotate ngay, audit usage, rồi cleanup history/artifacts theo incident process.

### Bài 5 — Prefix token

**Đề:** Server lưu prefix để lookup và dùng prefix làm bằng chứng xác thực. Rủi ro?

**Lời giải:** Prefix không bí mật và có thể lộ qua log/URL/metrics. Server phải xác minh phần secret ngẫu nhiên bằng digest/HMAC constant-time; prefix chỉ là lookup identifier.

### Bài 6 — Hai key rotation

**Đề:** Credential A được thay bằng B nhưng một cron job chạy mỗi quý vẫn dùng A. Có thể revoke A sau 24 giờ không?

**Lời giải:** Chưa nếu chưa kiểm kê workload. Cần xác định job lịch dài, cấp B và test, overlap có deadline; nếu A bị compromise thì ưu tiên revoke và xử lý job qua incident, không kéo dài key lộ.

### Bài 7 — JWT của service khác

**Đề:** API B kiểm tra JWT signature hợp lệ nhưng không kiểm tra `aud`. Token phát cho API A có thể gọi API B. Sửa?

**Lời giải:** Kiểm tra issuer, audience, expiry, subject/client identity, scope và thuật toán ký theo allowlist. Chữ ký hợp lệ không đồng nghĩa token được phát cho API này.

### Bài 8 — Workload federation trust quá rộng

**Đề:** Trust policy tin mọi token có issuer của cluster production. Một Pod không liên quan có thể đổi token thành access token. Nguyên nhân?

**Lời giải:** Chỉ kiểm issuer là chưa đủ. Ràng buộc cả subject/workload identity, audience, namespace/service account hoặc claim tương ứng và điều kiện attestation.

### Bài 9 — mTLS private key trong DB

**Đề:** Để tiện backup, team lưu private key mTLS plaintext trong bảng service_credentials. Có nên?

**Lời giải:** Không. Lưu public certificate/fingerprint/metadata; private key ở HSM/TPM/secret manager hoặc runtime được bảo vệ. Backup DB không nên trở thành kho private key.

### Bài 10 — Revocation nhưng cache stale

**Đề:** API key đã revoke trong DB nhưng gateway cache trạng thái active thêm 30 phút. API vẫn chấp nhận key. Đã revoke tức thì chưa?

**Lời giải:** Chưa. Phải định nghĩa revocation guarantee, giảm TTL, push invalidation, introspection/epoch check cho operation nhạy cảm và kiểm thử cache stale.

### Bài 11 — Kubernetes Secret base64

**Đề:** Team cho rằng secret trong YAML Kubernetes an toàn vì giá trị đã Base64. Nhận định?

**Lời giải:** Sai. Base64 chỉ encoding, không phải encryption. Cần encryption at rest cho etcd, RBAC least privilege, secret external manager, tránh commit manifest và giới hạn Pod được mount.

### Bài 12 — Secret manager bị outage

**Đề:** Workload không lấy được secret nên developer nhúng key dự phòng vào image. Có chấp nhận không?

**Lời giải:** Không nên. Đây là đường fallback khó thu hồi và tạo secret tồn tại lâu. Thiết kế availability/DR cho secret manager, short-lived identity, fail-safe và quy trình cấp credential khẩn cấp có audit.

### Bài 13 — Dùng service account làm admin

**Đề:** Developer dùng key của `deploy-runner-prod` để chạy SQL thủ công vì key có quyền admin DB. Rủi ro?

**Lời giải:** Service account đang kiêm quyền người. Tạo human JIT access có MFA/approval/audit và giảm quyền deploy runner về đúng tác vụ deploy.

### Bài 14 — HMAC key rotation

**Đề:** Token verifier dùng HMAC K1. Team hủy K1 ngay khi tạo K2, nhưng nhiều token chưa được thay. Hậu quả?

**Lời giải:** Server không thể xác minh token cũ. Cần lưu key ID, overlap K1/K2 có deadline hoặc force reissue/revoke; nếu K1 compromise thì áp incident plan, không giữ key lộ chỉ để tiện.

### Bài 15 — Service account không có owner

**Đề:** Một credential được tạo 3 năm trước, last-used gần đây nhưng không có team owner. Có nên xóa ngay?

**Lời giải:** Không xóa mù quáng vì có thể là workload quan trọng. Đưa vào inventory review, xác định source/workload/permissions, gán owner hoặc decommission có kiểm chứng; nếu có dấu hiệu compromise thì suspend/revoke theo incident.

## 23. Checklist triển khai service account

- [ ] Mỗi workload có principal riêng, owner/team, purpose và environment rõ.
- [ ] Không dùng tài khoản admin hoặc mật khẩu nhân viên cho job/service.
- [ ] Đã đánh giá workload identity/federation, OAuth client credentials hoặc mTLS trước static secret.
- [ ] Nếu dùng API key/client secret, secret được tạo từ CSPRNG và có entropy cao.
- [ ] Phân biệt human password cần KDF với token random có thể lưu SHA-256/HMAC verifier.
- [ ] Password service do con người đặt được lưu bằng Argon2id/scrypt/bcrypt/PBKDF2 theo policy, không SHA-256 nhanh.
- [ ] Token verifier dùng digest/HMAC đúng scheme; key HMAC tách DB, có key ID và rotation plan.
- [ ] Prefix chỉ để lookup; secret không xuất hiện trong DB/log/trace/URL.
- [ ] Private key không nằm plaintext trong database, source code hoặc image.
- [ ] Secret manager/KMS có workload identity, least privilege, audit và DR.
- [ ] CI/CD, container image, Helm/Terraform, environment và debug logs không chứa secret hard-coded.
- [ ] Kubernetes service account token/RBAC được giới hạn; tắt automount nếu Pod không cần.
- [ ] OAuth/JWT kiểm tra issuer, subject, audience, expiry, scope và algorithm allowlist.
- [ ] mTLS certificate có identity mapping, renewal, expiry và revoke.
- [ ] Scope/resource/network access được cấp tối thiểu; tách tenant và environment.
- [ ] Interactive login bị tắt nếu service account không cần đăng nhập tương tác.
- [ ] Rotation có overlap ngắn, deadline, đo traffic và revoke credential cũ.
- [ ] Revocation/expiry được áp dụng qua cache, gateway, resource server và token/session policy.
- [ ] Audit ghi principal/credential ID/outcome nhưng không lưu token, password hoặc private key.
- [ ] Có alert cho credential hết hạn, key cũ còn dùng, principal không owner và hành vi bất thường.
- [ ] Có incident runbook cho secret leak, token replay, key compromise và lateral movement.
- [ ] Có test cross-environment, wrong audience, expired/revoked token, rotation, stale cache, KMS outage và password KDF.
- [ ] Có quy trình review/decommission định kỳ, xóa grants và credential trên mọi hệ thống phụ thuộc.

**Tiêu chí hoàn thành:** Bạn thiết kế được **service account security** cho workload mà không biến credential máy thành một mật khẩu dùng chung: danh tính riêng và owner rõ, ưu tiên workload identity/credential ngắn hạn, chọn đúng cách xác minh cho human password hay token entropy cao, lưu secret an toàn, cấp quyền tối thiểu, rotation/revocation có kiểm chứng, bảo vệ CI/CD/runtime và giám sát hành vi. Khi buộc phải dùng service password, các nguyên tắc password hashing của module vẫn được áp dụng đầy đủ.

### Tài liệu tham khảo

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): tạo, lưu, phân phối, rotation và thu hồi secret.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt và pepper.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): rủi ro xác thực, authorization và quản lý API.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực và kiểm soát truy cập.
- [RFC 6749 — OAuth 2.0](https://www.rfc-editor.org/rfc/rfc6749): client credentials grant và authorization framework.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth hiện hành.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS cho client authentication và sender-constrained tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): cấu trúc claim và thời hạn JWT.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính workload, token và quyền của service account.
- [SPIFFE — Concepts](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity và trust domain.
