# Customizing a Repository Without Switching to Blocking Operations

Spring Session WebFlux stores sessions using reactive APIs. When you need to add data validation, metrics, auditing, timeout rules, or custom storage logic, those customizations must continue returning Mono/Flux and using non-blocking clients. If a reactive repository calls an imperative RedisTemplate, blocking JDBC, or waits for a result with block(), the entire pipeline can stall even though the method signature still returns Mono.

The essential principle is preserving the reactive contract from the request all the way to the data store. A session lookup must complete via Mono, a save operation must complete only once data is written, and errors must propagate through the pipeline. Never call subscribe() inside a repository, never convert Redis errors into a missing session, and never issue a session ID before persistence completes.

This lesson explains the ReactiveSessionRepository contract, customization via composition/decorators, using ReactiveRedisTemplate, handling TTLs and indexes, common mistakes when moving from imperative to reactive code, and methods for testing non-blocking behavior and reliability across multiple instances.

## 1. Where Does Customization Fit in the WebFlux Architecture?

In Servlet applications, Spring Session typically uses SessionRepository and SessionRepositoryFilter. In WebFlux, sessions are represented by WebSession and managed via WebSessionManager. The repository must provide reactive APIs so WebFlux never waits on synchronous I/O.

Conceptual flow:

~~~mermaid
flowchart LR
    A[HTTP request] --> B[WebSessionManager]
    B --> C[WebSessionStore]
    C --> D[ReactiveSessionRepository]
    D --> E[Reactive Redis client]
    E --> F[Redis]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> G[Response commit and resolver issues ID]
~~~

Each layer has a distinct responsibility:

| Component | Responsibility |
|---|---|
| WebSessionManager | Finds or creates a WebSession during a request and coordinates saving before response commit |
| WebSessionIdResolver | Reads the session ID from cookies/headers and writes or clears the ID on responses |
| WebSessionStore | Supplies WebSession to WebFlux and bridges sessions with the repository |
| ReactiveSessionRepository | Creates, finds, saves, and deletes sessions using reactive types |
| ReactiveRedisTemplate / ReactiveRedisOperations | Sends non-blocking Redis commands and returns results as Publishers |
| Session implementation | Holds ID, metadata, attributes, and timeout policies |

Normally, controllers only need to use WebSession via ServerWebExchange. Customize the repository only when you need to alter storage behavior, observability, or persistence-layer rules. If you only want to add headers, cookies, or authentication, use the appropriate resolver/security extension point instead of rewriting the repository.

## 2. The ReactiveSessionRepository Contract

ReactiveSessionRepository is the core abstraction for reactive session stores. Its primary operations are:

| Method | Result | Meaning |
|---|---|---|
| createSession() | Mono<S> | Creates a new session object with an ID and initial metadata |
| findById(id) | Mono<S> | Looks up a session; empty Mono when no valid session exists |
| save(session) | Mono<Void> | Persists session metadata and attributes |
| deleteById(id) | Mono<Void> | Deletes a session by ID |

S is the Session implementation type. Methods return Mono to represent a single result or a completion signal. A repository should never call subscribe() itself; the caller subscribes when WebFlux executes the pipeline.

Three outcomes must be distinguished:

- **Found:** findById emits a Session and completes.
- **Not found or expired:** findById completes without emitting a value.
- **Data store error:** Mono emits onError, such as Redis timeout, authentication failure, serialization error, or connection loss.

Mono.empty() is not the representation for every error. Use it only when a session truly does not exist or has expired under the repository contract. If Redis is unavailable, emit an error so the system knows session state could not be determined.

A reactive repository must preserve lifecycle semantics: generating secure IDs, updating lastAccessTime, enforcing maxIdleTime, saving attributes, cleaning up auxiliary data, and never returning expired sessions as valid.

## 3. Choose Built-In Configuration Before Writing a New Repository

Spring Session provides WebFlux integration and a reactive repository for Redis. For standard configurations, use @EnableRedisWebSession and the appropriate reactive Redis dependencies so Spring Session creates the session management components.

Example:

~~~java
@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
~~~

The application requires a properly configured ReactiveRedisConnectionFactory. In Spring Boot, the factory can be auto-configured from Redis settings and compatible dependencies.

Before writing a new repository, clarify the actual requirement:

