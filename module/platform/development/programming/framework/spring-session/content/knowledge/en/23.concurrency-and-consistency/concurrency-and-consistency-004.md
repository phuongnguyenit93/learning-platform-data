# Mutable Objects and Repository Change-Tracking Boundaries

Spring Session stores session attributes by attribute name. The repository can track attribute-level operations such as set, get, or remove to decide which data needs to be written to Redis, JDBC, or another store. However, the repository does not automatically observe every mutation happening inside the Java object graph.

This becomes especially important when a session contains mutable objects such as `ArrayList`, `HashMap`, DTOs with setters, or business objects with nested collections. If a request retrieves an object from the session and directly mutates a field or inner collection, Spring Session may not recognize that the top-level attribute has changed. Data in request memory looks correct, yet the change may never be persisted to the repository.

This article explains Spring Session's dirty-tracking boundaries, how `SaveMode` and `FlushMode` affect writes, why nested object mutations are easily missed, how to update via immutable objects or explicit attribute replacement, and how to test concurrency scenarios in multi-instance applications.

## 1. At What Level Does the Repository Track Changes?

A session has metadata managed by Spring Session and attributes added by the application. For example:

~~~text
Session
  id
  creationTime
  lastAccessedTime
  maxInactiveInterval
  attributes
    app.locale
    app.cart
    app.preferences
    SPRING_SECURITY_CONTEXT
~~~

When the application calls `setAttribute("app.locale", "vi-VN")`, it performs an explicit operation on the session. Likewise, `removeAttribute("app.preferences")` signals a change that the repository can record.

However, if the `app.cart` attribute is an object containing a `List<CartLine>`, and the application calls `cart.getLines().add(newLine)`, the mutation occurs inside the returned object. The session does not necessarily receive a new `setAttribute` call. Nor does the repository observe individual `add()` calls on the collection.

| Operation | Change Boundary | How the Repository Can Detect It |
|---|---|---|
| `session.setAttribute("x", value)` | Session attribute | Explicit set-attribute call exists |
| `session.removeAttribute("x")` | Session attribute | Explicit remove-attribute call exists |
| `session.getAttribute("x")` | Attribute access | May count as dirty depending on `SaveMode` |
| `value.setName("new")` after retrieving `value` | Internal object field | No corresponding session call |
| `value.getItems().add(item)` | Nested collection | No default deep dirty tracking |
| Modifying a child object inside a parent object | Object graph | Not automatically tracked field-by-field by the repository |

This is an important boundary: Spring Session manages persisting session attributes, not an ORM with deep dirty checking for every object inside an attribute.

### Example of a Mutable Object

~~~java
public class ShoppingCart implements Serializable {

    private static final long serialVersionUID = 1L;

    private final List<String> itemIds = new ArrayList<>();

    public List<String> getItemIds() {
        return itemIds;
    }

    public void add(String itemId) {
        itemIds.add(itemId);
    }
}
~~~

A controller or service can retrieve the cart and mutate it directly:

~~~java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("app.cart");

cart.add("item-42");
~~~

In request memory, the list now contains `item-42`. But if the repository only writes attributes marked dirty via `setAttribute`, then the `app.cart` attribute may not be saved. The next request may load the stale version from Redis/JDBC.

Do not assume that because an object remains in the session map, internal changes to it will be written automatically.

## 2. Spring Session Dirty Tracking Differs from ORM Dirty Checking

ORMs like Hibernate can track managed entities in a persistence context and detect certain field changes on flush. Spring Session has a different boundary: it saves session attributes according to the `Session`/`HttpSession` API and `SaveMode` policy.

Spring Session does not automatically:

- Intercept every setter invoked on an attribute object.
- Track every element added to or removed from nested collections.
- Recursively diff the entire object graph before and after a request.
- Detect changes merely because a Java object was mutated in place.
- Create business transactions for session attributes.

Therefore, do not apply the reasoning "I fetched the object from the session and modified a field, so the repository will know" as you would with an ORM-managed entity.

Treat each session attribute as a storage unit. If an attribute's value changes, the application should signal the change at that exact boundary by re-setting the attribute or choosing a `SaveMode` aligned with its access pattern.

