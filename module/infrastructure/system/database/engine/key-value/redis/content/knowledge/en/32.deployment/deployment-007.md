# Readiness Checks, Liveness Checks, and Graceful Shutdown in Redis

## 1. Context and Objectives

Redis is a key-value data system supporting `String`, `Hash`, `Set`, `Sorted Set`, `Streams`, TTL, and persistence mechanisms like RDB/AOF. When deploying Redis for caching, sessions, idempotency, queues, or Java applications, having the `redis-server` process running is **not enough** to conclude Redis is ready to serve traffic. Conversely, a node resynchronizing from its primary may not yet be ready for certain requests while still being a completely healthy process that should not be restarted repeatedly.

In the **Deployment** chapter, this lesson focuses on three operational decisions:

1. **Readiness:** should the orchestrator or application place this node into the request-serving path right now?
2. **Liveness:** is the process still responsive enough at a basic level to stay alive, or does it need restarting?
3. **Graceful shutdown:** how do we stop accepting new work, protect data according to RPO/RTO commitments, and stop Redis cleanly during maintenance, scale-down, or rolling upgrades?

Learners should be able to inspect Redis with `redis-cli`, design suitable probes for standalone/Sentinel/Cluster setups, test configurations on Kubernetes, and write verifiable shutdown runbooks.

## 2. Distinguishing Startup, Readiness, and Liveness

| Check | Operational question | Success | Failure in Kubernetes |
|---|---|---|---|
| **Startup probe** | Has Redis finished initial startup enough for other probes to run? | Ends startup phase; enables liveness/readiness checks | If failure threshold is exceeded, the container restarts |
| **Readiness probe** | Is the Pod eligible to **receive traffic from a Service** for its defined role? | Pod marked Ready and eligible as an endpoint | Pod marked Not Ready; normally removed from Service traffic paths, **not restarted solely for readiness failure** |
| **Liveness probe** | Has the Redis process become unresponsive enough to require restarting? | Keeps running | After configured consecutive failures, kubelet restarts the container |

Readiness and liveness have distinct evaluation scopes:

- Redis returning `PONG` confirms a connection path and `PING` execution work, **without proving** the node can accept application writes.
- A replica may be alive yet unable to accept writes like a primary. Whether it is "ready" depends on whether the endpoint serves **replica reads** or **primary writes**.
- A Redis instance loading an RDB/AOF dataset may temporarily not answer app requests. Allow a reasonable load window via a startup probe; avoid turning long startup times into a restart loop.
- In Sentinel/Cluster, role transitions or slot moves can cause temporary readiness changes. Restarting a node simply because topology is transitioning can prolong the outage.

**Principle:** liveness checks the bare minimum to decide restarts; readiness checks serving conditions for a **specific traffic path**; startup gives time for booting, RDB/AOF loading, and needed sync.

### 2.1. Orchestration Flow Diagram

~~~mermaid
flowchart TD
    A["Start redis-server"] --> B{"Startup probe passes?"}
    B -- "Not yet, within threshold" --> B
    B -- "Exceeded threshold" --> R["Restart container"]
    B -- "Passed" --> C["Enable readiness and liveness"]
    C --> D{"Liveness passes?"}
    D -- "No, exceeded threshold" --> R
    D -- "Yes" --> E{"Readiness passes?"}
    E -- "Yes" --> F["Allow eligible traffic"]
    E -- "No" --> G["Temporarily exclude from Service traffic"]
    F --> C
    G --> C
~~~

This diagram shows basic Pod probe behavior. In reality, Kubernetes also involves terminating endpoints, existing open connections, load balancing, and endpoint propagation delays; readiness does not automatically close existing TCP connections.

## 3. Redis Health Signals to Inspect

### 3.1. Connectivity, Authentication, and Responses

On a test node, inspect:

~~~bash
# Check a local Redis process without auth/TLS.
redis-cli -h 127.0.0.1 -p 6379 --raw PING
# PONG

