# JWT Authentication: Version and Module Support Boundaries

In the **NETWORK_PROXY_NGINX** module, Nginx frequently sits in front of APIs and applications to terminate HTTPS, route requests, and enforce access policies. When clients send a JSON Web Token (JWT), the proxy layer must determine whether the token is valid before forwarding requests to backends.

JWT validation capability depends on the edition, version, and modules present in the running Nginx binary. **NGINX Plus** provides a built-in JWT module with directives such as **auth_jwt** and **auth_jwt_key_file**. **NGINX Open Source does not include an auth_jwt directive by default**. On OSS, a common pattern is using **auth_request** to send a subrequest to an external authentication service; that service is responsible for verifying signatures, claims, issuer, audience, expiration, and permissions.

Three tasks must be distinguished:

1. **Authentication:** Was the token issued by a trusted issuer, is it still valid, and which principal does it represent?
2. **Authorization:** Does that principal have permission to call the specific endpoint or perform the action?
3. **Proxying:** Once permitted, which backend does Nginx forward the request to and which identity headers does it send?

JWT is a token format, not an encryption mechanism or an automatic authorization policy. A token with a valid signature can still be expired, have the wrong audience, the wrong issuer, or lack the required scope. Decoding the Base64URL payload does not prove the signature is valid either.

This lesson focuses on **JWT support boundaries between NGINX Plus and NGINX Open Source, module selection, delegating verification via auth_request, and required controls when introducing JWT at a reverse proxy**. It connects with virtual hosts, locations, upstreams, TLS/HTTPS, access controls, logging, and backend troubleshooting.

After this lesson, you can:

- Distinguish the NGINX Plus JWT module from default NGINX Open Source capabilities.
- Inspect the modules and directives actually present in the running binary.
- Explain JWT/JWS structure, signatures, claims, and the limitations of token decoding.
- Identify critical claims such as **iss**, **aud**, **exp**, **nbf**, **iat**, **sub**, **jti**, and **scope**.
- Understand the role of signing algorithms, key IDs, JWKS, and key rotation.
- Configure JWT authentication using **auth_jwt** when supported by NGINX Plus.
- Use **auth_request** to offload JWT verification to an auth service in NGINX OSS.
- Distinguish HTTP 401 and 403 while applying the fail-closed principle.
- Forward verified identity to the backend without leaking the bearer token.
- Protect tokens across TLS, cookies, caches, access logs, and monitoring.
- Build an HS256 lab with Nginx, an auth service, and a mock backend to test valid, expired, and insufficient-scope tokens.

## 1. What Is JWT and What Is It Not?

JWT (JSON Web Token) is a format for representing claims between parties. JWT is commonly used to convey authentication/authorization info after a user logs in or a service issues a token.

A compact JWS-format JWT typically has three dot-separated parts:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Illustrative example:

```text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6ImtleS0yMDI2LTAxIn0
.
eyJpc3MiOiJodHRwczovL2lkLmV4YW1wbGUudGVzdCIsImF1ZCI6Im9yZGVyLWFwaSIsInN1YiI6InVzZXItNDIiLCJleHAiOjE3OTY1NjAwMDB9
.
<signature>
```

The strings above illustrate format only; do not use them as real tokens.

### 1.1. Header

The header typically describes the signing algorithm and key ID:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "key-2026-01"
}
```

- **alg:** signing algorithm, such as RS256 or ES256.
- **typ:** token type, typically JWT.
- **kid:** key identifier enabling the verifier to choose the right key from the trusted key set.

Never trust an algorithm merely because the token declares it. The verifier must enforce an allowlist of accepted algorithms and pre-configured trusted keys.

### 1.2. Payload and Claims

The payload contains claims:

```json
{
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "sub": "user-42",
  "iat": 1796559000,
  "nbf": 1796559000,
  "exp": 1796560000,
  "jti": "token-unique-id",
  "scope": "orders:read orders:create"
}
```

Common standard claims:

| Claim | Meaning | What to Check |
|---|---|---|
| **iss** | Issuer that minted the token | Does it match a trusted issuer? |
| **aud** | Audience the token is intended for | Does it include the current API/service? |
| **sub** | Subject/principal | Is the identifier valid and consistent? |
| **exp** | Expiration timestamp | Is the token still valid? |
| **nbf** | Not valid before this timestamp | Has current time passed `nbf`? |
| **iat** | Issued-at timestamp | Is it within a reasonable window? |
| **jti** | Unique token ID | Is replay prevention or revocation needed? |
| **scope** | Granted permissions | Sufficient permissions for the route/action? |

Not every issuer uses the same claim names for roles/scopes. Standardize the contract across issuer, auth service, and API.

### 1.3. Signature Is Not Encryption

Standard JWS tokens only sign the content. Header and payload are Base64URL-encoded, meaning anyone holding the token can decode and read the claims. The signature lets the verifier detect tampering and verify the token was signed by the corresponding key.

JWTs can be encrypted using JWE, yet you must never assume every JWT is confidential. Never put passwords, private keys, payment data, or unnecessary secrets inside the payload.

### 1.4. Decoding Does Not Mean Verifying

A JWT decoding tool can display the payload even when:

- The signature is invalid.
- The token has expired.
- The issuer is untrusted.
- The audience belongs to a different API.
- The algorithm is rejected.
- The token lacks required scopes.
- The token was revoked under system policy.

Never use unverified claims for routing, recording user identity, or granting access.

## 2. JWT Support Boundaries: NGINX Plus vs. Open Source

Before writing configuration, identify the actual edition, binary, and modules. The Nginx product name alone is not enough to conclude JWT directives exist.

### 2.1. NGINX Plus

NGINX Plus provides an integrated JWT module, commonly using directives such as:

- **auth_jwt:** enables JWT authentication in supported contexts.
- **auth_jwt_key_file:** specifies the key/JWK file used for verification.
- Additional claim/key directives may exist depending on release and module documentation.

Minimal example:

```nginx
location /api/ {
    auth_jwt "Orders API";
    auth_jwt_key_file /etc/nginx/jwt/jwks.json;

    proxy_pass http://orders_backend;
}
```

This example assumes the running NGINX Plus release supports these directives and the key file matches the module's expected format. Production configurations must validate issuer, audience, timestamps, required claims, and endpoint permissions per the exact release documentation.

### 2.2. NGINX Open Source

NGINX Open Source does not include the **auth_jwt** directive by default. Adding it to an OSS binary without a matching module causes **nginx -t** to fail with an unknown directive error.

That does not prevent NGINX OSS from fronting JWT-authenticated APIs. It can use **auth_request** to forward subrequests to a dedicated authentication service:

```nginx
location /api/ {
    auth_request /_jwt_check;
    proxy_pass http://api_backend;
}

