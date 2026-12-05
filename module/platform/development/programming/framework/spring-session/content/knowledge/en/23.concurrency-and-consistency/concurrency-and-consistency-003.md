# Modifying Different Attributes and the Impact of Save Policies

A single session can hold multiple independent attributes such as `cartId`, `locale`, `lastViewedProduct`, and `checkoutStep`. Within one request, the application might modify only a few attributes; another request might read or update other attributes of the same session. Spring Session provides two policy groups that govern data writes: **`SaveMode` determines which attributes are considered dirty and need saving**, while **`FlushMode` determines when changes are pushed down to the repository**.

These two policies are related, yet they solve different problems. Choosing the right `SaveMode` helps avoid rewriting unchanged attributes or missing changes inside mutable objects. Choosing the right `FlushMode` helps balance write frequency, latency, and when data becomes persisted. Neither policy provides transactional locking or resolves conflicts between concurrent requests on its own.

## 1. Session Attributes and Change State

`HttpSession` provides a name-value map. Each attribute is stored by name, for example:

```java
session.setAttribute("cartId", "cart-2048");
session.setAttribute("locale", "vi-VN");
session.setAttribute("checkoutStep", 2);
```

Spring Session converts attributes into stored data in a repository such as Redis or JDBC. When a subsequent request loads the same session, attributes are restored so the application can continue processing.

Not all changes take the same form:

- **Replacing a value:** calling `setAttribute("locale", "en-US")`.
- **Removing an attribute:** calling `removeAttribute("checkoutStep")`.
- **Mutating a mutable object internally:** retrieving a `List` or object from the session and modifying its contents without calling `setAttribute` again.
- **Read-only access:** calling `getAttribute` without modifying the value.

Spring Session needs to know which attributes are marked dirty to decide what data to write. `SaveMode` controls how that set of attributes is identified.

## 2. Distinguishing `SaveMode` and `FlushMode`

The two enums are typically configured separately on the repository integration:

| Policy | Question Answered | Primary Impact |
|---|---|---|
| `SaveMode` | Which attributes should be written when saving the session? | Scope of attribute data written |
| `FlushMode` | When are changes sent to the persistent store? | Timing and frequency of writes |

For example, `SaveMode.ON_SET_ATTRIBUTE` combined with `FlushMode.ON_SAVE` means the repository focuses on explicitly set attributes and defers writing until the session is saved. `SaveMode.ALWAYS` combined with `FlushMode.IMMEDIATE` can significantly increase bytes written and write operations.

Do not pick one enum and assume it replaces the other. A configuration may track the right attributes yet flush too late for your needs; or flush eagerly yet fail to mark an in-place mutable change as needing persistence.

## 3. Values of `SaveMode`

Spring Session offers three common options:

| Value | How Dirty Attributes Are Identified | Suitable When |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Saves attributes modified via `setAttribute` or explicit attribute operations | Attributes are usually replaced with new values; you want to reduce redundant writes |
| `ON_GET_ATTRIBUTE` | Saves attributes that were read via `getAttribute` or set | Mutable objects are modified after being read from the session |
| `ALWAYS` | Saves all session attributes on every save | Simplicity is preferred and write amplification is acceptable |

### `ON_SET_ATTRIBUTE`

This mode marks an attribute as modified when the application calls `setAttribute`. It fits immutable update patterns: read the old value, construct a new value, and assign it back to the session.

```java
String oldLocale = (String) session.getAttribute("locale");
String newLocale = "en-US";
session.setAttribute("locale", newLocale);
```

The `locale` attribute is marked for saving because `setAttribute` was called. If the application mutates the internals of a mutable object without calling `setAttribute` again, that change may go undetected.

### `ON_GET_ATTRIBUTE`

This mode marks attributes that were read as potentially modified and needing persistence when the session is saved. This helps with mutable objects: the application reads an object from the session, mutates it, and does not have to replace the reference with a new `setAttribute` call.

