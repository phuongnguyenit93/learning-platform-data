# ReactiveRedisIndexedSessionRepository and Version Support

Spring Session supports storing Spring WebFlux's `WebSession` in Redis under a reactive model. In the basic configuration, the application restores sessions using the session ID sent by the client in a cookie or header. When an application needs to look up sessions by principal—such as listing a user's active login sessions, revoking all sessions, or limiting concurrent sessions across multiple instances—it needs an indexed repository.

`ReactiveRedisIndexedSessionRepository` is the reactive Redis implementation capable of index-based lookups. A critical version detail is that this implementation, along with the `ReactiveFindByIndexNameSessionRepository` interface and the `@EnableRedisIndexedWebSession` annotation, was introduced in Spring Session **3.3.0**. Applications running Spring Session 3.2.x or earlier can still use the basic reactive Redis session support, but they do not have these reactive indexed APIs. Therefore, verify library versions and your Spring Boot line before writing code that depends on the indexed repository.

## 1. How Do the Basic Reactive Repository and the Indexed Repository Differ?

`ReactiveRedisSessionRepository` is the basic reactive repository. It stores session data in Redis and finds sessions by session ID. Its corresponding WebFlux annotation is `@EnableRedisWebSession`. This API predates Spring Session 3.3; `@EnableRedisWebSession` was introduced in 2.0.0 and `ReactiveRedisSessionRepository` in 2.2.0.

`ReactiveRedisIndexedSessionRepository` adds an indexing structure for sessions. In addition to `ReactiveSessionRepository`, it implements `ReactiveFindByIndexNameSessionRepository`, enabling lookups by index name/index value pairs. The most common index is the principal name. Its corresponding WebFlux annotation is `@EnableRedisIndexedWebSession`.

| Capability | Basic Reactive Redis | Indexed Reactive Redis |
|---|---|---|
| Save and restore `WebSession` | Yes | Yes |
| Find session by session ID | Yes | Yes |
| Delete session by session ID | Yes | Yes |
| Find sessions by principal | Does not provide a reactive principal index | Yes, via `ReactiveFindByIndexNameSessionRepository` |
| Manage a user's session list | Requires custom mechanism | Can query from the index |
| Support Spring Security reactive concurrent session control | Lacks the required index | Can integrate `SpringSessionBackedReactiveSessionRegistry` |
| WebFlux configuration | `@EnableRedisWebSession` | `@EnableRedisIndexedWebSession` |

Both repositories use Redis and the reactive `WebSession` API. The core difference is that the indexed repository maintains extra mapping data from index attributes to session IDs. That enables new query capabilities, while also adding data and operational overhead.

## 2. Version Boundary: Reactive Indexed Support Starts in 3.3.0

Do not confuse `RedisIndexedSessionRepository` with `ReactiveRedisIndexedSessionRepository`:

- `RedisIndexedSessionRepository` uses synchronous Spring Data Redis APIs and serves Servlet/`HttpSession` integration.
- `ReactiveRedisIndexedSessionRepository` uses `ReactiveRedisOperations` and serves WebFlux/`WebSession`.
- `@EnableRedisIndexedHttpSession` configures the indexed repository for Servlet.
- `@EnableRedisIndexedWebSession` configures the reactive indexed repository for WebFlux.

Key support milestones:

| Spring Session Version | Basic Reactive Redis Available | Indexed Reactive Redis |
|---|---|---|
| Before 2.2 | WebFlux Redis configuration existed in earlier versions; check specific repository by API version | No `ReactiveRedisIndexedSessionRepository` yet |
| 2.2.x to 3.2.x | `ReactiveRedisSessionRepository` and `@EnableRedisWebSession` | No `ReactiveRedisIndexedSessionRepository`, `ReactiveFindByIndexNameSessionRepository`, or `@EnableRedisIndexedWebSession` yet |
| 3.3.0 and later | Yes | Yes; reactive indexed APIs were introduced in 3.3 |

