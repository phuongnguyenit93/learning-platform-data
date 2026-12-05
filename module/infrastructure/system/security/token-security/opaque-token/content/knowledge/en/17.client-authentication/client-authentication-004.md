# mTLS Client Authentication

In the **Client authentication** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson presents **mutual TLS (mTLS) client authentication**: how an OAuth client proves its identity using an **X.509 certificate and private key** when communicating with an **Authorization Server (AS)**. The lesson is based on **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens**, while connecting to **opaque access tokens**, introspection, scope, audience, expiration, revocation, caching, and fault-tolerant Resource Server (RS) design.

This topic is easily confused across three different layers:

1. **OAuth client authentication via mTLS:** the AS verifies which client is calling the token endpoint or an endpoint requiring authentication.
2. **Securing the connection with two-way TLS:** both parties authenticate and establish a certificate-based secure channel, in which the TLS client can present a certificate.
3. **Certificate-bound access token:** the token is bound to the certificate of the party permitted to use it; the RS checks the certificate at token-usage time to prevent copying the token to another client.

The three layers can work together, but **mTLS client authentication does not automatically mean the access token is certificate-bound**. That is a core point when designing secure systems.

After this lesson, you can:

- Explain TLS client certificate authentication and the two RFC 8705 methods: `tls_client_auth`, `self_signed_tls_client_auth`.
- Establish client registration contracts, certificate verification, and private key control.
- Describe Client Credentials and Authorization Code flows using mTLS at the token endpoint.
- Distinguish mTLS when **the RS calls introspection** from mTLS when **the OAuth client requests a token**.
- Understand `cnf` and `x5t#S256` to verify **opaque certificate-bound access tokens**.
- Design gateways/service meshes, certificate rotation, revocation, caching, and error handling according to fail-closed principles.

## 1. Why is client authentication needed?

OAuth 2.0 includes the roles **Resource Owner**, **OAuth Client**, **Authorization Server**, and **Resource Server**. Some grants, notably the **Client Credentials Grant**, require the AS to verify client identity before issuing an access token.

For example, the **Inventory Worker** service needs to call **Reports API** to aggregate inventory:

- Client ID: `inventory-worker-prod`.
- Authorization Server: `https://auth.example.test`.
- Audience: `reports-api`.
- Requested scope: `reports:read`.

The AS needs to be sure the token request genuinely originates from the workload registered as `inventory-worker-prod`, rather than another party simply filling in `client_id` in the HTTP body.

A common option is a client secret. However, in backend systems with many services and high credential protection requirements, **mTLS** can use a private key/certificate to authenticate the client instead of sending a shared secret through the OAuth protocol.

### Client authentication differs from subsequent decisions

| Question | Deciding component | Does mTLS client authentication directly solve it? |
| --- | --- | --- |
| Does the token endpoint request belong to a registered client? | AS | **Yes**, when configured and verified properly |
| Is the client allowed to use this grant/scope/resource? | AS policy | **Not automatically** |
| Has the user consented when required? | AS and Resource Owner | **No** |
| Is the issued access token still active? | AS/token state | **No** |
| Is the token intended for Reports API? | AS issues audience, RS checks | **No** |
| Will the RS accept the token if someone copies the string? | RS and token binding policy | **Not automatically** |
| Does the worker have permission to read a specific tenant's data? | RS/resource policy | **No** |

**A valid certificate proves a key–certificate relationship within a trust context; it does not automatically grant all OAuth permissions.**

## 2. How does mTLS work at the connection layer?

Regular TLS authenticates the **server** so the client knows it is connecting to the real `auth.example.test` and encrypts data in transit. With **mutual TLS**, the server also requires the client side to present a certificate, and the client must prove control of the **corresponding private key** during the TLS handshake.

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant AS as Authorization Server
    C->>AS: Khởi tạo TLS connection
    AS-->>C: Server certificate và yêu cầu client certificate
    C->>C: Kiểm tra chứng chỉ server theo trust store
    C-->>AS: Client certificate và bằng chứng khóa riêng trong handshake
    AS->>AS: Kiểm tra handshake, certificate và chính sách tin cậy
    alt TLS client authentication đủ điều kiện
        C->>AS: POST /oauth2/token qua kênh TLS đã xác lập
        AS->>AS: Ánh xạ certificate + client_id tới OAuth client
        AS-->>C: Kết quả token endpoint theo OAuth policy
    else TLS/certificate verification thất bại
        AS--xC: Từ chối kết nối hoặc không chấp nhận client authentication
    end
