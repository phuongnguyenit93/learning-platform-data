# Choosing Appropriate Lifetimes

> **Chapter:** Expiration  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Know how to **choose the lifetime (lifetime/TTL) of an opaque access token** according to risk level, Client type, OAuth grant, scope, audience, token protection capability, revocation requirements, and system capacity. Design policies that can be explained, measured, tested, and tuned without confusing **access token lifetime** with **refresh token, session, storage record TTL**, or **introspection cache TTL**.

## 1. The real question: how long should a token live?

In OAuth 2.0, the Authorization Server (AS) issues access tokens for an OAuth Client to call permitted Resource Servers (RSs). With **opaque access tokens**, the token string usually does not self-describe scope, audience, or lifetime; the AS manages these attributes in a state store and the RS verifies them via **token introspection**.

Suppose a system has three types of operations:

- **Viewing the order list:** reading data per user permissions.
- **Creating a payment order:** has financial impact and requires stricter controls.
- **Syncing reports between two services:** a background task running frequently that needs availability.

Should we issue 24-hour access tokens for all three cases? **Not merely for implementation simplicity.** Yet must every token be set to 30 seconds? **Also no.**

**Choosing an appropriate lifetime is a balancing problem between:**

1. **Damage** if the token is stolen and used.
2. **How long an attacker can still use the token**.
3. **Speed of detecting and revoking** compromised tokens.
4. **Dependency on AS, introspection, caches, and networks**.
5. **The Client's ability to obtain new tokens** validly and safely.
6. **Operational cost and user experience** when tokens expire.

No single TTL number fits every system. A good approach is establishing **security goals and operational limits**, testing configurations in suitable environments, measuring, and choosing a justified lifetime.

### 1.1. An intuitive diagram

~~~mermaid
flowchart TD
    A["Xác định API, Client, grant và quyền"] --> B["Đánh giá thiệt hại khi token bị lộ"]
    B --> C["Đánh giá cơ chế bảo vệ và tốc độ thu hồi"]
    C --> D["Chọn TTL ứng viên"]
    D --> E["Đo tải token endpoint và tác động Client"]
    E --> F{"Đạt mục tiêu bảo mật và SLO?"}
    F -->|"Chưa"| G["Điều chỉnh TTL hoặc bổ sung kiểm soát"]
    G --> D
    F -->|"Đạt"| H["Ban hành policy, triển khai và giám sát"]
~~~

**Principle:** setting TTL is **part of the authorization model**, not an arbitrary constant in source code.

## 2. Master the terminology before choosing a TTL

| Term | Definition | Who manages it? | Example |
|---|---|---|---|
| **Access token lifetime** | Duration a token is intended to be used from issuance before expiring | AS | 900 seconds |
| **issued_at** | Timestamp when token was issued | AS | 09:00:00 UTC |
| **expires_at** | Absolute timestamp token expires in the state store | AS | 09:15:00 UTC |
| **expires_in** | Lifetime in seconds advertised to Client at token endpoint | AS publishes, Client uses | 900 |
| **exp** | Unix epoch seconds timestamp in introspection response when provided by AS | AS publishes, RS checks | 1893489300 |
| **Refresh token lifetime** | Separate lifespan of credential used to obtain new access tokens | AS | Per grant/Client policy |
| **User session lifetime** | Duration of user's login session | AS/app | Does not necessarily equal access token TTL |
| **Authorization grant lifetime** | Duration the authorization or grant remains usable | AS | Depends on grant and policy |
| **Token record TTL** | Retention duration of token record in Redis/SQL/NoSQL | Token store | expires_at plus retention if needed |
| **Introspection cache TTL** | Duration RS reuses verified introspection results | RS | 5 or 20 seconds per policy |
| **Revocation propagation delay** | Lag from invalidating token until verifiers stop accepting it | AS/RS/infra | Depends on cache and consistency |

**Do not equate** one **ACCESS_TOKEN_TTL_SECONDS** value with every TTL in this table.

### 2.1. Example of three timelines

~~~text
AS cấp access token lúc:        2030-01-01 09:00:00 UTC
Token lifetime:                900 giây
expires_at:                    2030-01-01 09:15:00 UTC
Token endpoint response:       expires_in = 900
Introspection response:        exp = 1893489300  (nếu AS công bố)

RS introspection cache TTL:    tối đa 20 giây theo policy
Kho lưu giữ token record:      có thể đến 09:20:00 để cleanup
~~~

At **09:15:00**, the access token has expired under strict time checks. That the record remains in the database until **09:20:00** does not extend the access token. Configuring a 20-second cache also **does not permit keeping active=true past exp**.

### 2.2. TTL does not replace active status

An access token with 12 minutes left before expiry can still be unusable if:

- The token has been **revoked**.
- The grant or Client has been disabled per policy.
- The token was issued for a **different audience**.
- The token lacks the required **scope**.
- The token has a **sender constraint** yet the caller failed to prove the matching key/certificate.
- The subject lacks permission on the requested record or tenant.

**TTL only bounds time; it does not by itself grant permissions.**

## 3. Does OAuth 2.0 require access tokens to live 5, 15, or 60 minutes?

**No.** OAuth 2.0 does not mandate a fixed lifetime for all access tokens.

Per [RFC 6749, section 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1), a token endpoint response may contain:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "r4P9xQ2mT6vC8nK5wY1s",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

Where:

- **expires_in** is the advertised lifetime in **seconds**, counted from when the response was generated.
- The AS can issue shorter or longer access tokens depending on policy, grant, Client, and resource.
- Clients cannot self-declare a larger TTL to keep tokens permitted longer.
- **expires_in does not guarantee the token will stay active for the full duration**: the AS can revoke early.

Examples of **300 seconds (5 minutes)** or **900 seconds (15 minutes)** in this document are **illustrative design assumptions**, not mandatory standard lifetimes.

### 3.1. How does introspection publish expiration?

Per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), an introspection response may be:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

**active** is a mandatory field. **exp** is an optional field using **Unix epoch seconds** when present. If the AS omits exp, the RS must have its own verification and caching contract; never assume the token does not expire.

### 3.2. Opaque format does not make TTL wholly different from JWT

The security goal is identical: **never accept tokens past their issued lifetime**.

Differences:

| Property | Opaque reference access token | JWT access token |
|---|---|---|
| Where is expiration metadata held? | AS state and optionally via introspection | `exp` claim in signed JWT per profile |
| How does RS check expiration? | AS introspection and/or verified `exp` | Verify JWT, signature, and `exp`, plus other checks |
| Can AS invalidate token early? | Yes, via AS state; RS observes via introspection/cache | Needs revocation/state-lookup mechanism to block before `exp` |
| Does TTL have a fixed number per format? | No | No |
| If Bearer token is leaked, is replay a risk? | Yes | Yes |

**Opaque + introspection has advantages in centralized state control**, though it does not guarantee immediate revocation visibility while the RS caches metadata.

## 4. Risk assessment framework for choosing lifetimes

Before picking a number of seconds, describe **threats and consequences**.

### 4.1. Five risk questions

