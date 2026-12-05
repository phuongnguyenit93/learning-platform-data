# Data Replication, Failover, and Bounding Lost Updates

Spring Session lets multiple application instances read and write the same HTTP session state through a shared data store such as Redis or JDBC. When the data store is deployed in a primary-replica or primary-standby model, data is also replicated to standby nodes so the system can continue serving requests when the primary encounters an outage.

Replication and failover improve availability, yet they do not automatically guarantee that every acknowledged write survives every failure mode. Redis replication is typically asynchronous; database standbys can also receive transactions with delay when using asynchronous replication. Consequently, a request may have received an HTTP success response while the latest session update had not yet reached the replica elected as the new primary. You must define RPO/RTO, understand datastore semantics, design safe retries, and avoid storing irreplaceable business data solely inside sessions.

## 1. Distinguishing Three Problems Often Grouped Together as Lost Updates

In a multi-instance system, at least three distinct failure modes occur:

1. **Concurrent lost update:** two requests read the same old value, each modifies its own copy based on that stale value, and the second write overwrites the first request's changes. This is a race condition between writers.
2. **Replication lag or failover data loss:** the primary accepted a write, but the replica had not yet received it; when the primary fails and the replica is promoted, that write can disappear.
3. **Unknown commit outcome at the client:** the datastore or connection drops right after a command is sent. The client does not know whether the command committed, and retrying may duplicate operations.

These three problems require different mitigations. Optimistic locking or atomic updates address concurrent lost updates on business data. Replication mode, persistence, and failover policy govern the survival of acknowledged writes. Idempotency keys handle retries when commit outcomes are ambiguous.

| Problem | Example | Primary Mitigation |
| --- | --- | --- |
| Concurrent lost update | Two tabs update `cartState` simultaneously | Versioning, transactions, atomic updates, or merging |
| Replica has not received write | Redis primary fails right after saving a session | Choose suitable HA/persistence, understand RPO, narrow the replication lag window |
| Ambiguous write outcome | Connection drops right after sending `SET`/commit | Bounded retries, idempotent operations, and state re-verification |

Do not assume that switching to Redis Cluster, enabling Sentinel, or changing `FlushMode` will automatically resolve all three classes of errors.

## 2. Spring Session Architecture with a Replicated Data Store

In a multi-instance deployment, application nodes do not replicate `HttpSession` objects directly to one another. Each node uses a Spring Session repository to read/write state in a shared store. The datastore infrastructure is responsible for replicating data to standbys/replicas and switching roles upon failure.

```mermaid
flowchart TD
    C[Browser / client] --> LB[Load balancer]
    LB --> A[Application node A]
    LB --> B[Application node B]
    A --> R[Spring Session repository]
    B --> R
    R --> P[(Datastore primary)]
    P -. replication .-> S[(Replica / standby)]
    M[HA monitor / Sentinel / DB cluster manager] --> P
    M --> S
    M -. promote on failure .-> S
```

Application nodes must share the same logical endpoint, namespace, schema, serializer, and timeout policy. The logical endpoint may be Redis Sentinel, Redis Cluster, or an HA database writer endpoint. Do not configure one application node to write to the primary while another reads from an independent replica unless weak consistency semantics are explicitly acceptable.

Load balancer sticky sessions do not replace a shared datastore. Sticky routing only tries to send a client's requests to the same application node. When that node fails, requests move to another node; if the session lived only in the old node's heap, state is lost. With Spring Session Redis/JDBC, nodes read sessions from the shared repository and can continue seamlessly after an application node changes.

## 3. Redis Primary-Replica Replication

Redis replication typically operates in a primary-replica model. Applications write to the primary; the primary streams changes to one or more replicas. Replicas may serve certain read queries if the application tolerates stale data, while writes normally go to the current primary.

In the common default configuration, replication is asynchronous. The primary does not necessarily wait for all replicas to receive and apply a write before returning a response to the client. As a result:

- A request saving a session can succeed on the primary.
- A replica is still receiving data or working through its backlog.
- The primary fails before the replica applies that write.
- The promoted replica can lack the most recent writes.

This can force users to log in again, lose wizard progress, or lose temporary attributes in the session. If the application stores important data such as high-value carts, checkout progress, or unlosable drafts in the session, keep the authoritative copy in a business database/service with appropriate durability.

Replication lag is usually measured by time or byte offset by which a replica trails the primary. Lag grows under slow networks, overloaded replicas, heavy primary write rates, or expensive operations running on the replica. A replica that appears healthy at the network level is not guaranteed to be caught up on every write.

## 4. Redis Sentinel and Redis Cluster

Sentinel and Cluster solve different parts of the Redis HA problem:

| Mechanism | Purpose | High-Level Failover Behavior | Key Considerations |
| --- | --- | --- | --- |
| Redis Sentinel | Monitors primary/replicas and coordinates failover for a primary group | Sentinels agree the primary is unreachable, pick a replica, and promote it | Does not turn asynchronous replication into strong consistency |
| Redis Cluster | Partitions data into hash slots across multiple primaries; each shard has replicas | A shard's replica can be promoted when its shard primary fails | Each shard has its own replication; failover and consistency still depend on async replication |
| Manual primary-replica Redis | Replicates data; failover coordinated manually or externally | Operator or orchestrator switches the primary | Prone to config drift or long recovery times without thorough runbooks |

Sentinel is not Redis Cluster and does not partition data by hash slot. Cluster is not a backup mechanism; replicas do not replace independent backups. Both require monitoring replica health, replication offset/lag, memory, persistence, and client connectivity.

Spring applications should connect through the appropriate discovery/HA mechanism instead of pinning to the current primary's IP address. With Sentinel, clients need the Sentinel nodes and logical master name. With Cluster, clients need seed nodes and topology refresh capability.

## 5. Configuring Spring Boot to Connect to Redis Sentinel

Illustrative configuration for an application using Spring Session Redis and Redis Sentinel:

```yaml
spring:
  data:
    redis:
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD}
      sentinel:
        master: session-master
        nodes:
          - redis-sentinel-1.internal:26379
          - redis-sentinel-2.internal:26379
          - redis-sentinel-3.internal:26379
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
      flush-mode: on-save
      save-mode: on-set-attribute
```

Property names may vary across Spring Boot versions; consult your project version's configuration metadata. This example assumes Sentinel is already deployed with a proper quorum and all Sentinel nodes monitor the `session-master` master. Never place passwords directly in committed configuration files.

Every application instance must use the same master name, Sentinel endpoints, namespace, and serializer. After failover, clients must discover the new primary and reconnect. Verify your Lettuce/Jedis version and connection factory setup to ensure the client supports the active topology/discovery mode.

Do not add `@EnableRedisHttpSession` manually if Spring Boot auto-configuration already creates the appropriate repository/filter. Before customizing, inspect the actual repository bean and avoid creating two competing session management configurations.

## 6. Connecting to Redis Cluster

