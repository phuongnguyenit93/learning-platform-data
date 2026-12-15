# Revocation Propagation

## 1. Revoking a Token Is Not Enough If the Decision Never Reaches Enforcement Points

In the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, this lesson explores **revocation propagation**: how revocation state is transmitted and enforced from the Authorization Server (AS) and session/grant management systems to every Resource Server (RS), gateway, cache, and downstream service that might accept credentials.

A **successful revoke at the AS** does not automatically mean **all APIs immediately reject every circulating access token copy**. That depends on:

- Whether the token is **opaque** or a **self-verifying JWT**.
- Whether the RS calls **introspection** per request or relies on a **positive cache**.
- Whether a **denylist, grant version, session status, policy lookup**, or revocation event channel exists.
- Across **how many nodes/regions** AS, RS, and caches are distributed, and whether disconnects, retries, or propagation lag occur.
- Whether the revoked artifact is a **refresh token, access token, entire grant, login session, client credential**, or signing key.
- Whether the security boundary requires **near-real-time revocation** or accepts tokens expiring naturally within an approved risk window.

### 1.1. A Very Realistic Scenario

Alice connects the **Shop Web** application to **Orders API**. The AS issues a 15-minute JWT access token and a longer-lived refresh token.

~~~text
10:00  AS issues access token T1, exp=10:15.
10:03  Alice reports lost device; support revokes grant/refresh token.
10:03  AS records grant=REVOKED.
10:04  API Gateway and Orders API still verify JWT T1 signature offline.
10:05  A stolen copy of T1 continues to be used.
10:15  T1 expires naturally.
~~~

If RSs only verify `iss`, `aud`, signature, and `exp`, JWT T1 can still be accepted between **10:03 and 10:15**. Recording `grant=REVOKED` in the AS database **does not magically inject a new claim** into already-issued JWTs.

**The crux of revocation propagation:** there must be a mechanism for **request-time authentication/authorization decision points to know and enforce revocation state**, or else an explicit acceptance of latency until token expiry.

### 1.2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **revocation request accepted**, **revocation state committed**, **propagation delivered**, and **resource access blocked**.
2. Explain why revoking a refresh token **does not automatically destroy** already-issued JWT access tokens.
3. Compare **introspection, short-lived JWTs, denylists, token/grant versions, event-driven invalidation**, and hybrid models.
4. Design multi-node/multi-region propagation with **cache TTLs, outboxes, idempotency, ordering, retries, replays, and auditing**.
5. Define **propagation windows, freshness SLOs, fail-open/fail-closed**, and risks during AS/RS disconnects.
6. Handle **refresh rotation/reuse, device logout, user deactivation, tenant permission withdrawal, and key compromise** without conflating mechanisms.
7. Design Java/Spring Security resource-server checks and state/event processing pseudocode.
8. Test that revoked tokens are actually rejected at **every API capable of accepting them**, not only at the AS.

## 2. Defining Precisely: What Is Revoked and Who Must Know?

### 2.1. Revocation Is a State; Propagation Is a Distribution and Enforcement Pipeline

| Term | Meaning | What It Does **Not** Guarantee |
|---|---|---|
| **Revocation request** | Client/user/admin asks to invalidate a token/grant | Does not prove all APIs have updated |
| **Revocation committed** | AS/token store persists the effective revocation decision | Does not automatically update regional caches |
| **Event published** | System pushes the event to a broker/outbox | Consumers may not have processed it yet |
| **Event delivered** | Consumer receives the event | State/cache may not be durably updated yet |
| **Revocation enforced** | RS rejects affected credentials at request time | Cannot undo data accessed previously |
| **Revocation convergence** | Relevant components reflect the new state | May take time or depend on connectivity |
| **Token expiry** | Token reaches `exp` and becomes invalid over time | Not synonymous with early revocation |

**Never use `HTTP 200` from the revoke endpoint as proof the entire system has converged.** If a blocking-time commitment is required, measure at actual enforcement points.

### 2.2. Revocation Scope Levels

| Target | Example | Usually Needs to Impact |
|---|---|---|
| **Single access token** | T1 leaked | RSs accepting T1, introspection/denylist/state |
| **Single refresh token** | R1 leaked | AS token endpoint, refresh rotation/family |
| **Token family / authorization grant** | Whole Shop Web delegated session | Refresh tokens and related access tokens if supported |
| **Login session** | Alice clicks logout in browser | OP/RP sessions; tokens may need separate revocation |
| **Device/client session** | Shop Mobile phone lost | Grant/session bound to that device, sparing other devices |
| **All user sessions** | Account disabled | All policy-matching grants/sessions, RS subject state |
| **Client registration** | App discovered to be malicious | AS refuses new tokens; RSs may need to block issued tokens |
| **Signing key** | Private signing key exposed | Verifiers trusting that `kid`/key; huge blast radius and outage risk |
| **Role/tenant membership** | Alice leaves department A | Business authorization at RS; not always necessary to revoke every token |

Do not conflate **browser logout**, **OAuth revocation**, **role removal**, and **client de-registration**. Each action has different origins, identifiers, and impacts.

### 2.3. Four Trust Boundaries to Cross

~~~text
User / Admin / Security Operation
               |
               v
  AS / Authorization Grant Store
      (records REVOKED state)
               |
         propagation path
               |
      +--------+---------+
      |                  |
      v                  v
Token Endpoint     Event / Introspection
 (refresh)          / Revalidation
                         |
             +-----------+----------+
             |                      |
             v                      v
        API Gateway            Resource Servers
         (PEP A)                (PEP B, C, ...)
             |                      |
             +-----> Business authorization
                       (user/action/resource/tenant)
~~~

The AS can typically block **refreshes** quickly because refresh tokens return to the token endpoint; blocking **access tokens verified offline by RSs** is harder. Gateway rejection alone is also insufficient if internal paths call RSs directly, bypassing the gateway.

## 3. RFC 7009: The Revocation Endpoint Is the Starting Point, Not a Distributed System

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint for clients to ask the AS to invalidate a token—typically a refresh token, and optionally an access token when supported by the AS.

### 3.1. HTTP Request

~~~http
POST /oauth2/revoke HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_AUTHENTICATION>

token=<URL_ENCODED_TOKEN>&token_type_hint=refresh_token
~~~

In practice:

- Use **HTTPS** and proper form encoding.
- Confidential clients authenticate via registered methods; never treat a public `client_id` as a secret.
- `token_type_hint` is **only a hint** (e.g., `refresh_token`, `access_token`), not proof the token belongs to the client or may be revoked.
- The AS must verify client binding and relevant policies, preventing unauthorized clients from revoking another client's credentials.
- Never place raw tokens in URL queries, logs, telemetry, or error messages.

### 3.2. Success Response Does Not Disclose Token Existence

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
~~~

Under RFC 7009, the server returns **HTTP 200** for a successful revocation request **even if the submitted token is invalid** (given valid request processing), preventing the endpoint from becoming an existence-probing tool.

Therefore, never interpret it as:

~~~text
POST /revoke -> 200
=> "All RSs have rejected T1"  (WRONG)
~~~

Instead understand:

~~~text
POST /revoke -> 200
=> "AS accepted/processed revocation per contract"
=> Separately verify RS state if a propagation SLO exists.
~~~

If the AS does not support revoking that token type or hits a server error, follow protocol error semantics; never assume every token can be revoked instantly. RFC 7009 also permits `unsupported_token_type` errors where appropriate.

### 3.3. Revocation May Affect Same-Grant Tokens

Impact on **other tokens under the same authorization grant** depends on token type and AS capability:

- Revoking a **refresh token** stops using that RT to obtain new access tokens, and the AS may/is recommended to invalidate access tokens from the same grant if supported.
- Revoking an **access token** does not necessarily cancel the refresh token bound to the same grant; policies differ.
- Revoking a **grant/token family** is a higher-level operation requiring linkage between issued tokens and grants.
- AS-executed token revocation **does not automatically signal RSs** unless RSs have a lookup/state/propagation path.

Never claim that calling `/revoke` with a refresh token **automatically invalidates every already-issued JWT access token**.

### 3.4. Revoke Requests and Logout Need Distinct APIs/Mechanisms

**OIDC logout** can terminate OP/RP sessions via profile mechanisms (e.g., Back-Channel Logout), while OAuth token revocation invalidates tokens/grants. Applications should explicitly define whether logout will:

1. Clear sessions/cookies at the client or BFF.
2. Revoke refresh tokens/grants if policy requires.
3. Send logout signals to RPs when OIDC logout is used.
4. Block issued tokens at RSs when security requires near-immediate effect.

Never confuse "UI logout" with "all access tokens invalidated across every API."

## 4. Why Are JWT Access Tokens Hard to Revoke Immediately?

JWT is a token format carrying claims and a signature. An RS checking JWTs offline typically sees only:

~~~text
header: alg, kid, typ...
payload: iss, sub, aud, exp, nbf, scope, jti...
signature: signed by issuer
~~~

Because the AS does not alter T1's signature or payload after issuance, RS verification still yields:

~~~text
Signature valid?  YES
Issuer trusted?   YES
Audience correct? YES
Not expired?      YES
Scope present?    YES
~~~

All of these checks can pass **even after the grant was revoked at the AS**.

### 4.1. JWT Lifetime Is the Natural Upper Bound Without State Checks

In an **offline-verification-only** design, stopping acceptance relies on `exp` (plus validator clock leeway), independent of AS revocation actions:

~~~text
T0               T_revoke                        T_exp
|--------------------|-----------------------------|
    Token valid          May still be accepted by RS
                         without revocation state
~~~

**Short-lived JWTs limit the risk window; they do not perform instant revocation.** With a 5-minute TTL, a freshly issued token remains usable for nearly 5 minutes (plus configured leeway). Never say "5-minute TTL gives under-5-second revocation."

