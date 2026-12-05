# Replacing Redis with JDBC and Verifying Differences in Cleanup and Events

Spring Session lets Servlet applications continue using `HttpSession` while session state is stored in a shared store. Both Redis and JDBC can satisfy the requirement of sharing sessions across multiple application instances, yet their storage mechanisms, expiration, data cleanup, and lifecycle event emission differ. Migrating from Redis to JDBC is therefore not merely swapping a dependency or connection URL. You must verify schemas, serialization, transactions, cleanup, event semantics, performance, and how existing sessions are handled.

This hands-on practice establishes a procedure for replacing a Redis backend with JDBC and verifying operationally meaningful differences. The focus is on understanding logical session expiration, when physical deletion happens, how Redis uses TTL/keyspace notifications, how JDBC uses `EXPIRY_TIME` and a cleanup task, and differences in `SessionExpiredEvent` and `SessionDeletedEvent`. The target outcome is an application using exactly one repository, a test suite runnable against both backends, and an explicit transition decision for existing sessions.

## 1. Objectives and Scope

After this practice, learners should be able to:

- replace Spring Session Redis configuration with Spring Session JDBC in a Servlet application;
- ensure application nodes share the same database/schema and single session repository;
- create, save, restore, extend, invalidate, and expire sessions through real requests;
- distinguish logical expiration from physical cleanup;
- verify JDBC cleanup schedules and Redis TTL/expiration behavior;
- observe create, explicit delete, and expiration events without assuming both backends emit events identically;
- measure impact on the database, Redis, latency, and storage size;
- decide whether to preserve, migrate, or invalidate existing sessions during backend transition.

The scope assumes a Spring Boot Servlet application using Spring Session. If the application uses WebFlux, replace the API/filter model with `WebSession` and `ReactiveSessionRepository`; do not mix Servlet configuration with a reactive session manager.

## 2. Architecture Before and After Replacing the Backend

Before replacement, requests pass through `SessionRepositoryFilter` and the Redis repository:

~~~mermaid
flowchart LR
    C[Browser / HTTP client] --> F[SessionRepositoryFilter]
    F --> A[Spring MVC application]
    F --> R[Spring Session Redis repository]
    R --> X[(Redis shared store)]
    A --> F
~~~

After replacement, the application flow keeps `HttpSession` and the filter, while the repository uses JDBC:

~~~mermaid
flowchart LR
    C[Browser / HTTP client] --> F[SessionRepositoryFilter]
    F --> A[Spring MVC application]
    F --> J[Spring Session JDBC repository]
    J --> D[(Relational database)]
    A --> F
~~~

Typical controllers and services do not need to know whether sessions live in Redis or JDBC. Changes primarily involve dependencies, auto-configuration, connection factory/`DataSource`, schema, and operations. However, do not assume session data already stored in Redis automatically appears in JDBC. The two backends have separate formats, keys/schemas, and lifecycles.

## 3. Inventorying the Current Redis Configuration

Before migrating, document the existing configuration:

- Spring Boot and Spring Session versions;
- Redis session dependencies;
- Redis host/cluster, database index, TLS/ACL, and namespace;
- serializer used for session attributes;
- flush mode/save mode;
- default timeout and per-session custom timeouts;
- how keyspace notifications are configured;
- listeners depending on `SessionCreatedEvent`, `SessionDeletedEvent`, or `SessionExpiredEvent`;
- metrics, alerts, and dashboards sourced from Redis;
- session counts, payload sizes, and read/write traffic.

Locate any places accessing Redis directly instead of through `HttpSession`. If the application reads Spring Session keys manually or relies on internal key names, those parts may break when switching to JDBC. Use only public Spring Session APIs at the application layer; never treat Redis key structure as a business contract.

List all listeners and side effects. For example, a `SessionExpiredEvent` listener might close WebSockets, clean up auxiliary data, or update metrics. If JDBC does not emit events the same way or emits them at a different time, redesign that behavior rather than blindly swapping backends.

## 4. Dependencies for JDBC

The application needs the Spring Session JDBC module and the database's JDBC driver. For Maven, example:

~~~xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

The Spring Session version should be managed by Spring Boot dependency management or the corresponding BOM. Do not arbitrarily combine a Spring Session version misaligned with your Spring Framework/Boot version.

