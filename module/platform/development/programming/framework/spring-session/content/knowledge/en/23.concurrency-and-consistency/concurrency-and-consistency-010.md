# Sessions on Replicas, Replication Lag, and Stale Data

Spring Session allows multiple application instances to share `HttpSession` state through Redis, JDBC, or a compatible repository. However, "sharing one store" is not enough to guarantee every request reads the latest version of data. If the datastore has a primary/replica topology with asynchronous replication, one request can write a session to the primary and the next request can read from a replica that has not caught up yet.

Session data often holds authentication details, principals, access permissions, workflow state, and last access timestamps. A stale read can erroneously log a user out, keep accepting a revoked session, lose updates, or show inconsistent state across instances. Therefore, you must design session read/write paths according to consistency requirements, understand replication limits, and test lag/failover scenarios.

## 1. Distinguishing Application Replicas and Data Replicas

A multi-instance system typically has two kinds of replicas:

| Replica Type | What Is Replicated | Goal |
|---|---|---|
| Application replica | Spring Boot process, configuration, and code | Increase serving capacity, scale horizontally |
| Data replica | Redis/database data replicated from primary | Increase read capacity or provide standby on node failure |

Multiple application replicas can connect to the same primary session store. In that case, sessions are shared via the common datastore and nodes can read the same state.

If the session store itself also has replicas, each data replica can experience replication lag. One application instance might read the primary while another reads a replica. As a result, two requests carrying the same session cookie can observe two different states.

Conceptual diagram:

```mermaid
flowchart TB
    LB["Load balancer"] --> A["Spring app A"]
    LB --> B["Spring app B"]
    A --> P[("Session store primary")]
    B --> R[("Session store replica")]
    P -->|"Replication"| R
```

This diagram illustrates a risky situation: writes and reads do not pass through a common data path capable of providing read-after-write consistency.

## 2. Where Is the Session Read and Written in the Request Lifecycle?

In Servlet applications, Spring Session replaces container-local session storage with `SessionRepositoryFilter` and a `SessionRepository` such as Redis or JDBC.

A typical request:
1. The browser sends a cookie containing the session ID.
2. Spring Session resolves the ID and calls the repository to find the session.
3. Spring Security may read `SecurityContext` from session attributes.
4. Controllers and services read or update attributes.
5. Spring Session saves changes according to configured `FlushMode` and `SaveMode`.
6. The response returns to the client; the next request may hit another instance.

These reads and writes can happen multiple times during a single request. Crucially, the repository must use the right data source for the entire lifecycle. If `findById` reads a replica while `save` writes to the primary, the next request may fail to see data just saved.

For security sessions, the read path is just as critical as the write path. A logout is meaningful only if subsequent requests cannot restore a revoked context from a stale copy.

## 3. What Is Replication Lag?

Replication lag is the delay between when the primary accepts a change and when a replica applies that change.

Example:
- At time T0, the primary saves a new session.
- At T1, the application sends a response containing the session ID cookie.
- At T2, the next request routes to an instance reading from a replica.
- At T2, the replica has not yet received or applied the change from T0.
- `findById` on the replica returns no session found.

This is a read-after-write violation: a read immediately following a write in the same logical flow fails to see what was just written.

Replication lag can come from network latency, heavy write load, slow checkpoints or log replay, a restarting replica, saturated I/O, or failover transitions. Lag can spike sharply during incidents even if it is normally only a few milliseconds.

Never treat replication lag as a fixed constant. The system must measure lag, alert on thresholds, and define behavior when thresholds are exceeded.

## 4. Which Session Data Is Most Vulnerable?

Session attributes carry varying levels of risk:

| Data | Consequence of Reading Stale Copy |
|---|---|
| `SPRING_SECURITY_CONTEXT` | User may appear anonymous or retain old permissions |
| Logout/revocation state | A revoked session may still be accepted |
| `lastAccessedTime` | Timeouts may be miscalculated or sessions treated as stale |
| Cart/workflow state | Lost updates or displaying an old step |
| Newly added session attribute | Next request fails to see newly written data |
| Principal index | Session lookup by user may miss or return stale results |
| Expiration/event data | Cleanup and lifecycle handling may be delayed |

Sessions should never be the sole source of truth for critical business transactions. Orders, payments, balances, and resource ownership belong in a business store with matching transactions and consistency rules.

## 5. Redis Replication and the Session Store

Redis replication typically runs asynchronously: the primary processes write commands first, then streams changes to replicas. Replicas can serve reads if clients are configured to do so, but read data can lag behind the primary.

