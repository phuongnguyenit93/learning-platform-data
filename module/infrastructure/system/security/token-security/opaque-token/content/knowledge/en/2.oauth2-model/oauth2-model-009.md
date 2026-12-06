# Client Credentials

In the **OAuth 2.0 Model** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains the **Client Credentials Grant**: a service authenticates itself with the Authorization Server to receive an access token and call APIs with the service's own permissions. The lesson places this grant in an **opaque access token** architecture, where the Resource Server verifies token validity via **introspection**, then enforces scope, audience, expiration, and resource access policies.

After this lesson, you will be able to determine when to use client credentials, describe the full token issuance and verification flow, distinguish application identity from user identity, and design secret storage, caching, revocation, and error handling when deploying service-to-service communication.

## 1. What problem does client credentials solve?

Suppose a system has:

- **Inventory Worker**: a background process aggregating inventory figures hourly.
- **Reports API**: a service returning report data.
- **Authorization Server (AS)**: a system issuing access tokens and managing permissions of OAuth clients.

Inventory Worker needs to call `GET /v1/reports/inventory`, yet **no user is logged in at runtime**. Giving the Worker an employee's access token would tie access rights to a user session, make lifecycle control difficult, and fail to accurately reflect the principal performing the task.

With the **OAuth 2.0 Client Credentials Grant**, Inventory Worker registers an OAuth client identity with the AS, proves its own identity via a client authentication mechanism, and requests an access token. The AS decides the permission scope granted to this client. The Worker uses the access token to call the Reports API.

Per **RFC 6749, Section 4.4**, this grant is suitable when the client accesses resources under its own control or accesses another owner's resources pursuant to an authorization agreement previously arranged with the AS. **There is no user login or consent-clicking step in the token issuance flow.**

### Distinguishing four concepts

| Concept | In the example | Responsibility |
| --- | --- | --- |
| OAuth Client | Inventory Worker, `inventory-worker` | Authenticates with AS, requests tokens, calls API |
| Authorization Server | `auth.example.test` | Authenticates client, evaluates policies, issues/verifies tokens |
| Resource Server | Reports API, `reports.example.test` | Protects data, verifies tokens, checks permissions |
| Resource Owner | Entity controlling resources or access policy | Permissions are pre-arranged; does not interactively participate in client credentials requests |

In this architecture, a client can be both an internal service and an **OAuth client**. The word "client" refers to a **protocol role**, not necessarily a browser or mobile app.

## 2. Usage conditions and limitations

The Client Credentials Grant is strictly for **confidential clients** capable of keeping authentication credentials secure via a method supported by the AS. Common options include client secrets, mTLS certificates, or client authentication using signed JWTs.

**Should be used** when:

1. A batch job or worker calls an API to process system tasks.
2. A backend service needs to access another service's API using permissions assigned to the application.
3. An operational task does not need to carry an end-user's identity.

**Should not be used** when:

1. The application needs to access data **on behalf of a logged-in user**. That typically requires the Authorization Code Grant with PKCE or an appropriate authorization/delegation model.
2. Public applications such as JavaScript running in a browser or mobile apps cannot keep a client secret confidential. Never embed a client secret in frontend code or installation packages.
3. User permissions need to be propagated across multiple services. Use appropriate token delegation/exchange when supported by policy; never simulate a user with client credentials.

Client credentials **do not mean** "knowing the secret grants permission to do everything." The AS must still explicitly configure which grants the client may use, which scopes it may request, which resources it may access, and under what conditions.

## 3. Preparation: client registration and policy before running

Before requesting a token, the AS typically must have a client registration like this:

| Configuration | Example | Meaning |
| --- | --- | --- |
| `client_id` | `inventory-worker` | Application/service identifier |
| Client authentication | `client_secret_basic` | How the client proves identity to the token endpoint |
| Allowed grant types | `client_credentials` | Only allow approved grants |
| Allowed scopes | `reports:read` | Maximum permissions client may request |
| Allowed resources/audiences | `https://reports.example.test/` | Target API where tokens may be used |
| Token lifetime | 900 seconds | Access token lifetime per policy |

The client secret is **provisioned and stored via a secret management mechanism**; it is not a hardcoded value written by developers in source code. Registration steps, config field names, and admin UIs depend on the AS product.

