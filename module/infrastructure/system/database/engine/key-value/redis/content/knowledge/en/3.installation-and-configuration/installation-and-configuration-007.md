# Reading and Changing Redis Configuration with CONFIG GET and CONFIG SET

Redis is a key–value data store operating primarily in RAM, providing Strings, Hashes, Sets, Sorted Sets, Streams, TTL, and persistence mechanisms. When deploying caches, sessions, transactions, replication, clustering, or using Redis from a Java application, settings such as `maxmemory`, `maxmemory-policy`, `save`, and `appendfsync` directly affect performance and post-crash behavior.

In the **Installation and Configuration** section of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, two essential commands to master are:

- **`CONFIG GET`:** reads the configuration value currently used by the running Redis process.
- **`CONFIG SET`:** asks Redis to change a parameter that supports runtime modification.

The most important point: **changing the running configuration does not automatically mean the change is saved for reuse after Redis restarts**. To operate safely, you need to understand configuration layers, how to verify the new value, how to roll back, and when to use `CONFIG REWRITE`.

## 1. How Does Redis Load and Use Configuration?

At startup, Redis determines parameter values from built-in defaults, a configuration file (if used), command-line arguments, or the deployment environment's configuration mechanism. While running, certain parameters can be modified using `CONFIG SET`.

```mermaid
flowchart TD
    Default["Redis built-in defaults"] --> Launch["Start Redis process"]
    File["redis.conf / startup options"] --> Launch
    Launch --> Runtime["Effective config in running Redis"]
    Read["CONFIG GET"] -->|Read| Runtime
    Set["CONFIG SET"] -->|Change runtime-editable param| Runtime
    Runtime -->|If config can be rewritten| Rewrite["CONFIG REWRITE"]
    Rewrite --> File
    Runtime --> Operate["Affects commands, memory, logging, persistence..."]
    Restart["Restart / recreate instance"] --> Launch
```

The diagram illustrates the general path. In containers, Kubernetes, or managed Redis services, configuration may be generated from templates, ConfigMaps, charts, or a control plane. In those environments, **the actual configuration source to manage** may live outside the `redis.conf` file inside the process.

Three states to distinguish:

| State | Meaning | How to Verify |
| --- | --- | --- |
| **Value in configuration source** | Value expected to be used by a fresh startup or deployment | Check the file, deployment manifest, or service config page |
| **Runtime value** | Value Redis is using at the moment of the query | `CONFIG GET` |
| **Actual operational state** | How much RAM Redis is using, whether evictions occur, whether AOF and snapshots succeed | `INFO`, `SLOWLOG`, and OS/monitoring metrics |

For example, the configuration source sets `maxmemory 1gb`. An operator changes runtime to `2gb` via `CONFIG SET`. `CONFIG GET maxmemory` will reflect the new value; however, if Redis restarts with the old file without saving the change, the process may revert to `1gb`.

## 2. Syntax and Reading with `CONFIG GET`

Basic syntax:

```text
CONFIG GET parameter
```

`parameter` is the Redis setting name, such as `maxmemory`, `maxmemory-policy`, `appendonly`, or `timeout`. You can pass a pattern containing `*` to find matching parameters. Newer Redis versions support multiple names/patterns in a single command; for broad compatibility and readability, the examples below mostly query one name at a time.

Assuming Redis runs in the lab at `127.0.0.1:6379`:

```bash
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory-policy
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET timeout
```

Redis returns **parameter name – current value** pairs. Display formatting depends on `redis-cli` and the RESP protocol version (e.g., array or map output). With `--raw`, output may print in cleaner lines:

```bash
redis-cli --raw CONFIG GET maxmemory
```

Illustrative output if the memory limit is set to 512 MiB:

```text
maxmemory
536870912
```

**Unit to watch out for:** `maxmemory` is typically reported by Redis in **bytes**. A configured value like `512mb` corresponds to `512 × 1024 × 1024 = 536870912` bytes, not the string `"512mb"` in the returned result.

### 2.1. Finding Parameters with a Common Prefix

