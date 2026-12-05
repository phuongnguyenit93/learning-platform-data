# Inducing a Store Outage, Collecting Evidence, and Executing a Recovery Procedure

Spring Session stores session state in a shared store such as Redis or JDBC so multiple Spring instances can handle requests for the same user. When the session store experiences an outage, the impact goes beyond a cache failure: the application may fail to load `SecurityContext`, fail to persist new logins, fail to update `lastAccessedTime`, or fail to revoke sessions on logout.

This practice simulates a session store incident in a multi-instance environment. The goal is to identify blast radius, collect evidence before altering the system, classify application/network/backend errors, choose appropriate mitigation actions, restore service, and verify safety post-recovery. The procedure applies to both Redis and JDBC, though specific diagnostic commands differ by backend and deployment platform.

## 1. Incident Scenario

An e-commerce application runs three Spring Session instances behind a load balancer. All instances share Redis for session storage. During peak traffic, users report:

- Some requests return 5xx errors or time out.
- Some users are forced to log in again despite still holding cookies.
- New logins occasionally pass authentication yet end with an error response.
- Logout or cart updates behave erratically.
- Redis dashboards show rising latency, high connection counts, and memory nearing its limit.

Initial hypotheses could include Redis overload, network issues between the app and Redis, connection pool exhaustion, Redis failover, `maxmemory`/`noeviction` write failures, or session key eviction. Never conclude the root cause solely from users being logged out: session misses can also stem from bad cookies, namespace mismatches, incompatible serializers, or genuine session expiration.

### Recovery Objectives

1. Protect authentication integrity and still-valid session data.
2. Identify which applications, instances, and request groups are affected.
3. Collect sufficient evidence to pinpoint the root cause.
4. Restore session read/write capability in a controlled manner.
5. Verify logins, authenticated requests, session updates, logout, and expiration.
6. Account for data that may have been lost and decide whether re-authentication is required.

## 2. Understanding the Session Path Before Investigating

A request passes through `SessionRepositoryFilter`. The filter reads the session ID from a cookie or header, loads the session from the repository when needed, exposes `HttpSession` to the application, and saves changes according to the request lifecycle.

~~~mermaid
flowchart TD
    C["Browser / API client"] --> LB["Load balancer"]
    LB --> A["Spring instance A"]
    LB --> B["Spring instance B"]
    LB --> D["Spring instance C"]
    A --> F["SessionRepositoryFilter"]
    B --> G["SessionRepositoryFilter"]
    D --> H["SessionRepositoryFilter"]
    F --> R[("Shared Redis / JDBC")]
    G --> R
    H --> R
    R --> F
    R --> G
    R --> H
~~~

Checkpoints:

- Do all instances use the same backend, endpoint, namespace/schema, and serializer?
- How many applications share the Redis instance or database?
- Are cookie name, `Domain`, `Path`, `Secure`, `SameSite`, or header resolvers uniform?
- Is Spring Session auto-configured properly and is `SessionRepositoryFilter` active on every node?
- Does Spring Security store `SecurityContext` in the session?
- How are HA, replication, backups, and monitoring configured for Redis/JDBC?
- Does the application have any local fallback or private session cache?

Maintain connection diagrams, service names, internal endpoint addresses, namespaces/schemas, backend owners, and runbooks before incidents happen. Never store passwords, tokens, or session IDs in diagrams or tickets.

## 3. Detecting the Incident and Determining Blast Radius

When an alert fires or a ticket arrives, record:

- Start time and detection time.
- Endpoints, HTTP statuses, and error rates.
- Affected instances/pods/zones handling requests.
- Redis/JDBC latency, error rates, connection counts, and CPU/memory.
- Login failure rates, session lookup misses, and logout failures.
- Number of affected users/tenants, if determinable without collecting sensitive data.
- Recent changes: deployments, config updates, secret rotations, network policies, failovers, migrations, or traffic spikes.

Distinguish symptom patterns:

| Symptom | Suspected Area | Evidence to Collect |
| --- | --- | --- |
| All instances fail simultaneously | Shared backend or shared network | Redis/JDBC health, network metrics, backend logs |
| Only one instance fails | Node config, DNS, pool, or network | Pod events, app logs, connection metrics |
| Only new logins fail | Create/save failure or `SecurityContext` write error | Save latency, OOM/SQL errors, auth logs |
| Old sessions read fine yet updates fail | Backend reads OK, write path broken | Redis write errors, JDBC transactions/constraints |
| Mass user logouts | Session misses, eviction, restore, or namespace mismatch | `evicted_keys`, TTL, failover, deploy/config history |
| Slow requests with few errors | Saturation or queueing | p95/p99, pool wait, CPU, Redis command latency |
| Logout has no effect | Delete failure or nodes using different stores | `deleteById` errors, namespace/schema, stale caches |

Do not treat a session miss as proof the backend deleted the session. First distinguish nonexistent/expired sessions from store reachability failures. If a repository or wrapper turns backend errors into `null`, treat that as a separate defect to investigate.

## 4. Preserving Evidence Before Making Changes

Early on, prioritize read-only actions. Record timestamps, time zones, data sources, and operators. Retain logs/metrics per retention policy for pre- and post-recovery comparison.

Collect:

- Application logs from all affected instances.
- Load balancer/reverse proxy access logs with cookies and session headers redacted.
- Redis/JDBC metrics and dashboards spanning the incident window.
- Redis slow logs or database slow query logs if enabled.
- Pod/container restarts, OOM kills, readiness/liveness failures, and deployment events.
- Configuration, secret, network policy, and infrastructure changes.
- Error stack traces stripped of session IDs, cookies, tokens, and user data.
- Snapshot/backup metadata: creation time, completion status, encryption key ID, and storage location.

Never write or paste raw `Cookie`, `Set-Cookie`, session headers, `SecurityContext`, or full session attributes into tickets. A session ID is a bearer credential. To correlate the same session across logs, use a random, non-authenticating correlation ID.

Do not run delete, flush, restore, manual failover commands, or change `maxmemory` policies before understanding the blast radius. Never restart all instances at once: that destroys evidence and causes a reconnect storm against the backend.

## 5. Collecting Evidence from the Spring Application

From each instance, gather:

- Timestamp, instance ID, pod/host, and zone.
- Request success/failure rates by endpoint.
- Exception classes and root causes when the repository accesses the backend.
- Redis/JDBC connection pool active, idle, pending, and timeout counts.
- Repository find/save/delete latencies and error counts if instrumented.
- JVM heap, GC pauses, thread pools, and request queues.
- Application, Spring Boot, Spring Session, and Spring Data client versions.
- Non-sensitive runtime configuration: backend type, namespace/schema, timeout, cookie/header resolver, and flush/save modes.

Example error log worth classifying:

~~~text
Session repository read failed
instance=app-2
operation=findById
backend=redis
exception=RedisConnectionFailureException
correlationId=req-7f3a
~~~

The example above omits session IDs and cookies. Preserve the cause chain to distinguish timeouts, DNS failures, authentication failures, TLS errors, OOM, and serialization errors.

### Checking Differences Across Instances

Compare these settings:

- Redis host/cluster endpoint and TLS mode.
- Namespace.
- JDBC URL/schema/table names.
- Serializer and classpath.
- Session timeout.
- Cookie name or header resolver.
- Spring Session repository implementation.

If just one node has a different namespace or serializer, requests routed there by the load balancer may suffer session misses or deserialization errors. Do not paper over this with sticky sessions; fix the drifted configuration and verify rollout.

## 6. Read-Only Redis Diagnostics

With Redis, gather server state using authorized tools:

~~~text
PING
INFO server
INFO clients
INFO memory
INFO stats
INFO persistence
INFO replication
ROLE
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Managed Redis may restrict `CONFIG GET` or `ROLE`. Use the provider's official dashboard/API if commands are blocked. Never attempt to bypass administrative controls.

Metrics to inspect:

- Does the server respond consistently to `PING`?
- `used_memory`, `used_memory_peak`, `maxmemory`, and `used_memory_rss`.
- Current `maxmemory-policy`.
- Are `evicted_keys` and `expired_keys` spiking?
- `connected_clients`, `blocked_clients`, and client buffers.
- Rejected connections or error counts.
- Master/replica roles, replication links, and lag.
- Latest RDB/AOF status and persistence errors.
- Command latency, slow logs, and network throughput.

