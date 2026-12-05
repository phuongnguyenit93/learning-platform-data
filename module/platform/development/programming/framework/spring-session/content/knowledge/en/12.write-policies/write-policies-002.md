# FlushMode.ON_SAVE and FlushMode.IMMEDIATE on Supported Repositories

Spring Session lets an application continue using the `HttpSession` API while session data is stored in a repository such as Redis or JDBC. Each request may create a new session, update metadata, or modify multiple attributes. `FlushMode` decides **when session changes are written to the backing store**.

The two common modes are `FlushMode.ON_SAVE` and `FlushMode.IMMEDIATE`. `ON_SAVE` batches changes during request processing and writes them when the repository receives a `save` call. `IMMEDIATE` attempts to write changes to the backing store as soon as a change occurs. Choosing a mode affects latency, write count, visibility of changes from other requests, and when storage errors surface.

## 1. What Does FlushMode Control?

`FlushMode` is a Spring Session write policy defined in the Spring Session API. Repositories that support this mode use it to decide when to push session changes to the data store.

| Mode | Core behavior | Typical write timing in a Servlet app |
|---|---|---|
| `ON_SAVE` | Writes changes only when `SessionRepository.save(session)` is called | `SessionRepositoryFilter` saves the session when the request ends or the response must commit |
| `IMMEDIATE` | Writes changes to the repository as soon as possible after a change occurs | When creating a session or updating attributes/metadata via the session API |

`ON_SAVE` is typically the default in Spring Session Data Redis configurations. It allows the application to modify multiple attributes on the session object during a request and save at the end. `IMMEDIATE` is useful when changes need to become visible to other requests sooner, though it can add write operations and network latency.

Not every `SessionRepository` has the same capabilities or implements flushing the same way. Confirm whether the repository implementation and Spring Session version you use support configuring `FlushMode`. Do not assume that changing the enum in configuration automatically gives every backend identical behavior.

## 2. Request Path with ON_SAVE

In a Servlet application, `SessionRepositoryFilter` wraps the request and response so that `HttpSession` calls interact with the Spring Session session. With `ON_SAVE`, changes are typically held on the session object attached to the request, and then the filter invokes the repository to save the session when the request lifecycle reaches the save stage.

```mermaid
sequenceDiagram
    participant Client as Browser
    participant Filter as SessionRepositoryFilter
    participant App as Controller / Security
    participant Repo as SessionRepository
    participant Store as Redis or JDBC

    Client->>Filter: Request + session cookie
    Filter->>Repo: Find session
    Repo->>Store: Read session
    Store-->>Repo: Metadata and attributes
    Repo-->>Filter: Session
    Filter->>App: Wrapped request
    App->>App: setAttribute(A)
    App->>App: setAttribute(B)
    App-->>Filter: Finish filter chain
    Filter->>Repo: save(session)
    Repo->>Store: Write changes
    Store-->>Repo: Write result
    Repo-->>Filter: Finish save
    Filter-->>Client: Response
```

Suppose a request updates `cartId`, `locale`, and `lastViewedProduct`. With `ON_SAVE`, application code can call `setAttribute` multiple times; changes are kept in the current session and saved when the repository receives the save call at the end of the request. This avoids writing each intermediate change to Redis or JDBC.

Another request reading the same session before the first request saves may still see the old state. That is an important consequence of write timing. If two requests update the same session concurrently, the order of loads and saves can cause races or overwrites; `ON_SAVE` does not itself provide transactions or locking for a session.

## 3. Request Path with IMMEDIATE

With `IMMEDIATE`, the repository writes changes as early as possible after the session API receives a change. In the example of updating three attributes, the application may generate multiple write operations within the same request rather than waiting until the end of the request.