```

The diagram illustrates the concept and does not depict every detail of the TLS 1.2/1.3 handshake. TLS may terminate at a load balancer or reverse proxy, in which case the application AS must be supplied **verified certificate identity across a trust boundary**.

### What TLS confirms and what OAuth must additionally confirm

- TLS establishes the channel and verifies the certificate/private-key capability according to the configured trust policy.
- OAuth client authentication binds **that certificate to the registered `client_id`** per RFC 8705 methods.
- OAuth authorization decides **whether the client is issued a token with the requested grant, scope, and audience**.

Merely seeing a certificate in a request is **not enough** to treat it as an authenticated OAuth client.

## 3. The two RFC 8705 mTLS client authentication methods

RFC 8705 specifies two OAuth client authentication methods using mutual TLS:

| Method | Registration name | How AS identifies the client |
| --- | --- | --- |
| **PKI Mutual-TLS** | `tls_client_auth` | Certificate has a trust chain per the AS's PKI and an identity in the certificate matching registered client metadata |
| **Self-Signed Certificate Mutual-TLS** | `self_signed_tls_client_auth` | Certificate/public key is matched against a certificate registered in the client's JWK Set; does not require trusting a public PKI chain for that client certificate |

Both methods share the same foundation: **the client proves possession of the private key during the TLS handshake**. The difference is **how the AS determines which certificate belongs to which client**.

### 3.1. PKI Mutual-TLS — `tls_client_auth`

In this method:

1. The AS configures **trust anchors/CAs** permitted to issue client certificates.
2. The TLS client provides the certificate chain and proves possession of the private key.
3. The AS or trusted TLS termination verifies the chain, validity, and certificate policy conditions.
4. The AS matches **the identity in the certificate** against the registered client.
5. Only then does the AS confirm OAuth client identity to proceed with grant validation.

For example, an organization issues a certificate for workload `inventory-worker-prod` with a registered SAN URI or DNS name. A certificate belonging to another workload, even if signed by the same CA, **must not automatically be accepted as Inventory Worker**.

**“Certificate signed by a trusted CA” is not equivalent to “certificate belongs to the right `client_id`”.** Both PKI verification and client-identity binding verification are required.

### 3.2. Self-Signed Certificate Mutual-TLS — `self_signed_tls_client_auth`

In this method:

1. The client registers a certificate/public key that the AS can look up via `jwks` or `jwks_uri` per the registration profile.
2. The client uses that certificate and corresponding private key in the TLS handshake.
3. The AS compares the TLS client certificate being presented against the certificate registered for **that exact `client_id`**.
4. The AS accepts only when private key possession proof and certificate matching are valid.

**“Self-signed” does not mean trusting any self-signed certificate sent to the AS.** The security mechanism relies on **prior registration/authorization**, key-possession verification via TLS, and exact matching against the registered certificate.

The TLS stack may need configuration to pass certificate information lacking a trusted CA chain to application authentication logic. Even so, **the client must still verify the AS server certificate**, and the AS **must not skip** checking certificate–client registration.

### 3.3. Which method to choose?

| Criterion | `tls_client_auth` | `self_signed_tls_client_auth` |
| --- | --- | --- |
| Internal CA infrastructure | Useful when the organization already manages workload certificates via PKI | Not required |
| Client registration | Matching certificate identity such as DN/SAN | Certificate/public key in the client's JWK Set |
| Rotation | New certificate can retain registered identifier if still aligned with PKI and policy | Usually requires updating the JWK Set to include the new certificate |
| Misconfiguration risk | Trusting an overly broad CA without verifying exact client identity | Allowing unregistered certificates or TLS configs skipping verification |
| Operations | Governing CAs, chains, lifetimes, cert revocation | Managing certificates/JWK Sets and key-change processes |

Choose a method based on PKI governance capability, client registration mechanisms, and operational needs, **not because the subsequent token is opaque or JWT**.

## 4. Registering a client for mTLS

The AS needs to know which authentication method an OAuth client uses and how to identify its certificate. RFC 8705 extends registration metadata and AS metadata.

### 4.1. Client authentication method

A client may be registered as:

```json
{
  "client_id": "inventory-worker-prod",
  "token_endpoint_auth_method": "tls_client_auth",
  "tls_client_auth_san_uri": "spiffe://corp.example.test/workload/inventory-worker-prod"
}
```

This is **example registration metadata** for PKI mTLS. Actual structure depends on the Authorization Server and client registration mechanism; the example uses a SAN URI to identify the workload.

RFC 8705 defines client metadata fields identifying certificates, including:

- `tls_client_auth_subject_dn`: subject distinguished name.
- `tls_client_auth_san_dns`: DNS value in Subject Alternative Name.
- `tls_client_auth_san_uri`: URI in Subject Alternative Name.
- `tls_client_auth_san_ip`: IP address in Subject Alternative Name.
- `tls_client_auth_san_email`: email address in Subject Alternative Name.

**Matching must follow the method and AS contract**, never arbitrary string comparisons like `contains("inventory")` or merely checking the issuing organization name.

### 4.2. Self-signed registration

An example registration suitable for the JWK Set certificate model:

```json
{
  "client_id": "inventory-worker-prod",
  "token_endpoint_auth_method": "self_signed_tls_client_auth",
  "jwks_uri": "https://client-registry.example.test/inventory-worker/jwks.json"
}
```

In this model, the certificate is represented in the JWK Set per the registration standard used by the AS (for instance, the `x5c` parameter in an appropriate JWK). The AS must check **the exact certificate registered to and belonging to that client**; never infer that an unknown key is valid just because it appears in the token request body.

**Never fetch a caller-supplied `jwks_uri` on every request** to verify arbitrary certificates. The JWK Set source must be registered client metadata, protected and governed under anti-SSRF, key-rotation, and stale-cache policies.

### 4.3. Do not confuse certificate identity with `client_id`

`client_id` is an OAuth identifier issued/registered by the AS. A certificate may carry a SAN URI or DN. The AS needs a **configured mapping** between the two identities.

Example:

```text
Registered client:
    client_id = inventory-worker-prod
    auth_method = tls_client_auth
    expected_san_uri = spiffe://corp.example.test/workload/inventory-worker-prod

Presented TLS certificate:
    validated_san_uri = spiffe://corp.example.test/workload/billing-worker

Result:
    REJECT — certificate không được phép đại diện client_id đã khai
```

A certificate belonging to Billing Worker does not become Inventory Worker's certificate just because the request body contains `client_id=inventory-worker-prod`.

## 5. mTLS at the OAuth token endpoint

### 5.1. Client Credentials Grant

Suppose Inventory Worker has a certificate and private key registered with the AS. The client opens an **mTLS connection** to the token endpoint, then sends the request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=inventory-worker-prod&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

**The client certificate is not placed inside this HTTP body.** It is presented during the connection's **TLS handshake**. With a registered mTLS method, `client_id` helps the AS identify the client record to match the certificate against; supplying only a client ID is insufficient for authentication.

The AS proceeds to:

1. Verify the certificate/private key in TLS and bind it to `client_id`.
2. Check that the client is allowed to use `client_credentials`.
3. Check `scope=reports:read` and the target resource/audience, when the AS supports RFC 8707.
4. Decide whether the token needs **certificate binding** per profile and policy.
5. Generate an opaque token via CSPRNG and store trusted state/metadata.
6. Return the token response over the secure connection.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-access-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

**`token_type="Bearer"` in the example does not prove the token is definitely not certificate-bound.** Under RFC 8705, a certificate-bound access token can still be presented via the HTTP Bearer mechanism, yet the RS needs to **verify certificate binding** in addition to checking the token.

### 5.2. Authorization Code Flow

A confidential client can use Authorization Code with PKCE when an interactive user is present. High-level flow:

- The user authenticates/consents at the AS when policy requires.
- The client receives the authorization code and `state` via a secure redirect.
- The client uses **mTLS client authentication at the token endpoint** to exchange the code, along with `code_verifier` if the flow uses PKCE.
- The AS verifies client, code, redirect URI, PKCE, scope/resource, and policy.
- The AS issues the access token once all conditions are satisfied.

**mTLS at the token endpoint does not replace PKCE**, nor does it replace user authentication/consent. They protect different parts of the Authorization Code Flow.

### 5.3. HTTP client configuration example

TypeScript pseudocode illustrating mTLS with Node.js `https.Agent`:

```typescript
import https from "node:https";
import fs from "node:fs";

