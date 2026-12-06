# Client Authentication Failures

## 1. What is a client authentication failure?

In OAuth 2.0, a **Client** is an application or service requesting tokens from an Authorization Server (AS). When a Client belongs to a type required to authenticate at the token endpoint, the AS must verify that the party sending the request **genuinely possesses the registered credentials** — such as a client secret, the private key corresponding to a public key, or an mTLS certificate. If verification fails, the AS rejects the request; a typical error code is **`invalid_client`**.

For example, backend `report-worker` is requesting an **opaque access token** via `client_credentials`. Suddenly the token endpoint returns HTTP `401` because the Client's secret was rotated while the service still uses the old secret. This is a **Client authentication failure with the AS**, not proof that a specific access token was revoked.

Immediately separate three questions:

1. **Client authentication:** Can the AS authenticate the application/service requesting the token?
2. **Grant authorization:** Is the authenticated or identified Client permitted to use that grant type, request that scope, and target that audience?
3. **Access token validation:** Does the Resource Server (RS) accept the access token presented when calling an API?

These three layers have different error codes, HTTP statuses, root causes, and resolutions. A secure system **must never attempt to disable Client authentication, treat a Client ID as a password, or automatically bypass introspection** upon encountering `invalid_client`.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the connection is: the AS issues an opaque access token after completing OAuth conditions; the RS verifies the token via **introspection** and checks scope, audience, lifetime, revocation, and caching. If the **RS itself fails to authenticate with the introspection endpoint**, this error must likewise be classified as an **AS-caller authentication error**, never confused with `active=false` for the access token sent by the user to the API.

> **Principle:** `invalid_client` means **Client authentication failed or was not accepted by the AS** at the endpoint being called. It **is not synonymous** with `invalid_token` at the RS, `invalid_grant` on an authorization code/refresh token, or `insufficient_scope` when the Client lacks API permissions.

## 2. Involved parties and where failures arise

| Component | Role | Related failures |
|---|---|---|
| **Client** | Web, mobile, backend, or batch service participating in OAuth. | Sending wrong credentials, using an unregistered auth method, missing config. |
| **Authorization Server** | Authenticates Clients when needed, checks grants, scopes/audiences, issues tokens, protects introspection. | Returns `invalid_client` and proper protocol errors; protects info about Clients. |
| **Token endpoint** | Receives grants and issues access tokens/refresh tokens. | `invalid_client`, `invalid_grant`, `unauthorized_client`, `invalid_scope`, etc. |
| **Introspection endpoint** | Receives tokens from RS/authorized callers and returns `active` with metadata per RFC 7662. | Can reject **RS authentication as a Client of the endpoint**, distinct from inactive tokens. |
| **Resource Server** | Verifies opaque tokens via introspection, checks audience/scope/expiration and data policies. | Returns `401 invalid_token` or `403 insufficient_scope` for API requests; AS failures can cause `5xx` when unable to verify. |
| **Identity/secret/key infrastructure** | Stores secrets, private keys, certificates, and rotation policies. | Can break Client authentication due to stale secrets, wrong keys, expired certs, or skewed issuer configs. |

### 2.1. Normal Client Credentials flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /token + client authentication + grant
    AS->>AS: Xác thực Client và kiểm grant/scope/audience
    AS-->>C: 200 + opaque access token
    C->>RS: Request với Bearer access token
    RS->>AS: Introspection đã xác thực bằng credential RS
    AS-->>RS: active=true + metadata được phép
    RS->>RS: Kiểm audience, scope, hạn và quyền nghiệp vụ
    RS-->>C: API response theo quyết định
