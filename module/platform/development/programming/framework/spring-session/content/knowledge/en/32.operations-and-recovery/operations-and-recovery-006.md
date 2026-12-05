# Redis Memory Policies, Eviction, and the Risk of Losing Active Sessions

Spring Session uses Redis to store sessions outside the JVM so multiple application instances can read the same session state. However, Redis remains a memory-bounded datastore. When memory reaches `maxmemory`, Redis applies an eviction policy to decide whether to delete existing keys or reject new writes. If the policy allows eviction of session keys, an unexpired session can vanish before the user logs out or hits the idle timeout.

Eviction must be distinguished from expiration. Expiration occurs when a key reaches its TTL according to the session lifecycle policy; eviction occurs when Redis removes keys to reclaim memory upon hitting limits. An evicted session can log users out abruptly, lose shopping cart state, or force re-authentication. For applications treating sessions as authentication state, choosing a memory policy is a decision about session availability and integrity, not merely cache optimization.

## 1. How Do Redis Memory Policies Affect Spring Session?

Every Spring Session application node connects to the shared Redis deployment. The repository stores session metadata and attributes across one or more keys/structures. When Redis runs out of headroom, the policy decides which keys may be removed or which writes are rejected.

```mermaid
flowchart TD
    A[HTTP request with session cookie] --> B[Spring Session repository]
    B --> C[Redis session keys]
    C --> D{Redis memory exceeds maxmemory?}
    D -->|No| E[Read / write session normally]
    D -->|Yes| F{maxmemory-policy}
    F -->|noeviction| G[Reject commands needing more memory]
    F -->|allkeys-*| H[May delete active session keys]
    F -->|volatile-*| I[Selects from keys with TTL]
    H --> J[Session may be lost before expiration]
    I --> J
    G --> K[Save request may fail]
```

Redis does not understand the business meaning of keys. Whether a key holds a session ID, cart state, or cache entry, Redis applies the policy solely by key set and criteria such as LRU/LFU/TTL. The `spring:session` namespace separates keys by name, but it does not create a memory region shielded from eviction.

## 2. Distinguishing Expiration and Eviction

The two mechanisms serve different purposes:

| Mechanism | Trigger condition | Purpose | Impact on session |
|---|---|---|---|
| Expiration/TTL | Key has reached its expiration time | End data per configured lifecycle | Session hits idle timeout or auxiliary key expires |
| Eviction | Redis needs to free memory per `maxmemory` policy | Keep Redis within memory limits | Unexpired session may still be deleted if key qualifies |
| Explicit delete | App calls logout/invalidate or admin revokes | Intentional session revocation | Session deleted per business request |

For example: a session has a 30-minute idle timeout and the user was active 2 minutes ago. If Redis uses `allkeys-lru`, the session key can still be chosen for eviction when Redis needs memory, even with nearly 28 minutes of TTL left. This is not session expiration under the application's policy.

Conversely, when a session reaches TTL, Redis may remove the key on access or via background expiration. Physical deletion may not happen at an exact instant; the repository still needs to verify expiration state per Spring Session semantics.

Do not use `expired_keys` to conclude whether eviction is occurring. `expired_keys` and `evicted_keys` reflect two distinct event categories and must be monitored separately.

## 3. `maxmemory-policy` Categories

Redis offers common policy groups:

| Policy | Eligible key set | Criteria |
|---|---|---|
| `noeviction` | Evicts no keys to free memory | Commands needing more memory may receive OOM errors |
| `allkeys-lru` | All keys | Approximate least recently used |
| `allkeys-lfu` | All keys | Approximate least frequently used |
| `allkeys-random` | All keys | Random selection |
| `volatile-lru` | Keys with expiration/TTL | Approximate least recently used |
| `volatile-lfu` | Keys with expiration/TTL | Approximate low access frequency |
| `volatile-random` | Keys with expiration/TTL | Random selection among eligible keys |
| `volatile-ttl` | Keys with expiration/TTL | Prefers keys with shorter remaining TTL |

Redis uses approximation algorithms for policies such as LRU/LFU; do not treat selection as an exact global ordering across all keys. Redis versions can have minor configuration and metric differences, so check documentation for your deployed version.

### `noeviction`

When `maxmemory` is reached, Redis does not delete existing keys to make room. Reads and commands requiring no extra memory can still succeed; commands requiring memory allocation may fail with OOM errors. For a session store, the benefit is that Redis will not unilaterally delete an active session just to accept new cache entries.

In return, when memory is full, creating new sessions or saving changes can fail. The application needs clean repository error handling, early alerts, and a procedure to add capacity or safely free space. `noeviction` does not give Redis more memory; it shifts the risk from silent random loss of existing sessions to write errors upon hitting limits.

### `allkeys-lru` and `allkeys-lfu`

These policies can delete any key, including session keys carrying a TTL. If Redis is shared between cache and sessions, a less recently accessed session may be evicted to make room for hot cache entries. `allkeys-lfu` also does not know a session is still authenticated; a session with fewer requests can appear infrequently used.

Do not use `allkeys-lru`, `allkeys-lfu`, or `allkeys-random` for a Redis instance where session data must be retained until expiration or explicit revocation.

### The `volatile-*` Group