location = /_jwt_check {
    internal;
    proxy_pass http://jwt_auth/verify;
}
```

In this model, Nginx decides based on the HTTP status returned by the auth service. The auth service performs the actual JWT verification.

### 2.3. Comparing the Two Approaches

| Criterion | NGINX Plus JWT Module | NGINX OSS + auth_request |
|---|---|---|
| JWT verification | Built-in module | External authentication service |
| Primary directive | **auth_jwt** | **auth_request** |
| Keys/JWKS | Configured via Plus module | Auth service manages JWKS/keys |
| Issuer/audience/scope logic | Per module capabilities and release config | Implemented by auth service |
| Module dependency | Plus JWT module | Auth request module and auth service |
| Operations | Fewer separate auth components | Additional service, network hop, and health monitoring |
| Business customization | Bounded by module features | Flexible inside auth service |

### 2.4. Third-Party Modules

Third-party modules or scripting solutions exist for JWT/OIDC handling. They are not automatically present in every Nginx binary and introduce dependencies on version, ABI, crypto libraries, and separate maintenance lifecycles.

Before adopting one, verify:

- Publisher source and maintenance history.
- Compatibility with the Nginx binary/package.
- Security update cadence.
- JWKS/key rotation support.
- Issuer, audience, expiry, and algorithm validation.
- Error handling, timeouts, and fail-closed behavior.
- Testability with a security test suite.

Never install a module from an unverified source solely to gain JWT directives.

## 3. Checking the Running Version and Modules

### 3.1. Identifying the Binary

```bash
nginx -v
nginx -V 2>&1
```

**nginx -v** displays the version. **nginx -V** prints configure arguments and build info useful for identifying statically compiled modules.

### 3.2. Inspecting Effective Configuration

```bash
nginx -T
```

Look for **load_module** lines, auth configurations, and include files. **nginx -T** helps detect whether the service loads config from a different file than the one you are editing.

Output may contain internal hostnames, paths, credentials, or secrets. Share only within trusted scopes and redact sensitive data.

### 3.3. Checking the auth_request Module

Some OSS binaries must be built with:

```text
--with-http_auth_request_module
```

Some packages provide dynamic modules separately. If dynamic, verify the package and **load_module** directive in configuration.

### 3.4. Checking JWT Directives

With NGINX Plus, check release documentation and key/module configuration. With OSS, do not use **auth_jwt** unless a corresponding module is genuinely installed and its documentation confirms the syntax.

Final check:

```bash
nginx -t
```

If **unknown directive** is reported, stop deployment and inspect the modules/binary. Never reload a broken configuration.

### 3.5. The Service Might Run a Different Binary

On hosts with multiple packages or instances, the `nginx` command in `PATH` may differ from the binary run by the service manager. Check the process/service unit, executable path, and **-c**/**-p** flags before concluding a module is missing or present.

## 4. Authentication and Authorization

Verifying the JWT signature is only part of access control.

### 4.1. Authentication: Who Is Calling?

Authentication determines whether the token is valid and which principal it represents. Questions:

- Was the token signed with a trusted key?
- Is the issuer right?
- Is the audience right for this API?
- Has the token expired, or is it not yet valid?
- Is the subject valid?
- Has the token been revoked under system mechanisms?

### 4.2. Authorization: What Are They Allowed to Do?

Authorization determines whether the principal has sufficient permissions for the specific resource/action.

Example token:

```json
{
  "sub": "user-42",
  "scope": "orders:read"
}
```

It may allow GET on the orders list yet deny POST to create an order if the endpoint requires **orders:create**.

A valid token lacking the required scope must still be rejected at the authorization layer.

### 4.3. 401 and 403

| Status | Meaning | Cases |
|---|---|---|
| 401 Unauthorized | Not validly authenticated | Missing token, bad signature, expired, wrong issuer/audience |
| 403 Forbidden | Authenticated yet unauthorized | Valid token missing required scope/role, or policy denies |

Never use 401/403 interchangeably. Clients must distinguish when to log in/refresh tokens versus when the current principal lacks permission for the action.

### 4.4. Routes Require Different Scopes

| Route | Required Permission |
|---|---|
| **GET /api/orders** | **orders:read** |
| **POST /api/orders** | **orders:create** |
| **DELETE /api/orders/42** | **orders:delete** |
| **GET /api/admin/users** | **admin:users:read** |

The NGINX Plus JWT module can check claims according to release capabilities; with OSS `auth_request`, the auth service can receive URI/method and decide scopes. Do not merely check token validity across all locations and treat that as complete authorization.

## 5. Claims That Must Be Verified

### 5.1. Issuer (iss)

Issuer identifies who minted the token. Compare against a list of trusted issuers using exact values, and avoid accepting arbitrary issuers from payloads.

A validly signed token from a different issuer may still not be authorized for the current API.

### 5.2. Audience (aud)

Audience specifies which service/API the token was issued for. The orders API must validate the exact audience, such as **orders-api**.

Verifying only the signature without checking audience lets tokens minted for another service be misused against the current API.

Audience can be a string or an array under JWT claims. The auth service must handle both types according to the contract.

### 5.3. Expiration (exp)

**exp** is the expiration time as a NumericDate. A token ceases to be valid once current time reaches/exceeds expiration per JWT semantics.

Reject tokens missing `exp` if the system mandates expiration. Use short TTLs balanced against risk and refresh ergonomics.

### 5.4. Not Before (nbf)

**nbf** defines the time before which the token must not be accepted. If a request arrives too early, the verifier must reject it until the token becomes valid.

### 5.5. Issued At (iat)

**iat** records issuance time. It can detect tokens with anomalous timestamps or enforce token-age policies. `iat` does not replace `exp`.

### 5.6. Subject (sub)

**sub** is the principal. Ensure values are stable and unambiguous across issuers/tenants. In multi-tenant systems, subject alone may be insufficient to identify the caller; a verified tenant claim is also needed.

### 5.7. JWT ID (jti)

**jti** is the token ID. It supports denylists/revocation or replay prevention when paired with stateful storage. Having `jti` alone does not automatically create revocation.

### 5.8. Scopes and Roles

Scopes typically represent string-encoded permissions, while roles represent permission groups. Define combination rules:

- Are scopes space-delimited lists?
- Are roles hierarchical?
- Does a route require one scope or multiple scopes?
- Are permissions tenant-scoped or system-wide?
- Does the backend need additional object-level permission checks?

Never turn a generic role like **user** into access to every resource.

## 6. Signing Algorithms and Key Management

### 6.1. Algorithm Allowlists

Verifiers must accept only an explicitly configured set of algorithms. Never trust **alg** merely because the token declares it.

Reject **alg: none** in standard APIs. Prevent algorithm confusion, such as misusing the same key incompatibly between HMAC and RSA/ECDSA algorithms.

### 6.2. HMAC and Asymmetric Signatures

| Group | Example | Characteristics |
|---|---|---|
| HMAC | HS256 | Same secret signs and verifies |
| RSA | RS256 | Private key signs, public key verifies |
| ECDSA | ES256 | Private key signs, public key verifies |
| EdDSA | EdDSA | Support depends on verifier/module/library |

HMAC is simple, yet every verifier holding the secret can mint new tokens. With multiple verifying services, asymmetric signatures ensure only the issuer holds the private key while proxies/auth services hold only public keys.

The actual algorithm must be supported by both issuer and verifier. Never switch algorithms on one side without coordinating keys and the token contract.

### 6.3. JWKS and kid

JWKS is a JSON Web Key Set holding public keys. **kid** in the JWT header helps the verifier select the matching key.

Never fetch keys from a URL supplied by the token itself. JWKS URLs must be statically configured as trusted, served over HTTPS, and protected by access/network controls.

### 6.4. Key Rotation

A safe rotation workflow typically involves:

1. Generate a new key and publish the new public key in JWKS.
2. Ensure verifiers have fetched the new key.
3. Have the issuer begin signing new tokens with the new key and new `kid`.
4. Retain the old public key long enough to verify existing valid tokens.
5. Wait out the token TTL/lifetime plus clock skew window.
6. Remove the old key once certain no valid tokens still depend on it.

Removing the old key too early causes widespread rejection of valid tokens. Keeping old keys indefinitely increases exposure if a key leaks.

### 6.5. Secret Storage

Never store private keys, HMAC secrets, or key files in web roots, public repositories, shared container images, or access logs. Use a secret manager, minimal file permissions, rotation, and access auditing.

## 7. NGINX Plus: Built-in JWT Configuration

When the running NGINX Plus release includes the JWT module, JWT validation can be enabled directly in a location.

### 7.1. Minimal Example

```nginx
upstream orders_backend {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate /etc/nginx/tls/api/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

    location /api/orders/ {
        auth_jwt "Orders API";
        auth_jwt_key_file /etc/nginx/jwt/orders-jwks.json;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_pass http://orders_backend;
    }
}
```

This is an illustrative skeleton for NGINX Plus. Key file formatting, token extraction, and additional claim/key directives must follow the documentation of the exact release in use.

### 7.2. Do Not Check Signature Alone

After verifying the signature, ensure policy also validates:

- Correct issuer.
- Correct API audience.
- Expiration and not-before.
- Required claims.
- Scope/role appropriate for location/method.
- Tenant/object-level authorization if required by business logic.

Directive capabilities and claim expressions depend on release/module. If the module lacks a required policy check, pair it with an auth service or backend authorization rather than assuming signature validation suffices.

### 7.3. Scoping Authorization by Location

Separate public and private routes:

```nginx
location /health {
    access_log off;
    return 200 "ok\n";
}

