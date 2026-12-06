# Sharing the Token Store

## 1. Problem: Three APIs Checking the Same Access Token

An e-commerce system has three independent APIs:

- **`orders-api`**: read and update orders.
- **`billing-api`**: view and pay invoices.
- **`inventory-api`**: look up and update inventory.

All three accept **OAuth 2.0 access tokens** issued by a single **Authorization Server (AS)**. Clients call each API with the appropriate token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_7f3
```

An **opaque token** can be just a random string. The Resource Server (RS) does not decode the string to find `sub`, `scope`, `aud`, or `exp`; it must verify the token and obtain metadata from an authoritative source, typically via **token introspection per RFC 7662**.

When there are multiple Resource Servers, the design question is:

> Should the Resource Servers **share a token store** to validate the same token faster, or should they only call **AS introspection**?

These are **two different architectures**. A **shared token store managed by the AS** can serve as the centralized source of truth for the entire system. That **does not mean every RS should have direct read access to the token database** or be allowed to accept a token belonging to another API. The lesson **“Sharing the Token Store”** belongs to the chapter **“Multiple Resource Servers”** of the module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, covering trust boundaries, audience/scope, expiration, revocation, caching, fault tolerance, and safe implementation with Spring Security.

**Principle:** **Sharing token state does not equate to sharing access permissions.** Each RS must check whether the token is valid **for that specific resource**, and which data the AS is permitted to disclose to the calling RS.

## 2. What Is a Token Store, and Who Owns It?

In the opaque reference token model, the **token store** is the state repository that enables the AS to answer questions such as:

- Does the token exist and was it validly issued?
- Which issuer, Client, grant, tenant, or subject does the token belong to?
- Is the token still valid according to `expires_at`, `not_before`, `revoked_at`, or grant state?
- Which **audience/resource** was the token issued for, and with which **scopes**?
- Does the token have a DPoP key binding or mTLS certificate binding?
- Which metadata is permitted to be disclosed to the **RS introspection caller**?

A logical record might look like:

```json
{
  "token_record_id": "rec-70a1",
  "issuer": "https://auth.example.test",
  "client_id": "shop-mobile",
  "subject_ref": "orders-sub-7c2",
  "audiences": ["https://orders.example.test"],
  "scopes": ["orders.read"],
  "issued_at": "2027-01-01T10:00:00Z",
  "expires_at": "2027-01-01T10:10:00Z",
  "revoked_at": null,
  "state_version": 7
}
```

JSON is only an example of an **internal state model**; it is not a required RFC 7662 structure or a payload sent to the Client. In production, tokens do not necessarily need to be stored as JSON, nor should raw bearer tokens be placed in broadly readable fields.

**Authority to update token/grant state should belong to the AS or a token-state service controlled by the AS.** The RS is normally a **consumer** of verified information, not a party that modifies `active`, grants scopes, or alters grants.

## 3. Three Patterns Commonly Lumped Together as “Sharing a Token Store”

| Pattern | Who Accesses State? | Pros | Main Risks |
| --- | --- | --- | --- |
| **A. AS owns store, multiple RSs call introspection** | AS or token-state service reads DB; RS calls an authenticated endpoint | Clear trust boundary, per-RS disclosure control, easy schema changes | AS availability/latency and cache staleness |
| **B. Multiple RSs read the same token DB/Redis directly** | Each RS has credentials to read the token store | Potentially fewer HTTP hops | Larger blast radius, schema coupling, easy audience/revocation bugs |
| **C. AS introspection + per-RS/shared cache** | AS manages state; RS keeps TTL-bounded snapshots | Reduces latency and AS load | Cache poisoning, cross-resource mixing, revocation propagation |

**Default recommendation:** use **Pattern A**, adding the **bounded cache** of Pattern C if SLOs permit. **Pattern B is a special choice requiring security and operational evaluation**, not a feature required by OAuth 2.0.

An organization may use a **dedicated token-state service** that the AS and multiple RSs integrate with; if that service returns controlled per-API verification decisions, then in trust-boundary terms it acts like an **introspection broker**, not raw database read access for every RS.

## 4. Preferred Architecture: Shared Store Behind the AS, Not Sharing Database Keys Across Every RS

```mermaid
flowchart TD
    C[OAuth Client] -->|Bearer opaque token| O[orders-api]
    C -->|Token phù hợp| B[billing-api]
    C -->|Token phù hợp| I[inventory-api]
    O -->|Authenticated introspection| A[Authorization Server / Introspection API]
    B -->|Authenticated introspection| A
    I -->|Authenticated introspection| A
    A --> S[(Authoritative token state store)]
    A --> G[Grant, revocation and tenant policy]
    S --> A
    G --> A
    A -->|Scoped metadata per caller| O
    A -->|Scoped metadata per caller| B
    A -->|Scoped metadata per caller| I
```

Key points:

1. **Client** sends a bearer access token to the RS over HTTPS per the token profile defined by the AS.
2. **RS** authenticates to the introspection endpoint with its own credential/mechanism; this is **not** the user's credential.
3. **AS** queries the token store, computes `active` state, and enforces **caller authorization**.
4. **AS** discloses only the metadata needed and permitted for the calling RS.
5. **RS** checks **issuer, audience, scope, expiry, sender-binding when present, and object-level permissions**.
6. **RS** may cache verified metadata for a finite TTL, without owning the authoritative token state.

A case where the AS returns `{"active":true}` does not automatically grant the RS access to every resource. It must be understood as **“active in the context of the introspection caller”**, with the remaining constraints checked per contract.

## 5. RFC 7662: Introspection Hides Token Store Details

The introspection API defines a standard contract between the RS and the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-caller-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_7f3&token_type_hint=access_token
```

Illustrative response for `orders-api`:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "shop-mobile",
  "sub": "orders-sub-7c2",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

**Under RFC 7662, `active` is a required field in a successful response; `iss`, `aud`, `sub`, `scope`, `exp`, `client_id`, etc. are optional under the standard.** An AS–RS contract **may require** the fields needed for the RS's specific security checks.

`token_type_hint` is only a **hint** to the AS; it must not be used as proof that a token is an access token. The AS must verify state and token type; the RS must reject tokens of the wrong profile or wrong audience.

**Major benefit of introspection:** the AS can migrate its backend from PostgreSQL to Redis/KV or sharding without the RS needing to know the token schema, HMAC keys, grant logic, transactions, or replication model.

## 6. Multiple RSs Does Not Mean One Token Works Across Every RS

For example, the AS issues an access token for **orders-api**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-7c2"
}
```

If the Client takes **that exact token** and calls `billing-api`, billing **must reject it** because the audience does not include billing, even though the token is still active at the AS. **This is the token substitution/cross-resource replay problem.**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant B as billing-api
    participant A as AS introspection
    C->>O: Bearer T_orders
    O->>A: Introspect T_orders
    A-->>O: active=true, aud=orders
    O-->>C: Allow only after scope/object policy
    C->>B: Bearer T_orders
    B->>A: Introspect T_orders
    A-->>B: Resource-scoped result / access policy
    Note over B: aud không có billing => từ chối
    B-->>C: Unauthorized
```

The AS may reject the caller or return the token as inactive for an unauthorized RS per policy; if the AS does return metadata to billing, **billing must still check `aud`**. Never infer that a token is permitted because it has the same issuer or the same `sub`.

**Do not share a single default authority set across all three APIs** just because they read from a shared token state. The same string `orders.read` only has meaning within a specific contract; other resources require their own scopes/permissions.

## 7. When Can the AS Issue a Token Usable Across Multiple Resource Servers?

