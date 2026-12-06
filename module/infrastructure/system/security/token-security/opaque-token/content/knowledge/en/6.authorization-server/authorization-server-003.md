# Client Authentication

## 1. What is client authentication in OAuth 2.0?

In OAuth 2.0, a **client** is an application that requests access to resources and uses an access token to call a **Resource Server (RS)**. The **Authorization Server (AS)** is the system that processes grants, enforces policies, and issues tokens. **Client authentication** is the process by which the AS verifies whether a client calling an endpoint actually proves its registered client identity, using an authentication method permitted for that client.

For example: the `billing-worker` service needs to obtain an opaque access token to read invoices from the Billing API. It sends a `client_credentials` request to the token endpoint. The AS must authenticate the `billing-worker` service itself before issuing a token carrying the `billing.read` scope and an audience for the Billing API. If it relies solely on a caller-declared `client_id=billing-worker` string, anyone could impersonate the service.

Key points to remember:

- `client_id` is an **identifier for looking up registration**, not a secret and not sufficient proof of authentication.
- A **confidential client** is capable of keeping credentials secure or using a trustworthy authentication method; the AS can require it to prove its identity.
- A **public client** (an app running in a browser, an app installed on a user device, etc.) generally **cannot reliably hold a shared secret**. It is usually identified by the AS via `client_id` and bound to grants using appropriate mechanisms, but must not be considered to have proven its identity merely through `client_id`.
- Client authentication is **distinct from** user authentication (*resource owner authentication*) and **distinct from** access token verification at the RS.
- **PKCE** protects the authorization code exchange from being used by a party lacking `code_verifier`; PKCE **does not by itself turn a public client into a confidential client**.

This lesson belongs to the **Authorization Server** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is how the AS authenticates clients when issuing, refreshing, introspecting, or revoking **opaque access tokens**, along with requirements for scope, audience, lifetime, caching, and fault tolerance.

## 2. Three distinct security questions

Before designing endpoints, distinguish the following questions:

| Question | Who checks? | Typical evidence/conditions used | What happens if confused? |
| --- | --- | --- | --- |
| **Which client is calling the token endpoint?** | Authorization Server | Client secret, private key JWT, mTLS certificate, or a method accepted by the AS | External party impersonates a confidential client to request tokens |
| **Which user authenticated and what permissions did they allow?** | AS, potentially coordinating with an Identity Provider | Login session, authorization request, consent/policy, authorization code | Issuing tokens exceeding user or grant permissions |
| **May this access token be used at this API?** | Resource Server, often querying the AS via introspection | `active`, issuer, audience, scope, lifetime, business permissions | API accepts tokens for the wrong target, expired, or lacking permissions |

For example: the AS successfully authenticating the `billing-worker` backend **does not mean** that backend is granted every scope. Client authentication proves who the caller is according to AS configuration; **authorization policy** is what decides which grants, audiences, and scopes are issued. Similarly, an RS receiving `active: true` still must check the right audience and resource permissions.

In OAuth 2.0, an AS can issue a token for the **client credentials grant** without an end user. Therefore, do not assume every token or every client authentication ties to a `sub` that is a user ID.

## 3. Public client vs. confidential client

Client classification is based on **the ability to securely hold authentication credentials in the actual runtime environment**, not simply on the application's name.

| Client type | Typical environment | Can hold a shared secret? | Common choices |
| --- | --- | --- | --- |
| **Confidential client** | Backend server, controlled internal daemon, server-to-server service | Yes, when secrets/keys/certificates are managed securely | `client_secret_basic`, `private_key_jwt`, mTLS depending on AS |
| **Public client** | SPA running entirely in browser, native/mobile app distributed to user devices | Cannot guarantee secrecy of secrets embedded in app code | Authorization Code + PKCE; do not rely on embedded secrets |
| **Hybrid/BFF app** | Browser interacting with an operator-controlled backend-for-frontend | Backend can be a confidential client; browser remains a public environment | Backend stores credentials/tokens server-side, separating responsibilities cleanly |

