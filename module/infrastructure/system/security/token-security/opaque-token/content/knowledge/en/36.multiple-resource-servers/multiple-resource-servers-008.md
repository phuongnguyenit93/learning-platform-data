# Synchronizing Revocation

A microservices system has three **Resource Servers (RS)**: **Orders API**, **Billing API**, and **Inventory API**. All three accept **opaque access tokens** issued by a single **Authorization Server (AS)**. Clients can call these services through an API gateway, or a backend can call appropriately authorized APIs. Each RS is configured for **RFC 7662 Token Introspection** and may cache results to reduce latency.

At 10:00, a user logs out or security personnel detect a compromised token and instruct the AS to **revoke** it. Orders has already received `active:false`, but Billing still has a cached `active:true`. Inventory is in another region and has not yet received the revocation event. Meanwhile, the gateway maintains its own authentication cache. **The token has been revoked at the AS, yet it can still pass through one or more access paths.**

That is the problem of **“Synchronizing Revocation”** in the **Multiple Resource Servers** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. This lesson explains how to organize **authoritative token state, propagation, cache invalidation, deny state, event versioning, and fail-closed policies** across multiple RSs, rather than just how to call the `/revoke` endpoint.

> **Principle:** Revocation is a **state decision made by the AS**, while each RS is responsible for **enforcing that decision** within the published security and latency bounds. One RS receiving an event does not prove other RSs have received it. **An HTTP 200 from the revoke endpoint does not mean every RS has stopped accepting the token.**

**Learning scope:** OAuth 2.0 opaque access tokens, RFC 7009 (revocation), RFC 7662 (introspection), Bearer tokens, scope/audience, expiration, caching, AS availability, and multi-RS coordination. The Spring Boot 3.x, Spring Security 6.x, Java 17+, and Kafka/Redis examples are **illustrative architecture** only; do not assume every AS has a revocation event bus. All URIs, tokens, IDs, and timestamps are synthetic examples.

## 1. Multi-Resource-Server Architecture and the Core Problem

Suppose:

| Component | Resource identifier / audience | Typical scopes | Authentication cache |
| --- | --- | --- | --- |
| Orders RS | `https://api.orders.example` | `orders.read`, `orders.write` | L1 memory + Redis L2 |
| Billing RS | `https://api.billing.example` | `billing.read`, `billing.pay` | Redis L2 |
| Inventory RS | `https://api.inventory.example` | `inventory.read` | L1 memory |
| API Gateway | Gateway policies and route metadata | May verify tokens | Gateway-local auth cache |
| AS | `https://auth.example` | Token issuer / manager | Authoritative token/grant store |

Do not treat scope and audience as names merely for logging: **Orders must reject a token with `aud=Billing` even if the scope string matches**, and Billing must enforce its own policy. Each RS must verify the token before applying **domain permissions** such as owner/tenant/ACL.

### 1.1. Normal Flow Diagram

```mermaid
flowchart TB
    CL["Client / BFF"] --> GW["API Gateway<br/>route + optional auth cache"]
    GW --> ORD["Orders RS<br/>L1/L2 introspection cache"]
    GW --> BIL["Billing RS<br/>L2 introspection cache"]
    GW --> INV["Inventory RS<br/>L1 introspection cache"]
    ORD --> INT["RFC 7662 introspection"]
    BIL --> INT
    INV --> INT
    INT --> AS["Authorization Server<br/>authoritative token state"]
```

### 1.2. Revocation Propagation Diagram

```mermaid
flowchart TB
    OP["User / Incident responder"] -->|"RFC 7009 revoke"| AS["Authorization Server"]
    AS --> STATE["Commit revoked state"]
    STATE --> OUT["Durable outbox<br/>nếu AS hỗ trợ"]
    OUT --> BUS["Trusted revocation event channel"]
    BUS --> GW["Gateway invalidation consumer"]
    BUS --> ORD["Orders invalidation consumer"]
    BUS --> BIL["Billing invalidation consumer"]
    BUS --> INV["Inventory invalidation consumer"]
    STATE -. "RFC 7662 fresh state" .-> ORD
    STATE -. "RFC 7662 fresh state" .-> BIL
    STATE -. "RFC 7662 fresh state" .-> INV
```

The **event path** helps RSs detect changes faster than the positive-cache TTL. The **introspection path** gives RSs the primary verification source on cache misses, untrusted event streams, or when revalidation is needed. If the AS does not emit events, you must rely on TTL/online introspection with matching security SLOs.

### 1.3. Four Different States

```text
AS authoritative state:        T = REVOKED
Orders cached state:           T = DENIED
Billing cached state:          T = ACTIVE (stale)
Inventory cached state:        UNKNOWN
Gateway cached state:          T = ACTIVE (stale)
```

You cannot infer from `Orders=DENIED` that the token is denied globally. At this moment, **each API path may make a different decision**. “Synchronizing revocation” means designing how all paths reach **the outcome of rejecting the revoked token** within defined bounds.

## 2. RFC 7009 and RFC 7662: Two Different Operations

### 2.1. RFC 7009: Requesting Token Revocation

An authorized OAuth client can send:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <AUTHORIZED_REVOCATION_CLIENT>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
```

The AS authenticates/authorizes the caller per contract and then applies the revoked state. How the AS handles **access tokens**, **refresh tokens**, other tokens in the same grant, notifications, and transaction commits depends on its profile/policy. RFC 7009 does not define a bus that automatically broadcasts to all RSs.

**HTTP 200 from the revocation endpoint** does not by itself prove that the gateway, RS L1 caches, Redis L2, and multi-region replicas have received the change.

### 2.2. RFC 7662: Querying Token Status

A Resource Server calls:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RESOURCE_SERVER_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
```

A valid response may look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "aud": [
    "https://api.orders.example",
    "https://api.billing.example"
  ],
  "scope": "orders.read billing.read",
  "exp": 1893456000
}
```

After revocation:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**`HTTP 200 + active:false` = inactive token**; a successful introspection HTTP status does not mean access is granted. Spring Security must reject this token and create no `SCOPE_*` authorities.

### 2.3. Do Not Send the Client’s Token as the Caller Credential

There are two credentials:

- **Bearer T**: the access token the client presents when calling an RS.
- **RS caller credential**: the secret/private key/mTLS identity that the RS uses to authenticate to AS `/introspect`.

Each RS should have a **least-privilege caller identity/permission**, such as `orders-rs`, `billing-rs`, and `inventory-rs`. If the AS only allows Billing to introspect tokens intended for Billing, that provides a layer of resource isolation. **Do not use Orders’ RS Basic secret to arbitrarily call Billing’s AS**, and do not log tokens or secrets.

### 2.4. The AS May Return Different Metadata to Each RS

RFC 7662 is a protected endpoint, and the AS may restrict information depending on the caller. Therefore **do not share an arbitrary cached principal across all RSs** without checking issuer, audience, and caller trust context. An active result meant for Orders does not automatically become authorization for Billing.

## 3. Revocation Scope: What Is Being Revoked?

Before emitting events, you must identify the **unit of state**:

| Event type | Subject changed | Risk if misunderstood |
| --- | --- | --- |
| Revoke an **access token T** | That exact token instance T | Another RS uses T still cached as active |
| Revoke **refresh token RT** | RT and related tokens per AS policy | Assuming all ATs are immediately revoked |
| Revoke **grant/family** | Set of tokens of a grant/refresh family | Invalidating only one AT and missing new tokens |
| Logout a **BFF session** | Browser session/cookie and token references per policy | Deleting only cookies while leaked AT remains usable |
| Logout **all devices** | Multiple sessions/grants | False assumption that all token IDs are readily available |
| Disable **OAuth client** | Client registration/credentials and tokens per AS | Confusing secret rotation with AT revocation |
| Disable **user account** | User identity/entitlements | Token may stay active if AS does not link state |
| Revoke **tenant membership** | Domain authorization | Scope stays active; object ACL must deny |
| AS **rotates client credentials** | Caller auth for `/introspect` | RSs with old secrets get AS 401; does not mean tokens are inactive |

**Do not assume “revoke RT = revoke every AT.”** Some ASs have grant-wide semantics, and some do not. The contract must specify which ATs remain active and how RSs are notified.

### 3.1. Independent Tokens per Resource

A client may hold **two distinct access tokens**:

```text
T_orders:
  aud = https://api.orders.example
  scope = orders.read

T_billing:
  aud = https://api.billing.example
  scope = billing.read
```

Revoking `T_orders` does not automatically invalidate `T_billing`. If business rules require “logout all” or “compromised grant,” you must use an AS API/policy that revokes **all related token instances** or advances a grant/family epoch.

### 3.2. Multi-Audience Tokens

A token has:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.billing.example"
  ],
  "scope": "orders.read billing.read"
}
```

If the AS revokes **that exact token instance**, every RS capable of accepting T must stop allowing T. Cache entries may have different keys per resource, but all must be invalidated or denied by a trusted shared marker.

**Do not assume** `orders.read` grants Billing permissions; each RS still enforces its own scope and audience. Multi-audience tokens can widen the blast radius if T leaks, so prefer audience-scoped tokens when resource isolation is needed.

### 3.3. Token Exchange Changes the Related Graph

In microservices, `Orders` may use **OAuth 2.0 Token Exchange (RFC 8693)** to obtain a new token for Inventory:

```text
Client presents T_orders to Orders
Orders exchanges it at AS
AS issues T_inventory with aud=Inventory
Orders uses T_inventory to call Inventory
```

**`T_inventory` is a separate token instance**, not a copy of `T_orders`. If `T_orders` is revoked, `T_inventory` **is not necessarily revoked** unless AS policy links them in a grant/family/delegation chain and controls downstream tokens. Do not implement “cascade revocation” on your own merely by matching the same subject.

### 3.4. One Token Across Multiple RSs Does Not Mean the Same Principal

An AS may return narrowed metadata per caller:

```text
Orders view:
  active=true, scope=orders.read, aud=Orders

Billing view:
  active=true, scope=billing.read, aud=Billing
```