1. **If the token is stolen, what can it do?** Read only public info, view personal data, or transfer money?
2. **Where can the token be used?** One Resource Server, multiple audiences, or multiple tenants?
3. **Who holds the token?** A server with a secrets manager, mobile app, browser JavaScript, batch system, or IoT device?
4. **Can an attacker with the token replay it immediately?** Plain Bearer token or mTLS/DPoP-bound token requiring proof?
5. **When token leakage is detected, how fast does the system block it?** How long until AS updates revocation, replicas sync, and RS drops caches?

Short lifetimes directly address only **limiting how long a token remains valid**. They do not reduce scopes, undo data already exposed, or fix broken authorization.

### 4.2. Suggested risk matrix

| API / permission type | Impact if abused | TTL direction suggestion | Additional controls |
|---|---|---|---|
| Low-sensitivity reads | Low to medium | Moderate TTL may be considered | Least-privilege scope, audience, TLS |
| Personal / tenant data reads | Medium to high | Consider shorter TTL and fast revocation | Ownership/tenant checks, monitoring |
| Business data writes/updates | High | Bound TTL by business risk | Object authorization, auditing, replay protection |
| Financial / admin operations | Very high | Short TTL, fresh state checks when needed | Sender constraints, step-up, transaction authorization |
| Read-only service-to-service | Depends on data and host controls | Reasonable TTL balancing load | Strong client auth, workload identity |
| Long-running batch/queue | Depends on workload | Never increase TTL endlessly just so jobs finish | Per-task tokens, permission re-checks |
| Multi-audience APIs | Larger blast radius | Prefer splitting tokens per resource; consider shorter TTL if multi-audience is truly needed | Resource indicators, per-API authorization |

**There is no rule that "write API = 5 minutes, read API = 60 minutes."** Two write actions can differ vastly in data sensitivity, threat model, and risk tolerance.

### 4.3. Consequence and likelihood are two different dimensions

Two apps handling equally sensitive data can differ in token-exposure likelihood:

- **App A:** Confidential backend Client, secrets manager, mTLS, and log redaction.
- **App B:** Public JavaScript Client, many third-party scripts, long-lived tokens in browser storage.

Lifetimes may be decided differently because **exposure likelihood and an attacker's ability to use the token** differ.

However, **do not** conclude "confidential Clients are always safe and can use multi-day tokens." Servers also face SSRF, log leaks, dependency compromises, and credential theft.

## 5. Modeling the risk window of an access token

For an unrevoked Bearer token without sender constraints, an attacker holding a valid token can try using it until expiration.

Suppose:

~~~text
issued_at = 09:00
expires_at = 09:15
Token bị lộ lúc 09:02
Attacker có thể thử dùng từ 09:02 đến trước 09:15
Cửa sổ còn lại gần 13 phút, nếu không có revocation hoặc cơ chế chặn khác
~~~

If leaked at 09:14:59, remaining time is shorter. However, **never rely on assuming attackers only steal tokens near the end of their lifetime** to justify an overly long TTL.

### 5.1. Estimating worst-case and average-case

If a token has lifetime **L** and is stolen right upon issuance, **the maximum usage window bounded by expiration** is nearly L, before considering revocation or sender binding.

In a model assuming leak times are **uniformly** distributed across the token's lifespan, average remaining time is roughly:

\[
E[\text{remaining lifetime}] = \frac{L}{2}
\]

Examples:

| Lifetime | Worst-case if leaked right after issuance | Average assuming uniform leak |
|---|---:|---:|
| 5 minutes | Nearly 5 minutes | 2.5 minutes |
| 15 minutes | Nearly 15 minutes | 7.5 minutes |
| 30 minutes | Nearly 30 minutes | 15 minutes |
| 60 minutes | Nearly 60 minutes | 30 minutes |

**This is an illustrative model, not real-world risk probability.** Attackers can actively steal fresh tokens, harvest multiple tokens continuously, or compromise the Client to keep requesting tokens. Short TTLs do not stop a fully compromised Client.

### 5.2. How does revocation change the window?

A conceptual model:

~~~text
T_expiry  = thời gian còn lại tới exp
T_detect  = thời gian phát hiện sự cố
T_revoke  = thời gian cập nhật trạng thái tại AS
T_spread  = độ trễ các replica/RS nhận hiệu lực
T_cache   = thời gian kết quả active=true có thể còn cũ

Risk window (ước lượng):
  tối đa bị giới hạn bởi T_expiry
  hoặc bởi quá trình phát hiện + thu hồi + độ trễ còn lại,
  tùy cơ chế nào làm token không thể dùng trước.
~~~

**Do not mechanically sum every delay** if steps run concurrently; measure in the actual architecture. For example, cache TTL and replica lag may overlap. What matters is a **clear, testable revocation detection SLO**.

### 5.3. Choose TTL by objectives, not slogans

Suppose an organization sets the goal:

> A token able to perform a payment action must have a short validity window, must not extend to other APIs, and when revoked must be rejected by relevant Resource Servers within the published latency budget.

From this goal, the design team can:

- Choose a candidate access token TTL, e.g., 5 minutes.
- Restrict audience to payments-api and specific scopes.
- Avoid long introspection caches, or require fresh verification before sensitive actions.
- Use sender constraints and transaction confirmation when needed.
- Test revocation across multi-RS/multi-region environments.

**TTL is one parameter in a layered design**, not proof of meeting the objective in isolation.

## 6. TTL and OAuth Client types

### 6.1. Confidential Client on backend

A backend service can protect a Client secret/private key in a secured environment and obtain new tokens without user re-interaction.

**Design direction:**

- TTL does not need to be long solely to avoid re-login.
- Can use `client_credentials` or an appropriate grant to request new access tokens.
- Combine workload identity, strong Client authentication, and tight audience/scope.
- Use **single-flight** when multiple requests detect an expiring token together.
- Monitor token endpoint load and AS errors rather than extending TTL endlessly.

### 6.2. Public Client in browser

Browser apps running JavaScript face token-reading risks from XSS or untrusted dependencies, depending on token storage architecture.

**Design direction:**

- Use Authorization Code + PKCE per current profiles and BCPs.
- Avoid placing access tokens in URLs or logs; protect runtime against XSS.
- Never embed a shared `client_secret` to pretend to be a confidential Client.
- Use short/moderate access token TTLs per risk; handle renewal via valid flows.
- If issuing refresh tokens, apply rotation or sender-constraint protections per appropriate policy.

**Do not try solving XSS by setting TTL = 30 seconds.** Malicious scripts executing in the browser can continuously acquire new tokens.

### 6.3. Native/mobile Client

Mobile apps can be issued relatively short access tokens, while also considering:

- Apps running in background or offline for periods.
- Credential protection and OS-level storage.
- Ability to obtain new tokens via refresh tokens or appropriate grants.
- Rules when a device is stolen, rooted/jailbroken, or lost.
- Sender constraints if supported by the system.

**Never embed a shared Client secret in a mobile app and treat it as sufficient protection for long TTLs.**

### 6.4. Machine-to-machine

A Client using **client_credentials** can request tokens whenever needed. With very large instance counts, overly short TTLs spike token-issuance load.

Design should consider:

- Aggregate rate across all instances.
- Ability to cache tokens **safely within each Client boundary**.
- Jittered token renewal rules.
- Retry/backoff when the token endpoint errors.
- Audience/scope bounds and lifetimes by workload type.

Do not share one Bearer access token across services in different trust boundaries just to reduce token requests.

