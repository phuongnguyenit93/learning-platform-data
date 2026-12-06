# Authorization Server Errors

## 1. The problem: an invalid token differs from the AS being unable to verify the token

In OAuth 2.0, the **Authorization Server (AS)** issues and manages access tokens; the **Resource Server (RS)** receives tokens when clients call APIs. With an **opaque access token**, the RS typically needs to call the AS **token introspection endpoint** per RFC 7662 to check token status and metadata such as scope, audience, subject, expiration, and revocation.

When the AS experiences a failure, systems commonly make one of two opposite mistakes:

1. **Fail open:** The AS times out, yet the RS allows the request to "preserve availability."
2. **Equating every error with an invalid token:** The AS returns HTTP 401 because the **RS introspection credentials** are wrong, yet the API tells the user that their access token was revoked and asks them to log in again.

The first mistake breaks security. The second mistake hides the root cause of the incident and creates a retry/login storm. Both show why it is necessary to understand **error semantics** properly.

~~~text
GET /api/orders/123
Authorization: Bearer opaque-T1

RS --> POST https://auth.example.com/oauth2/introspect
       token=opaque-T1
AS --> ???
~~~

Not every AS response carries the same meaning:

| AS Result | Token verified? | What does the RS conclude? |
| --- | --- | --- |
| HTTP 200 `{"active":true,...}`, valid metadata | Yes, per the AS–RS contract | Continue issuer/audience/time/scope/ACL checks |
| HTTP 200 `{"active":false}` | Yes, negative decision | Do not grant Authentication |
| HTTP 401 due to wrong RS client secret | **No** | Caller authentication error, does not prove user token is invalid |
| HTTP 403 due to RS not permitted to introspect | **No** | Caller authorization error, does not infer token is revoked |
| HTTP 429 rate limit | **No** | AS is limiting traffic; load shedding |
| HTTP 5xx, TLS error, timeout | **No** | No fresh trustworthy decision; fail closed |
| HTTP 200 JSON invalid schema | **No** | Do not create a principal from missing/wrong-type data |

**Rule:** *Unable to verify* does not mean *the token is definitely invalid*, but it is **not sufficient grounds to grant access**.

### 1.1. Scope

The **Authorization Server Errors** lesson belongs to the **Error Semantics** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is opaque access tokens, RFC 7662 AS introspection, and how the RS handles errors:

- Errors at the **introspection endpoint** versus `active:false`.
- Errors when the **client requests a token** at the AS token/authorization endpoint versus errors when the RS verifies a token.
- **Authentication** errors versus missing scope/audience/ACL.
- **Upstream availability** errors versus the HTTP status the RS returns to the caller.
- Fail-closed behavior, positive cache, timeouts, retries/circuit breaker, revocation, and secret handling.

### 1.2. Learning objectives

After this lesson, learners will be able to:

1. Classify RFC 7662 results across token decision, caller auth, protocol/schema, transport, rate limit, and availability.
2. Distinguish HTTP statuses from AS → RS versus statuses from RS → client.
3. Design controlled 401/403/503 mappings without mislabeling errors as revoked.
4. Decide when an unexpired positive introspection cache entry may be used and when to fail closed.
5. Design timeouts, bounded retry/backoff, single-flight, circuit breakers, and overload protection.
6. Avoid leaking Bearer tokens, RS client secrets, or principal metadata in logs/traces/errors.
7. Apply Spring Security `OpaqueTokenIntrospector` and an error-classification contract.
8. Build integration tests, a fault-injection matrix, metrics, and an AS incident runbook.

## 2. Architecture and where errors originate

~~~mermaid
flowchart TD
    C["Client + opaque Bearer token"] -->|"Authorization: Bearer T1"| G["Gateway"]
    G --> F["RS BearerTokenAuthenticationFilter"]
    F --> I["OpaqueTokenIntrospector"]
    I -->|"TLS + RS caller authentication"| AS["AS introspection endpoint"]
    AS --> TS[("Token state / policy store")]
    AS -->|"HTTP response or network fault"| I
    I --> V{"Verified active, policy valid?"}
    V -->|Yes| Z["RS authorization: scope, audience, ACL"]
    V -->|No| D["Deny without principal"]
    Z --> B["Business action"]
    I -.-> CACHE[("Bounded verified positive cache")]
~~~

Specify clearly **which request failed**, **who the caller is**, and **whether a trustworthy token decision has been obtained**:

| Boundary | Caller | Target | Credential | Typical error |
| --- | --- | --- | --- | --- |
| Client → RS | Browser/mobile/service | Orders API | Bearer access token | Missing/invalid token, insufficient scope |
| RS → AS | Orders RS | Introspection endpoint | RS Basic/mTLS/private_key_jwt caller credential + token | Wrong credential, AS timeout/429/5xx |
| AS → token store | AS | DB/token state | Internal service auth | Replication lag, stale revoke, DB outage |
| RS → cache | RS | Local/Redis | Token fingerprint + verified principal | Stale, context mismatch, cache outage |
| RS → business DB | Authenticated RS | Orders DB | DB workload identity | Tenant/ACL/transaction errors |

**The RS introspection credential is not the user's OAuth access token.** An AS HTTP 401 for the RS does not prove Bearer T1 is expired/revoked.

### 2.1. Two different endpoints

~~~text
Client -> RS:
  GET https://api.example.com/orders/123

RS -> AS:
  POST https://auth.example.com/oauth2/introspect
~~~

HTTP 401 on the RS → AS path is an **upstream status**. The RS does not automatically return the same status to the client; mapping depends on the error class and API contract.

### 2.2. Multiple AS endpoints, multiple semantics

~~~text
/authorize           Authorization endpoint (front channel)
/token               Token endpoint (grant, refresh, exchange)
/oauth2/introspect   Introspection endpoint
/revoke              Revocation endpoint
/.well-known/...     Discovery metadata (nếu hỗ trợ)
~~~

An `invalid_grant` error from the token endpoint is not an introspection response `active:false`. The authorization endpoint does not return introspection JSON; do not share the same parser/error mapper.

### 2.3. AS with multiple replicas

~~~text
RS -> AS gateway -> AS replica A -> token store
                 -> AS replica B -> read replica
~~~

A token may have just been revoked, yet replica B can sync slowly; the RS receives a stale `active:true` even though the AS in region A already knows about the revocation. This is **consistency/propagation**, not an AS timeout.

## 3. RFC 7662: `active:false` is a negative result, not an HTTP error

A protocol-successful introspection is normally HTTP 200 with JSON containing a Boolean `active`.

### 3.1. An active token still requires authorization

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

When the AS returns `active:true`, the RS continues checking:

- Expected trusted issuer `iss` (if required by the contract).
- Exact expected audience `aud` of Orders.
- `exp`/`nbf` and UTC clock.
- Route/action scope.
- Tenant/resource ownership/ACL and DPoP/mTLS sender binding if applicable.

Fields other than `active` are **optional per RFC 7662**, but may be **mandatory per the AS–RS contract**. Do not fabricate `aud` or `tenant_id` if the response omits them.

### 3.2. Inactive token: HTTP succeeds but does not authenticate

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The RS does not grant Authentication. The AS may return this for an unknown, expired, revoked, invalid token, or one not permitted to be introspected in the current context.

**Do not infer a "revoked" cause from `active:false` alone.** The AS has privacy reasons not to distinguish unknown from revoked tokens.

### 3.3. Wrong-type results

~~~json
{"active":"false"}
~~~

~~~json
{"active":"true"}
~~~

~~~json
{}
~~~

~~~json
{"active":null}
~~~

Do not coerce the string `"true"` into a Boolean to allow access. If the parser/contract requires a Boolean `active`, all of the responses above must **not grant a principal** and must be reported as schema/protocol errors, never defaulting to active.

### 3.4. Non-200 HTTP is not a token decision

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="as-introspection"
Content-Type: application/json

{"error":"invalid_client"}
~~~

RS authentication with the AS failed; this is not `{"active":false}`. Likewise, HTTP 429/500/503/504 or a TLS failure does not provide a token decision. Do not parse unexpected non-200 bodies trying to extract `active:true`.

### 3.5. HTTP 200 with a non-compliant application body

~~~json
{"error":"temporarily_unavailable"}
~~~

If an AS/proxy returns this body with HTTP 200, there is still **no `active:Boolean`**. Do not create a principal; classify it as a protocol/schema error and alert the AS owner.

## 4. Error taxonomy: classify before deciding the response

A minimal model:

| Category | Evidence | Token state known? | RS action |
| --- | --- | --- | --- |
| `TOKEN_INACTIVE` | HTTP 200 + `active:false` | Negative decision | Do not create principal |
| `TOKEN_POLICY_INVALID` | `active:true` but wrong issuer/aud/time | Invalid at this RS | Do not create principal |
| `INSUFFICIENT_SCOPE` | Authenticated token lacks scope | Token-level authn OK, action lacks permission | 403 |
| `BUSINESS_FORBIDDEN` | Tenant/ACL deny | Authn OK, business authz insufficient | 403/404 per contract |
| `AS_CALLER_AUTH_FAILED` | Upstream 401 `invalid_client` | **Unknown** | Alert credentials, fail closed |
| `AS_CALLER_FORBIDDEN` | Upstream 403 | **Unknown** | Check caller registration, fail closed |
| `INTROSPECTION_BAD_REQUEST` | Upstream 400 | **Unknown** | Fix request/schema, fail closed |
| `AS_RATE_LIMITED` | Upstream 429 | **Unknown** | Load shed, bounded retry |
| `AS_UNAVAILABLE` | Upstream 5xx or timeout | **Unknown** | Unexpired positive cache or fail closed |
| `AS_TLS_FAILURE` | Certificate/hostname/handshake failed | **Unknown** | Fail closed, alert TLS/trust |
| `INTROSPECTION_SCHEMA_ERROR` | 200 + malformed/missing `active` | **Unknown** | Fail closed, alert schema |
| `CACHE_CONTEXT_ERROR` | Entry has wrong issuer/aud/policy | Untrusted cache state | Invalidate/deny, investigate |

**Do not collapse everything into a single `Boolean tokenValid`.** A false value can hide an AS credential or network outage and cause the system to operate incorrectly.

### 4.1. Error classification is internal data

~~~text
code: AS_CALLER_AUTH_FAILED
source: oauth-introspection
resource_server: orders-api
retryable: false until credentials corrected
token_decision: UNKNOWN
~~~

There is no need to expose internal codes, the RS client ID, or token metadata to the API caller. The external HTTP status/body is a **minimized** contract, distinct from internal logs/metrics.

### 4.2. Three different operational questions

~~~text
AS timeout:
  Can we say token active? NO.
  Can we say token revoked? NO.
  Can we execute protected mutation? NO.

AS returns active=false:
  Is there trusted negative decision? YES.
  Can we authenticate? NO.
  Can the client refresh/re-authenticate? Depends on OAuth flow.

AS returns active=true but scope is missing:
  Is token potentially authenticated? YES, if all token policy checks pass.
  Can the caller perform this action? NO.
  Will user re-login necessarily fix it? NO.
~~~

### 4.3. There should be no "unknown → active" fallback

A broken implementation:

~~~java
try {
    return introspector.introspect(token);
} catch (Exception ex) {
    return lastPrincipalOrAnonymousWithAdminRights();
}
~~~

This is **fail open**. Even if the exception is purely network-related, without verification information a new principal cannot be created. A positive cache may only be used if it was **previously verified** and is still valid within TTL/policy; an arbitrary principal from a prior user/session must never be used.

## 5. HTTP status at both boundaries: AS → RS and RS → client

**Do not mechanically forward the AS status from the RS.**

