# Concurrent Requests Reading the Same Session and Updating from Different State Snapshots

A browser can send multiple concurrent requests with the same session cookie: multiple tabs loading data simultaneously, JavaScript calling several APIs, or a user triggering two actions almost at the same time. In a system running multiple Spring instances, those requests may even be routed to different servers. Each request reads the session from Redis/JDBC, works on the state it loaded, and then saves its changes. If two requests both start from a stale snapshot, the save order can cause lost updates, overwrite attributes, or re-create an attribute after it was removed.

Spring Session enables multiple instances to share sessions through a common repository. It does not automatically serialize all requests sharing the same session ID, nor does it turn `HttpSession` into an exclusively locked transaction. Handling this properly requires understanding per-request snapshots, how repositories persist changes, the difference between attribute updates and business-state updates, and tools such as optimistic locking, atomic updates, and concurrency testing.

## 1. Why Can the Same Session Be Read Concurrently?

A session cookie is typically sent by the browser across multiple requests. The browser does not necessarily wait for a previous request to finish before sending the next one. For example, when opening an order page, the frontend might concurrently call APIs to fetch the profile, shopping cart, and notifications. All three requests can carry the same cookie and the same session ID.

In a Servlet application, `SessionRepositoryFilter` restores the session for each request. Request A and Request B can receive two separate in-memory session objects, even though they represent the same session ID in the shared store. Each request manipulates attributes on the state snapshot it loaded. When the request ends, Spring Session saves changes according to the configured repository and write policy.

```mermaid
sequenceDiagram
    participant Browser
    participant A as Instance A / Request A
    participant B as Instance B / Request B
    participant Store as Redis or JDBC
    Browser->>A: Request A + same session cookie
    Browser->>B: Request B + same session cookie
    A->>Store: Read session at time t0
    B->>Store: Read session at time t0
    Store-->>A: Snapshot S0
    Store-->>B: Snapshot S0
    A->>A: Modify attribute X
    B->>B: Modify attribute Y or X
    A->>Store: Save A's changes
    B->>Store: Save B's changes
    Store-->>A: Completed
    Store-->>B: Completed
```

The key point is that two requests can both read snapshot `S0`. A's save does not automatically update the session object residing in B's memory. B can continue computing from stale data and write after A.

## 2. Distinguishing the Session ID from the Per-Request Session State Snapshot

The session ID is an identifier used by the repository to look up the session. It is not an automatic synchronization lock. Two requests with the same session ID can still be processed concurrently.

| Component | Role | What Not to Assume |
|---|---|---|
| Session ID | Identifies the session in the repository | Having the same session ID does not mean requests share a single Java object or are serialized by a lock |
| Request A's session object | The state snapshot A loaded and is modifying | Does not automatically receive the latest updates from Request B |
| Request B's session object | The state snapshot B loaded and is modifying | Does not automatically know A just saved new data |
| Redis/JDBC repository | Stores and loads session state | Does not provide a transaction spanning the entire request logic by default |
| HTTP request/response | Processing boundary of a single request | Two requests with the same cookie do not necessarily run sequentially |

In the Servlet API, applications should also not treat objects stored in the session as thread-safe. Even if the container or Spring Session guards certain operations on the session structure, mutable objects inside it—such as `ArrayList`, `HashMap`, or DTOs with setters—still need separate concurrency management.

## 3. Common Conflict Patterns

### 3.1. Two Requests Modifying the Same Attribute

Suppose the session currently has `app.ui.theme = "light"`.

1. Request A reads `light` and decides to change it to `dark`.
2. Request B also reads `light` and decides to change it to `contrast`.
3. A saves `dark`.
4. B saves `contrast` after A.
5. The final value may be `contrast`; A's update is overwritten.

This is a last-write-wins scenario at the attribute level. If the theme is just a UI preference, this policy may be acceptable. If the attribute represents an approval state or payment status, overwriting based on request completion order may be unsafe.

### 3.2. Two Requests Incrementing the Same Value

The session stores `app.cart.quantity = 1`. Two requests both read 1, each adds 1, and each writes 2. The final result may still be 2 even though the user performed two increment operations.

This is a lost update: both requests write successfully, yet one logical change is lost. Increasing retry counts or changing `FlushMode` does not fix calculations performed on a stale snapshot.