# Redis version, uptime, and baseline server info.
redis-cli -h 127.0.0.1 -p 6379 INFO server

# Primary/replica role and replication link.
redis-cli -h 127.0.0.1 -p 6379 INFO replication

# Dataset loading and persistence status.
redis-cli -h 127.0.0.1 -p 6379 INFO persistence

# Use only on a Redis Cluster node.
redis-cli -h 127.0.0.1 -p 6379 CLUSTER INFO
~~~

When authenticating with ACLs, use a dedicated user restricted to the minimum permissions needed by probes. Distribute the password via a Secret; it can be supplied via `REDISCLI_AUTH` in the probe script's environment, combined with `--user` for ACLs. With TLS, add `--tls` and CA/certificate flags matching the server setup. Never embed passwords in commands, logs, public `redis.conf` files, or sample URLs.

When inspecting output, check for the **exact expected response** rather than relying solely on exit code or socket presence. For example:

~~~sh
# Lightweight PING check for liveness.
# Assumes probe already has connection, AUTH/TLS configuration if required.
reply="$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" || exit 1
[ "$reply" = "PONG" ] || exit 1
~~~

Redis can return errors like `NOAUTH`, `LOADING`, or fail to connect. Never treat those responses as a passing probe.

### 3.2. Data Loading and Persistence Status

`INFO persistence` provides useful fields:

| Signal | Operational meaning |
|---|---|
| `loading` | `1` means Redis is loading data into memory; generally not yet suitable for serving requests |
| `rdb_last_bgsave_status` | Indicates whether the latest RDB save succeeded or failed |
| `aof_enabled`, `aof_last_write_status` | Monitors whether AOF is active and whether AOF writes are failing |
| `aof_rewrite_in_progress`, `rdb_bgsave_in_progress` | Background task running; **does not automatically mean the node is unready** |

If Redis uses RDB/AOF and restarts on a large dataset, measure actual load duration. Prolonged `loading:1` rightly causes readiness to fail, whereas an overly tight liveness probe would repeatedly kill the process before loading completes.

Persistence failures—such as disk errors making Redis reject writes via `stop-writes-on-bgsave-error`—may not show up in `PING`. Monitor persistence and verify critical app writes; never assume `PONG` means writes succeed.

### 3.3. Role and Replication

Sample `INFO replication` snippet:

~~~text
# Replication
role:master
connected_slaves:2
...
~~~

Or on a replica:

~~~text
# Replication
role:slave
master_link_status:up
master_sync_in_progress:0
...
~~~

On a replica serving relatively fresh reads, readiness should usually check `master_link_status`, ongoing sync, and business-accepted replication lag limits. Because Redis replication is asynchronous, a replica replying `PING` does not mean it has caught up with the primary. Flows requiring read-after-write consistency risk stale data if routed to a replica.

Never enforce `role:master` on **every** Redis Pod: replicas would never become ready, breaking replica Services and topology operations. Probes must match the exact function each Pod/Service serves.

### 3.4. Redis Cluster and Sentinel

- **Redis Cluster:** `CLUSTER INFO` reflects slot distribution, where `cluster_state:ok` is a useful signal. Combine with `CLUSTER NODES`/`CLUSTER SLOTS` (or `CLUSTER SHARDS` where supported) and verify clients handle `MOVED`/`ASK`. `PING` on one node does not prove the entire keyspace is accessible.
- **Redis Sentinel:** distinguish Sentinel processes, Redis primary/replica nodes, and the master address clients receive. `SENTINEL get-master-addr-by-name <master-name>` shows which master Sentinel currently sees; `SENTINEL CKQUORUM <master-name>` checks configured quorum reachability. These are **HA diagnostic** commands, not liveness checks for individual Redis nodes.
- **Java clients:** Lettuce/Jedis or Spring Data Redis must be configured for the right Sentinel/Cluster mode, timeouts, bounded retries, and topology refresh. Even after a Pod turns Ready, clients still need to reconnect or refresh slot maps after failover.

