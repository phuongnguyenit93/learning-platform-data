# Removing Attributes and Syncing Changes to the Store

Sessions often contain multiple attributes with different lifecycles: user context, UI preferences, a shopping cart ID, or temporary workflow data. When an attribute is no longer needed, the application must remove it from the session and ensure the change is written to the repository. If only an in-memory object is modified without the repository recognizing it, old data can reappear on the next request or on another instance.

Spring Session lets Servlet applications continue working through `HttpSession` while storing data in a shared store such as Redis or JDBC. Attribute removal, change tracking, and flush timing are coordinated by `SessionRepositoryFilter`, the session implementation, and the repository. If the application invokes `SessionRepository` directly, application code itself is responsible for calling `save` after modifying the session.

This chapter belongs to the write-policies section of `SPRING_SESSION`: managing Spring application sessions independently of any single server via a shared data store. The focus is properly removing an attribute, understanding how Spring Session detects changes, distinguishing `SaveMode` from `FlushMode`, and handling concurrent updates.

## 1. Removing an Attribute from HttpSession

The Servlet API provides `removeAttribute(name)` to remove an attribute from a session. Afterward, `getAttribute(name)` returns `null` and the attribute name no longer appears in the session's attribute list.

```java
@PostMapping("/checkout/clear-draft")
public void clearCheckoutDraft(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        return;
    }

    session.removeAttribute("app.checkout.draft");
}
```

`getSession(false)` avoids creating a new session merely to delete data. If no current session exists, the endpoint exits without creating a new cookie or session record.

Under the Servlet contract, calling `setAttribute(name, null)` also removes the attribute. Even so, `removeAttribute` expresses intent more clearly and is easier to read during maintenance:

```java
session.removeAttribute("app.ui.locale");

// Equivalent in effect for Servlet HttpSession:
session.setAttribute("app.ui.locale", null);
```

Removing an attribute differs from `session.invalidate()`. `removeAttribute` deletes only the specified data; other attributes and the session ID remain intact. `invalidate()` ends the entire session, rendering all attributes unavailable and requiring the user to create or receive a new session on a subsequent request if needed.

| Operation | Scope of impact | When to use |
|---|---|---|
| `removeAttribute(name)` | A single attribute | Removing drafts, UI choices, or temporary data |
| `setAttribute(name, null)` | A single attribute, equivalent to removal per Servlet API | May appear in generic code; prefer `removeAttribute` for clarity |
| `invalidate()` | The entire session | Logout or ending the session by policy |

## 2. Is Attribute Removal Persisted to Redis/JDBC?

When a request passes through `SessionRepositoryFilter`, `HttpSession` is backed by Spring Session's wrapper. `setAttribute` and `removeAttribute` calls are recorded in the session state managed by the repository. At save time, the repository propagates those changes to the data store.

With Redis, session attributes are typically represented inside the session's hash data; when an attribute is removed, the repository deletes the corresponding field or records the deletion change as defined by the implementation. With JDBC, the repository stores attributes under the Spring Session schema and deletes the corresponding attribute row. The application should not manually run `HDEL` or `DELETE` directly on internal structures because doing so can bypass repository metadata, indexes, and compatibility rules.

For code using `HttpSession`, there is no need to call `save()` manually after every `removeAttribute`. The Spring Session filter manages committing the session in the request/response lifecycle. For code using `SessionRepository` directly, the application must call `save(session)` to write the modified state.

## 3. Distinguishing the Two Session Usage Flows

### 3.1. Through HttpSession and SessionRepositoryFilter

This is the standard pattern in Spring MVC. The controller receives `HttpServletRequest`, retrieves `HttpSession`, and adds or removes attributes. Because the filter wraps the request and response, changes are persisted according to the session repository's flush/save policies.

```java
@PostMapping("/profile/reset-preferences")
public void resetPreferences(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        return;
    }

    session.removeAttribute("app.profile.theme");
    session.removeAttribute("app.profile.time-zone");
}
```

Never store an `HttpSession` in a field of a singleton service for reuse in another request. Retrieve the session from the current request; the session is shared state that can be accessed across multiple requests and multiple instances.

### 3.2. Directly Through SessionRepository

Some services or background jobs need to manipulate a session by ID without an `HttpServletRequest`. In that case, you can inject `SessionRepository<S>` and call the repository API. With this approach, load the session, modify it, and explicitly call `save`.