With Redis Cluster, keys are distributed by hash slot. Each shard has a primary and its own replicas. Spring Boot configuration typically takes a list of cluster nodes for topology discovery:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-1.internal:6379
          - redis-2.internal:6379
          - redis-3.internal:6379
      password: ${REDIS_PASSWORD}
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
```

This is a skeleton configuration; verify property prefixes, TLS, ACLs, topology refresh, and client timeouts for your Spring Boot/Redis client versions. Every application node must be able to refresh topology when slots move or a shard primary is replaced.

Do not assume arbitrary multi-key operations in a repository spread freely across slots. Redis Cluster enforces hash-slot rules on multi-key commands and transactions. Spring Session implementations must handle keys compatibly; avoid writing custom code that accesses internal keys directly or assembling raw multi-key Redis commands around unsupported key layouts.

## 7. Replica Reads and Read-After-Write Consistency

Some Redis clients allow routing reads to replicas to offload the primary. For sessions, this choice requires extreme caution. If request A just logged in and saved a session on the primary, and request B immediately reads from a lagging replica, B may miss the session or observe stale attributes.

Common failure scenarios:

- Login succeeds, yet the very next request is treated as anonymous.
- Logout deletes the session on the primary, yet another request reading a lagging replica still sees the prior session.
- A session attribute update is written to the primary, yet the next page reads the old version.
- The session ID was rotated, yet the replica has not received the updated record.

For sessions and authentication state, prefer reading from the primary or using settings that guarantee read-after-write consistency within client/repository capabilities. Do not enable replica-preferred reads purely to cut load without testing login, logout, session fixation, attribute updates, and concurrent request flows.

Async replication can still open a data-loss window on failover even when normal reads always hit the primary. Primary reads eliminate stale reads during normal operation; they do not automatically make failover zero-data-loss.

## 8. Acknowledgements, Replication Lag, and Redis Data-Loss Bounds

A success response from the primary means the primary accepted/executed the command according to that command's semantics. It does not inherently prove that all replicas have received the write or that data has been fsynced to durable storage.

Redis provides the `WAIT` command to wait until a specified number of replicas acknowledge processing prior writes on the same connection, within a timeout. `WAIT` can reduce the probability of losing a write if the primary fails immediately afterward, yet it does not provide strong consistency or an absolute guarantee that writes survive every failover. Replica acknowledgement does not equate to durable fsync.

Newer Redis versions also provide `WAITAOF` for local/replica AOF write acknowledgements. This is an advanced mechanism dependent on Redis version and persistence configuration; evaluate its semantics, latency impact, and client support carefully. Do not assume Spring Session automatically invokes `WAIT` or `WAITAOF` on every session save.

Factors affecting data durability:

- Replica count and network distance to replicas.
- Replication lag and primary/replica load.
- Persistence mode such as RDB, AOF, and fsync policy.
- `min-replicas-to-write`/`min-replicas-max-lag` settings if enabled.
- Timeouts, network partitions, and how Sentinel/Cluster elects a new primary.
- How clients discover the new primary and retry commands.

No single Spring Session property turns Redis HA into a strongly consistent datastore. If you cannot afford to lose a confirmed business transaction, use a datastore and commit policy built for that requirement.

## 9. JDBC Database HA and Standby Replication

With Spring Session JDBC, multiple application instances share a database or a logical writer endpoint. The database engine may use primary-standby replication, synchronous replication, asynchronous replication, or a managed failover service.

| Replication Type | When the Primary Commits | Failover Risk |
| --- | --- | --- |
| Asynchronous | Primary can acknowledge commit before standby receives full WAL/logs | Most recent transactions may be missing on the promoted standby |
| Synchronous | Commit can wait for standby acknowledgement per configuration level | Shrinks the window for losing committed writes, at higher latency and standby/network dependency |
| Synchronous apply/remote apply | Some engines can wait for standby to apply the transaction before acknowledging | Higher latency; exact semantics depend on DB engine and settings |

Not every database uses the same definition of "synchronous." Some modes wait for log receipt on the standby; others wait for flush or apply. Read your database documentation and clarify the failure model guaranteed by your settings. Synchronous replication also does not protect against accidental deletes, logic bugs, replicated corruption, or full-site loss; independent backups remain mandatory.

Applications should connect to the writer endpoint/VIP/managed database endpoint controlled by the HA platform. Do not point Spring Session nodes at a fixed primary IP if that address changes on failover. All instances must use the same schema, table names, isolation policy, and migration version.

## 10. JDBC Connection Pools After Failover

During a database failover, open connections to the old primary may be reset or become broken connections. HikariCP or other pools do not automatically migrate existing connections to the new primary unless the JDBC driver/endpoint supports failover.

Verify:

- The JDBC URL uses an HA endpoint, DNS, or proxy that routes writers cleanly.
- The driver supports reconnect/failover for your database platform.
- The connection pool evicts broken connections and opens fresh ones.
- Validation/keepalive probes detect dead connections promptly without overloading the database.
- In-flight transactions during failover are rolled back or return clear errors.
- Retries happen only at safe boundaries; never auto-retry non-idempotent operations.

A request saving a session may fail while the database switches primaries. Never swallow the exception and pretend the session was saved. Distinguish definite failures from ambiguous commit outcomes; for ambiguous outcomes, re-read state or use idempotency/versioning to decide.

## 11. RPO and RTO for the Session Store

Two metrics to define before choosing an architecture:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss during an incident, typically expressed in time or number of writes.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore service after an incident.

For example, if RPO is 5 seconds, the system tolerates losing up to roughly the last 5 seconds of session updates under the defined failure model. If RTO is 60 seconds, infrastructure must detect the outage, promote a replica, update topology, and restore connectivity within that window.

Session data can carry varying criticality:

| Data in Session | Impact When Lost | How to Handle |
| --- | --- | --- |
| Tab state, search filters | User must reselect options | Can tolerate a larger RPO |
| Multi-step wizard state | User must redo part of the flow | Consider durable draft storage if rework cost is high |
| Authentication session | User may need to log in again | Weigh UX and security policy; never weaken revocation |
| High-value shopping cart | Lost item selections or quantities | Store primary cart in database; keep only cart ID in session |
| Payments, orders, balances | Can cause financial discrepancies | Never use session as primary data source; require transactions/audit/idempotency |

RPO/RTO must be tied to a concrete failure model: process crash, host failure, availability zone loss, network partition, or full region loss. There is no single universal "HA" number covering all cases.

## 12. Spring Session Flush/Save Modes Are Not Replication Guarantees

Spring Session provides `FlushMode` and `SaveMode` to control how and when sessions are written. For instance, `FlushMode.ON_SAVE` typically writes changes at the save step; `IMMEDIATE` requests earlier writes as changes are detected. `SaveMode.ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, and `ALWAYS` determine which attributes are considered for persistence.

