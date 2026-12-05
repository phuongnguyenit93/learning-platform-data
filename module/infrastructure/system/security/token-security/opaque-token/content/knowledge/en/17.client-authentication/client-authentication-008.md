# Credential Storage

> **Chapter:** Client authentication  
> **Lesson:** Credential storage  
> **Scope:** OAuth 2.0 with opaque access tokens, Authorization Server (AS), OAuth clients, and Resource Servers (RS) using Token Introspection.  
> **Objective:** Know which credentials need protection, where to store them, how public/confidential clients differ, how to protect client secrets/private keys/certificates, manage credential lifecycles, and ensure client authentication does not leak opaque tokens or cause authorization errors.

## 1. What problem does credential storage solve?

In OAuth 2.0, an application may need to prove the identity of the **OAuth client** when interacting with an Authorization Server. For example, a reporting service backend uses `client_credentials` to obtain an access token, or Orders API uses separate credentials to query **Token Introspection** at the AS.

If credentials leak, an attacker can **impersonate the client** in flows where those credentials are accepted by the AS. Depending on grants, permissions, and configuration, consequences can include requesting new access tokens, querying token info, or causing service disruption.

```text
OAuth client backend:
  client_id      = reporting-service
  client_secret  = bí mật do AS cấp hoặc cấu hình an toàn

Authorization Server:
  xác thực client khi nhận yêu cầu phù hợp
  kiểm client/grant/resource/scope trước khi phát token

Resource Server:
  sử dụng credential của chính RS để gọi /introspect
  xác minh opaque access token từ client, rồi kiểm audience/scope/quyền
```

**Credential storage** is not merely “putting a secret in an environment variable”. It encompasses the entire process of **generating, distributing, storing, loading into runtime, restricting read access, rotating, revoking, and auditing** credentials.

Four overarching principles:

1. **Never confuse a public identifier with a secret.** `client_id` is not a password.
2. **Only place secrets on components capable of keeping secrets.** Browsers, SPAs, and user-controlled mobile apps cannot keep a client secret embedded inside the app.
3. **Minimize the scope and lifetime of secrets.** Credentials should only be usable for permitted clients/endpoints/contexts.
4. **Valid credentials do not automatically grant all permissions.** The AS still checks grants and policies; the RS still checks access tokens, audience, scope, expiration, and object permissions.

## 2. Distinguishing credential types and identifiers

An OAuth system has many strings or keys that are easily lumped together as “tokens”, yet their roles are completely different.

| Value | Example | Is it a secret? | What is it used for? |
| --- | --- | --- | --- |
| `client_id` | `orders-backend` | **Not a secret** per OAuth | Identifies the OAuth client |
| `client_secret` | Random string issued by AS | **Yes** | Authenticates confidential client via supported method |
| `private_key_jwt` private key | Private signing key | **Yes** | Client signs assertion proving key possession |
| mTLS private key/certificate | Private key + certificate | Private key **yes**, public certificate usually **no** | Authenticates client/establishes certificate binding |
| Access token | Opaque bearer secret | **Yes** for bearer tokens | Presented to Resource Server |
| Refresh token | Access-token-renewal credential | **Yes** | Requests subsequent access tokens in permitted flows |
| Session cookie | Session identifier/MAC | Usually **yes** | Maintains application session |
| Client's JWKS/public key | Public verification key | **No**, but integrity must be protected | AS verifies signed assertions |
| `aud`, `scope`, `sub` | Token metadata | Not inherently secret; may be sensitive | Describes target recipient, permissions, and subject |

**Storing a client secret** differs from **storing an access token**. The client secret proves client identity in client–AS communication; the access token proves an AS-granted access permission when calling an RS. One confidential client can use the same client authentication to receive multiple access tokens with different audiences or scopes.

For opaque access tokens, the RS does not infer permissions from the string; it can use the **RS's** credentials to query the AS via `/introspect` and then check metadata. Therefore, managing RS credentials is also an important part of the architecture.

## 3. Public clients and confidential clients: where to store secrets?

Per [RFC 6749, Section 2.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.1), OAuth distinguishes **confidential clients** capable of protecting credentials from **public clients** unable to reliably keep credentials secret in their environment.

| Client type | Example | Can it protect long-lived client secrets? | Typical design |
| --- | --- | --- | --- |
| **Server-side backend** | Web backend, BFF, internal service | Potentially yes, if implemented/operated properly | Secret manager, workload identity, mTLS, or private key |
| **SPA running in browser** | Client-side React/Vue | **No** | Authorization code + PKCE, no embedded client secret |
| **Mobile/native app** | Android/iOS app | **Cannot treat embedded secrets as reliable secrets** | Authorization code + PKCE; store tokens via device protection mechanisms when needed |
| **User-distributed desktop app** | Windows/macOS app | Usually **no** | Public client + PKCE or model with trusted backend |
| **Dedicated backend for mobile app** | BFF/API backend | Potentially yes | Secrets kept at backend, never pushed to app |
| **IoT/specialized device** | Managed device | Depends on hardware protection and per-device registration | Assess separately; prefer device keys/hardware root where appropriate |

