# Tracking Session Metadata and Attribute Changes

Spring Session stores `HttpSession` state in a shared repository such as Redis or JDBC. During a request, the framework needs to track two groups of data: **session metadata** and **attributes placed in the session by the application**. Metadata describes the session's lifecycle and expiration; attributes hold temporary business state such as a cart ID, UI preference, or workflow data.

Tracking changes accurately helps the repository write only what is needed, reduces overwrites of attributes updated by concurrent requests, and controls when data is pushed to the backing store. Spring Session provides `SaveMode` to decide which attributes are saved and `FlushMode` to decide when changes are written to the repository. These two policies serve different purposes and do not replace designing safe business updates.

## 1. Distinguishing Metadata from Session Attributes

Metadata is management information used by Spring Session and the repository. Common fields include:

| Metadata | Meaning | How it is managed |
|---|---|---|
| Session ID | Unique identifier used to look up the session | Created and managed by Spring Session; the application does not assign IDs manually |
| Creation time | Timestamp when the session was created | Managed by the framework across the session lifecycle |
| Last accessed time | Timestamp of the most recent session access | Updated by the filter/repository per request using the session |
| Max inactive interval | Maximum idle duration before the session expires | Can have a configured default or be changed per session via API |
| Expiration/TTL | Point in time or remaining duration before the session expires in the store | The repository maps the session timeout to Redis/JDBC expiration mechanisms |

Session attributes are data stored by the application through APIs such as `setAttribute`, `getAttribute`, `removeAttribute`, and `getAttributeNames`. For example:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cartId", "cart-123");
session.setAttribute("locale", "vi-VN");

String cartId = (String) session.getAttribute("cartId");
```

`cartId` and `locale` are business attributes; they are not metadata. The application should not store copies of the session ID, last accessed time, or TTL in custom attributes to manage the lifecycle manually, because those values can drift from the repository's true state.

## 2. Metadata Is Updated During the Request Lifecycle

When a request arrives with a valid session ID, `SessionRepositoryFilter` restores the session from the repository and exposes a Servlet-API-compatible `HttpSession`. Spring Session manages access timestamps and persists metadata changes according to the request lifecycle.

The application can read metadata via the Servlet API:

```java
@GetMapping("/session/metadata")
public Map<String, Object> metadata(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    return Map.of(
            "createdAt", Instant.ofEpochMilli(session.getCreationTime()),
            "lastAccessedAt", Instant.ofEpochMilli(session.getLastAccessedTime()),
            "maxInactiveSeconds", session.getMaxInactiveInterval()
    );
}
```

`getCreationTime()` and `getLastAccessedTime()` return timestamps in milliseconds since the epoch; the example converts them to `Instant` for clarity. `getMaxInactiveInterval()` returns the maximum inactive interval in seconds. These values are helpful for diagnostics or session management UIs, but should not replace authentication and authorization checks.

The application can change the inactive interval for a specific session:

```java
HttpSession session = request.getSession(true);
session.setMaxInactiveInterval(900); // 15 minutes
```

This is a session metadata change. The repository must persist the new timeout value and apply the corresponding expiration. There is no need to create a separate `timeoutSeconds` attribute to replace `setMaxInactiveInterval`.

Do not manually update `lastAccessedTime` in a controller. Access timestamps belong to the session management mechanism; manual updates can prevent the timeout from reflecting actual activity. If you need to record a separate business activity timestamp, store a dedicated timestamp with its own name and purpose, such as `lastCheckoutActionAt`, and do not confuse it with session access metadata.

## 3. How Are Session Attributes Tracked?

Spring Session needs to know which attributes were added, changed, or removed so it can write them to the data store. `SaveMode` controls the scope of attributes saved during a session save.

The three common modes:

| SaveMode | Attributes saved | Primary behavior |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Attributes set via `setAttribute` during the request | Writes only attributes that were set; fits when the application explicitly replaces values after modification |
| `ON_GET_ATTRIBUTE` | Attributes read or set during the request | Helpful when the application reads a mutable object and mutates it without calling `setAttribute` again |
| `ALWAYS` | All attributes of the session | Simple behavior, but can write more data and increase the risk of overwriting changes from another request |

For example, an application stores a shopping cart object:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
session.setAttribute("cart", cart);
```

With `ON_SET_ATTRIBUTE`, the final `setAttribute` call marks the `cart` attribute as needing to be saved. This is the clearest and easiest-to-read pattern for updating mutable attributes: fetch the value, modify it, and put it back into the session.