If the project was using Redis sessions, remove the Redis session module from the runtime path when switching completely to JDBC. You can still keep Redis for caching or messaging if the app uses it, but never leave two session repository configurations active together. If both Redis and JDBC session dependencies remain on the classpath, explicitly select the backend via your Spring Boot version's property/auto-configuration or explicit repository configuration.

Do not confuse `spring-session-jdbc` with `spring-boot-starter-jdbc` alone. The JDBC starter provides `DataSource`/`JdbcTemplate`; `spring-session-jdbc` provides the session repository.

## 5. Configuring DataSource and Spring Session JDBC

Example application configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/app
    username: app_session
    password: session_test_only
  session:
    store-type: jdbc
    timeout: 30m
    jdbc:
      initialize-schema: never
      cleanup-cron: "0 * * * * *"
~~~

In production environments, schemas should be managed through reviewed migrations. Hence the example sets `initialize-schema` to `never`. During development or integration tests with ephemeral databases, `always` may be used if appropriate. Verify exact property names and auto-configuration support for your project's Spring Boot version.

The `store-type` property selects JDBC when multiple implementations exist on the classpath. If using explicit `@EnableJdbcHttpSession` configuration, verify that other auto-configuration does not create a second repository or filter. The application should have only one mechanism managing `HttpSession`.

The default timeout can be set in Spring Session configuration. Individual sessions can have different max inactive intervals if the application modifies them explicitly. Do not assume all sessions share the exact same timeout if code contains custom logic.

## 6. JDBC Schema and Migrations

Spring Session JDBC uses two primary tables by default:

- `SPRING_SESSION` stores ID, creation time, last access time, max inactive interval, `EXPIRY_TIME`, and principal name/index data.
- `SPRING_SESSION_ATTRIBUTES` stores serialized session attributes.

The exact schema depends on the database engine. Spring Session provides platform-specific schema scripts; if using Flyway/Liquibase, incorporate the matching schema into version-controlled migrations.

Items to verify:

- primary key and session ID length;
- `EXPIRY_TIME` column and epoch milliseconds unit;
- indexes supporting queries by expiration;
- principal index if the application looks up sessions by principal;
- foreign key between sessions and attributes;
- cascade delete or corresponding attribute cleanup process;
- `SELECT`, `INSERT`, `UPDATE`, and `DELETE` privileges for the runtime account;
- separation of migration privileges from the runtime account if policy requires.

Do not arbitrarily rename columns or alter data types to match business tables. If customizing table names or schemas, configure the repository accordingly and update migrations, monitoring queries, cleanup, and runbooks.

## 7. Selecting Exactly One Repository

With Spring Boot, you can select the JDBC store type via the property supported in your version. Another option is configuring `@EnableJdbcHttpSession` and supplying a `DataSource`. Avoid activating Redis session and JDBC session configurations simultaneously.

Conceptual explicit configuration example:

~~~java
@Configuration
@EnableJdbcHttpSession
class JdbcSessionConfiguration {
}
~~~

If the application has multiple `DataSource` beans, specify which `DataSource` Spring Session should use. Use qualifiers/`@Primary` or appropriate repository configuration so sessions are not accidentally stored in another business database. Examine which transaction manager the JDBC repository uses, and do not assume session saves always participate in the same transaction as business services.

After startup, verify `ApplicationContext` contains only the intended repository and filter. Misconfiguration can let the application boot cleanly while requests read sessions from a different backend than the one you are observing.

## 8. How Do Redis and JDBC Differ When Storing Sessions?

| Aspect | Redis repository | JDBC repository |
|---|---|---|
| Primary data | Redis keys/hashes and auxiliary metadata | `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` |
| Expiration | TTL and expiration-tracking keys | `EXPIRY_TIME` in the record |
| Physical cleanup | Redis expiration and related key/index handling | Cleanup task deletes expired rows |
| Principal lookup | Indexed repository and Redis index | Principal index in JDBC schema |
| Serialization | Configured serializer for Redis session attributes | Attribute serialization mechanism of JDBC repository |
| Transactions | Depends on Redis operations and repository config | Relies on JDBC/`DataSource` and repository transaction behavior |
| Observability | Redis memory, keyspace, TTL, replication | Table/index size, queries, locks, WAL/transaction logs |
| Expiration events | Can rely on keyspace expiration notifications | Scheduled cleanup; event semantics must be verified per implementation/version |

Do not choose JDBC solely because a database already exists. Sessions generate many short reads and writes; a business database may be impacted by connection pools, indexes, transaction logs, and cleanup. Conversely, Redis may offer better latency but requires operating memory, persistence, replication, and keyspace notifications.