**Do not embed a confidential client's client secret in public JavaScript, APKs/IPAs, or desktop apps**: users or attackers can extract it. Obfuscating or storing a secret in compiled source code does not create a durable confidentiality guarantee.

For a public client:

1. The AS knows `client_id` to look up configuration, redirect URIs, and allowed grants.
2. The client uses **Authorization Code + PKCE S256** when appropriate; the AS validates the authorization code, redirect URI, and `code_verifier`.
3. The AS does not treat `client_id` or a `client_secret` placed inside a publicly distributed app as trustworthy authentication evidence.
4. The AS restricts grants, scopes, audiences, and refresh token policies commensurate with the client's trust level.

For a confidential client:

1. The AS registers at least one appropriate authentication method.
2. The client presents credentials at a TLS-protected endpoint.
3. The AS authenticates the caller, then **still verifies allowed grants, scopes, audiences, and client permissions**.
4. Credentials must have a lifecycle: issuance, authorization, storage, rotation, revocation, and auditing.

## 4. Client Registry: what must the AS know before authenticating?

The AS must maintain trustworthy configuration for each client. An illustrative record:

~~~yaml
client_id: billing-worker
client_type: confidential
token_endpoint_auth_method: private_key_jwt
grant_types:
  - client_credentials
allowed_scopes:
  - billing.read
allowed_audiences:
  - https://api.example.com/billing
access_token_format: opaque
access_token_ttl_seconds: 600
jwks_uri: https://billing.example.com/oauth-jwks.json
status: active
~~~

This is an **example data model**, not a mandatory Client Registry format under RFC 6749. An actual AS may use a database, metadata generated by a client registration process, or an IAM system. The `jwks_uri` URL in the example is registered metadata and must be tightly controlled; do not fetch keys from an arbitrary URL supplied by a request.

Important attributes:

- `client_id`, active status, and client type.
- Allowed grants/response types, redirect URIs, and PKCE policy.
- `token_endpoint_auth_method` and corresponding verification info (hash of secret, trusted public key/JWKS, certificate, or trust anchor).
- Allowed scopes, resources/audiences, tenants, and token limits.
- Policies for TTL, refresh tokens, revocation, rate limits, and other security conditions.

**Keys/certificates in registration do not automatically imply permission to issue every token.** A client may authenticate properly yet still be blocked for requesting excessive scope, an invalid audience, or a disallowed grant.

RFC 7591 and RFC 7592 describe capabilities for dynamic client registration and registration management if supported by the AS; many organizations still register manually for control. Either way, the AS must **bind authentication configuration to a specific client**, avoiding client or tenant mix-ups.

## 5. Client authentication flow at the token endpoint

For confidential clients, the AS must authenticate the caller **before issuing an access token** per grant. Illustrative diagram for a service using `client_credentials`:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Billing Worker (confidential client)
    participant AS as Authorization Server
    participant CR as Client Registry
    participant TS as Token Store
    C->>AS: POST /token: client_credentials + client auth
    AS->>CR: Tải phương thức, khóa/secret, grant, scope, audience
    CR-->>AS: Cấu hình đã đăng ký
    AS->>AS: Xác thực caller và kiểm tra client active
    AS->>AS: Xác thực grant, scope và resource được yêu cầu
    AS->>TS: Lưu opaque token, client_id, scope, audience, exp
    AS-->>C: access_token, token_type, expires_in
    C->>C: Lưu token an toàn trong thời hạn được phép
~~~

An example of a successful response:

~~~json
{
  "access_token": "opaque_R4...random-handle",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "billing.read"
}
~~~

This is an illustrative string, **not a usable credential**. `expires_in` indicates remaining validity in seconds; the value 600 is an example policy.

A sensible implementation sequence is:

1. Enforce TLS and limit HTTP methods, request sizes, and request rates.
2. Identify the client configuration via `client_id` or the identity derived from the authentication mechanism; do not trust caller-asserted attributes.
3. Verify the client is active and matches the **registered authentication method**; reject requests containing multiple conflicting authentication methods.
4. Verify the evidence for the exact method (secret, assertion signature, or certificate).
5. Check allowed grants, scope policy, audience/resource, and grant-specific constraints.
6. Issue an unpredictable opaque token, store state/bindings, and return it over a protected channel.

The AS needs to limit **error information** enough for the client to handle errors properly without letting outsiders enumerate clients, probe credentials, or guess token states.

## 6. Authentication methods for confidential clients

OAuth and related specifications allow several mechanisms. Which methods the AS supports must be clearly declared in metadata/configuration and bound to the Client Registry.

| Method | How does the client prove identity? | Pros | What needs protection |
| --- | --- | --- | --- |
| **`client_secret_basic`** | `client_id` and secret via HTTP Basic at the token endpoint | Easy to integrate, widespread | Secret is a shared secret; TLS, secure storage, rotation |
| **`client_secret_post`** | `client_id` and `client_secret` in form body | Compatible with some legacy systems | Body can be logged; avoid when Basic or stronger mechanisms are available |
| **`client_secret_jwt`** | JWT assertion signed with shared secret | Avoids transmitting raw secret in every request | Strong secret, verify signature/audience/time/jti, anti-replay |
| **`private_key_jwt`** | JWT assertion signed with client's private key | AS only needs public key to verify | Protect private key, JWKS, algorithms, key rotation, and replay |
| **mTLS client authentication** | Client certificate authenticated at TLS layer | Can use certificate infrastructure/HSM, no shared secret | CA/trust anchor, binding certificate to client, lifecycle, and TLS proxy |

Not every AS implements every method. The client and AS must agree on the **exact method and endpoint**; there is no way to infer from `client_id` which secret or key will be valid.

### 6.1. `client_secret_basic`

According to RFC 6749, a confidential client with a password can use HTTP Basic at the token endpoint. Example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing.read
~~~

The Basic part is Base64 of the credential pair encoded according to HTTP Basic/OAuth rules; **Base64 is not encryption for secrecy**. HTTPS is an essential requirement to protect credentials in transit. In implementations, client ID and secret values also have form-encoding rules before combination under HTTP Basic as specified in RFC 6749 §2.3.1; standard OAuth libraries should be used rather than concatenating strings manually.

The AS must verify the secret matches the registered client, the client's status, and the `client_secret_basic` method. Log authentication events without **storing the raw `Authorization` header**.

### 6.2. `client_secret_post`

Some ASs allow sending the secret in the form body:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
client_secret=<secret-placeholder>
~~~

RFC 6749 allows placing credentials in the body in supported cases but **does not recommend this option if HTTP Basic is available**. Logging/monitoring tools often capture request bodies, so the `client_secret` field must be scrubbed. Never place secrets in query strings or URLs.

### 6.3. `private_key_jwt`

The client creates a **signed JWT client assertion**, and the AS verifies it with the registered public key. Instead of presenting a shared secret, the client proves access to the private key.

Illustrative payload:

~~~json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1893455100,
  "exp": 1893455160,
  "jti": "unique-assertion-id-874"
}
~~~

In OAuth JWT client authentication (RFC 7523):

- `iss` and `sub` identify the client; for client authentication, they are usually **both equal to `client_id`**.
- `aud` must match the Authorization Server/token endpoint per accepted configuration; do not trust arbitrary audiences set by the client.
- `exp` limits the assertion acceptance window. `iat` is supporting information and can be further enforced by policy; avoid long-lived assertions.
- `jti` supports replay prevention; the AS should record used assertions within the validity window or apply an equivalent replay protection mechanism.
- The AS accepts only **configured signing algorithms**, selecting keys from trusted registrations; do not accept the `none` algorithm or blindly trust a `jku`/`jwk` URL specified by an untrusted request.

