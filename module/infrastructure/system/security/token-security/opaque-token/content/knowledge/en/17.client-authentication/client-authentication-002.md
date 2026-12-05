# Client Secret

## 1. What is a client secret, and what problem does it solve?

In OAuth 2.0, the **Client** is an application requesting an Authorization Server (AS) to grant access to resources. The AS needs to know **which Client is sending the request**, especially at the **token endpoint** and other sensitive endpoints. For certain types of Clients capable of protecting secrets, the AS can issue a **client secret** as a credential used for **client authentication**.

A **client secret** is a secret value linked to a Client identifier (`client_id`). When the Client sends credentials using the registered method, the AS verifies that credential to authenticate the Client. This is a mechanism for **authenticating the application at the AS**, not user login and not directly proving permission to call any particular API.

For example, the `report-worker` service periodically calls `reports-api`. The AS registers:

```text
client_id          = report-worker
client_secret      = <giá trị ngẫu nhiên bí mật do AS cấp>
token_endpoint_auth_method = client_secret_basic
allowed_grant_type = client_credentials
allowed_scope      = reports.generate
allowed_resource   = https://reports-api.example.test
```

The Client sends credentials to the AS to request an access token. The AS authenticates the Client **and proceeds to check the grant, scope, audience, and policy** before issuing the token. Then the Client uses the **access token**, not the client secret, to call `reports-api`.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the access token can be an **opaque token**: the Resource Server (RS) typically verifies it via **token introspection (RFC 7662)**. The client secret resides at **the Client-to-AS authentication step** or is sometimes used to authenticate an appropriately registered RS/introspection caller; it is **not content to be read from an opaque access token**.

> **Core principle:** A client secret helps the AS authenticate a Client that can keep secrets. It **does not replace** user authentication, authorization grant validation, PKCE, access token verification at the RS, scope, audience, or authorization on specific data.

## 2. Distinguishing client secret from other credentials and identifiers

| Component | Who uses it? | Purpose | Is it a secret? |
| --- | --- | --- | --- |
| `client_id` | Client, AS | Identifier of a registered Client | **No**; usually a public identifier |
| **Client secret** | Client able to keep secrets → AS | Authenticate the Client using a shared secret method | **Yes** |
| **Access token** | Client → Resource Server | Present credential for API access | **Yes**, especially Bearer tokens |
| **Refresh token** | Client → AS token endpoint | Request a new access token under a still-valid grant | **Yes** |
| **User password** | User → identity authentication system | Authenticate the user, not the Client | **Yes**, but not used in place of a client secret |
| **Authorization code** | Client → AS after authorization step | Exchange code for token, subject to flow constraints | **Sensitive and short-lived** |
| **PKCE code verifier** | Client → AS when exchanging authorization code | Prove the code exchange request matches flow initiation | **Kept confidential for the duration of the flow**, not a client secret |

A `client_id` is like an application registration name, **not a password**. Knowing only `client_id=report-worker` is not enough to impersonate a confidential Client if the AS requires client authentication.

Conversely, **having a valid client secret does not mean the Client is allowed to perform every action**. The AS can reject `scope=admin.write`, an unregistered resource, or a disallowed grant, even with valid credentials.

Do not confuse **Client Authentication** at the AS with the RS receiving requests:

```text
Client  --(client_id + client_secret)--> AS /token
Client  --(Bearer opaque access token)--> RS /protected-api
RS      --(credential của chính RS)----> AS /introspect
```

The three communication paths serve **three different purposes** and can use separate credentials.

## 3. Confidential Client and Public Client: deciding conditions

RFC 6749 distinguishes Clients based on the ability to **keep credentials secret**, not simply based on the name of the application type.

| Client Type | Example | Can a client secret be trusted to remain secret? |
| --- | --- | --- |
| **Confidential Client** | Web backend/BFF or backend service controlling its runtime environment | Potentially yes, if the secret exists only in a protected server environment |
| **Public Client** | Single-page application (SPA) running JavaScript in a browser | **No**; code/scripts and embedded values can be read |
| **Public Client** | Mobile/desktop application distributing binaries to user devices | **Cannot rely on a shared secret embedded in the application** |
| **Multi-component Client** | SPA frontend + backend holding tokens/secrets | Classify each component according to actual architecture and security boundaries |

### 3.1. Why can't a secret embedded in an SPA or mobile app authenticate the application?

When the same `client_secret` is packaged in a JavaScript bundle or binary distributed to all users, a user or attacker can:

1. Download the bundle or extract the application code.
2. Locate the value in source, network traces, memory, or binary.
3. Copy the credential and send requests directly to the AS.

In that case, the AS cannot treat knowledge of that value as **proof that a single Client is running in a protected environment**.

```text
SAI:
const CLIENT_SECRET = "secret-in-browser-bundle";

SAI:
Đưa cùng một client secret vào mọi bản cài mobile
rồi coi nó là bí mật không ai ngoài ứng dụng biết.
```

