# SessionRepository and the Contract for Creating, Reading, Saving, and Deleting Sessions

Spring Session helps Spring applications manage sessions independently of a single server's memory. When deployed across multiple instances, instances can access session data together in a shared store such as Redis or JDBC. The component that determines how the application creates, finds, saves, and deletes session data is the **repository**.

In Spring Session, `SessionRepository` is the synchronous storage contract for `Session` objects. This contract keeps code that uses sessions independent of the details of Redis, JDBC, or another implementation. To use the abstraction properly, you need to understand the responsibility of each operation, the lifecycle of a session through the repository, and the limits of what the contract does not guarantee.

## 1. Where Does SessionRepository Fit in the Architecture?

A session is the data for a working session, typically consisting of an ID, creation time, last accessed time, maximum inactive interval, and attributes set by the application. The repository manages storing and restoring that data. The data store is where the repository implementation writes the actual data.

In Servlet applications, `SessionRepositoryFilter` bridges the `HttpSession` API with `SessionRepository`. Controllers continue calling `request.getSession()` or receiving `HttpSession` as usual; the filter routes those operations to the session managed by Spring Session. The filter also coordinates with `HttpSessionIdResolver` to retrieve and send the session ID, typically via a cookie.

Thus, cookies and repositories serve two distinct roles:

- A cookie typically carries the session ID so the browser sends it back on the next request.
- The repository looks up the session data corresponding to that ID and saves session changes.
- `SessionRepositoryFilter` connects the Servlet API with the repository in a Servlet application.

The repository does not need to know how the browser transmits cookies. Likewise, the cookie does not contain the entire session data; it usually holds only the ID. Separating these responsibilities allows the application to change its storage mechanism without rewriting business logic in controllers.

## 2. The SessionRepository Contract

Spring Session defines the synchronous interface with generic type `S` as an implementation type of `Session`:

```java
public interface SessionRepository<S extends Session> {
    S createSession();

    void save(S session);

    S findById(String id);

    void deleteById(String id);
}
```

`S extends Session` allows the repository to work with various concrete session types, provided the type follows the `Session` contract. Applications usually receive a repository configured by Spring and use it through integration components; there is no need to write a custom implementation if Redis or JDBC meets your requirements.

The four methods correspond to four operations in a session's lifecycle:

| Method | Input | Result | Meaning |
|---|---|---|---|
| `createSession()` | None | A new `S` object | Creates a new session and assigns it an ID |
| `findById(String id)` | Session ID | `S` or `null` | Finds a session by ID; returns `null` if no matching session exists |
| `save(S session)` | Session object | `void` | Saves the session's current state, including data and metadata |
| `deleteById(String id)` | Session ID | `void` | Deletes the session identified by ID |

These methods form an operational contract, not four names for specific SQL statements or Redis commands. The implementation decides how to generate IDs, serialize attributes, write data, set expiration, and clean up expired data.

## 3. Creating a Session with createSession()

`createSession()` creates a new session object that can be persisted by the repository. The new object has an initial ID and metadata, but the application must call `save()` to ask the repository to persist the prepared state. Attributes and maximum inactive interval can be set before saving.

The example below illustrates the API call flow. The method uses a generic type to accept a `SessionRepository` implementation with any concrete `Session` type:

```java
static <S extends Session> String createCartSession(
        SessionRepository<S> repository, String cartId) {

    S session = repository.createSession();
    session.setAttribute("cartId", cartId);
    session.setMaxInactiveInterval(Duration.ofMinutes(30));

    repository.save(session);
    return session.getId();
}
```

This example requires importing `java.time.Duration` and the corresponding Spring Session types. Real-world code usually lets the filter or integration layer call the repository instead of calling it directly in controllers. The snippet shows the relationship between operations: create the object, prepare data, save the session, and then use the ID to reference the session.

You should not unconditionally create a new session on every request. In a Servlet application, when a request carries a valid session ID, the filter looks up the existing session. Only when a request needs to start a new session, such as the first time a user adds an item to a cart, does the application need a new session. Creating redundant sessions can increase stored data and generate unnecessary cookies or sessions.

## 4. Reading a Session with findById()