```bash
redis-cli CONFIG GET "maxmemory*"
redis-cli CONFIG GET "slowlog-*"
redis-cli CONFIG GET "aof-*"
```

The pattern `maxmemory*` can return `maxmemory`, `maxmemory-policy`, `maxmemory-samples`, and others depending on version. Double quotes around the pattern prevent the shell from expanding `*` before sending the command to Redis.

Syntactically, you can query `CONFIG GET "*"` to view parameters the server exposes. However, **never paste the entire output into public logs or external support systems**, as some settings can be sensitive, and which values Redis masks depends on version and security controls.

### 2.2. What Do Key Parameters Mean?

| Parameter | Description | What to Watch |
| --- | --- | --- |
| `maxmemory` | Threshold Redis uses for memory control policies | Not equivalent to a hard RAM limit for the entire process/container |
| `maxmemory-policy` | Policy when Redis reaches the memory threshold | Caches and business data require different policies |
| `timeout` | Wait time before closing idle standard client connections | Unit is seconds; `0` typically means do not close due to this idle timeout |
| `tcp-keepalive` | Interval related to TCP keepalive | Helps detect dead connections; does not replace application timeouts |
| `save` | Conditions for creating RDB snapshots | May contain multiple time/change pairs |
| `appendonly` | Whether AOF is enabled | Toggling affects the persistence mechanism |
| `appendfsync` | Policy requesting AOF sync | `always`, `everysec`, or `no` trade off I/O vs. risk |
| `slowlog-log-slower-than` | Threshold for recording commands in slow log | Unit is **microseconds**; `10000` equals 10 ms |
| `slowlog-max-len` | Maximum number of slow log history entries retained | Keeping more entries consumes additional memory |
| `loglevel` | Redis log verbosity level | Changing log level can increase log volume written |

Some parameters can only be set at startup or are restricted by version, host setup, or provider. **Being able to read a parameter with `CONFIG GET` does not mean `CONFIG SET` is allowed to modify it.**

## 3. Syntax and Using `CONFIG SET`

Basic syntax:

```text
CONFIG SET parameter value
```

If the parameter supports dynamic changes and the value is valid, Redis typically returns `OK`. The command applies to the **Redis instance/process receiving the command**. Returning `OK` does not mean the config file was updated or that all operational risks have been handled.

A low-impact data-safe example suitable for a dedicated Redis lab:

```bash
# 1. Check initial value
redis-cli CONFIG GET slowlog-log-slower-than

# 2. Set slow log threshold to 20,000 microseconds = 20 ms
redis-cli CONFIG SET slowlog-log-slower-than 20000

# 3. Read back to verify
redis-cli CONFIG GET slowlog-log-slower-than

# 4. View current slow log
redis-cli SLOWLOG GET 10
```

This example demonstrates a complete workflow: **read → change → read back → observe results**. Before changing anything, record the initial value. For example, if it was previously `10000`, revert with:

```bash
redis-cli CONFIG SET slowlog-log-slower-than 10000
redis-cli CONFIG GET slowlog-log-slower-than
```

The `10000` in the revert step is just an example; in real environments always use the **value recorded before the change**, never assuming it was the default.

### 3.1. Quotes and Multi-Value Parameters

Some parameters represent multiple components in a single string value—for example, `save` defines pairs of `seconds changes`. When entering from the command line, keep those components within one argument:

```bash
# Syntax illustration only; do not apply to a production instance without evaluation.
redis-cli CONFIG GET save
redis-cli CONFIG SET save "300 10 60 10000"
redis-cli CONFIG GET save
```

This example sets RDB snapshot conditions for at least 10 changes in 300 seconds **or** 10,000 changes in 60 seconds. Modifying `save` changes the snapshot policy, so evaluate potential data loss windows, snapshot duration, and copy-on-write overhead.

### 3.2. Errors You May Encounter