## 3. SaveMode Determines Which Attributes Are Included in a Save

Spring Session provides `SaveMode` to control which session attributes are written when the repository receives a save operation. Three common modes:

| SaveMode | Behavior | Consequence |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Saves attributes set via `setAttribute` | Fits when the application updates by replacing/re-setting attributes |
| `ON_GET_ATTRIBUTE` | Also saves attributes read via `getAttribute` | Can support code that mutates objects after reading |
| `ALWAYS` | Saves all attributes whenever the session is saved | Avoids missing dirty attributes, but increases serialization and write work |

`ON_SET_ATTRIBUTE` is usually the economical choice when the application always calls `setAttribute` after every update. If code only mutates a child object without re-setting the attribute, the repository may not consider that attribute modified.

`ON_GET_ATTRIBUTE` marks attributes that were read to be saved when the session is saved. This can help when reading an object and mutating it in place, but it can also cause read-only attributes to be rewritten, increasing serialized payload size and I/O.

`ALWAYS` includes all attributes in the save operation. This can help when an application has many hard-to-control mutable objects, but it is not a deep dirty-tracking mechanism. It does not produce safe merges across concurrent requests and can significantly increase write costs.

Exact names and detailed behavior should be verified against your Spring Session version. Never change `SaveMode` solely because of a lost-update bug; first identify which attribute was modified and how the application interacts with the session.

## 4. ON_SET_ATTRIBUTE and In-Place Object Mutation

With `ON_SET_ATTRIBUTE`, the repository focuses on attributes set through the session API. Example:

~~~java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("app.cart");

cart.add("item-42");

// No setAttribute after mutating the object.
~~~

Here, `getAttribute` retrieves an object reference. Calling `add` only mutates the collection inside the object. The session receives no new set-attribute operation.

A clearer way to update:

~~~java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("app.cart");

cart.add("item-42");
session.setAttribute("app.cart", cart);
~~~

The final call notifies the session that `app.cart` has been set again. However, reusing the same mutated object can still make code harder to reason about and prone to race conditions if multiple requests hold references to similar state.

Better still is creating a new value and replacing it:

~~~java
ShoppingCart current =
        (ShoppingCart) session.getAttribute("app.cart");

ShoppingCart updated = current.withAddedItem("item-42");

session.setAttribute("app.cart", updated);
~~~

This makes the change explicit: the old value is read, a new value is constructed, and the session attribute is replaced.

## 5. ON_GET_ATTRIBUTE Is Not Deep Dirty Tracking

`ON_GET_ATTRIBUTE` can be helpful when code must mutate objects in place:

~~~java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("app.cart");

cart.add("item-42");
~~~

Because the attribute was read via the session API, this mode adds it to the set of attributes to save when the session is saved. That gives internal object mutations a chance to be re-serialized.

However, understand its exact limitations:

- The repository does not track individual fields or individual collection elements.
- Simply reading an attribute can cause it to be rewritten even if the request changed nothing.
- If an object is held in another variable and mutated outside the tracked access flow, do not assume the repository will notice.
- If two requests modify the same attribute, `SaveMode` provides neither merging nor distributed locking.
- If code accesses the session in a way that bypasses the repository/wrapper API, behavior may differ.

Thus, `ON_GET_ATTRIBUTE` is a read-triggered attribute selection policy, not an object-graph comparison system.

### When to Consider ON_GET_ATTRIBUTE?

Consider it when an application has legacy classes that routinely mutate collections or DTOs in place after retrieving them from the session and cannot be refactored immediately. Before enabling it:

1. Measure how many attributes are read per request.
2. Estimate the size of read objects.
3. Check the extra serializations and writes incurred.
4. Test read-only requests to see which attributes get rewritten.
5. Test Redis/JDBC load at near-production concurrency.

If most requests read many large attributes, `ON_GET_ATTRIBUTE` can sharply increase write costs.

## 6. ALWAYS and the Cost of Saving Every Attribute

`ALWAYS` includes all session attributes in every save operation, even attributes not re-set in the current request.

This can prevent a mutable attribute from being skipped simply due to a missing `setAttribute` call. Yet it carries several costs:

- Re-serializing unchanged attributes.
- Increasing bytes transmitted to Redis or the database.
- Increasing write operations and transaction durations.
- Raising CPU load from serialization/deserialization.
- Increasing the chance two requests overwrite newer updates with stale attribute snapshots.
- Causing large sessions to impact request latency.

`ALWAYS` does not resolve concurrent conflicts. If Request A and Request B both load a session, B updates the cart and saves, and then A saves its old snapshot, `ALWAYS` can cause stale data to be written back depending on repository semantics. Test actual behavior and use synchronization or store business data outside the session if stronger guarantees are needed.

Never enable `ALWAYS` as a default workaround to mask code that mutates objects without calling `setAttribute`.

## 7. FlushMode Controls Write Timing, Not Dirty-Tracking Scope

`FlushMode` answers the question "when are changes pushed down to the repository?". `SaveMode` answers the question "which attributes are included in the save operation?".

| Configuration | Question Answered |
|---|---|
| `FlushMode.ON_SAVE` | Writes when repository/filter performs save, typically at request end |
| `FlushMode.IMMEDIATE` | Writes changes earlier upon session operations |
| `SaveMode.ON_SET_ATTRIBUTE` | Selects attributes that were set |
| `SaveMode.ON_GET_ATTRIBUTE` | Selects attributes that were read |
| `SaveMode.ALWAYS` | Selects all attributes |

Servlet configuration example with Redis:

~~~java
@Configuration
@EnableRedisHttpSession(
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE,
    maxInactiveIntervalInSeconds = 1800
)
public class SessionConfiguration {
}
~~~

For JDBC, `@EnableJdbcHttpSession` supports corresponding policies in applicable versions. Verify exact properties and annotation APIs for your project version.

A request may still update `lastAccessedTime` even when no application attributes changed. `FlushMode` and `SaveMode` should not be mistaken for a way to disable all metadata writes. Similarly, `IMMEDIATE` cannot automatically detect a mutated nested field if no session operation marks the attribute.

## 8. Updating Immutable Objects and Replacing Attributes

The easiest approach to control is using immutable objects or creating a fresh copy on every update.

Cart DTO example:

~~~java
public record CartState(
        List<CartLine> lines,
        String currency
) implements Serializable {

    public CartState {
        lines = List.copyOf(lines);
    }

    public CartState withAddedLine(CartLine line) {
        List<CartLine> updated = new ArrayList<>(lines);
        updated.add(line);
        return new CartState(updated, currency);
    }
}
~~~

Updating in controller/service:

~~~java
CartState current =
        (CartState) session.getAttribute("app.cart");

CartState updated = current.withAddedLine(newLine);

session.setAttribute("app.cart", updated);
~~~

Benefits:

- Does not mutate the old object in place.
- Produces an explicit `setAttribute` call.
- Easy to unit test transformations.
- Reduces accidental sharing of mutable references across code paths.
- Easier to add schema versions and migrations when DTO structures evolve.

`List.copyOf` creates a collection that cannot be mutated through the returned reference. However, elements inside the list must also be immutable if you want to protect the entire graph. If `CartLine` is still mutable, make it an immutable value type or perform appropriate deep copying.

### When Mutable Objects Cannot Be Removed Yet

You can use a copy-update-set strategy:

1. Retrieve the current object.
2. Copy the collections/fields that need changing.
3. Construct a new object.
4. Call `setAttribute` with the new object.
5. Do not retain the old reference to mutate after setting it in the session.

Example:

~~~java
Preferences current =
        (Preferences) session.getAttribute("app.preferences");

Preferences updated = new Preferences(
        request.theme(),
        request.locale(),
        new HashMap<>(current.getFlags())
);

updated.getFlags().put("compactMode", true);
session.setAttribute("app.preferences", updated);
~~~

This example still has a mutable map inside `updated`, but the map is newly created and the attribute is re-set once modifications finish. For long-term code health, design `Preferences` to be immutable to avoid exposing mutable collections.

## 9. Removing an Attribute Is Also a Change That Must Be Recorded

When removing an attribute, use the session API:

~~~java
session.removeAttribute("app.cart");
~~~

Do not just call `session.getAttribute("app.cart")` and set internal fields to `null`. Internal object changes are still not equivalent to removing an attribute from the session.

