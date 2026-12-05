# Authenticating Confidential Clients

A **confidential client** is an OAuth 2.0 client capable of **keeping the client's own authentication credentials secret** or using an appropriate authentication method securely. Common examples are a web application with a backend, a machine-to-machine service running in a controlled environment, or a Backend for Frontend (BFF) that holds tokens and credentials server-side.

When a confidential client calls the **token endpoint** of the Authorization Server (AS), the AS may require the client to **prove its identity** using `client_secret_basic`, `private_key_jwt`, **mTLS** authentication, or another registered mechanism. Successful authentication tells the AS **which client is calling**, but **does not implicitly grant every scope, every audience, or prove end-user authorization**.

This lesson belongs to the **Client authentication** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The content connects confidential client authentication with the **opaque access token** issuance workflow, Resource Server (RS) verification via **introspection**, scope/audience control, expiration, revocation, caching, and fault tolerance.

> **Principle:** *Client authentication* proves **client identity to the Authorization Server**. *Access-token validation* proves **whether a token can be accepted at the Resource Server**. *Authorization* checks **whether the token and principal are allowed to perform a specific operation**. The three steps do not replace one another.

## 1. What does confidential client mean?

OAuth 2.0 classifies clients based on the **ability to protect credentials**, not solely on whether an application has a “backend” in an architecture diagram.

| Client type | Characteristics | Examples | Implications for client authentication |
|---|---|---|---|
| **Confidential client** | Can protect credentials, typically in a controlled server environment | Web backend, BFF, batch service, API worker | Can be required by the AS to authenticate using a registered method |
| **Public client** | Cannot reliably keep a secret distributed with the application | Pure SPA running in the browser, mobile/desktop applications distributed to users | A `client_secret` embedded in application code must not be treated as security proof; typically uses PKCE for the authorization code flow |
| **Multi-component hybrid client** | Has a public frontend and a secret-holding backend | SPA + BFF | Must identify **the component actually communicating with the AS** and where credentials are kept |

According to RFC 6749, the confidential/public characteristic must be determined by the **actual deployment**. A web application with JavaScript running in a browser does not become confidential just because it has a `client_id` or a string named `CLIENT_SECRET`.

### Three independent verifications

Example Orders Web application:

1. **AS authenticates the client:** `orders-web-backend` presents valid proof to the token endpoint.
2. **AS decides the granted scopes:** are the client and user (when applicable) permitted to receive `orders:read` for the Orders API?
3. **RS verifies the access token and access permissions:** the Orders API checks that the token is active, has the right audience/scope, and the principal is allowed to view `order-42`.

A perfectly authenticated client can still be denied `scope=payments:admin` by the AS, and an access token with `orders:read` can still be rejected by the RS when attempting to read orders belonging to another tenant.

## 2. Position of client authentication in OAuth 2.0

Consider an authorization code flow with a web backend:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser
    participant C as Confidential Web Client
    participant A as Authorization Server
    participant R as Orders API (Resource Server)
    U->>B: Chọn xem đơn hàng
    B->>C: Yêu cầu bắt đầu đăng nhập/cấp quyền
    C->>C: Tạo state và PKCE verifier/challenge
    C-->>B: Redirect đến AS /authorize
    B->>A: response_type=code + PKCE challenge
    A->>U: Xác thực và xin quyền nếu cần
    A-->>B: Redirect về client với code, state
    B->>C: Callback code, state
    C->>C: Kiểm tra state, issuer, ngữ cảnh và PKCE verifier
    C->>A: POST /token + code + code_verifier + client authentication
    A->>A: Xác thực client + kiểm tra code/PKCE/quyền
    A-->>C: Opaque access token
    C->>R: Authorization: Bearer <access token>
    R->>A: Introspection bằng credential/quyền của RS khi cần
    A-->>R: active, scope, aud, sub... theo hợp đồng
    R->>R: Kiểm tra audience, scope, thời hạn, ACL
    R-->>C: Dữ liệu hoặc lỗi truy cập
```

The diagram shows there are **two distinct authentication relationships**:

- **Confidential client → AS/token endpoint:** the AS authenticates the client requesting or exchanging a token.
- **Resource Server → AS/introspection endpoint:** the AS authenticates and **authorizes the RS** requesting token status. The RS's credentials may be managed as separate OAuth client credentials, but must not be treated as the user-facing application's credentials.

The **Bearer access token** that the client sends to the RS is a different type of credential from the `client_secret`/JWT assertion/certificate used to authenticate the client at the AS. The RS should not require sending the client's `client_secret` with every API request, unless there is a separate explicitly designed and properly protected protocol.

## 3. How do client identity, client authentication, and user authentication differ?

| Concept | Question | Typical proof | Where processed |
|---|---|---|---|
| **Client identification** | Which client does the application claim to be? | `client_id` | Used by AS to look up configuration; **not yet authentication** |
| **Client authentication** | Does the caller prove it is the registered client? | Secret, private key signature, mTLS cert | AS/token endpoint or endpoint requiring client authentication |
| **Resource owner authentication** | Which user has logged in? | Authentication session, MFA, login factors | AS/Identity Provider per the corresponding flow |
| **Token validation** | Is the current access token eligible for use? | Introspection or local JWT verification | RS coordinating with AS if needed |
| **Authorization** | Does the principal have permission to perform the action on the resource? | Scope, audience, tenant, ownership, ACL | AS when granting permissions and RS when handling resources |

**`client_id` is not a secret.** Anyone can know and send a registered client ID; the AS must verify **authentication proof** for a confidential client, and must not use the condition "client ID exists in the database" to consider it authenticated.

### Authorization code grant and client credentials grant

In the **authorization code grant**, a confidential client can exchange a code for a token after proving its identity to the AS, while the client must also send the correct `code_verifier` to satisfy PKCE. Client authentication **does not replace PKCE**, and PKCE **does not prove a public client possesses a client secret**.

In the **client credentials grant**, the client/service itself is the party requesting permissions and **client authentication is a requirement of the flow**. The access token may represent a service principal without an interactive user. The AS must still verify scope, audience, and client policies.

## 4. Preparation before authenticating a confidential client

A confidential client needs to be **registered with the AS** with appropriate details. Conceptual configuration:

```yaml
oauth_client:
  client_id: "orders-web-backend"
  client_type: "confidential"
  token_endpoint_auth_method: "client_secret_basic"
  redirect_uris:
    - "https://app.example.com/oauth/callback"
  grant_types:
    - "authorization_code"
    - "refresh_token"
  allowed_scopes:
    - "orders:read"
    - "orders:write"
  allowed_resources:
    - "https://api.example.com/orders"
  client_secret_ref: "secret-manager://oauth/orders-web-backend"