```mermaid
sequenceDiagram
    participant Client as Browser
    participant Filter as SessionRepositoryFilter
    participant App as Controller / Security
    participant Repo as SessionRepository
    participant Store as Redis or JDBC

    Client->>Filter: Request + session cookie
    Filter->>Repo: Find session
    Repo->>Store: Read session
    Store-->>Repo: Current session
    Repo-->>Filter: Session
    Filter->>App: Wrapped request
    App->>Repo: setAttribute(A)
    Repo->>Store: Write change A
    Store-->>Repo: Ack
    App->>Repo: setAttribute(B)
    Repo->>Store: Write change B
    Store-->>Repo: Ack
    App-->>Filter: Finish filter chain
    Filter-->>Client: Response
```

Actual operations may be optimized or batched by the repository depending on the implementation; the diagram shows the principle of eager writes. Once a change has been written successfully, another request using the same repository can observe that change before the current request finishes. This helps in certain flows that need early state sharing, but it does not mean the entire request is committed atomically.

If a request updates several related attributes, another request may observe an intermediate state between writes. For example, `checkoutStatus` has transitioned to `PAYING` while `paymentReference` has not yet been written. Therefore, do not use `IMMEDIATE` to assume multiple attributes update as a single transaction.

## 4. Configuring FlushMode with Spring Session Data Redis

With explicit Java configuration for Servlet applications, you can choose `flushMode` on the annotation that enables Redis HTTP sessions:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        flushMode = FlushMode.ON_SAVE)
class RedisSessionConfiguration {
    // RedisConnectionFactory is provided in the application context.
}
```

To use the immediate flush mode, change the value to `FlushMode.IMMEDIATE`:

```java
@Configuration
@EnableRedisHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        flushMode = FlushMode.IMMEDIATE)
class ImmediateRedisSessionConfiguration {
    // Redis connection configuration is provided separately.
}
```

The two snippets above are mutually exclusive alternatives. Within one application context, there should be only one appropriate repository/filter configuration; do not register two configurations that both create a `SessionRepositoryFilter`.

With Spring Boot, versions that support property binding for Redis sessions can configure it in `application.yml`:

```yaml
spring:
  session:
    redis:
      flush-mode: on-save
```

Or:

```yaml
spring:
  session:
    redis:
      flush-mode: immediate