Also do not hold a reference to a collection retrieved from the session and call `clear()` without re-setting or removing the attribute. If you want to store an empty collection, set a new value:

~~~java
session.setAttribute("app.recentItems", List.of());
~~~

If the attribute should no longer exist, use `removeAttribute`. The two states—"attribute present with an empty collection" and "attribute absent"—can carry different meanings in an application.

## 10. Avoid Mutating the Same Session Object from Multiple Threads

A session can be used by multiple concurrent requests—for example, a user opening multiple tabs or a client sending two requests almost simultaneously. Never share a mutable object reference in the session and let multiple threads mutate it concurrently.

Risky example:

~~~java
List<String> viewedItems =
        (List<String>) session.getAttribute("app.viewedItems");

// Two concurrent requests both call add/remove on the same state.
viewedItems.add(itemId);
~~~

Even if the collection is synchronized for thread safety within one JVM, that does not solve these issues:

- Two requests may load two separate snapshots from the repository.
- Each node holds its own in-memory object.
- Java synchronization only applies within the current process.
- The request that saves later can overwrite changes from the earlier save.
- The repository does not automatically provide business transactions or compare-and-set for nested objects.

Do not use `synchronized(session)` as a distributed lock. It only synchronizes threads sharing the exact same object instance in a single JVM and cannot lock across other instances.

If session data is small and purely UI-related, last-write-wins may be acceptable once its implications are understood. If every update must be preserved, use a datastore with atomic updates, optimistic locking/versioning, or business transactions.

## 11. Two Requests Updating the Same Attribute Concurrently

Suppose the session initially stores a cart with two products A and B. Two concurrent requests arrive:

- Request 1 loads snapshot `[A, B]`, adds C to get `[A, B, C]`.
- Request 2 loads snapshot `[A, B]`, adds D to get `[A, B, D]`.
- Request 1 saves first.
- Request 2 saves later.

If both write the full attribute value, the final result may be `[A, B, D]`; product C is lost. This is a lost update.

Diagram:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Request B
    A->>R: Read cart [A,B]
    B->>R: Read cart [A,B]
    A->>A: Add C -> [A,B,C]
    B->>B: Add D -> [A,B,D]
    A->>R: Save [A,B,C]
    B->>R: Save [A,B,D]
    Note over R: May end up [A,B,D], update C is lost
~~~

`SaveMode` does not solve lost updates. `ON_SET_ATTRIBUTE` helps identify which attributes were set, but if the same attribute is written from two separate snapshots, the repository still needs a conflict-handling mechanism if the business rules require it.

For cart data that must preserve every operation, store the cart in the business database and update it with controlled statements/transactions. Keep only the cart ID or UI choices in the session.

## 12. When Do You Need Versioning or Optimistic Locking?

If data is allowed in the session yet updates must not be lost, you can include a version in the object:

~~~java
public record VersionedCart(
        long version,
        List<CartLine> lines
) implements Serializable {
}
~~~

However, simply adding a `version` field to a DTO does not create optimistic locking. The repository must support an atomic compare-and-set operation: update only if the current version equals the version the request read.

Conceptual flow:

1. Read the session attribute and version N.
2. Build a new value with version N+1.
3. Write via compare-and-set conditioned on `version = N`.
4. If the update fails because the version changed, reload and merge or return a conflict.
5. Never silently overwrite with a stale snapshot.

Standard Spring Session repositories should not be treated as an optimistic-locking store for arbitrary attributes. If you need this mechanism, place the data in a business table or a dedicated repository offering conditional update APIs.

With Redis, a Lua script or atomic operations can implement compare-and-set if keys are designed properly for Redis Cluster. With a relational database, you can use a conditional `UPDATE` on version. Account for transactions, retries, and idempotency.

## 13. Separating Session Data from Business Data

Sessions are suitable for short-lived interaction state, such as:

- Selected language or theme.
- Current cart ID.
- Current step in a wizard.
- Minor UI preferences.
- `SecurityContext` per security configuration.

The following data typically belongs in the business store:

- Orders and payment status.
- Balances, inventory, and limits.
- Transaction history.
- Shopping carts expected to persist across devices or multiple days.
- Counters where lost updates are unacceptable.
- Approval flows or audited workflows.