// Ví dụ dành cho workload server-side. Key/cert thực tế nên do
// secret manager/HSM hoặc cơ chế quản lý chứng chỉ cung cấp.
const agent = new https.Agent({
  cert: fs.readFileSync("/secure/client-cert.pem"),
  key: fs.readFileSync("/secure/client-key.pem"),
  ca: fs.readFileSync("/secure/trusted-as-ca.pem"),
  rejectUnauthorized: true,
});

const form = new URLSearchParams({
  grant_type: "client_credentials",
  client_id: "inventory-worker-prod",
  scope: "reports:read",
  resource: "https://reports.example.test/",
});

// Gửi POST tới token endpoint đã cấu hình bằng HTTP client có
// hỗ trợ HTTPS Agent mTLS. Không tự xây URL từ input bên ngoài.
// form.toString() dùng với application/x-www-form-urlencoded.
// Ví dụ không triển khai toàn bộ HTTP request/response.
```

**Never use `rejectUnauthorized: false` to “fix” TLS errors.** It disables server certificate verification and can expose credentials/tokens to an impersonating server. The certificate paths are illustrative only, not mandatory storage locations for private keys.

## 6. Trust boundaries: where is the certificate verified?

In production, requests may pass through:

```mermaid
flowchart LR
    C["OAuth Client"] -->|"mTLS"| LB["Load Balancer / Gateway"]
    LB -->|"Kênh nội bộ bảo vệ"| AS["Authorization Server ứng dụng"]
    AS --> REG[("Client registry")]
    AS --> TS[("Token / Grant Store")]
```

**Problem:** TLS may terminate at the gateway instead of reaching the application AS directly. In that case, the AS does not receive the certificate directly over its own TLS socket.

There are two common architectures:

1. **End-to-end mTLS to the AS:** the AS reads the certificate and verification status directly from a trusted TLS stack.
2. **mTLS termination at a trusted gateway:** the gateway verifies the client certificate and forwards verified certificate information to the AS over a protected channel, per a governed internal contract.

In option 2:

- The gateway must **strip or overwrite** identity/certificate headers supplied by Internet clients before adding verified metadata.
- Only authorized gateways may call the AS backend.
- The gateway–AS connection must be protected by internal mTLS or an appropriate authentication/authorization method.
- The AS must know **the certificate was genuinely verified**, rather than merely receiving a PEM string declared by the caller.
- Logging and tracing must not send private keys or full sensitive credentials into observability systems.

**Never trust `X-Client-Cert` or `X-Verified-Client` from public requests** unless the infrastructure guarantees they can only be set by a trusted proxy component.

### Common mistake: “having a certificate header means mTLS succeeded”

An attacker calls the AS backend directly:

```http
POST /oauth2/token HTTP/1.1
Host: auth-internal.example.test
X-Client-Cert: <fake-client-certificate>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-worker-prod
```

If the AS trusts the header without authenticating the gateway source and TLS state, an attacker can spoof client identity. This is a **trust boundary flaw**, not an X.509 cryptographic flaw.

## 7. mTLS client authentication at the introspection endpoint

An opaque access token is typically verified by the RS using **Token Introspection** per **RFC 7662**. When calling introspection, the RS is the caller of an AS endpoint that may require **client authentication**.

For example, Reports API (RS) is registered as an internal OAuth client `reports-api-introspector` and uses mTLS to authenticate with the AS.

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant RS as Reports API / Resource Server
    participant AS as Authorization Server
    participant Store as Token State

    C->>RS: GET /v1/reports + opaque access token
    RS->>AS: TLS handshake + client certificate của RS
    AS->>AS: Xác minh certificate và client introspector
    RS->>AS: POST /oauth2/introspect + token trong form body
    AS->>Store: Tra trạng thái token, grant, scope, audience, cnf
    Store-->>AS: Metadata và trạng thái
    AS-->>RS: active + metadata được phép
    RS->>RS: Kiểm tra token, audience, scope, binding và policy
    RS-->>C: Kết quả truy cập theo chính sách
```

**There are two independent credentials in the example:**

- **Reports API's mTLS certificate**: proves the **RS/introspection caller** when the RS queries the AS.
- **Opaque access token from Inventory Worker**: the credential the AS must verify, passed in the `token` form parameter.

Do not confuse the RS's certificate used to call introspection with the certificate **bound to Inventory Worker's access token**. The two certificates can be completely different and serve different purposes.