An access token **may** have multiple audiences per AS profile:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": [
    "https://orders.example.test",
    "https://billing.example.test"
  ],
  "scope": "orders.read billing.read",
  "exp": 1893456000
}
```

However, **multi-audience tokens widen the blast radius**: if a bearer-only token leaks at orders or at the Client, it can be used at billing within the granted scopes. Evaluate:

- Does the Client truly need the same token for multiple APIs?
- Does the token have scopes clearly bound **per resource**, without name collisions?
- Does each RS check both audience **and** scope?
- Does the AS restrict introspection metadata per RS caller?
- Is the token sender-constrained with DPoP/mTLS?
- Can **per-resource tokens** be issued instead to limit lateral movement?

**OAuth 2.0 Resource Indicators (RFC 8707)** lets the Client declare its intended resource when requesting a token, helping the AS issue tokens bound to the right resource. **OAuth Token Exchange (RFC 8693)** may be suitable when a service needs a new token intended for the next service, subject to trust and delegation policies. **Do not treat forwarding raw access tokens across services as a safe default.**

## 8. Audience and Scope Are Two Axes That Must Be Checked Separately

Example:

| Token | Audience | Scope | Allowed to Read Orders? |
| --- | --- | --- | --- |
| T1 | orders | `orders.read` | Possibly, if active + object policy passes |
| T2 | billing | `orders.read` | **No** — wrong audience |
| T3 | orders | `billing.read` | **No** — missing orders scope |
| T4 | orders, billing | `orders.read billing.read` | Possibly, but larger blast radius |
| T5 | orders | `orders.write` | **No** for a route requiring only `orders.read` |
| T6 | orders | `orders.read`, subject != owner | **No** for an unauthorized order |

The Resource Server must check:

```text
active == true
AND iss == trustedIssuer
AND aud contains thisResourceId
AND exp is valid by AS-RS contract
AND scope permits the HTTP operation
AND sender binding valid if token bound
AND object/tenant authorization permits target record
```

Scope does not replace **per-object permissions**. Two users both holding `orders.read` must not read each other's orders. Conversely, `authentication.getName()` does not replace audience/scope.

## 9. The AS Must Scope Introspection Data per RS

If `orders-api` calls introspection, the AS normally **should not** return `billing-api`'s full profile/entitlements, refresh token state, payment details, or unnecessary global identifiers.

Example **disclosure policy**:

| Caller | Allowed Fields | Should Not Disclose |
| --- | --- | --- |
| orders-api | `active, iss, aud, scope, orders-sub, exp, cnf` as needed | Email/PII, payment details, refresh token |
| billing-api | `active, iss, aud, scope, billing-sub, exp, cnf` as needed | Order contents, global user correlation ID if unneeded |
| inventory-api | `active, iss, aud, scope, service/client identity` | Unrelated user profile |
| Unauthenticated caller | No token metadata | Any sensitive attributes |

The AS **authenticates** the RS caller and **authorizes** what token metadata the caller may view. Merely having HTTP Basic on the introspection endpoint does not mean every Client ID is authorized to introspect every token. In practice, **per-resource caller policies**, TLS, scope/tenant partitions, and auditing are required.

**If the AS does not return `aud` when the RS policy requires it, the RS must not fill in `aud=currentResource` itself**. Fix the AS contract or reject. RFC 7662 does not mandate `aud` for every token, but **a security contract has every right to require it**.

## 10. Opaque Tokens Do Not Expose Store Structure to the RS

An opaque token might be:

```text
otk_GzeR8rGHvRK4CzV7p4...   (chuỗi ví dụ)
```

A token does not have to be a JWT, and does not need three dot-separated parts. The RS cannot infer from the raw token:

- Which issuer or tenant it belongs to.
- When it expires.
- Whether it has orders or billing permissions.
- Whether it has been revoked.
- Whether it belongs to a user grant or client credentials.

All such data comes from a **trusted AS/token validation source**, not an arbitrary parser or a public `GET /token-store/{token}`.

**Do not guess the issuer from a token prefix unless the prefix is an authoritative, reviewed routing contract.** In multi-issuer systems, use ingress/authentication-manager routing or a trusted AS broker, and avoid sending raw tokens to Client-chosen URLs (**SSRF/token exfiltration** risk).

## 11. Shared Token Store vs. Shared Access-Token Cache

| Concept | Primary Authority | Contents | Lifecycle |
| --- | --- | --- | --- |
| **AS token store** | AS/token-state service | Authoritative token/grant state, revocation, metadata | Per AS lifetime and retention |
| **RS introspection cache** | RS after verifying, then caching | Snapshot of `active:true`/allowed claims | Short TTL per exp/revoke budget |
| **Shared RS cache** | Group of RSs within allowed trust partition | Caller/resource-namespaced snapshot | TTL + invalidation + access controls |
| **Identity/profile database** | User/identity service | User profiles, tenant memberships | Lifecycle independent of tokens |
| **Business authorization database** | Orders/billing service | Order owner, invoice policy | Not a token store |

A Redis instance used by multiple RSs to store introspection responses **does not automatically become an authoritative token store**. It is a **cache** subject to consistency lag and eviction; the source of truth must still be the AS.

Conversely, a PostgreSQL database shared between the AS and a token-state microservice can be the **source of truth** even if only one backend service is permitted to read/write it directly.

## 12. Sample Token-State Data Model on the AS Side

**Illustrative PostgreSQL schema**, for use only at the AS or a trusted token-state service; **not an OAuth-mandated schema**:

```sql
CREATE TABLE oauth_access_token_state (
  token_record_id UUID PRIMARY KEY,
  token_lookup_hmac BYTEA NOT NULL UNIQUE,
  issuer_id TEXT NOT NULL,
  client_id TEXT NOT NULL,
  subject_ref TEXT,
  tenant_id TEXT,
  grant_id UUID,
  issued_at TIMESTAMPTZ NOT NULL,
  not_before TIMESTAMPTZ,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ,
  token_kind TEXT NOT NULL,
  state_version BIGINT NOT NULL DEFAULT 1,
  cnf_jkt TEXT,
  cnf_cert_thumbprint TEXT,
  CHECK (expires_at > issued_at)
);

CREATE TABLE oauth_token_audience (
  token_record_id UUID NOT NULL
      REFERENCES oauth_access_token_state(token_record_id),
  resource_id TEXT NOT NULL,
  PRIMARY KEY (token_record_id, resource_id)
);

CREATE TABLE oauth_token_scope (
  token_record_id UUID NOT NULL
      REFERENCES oauth_access_token_state(token_record_id),
  scope_name TEXT NOT NULL,
  PRIMARY KEY (token_record_id, scope_name)
);
```

**A production design must add** indexes, grant revocation state, retention/purging, concurrency guards, encryption, tenant partitioning, Client auth, revocation events, and schema migrations. `cnf_jkt`/`cnf_cert_thumbprint` are examples of storing binding metadata; the RS needs the corresponding metadata from the AS and must verify proof/certificate on every request.

**`token_lookup_hmac` is not the raw bearer token.** The AS may choose to HMAC/hash the token before storage, using a dedicated key and domain. Do not assume every RS knows the AS HMAC key or has permission to read this table.

## 13. Hashing Tokens in the Store Does Not Entitle an RS to Read It

An AS might use:

```text
lookup_key = HMAC_SHA256(K_AS_token_lookup, rawAccessToken)
```

Instead of:

```sql
-- KHÔNG KHUYẾN NGHỊ: lưu raw Bearer credential dễ đọc.
-- INSERT INTO token_state(raw_access_token, ...) VALUES (...);
```

HMAC limits recovery of raw tokens from the store if tokens have sufficient entropy and the key remains secret. However:

- Anyone with **write access** can still tamper with state/authorities if DB ACLs are weak.
- Low-entropy tokens remain a **critical issuance flaw**; HMAC does not replace a CSPRNG.
- The AS backend must handle **HMAC key rotation** and look up older records per policy; you cannot rotate keys and forget all unexpired tokens without a plan.
- The RS **does not need and usually should not know `K_AS_token_lookup`**.
- The RS introspection cache can use a **different HMAC key**, since its goal is preventing raw tokens from leaking via cache keys.

**A token hash is not a user identifier**. Two access tokens belonging to the same person have different hashes. Never set a database owner ID to `hash(token)` instead of `(issuer, tenant, subject)`.

## 14. Why Sharing the Database Directly With Each RS Is Risky

Suppose each RS has:

```text
ORDERS_DB_TOKEN_READER
BILLING_DB_TOKEN_READER
INVENTORY_DB_TOKEN_READER
```

and all use a **shared PostgreSQL token-state database** to look up raw token hashes. This may eliminate an HTTP hop, yet introduces:

| Issue | Risk |
| --- | --- |
| **Expanded credential surface** | One compromised RS can read token metadata of many Clients/resources |
| **Schema coupling** | AS schema/rotation/query changes break RSs simultaneously |
| **Loss of introspection API disclosure control** | RS can see `sub`, scopes, session/grant data outside its authority |
| **Inconsistent `active` logic** | RS A forgets revocation, RS B forgets `exp`, RS C forgets disabled grants |
| **Replica inconsistency** | RS reads a lagging replica and treats a revoked token as active |
| **DB load fan-out** | Every API request triggers a token-state query from multiple RSs |
| **Operational coupling** | AS migrations require coordinated deployment across all RSs |
| **Secret/key proliferation** | Many RSs need network/DB secrets and HMAC keys |
| **Cache poisoning by privilege creep** | If a credential accidentally gets write permission, an RS can modify grants |

**Do not treat `SELECT` privileges as harmless.** Token metadata can contain subjects, grants, tenants, client IDs, and sender-binding data; it remains sensitive data even when raw tokens are hashed.

When performance forces direct lookup, first create a **token-validation service or contracted API**. If DB access is truly granted, enforce **read-only views/row-level restrictions, per-RS service identities, network isolation, query quotas, schema versioning, a policy layer, and auditing**; you must still prove every RS computes `active`/audience identically.

## 15. Comparing Architectures by Security Requirements and SLOs

| Criterion | AS Introspection With Caller Check | RS Reading Shared DB | Shared RS Validation Cache |
| --- | --- | --- | --- |
| Contract/versioning | RFC 7662 and AS profile | Internal DB schema | Key/value schema and cache metadata profile |
| Caller-specific metadata | Easy for AS to enforce policy | Needs separate views/RLS/gateway | Must partition by caller/resource |
| Revocation | Returns state after commit/replication | RS sees state depending on replica | Has TTL/invalidation staleness |
| Availability | Depends on AS/network on cache miss | Depends on DB/network | Depends on cache and AS on miss |
| Latency | Network call + AS lookup | DB roundtrip/driver query | Cache hits are usually fast |
| Blast radius | AS credential/endpoint ACL | RS with DB access has wide impact | Shared-cache poisoning/misconfiguration |
| Audit | AS sees caller and token verification | Auditing many DB callers is complex | AS sees fewer cache hits |
| Schema migration | AS hides backend | RS is coupled | Separate cache schema versioning |
| Scaling to many RSs | Clustered/pooled AS introspection | DB fan-out/contended indexes | Cache partitions/coordination |

**No architecture permits trading away unbounded security for latency**. If `orders-api` needs low p99, optimize **AS lookup, connection pooling, cache TTL, and placement** before turning every RS into a token database client.

### Pragmatic Decision

- **Small systems/acceptable latency:** direct AS introspection.
- **High traffic/AS tolerating brief staleness:** AS introspection + per-RS bounded cache.
- **Multi-region/high availability:** regional AS endpoints/brokers with clear replication semantics and cache policies.
- **Highly sensitive operations:** consider online validation per request, near-zero TTL, and strong invalidation; do not promise availability when the AS loses its verification source.

## 16. `active` State Must Be Computed Consistently

Having `revoked_at IS NULL` in a table is not enough to conclude a token is active. Depending on the AS profile, conditions may include:

```text
token exists
AND token_kind == access_token
AND issuer/trust_domain matches
AND now >= not_before (if defined)
AND now < expires_at
AND revoked_at IS NULL
AND grant not revoked / client not disabled (if policy requires)
AND account or workload not suspended (if policy requires)
AND caller is authorized to inspect token metadata
```

An **AS active** decision can depend on the **RS introspection caller context** and audience/disclosure policies. The RS must then **enforce its own audience/scope checks**, even when the AS already enforces per-RS policies.

If an RS reads the DB directly and only runs:

```sql
-- KHÔNG ĐỦ làm token validation:
SELECT revoked_at IS NULL
FROM oauth_access_token_state
WHERE token_lookup_hmac = :digest;
```

it may accept expired tokens, wrong-audience tokens, wrong token types, or disabled grants. Implementing identical checks across three RSs is a **distributed security logic problem**; a single intermediary service generally prevents drift.

## 17. Revocation Sync: One Event Must Be Observed by All RSs

The AS or Client may revoke an access token/grant per **OAuth 2.0 Token Revocation (RFC 7009)** and system policy. A revoke command should:

1. Authenticate/authorize the party performing the revocation.
2. **Commit** the token/grant state at the source of truth.
3. Increment the **state version/security epoch** if used by the contract.
4. Emit an invalidation event via a **guaranteed delivery/retry mechanism**.
5. Have RSs delete/stop reusing relevant **positive cache entries**.
6. Ensure subsequent requests re-introspect and the AS returns the token as inactive where appropriate.
7. Measure the **time from revoke commit until the last RS stops accepting the token**.

```mermaid
sequenceDiagram
    autonumber
    participant P as Operator / OAuth Client
    participant A as Authorization Server
    participant S as Shared token-state DB
    participant E as Durable outbox/event bus
    participant O as orders-api cache
    participant B as billing-api cache
    P->>A: Revoke T1 / grant
    A->>S: Transaction: revoked_at + state_version
    A->>S: Same transaction: insert outbox event
    S-->>A: Commit
    A-->>P: Revocation handled under AS policy
    S->>E: Outbox publisher delivers event
    E-->>O: Invalidate affected cache entry/epoch
    E-->>B: Invalidate affected cache entry/epoch
    Note over O,B: Event delays and races still require TTL safeguards