### 4.2. A Valid Signature Is Not Current Business Authorization

Even when a token is unrevoked, role changes, tenant membership changes, or record-level rights must be checked at the **resource server**. An access token carrying `scope=orders:read` does not let Alice read Bob's orders if policy forbids it.

Thus there are **two independent decisions**:

1. Is this credential still accepted (signature, lifetime, audience, revocation state)?
2. Is the principal authorized to perform this action on this resource/context right now?

Revocation propagation does not replace object-level authorization, and vice versa.

## 5. Common Architectures for Propagating Revocation State

Multiple choices exist; none fits every system. They differ in **latency, availability, query cost, and blockable token scope**.

| Architecture | How RS Learns of Revocation | Lag Driven By | Benefits | Key Risks |
|---|---|---|---|---|
| **Short-lived JWT + expiry** | No events; waits for `exp` | TTL and clock leeway | Fast offline, low AS dependency | Cannot revoke immediately |
| **Opaque token + per-request introspection** | AS/introspection returns `active=false` | AS state sync, network | Fast cutoff with consistent store | Availability and latency depend on introspection |
| **Introspection + positive cache** | Cache expires or is invalidated | Cache TTL, stale reads | Reduces load and latency | Window accepting revoked tokens |
| **JWT + `jti` denylist** | RS queries updated denylist | Propagation and cache lookup | Blocks specific tokens before `exp` | Storage, lookup cost, consistency |
| **JWT + grant/session version** | RS checks session/grant status | Lookup/cache/events | Revokes by grant, user, device | Needs stable grant IDs and version consistency |
| **Event-driven invalidation** | AS emits events; RS evicts cache/updates state | Broker, consumer lag, reconnect | Avoids calling AS on hot path | Lost events, out-of-order, multi-region |
| **Hybrid** | Offline JWT + short TTL + state checks/events for sensitive actions | Depends on execution path | Balances security and performance | Gaps likely if policies aren't aligned |

**Do not treat "emitting an event" as a complete solution:** if an RS isn't configured to listen, or a local cache fails to invalidate, tokens stay accepted.

### 5.1. Choose by Security Requirement Instead of Tech Trends

Suggested examples, not mandates:

- **Low-sensitivity read-only data:** short-lived access tokens, business authorization, and appropriate TTLs may satisfy an accepted risk window.
- **Payments, transaction approvals, admin data:** requires near-real-time revocation/role checks at the RS or PDP, with controlled fail-closed behavior.
- **Multi-API across regions:** requires durable event propagation, introspection/state fallback, and convergence monitoring.
- **BFF/backend holding refresh tokens:** block refreshes immediately at the AS, pair with session blocking, and plan for circulating access tokens.
- **Low-latency request paths:** consider state/epoch caches near the RS while defining hard max staleness and outage handling.

Never claim "stateless JWTs" while promising **instant revocation** without adding a stateful mechanism.

## 6. Opaque Tokens and Introspection: Centralized State, Yet Caches Can Still Go Stale

With opaque access tokens, the token value is typically an unpredictable string; the RS cannot decode claims like a JWT. The RS can query an **introspection endpoint** per RFC 7662.

### 6.1. Introspection Request/Response

~~~http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Authorization: Basic <RESOURCE_SERVER_AUTHENTICATION>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS returns metadata per contract. Example active token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "client_id": "shop-web",
  "aud": "https://orders.example.com",
  "scope": "orders:read",
  "exp": 1893492900
}
~~~

If the token is inactive:

~~~json
{
  "active": false
}
~~~

Under RFC 7662, introspection endpoints must be protected, authenticating/authorizing appropriate resource servers and restricting token metadata exposure from unauthorized callers. `active=false` can cover non-existent, expired, or revoked tokens without disclosing details.

### 6.2. `active=true` Is Not an ALLOW Decision

Orders API must still verify:

~~~text
Introspection active=true
    AND valid issuer
    AND audience is Orders API
    AND valid exp/nbf
    AND sufficient scope
    AND subject/action/resource/tenant permitted by policy
    => only then can ALLOW
~~~

An introspection result for a Billing API token must never let Orders API accept the token. `active` only reports token status under the AS contract, never replacing object rights.

### 6.3. Positive Caching Creates a Stale Window

To reduce load, an RS might cache `active=true` responses:

~~~text
12:00:00  RS introspects T1 -> active=true.
12:00:01  RS caches T1 active=true for 60 seconds.
12:00:05  AS successfully revokes T1.
12:00:20  RS still holds cached active=true.
12:01:01  Cache expires; RS introspects again -> active=false.
~~~

With a 60-second cache TTL, **how long the RS keeps accepting post-revocation can approach the remaining TTL**, plus store/network sync delays and design tolerances. Reliable event invalidation can shrink this window; keeping stale caches during AS outages can lengthen it.

Never label introspection "instant online revocation" when caching is enabled without specifying TTL/invalidation.

### 6.4. Cache Keys and TTLs Must Be Accurate

Principles:

- Cache keys must bind to the **actual token** and proper **issuer/tenant context**, avoiding collisions across two issuers with identical token strings.
- Never put raw access tokens in observable cache keys or log metrics. Use a **keyed HMAC** over token and issuer as the lookup key; protect the HMAC key.
- Positive TTL must **never exceed the token's remaining validity** per `exp` and freshness policy.
- Without reliable expiry metadata, enforce a deliberate short TTL; never cache forever.
- Negative caching can curb token probing, yet must be bounded to prevent DoS while distinguishing `inactive` tokens from introspection server errors.
- Handle clock leeway consistently between AS and RS; never "extend" a token merely because a cache entry survived.

**Never cache an HTTP 503 or timeout as `active=true`**—that is a dangerous fail-open bug. Equally, avoid turning all network errors into `active=false` in audits, so **revoked credentials** remain distinct from **unable to verify status**.

### 6.5. Introspection Store Consistency

Suppose the AS writes grant REVOKED to the primary database, while an introspection node reads a lagging replica:

~~~text
Primary: grant=REVOKED
Replica: grant=ACTIVE (replication lag)

RS -> Introspection via replica -> active=true
~~~

Even calling introspection on **every request** fails to guarantee instant revocation if the backing state source returns stale data. For strict revocation SLAs, consider strong-consistency reads, versioned state sync, or routing to sources with matching guarantees.

## 7. JWT + Denylist: Blocking a Specific Token

One way to block stateless JWTs before expiry is adding a **denylist** (revocation list). On issuance, the AS assigns a collision-resistant `jti` identifier:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://orders.example.com"],
  "scope": "orders:read",
  "jti": "at-7Qm4Jv",
  "iat": 1893492000,
  "exp": 1893492900
}
~~~

After verifying the JWT, the RS additionally checks:

~~~text
verifySignatureIssuerAudienceTime(jwt)
    AND NOT denylist.contains(issuer, jti)
    AND resourcePolicyAllows(action, resource, subject)
~~~

### 7.1. Mandatory Requirements for a Denylist

1. `jti` must have proper uniqueness semantics, typically **unique per issuer**; never treat `jti=123` across issuers as the same token.
2. Denylist entries must have an **expiration time** tied to the token's expiry to avoid unbounded growth.
3. RSs must query the denylist before ALLOW across every deployment/region that can receive the token.
4. Denylist/cache state must propagate within a measured SLA.
5. If a JWT lacks `jti`, never treat a missing value as a shared key revoking everything; use a designed token hash/HMAC or alternate strategy.
6. Monitor false negatives and denylist service health during network errors.

### 7.2. Storage Model

~~~sql
-- Illustrative schema; not an OAuth standard schema.
CREATE TABLE revoked_access_tokens (
    issuer_id VARCHAR(256) NOT NULL,
    token_id VARCHAR(256) NOT NULL,
    revoked_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    reason_code VARCHAR(64),
    PRIMARY KEY (issuer_id, token_id)
);
~~~

Entries must be retained **at least until the token definitely cannot be accepted** per validators and leeway. Cleanup must account for clocks/retention; never purge denylist entries prematurely and let T1 suddenly resume working.

### 7.3. Denylists Do Not Solve Everything

- Every issued access token gets its own `jti`. Revoking an **entire grant/user** can require many entries or additional grant/session-level controls.
- If RSs cache `not revoked` too long, a stale window persists.
- If events are dropped, some RSs miss entries, creating inconsistent policy enforcement.
- Denylist lookups add cost and availability dependencies; define explicit fail modes.
- A JWT issued with overly broad audience/scope **remains flawed** even if undenylisted; issuance and resource policies must be right from the start.

## 8. Grant/Session Version: Revoking Many Tokens with One State

Instead of storing every `jti`, access tokens can link to a **grant/session ID** and an authorization **version/epoch**.

Illustrative internal claims, **not mandatory claims in JWT/OAuth standards**:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": ["https://orders.example.com"],
  "scope": "orders:read",
  "grant_id": "g-947",
  "grant_ver": 4,
  "iat": 1893492000,
  "exp": 1893492900
}
~~~

At the AS/policy store:

~~~text
grant g-947:
    status = ACTIVE
    current_version = 4

On revoke:
    status = REVOKED
    current_version = 5
~~~

The RS accepts only when:

~~~text
token.grant_id = g-947
AND currentGrant.status = ACTIVE
AND token.grant_ver = currentGrant.version
AND JWT issuer/audience/time/scope valid
AND resourcePolicyAllows(action, resource, subject)
~~~

### 8.1. Version and Revocation Scope

| State Type | Use Case | Notes |
|---|---|---|
| **Token `jti`** | Invalidates one access token | Does not replace token family revocation |
| **Grant version** | Invalidates all tokens under one authorization grant | Requires tokens bound to a trusted grant ID |
| **Device/session version** | Invalidates credentials of one device/session | Avoids affecting other devices wrongly |
| **Subject security epoch** | Invalidates many user tokens after major security change | Broad scope; needs clear client/grant model |
| **Client security epoch** | Blocks tokens issued to a disabled client | Can impact many users; requires outage handling |
| **Tenant policy version** | Forces re-evaluation when tenant permissions change | Does not replace current object/action checks |

