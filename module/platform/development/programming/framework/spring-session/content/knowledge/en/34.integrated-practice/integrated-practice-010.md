# Reproducing Concurrent Updates and Evaluating Save Policies

A user can open multiple tabs, a browser can fire multiple AJAX requests concurrently, and a load balancer can route those requests to different application instances. When those requests share a single session ID, they can read the same session state and then write back divergent versions. The outcome can be lost updates, stale attributes overwriting newer ones, or a logout racing against a request saving the session.

Spring Session provides save policies such as `SaveMode` and `FlushMode` to control the scope and timing of attribute writes. These policies affect the number of storage operations and help avoid overwriting unrelated attributes. They do not automatically turn a read-modify-write sequence into an atomic operation, do not provide business transactions across all attributes, and do not resolve conflicts when two requests update the exact same value.

This practice constructs a reproducible race condition, compares save policies, and clarifies which data belongs in a session versus which data requires a dedicated atomic update mechanism.

## 1. Session Race Condition Model

Suppose a session has attribute `cartCount = 5`. Two requests A and B carry the same session ID cookie and both read the value 5.

1. Request A reads `cartCount = 5`.
2. Request B reads `cartCount = 5`.
3. A computes `5 + 1 = 6` and saves.
4. B also computes `5 + 1 = 6` and saves after A.

The final value is 6 despite two increment operations. This is a lost update: B's write, based on a stale snapshot, overwrote A's result.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Session repository

    A->>R: findById(sessionId)
    R-->>A: cartCount = 5
    B->>R: findById(sessionId)
    R-->>B: cartCount = 5
    A->>A: Compute 5 + 1 = 6
    B->>B: Compute 5 + 1 = 6
    A->>R: save(cartCount = 6)
    R-->>A: saved
    B->>R: save(cartCount = 6)
    R-->>B: saved
    Note over R: Final value = 6, one increment was lost
```

This race can occur even though each request runs on its own thread, even when the repository uses Redis/JDBC, and even when individual Redis hash or database row writes are safe. Atomicity of a single write command does not make the read → compute → write sequence atomic.

## 2. Why Do Multiple Requests Share One Session?

Common scenarios:

- A web page loads multiple APIs in parallel after rendering.
- A user opens multiple tabs and edits the same cart or wizard state.
- A browser retries a request after a timeout while the first request is still running.
- A mobile app sends concurrent requests while syncing data.
- One request updates preferences while another request updates locale.
- Logout or permission changes happen nearly concurrently with a business request.
- Multiple application nodes read/write the same session in a shared store.

Sticky sessions do not eliminate race conditions. They only keep requests on the same node; multiple threads on that node can still update the same session. With a Redis/JDBC shared store, different nodes can also process the same session ID concurrently.

## 3. Distinguishing SaveMode and FlushMode

These two policies answer two different questions:

- `SaveMode` determines which session attributes are written when a session is saved.
- `FlushMode` determines when session changes are pushed to the repository.

### 3.1. SaveMode

Spring Session provides the following options in supporting repositories:

| SaveMode | Scope of Attributes Saved | Notable Impact |
|---|---|---|
| `ALWAYS` | Saves all session attributes | Prone to overwriting stale values of attributes the request did not modify yet held in its snapshot |
| `ON_GET_ATTRIBUTE` | Saves attributes read or modified during the request | May write back attributes that were merely read, allowing a stale snapshot to overwrite newer changes |
| `ON_SET_ATTRIBUTE` | Saves only attributes explicitly set/modified during the request | Reduces redundant writes and lowers the risk of overwriting untouched attributes |

`ON_SET_ATTRIBUTE` is often the default in modern Spring Session Redis configurations, though you should verify the exact default of your version and repository. Never assume all repositories or versions share identical behavior.

Initial session example:

```text
theme = light
locale = en
cartCount = 5
```

Request A changes only `theme`; request B changes only `locale`. If each request writes back the entire stale snapshot, request B could overwrite `theme = light` after A had already saved `theme = dark`. Saving only set attributes avoids writing `theme` from request B when B never touched that attribute.

However, if both A and B modify `cartCount`, both have set the same attribute. `ON_SET_ATTRIBUTE` cannot tell which increment came first and does not merge the two values automatically.

### 3.2. FlushMode

| FlushMode | When Writes Occur | Trade-off |
|---|---|---|
| `ON_SAVE` | Writes when the repository/filter performs save in the request lifecycle | Can batch multiple changes in a request, reducing write calls; changes are not persisted until the save step |
| `IMMEDIATE` | Pushes changes to the repository promptly as session operations occur, per repository semantics | Can increase write calls and make changes visible sooner, but does not provide locking or atomic read-modify-write |

Flush mode affects timing windows and I/O cost. It is not a transaction isolation level. Switching from `ON_SAVE` to `IMMEDIATE` does not fix lost updates on the same attribute if two requests still read the same stale value and write the same computed result.

## 4. Test Configuration with Redis

Example Servlet configuration using the Redis indexed repository:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE)
class SessionConfiguration {
}
```

