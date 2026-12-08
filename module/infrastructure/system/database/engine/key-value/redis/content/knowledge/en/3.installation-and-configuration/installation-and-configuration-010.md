# Stopping, Restarting, and Verifying the Actual Redis Configuration

During development, you will regularly need to stop Redis for maintenance, restart after editing configurations, or verify whether an instance is running with the right parameters. Editing `redis.conf` or `compose.yaml` **does not prove Redis is using the new values**. You must distinguish declared configuration from the configuration active in the running process, and re-verify after restarting.

This lesson belongs to the **Installation and Configuration** chapter of the Redis module, supporting hands-on work with Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, caching, transactions, replication, clustering, Java clients, and performance diagnostics. Examples use standalone Redis for a development environment; with replicas, Sentinel, or Cluster, stopping one node also affects role transitions, routing, and availability.

> The stop/restart commands below directly affect the targeted Redis instance. Run them only on **practice instances** you are authorized to manage. Before stopping an environment holding important data, understand its persistence setup, file paths, and connected applications.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **controlled stop**, **restart**, **container recreation**, and **abrupt termination**.
2. Choose the right way to stop/restart Redis when running via `redis-server`, systemd, Docker, or Docker Compose.
3. Use `PING`, `INFO`, `CONFIG GET`, `ROLE`, and Docker checks to verify **actual running configuration**.
4. Explain why changes made via `CONFIG SET` can be lost on restart and when `CONFIG REWRITE` is useful.
5. Verify key existence, TTL, and data recoverability after restart under RDB/AOF policies.
6. Diagnose why Redis fails to start, uses the wrong port, ignores configuration, or loses data.

## 2. Three State Layers to Distinguish

When saying "the Redis configuration was updated," identify **which layer** you changed:

| Layer | Examples | How to Verify |
| --- | --- | --- |
| **Startup declaration** | `redis.conf`, `redis-server --maxmemory ...` args, `compose.yaml` | Read saved deployment config; inspect service/container startup command |
| **Effective runtime configuration** | `maxmemory`, `appendonly`, `appendfsync`, `maxmemory-policy` | `CONFIG GET` on the exact instance; combine with `INFO` |
| **Data and operational state** | Whether keys exist, primary/replica role, whether RDB/AOF succeeds | `GET`/`EXISTS`/`TTL`, `INFO persistence`, `INFO replication`, logs |

```mermaid
flowchart TD
    Source["redis.conf / startup args / Compose"] --> Start["Create or start Redis process"]
    Start --> Runtime["Effective config inside Redis"]
    Runtime -->|"CONFIG GET / INFO / ROLE"| Check["Observe and cross-check"]
    Change["CONFIG SET (supported parameters)"] --> Runtime
    Runtime -->|"Restart"| Gone["Runtime changes may be lost unless saved to startup source"]
    Source -->|"Next startup"| Gone
```

**Startup source** and **runtime** can differ. For example, Compose declares `maxmemory 128mb`, then you run `CONFIG SET maxmemory 192mb`: Redis uses 192 MiB right now. If you recreate the process using the old Compose file, it reverts to 128 MiB.

**Runtime configuration** and **data state** are also two separate concepts. `appendonly yes` being active does not mean every recent write is already durable on disk; check fsync policy and persistence outcomes.

## 3. Checking the Target Instance Before Stopping

A single machine may run multiple Redis instances or containers. Before any administrative action, confirm the exact **host**, **port**, **role**, and **management method**.

