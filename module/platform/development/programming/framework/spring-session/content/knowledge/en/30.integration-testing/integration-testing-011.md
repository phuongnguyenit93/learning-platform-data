# Connection Loss, Failover, Eviction, and Store Recovery

Spring Session moves `HttpSession` or `WebSession` state out of a single instance's private memory so multiple requests and multiple nodes can share it. When a Redis or JDBC session store suffers connection loss, failover, eviction, or post-outage recovery, the application must handle two kinds of data properly: persisted session state and the session identifier held by the browser.

The cookie carries only the session ID; it does not contain a copy of `SecurityContext` or session attributes. If the store is unreachable, the application cannot infer login state from the cookie alone. If the backend explicitly confirms the session no longer exists, the user may need to log in again. If the backend is failing, the application must recognize that as a storage error rather than silently treating the session as new or switching to another local store.

## 1. Distinguishing Connection Loss, Session Loss, and Session Expiration

These three situations manifest differently and require different handling:

| Situation | What the repository observes | Meaning |
|---|---|---|
| Session store unreachable | Connection timeout, connection refused, transaction error, or driver error | Unknown whether the session exists; this is an infrastructure failure |
| Session no longer in store | Lookup completes but finds no matching ID | Session may have expired, been logged out, been evicted, or suffered data loss |
| Session logically expired | `EXPIRY_TIME`/TTL has passed or repository determines idle timeout elapsed | Must not restore the session for authentication, even if physical data has not been deleted yet |

Never turn a connection error into a "session not found" result. If the backend is unavailable and the application treats every lookup as empty, users may be logged out en masse or the app may create new sessions against policy. Conversely, never rely on an old session in a local cache to keep authenticating requests when revocation state cannot be checked in the shared store.

## 2. Session Lifecycle When the Backend Operates Normally

In Servlet applications, `SessionRepositoryFilter` coordinates `HttpSession` operations through the repository. In WebFlux, `WebSessionManager` uses `ReactiveSessionRepository`. Redis/JDBC holds metadata and attributes out-of-process.

```mermaid
sequenceDiagram
    participant Client as Browser
    participant App as Spring application
    participant Repo as Spring Session repository
    participant Store as Redis / JDBC

    Client->>App: Request with session ID cookie
    App->>Repo: findById(sessionId)
    Repo->>Store: Read metadata and attributes
    Store-->>Repo: Valid session
    Repo-->>App: Restore session
    App->>App: Handle request, update attributes
    App->>Repo: save(session)
    Repo->>Store: Write changes and expiry
    Store-->>Repo: Write succeeded
    App-->>Client: Response
```

When the store fails on the read step, the application cannot verify the session. When it fails on the write step, the request may have executed business logic while session state was not durably persisted. Both cases must be monitored separately because their risks and recovery paths differ.

## 3. Redis Connection Loss

Spring Session Data Redis uses Spring Data Redis to access Redis. In reactive WebFlux configurations, the reactive repository uses a reactive client; in Servlet applications, the Redis repository uses synchronous APIs or the corresponding version's configuration.

Common causes:

- Redis process stops, restarts, or hits OOM.
- DNS, routing, firewall, security group, or network policy breaks connectivity.
- Redis fails over to a new primary and the client has not updated topology yet.
- Connection pool or client connections are exhausted.
- Redis is overloaded, command latency spikes, or the event loop/client threads block.
- TLS certificate expires, hostname mismatches, or authentication config is wrong.

Request behavior depends on when the failure occurs:

- If session lookup fails, requests requiring a session must not be processed as authenticated.
- If the session was read successfully but save fails, the latest session changes may be lost.
- If logout fails to delete the session, the session may remain in the store and require handling per revocation policy.
- If the app fails to distinguish backend errors from session misses, authentication behavior can become inconsistent across nodes.

Never catch all Redis exceptions and instantiate a local `MapSession`. One node could keep treating the user as logged in while another node rejects the same cookie, creating inconsistent security state.

## 4. JDBC Connection Loss and Connection Pools

With Spring Session JDBC, `JdbcIndexedSessionRepository` uses a relational database and synchronous JDBC. When the database or network is disrupted, loading or saving sessions can fail via the JDBC driver or connection pool.

Common symptoms:

- Connection timeout while acquiring a connection from the pool.
- Socket timeout or communications link failure while executing SQL.
- Database failover invalidates existing pooled connections.
- Transaction rolls back or has an uncertain commit outcome after connection drop.
- Pool keeps stale connections longer than database/proxy recovery windows.
- Database overload because combined connection pools across many instances exceed server capacity.

