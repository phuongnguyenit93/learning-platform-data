# Namespace, TTL, Changed Data, and Repository Write Timing

When Spring Session WebFlux stores sessions in Redis, the repository needs to know which application the data belongs to, how long the session remains valid, which attributes changed, and when those changes are written to Redis. These four concerns are related yet controlled by separate settings: namespaces partition keys, timeouts/TTLs control lifetimes, `SaveMode` determines the set of attributes to save, and `FlushMode` decides when the repository flushes data.

Understanding these policies clearly is especially important when multiple Spring instances share one Redis deployment. Instances of the same application must agree on namespace, serializer, and session policies; independent applications need separate namespaces. A mutable attribute modified in place may go unnoticed if the save mode only tracks set/remove operations. Furthermore, modifying `WebSession` inside a controller does not mean Redis is written immediately on that line of code: WebFlux manages persistence through the response lifecycle and reactive repository.

Within the scope of `SPRING_SESSION`, this lesson focuses on reactive Redis and `WebSession`, helping you configure namespaces and TTLs clearly, control data mutations, and understand repository write boundaries when an application runs across multiple instances.

## 1. Role of the Namespace

A namespace is a prefix used to distinguish groups of Spring Session keys in Redis. It separates session data belonging to independent applications, environments, or tenants on the same Redis deployment.

For example, two applications sharing one Redis instance:

| Application | Example Namespace | Purpose |
|---|---|---|
| Customer portal | `customer-portal:session` | Holds customer portal sessions |
| Admin console | `admin-console:session` | Holds admin console sessions |
| Staging environment | `staging:orders:session` | Avoids mixing staging sessions with production |

If two independent applications share the same namespace, they can collide on keys or interpret each other's data with mismatched serializers or structures. Different namespaces isolate keyspaces by storage convention, though they are not a Redis authorization mechanism. Redis users can still access keys if ACLs allow it; secure Redis with appropriate accounts, key patterns, network controls, and TLS.

### 1.1. Configuring Namespace for WebFlux