For a local Redis listening on port 6379, check:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
```

Notable details:

- `PING` typically returns `PONG` when Redis is ready to serve and the client has appropriate permissions.
- `INFO server` includes `redis_version`, `process_id`, `run_id`, `uptime_in_seconds`, and other fields depending on version. `run_id` changes when the Redis process restarts, helping distinguish a real restart from a client reconnect.
- `INFO replication` reports `role` (`master`/`primary` or `slave`/`replica` depending on field naming and version), connected replicas, and sync status.
- `INFO persistence` reports RDB/AOF status, background save jobs, and latest write outcome.
- If Redis enables ACLs, passwords, or TLS, configure `redis-cli` accordingly; authentication errors do not mean the server has stopped.

If Redis runs in Docker Compose, run:

```bash
docker compose ps
docker compose logs --tail 30 redis
docker compose exec redis redis-cli PING
```

If running via `docker run`, substitute your container name:

```bash
docker ps
docker logs --tail 30 redis-dev
docker exec redis-dev redis-cli PING
```

These two command groups verify both **container** state and readiness **inside Redis**. A container status of "Up" only means the container process is running; it does not guarantee Redis has finished starting up or loading AOF/RDB.

## 4. Stopping Redis in a Controlled Manner

### 4.1. `SHUTDOWN` on the Redis Side

Redis provides the `SHUTDOWN` command to close the service through the server's controlled shutdown routine:

```bash
# Run only on the practice Redis instance you intend to stop.
redis-cli -h 127.0.0.1 -p 6379 SHUTDOWN
```

Redis runs shutdown steps matching the current persistence mode. The connection may close instead of returning an `OK` string because the server is shutting down. Seeing "connection closed" right after `SHUTDOWN` **does not necessarily** mean the command failed; check that the process stopped and inspect logs.

Two options must be clearly understood:

| Command | Primary Meaning | When to Use |
| --- | --- | --- |
| `SHUTDOWN` | Stops using Redis's default persistence behavior | Normal shutdown when RDB/AOF configuration is understood |
| `SHUTDOWN SAVE` | Requests an RDB save during shutdown | Environments needing an explicit snapshot before stopping with suitable storage conditions |
| `SHUTDOWN NOSAVE` | Skips creating an RDB snapshot during shutdown | Only when intentionally accepting the consequences; **never use to "fix" data-loss bugs** |

These options do not replace AOF, backup, or recovery strategies. Notably, `NOSAVE` is not a durability guarantee for writes still in the AOF pipeline. In environments with replicas or Cluster, never run `SHUTDOWN` casually on a primary serving live traffic.

### 4.2. Stopping via a Service Manager

If Redis runs under systemd on Linux, the unit name may be `redis-server` or `redis` depending on the package. Example with `redis-server`:

```bash
sudo systemctl status redis-server
sudo systemctl stop redis-server
sudo systemctl status redis-server
```

systemd manages the process lifecycle, so stopping with `systemctl stop` is usually the clearest method when systemd owns Redis. Redis receives the stop signal per the service unit configuration; check logs to confirm a clean exit.

If Redis was launched manually in a terminal via `redis-server ...`, stopping must target the **exact process**. Prefer `redis-cli SHUTDOWN` against the right host/port or sending a normal termination signal to the right process; avoid forceful kills.

### 4.3. Stopping a Container with Docker

For a Redis container named `redis-dev`:

```bash
docker stop --time 30 redis-dev
docker ps -a
docker logs --tail 30 redis-dev
```

`docker stop` sends a stop signal to the container's main process and waits up to the timeout before forcefully killing it if it has not exited. `--time 30` here allows up to roughly 30 seconds for a controlled shutdown, helpful when persistence work must finish. The actual timeout should fit your dataset, storage speed, and environment.

With Docker Compose:

```bash
docker compose stop redis
docker compose ps -a
docker compose logs --tail 30 redis
```

`docker compose stop` **preserves the container**, networks, and named volumes—unlike `docker compose down`, which removes Compose-managed containers and networks. In a lab storing data in a named volume, plain `down` still keeps named volumes, while `down --volumes` removes Compose-managed volumes too.

> When Redis is managed by Docker or Compose, manage stop/restart through Docker/Compose so it is clear whether a container was stopped intentionally, exited on its own, or triggered a restart policy. You do not need to run `SHUTDOWN` and `docker stop` back-to-back on the same instance.

## 5. Restarting: Choosing the Right Operation

"Restart" can refer to any of these distinct actions:

| Action | Outcome | Reads New Config? | Remaining Data Depends On |
| --- | --- | --- | --- |
| `systemctl restart redis-server` | Stops then starts the service for that unit | Yes, per unit/config used on the fresh start | Persistence and file storage location |
| `docker restart redis-dev` | Restarts the **same container** | Reuses command/config captured when container was created | Persistence and filesystem/volume |
| `docker compose restart redis` | Restarts the **existing container** of the service | **Does not apply** new service definition changes in `compose.yaml` | Persistence and current volume |
| `docker compose up -d --force-recreate redis` | Recreates container from current Compose definition | **Yes**, for changes saved in Compose | Persistence on retained volume |
| `docker compose down` then `up -d` | Removes then recreates container from current Compose | **Yes** | Named volume still existing and Redis having persisted data |

Key takeaway: editing `compose.yaml` and then running `docker compose restart` **is not enough to apply changes to `command`, port mapping, or volumes** on the container. Use `docker compose up -d` (Compose automatically recreates the service when it detects config changes), or `docker compose up -d --force-recreate redis` when you want to guarantee a fresh container.

Examples:

```bash
# When the Redis service exists and its definition did not change:
docker compose restart redis