```

**An event bus is a supplementary mechanism; it does not magically make revocation instantaneous.** Consumers may be down, messages may be delayed/duplicated/out-of-order; a loader that started introspecting before revocation may write stale metadata after the invalidation arrives.

## 18. Transactional Outbox: Avoiding Committing a Revoke and Forgetting the Event

Anti-pattern:

```text
BEGIN
  UPDATE token_state SET revoked_at = now()
COMMIT

publish event to Kafka
  -> publish fails
  -> some RS caches remain active until TTL expires.
```

A **transactional outbox** stores the state change and the event in **the same transaction**:

```sql
BEGIN;

UPDATE oauth_access_token_state
SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version + 1
WHERE token_record_id = :token_record_id
  AND revoked_at IS NULL;

-- Chỉ insert event nếu update thực sự đổi trạng thái.
INSERT INTO token_state_outbox (
  event_id, event_type, token_record_id,
  state_version, occurred_at
) VALUES (
  :event_id, 'TOKEN_REVOKED', :token_record_id,
  :new_version, CURRENT_TIMESTAMP
);

COMMIT;
```

This is **illustrative orchestration SQL**, assuming the `token_state_outbox` table exists and the application checks **row count/version** to avoid spurious events when no update occurs. In production, design **idempotent retries, publisher acknowledgments, outbox cleanup, event ordering, and consumer deduplication**.

**Important:** The event must contain only `token_record_id` or a reference unusable as a Bearer token, **never the raw access token**. For an RS to locate the corresponding cache entry, a dedicated **index/invalidation protocol** is required, since the RS may only store a per-key HMAC fingerprint.

## 19. Invalidation Events When RS Caches Use Separate HMAC Keys

Suppose `orders-api` computes:

```text
cache_key_orders = HMAC(K_orders_cache, context_orders || rawToken)
```

while `billing-api` uses:

```text
cache_key_billing = HMAC(K_billing_cache, context_billing || rawToken)
```

The AS **does not have these two keys**, so an event containing only `token_record_id` is **not enough** for an RS to compute its cache key. Options:

| Approach | Requirement | Trade-off |
| --- | --- | --- |
| **Short TTL** | No event lookup needed | Stale window bounded by TTL/AS lag |
| **Secondary index at RS** | Map token-record reference → cache key | Protect index, sync expiry, disclosure rights |
| **Grant/security epoch** | RS holds epoch mapping and authority source | Check epoch consistency, may trigger state lookup |
| **Cache partition flush** | Know affected issuer/resource/tenant | Simple, but increases AS QPS |
| **Contracted shared invalidation reference** | AS and RS agree on a non-bearer key | Requires clear disclosure/trust and rotation design |

Do not solve this by **putting raw tokens on Kafka** so every RS can HMAC them itself. A raw token is a bearer credential; the event bus, DLQs, logs, and backups can leak credentials.

### Invalidation Race

```text
t0: RS bắt đầu introspect T1, AS còn trả active:true
t1: AS revoke T1 và commit
t2: RS nhận event, xóa cache entry
t3: Call t0 trả về muộn; loader ghi active:true sau sự kiện
```

If near-instant revocation is required, **generation/fencing tokens or tombstone/version checks** are needed rather than plain deletion. Without a sufficiently strong protocol, keep **TTLs small and acknowledge the stale window** in the threat model.

## 20. TTLs May Differ Between RSs, Within the Same Security Budget

Example:

| Resource Server | Sensitivity | Positive Cache Max TTL (Example) | Revoke Budget (Example) |
| --- | --- | ---: | ---: |
| orders-api | Orders | 2 seconds | 5 seconds |
| billing-api | Payments | 0 seconds / no cache | Near-instant by design |
| inventory-api | Less sensitive stock reads | 5 seconds | 10 seconds |

These values are **examples only**; they are not OAuth or Spring mandates. Actual positive TTL must be capped by `exp`, policy, and the revocation budget:

```text
ttl_positive = min(
    configured_max_ttl,
    max(0, token_exp - now),
    permitted_revocation_staleness,
    trust_policy_limit
)
```

**`exp` is optional in RFC 7662**. If an RS needs expiry to calculate TTL, it must **require it in the AS–RS contract** or use a **no-cache/conservative TTL policy**; never guess expiry from an opaque string.

**The same token may be cached with different TTLs across RSs**, but billing must never accept orders' cached state as its own. Any **shared cache** must be strictly partitioned by resource/RS caller/policy with read access controls.

## 21. Consistent AS State Does Not Prevent RS Cache Skew

Suppose the AS returns `active:false` immediately after revocation. At the same time:

```text
orders-api pod-1: cached active:true (TTL còn 800 ms)
orders-api pod-2: cache miss, AS trả active:false
billing-api:      no cache, AS trả active:false
inventory-api:    replica AS cũ, trả active:true thêm 100 ms
```

**A system does not achieve globally consistent token state everywhere merely by using one logical database.** Account for:

- RS local cache TTL.
- AS token-state replica lag or Redis replica reads.
- Event-bus delivery lag.
- Clock skew on `exp`/`nbf` between AS/RS.
- Region disconnects, failovers, partitions.
- Cache loader races after invalidation.

Goals must be expressed as **measurable SLOs**, such as “after the AS commits a revocation, no RS accepts T1 after at most X seconds under defined conditions”. For sensitive actions, **caching may be disallowed** in favor of stronger state consistency.

**Never treat a cache hit as stronger evidence than AS state**. A positive cache entry is a **time-bounded snapshot**, not a newly issued token grant.

## 22. Multi-Region Token Store: Where Is the Source of Truth During a Partition?

Model:

```mermaid
flowchart TB
    subgraph RegionA[Region A]
        RS_A[orders-api A]
        AS_A[AS introspection A]
        DB_A[(Token store primary/replica A)]
        RS_A --> AS_A --> DB_A
    end
    subgraph RegionB[Region B]
        RS_B[orders-api B]
        AS_B[AS introspection B]
        DB_B[(Token store replica B)]
        RS_B --> AS_B --> DB_B
    end
    DB_A -.->|Replication with lag| DB_B
    RS_A -.->|Approved failover only| AS_B
