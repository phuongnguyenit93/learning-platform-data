# Basic Authentication

In OAuth 2.0, **Basic authentication** is commonly used to **authenticate an OAuth client with an Authorization Server (AS)** when the client calls the **token endpoint**. The client sends `client_id` and `client_secret` via HTTP `Authorization: Basic ...`, and the AS verifies that secret before considering issuing an access token. This is commonly called the **`client_secret_basic`** method.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, two stages must be distinguished: **the client authenticating with the AS to request a token** and **the client presenting the opaque bearer access token to the Resource Server (RS) to call an API**. The first stage may use Basic, while the second typically uses `Authorization: Bearer <access_token>`. Basic is **not** an opaque token format and **does not replace** introspection, checking scope, audience, expiration, revocation, or resource permissions.

This lesson belongs to the **Client authentication** chapter, focusing on Basic in OAuth 2.0: structure, RFC 6749 encoding rules, where it is used, handling confidential/public clients, errors, and security practices in systems issuing opaque access tokens.

> **Key point to remember immediately:** Base64 in Basic is only **representation encoding**, not security encryption. Only use client secrets over a verified **HTTPS/TLS** channel, protect the secret, and never write raw Basic headers to logs.

## 1. What does Basic authentication do in an OAuth flow?

Suppose a backend service `inventory-worker` wants to call `orders-api`. The service is registered with the AS as a **confidential client**, having a `client_id`, authentication mechanism, and allowed grants/scopes/audiences.

Basic workflow:

1. The backend calls `POST /oauth2/token` with a valid grant and HTTP `Authorization: Basic ...`.
2. The AS checks the credentials and client identity, then checks **whether the client is allowed to use the grant**, request the scope, and access the target resource.
3. If authorized, the AS generates a random **opaque access token** and stores metadata such as `client_id`, scope, audience, lifetime, and status.
4. The backend receives `access_token`, `token_type=Bearer`, and metadata in the token response over HTTPS.
5. The backend calls the RS using the **Bearer access token**, not using the client secret as an API credential.
6. The RS introspects the opaque token via the AS or a trusted verification mechanism and independently checks audience, scope, and resource permissions.

```mermaid
sequenceDiagram
    autonumber
    participant C as Confidential client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /token + Basic(client_id, client_secret) + grant
    AS->>AS: Xác thực client và kiểm tra grant/scope/audience
    AS->>AS: Sinh opaque access token và lưu metadata
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect (RS xác thực với AS)
    AS-->>RS: active, scope, aud, exp... theo quyền RS
    RS->>RS: Kiểm tra token, audience, scope và quyền dữ liệu
    RS-->>C: Kết quả theo chính sách
```

**An authenticated client can still be denied token issuance.** Authentication answers “does this application match the registered identity?”; authorization answers “which grant, which scope, and which API is that application allowed?”.

## 2. Where is Basic used, and where is Bearer used?

| Communication path | Typical header | Value carried | Verifier |
| --- | --- | --- | --- |
| Client → AS token endpoint | `Authorization: Basic ...` | **Client** authentication credentials | AS |
| Client → RS API | `Authorization: Bearer ...` | Issued **access token** | RS, typically via AS introspection for opaque tokens |
| RS → AS introspection endpoint | Possibly `Authorization: Basic ...` | Credentials authenticating the **RS/introspection caller** | AS |
| Client → AS revocation endpoint | Client auth mechanism accepted by AS, possibly Basic | Client credentials and token to revoke in body | AS |

**Do not use both Basic and Bearer schemes simultaneously in a single Authorization header.** In the diagram, they belong to **separate HTTP requests**. Systems are also not required to use Basic at every endpoint: the AS may configure mTLS, `private_key_jwt`, or another method.

Three types of secrets must be distinguished:

- **Client secret**: used by the AS to authenticate the **OAuth client** when that method is configured.
- **Access token**: credential typically used to access a **Resource Server**, having scope/audience/lifetime.
- **Refresh token**: credential used by the client at the **token endpoint** to request a new access token when grant/policy permits; not sent to the RS as an access token.

Calling an API with a user's Basic password is **a different API authentication model**, not what `client_secret_basic` is about. Do not infer from the name “Basic” that end users must send usernames/passwords to the AS or RS.

## 3. HTTP Basic header structure