### Illustrative introspection request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-access-token-value&token_type_hint=access_token&client_id=reports-api-introspector
```

In this example, the RS establishes mTLS with the AS, and `client_id` illustrates how the AS can identify the mTLS caller when applying the appropriate registration mechanism. Exact endpoint syntax/requirements must follow the implementation contract and RFC 8705. `token_type_hint` is only a hint, not proof of a valid token.

The AS should only allow the RS to introspect tokens that the caller is permitted to verify; having a valid client certificate **does not mean permission to read metadata of every token in the system**.

### Distinguishing two layers of checks

| Check | Credential under evaluation | Result |
| --- | --- | --- |
| AS authenticates RS on introspection | RS certificate/key | Whether RS is allowed to call introspection and view metadata |
| AS evaluates opaque access token | Token presented by client to RS | Whether token is `active` or `inactive` |
| RS evaluates API access permissions | Introspection metadata + request + resource | Whether data read/write is permitted |

If the RS is rejected by the AS due to a wrong certificate, that is an **introspection caller authentication error**. It must not be interpreted as `active:true` or self-granting API access.

## 8. Certificate-bound access tokens: related yet independent feature

This is the most critical section to avoid misunderstanding mTLS.

**mTLS client authentication** protects *when the client requests a token or calls an endpoint requiring authentication*. A **certificate-bound access token** protects *when the token is used*, by requiring the party calling the RS to prove possession of the certificate/key tied to the token.

An AS can:

- Use mTLS to authenticate the client yet issue a **Bearer token with no sender binding**.
- Use mTLS to authenticate the client **and** issue a **certificate-bound access token**.
- Support certificate-bound tokens in appropriate profiles without forcing every client to use the exact same mTLS client authentication method at the token endpoint.

Whether certificate binding exists must be defined in the **AS–RS contract**, not inferred automatically from the client authentication method.

### 8.1. Why are certificate-bound tokens needed?

Suppose Inventory Worker receives opaque token `T`. The token is just a string and can be copied if leaked via logs, config files, or observability systems.

If the token is a **pure Bearer token**, a thief can attempt to send `T` to Reports API, within the limits of TTL, scope, audience, and other policies.

If `T` is **bound to certificate C**, Reports API must reject requests carrying only token `T` without **mTLS proof of possessing C's private key**. Copying the token string alone is insufficient for use.

### 8.2. `cnf` and `x5t#S256` metadata

RFC 8705 uses the `cnf` confirmation element, where `x5t#S256` is the **SHA-256 thumbprint of the DER encoding of the X.509 certificate**, represented in Base64url.

Example **introspection response** for an opaque certificate-bound token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_CERTIFICATE_SHA256_THUMBPRINT"
  }
}
```

The thumbprint string above is an **explanatory placeholder**, not a real certificate fingerprint. `cnf` tells the RS which certificate the token is permitted to be used with. The `cnf` field must come from a **trusted AS**, not JSON submitted by the client.

### 8.3. RS verifies certificate binding

In a certificate-bound token flow:

1. The RS receives `Authorization: Bearer <opaque-token>` **over a connection with a matching client certificate**, or via a gateway providing securely verified certificate context.
2. The RS introspects the token with a trusted AS.
3. The AS returns `active:true` and `cnf.x5t#S256` metadata.
4. The RS extracts the certificate **verified on the actual TLS connection from the client to the RS**.
5. The RS computes SHA-256 over the DER-encoded presented certificate, Base64url-encoded without padding.
6. The RS compares the thumbprint with the value returned by the AS. On mismatch, **reject**.
7. The RS proceeds to verify issuer, audience, scope, expiry, and resource permissions.

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant RS as Reports API
    participant AS as Authorization Server
    C->>RS: mTLS handshake + certificate C
    RS->>RS: TLS xác minh client C / proof của private key
    C->>RS: Authorization: Bearer token T
    RS->>AS: Introspection T qua kênh riêng, RS tự xác thực
    AS-->>RS: active=true, cnf.x5t#S256=hash(C), aud, scope...
    RS->>RS: Hash cert C từ TLS, so khớp cnf
    RS->>RS: Kiểm tra audience, scope, principal và resource policy
    RS-->>C: Cho phép hoặc từ chối
```

**Every protected request must have appropriate token usage and certificate context.** Caching introspection does not permit skipping certificate-binding matching on new requests.

### 8.4. Fingerprint formula

```text
certificate_der = DER_encoding_of_X509_certificate
thumbprint_bytes = SHA256(certificate_der)
x5t#S256 = BASE64URL_NO_PADDING(thumbprint_bytes)
```

Node.js example illustrating how to compute the fingerprint from a PEM certificate:

```typescript
import { createHash, X509Certificate } from "node:crypto";

function certificateThumbprintS256(pem: string): string {
  const cert = new X509Certificate(pem);

  // cert.raw chứa certificate ở dạng DER bytes.
  return createHash("sha256")
    .update(cert.raw)
    .digest("base64url");
}
```

**This function only computes the fingerprint**; it does not verify the certificate chain, hostname, client identity, proof-of-possession, or access permissions. That evidence must come from the TLS stack and trust contract. Use the certificate **actually presented by the client on the verified TLS session**, not an arbitrary PEM string sent in a body/header.

### 8.5. Token type may still be Bearer

A subtle detail: `token_type: "Bearer"` in the response does not prove the token is an **unbound Bearer token**. An RFC 8705 certificate-bound token is still used via the bearer presentation mechanism, but with an **additional sender constraint**.

| Token | What does the client send to RS? | What must RS check? |
| --- | --- | --- |
| **Unbound** opaque Bearer | `Authorization: Bearer T` | Token active, audience, scope, permissions |
| Opaque Bearer **bound to mTLS cert** | `Authorization: Bearer T` + matching TLS client certificate | The above checks **and** `cnf.x5t#S256` against the TLS certificate |
| DPoP-bound access token | `Authorization: DPoP T` + DPoP proof per RFC 9449 | Token and proof, bound key, audience/scope/permissions |

Do not infer solely from `token_type` that `cnf` or proof checks can be skipped.

## 9. mTLS and introspection caching: do not lose sender binding