Each workload or environment should have a separate identity, e.g., `inventory-worker-prod` and `inventory-worker-staging`. Do not share client credentials across multiple services if doing so prevents identifying, restricting, and revoking each service individually.

## 4. Full Client Credentials flow with opaque tokens

```mermaid
sequenceDiagram
    autonumber
    participant W as Inventory Worker (OAuth Client)
    participant AS as Authorization Server
    participant ST as Kho trạng thái token
    participant RS as Reports API (Resource Server)

    W->>AS: POST /token, grant_type=client_credentials + client authentication
    AS->>AS: Xác thực client, kiểm tra grant/scope/resource cho phép
    AS->>ST: Lưu trạng thái opaque access token
    AS-->>W: access_token, token_type=Bearer, expires_in, scope
    W->>RS: GET /v1/reports/inventory + Bearer token
    RS->>AS: POST /introspect + xác thực của RS
    AS->>ST: Kiểm tra trạng thái, expiry, revoked, chính sách
    AS-->>RS: active=true, client_id, scope, aud, exp
    RS->>RS: Kiểm tra audience, scope, quyền nghiệp vụ
    RS-->>W: 200 OK + báo cáo (hoặc lỗi phù hợp)
```

Here there are two **distinct** interactions:

- **Client → AS:** the client proves *application identity* to request a token.
- **Client → RS:** the client presents the *access token* to request access to resources. The RS may call the AS to find out whether the token is still valid.

Depending on the solution, the token can be an opaque string carrying no readable claims or another type of access token. **Client Credentials is a grant type, while opaque/JWT is an access token representation and verification format.** These two concepts are independent: client credentials do not mandate opaque tokens, yet opaque tokens fit architectures requiring centralized state checks.

### Step 1 — Client requests an access token

Standard requests use `POST` to the token endpoint with `Content-Type: application/x-www-form-urlencoded`. With `client_secret_basic` authentication, the client sends credentials in an HTTP Basic header over TLS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-thong-tin-xac-thuc-client>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

In the example:

- `grant_type=client_credentials` asks the AS to apply the corresponding grant.
- `scope=reports:read` proposes a registered set of permissions; the AS does not have to grant every requested scope.
- `resource=https://reports.example.test/` is a **Resource Indicator** per RFC 8707. This parameter is used only when supported by the AS; its purpose is to specify the target Resource Server so the AS issues a token with the appropriate audience.
- The `Authorization` header represents the **OAuth client's** credential for calling the AS. In practice, client id/secret are encoded per OAuth 2.0 HTTP Basic rules. Never put real secrets in examples, logs, or URLs.

With mTLS-based or `private_key_jwt` client authentication, request details and credential bindings differ; **never switch on your own to another authentication method when the AS has not configured it for the client**.

### Step 2 — AS authenticates and makes the authorization decision

Before issuing an access token, the AS must verify at least:

1. The client authenticates successfully and has not been disabled.
2. The client is permitted to use `client_credentials`.
3. Requested scopes fall within registered limits and are permitted by current policy.
4. Target resource/audience is permitted; tokens cannot arbitrarily be issued for other APIs.
5. Lifetime limits and client security conditions are met.

Successful client authentication **is only a necessary condition**. If the client requests `reports:write` when only approved for `reports:read`, the AS must apply a policy to reject or narrow the issued scope; never automatically grant permissions exceeding configuration.

### Step 3 — AS issues an opaque access token

A successful response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-value-random-7d2a...",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

`access_token` is a string whose content the client **does not need and must not infer**. `expires_in: 900` communicates a 900-second (15-minute) lifetime. The AS may apply a shorter lifetime than requested.

In the client credentials flow, RFC 6749 states that **a refresh token should not normally be issued**. When the access token expires, the confidential client can re-authenticate and execute the same grant to request a new access token. This avoids carrying extra long-lived refresh tokens for machine-to-machine tasks.