### 3.3. One Request Removes, Another Updates

Request A calls `removeAttribute("app.checkout.draft")`. Request B had already read the older session snapshot, continues editing the draft, and calls `setAttribute`. If B saves after A, the attribute may reappear. If A saves after B, B's update may disappear.

The application must decide the business rule: deletion takes absolute precedence, the latest update is kept, or conflicting operations must be rejected. The repository cannot infer what "remove draft" means in the business workflow.

### 3.4. Two Requests Modifying Different Attributes

Request A changes `app.ui.theme`, while Request B changes `app.ui.locale`. If the repository writes per-attribute deltas, the two independent changes may be merged without overwriting each other. However, you should not rely on this behavior as a universal guarantee across all repositories, versions, or custom implementations.

If an implementation writes the entire snapshot, the request that saves later may write back the stale value of an attribute it did not intend to modify. You must verify the semantics of your specific repository and test against the actual Redis/JDBC store in use.

### 3.5. Logout or Invalidation Racing with an In-Flight Request

Request A has already loaded the session and is processing. Request B logs out, invalidates the session, or deletes the session ID from the repository. Request A can still continue executing with its loaded state snapshot. Depending on completion order and the implementation, a delayed save can cause unexpected state—for example, the old request continuing to write data after revocation.

Do not treat deleting the session in the store as a way to immediately cancel all in-flight requests. Sensitive endpoints should verify account/permission status against the primary data source, especially right before critical side effects. Test races between logout and in-flight requests against the real repository.

## 4. How Does Spring Session Save Changes?

Applications usually interact with sessions via `HttpSession` in Servlet or `WebSession` in WebFlux. The filter/manager coordinates loading the session and saving changes across the request lifecycle. When calling `SessionRepository` directly, application code must invoke `save(session)` after making changes.

With Redis, the repository may track attribute deltas and update modified fields in the session hash. Writing a single Redis field via `HSET` is atomic at the command level, but a sequence of multiple commands for a single save is not implicitly a transaction spanning the entire request. With JDBC, the repository persists session data and attributes via SQL; transaction boundaries for save statements depend on the implementation, transaction manager, and configuration. There is no default mechanism that turns two requests into a serialized read-modify-write sequence.

Therefore, distinguish carefully between:

- **Single datastore command atomicity:** a single Redis command or SQL statement may execute atomically according to the engine.
- **Single save atomicity:** multiple session write operations may be grouped in a transaction or pipeline depending on the repository.
- **Full-request atomicity:** not guaranteed merely because sessions are stored via Spring Session.
- **Business consistency:** must be designed at the data layer and business service layer.

## 5. SaveMode Affects the Set of Attributes Saved

`SaveMode` determines which attributes are included in a save operation. Common modes:

| SaveMode | General Behavior | Notes Under Concurrent Requests |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Saves attributes that were set or removed | Suits explicit mutations; in-place mutations inside objects may go undetected |
| `ON_GET_ATTRIBUTE` | Saves attributes that were accessed/read according to repository semantics | May increase the number of attributes written and does not solve lost updates |
| `ALWAYS` | Saves all session attributes | May write more data and overwrite more stale snapshots |

With `ON_SET_ATTRIBUTE`, code should call `setAttribute`/`put` after creating a new value and call `removeAttribute` when deleting. You should not retrieve a collection and mutate it in place if the repository only tracks set/remove calls.

Example creating a new copy:

```java
@SuppressWarnings("unchecked")
List<String> current =
        (List<String>) session.getAttribute("app.recent-items");

List<String> updated = current == null
        ? new ArrayList<>()
        : new ArrayList<>(current);
updated.add("sku-42");

session.setAttribute("app.recent-items", updated);
```

Copy-on-write makes it explicit that the attribute has changed. However, if two requests both create copies from the same old list and write them back, the request that saves later will still overwrite the earlier one. Copy-on-write improves change tracking and avoids sharing mutable objects; it does not resolve snapshot conflicts by itself.

## 6. FlushMode Determines When Writes Happen, Not Concurrency Locking

`FlushMode` answers when the repository flushes changes down to the store:

| FlushMode | Meaning |
|---|---|
| `ON_SAVE` | Writes when the repository is instructed to save by the session/request lifecycle |
| `IMMEDIATE` | Pushes changes earlier according to repository capabilities |

In Servlet, `SessionRepositoryFilter` coordinates saving when the request/response reaches the commit boundary. In WebFlux, `WebSessionManager` coordinates saving the session within the reactive response lifecycle. When using the repository directly, the caller must wire `save` into the execution flow.

`IMMEDIATE` can shorten the window during which changes reside only in request memory, but it does not prevent two requests from overwriting each other. If A and B both read 1, both compute 2, and flush one after the other, the final value can still be 2.

Do not use `FlushMode.IMMEDIATE` as a substitute for optimistic locking or transactions. Choose `SaveMode`/`FlushMode` based on persistence needs and I/O load, then handle concurrency separately wherever data correctness matters.

## 7. Do Not Store Critical Read-Modify-Write Business Data in the Session

Sessions are suited for ephemeral state supporting user experience across requests:

- UI language or theme.
- Draft reference ID.
- Navigation state in a multi-step flow.
- Non-critical preferences where last-write-wins is acceptable.

Sessions are not suitable as the sole source of truth for:

- Cart quantities that must be incremented accurately across multiple requests.
- Balances, limits, reward points, or inventory.
- Order, payment, or approval statuses.
- Counters or quotas updated concurrently by multiple users.
- Access permissions that must be revoked immediately.

For such data, store the primary state in the business database or a store that provides atomic operations. The session should only hold a reference ID and optionally cache a subset of data for display.

## 8. Optimistic Locking for Business Data

Optimistic locking allows multiple requests to read the same record, but accepts an update only if the version still matches. If another request has already updated it, the stale request receives a conflict instead of silently overwriting.

Example entity using JPA `@Version`:

```java
@Entity
public class ShoppingCart {

    @Id
    private UUID id;

    @Version
    private long version;

    private int quantity;

    public void add(int amount) {
        this.quantity += amount;
    }
}
```

Service performing the update inside a transaction:

```java
@Transactional
public void addToCart(UUID cartId, int amount) {
    ShoppingCart cart = cartRepository.findById(cartId)
            .orElseThrow(CartNotFoundException::new);
    cart.add(amount);
}
```

The JPA provider checks the version during the update. If two transactions both read version 4, the first transaction updates it to version 5. The second transaction updates with a condition on version 4, affects zero rows, and typically triggers an optimistic locking exception. The application can return `409 Conflict`, reload the data and ask the user to retry, or perform a bounded retry if the operation is safe to repeat.

`@Version` on a business entity does not automatically protect Spring Session attributes. It protects the record mapped in the persistence context. This is usually the right place to apply optimistic locking because cart/order data represents business state with a clear primary source of truth.

## 9. Atomic Updates Instead of Application-Level Read-Modify-Write

For simple operations like incrementing a quantity, you can use an atomic SQL statement:

```sql
UPDATE CART_ITEM
SET QUANTITY = QUANTITY + :delta,
    VERSION = VERSION + 1
WHERE CART_ID = :cartId
  AND ITEM_ID = :itemId;
```

The database performs the addition on the row in a single statement. The application should check the affected row count, non-negative quantity constraints, and other business rules. If a version check is needed, add `AND VERSION = :expectedVersion` and treat a row count of 0 as a conflict.

With Redis, simple operations have atomic commands such as `INCRBY`. Lua scripts or transactions can group related Redis operations, though you must understand atomicity scope and retry behavior. Do not manually alter Spring Session's internal key structures to turn the session store into a business database. Use a separate Redis keyspace and application-managed schema if you need counters or atomic state.

## 10. Compare-and-Set at the Session Level

If a business requirement genuinely needs to protect a session attribute, you can design an explicit version and perform compare-and-set in a custom repository or an auxiliary store. General flow:

1. Read the current value and version.
2. Compute the new value.
3. Write only if the version in the store still matches the version that was read.
4. If the version mismatches, reject or reload and recompute according to policy.

A `version` field stored inside a session object that is read and written via two ordinary operations does not implement compare-and-set. Two requests can still both read version 3 and both write version 4. The version check and update must be executed atomically in the datastore.