Under the HTTP Basic scheme (RFC 7617), a credential conceptually looks like:

```text
Authorization: Basic base64(username ":" password)
```

In **OAuth 2.0 client password authentication** (RFC 6749, Section 2.3.1), `username` corresponds to the **form-encoded `client_id`**, and `password` corresponds to the **form-encoded `client_secret`**. Procedure:

1. Retrieve `client_id` and `client_secret` from a trusted source, such as a secret manager.
2. Encode **each value separately** using `application/x-www-form-urlencoded` per OAuth 2.0 rules (RFC 6749, Appendix B).
3. Join the **two encoded values** with **a single colon `:`**.
4. Convert the joined string to bytes and apply **standard Base64** per HTTP Basic.
5. Send `Authorization: Basic <base64-value>` over HTTPS to the appropriate AS endpoint.

```text
client_id                       = "worker:orders"
client_secret                   = "pa+ss:demo"

form_encode(client_id)          = "worker%3Aorders"
form_encode(client_secret)      = "pa%2Bss%3Ademo"

credential_truoc_base64        = "worker%3Aorders:pa%2Bss%3Ademo"
Authorization header           = "Basic " + base64(credential_truoc_base64)
```

All values in the example are solely to explain the transformation, **not usable secrets**.

### Why form-encode each part before joining?

A raw `:` inside a client ID can be interpreted by HTTP Basic as **the separator between username and password**. Under RFC 6749, separately encoding `worker:orders` to `worker%3Aorders` solves this issue. Similarly:

| Character in original client credential | Common form-encoded representation | Reason |
| --- | --- | --- |
| `:` | `%3A` | Not mistaken for the Basic separator |
| `+` | `%2B` | Not mistaken for a space when form-decoding |
| Space | `+` | `application/x-www-form-urlencoded` rule |
| `%` | `%25` | Prevents misinterpretation of escape sequences |
| `&` | `%26` | Not mistaken for form pair delimiter |
| Unicode characters | Percent-encoded UTF-8 byte sequence | Preserves original value consistently per Appendix B |

Do not Base64-encode raw `client_id:client_secret` without considering OAuth encoding rules, especially if credentials contain `:`, `+`, `%`, or non-ASCII characters. A good OAuth SDK usually handles this step; **test compatibility with the AS**, rather than assuming every HTTP Basic library implements OAuth encoding properly.

**Standard Base64 differs from base64url.** `Authorization: Basic` uses standard Base64, not the unpadded base64url style commonly used to represent opaque tokens. Do not choose the encoding algorithm based on whether the access token has the `opq_...` format.

## 4. Python code to construct a client_secret_basic header

Example using Python's standard library to represent the exact steps; **contains no real credentials**, sends no requests, and writes no Basic header to logs:

```python
import base64
from urllib.parse import quote_plus


def build_client_secret_basic(client_id: str, client_secret: str) -> str:
    if not isinstance(client_id, str) or not isinstance(client_secret, str):
        raise TypeError("client credentials must be strings")
    if not client_id or not client_secret:
        raise ValueError("empty client credential is not permitted by this client")

    # OAuth 2.0 RFC 6749: form-encode từng phần trước khi ghép bằng ':'.
    encoded_id = quote_plus(client_id, safe="", encoding="utf-8")
    encoded_secret = quote_plus(client_secret, safe="", encoding="utf-8")
    credential = f"{encoded_id}:{encoded_secret}".encode("ascii")

    # Base64 chuẩn của HTTP Basic, không phải base64url.
    b64_value = base64.b64encode(credential).decode("ascii")
    return f"Basic {b64_value}"


# Dữ liệu kiểm thử giả:
header = build_client_secret_basic("worker:orders", "pa+ss:demo")
assert header.startswith("Basic ")
decoded = base64.b64decode(header.removeprefix("Basic ")).decode("ascii")
assert decoded == "worker%3Aorders:pa%2Bss%3Ademo"
```

**Example limitations:** this is only a **header construction function**, lacking a real token endpoint, secret manager, TLS validation, retries, masking, or credential lifecycle management. In production, read credentials from a secret management store, never hardcode or print `header` to the console. Never send Basic headers to a hostname derived from untrusted data; use a preconfigured AS URL, verify TLS, and control redirects to avoid sending credentials to another host.