Token request sending the assertion:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer&
client_assertion=<signed-client-assertion-jwt>
~~~

Do not confuse a **client assertion JWT** with a **JWT access token**. A client assertion is used only to authenticate the client at the token endpoint; the AS **can still issue an opaque access token** for the RS. The two tokens have separate purposes, audiences, and lifetimes.

### 6.4. mTLS client authentication

**Mutual TLS (mTLS)** requires the client to present a certificate and prove possession of the private key during the TLS handshake. The AS checks the certificate chain and how the certificate maps to a registered client. RFC 8705 describes methods such as `tls_client_auth` and `self_signed_tls_client_auth`.

~~~mermaid
sequenceDiagram
    participant C as Confidential Client
    participant TLS as AS / TLS Gateway
    participant APP as OAuth Token Endpoint
    C->>TLS: TLS handshake + client certificate
    TLS->>TLS: Xác minh chứng chỉ và chứng minh sở hữu khóa
    TLS->>APP: Kênh bảo vệ + danh tính chứng chỉ đã xác thực
    APP->>APP: Ánh xạ chứng chỉ với client_id đăng ký
    APP-->>C: Token response sau khi kiểm tra grant/scope/audience
~~~

If TLS is terminated at a proxy, **the certificate identity passed to the AS must traverse a trusted boundary**; the AS must not trust an `X-Client-Cert` header sent arbitrarily by an Internet user. Certificates, rotation procedures, CA controls, and trust store configurations must be protected.

RFC 8705 also supports **certificate-bound access tokens** to bind token usage to the caller's certificate. However, authenticating a client with mTLS and issuing a **sender-constrained access token** are **two separate configuration decisions**: it is possible to use mTLS to authenticate the client while the issued token remains Bearer if the AS/RS do not enable token binding.

### 6.5. DPoP is not client authentication

**DPoP (RFC 9449)** is an application-layer proof-of-possession mechanism that binds token usage to a sender's key. A DPoP proof typically contains a signature, timestamp, request identifier, and request details; the RS verifies the binding according to standards and policy.

DPoP **does not by itself authenticate a confidential OAuth client's identity at the token endpoint**. A client may use DPoP to bind tokens while still having to perform `private_key_jwt`, mTLS, or another client authentication method when required by the AS.

## 7. Client authentication in Authorization Code + PKCE

A client with user login goes through two groups of steps: **user authorization** and **exchanging the authorization code for a token**. Do not use the client's name as proof that the user consented or that the code is valid.

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser / người dùng
    participant C as Client
    participant AS as Authorization Server
    C->>C: Tạo state, code_verifier và code_challenge
    C->>AS: GET /authorize + client_id + redirect_uri + scope + PKCE
    AS->>B: Xác thực và consent nếu cần
    B-->>AS: Hoàn tất cấp quyền
    AS-->>C: Redirect với authorization code và state
    C->>AS: POST /token + code + code_verifier (+ client auth nếu confidential)
    AS->>AS: Kiểm tra client, code một lần, redirect URI, PKCE
    AS-->>C: Opaque access token theo scope/audience được cấp
~~~

For a **public client**, the AS cannot treat an embedded secret as an identity guarantee. Use `client_id` to associate the grant with registration and **enforce PKCE checks** per policy; also verify `redirect_uri` matches registration and the code is single-use.

For a **confidential client**, the AS both authenticates the client via its registered method **and** verifies the authorization code, redirect URI, and PKCE. **PKCE does not replace the client authentication requirement of a confidential client**.

If an attacker obtains another client's authorization code, that code must not be exchangeable for a token without the proper client/redirect URI/verifier bindings. These mechanisms complement `state` checking and callback protection; do not oversimplify to "with PKCE, no further checks are needed".