`findById(id)` looks up a session by ID. If the session does not exist, has been deleted, or is no longer valid due to expiration, the method returns `null`. Therefore, calling code must handle the not-found case before reading attributes.

```java
static <S extends Session> String findCartId(
        SessionRepository<S> repository, String sessionId) {

    S session = repository.findById(sessionId);
    if (session == null) {
        return null; // No valid session for this ID.
    }

    return session.getAttribute("cartId");
}
```

An ID sent by a client must be treated as untrusted data. Having an ID string must not be considered proof that the user is authenticated. The application needs to let Spring Session resolve the ID and load the session, then apply its own authentication and authorization flows.

`findById()` is also not a session-locking operation. Multiple requests can find and receive the same session's data simultaneously. If they update the same attribute, the final outcome depends on how the implementation saves changes and the order of writes. The basic contract does not promise that a read will lock the session until the request finishes.

## 5. Saving a Session with save()

`save(session)` asks the repository to persist the session object's current state. This state may include attributes, the last accessed time, and the maximum inactive interval. Because the method returns `void`, the caller does not receive a result object confirming how each attribute was written.

Example of updating a loaded session:

```java
static <S extends Session> void updateCartCount(
        SessionRepository<S> repository, String sessionId, int count) {

    S session = repository.findById(sessionId);
    if (session == null) {
        throw new IllegalStateException("Session is no longer valid");
    }

    session.setAttribute("cartItemCount", count);
    repository.save(session);
}
```

In Servlet applications, controllers normally interact only with `HttpSession`. `SessionRepositoryFilter` tracks the session and coordinates saving according to Spring Session's flush configuration, typically while completing the response. Do not call the repository directly in every controller just to save individual attributes if the filter already manages that lifecycle.

Save timing affects observable behavior. Configuring saves on request completion can batch multiple changes into a single write. Configuring immediate flush can push changes sooner, at the cost of more store round-trips. This detail depends on configuration and implementation; `SessionRepository` defines the `save` operation, not the entire flush policy.

### Attributes and Serialization

Attributes are usually name–value pairs set by the application, such as `cartId`, a reference ID, or part of authentication state. When using a shared repository, data must be convertible by the implementation into a storage format and restorable on another instance.

With Redis or JDBC, check the configured serializer and requirements for attribute types. If one instance saves an object in a format another instance cannot read, errors may appear after requests route to that instance or after a new version of the application is deployed. Prefer storing small data with a stable structure; avoid putting large objects, classes heavily coupled to internals, or frequently changing types into the session.

## 6. Deleting a Session with deleteById()

`deleteById(id)` instructs the repository to delete a session by ID. This operation is commonly used when a user logs out or when the application actively revokes a session. In Servlet applications, `HttpSession.invalidate()` is the familiar API; Spring Session translates that invalidation request into a deletion via the repository.

```java
static <S extends Session> void removeSession(
        SessionRepository<S> repository, String sessionId) {

    repository.deleteById(sessionId);
}
```

The method does not return a flag indicating how many records were deleted. Application flow should not rely on a return value to decide whether logout succeeded. You need to coordinate server-side data deletion with clearing or expiring the client-side cookie via the configured `HttpSessionIdResolver`. Deleting the cookie without revoking the session in the repository can leave valid session data behind; deleting server data while the client keeps sending the cookie means the next request will not restore the old session.

When you need to sign out of all devices, deleting one session ID is not enough if the user has multiple distinct sessions. The application needs a strategy to identify and revoke related sessions, such as using a repository that supports principal/index queries or maintaining appropriate linkage data. The basic `SessionRepository` contract only provides operations by ID.

## 7. Session Lifecycle Through the Repository

In a Servlet application using Spring Session, the typical flow proceeds as follows:

1. The browser sends a request and a cookie carrying the session ID if one already exists.
2. `SessionRepositoryFilter` uses `HttpSessionIdResolver` to extract the ID from the request.
3. If an ID is present, the filter calls `findById()` to restore the session. If there is no valid session, the request does not yet have a current session.
4. When the application requests session creation, the filter calls `createSession()` and provides the corresponding `HttpSession` API.
5. The application reads or updates attributes. Spring Session tracks changes and saves according to the configured flush policy.
6. The repository executes `save()` to write data. The filter sends the session ID to the client via the resolver.
7. When the user logs out or the session is invalidated, Spring Session calls `deleteById()` to revoke the session data.