A well-maintained OAuth 2.0 library supporting `client_secret_basic` is generally preferable to building the entire request manually. Test with credentials containing special characters, control secrets in memory, and prevent the HTTP client from auto-logging headers.

## 5. Client Credentials example: authenticating the client and issuing an opaque token

The **Client Credentials grant** is appropriate when a **confidential client** calls an API using the application's own permissions, without a user granting permission on each request.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-cua-client-id-va-client-secret-da-form-encode>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
```

The placeholder **is not real Base64**. In an actual deployment, the request must be sent over HTTPS; the AS verifies the Basic credential before deciding whether `client_credentials` is allowed, `orders.read` is granted, and which audience/resource may be accessed.

An illustrative success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_x7R9b2K4",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The opaque token above is an illustrative value only. **The AS decides the granted scope**, and may reject or restrict it relative to the requested scope per policy. The audience is bound to the token in metadata by the AS even when there is no `aud` field in the token response.

The client then calls the RS:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_x7R9b2K4
```

In this request, **the Basic client secret is not sent**. The RS verifies the bearer token and checks audience, scope, expiration, and permissions on the order/tenant. `client_credentials` does not inherently represent a user; user-level access permissions must be modeled separately.

## 6. Does Authorization Code + PKCE still need Basic?

**Possibly yes**, depending on **the client type and registered authentication method**:

- **Confidential web/backend client**: can use `client_secret_basic` at the token endpoint to prove client identity. If using Authorization Code, code binding, redirect URI, and **PKCE** are still needed per design/best practice.
- **Public client** such as an SPA running in a browser or publicly distributed mobile app: **cannot keep a client secret confidential**. Never hardcode `client_secret` into JavaScript, mobile bundles, or distributed source code and call it a confidential client. Public clients use mechanisms meant for public clients and PKCE, not relying on an embedded Basic secret.
- **Confidential client using mTLS/`private_key_jwt`**: can authenticate with that mechanism instead of Basic if supported and registered with the AS.

Example token request from a **confidential client** after an authorization code flow:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-secret-basic-placeholder>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=code_example_once&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier-hop-le>
```

This sample only illustrates request shape. In practice, `code_verifier` must be valid and match the `code_challenge` bound during authorization; the authorization code must be unused/unexpired, belong to the right client, and match the redirect URI when required. **Basic does not replace PKCE**, nor does it prove which scopes the user approved.

If Basic is valid yet the authorization code is wrong or already used, the AS must reject the grant; no token may be issued just because the client authenticated. Conversely, a valid code with failed client authentication also cannot complete the exchange for a confidential client.

## 7. Basic at the introspection endpoint: authenticating the Resource Server

In opaque token systems, the **RS often needs to verify tokens with the AS**. The introspection endpoint per **RFC 7662** must be protected so unauthorized parties cannot probe token existence/status or read token metadata.

Example of an RS calling introspection with credentials **dedicated to the RS**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-da-dang-ky-cua-orders-api>
Content-Type: application/x-www-form-urlencoded

token=opq_example_x7R9b2K4&token_type_hint=access_token
```

`Basic` is **one option** to authenticate the introspection caller; RFC 7662 does not require every AS to use Basic. The AS may use mTLS or another mechanism per policy. **Do not take `inventory-worker`'s `client_secret` and send it in place of `orders-api`'s credentials**: the identity calling introspection and the OAuth client issued the token are two distinct roles.

The AS must perform at least:

1. Authenticate the introspecting party's identity and verify permission to use the endpoint.
2. Look up the token via a secure mechanism and check whether it is expired, revoked, or invalidated per policy.
3. Disclose only metadata that the RS is authorized to know. Do not let an arbitrary RS probe tokens intended for other resources.
4. Return `active` and necessary metadata per the AS–RS contract.

If the token is active and the AS is permitted to disclose the information, the response may be:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

If the token is inactive or detailed status cannot be disclosed, the AS may return:

```json
{"active": false}
```

**Only `active` is the core required field per RFC 7662**, while `scope`, `aud`, `exp`, and other fields depend on the AS contract/policy. If the RS strictly requires scope and audience and the AS does not provide them, the RS must reject rather than assuming all permissions. And **HTTP 200 from introspection does not mean `active: true`**.

### What happens if Basic authentication for the RS fails?

