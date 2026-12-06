# Testing Revocation

## 1. Why must revocation be tested end-to-end?

A system has an **Authorization Server (AS)** issuing **opaque access tokens** to an OAuth 2.0 Client, and a **Resource Server (RS)** using **RFC 7662 token introspection** to verify token state and grant API access. When a Client or administrator **revokes a token**, the critical question is not just:

> “Did the AS revocation endpoint return HTTP 200?”

Rather, it is:

> “After the revocation decision takes effect at the source of truth, **every Resource Server**, across all instances and regions, keeps accepting that token for how long, and under what cache, replica, network fault, and concurrent request conditions?”

Suppose a Client holds token `T1` to read orders:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_test_T1
```

Before revocation, a trusted AS returns:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "test-user-17",
  "exp": 1893456000
}
```

After revocation is committed and takes effect per policy, introspection can return:

```json
{"active": false}
```

The RS must **stop granting valid Authentication** from a revoked token once the effective boundary and approved staleness limit are reached. Yet if the RS uses a **positive introspection cache**, a replica in another region, or an in-flight verification request, blocking may not be instantaneous. **You must test the entire revocation propagation path**, not just the AS token store.

The lesson **“Testing Revocation”** belongs to the chapter **“Testing opaque token”** of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, covering OAuth 2.0 opaque-vs-JWT, introspection, scope, audience, expiration, revocation, caching, and fault tolerance. The lesson builds methodology, test data, HTTP contracts, Spring Security integration tests, distributed fault injection, and security metrics.

**Principle:** Revocation testing succeeds when the **AS decision**, **introspection result**, **RS cache**, **protected-resource access**, and **Client behavior** are consistent with the contract—within defined time and fault bounds.

## 2. Distinguishing components and observation points in a test

| Component | Responsibility | What to assert |
| --- | --- | --- |
| OAuth Client | Holds/sends token, may call revocation endpoint if permitted | Sends right token/caller credentials, does not confuse access with refresh |
| Authorization Server | Issues, manages grant/token state, revokes per policy | Accurate state transitions and revocation scope |
| Revocation endpoint (RFC 7009) | Receives revoke requests | Proper HTTP protocol response, does not reveal token existence |
| Introspection endpoint (RFC 7662) | Returns active status and metadata to authorized RS callers | After revoke returns inactive or metadata restricted per caller policy |
| Resource Server | Verifies token and decides authentication/authorization | Disallows protected operations when token is no longer accepted |
| RS cache | Holds introspection snapshots with TTL | Never extends stale `active:true` past security budget |
| Event bus/invalidation service | Broadcasts state changes | Duplicates/losses/out-of-order/races do not break contract |
| Token-state DB/replicas | Source of state or read copies | Commit/replication visibility and consistency |
| API business service | Checks scope, tenant, and object-level rights | Does not execute business paths after authentication is blocked |

A test looking only at HTTP 200 from `/revoke` has no proof the RS actually blocked access. A test mocking only an `active:false` principal at the Controller also fails to prove the AS handles revocation.

## 3. Revocation, expiration, introspection, and invalid-token errors

**The RFCs play distinct roles:**

- **RFC 7009 — Token Revocation:** Client requests the AS to invalidate a token per the API and AS policy.
- **RFC 7662 — Token Introspection:** RS asks the AS for token state; `active` is a required field in successful responses.
- **RFC 6750 — Bearer Token Usage:** RS accepts/rejects access tokens at protected endpoints, typically using `401` and `WWW-Authenticate: Bearer error="invalid_token"` when a token is invalid.
- **RFC 6749 — OAuth 2.0:** Grants/token endpoint, Client authentication, and errors like `invalid_grant` at the token endpoint.

```text
REVOCATION:
  Client/Admin ---> AS state transition

INTROSPECTION:
  RS ---> AS ---> active response

PROTECTED API:
  Client ---> RS ---> 200/401/403/5xx theo authentication,
                       authorization và availability
```

**Revoked** is not **expired**: a token with a distant `exp` can still be revoked. An expired token must also be rejected even without `revoked_at`. `active:false` per RFC 7662 **does not force the AS to separately disclose the cause**—revoked/expired/unknown.

**HTTP 200 from the revocation endpoint does not mean the token ever existed**, and **HTTP 200 from the introspection endpoint does not mean `active:true`**. Tests must verify body/state and protected-resource decisions.

## 4. End-to-end flow needed in a test environment

```mermaid
sequenceDiagram
    autonumber
    participant C as Test OAuth Client
    participant R as orders-api Resource Server
    participant A as AS /introspect + /revoke
    participant S as Authoritative token store
    C->>R: Bearer T1, GET /orders/42
    R->>A: Introspect T1 (RS credential)
    A->>S: Lookup token and grant
    S-->>A: active=true
    A-->>R: HTTP 200, active=true
    R-->>C: 200 if scope/object policy allows
    C->>A: POST /revoke, token=T1 (Client credential)
    A->>S: Authenticated, authorized state change
    S-->>A: Revocation committed
    A-->>C: HTTP 200 per RFC 7009
    C->>R: Bearer T1, GET /orders/42 again
    R->>A: Introspection after cache miss/invalidation
    A->>S: Lookup token state
    S-->>A: inactive
    A-->>R: HTTP 200, active=false
    R-->>C: 401, Bearer invalid_token
```

If the RS uses positive caching and the test calls again **immediately after commit**, there may be an acceptance window per policy. Tests must **define expectations per TTL/invalidation/revocation SLO**, rather than declaring “revocation broken” without checking the consistency contract.

**Test data must be synthetic tokens strictly in a test environment**; never use real users' bearer/refresh tokens and never flood production ASs.

## 5. Prerequisite: minimal fixture set for testing

To keep tests unambiguous, each token needs a **predefined profile**:

| Test token | Initial state | Audience/scope | Purpose |
| --- | --- | --- | --- |
| `T_active` | active, unexpired | orders / `orders.read` | Positive control |
| `T_revoke` | active, will be revoked | orders / `orders.read` | End-to-end revoke |
| `T_expired` | expired | orders / `orders.read` | Distinguish expiry |
| `T_unknown` | Not in store | None | Idempotent unknown revoke |
| `T_other_client` | Issued to another Client | orders / `orders.read` | Caller authorization |
| `T_billing` | active | billing / `billing.read` | Audience isolation |
| `T_scope_limited` | active | orders / `orders.read` | Distinguish 403 scope |
| `T_grant1_accessA` | active | orders / `orders.read` | Grant cascade |
| `T_grant1_accessB` | active | billing / `billing.read` | Grant cascade |
| `R_grant1_refresh` | Active refresh token | Matching Client and grant | Refresh revoke/rotation |
| `T_dpop` | active, bound `cnf.jkt` | orders | Sender-binding |
| `T_mtls` | active, cert-bound | orders | Certificate-binding |

**Do not assume revoking one access token revokes the entire grant.** Exactly which tokens are invalidated depends on **RFC 7009 and AS policy**. Tests should separate **“token-only revoke”** from **“grant-wide revoke”** with clear fixture names to avoid misinterpreting outcomes.

Fixture state should include:

```json
{
  "token_ref": "test-T-revoke",
  "issuer": "https://auth.example.test",
  "client_id": "shop-bff-test",
  "subject_ref": "test-user-17",
  "grant_id": "test-grant-1",
  "audiences": ["https://orders.example.test"],
  "scopes": ["orders.read"],
  "issued_at": "2027-01-01T10:00:00Z",
  "expires_at": "2027-01-01T10:10:00Z",
  "revoked_at": null,
  "state_version": 1
}
```

**This is an illustrative test-fixture schema**, not an RFC 7662 payload. Use a **frozen or controllable clock** rather than fixed dates that easily expire when CI runs later.

## 6. State machine: testing state transitions, not just HTTP

Reference test model:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: now >= not_before, not expired
    ISSUED --> REVOKED: authorized revoke
    ACTIVE --> REVOKED: authorized revoke
    ACTIVE --> EXPIRED: now >= exp
    ISSUED --> EXPIRED: now >= exp
    REVOKED --> REVOKED: repeated revoke (idempotent)
    EXPIRED --> EXPIRED: repeated checks
    REVOKED --> [*]: retention cleanup
    EXPIRED --> [*]: retention cleanup
```

The diagram is a **logical illustration**, not requiring the DB to store the exact enum `ACTIVE/EXPIRED/REVOKED`. The AS may **compute active** from timestamps, grant state, and policies:

```text
active(token, now, caller) =
  token exists
  AND token type is supported
  AND token not_before <= now < token expires_at
  AND token not revoked
  AND grant/client/account policy permits use
  AND caller-specific disclosure/access contract satisfied
```

Some ASs may return `active:false` to an unauthorized caller rather than revealing token existence. Tests must specify the **caller identity** when asserting introspection.

**State invariants to test:**

1. Once revocation takes effect, a token never turns active again just because clocks step back or caches refresh.
2. Two concurrent revoke requests never cause duplicate side effects or re-activate the token.
3. Expiry and revocation **both block**, rather than being mutually exclusive.
4. An unauthorized caller cannot revoke another Client's token if AS policy forbids it.
5. A revoked token cannot regain access merely via refresh/retry unless a **new valid grant** is established per AS policy.

## 7. RFC 7009: properly formatted revocation request

A confidential Client permitted by the AS to revoke its token can send:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <oauth-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_test_T1&token_type_hint=access_token
```

**`token` is a required parameter.** `token_type_hint` is only a hint helping the AS look up faster; it is not proof the token is an access token. The endpoint must run over **HTTPS**, and the AS enforces **Client authentication if the Client type requires it**, along with permission to revoke the token per contract.