Node-level readiness alone also does not prove the Java API has recovered. Application-level tests must verify read/write behavior, primary routing, response latency, and business correctness.

## 4. Defining Readiness by Traffic Path

A readiness policy can be structured in four layers:

1. **Connectivity:** ability to talk to Redis on the right host/port with AUTH and TLS.
2. **Data:** Redis is no longer `loading`; if a replica, sync meets required freshness.
3. **Role/topology:** role, slots, or primary address matches how clients use this node.
4. **Business serving capability:** critical commands succeed within latency and correctness commitments.

| Path type | Reference readiness conditions | Insufficient checks |
|---|---|---|
| Standalone serving writes | `PING=PONG`, `loading:0`, role is primary; watch write/persistence alerts | Checking only TCP port 6379 |
| Sentinel-managed primary | Like standalone, plus clients update to current master route | Reading static role from old config |
| Replica serving reads | `PING=PONG`, not loading, replication link up and lag within app threshold | Checking only `role:slave` |
| Redis Cluster | Node serves traffic with valid role/slots; monitor cluster health and client paths | Checking only one node returns `PONG` |
| Cache with origin fallback | Redis ready or app cleanly switches to designed fallback mode | Automatically marking entire app Not Ready whenever cache drops |

**Write readiness is more than "not loading."** Redis can answer `PING` yet reject `SET` due to ACLs, full memory, read-only replica state, or persistence policies. An isolated write canary at an appropriate cadence can verify end-to-end health. If using a canary, write to a dedicated namespace with a short TTL, clean up safely, and limit frequency; avoid creating side effects or heavy load every few seconds just for probes.

For Java services, never couple application liveness strictly to Redis availability. Short Redis outages should normally be handled via timeouts, circuit breakers, and fallback or partial degradation policies. Restarting every JVM whenever Redis fails over can turn a brief issue into a cascading outage.

## 5. Sample Kubernetes Probe Configuration

### 5.1. Assumptions and Limitations

The YAML snippet below is the **`spec` portion of a standalone write-serving Redis Pod** using loopback `127.0.0.1:6379` **without AUTH/TLS** to keep the structure clear. In real deployments, move probe commands into a script/binary configured with auth/TLS and role policies, storing credentials in a Kubernetes Secret. Timing values are examples only and must be tuned to dataset size and measured startup durations.

~~~yaml
# Pod spec snippet, not a complete StatefulSet manifest.
spec:
  terminationGracePeriodSeconds: 120
  containers:
    - name: redis
      startupProbe:
        exec:
          command:
            - sh
            - -ec
            - 'test "$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" = "PONG"'
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 60

      readinessProbe:
        exec:
          command:
            - sh
            - -ec
            - |
              test "$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" = "PONG"
              redis-cli --raw INFO persistence | tr -d '\r' | grep -qx 'loading:0'
              redis-cli --raw INFO replication | tr -d '\r' | grep -qx 'role:master'
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 3
        successThreshold: 1

      livenessProbe:
        exec:
          command:
            - sh
            - -ec
            - 'test "$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" = "PONG"'
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
~~~

Design rationale:

- `startupProbe` allows up to roughly 5 × 60 = **300 seconds** before Kubernetes restarts due to failed startup; liveness/readiness stay disabled until startup succeeds.
- `readinessProbe` marks Ready only when Redis responds, finished loading, and holds the primary role for the write endpoint. This **applies strictly to the standalone assumption** in this example. When replicas promote or roles shift in Sentinel/Cluster, endpoints and probes must match that topology.
- `livenessProbe` checks only `PING` to detect an unresponsive process, avoiding using replication state or cluster-wide status as a trigger for local container restarts.
- `timeoutSeconds` and `failureThreshold` must balance prompt failure detection against false positives under load. `terminationGracePeriodSeconds` must cover draining work, flushing/saving data, and exiting cleanly.