### 6.5. A user session is not an access token

A user session may live for many hours while each access token lives only minutes. The Client can request new access tokens while a valid grant/refresh token remains.

**Do not stretch access token lifetime to match UI session lifetime** just so users do not have to log in again. Login experience and Resource API credential lifetime are two distinct layers.

## 7. TTL and OAuth grants

| Grant / scenario | Authority source | Key TTL selection factors |
|---|---|---|
| **Authorization Code + PKCE** | User and Client authorization | API sensitivity, session/grant, Client type, refresh policy |
| **Client Credentials** | Client/service permissions | Workload risk, token request frequency, AS capacity |
| **Refresh Token** | Issued grant and refresh credential | Does not expand permissions; new lifetime follows current policy |
| **Token Exchange** | Context switching permitted by AS | Target audience, actor/subject, bounded delegation and chain lifetime |
| **Extension grants** | Per AS profile | Do not apply TTL blindly; verify specific constraints |

### 7.1. New access tokens do not automatically inherit old TTLs

On refresh, the AS can issue a **new access token** with a TTL per current policy, which may differ from the previous token's TTL.

Example:

~~~text
09:00: Access token A được cấp với TTL=15 phút.
09:10: Policy giảm TTL xuống 5 phút.
09:12: Client refresh thành công, nhận access token B TTL=5 phút.
09:15: A hết hạn theo mốc cũ, nếu chưa bị revoke sớm.
09:17: B hết hạn theo mốc mới.
~~~

Issuing B **does not automatically revive or extend A**. The AS may also have a policy revoking A when issuing B, which must be explicitly designed.

### 7.2. Grants and refresh tokens have separate lifetimes

Example:

~~~text
User authorization/grant:  còn hiệu lực theo policy
Refresh token:              lifetime/rotation riêng
Access token:               5-15 phút theo policy minh họa
RS introspection cache:     vài giây/giới hạn rủi ro
~~~

If a refresh token is revoked or the grant loses permissions, the Client cannot keep getting new access tokens just because Client authentication still succeeds.

Do not use access-token TTL as the retention period of a refresh token family or the lifetime of an authorization code.

### 7.3. Never use a refresh token as an access token

A refresh token may outlive an access token, yet **must not be used at Resource APIs**. The RS must verify the credential is genuinely an access token permitted for the API, not relying solely on **active=true** or **token_type_hint=access_token**.

## 8. Scope, audience, and TTL must be decided together

Choosing TTL without considering granted permissions lacks context.

### 8.1. Broader scope can mean larger consequences

Example:

~~~text
Token A: aud=orders-api, scope=orders:read, TTL=15 phút
Token B: aud=orders-api, scope=orders:write, TTL=5 phút
Token C: aud=payments-api, scope=payments:execute, TTL=2 phút
~~~

These are **profile examples**, not universal policies. Picking 2 minutes for `payments:execute` could strain AS load, expose clock skew errors, or disrupt long transactions; evaluate the system before applying.

**The goal is a lifetime fitting each permission's risk**, not "the more scopes, the lowest fixed TTL" in every case.

### 8.2. Audience bounds where a token works

An access token for **orders-api** should not be accepted by **payments-api** merely because they share an AS and `exp` has not passed.

Options:

- **One token per Resource Server:** easy to scope permissions and track TTL.
- **Multi-audience tokens:** useful in controlled cases, yet widen where a leaked token can be used.

**Never use a short TTL to justify an overly broad audience** when single-audience tokens are feasible.

### 8.3. Tenant and resource authorization

A token with `aud=orders-api` and `scope=orders:read` must still be rejected if the user lacks permission on the requested order or tenant.

Short TTLs **do not prevent IDOR/BOLA**; the RS must enforce object permissions, tenancy, and operation policies independently.

### 8.4. Bounding maximum TTL by resource

An AS may enforce a policy:

~~~text
client_max_ttl       = 900 seconds
resource_max_ttl     = 600 seconds
scope_risk_max_ttl   = 300 seconds
grant_remaining      = 3600 seconds

selected_ttl = min(900, 600, 300, 3600)
             = 300 seconds
~~~

This is a **policy model**, not a mandatory standard algorithm. Values must come from trusted config and AS policy, never from a Client-submitted **expires_in** field.

## 9. How do Bearer, DPoP, and mTLS affect TTL selection?

### 9.1. Bearer tokens

With ordinary Bearer tokens, anyone possessing the token string can try using it while valid. Short TTLs limit the usage window **if an attacker only captures the leaked token**.

TLS and preventing token leaks via queries, logs, traces, URL redirects, and client-side storage are essential.

### 9.2. DPoP-bound tokens

[**RFC 9449**](https://www.rfc-editor.org/rfc/rfc9449) uses DPoP proofs to demonstrate the presenter holds the matching key and bind proofs to requests/access tokens.

If only the opaque access token leaks without the private key, an attacker cannot easily use the token under a compliant profile. This can factor into TTL risk assessments.

However:

- If the attacker compromises the Client machine and private key, risk remains.
- The RS must actually verify the proof, **htm, htu, ath, iat/jti/nonce, and key binding** per profile.
- Never downgrade a DPoP token to plain Bearer if the proof fails.
- The access token can still be **opaque**, even though DPoP proofs are JWTs.

**Do not conclude "because we have DPoP, TTL can grow without limit."**

### 9.3. mTLS-bound tokens

[**RFC 8705**](https://www.rfc-editor.org/rfc/rfc8705) enables binding access tokens to a Client certificate. The RS must verify the binding, such as **cnf.x5t#S256** metadata, against the verified Client certificate.

When selecting TTL, consider:

- Certificate lifecycle management and rotation.
- Certificate verification capabilities at Gateway/RS.
- Risk of private key compromise.
- Sensitivity of scope/audience.
- AS dependency and revocation capability.

**Service-to-service mTLS** secures/identifies internal transport connections, but does not by itself guarantee the access token has the right audience or permissions.

## 10. Revocation capability and introspection freshness

Opaque tokens are typically checked by the RS via [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS may return:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

If the AS updates the token from active to revoked at 09:05, a **fresh introspection** after the state is committed and consistently visible must reflect the token is no longer valid. Yet the RS may hold an `active=true` cache from 09:04:55.

**Token TTL selection and cache TTL selection must be designed together**, as both govern how long a revoked token remains accepted.

### 10.1. Relationship between expiration and cache TTL

~~~text
Access token:
  lifetime        = 15 phút
  expires_at      = 09:15:00

RS cache:
  max positive TTL= 20 giây
  last check      = 09:04:55

Revocation:
  AS revoke       = 09:05:00
  RS có thể còn active cache đến khoảng 09:05:15
  tùy policy và độ tươi trạng thái
~~~

When the token is used at 09:14:59, the RS must not cache `active=true` until 09:15:19. Cache must be bounded by **remaining time until exp** when `exp` is published by the AS.

### 10.2. Positive cache TTL formula

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_cache_ttl_by_policy,
        remaining - clock_safety_margin
    )
)
~~~

Additionally, **every cache hit** must re-check **now < exp**, issuer/audience/scope per policy, and the request's sender proof if applicable.

**Do not set `introspection_cache_ttl = 900 seconds` just because `access_token_lifetime = 900 seconds`.** That lets the RS keep stale active decisions for nearly the token's entire lifespan, defeating opaque reference tokens' fast-revocation advantage.

### 10.3. If `exp` is not published by the AS

**`exp` is optional** per RFC 7662. An RS can:

1. Require the AS to always provide `exp` under an internal contract.
2. Introspect every request and avoid caching `active=true`.
3. Use a very short positive cache TTL when the AS guarantees `active` semantics and risk is acceptable.

**Never fabricate `exp`** by adding 24 hours or a default TTL without an AS guarantee. If sensitive APIs need exact expiration to bound cache TTLs, design the AS–RS contract to provide it.

### 10.4. Revocation speed vs. expiration speed

| Mechanism | When can it block a token? | Limitation to understand |
|---|---|---|
| **Expiration** | At or after `exp` | Needs no revoke event |
| **Revocation at AS** | After AS updates state | Replicas/RS caches may lag |
| **Per-request introspection** | When RS gets fresh state response | Adds latency and AS dependency |
| **Short positive cache** | When cache expires or is invalidated | Has a bounded stale window |
| **Active push invalidation** | When message is received/processed | Requires delivery/latency guarantees |
| **Sender constraint** | When presenter cannot prove key possession | Does not solve every compromised-Client scenario |

**Short token TTLs do not equal fast revocation**, and fast revocation alone does not eliminate risk when a token has overly broad audience/scope.

## 11. How should AS and RS handle failures with short TTLs?

The shorter the TTL, the more often Clients must request new tokens. If the AS loses connectivity, impact can become more visible.

### 11.1. Clients should not refresh infinitely

Clients can renew tokens early, but must distinguish:

- **Token soon to expire:** request a new access token per valid grant.
- **Refresh token revoked/invalid:** stop retrying repeatedly with the same credential.
- **AS timeout/5xx:** retry with bounds/backoff/jitter per policy.
- **Resource API returns 403 `insufficient_scope`:** cannot be solved by repeated refreshes with the same scope.
- **Resource API returns 401 `invalid_token`:** may fetch a new token if grant remains valid, with bounded retries and understanding the root cause.

### 11.2. RS must never fail open

If the RS needs introspection yet the AS times out, TLS fails, or caller credentials fail:

- **Unexpired verified cache** in the right context → may use per policy, never past `exp`.
- No valid cache → **do not grant access**.

Example RS response when unable to verify due to infrastructure:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"token_validation_unavailable"}
~~~