Vary `saveMode` and `flushMode` between test runs to compare. Keep Redis version, namespace, serializer, session timeout, payload, application build, and node count constant. Check supported annotations and values against the Spring Session version in your project.

With JDBC, inspect the configuration API of `@EnableJdbcHttpSession` and the repository in your exact version. Never copy Redis annotations over to JDBC. Crucially, verify the repository actually applies the tested policies rather than changing a property the repository ignores.

## 5. Preparing the Session Fixture

Create a test session with independent attributes:

```text
theme = light
locale = en
cartCount = 5
lastViewedProduct = P-100
```

Use synthetic data, never production sessions or accounts. Create the session through the application so cookies, resolvers, serializers, and the repository are configured identically to real flows.

Before each scenario:

1. Create a fresh session or reset to the known fixture.
2. Record the session ID strictly for test use; keep it out of shared logs.
3. Confirm initial attributes are accurate.
4. Send two concurrent requests carrying the same session cookie.
5. Wait for both requests to complete.
6. Read the session via a third request and check final values.
7. Repeat enough times to observe reproducibility rather than relying on one lucky run.

When comparing policies, reset data to the exact same fixture before every run. Never reuse a session modified by a previous scenario.

## 6. Reproducing a Lost Update on the Same Attribute

Create a test-only endpoint that performs these steps:

1. Obtain `HttpSession`.
2. Read `cartCount`.
3. Notify the test harness that reading is done.
4. Wait at the barrier until the second request finishes reading too.
5. Increment the read value by one.
6. Write back `cartCount` and finish the request.

Example endpoint logic:

```java
Integer current = (Integer) session.getAttribute("cartCount");
testBarrier.afterRead(); // Use only in integration tests.
session.setAttribute("cartCount", current + 1);
```

`testBarrier` is a test helper using `CountDownLatch` or equivalent synchronization. It must wait until both requests have finished reading before letting either write. Merely adding a random `sleep` does not guarantee reproducing the race reliably.

The test harness fires two real HTTP requests simultaneously with the same session cookie. Run the application on an embedded Servlet container with a thread pool large enough for both requests to reach the barrier. Never put blocking barriers in production code; this is test-only instrumentation.

Once both requests complete, a third request reads `cartCount`. The result is typically 6 instead of 7. Repeat the scenario with each `SaveMode` and `FlushMode` to prove save policies do not replace atomic increments.

## 7. Reproducing Overwrites Across Different Attributes

The second scenario highlights the benefit of `ON_SET_ATTRIBUTE`.

Initial state:

```text
theme = light
locale = en
```

Two concurrent requests:

- A reads the session snapshot and sets `theme = dark`.
- B reads the session snapshot and sets `locale = vi`.

If the repository writes back all attributes from the stale snapshot, the later write can clobber the earlier request's change:

```text
Expected result: theme = dark, locale = vi
Possible result when writing entire snapshot: theme = light, locale = vi
```

With a repository supporting deltas under `ON_SET_ATTRIBUTE`, A writes only `theme` and B writes only `locale`; the two independent changes coexist. With `ON_GET_ATTRIBUTE`, if a request reads both attributes, both may be marked dirty and a stale snapshot can overwrite newer values. With `ALWAYS`, every attribute is written back, making snapshot overwrites more pronounced.