```

In Region B, if `DB_B` lags behind primary, AS_B may not yet see a newly committed revocation. **Read timeouts or switching endpoints** do not solve this state divergence.

The design must define:

1. Write authority: which region is permitted to issue/revoke tokens?
2. Read-after-write: can a newly issued token be introspected immediately in another region?
3. Revoke safety: is Region B allowed to return `active:true` from an overly stale replica?
4. Max tolerated replication lag and how it is measured.
5. How AS_B rejects/acts conservatively when state freshness is unknown.
6. Failover endpoint trust, TLS, caller authorization, and secrets.
7. Recovery/reconciliation when events or replication are interrupted.

**Fail closed when trusted state is unavailable**; never accept “nearest region” at all costs. If choosing an eventual consistency model, **revocation staleness** must be documented and controlled.

## 23. Grant Revocation vs. Single Access Token Revocation

An OAuth grant may issue multiple access tokens T1, T2 and associated refresh tokens:

```text
Grant G1
  ├─ access token T1 (orders)
  ├─ access token T2 (billing)
  └─ refresh token R1 (Client ↔ AS)
```

Effects may differ:

- **Revoking T1**: AS policy may invalidate only T1 or related tokens depending on rules.
- **Revoking grant G1**: usually needs to invalidate multiple tokens/grant state per design.
- **Refresh token rotation reuse detection**: may revoke an entire **token family** per AS policy.
- **User account disable/password change**: system defines security epoch/grant invalidation.

**RFC 7009 does not mandate that every revoke action automatically deletes all access tokens across every RS**. The AS must define its own scopes and token/grant relationships, and RSs observe them via introspection/cache invalidation.

If an RS queries an access-token table directly without checking the related **grant/client/account** state, it may miss higher-level revocations.

## 24. Negative Caching After Issuance: Do Not Turn AS Replication Lag Into Dead Tokens

Sometimes a newly issued token is not yet visible to introspection in another region:

```text
t0: AS primary cấp access token T_new
t1: Client gửi T_new đến RS region B
t2: AS_B đọc replica cũ, trả active:false
t3: RS_B negative-cache T_new quá lâu
t4: Replica đồng bộ, nhưng RS_B vẫn từ chối do cache âm
```

This is a **false negative availability failure**, not a reason for the RS to **accept an unverified token**.

Solutions:

- AS designs **read-after-issue consistency** per token issuer/region.
- If needed, route Client/edge traffic to the issuer home region under a **trusted routing contract**.
- Keep negative caching of `active:false` **very short or disabled**.
- Do not conflate `active:false` with HTTP timeouts/AS 5xx/caller credential errors.
- Measure the issuance→introspection propagation SLO.
- Never accept a token as active when AS_B lacks state merely because the Client claims it just received the token.

**Negative caching must also be partitioned by token, caller/resource, and policy**. Do not cache a negative result from orders to conclude a token is invalid at billing if the AS applies different contextual disclosure.

## 25. Per-RS Caching vs. Shared Distributed Cache

| Criterion | Local Caffeine per RS | Shared Redis for RSs | No Cache |
| --- | --- | --- | --- |
| Hit latency | Very low | Network roundtrip | Every request calls AS |
| Cache hit ratio | Per pod | Shareable within trust partition | 0 |
| Revocation invalidation | Events to each pod or TTL | More centralized, still has races | AS state on every call |
| Blast radius | Local cache failure | Cache poisoning affects multiple RSs | AS overload/availability |
| Separation by resource | Configured per service | **Requires key namespace + ACL** | AS/RS policies still needed |
| Operational cost | Heap/eviction per pod | Redis security/HA/backups/replication | High AS capacity |

A **shared cache is appropriate only** if token metadata/authorization has already been **checked for the right issuer, audience, resource caller, and policy version**. If orders and billing share a Redis namespace:

```text
key = SHA256(rawToken)
value = {"active":true, "scope":"orders.read"}
```

and billing reads this value to authenticate, that is **token context confusion**. A better key:

```text
key = (
  issuer_trust_partition,
  resource_server_id,
  rs_introspection_caller_id,
  validation_policy_epoch,
  HMAC(K_cache, domain || context || rawToken)
)
```

**Do not use raw bearer tokens as Redis keys**, do not expose shared cache admin APIs publicly, and do not give an RS of another resource read/write access outside its namespace.

## 26. Token Hashing and Shared Store Access Control

The AS token store may index by **HMAC of the raw token**, while RS introspection caches index by a **separate HMAC**:

```text
AS:
  lookup(T1) = HMAC(K_AS, T1)

orders-api:
  cache(T1) = HMAC(K_ORDERS, "orders-v3" || T1)

billing-api:
  cache(T1) = HMAC(K_BILLING, "billing-v2" || T1)
```

Therefore:

- The RS **does not need `K_AS`** to call RFC 7662.
- The AS **does not need `K_ORDERS`** to return metadata.
- Leaked log/cache keys generally do not turn into **replayable raw bearer tokens**, though metadata and correlation risks remain.
- **A token hash does not verify a token**: an arbitrary string also has a syntactically valid hash.
- A hash key **does not sign the cache value**; anyone with write permission to Redis can forge authorities without integrity/trust controls.
- Rotating the HMAC key increases cache misses and sends cold-cache QPS to the AS; rotation does not automatically revoke access tokens.

**Separating keys and purposes** across AS token lookup, RS caches, and telemetry is a defensive control. Avoid using a single global digest as a tracking ID across multiple RSs.

## 27. Spring Security: Each Resource Server Configures Its Own Introspection Caller

Two applications may use the same **AS introspection URI**, but **Client credentials for introspection** should be issued per RS/caller with only appropriate permissions.

**`orders-api` — `application.yml`**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-orders
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://orders.example.test
```

**`billing-api` — `application.yml`**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-billing
          client-secret: ${BILLING_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://billing.example.test
```

These are two **example files belonging to two separate deployments**, not a single YAML file containing two root `spring` keys simultaneously. The `app.security.expected-*` values are **application-defined**; Spring Security does not automatically verify issuer/audience just because those properties exist.

**Do not use `shop-mobile`'s Client credential for RS introspection calls**: the OAuth Client and the protected resource/introspection caller are distinct roles. RS caller secrets must be managed in a secret manager, never hardcoded and never logged.

## 28. Spring Security: `SecurityFilterChain` Does Not Replace Audience Checks

A **Servlet MVC, Spring Boot 3.x / Spring Security 6.x** Resource Server configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfiguration {

  @Bean
  SecurityFilterChain apiSecurity(
      HttpSecurity http,
      OpaqueTokenIntrospector ordersIntrospector) throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(ordersIntrospector)))
        .build();
  }
}
```

**Conditions for using this example:**

1. The API uses **Bearer tokens in the Authorization header over TLS**, not browser cookies/sessions; if cookies/sessions are present, **CSRF must be re-evaluated** rather than unconditionally disabled.
2. The app must add a **fallback `SecurityFilterChain`** or policy protecting routes not matching `/api/**`.
3. The injected `OpaqueTokenIntrospector` is a bean **that checks issuer/audience** per the contract in the next section.
4. `SCOPE_orders.read` is only a **route-level permission**; the controller/service still checks **order owner/tenant**.
5. For **DPoP/mTLS-bound tokens**, the configuration above is **insufficient**; a sender-binding validator is required at the request/TLS layer.

The Resource Server code for **billing** is similar but uses `expectedAudience=billing` and `SCOPE_billing.read`. Calling the same AS URI does not mean both share the same principal/authority policy.

## 29. Spring Decorator: Blocking Tokens From Other Resource Servers

An **`OpaqueTokenIntrospector` decorator** pattern preserves HTTP introspection and `active` verification from the Spring delegate, then applies issuer/audience/expiry policies for **orders**.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ResourceScopedOpaqueIntrospector
    implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final String expectedIssuer;
  private final String expectedAudience;
  private final Clock clock;

  public ResourceScopedOpaqueIntrospector(
      OpaqueTokenIntrospector delegate,
      String expectedIssuer,
      String expectedAudience,
      Clock clock) {
    this.delegate = delegate;
    this.expectedIssuer = expectedIssuer;
    this.expectedAudience = expectedAudience;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    // Delegate cần kiểm RFC 7662 active và lỗi HTTP/AS.
    OAuth2AuthenticatedPrincipal principal =
        delegate.introspect(rawToken);

    if (!expectedIssuer.equals(principal.getAttribute("iss"))
        || !audienceIncludes(
            principal.getAttribute("aud"), expectedAudience)
        || !isNotExpired(principal.getAttribute("exp"))) {
      throw new BadOpaqueTokenException(
          "Token does not satisfy this resource policy");
    }
    // Không thêm roles/scopes và không tự tạo active:true.
    return principal;
  }

  private static boolean audienceIncludes(
      Object audience, String expected) {
    if (audience instanceof String value) {
      return expected.equals(value);
    }
    if (audience instanceof Collection<?> values) {
      return values.contains(expected);
    }
    return false;
  }

  private boolean isNotExpired(Object exp) {
    final Instant when;
    try {
      if (exp instanceof Instant instant) {
        when = instant;
      } else if (exp instanceof Number seconds) {
        when = Instant.ofEpochSecond(seconds.longValue());
      } else {
        return false;
      }
    } catch (java.time.DateTimeException invalid) {
      return false;
    }
    return when.isAfter(clock.instant());
  }
}
```

A bean that wires the decorator:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersOpaqueIntrospectionConfiguration {

  @Bean
  OpaqueTokenIntrospector ordersIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String secret,
      @Value("${app.security.expected-issuer}") String issuer,
      @Value("${app.security.expected-audience}") String audience) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, secret);
    return new ResourceScopedOpaqueIntrospector(
        delegate, issuer, audience, Clock.systemUTC());
  }
}
```

