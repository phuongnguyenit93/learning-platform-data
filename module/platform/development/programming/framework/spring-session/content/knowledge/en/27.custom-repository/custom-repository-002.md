# Implementing the SessionRepository Contract and Session Object Lifecycle

Spring Session separates the HTTP session lifecycle from a single server's memory. Instead of letting the servlet container hold `HttpSession` in a single instance's RAM, an application can use a `SessionRepository` to create, find, save, and delete `Session` objects in Redis, JDBC, or a custom store. When multiple instances share the repository, requests on one node can resume sessions created on another.

To implement a repository correctly, you must understand two distinct contracts: `Session` describes the state and operations on a session; `SessionRepository` defines how that session is created and persisted. The repository must also preserve invariants around IDs, lifetime, attributes, serialization, deletion, and concurrent updates. Simply implementing the four methods while ignoring these invariants can cause sessions to outlive their expiration, be overwritten, fail to be revoked, or become incompatible across nodes.

This guide follows the full lifecycle of a Servlet session: creating the object, reading attributes, updating metadata, saving before response commit, changing the ID, expiration, invalidation, and deleting data. It then analyzes how to design a custom repository, test the contract, and operate it in a multi-instance cluster.

## 1. Roles of Session and SessionRepository

`Session` is the abstraction representing a user session. It contains an identifier, lifecycle metadata, and application attributes. `SessionRepository` is the abstraction responsible for persisting and retrieving `Session`.

The core synchronous contract has the form:

~~~java
public interface SessionRepository<S extends Session> {

    S createSession();

    void save(S session);

    S findById(String id);

    void deleteById(String id);
}
~~~

The methods have the following meanings:

| Method | Responsibility | What to Understand |
|---|---|---|
| createSession | Creates a new Session object | Typically returns an object not yet durably persisted |
| save | Persists Session state | Creates or updates the record, metadata, and TTL |
| findById | Finds Session by ID | Returns null if it does not exist or has expired |
| deleteById | Deletes Session by ID | Deletes session data; repeated calls should be safe |

The `SessionRepository` contract does not itself dictate Redis keys, SQL tables, serializers, or event emission. Those are the responsibilities of the implementation and surrounding integration layer.

In Servlet applications, `SessionRepository` is typically used through `SessionRepositoryFilter`. This filter wraps `HttpServletRequest`/`HttpServletResponse` to map the Servlet `HttpSession` API onto Spring Session's `Session`. Controllers and Spring Security can keep using `HttpSession`, while the filter forwards operations to the repository.

Component diagram:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[SessionRepositoryFilter]
    B --> C[HttpSession wrapper]
    C --> D[Session object]
    D --> E[SessionRepository]
    E --> F[(Redis / JDBC / custom store)]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> G[Save before response commit]
    G --> H[SessionIdResolver writes cookie]
~~~

Separating the abstraction frees the application from depending on a specific server. However, all nodes in the same cluster must share a consistent understanding of session IDs, attributes, serializers, timeouts, and schemas.

## 2. Contract of the Session Object

`Session` represents the data and metadata of a session. Common operations in the `Session` API include:

~~~java
public interface Session {

    String getId();

    void changeSessionId();

    Instant getCreationTime();

    Instant getLastAccessedTime();

    void setLastAccessedTime(Instant lastAccessedTime);

    Duration getMaxInactiveInterval();

    void setMaxInactiveInterval(Duration interval);

    Set<String> getAttributeNames();

    <T> T getAttribute(String attributeName);

    void setAttribute(String attributeName, Object attributeValue);

    void removeAttribute(String attributeName);
}
~~~

The methods above represent the conceptual contract shape; verify against the exact package and Spring Session version in your project when compiling an implementation.

`Session` holds two categories of state:

- **Lifecycle metadata:** ID, creation time, last accessed time, and max inactive interval.
- **Attributes:** data stored by the application or framework, such as locale, cart ID, wizard state, or `SecurityContext`.