Exact results must be verified on the actual repository implementation in use. Verify with integration tests instead of inferring from policy names.

## 8. Reproducing Read-Only Requests and ON_GET_ATTRIBUTE

Create two requests on the same session:

- A reads `theme`, then another request updates `theme`.
- A never calls `setAttribute` for `theme`.
- A finishes after the other request has already persisted the new value.

With `ON_GET_ATTRIBUTE`, the read attribute may be written back using A's snapshot. With `ON_SET_ATTRIBUTE`, merely reading does not mark the attribute dirty under this policy. This is one reason to evaluate read-heavy endpoints when choosing a save mode.

Not every read incurs the same cost across all repositories. Measure Redis command/SQL counts and confirm save semantics for your specific Spring Session version.

## 9. Conflicts Between Remove and Update

Another race occurs when request A removes an attribute while request B updates it:

1. A reads `cartDraft`.
2. B reads the same `cartDraft`.
3. A calls `removeAttribute("cartDraft")`.
4. B calls `setAttribute("cartDraft", updatedDraft)`.
5. Both requests save in a nondeterministic order.

The final outcome depends on write ordering and repository delete semantics. If this state carries business meaning, do not treat “last write wins” as a safe default rule. Define operation precedence or use versioning/transactions to reject stale updates.

## 10. Comparing SaveMode via a Test Matrix

Run the same fixture and races across each mode:

| Scenario | `ALWAYS` | `ON_GET_ATTRIBUTE` | `ON_SET_ATTRIBUTE` |
|---|---|---|---|
| Two requests edit the same attribute | Lost update possible | Lost update possible | Lost update possible |
| Two requests edit two independent attributes | Likely overwrites other snapshot attributes | Can overwrite if other attributes were read | Reduces overwrites by saving only set attributes |
| Request only reads an attribute | May write back entire snapshot | Read attribute may be written back | Does not write read-only attributes under this policy |
| Request removes an attribute | May save entire snapshot alongside change | May save read and modified attributes | Saves marked changes/deletions |
| Write cost | Usually higher when session has many attributes | Depends on number of attributes read/set | Usually lower when requests touch few attributes |

This table describes general tendencies and semantics, not a substitute for implementation verification. In particular, never use this table to infer that `ON_SET_ATTRIBUTE` protects two concurrent updates to the same attribute.

## 11. Comparing FlushMode

Hold `SaveMode` constant and run separately with `ON_SAVE` and `IMMEDIATE`.

| Criterion | `ON_SAVE` | `IMMEDIATE` |
|---|---|---|
| When backend receives changes | When repository/filter saves | Earlier, as session mutation operations happen |
| Write count | Can batch multiple changes in a request | Can increase due to multiple writes per request |
| When changes appear on other nodes | After the save step | Potentially earlier |
| Lost updates on same attribute | Still possible | Still possible |
| I/O cost | Potentially lower | Potentially higher |
| Failure window | Unsaved changes may be lost if request/process fails before save | Some changes persist earlier, without guaranteeing whole-request success |

With `IMMEDIATE`, a single request may write multiple intermediate states. Subsequent requests might observe incomplete state if the application makes several sequential mutations. Consider this carefully when attributes depend on one another.

`IMMEDIATE` also does not place all operations of a request inside a transaction. When multiple values must update atomically, use an appropriate transaction/storage model rather than relying on flush mode.

## 12. Measuring Outcomes via Backend Operation Counts

Do not record only final values. Collect additional telemetry:

- Number of session lookups.
- Number of session saves.
- Number of attributes written, deleted, or serialized.
- Number of Redis commands or SQL statements per request.
- Bytes read and written.
- p50/p95/p99 latency for requests and repository calls.
- Counts of serialization, timeout, conflict, or retry errors.
- Application CPU, Redis/database utilization, and connection pool wait time.

Example trends to verify:

| Policy | Writes/request | Payload bytes | Risk of overwriting untouched attributes |
|---|---:|---:|---|
| `ALWAYS` | Potentially high | Potentially large | Higher when full stale snapshot is written |
| `ON_GET_ATTRIBUTE` | Proportional to read/set attributes | Medium or high on read-heavy requests | Present if attributes read from stale snapshot are written back |
| `ON_SET_ATTRIBUTE` | Proportional to modified attributes | Typically lower when requests edit few fields | Lower for untouched attributes |