These modes affect when data is sent to the datastore and how much data is written. They do not guarantee replicas received the write, do not force database standbys to apply transactions, and do not replace durability policies.

For example, switching to `FlushMode.IMMEDIATE` may push an attribute change to Redis earlier in the request, yet the primary can still crash before the replica receives that change. Likewise, `SaveMode.ALWAYS` may increase serialization/writes without making writes synchronous across nodes.

Pick modes based on application workload and persistence semantics. To reduce failover data loss, configure Redis/database HA and persistence properly and test against realistic failure modes.

## 13. Retries, Idempotency, and Ambiguous Commit Outcomes

When a connection drops mid-write, the client may not know whether the command executed on the primary. Re-sending the command could execute it twice. Setting a specific value in a session can sometimes be idempotent on retry; incrementing, appending, inserting records, or emitting messages is not inherently idempotent.

Principles:

- Retry connections with backoff and jitter, capping attempt count and total elapsed time.
- Never retry indefinitely on a request thread.
- Distinguish pre-send failures, mid-response failures, and unconfirmed post-commit failures.
- Use idempotency keys for business operations with side effects.
- For versioned updates, re-read the version/state before deciding whether to retry.
- If a session save fails, never falsely report overall success if business logic relies on that state.

For example, a user clicks "place order," the server commits the order, and the response is lost during failover. The client retries the request. Without an idempotency key, two orders may be created. This is a business integrity problem to solve in the order service/database, not in Spring Session alone.

## 14. Serializers and Data Compatibility During Failover/Rolling Deployments

Replication transfers stored bytes or records between datastore nodes; it does not transform Java classes or session schemas. If a new-version application node writes an object type that an old node cannot deserialize, even a clean datastore failover can cause request errors when reading the session.

During rolling deployments, old and new versions can read and write sessions concurrently. Therefore:

- Keep session attributes small using stable DTOs; avoid ORM entities or framework-internal objects.
- Manage schema/serialization changes with backward compatibility during rolling windows.
- Include versions inside DTOs when format transitions are needed.
- Preserve ability to read old formats as long as needed, or proactively invalidate sessions on a planned cutover.
- Test session data written by the previous version on the new version, and vice versa if both versions run simultaneously.

Do not confuse replica promotion with an application rollback. The datastore may faithfully recover older bytes while new application code fails to parse them, or vice versa. Also never swap serializers on a single node; all nodes must stay compatible throughout mixed-version rollouts.

## 15. Session Expiration, Indexes, and Events After Failover

Spring Session Redis can rely on TTLs, auxiliary keys, and keyspace notifications to manage expiration, principal indexes, or lifecycle events. When Redis fails over or a subscriber disconnects, Pub/Sub events may be delayed or missed; Pub/Sub is not a durable queue that replays missed messages.

Therefore:

- Verify keyspace notifications and listeners after a primary change.
- Confirm TTLs remain active on the new primary and related keys.
- Never assume expiration/deletion events are delivered exactly once to every instance.
- Tasks driven by events must be idempotent and paired with reconciliation if guarantees are needed.
- Never treat a received event as the sole source of truth when you can re-read repository state.

With JDBC, scheduled cleanup can resume after failover once the connection pool recovers, though in-flight transactions may roll back or finish ambiguously. Verify cleanup jobs, database privileges, expiry indexes, and logs after a database primary switch.

## 16. Failover and Application Recovery Workflow

When the primary datastore fails, a typical sequence unfolds:

1. Monitoring detects the primary is unresponsive or network-partitioned.
2. Sentinel/Cluster/database manager evaluates state and selects an eligible standby/replica.
3. The replica is promoted or the writer endpoint flips to the new primary.
4. Active clients may experience timeouts, connection resets, or topology errors.
5. The connection factory/client detects the change and connects to the new primary.
6. New requests resume reading/writing sessions; some in-flight requests may fail and require safe retry.
7. Monitoring confirms replication, persistence, session lookups, and error rates return to normal.

Do not let individual application nodes independently decide who the primary is. Use one consistent HA control plane and discovery endpoint. If nodes temporarily observe divergent topologies, write errors, redirects, or stale reads can occur.

Operational runbooks should define who is authorized to trigger manual promotion, how to verify the current primary, how to inspect replica lag, when failback is allowed, and how to rejoin the old primary safely. Avoid bringing an old primary back as an independent writer before resynchronizing topology; split-brain can create two diverging branches of data.

## 17. Controlled Failover Testing

An integration test covering only normal session creation/reading does not prove HA. Test failover in a production-like environment.

| Scenario | What to Verify |
| --- | --- |
| Create session, then read from another app node | Shared repository works and the other node restores the session |
| Save session, then inspect replica | Measure replication lag and confirm when the replica receives data |
| Controlled Redis primary stop | Sentinel/Cluster promotes a replica and clients reconnect |
| Failover immediately after a write | Determine whether the just-acknowledged write can be lost under current config |
| Read session immediately after failover | Requests do not suffer stale reads outside chosen policy |
| Logout followed by failover | Revoked session does not resurrect from a lagging replica |
| Database primary failover | Pool evicts stale connections and connects to the new writer |
| In-flight transaction during failover | Rollback/ambiguous outcome is handled safely |
| Client retry after timeout | No duplicated business side effects |
| Rolling deployment during failover | Session serializers/schemas stay compatible across versions |
| Event listener reconnect | Expiration/delete events and indexes are handled or reconciled |
| Replica lag exceeds threshold | Alerts fire and write-limiting policies work as intended |

To measure RPO, issue writes carrying sequence numbers or versions and check which latest write survives failover. To measure RTO, record failure detection time, new primary promotion time, client recovery time, and when session requests stabilize. Never destroy a production primary to test; use a staging environment with synthetic data and approved test plans.

## 18. Observability and Alerting

Monitor at both application and datastore layers.