With reactive Spring Session Redis, you can configure the namespace via `@EnableRedisWebSession`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(
        redisNamespace = "customer-portal:session",
        maxInactiveIntervalInSeconds = 1800,
        flushMode = FlushMode.ON_SAVE,
        saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class ReactiveSessionConfiguration {
}
```

This example sets a dedicated namespace, a 30-minute idle timeout, flushing when the repository saves, and saving only attributes that were set or removed. The configuration requires a `ReactiveRedisConnectionFactory` and a compatible Spring Session Data Redis dependency.

Verify annotation attribute names and defaults against your project's Spring Session version. Spring Boot may also provide configuration properties for namespace, timeout, and modes; do not mix annotations and properties with conflicting values without confirming which configuration source takes precedence.

### 1.2. Instances of the Same Application Must Share the Same Namespace

If instance A writes sessions into `customer-portal:session` while instance B reads `customer-portal:v2:session`, B will not find sessions created by A. Two instances can point to the exact same Redis host, port, database, and credentials yet fail to share sessions because their key prefixes differ.

Therefore, all instances belonging to the same application and session domain must align on:

- Redis deployment, database/index, and namespace.
- Serializer and session attribute format.
- Session timeout and TTL renewal behavior.
- Cookie/session ID rules and principal index if enabled.
- Compatible Spring Session versions during rolling deployments.

### 1.3. Changing a Namespace Is a Data Migration

Changing a namespace does not automatically move keys from the old prefix to the new one. After the change, the new application looks in the new keyspace; old sessions may remain in Redis under the previous prefix until TTL/cleanup removes them.

Before changing a namespace, choose a strategy:

1. Accept forcing users to log in again and let old sessions expire.
2. Run a controlled migration from the old namespace to the new namespace, preserving TTLs and required metadata.
3. Deploy a compatibility layer reading the old namespace during transition, if supported by the implementation and permitted by security requirements.

Do not run two versions writing to the same session domain under two different namespaces while expecting them to synchronize automatically. When migrating, avoid ad-hoc scripts copying internal keys; key structures and metadata belong to the Spring Session implementation.

## 2. Logical Timeout and Redis TTL

Spring Session enforces an inactivity timeout (idle timeout). With `maxInactiveIntervalInSeconds = 1800`, a session is considered expired after 30 minutes of inactivity according to repository rules.

TTL is the remaining duration Redis keeps a key before expiration evicts it. The two concepts are related, not identical:

- **Idle timeout** is a session policy: the application rejects a session that has exceeded its inactive period.
- **Redis TTL** is a storage mechanism: the key can be removed by Redis once its key expiration is reached.
- **Absolute timeout** is a cap on total lifetime from a fixed point such as authentication; it must be designed separately if business rules require it.

Do not use Redis TTL as an absolute timeout. If every valid activity renews the session, a session can live longer than the expected total duration if only an idle timeout exists.

### 2.1. Configuring the Default Idle Timeout

You can set the default duration via the annotation:

```java
@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
```

The value is in seconds. Choose the duration based on data sensitivity and user experience. Administrative sessions may require short idle timeouts; long data-entry workflows may need longer timeouts, though saving drafts in a business store is preferable to avoid data loss.

### 2.2. Per-Session Timeout for a Single WebSession

`WebSession` allows setting an inactivity timeout for a specific session via `setMaxIdleTime(Duration)`:

```java
@PostMapping("/workflow/start")
public Mono<String> startWorkflow(WebSession session) {
    session.setMaxIdleTime(Duration.ofMinutes(10));
    session.getAttributes().put("app.workflow.type", "approval");
    return Mono.just("started");
}
```

This example sets a 10-minute idle timeout for a workflow. When the timeout changes, the repository must save session state and update expiration per the implementation's policy. Verify the outcome with a Redis integration test; do not merely assert `getMaxIdleTime()` on the in-memory object.

### 2.3. TTL Renewal on Session Activity

In a session repository, last access time and timeout are used to compute the expiration time. When a session is accessed and saved during the request lifecycle, the repository can update the TTL accordingly. The exact mechanism and timing depend on the implementation and flush policy.

Key notes:

- Do not assume every attribute read immediately issues a TTL write command.
- Do not assume every auxiliary key has the exact same TTL as the session hash.
- Redis expiration may purge keys asynchronously; an expired session must not be treated as valid just because auxiliary metadata still exists.
- With `FlushMode.ON_SAVE`, session updates and expiration updates may be batched until the repository save step.
- With `FlushMode.IMMEDIATE`, the repository may push changes to Redis earlier according to implementation support.

When verifying, run `TTL` or `PTTL` on keys in a test environment under the right namespace. Do not rely on fixed internal key names across versions; determine keys via your current configuration and implementation documentation.

## 3. Session TTL Is Not Business Data Retention

Sessions should hold short-lived state such as a cart ID, locale, or draft ID. If a draft must survive for 7 days while the session has a 30-minute idle timeout, draft data should not live solely in the session.

Proper design:

1. Store the draft in a database or business store with its own retention policy.
2. Store `draftId` in the session to link the user to the active draft.
3. When the session expires, the draft still survives per the business retention policy.
4. When the user logs back in, verify draft ownership before restoring it.

Do not extend session TTL to many days just to hold a business object. Doing so widens the window during which a stolen session ID can be abused and increases session store memory usage.

## 4. SaveMode: Which Attributes Are Saved?

`SaveMode` determines which set of session attributes is included in a save operation. With Spring Session Redis, common modes are:

| SaveMode | Attribute Scope | Consequence |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Attributes that were set or removed | Efficient when code explicitly replaces or removes attributes |
| `ON_GET_ATTRIBUTE` | Attributes that were read or modified | Supports cases where code fetches a mutable object and mutates its internals |
| `ALWAYS` | All session attributes | Easy to guarantee all attributes are saved, but may write more data |

`ON_SET_ATTRIBUTE` usually fits well when the application uses `put`, `setAttribute`, or `remove` to express changes. However, if code fetches a mutable object from the session and mutates it in place, internal mutations may not be detected as an attribute-set operation.

### 4.1. Configuring SaveMode

```java
@Configuration
@EnableRedisWebSession(saveMode = SaveMode.ON_SET_ATTRIBUTE)
public class ReactiveSessionConfiguration {
}
```

With this mode, code should replace the attribute value with a new version rather than mutating an object held by reference.

Example that easily misses updates:

```java
@SuppressWarnings("unchecked")
List<String> items =
        (List<String>) session.getAttributes().get("app.cart.items");

if (items != null) {
    items.add("sku-42");
}
```

This code mutates the list in place. If the repository only tracks set/remove operations, the change inside the list may not be marked for saving.

Clearer approach:

```java
@SuppressWarnings("unchecked")
List<String> current =
        (List<String>) session.getAttributes().get("app.cart.items");

List<String> updated = current == null
        ? new ArrayList<>()
        : new ArrayList<>(current);
updated.add("sku-42");

session.getAttributes().put("app.cart.items", updated);
```

Re-assigning the attribute makes the change visible to `ON_SET_ATTRIBUTE`. Using immutable DTOs or copy-on-write also reduces the risk of two requests mutating the same mutable object concurrently.

### 4.2. When to Consider ON_GET_ATTRIBUTE or ALWAYS?

`ON_GET_ATTRIBUTE` is useful when code must read a mutable object and modify its contents without replacing the object. Reading the attribute adds it to the set of saved attributes according to the mode's semantics. In return, a request that reads many attributes can increase serialization work and bytes written to Redis.

`ALWAYS` includes every attribute in the save operation. It simplifies detecting nested changes, but increases serialization and I/O overhead, especially when sessions hold large objects. It is not a concurrency lock, nor does it prevent an older request from overwriting a newer snapshot.

Choose the mode based on how your code mutates data, session size, request frequency, and measured Redis command volume. Do not enable `ALWAYS` merely to mask a mutable-object bug that could be fixed by replacing the attribute.

## 5. FlushMode: When Does the Repository Write Data?

`FlushMode` controls when changes are pushed to Redis. It answers a different question than `SaveMode`:

- `SaveMode`: which attributes are saved?
- `FlushMode`: at what time are they written?

Two common modes:

| FlushMode | Meaning | Trade-off |
|---|---|---|
| `ON_SAVE` | Repository writes when `save` is invoked during the session lifecycle | Can batch multiple changes in a request before flushing |
| `IMMEDIATE` | Repository pushes changes to the store as early as the implementation permits | May increase writes and I/O; does not mean every Map call is a synchronous Redis transaction |

### 5.1. ON_SAVE and Response Commit

In WebFlux, `WebSessionManager` coordinates loading and saving sessions along the request lifecycle. Controllers normally just modify attributes; the framework invokes the save operation during response commit. With `ON_SAVE`, changes are grouped at that save boundary.

Example:

```java
@PostMapping("/preferences")
public Mono<ResponseEntity<Void>> updatePreferences(
        @RequestBody PreferencesRequest request,
        WebSession session) {

    session.getAttributes().put("app.preferences.theme", request.theme());
    session.getAttributes().put("app.preferences.locale", request.locale());

    return Mono.just(ResponseEntity.noContent().build());
}
```

The controller does not call `subscribe()` to save. WebFlux manages committing the session during the response lifecycle. Both attribute updates can be written in the same save pass depending on the implementation.

This also means Redis errors can surface during the commit phase, after controller code has already modified the `WebSession` object. Integration tests must check both the response and Redis state, not merely verify that the controller called `put`.

### 5.2. IMMEDIATE Does Not Mean Synchronous

In a reactive repository, I/O is still represented by publishers. `IMMEDIATE` describes the repository's flush policy; it does not turn Redis calls into blocking operations and does not permit calling `block()` on the event loop.

Do not assume each `session.getAttributes().put(...)` returns a `Mono` for the caller to await Redis. The Map API has synchronous method signatures; actual writes are still managed by the session implementation and repository lifecycle. Check your version's documentation to confirm specific flush points.

## 6. Combining SaveMode and FlushMode

These two settings work together to determine write volume and timing:

| SaveMode | FlushMode | General Behavior |
|---|---|---|
| `ON_SET_ATTRIBUTE` | `ON_SAVE` | Saves set/removed attributes when the request/session is saved |
| `ON_SET_ATTRIBUTE` | `IMMEDIATE` | Keeps set/remove change scope and flushes early per implementation |
| `ON_GET_ATTRIBUTE` | `ON_SAVE` | Includes read/written attributes in the save at the commit boundary |
| `ON_GET_ATTRIBUTE` | `IMMEDIATE` | Flushes tracked changes/attributes early |
| `ALWAYS` | `ON_SAVE` | Saves all attributes at save time |
| `ALWAYS` | `IMMEDIATE` | May generate the highest serialization/write work; measure load carefully |

Neither mode provides cross-request business transactions. `IMMEDIATE` does not solve lost updates; `ALWAYS` does not make mutable collections thread-safe. When multiple requests update the same session, the repository still applies its update semantics and the application must accept or control conflicts.

## 7. Write Timing of WebSession

In WebFlux, a `WebSession` can be created lazily and is saved only once started or when changes require persistence. `WebSessionManager` handles retrieving the session from the request, passing it to handlers, and invoking save during response commit.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant W as WebFlux WebSessionManager
    participant R as Reactive Redis Session Repository
    participant D as Redis
    C->>W: Request with session cookie
    W->>R: findById(sessionId)
    R->>D: Read session data
    D-->>R: Session data
    R-->>W: WebSession
    W-->>C: Forward request to handler
    Note over W: Handler modifies attributes
    W->>R: save(session) on response commit
    R->>D: Write delta/session and TTL
    D-->>R: Command complete
    R-->>W: Mono<Void> complete
    W-->>C: Commit response/cookie
```

The diagram illustrates the general flow. Details of Redis commands, TTL update timing, new session handling, and response cookies depend on the repository and version. What matters is that the save operation is part of the reactive lifecycle; the framework chains the save publisher into the commit process.

### 7.1. Explicit Saving with WebSession.save()

`WebSession` provides `save()` returning `Mono<Void>`. Use it when a flow needs to wait for the save operation to complete before proceeding:

```java
@PostMapping("/workflow/confirm")
public Mono<ResponseEntity<Void>> confirm(WebSession session) {
    session.getAttributes().put("app.workflow.confirmed", true);

    return session.save()
            .thenReturn(ResponseEntity.noContent().build());
}
```

The publisher is chained with `thenReturn`, so save errors propagate to the caller and a success response is not built as if the operation succeeded. WebFlux still manages response commit along the request lifecycle; use explicit `save()` only when that boundary is genuinely needed, avoiding unnecessary duplicate calls.

Do not write:

```java
session.save().subscribe();
return Mono.just(ResponseEntity.noContent().build());
```

This creates a detached subscription: the response can complete before saving finishes, save errors are detached from the request, and ordering guarantees are lost.

### 7.2. Working Directly with ReactiveSessionRepository

If a background service manipulates the repository directly by session ID, the service must chain `save` into the publisher:

```java
public Mono<String> updateSession(
        String sessionId,
        String workflowId) {
    return repository.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException(sessionId)))
            .flatMap(session -> {
                session.setAttribute("app.workflow.id", workflowId);
                return repository.save(session)
                        .thenReturn(session.getId());
            });
}
```

Unlike modifying `WebSession` in a controller, a direct repository flow has no request `WebSessionManager` to invoke save on the service's behalf. Omitting `repository.save(session)` means changes in the object are not guaranteed to be written to Redis.

## 8. Mutable Data and Attribute Replacement Strategies

Session attributes are typically `Map<String, Object>`. Values inside can be mutable objects such as `ArrayList`, `HashMap`, or DTOs with setters. Mutating nested objects does not necessarily notify the map that an attribute was updated.

Example to avoid if tracking only set/remove:

```java
CartState cart = session.getAttribute("app.cart");
cart.addItem("sku-42");
```

Preferred solution: create a new copy and put it back:

```java
CartState current = session.getAttribute("app.cart");
CartState updated = current.withAddedItem("sku-42");
session.getAttributes().put("app.cart", updated);
```

This pattern is easy to test, reduces unintended mutation, and works cleanly with `ON_SET_ATTRIBUTE`. If using mutable Java beans, copy data into a new object and call `put` again.

`ON_GET_ATTRIBUTE` can track attributes that were read, giving post-read mutations a chance to be saved. However, it is not a concurrency solution: two requests can fetch separate copies, mutate them, and overwrite one another. Critical data requires versioning or transactions in a business store.

## 9. Removing Attributes and Deleting Sessions

To remove an attribute, use `session.getAttributes().remove("attributeName")`. This change is tracked as a remove operation under the active `SaveMode`. Never delete internal Redis fields or keys directly.

```java
@PostMapping("/draft/clear")
public Mono<Void> clearDraft(WebSession session) {
    session.getAttributes().remove("app.draft.data");
    return Mono.empty();
}
```

Within a WebFlux request, session commit is still managed by `WebSessionManager`. If an endpoint needs confirmation that the removal was persisted before returning a response, chain `session.save()` rather than subscribing separately.

Removing an attribute differs from `session.invalidate()`. Invalidation terminates the entire session, whereas remove deletes only one entry. On logout, use the appropriate Spring Security/WebFlux security mechanism to clear context, invalidate the session, and handle cookies; do not merely remove one custom attribute.

## 10. TTL, Namespace, and Configuration Changes in Rolling Deployments

In multi-instance deployments, namespace or timeout changes must be planned carefully.

### 10.1. All Instances Must Share the Namespace

During a rolling update, old and new nodes still need to read the same keyspace if they serve the same session domain. Do not deploy a subset of instances with a new namespace without a migration strategy.

### 10.2. Changing TTL

Lowering the idle timeout can cause active sessions to expire sooner than expected. Raising the timeout can extend session retention and increase Redis memory usage. Changing annotations or configuration does not necessarily update every existing key immediately; the repository may update TTL only when a session is next accessed and saved.

Before making changes:

- Identify the current timeout and any per-session custom max idle times.
- Verify actual TTLs of both new and existing sessions in tests.
- Decide how to handle sessions created prior to deployment.
- Assess impacts on Redis memory, expiration events, and login experience.

### 10.3. Changing Namespace

Changing the namespace usually makes old sessions invisible to the new configuration. If forcing re-login is acceptable, let old keys expire by TTL. If sessions must be preserved, design and test a migration or compatibility layer rather than just changing the prefix string in the annotation.

## 11. Testing Namespace and TTL

Integration tests should verify that namespaces actually isolate data and that all instances sharing a namespace can read the session.

| Case | How to Test | Expected Result |
|---|---|---|
| Basic namespace | Create session with namespace A | Session keys reside in keyspace A per implementation |
| Namespace isolation | Create session in A, query via repository B | B does not mistakenly read A's session |
| Multiple instances, same namespace | Create session on instance A, read on B | B reads the exact session and attributes |
| Mismatched namespace | A and B configured with different namespaces | Sessions are not shared; configuration mismatch is caught |
| Idle timeout | Create session with short timeout | Session becomes invalid after inactivity per repository |
| TTL renewal | Access session before expiration | Expiration updates according to implementation policy |
| Per-session timeout | Call `setMaxIdleTime` | Repository stores custom timeout and corresponding TTL |
| Absolute timeout | Continuous requests exceeding total limit | Application ends session via separate absolute timeout logic |
| Redis unavailable on save | Force repository error during commit | Error is observed; no false success returned |

Do not check only `getMaxIdleTime()` in memory. Test subsequent requests, Redis TTL, and session state through the repository. When inspecting TTL, use an isolated test Redis and the exact namespace; avoid scanning the entire production keyspace.

## 12. Testing SaveMode and Mutable Data

Tests should cover:

1. With `ON_SET_ATTRIBUTE`, call `put` for a new attribute and read it back in a second request.
2. Call `remove` and verify the attribute is gone after commit.
3. Mutate a collection in place without calling `put` again; verify behavior matches the configured mode.
4. Switch to `ON_GET_ATTRIBUTE`, read and mutate a mutable object, and verify the result.
5. Use `ALWAYS` and measure bytes/write commands when a session has many attributes.
6. Run two concurrent requests updating one attribute to observe lost updates.
7. Replace an immutable DTO with `put` to verify updates persist cleanly.

Controller tests with `WebTestClient` verify cookies and responses. Repository tests require real Redis or Testcontainers to test serialization, namespaces, TTLs, and save timing. Mocked repositories do not prove TTL or Redis command behavior.

## 13. Testing FlushMode and Commit Timing

`ON_SAVE` and `IMMEDIATE` must be verified through repository behavior, not just bound configuration:

| Test | How to Perform | What to Verify |
|---|---|---|
| ON_SAVE | Modify multiple attributes in one request | Changes are written at the save/commit boundary per repository |
| IMMEDIATE | Perform session-modifying operations and observe datastore | Writes are pushed early per implementation semantics |
| Save error | Make Redis reject or time out save commands | Error publisher propagates into the response lifecycle |
| Response commit | Test full HTTP request with WebTestClient | Do not test only the controller method; verify session persisted after response |
| Explicit save | Call `session.save()` and chain publisher | Flow continues only once save completes |
| Bad fire-and-forget | Create a detached subscription in a demonstration test | Shows response can finish before save and errors are detached |

Do not use arbitrary sleep durations to assume a command was flushed. Use test synchronization, read the session back via the repository, and observe commands/metrics in test Redis.

## 14. Consistency Limits Under Concurrent Requests on One Session

A shared namespace lets instances see the same data; it does not serialize requests. Two requests can read the same snapshot, modify attributes, and save in different orders.

Lost update example:

1. A and B both read `app.cart.quantity = 1`.
2. A increments to `2` and saves.
3. B also increments from the stale snapshot to `2` and saves afterward.
4. The final value is `2`, even though two increments occurred.

Neither `SaveMode.ALWAYS` nor `FlushMode.IMMEDIATE` fixes this problem. They change the attribute scope or flush timing, not business compare-and-set semantics.

For locale or theme, last-write-wins may be acceptable. For cart quantities, quotas, payments, or approval states, use a business database with transactions, optimistic locking/version columns, or atomic commands. Sessions should hold only reference IDs or transient state.

## 15. Common Errors and Remedies

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Instance B cannot find session created by A | Different namespace or database/index | Align namespace and Redis target across all instances |
| Two apps misread or overwrite session data | Sharing a namespace across independent session domains | Separate namespaces and check ACLs/key prefixes |
| Changing namespace logs users out | Old keys live under the previous prefix | Plan a migration or accept controlled expiration |
| Sessions expire too early | Idle timeout or TTL configured too short | Check effective timeout, per-session max idle, and actual TTL |
| Sessions outlive policy | Only idle timeout exists, missing absolute timeout | Add absolute timeout logic at the authentication layer |
| List/map modified yet old data remains | `ON_SET_ATTRIBUTE` does not detect in-place mutation | Copy, create a new object, and `put` again; consider `ON_GET_ATTRIBUTE` |
| Excessive Redis writes | `ALWAYS` or `ON_GET_ATTRIBUTE` with many attributes | Measure payloads and pick an appropriate `SaveMode` |
| Save delayed or errors at end of request | Repository flushes during response commit | Test commit behavior and handle persistence errors |
| Response returns success before save completes | Called detached `subscribe()` | Chain `session.save()` or repository save into the main publisher |
| Two requests overwrite attributes | No concurrency control | Use versioning/transactions in a business store |

## 16. Workflow for Choosing Namespace, TTL, and Write Policy

When configuring reactive Redis for Spring Session, proceed in order:

1. Identify session domains and assign a distinct namespace per independent application.
2. Ensure all instances of the same application share the same namespace, Redis target, and serializer.
3. Choose an idle timeout per security requirements; add an absolute timeout if total login duration must be capped.
4. Verify how the repository updates Redis TTL when a session is accessed and saved.
5. Choose `SaveMode.ON_SET_ATTRIBUTE` when code explicitly replaces/removes attributes; consider other modes when tracking mutable objects is required.
6. Choose `FlushMode.ON_SAVE` for standard save/commit boundaries; use `IMMEDIATE` only after understanding its semantics and measuring overhead.
7. Prefer small, immutable or copy-on-write DTOs; avoid storing large business objects in sessions.
8. Let WebFlux manage commits; chain `session.save()` or `repository.save()` into the publisher when explicit persistence is needed.
9. Test namespaces, TTLs, `SaveMode`, `FlushMode`, commit failures, and concurrent requests against real Redis.
10. Monitor memory, TTLs, latency, save counts, serialization errors, and abnormal session loss rates.

The namespace determines which keyspace holds the session; timeouts and TTL control how long sessions are retained; `SaveMode` determines which attributes are saved; `FlushMode` determines when writes occur. In WebFlux, `WebSession` changes are persisted through the reactive lifecycle and response commit. When instances share consistent configuration, attributes are updated in ways the repository detects, and save publishers are properly chained into the processing flow, sessions are shared consistently without confusing TTLs, write policies, and business transactions.