location /api/private/ {
    auth_jwt "Private API";
    auth_jwt_key_file /etc/nginx/jwt/private-jwks.json;
    proxy_pass http://private_backend;
}
```

Do not place `auth_jwt` at the `server` context if public routes must be excluded without fully understanding inheritance and scoping. Inspect the effective configuration to ensure sensitive endpoints do not accidentally sit outside protected locations.

### 7.4. Claim Extraction and Policy

Some releases provide directives to map claims into variables for extra conditions. Consult exact release docs for syntax, handling array claims, and value comparisons. Avoid parsing payloads with regex or merely Base64URL-decoding and trusting the output.

### 7.5. Error Handling

Design consistent responses for invalid/expired tokens and insufficient permissions. If customizing responses, preserve 401/403 semantics and any required client challenge headers.

## 8. NGINX Open Source: Delegating Verification via auth_request

**auth_request** is Nginx's subrequest mechanism. Nginx sends an internal request to an auth service before handling the main request.

The auth service returns:

- 2xx: allow the request to proceed.
- 401: not validly authenticated.
- 403: authenticated yet insufficient permissions.
- Other statuses: auth subrequest failed; Nginx treats this as an authorization error.

### 8.1. Processing Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Auth service
    participant B as API backend
    C->>N: Request + Authorization Bearer JWT
    N->>A: Internal auth subrequest
    A->>A: Verify signature and claims
    alt Token invalid or expired
        A-->>N: 401
        N-->>C: 401 Unauthorized
    else Token valid but scope insufficient
        A-->>N: 403
        N-->>C: 403 Forbidden
    else Token valid and authorized
        A-->>N: 204 + verified identity headers
        N->>B: Proxy request + trusted identity
        B-->>N: API response
        N-->>C: API response
    end
```

Nginx does not decode/verify the JWT itself in this model. The auth service serves as the trust boundary performing verification.

### 8.2. Configuring the Auth Subrequest

```nginx
upstream jwt_auth {
    server 127.0.0.1:9001;
}

upstream api_backend {
    server 127.0.0.1:9002;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    location = /_jwt_check {
        internal;

        proxy_pass http://jwt_auth/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
    }

    location /api/private/ {
        auth_request /_jwt_check;
        proxy_pass http://api_backend;
    }
}
```

`internal` prevents clients from calling the auth subrequest location directly. The main request body does not need to go to the auth service, so body forwarding is disabled and `Content-Length` is cleared.

### 8.3. Forwarding Verified Identity

The auth service can return internal headers:

```http
HTTP/1.1 204 No Content
X-Auth-User: user-42
X-Auth-Scope: orders:read
```

Nginx extracts those headers from the subrequest via **auth_request_set**:

```nginx
location /api/private/ {
    auth_request /_jwt_check;

    auth_request_set $auth_user $upstream_http_x_auth_user;
    auth_request_set $auth_scope $upstream_http_x_auth_scope;

    proxy_set_header X-Authenticated-User $auth_user;
    proxy_set_header X-Authenticated-Scope $auth_scope;
    proxy_set_header Authorization "";

    proxy_pass http://api_backend;
}
```

Nginx overwrites client-supplied identity headers with values returned by the auth service. The `Authorization` header is stripped before proxying to the backend if the backend does not need the raw token.

### 8.4. The Backend Must Trust Only the Proxy

Backends should trust **X-Authenticated-User** and **X-Authenticated-Scope** only when requests arrive from the trusted Nginx/gateway. Block direct client access to the backend or enforce appropriate network policies/firewalls.

If clients can call the backend directly and inject their own identity headers, `auth_request` at Nginx no longer protects the backend.

### 8.5. Fail Closed

If the auth service times out, fails DNS, or returns 5xx, Nginx must not treat the request as authenticated. Only a 2xx response from the auth service counts as allow.

Monitor auth service health, latency, connection pools, and timeouts. Avoid fallback-allow configurations when the auth service is unavailable.

## 9. HTTP 401, 403, and WWW-Authenticate

### 9.1. 401 for Invalid Tokens

Cases:

- No bearer token sent.
- Malformed header.
- Tampered JWT or signature mismatch.
- Expired token.
- Wrong issuer/audience.
- Token not yet valid (`nbf`).
- Unrecognized key ID.

The response may contain:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
```

Never expose the received token or detailed internal failure reasons in public responses.

### 9.2. 403 for Insufficient Permissions

A token may be valid yet lack the required scope:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"insufficient_scope"}
```

Never return sensitive claims or internal policy details.

### 9.3. Auth Service Returns Unexpected Status

In **auth_request**, 2xx allows, while 401/403 deny with corresponding semantics. Other statuses are treated as auth subrequest errors. This ensures the system fails closed when the auth service malfunctions.

Never convert 5xx into 200 via `error_page` merely to maintain availability.

## 10. Transmitting JWTs Safely from Clients

### 10.1. Authorization Bearer

Common pattern:

```http
Authorization: Bearer eyJ...
```

A bearer token is a credential: anyone possessing the token can use it for its validity period and granted scopes. Protect it with HTTPS, reasonable TTLs, minimal scopes, and secure client storage.

### 10.2. Never Put Tokens in Query Strings

Avoid:

```text
https://api.example.test/orders?access_token=eyJ...
```

Query strings appear in access logs, browser history, analytics, referrers, and monitoring. Use the `Authorization` header or a securely designed cookie mechanism.

### 10.3. Cookie-Based JWT

If the browser stores a JWT in a cookie:

- Set `Secure` so it transmits only over HTTPS.
- Set `HttpOnly` so JavaScript cannot read the cookie.
- Choose an appropriate `SameSite` attribute.
- Implement CSRF protection for state-changing requests.
- Scope `Path`/`Domain`.
- Maintain logout/rotation policies.

`HttpOnly` reduces the risk of JavaScript reading the token, yet does not prevent CSRF on its own. Browsers send cookies automatically on matching requests, so CSRF must be evaluated.

### 10.4. Never Log Bearer Tokens

Never put `Authorization`, session cookies, or full JWTs in access/error logs. Never print tokens in exceptions, tracing spans, metrics labels, or tickets.

Log request ID, route, status, auth decision, sanitized issuer/key ID if needed, and non-secret reason codes.

### 10.5. Do Not Forward Tokens When the Backend Does Not Need Them

The auth service can verify the token and return normalized identity. Nginx should strip `Authorization` before forwarding to the backend if the backend needs only the verified principal/scopes.

If the backend needs the original token for delegated authorization, explicitly design trust boundaries, audiences, and token forwarding. Never forward tokens to every upstream by default.

## 11. JWT, Caching, and Multi-Layer Proxies

### 11.1. Never Shared-Cache Personalized Responses

Responses dependent on principal, scope, or tenant must not share cache entries across users. Disable shared caching or bypass both cache lookup and storage for requests carrying `Authorization`/cookies per policy.

### 11.2. Caching Auth Decisions Carries Risk

If authentication/authorization results are cached too long, revoked tokens or changed permissions may still be allowed by the cache. If auth decisions are cached, keep TTL short and bind keys to appropriate token/key/policy versions.

### 11.3. CDNs and Reverse Proxies

If a CDN sits in front of Nginx, prevent the CDN from caching private responses. Verify `Authorization`, `Cache-Control`, `Vary`, and cache keys at every tier. A correct policy at Nginx does not guarantee the upstream CDN behaves correctly.

### 11.4. JWKS Caching and Key Rotation

The auth service may cache JWKS to reduce calls to the issuer. Yet it needs refresh intervals, handling for unknown `kid`s, overlapping key rotation, and timeouts. Never accept arbitrary keys simply because the JWKS endpoint failed.

When an unknown `kid` appears, perform a single policy-bounded JWKS refresh and reject if the key is still missing. Prevent attackers from triggering continuous JWKS fetches with random `kid` values.

## 12. Token Revocation, Replay, and TTL

JWTs are typically designed so verifiers can validate them locally without querying the issuer on every request. The trade-off is that an issued token remains valid until `exp` unless supplementary revocation mechanisms exist.

### 12.1. Short-Lived Access Tokens

Short access token TTLs limit the window in which a leaked token can be abused. Refresh tokens should be managed by the identity system and never included in every API request.

### 12.2. Denylists and jti

Revoked `jti` values can be stored in a denylist until `exp`. This requires stateful lookup, synchronization, and cleanup.

### 12.3. Introspection

For opaque tokens or immediate revocation requirements, the auth service can call an introspection endpoint or session store. This differs from local JWT verification; it adds a dependency and latency yet enables faster policy updates.

### 12.4. Replay

Stolen bearer tokens can be replayed. Mitigate risk with TLS, short TTLs, restricted audiences, minimal scopes, client/device protection, and sender-constrained tokens where supported.

### 12.5. Clock Skew

Issuer, auth service, and Nginx nodes must synchronize clocks. A small leeway can handle minor drift, yet overly large leeway extends token acceptance windows unintentionally.