Instead, public Clients typically use **Authorization Code Flow + PKCE** and appropriate token protections. **PKCE is not a client secret**; it protects the authorization code flow against another party intercepting the code and exchanging it for a token without the corresponding code verifier. For confidential Clients, PKCE and Client authentication can **be used together**.

### 3.2. When can a frontend use a secret-holding architecture?

In the **Backend for Frontend (BFF)** model, the browser communicates with the backend via a protected session; the backend itself holds the client secret and performs the token exchange with the AS. The browser **must not download the client secret**, and the backend does not treat the user's session cookie as a client secret.

Moving the secret from the frontend to the server does not solve all risks: XSS/CSRF prevention according to the architecture, session protection, token store, HTTP redirects, and backend permissions are still required.

## 4. Client secret lifecycle: registration, provisioning, usage, and revocation

Client secrets need to be managed like any lifecycle-governed credential:

```mermaid
flowchart LR
    A[Đăng ký Client và phương thức xác thực] --> B[Cấp secret ngẫu nhiên]
    B --> C[Lưu an toàn ở Client và AS]
    C --> D[Xác thực Client tại AS]
    D --> E{Cần rotation?}
    E -- Không --> D
    E -- Có --> F[Cấp secret mới]
    F --> G[Triển khai secret mới, giới hạn overlap]
    G --> H[Thu hồi secret cũ]
    H --> D
    D --> I[Khóa/hủy Client khi không còn dùng]
```

At registration, the AS needs to store relevant attributes:

| Attribute | Example | Role |
| --- | --- | --- |
| `client_id` | `report-worker` | Client identifier |
| Client type | Confidential | Determines credential protection requirements |
| Token endpoint auth method | `client_secret_basic` | How the Client proves its credentials |
| Allowed grant types | `client_credentials` | Disallows arbitrary grants |
| Allowed scopes | `reports.generate` | Limits token issuance permissions |
| Allowed resources/audiences | `reports-api` | Prevents tokens from being used on the wrong API |
| Secret state | Active, rotating, revoked | Credential governance per policy |
| Secret metadata | Creation/expiration time, owner, version | Rotation, audit, and alerting |

The states/fields in the table are **internal governance examples**, not a mandatory schema of RFC 6749.

### Do not issue indefinite secrets by default

OAuth 2.0 does not mandate a fixed lifetime for all client secrets. Organizations must decide **lifetime, rotation mechanisms, revocation workflows, and ownership** based on risk. A secret unused for many months or belonging to a deleted Client should be revoked per policy.

## 5. The `client_secret_basic` method per RFC 6749

For a confidential Client issued a shared secret by the AS, the common approach is **HTTP Basic client authentication** at the token endpoint. RFC 6749 Section 2.3.1 requires the AS to support HTTP Basic to authenticate Clients issued a password under that mechanism; an AS may support additional methods.

### 5.1. Sample request

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-form-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports.generate
```

In `Authorization: Basic ...`, the Client passes the identifier and secret pair using HTTP Basic syntax. **Note on encoding:** OAuth 2.0 specifies that `client_id` and `client_secret` are first encoded using the `application/x-www-form-urlencoded` algorithm, then used as the HTTP Basic username/password. Do not arbitrarily concatenate the two raw strings if they contain special characters.

Conceptual syntax example:

```text
client_id     -> form_encode(client_id)
client_secret -> form_encode(client_secret)
basic_input   = form_encode(client_id) + ":" + form_encode(client_secret)
header        = "Authorization: Basic " + base64(basic_input)
```

**Base64 is not security encryption**. An HTTP Basic credential can be easily decoded; **HTTPS/TLS and credential protection** are mandatory in real designs. Do not copy this `Authorization` header into logs, traces, screenshots, support tickets, or error messages.

### 5.2. Why separate credentials from the body when possible?

`client_secret_basic` passes credentials via a dedicated header; many middleware tools can mask `Authorization` before logging. Even so, misconfigured proxies/APM can still record headers. Do not assume using a header is sufficient without TLS, redaction policies, and access controls.

A Client **must not use multiple client authentication mechanisms simultaneously in the same request** when the protocol/method disallows it. For example, do not send both `Authorization: Basic` and `client_secret` in the body hoping the AS picks the “better” one.

## 6. `client_secret_post`: supported in some cases but with tradeoffs

RFC 6749 allows an AS to **optionally** support sending credentials via body parameters such as `client_id` and `client_secret`. This method is commonly called `client_secret_post`:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.generate&client_id=report-worker&client_secret=<secret-form-encoded>
```

This is a **protocol example**, not a recommendation for default usage. RFC 6749 rates sending credentials in the request body as **NOT RECOMMENDED** and advises limiting usage to Clients unable to use HTTP Basic directly. If the AS requires `client_secret_post`, the body must be protected from logs, APM, proxies, error reporting, and auto-logging middleware.