```java
@SuppressWarnings("unchecked")
List<String> recentlyViewed =
        (List<String>) session.getAttribute("recentlyViewed");

if (recentlyViewed == null) {
    recentlyViewed = new ArrayList<>();
}

recentlyViewed.add("product-42");
session.setAttribute("recentlyViewed", recentlyViewed);
```

The example still calls `setAttribute` to make the change explicit. With `ON_GET_ATTRIBUTE`, an attribute that is read also enters the save set, supporting in-place mutations of mutable objects. In return, merely reading many attributes can increase the volume of data written at the end of a request.

### `ALWAYS`

This mode saves all attributes whenever the session is saved, regardless of whether an attribute was read or modified. It reduces reliance on dirty-attribute detection, but can rewrite large amounts of unchanged data.

If a session contains many large attributes, `ALWAYS` can increase serialization CPU, network traffic, Redis commands or SQL updates, and request latency. Do not choose this mode merely to "play it safe"; consider session size and concurrency behavior.

## 4. Values of `FlushMode`

`FlushMode` specifies when the repository pushes changes down to the store:

| Value | Behavior | Trade-off |
|---|---|---|
| `ON_SAVE` | Writes when `SessionRepository.save(...)` is called, typically at request end via filter | Can batch multiple changes into one save; data is not flushed mid-request |
| `IMMEDIATE` | Writes changes to the store as early as possible when session operations occur | Changes can be persisted earlier, but increases I/O operations |

### `ON_SAVE`

With `ON_SAVE`, the session can be modified multiple times during a request and then saved when the repository receives the `save` call. In the Servlet stack, the Spring Session filter typically handles saving the session during request completion.

Example of a request updating three attributes:

```java
session.setAttribute("locale", "vi-VN");
session.setAttribute("cartId", "cart-2048");
session.setAttribute("checkoutStep", 3);
```

Changes can be accumulated in the session object before writing. This generally reduces round-trips to Redis/the database compared to writing immediately after every operation.

### `IMMEDIATE`

With `IMMEDIATE`, the repository attempts to reflect changes in the store as soon as a session update operation occurs. This can be useful when the application needs changes persisted early, though it can generate more write commands within a single request.

Do not interpret `IMMEDIATE` as meaning every change is durably committed before the setter method returns in every implementation. Execution details depend on the repository and how operations are invoked; check error handling and semantics of the integration in use.

`IMMEDIATE` also does not turn multiple session operations into an atomic transaction. If two requests update the session concurrently, they can still overwrite each other's data.

## 5. Configuring Policies in Spring Session

For the Servlet stack and Redis, you can configure via annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE)
class RedisSessionConfiguration {
}
```

With JDBC, configuration is similar via the JDBC annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE)
class JdbcSessionConfiguration {
}
```

These are Servlet configuration examples. WebFlux applications use reactive repositories and corresponding reactive annotations; do not copy `HttpSession` configuration verbatim into WebFlux. Property names, default values, and Boot auto-configuration behavior can vary by Spring Session/Spring Boot version, so check the API for your exact release train before applying.

## 6. Replacing Attribute Values vs. Mutating Mutable Objects

The most important difference among `SaveMode` options appears when attributes hold mutable objects.

### Replacing Values and Calling `setAttribute` Again

```java
CartSummary current =
        (CartSummary) session.getAttribute("cartSummary");

CartSummary updated = current.withItemCount(current.itemCount() + 1);
session.setAttribute("cartSummary", updated);
```

With immutable types such as records or objects offering copy methods, the application constructs a new value and calls `setAttribute`. `ON_SET_ATTRIBUTE` can detect the change unambiguously.

### Mutating a Mutable Object in Place

```java
@SuppressWarnings("unchecked")
List<String> items = (List<String>) session.getAttribute("items");
items.add("product-42");
```

