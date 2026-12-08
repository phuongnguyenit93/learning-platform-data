# Ordering Permission Checks Relative to Transactions and Caching in Aspects (AOP)

## 1. Why Is Advice Ordering a Security Issue?

In Aspect-Oriented Programming (**AOP**), multiple aspects may apply to the same join point: access control, transaction management, caching, tracing, timing, and error handling. Each aspect may be correct in isolation, yet their **composition order** determines what the caller actually observes.

Consider a call `readDocument(user, id)`. If a cache aspect returns a result **before** the authorization aspect runs, an unauthorized user can receive data warmed in the cache by an authorized user. Conversely, checking permissions before opening a transaction can save resources, yet if the permission decision depends on mutable data, checking outside the transaction can create a **time-of-check to time-of-use (TOCTOU)** gap.

Key lesson: **every path returning protected data must pass through a valid permission check, while state and transactions are managed consistently per the business contract**. There is no single order that is always right for every API. You must choose based on what data is protected, where policies live, consistency levels, cache semantics, and side effects.

This lesson covers **general AOP**, including join points, pointcuts, around advice, composition, proxies/weaving, and testing. Runnable Java 17+ examples use decorators and an interface proxy-like boundary to clarify execution order; no specific AOP library is required.

### 1.1. Concepts to Distinguish

- **Authentication:** identifies the caller. Principal/identity must come from a trusted context; never trust a client-supplied `userId` parameter.
- **Authorization:** determines whether the principal is allowed to perform an **action** on a **resource** in the **current context**, e.g., `(subject, action, resource, tenant, policyVersion)`.
- **Aspect/advice:** code executing at a join point; around advice can invoke `proceed()`, alter exceptions/returns, or skip invoking business logic entirely. Thus, misordered advice can create security vulnerabilities.
- **Transaction:** consistency/commit/rollback scope supported by the data source. A database transaction does not automatically make remote calls or queues atomic.
- **Cache:** temporary storage for results or decisions. A **result cache** holds business data; an **authorization-decision cache** holds allow/deny decisions; the two have different keys, TTLs, and invalidation requirements.
- **Policy Enforcement Point (PEP):** where allow/deny is blocked and enforced; **Policy Decision Point (PDP):** where rules are evaluated. An aspect can act as a PEP, but should not be the sole protection guarding every access path to critical data.

## 2. Reading Advice Order Using the Nesting Model

The notation `A -> T -> C -> B` corresponds to **Authorization -> Transaction -> Cache -> Business**. The left side is the *outer* layer and runs first on entry; the return path runs in reverse.

~~~text
A.before
  T.begin
    C.lookup
      B.execute (on cache miss)
    C.store (if valid)
  T.commit/rollback
A.after
~~~

If `C` returns immediately on a cache hit, layers **inside `C` do not run**. If the order is `C -> A -> T -> B`, a cache hit can bypass both `A` and `T`:

~~~text
C.lookup -> HIT -> return
            |
            +-- A.check DOES NOT run
            +-- T.begin DOES NOT run
            +-- B.execute DOES NOT run
~~~

On a cache miss, the inner chain does run, causing different behavior between a "cold cache" and a "warm cache." This is why tests run only against an empty cache are **insufficient** to verify access control.

### 2.1. "Outside" Advice Does Not Automatically Mean "Safe"

Putting `A` on the outside is still insufficient if `A` only checks a generic account type or ignores the real resource/action. For instance, "user is logged in" is not the decision "user may view document X." Resource-level conditions (object-level authorization), tenant boundaries, field scopes, and permission revocation timing must all be defined.

Likewise, if `A` checks permissions against stale metadata, the transaction inside `A` may operate on changed data. Choose corresponding consistency measures: recheck after reading fresh state, locks/versions, database constraints, or placing checks inside the same transaction when needed.

## 3. Common Arrangements and Trade-Offs