Therefore event fan-out needs a **trusted shared token reference** to revoke all related caches, while positive caches must remain **resource/context-scoped**.

## 4. Defining Correctness and Latency

### 4.1. Milestones

```text
t0  AS receives revoke request
t1  AS commits authoritative state T=REVOKED
t2  AS writes/publishes trusted event
t3  Gateway deny marker applied
t4  Orders deny marker applied
t5  Billing deny marker applied
t6  Inventory deny marker applied
t7  Old in-flight introspection response reaches a cache
```

One measurement can be:

\[
L_{\text{revoke-to-deny}} =
\max\limits_{r\in\text{affected access paths}}
\left(t_{\text{stable-deny},r}-t_{\text{AS-commit}}\right).
\]

**Stable deny** means the token is rejected and **is never accepted again** by a stale cache write/response, within the defined tests and consistency model.

### 4.2. Security Objectives Differ from Latency Objectives

| SLO | Question |
| --- | --- |
| Authentication latency | How long does each RS take to verify a token? |
| Introspection availability | On a cache miss, does the AS respond within budget? |
| Revocation propagation | How soon after AS commit does each RS receive the state? |
| **Revoke-to-deny** | When does the revoked token stop working on all paths? |
| Deny durability | Do pod restarts/Redis failovers lose the marker? |
| No-resurrection | Can a late `active:true` flip a denied token back to allow? |
| Event gap recovery | When a consumer goes offline/loses offsets, how soon is the cache trusted again? |

A team can hit 99.9% API availability and still be wrong if Billing accepts revoked tokens for minutes. **Never use cache hit ratio as a substitute for the revoke-to-deny security metric.**

### 4.3. “Immediate” Needs a Consistent Definition

If revocation events travel through an asynchronous broker, there is always a window between AS commit and RS receipt. You cannot promise **zero stale access across all RSs** using async events alone.

If the requirement is that **every monetary transaction starting/committing after AS revocation must be strictly denied**, the architecture may need a **strongly consistent authorization fence** at the transaction/commit point rather than just TTLs and pub/sub. This increases dependencies and carries availability trade-offs.

### 4.4. In-Flight Requests During Revocation

```text
10:00:00.000 Orders authenticates T (active=true)
10:00:00.010 Orders passes route scope check
10:00:00.020 AS commits revoke T
10:00:00.050 Billing sees deny event
10:00:00.100 Orders commits business operation
```

A Spring `Authentication` already created within a request is not automatically cleared when the bus emits an event. If a sensitive operation must deny before transaction commit, there must be a **commit-time recheck/fencing** along an appropriate consistency boundary. Calling HTTP introspection before commit without synchronizing with revocation can still leave a TOCTOU window.

## 5. AS Is Authoritative; RS Enforces

The recommended architecture distinguishes:

- **Control plane:** AS token state, revocation commands, events/outbox, policy/epoch management.
- **Data plane:** Gateway/RS receiving bearer tokens, introspection cache, deny gate, and route/domain authorization.
- **Trust plane:** TLS, RS caller credentials, event producer authentication, issuer/audience mapping, and cache ACLs.
- **Observability plane:** event IDs, lag, offsets, revoke-to-deny probes, security audits, and incident response.

### 5.1. A Revoke Operation Must Have a Commit Point

Example:

```mermaid
sequenceDiagram
    autonumber
    participant ADMIN as Security operator
    participant AS as Authorization Server
    participant DB as Token State DB
    participant OUT as Transactional Outbox
    participant BUS as Trusted Event Bus
    participant OR as Orders Consumer
    participant BR as Billing Consumer

    ADMIN->>AS: Revoke T / grant per policy
    AS->>DB: Mark T inactive
    AS->>OUT: Record token revoked event
    Note over DB,OUT: Durable atomic transaction if supported
    DB-->>AS: Committed
    AS-->>ADMIN: Revocation result
    OUT->>BUS: Publish with durable retry
    BUS-->>OR: Revoke token reference/version
    BUS-->>BR: Revoke token reference/version
    OR->>OR: Atomic deny+evict; ack after commit
    BR->>BR: Atomic deny+evict; ack after commit
```

If the AS updates the DB and crashes **before publishing**, the event can be lost. A **transactional outbox** is one way to close the dual-write gap, though it does not automatically guarantee exactly-once processing across all RSs.

### 5.2. Events Must Be Published After State Commit

If the AS emits an event before the revocation transaction commits and the transaction rolls back, RSs may reject a token that is still active. For terminal security events, combine **authoritative commit + durable event record**, with the event carrying the exact version/scope.

### 5.3. Why Should the AS Not Broadcast Raw Access Tokens?

A raw bearer access token is a credential. Transmitting it through Kafka/Redis Streams/logs exposes it to every consumer, broker operator, backup, and observer, widening the leak surface.

Prefer:

- An opaque **token reference ID** that cannot be used as a bearer token.
- An appropriate grant/family/version identifier.
- A keyed fingerprint per contract.
- An authenticated event envelope containing issuer and version.

**Token reference ≠ access token** must be a verified contract: if the reference can be presented as a bearer token anywhere, it is still a secret.

## 6. Event Contract So Multiple RSs Interpret It Consistently

An **illustrative internal** schema:

```json
{
  "event_id": "evt-6f9a",
  "event_type": "ACCESS_TOKEN_REVOKED",
  "issuer": "auth-primary",
  "subject_kind": "token_instance",
  "token_ref": "tokref-72931",
  "grant_ref": "grant-88",
  "state_version": 1042,
  "committed_at": "2030-01-01T10:00:00Z",
  "token_not_after": "2030-01-01T10:15:00Z",
  "reason_code": "USER_LOGOUT",
  "schema_version": 1
}
```

**This is not a required format under RFC 7009 or RFC 7662**, only an event contract a system can build for itself.

### 6.1. Which Fields Are Actually Needed?

| Field | Role |
| --- | --- |
| `event_id` | Deduplicate at-least-once delivery |
| `event_type` | Distinguish token instance/family/client/session events |
| `issuer` | Namespace/trust domain |
| `subject_kind` | Subject type of the revocation; avoid confusing user with token |
| `token_ref` | Non-bearer token instance identifier |
| `grant_ref` | Optional if grant-based cascading is needed |
| `state_version` | Authoritative monotonic ordering within the defined scope |
| `committed_at` | Audit/SLO origin timestamp |
| `token_not_after` | Assists marker lifetime per verified AS contract |
| `reason_code` | Operational context; minimize PII |
| `schema_version` | Schema evolution, backward compatibility |

**Version scope must be explicit**: if `state_version=1042` is an AS-wide counter while a consumer treats it as per-token, that is not necessarily wrong, but requires documented semantics; if versions are per-grant, do not compare across different grants.

### 6.2. Distinguish Revocation Scopes

Multiple event types can be used:

```text
ACCESS_TOKEN_REVOKED
REFRESH_TOKEN_REVOKED
GRANT_FAMILY_REVOKED
SESSION_REVOKED
CLIENT_SUSPENDED
SUBJECT_SECURITY_EPOCH_ADVANCED
```

Emit only event types that AS policy **actually defines and guarantees**. Do not use a vague `LOGOUT` string and randomly clear caches of users with the same name.

### 6.3. Do Not Arbitrarily Emit “active=true” Events to Clear Denies

For an access token instance with a unique token ID, `REVOKED` is normally a **terminal state**. A late-arriving “ACTIVE” event must not override the marker. If the AS supports reactivation/token ID reuse, an explicit re-issuance/new-version protocol is required; never rely on arrival order.

### 6.4. Do Not Over-Expose PII/Secrets

`sub`/email, IPs, security incident details, and raw bearer tokens do not belong in every revoke event. Broker ACLs, retention, encryption, and consumer access audits must be designed as for security-sensitive data.

## 7. Token Reference Names Must Be Mappable at Every RS

A practical challenge: an opaque token does not by itself tell an RS its `jti`. An RS may cache by:

```text
HMAC-SHA256(cacheSecret, rawToken)
```

but the AS does not know the RS’s `cacheSecret`, so an event `token_ref=tokref-72931` **does not by itself identify the cache key**.

### 7.1. Correlation Approaches

1. **Trusted `token_ref` in introspection metadata**: The RS stores `issuer+token_ref -> key list`. The event points to the same reference.
2. **Shared keyed digest format**: AS/RS agree on a non-credential fingerprint and manage HMAC keys and versions.
3. **Family/subject epoch**: The RS attaches a verified generation to metadata and checks the latest state before allowing.
4. **Namespace-level flush**: when a token cannot be targeted, delete cache entries for the relevant issuer/resource; trades performance for correctness.
5. **TTL-only/online introspection**: do not claim targeted push if the contract provides no correlation.

### 7.2. Race: Event Arrives Before the Token Is Cached

```mermaid
sequenceDiagram
    autonumber
    participant RS as Orders RS
    participant AS as AS
    participant EV as Event Consumer
    participant C as Cache

    RS->>AS: Introspect T
    AS-->>RS: Old active=true response queued
    Note over AS: T revoked, event committed
    EV->>C: Revoke token_ref=R
    Note over C: No token_ref -> tokenFingerprint mapping yet
    RS->>C: Register mapping R to fingerprint(T)
    RS->>C: Store active=true?
```

If the consumer drops the event because no mapping exists yet, the RS might still write the positive state later. You must store a **tombstone by trusted reference**, or use a shared fingerprint/generation fence. When the response arrives, **mapping registration and positive writes must check the tombstone**.

### 7.3. HMAC Rotation and Issuer Namespace

If an RS rotates its fingerprint key from v2 to v3, events mapped under v3 might miss v2 cache entries. Include the key ID in the namespace, dual-read during migration, or flush all old positive entries. Never reuse the AS client secret or token signing keys as the cache fingerprint HMAC secret.

### 7.4. Do Not Key Only by Subject or `client_id`

```text
cache["user-42"] = active:true, SCOPE_orders.read
```

is wrong if a user has multiple tokens with different audiences/scopes/expirations. The cache key should reflect **token instance + trusted issuer + resource/caller context**, while the event mapping can cross-reference multiple entries for the same token.

