# Comparing Basic Redis Repository vs. Indexed Repository

Spring Session Data Redis provides repositories for storing `Session` objects in Redis. Two common choices are `RedisSessionRepository` and `RedisIndexedSessionRepository`. Both allow applications to store sessions outside JVM memory and look up sessions by ID. The key difference is that the indexed repository maintains secondary indexes—especially a principal index—to find sessions belonging to a user and support related lifecycle management features.

If an application only needs to restore sessions from a cookie/session ID, the basic repository usually offers a simpler model. If it needs to find all sessions of a principal, control multiple login sessions, or use features relying on `FindByIndexNameSessionRepository` and session events, the indexed repository is more suitable. Indexing provides additional query capabilities but also increases data volume, write operations, Redis configuration requirements, and operational overhead.

## 1. Two Repositories Serving Different Needs

| Criterion | `RedisSessionRepository` | `RedisIndexedSessionRepository` |
|---|---|---|
| Stores sessions in Redis | Yes | Yes |
| Finds session by ID | Yes | Yes |
| Finds sessions by principal | Does not provide a principal index | Yes, via index |
| Primary contract | `SessionRepository` | `FindByIndexNameSessionRepository` alongside session contract |
| Secondary metadata | Less, focused on session | Additional indexes and metadata for lookup/lifecycle |
| Write cost and storage footprint | Typically lower due to fewer secondary structures | Higher due to maintaining indexes and metadata |
| Best suited for | Session lookup by ID | Managing multiple sessions by principal and indexed use cases |

Class names, how auto-configuration chooses an implementation, and certain APIs may vary by Spring Session/Spring Boot version. Inspect the running dependency and actual `SessionRepository` bean. Do not infer which repository is used solely from the presence of a Redis dependency.

## 2. Common Ground: Sessions Still Live Outside the JVM

Both repositories store session data in Redis. When a request carries a valid session ID:
1. The Spring Session filter or WebSession integration resolves the ID.
2. The repository looks up session data in Redis.
3. The session is restored so the application can read/write attributes.
4. Changes are saved according to the flush/save mode.
5. Another request, even to a different instance, can read the session from the same Redis namespace.

This allows multiple instances to share sessions without needing sticky sessions to keep state in one node's heap. However, the repository does not automatically make read-modify-write operations an atomic business transaction.

Both options require consistent cookie/session ID configuration, namespace, serializer, timeout, and Redis connectivity across instances.

## 3. RedisSessionRepository: ID-Based Lookup Model

`RedisSessionRepository` is the basic choice when the application only needs to store and look up sessions by ID. It implements `SessionRepository`, so its core operations are:
- `createSession()` to create a new session.
- `save(session)` to persist changes.
- `findById(id)` to look up a session.
- `deleteById(id)` to delete a session.

The repository does not provide a principal secondary index like `RedisIndexedSessionRepository`. When the application has a session ID, it can find that session. However, given a username/principal, the basic repository has no dedicated index structure to list all sessions for that user.

Example using the basic contract:

```java
Session session = sessionRepository.findById(sessionId);

if (session != null) {
    session.setAttribute("lastSection", "billing");
    sessionRepository.save(session);
}
```

The example above illustrates the synchronous `SessionRepository` API. In a Servlet app, normal operations can go through `HttpSession` and the Spring Session filter; there is no need to call the repository directly in controllers. For reactive WebFlux, use the corresponding `ReactiveSessionRepository` instead of the synchronous API.

## 4. RedisIndexedSessionRepository: Adding Indexed Lookup

`RedisIndexedSessionRepository` adds the ability to look up sessions by index. It implements `FindByIndexNameSessionRepository`, allowing lookups by an index name and index value.

The most commonly used index is the principal name. An application can retrieve all sessions associated with a user, for instance to:
- Display a list of logged-in devices/sessions.
- Limit concurrent sessions.
- Revoke all sessions of a user.
- Power a session administration screen.
- Investigate login and logout issues.

Example:

```java
Map<String, ? extends Session> sessions =
        indexedRepository.findByPrincipalName("user-42");

sessions.forEach((sessionId, session) ->
        logSessionSummary(sessionId, session));
```

The returned `Map` maps session IDs to sessions. Do not log raw session IDs or sensitive attributes when building admin/audit screens; display only filtered information that the caller is authorized to view.

## 5. How Does the Principal Index Work?

The indexed repository needs to know which principal owns a session. With Spring Security, `PrincipalNameIndexResolver` can extract the principal name from the `SecurityContext` stored in the session.

General flow:
1. The user authenticates.
2. `SecurityContext` containing `Authentication` is saved into the session.
3. The index resolver reads the principal name.
4. The repository updates the principal → session ID relationship.
5. When the session is deleted, expires, or the principal index changes, the repository must update/remove related metadata.
6. Queries by principal use the index to find session IDs and restore sessions.

The index is not standalone authentication data. The session record remains the authoritative data checked to determine whether the session still exists and is valid.

## 6. Using FindByIndexNameSessionRepository

The contract allows querying by index name and index value:

```java
Map<String, ? extends Session> sessions =
        repository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName);
```

For principal names, you can use the convenience method `findByPrincipalName` if the implementation exposes it through the corresponding contract:

```java
Map<String, ? extends Session> sessions =
        repository.findByPrincipalName(principalName);
```

Inject the proper indexed repository bean or `FindByIndexNameSessionRepository` interface in application configuration. If only `SessionRepository` is injected, code calling principal lookup will not have this method and should not cast arbitrarily.

## 7. Configuring the Principal Index Resolver

When an application uses Spring Security with a standard `SecurityContext` structure, `PrincipalNameIndexResolver` is usually the right choice. If the principal is stored in a custom structure, configure a resolver that knows how to extract the principal.

Skeleton example:

```java
@Bean
IndexResolver<Session> sessionIndexResolver() {
    return new PrincipalNameIndexResolver<>();
}
```

How the resolver is registered depends on repository configuration and Spring Session version. Some configurations allow passing `IndexResolver` directly into the indexed repository or a customizer. Use the extension point of the current version and avoid creating a second repository solely to swap the resolver.

If the principal is not resolved, sessions may still be saved and found by ID normally while not appearing in `findByPrincipalName` results. This is an index configuration issue, not necessarily a session save failure.

## 8. Custom Principals and Custom Indexes

An application may use a principal not based on a standard `SecurityContext`, such as API key authentication, tenant identity, or a principal from a legacy system. In that case, you can:
- Write a custom `IndexResolver<Session>`.
- Store a stable index attribute in the session.
- Normalize the principal name before indexing.
- Use multiple indexes if the use case requires it and the implementation supports it.

Do not use mutable emails or display names as index keys if the application has an immutable subject ID. Index values should be stable, contain no secrets, and avoid exposing personal data in Redis keys.

If the principal name changes, ensure the old index is removed and the new index is created. Test both principal attribute changes and session lifecycle.

## 9. What Overhead Do Secondary Indexes Add?

An indexed repository maintains more data than a basic session record. Depending on the version and enabled features, there may be:
- A principal index holding session IDs per user.
- Per-session metadata to identify which indexes must be removed.
- Expiration tracking keys.
- Structures supporting detection of session deletion/expiration.
- Event subscriptions and cleanup processing.

This increases:
- The number of Redis commands on session create, update, and delete.
- Redis memory consumption.
- Complexity of the serializer/index resolver.
- Cleanup and reconciliation work.
- Keyspace notification requirements.
- Scenarios to test during failover or event loss.

Actual overhead depends on session count, index count, update frequency, save mode, and repository version. Benchmark with realistic workloads rather than assuming the indexed repository is always noticeably slow or always negligible.

## 10. Redis Keyspace Notifications and Session Events

`RedisIndexedSessionRepository` uses Redis keyspace notifications to detect deleted or expired sessions and handle index/lifecycle events. Redis typically needs the appropriate notification flags enabled, for example:

```text
notify-keyspace-events Egx
```