**Version and contract note:** Spring Security 6.x has different APIs/constructors and introspection attribute types across versions; verify against your actual project. The example accepts `aud` as String/Collection and `exp` as `Instant`/integer-second Number; if the AS uses decimal NumericDate or another metadata profile, add exact validation. **In RFC 7662, `iss`/`aud`/`exp` are not mandatory for every token**, but this orders RS **requires them by contract** and fails closed if missing.

**The example does not check token kind, `nbf`, tenant, sender binding, disabled grants, cache TTL, revocation consistency, or object rights**. These must be covered by the AS/RS contract and other layers. Do not copy this code as a complete production OAuth implementation.

## 30. How Two RSs Choose the Right Principal and Authorities

A user-bound token can be introspected with a resource-specific subject:

```text
AS internal account: account-42

orders RS:
  sub   = orders-sub-7c2
  scope = orders.read

billing RS:
  sub   = billing-sub-9f0
  scope = billing.read
```

This helps reduce correlation across services. `Authentication.getName()` in Spring typically reflects the principal name built by the introspector, or `sub` if provided and selected by the mapper. However, **never compare one RS's subject name against another RS's database**.

**Authority mapping**:

```text
orders-api: SCOPE_orders.read
billing-api: SCOPE_billing.read
```

If a Client wants to modify an order instead of reading it, the token/route requires `orders.write` per policy. An RS **must never assign `SCOPE_orders.write`** to a token that only holds `orders.read`, even if the token resides in the AS's shared store.

**Service-to-service calls with client credentials** may lack a user `sub`. Separate **service principals** per `client_id`/workload trust contract from **user principals**; never treat `client_id` as a “user ID” and apply ownership checks wrongly.

## 31. API-to-API: Why Forwarding Tokens Can Be the Wrong Model

A request:

```text
Client → orders-api → billing-api
```

`orders-api` needs billing to process a receivable. The easy code to write is forwarding **`Authorization: Bearer T_orders`** to billing. However:

- `T_orders` may only have `aud=orders-api`.
- Billing must reject tokens lacking the appropriate audience.
- If the AS issues a multi-aud token, a bearer leak at orders can be abused at billing.
- Billing needs to know the **actor/service identity** and which permissions are delegated, rather than blindly trusting a username.

A safer option depending on architecture is **RFC 8693 token exchange** or **service credentials issued with the billing audience**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant A as Authorization Server
    participant B as billing-api
    C->>O: T_orders (aud=orders)
    O->>A: Request token exchange / authorized delegation
    A->>A: Check actor, subject, scope, audience policy
    A-->>O: T_billing (aud=billing, scoped)
    O->>B: Authorization Bearer T_billing
    B->>A: Introspect T_billing
    A-->>B: active=true, aud=billing, scopes
    B-->>O: Process only if billing authorization passes
```

**RFC 8693 does not make token exchange an automatic feature of Spring or the AS**; the AS must implement it with explicit delegation limits and actor trust. For a backend batch job carrying no user context, an appropriate Client credentials grant is usually simpler than token exchange.

## 32. Sender-Constrained Tokens Still Require Per–Resource Server Proof

The shared token store can hold **`cnf` metadata** for DPoP/mTLS-bound access tokens:

```json
{
  "active": true,
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "cnf": {
    "jkt": "<jwk-thumbprint>"
  }
}
```

Yet **`cnf.jkt` is only binding metadata**, not proof of the request. The RS must verify:

- **DPoP RFC 9449:** proof JWT signature, public-key thumbprint, `ath` bound to the access token, `htm` and `htu` matching the HTTP method/target URI, `iat`/nonce freshness, `jti` replay protection, and **no downgrade to bearer-only**.
- **mTLS RFC 8705:** certificate-bound tokens include `cnf["x5t#S256"]`; the RS compares against the **authenticated TLS client peer certificate** (or a trusted assertion from a gateway across a protected boundary), never trusting an Internet-supplied `X-Client-Cert` header.

**The RS's own certificate when calling AS introspection is not the Client's certificate calling the RS.** These are two distinct TLS channels; the `RS→AS` certificate must never satisfy a binding required on `Client→RS`.

Sharing token metadata in a store does not allow skipping **request-specific proof** at the second RS. A proof bound to orders' URL is not implicitly valid for billing.

## 33. Protecting the Shared Store Against Insider Risks

Even within the same organization, workloads should not be able to run:

```text
SELECT * FROM all_token_records;
UPDATE token_records SET scope='admin';
DELETE FROM token_revocations;
```

Mandatory controls when a shared store exists:

| Layer | Control |
| --- | --- |
| **Network** | Store in private subnet, allowlist service identities, TLS |
| **DB IAM** | AS/token-state has write authority; RSs have no write permission |
| **Introspection** | Per-RS caller auth, scoped metadata disclosure, rate limits |
| **Secrets** | Secret manager, rotation, per-RS credentials, no global sharing |
| **Data at rest** | Encryption/backup access, HMAC token lookup, retention |
| **Audit** | Who changed state, revocations, policies; never log raw Bearer tokens |
| **Migration** | Schema versioning, backward compatibility, zero-downtime changes |
| **Availability** | Capacity planning, pool limits, regional failure modes |
| **Cache** | Namespace ACLs, bounded TTL, integrity, invalidation |
| **Operational response** | Runbooks for revoke, compromised RS, shared-store outage |

**One compromised RS** must not mean an attacker can query or dump tokens across the whole system. Restricting permissions **per resource** is the barrier against lateral movement.

### Condensed Threat Model

| Threat | Attack Pattern | Mitigation |
| --- | --- | --- |
| Cross-resource token replay | Using an orders token on billing | Audience + scope validation, resource-scoped tokens |
| Cross-issuer principal collision | Same `sub` on another issuer | Issuer namespacing and trust routing |
| Metadata exfiltration | RS introspects another resource's token | AS caller access controls/disclosure |
| Token DB write poisoning | RS has UPDATE privilege | No RS write, DB IAM, state integrity |
| Revocation lag | RS cache still shows `active:true` | TTL, invalidation, replication SLO |
| Raw token leak | Query/log/Redis key contains Bearer token | TLS, header-only, HMAC key, redaction |
| Cache spoofing | Fake principal written to shared cache | ACL, integrity, trusted loader |
| Fail-open during outage | AS times out but RS grants access | Fail closed, bounded cache, error classification |
| Delegation confusion | Forwarding user token across APIs | Token exchange/service credentials, actor policy |
| Sender-binding downgrade | Skipping DPoP/mTLS at gateway/RS | Per-request proof verification |

## 34. Fault Tolerance: The Shared Store Is a Bounded Dependency

A shared store improves state consistency, yet can also become a **shared bottleneck**. The AS introspection layer needs:

1. **Connection pools and timeouts** to the token-state DB/Redis.
2. **Bounded concurrent lookups**, queue lengths, and rate limits.
3. **Bulkheads** so one RS spamming token guesses cannot exhaust capacity for other RSs.
4. **Circuit breakers** distinguishing store/AS errors from valid `active:false` responses.
5. **Finite-TTL positive caching** at AS/RS if policy permits.
6. **Read consistency strategy** for newly issued/revoked state.
7. **Regional failover** only to trusted endpoints with sufficiently fresh state.
8. **RS introspection HTTP client timeouts** and total API deadlines.
9. **Bounded retries with backoff/jitter**, never retrying `active:false`.
10. **Observability** for store query p99, AS 5xx/429, RS cache hit ratios, and revoke SLOs.

```mermaid
flowchart TD
    R[RS protected request] --> K{Trusted cache entry còn TTL?}
    K -- Có --> Z[Per-request authorization / sender binding]
    K -- Không --> A{AS introspection available?}
    A -- Không --> D[Fail closed / 503 by contract]
    A -- Có --> S{Shared state lookup + policy valid?}
    S -- Active + metadata OK --> C[Cache with bounded TTL]
    C --> Z
    S -- Inactive / wrong policy --> X[Reject token]
    S -- State unknown / timeout --> D
