# Mutating an Object Retrieved from an Attribute Directly

An attribute in `HttpSession` can hold a mutable object such as a shopping cart, a list of selections, or search filters. When calling `getAttribute()`, the application receives a reference to that object and can modify its contents without calling `setAttribute()` again. With Spring Session, this style of mutation must be understood alongside `SaveMode` and `FlushMode`: the repository must know which attributes to save, and only then decide when to write data to Redis or JDBC.

If the repository saves only attributes assigned via `setAttribute()`, calling `cart.add(product)` may mutate only the object in the request's memory without marking the attribute as needing to be written. As a result, the next request or another instance reads the old value. The safest, clearest approach is to call `session.setAttribute()` again after modifying the object, or to use immutable objects and replace them with a new instance. If you want to allow direct mutation, choose an appropriate `SaveMode` and understand its impact on write count.

## 1. Object References in the Session and Internal Mutations

`HttpSession` stores pairs of attribute names and values. For example:

```java
HttpSession session = request.getSession();
session.setAttribute("cart", new Cart());
```

`setAttribute` binds the `Cart` object to the session. On a subsequent request:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(product);
```

`getAttribute` returns the `Cart` object held in the request's session context. `cart.add(product)` invokes a method on that object; it does not call `HttpSession.setAttribute()`. From the session API's perspective, no attribute assignment or removal has just occurred.

This differs from replacing the attribute:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(product);
session.setAttribute("cart", cart);
```

The last statement explicitly notifies the session wrapper that the `cart` attribute has been set again. Under a save policy based solely on `setAttribute`, this is the critical signal that marks the attribute for saving.

You can visualize the difference as follows:

```mermaid
flowchart TD
    A[getAttribute("cart")] --> B[Receive Cart reference]
    B --> C[cart.add(product)]
    C --> D{Was setAttribute called?}
    D -->|No| E[SaveMode may not mark attribute]
    D -->|Yes| F[Attribute marked to save]
    E --> G[Risk next request reads stale data]
    F --> H[Repository writes per FlushMode]
```

## 2. Why Object Mutations Are Not Detected Automatically

Spring Session must serialize session attributes to store them in Redis or JDBC. Serialization typically happens when the repository saves the session, but the repository also has to decide which attributes to include in that write. `SaveMode` governs that decision.

A mutable object can change internal state without making any call to `HttpSession`. For example, `ArrayList.add()`, `HashMap.put()`, or `cart.setQuantity(...)` only modifies the object. If the save policy only tracks `setAttribute` operations, the repository does not know the object's contents changed.

This is not a Redis-specific bug. The same issue occurs with any Spring Session repository that applies dirty tracking based on session operations. The data store connection may be healthy, the session may exist, and the request may succeed, yet an unmarked attribute will not be updated as expected.

Example scenario:

1. Request A reads the cart from the session. The cart has one product.
2. Application code calls `cart.add(secondProduct)`.
3. The application does not call `session.setAttribute("cart", cart)`.
4. Spring Session saves the session under a policy that saves only attributes that were set.
5. Request B reads the session and still sees the old cart.

When investigating, inspect both object mutations and `SaveMode`; merely seeing repository `save()` invoked is not enough to conclude all attributes were re-serialized.

## 3. SaveMode Decides Which Attributes Are Written

Spring Session provides `SaveMode` options to balance convenience against write cost. Exact enum names and detailed behavior should be checked against the Spring Session version in use, but the common modes have these meanings:

| SaveMode | Attributes considered for saving | Consequence for mutable objects |
| --- | --- | --- |
| `ON_SET_ATTRIBUTE` | Attributes set via `setAttribute` during the request | Internal mutations without calling `setAttribute` again may not be saved |
| `ON_GET_ATTRIBUTE` | Attributes read via `getAttribute` during the request | Can save mutations after reading, even when code does not call `setAttribute` again |
| `ALWAYS` | All attributes of the session on save | Captures internal mutations, but may serialize significantly more data |

`ON_SET_ATTRIBUTE` usually saves writes when the application replaces attributes explicitly. It fits immutable objects or a convention of always calling `setAttribute` again after mutating a mutable object.

`ON_GET_ATTRIBUTE` is helpful when the application needs to mutate retrieved objects directly. Reading an attribute adds it to the set saved during a session save. However, any request that only reads an attribute may also cause it to be rewritten despite no change. This can increase serialization, Redis/JDBC writes, and contention when concurrent requests update the session.