The Spring Session 3.3.0 GA release explicitly announced `ReactiveRedisIndexedSessionRepository` as a new feature. Its Javadoc marks the class, `ReactiveFindByIndexNameSessionRepository`, and `@EnableRedisIndexedWebSession` with `Since: 3.3`. Documentation lines 3.4, 3.5, and 4.0 continue to include these APIs.

Spring Boot 3.3 brings Spring Session 3.3.0 into its managed dependency set. Consequently, projects on Boot 3.3 or newer can access this feature via that Boot line's dependency management. Projects on Boot 3.2.x are typically managed with Spring Session 3.2.x and cannot compile code referencing the 3.3 reactive indexed classes.

Do not force only `spring-session-data-redis` up to 3.3.x in an older Boot project while ignoring compatibility with Spring Framework, Spring Data Redis, and other Spring Session modules. Prefer upgrading along a compatible Spring Boot line and letting the BOM manage versions. If you cannot upgrade yet, continue using the basic reactive repository or build a custom session management mechanism suited to the running version.

## 3. Dependencies and Runtime Requirements

The application needs the WebFlux stack, reactive Spring Data Redis, and the Spring Session Redis module. With Gradle using Spring Boot dependency management:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-data-redis-reactive")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

Do not pin an arbitrary Spring Session version if the project already uses the Spring Boot BOM. Confirm that the resolved versions of `spring-session-core` and `spring-session-data-redis` match and are compatible with the managed Spring Data Redis version.

`@EnableRedisIndexedWebSession` requires a `ReactiveRedisConnectionFactory`. When using Spring Boot and the reactive Redis starter, Boot can usually create the connection factory from `spring.data.redis.*` properties. If configuring manually, provide exactly one reactive factory appropriate for the Redis deployment.

## 4. Enabling ReactiveRedisIndexedSessionRepository

In a WebFlux application, the explicit configuration approach is `@EnableRedisIndexedWebSession`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisIndexedWebSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisIndexedWebSession(
        maxInactiveIntervalInSeconds = 1800,
        redisNamespace = "spring:session:portal"
)
public class ReactiveSessionConfiguration {
}
```

This annotation registers a `WebSessionManager` in the application context and configures it to use the Reactive Redis indexed repository. The example sets a 30-minute inactivity timeout and a dedicated namespace to isolate the application's session data. The namespace must match across all instances sharing sessions.

In Spring Boot, configuring `@EnableRedisIndexedWebSession` is how you explicitly select the indexed reactive repository. When using this annotation, verify that Boot's auto-configuration backs off and only one `WebSessionManager`/repository is active for the application. Do not enable both `@EnableRedisWebSession` and `@EnableRedisIndexedWebSession` in the same WebFlux application.

If you only need the basic repository, `@EnableRedisWebSession` remains a valid choice. Switching to the indexed annotation is a decision driven by lookup needs and index storage, not a mandatory requirement for every WebFlux application.

## 5. APIs Provided by the Indexed Repository

`ReactiveRedisIndexedSessionRepository` implements two interfaces:

- `ReactiveSessionRepository<S>`: creates, finds, saves, and deletes sessions by ID using `Mono`.
- `ReactiveFindByIndexNameSessionRepository<S>`: finds a map of sessions by index name and index value using `Mono<Map<String, S>>`.

The second interface provides the constant `PRINCIPAL_NAME_INDEX_NAME` and the convenience method `findByPrincipalName(principalName)`. The result is a publisher containing a map where keys are session IDs and values are the corresponding sessions. If no sessions are found, the returned map is empty; the publisher should not emit `null`.

Example querying a principal's sessions:

```java
@Service
public class UserSessionsService {

    private final ReactiveRedisIndexedSessionRepository repository;

    public UserSessionsService(ReactiveRedisIndexedSessionRepository repository) {
        this.repository = repository;
    }