Without calling `setAttribute` again, `ON_SET_ATTRIBUTE` may not mark the `items` attribute as dirty. As a result, the request completes, yet the list modification is not written to the repository.

There are two ways to handle this:

1. After mutating, call `session.setAttribute("items", items)` again to mark it explicitly.
2. Use `SaveMode.ON_GET_ATTRIBUTE` if the application pattern frequently mutates objects after reading them.

The first approach is usually clearer and limits unnecessary writes. The second is convenient for legacy code, but may persist attributes that were only read.

## 7. When Requests Modify Only One Attribute

Suppose a session has four attributes: `cartId`, `locale`, `theme`, and `checkoutStep`. Request A only changes `locale`; Request B only changes `theme`.

```mermaid
flowchart TD
    S[Initial session] --> A[Request A: set locale]
    S --> B[Request B: set theme]
    A --> DA[A's dirty set: locale]
    B --> DB[B's dirty set: theme]
    DA --> R[(Repository)]
    DB --> R
```

With `ON_SET_ATTRIBUTE`, each request marks only the attribute it set. This avoids rewriting `cartId` and `checkoutStep` when they did not change. With repositories that support per-attribute delta updates, modifying independent attributes can reduce unintended overwrites compared to writing the entire session.

However, do not assume two requests modifying two different attributes will always merge safely. The repository may still need to update session metadata, may persist attributes under different strategies, and may have different transaction/locking behavior. Final behavior depends on the implementation and flush timing.

## 8. When Two Requests Modify the Same Attribute

If Request A and Request B both load the session with `cartQuantity = 1`, and then write values 2 and 3 respectively, the outcome can be last-write-wins. `SaveMode` determines which attribute is written, but it does not detect that two requests modified the same stale version.

```mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Request B
    A->>R: find session (quantity=1)
    B->>R: find session (quantity=1)
    A->>A: set quantity=2
    B->>B: set quantity=3
    A->>R: save quantity=2
    B->>R: save quantity=3
    Note over R: Final value may be 3; A's update is overwritten
```

This is a lost update. Switching from `ON_SAVE` to `IMMEDIATE` does not solve the issue; it only changes when the write command is sent. Switching to `ALWAYS` can make matters worse if requests rewrite stale snapshots of multiple attributes.

If the same attribute carries critical business meaning, do not rely on the session repository as a transaction mechanism. Store authoritative data in the business database and use optimistic locking, atomic updates, or appropriate transactions.

## 9. `ON_GET_ATTRIBUTE` and the Impact of Read-Only Access

`ON_GET_ATTRIBUTE` can help with mutable objects, but you must understand the cost of reads. For instance, an interceptor might read `userPreferences`, `cart`, `recentItems`, and `featureFlags` on every request. Even if only one object is modified, multiple attributes are marked for saving.

This can increase:

- Number of attributes serialized.
- Bytes written to Redis or the database.
- Number of update commands and flush latency.
- Likelihood that one request writes back a stale snapshot of an attribute another request just updated.

Therefore, choose `ON_GET_ATTRIBUTE` when the benefit of catching mutable changes outweighs the cost of rewriting read attributes. For applications that can adopt immutable DTOs and explicit `setAttribute` calls, `ON_SET_ATTRIBUTE` is generally more predictable.

## 10. `ALWAYS` and Write Amplification

`ALWAYS` causes every session save to potentially rewrite all attributes. This simplifies change tracking, but can increase write amplification.

Example session contents:

| Attribute | Estimated Size |
|---|---:|
| `locale` | 20 bytes |
| `cartId` | 40 bytes |
| `recentItems` | 8 KB |
| `checkoutContext` | 24 KB |
| `featureFlags` | 2 KB |

If a request only changes `locale`, a write-all-attributes mode can still serialize and write large unchanged objects. As request volume grows, serialization CPU, network traffic, and repository load can increase substantially.

Do not keep large objects in the session just because `ALWAYS` makes dirty detection simpler. Shrink session payloads and move large business data to a dedicated store.