```

If Client authentication **fails at the token endpoint**, the Client receives no new access token. If **RS authentication fails at the introspection endpoint**, the RS receives no trusted verdict about the access token it is inspecting. Both incidents may manifest as HTTP `401` from the AS, yet they occur at **different interfaces and callers**.

## 3. Client authentication and Client identification are not the same

### 3.1. Confidential client

A **Confidential Client** can keep authentication credentials secret in a controlled environment. For example: a backend service keeping its client secret in a secret manager, or storing a private key for `private_key_jwt`. The AS can require the Client to authenticate at the token endpoint using a registered method.

`client_id` merely **identifies** the Client; that value alone **does not prove** the request sender owns the Client. A request containing `client_id=report-worker` without valid authentication proof may be rejected with `invalid_client` if the Client must authenticate.

### 3.2. Public client

A **Public Client** such as an app running in a browser or a mobile app **has no way to keep a static client secret safe like a confidential backend**. In the Authorization Code flow, public clients typically use **PKCE** and the `client_id` identifier at the token endpoint, per AS-supported profiles.

**PKCE is not Client authentication via a client secret**. PKCE proves the party exchanging the authorization code knows the `code_verifier` tied to the authorization request, helping mitigate code interception/injection; it does not turn frontend code into a confidential client.

For example, with a public Client, omitting `Authorization: Basic ...` may be **completely right**. If the AS configures that Client as confidential and demands a non-existent secret, the incident is a **mismatch between Client type, registration, and token endpoint method**, not a reason to stuff a client secret into a JavaScript bundle.

### 3.3. Comparison table

| Property | Confidential Client | Public Client |
|---|---|---|
| Can keep shared secrets/private keys safe? | Yes, when deployed with proper infrastructure. | Must not be assumed capable of keeping secrets unexposed. |
| Client authentication at token endpoint? | Usually yes, per registered method. | Typically identified by `client_id`, not using long-lived shared secrets to prove Client. |
| What is PKCE's role? | Recommended/required in Authorization Code per modern profiles. | Crucial for binding authorization codes, yet does not replace Client authentication. |
| Common errors | Wrong secret, key/cert, authentication method, tenant/endpoint. | Misconfigured as confidential, wrong `client_id`, `code_verifier`, `redirect_uri`, or authorization code. |
| Can request every scope? | No; still constrained by client registration and policy. | No; still constrained by client registration, user consent, and policy. |

**Do not use Client type as a way to bypass permissions.** Client authentication is only one condition; the AS also verifies grant type, redirect URI where applicable, scope, audience, consent, and risk policy.

## 4. OAuth errors easily confused with `invalid_client`

### 4.1. Key distinction table

| Error code | Common location | Meaning and typical causes |
|---|---|---|
| **`invalid_client`** | Token endpoint, per RFC 6749 Section 5.2 | Client authentication failed: unrecognized Client, missing credentials when required, wrong credentials, or unsupported authentication method. |
| **`unauthorized_client`** | Authorization/token endpoint | Client identified/authenticated yet **not permitted to use the requested grant type** or authorization method. |
| **`invalid_grant`** | Token endpoint | Invalid, expired, revoked authorization code/refresh token/grant, mismatching Client or redirect URI, or reused. |
| **`invalid_request`** | OAuth endpoint | Missing/malformed required parameter, duplicate parameters, invalid multiple auth mechanisms, or malformed request. |
| **`invalid_scope`** | Authorization/token endpoint | Unknown, invalid, or out-of-bounds scope, or scope request issue per profile. |
| **`unsupported_grant_type`** | Token endpoint | AS does not support the `grant_type` requested by the Client. |
| **`access_denied`** | Authorization endpoint | Resource Owner or AS denied authorization in the authorization flow; not a Client proof failure at token endpoint. |
| **`invalid_token`** | RS via Bearer challenge, RFC 6750 | Missing, expired, revoked, invalid access token, or unaccepted by this RS. |
| **`insufficient_scope`** | RS via Bearer challenge, RFC 6750 | Access token accepted yet lacks the scope required for the API. |

Error location and specific profile matter greatly. A Client can encounter multiple consecutive errors within a single integration incident; never troubleshoot solely by **the digits `401`** without checking **which endpoint** the request was sent to.

### 4.2. Error distinction examples

**Example A:** `report-worker` sends the wrong client secret to the token endpoint. The AS returns `invalid_client`.

**Example B:** the secret is right and the Client is authenticated by the AS, yet it is only allowed `authorization_code` and requests `client_credentials`. The AS may return `unauthorized_client` per RFC 6749.

**Example C:** Client auth succeeded, yet the refresh token was revoked or the authorization code was used a second time. The token endpoint may return `invalid_grant`.

**Example D:** the Client was issued an access token for Tasks API; the Client sends it to Billing API. Billing API may return `401 invalid_token` for wrong audience, **not `invalid_client`**.

**Example E:** an RS introspection request carries an expired credential. The AS returns HTTP `401` to the **RS**. The RS could not verify the Client's bearer token, so it must **fail closed** rather than inferring the bearer token was revoked.

## 5. HTTP responses for Client authentication failures at the token endpoint

### 5.1. `invalid_client` in RFC 6749

Per RFC 6749 Section 5.2, when the token endpoint does not accept Client authentication, the AS may return a JSON error response containing `error=invalid_client`. **The HTTP status code is not always fixed at 401**.

Important rules of the standard:

- For token endpoint errors in general, HTTP `400 Bad Request` is the standard response.
- For `invalid_client`, the AS **may** use HTTP `401 Unauthorized` to indicate supported HTTP authentication schemes.
- **If the Client attempted authentication using the HTTP `Authorization` request header, the AS must respond with HTTP `401` and include a `WWW-Authenticate` header matching the authentication scheme used by the Client**, per RFC 6749.
- Sensitive token/error responses need cache prevention, such as `Cache-Control: no-store` and `Pragma: no-cache` per token endpoint requirements.

Example of a confidential Client using **HTTP Basic** with a wrong secret:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-cua-client-credential-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=tasks%3Aread
```

The AS may respond:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

Client credential values are placeholders only. In a real environment, HTTP Basic encoding must comply with OAuth protocol and structure rules, never attaching raw secrets to URLs.

### 5.2. When HTTP `400` may occur

A request using an authentication method outside the HTTP Authorization header or another configuration may cause the AS to return `400` with `invalid_client` per valid implementation/profile:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

**Do not claim “`invalid_client` is always HTTP 401”**. To handle errors properly, the Client should read the **OAuth error code**, HTTP status, and context of the authentication method used. A provider may include `error_description`, yet do not assume the description reveals the full cause.

### 5.3. `error_description` and sensitive information

An error response might contain:

```json
{
  "error": "invalid_client",
  "error_description": "Client authentication failed"
}
```

This is a **safe description**. The AS should not disclose to an unauthenticated caller whether a Client ID exists, how long the secret is, which subject a certificate has, or where a private key configuration is wrong. Details for investigation should go into **access-controlled internal audits**, never exposed raw in responses to external Clients.

## 6. Client authentication methods and method-specific failures

No single client credential style fits every system. The method must be **supported by the AS**, appropriately registered for the Client, and consistently used at the right endpoint.

### 6.1. `client_secret_basic`

The confidential Client sends authentication credentials via the HTTP Basic `Authorization` header at the token endpoint.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Common causes of failure:

- Wrong, expired, or undeployed secret on the service.
- Accidentally pulling a staging secret for production.
- `client_id` mismatches secret, or contains special characters encoded improperly.
- Gateway/proxy accidentally strips the `Authorization` header.
- Provider only allows the Client another method, such as `private_key_jwt` or mTLS.
- Client also sends credentials in the request body, creating an invalid request with **multiple authentication methods**.

**RFC 6749 Section 2.3.1:** when using HTTP Basic with a client password, Client ID and secret must be encoded with `application/x-www-form-urlencoded` per specification before creating Basic credentials. Encoding bugs can make a character-correct password fail authentication.

### 6.2. `client_secret_post`

Some ASs support placing `client_id` and `client_secret` in the form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=report-worker&client_secret=<secret-placeholder>
```

Per RFC 6749, sending the client password in the body is **not recommended** and should be restricted to Clients unable to use HTTP Basic or a stronger profile method. Secrets in the body easily leak into request captures, proxy logs, and debug traces if logging is uncontrolled.

If a Client registered `client_secret_basic` yet sends `client_secret_post`, the AS may reject it. **Do not automatically fall back to a weaker method** after hitting `invalid_client`; check Client registration and AS policy.

### 6.3. `private_key_jwt`

The Client uses a **private key** to sign a JWT client assertion, and the AS verifies it with the public key registered for the Client. This mechanism in the OAuth ecosystem builds on RFC 7523 and related profiles/metadata.

Illustrative request example:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=report-worker&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=<signed-client-assertion-placeholder>
```