The standard `SessionRepository` contract focuses on create/find/save/delete; do not assume every implementation provides CAS or per-attribute optimistic locking APIs. If needed, you must implement a dedicated mechanism and test it against the specific datastore.

## 11. Distributed Locks: Use Only When Truly Necessary

A distributed lock can serialize operations per session or resource, but it adds complexity and can cause waiting, timeouts, or deadlocks. A lock requires:

- A unique key per protected resource.
- A lease/TTL so the lock does not persist indefinitely if a node dies.
- A random owner token so only the lock holder can release it.
- A fencing token or protection mechanism in case the lease expires while the old process continues running.
- A timeout and a policy for lock acquisition failure.
- Testing under network partitions, node crashes, and lock expirations.

Use a lock only if the operation cannot be solved with transactions, optimistic locking, or atomic updates. Never hold a distributed lock for the entire time a user keeps a page open or waits for interaction. If locking is only for updating a cart, it is usually better to protect the cart row with a transaction/version in the business database.

## 12. Handling Races Between Logout, Invalidation, and In-Flight Requests

During logout, Spring Security may clear `SecurityContext`, invalidate the session, and Spring Session removes the data from the repository. However, another request may have already loaded the context/session earlier and continue executing.

For ordinary endpoints, the in-flight request may finish. For sensitive endpoints, you should additionally verify account status, token status, or security version in the primary data source right before executing side effects.

Key principles:

- Do not treat a valid session cookie at the start of a request as a guarantee that permissions remain unchanged until the end of the request.
- Do not store long-lived permissions in the session if immediate revocation is required without checking current state.
- Design payment, password change, permission change, and money transfer operations with transactions and idempotency.
- Test in-flight requests running concurrently with logout and session expiration.
- Clearly define the behavior if an old request saves the session after another request has invalidated it; do not assume all repositories handle this race identically.

## 13. Idempotency and Retries When Requests Can Be Sent Multiple Times

Users can double-click, browsers can retry, or clients can resend a request on timeout. If the request is "increment quantity by 1", sending it twice may produce two increments. If the request is "set quantity to 3", repeating it is more idempotent, though it can still conflict with other requests.

For order creation, payment, or state-changing operations:

1. Assign an idempotency key to the logical operation.
2. Store the key and result in the business store with a unique constraint/transaction.
3. Repeated requests with the same key return the already processed result instead of executing side effects again.
4. Do not use the session ID as an idempotency key.
5. Do not assume Reactor retries or HTTP retries know whether the previous operation committed.

The session can hold a reference ID to the in-progress operation, but the business store is what decides whether the operation has completed.

## 14. Deterministic Concurrency Testing

Sequential tests usually fail to reproduce lost updates. You need to issue two independent requests using the same session ID and control the timing of reads and writes.

One way to structure the test:

1. Create a session with an initial attribute, e.g., `counter = 0`.
2. Send two requests A and B with the same cookie.
3. Use a `CountDownLatch`, `CyclicBarrier`, or test hook to wait until both have read the snapshot.
4. Let both compute and write the new value.
5. Wait for both responses to complete.
6. Read the session again via the repository in a new request/test.
7. Compare the result against the chosen policy: last-write-wins, conflict, or atomic increment.

Example pseudocode for coordinating the test:

```java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

// Each request reads the session, calls bothRead.countDown(),
// waits on allowWrite, and then updates and saves.
// The test waits on bothRead.await(), then calls allowWrite.countDown().
```

This illustrates test synchronization; in reactive tests, you must not call `await()` on the event loop. Use a test/blocking coordination scheduler or appropriate Reactor test utilities. Never ship latches in production code.

### 14.1. Recommended Test Matrix

| Scenario | Operations | What to Verify |
|---|---|---|
| Two requests edit the same attribute | A writes `dark`, B writes `contrast` | Outcome matches the conflict policy |
| Two requests edit different attributes | A changes theme, B changes locale | Independent changes are not lost if repository semantics support merging |
| Lost update | A/B both increment counter from snapshot 0 | Test demonstrates the risk and verifies atomic update/version solves it |
| Remove/update | A removes, B updates the same attribute | Final outcome matches the defined business rule |
| Mutable object | A/B mutate the same collection in place | Check `SaveMode` and object race behavior |
| Concurrent logout | A is processing, B invalidates | Verify in-flight request and post-logout requests follow policy |
| Concurrent expiration | One request saves near TTL expiration | Repository does not return an expired session as valid |
| Multiple instances | A reads on node 1, B writes on node 2 | Shared repository, matching namespace/serializer, consistent behavior |
| Redis/JDBC outage | Induce datastore error between read and save | Error propagates properly; does not degrade into an empty session or false success |
| Retry | Simulate timeout after write may have committed | Side effects are not duplicated |

