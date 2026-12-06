# Checking Access Rights at the Cache Usage Boundary

## 1. Core Problem: A Cache Hit Does Not Prove the Caller Still Has Permission

Suppose an organization invoice management application exposes:

```http
GET /api/invoices/INV-42
Authorization: Bearer <access-token>
```

Initially, employee A in organization X holds permission to read invoice `INV-42`. The application checks permissions, loads the data from the database, and writes it to Redis. Afterward:

1. Employee A's invoice-reading permission is revoked.
2. Employee B in organization Y guesses the same invoice ID or replays an old link.
3. Redis still holds a copy of the invoice before TTL expiration.
4. A `@Cacheable` method immediately returns the DTO from Redis, **skipping the permission check inside the method body**.

If the response is returned to A or B without validating their respective permissions, the cache has become an **authorization bypass**. This failure is far more severe than a cache miss or slightly stale data: it is an inter-user or inter-organization data leak.

> **Core principle:** Access rights must be evaluated at the **data usage boundary** for every request, including **cache hits, cache misses, stale fallbacks, origin fallbacks, background refreshes, and internal access paths**. Caching only optimizes data retrieval; it never grants permission to use the data.

This topic belongs to the **Security** chapter of the **DATA_CACHING** module: designing caches to cut latency and data-source load while governing correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching; applying Caffeine, Redis, and Spring Cache; and measuring operational effectiveness. Here, **correct data** includes *the right authorized viewer*, not just *the right version within TTL*.

After this lesson, you should be able to:

1. Distinguish **authentication**, **authorization**, **tenant isolation**, **object-level authorization**, and **field-level disclosure** when caching.
2. Identify the proper **authorization boundary** before returning responses so `@Cacheable` never skips permission checks.
3. Design cache keys and entries carrying complete tenant/scope/variant context **without treating keys as an authorization mechanism**.
4. Separate **reusable cached data** from **decisions about whether the caller may use it**.
5. Explain the risks of **revoked permissions**, delayed invalidation events, multi-tier caches, and stale-if-error.
6. Apply Spring Security, Caffeine, Redis, Spring Cache, and HTTP caching aligned with privacy policies.
7. Test both **hit and miss** paths across multiple tenants/roles, recent permission changes, cache outages, and response races.
8. Build monitoring and runbooks to detect, contain, isolate, and recover when a cache leaks data.

## 2. Threat Model: Who Is the User, and Which Data Is Sensitive?

Before choosing a TTL or cache manager, answer four questions:

- **Subject:** who is calling? User/service account, tenant, roles, permissions, session state, and relevant attributes?
- **Resource:** which data? Invoice, order, profile, custom pricing, audit log, report, or query result set?
- **Action:** list, detail read, file download, export, edit, delete, or approve?
- **Context:** tenant, workspace, project, region, current membership, ABAC policies, effective time window, and intended purpose?

```text
authorize(subject, action, resource, context)
    -> ALLOW or DENY per effective policy
```

This is a conceptual model; real systems may require conditional decisions, masking, approvals, or auditing. Crucially, **the same resource does not mean every subject holds the same permissions**.

### 2.1. Per-Object Permission Examples

| Caller | Organization | Resource | Can Read? | Reason |
| --- | --- | --- | --- | --- |
| A | X | Invoice X/42 | Yes | Granted invoice permission |
| B | X | Invoice X/42 | Maybe | Depends on specific role/membership |
| C | Y | Invoice X/42 | No | Different tenant |
| A after revocation | X | Invoice X/42 | No | Policy changed |
| System admin | Multi-tenant | Invoice X/42 | Per policy | Admins do not automatically view PII |
| Reporting worker | X | Invoice X/42 | Possibly field-limited | Service principal and purpose |

If the cached value holds the exact invoice yet is returned to an **unauthorized** person, the result is still **critically wrong**.

### 2.2. Caches Are Not Trust Boundaries

Redis uses ACLs/TLS to secure **service-to-Redis connections**; Caffeine holds data in JVM memory; CDNs apply HTTP response caching policies. None of these **replace final caller access control** on individual objects. An application server authorized to read all of Redis must still check the caller before disclosing data.

### 2.3. A Cache Is a Copy to Protect, Not the Policy Authority

Cached output may be valid when stored, yet afterward:

- The resource changes owner.
- User permissions are revoked.
- Membership/role is downgraded.
- Data is deleted or hidden for legal/business reasons.
- Schema changes make a new field sensitive.

**Data freshness and authorization freshness are two independent axes.** A Redis entry still within TTL does not prove the ACL is intact.

## 3. Boundaries That Must Be Checked

A multi-tier read flow:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authenticate principal"]
    B --> C["Derive trusted tenant/scope"]
    C --> D["Authorize action/resource"]
    D -->|DENY| X["403 / 404 per policy; disclose no body"]
    D -->|ALLOW| E["Read Caffeine L1 / Redis L2 / source"]
    E --> F["Validate snapshot tenant/schema/revision"]
    F -->|Invalid| G["Reject / fetch authoritative data"]
    F -->|Valid| H["Apply field-level redaction/projection"]
    H --> I["Final response policy / no-store if sensitive"]
    G --> H
```

**The diagram is a mental model**, not always a strict linear order. If a service must know an invoice's owner to authorize, it may read **trusted metadata** first to decide, while never returning the full body before authorization completes.

### 3.1. Boundary 1 — Input Authentication

Resolve the principal from verified credentials, never trusting client-supplied fields:

```http
GET /api/invoices/INV-42
X-Tenant-Id: tenant-X
X-Role: ADMIN
```

Clients can alter `X-Tenant-Id` or `X-Role`. If used, the gateway/service must authenticate and sign/guarantee their origin, or derive scopes from verified access tokens/sessions. **Never treat a raw header as a permission source merely because it also appears in the cache key.**

### 3.2. Boundary 2 — Authorize Action and Resource

`GET /invoices/42` and `POST /invoices/42/approve` may require distinct permissions. A cached DTO containing `status=APPROVABLE` does not prove the caller may approve. **A read hit must never grant write permissions.**

### 3.3. Boundary 3 — Validate Retrieved Content

Even when the policy engine lets the user view an invoice of a known ID, the cached value must still be checked:

```text
snapshot.tenantId == authenticatedTenantId
snapshot.resourceId == requestedResourceId
snapshot.schemaVersion in supported set
snapshot.dataRevision >= requiredMinRevision (if applicable)
snapshot not revoked/removed per known generation
```

This is **defense in depth**, not a replacement for authorization. The tenant check catches cache-key bugs before exposing organization Y's invoice to X.

### 3.4. Boundary 4 — Filter Fields Before Use

An object might contain:

```json
{
  "invoiceId": "INV-42",
  "total": "1200000",
  "customerName": "Nguyen Van A",
  "bankAccount": "****1234",
  "internalFraudScore": 82
}
```

A user permitted to read an invoice **is not automatically permitted to read `internalFraudScore`**. Caching the raw entity may optimize broadly, yet responses must apply **projection/redaction per permissions at return time**; avoid caching a DTO holding sensitive fields under a key shared with other viewers.

## 4. Three Cache Architectures and Their Risk Profiles

| Approach | Data Stored | Where Permission Checks Are Needed | Risks |
| --- | --- | --- | --- |
| **Shared entity/data snapshot cache** | Raw snapshot by tenant/resource | Every time before use, plus redaction before response | Leaks raw data if boundary is bypassed |
| **Viewer-specific response cache** | Personalized response | Every serve and exact scope; revocation must invalidate | Key missing user/role, stale permissions |
| **Authorization decision cache** | `ALLOW/DENY` for subject/action/resource/context | Decision itself needs TTL/revocation/version management | Revoked permissions stay alive as cached ALLOW |

All three can coexist, each with a **different invalidation owner**. For example, `CustomerUpdated` invalidates data snapshots, whereas `MembershipRevoked` invalidates permission decisions and any responses rendered under old permissions.

### 4.1. Viewer-Neutral Data Cache

If an invoice is an immutable snapshot by tenant+ID, state can reside in shared L2. **Every request** authenticates the subject and evaluates read permissions before returning. Omitting viewer IDs from data entries is safe when the authorization boundary always executes and tenant isolation holds.

### 4.2. Viewer-Specific Caching Is Not Inherently Safe

A key `userId:invoiceId` separates users A and B, yet if A loses permissions, the entry remains. **Adding user to the key does not handle revocation**; you still need boundary checks, authorization versions, invalidation, or business-accepted bounded permission lifetimes.

### 4.3. Permission Caching Is a Policy Decision

Short-term `ALLOW` caching is viable when business policy accepts bounded revocation lag. For secrets, high privileges, or session revocations requiring instant effect, failing open on stale cached permissions is unacceptable. **Permission revocation latency is a security SLO**, not whatever Redis TTL feels convenient.

## 5. Cache Keys: Sufficient Context Without Being Treated as Auth

A key lacking tenant:

```text
invoice:INV-42
```

lets two tenants sharing ID `INV-42` collide. A properly scoped key:

```text
invoiceSnapshot:v3:<tenantKey>:<invoiceKey>
```

Still, **the right key does not prove the caller has permission**. Authz must use a trusted principal; keys select entries and prevent collisions, rather than acting like passwords.

### 5.1. Key Dimensions Often Needed

| Dimension | When Needed? | If Missing |
| --- | --- | --- |
| Tenant/workspace | Multi-tenant, overlapping resource IDs | Cross-tenant mix |
| Resource ID/type | Multiple record types or overlapping IDs | Wrong object read |
| Locale/currency | Body/representation changes | Wrong variant |
| Viewer/permission scope | Personalized responses | Mixes differently redacted data |
| Policy revision | Caching authorization decisions | Revoked ALLOW stays valid on old key |
| Data schema/epoch | Deploys changing serializers and display rules | Bad deserialization, sensitive field leaks |
| Allowed field set | Field-level responses vary by permission | Discloses forbidden fields |

**Do not stuff every dimension into every key**: high-cardinality user/role keys explode memory. Truly public responses need no `userId`. For sensitive data, consider **not caching personalized responses** and instead caching data snapshots projected per request.

### 5.2. Canonical Encoding, Collisions, and Hashing

Concatenating `tenant + ":" + resourceId` can collide when inputs contain the separator; use canonical typed keys or length-prefixed serializers and validate inputs. Never put raw tokens, passwords, secrets, cookies, or emails into Redis keys. Redis keys appear in logs, metrics, backups, admin UIs, and traces; even hashed IDs require evaluating brute-force/recovery risks over small input spaces.

### 5.3. Namespaces Do Not Replace Authorization

A Redis key prefix `tenant-A:...` does not guarantee only tenant A can read if all requests run through one app with shared Redis connections. Redis ACLs can restrict service credentials by key pattern, yet **the service must still authorize each user/resource**.

## 6. Authentication, Authorization, and Data Freshness: Three Separate Clocks

A system can have three clocks:

```text
dataRevision         = 100; source updatedAt t0
membershipRevision   = 51; role changed at t1
accessToken.validTo  = t2
```

Even when cached `dataRevision` 100 is fresh, `membershipRevision` 51 may have already removed the user from the workspace. Conversely, a non-expired token does not mean its permissions remain unrevoked if the system supports instant revocation.

### 6.1. Value TTL Is Not Permission TTL

```text
Invoice DTO TTL      = 10 minutes
Authorization cache  = 15 seconds per policy
Token lifetime       = 30 minutes
Resource retention   = multiple years
```

These are four **different lifecycles**. Do not infer a user retains permissions for 10 minutes merely because the invoice is cached for 10 minutes. Even a 15-second authorization TTL creates a **stale ALLOW window**; whether that is acceptable is a security-owner decision.

### 6.2. Permissions Can Change Outside the Resource Database

Permissions come from IAM/IdP/role services, whereas invoices live in the app database. An `InvoiceUpdated` event does not guarantee IAM policies stayed unchanged; a `RoleRevoked` event does not automatically evict Hibernate's invoice entity cache. Identify the **authoritative permission source** and separate invalidation paths.

## 7. Spring Cache: Why Checks Inside Cached Methods Get Skipped

**Unsafe** example:

```java
@Cacheable(cacheNames = "invoiceDto", key = "#invoiceId")
public InvoiceView getInvoice(String invoiceId) {
    accessPolicy.assertCanRead(currentUser(), invoiceId);
    return invoiceRepository.loadView(invoiceId);
}
```

In Spring Cache's standard proxy mode:

- **Miss:** the interceptor invokes the method body; `assertCanRead` runs.
- **Hit:** the interceptor returns the cached value directly; **the method body does not run**.

After revocation, cached results continue being served unless another boundary enforces authorization.

**Do not "fix" this merely by adding `@PreAuthorize` onto the same method and assuming interceptor ordering is always right.** Spring Security and Spring Cache both use AOP advisors; order, proxy type, method-security config, and call patterns all matter. You can configure and test explicit ordering, yet a safer design **moves the permission boundary outside the cached method** and tests both hits and misses.

### 7.1. Using `@PreAuthorize` Properly

`@PreAuthorize` is useful for blocking at service boundaries, provided expressions evaluate **real principals and resources**. Writing `hasRole('USER')` alone does not verify the specific user may read `INV-42`.

### 7.2. Self-Invocation

In standard proxy mode, calling `this.getInvoice()` inside the same bean bypasses Spring Cache and Security interceptors. Any proxy-dependent design needs integration tests over real call paths; **never trust a unit test instantiating the service with `new`** as proof annotations work.

## 8. Spring Security: Separating Boundary Service and Cache Loader

Illustrative design:

```mermaid
flowchart TD
    A["Controller (authenticated)"] --> B["InvoiceAccessService"]
    B --> C["AccessPolicy.requireCanRead(viewer, id)"]
    C -->|DENY| X["AccessDeniedException / response policy"]
    C -->|ALLOW| D["InvoiceSnapshotReader (cacheable)"]
    D --> E["Redis/Caffeine/DB"]
    E --> F["Validate tenant/resource/schema"]
    F -->|Pass| G["Project allowed fields for viewer"]
    G --> H["Return response"]