# After editing compose.yaml, to recreate the container with the new config:
docker compose up -d --force-recreate redis

# Verify the new container is running:
docker compose ps
docker compose exec redis redis-cli PING
```

**Never include `--volumes` or delete named volumes** in a configuration update procedure if you need to retain data. Even with the volume intact, data may not recover completely if AOF/RDB was not enabled or did not write successfully.

### 5.1. Relationship Between Restart and Readiness Time

During a Redis restart:

1. Existing TCP connections drop; Java applications must reconnect according to client policy.
2. Redis initializes configuration, opens persistence files, and may need time to load RDB/AOF.
3. Clients must wait until Redis is ready to serve commands; a "running" container does not guarantee data loading has finished.
4. Once Redis answers `PONG`, verify runtime configuration, node role, and key data.

Applications using Lettuce or Jedis must handle timeouts/reconnects and avoid blindly retrying non-idempotent write commands. For instance, retrying `INCR` when you do not know whether the previous attempt executed can increment a counter twice.

## 6. Docker Compose Lab: Restarting and Cross-Checking Configuration

### 6.1. Creating the Initial Configuration

The example below uses `redis:7.4-alpine` consistently for the lab. When using another version, verify the tag exists and check parameter support for that Redis version.

Create `compose.yaml` in the lab directory:

```yaml
services:
  redis:
    image: redis:7.4-alpine
    ports:
      - "127.0.0.1:6379:6379"
    volumes:
      - redis_dev_data:/data
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --appendfsync
      - everysec
      - --maxmemory
      - 128mb
      - --maxmemory-policy
      - allkeys-lru
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    stop_grace_period: 30s

volumes:
  redis_dev_data:
```

Choices in this lab:

- Redis runs on internal port **6379**, published on host **127.0.0.1:6379**, not exposed on all network interfaces.
- Named volume `redis_dev_data` is mounted at `/data` to store AOF/RDB per config.
- AOF is enabled with `appendonly yes` and `appendfsync everysec`.
- `maxmemory 128mb` and `maxmemory-policy allkeys-lru` establish limits/eviction policy to observe.
- `healthcheck` lets Compose reflect `PING` responsiveness.
- `stop_grace_period` gives Redis a controlled shutdown window when Compose stops the container.

Note that `maxmemory 128mb` **does not mean the Docker container is allocated strictly 128 MiB of RAM**: `maxmemory` is used by Redis to govern memory/eviction policies; the process still incurs allocator overhead, buffers, and other memory costs. Container memory limits are a separate Docker setting.

### 6.2. Launching and Establishing a Baseline

In the directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli INFO server
```

Then inspect runtime Redis settings directly:

```bash
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose exec redis redis-cli CONFIG GET maxmemory-policy
docker compose exec redis redis-cli CONFIG GET appendonly
docker compose exec redis redis-cli CONFIG GET appendfsync
docker compose exec redis redis-cli CONFIG GET dir
```

Expected values:

| Parameter | Reasonable Post-Startup Value | Explanation |
| --- | --- | --- |
| `maxmemory` | `134217728` | `128 × 1024 × 1024` bytes; Redis usually reports bytes |
| `maxmemory-policy` | `allkeys-lru` | Configured eviction policy |
| `appendonly` | `yes` | AOF is enabled |
| `appendfsync` | `everysec` | AOF sync policy |
| `dir` | Redis data directory, expected `/data` in the lab image | Where Redis places data files per configuration |