Never use the **Client Bearer token** as if it were the **Client authentication secret**. Note:

```text
Client -> AS revoke endpoint:
  client_id/secret or supported Client auth method
  token form field = token to revoke

RS -> AS introspect endpoint:
  RS caller credentials
  token form field = token to inspect
```

The two endpoints and two caller identities serve different roles. **Do not attach refresh tokens to the orders API**; refresh/revoke is a **Client↔AS** relationship.

## 8. RFC 7009: HTTP 200 and not disclosing token existence

For an accepted revocation request:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
```

An invalid or nonexistent token **can still yield the same HTTP 200** once the request/caller is validly processed, per RFC 7009 design to avoid state disclosure. **Never write a test asserting “T_unknown must return 404/400”**: that can violate the contract and create token enumeration.

Matrix:

| Request | Expectation per RFC/profile |
| --- | --- |
| Valid active token, authorized caller | `200` and token/grant state updated |
| Re-revoke already revoked token | `200`, idempotent per contract |
| Unknown/nonexistent token | `200` without revealing existence per RFC 7009 |
| Missing `token` | `400 invalid_request` per endpoint error semantics |
| Unrecognized `token_type_hint` | AS can usually ignore hint, does not fail by default |
| Token type actually unsupported for revocation by AS | `400 unsupported_token_type` if AS returns that RFC error |
| Confidential Client authentication fails | Client authentication failure per AS profile |
| Client tries to revoke unowned token | Decided by AS policy; must never accidentally revoke another party's token |
| AS state DB outage | Dependency/operational failure; do not assume revoked just because response timed out |

**Caution:** `200` alone does not prove every RS has observed the new state. You need **AS state assertions, introspection assertions, and protected API assertions**, especially with asynchronous caches/replicas.

## 9. Testing `token_type_hint` specifically

Three scenarios to try:

```text
Request A: token=T_access, token_type_hint=access_token
Request B: token=T_access, token_type_hint=refresh_token
Request C: token=T_access, no token_type_hint
```

The hint is a **lookup optimization**, not a Client-decided classification rule. A profile-compliant AS must **check the real token state** and never let a wrong hint revoke the wrong token or bypass caller authorization.

Implementations are not required to have the **same latency** across A/B/C; tests should focus on **the right token being revoked**, not “right hint is always 2 ms faster”.

Never include raw tokens in test output when asserting form fields. Use **synthetic test tokens** and redacted HTTP recorders so real credentials never enter CI artifacts.

## 10. Revocation scope: access token, refresh token, and grant

RFC 7009 allows **coupling across tokens under an authorization grant**, yet revocation scope must not be guessed from the endpoint name:

| Request | What to test per AS policy |
| --- | --- |
| Revoke access token T1 | T1 inactive; whether refresh token is affected depends on AS decision |
| Revoke refresh token R1 | R1 cannot refresh; whether access tokens under same grant are invalidated per support/policy |
| Revoke authorization grant G1 via admin action | All token/grant records in G1's scope become inactive per contract |
| Password change or disable account | Whether user's grants/tokens are invalidated or security epoch bumped |
| Refresh token rotation reuse event | Whether token family is revoked per replay detection policy |

RFC 7009 detail: When **revoking an access token**, the AS **MAY** revoke the associated refresh token. When **revoking a refresh token** and the AS supports revoking access tokens, the AS **SHOULD** invalidate access tokens issued under the same grant. **Tests must know which option the AS implements** and verify actual impact, rather than upgrading a `MAY` to a `MUST`.

Do not confuse **Client logout** or **clearing browser cookies** with AS token revocation. Local logout does not guarantee previously issued tokens are revoked at Resource Servers.

## 11. Do not substitute refresh-token `invalid_grant` for access-token revocation tests

A Client whose refresh token R1 is revoked or invalidated may call:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <oauth-client-credential>

grant_type=refresh_token&refresh_token=rtk_test_R1
```

The AS may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

Yet an `invalid_grant` test **only proves the refresh grant is rejected at the token endpoint**. To prove **opaque access token T1 was revoked**, you must test **introspection of T1** and **the protected API with T1**. Conversely, T1 expiring does not mean refresh token R1 also expired—these are related yet distinct lifecycles.

For **Client credentials grants**, the Client usually requests new tokens via Client authentication rather than a refresh token. Revocation tests for this token type must verify **workload/client principal, audience/scope, and grant/caller policy**.

## 12. Introspection test: state before and after revocation

A key contract test uses the **same token**, **same AS**, and **same RS caller identity** before/after revocation:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-orders-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_test_T_revoke&token_type_hint=access_token
```

Before revoke:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "test-user-17",
  "exp": 1893456000
}
```

After the AS state transition (and once the read-consistency contract guarantees visibility):

```json
{"active": false}
```

**Verify:**

1. `active` has **boolean** type, not the string `"false"`.
2. No `active:true` is returned from stale AS caches past contract.
3. When the AS returns `active:false`, do not demand `exp`, `sub`, or revoke reason; RFC 7662 does not require disclosing them.
4. RS caller has sufficient introspection permission; test an unauthorized caller separately.
5. Test both **natural token expiration** and **revocation before `exp`** so causes are not confused.
6. Test tokens from other issuers/resources, ensuring metadata/`active` causes no audience bypass.

**Do not merely mock `active:false` at the RS** and declare the AS revocation contract PASS. The AS needs real integration/state tests, while the RS has its own client tests.

## 13. Protected Resource test: proving authentication is blocked

Protected API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_test_T_revoke
```

Before revoke, with valid scope and order ownership, the request may receive `200 OK`. After revoke takes effect and the cache stale window closes:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Assert more than status:**

- Right **`WWW-Authenticate` Bearer challenge** per RFC 6750 if the profile uses Bearer.
- No valid `Authentication` created from the inactive token.
- No **Controller/service/repository** invoked with side effects.
- No order/refund/export events emitted; no data leaked in response bodies.
- No logging of raw Bearer tokens or RS introspection secrets.
- A subsequent request with **another valid access token** still succeeds, avoiding accidentally disabling all users.

For APIs using sender-bound DPoP, specific challenges/schemes differ from Bearer-only profiles; test exact **token schemes and proof requirements** per deployment configuration.

## 14. Tests must not confuse authentication with authorization

To prevent false positives, prepare cases with **active tokens lacking privileges**:

| Token/request | Authentication | Authorization | Expectation |
| --- | --- | --- | --- |
| T1 active, orders audience, `orders.read`, right owner | Pass | Pass | May be 200 |
| T1 revoked | **Fail** | Not executed | Usually 401 `invalid_token` |
| T2 active, scope only `orders.read`, POST refund | Pass | Missing scope | 403 `insufficient_scope` per Bearer profile |
| T3 active, billing audience, GET orders | Invalid for orders | Not executed | Token rejection, usually 401 |
| T4 active, orders audience, non-owning user | Pass | Object denied | 403/404 per policy |
| T5 active, Acme tenant, Beta request | Pass token check | Tenant denied | 403/404 per policy |
| T6 unknown | Fail | Not executed | Usually 401 |
| AS timeout | **Cannot verify** | Not executed | Fail closed, possibly 503 with proper handler |

If a test asserts only `status != 200`, a **403 from missing scope** can mask a bug where **revocation never took effect**. Fixture `T_revoke` must have complete **issuer/audience/scope/object rights before revocation** so post-revoke failure reasons are unambiguous.

**Before revocation, the positive control must PASS.** If the token was already rejected beforehand, testing “still rejected after revoke” proves nothing.

## 15. Preventing false positives: using two-way controls

A quality test follows this pattern:

```text
Arrange:
  token T valid, exp future, audience/scope/owner correct

Assert before:
  introspection(T).active == true
  API(T) succeeds and actually reaches intended business operation

Act:
  authorized revocation(T)
  verify AS state commit / accepted response

Assert after:
  introspection(T).active == false within contract
  API(T) rejects within agreed revocation SLO
  protected service is not invoked

Control:
  unrelated token U remains active and accepted
```

**Control U is crucial.** If “revoke T” crashes the AS with 500 or causes every RS to reject all tokens, asserting “T is blocked” could falsely PASS during a full outage. At the same time, tests should never keep production always-up by accepting revoked T.

**Separate functional failures from availability failures:** when the AS is unavailable, RS blocking T may be **right fail-closed behavior**, yet it does not prove revocation propagated. Verify AS state and a positive-control path with active token U.

## 16. Measuring revocation propagation SLO instead of just checking “immediately”

“Instant revocation” is hard to verify when **caches, event buses, and replication** exist. Define:

```text
t_commit = thời điểm AS commit trạng thái revoke có thẩm quyền.
t_last_accept = thời điểm cuối RS thực sự cho phép request dùng T đã revoke.

observed_revocation_staleness =
    max(0, t_last_accept - t_commit)
```

Example with a **5-second max SLO**:

```text
AS commit revoke: 10:00:00.000
orders pod A last accept: 10:00:00.800
orders pod B last accept: 10:00:01.400
inventory pod C last accept: 10:00:03.200