With Spring Session Redis:
- Session writes are sent to the primary.
- If a client reads from a replica, `findById` can observe an earlier state.
- A newly created session may not yet exist on the replica.
- Newly updated attributes may not yet be reflected.
- Deletes or TTL changes may not yet be applied on the replica.
- Principal indexes may not reflect the latest changes yet.

The Redis repository does not automatically turn asynchronous replication into strong consistency. Using `RedisIndexedSessionRepository` instead of a non-indexed repository enables principal lookups and index/event handling, but does not eliminate replication lag in the Redis topology.

For authentication sessions, the general recommendation is to route both session reads and writes to the primary or an equivalent read-after-write source, unless the application explicitly tolerates stale data and has safeguards in place.

## 6. Configuring Lettuce to Prefer Reading from the Primary

Spring Data Redis with Lettuce allows configuring read routing via `ReadFrom`. In topologies with replicas, ensure the session connection factory is not configured to read from replicas.

Configuration skeleton example:

```java
@Bean
LettuceConnectionFactory sessionRedisConnectionFactory(
        RedisSentinelConfiguration sentinelConfiguration) {

    LettuceClientConfiguration clientConfiguration =
            LettuceClientConfiguration.builder()
                    .readFrom(ReadFrom.MASTER)
                    .build();

    return new LettuceConnectionFactory(
            sentinelConfiguration,
            clientConfiguration
    );
}
```

This illustrates a Sentinel topology and Spring Data Redis versions offering this constructor. Adapt to your exact version and topology (standalone, Sentinel, or Cluster). For a session store, do not select `REPLICA` or `REPLICA_PREFERRED` just to offload reads if you need read-after-write for login, logout, and session revocation.

If your application shares a single Redis connection factory between low-sensitivity read caches and sessions, consider separating the connection/session store configuration. A replica-read policy suitable for a product cache is not necessarily safe for `SecurityContext`.

## 7. JDBC Primary/Replica and Routing DataSources

With Spring Session JDBC, the repository uses a `DataSource` to read and write session tables. If the application uses `AbstractRoutingDataSource` or a query-splitting proxy, session reads can be unintentionally routed to a read replica.

A common scenario:
- Session `INSERT` or `UPDATE` goes to the primary.
- Session `SELECT` goes to a replica because the transaction was marked read-only or matched a routing rule.
- The replica has not replayed the write transaction yet.
- The next request fails to find the session or sees stale attributes.

For a session repository, do not classify every `SELECT` as replica-safe. A session query may need to immediately observe a just-committed write, or observe the latest logout/revocation.

When multiple `DataSource` beans exist, dedicate one to Spring Session with `@SpringSessionDataSource` and point it to the writer endpoint. Business repositories can still use separate read/write routing, while the session repository gets a clearly defined, consistent connection path.

## 8. Example Separating the Session DataSource from Read Routing

Configuration example:

```java
@Configuration(proxyBeanMethods = false)
public class SessionDataSourceConfiguration {

    @Bean
    @SpringSessionDataSource
    DataSource sessionDataSource(
            @Value("${app.datasource.session.writer-url}") String url,
            @Value("${app.datasource.session.username}") String username,
            @Value("${app.datasource.session.password}") String password) {

        return DataSourceBuilder.create()
                .url(url)
                .username(username)
                .password(password)
                .build();
    }
}
```

Configure `writer-url` to target the primary/writer endpoint or an endpoint with database-guaranteed read-after-write semantics. Never point the session repository at a read load balancer that picks replicas based on load.

If the application uses multiple transaction managers, verify Spring Session's transaction manager is bound to the exact session `DataSource`. An underlying routing `DataSource` can still steer queries to a replica; a bean qualifier only selects the bean, it does not guarantee the target is the primary.

## 9. Failure Scenario: Login Succeeds, Next Request Becomes Anonymous

A common flow:
1. The user submits credentials to Node A.
2. Spring Security authenticates successfully and stores `SecurityContext` in the session.
3. Spring Session writes the session to the primary.
4. The response returns the session ID cookie.
5. The next request hits Node B.
6. Node B reads the session from an out-of-sync replica.
7. The repository returns no session or stale data.
8. Spring Security treats the request as unauthenticated.

The typical symptom is login succeeding while the very next request redirects back to login or returns 401/403. The issue may appear only right after login, when requests switch nodes, or under heavier load.

