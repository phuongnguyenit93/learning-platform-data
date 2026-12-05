# Lost Updates When Two Sides Update the Same Attribute

An HTTP session can be used concurrently by multiple requests. A user opens two tabs, the browser fires background requests while the user clicks a button, or a long-running request executes in parallel with a cart update request. These requests can read the same session attribute value, compute on the data they read, and write the result back. If both update the same attribute, the later write can overwrite the earlier request's result. This is a lost update.

Spring Session stores sessions in a shared store such as Redis or JDBC so multiple instances can read the same session. Sharing a data store does not automatically make read-modify-write operations atomic. `HttpSession`, `SessionRepository`, and `SaveMode`/`FlushMode` are not locking or versioning mechanisms for arbitrary business updates. When two requests modify the same attribute, the application must decide how to merge, detect conflicts, or move critical data into a store with appropriate transactions and concurrency control.

## 1. What Is a Lost Update?

A lost update occurs when two operations both read an initial state, each produces a new state based on the old version, and the later write replaces the earlier write's result. Both requests may return success, yet one change disappears from the final state.

For example, the `cart` attribute in the session contains one item. Two requests arrive almost simultaneously:

1. Request A reads the cart `{A}`.
2. Request B also reads the cart `{A}`.
3. A adds product `B`, producing `{A, B}`, and saves.
4. B adds product `C` on the stale state, producing `{A, C}`, and saves.
5. The final state may be `{A, C}`; product `B` added by A is lost.

This can happen whether Request A and Request B are handled by two threads in the same JVM or by two different instances sharing Redis/JDBC. Having the same session cookie does not mean requests are processed sequentially.

## 2. The Read-Modify-Write Pattern

An attribute update typically consists of three steps:

```text
READ     Read the current value from the session
MODIFY   Compute a new value based on the value read
WRITE    Write the new value back to the session
```

If all three steps are not executed as a single atomic operation, two requests can interleave:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Session repository
    A->>S: Read cart = [A]
    B->>S: Read cart = [A]
    A->>A: Add B, becomes [A, B]
    B->>B: Add C, becomes [A, C]
    A->>S: Save [A, B]
    B->>S: Save [A, C]
    Note over S: Final result may be [A, C]
```

This is a timing race condition. The order in which the browser sends requests, the order threads are scheduled, and the order commands reach Redis/the database can all vary. Never rely on the earlier request always writing first.

## 3. Lost Update Example with a Counter Attribute

Suppose the session stores the selected item count:

```java
@PostMapping("/cart/increment")
public String increment(HttpSession session) {
    Integer quantity = (Integer) session.getAttribute("quantity");
    if (quantity == null) {
        quantity = 0;
    }

    session.setAttribute("quantity", quantity + 1);
    return "redirect:/cart";
}
```

If two requests both read `quantity = 4`, both compute `5` and both write `5`. The user sent two increment actions, but the result increases by only one. This is a read-modify-write bug; calling `setAttribute` in both requests does not make the addition atomic.

A similar bug happens with mutable objects:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
session.setAttribute("cart", cart);
```

Calling `setAttribute` again helps Spring Session detect that the attribute needs saving in save modes that track set calls. However, if two requests hold two separate `Cart` instances, `setAttribute` only writes the current request's object. It does not automatically merge items added in the other request.

## 4. Why Does a Shared Session Not Prevent Lost Updates?

Redis or JDBC allows instances to see the same session data. They solve sharing state across multiple processes, but they do not automatically create a transaction spanning the entire `getAttribute` → Java computation → `setAttribute` sequence.

One request can load the session into memory, modify local objects, and save back to the repository when the request finishes. Another request can load the same session before the first save completes. If both write the same attribute, the value saved later can replace the earlier value. Details of per-attribute updates, flush timing, and save statements depend on the repository and Spring Session version; do not assume every backend behaves identically at the command level.

Key points to remember:

- A shared store does not imply atomic read-modify-write operations.
- The same session ID does not mean requests are locked per session.
- The Servlet container does not guarantee automatic synchronization for all operations on mutable objects inside the session.
- A repository can persist attributes marked as changed, but it does not know how to merge two business objects.
- The outcome depends on save order, save/flush mode, transactions, and implementation; test against the real backend.

## 5. SaveMode and FlushMode Are Not Concurrency Control

Spring Session provides policies governing which attributes are written and when. They affect dirty tracking and I/O, not optimistic locking or merge semantics for concurrent requests.