## 13. CORS, OPTIONS, and Rate Limiting

### 13.1. CORS Preflight

Browsers may send `OPTIONS` preflight requests before requests carrying an `Authorization` header. If every `OPTIONS` requires a JWT, browsers cannot dispatch actual requests because preflights generally do not carry bearer tokens like main requests.

Design CORS explicitly:

- Allowlist specific origins.
- Allowlist required methods and request headers.
- Return appropriate preflight responses.
- Never allow arbitrary origins with credentials.
- Still authenticate the actual request.
- Never treat CORS as an authentication mechanism.

### 13.2. Rate Limiting

The auth service can become a hotspot if every API request spawns a subrequest. Apply appropriate rate limiting, connection limits, timeouts, and monitoring. Avoid thresholds so low that legitimate users get locked out or so high that auth endpoints suffer abuse.

### 13.3. Header Sizes

JWTs can grow large due to numerous claims. Oversized tokens can exceed header buffer limits and trigger 400/431 or request parsing errors depending on config/protocol. Keep claims minimal, avoid embedding large profile/permission lists, and measure real sizes.

### 13.4. Do Not Use CORS to Hide Auth Endpoints

**internal** protects subrequest locations from direct access via HTTP clients. CORS does not replace `internal` locations, firewalls, or authentication.

## 14. Logging and Troubleshooting JWT

Useful logs should record whether a request was allowed/denied and whether the auth service succeeded, without logging tokens.

```nginx
http {
    log_format auth_trace
        'time="$time_iso8601" '
        'request_id="$request_id" '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/auth-access.log auth_trace;
}
```

### 14.1. Common Symptoms

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| `unknown directive auth_jwt` | OSS binary lacks JWT module or module not loaded | Edition, package, module, `nginx -V`/`-T` |
| `unknown directive auth_request` | Auth request module missing/unloaded | Build options/dynamic module package |
| All requests return 401 | Auth service missing `Authorization` or wrong issuer/key | Subrequest headers, auth service logs |
| Valid token yet wrong audience | Token minted for a different service | `aud` and API identifier |
| Newly rotated token rejected | JWKS lacks new key or `kid` mismatch | Key rotation, JWKS refresh |
| Expired token still accepted | Verifier ignores `exp` or clock drift | Auth policy and NTP |
| Valid signature yet 403 | Missing scope/role or route policy | Scope claim, method, endpoint |
| Nginx returns 500 on auth service error | Subrequest status outside 2xx/401/403 | Auth service health, timeouts, DNS |
| Backend receives `Authorization` unexpectedly | Header not stripped before `proxy_pass` | `proxy_set_header Authorization` |
| Backend receives spoofed user | Client identity header not overwritten or backend accessed directly | `auth_request_set`, network policy |
| Token exposed in logs | Logging `Authorization`/cookie/query token | Log format and monitoring pipeline |
| CORS preflight gets 401 | `OPTIONS` requires auth | CORS policy and location |
| Large request gets 400/431 | JWT/header too long | Token claims, header buffers |

### 14.2. Isolating Errors by Layer

1. **Nginx binary/modules:** Is the directive supported?
2. **HTTP transport:** Did the client send `Authorization` over HTTPS?
3. **Auth subrequest:** Did Nginx forward the header to the auth service?
4. **JWT cryptography:** Do algorithm, signature, and key match?
5. **JWT claims:** Are issuer, audience, expiry, not-before, and subject valid?
6. **Authorization:** Is scope/role sufficient for the route/method?
7. **Proxy boundary:** Are identity headers overwritten and is the token stripped before the backend?
8. **Backend:** Does the application trust only the proxy and enforce object-level authorization?

### 14.3. Inspecting Effective Configuration

```bash
nginx -T
nginx -t
```

Confirm protected locations, `internal` auth subrequest, `Authorization` forwarded to the right auth service, and backend receiving only verified identity headers.

## 15. Lab: NGINX Open Source + auth_request + HS256 JWT

This lab uses Nginx OSS with `auth_request`, a Python auth service, and a mock backend. The auth service mints test tokens and verifies HS256, issuer, audience, `exp`, `nbf`, and scope.

**Goal:**

- Requests without a token receive 401.
- Valid tokens with scope `reports:read` receive 200.
- Expired tokens receive 401.
- Valid tokens lacking the scope receive 403.
- Nginx forwards only verified identity to the backend.
- The backend never receives the original bearer token.
- Clients cannot call the internal auth location directly.

**Requirements:** Linux lab with Nginx built with `auth_request`, Python 3, and curl. Use loopback: Nginx 18080, auth service 19001, API backend 19002. All files live in `/tmp/nginx-jwt-lab`. The secret in this example is strictly for the lab; never use this issuer code or secret in production.

### 15.1. Create Directory

```bash
mkdir -p /tmp/nginx-jwt-lab/logs
```

### 15.2. Create Auth Service and Mock Backend