**Do not try to work around public client limits by encrypting a client secret and embedding the decryption key inside the app.** Whoever owns the browser/app bundle can observe and extract both the data and the decryption logic.

PKCE helps protect the authorization code flow against certain types of code interception; **PKCE does not turn a public client into a confidential client and does not replace client authentication**.

A common design for web apps handling sensitive data is **Backend for Frontend (BFF)**: the browser interacts solely with the backend over a protected session, while the backend holds credentials and interacts with the AS per policy. A BFF must defend against CSRF, XSS, session fixation, and web-session risks; it is not a way to ignore browser security.

## 4. Places where client secrets must never be stored

A client secret can leak through many paths unrelated directly to databases:

- **Source code and Git history:** even after deletion in a new commit, the secret may remain in history.
- **Committed configuration files:** `application.yml`, `config.json`, `.env` in the repository.
- **JavaScript bundles or HTML:** all data sent down to the browser must be considered readable.
- **Mobile/desktop apps:** hardcoding or encrypting with keys inside the same app can be extracted.
- **Docker/OCI images and build layers:** using `ARG`, `ENV`, or `RUN echo secret` during builds can leave traces in image/history/cache.
- **CI/CD logs and build artifacts:** shell commands echoing secret variables, test snapshots, or error outputs.
- **Command-line arguments and process lists:** secrets on command-line flags can be observed by admin tools.
- **URL query strings:** easily enter access logs, browser history, referrers, or reverse proxies.
- **APM, tracing, and error reports:** `Authorization` headers or POST bodies may be collected.
- **Chat/tickets/screenshots:** incident-sharing tools are not managed credential stores.
- **Backups, crash dumps, heap dumps:** can retain copies of secrets longer than expected.

There are times when files or environment variables must be used to pass secrets into runtime. That is **not automatically wrong**, yet risks must be understood: file permissions, environment read rights, container/pod access, who can view debug consoles, and log/dump retention.

**Principle:** never treat `.gitignore` as the sole security measure. If a secret was committed, treat it as **compromised** and execute revocation/rotation, not merely deleting the line in code.

## 5. Secret storage architecture for confidential clients

A common architecture:

```mermaid
flowchart LR
    CI[Deployment pipeline] -->|Chỉ tham chiếu secret ID| CFG[Runtime config]
    SM[Secret Manager / Vault] -->|TLS + workload identity| APP[OAuth Client Backend]
    CFG --> APP
    APP -->|Xác thực client| AS[Authorization Server]
    AS -->|Opaque access token| APP
    APP -->|Bearer token| RS[Resource Server]
    RS -->|Credential của RS, introspection| AS
```

A secret manager can be a dedicated secret management system, an appropriate cloud KMS/Vault service, or an equivalent platform. **KMS managing encryption keys** and **secret manager managing secret values** are two functional categories that can link together yet are not completely identical.

Requirements for a useful secret store:

| Requirement | Reason |
| --- | --- |
| Encryption at rest and in transit | Reduce data leak risks from storage and transmission |
| Workload authentication instead of static bootstrap secrets | Avoid storing another password just to fetch the current password |
| Secret- and environment-level RBAC/ACL | Only the right service for the task may read |
| Versioning/rotation | Replace credentials under control |
| Access auditing | Detect who or which workload read secrets |
| Dev/staging/prod separation | Limit damage if one environment is compromised |
| Fallback and timeout mechanisms | Prevent secret store errors from turning into fail open |
| Restrict admin rights, require approvals | Prevent one account from reading/modifying all secrets unchecked |

**Encryption at rest does not prevent secret exposure if the legitimate application itself is compromised at runtime**. When an attacker controls a process authorized to read, they can use credentials with the process's permissions. Thus, workload isolation, egress policies, least privilege, abuse detection, and reasonable credential lifecycles are also needed.

## 6. What is stored at the OAuth client vs. at the Authorization Server?

The two sides have different needs:

| Party | What does it need to do with the credential? | Suitable storage style |
| --- | --- | --- |
| **Confidential OAuth client** | Must **use or present** the secret/private key when authenticating | Store with secure workload-scoped retrieval, or HSM/signing without key export |
| **Authorization Server** | Must **verify** the secret or signature presented by the client | Can store a one-way **verification value** of random secrets or public key/cert metadata |
| **Resource Server calling introspection** | Must authenticate itself to the AS | Secret/private key **dedicated to RS**, managed like a confidential client |
| **SPA/mobile public client** | Cannot reliably keep application secrets | Do not issue/require static shared client secrets as authentication factors |