Do not mix long-lived business data into sessions. Sessions are suited for short-term interactive state. Orders, balances, inventory, or data requiring transactions should be stored in a business store, with the session keeping only reference IDs if needed.

## 3. Creating a Session: a New Object Does Not Mean Durable Data

`createSession()` is responsible for creating a valid `Session` object. Typically, it sets:

- A new ID with high unpredictability.
- `creationTime` to the creation timestamp.
- Initial `lastAccessedTime`.
- Default `maxInactiveInterval` per configuration.
- An initially empty attribute set.

Creating the object and saving the object are two separate steps. An implementation may return a `Session` from `createSession()` first and only write data when `save(session)` is called. This aligns with the request lifecycle: a request can create a session, add multiple attributes, and save once when the response is about to commit.

Example using the Servlet API:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute("app.locale", "en-US");
session.setAttribute("app.cartId", cartId);
~~~

Calling `getSession(true)` requests a session if none exists. In Spring Session, the wrapper creates a `Session` object via the repository. Attributes are set on that object and will be persisted according to the filter's commit/flush policy.

Conversely:

~~~java
HttpSession existing = request.getSession(false);

if (existing == null) {
    // Request has no current session; do not create a new session.
}
~~~

`getSession(false)` must not create a session. This is essential for endpoints that only want to check login status or handle requests that do not require a session.

### IDs Must Be Secure

A session ID is a bearer credential. Anyone possessing a valid ID can attempt to resume the corresponding session. Therefore:

- Use an appropriate cryptographically secure random generator.
- Do not use user IDs, emails, timestamps, or sequential counters as session IDs.
- Do not generate IDs manually in controllers.
- Check for collisions before accepting a new ID if the storage design requires it.
- Do not write real IDs to logs, metrics, or URLs.
- Support changing the ID after authentication for session fixation protection.

Do not use a predictable ID just because session data is stored in Redis/JDBC. Protecting the repository does not substitute for ID entropy.

## 4. Request Lifecycle Through SessionRepositoryFilter

In Servlet applications, `SessionRepositoryFilter` coordinates the translation between `HttpSession` and `SessionRepository`. Typical lifecycle:

1. The resolver reads the session ID from the request cookie or header.
2. The filter uses the repository to look up the session by ID when needed.
3. If the session does not exist or has expired, the request has no valid session.
4. When code calls `getSession(true)`, the filter asks the repository to create a new `Session`.
5. Controllers, services, and Spring Security read/write attributes through the `HttpSession` wrapper.
6. Before the response commits, the filter saves the modified session according to its policy.
7. The resolver writes the session ID to the response cookie/header when needed.
8. The next request sends that ID to reload the session from the repository.

This flow explains why you should not write cookies manually in controllers. The repository manages data; the resolver manages how the ID crosses the HTTP boundary; the filter connects both parts to the Servlet API.

If the application manually registers filters or uses custom configuration, ensure `SessionRepositoryFilter` runs in the right position before filters that require `HttpSession`, especially Spring Security. Standard Spring Boot/Spring Session setups usually handle this registration; custom registrations must verify the actual ordering.

## 5. findById: Distinguishing Non-Existence from Data Store Errors

`findById(String id)` looks up a session by ID. Under the synchronous contract, the absence of a session is normally represented by returning `null`.

Cases to distinguish:

| Situation | Appropriate Outcome |
|---|---|
| ID never existed | null |
| Session was deleted | null |
| Session logically expired | null |
| Redis/database timeout | Throw appropriate error |
| Insufficient permission to access store | Throw appropriate error |
| Payload cannot be deserialized | Report data/serialization error; do not treat as normal miss |

Do not catch every exception and return `null`. If Redis loses connectivity and the repository returns `null`, the application may mistakenly think the user is not logged in, create a new session, or cause incorrect security behavior. Infrastructure errors must remain separately observable.

`findById` must also ensure returned data does not allow a request to directly mutate an object shared in a global cache. Typically, the repository deserializes or creates an independent `Session` copy for the request. Sharing the same mutable `Session` instance across multiple requests can cause race conditions and leak unsaved changes.