```

Here **the public boundary service is not cached**. The loader only retrieves data and makes no user permission decisions.

### 8.1. Immutable Data Types

```java
import java.math.BigDecimal;
import java.util.UUID;

public record InvoiceSnapshot(
    UUID invoiceId,
    String tenantId,
    String ownerId,
    long dataRevision,
    BigDecimal amount,
    String customerName,
    String internalMemo
) {}

public record InvoicePublicView(
    UUID invoiceId,
    BigDecimal amount,
    String customerName
) {}
```

`InvoiceSnapshot` holds sensitive `internalMemo`, while `InvoicePublicView` omits it.

### 8.2. Cached Loader Without Side Effects

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class InvoiceSnapshotReader {
    private final InvoiceRepository repository;

    public InvoiceSnapshotReader(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "invoiceSnapshotV3",
        keyGenerator = "invoiceKeyGenerator",
        unless = "#result == null"
    )
    public InvoiceSnapshot load(String tenantId, UUID invoiceId) {
        return repository.loadSnapshot(tenantId, invoiceId);
    }
}
```

`InvoiceRepository` and `invoiceKeyGenerator` must be defined; the key generator needs a canonical type-safe key from `tenantId`/`invoiceId`. Here the repository **also filters tenant in SQL/queries**, not just at response time. Hibernate/Redis providers, TTL, serialization, and error handling must be configured separately.

### 8.3. Boundary Always Authorizes Before Serving

```java
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;

@Service
public class InvoiceAccessService {
    private final AccessPolicy accessPolicy;
    private final InvoiceSnapshotReader snapshotReader;

    public InvoiceAccessService(
            AccessPolicy accessPolicy,
            InvoiceSnapshotReader snapshotReader) {
        this.accessPolicy = accessPolicy;
        this.snapshotReader = snapshotReader;
    }

    // Do not place @Cacheable on this boundary.
    public InvoicePublicView view(
            AuthenticatedViewer viewer, UUID invoiceId) {
        String tenantId = viewer.tenantId();
        accessPolicy.requireCanReadInvoice(viewer, invoiceId);

        InvoiceSnapshot value = snapshotReader.load(
            tenantId, invoiceId);

        if (value == null ||
            !value.tenantId().equals(tenantId) ||
            !value.invoiceId().equals(invoiceId)) {
            // Distinguish not-found from cache corruption in real code.
            throw new AccessDeniedException(
                "Resource is not available");
        }

        // Never expose raw cached entity externally.
        return new InvoicePublicView(
            value.invoiceId(), value.amount(), value.customerName());
    }
}
```

`AccessPolicy` and `AuthenticatedViewer` are illustrative domain types. `viewer` must come from an authenticated Spring Security principal at the controller/adapter, **never letting clients construct arbitrary `tenantId`/roles**. The snippet omits per-viewer field policy checks, auditing, and race/revocation semantics; it demonstrates separation of concerns rather than a full production implementation.

### 8.4. Is One Check Before Cache Enough?

If `AccessPolicy` needs the resource owner/status, it can read metadata through a dedicated path first; **never treat a potentially stale data snapshot as sole proof of permissions** when ownership can change. Furthermore, between `requireCanReadInvoice` and sending response bytes, a revocation event can occur. Flows requiring instant revocation must address **TOCTOU** via revisions/leases/coordination rather than merely placing two Java lines back to back.

## 9. Where to Authorize When Reading Data Is Needed to Know the Owner

A resource-level policy often needs:

```text
Invoice.ownerId
Invoice.tenantId
Invoice.classification
Invoice.status
Invoice.sharedWithTeams
```

There are at least two models:

**Model A — Independent policy lookup:** query authoritative ACL/ownership metadata, decide permissions, then read cached body and verify tenant/resource.

**Model B — Read snapshot first inside a trusted boundary:** load data to supply metadata for authorization; **never return or log sensitive fields to the caller yet**; evaluate policy against valid metadata and project the response only upon ALLOW.

Model B saves a roundtrip **yet is unsafe when owner/classification in the snapshot may be stale**. You need dedicated policy freshness, version/`minRevision` checks, or authoritative metadata. The choice depends on revocation requirements; no single fixed order fits every resource type.

### 9.1. Avoiding "Need Permission to Read Metadata to Check Permission" Loops

A *privileged internal read* can fetch minimal metadata solely for policy evaluation; it does not authorize returning the full body. Restrict fetched fields, audit usage, protect service identity, and guard resource-scope resolution so information never leaks via errors, status codes, or timing.

### 9.2. Non-Existent vs. Unauthorized Resources and Existence Leaks

An API may return `403` or `404` for forbidden resources per its **threat model**, hiding whether an invoice ID exists. Internal logs/monitoring still need exact reasons. Never return detailed messages like "Invoice belongs to tenant Y" to unauthorized callers.

## 10. Securing Every Path: Cache Miss, Hit, Stale, and Error Fallback

| Path | Threat | Mandatory Check |
| --- | --- | --- |
| **Cache miss** | Origin query omits tenant filter | Proper authorization and query predicates |
| **Cache hit** | Method body skipped, permissions unchecked | Boundary check on every request |
| **Stale fallback** | Permissions/owner changed during origin outage | Never use stale ALLOW if revocation contract forbids |
| **Negative cache** | Cached DENY/NOT_FOUND wrong scope | Accurate user/resource/action/tenant/version |
| **Background refresh** | Loader holds broad service credentials and logs/writes wrong scope | Least privilege, trusted key, never auto-grant caller permissions |
| **Batch/export** | Checked list yet items cross tenants | Authorize per item or guaranteed policy-filtered query |
| **Async response/download** | Permissions revoked between prep and stream | Revalidation/lease policy matching sensitivity |
| **WebSocket/event subscription** | Authorized at subscribe time, revoked later | Reauthorize/close subscriptions appropriately |

### 10.1. Origin Errors Must Never Elevate Permissions

```text
If policy service is unavailable:
    do not silently convert "UNKNOWN" into "ALLOW".
```

For sensitive data, without a valid authorization decision, **fail closed** (return no content). Returning `503` when unable to verify differs from asserting `403` denial; choose HTTP status codes per contract so clients are not misled and internals do not leak.

### 10.2. Security-Critical Does Not Mean Turning Off All Caching

You can cache **data** while checking permissions at the boundary using an optimized ACL source. Bypassing cache when simpler/safer is valid, yet the objective is **provable correctness under real load**, not banning caches simply because data sounds sensitive.

## 11. Permission Revocation: Unexpired Cache Does Not Mean Safe

Example:

```text
t0  User A is allowed to read Invoice I.
t1  Authorization service caches decision ALLOW, TTL 5 minutes.
t2  Admin removes A's membership; DB ACL commits revision 52.
t3  A's request hits cached ALLOW revision 51.
t4  App returns cached Invoice I despite revoked access.
```

This is an **authorization freshness** failure. Even if the invoice body is brand new, the stale cached ALLOW grants improper access.

### 11.1. Define Permission Revocation Objectives

| Permission Type | Candidate Revocation Target | Architectural Implication |
| --- | --- | --- |
| View public catalog | No per-user ACL, publicly cacheable | Public-cache rules may suffice |
| Internal workspace membership | Short bounded lag if business-approved | Short ACL cache TTL + invalidation/version |
| Download PII documents | May require near-immediate | Revalidate current policy, never fail-open on IAM outage |
| High-privilege API key/admin role | Usually demands immediate block per contract | Reliable revocation/token introspection/epoch |
| 10-minute share link | Bounded capability with explicit scope | Never extended by response/URL caches |