| Scenario | Typical Symptom | How to Handle |
| --- | --- | --- |
| Parameter name does not exist | Redis reports invalid/unrecognized parameter | Check parameter name, version, and config docs |
| Malformed value | Command returns error; value not applied | Check units, range, and allowed values |
| Parameter does not support runtime change | Server rejects `CONFIG SET` | Edit config source and follow restart/rollout workflow |
| Client lacks permission | ACL error or admin command group blocked | Use an admin account with appropriate permissions |
| Managed Redis restricts `CONFIG` | Command may be blocked or behave per provider rules | Use parameter groups, console/API, or platform config tools |
| Change causes resource pressure | Command succeeds, followed by write errors, eviction, I/O, or latency | Monitor metrics and roll back if safety thresholds are exceeded |

Do not blindly retry `CONFIG SET` when the server returns an error. Classify the cause: invalid value, missing permission, version incompatibility, or parameter requiring restart.

## 4. Practicing `maxmemory` and `maxmemory-policy`

These are two parameters frequently adjusted when Redis is used for caching.

### 4.1. Read Configuration Before Editing

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO memory
redis-cli INFO stats
```

`maxmemory` defines the memory threshold Redis uses to trigger eviction policies or reject certain writes; it is **not** a hard cap on total RSS. Client buffers, replication buffers, allocator overhead, and background tasks can push actual RAM above that threshold.

### 4.2. Changing Settings in a Cache-Only Redis Lab

```bash
# Apply on a dedicated test instance holding no non-rebuildable primary data
redis-cli CONFIG SET maxmemory 512mb
redis-cli CONFIG SET maxmemory-policy allkeys-lru

# Verify results
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO memory
redis-cli INFO stats
```

`allkeys-lru` allows Redis to select keys to evict when needed based on approximated recent usage. It fits **caches that can be rebuilt from a primary database**. If Redis also holds sessions or business data that must not be lost, changing the policy on the same instance can cause unintended key loss.

**Never lower `maxmemory` below currently used data in production to experiment.** Redis may start evicting keys or rejecting writes if the policy is `noeviction`. Account for actual data size and leave RAM headroom for RDB snapshots, AOF rewrites, and multiple clients.

### 4.3. Verifying with Data and Metrics

```bash
# Create small test keys; do not force Redis out of memory
redis-cli SET lab:config:product:1 "Ban lam viec" EX 60
redis-cli SET lab:config:product:2 "Ghe cong thai hoc" EX 60
redis-cli GET lab:config:product:1
redis-cli TTL lab:config:product:1

# Monitor state rather than trusting OK alone
redis-cli INFO memory
redis-cli INFO stats
```

Fields `evicted_keys`, `keyspace_hits`, and `keyspace_misses` from `INFO stats` help observe cache behavior; however, hit/miss ratios must be interpreted in the context of the workload and application-side measurements. `CONFIG GET` confirms **what was set**, whereas `INFO` tells you **how Redis is behaving**.

## 5. Reading RDB and AOF Persistence Configuration

Redis serves its keyspace primarily from RAM. RDB and AOF provide data for recovery after a process/host crash, each with its own trade-offs.

```bash
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli INFO persistence
```

| Configuration | Meaning | Risk When Misconfigured |
| --- | --- | --- |
| `save` | Conditions for taking RDB snapshots | Infrequent or disabled snapshots alter the data-loss window |
| `appendonly` | Enable/disable AOF | Changes crash-recovery strategy and I/O impact |
| `appendfsync always` | Sync AOF very frequently | Adds I/O and can increase write latency |
| `appendfsync everysec` | Sync typically about every second | Writes right before a crash can still be lost |
| `appendfsync no` | Let OS decide when to flush | Unsynced data window is harder to predict |

**Do not run `CONFIG SET appendonly no` or clear `save` rules as an arbitrary performance tweak.** Such changes must align with RPO requirements, backup/restore strategy, and data rebuildability.

Syntax example for changing `appendfsync` in a test environment with AOF enabled:

```bash
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG SET appendfsync everysec
redis-cli CONFIG GET appendfsync
redis-cli INFO persistence
```

If AOF is disabled, `appendfsync` does not provide corresponding durability until AOF is enabled and functioning properly. A new runtime value is not proof that backups succeed; inspect `aof_enabled`, write/rewrite status, and perform actual recovery tests.

## 6. Distinguishing `CONFIG SET`, `CONFIG REWRITE`, and Editing `redis.conf`

This is a common source of confusion when configuring Redis.

| Action | Primary Effect | Guaranteed to Survive Restart? |
| --- | --- | --- |
| `CONFIG GET key` | Reads running configuration | Changes nothing |
| `CONFIG SET key value` | Changes a runtime-editable parameter | **Not guaranteed**; depends on startup config next time |
| `CONFIG REWRITE` | Asks Redis to write applicable runtime values back to the config file when possible | Can persist across restarts **if** Redis continues using the rewritten file |
| Editing `redis.conf` on disk | Updates config source for startup | Usually takes effect on next startup/rollout; does not automatically affect runtime |
| Editing config in container/orchestrator/managed service | Updates platform declaration source | Depends on rollout and platform apply mechanism |

Example workflow when using **self-managed Redis** started from a writable config file:

```bash
# 1. Record initial value
redis-cli CONFIG GET slowlog-log-slower-than

