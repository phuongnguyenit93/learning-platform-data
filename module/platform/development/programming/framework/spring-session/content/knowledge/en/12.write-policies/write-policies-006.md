# When Re-assigning an Attribute Is Needed for Changes to Be Recorded

When using Spring Session with Redis, session attributes are stored in the data store and can be reloaded in the next request or from another Spring instance. An easy bug to introduce occurs when the application retrieves a mutable object from the session, mutates it directly, and ends the request without calling `setAttribute` again. The data in the request's memory changed, yet Spring Session's write policy may fail to recognize that the attribute needs to be saved.

With `SaveMode.ON_SET_ATTRIBUTE`, Spring Session saves only attributes placed via a set operation. Therefore, after mutating a `List`, `Map`, or custom mutable object retrieved from the session, the application must re-assign the attribute with `setAttribute` to mark the change. This lesson explains why, how to write safe code, and how `SaveMode`, `FlushMode`, serialization, and concurrent updates relate.

## 1. Why Object Mutations in a Session May Not Be Saved

Sessions usually store values as name–value pairs. For example, an application stores a list of cart items:

```java
HttpSession session = request.getSession();
session.setAttribute("cartItems", new ArrayList<String>());
```

In a later request, the application reads the list and adds an item:

```java
@PostMapping("/cart/add")
public String addItem(HttpServletRequest request) {
    HttpSession session = request.getSession();

    List<String> items = (List<String>) session.getAttribute("cartItems");
    items.add("BOOK-001");

    return "redirect:/cart";
}
```

Calling `items.add(...)` mutates the `List` object referenced by `items`. It does not call `HttpSession.setAttribute`. With `SaveMode.ON_SET_ATTRIBUTE`, Spring Session tracks attribute-setting operations at the session level; the framework does not intercept every internal method such as `List.add`, `Map.put`, or setters on a custom object.

Consequently, the request can finish with the modified list in memory while the change is never marked to be written to the repository. The next request, or another instance, may reload the old value from Redis.

This is not a Redis bug. Redis simply stores what the repository sends. The issue is that the application modified internal object state without informing the dirty-tracking mechanism that the session attribute needs to be persisted.

## 2. Re-assigning the Attribute After Modification

With `SaveMode.ON_SET_ATTRIBUTE`, the straightforward fix is calling `setAttribute` again after modifying the object:

```java
@PostMapping("/cart/add")
public String addItem(HttpServletRequest request) {
    HttpSession session = request.getSession();

    @SuppressWarnings("unchecked")
    List<String> items = (List<String>) session.getAttribute("cartItems");

    if (items == null) {
        items = new ArrayList<>();
    }

    items.add("BOOK-001");
    session.setAttribute("cartItems", items);

    return "redirect:/cart";
}
```

The line `session.setAttribute("cartItems", items)` is the crucial step. It notifies the `HttpSession` wrapper provided by Spring Session that the `cartItems` attribute was set and must be considered when saving the session.

Creating a brand-new object is not strictly mandatory if the existing type can be reused safely. However, copying before re-assigning often makes update flows clearer, especially to avoid mutating an object still referenced elsewhere:

```java
@SuppressWarnings("unchecked")
List<String> current = (List<String>) session.getAttribute("cartItems");

List<String> updated = current == null
        ? new ArrayList<>()
        : new ArrayList<>(current);

updated.add("BOOK-001");
session.setAttribute("cartItems", updated);
```

Copying keeps mutations on a fresh collection and then replaces the session value with a single `setAttribute`. It also lowers the risk of multiple code paths sharing a reference to one collection and mutating it unexpectedly.

## 3. Examples with Map and Custom Objects

The same rule applies to `Map`. `put()` modifies only the Map object; it does not call the session API:

```java
@SuppressWarnings("unchecked")
Map<String, Integer> preferences =
        (Map<String, Integer>) session.getAttribute("preferences");

if (preferences == null) {
    preferences = new HashMap<>();
}

preferences.put("pageSize", 50);
session.setAttribute("preferences", preferences);
```