`ALWAYS` saves all attributes whenever the session is saved. Its behavior is simple because it does not depend on whether an attribute was read or set during the request, but it can rewrite large objects or many unchanged attributes. For data-heavy sessions, serialization CPU, bandwidth, and I/O costs can climb noticeably.

Configuration example in Spring Boot, if your version supports these properties:

```yaml
spring:
  session:
    redis:
      save-mode: on-set-attribute
      flush-mode: on-save
```

To support direct mutations on read objects, you can consider:

```yaml
spring:
  session:
    redis:
      save-mode: on-get-attribute
      flush-mode: on-save
```

These are examples for the Redis repository; property names and defaults may vary by Boot/Spring Session version. For JDBC or other repositories, check the corresponding configuration. Do not switch to `ALWAYS` just to mask an unexplained update bug; establish the application's attribute-mutation convention first.

## 4. FlushMode Decides When Writes Occur

`SaveMode` answers "which attributes need saving?", while `FlushMode` answers "when are changes written to the repository?". The two policies are independent and must be understood together.

| FlushMode | Typical write timing | Impact |
| --- | --- | --- |
| `ON_SAVE` | When Spring Session finishes the session save workflow, typically at the end of the request | Allows batching changes before saving; the request must reach the save step |
| `IMMEDIATE` | Writes right away when a session change recognized by the repository occurs | Can reduce how long changes remain unsent, but increases write count |

Important point: `IMMEDIATE` does not automatically detect every mutation inside Java objects. If `SaveMode` does not mark the attribute dirty, setting `FlushMode.IMMEDIATE` does not turn a `cart.add(product)` call into `setAttribute`. Flush mode only controls when changes already recognized by the session/repository are written.

When combining `ON_GET_ATTRIBUTE` with `IMMEDIATE`, watch the ordering carefully: `getAttribute()` may mark and flush the attribute right at read time, before code calls `cart.add(product)`. Do not rely on this combination to guarantee that post-read mutations are written immediately. A safer approach is calling `setAttribute` after mutating, or using `ON_SAVE` so read attributes are persisted at the end of the request per the repository's policy.

Example `ON_SAVE` configuration:

```java
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
class SessionConfig {
}
```

Annotations and configuration attributes can differ across versions; under Spring Boot auto-configuration, prefer version-supported properties rather than adding duplicate manual configuration. Never declare two repository configurations or two `SessionRepositoryFilter` beans for the same application.

## 5. Safest Approach: Call setAttribute Again After Mutating

If the application uses `ON_SET_ATTRIBUTE`, the easiest-to-verify convention is calling `setAttribute` again after every internal object mutation.

```java
@PostMapping("/cart/items")
public String addItem(@RequestParam String productId,
                      HttpServletRequest request) {
    HttpSession session = request.getSession();

    Cart cart = (Cart) session.getAttribute("cart");
    if (cart == null) {
        cart = new Cart();
    }

    cart.add(productId);

    // Explicitly mark the attribute to be saved.
    session.setAttribute("cart", cart);

    return "redirect:/cart";
}
```

Calling `setAttribute` after mutation clarifies intent and works reliably with `ON_SET_ATTRIBUTE`. With `FlushMode.ON_SAVE`, the repository writes changes when the request completes the save workflow. With `IMMEDIATE`, changes are sent early according to the implementation's behavior.

If the attribute does not exist yet, initialize the object and set it directly. To remove an attribute, use `removeAttribute("cart")`; do not merely set a field inside the object to `null` if the goal is to remove the entire attribute from the session.

Place this convention in a dedicated session-management service or helper rather than relying on every controller to remember. For example, an `updateCart` method can read, mutate, and call `setAttribute` in one place. That reduces the chance that an endpoint forgets to mark changes.

## 6. Prefer Immutable Objects When Possible

Immutable objects do not change state after construction. When an update is needed, the application creates a new object and re-assigns the session attribute. This makes changes explicit, supports `ON_SET_ATTRIBUTE`, and lowers the risk of multiple code paths mutating the same object.

Example:

```java
public record Cart(List<String> productIds) {
    public Cart {
        productIds = List.copyOf(productIds);
    }

    public Cart add(String productId) {
        List<String> updated = new ArrayList<>(productIds);
        updated.add(productId);
        return new Cart(updated);
    }
}
```