Observed max staleness = 3.2s
SLO 5s -> PASS theo mẫu quan sát này.
```

**This is only an observed measurement in the test**, not absolute proof that no request slipped through between samples. Use sufficient **request sampling/concurrent probes**, measure across every RS/region, and define clear failure conditions.

**Important regarding clocks:**

- Use **AS commit event timestamps or authoritative monotonic ordering** if contracted.
- Never compare timestamps across machines with large clock skew and declare PASS.
- In single-process integration tests, use a **monotonic timer** for durations; in distributed systems, use clock synchronization/tracing and uncertainty bounds.
- Do not measure from the **HTTP 200 of Client→AS revoke call** if the AS commits earlier/later without contract definition.
- Separate **requests accepted before revoke whose responses return later** from requests **beginning authentication after revoke**.

Write clear criteria: “no RS begins a **new successful authentication** with T after `t_commit+SLO`” or other exact semantics. Do not infer solely from response arrival times.

## 17. Polling tolerance in tests: bounded deadlines, never guesswork sleeps

Anti-pattern:

```java
// Không tốt: CI race, vừa chậm vừa có thể PASS giả.
Thread.sleep(5000);
assertEquals(401, callOrdersWithToken(T).status());
```

Why:

- The test cannot measure **when** the token stopped being accepted.
- A single 401 might come from an **AS outage**, not revoked state.
- In multi-pod systems, one request may happen to hit a pod that received the event early.
- Sleeping longer wastes time without guaranteeing AS replication.

A measurement pattern with a **hard deadline**:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

static void eventuallyUntil(
    Duration maxWait, BooleanSupplier confirmed,
    String failureReason) throws InterruptedException {

  long deadline = System.nanoTime() + maxWait.toNanos();
  do {
    if (confirmed.getAsBoolean()) {
      return;
    }
    TimeUnit.MILLISECONDS.sleep(30);
  } while (System.nanoTime() < deadline);

  throw new AssertionError(failureReason);
}
```

**Limitation of the snippet:** if `BooleanSupplier` checks only HTTP 401, it can mistake an outage; check **AS state + HTTP challenge + control token**, and if needed, **sustained rejection** after reaching the target state. In production test code, use Awaitility or test-framework equivalents with **timeouts, diagnostics, and interrupt handling** instead of rolling everything yourself.

Never use unbounded polling in CI. For a 5s SLO, establish a **clear start point, reasonable deadline, and logging by request IDs** without logging Bearer tokens.

## 18. Cache tests: positive hits before revocation are a risk to model

An RS has a `Caffeine` or Redis cache of introspection metadata:

```text
t0: introspection T1 returns active:true
t1: RS caches positive T1 for max 2 seconds
t2: AS revokes T1
t3: Request with T1 hits positive cache before expiry
t4: Cache TTL ends or invalidation arrives
t5: RS introspects again -> active:false
```

You must check:

1. **Cache key** binds to the token and trust context, not just `sub`/`client_id`.
2. **Positive TTL** is capped by `exp` and the revocation staleness budget.
3. Unexpired cache hits may cause stale acceptance **within the documented budget**.
4. After TTL/invalidation, the RS **never reinserts active:true** from an overly old AS response.
5. On AS timeout once cache expires, the RS **fails closed**, never infinite stale-if-error.
6. Revoking T1 **does not evict U** unless AS policy genuinely revokes the shared grant/family.
7. Cache contains **no raw tokens** as keys/logs/metrics.
8. Shared caches enforce ACLs/namespaces preventing token confusion across issuers/RSs/tenants.

**Do not expect a revoked token to immediately return 401 at AS commit if policy allows a 2s positive TTL**, yet you must **prove it is not accepted past 2s + defined delays/uncertainty**, and test anomalous cases.

## 19. Testing TTL and expiration separately from revocation

To test revocation effectively, create tokens with a **sufficiently distant future `exp`**; if it expires naturally during the test, you get a false positive.

Then run independent tests:

```text
Test A — natural expiry:
  T1 remains not revoked.
  Advance fake clock to now >= exp.
  Expect inactive/rejected by expiry policy.

Test B — explicit revocation:
  T2 exp = now + 10 minutes.
  Revoke at t_commit.
  Expect inactive/rejected within revocation contract.

Test C — both:
  Revoke T3, then advance past exp.
  Expect token stays inactive.
```

Never hardcode fixed `exp` dates from years that will pass in future test runs. Generate future timestamps from **test clock/fixture configuration**.

**Do not let the RS “patch” `exp` to `now+cacheTTL`** when the AS returns metadata without it or errors. RFC 7662 makes `exp` optional, yet the AS–RS contract may mandate it for sensitive endpoints.

## 20. Negative caching: never store AS errors as revoked tokens

An AS may return `{"active":false}` for revoked T1. The RS may **consider very short negative caching** if policy allows. Yet three things are **different**:

| State | Meaning | Cache action |
| --- | --- | --- |
| AS returns valid `active:false` | Token inactive in caller's context | May negative-cache briefly per contract |
| AS HTTP 5xx/429 | Dependency error or rate limit | **Never turn into active:false or true** |
| AS read timeout/TLS failure | No fresh token state decision | **Never treat as revoked/expired** |

Tests must ensure:

- An AS outage **never creates negative cache entries** causing active token U to be treated as revoked for minutes.
- Negative caching does not mask **newly issued tokens awaiting replica sync** if the architecture uses eventual consistency.
- Error classification in metrics separates **inactive tokens** from **introspection dependency failures**.
- AS returning HTTP 200 malformed JSON or missing boolean `active` is treated as a **contract error**, not an active token.

**Fail closed remains the general rule when a token cannot be verified**, yet **“deny access” does not mean “the AS revoked the token”**. Availability assertions and revocation assertions are separate concerns.

## 21. Critical race: revocation occurs after introspection starts

Timeline:

```text
t0: RS starts introspection T1
t1: AS reads T1 active:true
t2: AS commits T1 revoked
t3: Revocation event reaches RS; RS cache entry invalidated
t4: AS's old response active:true arrives to RS
t5: RS writes active:true into cache from late response
```

This is a **revoke-vs-load race**. If near-instant blocking is required, tests must prove a **late loader does not resurrect the cache entry** after an effective invalidation.

```mermaid
sequenceDiagram
    autonumber
    participant R as RS cache loader
    participant A as AS
    participant S as Token store
    participant E as Invalidation bus
    R->>A: Introspect T1 (start)
    A->>S: Read T1 active
    S-->>A: active=true, version=7
    Note over S: Revoke now committed, version=8
    S->>E: Event revoke(T1, version=8)
    E-->>R: Invalidate or set tombstone(version=8)
    A-->>R: Late active=true, version=7
    Note over R: Must not insert stale active v7 after tombstone v8
```

Measures that can be tested:

- **Generation/fencing counter** bound to cache namespace/token reference.
- **Monotonic state version** from the AS and tombstones with suitable retention.
- Loader checks generation **before committing cache value**.
- Invalidation and loader synchronized on the same cache partition.
- Without event/version guarantees, a **short TTL** is the normal staleness bound; never claim zero-lag revocation.

**Version schemas are illustrative protocol extensions, not an RFC 7662 requirement to return `state_version`.** When using an event bus, define internal schema, authorization, ordering, idempotency, and replay recovery.

## 22. Concurrent revoke: double submit and requests arriving mid-revoke

Test concurrently:

```text
Thread A: revoke(T1)
Thread B: revoke(T1)
Thread C: introspect(T1)
Thread D: request/orders with T1
```

Assertions:

1. Revokes A/B never reactivate the token or deadlock.
2. AS returns **RFC 7009 results** without disclosing token existence; duplicate actions are idempotent per contract.
3. Final committed state has `revoked_at != null` and a **monotonic version** if versioned.
4. Introspection C may observe pre- or post-commit state depending on transaction isolation; tests must **define linearization/consistency policy**.
5. RS request D starting authentication **after the security deadline** must not accept T1.
6. No race allows a **refresh-token rotation** to mint a new access token from an already-revoked grant.
7. If the revoke endpoint is retried after a client timeout, duplicate requests do not corrupt state.

**Do not force every already-running request before revoke to retroactively fail** if the transaction/application contract checks authentication only at request admission. For financial actions or long-running jobs, **pre-commit rechecks** may be required; that is a dedicated business test.

## 23. Multi-instance: one pod rejecting does not mean all reject

A system with three RS pods:

```text
orders-api-pod-1 (Caffeine local cache)
orders-api-pod-2 (Caffeine local cache)
orders-api-pod-3 (Caffeine local cache)
             |
             v
      AS introspection cluster
```

When T1 is revoked:

- Pod 1 just cached T1, 1.8s TTL left.
- Pod 2 had no entry for T1 and the AS already returned inactive.
- Pod 3 has an old in-flight introspection.

A test sending a single request through the load balancer might happen to hit pod 2 and falsely PASS. You must:

1. **Warm up each pod's cache** with T1 while active.
2. Record instance/region via **test-only response headers or controlled tracing**, never using production user identifiers.
3. Commit revoke at the AS, triggering events/bus if applicable.
4. Send probes **directly to each permitted test pod** or via verifiable gateway sticky routing.
5. Measure **each pod's last-accept timestamp** against the security deadline.
6. Test newly scaled-up pods, restarted pods, and pods that missed events.
7. Verify token U is not rejected by an overly broad cache invalidation.

If direct routing to individual pods is impossible, use **instrumentation/chaos probe coverage** to confirm the set of instances was covered rather than reporting “all pods PASS” after observing only one host.

## 24. Multi-region: AS replication lag temporarily defeats revocation

A system using ASs in two regions:

```mermaid
flowchart TB
    C[Client and test probes] --> R1[RS Region A]
    C --> R2[RS Region B]
    R1 --> A1[AS Region A]
    R2 --> A2[AS Region B]
    A1 --> P[(Authoritative token store A)]
    A2 --> Q[(Replica token store B)]
    P -. Replication with lag .-> Q
    S[Revoke request] --> A1
```

Key test:

```text
t0: T1 active ở cả regions.
t1: AS A commits revoke(T1).
t2: AS B replica lag nên có thể chưa thấy revoke.
t3: RS B gọi AS B, nhận active:true (stale state).
t4: Replication bắt kịp.
t5: RS B phải không tiếp tục accept vượt budget.
```

**Do not assert only eventually 401.** You need to know:

- Which AS region is authoritative for revocations?
- How long can an AS replica lag before it must **reject or route to a sufficiently fresh source**?
- Does RS B cache `active:true` received from a stale replica, and from when is TTL calculated?
- When AS B loses contact with primary, does it keep returning positives indefinitely?
- Does AS failover/geo-routing route to a **trusted, right-issuer/token-state** endpoint?
- Is there an outbox/event-stream reconciliation mechanism after partitions?

**If policy requires near-instant revocation, eventual-consistency replica reads without freshness guarantees must change architecturally.** A test can only prove the chosen SLO under specific failure modes—it cannot magically make consistency strong.

## 25. Event-driven invalidation: testing duplicates, loss, reordering, and backlog

A design may use a **transactional outbox** at the AS to emit invalidations to RS caches:

```mermaid
sequenceDiagram
    autonumber
    participant A as AS revoke transaction
    participant DB as Token state + outbox
    participant Q as Durable event bus
    participant R1 as RS cache A
    participant R2 as RS cache B
    A->>DB: Mark revoked and insert outbox atomically
    DB-->>A: Commit
    DB->>Q: Outbox publisher delivers event
    Q-->>R1: Revoke T1 version 9
    Q-->>R2: Delayed / duplicate / reordered
    R1->>R1: Invalidate / apply tombstone
    R2->>R2: Reconcile version and invalidate
```

Event test matrix:

| Fault injection | Assertion |
| --- | --- |
| Event delivered once | RS cache T1 invalidated within SLO |
| Event delivered **2–3 times** | Idempotent, never rolls back state |
| Event v9 arrives before v8 | Does not revert token from revoked to active via older event |
| Consumer down for 30 seconds | On recovery, replays/reconciles; stays within security policy |
| Message goes to DLQ | Alert and recovery mechanism exist, never silent |
| AS commits yet publisher fails | Outbox retains event for retry |
| Publisher sends yet ACK lost | Duplicates handled |
| Consumer invalidates while old loader runs | Tombstone/generation blocks stale reinsert if contracted |
| Event carries only token record ID | RS finds key via trusted index/epoch or TTL; raw token unnecessary on bus |
| Client revokes grant G1 with multiple tokens | Event fan-out/invalidation matches grant scope |

**Outbox/event schemas and monotonic versions are internal designs**, not required parts of RFC 7009 or RFC 7662. If a system lacks an event stream, test **TTL-based staleness SLOs** rather than assuming Kafka must exist.

## 26. Testing revocation authorization: Clients must not revoke arbitrary tokens

A seemingly simple revoke API can become a **denial-of-service** vector if Client A is allowed to revoke tokens issued to Client B without authorization:

```text
Client A:
    access_token = T_A
Client B:
    access_token = T_B

Client A sends revoke(T_B)

Expected:
    AS checks caller/token ownership or delegated permission.
    T_B must remain active when Client A is unauthorized.
```

**Never judge by status code alone**: the AS may return the same `HTTP 200` to avoid token enumeration, yet **T_B's state must not change**. Tests should:

1. Issue two active tokens in separate test tenant/client partitions.
2. Have Client A call the revocation endpoint with `T_B`.
3. Verify AS response does not disclose existence.
4. Introspect T_B from an **authorized RS caller**—still active.
5. Protected API with T_B and valid audience/scope—still accepted.
6. Audit records **unauthorized revocation attempt** without logging raw tokens.

If AS policy includes **admin revocation privileges**, create a separate fixture for the admin actor and assert exact scope and approval/audit, rather than mixing with ordinary Client A.

## 27. Testing grant scope: password change, user logout, Client disable

Not every revocation starts with a Client's `POST /revoke`. Triggers may include:

```text
Account password change
User signs out of all devices
Security team disables account
OAuth Client deactivated
Organization membership revoked
Refresh token reuse incident
AS administrator revokes consent/grant
```

Each trigger needs a **state transition test** and **fan-out assertion**:

| Trigger | System must define | Test |
| --- | --- | --- |
| Device A logout | Which tokens/sessions/grants get revoked? | A blocked; device B blocked only if policy requires |
| Global logout | Which security epochs/grants are cancelled? | All affected RSs stop accepting within SLO |
| Password change | Are sessions/tokens revoked? | Per policy; never assume the RFC does it automatically |
| Disable user | Do access tokens/user grants become inactive? | End-to-end introspection/RS |
| Disable Client | Are previously issued tokens invalidated? | Client/token-state policy |
| Remove tenant membership | How do tenant-bound/multi-membership tokens change? | Tenant access blocked, not just active token |
| Refresh family reuse | Are the refresh family and access tokens invalidated? | Family lineage + RS validation |

**Do not assume “password change always revokes all OAuth access tokens” or “logout only clears cookies so it's enough”.** Those are AS/application policy decisions that must be explicitly defined and tested.

## 28. Testing grant/family revocation with refresh rotation

A grant G1 has:

```text
G1
 ├─ access token T_orders
 ├─ access token T_billing
 └─ refresh family:
       R1 -> R2 -> R3
```

Suppose the AS policy states: when **reuse of already-rotated refresh token R1** is detected, the AS invalidates **the refresh family and access tokens tied to grant G1**.

Test flow:

1. Valid Client uses R1 to get T_new/R2; AS **atomically** rotates R1→R2.
2. Replay R1 outside the allowed retry window (per AS policy).
3. AS detects the reuse event via state/lineage, not token string formatting.
4. AS executes grant/family revocation with exact scope, idempotently.
5. Introspection of R2/T_orders/T_billing/T_new (if in scope) reflects policy state.
6. Orders/billing RSs stop accepting affected access tokens within the SLO.
7. Unrelated grant G2 is unaffected.
8. Events/observability never leak raw refresh tokens.

**Note:** **Refresh rotation replay detection does not prove who the attacker is**: two R1 requests can stem from a race or a Client network retry. Tests verify the **AS security response per contract**, without labeling the actor malicious.

**Do not apply refresh-token family logic to repeated use of a bearer access token**: a Bearer access token is legitimately used across many API requests until expiry/revocation. Reuse of a rotated refresh token and reuse of an access token are two distinct models.

## 29. Testing sender-bound tokens: revocation does not replace DPoP/mTLS verification

With a **DPoP-bound opaque access token** (RFC 9449), the AS may publish `cnf.jkt` via introspection. The RS must verify **proof per request**:

```text
Token T_dpop:
  active = true
  cnf.jkt = thumbprint(K_client)

Request:
  Authorization: DPoP T_dpop
  DPoP: signed proof JWT
```

Matrix:

| Token state | DPoP proof | Expectation |
| --- | --- | --- |
| Active | Valid signature/binding/`ath`/`htm`/`htu`/freshness/`jti` | Can authenticate then continue authorization |
| **Revoked** | Completely valid proof | **Deny** |
| Active | Missing proof | Deny if token profile requires binding |
| Active | Proof wrong key | Deny |
| Active | Replayed `jti` | Deny per replay window |
| Revoked | AS timeout after cache expired | Fail closed, never treat proof as replacing introspection |

For **mTLS-bound tokens (RFC 8705)**, compare `cnf["x5t#S256"]` against the authenticated Client→RS TLS peer cert; **never confuse with the RS→AS client authentication certificate**. Test revoked token even with valid cert, active token with wrong cert, and gateway header spoofing.

**Once a sender-bound token is revoked, proving the Client still holds the private key/certificate does not make the token active again.** Revocation state and sender binding are independent.

## 30. Scope, audience, issuer, and tenant must still be tested after revocation tests

A revocation test is meaningful only if the token initially had valid access to the protected operation:

```text
active = true
issuer = trusted AS
audience contains orders-api
scope contains orders.read
tenant authorization permits target tenant
object owner policy permits order
sender binding valid if required
```

Test mistake:

```text
T_revoke has aud=billing
Test GET /api/orders/42 with T_revoke -> 401
Revoke T_revoke
Test GET /api/orders/42 with T_revoke -> 401
Conclusion "revocation works"   # SAI!
```

The token had the wrong audience from the start. A **pre-revoke positive control** is required. Add controls:

- Active token with right issuer yet missing `orders.read` yields **403**, not a substitute for revoke tests.
- Active token with right scope yet wrong tenant/object yields **403/404**, not a substitute for revoke tests.
- Active token with valid auth context yet wrong AS caller secret yields **verification unavailable**.
- Naturally expired tokens are rejected without needing revocation.
- Active, authorized token U remains accepted after T is revoked.

Tests must assert not just HTTP status, but also **the reason at the checking layer, blocked side effects, and AS token state**.

## 31. Organizing the test pyramid: fake, stub AS, real AS, and chaos

No single test type suffices for revocation. Layering:

| Layer | Common tools | Proves | Does not prove |
| --- | --- | --- | --- |
| **Unit test token state** | JUnit, fake Clock, state repository | Transition/revoke rules inside AS | HTTP contract, network |
| **Unit test RS policy** | Fake `OpaqueTokenIntrospector` | RS rejects inactive, skips business logic | Whether AS actually revokes |
| **RS HTTP filter integration** | MockMvc/Spring context + fake/stub | Spring Bearer filter, 401 challenge, route permissions | Full AS token lifecycle if only fake |
| **AS API contract test** | Real test AS or HTTP stub contract | RFC 7009/7662 request/response, caller auth | Distributed RS/DB cache behavior |
| **End-to-end integration** | AS+RS+test data, TLS/client identities | Revoke→introspect→protected request | Multi-region/partition if no fault injection |
| **Distributed/fault test** | Containers, network proxy, controlled event delays | TTL, replica lag, outages, propagation SLO | Unsimulated failure modes |
| **Production canary/monitoring** | Safe synthetic identities/probes | Real-world symptoms and SLOs | Does not replace pre-production security tests |