The form lines are wrapped for readability; real requests must use valid `application/x-www-form-urlencoded` encoding. **Do not use this placeholder as a real assertion.**

A valid client assertion must meet conditions required by the AS/profile, typically including:

- `iss` and `sub` tied to Client ID per client authentication rules.
- `aud` targeting the exact AS/token endpoint audience per published policy.
- Short `exp`, and `iat`/`nbf` matching valid time windows when used.
- `jti`/anti-replay mechanism when required by profile and policy.
- Acceptable signature/algorithm, with public key belonging to the registered Client.

Typical failure causes:

| Symptom | Possible issue |
|---|---|
| Signature verification failed | Signed with wrong key, AS has not received new key yet, disallowed algorithm. |
| Assertion audience invalid | `aud` mismatches the audience required by AS, especially after URL/issuer changes. |
| Assertion expired/not yet valid | Wrong `exp` or `nbf`, clock skew, signing assertion too early and reusing long after. |
| Issuer/subject mismatch | `iss`/`sub` mismatches Client ID or profile. |
| Assertion replay detected | Reusing an assertion/JTI outside policy. |
| Unsupported authentication method | AS or Client registration has not enabled `private_key_jwt`. |

**Never resolve signature failures by disabling signature verification or allowing `alg=none`.** Keys must come from the Client's trusted registration source, never unconditionally from a `jku` URL self-specified by the assertion.

### 6.4. Mutual TLS (mTLS)

With mTLS Client authentication (RFC 8705), the Client proves identity via a certificate during the TLS handshake per AS-supported profiles. Registration modes like `tls_client_auth` and `self_signed_tls_client_auth` exist, yet **do not mean** every Client with a certificate is accepted by the AS.

Failures can stem from:

- No client certificate sent or untrusted certificate chain.
- Certificate expired, not yet valid, or revoked per PKI policy.
- Certificate subject/SAN/thumbprint mismatches Client registration per chosen method.
- Reverse proxy terminates TLS without safely forwarding client cert state to the AS.
- mTLS endpoint alias/port or truststore differs from regular endpoints.
- Client uses a new cert before AS updates registration or trust anchors.

**Client authentication via mTLS** and **sender-constrained access tokens** are related yet not the same check: authenticating the Client at the AS does not automatically prove the RS checked certificate binding on the access token. If a token is sender-constrained, the RS must verify corresponding proof when the API is called.

### 6.5. Other extension methods

An AS may support `client_secret_jwt`, other JWT assertion methods, or organization-approved profile mechanisms. Regardless of mechanism, error handling must rely on:

- Metadata/methods registered for the Client.
- Endpoint and assertion audience.
- Keys/certificates, TTL, and anti-replay protection.
- Agreed profile compatibility requirements.

**Never invent fallback logic** such as “Basic failed so try POST, POST failed so skip auth”. Lowering authentication strength after a failure creates a **downgrade** risk.

## 7. Failures from Client registration and environment configuration

Many `invalid_client` errors are **configuration** mistakes, not obscure cryptographic bugs. Diagnosis should start with simple, verifiable context.

### 7.1. Wrong environment

```text
AS STAGING:     https://auth-staging.example.com
AS PRODUCTION:  https://auth.example.com

client_id:      report-worker
secret staging: <staging-only>
secret prod:    <production-only>
```

Even when the Client ID shares the same name, **secrets, keys, certs, grants, and registrations** can differ completely across environments. Sending staging credentials to the production token endpoint normally fails authentication. Never copy production secrets to staging just to “make it run”.

### 7.2. Wrong tenant, realm, or issuer

A multi-tenant system may have multiple AS instances/realms:

```text
https://auth.example.com/realms/tenant-a
https://auth.example.com/realms/tenant-b
```

Do not select endpoints solely by Client ID. Bind **Client registration to the configured issuer/tenant**. Calling the wrong realm can trigger `invalid_client` even when the credentials are valid in another realm.

### 7.3. Mismatched authentication method registration

For example, the Client is registered as:

```json
{
  "client_id": "report-worker",
  "token_endpoint_auth_method": "private_key_jwt"
}
```

If the service sends `Authorization: Basic ...`, the AS can return `invalid_client` because the method is disallowed. The metadata above is illustrative within the OAuth client registration ecosystem; cross-check against the AS's actual configuration.

**How to fix:** align Client configuration, AS registration, keys/certificates, and endpoints with the intended method. Never switch registration to `none` just to silence errors if the Client is confidential and requires strong authentication.

### 7.4. Disabled or untrusted Client

The AS may reject a Client that is locked, registration-expired, disabled due to a security incident, or not yet approved. The public response may simply be `invalid_client` to limit information disclosure. Detailed reasons belong to **AS audits/policies**, not inferred from Client-side responses.

## 8. Diagnostic sequence for `invalid_client` errors

When troubleshooting in production, investigate in an order that minimizes risk and avoids leaking credentials.

```mermaid
flowchart TD
    A[Nhận OAuth lỗi từ AS] --> B{Đang gọi endpoint nào?}
    B -->|Token endpoint| C[Đọc HTTP status và error code]
    B -->|Introspection endpoint| I[Kiểm xác thực của RS với AS]
    C --> D{error = invalid_client?}
    D -->|Không| E[Phân loại invalid_grant / unauthorized_client / lỗi khác]
    D -->|Có| F[Kiểm client type, issuer/tenant, endpoint]
    F --> G[Kiểm auth method đã đăng ký]
    G --> H[Kiểm credential/khóa/cert còn đúng và hiện hành]
    H --> J[Kiểm proxy, TLS, encoding, clock]
    J --> K[Đối chiếu audit AS bằng request ID]
    K --> L[Sửa cấu hình an toàn và xác minh với credential hợp lệ]
    I --> M[Phân biệt AS không xác minh được và token inactive]
    M --> N[RS fail closed nếu không có metadata/cache tin cậy]
```

### Step 1 — Identify the failing endpoint

- `/oauth2/token`: issue may be in Client authentication, grant, or token issuance.
- `/oauth2/introspect`: issue may be in **RS credentials/introspection permissions**, not the bearer token.
- `/oauth2/revoke`: depending on profile, the revocation endpoint may also require Client authentication.
- `/authorize`: authorization requests have their own Client identification and errors; do not expect secret authentication like at the token endpoint.
- `GET /v1/tasks` at RS: `401 invalid_token` is a Resource Server access-token rejection, not `invalid_client` at the AS.