Mitigations:
- Read sessions from the primary.
- Use identical repository/namespace and cookie configurations across all instances.
- Ensure session writes finish before the response commits per filter configuration.
- Do not route session reads to replicas under a generic routing rule.
- Test the immediate post-login request routed through a different instance.

Sticky sessions may reduce how often the symptom appears if the request returns to the login node, but they do not solve read-after-write when that node also reads replicas or during failovers.

## 10. Failure Scenario: Logout Happens Yet the Session Is Still Accepted

Logout typically invalidates the session or deletes session data from the repository. If a subsequent request reads from a replica that has not received the delete yet, the replica may still hold the old record.

For Spring Security, this risk is worse than displaying stale UI data: `SecurityContext` can still be restored from outdated state if the read path permits it.

Workflow to guarantee:
1. Logout deletes or revokes the session at the authoritative source.
2. Protected requests read state from a source with appropriate consistency.
3. If using a separate admission/revocation store, check revocation status before sensitive operations.
4. WebSocket close or cleanup events may arrive late, so they must never be the sole access control layer.

Do not rely on cookies being cleared in the browser. Old cookies can be replayed, copied, or already in flight inside concurrent requests. Authentication decisions must rest on authoritative server-side state.

## 11. Failure Scenario: Session Updates Lost or Overwritten

Replication lag produces one form of stale data; it differs from lost updates caused by two concurrent writers. Two requests can read the same session, each modify an attribute, and write in different orders. If one writes its entire stale state after the other, newer changes can be overwritten.

Causes to distinguish:
- Replica has not received changes yet: stale read.
- Two requests concurrently edit one session: concurrent update.
- `SaveMode` rewrites more attributes than necessary: write amplification or attribute overwrite.
- `FlushMode` governs write timing: changes may not have been pushed to the store yet.
- Failover loses writes already acknowledged by primary: durability/RPO issue.

`SaveMode.ON_SET_ATTRIBUTE` can reduce rewriting unchanged attributes, but it does not turn concurrent requests into serialized transactions. `FlushMode.IMMEDIATE` pushes changes earlier, but it does not guarantee replicas have received data before the next request.

Handle stale reads, concurrent updates, and replication durability as three separate engineering problems.

## 12. TTL, Expiration, and Replication

Spring Session typically determines session lifetime from `maxInactiveInterval`. In Redis, keys have TTLs; in JDBC, the repository stores expiry metadata and a cleanup task deletes expired rows.

When replicas exist:
- TTL changes or delete operations must replicate.
- Replicas may not reflect the latest expiration/delete yet.
- Expiration events may fire later than the logical timeout.
- Physical cleanup may run after the repository already considers the session expired.
- Reading from a replica can expose stale state during the lag window.

Never equate "key still exists" with "session is still valid." The repository must evaluate timeout per its semantics. However, if the repository is reading from a replica, the inputs to that check may themselves be stale.

For security sessions, reading from the primary remains the simplest and safest option. For ultra-strict systems, verify revocation/expiration status from a suitably consistent source before granting access.

## 13. Failover Can Lose Acknowledged Writes

Reading from the primary solves read-after-write while the primary is healthy, but it does not solve every failover scenario.

In asynchronous replication:
1. The primary accepts and acknowledges a write.
2. The write has not yet been applied by replicas.
3. The primary crashes.
4. A replica is promoted to primary.
5. The last write may be missing on the new primary.

Consequences:
- Newly created sessions may vanish.
- Recent logouts or revocations may be lost.
- Permission changes or session attributes may revert to an older version.
- Admission state may go out of sync with the session repository.

This is a durability and recovery point objective (RPO) problem, not just read routing. Evaluate your Redis/database replication, persistence, failover policies, and acceptable data-loss bounds.

Redis offers mechanisms like `WAIT` to wait for a number of replicas to acknowledge a write, though that is not an absolute consensus or durable commit guarantee across all failure modes. With databases, synchronous replication or quorum mechanisms can be configured depending on the engine, trading off latency, availability, and specific semantics.

## 14. Setting Consistency Requirements by Operation Type

Not every session read requires identical consistency. Categorize them:

| Operation | Preferred Consistency Level | Reason |
|---|---|---|
| After login | Read-your-writes | Next request must see the new session and `SecurityContext` |
| After logout | Strong/latest state or revocation check | Avoid re-accepting a revoked session |
| After session ID rotation | Read-your-writes | New ID must resolve; old ID must no longer work |
| Temporary cart updates | Business-dependent, must handle concurrent updates | Eventual consistency may be acceptable if data doesn't corrupt |
| Reading non-sensitive display info | Stale reads may be tolerable | Lower risk when data does not control access |
| Checking session validity | Authoritative source | Authentication decisions must not rely on stale copies |

