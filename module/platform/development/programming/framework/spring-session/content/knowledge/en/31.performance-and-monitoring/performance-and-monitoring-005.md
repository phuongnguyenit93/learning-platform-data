# Impact of FlushMode, SaveMode, and Attribute Reads

Spring Session stores session state outside the JVM so multiple requests and multiple instances can share an HttpSession. Each request can read or modify attributes such as shopping carts, UI preferences, authentication details, and workflow progress. How the repository writes these changes directly affects latency, Redis/JDBC access counts, serialization volume, and the risk of overwrites when multiple requests update the same session concurrently.

Two frequently confused settings are FlushMode and SaveMode. FlushMode determines **when** changes are pushed to the store. SaveMode determines **which attributes** are included in a save. Reading attributes can also affect SaveMode: with ON_GET_ATTRIBUTE, accessed attributes are marked for saving, allowing in-place mutations of mutable objects to be persisted even if the application does not call setAttribute() again.

There is no single optimal choice for every application. Using ON_SAVE together with ON_SET_ATTRIBUTE usually saves I/O when the application updates attributes explicitly. ON_GET_ATTRIBUTE is useful for mutable objects modified in place. ALWAYS can support legacy code but increases write volume. IMMEDIATE reduces the delay before changes reach the store, yet can generate multiple writes per request and expose intermediate state.

## 1. Session read and save lifecycle

In Servlet applications, Spring Session integrates HttpSession via SessionRepositoryFilter. The filter provides an HttpSession wrapper wired to SessionRepository. When a request needs the session, Spring Session loads it from the repository or creates a new one. As the application reads and updates attributes, the wrapper tracks changes according to the repository's policy.

With save-at-request-end configuration, changes are pushed to the repository when the response commits or when the filter invokes save per lifecycle. High-level flow:

    HTTP request
        |
        v
    SessionRepositoryFilter
        |
        v
    Load Session from Redis/JDBC
        |
        v
    Controller reads / modifies attributes
        |
        v
    Session wrapper tracks changes
        |
        v
    Response commit / repository.save()
        |
        v
    Flush attributes per SaveMode
        |
        v
    Redis or JDBC

For code calling SessionRepository directly, the application must call save(session) per the repository contract. With HttpSession integration, do not look for a nonexistent save method on Servlet HttpSession; the Spring Session filter coordinates saving.

## 2. FlushMode controls when writes happen

FlushMode has two common options:

- ON_SAVE: changes are written when SessionRepository.save(session) is called.
- IMMEDIATE: changes are written as early as possible when the session changes, depending on the repository implementation.

ON_SAVE batches changes within a request and is generally suitable for standard web applications. When a request updates multiple attributes, the repository can save them at the save boundary rather than issuing a write for every setAttribute call.

IMMEDIATE shortens the window during which changes live only in request memory. This can be useful if another component needs to see changes before the response ends or if the application has an explicit mid-request session save flow. In return, many small changes can trigger multiple I/O operations, increasing latency and load on the store.

FlushMode does not decide which attributes are saved. It only decides when the repository pushes already-marked changes to the store.

## 3. SaveMode controls which attributes are written

SaveMode determines the set of session attributes included in a save operation. Common options:

| SaveMode | Behavior |
|---|---|
| ON_SET_ATTRIBUTE | Saves attributes set via Session.setAttribute() |
| ON_GET_ATTRIBUTE | Saves attributes set or read via Session.getAttribute() |
| ALWAYS | Saves all session attributes on every save |

ON_SET_ATTRIBUTE fits when code replaces an attribute with a new value on every update. The repository does not have to rewrite attributes that were merely read.

ON_GET_ATTRIBUTE supports mutable objects. When the application reads an attribute, the repository marks that attribute to be saved on flush/save. If code mutates the object in place after reading without calling setAttribute() again, the change can still be persisted.

ALWAYS requires saving all attributes on every save. It is straightforward for legacy code lacking consistent update rules, though it typically carries the highest serialization and write cost.

## 4. Distinguishing the two configuration axes

Remember:

- FlushMode = write timing.
- SaveMode = scope of attributes written.

For example:

| Configuration | When does it write? | Which attributes are written? |
|---|---|---|
| ON_SAVE + ON_SET_ATTRIBUTE | On repository save | Set attributes |
| ON_SAVE + ON_GET_ATTRIBUTE | On repository save | Set or read attributes |
| ON_SAVE + ALWAYS | On repository save | All attributes |
| IMMEDIATE + ON_SET_ATTRIBUTE | As soon as possible after change | Set attributes |
| IMMEDIATE + ON_GET_ATTRIBUTE | Per repository's immediate mechanism | Attributes set or marked on read |
| IMMEDIATE + ALWAYS | Per repository's immediate mechanism | All attributes per implementation semantics |

The two axes combine but do not replace each other. Choosing IMMEDIATE does not make the repository save all attributes; choosing ALWAYS does not mean data is written immediately on setAttribute if FlushMode is still ON_SAVE.

With IMMEDIATE and ON_GET_ATTRIBUTE, inspect the exact semantics of your repository version. Marking attributes on read combined with flush timing can behave differently from ON_SAVE, especially if the application mutates objects after reading. Test rather than guessing from enum names.

## 5. Configuring Redis with FlushMode and SaveMode

Example Servlet application configuration using Spring Session Redis:

~~~java
@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE,
    redisNamespace = "shop:prod:spring-session"
)
public class SessionConfiguration {
}
~~~

Corresponding imports reside in Spring Session:

~~~java
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;
~~~

This configuration suits code that updates attributes explicitly: every meaningful change calls setAttribute(), and Spring Session saves at the save boundary. Ensure every instance of the same application uses compatible configuration.

Spring Boot also provides properties to configure Redis sessions by version. If using auto-configuration, check metadata for your exact Boot version instead of unintentionally enabling annotations simultaneously. Never create two competing SessionRepositoryFilters or two competing repositories.

## 6. Updating attributes in a way ON_SET_ATTRIBUTE can track

With ON_SET_ATTRIBUTE, the clear approach is creating a new value or calling setAttribute() after updates:

~~~java
Cart cart = (Cart) session.getAttribute("cart");

if (cart == null) {
    cart = new Cart();
}

cart.add(product);

session.setAttribute("cart", cart);
~~~

The setAttribute() call informs the session wrapper that the cart attribute was set and needs saving. This pattern is also clear during code review: where state mutates is explicit.

With immutable objects, you can create a new instance:

~~~java
Cart current = (Cart) session.getAttribute("cart");
Cart updated = current.adding(product);

session.setAttribute("cart", updated);
~~~

Immutable updates reduce the risk of mutating an object without the repository noticing. They also make reasoning easier when multiple requests run concurrently, though immutability alone does not solve lost updates across requests.

If code only mutates an object internally without calling setAttribute(), ON_SET_ATTRIBUTE may fail to recognize that the attribute changed. This is a frequent reason why data looks right in the current request yet the next request reads the old value.

## 7. Why reading an attribute can matter

Java objects stored in a session are often mutable. Calling getAttribute() returns a reference to that object. Mutating through the reference does not automatically invoke the Session API again:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(product);
// Does not call session.setAttribute("cart", cart)
~~~

With ON_SET_ATTRIBUTE, the repository only learns an attribute was set when setAttribute() is called. Calling cart.add() only mutates the in-memory object; the wrapper may receive no dirty signal.

With ON_GET_ATTRIBUTE, reading via getAttribute() marks the attribute to be saved on save. When the request ends and the session is saved, the repository can write back the cart object modified in place.

This is why SaveMode.ON_GET_ATTRIBUTE is useful for code using mutable collections, maps, or objects. However, an attribute that is only read without modification can also be included in the save, increasing I/O.

## 8. Example ON_GET_ATTRIBUTE configuration for mutable objects

Example:

~~~java
@Configuration
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_GET_ATTRIBUTE
)
public class MutableSessionConfiguration {
}
~~~

And the update code:

~~~java
public void addProduct(HttpSession session, Product product) {
    Cart cart = (Cart) session.getAttribute("cart");

    if (cart == null) {
        cart = new Cart();
        session.setAttribute("cart", cart);
    }

    cart.add(product);
}
~~~

When cart already exists, getAttribute("cart") marks the attribute for saving under ON_GET_ATTRIBUTE. After cart.add() mutates the object, the save at request end can persist the updated version.

If a new cart is created, setAttribute() still marks the attribute. Thus both creation and update branches have a persistence path.

Verify with an integration test against a real repository. Do not inspect only the in-request object, because the in-memory object may already reflect changes even if they were never written to Redis.

## 9. Reading an attribute without modifying it can still cause writes