| Chain from Outside to Inside | Does a Cache Hit Pass Permission Check? | When Is the Transaction Opened? | Notes |
| --- | --- | --- | --- |
| `A -> T -> C -> B` | Yes | Before cache lookup | Easy to reason about; cache hits still pay transaction overhead; must guard against caching uncommitted data |
| `A -> C -> T -> B` | Yes | Only on cache miss | Optimizes reads if `A` checks permissions accurately before cache and hits meet consistency contract |
| `T -> A -> C -> B` | Yes | Before authorization | Suitable when `A` needs the same snapshot/lock; denial must cleanly close/rollback the transaction |
| `C -> A -> T -> B` | **Not guaranteed** | Only on miss | Dangerous if `C` is shared and cache hits return protected data without checking |
| `T -> C -> A -> B` | **Not guaranteed** | Before cache | Opening a transaction does not fix `A` being skipped on cache hits |
| `A -> T -> B -> C` | Depends on join point | Depends on rest | This notation only makes sense if `C` is intercepted at a clear data-return/operation point; do not apply mechanically to all advice |

**Do not treat the table as a rigid formula.** A cache holding only public content may not need per-user permission checks. A cache partitioned by principal still must handle permission revocation. A long transaction opened before all checks can create heavy overhead/lock contention. Right decisions flow from protection boundaries and API specifications.

### 3.1. A Typically Reasonable Order for Simple Queries

When a resource has stable policies and permission checks do not depend on business transactions:

~~~text
trusted identity / policy
         |
         v
authorization (A)
         |
         v
shared result cache (C)
         |
         +-- HIT  -> result already authorized for this caller
         |
         +-- MISS -> transaction/read (T + B) -> cache/store -> result
~~~

This is the `A -> C -> T -> B` pattern. Benefits: every result passes through `A`, and cache hits avoid opening transactions. Conditions: `A` must truly evaluate permissions for the **current** resource and action, the cache must not leak sensitive metadata before `A`, and cached contents must remain valid under the consistency contract.

If data/permissions change within the same transaction, move the relevant decision logic into the guaranteed consistency zone and consider `T -> A -> C -> B` or `A -> T -> A_recheck -> C -> B` by design. Re-checks must use an authoritative state source, not merely a stale decision cache.

## 4. Permission Checks Before Cache: Minimum Requirements

A cache aspect typically operates like this:

~~~text
lookup(key):
    if cached value exists: return immediately
    else: call proceed(), store value, return
~~~

When the cached value is protected data, **you cannot safely place the cache outside `A`** simply because the initial cache population was authorized. For example:

1. Alice is allowed to read `report-7`; on first call, cache misses; authorization advice allows it and caches the result.
2. Bob is not allowed to read `report-7`.
3. Bob calls the same method; a cache keyed only by `report-7` hits and returns data, so the inner authorization advice never executes.

This is **cache authorization bypass**. Tests verifying only that Alice succeeds and Bob is denied on an empty cache miss this flaw.

### 4.1. Should Principal Be Included in the Cache Key?

Keying by `(tenant, principal, resource, action, representation)` reduces the risk of one user hitting content meant for another; however, **correct keys do not replace permission checks**:

- The same principal's permissions can be revoked while the entry is still live.
- The principal may change roles, attributes, memberships, or session scopes.
- Two users with the same role may be permitted to see different data fields.
- A cache key might omit tenant or policy version, causing data collisions.
- The backend source may update sensitive state before TTL expires.

For data differing only by tenant, partition by tenant and check permissions before returning results. For personalized data, enforce representation/authorization scoping and proper invalidation policies. In complex systems, it is safer to treat caches as **untrusted result sources until validated against current access policies**.

### 4.2. Decision Caching vs. Content Caching Are Two Different Decisions

**Decision cache** stores policy outcomes such as `allow(subject, action, resource, context)`. Keys may require policy version, current permissions, tenant, resource version, and context (such as validity time). Stale "allow" decisions can leak data after revocation.