## 8. What Synchronization Models Exist?

| Model | Freshness | Advantages | Limitations |
| --- | --- | --- | --- |
| **Introspect every request** | Depends on AS state readable at request time | No stale positive cache at RS | AS latency/capacity/outage, AS replica lag |
| **TTL-only cache** | At most remaining TTL | Easy to build, few dependencies | No push; hard to meet low revoke SLO |
| **Push cache eviction** | Depends on event lag | Shrinks stale window | Late writes can resurrect active |
| **Push deny overlay + eviction** | Depends on trusted event lag/consistency | Deny-wins; can block old responses | Marker lifetime, atomicity, mapping |
| **Shared deny service** | Per store consistency | Single gate for multiple RSs | Dependency/latency, partitions |
| **Per-grant/session security epoch** | Per epoch freshness | Can revoke multiple tokens at once | Complex AS metadata/version contract |
| **Gateway-only authentication** | Depends on gateway enforcement | Reduces duplicate HTTP introspection | Backend bypass/forwarded identity trust |
| **Hybrid push+TTL+online fallback** | Configurable per security SLO | Balances load/correctness | More moving parts to test/operate |

### 8.1. TTL-Only: State the Bounds Accurately

If Orders caches for 5s, Billing for 30s, and Inventory for 60s:

```text
T revoked just after cache population.
Potential stale window:
  Orders    -> nearly 5s
  Billing   -> nearly 30s
  Inventory -> nearly 60s
```

These numbers are **approximations**, excluding AS replica consistency, clock drift, multi-layer TTLs, long-running requests, and sliding-cache bugs. The overall revocation SLO **must at least account for the slowest path**.

### 8.2. Push Events Do Not Replace TTL

A consumer can be offline when the AS publishes. TTL acts as a safety cap on positive results when events are missing, though it does not guarantee near-real-time revocation visibility. When event lag exceeds policy thresholds, the RS may need to **bypass the cache, re-introspect, or fail closed**.

### 8.3. Shared Deny Service and CAP-Style Trade-Offs

During a partition between an RS in region B and the deny state:

- If **ALLOW from L1** to preserve availability, the RS may accept a revoked token.
- If **DENY/503** when state cannot be queried, availability drops while safety is preserved.
- If **re-introspecting the authoritative AS** on a trusted alternative path, authorization can be maintained if the AS is reachable, but AS consistency must still be considered.

You cannot rely on **eventual replication** and unconditionally promise global immediate denial.

### 8.4. Gateway-Only Authorization Can Be Bypassed

A gateway can introspect and build a trusted identity context, yet backend RSs must not trust `X-User-Id`/`X-Scopes` from the Internet. There must be an authenticated gateway→RS channel, header stripping/signing, and route/network enforcement. Even when the gateway is a policy enforcement point, backends still need appropriate defense-in-depth, especially for internal east-west calls.

## 9. Event Fan-Out to Multiple RSs: Broadcast Differs from Load Balancing

In Kafka, a **consumer group** distributes a record to **one consumer member** in the group per partition. If RS-A, RS-B, and RS-C each hold a local L1 cache but join the same consumer group, **not every pod receives every revoke event**.

### 9.1. Two Valid Patterns

**Pattern A — each instance/pod with private state must receive a broadcast:**

```text
revocation events
    |     |      |
  RS-A  RS-B   RS-C
  L1-A  L1-B   L1-C
```

Requires a subscription/broadcast mechanism ensuring every instance permitted to use L1 receives events, or at least always consults shared deny before ALLOW.

**Pattern B — shared authoritative deny lookup:**

```text
revocation events
         |
  Dedicated consumer group
         |
  Shared deny store
       / | \
      RS-A RS-B RS-C (all consult deny)
```

A single consumer durably applying events to a shared store can suffice **if every RS reads deny state with appropriate consistency** and does not bypass it via stale L1.

### 9.2. Per-Service Consumer Group

You can configure:

```text
orders-invalidation-consumers
billing-invalidation-consumers
inventory-invalidation-consumers
gateway-invalidation-consumers
```

Each group processes event records needed by that service, while inside the group **local-cache semantics must be checked**. Do not accidentally deliver each event to only one service when all three services must invalidate token instance T.

### 9.3. Offsets and Checkpoints

The consumer should:

1. Verify event identity/schema/issuer/version.
2. Resolve all affected cache keys/token references.
3. **Durably apply deny marker + evict**.
4. Persist the appropriate checkpoint/offset.
5. Ack the record.

If you **ack before applying and crash**, the event can be lost from processing; if you **apply and crash before acking**, the event will replay — the consumer must be **idempotent**.

### 9.4. Broker Retention Gaps

An RS offline longer than event retention cannot replay the entire revocation history. On reconnect:

- Detect the checkpoint gap.
- Mark the affected positive cache namespace **UNTRUSTED**.
- Flush/bypass and re-introspect from the AS or synchronize a trusted snapshot/epoch.
- Resume cache usage only once state is reconciled.
- Never equate “broker connected” with “revocation synchronized.”

## 10. Atomic Deny-Wins: Avoiding Token Resurrection

### 10.1. Common Race

```mermaid
sequenceDiagram
    autonumber
    participant R as Billing RS
    participant A as AS
    participant C as Shared Cache
    participant E as Revocation Consumer

    R->>A: Introspect T
    A->>A: Read active=true
    Note over A: Revoke T committed
    E->>C: DEL cached active T
    A-->>R: Old active=true response arrives
    R->>C: SET active T (again)
    Note over C: Revoked T appears active in cache
```

**Evict-only is insufficient** when in-flight introspections exist.

### 10.2. Deny Overlay

Use two namespaces:

```text
positive:{issuer+resource}:{fingerprint}
deny:{issuer}:{token_ref_or_trusted_fingerprint}
```

Read policy:

```text
if authoritative deny matches token instance:
    DENY
else if positive entry is fresh and matches context:
    use verified metadata
else:
    introspect AS
```

Write policy:

```text
if authoritative deny exists:
    REJECT positive write and authenticated return
else:
    STORE verified active metadata with bounded TTL
```

**Note:** A deny keyed by token reference at issuer scope can protect every RS; positive entries remain resource-scoped. However, mapping `raw token -> token_ref` requires a trusted source or a digest reference provided by the AS.

### 10.3. Check-Then-Set Is Not Atomic

Wrong:

```text
if redis.GET(denyKey) == null:
    redis.SET(activeKey, activeResult)
```

A revoke event can write the deny between GET and SET. Use a transaction/CAS/Lua script on the same Redis primary/hash slot, or an equivalent fencing protocol.

### 10.4. Redis Lua Sample: Positive Write

```lua
-- KEYS[1] = active key
-- KEYS[2] = deny marker key
-- ARGV[1] = verified, minimal JSON metadata
-- ARGV[2] = positive TTL seconds, validated > 0

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return 0
end

if redis.call("EXISTS", KEYS[2]) == 1 then
    return 0
end

redis.call("SET", KEYS[1], ARGV[1], "EX", ttl)
return 1
```

**Atomic example on the same Redis primary**; it does not prove cross-region/global consistency. Redis Cluster requires script keys in the same hash slot. Never use keys containing raw bearer tokens or store JSON with unnecessary PII.

### 10.5. Redis Lua Sample: Deny and Evict

```lua
-- KEYS[1] = active key
-- KEYS[2] = deny key
-- ARGV[1] = trusted state version
-- ARGV[2] = safe deny marker TTL > 0

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply("invalid ttl")
end

redis.call("SET", KEYS[2], ARGV[1], "EX", ttl)
redis.call("DEL", KEYS[1])
return 1
```

**This is a teaching primitive, not a production script**: event v41 arriving after v42 must not overwrite the v42 marker and shorten its TTL; atomic version comparison/TTL non-shortening is required. A script on two keys does not automatically invalidate Orders’/Inventory’s L1s, Redis replicas, or gateways.

### 10.6. Marker TTL Must Be Long Enough

A deny marker disappearing while the AS could still treat the token as active creates a risk of the token being accepted again. Marker lifetime must consider:

- Token `exp` or maximum possible token lifetime.
- AS replica propagation/consistency.
- Maximum in-flight introspection request duration.
- Cache TTLs across all RSs.
- Token reference reuse semantics.
- Grant/session epoch validity if revoking by group.
- Failover/persistence of the deny store.

Do not blindly set deny TTL = positive cache TTL. **A deny may need to outlive every positive entry.**

### 10.7. Old Events Must Not Shorten Newer Markers

```text
v42 arrives, marker TTL = 24h
v41 arrives late, marker TTL = 5m

Wrong:
  overwrite deny with v41, EX 300

Right:
  ignore older version, keep newer marker and lifetime
```

Enforce ordering via compare-and-set/versioning, not by comparing timestamps from other machines under clock skew.

## 11. When Shared Redis Is Not the Single Source of Truth

If each RS has an L1 memory cache:

```text
Orders L1: T=active
Billing L1: T=active
Inventory L1: T=active
Redis deny: T=revoked
```

Redis is accurate, yet an RS can still be wrong if it returns a cached principal before consulting deny. You need:

- Check shared deny on every request (if consistency/SLO requires).
- Or broadcast trusted local deny state and tightly bound L1 TTL.
- Or omit L1 positive caching on high-risk routes.
- Or route/gateway fencing with evidence backends cannot be bypassed.
- Multi-pod and failover tests.

**Do not claim the system is linearizable just because a Redis Lua script is atomic on one primary.** Network partitions, replication lag, reconnects, and L1 create distinct consistency boundaries.

## 12. Expiration and TTL per RS

### 12.1. Calculating TTL

Suppose the AS returns `exp`:

\[
TTL_{rs} = \max(0,\ \min(TTL_{rs,\max}, exp-now-skew)).
\]

```text
AS exp remaining:    38 s
Orders max TTL:       5 s   => positive TTL <= 5 s
Billing max TTL:     10 s   => positive TTL <= 10 s
Inventory max TTL:   20 s   => positive TTL <= 20 s
```