**503** illustrates classifying infrastructure errors, distinct from **401 `invalid_token`** when the AS verified the token is invalid.

### 11.3. Beware of overly short token lifetimes

A 30-second token may not reduce risk effectively if:

- Client and AS have significant clock skew.
- Network latency or queues push tokens to RS right at expiration.
- High issuance frequency triggers rate limits.
- Concurrent client refreshes cause races in refresh token rotation.
- RS still caches introspection results inappropriately.

**Overly short TTLs can destabilize the design without removing primary vulnerabilities.**

## 12. Estimating performance and AS load impact

Changing TTL can increase token issuance calls even when API traffic remains constant.

### 12.1. Approximate formula

Suppose there are **N active Clients/sessions**, each requesting on average one new access token every **T seconds** continuously:

\[
\text{Token issuance QPS} \approx \frac{N}{T}
\]

This is a rough estimate **excluding early refresh, jitter, Client caching, intermittent sessions, retries, and bursts**.

Example with **10,000 continuously active Clients**:

| Access token TTL | T (seconds) | Approx. average issuance QPS |
|---|---:|---:|
| 60 minutes | 3600 | 2.8 |
| 30 minutes | 1800 | 5.6 |
| 15 minutes | 900 | 11.1 |
| 5 minutes | 300 | 33.3 |
| 1 minute | 60 | 166.7 |

Replacing 15 minutes with 5 minutes can **roughly triple average issuance calls** in this model. That does not mean 5 minutes is wrong; it shows you must measure token endpoint capacity and resource consumption.

### 12.2. Introspection load differs from issuance load

Clients requesting new access tokens and RSs introspecting access tokens are separate flows.

Simple estimate:

~~~text
API requests per second (R) = 10.000
Introspection cache hit rate = 95%

Approximate introspection requests/s
    = R × (1 - 0.95)
    = 500 requests/s
~~~

**These numbers are illustrative only**, as cache hit rates vary with active token count, token distribution, route policies, TTLs, multi-issuer setups, and cache invalidation.

Shorter TTLs create **more fresh tokens**, potentially lowering cache hit rates when caching by token, though impact is not always linear. Measure with real traffic or simulated workloads.

### 12.3. Impact on the database/token store

Opaque tokens typically have state records. Token lifetime affects:

- Number of concurrently active tokens.
- Record retention duration, if retention tracks expiration.
- Index size, memory, replication, and backups.
- Cleanup frequency and revocation/replay detection capability.
- Token lookup/introspection volume.

A retention estimate:

~~~text
Token issuance rate:            100 token/second
Token lifetime:                 900 seconds
Retention after expiration:     300 seconds

Approximate stored records:
100 × (900 + 300) = 120.000 records
~~~

This is a steady-state calculation assuming uniform issuance rate, excluding bursts, refresh state, replicas, and audits.

**Never use storage TTL as access token lifetime**; record deletion can lag, while tokens must expire exactly at their deadline.

### 12.4. Setting performance targets

When evaluating candidate TTLs, measure:

- Average and peak token endpoint QPS.
- Token issuance latency p50/p95/p99.
- Client refresh success/failure rate.
- AS CPU/database write/replication latency.
- Introspection QPS, cache hit/miss, blocked stale hits.
- Resource API latency and 401/503 error rates.
- Revocation propagation delay.
- Bursts after deploys, restarts, network recovery, or clock skew.

**Do not choose TTL solely by dividing/multiplying QPS**; balance against security and UX goals.

## 13. Step-by-step method for choosing lifetimes

### Step 1 — Classify tokens by security boundary

Do not set one organization-wide TTL if the system has distinct profiles. Classify by:

- Resource/API: orders-api, payments-api, admin-api.
- Client type: confidential backend, public browser, native app.
- Grant: `authorization_code`, `client_credentials`, refresh.
- Scope risk: read-only, write, privileged.
- Audience: single API or multi-API.
- Sender constraint: Bearer, mTLS-bound, DPoP-bound.
- Criticality of the resource/tenant.

### Step 2 — Define security criteria

Example:

~~~text
Security objective:
  - Token dùng cho payment authorization không tồn tại quá lâu.
  - Không phát hành token audience rộng khi không cần.
  - Token revoked phải bị RS từ chối trong ngân sách đã công bố.
  - Client và RS không truyền credential ra ngoài TLS.
  - API phải kiểm tra scope, audience và quyền trên tài nguyên.
~~~

Criteria must be **measurable**. "Tokens should be short and secure" is not yet an implementable policy.

### Step 3 — Define operational criteria

Example:

~~~text
Operational objective:
  - Token endpoint chịu được tải peak khi refresh.
  - Resource API đáp ứng latency SLO.
  - Client có cơ chế xin mới trước hạn an toàn.
  - AS outage không khiến hệ thống fail open.
  - Concurrency/rotation không tạo refresh storm.
~~~