If you cannot classify them, treat the session repository as high-consistency data because it can carry identity and access privileges.

## 15. Read Strategies: Primary, Replica, or Read-Your-Writes

There are three broad strategies:

**Read from primary for all session operations.** This is the simplest way to achieve read-after-write while the primary is healthy. It increases read load on the primary, yet is easy to reason about and test.

**Read from replicas for sessions.** Only suitable if stale data is acceptable, session reads do not decide authentication/revocation, and lag handling exists. Typically unsuitable for authentication sessions.

**Read-your-writes routing.** After a request writes a session, subsequent requests for that session pin reads to the primary until replicas catch up. This is complex: it requires version tokens or bounded-time affinity, handling multiple instances, failover, and logout. It still requires primary reads for sensitive operations or whenever replica catch-up cannot be proven.

Never implement read-your-writes solely via sticky sessions if nodes can still pick different replicas. You need a shared consistency signal with clear semantics.

## 16. Configuring and Controlling the Read Path in Applications

Configuration guidelines:
- Use a dedicated connection factory for sessions if business caches need replica reads.
- With Lettuce, verify `ReadFrom` and pin session reads to master/primary.
- With JDBC, point the session `DataSource` to the writer endpoint; avoid routing `SELECT` queries to read replicas.
- Never place a session repository behind a proxy/load balancer lacking read-after-write guarantees.
- Use identical namespaces, schemas, table names, and serializers across all instances.
- Never fall back to local in-memory sessions when the shared store fails.
- On failover, verify the new node is the writer and all instances adopt the updated topology.
- Set connection timeouts and bounded retries; never retry indefinitely inside a request.

A configuration that is right on one node yet different on another still produces application-level inconsistency. Manage configurations from a single source and check for drift during deployments.

## 17. When Can You Use a Read Replica?

Replicas can fit analytical queries or operational dashboards that do not decide session validity—for example, reporting approximate active session counts. However, those queries must tolerate lag and never be used to allow or deny access.

If displaying a list of logged-in devices, you can show approximate data with a clear last-updated timestamp; actual revocation actions must still write to the authoritative primary/coordinator, and subsequent requests must check the latest state.

Never use replicas to:
- Verify a newly created session ID.
- Confirm logout has taken effect.
- Verify session fixation protection or rotation succeeded.
- Check sensitive permissions from a recently modified `SecurityContext`.
- Make admission decisions for session limits if data can be stale.

Separating reporting queries from the security request path reduces load without weakening authentication decisions.

## 18. Observing Replication Lag and Stale Reads

Monitor both datastore and application layers.

**Redis:**
- Primary/replica roles and link status.
- Replication offset and lag delta between primary/replicas.
- Time from write until replica application.
- Failovers, reconnects, and primary-switch counts.
- Command latency, timeouts, and error rates.
- Keyspace/TTL metrics and session lookup misses.

**JDBC/database:**
- Engine-specific replication/replay lag.
- Primary and replica WAL/LSN or log positions if supported by the database.
- Transaction commit latency.
- Query latency and connection pool metrics.
- Session lookup misses immediately after login.
- Rate of requests treated as anonymous immediately after authentication.
- Logout/revocation propagation delay.

**Spring Session application:**
- Session create/find/save/delete error rates.
- Per-node `findById` miss rates.
- Serialization errors.
- Unusual session timeouts and forced re-login rates.
- Behavioral divergence across application instances.
- Time from logout until subsequent requests are rejected.

Never log session IDs, cookies, access tokens, or full `SecurityContext` payloads. Use masked reference IDs or controlled hashes to correlate events.

## 19. Deliberately Testing Replication Lag

Tests running only on a single primary will not catch stale-replica bugs. You need an environment with a real primary and replica or controlled replication-delay simulation.

**Read-after-write scenario:**
1. Log in through Instance A.
2. Confirm the session was written to the primary.
3. Inject replication lag or pause replica apply.
4. Send the next request immediately after login through Instance B.
5. Verify the session repository reads from the primary and restores `SecurityContext`.
6. In a separate test deliberately configured to read from the replica, confirm the test catches the session miss to prove the risk.

**Logout/revocation scenario:**
1. Create a session and authenticate.
2. Log out on the primary.
3. Keep the replica lagging.
4. Send a request with the old cookie through another instance.
5. Verify the authoritative read path rejects the session.
6. Verify delayed cleanup/socket-close events do not allow sensitive requests to continue.