The AS must handle it as an **introspection caller authentication error** (e.g., HTTP 401), **not treat it as a token result of `active: false`** in the sense that the token was checked. Unauthenticated callers must not use the endpoint to probe whether a token exists.

## 8. What does RFC 6749 require regarding client_secret_basic?

Important rules when a client is issued a **client password**:

- **The AS must support HTTP Basic client authentication for clients issued a client password**, per RFC 6749 Section 2.3.1. This does not mean every client or every modern method must use Basic.
- Clients use **`client_id` as the Basic username** and **`client_secret` as the Basic password**, after encoding each value per `application/x-www-form-urlencoded`.
- An AS may support authenticating clients via `client_id` and `client_secret` parameters in the request body, though **this method is not recommended**, and should be reserved for clients unable to use Basic or a stronger mechanism. Do not automatically fall back by sending the secret in multiple places.
- **Do not use more than one client authentication method in a single request**. For example, do not send both Basic and `client_secret` in the body “to be safe”.
- Requests containing client secrets must be sent over **TLS**, and credentials must be protected in storage and in transit.

**Version and policy note:** production systems may support OAuth 2.0 alongside newer profiles/recommendations, preferring mTLS or client assertions for high-risk clients. Alternative options must be registered and tested with the AS, never randomly switching authentication methods per request.

## 9. Basic does not encrypt secrets: risks and mitigations

Base64 is easily decoded back into the joined string. Anyone reading the Basic header can harvest **still-valid client credentials** and use them to request tokens within what the AS allows.

| Risk | Wrong example | Mitigation |
| --- | --- | --- |
| **No TLS or unverified TLS** | Sending Basic over HTTP | Use HTTPS only, verify certificates and hostnames |
| **Credentials in logs/traces** | Logging full `Authorization` or HTTP requests | Redact sensitive headers/bodies at client, gateway, AS, and collectors |
| **Secret embedded in public client** | Putting `client_secret` in SPA or APK/IPA | Do not treat public clients as confidential; use PKCE and appropriate mechanisms |
| **Redirects leaking Authorization** | HTTP client auto-forwards credentials to another host | Pin AS URL, control redirects, and never forward sensitive headers cross-host |
| **Sharing secrets across multiple services** | Multiple RSs and clients sharing one credential | Separate identities and secrets per client/RS, grant, and environment |
| **Secrets living forever** | No rotation plan after incidents | Rotate, revoke old secrets, monitor usage |
| **Client secret guessing** | Sending many consecutive invalid Basic requests | Rate limiting, anomaly detection, alerts, and high-entropy credentials |
| **Overly broad client permissions** | One client can request every scope/audience | Enforce least-privilege grants, scopes/audiences, and appropriate token TTLs |
| **Checking only client secret then issuing token** | Skipping grant/consent/resource policies | Authenticate client **and** verify all authorization conditions |

**Basic is not a sender-constrained method for access tokens.** Basic authenticates the client to the AS; if the subsequent access token is a **Bearer** token, it remains vulnerable to replay if stolen. Systems can use **mTLS** or **DPoP** to bind tokens to the sender when supported, but that is a separate design and does not appear automatically just because the client used Basic at the token endpoint.

## 10. Storing, rotating, and revoking client secrets

The client secret is a **longer-lived credential than the access token** in many architectures. Protecting it directly impacts an attacker's ability to request **new tokens**:

1. Issue secrets with appropriate randomness; do not use guessable passwords, shared default environment variables, or public secrets in repositories.
2. Store in a **secret manager/KMS-backed secret storage** or organizationally approved mechanism; restrict read permissions strictly to workloads needing it.
3. Deliver from the secret manager to the process over a protected channel; do not print to console, crash dumps, telemetry, or responses.
4. Each client and environment has its own secret; restrict client grants/scopes/audiences independently of secret strength.
5. Design **rotation** with a safe transition phase: issue a new secret, deploy clients, verify usage, then revoke the old secret per policy. An AS may temporarily support multiple secrets for one client during transition, but clear limits are required.
6. Upon suspected exposure, disable the exposed secret and assess **access tokens/refresh tokens already issued** to the client. Revoking a client secret **does not implicitly revoke** all old access tokens; corresponding revocation, session, and introspection policies are needed.
7. Alert when an old Basic credential continues to be used after the mandatory rotation cutoff, or appears from unexpected network/workload sources.