## 6. save: Writing State and Renewing Lifetime

`save(Session session)` must persist all state that the implementation commits to supporting. Depending on storage design, this operation may include:

- Writing the ID and metadata.
- Writing session attributes.
- Serializing attribute values.
- Setting or renewing the TTL.
- Updating indexes or auxiliary data.
- Handling a changed ID.
- Cleaning up old keys when needed.

An important point: `save` does not only write application attributes. Metadata such as `lastAccessedTime` and `maxInactiveInterval` determine how long the session remains valid.

Idle expiration is conceptually computed as:

~~~text
expiresAt = lastAccessedTime + maxInactiveInterval
remainingTtl = expiresAt - currentTime
~~~

When a session is accessed according to application policy, `lastAccessedTime` may be updated. On save, the repository must calculate the appropriate TTL from the access time and max inactive interval. If data is written without refreshing the TTL, active users can still expire prematurely. If no TTL is set, sessions may linger far too long.

Do not use session creation time for idle expiration. Creation time and last accessed time have different meanings. If the application needs an absolute timeout, that is a separate limit: continuous activity must not extend a session beyond a maximum lifetime.

## 7. Time Metadata and Expiration Rules

A session typically holds three critical time values:

| Metadata | Meaning |
|---|---|
| creationTime | Timestamp when the session was created |
| lastAccessedTime | Timestamp of the most recent access counted as activity |
| maxInactiveInterval | Maximum period of inactivity |

The repository needs a consistent time source. In multi-node systems, server clocks should be synchronized; if nodes drift significantly, sessions may expire early or late depending on which node handles the request.

During `findById`, the implementation must check logical expiration even if storage has not yet physically purged the key/row. Redis TTL or JDBC cleanup jobs are data cleanup mechanisms; they should not be the sole condition determining access validity.

If a session is expired:
- Do not return that session as valid.
- Do not renew the TTL just because the key is still present.
- Optionally delete expired data if the implementation supports it.
- Emit an expiration event if the repository integrates an event mechanism.
- Let requests requiring authentication route to re-authentication.

Do not confuse session expiration with the browser deleting a cookie. A cookie that still exists while the session has expired must still be rejected. Conversely, a browser may delete a cookie while server-side session data remains until TTL or cleanup.

## 8. Session Attributes: Setting, Reading, and Removing

Attributes are manipulated via the `Session` API:

~~~java
session.setAttribute("app.locale", "en-US");

String locale = session.getAttribute("app.locale");

session.removeAttribute("app.locale");
~~~

Attribute names should be namespaced to avoid collisions between application modules and frameworks. Avoid overly generic names like `data`, `user`, or `state`.

Guidelines:

- A `null` value is generally treated as removing the attribute; use `removeAttribute` to express intent clearly.
- `getAttributeNames` should reflect currently present attributes.
- Do not return a collection of attribute names that can directly mutate the internal structure of `Session`.
- Do not store `HttpServletRequest`, `HttpServletResponse`, threads, connections, or resources that do not serialize stably.
- Do not store oversized object graphs or ORM entities/proxies.
- Do not assume the repository automatically detects deep mutations inside mutable objects.

If you retrieve a `List` from the session and add elements in place, the repository might not detect a new attribute assignment depending on `SaveMode`. Prefer immutable objects or call `setAttribute` after creating a new value. Check the actual `SaveMode` of the repository in use.

## 9. Changing the Session ID

`changeSessionId()` changes the identifier of an existing session. This is a critical operation after login to mitigate session fixation, or whenever security policy requires ID rotation.

When the ID changes, the system must guarantee:

- The new ID is generated securely.
- The session retains valid attributes and required metadata.
- The old ID is no longer accepted to access the session.
- The repository transfers data from the old identifier to the new one consistently.
- The resolver sends the new ID to the client.
- Subsequent logout and cleanup use the current ID.

Changing the ID is not creating an entirely new business session. It typically keeps session contents while swapping the identifier. However, details of key migration and persistence depend on repository/filter integration. Custom implementations must check the contract of the Spring Session version and test deletion of the old ID.