| Question | `client_secret_basic` | `client_secret_post` |
| --- | --- | --- |
| Where is the credential located? | `Authorization` header | Form body |
| Is HTTPS still required? | **Yes** | **Yes** |
| Can it be logged? | Yes, if headers are logged | Yes, if bodies are logged |
| Considered the better default when using shared secrets? | Usually preferred | Only use when AS/contract supports it and with clear justification |
| Does it change Client permissions? | No | No |

**Never send a client secret in a query string**, because URLs routinely enter access logs, monitoring, history, and risk leaking during forwarding.

## 7. Client secret across OAuth grants

### 7.1. Client Credentials Grant

This is the classic case: a confidential Client uses its own credentials so the AS issues an access token for **the Client's own permissions**.

```mermaid
sequenceDiagram
    autonumber
    participant C as report-worker / Client
    participant A as Authorization Server
    participant R as reports-api / RS
    C->>A: POST /token + client_secret_basic
    A->>A: Xác thực Client, kiểm tra grant, scope và audience
    alt Credential và grant hợp lệ
        A-->>C: Opaque access token + expires_in
        C->>R: POST /reports + Bearer access token
        R->>A: POST /introspect + credential của RS
        A-->>R: active, client_id, scope, aud, exp
        R-->>C: Kết quả sau khi kiểm tra quyền
    else Credential/grant không hợp lệ
        A-->>C: OAuth error
    end
```

A valid client secret **does not force the AS to issue a token for every scope**. For instance, if `report-worker` is only allowed `reports.generate`, the AS must not additionally grant `users.delete` just because the Client proved its credentials.

### 7.2. Authorization Code Flow + PKCE

A **confidential web Client** may have to authenticate with a client secret when exchanging an authorization code at the token endpoint, **while simultaneously** providing `code_verifier` to satisfy PKCE:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-code-verifier>
```

**PKCE and client authentication address different risks.** PKCE proves the code exchange request is tied to the session that initiated the authorization flow; the client secret helps the AS authenticate the confidential Client. A public Client using PKCE does not thereby gain the ability to protect a shared secret placed in the browser.

### 7.3. Refresh Token Grant

When a confidential Client uses a refresh token to request a new access token, the AS needs to authenticate the Client per policy and verify that the refresh token was issued to that exact Client:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_A&scope=orders.read
```

A Client with a valid secret presenting a refresh token belonging to another Client **must not receive a new token**. Conversely, if a secret is exposed but the attacker lacks the refresh token, they may not be able to execute the refresh grant, yet can still exploit other grants the Client is permitted to use, such as `client_credentials`.

## 8. Client authentication at the introspection endpoint

With **opaque access tokens**, the RS can call the **token introspection endpoint (RFC 7662)** to ask the AS whether the token is active and what metadata it carries. Introspection can expose `scope`, `sub`, `aud`, and token status, so the endpoint must **be protected**.

In an architecture, the RS is registered with the AS as an **introspection caller** and uses a secret credential similar to a client secret:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_access_example&token_type_hint=access_token
```

Here:

- `token` in the body is **the Client's access token being verified by the RS**.
- The credential in `Authorization: Basic ...` is **the credential for the RS to authenticate to the AS**; only use it when the AS has registered/supported the corresponding method.
- The AS needs to **authenticate and authorize** the introspection caller, limiting the disclosed metadata.
- The RS must still verify `active`, issuer, audience, expiration, scope, and permissions for the request being processed.

**Do not use the frontend's client secret or a token-endpoint secret as a “universal permission” for every RS to read every token**. Separate credentials/registrations may be needed per RS, issuer, tenant, or introspection permission scope.

### Not every RS uses a client secret

The AS can protect introspection with mTLS or another method. RFC 7662 does not mandate that **every Resource Server must have a client secret**. What is mandatory from a design perspective is that **the caller is authenticated and authorized to query appropriate token information**.

## 9. How does the AS verify a client secret?

A request containing `client_id` and a secret must be verified by the AS via **the registered method**, not merely a string comparison inside a controller.

```mermaid
flowchart TD
    A[Request đến token/introspection endpoint] --> B{HTTPS và endpoint đúng?}
    B -- Không --> X[Từ chối]
    B -- Có --> C[Trích xuất duy nhất client auth method]
    C --> D{Phương thức được phép cho Client?}
    D -- Không --> Y[Client auth thất bại]
    D -- Có --> E[Tra thông tin đăng ký Client]
    E --> F{Secret hợp lệ và chưa thu hồi?}
    F -- Không --> Y
    F -- Có --> G{Client active và được phép tại endpoint?}
    G -- Không --> Z[Từ chối theo chính sách]
    G -- Có --> H[Tiếp tục kiểm tra grant/token và scope]