On the AS side, storing and comparing secrets must use proper credential storage design; minimize keeping plaintext and use timing-leak-resistant comparison where needed. Do not invent unreviewed custom secret encryption schemes. **Eliminating secrets from logs from the start** is better than trying to find and scrub copies after they enter observability systems.

## 11. Error classification: client authentication, grant, token, and scope

When Basic fails, pinpoint the exact **failure layer**:

| Scenario | Detecting party | Typical outcome |
| --- | --- | --- |
| Missing/wrong client secret of confidential client | AS token endpoint | `invalid_client` |
| Authenticated client not permitted to use `client_credentials` | AS token endpoint | `unauthorized_client` |
| Expired/reused authorization code or PKCE mismatch | AS token endpoint | `invalid_grant` |
| Client requests invalid scope per AS | AS token endpoint | `invalid_scope` or policy-based restriction decision |
| Token endpoint issues valid access token yet wrong audience when calling RS | RS | Typically `401 invalid_token` |
| Valid token, right audience, yet missing endpoint scope | RS | `403 insufficient_scope` |
| Introspection confirms token is no longer active | RS | Typically `401 invalid_token` |
| AS introspection times out and RS has no valid cache | RS | Deny access; possibly `503` per API policy |

According to RFC 6749, if a client **attempted authentication via the `Authorization` header** and authentication fails, the AS must use **HTTP 401** and include an appropriate `WWW-Authenticate` matching the authentication method used:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
WWW-Authenticate: Basic realm="oauth2-token"