```

This is an **illustrative model**, not a standard configuration format for every AS. It is necessary to distinguish:

- `client_id` identifies the registered entity.
- `token_endpoint_auth_method` specifies **the authentication method the AS will accept**.
- `client_secret_ref` is only a reference to the secret store; **do not put the actual secret value into source code**.
- `allowed_scopes` and `allowed_resources` constrain the permissions **allowed to be requested**, which does not mean those permissions **are always granted**.
- `grant_types` restricts the flows the client is allowed to use; merely proving identity does not permit using every grant.

In a production environment, it is also necessary to specify trusted issuer/AS, TLS connections, credential governance, lifetime, rotation procedures, and permissions to call endpoints such as token, introspection, and revocation.

## 5. Common confidential client authentication methods

| Method | Proof | Advantages | Controls needed |
|---|---|---|---|
| **`client_secret_basic`** | Client ID/secret via HTTP Basic at the token endpoint | Common, simple, broadly compatible | Shared secret, TLS, log protection, and rotation |
| **`client_secret_post`** | Client ID/secret in the POST form body | Available in some AS/clients | Avoid if better methods exist; body is easily logged when misconfigured |
| **`client_secret_jwt`** | JWT assertion signed with a shared secret | Does not send raw secret like Basic/Post in each request | Secret quality, signing and claim verification, replay, key management |
| **`private_key_jwt`** | JWT assertion signed by the client with a private key | AS does not need to store a shared client secret; suited for key management | KMS/HSM, public key/JWKS, algorithms, `aud`, `exp`, `jti`, and rotation |
| **mTLS client authentication** | Client proves possession of the TLS certificate's private key | Based on authentication at the TLS connection; can be used with certificate-bound tokens | Policy-based PKI/certificate pinning, TLS proxy, renewal, availability |
| **Other extension methods** | Per AS contract | Supports specialized environments | Only use if both client and AS support and security-test it |

**No single method fits every platform.** Most importantly, the client uses **the exact method registered with the AS**, the proof is properly verified, it is not leaked, and there is no "fallback" to a weaker method when authentication fails.

### `client_secret_basic` vs. `client_secret_post`

According to RFC 6749, a client issued a password/secret can use HTTP Basic; the AS must support this method for clients issued a client password per the standard's rules. Putting the secret in the **request body** is supported but **not recommended**, and should be limited to situations where the client cannot use Basic or AS policy requires it.

Do not put secrets in the **query string**, because URLs easily enter history, proxy logs, analytics, and referrers.

## 6. Authenticating with client_secret_basic

A token endpoint request from a confidential client might use:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-cua-client-id-va-client-secret-duoc-encode-dung-chuan>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

In the example, `Authorization` is **HTTP Basic to authenticate the OAuth client at the AS**, not a Bearer access token used with the RS.

### How to construct Basic credentials properly

According to **RFC 6749 Section 2.3.1**, the client ID and client password must be processed with **`application/x-www-form-urlencoded`** before being placed into the HTTP Basic structure. Then the AS decodes and matches against the registered client information.

Conceptual description:

```text
encoded_id     = form_url_encode(client_id)
encoded_secret = form_url_encode(client_secret)

basic_material = encoded_id + ":" + encoded_secret
basic_header   = "Basic " + BASE64(UTF8(basic_material))
```

Simply concatenating raw `client_id + ":" + secret` and Base64-encoding is not safe for every credential containing special characters. Use a trusted OAuth library and test compatibility with the AS.

### Signs of successful authentication

The AS identifies the client identity from HTTP Basic and checks the secret **before** deciding whether to issue a token. When a `client_credentials` request also meets grant/scope/resource policy, the AS can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_N7r4mP2wL...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "inventory:read"
}
```

The token `opq_N7r4mP2wL...` here is an illustrative **opaque access token**. It **does not prove that the client's secret is embedded in the token**. The AS can store metadata linking the token to `client_id`, scope, audience, expiration, and revocation status.

### Common mistakes

- Forgetting to send the Basic header because an HTTP interceptor strips `Authorization`.
- Confusing `Authorization: Bearer` with `Authorization: Basic` when calling the token endpoint.
- Secrets containing `:`, `+`, or Unicode characters and the library encodes them incorrectly.
- Correct client ID, but the secret has been rotated, revoked, or sent to the wrong environment.
- Secret gets logged in request debugging, reverse proxies, or exception errors.
- Using one shared secret for hundreds of applications, making incident containment difficult.

**Do not use HTTP Basic authentication for business APIs just because the confidential client used Basic at the token endpoint.** When calling the RS, the application normally sends the **Bearer access token** issued by the AS.

## 7. Authenticating with client_secret_post and its limitations