```

Minimum checks at the AS:

1. Identify a trusted **Client registration** by `client_id` and trust domain.
2. Ensure the request uses the registered Client auth method (e.g., `client_secret_basic`).
3. Verify the secret against securely stored data; only accept secrets that are **active**, not revoked or expired.
4. Check that the Client is active, allowed to call the endpoint, and allowed to use the corresponding grant.
5. Check **scope, audience/resource, grant, refresh token**, or introspection permissions depending on the request type.
6. Apply rate limiting, anti-brute-force controls, and audit logging free of credentials.

The AS should not allow **authentication bypass** simply because a request comes from an internal IP or includes a seemingly valid `client_id`. A common mistake is accepting `client_secret_post` even when the Client is registered solely for `client_secret_basic`, leading to inconsistent authentication policy.

### Storing secrets on the AS side

If the AS only needs to **verify** a client secret, it can store a **one-way derived representation** (e.g., an appropriate hash/HMAC) rather than having to store the raw secret. For high-entropy secrets, a properly key-managed digest/HMAC may be suitable; for weak human-chosen credentials, guessing countermeasures and appropriate password storage algorithms are needed. Secret verification should avoid leaking information via comparison timing or error messages.

Some specific protocols/methods may need the secret available as a key to compute MACs or perform other functions. Therefore **do not impose a single storage schema for all client authentication methods**; design around the actual verification method used, with least-privilege and key protection principles.

## 10. Generating, distributing, and storing client secrets

### 10.1. Generating hard-to-guess values

A client secret should have sufficiently high entropy, generated using a **CSPRNG**. Do not use timestamps, `Math.random()`, Client name plus year, default passwords, or a “complex-looking” string with a predictable pattern.

Illustrative Node.js example:

```javascript
import { randomBytes } from "node:crypto";

function generateStrongClientSecret() {
  // 32 byte = 256 bit ngẫu nhiên là một lựa chọn ví dụ,
  // không phải độ dài cố định do OAuth 2.0 bắt buộc.
  return randomBytes(32).toString("base64url");
}
```

Actual length depends on AS policy, CSPRNG, and attack risk. Secrets must be **provisioned, distributed, and stored over protected channels**. Do not repeatedly return the secret from a dashboard or API lacking clear administrative authorization.

### 10.2. Client-side storage

| Environment | Approach |
| --- | --- |
| Cloud backend | Secret manager/KMS-integrated store, read access via workload identity |
| Kubernetes | Appropriately encrypted/authorized secret store; restrict mount/env and audit |
| CI/CD | Secret vault and workload credentials; do not print secrets to build logs |
| On-prem service | Enterprise-approved vault/HSM or secret management mechanism |
| Browser/mobile public Client | **Do not treat embedded shared client secrets as safe**; use appropriate OAuth flows |

**Environment variables** can serve as a deployment channel in some environments, but do not inherently guarantee safety: environment variables can still appear in process dumps, pod configurations, diagnostics, or administration tools. A secret manager with rotation and narrow access rights is usually better than hardcoding or committing to a repository.

### 10.3. Preventing operational secret leaks

- Do not commit to Git, public config files, Docker image layers, or frontend bundles.
- Do not put client secrets into URLs, logs, HTTP error bodies, traces, screenshots, tickets, or support chats.
- Do not log raw `Authorization` headers when logging requests to the AS.
- Limit personnel and services with permission to view secrets; separate dev/staging/production environments.
- Do not reuse **the same secret** across multiple Clients or environments without special justification and controls.
- Pay attention to backups, crash reports, heap dumps, APM, and build pipelines.

## 11. Zero-downtime secret rotation

Client secrets may need to be changed periodically, when administrators leave the team, upon suspected exposure, or upon security policy changes. Safe rotation must account for both the **AS** and **Client instances** using the secret.

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / Secret Manager
    participant A as Authorization Server
    participant C1 as Client instance 1
    participant C2 as Client instance 2
    O->>A: Đề nghị cấp secret phiên bản v2
    A-->>O: Secret v2 qua kênh quản trị được bảo vệ
    Note over A: Nếu chính sách hỗ trợ overlap, v1/v2 cùng hợp lệ tạm thời
    O->>C1: Triển khai secret v2
    O->>C2: Triển khai secret v2
    C1->>A: Token request bằng v2
    A-->>C1: Thành công nếu grant và policy hợp lệ
    C2->>A: Token request bằng v2
    A-->>C2: Thành công nếu grant và policy hợp lệ
    O->>A: Thu hồi v1 sau khi xác minh rollout
    A->>A: Chặn xác thực bằng secret v1
```

### Implementation steps

1. **Inventory:** identify Client ID, owner, environment, active workloads, and auth method.
2. **Issue new secret:** via an authenticated, audited management UI/API; do not replace secrets in source files.
3. **Controlled deployment:** secret manager updates the Client, rolls out across instances, and verifies token requests.
4. **Limit overlap (if AS allows):** both secrets can be briefly co-valid to avoid downtime. This window increases the number of usable credentials, so keep it short and monitored.
5. **Revoke old secret:** verify no instances remain on v1; disable v1 at the AS and alert if requests using v1 continue.
6. **Clean up and audit:** remove v1 from vaults, pipelines, secondary configs, and backups per policy.