**Failover scenario:**
1. Create a session or perform logout.
2. Simulate primary failure before the replica receives the last write.
3. Promote the replica.
4. Inspect session state and security behavior.
5. Measure data loss and confirm the system behaves within the chosen RPO.

Use Testcontainers or an integration environment matching production topology. A mock `RedisConnectionFactory` or mock `DataSource` cannot simulate replication lag or failover.

## 20. Handling Session Store Unavailability

Never silently fall back to local sessions when Redis/JDBC primary fails. If one node creates a local session while another uses the shared store, users get different state depending on which node handles each request.

Policies should be explicit:
- For new logins, reject authentication when a durable session cannot be saved.
- For authenticated requests, if session/revocation checks cannot run per security requirements, consider failing closed for sensitive operations.
- Return appropriate service errors and emit metrics.
- Use bounded retries with backoff; avoid synchronized retry storms overwhelming the datastore.
- After failover, verify topology and writer endpoints before resuming saves.
- Never silently clear cookies or mint fresh sessions when the root cause is temporary datastore unavailability.

If a product chooses fail-open for availability reasons, explicitly document the security boundary and add revocation/reconciliation once the store recovers. Never present fail-open as a consistency guarantee.

## 21. Distinguishing Stale Reads from Clock Skew and Concurrent Updates

Three bugs can produce similar symptoms:

| Symptom | Cause | Clue |
|---|---|---|
| Stale read | Replica hasn't received new data yet | Primary has the new version, replica returns the old version |
| Clock skew | Node clocks diverge | Timeouts or timestamps differ despite identical data |
| Concurrent update | Two requests write to the same session | One change gets overwritten based on commit order |

How to diagnose:
1. Record which node handled the request and which actual datastore/Redis node was queried.
2. Compare the same session's state on primary vs. replica using safe diagnostics.
3. Inspect commit timestamps and replication offsets.
4. Check system clocks and database server time.
5. Search for concurrent requests sharing the same session ID.
6. Inspect `SaveMode`/`FlushMode` and save ordering.
7. Reproduce via integration tests with barriers and replication delay.

Never try to fix stale reads by increasing `maxInactiveInterval` or changing `SaveMode` when the real root cause is read routing.

## 22. Consistent Deployment Workflow for Spring Session

A practical deployment workflow:

1. Identify whether sessions hold `SecurityContext`, revocation state, or sensitive data.
2. Designate the primary/writer endpoint as the authoritative read and write source.
3. Separate the session `DataSource`/connection factory from routing used for caches or reporting if needed.
4. Configure Lettuce `ReadFrom.MASTER` or the corresponding writer `DataSource`.
5. Align namespaces, schemas, cookies, serializers, and session timeouts across all instances.
6. Verify session create/find/save/delete hit the intended data nodes.
7. Test read-after-write after login, logout, and session ID rotation.
8. Set replication lag thresholds and failover alerts.
9. Evaluate RPO/RTO and durability of the session store.
10. Maintain a runbook to verify the writer after failover and inspect session state before reopening traffic.

If replicas are needed for reporting, build a dedicated read path and never use its results for authentication decisions. Never let a global read-preference setting silently apply to the session repository.

## 23. Pre-Release Checklist

- All application replicas use the same session repository and namespace.
- Session writes go to the primary/writer.
- Session reads requiring freshness also go to the primary/writer.
- Session `SELECT` statements are not routed to read replicas merely because they are read-only.
- Sticky sessions are not relied upon as a consistency mechanism.
- Logout and revocation are checked against an authoritative source.
- Session ID rotation is tested across multiple nodes.
- TTL, cleanup, and expiration events have explicit policies.
- `SaveMode`/`FlushMode` are chosen for attribute update patterns, not as substitutes for consistency.
- Failover and potential write loss are evaluated against RPO.
- Metrics exist for replication lag, session lookup misses, and logout propagation.
- Integration tests cover lag, stale reads, and primary failover.
- No silent fallback to local sessions occurs when the shared store fails.

Spring Session shares state across application replicas via a repository, yet end-to-end consistency still depends on Redis or database topology and read/write routing policies. Replication lag can cause post-login requests to miss newly created sessions or post-logout requests to read stale state. For authentication and revocation data, use the primary/writer or an equivalent read-after-write guarantee; evaluate failover durability separately, align configuration across all instances, and test stale reads on a realistic topology.