| Configuration | Purpose | What It Does Not Guarantee |
| --- | --- | --- |
| `SaveMode.ON_SET_ATTRIBUTE` | Saves attributes set via `setAttribute` | Does not detect or merge two concurrently set values |
| `SaveMode.ON_GET_ATTRIBUTE` | Includes read attributes in save scope per implementation semantics | Does not lock attributes across requests; may cause multiple requests to rewrite the same data |
| `SaveMode.ALWAYS` | Saves all attributes whenever the session is saved | Does not prevent a stale request from overwriting newer state |
| `FlushMode.ON_SAVE` | Writes changes at the save step, typically end of request | Does not turn the entire request into an atomic transaction |
| `FlushMode.IMMEDIATE` | Writes eagerly when the repository detects a change | Does not make `list.add()` or `count + 1` atomic |

For example, switching from `ON_SET_ATTRIBUTE` to `ALWAYS` may serialize and write more attributes. That does not solve lost updates; Request B can still save a stale snapshot after Request A. Likewise, `IMMEDIATE` changes write timing but does not prevent another request from having read stale state earlier.

Choose save/flush modes based on storage and performance requirements. Concurrency must be designed separately using atomic updates, version checks, distributed locks, or transactions at the business data layer.

## 6. Do Not Treat HttpSession as a Transactional Store

Sessions are suited for navigation state and ephemeral data across requests, such as the active tab, UI preference, wizard ID, or minor cart hints. They are not a database transaction manager.

Do not place critical logic such as inventory, account balance, reward points, coupon usage counts, approval status, or payment state inside a session object and expect concurrent updates to stay accurate. Such data requires consistency constraints, transactions, and auditing at the database/service layer.

A generally better design:

- The session stores `cartId`, `draftId`, or a small business identifier.
- The database stores the actual cart/draft state.
- The service performs updates inside a transaction.
- The database uses optimistic locking, pessimistic locking, or appropriate atomic statements.
- The session only reflects UI choices or temporary cache that can be reloaded from the primary data source.

For example, instead of storing the entire cart in the session, store `cartId`:

```java
@PostMapping("/cart/items")
public Mono<Void> addItem(HttpSession session,
                          @RequestParam Long productId) {
    String cartId = (String) session.getAttribute("cartId");
    return cartService.addItem(cartId, productId);
}
```

This only illustrates the controller layer; in a Servlet MVC application, the service typically returns synchronously or integrates in the appropriate style. The key point is that updating cart data is delegated to a service/database with concurrency control, rather than read-modify-write on a session object. In a reactive application, do not mix Servlet `HttpSession` with WebFlux; use `WebSession` and the corresponding reactive service/repository.

## 7. Approach 1: Atomic Updates in the Database

For quantities or counters, you can use an atomic SQL statement instead of reading and writing back from the application:

```sql
UPDATE CART_LINE
SET QUANTITY = QUANTITY + 1
WHERE CART_ID = ? AND PRODUCT_ID = ?;
```

The database executes the addition in a single update statement. Two concurrent transactions no longer both compute `4 + 1` on two snapshots in Java and write `5`; the database coordinates updates according to the DBMS's semantics.

For more complex operations, use a transaction and row locking when needed:

```sql
SELECT QUANTITY
FROM CART_LINE
WHERE CART_ID = ? AND PRODUCT_ID = ?
FOR UPDATE;
```

After acquiring the row lock, the transaction reads the current value, checks business rules, updates, and commits. The lock must live inside the same transaction and be held briefly. Avoid calling external services or waiting on user input while holding a database lock.

If the database supports `UPDATE ... RETURNING` or similar syntax, you can retrieve the new value in the same operation. Syntax depends on the database; check the actual dialect and isolation level.

## 8. Approach 2: Optimistic Locking with Versioning

Optimistic locking fits when conflicts are infrequent and the application can reject or retry an operation when data has changed. Each record has a version column. A request reads version `v`; on update, it writes only if the version is still `v`. If another request has already updated it, the version increments and the stale request's statement updates zero rows.

Example JPA entity:

```java
@Entity
class Cart {

    @Id
    private Long id;

    @Version
    private long version;

    private int itemCount;

    public void incrementItemCount() {
        itemCount++;
    }
}
```

When two transactions both read version `7`, Transaction A updates successfully and the version becomes `8`. Transaction B still attempts to write with condition version `7`; the database sees no matching row and JPA reports an optimistic locking conflict, typically as `OptimisticLockException` or a corresponding translated Spring exception.

The application must handle conflicts:

1. Roll back the failed transaction.
2. Report the conflict or reload fresh data.
3. If the business rules allow, reapply the user's intent on top of the new state.
4. Cap retry attempts and use backoff/jitter under high load.