### Step 4 — Client calls the Resource Server

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer opaque-value-random-7d2a...
Accept: application/json
```

For bearer tokens, anyone who obtains the token can attempt to use it within what the token allows. Therefore, HTTPS must be used, logs and transport channels protected, and copying tokens into query strings, exception traces, issue trackers, or screenshots avoided. If reducing stolen-token risk is needed, consider **sender-constrained tokens** (e.g., mTLS-bound access tokens or DPoP if both AS and RS support them); in that case, how the RS verifies the sender binding is also part of the policy.

## 5. Resource Server introspects the opaque access token

The Reports API must not guess `scope` or `client_id` by trying to "decode" the opaque string itself. Instead, it calls the AS's **introspection endpoint** per RFC 7662, using the **Resource Server's own** identity and credentials, independent of the credentials Inventory Worker used to request the token.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-credential-danh-rieng-cho-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-value-random-7d2a...&token_type_hint=access_token
```

`token_type_hint` is only a hint to help the AS look up more efficiently, **not proof** that the token actually belongs to the access token type. The introspection endpoint must be protected with TLS and caller authentication/authorization; the AS only discloses permitted metadata to that RS.

If the token is valid and the AS allows the RS to receive information, the response may be:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "token_type": "Bearer",
  "scope": "reports:read",
  "aud": ["https://reports.example.test/"],
  "iat": 1893455100,
  "exp": 1893456000
}
```

This is an **illustrative** response, not a list of mandatory fields. In RFC 7662, `active` is the crucial component; other fields such as `scope`, `client_id`, `aud`, `iat`, and `exp` are metadata the AS may provide depending on policy. `iat` and `exp` are Unix time in seconds. The illustrative timestamp pair above is 900 seconds apart.

If the token does not exist, has expired, has been revoked, or is inactive per policy:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**`200 OK` at the introspection endpoint only indicates the introspection request was processed successfully; it does not mean the token is valid.** Conversely, timeouts, `5xx`, or `401` due to failed RS authentication when calling the AS are **verification errors** and must not be turned into `active: true`.

### Does client credentials have a `sub`?

With the Client Credentials Grant, **there is no logged-in user**. Therefore, one must not assume `sub` in introspection is a user ID. An AS may omit the `sub` field or model a workload/service principal identity according to its own profile. The RS should rely on `client_id` alongside trusted metadata to identify the client, while adhering to the identity contract published by the AS.

In particular, **do not use `client_id` to simulate the context "logged in as user X"**. If API policy requires acting on behalf of a user, an appropriate user authorization flow and explicit user identity checks are needed.

## 6. RS must verify scope, audience, and resources itself

An `active: true` result is only the starting point. The Reports API must also make an **authorization** decision based on verified data.

| Condition | Example | If not met |
| --- | --- | --- |
| Token active | `active === true` | Reject |
| Audience matches API | `aud` contains `https://reports.example.test/` | Reject |
| Scope matches operation | `scope` contains `reports:read` | Reject |
| Client allowed to access specific resource | `inventory-worker` is permitted to view this tenant's reports | Reject |
| Expiration/current policy | Token unexpired, not invalidated | Reject |

**Audience** limits the target API, **scope** limits actions, and **business policy** limits specific data. They are distinct conditions.

Example: a token has `aud=["https://reports.example.test/"]` and `scope="reports:read"`:

- Can be used for `GET /v1/reports/inventory` if the client is allowed to view the relevant reports.
- Cannot be used for `DELETE /v1/reports/inventory` if the API requires `reports:delete`.
- Cannot be used for the Payments API, even though the token remains `active`.
- Does not grant permission to read reports of every tenant if policy only lets the client read data for configured tenants.

### Pseudocode example at Resource Server

```text
function authorizeReportRequest(bearerToken, reportId):
    result = introspectWithTrustedAuthorizationServer(bearerToken)

    if result.networkError or result.protocolError:
        return HTTP_503  # Chưa thể xác minh; không tự cho qua

    if result.active != true:
        return HTTP_401

    if "https://reports.example.test/" not in result.aud:
        return HTTP_403

    if "reports:read" not in splitScopes(result.scope):
        return HTTP_403

    if not policy.allowsClient(result.client_id, "read", reportId):
        return HTTP_403

    return loadReport(reportId)
```

The snippet above describes **verification logic**, not production code. When implementing, safely parse responses, apply the agreed introspection contract, authenticate the AS, and handle audience/expiry when metadata is missing. Do not default missing fields to granted permissions; avoid comparing scope strings via substring search (e.g., `reports:read` must not be inferred from `reports:readonly`).