HikariCP provides settings such as `connectionTimeout`, `validationTimeout`, `maxLifetime`, and `keepaliveTime` to manage connections. Choose values aligned with database, proxy, and infrastructure timeouts. Never set `maxLifetime` longer than a proxy's idle/connection lifetime limit if the proxy actively closes old connections.

Illustrative configuration example:

```yaml
spring:
  datasource:
    hikari:
      connection-timeout: 2s
      validation-timeout: 1s
      max-lifetime: 25m
      keepalive-time: 5m
```

These values are examples to illustrate setting bounds; base real values on your database, proxy, and HikariCP version. Never copy numbers blindly into production without measuring real connection, query, and failover times.

## 5. Choosing Policy When the Session Store Is Unavailable

Applications need clear policies for public endpoints, login-required endpoints, and data-writing endpoints.

| Request type | Appropriate behavior when session store is unavailable |
|---|---|
| Public endpoint not needing a session | Can proceed as long as it neither creates nor reads a session |
| Endpoint requiring session-based auth | Must not arbitrarily assume anonymous or authenticated; return an availability error or reject per policy |
| New login | Must not confirm login success if the required stateful session cannot be saved |
| Logout/invalidate | Report failure if revocation cannot be confirmed; may use an independent revocation mechanism if designed |
| Request updating the session | Must not pretend save succeeded when the repository reports an error |
| Session-independent business request | Can proceed if security policy and other dependencies allow |

For security-sensitive applications, fail closed on protected resources when a session cannot be verified. That does not necessarily mean returning `401` for every backend failure; a store outage is often better represented by `503 Service Unavailable` to distinguish infrastructure failure from invalid credentials. Check exception mapping at the filter/repository boundary because failures can happen before reaching a controller.

Never return `200` as though the session were saved when the save operation failed. Never create a local session fallback unless it is an explicitly designed architecture with its own semantics and full test coverage.

## 6. Redis Failover and Replication

Redis can be deployed standalone, Sentinel-managed, or as Redis Cluster/managed service. Failover mechanics and how clients discover the new primary depend on topology.

- **Standalone:** no automatic replacement primary when running a single Redis server. A restart disrupts all session operations.
- **Sentinel:** Sentinel monitors primary/replicas and promotes a replica when the primary fails. Clients must be configured as Sentinel-aware to locate the current primary.
- **Cluster:** clients must support cluster topology, slot mapping, and handling `MOVED`/`ASK` redirections per Redis protocol.
- **Managed Redis:** the provider may manage failover, endpoints, TLS, and replication; understand failover duration and the service's durability guarantees.

Redis replication is typically asynchronous. When a primary fails right after accepting a write but before replicas receive it, failover can lose the latest changes. Thus, "Redis HA" does not mean every session write is guaranteed preserved without loss.

During failover:

1. Clients may temporarily encounter connection or topology errors.
2. A new primary is elected and the endpoint/connection updates.
3. Clients must re-establish or reuse valid connections according to driver mechanics.
4. Subsequent requests read sessions back from the operational store.
5. Unreplicated session writes may be gone; the browser cookie still holds the session ID, yet lookups can miss.

Do not assume every in-flight operation can automatically retry safely. A save command may have executed on the old primary while the client lost the response before learning the outcome. Retries must account for idempotency and repository semantics.

## 7. Redis Persistence: RDB, AOF, and Recovery Limits

Redis can use RDB snapshots, AOF, or a combination of both to recover data after a restart. Each option trades off write speed, storage size, and data-loss windows on crashes.

- **RDB:** saves point-in-time snapshots; data created after the latest snapshot can be lost if Redis crashes before the next snapshot.
- **AOF:** logs mutating operations; the fsync policy governs both potential data loss and I/O overhead.
- **RDB + AOF:** combines snapshot and log strengths, but requires operational rigor, backups, and restore testing.

For sessions, define acceptable data loss. Losing a session may simply require users to log in again; for systems storing cart state or multi-step workflows inside sessions, business impact can be larger.

Never treat Redis persistence as your sole backup. Test restoring from backups, verify TTLs stay accurate after restore, and understand whether restoring brings back sessions that were already logged out or expired after the backup timestamp. When restoring older data, have a revocation policy or force re-authentication to avoid reviving invalidated authentication state.

## 8. Eviction in Redis and Risk of Losing Sessions Before TTL