In real configs, update **all three** `redis-cli` commands in readiness—including the `INFO` calls—to share identical host, TLS, and ACL settings. Probes can invoke a shared wrapper script with common connection settings. Credentials for `redis-cli` must come from secret management without printing to logs; never embed plaintext passwords in YAML.

### 5.2. Why Avoid One Complex Probe for Everything?

Suppose a Redis primary loses connection to a replica for 20 seconds:

- The replica may no longer meet readiness for serving **fresh reads**; removing it from read traffic is reasonable.
- The Redis primary may still accept valid writes, or business policy may pause writes if replication safety drops; that is a **readiness/application policy** decision, not a process crash by default.
- Putting `connected_slaves >= 1` into the primary's liveness probe causes kubelet to restart Redis over a replica network drop, worsening the incident.

Similarly, temporary Cluster slot transitions are not proof that individual processes are "dead." If Kubernetes restarts multiple nodes concurrently because liveness probes check `cluster_state:fail`, the cluster can lose quorum and prolong recovery.

### 5.3. Tuning Probes in StatefulSet

Redis often runs in a `StatefulSet` for stable node identity and persistent volumes. During rolling updates:

- Base startup budget on actual RDB/AOF load time for the volume size so `startupProbe` is not too short.
- Coordinate update order so sufficient primaries/replicas or quorum stay online while one Pod stops.
- Readiness for a syncing replica differs from a primary; checks must align with controller orchestration and Service routing.
- Never equate Pod Ready with full Redis Cluster slot coverage or Sentinel quorum; verify system-wide health separately.

When Kubernetes terminates a Pod, `terminationGracePeriodSeconds` starts ticking; `preStop` hooks (if any) share that exact time budget. Kubelet sends `SIGTERM`, and after the remaining grace period, kills the process with `SIGKILL`. Adding `sleep` or a long drain hook will not protect Redis if not enough time remains for Redis to flush data and exit.

## 6. Shutting Down Redis Safely: Goals and Sequence

### 6.1. What Must "Graceful Shutdown" Guarantee?

Safe process termination aims to:

- Stop directing new requests based on the node's role so apps stop writing to an endpoint about to close.
- Let in-flight commands finish or let apps retry under controlled mechanisms. Redis processes commands sequentially in its core engine, yet clients can lose replies when connections drop; never assume retrying a write is automatically safe.
- Honor persistence policies, replica/HA setup, backups, and workload RPO/RTO commitments.
- Shut down via mechanisms supported by Redis and the orchestrator instead of starting with `kill -9`.

No single stop command guarantees zero data loss in all cases: replication is asynchronous by default; `appendfsync everysec` does not guarantee RPO = 0; when writes shift to a new primary, acknowledged writes and application idempotency must still be accounted for.

### 6.2. Maintenance Sequence for Standalone Redis

1. **Identify impact scope:** does Redis hold rebuildable cache or irreplaceable business state? List Java apps, endpoints, namespaces, sessions, TTLs, and Streams in use.
2. **Select maintenance window and recovery plan:** confirm valid backups exist, persistence works, and RPO/RTO expectations are met.
3. **Drain new requests:** pull the node from Service/load balancer if applicable; let clients finish or fall back to degraded/maintenance mode as designed. Observe remaining active connections.
4. **Check status before stopping:** `INFO persistence`, `INFO replication`, memory and disk usage, AOF/RDB errors. If a fresh snapshot is required, execute a backup/snapshot plan with budgeted wait time.
5. **Send a normal shutdown signal:** prefer `SIGTERM` via service manager/container runtime or Redis's `SHUTDOWN` command over an admin channel. Wait for clean exit within budget.
6. **Verify:** process stopped, persistence/backup artifacts valid per procedure, logs clean, and app transitioned as expected.
7. **Restart and re-enable traffic:** confirm startup, readiness, data integrity, and critical features before opening traffic.