```

**An AS outage does not prove a token was revoked**. A Client may be returned `503 verification unavailable` per contract instead of `401 invalid_token` if errors are properly classified. **Spring Security does not guarantee all timeouts automatically become 503**; integration-tested handler/exception mapping is required.

**Never let expired caches keep returning `active:true` indefinitely when DB/AS fails.** That is fail-open behavior and defeats revocation and expiry.

## 35. Testing Multiple Resource Servers: Beyond a Single Successful Token

With multiple RSs, you need **contract tests between the AS and each RS**, plus distributed-state tests. Suggested matrix:

| ID | Condition | Expected |
| --- | --- | --- |
| M01 | `T_orders` `active:true`, `aud=orders`, `scope=orders.read` | Orders can authenticate, still checks owner |
| M02 | `T_orders` sent to billing | Billing rejects wrong audience |
| M03 | `T_billing` sent to orders | Orders rejects wrong audience |
| M04 | Active token with orders audience but missing `orders.read` | GET orders route denied |
| M05 | Active token with valid scope, order belongs to another user | Object authorization denies |
| M06 | Same `sub` from AS A and AS B | Principal identities not mixed |
| M07 | Two tenants with the same subject string | No cross-tenant access |
| M08 | Client credentials token with no user `sub` | Allowed only per service profile |
| M09 | Expired token past `exp` | AS/RS grants no access |
| M10 | Token before `nbf` | Not accepted early if contract uses `nbf` |
| M11 | AS returns `active:false` | No valid Authentication created |
| M12 | AS returns HTTP 200 missing `active` | Contract violation and rejected |
| M13 | AS returns active true but missing `aud` per orders policy | Orders rejects; never fills it in |
| M14 | AS returns complete metadata but untrusted issuer | RS rejects |
| M15 | Orders RS uses billing's client secret | AS rejects unauthorized caller |
| M16 | Unauthenticated introspection caller | AS discloses no token metadata |
| M17 | Orders introspects billing-only token | AS limits disclosure; orders does not accept |
| M18 | Low-entropy/guessable token | AS issuance controls must catch it |
| M19 | Raw bearer appears in logs/cache keys | Test catches credential leak |
| M20 | SQL token state modified via RS credential | DB IAM must block |
| M21 | Revoke a single access token T1 | T1 no longer active per AS policy |
| M22 | Revoke grant containing T1/T2 | Effective per grant relationship contract |
| M23 | AS commits revocation, RS cache still has TTL | Measure stale window within SLO |
| M24 | Revoke event lost/duplicated/out-of-order | Event consumer idempotent/reconciles |
| M25 | Old loader writes active after invalidation | Handled by fencing/tombstone or TTL bound |
| M26 | AS replica B slow to see revoked state | Failover/read consistency stays within SLO |
| M27 | Newly issued token not yet seen by replica | No fail-open; avoid overly long negative cache |
| M28 | AS timeout, RS cache expired | Fail closed |
| M29 | AS 401 due to wrong RS caller credential | Not treated as user token revoked |
| M30 | AS 5xx/429 or store saturation | Bounded retry, circuit breaker/bulkhead |
| M31 | Shared Redis value written with fake authorities | ACL/integrity controls; never trust untrusted writes |
| M32 | Same token across two RS cache partitions | Caller-specific audience/claims metadata not reused |
| M33 | Cache HMAC key rotation | Cold-cache load bounded; no fallback to raw token |
| M34 | DPoP-bound token missing/invalid proof | RS rejects despite AS active/cache hit |
| M35 | mTLS-bound token wrong peer certificate | RS rejects, no downgrade |
| M36 | Orders forwards `T_orders` to billing | Billing rejects unless token actually holds audience/policy |
| M37 | Token exchange issues properly scoped `T_billing` | Billing accepts only after its own validation |
| M38 | Spring has multiple `SecurityFilterChain`s | Right introspector/issuer policy invoked |
| M39 | `permitAll()` route receives malformed Bearer | Test filter behavior prior to authorization |
| M40 | Shared store outage + retry storm | RS creates no fake permissions; pools/queues bounded |

**Purpose of the matrix:** not merely to prove the AS has a shared store, but to prove **permission isolation and revocation observability across all Resource Servers**.

### Categorizing Tests by Boundary

1. **AS unit tests:** token state transitions, grant revocation policy, issuer/Client constraints.
2. **AS contract tests:** RFC 7662 `active`, caller authentication/metadata filtering, content type/TLS.
3. **RS integration tests:** Spring Bearer filter → introspector → validator → scope/object policy.
4. **Shared cache tests:** key isolation, TTL, invalidation, write ACLs/serialization.
5. **Multi-region fault tests:** replica lag, partitions, timeouts, failover consistency.
6. **Security tests:** wrong audience, cross-issuer/cross-tenant, DPoP/mTLS downgrade.

## 36. Spring Integration Tests: Must Send Bearer Tokens Through the Real Filter

Spring Security Test has the `opaqueToken()` post-processor to create an authenticated principal in MockMvc. It is useful for testing **route authorization**, yet **can bypass HTTP introspection and the shared store**. Therefore, **such a test must never be used alone to conclude cross-RS validation works**.

An integration flow should use an **AS test server/stub**:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP integration test
    participant O as orders-api Spring FilterChain
    participant A as Stub AS introspection
    participant P as Orders object policy
    T->>O: Authorization Bearer test-T1
    O->>A: POST /introspect + rs-orders credential
    A-->>O: active=true, aud=orders, scope=orders.read
    O->>P: Authentication + principal metadata
    P-->>T: Allow only if owner/tenant match
    T->>O: Bearer test-T2 (aud=billing)
    O->>A: POST /introspect + rs-orders credential
    A-->>O: active=true, aud=billing
    O-->>T: Reject wrong audience
```

Example **MockMvc test skeleton**:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class OrdersAudienceIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void noTokenForProtectedOrderIsUnauthorized() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized());
  }

  @Test
  void billingOnlyTokenMustBeRejected() throws Exception {
    // Test AS stub cho token này: active=true, aud=billing,
    // scope=orders.read, exp future, trusted issuer.
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer test-billing-only"))
        .andExpect(status().isUnauthorized());
  }
}
```

**This is a skeleton, not a standalone runnable class**. It requires `@SpringBootTest`/`@AutoConfigureMockMvc`, an AS HTTP test server/stub, configured introspection URI/secret, controller/service fixtures, and the `ResourceScopedOpaqueIntrospector` bean. The 401 expectation assumes the application's exception mapping treats wrong-audience tokens as invalid tokens; **verify the actual status/headers for your Spring version**.

### True “Same Token, Two RSs” Testing

Run **two applications/contexts** (orders and billing) with separate `rs-orders`/`rs-billing` credentials and distinct configured audiences. With the same raw token **`T_orders`**, the AS stub returns metadata/denial per caller:

```text
orders-api:
  T_orders -> active:true, aud=orders -> authentication có thể thành công.

billing-api:
  T_orders -> metadata restricted hoặc aud=orders -> authentication bị từ chối.
```

This is stronger evidence than a unit test calling `audienceIncludes(...)` directly. If the AS/RS requires **per-caller scoped `sub`**, tests must also confirm billing **does not receive orders-specific identity attributes**.

### Testing Revocation and Eventual Consistency

1. AS stub/state service returns `active:true` for T1; call orders to populate the positive cache.
2. AS commits `revoked_at` and emits an event on the test bus.
3. Test cache invalidation across orders/billing/regions.
4. Deliberately **delay/duplicate/reorder** events and simulate an older loader.
5. Measure the last accepted request; check against the SLO.
6. After TTL or invalidation, both RSs must reject T1 **if T1 was valid for both**, per AS revocation policy.

Never use production tokens to test token invalidation or load.

## 37. Case Study: Migrating Three APIs From a Shared Token DB to Centralized Introspection

A hypothetical enterprise evolved through three phases.

### Phase A — Reading a Shared Database Directly

```text
orders-api ----\
billing-api ----+---> token_db.tokens
inventory-api --/
```

Each RS had code looking up `token_lookup_hmac` and computing `isActive()` itself. Consequences:

- Orders checked `expires_at` but forgot `grant_revoked`.
- Billing checked status but forgot `aud`.
- Inventory queried a different replica, seeing revocations later.
- One compromised RS could read out-of-scope token metadata.
- Deploying AS migrations had to be synchronized across all three RSs.

An illustrative incident: the AS revoked grant G1, yet **orders only checked `revoked_at` on the token record**, ignoring grants. The token continued to be accepted by orders even though policy had invalidated the grant.

### Phase B — Deploying a Token-State Service and RFC 7662 Endpoint

The AS/token-validation layer owns the database and computes state centrally:

```text
Client                  -> orders-api
orders-api              -> AS /introspect (rs-orders)
AS                      -> token-state service
token-state service     -> authoritative DB
AS                      -> caller-scoped RFC 7662 response
orders-api              -> audience + scope + business checks
```

The AS issues each RS its own credential; RSs no longer have direct DB access. Divergent behaviors are unified under the **AS–RS contract**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-7c2",
  "exp": 1893456000
}
```