**Spring Security Test `opaqueToken()` post-processor** fabricates an authentication to easily test controllers/authorization. It **can bypass the introspector and HTTP AS**, so **a test using only `opaqueToken()` must never be used to conclude end-to-end revocation works**.

**Never run destructive revoke tests with real users' tokens.** Test fixtures belong in isolated environments with teardown/retention and protected test credentials.

## 32. Java example: a fake introspector with revocable state

To test the **RS authentication path when state changes**, you can use a fake `OpaqueTokenIntrospector`. The Java 17 sample below **does not replace an AS**; it simulates an active→inactive transition:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RevocableFakeIntrospector
    implements OpaqueTokenIntrospector {

  public static final String TEST_TOKEN = "otk-test-revocable-1";

  private final AtomicBoolean revoked = new AtomicBoolean(false);
  private final AtomicInteger calls = new AtomicInteger();
  private final Instant expiresAt;

  public RevocableFakeIntrospector(Clock clock) {
    this.expiresAt = Instant.now(clock).plusSeconds(600);
  }

  public void revoke() {
    revoked.set(true);
  }

  public void reset() {
    revoked.set(false);
    calls.set(0);
  }

  public int callCount() {
    return calls.get();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    calls.incrementAndGet();
    if (!TEST_TOKEN.equals(rawToken) || revoked.get()) {
      throw new BadOpaqueTokenException("Inactive test access token");
    }

    return new DefaultOAuth2AuthenticatedPrincipal(
        "test-user-17",
        Map.of(
            "sub", "test-user-17",
            "iss", "https://auth.example.test",
            "aud", List.of("https://orders.example.test"),
            "scope", "orders.read",
            "exp", expiresAt),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
  }
}
```

This is a **test double**:

- `AtomicBoolean` simulates authoritative state flipping from active to revoked.
- `TEST_TOKEN` is solely a **synthetic** credential.
- No HTTP, database, grant state, or caller authentication.
- `reset()` is used when fixtures need independent state; **no such “unrevoke” API exists at a production AS**.
- You must **configure SpringFilterChain to use this bean**; merely instantiating the object in a test without wiring it into the filter is useless.
- If the RS has a positive cache, fake revoke **does not automatically invalidate the cache**, which is precisely a scenario to test separately.

**Never use this fake code in production profiles**; restrict the bean to test scope/`@TestConfiguration` and ensure production startup cannot select it via any header or Client input.

## 33. Spring MockMvc: testing the real Bearer path with a fake introspector

Example **test skeleton using Spring Boot 3.x/Security 6.x**, assuming the app injects an `OpaqueTokenIntrospector` bean into its API `SecurityFilterChain`. In test scope, **register exactly one fake bean** of a subtype implementing `OpaqueTokenIntrospector`:

```java
@TestConfiguration
class SingleIntrospectorTestConfig {
  @Bean
  @Primary
  RevocableFakeIntrospector revocableFakeIntrospector() {
    return new RevocableFakeIntrospector(Clock.systemUTC());
  }
}
```

The RS's Spring security configuration must receive that exact bean via dependency injection, e.g. (add appropriate Spring imports in your application):

```java
@Bean
SecurityFilterChain apiChain(
    HttpSecurity http,
    OpaqueTokenIntrospector introspector) throws Exception {
  return http
      .securityMatcher("/api/**")
      .authorizeHttpRequests(auth -> auth
          .requestMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque.introspector(introspector)))
      .build();
}
```

In an HTTP test via MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.containsString;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(SingleIntrospectorTestConfig.class)
class RevocationFilterIntegrationTest {
  @Autowired MockMvc mvc;
  @Autowired RevocableFakeIntrospector fake;

  @BeforeEach
  void beforeEach() {
    fake.reset();
  }

  @Test
  void previouslyValidTokenIsRejectedAfterRevocation() throws Exception {
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + RevocableFakeIntrospector.TEST_TOKEN))
        .andExpect(status().isOk());

    fake.revoke();

    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + RevocableFakeIntrospector.TEST_TOKEN))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")));
  }
}
```

**Conditions for the test above to run:** There is an **`/api/orders/42` Controller fixture returning 200**, Spring MVC/Security test dependencies, compatible route/service ownership policy, proper security chain, and no other production introspector bean **explicitly wired** bypassing the test bean. This test checks the **RS authentication filter and fake state transition**, **not the RFC 7009 endpoint or real AS token store**.

**Common pitfalls:** In projects already having multiple `OpaqueTokenIntrospector` candidates or a custom security chain with an explicitly wired delegate, `@Primary`/`@Qualifier` must be designed consistently and the test must prove the fake bean itself was called. **Never register multiple `@Primary` beans simultaneously assignable to `OpaqueTokenIntrospector`**. When caching exists, reset/flush between tests or isolate contexts to prevent state leaks.

## 34. RFC 7009/7662 HTTP contract tests with a real test AS

To test that the AS truly handles revocation, use an **AS instance in a test environment** where grant/token state can be reset via a protected **test administration API**. A test scenario might be:

```text
1. POST /oauth2/token hoặc controlled test issuance
   -> receive synthetic access token T1
2. POST /oauth2/introspect T1 as rs-orders
   -> HTTP 200, active=true
3. GET /api/orders/42 T1
   -> success after scope/object checks
4. POST /oauth2/revoke token=T1 as authorized Client
   -> HTTP 200
5. Query AS state/admin trace for authoritative revoke commit
   -> committed state version
6. POST /oauth2/introspect T1 as rs-orders
   -> HTTP 200, active=false once visibility contract holds
7. GET /api/orders/42 T1
   -> 401 Bearer invalid_token within RS propagation budget
8. POST /oauth2/revoke T1 again
   -> idempotent 200, still inactive
9. Introspect and call unrelated token U
   -> remains active and accepted
```

### Illustrative HTTP/CLI with fake credentials

```bash
# Chỉ dùng trên test AS với synthetic credentials.
# Trong thực tế phải tránh command-line secret/history và debug output
# có raw token trong logs/artifacts; dùng secret injection an toàn.

curl --silent --show-error --fail-with-body \
  --user "rs-orders:<TEST_SECRET>" \
  --data-urlencode "token=otk_test_T1" \
  --data-urlencode "token_type_hint=access_token" \
  "https://auth.test.example/oauth2/introspect"

curl --silent --show-error --fail-with-body \
  --user "test-client:<TEST_SECRET>" \
  --data-urlencode "token=otk_test_T1" \
  --data-urlencode "token_type_hint=access_token" \
  "https://auth.test.example/oauth2/revoke"
```

**This is an illustrative API operation guide, not a production-ready CI script.** Depending on curl version `--fail-with-body` may not be available, and you must consider the AS's token endpoint authorization flow/Client authentication. **Never pass actual secrets via command lines in shared environments**, avoiding shell history/process inspection/CI logs.

If the test AS is only **WireMock/mock HTTP**, you can test RS responses for each state, yet **you do not prove the AS database changes on revoke** unless the stub implements a dedicated state machine. Best practice is separating **AS contract integration** from **RS filter integration**, plus having at least one E2E test using real AS state.

## 35. Fault injection: an AS outage must not be treated as a revoked token

A test doing `revoke(T1)` and seeing RS return 401 can **falsely PASS** if the AS is down and the RS collapses all introspection errors into `invalid_token`. To prevent that, test failures individually:

| Injected fault | Expected signal | Security assertion |
| --- | --- | --- |
| AS returns `active:false` | Token inactive | Reject, Bearer `invalid_token` per profile |
| AS read timeout before first byte | No token state response | Fail closed, do not record “revoked” |
| AS drips response past total deadline | Deadline/cancellation | Never auto-accept stale cache |
| TCP connect timeout | Cannot connect | Fail closed, bounded retries |
| TLS verification failure | Cannot authenticate AS endpoint | Never skip TLS to fall back |
| AS HTTP 401 due to wrong RS caller secret | Caller auth failure | Never treat user token as revoked |
| AS HTTP 429 | Rate limit | Retry per budget/jitter, no stampede |
| AS HTTP 500/503 | Dependency failure | Never cache fake active/inactive |
| AS returns 200 JSON missing `active` | Contract violation | Never default to active:true |
| AS returns `active` as string | Invalid type | Reject, never coerce arbitrarily |
| Redis/L2 cache outage | Cache dependency failure | Call AS if possible; else fail closed |
| Token-store replica lag | Stale state risk | Measure propagation, stay within revoke SLO |
| Event bus partition | Delayed invalidation | TTL/tombstone/recovery per policy |
| AS revoke request timed out | Client unsure if committed | Retry idempotently per protocol, verify state after recovery |
| T1 revoked, U still active | Right scope | T1 rejected and U succeeds |

**The RS's HTTP status when the AS is unavailable depends on the app/Spring version.** You can design `503 verification_unavailable` when a custom handler distinguishes dependency errors, yet **never claim every Spring Resource Server returns 503 by default**. Tests must assert the **actual code defined by your system contract** and strictly forbid the protected Controller from executing before verification is confirmed.

### Do not assume read timeout is the total deadline

A blocking HTTP client's `read timeout` usually bounds **waiting to read a single I/O interval**, not always the entire request deadline. Tests should inject all three:

```text
Case A — slow first byte:
  AS accepts connection, waits longer than read timeout,
  then sends JSON.

Case B — slow-drip:
  AS sends one byte/chunk before each read timeout boundary,
  but total response lasts longer than API deadline.

Case C — pool saturation:
  Requests wait for HTTP connection pool slot before reading.
```

Results must prove **connect/read/pool/total budgets** are genuinely enforced by the HTTP client used by the introspector. Never increase positive cache TTL when the AS is slow if doing so exceeds the **revocation SLO**.

## 36. Full revocation testing matrix

The groups below use **synthetic tokens**, controllable AS/RS configs, and **assert per contract**. Some cases apply only when the system has grant families, distributed caches, multi-region setups, or sender-constrained tokens.

| ID | Scenario | Main expectation |
| --- | --- | --- |
| RV01 | T1 active with right audience/scope before revoke | AS active=true, RS 200 when object policy passes |
| RV02 | Authorized Client calls revoke(T1) | RFC 7009 200, AS commits state |
| RV03 | Introspect T1 after revoke/visibility | HTTP 200 + `active:false` |
| RV04 | Protected API with T1 after security deadline | Reject, usually 401 `invalid_token` |
| RV05 | Revoke T1 a second time | Idempotent; token never becomes active again |
| RV06 | Revoke unknown token | RFC 7009 success response avoiding token enumeration |
| RV07 | Missing `token` parameter | `invalid_request` per revocation endpoint contract |
| RV08 | Invalid `token_type_hint` | AS does not trust hint as token type |
| RV09 | Wrong hint yet real token T1 | Finds right token if AS supports that type |
| RV10 | Unsupported token type | `unsupported_token_type` when AS uses RFC errors |
| RV11 | RS caller introspects revoked token | No positive authentication |
| RV12 | Client A revokes token B without permission | B remains active per AS authorization policy |
| RV13 | Admin authorized to revoke B | B inactive; audit actor/purpose |
| RV14 | Confidential Client authentication fails | Does not mutate token state |
| RV15 | HTTP 200 revoke yet AS persistence failed | Test transaction integrity / never falsely report success |
| RV16 | Two concurrent revoke calls | Terminal revoked, never reverts to active |
| RV17 | Revoke response lost after DB commit | Client retry does not corrupt state |
| RV18 | Revoke access token, related refresh token | Per AS token/grant cascade policy |
| RV19 | Revoke refresh token R1 | R1 cannot refresh, access tokens per contract |
| RV20 | Revoke grant G1 containing T1/T2 | Affected tokens inactive within SLO |
| RV21 | Revoking G1 does not affect unrelated G2 | U remains valid |
| RV22 | Refresh family R1→R2 reuse | Revoke family per policy, do not infer actor |
| RV23 | T1 expires naturally at `exp` without revoke | Expired, distinct from explicit revoke |
| RV24 | Revoke T1 with 10 minutes left on `exp` | Revocation blocks before natural expiry |
| RV25 | T1 revoked then clock steps backward | Does not reactivate |
| RV26 | Positive cache hit before revoke | Baseline warm cache |
| RV27 | Positive cache within TTL after revoke | Staleness within security budget |
| RV28 | Cache TTL expires, AS returns inactive | Reject |
| RV29 | Cache TTL expires, AS times out | Fail closed, no stale positive |
| RV30 | `expireAfterAccess` resets TTL on revoked token | Hard cap/TTL test catches bug |
| RV31 | Cache key is `sub` only | Test detects mixing state of tokens T1/U |
| RV32 | Cache HMAC key rotation | Cold misses do not allow revoked |
| RV33 | Old active response from RS cache loader arrives after revoke event | Fencing/tombstone or TTL policy blocks resurrection |
| RV34 | Duplicated invalidation event | Idempotent |
| RV35 | Out-of-order invalidation event | State version does not move backward |
| RV36 | Lost event/consumer down | Replay/reconcile/TTL preserves SLO |
| RV37 | AS outbox publisher fails | Transaction outbox retains event for retry |
| RV38 | RS pods A/B/C each have warm cache | Every pod rejects within SLO |
| RV39 | New RS pod scales up after revoke | Does not receive stale active from shared cache |
| RV40 | AS Region B replica lag | Does not exceed regional staleness policy |
| RV41 | AS Region B partitioned from primary | Fail-closed or proper read-consistency policy |
| RV42 | Trusted AS failover | Issuer/state consistency is not swapped |
| RV43 | AS HTTP 200 missing `active` | Contract violation, never accept |
| RV44 | AS HTTP 401 due to wrong RS secret | Dependency error, do not treat T1 as revoked |
| RV45 | AS 5xx/read/connect timeout | Fail closed and classify operationally |
| RV46 | AS returns active true yet wrong issuer/aud | Reject even though token not revoked |
| RV47 | Active token missing required scope | 403, do not mistake for revoke |
| RV48 | Active token wrong tenant/object owner | 403/404 policy, do not mistake for revoke |
| RV49 | Active DPoP-bound T1 and valid proof | Authenticated per profile |
| RV50 | Revoked DPoP-bound T1 yet valid proof | Reject revoked token |
| RV51 | Revoked mTLS-bound T1 yet valid certificate | Reject |
| RV52 | Wrong sender proof while T1 still active | Reject binding, does not prove revoke |
| RV53 | `Client→RS` missing Bearer credential | 401 challenge, do not call revoked |
| RV54 | Revoke T1 using unauthorized Client credentials | State of T1 unchanged |
| RV55 | AS revocation endpoint returns 429/503 | Bounded client retry, never assume revoked |
| RV56 | Real request mid-execution when revoke commits | Per operation admission/commit policy |
| RV57 | Long-lived WebSocket/stream after revoke | Re-auth/termination per contract |
| RV58 | Background job holds old token | Cannot continue past delegation policy |
| RV59 | Raw bearer/refresh token appears in logs/test artifacts | Security test must FAIL |
| RV60 | API side effect still occurs after revoked token rejection | Test FAILS, roll back security path |
| RV61 | Two RSocket/gRPC/HTTP API transports | Each transport enforces revocation contract |
| RV62 | AS clock skew, wrong RS local clock | Token policy does not bypass state/expiry |
| RV63 | Custom Spring filter chain not using target introspector | Integration test detects |
| RV64 | MockMvc `opaqueToken()` returns fake principal | Not accepted as E2E revocation evidence |

**Minimum for initial release**: RV01–RV06, RV11–RV12, RV16–RV17, RV23–RV30, RV38, RV43–RV48, RV59–RV60, RV63–RV64. Then expand according to deployed features (grant families, event bus, sender binding, multi-region).

**Evidence rule:** State clearly for each case how many layers actually ran. A unit test with a fake introspector must not be labeled “AS RFC7009 conformance”. An AS contract test must not be labeled “all RS pods blocked the token”.

## 37. Case study: revoked token still reads orders via pod B cache

### 37.1. System and requirements

A hypothetical SaaS platform has:

- **AS:** `https://auth.example.test`, authoritative token-state source.
- **RS:** `orders-api` across 6 pods in 2 regions.
- **Opaque access token:** max 10-minute lifetime; `aud=orders`, `scope=orders.read`.
- **Introspection:** RS calls AS per RFC 7662 with dedicated RS caller credentials.
- **Local cache:** Caffeine positive introspection max TTL 3 seconds.
- **Event bus:** AS outbox emits invalidations when tokens/grants are revoked.
- **Business authorization:** requires order tenant and owner.
- **Revocation SLO:** no RS accepts a new authentication request with token T after **5 seconds from AS revoke commit** under published SLO conditions.

**Incident:** The security team revokes token T1 when a user loses a device. T1 still reads an order in region B **7 seconds after commit**, even though region A AS introspection already returns `active:false`.

### 37.2. Investigation trace

```text
10:00:00.000 AS primary commit revoke(T1), version=9
10:00:00.120 outbox publishes revoke event
10:00:00.310 orders-api pod-A invalidates T1
10:00:00.450 orders-api pod-B receives revoke event
10:00:00.460 pod-B removes cached entry
10:00:00.510 delayed introspection response started before commit:
             active=true, snapshot_version=8
10:00:00.520 pod-B cache loader writes active=true
10:00:07.050 pod-B still accepts T1
```

This is a **hypothetical test scenario**, not a standard OAuth trace. `snapshot_version` is system-internal metadata, not an RFC 7662 required field.

**Combined root causes:**

1. The revoke event deleted the entry yet **did not protect against an in-flight loader re-writing stale state**.
2. The cache used `expireAfterAccess(3s)`, so continuous accesses **reset the TTL**, extending the positive snapshot.
3. The old test sent only a single post-revoke request through the load balancer, which happened to hit pod-A and got rejected.
4. Metrics lumped `active:false` and AS timeouts into `invalid_token`, starving the investigation of data.

### 37.3. Minimal regression test that must catch the bug

```mermaid
sequenceDiagram
    autonumber
    participant T as Test orchestrator
    participant A as AS primary
    participant L as Pod B cache loader
    participant E as Event bus
    participant C as Pod B cache
    T->>L: Start introspection T1, hold AS result
    L->>A: Read state active before revoke
    T->>A: Revoke T1, await authoritative commit
    A->>E: Publish revoke version 9
    E-->>C: Invalidate / tombstone T1 version 9
    T->>L: Release delayed active=true version 8
    L->>C: Attempt cache write
    Note over C: Drop stale write; no active resurrect
    T->>C: Request T1 after security deadline
    C-->>T: No valid positive entry
```

**Test recipe:**