Different TTLs create **different stale windows**. When publishing a revoke-to-deny SLO, account for the slowest path and event lag.

### 12.2. `exp` Is Optional per RFC 7662

If the AS does not return `exp`, do not treat the token as infinite. You can skip positive caching, or use a short finite TTL defined in the AS–RS contract. Never let one RS cache for 1 hour and another for 5 seconds without a shared security requirement.

### 12.3. Do Not Use Sliding TTL for `active:true`

Wrong:

```text
on every cache hit:
    extend freshness by 10 seconds
```

A revoked token used continuously might never expire from the cache. Freshness should be anchored to the **successful introspection time**, not the most recent access.

### 12.4. Deny Differs from Negative Cache

`active:false` from introspection can be negative-cached with a short TTL, whereas a **trusted revoke marker** needs sufficient lifetime to prevent token resurrection. Do not place both states under the same indiscriminate cache eviction policy.

### 12.5. Do Not Cache AS Errors as Inactive Tokens

If the AS returns HTTP 401 due to a wrong RS secret, or HTTP 503 due to an AS outage, that **is not a revoked token**. Do not negative-cache “all tokens invalid” and do not fail open with a default `active:true`. Return dependency failure per tested API policy, or use fresh cache if the channel is trusted and the contract allows.

## 13. Revocation Events Can Be Lost or Reordered

### 13.1. At-Least-Once Delivery

Kafka/queues can redeliver events after a consumer restart. Processing should:

- Deduplicate by event ID/version.
- Perform an idempotent deny transition.
- Never re-grant access on duplicates.
- Never shorten marker TTL.
- Ack/checkpoint only after durable apply.

### 13.2. Per-Token Ordering

Events for a token/family should have key partitioning and ordered versions. Even with partition ordering, AS publisher retries/multi-region replication can alter observed order. Consumers must check versions, not just arrival order.

### 13.3. Producer Spoofing

If any HTTP client can publish `ACCESS_TOKEN_REVOKED`, an attacker can cause mass user denial (DoS). Event sources must be authenticated/authorized via broker ACLs, mTLS/service identity, or an appropriate signed event profile. **Never accept a “restore active” event to override deny.**

### 13.4. Gap Detection

If an RS reconnects having missed 500 events due to retention expiry:

```text
local offset: 10000
earliest broker offset: 10500

=> 500 events may be missing
=> do not trust positive cache namespace
```

You must flush/bypass or apply an authoritative snapshot/epoch before re-enabling fast-path caching. Never treat a healthy TCP connection as proof of “synchronized.”

### 13.5. Event-Based Invalidation May Be an Internal Standard

**RFC 7009 does not mandate Kafka/Redis invalidation events.** If the AS cannot publish events, RSs must use online introspection/short TTLs under the stated SLO, or the AS team must add an audited extension contract. Do not write a Kafka client into a service assuming a vendor AS will emit events with the same schema.

## 14. AS State Synchronization Can Also Lag

A subtle bug: an AS has multiple introspection replicas. After a revocation commits on the primary, another replica still returns `active:true` due to replication lag.

```mermaid
sequenceDiagram
    autonumber
    participant OP as Operator
    participant AP as AS Primary
    participant AR as AS Read Replica
    participant RS as Resource Server

    OP->>AP: Revoke token T
    AP->>AP: Commit T inactive
    AP-->>RS: Trusted revoke event (if available)
    RS->>AR: Introspect T after invalidate
    AR-->>RS: Stale active=true
    Note over RS: Deny overlay must prevent resurrection
```

### 14.1. AS Sync Cannot Be Just an RS Cache Problem

Requirements:

- AS introspection consistency contract after revocation.
- Authoritative markers take precedence in the RS over stale AS responses.
- AS replication lag metrics.
- Read-your-writes or strong-read option when needed.
- Never fail over to an AS replica that “returns active” just because the primary reported inactive.

**A “fresh HTTP call” is not always “fresh authoritative state”** if the AS reads from eventually consistent replicas.

### 14.2. Multi-AS / Multi-Issuer

An RS may trust multiple issuers (e.g., per tenant). Never mix token states from AS-A and AS-B:

```text
AS-A: token_ref=123, issuer=A, state=REVOKED
AS-B: token_ref=123, issuer=B, state=ACTIVE
```

Revocation keys must include a **trusted issuer namespace**. An event from A must not automatically revoke a token from B. Never pick the introspection URI from a client-supplied `X-Issuer-Url`/token prefix; that can cause SSRF/token leakage.

## 15. Synchronizing All Access Paths: Gateway, Sidecars, and East-West

A gateway can validate a Bearer token and forward identity. However:

- The gateway cache can be stale.
- An internal service might call Billing directly, bypassing the gateway.
- A sidecar might maintain its own auth cache.
- A GraphQL aggregator might hold session context.
- A BFF might store the access token in a server-side session.
- An in-flight request with an `Authentication` may continue running.

### 15.1. Enforcement Points Inventory

```text
Public client -> API Gateway
                  -> Orders
                  -> Billing
                  -> Inventory

Internal worker -> Billing directly
Orders service -> Inventory with exchanged token
BFF -> Orders with opaque AT
```

**Revocation synchronization must cover every path that actually accepts access tokens**, not only public ingress.

### 15.2. Trusting Forwarded Headers

If the gateway sends `X-Authenticated-Subject`/`X-Token-Scopes`, the backend may trust this information only when:

- The gateway has an authenticated identity and a protected transport path.
- Client-supplied headers are stripped.
- The backend accepts them only from trusted gateway/network principals.
- Header/session context has a freshness/revocation contract.
- There is no direct bypass path, or the backend verifies the token itself.
- Spoofing and cache invalidation are tested.

Never let a client send `X-User-Id: admin` and skip introspection at Billing.

### 15.3. Domain Authorization Must Still Be Checked

`orders.read` only grants permission to invoke the read API operation; the domain must still check order/tenant ownership. Revocation synchronization does not replace ACL/role/tenant-membership updates, which have their own state owners and cache invalidation.

## 16. A Unified State Proposal

For **one token instance T** within **one issuer**:

```text
UNKNOWN       chưa có dữ liệu xác minh đủ mới
CACHED_ACTIVE có verified positive metadata còn TTL
DENIED        trusted revocation marker/epoch applies

UNKNOWN -> CACHED_ACTIVE  on active=true trusted introspection
UNKNOWN -> DENIED         on trusted revoke state
CACHED_ACTIVE -> UNKNOWN  on TTL expiry
CACHED_ACTIVE -> DENIED   on trusted revoke state
DENIED -> DENIED          on old active response, duplicate event
```

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> CACHED_ACTIVE: verified introspection active true
    UNKNOWN --> DENIED: authoritative revoke
    CACHED_ACTIVE --> UNKNOWN: positive TTL expired
    CACHED_ACTIVE --> DENIED: authoritative revoke
    DENIED --> DENIED: duplicate revoke or stale active response
```

### 16.1. Deny-Wins Invariant

\[
\text{AuthoritativeDenial}(T)
\Rightarrow
\neg \text{AllowByAnyPreviouslyCachedState}(T).
\]

This is a **target invariant** within the chosen consistency boundary, not an automatic global ordering of distributed systems. If region B has not yet seen the denial, policy is needed for propagation lag/partitions.

### 16.2. Terminal Revoke and Token Reuse

Do not reuse opaque token strings or token references for new token instances. If an AS does so, old deny markers can block new tokens or states can collide; token generation/versioning in the identity is required. Ideally **token IDs are unique and never reused**.

### 16.3. Separate Clocks

Use `committed_at` for audit/SLO with synchronized clocks; use monotonic elapsed time for local TTLs. Never compare timestamps from different machines as security ordering decisions when an authoritative version exists.

---

## 17. Spring Security Resource Server: Who Is Responsible?

A Spring Resource Server can use auto-configured introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

The example above is for **Orders RS**. Billing and Inventory should use **their own resource identities/credentials**, with distinct AS policies and expected audiences. Do not copy an admin credential capable of introspecting all tokens to every microservice just for configuration convenience.

Components to distinguish:

- `BearerTokenResolver` extracts the token from the request.
- `BearerTokenAuthenticationFilter` (Servlet) or reactive Bearer authentication flow triggers authentication.
- `OpaqueTokenIntrospector` / `ReactiveOpaqueTokenIntrospector` verifies the token, directly or via delegate+cache.
- `OAuth2AuthenticatedPrincipal` and `Authentication.getAuthorities()` hold mapped metadata/authorities.
- URL/method authorization checks `SCOPE_*` per route.
- Domain services check whether the principal has permissions on the object/tenant.
- Revocation consumer/deny store is a **control-plane dependency**, not a replacement for the introspection delegate.

### 17.1. Multi-Service Configuration

Each RS has an expected audience:

```yaml
# Orders service: custom properties (ứng dụng phải tự bind/validate)
app:
  security:
    expected-issuer: auth-primary
    expected-audience: https://api.orders.example
    revocation:
      positive-max-ttl: 10s
      max-event-lag: 3s
      fail-closed-on-event-gap: true
```

```yaml
# Billing service: một deployment khác
app:
  security:
    expected-issuer: auth-primary
    expected-audience: https://api.billing.example
    revocation:
      positive-max-ttl: 3s
      max-event-lag: 1s
      fail-closed-on-event-gap: true
```

This is an **illustrative internal schema**, not self-activating Spring Boot properties. The TTL/lag values are merely assumed to illustrate Billing having stricter security requirements; they are not standard numbers. Production needs `@ConfigurationProperties`, validation, metrics, an AS contract, a rollback strategy, and integration tests.

### 17.2. Spring Security Filter Chain

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurity {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            OpaqueTokenIntrospector revocationAwareIntrospector
    ) throws Exception {

        return http
            // Minh họa API Bearer stateless.
            // Browser-cookie/session apps cần CSRF assessment riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(revocationAwareIntrospector)
                )
            )
            .build();
    }
}
```

