# Trade-offs Between Write Count, Latency, and Observable Consistency

Spring Session lets you tune how sessions are written to the repository. With Redis, two important policies are `FlushMode` and `SaveMode`. `FlushMode` decides when changes are pushed to Redis; `SaveMode` decides which attributes are included in the save. These two choices affect Redis command count, request latency, when other requests observe changes, and the likelihood of data overwrites when multiple requests share a session.

There is no single optimal configuration for every application. A site with small sessions and mostly read requests may prioritize fewer writes. A flow needing early session updates may choose more immediate flushing. Applications with concurrent requests must understand that saving a session does not automatically create transactions or atomic updates. This lesson helps you choose policies by workload, spot stale writes/lost updates, and determine which data should not live in a session.

## 1. Why Do Write Policies Matter?

With Spring Session, a request typically loads the session from the repository, manipulates attributes while processing, and then saves changes. When multiple requests share a session cookie, they can run concurrently on the same instance or across different instances.

For example, a user opens two tabs:

- Request A reads the session and updates the UI language.
- Request B nearly simultaneously reads the session and updates the display theme.
- Both requests save the session to Redis at different moments.

If each request writes the entire stale session snapshot, the later save can overwrite changes just persisted by the other request. If the repository writes only attributes that actually changed, the risk of overwriting an unrelated attribute drops. Still, two requests updating the same attribute can cause a lost update.

Goals that typically need balancing:

| Goal | Consideration |
| --- | --- |
| Reduce Redis writes | Batch changes and write only needed attributes |
| Reduce write latency | Push changes to the store earlier, accepting more I/O operations |
| Reduce overwrites of unrelated data | Save only modified attributes instead of the entire snapshot |
| Handle concurrent requests | Never assume session saves provide transactions or atomic read-modify-write |
| Reduce session size | Store fewer attributes; use reference IDs instead of large business objects |

## 2. Distinguishing `FlushMode` and `SaveMode`

The two policies address two different questions:

- **`FlushMode`:** when are session changes written to the repository?
- **`SaveMode`:** which attributes are considered needing a write during a save?

With Redis, common values are:

| Policy | Value | Meaning |
| --- | --- | --- |
| `FlushMode` | `ON_SAVE` | Batches changes and writes when the repository performs save, usually at request end |
| `FlushMode` | `IMMEDIATE` | Pushes changes to the repository as early as possible instead of waiting for end-of-request save |
| `SaveMode` | `ON_SET_ATTRIBUTE` | Writes only attributes set via `setAttribute` or equivalent API; this is a common default |
| `SaveMode` | `ON_GET_ATTRIBUTE` | Writes read attributes as well, in addition to set attributes |
| `SaveMode` | `ALWAYS` | Writes all session attributes on save |

`FlushMode` affects write timing; `SaveMode` affects write data scope. Pick one value from each group. Do not treat `IMMEDIATE` as strong consistency or `ALWAYS` as a guarantee of lossless concurrent updates.

## 3. `FlushMode.ON_SAVE`: Batching Changes Until Request End

`ON_SAVE` is a suitable choice for many standard web applications. Throughout the request, Spring Session tracks session changes. When the request finishes and the repository is asked to save, the changes to be written are sent to Redis.

Spring Boot configuration example:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      flush-mode: on-save
      save-mode: on-set-attribute
```

Advantages of `ON_SAVE`:

- Can batch multiple session changes within a single request.
- Reduces round trips to Redis compared to writing immediately after every change.
- Cuts overhead when controllers or filters set multiple attributes in one request.
- Fits when session changes only need to persist as the response nears completion.

Trade-offs:

- Other requests may not see changes until the current request finishes saving.
- If the request errors or the process crashes before the save step, unflushed changes may not be saved.
- Long-running requests keep changes in memory longer before Redis receives them.
- If another request concurrently reads and writes the session, end-of-request save ordering can affect final state.

For example, request A sets `locale = "vi"` at the start and then performs work taking several seconds. Request B arrives in the meantime and may still read the old value from Redis. With `ON_SAVE`, that is a consequence of changes not yet being written. If business rules require B to see A's update right away, reconsider how state is stored or use a data mechanism with matching semantics.

## 4. `FlushMode.IMMEDIATE`: Writing Changes Earlier

`IMMEDIATE` instructs Spring Session to push changes to the repository as early as possible. When a session attribute is set or removed, the change can be sent to Redis during request processing rather than waiting for the final save.

Example:

```yaml
spring:
  session:
    redis:
      flush-mode: immediate
      save-mode: on-set-attribute