Versions must **increase monotonically** and be namespaced (issuer + grant/client/tenant). Never rely solely on comparing `iat` against revocation time when clock skew and transaction ordering may be ambiguous; monotonic versions/sequences are safer.

### 8.2. When Do Versions Still Go Stale?

If an RS caches `grant_ver=4, ACTIVE` for 2 minutes, the AS bumping to 5 **does not immediately affect that cache**. Grant versions deliver early revocation only when **RSs learn the new current version** via lookup, invalidation, or revalidation.

Versioning does not make the system stateless; it only **compresses revocation scope** and simplifies comparing many tokens under one grant.

## 9. Event-Driven Revocation Propagation: Propagate State, Not Just Notifications

In multi-service architectures, the AS can publish **grant/token revoked** events to a broker so API Gateway, Orders API, Billing API, and cache invalidation workers learn of changes.

~~~mermaid
sequenceDiagram
    actor U as Alice / Security Team
    participant AS as Authorization Server
    participant DB as Grant Store + Outbox
    participant P as Event Publisher
    participant B as Message Broker
    participant O as Orders API
    participant C as Checkout API
    participant S as Shared State
    U->>AS: Revoke grant g-947
    AS->>DB: Transaction: grant=REVOKED, version=5, outbox event
    DB-->>AS: COMMIT
    AS-->>U: Revocation accepted
    P->>DB: Read committed outbox events
    P->>B: Publish GrantRevoked(g-947, version=5)
    B-->>O: Deliver event
    B-->>C: Deliver event
    O->>O: Mark grant revoked / evict cache
    C->>C: Mark grant revoked / evict cache
    O->>S: Optional authoritative state recheck
    C->>S: Optional authoritative state recheck
    Note over O,C: Each RS must actually reject affected tokens
~~~

The diagram depicts **eventual convergence**, not claiming the broker delivers events to every RS before the AS returns HTTP 200. If **stronger acknowledgement** is required, the architecture needs a separate protocol/coordination step verifying RS enforcement before declaring completion per SLO.

### 9.1. Transactional Outbox Prevents Lost Events on AS Crash

Error-prone approach:

~~~text
1. AS UPDATE grant=REVOKED; COMMIT.
2. AS publish message.
3. Process crashes between steps 1 and 2.
=> DB is revoked, yet no message exists.
~~~

If RSs learn revocations solely via messages, they may keep `ACTIVE` until cache/token TTL expires.

A **transactional outbox** writes the grant change and the event inside the **same transaction**:

~~~sql
BEGIN;

UPDATE authorization_grants
SET status = 'REVOKED',
    security_version = security_version + 1,
    revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer
  AND grant_id = :grant_id
  AND status = 'ACTIVE';

INSERT INTO security_outbox (
    event_id, issuer_id, aggregate_type, aggregate_id,
    event_type, version, created_at, delivery_status
) VALUES (
    :event_id, :issuer, 'GRANT', :grant_id,
    'GRANT_REVOKED', :new_version, CURRENT_TIMESTAMP, 'PENDING'
);

COMMIT;
~~~

SQL is **illustrative**: production must guarantee updating the right grant, capturing the committed `new_version`, preventing duplicate/missing events on mismatched conditions, and using proper transactions and locking. The publisher emits only committed outbox events, retrying controlledly until broker acknowledgement.

### 9.2. Events Should Not Carry Raw Bearer Tokens

**Internal illustrative event schema, not an OAuth standard**:

~~~json
{
  "event_id": "evt-8j52",
  "event_type": "GRANT_REVOKED",
  "issuer_id": "login-prod",
  "grant_id": "g-947",
  "grant_version": 5,
  "occurred_at": "2030-01-01T10:03:00Z",
  "reason_code": "DEVICE_LOST",
  "affected_resource_set": [
    "orders-api",
    "checkout-api"
  ]
}
~~~

Events need enough information for consumers to identify tokens/grants to reject, without containing:

~~~text
access_token
refresh_token
id_token
authorization_code
client_secret
private_key
raw user session cookie
~~~

Fields like `grant_id`, `issuer_id`, `subject_id`, reason, and resource set remain sensitive: apply broker ACLs, encryption in transit/at rest, retention, schema validation, and access audits. Across trust domains, enforce **source authentication and integrity protection**; never allow arbitrary producers to emit `GRANT_REVOKED` or `GRANT_ACTIVE`.

### 9.3. Delivery Semantics: At-Least-Once Demands Idempotency

Brokers frequently redeliver events if a consumer crashes prior to acknowledgement. Consumers must handle:

~~~text
GrantRevoked(g-947, version=5)
GrantRevoked(g-947, version=5)  <- duplicate
GrantRevoked(g-947, version=5)  <- replay after reconnect
~~~

**Idempotent processing** means repeating an event neither corrupts state nor restores access. Consumer steps:

1. Verify event source/schema/issuer.
2. Compare event version against known current version.
3. If newer, transition local grant state to REVOKED or bump security epoch.
4. Invalidate affected caches.
5. Commit checkpoint/offset **after** state/invalidation is durable per design.
6. Support catch-up when a consumer was offline.

Never `ack` an event immediately on receipt before processing if crashing post-ack loses the event without replay/reconciliation.

### 9.4. Out-of-Order and Stale Events

Example:

~~~text
T0: Grant g-947 version 4 ACTIVE.
T1: Grant revoked => version 5 REVOKED.
T2: A "snapshot v4 ACTIVE" event arrives late.
~~~

If the consumer accepts snapshot v4 and overwrites v5, old tokens can become **accepted again**. Therefore:

- Use **monotonic versions** or sequence numbers per aggregate/grant.
- Ignore events older than current version; process same-version events idempotently.
- Never let a late `ACTIVE` event overwrite a `REVOKED` state.
- For **re-authorization**, create a new grant or explicit new version/generation rather than "reopening" a revoked grant from stale state.
- If a critical version is missing, the consumer should fetch **authoritative state** or trigger reconciliation.

In distributed systems, ordering events across nodes solely by timestamps subject to clock skew is less safe than authoritative sequences/versions.

### 9.5. Cache Eviction Differs from Storing Revocation State

Two common consumer styles:

**Invalidate-only:**

~~~text
On GRANT_REVOKED:
    evict positive introspection cache / JWT grant status cache.

Next request:
    query authoritative AS/state store -> REVOKED.
~~~

If the authoritative store is stale or unreachable, behavior follows fail policy.

**Local revocation state:**

~~~text
On GRANT_REVOKED:
    upsert local version/status=REVOKED.

Next request:
    compare token grant ID/version with local state.
~~~

This reduces network calls yet demands reliable consumer catch-up, durable snapshots, and version freshness. A cache relying solely on events **without ensuring full catch-up at startup** can boot empty and accept previously revoked tokens.

### 9.6. Reconciliation Against Event Loss and Restarts

A resilient design requires:

- Snapshots of current grant/security epochs from an authoritative store or compacted event log.
- Durable consumer checkpoints/offsets.
- Resume/catch-up after network partitions, restarts, or scale-outs.
- Periodic reconciliation of local state against the authoritative source.
- Alerts when consumer lag exceeds limits.
- **Readiness policies**: an RS lacking minimum revocation freshness must not serve sensitive requests or must fall back to live state checks.

Never assume an event bus offers **end-to-end exactly-once** merely because the broker advertises exactly-once delivery. Coordination across broker offsets, local caches, and business decisions still requires idempotency/versioning/reconciliation.

## 10. Revocation Window: Measuring Propagation with Timestamps

To defend a commitment like "tokens become invalid within X seconds," clearly define the **start point** and **completion point**.

### 10.1. Observable Milestones

~~~text
t0  = user/admin submits revoke request
t1  = AS persists REVOKED state and commits
t2  = outbox event published
t3  = RS receives event or cache invalidated
t4  = first request to RS rejected due to revocation
t5  = all in-scope RSs/regions confirm enforcement
~~~

Derived measurements:

~~~text
Commit latency                = t1 - t0
Event publication lag         = t2 - t1
Consumer propagation lag      = t3 - t2
Observed enforcement lag      = t4 - t1
Convergence lag               = t5 - t1
~~~

**Note:** `t4` depends on a probe arriving at that moment; absence of requests does not prove RS readiness to reject. Measure enforcement using safe synthetic probes or meaningful state-checkpoint acknowledgements, never replaying leaked production tokens.

### 10.2. SLOs Must Specify Scope

**Illustrative** SLO example, not a mandatory standard:

> After the AS commits revocation of a sensitive grant, 99.9% of in-scope enforcement points must reject affected access tokens within 10 seconds; remaining cases must fall back to fail-closed or alert.

A strong SLO clarifies:

- Which token/grant classes are covered?
- Which AS regions and RS deployments are in scope?
- Is "rejection" measured by live requests or checkpoints?
- When a region loses connectivity, does it fail closed?
- Does latency include AS store replication, broker, consumer, and local caches?
- What happens when a token expires naturally before the event arrives?

If the system uses strictly offline JWTs until `exp`, you cannot promise a 10-second SLO with a 15-minute TTL.

### 10.3. Cache TTL and Propagation Lag

In an introspection architecture **without event invalidation**, the designed maximum stale window is typically governed by:

~~~text
remaining_positive_cache_ttl
    + authoritative_store_visibility_delay
    + clock/network/operational_margin
~~~

With event invalidation, the actual window also depends on:

~~~text
AS_commit_lag
    + outbox_publish_lag
    + broker_delivery_lag
    + consumer_process_lag
    + local_cache_visibility_lag
~~~