```java
import org.springframework.session.MapSession;
import org.springframework.session.SessionRepository;
import org.springframework.stereotype.Service;

@Service
public class SessionMaintenanceService {

    private final SessionRepository<MapSession> repository;

    public SessionMaintenanceService(
            SessionRepository<MapSession> repository) {
        this.repository = repository;
    }

    public boolean removeDraft(String sessionId) {
        MapSession session = repository.findById(sessionId);
        if (session == null) {
            return false;
        }

        session.removeAttribute("app.checkout.draft");
        repository.save(session);
        return true;
    }
}
```

The example uses `MapSession` to illustrate the generic type; the actual session type must match the repository configured by the application. `SessionRepository.findById` returns `null` when the session is not found. When operating directly, omitting `repository.save(session)` leaves changes in the in-memory object without guaranteeing persistence to the store.

If you want to terminate the entire session, use `repository.deleteById(sessionId)` instead of removing attributes one by one. For a session within the current request, `invalidate()` is usually more appropriate because it participates properly in the Servlet and logout lifecycles.

## 4. SaveMode: Choosing Which Attributes Are Written

`SaveMode` determines which session attributes are included in a save operation. It answers **"which attributes need to be saved?"** rather than deciding when writes hit Redis/JDBC.

Common modes:

| SaveMode | Behavior | Consequence |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Saves attributes set or removed via `Session.setAttribute` / `Session.removeAttribute` | Efficient for changes with explicit set/remove operations |
| `ON_GET_ATTRIBUTE` | Saves attributes that were read or written | Can catch objects retrieved and mutated during the request, but requires understanding the added write cost |
| `ALWAYS` | Saves all session attributes when the session is saved | Easy to capture mutable object changes, but can write more data than necessary |

`ON_SET_ATTRIBUTE` is a good fit when the application replaces attribute values with `setAttribute` and removes them with `removeAttribute`. It is also commonly chosen as the default in modern Spring Session configurations, though you should check your project's actual version and configuration.

Example explicitly enabling set/remove-based saving:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(saveMode = SaveMode.ON_SET_ATTRIBUTE)
public class SessionWriteConfiguration {
}
```

When using `ON_SET_ATTRIBUTE`, call `setAttribute` after creating a new value and call `removeAttribute` when removing an attribute. Do not assume the repository will automatically detect every mutation inside Java objects to which the application holds references.

## 5. Mutating a Mutable Object Inside an Attribute

A common mistake is storing a collection in the session, retrieving it, and mutating it directly:

```java
@SuppressWarnings("unchecked")
List<String> recentItems =
        (List<String>) session.getAttribute("app.recent-items");

if (recentItems != null) {
    recentItems.add("item-42");
}
```

With `SaveMode.ON_SET_ATTRIBUTE`, calling `add` does not invoke `setAttribute` or `removeAttribute`. Spring Session may not mark this attribute as changed, so the update may not be persisted to the store.

A clearer pattern is constructing a new value and re-setting the attribute:

```java
@SuppressWarnings("unchecked")
List<String> current =
        (List<String>) session.getAttribute("app.recent-items");

List<String> updated = current == null
        ? new ArrayList<>()
        : new ArrayList<>(current);
updated.add("item-42");

session.setAttribute("app.recent-items", updated);
```

Replacing the value lets Spring Session recognize the change under `ON_SET_ATTRIBUTE`. You can use immutable DTOs or copy collections to avoid multiple requests mutating the same mutable object.

`ON_GET_ATTRIBUTE` can help in models where the application reads and mutates mutable objects, because read attributes are included in the save set. However, it increases the number of attributes written and does not resolve conflicts when concurrent requests modify the same value. `ALWAYS` writes all attributes on every session save, which also increases serialization and I/O. Choose the mode based on how your code mutates data, session size, and measurements.

## 6. FlushMode: When Changes Are Written to the Store

`FlushMode` answers **"when are session changes written?"**. It is independent of `SaveMode`: one setting selects the set of attributes to save, while the other selects flush timing.

| FlushMode | Behavior | When to consider |
|---|---|---|
| `ON_SAVE` | Saves the session when `SessionRepository.save(session)` is called | Fits request-based flows, batching changes and saving at the commit boundary |
| `IMMEDIATE` | Writes changes to the repository as early as possible when they occur | Consider when changes must be visible sooner, accepting more I/O operations |

With `SessionRepositoryFilter`, Spring Session manages when save/commit is invoked during the request lifecycle. `ON_SAVE` generally batches a request's changes into the save operation at request end or upon response commit per the integration. `IMMEDIATE` can write deltas earlier, yet does not turn multiple attribute operations into an atomic business transaction.

Example configuring both policies:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
        flushMode = FlushMode.ON_SAVE,
        saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class SessionWriteConfiguration {
}
```