    public Mono<Map<String, ReactiveRedisIndexedSessionRepository.RedisSession>>
            findSessions(String principalName) {
        return repository.findByPrincipalName(principalName);
    }
}
```

The method returns the publisher directly so callers can compose it with responses or other services. Never call `block()` to extract the map in WebFlux and never manually `subscribe()` in a controller. Keep operations inside the reactive chain so Redis errors, cancellation, and context are handled per request.

## 6. Revoking All Sessions by Principal

An application may need to log out all devices after a user changes their password or requests terminating active sessions. With the indexed repository, you can find session IDs by principal and delete each session:

```java
public Mono<Void> revokeAll(String principalName) {
    return repository.findByPrincipalName(principalName)
            .flatMapMany(sessions -> Flux.fromIterable(sessions.keySet()))
            .flatMap(repository::deleteById)
            .then();
}
```

This is a reactive operation: `findByPrincipalName` returns `Mono<Map<...>>`, `flatMapMany` turns the keys into a stream of IDs, `flatMap` invokes deletion for each ID, and `then()` completes when all deletions finish. If the map is empty, the chain completes without deleting anything.

Only pass an authenticated principal or a principal the caller is authorized to manage. Never accept an arbitrary username from a request and let a user delete another account's sessions. For administrative features, enforce admin authorization and write separate audit logs.

The lookup result reflects the set of sessions at the moment the index is read. A new login may create a session right afterward; an in-flight request may also continue until it finishes. For strict revocation requirements, combine session deletion with account status, a session version, or a revocation marker checked on subsequent requests. Indexing enables finding sessions, but it does not automatically create a distributed transaction spanning all requests.

## 7. How Is the Principal Index Created?

The indexed repository maintains indexes via an `IndexResolver`. By default, Spring Session uses `PrincipalNameIndexResolver` to extract principal details from session attributes it recognizes. When a session is saved, the repository updates the corresponding indexes; when a session is deleted, indexes are cleaned up according to the repository lifecycle.

This does not mean every custom authentication mechanism is automatically recognized. If the application stores the principal in a custom structure or uses an authentication mechanism not integrated by default, the development team must ensure the resolver can extract a stable principal name. The `ReactiveFindByIndexNameSessionRepository` interface also explicitly notes the application's responsibility to ensure the principal index is populated.

When custom indexing is needed, configure an appropriate `IndexResolver` through advanced configuration of `RedisIndexedWebSessionConfiguration` or a `ReactiveSessionRepositoryCustomizer` per your version's API. Never add an attribute named `PRINCIPAL_NAME_INDEX_NAME` from unauthenticated request data. Index values must originate from an authenticated identity and be normalized consistently across instances.

An index is not an authorization mechanism. Finding a session for a principal only indicates the session is associated with that index value; the application must still verify permissions before displaying details or revoking sessions.

## 8. Integrating Reactive Concurrent Session Control

Spring Session 3.3 also introduced `SpringSessionBackedReactiveSessionRegistry`, an implementation of Spring Security's `ReactiveSessionRegistry`. This registry reads session information from Spring Session instead of keeping a local in-memory registry, allowing concurrent login session limits across multiple instances.

Example bean declaration per the Spring Session API:

```java
@Bean
<S extends Session> SpringSessionBackedReactiveSessionRegistry<S> sessionRegistry(
        ReactiveSessionRepository<S> sessionRepository,
        ReactiveFindByIndexNameSessionRepository<S> indexedSessionRepository) {
    return new SpringSessionBackedReactiveSessionRegistry<>(
            sessionRepository, indexedSessionRepository);
}
```

The bean requires both the reactive repository and the reactive index interface. Then configure Spring Security WebFlux to use this `ReactiveSessionRegistry` for concurrent session control using the DSL of your project's Spring Security version.

Session limits still need testing under concurrent logins. Two nearly simultaneous login requests may both observe state before the other session is written; the index and registry provide shared lookup capabilities, but should not be assumed to turn every business rule into a single atomic operation.

## 9. How Does Redis Store Sessions and Indexes?

The repository stores session data in a Redis Hash. Beyond the key holding the session, the indexed repository maintains auxiliary structures to look up sessions by principal and track expiration timestamps. With the default namespace, illustrative keys can look like:

```text
spring:session:sessions:<session-id>
spring:session:sessions:index:PRINCIPAL_NAME_INDEX_NAME:<principal>
spring:session:sessions:<session-id>:idx
spring:session:sessions:expires:<session-id>
spring:session:sessions:expirations
```

A Redis Set for the principal index holds the session IDs belonging to that principal. A per-session index tracking key helps the repository know which indexes to clean up when a session is deleted or modified. An expiration sorted set tracks session IDs and expected expiration times to support cleanup.

These are internal structures for explanation and diagnostics, not a public schema for applications to write directly. Never manually run `DEL`, `SADD`, `SREM`, or `ZREM` to edit indexes in production. Direct manipulation can desynchronize session data and indexes. Use the repository API or a tested migration procedure.

## 10. Expiration, Keyspace Events, and Cleanup

The reactive indexed repository uses Redis keyspace notifications to detect expired or deleted keys, clean up related session keys, and publish lifecycle events. Redis does not guarantee that every expired key emits an event at the exact moment its TTL reaches 0 if the key is not accessed. Therefore, the repository also tracks expiration timestamps in a sorted set and runs a background cleanup task to touch keys that are likely expired.

According to Spring Session 3.3 documentation, default cleanup checks up to 100 expired sessions every 60 seconds. You can customize the cleanup interval via `ReactiveSessionRepositoryCustomizer<ReactiveRedisIndexedSessionRepository>`:

```java
@Bean
ReactiveSessionRepositoryCustomizer<ReactiveRedisIndexedSessionRepository>
        reactiveSessionRepositoryCustomizer() {
    return repository -> repository.setCleanupInterval(Duration.ofSeconds(30));
}
```

You can call `disableCleanupTask()` if the application actively provides its own cleanup mechanism. Disable the default task only when a monitored, tested replacement is in place; otherwise, auxiliary keys and indexes may linger longer than expected.

By default, Spring Session attempts to configure Redis keyspace notifications via `ConfigureReactiveRedisAction`. On tightly locked-down Redis instances, the application may lack permission to modify server configuration. In that case, administrators must configure `notify-keyspace-events` externally, and the application can declare `ConfigureReactiveRedisAction.NO_OP` to disable the automatic configuration step:

```java
@Bean
ConfigureReactiveRedisAction configureReactiveRedisAction() {
    return ConfigureReactiveRedisAction.NO_OP;
}
```

Do not add `NO_OP` and then forget server-side Redis configuration. If keyspace notifications are not enabled properly, related events and cleanup may fail to work as expected. Verify Redis permissions, notification settings, listeners, and cleanup metrics in the real deployment environment.

## 11. Session Events and Auxiliary Processing

The indexed repository supports events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` depending on Redis keyspace/channel configuration. Applications can use these events to update metrics, clean up auxiliary metadata, or trigger security workflows.