```

Advantages:

- Narrows the window during which changes live only in request memory.
- Gives other requests a chance to see changes sooner after the Redis command finishes.
- Can fit when the application must persist sessions right after attribute-modifying calls.

Trade-offs:

- Can produce more Redis writes, especially when one request modifies several attributes across multiple steps.
- Increases network round trips and Redis load.
- Can add latency to attribute-setting calls themselves if the request must wait for writes.
- Does not create a transaction spanning multiple updates; other requests may observe intermediate state.
- Does not stop two requests from overwriting the same attribute or performing concurrent read-modify-write.

For example, a request updates `step = 1`, then `step = 2`, then `step = 3`. With immediate writes, intermediate states can appear sequentially in Redis. If another request reads the session between writes, it may observe `step = 1` or `step = 2` before the final state is saved.

`IMMEDIATE` reduces write-visibility lag, but does not mean all changes in a request are published as an atomic transaction. If multiple fields must update together, consider storing one immutable object and re-setting it once, or moving that state into a store supporting transactions/atomic updates.

## 5. `SaveMode.ON_SET_ATTRIBUTE`: Saving Only Modified Attributes

`ON_SET_ATTRIBUTE` is a common default in Spring Session. The repository tracks attributes set via `setAttribute` and writes those attributes on save. Unchanged attributes do not need to be rewritten simply because the request read the session.

Example:

```java
HttpSession session = request.getSession();
session.setAttribute("theme", "dark");
session.setAttribute("locale", "vi");
```

With `ON_SET_ATTRIBUTE`, the two attributes that were set enter the change set to write. If the request only reads `profileSummary` without modifying it, the repository does not need to rewrite that attribute.

Advantages:

- Reduces the number of attributes and amount of data written.
- Lowers the chance of one request overwriting an attribute it only read from a stale snapshot.
- Fits sessions with many attributes where each request modifies only a small subset.

An important limitation is that mutating a mutable object in place may not be recognized as a new `setAttribute`.

Error-prone example:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
// Without calling setAttribute("cart", cart) again.
```

The application modified the `Cart` object without calling `setAttribute` again. Under `ON_SET_ATTRIBUTE`, the repository may not mark the `cart` attribute as changed to write to Redis.

Clearer approach:

```java
Cart cart = (Cart) session.getAttribute("cart");
Cart updatedCart = cart.withItem(productId);
session.setAttribute("cart", updatedCart);
```

Or if `Cart` is mutable:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
session.setAttribute("cart", cart);
```

Prefer immutable objects or copy-update to make changes easy to detect and reduce ambiguous shared references.

## 6. `SaveMode.ON_GET_ATTRIBUTE`: Also Saving Read Attributes

`ON_GET_ATTRIBUTE` widens save scope: in addition to set attributes, attributes read via `getAttribute` are also marked for saving. This mode can help when an application accesses a mutable object and mutates it after reading, though its concurrency impact must be understood.

Example:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
```

Once the `cart` attribute has been read, it enters the set of attributes to save under this policy. However, resaving read objects does not resolve conflicts if another request also reads and updates `cart`.

Suppose two requests A and B both read `cart` at version V1:

1. A adds product X to cart V1.
2. B adds product Y to cart V1.
3. A saves cart V1+X.
4. B saves cart V1+Y afterward.

The final state may keep only Y and lose X, because B wrote a snapshot built from stale data. `ON_GET_ATTRIBUTE` ensures mutable object changes enter the save; it does not merge two object versions.

If choosing `ON_GET_ATTRIBUTE`, test parallel requests and avoid storing large mutable objects. In many cases, calling `setAttribute` explicitly after constructing a new updated value remains easier to reason about.

## 7. `SaveMode.ALWAYS`: Saving All Attributes

`ALWAYS` includes all session attributes in the save, even attributes the request never read or changed.

Advantages:

- Simple mental model when an application has varied attribute update patterns and wants the full session snapshot saved on every save.
- Can work for small applications with few session attributes that want the whole state persisted.

Trade-offs:

- Increases serialized data volume and Redis writes.
- Can rewrite attributes unrelated to the request.
- Increases risk of overwriting another request's newer changes with a stale snapshot.
- Increases network and CPU load when sessions contain large objects.

For example, request A changes only `locale`, yet A's snapshot still holds `theme = light`. Meanwhile, request B updated `theme = dark`. If A saves the entire session after B, A's stale snapshot can revert `theme` back to `light`. This is a lost update caused by broad snapshot writes.

Do not pick `ALWAYS` merely to be certain every change is saved. It widens the write scope and provides no optimistic locking or transactions to protect concurrent updates.

## 8. Comparing Write Modes