Example in Spring Security:

~~~java
http.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.changeSessionId())
);
~~~

Do not assign a new ID manually using a UUID in a controller. Use the session and security framework mechanisms so the resolver, repository, and response cookie remain synchronized.

## 10. deleteById and Invalidation

`deleteById(String id)` deletes the session from the data store. In the Servlet API, this operation is commonly invoked via `HttpSession.invalidate()`.

Deletion must handle all data belonging to the session:

- Session record or hash.
- Attribute payload.
- Expiration metadata/keys if stored separately.
- Principal/session indexes if managed by the repository.
- Related copies or caches if any exist.
- Auxiliary mappings serving WebSockets or session management if owned by the implementation.

Delete should be idempotent: calling it with a nonexistent ID or calling it repeatedly must not break the repository. However, idempotent does not mean ignoring connection errors; if the data store is unreachable, failures must be detected and reported.

Invalidation carries security significance: the current request must not continue using the session as if it were still valid. Subsequent accesses to an invalidated session must follow Servlet wrapper behavior, typically signaling that the session is no longer valid. The browser-side cookie must also be cleared by the resolver on the response.

Do not only delete the cookie while leaving the session in Redis/JDBC. A stolen copy of the cookie can still grant access if the server-side record remains valid.

## 11. Persist Before Issuing the Session ID

A serious bug is issuing a session ID to the browser before the session data has been successfully saved. When the browser sends that ID on the next request, the repository may fail to find the session.

Conceptual safe flow:

1. Request creates `Session`.
2. Application sets attributes.
3. Filter calls `save` according to the response lifecycle.
4. Repository confirms the save operation completed.
5. Resolver writes the session ID to the response.
6. Response is sent to the browser.

If `save` fails, do not return a new cookie pointing to an unsaved session. The error must propagate through response completion so the system handles and records it properly.

With `FlushMode.ON_SAVE`, changes are typically written when the session is saved at the end of the request. With immediate flush mode, operations may be pushed to the store earlier. Regardless of mode, the repository must ensure consistent semantics between stored data and the issued ID.

## 12. Designing a Custom Repository

Before implementing your own, examine Spring Session's built-in repositories. Redis and JDBC repositories already handle many details such as serialization, expiration, indexing, and filter integration. A custom repository is appropriate when storage or semantic requirements cannot be met by built-in implementations.

A minimal design must specify:

1. Concrete `Session` type.
2. ID generation method.
3. How attributes are serialized/deserialized.
4. Storage structure for metadata and attributes.
5. Idle expiration and TTL rules.
6. Behavior on session ID change.
7. How auxiliary data is deleted.
8. Concurrent update policy.
9. Storage and serialization error handling.
10. Compatibility across multiple instances and multiple application versions.

Do not start from "how do I store an object in Redis?"—start from the invariants of the `SessionRepository` contract. Storage is merely an implementation detail fulfilling those invariants.

### Pseudocode for the Repository Algorithm

This is pseudocode illustrating the flow, not a directly compilable class:

~~~text
createSession():
    id = secureRandomSessionId()
    now = clock.instant()
    return new Session(id, creationTime=now,
                       lastAccessedTime=now,
                       maxInactiveInterval=defaultInterval)

save(session):
    validateSessionId(session.id)
    snapshot = copyAndSerialize(session)
    ttl = calculateRemainingIdleTtl(session, clock.instant())
    atomicallyWrite(snapshot, ttl)

findById(id):
    stored = storage.read(id)
    if stored is absent:
        return null
    session = deserialize(stored)
    if isExpired(session, clock.instant()):
        deleteExpiredData(id)
        return null
    return detachedSessionCopy(session)

deleteById(id):
    atomicallyDeleteSessionAndIndexes(id)
~~~

The key point is that the repository returns an independent `Session`, without exposing mutable objects held in an internal cache. TTL and logical expiration are checked consistently. Deleting primary and auxiliary data requires an atomic or explicit reconciliation strategy.