Usage:

```java
Cart current = (Cart) session.getAttribute("cart");
if (current == null) {
    current = new Cart(List.of());
}

Cart updated = current.add(productId);
session.setAttribute("cart", updated);
```

The record in this example is structurally immutable if its nested components are also immutable. `List.copyOf` produces a list that cannot be modified through the returned reference. If objects are persisted through a serializer requiring Java serialization, ensure the type meets the serializer's requirements; records do not automatically implement `Serializable` if the application uses Java serialization.

Immutable objects do not solve all concurrency issues: two requests can still read the same old version, create two new versions, and overwrite each other. Still, immutability clarifies update inputs/outputs and prevents silent mutation.

## 7. When to Use ON_GET_ATTRIBUTE or ALWAYS?

Sometimes an application inherits legacy code where many places call `getAttribute()` and mutate objects directly. When every call site cannot be refactored immediately, `ON_GET_ATTRIBUTE` can help save attributes read during a request. Even so, weigh the consequences:

- A request that only reads the cart may also rewrite the cart.
- A request reading multiple attributes can increase the number of serialized objects.
- Concurrent requests reading and writing attributes can increase last-write-wins risks.
- With `FlushMode.IMMEDIATE`, flushing on read can happen before mutation; test specifically.

`ALWAYS` can help when the application needs simple semantics or has extensive legacy code mutating session objects without controlled access. In return, every session save may write all attributes, including large unchanged data. Before choosing it, measure session size, serialization time, write count, and data store load.

No single `SaveMode` is optimal for every application. If a session holds only a few small values and traffic is low, `ALWAYS` may be acceptable. For larger apps with many attributes or concurrent requests, an explicit update convention is usually easier to optimize and test.

## 8. Serialization and Mutable Data

Spring Session must convert attributes into storable data. For Redis, the configured serializer encodes/decodes objects; for JDBC, session data is stored per the corresponding schema and serialization strategy. Mutating an object during a request does not mean Redis/JDBC changed right away: the change exists only in the object in application memory until the repository serializes and writes it.

Principles when choosing objects to store in a session:

- Prefer small, stable, easily serializable objects.
- Avoid storing ORM entities attached to a persistence context, lazy proxies, JDBC connections, streams, threads, or objects holding unserializable resources.
- Avoid keeping a large object graph when only an ID and a few display fields are needed.
- Ensure instances running in parallel can deserialize data written by another application version.
- When changing classes or serializers, plan compatibility with older sessions still residing in Redis/JDBC.

If deserialization fails, requests can fail when reading a session attribute even when the Redis connection is healthy. Distinguish serialization errors from missing-session errors and data-store connection errors.

## 9. Concurrent Requests and Lost Update Risk

`HttpSession` is not a transactional database. Two requests from the same browser can read the same object and modify it in parallel. For example:

1. Request A reads a cart with quantity 1.
2. Request B also reads the cart with quantity 1.
3. A adds an item and saves a cart with quantity 2.
4. B adds another item to its stale object and saves a cart with quantity 2.
5. The final value may retain only B's change, losing A's change.

This is a lost update scenario. `SaveMode.ALWAYS` does not merge two objects; it only ensures the attribute is written. `ON_GET_ATTRIBUTE` likewise provides no locking or version checks. `FlushMode.IMMEDIATE` changes write timing rather than turning two operations into a transaction.

For critical business data such as billable carts, inventory counts, quotas, or permissions, store authoritative state in a database/service with transactions and concurrency control. Sessions should hold only an ID, display snapshot, or short-lived navigation state. If you must store mutable objects in the session, consider proper locking or data-layer versioning/compare-and-set; do not rely on single-instance synchronization because requests may hit different instances.

## 10. Attribute Events and Observing Changes

Servlets provide listeners such as `HttpSessionAttributeListener` to receive notifications when attributes are added, replaced, or removed through the session API. Calling `cart.add(product)` only changes fields inside the object; it does not emit `attributeAdded`, `attributeReplaced`, or `attributeRemoved` events because no attribute set/remove operation occurred.

If the application needs to audit cart changes or synchronize caches, do not rely on session listeners to detect every internal object mutation. Emit domain events from the business service, or use immutable objects with an explicit update call so events are generated where changes occur.