**`SCOPE_orders.read` is an authorization gate after token validation**. Spring can map OAuth scope `orders.read` to this authority. However, **`hasAuthority` does not automatically guarantee the audience was checked**, especially if a custom introspector only checks `active`.

### 17.3. Role of the Custom Introspector

A revocation-aware wrapper must:

1. Determine the trusted issuer/resource context for the request.
2. Construct a key distinguishing the exact token instance.
3. Check trusted deny state before positive cache.
4. Use positive cache only if TTL remains, context matches, and it is not denied.
5. On miss, call the AS per RFC 7662 with valid caller credentials.
6. Validate boolean `active`, expected audience, expiry, and metadata contract.
7. Write positive only if **no concurrent revoke occurred** (atomic conditional write).
8. Never return a principal from a late active response if an authoritative deny has arrived.
9. Never fabricate a principal on AS/cache failure.
10. Keep sender proof and domain authorization at their appropriate checking layers.

If an RS calls the AS directly on every request, it may not need a positive cache, yet an **event deny overlay** remains useful when AS introspection replicas lag or to meet post-revoke SLOs.

## 18. Java: Revocation-Aware Introspection Pattern

### 18.1. Cache Abstraction

```java
package example.shared.security;

import java.time.Duration;
import java.util.Optional;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public record TokenCacheKey(
    String trustedIssuer,
    String resourceId,
    String callerId,
    String hmacTokenFingerprint
) {}

public interface RevocationAwareCache {

    /**
     * Return a fresh verified positive entry only when
     * authoritative deny does not apply.
     */
    Optional<OAuth2AuthenticatedPrincipal> findAllowed(
        TokenCacheKey key
    );

    /**
     * Return true if a trusted deny marker/token-family epoch
     * applies to the token. Fail closed when read cannot be
     * trusted under the chosen security consistency model.
     */
    boolean isDenied(
        TokenCacheKey key,
        Optional<String> verifiedTokenRef
    );

    /**
     * Atomically register token reference and store positive
     * metadata only if no token-ref/fingerprint/family deny
     * applies. Return false if the write is fenced by revoke.
     */
    boolean putIfAllowed(
        TokenCacheKey key,
        String verifiedTokenRef,
        OAuth2AuthenticatedPrincipal principal,
        Duration ttl
    );
}
```

This is an **application-defined contract**. `findAllowed` must not merely read stale L1 memory when a newer shared deny marker exists. `putIfAllowed` must be **atomic** with respect to the trusted consumer processing revocations within the corresponding consistency boundary.

### 18.2. Spring Servlet Wrapper

```java
package example.shared.security;

import java.time.Duration;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class CoordinatedRevocationIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final RevocationAwareCache cache;
    private final TrustedTokenKeyFactory keyFactory;
    private final ResourceMetadataValidator metadataValidator;
    private final PositiveTtlCalculator ttlCalculator;

    public CoordinatedRevocationIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            RevocationAwareCache cache,
            TrustedTokenKeyFactory keyFactory,
            ResourceMetadataValidator metadataValidator,
            PositiveTtlCalculator ttlCalculator
    ) {
        this.trustedDelegate = trustedDelegate;
        this.cache = cache;
        this.keyFactory = keyFactory;
        this.metadataValidator = metadataValidator;
        this.ttlCalculator = ttlCalculator;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        TokenCacheKey key = keyFactory.createKey(token);

        // findAllowed must enforce fresh TTL and the deny state.
        Optional<OAuth2AuthenticatedPrincipal> hit =
                cache.findAllowed(key);
        if (hit.isPresent()) {
            return hit.get();
        }

        if (cache.isDenied(key, Optional.empty())) {
            throw invalidToken();
        }

        // Trusted delegate performs the RFC 7662 call and active check.
        OAuth2AuthenticatedPrincipal verified =
                trustedDelegate.introspect(token);

        // Require aud/exp/profile/issuer as this RS defines them.
        metadataValidator.validate(verified);

        // Token reference comes from TRUSTED metadata, not raw token.
        String tokenRef = metadataValidator.tokenReference(verified);
        Duration ttl = ttlCalculator.positiveTtl(verified);

        if (ttl.isPositive()) {
            boolean inserted = cache.putIfAllowed(
                key, tokenRef, verified, ttl
            );
            if (!inserted) {
                throw invalidToken();
            }
        }

        // Defense in depth; not a substitute for commit-time fences.
        if (cache.isDenied(key, Optional.of(tokenRef))) {
            throw invalidToken();
        }

        return verified;
    }

    private static BadOpaqueTokenException invalidToken() {
        return new BadOpaqueTokenException(
            "Access token is not valid for this resource"
        );
    }
}
```

**Required notes for the example:**

- `TrustedTokenKeyFactory`, `ResourceMetadataValidator`, and `PositiveTtlCalculator` are **hypothetical application interfaces/classes** not defined in the snippet; this code teaches an **integration contract**, not a standalone copy-and-run source file.
- `metadataValidator.tokenReference` requires the AS to **provide a trusted token reference** in introspection metadata under an extension contract. **RFC 7662 does not mandate a token ID field named `token_ref`.** If the AS does not provide one, choose another correlation design rather than substituting `sub`/raw token prefix.
- `cache.findAllowed` and `cache.putIfAllowed` must coordinate with **shared deny/tombstones** when an event arrives before the mapping.
- `putIfAllowed` cannot be a bare `SET key`; it needs atomic deny-wins/fencing, duplicate/reorder handling, and TTL.
- `ttl.isPositive()` requires Java runtime support (Java 17+ here).
- When `ttl=0`, the code skips positive caching; the final deny check still runs, yet **does not eliminate races at business commit**.
- If the cache store/AS cannot verify state, never return an expired cached principal or fabricated `active:true`.
- Principals must be treated as immutable/defensively copied when cached across requests.
- Domain-level ACLs, DPoP/mTLS proof, and method security are separate steps.

### 18.3. Do Not Check and Write as Two Independent Operations

Wrong:

```java
// PHẢN VÍ DỤ:
if (!redis.hasKey(denyKey)) {
    redis.opsForValue().set(positiveKey, verified);
}
```

This is a check-then-act race. You need Redis Lua/CAS/transactions or storage with atomic state transitions, and if local caches exist, invalidation/fencing there as well.

### 18.4. Do Not Create Circular Beans

Wrong:

```java
// PHẢN VÍ DỤ:
@Bean
OpaqueTokenIntrospector introspector(
        OpaqueTokenIntrospector introspector) {
    return new CoordinatedRevocationIntrospector(
        introspector, cache, keyFactory, validator, ttlCalculator
    );
}
```

Create a separate **trusted delegate** (via configuration/factory per Spring Security version in use) and then construct the wrapper with an explicit qualifier. Configure the corresponding filter chain; do not accidentally let a route pass through a chain without the revocation-aware introspector.

### 18.5. Security Status Mapping

Outcomes:

| Outcome | Authentication/authorization behavior |
| --- | --- |
| AS `active:false` | Invalid token, typically 401 `invalid_token` |
| Active token, missing scope | Typically 403 `insufficient_scope` |
| Active token, wrong audience | Reject token per resource policy |
| Trusted deny marker | Reject token despite cached active |
| AS HTTP 401 due to wrong caller credential | Do not issue principal; fix AS credential |
| AS 503/timeouts, insufficient fresh cache | Fail closed; may return 503 per custom handler |
| Event channel lag exceeds threshold | Bypass cache/revalidate or fail closed |
| Invalid domain owner/tenant | 403/404 per object authorization policy |

Do not assume a custom exception in an introspector **automatically** turns into HTTP 503. You need exception mapping/filter chain tests for the Spring version in use. **Never include raw tokens, Basic caller secrets, or full PII metadata** in HTTP errors or logs.

## 19. WebFlux: Asynchronous Coordination Does Not Mean Eventual Auth

Reactive WebFlux uses:

```java
org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector
```

and `SecurityWebFilterChain`.

### 19.1. Illustrative Reactive Flow

```text
Mono.defer(() -> cache.findFreshAndDeniedAware(key))
    .switchIfEmpty(
        trustedReactiveDelegate.introspect(rawToken)
            .flatMap(principal -> validate(principal)
                .then(cache.atomicPutIfNoDeny(key, principal))
                .flatMap(success -> success
                    ? Mono.just(principal)
                    : Mono.error(INVALID_TOKEN)))
    )
    .flatMap(principal -> authoritativeDenyGateCheck(key)
        .thenReturn(principal))
```

This is **pseudocode only**. Note that `switchIfEmpty` can lazily evaluate the publisher, yet care is needed with method side effects at assembly time; use `Mono.defer` where lazy evaluation is needed. Furthermore, **reactive composition does not by itself guarantee atomicity** across Redis, AS, and broker.

### 19.2. Do Not `block()` on the Event Loop

```java
// PHẢN VÍ DỤ:
OAuth2AuthenticatedPrincipal p =
    reactiveDelegate.introspect(token).block();
```

If executed on a Netty event loop, blocking degrades throughput and threatens event/timeout processing. Use reactive Redis/WebClient and bounded concurrency.

### 19.3. Do Not Cache Error `Mono`s Indefinitely

A `Mono.cache()` can cache terminal errors/successes per operator semantics. Never store AS `503` as permanent invalidation or `active:true` past `exp`. Maintain separate policies for positive, negative, transient errors, and trusted deny events.

### 19.4. HTTP Request Cancellation Differs from Consumer Durable Delivery

If a client disconnects mid-introspection, the request may be canceled. However, a revocation consumer processing an event **must not be canceled just because an HTTP client disconnected**; the event bus consumer has its own lifecycle/checkpointing.

## 20. Coordination When Revoking by Grant/Family

An AS may issue tokens:

```text
Grant G-7
  |-- RT-1
  |-- AT-orders-1 (aud=Orders)
  |-- AT-billing-1 (aud=Billing)
  |-- AT-inventory-1 (aud=Inventory)
  |-- AT-orders-2 (issued after refresh)
```

If the business wants to revoke **grant G-7**, there are two architectural approaches:

### 20.1. Token-Instance Fan-Out