## 13. Protecting Stored Data Integrity

If the repository uses Redis, metadata and attributes can be stored in a hash or split across keys. If using JDBC, a session table and an attributes table can be used. Whichever structure is chosen, ensure:

- ID is a unique key.
- Stored attribute names do not collide.
- Metadata is serialized with a stable schema.
- Payloads are validated for size and type.
- TTL is not negative outside defined policy.
- Deleting a session does not leave orphaned indexes indefinitely.
- Partial writes do not leave a session in a half-valid state.
- The serializer does not deserialize arbitrary untrusted classes.
- Credentials and sensitive attributes are protected in storage, backups, and logs.

If a session spans multiple Redis keys, related write/delete commands may require a Lua script or transaction to avoid half-finished state. If using JDBC, transactions must span the session record and related attribute operations when consistency requires it.

Do not assume multiple consecutive Redis commands form a transaction. Likewise, do not assume two separate JDBC operations automatically execute in the same transaction without an appropriate transaction manager.

## 14. Concurrent Updates and Lost Updates

Two requests may load the same session, each modifying a different attribute or the same attribute, and save at different times.

Example:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Request B
    A->>R: findById(id) -> snapshot S1
    B->>R: findById(id) -> snapshot S1
    A->>A: update locale
    B->>B: update cart from S1
    A->>R: save(S2)
    B->>R: save(S3 based on S1)
    Note over R: B may overwrite A's change
~~~

`SessionRepository` does not automatically provide optimistic locking for all implementations. Using `ConcurrentHashMap` or `synchronized` inside one JVM does not solve concurrent writes across multiple processes.

Options:

- Accept last-write-wins if attributes are UI-oriented and business rules allow it.
- Use versioning and compare-and-set when stale snapshots must be detected.
- Use data-store transactions/atomic updates.
- Move critical business data out of the session.
- Keep sessions small so fewer requests contend over a large snapshot.
- Use immutable objects and explicit attribute replacement.

If losing updates is unacceptable, you must define a conflict policy. Atomicity cannot be inferred merely from the repository having a `save` method.

## 15. Serialization and Version Compatibility

Sessions often outlive a single request and can span multiple deployments. Payloads must therefore be compatible across running application versions.

When designing a serializer:

- Prefer small, stable DTOs.
- Include a schema version if payloads may evolve.
- Provide safe defaults for new fields that genuinely have business defaults.
- Do not arbitrarily rename packages/classes if using Java serialization.
- Do not store ORM proxies or runtime resources.
- Test payloads written by old versions using the new version.
- During rolling deployments, also test the reverse direction while old nodes still serve traffic.
- Do not catch deserialization errors and treat the session as empty without an explicit policy.

If `SecurityContext` data becomes unreadable, never recover permissions by guessing. Invalidate the session and require re-authentication according to security policy.

## 16. Events and Lifecycle Integration

The basic `SessionRepository` interface only defines create, save, find, and delete. It does not guarantee that every repository emits the same kinds of events. Spring Session and specific implementations may integrate create, delete, or expiration events using their own mechanisms.

If the application needs auditing or closing WebSockets when a session is revoked, specify clearly:

- Which event is emitted on `deleteById`.
- Whether an expiration event is emitted when TTL expires.
- Whether events are delivered to all application instances.
- Whether listeners handle duplicate delivery safely.
- How events lost when a subscriber disconnects are recovered.
- Whether events contain session IDs or sensitive data requiring redaction.

Do not use events as the sole durable source of truth. Repository state is the source of truth for whether a session still exists and is valid. Events are typically signals for auxiliary components to perform cleanup.

## 17. Integrating a Custom Repository into a Servlet Application

Spring Session provides `@EnableSpringHttpSession` to enable `HttpSession` integration backed by an application-provided `SessionRepository`. Conceptual configuration:

~~~java
@Configuration
@EnableSpringHttpSession
public class CustomSessionConfiguration {

    @Bean
    SessionRepository<MapSession> sessionRepository() {
        return new CustomSessionRepository();
    }
}
~~~