| Internal AS / RS | Meaning | Suggested RS response to client |
| --- | --- | --- |
| AS 200 `active:false` | Negative token decision | `401 Unauthorized` + Bearer `invalid_token` (RFC 6750) |
| AS 200 active=true, aud/iss/exp policy fail | Token invalid for this RS | Typically `401 invalid_token` |
| Authenticated token lacks scope | Authorization failure | `403 Forbidden` + `insufficient_scope` if appropriate |
| Authenticated token but tenant/object ACL deny | Business authorization failure | `403` or `404` per anti-enumeration policy |
| AS 401 `invalid_client` | RS introspection caller wrong credential | Typically `503`/5xx dependency error per contract |
| AS 403 caller forbidden | RS not permitted to introspect | `503`/5xx + alert configuration |
| AS 429 | Upstream overload | `503` or `429` if RS actively rate-limits caller |
| AS 500/502/503/504 | Upstream availability problem | `503 Service Unavailable` per contract |
| AS timeout/network | No verified decision | `503`/`504` per architecture contract |
| AS 200 malformed schema | No verified decision | Fail closed, 5xx protocol/dependency |
| Client request missing token | Unauthenticated | `401` Bearer challenge |

This is a **suggested design mapping**, not a mandate by RFC 7662 or Spring Security to use all of these HTTP statuses. `503/504` must be implemented/tested at the RS/gateway. Framework defaults may map some introspection exceptions to 401 unless customized.

### 5.1. Example 401 for an inactive token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-token",
  "title": "Unauthorized",
  "status": 401
}
~~~

The body is an illustrative API contract; RFC 6750 specifies the Bearer challenge, not this exact JSON body. Do not disclose the subject or the hidden AS reason behind `active:false`.

### 5.2. Example 403 for insufficient scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Only include the scope if that name is allowed to be disclosed. Do not expose internal tenant/role policies in error details.

### 5.3. Example 503 when unable to verify

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/problem+json
Retry-After: 5

{
  "type": "https://api.example.com/problems/identity-verification-unavailable",
  "title": "Authentication service temporarily unavailable",
  "status": 503,
  "requestId": "req-abc"
}
~~~

`Retry-After` should only be emitted when there is a sound basis to guide client retries; do not pick a random number for every error. POST charge/refund requires an **idempotency contract** before automatic retry. Do not emit `WWW-Authenticate: Bearer error="invalid_token"` when you only know the AS is unavailable.

### 5.4. Loop caused by mistakenly returning 401

~~~text
AS introspection caller secret expired
  -> AS returns 401 to RS
  -> RS mistakenly returns invalid_token to app
  -> app refreshes user token
  -> new token hits RS
  -> RS still gets AS 401
  -> refresh/re-login storm
~~~

Refreshing the user access token **cannot fix the RS secret**. You must classify caller auth errors at the RS and alert operations.

## 6. Authorization endpoint and token endpoint: AS errors when issuing tokens

Not every "AS error" question involves introspection. A client can receive an OAuth error right while **requesting an access token**, before calling the RS.

### 6.1. Authorization endpoint (front-channel)

For example, the user denies consent; with a verified redirect URI, the AS may return a redirect containing:

~~~http
HTTP/1.1 302 Found
Location: https://shop.example.com/callback?error=access_denied&state=opaque-state
~~~

`state` from the request must be handled properly by the AS/client, and the client must check CSRF/correlation. **If client_id or redirect_uri is invalid, the AS must not arbitrarily redirect** to an attacker-supplied URI carrying a code/token/error. Front-channel browser errors are not the same as API Bearer `invalid_token` errors.

### 6.2. Token endpoint

An expired or already-used authorization code:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

A revoked refresh token can also lead to `invalid_grant`, though exact semantics are determined by the AS/grant policy. **Do not map `invalid_grant` to `active:false` of a specific opaque access token.**

### 6.3. Token endpoint `invalid_client`

If confidential OAuth client authentication fails, the token endpoint may return `invalid_client`, in some cases HTTP 401 with a challenge per RFC 6749.

This is the **credential of the OAuth client requesting a token**, not necessarily the credential of the RS calling introspection. A system may have:

~~~text
OAuth client receiving token: shop-web
RS introspection caller: orders-rs-introspection
Backend token exchange client: orders-workload
~~~

The three identities may use different AS endpoints and credentials/policies. Check errors on the right role/endpoint.

### 6.4. OAuth error codes that do not mean AS outage

| OAuth error | Example meaning | Who needs to fix |
| --- | --- | --- |
| `invalid_request` | Missing/malformed parameter | Client/integration |
| `invalid_client` | OAuth client auth failed | Client secret/cert/registration |
| `invalid_grant` | Authorization code/refresh grant invalid | Grant lifecycle/client |
| `unauthorized_client` | Client not authorized to use grant | AS registration/policy |
| `unsupported_grant_type` | AS does not support grant | Protocol integration |
| `invalid_scope` | Invalid/excessive scope | Client request/policy |
| `temporarily_unavailable` | AS currently unable to serve per endpoint context | Bounded retry/operations |
| `server_error` | AS internal processing error | AS operations |

The codes in the table appear in **authorization/token flows** per the corresponding spec/profile; not every code is required by RFC 7662 for introspection. With RFC 8707 resource indicators, the AS may also use `invalid_target` when the requested resource is unsuitable.

### 6.5. When the AS fails after the client sends refresh

If a timeout occurs **after the AS has rotated the refresh token**, the client does not know whether the response succeeded. Uncontrolled refresh retries can trigger reuse detection/token-family revocation depending on AS policy. This is why clients need contracts around idempotency, concurrency, one-time refresh, and error recovery. **Never assume a timeout means the AS has not committed.**

## 7. Decision tree: act on trusted evidence

~~~mermaid
flowchart TD
    S["Incoming opaque token"] --> C{"Verified positive cache hit, context and hard TTL valid?"}
    C -->|Yes| V["Verified principal within allowed freshness"]
    C -->|No| AS["Call trusted AS introspection"]
    AS --> H{"HTTP 200 + valid JSON active:Boolean?"}
    H -->|No| E{"Transport/HTTP/schema error?"}
    E -->|Yes| D["Unknown token state: fail closed or valid existing cache only"]
    H -->|Yes| A{"active == true?"}
    A -->|No| I["Token inactive: no principal / 401"]
    A -->|Yes| P{"issuer/audience/exp/contract valid?"}
    P -->|No| I
    P -->|Yes| V
    V --> SC{"Required scope?"}
    SC -->|No| F["403 insufficient_scope"]
    SC -->|Yes| ACL{"Tenant/object ACL?"}
    ACL -->|No| F
    ACL -->|Yes| OK["Execute business action"]
~~~

### 7.1. Clear rules

~~~text
positive_decision = successfully_verified_active_token
                    AND trusted_issuer_and_audience
                    AND valid_time
                    AND current_policy_context

unknown_decision != positive_decision

if cannot_verify_and_no_allowed_unexpired_positive:
    DO NOT AUTHENTICATE
~~~

A cache hit is only valid when the entry matches **RS caller / issuer / audience / policy / token fingerprint** and hard TTL. It does not skip DPoP/mTLS request proof, scope, or business ACL checks.

## 8. AS HTTP 401: RS introspection caller authentication failed

For example, Orders RS calls the AS using client registration:

~~~text
orders-rs-introspection
  -> client authentication with HTTP Basic or approved method
  -> /oauth2/introspect
  -> introspect opaque access token T1
~~~

After secret rotation, the RS still uses the old secret:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=opaque-T1&token_type_hint=access_token
~~~

AS:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
~~~

### 8.1. Possible causes

- The **RS caller's** secret/certificate expired or was partially rotated.
- The RS mistakenly used the client ID of OAuth app `shop-web` instead of `orders-rs-introspection`.
- Wrong secret injection/secret mount, newline character, Base64, or environment configuration.
- The mTLS client certificate is not trusted by the AS or the gateway failed to forward certificate identity properly.
- The RS called the wrong AS environment/realm where the registration does not exist.
- The AS/proxy is rejecting authentication due to policy/clock/truststore.
- Certain token-endpoint style caller methods are misconfigured on the introspection endpoint.

### 8.2. What CANNOT be concluded from this 401

- Cannot say opaque T1 has been revoked.
- Cannot say user-42 must log in again.
- Cannot self-grant access based on matching issuer or token prefix.
- Must not sequentially try unapproved secrets/credentials.
- Must not forward private AS authentication challenges/secret metadata verbatim to the browser.

### 8.3. Proper operations

1. Alert `AS_CALLER_AUTH_FAILED` per RS, AS issuer, and region.
2. Check credential source/rotation phase, AS client registration, and audience/caller permissions.
3. Use an approved synthetic token/caller health probe to verify without exposing real tokens.
4. Avoid retrying dozens of times with the **same wrong secret**.
5. Keep the RS fail-closed on cache misses; only use an unexpired positive cache if the risk policy allows.
6. Rotate/redeploy in a controlled way, measuring introspection recovery **per pod/region**.

A high cache hit ratio can **mask a credential outage** until entries expire past TTL. Therefore, monitor AS caller authentication separately rather than relying on overall API HTTP success.

## 9. AS HTTP 403: caller introspection privilege is insufficient

An AS may authenticate the RS caller successfully yet reject the caller from introspecting a specific token/resource:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"insufficient_introspection_privilege"}
~~~

The JSON response is an **illustrative extension**, not an error code required by RFC 7662. Another AS might return `active:false` to protect privacy if the token does not belong to a resource the caller is authorized to introspect.

### 9.1. Causes

- The Orders RS caller is not permitted to query metadata for a token intended for Payments.
- The client registration had its introspection scope/permission reduced.
- The AS authorization policy changed while the RS has not.
- The mTLS workload principal is valid but not on the allowlist.
- A gateway/WAF/policy blocks the caller even though the AS token store is healthy.

### 9.2. Why upstream 403 is not downstream 403

An AS 403 may mean the **RS is not allowed to query the AS**, not that the user lacks `orders.write`. If the RS returns 403 `insufficient_scope` to the user, it swaps the cause.

| Path | HTTP 403 | Subject lacking permission |
| --- | --- | --- |
| AS → RS | Caller introspection denied | **RS credential/principal** |
| RS → Client | Authenticated token but action forbidden | **End user / OAuth client** |

Measure and log them separately. An AS 403 caused by wrong RS authorization should generally become a `503` dependency error per external API contract; no standard mandates a single status.

### 9.3. Caller-scoped token introspection

The AS may return:

~~~text
orders-rs introspects T_orders -> active=true, aud=Orders
payments-rs introspects T_orders -> active=false
~~~

This is a **negative token decision by caller context**. An RS seeing `active:false` must deny; do not re-derive audience by calling the AS with another RS's credentials.

## 10. Timeout, DNS, TLS, and network: failures before any token result

Connecting to the AS can fail **before the RS receives any HTTP response**.

### 10.1. Transport failure categories

| Error | Description | Token state |
| --- | --- | --- |
| Connect timeout | TCP connection/route failed to connect in time | Unknown |
| Read/response timeout | AS did not send response within deadline | Unknown |
| DNS failure | Cannot resolve AS hostname | Unknown |
| TLS certificate expired | Cannot verify trust | Unknown |
| TLS hostname mismatch | Certificate not issued for AS hostname | Unknown |
| Handshake failure | mTLS cipher/trust/cert issue | Unknown |
| Connection reset | Connection closed mid-exchange | Unknown |
| Proxy 502/504 | AS gateway/upstream unavailable | Unknown |
| Connection pool exhausted | RS client has no remaining connection slot | Unknown |

### 10.2. Never "fix" a TLS failure by disabling validation

Wrong:

~~~text
disableHostnameVerification=true
trustAllCertificates=true
acceptAnyIntrospectionEndpoint=true
~~~