If Redis reports OOM with `maxmemory-policy` set to `noeviction`, writes can be rejected. If `evicted_keys` rises, session keys may be evicted before their idle timeout. If replication lag grows, failover can lose recent writes. These are three distinct situations requiring distinct recovery plans.

### Additional Observation Commands

In controlled environments, you may use:

~~~text
SLOWLOG GET 20
LATENCY LATEST
CLIENT LIST
~~~

`CLIENT LIST` can contain client addresses and connection metadata; restrict access and redact before sharing. Avoid continuous `MONITOR` in production due to high overhead and potential exposure of commands/data. Avoid `KEYS *` on large keyspaces since it can block Redis; use bounded `SCAN` when surveying keys by namespace.

Never inspect real session payloads merely to confirm an incident. If structural inspection is unavoidable, use a protected copy inside an isolated environment with approved data.

## 7. Read-Only JDBC Diagnostics

With Spring Session JDBC, inspect:

- Database endpoint, DNS, TLS, and authentication.
- Connection pool active/idle/pending counts and acquisition timeouts.
- Open connection count, transaction durations, and lock waits.
- Query latency, deadlocks, rollbacks, and constraint errors.
- CPU, memory, IOPS, storage latency, and replication lag.
- Row counts in the session table and attributes table.
- Indexes/query plans for find/update/cleanup queries.
- Schema migration state across instances.

Overview query example (adjust schema/table names per version):

~~~sql
SELECT COUNT(*) AS session_rows
FROM SPRING_SESSION;

SELECT COUNT(*) AS attribute_rows
FROM SPRING_SESSION_ATTRIBUTES;
~~~

Run the queries above only with read privileges and confirmed schemas. `COUNT` on huge tables can be expensive; use DBMS statistics or monitoring tables where appropriate. Never `SELECT` raw serialized attributes into a ticket.

Check connection pool errors before enlarging the pool size. Adding excessive connections can worsen database overload. If the database is locked or I/O-starved, prioritize shedding load and locating blocking queries/transactions.

## 8. Classifying Root Causes

A decision tree helps narrow the scope:

~~~mermaid
flowchart TD
    A["Session request fails"] --> B{"Can instance reach backend?"}
    B -->|No| C["Check DNS, network, TLS, credentials"]
    B -->|Yes| D{"Is backend responding stably?"}
    D -->|No| E["Check saturation, failover, DB/Redis health"]
    D -->|Yes| F{"Errors mostly on read or write?"}
    F -->|Read| G["Check namespace, ID resolver, expiry, serializer"]
    F -->|Write| H["Check OOM, transactions, pool, flush/save mode"]
    G --> I["Correlate session misses with TTL, eviction, and deploys"]
    H --> J["Shed load, fix capacity or schema/config"]
    I --> K["Choose controlled recovery"]
    J --> K
    C --> K
    E --> K
~~~

Root cause categories:

1. **Network/DNS/TLS:** instances cannot connect or verify backend certificates.
2. **Authentication/ACL:** Redis ACLs or database credentials changed, expired, or lack permissions.
3. **Capacity:** Redis `maxmemory`, database connection pool, CPU, IOPS, or storage saturated.
4. **Eviction/expiration:** session keys were evicted or expired.
5. **Failover/replication:** the new primary lacks all recent writes.
6. **Configuration drift:** mismatched namespaces, schemas, timeouts, serializers, or resolvers.
7. **Application defect:** serialization bugs, oversized session writes, custom repository bugs, or wrong filter ordering.
8. **Schema/version mismatch:** new code running against an old schema or nodes running incompatible versions.

Never change multiple variables simultaneously. Change one hypothesis-backed variable, observe outcomes, and log timestamps to preserve root-cause traceability.

## 9. Assessing Impact and Deciding Containment

Classify by functionality:

- Public requests that do not use sessions.
- Requests needing to read sessions for authentication.
- New logins needing to create and save sessions.
- Requests updating session attributes.
- Logout/session revocation.
- Background tasks or WebSockets relying on sessions.

If the repository is unreachable, requests requiring session verification must fail closed. Never swallow errors and allow protected requests to proceed as authenticated users. Never fall back to per-node local in-memory sessions: this creates inconsistent session islands and can prevent a logout on node A from taking effect on node B.

Containment measures may include:

- Throttling or pausing non-essential endpoints that create many sessions.
- Bounding retries and request concurrency.
- Separating non-critical cache workloads from session Redis if shared.
- Scaling capacity via approved infrastructure procedures.
- Draining traffic away from a misconfigured application node.
- If the backend is failing over, waiting for endpoints to stabilize and checking replication before reopening traffic.

Do not mass-delete cookies before verifying whether sessions remain intact. Do not immediately restore an old snapshot the moment the backend comes back: snapshots can lose fresh sessions or resurrect logged-out/revoked sessions.

## 10. Redis Recovery Procedures

### Case A: Temporary Redis Disconnect

1. Verify DNS, routing, TLS certificates, and ACLs.
2. Check the Redis endpoint and HA status.
3. Confirm application reconnection via health checks.
4. Run read/write checks in an isolated test namespace with synthetic data.
5. Reopen traffic gradually while monitoring repository errors and latency.

Never write directly to production session keys just to test connectivity.

### Case B: Redis Full with noeviction

1. Confirm OOM/rejected writes and memory usage levels.
2. Identify which workloads consume memory; never assume all memory belongs to sessions.
3. If sharing Redis with caches, throttle or isolate cache workloads per runbook.
4. Expand memory or switch to a node/cluster with provisioned capacity.
5. Confirm headroom before allowing new session creation.
6. Run login/update tests with a synthetic test account.

Do not switch to `allkeys-lru` merely to stop OOM errors if sessions must survive until timeout. Eviction policies can drop active sessions. Changing `maxmemory-policy` is an architectural and security decision, not a default firefighting tweak.

### Case C: Eviction Causes Session Loss

1. Record `evicted_keys` and when the increase started.
2. Verify whether session misses correlate with evictions.
3. Stop pressure from cache workloads or expand capacity.
4. Assess which sessions may have been lost; attributes cannot be reconstructed from cookies alone.
5. Require users to re-authenticate per policy if session records are gone.
6. Verify logout/revocation and never fabricate replacement sessions from old IDs.

Never reconstruct `SecurityContext` or permissions from cookie contents. Cookies are identifiers, not trustworthy session backups.

### Case D: Redis Failover or Restore

1. Confirm role, replication links, lag, and persistence status.
2. Assess which writes may have been lost during the failover window.
3. Confirm applications connect to the authoritative endpoint post-failover.
4. Check namespace, TTLs, and session lookups.
5. If restoring an older snapshot, evaluate the risk of resurrecting revoked sessions.
6. When revocation integrity cannot be guaranteed, rotate namespaces/purge restored sessions or require re-authentication.
7. Reopen traffic only after read/write/logout checks pass.

## 11. JDBC Recovery Procedures

### Case A: Database Unreachable

1. Check endpoint, DNS, routing, TLS, and credentials.
2. Confirm the database accepts connections and has capacity.
3. Check whether the connection pool holds broken connections or is exhausted.
4. Confirm all application instances point to the same database/schema.
5. Verify with a lightweight health query and synthetic session operations in a test scope.
6. Reopen traffic gradually while monitoring connection acquisition, query latency, and rollbacks.

Never increase pool size blindly while the database is already overloaded.

### Case B: Locks, Deadlocks, or Storage Saturation

1. Collect deadlock/lock-wait reports and query latencies.
2. Identify which transactions hold locks for long durations.
3. Check whether the cleanup job is scanning excessive rows.
4. Reduce concurrency or temporarily adjust the cleanup schedule per runbook.
5. Fix indexes/query plans or add capacity once the root cause is identified.
6. Confirm session read/write/delete operations succeed and transactions commit.

Never manually delete session or attribute rows to free database space without a verified procedure. Doing so can break metadata/attribute relationships or leave orphaned data.

### Case C: Schema Mismatch After Deploy

1. Identify running application versions and current schema migrations.
2. Compare against managed migration history.
3. Confirm all nodes run compatible versions.
4. Apply migrations in the tested order.
5. Never re-run non-idempotent migrations or hand-edit schemas without a plan.
6. Verify create/find/save/delete and cleanup after migration.

## 12. Distinguishing Service Recovery from Session Recovery

The backend may be healthy again while session data is lost or inconsistent. Both goals must be verified separately:

- **Service recovery:** applications connect to Redis/JDBC, requests no longer time out, and create/read/update/delete succeed.
- **Session state recovery:** do pre-incident sessions still have valid records, accurate principal indexes, proper TTLs, and preserved logout/revocation states?

If session data cannot be fully restored, never try to keep users logged in by guessing or synthesizing attributes. Requiring re-login is acceptable when handled safely and communicated clearly.

For sessions holding temporary data such as carts, wizards, or user choices, assess whether that data has an independent business source or lived solely in the session. Critical data belongs in a business database with its own backups and transactions, not relying on session backups for recovery.

## 13. Post-Recovery Safety Verification

Before reopening full traffic, run a verification matrix:

| Check | Action | Expected Result |
| --- | --- | --- |
| Backend health | Ping/health query from each instance | Stable connectivity |
| Session create | Log in with test account | Session saved and cookie/header issued |
| Session read | Subsequent request to another node | Principal/attributes loaded accurately |
| Session update | Update an attribute | Updated value read on another node |
| Logout | Invalidate on node A | Node B rejects the old ID |
| Expiration | Wait past idle timeout | Session expires per policy |
| Principal index | Look up test session by principal | Index accurate with no cross-user leak |
| Error handling | Controlled disconnect in test | Protected requests fail closed; errors observed |
| Multi-node | Alternate requests across all nodes | No local session dependency |
| Monitoring | Watch latency, errors, pools, and memory | Metrics back in normal operating range |

Never use real user accounts or production sessions for testing. Use synthetic principals and data, an isolated namespace, and scoped cleanup.

## 14. Monitoring After Reopening Traffic

During post-recovery stabilization, closely monitor:

- 5xx rates, timeouts, and repository exceptions.
- Redis `used_memory`, `evicted_keys`, OOM, latency, and replication lag.
- JDBC active/pending connections, query latency, lock waits, and rollbacks.
- Session lookup misses and login failures.
- Unusual spikes in new session creation rates.
- Logout and session invalidation failures.
- p95/p99 latency on session-backed endpoints.
- Behavioral divergence across instances.

Compare against the pre-incident baseline. If login rates spike sharply, many users may be re-authenticating simultaneously, which can overload the IdP or auth service. Rate-limit and scale capacity according to plan if needed.

## 15. Building a Timeline and Collecting Evidence for RCA

Once the system stabilizes, construct a timeline:

| Time | Event | Evidence Source | Impact |
| --- | --- | --- | --- |
| T0 | First metric crosses threshold | Monitoring alert | Degradation begins |
| T1 | Repository timeouts/OOM rise | Application/backend logs | Read/write requests fail |
| T2 | Incident declared | Incident channel | Response activated |
| T3 | Containment applied | Change log | Load reduced or traffic shifted |
| T4 | Backend recovered | Health/metrics | Reads/writes available |
| T5 | Session checks completed | Test report | Safety confirmed |
| T6 | Full traffic restored | Deployment/traffic log | Service stable |

The RCA must document:

- Trigger and root cause.
- Why alerts did not detect the issue earlier.
- Which sessions were lost or at risk of loss.
- Whether there was any risk of resurrecting sessions after restore.
- Configuration/infrastructure changes made.
- How results were verified.
- Action items to prevent recurrence.

Never include credentials, cookies, session IDs, or session payloads in the RCA.

## 16. Common Response Mistakes

| Mistake | Risk | Recommended Practice |
| --- | --- | --- |
| Flushing all of Redis to free RAM | Deletes all sessions and keys of other workloads | Analyze memory, separate workloads, and scale capacity |
| Switching eviction policy to LRU to stop OOM | Active sessions can be silently evicted | Evaluate `noeviction`/capacity and write-failure impact |
| Unbounded retries when Redis/JDBC is down | Amplifies load and exhausts thread/connection pools | Bounded retries, backoff, and circuit breakers |
| Falling back to per-node local sessions | Split-brain, inconsistent logouts | Fail closed and restore the shared repository |
| Immediately restoring an old backup | Loses new sessions or resurrects revoked sessions | Check backups, revocation state, and restore plan |
| Restarting all app instances simultaneously | Triggers reconnect storms and destroys evidence | Drain/roll nodes one by one and observe |
| Pasting cookies/session IDs into tickets | Exposes bearer credentials | Redact and use correlation IDs |
| Manually deleting JDBC rows | Corrupts metadata/attribute relationships | Use repository APIs or tested migrations |
| Increasing pools without limits | Further overwhelms the backend | Measure saturation and size pools to capacity |