`E` enables keyevent notifications; `g` covers generic commands; `x` covers expired events. Exact configuration must follow Spring Session documentation and your Redis version/topology.

Related Spring Session events may include:
- `SessionDeletedEvent` when a session is deleted.
- `SessionExpiredEvent` when a session expires.
- `SessionDestroyedEvent` as the related abstraction/supertype for lifecycle destruction.

Events help clean up indexes and let the application react to lifecycle changes, such as closing related WebSockets. Do not treat Redis Pub/Sub/keyspace notifications as a durable audit log; events can be lost when subscribers are inactive.

## 11. Does the Basic Repository Have Adequate Session Expiration?

Distinguish three concerns:
1. The repository does not return expired sessions.
2. Redis keys have a TTL so data is reclaimed physically.
3. The application receives events to clean up indexes/auxiliary resources.

The two repositories may have different expiration/event semantics depending on implementation/version. Do not assume the basic repository emits the exact same `SessionDestroyedEvent` types or maintains the same expiration indexes as the indexed repository.

If the application needs listeners to close WebSockets or needs principal indexes cleaned up upon expiration, confirm the implementation supports those events and configure Redis notifications accordingly. Test repository behavior on your exact version rather than relying on class names.

Even if cleanup events are delayed, requests must never treat an expired session as valid simply because the physical key has not yet been deleted. Session validity must be determined by the repository based on timeout.

## 12. Redis Namespaces and Application Isolation

Each application or environment should have its own namespace unless intentionally sharing sessions. Spring Boot example:

```yaml
spring:
  session:
    redis:
      namespace: portal:sessions
```

An admin application can use a different namespace:

```yaml
spring:
  session:
    redis:
      namespace: admin:sessions
```

Namespaces prevent key collisions and logically separate data. They do not create a security boundary by themselves if the same Redis credential has read/write access to all keys. Use ACL key patterns and separate credentials when real isolation is required.

If two instances of the same application must share sessions, all must share the same namespace, cookie resolver, serializer, and timeout. If two applications must not share sessions, namespaces and cookies must be clearly separated.

## 13. Repository Configuration: Verifying the Actual Bean

Spring Boot auto-configuration and annotation-based configuration may choose a repository based on version and properties. Some versions provide a dedicated indexed configuration such as `@EnableRedisIndexedHttpSession`; other versions or setups may register an indexed repository via auto-configuration.

Principles:
- Do not mix multiple annotations enabling Redis HTTP sessions at the same time.
- Do not declare an extra repository manually if auto-configuration already creates one.
- Inspect the `SessionRepository` bean and its concrete class at startup.
- If principal lookup is required, confirm the bean implements `FindByIndexNameSessionRepository`.
- Verify the Redis namespace and `RedisSerializer`.
- Keep configuration synchronized across all application instances.

You can write a startup assertion or integration test to verify the repository type. This helps catch when a dependency change or Boot property accidentally switches from indexed to basic repository.

## 14. Concurrent Session Control Depends on Principal Lookup

Spring Security can use `SessionRegistry` to manage sessions per principal. When Spring Session is used with an indexed repository, `SpringSessionBackedSessionRegistry` can connect the registry to `FindByIndexNameSessionRepository`.

This supports:
- Finding active sessions of a principal.
- Limiting concurrent sessions.
- Marking or revoking sessions by policy.
- Displaying a user's sessions.

If using the basic repository without a principal index, these use cases cannot be satisfied directly via principal lookup. You could build a custom index, but then the application assumes responsibility for synchronization, cleanup, and consistency.

Note: the principal index facilitates looking up sessions; it does not automatically make checking session count and creating a new session an atomic transaction. Two concurrent logins can still race if admission is not coordinated.

## 15. Revoking Sessions by Principal

With an indexed repository, the application can look up a principal's sessions and delete the ones to revoke:

```java
Map<String, ? extends Session> sessions =
        indexedRepository.findByPrincipalName(principalName);

sessions.keySet().forEach(indexedRepository::deleteById);
```