Instead, verify the AS hostname/truststore, certificate rotation, approved CA roots, and TLS termination. Accepting an untrusted TLS connection can allow an attacker to **forge `active:true`** or steal RS credentials/the token being introspected.

### 10.3. A timeout does not prove the AS never processed the request

An introspection request is a state-read operation and can typically be retried within budget on transient network issues. However, a timeout can occur **after the AS has processed and returned a response that the network dropped**.

Do not assume:

~~~text
timeout => AS never saw request
timeout => token inactive
timeout => token active
~~~

For AS flows **with side effects** (token issuance/refresh/rotation/revocation), retries are more complex because the AS may have committed. Protocol/grant-specific retry rules must be used.

### 10.4. Per-request time budget

Suppose:

~~~text
Client request SLO            = 300 ms
RS business processing budget = 120 ms
Remaining authn budget        = 180 ms
AS connect timeout            = 50 ms
AS response timeout           = 120 ms
Total introspection budget    = 150 ms (illustrative)
~~~

These numbers are illustrative only. The goal is that AS calls **never exceed the request deadline**, and retries never multiply latency unboundedly. Timeouts should fit p95/p99 network RTT and AS failover behavior.

### 10.5. External HTTP codes should stay stable

AS DNS failures or TLS errors generally belong to dependency availability; the RS can return 503 per contract, but **never expose the AS hostname, certificate serial, or credentials** in the response body. Internal logs must be sanitized and include a correlation request ID.

## 11. AS HTTP 429: rate limiting and overload

The AS may use 429 to throttle excessive introspection requests:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Cache-Control: no-store
~~~

### 11.1. Why does the AS get overloaded?

- The RS introspects every Bearer request without a bounded positive cache.
- Hundreds of pods cold-start simultaneously after deployment.
- A token's TTL expires and thousands of concurrent requests miss together: **cache stampede**.
- An attacker sends millions of random tokens causing an introspection flood.
- Each RS retries 3–5 times on AS 429: **retry storm**.
- A shared cache fails, causing the miss rate to spike abruptly.
- Gateway/AS DB replication or connection pools are congested.

### 11.2. Handling 429 safely

- Respect `Retry-After` per AS policy if valid, within the **remaining request budget**.
- Reduce concurrency/queue depth, rate-limit requests from clients, and protect AS caller quotas.
- Use **single-flight** for multiple concurrent requests with the same token in a cache instance.
- Apply jitter to avoid synchronized retry waves.
- If unable to verify, **do not create Authentication**.
- Do not mark a token `active:false` or revoked just because of 429.

### 11.3. When should the RS return 429 to the client?

Two situations:

1. The RS **actively enforces rate limiting on the client itself**; return 429 per the RS contract/quota.
2. The AS returns 429 due to overloaded internal dependencies; the RS may return 503 to indicate verification is temporarily unavailable, or 429 if the API contract intentionally signals upstream throttling.

Do not blindly copy `Retry-After` from the AS to clients if many users retrying together will congest the AS further. Distinguish **upstream AS quota** from **API caller quota**.

## 12. AS HTTP 500/502/503/504: backend and proxy failures

### 12.1. Distinguishing errors when the AS still returns HTTP

| AS status | Example | What the RS knows |
| --- | --- | --- |
| 500 | AS application exception | No verified token state yet |
| 502 | AS gateway cannot read upstream | No verified state yet |
| 503 | AS token store/replica unavailable | No verified state yet |
| 504 | AS gateway timeout | No verified state yet |

**Do not treat the status code as evidence of token state.** An AS 503 may be transient; the token may still be active or revoked. Verification policy is required before allowing access.

### 12.2. What risks does "temporary" fail-open cause?

Wrong:

~~~java
if (asStatus >= 500) {
    return principalFromRequestBodyOrPreviousUser();
}
~~~

This gives an attacker an opening precisely while the AS is failing. An outage can even be **deliberately induced** via high-volume random tokens, followed by using expired/revoked tokens in fail-open mode.

### 12.3. AS health is not token validation

An AS health endpoint returning 200 does not prove any specific token is authorized. Likewise, the token-state store may be partitioned and returning stale data while the AS process looks healthy. Measure **introspection success by caller/context**, token revocation lag, and quorum/replication consistency.

### 12.4. Region failover

When AS region A returns 503, RS failover to region B must ensure:

- Region B is a trusted AS endpoint with the same issuer/registration/policy or configured as accepted.
- Credential/cert and DNS pinning policies are valid.
- The token store/revocation state is synced within SLO.
- Never send raw tokens or RS secrets to a URL taken from a header/request.
- Never switch to another tenant's AS and accept `active:true` with the wrong issuer/audience.

Failover only restores availability while **trust and consistency** remain valid; there is no "fall back to any AS returning 200."

### 12.5. 400/404 are usually integration bugs, not random outages

An AS 400 may come from a form body missing `token`, wrong encoding, unsupported `token_type_hint`, or a payload violating policy; 404 may occur because the RS called the wrong `/introspect` path/realm. Retrying indefinitely will not help. Log sanitized request shape, verify AS discovery/config, and regression-test the endpoint path; never dump raw form bodies containing access tokens.

## 13. Malformed response schema: HTTP 200 does not guarantee the token was checked

During an AS version upgrade or a reverse proxy error, the RS can receive HTTP 200 with JSON that violates the contract. This is not a rare exception in distributed systems.

### 13.1. Malformed schema examples

~~~json
{"active": true, "aud": 42, "exp": "tomorrow"}
~~~

~~~json
{"active": true, "aud": ["https://api.example.com/payments"]}
~~~

~~~json
{"active": true, "scope": ["orders.read", "orders.write"]}
~~~

These three responses must be evaluated against the **AS–RS contract**:

- `aud=42` is invalid if the contract requires String/Array<String>.
- `exp="tomorrow"` is invalid if the contract requires NumericDate or `Instant` after normalization.
- `aud=Payments` is invalid for Orders even though the token is active.
- `scope` in RFC 7662 is a space-delimited String; an AS extension may use an array, but it needs an explicit converter. Never blindly treat arbitrary arrays/objects as trusted authorities.

### 13.2. Anti-coercion parser

Wrong:

~~~java
boolean active = Boolean.parseBoolean(String.valueOf(json.get("active")));
String audience = json.get("aud").toString();
if (audience.contains("orders")) allow();
~~~

The second part could let `orders-admin` or an attacker-controlled substring through. Use strict type checks and exact membership:

~~~text
active must be JSON Boolean true
aud must be String or homogeneous String array by contract
expectedAudience must match an element exactly
iss must match configured trusted issuer
exp must be a valid time in the future when required
~~~

### 13.3. Null, missing, and extension claims

If `tenant_id`, `roles`, or `cnf` are not mandatory for all token types, the RS must define **which profile** requires them. Do not accept a DPoP-bound token as plain Bearer simply because the `cnf` converter does not recognize it. With opaque tokens, the RS cannot read claims from the token string itself to "fill in" missing JSON.

### 13.4. AS returns HTML/redirect

If an AS gateway redirects the RS to an HTML login page, the introspector must not follow redirects to an unapproved origin and send Basic credentials/tokens. An HTML 200 response must also never be coerced into active by the parser. Introspection is **server-to-server backchannel**, not a browser login flow.

### 13.5. Response body limits

A malfunctioning AS or proxy may return a huge response, deeply nested JSON, or duplicate keys. The HTTP client needs max response size, JSON depth, content type, and memory limits. If the parser encounters duplicate `active` keys, strict semantics per library/contract are required; avoid unreviewed "last wins" behavior.

## 14. Positive introspection cache during AS errors: a conditional exception

Caching can reduce AS QPS and let the RS serve **some** requests during an AS outage, but only for token decisions **already verified earlier and not yet expired**.

### 14.1. Difference between cache hit and cache miss

~~~text
t0: RS introspects T1 -> active=true, aud=Orders, exp future.
t1: RS stores verified principal with hard TTL=10 seconds.
t2: AS outage begins.
t3: T1 request, cache entry still within hard TTL:
    may use under approved security policy.
t4: New token T2, cache MISS:
    cannot verify -> fail closed.
t5: T1 cache entry passes hard TTL:
    cannot reuse, even if AS remains down.
~~~

**Do not create a principal for T2 just because T1 was valid**, and do not apply a cached principal to another user's request.

### 14.2. Absolute TTL

RFC 7662 states that if an introspection response includes `exp`, the RS **MUST NOT cache the response past that time**. A policy formula:

\[
TTL_{\mathrm{effective}}
=\max(0,\min(TTL_{\mathrm{policy}},exp-now-\delta)).
\]

Where `δ` is a clock/latency safety margin and `TTL_policy` is the risk/SLO limit.

~~~text
policy positive TTL = 15s
token exp - now     = 8s
clock margin        = 2s
effective TTL       = 6s
~~~

Do not use sliding expiration that extends lifetime on every cache hit. Do not cache responses missing `exp` indefinitely; if the AS contract requires `exp` and it is missing, reject/alert.

### 14.3. Cache must include context

~~~text
cache key = (
  trusted AS issuer,
  authenticated RS introspection caller,
  expected audience,
  trusted tenant or policy context when applicable,
  token validation policy version,
  HMAC_SHA256(fingerprint_key, raw_token)
)
~~~

Do not use raw tokens as Redis keys, log fields, or metric labels. If Orders caches T1 as active, Payments must not reuse that cached decision because AS caller/audience can yield different responses.

### 14.4. Revocation SLO is a security limit, not just a cache TTL

~~~text
10:00:00  AS confirms active T1, RS caches until 10:00:10.
10:00:03  Security admin revokes T1.
10:00:04  AS fresh introspection returns active=false.
10:00:08  RS still has positive cached entry T1.
10:00:10  Entry expires, RS re-introspects -> inactive.
~~~

If policy requires revocations to be visible in under 2 seconds, a 10-second TTL **fails compliance** unless sufficiently reliable invalidation/fresh validation exists. For Payments refunds, admin permission changes, or high-risk exports, caching may be disabled or given a very short TTL based on risk assessment.

### 14.5. Negative cache and upstream errors

| Result | How to cache? |
| --- | --- |
| Validated `active:true` | May positively cache within hard TTL |
| Validated `active:false` | May negatively cache very briefly if needed and bounded, depending on threat model |
| AS HTTP 401 `invalid_client` | **Do not** cache as inactive |
| AS 403 caller forbidden | **Do not** cache as inactive |
| AS 429/5xx/timeout/TLS | **Do not** cache as inactive |
| HTTP 200 schema malformed | **Do not** cache as valid or inactive |
| Valid token but wrong RS policy audience | Reject, do not positively cache for that context |

A million distinct fake tokens reduce negative cache hit ratio near zero and can cause memory/AS DoS. Rate-limiting and AS-side protections are necessary; negative caching does not replace abuse controls.

### 14.6. "Stale-if-error" is not safe by default

HTTP caches often have stale-while-revalidate/stale-if-error concepts. **Do not automatically apply this mechanism to cached authentication decisions.** Using a principal past hard TTL after an AS outage allows revoked/expired tokens to keep acting. If an organization defines a special policy, it needs explicit risk approval, a hard upper bound, and tests; it must never silently exceed RFC 7662 `exp`.

## 15. Resilience: timeout, backoff, circuit breaker, bulkhead

RS resilience should curb cascading failures without bypassing authentication.

### 15.1. Retry matrix by error type