### Step 2 — Read HTTP status and OAuth error together

Record **status, error, endpoint, log-safe Client ID, request ID, AS issuer/environment, and timestamp**. Never log raw `Authorization`, `client_secret`, still-valid JWT assertions, or private key contents.

An HTTP `401` alone **is not enough** to conclude the root cause. A proxy/WAF could also return an HTML 401 before the request even reaches the AS, misleading the app into reporting “invalid client”. Confirm the source of the response.

### Step 3 — Check Client type, grant, and method

Is the Client public or confidential? Does `token_endpoint_auth_method`/profile match the request? Is the Client registered to use the grant? Is PKCE applied when needed? Do not skip this step and blindly try random secrets.

### Step 4 — Check issuer/tenant/resource endpoint

Verify the Client is calling **the right AS tenant/environment**. For private-key JWTs, check that the assertion's `aud` matches the exact value required by the AS; for mTLS, check endpoint aliases and that the cert chain reached the AS.

### Step 5 — Check credentials safely

- For secrets, compare versions/identifiers in the secret manager and AS registration **without printing the secret**.
- For JWTs, check key ID, registered public key, alg allowlist, time/audience claims.
- For mTLS, check certificate subject/SAN, validity, chain, truststore, policy, and path to the AS.
- For public Clients, do not add secrets; check Client ID and PKCE/authorization code binding.

### Step 6 — Check network path and request transformations

Proxies can strip `Authorization`, rewrite host/scheme causing JWT audience mismatches, or terminate mTLS improperly. Inspect configurations at each trust boundary using authorized tools, while **never dumping tokens or secrets** in production logs.

### Step 7 — Cross-reference AS audits

If the AS provides internal reason codes, use **request ID/correlation ID** to locate authorized audit events. You do not need to expose Client secrets to diagnose errors. Audits may reveal “method mismatch”, “key not found”, “assertion expired”, or “Client disabled” while the public response remains `invalid_client`.

### Step 8 — Remediate and re-verify

After fixing, test through **the exact token flow** with test credentials or a valid secret/key. Verify the newly issued token carries the right `scope`, `aud`, and TTL; then verify the RS introspects the token and enforces API policy. Do not stop merely because the 401 error disappeared.

## 9. Case study 1: secret rotation causes multiple services to fail token requests

### 9.1. Context

`report-worker` is a confidential Client using `client_secret_basic`. At time T0, operations rotates the secret in the AS and secret manager.

```text
T0: AS nhận secret mới
T1: một số pod vẫn dùng secret cũ
T2: token endpoint trả invalid_client cho các pod đó
T3: access token cũ của một số pod vẫn còn hiệu lực
T4: token cũ hết hạn; các pod không xin được token mới
T5: job/API phụ thuộc bắt đầu lỗi
```

This is a Client authentication failure **caused by credential version skew**, not immediate invalidation of all existing opaque access tokens. However, if the AS has a policy revoking a Client's tokens upon rotation/disabling, old tokens may be affected; check actual state.

### 9.2. Safe remediation

1. Confirm the incident is `invalid_client` at the **token endpoint** rather than `invalid_token` at the RS.
2. Check secret distribution: which pods are still on the old version, did they reload properly?
3. If supported by the AS, use a **controlled overlap window** between old/new credentials for rolling deployment. If overlap is unsupported, prepare a cutover plan with safe rollback.
4. Revoke old credentials **after** all valid Clients have switched and security policy permits.
5. Verify fresh token requests; check that issued tokens carry the right audience/scope and are accepted by the RS via introspection.
6. If the secret might have been exposed, prioritize incident response, emergency rotation, and evaluating revocation of related tokens/grants.

**Do not fix by extending TTL indefinitely**, turning off Client authentication, or placing secrets in URLs. Balance availability with revocation requirements and least-privilege principles.

## 10. Case study 2: private-key JWT wrong audience and clock skew

A confidential Client uses `private_key_jwt`. The AS changed its issuer URL or requires a different assertion audience per contract; some services still sign assertions with the old `aud`.

Illustrative claims example (**unsigned, no authentication value**):

```json
{
  "iss": "report-worker",
  "sub": "report-worker",
  "aud": "https://auth-staging.example.com/oauth2/token",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "assertion-demo-42"
}
```

When sending this assertion to `https://auth.example.com/oauth2/token`, the production AS may reject it for **audience mismatch**. If the Client's clock drifts or the assertion is reused past `exp`, the AS can also reject it.

### 10.1. What to check

- Does assertion audience match **the exact value** specified by the current AS? Never construct a new audience from request-supplied host headers.
- Are `iss` and `sub` bound to the exact `client_id` per profile?
- Do Key ID, registered public key, signature, and algorithm match?
- Are `iat`, `nbf` (if present), `exp`, and system clocks synchronized?
- Is `jti` duplicated within the anti-replay window?
- Does the service sign a **fresh assertion per token endpoint call**, or is it caching a short-lived assertion for too long?

**Do not extend assertion `exp` to multiple hours** just to work around clock skew; use time synchronization and small leeway per AS policy. A Client assertion is not an access token sent to the RS.

### 10.2. Distinguishing two types of audience

| Audience | Who is it for? |
|---|---|
| `aud` in **JWT client assertion** | Audience the **AS accepts when authenticating the Client**, per profile/token endpoint. |
| `aud` in **access token** | **Resource Server** the access token was issued to access. |

These two values **do not substitute for one another**. A Client having assertion `aud=auth.example.com` yet requesting an access token with `resource=tasks-api` can be completely valid: the assertion proves the Client to the AS, while the token is issued for Tasks API.

## 11. Case study 3: proxy drops client certificate in mTLS

### 11.1. Symptoms

The Client holds an unexpired certificate and connects to the edge proxy. However, the AS token endpoint always returns `invalid_client` or rejects TLS.

Possible cause: the proxy terminates TLS at the edge and opens a new connection to the AS without **a secure mechanism to forward/verify client certificate identity**, leaving the AS without valid Client proof.