1. Issue T1 with full rights and at least 5–10 minutes remaining lifetime.
2. Warm up each pod; verify baseline 200.
3. Inject a **barrier/latch** after AS state read before returning the response to RS, rather than relying on random network sleeps.
4. Commit revoke and await invalidate/tombstone event per contract.
5. Release delayed loader; verify it does not re-write `active:true` if the version is older.
6. Probe **pod-B, other pods, and regions** up to the security deadline.
7. Verify AS introspection of T1 returns inactive from the authoritative source.
8. Verify unrelated token U stays active and routes successfully.
9. Verify zero business write/read side effects for T1 after the deadline.
10. Verify cache TTL is genuinely **expire-after-write/per-entry hard cap**, never auto-extending on access.

If the architecture **lacks versions/tombstones**, tests must still prove eventual rejection within the TTL bound and **never claim instant blocking**. Rather than relaxing the assertion to “7 seconds is fine”, reconcile with the approved SLO.

### 37.4. Lesson from the case study

A `POST /revoke → 200` test and an `AS /introspect → active:false` test can **both PASS**, while an RS cache **still permits the revoked token**. Revocation is an **end-to-end property of the distributed system**, not solely of the AS. Every test must specify **how far AS state, cache, RS authentication, and business authorization** were verified.

## 38. Observability and privacy when testing revocation

Revocation tests can accidentally leak **access tokens, refresh tokens, RS caller credentials, and user metadata** if raw HTTP requests/responses are written to CI artifacts.

### 38.1. Logging a safe test event

```json
{
  "test_run_id": "revocation-ci-2027-001",
  "scenario": "revoke-cache-pod-b",
  "issuer_ref": "as-primary-test",
  "resource_server": "orders-api",
  "region": "region-b",
  "instance_ref": "pod-b",
  "token_test_ref": "fixture-T1",
  "as_state_version": 9,
  "decision": "DENY",
  "reason_class": "REVOKED_CONFIRMED",
  "request_id": "req-82b2",
  "latency_ms": 140
}
```

This is an **illustrative test audit schema**, not an RFC. `token_test_ref` is a **fixture ID not usable as an access token**, not a raw token and not by default a global HMAC fingerprint able to track users.

**Never log**:

- Real HTTP `Authorization: Bearer ...` or `Authorization: Basic ...`.
- `refresh_token` form values, DPoP proofs, Client private keys.
- HMAC keys or cache keys usable to broadly correlate production users.
- Unnecessary emails, subject/names, or tenant metadata in CI reports.
- Full heap dumps/Redis dumps/token-store rows containing secrets.

### 38.2. Metrics that distinguish revocation from outages

| Example metric name | Purpose |
| --- | --- |
| `as_revocation_request_total` | Count revocation API attempts by caller class/outcome |
| `as_revocation_commit_total` | Count authoritative state commits |
| `as_introspection_inactive_total` | Inactive tokens per AS response, without guessing reason |
| `rs_invalid_token_total` | Bearer tokens rejected at protected APIs |
| `rs_introspection_unavailable_total` | Timeouts/5xx/Caller auth failures |
| `rs_positive_cache_hit_total` | Monitor cache usage |
| `rs_cache_invalidation_total` | Received and processed revoke events |
| `rs_cache_stale_write_dropped_total` | Revoke-vs-load fencing works |
| `revoke_commit_to_last_accept_ms` | End-to-end propagation observations |
| `as_replica_lag_ms` | Region consistency risk |
| `refresh_reuse_detected_total` | Refresh rotation/family-specific events |
| `rs_protected_side_effect_after_revoke_total` | High-severity regression signal, if measurable |

These metric names are **not Spring/Micrometer built-ins**. Avoid labeling by raw tokens, `sub`, email, grant ID, or arbitrary tenant ID due to **high cardinality/privacy**; use issuer alias, region, RS, outcome class, and low-cardinality config version.

### 38.3. Test reports must describe evidence

A useful report:

```text
Scenario ID: RV38 multi-pod revocation
AS source-of-truth commit: verified
AS introspection active:false: verified
RS pod-A: rejected by 0.9s
RS pod-B: rejected by 1.8s
RS pod-C: rejected by 2.7s
SLO 5.0s: PASS for tested instances/conditions
Unrelated token U: accepted
AS outage: not triggered in this scenario
Raw tokens in logs/artifacts: none detected
Coverage limitation: this run did not simulate region-wide partition
```

**Never write “guaranteed revocation under all failures” from one test run.** List what was measured, what was not measured, and the cache/policy/infrastructure versions.

## 39. Production checklist and runbook when revocation has not taken effect

### 39.1. Pre-release checklist

| Check | PASS criteria |
| --- | --- |
| Do test tokens have profile-appropriate entropy/lifetime? | Issued from test AS with future exp |
| Does AS revoke endpoint comply with RFC 7009? | 200 success/idempotence, handles caller and unknown token |
| Is AS token-state commit atomic? | DB transaction/revoke state test |
| Are access vs refresh vs grant scopes defined? | Contract fixtures and cascade tests |
| Is AS introspection active accurate before/after revoke? | RFC 7662 authorized-caller tests |
| Is `active:false` prevented from being coerced to expired reason? | Response/error classification tests |
| Do RS protected routes block revoked tokens? | Real Bearer header filter integration |
| Is a pre-revoke positive control asserted? | Baseline 200 + service invoked |
| Is there an unrelated token U control? | U stays active and allowed |
| Are AS timeouts kept distinct from revoked? | Fault injection with typed errors |
| Is cache TTL capped by exp/revoke policy? | Fake Clock/Ticker tests |
| Does expired cache avoid stale-if-error? | AS unavailable after TTL test |
| Does `expireAfterAccess` avoid prolonging state? | Repeated-hit expiry tests |
| Do invalidation events have authenticated origins? | Producer/consumer ACL tests |
| Are duplicate/reordered/lost events handled? | Chaos tests + recovery |
| Is revoke vs in-flight loader race handled? | Deterministic barrier test |
| Is multi-pod/region coverage real? | Direct probe/trace instance matrix |
| Does replica lag stay within revoke budget? | Region failure tests |
| Do HMAC cache keys avoid leaking raw tokens? | Synthetic cache dump inspection |
| Is cache write access protected? | Redis ACL/integrity review |
| Is sender-binding still enforced per request? | DPoP/mTLS negative tests |
| Are tenant/audience/scope/object rights still enforced? | Cross-boundary negative tests |
| Do clients avoid infinite refresh/retry? | Refresh rotation, timeout, idempotence tests |
| Are Spring beans/`SecurityFilterChain` wired right? | Verify actual introspector in HTTP integration |
| Are CI reports free of tokens/secrets? | Redaction and artifact scan |
| Is SLO measured from commit to last-accept? | Definition + instrumentation reviewed |
| Are emergency revoke and rollback runbooks ready? | Operational owner/sign-off |

### 39.2. When AS reports revoke succeeded yet RS still accepts T1

**Step 1 — Scope the issue:**

1. Verify the Client/admin caller had permission to revoke and the **AS committed** T1/grant state; **HTTP 200 alone is insufficient**.
2. Call introspection via an **authorized test RS caller** against the authoritative AS endpoint to observe post-commit `active`.
3. Distinguish revoked T1 from another token T2 of the same subject with its own grant/token.
4. Identify which **RS pods, regions, cache namespaces, and policy versions** still accept.

**Step 2 — Identify the stale path:**

5. Check **positive cache remaining TTL** and whether `expireAfterAccess` resets are occurring.
6. Check **in-flight introspection** completing after revoke, whether invalidation events arrived, and whether tombstones/fencing exist.
7. Check **AS replica lag, L2 cache replication, and regional failover** for overly stale reads.
8. Check **JWT/opaque mixed-mode routing**: whether any route skips introspection.
9. Check **Spring SecurityFilterChain** uses the right introspector/bean; avoid testing a mock bean by mistake.

**Step 3 — Contain without failing open:**

10. If staleness exceeds budget, consider **flushing affected cache namespaces, reducing TTL, or forcing online validation** on relevant routes per a reviewed plan.
11. When the AS cannot verify, **fail closed**; never allow merely because the token used to be active.
12. Never ask users/Clients to paste raw Bearer tokens into incident tickets, Slack, or logs.
13. If tokens/caller secrets may have leaked, execute **secrets/token/grant revocation per scope of evidence**, not merely rotating the HMAC cache key.

**Step 4 — Regression and recovery:**

14. Create a deterministic test for the exact race/region/secret/version that caused the incident.
15. Run **positive control T1 before revoke and unrelated token U after revoke** to rule out false positives.
16. Check every RS route/transport enforcing auth (HTTP, worker, WebSocket per design).
17. Measure from **AS commit to last-accept**, with defined clock uncertainty and SLO.
18. Update AS–RS contract, event recovery, cache TTL, metrics, and test suite.

### 39.3. Anti-patterns to eliminate