Never blindly retry a non-idempotent operation. If the request already created a payment transaction or emitted an external message before the conflict occurred, retrying could perform the action twice. Use proper transaction boundaries, outbox patterns, or idempotency keys.

## 9. Approach 3: Versioned Updates in Redis

If business data genuinely resides in Redis, use Redis atomic primitives instead of storing and overwriting an entire object. For example, a counter using `INCR`:

```text
INCR cart:42:item-count
```

This command atomically increments a value on a key. For complex structures, use a Lua script to read, check, and update atomically on the Redis server, or use `WATCH`/`MULTI`/`EXEC` to detect whether a key has changed.

An optimistic flow with `WATCH` can look like:

1. `WATCH` the key to update.
2. Read the current state.
3. Compute the new value.
4. Start `MULTI` and queue update commands.
5. Call `EXEC`; if the key changed since `WATCH`, the transaction aborts.
6. Reload and perform a bounded retry if business rules permit.

This mechanism applies to application-managed business keys. Do not manipulate Spring Session's internal keys directly to implement locking or CAS without a supported contract. Key structure, serialization, and how the repository writes sessions are implementation details that can change across versions.

When using Lua or Redis transactions, consider cluster hash slots, timeouts, retries, idempotency, and failover behavior. Atomicity of a script does not guarantee distributed transaction semantics across multiple Redis/database systems.

## 10. Approach 4: Distributed Locks When Updates Must Be Serialized

A distributed lock can ensure only one request at a time executes the update section for a given resource, provided the lock is designed and used properly. The lock must live in a shared system accessible to all instances; in-JVM `synchronized` or `ReentrantLock` is insufficient across multiple nodes.

A general flow:

1. Key the lock by a stable business resource, such as `cartId`, not necessarily by session ID.
2. Attempt to acquire the lock with a bounded lease.
3. If acquired, read the latest state from the primary data source.
4. Update and commit.
5. Release the lock in `finally` or an equivalent construct.
6. If the lock cannot be acquired, wait briefly within a bound or return conflict/retry to the client.

The lock needs an ownership token so only the lock holder can release it. The lease must exceed expected update duration while remaining bounded to avoid stuck locks. If an operation can outlast the lease, a fencing token or write guard is required so a stale lock holder cannot write after ownership has moved to another node.

Distributed locks carry overhead, failure modes, and complexity. Do not use them instead of database transactions when the database already offers simpler atomic updates or optimistic locking. Also do not lock by session ID if the same cart can be accessed from multiple sessions/devices; bind the lock to the business resource being protected.

## 11. Intent-Based Merging Instead of Writing Back Stale Snapshots

One way to reduce lost updates is sending commands describing the intended change rather than sending an entire object snapshot. For example, instead of the client sending the whole new cart, the client sends "add product 123 quantity 1". The service loads the current state and applies the command to the latest data.

| Update Approach | Risk | Improvement |
| --- | --- | --- |
| Sending the whole previously read cart object | Overwrites changes from another tab/device | Send commands such as add/remove/set quantity |
| Writing back the entire preferences map | Loses keys added by another request | Update per key or merge by version |
| Incrementing a counter via `oldValue + 1` | Two requests write the same value | Use atomic increment in the datastore |
| Replacing a list with an old snapshot | Loses concurrently added items | Use operation-based updates or version checks |

Intent-based merging still requires business rules. For instance, two requests setting quantity to two different values cannot be automatically summed; you must decide whether last-write-wins is acceptable or a conflict must be returned to the user.

## 12. Immutable Objects Improve Clarity but Do Not Solve Races Alone

Using immutable objects and creating a new instance on every update prevents silent in-place mutation and fits `SaveMode.ON_SET_ATTRIBUTE`. However, two requests can still both read an old object version and produce two distinct new objects. The later write will still replace the earlier request's object.

Example:

```java
CartState current = (CartState) session.getAttribute("cartState");
CartState updated = current.add(productId);
session.setAttribute("cartState", updated);
```

Immutable objects make data more predictable and testable, but they do not replace version checks, transactions, or atomic updates. If an immutable object holds a stale snapshot, lost updates still happen when concurrent requests replace the attribute.

## 13. Choosing a Solution by Data Type

| Data | Suitable Choice |
| --- | --- |
| Active tab, wizard step, temporary filter | Can be stored in session; accept last-write-wins if appropriate |
| Increment/decrement counters | Atomic increment/decrement in database or Redis |
| Multi-device shopping cart | Store cart in database by `cartId`; use transactions/versioning |
| Form draft | Store versioned draft; return conflict or merge when two tabs edit concurrently |
| Permissions, account status | Primary source in database/identity service; re-verify before acting |
| Inventory, limits, payments | Transactions and concurrency control at business/database layer |
| Display data cache | Can use cache/session if stale data is acceptable and a refresh strategy exists |