Resource Servers often cache introspection results to avoid querying the AS on every request. For a certificate-bound access token, the cached entry may contain:

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_CERTIFICATE_SHA256_THUMBPRINT"
  }
}
```

**Do not simply cache a decision “token T allows all requests”**. Every request must check:

- Is the token `active=true` per unexpired metadata?
- Do audience and scope fit the endpoint?
- Does the certificate verified on the **current request/connection** match `cnf` in the cache?
- Does the subject/client have permission on the record/tenant?
- Has the metadata not been invalidated by a policy change known to the RS?

### Illustrative cache key

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  certificate_binding_policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Do not put the raw token in the key because it can leak via Redis inspection tools and logs. HMAC is only a design example, not an RFC 8705 requirement. **Do not use a client-supplied certificate thumbprint as a verification source**.

### TTL and revocation

If introspection returns `exp`:

```text
remaining = exp - trusted_now - clock_safety_margin
effective_ttl = max(0, min(configured_cache_ttl, remaining))
```

When a token is revoked at the AS, the RS may still retain an `active:true` result until the TTL expires or invalidation occurs. Certificate binding makes **copying the standalone token** harder to exploit, yet **does not make token revocation instantaneous**.

If the AS times out and the RS has no unexpired cache, the RS must **fail closed**, never treating a valid certificate as proof the token is active. **mTLS authentication and token validation are two independent conditions.**

## 10. Certificate renewal and key rotation

Certificates expire and private keys may need rotation due to operational schedules or incidents. Changing a certificate must be evaluated separately for two mechanisms:

**A. Client authentication at the AS**

- With `tls_client_auth`, a new certificate can still map to the same client if the chain and DN/SAN identifiers satisfy registration policy.
- With `self_signed_tls_client_auth`, the AS usually needs to see the new certificate in the registered JWK Set before the client switches.
- Invalid client credentials/certificates must be rejected even if `client_id` is unchanged.

**B. Certificate-bound access tokens at the RS**

- The `x5t#S256` thumbprint is tied to a **specific certificate**, not just the client name or a reissued key.
- When changing a certificate, the thumbprint usually changes; an old token bound to the old certificate **does not automatically become bound to the new certificate**.
- The client usually must request a **new access token** bound to the new certificate.
- A rotation period may need to allow two certificates at the client registration step, yet the RS must still match the exact certificate of **each token**.
- After a private key exposure incident, manage certificate revocation, revoke related tokens, and clear related caches per policy.

### Illustrative timeline

| Timestamp | Event | Security outcome |
| --- | --- | --- |
| 09:00 | Client C1 requests token T1 bound to cert C1 | RS accepts T1 only with C1 |
| 09:30 | Client registers cert C2 before rotation | AS can authenticate C1/C2 per policy |
| 09:35 | Client requests token T2 bound to cert C2 | RS accepts T2 with C2 |
| 09:40 | Client sends T1 over connection using C2 | RS **rejects** due to fingerprint mismatch |
| 09:45 | AS/registry stops allowing C1 | Tokens bound to C1 must be handled per revocation and state policy |
| 09:50 | RS cache still has T1 metadata | Must not bypass certificate binding; bound revocation lag |

**Certificate rotation is not synonymous with client secret rotation.** Rehearse scenarios where old and new certificates coexist, certificates expire, and tokens still have TTL.

## 11. Expired, revoked, or unwanted-CA certificates

An mTLS certificate is a separate credential with its own lifecycle:

- **Not Before / Not After:** certificate not yet valid / expired.
- **Chain trust:** AS or RS accepts certificates per trust anchor and certificate path policy.
- **Certificate identity:** DN/SAN must match the exact OAuth client or sender constraint context.
- **Proof of possession:** client side must prove ability to use the private key in the TLS handshake.
- **Key Usage / Extended Key Usage:** checked per TLS stack requirements and policy.
- **Certificate revocation:** check CRL/OCSP or certificate revocation/blocking mechanisms based on infrastructure and risk level.

**Do not assume every certificate is automatically checked via online OCSP by the AS in every configuration.** Document certificate revocation rules, latency, behavior when OCSP/CRL is unavailable, and how to disable clients/certs in the registry.

### Error examples

| Scenario | Risk if allowed | Handling |
| --- | --- | --- |
| Expired cert | Continuing to trust stale credentials | Reject per certificate policy |
| Cert issued by unknown CA | Client outside trust domain | Reject `tls_client_auth` |
| Valid CA cert but SAN of another client | OAuth client impersonation | Reject certificate–`client_id` mapping |
| Unregistered self-signed cert | Outsider self-generates cert and calls token endpoint | Reject |
| TLS proxy passes cert via unchecked header | Header spoofing | Protect trust boundary and accept only verified assertions |
| Valid cert but client lacks scope | OAuth privilege escalation | AS rejects scope/target |
| Private key leaked | Attacker can generate TLS proof | Revoke cert/tokens, rotate keys, investigate and contain impact |

Private keys must be stored in a **secret manager, HSM, TPM, or protected vault** where appropriate. Do not commit private keys to repositories, container images, or logs.

## 12. AS metadata and mTLS endpoint aliases

An AS system can publish metadata per **RFC 8414**, and RFC 8705 adds mTLS-related fields.

Specifically, metadata can publish **`mtls_endpoint_aliases`**: endpoint aliases for clients using mTLS, distinct from normal endpoint URLs.

Illustrative example:

```json
{
  "issuer": "https://auth.example.test",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "introspection_endpoint": "https://auth.example.test/oauth2/introspect",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "tls_client_auth",
    "self_signed_tls_client_auth"
  ],
  "mtls_endpoint_aliases": {
    "token_endpoint": "https://mtls.auth.example.test/oauth2/token",
    "introspection_endpoint": "https://mtls.auth.example.test/oauth2/introspect"
  }
}
```

This example is **not mandatory metadata for every AS**. Clients/RSs must follow verified discovery guidance and contracts; do not arbitrarily rewrite hostnames with `mtls.` or probe unauthorized URLs.

### Why do endpoint aliases exist?

Some infrastructures need TLS client certificate authentication configured differently from normal public endpoints, or want separate listeners/gateways for mTLS.

If a token endpoint alias is properly published, clients may need to use that alias per RFC 8705 and system configuration. **The TLS server certificate of the alias must be verified**; having `mtls` in the alias name does not prove it is trustworthy.

### Does the AS support certificate-bound access tokens?

Metadata/contracts may indicate the ability to issue access tokens bound to TLS certificates, including the `tls_client_certificate_bound_access_tokens` property per RFC 8705 when the AS/client uses that profile.

Do not assume that because an AS supports `tls_client_auth`, every token issued by the AS is certificate-bound. **Both capabilities must be configured and verified independently.**