Actual returned values may differ if the container/image/config was modified or you are connecting to the wrong instance. In that case, **do not jump to concluding Compose config is broken**: first confirm the right container and startup command, and check logs.

### 6.3. Changing Runtime State and Restarting

`CONFIG SET` changes supported parameters **live on the running instance**, without editing `compose.yaml`:

```bash
docker compose exec redis redis-cli CONFIG SET maxmemory 192mb
docker compose exec redis redis-cli CONFIG GET maxmemory
```

Now `maxmemory` is expected to be `201326592` bytes, equal to 192 MiB. If `CONFIG SET` returns `OK`, Redis accepted the runtime change for that parameter.

Stop and start the service again:

```bash
docker compose restart redis
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli CONFIG GET maxmemory
```

`maxmemory` is expected to revert to `134217728` bytes because Redis starts with `--maxmemory 128mb` declared in the original container definition. This clearly illustrates that **`CONFIG SET` does not automatically update the configuration source used on the next start**.

### 6.4. Updating Declared Config and Applying via Recreate

In `compose.yaml`, change:

```yaml
- --maxmemory
- 128mb
```

to:

```yaml
- --maxmemory
- 256mb
```

These two snippets illustrate replacing **two items** in the `command` array, not a standalone Compose file.

After saving the file:

```bash
docker compose config
docker compose up -d --force-recreate redis
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli CONFIG GET maxmemory
```

`maxmemory` is expected to be `268435456` bytes (256 MiB). If you only ran `docker compose restart redis` after editing Compose, the old container still runs with its old creation definition, so the service config update is not applied.

With named volumes, recreating per Compose definition typically reattaches the existing volume. Verify data afterward using `GET`, `EXISTS`, and `INFO persistence`; never assume data survived solely because the volume shares the same name.

## 7. Verifying Actual Configuration via `CONFIG GET` and `INFO`

### 7.1. Two Command Groups with Distinct Roles

- `CONFIG GET` reads **effective configuration parameters** of the instance the client connects to.
- `INFO` returns **operational state and statistics**, grouped into sections such as `server`, `memory`, `persistence`, `clients`, `replication`, `keyspace`, and `stats`.

Examples:

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET databases
redis-cli CONFIG GET port

redis-cli INFO server
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO keyspace
redis-cli INFO replication
```

Running `redis-cli` directly on the host works only when the host has the CLI and Redis publishes to the matching host/port. If using Docker Compose without a host CLI, replace `redis-cli ...` with `docker compose exec redis redis-cli ...`.

**Cross-check example:** if `CONFIG GET appendonly` returns `yes`, inspect `INFO persistence` to check whether AOF is active, whether the last write had errors, and whether a rewrite is running. You cannot treat `CONFIG GET appendonly` alone as proof that all writes are durable.

### 7.2. Verification Matrix for Key Configuration Parameters

| What to Verify | Command | How to Read the Result |
| --- | --- | --- |
| Version and process | `INFO server` | `redis_version`, `run_id`, `uptime_in_seconds` |
| Service responsiveness | `PING` | `PONG` when permissions/network path allow |
| Memory limit | `CONFIG GET maxmemory` | Bytes; `0` usually means no limit imposed via `maxmemory` |
| Eviction policy | `CONFIG GET maxmemory-policy` | `noeviction`, `allkeys-lru`, `allkeys-lfu`, etc. |
| Memory in use | `INFO memory` | `used_memory`, `used_memory_human`, and supporting metrics |
| Is AOF enabled? | `CONFIG GET appendonly` | `yes`/`no` |
| Fsync policy | `CONFIG GET appendfsync` | Typically `everysec`, `always`, or `no` |
| How RDB snapshots are configured | `CONFIG GET save` | Snapshot conditions by seconds/changes; empty when disabled per config |
| BGSAVE/AOF outcome | `INFO persistence` | `rdb_last_bgsave_status`, `aof_last_write_status`, and job state (version-dependent) |
| Role and replicas | `ROLE` or `INFO replication` | Primary/replica, sync state |
| Databases/keys | `INFO keyspace`, `DBSIZE` | Keyspace summary or key count in the instance's currently selected database |
| Redis port | `CONFIG GET port` | **Internal Redis** listening port, distinct from Docker's published host port |
| Client state | `INFO clients` | Connected clients, blocked clients, and related metrics |

When inspecting Redis Cluster, `CONFIG GET` or `INFO` describes **only the queried node**. To verify uniform configuration across a Cluster, inspect every relevant node. Replicas are also independent instances with their own runtime settings.

### 7.3. Never Print Secrets in Shared Logs/Terminals

`CONFIG GET` can read administrative options. Do not query or publish settings containing credentials when checking routine parameters. Accounts managed via ACLs should only receive config permissions when necessary.

If `CONFIG GET` returns `NOPERM`, it may reflect ACL policy. That differs from Redis being down or a parameter not existing; grant appropriate privileges through administrative procedures instead of disabling security controls.

## 8. `CONFIG SET`, `CONFIG REWRITE`, and Limitations of Saving Configuration

### 8.1. Dynamic Changes with `CONFIG SET`

Some Redis parameters can be updated while the server runs:

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG SET maxmemory 192mb
redis-cli CONFIG GET maxmemory
```