| Mode | Scope/Timing | Main advantage | Risk or cost |
| --- | --- | --- | --- |
| `ON_SAVE` | Writes when repository saves | Batches changes, reduces round trips | Changes unseen until save; may be lost if request stops before save |
| `IMMEDIATE` | Writes early after change | Shortens delay before Redis receives change | More commands, can expose intermediate state; does not prevent lost updates |
| `ON_SET_ATTRIBUTE` | Writes set attributes | Less data written, fewer overwrites of unrelated attributes | In-place mutable object mutations may go undetected |
| `ON_GET_ATTRIBUTE` | Writes read and set attributes | Can save changes on read objects | May rewrite stale snapshots of read attributes |
| `ALWAYS` | Writes all attributes | Simple data scope | Write amplification and broad snapshot overwrite risk |

A sensible starting point for web applications is `ON_SAVE` combined with `ON_SET_ATTRIBUTE`. Measure load, latency, and concurrency behavior before changing. This is a starting point, not a rigid rule for every application.

## 9. Write Policies and Consistency Under Concurrent Requests

Sessions shared in Redis can be read and written from multiple instances. Each request can work on a previously loaded session copy. The repository may write request deltas, yet does not automatically make read-modify-write sequences atomic.

### 9.1. Two Requests Updating the Same Attribute

Suppose `counter = 0`:

```text
Request A: read 0
Request B: read 0
Request A: compute 1 and setAttribute(counter, 1)
Request B: compute 1 and setAttribute(counter, 1)
Request A: save
Request B: save
Result: counter = 1
```

The application expected 2 but got 1. This is a lost update. `IMMEDIATE` can write each change earlier, without turning `counter++` into an atomic operation. `ALWAYS` does not solve it either; both requests still write values computed from the same stale snapshot.

### 9.2. Two Requests Updating Two Different Attributes

Suppose A changes only `locale` and B changes only `theme`. With `ON_SET_ATTRIBUTE`, each request writes the attribute it set, generally reducing the chance of A overwriting `theme` or B overwriting `locale`. With `ALWAYS`, each request may write the whole snapshot and overwrite the other's change.

This is not an absolute transactional guarantee. Requests can still modify the same attribute, mutate nested object structures, or remove an attribute while another resets it. Keep session attributes small and avoid using sessions to store business data with strict consistency needs.

### 9.3. Write Ordering Diagram

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Redis
    A->>R: Read session snapshot S0
    B->>R: Read session snapshot S0
    A->>A: Update locale
    B->>B: Update theme
    A->>R: Save delta locale
    B->>R: Save delta theme
    Note over R: Two different attributes can coexist
```

If both A and B write the same attribute, the later save command typically determines the final value according to Redis processing order. There is no automatic version check inside flush/save policies to catch every stale write.

## 10. When Is a Session No Longer Appropriate for Storing Data?

Sessions fit UI state or short-lived interaction flows, such as:

- Current step of a wizard.
- Temporary language or display preferences.
- A small amount of checkout flow metadata.
- Temporary state needed to complete a request sequence.

Do not store data requiring atomic updates or carrying high business criticality, such as:

- Account balances or credit limits.
- Inventory quantities.
- Counters that must stay exact across concurrent requests.
- Order and payment statuses.
- Data shared across multiple users.

Place that data in a database or data store equipped with transactions, optimistic locking, atomic increments, or compare-and-set. The session should hold only reference IDs or small display state. For instance, store `cartId` in the session and store cart contents in the database if concurrent requests or multiple devices can edit the cart.

## 11. Configuring and Choosing Policies by Workload

Basic configuration example:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: storefront:session
      flush-mode: on-save
      save-mode: on-set-attribute
```

When considering policy changes, use workload characteristics:

| Application characteristic | Starting point to consider | Reason |
| --- | --- | --- |
| Many session reads, few writes | `ON_SAVE` + `ON_SET_ATTRIBUTE` | Writes only when needed and only modified attributes |
| Requests set multiple attributes in one pass | `ON_SAVE` | Can batch changes before writing |
| Session changes must persist earlier during the request | Evaluate `IMMEDIATE` | Reduces time changes stay only in request memory |
| App mutates mutable objects after reading without calling `setAttribute` | Refactor to call `setAttribute`; consider `ON_GET_ATTRIBUTE` after testing | Ensures attributes are included in the save |
| Sessions contain many large attributes | Avoid `ALWAYS`; shrink payload | Limits serializing and writing unrelated data |
| Concurrent updates target the same attribute | Use atomic/transactional mechanisms outside the session | Flush/save modes do not prevent lost updates |

Property names and valid values must match the Spring Boot/Spring Session version in use. If configuring the repository via Java or annotations instead of auto-configuration, select the same policies there and avoid conflicting declarations in multiple places.

## 12. Measure Before Optimizing

Do not choose `IMMEDIATE` or `ALWAYS` on gut feeling. Gather metrics in a production-like environment:

- Redis write commands per request and per session.
- Redis command latency and request p95/p99 latency.
- Average session size and number of serialized attributes.
- Ratio of session-reading requests to session-modifying requests.
- Redis error, timeout, and abnormal request termination rates.
- Cases of overwritten session attributes or business-level lost updates.