## 13. Comparing mTLS client authentication with other methods

| Method | What does the client prove? | Operational characteristics |
| --- | --- | --- |
| `client_secret_basic` | Knows client secret | Shared secret, must protect/rotate |
| `client_secret_post` | Knows secret in body | Easily leaked if body is logged; generally avoid when better options exist |
| `private_key_jwt` | Possesses private key signing client assertion | Does not require an mTLS client certificate in the same manner |
| `tls_client_auth` | Valid TLS certificate per PKI and registered client identity | Requires CA, certificate lifecycle, proper TLS termination |
| `self_signed_tls_client_auth` | TLS certificate matches cert registered for client | Requires JWK Set/certificate registration and rotation |

**No method automatically grants scope/audience permissions or replaces Resource Server authorization.** Suitability depends on client type, credential governance maturity, network infrastructure, private key protection capability, and organizational policy.

### Public clients and confidential clients

Applications running directly in browsers or devices not controlled by the organization typically struggle to keep a private key/certificate protected under the confidential client model. mTLS client authentication is better suited for **backend/service workloads** able to manage private keys and workload identities.

Do not embed a shared certificate/private key inside mobile/public apps and treat it as an unextractable secret. OAuth client type and threat model must be assessed separately.

## 14. Relationship among opaque tokens, JWTs, mTLS, and DPoP

Token format and client authentication mechanism are separate axes.

| Characteristic | Opaque access token | JWT access token |
| --- | --- | --- |
| How does RS read metadata? | Typically via AS introspection per RFC 7662 | Via claims after verifying signature/profile |
| Use mTLS for client authentication to AS? | Possible | Possible |
| Can it be certificate-bound? | Yes, `cnf` via introspection | Yes, `cnf` in token per profile |
| Pre-expiration revocation | AS can mark inactive; RS experiences cache/replica lag | Signed JWT is immutable; may need denylist/short TTL |
| Check scope/audience/object policy | Always needed | Always needed |

Comparing two sender-constraint styles:

- **mTLS certificate-bound:** proof relies on a TLS client certificate/private key, typically requiring infrastructure with TLS client authentication to the RS or a sufficiently strong gateway trust boundary.
- **DPoP (RFC 9449):** proof is a client-signed JWT at the HTTP layer, bound to method/URI/access token with profile-based anti-replay. DPoP also requires proper proof/metadata for RS verification.

**mTLS client authentication is not synonymous with DPoP**, though both can be used to make tokens harder to abuse if only the token string is exposed.

## 15. Resource Server verifies an opaque certificate-bound token

A request-checking middleware can execute:

```text
function authorizeReportRequest(request, expectedAudience, routeScope):
    token = extractExactlyOneBearerToken(request)
    if token malformed_or_missing:
        return 401

    evidence = introspectOrFreshCache(token, trustedAs)
    if evidence == UNAVAILABLE_OR_MALFORMED:
        return 503   # Không tự cho phép khi AS timeout

    if evidence.active is not true:
        return 401

    if not trustedIssuerMatches(evidence, trustedAs):
        return 401

    if not audienceContains(evidence.aud, expectedAudience):
        return 401

    if not scopeSet(evidence.scope).contains(routeScope):
        return 403

    if tokenProfileRequiresCertificateBinding(evidence, policy):
        tlsCert = trustedVerifiedPeerCertificate(request)
        if tlsCert is missing_or_untrusted:
            return 401

        expected = evidence.cnf["x5t#S256"]
        actual = base64url(SHA256(DER(tlsCert)))
        if expected invalid_or_not_equal(actual):
            return 401

    principal = buildTrustedPrincipal(evidence)
    if not allowedToReadRequestedReport(principal, request.reportId):
        return 403

    return handleBusinessRequest()
```

**This is pseudocode only**, not a middleware implementing complete TLS, OAuth, JSON schema, constant-time comparison, or cache protection. Whether `cnf` is mandatory must be determined **beforehand** per the token profile/AS–RS contract; the RS must not default to “check `cnf` if present, allow if absent” when the endpoint requires certificate-bound tokens.

### Important verification order

- Do not perform business side effects before token and permissions are verified.
- If mTLS terminates at a gateway, the backend must ensure certificate information is **authenticated and cannot be spoofed by callers**.
- If `cnf` is present with a mismatched fingerprint, reject even if `active=true` and scope matches.
- If the AS returns `active:false`, reject even if the TLS client certificate remains valid.
- When caching introspection, enforce certificate binding verification **per request** based on the certificate of the active connection/request.
- Do not use `client_id` instead of verifying certificate binding.

## 16. HTTP errors and fail-closed behavior

Errors must be distinguished across the **TLS layer**, **client authentication at the AS**, **introspection**, and **authorization at the RS**.

| Incident | Where detected | Typical behavior |
| --- | --- | --- |
| Client presents no cert when TLS listener requires it | TLS proxy/server | Handshake rejected; may yield no HTTP response |
| Invalid or expired certificate chain | TLS/AS policy | Reject client auth, possibly prior to HTTP |
| Valid cert but does not match `client_id` | AS | Token endpoint returns `invalid_client` or rejects per contract |
| mTLS client authenticated yet scope disallowed | AS | Reject OAuth grant/scope per policy; do not over-grant |
| RS uses wrong mTLS cert to call introspection | AS | Fails to authenticate RS; error may be HTTP 401 or TLS failure |
| Introspection HTTP 200 + `active:false` | AS | Inactive token; RS rejects API call, typically 401 |
| Introspection timeout/HTTP 5xx | RS | No fresh verdict; valid cache or temporary dependency error |
| Cert seen by RS does not match token `cnf` | RS | Reject token for that request |
| Token active and cert valid yet missing scope | RS | 403 `insufficient_scope` per RFC 6750 |
| Token active and cert valid yet wrong tenant/object | RS | 403 or 404 per resource policy |

Example token endpoint error when client authentication fails at the HTTP layer:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

However, if the TLS handshake was already rejected, **the client may not receive a JSON OAuth error**. Do not interpret TCP/TLS errors as token `active:false`.