### Step 4 — Select a set of candidate TTLs

Instead of locking one number on intuition, test candidate values:

~~~text
Candidate A: 300 seconds
Candidate B: 600 seconds
Candidate C: 900 seconds
~~~

Compare candidates across **risk window, issuance load, Client errors, introspection cache strategy, and operational complexity**.

### Step 5 — Test and measure

- Simulate token theft immediately after issuance.
- Simulate token revocation while RS holds `active=true` caches.
- Simulate token endpoint outages and concurrent Client refreshes.
- Simulate clock skew and requests near `exp`.
- Simulate multi-audience APIs, multiple tenants, and wrong-scope tokens.
- Measure latency, QPS, load, error rates, and revocation lag.

### Step 6 — Publish policy and monitor

Document **who owns the policy**, how TTL values change, which Clients hold exceptions, where metadata lives, migration of old tokens, and operational alerts.

**Never change TTLs silently** assuming all Clients and RSs will adapt properly.

## 14. Sample policy table for a system

The table below is **illustrative only**, not standard lifetime recommendations to adopt verbatim.

| Profile | Audience / scope | Client | Candidate TTL | Why verify? |
|---|---|---|---|---|
| **orders-read** | orders-api / orders:read | Confidential web backend | 900 seconds | Balances data risk and token request frequency |
| **orders-write** | orders-api / orders:write | Confidential backend | 600 seconds | Write permissions alter business state |
| **payment-initiate** | payments-api / payments:initiate | Confidential service + proof | 300 seconds | Financial impact; needs fast blocking and transaction checks |
| **admin-operations** | admin-api / admin:write | Strongly authenticated Client | 180 seconds | High privilege; requires step-up and operation checks |
| **reporting-read** | reports-api / reports:read | Machine-to-machine | 900 seconds | Balances token QPS and batch load |
| **mobile-user-api** | user-api / profile:read | Native app | 600 seconds | Must consider refresh policy, background/offline, and device |
| **long-running-job** | batch-api / job:execute | Dedicated worker | 600 seconds per issuance | Never stretch one token across an entire multi-hour job |

**All values are examples only.** Sensitive APIs may need many controls beyond TTL, or even a dedicated transaction-authorization model.

### 14.1. An exception does not become the default

If a reporting batch needs a 30-minute token due to infrastructure constraints, record the exception:

~~~text
exception_id: reporting-batch-01
reason: batch chạy qua scheduler với chu kỳ xác thực hạn chế
allowed_client: reporting-service
allowed_audience: reports-api
allowed_scopes: reports:read
ttl: 1800 seconds
risk_owner: security-team
review_after: kỳ rà soát chính sách tiếp theo
compensating_controls: workload identity, network policy, revocation monitoring
~~~

This is a **governance template**, not an OAuth standard format. Never let a 30-minute exception silently apply to all Clients simply because they run in the same service.

## 15. Policy-as-code: expressing lifetimes by profile

An illustrative AS configuration:

~~~yaml
access_token_policy:
  default_max_ttl_seconds: 900
  minimum_supported_ttl_seconds: 120

  profiles:
    orders_read:
      audience: "orders-api"
      scopes: ["orders:read"]
      allowed_client_types: ["confidential", "native"]
      max_ttl_seconds: 900

    orders_write:
      audience: "orders-api"
      scopes: ["orders:write"]
      allowed_client_types: ["confidential"]
      max_ttl_seconds: 600

    payments_initiate:
      audience: "payments-api"
      scopes: ["payments:initiate"]
      allowed_client_types: ["confidential"]
      required_sender_constraint: "mTLS_or_DPoP"
      max_ttl_seconds: 300

    privileged_admin:
      audience: "admin-api"
      scopes: ["admin:write"]
      allowed_client_types: ["confidential"]
      max_ttl_seconds: 180

  resource_server_cache:
    default_positive_ttl_seconds: 20
    sensitive_positive_ttl_seconds: 5

  time:
    clock_safety_margin_seconds: 2
~~~

**This is an illustrative schema**, not an official configuration for any specific Authorization Server. It does not imply all software supports these keys.

### 15.1. What principles does the policy need?

1. **AS is the source of TTL decisions**, rejecting Client attempts to pick TTLs past policy.
2. **Least privilege:** TTL is decided alongside granted scope and audience.
3. **Bounds by Client/grant:** not all Clients share one maximum value.
4. **No privilege escalation on refresh:** new access tokens must not exceed grant/scope/audience.
5. **Policy for unmet conditions:** if a required sender constraint is unmet, **never fall back to issuing a token with a longer TTL**.
6. **Accurate metadata:** `expires_at` reflects the actually chosen TTL.
7. **Policy versioning:** supports audits, migrations, and invalidation when needed.

### 15.2. Do not use "strongest scope" arbitrarily

If a request contains multiple scopes:

~~~text
orders:read orders:write
~~~

the AS must determine per policy whether both can be granted; if so, TTL must not exceed the limit for **`orders:write`** in this example.

However, if the scopes belong to **two different audiences**, the AS may need to reject or issue separate tokens per resource. **Picking the shortest TTL does not legitimize issuing the wrong audience.**

## 16. Authorization Server pseudocode for selecting TTL

The following code only illustrates combining constraints; it is not an OAuth library or production code.

~~~python
def choose_access_token_ttl(client, grant, scopes, audience, policy):
    # Điều kiện đầu tiên là xác thực Client/grant và quyền hợp lệ.
    assert client.is_authenticated_when_required
    assert grant.is_authorized
    assert audience in client.allowed_audiences
    assert scopes.issubset(client.allowed_scopes)
    assert scopes.issubset(policy.scopes_for(audience))

    # Quy tắc bảo mật có thể từ chối cấp token, không chỉ giảm TTL.
    if policy.requires_sender_constraint(audience, scopes):
        if not client.has_approved_sender_constraint:
            raise TokenIssuanceDenied("sender_constraint_required")

    bounds = [
        policy.global_max_ttl_seconds,
        policy.max_ttl_for_client_type(client.type),
        policy.max_ttl_for_grant(grant.type),
        policy.max_ttl_for_audience(audience),
        policy.max_ttl_for_scopes(audience, scopes),
    ]

    # Chỉ áp hạn grant nếu loại grant/chính sách có ràng buộc này.
    if grant.expires_at is not None and policy.bound_access_token_to_grant:
        bounds.append(max(0, grant.expires_at - policy.now_epoch_seconds))

    ttl = min(bounds)
    if ttl < policy.minimum_supported_ttl_seconds:
        # Không tự tăng TTL quá giới hạn grant/risk.
        raise TokenIssuanceDenied("no_acceptable_lifetime")

    return int(ttl)
~~~

**Important:** this is an internal model **selecting the maximum permitted value**. To pick an actual TTL below the cap, policy may apply a separate default/candidate. If choosing different TTLs by risk context, ensure attributes come from verified sources so attackers cannot submit `"low risk"` attributes.

### 16.1. Issuing an opaque reference token