Redis applies `maxmemory` and `maxmemory-policy` when memory hits its limit. If the policy permits eviction, Redis can delete keys before the session idle timeout finishes. The browser still holds the session ID cookie, while the repository can no longer find the session.

Policies that can affect sessions:

| Policy | General impact |
|---|---|
| `noeviction` | Does not evict keys to free space; write commands fail once memory is full |
| `allkeys-lru` / `allkeys-lfu` | Can evict any key by algorithm, including session keys |
| `volatile-lru` / `volatile-lfu` | Considers only keys with expirations; sessions usually have TTLs, so they can still be evicted |
| `volatile-ttl` | Can prioritize evicting keys with TTLs; session keys with expirations can be affected |
| `allkeys-random` / `volatile-random` | Can evict random keys from the eligible set |

Do not share a general Redis cache using an unevaluated eviction policy for sessions. Session stores usually need capacity and failure domains separated from caches holding rebuildable data. `noeviction` avoids silent session eviction, but writes will fail once memory fills up; that produces a loud failure requiring alerts and capacity planning rather than eliminating incidents.

Monitor `used_memory`, `maxmemory`, `evicted_keys`, `expired_keys`, fragmentation, and key growth rate. An unexpected rise in `evicted_keys` warrants immediate investigation because users may lose sessions prior to idle timeout.

## 9. TTL, Expiration, and Cleanup

Redis TTLs or `EXPIRY_TIME` in JDBC are mechanisms for storing expiration deadlines. Spring Session's idle timeout decides whether a session remains valid. The two are related, but physical cleanup should never be treated as the sole security boundary.

- Redis may delete expired keys lazily on access or actively in periodic sweeps.
- JDBC typically relies on queries checking `EXPIRY_TIME` plus a cleanup job deleting expired sessions.
- Cleanup may run late or fail while sessions are already logically expired.
- Eviction can delete sessions before their deadlines.
- Backup restores can reintroduce old data if TTL/expiry is not handled properly.

The repository must reject expired sessions on read. Never accept a session solely because its key or row still exists. When the backend uses TTL, check serializer/repository settings to guarantee TTLs are updated properly on access or save per Spring Session semantics.

## 10. JDBC Database Failover and Replica Lag

With JDBC, the database may run primary/standby, a cluster, or a managed service. During failover, the connection pool may still hold connections to the old primary. Those connections must be detected as stale and recreated once the new writer endpoint is ready.

Factors to review:

- Does the connection string use a stable failover endpoint or DNS name?
- Does the driver support the database's topology/failover?
- Does the pool discard dead connections after a network partition?
- Can a transaction interrupted mid-commit leave an ambiguous result on the client?
- Are session reads ever routed to a read replica?
- Can replica lag cause a newly written session to appear missing on the next read?

Session repositories generally require consistent read-after-write. If a session is written to the primary while the next lookup routes to an out-of-sync replica, the app may think the session does not exist. Never route session lookups to eventually consistent read replicas unless that lag is accepted and handled.

After failover, verify transaction isolation, schemas, and indexes on the new node. Never run schema migrations simultaneously with failover without coordination; repositories can hit missing column/table errors if nodes observe inconsistent schemas.

## 11. Recovering After the Backend Returns

Once Redis/JDBC recovers, clients and pools must re-establish connections. However, not every pre-outage session survives intact:

- Sessions may still exist if the backend retained data.
- Some writes right around failover may be lost.
- Sessions may have expired while the backend was unavailable.
- Redis eviction may have purged keys.
- Database transactions may have rolled back or committed without the client receiving acknowledgment.
- Backup restores may bring back older state, including sessions that should have been logged out.

Recovery procedures should:

1. Confirm the backend is ready and primary/replica topology is stable.
2. Confirm connection pools/clients can open fresh connections.
3. Run a safe read/write health check against dedicated test keys/tables—not real user sessions.
4. Confirm the repository can read and write test sessions.
5. Monitor lookup, save, deserialization errors, and latency after reopening traffic.
6. Let subsequent requests look up sessions fresh from the backend; never reuse stale local session copies.
7. When a session misses, enforce re-login policy; never reconstruct `SecurityContext` from cookies alone.
8. After a backup restore, assess the risk of reviving logged-out sessions and perform planned invalidation/rotation.

Do not wipe all sessions immediately after every reconnect if the backend retained valid data. That causes unnecessary mass logouts. Conversely, if session integrity cannot be verified after a restore or failover, controlled invalidation within a defined scope may be warranted.

## 12. Never Silently Fall Back to a Local Repository