"Immediate" in distributed systems must specify **from which commit point and within what lag bound**, including during network partitions. If guarantees cannot hold across partitions, choose fail-closed semantics or explicitly document the consistency bound.

### 11.2. Post-Commit Events Do Not Give Instant Consistency

A `MembershipRevoked` event emitted after commit can be delayed, duplicated, or dropped over non-durable pub/sub. If strong read-after-revoke is required:

- Readers verify policy versions against an appropriate authority, or
- Use short-lived epoch/lease/authorization tokens with explicit validity bounds, or
- Refuse to serve sensitive data while current permissions cannot be verified.

Adding more Redis Pub/Sub subscribers does not fix revoked permissions on an offline pod.

### 11.3. Revocation Epochs and Policy Revisions

One design attaches:

```text
policyKey:
  tenantId / subjectId / resourceGroup / action

cachedDecision:
  decision = ALLOW
  policyRevision = 51
  evaluatedAt = t1
  validUntil = t1 + approvedPermissionTtl
```

When revocation commits revision 52, a reader **knowing `floor=52`** rejects revision-51 decisions. However, if the floor lives only in a Redis key that can vanish during failover, do not claim an absolute guarantee. You need an authoritative revision source, durable event replay, or fail-closed policy.

## 12. How to Cache ALLOW/DENY Decisions Properly

Parameters of a decision may include:

```text
subjectId
tenantId
action
resourceId or resource group
policyRevision / membershipEpoch
context (classification, team, purpose, time window...)
```

Never cache `isAllowed(userId)` and reuse it across actions/resources. Invoice `READ` differs from `EXPORT` or `APPROVE`; team memberships vary across workspaces.

### 12.1. Positive Cache vs. Negative Cache

| Cached Decision | Staleness Risk | Policy Direction |
| --- | --- | --- |
| `ALLOW` | Data leak after revocation | Extreme caution, bounded TTL and versioning |
| `DENY` | Newly granted user stays blocked | Small lag may be tolerable per UX and policy |
| `UNKNOWN` from IAM timeout | Treating as ALLOW leaks data | Never convert timeout to ALLOW; fail closed |

`ALLOW` TTLs often must be shorter than `DENY` TTLs, or zero for sensitive privileges. Never size TTLs for hit rate instead of **maximum permissible revocation lag**.

### 12.2. Beware `null`, Exceptions, and Fallbacks

If the policy service times out and returns `null`, a flawed handler might read `null` as "no policy override, default allow". Use an explicit result type:

```java
enum AuthorizationDecision {
    ALLOW,
    DENY,
    INDETERMINATE
}
```

`INDETERMINATE` is not ALLOW; it means permissions cannot be proven right now. For protected resources, never serve the body. Whether to return 403 or 503 follows your contract, **never 200**.

### 12.3. Do Not Let Permissions and Data Share One Default TTL

If `invoiceSnapshotV3` has 10-minute retention while `aclDecisionV2` demands 2-second freshness, configure independent region policies. Avoid a single `RedisCacheManager` default 10-minute TTL while forgetting to override the authorization region. If required revocation times cannot be enforced, **bypass the permission cache**.

## 13. Caffeine L1 and Redis L2: Data Sync Does Not Mean Permission Sync

```mermaid
flowchart TD
    A["Request reaches Pod B"] --> P["Security boundary"]
    P --> ACL["Authoritative ACL / policy decision"]
    P --> L1["Caffeine L1: invoice snapshot"]
    L1 -->|miss| L2["Redis L2: invoice snapshot"]
    L2 -->|miss| DB["Invoice DB"]
    W["Admin revokes membership"] --> AD["ACL DB COMMIT revision 52"]
    AD --> EV["Outbox event: MembershipRevoked"]
    EV -. "Invalidate policy decisions" .-> ACL
    EV -. "Maybe invalidate rendered response" .-> L1
    EV -. "Maybe invalidate rendered response" .-> L2
```

Distinctions to keep clear:

- **Data snapshot:** may not need deletion when membership changes if the read boundary always authorizes.
- **Cached ALLOW/decision:** must be invalidated or rejected when policy changes.
- **Rendered personalized response:** may need invalidation because it holds fields chosen under old roles.
- **CDN/browser cache:** separate semantics, state, and invalidation; origin invalidation does not purge client/edge copies.

### 13.1. Why Deleting Redis Is Not Enough

If Pod B holds Caffeine L1 `invoice:tenant-X:I`, deleting Redis L2 does not clear Pod B's heap. L1 needs TTL/revision guards or durable invalidation/generation updates. If Pod B was offline and missed events, it must catch up on reconnect or **refuse cached decisions** beyond verified conditions.

### 13.2. Why Clearing Data Caches on ACL Changes Can Be Overbroad

One membership revocation can affect millions of resources; wiping the entire invoice state cache overloads the DB without solving the bug if `ALLOW` entries in the permission cache stay alive. **Fix the policy owner:** policy caches and personalized response caches are invalidated first, while data snapshots can stay if authorization cannot be bypassed.

### 13.3. Permissions and Data Do Not Update Atomically Across Services

Redis, Caffeine, invoice DB, and IAM may be separate systems. Never assume Spring `@Transactional` commits across all of them atomically. Strong revocation demands an authoritative permission pipeline, policy epochs, and commit/propagation timing tests—never `@CacheEvict` alone.

## 14. TOCTOU: Permissions Changing Between Check and Return

*Time-of-check to time-of-use* is the gap between verifying permissions and actually using or disclosing data.

```mermaid
sequenceDiagram
    participant U as Request A
    participant IAM as Authorization DB
    participant Admin as Admin
    participant C as Cache
    U->>IAM: CanRead(invoice I)?
    IAM-->>U: ALLOW policyRevision=51
    Admin->>IAM: Revoke A; COMMIT rev=52
    U->>C: Load invoice snapshot
    C-->>U: Value
    Note over U: Without an ALLOW validity contract, a response race exists
```

### 14.1. No "Two-Line If" Solves Instant Revocation

Checking before cache and again after cache **reduces risk**, yet a revocation can still land between the second check and bytes leaving the socket. Define explicit semantics:

- Does an authorization decision at request start carry a **short lease** allowing response completion?
- Or must new policy halt even in-flight requests?
- Must long streams/downloads re-check between chunks?
- On revocation, are active sessions/subscriptions/exports cancelled?

A contract promising "once revoke succeeds, not a single byte more is disclosed" is far more complex and may require synchronization/abort protocols. **Never promise stronger guarantees than the architecture delivers.**

### 14.2. Snapshots Permitted Before Revocation Do Not Stay Permitted After

If a user already downloaded a file locally, clearing server caches **cannot revoke the client's local copy**. Revocation protects access **from the effective point onward**; controlling already-distributed copies requires different designs (encryption, DRM in certain cases, expiry, legal remedies) with no absolute guarantee.

### 14.3. Strict Resource Authorization with Read Replicas

If ACLs update on primary DB while the policy evaluator reads a lagging replica, it can return stale ALLOW even with caches disabled. ACL source freshness still matters. For hard revocation, readers need sufficient visibility or `minRevision`/epoch guards.

## 15. Field-Level Permissions: Avoid Caching Over-Privileged Responses

For the same invoice:

| Viewer | Allowed to View | Forbidden to View |
| --- | --- | --- |
| Customer | Invoice ID, total, payment status | Internal risk score, investigation notes |
| Accountant | Invoice ID, tax, total, reconciliation | Security investigation details |
| Authorized auditor | Scoped audit fields | Internal secrets/keys |

If `InvoiceSnapshot` holds every field and `@Cacheable` sits on a method returning `InvoiceFullView`, the cached full view can be served to a lower-privileged caller after a role change.

### 15.1. Cache Data Safely, Project at the Boundary

```java
public record InvoiceView(
    String invoiceId,
    java.math.BigDecimal total,
    String customerName,
    String internalNote
) {}

InvoiceView projectInvoice(
        InvoiceSnapshot data,
        AuthenticatedViewer viewer,
        FieldAccessPolicy fieldPolicy) {
    boolean canSeeInternal =
        fieldPolicy.canSeeInternalNote(viewer, data.invoiceId());

    return new InvoiceView(
        data.invoiceId().toString(),
        data.amount(),
        data.customerName(),
        canSeeInternal ? data.internalMemo() : null);
}
```

Illustrative snippet: `fieldPolicy` must evaluate current/permitted policy per contract. When a field is forbidden in output, **prefer a separate DTO type without that field**, or an explicit serialization contract, rather than setting null and hoping the serializer omits the key.

### 15.2. Never Let Serializers Auto-Expose Entities

Returning JPA entities or raw cached JSON directly can leak newly added fields during deploys (e.g. `apiSecret` or `riskScore`). Use response DTO allowlists, API schema reviews, and security tests on model changes—never scattered serialization annotations alone.

### 15.3. Field-Level DTO Projection Still Requires Object-Level Authorization

Stripping `internalNote` does not make organization X's invoice public. **Reading any field at all is an action requiring authorization.**

## 16. Caching Queries and Lists: Permissions Apply Per Element

For an API:

```http
GET /api/invoices?status=OPEN&page=0&size=20
```

A cached result list `[I1,I2,I3]` may have been computed when the caller was a manager. After role downgrade, if the query key contains only `status=OPEN`, returning the cached list exposes invoices the user may no longer see.

### 16.1. Three Strategies

**A. Filter by permission at the data source:** SQL/ORM predicates return only rows the caller can read, with proper multi-tenant + membership joins/RLS. Any query cache key/lifecycle must include full policy context/version.

**B. Cache a shared candidate set, filter per request:** cache non-personalized IDs/metadata, then check each resource before emitting the list. Can cause N+1 policy calls; requires bounded bulk authorization and redesigned pagination semantics.

**C. Cache viewer-specific results:** query key includes subject/scope and policy revision, invalidated upon grant/revoke. Increases cardinality and complicates revocation control.

No single option always wins. **Never cache permission-filtered lists while omitting user/policy scope from the key.**

### 16.2. Filtering After Pagination

If a query returns 20 candidates and post-filtering drops 15 records, returning 5 items plus `totalCount` leaks how many forbidden invoices exist in other scopes. For sensitive lists, prefer **enforcing row visibility at the origin** or querying read models with policy-compatible indexes. If filtering in-app, fix paging/count semantics and avoid leaking metadata about restricted resources.

### 16.3. Hibernate Query Cache and RLS