~~~python
def issue_opaque_access_token(request, now_epoch_seconds):
    client, grant = validate_client_and_grant(request)
    scopes, audience = authorize_scope_and_resource(request, client, grant)

    policy = load_trusted_ttl_policy(now_epoch_seconds)
    ttl_seconds = choose_access_token_ttl(
        client, grant, scopes, audience, policy
    )

    issued_at = now_epoch_seconds
    expires_at = issued_at + ttl_seconds

    # Không dùng timestamp làm secret của token.
    access_token = secure_random_reference(entropy_bits=256)
    digest = protected_lookup_digest(access_token)

    record = {
        "token_digest": digest,
        "token_class": "access_token",
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "audience": audience,
        "scope": scopes,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "status": "active",
        "policy_version": policy.version,
    }

    # Ghi trạng thái đủ nhất quán trước khi trả token.
    persist_token_record_atomically(record)

    return oauth_token_response(
        access_token=access_token,
        token_type="Bearer",
        expires_in=ttl_seconds,
        no_store=True,
    )
~~~

**Do not assume** that `entropy_bits=256`, TTL values, storage, or policy here suffice for real systems. Client authentication, consent/grant checks, uniqueness, storage, TLS, token binding, and replay protection must be implemented per the active profile.

### 16.2. TTL bounded by grant: remaining lifetime example

~~~text
AS now:              09:00
Grant expires_at:    09:03
Resource max TTL:    15 phút
Client max TTL:      10 phút

Nếu policy cấm access token vượt grant:
  remaining grant lifetime = 3 phút
  selected TTL <= 3 phút

Nếu minimum supported TTL = 2 phút:
  có thể cấp TTL 3 phút khi các điều kiện khác đạt.

Nếu grant còn 30 giây:
  Không được tăng token TTL thành 2 phút để đạt minimum;
  phải áp policy từ chối hoặc xử lý luồng cấp quyền khác.
~~~

**Not every access token must expire simultaneously with its grant**: the AS and profile define this. The snippet above only illustrates a policy with an explicit coupling rule.

## 17. How should the Resource Server check `exp`?

Once the RS introspects a token, a pipeline may execute:

~~~python
def validate_opaque_token_for_orders(token, now_epoch_seconds):
    info = trusted_introspection_or_valid_cache(token, audience="orders-api")

    if info.is_infrastructure_error:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    # Ví dụ policy nội bộ yêu cầu exp bắt buộc.
    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if not sender_constraint_valid_if_required(info):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    return authorize_requested_order(
        principal=trusted_principal(info),
        order_id=current_order_id(),
    )
~~~

### 17.1. Boundary rule

\[
\text{token unexpired} \iff now < exp
\]

**At `now = exp`, the token is expired.** Do not write `now <= exp` unless policy intentionally grants an evaluated leeway.

| `now` vs. `exp` | Time outcome |
|---|---|
| `now = exp − 2 seconds` | Unexpired |
| `now = exp − 1 second` | Unexpired |
| **`now = exp`** | **Expired** |
| `now = exp + 1 second` | Expired |

### 17.2. Epoch seconds and milliseconds

**`exp` in RFC 7662 introspection uses integer Unix epoch seconds.** Do not confuse with JavaScript `Date.now()`, which returns milliseconds.

~~~text
exp_seconds       = 1893489300
exp_milliseconds  = 1893489300000

Nhầm exp_milliseconds thành giây
  -> có thể khiến token được coi còn hạn rất lâu.
~~~

Validate data types; never heuristically convert strings/milliseconds into seconds when schema is wrong. Guard against overflow and synchronize clocks between AS and RS.

### 17.3. Clock skew vs. safety margin

- **Clock skew:** AS and RS clocks diverge, causing tokens to be rejected early or late.
- **Leeway:** an approved tolerance of a few seconds if sanctioned; can widen the acceptance window past `exp`.
- **Cache safety margin:** subtracting from cache TTL to avoid using entries right at `exp`.

**Conservative:** synchronize clocks, never extend tokens past `exp`, and expire caches slightly early to absorb minor time discrepancies.

## 18. How should Clients request new tokens before expiration?

A Client holding an access token with **`expires_in=900`** does not have to wait until the final second to request a new one.

### 18.1. Proactive refresh

Example:

~~~text
issued_at_client_estimate = 09:00
expires_in = 900 seconds
planned_expiry = 09:15

Client bắt đầu xin token mới quanh 09:13:30
để có thời gian xử lý network và AS latency.
~~~

**90 seconds is illustrative**, not suitable for every TTL. For a token living only 120 seconds, refreshing 90 seconds early would make the Client re-request too frequently.

A model:

~~~text
refresh_early = min(
    configured_max_early_window,
    lifetime_seconds * early_fraction
)

next_refresh_at = client_estimated_expiry - refresh_early - jitter
~~~

Bound and test very short lifetimes, skewed clocks, errors, and network delays; do not apply this formula blindly in ways that send thousands of simultaneous requests.

### 18.2. Single-flight prevents refresh storms

If 100 HTTP requests of the same Client simultaneously see the token nearing expiration, do not let all of them request new tokens separately.

~~~text
100 API requests
   └─ cùng nhận ra token gần hết hạn
       └─ 1 refresh / token issuance request
           └─ chia sẻ kết quả đã xác minh cho các request đang chờ
~~~

**Single-flight/locks** are valuable, especially with refresh token rotation because a refresh token must not be used concurrently against policy.

### 18.3. Do not expect old tokens to auto-extend

When the Client acquires access token B, access token A retains its own expiration. A does not extend just because B exists.

If the AS proactively revokes A upon issuing B, Client/RS must handle A becoming inactive before `exp`. Never implement retries by keeping A in use after it is confirmed revoked.

### 18.4. API 401 does not always mean `exp` passed

An access token may be rejected for wrong issuer, audience, class, scope profile, or revocation. Clients should not **refresh infinitely** on every 401.

HTTP **403 `insufficient_scope`** must be handled as missing permissions, not a "token ran out of time" error.

## 19. Long requests, queues, and streaming

Short TTLs can cause confusion in long-running operations.

### 19.1. Request starts before `exp`, finishes after `exp`

Example:

~~~text
09:14:50  Client gửi request upload dài với token exp=09:15:00.
09:14:51  RS xác minh token còn hạn.
09:15:30  Upload vẫn chưa hoàn tất.
~~~

Several policies exist:

- **Verify at request start:** suitable for short/low-sensitivity requests.
- **Re-check before commit/critical action:** suitable for high-impact, long-running requests.
- **Disconnect or re-authenticate periodically:** suitable for some streaming/WebSocket connections.
- **Switch to dedicated job credentials:** suitable for long background tasks, avoiding holding user tokens forever.

OAuth does not impose a single rule for all cases. However, **one check before `exp` does not grant perpetual authority** to execute arbitrary actions afterward.

### 19.2. Multi-hour jobs

A poor design:

~~~text
Batch cần chạy 6 giờ
    -> cấp một Bearer access token TTL=8 giờ
    -> mọi worker dùng cùng token
~~~

The risk is a long-lived, broad-scoped credential easily leaked in workers/logs.

A better design:

1. Scheduler or workers have authenticated identities.
2. Each task receives short-lived access tokens scoped to the needed audience/scope.
3. Workers request new tokens as needed per permitted grant.
4. Data permissions are checked at sensitive task execution time.
5. Job cancellation or permission withdrawal is reflected via AS/RS policy.

Not every batch needs token exchange; pick the solution matching workload identity and delegation design.

### 19.3. Streaming/WebSocket APIs