## 8. Client authentication during refresh token, introspection, and revocation

Client authentication does not appear only during initial token issuance. The AS also needs to identify callers in token lifecycle management operations.

| Endpoint / operation | Caller | Appropriate checks | Why important for opaque tokens? |
| --- | --- | --- | --- |
| **`/token` — `client_credentials`** | Confidential client | Client auth, grant, scope, resource/audience | Issues token for authenticated service identity |
| **`/token` — `authorization_code`** | Public or confidential client | Client auth if confidential; code, redirect URI, and PKCE per policy | Blocks exchanging codes for the wrong client |
| **`/token` — `refresh_token`** | Client holding refresh token | Client auth if needed; refresh token binding to client, grant state, replay/rotation | Blocks another client from using a stolen refresh token |
| **`/introspect`** | RS/caller allowed by AS | Authenticate and **authorize** caller querying token/metadata | Prevents leaking scope, subject, and token status to outsiders |
| **`/revoke`** | Authorized client | Identify caller per endpoint rules; permission to revoke token/grant | Prevents an arbitrary client from revoking or probing other tokens |

### 8.1. Refresh token: binding to the client

Suppose confidential client `billing-dashboard` was issued a refresh token. When it sends a refresh request, the AS checks **both** the refresh token **and** client authentication via its registered method.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=<refresh-token-placeholder>
~~~

The AS must reject refresh tokens that are revoked, expired, replayed, or **do not belong to the calling client**. For public clients unable to prove a reliable shared secret, the design needs a mechanism such as **refresh token rotation** or sender-constrained refresh tokens per RFC 9700 and AS policy. Newly issued access tokens must not implicitly carry broader scopes than the initial grant.

### 8.2. Introspection: the Resource Server must also be identified

When an RS receives an opaque token and calls **RFC 7662 token introspection**, the AS needs to authenticate and authorize the introspecting party:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The RS's introspection credentials **do not have to be the same credential set used by a client to request tokens**. Dedicated identities/permissions should be granted to each RS, specifying which tokens the RS is allowed to query and what metadata is returned.

Example result:

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "billing.read",
  "aud": ["https://api.example.com/billing"],
  "exp": 1893456000
}
~~~

In RFC 7662, `active` is the core Boolean field; other metadata is returned if present and permitted for disclosure. `client_id` helps identify the client issued the token but **does not replace audience/scope checks**. If the token is inactive or the AS is not permitted to disclose status, it may return `{"active": false}`.

**Distinguish three states**:

- HTTP 200 with `active: true`: token is active **according to the AS**; the RS still checks audience/scope/business permissions.
- HTTP 200 with `active: false`: token is not accepted based on the introspection result.
- HTTP 401/403 or RS auth error, timeout, 5xx: **caller or introspection infrastructure error**; do not treat the token as `active: true`.

### 8.3. Revocation: do not make revocation rights public

RFC 7009 describes how a client sends a token to the revocation endpoint when supported by the AS:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

The AS identifies the caller and enforces client/grant bindings before executing the revocation policy. According to RFC 7009, a successful response typically does not distinguish an already-revoked token from a non-existent token to limit information disclosure. Revoking an access token does not automatically mean revoking every refresh token or session: revocation scope must have a clear policy.

## 9. Verification model at the AS: before issuing an opaque token

The pseudocode below shows that **client authentication is one input step**, not the entire token issuance decision:

~~~text
function handle_token_request(request):
    require_https_and_valid_http_request(request)

    registered_client = lookup_registered_client(request)
    if registered_client is missing or disabled:
        return oauth_error("invalid_client")

    if registered_client.is_confidential:
        if not authenticate_by_registered_method(request, registered_client):
            return oauth_error("invalid_client")
    else:
        if request.provides_unexpected_client_secret:
            return oauth_error("invalid_request")
        # client_id không được coi là bằng chứng xác thực public client

    if not grant_allowed_for_client(request.grant_type, registered_client):
        return oauth_error("unauthorized_client")

    if request.grant_type == "authorization_code":
        require_one_time_code_bound_to_client_redirect_and_pkce(request)
    if request.grant_type == "refresh_token":
        require_valid_refresh_bound_to_client_and_grant(request)

    granted_scopes = resolve_allowed_scopes(request, registered_client)
    granted_audience = resolve_allowed_resource(request, registered_client)
    if scopes_or_audience_not_allowed:
        return oauth_error("invalid_scope_or_other_policy_error")

    opaque_token = CSPRNG_generate_unpredictable_handle()
    persist_secure_token_record(
        digest_or_hmac(opaque_token),
        client_id=registered_client.client_id,
        scopes=granted_scopes,
        audience=granted_audience,
        expires_at=short_lived_deadline,
        grant_binding=current_grant
    )
    return token_response(opaque_token)
~~~

The pseudocode illustrates the decision flow, **not a directly runnable RFC implementation**. In particular, actual error codes must conform to the OAuth endpoint contract, not return the literal string `invalid_scope_or_other_policy_error` as a standard code.

There should be a clear boundary between **authentication** (does the caller have the right identity), **token issuance authorization** (what is the client allowed to request), and **token state** (issued, expired, revoked). When issuing an opaque token, the AS stores enough data for the RS to verify later without disclosing excessive metadata.

## 10. Authentication errors and HTTP handling

The OAuth token endpoint has its own error code set. Several errors need to be distinguished when building APIs and monitors:

| Scenario | Typically appropriate OAuth error | Behavior |
| --- | --- | --- |
| Client authentication failed or omitted when required | `invalid_client` | AS rejects; if HTTP `Authorization` header was used, RFC 6749 requires HTTP 401 and appropriate `WWW-Authenticate` |
| Client authenticated but not allowed to use this grant | `unauthorized_client` | Reject grant; do not issue token |
| Code invalid, expired, already used, or mismatched client/redirect URI | `invalid_grant` | Reject code exchange |
| Requested scope invalid or exceeds policy | `invalid_scope` | Reject or handle per grant contract/policy |
| Request missing parameters, using conflicting credentials, or malformed | `invalid_request` | Reject and log reason with secrets redacted |
| AS overloaded or Token Store error | Appropriate HTTP infrastructure error, e.g., 503 | Do not issue token when unable to verify/persist state safely |

Example error response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
~~~

This is an example for Basic authentication; the specific HTTP status code and headers depend on the authentication method and applicable standard rules. Avoid returning information such as "client X exists but the secret is wrong" externally if it enables enumeration.

HTTP codes of the **token endpoint** differ from HTTP codes of the **Resource Server**: an RS typically uses 401 when a bearer token is missing/invalid and 403 when a token is valid but lacks permission. Do not treat an RS insufficient-scope error as evidence that the AS failed client authentication.

## 11. Security of client authentication credentials

### 11.1. Storing and operating credentials

- Generate client secrets using a **CSPRNG** with sufficient length/entropy; do not use guessable passwords.
- Distribute secrets or private keys only to authorized backend environments; prefer a secret manager, KMS, or HSM depending on architecture.
- Where possible, the AS stores an **appropriate hash/HMAC of the client secret** rather than the raw secret; when a shared secret is needed to verify HMAC/JWT, storage design must ensure the AS has a suitable verification method.
- Restrict read access to secrets and access to the token endpoint; isolate credentials by client, environment, and usage scope.
- Do not print secrets into logs, URLs, tracing, metric labels, alerts, tickets, or error messages.
- Establish a rotation procedure: support a controlled transition period, verify credential versions, revoke old versions, and monitor errors after changes.

**A client secret is the client's credential**, not an access token for the RS. Revoking or rotating a secret can stop the client from requesting new tokens, but **does not implicitly invalidate already-issued access tokens**. To block old tokens, the AS needs a revocation/grant-termination policy and token state updates.