## 11. `ON_SAVE` and `IMMEDIATE` Within a Single Request

One request can perform several consecutive updates:

```java
session.setAttribute("locale", "vi-VN");
session.setAttribute("theme", "dark");
session.setAttribute("checkoutStep", 3);
```

With `ON_SAVE`, changes are held in the session and saved by the repository when `save` is called, typically at request end. With `IMMEDIATE`, changes may be sent to the store right as updates happen.

| Situation | `ON_SAVE` | `IMMEDIATE` |
|---|---|---|
| Single request updates multiple attributes | Can batch changes into the final save | Can trigger multiple writes |
| Error before request completes | Unflushed changes may remain unsaved | Some changes prior to the error may already be persisted |
| Another request reads mid-execution | Usually sees previously flushed state | May see partial updates written earlier |
| Whole-request transaction guarantee | No | No |

`IMMEDIATE` does not turn a sequence of setters into a transaction. Another request can observe intermediate state if the implementation writes each change individually. If multiple attributes must update atomically, use datastore transaction mechanisms or design an atomically updated aggregate/version.

## 12. Combining `SaveMode` and `FlushMode`

Consider combinations according to your requirements:

| Combination | Expected Behavior | Notes |
|---|---|---|
| `ON_SET_ATTRIBUTE` + `ON_SAVE` | Writes explicitly set attributes on session save | Fits immutable updates and end-of-request batching |
| `ON_GET_ATTRIBUTE` + `ON_SAVE` | Writes read or set attributes on session save | Useful for mutable objects; heavy reads can increase writes |
| `ALWAYS` + `ON_SAVE` | Writes all attributes at save time | Simple, but incurs write amplification |
| `ON_SET_ATTRIBUTE` + `IMMEDIATE` | Writes marked changes as they occur | Can shorten window before persistence, but increases I/O |
| `ALWAYS` + `IMMEDIATE` | Broad and eager writes | Easily creates heavy write load; requires clear justification and benchmarks |

No combination solves lost updates by itself. `SaveMode` controls which attributes are written; `FlushMode` controls when writes occur. Transactions, optimistic locking, atomic operations, and data modeling determine how conflicts are handled.

## 13. Choosing How to Model Attributes

To reduce risk and make save policies predictable:

- Prefer immutable attributes or small DTOs; when updating, create a new value and call `setAttribute`.
- If using mutable collections/objects, call `setAttribute` again after modifying or deliberately choose `ON_GET_ATTRIBUTE`.
- Do not store JPA entities, lazy proxies, streams, connections, or runtime-resource-bound objects.
- Avoid a single oversized session object holding many unrelated fields.
- Split attributes by independent update units if repository semantics and business logic allow.
- Do not use the session as the source of truth for balances, inventory, order statuses, or counters requiring atomic updates.

Splitting attributes can help reduce write scope if the repository supports delta updates. However, it does not guarantee attributes are updated consistently with each other. If two fields must change together, place them in a business transaction or a versioned/atomically updated structure.

## 14. Repository-Specific Considerations

`SaveMode` and `FlushMode` are Spring Session policies, but store-level write details depend on the repository implementation.

| Aspect | Redis | JDBC |
|---|---|---|
| Attribute storage | Serializes attributes and updates Redis structures | Serializes attributes and writes to the attributes table |
| Write cost | Redis commands, network, and replication | SQL update/insert/delete, transactions, and indexes |
| Flush | Depends on Redis repository and flush configuration | Depends on JDBC repository, transactions, and connections |
| Concurrent conflicts | Can happen when multiple requests write the same session/attribute | Can happen when multiple transactions update the same row/attribute |
| Investigation tools | Redis commands/latency, keys, and indexes | SQL logs, execution plans, locks, and transaction metrics |

Do not assume Redis and JDBC share identical atomicity guarantees just because both accept `SaveMode`. Read the documentation for your exact repository/version and test against the real store. If your application uses WebFlux, examine reactive repositories and reactive save semantics; do not mechanically copy Servlet configurations.