## 7. Two credential types and separate lifecycles

A common operational mistake is calling everything a "token" and sharing the same storage and policies. In practice, there are at least two credential layers:

| Attribute | Client credential | Opaque access token |
| --- | --- | --- |
| Where used? | OAuth client → AS token endpoint | OAuth client → RS |
| Used for what? | Authenticating client identity | Proving API access permissions issued by the AS |
| Lifetime | Can be relatively long, must have a rotation mechanism | Usually short, e.g., 15 minutes |
| How provisioned/replaced? | Provision/rotate via identity and key management workflows | Re-request via `grant_type=client_credentials` |
| When exposed | Attacker can request **many** new access tokens if unblocked | Attacker can use unexpired token within granted permissions |
| Revocation | Disable credential/client or rotate keys, affecting subsequent token requests | Invalidate token/grant per AS policy, affecting subsequent introspection |

**Disabling a client secret does not necessarily invalidate all already-issued access tokens immediately.** You must check the AS mechanism: when a client is disabled, does the AS mark all related access tokens as inactive or only block issuing new tokens? Incident response designs should define both steps and verify via integration tests.

Because this grant normally does not need a refresh token, the client requests a new access token on its own when needed; **no user re-authorization is required on each call**.

## 8. Access token caching at Client and introspection caching at RS

These two caches serve different purposes and must be managed independently.

### 8.1 Client caching received access tokens

Inventory Worker should not request a new access token for every API request while the current token remains valid. A common strategy:

1. Store the token in process memory or secret memory, protecting it from logs and core dumps if possible.
2. Use `expires_in` to compute expiration using a local monotonic clock; add a safety margin before expiration (e.g., 30 seconds, depending on policy).
3. Reuse the token while valid; when nearing expiration, only one concurrent task performs the renewal request (*single-flight*), while other tasks wait for that result.
4. When returned `401 invalid_token`, mark the cached token unsuitable and request a new token if policy permits; avoid unbounded re-request loops.

Example: a token lives 900 seconds, and the application proactively replaces the token 30 seconds before expiration. The intended client-side usage window is roughly **870 seconds**, though this figure is strictly a client-side policy and does not alter actual expiration on the AS.

### 8.2 RS caching introspection results

Introspection can add an extra network call per API request. The RS can cache `active: true` briefly to reduce AS load, under these conditions:

- Cache keys must bind to the token and verification context (AS/issuer, audience/RS, policy version if relevant); do not use raw bearer tokens as visible cache keys.
- TTL must not exceed the token's remaining lifetime known via `exp`; if `exp` is not provided, apply a strict TTL per contract with the AS, never assuming the token lives forever.
- Set TTL caps according to risk and revocation requirements; clarify who is responsible for purging/invalidating caches after a revocation event.
- Do not treat an **AS timeout or 5xx error** as a fresh `active: true` response.
- Consider briefly caching `active: false` results to reduce load during bursts of invalid tokens, avoiding sync errors that block new tokens for too long.

Suppose the RS caches an active result for 20 seconds. If the AS revokes the token right after the RS caches it, subsequent requests **may** still be accepted within that window. To shorten revocation propagation time, one can lower TTL, use push invalidation, or re-introspect for sensitive endpoints. Every mechanism must consider network latency and actual state synchronization.

## 9. Revocation and handling policy changes

With AS-managed opaque tokens, revoking an access token before expiration can be done by updating state records, invalidating grants, or updating related policies. RFC 7009 describes a token revocation endpoint, yet **the AS must support and permit the corresponding token/subject type**; do not assume all products support revocation identically.

Common scenarios:

- **Finishing a batch job:** the token can expire naturally; if immediate termination is needed, use appropriate revocation capabilities and clear caches.
- **Removing `reports:read` from a client:** decide whether the AS marks already-issued tokens inactive or applies the new policy during introspection; the RS must not continue using cached data beyond defined bounds.
- **Client secret leaked:** lock/rotate the secret, disable the client if needed, revoke unexpired tokens, and audit issuance history.
- **Changing audience or switching APIs:** issue a new token with the new audience. Never attempt to use a Reports API token to call the Payments API.

Centralized control helps the AS update state rapidly, yet how "immediate" the effect observed at the RS is depends on caching and sync latency.