Some AS implementations allow the form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-worker&client_secret=<secret>&scope=inventory%3Aread
```

The difference: the credential resides in the **request body**, not in the HTTP Basic header. This may suit some legacy systems, but requires controlling logs, API gateways, APM, and tracing because the body is easily captured if request content logging is enabled.

**Do not use two client authentication methods simultaneously in a single request.** RFC 6749 requires clients **not to use more than one authentication method in the same request**. For example, sending both a Basic header and `client_secret` in the body may be rejected by the AS as ambiguous or a policy violation.

### When should client_secret_post not be used?

- When a library is already available supporting `client_secret_basic`, `private_key_jwt`, or mTLS per the contract.
- When the system logs the entire form body at proxies/monitoring without guaranteed secret redaction.
- When the operations team cannot manage the secret lifecycle or control read access to request logs.

Even when credentials are form-encoded, **form encoding is not security encryption**. A TLS connection and storage protection remain mandatory.

## 8. Authenticating with private_key_jwt

The **`private_key_jwt`** method uses a JWT assertion that **the confidential client signs with a private key**. An AS that has registered or trusts the client's public key verifies the signature and claims, thereby authenticating the client without needing a shared secret sent directly on every request.

An illustrative token request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread&client_id=inventory-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<jwt-assertion-duoc-ky-boi-client>
```

**This is not a bearer access token**: `client_assertion` is authentication proof at the token endpoint. The example body uses form URL encoding of the assertion type parameter; detailed encoding must follow the client library and endpoint.

### Claims to understand

Illustrative JWT assertion payload:

```json
{
  "iss": "inventory-worker",
  "sub": "inventory-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1924988400,
  "exp": 1924988460,
  "jti": "unique-client-assertion-id-8f42"
}
```

| Claim | Role | Checkpoints |
|---|---|---|
| `iss` | Party creating the assertion | Must identify the client per `private_key_jwt` rules/contract |
| `sub` | Subject of the assertion | For JWT client authentication, usually the client ID |
| `aud` | AS/token endpoint receiving the assertion | Must match the audience required by the AS; do not sign for an arbitrary endpoint |
| `exp` | Expiration time of the assertion | AS rejects expired assertions |
| `iat` | Creation time (when present) | Control clock skew and lifetime per policy |
| `jti` | Assertion ID (when present) | Use replay detection mechanisms per policy |

With this method, the AS must verify the **signature and allowed algorithms**, match against the **registered public key/JWKS of that specific client**, and validate time/audience claims and other constraints. Do not trust an arbitrary key URL inside the token to select the verification key. Anti-replay policy based on `jti` or an equivalent mechanism is needed if the AS requires it.

**A JWT assertion used for client authentication is different from a JWT access token.** In this module, the AS can authenticate the client using a JWT assertion while still **issuing an opaque access token** for the RS. There is no contradiction.

### Private key management

- Generate keys in a controlled environment, preferring **KMS/HSM** where appropriate.
- Keep private keys on the server; do not put them into public clients or CI logs.
- Register public keys/JWKS with the AS through an authorized process.
- Restrict allowed signing algorithms and verify `kid` matches the client's key.
- Support key rotation with a controlled transition window.
- Monitor signature errors, wrong `aud`, and expired assertions.

`private_key_jwt` reduces reliance on shared secrets, but **does not mean private keys can be managed carelessly**. If a key is stolen, an attacker can forge valid assertions until the key is disabled and related policies take effect.

## 9. Authenticating a confidential client with mutual TLS (mTLS)

**Mutual TLS** allows both sides of a connection to authenticate via certificates and prove possession of the private key during the TLS handshake. In OAuth 2.0, **RFC 8705** describes mTLS client authentication and certificate-bound access tokens.

```mermaid
sequenceDiagram
    participant C as Confidential Client
    participant T as TLS/AS Gateway
    participant A as Authorization Server
    C->>T: Thiết lập TLS + client certificate
    T->>T: Kiểm tra chứng chỉ và bằng chứng private key
    T->>A: Ngữ cảnh mTLS đã xác minh qua kênh tin cậy
    C->>A: POST /token, grant_type=client_credentials
    A->>A: Ánh xạ certificate với client đã đăng ký
    A-->>C: Opaque access token nếu grant/policy hợp lệ
```

The diagram illustrates that the TLS gateway can be deployed alongside the AS or separately; in practice, it must be ensured that the AS receives **the verified TLS context** from the gateway over a secure mechanism, and does not trust certificate headers forged by an Internet client.

### Two client authentication variants supported by the standard

RFC 8705 describes:

1. **PKI mutual-TLS client authentication:** the AS relies on certificate rules per registered configuration, chain/allowed identity attributes.
2. **Self-signed certificate mutual-TLS client authentication:** the AS verifies a registered self-signed certificate using the corresponding key/certificate, rather than relying solely on a shared PKI CA.

Depending on the method, the client may also need to send `client_id` in the request so the AS knows which registration record to match the certificate against. Implementations must follow the exact profile, endpoint aliases, and AS guidelines.

### mTLS client authentication vs. certificate-bound access token

This is an important distinction:

- **mTLS client authentication** proves the client possesses the certificate key **when talking to the AS**.
- **Certificate-bound access token** binds usage rights of the access token to a client-side certificate so the **RS checks additional proof when using the token**.

The two features are related but **are not automatically the same thing**. A system can use mTLS to authenticate the client at the token endpoint **without** issuing certificate-bound access tokens; conversely, when issuing certificate-bound tokens, the AS and RS need a clear binding verification contract.

With an opaque access token, the AS can provide binding information via introspection, such as `cnf` metadata per the supported profile/contract. The RS must verify whether the **request's actual TLS certificate** matches the binding proof. Simply checking `active:true` is insufficient for a token issued as sender-constrained.

### What should be checked when operating mTLS?

| Risk | Controls needed |
|---|---|
| Certificate expiration | Manage renewal ahead of expiration, alerting, and phased rollout |
| Incorrect certificate chain or identity | Verify against registered policy; do not trust every certificate issued by an arbitrary CA |
| TLS termination at the gateway | Authentication context must be transferred securely, preventing header spoofing |
| Multiple client instances | Provision, scope, and rotate certificates/keys appropriately |
| Private key exposure | Revoke/rotate keys, block impersonated client, investigate issued tokens |
| Certificate rotation while bound tokens are still alive | Assess impact on unexpired tokens and RS verification |
| Multi-region AS/RS | Check consistency of certificate configuration and revocation |

## 10. Confidential clients should still use PKCE