Do not log entire session objects for debugging. Log attribute names, operation types, correlation IDs, and summary results; avoid session IDs, cookies, tokens, or sensitive personal data.

## 11. Testing Write Policies

Tests must verify data in a subsequent request, not only inspect the object within the same request. A useful test matrix:

| Scenario | SaveMode | What to verify |
| --- | --- | --- |
| Mutate object after `getAttribute`, without calling `setAttribute` | `ON_SET_ATTRIBUTE` | Change may not be saved |
| Mutate object after `getAttribute`, without calling `setAttribute` | `ON_GET_ATTRIBUTE` + `ON_SAVE` | Read attribute is saved at end of request per policy |
| Mutate object then call `setAttribute` | `ON_SET_ATTRIBUTE` | Change is marked to save |
| Read-only request on attribute | `ON_GET_ATTRIBUTE` | Attribute may still be rewritten despite no change |
| Save all attributes | `ALWAYS` | Attribute is written on session save |
| Two requests mutating concurrently | All modes | Check for lost updates and write ordering |
| Serializer/class change across versions | All modes | Check deserialization of older session data |

Integration tests should run over HTTP:

1. Send a request initializing the session and setting `cart`.
2. Save the session cookie from the response.
3. Send an update request with that cookie; mutate the cart according to the scenario under test.
4. Send a new request with the same cookie to read the cart from the repository.
5. Compare results against expectations and inspect Redis/JDBC if needed.

For `ON_SET_ATTRIBUTE`, write two separate tests: one mutating without re-setting, and one mutating and then re-setting. This proves the application convention. For `ON_GET_ATTRIBUTE`, add a read-only test to measure unintended attribute rewrites. Use real Redis or JDBC in integration tests to verify serialization and write timing; mock repositories only verify service logic.

To test concurrency, send two simultaneous requests from two clients sharing the same session cookie, each updating a different part of the object. Verify whether updates are lost. If business logic must preserve both changes, the test must prove data-layer synchronization/transactions rather than merely proving one `setAttribute` call succeeded.

## 12. Common Pitfalls and Diagnostics

**Object changes vanish after the request.** Check `SaveMode`. If using `ON_SET_ATTRIBUTE`, find where the object is mutated and call `setAttribute` again afterward. Confirm the request completed the save step and no serialization exception occurred.

**`FlushMode.IMMEDIATE` is enabled, yet mutations still disappear.** Flush mode does not automatically detect internal object mutations. Check whether the attribute is marked dirty; call `setAttribute` after changes or pick an appropriate save mode.

**Switched to `ON_GET_ATTRIBUTE`, and Redis writes surged.** Read-only attribute requests can also trigger writes. Measure write count, object size, and accessed attributes; consider returning to `ON_SET_ATTRIBUTE` and updating code to re-set after mutation.

**One request overwrites another request's changes.** Check concurrent requests reading a stale snapshot and saving a new object. Sessions do not merge collections or object graphs; move critical data to a store with transactions or concurrency control.

**Listener does not record object field changes.** `HttpSessionAttributeListener` observes only attribute set/remove operations, not method calls inside an object. Emit domain events in the service or re-set attributes per convention.

**Deserialization errors after deployment.** Check serializers, class versions, object types stored in the session, and cross-instance compatibility during rolling deployments. Keep session attributes small and stable.

## 13. Workflow for Choosing Write Policies

1. List session attributes and identify which are mutable and which are immutable.
2. Find all places calling `getAttribute()` and modifying objects without calling `setAttribute()`.
3. Where code can be changed, standardize on re-setting after mutation or switching to immutable objects.
4. Use `ON_SET_ATTRIBUTE` when changes are explicitly marked and unnecessary writes should be minimized.
5. Consider `ON_GET_ATTRIBUTE` for legacy code that needs read objects saved, while measuring costs and selecting an appropriate `FlushMode`.
6. Use `ALWAYS` only when the cost of writing all attributes is acceptable and simple semantics offer clear value.
7. Test in a follow-up request, across another instance, with real Redis/JDBC, and under concurrent requests.

Directly mutating an object retrieved from a session is valid Java, yet the repository can persist changes only when the write policy recognizes that attribute and flushes at the right time. Calling `setAttribute` after mutation or replacing the object with an immutable version creates a clear update boundary; choosing `SaveMode` and `FlushMode` should be paired with cost measurement, serialization testing, and concurrent-request control.