## 9. Logical Session Expiration

Spring Session uses last access time and max inactive interval to determine session expiration. If inactivity exceeds the limit, the session is no longer valid even if physical data has not yet been deleted.

The repository must check expiration when looking up sessions. This is especially important for JDBC: rows in `SPRING_SESSION` may remain until the next scheduled cleanup run, yet `findById` must not return an expired session as valid.

Example:

- Session is accessed at 10:00.
- Max inactive interval is 30 minutes.
- Session expires logically after 10:30 if not refreshed.
- The JDBC cleanup job running every minute may delete the row on a subsequent run.

Physical deletion time is not when the session begins to lose validity. Tests must verify those two milestones separately.

## 10. Cleanup in Spring Session JDBC

`JdbcIndexedSessionRepository` provides a cleanup task to delete expired sessions from the database. In common configurations, the default schedule runs every minute; it can be adjusted via `cleanupCron` on the annotation or the corresponding Spring Boot property, such as `spring.session.jdbc.cleanup-cron`.

The cleanup query checks `EXPIRY_TIME` and deletes expired sessions. With the standard schema, a foreign key cascade cleans up related attributes. Verify the actual schema retains this relationship; if a custom schema omits cascade, verify and clean up child data in the right order.

Schedule adjustment example:

~~~yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 */2 * * * *"
~~~

This example runs cleanup on a two-minute cycle. Choose the schedule based on expired session volume, `DELETE` cost, locking, transaction log/WAL volume, and storage requirements. Frequent schedules shrink backlogs faster at higher database load. Infrequent schedules run less often while expired rows persist physically longer.

In a multi-instance cluster, do not assume every node must run cleanup independently. Check the scheduling mechanism and repository configuration for your version; if multiple nodes run simultaneously, the database still bears competing `DELETE` statements. Cleanup can be separated into a dedicated operational task if explicit control is needed.

## 11. Expiration and Cleanup in Spring Session Redis

The Redis repository typically uses TTL to manage expiration. Redis may evict/expire keys when TTL elapses, though physical removal can lag behind logical expiration. Spring Session Redis may use expiration keys and keyspace notifications to detect expired sessions, emit events, and clean up auxiliary structures.

Redis keyspace notifications are configured on the Redis server. Some environments let the application configure notifications; managed Redis may block `CONFIG` commands or require operators to pre-configure them. Check your Redis deployment policy and Spring Session version.

Redis expiration events rely on notification/pub-sub, not a durable queue guaranteeing exactly-once delivery. Disconnected subscribers can miss notifications. Therefore, do not treat a Redis event counter as an absolute audit ledger for every expired session.

Redis and JDBC can achieve the same logical outcome: expired sessions are not restored. Yet how physical data is cleaned up and when expiration is detected differ. That distinction should be reflected in tests and dashboards.

## 12. Creation, Deletion, and Expiration Events

Spring Session has lifecycle events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. How events are emitted depends on the repository implementation and backend.

Distinctions to note:

- Creating a session is distinct from durable save success.
- Logout/invalidation is active deletion.
- Expiration is timeout-based expiry.
- A cleanup job deleting expired records is physical cleanup.
- Redis keyspace notifications may arrive when keys expire physically.

The JDBC cleanup task should not be thought of as an event bus emitting one event for every deleted row. Cleanup deleting rows does not automatically prove the application received a `SessionExpiredEvent` for each session. Likewise, never assume events from Redis and JDBC share the same timing, reliability, or distribution scope.

If the application must close WebSockets, revoke auxiliary tokens, or clean up business data when a session expires, design a dedicated, idempotent, durable mechanism. Never rely solely on expiration events that can be lost or delayed. Requests must check current session state; events assist cleanup and notifications.

## 13. Listener for Observing Events

Listener example:

~~~java
@Component
class SessionEvents {

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        // Increment session creation counter.
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Record active deletion if the event is emitted.
    }

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Record expiration notification if the backend supports it.
    }
}
~~~

Listeners must tolerate duplicate or delayed events. Never perform heavy synchronous work on the event-emitting thread. If calling another service is required, push a message carrying a business ID or event ID to a durable mechanism and let consumers process it idempotently.

Never log session IDs, cookies, or full attributes. If tracing an event in tests is needed, use a synthetic, non-sensitive session ID and only within test environments.

## 14. Shared Test Plan for Both Backends

Create a contract test suite that can run twice:

- A Redis profile using a Redis container.
- A JDBC profile using a PostgreSQL container.

Shared business tests:

1. Create a session via a request.
2. Capture the session cookie.
3. Send the next request and restore attributes.
4. Update an attribute and confirm the next read sees the new value.
5. Logout/invalidate.
6. Replay the old cookie and confirm the session is no longer valid.
7. Test logical timeout.
8. Verify the session is shared across two application contexts if running multiple instances.

Backend-specific tests:

- JDBC: schema, `EXPIRY_TIME`, cleanup cron, foreign key cascade, query plan, and cleaned row count.
- Redis: TTL, expiration keys, namespace, keyspace notifications, principal index, and behavior when subscribers disconnect.

Do not force both backends to exhibit identical internal details. The shared contract is the session behavior required by the application; backend-specific tests verify how each implementation satisfies that contract.

## 15. Using Testcontainers for PostgreSQL

Example PostgreSQL container declaration:

~~~java
@Testcontainers
@SpringBootTest
class JdbcSessionTests {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

}
~~~

With Spring Boot supporting `ServiceConnection`, you need the `spring-boot-testcontainers` dependency. If `ServiceConnection` is unavailable, register `spring.datasource.url`, `username`, and `password` via `@DynamicPropertySource` from the container. Never hard-code host port 5432.

The schema can be created by Spring Session in tests via `initialize-schema=always` or by a dedicated migration. Choose one mechanism; do not let two mechanisms compete.

## 16. Using Testcontainers for Redis

Example Redis container:

~~~java
@Testcontainers
@SpringBootTest
class RedisSessionTests {

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
        registry.add("spring.session.redis.namespace",
                () -> "test:spring-session");
    }
}
~~~

Property prefixes depend on Spring Boot version; verify actual configuration. If testing expiration events, the container must have appropriate keyspace notifications enabled. You can configure the startup command or mount a custom test config file. Never assume the default Redis image enables every notification Spring Session requires.

## 17. Testing JDBC Cleanup

To test cleanup:

1. Create a session with a short max inactive interval.
2. Confirm the session row appears in `SPRING_SESSION`.
3. Wait past `EXPIRY_TIME` using deadline-based polling.
4. Call repository `findById` and confirm the session is no longer valid.
5. Wait for the cleanup task to run or invoke cleanup in the test via supported APIs.
6. Confirm the session row has been deleted.
7. If the schema uses cascade, confirm related attributes have also been cleaned up.

Avoid fixed `Thread.sleep()` calls alone. Use Awaitility or polling assertions with a deadline to wait for state. Tests must separate:

- logical expiry: the repository rejects the session after timeout;
- physical cleanup: data rows are deleted from the database.

If the default cleanup cron is one minute, tests should not wait excessively per test method. In the test profile, configure a shorter schedule or invoke the public cleanup method if your repository version exposes it. Do not depend on unstable internal APIs without noting the exact version.

## 18. Testing Redis Expiration

With Redis, tests should:

1. Create a session with a short timeout.
2. Confirm keys/session metadata exist.
3. Inspect the TTL of the primary key and expiration key per repository/version layout.
4. Wait for TTL expiration and observe session state via the repository.
5. If testing events, register the listener before expiration.
6. Confirm the event arrives within the test time limit.
7. Intentionally disconnect the subscriber in a separate test to demonstrate notifications can be missed.
8. Verify secondary indexes are handled per implementation behavior.

Never run broad `KEYS` or `FLUSHALL` commands in test suites sharing Redis. Use isolated test namespaces and clean up by namespace. When inspecting internal TTLs, pin the Spring Session version because key layout is an implementation detail.

## 19. Verifying Event Differences

Write a test listener that collects event types without storing real session IDs:

~~~java
class RecordingSessionEvents {

    private final BlockingQueue<String> events =
            new LinkedBlockingQueue<>();

    @EventListener
    void created(SessionCreatedEvent event) {
        events.add("created");
    }

    @EventListener
    void deleted(SessionDeletedEvent event) {
        events.add("deleted");
    }

    @EventListener
    void expired(SessionExpiredEvent event) {
        events.add("expired");
    }