If you only mutate the object without calling `setAttribute`:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(productId);
// Without calling session.setAttribute("cart", cart)
```

`ON_SET_ATTRIBUTE` may fail to save the internal change on the object because the attribute was not marked as set. `ON_GET_ATTRIBUTE` can save attributes that were read during the request, while `ALWAYS` saves all attributes. However, relying on saving every attribute can allow a stale object to overwrite newer values updated by another request. Prefer explicit updates and understand your repository's save mode.

## 4. Configuring SaveMode with Redis

With Java configuration, `saveMode` can be set on `@EnableRedisHttpSession`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(saveMode = SaveMode.ON_SET_ATTRIBUTE)
public class RedisSessionConfiguration {
}
```

In this example, only attributes set during the request are considered for saving. If the application has many mutable objects that are read and modified directly, update the code to call `setAttribute` after modification or consider `ON_GET_ATTRIBUTE` after evaluating the impact.

You can use `SaveMode.ALWAYS` when every attribute needs to be saved on each session save, but measure write volume and consider concurrent requests. This mode does not create distributed locks, merge objects, or guarantee atomic updates.

API names and configuration styles may vary across Spring Session/Boot versions. Use compatible dependency management and check the Javadoc or documentation for the version you run. When configuring via Spring Boot properties, check the configuration metadata for that exact version instead of guessing property names.

## 5. FlushMode Decides When Writes Occur

`SaveMode` decides **which attributes** are written; `FlushMode` decides **when** changes are written to the session store.

Spring Session provides two common options:

| FlushMode | Write timing | Impact |
|---|---|---|
| `ON_SAVE` | When the repository is asked to save the session, typically at the filter-managed save point as the request finishes | Batches changes within the request and reduces intermediate writes; this is typically the default |
| `IMMEDIATE` | Writes to the store as early as possible when the session is created or modified | Can make changes appear earlier in the repository, at the cost of increased writes and latency |

Configuration example:

```java
import org.springframework.session.FlushMode;

@Configuration
@EnableRedisHttpSession(
        flushMode = FlushMode.ON_SAVE,
        saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class RedisSessionConfiguration {
}
```

With `ON_SAVE`, business code can update multiple attributes in a request and let the filter save the session under its standard lifecycle. With `IMMEDIATE`, changes are written earlier; this does not mean all business operations and session updates share a single transaction.

Do not choose `IMMEDIATE` just to work around a race condition. Early writes do not prevent two concurrent requests from overwriting each other. It can also leave part of the session state saved while the request subsequently fails. Choose flush mode based on data visibility requirements, Redis round-trip count, and failure behavior.

## 6. Combining SaveMode and FlushMode

The two policies operate along two independent axes:

```mermaid
flowchart TD
    A[Modify HttpSession] --> B{SaveMode: which attributes to save?}
    B --> C[ON_SET_ATTRIBUTE]
    B --> D[ON_GET_ATTRIBUTE]
    B --> E[ALWAYS]
    C --> F{FlushMode: when to write?}
    D --> F
    E --> F
    F --> G[ON_SAVE: at repository save]
    F --> H[IMMEDIATE: write early on change]
    G --> I[(Redis session store)]
    H --> I
```

Example combinations:

| SaveMode | FlushMode | Expected behavior |
|---|---|---|
| `ON_SET_ATTRIBUTE` | `ON_SAVE` | Saves set attributes at the request's save point |
| `ON_SET_ATTRIBUTE` | `IMMEDIATE` | Writes set attributes earlier as changes are made |
| `ON_GET_ATTRIBUTE` | `ON_SAVE` | Saves read/set attributes at the save point |
| `ALWAYS` | `ON_SAVE` | Saves all attributes at the save point |

One policy cannot substitute for the other. For instance, `IMMEDIATE` does not make `ON_SET_ATTRIBUTE` automatically detect internal mutations inside a mutable object if the application never calls `setAttribute` and the mode does not mark the attribute via reads.

## 7. Metadata and SaveMode Are Not the Same Thing

`SaveMode` focuses on application session attributes. Metadata such as ID, creation time, last accessed time, and max inactive interval is managed by the `Session` object and the repository. Do not infer that `ON_SET_ATTRIBUTE` causes all metadata changes to be ignored, or that `ALWAYS` is the only way to persist timeouts.

Example:

```java
session.setMaxInactiveInterval(600);
session.setAttribute("workflowStep", "payment");
```

There are two kinds of changes here:

- `setMaxInactiveInterval(600)` updates the session's timeout metadata.
- `setAttribute("workflowStep", "payment")` updates a business attribute.