| Need | Appropriate Approach |
|---|---|
| Change namespace or timeout | Use configuration properties on the existing repository |
| Choose attribute flush/save behavior | Use the policy supported by the repository in your version |
| Add metrics or latency measurement | Wrap the repository with a decorator |
| Add pre-save data validation | Wrap the repository or place validation at the service layer |
| Change key structure/serializer | Write a custom adapter/repository only when built-in options cannot satisfy it |
| Use a different reactive data store | Implement ReactiveSessionRepository and integrate via the appropriate WebSessionStore/manager |
| Use blocking JDBC in WebFlux | Do not put a blocking repository on the event loop; use a truly reactive design if using a relational store |

Do not enable multiple configurations that register competing WebSessionManager/repository beans for the same application. If @EnableRedisWebSession already supplies a repository, manually registering another manager or repository can create two session management paths, leaving requests and responses inconsistent.

## 4. Prefer Composition and Decorators

If the existing repository already handles IDs, TTLs, serialization, and lifecycle properly, keep it as the storage engine and wrap it with a decorator. This minimizes the logic you have to maintain yourself.

Example decorator recording metrics for repository operations:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.Session;
import reactor.core.publisher.Mono;

public final class MeteredReactiveSessionRepository<S extends Session>
        implements ReactiveSessionRepository<S> {

    private final ReactiveSessionRepository<S> delegate;
    private final MeterRegistry meterRegistry;

    public MeteredReactiveSessionRepository(
            ReactiveSessionRepository<S> delegate,
            MeterRegistry meterRegistry) {
        this.delegate = delegate;
        this.meterRegistry = meterRegistry;
    }

    private void count(String operation, String outcome) {
        meterRegistry.counter(
                "spring.session.repository.operations",
                "operation", operation,
                "outcome", outcome
        ).increment();
    }

    @Override
    public Mono<S> createSession() {
        return Mono.defer(() -> delegate.createSession())
                .doOnNext(session -> count("create", "success"))
                .doOnError(error -> count("create", "error"));
    }

    @Override
    public Mono<S> findById(String id) {
        return Mono.defer(() -> delegate.findById(id))
                .doOnSuccess(session ->
                        count("find", session == null ? "miss" : "found"))
                .doOnError(error -> count("find", "error"));
    }

    @Override
    public Mono<Void> save(S session) {
        return Mono.defer(() -> delegate.save(session))
                .doOnSuccess(ignored -> count("save", "success"))
                .doOnError(error -> count("save", "error"));
    }

    @Override
    public Mono<Void> deleteById(String id) {
        return Mono.defer(() -> delegate.deleteById(id))
                .doOnSuccess(ignored -> count("delete", "success"))
                .doOnError(error -> count("delete", "error"));
    }
}
~~~

This decorator preserves the underlying repository's results and adds only metrics. Mono.defer ensures the delegate call happens when the pipeline is subscribed to, not eagerly when building the Mono.

Metric labels use only operation and outcome, which have small, bounded cardinality. Never attach session IDs, cookies, or principal names to labels, because that data has unbounded cardinality and can identify users.

### When to Use doOnNext, map, and flatMap?

- doOnNext fits lightweight, synchronous side effects such as incrementing a counter or writing a sanitized log entry.
- map performs a synchronous value transformation without issuing I/O.
- flatMap chains a subsequent reactive operation, such as loading extra data or saving a session.
- then moves on to the next publisher after the previous publisher completes.
- concatMap preserves sequential per-item ordering when needed.
- Mono.when runs independent publishers concurrently, but does not make them an atomic transaction.

Never perform synchronous Redis, JDBC, or HTTP calls inside map/doOnNext. When I/O is needed, use reactive APIs and flatMap.

## 5. Ensure Repository Operations Are Truly Lazy

A reactive pipeline is a description of work until a subscriber subscribes. A common mistake is executing a blocking operation immediately when constructing a Mono and wrapping the result with Mono.just.

Avoid:

~~~java
public Mono<Session> findById(String id) {
    Session session = blockingRepository.findById(id);
    return Mono.justOrEmpty(session);
}
~~~

The code above still runs the query synchronously before returning the Mono. Wrapping the result afterward does not make the query non-blocking.

Also avoid:

~~~java
public Mono<Void> save(Session session) {
    blockingRepository.save(session);
    return Mono.empty();
}
~~~

The save command has already run and may have blocked the thread before the Mono was subscribed to.

If the delegate repository is already reactive, defer calling it with Mono.defer:

~~~java
public Mono<Session> findById(String id) {
    return Mono.defer(() -> reactiveRepository.findById(id));
}
~~~

For multi-step operations, chain Publishers:

~~~java
public Mono<Session> updateLocale(String id, String locale) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new SessionMissingException()
            ))
            .flatMap(session -> {
                session.setAttribute("app.locale", locale);
                return repository.save(session).thenReturn(session);
            });
}
~~~

The example shows finding, updating an attribute, and saving in sequence. In regular WebFlux handlers, update the WebSession obtained from exchange.getSession() so WebSessionManager manages response cookies and saving before commit. Calling the repository directly is better suited for administrative services or backend tasks that already have a session ID and clear authorization rules.

## 6. Use ReactiveRedisTemplate Instead of Imperative RedisTemplate

When custom Redis operations are required, choose ReactiveRedisTemplate or ReactiveRedisOperations built on ReactiveRedisConnectionFactory. Operations return Mono/Flux and can be composed into the pipeline.

Distinctions:

| API | Characteristics |
|---|---|
| RedisTemplate / StringRedisTemplate | Imperative API; commands normally execute synchronously and block |
| ReactiveRedisTemplate / ReactiveStringRedisTemplate | Reactive API; operations return Publishers |
| ReactiveRedisConnectionFactory | Creates Redis connections for reactive clients |
| ReactiveRedisOperations | Reactive-style Redis operations abstraction |

Example of a key-value operation with TTL using ReactiveRedisTemplate:

~~~java
public Mono<Void> cacheSessionMetadata(
        ReactiveRedisTemplate<String, SessionMetadata> redis,
        String key,
        SessionMetadata metadata,
        Duration ttl) {

    return redis.opsForValue()
            .set(key, metadata, ttl)
            .flatMap(saved -> saved
                    ? Mono.empty()
                    : Mono.error(new IllegalStateException(
                            "Redis did not confirm the write"
                    )));
}
~~~

This is only an example of a single reactive Redis operation, not a complete Spring Session repository. A session repository must also manage IDs, metadata, attributes, timeouts, serialization, deletion, and auxiliary structures. You cannot replace an entire repository with a simple key-value set command and expect all WebSession behaviors to be satisfied.

Serializer configuration must be consistent across instances. For session data, avoid storing arbitrary objects without a version-compatibility policy. Store only small types that serialize and deserialize reliably.

### Do Not Mix Reactive and Imperative Clients

A class might accidentally use ReactiveRedisTemplate in findById while using RedisTemplate in save. In that case, part of the pipeline still blocks.

Verify the entire path:

- Connections come from ReactiveRedisConnectionFactory.
- Key/hash/set/expire operations use reactive APIs.
- No imperative RedisTemplate calls appear mid-pipeline.
- No calls to block(), blockFirst(), blockLast(), or Future waits.
- Do not use a scheduler to wrap a blocking API when a reactive API exists.

## 7. If You Must Implement ReactiveSessionRepository Yourself

Implement a custom repository only when built-in repositories cannot meet your data store or persistence rules. This carries significant responsibility because the repository must uphold full session semantics.

An implementation must define:

1. The concrete Session type and how secure IDs are generated.
2. How creation time, last access time, and max inactive interval are stored.
3. How each attribute is serialized and how schema versions are managed.
4. How sessions are looked up by ID.
5. How TTL is refreshed when sessions are accessed and saved.
6. How sessions and auxiliary data are deleted.
7. How expired sessions are handled even before physical cleanup runs.
8. How concurrent requests updating the same session are handled.
9. How not-found is distinguished from infrastructure errors.
10. How all instances share the same namespace, serializer, and configuration.

Methods must maintain consistent semantics:

| Operation | Behavior to Guarantee |
|---|---|
| createSession | Generate an unpredictable ID, initialize metadata, and return an unsaved or contract-compliant session |
| findById | Return Mono.empty when session does not exist/is expired; emit error when data store is unavailable |
| save | Write metadata, attributes, and TTL; complete only after required persistence finishes |
| deleteById | Delete the session and related auxiliary indexes/keys |

Do not generate session IDs using UUIDs in controllers. Use a secure ID mechanism provided by the session implementation or repository. Never put session IDs in URLs or logs.

### Key Structure and TTL

If the repository uses Redis, design a dedicated namespace and stable key conventions. Illustrative example:

~~~text
app:checkout:session:<session-id>
app:checkout:session-expiry:<session-id>
app:checkout:principal:<principal-key>
~~~

These are example key names, not Spring Session's internal structure. When managing multiple keys yourself, handle partial failures where writing the session succeeds but updating the TTL or index fails.