### 11.2. Checkpoints

- At **which connection** does the AS require the client certificate?
- Is the proxy configured for TLS passthrough, terminate + re-establish mTLS, or gateway authentication trusted by the AS?
- Is there protection against **Clients spoofing headers containing certificate metadata**?
- Do certificate chain, truststore, SAN/subject, and Client registration match?
- Is the path to the AS's mTLS endpoint/alias right?
- If using sender-constrained access tokens, does the RS verify the token's binding to the certificate when the Client calls the API?

Do not simply let the AS trust `X-Client-Cert` sent by any Internet request. Only accept verified metadata from proxies within a **protected trust boundary**, with anti-header-spoofing and end-to-end policies.

## 12. Case study 4: public Client misconfigured as confidential

The SPA application `tasks-web` uses Authorization Code + PKCE. After a Client registration change, the AS begins requiring a client secret at the token endpoint.

### 12.1. Symptoms and misconception

- The SPA sends `client_id`, `code`, `redirect_uri`, and `code_verifier`.
- The AS demands additional Client authentication unsuitable for a public Client.
- The token endpoint may return `invalid_client`.
- A developer thinks “missing client secret, just add the secret to JavaScript”.

That is an **insecure fix**: a secret packaged in the browser will be read by users or attackers, ceasing to be a secret capable of authenticating the Client.

### 12.2. Proper configuration fix

1. Restore the Client registration to public type and corresponding auth method, **if the architecture remains a public SPA**.
2. Enable and enforce PKCE per profile, binding redirect URI, state, and authorization code.
3. If confidential Client authentication is needed, move code exchange/credential storage to a backend/BFF designed to protect secrets, never embedding them in the frontend.
4. Test the full authorize → code → token → API call flow; do not merely test the token endpoint by bypassing PKCE.

**`invalid_grant` after Client auth is fixed** may appear due to expired/reused codes, wrong redirects, or wrong `code_verifier`. That is a different failure, to be handled per grant rather than rotating secrets again.

## 13. RS authentication failures at the introspection endpoint

With opaque tokens, the RS typically calls the introspection endpoint to learn whether the access token is active and what metadata it carries.

### 13.1. Successful introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_7g2_example&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

The RS must still verify audience, scope, lifetime, and resource permissions. `active=true` does not automatically allow every request.

### 13.2. Inactive token

The AS returns a successful HTTP response with:

```json
{
  "active": false
}
```

This is a **valid verdict on token state**: the token may be expired, revoked, nonexistent, or the AS withholds status from the caller per policy. The RS typically rejects the API request with `401 invalid_token`.

**Do not infer from `active=false` that the RS authenticated wrongly to the AS**, as those are two distinct issues.

### 13.3. RS authentication failed

If the RS introspection Client's credentials were rotated, method is wrong, certificate is invalid, or caller lacks endpoint permissions, the AS may return HTTP `401`/`403` per endpoint protection rules.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{
  "error": "invalid_client"
}
```

The body here is an AS-dependent example; **RFC 7662 does not require every introspection failure to carry an `invalid_client` body**.

What the RS knows now: **there is no trusted introspection response to evaluate the token**. The RS must:

1. Never treat HTTP 401 from the **AS** as `active=false` for the user's token.
2. Never forward raw credentials or internal config errors to the API-calling Client.
3. Use a **still-valid introspection cache** if policy permits and within token lifetime/TTL; otherwise, **fail closed** and return an appropriate service error, such as `503`.
4. Emit alert telemetry `INTROSPECTION_CLIENT_AUTH_FAILED` and fix the RS's credential/registration config.
5. Never skip authentication when introspection fails, and never accept a token just because its string starts with `opq_`.

### 13.4. End-to-end distinction table

| Where it occurs | HTTP response | How the system must interpret it |
|---|---|---|
| Token endpoint returns `401 invalid_client` | AS rejects Client requesting token. | Client fixes credential/method/config; no new token issued. |
| Introspection endpoint returns HTTP `401` to RS | AS rejects introspection caller's auth/authorization. | RS **cannot verify token**; fail closed, handle as dependency error. |
| Introspection returns HTTP `200 {"active":false}` | AS returns verdict that token is inactive. | RS rejects bearer token, typically `401 invalid_token`. |
| Tasks API returns `401 invalid_token` | RS rejects access token for API. | Client needs a valid access token; do not assume Client authentication is wrong. |
| Tasks API returns `403 insufficient_scope` | Token valid yet lacks action permission. | Client needs appropriate permission/grant; refreshing usually does not expand scope. |

## 14. Client authentication failures and refresh tokens

When a Client sends `grant_type=refresh_token` at the token endpoint, **Client authentication and refresh token validity are two independent checks**.

Confidential Client example:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example
```

Possible errors:

- **`invalid_client`:** Client's secret/cert/assertion is wrong or auth method disallowed.
- **`invalid_grant`:** refresh token expired, revoked, mismatches Client, or grant no longer valid.
- **`invalid_scope`:** Client requests an invalid scope set per contract.
- **`unauthorized_client`:** Client not allowed to use that grant type.

**Do not rotate the refresh token to fix `invalid_client`** if the issue is the confidential Client's secret. Conversely, if Client auth succeeded yet the refresh token was revoked, changing the secret will not revive the refresh token.

### 14.1. Refresh token rotation and reuse

With refresh token rotation, a used refresh token may no longer be accepted by the AS; reuse detection can cause the AS to revoke the token family per policy. An `invalid_grant` error here may indicate replay risk or Client concurrency bugs.

Designs need single-flight refresh, refresh token protection, safe conflict handling, and avoiding infinite retries with an already-used refresh token. **Never skip Client authentication checks when refresh fails**.

## 15. Does Client authentication determine scope and audience?

Client authentication only confirms **who is requesting the token** at the protocol level. It does not answer “which APIs is the Client allowed to call and what may it do?”.

For example, `report-worker` has valid credentials and the AS identifies the Client. This Client is registered solely for:

```text
grant_type = client_credentials
scope      = tasks:read
audience   = https://tasks-api.example.com
```

If the Client requests `scope=payments:write` for `https://payments-api.example.com`, the AS must still enforce policy; **valid credentials do not create new permissions**.