A common misconception is **“since the client already has a secret, the authorization code cannot be stolen or exchanged illegally”**. Client authentication makes it harder for an attacker to impersonate the client at the token endpoint, whereas **PKCE** creates an additional binding between the authorization request and the token exchange.

In the authorization code grant:

1. The client generates a high-entropy random `code_verifier`.
2. The client sends `code_challenge`, usually using `S256`, in the authorization request.
3. The AS associates the challenge with the authorization code.
4. The client sends `code_verifier` when exchanging the code.
5. The AS verifies that the verifier produces the correct challenge **and** authenticates the confidential client per the registered method.

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

Example code-exchange request with both PKCE and Basic:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=cd_8Hk1p2...&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

**Having both client authentication and PKCE in the same request does not violate the “one client authentication method” rule**: PKCE is an **authorization code binding**, not a replacement method for secret/mTLS/private-key JWT in client authentication classification.

Besides PKCE, the client must still verify `state` or an appropriate transaction-binding measure, issuer in multi-AS environments, `redirect_uri`, and code expiration/single-use.

## 11. Client credentials grant: authenticating the client without automatically granting all permissions

The **client credentials grant** is a common flow for confidential clients in service-to-service communication. Example inventory sync worker calling the AS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <inventory-worker-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

After the client is authenticated, the AS must also check:

- Is `inventory-worker` registered to use `client_credentials`?
- Is scope `inventory:read` permitted in the client's policy?
- Which resource/audience will the token be used for?
- Is the client's tenant/service principal allowed to access the requested data environment?
- What lifetime, binding, and revocation rules does the token have?

The AS can reject a scope or audience even when credentials are valid. An allowed response:

```json
{
  "access_token": "opq_s8L4wN6q...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

**Do not simulate an end user with `sub=user-admin` just because the client has been authenticated.** In M2M, the appropriate principal is usually the client/service. The RS must have a clear policy to handle tokens unrelated to an interactive user.

### How do scope and audience relate?

| Condition | Question RS/AS needs to answer |
|---|---|
| **Client authentication** | Is this truly the registered `inventory-worker`? |
| **Grant policy** | Is the client allowed to request a token via client credentials? |
| **Scope** | Was the token issued `inventory:read` or `inventory:write`? |
| **Audience** | Is this token intended only for Inventory API, or can it be used on another API? |
| **Token state** | Is the token still active, not expired or revoked? |
| **Business authorization** | Is this service allowed to read inventory data belonging to a specific tenant? |

**Client authentication is a condition at the issuance stage, and does not automatically replace the remaining conditions at the Resource Server.**

## 12. Client authentication when using refresh tokens and revocation

A confidential client may receive a **refresh token** when AS policy and grant are appropriate. The refresh token is sent back to the **token endpoint** to request a new access token. Confidential clients must still authenticate using their registered method, unless another valid contract/protocol is defined.

Illustrative request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_Q7p9J4...
```

The AS needs to:

1. Authenticate the client against registered credentials.
2. Verify that the refresh token is valid, unexpired, unrevoked, and belongs to the right client/grant.
3. Constrain the scope/resource of the new access token per grant and policy.
4. Handle rotation/replay detection if the design applies it; do not return tokens to an impersonating client.
5. Protect the response and avoid logging raw refresh/access tokens.

**Successful client authentication does not permit using another client's refresh token.** The refresh token must be bound to the issued client/grant.

### Revocation endpoint

According to **RFC 7009**, a client can send a token revocation request to the AS. The AS may require client authentication where appropriate and must protect revocation within the right token/client domain. Example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_s8L4wN6q...&token_type_hint=access_token
```

**Revoking a client secret** and **revoking issued access tokens** are two potentially related operations, but **not implicitly the same**. If a secret is exposed, the operations team needs to decide whether existing access/refresh tokens, related sessions/grants, and other credentials must be revoked. The decision depends on AS policy, threat model, and session termination requirements.

## 13. With what identity does a Resource Server introspect tokens?

With opaque access tokens, the RS typically must verify tokens via **RFC 7662 Token Introspection**. That is a different relationship from the confidential client requesting tokens.

Orders API example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-orders-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_N7r4mP2wL...&token_type_hint=access_token
```

The AS authenticates **Orders RS** and decides whether the RS is authorized to introspect tokens in that context. Illustrative response:

```json
{
  "active": true,
  "client_id": "orders-web-backend",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**`client_id` in the response** may identify **the client that was issued the token**, not necessarily the `client_id` of the RS calling introspection. These are two distinct identities.

| Identity | Role | Example |
|---|---|---|
| OAuth client issued the access token | Party receiving the token and calling the API | `orders-web-backend` |
| Resource Server caller of introspection | Party querying token status at the AS | `orders-rs` |
| Subject/principal | User or application to which the permissions relate | `user-123` |
| Issuer/Authorization Server | Party confirming status and metadata | `https://auth.example.com` |

### Introspection does not replace audience and scope checks

The RS must not simply see `active:true` and return data. It needs to check:

- The response comes from a trusted AS.
- `active` has boolean value `true`.
- Audience is intended for Orders API; a token issued for Billing API must not be substituted.
- Scope `orders:read` matches the endpoint being called.
- Time constraints and lifetime per contract.
- The principal is allowed to view the specific order, matching tenant/ownership/ACL.

According to RFC 7662, `active` is a required field, while `scope`, `aud`, `sub`, `iss`, `exp` are optional metadata. If the RS needs this information but the AS does not provide equivalent reliable evidence, **do not self-grant access**.

## 14. Governing secrets, private keys, and certificates in production

A confidential client is only truly confidential if **authentication credentials are protected throughout their lifecycle**.

### Where should credentials be stored?

| Credential type | Preferred storage by environment | What not to do |
|---|---|---|
| Shared client secret | Secret manager/vault or appropriate runtime protection mechanism | Hardcode in source/repo, frontend, public Docker image |
| Private key for `private_key_jwt` | KMS/HSM or encrypted key file with restricted permissions, per risk model | Write keys to logs, CI artifacts, or mobile code |
| mTLS private key/cert | Protected key store, certificate manager, and server-side TLS config | Copy private keys into uncontrolled shared images/files |
| RS introspection credentials | RS's own secret store, separated by permission scope | Share application client secrets across all RSs |
| Refresh token | Backend token store with least-privilege access | Put refresh tokens into URLs, logs, telemetry |