The AS knows the token instances and emits events:

```text
ACCESS_TOKEN_REVOKED AT-orders-1
ACCESS_TOKEN_REVOKED AT-billing-1
ACCESS_TOKEN_REVOKED AT-inventory-1
ACCESS_TOKEN_REVOKED AT-orders-2
```

Advantage: RSs invalidate each token precisely. Difficulty: the AS must maintain a complete inventory and avoid **refresh/exchange races** minting a new token after snapshot but before commit.

### 20.2. Grant Generation Fence

Token metadata carries trusted `grant_ref`/`grant_generation`:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "grant_ref": "G-7",
  "grant_generation": 4
}
```

AS commits a new authoritative generation:

```text
G-7 generation = 5
All tokens with generation <= 4 are no longer accepted.
```

The RS must learn generation 5 from a **trusted source**, never from a caller header, and apply the proper comparability scope. This is an **extension design**, **not standard mandatory RFC 7662 claims**. Event/generation caches also need freshness/partition policies.

### 20.3. Do Not Assume Cascade from Token Exchange

A token exchange producing a new AT for Inventory may have AS-managed linkage. Never assume revoking `T_orders` automatically means `T_inventory` is revoked. If cascading is required, the AS must define an explicit policy and event/epoch contract for the delegation chain. Test requests that acquired a new AT right before revocation.

### 20.4. RT Revoked While AT Remains Active

```text
revoke(refresh_token)
   !implies every existing access_token is inactive
```

AS behavior depends on implementation. Test AS introspection for **each issued AT** and family-revocation conditions per the product contract.

## 21. Multi-Region, Network Partitions, and Failover

### 21.1. Two Regions Observing Different States

```mermaid
flowchart TB
    AS["AS authoritative state<br/>T=REVOKED"]
    AS --> BUS["Revoke event stream"]
    BUS --> R1["Region A<br/>event received<br/>T=DENIED"]
    BUS -. "partition / lag" .-> R2["Region B<br/>event delayed<br/>T=CACHED_ACTIVE"]
    R1 --> API1["Orders A / Billing A"]
    R2 --> API2["Orders B / Billing B"]
```

If Region B continues serving cached actives when the event channel is untrusted, the revoke-to-deny SLO can be violated.

### 21.2. Graceful Degradation by Risk Level

A concrete policy might specify:

- **Low-risk read:** very short TTL and AS revalidation when consumer lag exceeds threshold.
- **Sensitive financial write:** shared authoritative deny check/commit fence or fail closed if unable to verify.
- **Public endpoint:** requires no token; unaffected by auth cache outages.
- **Internal service-to-service:** client credentials tokens with proper `aud`/scope and dedicated revocation policy.
- **Emergency incident:** coarse namespace invalidation/disabling affected tokens or API operations per runbook.

Avoid hardcoding an unreviewed “allow read on outage” fallback: read data can still be PII/financially sensitive.

### 21.3. Redis Replication Does Not Guarantee Immediacy

An atomic Redis Lua script on the primary does not mean every replica in another region sees the deny marker immediately. If an RS reads from a stale replica or L1, it may accept a revoked token. Choose read consistency/replication architecture per SLO, test failovers, and never rely on asynchronous replicas for decisions requiring strong consistency.

### 21.4. Failover to a New Region

When traffic shifts from Region A to B after an outage, Region B may hold stale L1 actives or consumer offset lag. Before opening the auth cache fast path, check:

1. Has the consumer cursor caught up with no gaps?
2. Has deny state been durably replicated/replayed?
3. Are fingerprint key versions compatible?
4. Do positive cache entries created from old AS state need flushing?
5. Is Region B’s AS introspection endpoint reading from a stale replica?
6. Does cross-region request routing create an alternate authorization bypass?

### 21.5. Zero Stale Access Has a Cost

If the requirement is **no ALLOW after an AS authoritative revoke commit in any region**, every authorization point needs a **synchronized/linearizable barrier** or equivalent protocol. During partitions, you may have to deny/503 instead of continuing offline. Async events + TTL **cannot create this guarantee on their own**.

## 22. Sender-Constrained Tokens Still Require Checking at Each RS

**DPoP (RFC 9449)** and **mTLS certificate-bound tokens (RFC 8705)** can reduce bearer token replay risk upon leakage, but **do not replace revocation**.

### 22.1. DPoP

The AS may return:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

Orders, Billing, and Inventory (when the token targets the resource) must verify the **request holder→RS** proof: signature, JWK thumbprint, `htm`, `htu`, `ath`, `iat`/`jti`, and nonce when required. **Introspection/cached `active:true` does not replace the proof.**

A revoked token must be denied even if the holder possesses the right private key. **Valid proof + revoked token = DENY.**

### 22.2. mTLS

With `cnf["x5t#S256"]`, each RS verifies the inbound client certificate authenticated by the TLS layer and compares the SHA-256 DER thumbprint. The certificate an RS uses outbound to call the AS differs from the inbound client certificate. If TLS terminates at a gateway, the verified cert context must cross an authenticated trust boundary; never trust self-asserted Internet headers.

### 22.3. Do Not Downgrade Due to Consumer Failure

Never say “the event bus is down so accept sender-constrained tokens as Bearer as long as the scope matches.” That weakens security. When proof/cert is missing or token status lacks required freshness, deny.

## 23. AS Outage, Broker Outage, Redis Outage: Decision Policy

| State | Risk | Safe decision |
| --- | --- | --- |
| AS healthy, broker healthy, cached active fresh | Normal | Reuse cache with valid `aud`/scope/deny |
| AS healthy, broker lag exceeds SLO | Cached active may miss revocation | Bypass cache/re-introspect AS or fail closed |
| AS outage, broker healthy, cached active fresh | Cannot revalidate online | Use cache only if policy-approved and deny channel is trusted |
| AS outage, broker healthy, cache expired | No fresh active evidence | Fail closed/dependency error |
| AS healthy, Redis deny store outage | Unknown revocations | Re-introspect authoritative AS/stronger gate or fail closed |
| AS outage + Redis deny store outage | No trusted auth decision | Fail closed |
| Broker outage + AS outage | Uncertain event freshness | Do not ALLOW stale cache beyond policy |
| Redis primary failover loses recent deny marker | Token may reappear | Namespace untrusted; replay/flush |
| AS HTTP 401 due to wrong RS caller secret | Caller auth error | Do not mark all tokens as revoked |
| AS HTTP 200 `active:false` | Inactive token | DENY; do not retry to change verdict |
| AS HTTP 200 `active:true` but wrong `aud` | Cross-resource token misuse | DENY |
| Forged “revoke” event | False deny/DoS | Reject, monitor/security incident |

### 23.1. Fail Closed Does Not Mean Returning 401 on Every Failure

**Inactive token** is typically `401 invalid_token`; **active token missing scope** can be `403 insufficient_scope`. **AS unavailable** is a dependency failure and can return `503` via an appropriate tested handler, but **never grant `Authentication` without evidence**.

### 23.2. Bounded Retries

When RSs re-introspect due to cache invalidation, a wide revocation wave can trigger a cache stampede. Use:

- Connection pools and concurrency caps.
- Token-specific single-flight.
- Bounded retries only for transient 429/5xx/network errors.
- Exponential backoff and jitter.
- Global retry budget.
- Circuit breaker based on dependency failures (do not count `active:false`).
- Total request deadline.
- Never include raw tokens in queries/logs.

**Never retry `active:false` or AS 401 caller auth.** Do not let service mesh and WebClient retries stack multiplicatively.

## 24. Observing True Synchronization State

### 24.1. Metrics per Service/Region

| Metric | Question |
| --- | --- |
| `revocations_committed_total` | How many revocations has the AS committed? |
| `revocation_events_published_total` | Did the outbox publish completely? |
| `revocation_events_received_total` | Did each consumer group receive them? |
| `revocation_events_applied_total` | Was state **durably** applied? |
| `revocation_consumer_lag_seconds` | Consumer lag per partition? |
| `revocation_consumer_offset_gap` | Were events lost after retention/restart? |
| `introspection_cache_positive_ttl_seconds` | Are TTLs bounded by limits/token `exp`? |
| `introspection_stale_write_blocked_total` | Were late active writes blocked? |
| `introspection_deny_marker_count` | How many deny states are held? |
| `revocation_reconciliation_total` | How many flushes/bypasses occurred due to gaps? |
| `revoke_to_deny_latency_seconds` | Time to stable deny on each RS? |
| `revoke_to_deny_violations_total` | Was a revoked token allowed? |
| `introspection_dependency_failures_total` | AS 401/403/5xx/timeouts, split by category? |
| `auth_fail_closed_total` | Availability trade-off when trusted state is missing? |

**Cache hit ratio** is insufficient to measure correctness. “Orders applied the event” does not prove Billing applied it too.

### 24.2. Cross-Service Correlation

A synthetic audit record:

```json
{
  "revokeEventId": "evt-6f9a",
  "issuerAlias": "auth-primary",
  "tokenReferenceAlias": "tokref-72931",
  "asCommittedAt": "2030-01-01T10:00:00Z",
  "service": "billing",
  "region": "region-b",
  "consumerPartition": 8,
  "consumerOffset": 10240,
  "appliedAt": "2030-01-01T10:00:01Z",
  "result": "DENIED",
  "rawAccessToken": "REDACTED"
}
```

`tokenReferenceAlias` should be stored only if it is not a bearer secret and follows retention/access policy. Never use raw tokens or email/`sub` as Prometheus labels; key fingerprints can also cause high cardinality and need protection.

### 24.3. Measure “Stable Deny,” Not Just “First Deny”

Test orchestrator:

```text
1. AS issues synthetic access token(s) under test grant.
2. Verify token works in all intended RS routes/regions.
3. AS commits revoke, record commit point.
4. Probe each authorized access path repeatedly.
5. Record first deny, and detect any later ALLOW.
6. Compute max/p95/p99 commit-to-stable-deny latency.
7. Compare against documented security SLO.
```

A region that sees an early first deny and later re-ALLOWs due to a late active cache write is a **failure**, not a success.

### 24.4. AS and RS Clocks

If AS and RS clocks drift, durations computed from raw timestamps can be wrong or negative. Use synchronized clocks/centralized capture and monotonic local durations when appropriate. **Authoritative state version** is more reliable than wall-clock arrival order for deny-wins.

## 25. Runbook: One RS Still Accepts a Revoked Token

When you discover Orders denies while Billing still ALLOWs:

1. **Confirm the token instance** and actual revocation scope: AT, RT, grant, family, or BFF session.
2. **Confirm AS authoritative state** has committed the token as inactive.
3. **Confirm Billing’s introspection caller** uses the right AS/tenant/issuer and is not reading a stale AS replica.
4. **Confirm whether the token’s audience** was actually intended for Billing; if not, this is also an audience validation bug.
5. **Confirm Billing’s positive cache TTL/exp**, including L1/L2/gateway.
6. **Confirm the event producer/outbox** published after AS commit.
7. **Confirm Billing’s consumer group/partition offset** holds that event.
8. **Check event schema/version and `tokenRef → cache keys` mapping**.
9. **Check Billing’s deny marker**: does it exist, is its TTL long enough, was it overwritten by an old event?
10. **Check for races**: did an `active:true` response arriving after revocation re-populate the cache?
11. **Check Billing direct internal paths** bypassing the gateway/chain.
12. **Check multi-region**: is region B partitioned or reading a stale Redis replica?
13. **Check app-local L1** bypassing the shared deny store.
14. **Contain immediately** if risk is high: disable affected route, coarse-flush namespace, enforce online AS revalidation, or fail closed per playbook.
15. **Verify stable deny** using synthetic probes across every replica/route/region.
16. **Record root cause/evidence** with safe IDs; never store tokens/Basic secrets.

### 25.1. When the AS Revokes but Emits No Event

Outbox publishing may have failed or the AS may lack event capability. If logs cannot recover it, mark the affected cache namespace untrusted; flush/bypass, re-introspect, or fail closed. Never assume network retries automatically make up for a lost event.

### 25.2. When Events Reach Orders but Not Billing

Check consumer group subscription/topic ACLs, partition assignment, schema rejections, dead-letter queue, offset lag, and consumer liveness. **Never copy raw bearer tokens into the broker “for easier debugging.”**

### 25.3. When Redis Has a Deny Marker but Billing Still Returns 200

Causes may include L1 bypass, wrong cache key, stale replica, incorrect filter chain, caller already authenticated before revocation, or alternate cookie/session authentication. Identify the exact request path and state at authorization time.

### 25.4. When Mass Revocation Overloads the AS

A cache flush wave can cause many cache misses. Combine single-flight, concurrency caps, rate limits, bounded retries, circuit breakers, and priority processing. Never restore availability by `ALLOW expired positive cache` against the security SLO.

### 25.5. When Grant Is Revoked but Inventory Token Still Works

Verify token exchange/AT family linkage and the AS grant-revocation contract. If the AS has no cascade, revoke individual tokens or use epoch fencing. Do not merely add a `GRANT_REVOKED` event if Inventory lacks trusted metadata linking the token to the grant.

## 26. End-to-End Lab: Orders, Billing, and Inventory

Hypothetical environment:

```text
AS:        https://auth.example
Orders:    https://api.orders.example
Billing:   https://api.billing.example
Inventory: https://api.inventory.example