| Error | Retry same request? | Reason |
| --- | --- | --- |
| AS 200 `active:false` | **No** | Negative decision; retrying does not turn it active |
| AS 200 valid active | Not needed | Already have decision |
| AS 400 malformed request | **No** | Integration needs fixing |
| AS 401 invalid RS caller credential | **No** unless just rotated with a recovery policy | Same wrong secret stays wrong |
| AS 403 caller forbidden | **No** | Policy/registration fix needed |
| AS 429 | Possibly after `Retry-After` within budget | Respect overload limits |
| AS 500/502/503/504 | Possibly bounded retry if transient | Avoid multiplying request storms |
| DNS/network reset | Possibly bounded retry | Preserve budget |
| TLS trust/hostname error | **No** | Security configuration error |
| HTTP 200 schema error | **No** automatically | Retries may mask bugs; alert contract |
| AS gateway redirect to unknown origin | **No** | Do not leak RS credentials |

### 15.2. Bounded retries and overall deadline

A policy example:

~~~text
request deadline: 300ms
AS introspection budget: 150ms
attempt #1: connect <= 30ms, response <= 90ms
if transient failure and budget remains:
    one retry with small jitter
else:
    fail closed
~~~

Do not let `attempt_1 timeout + retry timeout` exceed the remaining API request deadline. Numbers are not fixed recommendations; measure actual AS p95/p99, network RTT, and client SLOs.

### 15.3. Jitter and thundering herd

If 1,000 pods all retry the AS after 1 second, the AS stays overloaded. Randomized exponential backoff:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
actualDelay = random(0, delay)
~~~

Choose retry counts/budgets by request type. Do not retry authentication 10 times just because an API client sends 10 parallel requests. Use per-AS/per-RS concurrency caps and rate limits.

### 15.4. Single-flight

One token T1 has hundreds of concurrent RS requests when cache TTL expires:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant K as Cache single-flight
    participant AS as Authorization Server
    A->>K: MISS T1
    K->>AS: Introspect T1
    B->>K: MISS T1
    Note over B,K: Await same in-flight request
    AS-->>K: Verified response
    K-->>A: Principal
    K-->>B: Principal
~~~

Single-flight in one process does **not** guarantee coordination across pods. With a distributed cache, account for eviction, lock expiry, crashes, and AS capacity. Loader error results must never be stored in the positive cache.

### 15.5. Circuit breaker does not grant access

A circuit breaker can prevent hammering the AS during an outage:

~~~text
CLOSED: send permitted introspection requests
OPEN: reject new introspection calls quickly
HALF_OPEN: allow bounded synthetic/fresh probes
~~~

When OPEN, **do not return active:true for cache misses**. If a still-valid positive cache entry exists, it may be used per freshness policy; otherwise fail closed with an external dependency error. When the breaker is HALF_OPEN, only probe via trusted caller credentials/AS endpoint; do not release all pending requests at once.

### 15.6. Bulkhead and graceful degradation

The RS can cap max concurrent AS calls, queue depth, and request rates. "Graceful degradation" in authentication does **not** mean granting access when unverified. You can degrade by:

- Rejecting new unverified requests.
- Temporarily pausing sensitive writes/exports/refunds.
- Using unexpired verified positive cache entries for policy-approved routes.
- Returning a brief availability message to the client without exposing internals.
- Recovering with rate limits to avoid retry bursts after AS restart.

## 16. Spring Security: place classification at the right layer

### 16.1. Servlet opaque resource server flow

~~~text
HTTP Authorization: Bearer <opaque>
  -> BearerTokenAuthenticationFilter
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector.introspect(String)
       -> Remote AS introspection
       -> mapped OAuth2AuthenticatedPrincipal
  -> authenticated BearerTokenAuthentication
  -> AuthorizationFilter / @PreAuthorize
  -> business method
~~~

**Place AS error detection near the HTTP introspection layer**: only there are the AS response status, TLS/network exceptions, parse errors, and authenticated caller known. Once an exception is collapsed by the framework into a generic authentication failure, mapping HTTP 503 vs 401 can lose that information.

### 16.2. Illustrative Spring Boot properties

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

# Application-specific policy; NOT automatic Spring Security properties.
app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
    introspection:
      connect-timeout: 200ms
      response-timeout: 800ms
      positive-cache-ttl: 10s
      negative-cache-ttl: 0s
~~~

The two timeouts above are custom examples and are **not** automatically bound by Spring Security to the introspection HTTP client. Code must read/bind custom properties and configure the actual HTTP client, retry/circuit breaker/cache. Secrets should come from a secret manager/environment, never committed to the repository.

### 16.3. Baseline configuration with a trusted introspector

~~~java
@Configuration
class ResourceServerSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(o ->
                o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Imports, the exact Spring Security version, fallback chains for other routes, and CSRF/CORS/session policies matching the real API are required. This filter chain only enforces scopes, **does not automatically generate HTTP 503 for AS errors**, and still needs issuer/audience validation + tenant ACL.

### 16.4. Do not catch every Exception and throw `BadOpaqueTokenException`

An anti-pattern:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    try {
        return remoteIntrospector.introspect(token);
    } catch (Exception ex) {
        throw new BadOpaqueTokenException("Invalid token");
    }
}
~~~

This **equates AS caller HTTP 401, timeouts, and malformed responses with an invalid token**, causing client refresh/login storms. It also destroys signals needed to alert SREs.

### 16.5. Internal domain outcome should have three states

Instead of `boolean isActive(token)`:

~~~java
enum IntrospectionOutcomeType {
    VERIFIED_ACTIVE,
    VERIFIED_INACTIVE,
    VERIFICATION_UNAVAILABLE
}

record VerificationFailure(
    String reasonCode,
    boolean retryable,
    Integer upstreamStatus) {}

// The HTTP adapter and framework translator must preserve the outcome.
~~~

This is an **illustrative data model**, not an existing Spring Security API. With `VERIFICATION_UNAVAILABLE`, the RS must deny/fail authentication or use an unexpired verified positive cache per policy; never create a principal.

### 16.6. Spring API versions and exception translation

Spring Security includes exceptions such as `BadOpaqueTokenException` and `OAuth2IntrospectionException` in the introspection flow, though versions/implementations and custom HTTP clients may differ in how they represent AS 401/429/5xx/timeouts.

An implementation strategy:

1. At the **HTTP client calling the AS**, classify upstream status/transport/schema before details are lost.
2. Decide `VerifiedActive`, `VerifiedInactive`, or `VerificationUnavailable(reason)`.
3. `OpaqueTokenIntrospector` returns a verified principal only on success.
4. Carry the exception/outcome type safely through `AuthenticationManager`/custom filter or failure handler.
5. Configure `AuthenticationEntryPoint`/`AuthenticationFailureHandler` per version to map invalid tokens to 401 and AS unavailable to 503.
6. **Run real HTTP integration tests**; never assume simply creating a custom exception will make Spring automatically return 503.

Never call `setStatus(503)` after the request has entered a controller or performed transaction side effects. Authentication must fail **before** business methods run.

## 17. Designing an error adapter with typed outcomes and HTTP mapping

A reliable backend should **preserve the distinction** between a verified token and being unable to verify due to AS failure. The pattern below is Java-style architecture (pseudocode close to Java syntax), not tied to exception constructors of a single Spring Security version.

### 17.1. IntrospectionGateway contract

~~~java
sealed interface VerificationResult {
    record Active(VerifiedTokenPrincipal principal)
        implements VerificationResult {}
    record Inactive()
        implements VerificationResult {}
    record Unavailable(
        FailureCode code,
        Integer upstreamStatus,
        boolean retryable)
        implements VerificationResult {}
}

enum FailureCode {
    CALLER_AUTH_FAILED,
    CALLER_FORBIDDEN,
    BAD_INTROSPECTION_REQUEST,
    RATE_LIMITED,
    UPSTREAM_5XX,
    TIMEOUT,
    NETWORK,
    TLS_TRUST,
    MALFORMED_RESPONSE
}

interface IntrospectionGateway {
    VerificationResult verify(
        String rawAccessToken,
        TrustedResourceServerContext context);
}
~~~

`VerifiedTokenPrincipal` and `TrustedResourceServerContext` are types **the application must build/validate**, not Spring built-ins. Distinguish `Inactive` from `Unavailable` and never return `null` for either.

### 17.2. Mapping upstream status at the HTTP boundary

~~~text
POST trusted AS /introspect with authenticated RS caller
    HTTP 200 with active Boolean false
        => Inactive

    HTTP 200 with active Boolean true,
    expected issuer/audience/exp/schema PASS
        => Active(verified principal)

    HTTP 200 with active true but wrong aud/iss/exp
        => Inactive or token-policy rejection at this RS

    HTTP 200 malformed / missing active
        => Unavailable(MALFORMED_RESPONSE, 200, false)

    HTTP 400
        => Unavailable(BAD_INTROSPECTION_REQUEST, 400, false)

    HTTP 401
        => Unavailable(CALLER_AUTH_FAILED, 401, false)

    HTTP 403
        => Unavailable(CALLER_FORBIDDEN, 403, false)

    HTTP 429
        => Unavailable(RATE_LIMITED, 429, true)

    HTTP 500..599
        => Unavailable(UPSTREAM_5XX, status, true within budget)

    DNS/connect/response timeout
        => Unavailable(TIMEOUT or NETWORK, null, conditional retry)

    TLS certificate/hostname failure
        => Unavailable(TLS_TRUST, null, false)
~~~

**Important:** The HTTP client may receive exceptions without a status (EOF, truncated chunk, malformed transfer encoding). The parser must not treat those failures as token inactive or active.

### 17.3. Translating typed outcomes to authentication

~~~text
if result is Active:
    return checked OAuth2AuthenticatedPrincipal

if result is Inactive:
    raise/return token-invalid outcome, mapped to 401 by RS

if result is Unavailable:
    no Authentication is created
    propagate safe dependency-failure classification
    map to external 5xx through configured RS error path
~~~

The Spring `OpaqueTokenIntrospector` interface returns a principal or throws an exception; it does not directly return the record shown in the example. A real adapter must implement exception transport/handlers appropriate for the running Spring API. **Never include the raw access token in `Exception.getMessage()`** when recording `FailureCode`.

### 17.4. RS internal errors may not be AS errors

A NullPointerException in an authority mapper, invalid Spring bean wiring, or an exhausted local thread pool can happen before or after AS HTTP 200. Classify `RS_INTERNAL_ERROR`/local exhaustion separately; do not label it "AS is down" without evidence. If the verification result is not sufficiently trustworthy, still fail closed.

### 17.5. Keep API responses stable despite AS failover

API clients do not need to know whether the AS is currently in region A or B. Maintain a consistent external error contract and request correlation ID, while internal logs carry `upstream_error_class`, region, caller registration, and retry budget.

## 18. Test separately at three layers: parser, RS HTTP, and AS integration

### 18.1. Unit tests for the classifier

A test table for the parser/gateway:

| AS stub input | Expected internal result |
| --- | --- |
| `200 {"active":true,...}` valid schema and RS policy | `Active` |
| `200 {"active":false}` | `Inactive` |
| `200 {"active":"false"}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {"active":"true"}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {"active":null}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {"active":true,"aud":42}` | Policy/schema reject, never active |
| `200 {"active":true,"exp":"tomorrow"}` | Policy/schema reject, never active |
| `200 {"active":true,"aud":Payments}` at Orders | Token policy invalid |
| `400 {"error":"invalid_request"}` | `BAD_INTROSPECTION_REQUEST` |
| `401 {"error":"invalid_client"}` | `CALLER_AUTH_FAILED` |
| `403` | `CALLER_FORBIDDEN` |
| `429` | `RATE_LIMITED` |
| `500/502/503/504` | `UPSTREAM_5XX` |
| DNS/connect timeout | `NETWORK/TIMEOUT` |
| TLS certificate error | `TLS_TRUST` |
| HTML 200/JSON parse error | `MALFORMED_RESPONSE` |

Use a mock HTTP server and test AS caller credentials; real tokens are not needed.