This is a simple example for an administrative flow. In production, you need to:
- Check caller permissions.
- Bound the number of sessions processed.
- Record audit events safely.
- Handle individual deletion errors and perform controlled retries.
- Never log raw session IDs.
- Verify new requests with old cookies are rejected.
- Consider races when a new session is created concurrently with revocation.

If you need to revoke all sessions including ones created while the loop is running, you need a coordinator/versioning or a stronger revocation mechanism than a one-shot index snapshot.

## 16. When to Choose the Basic RedisSessionRepository?

Choose the basic repository when:
- The application only needs to resolve sessions by ID from cookies.
- There is no need to find all sessions by principal.
- Concurrent-session control based on principal lookup is not used.
- No API lists sessions by username.
- Secondary indexes or indexed-only lifecycle behaviors are not needed.
- You want a simpler storage model with less auxiliary metadata.

A suitable example: a simple web application with multiple instances behind a load balancer, where sessions are only read via the session ID cookie and logout invalidates the current session.

Before choosing, confirm requirements around session events, expiration, WebSocket cleanup, and auditing. If those requirements depend on the indexed implementation, the basic repository may fall short.

## 17. When to Choose RedisIndexedSessionRepository?

Choose the indexed repository when:
- `findByPrincipalName` or `findByIndexNameAndIndexValue` is needed.
- Managing multiple sessions per user is required.
- Using Spring Security concurrent session control via `SpringSessionBackedSessionRegistry`.
- Listing/revoking sessions by principal is needed.
- Index/lifecycle events provided by this implementation are required.
- You are able to configure Redis keyspace notifications and operate the corresponding cleanup.

In return, you must manage the index resolver, principal consistency, Redis notifications, event loss, stale indexes, and metadata overhead. Do not pick indexed simply for having “more features”; choose it when the use case requires it.

## 18. Quick Decision Table

| Need | Basic repository | Indexed repository |
|---|---|---|
| Store sessions outside JVM | Yes | Yes |
| Restore by session ID | Yes | Yes |
| Lookup sessions by principal | No | Yes |
| List of logged-in devices | Must build separately | Supported via index |
| Principal-based concurrent session registry | Not directly | Can integrate |
| Revoke sessions by principal | Needs custom index/coordinator | Can query then delete |
| Redis metadata and operations | Fewer | More |
| Principal index cleanup | No built-in principal index | Yes |
| Event/notification configuration | Per implementation capability | Must verify and configure indexed lifecycle |
| Operations | Simpler | Needs monitoring of indexes/events/cleanup |

## 19. Testing the Contract of Both Repositories

You can write the same contract test for basic session operations:
1. Create a session.
2. Set an attribute.
3. Save.
4. Read back by ID.
5. Update.
6. Save again and read back.
7. Delete.
8. Confirm the session no longer exists.

Then add dedicated tests for the indexed repository:
- The session is indexed by principal.
- `findByPrincipalName` returns the right session ID.
- Once deleted, principal lookup no longer returns a valid session.
- Once expired, indexes are cleaned up per implementation semantics.
- When the principal changes, old/new indexes are handled properly.
- Redis keyspace notifications are configured.
- Event listeners receive expected events.

Basic repository tests should not assert principal lookup because that API is outside its contract. Conversely, indexed repository tests must verify the index is actually updated rather than only checking `findById`.

## 20. Integration Testing with Real Redis

Use Redis Testcontainers or an equivalent Redis test instance to test the real repository. Do not substitute `MapSessionRepository` and conclude Redis has been tested.

An indexed test should:
- Verify the repository bean is the indexed implementation.
- Create a session with `SecurityContext` or an appropriate index attribute.
- Save the session.
- Query by principal.
- Delete the session.
- Confirm principal lookup returns no valid session.
- Check event/expiration behavior with keyspace notifications.
- Clean up test data in an isolated namespace.

If you only create a session without attaching a principal or having a matching resolver, the principal index may not be populated. Tests must verify the fixture contains the exact data expected by the resolver.

## 21. Operating Redis Keyspace Notifications

The indexed repository may require appropriate notification flags to receive delete/expiration events. A common example:

```text
notify-keyspace-events Egx
```

In managed Redis environments, the application may lack `CONFIG SET` permissions. In that case, configure notifications at the infrastructure layer and use the corresponding Spring Session configuration, such as `ConfigureRedisAction.NO_OP`, if your version requires the application not to modify Redis config itself.

Do not grant broad `CONFIG` permissions to runtime users solely to enable notifications. Monitor subscription status, event processing, and stale index counts. If events are lost, scoped reconciliation is required.

With Redis Cluster, verify subscription behavior for your Spring Session/Spring Data Redis version; do not assume every node's events are broadcast to a subscriber connected to a single node.

## 22. Performance: Measure Instead of Guessing

Metrics to compare:
- Redis commands per request on create, save, and delete.
- Key count and average memory per session.
- p50/p95/p99 latency of `findById` and `save`.
- Latency of principal lookup.
- Session count in indexes and stale member count.
- Cleanup duration and event processing delay.
- Redis CPU/network under heavy session updates.
- Connection pool saturation.
- Serializer and repository error rates.

Benchmarks should use the same session count, payload, TTL, concurrency, and hardware. For the indexed repository, simulate realistic principal indexes; benchmarks storing sessions without principals may fail to measure full index overhead.

Do not use username or session ID as metric labels due to cardinality and data exposure risks. Use operation, repository type, environment, and namespace class.

## 23. Common Configuration Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Session readable by ID but principal lookup empty | Basic repository or index resolver cannot extract principal | Check repository type and resolver |
| Some sessions lack indexes | SecurityContext/principal not saved or custom principal unsupported | Inspect object graph and IndexResolver |
| Index retains old session IDs | Cleanup event delayed/lost or deleted outside repository | Check notifications, listeners, and reconciliation |
| Concurrent session control does not work | Registry not using indexed repository or missing principal index | Check `SpringSessionBackedSessionRegistry` and repository bean |
| Redis reports notification config error | Runtime user lacks CONFIG privilege | Configure at infrastructure layer and use appropriate NO_OP |
| Redis memory grows fast | Many sessions/indexes or delayed cleanup | Measure key count, TTL, event lag, and index residue |
| Two apps overwrite each other's sessions | Unexpectedly shared namespace/cookie/serializer | Separate namespace and cookie or define an explicit sharing contract |

## 24. Selection and Implementation Checklist

- Determine whether the app only needs lookup by session ID or also needs principal lookup.
- If only session ID is needed, consider `RedisSessionRepository` to reduce auxiliary structures.
- If a principal index is needed, use `RedisIndexedSessionRepository` matching your version.
- Verify the actual repository bean in the Spring context.
- Configure consistent namespaces and cookies across instances.
- Configure a serializer compatible with all nodes.
- Configure `IndexResolver` if principals do not follow Spring Security defaults.
- Enable Redis keyspace notifications as required by the indexed implementation.
- Monitor event processing, stale indexes, and cleanup.
- Use repository APIs to delete sessions; avoid arbitrarily deleting internal keys.
- Test create/find/save/delete for both implementations.
- Test principal lookup, logout, and expiration specifically for the indexed repository.
- Evaluate concurrent login races; indexes do not replace an admission transaction.
- Benchmark with production-like payloads, session counts, and concurrency.
- Never log cookies, raw session IDs, or `SecurityContext`.

## 25. Conclusion

`RedisSessionRepository` fits when an application needs to store sessions in Redis and restore them by session ID, offering a simpler model and less secondary metadata. `RedisIndexedSessionRepository` fits when an application needs to look up sessions by principal, manage multiple login sessions, integrate `SpringSessionBackedSessionRegistry`, or rely on lifecycle/index behaviors provided by that implementation.

Indexes provide additional query capabilities at the cost of extra writes, storage, keyspace notification configuration, and cleanup work. Choose a repository based on the use case, verify the concrete implementation Spring Boot creates, test principal resolvers and lifecycles against real Redis, and remember that indexes do not guarantee atomic admission or turn sessions into business transactions.