Not every setting can be hot-updated. Redis rejects parameters that do not support runtime updates, invalid values, or commands blocked by ACLs. When modifying critical settings like memory limits or persistence, immediately evaluate effects on data and latency.

### 8.2. What Does `CONFIG REWRITE` Do?

If Redis started from a writable configuration file, `CONFIG REWRITE` attempts to write supported runtime values back to **the configuration file Redis used at startup**:

```bash
# Use only after confirming the config file is the intended persistence source and Redis has write permissions.
redis-cli CONFIG REWRITE
```

Understand these limitations:

1. If Redis started **without a `redis.conf` file to rewrite**, the command may fail.
2. If the file is mounted read-only or filesystem permissions forbid writes, rewriting fails.
3. If Redis started with **command-line flags overriding** the config file, those flags can still win on the next startup.
4. Rewriting inside a container with an unpersisted filesystem does not preserve the file across **recreate**.
5. In environments managed via Git, Compose, Helm, or automation, modifying runtime files via `CONFIG REWRITE` creates drift from the managed config source; update the declarative source instead.

In this lab's Compose setup, key settings live directly in `command`. The way to persist changes long-term is **editing `compose.yaml`**, recreating the service, and verifying with `CONFIG GET`. Do not rely on `CONFIG REWRITE` to modify parameters passed via the command line.

### 8.3. Diagnostic Checklist When Configuration "Does Not Take Effect"

When a parameter differs from the expected value, check in order:

1. Is the client connecting to **the right instance**? Are host port, container service, and node name right?
2. What exact `redis-server` command and flags are running? Was a `redis.conf` file passed, or only command-line arguments?
3. Was the config file actually mounted into the container and loaded by Redis?
4. Are command-line flags overriding contents inside the file?
5. Did you **restart the right process** rather than only restarting the client?
6. With Compose, did you **recreate** after editing the service definition?
7. Did `CONFIG SET` introduce a runtime change while the startup source remained un-updated?

Cross-check results using `CONFIG GET`, `INFO server`, the container startup command, and startup logs; answering each question systematically usually pinpoints the issue without blind "restart loops."

## 9. Data Before and After Restart: How to Verify Correctly

Redis usually holds active data in RAM. Stopping and restarting may retain or lose updates depending on **persistence configuration**, clean vs. abrupt shutdown, whether storage files stay intact, and recovery timing.

### 9.1. Writing a Verification Keyset

On the lab instance:

```bash
redis-cli SET demo:restart:note "giu-lai"
redis-cli SET demo:restart:ttl "het-han-sau-300s" EX 300
redis-cli HSET demo:restart:user name "Linh" level "gold"
redis-cli GET demo:restart:note
redis-cli HGET demo:restart:user name
redis-cli TTL demo:restart:ttl
redis-cli INFO persistence
```

If using Compose, run the corresponding commands via:

```bash
docker compose exec redis redis-cli SET demo:restart:note "giu-lai"
docker compose exec redis redis-cli HSET demo:restart:user name "Linh"
docker compose exec redis redis-cli GET demo:restart:note
```

After restarting **through a controlled procedure**, verify:

```bash
redis-cli PING
redis-cli GET demo:restart:note
redis-cli HGET demo:restart:user name
redis-cli EXISTS demo:restart:ttl
redis-cli TTL demo:restart:ttl
redis-cli INFO persistence
```

When AOF/RDB and volumes work properly, keys without TTL like `demo:restart:note` and `demo:restart:user` **can be recovered**. Never use a TTL key as the sole test: Redis tracks expiration timestamps, and `demo:restart:ttl` may expire while the service is down.

If checks do not return expected values, examine persistence status, `dir` path, volumes, loading logs, and instance endpoints. Do not immediately jump to concluding Redis "deleted data."

### 9.2. RDB and AOF Have Different Semantics

| Mechanism | Role on Restart | What to Remember |
| --- | --- | --- |
| **RDB** | Redis can load the latest snapshot from the RDB file | Updates occurring after the snapshot that were not yet saved may be lost on crash |
| **AOF** | Redis can replay the AOF log to reconstruct state | Write loss risk depends on `appendfsync`, disk behavior, and shutdown mode |
| **No persistence** | RAM data is not saved to reload after process exit | Do not expect keys to recover across restarts |
| **Docker volume** | Preserves RDB/AOF files when containers are removed/recreated | A volume does not turn RAM-only data into durable data by itself |
| **Replication** | Syncs data between primary and replicas | Does not replace backups; replicas can lag and accidental deletes/errors also replicate |

When both AOF and RDB are configured, Redis normally prioritizes AOF for recovery if valid AOF is enabled for that startup mode. Exact file formats and rewrite behavior vary by version. Proving durability against sudden crashes requires dedicated fault testing, not just running `docker compose restart` under normal conditions.

### 9.3. Memory and State "Not Preserved" Across Restarts

Beyond keys remaining in RAM, Redis holds state tied to connections and process lifecycles:

- Client connections and incomplete transactions do not resume intact across restarts.
- Pub/Sub subscribers must reconnect and re-subscribe; missed Pub/Sub messages are not replayed automatically.
- Lua script caches and state not covered by persistence guarantees may need reloading/re-establishing depending on version.
- Keys written to Redis **without persistence** are not guaranteed to survive process termination.
- With replicas or Cluster, node roles and topology may change after crashes or failover.

Java applications must be designed to handle reconnection, re-subscribing, or re-initializing state appropriate to the Redis features used.

## 10. Distinguishing Stop, Restart, Recreate, and Kill

```mermaid
flowchart TD
    Running["Redis running"] -->|"docker stop / systemctl stop / SHUTDOWN"| Stop["Controlled stop"]
    Running -->|"Power loss / SIGKILL / crash"| Crash["Abnormal stop"]
    Stop -->|"start / restart"| Boot["Start new Redis process"]
    Crash -->|"restart"| Boot
    Boot --> Load["Load RDB/AOF if configured"]
    Load --> Ready["PING, CONFIG GET, INFO, and verify keys"]
```

| Scenario | Typical Behavior | Risk to Evaluate |
| --- | --- | --- |
| `docker compose stop redis` | Stops container/service while keeping container and volume | Temporary disconnection; wait for shutdown completion |
| `docker compose restart redis` | Stops/starts the old container | New Compose settings are not applied |
| `docker compose up -d --force-recreate redis` | Recreates container from saved Compose config | Container's ephemeral filesystem replaced; requires volume for data |
| `docker compose down` | Removes container/network, retains named volumes by default | All service connections drop; data depends on persistence/volume |
| `docker compose down --volumes` | Also removes managed named volumes | **Data in the volume is lost** if no copy exists elsewhere |
| `docker kill redis-dev` | Force-kills container process immediately | No clean shutdown window; recent un-synced writes may be lost |
| Host/VM crash | Redis performs no controlled shutdown | Recovery depends on RDB/AOF and storage |

`docker kill`, `kill -9`, and forceful process termination should not be the default for maintenance. Note that `docker stop` can also escalate to a forceful kill if its timeout expires; set an appropriate grace period and read shutdown logs when needed.

## 11. Verifying Across Layers After Restart

### 11.1. Process and Connectivity Layer

```bash
docker compose ps
docker compose logs --tail 50 redis
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli INFO server
```