```

Property names and auto-configuration behavior depend on the Spring Boot/Spring Session version. Check the configuration supported in your project's version and verify that the actual repository bean received the intended mode. Do not combine auto-configuration properties with explicit annotations if doing so creates duplicate repositories or filters.

## 5. When Should You Choose ON_SAVE?

`ON_SAVE` suits most standard web requests because a request is usually the natural unit of work: read the session, update state, and save upon completion. Several benefits include:

- **Fewer intermediate writes:** multiple changes within the same request can be persisted during the save phase rather than written immediately after each operation.
- **Fewer round trips:** fewer individual write operations can reduce network latency and Redis/JDBC load.
- **Simpler processing flow:** controllers operate on the current session; the repository saves changes per the filter lifecycle.
- **Suitable when immediate visibility is unnecessary:** other requests only need to see the state after the current request finishes saving.

For example, a request updates UI language, recently viewed tab, and cart information. If no concurrent request needs to read intermediate state, `ON_SAVE` generally works well.

However, `ON_SAVE` does not guarantee there is only a single Redis command or a single SQL statement for the whole request. The repository may require multiple operations to store metadata, attributes, or expiration. The mode defines when saving is invoked, while the number of backend commands depends on the implementation.

## 6. When Should You Choose IMMEDIATE?

`IMMEDIATE` can be suitable when session changes must be visible to another request early, before the current request finishes. For example:

- An orchestration flow where a secondary request reads the session right after an attribute is updated.
- An authentication step that updates session metadata and needs it persisted early for another component to observe.
- An application needing to minimize the time window during which changes reside only in the current request's memory.

In return, `IMMEDIATE` can:

- Increase write operations and round trips to Redis/JDBC.
- Increase latency on session-updating calls within the request.
- Surface repository connection errors right at the mutating operation, directly impacting application flow.
- Allow other requests to observe partial state while a request is updating multiple attributes.

Do not choose `IMMEDIATE` just because the name sounds safer. It only changes write timing; it does not guarantee transactions, ordering across concurrent requests, or business data consistency.

## 7. Detailed Comparison

| Criterion | `ON_SAVE` | `IMMEDIATE` |
|---|---|---|
| Write timing | When `save` is called | As soon as a change is processed, per repository capabilities |
| Changes during request | Usually held until the save phase | Pushed to the store earlier |
| Visibility to other requests | After the request saves the session | May be visible after each successful write |
| Write count | Typically fewer intermediate writes | Potentially more write operations |
| Latency | Write cost concentrated near the end of the request | Write cost may appear on each update operation |
| When write errors surface | Usually at the save phase at request end | May occur right inside the update operation |
| Multi-attribute atomicity | Not guaranteed | Not guaranteed |
| Typical use case | Standard web requests | Need to publish session changes early |

## 8. Distinguishing FlushMode from SaveMode

`FlushMode` and `SaveMode` are related but govern two different concerns:

- `FlushMode` decides **when** changes are written to the repository.
- `SaveMode` decides **which attributes** are considered in need of saving when the repository saves the session.

For example, `SaveMode.ON_SET_ATTRIBUTE` focuses on attributes assigned via `setAttribute`. `SaveMode.ON_GET_ATTRIBUTE` can mark attributes that were read so that mutations on mutable objects are saved according to the supported mechanism. `SaveMode.ALWAYS` requests broader saving. Exact names and behavior should be checked against the API of the Spring Session version you use.

If an application retrieves a mutable object from the session and modifies it directly without calling `setAttribute` again, whether the change is recognized depends on `SaveMode` and the repository. Switching to `FlushMode.IMMEDIATE` does not automatically make Spring Session detect every deep mutation inside a Java object. For predictable behavior, prefer immutable objects or re-assign the attribute after updating.

Example:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item);

// Re-set so the repository explicitly recognizes the attribute change.
session.setAttribute("cart", cart);
```

## 9. Impact on Concurrent Requests

Eager flushing does not mean session locking. Two requests can load the same session and modify attributes nearly simultaneously. For example:

1. Request A reads `cartCount = 1`.
2. Request B also reads `cartCount = 1`.
3. A increments to 2 and saves.
4. B increments from its stale snapshot to 2 and saves.

The final result may be 2 instead of 3. With `ON_SAVE`, writes may occur at the end of each request; with `IMMEDIATE`, changes may be written earlier. Neither automatically turns a read-modify-write sequence into an atomic operation.

If data requires concurrent updates, use a mechanism suited to the data type: Redis atomic commands/transactions, optimistic locking, database transactions, carefully designed distributed locks, or storing business data in a dedicated store. Do not use the session as a transactional database for carts, balances, or payment state.

For independent session attributes, design attribute names and update operations to minimize mutual overwrites. For interdependent fields, consider storing them as a single immutable value updated in a controlled operation, while still applying appropriate concurrency control if multiple requests can write simultaneously.

## 10. Error Timing and Handling When the Repository Is Unavailable

With `ON_SAVE`, write errors typically surface when the filter/repository performs the save near the end of the request or when the response commits. The controller may already have completed most of its logic before the error is detected. Ensure the application has appropriate exception handling and logging for session save failures; never log session IDs or attributes.

With `IMMEDIATE`, errors can appear right when code creates the session or calls `setAttribute`/updates metadata. This brings the failure closer to the operation that caused it, but also means a request can fail mid-way after some earlier changes have already been written.

In both modes:

- Do not assume the repository succeeded just because code called the session API.
- Do not retry infinitely when Redis/JDBC fails; configure sensible timeouts and retries to avoid stalling requests.
- Define an appropriate response when state required by the current request cannot be saved.
- Do not silently fall back to local in-memory sessions when the application requires shared sessions; that can cause inconsistent distributed state.
- Track metrics for repository latency, write failures, connection errors, and request failures.
- Test failures occurring mid-way through multiple updates with `IMMEDIATE` and at the final save step with `ON_SAVE`.