### Why can the AS avoid storing raw client secrets?

If the AS authenticates `client_secret_basic` or `client_secret_post` by comparing the secret presented by the client, the AS can store a **digest/verifier** instead of holding the raw secret, provided the verification mechanism matches the threat model and governance approach.

For **completely random, high-entropy secrets**, a one-way cryptographic hash or AS-managed HMAC verifier may be appropriate. For low-entropy or human-chosen credentials, offline brute-force resistance and appropriate password hashing algorithms such as Argon2id/scrypt must be considered, while prioritizing **preventing clients from picking weak secrets**.

```text
Client lưu:
  client_secret (có thể truy xuất khi cần xác thực)

Authorization Server lưu:
  client_id
  client_authentication_method
  secret_verifier (một chiều khi phù hợp)
  credential_version
  expires_at / disabled_at
```

With `private_key_jwt`, the AS normally needs only the public key/JWKS and required registration metadata to verify signatures. The private key exists only where the client has signing permission. With mTLS, the AS uses certificates or appropriate public/cert trust attributes to verify the client, **without** needing to hold the client's private key.

**Do not use the hash of a client secret as the new client secret itself.** The hash/verifier is solely for AS verification; whatever value a party can present and have accepted by the AS must itself be protected as a credential.

## 7. Client authentication methods and storage implications

OAuth 2.0 has multiple client authentication methods, not just static secrets. Choosing a method dictates credential format and how it must be protected.

| Method | Credential client must protect | What AS uses to verify? | Notes |
| --- | --- | --- | --- |
| `client_secret_basic` | Shared client secret | Secret verifier/valid secret | Secret sent via HTTP Basic inside TLS channel |
| `client_secret_post` | Shared client secret | Secret verifier/valid secret | Secret in body; log/redaction especially critical |
| `private_key_jwt` | Private key signing assertions | Trusted public key/JWKS/registration | Protect key in KMS/HSM if supported |
| `client_secret_jwt` | Shared signing secret | Shared key/verifier per supported mechanism | AS may need ability to verify HMAC with corresponding secret |
| **mTLS client authentication** | Private key of client certificate | Certificate trust or certificate registration | Certificate may be public, private key is not |
| Public client without shared secret | No reliable static client secret | Client ID and policy/grant/PKCE | Do not treat `client_id` as client authentication proof |

Methods using JWT client assertions are described in [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523.html); mTLS is described in [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html). Specific support and requirements also depend on the AS and deployment profile.

**No single method is strongest for every case**. Static secrets are easy to deploy yet hard to control when copied across many replicas or shared by operators. Private keys or mTLS reduce the need to transmit a static shared secret, but add responsibilities for key management, certificates, trust chains, expiry, and rotation.

If using sender-constrained access tokens, verification at the RS also requires DPoP or mTLS proof per policy. That is **different** from merely authenticating the client at the token endpoint.

## 8. Distributing and bootstrapping credentials into runtime

A proper design does not stop at storing secrets in Vault; there must also be a path from the store to the application:

```mermaid
sequenceDiagram
    autonumber
    participant P as Deployment Platform
    participant W as OAuth Client Workload
    participant I as Workload Identity Provider
    participant S as Secret Store
    participant AS as Authorization Server

    P->>W: Chạy workload với identity được cấu hình
    W->>I: Lấy bằng chứng identity hợp lệ
    I-->>W: Identity assertion/token có thời hạn
    W->>S: Xin đúng credential theo identity, qua TLS
    S->>S: Kiểm policy + audit
    S-->>W: Secret/version được phép
    W->>AS: Client authentication theo phương thức
    AS-->>W: Kết quả grant/token theo quyền client
```

Checkpoints:

- **Bootstrap identity:** Workloads authenticate to the secret store with the workload's own identity, not a cluster-wide shared master password.
- **Least privilege:** Orders backend must not read Payments or admin client credentials.
- **Source restrictions:** policies bind environment, namespace, service account, and appropriate session lifetimes.
- **Do not put secrets into build images:** build artifacts can be copied across many locations.
- **Network protection:** secrets travel over TLS with endpoint identity verification.
- **Fail-safe startup:** if required credentials cannot be retrieved, do not call the AS with a weak fallback secret or assume authenticated status.

Some platforms support **mounted secret files**, **sidecars/agents**, **short-lived leases**, **dynamic credentials**, or **direct SDK reads**. These mechanisms have different pros and cons; what matters is who can read files/process memory, how secret versions update, and what happens when the secret store is unavailable.

## 9. Are environment variables safe?

Environment variables **can be an operational delivery mechanism**, not a complete secret store. They can leak via:

- Read permissions on deployment configurations or container environments.
- Debug endpoints, crash dumps, test logs, and process listings.
- Observability tools recording environments for support diagnostics.
- Shells or scripts accidentally printing environment variables.
- Child processes inheriting unnecessary environments.

Example:

```text
OAUTH_CLIENT_ID=orders-backend
OAUTH_CLIENT_SECRET=<runtime-injected-secret>
```

If environment variables must be used, ensure secrets **are injected at runtime from a secret management store**, never committed to repositories/images, and restrict deployment/process inspection rights. After a secret changes, some processes must restart or reload to pick up the new version.

A mounted file with permissions restricted to the service account also carries risk if the host is compromised. **No secret storage mechanism can keep a credential completely secret if the runtime permitted to use it has been compromised**.

## 10. Node.js example: retrieving credentials from a trusted provider

The example below illustrates how a backend application retrieves credentials at runtime without hardcoding or logging secrets. `getSecret` is a hypothetical secret provider API; real implementations need proper SDKs, TLS, workload identities, timeouts, and policies.

```javascript
// Chỉ chạy ở backend tin cậy.
async function loadOAuthClientCredential(secretProvider) {
  const clientId = "orders-backend"; // ID không phải secret.
  const secretRecord = await secretProvider.getSecret(
    "prod/oauth/orders-backend/client-secret"
  );

  if (
    !secretRecord ||
    typeof secretRecord.value !== "string" ||
    secretRecord.value.length === 0
  ) {
    throw new Error("OAuth client credential is unavailable");
  }

  return {
    clientId,
    clientSecret: secretRecord.value,
    version: secretRecord.version
  };
}

// Ví dụ dùng một OAuth client library đã cấu hình HTTPS và auth method.
// Không đưa secret vào query, log, trace hoặc response API.
async function requestOrdersToken(oauthLibrary, secretProvider) {
  const credential = await loadOAuthClientCredential(secretProvider);

  const token = await oauthLibrary.clientCredentials({
    tokenEndpoint: "https://auth.example.com/oauth/token",
    clientId: credential.clientId,
    clientSecret: credential.clientSecret,
    clientAuthenticationMethod: "client_secret_basic",
    scope: "orders:read",
    resource: "https://api.example.com/orders"
  });

  return token.access_token; // Chỉ dùng trong backend được phép.
}
```

**Limitations:** `oauthLibrary` is an illustrative component, not a specific library's API. In production implementations, choose a compliant OAuth library, properly configure token endpoint, grant, and credentials, and handle responses/errors; never invent protocols or disable TLS checks.

Do not log `token.access_token`. It is an opaque bearer secret; even though it carries no readable claims, a thief can still present the token at the RS if there is no sender binding.

### Should client secrets be cached in memory?

Potentially yes, depending on TTL, rotation velocity, and risk model. Reading the secret store on every request is often unnecessary and can create high dependency/cost overhead. If caching, define:

- How often is the secret version reloaded or refreshed?
- Upon rotation, how do processes receive the new credential?
- Is fallback to a **still-valid version** allowed during a rotation window?
- Upon emergency revocation, what is the maximum delay before processes stop using it?
- Can the secret enter heap dumps/logs or be shared with unauthorized workers?

**Never extend an old credential's validity after the AS has rejected it**. If the secret store fails, only use an old credential **while still valid per clearly known policy**; never switch to a hardcoded “fallback” value.

## 11. Resource Server credentials when calling introspection

Opaque access tokens highlight a frequently overlooked credential type: **the credential a Resource Server uses to authenticate with the AS at the introspection endpoint**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server

    C->>RS: GET /orders/123 + Bearer opaque token T
    RS->>AS: POST /introspect, token=T; RS xác thực riêng
    AS->>AS: Xác minh credential và quyền introspect của RS
    AS-->>RS: active=true/false + metadata được phép
    RS->>RS: Kiểm aud, scope, exp, owner/tenant
    RS-->>C: Response theo quyền