### 18.2. HTTP integration with the Spring Security chain

A test harness:

~~~text
@SpringBootTest + @AutoConfigureMockMvc
  -> actual BearerTokenAuthenticationFilter
  -> configured OpaqueTokenIntrospector
  -> WireMock/MockWebServer AS introspection
  -> AuthenticationFailureHandler/EntryPoint mapping
  -> controller & business side-effect spies
~~~

Tests should verify:

- The AS received authenticated form introspection at the right endpoint.
- Token `active:false` returns 401 to the client.
- Upstream AS 401 is not turned into user `invalid_token` if the contract distinguishes 503.
- AS HTTP 429/5xx/timeout never returns 200.
- When the RS cannot verify, the controller/service does not execute.
- No DB mutations, queue events, or payments/refunds occur.
- No RS Basic secrets, raw tokens, or introspection responses leak in body/logs.
- Correct `WWW-Authenticate` per the external 401/403 contract.

### 18.3. HTTP test skeleton

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class IntrospectionErrorSemanticsIT {

    @Autowired MockMvc mvc;

    @Test
    void wrongTokenMustNotReachController() throws Exception {
        // Mock AS configured: synthetic-inactive -> HTTP 200 active=false.
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer synthetic-inactive"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void callerCredentialFailureMustNotReportInvalidUserToken()
            throws Exception {
        // Mock AS configured to return HTTP 401 for RS caller auth.
        // Custom RS error mapping is required for this expectation.
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer synthetic-active"))
            .andExpect(status().isServiceUnavailable());
    }

    @Test
    void activeTokenWithoutWriteScopeGetsForbidden()
            throws Exception {
        // Mock AS: active=true, aud=Orders, scope=orders.read, exp=future.
        mvc.perform(post("/api/orders")
                .header("Authorization", "Bearer synthetic-readonly")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"S1\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }
}
~~~

This is a **test skeleton**, not a standalone runnable Java class: it requires imports, mock AS fixtures, an actual controller, a SecurityFilterChain, and custom 503 error translation. Results differ if endpoint policy uses another 404/503; test against the **chosen and documented contract**.

### 18.4. Pitfall of `@WithMockUser`

If a test uses:

~~~java
@WithMockUser(roles = "ADMIN")
~~~

the HTTP test can bypass opaque token introspection, Active/Inactive handling, and caller credentials. It is useful for testing method authorization in isolation, but **does not prove AS error semantics**. For full integration tests, send a Bearer token through the filter and let a mock AS return real HTTP responses.

### 18.5. AS failure when cache is already warm

~~~text
Given:
  RS previously verified T1 active and cached to t=10s.
  AS becomes unavailable at t=3s.

When:
  T1 request at t=7s (cache valid)
Then:
  May authenticate only if approved cache policy permits.

When:
  T1 request at t=11s (expired entry)
Then:
  Must not use stale principal; dependency error/fail closed.

When:
  T2 (never verified) arrives at t=7s
Then:
  Must not derive T2 permission from T1; fail closed.
~~~

With Caffeine/Redis, test TTL using a fake clock/ticker and hard expiry, not just `Thread.sleep`. If policy differs between GET Orders and POST Refund, test each risk class separately.

### 18.6. Revocation race

~~~text
1. RS starts introspection T1, AS replica returns active=true later.
2. Security admin revokes T1; invalidation event delivered.
3. RS invalidates T1 cache.
4. Old active=true response arrives after event.
5. RS must not resurrect cached active=true from old response.
~~~

When using event-driven invalidation, generation/version fencing or solid revalidation design is needed. A custom cache that merely calls `cache.invalidate(key)` **does not automatically solve** this race.

## 19. Essential failure injection tests

### 19.1. Faults at the AS HTTP boundary

Inject faults (in an approved staging/sandbox environment) with a mock AS/proxy:

~~~text
200 active=false
200 missing active
200 malformed JSON
200 active=true wrong issuer or audience
400 invalid_request
401 invalid_client
403 forbidden caller
429 Retry-After
500, 502, 503, 504
connection reset before response
TLS cert failure
DNS failure
connect timeout
read timeout
slow response > request deadline
HTML login redirect
oversized JSON body
~~~

**Do not intentionally trigger a production AS outage** to test resilience without change/incident approval.

### 19.2. Faults at the cache

- Local cache miss; Redis down.
- Shared cache returns wrong-version/wrong-audience entry.
- Entry too old/past `exp`.
- Token fingerprint HMAC key rotated.
- Stampede of 1,000 callers with the same token.
- One-time invalidation event lost, delayed, duplicated, or out-of-order.
- Stale AS replica after revocation.

A cache failure is never a reason to return a fake `active:true`. When no valid trusted cache result exists, go to the AS or fail closed.

### 19.3. Faults in client/token acquisition

- OAuth authorization code expired/used twice.
- Refresh token rotated but response lost.
- Client registration disabled.
- Token endpoint HTTP 401 `invalid_client`.
- Consent `access_denied` at authorization endpoint.
- AS `temporarily_unavailable`.
- Client retries code exchange without idempotency/reuse safeguards.

These are **AS token issuance/grant** errors requiring client-facing OAuth protocol handling; do not mix them with RS introspection decisions.

### 19.4. Faults at the business layer

Even when returning the right 401/403/503, the request **must never**:

- Record a payment charge/refund.
- Create an unauthorized order.
- Enqueue an event or export job.
- Issue signed URLs, emails, or webhooks.
- Read/return another tenant's data.

These are security acceptance criteria, not merely HTTP status codes.

## 20. Error semantics across multiple Resource Servers, tenants, and sender binding

### 20.1. Same AS, multiple RS callers

~~~text
AS issuer: https://auth.example.com

Orders RS:
  introspection caller = orders-rs
  expected audience = Orders

Payments RS:
  introspection caller = payments-rs
  expected audience = Payments
~~~

If the Orders credential expires, Payments may continue working. Monitor AS caller authentication **per RS**, rather than treating the entire issuer as down. An Orders introspection cache must never "save" Payments by reusing Orders positive metadata; keys must be partitioned by issuer/caller/audience/policy.

### 20.2. Audience mismatch differs from AS error

The AS returns `active:true`, `aud=Orders`. A request to Payments must be rejected by token-level policy, **not called an AS outage**. If a caller-aware AS returns `active:false` to Payments, the RS rejects per the result without assuming the AS is failing.

### 20.3. Unverifiable tenant/role policy

Token active and aud match, yet the **membership DB or policy engine is unavailable**:

~~~text
Token authentication: verified.
Tenant authorization: unknown because membership source unavailable.
Protected business action: deny/fail closed, perhaps 503 by contract.
~~~

Never pick a default tenant or global role just because the AS token is active. Nor should you return `invalid_token` when the token is actually valid and the tenant membership service is down.

### 20.4. DPoP sender-constrained tokens

With DPoP (RFC 9449), the AS response may contain:

~~~json
{
  "active": true,
  "cnf": {"jkt": "client-key-thumbprint"}
}
~~~

For the request to be accepted, the RS must still verify the DPoP proof signature, `htu`, `htm`, `iat`, `jti`, `ath`, and nonce/replay requirements per profile. If the AS times out while cached token state is still valid, **do not skip per-request proof checks**.

### 20.5. mTLS-bound tokens

With RFC 8705, `cnf.x5t#S256` can bind a token to a client certificate. AS availability has nothing to do with the RS's duty to compare the request's certificate binding. Watch out for gateway TLS termination, spoofed headers, and peer identity propagation.

### 20.6. JWT versus opaque during an AS outage

| Condition | Opaque introspection model | JWT offline verification model |
| --- | --- | --- |
| AS temporarily unavailable | New uncached tokens cannot be verified | RS can verify JWT offline if cached keys/trust remain valid |
| Issuer/audience/scope | RS validates verified introspection metadata | RS validates JWT signature/claims then policy |
| Revocation | Fresh AS state can reflect inactive; cache stale window | Offline JWT struggles to learn revocation before expiry without extra mechanisms |
| Key/cache | Cache positive token decision with hard TTL | JWT signature key/JWKS cache, distinct from token decision cache |
| Fail-open risk | Using stale/unverified principal | Accepting unsigned/wrong-key/wrong-aud JWT |

A JWT access token can still be introspected; the two approaches are not mutually exclusive. Do not switch to offline JWT just because of an AS outage without evaluating issuer/key management/revocation/SLOs, and never parse an opaque token as a JWT.

## 21. Observability: detect an AS outage accurately instead of guessing token revoked

A system measuring only `api_401_total` cannot tell apart an invalid token, wrong RS introspection secret, AS network timeout, or application policy bug.

### 21.1. Illustrative structured audit

~~~json
{
  "event": "oauth.introspection_failure",
  "service": "orders-api",
  "as_id": "commerce-as",
  "caller_id": "orders-rs-introspection",
  "result": "UNAVAILABLE",
  "failure_code": "AS_CALLER_AUTH_FAILED",
  "upstream_status": 401,
  "request_id": "req-91",
  "policy_version": "orders-token-policy-v7"
}
~~~

Fields are examples. Logs should contain only **non-sensitive service/caller configuration identifiers** and reason codes—never raw user tokens, Basic secrets, cookies, DPoP proofs, introspection responses, or full PII.

### 21.2. Suggested metrics

| Metric | Question answered |
| --- | --- |
| `introspection_attempts_total{rs,as}` | How often does each RS call the AS? |
| `introspection_results_total{rs,result}` | Are active/inactive/unknown separated? |
| `introspection_upstream_status_total{rs,status}` | On which RS are AS 401/403/429/5xx rising? |
| `introspection_latency_seconds{rs,as}` | What are AS p50/p95/p99? |
| `introspection_timeouts_total{rs,stage}` | Connect vs read timeout? |
| `introspection_tls_errors_total{rs}` | Truststore/cert rotation errors? |
| `introspection_schema_errors_total{rs}` | AS version/schema mismatch? |
| `introspection_caller_auth_failures_total{rs}` | RS client secret/cert expired? |
| `introspection_retry_attempts_total{rs,reason}` | Retry storm? |
| `introspection_circuit_open_total{rs}` | When did the circuit breaker open? |
| `introspection_singleflight_waiters{rs}` | Is a cache stampede occurring? |
| `introspection_cache_hits_total{rs}` | Is cache helping availability/QPS? |
| `introspection_cache_hard_expiry_rejects_total{rs}` | Were stale principals rejected? |
| `revocation_visibility_lag_seconds{rs}` | Is revocation propagation meeting SLO? |
| `resource_server_dependency_503_total{rs}` | How many clients are impacted? |
| `oauth_client_refresh_errors_total{flow,error}` | Client login/refresh storm? |

These are **suggested** metric names, not all built into Spring Security. Labels should only use service/AS category/reason/status; never use raw tokens, subjects, emails, tenant IDs, or per-token fingerprints as labels to avoid PII and cardinality explosion.

### 21.3. AS health is only one indicator

Probes:

~~~text
AS liveness: process up
AS readiness: token DB/policy dependencies accessible
AS caller auth: introspection credentials accepted?
AS token-state consistency: revoked token returns inactive across replicas?
RS authn integration: synthetic valid/invalid tokens handled correctly?
~~~

Never use production user tokens in health checks. If integrated probes are needed, create low-privilege synthetic registrations/tokens in an approved environment with restricted logs/retention.

### 21.4. Distinguishing warnings from incidents

| Symptom | First interpretation to verify |
| --- | --- |
| All AS callers simultaneously 503 | AS/global network/store issue |
| Only Orders RS gets upstream 401 | Orders credential/config rotation |
| Only Payments RS gets `active:false` | Audience/caller policy or token population |
| High cache hit ratio but continuous AS 401 on misses | Cached state masking credential outage |
| 429 rising along with AS QPS and RPS | Stampede/retry storm/invalid-token flood |
| Revoked token still gets 200 after a few seconds | Cache TTL/invalidation/AS replication |
| Many downstream `invalid_token` after AS deploy | Possible schema/caller auth mis-mapped as invalid token |
| Login/refresh rate rising while AS caller error remains 401 | Client retry storm from wrong RS error mapping |

Do not rush to conclude user accounts are compromised or tokens were revoked en masse without classified evidence.

### 21.5. Client-facing correlation ID

A 503 response can include a `requestId` so helpdesk/SRE can trace safely. Do not let customers use a request ID to read other users' logs/metadata. Limit trace attributes and scrub `Authorization`/form `token`.

## 22. Case study: one AS serving Orders, Payments, and Reports

### 22.1. Context

Simulated system:

~~~text
Commerce AS
  issuer: https://auth.example.com
  introspection endpoint: /oauth2/introspect
  token state DB + read replicas

Orders RS
  caller: orders-rs-introspection
  expected audience: Orders
  scope: orders.read/orders.write
  positive cache: max 10s, subject to exp and policy

Payments RS
  caller: payments-rs-introspection
  expected audience: Payments
  scope: payments.read/payments.charge
  sensitive actions: fresh state / no-cache policy

Reports RS
  caller: reports-rs-introspection
  expected audience: Reports
  export job queue and signed files
~~~

`T_orders` is an opaque access token for Orders, unexpired and issued by the AS to `user-42`. All tokens/paths/timestamps below are simulated data.

### A. T_orders active, Orders read request

AS returns:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Orders checks issuer/aud/exp/scope; then business ACL checks the order ID. It may return 200 if all conditions pass. **A healthy AS + active does not automatically authorize every order.**

### B. AS returns `active:false` for T_orders

HTTP 200 with `{"active":false}`. Orders creates no Authentication; returns 401 `invalid_token` per contract. Do not assert "token revoked" in the error body, since the AS can return inactive for unknown/expired/wrong caller.

### C. Orders introspection secret is rotated

The RS still uses the old secret, so the AS returns 401 `invalid_client`. `T_orders` may still be active. Orders must fail closed; custom error mapping can return 503 and alert on AS caller secret, without telling the user to log in again.

### D. Payments credential remains valid

Orders caller gets 401 while Payments caller continues introspecting normally. Do not raise `AS_DOWN_ALL` if the failure affects only one RS client. Monitor per caller/region; do not use the Payments secret to introspect for Orders to bypass permissions.

### E. AS returns 403 for the Reports caller

Reports' registration had its introspection privilege reduced. This is an **RS→AS** permission error, not proof the user lacks `reports.export`. Reports must not export the file, alerts on registration/policy drift, and must not assign `insufficient_scope` to the user based solely on upstream 403.

### F. AS returns 429 when many pods start up

A rolling deployment spins up 100 cold-cache pods that all introspect tokens simultaneously. The AS returns 429. SRE reduces rollout concurrency, uses single-flight, bounded retries, and AS quotas; never bypasses tokens to cut load.

### G. AS connect timeout

A new Orders token is uncached. The RS cannot verify it; fail closed and return dependency unavailable per API contract. Do not parse opaque strings to guess issuer/tenant.

### H. AS timeout after T_orders was cached

A verified `active:true` cache entry still has 4 seconds left in hard TTL, matching issuer/audience/context. Orders GET may use it per policy while still checking business ACL. After hard expiry, that same token must be rejected if the AS has not recovered.

### I. T_orders is revoked right during an AS outage

Orders' cache still has 7 seconds remaining when the AS revokes the token; the revocation event has not reached the RS yet. The token may still be accepted during the stale window if policy permits. Measure revocation SLO and use no-cache/short TTL or event invalidation for high-risk actions.

### J. T_orders sent to Payments

The AS returns active=true but `aud=Orders`, while Payments expects `aud=Payments`. Payments returns 401 wrong audience, not an AS outage. If a caller-aware AS returns inactive to Payments, Payments must also reject.

### K. Payments token matches audience but lacks charge scope

AS returns active=true, `aud=Payments`, `scope=payments.read`. POST charge requires `payments.charge`, so it returns 403. Do not trigger refresh/login just for missing scope; this is an authorization policy issue.

### L. AS returns 200 with an HTML login form

A reverse proxy redirects introspection requests to a login page. The RS receives HTML 200 and must treat it as a malformed protocol response; never parse a "logged in" string as active. Check gateway rules and never follow redirects to external origins.

### M. AS response contains `"active":"true"`

After an AS upgrade, the serializer changes Boolean to String. A strict parser grants no principal and alerts on contract regression. Never patch this with `Boolean.parseBoolean` on an untrusted schema without an AS–RS migration plan.

### N. AS response `active:true` with wrong `aud`

The AS default audience changed to Payments, yet Orders still receives tokens from an old client. The RS must reject even though the AS is healthy; fix resource registration/issuance policy and regression tests instead of disabling the audience validator.

### O. AS 503 while one replica stays healthy

Failover to replica B is only safe if issuer, AS credentials, tenant policy, and token state consistency meet requirements. Never load-balance to an untrusted AS sharing a spoofed hostname.

### P. AS read replica returns stale `active:true`

The token was revoked on primary, but the replica has not synced yet. The RS may cache the stale result for a few more seconds. This is a **consistency bug**, not a network error; test revocation propagation across replicas and policy-bound caches.

### Q. Payment refund in progress when AS fails

Never let a refund complete before authentication is decided. If the request is not yet verified, never record a charge/refund or publish an event. If an AS failure occurs **after** a transaction already committed, HTTP retries require an idempotency key/transaction state; do not blindly repeat payments.

### R. Report export returns 202 but worker gets wrong tenant

Reports API may return 202 and queue a job; if the token is unverified due to an AS outage, never enqueue the export. Even if verified, the worker must still check authorized tenant/job scope and signed file access; a successful HTTP status alone does not prove downstream isolation.

### S. T1 cache key uses raw token only

Shared Redis keys by T1 across Orders and Payments, causing Payments to see an active principal from Orders. Fix the key context with issuer/RS caller/audience/policy and HMAC token fingerprint; never use raw bearer tokens as keys.

### T. DPoP-bound token cached but proof is wrong

The RS has a positive cached `active:true` for a token bound to `cnf.jkt`. A new request without proof or signed with another key must be rejected, even during an AS outage and cache hit.

### U. AS 429 and client retries in bursts

The API returns `invalid_token` for upstream 429, so the mobile app keeps refreshing tokens. The AS token endpoint gets overloaded too. Fix external dependency error mapping, client backoff, budgets, and run load/fault-injection experiments.

### V. AS client secret fails in one region only

Orders region A received secret S2 while region B still has S1. Before cache TTL expires, B sees many successes; afterward, B gets upstream 401. Cache-miss alerts/synthetic probes must run per region; never treat global hit ratio as health.

### W. Client Credentials grant at token endpoint gets 401

The Orders workload requests a token for Inventory, and the AS returns `invalid_client`. This is a **client issuance credential failure**, not an Inventory RS introspection error. Inventory must never accept an old Orders token with the wrong audience just to rescue the workflow.

### X. OAuth refresh response lost

The client sends refresh, the AS rotates the grant, and the response is lost. Retrying the old refresh may be treated as reuse by the AS depending on policy. Handle grant state/retry rules properly; never label all such cases as "AS revoked user's access token" and never leak refresh tokens into logs.

### Y. TLS hostname mismatch when calling introspection

The RS must not disable hostname verification because "production AS has a certificate error." A MITM can spoof `active:true` or steal tokens/secrets; fail closed and perform controlled alert/truststore rotation.

### Z. Attacker floods unknown tokens

Many random tokens spike AS QPS; negative caching does not help without repetition. Use rate limiting, AS quotas, bounded concurrency, monitoring, and WAF/abuse controls; **never turn on fail-open** during a DoS.

### 22.2. Case study summary

| Symptom | Correct conclusion |
| --- | --- |
| `active:false` with HTTP 200 | Negative token decision |
| AS 401/403 for caller | RS↔AS credential/policy issue |
| AS 429 | Rate limiting; bounded retry |
| AS 5xx/timeout/TLS | Unknown token state; fail closed |
| AS 200 malformed | Schema/protocol failure |
| Active token wrong aud/issuer/time | Token invalid at RS |
| Active token lacks scope | Authorization deny |
| Active token valid but wrong tenant ACL | Business deny |
| Positive cache within hard TTL | Usable per risk policy |
| Positive cache past hard TTL | Must not keep using during outage |
| Payment/write transaction failed | Requires authn-before-side-effect and idempotency |
| Refresh/token issuance error | Follows grant/client semantics, not introspection |

## 23. Authorization Server error test matrix

The matrix is divided into groups so every test can assert **HTTP outcome**, **internal failure classification**, and **no protected side effects**. All token IDs in examples must be synthetic; never use real credentials.

| ID | Group | Input / fault injection | Expectation |
| --- | --- | --- | --- |
| E01 | Positive | AS 200 `active:true`, valid aud/iss/exp/scope | Authn + authorization per policy |
| E02 | Negative | AS 200 `active:false` | 401 invalid_token, no principal |
| E03 | Negative | AS 200 `active:false` for unknown token | Do not publicly distinguish unknown from revoked |
| E04 | Negative | AS 200 `active:false` for revoked token | No principal/business action |
| E05 | Schema | AS 200 `{"active":"true"}` | Reject malformed Boolean |
| E06 | Schema | AS 200 `{"active":"false"}` | Do not treat as valid inactive token |
| E07 | Schema | AS 200 `{"active":null}` | No principal, protocol error |
| E08 | Schema | AS 200 `{}` | No principal, protocol error |
| E09 | Schema | AS 200 invalid JSON | Parser fails closed |
| E10 | Schema | AS 200 HTML login | No Authentication, no redirect credential leak |
| E11 | Schema | AS 200 missing required aud | Reject under explicit-aud contract |
| E12 | Schema | AS 200 aud Number/Object | Reject wrong schema |
| E13 | Schema | AS 200 exp string `"tomorrow"` | Reject wrong time type |
| E14 | Schema | AS 200 scope wrong type | No unintended authorities |
| E15 | Schema | AS 200 duplicate active keys | Strict/contract behavior; never allow by ambiguity |
| E16 | Schema | AS 200 huge JSON body | Size/depth bound, fail closed |
| E17 | Token policy | `active:true` but aud Payments at Orders | Token-level reject |
| E18 | Token policy | `active:true` but issuer untrusted | Token-level reject |
| E19 | Token policy | `active:true` with exp=now | Expired reject |
| E20 | Token policy | `active:true` with exp before now | Expired reject |
| E21 | Token policy | `active:true` with nbf future | Not-yet-active reject |
| E22 | Token policy | `active:true` with missing required exp | Fail closed |
| E23 | Token policy | `active:true` with aud wildcard not approved | Reject |
| E24 | Token policy | aud substring collision | Exact audience equality |
| E25 | Scope | Active Orders token lacks orders.read | 403 insufficient_scope |
| E26 | Scope | Active read token used for POST write | 403, no mutation |
| E27 | ACL | Active/write token targets other tenant | 403/404, no data |
| E28 | ACL | Active/write token targets other user's object | Deny business ACL |
| E29 | Caller auth | AS 401 invalid RS Basic secret | AS_CALLER_AUTH_FAILED, not invalid user token |
| E30 | Caller auth | AS 401 after secret rotation | Alert correct RS pod/region |
| E31 | Caller auth | Wrong RS introspection client ID | Fail closed, no silent fallback |
| E32 | Caller auth | AS rejects mTLS client certificate | Fail closed, no bypass TLS |
| E33 | Caller auth | AS 401 stale client secret and valid user token | No refresh/login storm |
| E34 | Caller auth | One RS 401, other RS succeeds | Metrics separate caller identities |
| E35 | Caller policy | AS 403 caller forbidden | Caller policy issue, fail closed |
| E36 | Caller policy | AS caller-aware `active:false` for other audience | Negative decision, privacy preserved |
| E37 | AS request | AS 400 missing form token | Integration error, no retry storm |
| E38 | AS request | AS 400 bad content type | Fix integration, no token decision |
| E39 | AS request | AS 404 wrong introspection path | Fail closed + configuration alert |
| E40 | AS request | AS redirect to external login origin | No credential forwarding |
| E41 | Rate | AS 429 without Retry-After | Bounded backoff; unknown token state |
| E42 | Rate | AS 429 with valid Retry-After | Respect within request budget |
| E43 | Rate | AS 429 with invalid/huge Retry-After | Cap/ignore safely |
| E44 | Rate | AS 429 persistent after retries | Stop; fail closed |
| E45 | Rate | 1,000 concurrent same-token misses | Single-flight/bounded AS calls |
| E46 | Rate | 1M unique fake tokens | Cache memory/rate bounded |
| E47 | AS 5xx | AS 500 | No principal from unknown state |
| E48 | AS 5xx | AS 502 gateway | Fail closed, categorized |
| E49 | AS 5xx | AS 503 token DB down | Fail closed, alert dependency |
| E50 | AS 5xx | AS 504 gateway timeout | Fail closed, bounded retry |
| E51 | Transport | DNS failure | No principal, safe dependency error |
| E52 | Transport | Connect timeout | No principal, bounded retries |
| E53 | Transport | Read timeout | No principal, bounded retries |
| E54 | Transport | Connection reset mid-response | No partial-body allow |
| E55 | Transport | Truncated HTTP response | No partial-body allow |
| E56 | TLS | Certificate expired | TLS_TRUST, no trust-all workaround |
| E57 | TLS | Hostname mismatch | TLS_TRUST, no unsafe redirect |
| E58 | TLS | Untrusted CA | TLS_TRUST, fail closed |
| E59 | Deadline | AS response after API deadline | Cancel/deny; no late side effect |
| E60 | Deadline | Two retries exceed authn budget | Budget guard stops retries |
| E61 | Retry | AS 401 repeated with same credentials | No futile retry storm |
| E62 | Retry | AS 500 once then 200 active | Accept only freshly verified result |
| E63 | Retry | AS 500 once then 200 inactive | Deny token, not default active |
| E64 | Retry | AS 429 then persistent outage | Fail closed after bounded attempts |
| E65 | Circuit | Breaker OPEN on cache MISS | Fail closed |
| E66 | Circuit | Breaker HALF_OPEN | Limited probes, no allow-all |
| E67 | Cache | Verified positive T1 HIT within hard TTL | Allowed only per cache policy |
| E68 | Cache | New T2 during AS outage | No principal |
| E69 | Cache | Positive T1 past hard TTL | Cannot reuse stale |
| E70 | Cache | Cache TTL would exceed token exp | Clip TTL to exp-margin |
| E71 | Cache | Cache HIT with wrong RS audience | Reject/correct partition |
| E72 | Cache | Cache HIT with wrong issuer | Reject/correct partition |
| E73 | Cache | Shared Redis returns malicious principal | Validate integrity/context |
| E74 | Cache | Redis unavailable | Safe AS fallback or fail closed |
| E75 | Cache | AS 401 gets negative-cached | **Test must fail** |
| E76 | Cache | AS 503 gets positive-cached | **Test must fail** |
| E77 | Revocation | AS token revoked, cache valid | Measured stale window within SLO |
| E78 | Revocation | Invalidation races old active response | No stale resurrection |
| E79 | Revocation | AS replica lag across regions | Detect propagation risk |
| E80 | DPoP | Cache HIT but request missing proof | Deny sender-bound token |
| E81 | mTLS | Cache HIT but client cert differs | Deny sender-bound token |
| E82 | Multi-RS | Orders AS caller 401, Payments caller OK | Separate health/metrics |
| E83 | Tenant | Membership service down, token active | No tenant authorization fail-open |
| E84 | Response | Active false -> client 401 | Proper Bearer challenge |
| E85 | Response | Missing scope -> client 403 | Proper insufficient_scope |
| E86 | Response | AS credential failed -> client dependency error | No false invalid_token |
| E87 | Response | AS outage -> 503 contract | No user/token metadata leak |
| E88 | Side effect | Denied charge after AS outage | No DB/payment operation |
| E89 | Side effect | Denied export after AS outage | No queue/file emission |
| E90 | Log/privacy | AS failure exception includes raw token | Redaction test fails until fixed |
| E91 | Log/privacy | AS HTTP Basic secret captured in trace | Redaction test fails |
| E92 | OAuth token flow | Token endpoint invalid_grant | Client handles grant, not RS token state |
| E93 | OAuth token flow | Authorization endpoint access_denied | Valid redirect/state handling |
| E94 | OAuth token flow | Refresh rotation response lost | No unsafe blind replay assumption |
| E95 | Load | Rolling deploy cold caches | AS QPS stays within budget |
| E96 | Load | Client refresh storm after upstream 401 | Detected/avoided by mapping |
| E97 | Positive control | AS healthy, valid T1 | Authorized read succeeds |
| E98 | Positive control | AS healthy, valid T2 for Payments | Authorized payment path subject to ACL |

### 23.1. Positive controls against "false PASS"

If every request returns 503 because the mock AS was not started, negative tests can falsely "pass" when asserting only `status.is4xxClientError()`. Every group needs:

~~~text
valid token + AS healthy -> expected allowed action passes
invalid token + AS healthy -> 401
valid token + AS unavailable -> safe dependency error / approved cache
valid token + missing scope -> 403
~~~

This proves the suite verifies **accurate classification**, not just "the request failed."

### 23.2. Verifying business side effects

For Payments/Orders/Reports, every denied fault-injection case must verify:

~~~text
no payment charged/refunded
no order or invoice mutated
no queue event or export job enqueued
no attachment/signed URL issued
no tenant data leaked
no raw access/refresh token in logs
~~~

An API that returns the right HTTP 503 while a **refund already committed and an event was emitted** is still a severe bug. For non-idempotent operations, test both client retries and idempotency keys.

### 23.3. Separating test tiers

- **Unit:** Schema/classifier, TTL formula, retry decision, error code mapping.
- **Spring HTTP integration:** Real BearerTokenAuthenticationFilter/AuthenticationManager/Error handlers in action.
- **AS integration:** Actual introspection client credentials/TLS/HTTP status and caller authorization.
- **Database/side-effect integration:** No protected actions when authn is unknown/negative.
- **Load/chaos:** AS 429/5xx/latency, cold cache, network partition, AS failover.
- **Security regression:** wrong issuer/audience, credential leak, stale revoke, key/secret rotation.

Do not try to break the production AS to run the test suite; prefer a mock server/staging AS with synthetic registrations and tokens.

## 24. Incident runbook: when the Authorization Server fails

### 24.1. Triage sequence

~~~text
1. Identify client symptoms:
   401 invalid_token? 403 insufficient_scope? 503/504 unavailable?
2. Classify source:
   RS request validation, AS introspection, AS token endpoint, network?
3. Compare AS HTTP status and actual protocol body:
   200 active=false vs 401 invalid_client vs 429/5xx/schema error.
4. Scope impact:
   one RS caller, one region, one API, or all AS replicas?
5. Check TLS/DNS/connectivity and AS caller auth registration/rotation.
6. Check AS token store, read replica lag and revocation propagation.
7. Check rate limiting, retry storm, cache hit/miss, circuit breaker.
8. Ensure fail-closed: no unverified principal, no sensitive mutations.
9. Apply approved recovery:
   rotate RS secret/cert, repair AS endpoint, restore capacity,
   slow rollout, adjust bounded retries, invalidate unsafe cache.
10. Validate using synthetic valid and inactive tokens across each RS.
11. Restore service gradually and monitor p95/p99 and error classes.
12. Document impact, security SLO deviations and postmortem follow-up.
~~~

### 24.2. Choosing actions by symptom

| Symptom | Investigation priority | What not to do |
| --- | --- | --- |
| AS 401 `invalid_client` only on Orders | Orders secret mount/registration/rotation | Force users to log in repeatedly |
| AS 403 caller forbidden | AS caller permission & audience policy | Use Payments caller credential in Orders |
| AS 429 spike | AS QPS, cache stampede, retry storm | Increase retry count indefinitely |
| AS 503 across all regions | AS token store/replicas/capacity | Enable fail-open |
| TLS hostname mismatch | AS cert/truststore/proxy | Disable TLS validation |
| 200 malformed active String | AS serializer/schema version | Loosely coerce JSON and allow through |
| Revoked token still accepted | Cache TTL, invalidation, AS replicas | Assume AS revoke endpoint 200 alone suffices |
| All RS return 401 suddenly | Check AS contract/RS error mapper | Conclude all user tokens were revoked |

### 24.3. Distinguishing safe and unsafe workarounds

Options to consider with change/incident approval:

- Restore AS token store/caller auth credentials matching the trust contract.
- Reduce cold-start pods, use single-flight/rate limiting.
- Increase AS capacity/HA within approved infrastructure limits.
- Shorten TTL or disable cache if stale/permission leaks are detected.
- Allow certain **read-only low-risk** requests to use unexpired verified positive cache entries if pre-approved by policy.
- Temporarily disable high-risk payments/export routes per fail-closed rules.

**Unsafe**:

- Allowing every opaque token on AS timeout.
- Allowing expired access tokens because the AS is unavailable.
- Disabling TLS hostname verification to "fix" an AS certificate.
- Using a raw token prefix or request header as issuer/audience/tenant.
- Parsing exception messages to infer `active:true`.
- Temporarily granting system-wide `ROLE_ADMIN` to bypass authorization.
- Logging tokens or RS secrets for quick debugging.

### 24.4. Recovery verification across every RS caller

~~~text
Orders RS:
  synthetic active Orders token -> accepted if policy permits
  synthetic inactive token      -> denied
  Payments token                -> denied wrong audience
  Orders caller auth            -> AS 200 introspection, not upstream 401

Payments RS:
  synthetic active Payments token -> accepted if policy permits
  synthetic inactive token        -> denied
  Orders token                    -> denied wrong audience
  Payments caller auth            -> AS 200 introspection
~~~

Measure per pod/region after rolling out credential rotation. A region with cached positives can still mask a secret error until entries expire past TTL.

### 24.5. Client incident communication

For dependency outages, a notice such as "authentication service temporarily unavailable" helps users distinguish it from a locked account. Do not disclose details like internal AS domains, credential rotation status, token subject/tenant, or token validity unnecessarily.

For API clients, document retry semantics:

- Token invalid → client may handle via OAuth refresh/re-authentication flow.
- Insufficient scope → requires grant/permission, do not endlessly retry with the same token.
- Dependency unavailable → bounded exponential backoff, respecting Retry-After when present.
- Mutating requests → require an idempotency key or authoritative transaction state to avoid duplicate effects.

### 24.6. Postmortem questions

A good postmortem answers:

1. Did the failure actually originate in the AS process, AS token DB, RS client credential, gateway, or RS error mapper?
2. How many requests were wrongly mapped from AS 401 to invalid-token 401?
3. Was there a user refresh/login storm or token family reuse triggered by app retries?
4. Were any unverified/expired/revoked tokens accepted due to fail-open?
5. Did cache hard TTL and invalidation meet the revocation SLO?
6. Did credential rotation and health probes cover all pods/regions?
7. What tests need to be added to prevent recurrence?
8. Was any Bearer token/RS secret exposed in logs/traces/CI artifacts?

## 25. Production checklist: handling AS errors properly with opaque tokens

### 25.1. Protocol and contract

1. **Introspection RFC 7662:** Does the RS send the token over HTTPS to the right trusted AS endpoint?
2. **Caller authentication:** Does the RS use a separate registration/credential with least privilege and rotation support?
3. **No confusion:** Is the user Bearer token kept distinct from the RS introspection Basic/mTLS credential?
4. **Boolean:** Does `active` only accept a JSON Boolean per contract?
5. **Inactive:** Is HTTP 200 `active:false` treated as a negative token result rather than an AS outage?
6. **Malformed:** Does HTTP 200 missing `active` avoid creating a principal?
7. **Non-200:** Are AS 401/403/429/5xx prevented from being parsed as an active token?
8. **Issuer:** Does the RS verify a trusted issuer instead of trusting user-supplied values?
9. **Audience:** Does the RS verify exact expected resource audience matching?
10. **Expiration:** Are `exp/nbf` parsed correctly as seconds/Instant with clock margin?
11. **Scope:** Does an active token still lack blanket authority across all routes?
12. **Tenant/ACL:** Does a token with the right audience still require object/tenant authorization?
13. **Sender binding:** Are DPoP/mTLS proofs still verified on every request?
14. **Schema version:** Do AS/RS have contracts and regression tests when converters change?
15. **AS endpoints:** Are token/authorize/revoke/introspect errors kept unmixed?

### 25.2. Upstream AS errors

16. **Caller 401:** Is there an `AS_CALLER_AUTH_FAILED` code or equivalent?
17. **Caller 403:** Are AS caller privileges distinguished from a client lacking scope?
18. **Bad request 400:** Do malformed/schema-invalid introspection requests avoid infinite retries?
19. **Wrong path 404:** Are misconfigurations alerted?
20. **Rate limit 429:** Are retry budgets and AS quotas respected?
21. **AS 500:** Is no principal created without a verified decision?
22. **AS 502/503/504:** Is fail-open prevented and dependency outage reported?
23. **DNS timeout:** Does classification avoid marking tokens as revoked?
24. **Connect/read timeout:** Are stages separated with deadlines and bounded retries?
25. **TLS:** Are truststore, hostname verification, and mTLS cert chains enforced?
26. **Redirect:** Does the HTTP client avoid following redirects to untrusted origins with credentials?
27. **Unknown status/schema:** Are unknown responses fail-closed and observable?
28. **Partial response:** Are truncated JSON payloads rejected instead of parsed permissively?
29. **Response limits:** Are appropriate size/depth/content-type limits enforced?
30. **Privacy:** Are invalid/revoked/unknown kept indistinguishable outside the AS contract?

### 25.3. External HTTP semantics

31. **401:** Used for invalid/missing tokens with Bearer challenge?
32. **403:** Used when an authenticated token lacks scope/action/ACL?
33. **AS 401 vs user 401:** Is blind copying of AS status to the client avoided?
34. **503:** Is there an explicit contract when tokens cannot be verified due to AS unavailability?
35. **Framework:** Does the custom exception/handler path actually return the intended status?
36. **WWW-Authenticate:** Is `invalid_token` omitted when the problem is solely an AS outage?
37. **Error body:** Are raw tokens, AS secrets, full claims, and internal URLs excluded?
38. **Retry-After:** Emitted only when warranted and aligned with rate/dependency policy?
39. **Idempotency:** Are mutating requests safe when clients retry after 503?
40. **No side effects:** Does unknown/negative authn prevent controllers/mutations from running?

### 25.4. Cache and revocation

41. **Positive only:** Does the principal cache store verified results only?
42. **Context:** Does the key include trusted issuer/RS caller/audience/policy?
43. **Fingerprint:** Does the cache key use an HMAC of the token rather than raw Bearer?
44. **Hard TTL:** Does caching never exceed `exp` per RFC 7662?
45. **No sliding:** Does a cache HIT avoid extending lifetime forever?
46. **AS outage:** Do cache misses avoid turning into allows?
47. **Expired cache:** Are stale positives prevented from being used during an outage?
48. **Negative cache:** Are AS 401/403/429/5xx prevented from being cached as inactive?
49. **Revocation SLO:** Is propagation measured across AS replicas/RS pods?
50. **Invalidation race:** Are old active responses prevented from overwriting revoke events?
51. **High risk:** Do admin/refund/export paths have matching freshness/no-cache policies?
52. **Cache privacy:** Do Redis/heap dumps/backups have access/retention controls?
53. **Cache outage:** Does a Redis failure avoid causing fail-open?
54. **Policy generation:** Do scope/role mapping changes invalidate cached decisions?

### 25.5. Resilience and operations

55. **Timeout budget:** Does AS introspection stay within the API request deadline?
56. **Retry matrix:** Are pointless retries on 400/401/403/TLS avoided?
57. **Retry jitter:** Are 429/5xx retries bounded so they do not create storms?
58. **Single-flight:** Do concurrent same-token misses avoid multiplying AS calls unboundedly?
59. **Bulkhead:** Are concurrent AS calls/queue depth capped?
60. **Circuit breaker:** Does OPEN avoid creating principals for cache misses?
61. **AS HA:** Does failover target only approved issuer/registration/trust endpoints?
62. **Caller monitoring:** Are 401/403 errors alerted per RS/region?
63. **Cache metrics:** Are hits/misses and hard expiry rejects observable?
64. **AS metrics:** Are p95/p99 latency, upstream statuses, timeouts, and schema failures tracked?
65. **Recovery probes:** Are synthetic valid + inactive tokens tested per RS?
66. **Secret rotation:** Does dual-phase rollout avoid breaking a region?
67. **Incident runbook:** Are error classification, containment, rollback, and credential rotation documented?
68. **Client guidance:** Do invalid token, insufficient scope, and unavailable have separate retry guidance?

### 25.6. Tests and release gates

69. **Parser tests:** Are malformed Boolean/exp/aud/schema payloads rejected?
70. **Integration:** Does mock AS HTTP 200 active:false yield the right client 401?
71. **Integration:** Is upstream AS 401 prevented from being reported as user invalid-token?
72. **Integration:** Do AS 429/5xx/timeouts return a dependency error per contract?
73. **Integration:** Does a valid token lacking scope return 403?
74. **Integration:** Do AuthorizationFilter/method security still run when active=true?
75. **Security:** Is bypassing wrong issuer/audience/tenant/DPoP cert binding prevented?
76. **Side effects:** Does failed authn cause zero payment/order/queue mutations?
77. **Load:** Do cold caches + concurrent misses avoid collapsing the AS?
78. **Chaos:** Are region failover, AS replication lag, and network partition tested?
79. **Revocation:** Is the cache stale window measured and within the security SLO?
80. **Privacy:** Do error bodies/logs/traces avoid leaking raw tokens and secrets?
81. **Positive controls:** Does healthy AS + valid token actually succeed to prevent false-PASS tests?
82. **Change control:** Do AS client credential/schema/Spring upgrades have a regression suite?
83. **Code review:** Are catch-all `return true` or converting every exception to `BadOpaqueTokenException` absent?
84. **Ownership:** Are AS/RS/SRE owners and outage contacts defined?
85. **Evidence:** Do release reports record simulated faults, HTTP results, and no-side-effects assertions?

### 25.7. Suggested maturity levels

| Level | Evidence |
| --- | --- |
| Insufficient | Only checks HTTP 200/401, or catches Exception → invalid_token |
| Basic | Distinguishes `active:false` from upstream AS failures |
| Good | Has authn/policy validation, typed error classes, 401/403/503 mapping |
| Strong | Has bounded retries/circuit breaker/cache hard TTL/revocation tests |
| Production ready | Has per-RS caller metrics, rotation runbook, failure injection, and no-side-effects gates |

These levels are a way to organize the lesson, not a security certification framework.

## 26. Conclusion: AS errors must not turn into fake authentication

**An Authorization Server can fail across many boundaries:** caller credentials, introspection schema, DNS/TLS, rate limits, token database, AS replicas, token endpoint, or refresh-token grant. None of those failures mean the same thing as `{"active":false}`, and still less can they be treated as `active:true`.

Key takeaways to remember:

1. **Separate three states:** verified active, verified inactive, and verification unavailable. Do not squash every result into a boolean and lose the cause.
2. **RFC 7662:** Only HTTP 200 + `active:Boolean` is a valid token introspection result; `active:false` does not confirm an active token, nor does it disclose specifically unknown/revoked/expired.
3. **Upstream AS 401 is an RS caller issue:** do not tell users to refresh/re-log in; inspect client secrets/certs, registration, and rotation.
4. **Distinguish error tiers:** invalid tokens usually yield HTTP 401 to the client; authenticated tokens lacking scope yield 403; AS unavailability can be reflected as 503 per API contract, with custom framework handling.
5. **Fail closed:** without an unexpired verified decision, do not grant Authentication and do not run business mutations.
6. **Positive cache only within hard TTL:** RFC 7662 forbids caching past `exp` if `exp` is present; revocation freshness/SLOs may require a shorter TTL or no cache.
7. **Resilience is not fail-open:** timeouts, bounded retries, single-flight, rate limits, and circuit breakers curb cascading failures, but never auto-grant permissions.
8. **Protect trust boundaries:** issuer/audience/scope/time/tenant ACLs and DPoP/mTLS sender bindings must still be checked; multi-RS caches must not share decisions across mismatched contexts.
9. **Communicate errors to the right audience:** AS operators need caller 401/AS 503; OAuth clients need invalid token/missing scope/temporary dependency error without seeing internals.
10. **End-to-end testing:** mock AS responses, Spring Security filter chain, gateway, cache, revocation, business side effects, and observability must all be verified, not just an "HTTP 401" message.

Logic summary:

~~~text
Bearer opaque token arrives at Resource Server
  -> existing verified positive cache hit within hard TTL?
       YES: check trusted issuer/audience/context + request proof
       NO: authenticated introspection with Authorization Server
            -> HTTP 200 active=true + valid required metadata:
                 verified principal, optional bounded cache
            -> HTTP 200 active=false:
                 reject invalid/inactive token (401)
            -> AS 401/403/429/5xx or timeout/TLS/schema failure:
                 token status UNKNOWN, no principal (dependency error)
  -> verified principal only:
       scope check (otherwise 403)
       tenant/object/business ACL (otherwise deny)
       perform authorized action
  -> sanitized audit, bounded retries and no credential leakage
~~~

**The final question before every access grant is not "Is the AS returning HTTP 200?", but "Does the RS already hold trustworthy, unexpired, and properly scoped token verification evidence?"** If the answer is no, the system must deny the protected operation and clarify the **root cause of the error**, rather than picking randomly between "token revoked" and "let it pass."

## Standards and references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, caller authentication/authorization, privacy, and caching trade-offs.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer header, 401 `invalid_token`, and 403 `insufficient_scope` semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization/token endpoint error responses, `invalid_client`, `invalid_grant`, `temporarily_unavailable`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation considerations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction and `invalid_target` error.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange grant, audience, resource, and actor semantics.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS RS/client credentials and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): request proof/key binding/replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations, token theft defenses, and resource restriction.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): safe API error body contracts, `application/problem+json`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP 401/403/429/503, retry considerations, and status semantics.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection, configuration, and custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): token introspection interface.
- [Spring Security — BearerTokenAuthenticationFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): filter and failure handling extension points.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): AuthenticationManager, filters, success/failure paths.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): HTTP filter/method security integration tests.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): credentials, environment-specific properties, and configuration boundaries.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token authentication does not replace business object authorization.