**Do not assume every AS supports two simultaneous secrets.** If the AS only permits one active secret, plan a synchronized cutover, or switch to a more suitable client authentication method with disruption-minimizing measures.

### Does secret rotation revoke issued access tokens?

**Not automatically in every system.** Changing the secret alters the **Client's ability to authenticate in future requests**. Already-issued opaque access tokens may remain valid until expiration or until revoked by the AS/policy. If a secret exposure is severe, consider **revoking related grants, refresh tokens, and access tokens** according to AS capabilities and the threat model.

## 12. Handling client secret exposure incidents

For a confidential Client using `client_credentials`, an attacker holding the client secret can attempt to request access tokens **on behalf of the Client** for grants/scopes permitted by the AS. Impact depends on granted permissions, additional constraints, and whether the attacker also gains access to other networks/keys.

Scenario: the `report-worker` secret accidentally appears in CI logs:

| Step | Action | Why |
| --- | --- | --- |
| **Detection** | Identify which secret leaked, Client ID, environment, and timestamp | Scope the impact |
| **Stop further leakage** | Restrict view access/delete logs per evidence-preservation workflow | Prevent further spread of the credential |
| **Revoke/rotate** | Disable the old secret and issue a new one via secure workflow | Block authentication requests using the old credential |
| **Assess issued tokens** | Check grants/scopes/audiences; revoke related tokens/refresh tokens when needed | Secret rotation does not always block issued tokens |
| **Investigation** | Check token endpoint, grants, request sources, anomalous frequencies, RS access | Look for signs of abuse |
| **Prevention** | Configure log redaction, secret scanning, restrict CI/CD permissions | Prevent recurrence |

**Do not return the exposed secret in incident reports or investigation logs**. Use controlled secret/version identifiers and request IDs. In multi-Client systems, **do not perform unnecessary mass revocations** without assessing scope, yet do not delay revoking a secret with evidence of exposure.

## 13. Alternatives to shared client secrets

A client secret is one way to authenticate a Client, **not the optimal choice for every environment and risk level**.

| Method | Principle | Strengths and limitations |
| --- | --- | --- |
| `client_secret_basic` | Shared secret via HTTP Basic to AS | Simple; must distribute, store, and rotate secrets |
| `client_secret_post` | Shared secret in form body | AS-dependent, easily leaked via body logs; should not be the default |
| `private_key_jwt` | Client signs JWT assertion with registered private key; AS verifies signature | No shared secret on both sides; must protect private keys, prevent assertion replay, manage keys |
| **mTLS client authentication** (RFC 8705) | Client presents certificate in two-way TLS connection | Suited for PKI-controlled machine-to-machine environments; complex certificate operations |
| **Public Client + PKCE** | Does not use shared secret as proof the Client keeps it confidential | Suited for browser/mobile; must protect flow, tokens, and device/XSS risks |

`private_key_jwt` is a client authentication method based on JWT assertions, described in related profiles such as RFC 7523 and applicable OIDC documents. **Do not confuse with JWT access tokens**: a JWT assertion authenticates the Client at the AS, not a bearer token issued to call an RS.

**DPoP** can bind access/refresh tokens to the sender's key in supporting systems, but **does not automatically replace all client authentication requirements** of a confidential Client. Similarly, PKCE protects the authorization code flow but does not prove a Client possesses a protected shared secret.

When choosing a method, weigh: whether the Client environment can keep secrets, key/cert management capability, anti-replay needs, exposure risk if credentials leak, and AS compatibility.

## 14. How do client secrets relate to opaque tokens, JWTs, and introspection?

Client authentication and **access token format** are two separate decisions:

| Topic | Opaque access token | JWT access token |
| --- | --- | --- |
| Can the Client use a client secret to request a token? | **Yes** if confidential Client and AS supports it | **Yes** under the same conditions |
| Is the client secret inside the access token? | **Should not/need not be** | **Must not embed shared client secret in claims** |
| What does the RS verify the token with? | Introspection or trusted state mechanism | Typically signature and claims, along with bindings and policies |
| Need to check scope/audience/expiry? | **Yes** | **Yes** |
| Does revoking the secret auto-invalidate access tokens? | Not guaranteed | Not guaranteed |
| When AS is disconnected? | Introspection cache misses may fail to verify | RS may verify locally if valid keys/metadata exist, per policy |

If the RS uses opaque tokens and introspection, **the OAuth Client's client secret** is not treated as a source of verification metadata. The AS evaluates the token, and the RS only accepts introspection results from a **trusted, protected endpoint** containing `active`, audience/scope/time, and necessary constraints.

A stolen client secret used to request new access tokens can produce **protocol-valid opaque tokens**. Therefore, security does not lie solely at RS introspection, but must be built across **Client registration, least-privilege permissions, Client authentication, token issuance monitoring, and API permission limits**.

## 15. Scope, audience, and grant remain barriers after client authentication

Client authentication answers **“did the request come from a Client with valid credentials?”**. It does not answer these questions:

- Is the Client allowed to use the `client_credentials` or `refresh_token` grant?
- Which **resource/audience** was the token issued for?
- Is the Client allowed to request scope `reports.generate` or `admin.delete`?
- Does a user have valid consent/permissions?
- Is the token expired, revoked, or sender-constrained?
- Does the RS permit the operation on the specific record?

For example, the AS verifies a valid secret for `report-worker`, yet the Client requests:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <valid-report-worker-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments.refund&resource=https%3A%2F%2Fbilling-api.example.test
```

The AS **must not issue a token for billing-api with `payments.refund` just because the secret is valid**. Disallowed scopes/resources/grants must be rejected per policy.

RFC 8707 describes **resource indicators** when requesting tokens in supporting systems. `resource` is a **Client request**, and does not prove a token will be issued for that resource. The RS must still verify audience, scope, and permissions afterward.

## 16. Distinguishing `invalid_client`, `invalid_grant`, and API errors

When the AS receives a token request, the error type indicates which step failed.

| Scenario | Example | Common OAuth error / outcome |
| --- | --- | --- |
| Wrong client secret or invalid auth method | Secret mismatch, Client revoked | `invalid_client` |
| Client not permitted to use this grant | Client attempts disallowed grant | `unauthorized_client` |
| Missing or duplicate parameters in request | Missing `grant_type` | `invalid_request` |
| Invalid requested scope | Requesting out-of-policy `admin.write` | `invalid_scope` where appropriate |
| Refresh token expired, revoked, or belongs to another Client | Valid secret but refresh token unacceptable | `invalid_grant` |
| Token endpoint infrastructure failure | Timeout, `5xx` | Operational error; do not assume Client credentials are wrong |
| RS receives invalid or expired access token | `active:false` after introspection | RS typically returns `401 invalid_token` |
| RS receives valid token missing scope | Missing `orders.write` | RS typically returns `403 insufficient_scope` |

Example AS rejecting Client authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-endpoint"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

For **Clients using the HTTP Authorization header**, RFC 6749 requires the AS to respond with `401` and an appropriate `WWW-Authenticate` when Client authentication fails. For some other methods, the HTTP status under OAuth error rules may differ; do not infer every `invalid_client` is always `401` under all circumstances.

**Do not log or return the wrong secret in error JSON**. Nor should you leak “Client ID exists but secret is wrong” via overly detailed messages or exploitable timing differences. Clients should handle `invalid_client` by checking credentials/rotation/config, **not retrying infinitely** to avoid locking accounts or overloading the AS.

## 17. Code example: confidential Client calling the token endpoint

This is an **illustrative Node.js example** showing how to retrieve a secret server-side and build Basic credentials using OAuth encoding. Do not deploy in browser-run JavaScript. In production, use a suitable OAuth library and integrate secret managers, connection management, audit, and retry policies.

```javascript
function formEncodeComponent(value) {
  // URLSearchParams thực hiện application/x-www-form-urlencoded.
  // Lấy phần value sau "x="; không encode lại dấu % lần thứ hai.
  return new URLSearchParams([["x", value]]).toString().slice(2);
}

function oauthBasicHeader(clientId, clientSecret) {
  const encodedId = formEncodeComponent(clientId);
  const encodedSecret = formEncodeComponent(clientSecret);
  const pair = encodedId + ":" + encodedSecret;
  return "Basic " + Buffer.from(pair, "utf8").toString("base64");
}

async function requestOpaqueAccessToken({ clientId, clientSecret }) {
  const body = new URLSearchParams({
    grant_type: "client_credentials",
    scope: "reports.generate",
    resource: "https://reports-api.example.test" // Chỉ khi AS hỗ trợ RFC 8707
  });

  const response = await fetch("https://auth.example.test/token", {
    method: "POST",
    headers: {
      Authorization: oauthBasicHeader(clientId, clientSecret),
      "Content-Type": "application/x-www-form-urlencoded",
      Accept: "application/json"
    },
    body: body.toString(),
    signal: AbortSignal.timeout(2500)
  });

  // Không log headers, body, clientSecret hay access_token.
  if (!response.ok) {
    throw new Error("oauth_token_endpoint_failure_" + response.status);
  }

  const tokenResponse = await response.json();
  if (typeof tokenResponse.access_token !== "string" ||
      tokenResponse.access_token.length === 0 ||
      tokenResponse.token_type !== "Bearer") {
    throw new Error("invalid_oauth_token_response");
  }
  return tokenResponse;
}