Secret values in **environment variables** can be convenient, but can also leak through process dumps, debugging, deployment configs, or environment read permissions. This is a choice requiring threat model management, not automatically safe just because a variable is named `CLIENT_SECRET`.

### Credential governance principles

1. **One identity/credential per application and environment:** dev/staging/prod do not share the same secret.
2. **Least privilege:** the client is registered with exact grant types, scopes, audiences, and endpoint permissions.
3. **Minimal secret read permissions:** only workloads needing authentication may decrypt/use it.
4. **Key/secret rotation:** schedule rotation and support safe transition if the AS allows.
5. **Handling exposed credentials:** revoke, review tokens/grants, audit, check for abnormal access.
6. **Separate logs and telemetry:** do not log `Authorization` headers, client assertions, private keys, or raw bearer tokens.
7. **Protect copies:** backups, crash dumps, snapshots, and support/debug systems must not leak credentials.
8. **Test recovery:** AS failover or certificate rotation must not accidentally create an open-access state.

### Zero-downtime secret rotation

Example rotation plan for `client_secret_basic` when the AS supports **two simultaneous secrets**:

```text
T0: AS đang chấp nhận secret-A
T1: Đăng ký secret-B nhưng giữ secret-A có giới hạn
T2: Cập nhật client instances dùng secret-B
T3: Xác nhận mọi instance gọi token endpoint thành công với secret-B
T4: Vô hiệu hóa secret-A
T5: Theo dõi invalid_client và các instance cũ
```

Not every AS supports **two concurrent secrets**; you must adhere to the AS's actual capabilities. With `private_key_jwt`, rotation usually involves publishing/registering the new public key and withdrawing the old key. With mTLS, rotation needs to consider **still-living certificate-bound access tokens**, if any.

**Do not extend acceptance of old secrets/keys indefinitely** just to avoid deployment errors. The transition window needs to be governed and measured.

## 15. Client authentication failures and OAuth error codes

At the **token endpoint**, error codes have a different meaning from access token errors at the **Resource Server**. Reading the right boundary helps avoid misdiagnosis.

| Scenario | Endpoint | Common error | Primary cause |
|---|---|---|---|
| Valid client ID but wrong secret/private-key JWT/cert | AS token endpoint | `invalid_client` | Client authentication failed |
| Missing client authentication when required | AS token endpoint | `invalid_client` | Failed to prove client identity |
| Expired/reused code or wrong PKCE verifier | AS token endpoint | `invalid_grant` | Invalid grant/code; not automatically a wrong client secret |
| Requested client scope not allowed | AS | `invalid_scope` | Requested permissions invalid |
| Unsupported grant type | AS token endpoint | `unsupported_grant_type` | AS does not support that flow |
| Authenticated client not permitted to use grant type | AS token endpoint | `unauthorized_client` | Client/grant policy |
| RS receives revoked opaque access token or AS returns `active:false` | RS | `401`, `invalid_token` where appropriate | Inactive token |
| RS sees active token but missing scope | RS | `403`, `insufficient_scope` where appropriate | Insufficient API permissions |
| RS cannot introspect due to AS timeout | RS | `503` or appropriate dependency error | No fresh token verdict |

According to **RFC 6749 Section 5.2**, when a client attempts to authenticate using the **`Authorization` HTTP header** and fails, the AS must return **HTTP 401** with an appropriate **`WWW-Authenticate`**. Certain other `invalid_client` cases may have different statuses per standard rules and implementation.

Illustrative response example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth-token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
```

Do not return messages like “secret is correct but expired 4 days ago” or details sufficient to help an attacker probe accounts/credentials. The AS should safely log internal error categories, correlation IDs, and identified client IDs within permitted scope, without logging raw secrets.

### Do not turn AS errors into invalid tokens

Suppose the RS calls introspection and the AS returns HTTP 401 because **the RS's own credentials are wrong**. That **does not prove the user's access token is invalid**. The RS must reject because it cannot verify, but should classify this as an **RS–AS authentication error** rather than forcing the user to log in infinitely.

Similarly, if a confidential client fails to obtain an access token due to `invalid_client`, the proper fix is correcting credentials or client configuration, **not modifying scopes on the Resource Server** to bypass authentication.

## 16. Distinguishing client authentication from sender-constrained access tokens

A confidential client authenticated by the AS does not mean the access token carried to call an API **can only be used by that client**.

With a bearer token:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_N7r4mP2wL...
```

If the token is stolen and still valid, whoever holds the token can attempt to replay it at the RS. The fact that the AS knows `orders-web-backend` authenticated with a secret when issuing the token **does not allow the RS to automatically verify that the holder of the bearer token is that backend**.

A **sender-constrained access token** can be used when reducing replay is required:

- **mTLS certificate-bound access token** per RFC 8705: the RS checks binding against the TLS certificate on the API request.
- **DPoP** per RFC 9449: the RS checks proof of possession and key binding per profile, including signatures and required fields/anti-replay protections.

**DPoP is not implicitly a confidential client authentication method at the token endpoint.** It is a sender-proof mechanism for tokens per the protocol; a client may still have to authenticate using secret/private-key JWT/mTLS per its registered method.

In introspection, if a token is sender-constrained, the AS can expose binding metadata per contract; the RS cannot simply read `active:true` and skip verifying key possession.

## 17. When client authentication works, opaque tokens still need verification

Suppose `orders-web-backend` successfully uses `private_key_jwt` and receives an opaque access token:

```json
{
  "access_token": "opq_R4q7tF9...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

When the client sends the token to Orders API, the AS does not convert the entire client authentication process into permanent proof. The RS must verify the **specific access token**, because:

- The token can **expire** after `expires_in`/`exp`.
- The AS can **revoke** the token before expiration, even if the client credentials remain valid.
- The authenticated client might have received a token for a **different audience**.
- The token might only carry `orders:read` while the API requires `orders:write`.
- The principal might lose access to an order while the token is still active.
- Introspection cache might hold stale state from before the AS revoked it.

### Illustrative revocation timeline

```text
10:00:00  Confidential client xác thực thành công; AS phát token T
10:00:05  RS introspect T -> active: true, cache 30 giây
10:00:12  AS thu hồi T
10:00:20  RS có thể dùng cache còn hạn theo chính sách
10:00:35  Cache hết TTL
10:00:36  RS introspect lại -> active: false -> từ chối T
```

In the example, the RS observes the revocation approximately **24 seconds** late compared to the action at the AS. That is a cache tradeoff, not proof that client authentication at issuance failed.

### Unforgettable caching rules

| Rule | Reason |
|---|---|
| Cache introspection by issuer/AS, RS caller, audience, tenant, and context affecting results | Avoid using metadata from the wrong trust domain |
| Do not cache `active:true` beyond trusted `exp` | Avoid accepting expired tokens |
| Finite positive TTL clearly bounded by revocation requirements | Limit the acceptance window for revoked tokens |
| Do not cache AS timeouts/HTTP 5xx/HTTP 401 as `active:false` | Dependency errors differ from inactive token results |
| Do not automatically use stale entries past TTL when AS is disconnected | Missing proof does not mean token is active |
| Separate token cache from business permission cache | Scope/token state may not reflect current ACLs |

Take care to obey HTTP cache directives such as `Cache-Control` and the AS–RS contract. If the AS requires `no-store`, do not arbitrarily ignore the directive to increase cache hits without an approved design.

## 18. Security architecture: do not let one compromised client collapse trust boundaries

A hijacked confidential client or leaked credential can lead to an attacker requesting tokens within **the scope granted to that client**. Therefore, the design needs to limit **the blast radius** of each client identity.

```mermaid
flowchart TD
    A["Workload/service instance"] --> B["Secret manager hoặc khóa HSM/KMS"]
    A --> C["AS token endpoint"]
    B --> A
    C --> D{"Client authentication hợp lệ?"}
    D -- "Không" --> E["invalid_client; không cấp token"]
    D -- "Có" --> F{"Grant, scope, audience, tenant được phép?"}
    F -- "Không" --> G["Từ chối cấp quyền"]
    F -- "Có" --> H["Phát opaque access token với lifetime giới hạn"]
    H --> I["Resource Server nhận Bearer"]
    I --> J["Introspection/cache còn hạn"]
    J --> K{"Token active + đúng aud/scope + ACL?"}
    K -- "Không" --> L["Từ chối truy cập"]
    K -- "Có" --> M["Xử lý tài nguyên được phép"]
```

Important defense layers:

1. **Each workload has its own client identity** instead of sharing one secret across the entire platform.
2. **Least-privilege allowed scopes and audiences**, avoiding `*` or admin permissions for ordinary workers.
3. **Restricted grant types**, e.g., a batch service does not need the authorization code grant if it only uses client credentials.
4. **Clear endpoint permissions**; an authenticated client does not by default have permission to introspect all tokens.
5. **Credential rotation and emergency revocation** with operational procedures, not leaving secrets valid indefinitely.
6. **Monitor IP/workload/token-issuance load anomalies** to detect credential abuse.
7. **Risk-appropriate token lifetimes and revocation**; the AS can revoke tokens/grants upon detecting intrusion per policy.
8. **Full verification at the RS**, even for tokens from internal clients.

**Do not send the client secret alongside the opaque token to the RS** expecting the RS to re-authenticate the client with that secret. That increases the credential exposure surface. The RS verifies tokens via the proper protocol, while proof-of-possession requirements must be designed separately.

## 19. Handling client authentication failures and fault tolerance

### AS/token endpoint failure scenario

If a confidential client is requesting an access token and the AS times out, there is no evidence the AS issued a new token. The client must not fabricate an access token from `client_id` or create an empty bearer token to call APIs.

An appropriate procedure:

- Apply **timeouts** and **bounded retries** for transient errors.
- Only retry requests with safe semantics; for token creation operations, consider request IDs, idempotency/AS contracts where needed to avoid unintended token issuance.
- **Do not retry continuously** on `invalid_client` or wrong secrets; credentials or configuration must be fixed.
- Have metrics distinguishing 401 errors from client authentication vs. 5xx/timeouts.
- Maintain **valid, permitted tokens** per policy; do not use expired or known-revoked tokens.
- Use circuit breakers/backoff to avoid request storms when the AS is degraded.

### RS/introspection failure scenario

If the client already has an opaque access token but the RS cannot contact the AS to introspect:

```text
RS has valid positive introspection cache:
    use within permitted TTL and recheck audience/scope/ACL

RS has no valid cache and AS is unavailable:
    do not grant access
    return appropriate dependency error (for example HTTP 503)

RS receives active:false from trusted AS:
    reject access token

RS receives active:true with insufficient metadata:
    do not infer missing scope/audience; reject or handle contract error