ON_GET_ATTRIBUTE carries a specific cost for read-only requests. For instance, a controller that only displays the cart:

~~~java
@GetMapping("/cart")
public Cart viewCart(HttpSession session) {
    return (Cart) session.getAttribute("cart");
}
~~~

If SaveMode is ON_GET_ATTRIBUTE, the read cart can be marked to be written when the session is saved. Consequently, a read-only request can still trigger serialization and a repository write.

If a user opens multiple tabs or the frontend calls multiple endpoints in parallel, requests reading the same attribute can generate substantial extra writes. For sessions holding large objects, this cost easily becomes a bottleneck.

Do not choose ON_GET_ATTRIBUTE merely because your code calls getAttribute(). Use it only when mutable attributes are genuinely modified in place and cannot easily be converted to explicit updates.

## 10. SaveMode.ALWAYS and full-write overhead

ALWAYS saves all attributes during a save, regardless of whether an attribute was set or read during the request. It can keep legacy code working when multiple places hold mutable references and mutate objects without notifying the session wrapper.

In return:

- Many unrelated attributes get serialized.
- Read-only requests can trigger full-session writes.
- Large sessions increase bandwidth and write latency.
- Concurrent requests can overwrite each other with stale snapshots.
- Redis/JDBC load grows with every session-backed request.

Example configuration:

~~~java
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ALWAYS
)
class LegacySessionConfiguration {
}
~~~

ALWAYS should be treated as an intentional choice for legacy code or cases with measured benefit, not a default setting "just to be sure no data is lost." It provides no locking, version checks, or attribute merging.

## 11. FlushMode.ON_SAVE and request boundaries

ON_SAVE batches marked changes and writes them when repository.save() is called. In Servlet integration, the Spring Session filter manages save timing per the response/request lifecycle. This typically avoids writing to Redis or JDBC on every setAttribute() within the same request.

Example of a controller updating multiple attributes:

~~~java
session.setAttribute("checkout.step", "ADDRESS");
session.setAttribute("checkout.address", address);
session.setAttribute("checkout.updatedAt", Instant.now());
~~~

With ON_SAVE, changes are persisted at the save boundary. The repository may execute one or multiple internal commands; do not assume all changes become an atomic transaction simply because save() is invoked once.

If code calls SessionRepository directly, it must call save(session) in the corresponding synchronous or reactive pipeline. ON_SAVE does not automatically save an arbitrary Session that a service never passes to repository.save().

## 12. FlushMode.IMMEDIATE and write amplification

IMMEDIATE instructs the repository to push changes to the store as soon as possible. For a request setting multiple attributes:

~~~java
session.setAttribute("profile.name", name);
session.setAttribute("profile.locale", locale);
session.setAttribute("profile.timezone", timezone);
~~~

Depending on the implementation, these changes may trigger multiple writes instead of being batched until request-end save. This increases:

- Number of Redis commands or JDBC statements.
- Network round trips.
- Serialization and CPU cost.
- Connection occupancy.
- Latency on requests performing multiple updates.

IMMEDIATE can shorten the time data exists only in the request-handling node's memory. However, if the store is slow or failing, the request may fail immediately at the update call rather than at response completion. Exact behavior depends on repository and version.

Do not pick IMMEDIATE solely to improve durability. Actual durability also depends on Redis persistence/replication or database transactions and durability. Early flushing does not replace backups, replication policies, or business transactions.

## 13. IMMEDIATE can expose intermediate state

Suppose a request updates checkout state in three steps:

1. Set checkout.status = ADDRESS.
2. Write the shipping address.
3. Set checkout.status = PAYMENT.

With IMMEDIATE, another request can observe partial changes before all business logic finishes, depending on flush order and how the repository writes. If a later step fails, the store may still retain partially written state.

ON_SAVE helps batch changes within the scope of a request before saving, though it does not guarantee atomicity across an entire workflow or across multiple requests. If state requires atomic transitions, use a business transaction or a versioned aggregate in a dedicated database.

Sessions should hold UI/transient state. Do not use FlushMode to turn multiple session attributes into a checkout, money transfer, or inventory update transaction.

## 14. Comparing common combinations