`CustomSessionRepository` here is an application implementation, not a built-in class. The `Session` type can be `MapSession` or a custom implementation tailored to the storage backend.

After registering, verify:

- The intended `SessionRepository` bean is selected.
- `SessionRepositoryFilter` is registered.
- The filter runs before components that require `HttpSession`.
- The session ID resolver uses the expected cookie/header contract.
- `SecurityContext` is saved and loaded through the intended session.
- Response commit saves the session before issuing the ID.
- Logout invalidates stored data and clears the cookie.
- All nodes use the same repository contract.

If using Spring Boot starters for Redis/JDBC, auto-configuration may already create a repository. When supplying your own bean or enabling custom configuration, avoid accidentally creating two repositories/filters both managing sessions.

## 18. Synchronous SessionRepository and ReactiveSessionRepository

`SessionRepository` is a synchronous contract suited for traditional Servlet integration. In WebFlux, storage operations must remain reactive to avoid blocking the event loop. Spring Session provides `ReactiveSessionRepository` with methods returning the corresponding `Publisher`/`Mono`.

Do not implement a `SessionRepository` calling blocking Redis/JDBC and call it from WebFlux as if wrapping the result in `Mono` makes it non-blocking. That still blocks threads.

Selection rules:

| Environment | Appropriate Contract |
|---|---|
| Spring MVC / Servlet | SessionRepository |
| WebFlux | ReactiveSessionRepository |
| Integrating legacy synchronous storage in WebFlux | Only use a bounded `boundedElastic` bridge when no reactive option exists; understand the blocking cost |

Do not call `block()` on the event loop. If a custom reactive repository is needed, design it from the ground up with a reactive client and propagate errors/cancellation through the pipeline.

## 19. Testing the SessionRepository Contract

Unit tests should verify each method, while integration tests must verify the entire lifecycle through the filter and real storage.

| Test Case | Operation | Expected Result |
|---|---|---|
| Create session | createSession | Valid ID, properly initialized metadata |
| Unsaved | createSession then findById | Do not assume session is already persisted |
| Save new | setAttribute then save | findById reads back the value |
| Update | Modify metadata/attribute then save | Updated values are stored |
| Delete | deleteById then findById | No session returned |
| Repeated delete | deleteById multiple times | Does not corrupt repository |
| Missing ID | findById | Returns null |
| Expiration | Set short interval and wait/control clock | findById rejects expired session |
| Renew TTL | Update lastAccessedTime then save | Expiration time is recalculated |
| ID rotation | changeSessionId and save per integration | New ID works, old ID is rejected |
| Null/remove attribute | setAttribute null or removeAttribute | Attribute is no longer present |
| Serialization error | Invalid payload | Error clearly reported, not turned into a miss |
| Storage outage | Disconnect Redis/JDBC | Infrastructure error distinguished from null |
| Two concurrent requests | Concurrent updates to same session | Conflict behavior matches policy |
| Multi-node | Node A saves, Node B finds | Both observe committed data |

### Repository Test Example

~~~java
@Test
void savesAndLoadsSessionAttributes() {
    Session session = repository.createSession();

    session.setAttribute("app.locale", "en-US");
    session.setMaxInactiveInterval(Duration.ofMinutes(20));

    repository.save(session);

    Session loaded = repository.findById(session.getId());

    assertThat(loaded).isNotNull();
    assertThat(loaded.getAttribute("app.locale"))
            .isEqualTo("en-US");
    assertThat(loaded.getMaxInactiveInterval())
            .isEqualTo(Duration.ofMinutes(20));
}
~~~

This example illustrates the contract and should be adapted in generics/types/assertions to your specific implementation. When testing expiry, use a controllable `Clock` or test containers with short timeouts; avoid long sleeps and flaky timing.

### Testing Through SessionRepositoryFilter

Repository unit tests do not prove cookies and Servlet lifecycle integration work. Run integration tests with the actual filter:

1. Send a request that creates a session.
2. Verify the response issues a session cookie.
3. Send a follow-up request with that cookie.
4. Verify saved attributes are reloaded.
5. Send logout/invalidation.
6. Verify the repository no longer holds the session and the response deletes the cookie.
7. Resend the old cookie and verify it is no longer authenticated.

Do not print real cookies into test reports. Use dummy values and redaction.

## 20. Multi-Instance Testing and Deployment

A custom repository is only useful for horizontal scaling if multiple nodes read and write from a consistent shared data source.

A multi-node test should verify:

- Node A creates and saves a session.
- Node B finds the same ID.
- Node B updates an attribute and saves.
- Node A reads back the new value.
- Logout on any node invalidates the session across all nodes.
- TTL is observed consistently.
- Serializers and namespaces match.
- Node restarts do not lose sessions outside policy.
- Storage outages are reported clearly and not treated as session misses.

During rolling deployments, session payloads must remain compatible between old and new versions. Do not change serializers, principal classes, namespaces, or schemas in ways old nodes cannot read while they are still serving requests.

## 21. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Session created but next request cannot find it | createSession assumed to persist; save did not run or failed | Check filter commit and save |
| Users logged out early | TTL not refreshed from lastAccessedTime | Check metadata and TTL calculation |
| Sessions live forever | No TTL set or logical expiration not checked | Enforce expiry in repository and cleanup |
| Logout leaves old cookie usable | Only cleared cookie, did not delete record | Invalidate/delete server-side |
| Old ID still works after rotation | Repository did not delete/revoke old key | Check changeSessionId and key migration |
| Redis outage treated as unauthenticated | Exception swallowed and null returned | Distinguish not found from storage failure |
| Attributes lost under concurrent requests | Lost update from stale snapshot | Versioning/CAS or separate business data |
| One node reads fine, another fails | Inconsistent serializer/namespace/schema | Standardize config and cross-node tests |
| Session record exists but attributes missing | Non-atomic multi-key write or serialization failure | Transaction/script and reconciliation |
| Repository tests pass but HTTP fails | Filter/resolver/cookie not tested | Add Servlet integration tests |

## 22. Checklist Before Releasing a Custom SessionRepository

- Confirmed built-in repositories do not satisfy a concrete requirement.
- Fully implemented `createSession`, `save`, `findById`, and `deleteById`.
- Session IDs are generated securely and are unpredictable.
- Creation time, `lastAccessedTime`, and `maxInactiveInterval` have clear semantics.
- `findById` returns `null` for missing/expired sessions without swallowing storage errors.
- `save` writes metadata, attributes, and TTL consistently.
- Returned `Session` objects are detached, without unintentionally sharing mutable instances.
- `changeSessionId` renders the old ID unusable.
- `deleteById` cleans up primary data and secondary indexes.
- Logical expiration is checked even when physical cleanup is delayed.
- Serialization has a schema/version and compatibility policy.
- Concurrent updates have an explicit last-write-wins or conflict policy.
- Event lifecycles are defined per implementation, not assumed from the interface.
- Filter/resolver are registered in the correct order.
- Logout deletes the repository record and clears the cookie.
- Tests cover unit, filter integration, expiry, outage, concurrency, and cross-node scenarios.
- All instances share the same namespace, serializer, and timeout.
- Logs/metrics do not contain session IDs or sensitive data.

`SessionRepository` is a contract about session lifecycle and consistency, not just a wrapper around Redis or JDBC. `createSession` creates the object; `save` makes data durable; `findById` returns only valid sessions; `deleteById` revokes the session and related data. `Session` manages the ID, time metadata, and attributes through a unified API. Custom implementations must preserve those invariants across response commit, ID rotation, timeouts, logout, storage failures, and concurrent requests. Start with built-in repositories, build your own only for specific requirements, and test the contract across both the repository API and `SessionRepositoryFilter` on multiple instances.

## References

- [Spring Session — Core API](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session — SessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SessionRepository.html)
- [Spring Session — Session API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/Session.html)
- [Spring Session — SessionRepositoryFilter API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/SessionRepositoryFilter.html)
- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