```

**Do not conflate “client authentication failed at token endpoint” with “token introspection unavailable at RS”**. The two failures need different resolution owners and different error codes.

### Secret rotated but one instance still uses old secret

Instances with the old secret may receive `invalid_client`. Do not enable `client_secret_post` or disable authentication just to “save” traffic. Perform rolling deployment, check secret status on each workload, clear configuration caches, and complete rotation following the proper process.

### Incident and diagnostic guide table

| Symptom | Possible source | What to check first |
|---|---|---|
| All token requests return `invalid_client` | Wrong secret/key/cert or AS config changed | Credential ref, registered method, expiration time |
| Only one instance fails with `invalid_client` | Unsynchronized rotation, stale workload | Deployment version, secret version, cert version |
| `private_key_jwt` wrong `aud` or `exp` | Client assertion constructed incorrectly | AS-required audience, clocks, lifetime, and key |
| mTLS handshake fails | Certificate/CA/transport | Cert chain, expiry, TLS termination, and routing |
| Token endpoint returns `invalid_grant` | Code/redeem/PKCE/refresh token | Do not blame client secret by default |
| Client obtains token but RS returns 403 | Insufficient scope/ACL | Actual granted scope and business permissions |
| Client obtains token but RS returns 401 | Token invalid/expired/revoked/wrong audience per policy | Introspection/RS response, without leaking raw token |
| RS returns 503 due to AS introspection error | Verification dependency | RS credentials, AS health, cache TTL, network |
| After revoking client secret, old tokens remain active | AS policy does not auto-revoke access tokens | Client/grant revocation and RS TTL |

## 20. End-to-end example: Inventory Worker and Orders Web

The system has two confidential clients:

| Client | Authentication method | Grant | Allowed scopes | Audience |
|---|---|---|---|---|
| **Inventory Worker** | `private_key_jwt` | `client_credentials` | `inventory:read` | Inventory API |
| **Orders Web Backend** | `client_secret_basic` or mTLS per registration | `authorization_code`, `refresh_token` | `orders:read`, `orders:write` | Orders API |

### Scenario A — Inventory Worker is issued a token

1. The worker creates a signed client assertion using a secure private key.
2. The worker calls the token endpoint with `grant_type=client_credentials` and `scope=inventory:read`.
3. The AS verifies the assertion/claims/audience, client registration, and scope/resource policy.
4. The AS issues a 5-minute opaque access token linked to the client, scope, and Inventory API audience.
5. The worker sends the Bearer token to the Inventory API.
6. The Inventory API introspects and only permits reading within the granted tenant/dataset.

If the worker sends this token to the Orders API, **the audience does not match**, even though the worker authenticated successfully with the AS.

### Scenario B — Orders Web Backend exchanges an authorization code

1. The backend initiates an authorization request with PKCE S256 and `state`.
2. The user completes login/consent per AS policy.
3. The backend receives the authorization code at the registered redirect URI and verifies `state`.
4. The backend exchanges the code via the token endpoint, sending `code_verifier` and **confidential client authentication** using the registered method.
5. The AS checks the single-use code, PKCE, client, redirect URI, grant, and permissions; then issues an opaque access token for the Orders API.
6. The Orders API introspects the token and checks `orders:read` along with permissions on the specific order.

If the client secret is exposed after token issuance, one must not infer that current tokens **are immediately self-revoked**. AS policy must be reviewed and incident response executed according to risk severity.

### Scenario C — RS introspects using an independent credential

The Orders API has its own introspection credential and does not use the Orders Web Backend's client secret. The AS only discloses metadata that the Orders API is permitted to see. When receiving a token created by Inventory Worker, the AS may return `active:false` in the Orders API context if that is the policy, or return metadata so the RS rejects due to wrong audience. **Do not use a result from one RS to implicitly grant permissions at another RS**.

## 21. Confidential client authentication test suite

Testing should cover both **AS behavior** and **RS behavior** after the AS issues an opaque token. Important cases:

| # | Case | Expected result |
|---:|---|---|
| 1 | Valid `client_secret_basic`, valid grant/scope | AS authenticates client and can issue token |
| 2 | Valid client ID, wrong secret | `invalid_client`, no token issued |
| 3 | Missing Basic/credentials when confidential client must authenticate | `invalid_client`, no token issued |
| 4 | Empty or truncated secret | Fails authentication |
| 5 | Client secret contains `:`/`+` characters, Basic library encodes properly | AS receives exact original credential |
| 6 | Both Basic header and `client_secret` in body simultaneously | Reject multiple authentication methods |
| 7 | Client registered for Basic but sends `client_secret_post` | Do not silently accept wrong method |
| 8 | Public SPA has hardcoded secret | Not treated as a true confidential client |
| 9 | `private_key_jwt` valid signature/registered key | AS proceeds to check claims/grant |
| 10 | JWT client assertion signed with key outside client registration | Reject |
| 11 | JWT client assertion wrong `aud` | Reject |
| 12 | JWT client assertion expired `exp` | Reject |
| 13 | JWT client assertion replayed per policy | Reject/block via replay mechanism |
| 14 | JWT client assertion uses disallowed algorithm | Reject |
| 15 | mTLS missing client certificate when required | Fails authentication |
| 16 | mTLS cert TLS-valid but does not match client registration | Reject client |
| 17 | mTLS TLS termination receives client-injected cert header | Do not trust forged header |
| 18 | Client credentials grant with valid auth but disallowed scope | Do not issue out-of-policy scope |
| 19 | Client credentials grant not registered for client | `unauthorized_client` or appropriate error |
| 20 | Authorization code exchanged with valid secret but wrong PKCE | `invalid_grant`, no token issued |
| 21 | Authorization code used a second time | Reject token exchange |
| 22 | Valid confidential client but callback `state` mismatch | Client blocks before token exchange |
| 23 | Refresh token belonging to another client | Do not issue new access token |
| 24 | Refresh token requesting scope expansion beyond old grant | Do not grant new permissions |
| 25 | Client secret rotated, new instance uses new secret | Token request succeeds per rollout |
| 26 | Old instance continues using disabled secret | `invalid_client`, alert |
| 27 | Issued token active, wrong audience at RS | RS rejects |
| 28 | Token active, right audience, missing scope | RS rejects `insufficient_scope` |
| 29 | Token active and right scope, different tenant/ACL | RS rejects |
| 30 | Token revoked at AS, RS cache expired | RS re-introspects and rejects |
| 31 | AS timeout on RS cache miss | RS fails closed, denies access |
| 32 | AS introspection returns 401 due to wrong RS credential | Do not confuse with `invalid_client` of application client |
| 33 | Bearer token stolen, no sender constraint | Confirm replay risk and mitigation policy |
| 34 | Certificate-bound opaque token missing right client cert at RS | RS rejects per sender-constraining policy |
| 35 | Client credential exposed/revoked | Incident response handles tokens/grants per policy, measures revocation ability |

**Assert side effects as well:** When client authentication, token verification, or authorization fails, no unauthorized token is issued and no sensitive business data is returned or modified.

### Given–When–Then example

```text
Given:
  client_id = "inventory-worker"
  token_endpoint_auth_method = "private_key_jwt"
  AS registered public key K1
  allowed_scope = "inventory:read"