Example where the session holds only an ID:

~~~java
session.setAttribute("app.cartId", cartId);
~~~

When the cart needs to be read, the service loads it from the database:

~~~java
String cartId = (String) session.getAttribute("app.cartId");
return cartService.load(cartId);
~~~

When updating, `cartService` uses appropriate transactions/locking. This relieves the session repository from guaranteeing consistency for complex business data.

## 14. Impact of Serialization

Spring Session typically serializes attributes when writing to the datastore and deserializes them when loading the session. Modifying an object in memory does not automatically mean bytes were updated in Redis/JDBC.

Conceptual pipeline:

1. Repository loads attribute bytes.
2. Serializer reconstructs Java objects.
3. Request reads the object from the session.
4. Application modifies the object in memory.
5. `SaveMode` decides whether the attribute is included in the save.
6. Repository serializes selected values and writes them to the store.

If an attribute is not marked for saving, the serializer may not run for that attribute in the request. Durable data remains the previous version.

Object size also matters. `ALWAYS` or `ON_GET_ATTRIBUTE` on sessions holding large graphs can spike CPU and bandwidth. Avoid storing deep object graphs, ORM entities/proxies, streams, request/response objects, or objects lacking a stable serialization strategy.

If using a JSON serializer, DTO schema changes must also be tested. If using Java serialization, classes and `serialVersionUID` must stay compatible with existing sessions from older versions. Dirty tracking does not solve schema evolution.

## 15. Testing Change-Tracking Boundaries

Write integration tests against a real repository, because mock repositories do not prove how `SaveMode` and serialization behave through filters/session wrappers.

A test matrix:

| Test Case | Configuration / Action | What to Verify |
|---|---|---|
| Set attribute | `ON_SET_ATTRIBUTE` + `setAttribute` | New value is persisted |
| In-place object mutation | `ON_SET_ATTRIBUTE` + `getAttribute` then mutate | Do not assume change is saved; verify behavior |
| Mutate then re-set | `ON_SET_ATTRIBUTE` + `setAttribute` after mutate | Attribute is persisted |
| Read then mutate | `ON_GET_ATTRIBUTE` + `getAttribute` then mutate | Read attribute is persisted per policy |
| Read-only attribute | `ON_GET_ATTRIBUTE` without mutation | Measure whether attribute is still rewritten |
| Save all attributes | `ALWAYS` | All attributes are written on save |
| Remove attribute | `removeAttribute` | Attribute is absent after reload |
| Nested collection | Add/remove element | Verify dirty boundary |
| Two concurrent requests | Both edit the same attribute | Observe lost update and conflict policy |
| Multiple instances | Node A updates, Node B reloads | Saved data is shared |
| Legacy serialization | Load fixture from prior version | Old value reads/converts properly |

### Example Test Illustrating ON_SET_ATTRIBUTE

~~~java
@Test
void replacingAttributeIsPersisted() {
    Session session = repository.createSession();

    session.setAttribute("app.locale", "vi-VN");
    repository.save(session);

    Session loaded = repository.findById(session.getId());
    assertThat(loaded).isNotNull();

    loaded.setAttribute("app.locale", "en-US");
    repository.save(loaded);

    Session reloaded = repository.findById(session.getId());

    assertThat(reloaded.getAttribute("app.locale"))
            .isEqualTo("en-US");
}
~~~

The test above demonstrates attribute replacement at the repository layer. To verify `SaveMode` in a Servlet application, test through `SessionRepositoryFilter` and the `HttpSession` wrapper, since that is where `SaveMode` controls which attributes are passed into `save`. Calling the repository API directly may not reproduce full request dirty-tracking behavior.

### Testing Mutable Object Mutations

You can write two separate requests:

1. First request creates `app.cart` and saves.
2. Next request loads cart, mutates the collection in place without calling `setAttribute`.
3. Subsequent request reloads and compares values.
4. Repeat with calling `setAttribute` after mutating.
5. Run with `ON_SET_ATTRIBUTE` and `ON_GET_ATTRIBUTE` to verify the difference.

Do not hard-code expectations from a mock alone. Use a Redis/JDBC test repository matching production dependency versions and inspect the deserialized value in the next request.