### When the Authorization Server fails

When the AS or token store is unavailable, the RS can use unexpired introspection cache per policy. If the cache is expired, **do not permit** requests solely because the mTLS certificate is valid. Proof that **the client possesses a private key** differs from proof that **the AS-issued token is still active**.

Using timeouts, bounded retries/backoff, circuit breakers, and high availability for the AS must go hand in hand with not lowering security during outages.

## 17. Observability, auditing, and credential protection

Useful metrics:

- TLS handshake success/failure rate at token and introspection endpoints.
- Certificate trust chain, identity mismatch, expiry, and client registration errors.
- `invalid_client`, `invalid_scope`, `invalid_target` errors at the AS by client authentication type.
- Introspection `active:true`, `active:false`, timeout, and HTTP 5xx rates.
- RS rejection count due to **certificate binding mismatch**.
- Token issuance, introspection, and certificate-bound token validation latency.
- Cache hit/miss, effective TTL, token revocation lag, and certificate rotation lag.
- Cert/JWK Set/trust anchor change events and failed deployment runs.

### What not to log?

- Private keys, client secrets, raw access tokens, refresh tokens.
- Full TLS session secrets or HTTP Authorization headers.
- Certificates and unnecessary personal data in logs, including full Subject DN/SAN if data policy forbids it.
- Raw introspection responses if they contain `sub`, `username`, or sensitive data.

When correlation is needed, use request IDs, controlled client IDs, sensitivity-assessed certificate fingerprints, and token fingerprints/HMACs instead of raw tokens.

### Useful auditing

An example event:

```json
{
  "event": "oauth.client_authentication.rejected",
  "request_id": "req-771",
  "client_id": "inventory-worker-prod",
  "auth_method": "tls_client_auth",
  "reason": "certificate_identity_mismatch"
}
```

Do not let audits become a storage place for private keys/tokens or secret paths. Log access permissions, retention durations, and anonymization must follow operational policy.

## 18. Practical scenario: Inventory Worker using mTLS and opaque tokens

**Context:**

- AS: `https://auth.example.test`, supporting `tls_client_auth`.
- Client: `inventory-worker-prod`, registered with a SAN URI.
- Resource Server: Reports API, audience `reports-api`.
- Scope: `reports:read`.
- Access token: opaque, 15-minute TTL.
- Policy: AS issues **certificate-bound access tokens** for this workload.

### Phase 1 — Registration

The administrator registers the client with auth method `tls_client_auth` and the expected SAN URI; configures the trusted CA, service identity, and allowed scopes/resources. The worker obtains its private key from a secure store and a valid certificate.

### Phase 2 — Requesting a token

The worker opens mTLS to the AS token endpoint. The AS verifies the certificate and `client_id`, checks `client_credentials`, scope, and audience. The AS stores the opaque token with metadata linking to the **certificate fingerprint** and returns the token response.

```text
grant_type   = client_credentials
client_id    = inventory-worker-prod
scope        = reports:read
resource     = https://reports.example.test/
token_type   = Bearer
cnf          = SHA-256 thumbprint của client certificate (lưu ở AS)
```

The token response does not have to return `cnf` as a top-level field; the binding must be verified by the RS from trusted AS metadata per contract.

### Phase 3 — Calling the API

The worker opens mTLS to Reports API (or a properly configured trusted gateway) and sends:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer opaque-access-token-value
```

The RS introspects the token, checks `active:true`, audience, scope, expiration, then compares `cnf.x5t#S256` against the worker's verified certificate on the TLS channel.

### Phase 4 — Attacker copies the token

An attacker obtains the token string without the worker's valid private key/certificate. The attacker sends the token over a TLS connection lacking the matching certificate: **Reports API rejects** even though introspection returns `active:true`.

### Phase 5 — Certificate rotation

The worker replaces cert C1 with C2. The AS can accept C2 per client registration policy, yet the old token bound to C1 **cannot be used with C2**. The worker requests a new token bound to C2 and executes a controlled cutover.

### Phase 6 — Token revocation

When the token is revoked, the AS marks it inactive. The RS must honor `active:false` and cache/revocation lag bounds. **Valid mTLS does not allow an inactive token to continue being used**.

**Lesson learned:** mTLS authenticates the client and certificate-bound tokens protect credential usage; **both must still work alongside OAuth grant policy, introspection, and Resource Server authorization**.

## 19. Security testing matrix

| Scenario | Expected outcome |
| --- | --- |
| Client has valid certificate per CA and registered DN/SAN | AS can authenticate client |
| Client has certificate from trusted CA but another workload's DN/SAN | AS rejects |
| Client declares `client_id` differing from certificate identity | AS rejects |
| Expired/not-yet-valid certificate | Fails authentication per policy |
| Client presents self-signed certificate not registered in JWK Set | `self_signed_tls_client_auth` rejects |
| Client certificate matches JWK Set, possesses private key | Can authenticate under self-signed method |
| Client sends certificate only as an HTTP header from the Internet | Not treated as mTLS verified |
| Gateway allows bypass to AS backend | Test detects spoofing path or blocks bypass |
| AS TLS server certificate is untrusted | Client rejects connection |
| Client uses `rejectUnauthorized:false` | Configuration rejected |
| Valid client certificate yet grant or scope is disallowed | AS does not over-grant |
| Client Credentials Grant without interactive user consent | Apply workload policy instead of faking a user |
| RS uses wrong certificate to call introspection | AS does not return trusted metadata to RS |
| RS introspection caller certificate valid, client token `active:false` | RS still rejects token |
| Opaque token active, wrong audience for Reports API | RS rejects |
| Opaque token active, insufficient scope | RS rejects, typically 403 |
| Token bound to C1 yet API request uses C2 | RS rejects fingerprint mismatch |
| Token bound to C1 yet no mTLS client certificate at RS | RS rejects |
| Introspection response missing `cnf` in binding-required profile | RS rejects, does not downgrade to pure bearer |
| Introspection has `cnf` yet client injects fake certificate header | RS ignores unverified header |
| RS caches `active:true` yet current request lacks matching cert | RS rejects |
| Cert C1 rotated, token bound to C1 unexpired | Do not auto-rebind old token to cert C2 |
| Certificate revoked or client disabled | AS/RS enforce policy, review issued tokens |
| Token expired/revoked yet cert still valid | RS rejects |
| AS timeout and no valid cache | RS fails closed |
| Token active, cert valid, scope valid yet wrong tenant | RS rejects per resource policy |