When:
  a request sends a JWT client assertion signed by unregistered key K2
  with grant_type=client_credentials

Then:
  AS rejects client authentication
  AS does not issue an access token
  no raw assertion/private key is logged
  metrics classify the event as client authentication failure
```

## 22. Implementation and operations checklist

- [ ] Accurately determined **confidential vs. public** based on where credentials are actually stored.
- [ ] Confidential client registered with exact `client_id`, grant types, scopes, audiences, and client authentication method.
- [ ] Client ID is not treated as authentication proof.
- [ ] Token endpoint authenticates the client using **the exact registered method** before issuing tokens.
- [ ] Multiple authentication methods are not used simultaneously in a single request.
- [ ] `client_secret_basic` is properly encoded, transmitted over TLS; secrets are not put in URLs/logs.
- [ ] `client_secret_post` is only used when genuinely needed and AS-supported; body logging is controlled.
- [ ] `private_key_jwt` is signed with a registered key, verifying `iss`/`sub`/`aud`/`exp`, algorithms, and replay policy.
- [ ] mTLS verifies cert/client registration; proxy identity headers cannot be spoofed.
- [ ] Sender-constrained access tokens, if used, have binding/proof checked by RS independently of AS client auth.
- [ ] Authorization code grant has PKCE S256, `state`/issuer/redirect URI, and single-use codes.
- [ ] Client credentials only grant permissions within registered scope/audience/client policy.
- [ ] Refresh tokens are bound to the right client/grant; do not add scopes beyond original authorization.
- [ ] Client secrets/private keys/certificates are stored in a secure vault with least privilege, rotation, audit, and incident response.
- [ ] When secrets/keys are exposed, a process exists to decide revocation of issued access/refresh tokens rather than assuming it is automatic.
- [ ] RS introspection uses **separate** credentials and permissions; application client credentials are not sent to RS.
- [ ] Opaque access tokens are verified by RS via AS/trusted mechanism, checking `active`, issuer, audience, scope, expiration, and ACL/tenant.
- [ ] Introspection cache has bounded TTL and context-appropriate keys, not using stale entries past `exp` or caching AS errors as inactive tokens.
- [ ] AS failures without valid unexpired cache result in fail closed, never silent authorization.
- [ ] Metrics distinguish `invalid_client`, `invalid_grant`, `invalid_scope`, `invalid_token`, `insufficient_scope`, and infrastructure errors.
- [ ] Test suite covers client auth failures, credential rotation, scope/audience mismatch, revocation, replay, and failure modes.

## 23. Self-check questions

**1. An SPA contains `client_secret` in minified JavaScript. Is it a confidential client?**

No. Users or attackers can extract the secret from distributed code and runtime. Minification does not keep a secret confidential; a client is public if it cannot reliably protect credentials.

**2. The AS receives a valid `client_id=orders-web-backend` without authentication proof. Should it issue a token for the confidential client?**

No. `client_id` only identifies; the AS must require and verify the registered client authentication method.

**3. A confidential client successfully uses `client_secret_basic` when exchanging an authorization code. Can PKCE verification be skipped?**

No. Client authentication and PKCE protect different aspects. PKCE binds the authorization code to the transaction; the AS must enforce PKCE when required/registered in the request.

**4. `private_key_jwt` uses JWT. Must the AS issue a JWT access token?**

No. A JWT client assertion is solely a **client authentication method**. The AS can issue an opaque access token; the RS still uses introspection per contract.

**5. Inventory Worker is authenticated via mTLS and receives a token with `inventory:read`. Can the token be sent to Billing API?**

Not automatically. Billing API must check audience, scope, and business permissions; client authentication at the AS does not turn a token into one usable for every RS.

**6. An attacker steals a confidential client's opaque bearer token while the client secret remains safe. Can the token be replayed at the RS?**

Possibly, if the bearer token is still valid and no sender constraint or other control blocks it. Client authentication at the token endpoint does not automatically bind the bearer token holder at the RS.

**7. The AS rejects a client at the token endpoint with `invalid_client`. Does that mean all old access tokens of the client have been revoked?**

No. Old access token state and the current client authentication response are two separate things. The AS needs an appropriate revocation policy when credentials are exposed or disabled.

**8. The RS sends introspection and the AS returns HTTP 401 due to a wrong RS secret. Can it return “access token expired” to the user?**

No. The RS does not yet have a verdict on the token. It must fail closed and classify the RS credential/introspection error, not confuse it with an expired token.

**9. Can `client_secret_post` and `client_secret_basic` be used together to “increase security”?**

No. OAuth 2.0 requires clients not to use multiple client authentication methods in the same request. Choose one appropriate registered method and implement it properly.

**10. A token has `active:true`, correct scope, and correct issuer, but the user does not own the order. Should the Resource Server allow access?**

No. The RS must also verify permissions on the specific data, tenant, ownership, and business policies.

## Key takeaways

**Confidential client authentication is the mechanism by which an Authorization Server knows precisely which application or service is requesting a token**, using a secret, private-key JWT, mTLS, or registered method. This is only secure when credentials are protected, rotated, and appropriately scoped; **a client ID alone is insufficient**. With the authorization code grant, **PKCE and client authentication complement each other**. With the client credentials grant, client authentication does not replace evaluating the grant, scope, audience, and policy.

When the AS issues an **opaque access token**, the Resource Server must still verify status via trusted introspection, checking audience, scope, expiration, and business permissions. **Token revocation, caching, and AS outages** remain issues independent of whether the client authenticated successfully. For a secure system, you must protect the **client credentials**, **access tokens**, **RS–AS verification path**, and **final authorization decisions at the RS**.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636); [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