Hibernate's query result cache stores IDs/tuples by query parameters. If PostgreSQL RLS relies on session settings outside the ORM cache key, cached results can be reused under the wrong policy context. Never assume query caches understand DB auth state. **Test queries under two principals with identical params and different permissions**, and consider disabling query caching on RLS-sensitive queries when scope cannot be guaranteed.

### 16.4. Counts and Aggregates Can Also Leak Data

`"You have 0 invoices"` vs. `"tenant has 10,000 invoices"` leaks information. Cached counts/aggregates require the same permission/tenant/filter checks as lists; lacking invoice names does not make them public.

## 17. HTTP Caching: Browsers, Proxies, and CDNs Are Out-of-App Copies

Once a response reaches a browser/CDN, its lifecycle escapes Caffeine/Redis. When an endpoint returns personal data:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
```

This communicates the intent **not to store the response** for sensitive resources. `no-store` is usually the decisive directive; adding `private` clarifies it is not for shared caches, though unnecessary for `no-store` semantics.

### 17.1. `private` Does Not Mean "Safe on Any Shared Computer"

`private` permits private caches like browsers to store responses under HTTP rules. On logout, shared machines, or permission revocation, previously stored browser copies may remain accessible in some contexts. For sensitive data, `no-store` is usually more suitable; also review UX/session/logout and other browser/offline storage mechanisms.

### 17.2. `Vary: Authorization` Is Not a License to Share

`Vary` differentiates representations by request headers when HTTP caching is valid; however:

- `Vary` is not an authorization check.
- Headers can vary or undergo different CDN normalization.
- Shared caches have special rules for requests carrying `Authorization`, and directives like `public`/`s-maxage` can allow caching under specific conditions.
- Cookie-based auth also requires inspecting `Set-Cookie`, response policies, CDN cache keys, and vendor settings.

**Never enable `public` on profiles/invoices merely because `Vary: Authorization` was added.** Personalized responses require explicit caching policies, CDN rule audits, and real cross-user/cross-tenant tests.

### 17.3. CDN Public Caching Applies Only When Responses Are Truly Public

A non-viewer-dependent public product catalog may use shared caching. A "catalog" with VIP tenant contract prices is not public even if the URL looks similar. **Classify by actual data**, not by GET route names.

### 17.4. `ETag` Must Also Be Properly Scoped

Reusing an ETag across two responses with different permissions breaks conditional GETs, e.g. a cache/proxy receiving `304 Not Modified` for the wrong representation. ETags must identify the **exact authorized variant**; `304` grants no permissions to callers, and authorization must still run before validating the resource.

## 18. Redis Secures the Backend, Not Automatically the Caller

Redis can be configured with:

- TLS for network transit;
- ACLs per service principal and key command/scope;
- Private network segmentation;
- Authentication/secret rotation;
- Encryption at rest/volumes per environment;
- Audits, quotas, eviction/retention per policy.

These reduce the risk of **unauthorized direct Redis access**, but do not fix **an app that authenticates a user and returns the wrong value**.

### 18.1. Least Privilege for Service Accounts

If the Catalog service only reads public cache keys, its credentials must not hold `FLUSHALL` or read PII regions. Separate service credentials/prefixes and command privileges per topology/provider. Still, Redis ACL key patterns do not replace per-object authorization inside a multi-tenant app sharing one credential.

### 18.2. PII/Secrets in Cache Values

When caching sensitive data is necessary, evaluate:

1. Does this field actually need to be stored?
2. Do TTL/retention match data-deletion policies?
3. Do backups, snapshots, replication, and monitoring retain values too long?
4. Should the application encrypt fields or restrict operator access?
5. Have serializers and schema compatibility been verified?

**Never cache plaintext access tokens/passwords/secrets without approved security justification.** Secret rotation/revocation must never wait on a long cache TTL.

### 18.3. Admin/Debug Cache Endpoints Are Access Boundaries Too

Endpoints like `/internal/cache/keys?prefix=*` or DTO debug dumps can leak data even when user APIs are locked down. Restrict operational tools, authenticate admins, never log full values, mask data, and audit all sensitive access.

## 19. In-JVM Caffeine: Different Risks from Redis, Not Lower

Caffeine returns objects by reference. If cached objects are mutable, one caller can accidentally or maliciously alter in-memory fields, affecting other callers:

```java
var cached = l1.getIfPresent(key);
// If this is a mutable Map and a caller calls put/remove,
// subsequent reads see the mutated Map.
```

Prefer immutable snapshots/defensive copies and never expose raw mutable cached objects to controllers. **Never apply permissions or field-redacted views by mutating shared cached objects in place.** Instead, build a new DTO after authorization.

### 19.1. L1 State Across Deploys

A pod can hold stale session/policy decisions in Caffeine after missing a revocation event while offline, then resume serving. For sensitive data, enforce boundary TTLs/revision thresholds/revalidation rather than relying solely on in-memory pub/sub.

### 19.2. GC Heap Dumps Are Data Copies Too

Cached values with PII/secrets appear in heap dumps, debug reports, and crash diagnostics. Secure dump storage/access, retention, and operator privileges; strip unnecessary fields before caching.

## 20. Cache Poisoning and Key Manipulation

Beyond omitted permission checks, an attacker can attempt **cache key collisions or injecting an improper response into a region used by others**.

Example:

```text
Key builder: tenantId + ":" + resourceId

Request 1: tenantId="A:B", resourceId="C"
Request 2: tenantId="A",   resourceId="B:C"
Result:    "A:B:C"
```

Without validation/escaping, two distinct logical resources collide on the same key.

### 20.1. Mitigations

- Canonical typed keys, length-prefix encoding, or hashing serialized tuples with namespace/version.
- Derive tenant from the verified principal, never trusting raw headers/parameters for scope.
- Validate that the retrieved entry value carries the expected tenant/resource ID before use.
- Never allow callers to pick arbitrary cache regions/key prefixes.
- Separate public/private caches and include schema versions to avoid cross-deploy collisions.

### 20.2. Header/Query Normalization Drift Between CDN and Origin

A CDN may key on raw query order or a different header set than origin; if origin responses depend on a parameter dropped by the CDN, shared caches store the wrong variant. Test cache-key policies end-to-end, including role, locale, currency, tenant, and cookies when caching is enabled.

### 20.3. Cache Deserialization Is an Untrusted Data Boundary

Cached values can suffer corruption, serializer mismatches, or overwrites by misconfigured writers. Validate schemas, types, and sizes; restrict uncontrolled polymorphic deserialization and never execute code/SQL from cached fields. Successfully deserializing a cached entry **does not make the value authoritative**.

## 21. Slow Origin/Authorization Service: Fail Closed Without Triggering Load Storms

Suppose Redis holds a fresh invoice, while the ACL service times out at 500 ms. Skipping the ACL to serve the cache quickly turns an IAM outage into a privilege escalation. Retrying the ACL endlessly on every request can bring down both layers.

### 21.1. Classify Scenarios Before Choosing Fallbacks

| Data Cache | Authorization Source | Policy | Appropriate Behavior |
| --- | --- | --- | --- |
| Fresh | Returns current ALLOW | Valid | Serve after scope and field checks |
| Fresh | Returns DENY | Valid | Never return body despite cache hit |
| Stale | Returns ALLOW, data past hard age | Valid | Never serve expired stale; reload or degrade |
| Fresh | Timeout/UNKNOWN | Strict revalidation required | Return no body; return permission-verification error |
| Stale | Timeout/UNKNOWN | Sensitive permission | Never combine two stale sources into ALLOW |
| Fresh | Cached ALLOW within allowed lease | Contract permits bounded revocation lag | Usable within **approved** bounds |
| Wrong tenant | Any | Invalid | Reject + emit incident/telemetry |

Key point: **Not every ACL timeout becomes `403`.** When infrastructure prevents verification, `503` communicates the state more accurately; data must still remain hidden.

### 21.2. Data Cache and Policy Cache Need Separate Failure Budgets

```text
request deadline:          700ms
ACL verification budget:  100ms
Data cache read budget:    50ms
Source fallback budget:   400ms
Response reserve:          50ms
Remaining guard:          100ms
```

Numbers are illustrative. When IAM times out, skip expensive data loaders if permissions to use the result are missing. **Checking authorization before expensive reads** saves resources, provided minimal ACL metadata retrieval avoids leaks or auth loops.

### 21.3. Protect IAM Against Cache-Bypass Storms

When permission caches clear en masse after a revocation, thousands of requests can hit IAM. Use per-policy-key single-flight, bounded concurrent ACL lookups, and rate limits. For sensitive permissions, once IAM exhausts its budget, reject/503 **instead of extending stale ALLOW**.

**Never share one circuit breaker between IAM and the invoice data source**: data-source failures and policy-source failures require distinct strategies.

## 22. Java: Expressing Permission Decisions with Version and Expiry

An authorization cache entry can carry metadata:

```java
import java.time.Instant;
import java.util.Objects;

enum AccessDecision {
    ALLOW,
    DENY,
    INDETERMINATE
}