An anti-pattern is switching to `MapSessionRepository` or a local cache during a Redis/JDBC outage "to keep serving requests." That creates two sources of truth:

- Node A uses a local map and creates new sessions.
- Node B keeps using Redis/JDBC and cannot see A's sessions.
- When the backend recovers, local sessions are not automatically merged into the shared store.
- Logout or session revocation on another node never affects the local copy.
- Scaling in or restarting a node drops those temporary sessions.

If degraded mode is needed, explicitly design which endpoints may run without sessions, where state is stored, how it reconciles, and how it revokes. Never treat a local fallback as equivalent to a shared repository.

For endpoints requiring authentication, if a session cannot be verified, do not continue as an authenticated user. Depending on architecture, return a temporary error or require re-authentication once the backend stabilizes. Never cache passwords or tokens to silently recreate sessions during store outages.

## 13. Retries, Timeouts, and Circuit Breakers

Retries can smooth over brief network blips, yet poorly designed retries amplify outages.

- Configure finite connect timeouts and command/query timeouts.
- Retry only identified transient errors, using exponential backoff and jitter.
- Cap both retry attempts and total request duration.
- Never infinitely retry writes with uncertain outcomes unless idempotent.
- Never retry configuration errors—such as authentication failures, missing schemas, or incompatible serializers—as if they were network glitches.
- Circuit breakers can stop requests from piling onto a failing backend, provided fallbacks honor session policy.
- Bulkheads/connection pool caps prevent one group of requests from starving the rest of the application.

With Spring Session JDBC, imperative repository calls can throw synchronous exceptions inside the filter chain. With WebFlux, reactive repositories emit error signals. Map errors at the right integration layer; `@ControllerAdvice` may miss exceptions thrown before a request reaches a controller.

## 14. Observing Session Store Health

Monitor both the application and backend to separate repository errors from authentication failures:

| Metric/log | Meaning |
|---|---|
| Session repository lookup latency | Time spent looking up sessions |
| Session save/delete failures | Rate of persistence or revocation failures |
| Session not-found/expired count | Missing lookups or expired sessions |
| Redis connection errors/reconnects | Redis connectivity health |
| Redis `evicted_keys` / `expired_keys` | Distinguishing eviction from expiration at the backend level |
| Redis memory usage / fragmentation | Memory pressure and proximity to `maxmemory` |
| Replication lag / failover events | Risk of lost writes around primary transitions |
| JDBC pool active/idle/pending | Connection exhaustion or pool saturation |
| JDBC timeout/deadlock/rollback | Database or transaction contention issues |
| Session deserialize failures | Incompatible serializer/class/schema |
| Login failure and reauthentication rate | User impact after an incident |

Never write session IDs, cookies, `SecurityContext`, or raw serialized attributes to logs or metrics. Use correlation IDs and node names; record only exception types and backend operations needed for investigation.

## 15. Testing Connection Loss, Failover, and Recovery

Happy-path tests do not prove repositories recover cleanly from incidents. Run fault-injection tests in test/staging environments using synthetic data.

### 15.1. Redis Scenarios

1. Start a Redis test instance and the Spring Session application.
2. Log in, capture the session cookie, and confirm the next request is authenticated.
3. Stop Redis or block networking with Toxiproxy; send a session-protected request and verify errors are handled properly without creating a local session.
4. Restore network/Redis; confirm the client reconnects and subsequent requests read the session back if data survived.
5. Trigger a Sentinel/Cluster failover test; verify the client follows the new primary.
6. Drive load near `maxmemory`, observe the eviction policy, and confirm sessions behave as designed.
7. Test `noeviction` when memory is full: writes must fail explicitly, and metrics/alerts must catch it.
8. Test restarts/restores per persistence mode; confirm TTLs, logged-out sessions, and expired sessions uphold expected semantics.

### 15.2. JDBC Scenarios

1. Write a session to the database primary and read it back with the same cookie.
2. Sever database connectivity or stop the primary; verify finite timeouts and appropriate responses.
3. Fail over primary to standby; verify the pool evicts stale connections and connects to the new writer.
4. Test read-after-write; prevent session lookups from hitting lagging replicas when consistency is required.
5. Exhaust the connection pool in a controlled test; confirm requests time out instead of hanging forever.
6. Interrupt transactions during save/delete; confirm partial data is not persisted outside repository semantics.
7. Restore the database and confirm the repository reads/writes new sessions.
8. Verify cleanup jobs resume running and do not delete valid sessions.

### 15.3. Multi-Node Application Scenarios