Agree on:

- Initial token verification point.
- Whether heartbeat/reauthentication exists.
- When `exp` arrives, whether the connection closes or only new actions are blocked.
- When revoked early, how quickly the streaming session loses permissions.
- If the Client swaps tokens, whether the swap mechanism prevents replay.

TTL is a factor in session protocols, though it does not replace application policy on permissions for long-lived connections.

## 20. Real-world scenario: choosing between 5, 15, and 60 minutes

### 20.1. Context

An enterprise has:

~~~text
Authorization Server: auth.example.vn
Resource API A: orders-api
Resource API B: payments-api
Client A: order-web (confidential backend)
Client B: payment-worker (confidential service)
Opaque token: random reference + AS state
RS introspection: có cache theo policy
~~~

Developers propose **60 minutes for every access token** because it is easy to implement and reduces token requests.

### 20.2. Problems

With Bearer tokens that can leak:

- 60 minutes widens the token usage window if an attacker captures a token early.
- `payments-api` has higher impact than `orders-api`.
- Clients differ in their ability to protect tokens.
- Overly long introspection caches can blind the RS to revoked tokens.
- Picking TTL solely for AS capacity can ignore security cost.

### 20.3. Test options

The team proposes testing:

~~~text
orders-read:
  TTL ứng viên = 900 giây
  Audience     = orders-api
  Scope        = orders:read
  Cache policy = TTL ngắn, không vượt exp

payments-initiate:
  TTL ứng viên = 300 giây
  Audience     = payments-api
  Scope        = payments:initiate
  Cache policy = chặt hơn; có thể introspect fresh trước thao tác nhạy cảm
  Sender constraint = theo threat model, không fallback im lặng
~~~

Lowering TTL alone is not enough. The team must also protect logs, Client keys, transaction flows, and ownership/tenancy.

### 20.4. Operational evaluation

They measure:

- How much token issuance QPS increases compared to the 60-minute config.
- Whether Clients renew on schedule without creating bursts.
- How long an AS outage affects operations before existing tokens expire.
- Revocation latency across all RSs/regions.
- Rate of `exp` errors due to clock skew.
- Count of 401 errors from Clients sending expired tokens.
- Whether payment actions ever accept wrong audience/scope tokens.

If results miss SLOs, do not immediately raise TTL. You may need to **optimize client-side token caching, scale the AS, eliminate retry storms, or distribute introspection caches safely**.

### 20.5. Defensible decision

A sample decision:

> `orders-api` uses a 15-minute access token TTL because Client/AS load is appropriate and risk is controlled via audience/scope/revocation; `payments-api` uses a 5-minute TTL alongside transaction checks and sender constraints per policy. Both choices are monitored for AS load, refresh failures, and revocation lag, with scheduled reviews and an exception process.

**Numbers only illustrate how to document an evidence-based decision**, not ready-made conclusions for every enterprise.

## 21. Common mistakes when choosing TTLs

| Mistake | Why dangerous or inconvenient? | Fix |
|---|---|---|
| **Setting huge TTLs to reduce AS load** | Large replay window, poor fast revocation | Measure load and optimize issuance/caching separately |
| **Setting ultra-short TTLs for every Client** | Refresh storms, clock skew bugs, poor UX | Segment profiles by risk/renewal capability |
| **One TTL for every scope/audience** | Sensitive and low-sensitivity permissions treated alike | Policy per resource/scope/Client |
| **Using Client-reported `expires_in`** | Client inflates token lifespan | AS decides and stores expiration |
| **Confusing `expires_in` and `exp`** | Tokens treated as lasting millions of seconds or expired instantly | Separate relative seconds and epoch seconds |
| **Using `now <= exp`** | Accepts tokens right at expiration boundary | `now < exp` |
| **Not synchronizing clocks** | Premature rejections or late acceptances | Clock sync, drift monitoring |
| **Equating session TTL with access token TTL** | Tokens overly long due to UI session | Separate credential/access/session |
| **Equating refresh token TTL with access token TTL** | Wrong rotation/replay policy | Separate lifecycles |
| **New access token extends old token** | Token state management bug | Each token has its own expiration |
| **Introspection cache TTL equals token lifetime** | Prolonged revocation lag | Short, bounded positive cache TTL |
| **Missing `exp` treated as living forever** | RS cannot bound caches | AS–RS contract, fail closed on missing evidence |
| **Relying on record TTL to verify active** | Unpurged records after `exp` wrongly stay active | Logical expiration, status, grant |
| **Revoking only by shortening record TTL** | While key remains, RS may still accept | Change logical status/deny state |
| **Multi-audience for convenience across APIs** | Huge blast radius | Per-resource tokens when suitable |
| **Treating TLS/entropy as enough security** | Tokens leaked at endpoints can still be replayed | Scope, audience, TTL, sender constraints |
| **Letting DPoP tokens fall back to Bearer** | Bypasses proof, increases replay | Block downgrades |
| **Ignoring multi-instance refresh load** | AS overloaded when tokens expire together | Jitter, single-flight, capacity planning |
| **During AS outage, RS accepts tokens past `exp`** | Fail open | Valid unexpired cache or 503 |
| **Not testing requests near `exp`** | Boundary/latency failures in production | Fake clocks and integration tests |
| **Not tracking policy versions** | Unclear during migration/caching which policy governs a token | Store version, audit, and rollout |
| **Treating TTL purely as a source-code constant** | Hard to evaluate/tune, uncontrolled exceptions | Policy with owner, tests, and change control |

## 22. Lifetime selection test matrix

| Scenario | Expected result |
|---|---|
| Client requests TTL exceeding policy cap | AS does not issue TTL above limit |
| Client has valid grant with sensitive scope | Applies scope-matching TTL and controls |
| Client requests unauthorized audience | Reject; do not compensate with short TTL |
| Single request carries multiple valid scopes | TTL does not exceed cap of granted permissions |
| Token meant only for orders-api calls payments-api | Reject even if unexpired |
| Active token, right audience/scope, `now < exp` | Proceed to object authorization |
| **`now = exp`** | **Reject** |
| `now > exp` | Reject |
| `exp` is string or null when policy requires `exp` | Do not coerce/extend |
| `exp` sent as milliseconds instead of seconds | Detect schema error and reject |
| AS revoked before `exp` | Fresh introspection confirms inactive |
| RS cache hit after `exp` | Reject, do not use old active entry |
| RS positive cache TTL larger than token remaining time | TTL capped by `exp` |
| AS omits `exp`, RS requires `exp` | Reject per contract |
| AS omits `exp`, RS allows per policy | Fresh introspection/very short cache; never infinite |
| Token refreshed into B | B has its own expiration; A is not extended |
| Refresh token revoked | Do not issue new access token despite valid secret |
| Public Client embeds `client_secret` | Do not treat embedded secret as confidential Client proof |
| DPoP token missing proof | Reject even if `exp` is far away |
| mTLS-bound token wrong certificate | Reject |
| Slow network and request near expiry | Proper timeout/refresh policy; never extend `exp` |
| AS outage, RS has no valid cache | Fail closed, infrastructure error |
| AS outage, verified cache unexpired | Use only within policy and `exp` bounds |
| 10,000 Clients refresh concurrently | Jitter/single-flight/rate limiting prevents excessive storms |
| Token issuance QPS rises as TTL drops | Measured and evaluated before rollout |
| Token store write fails | AS never returns unintrospectable token as success |
| Policy TTL drops after A was issued | New tokens follow new policy; A handled per current state/constraints |
| Policy TTL increases after A was issued | A does not extend its stored expiration |
| Client clock fast/slow | Tested; never makes RS accept past `exp` |
| Grant nearly expired while min TTL exceeds remaining | Never raise TTL past grant if policy forbids |
| Streaming request crosses `exp` | Applies documented reauth/commit rules |
| Token right audience/scope, wrong tenant | Reject per domain policy |
| Token leaked in logs | Revoke/respond immediately; never merely wait out TTL |
| TTL changed for reporting batch | Owned exception, review date, and tests |
| RS introspection caller credential expired | Not confused with Client token expiration |