With custom objects, calling setters on the object likewise does not equal `HttpSession.setAttribute`:

```java
UserPreferences preferences =
        (UserPreferences) session.getAttribute("preferences");

if (preferences == null) {
    preferences = new UserPreferences();
}

preferences.setTheme("dark");
preferences.setLocale("vi-VN");

// Mark the attribute as changed so SaveMode.ON_SET_ATTRIBUTE records it.
session.setAttribute("preferences", preferences);
```

This example assumes `UserPreferences` is a type that the application's serializer can store and restore. When using Redis, verify serialization configuration and compatibility across application versions.

If an object contains multiple levels of nested mutable objects, Spring Session also does not automatically track deep mutations inside the graph. After modifying a nested field, you still must call `setAttribute` for the top-level attribute holding that object.

## 4. SaveMode Controls Which Attributes Are Saved

Spring Session provides `SaveMode` to decide the scope of attributes written when a session is saved. Common modes:

| Mode | Behavior | When is it useful? |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Saves only attributes placed via a set operation | When the application explicitly calls `setAttribute` for every change; reduces unnecessary writes |
| `ON_GET_ATTRIBUTE` | Saves attributes retrieved via `getAttribute` | When the application often reads and mutates mutable objects and wants reads to mark attributes for saving |
| `ALWAYS` | Saves all session attributes when saving the session | When prioritizing simplified dirty tracking and accepting higher write costs |

`ON_SET_ATTRIBUTE` is usually economical on writes because only attributes that were set are saved. In return, the application must follow the rule: after mutating a mutable object, call `setAttribute` again for that attribute name.

`ON_GET_ATTRIBUTE` can help when code reads and mutates objects without re-assigning them, because reading an attribute marks it for saving. However, attributes that are merely read may also be rewritten at the end of the request, increasing serialization and storage work. This mode does not make mutable objects thread-safe and does not resolve conflicts between concurrent requests.

`ALWAYS` writes all attributes whenever the session is saved. This simplifies change tracking, at the cost of serializing and writing more data to Redis—including unchanged attributes. For large sessions or high request rates, the overhead can be substantial.

## 5. Configuring SaveMode for Redis

When configuring Spring Session Redis manually with annotations, you can set `SaveMode` explicitly:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(saveMode = SaveMode.ON_SET_ATTRIBUTE)
class RedisSessionConfiguration {
}
```

The example above targets Servlet applications and assumes `RedisConnectionFactory` is configured. When using Spring Boot auto-configuration, configure the `save-mode` property under the Spring Session Redis namespace matching your Boot version instead of adding manual annotations. Property prefixes can differ across Boot generations; check configuration metadata and documentation for the exact version.

YAML example for Boot versions using the `spring.session.redis` namespace:

```yaml
spring:
  session:
    redis:
      save-mode: on-set-attribute