This is an illustrative configuration for Spring Session Redis Servlet. Annotation attributes and package names must match your project's dependency version. In Spring Boot, corresponding values can be configured via properties if supported by the Boot version, such as `spring.session.redis.flush-mode` and `spring.session.redis.save-mode`.

## 7. Combining SaveMode and FlushMode

The two policies work together. For example:

| SaveMode | FlushMode | Meaning |
|---|---|---|
| `ON_SET_ATTRIBUTE` | `ON_SAVE` | Saves only set/removed attributes at the time the repository is asked to save |
| `ON_SET_ATTRIBUTE` | `IMMEDIATE` | Saves only set/remove deltas, written early as changes happen |
| `ON_GET_ATTRIBUTE` | `ON_SAVE` | Saves read/written attributes when the request commits the session |
| `ALWAYS` | `ON_SAVE` | Writes all attributes at save time |
| `ALWAYS` | `IMMEDIATE` | Writes early per flush policy and includes all attributes per SaveMode; can produce substantially more I/O |

Do not choose `ALWAYS` and `IMMEDIATE` merely to "be sure data is saved". Both modes can increase serialization count and Redis writes, especially when a session has many attributes or requests perform multiple updates. Measure latency, Redis command count, and payload size before changing configuration.

## 8. Removing Attributes and Already-Read Data

When using `ON_SET_ATTRIBUTE`, removals must be expressed via `removeAttribute` or `setAttribute(name, null)` so the session implementation records a removal delta. Do not modify internal data structures directly or merely delete an element inside a collection and expect the repository to interpret that as removing the whole session attribute.

Example removing one attribute while keeping others:

```java
session.removeAttribute("app.checkout.draft");
session.setAttribute("app.ui.locale", "vi-VN");
```

After the request commits, the repository persists the removal of `app.checkout.draft` and updates `app.ui.locale`. The session ID can remain unchanged; the cookie is not necessarily deleted because the session still exists.

If removing a principal attribute or `SecurityContext`, understand the authentication impact. Removing a custom attribute does not automatically log out Spring Security if `SecurityContext` remains. Conversely, removing `SPRING_SECURITY_CONTEXT` directly does not replace the full logout flow. Use Spring Security's logout handler to clear the context, invalidate the session, and remove cookies per policy.

## 9. Session Changes Are Not a Business Transaction

Spring Session saving one or more attributes does not guarantee that the entire business operation is atomic. For instance, a request may remove `checkoutDraft` after creating an order. If saving the order succeeds while the Redis save fails—or vice versa—order state and session state can fall out of sync.

Do not use the session as the primary data source for transactions. Persist orders in the business database using a transaction; the session should hold only a reference ID or temporary UI state. When completing a transaction, design clear ordering and retry handling:

1. Validate the request and inspect the draft.
2. Create the order in a business-store transaction, using an idempotency key if the request may retry.
3. Once a durable result exists, remove the draft attribute from the session.
4. If saving the session fails, the next request should check order status in the primary store and avoid creating duplicate orders.

For sensitive actions, never infer success solely because a session attribute was removed. The session is auxiliary state; authoritative business state must come from the primary data store.

## 10. Concurrent Requests Modifying or Removing an Attribute

A user may open multiple tabs or send parallel requests. Two requests can load the same version of a session, after which one deletes an attribute while the other updates it. The final result depends on write ordering and repository semantics.

Example:

1. Request A reads `app.checkout.draft`.
2. Request B reads the same attribute.
3. A calls `removeAttribute` and saves the session.
4. B modifies the stale draft and calls `setAttribute` afterward.
5. The value written by B can reappear if B's save arrives later.

This is a race condition; `FlushMode.IMMEDIATE` does not solve it on its own. Earlier writes do not equate to exclusive locking or compare-and-set across the whole read–modify–write sequence.