| Need | Configuration to consider | Reason |
|---|---|---|
| Immutable values or replaced via setAttribute | ON_SAVE + ON_SET_ATTRIBUTE | Fewer writes, easy to control |
| Mutable object read then mutated in place | ON_SAVE + ON_GET_ATTRIBUTE | Read marks attribute for save at request end |
| Legacy code mutating many objects without re-setting | ON_SAVE + ALWAYS | Covers attributes, though at high cost |
| Another component must see changes early | IMMEDIATE + appropriate SaveMode | Reduces delay before writing |
| Large session, heavy read traffic | ON_SAVE + ON_SET_ATTRIBUTE | Avoids rewriting attributes that were only read |
| Business data requiring atomicity | Do not rely on session mode combinations | Use business transactions/stores |

This table is a guideline. Verify defaults and semantics for your specific repository. In particular, IMMEDIATE combined with ON_GET_ATTRIBUTE can exhibit behavior sensitive to mark and flush timing; test on your exact version before deploying.

## 15. Impact of attribute size

Session save cost depends on attribute count and size. A session with a few short strings behaves very differently from one holding a large object graph with a cart, search results list, and linked entities.

For instance, ON_GET_ATTRIBUTE can cause a request reading a large search.results attribute to trigger serialization/writes. ALWAYS can rewrite all large attributes on every save. IMMEDIATE can emit multiple updates within one request.

Mitigations:

- Store IDs/references instead of full entities or large lists.
- Keep session DTOs small and stable.
- Do not store files, images, or large binaries in the session.
- Do not serialize JPA proxies or cyclic object graphs.
- Use immutable values where possible.
- Separate rebuildable caches from the authentication session.
- Measure serialized payload size instead of just counting attributes.

If a large attribute serves only a single page, consider loading data from a service/cache by ID instead of carrying it in the session across every request.

## 16. Impact on Redis

With Redis, session changes are typically stored as keys/hashes plus expiration metadata per implementation. SaveMode determines which attributes are written; FlushMode determines when changes are sent.

ON_GET_ATTRIBUTE and ALWAYS can increase the number of fields written and bytes serialized. IMMEDIATE can increase round trips or update commands. With multiple nodes, elevated write load can hurt latency for other requests sharing the same Redis instance.

Monitor:

- Write commands per session-backed request.
- Redis command latency p50/p95/p99.
- Network bytes in/out.
- Redis and application CPU.
- Key/session count and memory usage.
- Serialization duration and payload size.
- Active/pending connection pool counts.
- Write error and timeout rates.

Do not infer cost solely from setAttribute call counts in code. The repository may batch or split commands depending on flush mode, serializer, and version. Measure against real Redis or a production-equivalent environment.

## 17. Impact on JDBC

With a JDBC repository, writing attributes can produce SQL statements updating metadata and the attributes table. How the implementation issues statements and transactions depends on Spring Session version, database, and configuration.

ON_GET_ATTRIBUTE can pull read-only attributes into saves. ALWAYS can cause many attributes to be rewritten. IMMEDIATE can increase SQL statement counts or short transactions. Consequences include:

- Increased row updates and index maintenance.
- Increased transaction/connection time.
- Increased lock contention when concurrent requests modify the same session.
- Increased WAL/redo logs and database I/O.
- Cleanup jobs contending with save operations.

Measure SQL statement counts, rows affected, lock waits, transaction durations, and connection pool metrics. Do not assume JDBC and Redis suffer identical write amplification just because they share the same enum.

## 18. Impact of attribute reads on application load

To evaluate ON_GET_ATTRIBUTE, measure both read and write requests. A dashboard may read 5 session attributes on every request; if every read marks attributes to be saved, write load can rise even though the user changed nothing.

Breakdown by endpoint type:

| Endpoint | Session behavior | Configuration to consider |
|---|---|---|
| Read-only profile page | Reads locale/theme | ON_SET_ATTRIBUTE avoids unnecessary writes |
| Mutable cart update | Reads then mutates Cart in place | ON_GET_ATTRIBUTE or re-call setAttribute |
| Change locale | Replaces one small value | ON_SET_ATTRIBUTE |
| Stateless API | Does not need session | Avoid creating/loading session if possible |
| Legacy workflow | Many hard-to-fix mutable objects | Measure ALWAYS before accepting the cost |

If code can be updated cleanly, calling setAttribute after mutations usually allows keeping a more economical SaveMode and makes code intent easier to verify.

## 19. Concurrent updates and stale writes

FlushMode and SaveMode are not locking mechanisms. They do not prevent two requests from loading the same snapshot and saving in arbitrary order.