The outcome may be a profile-appropriate authorization/scope/resource error or a restricted actual granted scope set, depending on the AS contract. **Do not assume every rejected request is `invalid_client`**; pick the code matching the check that actually failed.

### 15.1. Permissions at the Resource Server must still be checked

The AS successfully issues an opaque token with `scope=tasks:read` and Tasks API audience. The RS introspects and sees `active=true`. A `POST /tasks` request must still be rejected if `tasks:create` is needed. When reading a task belonging to another tenant, the RS must also enforce object permissions.

**Successful Client authentication is not the final check** of token validation or authorization.

## 16. Defending against credential stuffing, brute force, and enumeration

The token endpoint is an attractive target because it receives Client identity proofs. The AS should handle `invalid_client` without creating an **oracle** that leaks Client IDs/secrets.

### 16.1. AS-side measures

- Use TLS; disallow sending Client secrets over plain HTTP.
- Rate-limit on appropriate keys (Client ID, trusted IP/context, tenant), avoiding throttling the entire AS because of one misbehaving Client.
- Apply anti-brute-force policies, anomaly detection, and auditing; avoid locking entire Clients in a way easily abused for DoS.
- Do not return public error descriptions distinguishing “Client ID exists” from “wrong secret”.
- Store credentials with appropriate protection; avoid logs or snapshots readable for secrets.
- Enforce the registered Client authentication method; never auto-downgrade.
- Ensure private-key JWT/mTLS undergoes real cryptographic and trust-policy verification.

### 16.2. Client-side measures

- Store secrets/private keys in a secret manager or controlled key infrastructure, never in source code, public build artifacts, or environment variables dumped into logs.
- Use Client- and environment-scoped credentials; do not share one secret across all services when Clients can be separated.
- Maintain rotation workflows, post-deploy health checks, and least-privilege credential read access.
- Do not infinitely retry `invalid_client`: this error usually requires **fixing configuration/credentials**, not a transient failure that resolves by calling repeatedly.
- Never write HTTP Authorization headers, signed assertions, client_secret, or refresh tokens into exception messages.

## 17. Retries, circuit breakers, and avoiding incident amplification

When the token endpoint continuously returns `invalid_client`, every pod retrying immediately can overload the AS and mask the real cause.

| Outcome | Strategy Client/RS should use |
|---|---|
| `invalid_client` due to config/credentials | Do not fast-retry infinitely; flag config error, alert, check rotation/registration. |
| `unauthorized_client` | Check grant registration/policy; do not arbitrarily swap secrets. |
| `invalid_grant` | Handle expired/revoked grant, re-authorization, or sync refresh rotation per policy. |
| AS HTTP `429` or `5xx` | Bounded retries, exponential backoff + jitter, honor valid `Retry-After`. |
| Connection timeout | Bounded retries, circuit breaker; do not endlessly resend same auth code/refresh token without accounting for idempotency/reuse. |
| Introspection HTTP `401` due to wrong RS credentials | RS fails closed; fix introspection config, do not retry-flood the AS. |
| Introspection timeout, valid cache exists | Can continue within approved cache TTL and SLO; still check audience/scope per request. |
| Introspection timeout, no valid cache | Fail closed, appropriate service error; **never** allow API because AS is failing. |

### 17.1. “Unable to verify” differs from “invalid token”

The RS can use an internal taxonomy:

```text
VERIFIED:
    introspection active=true + required metadata hợp lệ
REJECTED:
    active=false hoặc token sai issuer/audience/expiry/profile
INDETERMINATE:
    network/TLS/HTTP/authentication/schema error khi gọi AS
```

**There is never an `INDETERMINATE → PERMIT` transition** unless the RS genuinely holds a verified **still-valid** cache entry and policy allows its use. Never implicitly extend stale cache TTL via stale-on-error.

## 18. Operational observability and incident investigation dashboard

To diagnose `invalid_client`, the AS and Client need metrics **distinct enough without exposing secrets**.

### 18.1. AS-side metrics

- Token endpoint `invalid_client` rate by display-safe Client ID, authentication method, environment/tenant, and endpoint.
- Rates of `unauthorized_client`, `invalid_grant`, and `invalid_scope` to avoid misclassifying error layers.
- Client assertion verification failure counts (signature/`aud`/`exp`/`jti`) at internal reason-code level.
- mTLS certificate, TLS handshake, and truststore failure counts.
- Token endpoint latency p95/p99, `429`, `5xx`, rotation and deployment events.
- Count of Clients disabled or disallowed from using grants per policy.

### 18.2. Client-side metrics

- Token request success/failure rates by `grant_type` and Client configuration version.
- Secret/key/cert update timestamps, pod config versions in use, count of workers not yet reloaded.
- `401/400` from AS by `error` and endpoint, separated from HTTP 401/403 from RS.
- Refresh success rate, reuse errors, timing errors, and retry/circuit-breaker open counts.
- Rate of tokens nearing expiration while the Client fails to obtain new tokens.

### 18.3. RS-side metrics

- Introspection HTTP 401/403/5xx and timeouts, separated from `active=false`.
- API rates of `401 invalid_token`, `403 insufficient_scope`.
- Cache hit/miss, effective TTL, revocation lag, and fail-closed request counts due to unavailable introspection.
- Events of wrong issuer/audience metadata or AS contracts missing required fields.

**Do not use raw tokens, secrets, or per-request `jti` values as ultra-high-cardinality metric labels**. Logs should use correlation IDs and standardized reason codes; if deeper investigation is needed, inspect AS audits under authorized access.

## 19. Production Client authentication incident response procedure

A suggested runbook:

1. **Confirm impact scope:** Which Clients/tenants, only token endpoint or also introspection, which deploy/rotation preceded the start?
2. **Classify the real failure:** `invalid_client` at the token endpoint, `invalid_grant` on refresh, or HTTP 401 for RS on introspection?
3. **Preserve safe evidence:** request IDs, timestamps, auth method, configuration version, TLS/proxy status; never copy secrets/tokens into tickets.
4. **Stop retry storms:** throttle synchronized retries, apply backoff, keep circuit breakers active; never let Clients bypass policy to “save” APIs.
5. **Check secrets/keys/certificates:** cross-check secret manager, AS registration, issuer/realm, assertion claims, and TLS chain.
6. **Remediate under control:** fix credential distribution, deploy key overlap if AS-supported, revert to a known-safe configuration if needed.
7. **Verify post-remediation:** obtain fresh tokens with right grant/scope/audience; verify opaque introspection and RS authorization.
8. **Security assessment:** if credentials could have leaked or a Client was compromised, execute rotation/revocation/grant invalidation per response plan.
9. **Monitor recovery:** `invalid_client` drops, token issuance and API 401/503 return to baseline, no unintended privilege escalation.
10. **Post-incident review:** fix secret rollout, integration tests, monitoring, key/cert expiry alerts, and runbook docs.

### 19.1. Do not confuse configuration rollback with disabling security

A valid rollback returns to **a verified safe configuration**. A wrong rollback disables Client authentication, removes certificate enforcement, switches `private_key_jwt` to `none`, or turns off introspection to let all API requests through.

If the incident arose from a leaked secret, **never re-enable the revoked secret** just because an old service still uses it. Instead distribute a new credential and address related lifetimes/grants/tokens.

## 20. Client authentication failure test matrix

Development teams should maintain tests at the **token endpoint**, **introspection endpoint**, and **Resource Server**, especially when upgrading AS versions or rotating secrets/keys.

| Test case | Condition | Expected result |
|---|---|---|
| Valid confidential Client | Valid `client_secret_basic`, allowed grant/scope/audience. | Token endpoint issues token per policy. |
| Wrong secret | Wrong Basic credentials. | `invalid_client`; if using HTTP Authorization header, HTTP 401 + appropriate `WWW-Authenticate`. |
| Missing required credential | Confidential Client sends no auth. | Issues no token; appropriate client authentication error. |
| Unknown Client ID | Unregistered Client or wrong tenant. | Rejects Client without over-disclosing ID existence. |
| Wrong auth method | Client registered `private_key_jwt` yet sends Basic. | Fails Client authentication; does not auto-downgrade method. |
| Sending both Basic and body secret | Two Client auth mechanisms at once, disallowed. | Rejects request per policy/protocol. |
| Wrong environment URL | Staging credential sent to production AS. | Does not authenticate with another environment's secret. |
| Disabled Client | Valid credentials yet Client no longer permitted. | AS refuses token issuance per policy. |
| Disallowed grant | Valid Client auth, using grant type outside registration. | `unauthorized_client` or appropriate error, never mislabeled `invalid_client`. |
| Revoked refresh token | Valid Client auth, refresh token no longer valid. | `invalid_grant`. |
| Wrong PKCE | Public Client exchanges authorization code with wrong `code_verifier`. | Issues no token; typically `invalid_grant` per flow/profile. |
| Public SPA without secret | Client registered public, valid PKCE and grant. | Demands no fake secret; processes token request per profile. |
| Private-key JWT key mismatch | Assertion signed with unregistered key. | Fails Client auth; internal audit reason recorded. |
| Private-key JWT wrong `aud` | Assertion targets staging/wrong URL. | Fails Client auth; never skips assertion audience check. |
| Private-key JWT expired | Stale `exp` or future `nbf` assertion. | Rejects assertion per policy. |
| Private-key JWT replay | Reusing prohibited assertion/JTI. | Rejects per anti-replay policy. |
| mTLS missing cert | Client requires mTLS yet cert fails to reach AS. | TLS/auth fails; no unauthenticated fallback. |
| mTLS cert wrong Client | Valid chain cert yet mismatches registration. | Rejects Client. |
| Proxy strips `Authorization` | Token endpoint receives request lacking Basic header. | Issues no token; alerts proxy/config error. |
| Secret rotation overlap | Some pods use old key/secret during approved window. | Matches rollout policy; post-cutover old credential rejected. |
| RS introspection credential wrong | RS calling `/introspect` gets HTTP 401. | RS fails closed; does not conclude Bearer token inactive. |
| Introspection returns `active=false` | RS authenticated properly, token inactive. | RS returns `401 invalid_token` on API call. |
| Introspection timeout, cache miss | No trusted metadata. | Fails closed, appropriate service error. |
| Valid token yet wrong audience | Active opaque token, another API's `aud`. | RS `401 invalid_token`, even though prior Client auth succeeded. |
| Valid token yet missing scope | Active and right aud, lacks operation permission. | RS `403 insufficient_scope`. |
| Sender-constrained token missing proof | Token has binding, Client presents wrong cert/DPoP proof. | RS rejects despite active token. |

**Integration tests must use mock or environment-authorized test credentials/tokens**; never store real Client secrets, private keys, production refresh tokens, or live access tokens in test fixtures. With external OAuth providers, test against **published and registered contracts** rather than expecting every provider to return identical `error_description` bodies.

## 21. Full walkthrough: from Client failure to verified opaque token

Suppose `report-worker` uses Client Credentials to read Tasks API.

### 21.1. Initial failure state

The service sends an old Basic credential:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <old-client-credential-demo>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=tasks%3Aread
```

The AS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

**Conclusion:** The Client is not authenticated by the AS; no new access token exists. The Client must inspect secret version, authentication method, Client registration, and environment.

### 21.2. After fixing credentials

Once the Client uses approved credentials, the AS authenticates the Client, checks grant `client_credentials`, scope `tasks:read`, and audience `https://tasks-api.example.com`, then issues:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_new_8B2_example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read"
}
```

`expires_in=300` is a **300-second** lifetime, not a timestamp. `access_token` is an illustrative opaque token; the Client must not decode the string to deduce scope/audience.

### 21.3. Resource Server verifies the new token

The Client calls:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_new_8B2_example
```

The RS uses **the RS's own introspection credential** to call the AS. The AS returns:

```json
{
  "active": true,
  "client_id": "report-worker",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

The RS checks boolean `active`, AS/issuer source, audience, scope, lifetime, and `report-worker`'s permissions per service policy. If all conditions pass, the request is permitted. If the Client takes this token to Billing API, Billing must reject for **wrong audience**, even though Client authentication at the token endpoint just succeeded.

### 21.4. Another failure occurring afterward

If the RS rotates its introspection credential without updating properly, the AS returns HTTP 401 when the RS introspects. Now **token issuance is working**, yet **the RS cannot verify tokens**. The RS must fail closed (lacking valid cache), investigate **RS Client authentication at the introspection endpoint**, and avoid treating `report-worker`'s bearer token as revoked.

## 22. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “Every OAuth HTTP 401 is `invalid_client`.” | Must check endpoint and OAuth error; RS has `invalid_token`, AS has caller authentication errors. |
| “`invalid_client` always returns HTTP 401.” | RFC 6749 permits 401; if Client authenticated via `Authorization` header then 401 + appropriate challenge is mandatory. |
| “Having a Client ID means the Client is authenticated.” | Client ID is an identifier, not a secret or possession proof. |
| “PKCE replaces Client authentication for all confidential Clients.” | PKCE protects the authorization code; confidential Clients must still authenticate if profile requires. |
| “SPAs need embedded secrets to stop getting 401 from token endpoints.” | No; register public Client/PKCE or use a credential-protecting backend. |
| “Valid secret means Client can request any grant and scope.” | AS must still check `unauthorized_client`, scope, audience, consent, and policy. |
| “Refresh `invalid_grant` means wrong secret.” | Refresh token/grant can be invalid even when Client auth succeeds. |
| “mTLS handshake succeeding means Client is definitely registered.” | AS must still check certificate identity/policy tied to the Client. |
| “Assertion `aud` equals API audience.” | Client auth JWT assertions target the AS; access tokens target the RS. |
| “AS introspection returning HTTP 401 means bearer token is revoked.” | **RS authentication with AS** may be wrong; token has not been reliably evaluated. |
| “On introspection errors, RS should pass requests to preserve availability.” | Without valid proof/unexpired cache, fail closed. |
| “Validly signed JWT needs no audience/scope.” | RS tokens must check audience, profile, lifetime, and access permissions. |
| “`invalid_client` can be fixed by auto-switching to `client_secret_post`.” | Risks downgrade/bypassing registration; only use AS/Client-approved methods. |
| “Secret rotation finished so old tokens are definitely revoked.” | Depends on AS policy; verify validity and separate revocation workflows. |

## 23. Self-check questions

**1.** A confidential Client sends HTTP Basic with a wrong secret and the token endpoint returns `invalid_client`. Per RFC 6749, if the Client used the `Authorization` header, how must the AS respond over HTTP?  
**Answer:** It must return HTTP `401 Unauthorized` along with a `WWW-Authenticate` header matching the HTTP authentication scheme used; the body may contain `invalid_client`.

**2.** A Client authenticates successfully yet is not registered to use `client_credentials`. Which error is more accurate than `invalid_client`?  
**Answer:** `unauthorized_client`, because the issue concerns permission to use a grant type for an already-identified/authenticated Client.

**3.** A public SPA using PKCE is asked for a client secret by the AS. Should the secret be placed in the JavaScript bundle?  
**Answer:** No. Fix the Client registration/flow for a public Client, or move credentials to a confidential backend/BFF per suitable architecture.

**4.** The RS calls introspection and the AS returns HTTP 401 because the RS client secret is wrong. Can the RS return `401 invalid_token` claiming “user token invalid”?  
**Answer:** No. The AS has not verified the token for the RS; that is a dependency/RS-to-AS authentication failure. Without unexpired cache, the RS must fail closed, return an appropriate service error, and alert operations.

**5.** Introspection returns HTTP 200 with `{"active":false}`. Is that the same as HTTP 401 due to wrong RS authentication?  
**Answer:** No. `active=false` is the AS's token evaluation verdict; HTTP 401 from introspection is an authentication/authorization failure of the endpoint caller.

**6.** A Client uses `private_key_jwt`, yet assertion `aud` points to the staging token endpoint while the request hits production. Should it be accepted because the signature is valid?  
**Answer:** No. The AS must verify assertion audience, issuer/subject, lifetime, keys, and policies; a valid signature alone is insufficient.

**7.** The AS rotates a confidential Client's secret. Some old access tokens remain unexpired; are they automatically revoked?  
**Answer:** Not necessarily. Credential rotation and token revocation are related yet separate decisions depending on AS policy and security events.

**8.** A Client Credentials token was successfully issued by the AS for Tasks API yet used at Billing API. Is this error a Client authentication failure?  
**Answer:** No. Token-issuance Client authentication may have succeeded; Billing RS must reject due to wrong **audience**.

**9.** The AS returns `invalid_client` repeatedly. Should the Client continuously retry without backoff or try another secret in production?  
**Answer:** No. Classify configuration/credentials, mitigate retry storms, use audits/request IDs, fix the secret source via an approved workflow, and avoid probing secrets.

**10.** An opaque token is unexpired, yet introspection times out and RS cache misses. Can the RS rely on Client-supplied `expires_in` to allow it?  
**Answer:** No. The RS needs verified token proof from the AS or a trusted unexpired cache; never trust Client-declared metadata, and fail closed.

## 24. Standards references for lookup

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `2.3` on Client authentication, `5.2` on `invalid_client` and token endpoint errors, `4.4` Client Credentials, `6` refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`, and Resource Server responses; distinguished from Client authentication at AS.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, and protecting Authorization Code flows.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertions used in Client authentication, verifying claims/signatures.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication via mTLS and access token binding.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): client metadata and registering authentication methods.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): endpoint metadata and authentication methods published by AS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): authenticating and protecting introspection endpoints, `active`, scope/audience/time metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation and Client authentication at the revocation endpoint per context.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying JWT access tokens at RS, distinct from JWT Client assertions.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): practices protecting grants, Clients, refresh/access tokens, and modern OAuth risks.

**Conclusion:** **Client authentication failures** happen when a caller to the AS fails to prove its identity under the Client's registered method or fails authentication policy. **`invalid_client` at the token endpoint**, **`invalid_grant` on grants**, **`invalid_token` at the Resource Server**, and **RS authentication failures at the introspection endpoint** must be diagnosed differently. Proper remediation means **checking Client type, issuer/tenant, auth method, secrets/keys/certificates, proxies, and time**, never disabling authentication or trying weaker methods. When an RS cannot introspect an opaque token, it must **fail closed** if no valid cache exists; once a token is verified, it must still check **scope, audience, lifetime, revocation, and business permissions**.