These are **latency components to measure**, not a rigid mathematical bound applied blindly. If **serve-stale-on-error** is permitted, revoked tokens may remain accepted beyond every expected TTL; enforce a **hard upper bound** in policy or fail closed.

### 10.4. Token Expiry Remains the Backstop When Propagation Fails

If an access token expires in 5 minutes, expiry caps exposure when events fail to arrive—provided RSs enforce `exp` properly and caches never outlive expiry.

Yet with an **active refresh token**, an attacker can continually fetch new access tokens. Therefore ensure revocation at the **AS token endpoint** and handle refresh-token rotation/reuse rather than focusing solely on blocking existing JWTs.

### 10.5. Never Hide Latency Behind Averages

A system with 100 ms average propagation where one RS occasionally disconnects for **20 minutes** is unsuitable for payments. Track:

- P50/P95/P99/P99.9 propagation lag and outliers.
- Max observed lag or count of RSs exceeding their freshness budget.
- Consumer lag / last successful sync age per region.
- Count of RS ALLOW decisions after `revoked_at` for in-scope test tokens.
- Actual JWT expiries and cache TTLs.

Never infer "broker healthy" from an aggregate dashboard while missing a consumer instance receiving zero events.

## 11. Network Partitions, Fail-Closed, and Fail-Open: Risk-Based Decisions

An RS in region B can lose connectivity to introspection endpoints, event brokers, or state databases. Decide whether **APIs may continue accepting tokens when latest revocation state cannot be verified**.

### 11.1. Options When State Cannot Be Verified

| Policy | Behavior | Suitable / Unsuitable |
|---|---|---|
| **Fail closed** | Reject requests or return temporary errors without sufficient validity proof | Financial transactions, admin, sensitive data; impacts availability |
| **Serve last-known state with hard TTL** | Use recently verified cache up to a fixed cutoff, then reject | When risk review explicitly approves a bounded stale window |
| **Fail open** | Allow through because introspection/denylist is unreachable | Lets revoked tokens work; unacceptable default for sensitive endpoints |
| **Offline JWT until `exp`** | Check signature/expiry only without revocation lookup | Reasonable if design accepts exposure until expiry |
| **Fallback authoritative lookup** | RS queries an alternate trusted state source or durable local security snapshot | Effective if fallback consistency/availability are genuinely assured |

**No single default fits all systems**, yet the **security impact** of the chosen policy must be explicitly stated. If choosing high availability and allowing staleness, never promise instant revocation.

### 11.2. Security Conflict Example

~~~text
Region A:
    AS grant g-947 = REVOKED, version 5.

Region B:
    Misses new event due to broker partition.
    Local state = ACTIVE, version 4.

Request:
    T1.grant_ver = 4, unexpired and valid signature.
~~~

If region B returns `ALLOW` merely because local state holds version 4, a revoked token is accepted. To uphold tight SLOs, the RS must:

1. Track the **last-sync age** of revocation state.
2. Know the API/action freshness budget.
3. When last-sync age exceeds budget, switch to **revalidation/fail-closed**.
4. Emit alerts when thresholds are breached.

Never mask partitions behind long-lived `ACTIVE` caches and a quiet debug log.

### 11.3. Readiness and Rollout of a New RS

When deploying a new Orders API instance:

~~~text
New node has not loaded revocation snapshot.
Event consumer connects starting at "latest" offset.
Token T1 was revoked yesterday before node startup.
~~~

The new node will **never see older events** if it only subscribes from the current time. A bootstrap step is required:

- Load current snapshots/compacted state or replay sufficient event history.
- Track high-watermarks/offsets ensuring zero gap between snapshot and stream.
- Mark **ready** only once state satisfies freshness policy.
- Until ready, fall back to authoritative introspection/state checks or reject sensitive actions.
- Reconcile periodically to detect missed events/version drift.

Never treat an "empty cache" as proof that "no tokens have been revoked."

### 11.4. Multi-Region and Write Authority

If an AS accepts revocation writes across multiple regions, enforce **single source of truth or deterministic conflict resolution** for security state.

Example two regions updating a grant:

~~~text
Region A: revoke g-947 => version 5 REVOKED.
Region B: stale operation tries writing g-947 ACTIVE version 4.
~~~

The system must never use **last-write-wins by local timestamp**, letting an old ACTIVE command overwrite REVOKED. Use authoritative store versions, monotonic revocation tombstones, or consensus transactions per architecture.

To allow a user to **re-authorize**, issue a brand-new authorization grant/generation through a valid flow rather than reactivating a revoked grant from a stale event.

### 11.5. Availability vs. Security Trade-Offs Must Be Explicit

Example matrix:

| Endpoint | Revocation State Too Stale | Suggested Behavior |
|---|---|---|
| `GET /public/catalog` (no token needed) | Irrelevant | Serve publicly |
| `GET /orders/{id}` | Cannot verify token/grant freshness | Follow data policy; consider fail closed |
| `POST /payments/transfer` | Cannot guarantee token unrevoked | **Fail closed** with appropriate retryable response |
| `POST /admin/roles` | Cannot verify security state | **Fail closed** |
| `GET /health` | No user data | Report degraded readiness |

Errors when unable to verify state need not be `invalid_token`: distinguish **token proven invalid** from **authentication service temporarily unavailable**. HTTP 503 can fit outages; avoid leaking sensitive internals in bodies.

## 12. Refresh Token Rotation, Token Families, and Replay Detection

Refresh tokens are credentials sent to the **AS token endpoint** and must never be used at RSs for business APIs. Because refresh tokens outlive access tokens, revocation and replay protection require strict design.

### 12.1. Rotation Within a Family

~~~text
Grant g-947 / token family F1:

R1 ACTIVE
   |
   | successful refresh
   v
R1 USED -----> R2 ACTIVE
                 |
                 | successful refresh
                 v
              R2 USED -----> R3 ACTIVE
~~~

In **refresh token rotation**, a new token replaces the prior one, rendering the prior token invalid for further refreshes. For public clients issued refresh tokens, RFC 9700 requires **refresh-token rotation or sender-constrained refresh tokens** to curb/detect replay.

### 12.2. Reuse Detection and Revocation Propagation

Scenario:

~~~text
T0: Alice holds R1.
T1: Attacker steals a copy of R1.
T2: Alice uses R1 -> AS issues R2, marks R1 USED.
T3: Attacker presents old R1 -> AS detects reuse.
~~~

Per security policy, the AS can **revoke the token family/grant** to stop further issuance. This requires:

1. Atomically and durably updating family/grant state.
2. Rejecting subsequent refreshes from affected tokens.
3. Emitting revocation events and/or updating RS-queried state.
4. Blocking issued access tokens if required/supported, not only blocking refreshes.
5. Auditing and triggering re-login UX/incident response per risk policy.

**Never guess which reuse request was the attacker:** either legitimate client or attacker may hold copies, and arrival order alone cannot reliably tell them apart. Treat the token family as potentially compromised.

### 12.3. Race Between Two Refresh Requests

~~~text
Node A reads R1 ACTIVE.
Node B reads R1 ACTIVE.
Node A issues R2.
Node B issues R3.
~~~

Without atomic transitions, both requests can succeed, forking active branches inside the family. The AS must use transactions/conditional updates so R1 is consumed once; replay handling must account for retries/timeouts without **resurrecting** R1.

Avoid adding an arbitrary "R1 reuse grace window" without thorough replay risk analysis, especially for public clients; if lost responses need recovery, build a dedicated equivalently secure mechanism.

### 12.4. Detecting Refresh Reuse Does Not Block a Stolen JWT

If an attacker already holds access token T1, revoking family F1 stops **issuing new tokens**, yet T1 can keep working at offline JWT RSs until `exp`.

Hence reuse detection must tie into a **revocation propagation strategy** (denylist/grant epoch/introspection) if blocking T1 before expiry is required.

### 12.5. Sender-Constrained Refresh/Access Tokens

Mechanisms like **DPoP (RFC 9449)** or **mTLS-bound tokens (RFC 8705)** bind token usage to a key/certificate:

~~~text
Attacker holds only the token string
    without the corresponding private key/cert
    => cannot easily use the token at proof-checking endpoints.
~~~

Sender constraints **reduce replay of stolen tokens**, **without replacing revocation**: if a private key leaks, a device is compromised, or a grant must end, policy and propagation remain essential. Also, not every RS/framework enables DPoP/mTLS out of the box; verify sender proofs at all relevant endpoints.

## 13. Logout, Account Disablement, and Permission Changes: Signals Distinct from Token Revocation

In OIDC systems, multiple events can coincide:

~~~text
User logs out of Shop Web.
OpenID Provider session ends.
Shop Web refresh token is revoked.
Access token T1 still sits in another app.
Orders API still verifies JWTs offline.
~~~

Each state must be separated; never assume clicking Logout in one app cancels **every grant across all devices**.

### 13.1. OIDC Logout and OAuth Revocation

Some OIDC profiles support **Back-Channel Logout**, where the OP sends a logout token/event to Relying Parties to end corresponding RP sessions. This differs from **RFC 7009 Token Revocation**:

| Mechanism | Subject/Effect | Does Not Guarantee |
|---|---|---|
| App logout | Clears active app session | AS/RS revoked all tokens |
| OIDC Back-Channel Logout | RP session notified/ended per profile | Offline OAuth access tokens invalidated |
| OAuth refresh token revocation | AS halts refresh token/grant per policy | Old JWT access tokens blocked at all RSs |
| Global user disable/security epoch | Blocks multiple user sessions/grants | All RSs know the new epoch immediately |

If promising "log out of all devices," specify the scope of tokens, sessions, clients, regions, and achievable propagation time.

### 13.2. Disabled User Accounts

When a user is disabled for security reasons:

1. AS blocks new authorizations/token issuance for that subject.
2. Revoke related grants/refresh tokens per policy.
3. Advance subject security epoch/revocation state.
4. Emit events or force RS introspection/revalidation.
5. For sensitive data, RSs may need a **request-time user-active check**.
6. Inspect whether background jobs, API keys, or service accounts are actually tied to the user.