1. Log in via node A, send the cookie to node B, and confirm the same session.
2. Take the backend offline while both nodes A and B receive traffic.
3. Restore the backend and confirm both nodes share the same data source again.
4. Confirm neither node holds undesigned local fallback state.
5. Log out on one node and verify the session is revoked on the other node once backend/event propagation works.
6. Restart one application node; sessions persist as long as the backend preserves data.
7. Test behavior on session misses after eviction/failover: users must re-authenticate and never gain access from an old cookie alone.

Testcontainers works well for creating isolated Redis/database instances. Toxiproxy or similar fault-injection tools can simulate latency, packet loss, and connection resets. Never run destructive eviction or failover tests in production without a controlled blast-radius plan.

## 16. Incident Response Workflow

When users report unexpected logouts or session request failures:

1. Determine whether the error is a lookup miss, session expiration, or backend connection failure.
2. Check start time, affected nodes, and percentage of impacted requests.
3. Check Redis failover/reconnects, memory/eviction, or JDBC failover/pool state.
4. Verify cookie names, repository namespaces/schemas, and serializers did not change unexpectedly.
5. Confirm the backend has stabilized before restoring full traffic.
6. Verify new test sessions can be created, saved, found, and deleted.
7. Monitor login/re-authentication rates and deserialization errors after recovery.
8. If data was lost or a restore could revive logged-out sessions, perform controlled invalidation/re-authentication.
9. Record outage duration, affected session counts, and root cause.

Never flush an entire Redis database or session table just to fix a connection error. That wipes all active sessions without fixing networking, pooling, or eviction policies.

## 17. Common Pitfalls and Resolutions

| Symptom | Possible cause | Where to investigate |
|---|---|---|
| Many users logged out simultaneously | Redis failover, database outage, eviction, or serializer rollout | Separate backend errors from lookup misses; inspect metrics by timestamp/node |
| Redis recovers but some sessions are gone | Unreplicated writes, eviction, or sessions expired | Check failover timeline, `evicted_keys`, TTLs, and persistence |
| Requests fail after DB failover | Pool holds stale connections or transaction timeouts | Check driver, pool lifecycle, writer endpoint, and validation |
| Sessions lost when switching nodes | Nodes use different namespaces/stores or local repositories | Compare per-instance config and run cross-node read tests |
| Redis memory fills up and sessions vanish | Eviction policy drops TTL-bearing keys | Check `maxmemory-policy`, `evicted_keys`, and capacity |
| `noeviction` breaks logins/saves | Redis hit `maxmemory` and rejects writes | Increase capacity, bound stored data, or isolate workloads; never hide write failures |
| Login succeeds but next request is anonymous | Session save failed or cookie ID fails to map to stored data | Check save results, `Set-Cookie`, and repository read-after-write |
| Logout has no effect during outage | Delete never reached the backend | Do not report revocation as successful; use revocation mechanisms if required |
| Old sessions revive after restore | Backup held pre-logout/pre-expiry state | Evaluate session invalidation epochs or force re-authentication |
| JDBC lookups intermittently miss newly written sessions | Read replica lag or wrong datasource routing | Route session reads to primary/consistent path |
| Reconnect causes traffic spike | Retry storm and all nodes reconnecting at once | Add backoff, jitter, retry caps, and connection ramp-up |

## 18. Key Principles to Remember

- Separate backend unavailability, session misses, and expired sessions; never collapse all of them into anonymous or brand-new sessions.
- Cookies carry only the session ID; they do not prove session data exists or that the user remains authenticated.
- Redis/JDBC failover can lose recent writes around the incident depending on replication and transaction semantics.
- Redis eviction can delete sessions before TTL; monitor `evicted_keys`, memory, and `maxmemory-policy`.
- `noeviction` prevents silent eviction but fails writes when memory is full; plan capacity and alerting.
- Redis RDB/AOF and database backups/replication have trade-offs; test restores, TTLs, and the risk of reviving logged-out sessions.
- JDBC needs sensible connection pool timeouts, stale-connection eviction, and consistent read-after-write.
- Never silently fall back to `MapSessionRepository` when the shared store fails.
- For protected resources, never proceed as authenticated when session state cannot be verified; separate infrastructure errors from bad credentials.
- Retries must be bounded, use backoff/jitter, and apply only to safe operations.
- Test with fault injection: network loss, failover, eviction, pool exhaustion, restarts, restores, and multi-node topologies.
- After recovery, test backend reads/writes, let requests re-query the shared store, and require re-authentication when sessions are genuinely lost.