If business rules allow the latest request to win, document that rule explicitly and surface appropriate UI feedback. If every change must be preserved, design merging or conflict detection. Never let last-write-wins happen accidentally.

## 14. Deliberately Testing Lost Updates

A sequential test cannot prove a system is safe from lost updates. You must have two requests read the same initial state before allowing either to write.

Testing procedure:

1. Create a session and set the `cart` or `quantity` attribute to an initial value.
2. Open two concurrent requests using the same session cookie.
3. Use a `CountDownLatch`, `CyclicBarrier`, or test hook so both requests confirm they read the same version before proceeding.
4. Have Request A and Request B apply two different modifications.
5. Control write ordering or let the scheduler run naturally across many iterations.
6. Read the final state from a new request or directly via the domain API.
7. Verify either both changes are preserved or one request receives a conflict per design policy.

Scenarios to verify:

| Scenario | Expected Outcome |
| --- | --- |
| Two requests increment the same counter | Result increases twice if using atomic updates |
| Two requests edit the same session attribute | Overwrite behavior is observed or explicit merge/conflict policy applies |
| Two requests add two different products | Both products are retained if business rules require preservation |
| Two transactions update the same `@Version` entity | One succeeds; the other receives a conflict and handles it cleanly |
| Two instances share Redis/JDBC | Outcome does not depend on which node handles the request |
| Request retry after timeout | Operation is not duplicated thanks to idempotency or retry guards |
| Changing SaveMode/FlushMode | Verify write timing changes without mistaking it for concurrency control |

Use real Redis/JDBC or Testcontainers to test repositories. Mocking `HttpSession` does not reproduce actual backend load/save timing. If a test uses two application instances, ensure both use the same repository and the same namespace/table. Do not use arbitrary `Thread.sleep` for test synchronization; use barriers to deterministically reproduce interleaving.

## 15. Diagnosing in Production

Lost updates are often hard to spot because individual requests may all return success. Look for these signs:

- Users report changes disappearing after opening multiple tabs or using multiple devices.
- Counter values are lower than the number of confirmed operations.
- Logs show multiple requests with the same session ID updating the same attribute within a short window.
- Session data varies depending on which node handled the request or response order.
- Failures concentrate around large objects replaced wholesale instead of updated via commands.

To investigate, log correlation IDs, request IDs, safe attribute names, before/after data versions, and conflict outcomes. Never log full session IDs, cookies, tokens, or full serialized session attributes. If you need to correlate multiple requests from one principal, use an identifier protected/anonymized per data policy.

Measure conflict rates, retries, lock wait times, transaction durations, and rejected updates. If migrating from a session object to a database domain model, monitor query latencies and database load to ensure the concurrency fix does not introduce a new bottleneck.

## 16. Workflow for Fixing an Attribute Updated Concurrently

1. Identify which attribute is being overwritten and which requests read/write it.
2. Check whether that data truly belongs in the session or in the domain database.
3. Define business semantics: last-write-wins, merge, accumulate, or reject conflicts.
4. If the data is critical, move primary state to the database/service or a dedicated business Redis key.
5. Choose atomic updates, transactions, optimistic locking/versioning, or distributed locks as needed.
6. Keep only an ID or small snapshot in the session, not a copy treated as the source of truth.
7. Test two concurrent requests against the real backend and multiple instances.
8. Monitor conflicts, retries, lost updates, and latency after deployment.

## 17. Design Checklist

- Can two requests share the same session cookie? Assume yes by default.
- Can two requests read and then write the same attribute concurrently?
- Is the change business data that must be preserved?
- Are `SaveMode` and `FlushMode` being mistaken for concurrency locks?
- Can you store an ID in the session and update primary data through a service/database?
- Are atomic increments, optimistic locking, or transactions needed?
- If using a distributed lock, is the key bound to the business resource with appropriate lease/fencing?
- Are retries safe and idempotent?
- Do tests reproduce two requests reading the same initial version?
- Are metrics/logs sufficient to detect conflicts without exposing session credentials?

Spring Session shares sessions across requests and instances, but it does not automatically merge two concurrent modifications to the same attribute. When two requests read the same value and write back new snapshots, the later write can lose the earlier request's change. Use sessions for ephemeral state, and update data requiring consistency with transactions, atomic operations, version checks, or appropriate coordination at the business data layer.