Introspection:
  RFC 7662, caller identity riêng theo RS

Revocation:
  RFC 7009, AS commits inactive state
  Optional trusted event bus + token_ref

Caches:
  Gateway optional auth cache
  Orders L1/L2
  Billing L2
  Inventory L1
```

### Lab 1 — Properly Accepting a Multi-Audience Token

AS creates synthetic T with `aud=[Orders,Billing]` and scopes `orders.read billing.read`. Orders accepts GET Orders and Billing accepts GET Billing under proper domain ACLs; Inventory must reject because the audience does not include Inventory.

### Lab 2 — Introspection Metadata Must Not Be Indiscriminately Shared

Orders and Billing have different RS caller credentials. Mock AS shows different metadata/entitlements per caller. Verify positive cache keys separate caller/resource and Billing never uses an Orders principal.

### Lab 3 — TTL-Only Baseline

Orders TTL 5s, Billing TTL 20s. Revoke T at the AS right after warming the cache. Observe actual stale windows, document limits, and explain why near-real-time cannot yet be guaranteed.

### Lab 4 — Trusted Fan-Out

AS emits `ACCESS_TOKEN_REVOKED` containing trusted `token_ref` and version. Both Orders and Billing consumers apply deny/evict. Test that not just a single Kafka consumer receives the event while the other service misses it.

### Lab 5 — Late Active Response Race

Mock AS holds back Billing’s `active:true` response. After the revocation event and marker are applied, release the old response. Verify the atomic conditional cache write rejects it and new requests still DENY.

### Lab 6 — Event Arrives Before Mapping

Revoke `token_ref` when Orders has never cached token T yet has an in-flight introspection request. Once the response returns, the mapping is created. Verify tombstone/epoch prevents active state resurrection.

### Lab 7 — Consumer Restart

Stop Billing’s consumer, publish multiple events, restart, and replay from the durable offset. Verify ack-after-apply, duplicate idempotency, event versioning, and zero missed events.

### Lab 8 — Broker Retention Gap

Take Billing offline past retention to create a gap in the test fixture. The cache namespace must be marked untrusted, and the RS must bypass/re-introspect or fail closed instead of keeping old active cache entries.

### Lab 9 — Region B Loses Event Channel

Simulate a network partition between Region B and the bus. After max lag, Region B must not continue using stale L1 per policy. Measure the availability trade-off.

### Lab 10 — Stale AS Read Replica

AS primary commits revocation while a read replica temporarily returns active. The event deny marker must win over the old response; if no marker exists, document the risk and adopt a stronger AS read contract.

### Lab 11 — Logout/Refresh Race

Issue AT1, RT, and AT2 minted close to logout. Test AS revoke-family semantics; if AT2 stays active, prove “logout all” is unmet and requires family epochs/token inventory.

### Lab 12 — Token Exchange

Orders exchanges a token to call Inventory. Revoke the original token; check whether the exchanged token remains active per AS policy without assuming cascade.

### Lab 13 — Sender Proof

A DPoP-bound token still has an active cache entry but lacks a DPoP proof; all relevant RSs must reject. A revoked token + valid DPoP proof must still be denied.

### Lab 14 — High-Risk Commit Boundary

Let Billing pass Authentication and then revoke at the AS before writing the transaction. If requirements demand no commits after revocation, integrate a commit-time fence into the transaction per domain design; document consistency limits.

### Lab 15 — SLO Report

The orchestrator measures stable deny across Gateway, Orders, Billing, and Inventory in every region, including zero re-ALLOW after deny, event lag, cursor state, L1/L2, and AS errors.

## 27. Revocation Synchronization Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 01 | Revoke exact AT T instance | AS commits inactive state |
| 02 | RFC 7009 HTTP 200 | Do not assume all RSs have purged |
| 03 | RFC 7662 200 + `active:false` | Do not create authenticated principal |
| 04 | RFC 7662 200 + `active:true` but wrong audience | RS denies |
| 05 | RFC 7662 `active:"true"` | Schema rejects |
| 06 | Orders token with `orders.read` | Orders gate passes if `aud`/domain valid |
| 07 | Billing token with only `orders.read` | Billing denies |
| 08 | Multi-audience Orders/Billing token | Each enforces its own scope policy |
| 09 | Inventory-audience token presented at Billing | Exact audience denies |
| 10 | Revoke multi-audience token | Every RS caching T invalidates |
| 11 | Two tokens same `sub`, different audiences | Cache entries do not mix |
| 12 | Revoke Orders AT unrelated to Billing AT | Do not assume Billing token revoked |
| 13 | Grant-wide revocation per AS contract | Exact member tokens denied |
| 14 | Revoke RT while AT remains active per AS | Do not implicitly treat AT as revoked |
| 15 | Refresh mints AT2 concurrently with logout | Family fence/AS policy handles |
| 16 | Token exchange mints `T_inventory` | Cascade only if AS contract defines it |
| 17 | Stale active API gateway cache | Gateway also invalidates |
| 18 | Stale active Orders L1 | L1 does not bypass deny |
| 19 | Stale active Billing Redis L2 | Deny beats positive |
| 20 | Inventory L1 has no events | Detect lag/TTL/fail closed |
| 21 | Same Kafka consumer group delivers event to only one pod | Broadcast/shared deny architecture |
| 22 | Per-service consumer group receives event | Proper fan-out |
| 23 | Per-service consumer group with per-pod L1 | Per-pod notification/deny read |
| 24 | Consumer acks before apply then crashes | Replay/commit test detects |
| 25 | Consumer crashes after apply before ack | Idempotent duplicate handling |
| 26 | Event v42 arrives before v41 | v42 deny wins |
| 27 | Event v41 shortens marker TTL | Disallowed |
| 28 | Duplicate event v42 | Terminal deny unchanged |
| 29 | Old “ACTIVE” event arrives after revocation | Does not clear deny |
| 30 | Spoofed event publisher | Producer auth/ACL rejects |
| 31 | Event from issuer A applied to issuer B | Namespace isolation |
| 32 | Identical `token_ref` across two ASs | No cross-issuer revocation |
| 33 | AS does not provide `token_ref` | Do not assume targeted invalidation |
| 34 | Event arrives before mapping | Tombstone/generation protects |
| 35 | HMAC cache key rotation | Dual-read/flush strategy |
| 36 | HMAC key leak | Rotate and flush; never log tokens |
| 37 | Cache key based only on subject | Regression test catches |
| 38 | Cache key missing caller context | Do not reuse wrong metadata |
| 39 | `token_ref` reused for new token | Unique instance/version guard |
| 40 | `DEL positive` before old active response | Late active cannot revive |
| 41 | Separate Redis `EXISTS deny` then `SET active` | Atomicity test catches |
| 42 | Redis Lua active write when deny already exists | Returns false |
| 43 | Atomic Redis Lua deny/evict on same primary | Correct local transition |
| 44 | Redis Cluster keys in different hash slots | Script fails/test catches |
| 45 | Redis replica lag reading stale active | Consistency policy denies |
| 46 | Redis primary failover loses marker | Reconciliation/bypass |
| 47 | Deny marker TTL shorter than token validity | Security test catches |
| 48 | Deny marker expired while AS replica stale | No re-ALLOW |
| 49 | Positive cache TTL exceeds `exp` | Cap/deny |
| 50 | Sliding TTL on cache hits | No indefinite allow |
| 51 | AS omits `exp` | Bounded TTL contract or no cache |
| 52 | AS HTTP 401 wrong caller secret | Do not negative-cache tokens as revoked |
| 53 | AS HTTP 403 wrong caller authz | Fail closed |
| 54 | AS HTTP 503 + expired cache | Fail closed/dependency error |
| 55 | AS HTTP 503 + fresh verified cache | Only per documented policy/trusted deny |
| 56 | Broker outage + AS online | Bypass cache/re-introspect or fail closed |
| 57 | Broker outage + AS offline | Never ALLOW stale untrusted cache |
| 58 | Event consumer offset gap | Flush/replay before trust |
| 59 | Consumer heartbeat alive but partition stalled | Per-partition lag alert |
| 60 | Outbox DB commit succeeds but publish fails | Durable retry |
| 61 | Publish event before DB commit then rollback | Ordering/transaction test catches |
| 62 | Region A denies, Region B partitioned | Region B degraded fail-closed policy |
| 63 | Region failover to stale pod | No stale allow |
| 64 | AS read replica still active after revocation | Deny marker wins |
| 65 | Wrong AS endpoint from client header | SSRF guard |
| 66 | RS caller Basic secret forwarded on redirect | HTTP client blocks |
| 67 | Gateway `X-Scopes` spoofing | Header trust boundary blocks |
| 68 | Direct east-west call bypasses gateway | RS verifies/fences |
| 69 | Alternate security filter chain bypasses revocation | Integration test blocks |
| 70 | User still has `orders.read` but lost tenant membership | Domain ACL denies |
| 71 | Missing DPoP proof while token cached active | Deny |
| 72 | DPoP proof `jti` replay | Deny |
| 73 | mTLS cert holder thumbprint mismatch | Deny |
| 74 | Revoked token while holder has valid DPoP proof | Deny |
| 75 | Mutable cached principal has authorities altered by request | Immutability test |
| 76 | Request passes auth before revocation, commits after revocation | Documented transaction fence |
| 77 | Billing high-risk write lacks commit-time check | Security requirement test |
| 78 | AS outage occurs during bulk logout | Capacity/fail-closed test |
| 79 | Coarse flush triggers AS request storm | Single-flight/bulkhead |
| 80 | Retrying `active:false` | Do not retry |
| 81 | Retrying AS 401 caller secret | Do not retry with same credential |
| 82 | JWT offline validation used instead of opaque introspection | Do not assume automatic JWT revocation |
| 83 | Duplicated same-grant events | Idempotent per-instance/family policy |
| 84 | Unsupported event schema version | Reject/quarantine + reconciliation |
| 85 | Event lacks `token_ref` and has no epoch | Do not target blindly; coarse policy |
| 86 | L1 cache unaware consumer is unhealthy | Bypass/fail closed |
| 87 | Event lag metric computed from skewed clocks | Proper measurement strategy |
| 88 | First deny followed later by ALLOW | Fails no-resurrection SLO |
| 89 | One RS denies while another RS still ALLOWs | Fails system-wide SLO |
| 90 | Test only checks Kafka consumer received event | Insufficient to prove RS deny |
| 91 | Tokens at AS-A and AS-B have the same string | Isolated cache/deny namespaces |
| 92 | Client credentials token has no user session | Revocation scoped to client/token |
| 93 | BFF logout only deletes cookie | Access token remains usable if not revoked |
| 94 | RT compromised, multi-resource ATs still active | AS grant/family policy |
| 95 | Revoking same token across multiple regions | Idempotent deny |
| 96 | Deny marker evicted by LRU cache | Policy preserving terminal deny |
| 97 | Synthetic replay in tests after revocation | Stable deny across all routes |
| 98 | Raw access token written into broker logs | Redaction/security test |
| 99 | AS introspection secret exposed in error trace | Secrets incident rotation |
| 100 | Global system report checks only Orders | Insufficient; must check Billing/Inventory/Gateway |

The cases above are **test scenarios**, not assertions from a running application. Use synthetic credentials/tokens and mock AS/Redis/broker clusters within authorized scope. Test races with barriers/latches/controlled virtual clocks; never rely on flaky random sleeps.

## 28. Production Checklist for Synchronizing Revocation

1. Define the **AS authoritative revocation commit point**.
2. Distinguish **AT revocation**, **RT revocation**, **grant/family**, and **session logout**.
3. Document AS policy for handling ATs minted from refresh/token exchange.
4. Inventory **every RS and gateway/sidecar/BFF** that can accept tokens.
5. Define exact **audience and scope vocabularies** for each RS.
6. Never accept another resource’s token just because `active:true`.
7. Separate RS introspection caller credentials **by service/trust** where appropriate.
8. Never put raw tokens/client secrets in logs/traces/events.
9. Define a **system-wide revoke-to-deny SLO**, not just for one RS.
10. Measure **stable deny**, not just first deny or event received.
11. Bound positive-cache TTL by `exp` when present.
12. Never use sliding positive TTL.
13. If `exp` is missing, the AS–RS contract must specify a finite TTL.
14. Never accept stale-if-error beyond policy.
15. Tie cache keys to token instance, issuer, and resource/caller context.
16. Establish a trusted **`token_ref`/fingerprint mapping**.
17. Handle events arriving before the mapping exists.
18. Use a **durable outbox** or equivalent reliability mechanism if required.
19. Authenticate/authorize event producers.
20. Consumers perform schema validation and version comparison.
21. Processing is idempotent for duplicate events.
22. Ack/commit checkpoints only after durable deny apply.
23. Never rely on unversioned event arrival order.
24. Old events must never delete or shorten newer deny markers.
25. Positive cache writes must be **atomic with deny checks**.
26. Never use bare `DEL cache` when in-flight responses can write back.
27. Use a **deny overlay or generation fence** to prevent token resurrection.
28. Keep deny markers alive long enough until the token can no longer be accepted.
29. Never reuse token IDs without generations.
30. Cover **L1/L2/gateway auth caches** in the invalidation topology.
31. Never confuse a Kafka consumer group with broadcasting to every pod.
32. Monitor cursor/offset lag **per partition**.
33. When an un-replayable event gap occurs, **flush/bypass the cache**.
34. Have a policy for when AS replicas serve stale state.
35. Multi-region partitions have an explicit degraded-mode policy.
36. Test Redis failover/replica consistency.
37. Never let broker/Redis outages turn into default ALLOW.
38. AS caller 401 must not negative-cache all tokens.
39. Bound retries/circuit breakers when coarse flushes create load.
40. Test DPoP/mTLS proof per request if the token profile requires it.
41. Verify object/tenant ACLs independently of token scope.
42. High-risk business commits have an authorization fence if required by security policy.
43. Block spoofed forwarded identity headers from clients.
44. Test alternate direct service-to-service paths.
45. Mock AS contract tests covering `active:false`, malformed JSON, wrong `aud`/`exp`.
46. Test grant/refresh/token-exchange races across multiple RSs.
47. Test event-before-mapping and late-active-write races.
48. Test duplicate/out-of-order/retention-gap events.
49. Test multi-replica, multi-region, AS outage, and Redis failover.
50. Have dashboards/alerts for revoke-to-deny violations.
51. Have an incident runbook to block tokens across all resources.
52. Evaluate cache security correctness before optimizing hit ratio.
53. Verify Spring Security/Redis/Kafka/client libraries against actual versions.
54. Never claim “instant revocation” with only TTL or async events.
55. Never run unauthorized load/stress tests against an AS.

**Conclusion:** With **multiple Resource Servers**, revoking an opaque access token is a **cross-service security-state synchronization problem**, not just a `POST /revoke` call. **RFC 7009** specifies requesting the AS to revoke a token; **RFC 7662** lets each RS query validity and metadata, yet **does not automatically broadcast state to every cache**. For Orders, Billing, Inventory, and the gateway to reject revoked tokens within a realistic SLO, you need **exact token/grant revocation scoping, audience/resource isolation, trusted+durable events, topology-aware fan-out, finite TTLs, deny-wins atomic fencing, replay/reconciliation, and fail-closed behavior when state is no longer trustworthy**. If security requirements also cover in-flight transactions, add a **commit-time authorization boundary**. Measure by **the time until all access paths reach stable deny without re-ALLOW**, rather than merely counting published events.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, scopes, tokens, grants, and client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** credential transport, token replay, and `invalid_token`/`insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation requests and propagation limits.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `aud`, `scope`, `exp`, and introspection caller.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token exchange and downstream audiences.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** per-resource audience isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, `cnf`, and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token/authorization security recommendations.
- **RFC 8417 — Security Event Token (SET):** general-purpose security events; **does not define a revocation event bus for every AS**.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector` and introspection-based authentication.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Reference — Servlet/Reactive Authorization:** `SecurityFilterChain`, `SecurityWebFilterChain`, authorities, and method security.
- **Spring Framework Reference — Cache Abstraction:** cache contracts and annotation limitations.
- **Redis documentation — Scripting, expiration, replication and clustering:** atomic local operations and distributed consistency.
- **Apache Kafka documentation — Consumer groups, offsets, delivery semantics:** event fan-out/ack/replay.
- **OWASP API Security Top 10:** broken object-level authorization and resource consumption.
- **OWASP Logging Cheat Sheet:** keeping raw tokens/secrets/PII out of logs/metrics.
- **OWASP Secrets Management Cheat Sheet:** caller credentials, HMAC keys, and secret rotation.