Events are lifecycle signals, not the sole source of truth for access control. Requests must be verified against the repository and current session state; do not wait for an expiration event before rejecting a session. Redis listeners can be interrupted, events can arrive late, and downstream handlers may need retries.

Handlers should be idempotent and never log session IDs, cookies, or sensitive attributes. If an event triggers sending notifications or calling external services, use business keys/outbox patterns when needed to avoid duplicate side effects. Never perform blocking work on the reactive event loop.

## 12. Distinguishing WebFlux Indexed from Servlet Indexed

The two configurations have similar names but belong to two different stacks:

| Aspect | WebFlux Reactive | Synchronous Servlet |
|---|---|---|
| Repository | `ReactiveRedisIndexedSessionRepository` | `RedisIndexedSessionRepository` |
| Base API | `ReactiveSessionRepository` | `SessionRepository` |
| Index API | `ReactiveFindByIndexNameSessionRepository` | `FindByIndexNameSessionRepository` |
| Annotation | `@EnableRedisIndexedWebSession` | `@EnableRedisIndexedHttpSession` |
| Session API | `WebSession` | `HttpSession` |
| Return type | `Mono`/`Flux` | Synchronous values |
| Redis operations | `ReactiveRedisOperations` | `RedisOperations` |

Do not inject the synchronous `RedisIndexedSessionRepository` into WebFlux and call `block()` to simulate reactive behavior. Also do not use `@EnableRedisIndexedHttpSession` in a pure WebFlux application. Choose the right repository and annotation for the application type.