## 15. Testing Save Policies

You should write integration tests to confirm how policies affect which attributes are saved and when data appears in the repository.

### Testing Mutable Attributes

1. Create a session and store an `ArrayList` in the `items` attribute.
2. Read the session in a subsequent request.
3. Add an element to the list without calling `setAttribute`.
4. Finish the request and load the session with a fresh repository/client.
5. With `ON_SET_ATTRIBUTE`, verify that in-place mutations are not assumed saved.
6. Repeat by calling `setAttribute` after mutating and verify the change is persisted.
7. Test `ON_GET_ATTRIBUTE` to confirm read attributes are included in the save set.

### Testing Flush Behavior

- Use repository tests or observe the store to determine when write commands occur.
- With `ON_SAVE`, verify changes are flushed when repository `save` is invoked.
- With `IMMEDIATE`, verify write behavior per the implementation without assuming setters always complete synchronously.
- Trigger a failure mid-request to see which changes were already persisted.

### Testing Concurrent Requests

1. Have two clients use the same session ID and load the initial snapshot.
2. Request A changes the `locale` attribute; Request B changes the `theme` attribute.
3. Synchronize both requests with a barrier to control save ordering.
4. Load the session after both requests and check which attributes remain.
5. Repeat with both requests modifying the same attribute to observe lost updates.
6. Repeat across each supported `SaveMode` and `FlushMode`.
7. Run against real Redis/JDBC and multiple instances, not only `MockHttpSession`.

Test assertions must reflect the actual repository/version. Do not assert that changes to different attributes will always merge; if the implementation does not guarantee it, tests should document observed behavior and the architecture must not rely on unguaranteed behavior.

## 16. Measuring Performance Impact

When comparing policies, measure at least:

- Number of saves/flushes per request.
- Number of attributes and bytes serialized.
- Number of Redis commands or SQL statements.
- p50, p95, and p99 latency of session-updating requests.
- Application instance CPU and repository memory.
- Save error, timeout, and retry rates.
- Ratio of read-only requests vs. session-mutating requests.

Benchmarks should use session sizes and attribute distributions close to production. A test with only two short strings is insufficient to conclude whether `ALWAYS` or `ON_GET_ATTRIBUTE` fits sessions containing many large objects.

## 17. Selection Guidelines

- Use `ON_SET_ATTRIBUTE` when the application can explicitly mark changes via `setAttribute`.
- Use `ON_GET_ATTRIBUTE` when you must support mutating objects after reading and accept rewriting read attributes.
- Use `ALWAYS` when you genuinely need all attributes written and have evaluated write amplification.
- Use `ON_SAVE` when you want to batch changes and persist them during the end-of-request save lifecycle.
- Consider `IMMEDIATE` when changes must be pushed early, while measuring I/O counts and accounting for possible intermediate states.
- Never treat any `SaveMode`/`FlushMode` as a cross-request lock or transaction mechanism.
- Use immutable DTOs, call `setAttribute` again after mutating mutable objects, and keep sessions small.
- Move business data requiring atomic updates to a datastore with transactions or atomic operations.
- Test mutable attributes, two requests modifying different attributes, modifying the same attribute, and mid-flush failures.
- Verify semantics against the exact production repository, version, and topology.

`SaveMode` determines which attributes are written, while `FlushMode` determines when changes are pushed to the repository. `ON_SET_ATTRIBUTE` fits explicit value replacement; `ON_GET_ATTRIBUTE` supports read mutable objects; `ALWAYS` writes every attribute. `ON_SAVE` defers writes until session save, whereas `IMMEDIATE` pushes changes earlier at the cost of potentially higher I/O. Under concurrent requests, these two policies govern only write scope and timing; consistency must still be verified per repository and protected via transactions, versioning, or atomic operations where business data lives.
