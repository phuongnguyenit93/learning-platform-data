# How Save Mode Affects Overwrites Between Concurrent Requests

## Lesson Objectives

Spring Session allows multiple requests to share a session, even when requests are handled on different Spring instances. Each request can load a copy of the session state, read attributes, modify data, and save it back. When two requests overlap, both can write different snapshots of the same session. Without understanding how the repository selects attributes to save, one request can accidentally overwrite changes just made by the other.

Spring Session provides `SaveMode` to determine which attributes are included during session saving. Save mode affects the scope of data that can be overwritten, but does not by itself resolve conflicts when two requests modify the same attribute.

After this lesson, you will be able to:

- Explain why concurrent requests can hold different session snapshots.
- Distinguish `SaveMode.ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, and `ALWAYS`.
- Predict overwrite risks when requests modify different attributes versus the same attribute.
- Understand the relationship between save mode and flush mode.
- Write explicit session update code using `setAttribute` and `removeAttribute`.
- Choose the right store for counters and business data requiring atomic updates.
- Design optimistic locking, atomic operations, or distributed locks when needed.
- Test race conditions on Redis/JDBC using the same Session ID.

## 1. Why Concurrent Requests Can Overwrite a Session

A single session is often accessed across multiple requests. A user may open multiple tabs, a browser may send background requests, a frontend may invoke parallel APIs, or a load balancer may route requests across multiple instances.

Suppose a session holds:

~~~text
cart = { itemCount: 1 }
theme = "light"
locale = "vi"
~~~

Two requests A and B carry the same Session ID. They may load the session at nearly the same moment:

- A loads snapshot S0.
- B loads snapshot S0.
- A updates the cart and saves.
- B changes the theme and saves.

Each request operates on the state it loaded. B does not automatically receive the latest change A just wrote. If B saves the entire modified snapshot S0, A's new cart data can be overwritten.

Diagram:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Session Repository
    participant B as Request B

    A->>R: Load session S0
    B->>R: Load session S0
    Note over A,B: Two requests hold two separate snapshots
    A->>A: Update cart
    B->>B: Update theme
    A->>R: Save session
    R-->>A: Cart updated
    B->>R: Save session snapshot
    R-->>B: Theme updated
    Note over R: If B writes the entire old snapshot,<br/>A's cart may be overwritten
~~~

This is a form of lost update: a change that was already saved is replaced by another write based on stale data.

This can happen within a single JVM as well as across multiple instances. Redis or JDBC is a shared store, yet sharing a data store does not automatically turn read-modify-write operations into an atomic transaction.

## 2. What Does SaveMode Control?

`SaveMode` determines the set of session attributes included when saving a session. It affects write scope and therefore affects the likelihood of one request overwriting attributes updated by another request.

The three common modes:

| Save mode | Attributes included in the save | Characteristics |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Attributes set via `setAttribute` during the current request; attribute changes tracked by the repository | Reduces rewriting attributes that were only read or unchanged |
| `ON_GET_ATTRIBUTE` | Attributes read via `getAttribute` or set during the request | Supports mutable objects modified after reading without calling setAttribute again |
| `ALWAYS` | All session attributes | Broadest save scope; easily rewrites stale snapshots and increases written data volume |

In many modern Spring Session configurations, `ON_SET_ATTRIBUTE` is the default choice. Check the defaults and repository support in the version you use.

Save mode is not a locking mechanism, does not compare snapshot versions, and does not automatically merge two changes. It only decides which attributes are included in a save.

### How Are Attributes Tracked?

With `ON_SET_ATTRIBUTE`, the application should express changes explicitly via the session API:

~~~java
session.setAttribute("cart", updatedCart);
session.removeAttribute("temporarySelection");
~~~

If you merely retrieve a mutable object and mutate fields inside it, the repository may not recognize that the attribute changed the way you expect.

Example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.setItemCount(cart.getItemCount() + 1);

// Re-set the attribute to mark the change explicitly.
session.setAttribute("cart", cart);
~~~

A cleaner design is usually using immutable objects or constructing a new snapshot and then calling `setAttribute`. This clarifies when the change occurs and reduces reliance on detecting internal object mutations.

## 3. ON_SET_ATTRIBUTE: Saving Only Modified Attributes

`SaveMode.ON_SET_ATTRIBUTE` restricts saving to attributes set during the request through the session API. This is usually the right choice when you want to reduce overwrites between requests modifying different attributes.

Suppose two requests both load:

~~~text
S0:
cart = C0
theme = light
locale = vi
~~~

Request A:

~~~java
session.setAttribute("cart", updatedCart);
~~~

Request B:

~~~java
session.setAttribute("theme", "dark");
~~~

With `ON_SET_ATTRIBUTE`, A only needs to save the cart attribute it changed, and B only needs to save theme. When the repository supports attribute-level updates accordingly, changes to two independent attributes can coexist instead of the last request rewriting the entire snapshot.

### Timeline When Modifying Different Attributes

| Time | Request A | Request B | Repository |
|---|---|---|---|
| T1 | Read cart=C0, theme=light | | S0 |
| T2 | | Read cart=C0, theme=light | S0 |
| T3 | Set cart=C1 | | S0 |
| T4 | | Set theme=dark | S0 |
| T5 | Save cart=C1 | | cart=C1, theme=light |
| T6 | | Save theme=dark | cart=C1, theme=dark |

This save mode keeps B from rewriting stale cart when B only changed theme.

However, the outcome depends on the repository and implementation version. Test against your actual Redis/JDBC repository, especially when using custom repositories or custom session implementations.

### ON_SET_ATTRIBUTE Does Not Protect the Same Attribute

If both A and B modify cart:

- A loads C0 and creates C1.
- B loads C0 and creates C2.
- A saves C1.
- B saves C2.

Both call `setAttribute("cart", ...)`. Thus both are eligible to write the cart attribute from their respective snapshots. The later write can replace the earlier write.

`ON_SET_ATTRIBUTE` does not know that C2 was computed from stale C0. It neither detects logical conflicts nor automatically merges two carts.

This is the most important limitation to remember: save mode reduces overwrites of untouched attributes, but does not resolve conflicts on the same attribute.

## 4. ON_GET_ATTRIBUTE: Also Saving Read Attributes

`SaveMode.ON_GET_ATTRIBUTE` includes attributes read via `getAttribute`, along with attributes set during the request, in the save operation.

This mode is helpful when an application stores mutable objects and modifies an object after reading it without calling `setAttribute` again.

Example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");

// Mutate the object retrieved from the session.
cart.setItemCount(cart.getItemCount() + 1);

// Without calling session.setAttribute("cart", cart).
~~~

With `ON_SET_ATTRIBUTE`, the internal object change may not be written because the attribute was not marked as set during the request. With `ON_GET_ATTRIBUTE`, reading cart places that attribute in the save set, allowing the internal object change to be persisted.

### Stale Read Risk

The same behavior can increase the risk of overwriting with stale snapshots.

Example:

1. A loads cart=C0.
2. B loads cart=C0.
3. B changes cart to C1 and saves.
4. A only reads cart, then modifies another attribute.
5. Because A read cart, `ON_GET_ATTRIBUTE` includes cart=C0 in A's save.
6. If A saves after B, cart=C1 may be replaced with C0.

A had no intention of modifying cart, yet reading the attribute put it into the save set. Therefore, `ON_GET_ATTRIBUTE` can increase write volume and create additional chances to overwrite fresh data with a stale snapshot.

Choose this mode only when you genuinely need internal object mutation support and have evaluated concurrency impact. Where possible, refactor code to use immutable objects or call `setAttribute` after mutating.

## 5. ALWAYS: Saving All Attributes

`SaveMode.ALWAYS` instructs the repository to save every session attribute whenever the session is saved.

Its advantage is simplicity for applications with mutable objects that do not want to rely on tracking which attributes were read or set. However, it has the broadest write scope.

### Snapshot Overwrite Risk

Suppose A and B both load S0:

- A changes cart to C1.
- B changes theme to dark.
- A saves all attributes.
- B saves its entire snapshot, in which cart is still C0.

After B saves, cart can revert to C0 even though A already wrote C1. B only intended to change theme, yet saving the full snapshot wiped out A's change.

`ALWAYS` also increases serialization, bytes written, and database/Redis load. When sessions hold many attributes or large objects, this overhead can be significant.

Do not pick `ALWAYS` simply because it makes a mutation bug vanish. Measure costs and test concurrent requests before adopting it.

## 6. Comparing the Three Modes Across Scenarios

| Scenario | ON_SET_ATTRIBUTE | ON_GET_ATTRIBUTE | ALWAYS |
|---|---|---|---|
| Request only reads an attribute | Usually does not rewrite read-only attribute | Read attribute is included in save set | All attributes are saved |
| Request calls setAttribute | Saves the set attribute | Saves the set attribute | Saves all attributes |
| Mutate mutable object after getAttribute without re-setting | May not save internal mutation | May save because attribute was read | Saves the whole object |
| Two requests modify two different attributes | Reduces cross-overwrite risk | May rewrite read-but-unchanged attributes | Higher cross-overwrite risk |
| Two requests modify the same attribute | Still susceptible to last-write-wins | Still susceptible to last-write-wins | Still susceptible to last-write-wins |
| Written data volume | Typically lower | Depends on read/set attribute count | Typically highest |

This table describes general principles. Details of how a repository detects attributes, writes attribute deletions, and updates metadata can differ by implementation. Verify actual behavior of the Redis, JDBC, or custom repository in use.

### Example on the Same Attribute

Suppose the visits attribute starts at 0. Two requests both execute:

~~~java
Integer visits = (Integer) session.getAttribute("visits");
session.setAttribute("visits", visits + 1);
~~~

Both A and B can read 0 and both write 1. The final result can be 1 instead of 2, even under `ON_SET_ATTRIBUTE`.

The reason is that both requests write the same attribute with a value computed from the same stale snapshot. Save mode does not perform atomic addition and has no idea that request B's increment should build on top of the 1 already written by A.

## 7. How Does SaveMode Differ from FlushMode?

`SaveMode` and `FlushMode` answer two different questions:

- Save mode: which attributes are included in the save?
- Flush mode: when are changes written to the repository?

Two common flush mode options:

| Flush mode | General behavior |
|---|---|
| `FlushMode.ON_SAVE` | Batches changes and writes when the session is saved, typically while completing the request |
| `FlushMode.IMMEDIATE` | Pushes changes to the repository early as update operations occur |

Example:

~~~java
@EnableRedisHttpSession(
    saveMode = SaveMode.ON_SET_ATTRIBUTE,
    flushMode = FlushMode.ON_SAVE
)
class SessionConfiguration {
}
~~~

This configuration limits the tracked attribute set and batches changes until session save.

Switching to `FlushMode.IMMEDIATE` may make changes appear in the repository sooner, yet it does not turn read-modify-write into an atomic operation. A and B can still read the same stale value and write conflicting results.

### Why Flush Mode Also Affects How Races Manifest

With `ON_SAVE`, multiple changes within a request may be written when the request completes. Two requests may finish in a different order than they started.

With `IMMEDIATE`, one change can be written while another request is still executing. That changes the observable ordering of writes, but does not mean the repository locks the session or merges data.

Do not pick a flush mode as a substitute for a synchronization strategy. Choose it based on write latency, write count, and repository behavior, and handle races at the data layer requiring correctness.

## 8. Configuring SaveMode for Redis and JDBC

Spring Session provides repository configuration to select save mode. Redis example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SaveMode;
import org.springframework.session.FlushMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE
)
public class RedisSessionConfiguration {
}
~~~

With JDBC:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SaveMode;
import org.springframework.session.FlushMode;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE
)
public class JdbcSessionConfiguration {
}
~~~

These examples use Servlet configuration annotations. Do not use them for WebFlux; reactive applications have their own repositories and configuration APIs.

When using Spring Boot auto-configuration, you can configure via properties supported by your Boot version rather than enabling annotations manually. Property names and support levels vary across Boot lines. Check the configuration metadata of your exact release and avoid registering multiple repository configurations simultaneously.

### Keep Configuration Consistent Across Instances

In a multi-node environment, all instances should run with compatible save mode, flush mode, serializer, and Spring Session versions.

If A uses `ON_SET_ATTRIBUTE` while B uses `ALWAYS`, the same session may be saved under different rules depending on which instance handles each request. That makes outcomes unpredictable and hard to reproduce.

Do not change save mode during a rolling deployment without testing interactions between old and new instances. If persistence configuration changes, test both directions during the transition window.

## 9. Writing Code to Reduce Unintended Overwrites

A helpful rule is for each request to update only the attributes it actually owns and modifies.

Poor example:

~~~java
SessionState state = (SessionState) session.getAttribute("state");

state.setTheme("dark");
state.setCart(updatedCart);
state.setLocale("vi");

session.setAttribute("state", state);
~~~

If state is a large object containing multiple parts updated by different requests, changing theme alone can rewrite a stale cart.

A better organization splits independent attributes:

~~~java
session.setAttribute("theme", "dark");
session.setAttribute("locale", "vi");
session.setAttribute("cartSnapshot", updatedCart);
~~~

Splitting attributes lets `ON_SET_ATTRIBUTE` scope each save to the modified data. However, if values must remain consistent as a single unit, splitting them can produce partially updated states. In that case, store them as a versioned business aggregate updated atomically in an appropriate data store.

### Prefer Immutable Objects

Immutable DTO example:

~~~java
public record CartSnapshot(int itemCount, long version) {
}
~~~

Update by constructing a new object:

~~~java
CartSnapshot current =
        (CartSnapshot) session.getAttribute("cart");

CartSnapshot updated =
        new CartSnapshot(current.itemCount() + 1, current.version() + 1);

session.setAttribute("cart", updated);
~~~

This makes changes explicit and pairs cleanly with `ON_SET_ATTRIBUTE`. Still, version in this example is merely accompanying data; without compare-and-set or a version check in the data store, it does not prevent lost updates on its own.

## 10. When Do You Need Atomic Operations Instead of Session Attributes?

Do not use the session as the sole store for data requiring accurate concurrent updates.

Common examples needing atomicity:

- Usage or attempt counters.
- Inventory quantities.
- Balances or quotas.
- Order statuses.
- Reward points.
- Connection or device limits.
- Workflow state updated by concurrent requests.

For Redis counters, use atomic commands on a dedicated business key:

~~~java
Long value = stringRedisTemplate
        .opsForValue()
        .increment("metrics:login-attempts");
~~~

Redis executes the increment atomically for that key. This is the application's own business data, not an internal key managed by Spring Session.

With SQL, you can use an atomic update statement:

~~~sql
UPDATE shopping_cart
SET item_count = item_count + 1
WHERE cart_id = :cartId;
~~~

The database performs the increment in a single statement rather than the application reading a value and writing a new one from a stale snapshot.

The session can hold a cart ID or UI details. Primary business state belongs in a data store designed for transactions and concurrency.

## 11. Optimistic Locking for Updates to the Same Record

If two requests must modify the same aggregate and a simple atomic update is not possible, optimistic locking can be used.

Each record carries a version. A request reads version V, computes the new state, and updates only if the database version is still V.

Example:

~~~sql
UPDATE shopping_cart
SET payload = :newPayload,
    version = version + 1
WHERE cart_id = :cartId
  AND version = :expectedVersion;
~~~

If 1 row is updated, the request wins and the version increments. If 0 rows are updated, another request updated first; the current request must reload, merge, or report a conflict per business rules.

### Optimistic Locking Workflow

1. Read data together with its version.
2. Compute changes on the snapshot.
3. Send conditional update checking the version.
4. If the update succeeds, return the result.
5. If the version no longer matches, reload data.
6. Reapply the operation if possible or return a conflict.

Do not merely put a version field in the session and compare it in Java. Checking and updating the version must execute atomically in an authoritative data store. Otherwise, two requests can still read the same version and both overwrite.

## 12. Distributed Locks: Use Only When Truly Necessary

Some complex workflows require serializing operations on a resource. In those cases, consider a distributed lock in Redis or a dedicated locking system.

Do not use:

~~~java
synchronized (session) {
    // Update session
}
~~~

The session object in request A is not necessarily the same Java object as in request B. Across multiple instances, a monitor in JVM A does not lock JVM B at all.

If using a distributed lock, design:

- Lock TTL to prevent holding forever if a worker crashes.
- Unique owner token.
- Release mechanism verifying the caller owns the lock.
- Lock wait timeout and contention handling.
- Fencing token or protection against stale operations after lease expiration.
- Idempotency for retries.
- Metrics for wait time and timeout count.

A simple lock with TTL can still suffer when an old worker continues running after lock expiry and a new worker acquires the lock. Fencing tokens help the data store reject operations from an older worker carrying a lower token.

Distributed locks add complexity and can reduce throughput. Whenever business logic can be expressed with atomic updates, optimistic locking, or transactions, those approaches are usually easier to control.

## 13. Same Attribute vs. Multiple Attributes: Case Analysis

Suppose a session has:

~~~text
profile = { theme: light, locale: vi }
cart = { itemCount: 1 }
~~~

Two requests:

- A changes theme inside profile.
- B changes locale inside profile.

If both save a single profile object, they modify the same session attribute, profile. Even with `SaveMode.ON_SET_ATTRIBUTE`, both write the entire profile object from their own snapshots. The later write can erase the earlier request's change.

If split into two session attributes `theme` and `locale`, `ON_SET_ATTRIBUTE` can restrict each save to the specific attribute that changed. This reduces cross-overwrites.

However, if theme and locale must be updated together under a business rule, splitting them into two attributes may be inappropriate. Define aggregate boundaries based on consistency needs, not merely to reduce bytes written.

### Decision Table

| Data pattern | Recommended approach |
|---|---|
| Independent attributes with minimal coupling | Split attributes and use ON_SET_ATTRIBUTE |
| Small immutable DTO with explicit request updates | Call setAttribute with a new object |
| Mutable object needing in-place mutation | Consider ON_GET_ATTRIBUTE or re-setting attribute; evaluate stale overwrites |
| Concurrent requests updating the same counter | Use atomic increments outside the session |
| Aggregate requiring conflict detection | Use optimistic locking/versioning in the database |
| Operations needing complex serialization | Consider distributed locks with fencing |

## 14. Testing Race Conditions with the Same Session ID

Tests must ensure two requests truly share one Session ID and overlap in execution.

A procedure:

1. Start the application with a real Redis or JDBC repository.
2. Create a session with cart=C0 and theme=light.
3. Capture the Session ID cookie.
4. Create two request clients sending that same cookie.
5. Use a barrier or latch in the test so both requests load the session before either saves.
6. A modifies only cart.
7. B modifies only theme.
8. Control save ordering to reproduce the race.
9. Read the session via a third request.
10. Compare the outcome against save mode expectations.

### Testing a Same-Attribute Race

Repeat the scenario, except A and B both read visits=0 and both set visits=1. The test should show that `ON_SET_ATTRIBUTE` does not automatically accumulate two increments.

Do not write tests that simply fire two requests quickly and hope they overlap. Without a barrier, tests may run sequentially and fail to reproduce the race.

### Comparing Save Modes

You can run the same scenario with:

- `ON_SET_ATTRIBUTE`: check whether changes on independent attributes avoid rewriting untouched attributes.
- `ON_GET_ATTRIBUTE`: check whether a read attribute can be rewritten from a stale snapshot.
- `ALWAYS`: check whether the last request can rewrite the entire snapshot.
- `ON_SAVE` and `IMMEDIATE` flush modes: observe differences in write timing, without expecting either mode to solve same-attribute lost updates.

Assertions must match the actual repository and version. Do not assume every implementation writes individual attributes with the exact same SQL statements or ordering.

## 15. Testing with MockMvc vs. Real Repositories

MockMvc is helpful for testing the Servlet filter chain and a single application context. However, using an in-memory mock session does not verify how Spring Session persists attributes or behaves across multiple instances.

To test save mode properly:

- Use a real Spring Session repository.
- Use a test Redis instance or Testcontainers when using Redis.
- Use the corresponding database when using JDBC.
- Send two HTTP requests with the same cookie.
- Ensure request overlap using a latch/barrier.
- Inspect final attributes via a fresh request or repository API.
- Repeat across two instances to verify distributed behavior.

With multiple instances, ensure the two requests actually hit two different JVMs. If sticky sessions route both to the same node, the test does not prove concurrency through the shared repository.

### Outcomes to Verify

1. Requests that only read attributes do not unintentionally alter data under the chosen mode.
2. Requests calling setAttribute persist the new value.
3. Two requests modifying two independent attributes do not unintentionally overwrite each other under the appropriate mode.
4. Two requests modifying the same attribute clearly show lost updates without concurrency control.
5. ON_GET_ATTRIBUTE saves internal mutations on read objects, but can rewrite stale snapshots.
6. ALWAYS writes more broadly and can generate more writes.
7. Flush mode changes write timing, not atomic merging.

## 16. Measuring the Performance Impact of SaveMode

Save mode affects how many attributes must be serialized and written to the repository. When sessions hold many objects or large payloads, the difference can be substantial.

Useful metrics:

- Session saves per request.
- Number of attributes serialized.
- Total session bytes written.
- Serialization/deserialization duration.
- Repository save duration.
- Redis command latency or JDBC update latency.
- Requests encountering lost updates or business-layer conflicts.
- Serialization error rate.

Do not benchmark performance with a single request. Use a workload with concurrent requests and attribute distributions resembling production.

`ON_SET_ATTRIBUTE` usually reduces work when requests modify only a few attributes. `ON_GET_ATTRIBUTE` depends on how many attributes are read. `ALWAYS` typically costs more because it saves all attributes. Yet actual results also depend on repository, serializer, object sizes, and how requests use the session.

Never optimize save mode at the expense of correctness. Reducing bytes written is pointless if business updates are lost.

## 17. Common Mistakes and Misconceptions

**ON_SET_ATTRIBUTE prevents all lost updates.**  
No. Two requests setting the same attribute can still overwrite each other. Save mode has no version check or merge.

**ALWAYS is safer because it always saves everything.**  
No. Saving an entire stale snapshot can overwrite multiple newer attributes and increase write costs.

**ON_GET_ATTRIBUTE saves only modified attributes.**  
No. Reading an attribute can also place it into the save set. A stale snapshot that was read can overwrite newer changes from another request.

**Mutating an object in the session is automatically detected by the repository.**  
Do not assume that. With ON_SET_ATTRIBUTE, call setAttribute after mutating or use immutable objects to mark changes explicitly.

**FlushMode.IMMEDIATE solves races.**  
No. It changes write timing; it does not provide atomic read-modify-write or conflict detection.

**synchronized(session) locks the session across all instances.**  
No. A Java monitor only synchronizes threads using the same object inside one JVM, not a distributed lock.

**Two requests sharing a cookie automatically merge data.**  
No. Sharing a Session ID only looks up the same session in the repository; each request can still hold its own snapshot.

**Sticky sessions solve concurrency.**  
No. They may pin requests to one node, but do not eliminate parallel requests inside the same JVM and do not replace concurrency control.

**Sessions are a good place for business counters.**  
Not if counters need accurate updates under concurrent load. Use atomic operations or transactions in the business data store.

## 18. Selection and Operations Checklist

Before choosing a save mode, answer:

- How many attributes does a session have, and what is its average size?
- Which attributes do requests typically read or write?
- Are objects mutable?
- Do multiple requests update the same attribute concurrently?
- Are attributes independent, or part of one aggregate requiring consistency?
- Does the repository track changes via set/remove attribute as expected?
- Which save modes and flush modes are supported in the version in use?
- Do all instances share identical configuration?
- Are there integration tests for races using the same Session ID?
- Which data should move out of the session into a business database/Redis?
- Are optimistic locking or atomic operations in place for critical data?
- Are metrics tracking bytes written and update errors?

A common starting point is `ON_SET_ATTRIBUTE` paired with explicit updates via `setAttribute`. Afterward, measure workload and test races. Choose `ON_GET_ATTRIBUTE` or `ALWAYS` only when mutation patterns demand it and overwrite consequences are well understood.

## 19. Self-Check

1. Why can two requests with the same Session ID still overwrite each other's data?
2. What does `SaveMode` decide when a session is saved?
3. Which kind of overwrite does `ON_SET_ATTRIBUTE` help reduce?
4. Why does `ON_SET_ATTRIBUTE` not solve two requests modifying the same attribute?
5. How does `ON_GET_ATTRIBUTE` support mutable objects?
6. Why can ON_GET_ATTRIBUTE rewrite a stale snapshot even if a request only reads an attribute?
7. Why does `ALWAYS` carry a broader overwrite risk?
8. How does `SaveMode` differ from `FlushMode`?
9. Why is `FlushMode.IMMEDIATE` not an atomic operation?
10. When should counters be moved out of the session?
11. How does optimistic locking detect conflicts?
12. Why does `synchronized(session)` fail to protect a session across multiple instances?
13. What must a test do to genuinely reproduce two concurrent requests?
14. Which metrics help evaluate the performance impact of save mode?

### Answer Hints

1. Each request can load its own snapshot; a later save can write data based on a stale snapshot.
2. The set of attributes included in the save.
3. It reduces rewriting attributes that were only read or unchanged in the request.
4. Both requests set the same attribute; the later write can replace the earlier write's value.
5. Read attributes are included in the save set, so internal object mutations can be written even without calling setAttribute again.
6. Because the request holds an object from a stale snapshot, and reading causes the attribute to be saved again.
7. It saves all attributes, including untouched attributes that may already be stale.
8. SaveMode selects which attributes are saved; FlushMode selects when writes happen.
9. It only pushes writes earlier; it does not lock read-modify-write or compare versions.
10. When counters must increment accurately without lost updates under concurrent requests.
11. An update succeeds only if the current version still matches the version read; otherwise, the request detects a conflict.
12. A monitor only synchronizes threads on the same object within one JVM, not across JVMs.
13. Use the same cookie, a barrier/latch so both requests read before either writes, and control save ordering.
14. Save count, serialized attribute count, bytes written, serialization/save duration, Redis/JDBC latency, and conflict rate.

## Conclusion

`SaveMode` decides which attributes are included in a session save. `ON_SET_ATTRIBUTE` is usually a strong starting point because it writes only attributes explicitly changed by the request, reducing the chance of one request rewriting stale snapshots of other attributes. `ON_GET_ATTRIBUTE` supports mutable objects that were read but can persist stale data; `ALWAYS` saves all attributes and has the widest write scope.

No save mode automatically resolves conflicts when two requests modify the same attribute. `FlushMode` likewise controls only write timing. For counters, balances, inventory, or aggregates needing consistency, use atomic operations, transactions, or optimistic locking in the business data store. Test using the same Session ID, overlapping requests, and a real Redis/JDBC repository to verify both correctness and write cost.