## 13. Migrating from the Basic Reactive Repository to Indexed

Switching from `@EnableRedisWebSession` to `@EnableRedisIndexedWebSession` changes how the repository maintains indexes and events. Do not deploy by merely swapping the annotation and assuming all existing sessions immediately have a principal index.

Sessions created by the basic repository may still have session data in Redis, but the principal index likely does not exist yet. Principal lookups may fail to return all older sessions until they are saved again under the indexed mechanism or processed via an appropriate backfill plan. Verify exact behavior on your version and real data.

A migration plan should include:

1. Review current serializers, namespace, timeouts, and key structure.
2. Confirm the classpath has Spring Session 3.3.0 or newer and the reactive indexed annotations/APIs.
3. Decide how to handle older unindexed sessions: controlled backfill, letting TTL expire, or planned termination of old sessions.
4. Deploy the same repository type and namespace across every instance serving the application.
5. Test reading old session IDs, principal lookup, logout, expiration, and cleanup.
6. Monitor indexed session counts and any discrepancy between existing sessions and principal lookup results.

Do not run some instances with the basic repository and others with the indexed repository on the same namespace during a rolling deployment without a compatibility design. Basic nodes do not maintain indexes; indexed nodes may see missing or stale indexes as requests cross nodes. You can use a new namespace and proactively require re-login if preserving old sessions is not required.

## 14. Verifying Version and Actual Repository

When encountering `ClassNotFoundException`, `NoClassDefFoundError`, or compilation errors with `ReactiveRedisIndexedSessionRepository`, check dependency versions before changing code:

```bash
./gradlew dependencyInsight \
  --dependency spring-session-data-redis \
  --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree \
  -Dincludes=org.springframework.session:spring-session-data-redis
```

These commands confirm the resolved version and which dependency pulled it in. If using Spring Boot, check whether the BOM manages Spring Session on the 3.2, 3.3, 3.4, 3.5, or 4.0 line. Do not look only at the version declared in the build file; dependency mediation may select a different version.

In the application context, verify that `WebSessionManager` and the expected reactive repository are active. If business logic requires indexing, confirm the repository implements `ReactiveFindByIndexNameSessionRepository`; having only `ReactiveSessionRepository` is not enough to invoke principal lookup APIs.

## 15. Testing the Indexed Repository

An integration test suite should verify session persistence, indexing, and multi-instance behavior:

| Test Case | How to Execute | Expected Result |
|---|---|---|
| Create session | Create `WebSession` via a WebFlux request | Response issues session ID and repository stores session |
| Restore by ID | Send cookie/header back on next request | `WebSession` restores exact attributes |
| Principal index | Create session with recognized principal | `findByPrincipalName` returns corresponding session |
| Different principal | Query with an unrelated principal | Does not return another user's sessions |
| Revoke principal | Find and delete principal's sessions | Deleted session IDs can no longer be restored |
| Custom index | Use custom authentication mechanism | `IndexResolver` maps principal accurately |
| Expiration | Let session exceed TTL | `findById` does not return expired session; cleanup handles auxiliary keys |
| Redis keyspace events | Enable notifications in test Redis | Events fire per config; handlers tolerate retries |
| Cleanup task | Create expiring session and observe cleanup | Sorted-set entries/auxiliary keys are cleaned per policy |
| Concurrent session control | Log in with same principal from multiple clients | Reactive registry looks up sessions across instances |
| Multi-instance | Create session on A, look up principal on B | Index is shared and readable from B |
| Version migration | Read data written by previous version | Serializer/index compatibility verified |

Example testing the principal lookup publisher:

```java
StepVerifier.create(repository.findByPrincipalName("alice"))
        .assertNext(sessions ->
                assertThat(sessions).hasSize(1))
        .verifyComplete();
```

The test must first create a real indexed session for `alice` before querying. Use a test Redis compatible with production and configure keyspace notifications appropriately. Mock repositories do not verify real indexing, TTL, events, or cleanup.