    String awaitEvent(Duration timeout) throws InterruptedException {
        return events.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
~~~

Test explicit invalidation and timeout as two separate cases. Do not apply an identical assertion to both Redis and JDBC like “every expired session always emits exactly one SessionExpiredEvent”. First, verify event semantics for your specific repository version; then write assertions matching the actual contract.

If business requirements demand reliably noticing every expired session, consider a dedicated expiration registry/outbox or reconciliation job. Never turn Spring Session events into the sole trigger for business logic that cannot tolerate missed events.

## 20. Comparing Cleanup Outcomes

| Check | Redis | JDBC |
|---|---|---|
| Logical expiration time | Per session timeout | Per `EXPIRY_TIME` and timeout |
| Physical key/row deletion | Redis TTL/expiration behavior | Scheduled cleanup task |
| Can lag behind logical expiry | Yes | Yes, per cleanup schedule |
| Backlog tracking | Keys/indexes by namespace and backend metrics | Rows with past `EXPIRY_TIME` |
| Expiration events | Usually tied to keyspace notifications | Do not infer from cleanup SQL; verify event behavior per version |
| Load impact | Redis CPU, memory, replication, notifications | SQL `DELETE`, indexes, locks, WAL/transaction logs |
| Key tests | TTL, notifications, index cleanup | `EXPIRY_TIME`, cleanup cron, cascade |

Do not compare Redis key counts directly to JDBC row counts. Redis may store multiple auxiliary keys per session; JDBC stores separate attribute rows. Compare logical session counts or results through repository APIs rather than unnormalized physical entry counts.

## 21. Active Deletion Events and Logout

Logout usually invalidates the session, leading to `deleteById` or an equivalent operation. This differs from timeout expiration. Test separately:

- successful logout: the old session ID cannot be restored;
- delete event: listeners receive the event if the implementation emits it;
- cleanup: logout must not require waiting for expiration cleanup to take effect;
- multi-instance: other nodes must also reject the invalidated ID;
- backend outage: if deletion fails to complete, deleting the browser cookie must never be treated as proof the session was revoked.

Both Redis and JDBC must satisfy the repository invalidation contract. Specific events and event delivery mechanisms must be tested separately.

## 22. Transitioning Existing Sessions

When switching the backend from Redis to JDBC, cookies may still carry the same session ID while JDBC has no matching record. Subsequent requests will therefore be treated as sessionless, requiring users to re-authenticate.

There is no default automatic mechanism that migrates all live sessions from Redis to JDBC merely by changing properties. Never copy Redis keys directly into SQL rows; schemas, metadata, indexes, expiry, and serialized attributes differ.

Options:

| Strategy | When Appropriate | Limitations |
|---|---|---|
| Invalidate all sessions and require re-login | Simple transition, re-login acceptable | User disruption and login bursts |
| Batch migration with custom tooling | Need to retain some sessions and control formats | Must understand serialization, metadata, expiry, principal index, and consistency |
| Temporary dual read/write | Very large systems requiring zero-disruption cutover | Complex, split-brain prone, requires clear sunset plan |

If migrating sessions with custom tooling, pause or synchronize writes during snapshotting, map all metadata, skip expired sessions, never restore revoked sessions, validate attributes, and only then shift traffic. Always maintain a rollback plan. For most applications, notifying users to sign in again and creating fresh sessions carries far less risk.

## 23. Safe Backend Cutover Deployment

A practical rollout plan:

1. Measure the Redis baseline: estimated active sessions, creation rate, latency, memory, and errors.
2. Prepare JDBC schema/migrations and runtime privileges.
3. Configure a test/staging environment using JDBC.
4. Run contract tests and backend-specific cleanup/event tests.
5. Measure query latency, connection pool usage, table/index growth, and cleanup cost.
6. Decide how to handle old sessions: invalidate, controlled migration, or dual operation.
7. Deploy the JDBC configuration to a canary or during a maintenance window.
8. Verify fresh logins, session round-trips, logout, expiry, and multi-instance behavior.
9. Monitor login failures, creation rates, database load, and cleanup backlog.
10. Open full traffic and retain old Redis session data for the approved rollback window, if policy permits.
11. Once the rollback window closes, clean up old Redis session data within the confirmed namespace.

Never let part of the application use Redis and another part use JDBC without explicit routing/consistency mechanisms. If nodes serve the same cookie while using different repositories, users will experience erratic login/logout behavior depending on which node handles their request.

## 24. Performance and Operational Cost Evaluation

Redis typically offers low latency for key/value operations while requiring management of memory, eviction, replication, persistence, and notifications. JDBC leverages relational databases and existing backups/monitoring, but session workloads can increase short transactions, index updates, row locks, WAL volume, and cleanup `DELETE`s.

Measure at minimum:

- p50/p95/p99 latency of find/save/delete;
- repository requests per second;
- pool active/idle/wait counts and connection acquisition time;
- database CPU, IOPS, lock waits, deadlocks, and transaction logs;
- row counts in `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`;
- expired backlog and rows cleaned per run;
- Redis memory, evictions, replication lag, and expiration processing;
- serialization and timeout errors.

Do not conclude JDBC is slower or faster than Redis from local benchmarks alone. Payloads, database topology, network, connection pools, indexes, transaction isolation, and contending workloads all matter.

## 25. Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Session lost on next request after login | Node uses wrong repository or broken JDBC schema | Check cookie, store type, DataSource, and round-trip |
| App boots but session tables missing | Schema initialization/migration has not run | Check migrations and permissions |
| Session expired yet rows remain | Cleanup task has not run yet or failed | Check `EXPIRY_TIME`, cron, and cleanup logs |
| JDBC cleanup spikes DB load | Schedule too aggressive or large backlog | Measure `DELETE`s, indexes, batching, and schedule |
| `SessionExpiredEvent` not reaching listener | Backend/version differs in event semantics or missing notifications | Check implementation, Redis notifications, and event tests |
| Events counted multiple times | Multiple nodes receive the same notification | Clarify event delivery scope and deduplicate |
| Redis key count differs from JDBC row count | Auxiliary keys, attributes, and schemas differ | Compare logical sessions via repository |
| JDBC restore resurrects old sessions | Backup predates logout/revocation | Scoped invalidation or check credential/session version |
| Session attributes fail to deserialize | Incompatible formats/classes | Migrate or require re-login |
| One node reads it, another does not | Differing config, schema, serializer, or namespace | Compare configurations across all instances |

## 26. Acceptance Checklist for Replacing Redis with JDBC

- [ ] Current Redis configuration and dependent listeners documented.
- [ ] Spring Session JDBC and JDBC driver dependencies at compatible versions.
- [ ] Redis session repository no longer enabled concurrently.
- [ ] All application nodes share the same `DataSource`, schema, and table configuration.
- [ ] `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` schemas accurate with required indexes/foreign keys.
- [ ] Migrations and runtime privileges verified.
- [ ] Session creation, saving, restoration, updating, and invalidation succeed.
- [ ] Logically expired sessions are never restored.
- [ ] JDBC cleanup deletes expired rows on the chosen schedule.
- [ ] Related attributes are cleaned up properly.
- [ ] Created/deleted/expired events verified against actual implementation/version.
- [ ] Business logic does not rely on expiration events as durable messages if missed events are unacceptable.
- [ ] Multi-instance round-trip and revocation tests pass.
- [ ] Decision made on invalidating vs. migrating old sessions.
- [ ] Latency, pool usage, database load, and cleanup backlog measured.
- [ ] Canary, rollback plan, and re-login communication prepared if needed.

## 27. Practice Conclusion

Replacing Redis with JDBC changes the session repository and operational model, not just a URL. The application contract should stay the same: sessions are created, restored, updated, expired, and invalidated safely. Yet physical cleanup, TTLs, event delivery, and backend costs can differ substantially.

Redis relies on TTLs and expiration/keyspace notification mechanisms to process expiration state and related events. JDBC stores `EXPIRY_TIME` in the session table and uses a scheduled cleanup task to delete expired data. A JDBC record may remain in the table after logical expiration; a Redis notification may arrive late or be missed if subscribers disconnect. Therefore, check session state through the repository, measure cleanup separately, and never use events as the single source of truth for critical business logic.

During a backend transition, never assume old sessions migrate automatically. Without a thoroughly designed, tested, and reconciled migration pipeline, invalidating old sessions and asking users to sign in again is usually the safer, more operable option. Ultimately, accept the cutover only once every instance uses the same JDBC repository, session round-trips and revocations succeed, expiration/cleanup are observable, and operations has a runbook for leftover session data in the old Redis store.

## References

- Spring Session – JDBC configuration: https://docs.spring.io/spring-session/reference/configuration/jdbc.html
- Spring Session – Redis configuration: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Session – HttpSession integration: https://docs.spring.io/spring-session/reference/http-session.html
- Spring Session – API and session events: https://docs.spring.io/spring-session/reference/
- Redis – Keyspace notifications: https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/
- Spring Boot – Externalized configuration: https://docs.spring.io/spring-boot/reference/features/external-config.html