### 11.2. Managing public keys and certificates

With `private_key_jwt`, the AS accepts only keys belonging to controlled client registrations; enforce algorithm policies, verify `kid` matches an allowed key, handle key rotation, and prevent assertion replay. Do not allow clients to arbitrarily point the AS to an untrusted key URL.

With mTLS, a clear trust anchor is needed, along with certificate and key verification, expiry/rotation management, and protection of forwarded headers when TLS terminates at a reverse proxy. Successful mTLS termination **does not** prove that every grant and scope is valid.

### 11.3. Limiting endpoint abuse

The token endpoint is a target for brute force and credential stuffing. The AS should implement rate limiting by client and risk signals, max request size limits, timeouts, failure monitoring, and compromised-credential response procedures. Rate limiting must avoid letting an attacker lock out all legitimate clients by repeatedly sending forged requests.

For JWT assertions, the AS must check validity timestamps, algorithms, and replay; for secret-based authentication, use constant-time comparison when handling secrets to reduce timing leaks where appropriate.

## 12. Client authentication and fault tolerance of opaque tokens

Opaque tokens create an additional link between **client authentication info at issuance** and **state looked up later**. When designing, both the issuance path and verification path must be managed.

| Failure | Consequence | Safe behavior |
| --- | --- | --- |
| Client secret leaked | Another party can impersonate the confidential client to request tokens | Revoke/rotate credential, inspect recently issued tokens and related grants |
| AS cannot authenticate client due to configuration database error | Unsure whether caller is valid | Do not speculatively issue tokens; return appropriate infrastructure error |
| Token Store fails to write token | Cannot maintain reliable reference state | Do not return an opaque token that the system cannot introspect |
| RS introspection fails, no valid cache | Cannot verify access token status | RS **fails closed**, does not accept token on its own |
| Client rotates secret while old access tokens remain | Tokens may still be `active: true` per AS state | Revoke/close grant separately if needed; distinguish rotation from revocation |
| Access token just revoked while RS caches `active: true` | RS may temporarily accept token | Finite cache TTL, not exceeding `exp` and revocation latency target |

Introspection can be cached to reduce load on the AS. Suppose an RS uses positive caching up to **30 seconds**, but the token only has **12 seconds** left until expiration with a **2-second** safety margin—the effective TTL must not exceed **10 seconds**. These are illustrative parameters, not mandatory OAuth values.

The AS and RS should agree on issuer, audience, valid scopes, introspection metadata, RS authentication mechanism, cache TTL, revocation policy, and timeout behavior. On the AS side, monitor rates of `invalid_client`, signature/mTLS errors, denied grants, token issuance counts, introspection throughput, latency, and Token Store synchronization errors.

A token request denied due to failed client authentication **should not** cause the RS to switch to accepting unverified tokens. Fail closed must apply to both the issuance path and the usage path.

## 13. Case study: Billing Worker and Orders Web

System components:

- `billing-worker`: confidential client running on backend, using `private_key_jwt` and `client_credentials` to call the Billing API.
- `orders-web`: public SPA using Authorization Code + PKCE to call the Orders API.
- AS `https://auth.example.com`: issues **opaque access tokens**, stores state, and provides introspection and revocation per policy.
- Billing API/Orders API: Resource Servers using separate audiences, scopes, and business permissions.

### Scenario 1: Billing Worker authenticates properly

1. `billing-worker` signs an assertion with its registered private key and sends it to the AS with `grant_type=client_credentials` and scope `billing.read`.
2. The AS verifies the assertion (signature, client, audience, timestamps, replay), checks grant/scope, and issues a 10-minute opaque access token.
3. Billing API introspects the token using its own RS credentials, receiving `active: true`, `client_id=billing-worker`, `aud=Billing API`, and `scope=billing.read`.
4. Billing API permits access to the authorized invoice-reading endpoint. Do not infer that the token represents an end user if the grant has no user.