## 11. Impact on Response and Session ID

In Servlets, `SessionRepositoryFilter` coordinates session saving with the response lifecycle. With `ON_SAVE`, the filter must save the session before or during response commit via its wrapper mechanism. If saving fails, the response may be affected depending on commit timing and the container. Therefore, test large responses, streaming responses, or code that explicitly flushes the response early.

With `IMMEDIATE`, changes have already been written before the response completes, yet session creation and issuing the session ID cookie remain coordinated by the filter and `HttpSessionIdResolver`. Do not confuse data being written early with the browser having received the cookie. If the response is lost after the server has written the session, Redis may hold a session whose ID the client never received; TTL will expire that data if unused.

## 12. Testing and Comparing the Two Modes

Test with a real repository, especially if using Redis in production. Mock sessions can verify controller logic but do not prove repository write timing.

Scenarios to cover:

1. **Basic ON_SAVE:** create a session, modify multiple attributes, and confirm the next request reads the values after the previous request completes.
2. **Basic IMMEDIATE:** update an attribute and verify the repository can observe the change before the current request finishes in a controlled test.
3. **Concurrent requests:** send two requests with the same session modifying the same and different attributes; verify the application handles contention as designed.
4. **Repository latency:** measure write count, per-request latency, and total response time in both modes.
5. **Repository unavailable:** disconnect Redis/JDBC in tests and confirm exceptions are handled at the expected stage.
6. **Response commit:** test a request that creates a session and commits the response early to confirm cookies and sessions are handled properly.
7. **Mutable attribute:** modify an object after retrieving it from the session and check `SaveMode`'s effect; do not attribute that behavior to `FlushMode`.
8. **Multiple instances:** write a session through instance A and read through instance B, confirming identical flush/save configuration across nodes.

When benchmarking, use identical payloads, request counts, Redis/JDBC topology, and concurrent load. Compare p50/p95/p99 latency, throughput, write operation count, timeout errors, and CPU/network usage. Do not conclude `IMMEDIATE` is better merely because a single request can read data earlier; evaluate system-wide load.

## 13. Mode Selection Guide

| Need | Starting choice | Reason |
|---|---|---|
| Typical session read/write requests | `ON_SAVE` | Limits intermediate writes and fits the request lifecycle |
| Multiple changes in one request without mid-request sharing | `ON_SAVE` | Can reduce round trips |
| Another request needs to see a session change before the current request ends | Consider `IMMEDIATE` | Writes earlier after each supported change |
| Data has concurrent updates or needs transactions | Not solved by FlushMode alone | Requires proper concurrency/transaction mechanisms |
| Backend with high write latency | Usually try `ON_SAVE` first | Reduces intermediate writes within a request |
| Need write errors detected close to the mutating operation | Consider `IMMEDIATE` | Errors can surface earlier in the request |

Start with `ON_SAVE` unless you have a specific requirement for change visibility before the request completes. Switch to `IMMEDIATE` only after identifying which requests require that behavior and measuring the impact on latency, throughput, and concurrency.

## 14. Key Principles to Remember

- `FlushMode.ON_SAVE` writes the session when the repository receives a `save` call, typically at the end of the request in a Servlet app.
- `FlushMode.IMMEDIATE` writes changes as early as possible after session operations occur.
- `IMMEDIATE` can increase write operations and expose intermediate state to other requests; `ON_SAVE` defers visibility until save.
- Neither mode provides transactions or locking for multiple requests updating a session simultaneously.
- `FlushMode` controls when writes happen; `SaveMode` controls which attributes are saved. The two policies do not replace each other.
- Repository error timing can differ: typically at the save phase with `ON_SAVE`, and potentially right at the update operation with `IMMEDIATE`.
- Session ID cookies and response commits are still managed by the filter/resolver; writing data early does not mean the client has received the cookie.
- Confirm repository support for the mode, keep configuration consistent across instances, and test against real Redis/JDBC.