Never flip just a `users.disabled=true` flag in one app database if other RSs never read it.

### 13.3. Role/Tenant Membership Changes

A user might lose `FINANCE_APPROVER` yet still need to read personal data. Revoking all access tokens is **not strictly required** if the RS checks runtime business policy; what matters is **blocking unauthorized approvals**.

If roles are embedded in JWTs and RSs trust claims until expiry, systems need:

- TTLs short enough for the risk budget, or
- Re-queried/invalidated policy/session versions, or
- Stateful RS authorization checks for sensitive actions.

Token revocation mitigates stale-role risks; it **does not replace** action/resource/tenant business authorization.

### 13.4. Client Registration Revoked

An AS can disable a client and stop minting new tokens. RSs may still accept JWTs previously issued to that client.

If policy requires immediately blocking **all access tokens carrying that `client_id`**, RSs must check a **client security epoch/denylist**. Deleting the client registration at the AS alone does not automatically notify RSs.

## 14. Key Rotation and Key Compromise Are Not Token Revocation

JWTs often carry a `kid` header identifying the public key for RS signature verification. **Rotating signing keys** is key management, not revoking a single access token.

### 14.1. Planned Rotation

During normal rotation:

~~~text
K1 is the old key, signing unexpired tokens.
K2 is the new key for tokens issued after cutover.
JWKS may retain K1 so RSs can verify valid unexpired tokens.
~~~

Removing K1 from JWKS **too early** breaks valid unexpired tokens for legitimate users. Keeping K1 too long after private key compromise is dangerous. Distinguish:

- **Planned rotation**: shift issuance to K2, retain K1 for verification according to TTL/cache strategy.
- **Emergency key compromise**: revoke trust in K1 and block K1-signed tokens as fast as possible, accepting the blast radius.

### 14.2. JWKS Caches Also Have Propagation Lag

An RS may cache JWKS for minutes or hours:

~~~text
AS removes compromised K1 from JWKS.
RS cache still holds K1.
RS continues verifying signatures from K1.
~~~

Therefore a key-compromise plan requires **invalidating/updating JWKS caches**, restarting/reconfiguring verifiers if needed, restricting algorithms/issuers/key sources, and monitoring rollout. Never assume publishing a new JWKS makes every RS distrust K1 instantly.

**Warning:** removing a key invalidates **many legitimate tokens** and can cause outages. For one leaked access token, never "rotate the whole signing key" instead of targeted revocation unless the key itself is compromised.

### 14.3. Signing Keys Do Not Replace Tenant/Ownership Checks

Token T1 carrying the newest K2 signature does not prove the subject may read every resource. Even after clean key rotation, RSs still enforce issuer/audience/scope and business authorization.

## 15. Java / Spring Security: Adding Revocation Checks Beyond JWT Validation

A **Spring Security OAuth2 Resource Server** validates JWT access tokens via issuer/JWKS. When early revocation is required, **add matching state validation** rather than relying solely on `exp`.

### 15.1. Starting Resource Server Configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

This configures issuer/JWT validation per framework defaults, yet **does not ensure Orders API audience, token type/profile, grant state, or business authorization**. For opaque tokens, Spring Security has separate introspection mode; never point a JWT decoder at non-JWT opaque tokens.

### 15.2. Adding Audience and Grant Status Validators

This example adds **custom JWT validators** to a Resource Server. Verify Spring Security APIs/versions in your environment; this illustrates design structure, not complete production config:

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtDecoders;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtConfig {
    private static final String ISSUER = "https://login.example.com";
    private static final String AUDIENCE = "https://orders.example.com";

    @Bean
    JwtDecoder jwtDecoder(GrantStateProvider grantStateProvider) {
        NimbusJwtDecoder decoder =
            (NimbusJwtDecoder) JwtDecoders.fromIssuerLocation(ISSUER);

        OAuth2TokenValidator<Jwt> audienceValidator = token -> {
            if (token.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Wrong audience", null));
        };

        OAuth2TokenValidator<Jwt> revocationValidator =
            new GrantStateValidator(grantStateProvider);

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audienceValidator,
            revocationValidator
        ));
        return decoder;
    }
}
~~~

`GrantStateProvider` and `GrantStateValidator` are **application-defined components**, not built-in Spring types. Also add token type/profile validation (e.g., per JWT access token profile), scope authority mapping, and object-level authorization.

**Caution:** validators must not trust `grant_id`/version until the JWT's signature and issuer/audience/time have been verified. In `NimbusJwtDecoder`, tokens are parsed/verified before running validators; nevertheless test how your framework orders validators and avoid inspecting unverified JWT claims in an independent HTTP filter.

### 15.3. GrantStateValidator: Failing Closed When State Is Too Stale

Java pseudocode matching Spring's validator interface:

~~~java
import java.time.Clock;
import java.time.Instant;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class GrantStateValidator
        implements OAuth2TokenValidator<Jwt> {

    private final GrantStateProvider store;
    private final Clock clock = Clock.systemUTC();

    public GrantStateValidator(GrantStateProvider store) {
        this.store = store;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getIssuer() == null) {
            return fail("Issuer missing");
        }
        String issuer = jwt.getIssuer().toString();
        String grantId = jwt.getClaimAsString("grant_id");
        Object rawVersion = jwt.getClaim("grant_ver");

        if (grantId == null || !(rawVersion instanceof Number)) {
            return fail("Grant binding missing");
        }

        long presentedVersion = ((Number) rawVersion).longValue();
        GrantState state;
        try {
            state = store.currentState(issuer, grantId);
        } catch (Exception unavailable) {
            // Illustrative policy: fail closed when state cannot be verified.
            return fail("Grant state unavailable");
        }

        if (state == null || !state.active()
                || state.version() != presentedVersion
                || state.freshUntil().isBefore(clock.instant())) {
            return fail("Grant revoked or state stale");
        }
        return OAuth2TokenValidatorResult.success();
    }

    private static OAuth2TokenValidatorResult fail(String reason) {
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", reason, null));
    }
}
~~~

In this snippet:

- `GrantState` is assumed to expose `active()`, `version()`, `freshUntil()`.
- `GrantStateProvider` must supply **authoritative/cached security state** with freshness guarantees, never an indefinitely cached `ACTIVE`.
- Without internal-profile `grant_id`/`grant_ver`, use another strategy like a `jti` denylist, introspection, or subject epoch; never convert every JWT into a grant token arbitrarily.
- The pseudocode returns `invalid_token` on unavailable state to **fail closed**, though production may separate operational 503 errors from genuinely revoked tokens. What matters is **never returning ALLOW** when state cannot be verified.
- `freshUntil` must be set by the trusted state-sync mechanism, never forged locally as `now + 24h`.

**Do not copy this snippet assuming it is a complete instant-revocation system.** How `store.currentState` and its caching/invalidation behave determines actual propagation latency.

### 15.4. Protecting Actions/Resources After Token Validation

~~~java
// Spring MVC pseudocode; configure Method Security if using @PreAuthorize.
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@GetMapping("/api/orders/{orderId}")
public OrderDto readOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    VerifiedActor actor = actorFactory.fromValidatedAuthentication(
        authentication);

    return ordersService.readForAuthorizedActor(actor, orderId);
}
~~~

`VerifiedActor` must derive from the **verified principal/token**. `ordersService.readForAuthorizedActor` must enforce owner/tenant/sharing checks. A revocation check returning `active` never means the actor may read any arbitrary order.

### 15.5. Spring Opaque Token Introspection

For opaque tokens, the RS can configure an introspection endpoint:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://login.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

**Configuration examples** depend on Spring Security version and AS contract. RS introspection client credentials must reside on the server/secret manager. Enforce audience/issuer/scope limits and post-introspection policies; **never assume zero caching** if your application/customizer adds caching.

When an introspection call fails, never return `active=true`. Design timeouts, retry/backoff, circuit breakers, and error semantics per risk so outages never create a fail-open hole.

## 16. Java Pseudocode: AS Revoke, Transactional Outbox, and Event Consumer

At the AS, model revocation via **versioned state changes and durable events**, rather than firing a message and hoping consumers write to DBs.

### 16.1. AS Updating Grant and Outbox in One Transaction

~~~java
// Pseudocode, not a built-in Spring Authorization Server API.
RevocationReceipt revokeGrant(
        VerifiedRevocationActor actor,
        String grantId,
        String reasonCode) {

    return transaction.run(() -> {
        Grant grant = grantStore.lockAndRead(grantId);
        revocationPolicy.requireAuthorized(actor, grant);

        if (grant.isRevoked()) {
            return RevocationReceipt.alreadyRevoked(
                grant.id(), grant.securityVersion());
        }

        long nextVersion = grant.securityVersion() + 1;
        grantStore.markRevoked(
            grant.id(), nextVersion, clock.instant());

        outboxStore.insert(new SecurityEvent(
            newEventId(),
            "GRANT_REVOKED",
            grant.issuer(),
            grant.id(),
            nextVersion,
            reasonCode));

        return RevocationReceipt.committed(
            grant.id(), nextVersion);
    });
}
~~~

Pseudocode shows only the decision structure. Production must verify actor authorization to revoke the grant, idempotency, concurrency, indexes, token family mapping, and RFC 7009 error semantics. A `/revoke` request may pass a token rather than a direct `grantId`; the AS must resolve the right grant/token under client binding without disclosing raw tokens.

### 16.2. Idempotent and Version-Aware Consumer