# 2. Test change and read back
redis-cli CONFIG SET slowlog-log-slower-than 20000
redis-cli CONFIG GET slowlog-log-slower-than

# 3. Execute only if decided to persist across restarts,
#    the active source file is known, and write permissions exist.
redis-cli CONFIG REWRITE
```

`CONFIG REWRITE` attempts to rewrite runtime settings into the configuration file Redis used at startup. It may update existing directives and add required parameters; do not expect the rewritten file to remain byte-for-byte identical aside from a single line.

Cases to check:

1. If Redis started **without a configuration file**, `CONFIG REWRITE` may fail because there is no target file.
2. If the file or directory **is not writable**, Redis cannot rewrite successfully.
3. If Redis uses `include`, templates, or multiple config sources, understand which file gets rewritten and the startup evaluation order.
4. If Redis runs in **Docker/Kubernetes** with a read-only mounted config or regenerated manifests on deploy, rewriting inside the container may be rejected or lost on the next container recreation.
5. With **managed Redis**, providers typically expose APIs/parameter groups and may block `CONFIG SET`, `CONFIG REWRITE`, or sync configuration in their own way.

Specifically, **`CONFIG REWRITE` is not a keyspace backup command**. It writes configuration; it does not create RDB/AOF data backups and does not replace restore drills.

### Example of Persisting a Change Across Restarts

Suppose the source file contains:

```conf
slowlog-log-slower-than 10000
```

If you only run `CONFIG SET slowlog-log-slower-than 20000`, the running Redis uses a 20 ms threshold; however, restarting from the file still declaring 10 ms can revert it back to 10 ms. To keep the change, update the source file via your organization's deployment workflow or use `CONFIG REWRITE` when self-managing and controlling the file.

If you have already rewritten and want a durable rollback, **restore the old runtime value and re-synchronize the config source**, rather than only issuing a temporary `CONFIG SET`.

## 7. Configuration in Docker, Kubernetes, and Managed Services

In modern environments, runtime modifications via `CONFIG SET` can put the system into **configuration drift**: the running Redis holds one value, while the declarative config in Git/charts/templates holds another.

Simple illustration:

```mermaid
flowchart LR
    Git["Declarative source: config / manifests"] --> Deploy["Deploy / restart Redis"]
    Deploy --> Redis["Running Redis"]
    Admin["CONFIG SET maxmemory ..."] --> Redis
    Redis --> Runtime["CONFIG GET = runtime value"]
    Git -->|"Next rollout"| Deploy