For a single key, ReactiveRedisTemplate can provide a set operation with a Duration. Across multiple related keys, sequential Mono chains do not automatically form an atomic transaction. If consistency across the session record, expiration, and indexes is required, use an appropriate atomic mechanism such as a Lua script or a Redis transaction verified on your deployment topology.

In Redis Cluster, keys participating in the same script/transaction may need to share the same hash slot. Design hash tags into keys if multi-key atomic operations require it. Do not use Mono.when expecting multiple Redis commands to execute atomically; Mono.when only coordinates completion of Publishers.

## 8. Preserving Timeout and Expiration Semantics

Sessions have an idle timeout. Conceptually:

~~~text
expiresAt = lastAccessTime + maxIdleTime
~~~

When a session is used according to repository policy, lastAccessTime can be updated. On save, the repository must apply the updated TTL. If a custom repository saves the hash but forgets to refresh the TTL, users can be logged out prematurely. If it forgets to set a TTL, sessions may live indefinitely.

Distinguish between:

- **Logical expiration:** the session is no longer valid based on inactivity duration.
- **Physical deletion:** the key or record is removed from the data store.
- **Expiration event:** a notification emitted when the data store detects an expired key.

Do not rely on expiration events to enforce access control. findById must verify session validity per the repository contract, even if the physical key or auxiliary index has not yet been cleaned up.

With Redis, key expiration may be processed later than the target timestamp. With JDBC repositories, cleanup may run on a schedule. Regardless of the data store, keep expiration validation independent from background data cleanup.

## 9. Proper Reactive Error Handling

A well-designed repository separates business misses from infrastructure errors:

| Situation | Appropriate Representation |
|---|---|
| Session does not exist | Mono.empty() from findById |
| Session has expired | Mono.empty() or invalid outcome per contract |
| Redis timeout | onError |
| Redis authentication failure | onError and configuration alert |
| Serialization failure | onError, log data compatibility error |
| Saving session fails | onError; do not emit ID as if save succeeded |
| Request cancelled | Cancellation propagates to Publisher if client supports it |

Do not write:

~~~java
return repository.findById(id)
        .onErrorResume(error -> Mono.empty());
~~~

This snippet turns every Redis failure, network failure, and serialization error into “session not found”. The system may assume the user logged out or create a new session while the data store is actually failing.

Use onErrorResume only for clearly identified errors with a safe fallback. If a session store error prevents verifying login state, sensitive APIs should fail explicitly per system policy—typically with a server error rather than proceeding as anonymous.

### Timeouts and Retries

You can apply timeouts to repository operations:

~~~java
return repository.findById(id)
        .timeout(Duration.ofMillis(500));
~~~

Retries should apply only to classified transient errors and with bounded attempts:

~~~java
return repository.findById(id)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransientRedisFailure));
~~~

Do not retry all errors. Do not retry authentication errors, schema errors, or deserialization failures as if they will heal on their own. In particular, createSession may generate a new ID; blind retries can create multiple sessions. For save/delete, retry only when the implementation's semantics and idempotency are confirmed.

## 10. Do Not Subscribe Manually and Do Not Block the Pipeline

Three common mistakes break reactivity:

**Calling subscribe() inside the repository**

~~~java
public Mono<Void> save(Session session) {
    redis.save(session).subscribe();
    return Mono.empty();
}
~~~

The inner Publisher runs independently of the outer pipeline. WebFlux can complete the response before data is saved, errors are detached from the request, and cancellation no longer controls the operation.

Return the publisher to the caller instead:

~~~java
public Mono<Void> save(Session session) {
    return redis.save(session);
}
~~~

**Calling block()**

~~~java
Session session = repository.findById(id).block();
~~~

This command waits synchronously, can block the event loop, and degrades concurrency.

**Using a blocking API and wrapping it in Mono**

~~~java
return Mono.just(jdbcTemplate.queryForObject(sql, mapper));
~~~

The JDBC query already ran before the Mono was constructed. Mono.just does not make I/O non-blocking.

If you must integrate a legacy blocking API during a transition period, isolate the call using Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic()). This is only a bridge to avoid blocking the event loop; the underlying operation still blocks, consumes threads, and is not a true reactive repository. For WebFlux sessions, prefer ReactiveSessionRepository and reactive clients.

## 11. Ordering, Atomicity, and Concurrent Updates

A session can be accessed by multiple concurrent requests, such as multiple browser tabs or client retries. If a custom repository overwrites the entire snapshot, an older request can clobber newer updates.

Example:

1. Request A loads session version 4.
2. Request B also loads version 4.
3. B updates locale and saves version 5.
4. A updates another attribute and saves the stale snapshot.
5. If the repository overwrites the whole session, B's change can be lost.