~~~java
// Pseudocode: source trust, ordering, durability, checkpoints required.
void onSecurityEvent(SecurityEvent event) {
    eventVerifier.requireFromTrustedIssuer(event);
    schemaValidator.requireKnownEvent(event);

    securityStateStore.transaction(() -> {
        SecurityState state =
            securityStateStore.lockAndRead(
                event.issuer(), event.aggregateId());

        if (state != null && state.version() >= event.version()) {
            return; // duplicate or stale event
        }

        if ("GRANT_REVOKED".equals(event.type())) {
            securityStateStore.upsertRevoked(
                event.issuer(), event.aggregateId(), event.version());
            introspectionCache.evictGrant(
                event.issuer(), event.aggregateId());
        } else {
            throw new UnsupportedSecurityEventException(event.type());
        }
    });

    brokerCheckpoint.ackAfterStateApplied(event.eventId());
}
~~~

**Do not treat this as an "exactly once" contract.** Components must coordinate durably: state/cache invalidation commits, offset acks, retries, and reconciliation. If cache eviction is non-transactional with the security store, ensure **the final event still clears stale caches** or the RS checks security version before returning ALLOW.

### 16.3. Race Between Cache Fill and Invalidation

Scenario:

~~~text
T0: RS queries grant v4 ACTIVE (pending over network).
T1: Consumer receives revoke v5, evicts cache.
T2: Request T0 returns v4 ACTIVE.
T3: RS writes v4 ACTIVE into cache again.
~~~

This is a **cache fill race**. Calling `evict` at T1 alone is insufficient; apply:

- Cache entries carrying **security versions**.
- Write paths refusing to overwrite newer versions with older ones.
- Revalidation when epoch mismatches appear.
- Never caching positive state past the freshness budget.
- Ensuring authoritative sources do not return stale snapshots violating the SLO.

### 16.4. Authority Rules and Event Authentication

Security events must enforce:

- Authenticated producers (mTLS/broker identity/signatures per trust boundary).
- Authorization over event type/issuer/aggregate.
- Schema versioning and input validation.
- Event IDs for dedup and aggregate versions to block out-of-order writes.
- Timestamps for measuring lag, **not** as the sole ordering key.
- Audit trails and controlled dead-letter handling.

An attacker must never be able to publish a spoofed `GRANT_ACTIVE` event reviving a revoked grant. Allowlist event types and state transitions, establishing **monotonic tombstones** for revocations.

## 17. Token Storage, Revocation State, and Privacy

Revocation propagation produces sensitive data (grant IDs, subject IDs, token fingerprints, client IDs, account lock reasons). Systems must not trade **security gains** for leaking secrets across brokers/logs.

### 17.1. Never Put These in Events or Logs

~~~text
Authorization: Bearer <ACCESS_TOKEN>
refresh_token=<REFRESH_TOKEN>
id_token=<SIGNED_ID_TOKEN>
client_secret=<CLIENT_SECRET>
private_key=<PRIVATE_KEY>
cookie=<SESSION_COOKIE>
authorization_code=<CODE>
code_verifier=<VERIFIER>
~~~

When identifying tokens for denylists, prefer `iss+jti` after JWT verification or an **HMAC fingerprint** for opaque tokens; never store raw tokens as metric dashboard keys.

### 17.2. Permissible Operational Metadata

~~~text
traceId
issuerId
grantId (internal opaque reference)
eventId
securityVersion
eventType
reasonCategory
resourceServerId / region
commitTimestamp
publishTimestamp
consumerAppliedTimestamp
cacheFreshUntil
enforcementDecisionCategory
~~~

Each field still requires data classification and retention limits. `grantId` or subject references can link personal activities; never treat renamed identifiers as fully anonymous.

### 17.3. Protecting the Revocation Store

Only services with legitimate need may read or modify grant/denylist state. `UNREVOKE` operations or reverting from REVOKED back to `ACTIVE` must be blocked by policy; re-granting permission requires a **new grant**. Apply controlled backup/restore procedures: restoring a DB from an old snapshot must never make revoked grants **active again**.

During failover/restore, reconcile **security high-watermarks** and replay post-snapshot events; otherwise, the system may "forget" recent revocations.

## 18. Threat Model: Paths Where Revocation Fails to Reach

| Flaw / Oversight | What Happens | Required Control |
|---|---|---|
| **Offline JWT skips state check** | Revoked access token works until `exp` | Short TTL or online state/denylist/grant epoch |
| **Long introspection positive cache** | Old `active=true` outlives AS revoke | Short TTL, event invalidation, freshness checks |
| **Stale replica** | Introspection returns ACTIVE from read replica post-revoke | Consistency/authoritative reads meeting SLO |
| **Outbox lacks transaction** | DB revoked, event never published | Transactional outbox and retries |
| **Consumer acks too early** | Event lost before state updates | Ack after durable apply or reconciliation |
| **Consumer offline during event** | An RS retains stale state | Durable replay/checkpoints, bootstrap snapshots |
| **Out-of-order event** | ACTIVE snapshot overwrites REVOKED | Monotonic versions, idempotency |
| **Cache fill race** | v4 ACTIVE written back after v5 invalidation | Version-aware cache writes |
| **Broken multi-region LWW** | Another region revives revoked grant | Authoritative ordering/tombstones |
| **Fail-open on outage** | Broker/AS unreachable, RS still ALLOWs | Fail policies, freshness deadlines, observability |
| **Internal RS bypass** | Gateway blocks, yet downstream accepts direct tokens | Enforcement on every trust boundary |
| **Refresh family unrevoked** | Attacker mints new access tokens despite T1 blocked | Family/grant revocation at AS, reuse detection |
| **Subject disable unpropagated** | Locked user calls APIs using old JWTs | Subject epoch or policy lookups |
| **Client de-registration AS-only** | Old JWTs of malicious app still accepted | Client epoch/denylist per policy |
| **JWKS cache holds exposed key** | Forged tokens signed with K1 still verify | Emergency key trust invalidation |
| **Long-lived denylist cache** | RS misses revoked `jti` | Invalidation/TTL and versioned state |
| **Denylist entry purged early** | Unexpired T1 returns to ALLOW | Retention past expiry + leeway |
| **Unauthenticated events** | Attacker publishes fake state | Producer auth, ACLs, schema + version checks |
| **Old snapshot restored** | Revoked grant becomes ACTIVE again | Security event reconciliation/replay post-restore |
| **Business policy skipped** | Active token reads another tenant's data | Object/action/tenant authorization at RS |

### 18.1. Separate "Security Failure" from "Operational Failure"

Distinguish two cases:

**A. A genuinely revoked token is still ALLOWED by an RS.** This violates enforcement policy / propagation SLO if early blocking was promised.

**B. An RS cannot verify state due to an introspection outage.** This is an uncertain state. The system may fail closed, return temporary errors, use approved snapshots within a hard TTL, or explicitly accept the risk—never quietly turn "unknown" into "definitely ACTIVE."

### 18.2. Forged Revocation Events Are Also an Availability Risk

An attacker injecting fake `USER_REVOKED` events can lock out many users. Event authentication/integrity thus prevents both **bypasses** and **denial of service**. Even systems supporting revoke-only events must verify producer authority over the target issuer/tenant/user.

### 18.3. Minting New Tokens While Grant Is Revoked

A dangerous race:

~~~text
T0: Refresh request reads grant g-947 ACTIVE.
T1: Admin revokes g-947, commits REVOKED.
T2: Refresh request issues new access token from stale grant.
~~~

The AS must bind **refresh/token issuance and revocation** via transactions/version checks or equivalent consistency. Stopping RSs from accepting T1 is insufficient if the AS still mints T2 after grant revocation.

### 18.4. Never Let Replayed Events Resurrect Grants

Repeated `GRANT_REVOKED` events must be idempotent. Stale `GRANT_ACTIVE` events arriving late must not overwrite revocations. Re-authorization must create a **new grant/generation** cleanly rather than flipping old state backwards.

## 19. End-to-End Revocation Propagation Test Matrix

A test calling `/revoke` and asserting HTTP 200 **does not test propagation**. Provision test credentials, revoke them, and prove rejection across every in-scope RS.

### 19.1. RFC 7009 and AS State

| Scenario | Expected Result |
|---|---|
| Valid client revokes its own refresh token | AS processes revocation per contract |
| Revoke non-existent token | HTTP 200 in valid RFC 7009 flow, no existence leak |
| Client fails registered auth method | AS rejects per client authentication policy |
| Client A tries revoking B's token | AS blocks violating client binding |
| Wrong `token_type_hint` | Hint never trusted as authority or true token type |
| Revoke R1 right after R1 rotated to R2 | Family/reuse policy responds consistently |
| Concurrent grant revocation and refresh | No new access/refresh tokens issued against policy |
| AS crashes post-commit before publish | Outbox retry still delivers event |
| AS receives duplicate revokes for same grant | Idempotent, no corrupt state |
| Refresh attempted with revoked R1 | New token issuance rejected |
| Refresh request alters scope/audience | Cannot escalate beyond original grant |

### 19.2. JWT/Opaque at the Resource Server

| Scenario | Expected Result |
|---|---|
| Valid JWT signature, unexpired, grant revoked | RS rejects when system commits to early revocation |
| Expired JWT, absent from denylist | Still rejected by `exp` |
| JWT wrong issuer or audience | Rejected even when grant state is ACTIVE |
| JWT missing grant version in profile requiring it | Rejected, no silent fallback |
| Identical `jti` across two distinct issuers | No cross-revocation thanks to issuer namespacing |
| Denylist entry for T1 at Orders API | T1 blocked across all Orders API instances |
| Opaque token introspection `active=false` | RS rejects |
| Opaque token `active=true` with another API's `aud` | RS rejects |
| JWT has read scope, yet order belongs to Bob | Denied by resource policy |
| ID token presented as access token | RS rejects wrong type/audience |
| Refresh token sent as Bearer to RS | RS rejects wrong credential |
| Offline JWT without state checks | Test **explicitly verifies `exp` window** by design, never assuming instant revocation |

### 19.3. Caching and Propagation