```

HTTP example from RS to AS:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Note **two different credentials**:

1. `token` in the form body is **the client's access token** that the RS is verifying.
2. `Authorization: Basic ...` is **the RS's credential** used by the AS to check permission to call introspection.

Do not use a user's access token as a client secret for the RS. Do not use the RS's client secret as a bearer access token. Never return introspection credentials to clients or browsers.

### Why do introspection credentials need least privilege?

If one credential allows introspecting **every token of every resource**, a compromised RS could probe sensitive metadata across the entire system. The AS should scope callers by resource/audience, metadata granularity, rate limits, and required permissions.

When the AS returns HTTP `401` because the RS's introspection credential is wrong, that is an **authentication error between the RS and AS**; the RS **must not conclude the user's access token is invalid**. It must fail closed and surface an appropriate infra/config error, avoiding triggering infinite refresh loops on the client.

## 12. Secrets exist across three stages: storage, transit, runtime

A credential can be well protected in the vault yet leak when used.

| Stage | Risk | Countermeasure |
| --- | --- | --- |
| **At rest** | Database/backup/config leak | Encryption, secret manager, least-privilege read access, retention |
| **In transit** | Eavesdropping or spoofed endpoint | HTTPS/TLS, hostname/certificate verification, mTLS where suitable |
| **At runtime** | Memory dumps, debugging, process compromise | Restrict process privileges, avoid dumps/logs, isolate workloads |
| **In observability** | Headers/POST bodies in traces | Redaction, non-sensitive data sampling |
| **In automation** | Pipeline logs/build caches | Just-in-time secret injection, masking, limit CI permissions |
| **In backups** | Old secrets lingering in snapshots | Backup access controls, encryption, retention, and deletion workflows |

A practical rule is **only decrypt or load secrets when an authorized component needs them**. Systems using private keys in HSM/KMS can sign assertions without ever exporting raw keys into application memory; where available, this reduces key exposure scope.

Do not confuse masking a secret in a UI with real protection. If a process has permission to read a secret via an API, an attacker hijacking process privileges can call that same API.

## 13. Least privilege for credential storage

Instead of a shared `oauth-super-secret` across many services, separate credentials by **service, environment, purpose, and privilege**.

Example:

```text
prod/oauth/orders-backend/token-client
prod/oauth/orders-rs/introspection-client
prod/oauth/payments-backend/token-client
staging/oauth/orders-backend/token-client
```

These are illustrative logical path names containing no secret values.

Rules:

- Orders backend reads only Orders token-requesting credentials.
- Orders RS reads only Orders introspection-querying credentials.
- Payments backend must not automatically read Orders credentials.
- Staging must not use production credentials.
- CI deploy jobs need only deployment rights, not necessarily permission to view secrets.
- Support operators must not view raw secrets unless under an approved, audited role.

When a workload is authorized to use multiple client identities, clearly define which identity it uses for **each operation**. Avoid one secret shared across multiple apps, which prevents isolating a compromised app or revoking cleanly.

## 14. Credential lifecycle: issuance, activation, rotation, revocation

Credentials must have a clear lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Created: Đăng ký/cấp credential
    Created --> Active: Đưa vào sử dụng
    Active --> Rotating: Cấp credential thay thế
    Rotating --> Active: Chuyển client sang phiên bản mới
    Active --> Revoked: Thu hồi vì sự cố hoặc ngừng dùng
    Rotating --> Revoked: Thu hồi bản cũ
    Revoked --> [*]
```

Practical rotation workflow for shared client secrets:

1. **Create a new secret version** on the AS/registration without abruptly cutting the old secret if the product supports an overlap window.
2. **Store the new secret** in the secure store with clear versioning.
3. **Deploy the client** to read the new version or reload.
4. **Verify** client authentication, token endpoint, and introspection succeed with the new secret.
5. **Revoke the old secret** per overlap deadline; monitor attempts using the old credential.
6. **Audit and scrub data** of the old secret from caches/processes/backups per retention and policy.

Not every AS supports **two active client secrets simultaneously**. Without overlap, rotation requires a brief planned downtime, traffic shifting, parallel credentials via another registration, or an AS-supported alternative.

### Rotation differs from token revocation

**Rotating a client secret** does not automatically invalidate all issued access tokens. Conversely, **revoking an access token** does not change the client secret. For real incident response, define revocation scope across client credentials, refresh tokens, access tokens, grants, sessions, and corresponding caches.

If a credential is suspected stolen, changing only the secret while leaving unwanted access tokens previously obtained by the attacker intact may fail to address the full risk. Evaluate related tokens/grants and revoke where appropriate.

## 15. Rotation for private keys and mTLS certificates

When a client uses `private_key_jwt` or mTLS, the credential lifecycle involves **keys and certificates**, not just secret strings.

### With `private_key_jwt`

- Client signs assertions with a protected private key.
- AS verifies signatures against registered public keys/JWKS.
- During rotation, client and AS need a phase agreeing on accepted keys.
- `kid` can help select the matching public key, yet **`kid` does not prove a signature**; the AS must still check signature, audience, issuer/subject, and claims per method.
- Assertions should have short lifetimes and policy-based anti-replay measures.

### With mTLS

- Private keys must be protected, preferring non-exportable key mechanisms when infrastructure supports it.
- Track certificate expiration, trust chains, issuers, and pinning/registration by design.
- When changing certificates, relevant ASs/RSs must accept the exact new client identity without disabling auth checks to avoid downtime.
- Distinguish **mTLS authenticating the OAuth client** from **certificate-bound access tokens** that the RS also checks when tokens are used.