Use a real Redis or database instance (such as Testcontainers) for integration tests. Mocking the repository only verifies service logic, not actual Redis commands, SQL, isolation levels, or commit ordering.

## 15. Monitoring Conflicts in Production

Some lost updates do not throw exceptions. Therefore, counting only HTTP errors or `DuplicateKeyException` is not enough.

Metrics to track:

- Concurrent requests on the same session domain or business resource.
- Frequency of updates to the same attribute if the application can instrument it.
- Optimistic locking conflicts and retry counts.
- Deadlocks, lock timeouts, serialization failures, and duplicate keys.
- Repository `findById`/`save` duration and datastore latency.
- Number of session save failures after the controller has already mutated state.
- Request retry rate or idempotency key reuse rate.
- Sessions invalidated while requests are still in flight, if tracked by the application.

Do not use session IDs or user IDs as high-cardinality metric labels. Use operation type, repository type, outcome, instance, and error category instead. Logs should include a correlation ID, but never log cookies, full session IDs, or serialized session attributes.

## 16. Common Pitfalls and Fixes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Session counter under-increments | Two requests read the stale value and write the same new value | Move the counter to an atomic update or business transaction |
| Attribute gets overwritten | Two snapshots update the same key; later save wins | Decide between last-write-wins or conflict; use versioning if needed |
| Different attributes get lost | Repository/custom save writes full snapshot or broad SaveMode | Check implementation, SaveMode, and test per-attribute merging |
| Attribute reappears after remove | Old request saves snapshot after removal | Use version/tombstone or move critical data to a business store |
| List/map mutations are not saved | SaveMode only tracks set/remove | Copy the object and re-set the attribute |
| `IMMEDIATE` still has lost updates | Early flush is not a lock | Use optimistic locking/atomic operations |
| Old request finishes after logout | Request loaded session/context before invalidation | Verify permission status against primary source before sensitive side effects |
| Retry runs operation twice | Unclear whether previous write committed | Use idempotency keys and verify state |
| Tests fail to reproduce bug | Requests run sequentially or use mocks | Use barriers/latches and a real datastore |
| Only one instance sees new data | Mismatched repository/namespace/serializer config | Align configurations and inspect which node receives requests |

## 17. Process for Designing Safe Session Updates

When multiple requests can concurrently read and update a session, follow this order:

1. Identify which attributes are ephemeral state and which represent critical business data.
2. Keep sessions small; prefer storing reference IDs instead of full business objects.
3. Understand your repository's `SaveMode` and `FlushMode`; use explicit `setAttribute`/`removeAttribute` when tracking is needed.
4. Do not rely on two requests with the same session ID being processed sequentially.
5. For data where overwriting is acceptable, document last-write-wins explicitly and test save ordering.
6. For data requiring conflict detection, use optimistic locking/versioning in the business store.
7. For simple arithmetic operations, use atomic SQL or appropriate Redis commands in an application-managed keyspace.
8. Use distributed locks only when transactions/versions/atomic updates cannot meet the requirement; design safe leases and fencing.
9. Design idempotency for requests that may be retried or submitted multiple times.
10. Test the same session ID across two requests, two instances, and a real datastore, including remove/update, logout, and expiration races.
11. Monitor conflicts, retries, latency, and save errors in production.

Spring Session shares sessions across multiple instances, yet each request can still operate on an isolated snapshot. When two requests update the same attribute or compute from the same stale value, the outcome depends on save semantics and write order; `SaveMode`/`FlushMode` do not replace concurrency control. Use sessions for ephemeral state, place critical business data in a store with transactions or atomic updates, and test race conditions with real concurrent requests to avoid lost updates and inconsistent authentication state.