## 10. Error handling, load limiting, and fault tolerance

### 10.1 Token issuance denials at the AS

| Scenario | Common response | Client behavior |
| --- | --- | --- |
| Wrong credential/client disabled | `invalid_client`, typically HTTP `401` per auth method | Do not retry blindly; check secrets/certificates and configuration |
| Client not permitted to use grant | `unauthorized_client` | Fix client registration policy; do not switch to another grant |
| Invalid scope requested | `invalid_scope` | Fix requested permissions or AS configuration |
| Malformed request | `invalid_request` | Fix request and content type |
| AS overloaded or temporarily down | `429`/`5xx` when implemented as such | Retry with backoff, jitter, retry cap, and timeouts |

The OAuth token endpoint returns errors per the protocol in RFC 6749 Section 5.2. Do not log credentials or access tokens when handling errors.

### 10.2 Authentication or verification errors at the RS

| Scenario | Typical handling |
| --- | --- |
| Missing/invalid access token, introspection `active: false` | `401 Unauthorized`, optionally with `WWW-Authenticate: Bearer` |
| Valid token but insufficient scope | `403 Forbidden`; may use `insufficient_scope` per RFC 6750 |
| Audience mismatch or resource policy denial | Reject, typically `403` per API contract |
| RS cannot reach introspection, no valid cache | Do not grant access on its own; may return `503 Service Unavailable` |
| RS receives `401` from introspection endpoint due to wrong RS credentials | Alert on config/auth error between RS and AS; do not treat client token as valid |

**Fail closed** is the safe default: when the RS cannot verify the token and has no valid unexpired cache per policy, the RS does not serve the protected resource. If an exception is designed to use expired caches during outages, it must be explicitly approved with time limits, scope, and risk bounds; it is not a default OAuth property.

To limit bottlenecks and cascading failures, apply timeouts, connection pooling, rate limiting, exponential backoff with jitter, circuit breakers, and monitoring. Avoid thousands of workers requesting tokens simultaneously right as a shared cache expires: use *single-flight*, stagger renewal times, and cap retries.

### 10.3 Operational observability

Monitor without exposing secrets:

- Token issuance success/failure rates by `client_id` and error code.
- Token endpoint and introspection endpoint latency by percentiles.
- Cache hit/miss rates, client-side token renewal count (i.e. requesting a **new access token**, not the OAuth refresh-token grant).
- `active: false` rate, network/5xx error rate, scope/audience rejection counts.
- Delay from AS revocation until the RS stops accepting the token (especially with caches and replicas).

Never export bearer tokens or client secrets as metric/tracing labels or log contents. When event correlation is needed, use separate audit identifiers or secure one-way fingerprints.

## 11. Minimal security model for service-to-service

```text
Confidential client (Inventory Worker)
  |-- danh tính riêng + secret / mTLS / private_key_jwt
  |-- xin access token ngắn hạn, scope tối thiểu, audience cụ thể
  |-- bảo vệ token trong cache phía client
  v
Authorization Server
  |-- xác thực client + grant/scope/resource policy
  |-- cấp opaque token ngẫu nhiên, quản lý trạng thái/thu hồi
  |-- introspection được xác thực và phân quyền
  v
Resource Server (Reports API)
  |-- xác minh token qua introspection
  |-- kiểm tra active + audience + scope + tài nguyên cụ thể
  |-- cache ngắn, timeout và fail-closed
  v
Báo cáo được phép trả về
```

High-value design measures:

1. **Separate workload identities:** one OAuth client per service/environment; assign least privilege needed.
2. **Protect long-lived credentials:** secret manager, narrow read permissions, rotation, auditing; prefer key/certificate authentication mechanisms when suitable.
3. **Minimize access token privileges:** specific audience, narrow scope, short lifetime; do not broaden permissions just because the client is on an internal network.
4. **Trust only verified metadata:** RS must not parse opaque tokens itself or trust claims self-asserted in client requests.
5. **Bound risk while caching:** explicit TTL, revocation sync/invalidation, monitoring latency and stale states.
6. **Protect transport and APIs:** HTTPS, restrict introspection access, prevent token leaks, check tenant/resource permissions.

### Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Client credentials is a user account login." | This is a grant issuing permissions to a **client/workload**, not automatically representing an end-user. |
| "With a client secret, you can call the RS directly." | The secret is for authenticating with the AS; the RS needs an access token and its own policies. |
| "Client credentials always creates a JWT." | Grant and token format are two independent decisions; the AS can issue opaque tokens. |
| "An opaque token is a string that can be decoded to get scopes." | The RS receives metadata from introspection or an AS-agreed verification mechanism. |
| "`active: true` is enough to open every endpoint." | Audience, scope, and client permissions on the specific object are also required. |
| "Rotating the client secret immediately kills all old tokens." | Depends on AS policy and the state of already-issued access tokens. |
| "Introspection caching does not affect revocation." | Caches can accept stale status during their TTL. |
| "If AS has a network error, just treat tokens as valid." | Verification failure does not prove a token is active; default to fail closed. |

## 12. Practical scenario: Inventory Worker calls Reports API

**Business requirement:** Only Inventory Worker in production is allowed to read inventory reports in tenant `tenant-A`. Target API is `https://reports.example.test/`; scope is `reports:read`; no interactive user.

**Authorization configuration:**

```yaml
client_id: inventory-worker-prod
grant_types:
  - client_credentials
allowed_scopes:
  - reports:read
allowed_audiences:
  - https://reports.example.test/
token_ttl_seconds: 900
# Cấu hình minh họa, không phải schema chuẩn của một sản phẩm AS.
```

**Verification timeline:**

1. Worker authenticates with AS and requests a token for Reports API, scope `reports:read`.
2. AS issues an opaque token with a 15-minute lifetime; stores appropriate state.
3. Worker calls `GET /v1/reports/inventory?tenant=tenant-A` with the bearer token.
4. RS introspects, receives `active: true`, `client_id=inventory-worker-prod`, matching scope and audience.
5. RS checks internal policy: whether this client is permitted to read `tenant-A` data. If yes, returns report.
6. If client changes to `tenant=tenant-B`, **the token may still be active** yet the RS rejects it because the client lacks permission to read tenant B.
7. When an administrator revokes the token, subsequent introspection returns `active: false`; if the RS still holds a cached active response, requests may continue being allowed until cache expiration or invalidation.
8. When the AS is unavailable, the RS only uses valid unexpired cache per policy or returns a temporary error; never bypass authentication on its own.

**Self-check question:** If data needs to be returned according to the identity of a user viewing a page, should Inventory Worker's client credentials token continue to be used? **No**, because this token only proves workload permissions. An appropriate user authorization flow and corresponding authorization policy must be designed.

## 13. Quick comparison with Authorization Code Grant

| Criterion | Client Credentials | Authorization Code with PKCE |
| --- | --- | --- |
| Entity needing authorization | Workload/application, per configured permissions | Client accessing resources per user delegation |
| Interactive user in token issuance flow? | No | Usually includes login and possibly consent depending on context |
| Action at authorization endpoint | Not required | Yes: execute authorization request and receive authorization code |
| How to request access token | Client authenticates at token endpoint with `grant_type=client_credentials` | Exchange authorization code at token endpoint, using PKCE verifier |
| When suitable | Backend cron, machine-to-machine, service accounts | Web/mobile apps on behalf of users |
| Token format | Can be opaque or another format | Can also be opaque or another format |

Both grants can share one AS and one RS. The core difference is **the source of granted permissions and principal context**, not the access token format. In an opaque token architecture, the RS still needs introspection and permission checks regardless of which grant the access token came from.

## 14. Remember

The Client Credentials Grant is a **machine-to-machine** mechanism: the client authenticates itself with the Authorization Server, requests an access token within configured permissions, and uses the token to call the Resource Server. When the access token is **opaque**, the RS does not infer claims from the token string and must verify validity through the AS or valid cached introspection results.

Secure implementation requires properly managing both **client credentials** and **access tokens**, while binding **scope, audience, expiration, and resource permissions**, supporting **revocation**, choosing reasonable cache TTLs, and **never granting access when the token cannot be verified**.

### Reference standards

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), especially Section 4.4 (Client Credentials Grant), Sections 5.1–5.2 (token endpoint).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` response and metadata for Resource Servers.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to transmit and protect bearer tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and resource identifiers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): another example of sender-constrained tokens.