Example commands in a **test environment or scheduled maintenance window**:

~~~bash
# Inspect state before stopping.
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 INFO replication

# Request normal Redis shutdown.
redis-cli -h 127.0.0.1 -p 6379 SHUTDOWN

# Explicitly force an RDB save on shutdown (needs sufficient disk/time).
redis-cli -h 127.0.0.1 -p 6379 SHUTDOWN SAVE
~~~

**The two `SHUTDOWN` commands are mutually exclusive choices**, not run back-to-back: once the first succeeds, the server exits. `SHUTDOWN SAVE` forces an RDB save on exit, which can lengthen shutdown and fail if disk/permissions are lacking. `SHUTDOWN NOSAVE` explicitly skips RDB saving on exit; never use it just to speed up shutdown without accepting the data and persistence consequences.

Redis may close the control connection during shutdown, so a connection-lost message from `redis-cli` after `SHUTDOWN` does not indicate failure. Verify process state, logs, and data on the next startup.

### 6.3. Running Redis in Docker or Kubernetes

In containers, make `redis-server` the main process (PID 1)—e.g., via `exec redis-server ...` in shell entrypoints—so Redis receives stop signals. Docker/Kubernetes sends `SIGTERM` to PID 1, letting Redis perform a controlled shutdown; the timeout before forced kill must allow necessary persistence work.

Example:

~~~bash
# Example stopping container named redis-demo; timeout is illustrative.
docker stop --time 120 redis-demo
~~~

For Kubernetes:

1. Design **traffic draining** and stop writes before Pod exit; note Service endpoint removal does not automatically terminate already-open Redis TCP connections.
2. Consider a `preStop` hook if needed to notify apps or coordinate failover; the hook must finish within `terminationGracePeriodSeconds`.
3. Size the grace period from measured shutdown duration with real datasets/AOF/RDB plus headroom. Too short a grace period risks `SIGKILL` before data flushes/saves.
4. Watch Pod events, Redis logs, and volume status; once restarted, wait for startup/readiness before resuming traffic.

You cannot rely solely on `preStop` to ensure all clients stop writing. Applications holding persistent TCP connections or pools need reconnect, timeout, failover, and unknown-write-outcome handling.

### 6.4. Stopping a Primary in Sentinel or Cluster

With HA, the goal is usually a **controlled role handoff before stopping the old primary** so clients discover the new primary without waiting for an abrupt failure.

**Sentinel:** verify Sentinel has healthy quorum/majority, healthy replicas, advertised master address, and acceptable replication lag. Trigger a planned failover via Sentinel administration (`SENTINEL FAILOVER <master-name>` when conditions hold), then confirm clients find the new primary. Avoid repeated failovers triggered by flapping readiness.

**Redis Cluster:** inspect slots, node health, and the target replica. Planned failover is typically initiated on the **replica** using `CLUSTER FAILOVER` (avoiding arbitrary `FORCE` or `TAKEOVER`); the default mode coordinates with the primary to catch up as cleanly as possible. Take down the old primary only after verifying slot ownership transfer and client topology updates.

Example inspection commands (**not an automated production script**):

~~~bash
# Sentinel: verify primary address and quorum.
redis-cli -h sentinel.internal -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h sentinel.internal -p 26379 SENTINEL CKQUORUM mymaster

# Cluster: verify topology before/after planned failover.
redis-cli -h redis-node.internal -p 6379 CLUSTER INFO
redis-cli -h redis-node.internal -p 6379 CLUSTER NODES
~~~

In Java applications, a write sent right before failover may have executed on Redis while its response was lost, or may not have replicated to the new primary. Therefore, operations with side effects—like creating orders, debiting balances, or publishing messages—require **idempotency**, transaction IDs/unique constraints in durable storage, and reconciliation. `WAIT` can wait for replicas to acknowledge recent writes on the **same writing client connection**, yet does not equal a strongly durable commit and does not convert asynchronous replication into synchronous replication.