These are tendencies, not measurements. Benchmark with representative payloads and traffic to decide.

## 13. Why SaveMode Does Not Solve Counter Increments

`SaveMode` only decides which attributes are written. It has no idea whether `counter = 6` was computed from `counter = 5` or `counter = 100`. The repository sees a value to store, not the business intent “add one”.

To perform atomic increments, the operation must be expressed at the storage layer or via concurrency control:

- SQL atomic update: `UPDATE ... SET count = count + 1 WHERE id = ?`.
- Optimistic locking: update only when `version` still equals the read value.
- Redis atomic commands such as `INCR`/`HINCRBY`, or a Lua script for multi-step updates.
- Scoped transactions/locks with clear timeouts when multiple related changes are required.

The session can hold `cartId` or `workflowId`; quantities, balances, inventory, or any state that cannot lose updates should reside in a business store with proper atomic semantics.

## 14. Optimistic Locking Example for Business Data

A business table can include a `version` column. On read, the application obtains the current version. On write, the update succeeds only if the version has not changed:

```sql
UPDATE CART_STATE
SET ITEM_COUNT = ITEM_COUNT + 1,
    VERSION = VERSION + 1
WHERE CART_ID = :cartId
  AND VERSION = :expectedVersion;
```

If the updated row count is 0, another request modified the data first. The application can reload and retry within a bounded limit, or return a conflict for the client to retry. For simple increments, a database atomic increment may be even cleaner than reading a count and writing back a new count.

Java example handling the outcome:

```java
int updated = cartRepository.incrementIfVersionMatches(cartId, expectedVersion);

if (updated == 0) {
    throw new ConcurrentCartUpdateException(cartId);
}
```

`ConcurrentCartUpdateException` is a business exception that should map to an appropriate response, such as `409 Conflict` if the client can reload state. Never retry unboundedly, as it can amplify load under high contention.

## 15. When Is a Distributed Lock Needed?

A distributed lock can serialize operations on a session or aggregate, at the cost of added complexity:

- Requires a stable lock key and a bounded lease.
- Must handle processes crashing while holding the lock.
- Needs fencing tokens to prevent an expired owner from continuing writes after its lease expires.
- Needs timeouts and policies when lock acquisition fails.
- Locking per session ID can serialize every request on that session, hurting throughput.
- A Redis lock does not automatically turn separate DB operations into a single transaction.

Use a distributed lock only after identifying a strict critical section with no better atomic update or optimistic locking solution. For most business data, transactions in a dedicated database are far easier to verify than locking the entire session.

## 16. Designing a Repeatable Test Barrier

A reliable race test synchronizes on events rather than sleeping for arbitrary durations.

Helper template for Servlet applications:

```java
final class TwoRequestBarrier {
    private final CountDownLatch readers = new CountDownLatch(2);
    private final CountDownLatch release = new CountDownLatch(1);

    void afterRead() {
        readers.countDown();
        try {
            if (!readers.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Second request did not reach barrier");
            }
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test did not release barrier");
            }
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting at test barrier", ex);
        }
    }

    void releaseAfterBothReadersArrive() throws InterruptedException {
        if (!readers.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Both requests did not read the session");
        }
        release.countDown();
    }
}
```

This is an illustrative helper; in real tests, create a fresh barrier per run, enforce timeouts, release in `finally`, and never share barriers across parallel test cases. The endpoint invokes `afterRead()` only after capturing its snapshot from the session.

Test scenario:

1. Create a session and capture the cookie.
2. Launch two HTTP requests on two executor tasks.
3. Both requests use the same cookie and session ID.
4. The barrier opens only after both have read the initial value.
5. Both write and return responses.
6. The test reads the session back via a fresh request.
7. Record results alongside `SaveMode`/`FlushMode` and repository version.

If using `MockMvc`, verify how the test setup registers the full Spring Session filter and handles concurrency. To verify networking, Servlet container thread pools, and filter lifecycles closer to production, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client.

## 17. Complete Practice Scenario Suite

Run the following tests under each policy:

| ID | Scenario | What to Observe |
|---|---|---|
| C1 | Two requests concurrently increment `cartCount` | Lost updates on the same attribute |
| C2 | Two requests edit `theme` and `locale` | Overwrites across independent attributes |
| C3 | One request only reads, the other updates that attribute | Impact of `ON_GET_ATTRIBUTE` |
| C4 | One request removes, the other sets the same attribute | Delete/update ordering and final semantics |
| C5 | Logout races against a request saving the session | Session invalidation and in-flight requests |
| C6 | Session expires while another request saves | Expiration, stale writes, and repository behavior |
| C7 | Same session accessed across two application nodes | Shared store and cross-node concurrency |
| C8 | Backend slow or failing during save | Timeouts, responses, and retry safety |
| C9 | Small payload vs. many-attribute payload | Serialization cost and write amplification |
| C10 | Many independent sessions updated concurrently | Overall throughput and per-key contention |

Never run C5/C6 against real data. Those scenarios require synthetic sessions and an isolated test backend because they destroy authentication state or delete sessions.

## 18. SaveMode and FlushMode Decision Table

| Need | Approach to Consider | Notes |
|---|---|---|
| Requests usually edit only a few attributes | `ON_SET_ATTRIBUTE` | Reduces writes for untouched attributes |
| App needs to save read attributes due to in-place object mutation | Consider `ON_GET_ATTRIBUTE` or refactor code to explicitly re-set attributes | Measure write amplification and stale-snapshot races |
| Want the whole session saved on every save | `ALWAYS` | Easy to reason about, but increases writes and stale-overwrite risk |
| Want to batch changes until end of request | `ON_SAVE` | Appropriate when durability at the save step is acceptable |
| Need changes pushed early | `IMMEDIATE` | Increases I/O; does not provide atomicity |
| Need counter increments without lost updates | Do not rely on SaveMode/FlushMode | Use atomic updates or optimistic concurrency in business storage |

There is no single best policy for every application. Choose based on how code mutates attributes, payload size, read/write ratio, tolerance for lost edits, and repository characteristics.

## 19. Impact on Spring Security and Logout

`SecurityContext` is commonly stored in the session. If multiple requests update the session concurrently while logout or a session fixation strategy rotates the ID, competing operations can arise:

- Request A is executing business logic with the restored context.
- Request B logs out and invalidates the session.
- Request A finishes late and attempts to save an old session snapshot.

Repository/filter/security integration has specific semantics for invalidation and saving. Never assume an in-flight request is automatically halted when another request logs out the session. Test post-logout requests, in-flight requests, and old session IDs under your actual Spring Security configuration.

Do not use a session attribute like `isAdmin=true` as an independent authorization source when Spring Security authorities can change. Permissions must be verified from authoritative sources, and logout/revocation must have clear semantics across nodes.

## 20. Evaluation by Repository Type

### Redis

- Attributes may be stored as fields inside a Redis session structure.
- `SaveMode` may allow writing only delta attributes depending on implementation.
- `FlushMode.IMMEDIATE` can increase command counts and expose intermediate states earlier.
- Low network latency does not make read-modify-write atomic.
- Redis atomic commands/Lua can serve separate business data, but do not apply automatically to session repository operations.

### JDBC

- Attributes are stored in session/attribute tables per Spring Session's schema.
- Transactions and connection pools affect save latency.
- Two transactions can read the same snapshot and update the same attribute; inspect isolation levels and actual repository SQL.
- Optimistic locking requires explicit version columns/checks; do not assume the default repository checks versions per attribute.
- Avoid using sessions as business aggregates requiring complex transactions.

### Custom Repositories

- Determine whether updates are snapshot-based or delta-based.
- Determine how attribute removal is persisted.
- Check whether versioning/CAS exists.
- Check whether multi-attribute updates are transactional.
- Check whether a stale save from an older request can overwrite a newer write.
- Check whether concurrent session expiration/deletion is handled during save.

## 21. Reading Results and Deciding Policy

A minimal comparison report should include:

| Measurement Group | Metrics to Record |
|---|---|
| Correctness | Final outcomes of C1–C10, lost update counts, and stale overwrites |
| Save behavior | Attributes written/deleted and repository save counts |
| Backend I/O | Redis command/SQL counts, bytes read/written, transaction duration |
| Latency | p50/p95/p99 per request and per repository operation |
| Reliability | Save failures, timeouts, retries, and session lookup misses |
| Resources | CPU, heap/GC, Redis memory/CPU or JDBC pool/DB CPU |
| Topology | Node count, thread count, load balancer, and backend version |

Illustrative example table:

| SaveMode / FlushMode | Lost update C1 | Stale overwrite C2 | Writes/request | p95 |
|---|---:|---:|---:|---:|
| ALWAYS / ON_SAVE | Yes | Yes | High | 42 ms |
| ON_GET_ATTRIBUTE / ON_SAVE | Yes | Yes if old attributes read | Medium-high | 36 ms |
| ON_SET_ATTRIBUTE / ON_SAVE | Yes | Lower for independent attributes | Lower | 31 ms |
| ON_SET_ATTRIBUTE / IMMEDIATE | Yes | Lower for independent attributes | Potentially high | 39 ms |

These numbers merely illustrate presentation format, not real benchmark results. Base conclusions on data from your project's repository and workload.

## 22. Criteria for Choosing Solutions by Data Type

| Data | Should It Live in Session? | How to Handle Concurrency |
|---|---|---|
| Theme, locale, active tab | Can fit well | `ON_SET_ATTRIBUTE` usually reduces overwrites across independent attributes |
| Cart ID | Good fit as a reference | Store cart and update item counts in cart service/database |
| Item quantity in cart | Can cache for display, not as source of truth | Atomic updates/transactions in cart store |
| Balance, quota, inventory | Never use session as source of truth | Transactions/conditional updates in business database |
| SecurityContext | Spring Security normally stores in stateful sessions | Use repository/security lifecycle; test logout and session fixation |
| Wizard state updated by multiple requests | Usable if lost updates are handled | Versioning/CAS or step-wise business merge |
| Analytics counters | Unsuitable for session read-modify-write increments | Atomic counters or event pipelines |

Sessions should hold short-lived state tied to user interaction. Data requiring auditability, financial correctness, or heavy concurrent updates belongs in a business store with concurrency control.

## 23. Practice Checklist

- [ ] Use a Redis/JDBC repository matching the target environment.
- [ ] Create a session fixture with multiple independent attributes and one shared counter.
- [ ] Send two real requests carrying the same cookie/session ID.
- [ ] Synchronize both requests after reading using a barrier, not random `sleep` calls.
- [ ] Reproduce a lost update on the same attribute.
- [ ] Reproduce a stale overwrite between two distinct attributes.
- [ ] Compare `ALWAYS`, `ON_GET_ATTRIBUTE`, and `ON_SET_ATTRIBUTE`.
- [ ] Compare `ON_SAVE` and `IMMEDIATE` independently.
- [ ] Test remove-vs-set, logout-vs-save, and expiry-vs-save.
- [ ] Repeat across two application nodes.
- [ ] Collect write counts, bytes, latency, errors, and backend resource metrics.
- [ ] Move critical counters/business data to atomic updates or optimistic locking.
- [ ] Re-run tests after upgrading Spring Session or backend versions.

## 24. Key Principles to Remember

- Multiple requests sharing a cookie can read the same session snapshot and overwrite each other's updates.
- Lost updates on the same attribute can still occur under every `SaveMode`.
- `ON_SET_ATTRIBUTE` avoids writing back attributes a request did not modify, yet does not merge two concurrent edits to the same attribute.
- `ON_GET_ATTRIBUTE` may write back attributes that were merely read; evaluate carefully on read-heavy endpoints.
- `ALWAYS` persists all attributes and can increase write amplification and stale overwrites.
- `FlushMode` governs write timing; `IMMEDIATE` does not provide transactions or atomic increments.
- Reproduce races using a post-read barrier to ensure both requests operate on the same stale snapshot.
- Measure both correctness and Redis/SQL operation counts, bytes, latency, and resource usage.
- Never use sessions as the source of truth for counters, balances, inventory, or data requiring atomic updates.
- Use atomic database updates, optimistic locking/CAS, or proper concurrency control for business data.
- Test with the same repository, serializer, filter chain, and topology close to production.