`volatile-*` policies only select keys with an expiration/TTL. That does not automatically make them safe for sessions: session keys typically carry a TTL and are therefore directly eligible for eviction. `volatile-ttl` prioritizes keys expiring sooner, yet those keys may still belong to active users. `volatile-lru` and `volatile-lfu` can also evict low-frequency active sessions.

Furthermore, not every repository-related key necessarily shares the same TTL or structure. If certain index/auxiliary keys lack expirations, they fall outside `volatile-*` candidates while session data with TTL can still be evicted. Understand the exact Spring Session repository/version key layout before relying on these policies.

## 4. Why Can Eviction Lose Active Sessions?

Spring Session keeps session data in Redis while the browser keeps the session ID in a cookie. When the session key is evicted:

1. The browser still sends the cookie containing the old session ID.
2. The application calls the repository to look up the session by ID.
3. Redis no longer holds the corresponding session data.
4. Spring Session cannot restore the `SecurityContext` or prior attributes.
5. The request may be treated as having no valid session; the application may require re-login or create a new session per flow.

Consequences depend on data type:

- Users are logged out unexpectedly.
- Shopping carts or checkout progress stored in the session are lost.
- Flash attributes or saved requests disappear.
- Session-bound CSRF state no longer matches.
- Applications sharing sessions may lose state simultaneously.
- Support struggles to diagnose if they see only session not-found without tracking `evicted_keys`.

If critical business data exists solely in the session, eviction causes real data loss. Sessions should hold short-lived state that can be recreated or recovered; orders, payments, balances, and authoritative records must live in a business store with suitable durability.

## 5. Policy Recommendations for Dedicated Session Redis

For Redis dedicated to Spring Session, the generally safer choice is `noeviction` paired with capacity planning and early alerting. Illustrative configuration:

```text
maxmemory 4gb
maxmemory-policy noeviction
```

The 4 GB figure is only an example; base sizing on concurrent sessions, session size, replication, overhead, buffers, and infrastructure limits. `maxmemory` must not be set to 100% of host/container RAM because Redis also needs memory for overhead and the operating system.

A Spring Boot configuration can set timeout and namespace:

```yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: spring:session:production
```

This is an application-level property example; memory policy is configured on the Redis server or managed Redis service, not as a Spring Session property. Property names and auto-configuration depend on the Spring Boot version. Do not confuse `spring.session.timeout` with Redis `maxmemory` or eviction policies.

### Separating Session Redis from Cache Redis

If cache needs eviction to self-balance memory while sessions must persist until TTL/revocation, separate them into distinct Redis deployments/clusters. Using two logical databases or two key prefixes in the same Redis process provides no memory-policy isolation; one key group can still put pressure on the other.

Separating them allows:

- Choosing `noeviction` for sessions and a cache-appropriate policy for caches.
- Setting independent quotas/capacities and alerts.
- Preventing a cache-miss storm from filling the session store.
- Independent permissions, backups, maintenance, and scaling.
- Containing blast radius when cache usage spikes.

If separation is impossible, calculate the combined memory footprint and select a policy meeting the strictest data requirement. Never assume `volatile-*` protects sessions merely because cache keys also have TTLs.

## 6. Capacity Planning for the Session Store

Memory estimates must be based on active sessions and real payload sizes:

\[
M_{sessions} \approx N_{active} \times S_{avg} \times F_{overhead}
\]

Where:

- `N_active`: peak concurrent active sessions.
- `S_avg`: average serialized session data size.
- `F_overhead`: factor accounting for key/object metadata, allocator, indexes, and Redis structures.

Then add headroom for growth, replication/client buffers, and operations:

\[
M_{planned} = M_{sessions} + M_{growth} + M_{replication} + M_{buffer} + M_{headroom}
\]

This is an estimation model. Redis memory overhead cannot be deduced accurately from JSON/serialized payload size alone; measure `MEMORY USAGE`, `INFO memory`, and real data in a production-like environment.

Illustrative example: 300,000 active sessions averaging 3 KB payload each. Raw payload is about 900 MB. Including key/structure overhead, indexes, and headroom, required memory can be substantially higher. Never set `maxmemory=900MB` simply because multiplying payload sizes yielded 900 MB.

### Use Percentiles, Not Just Averages

Some sessions can be much larger due to carts or workflows. Measure p50/p95/p99 session sizes and attribute counts. Capacity planning must consider peak session counts, post-outage login bursts, campaigns, and start-of-workday spikes. Many users re-logging in concurrently can cause session counts and write rates to spike sharply.

## 7. Memory Components Beyond Session Payloads

The Redis process consumes memory for multiple components:

- Key and object metadata.
- Hash/list/set or index structures created by the repository.
- Allocator fragmentation and internal overhead.
- Client output/input buffers.
- Replication backlog and buffers.
- AOF rewrite or RDB snapshot overhead depending on config/version.
- Temporary memory for large commands, forks, and copy-on-write during persistence operations.
- Operating system/container memory and sidecar/auxiliary processes.

`maxmemory` is the threshold Redis uses for memory management, not the total RAM limit the container can consume. Regions counted toward or excluded from eviction accounting can differ across Redis versions. Observe `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict` where available, memory fragmentation, and cgroup/container memory.

Size container limits for the full expected footprint. If the OS OOM-kills Redis before internal policies act, every session on that instance becomes inaccessible or triggers failover.

## 8. Tracking `evicted_keys` and Memory Metrics

Metrics to collect continuously:

| Metric | Meaning | How to use |
|---|---|---|
| `used_memory` | Memory accounted for by Redis | Compare against `maxmemory` and watch growth trend |
| `used_memory_peak` | Peak usage since last reset | Recognize historical peaks |
| `used_memory_rss` | Resident memory seen by the OS | Detect fragmentation and real RAM pressure |
| `mem_fragmentation_ratio` | Ratio of RSS to logical memory per Redis definition | Track fragmentation; do not interpret in isolation |
| `evicted_keys` | Total keys evicted | Track delta/rate; expected not to rise in a session store |
| `expired_keys` | Total expired keys processed by Redis | Distinguish TTL from eviction |
| `keyspace_hits` / `keyspace_misses` | Keyspace hit/miss counters | Correlate with repository behavior; do not equate all misses with session eviction |
| OOM/write errors | Writes rejected due to memory limits | Alert on failed session saves/creates |
| Connected clients/buffers | Client and buffer resources | Detect anomalous connection or buffer growth |

Retrieve baseline info:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
```

In production, use exporters/monitoring rather than polling manual commands continuously. Some managed Redis services restrict `CONFIG GET`; use the provider's control plane and exposed metrics.

`evicted_keys` is typically a cumulative counter. Track its rate of increase over time, not just the lifetime total since Redis started. If the counter rises in a session store, immediately investigate the policy and eligible keys; do not wait for users to report logouts.

## 9. Alerts and Operational Thresholds

No single RAM percentage threshold fits every Redis deployment. Define alerts based on capacity, growth rate, and time remaining before hitting limits.

Recommended alerts:

- `used_memory / maxmemory` exceeding warning/critical thresholds determined by SLOs and growth rates.
- `evicted_keys` increasing in the session deployment.
- OOM/write errors appearing.
- RSS or container memory approaching limits.
- Abnormal memory growth relative to active session counts.
- Rising session save latency and repository error rates.
- Anomalous spikes in session not-found/re-authentication events.
- Replication lag, failover, or persistence backlog exceeding thresholds.

Alert early enough to scale capacity or shed load safely. If memory grows 5% per hour, alerting at 1% remaining headroom is already too late even before eviction starts.

## 10. Session Keys and TTL in Spring Session

Spring Session applies an idle timeout to sessions, and the repository translates this lifetime into appropriate expirations/metadata. Key layouts, TTL renewal, and expiration event handling depend on repository implementation and version.

Key points to remember:

- A session having a TTL does not exempt it from eviction.
- `volatile-*` can select session keys precisely because session keys have expirations.
- Expiration events may be processed asynchronously; never use events as the sole mechanism deciding session validity.
- Redis keyspace notifications must be configured if the app relies on expiration events; managed services may restrict this configuration.
- Spring Session repositories must still validate session expiration on load per their semantics.
- Never alter TTL directly with `EXPIRE` on internal keys without understanding how the repository maintains related keys/indexes.

Do not assume every internal Redis repository key shares the same TTL. Some implementations use auxiliary expiration-event or index keys with different lifetimes from session data. Check docs for your exact Spring Session version and avoid writing broad pattern-deletion automation.

## 11. Why Can Eviction Be Hard to Spot?

When a session key is evicted, the next request may simply observe session not-found. If the application mints a fresh session for that request, users may land in an anonymous state without an obvious exception.

To distinguish:

- Correlate timestamps of session not-found spikes with the `evicted_keys` rate.
- Check whether keys/sessions reached TTL or were explicitly deleted.
- Track logout and administrative revocation events.
- Attach correlation IDs to request traces without logging raw session IDs.
- Measure abnormal re-login rates and session creation rates.
- Check Redis failover/flush/restore events.

Do not conclude every miss is eviction. A session may have reached TTL, the user may have logged out, the cookie may have a mismatched domain/path, the app may use a different namespace, or the session ID may be invalid.

## 12. Impact When Multiple Nodes Share Redis

In a Spring Session cluster, all nodes share the repository. If Redis eviction deletes a session key, every node loses access to that session. Sticky sessions cannot protect data already lost in Redis.

Cluster-level consequences:

- Many users get logged out around the same time.
- Nodes may simultaneously create new sessions, increasing write load.
- Users retry logins or requests, creating traffic bursts.
- Session events/cleanup may not clearly reflect eviction as the cause.
- Failing over to a replica may or may not retain the latest state depending on replication/persistence and incident timing.

With Redis Cluster, memory limits and eviction apply per node/shard. One hot or full shard can evict keys on that shard even while cluster-wide average memory has free space. Monitor each shard, key distribution, and hot keys—never rely solely on cluster averages.

## 13. Redis Persistence and Eviction Are Separate Topics

Eviction decides which keys are dropped when the memory policy needs to reclaim space. Persistence such as RDB snapshots or AOF determines what is written to disk for restart recovery. Replicas/failover determine continued availability during node failures.

These mechanisms do not substitute for one another:

- Enabling AOF does not prevent `allkeys-lru` from deleting sessions under memory pressure.
- Having a replica does not guarantee keys evicted on the primary remain intact on replicas after sync.
- RDB snapshots may omit recent changes since the last snapshot.
- `noeviction` does not guarantee data survives power loss or storage failure.
- TTL expiration still removes sessions even when persistence is enabled.

Evaluating durability requires examining RDB/AOF policy, fsync, replication, failover, backups, and recovery. Evaluating eviction requires examining `maxmemory`, eviction policy, and memory headroom. Both configurations must be audited independently.

## 14. When Redis Hits `maxmemory` with `noeviction`

With `noeviction`, Redis rejects commands requiring additional memory once past the limit. Spring Session can hit errors when:

- Creating a new session after login.
- Updating attributes.
- Extending metadata/expiration requiring writes.
- Writing indexes or auxiliary structures.

The application must handle errors per policy:

1. Never report login success if the authenticated session was not saved and the next request cannot restore state.
2. Never swallow repository exceptions and return fake success responses.
3. Classify OOM errors separately from Redis unavailable or timeout errors.
4. Emit metrics and alerts immediately when writes fail.
5. Return an appropriate temporary service error rather than creating unshared local sessions.
6. Restore headroom by scaling capacity or safely purging non-critical cache data per procedure.

Never fall back automatically to local in-memory sessions when Redis runs out of memory. That fallback leaves nodes with divergent session state, breaks shared-session assumptions, and creates unpredictable authentication bugs.

## 15. Procedure for Handling Eviction or Memory Pressure

When `evicted_keys` rises or memory approaches `maxmemory`:

1. **Confirm scope:** standalone Redis, cluster, or managed service; which node/shard is full?
2. **Check policy:** inspect active `maxmemory` and `maxmemory-policy`.
3. **Classify data:** do sessions, caches, queues, locks, or other app keys share the instance?
4. **Inspect metrics:** used memory, RSS, fragmentation, evicted/expired keys, OOM errors, client buffers.
5. **Correlate with app:** session not-found rates, re-logins, save latency, and repository exceptions.
6. **Preserve essential data:** never run `FLUSHDB`/`FLUSHALL` to free memory.
7. **Increase headroom:** scale memory/shards or move non-critical caches to a separate store.
8. **Shed load safely:** cap cache growth, oversized session payloads, or bursty batch jobs.
9. **Re-verify policy:** if sessions are being evicted, switch to an appropriate policy after evaluating impact and write behavior.
10. **Monitor post-recovery:** eviction rate returns to 0, OOM errors cease, session saves succeed, and abnormal login rates subside.

Never switch policies directly in production without evaluating existing data and write behavior. Switching from an eviction policy to `noeviction` can trigger immediate write failures if memory already sits at the limit. Free or expand memory first and prepare application error handling.

## 16. Testing Memory Policies

Tests must run against an isolated Redis instance, never creating memory pressure on shared instances. Testcontainers can launch Redis with a small `maxmemory` and an explicit policy.

Illustrative launch command for a test container:

```bash
redis-server --maxmemory 32mb --maxmemory-policy noeviction
```

This is an illustrative test configuration. 32 MB must be large enough for Redis overhead and test workload; never extrapolate production capacity from this figure.

### Testing with `noeviction`

1. Create a session over HTTP and retain the cookie.
2. Write unrelated test data until Redis reaches the memory limit.
3. Confirm Redis rejects commands requiring further allocation.
4. Confirm the previously saved session remains readable if still within TTL and not explicitly deleted.
5. Confirm requests needing to save new sessions receive an appropriate error rather than fake success.
6. Release the test data, then confirm the repository operates normally again.

### Testing with an Eviction Policy

In an isolated container, create a session with remaining TTL and apply memory pressure using test keys. Confirm the policy can drop the session key if eligible. This test demonstrates the risk, not a recommended configuration for a session store.

### Testing TTL Separately

Create a session with a short timeout, wait for expiration, and confirm the repository rejects the expired session. Tests must distinguish normal expiration from eviction; do not merely observe a key disappearing and assume TTL works.

## 17. Redis Cluster and Managed Redis Configuration

In Redis Cluster, each shard has its own memory limit and policy. One shard can fill up due to uneven key distribution or hot keys. Monitor `used_memory`, `evicted_keys`, and OOM per primary/shard.

For managed Redis:

- Check the provider's default policy.
- Confirm whether `maxmemory-policy` can be customized.
- Determine whether `maxmemory` applies per node, shard, or plan.
- Check replica, failover, and persistence semantics.
- Inspect provider-exposed eviction and OOM metrics.
- Understand behavior during scaling/resizing or quota overages.

Never assume a managed Redis service defaults to `noeviction`. Some services impose distinct policies or limits. Check actual runtime settings via console/API and test in staging.

## 18. Common Pitfalls

| Pitfall | Risk | Proper approach |
|---|---|---|
| Using `allkeys-lru` for session Redis | Active sessions can be dropped | Use dedicated session Redis with `noeviction` and adequate capacity |
| Thinking `volatile-*` protects sessions | Sessions with TTL remain eviction candidates | Understand key layout and policy; never treat TTL as protection |
| Treating eviction as expiration | Premature session loss goes undetected | Track `evicted_keys` and `expired_keys` separately |
| Setting `maxmemory` equal to raw payload | Ignores overhead, buffers, and headroom | Measure real memory and budget headroom |
| Sharing Redis between cache and sessions | Cache growth pushes sessions out of memory | Separate deployments or choose policy for session requirements |
| Watching only cluster-average memory | One shard can fill before others | Monitor per node/shard |
| Enabling persistence and assuming zero session loss | Persistence does not prevent eviction | Evaluate eviction, replication, and persistence independently |
| Swallowing OOM exceptions on save | App may report login success while session does not exist | Classify errors and fail per contract |
| Using local sessions when Redis is full | Nodes hold divergent auth states | Return temporary error and restore shared store |
| Running `FLUSHALL` to reclaim memory | Loses all sessions and Redis data | Isolate caches, scale, or clean strictly within namespace |

## 19. Operational Checklist

- [ ] Dedicate a separate Redis for sessions if sessions need stronger protection than cache.
- [ ] Choose `noeviction` when preserving existing sessions is prioritized alongside adequate capacity/headroom.
- [ ] Understand clearly that `noeviction` causes new writes to fail when memory is full.
- [ ] Avoid `allkeys-*` for stores holding active sessions.
- [ ] Never treat `volatile-*` as safe; session keys with TTL can still be evicted.
- [ ] Separate expiration, explicit deletion, and eviction in monitoring.
- [ ] Size memory from active session count, payload distribution, overhead, and replication/buffers.
- [ ] Monitor `used_memory`, RSS, fragmentation, `evicted_keys`, `expired_keys`, and OOM/write errors.
- [ ] Monitor per shard in Redis Cluster and verify managed Redis policies.
- [ ] Do not let caches or batch workloads consume session store headroom.
- [ ] Test `noeviction`, memory pressure, TTL, and repository errors on isolated Redis.
- [ ] Never swallow save errors or fall back to local sessions when Redis is out of memory.
- [ ] Maintain runbooks for scaling memory, shedding load, relocating caches, and verifying sessions post-recovery.

Redis eviction can delete valid sessions whenever the policy allows selecting session keys; TTL does not shield keys from all eviction policies. For a session store, `noeviction` is generally the right choice to avoid random loss of active sessions, provided it is paired with capacity planning, headroom, monitoring, and write-error handling when Redis fills up. Separating session Redis from caches, tracking eviction independently of expiration, and testing memory pressure in isolated environments reduce the risk of unexpected user logouts or lost state.
# Redis Memory Policies, Eviction, and the Risk of Losing Active Sessions

Spring Session commonly uses Redis to store sessions across multiple application instances. Redis keeps sessions in memory and can attach expiration times to keys. When Redis reaches its memory limit, the `maxmemory` policy decides what happens to new data: Redis can remove existing keys (eviction) or reject write commands. This choice directly affects authentication and user experience.

For authenticated sessions, eviction must not be treated as a harmless cache cleanup mechanism. If Redis drops a key for an unexpired session, the next request may not find the session and the user is logged out early. Conversely, `noeviction` preserves existing keys but can cause session creation or updates to fail when memory is full. Choose the policy based on correctness requirements, capacity planning, and proactive monitoring.

## 1. Distinguishing Expiration and Eviction

Both mechanisms can cause keys to disappear from Redis, yet their causes and meanings differ:

- **Expiration:** the key expires according to the TTL set by the application or repository. With Spring Session, TTL ties to the session's max inactive interval. This is the intended end of lifecycle.
- **Eviction:** Redis proactively removes keys before TTL expires to satisfy the `maxmemory` policy. This is a reaction to memory pressure.

For example: a session has a 30-minute idle timeout. If the user is still active after 10 minutes yet Redis deletes the key due to memory pressure, the session is lost early before the business timeout arrives. That is eviction, not expiration.

| Mechanism | Actor | Timing | Meaning for session |
| --- | --- | --- | --- |
| Expiration | TTL and time | When lifetime elapses | Session expired per policy |
| Eviction | Redis `maxmemory` policy | When memory must be freed | Session may be lost before timeout |
| Delete | App/logout/admin | On delete command | Intentional revocation |
| Flush/restore | Operations or incident | Per infrastructure action | May lose or alter many sessions |

Never rely on eviction in place of TTL. TTL expresses session lifecycle; eviction is Redis's memory protection mechanism.

## 2. How Does Redis `maxmemory` Work?

Redis can enforce a memory limit via `maxmemory`. When memory accounted for data exceeds the threshold, Redis applies `maxmemory-policy`:

- If the policy allows eviction, Redis selects one or more eligible keys to remove.
- If the policy is `noeviction`, Redis rejects write commands that exceed the limit and returns an OOM error.
- Read commands can usually continue working, while operations needing to write or update metadata can fail.

Example configuration in `redis.conf`:

~~~text
maxmemory 2gb
maxmemory-policy noeviction
~~~

This is an illustrative example. Choose `maxmemory` based on machine size, managed Redis limits, replication, persistence, client buffers, and required headroom. Never set `maxmemory` equal to total host RAM if Redis also needs memory for overhead or the operating system.

On managed Redis services, parameters may be configured via parameter groups or provider consoles. Verify effective values at runtime; the Spring application config file does not control the Redis server's `maxmemory-policy`.

## 3. Eviction Policy Categories

Redis supports several policies. Exact names and detailed behavior should be verified against your running Redis version, though they fall into two groups:

| Policy group | Scope of removable keys | Meaning |
| --- | --- | --- |
| `noeviction` | Does not automatically remove keys | Writes exceeding limit are rejected |
| `allkeys-lru` | All keys | Prefers least recently accessed keys |
| `allkeys-lfu` | All keys | Prefers least frequently accessed keys |
| `allkeys-random` | All keys | Picks keys randomly |
| `volatile-lru` | Keys with TTL | LRU among keys with expiration |
| `volatile-lfu` | Keys with TTL | LFU among keys with expiration |
| `volatile-random` | Keys with TTL | Random among keys with expiration |
| `volatile-ttl` | Keys with TTL | Prefers keys with shorter remaining TTL |

In a Redis session store, many session keys are managed with expiration. Hence `volatile-*` can still remove session data prematurely. `allkeys-*` has broader scope and can also remove keys without TTLs, including index data or keys belonging to other apps if sharing the instance.

LRU and LFU optimize for rebuildable caches. Authenticated sessions cannot always be rebuilt: losing a session usually forces users to log in again and can interrupt active workflows. Therefore, do not pick LRU/LFU merely because they are popular defaults for caching.

## 4. Why Does Eviction Cause Active Session Loss?

An active session may consist of:

- A session hash/record holding attributes and metadata.
- A TTL or key expiration supporting the session lifecycle.
- Auxiliary keys or principal indexes if using an indexed repository.

If Redis evicts the session key before timeout, the repository may fail to find the session on the next request. The session ID remains in the browser cookie, yet the server no longer holds matching data. The application typically must treat the session as invalid and require re-authentication.

Eviction can cause:

- Users getting logged out while actively working.
- Loss of carts, wizards, or temporary session state.
- Interrupted web flows in progress.
- Spikes in login traffic when many sessions are dropped.
- Out-of-sync session indexes or auxiliary metadata, depending on which keys were evicted and the implementation.
- Elevated load on the Identity Provider or authentication service.

Never assume a session still exists just because its cookie is still present. The cookie carries only the identifier; session state lives in the repository.

## 5. Recommended Policy for Session Stores

For sessions carrying authentication significance, a safer choice is using a dedicated Redis or separate deployment and configuring:

~~~text
maxmemory-policy noeviction
~~~

This policy stops Redis from unilaterally deleting session keys merely to free memory. Upon hitting the limit, new writes fail rather than silently dropping active sessions.

This does not mean the system keeps functioning normally when memory is full. With `noeviction`:

- Creating new sessions can fail.
- Updating `lastAccessedTime` or attributes can fail.
- Logout or delete operations may still be handled depending on backend behavior, yet never assume every command succeeds.
- Requests can receive repository exceptions if the filter cannot save the session.

Applications must handle store errors safely—never treat failed session writes as successes and never allow protected requests to proceed as if session state were durably saved. Set up capacity alerts and scale capacity before hitting thresholds.

If an organization accepts premature session loss as a cache-like policy, explicitly document the business impact, how users re-authenticate, and which data may be lost. Do not apply an eviction policy to an authentication session store simply because an existing cache Redis already uses it.

## 6. Do Not Share Redis Between Cache and Sessions Without Policy Analysis

A single Redis instance may serve multiple roles:

- Spring Session.
- Cache for rebuildable data.
- Rate limits or counters.
- Queues/streams or metadata.
- Locks and coordination.

Each workload has distinct characteristics. Caches can tolerate eviction; authenticated sessions generally must remain until expiration or revocation. If a shared instance uses `allkeys-lru`, session keys can be evicted as the cache grows. If switched to `noeviction` to protect sessions, cache writes will also be rejected when full.

Solutions:

- Separate the session store from cache stores using distinct Redis deployments/clusters when possible.
- Apply dedicated capacities, alerts, and `maxmemory-policy` per workload.
- Use ACLs and network isolation to restrict access permissions.
- If sharing is unavoidable, explicitly define the policy for the whole instance and measure total memory across all workloads.

Merely using different namespaces does not separate `maxmemory-policy`. Redis logical databases also do not create independent memory limits or eviction policies per database.

## 7. Sizing Memory for Sessions

Memory estimation must rely on concurrent session count and real sizes:

\[
M_{sessions} \approx N_{active} \times S_{avg}
\]

Where:

- \(N_{active}\): concurrent sessions at peak hours.
- \(S_{avg}\): average size of one session including serialization and overhead.

Illustrative example assuming 80,000 concurrent sessions at 4 KiB average size:

\[
80.000 \times 4\text{ KiB} \approx 312.5\text{ MiB}
\]

This is only the estimated payload portion. Actual memory is higher due to Redis object overhead, key names, hash encoding, indexes, allocator fragmentation, replication buffers, persistence buffers, and client connections. Use measurements from real workloads rather than Java heap object sizes.

To size properly:

1. Measure concurrent sessions during peak hours.
2. Sample session sizes in Redis using suitable tools in a test environment.
3. Compute p50/p95/p99 percentiles of session size, not just averages.
4. Measure auxiliary keys and indexes created by the repository.
5. Add overhead, replication, persistence, and headroom.
6. Run load tests covering login, read/modify requests, logout, and expiration.
7. Forecast user growth and retention windows.

Shrinking session size is often more effective than just adding RAM. Avoid storing large object graphs, search result lists, entire shopping carts, or data reloadable from the database.

## 8. Distinguishing `maxmemory` from Physical RAM

Redis consumes memory outside key/value payload data:

- Metadata and overhead per key/object.
- Client buffers and replication backlog.
- AOF/RDB persistence buffers and copy-on-write during forks.
- Allocator fragmentation.
- Process and operating system memory.

`maxmemory` is the threshold Redis uses to apply eviction policies; it is not a promise that all remaining RAM belongs to session data. Leave enough headroom for background operations and temporary memory spikes.

Metrics commonly requiring observation:

- `used_memory` and `used_memory_peak`.
- `maxmemory` and `maxmemory_policy`.
- `used_memory_rss` and fragmentation ratio.
- `connected_clients` and client buffers.
- Replication backlog and replica status.
- `evicted_keys` and `expired_keys`.
- `rejected_connections` or OOM errors in logs/metrics.

Exact meanings of individual metrics can vary by version and managed service. Read alongside provider docs and never draw conclusions from one metric alone.

## 9. Spring Session TTL and Redis Expiration

Spring Session sets lifetimes based on `maxInactiveInterval`. When a session is accessed, `lastAccessedTime` updates per the request lifecycle and the repository adjusts expiration per implementation.

Timeout configuration example:

~~~yaml
spring:
  session:
    timeout: 30m
  data:
    redis:
      host: redis-session.internal
      port: 6379
~~~

Properties can differ by Spring Boot version. Confirm both runtime application timeout and actual key TTL in Redis.

Redis expiration does not necessarily delete keys physically the millisecond TTL hits 0; Redis uses lazy and active expiration. Spring Session repositories may also verify expiration timestamps from metadata and use auxiliary keys for expiration events. Therefore:

- A logically expired session must never be accepted just because an auxiliary key still exists.
- A physical key lingering briefly does not mean the session remains valid.
- Expiration events can arrive late or be lost if notifications are not continuously configured/received.
- Eviction can remove keys prior to TTL.

Never equate existing Redis key counts with valid session counts without applying repository semantics.

## 10. Eviction and Spring Session Auxiliary Keys

A Redis repository may manage multiple keys per session: session data, expiration markers, and principal indexes if using an indexed repository. Exact structures depend on Spring Session implementation and version.

If some keys are evicted while others remain, out-of-sync auxiliary state can arise. For instance, an index may still reference a lost session, or an expiration marker key may lack corresponding session data. Repositories and cleanup logic handle parts of this, yet never assume every form of eviction cleans up immediately and completely.

Do:

- Use repository APIs rather than deleting partial internal keys manually.
- Avoid coupling directly to internal key names without a public contract.
- Monitor session lookup misses and eviction counts.
- Test indexed session lookups after eviction in test environments.
- Periodically assess leftover auxiliary keys if the implementation provides safe observation mechanisms.

Do not run broad pattern-delete commands on production Redis to repair indexes without knowing the full key schema and impact on active sessions.

## 11. `noeviction` and Write Errors When Memory Is Full

With `noeviction`, Redis returns errors for write commands that would exceed `maxmemory`. The application can fail when:

- Creating a session after login.
- Updating attributes or `lastAccessedTime`.
- Extending expiration.
- Updating the principal index.
- Saving `SecurityContext` upon authentication completion.

Impact can be 5xx responses or errors while committing the response, depending on when the repository writes and how exceptions are handled. Never catch errors and return success if the session was not saved; the client could receive a cookie pointing to a non-existent session.

Handling design:

- Distinguish backend unavailable/OOM from non-existent session IDs.
- Log correlation IDs and error types without logging session IDs.
- Return controlled errors; never fail open for protected endpoints.
- Alert before memory approaches thresholds.
- Autoscale or expand capacity through controlled procedures.
- Maintain a runbook for Redis hitting `maxmemory`.

Never continuously retry the same write while memory remains full. Retrying frees no memory and amplifies load.

## 12. Persistence, Replication, and Session Loss Risk

Eviction is not the only source of session loss. Redis persistence and replication carry trade-offs:

- RDB snapshots may omit changes made after the latest snapshot.
- AOF with periodic fsync can lose a small window of recent writes on server crash, depending on configuration.
- Replication is typically asynchronous; failover may promote a replica lacking the very latest writes.
- Restoring an older backup can lose newer sessions or resurrect revoked sessions.

No single persistence configuration suits every system. Sessions can often be recreated by asking users to log in again, so an organization may tolerate limited session loss. However, distinguish accepting user re-login from accepting invalid authentication or resurrected legacy permissions.

If zero session loss across failover is required, evaluate durability, replication acknowledgements, managed service guarantees, and deployment architecture. Stronger durability options can affect latency and throughput.

## 13. Monitoring Eviction and Memory Pressure

Monitor Redis with metrics and alerts:

| Metric | What to watch | Risk signal |
|---|---|---|
| `used_memory` / `maxmemory` | Usage relative to limit | Sustained climb near threshold |
| `evicted_keys` | Number of evicted keys | Rising while session store is active |
| `expired_keys` | Number of TTL-expired keys | Rising may be normal; compare against session expiry |
| rejected writes / OOM | Rejected write commands | Session create/update failures |
| `used_memory_rss` | Actual process RAM | RSS abnormally high relative to data |
| fragmentation ratio | Allocator fragmentation | Evaluate reclaim/defrag needs |
| `connected_clients` | Client count | Unusual growth or bloated buffers |
| replication lag | Replica delay | Failover risks losing recent writes |

Inspect configuration and state via `redis-cli` in environments with proper permissions:

~~~text
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

Managed Redis may block `CONFIG GET` or expose partial info. Use provider dashboards/metrics APIs as needed. Never place output containing sensitive details into public logs.

Set multi-tier alerts—for example, warning when memory exceeds target operating bands and critical before hitting `maxmemory`. Base exact thresholds on growth rates and the lead time needed to expand capacity.

## 14. Testing Eviction and `noeviction`

Never push production Redis to `maxmemory` to see which sessions disappear. Use a test container or staging Redis instance with a small memory cap and synthetic data.

Tests should cover:

1. Create a session with a sufficiently long TTL.
2. Read it back to verify the session exists.
3. With `allkeys-lru` or `volatile-lru`, apply controlled memory pressure and observe that the session can be evicted prior to TTL.
4. With `noeviction`, fill the test store and verify writes return OOM errors.
5. Verify the application handles write errors without issuing a fake-success session cookie.
6. Verify lost session IDs are not accepted as valid sessions.
7. Check principal indexes and auxiliary keys after eviction.
8. Test failover/restore separately to distinguish key loss from eviction versus write loss from durability.

Test outcomes should not depend on Redis picking one exact key under LRU/LFU; algorithms sample and approximate. Test overall policy behavior and early session-loss potential rather than asserting a specific key is always chosen.

## 15. Incident Response Procedure When `evicted_keys` Rises

When eviction is detected in a session store:

1. Confirm whether the Redis instance/cluster holds only sessions or shares space with caches.
2. Check `maxmemory`, `maxmemory-policy`, `used_memory`, and growth rate.
3. Determine whether eviction timestamps match user logouts or session lookup misses.
4. Inspect keyspace and indexes using safe tools; never dump session payloads into tickets.
5. Shed cache or non-critical workloads if sharing Redis.
6. Expand memory or split out the session store per runbook.
7. If switching policy to `noeviction`, immediately assess write OOM risk and ensure adequate headroom.
8. Determine whether lost sessions require users to log in again or require business recovery procedures.
9. Monitor `evicted_keys`, OOM errors, session misses, and login rates after remediation.

Do not attempt to recover evicted sessions by rebuilding session records from cookies. Cookies do not carry attributes or sufficient authentication proof to restore server state. Users must re-authenticate through a secure flow.

## 16. Reference Operational Configuration

A separated session store design might look like:

~~~text
Redis deployment: redis-session
maxmemory: per capacity plan, e.g., 4gb
maxmemory-policy: noeviction
TLS: enabled
Authentication/ACL: dedicated to application
Persistence/replication: per RPO/RTO
Monitoring: memory, evicted_keys, OOM, latency, replication lag
~~~

Spring Session application:

~~~yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: customer-portal:session
      flush-mode: on-save
      save-mode: on-set-attribute
  data:
    redis:
      host: redis-session.internal
      port: 6379
      ssl:
        enabled: true
~~~

This is an illustrative template; verify exact property names and options available in your Spring Boot/Spring Session version. `maxmemory` and `maxmemory-policy` are configured on the Redis server, not inside Spring Session YAML.

## 17. Common Pitfalls

| Symptom | Possible cause | Direction to resolve |
| --- | --- | --- |
| Users logged out before timeout | Session keys evicted | Check `evicted_keys` and `maxmemory-policy` |
| Logins fail when Redis is full | `noeviction` rejects session save | Expand capacity, shrink payloads, and handle OOM |
| Cache works while sessions vanish | Cache and session share Redis with eviction | Separate deployments or align policy by workload |
| `evicted_keys` is 0 yet sessions still vanish | Could be expiration, delete, failover, or restore | Cross-check TTL, audits, replication, and application logs |
| Data memory looks low yet Redis hits `maxmemory` | Overhead, buffers, replication, or fragmentation | Compare `used_memory`, RSS, and headroom |
| Index remains yet session not found | A related key was evicted or cleanup lagged | Use repository APIs and check index behavior |
| New sessions vanish after failover | Replica had not received latest writes | Check replication lag and durability guarantees |
| OOM logs climb continuously | Retrying writes while memory never drops | Stop infinite retries, scale out, or shed load |

## 18. Design and Operations Checklist

- [ ] Determine whether Redis holds authentication sessions or only rebuildable cache.
- [ ] Distinguish TTL expiration from `maxmemory` eviction.
- [ ] Select `noeviction` for session stores when sessions must persist until timeout/revocation.
- [ ] Budget memory from session counts, session sizes, key overhead, indexes, and headroom.
- [ ] Separate session Redis from cache workloads using eviction policies when feasible.
- [ ] Never treat namespaces or logical databases as `maxmemory` isolation.
- [ ] Monitor `used_memory`, `maxmemory`, `evicted_keys`, OOM, and replication lag.
- [ ] Handle write failures safely without issuing unsaved sessions.
- [ ] Align TTL with idle timeout and understand repository expiration semantics.
- [ ] Test eviction/`noeviction` in isolated environments.
- [ ] Maintain runbooks for rising eviction or OOM events.
- [ ] Evaluate persistence, replication, and restores as distinct sources of session loss.

Redis eviction is a memory management mechanism, not a session lifecycle policy. With Spring Session, evicting a key can drop user sessions before idle timeout; `noeviction` avoids dropping keys yet requires proactive capacity management and write-error handling when full. An appropriate design typically combines dedicated session Redis, `noeviction`, consistent TTLs, capacity headroom, and eviction/OOM monitoring. Paired with load tests and clear runbooks, systems reduce active session loss risk and handle session-store memory pressure predictably.