### 6.5. Special Considerations for Streams and TTL Data

If Redis holds Streams, inspect consumer groups, pending entries, processed IDs, and the origin event store. Stopping a Stream worker requires finishing or letting un-ACKed items be reclaimed cleanly; stopping Redis requires protecting Stream data via matching persistence/replication. Applications must tolerate reprocessing.

Keys with TTL continue aging with wall-clock time. After maintenance, caches and sessions can legitimately expire; that is normal data lifecycle behavior, not necessarily a recovery bug. Avoid restoring stale backups that resurrect revoked tokens or expired idempotency keys.

## 7. Testing Probes and Shutdown in Practice

Run tests in staging with AUTH/TLS, persistence settings, datasets, latency, and topology close to production. Populate representative data mixing `String`, `Hash`, `Set`, `Sorted Set`, and `Streams` with TTLs, consumer groups, and replica state.

| Simulated scenario | Expected readiness | Expected liveness | Evidence to collect |
|---|---|---|---|
| Redis starting, loading RDB/AOF | Not Ready until data ready | Startup probe gives enough time; no restart loop | Load duration, startup probe failures, Redis logs |
| Redis healthy in expected endpoint role | Ready | Healthy | `PING`, role, loading status, Java API success |
| Replica loses link to primary while process responsive | May be Not Ready for low-lag read paths | Healthy, no restart over network blip | `INFO replication`, lag, policy-compliant read results |
| Primary demoted during planned failover | Not Ready for old primary-only endpoint | Still Healthy | New route, role, `MOVED`/`ASK` or Sentinel discovery |
| Redis stops answering `PING` beyond threshold | Not Ready | Fail, eligible for restart | Kubelet events, restart count, hang root cause |
| Disk/persistence fails while Redis still answers `PONG` | Write policy may fail; trigger alert or app check | Not necessarily failing | `INFO persistence`, write canary results, error logs |
| Rolling restart with large dataset | Ready only after validly serving | Startup avoids restart loop | Stop duration, load time, reconnects, app errors |
| Stop primary with standby replica | Traffic shifts to new role | Scheduled shutdown, probes do not act as failover controller | Traffic drop/resume timestamps, data loss/replay, RPO/RTO |

### 7.1. Acceptance Criteria for a Drill

- **Startup:** dataset loads completely within measured time; no restart loops from undersized probes.
- **Readiness:** nodes lacking required role/state are excluded from new Service traffic; eligible nodes return within acceptable latency.
- **Liveness:** real process hangs are detected and restarted; normal failover or brief replica disconnects **do not** trigger cascading restarts.
- **Graceful shutdown:** no new writes hit a drained node; process receives shutdown and exits before grace period expires; persistence reports zero errors.
- **Business recovery:** Java clients reconnect to right endpoints, read/write APIs and Streams tasks run properly; TTL, idempotency, consistency, and post-failover data are reconciled.
- **RPO/RTO:** record fault timestamp, newest recovered data point, and time app meets recovery criteria; compare against per-data-group targets.

Do not stop at checking "Pod came back up." Where Redis is the source of truth, prove the backup/AOF/replica recovery point meets targets. For database-backed caches, measure cold-cache load resilience so the origin database does not collapse right after restart.

### 7.2. Example Outage Calculation During Rolling Maintenance

Suppose maintaining a primary Redis with a replica: at **14:00:00** traffic routing shifts; at **14:00:08** the new replica is confirmed as primary; at **14:00:16** the Java app completes reconnect and smoke tests; at **14:00:25** the old Redis finishes stopping.

If the application lost service at 14:00:00 and resumed meeting standards at 14:00:16, **business downtime is 16 seconds**, even though the old container exited later. Never use container exit time as RTO. RPO must be measured separately from acknowledged writes and surviving data on the new primary or durable store; you cannot infer RPO merely from running a planned failover.

## 8. Common Issues and How to Handle Them