**Result cache** stores body/DTO/fragments; keys may depend on resource version, locale, representation, and tenant. It does not inherently know whether the principal still holds permission.

If `A` consults a decision cache internally, ensure the decision cache has TTL/invalidation matching permission revocation requirements. Short TTLs shrink the stale window rather than guaranteeing immediate revocation. For immediate revocation needs, consider policy versions, reliable invalidation events, centralized decision sources, or denying when fresh decisions cannot be retrieved per contract.

### 4.3. Do Not Leak Metadata Before Authorization

Even when results are denied, cache keys, "not found" messages, and response times can disclose whether a resource exists. Standardize 403/404 semantics per contract and threat model, avoid logging sensitive keys, control response timing if inference channels matter, and do not emit ETags/sizes/metadata before permission checks.

In distributed caches or CDNs, HTTP metadata for personal data needs proper `Cache-Control` and partitioning/no-shared-cache enforcement as required. Application-layer permission checks do not protect an external caching tier that bypasses the application.

## 5. Should Transactions Open Before or After Authorization?

### 5.1. Checking Before Transaction Enables Early Rejection

If policy can be determined from trusted info independent of transactional state (e.g., caller lacks a required role), checking before `T.begin` helps:

- Avoid tying up connections, transaction slots, or locks for denied requests.
- Avoid hitting business databases when requests are clearly invalid.
- Reduce wasted side effects, lower load during excessive attacks, and uphold "deny before work."

When authorization fails, business logic, cache, and inner transactions **do not execute**. This property should be tested with counters/mocks across both cache hit and miss paths.

### 5.2. Checks Needing Consistent Data Can Live Inside the Transaction

Consider approving a payment order when the approver is still a member of the approval group and the order remains in `PENDING` state. Both conditions can change concurrently.

~~~text
t0: A reads user as approver -> allow
t1: administrator revokes permission
t2: transaction executes approve based on t0 decision
~~~

If the contract demands that revocation take effect for operations at `t2`, the decision at `t0` may be insufficient. Solutions depend on the database and consistency model: read/lock conditions inside the transaction with appropriate isolation; check versions and optimistic concurrency; lock data when needed; enforce predicates directly in update statements; or apply datastore constraint protections. **Merely opening a transaction does not eliminate TOCTOU**: isolation level, read timing, locked records, and event ordering contracts determine safety.

A reasonable order can be **two-tiered**:

1. Cheap preliminary check before opening the transaction (authenticated, valid tenant, baseline role).
2. Open transaction.
3. Read current state and run authorization bound to resource/action.
4. Execute business logic with concurrency constraints, commit, and emit side effects per rules.

You do not necessarily have to run the exact same authorization function twice; each checking layer can serve a distinct role. What matters is that final decisions depending on mutable data stay consistent with the permitted operation.

### 5.3. Denial and Rollback

If `T` wraps outside `A`, denial happens after `begin`. The transaction adapter must terminate cleanly per contract: rollback or finish without committing any change. Never "commit anyway" just because an exception was swallowed by another advice.

For transactions that wrote temporarily and then failed authorization, rollback reverses only changes **actually belonging to that transaction**; it cannot automatically undo emails, HTTP requests, or messages already sent outside the transaction. The system must control side effects and publish events after commit, using outbox/compensation if needed.

If access-denial audits must persist even when business transactions roll back, audit writes require an explicitly designed independent storage scope—never place audits inside a transaction that will roll back and assume they saved successfully.

## 6. Caching in Transactions: Reads, Writes, and Commits

### 6.1. Do Not Publish Uncommitted Results

A cache advice may store a result when `proceed()` returns, yet an outer transaction may still roll back afterward. If cached values reflect uncommitted state, others can read **phantom successes** or rolled-back data.

~~~text
Transaction T.begin
  Business.update -> new value, uncommitted
  Cache.put(newValue) -> others can see it
T.commit -> fails, rolls back
Cache still holds wrong newValue
~~~