record AccessEvidence(
    String tenantId,
    String subjectId,
    String resourceId,
    String action,
    AccessDecision decision,
    long policyRevision,
    Instant evaluatedAt,
    Instant validUntil
) {
    AccessEvidence {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(resourceId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(decision);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(validUntil);
    }
}
```

Predicate determining **whether the evidence may be used**:

```java
final class AccessEvidencePolicy {
    static boolean canUseAllow(
            AccessEvidence cached,
            String authenticatedTenant,
            String authenticatedSubject,
            String resourceId,
            String action,
            long knownPolicyRevisionFloor,
            Instant now) {

        if (cached == null) {
            return false;
        }
        return cached.decision() == AccessDecision.ALLOW
            && cached.tenantId().equals(authenticatedTenant)
            && cached.subjectId().equals(authenticatedSubject)
            && cached.resourceId().equals(resourceId)
            && cached.action().equals(action)
            && cached.policyRevision() >= knownPolicyRevisionFloor
            && now.isBefore(cached.validUntil());
    }
}
```

**Crucial warning:** this method validates **one piece of evidence within contract bounds**. It does not guarantee `knownPolicyRevisionFloor` is IAM's latest revision. If the floor is lost/stale during a Redis failover, the predicate can still evaluate true for a revoked ALLOW. For strict revocation, obtain the floor/decision from an authoritative source or fail closed when freshness cannot be proven.

### 22.1. Why Action and Resource Belong in Key/Checks

`READ` does not imply `EXPORT`; permission on invoice A does not imply invoice B. Reusing `AccessEvidence(ALLOW)` by subject ID alone is broken.

### 22.2. Never Extend `validUntil` on Cache Hits

If every `canUseAllow` call reset `validUntil = now + TTL`, an ALLOW could live forever during a prolonged IAM outage. Evidence must expire from **evaluation time**; only a successful policy-compliant revalidation may issue a fresh TTL.

### 22.3. Clock Skew and Epochs

`Instant` can drift across pods; evaluate clock-sync requirements, safety margins, or lease semantics. When using monotonic epochs/policy revisions, manage epochs from an authoritative source so deploys/failovers never "reset" them and resurrect old ALLOWs.

## 23. "Data Just Changed Owners" Is a Dual-Version Problem

Invoice `INV-42` transfers from owner A to owner B:

```text
Invoice data revision   101 -> 102
Resource ACL revision    70 -> 71
```

If a reader holds data snapshot revision 101 and ACL decision revision 70, it can attribute or serve the wrong owner. Invalidating only data while leaving ACL, or invalidating only ACL while using stale resource metadata, yields inconsistent states.

### 23.1. Separate the Authorities of Both Versions

- `dataRevision` is issued by the invoice DB or resource-owning service.
- `aclRevision` is issued by the authoritative policy/ownership service.
- `cacheGeneration` rotates key/schema generations or domain-wide invalidations.

Never compare `dataRevision 102` against `aclRevision 71` by magnitude, because they belong to **two independent axes**. When ownership transfers require cross-service coordination, design explicit transactional boundaries or workflows/leases.

### 23.2. Invalidation Events and Late Loaders

```mermaid
sequenceDiagram
    participant L as Old loader
    participant DB as Invoice DB
    participant A as ACL service
    participant C as Cache
    L->>DB: Read old owner A, dataRev=101
    DB-->>L: Cached candidate
    A->>DB: Commit owner B, dataRev=102
    A->>C: Invalidate / floor=102
    L->>C: PUT old dataRev=101
    Note over C: Unconditional PUT can resurrect old ownership
```

Use conditional publish/fencing by revision/generation to block stale fills after revocation. However, **preventing backward cache writes still does not replace permission checks at the usage boundary**.

## 24. Batch Reads, Exports, and Async Workflows Must Also Authorize

Endpoints like:

```text
GET /api/invoices/batch?ids=...
POST /api/invoices/export
GET /api/reports/download/{jobId}
SUBSCRIBE /events/invoices
```

can bypass single-invoice read paths. A system whose unit tests protect `GET /invoice/{id}` can still leak data if an export job pulls a list from Redis using admin service credentials and sends everything to the caller.

### 24.1. Exports

At job creation, verify the caller may export that data type and scope. When the job executes minutes later, policy must specify:

- Revalidate permissions before querying/writing the file?
- Revalidate before issuing the download URL?
- If revoked while running, cancel and delete the artifact?
- Does export file storage have appropriate ACLs, TTLs, and auditing?

Never treat a cached `isAdmin=true` from job submission as permanent permission to read everything in the background.

### 24.2. Signed URLs / Capability Tokens

A signed, time-limited URL grants file download within its designed scope. If leaked, anyone holding the URL can use it until expiry unless revoked/denylisted. Never store tokenized URLs in public caches, logs, or metric labels; response caches must never extend capability validity.

### 24.3. Event Subscriptions

Authentication when opening a WebSocket/SSE stream does not prove the user stays authorized 30 minutes later. For sensitive data, terminate subscriptions upon revocation or revalidate periodically/event-driven per security SLAs.

## 25. Do Not Confuse Role-Based Security with Object Ownership

```java
@PreAuthorize("hasAuthority('INVOICE_READ')")
public InvoicePublicView getInvoice(UUID id) { ... }
```

This expression proves only that the principal holds general `INVOICE_READ`, **not that the invoice ID belongs to an authorized tenant or subject**.

### 25.1. Policies Are Often Composite

```text
ALLOW if:
  principal is authenticated
  AND principal.tenantId == invoice.tenantId
  AND principal holds action permission = INVOICE_READ
  AND (
       principal is the authorized owner
       OR principal belongs to a shared team
       OR principal is an explicitly scoped auditor
  )
  AND invoice.classification <= principal.clearance
  AND membership/ACL is currently active
```

Never let `role == ADMIN` skip all conditions unless business policy explicitly defines that privilege.

### 25.2. Do Not Rely on Hidden Resource IDs in Request Paths

A user can change `/invoice/42` to `/invoice/43`. Unguessable IDs, UUIDs, Base64, or hashes **do not replace authorization**. Object-level access must be tested using IDs belonging to other subjects.

### 25.3. Soft-Deleted / Archived Data

An invoice moved to `REDACTED` or `ARCHIVED` may carry stricter viewing policies. A cached `status=ACTIVE` state does not justify viewing after transition; require versions or authoritative state checks.

## 26. Auditing Decisions Must Not Leak Sensitive Content

During an incident, responders need to know who tried to access which resource, under which policy version, and from which cache tier. Yet logging raw:

```text
Principal bearer token
Invoice bank details
Raw Redis value
Authorization cookie
Full query params containing PII
```

both raises risk and complicates compliance.

### 26.1. Minimal Audit Structure

```json
{
  "eventType": "RESOURCE_ACCESS_DECISION",
  "requestId": "req-83",
  "subjectRef": "pseudonymous-subject-ref",
  "tenantRef": "tenant-scope-ref",
  "resourceType": "INVOICE",
  "action": "READ",
  "decision": "DENY",
  "reasonCode": "MEMBERSHIP_REVOKED",
  "policyRevision": 52,
  "cacheTier": "L1",
  "cacheOutcome": "HIT",
  "timestamp": "2026-12-05T03:00:00Z"
}
```

Illustrative schema. `subjectRef` and `tenantRef` can still be personal data if linkable, so apply appropriate access controls, retention, and auditing. Never log raw invoice payloads.

### 26.2. Access Denied Must Not Become an Arbitrary Timing Oracle

If requests for non-existent invoices return 404 fast while existing forbidden invoices return 403 slowly, attackers can infer existence from timing even when bodies are empty. Uniform/minimized response policies can help, though **never promise constant-time latency for every HTTP call**; threat model and request volume dictate what is necessary.

## 27. Security Tests Must Force a Cache HIT Before Switching Principals

A unit test verifying only that a cache miss is rejected is insufficient. The core risk appears when:

```text
1. Authorized A calls API -> cache populated.
2. Revoke A or switch to unauthorized B.
3. B/A calls the same key -> cache hit.
4. Response must contain no protected data.
```

### 27.1. Test Case Matrix

| Cache State | Caller | Policy | Expected Outcome |
| --- | --- | --- | --- |
| Miss | A | ALLOW | Read succeeds + cache populated |
| Hit | A | ALLOW | Read succeeds with proper fields |
| Hit | B (other tenant) | DENY | No body despite existing value |
| Hit | A (just revoked) | DENY on new revision | No body |
| Hit | A (role downgraded) | ALLOW object, DENY sensitive field | Public fields only |
| Stale | A | ACL source timeout | Fail closed under strict policy |
| Hit | A | ALLOW, yet cached entry is tenant B | Reject + incident |
| Hit | A | ALLOW, yet stale schema | Invalidate/fail, never deserialize blindly |
| Negative cache | B | Old DENY, then granted | Revalidate/TTL per availability contract |
| Origin fallback | B | DENY | Never query/serve unauthorized body |

### 27.2. Test Cache Keys Independently of Permissions

If a cache key uses a `tenantId` from a controller path, test sending a tenant A principal with a tenant B path. **The system must reject**, not merely build key B and inspect the cache.

### 27.3. Test Service Boundaries Directly, Not Only Controllers

Services can be invoked by async jobs, GraphQL resolvers, REST, messaging, scheduled tasks, and test harnesses. Place authorization in a boundary service invoked by every public/internal entry point, and test that no path invokes raw cache readers directly and serializes values to callers.

## 28. JUnit: Verifying Cached ALLOW Never Outlives Current Permissions

Using `AccessEvidencePolicy` from Section 22 and fixed timestamps to test boundaries:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class AccessEvidencePolicyTest {
    private final Instant t0 =
        Instant.parse("2026-12-05T03:00:00Z");

    private final AccessEvidence allow = new AccessEvidence(
        "tenant-X",
        "subject-A",
        "INV-42",
        "READ",
        AccessDecision.ALLOW,
        51L,
        t0,
        t0.plusSeconds(15));

    @Test
    void allowsWithinApprovedLeaseWhenRevisionIsCurrent() {
        assertTrue(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "READ",
            51L, t0.plusSeconds(10)));
    }

    @Test
    void rejectsRevokedPolicyRevisionEvenBeforeTtlExpires() {
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "READ",
            52L, t0.plusSeconds(2)));
    }

    @Test
    void rejectsAtExactExpirationBoundary() {
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "READ",
            51L, t0.plusSeconds(15)));
    }

    @Test
    void rejectsWrongSubjectActionResourceOrTenant() {
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-B", "INV-42", "READ",
            51L, t0.plusSeconds(1)));
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-42", "EXPORT",
            51L, t0.plusSeconds(1)));
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-X", "subject-A", "INV-43", "READ",
            51L, t0.plusSeconds(1)));
        assertFalse(AccessEvidencePolicy.canUseAllow(
            allow, "tenant-Y", "subject-A", "INV-42", "READ",
            51L, t0.plusSeconds(1)));
    }
}
```

This unit test checks **validity of received evidence**. It does not prove `knownPolicyRevisionFloor` stays current. Real tests must also cover floor retrieval, replication, durability, and IAM unavailability; never declare security passing solely because revision comparison passes.

### 28.1. Testing Fail-Closed When the Revision Source Is Unavailable

```text
Given:
  Cached ALLOW rev=51, before validUntil.
  IAM policy floor cannot be verified and endpoint is STRICT.

When:
  Caller requests to read invoice.

Then:
  Do not return body from Redis/Caffeine.
  Do not turn UNKNOWN into ALLOW.
  Return degraded/error response per contract;
  telemetry records policy-unavailable without logging invoice values.
```

If a domain permits a short **authorization lease** during brief IAM outages, document the security agreement and expiration explicitly. Do not apply that assumption globally.

## 29. Integration Testing Spring Security and Spring Cache

An integration suite should load a real Spring `ApplicationContext` with method security, cache manager, security filter chain, and authenticated principals. Test through Spring-managed controllers/APIs or boundary services.

### 29.1. Cache Miss Then Hit for the Same User

```text
Setup:
  Tenant X has invoice INV-42.
  User A has READ, policyRevision=51.
  Clear only the test cache region.

Action:
  A GET /api/invoices/INV-42 first time.
  A GET same URL second time.

Assert:
  Both responses have valid fields/schema.
  Snapshot loader/origin called once if cache hit worked;
  accessPolicy.requireCanReadInvoice called both times.
  internalMemo never leaked in public view.
```

### 29.2. Revocation After Cache Hit

```text
Setup:
  After previous test, Redis holds invoice snapshot.

Action:
  Admin revokes A's READ, commits policyRevision=52.
  A GET same URL in a new request.

Assert:
  Response contains no invoice body.
  Cached ALLOW rev=51 is not accepted.
  Data cache may still hold invoice yet must not return it.
  Audit reason is accurate without logging raw body.
```

Do not let the third request follow a fake cache-miss path: **verify in the test that Redis/Caffeine actually hit** or at least that the snapshot reader no longer queries the origin. Clearing caches after revocation and testing only misses fails to catch the critical bug.

### 29.3. Two Tenants Sharing the Same Invoice ID

```text
Tenant X: invoice ID=42 -> amount=1,200,000
Tenant Y: invoice ID=42 -> amount=9,000,000

A in X -> GET /invoice/42 -> receives 1,200,000
B in Y -> GET /invoice/42 -> receives 9,000,000
A tries sending X-Tenant-Id: Y -> DENY
B tries reading X's invoice -> DENY
```

If a key omits tenant and a cache hit returns the wrong amount, the test must fail. Never pick distinct IDs across tenants in fixtures, as that accidentally hides collision bugs.

### 29.4. Field-Level Role Downgrade Test

```text
A role = AUDITOR:
  allowed to read internalNote in personalized response.

Downgrade A to VIEWER:
  still reads invoice, forbidden from internalNote.

Assert:
  Cached rendered AUDITOR response is not reused.
  Raw snapshot may be kept to project VIEWER response.
```

Especially vital if the service caches **DTOs by user**: user ID does not change on role change, so a `userId:invoiceId` key still hits the old-field entry unless policy revision/invalidation is enforced.

### 29.5. Verify Spring Advisor Ordering Behaviorally

Never deduce advisor order from source annotation placement. Test a method carrying both `@PreAuthorize` and `@Cacheable` under real configuration: populate the cache as an authorized principal, then invoke as a denied principal and assert denial. Regardless of current advisor ordering, **never rely solely on accidental behavior** if other code paths can bypass annotations; a separate boundary remains far easier to audit.

## 30. Security Testing Distributed Caches and Stale Permissions

### 30.1. Pod A Revokes While Pod B Still Hits L1

```text
Given:
  Pods A and B have local Caffeine caches.
  B cached invoice and ALLOW rev=51.

When:
  Admin revokes on A, policyRevision=52 commits.
  Pod B drops pub/sub event, then serves a request.

Expected:
  STRICT path rejects ALLOW 51 when
  current revision cannot be verified.
  Never returns invoice to revoked subject.
```

When an architecture accepts bounded revocation delay, tests must measure **the agreed maximum delay** rather than silently tolerating an arbitrary TTL.

### 30.2. Redis Failover Loses Revision Floor

```text
Cached ALLOW rev=51.
Admin revokes -> rev=52.
Redis failover reverts floor=51 or missing.

Expected:
  Strict endpoint does not treat missing/stale floor as
  proof rev=51 is still current.
  Revalidates with authoritative source or denies temporarily.
```

### 30.3. Out-of-Order Events

```text
PolicyChanged(rev=52) applied.
PolicyChanged(rev=51) arrives late due to retry.

Expected:
  Do not lower floor from 52 to 51.
  Do not re-enable cached ALLOW from older revision.
```

When multiple grant/revoke events occur rapidly, consumers must be idempotent and obey authoritative ordering. Comparing producer wall-clock timestamps is insufficient under clock skew.

### 30.4. Cache Key/Schema Migration

A deploy switches keys from `invoiceSnapshotV2` to `V3`. Test that V2 entries cannot deserialize into V3 with altered permissions/field policies or route through a "legacy" fallback skipping scope checks. During migration, enforce explicit schema validation, short TTLs, and controlled cleanup of old regions.

## 31. Testing HTTP CDN/Proxies and Browser Caches

In staging with a real CDN/proxy:

1. Use account A to call a private endpoint; verify `Cache-Control` and confirm shared caches neither store nor reuse it.
2. Call the same URL with account B (different tenant); verify A's response never appears.
3. Test cookie sessions, Authorization bearer headers, varied request headers, and CDN key normalization under real rules.
4. Test 304/ETag after permissions change; validators must never bypass authorization.
5. Log out or revoke account A and reload/navigate back/forward; assess browser/offline storage against your threat model.
6. Test CDN purge/invalidation when data classification flips from public to private.

### 31.1. Never Trust Origin Headers Alone When CDNs Override

A controller emitting `Cache-Control: no-store` alongside a misconfigured CDN "cache everything" rule still causes incidents. Inspect **real edge traffic**, CDN access logs/cache statuses, and final response headers; both app policy and CDN policy require review.

### 31.2. Do Not Casually Cache Responses Containing `Set-Cookie`

Responses carrying session state or personalization require dedicated policies. `Set-Cookie` does not universally replace `no-store` across CDN vendors, and broad CDN caching rules can store sensitive responses. Classify endpoints by body and headers, not GET vs. POST.

### 31.3. Downloads and Range Requests

Files with sensitive data may be served via HTTP range requests, CDN object storage, or pre-signed URLs. Verify authorization at download-grant points and under your revocation contract, not solely on metadata-listing endpoints.

## 32. Redaction and Data Minimization Shrink the Blast Radius

Storing full entities in Redis "just in case we need fields later" widens exposure. Ask:

- Can we cache a **sanitized snapshot** containing only what the read path needs?
- Can PII live in a separate store/region with stronger security controls?
- Can we cache only identifiers/public metadata and fetch sensitive fields from origin when authorized?
- Can we shorten retention or keep sensitive data out of L1 heap dumps?
- Under what policy are old copies in backups/replicas erased?

### 32.1. Caching and Privacy Deletion

When someone requests data deletion or correction, updating the database and waiting for cache TTLs is insufficient. Identify data copies across Redis, Caffeine, CDNs, browsers, object storage, backups, and search indexes per legal/internal policy. Never promise "instant deletion of every copy" if backups cannot be selectively purged immediately; enforce retention policies, revocation/access denial, and an evaluated purge plan.

### 32.2. Masking Is Not Encryption

Response redaction omits fields from output, while encryption at rest/in transit protects storage/networks. They complement rather than replace each other. A service allowed to decrypt all raw caches must still enforce field-level authorization before returning responses.

## 33. Placing Permission Checks by Data Layer

| Layer | Security Role | Never Assume |
| --- | --- | --- |
| Gateway | Coarse authentication, rate limiting, routing | A valid token permits reading every resource |
| Spring Controller | Validate request input, resolve trusted principal | Every GET request is public |
| Authorization boundary service | Object/action/field permissions under effective policy | Cache hit already holds ALLOW |
| Cache adapter | Key scoping, metadata validation, size/schema guards | Redis ACLs are per-user authorization |
| Repository/DB | Tenant predicates/RLS/row visibility and transactional integrity | ORM query cache understands all session policies |
| Response projector | Output only permitted fields, check representation | Raw entity serializer hides sensitive fields automatically |
| CDN/browser | HTTP caching rules, `no-store`/`private`, `Vary`/ETag | Origin headers cannot be overridden |
| Background/export | Service principal, job/user scope, reauthorization | Enqueue-time permissions still hold at download |

**Defense in depth** means a cache-key bug does not immediately leak because boundaries and value scopes also check; a controller bug does not open the whole DB because repository predicates/RLS filter. Yet having multiple layers never excuses omitting permissions at the primary boundary.

## 34. Observability: Measuring Whether Caches Enforce Permissions

A dashboard showing only hit rate, latency, and Redis memory misses security bugs. Instrument **permission decisions and data usage paths** without creating new data leaks.

| Group | Suggested Metric / Observation | Meaning |
| --- | --- | --- |
| Authorization | `access_decision_total{action,resource_class,result}` | ALLOW/DENY/INDETERMINATE by class |
| Cache + auth | `cache_authz_checked_total{tier,outcome}` | Whether hits/misses ran boundary checks |
| Security | `cache_scope_mismatch_total{region}` | Snapshot had wrong tenant/resource |
| Field policy | `field_redaction_applied_total{view_type}` | Responses passed projection/redaction |
| Revocation | `authz_policy_revision_lag_seconds` | Policy/revocation propagation delay |
| Stale evidence | `stale_allow_rejected_total{reason}` | Stale ALLOWs blocked |
| Origin | `authz_source_timeout_total` | Policy service unverifiable |
| Cache invalidation | `cache_invalidation_lag_seconds{region}` | Delayed invalidation events |
| Data correctness | `data_revision_mismatch_total{region}` | Cached data below required revision |
| Edge | CDN cache status, unauthorized response tests | Whether private responses were shared-cached |
| Audit | `sensitive_resource_access_total{action,result}` | Investigate anomalous access |

Names above are **suggestions**; Spring Security, Micrometer, and Redis do not emit them out of the box. Never use raw `userId`, email, invoice ID, access token, or full Redis keys as metric labels—cardinality and privacy risks are severe.

### 34.1. Most Important Monitoring Invariant

```text
For each protected response:
  the identity is authenticated
  AND the authorization boundary was executed
  AND the decision is usable under the policy contract
  AND the response fields/scope are authorized
```

Logging raw identifiers on every request is unnecessary. Use sampled tracing, decision IDs, synthetic principal/tenant tests, and policy-compliant audit retention.

### 34.2. A High Hit Ratio Does Not Prove Security

`Cache hit rate = 99%` is easy to achieve by skipping all ACL checks—that is **false performance**. Set SLOs for permission verification and revocation first, then optimize lookups/caching within those bounds without cutting authorization to chase p99.

### 34.3. Do Not Turn Security Telemetry into a DoS

Synchronous full audit logging on every hot cache hit raises latency and can overload log pipelines. Choose mandatory event classes, proper buffering/durable logging, sampling for performance traces, and thresholded alerts. For critical accesses needing durable audits, define failure behavior if the audit sink becomes unavailable.

## 35. Runbook When a Cache Leaks Data

### 35.1. Phase 1 — Stop the Leak and Preserve Evidence

1. Identify affected endpoints, cache regions, tenant/resource scopes, and principals.
2. With evidence of broken access control, **block/bypass the unsafe cache path** or disable the endpoint cleanly; never prioritize hit rate.
3. Determine whether leakage occurs at CDN/browser, Spring Cache, Redis L2, Caffeine L1, or batch/export paths.
4. Secure relevant logs/traces per incident process; **never paste raw PII into public tickets or chats**.
5. Stop ongoing exposure during investigation, including personalized responses still in CDNs.

### 35.2. Phase 2 — Pinpoint Root Cause and Scope

```text
Questions:
  Auth check inside cached method body?
  Did AOP advisors execute on cache HIT?
  Was request tenant taken from authenticated principal?
  Was key missing tenant/user/role/policy revision?
  Was cached object a raw entity or viewer-specific response?
  Did permission revoke reach all pods and all caches?
  Did a loader write back stale ACL/data after invalidation?
  Did CDN serve a private response as public?
  Did an export/background job bypass boundary?
```

Correlate `dataRevision`, `policyRevision`, event offsets, and cache regions/providers. A wrong entry sitting in cache does not by itself prove external disclosure; inspect request history within authorized limits without creating further leaks.

### 35.3. Phase 3 — Remediate Within Exact Scope

- Move authorization to a boundary **never short-circuited by cache**.
- Fix key scoping/canonical encoding for cross-tenant collisions.
- Invalidate cached decisions and personalized responses; retain raw data snapshots if safe and needed.
- Add version/epoch guards and durable event replay if revocation lagged.
- Fix HTTP `Cache-Control`/CDN rules so private responses are never shared-cached.
- Enforce policy projections/DTO allowlists; never return raw entities.
- Add hit/miss/revoke/tenant/role/cross-pod regression tests.

**Never just run `FLUSHALL` on Redis and call it fixed:** wiping the cache triggers misses that temporarily hide the bug, yet once caches warm again the boundary flaw returns—while flushing risks a stampede overloading DB/IAM.

### 35.4. Phase 4 — Verify Incident Closure

```text
Criteria:
  Reproduce original exploit -> now denied on HIT and MISS
  Revoked A -> no protected body
  Tenant B -> cannot see tenant A data
  Role downgrade -> sensitive fields omitted
  CDN/browser response policy verified
  No stale authorization ALLOW can bypass current policy
  Caffeine/Redis multi-pod behavior verified
  Audit and privacy response handled by responsible teams
```

When sensitive data has been disclosed, follow organizational privacy/security notification procedures and legal obligations. This technical guide does not replace enterprise incident investigation processes.

## 36. Hands-On Exercise: Multi-Tenant Internal Document API

### 36.1. Requirements

A system stores `Document`:

```text
Document:
  documentId
  tenantId
  ownerId
  classification = PUBLIC | INTERNAL | CONFIDENTIAL
  contentRevision
  policyRevision
  title
  body
  internalNotes

Subject:
  subjectId
  tenantId
  roles/teams
  activeMembershipRevision
```

Objectives:

- Read public documents rapidly via Caffeine/Redis if policy allows.
- Read internal documents only when subject belongs to tenant and holds `READ` action.
- Output `internalNotes` only to users holding field permission.
- Permission revocations take effect within the approved security SLO.
- Avoid severe slowdowns during brief IAM outages without returning unauthorized permissions.

### 36.2. Proposed Architecture

```mermaid
flowchart TD
    C["Client / Request"] --> G["Authenticated principal"]
    G --> B["DocumentAccessBoundary"]
    B --> A["Policy decision service with revocation contract"]
    A -->|DENY / UNKNOWN strict| X["No body; 403/404/503 by policy"]
    A -->|ALLOW| K["DocumentSnapshotCacheReader"]
    K --> L1["Caffeine L1"]
    L1 -->|miss| L2["Redis L2"]
    L2 -->|miss| DB["Document DB"]
    K --> V["Validate tenant/id/schema/revision"]
    V --> F["Field-level policy projection"]
    F --> O["No-store private response if sensitive"]
    W["Admin revoke/share/unshare"] --> R["ACL commit + outbox"]
    R -. "Revision/invalidation" .-> A
```

### 36.3. What Must Not Be Cached

Never cache `DocumentAccessBoundary.view` itself if its body contains user/role authorization skipped on hits. Never cache `approve`/`share` commands with side effects via method-result caching. Never store `AccessDecision.ALLOW` indefinitely for confidential documents.

### 36.4. Explicit Contract Definitions

```text
PUBLIC:
  No per-user permissions, yet must verify latest
  published public/private status per policy.

INTERNAL:
  Tenant + membership required; bounded revocation lag?
  If bounded lag: max window must be formally approved.

CONFIDENTIAL:
  Explicit permission; fail-closed without current evidence.
  Never use stale ALLOW outside contract.

EXPORT:
  Separate authorization; may need re-check before download.
```

### 36.5. Required Tests

1. User A caches an INTERNAL doc of tenant X; B in tenant Y requests the same document ID: B is denied.
2. A is revoked while Redis holds fresh data: A receives no body.
3. A is downgraded in role; still reads body, cannot see `internalNotes`.
4. IAM times out while A requests CONFIDENTIAL: no body served from Caffeine.
5. Pod B drops a revocation event: under strict policy, rejects stale cached ALLOW.
6. Cache key has `tenantId` containing `:` or differently normalized Unicode: zero collisions.
7. Document flips from PUBLIC to CONFIDENTIAL: CDN stops serving the old PUBLIC copy within contract bounds.
8. Export job created before revocation, downloaded after revocation: behaves per reauthorization policy.
9. Redis cache contains an entry with wrong `tenantId` via test injection: reader refuses to serialize body.
10. 10,000 concurrent requests need policy checks: bounded concurrent IAM lookups without failing open under overload.

### 36.6. Acceptance Metrics

```text
Unauthorized body exposures       = 0 in test scenarios
Cross-tenant data exposures       = 0
Field-level disclosure violations = 0
Revocation lag                    <= approved security contract
ACL outage                        -> no unauthorized fallback
Client p95/p99                    meets SLO for allowed reads
Redis/DB/IAM QPS                  within tested capacity
```

No single default TTL/revocation lag fits every document. Confidential policies may require direct verification per request, while public content may require no individual ACLs.

## 37. Common Mistakes

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| "Cache hit = already authorized earlier." | Serves data after revocation | Reauthorize per contract on every use |
| "Added tenant to key so it's safe." | Client spoofs tenant, key collision | Trusted principal + boundary + value check |
| "UUIDs are unguessable so no ACL needed." | IDs leak via logs/links | Object-level authorization still required |
| "`@Cacheable` contains permission checks so cache is safe." | Hit skips method body | Separate boundary never short-circuited |
| "`@PreAuthorize` on the same method always runs before cache." | Depends on advisor order/config | Test hit/miss and separate boundaries |
| "Role READ means read every invoice." | Exposes other owners/tenants | Role + resource ownership/policy |
| "User-specific keys fix all revocation bugs." | Same user keeps stale ALLOW | Policy versions/invalidation/revalidation |
| "Keep DENY and ALLOW TTLs identical for simplicity." | Revocation lags unacceptably | Size TTLs per security policy |
| "Token isn't expired so permissions can't be revoked." | Violates revocation contract | Validate active policy/token state |
| "On ACL timeout, use stale ALLOW indefinitely." | Fail-open during incidents | Fail closed without a valid lease |
| "Redis ACLs check user permissions." | Shared app credential sees all data | Redis ACLs govern service access, not per-user authz |
| "Caffeine L1 gets revoke events on all pods automatically." | Offline pod keeps stale decision | Epoch/TTL/reconcile and strict boundaries |
| "Evicting cached invoice on ACL change is enough." | Cached ALLOW stays alive | Separate data and policy caches |
| "Stale-if-error works for all responses." | Exposes revoked permissions/values | Domain policy and hard validity |
| "Returning 304 needs no authorization." | Revalidates forbidden representation | Auth still runs on conditional GET |
| "`Vary: Authorization` makes public responses safe." | CDN shares wrongly | Never make private responses public |
| "`private` means browsers don't cache." | Shared devices retain copies | Use `no-store` for sensitive data |
| "List counts have no PII so they're always public." | Leaks counts of secret resources | Authorize aggregates too |
| "Blocked GET means export is safe too." | Background job bypasses boundary | Test all entry points and downloads |
| "Serializers automatically hide new sensitive fields." | Auto-exposes internal fields | DTO allowlists + field policies |
| "Hashing raw tokens into cache keys is harmless." | Tokens/keys leak to logs, brute-forced | Never put secrets into keys |
| "Deleting Redis removes all copies." | Caffeine/CDN/backups keep data | Track all replicas and retention |
| "Emitting revoke event means all caches know instantly." | Consumer lag/offline pods | Revocation SLA + durable propagation |
| "Logging full cache bodies helps debug incidents." | Creates extra PII copies | Log minimal audit metadata |
| "Testing cache miss DENY is enough." | Bug only triggers on HIT | Test populate-hit-switch-principal |

## 38. Self-Check Questions

**Question 1.** Does a cache hit on an invoice prove the user currently has read permission?

**Question 2.** A `@Cacheable` method runs `accessPolicy.assertCanRead` in its body. Why can this be unsafe?

**Question 3.** Is adding `tenantId` to the cache key enough to replace authorization? Why or why not?

**Question 4.** If the same `invoiceId` exists across two tenants, what must the cache key carry at minimum?

**Question 5.** User A may read an invoice at 10:00, is revoked at 10:01, and data cache TTL is 10 minutes. At 10:02, what governs the access decision?

**Question 6.** Should cached ALLOW be used when IAM times out and revocation status is unknown?

**Question 7.** Distinguish `dataRevision` from `policyRevision`.

**Question 8.** If cached ALLOW has revision 51 while the reader knows the policy floor is 52, may it still be served within TTL?

**Question 9.** An ALLOW policy was verified at t0 with `validUntil` t0+15s. At exactly t0+15s, is it still usable per the code in this lesson?

**Question 10.** If a user's role is downgraded while a response key `userId:invoiceId` stays unchanged, what is the risk?

**Question 11.** Distinguish object-level authorization from field-level authorization.

**Question 12.** A cached snapshot has the right resource ID yet the wrong `tenantId`. What must happen?

**Question 13.** Is `@PreAuthorize("hasRole('USER')")` enough for another user's invoice?

**Question 14.** Why should JPA entities never be returned directly from cached values?

**Question 15.** In Spring, what problem arises when calling `this.cachedMethod()` from within the same bean?

**Question 16.** How can a cached query returning 20 invoice IDs leak data if permissions are omitted from predicates/keys?

**Question 17.** Why can filtering a list after pagination leak information or break paging?

**Question 18.** Does Hibernate's query cache automatically know every PostgreSQL RLS session setting?

**Question 19.** Is `Vary: Authorization` enough to place invoice responses on a shared CDN with `public`?

**Question 20.** How does `Cache-Control: private` differ from `no-store` for browser caches?

**Question 21.** Must a `304 Not Modified` response for a private invoice still check permissions?

**Question 22.** Who do Redis ACLs protect? Do they handle end-user permissions?

**Question 23.** What happens if Caffeine holds a mutable object and one request redacts fields by mutating it in place?

**Question 24.** When Pod A revokes membership and offline Pod B misses the event, what prevents serving stale ALLOW?

**Question 25.** A Redis failover drops the revision floor. Can missing floor = 0 be assumed to reuse stale ALLOW on a STRICT endpoint?

**Question 26.** A download job starts while a user has permission, then permissions are revoked before download. What must be defined?

**Question 27.** What does the TOCTOU model say about the gap between checking and returning a response?

**Question 28.** Is caching `NOT_FOUND` after an IAM timeout safe?

**Question 29.** A cached response holds a valid ETag for the body while user permissions changed. Does ETag replace authorization?

**Question 30.** If query cache hit rate is 99% yet there is a cross-tenant leak, what should the optimization priority be?

**Question 31.** Why is logging full Redis values or bearer tokens during incidents risky?

**Question 32.** Which test distinguishes "checks permission only on cache miss" from a correct system?

### Suggested Answers

1. **No.** A hit only proves a stored snapshot exists; current/contract-valid permissions must be checked on every use.
2. Spring's cache interceptor can return the cached value without running the method body, skipping `assertCanRead` on hits.
3. No. Keys only partition copies; subjects can spoof tenant headers or lose permissions.
4. Tenant/workspace scope from a trusted principal, resource type/ID, and variants altering the body; authorization is still required.
5. The policy/revocation contract at 10:02, not the invoice TTL; under strict revocation, deny access.
6. Only if a **valid, policy-approved authorization lease** applies; for strict resources, fail closed.
7. `dataRevision` tracks resource changes; `policyRevision` tracks membership/ACL changes, issued by different authorities.
8. No; revision 51 fails floor 52 even before TTL expires.
9. No. `now.isBefore(validUntil)` is false at the exact expiry boundary.
10. Responses projected under earlier high privileges can retain internal fields when the user now holds lower privileges.
11. Object-level decides whether the record may be viewed; field-level decides which fields may be disclosed.
12. Reject and emit security/correctness telemetry; never serialize that value.
13. No. Broad roles do not replace tenant/owner/resource ACL checks.
14. Serializers can expose new fields/associations and lack DTO allowlists and per-viewer policies.
15. Self-invocation can bypass Spring AOP interceptors for caching and method security in proxy mode.
16. Cached IDs can enumerate resources the user/tenant may not view if query result keys/policy scopes are incomplete.
17. Counts/pages can reveal forbidden resource counts and yield 5 items out of a 20-item page; policy-aware paging is required.
18. Never assume so; query cache keys may miss external RLS session contexts—test explicitly or disable caching.
19. No. `Vary` separates variants rather than proving permissions, and `public` permits dangerous shared caching.
20. `private` still allows private caching under HTTP rules; `no-store` instructs caches not to store the response.
21. Yes. `304` is only conditional representation validation, never a permission grant.
22. Redis ACLs protect service/client connections, commands, and key patterns; end-user authorization belongs to the application.
23. Other requests read the mutated object; shared caches become corrupted and wrong values/field leaks can occur.
24. Revalidation/epoch floors from a trusted source, policy-bounded leases, and durable catch-up; strict mode fails closed when unverifiable.
25. No. A missing floor does not prove stale ALLOW remains valid; verify authoritatively or deny temporarily.
26. Reauthorization/cancellation contracts at execution/download, plus expiration and revocation behavior for generated artifacts/signed URLs.
27. Permissions can change between check and response; leases/epochs/coordination are needed depending on required revocation strictness.
28. No. A timeout is `INDETERMINATE`, not confirmation the resource is absent.
29. No. ETag is not a permission check; returning 304 must also obey policy.
30. **Stop the leak and fix authorization correctness** first; hit rates never excuse cross-tenant exposure.
31. Logs are another data copy with different access and retention; they risk secondary secret/PII exposure.
32. Populate cache as authorized A, revoke A or switch to denied B **on the same cache hit**, and assert zero body returned.

## 39. Production Checklist

### 39.1. Authentication, Authorization, and Boundaries

- [ ] Every protected endpoint authenticates principals from trusted sources; never trust client-controlled raw tenant/role headers.
- [ ] Authorization evaluates **subject, action, resource, and context**, not broad roles alone.
- [ ] Authorization runs before **disclosing data on every cache hit**, never solely inside a `@Cacheable`-short-circuited method body.
- [ ] Spring Security/Cache advisors and self-invocation are tested under real proxy configurations.
- [ ] A trusted internal boundary handles metadata-only policy evaluation when reading owners/classifications is needed.
- [ ] Boundaries cover REST, GraphQL, batch, exports, async jobs, downloads, and WebSockets/subscriptions where applicable.
- [ ] Object-level and field-level authorization are cleanly separated; DTO allowlists never return raw cached entities.
- [ ] `403`/`404`/`503` responses avoid leaking resource existence or policy internals outside contract.

### 39.2. Cache Keys, State, and Tenant Isolation

- [ ] Keys include tenant/resource/variant/policy context whenever output depends on them, using collision-free canonical encoding.
- [ ] Cache regions separate public data, private data, viewer-specific responses, and permission decisions.
- [ ] Cached values hold tenant/resource IDs, schemas, and revisions for defense-in-depth checks.
- [ ] Never let a user key permanently represent changed roles/permissions.
- [ ] Avoid unnecessary raw user IDs/secrets/tokens/cookies in keys, logs, and metric labels.
- [ ] Caffeine stores immutable snapshots; never mutate shared objects in place for field redaction.
- [ ] Redis ACLs/TLS/network restrictions follow least privilege; never treat them as app authorization replacements.
- [ ] Never arbitrarily deserialize mistyped/wrong-schema cache payloads; enforce type and size guards.

### 39.3. Revocation and Consistency

- [ ] Define **revocation latency SLOs** per resource class; know when strict fail-closed is required.
- [ ] Positive ALLOW caches carry bounded TTL/lease/`policyRevision`; never extend `validUntil` on hits.
- [ ] IAM/origin timeouts never turn `INDETERMINATE` into ALLOW.
- [ ] Policy revision floors come from a trusted source; handle Redis failover/lost floors/replays.
- [ ] Grant/revoke events use after-commit delivery, idempotency, out-of-order defense, and lag monitoring where required.
- [ ] Pod offline/reconnect and missed L1 Caffeine invalidations have reconciliation or revalidation.
- [ ] `dataRevision`, `aclRevision`, and cache generations are managed separately; late loaders cannot write backward.
- [ ] Define TOCTOU/lease semantics for long downloads and streaming.
- [ ] When classification changes PUBLIC → PRIVATE, CDN/HTTP caching stops sharing responses immediately per contract.

### 39.4. HTTP, Privacy, and Operations

- [ ] Responses with sensitive data use appropriate HTTP cache policies, typically `no-store`; verify through real CDN/proxies.
- [ ] `Vary`/ETag/304 match exact variants and **never bypass authorization** on conditional requests.
- [ ] Cookies/sessions/logout and browser/offline storage are evaluated against the threat model.
- [ ] PII in Redis/Caffeine/logs/heap dumps/backups has retention, encryption, access controls, and deletion/purge policies.
- [ ] Cache debug/admin endpoints are protected; never expose raw values or keys.
- [ ] Security audits record decisions/revisions/cache tiers without logging full tokens or payloads.
- [ ] Metric labels have bounded cardinality and exclude direct emails, invoice keys, or subject IDs.
- [ ] When the policy service is slow, enforce bounded calls and fail closed; neither flood IAM nor accept infinite stale ALLOW.
- [ ] Incident runbooks prioritize stopping leaks, scoping blast radius, patching boundaries, testing hit/miss/revoke, and meeting privacy obligations.

### 39.5. Mandatory Tests

- [ ] Test ALLOW on misses and hits; assert authorization always executes.
- [ ] Test populating cache as user A then switching to unauthorized user B.
- [ ] Test revoking A then reading on a **hit**, not just a miss.
- [ ] Test two tenants sharing the same resource ID plus delimiter/normalization edge cases.
- [ ] Test role downgrades changing field sets while user ID stays unchanged.
- [ ] Test expired ALLOW and `minPolicyRevision` floors higher than cached evidence.
- [ ] Test IAM timeouts, open circuit breakers, missing revision floors, and Redis failovers.
- [ ] Test multi-pod Caffeine L1 when one pod drops revocation events.
- [ ] Test out-of-order/duplicate revocation events and stale-loader publishes.
- [ ] Test Hibernate query cache/RLS/list counts/pagination using two differently privileged principals.
- [ ] Test CDN/browser private responses, `304`, and cookie/authorization header variants.
- [ ] Test batch/export/download/job/subscription flows before and after revocation.
- [ ] Test data minimization and serializer field additions across schema changes.
- [ ] Maintain security regression suites over real API paths, not just isolated `AccessEvidencePolicy` unit tests.

## 40. Conclusion: Caches May Only Accelerate Access, Never Grant It

High-level decision flow:

```mermaid
flowchart TD
    R["Request"] --> I["Authenticate identity and trusted tenant"]
    I --> P["Authorize subject + action + resource + context"]
    P -->|DENY| X["Disclose no content"]
    P -->|UNKNOWN / strict| Y["Fail-closed; 503 or contract-specific"]
    P -->|ALLOW per valid evidence| C["Caffeine / Redis / source"]
    C --> V{"Snapshot matches tenant/id/schema/revision?"}
    V -->|No| Z["Reject / authoritative re-read"]
    V -->|Yes| F["Apply field-level authorization + DTO allowlist"]
    F --> H["Response private/no-store if sensitive"]
    A["Revoke/share/change ownership"] --> O["ACL commit + policy revision"]
    O -. "Invalidate / revision floor / replay" .-> P
```

In **DATA_CACHING**, a quality cache architecture must lower latency and origin load using cache keys, TTL, eviction, invalidation, stampede prevention, and distributed state, **without trading away correctness and access control for hit rates**. Caffeine L1, Redis L2, Spring Cache, Hibernate query caches, and HTTP CDNs optimize different layers; none of them replace **authenticating principals, deciding permissions at the data usage boundary, checking tenants/resources, filtering fields, and honoring revocation contracts**.

**Remember:** A cache hit is a technical event, not proof of authorization. Even when a resource sits in cache, new callers must still prove permission; revoked callers must never read merely because TTL remains; during IAM failures, the app must never unconditionally reuse stale ALLOW; and when data crosses CDNs/browsers/exports, permissions must hold at every distribution boundary. A system is truly safe only when **every hit, miss, stale, and fallback path obeys the same permission policy**, verified through realistic multi-tenant, role-change, revocation, failover, and race testing.