For the WebFlux HTTP lifecycle, use `WebTestClient` to create a session, extract the cookie/header, call endpoints again, and verify logout. For the repository, use `StepVerifier` to assert completion/error signals. Never call `block()` in application code just to write tests; tests may use synchronous assertions at the test boundary if needed, while keeping the request path reactive.

## 16. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ReactiveRedisIndexedSessionRepository` fails to compile | Spring Session is 3.2.x or older | Upgrade along a compatible Boot line to Spring Session 3.3+ |
| `@EnableRedisIndexedWebSession` not found | Wrong version or imported Servlet package by mistake | Check 3.3+ API and `web.server` package |
| App lacks principal lookup | Using basic `ReactiveRedisSessionRepository` | Configure indexed repository and verify bean interface |
| `findByPrincipalName` returns empty map | Principal not indexed or resolver does not recognize auth | Check session attributes, `IndexResolver`, and principal name |
| Only some sessions are found | Old sessions created before indexing was enabled or unbackfilled | Plan for old sessions and inspect indexes in Redis |
| Redis events do not reach listeners | Keyspace notifications disabled or Redis config permissions restricted | Configure notifications externally and use `ConfigureReactiveRedisAction.NO_OP` if appropriate |
| Auxiliary keys linger for long time | Cleanup task disabled or listener/Redis events disrupted | Check cleanup interval, sorted set, and metrics |
| One instance finds it, another does not | Mismatched namespace, repository type, or Redis endpoint | Align configuration and test across instances |
| Concurrent session control fails | Not using `SpringSessionBackedReactiveSessionRegistry` or missing principal index | Check registry and how principal index is populated |
| Reactive/blocking error | Using synchronous repository or calling `block()` on event loop | Use Reactive Redis repository and keep `Mono`/`Flux` in pipeline |

## 17. Implementation Checklist

- [ ] Application actually runs WebFlux and uses a reactive Redis connection factory.
- [ ] Spring Session is 3.3.0 or newer if reactive indexed APIs are needed.
- [ ] Spring Boot, Spring Framework, Spring Data Redis, and Spring Session are managed as a compatible set.
- [ ] `@EnableRedisIndexedWebSession` is used, not confused with Servlet annotations.
- [ ] Only one `WebSessionManager`/repository configuration is active.
- [ ] Principal index is populated from an authenticated identity.
- [ ] Namespace is identical across instances and isolated from other applications.
- [ ] Redis keyspace notifications and cleanup task are configured and monitored.
- [ ] Existing sessions from the basic repository have a clear backfill or termination plan.
- [ ] Principal lookup, revocation, expiration, events, and concurrent session control are tested against real Redis.
- [ ] Event loop is never blocked, no detached manual `subscribe()`, and session IDs are never logged.

## 18. Version References

- [Reactive Redis Indexed Configurations – Spring Session 3.3](https://docs.spring.io/spring-session/reference/3.3/configuration/reactive-redis-indexed.html)
- [ReactiveRedisIndexedSessionRepository – API 3.3](https://docs.spring.io/spring-session/docs/3.3.x/api/org/springframework/session/data/redis/ReactiveRedisIndexedSessionRepository.html)
- [ReactiveFindByIndexNameSessionRepository – API 3.3](https://docs.spring.io/spring-session/docs/3.3.x/api/org/springframework/session/ReactiveFindByIndexNameSessionRepository.html)
- [Spring Session 3.3 goes GA](https://spring.io/blog/2024/05/21/spring-session-3-3-goes-ga/)
- [Spring Boot 3.3 Spring Session documentation](https://docs.spring.io/spring-boot/3.3/reference/web/spring-session.html)

`ReactiveRedisIndexedSessionRepository` is the choice for WebFlux applications that need index-based session lookups, especially by principal. This capability starts in Spring Session 3.3.0; projects on older lines only have the basic reactive repository and must upgrade along a compatible Spring version set before using the indexed APIs. When properly configured, principal indexing, Redis keyspace events, and cleanup work together to support multi-device session management and concurrent session control across multiple instances while keeping every operation inside the reactive model.