```

In newer Spring Boot lines with a different Redis Session namespace, this property may live under `spring.session.data.redis.save-mode`. Do not copy prefixes verbatim across major versions without checking your project's version.

## 6. SaveMode Differs from FlushMode

Two commonly confused settings are `SaveMode` and `FlushMode`, yet they answer two different questions:

- `SaveMode`: **which attributes** are written when the session is saved?
- `FlushMode`: **when** are changes pushed to the repository?

With Redis, `FlushMode.ON_SAVE` typically batches changes and writes when Spring Session invokes the session save operation, such as at request completion. `FlushMode.IMMEDIATE` pushes changes to the store earlier, as soon as an appropriate update operation occurs. Immediate mode can increase Redis round trips.

Both policies can be configured together:

```java
@Configuration
@EnableRedisHttpSession(
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE)
class RedisSessionConfiguration {
}
```

With this configuration, the application must mark attributes via set operations; changes are written when the session is flushed/saved in the request lifecycle. Calling `setAttribute` does not mean data is immediately written to Redis if the flush mode batches changes until the save point.

Conversely, choosing `FlushMode.IMMEDIATE` does not automatically detect deep changes inside a mutable object. If no operation tracked by Spring Session occurs, there is nothing to flush. Therefore, object updates and write-timing policies must be handled separately.

## 7. Removing Attributes and Replacing Values

When you want to remove an attribute, use `removeAttribute`:

```java
session.removeAttribute("cartItems");
```

In the Servlet API, calling `setAttribute(name, null)` also has attribute-removal semantics. Even so, `removeAttribute` expresses intent more clearly. Do not use `null` assignment as a way to mark a mutable object as changed.

When replacing the entire value, call `setAttribute` with the new value:

```java
session.setAttribute("cartItems", new ArrayList<>(updatedItems));
```

When mutating an object in place, call `setAttribute` with the modified object:

```java
preferences.setTheme("dark");
session.setAttribute("preferences", preferences);
```

In both cases, the attribute name must match the stored name. A mistyped name can create a new attribute while the old value remains.

## 8. Serialization Remains Mandatory

Calling `setAttribute` again only helps Spring Session recognize that the attribute needs to be saved. It does not guarantee that every object can be serialized by the Redis repository.

When storing sessions in Redis, ensure:

- The object type is compatible with the configured serializer.
- Nested objects are also serializable.
- Data structures are compatible across concurrently running instances.
- Class changes in a new deployment do not prevent other instances from decoding older sessions.
- Unnecessary large objects or object graphs are not kept in the session.

If the serializer fails, the save operation can fail even though `setAttribute` was called. Watch for exceptions and repository errors, and test reading the attribute back from a new request or another instance.

## 9. Reassignment Does Not Solve Concurrent Updates

Re-assigning an attribute helps dirty tracking detect changes, but it does not turn a read–modify–write sequence into an atomic operation.

For example, two requests updating a cart item count simultaneously:

1. Request A reads `count = 2`.
2. Request B also reads `count = 2`.
3. A increments to 3 and calls `setAttribute`.
4. B increments to 3 and calls `setAttribute`.
5. If B writes after A, the final value may be 3 instead of 4.

```mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis repository
    participant B as Request B
    A->>R: Read count = 2
    B->>R: Read count = 2
    A->>A: Increment to 3
    B->>B: Increment to 3
    A->>R: setAttribute and save count = 3
    B->>R: setAttribute and save count = 3
    Note over R: One increment may be lost
```

If data requires exact updates under concurrent load, consider:

- Moving high-contention business data into a database with proper transactions.
- Using atomic Redis operations when data and business rules permit.
- Using well-designed locks or versioning mechanisms.
- Avoiding treating session attributes as transactional storage for critical updates.

Do not try to solve lost updates by switching from `ON_SET_ATTRIBUTE` to `ALWAYS`. Writing all attributes can still overwrite a newer update with stale data.

## 10. Recommended Code Patterns

### Pattern 1: Mutate in Place, Then Re-assign

```java
@SuppressWarnings("unchecked")
List<String> items = (List<String>) session.getAttribute("items");
if (items == null) {
    items = new ArrayList<>();
}
items.add(itemId);
session.setAttribute("items", items);
```

This pattern is concise and works well when a single code path owns updating the object during the request.

### Pattern 2: Copy, Then Replace

```java
@SuppressWarnings("unchecked")
List<String> current = (List<String>) session.getAttribute("items");

List<String> next = current == null
        ? new ArrayList<>()
        : new ArrayList<>(current);

next.add(itemId);
session.setAttribute("items", next);
```

This pattern makes pre- and post-update values clear and avoids mutating an object shared across multiple references in the same process.

### Pattern 3: Use Immutable Objects

For small data, you can construct a new value instead of mutating the existing object:

```java
UserPreferences current =
        (UserPreferences) session.getAttribute("preferences");

UserPreferences next = current == null
        ? new UserPreferences("light", "vi-VN")
        : new UserPreferences("dark", current.getLocale());