1. **“POST /revoke returns 200 so every RS blocked it.”** No: propagation/cache still apply.
2. **“Unknown tokens should return 404 on revoke.”** Usually violates RFC 7009 privacy semantics.
3. **“Revoking an access token always revokes all refresh tokens.”** Depends on AS policy and RFC semantics.
4. **“Revoking a refresh token needs no checks on same-grant access tokens.”** Test the cascade contract if supported.
5. **“T1 got 401 before revoke yet post-revoke test still PASSES.”** False positive.
6. **“No control U is needed.”** False: everything might fail due to an outage.
7. **“`active:false` only means the token was revoked.”** False: unknown/expired/caller policy.
8. **“AS HTTP 401 from wrong RS credentials proves T1 was revoked.”** False.
9. **“AS timeout means the token is inactive.”** No state evidence, even though RS must fail closed.
10. **“RS HTTP 403 after revoke proves token authentication failed.”** False: might be missing scope.
11. **“Token expiring naturally during the test doesn't matter.”** Can mask revocation bugs.
12. **“One request through a load balancer proves all pods reject.”** False.
13. **“Two regions sharing a database name share instant state.”** False: replication lag.
14. **“A cache hit with `active:true` is trustworthy forever when AS is down.”** Fail-open.
15. **“`expireAfterAccess` is a harmless optimization.”** Can prolong stale positives.
16. **“Deleting cache prevents in-flight loaders from writing back.”** False without fencing/tombstones.
17. **“An event bus guarantees instant invalidation.”** False: lag, loss, reorder, duplicates.
18. **“Refresh reuse always proves an attacker.”** False: can be a race/lost response.
19. **“Repeated bearer access token use automatically counts as refresh-token reuse.”** False.
20. **“A valid DPoP proof makes a revoked token active again.”** False.
21. **“A matching mTLS certificate allows skipping introspection state.”** False.
22. **“Using mock `opaqueToken()` is an RFC 7009 E2E test.”** False.
23. **“A fixed 5-second sleep proves a 5-second SLO.”** Lacks a last-accept trace.
24. **“Every in-flight request must roll back immediately upon revoke.”** Requires an operation-specific policy.
25. **“We can log real tokens for quick comparison.”** False: tokens are credentials.
26. **“Tests only need status != 200.”** False: layer, challenge, and zero side effects are required.
27. **“During an AS outage, return 401 expired so Clients keep refreshing.”** Wrong semantics, can cause storms.
28. **“Keying RS cache by `sub` is enough.”** False: access tokens have distinct states.
29. **“Testing only the primary region is enough.”** False when RS/AS are multi-region.
30. **“A green test suite means all security policies passed QA.”** False: coverage and assumptions must be stated explicitly.

## 40. Self-check questions, design exercise, and key takeaways

### 40.1. Self-check questions

1. How does testing revocation of an opaque access token differ from testing a single AS HTTP response?
2. What distinct roles do RFC 7009, RFC 7662, and RFC 6750 serve?
3. Why does `POST /revoke` returning HTTP 200 neither prove the token ever existed nor that every RS rejects it?
4. Per RFC 7009, why do unknown tokens typically receive the same HTTP 200?
5. Can `token_type_hint` be treated as proof of token type?
6. When an AS does not support revoking a token type, what error can be returned per RFC 7009?
7. When Client A tries to revoke Client B's token, what should be verified besides HTTP status?
8. What cascading effects exist for revoking an access token vs a refresh token per AS policy/RFC guidance?
9. Why does a refresh-token `invalid_grant` test not prove an access token was revoked?
10. Before testing revoke of T1, why must you prove T1 **is validly accepted by orders-api**?
11. Why is an unrelated token U needed as a positive control after revocation?
12. Does `active:false` from introspection prove revocation specifically as the cause?
13. Is the `active` field mandatory in a successful introspection response?
14. How does an HTTP 401 for the **AS introspection caller** differ from an HTTP 401 for the **RS Bearer token**?
15. Is a token with `aud=billing` calling orders after revoke a good revocation test? Why?
16. Does a token with scope `orders.read` rejected on a refund route with 403 say anything about revoke?
17. When token T1 expires naturally mid-test, what false positive can occur?
18. From what milestone should the revocation SLO start, and at what observation should it end?
19. Why is checking 401 once after `Thread.sleep(5000)` insufficient to prove a 5s SLO?
20. Why distinguish **requests starting authentication after revoke** from responses of requests started before revoke?
21. What can happen if the AS commits revoke in region A while region B reads a lagging replica?
22. When each RS has its own Caffeine cache, does probing one pod via a load balancer prove all pods block the token?
23. Why can `expireAfterAccess` allow revoked tokens to be accepted too long?
24. Which quantities must bound positive introspection cache TTL?
25. AS times out when the cache entry has expired: how must the RS behave, and is this proof of revocation?
26. Why should AS HTTP 5xx never be negative-cached as `active:false`?
27. When does a **revoke-vs-load race** occur, and how can tombstones/generations block it?
28. Why must duplicated/reordered invalidation events never revert state to an older version?
29. Which failure mode does a transactional outbox help mitigate?
30. If an event contains only a token record ID while the RS cache key is HMAC(token), what invalidation strategy is needed?
31. If a Client loses the revoke response after AS commit, what idempotency must retries rely on?
32. How does replay detection in refresh-token rotation differ from repeated use of a Bearer access token?
33. Does a validly signed DPoP proof allow a revoked token to be accepted?
34. Valid client mTLS certificate yet AS introspection returns inactive: what does the RS do?
35. When Spring Test uses the `opaqueToken()` post-processor, which layers may go untested?
36. Does a fake `OpaqueTokenIntrospector` test prove the real RFC 7009 endpoint works?
37. To test the HTTP Bearer challenge after revoke in MockMvc, what must be asserted besides status?
38. Which logs/CI artifacts easily expose raw bearer or refresh tokens while debugging tests?
39. If the AS is in an outage yet the RS rejects T1, can you claim revocation propagation PASSED? Why?
40. In the pod B case study, why did the AS return inactive while the RS still permitted T1 past the security deadline?

### 40.2. Exercise: build an end-to-end revocation test suite

**Prompt:** Design testing for a hypothetical system:

```text
AS: https://auth.test.example
RS-A: https://orders.test.example
RS-B: https://billing.test.example
Tokens: OAuth 2.0 opaque access tokens
AS endpoints:
  POST /oauth2/token
  POST /oauth2/introspect
  POST /oauth2/revoke
Grant types:
  authorization_code + optional refresh_token
  client_credentials
Positive introspection cache:
  orders max TTL = 2 seconds
  billing max TTL = 0 seconds
Deployment:
  2 regions; orders has 3 pods/region
Revocation SLO:
  max 5s from authoritative AS commit to final acceptance
Transport:
  HTTPS, per-RS introspection caller credentials
```

**Deliver 12 concrete artifacts:**

1. **State machine** including issued, active, expired, revoked, and grant/refresh family relationships.
2. **Fixture table** for T_active, T_revoke, T_unknown, T_other_client, T_billing, T_scope_limited, T_dpop/mTLS, and unrelated token U.
3. **RFC 7009 contract tests**: proper Client authentication, access/refresh token types, duplicate/unknown revoke, cross-client unauthorized revoke, and `token_type_hint`.
4. **RFC 7662 contract tests**: active before, inactive after revoke, caller disclosure, and HTTP caller errors.
5. **Spring MockMvc test** using real Bearer header/filter + fake `OpaqueTokenIntrospector`; distinguish this test's scope from AS E2E.
6. **End-to-end test** using a test AS with real state, running issue→API success→revoke→AS inactive→RS reject.
7. **Cache tests** for TTL, `exp`, token U, wrong issuer/audience, cache miss/AS timeout, negative cache.
8. **Distributed tests** warming all pods, injecting AS replica lag, event delay/duplicate/reorder/loss, and checking the security deadline.
9. **Deterministic race test** pausing an in-flight introspection before revoke and releasing the stale response after invalidation.
10. **Sender-bound tests** verifying revoked tokens fail even with valid DPoP/mTLS proofs, while active tokens never skip sender checks.
11. **Observability spec** recording commit timestamp, last-accept per pod, invalidation state version, timeout classes, and redacted logs.
12. **Release gate/runbook** defining pass/fail, last-accept SLO, recovery paths, and evidence-scope limits per layer.

### 40.3. Evaluation criteria

A submission meets requirements when:

- It has a **positive control** proving token T1 is valid for the right route before revocation.
- It has evidence the AS **genuinely transitioned state** per Client/grant policy, not just HTTP 200.
- Authorized-caller introspection reflects **inactive** within the state-consistency contract.
- Protected RSs block the token **within the revocation SLO**, with **proper Bearer challenge** and **no unauthorized side effects**.
- Positive caches never hold tokens past `exp` or the revocation budget, with no stale-if-error during AS outages.
- **Unrelated token U** stays active to rule out the false positive “all tokens are rejected”.
- Races, multiple pods/regions, and event failures are verified via **controlled fault injection**.
- Tests separate **authentication, authorization, and dependency availability**, never treating 403/outages as proof of revocation.
- CI/test artifacts leak no **raw access/refresh tokens, RS caller secrets, or private keys**.
- Reports state **what was tested/what was not tested**, making no absolute guarantees beyond test coverage.

**Key Takeaways:** **Testing revocation of an opaque access token** means testing an **observable decision chain**: the AS receives a valid request per **RFC 7009**, commits token/grant state per policy, **RFC 7662 introspection** returns inactive to authorized RS callers, and the **Resource Server stops allowing protected APIs to accept the revoked token** within the **approved state-propagation budget**. **HTTP 200 from the revoke endpoint**, **`active:false` from a fake introspector**, **HTTP 401 from wrong scope/audience or AS outage**, or **a single request hitting one pod** are all **insufficient** to prove end-to-end behavior. You need **pre-revoke positive controls, unrelated token controls, cache TTL/expiry bounds, multi-instance/region probes, revocation-vs-load race checks, AS fault classification, and side-effect assertions**. **Never fail-open when the AS cannot verify**, never let DPoP/mTLS proofs override revocation, and never leak raw tokens via test logs. A strong test suite proves it **blocks the right token, on the right resource, on time, even when caches and distributed infrastructure suffer simulated faults**.