**Two-layer defense:** the AS returns metadata only to the right caller; orders still checks `aud=orders` itself. If wrong or a mandatory field is missing, the request is rejected.

### Phase C — Adding Per-RS Caches, Outbox, and SLOs

Hypothetical system:

| Metric | orders | billing | inventory |
| --- | ---: | ---: | ---: |
| Peak request rate | 700/s | 200/s | 100/s |
| Positive cache TTL | 2 s | 0 s | 5 s |
| Revoke propagation budget | 5 s | Near-online | 10 s |
| Resource audience | orders | billing | inventory |
| Example scope | `orders.read` | `billing.read` | `inventory.read` |

These numbers are for **design/estimation only**, not OAuth standards.

The AS has a **transactional outbox** for revocation events. Orders and inventory use caches; billing verifies online due to business sensitivity. During an AS outage:

- Orders/inventory may use **unexpired cache entries** per security policy, but never extend stale entries.
- Billing fails closed because no appropriate cached validation exists.
- No API grants access simply because a Client sends a previously seen token.

### Phase D — Testing Adverse Scenarios

1. **Orders token calls billing:** billing rejects.
2. **Grant revoked:** AS returns inactive; RSs stop accepting within budget.
3. **Replication lag:** AS regional introspection avoids returning positive responses from overly stale state per SLO.
4. **Lost events:** TTL caps maximum stale acceptance per threat model.
5. **Compromised RS:** no DB write permissions; AS caller metadata is scoped.
6. **AS overloaded:** bounded retries/bulkheads, never switching to unapproved raw DB access.
7. **DPoP/mTLS-bound token:** RS continues checking sender proof/cert, not just cached metadata.

### Case Study Conclusion

**Consolidating token state into a single store is not enough.** The value of the new architecture comes from **a single state-decision authority, a standard introspection contract, caller-specific access controls, and independent RS authorization**. Caching is a bounded optimization, not a replica of all AS authority.

## 38. Production Checklist and Runbooks for Shared Token Store Incidents

### 38.1. Pre-Release Design Checklist

| Question | Required Evidence |
| --- | --- |
| Where is authoritative token state located? | Clear AS/token-state service diagram and owner |
| Do any RSs still hold DB write credentials? | IAM/ACL denials, integration tests |
| Is there a real need to read a shared store directly? | Architecture decision record and threat model |
| Does AS introspection authenticate every caller? | RFC 7662 caller authentication tests |
| Do RS callers have distinct credentials? | Secret manager/config/revocation policy |
| Does the AS restrict metadata per resource? | Per-caller disclosure tests |
| Are issuer/audience checked per RS? | Wrong-resource token negative tests |
| Are scopes mapped accurately to `SCOPE_*`? | Route/method authorization tests |
| Are object-level ownership/tenant checks in place? | Cross-user/cross-tenant tests |
| Are `exp`/`nbf`/token kind/grant state checked? | AS state machine + RS contract tests |
| Can a refresh token be accepted as an access token? | Token type confusion negative test |
| Do opaque tokens have enough entropy, never stored raw? | AS issuance/HMAC storage controls |
| Do AS/RS cache keys use separate domains/secrets? | Key management/code review |
| Is any shared RS cache namespaced by issuer/resource? | Isolation tests |
| Is positive TTL ≤ exp and revocation budget? | Test Clock/Ticker, end-to-end measurements |
| Is AS revocation backed by reliable transaction/outbox? | DB transaction + event replay tests |
| Are duplicate/reordered/lost events handled? | Idempotence/reconciliation tests |
| Is the revoke-vs-cache-load race handled by design? | Generation/tombstone/fencing tests |
| Do AS replicas meet revocation consistency SLOs? | Multi-region fault injection |
| Does AS overload use bounded retries/bulkheads? | Load tests, 429/5xx tests |
| Does AS outage fail closed after TTL? | Expired cache + timeout test |
| Is DPoP/mTLS sender proof checked per request? | Binding/replay tests |
| Does service-to-service propagation enforce right audience? | Token exchange/delegation tests |
| Are raw tokens and introspection secrets kept out of logs? | Gateway/RS/AS/Redis/APM inspection |
| Are there alerts on revocation propagation and DB lag? | Dashboards, operational owner |
| Do schema migrations avoid breaking all RSs at once? | Contract/version tests |
| Do rollbacks avoid relaxing audience/revocation? | Deployment/runbook security sign-off |

A “PASS” on a checklist must be backed by **configuration, test, or measurement evidence**, not merely writing “OAuth 2.0 is used”.

### 38.2. Runbook: AS/Token-State Database Unavailable

**Step 1 — Identify the exact failure:**

1. Compare RS `introspection_timeout_total`, AS 5xx/429, DB lookup latency, pool wait, and replication lag.
2. Distinguish **genuine `active:false` tokens** from AS timeouts, HTTP caller 401/403, TLS, or DB failures.
3. Determine which resource(s)/region(s) are affected and whether a secret rotation or deployment occurred.
4. Check cache hit ratios without **dumping raw tokens or user metadata**.

**Step 2 — Protect the security boundary:**

5. Stay **fail closed** when fresh verified metadata is unavailable.
6. Use only **unexpired** positive cache entries within TTL/revocation budgets.
7. Do not temporarily grant individual RSs **direct shared DB read access** without an IAM/trust contract.
8. Do not drop audience, scope, issuer, or sender-proof checks to reduce 401/503 errors.
9. Never send tokens or RS client secrets to AS endpoints outside the allowlist.

**Step 3 — Restore availability:**

10. Have the AS team fix the database/replica/credential issue rather than merely raising read timeouts.
11. Cap concurrent introspection calls and use bounded retries to prevent thundering herds against the AS.
12. Fail over only to approved endpoints with sufficiently consistent state.
13. Add or tune caching only if security-reviewed, never raising TTLs beyond the revocation SLO.
14. Canary RS/AS and measure p99, AS QPS, 401/403/503, and memory/pool saturation.

**Step 4 — Post-incident verification:**

15. Measure **revoke commit → last accepted request** across all RSs.
16. Audit lost/duplicated/raced invalidation events during the outage.
17. Check whether newly issued valid user tokens suffered false negatives due to replica lag.
18. Verify logs/APM/support bundles did not accidentally capture raw tokens, Basic secrets, or PII.
19. Update the AS–RS contract, capacity plan, and regression tests.

### 38.3. Runbook: Suspected Compromise of a Resource Server

Suppose `orders-api` is compromised:

1. Isolate the workload and revoke the **`rs-orders` introspection caller credential**.
2. Investigate whether the attacker gained **read-only introspection metadata**, **cache read/write**, or **direct DB access**.
3. Do not automatically revoke every Client access token if evidence indicates only a caller credential leak; assess **actual token exposure** and AS policy.
4. If raw tokens were exposed, consider revoking affected tokens/grants at the AS.
5. If a shared cache was tampered with, invalidate its namespace and review integrity policies; all RSs may need to re-introspect.
6. Ensure `rs-orders` credentials cannot query billing metadata; re-test AS caller scoping.
7. Identify affected users/tenants from metadata and business logs per retention/privacy procedures.
8. After recovery, review **least privilege** design so no single RS can alter system-wide token state.

## 39. Common Misconceptions About Sharing a Token Store