session.setAttribute("preferences", next);
```

This example assumes `UserPreferences` is designed to be immutable or never mutated after creation. The immutable pattern makes updates easier to reason about, though you still must call `setAttribute` so Spring Session recognizes the new value.

## 11. Testing to Catch Unsaved Attributes

A unit test checking only that `List.add` mutated a list in memory is not enough to prove the session was saved. Test through the repository or a subsequent request.

Integration test flow:

1. Create a session and store an initial mutable attribute, such as `items = [A]`.
2. Load the session in the next request.
3. Add `B` to the list.
4. Run two branches: one without calling `setAttribute` again, and one calling `setAttribute("items", items)`.
5. Complete session saving under the configured flush mode.
6. Reload the session from the repository or send a new request with the same session ID.
7. Confirm the branch that re-assigned keeps `[A, B]` under `ON_SET_ATTRIBUTE`; the branch without re-assignment may still have only `[A]`.
8. Repeat with `Map` and custom objects to cover object graphs.

If testing `ON_GET_ATTRIBUTE` or `ALWAYS`, write separate tests for each policy. Do not extrapolate one mode's behavior from tests for another mode.

Additional scenarios to test:

- `ON_SAVE` and `IMMEDIATE` flush modes to understand when data appears in Redis.
- Serialization failures when an attribute has an unsupported type.
- Two concurrent requests modifying the same attribute.
- Requests handled on a different instance to confirm data is truly shared.
- Session TTL to ensure saving updates does not inadvertently skew session expiration.

## 12. Diagnosing Lost Changes

When users report that cart or preference changes vanish after the next request, check in order:

1. Verify whether the session ID is identical across both requests or if a new session was created.
2. Check whether the attribute is read from the session with the expected type.
3. Check the active `SaveMode`. If it is `ON_SET_ATTRIBUTE`, locate every path mutating mutable objects and confirm each calls `setAttribute` afterward.
4. Check `FlushMode` to see whether changes are written immediately or at request completion.
5. Check serialization errors, Redis connection failures, and exceptions during save.
6. Read back from the repository or a fresh request; do not inspect only the object within the same request.
7. If concurrent requests occur, check for lost updates and write ordering.
8. Across multiple instances, compare namespace, serializer, and application versions.

Common symptoms:

| Symptom | Possible cause | Resolution |
|---|---|---|
| Element added to list in controller, but next request sees old list | Called only `List.add` without `setAttribute` under `ON_SET_ATTRIBUTE` | Re-assign attribute after modifying |
| `Map.put` not persisted | Internal Map change was not tracked | Call `session.setAttribute("map", map)` after updating |
| Called `setAttribute` yet Redis did not change immediately | `FlushMode.ON_SAVE` batches changes | Check after request completion or use an appropriate flush mode |
| Re-assigned attribute but save failed | Serialization or Redis connection error | Check exceptions, serializer, and connectivity |
| One update disappears when two requests run concurrently | Lost update from read–modify–write | Use synchronization or an appropriate business data store |
| Instance A sees new data, instance B sees old data | Different namespace, flush error, or incompatible serializer config | Compare configuration and read back from the shared repository |

## 13. Choosing the Right Write Policy

With small sessions and clear update points, `ON_SET_ATTRIBUTE` is an effective choice: every change must be expressed as an attribute assignment. This is also the clearest convention when mutable objects are modified in controllers or services.

Choose `ON_GET_ATTRIBUTE` if application rules fit saving every read attribute and you have measured the resulting write cost. Choose `ALWAYS` when you want every attribute saved on each session save and can accept higher serialization/Redis costs. Whichever mode you pick, test against the exact repository and version running in production.

For mutable objects, the safe rule of thumb is: read the attribute, apply the change, and call `setAttribute` with the updated value. Copies or immutable objects can make update flows easier to control. Then let `FlushMode` decide write timing per configuration. When concurrent requests can update the same value, design an appropriate consistency mechanism; re-assignment only marks changes—it does not create transactions or concurrency locks.