Ways to mitigate this risk:

- Avoid storing large mutable objects in sessions.
- Use independent attributes and targeted updates.
- When concurrent writes must be controlled, add versioning with compare-and-set or a Lua script.
- Use proper database transactions if a custom store is a reactive relational store.
- Move business data requiring atomicity into the business database.
- Do not use sessions for payment counters, inventory, or transaction sources of truth.

A sequential reactive chain only guarantees ordering within that single pipeline. It does not lock the session across concurrent requests or multiple instances.

## 12. Integrating a Custom Repository with WebSessionManager

When only wrapping an existing repository, keep the existing WebSessionManager and resolver so the framework continues coordinating the request/response lifecycle.

When replacing the repository completely, ensure WebSessionStore or WebSessionManager configuration uses the new ReactiveSessionRepository. The exact registration mechanism depends on the Spring Framework/Spring Session version; check your project version's API and avoid accidentally creating a second manager.

Integration principles:

- WebSessionManager has a single, clear session management path.
- The new repository fulfills the full reactive create/find/save/delete contract.
- The resolver remains the sole component reading and emitting session IDs.
- Sessions are saved before response commit.
- If save fails, the error propagates into the commit phase; never issue an ID pointing to unsaved data.
- Invalidating must delete the session and auxiliary data.
- Instances share the same namespace, serializer, and timeouts.
- Do not simultaneously register @EnableRedisWebSession and an independent repository/manager with overlapping responsibility without explicit configuration control.

Never write cookies directly from the repository. The repository manages data; the resolver manages client identifiers. Keeping this boundary prevents issuing IDs before sessions are saved or emitting cookies with the wrong Domain/Path.

## 13. Principal Index and Administrative Features

Some applications need to find all sessions for a principal to display devices or revoke sessions. Do not assume every reactive Redis repository shares the same index API as the Servlet model's RedisIndexedSessionRepository. Check the implementation and version in use.

If the reactive repository does not provide a principal index, you can build a secondary index using ReactiveRedisOperations. When doing so:

- Use a server-authenticated principal name.
- Normalize identifiers and avoid putting personal data in keys unnecessarily.
- Update indexes alongside session save/delete.
- Set TTLs or run cleanup to purge stale session IDs.
- Handle principal renames and expired sessions.
- Verify ownership before revoking sessions.
- Use atomic operations when updating session keys and indexes if high consistency is required.

Never take a principal name straight from a request and use it as a key. Avoid returning raw session IDs in admin APIs when a separate handle can be used. Every session listing or revocation endpoint needs proper authorization and auditing.

## 14. Testing a Reactive Repository

Unit tests should use StepVerifier to assert Mono signals rather than calling block() in core test logic.

Example verifying a found session:

~~~java
StepVerifier.create(repository.findById(sessionId))
        .assertNext(session -> {
            assertThat(session.getId()).isEqualTo(sessionId);
            assertThat(session.getAttribute("app.locale"))
                    .isEqualTo("vi-VN");
        })
        .verifyComplete();
~~~

Testing a missing session:

~~~java
StepVerifier.create(repository.findById("missing-session"))
        .verifyComplete();
~~~

Testing error propagation:

~~~java
StepVerifier.create(repository.save(session))
        .expectError()
        .verify();
~~~

Do not test only return values. Confirm that operations are actually subscribed to and complete before response commit.

### Integration Tests with Real Redis

Use a test Redis instance or Testcontainers to verify:

| Test Case | What to Verify |
|---|---|
| Create and save | Session is persisted and can be retrieved |
| Find miss | Nonexistent ID returns Mono.empty |
| Update | Updated attributes persist accurately |
| Delete | Session and auxiliary indexes are removed |
| TTL | Session expires according to maxIdleTime |
| Serialization | Read-back data matches expected types and schema |
| Redis outage | Errors propagate instead of turning into empty |
| Timeout | Pipeline terminates within configured limit |
| Cancellation | Request cancellation does not leave detached background subscriptions |
| Concurrent update | No unexpected lost updates beyond accepted policy |
| Cross-instance | Node A saves, node B reads the same session |
| Response commit | Cookie/header is issued only when save succeeds |

WebTestClient tests HTTP flows and response resolvers; StepVerifier tests publishers at the repository layer. Both test types complement each other.

### Detecting Blocking Calls