```

After a rollout, declared values may reapply and overwrite temporary changes. Therefore:

- In **labs or incident response**, `CONFIG SET` works well to test a controlled change, verify immediately, and then revert or update the configuration source.
- In **GitOps/IaC-managed systems**, commit verified changes into the right config file/manifest source and roll out through the pipeline.
- In **managed Redis services**, use the provider's supported configuration interface; supported features and modification permissions may differ from self-managed Redis.

Do not rely on a single `CONFIG SET` returning `OK` to assume new pods, new replicas, or the entire cluster will share the same value.

## 8. Redis Cluster and Replication Configs Must Be Checked Per Node

`CONFIG SET` is sent to **the node the client is currently connected to**; do not assume the command simultaneously changes the configuration of every node in a Redis Cluster or across replicas.

In a multi-node topology, parameters such as memory limits, slowlog, persistence policies, or certain timeouts may differ across machines. Redis Cluster also has parameters governing slots, failover, and cluster networking that do not necessarily support runtime changes.

Sensible workflow:

1. Identify **which nodes** are in scope for the change (primaries, replicas, environment/cluster).
2. Read the current value **on each node** via direct connections with appropriate permissions.
3. Apply configuration on relevant nodes according to the rollout plan, watching metrics and replication/failover health.
4. Sync the changes into the declarative config source of **each node or node group**; re-verify after rollout.

Example querying specific nodes by known hostname/port:

```bash
redis-cli -h redis-node-a.example.internal -p 6379 CONFIG GET maxmemory
redis-cli -h redis-node-b.example.internal -p 6379 CONFIG GET maxmemory
```

These hostnames are illustrative only. With Sentinel, Redis Cluster, or managed platforms, follow the actual infrastructure's node-discovery and access controls. Never change `maxmemory` en masse across a cluster without evaluating capacity, data skew, and failover headroom.

## 9. Access Permissions, ACLs, and Configuration Safety

`CONFIG GET` can reveal deployment details; `CONFIG SET` and `CONFIG REWRITE` can affect memory, persistence, logging, and security. These are **server administration commands** and should only be allowed for appropriate operational accounts/roles.

Operational principles:

- Do not grant config-modification rights to the Redis account used by normal business APIs.
- Use Redis ACLs to restrict callable commands according to version and system policy. Control read access to potentially sensitive settings too.
- Avoid leaking credentials or full config dumps into shell history, tickets, and public logs.
- Never alter network, authentication, TLS, or protected-mode settings in production without a connectivity verification plan and rollback strategy.
- If Redis is accessed over a network, enforce proper authorization, network segmentation, and transit encryption; never expose Redis to the public Internet.

Java applications using Lettuce/Jedis or Spring Data Redis can invoke admin commands if their account is authorized. However, **never put `CONFIG SET` on the request-handling path**, never auto-tune settings to handle a cache miss, and never run applications with full admin privileges.

### Distinguishing Configuration from Observation Metrics

```bash
# Configured values
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy

# Actual runtime state
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO persistence

# Command execution time via Redis slow log
redis-cli SLOWLOG GET 10
```

`CONFIG GET` does not replace `INFO`. For example, `maxmemory-policy allkeys-lru` states the policy, but only `INFO stats` and application metrics reveal whether heavy evictions or low cache hit rates are occurring.

## 10. Safe, Reversible Configuration Change Workflow

Suppose a team wants to raise the slow log threshold from **10 ms** to **20 ms** during a performance investigation:

| Step | Action | Result to Confirm |
| --- | --- | --- |
| 1. Define scope | Change only `slowlog-log-slower-than`, leaving cache/persistence untouched | Clear scope |
| 2. Record initial value | `CONFIG GET slowlog-log-slower-than` | E.g., 10000 microseconds |
| 3. Capture baseline | `SLOWLOG GET`, app latency metrics | Baseline for comparison |
| 4. Apply change | `CONFIG SET slowlog-log-slower-than 20000` | Receives `OK` |
| 5. Read back | `CONFIG GET slowlog-log-slower-than` | Returns 20000 |
| 6. Observe | Slowlog, p95/p99, and observed effects | Understand impact; know when to roll back |
| 7. Decide permanence | Update declarative source or `CONFIG REWRITE` if appropriate | Consistent config across restarts |
| 8. Revert if needed | `CONFIG SET` back to recorded value and sync config source | Re-verify runtime and source |

When changing more sensitive settings such as `maxmemory-policy`, `appendonly`, or `appendfsync`, the plan must also cover recovery readiness, alerting, affected data paths, client error checks, and real load levels.

### Verifiable Practice Snippet

```bash
# Run on a Redis lab with admin privileges already granted.
# Record the output of the first command for the rollback value.
redis-cli CONFIG GET slowlog-log-slower-than