The repository must maintain metadata for a valid session lifecycle and process attributes according to the save mode. If Redis TTL does not change as expected, check the effective timeout, flush mode, repository save timing, and implementation/version rather than randomly changing `SaveMode`.

Do not store `lastAccessedTime` as a session attribute and expect that value to govern TTL. Real metadata is what Spring Session uses to determine session validity; application-set attributes are merely extra data.

## 8. Updating Mutable Objects and Stale Data Risks

Session attributes are often Java objects. When an object is retrieved with `getAttribute`, the application can modify it in place. However, the repository does not necessarily track every field assignment inside the object. Whether it persists depends on `SaveMode`, how the session wrapper tracks reads/changes, and flush timing.

An explicit update pattern:

```java
Cart current = (Cart) session.getAttribute("cart");
Cart updated = current.copy();
updated.add(productId);
session.setAttribute("cart", updated);
```

This example uses a copy to produce a new value and sets it back into the session. That makes it clear when the attribute is marked as changed, especially under `ON_SET_ATTRIBUTE`. If the class has no `copy()`, use an appropriate constructor or builder.

Another approach is using immutable objects so every update creates a new value. Avoid storing managed ORM entities, objects with circular references, or large graphs in the session. Session data should be small, stable, and easy to serialize across instances.

With `ON_GET_ATTRIBUTE`, a read attribute can be rewritten after the application mutates a mutable object. However, if another request also reads the old session and writes a different object, a later save can overwrite the earlier save's state. Save mode does not perform field-level merging inside an object.

## 9. Concurrent Requests and Lost Updates

Two requests can read the same session before either saves its changes:

1. Request A reads `cart` with quantity 1.
2. Request B also reads `cart` with quantity 1.
3. A adds product X and saves `cart` with quantity 2.
4. B adds product Y on its stale object and saves `cart` with quantity 2.
5. One update can be overwritten; the final result does not reflect both operations.

`SaveMode.ON_SET_ATTRIBUTE` avoids rewriting attributes not modified by the request, which can reduce unnecessary overwrites across independent attributes. Yet if both requests update `cart`, it does not resolve the conflict. `ON_GET_ATTRIBUTE` or `ALWAYS` can widen the write scope, raising the chance that a request persists stale data.

For data requiring consistency—such as inventory counts, balances, quotas, or order statuses—store it in a business store with transactions and atomic update rules. Sessions should hold only reference IDs or UI state. If you must update a session attribute concurrently, consider explicit optimistic locking/versioning, atomic Redis operations, or appropriate coordination. Never assume Spring Session locks the session cluster-wide.

## 10. Saving Changes at Request End and Error Handling

With `FlushMode.ON_SAVE`, Spring Session typically saves changes at the filter-managed save point. If the repository errors while writing, the request may fail as the response finishes or when the filter executes the save. The application must observe exceptions and avoid falsely reporting success for an operation whose required session state failed to persist.

With `FlushMode.IMMEDIATE`, write errors can surface closer to the session update call. However, earlier writes may already have succeeded when a later operation fails. This is why sessions should not be used as a business transaction log.

Distinguish three outcomes:

- Business work in the primary database committed.
- Session attributes were written by the repository.
- The response was successfully sent to the client.

These three steps are not automatically in a single transaction. If creating an order succeeds but saving the session to Redis fails, do not recreate the order when the client retries. Use an idempotency key or an order-status query endpoint to avoid duplicate transactions. If the session only holds a temporary notice, it can be reconstructed from business data on the next request.

## 11. Inspecting Metadata and Attribute Changes

When diagnosing issues, inspect through the Spring Session API before reading internal Redis structures:

```java
Session session = sessionRepository.findById(sessionId);
if (session != null) {
    log.info("Session found; inactive interval: {} seconds",
            session.getMaxInactiveInterval().getSeconds());
}
```

This example uses `SessionRepository` in a service layer or test. Do not log session IDs or sensitive attributes. Metadata can be observed through the `Session` API; business attributes should be read only when there is a valid purpose and proper authorization.

If you must inspect Redis directly, understand the namespace, key format, serializer, and data structures of the exact implementation/version. Do not run `KEYS *` in production; use `SCAN` scoped to the namespace and avoid manually editing or deleting internal keys. Redis may store session keys, expiration keys, indexes, or auxiliary keys for events; seeing one key does not mean the entire session is still valid.

## 12. Testing SaveMode and FlushMode

Testing needs to verify both which attributes are saved and when they appear in the repository:

| Scenario | How to execute | What to verify |
|---|---|---|
| Basic metadata | Create session and read creation time, last accessed time, timeout | Metadata reflects session lifecycle |
| Timeout change | Call `setMaxInactiveInterval` and save | Repository applies the new timeout |
| `ON_SET_ATTRIBUTE` | Set attribute via `setAttribute` | Attribute is persisted after save |
| Mutable object with `ON_SET_ATTRIBUTE` | Read object, mutate in place without re-setting | Change is not assumed to save automatically |
| Mutable object with `ON_GET_ATTRIBUTE` | Read object and mutate during the request | Attribute is considered for saving per save mode |
| `ALWAYS` | Modify only one attribute in a multi-attribute session | Session attributes are written per the ALWAYS policy |
| `ON_SAVE` | Update attribute before request ends | Repository writes at save point, not assumed immediately |
| `IMMEDIATE` | Update attribute and observe repository before request ends | Change is pushed early per implementation |
| Two requests updating the same attribute | Concurrently read and write a session object | Lost updates are identified and controlled |
| Repository failure | Make Redis/JDBC unavailable at save time | Write error is detected and no false success is reported |

For integration tests, use an appropriate test Redis or test database. Create sessions via the repository or HTTP requests passing through `SessionRepositoryFilter`, then read them back via the repository to verify. Tests using only in-memory `MockHttpSession` do not prove Spring Session Redis `SaveMode`/`FlushMode` behavior.

Example checking an attribute after saving:

```java
Session session = sessionRepository.createSession();
session.setAttribute("theme", "dark");
sessionRepository.save(session);

Session reloaded = sessionRepository.findById(session.getId());
assertThat(reloaded.getAttribute("theme")).isEqualTo("dark");
```

This checks the basic repository contract. To test actual save/flush policies, run through the filter and corresponding configuration because marking attribute access/sets happens inside Spring Session's session wrapper.

## 13. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Object in session mutated, but next request sees old data | `ON_SET_ATTRIBUTE` without calling `setAttribute` again | Re-set the attribute after modification or consider `ON_GET_ATTRIBUTE` |
| Many unrelated attributes rewritten | `SaveMode.ALWAYS` | Evaluate `ON_SET_ATTRIBUTE` to narrow write scope |
| Later request overwrites earlier request's data | Two requests read the same stale snapshot and write the same attribute | Use atomic business updates/versioning; do not rely on save mode to merge |
| Changes not visible in Redis right away | `FlushMode.ON_SAVE` writes only at save point | Check after request completion or use IMMEDIATE if clearly required |
| High Redis write count and latency | `FlushMode.IMMEDIATE` or `SaveMode.ALWAYS` increases I/O | Measure workload and choose appropriate policies |
| TTL does not reflect new timeout | Metadata not saved, timeout config overridden, or inspecting wrong key | Check `maxInactiveInterval`, repository save, and the right key |
| One instance reads the object while another fails to deserialize | Incompatible classes/serializers across nodes | Keep data structures stable and deploy compatibly |
| Business operation succeeds but session fails to save | Redis/JDBC fails at flush point | Handle the two states separately and use idempotency for business logic |

## 14. Design and Operations Principles

- Let Spring Session manage metadata; the application should only read or change timeout through the proper API.
- Separate lifecycle metadata from business attributes stored by the application.
- Use `SaveMode.ON_SET_ATTRIBUTE` when code explicitly re-sets attributes after updating them.
- Choose `ON_GET_ATTRIBUTE` only if you need to save read-and-mutated objects in place and have evaluated overwrite impact.
- Use `ALWAYS` when you genuinely need to save all attributes; measure costs and test concurrent requests.
- Choose `FlushMode.ON_SAVE` for normal save-point writes; use `IMMEDIATE` when early writes are needed and extra I/O is acceptable.
- Do not treat SaveMode or FlushMode as locking, transactions, or concurrent data merging.
- Keep sessions small; store critical business data in a separate transactional store.
- Test metadata, mutable attributes, TTL, flush timing, concurrency, and repository failures against a real data store.
- Never log session IDs or sensitive attributes, and never manipulate internal keys directly without understanding the implementation.

Spring Session tracks metadata to maintain session lifecycle and tracks attributes to persist application state. `SaveMode` limits which attributes are written; `FlushMode` decides when writes happen. Choosing both policies well reduces I/O and avoids writing stale data unnecessarily, while consistency for concurrent business updates must still be guaranteed at the business storage layer or through dedicated synchronization.