| Scenario | Expected Result |
|---|---|
| RS caches introspection ACTIVE, then revoked | Cache expires/invalidates within freshness budget |
| AS revokes, broker lags 30 seconds | System alerts on SLO breach or falls back fail-closed |
| Consumer receives duplicate revoke event | Idempotent, version never regresses |
| Consumer receives v4 ACTIVE after v5 REVOKED | Grant not resurrected |
| Event version higher than local | State updated / cache evicted durably |
| Cache fill v4 returns after v5 invalidation | Version-aware cache refuses stale ACTIVE |
| RS restarts after prior grant revocation | Bootstraps snapshot/replay; never accepts grant due to empty cache |
| New RS scales out from clean image | Refuses sensitive traffic until freshness met |
| Broker disconnected for 10 minutes | Fail behavior aligns with risk policy and monitoring |
| Introspection reads stale replica | Test catches consistency lag and validates fix |
| Multiple RSs across two regions | Every instance/region rejects credential within SLO |
| Region failover / DB restore | Revocation tombstones/checkpoints preserved |
| Outbox event unpublished | Publisher retries; event not prematurely marked done |
| Consumer crashes post-update prior to ack | Safe replay, uncorrupted state |

### 19.4. Refresh Tokens, OIDC, and Key Rotation

| Scenario | Expected Result |
|---|---|
| R1 rotates to R2 | R1 USED, only policy-valid token active |
| Attacker reuses R1 | Reuse detected and token family/grant handled |
| Two concurrent refresh requests with R1 | Never creates two valid active branches violating policy |
| Refresh family revoked, yet JWT T1 unexpired | T1 blocked early only if RS has propagation control |
| User logs out at RP | Matching session destroyed; tokens handled per policy |
| OIDC Back-Channel Logout | RP session handled; never assume RS revoked all JWTs |
| User disabled | No new tokens issued; RS honors subject epoch/policy |
| Client registration disabled | AS blocks issuance; old tokens handled per plan |
| Planned signing key rotation | Unexpired K1 tokens remain valid per rotation policy |
| K1 compromised | Emergency key invalidation updates all verifiers within target time |

### 19.5. Chaos and SLO Testing

A test suite can:

1. Issue test JWT T1 for grant g-947; verify Orders API accepts it for the test resource.
2. Revoke g-947; record the AS **commit** timestamp.
3. Send safe test probes across every RS instance/region per measurement design (never production tokens).
4. Record when each enforcement point first rejects T1.
5. Inject faults: broker pauses, consumer crashes, stale caches, replica lag, rolling restarts.
6. Verify no location stays ALLOW past the hard freshness bound if policy forbids it.
7. Confirm tokens do not **resurrect** upon event replay/restore.
8. Confirm unrelated tokens/grants **are not mistakenly revoked**.
9. Confirm business authorization still blocks cross-tenant/object access even while token state is ACTIVE.
10. Inspect logs/test reports for absence of raw tokens, refresh tokens, or client secrets.

**You cannot prove a system always rejects within X seconds from a single test on one node.** Test distributed topologies, boundary timings, and failure paths.

## 20. Reasoning Scenarios

### Scenario A — AS Reports Revoke 200, JWT Still Unexpired

Alice revokes her refresh token at 10:03. Orders API checks only JWT signature/audience/`exp`, and T1 expires at 10:15.

**Question:** Can the API accept T1 at 10:05 and return 200?

**Answer:** Yes, in an offline-JWT-only design. HTTP 200 from RFC 7009 does not mean every RS knows about revocation. Blocking before expiry requires grant state/denylist/introspection or an equivalent mechanism.

### Scenario B — Opaque Token with Introspection Cache

The AS returns `active=false` right after revocation, yet Orders API cached `active=true` for 60 seconds.

**Question:** Why might the RS keep accepting?

**Answer:** The RS trusts a **stale positive cache** until re-introspection or invalidation. Designs must bound TTLs, emit invalidations, and align freshness policy with SLOs.

### Scenario C — Broker Reports Publish Success

AS successfully publishes `GRANT_REVOKED`; Orders API receives it, while offline Billing API has not.

**Question:** Can we report "revoked everywhere"?

**Answer:** No. Publish success differs from enforcement acknowledgement. Measure consumer apply and token rejection across every in-scope RS/region, or fail closed when unconverged.

### Scenario D — ACTIVE Event Arrives After REVOKED

Consumer already saved g-947 `REVOKED, version=5`, then receives a delayed snapshot `ACTIVE, version=4`.

**Question:** Should it revert to ACTIVE?

**Answer:** No. Stale events must be ignored via monotonic versioning; revoked grants must never resurrect from old snapshots.

### Scenario E — Cache Invalidation Race

Revoke event v5 evicts the cache, yet an earlier in-flight DB-replica read returns v4 ACTIVE and writes it back.

**Question:** Why wasn't `cache.evict()` alone enough?

**Answer:** A cache fill race lets stale data overwrite invalidation. Use version-aware writes, authoritative state, and freshness checks to prevent stale overwrites.

### Scenario F — Disabling Introspection During Outage

Introspection endpoint is temporarily unreachable; API falls back to "if JWT signature is valid, ALLOW."

**Question:** What risk does this create?

**Answer:** A **fail-open path** letting revoked tokens work. Sensitive actions need fail-closed/revalidation or risk-approved hard-TTL stale caches—never silent fallback.

### Scenario G — Revoking R1 Without Revoking R2

R1 rotated to R2, and an attacker reuses R1. The system rejects R1 yet lets R2 keep working.

**Question:** Does this satisfy reuse detection goals?

**Answer:** Depends on policy, yet for suspected family compromise blocking only R1 falls short. The AS needs family/grant awareness to evaluate revoking R2 and related tokens, since it cannot tell who holds the legitimate copy.

### Scenario H — One Device Lost

Alice loses her phone while her trusted laptop stays in active use.

**Question:** Must the system revoke the entire user?

**Answer:** Not necessarily. With trusted grant/device/session bindings, only the lost device needs revocation; if devices cannot be separated or risk is extreme, broader revocation may be warranted. Scope per threat model.

### Scenario I — User Loses a Role

Alice loses `FINANCE_APPROVER`; her active access token carries `roles=["FINANCE_APPROVER"]`.

**Question:** Should that claim be trusted for approval actions?

**Answer:** Not if policy demands current roles. The RS must recheck roles/epochs or use TTLs short enough for the risk budget; past consent/login does not replace current authorization.

### Scenario J — Billing API JWT Sent to Orders API

T1 has a valid signature and is unrevoked, yet `aud` targets Billing API only.

**Question:** Can Orders API ALLOW because T1 is active?

**Answer:** No. Audience validation is independent. An unrevoked token does not prove the right API; RSs must verify `iss`, `aud`, scope, time, and resource policy.

### Scenario K — Expired Token Purged from Denylist

T1 passed `exp` and was cleaned from the denylist per proper retention.

**Question:** Could T1 be accepted again once its denylist entry vanishes?

**Answer:** Not if the RS verifies `exp` properly and rejects expired tokens. The denylist is an extra layer, not a replacement for expiration. Cleanup must account for leeway so entries aren't purged while validators might still accept.

### Scenario L — New RS Boots with Empty Cache

Orders API scales out and subscribes from the latest broker offset; grant g-947 was revoked yesterday.

**Question:** Why is this a vulnerability?

**Answer:** The new node misses past events. If an empty cache is treated as ACTIVE, old tokens get accepted. Use snapshots/replay/checkpoints and readiness/fallbacks before serving traffic.

### Scenario M — Signing Key Rotation

The AS starts signing with K2 yet keeps K1 in JWKS to verify unexpired older tokens.

**Question:** Does that mean K1 was compromised or all K1 tokens are revoked?

**Answer:** No. That is normal planned rotation. Emergency key compromise has distinct trust-invalidation and propagation needs with substantial blast radius.

### Scenario N — Key Compromised, JWKS Cache Unrefreshed

Private key K1 leaks; AS drops K1 from JWKS. One RS still caches K1 and keeps accepting K1 signatures.

**Question:** What must be done?

**Answer:** Design emergency JWKS trust invalidation/updates across all verifiers, track completion, and consider fail-closed behavior rather than merely updating the JWKS file and assuming convergence.

### Scenario O — Multi-Region Overwrite

Region A revokes grant version 7. Region B holds an ACTIVE version 6 copy and restores a DB snapshot; timestamp-based last-write-wins replication lets version 6 overwrite.

**Question:** Root cause?

**Answer:** Revocation state lacked monotonic authority/version conflict resolution. Enforce tombstones/version ordering and post-restore replay/reconciliation, never local timestamps.

### Scenario P — Admin Disables Client

AS deletes client registration `third-party-99`. RS still accepts access tokens issued to that client yesterday.

**Question:** Why?

**Answer:** RSs do not automatically query the AS client registry per request. Blocking old tokens before `exp` requires a client revocation epoch/state/denylist or equivalent policy.

### Scenario Q — Downstream Bypasses Gateway

API Gateway enforces revocation, yet an internal microservice lets callers hit Orders API directly with JWT T1.

**Question:** Is gateway checking enough?

**Answer:** Not when bypass paths exist. Orders API or its trusted enforcement layer must check token revocation/resource policies; lock down network topology/mTLS/service trust to close bypasses.

### Scenario R — Token Stolen Prior to Revocation

Attacker uses T1 to download data at 10:02; Alice revokes at 10:03 and all RSs block within 2 seconds.

**Question:** Was all impact undone?

**Answer:** Previously read data cannot be undone. Revocation stops future access; incident response must review logs, exported data, executed actions, and downstream rights.

### Scenario S — Positive Cache During AS Outage

RS holds an 8-minute-old ACTIVE introspection cache; AS goes down. Developers enable indefinite `serve-stale=true` to avoid user disruption.

**Question:** What is wrong?