Never put private keys into Git, container images, or support chats. If a file containing a private key was published for debugging, treat it as a critical incident and rotate.

## 16. Storing credentials across multiple replicas/regions

A confidential client often runs across many pods/VMs/regions. Do not manually copy secrets onto each machine and forget the lifecycle.

```text
Orders backend replicas:
  region A / pod 1
  region A / pod 2
  region B / pod 1

Credential source:
  một secret được quản lý theo workload/version
  hoặc mỗi workload có danh tính/credential riêng theo thiết kế

Authorization Server:
  xác minh credential hợp lệ của client registration
```

Decisions to finalize:

| Question | Why it matters |
| --- | --- |
| One credential across all replicas or per-instance credentials? | Affects blast radius and rotation complexity |
| How are new secrets propagated to replicas? | Avoid half the system using old secrets after revocation |
| Do regions share the same policy and credential lifetimes? | Prevent inconsistent authentication failures |
| During secret store outage, can new instances start? | Affects availability; needs a safe plan |
| On emergency credential revocation, how long until caches expire? | Determines how long an attacker can still use the credential |
| Is the secret used across multiple issuers/ASs? | Avoid sharing credentials across trust boundaries |

**Valid cached credentials** may be accepted during a secret manager outage per policy; never use an AS-revoked secret or a system-wide hardcoded fallback just to recover quickly.

## 17. Failure handling: when credentials cannot be read

When a backend cannot fetch a required client secret or private key, that is an **authentication configuration/infrastructure failure**, not a reason to skip client authentication.

Scenarios:

| Incident | What not to do | What to do |
| --- | --- | --- |
| Secret manager timeout | Use hardcoded `dev-secret` | Fail closed, bounded retries, check valid cache if policy permits |
| Client secret rejected by AS | Escalate grant permissions or skip auth | Stop/bound retries, alert on rotation/registration |
| Expired certificate | Disable TLS certificate verification | Rotate with valid trust chain |
| Private key unreachable | Switch to client_id-only for confidential client | Report infra error, issue no token |
| RS introspection credential wrong | Return `401 invalid_token` to all users | RS fails closed, log RS–AS error separately |
| Unable to update secret on one replica | Keep serving old credential indefinitely | Isolate/replace replica, sync version, check deadlines |
| Secret exposed in logs | Delete log only while keeping credential | Contain, revoke/rotate, assess scope, handle retention |

### What does fail closed mean?

- **AS:** never issue access tokens for required client authentication that has not succeeded.
- **OAuth client:** never request tokens using an unauthorized weaker fallback method.
- **RS:** never treat an opaque token as `active: true` when introspection fails and no policy-compliant valid cache exists.
- **Operations systems:** distinguish `invalid_client` at the token endpoint from `invalid_token` on bearer tokens to prevent wrong retry/refresh loops.

An `HTTP 401` response from the **introspection endpoint** for wrong RS credentials **does not prove** the user's access token was revoked; diagnose at the exact boundary.

## 18. Protecting logs, traces, alerts, and audits

Credentials leak in operational systems more often than people realize. Design redaction **before** data reaches loggers, tracers, or error reporters.

Example of what should be logged:

```json
{
  "event": "oauth_client_authentication_failed",
  "request_id": "req-63b2",
  "oauth_client_reference": "orders-backend",
  "issuer_reference": "auth-primary",
  "method": "client_secret_basic",
  "reason_code": "credential_rejected",
  "credential_version": "v3",
  "occurred_at": "2030-01-01T08:12:00Z"
}
```

**Do not log** `client_secret`, `private_key`, access/refresh tokens, `Authorization` headers, session cookies, or introspection `token=...` bodies. Even 90%-masked tokens can leak info or cause systems to retain unnecessary data; use correlation IDs or protected HMAC fingerprints when genuinely needed.

Useful metrics:

- Count of **client authentication failures** categorized by AS, workload, credential version.
- Credential age and time remaining until rotation/certificate expiry.
- Count of replicas still using old credential versions.
- Secret retrieval failures, timeouts, permission denied, p95/p99.
- Anomalous secret accesses or accesses from unexpected identities.
- Introspection HTTP `401`/`403` errors related to RS credentials.
- Detections of secrets appearing in logs, images, repositories, or artifacts.

Monitoring metrics and labels **must not** contain raw secrets or access tokens. Audit systems also need RBAC, encryption, and appropriate retention.

## 19. Detecting credential leaks and incident response

Suppose `orders-backend`'s secret appears in production logs. A response workflow may be:

1. **Identify credential type**: client secret, private key, access token, or refresh token; each has a different scope.
2. **Isolate the leak path**: halt unredacted logging, restrict read access to logs/artifacts.
3. **Revoke/rotate credential**: use methods supported by the AS and secret store.
4. **Assess related tokens/grants**: do issued tokens need revocation, are there anomalous token request signs?
5. **Deploy new version**: verify all replicas use the new credential properly.
6. **Check exposure scope**: source history, CI, backups, APM, crash dumps, staging environments.
7. **Measure abuse containment time**: has the AS rejected the old credential, do caches/replicas still use it?
8. **Post-incident review**: fix redaction policies, access rights, and alerts to prevent recurrence.

**Do not delay rotation merely because there is no proof an attacker has used the secret yet.** When a secret appears in an unauthorized location, assume it may have been copied.

If a credential leaked into Git history, making a new commit deleting the value **does not revoke the credential**. You must change the value at the AS, update the secret store, and assess where clones/forks or backups exist.

## 20. Practical scenario: Orders and Payments

An e-commerce system using opaque tokens:

```text
Authorization Server: https://auth.example.com
Orders API audience: https://api.example.com/orders
Payments API audience: https://api.example.com/payments

OAuth Clients:
  checkout-web (public client hoặc dùng BFF)
  orders-backend (confidential)
  payments-worker (confidential)

Introspection Callers:
  orders-rs-introspector
  payments-rs-introspector
```

### 20.1. Browser checkout

Browser uses authorization code + PKCE or a session with BFF per design. **Never embed `orders-backend` client secret in JavaScript**. If using BFF, the backend keeps separate credentials in a secret manager.

### 20.2. Orders backend requests a token

Backend fetches secret from secret manager using workload identity and authenticates client to AS via registered method. AS checks grant, scope, and resource before issuing an opaque token for the Orders audience.

### 20.3. Orders RS introspects the token

Orders API uses dedicated credential `orders-rs-introspector` to call the AS. The AS authorizes this credential to view only necessary metadata. The RS checks `active`, Orders audience, scope, expiry, and owner/tenant.

### 20.4. Orders calls Payments

Orders must not forward a token intended only for Orders to Payments. If it needs to call Payments, it must request a token with the Payments audience under a valid grant, potentially using token exchange if supported.

### 20.5. Introspection credential exposed

If the `orders-rs-introspector` credential leaks, revoke/rotate it and assess whether introspection querying was abused. **It is not mandatory by default to revoke all access tokens** if the incident was solely the querying credential, yet evaluate what token data could have been read, caller permissions, and other risks.

### 20.6. Token-requesting credential exposed

If `orders-backend`'s secret leaks, an attacker can attempt to authenticate with the AS to request new tokens under allowed grants. Handling must include **rotating the secret and reviewing issued or anomalous access tokens/refresh tokens/grants**.

This illustrates why one secret should not be shared between token clients and introspection callers: separating credentials limits blast radius and supports purpose-specific auditing.

## 21. Credential storage test matrix

| Test case | Expected outcome |
| --- | --- |
| Repo and Git history have secret scanner | Detects and blocks committed credentials |
| SPA bundle contains simulated client secret | Pipeline check reports error; no static secret shipped |
| Container image/build history accidentally contains secret | Blocked before publishing |
| Backend lacks permission to read Payments secret | Secret store returns permission denied |
| Backend fetches secret with right identity | Receives only the permitted version |
| Secret manager timeout | Backend uses no weak fallback; fails closed |
| Client secret revoked by AS | Cannot request new tokens with old secret |
| New secret partially deployed | Per-replica version monitoring; safe rollback/transition exists |
| `private_key_jwt` signed with revoked old key | AS rejects old assertion |
| mTLS certificate expired | Never disable TLS verification to bypass error |
| RS introspection credential wrong | Distinguishes AS–RS error from inactive client token |
| Inactive token yet valid introspection credential | AS returns `active: false`, RS rejects request |
| Valid client authentication yet wrong audience | AS/RS still rejects per resource policy |
| Access token logged in HTTP instrumentation | Redaction ensures no raw token appears |
| Secret logged on error path | Emergency rotate + log fix workflow |
| Admin with only deployment view rights | Cannot read raw client secret unnecessarily |
| Two environments accidentally share secret | Policy/configuration error raised |
| AS/secret store outage simultaneously | Never grant access or skip token checks without proof |
| Rotation across parallel replicas | No version stuck using old secret past deadline |
| Credentials in backups past retention | Appropriate deletion/destruction process exists |

Tests must include **negative cases**: not only verifying valid clients obtain tokens, but also checking clients with missing secrets, wrong secrets, revoked secrets, or RS credentials disallowed from introspecting out-of-scope tokens.

## 22. Pre-production checklist

### Client authentication model and methods

- [ ] Classify each OAuth client as public/confidential based on credential protection capability.
- [ ] Do not embed static client secrets in SPA/mobile/desktop packages.
- [ ] Public clients use PKCE flows per policy; never treat PKCE as client authentication.
- [ ] Confidential clients choose AS-supported auth methods with clear registration.
- [ ] Separate token-requesting credentials from introspection-calling credentials when design allows.