Distinguish caching **read** values (which may be cached from a policy-stable snapshot) from **write** paths. For mutations, issue cache invalidation/updates **after successful commit** or use cache/transaction integration that defers publishing and handles failures. Cache flushing must have clear ordering and recovery; an "after commit" callback lost to a process crash still needs eventual consistency or outbox strategies if required.

### 6.2. Is Skipping Transactions on Cache Hits Always Safe?

No. If an operation requires strong consistency and reads data tied to current transaction state (especially right after a recent mutation), a cache hit may fail to satisfy read-your-writes or promised consistency levels. Some APIs only accept database data within a transaction sharing the same snapshot.

If the API allows eventual consistency, `A -> C -> T -> B` can be effective: cache hits pass authorization and return without spending a transaction. If the API requires a specific snapshot, transactions may need to encompass selection/read logic, or caches must be bound to snapshot/version. Never pick an order just to make "the cache fastest."

### 6.3. Invalidation After Permissions or Data Change

When a resource changes owner, moves tenants, is deleted, updates ACLs, or becomes confidential:

- Invalidate/update the relevant policy **decision cache**, not only the data cache.
- Invalidate/update the **result cache** or use versioned keys when representations change.
- Do not rely on TTL as a promise of immediate revocation if the contract requires instant revocation.
- Avoid races: a stale invalidation callback arriving after a newer update can revert the cache to old state without versioning/ordering.
- If using multi-tier caches (local + remote + CDN), verify policy-change propagation across **all tiers**.

A cache version may need namespacing by policy epoch or tenant version. This is a design tool; version assignment must come from a managed consistent source, not generated independently per node.

## 7. Java 17+ Example: Safe Ordering vs. Bypass-Causing Ordering

The example below simulates a document-reading service. Document `report` may only be read by principal `alice`. Decorators act as **around advice**: `Authorization` checks permissions, `Transaction` simulates begin/commit, `Cache` stores contents by document key, and `Store` reads data while guarding itself as an additional defense line.

> **Scope note:** string principals and print-log transactions are solely for learning ordering. This is neither real authentication nor a real database transaction. In real applications, principals must come from trusted sources and permission checks must exist at the datastore/domain where appropriate.