```mermaid
flowchart TD
    A[Request and cookie with session ID] --> B[SessionRepositoryFilter]
    B --> C{Has ID?}
    C -- Yes --> D[findById]
    C -- No --> E[No session yet]
    D --> F{Found valid session?}
    F -- Yes --> G[Application uses HttpSession]
    F -- No --> E
    E --> H{Application needs new session?}
    H -- Yes --> I[createSession]
    H -- No --> J[Continue without session]
    I --> G
    G --> K[Modify attributes or metadata]
    K --> L[save]
    L --> M[Redis or JDBC store]
    G --> N[Logout / invalidate]
    N --> O[deleteById]
    O --> M
```

When deploying multiple instances, instance A and instance B must use repositories configured to point to the same data store or compatible namespaces. After A saves a session, B can restore the session using that ID. Sticky sessions at the load balancer can reduce request hopping between instances, but they do not replace a shared repository if the goal is preserving state when instances are replaced or restarted.

## 8. Repository, Redis, and JDBC

`SessionRepository` is the abstraction; Redis and JDBC are storage implementation options. Spring Session provides corresponding implementations so applications do not have to manually map each attribute into Redis commands or SQL statements.

| Aspect | Redis Repository | JDBC Repository |
|---|---|---|
| Storage location | Redis | Relational database |
| Access | Via Redis connection | Via `DataSource` and session schema |
| Session expiration | Can leverage Redis TTL and expiration mechanisms | Managed via expiration metadata and implementation cleanup mechanisms |
| Operational considerations | Memory, persistence, eviction, connections, and serializer | Schema, indexes, transactions, connections, and cleanup jobs |
| Good fit when | The system needs fast access and already operates Redis | The system wants to use existing relational database infrastructure |

Example enabling the Redis repository for Servlets:

```java
@Configuration
@EnableRedisHttpSession
class SessionConfiguration {
    // A RedisConnectionFactory must be configured in the application.
}
```

With JDBC, use the corresponding Spring Session JDBC configuration, providing a `DataSource` and the schema supported by your Spring Session version. In both cases, the application continues working with `HttpSession`; Spring Session supplies the appropriate repository implementation and filter.

Choosing between Redis and JDBC is not based solely on speed. You must consider data durability, operational capability, backup policies, recovery capability, memory or table capacity limits, and environment isolation. All instances must have compatible configurations for namespace, serializer, cookies, and session expiration. If two instances use different namespaces or data formats, they may fail to find or decode each other's sessions even when connected to the same data server.

## 9. Session Expiration and Expired Data Cleanup

A session has a maximum inactivity interval. Once that duration elapses without valid access, the session must be considered expired. The expiration value is represented on the `Session` object, and the repository implementation translates it into the appropriate storage mechanism.

Do not equate session expiration with cookie expiration. The cookie determines how long the browser retains and sends the ID; the session TTL determines how long the server continues accepting the session data. Both policies need to align with security requirements and user experience. If the cookie persists after the session expires, subsequent requests may send an ID that the repository can no longer find.

Logical expiration of a session and physical deletion of stale data can occur at different times. Redis has key expiration mechanisms; with JDBC, the implementation may require a cleanup job. Therefore, do not rely on expired records disappearing immediately to drive business logic. `findById()` should be used to determine whether a session is still valid.

Spring Session and its implementations can publish lifecycle events such as session creation, deletion, or expiration so the application can hook in additional processing. Event delivery mechanisms, latency, and reception guarantees depend on the repository type and configuration. Do not use expiration events as the sole mechanism to guarantee a critical business action runs exactly once; business logic needs its own guarantees for idempotency and resilience.

## 10. Concurrency and Limits of the Contract

`SessionRepository` provides individual operations, but the basic contract does not turn a read–modify–write sequence into an atomic transaction. For example, two concurrent requests both read `cartItemCount = 2`. Request A increments it to 3 and request B increments it to 3. If both save the full state, the final result may be 3 instead of 4. This is a lost update scenario.

```mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Request B
    A->>R: findById (count = 2)
    B->>R: findById (count = 2)
    A->>A: Increment to 3
    B->>B: Increment to 3
    A->>R: save (count = 3)
    B->>R: save (count = 3)
    Note over R: Final value may be 3
```

If business requirements cannot tolerate lost updates, consider atomic operations in the data store, locking or versioning appropriate to the implementation, or moving highly contended data into a business storage model with explicit transactions. Do not assume that using Redis or JDBC automatically solves all race conditions.

Operational failures also need to be handled at the proper layer:

- **Store unreachable:** `findById`, `save`, or `deleteById` operations may fail. Configure timeouts, connection pools, error observability, and bounded retry policies; retrying write operations requires considering idempotency.
- **Session not found:** may result from an invalid ID, stale cookie, expired session, deleted data, or an instance using a different namespace. Do not treat this by default as a system error.
- **Unable to decode attribute:** check the serializer, changed classes, and compatibility across concurrently running application versions.
- **Session data too large:** reduce the number and size of attributes, and avoid storing large object graphs that increase latency and memory overhead.
- **Concurrent updates:** inspect how the implementation persists changes and design data-protection mechanisms if the business domain requires strong consistency.

## 11. Synchronous Repository and Reactive Repository

`SessionRepository` has a synchronous API suited for Servlet integration. When using Spring WebFlux, Spring Session provides a separate contract, `ReactiveSessionRepository`, whose operations return reactive types:

```java
public interface ReactiveSessionRepository<S extends Session> {
    Mono<S> createSession();

    Mono<Void> save(S session);

    Mono<S> findById(String id);

    Mono<Void> deleteById(String id);
}
```

The operations have corresponding meanings: create, save, find, and delete a session. However, the return types differ because repository access must remain within the reactive pipeline. Do not call synchronous APIs or `block()` on a WebFlux request thread just to reuse `SessionRepository`; doing so can block threads and degrade concurrency.

In WebFlux, `WebSessionStore` integrates `WebSession` with the reactive repository. With Servlets, `SessionRepositoryFilter` integrates `HttpSession` with the synchronous repository. The two models have different adapters and APIs, even though both aim for shared session storage.

## 12. Testing the Contract and Real Behavior

When testing a repository or Spring Session configuration, test all four operations and the lifecycle across multiple requests:

1. Call `createSession()`, set an attribute, and persist with `save()`.
2. Call `findById()` with the created ID, verifying the session exists and the attribute has the expected value.
3. Update the attribute, call `save()` again, and read it back to verify the change was persisted.
4. Call `deleteById()`, then verify `findById()` no longer returns a valid session.
5. Test inactivity expiration: after the session expires, the application no longer treats stale data as a valid session.
6. In a multi-instance setup, create or update a session via instance A, then read it via instance B using the same session ID.
7. Send two concurrent update requests to determine implementation behavior and verify protection mechanisms if required by the business domain.

A test using only a mock repository can verify that a controller calls the right methods, but it does not prove that Redis or JDBC stores and restores data correctly. Include integration tests against the actual data store used in deployment, especially for TTL, serialization, session deletion, and data sharing across instances.

## 13. Choosing the Right Operation

When reading or designing Spring Session code, determine the current state of the session before choosing a method:

- No session exists yet and a working session needs to start: call `createSession()`, set the required attributes, then call `save()`.
- A session ID already exists and data needs to be restored: call `findById()` and handle the `null` return case.
- Session data or metadata has changed: call `save()` according to the flush policy of the integration in use.
- The session needs to be revoked: call `deleteById()`; with Servlets, this is typically done through `HttpSession.invalidate()`.

`SessionRepository` provides a stable boundary between the `Session` model and the data store. Understanding the create, find, save, and delete contract helps applications use Redis or JDBC while keeping business logic independent of infrastructure. When operating across multiple instances, solution quality also depends on ID and cookie configuration, TTL, serializer choice, concurrency handling, error observability, and integration tests against the exact deployed repository.