### Storage and distribution

- [ ] Secrets generated strongly, centrally managed, and never committed to Git/images/artifacts.
- [ ] Workloads retrieve credentials via secret manager or an equivalently evaluated mechanism.
- [ ] Use workload identity, TLS, RBAC, and least privilege.
- [ ] Separate dev/staging/prod, service, issuer, and credential purposes.
- [ ] Never log secrets, private keys, access/refresh tokens, or Authorization headers.
- [ ] Verify access permissions for backups, debugging, process memory, and CI logs.

### Lifecycle and operations

- [ ] Processes exist for issuance, activation, versioning, rotation, and revocation of credentials.
- [ ] Rotation tested across multiple replicas/regions; AS-appropriate overlap or cutover plan exists.
- [ ] Monitor private key/certificate expiry, credential versions, and client authentication errors.
- [ ] Execute incident response upon secret leaks, not merely deleting log lines.
- [ ] Secret store or AS failures never cause the system to skip authentication.
- [ ] RS fails closed when introspection is untrusted; distinguishes `active: false` from RS credential failures.
- [ ] Verify issuer, audience, scope, expiry, sender binding, and business permissions for opaque access tokens.

## 23. Self-check questions

**1. Is `client_id` a secret that must be encrypted like a client secret?**

No. `client_id` is an OAuth client identifier, not authentication proof. While operational metadata exposure may be limited, never use `client_id` as a password.

**2. Can `client_secret` be embedded in SPA source code if minified or obfuscated?**

No. Code and data sent to the browser can be read; an SPA is a public client by secret-keeping capability. Use authorization code + PKCE or a trusted backend depending on architecture.

**3. If the AS stores a hash/verifier of the client secret, why does the backend client still need a place to keep the original secret?**

The backend must be able to present/use the credential to authenticate; the AS only needs to verify it. Client and AS have **different storage needs**.

**4. Why shouldn't one shared secret be used for Orders, Payments, and introspection?**

Because one breach can expose permissions for all, complicating authorization, rotation, and purpose-specific auditing. Separating credentials reduces blast radius.

**5. Does a secret manager encrypting at rest guarantee safety if an attacker compromises the backend process?**

No. A process allowed to read or use the secret can be abused. Workload isolation, RBAC, monitoring, permission limits, and rotation are required.

**6. Does an HTTP `401` from the introspection endpoint due to wrong RS credentials prove the user's access token is invalid?**

No. That is an **RS–AS** error. A client token is only considered inactive when the AS returns a valid introspection response with `active: false`.

**7. Does changing a client secret automatically revoke all previously issued access tokens?**

Not implicitly. You must check AS policy and incident scope; credential rotation and token revocation are two separate actions.

**8. With private_key_jwt, does the AS need to store the client's private key?**

Normally no. The AS needs a trusted public verification key/JWKS; the client protects the private key.

**9. If a secret leaks in Git history, is simply deleting it in a new commit enough?**

No. The secret may already have been copied. You must revoke/rotate the credential and assess copies, pipelines, artifacts, and related tokens.

**10. Can a public client using PKCE be considered to have authenticated a confidential client identity?**

No. PKCE helps protect the authorization code; it does not turn a client ID or public app into a confidential client.

**11. The secret store times out and the backend has no valid credential left. Can subsequent requests be allowed to avoid downtime?**

Mandatory authentication cannot be skipped. Fail closed, perform bounded retries, or use **still-valid** cached credentials if policy allows.

**12. Does a high-entropy opaque access token reduce the need to protect the client secret?**

No. The two values protect two different boundaries. An exposed client secret can allow requesting **new** tokens, whereas an exposed bearer token can be presented at the RS while still valid.

## 24. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client types, client identifiers, client authentication, token endpoint, and grants.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): authorization code protection, especially for public clients.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523.html): JWT client assertions and signature verification.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): client authentication via mTLS and certificate-bound tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): authenticating/authorizing introspection callers and verifying opaque tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): protecting bearer access tokens and error responses.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): issuing tokens scoped to audience/resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): exchanging tokens by source/target and valid grants.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth security recommendations.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secrets management principles, least privilege, rotation, and auditing.

> **Key takeaway:** Credential storage in OAuth 2.0 is not just where a client secret is kept. It is **the boundary protecting client identity and AS usage rights**, from credential creation, workload distribution, runtime storage, rotation, to revocation during incidents. Public clients cannot safely hold static client secrets; confidential clients must protect secrets/private keys and authenticate using the right method. With opaque access tokens, **RS introspection-calling credentials** must be managed separately; successful client authentication does not replace checking `active`, audience, scope, expiry, and resource permissions.