1. **“Multiple RSs must share the same token database.”** No: AS introspection is the standard contract and is usually more appropriate.
2. **“Every RS reading the token DB is an Authorization Server.”** False: roles and authorities differ.
3. **“`active:true` means the token works for every API.”** No: audience/resource and scope must still be checked.
4. **“Same issuer means same permissions.”** No: issuer only identifies the trust domain.
5. **“`scope=orders.read` grants access to read billing.”** No: scopes and audiences are separate.
6. **“A token works at every RS because state sits in the same Redis.”** False: storage locality does not govern authorization.
7. **“Audience is always a required RFC 7662 field.”** No: optional in the RFC, though an AS–RS contract can require it.
8. **“The RS should fill in audience itself if the AS omits it.”** False: opens token substitution risks.
9. **“`token_type_hint` proves a token is an access token.”** False: it is only a hint to the AS.
10. **“Using a shared DB means no need to check revoked grants.”** False: active is a function of multiple conditions.
11. **“No `revoked_at` means active.”** False: `exp`, `nbf`, token type, and policy also apply.
12. **“`SELECT`-only DB access carries no disclosure risk.”** False: token metadata and PII are still sensitive.
13. **“A shared token store gives every RS the same SecurityContext.”** No: each RS authenticates requests independently.
14. **“Same `sub` across two issuers means the same person.”** No: namespaces differ.
15. **“`client_id` is always the user principal.”** No: that is the OAuth Client identity.
16. **“Multi-audience tokens do not increase risk.”** False: they widen abuse scope if stolen.
17. **“Forwarding raw `T_orders` to billing is default SSO.”** No: audience and delegation policies must still pass.
18. **“Token exchange exists automatically because the AS supports OAuth.”** No: it requires RFC 8693 implementation and trust policies.
19. **“An AS caller Basic credential is the same as a Client bearer access token.”** No: two different roles and credentials.
20. **“The AS returning `active:false` in one context proves every RS sees the same metadata.”** No: the AS may apply caller-specific policies and caching.
21. **“Shared Redis is an authoritative token store just because all RSs use it.”** No: it may only be a cache snapshot.
22. **“Caching `active:true` indefinitely makes AS outages harmless.”** False: breaks expiry and revocation.
23. **“Each RS picking an arbitrary TTL does not affect security.”** False: a revocation SLO is required.
24. **“Revoke events on Kafka guarantee immediate rejection by RSs.”** No: event lag and loader races must be handled.
25. **“Deleting a cache entry is enough to prevent all races.”** No: an in-flight load can write a stale entry back.
26. **“Raw tokens in revoke events are safe on an internal bus.”** False: event buses, backups, and logs have many leak surfaces.
27. **“HMAC token lookup lets an RS grant access without asking the AS.”** No: a hash proves neither active status nor permissions.
28. **“An HMAC cache key protects the cache value from tampering.”** No: write ACLs and integrity controls are required.
29. **“AS replication lag only causes slowness, unrelated to revocation.”** False: it can return stale active states.
30. **“A read timeout means the token is inactive.”** No: it means verification is unavailable.
31. **“Having Clients retry refreshes continuously on 503 helps the system recover faster.”** It can trigger retry/rotation storms.
32. **“DPoP/mTLS proof only needs to be checked once by the AS.”** No: the RS verifies sender binding per request.
33. **“The `RS→AS` certificate can serve as the `Client→RS` certificate.”** False: those are separate TLS channels.
34. **“Spring automatically checks audience from application-defined YAML.”** No: a policy validator/AS contract is required.
35. **“MockMvc `opaqueToken()` proves the AS token store works.”** No: mock principals can bypass introspection.
36. **“When the AS fails, temporarily letting RSs read the database directly is safe.”** Not without a prior trust/IAM/schema/consistency design.
37. **“Having a token with the right scope is enough to view another user's order.”** False: object-level authorization is required.
38. **“One compromised RS must necessarily expose all token state.”** Not when least privilege and isolation are properly enforced.

## 40. Self-Check Questions, Design Exercise, and Takeaways

### 40.1. Theory Questions

1. What is a **token store** in an OAuth opaque-token architecture, and which component owns its state?
2. Distinguish **AS authoritative token store**, **RS introspection cache**, and **shared Redis cache**.
3. Why should multiple RSs not be allowed by default to read the same token DB directly?
4. Which backend details does RFC 7662 hide from the RS?
5. How do `active` and `aud` differ in an introspection response?
6. Why must a token with `aud=orders` not be accepted on billing even if active?
7. When can a multi-audience token be valid, and what is the blast-radius risk?
8. How does RFC 8707 help reduce token audience confusion?
9. Which API-to-API problem does RFC 8693 token exchange solve?
10. Why does `scope` not replace permissions on a specific order or invoice?
11. What does authenticating/authorizing the RS introspection caller at the AS protect?
12. If the AS omits `aud` and the RS contract requires it, what should be done?
13. When the AS reports `active:true`, does the RS still need to check `exp`/`iss`?
14. In what ways can an RS querying the DB directly and checking only `revoked_at IS NULL` be wrong?
15. How does the AS's HMAC lookup digest differ from an RS's HMAC cache fingerprint?
16. Why can a cache key based on `sub` mix permissions of two access tokens?
17. How does revoking a single access token differ from revoking an entire grant?
18. Which failure mode does a transactional outbox solve when emitting invalidation events?
19. Why should raw bearer tokens not be placed on an event bus for RSs to compute cache hashes?
20. If an RS only stores HMAC fingerprints, what mapping mechanism is needed for events containing a token record ID?
21. What race can occur if a cache loader writes `active:true` after a revoke event?
22. How are positive TTL and the revocation propagation SLO related?
23. What causes multiple RSs to observe inconsistent token states despite sharing a logical database?
24. How does AS replica lag affect **newly issued tokens** and **newly revoked tokens** in opposite directions?
25. When the AS times out and the RS cache has expired, why must `active:true` not be returned?
26. Why should `active:false` not count as an AS circuit-breaker error?
27. How must service principals and user principals be distinguished in a multi-RS setup?
28. Spring Security's `SecurityFilterChain` guards scopes; what do the introspector and business policies check?
29. Why does `app.security.expected-audience` have no effect unless wired into a validator?
30. In DPoP, why is an `htu` from an orders proof not implicitly valid at billing?
31. In mTLS, which certificate must be used to verify a sender-bound token at the RS?
32. Why is the `opaqueToken()` test helper insufficient to prove shared-store validation?
33. If billing disallows positive caching, what availability trade-off must be accepted?
34. When an RS is compromised, which ACLs prevent the attacker from modifying system-wide token state?
35. What must be measured to prove the revocation SLO across all Resource Servers?

### 40.2. Practical Exercise: Designing a Three–Resource-Server System

Given the system:

```text
Authorization Server: https://auth.example.test
Resource Servers: orders-api, billing-api, inventory-api
Token format: opaque access token ngẫu nhiên, AS lưu token state
OAuth Clients: shop-mobile, admin-console, inventory-batch
Orders: GET /api/orders/{id}, scope orders.read, owner/tenant policy
Billing: GET /api/invoices/{id}, scope billing.read
Inventory: GET /api/stock/{sku}, scope inventory.read
Regions: 2
Orders cache TTL max: 2 giây
Billing cache TTL: 0 giây
Inventory cache TTL max: 5 giây
```

Carry out the following:

1. Draw a **trust-boundaries diagram** covering Client→RS→AS→shared token store and per-RS caches.
2. Design a **token-state schema** with token lookup HMAC, client, issuer, audience, scopes, exp, revoked state, and grant relationship.
3. Write an **AS–RS introspection contract** for orders/billing/inventory, including caller credentials and metadata disclosure.
4. Illustrate two `active:true` responses with **different audiences/scopes**.
5. Configure three Spring Resource Servers with **separate introspection callers**, and a decorator enforcing `issuer/audience`.
6. Explain why `T_orders` must be rejected by billing, even when the AS returns `active:true`.
7. Design a **service-to-service** approach that avoids forwarding wrong-audience tokens (service credentials/token exchange).
8. Define TTL/cache keys using **token + trusted issuer + resource + policy version**, without using `sub`.
9. Design **revoke transaction + outbox + event consumer** handling duplicates/reordering/load races.
10. Write fault scenarios for **AS timeout, replica lag, and region failover**, classifying 401/403/503 per contract.
11. Build a **negative test matrix** for wrong audience, cross-tenant, revoked token, wrong caller credential, cache poisoning, and sender-binding downgrade.
12. Create a production checklist for **IAM, TLS, key rotation, cache expiry, observability, and incident response**.

**Passing criteria:** There is **one authoritative source of token state**, yet each RS **receives only metadata and permissions allowed for its own resource**; raw access tokens are never used as public database/cache keys or message bus payloads; every request checks **active, trusted issuer, audience, scope, expiration, sender proof if applicable, and object-level authorization**. Caching and replication mechanisms have a **measurable revocation staleness budget**, timeouts/outages **fail closed**, and one compromised RS **has no permission to modify system-wide token state**.

**Takeaways:** When **multiple Resource Servers use opaque access tokens**, “**sharing the token store**” should be understood as **sharing a token-state source controlled by the Authorization Server**, not letting every RS read/write the database directly by default. The common, safe approach is for each **RS to call RFC 7662 token introspection with its own caller identity**, with the AS authenticating/authorizing the caller and scoping metadata, while each RS verifies **issuer, audience, scope, expiration, principal type, sender-binding, and object-level permissions**. **Per-token, trust-context introspection caching** may be used with a TTL bounded by `exp`/revocation budget, yet **a hashed cache key does not prove a token is active, invalidation events do not guarantee instant effect, and AS outages do not permit fail-open behavior**. For a reliable distributed architecture, **grant/revocation state, transaction/outbox, replica consistency, cache invalidation, key management, least privilege, and negative tests** must be designed as a unified system.