## 17. Condensed On-Call Runbook

### In the First 5 Minutes

- Confirm the incident and scope of instances/endpoints.
- Check Redis/JDBC health, latency, and memory/connection pools.
- Collect redacted application logs and backend metrics.
- Check recent deploy/config/secret/network changes.
- Do not flush, restore, or hastily change eviction policies.

### After Identifying the Failure Category

- Network/TLS/ACL: fix connectivity or credentials per procedure.
- Redis OOM: identify workloads, capacity, and policy; avoid unbounded retries.
- Redis eviction: assess session loss, stop memory pressure, and evaluate re-login.
- JDBC saturation: reduce concurrency, inspect locks, pools, and queries.
- Schema/serializer mismatch: align versions and tested migrations.
- Failover/restore: verify replication, TTLs, and revocation state.

### Before Closing the Incident

- Test login, read, update, logout, and expiration.
- Verify all nodes use the same repository and configuration.
- Monitor error rates, session misses, latency, and pools/memory.
- Record the timeline, impact, and session recovery decisions.
- Convert preventive actions into tracked tasks with owners and due dates.

## 18. Practice Exercise in a Test Environment

Perform in a local/staging environment with synthetic data, never in production:

1. Start two or three Spring Session instances connected to one Redis or JDBC test store.
2. Create a session and verify requests traverse multiple nodes.
3. Record baseline metrics: repository latency, Redis memory or JDBC pool, session misses, and request errors.
4. Induce a controlled outage: stop the test Redis container, block test connections, fill an isolated Redis instance, or constrain the JDBC connection pool.
5. Collect logs/metrics and record when errors start.
6. Confirm protected requests do not fail open and do not create fallback local sessions.
7. Recover the backend according to the outage type.
8. Re-run the login/read/update/logout/expiration matrix.
9. Verify which sessions remain valid and which require re-authentication.
10. Write a brief timeline and RCA covering cause, impact, evidence, and preventive actions.

Never run destructive commands like `FLUSHDB`, table drops, or snapshot restores on stores holding data outside this exercise. If simulating data loss, spin up an isolated instance with a dedicated test volume and namespace.

## 19. Pre-Incident Readiness Checklist

- [ ] Architecture diagram from load balancer to every instance and shared session store exists.
- [ ] Owners/on-call contacts and diagnostic access to Redis/JDBC are established.
- [ ] Dashboards cover memory, eviction, OOM, connection pools, latency, and replication.
- [ ] Repository errors are logged with correlation IDs and redaction.
- [ ] Baselines exist for session create/read/update/delete.
- [ ] Backup/restore runbooks exist with known RPO/RTO.
- [ ] Procedures exist for handling lost or revoked sessions.
- [ ] Fail-closed rules and no-local-session-fallback policies are enforced.
- [ ] Isolated test exercises exist for Redis/JDBC outages, failovers, and capacity limits.
- [ ] Post-recovery verification checklist covers all instances.

## 20. Incident Closure Checklist

- [ ] Root cause is identified or open hypotheses are explicitly documented.
- [ ] Pre- and post-recovery evidence is safely archived.
- [ ] Redis/JDBC health, capacity, and latency have returned within thresholds.
- [ ] All instances use the same repository, namespace/schema, serializer, and timeout.
- [ ] New logins create durable sessions.
- [ ] Existing sessions are read and updated across nodes.
- [ ] Logout and expiration function properly.
- [ ] No local fallback or fail-open behavior occurred.
- [ ] Lost sessions, revoked sessions, and old-restore risks have been evaluated.
- [ ] Affected users are notified if re-login is required.
- [ ] RCA and preventive actions have assigned owners and deadlines.

A session store outage must be treated as an authentication and user-state incident. Collect evidence before making changes, distinguish backend errors from session misses, stay fail-closed, recover Redis/JDBC according to the exact root cause, and verify login/read/update/logout across multiple nodes. If session records were lost or revocation state can no longer be trusted, safely requiring re-authentication is far better than reconstructing a session without sufficient evidence.