Example:

- Request A loads a cart with two items.
- Request B loads the same cart, adds a third item, and saves.
- Request A modifies a different attribute while using ALWAYS, overwriting with its stale cart snapshot.
- The third item can be lost.

ON_SET_ATTRIBUTE narrows the scope of attributes written if request A did not set cart. ON_GET_ATTRIBUTE may still mark cart if A read it. ALWAYS has the broadest write scope. Even so, if A and B both set the same attribute, last-write-wins can still occur.

If data requires strict correctness, use optimistic locking, atomic operations, or business transactions. Do not treat SaveMode as a merge or compare-and-set mechanism.

## 20. Common issues with mutable objects

| Symptom | Possible cause | Fix |
|---|---|---|
| Modified a List, but next request sees old data | ON_SET_ATTRIBUTE did not detect internal object mutation | Call setAttribute again or use ON_GET_ATTRIBUTE |
| Read-only requests generate many Redis writes | ON_GET_ATTRIBUTE marks read attributes | Use only when needed; switch to immutable/explicit set |
| Every request writes the entire large session | SaveMode.ALWAYS | Switch to ON_SET_ATTRIBUTE if code permits |
| Multiple write commands within a single request | FlushMode.IMMEDIATE | Use ON_SAVE unless early visibility is required |
| Another node observes incomplete state | IMMEDIATE flushes each change individually | Consolidate state or use a business transaction |
| Updates lost during concurrent requests | Stale snapshots and last-write-wins | Versioning, locks, or atomic updates |
| Save fails at end of response | ON_SAVE throws error at save boundary | Monitor persistence errors and do not swallow them |
| Session attributes deserialize slowly | Large payload or CPU-heavy serializer | Shrink DTOs and measure serialization |

Do not fix missing-attribute bugs by switching straight to ALWAYS before identifying the root cause. That setting may mask a tracking bug while inflating writes and worsening stale overwrites.

## 21. Testing SaveMode against real behavior

An integration test should use a real repository or production-compatible environment and multiple separate requests. Each request must reload the session from the store rather than reusing the same in-memory object.

Scenarios:

1. With ON_SET_ATTRIBUTE, set an attribute via setAttribute and verify the next request reads the new value.
2. With ON_SET_ATTRIBUTE, read a mutable object and mutate it in place without re-setting; verify the test reproduces that the mutation is not persisted.
3. With ON_GET_ATTRIBUTE, repeat the case above and verify the mutation is saved after the attribute was read.
4. With ON_GET_ATTRIBUTE, only read an attribute and measure whether a save/write occurs.
5. With ALWAYS, mutate a mutable object and verify the attribute is written during save.
6. Compare a session with one small attribute against a session with a large payload.
7. Test multiple requests reading the same attribute.
8. Test two requests updating the same attribute and observe stale writes.
9. Test setting an attribute when the request errors before response commit.
10. Test serialization errors and repository unavailability.
11. Repeat across both Redis and JDBC if both stores are supported.
12. Run two instances to confirm data can be read back from another node.

Mock repositories help verify API calls but do not prove serialization, Redis commands, SQL statements, TTL, or concurrency semantics.

## 22. Testing FlushMode and write boundaries

To distinguish ON_SAVE and IMMEDIATE:

1. Send a request updating multiple attributes.
2. Use a test observer or repository instrumentation to record save/flush timestamps.
3. With ON_SAVE, verify changes are pushed at the save boundary.
4. With IMMEDIATE, verify changes are sent early per repository semantics.
5. Have a second request read the session while the first request is updating to observe intermediate state visibility.
6. Simulate store failures between updates.
7. Measure command counts and latency per request.
8. Check response and session store behavior when a request aborts or a node stops.

Do not use Thread.sleep() as proof of flush ordering. Use latches, barriers, test hooks, or instrumentation to control exact points inside a request.

## 23. Comparable performance measurement

When comparing configurations, keep all other factors identical:

- Same node count and request concurrency.
- Same session payload and serializer.
- Same repository/store version.
- Same timeout, namespace, and network path.
- Same read/write request ratio.
- Same initial dataset and warm-up duration.

Metrics to collect:

| Metric | Purpose |
|---|---|
| Request latency p50/p95/p99 | See user-facing impact |
| Repository save count/request | Measure write frequency |
| Bytes serialized/session | Measure payload cost |
| Attribute count saved | Measure SaveMode scope |
| Redis commands or SQL statements | Measure store I/O |
| Serialize/deserialize CPU | Measure object processing cost |
| Connection wait/hold time | Measure pool pressure |
| Error/timeout rate | Detect overloaded configurations |
| Stale update/conflict count | Evaluate consistency |

Compare ON_SAVE + ON_SET_ATTRIBUTE, ON_SAVE + ON_GET_ATTRIBUTE, ON_SAVE + ALWAYS, and IMMEDIATE with an appropriate SaveMode. Do not measure throughput alone; a setting might raise throughput while dropping mutable updates or causing stale writes.

## 24. Choosing configuration by session data style

A practical approach:

**Immutable data or updated via setAttribute**

Use ON_SAVE + ON_SET_ATTRIBUTE. This is usually efficient because only explicitly replaced attributes need writing.

**Mutable objects modified in place**

Prefer updating code to call setAttribute again or create new immutable objects. If code cannot be changed, consider ON_GET_ATTRIBUTE and measure read-induced write amplification.

**Legacy code where attribute mutation cannot be controlled**

ALWAYS can serve as a transitional solution. Measure payloads, write rates, and concurrency before broad rollout; plan to reduce reliance on this setting.

**Changes needed early on another node**

Consider IMMEDIATE when requirements genuinely demand visibility prior to the save boundary. Recognize that multiple changes may be written separately and intermediate state may be observable. If atomicity is required, use a business data store.

**Heavy reads and large sessions**

Avoid ON_GET_ATTRIBUTE and ALWAYS unless required. Use ON_SET_ATTRIBUTE, shrink session size, and avoid creating sessions for stateless endpoints.

## 25. Notes when using JDBC and Redis in the same system

An application typically selects one primary SessionRepository per Web application context. If multiple applications or profiles use different stores, manage each configuration carefully so duplicate filters/repositories are not created.

FlushMode and SaveMode may be supported across different repositories, yet how they translate into Redis commands or SQL statements is implementation-specific. Check the API, annotations, and configuration properties for the deployed Spring Session version. Do not assume a Redis annotation configuration works identically for JDBC or vice versa.

If switching stores in tests, re-verify:
- Save timing.
- Which attributes are written.
- Serialization.
- Transaction boundaries.
- TTL/expiration.
- Behavior when two requests update concurrently.
- I/O operation counts and latency.

## 26. Controlled optimization workflow

1. Measure a baseline with the current FlushMode and SaveMode.
2. Identify mutable attributes and places where code only mutates objects in place.
3. Update code to call setAttribute or use immutable values where possible.
4. Try ON_SAVE + ON_SET_ATTRIBUTE and verify data across a new request.
5. If read-time tracking is still required, try ON_GET_ATTRIBUTE and measure writes triggered by read-only requests.
6. Try ALWAYS only when justified for legacy compatibility and after measuring payloads/write rates.
7. Try IMMEDIATE only when early visibility is demonstrably needed.
8. Check intermediate state and store failure behavior.
9. Test concurrency and stale writes across multiple instances.
10. Compare latency, throughput, repository writes, serialized bytes, and error rates.
11. Deploy a canary, watch metrics, and retain rollback capability.
12. Document the chosen configuration along with assumptions about attribute styles.

Do not optimize based solely on a tiny benchmark. Production session payloads and read/write ratios often differ from dev environments.

## Conclusion

FlushMode and SaveMode solve two different problems. FlushMode.ON_SAVE defers writes until repository.save() is called; IMMEDIATE pushes changes earlier but can raise I/O and expose intermediate state. SaveMode.ON_SET_ATTRIBUTE saves only explicitly set attributes; ON_GET_ATTRIBUTE also marks read attributes to support in-place mutation of mutable objects; ALWAYS saves every attribute and is usually the costliest. Reading attributes can thus turn a seemingly read-only request into a request that performs writes. Favor explicit updates or immutable objects, pick modes based on real data, measure Redis/JDBC operations and serialization, and test concurrency to ensure performance tuning does not lose or overwrite session state.

## References

- Spring Session Reference: https://docs.spring.io/spring-session/reference/
- Spring Session Redis Configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Session API - FlushMode: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FlushMode.html
- Spring Session API - SaveMode: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SaveMode.html
- Spring Session Redis API: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/config/annotation/web/http/EnableRedisHttpSession.html