Compare the same workload across configurations. Change one variable at a time, keep data and instance counts comparable, and re-measure. If write count drops while stale update errors climb, the configuration fails requirements. If latency drops while Redis CPU and command rates spike sharply, reassess infrastructure capacity.

Never put session IDs or session contents into metric labels. Use endpoint names, operation types, and appropriately bounded correlation IDs for analysis.

## 13. Testing Write Policies

Have both unit tests and integration tests with Redis:

1. **Test `ON_SET_ATTRIBUTE`:** set an attribute, save the session, and verify the new attribute reads back; read another attribute without changing it and verify the application does not rely on rewriting unchanged snapshots.
2. **Test mutable objects:** read an object, mutate it in place without calling `setAttribute`; verify behavior per SaveMode. Then call `setAttribute` explicitly and confirm the change persists.
3. **Test `ON_GET_ATTRIBUTE`:** read an attribute, mutate the object, and verify the attribute enters the save; also test when another request modifies the same attribute.
4. **Test `ALWAYS`:** modify one attribute and verify remaining attributes are also saved; simulate parallel requests to observe stale snapshot overwrite risks.
5. **Test `ON_SAVE`:** in a test request, modify the session before the request ends; from another request verify changes are not assumed saved yet. After the first request completes, confirm state is persisted.
6. **Test `IMMEDIATE`:** modify the session and observe Redis before the request finishes, while measuring write command counts.
7. **Test lost updates:** run two requests concurrently reading and updating a counter; confirm session saves do not provide atomic increments.
8. **Test multiple instances:** send requests to two instances sharing Redis to confirm outcomes do not rely on a single JVM's local memory.

For tests needing request-ordering control, use latches/barriers or test hooks rather than arbitrary `Thread.sleep`. Use dedicated Redis via Testcontainers to verify flushing, serialization, and real write commands. `MapSessionRepository` is handy for simple logic, but does not represent Redis repository write behavior.

## 14. Common Mistakes

- **Confusing `FlushMode` with `SaveMode`:** one decides flush timing, the other decides which attributes are saved.
- **Assuming `IMMEDIATE` means strong consistency:** writing earlier creates neither transactions nor optimistic locking.
- **Using `ALWAYS` to avoid losing data:** broader snapshot writes can increase stale overwrites.
- **Mutating mutable objects without calling `setAttribute`:** under `ON_SET_ATTRIBUTE`, changes may go untracked.
- **Using `ON_GET_ATTRIBUTE` without checking concurrent requests:** attributes read from a stale snapshot can be rewritten and overwrite newer changes.
- **Storing counters or financial data in sessions:** read-modify-write is not atomic; use an appropriate data store.
- **Optimizing solely by write count:** also measure latency, payload size, Redis CPU, and concurrency errors.
- **Assuming requests are sequential because they share a session ID:** browsers send parallel requests and load balancers distribute them across instances.

## 15. Rollout Checklist

Before releasing, verify:

- [ ] Distinguished `FlushMode` and `SaveMode`.
- [ ] Selected `ON_SAVE` or `IMMEDIATE` based on latency and write-count requirements.
- [ ] Selected `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, or `ALWAYS` based on how the application updates attributes.
- [ ] Not relying on mutating mutable objects without marking attributes to save.
- [ ] Tested parallel requests reading and writing the same attribute.
- [ ] Data needing transactions/atomic updates is stored outside the session.
- [ ] Measured Redis command rate, latency, payload size, and error rate on a representative workload.
- [ ] All instances use matching flush/save configuration and the same repository.
- [ ] Never log session IDs or full session attributes when instrumenting.

## 16. Self-Check Knowledge

You have mastered this material if you can explain:

- Which question does `FlushMode` answer and which question does `SaveMode` answer?
- Why does `ON_SAVE` usually reduce write count while making other requests see changes later?
- What does `IMMEDIATE` improve and what does it fail to solve?
- How do `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, and `ALWAYS` differ?
- Why can in-place mutations on mutable objects go unsaved under `ON_SET_ATTRIBUTE`?
- Why can `ON_GET_ATTRIBUTE` or `ALWAYS` increase the risk of overwriting with stale snapshots?
- Why can two requests incrementing a counter lose an update even when using Redis?
- When should data move out of the session into a database or atomic update mechanism?

Write policies are a trade-off between I/O cost and when changes become observable. `ON_SAVE` paired with `ON_SET_ATTRIBUTE` is usually an economical starting point for web applications; other choices should be tested against how sessions are read, mutated, and shared across requests. When data requires transactional correctness, use transactions or atomic updates at the business storage layer rather than expecting flush/save modes to solve concurrency.