**Application/Spring Session:**

- Session read/write error rates and repository latency.
- Count of requests hitting Redis/JDBC errors, timeouts, and connection resets.
- Unusual spikes in missing sessions after login or failover.
- Serialization/deserialization errors and schema errors.
- Failed login/logout rates during primary transitions.
- Retry counts and retry outcomes.

**Redis:**

- Replication offset and lag per replica.
- Primary/replica health, Sentinel quorum, or Cluster slot health.
- Failover count, failover duration, and client reconnect metrics.
- Memory, evictions, rejected connections, and persistence/AOF health.
- Keyspace notification listener health and event processing lag.

**JDBC database:**

- Replication lag, standby state, and synchronous commit status.
- Connection pool active/idle counts, connection creation failures, and validation errors.
- Transaction rollbacks, deadlocks, lock waits, and commit latency.
- Query latency for session lookup/save/cleanup.
- Backup status and independent restore verification.

Never use session IDs, cookies, or tokens as metric labels. Use correlation IDs, node IDs, and error categories; anonymize principal data per policy.

## 19. Choosing Architecture by Acceptable Data Loss

| Requirement | Design Approach |
| --- | --- |
| Session holds only recreatable UI state | Redis HA with async replication may fit if a small session-loss window is acceptable |
| Need to minimize disruption duration | Sentinel/Cluster or managed Redis HA, client discovery/reconnect, and failover testing |
| Need to reduce risk of losing recent writes | Evaluate replica acknowledgements, persistence, and sync settings per datastore semantics |
| JDBC sessions as part of DB HA | Choose synchronous/asynchronous replication per RPO/RTO and latency budget |
| Business data cannot be lost | Store in a database/service with fitting transactions and durability policies; keep only ID in session |
| Need to prevent concurrent overwrites | Atomic operations, optimistic/pessimistic locking, or merging at the business layer |
| Need safe retries | Idempotency keys, versioning, and commit verification before retrying |

Do not pick synchronous replication merely because it sounds safer without evaluating latency, availability, and failure modes. Conversely, do not accept asynchronous replication if the business cannot tolerate losing acknowledged writes. Quantify requirements before selecting a configuration.

## 20. Deployment and Operations Checklist

- All application nodes use the same Redis/database HA endpoint, namespace, schema, and serializer.
- Never replace a shared repository with sticky sessions.
- Decide between Redis Sentinel or Cluster and understand replication behavior per primary/shard.
- For JDBC, use the writer endpoint managed by the HA manager and verify connection pools after failover.
- Define RPO/RTO for sessions and classify which data may be lost.
- Do not route session reads to replicas without accepting stale reads and testing login/logout flows.
- Understand that `FlushMode.IMMEDIATE` does not guarantee replicas received or durably persisted writes.
- Monitor replication lag, failovers, persistence, pool health, and repository error rates.
- Use bounded retries with backoff and idempotency; handle ambiguous commit outcomes explicitly.
- Keep critical financial/business data outside the session; store only IDs or temporary state in sessions.
- Test failover, logout, expiry, event listeners, rolling deployments, and concurrent requests.
- Maintain runbooks for promotion/failback, backup/restore, and post-incident data reconciliation.

## 21. Conclusion

Spring Session enables multiple application instances to share a session repository; Redis/JDBC HA enables the data store to keep serving when a primary fails. Both layers must be designed together while recognizing their distinct guarantees. Async replication can lose recent writes during failover; synchronous replication narrows that window under specific semantics at the cost of latency and availability. `SaveMode`/`FlushMode` govern how Spring Session writes data, not datastore durability or concurrency control.

To bound lost updates, distinguish request-level races from replication-lag write loss, quantify RPO/RTO, keep session attributes small and recreatable, enforce transactions/versioning/idempotency for business data, and test real failovers. Once a new primary is promoted and all nodes reconnect to the updated topology, requests can keep using the shared session repository within well-understood and accepted data-loss bounds.