**Answer:** Revoked tokens could stay accepted indefinitely via stale state, breaking the revocation SLO. Enforce a hard freshness bound and well-defined fail mode.

### Scenario T — `jti` Reused Across Two Issuers

AS A and AS B both issue tokens with `jti=42`. Orders API revokes A/42, yet the denylist keys solely on `42`.

**Question:** Consequence?

**Answer:** B/42 gets mistakenly revoked or states collide. Namespace keys at least by issuer + `jti` (plus token/profile context as needed).

### Scenario U — Measuring Propagation by Last Request

An RS receives zero traffic post-revocation. A dashboard reports 100% RS enforcement solely because the consumer acked the event.

**Question:** Is that conclusion reliable?

**Answer:** Consumer acks do not necessarily prove enforcement. For high assurance, combine durable applied checkpoints, readiness/health + synthetic test-token probes, and verification that all request paths check state.

### Scenario V — Token Family Revoked Yet RS Still Returns `active=true`

AS emitted a family-revoke event, while Orders API caches opaque introspection `active=true` for 120 seconds.

**Question:** Which part of the design needs improvement?

**Answer:** Link grant/family revocations to related token cache entries, invalidate by version, cap positive TTLs, and revalidate per freshness. Blocking refreshes alone won't stop cached access tokens.

## 21. Incident Response Playbook for Compromised Tokens or Keys

A protocol-compliant revoke call is **one step in incident response**, not the finish line. The goal is halting further access and knowing exact impact scope.

### 21.1. Step 1 — Classify the Incident

| Signal | First Actions to Consider |
|---|---|
| Device refresh token leaked | Revoke device family/grant, inspect rotation/reuse |
| Access token T1 leaked | Revoke T1/denylist or grant per policy, identify RSs accepting T1 |
| User account compromise | Revoke scoped sessions/grants, force reauthentication |
| OAuth client secret/private key leaked | Rotate/revoke client credentials, stop issuance, evaluate old tokens |
| AS JWT signing key leaked | Emergency key trust invalidation across all RSs/regions |
| Excessive admin rights misissued | Fix grant/policy, block access, audit business actions |

First separate **raw access tokens**, **refresh tokens**, **OAuth client credentials**, **signing keys**, and **browser session cookies**—they have distinct propagation paths.

### 21.2. Step 2 — Scope Affected Tokens/Grants and Enforcement Points

Collect protected metadata:

~~~text
issuerId
clientId
grantId / tokenFamilyId
subjectReference
resourceAudiences
affectedTokenIds or HMAC fingerprints
issuedAt / expiresAt
revokedAt / securityVersion
knownResourceServers / regions
~~~

Never put raw tokens in investigation tickets. Link **AS issuance → grant → RS access logs** using proper IDs/audit metadata.

### 21.3. Step 3 — Commit Revocation and Halt New Issuance

- AS stores revocation state atomically, blocking refreshes and new token issuance under revoked grants.
- For client/key compromise, replace credentials/trust and scope old access tokens.
- Record **outbox/security events** in the same transaction or equivalent consistency mechanism.
- Prevent retries or failed rollbacks from restoring ACTIVE state.
- For user account compromise, trigger step-up/reauthentication and session controls.

### 21.4. Step 4 — Propagate Decisions to RSs and Observe Convergence

1. Publish events / replay outbox.
2. Check consumer checkpoints, current versions, and cache invalidations across every region.
3. If an RS exceeds its freshness budget, fail closed or isolate traffic per plan.
4. Measure enforcement using safe test tokens/canaries; never replay stolen credentials across unauthorized production environments.
5. Record commit/propagate/enforce timestamps per incident scope.
6. Verify no bypasses remain via internal services/batch jobs/exports.

**Never declare "fully locked down" solely because the AS dashboard shows REVOKED.** Reports must separate AS certainty from RS enforcement certainty.

### 21.5. Step 5 — Assess Business Impact

Revocation does not undo:

- Downloaded or exfiltrated data.
- Approved/settled transactions.
- Queued background jobs.
- Downstream tokens obtained via token exchange prior to the incident.
- Unlinked sessions/service credentials outside the revoked grant.

Investigate exercised permissions and actions; cancel jobs, contain exported data, and run security notifications/legal workflows per policy.

### 21.6. Step 6 — Post-Incident Review

An incident review should answer:

- Why did the credential leak or the grant get misissued?
- When did revocation commit and when did the last RS reject?
- Were any requests ALLOWED after `revoked_at` beyond budget?
- Which broker/cache/replica/region introduced major lag?
- Were any events lost, overwritten by stale data, resurrected on restore, or caught in cache fill races?
- Should TTLs shrink, sender constraints be added, hard freshness bounds tightened, or object policies strengthened?
- Which tests must be added to CI/chaos suites?

Never treat "observed no more requests" as strong proof that all RSs enforce correctly; verify architecture and probes directly.

## 22. Revocation Propagation Design Checklist

1. **Define scope:** revoking access token, refresh token, grant, token family, session, user, device, or client?
2. **Decision ownership:** which authoritative source writes state, who may change it, with audit/idempotency?
3. **RFC 7009:** endpoint uses HTTPS, proper client binding, `token_type_hint` is strictly a hint, and HTTP 200 does not prove system-wide enforcement.
4. **AS token endpoint:** reject refresh/issuance when grant/family is REVOKED; handle rotation/reuse/transaction races.
5. **Token format:** offline JWTs have a window up to `exp`; opaque introspection depends on caches/replicas.
6. **Expected audience:** RS checks issuer, audience, token type, time, scope, and resource/action/tenant rights.
7. **Early revocation:** if needed, use introspection/state checks, `jti` denylists, grant/session epochs, or hybrids.
8. **Caching:** positive TTL has a hard upper bound, never exceeds `exp`, invalidates accurately per token/grant, and never caches network failures as ACTIVE.
9. **Event durability:** transactional outbox, retries, producer auth, event IDs, aggregate versions, and replay.
10. **Ordering:** handle duplicates/out-of-order via monotonic versions; never resurrect REVOKED from stale ACTIVE snapshots.
11. **Bootstrap:** new RSs have snapshot/catch-up/readiness checks; empty caches never imply unrevoked.
12. **Multi-region:** pick fitting consistency/conflict resolution; manage stale replicas and DB restores.
13. **Failure modes:** define fail-closed/fail-open/serve-stale per action, with freshness deadlines and proper errors.
14. **SLO:** define t1 commit and t5 enforcement milestones; measure P99/outlier lag per RS/region.
15. **Refresh families:** rotation or sender constraints per profile, reuse detection, and family revocation.
16. **Logout/disable:** OIDC RP sessions, OAuth grants, disabled accounts, and role/tenant changes handled along distinct boundaries.
17. **Key compromise:** playbook for invalidating JWKS/verifier caches, distinct from planned key rotation.
18. **Data minimization:** events/logs exclude raw tokens, client secrets, private keys, and session cookies.
19. **Testing:** revoke while tokens remain unexpired; test multi-region RSs, chaos brokers, cache fill races, restores, and replays.
20. **Incident response:** verify tokens blocked at enforcement points and audit prior API access—never stop at AS HTTP 200.

### 22.1. Quick Selection Flow

~~~mermaid
flowchart TD
    A[Need to revoke token before exp?] --> B{No}
    B -- Can wait for exp --> C[Short-lived JWT + proper exp check]
    A --> D{Yes}
    D --> E{Can RS check state online?}
    E -- Yes --> F[Introspection or authoritative grant state]
    E -- No / need lower latency --> G[Local denylist/epoch + event propagation]
    F --> H[Cache TTL and fail policy]
    G --> I[Outbox, durable events, version, snapshot]
    H --> J[Verify enforcement across all RSs / regions]
    I --> J
    J --> K[Measure propagation SLO and chaos tests]
~~~

This diagram only guides initial architecture selection; systems often combine multiple mechanisms. What decides security is **RSs actually rejecting revoked tokens within the approved security window**, even under caching, network partitions, or fresh deployments.

### 22.2. One-Minute Summary

~~~text
Revocation request accepted
         ≠
AS revocation state committed
         ≠
Event delivered to RS
         ≠
RS enforced revocation.

Refresh token revocation:
    blocks obtaining new tokens at AS.

Offline JWT access token:
    can still live until exp without checking revoke state.

Opaque + introspection:
    can block early, yet caches/replicas can go stale.

Event-driven propagation:
    needs outbox + idempotency + versioning + replay + freshness.

Resource Server:
    valid token + not revoked + audience/scope
    + principal/action/resource/tenant policy.
~~~

**Conclusion:** Revocation propagation is the challenge of **delivering revocation decisions from trusted sources to every credential-accepting enforcement point with measurable latency and safe failure behavior across distributed systems**. RFC 7009 defines how to ask the AS to revoke tokens, yet **never replaces RS enforcement of the new state**. Self-verifying JWTs, opaque introspection, denylists, grant versions, and event-driven cache invalidation each carry distinct risk windows. Choose your architecture around **desired cutoff time, fault tolerance, latency, privacy, and resource sensitivity**, while always enforcing **resource/action** authorization even on valid tokens.

## References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, response semantics, `token_type_hint`, and effects on same-grant tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` state, protecting introspection endpoints, and caching considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, grants, client authentication, and token endpoint.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh rotation/sender-constrained tokens, token theft, and security policies.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `exp`, `nbf`, `iat`, `jti`, and validation semantics.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims, issuer, audience, and token type.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials and resource server error semantics.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession sender constraints.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/downstream tokens, subjects, and actors.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): logout notifications to Relying Parties, distinct from OAuth token revocation.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, login sessions, and OIDC.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoders, validators, and issuer/audience.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and resource server integration.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): token issuance, client registration, refresh tokens, and extension points.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): token storage, refresh/revocation, and OAuth protection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): default deny, least privilege, and resource authorization.