### Scenario 2: A public SPA pretends to be Billing Worker

The client sends `client_id=billing-worker` without a valid client assertion. The AS detects the registered method is `private_key_jwt` and **rejects with `invalid_client`**. Even if the client enters the exact `client_id` and requests the right scope, the AS must not issue a token.

### Scenario 3: Orders Web uses PKCE

`orders-web` uses an authorization code with `code_verifier` and a registered redirect URI. The AS verifies code/PKCE and grant, issuing a token aimed at the Orders API. This client **is not allowed to use Billing Worker's `client_credentials`**, nor can it use a token with the Orders audience to call the Billing API.

### Scenario 4: Key rotation for Billing Worker

The operations team registers a new public key through a secure process, deploys the new private key to Billing Worker, allows a short transition period if appropriate, verifies new assertions, and revokes the old key. Previously issued opaque tokens must follow separate TTL/revocation policies; do not assume old tokens vanish merely because the `private_key_jwt` key changed.

### Minimum integration test suite

| Input / condition | Expected result |
| --- | --- |
| `billing-worker` has assertion signed correctly with registered key, valid grant and scope | AS issues token with `client_id`/audience/scope per policy |
| Assertion has wrong signature, wrong audience, is expired, or replayed | AS rejects client authentication |
| `billing-worker` requests `orders.write` outside policy | AS rejects or limits scope per appropriate contract |
| Public client claims `client_id=billing-worker` without proving private key | AS rejects `invalid_client` |
| Public client exchanges code with wrong `code_verifier` | AS rejects `invalid_grant` |
| Confidential client uses an unregistered grant | AS rejects `unauthorized_client` |
| Token issued for Billing API sent to Orders API | Orders API rejects due to audience mismatch |
| RS is not allowed to introspect token | AS does not disclose metadata and enforces endpoint protection policy |
| Valid token but missing required scope | RS rejects (typically HTTP 403) |
| AS or Token Store fails during authentication/issuance | No new token issued; appropriate infrastructure error returned |
| Client secret/key just rotated | Old credential rejected after transition period; old token policy handled separately |

## 14. Design checklist

Before taking an Authorization Server to production, verify:

1. **Client types:** Are public/confidential types classified by runtime environment and credential-holding capability?
2. **Registered methods:** Is the exact `token_endpoint_auth_method` enforced per client, avoiding accepting multiple conflicting auth methods?
3. **Grant protection:** Are authorization codes, PKCE, redirect URIs, refresh-token bindings, and allowed grants verified?
4. **Issuance limits:** Are scopes, resources/audiences, lifetimes, and permissions restricted per client/policy?
5. **Credentials:** Are there appropriate secret managers/HSMs/KMS, rotation procedures, and no credential logging?
6. **Anti-replay:** For JWT assertions, are signature, audience, timestamps, and `jti` or replay protection verified?
7. **mTLS/DPoP:** Is client identity authentication distinguished from binding access tokens to the sender?
8. **Introspection/revocation:** Does the AS authenticate/authorize callers and disclose only necessary metadata?
9. **Availability:** When the AS or Token Store fails, are fail closed, timeouts, HA, and monitoring signals sufficient?
10. **RS integration:** Does the RS independently check audience, scope, expiration, business permissions, and cache within revocation limits?

**Connecting principle:** *Client authentication* answers "who is requesting token issuance?", authorization policy answers "which permissions is the caller allowed to receive?", and *token introspection* lets the RS know whether an issued opaque token is still valid. These three layers must work together and cannot replace one another.

## Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client types, client authentication, token endpoint, and grants.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the Authorization Code grant.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): authenticating clients with JWT assertions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and binding tokens to certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): application-layer sender-constrained tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque token status and protecting the endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): client metadata registration.
- [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592): managing client registration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