// Chỉ ví dụ đầu vào server-side:
// await requestOpaqueAccessToken({
//   clientId: process.env.OAUTH_CLIENT_ID,
//   clientSecret: secretManager.read("report-worker/client-secret")
// });
```

The code above assumes a runtime supporting `fetch` and `AbortSignal.timeout`, and does not add environment security mechanisms on its own. The client secret must come from a **protected secret store**, never committed or sent to the frontend. `resource` in the body is only appropriate if the AS supports RFC 8707; otherwise, omit the parameter and use another configured audience contract.

A real implementation also needs response size limits, JSON OAuth error classification, bounded retries, error body validation, ensuring credentials are not automatically forwarded across untrusted redirects, and restricting which AS endpoints can be accessed.

## 18. Monitoring and auditing Client authentication

Operations teams need visibility into Client authentication rejections, expiring secrets, and anomalous behavior **without exposing credentials**.

| Metric/event | Purpose | What to avoid |
| --- | --- | --- |
| `client_auth_success_total` | Measure frequency of successful Client authentication | Do not attach raw secrets |
| `client_auth_failure_total` by `invalid_client`/method | Detect wrong secrets, locked Clients, or guessing attacks | Do not log Basic headers |
| `client_secret_rotation_due` | Alert on rotation deadlines per policy | Do not display secrets on dashboards |
| `client_secret_version_usage` | Identify instances still using an old version | Use version IDs, not secret values |
| `token_endpoint_latency_ms` p95/p99 | Evaluate token request experience | Do not record request bodies containing credentials |
| `token_issuance_total` by grant/scope group | Detect Clients requesting unusual permissions | Do not create high-cardinality personal metadata labels |
| `introspection_auth_failures_total` | Monitor credentials between RS–AS | Do not mix with Client access token errors |
| `revocation_effectiveness_ms` | Measure time from revocation to RS blocking the token | Do not measure only when DB flips a flag |

Audit logs should include Client ID, environment, auth method, secret version ID, outcome category, request ID, and timestamp where appropriate. Do not log client secrets, access/refresh tokens, signed assertions, or personal data beyond necessary purposes. Limit retention duration and audit read permissions.

### Meaningful alerts

For example, after a rotation, the `invalid_client` rate rises in one backend cluster while another cluster continues succeeding. This is usually a sign of **unsynchronized secret rollout**, not a reason to turn off client authentication. Check the credential version on each instance and the AS endpoint it is calling.

## 19. Security checklist and testing for client secrets

| Scenario | Test step | Expected outcome |
| --- | --- | --- |
| Valid credentials | Client has correct secret, allowed grant and scope | AS issues token with policy-compliant permissions |
| Wrong secret | Send mismatched credentials | AS returns authentication error, issues no token |
| Missing secret when required | Confidential Client calls token endpoint without auth | AS rejects |
| Wrong auth method | Registered `client_secret_basic` but sends disallowed `client_secret_post` | AS rejects per policy |
| Send Basic and body secret together | Two client auth mechanisms in one request | AS rejects ambiguous request |
| Valid secret but disallowed grant | `client_credentials` not in allowed grants | AS issues no token |
| Valid secret but out-of-bounds scope | Request unregistered `payments.refund` | AS grants no out-of-policy permissions |
| Valid secret but wrong audience | Request resource of disallowed API | AS rejects/issues no token for that resource |
| Client disabled/revoked | Credential still matches old value | AS does not accept Client |
| Encoding with special characters | Secret contains `:`, `+`, `%`, or valid Unicode | Basic encoding/decoding per contract, no errors or bypassed checks |
| Public Client embeds secret | Inspect frontend bundle/mobile binary | Do not treat that secret as confidential Client proof |
| Rotation with overlap | v1/v2 briefly co-active if AS supports | Instances switch to v2, then v1 is blocked |
| Rotation without overlap | AS accepts only one active secret | Planned cutover, measure appropriate downtime and rollback |
| Secret exposed | Simulate secret appearing in CI logs | Revocation, audit, and issued-token assessment process exists |
| Refresh token belongs to another Client | Valid credentials but refresh token from wrong Client | AS rejects refresh |
| Access token issued before rotation | Unexpired unrevoked token | RS applies token state/policy, does not infer auto-invalidation |
| RS introspection auth wrong | RS uses wrong introspection credentials | AS discloses no metadata, RS fails closed |
| AS timeout/`5xx` | Token request gets no response | Client handles error, does not send secret to unknown endpoint |
| Log/tracing | Inspect gateway, APM, error reporter | Contains no Basic header or secret |
| Brute-force secret guessing | Many consecutive invalid credentials | Rate limiting, monitoring, no detailed info leak |

Combine **unit tests for encoding and parsers**, **contract tests with a mock AS**, **integration with a real AS**, and **rotation tests across multiple Client instances**. Evaluate both token issuance and RS impact, rather than checking only that the first token request succeeded.

## 20. Design scenario: SPA, BFF, and background worker

A commerce application has:

- **SPA** running in the browser to display orders;
- **BFF** managing sessions and calling APIs on behalf of the SPA;
- **background worker** generating nightly reports;
- **orders-api** and **reports-api** protecting data with opaque access tokens.

### Insecure approach

The SPA loads `CLIENT_SECRET` directly in JavaScript and calls `/token` itself. The worker and BFF share a single common secret. Every request to the AS has its raw Basic header logged for “debugging”.

Risks:

1. Users can extract the client secret from the bundle.
2. One leaked secret affects both the worker and BFF, making blast radius hard to determine.
3. Basic headers in logs can be decoded to obtain credentials.
4. Hard to rotate each workload independently and grant least-privilege scopes/audiences.

### Approach with clear boundaries

1. **SPA** uses a public Client flow with PKCE when architecture requires; receives no shared client secret.
2. **BFF** registers as a confidential Client, stores credentials in a secret manager, manages sessions with the browser, and only uses tokens with the right audience.
3. **Background worker** has its own Client registration and credentials, only granted `client_credentials` with scope `reports.generate`.
4. **RS** receives bearer opaque access tokens and introspects with the AS using **separate appropriate introspection credentials/registration**, not using the SPA's secret or worker's secret by default.
5. **AS** verifies Clients, restricts grants/scopes/audiences, writes audit logs, and supports rotation/revocation per policy.
6. **RS** verifies `active`, issuer, audience, scope, expiration, record permissions, and fails closed when unable to verify.

### Credential boundary table

| Component | Credentials permitted to hold | Must not do |
| --- | --- | --- |
| SPA/public Client | Flow/token data within appropriate protection scope | Hold shared client secret as confidential proof |
| BFF backend | Client auth secret/key issued by AS, tokens and sessions per policy | Push secrets down to browser or logs |
| Background worker | Separate credentials, narrow scope/resource | Borrow another Client's credentials to gain extra permissions |
| Orders API | Separate introspection credentials if AS requires | Treat an `active:true` token as usable for every API |
| Authorization Server | Client registry, secret/grant/token state | Accept wrong secrets or bypass post-auth policies |

**Design question:** If the worker's client secret leaks, what must the AS and RS do to stop further token requests and abuse of **tokens already issued before the incident**? Which step is credential rotation, which is revocation, and which is per-request authorization checking?

## 21. Common misconceptions

1. **“`client_id` is enough to authenticate the Client.”** No, this is usually just a public identifier.
2. **“Every OAuth Client must have a client secret.”** No. Public Clients cannot rely on embedded shared secrets as confidential.
3. **“With PKCE, client authentication is never needed.”** No. Confidential Clients can use both.
4. **“The client secret is the access token.”** No. The secret authenticates the Client to the AS; the access token calls the RS.
5. **“With a valid secret, the AS must grant every scope.”** No. Grant, scope, resource, and policy must still be checked.
6. **“Base64 in Basic encrypts the secret.”** No. Basic requires TLS and log/credential protection.
7. **“Sending the secret via body is safer in all cases.”** No. `client_secret_post` risks body logging and is not recommended by default.
8. **“Changing the secret revokes all old access tokens.”** Not implicitly; requires AS policy.
9. **“RS uses the same client secret as all OAuth Clients to introspect.”** Should not; introspection permissions and caller types must be governed.
10. **“The secret is safe because it doesn't appear in Git.”** Insufficient: it can leak via APM, heap dumps, CI, or mispermissioned secret stores.
11. **“Client Credentials Grant authenticates the end user.”** No. The token typically represents the Client/service itself.
12. **“If the AS is unavailable, allow tokens to preserve uptime.”** No. An RS without valid metadata must fail closed.

## 22. Self-check questions

1. How does a client secret differ from `client_id`, an access token, and a refresh token?
2. What is a confidential Client? Why can't an SPA keep a shared secret as security proof?
3. According to RFC 6749, how does `client_secret_basic` encode HTTP Basic credentials?
4. Why must Basic headers go over HTTPS and avoid logging?
5. In what situations is `client_secret_post` used, and what are its drawbacks?
6. Can a confidential Client using Authorization Code + PKCE still need client authentication? Why?
7. What else must the AS check besides the secret before issuing a `client_credentials` token?
8. When using the refresh token grant, does a valid secret allow a Client to use another Client's refresh token?
9. Must the credential the RS uses to introspect always be the client secret of the Client that received the access token?
10. Why does secret rotation not guarantee that previously issued access tokens become invalid?
11. What steps are included in an incident response procedure when a secret appears in CI logs?
12. How do `private_key_jwt` and mTLS differ from a shared client secret in their authentication mechanism?
13. How does an AS returning `invalid_client` differ from an RS returning `invalid_token`?
14. Which test cases help detect errors caused by multiple Client instances using two different secret versions?

**Key takeaway:** **A client secret is a shared secret that helps an Authorization Server authenticate a confidential OAuth Client**, typically at the token endpoint using `client_secret_basic`. The secret is not an access token, does not prove user identity, and **does not automatically grant permissions**: the AS must still check grant, scope, audience, and Client state. Public Clients should not rely on embedded shared secrets; confidential Clients need **CSPRNG secret generation, secret manager storage, TLS transmission, rotation, auditing, and revocation upon exposure**. With **opaque access tokens**, the Resource Server still verifies tokens via introspection or a trusted mechanism, enforcing `active`, expiration, issuer, audience, scope, and resource permissions; **never equate client authentication with token validation**.