Save `/tmp/nginx-jwt-lab/services.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from datetime import timezone
import base64
import hashlib
import hmac
import json
import time
import threading

SECRET = b"lab-only-secret-change-before-use"
ISSUER = "https://issuer.lab.test"
AUDIENCE = "reports-api"
REQUIRED_SCOPE = "reports:read"

def b64url_encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def b64url_decode(value):
    padding = "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode(value + padding)

def issue_token(scope, ttl):
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT", "kid": "lab-key-1"}
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "alice",
        "scope": scope,
        "iat": now,
        "nbf": now - 2,
        "exp": now + ttl
    }
    encoded_header = b64url_encode(
        json.dumps(header, separators=(",", ":")).encode()
    )
    encoded_claims = b64url_encode(
        json.dumps(claims, separators=(",", ":")).encode()
    )
    signing_input = (encoded_header + "." + encoded_claims).encode("ascii")
    signature = hmac.new(SECRET, signing_input, hashlib.sha256).digest()
    return encoded_header + "." + encoded_claims + "." + b64url_encode(signature)

def validate_token(token):
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None, "malformed"

        header = json.loads(b64url_decode(parts[0]))
        claims = json.loads(b64url_decode(parts[1]))

        if header.get("alg") != "HS256":
            return None, "algorithm"
        if header.get("kid") != "lab-key-1":
            return None, "key"

        signing_input = (parts[0] + "." + parts[1]).encode("ascii")
        expected = hmac.new(SECRET, signing_input, hashlib.sha256).digest()
        supplied = b64url_decode(parts[2])

        if not hmac.compare_digest(expected, supplied):
            return None, "signature"

        if claims.get("iss") != ISSUER:
            return None, "issuer"

        aud = claims.get("aud")
        if not (aud == AUDIENCE or
                isinstance(aud, list) and AUDIENCE in aud):
            return None, "audience"

        now = time.time()
        exp = claims.get("exp")
        if not isinstance(exp, (int, float)) or now >= exp:
            return None, "expired"

        nbf = claims.get("nbf")
        if nbf is not None:
            if not isinstance(nbf, (int, float)) or now < nbf - 2:
                return None, "not-yet-valid"

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            return None, "subject"

        return claims, None
    except Exception:
        return None, "malformed"

class AuthHandler(BaseHTTPRequestHandler):
    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)

        if parsed.path == "/issue":
            # Only for issuing test tokens on loopback.
            query = parse_qs(parsed.query)
            scope = query.get("scope", ["reports:read"])[0]
            try:
                ttl = int(query.get("ttl", ["120"])[0])
            except ValueError:
                self.send_json(400, {"error": "invalid_ttl"})
                return

            token = issue_token(scope, ttl)
            self.send_json(200, {"access_token": token, "token_type": "Bearer"})
            return

        if parsed.path != "/check":
            self.send_error(404)
            return

        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            self.deny(401, "missing_token")
            return

        token = authorization[len("Bearer "):].strip()
        claims, error = validate_token(token)
        if error:
            self.deny(401, "invalid_token")
            return

        scopes = set(str(claims.get("scope", "")).split())
        if REQUIRED_SCOPE not in scopes:
            self.deny(403, "insufficient_scope")
            return

        self.send_response(204)
        self.send_header("X-Auth-User", claims["sub"])
        self.send_header("X-Auth-Scope", " ".join(sorted(scopes)))
        self.end_headers()

    def deny(self, status, error):
        self.send_response(status)
        if status == 401:
            self.send_header(
                "WWW-Authenticate",
                'Bearer realm="reports-api", error="invalid_token"'
            )
        self.send_header("Content-Type", "application/json")
        body = json.dumps({"error": error}).encode("utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Never write Authorization or tokens to logs.
        print("auth-service:", self.command, urlsplit(self.path).path,
              flush=True)

class ApiHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        user = self.headers.get("X-Authenticated-User", "")
        scope = self.headers.get("X-Authenticated-Scope", "")
        has_authorization = "yes" if self.headers.get("Authorization") else "no"

        body = (
            "REPORTS API BACKEND\n"
            f"path={self.path}\n"
            f"authenticated_user={user}\n"
            f"authenticated_scope={scope}\n"
            f"authorization_header_forwarded={has_authorization}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("api-backend:", self.command, self.path, flush=True)

def serve(server):
    server.serve_forever()

auth_server = ThreadingHTTPServer(("127.0.0.1", 19001), AuthHandler)
api_server = ThreadingHTTPServer(("127.0.0.1", 19002), ApiHandler)

threading.Thread(target=serve, args=(auth_server,), daemon=True).start()
print("Auth service: 127.0.0.1:19001", flush=True)
print("API backend: 127.0.0.1:19002", flush=True)
api_server.serve_forever()
```

This auth service is purely a learning fixture: it uses a single fixed HMAC secret, one issuer/audience, and one scope. It does not implement JWKS, asymmetric keys, key rotation, denylists, refresh tokens, full JWT/JWS rules, or production hardening. Never use it as a real identity provider or auth service.

### 15.3. Run Both Services

Open a dedicated terminal:

```bash
python3 /tmp/nginx-jwt-lab/services.py
```

Both listeners bind only to loopback. Keep the terminal open to observe logs; the auth service does not print tokens or `Authorization` headers.

### 15.4. Nginx Configuration

Save `/tmp/nginx-jwt-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-jwt-lab/nginx.pid;
error_log /tmp/nginx-jwt-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    upstream jwt_auth {
        server 127.0.0.1:19001;
    }

    upstream reports_backend {
        server 127.0.0.1:19002;
    }

    log_format jwt_lab
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /tmp/nginx-jwt-lab/logs/access.log jwt_lab;

    server {
        listen 127.0.0.1:18080;
        server_name jwt-lab.local;

        location = /_jwt_check {
            internal;

            proxy_pass http://jwt_auth/check;
            proxy_pass_request_body off;
            proxy_set_header Content-Length "";

            proxy_set_header Authorization $http_authorization;
            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
        }

        location /api/reports/ {
            auth_request /_jwt_check;

            auth_request_set $auth_user $upstream_http_x_auth_user;
            auth_request_set $auth_scope $upstream_http_x_auth_scope;

            proxy_set_header Host $host;
            proxy_set_header X-Authenticated-User $auth_user;
            proxy_set_header X-Authenticated-Scope $auth_scope;
            proxy_set_header Authorization "";

            proxy_pass http://reports_backend;
        }
    }
}
```

The auth subrequest receives the `Authorization` header for verification. The API backend receives only the identity headers Nginx extracts from the auth service's response. Clients cannot spoof identity with same-named headers because Nginx resets those headers.

### 15.5. Check Module and Configuration

```bash
nginx -V 2>&1
nginx -t \
  -c /tmp/nginx-jwt-lab/nginx.conf \
  -p /tmp/nginx-jwt-lab/
```

If `auth_request` is a dynamic module, add `load_module` with the actual package path at the top of the file. Do not add `auth_jwt` to this OSS lab configuration.

If Nginx reports `unknown directive auth_request`, the binary/package lacks the module. Install the right package or use a binary built with `--with-http_auth_request_module`, then rerun `nginx -t`.

### 15.6. Start Lab Nginx

```bash
nginx \
  -c /tmp/nginx-jwt-lab/nginx.conf \
  -p /tmp/nginx-jwt-lab/
```

Use the exact `-c` and `-p` flags for start/reload/stop. Do not touch production Nginx.

### 15.7. Request Without Token: 401

```bash
curl -i http://127.0.0.1:18080/api/reports/summary
```

Expected result:

- HTTP 401 Unauthorized.
- Includes `WWW-Authenticate` Bearer.
- API backend receives no request.
- Auth service logs a single `/check` call.

### 15.8. Generate a Token with Valid Scope

In the client terminal:

```bash
TOKEN=$(curl -fsS \
  'http://127.0.0.1:19001/issue?scope=reports%3Aread&ttl=120' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

This lab-only token has subject `alice`, audience `reports-api`, and scope `reports:read`.

### 15.9. Valid Request: 200

```bash
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:18080/api/reports/summary
```

Expected result:

- HTTP 200.
- Backend body shows `authenticated_user=alice`.
- Scope shows `reports:read`.
- `authorization_header_forwarded=no`.
- Backend receives the request only after the auth service returns 204.

### 15.10. Token Lacking Scope: 403

```bash
LIMITED_TOKEN=$(curl -fsS \
  'http://127.0.0.1:19001/issue?scope=profile%3Aread&ttl=120' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -i \
  -H "Authorization: Bearer $LIMITED_TOKEN" \
  http://127.0.0.1:18080/api/reports/summary
```

The token has a valid signature, correct issuer/audience, and is unexpired, yet lacks `reports:read`. Expected result is 403; API backend is not called.

### 15.11. Expired Token: 401

```bash
EXPIRED_TOKEN=$(curl -fsS \
  'http://127.0.0.1:19001/issue?scope=reports%3Aread&ttl=-60' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -i \
  -H "Authorization: Bearer $EXPIRED_TOKEN" \
  http://127.0.0.1:18080/api/reports/summary
```

The token is expired, so the auth service returns 401. No request reaches the API backend.

### 15.12. Client Spoofing Identity Header

```bash
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Authenticated-User: mallory" \
  http://127.0.0.1:18080/api/reports/summary
```

The backend must still receive `authenticated_user=alice`. Nginx overwrites the client-sent header with the verified identity from the auth service.

### 15.13. Cannot Call Internal Auth Location Directly

```bash
curl -i http://127.0.0.1:18080/_jwt_check
```

Expected result is 404 or the corresponding Nginx rejection because the location is marked `internal`. Clients must not be able to use this endpoint as a public API.

### 15.14. Inspect Logs

```bash
tail -n 30 /tmp/nginx-jwt-lab/logs/access.log
```

Correlate status and upstream status. No tokens are logged. The service terminal shows the auth service received `/check` and the backend received only permitted requests.

### 15.15. Stop Lab

Stop the exact Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-jwt-lab/nginx.conf \
  -p /tmp/nginx-jwt-lab/
```

Stop the Python service in the lab terminal. Confirm both stopped before cleaning up the directory. Never run default stop commands against production Nginx.

## 16. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `unknown directive auth_jwt` | OSS binary lacks JWT module or module unloaded | Edition, package, module, `nginx -V`/`-T` |
| `unknown directive auth_request` | Auth request module missing/unloaded | Build option/dynamic module package |
| All requests return 401 | Auth service missing `Authorization` or wrong issuer/key | Subrequest headers, auth service logs |
| Valid token yet wrong audience | Token minted for another service | `aud` and API identifier |
| Newly rotated token rejected | JWKS missing new key or `kid` mismatch | Key rotation, JWKS refresh |
| Expired token still accepted | Verifier skips `exp` or clock drift | Auth policy and NTP |
| Valid signature yet 403 | Missing scope/role or route policy | Scope claim, method, endpoint |
| Nginx returns 500 on auth service error | Subrequest status outside 2xx/401/403 | Auth service health, timeouts, DNS |
| Backend receives `Authorization` unexpectedly | Header not stripped prior to `proxy_pass` | `proxy_set_header Authorization` |
| Backend receives spoofed user | Client identity header not overwritten or direct backend access | `auth_request_set`, network policy |
| Token leaked in logs | Logging `Authorization`/cookie/query token | Log format and monitoring pipeline |
| CORS preflight gets 401 | `OPTIONS` blocked by auth | CORS policy and location |
| Large request gets 400/431 | Oversized JWT/header | Token claims, header buffers |

### 16.1. Isolating Errors by Layer

1. **Nginx binary/modules:** Is the directive supported?
2. **HTTP transport:** Did the client send `Authorization` over HTTPS?
3. **Auth subrequest:** Did Nginx forward the header to the auth service?
4. **JWT cryptography:** Do algorithm, signature, and key match?
5. **JWT claims:** Are issuer, audience, expiry, not-before, and subject valid?
6. **Authorization:** Are scope/role sufficient for the route/method?
7. **Proxy boundary:** Are identity headers overwritten and is the token stripped from the backend?
8. **Backend:** Does the app trust only the proxy and enforce object-level authorization?

### 16.2. Inspecting Effective Configuration

```bash
nginx -T
nginx -t
```

Confirm protected locations, `internal` auth subrequest, `Authorization` forwarded to the proper auth service, and backend receiving only verified identity headers.

## 17. Practice Exercises with Answers

### Exercise 1. Does NGINX OSS Have auth_jwt?

Can `auth_jwt` be added to every NGINX OSS binary?

**Answer:** No. The built-in JWT module is an NGINX Plus feature; OSS typically uses `auth_request` to an auth service or a verified third-party module.

### Exercise 2. Decoding Tokens

A JWT payload decodes into valid JSON. What does that prove?

**Answer:** Only that the string decodes into data. It does not prove the signature, issuer, audience, or expiration is valid.

### Exercise 3. Valid Signature, Wrong Audience

A token is properly signed yet `aud` targets the billing API, while the request hits the orders API. Should it be allowed?

**Answer:** No. Audience must match the service/API performing verification.

### Exercise 4. 401 or 403?

Client sends no token. Which status applies?

**Answer:** 401 Unauthorized because valid authentication credentials are missing.

### Exercise 5. Valid Token Missing Scope

A token is valid yet lacks `reports:read`. Which status applies?

**Answer:** 403 Forbidden because the principal is authenticated yet lacks sufficient permissions.

### Exercise 6. auth_request Status

The auth service returns 204. What does Nginx do?

**Answer:** Allows the main request to continue. 2xx is an allow outcome.

### Exercise 7. Auth Service Returns 500

Should requests be allowed through to preserve availability?

**Answer:** No, per fail-closed principles. Statuses outside 2xx/401/403 indicate an auth subrequest error and must not be treated as successful authentication.

### Exercise 8. Original Token to Backend

The auth service already verified the token. The backend only needs the user ID. What should be forwarded?

**Answer:** Forward identity headers overwritten by Nginx from the auth service response, and strip `Authorization` if the backend does not need the token.

### Exercise 9. Identity Header Spoofing

Client sends `X-Authenticated-User: admin`. What must Nginx do?

**Answer:** Overwrite with the value returned by the auth service; the backend must trust headers only from the trusted proxy and deny direct client access.

### Exercise 10. Is a JWT Payload Secret?

Does a standard JWS JWT encrypt its payload?

**Answer:** No. The payload is merely Base64URL-encoded and readable. Signatures protect integrity/authenticity, not confidentiality.

### Exercise 11. Key Rotation

Why retain the old public key for a period after the issuer switches to a new key?

**Answer:** So verifiers can still validate older, unexpired tokens. Removing keys too early rejects valid tokens.

### Exercise 12. kid

Can keys be fetched from an arbitrary URL placed inside the token header?

**Answer:** No. `kid` is only a selector within a trusted key set. JWKS endpoints must be configured as trusted, never taken from the token.

### Exercise 13. exp and Clock Skew

What errors can clock drift across nodes cause?

**Answer:** Tokens can be falsely treated as not yet valid or expired prematurely. Synchronize NTP and apply small policy-defined leeway.

### Exercise 14. JWT Revocation

Does clearing a browser session immediately invalidate all issued access tokens?

**Answer:** Not necessarily. Stateless JWTs can remain valid until `exp` unless a denylist/introspection or other revocation mechanism exists.

### Exercise 15. Cookie JWT

Does `HttpOnly` prevent CSRF?

**Answer:** No. `HttpOnly` blocks JavaScript from reading cookies; `SameSite` and proper CSRF protection are needed because browsers send cookies automatically.

### Exercise 16. Caching JWT Responses

Should `/api/profile` responses be shared-cached by URI when tokens are valid?

**Answer:** Not by default. Responses depend on user/permissions; disable or bypass shared caching and use `Cache-Control: private/no-store`.

### Exercise 17. CORS

Can CORS replace JWT authentication?

**Answer:** No. CORS is a browser cross-origin policy; it does not verify identity or protect APIs from other clients.

### Exercise 18. Auth Service Timeout

The auth service stops responding. Should Nginx fail-open or fail-closed?

**Answer:** Fail-closed. Unauthenticated requests must not be forwarded to the backend.

## 18. JWT Deployment Checklist

### Edition, Version, and Modules

- [ ] Identified the exact running Nginx binary and edition.
- [ ] Checked versions via `nginx -v` and `nginx -V`.
- [ ] Checked module loading via `nginx -T`.
- [ ] Used `auth_jwt` only when the NGINX Plus JWT module or compatible module is genuinely present.
- [ ] If using OSS `auth_request`, verified the auth request module is built/loaded.
- [ ] Verified syntax against the running release/module.

### JWT Verification

- [ ] Accept only algorithms on an allowlist.
- [ ] Reject unsigned tokens and algorithm confusion.
- [ ] Verify signatures using trusted keys.
- [ ] `kid` selects keys only from trusted JWKS.
- [ ] Validate issuer and audience strictly.
- [ ] Validate `exp` and `nbf`; synchronize clocks.
- [ ] Validate schema of subject and required claims.
- [ ] Maintain key rotation overlap and old-key retirement plan.
- [ ] Establish an appropriate revocation/TTL strategy.

### Authorization and Proxy Boundary

- [ ] Enforce scopes/roles per route and method.
- [ ] Distinguish 401 from 403.
- [ ] Auth service allows only with 2xx and fails closed on errors.
- [ ] Mark the auth subrequest location `internal`.
- [ ] Omit request body from auth service calls if unnecessary.
- [ ] Extract identity headers from auth service and overwrite client headers.
- [ ] Backends accept requests only from trusted proxies.
- [ ] Strip `Authorization` from backend requests when unneeded.
- [ ] Backends still enforce object-level authorization where needed.

### Token Transport and Data

- [ ] Clients transmit bearer tokens over HTTPS.
- [ ] Never put tokens in query strings.
- [ ] Cookie JWTs set `Secure`, `HttpOnly`, `SameSite`, and CSRF policies.
- [ ] Tokens never appear in access/error logs, tracing, or metrics.
- [ ] Personalized responses do not use shared caches.
- [ ] CDN and proxy layers respect `private`/`no-store`.
- [ ] Claims contain no unnecessary secret data.

### Testing and Operations

- [ ] Tested missing, malformed, bad-signature, expired, and not-yet-valid tokens.
- [ ] Tested wrong issuer and wrong audience.
- [ ] Tested valid tokens lacking required scopes.
- [ ] Tested key rotation and unknown `kid`.
- [ ] Tested auth service timeouts/5xx and confirmed fail-closed behavior.
- [ ] Tested client spoofing of identity headers.
- [ ] Verified bearer tokens are not unintentionally forwarded.
- [ ] Handled CORS preflight explicitly.
- [ ] Equipped auth service with health monitoring, timeouts, and rate limits.
- [ ] Executed `nginx -t` and verified actual responses.

## 19. Summary

JWT validation capability in Nginx depends on edition, version, and modules. NGINX Plus offers a built-in JWT module with directives like `auth_jwt` and `auth_jwt_key_file`. NGINX Open Source lacks a default `auth_jwt` directive; the standard pattern is using `auth_request` to delegate verification to a trusted auth service.

A secure access decision requires verifying signatures with permitted algorithms/keys, issuer, audience, expiration, not-before, and required claims. Beyond authentication comes authorization by scope/role, route, method, and specific data. Valid tokens lacking permission must be denied with 403; missing/invalid/expired tokens typically receive 401.

In the `auth_request` pattern, only 2xx responses from the auth service allow requests to continue. Nginx should forward verified identity to the backend, overwrite potentially spoofed client headers, and strip original bearer tokens when backends do not need them. Backends must trust only the protected proxy/gateway.

JWT does not inherently encrypt payloads, solve token revocation by itself, or replace TLS, CSRF, cache policies, or object-level authorization. Verify actual modules, test failure cases, and monitor the auth service as a critical component on the request path.

## References

- [NGINX — ngx_http_auth_jwt_module](https://nginx.org/en/docs/http/ngx_http_auth_jwt_module.html)
- [NGINX — ngx_http_auth_request_module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
- [NGINX Plus — JWT Authentication](https://docs.nginx.com/nginx/admin-guide/security-controls/configuring-jwt-authentication/)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