{
  "error": "invalid_client"
}
```

Do not return raw `client_id`, `client_secret`, Basic headers, hash values, or internal reasons enabling account enumeration. Use generic error codes with a correlation ID so operations teams can check authorized audit logs.

**Do not confuse** `401 invalid_client` at the **token endpoint** with `401 invalid_token` at the **Resource Server**. A wrong Basic method does not prove a previously issued access token has expired.

## 12. Common pitfalls when implementing client_secret_basic

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Directly Base64-encoding raw strings when credentials contain `:` or `+` | AS misparses client ID/secret | Form-encode **each value separately** before joining and Base64-encoding |
| Using unpadded base64url instead of standard Base64 | Header violates Basic format or is incompatible with AS | Use standard Base64 |
| Sending `client_secret` in both Basic and form body | Multiple client auth methods, violates OAuth rules | Pick **one** registered method |
| Using Basic at `orders-api` instead of a Bearer token | Confuses client credential with resource-calling credential | RS receives access token under appropriate scheme, usually Bearer |
| Believing Basic is enough to grant all scopes | API privilege escalation | AS checks grant, scope, audience, and policy |
| Hardcoding secrets in source or public apps | Secrets are easily copied | Use a secret manager; public clients do not use shared secrets |
| AS/RS logs all HTTP headers | Leaks secrets and bearer tokens | Redaction at every layer |
| Using the same secret at token and introspection for everyone | Hard to bound identities/permissions, widens incident blast radius | Separate client identities and introspection callers |
| Basic client auth fails yet AS still issues opaque token | Fails to authenticate requester | Reject prior to issuance |
| Continuously auto-retrying wrong Basic credentials | Increases load and may lock client | Distinguish credential errors from infra errors; no infinite retries |
| Skipping audience check at RS because trusted client obtained token | Token substitution across APIs | RS checks audience, scope, expiration, and resource permissions |
| Rotating secret while ignoring refresh/revocation | Old credentials or old tokens remain valid unexpectedly | Complete rotation/incident response policy |

## 13. Basic and fault tolerance in opaque token systems

Two aspects must be designed separately:

### 13.1. Token endpoint unable to authenticate client

If Basic credentials are wrong, the client should inspect configuration, secret versions, and encoding mechanisms; **do not try another grant, drop Basic, or move the secret into the body as a workaround**. If the AS suffers an outage, the client needs timeouts, backoff retries, and rate limits. The AS must never “temporarily skip Basic to issue tokens”.

Clients can continue using **already-issued and still-valid access tokens** until expiration/revocation per policy, but must not infer that a revoked client secret necessarily makes old access tokens inactive.

### 13.2. Introspection endpoint unavailable

The RS may encounter timeouts when the AS is failing. Never equate **unable to introspect** with `active: true` or `active: false`. If the RS holds a trusted introspection cache **within its policy TTL**, it may use it; otherwise, **deny access**.

Introspection caching must bind the token/fingerprint to the issuer and caller/resource context, enforce TTL capped by remaining lifetime (when `exp` is present), and provide invalidation mechanisms when rapid revocation is required. Client Basic authentication does not eliminate revocation lag caused by RS caching.

## 14. Operations and auditing without exposing Basic credentials

Components that should be observed:

- Token endpoint request count, rates of `invalid_client`, `unauthorized_client`, `invalid_grant`, and `invalid_scope`, broken down by authenticated client where possible.
- Client authentication method **at a categorical level** such as `client_secret_basic`, `private_key_jwt`, or `tls_client_auth`, without logging header values.
- Cases where an old secret is used after rotation, anomalous Basic failure counts, and workload source changes.
- Opaque token issuance count, granted scopes/audiences under controlled categorical labels, token state persistence errors.
- Introspection `active: false` rate, cache hit/miss, AS timeouts, and revoked-token detection lag.

Example internal audit event on successful client authentication, containing no credentials:

```json
{
  "event_type": "oauth.client_authenticated",
  "timestamp": "2026-12-05T09:00:00Z",
  "client_id": "inventory-worker",
  "auth_method": "client_secret_basic",
  "outcome": "success",
  "correlation_id": "req_demo_847"
}
```

If Basic fails and a valid client has not been identified, do not record the request-declared `client_id` as an authenticated identity; a protected input identifier may be logged with query access restricted where needed against abuse. Audit data must have retention policies, read access controls, and integrity protection. **Do not attach secrets, access tokens, or per-user token fingerprints to high-cardinality metric labels**.

## 15. Functional and security test matrix

| Scenario | Expected outcome |
| --- | --- |
| Confidential client sends valid Basic to token endpoint | AS authenticates, then checks grant, scope/audience |
| Valid Basic yet client forbidden from using grant | Reject `unauthorized_client` |
| Valid Basic yet `scope` disallowed | AS does not issue out-of-policy permissions |
| Basic wrong secret | `invalid_client` and 401/appropriate challenge when auth via header |
| Basic missing header in auth-required request | AS rejects, issues no token |
| `client_id` contains `:`, `client_secret` contains `+` | Form-encode each part separately, receives exact original credentials |
| Basic uses Base64URL instead of standard Base64 | Test detects incompatible encoding |
| Client sends Basic and `client_secret` in body in same request | AS rejects multiple authentication methods |
| SPA embeds client secret in bundle | Security test detects flawed public/confidential design |
| Valid Client Credentials request yet disallowed target audience | Do not issue token for out-of-policy API |
| Authorization Code valid client Basic yet wrong PKCE | `invalid_grant`, no token issued |
| RS receives `Authorization: Basic` instead of Bearer on Bearer-required endpoint | Reject; do not treat client secret as access token |
| RS introspection via Basic has wrong credentials | AS rejects caller, discloses no token `active` status |
| RS introspection succeeds, `active: false` | RS rejects access token |
| Active token yet wrong audience | RS rejects, even though client Basic auth succeeded when requesting token |
| Active token right audience yet missing scope | `403 insufficient_scope` |
| AS introspection timeout, no trusted unexpired cache | RS denies access; handles dependency error |
| Disable old secret after rotation | Requests using old Basic secret rejected; evaluate old tokens separately |
| HTTP/TLS/AS error with Basic header | Redaction ensures logs/traces/errors contain no client secret |

In particular, tests must run across the **actual gateway, HTTP client, AS, and RS** during integration; a correct encoding function alone does not guarantee proxies won't log secrets or frameworks won't forward Authorization headers across redirects.

## 16. End-to-end scenario: Basic succeeds yet token is still rejected

Suppose `inventory-worker` has valid `client_secret_basic` and is allowed to request tokens for `orders-api` with scope `orders.read`.

1. The backend requests a token via `POST /token` with a valid Basic header. The AS authenticates the client, checks the `client_credentials` grant, and checks allowed scope.
2. The AS issues opaque token **T1** with `aud=orders-api`, `scope=orders.read`, 15-minute lifetime; metadata resides in the AS store.
3. The backend calls `GET /orders/42` with `Authorization: Bearer T1`. The RS introspects the token, checks audience and scope, then verifies order read permission by client/tenant. If conditions are met, the request succeeds.
4. The backend sends **the same T1** to `billing-api`. Even though Basic previously succeeded, Billing must **reject for wrong audience**. To call Billing, the backend must request an appropriate token under allowed grants and resources, not modify T1.
5. Security rotates `inventory-worker`'s client secret. `POST /token` requests using the old Basic secret fail after the secret is revoked, yet **T1 does not implicitly become revoked**; the AS/RS need separate policies to revoke issued tokens when needed.
6. T1 is revoked by the AS due to suspected exposure. Fresh introspection returns `active: false`; the RS rejects it, subject to approved short cache lag. Valid Basic on a new token request also does not allow the RS to accept the revoked T1.

**Lesson learned:** Basic solves **OAuth client authentication when requesting tokens**, rather than guaranteeing every subsequent token is used for the right resource, with sufficient scope, or unrevoked. Policy from AS to RS must be enforced continuously.

## 17. client_secret_basic implementation checklist

- Classify **confidential clients** and **public clients** accurately; do not embed client secrets in publicly distributed SPAs/mobile apps.
- AS and client agree on `client_secret_basic` as the registered authentication method; authenticate client **before** issuing access tokens.
- Encode **each** client ID/secret per `application/x-www-form-urlencoded`, join with `:`, and use **standard Base64** for the Basic header.
- Always use HTTPS/TLS and verify certificates/hostnames; only send credentials to trusted AS endpoints, controlling redirects.
- Do not send secrets via multiple methods in the same request; avoid putting secrets in query strings or request bodies if Basic is supported.
- AS checks **grant, scope, audience/resource, consent/policy** separately after authenticating the client; do not treat valid Basic as maximum permissions.
- Keep secrets in a secret manager with clear permissions and rotation; maintain credential exposure response procedures assessing issued tokens.
- RS uses **access tokens (typically Bearer)** when clients call APIs, never accepting Basic client secrets in place of access tokens.
- If introspection uses Basic, the **RS/introspection caller's** credentials are managed separately from token-requesting client credentials.
- AS protects the introspection endpoint, limits disclosed metadata, and RS always checks `active`, audience, scope, expiration, and resource permissions.
- Errors `invalid_client`, `invalid_grant`, `unauthorized_client`, `invalid_token`, `insufficient_scope`, and AS timeout errors are properly classified.
- Logs, traces, metrics, audits, and error reporting are tested **not to contain Basic headers, client secrets, access tokens, or refresh tokens**.

### Self-check questions

1. In OAuth 2.0, does `Authorization: Basic` at the token endpoint authenticate the **client** or the end user?
2. Why must `client_id` and `client_secret` be **separately form-encoded** before joining with `:` and Base64-encoding?
3. Does Base64 in Basic keep credentials confidential if the request travels over HTTP without TLS?
4. Why is a publicly distributed SPA not considered a confidential client just because its source code contains a `client_secret`?
5. If Basic is valid yet the authorization code fails PKCE, may the AS issue a token?
6. Why does the RS require a Bearer access token instead of using a Basic client secret?
7. When an RS introspects an opaque token using Basic, is the authenticated identity the OAuth client that received the token or **the RS calling introspection**?
8. Does revoking a client secret mean all issued access tokens are revoked instantaneously?
9. Distinguish `invalid_client` at the token endpoint from `invalid_token` at the Resource Server.

**Remember:** `client_secret_basic` is a mechanism to **authenticate a confidential OAuth client with an Authorization Server**, not a method to issue or verify opaque tokens at an API. Using Basic requires RFC 6749-compliant credential encoding, **HTTPS/TLS**, secret management, and tight authorization. After the AS issues an access token, the Resource Server must still verify the token via introspection or a trusted mechanism, checking audience, scope, expiration, revocation, caching, and resource permissions. **Successful client authentication does not replace any authorization or token validation step.**

**Standards references:** RFC 6749 (The OAuth 2.0 Authorization Framework, especially Section 2.3.1 and Appendix B); RFC 7617 (The 'Basic' HTTP Authentication Scheme); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7636 (Proof Key for Code Exchange); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