### Given–When–Then scenarios

```gherkin
Feature: OAuth mTLS client authentication và certificate-bound token

  Scenario: Workload dùng đúng chứng chỉ đã đăng ký
    Given client inventory-worker-prod dùng tls_client_auth
    And TLS client certificate được xác minh và có SAN URI đúng
    When client xin token qua client_credentials
    Then AS có thể xác thực client
    And AS chỉ cấp scope/audience đã được chính sách cho phép

  Scenario: Sao chép token nhưng không có certificate đã bind
    Given opaque token T có active=true
    And introspection trả cnf.x5t#S256 của cert C1
    When API request trình bày T với cert C2
    Then Resource Server từ chối token
    And Resource Server không bỏ qua certificate binding

  Scenario: AS mất kết nối sau khi client trình bày mTLS
    Given token introspection cache không còn hiệu lực
    And Authorization Server bị timeout
    When Resource Server nhận Bearer token qua mTLS
    Then Resource Server không cấp quyền dựa trên certificate đơn lẻ
    And Resource Server trả lỗi tạm thời theo API contract
```

`gherkin` only illustrates test scenarios; actual implementation depends on TLS termination, HTTP framework, AS, and storage.

## 20. mTLS client authentication implementation checklist

### At the Authorization Server

- [ ] Support only registered OAuth client authentication methods.
- [ ] Fully verify certificate chain/identity for `tls_client_auth`.
- [ ] Match registered certificates in the JWK Set for `self_signed_tls_client_auth`.
- [ ] Do not treat `client_id` or a caller-supplied certificate header as proof.
- [ ] TLS listener/AS backend maintains a clear trust boundary when terminating mTLS via a gateway.
- [ ] Verify the client is allowed to use the requested grant, scope, and resource/audience.
- [ ] Protect private keys/secrets; support certificate rotation and revocation.
- [ ] Distinguish client mTLS authentication from certificate-bound token issuance policies.
- [ ] Introspection enforces authentication/authorization for RS callers.
- [ ] If issuing bound tokens, the AS provides the correct `cnf.x5t#S256` to the RS per profile.

### At the OAuth Client

- [ ] Verify the AS's TLS certificate; do not disable server verification.
- [ ] Use the certificate/private key of the exact registered client.
- [ ] Do not log, commit, or copy private keys/access tokens.
- [ ] Use tokens with the proper scope, audience, and lifetime.
- [ ] Rotate certificates on schedule; request new tokens when the binding thumbprint changes.
- [ ] Do not assume mTLS client authentication implies consent or broad permissions.

### At the Resource Server

- [ ] Use introspection with a trusted AS and dedicated caller authentication.
- [ ] Verify `active`, issuer, audience, scope, expiry, and object/tenant policy.
- [ ] If the token requires mTLS binding, verify the request's certificate and `cnf.x5t#S256`.
- [ ] Do not accept certificate metadata from unprotected headers.
- [ ] Introspection cache has bounded TTL and stores full binding metadata for per-request checks.
- [ ] Certificate mismatch, revocation, or AS timeout never becomes `allow`.
- [ ] Execute tests for gateway bypass, rotation, and copied tokens.
- [ ] Monitor revocation enforcement lag and certificate lifecycle without leaking credentials.

## 21. Self-check questions

1. Why does mTLS client authentication not automatically guarantee that the access token is certificate-bound?
2. How do `tls_client_auth` and `self_signed_tls_client_auth` differ in how the AS trusts certificates?
3. Why might a certificate signed by a trusted CA still not belong to the right OAuth client?
4. Is `client_id` in the token request form enough to authenticate the client?
5. When mTLS is terminated at a gateway, what assurances does the AS need before trusting certificate identity?
6. Is the RS's certificate used to call introspection the same certificate bound to the OAuth client's access token?
7. What does `cnf.x5t#S256` represent, and which certificate must the RS compare it against?
8. Why can a token with `token_type=Bearer` still require mTLS certificate binding?
9. When replacing certificate C1 with C2, can an old token bound to C1 be used via C2?
10. When introspection times out yet the mTLS handshake succeeds, may the RS allow the request?
11. Can a shared public private-key/cert be embedded in a mobile app to replace confidential client management?
12. Why are valid certificate, scope, and audience still insufficient for a worker to read every tenant?

## 22. Key takeaways

**mTLS client authentication** lets an Authorization Server authenticate an OAuth client using an **X.509 client certificate and proof-of-possession of the private key in the TLS handshake**. RFC 8705 defines **`tls_client_auth`** based on PKI and registered certificate identities, along with **`self_signed_tls_client_auth`** based on certificates registered in a JWK Set.

**Certificate-bound access tokens are a separate capability**: the AS binds the token to the client certificate's fingerprint; the Resource Server must verify **`cnf.x5t#S256`** and the certificate verified on the actual request. It provides stronger protection against copying just the token string, yet does not replace **expiry, revocation, audience, scope, or resource permissions**.

In an **opaque access token** architecture, the RS uses **introspection** from a trusted AS to check whether the token is active and retrieve metadata, including certificate binding when applicable. Every cache and gateway configuration must preserve trust boundaries; when unable to verify the token or proof, **never automatically open access**.

### Standards references

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): the two mTLS client authentication methods, client metadata, mTLS endpoint aliases, certificate-bound tokens, and `cnf.x5t#S256`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client authentication, token endpoint, grants, and scopes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access tokens, `active`, and metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer tokens and error codes at the Resource Server.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): AS discovery metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by target resource/audience.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens with HTTP proofs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern recommendations on tokens, clients, and OAuth flows.