You can use BlockHound in tests or test environments to detect certain blocking calls on Reactor threads. Results require analysis because some libraries have special internal behavior. BlockHound does not replace code review, but it helps catch accidental JDBC, Thread.sleep, or blocking API calls inside pipelines.

## 15. Observability and Multi-Instance Operations

When customizing a repository, metrics should reflect performance and reliability without leaking session data.

Useful metrics:

- Counts of create/find/save/delete operations.
- Find miss rate versus find success rate.
- Redis error rates grouped by cause.
- p50/p95/p99 latency per operation.
- Timeout and retry counts.
- Expired or deleted session counts.
- Session payload sizes and attribute counts if safely measurable.
- Connection pool status and Redis health.
- Serialization errors and schema compatibility errors.

Never use session IDs, cookies, tokens, or principal names as metric labels. Logs should use correlation IDs and general outcomes.

In a multi-instance cluster, every node must align on:

- Redis endpoint/cluster and credentials.
- Namespace and key conventions.
- Serializer and schema version.
- Timeouts and TTL refresh behavior.
- SaveMode/FlushMode policies if supported by the repository.
- Index updates and expiration handling.

If one node uses a different namespace or serializer, users can experience intermittent errors depending on which node serves their request. Verify runtime configuration across all instances during rollouts.

## 16. Common Mistakes When Customizing a Repository

| Symptom | Cause | Resolution |
|---|---|---|
| Event loop stalls | Using RedisTemplate/JdbcTemplate or calling block() | Switch to reactive client and chain Publishers |
| Request returns before session is saved | Repository subscribes manually and returns Mono.empty | Return the Publisher for WebFlux to manage |
| Redis outage treated as logout | onErrorResume converts all errors to Mono.empty | Separate misses from infrastructure errors |
| Session never expires | Forgot to refresh TTL or enforce maxIdleTime | Check save and expiration logic |
| Cookie points to nonexistent session | Resolver emits ID before save completes | Let manager finish saving before issuing ID |
| Principal index lingers indefinitely | Delete/expiration fails to clean up index | Update indexes with lifecycle and run cleanup |
| Lost attributes on concurrent requests | Overwriting stale snapshots | Use versioning/CAS or minimize mutable state |
| Instances read inconsistent data | Mismatched namespace/serializer/timeout | Align configuration and test cross-instance |
| Retries create duplicate sessions | Non-idempotent create retried | Design idempotency or do not retry create operations |
| Metric cardinality explodes | Attaching session ID/principal to labels | Use only bounded labels like operation/outcome |

When investigating, verify whether the publisher was subscribed to, whether Redis commands completed, whether errors are emitted or swallowed, whether TTLs are set, and whether responses commit only after successful saves.

## 17. Pre-Release Checklist for a Custom Reactive Repository

- Verified which requirement built-in repository configuration cannot meet.
- Preferred decorator/composition when only metrics, auditing, or validation are needed.
- Repository properly implements the ReactiveSessionRepository contract.
- All I/O uses ReactiveRedisOperations or an equivalent reactive API.
- No imperative RedisTemplate, blocking JDBC, or block() on the event loop.
- No manual subscribe() calls inside the repository.
- Mono.defer used when deferring delegate calls is required.
- Mono.empty represents only nonexistent or expired sessions.
- Redis, timeout, and serialization errors propagate clearly.
- Save completes before WebSessionManager issues a session ID.
- TTL and lastAccessTime update correctly.
- Delete cleans up sessions along with auxiliary indexes/keys.
- Concurrent updates and multi-key atomicity are accounted for.
- Serializers are compatible across versions.
- All instances share the same namespace and configuration.
- Covered by StepVerifier, WebTestClient, real Redis integration tests, and blocking checks.
- Metrics/logs contain no sensitive session IDs, cookies, or principals.

Customizing a repository in WebFlux is not just changing return types to Mono. All I/O must be genuinely reactive, errors and cancellations must stay inside the pipeline, and the full session lifecycle—IDs, TTLs, serialization, indexes, and deletion—must be preserved. Start with built-in configuration or a decorator whenever possible; implement ReactiveSessionRepository yourself only when you need direct control over storage semantics. This keeps WebFlux free of blocking waits and ensures sessions work consistently across requests, instances, and deployments.

## References

- [Spring Session — WebFlux Integration](https://docs.spring.io/spring-session/reference/web-session.html)
- [Spring Session — ReactiveSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/ReactiveSessionRepository.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Framework — Reactive Redis Support](https://docs.spring.io/spring-data/redis/reference/redis/reactive.html)
- [Project Reactor — Mono](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html)