Expect the service to start, Redis to return `PONG`, and `INFO server` to show instance info. You can compare `run_id` before/after to confirm Redis actually started a new process. With systemd services, use `systemctl status` and the unit's logs.

### 11.2. Configuration Layer

```bash
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose exec redis redis-cli CONFIG GET maxmemory-policy
docker compose exec redis redis-cli CONFIG GET appendonly
docker compose exec redis redis-cli CONFIG GET appendfsync
docker compose exec redis redis-cli CONFIG GET dir
```

Compare **observed** values against targets in the updated Compose/config. This is stronger evidence than merely opening and reading a file.

### 11.3. Data and Persistence Layer

```bash
docker compose exec redis redis-cli INFO persistence
docker compose exec redis redis-cli INFO keyspace
docker compose exec redis redis-cli GET demo:restart:note
docker compose exec redis redis-cli HGET demo:restart:user name
docker compose exec redis redis-cli TTL demo:restart:ttl
```

`INFO keyspace` summarizes keys per non-empty logical database. `TTL` returns `-2` if the key no longer exists and `-1` if it exists without a TTL. When checking a replica, confirm synchronization has caught up before drawing conclusions about the primary's data.

### 11.4. Application Layer

The Java application must connect from **where it actually runs**:

- Java on the host uses the host/port published by Docker, e.g., `127.0.0.1:6379`.
- Java on the same Compose network uses the service name and internal port, e.g., `redis:6379`.
- When Redis enables ACLs/TLS, the client must use matching settings.

Beyond `PING`, perform a small read/write operation resembling real business traffic. An instance returning `PONG` can still behave wrongly for an app using the wrong database, key prefix, or authentication.

## 12. Common Errors During Stop, Restart, and Verification

| Symptom | Likely Causes to Check | Resolution |
| --- | --- | --- |
| `PING` fails right after restart | Redis still starting/loading AOF, container not running, or wrong host/port | Inspect `docker compose ps`, logs, healthcheck; test right endpoint once ready |
| `CONFIG GET` unchanged after editing Compose | Used `docker compose restart` on old container | Run `docker compose up -d --force-recreate redis` and read back |
| `CONFIG SET` worked but lost after restart | Change was runtime-only; startup source unchanged | Update `redis.conf`/Compose/command per deployment flow, then restart/recreate |
| `CONFIG REWRITE` returns error | No config file to rewrite, read-only file, insufficient permissions | Verify config source; update managed file instead of forcing rewrite |
| `CONFIG GET maxmemory` differs from expected | Querying wrong instance or overridden by CLI flags | Check port, container, `INFO server`, and command flags |
| `NOAUTH` or `NOPERM` | Client unauthenticated or missing ACL permissions | Check credentials/permissions per admin policy; never disable security casually |
| Data gone after recreate | Persistence disabled, wrong mount path, or volume deleted | Check `INFO persistence`, `dir`, volume definitions, and load logs |
| TTL key vanished after restart | TTL expired while Redis was stopped | Check `TTL` before/after; test persistence with a **non-TTL** key |
| Redis fails to shut down cleanly | Persistence job or I/O took longer than grace period | Increase grace period reasonably; inspect logs, disk I/O, free space, and persistence status |
| Container running but Redis unresponsive | Config error, still loading data, or Redis process error | Check startup logs, process status, and healthcheck |
| Reading replica differs from recent write | Asynchronous replication or unsettled failover | Check `INFO replication`, pick right read source, and design consistency expectations |
| Java client keeps timing out after restart | Old connections dropped, endpoint changed, or unsuitable retry logic | Check hostname/port, health, timeouts, reconnects, and connection counts |

Never resolve errors by wiping data or disabling security controls. Prioritize checking evidence from the process, logs, runtime config, and persistence files.

## 13. Operational Checklist for a Configuration Change

Suppose you want to raise `maxmemory` from 128 MiB to 256 MiB on a dev Redis instance in Docker Compose.

**Before changing:**

1. Identify the service/container, Redis version, role, and connected users.
2. Record `CONFIG GET maxmemory`, `CONFIG GET appendonly`, `INFO persistence`, and a non-TTL sample key.
3. Verify the named volume is mounted at the right Redis data path.
4. Review stop procedures and persistence flush time; ensure apps can reconnect.

**Applying the change:**