### 22.1. Testing with a fake clock

~~~text
issued_at = 1893488400
expires_at = 1893489300

now = 1893489299 -> chưa hết hạn
now = 1893489300 -> hết hạn
now = 1893489301 -> hết hạn
~~~

Use **fake clocks** to test boundaries deterministically. Never rely on `sleep` in tests hoping the system aligns to the second.

### 22.2. Testing revocation and caching

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: Gọi API với opaque access token
    R->>A: Introspection
    A-->>R: active=true, exp, aud, scope
    R->>R: Cache trong TTL giới hạn
    Note over A: Token bị revoked trước exp
    C->>R: Gọi lại khi cache cũ còn tồn tại
    R->>R: Áp cache policy và expiration
    Note over R,A: Cache hết hạn hoặc nhận invalidation
    R->>A: Introspection lại
    A-->>R: active=false
    R-->>C: 401 invalid_token
~~~

**Testing requirement:** measure the post-revocation acceptance window per policy; do not treat one happy-path test as proof of fast revocation.

### 22.3. Testing Client behavior on token expiration

- Compute renewal time from `expires_in` with a safety window.
- Never re-request with the same refresh token from multiple threads violating rotation policy.
- Never refresh infinitely on AS/RS infrastructure or scope errors.
- Never send tokens over HTTP/queries or log raw tokens.
- Never submit arbitrary `expires_in` to the AS to request TTLs above limits.

## 23. Checklist when deciding and implementing TTLs

- [ ] Clearly document the access token's purpose and receiving Resource Servers.
- [ ] Classify Client type, grant, audience, and scope by risk.
- [ ] Have a threat model for token theft/replay and damage levels.
- [ ] Never treat short TTLs as a substitute for audience/scope/tenant authorization.
- [ ] Choose TTL based on AS policy limits; Clients never self-decide.
- [ ] Enforce TTL caps by resource, scope, Client/grant, and risk profile.
- [ ] Evaluate DPoP/mTLS sender constraints where strong replay defense is needed.
- [ ] Never downgrade sender-bound tokens to plain Bearer when proofs fail.
- [ ] Separate access token lifetime from refresh tokens, grants, and UI sessions.
- [ ] AS computes `issued_at`/`expires_at` from a trusted time source.
- [ ] `expires_in` reflects the actual granted lifetime.
- [ ] RS uses `exp` when present and checks `now < exp`.
- [ ] Clear contract when introspection omits `exp`; never treat as infinite.
- [ ] AS and RS synchronize clocks; control leeway/safety margins.
- [ ] Positive introspection cache TTL never exceeds remaining lifetime.
- [ ] Have a revocation detection budget and lag monitoring.
- [ ] Cache keys separate token/issuer/audience/tenant/policy.
- [ ] Record TTL/purge_after never replaces logical token expiration.
- [ ] Client implements proactive refresh, bounded retries, and appropriate single-flight.
- [ ] Never issue tokens whose state is not persisted with sufficient consistency.
- [ ] AS outages never cause the RS to fail open.
- [ ] Collect data on token issuance QPS, introspection QPS, and Client refresh errors.
- [ ] Test `now=exp`, clock skew, stale caches, revocations, and multi-region setups.
- [ ] Evaluate long requests/streaming/jobs per re-authentication policy.
- [ ] Every TTL exception has an owner, rationale, compensating controls, and review schedule.
- [ ] Policy changes have rollout, testing, and rollback plans; old tokens never extend automatically.
- [ ] Never log raw access tokens, refresh tokens, Client secrets, or introspection credentials.

## 24. Review questions

1. Why can OAuth 2.0 not have one single access token TTL fitting all Resource APIs?
2. What is the maximum usage window of a stolen Bearer token without revocation?
3. If a 15-minute token leaks immediately after issuance, how long does TTL bound the exposure?
4. What assumption underlies the average remaining time formula **L/2**, and why should it not be treated as real-world risk probability?
5. How does **`expires_in`** differ from **`exp`** and **`expires_at`**?
6. Does access token TTL equal refresh token lifetime or user session timeout?
7. Why might the same Client receive different TTLs for `orders:read` and `payments:initiate`?
8. If the audience is wrong, can we reduce TTL to 30 seconds to allow the token to call the target API?
9. How do Bearer tokens and DPoP/mTLS-bound tokens differ in replayability?
10. Why does DPoP not justify increasing TTL without limit?
11. Does a short token TTL guarantee all RSs see a revocation immediately?
12. When the AS returns `exp`, what parameters should the RS use to bound positive cache TTL?
13. If an introspection response omits `exp`, should the RS assign a one-day lifetime?
14. Why can 10,000 Clients using a 5-minute TTL generate more token-issuance load than a 15-minute TTL?
15. What factors does the issuance QPS estimate `N/T` omit?
16. How should a Client handle 100 requests simultaneously detecting an expiring access token?
17. When a Client receives token B, is token A automatically extended?
18. Why are AS outages and expired tokens two distinct situations?
19. When an upload starts before `exp` yet commits after `exp`, what policy must the API define?
20. Should a Redis record's TTL be used as the sole proof that `active=true`?
21. If policy TTL decreases, do already-issued access tokens automatically change `expires_at`?
22. What metrics and tests are needed before reducing production TTL from 15 to 5 minutes?
23. Why must long-TTL exceptions have a review owner?
24. Why can a token with valid expiration and scope still be rejected for tenant/ownership?
25. Why is protecting tokens from appearing in logs often just as important as shortening lifetimes?

**Key takeaway:** **Choosing an appropriate access token lifetime is a decision based on risk and operational data**, not picking a fixed constant from OAuth or from the opaque format. A sound TTL accounts for **Client type, grant, scope, audience, leak impact, renewal capability, sender constraints, revocation lag, introspection caching, and AS/RS capacity**. The Authorization Server manages expiration; the Resource Server verifies **`active`, `exp`, audience, scope, and resource permissions**. Access token TTL is neither record TTL nor cache TTL. When status cannot be verified, systems must **fail closed** rather than extending access.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, access tokens, refresh tokens, `expires_in` in token endpoint responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token protection, TLS, usage scope, and `invalid_token` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `exp`, and introspection caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating tokens before expiration.
- [RFC 7519 — JSON Web Token, section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): `exp` semantics and NumericDate.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE for authorization code flow.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): identifying resources/audiences when issuing access tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens by resource/subject/actor and policy.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay limits.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security practices.