| Symptom | Common cause | Troubleshooting steps |
|---|---|---|
| Pod restarts repeatedly while Redis loads | Missing startup probe or too short; liveness checks readiness conditions | Inspect Redis loading time, `startupProbe`, `failureThreshold`, and events |
| Redis returns `PONG` yet app writes fail | Read-only replica, ACL, OOM, persistence error, wrong slot/route | Check role, AUTH/TLS, logs, `INFO persistence`, memory policy, controlled write canary |
| Pod Ready yet Java clients cannot connect | Probe checks loopback unlike real network path; misconfigured topology/ACL/TLS/DNS | Test via app-used endpoint in Sentinel/Cluster mode |
| Replica restarts when primary loses network | Liveness checks `master_link_status` | Move replication checks to readiness/monitoring; keep liveness minimal |
| Pod shutdown hits `SIGKILL`, slow boot or data loss follows | Grace period too short, shell swallows `SIGTERM`, slow snapshot/AOF | Check PID 1, `exec`, shutdown time, disk, and persistence logs |
| Rolling update leaves Redis Cluster missing slots | Stop order and failover mismatch topology, missing replicas/quorum | Design update strategy, topology validation, check `CLUSTER INFO` |
| App duplicates processing after failover | Retrying unknown-outcome writes, missing idempotency/dedupe | Design unique IDs, reconcile durable source, check pending Streams |
| Liveness green yet latency spikes sharply | Lightweight `PING` does not reflect load/business commands | Monitor latency, slowlog, CPU, memory, network, and synthetic workloads |

Do not blindly fix every error with a restart. If the failure stems from a full disk, bad ACL config, broken cluster quorum, or accidentally deleted data, restarting Redis fails to address the cause and extends recovery time.

## 9. Hands-On Exercise

A Java system uses Redis with one primary, two replicas, and three Sentinels. Redis holds `product:*` cache, `session:*` with TTL, and a Stream `orders:events`. On Kubernetes, every Redis Pod uses the liveness probe:

~~~sh
redis-cli INFO replication | grep 'master_link_status:up'
~~~

After a network change, one replica loses its primary link for 25 seconds; every process still replies `PONG`. The replica Pod restarts twice, the Java client reports task distribution errors, and pending Stream entries pile up.

Answer:

1. Why is the current liveness probe wrong? On the primary, what result will this check likely produce?
2. What conditions should be set for **startup**, **read-serving replica readiness**, and **liveness** to avoid cascading restarts?
3. During a primary rolling upgrade, which milestones must be observed before stopping the old primary and routing writes to the new primary?
4. If Stream entries are un-ACKed and a write near failover has an unknown outcome in the Java client, how should the application handle it?
5. Which tests prove the maintenance window meets RTO and keeps data loss within RPO?

**Hint:** `master_link_status:up` reflects a **replica's upstream connection**, not process liveness; a primary has no reason to emit that field the same way. That probe could even restart healthy primaries. Liveness should check basic Redis responsiveness; replica readiness checks link and replication lag per read policy; startup allows dataset loading. When switching primaries, verify replica status, Sentinel quorum, new master state, Java client routing, and idempotent task processing.

## 10. Key Takeaways

- **Startup** lets Redis finish initializing; **readiness** governs accepting suitable traffic; **liveness** decides whether the process needs restarting.
- `PING=PONG` checks basic connectivity/responsiveness. Role, loading, replication, Cluster slots, ACLs, persistence, and write capability must be evaluated separately.
- Probes must align with **role and traffic path**. Never use replication blips or cluster-wide state in liveness probes to mass-restart living nodes.
- **Graceful shutdown** combines traffic draining, data status checks, HA role handoffs, `SIGTERM`/`SHUTDOWN`, and outcome verification. Allocate enough time for persistence and connection draining.
- Green readiness does not replace backups, idempotency, or RPO/RTO proof. Only drills using representative data and real Java clients show whether deployment recovery is safe.