1. Update `--maxmemory 256mb` in `compose.yaml`.
2. Run `docker compose config` to catch syntax/declaration errors.
3. Run `docker compose up -d --force-recreate redis` to apply the new definition.
4. Check `docker compose ps` and startup logs.

**Acceptance checks:**

1. `PING` returns `PONG`; `INFO server` confirms normal instance startup.
2. `CONFIG GET maxmemory` returns `268435456` bytes.
3. `CONFIG GET appendonly` and `INFO persistence` reflect the desired persistence policy.
4. Non-TTL test keys recovered per the persistence mechanism.
5. The Java application connects and completes a sample business operation; re-measure latency if memory/persistence changed.

This checklist also applies to changing `appendfsync` or eviction policies, though **each parameter has different impacts**. For example, changing eviction policy can trigger key eviction under memory pressure; changing persistence can increase disk writes and affect latency.

## 14. Applied Questions

**Question 1.** You edit `compose.yaml` from `--maxmemory 128mb` to `--maxmemory 256mb`, run `docker compose restart redis`, and see `CONFIG GET maxmemory` is still `134217728`. Why?

**Answer:** `restart` reuses the existing container and its original creation flags. You must recreate the container from the updated Compose definition—e.g., `docker compose up -d --force-recreate redis`—then verify runtime values.

**Question 2.** Running Redis reports `CONFIG GET appendonly` as `yes`. Can you conclude every write that returned `OK` is already on disk?

**Answer:** No. You must inspect `appendfsync`, AOF health, and sync state. `everysec` is a standard policy, not an immediate durability guarantee for every command.

**Question 3.** After restart, key `demo:restart:ttl` disappeared while `demo:restart:note` remained. Is this a persistence bug?

**Answer:** Not necessarily. The first key had a TTL and may have expired while Redis was down; the second key had no TTL. Cross-check lifetimes, logs, and persistence status.

**Question 4.** A client sends `SHUTDOWN` and gets "connection closed." What is the next step?

**Answer:** Verify whether Redis actually stopped via process/container state, `PING`, and logs. The server closing connections during shutdown can be expected behavior.

**Question 5.** `CONFIG SET maxmemory 192mb` returns `OK`, yet `CONFIG REWRITE` returns an error. What should you do?

**Answer:** Check whether Redis was started with a writable `redis.conf` file. With Compose managing arguments via `command`, update `compose.yaml` and recreate; never assume runtime changes survive restart.

**Question 6.** After `docker compose up -d --force-recreate redis`, the service reports Up, yet the Java app cannot reach it. What should you check?

**Answer:** Check whether Redis is still loading data or ready using `redis-cli PING`, logs, and healthcheck; then verify address/port, authentication, and Java reconnection behavior.

**Question 7.** In a Redis Cluster with three primaries and three replicas, you run `CONFIG GET maxmemory` on one node. Can you conclude every node shares that setting?

**Answer:** No. `CONFIG GET` reflects only the queried instance. You must verify each relevant node, especially when configuration is deployed per node.

## 15. Key Takeaways

- **Controlled stop** gives Redis a chance to finish required work; forceful termination can skip those steps. Restarts always interrupt existing connections.
- **`docker compose restart` restarts the existing container; `docker compose up -d --force-recreate` creates a container with the updated config**. The two operations are not equivalent after editing Compose.
- **`CONFIG GET` and `INFO` are the evidence of actual config/state** on the connected instance. Reading `redis.conf` or `compose.yaml` alone is not enough.
- **`CONFIG SET` alters runtime state**, while preserving changes across restarts depends on the config source. `CONFIG REWRITE` is only meaningful under appropriate conditions and does not replace updating declarative configs managed by Compose/automation.
- **Redis persistence and Docker volumes solve two separate parts**: writing state to files and keeping files across container lifecycles. TTL continues advancing in real wall-clock time even while the server is stopped.
- **Verify restarts across all three layers:** process/connection readiness, correct runtime configuration, and expected data/business recovery.

Once you can execute this workflow on a dev Redis instance, you have a reliable foundation for tuning cache settings, TTL, AOF/RDB, transactions, and testing Java client behavior. With replication or Cluster, add role, sync, and routing checks per node before declaring the system healthy.