## 16. Testing Concurrent Requests and Multiple Instances

To test lost updates:

1. Create a session with an initial `cart` attribute.
2. Use two concurrent clients/requests to load the same session.
3. Hold both snapshots before writing.
4. Request A adds an item and saves.
5. Request B adds another item from its stale snapshot and saves later.
6. Load a fresh session from the repository.
7. Verify the outcome matches the designed policy: last-write-wins, merge, conflict, or atomic update.

Repeat across two application instances sharing the same Redis/JDBC store. Synchronize via latches in tests to enforce exact read/write ordering. Do not rely on fixed `Thread.sleep` calls, as they do not guarantee contention ordering.

If the application accepts last-write-wins for a UI attribute, tests should explicitly document that as acceptable behavior. If lost updates are unacceptable, tests must verify that version/CAS or business transactions prevent conflicts.

## 17. Common Mistakes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Collection changes vanish after request | Mutated nested object only without re-setting attribute | Use immutable objects or call `setAttribute` after updates |
| Write load spikes after switching to `ON_GET_ATTRIBUTE` | Many read-only attributes are also saved | Measure read attributes; consider refactoring |
| Enabled `ALWAYS` but still losing updates | Concurrent requests write stale snapshots | Use version/CAS or store business data separately |
| Only some requests see new values | Another request loaded snapshot before updater saved | Clarify read/write order and consistency requirements |
| Session holds oversized objects | Storing whole entities or collection graphs | Store only IDs or small DTOs |
| Data differs across nodes | Nodes use different serializers/`SaveMode` or namespaces | Align configurations and dependencies |
| Cleared object field but old data remains | Didn't call `setAttribute` or `removeAttribute` | Re-set or remove attribute at session boundary |
| Unit tests pass but production loses data | Tests don't run through real filter/repository | Add integration tests with Redis/JDBC and multiple nodes |

## 18. Session Attribute Design Checklist

Before storing an object in Spring Session, check:

- Is the attribute small and necessary for subsequent requests?
- Is the object mutable? If so, can it be converted to an immutable DTO?
- When modifying the object, does code call `setAttribute` again?
- Is `SaveMode` set to `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, or `ALWAYS`?
- Are the serialization and write costs of the chosen mode understood?
- Are child objects or nested collections mutated in place?
- Can two concurrent requests update the attribute simultaneously?
- Does the data require atomicity or optimistic locking?
- Should business data live in a database instead of the session?
- Do all instances share the same serializer and write policy?
- Do integration tests verify values after reloading from the repository?
- Do logs and metrics avoid exposing session IDs, cookies, and sensitive data?

## 19. Practical Rules

For session attributes, apply these rules:

1. Treat each attribute as a storage unit; do not assume the repository tracks every field inside an object.
2. Prefer immutable objects and replace attributes via `setAttribute`.
3. If you must mutate objects in place, understand `SaveMode` and test with the proper request wrapper/repository.
4. Use `ON_SET_ATTRIBUTE` when the application can re-set attributes after every change.
5. Consider `ON_GET_ATTRIBUTE` or `ALWAYS` only after measuring load and understanding trade-offs.
6. Do not treat `FlushMode` as a change-detection mechanism; it only controls flush timing.
7. Never use the session to store business data requiring transactions or zero lost updates.
8. Test two requests and multiple instances modifying the same attribute concurrently.
9. Align serializers, `SaveMode`, `FlushMode`, and versions across all nodes.
10. Place critical state in a datastore with appropriate concurrency mechanisms.

Spring Session can track operations on session attributes, but it does not automatically deep-track all mutations inside mutable objects. `SaveMode` determines which attributes are saved; `FlushMode` determines when writes happen. When an application mutates a nested collection or field without re-setting the attribute, changes may go unsaved depending on the policy. Prefer immutable objects, explicit attribute replacement, and testing against a real repository. For data requiring strong consistency across requests or multiple instances, use transactions, version/CAS, or a dedicated business datastore rather than expecting the session repository to merge mutable objects automatically.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session — SaveMode API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SaveMode.html)
- [Spring Session — FlushMode API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FlushMode.html)
- [Spring Session — Session API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/Session.html)