For non-critical data, last-write-wins may be acceptable if clearly defined. For carts, quotas, permissions, or payment status, use a business store with transactions, optimistic locking/version columns, or atomic commands. If distributed locking per session is required, design leases/timeouts and handle client crashes; never hold locks indefinitely.

## 11. Testing Session Removal and Synchronization

Tests must verify not only the endpoint response, but also the state after reading back through the repository or another instance.

| Case | How to test | Expected result |
|---|---|---|
| Remove an attribute via HttpSession | Create session, call `removeAttribute`, send next request | Attribute is gone; other attributes remain |
| `setAttribute(name, null)` | Assign null and read back | Attribute is removed per Servlet API |
| Invalidate session | Call `invalidate()` and resend old cookie | Session is no longer valid |
| Direct repository | `findById`, remove attribute, `save`, then find again | Change is persisted to repository |
| Omit direct save | Modify session object without calling `save` | Do not assume changes are saved |
| `ON_SET_ATTRIBUTE` | Mutate collection in place without calling set/remove | Confirm change may not be saved; then test re-setting value |
| `ON_GET_ATTRIBUTE` | Read attribute then mutate mutable object | Verify attribute is saved per mode and real repository |
| `ALWAYS` | Modify attribute and commit session | All attributes saved per policy |
| `ON_SAVE` and `IMMEDIATE` | Trace when repository receives save calls | Verify write timing matches configuration |
| Two concurrent requests | One removes, the other updates the same attribute | Conflict behavior is defined and controlled at the proper layer |
| Multiple instances | Remove attribute via A then read session via B | B sees committed state |

`MockHttpSession` is helpful for controller unit tests, but does not verify Redis/JDBC persistence. Use integration tests with a real repository or Testcontainers to test read-after-write, serialization, TTL, and cross-instance visibility. For concurrency tests, issue two independent requests sharing one session ID and verify the conflict policy.

## 12. Common Pitfalls and Fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Removed attribute reappears | Deleted in-memory object without `removeAttribute`, or another request wrote an old value | Use session API and check race conditions |
| Collection changes not saved | `ON_SET_ATTRIBUTE` does not detect in-place mutation | Copy and call `setAttribute` again |
| Direct repository modified yet Redis unchanged | Forgot to call `repository.save(session)` | Call save and subscribe/handle result if using a reactive repository |
| Entire session deleted when only one value should be removed | Used `invalidate()` instead of `removeAttribute` | Pick the right operation scope |
| Redis writes spike | Unnecessary use of `ALWAYS` or `IMMEDIATE` | Measure load and choose appropriate SaveMode/FlushMode |
| Principal attribute no longer indexed properly | Removed or changed principal attribute without syncing index rules | Use a consistent resolver and test index update/delete |
| Logged out yet context remains valid | Removed only a custom attribute or client cookie | Use the logout flow and invalidate the session server-side |
| Two requests overwrite each other | No concurrency control on session attributes | Use versioning/transactions in the business store |
| Request reports success despite save failure | Repository error swallowed or save not wired into flow | Propagate errors and return an appropriate response; do not fire-and-forget |

## 13. Workflow for Choosing Write Policies

When designing session removal/update operations, follow this order:

1. Identify which data is merely temporary state and which belongs in the primary business store.
2. Use `removeAttribute` to delete one attribute, `invalidate` to terminate the entire session.
3. If using `HttpSession`, let `SessionRepositoryFilter` manage commit; if calling the repository directly, call `save` after editing.
4. Choose `SaveMode.ON_SET_ATTRIBUTE` when code uses explicit set/remove; consider `ON_GET_ATTRIBUTE` or `ALWAYS` when mutable object patterns require it and cost has been evaluated.
5. Choose `FlushMode.ON_SAVE` to batch changes at standard save boundaries; use `IMMEDIATE` only when early writes are needed and I/O impact has been measured.
6. Replace mutable objects and call `setAttribute` so changes are explicitly detected.
7. Define how concurrent requests modifying the same attribute are handled; use transactions/versioning for critical business data.
8. Test read-after-write, attribute removal, invalidation, repository failures, and sharing across multiple instances.

Attribute removal is only truly complete when the change is written under the repository's policy. `SaveMode` decides which attributes are saved; `FlushMode` decides when writes occur; `SessionRepositoryFilter` manages commits for the `HttpSession` flow, while code using the repository directly must call `save`. Combining these three parts properly prevents stale data from reappearing and keeps session state consistent across Spring instances.