Save as `AspectOrderDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;

public class AspectOrderDemo {
    interface Documents {
        String read(String principal, String documentId);
    }

    static final class Policy {
        static void requireRead(String principal, String documentId) {
            if (!"alice".equals(principal)
                    || !"report".equals(documentId)) {
                throw new SecurityException("access denied");
            }
        }
    }

    static final class Store implements Documents {
        @Override
        public String read(String principal, String documentId) {
            Policy.requireRead(principal, documentId);
            System.out.println("store read");
            return "confidential";
        }
    }

    static final class Authorization implements Documents {
        private final Documents next;
        Authorization(Documents next) {
            this.next = next;
        }
        @Override
        public String read(String principal, String documentId) {
            Policy.requireRead(principal, documentId);
            System.out.println("auth allow");
            return next.read(principal, documentId);
        }
    }

    static final class Transaction implements Documents {
        private final Documents next;
        Transaction(Documents next) {
            this.next = next;
        }
        @Override
        public String read(String principal, String documentId) {
            System.out.println("tx begin");
            try {
                String result = next.read(principal, documentId);
                System.out.println("tx commit");
                return result;
            } catch (RuntimeException error) {
                System.out.println("tx rollback");
                throw error;
            }
        }
    }

    static final class Cache implements Documents {
        private final Documents next;
        private final Map<String, String> values = new HashMap<>();
        Cache(Documents next) {
            this.next = next;
        }
        @Override
        public String read(String principal, String documentId) {
            String existing = values.get(documentId);
            if (existing != null) {
                System.out.println("cache hit");
                return existing;
            }
            System.out.println("cache miss");
            String loaded = next.read(principal, documentId);
            values.put(documentId, loaded);
            return loaded;
        }
    }

    public static void main(String[] args) {
        Documents safe = new Authorization(
                new Transaction(new Cache(new Store())));

        System.out.println("SAFE:");
        System.out.println("alice=" + safe.read("alice", "report"));
        try {
            safe.read("bob", "report");
        } catch (SecurityException rejected) {
            System.out.println("bob=DENIED");
        }
        System.out.println("alice-again=" + safe.read("alice", "report"));

        // Intentionally pick the WRONG ORDER to show cache bypass risk.
        Documents unsafe = new Cache(
                new Authorization(new Transaction(new Store())));

        System.out.println("UNSAFE:");
        System.out.println("alice=" + unsafe.read("alice", "report"));
        System.out.println("bob=" + unsafe.read("bob", "report"));
    }
}
~~~

Compile/run with JDK 17 or higher:

~~~bash
javac AspectOrderDemo.java
java AspectOrderDemo
~~~

**Exact stdout:**

~~~text
SAFE:
auth allow
tx begin
cache miss
store read
tx commit
alice=confidential
bob=DENIED
auth allow
tx begin
cache hit
tx commit
alice-again=confidential
UNSAFE:
cache miss
auth allow
tx begin
store read
tx commit
alice=confidential
cache hit
bob=confidential
~~~

In the `Authorization -> Transaction -> Cache -> Store` chain, Bob is denied **before** the transaction and cache. Alice's second call hits the cache yet still goes through authorization, because layer `A` is on the outside.

In the **intentionally wrong** `Cache -> Authorization -> Transaction -> Store` chain, Alice warms the cache first; when Bob calls the same key, `Cache` returns `confidential` immediately. Both `Authorization` and the extra check inside `Store` are skipped. This is an educational example of a real vulnerability: **inner domain defenses can still be bypassed if an outer layer returns protected content**.

The example uses a cache shared by `documentId` to expose the flaw; never deploy the `UNSAFE` arrangement in real systems. A production-ready cache must also handle tenant partitioning, representations, permission updates, versioning, TTL, consistency, sizing, eviction, and thread safety.

In the demo, `Transaction` only prints messages; it cannot commit/rollback database records. Thus, `tx commit`/`tx rollback` lines illustrate around-advice ordering, not real durability or isolation.

## 8. When Authorization Needs a Transaction or Needs to Read the Resource

Not every policy can be evaluated from principal and ID before touching data. Some policies require:

- User must be the document's current owner, and the owner lives in the data row.
- An order can only be edited in `DRAFT` state.
- Membership or permissions depend on an ACL table that changes over time.
- Only someone holding a valid lease may update.
- Two objects transferring tenants must obey a consistent transaction.

In those cases, "check before read" does not mean never reading metadata: **minimal data may be read within a trusted scope to make the decision**, without returning protected body/metadata to the caller. The policy evaluation point must be permitted to read necessary data even if the caller lacks full viewing rights on the object.

### 8.1. Two Control Layers in Practice

~~~text
Authenticate + coarse policy
            |
            v
Open transaction / establish snapshot
            |
            v
Read resource state for authorization (trusted internal read)
            |
            v
Check object-level access using current state
            |
           / \
       Deny   Allow
        |       |
    rollback   operation + cache policy + commit
~~~

Benefit of early checking: drops clearly invalid requests without allocating a transaction. Benefit of in-transaction checking: decides using state tied to the operation. Still, transactions alone do not guarantee permissions are not revoked elsewhere if policies live outside transactional scope or isolation does not protect predicates. Specify **at which point** policy is deemed valid and how long a revocation window is acceptable.

### 8.2. Preventing TOCTOU with Conditions on the Write Operation

If an "approve" action is permitted only when `owner = actor` and `status = PENDING`, separating `SELECT`/`authorize` and an unconditional `UPDATE` can race. Consider conditional update statements, optimistic version checks, or appropriate locking, then verify the affected row count.

Conceptual SQL example (must be adapted to actual schema/engine and policies):

~~~sql
UPDATE requests
SET status = 'APPROVED',
    version = version + 1
WHERE id = :request_id
  AND owner_id = :actor_id
  AND status = 'PENDING'
  AND version = :expected_version;
~~~

If 0 rows are updated, you cannot immediately tell whether the cause was "not found," "unauthorized," "invalid state," or "version conflict." The API must map status accurately without disclosing protected data existence out of contract. The SQL example does not replace other tenant/permission checks if business logic demands them.

## 9. Cache Keys, Tenant Partitioning, and Field-Level Permissions

### 9.1. Defining Cache Keys Semantically

A result cache key should not blindly take the first method parameter and assume all callers are identical. Consider:

- **Tenant:** if IDs are only unique per tenant, the key must include the verified tenant ID.
- **Resource:** object ID, version, or revision.
- **Representation:** language, format, or permitted visible fields.
- **Authorization context:** if content actually differs by role/user, partition by verified principal/role/scope or avoid caching that representation.
- **Consistency requirement:** committed version, policy epoch, or snapshot token when required by contract.
- **Negative results:** cache "not found"/"denied" errors carefully because they can become stale and risk distinguishing resource existence.

Never put raw access tokens, passwords, or authentication secrets into keys or logs. Obtain principal/tenant from trusted context; when principals vary per session, keys need stable rules and lifecycle controls.

### 9.2. Caching Permission-Filtered Objects

A search API returning a document list may filter by the caller's permissions. Caching the entire list result keyed only by the query string and serving it to everyone leaks the list. You can cache public IDs/non-sensitive metadata and filter by permissions at return time, or cache per exact scope. If filtering by permission first and caching the "allowed list," policy revocation and scope changes still require invalidation.

For **field-level authorization**, the same resource can return different fields per role. Caching a full DTO and filtering outside requires ensuring all serialization/export paths pass through the filter, and preventing sensitive objects from reaching logs or callbacks. If a field depends on time/token, caching the representation may need to be avoided entirely.

## 10. Transactions and Caching on the Write Path

In commands like `updateDocument`, the goal is not merely stopping Bob from reading by mistake, but also preventing an unauthorized write from creating side effects.

### 10.1. A Safer Lifecycle for Mutations

1. Authenticate caller, run preliminary role/tenant checks.
2. Open an appropriate transaction.
3. Read resource state, enforce object-level authorization against consistent state.
4. Check invariants and concurrency; write data.
5. Commit; only after successful commit trigger cache invalidation/updates and external events per contract.
6. On rollback, do not publish new results/cache entries; write denial or error audits via an independent storage mechanism if required.

If cache advice writes immediately when the domain method returns while an outer transaction has not committed, the cache may hold nonexistent state. If transaction advice runs after a callback emits an external event, rollback cannot retract that event either. Identify the **true commit point** and **side-effect owner**.

### 10.2. Post-Commit Races Also Exist

The pattern "DB commit -> invalidate cache" leaves a window where stale cache entries still serve. If strict consistency is required, design versions/leases/fencing tokens, coordinate invalidation protocols, or choose not to cache critical paths. Do not treat invoking a post-commit callback as an absolute guarantee when a process can crash in between.

Using an outbox for reliably publishing events is one option, yet an outbox does not fix cache hits bypassing authorization: they are two distinct issues.

## 11. Defending Against Side Channels and Application Errors

**Control-flow correctness** does not automatically guarantee zero leaks:

- **Timing:** cache hit/miss latencies may differ. If an unauthorized caller can observe the difference before denial, they may infer resource existence.
- **Exception mapping:** an outer wrapping advice could convert `AccessDenied` into a cached fallback value, defeating denial.
- **Logging/auditing:** do not print full resource bodies, ACLs, tokens, or user-specific cache keys to diagnose a denial. Audits should capture action type, authenticated actor, outcome, and timestamp per separate rules.
- **Status codes:** some APIs intentionally avoid distinguishing 403/404 to prevent object-existence disclosure; this rule must remain consistent across cache hits and misses.
- **Data serialization:** do not cache sensitive objects and let another serializer output them before redaction.
- **Error caching:** do not share exception caches by resource ID if error messages contain user-specific content.

If rate limiting sits outside authorization to block abuse early, it must have its own key/scope contract and must not fetch or emit protected content. An IP or session limit at the front door is different from object-level resource authorization.

## 12. Aspect Composition, Pointcuts, and Bypass Paths

### 12.1. Pointcuts Must Apply at the Right Boundary

An advice using a `get*` naming convention pointcut can miss `download`, `export`, or direct internal calls; an overly broad advice can intercept public metadata reads and add overhead. With proxies, calls not going through the proxy (e.g., a self-call from the target object) may not trigger advice; weaving mechanisms have different join point sets and must be checked separately.

Do not let authorization invariants live **solely** in an easily bypassed layer. Service/domain checks and datastore enforcement such as row-level security may be needed where appropriate. They are additional defense layers, still must be configured/tested properly, and caches outside them must be controlled.

### 12.2. Explicitly Defining Advice Ordering

Multiple aspects can declare priority/order; ordering details depend on the AOP mechanism. What matters is verifying via **integration tests on actual ordering**, including:

- Which advice runs before `proceed()` and after `proceed()`?
- Does any advice skip `proceed()` due to cache hit, denial, open circuit, or fallback?
- Does retry call `proceed()` multiple times, causing authorization/transactions to run multiple times or skip individual attempts?
- At which layer are exceptions caught/translated? Could a denial be swallowed by an outer fallback advice?
- Do async callbacks emit results from an unchecked path?

Specifically, changing `A -> C` to `C -> A` is a **security behavior change** even if neither aspect's body changed. Review and test it as a security-sensitive change.

### 12.3. Async and Streaming Issues

With `Future`/`CompletionStage`, wrapping the call returning the handle does not necessarily protect every moment results are produced and emitted. If callbacks or workers later access resources in another context, define whether permissions apply at **submit time** or **execution time**, how principals propagate, and when rechecks happen. Never automatically "carry" `ThreadLocal` across threads.

With streams, permissions may need checking when opening the subscription and/or each time items are emitted if policies can be revoked mid-stream. A stream element cache placed outside enforcement can leak data after a subscriber loses permission. Define stream cancellation/closing and data redaction along the exact lifecycle.

## 13. Focused Testing: Cache Hits, Denials, and Isolation

To verify ordering, test at least **the same resource with two differently privileged principals** and force transitions from cache miss to hit.

| Scenario | What Must Be Proven |
| --- | --- |
| Alice allowed, cache miss | `A` runs; store is called only after allow |
| Bob denied on empty cache | No unauthorized data fetched; no mutation started |
| **Alice warms cache, Bob requests same key** | **Bob is still denied; cache hit does not bypass `A`** |
| Bob denied, Alice requests again | Cache is not poisoned; Alice gets valid result |
| Alice loses permission after cache warmed | Recheck/invalidation per revocation contract; no unauthorized data returned |
| Two tenants share identical document ID | No cross-tenant cache hit |
| Same user, different scope/representation | No out-of-scope fields leaked |
| Cache miss followed by transaction rollback | No uncommitted value published |
| Update succeeds then invalidation fails | System detects/recovers per consistency contract |
| Authorization needs mutable ACL | Evaluated against consistent state, avoiding TOCTOU |
| Outer advice returns fallback | Does not turn denial into success |
| Self-call or async path bypasses proxy | Policy still enforced at trusted boundary |
| High load, high concurrency | Proper cache/transaction synchronization; no race leaks or stale contexts |

### 13.1. Exact Ordering Tests

Use fake `Authorization`, `Transaction`, `Cache`, and `Business` recording a structured event log. Assert specific expected sequences:

~~~text
DENY:
A.check -> A.deny
(no T.begin, C.hit, B.execute seen)

ALLOW + CACHE_HIT:
A.check -> A.allow -> C.hit -> return
(no T.begin needed if order is A -> C -> T -> B)

ALLOW + CACHE_MISS:
A.check -> A.allow -> C.miss -> T.begin
  -> B.execute -> T.commit -> C.publish/return
~~~

The `C.publish` line is **illustrative logic**: for caching read results from a read-only transaction, storing in cache may occur after the result is confirmed. For mutations, wait for commit/invalidation per its own mechanism; do not force every cache type onto the same hook.

### 13.2. Use Concurrency Tests Instead of Guessing with Sleeps

TOCTOU appears only when operations interleave. Use `CountDownLatch`, `Phaser`, fake clocks, and controlled transaction boundaries to:

1. Pause after `A` reads permissions.
2. Revoke or modify permissions/resources on another thread.
3. Allow the transaction to proceed.
4. Assert the system behaves per the chosen contract: deny, retry with new version, or execute under an accepted snapshot.

Contracts regarding revocation and snapshots must be explicitly specified; otherwise a test that simply "expects deny" could fail on a system intentionally permitting already-started operations to finish.

## 14. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Remedy |
| --- | --- | --- |
| `Cache -> Auth` with shared sensitive data cache | Cache hits bypass permission checks | Move enforcement outside cache, or verify permissions on all return paths |
| Trusting cached "allow" without invalidation | Revoked permissions still grant access | Policy version/expiry/invalidation/authoritative checks per assurance level |
| Using client-supplied user ID in cache key as "security" | Identity spoofing, cross-user leaks | Trusted principal, real policy checks |
| Intercepting only at proxy while datastore allows direct calls | Bypass paths violate policy | Strengthen protection at trusted boundaries, check self-calls |
| Thinking opening a transaction eliminates TOCTOU | Permissions can still change after check | Isolation/locks/versions and constraints on writes |
| `Cache.put` before transaction commit | Rolled-back data gets served | Write/invalidate after commit with recovery |
| Expecting every denial to roll back "the entire system" | External side effects are not undone | Design realistic scopes, audits, and compensation |
| Denial converted by outer fallback into cached value | Unauthorized access looks like success | Preserve access-denied semantics |
| Testing only cold caches | Misses authorization flaws | Test warm-cache cross-principal/cross-tenant |
| Measuring only successful requests | Blind to denials, attacks/abuse | Categorized deny metrics and policy audits without data leaks |

## 15. Pre-Production Design Checklist

1. **Protected unit:** identify action, resource, tenant, fields, and trusted principal source.
2. **Decision point:** where does `A` obtain policy, which snapshot/version is used, and what revocation latency is acceptable.
3. **Every data-return path:** cache hits, misses, fallbacks, streaming, async, and error paths all obey policy.
4. **Actual ordering:** document outer/inner advice and which ones can skip `proceed()`.
5. **Transaction boundary:** does permission checking need to be inside the transaction; which isolation/locking/optimistic version applies; is auditing scoped separately.
6. **Cache semantics:** result cache vs. decision cache, key components, TTL, and invalidation after policy/data changes.
7. **Commit and publish:** avoid caching uncommitted results; ensure post-commit callbacks and failure recovery plans.
8. **Anti-bypass:** direct callers, self-calls, background workers, database exports, CDNs, and other endpoints analyzed.
9. **No leaks:** timing, errors, logs, ETags, cache keys, bodies/metadata follow the same disclosure policy.
10. **Regression tests:** warm-cache cross-principal, cross-tenant, policy revocation, rollback/invalidation, TOCTOU, and composition order.

A practical rule of thumb: **access control must cover cached data retrieval paths; transactions must cover operations needing state consistency guarantees; and caches must emit only data valid for both permissions and publishable state**. Advice ordering is part of the security and consistency model, so it must be specified and verified just like business behavior itself.