# Set slow log threshold to 20 ms.
redis-cli CONFIG SET slowlog-log-slower-than 20000

# Ensure Redis is applying the new value.
redis-cli CONFIG GET slowlog-log-slower-than

# Monitor slow commands during the test window.
redis-cli SLOWLOG GET 5
redis-cli INFO commandstats

# If the initial value was 10000, revert:
redis-cli CONFIG SET slowlog-log-slower-than 10000
redis-cli CONFIG GET slowlog-log-slower-than
```

After the exercise, consider: if you neither ran `CONFIG REWRITE` nor updated the source file, which threshold will be used after a restart? Answer based on the **startup configuration source**, not by assuming `CONFIG SET` returning `OK` made it permanent.

## 11. Common Misconceptions

| Misconception | Truth to Remember |
| --- | --- |
| "`CONFIG GET` reads `redis.conf` verbatim." | It reads the **effective configuration values** known to the running Redis process, not simply printing a file |
| "`CONFIG SET` always writes straight to `redis.conf`." | It affects runtime state; persisting across restarts requires separate handling |
| "`CONFIG REWRITE` backs up Redis data." | It writes configuration, not a data backup |
| "If `CONFIG GET` shows a parameter, `CONFIG SET` can definitely change it." | Not every parameter can be modified while running |
| "`maxmemory` caps the exact process RSS." | Actual RAM also includes overhead, buffers, allocator behavior, and copy-on-write |
| "`allkeys-lru` only evicts keys with a TTL." | `allkeys-*` can evict **any key** matching the policy, even keys without a TTL |
| "Changing `appendfsync` alone guarantees zero data loss." | Durability also depends on whether AOF is enabled, storage hardware, crash type, and backups |
| "Changing config on one Cluster node syncs to every node." | You must verify settings on every relevant node |
| "`CONFIG GET` output tells you what performance problem Redis has." | You must cross-check `INFO`, slowlog, client latency, and OS metrics |

## 12. Self-Check Exercises

**Exercise 1 — Reading state.** A Redis lab returns `1073741824` for `CONFIG GET maxmemory`. Convert this to MiB, explain whether this is the absolute RAM limit of the process, and list at least two sources of RAM overhead.

**Exercise 2 — Reversible change.** Write the command sequence using `CONFIG GET` and `CONFIG SET` to change the slow log threshold to 15 ms, verify it, and revert to the previously recorded value. Explain why you must save the old value before making changes.

**Exercise 3 — Configuration lost after restart.** An admin runs `CONFIG SET maxmemory 2gb` and sees `OK`, yet after Kubernetes recreates the pod, `CONFIG GET maxmemory` returns 1 GiB again. State at least two possible causes and where to fix it so the configuration persists.

**Exercise 4 — Persistence decision.** A team wants to switch `appendfsync always` to `everysec` to reduce write latency. List the questions that must be clarified regarding RPO, I/O, AOF, backups, potential write loss on crash, and the rollback plan.

**Exercise 5 — Cluster.** A Redis cluster has three primaries and three replicas. An operator runs `CONFIG SET slowlog-log-slower-than 10000` on only one primary. Which nodes are guaranteed to have applied the change? How should you inspect and manage configuration centrally?

**Key takeaways:** use `CONFIG GET` to **read runtime configuration state**, use `CONFIG SET` to **modify dynamically editable parameters**, and use `CONFIG REWRITE` or update the deployment configuration source when you want values preserved across restarts. Every change should have a recorded baseline, a clear target, a verification step, monitored metrics, and a rollback path; with Redis, a sound configuration must also match its role (cache vs. durable store), RAM limits, and multi-node topology.
