# The `redis.conf` File, Startup Arguments, and Configuration Precedence

After installing Redis, the next step is determining **which configuration the server will run with**. The same Redis binary can run on port 6379 or another port, cap memory at 128 MiB or 1 GiB, enable/disable AOF, allow connections only from localhost, or accept connections from authorized networks. These choices are passed via the **`redis.conf` file**, **command-line startup arguments**, and, for supported parameters, the **`CONFIG SET` command while Redis is running**.

In the **Installation and Configuration** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, understanding how configurations take effect is a prerequisite for practicing Strings, Hashes, Sets, Sorted Sets, Streams, TTL, caching, Java clients, transactions, persistence, replication, clustering, and performance monitoring. A small discrepancy between the on-disk config and the running config can cause keys in a cache to be evicted prematurely, Redis to refuse connections, or data to fail to recover as expected.

The goal of this lesson is to answer four questions: **Where does Redis read configuration from, how are duplicate settings handled, do runtime changes survive a restart, and how do you verify the actual effective values?**

## 1. Three Ways to Configure Redis

| Mechanism | How It Is Used | When It Takes Effect | What to Remember |
| --- | --- | --- | --- |
| **Configuration file** | `redis-server /path/to/redis.conf` | When Redis starts and reads the file | Editing the file on disk does not automatically update a running server |
| **Startup arguments** | `redis-server /path/to/redis.conf --port 6380` | When the process starts | Arguments after the file are processed as additional settings and can override matching values in the file |
| **Runtime configuration** | `redis-cli CONFIG SET maxmemory 256mb` | Immediately once Redis accepts the command | Applies only to parameters supporting dynamic updates; may be lost on restart if not saved back to the config source |

If no configuration file is passed, Redis uses the built-in defaults of the running version, which can be overridden by command-line arguments. Some distributions run Redis under systemd, containers, or a managed service; in those cases, the actual startup command lives in the service definition, entrypoint, or manifest. **Do not guess which configuration file was loaded merely because an `/etc/redis` directory exists on the machine.**

```mermaid
flowchart TD
    D[Redis built-in defaults] --> F[redis.conf read in order]
    F --> I[Includes processed at their position]
    I --> A[Additional command-line arguments]
    A --> E[Values at initial server startup]
    E --> R[CONFIG SET for supported parameters]
    R --> V[Effective values while Redis is running]
```

The diagram shows the conceptual flow. `include` directives are processed **right at the position where they appear** in the file, so the actual reading order can alternate between the main file and included files. The detailed precedence table in section 4 explains override cases.

## 2. Syntax and Organization of `redis.conf`

`redis.conf` is a plain-text file containing configuration directives, typically one directive per line in the form:

```text
parameter-name value
```

Lines starting with `#` are comments. Some values containing spaces must be wrapped in quotes according to the directive's syntax. Redis does not parse `redis.conf` as JSON or YAML; do not put a colon after the parameter name—for example, `port: 6379` is invalid syntax.

Example of a **local practice** configuration (running directly on the machine, Redis listening only on loopback):

```conf
# redis.conf — personal machine learning example
bind 127.0.0.1
protected-mode yes
port 6379
daemonize no
loglevel notice

# Use Redis as a rebuildable cache
maxmemory 128mb
maxmemory-policy allkeys-lru

# Disable AOF to focus on cache behavior in this example
appendonly no
```

Key parameters:

| Parameter | Meaning | Operational Notes |
| --- | --- | --- |
| `bind` | IP address(es) Redis listens on | `127.0.0.1` allows connections only via loopback of the **network namespace where Redis runs**; inside a container, that is the container's loopback |
| `port` | Listening TCP port | Commonly 6379; must match Java application ports and health checks |
| `protected-mode` | Protection mode against access from insecurely configured networks | Keep enabled in practice; **do not treat it as a replacement for ACLs, firewalls, or TLS** |
| `daemonize` | Runs Redis as a background daemon when enabled | In containers, typically left as `no` so the main process stays in the foreground |
| `loglevel` | Log verbosity level | Consider `notice`, `verbose`, `warning`, `debug` based on need and overhead |
| `maxmemory` | Memory limit used by Redis's memory management mechanism | E.g., `128mb`; `0` means no Redis cap via this setting, not infinite machine RAM |
| `maxmemory-policy` | Behavior when exceeding `maxmemory` | Caches may use `allkeys-lru`/`allkeys-lfu`; `noeviction` fits when keys must not be auto-evicted |
| `appendonly` | Enables/disables AOF logging | Choose based on acceptable data loss and disk write cost |
| `appendfsync` | AOF disk sync policy | Common values: `always`, `everysec`, `no`; each trades off performance vs. data loss |
| `dir` | Working directory storing persistence data files | Needs write permissions and storage that persists across container recreations if keeping data |

**Do not copy this cache configuration for a Redis instance holding primary business data.** `allkeys-lru` can evict keys that have not expired when memory is tight, and `appendonly no` provides no AOF. For durable data stores, select eviction, persistence, backup, and replication policies based on specific recovery requirements.

### Other Common Parameter Groups

- **Connections:** `timeout`, `tcp-keepalive`, and client limits affect long-lived application connections.
- **Persistence:** `save` defines conditions for creating RDB snapshots; `appendonly` and `appendfsync` control AOF. Redis 7 and later use a multi-part AOF mechanism, so the on-disk file layout can differ from the traditional single-file AOF model.
- **Replication and Cluster:** `replicaof`, `masterauth`, `cluster-enabled`, and related settings must be configured according to topology. Do not enable Redis Cluster with a single flag without planning slots, nodes, and Cluster-aware clients.
- **Security:** users and access permissions can be managed with ACLs; TLS requires separate configuration depending on the installed Redis build. Authentication settings should avoid exposing secrets in repositories or logs.

## 3. Starting Redis with a File and Command-Line Arguments

### Running Redis Directly

Assuming `redis.conf` is in the working directory and Redis is installed on the machine:

```bash
# Use the configuration file as-is
redis-server ./redis.conf

# Read the file, then override port and maxmemory for this startup
redis-server ./redis.conf --port 6380 --maxmemory 256mb
```

These two commands are **two alternative ways to start**; do not run them simultaneously when they share an unshareable resource. The second command overrides `port 6379` and `maxmemory 128mb` from the file shown earlier. If another Redis instance on the same machine already uses port 6380, the new process will fail to bind that port.

When running in the foreground with `daemonize no`, logs appear in the terminal; you can press Ctrl+C to stop the test process gracefully. If starting Redis via systemd or a container manager, manage its lifecycle with the corresponding tool.

Redis also allows starting solely with arguments without specifying a file:

```bash
redis-server --port 6380 --maxmemory 128mb --maxmemory-policy allkeys-lru
```

In this case, unspecified parameters take their default values or values provided by another startup mechanism. In real operations, configurations should be stored somewhere reviewable and version-controlled, such as a file or manifest; command-line arguments are useful for short tests and deployment environments driven by environment variables or manifests.

### Redis in a Container

A minimal Docker command to observe startup arguments without exposing the Redis port to the host:

```bash
docker run --name redis-config-lab --rm -d redis:7.4 redis-server --port 6379 --maxmemory 128mb --maxmemory-policy noeviction
docker exec redis-config-lab redis-cli PING
docker exec redis-config-lab redis-cli CONFIG GET maxmemory
docker exec redis-config-lab redis-cli CONFIG GET maxmemory-policy
docker stop redis-config-lab
```

`PING` returns `PONG` once the server is ready. `maxmemory` is returned by Redis in bytes (128 MiB = 134217728 bytes), and `maxmemory-policy` returns `noeviction`. The container may take a few seconds to become ready after startup; if `docker exec` reports the container is not running, inspect `docker ps` and `docker logs redis-config-lab`.

This example uses `docker exec`, so it does not expose a port to the host or external Java services. If a Java application must connect over the network, configure networking, authentication, and allowed IP ranges before exposing ports; `bind 127.0.0.1` **inside** a container is not equivalent to restricting port binding to `127.0.0.1` **on the host**.

## 4. Configuration Precedence: Defaults, Includes, Command Line, and Runtime

For **single-value parameters** such as `port`, `maxmemory`, or `loglevel`, a value processed later generally replaces an earlier one. You must distinguish startup reading order from changes made while the server is running.

### 4.1. Main File and `include` Directives

Suppose `redis.conf` contains:

```conf
port 6379
maxmemory 128mb
include /etc/redis/local.conf
maxmemory 192mb
```

And `/etc/redis/local.conf` contains:

```conf
maxmemory 256mb
loglevel verbose
```

When Redis reaches `include`, the lines in `local.conf` are processed right at that point. After returning to the main file, `maxmemory 192mb` is processed last, so **the final value of `maxmemory` is 192 MiB**. In this example, `loglevel` is `verbose` and `port` is 6379.

If you move `include /etc/redis/local.conf` to the **end** of the main file, `maxmemory 256mb` in the included file takes effect. This is a useful pattern for creating a base configuration and per-environment overrides, though it can be confusing if multiple files declare the same parameter.

**Note:** not every directive is a simple scalar value; some directives take multiple items or have special rules, such as `save` snapshot rules. Therefore, do not mechanically generalize "last line wins" to every directive type. When using `include`, avoid unnecessary duplicate declarations and verify values with `CONFIG GET` after startup.

### 4.2. CLI Arguments Are Processed After the File

Continuing the example, the command:

```bash
redis-server ./redis.conf --maxmemory 512mb --port 6380
```

will use `maxmemory` 512 MiB and `port` 6380 at startup (provided the `include` path exists and other settings are valid), even if the main/included files set other values. The config file path is a positional argument; trailing `--parameter-name value` pairs act as additional configuration.

### 4.3. `CONFIG SET` Adjusts Running Values

Suppose Redis is running on port 6380 with initial configuration `maxmemory 512mb`:

```bash
redis-cli -p 6380 CONFIG GET maxmemory
redis-cli -p 6380 CONFIG SET maxmemory 256mb
redis-cli -p 6380 CONFIG GET maxmemory
```

`CONFIG SET` responds with `OK` if the change is valid and the caller is authorized. The subsequent `CONFIG GET` reflects the new value, typically showing **268435456 bytes** corresponding to 256 MiB. Redis does not automatically edit `redis.conf` after a `CONFIG SET` command alone.

Not all parameters can be changed at runtime: some require a restart or have special conditions. Also remember `redis-cli -p 6380` in this example only works when Redis is listening on 6380, not because every Redis uses that port.

### Summary Table of Override Scenarios

| Scenario | Effective Value | What Happens After Restart? |
| --- | --- | --- |
| No custom configuration | Redis/version defaults | Still uses defaults of the current install/startup |
| `redis.conf` sets `maxmemory 128mb` | 128 MiB | Reused if started again from that file |
| `include` sets another value after the main line | Value of the last processed line for single-value parameters | Reused according to file order on startup |
| CLI `--maxmemory 512mb` alongside file | 512 MiB | Remains 512 MiB if the service keeps using the same CLI flags |
| Later `CONFIG SET maxmemory 256mb` | 256 MiB in the current process | May revert to 512 MiB on restart if not saved to the config source |
| Successful `CONFIG REWRITE` | Writes many runtime settings back into the original file | CLI flags or later `include` directives may still override on next startup |

Remember: **startup precedence** and **runtime state** are two different things. The effective configuration must be verified on the actual Redis process serving requests.

## 5. `CONFIG GET`, `CONFIG SET`, and `CONFIG REWRITE`

Redis provides a group of commands to inspect and adjust certain parameters:

```redis
CONFIG GET port
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET appendonly
CONFIG GET save
CONFIG GET loglevel
```

These commands reflect the **running** configuration of the server the client connects to. They may be restricted by ACLs or operational policy, so if you hit permission errors, verify the Redis user's permissions; do not grant admin privileges just for a business application to perform normal reads and writes.

A test adjustment can be performed as follows:

```redis
CONFIG SET loglevel verbose
CONFIG GET loglevel
CONFIG SET loglevel notice
CONFIG GET loglevel
```

You must select a parameter that supports dynamic updates. Changing `maxmemory-policy` or `maxmemory` on a server holding live data can immediately impact writes/eviction, so verify in a test environment first.

### What Does `CONFIG REWRITE` Do?

`CONFIG REWRITE` asks Redis to rewrite its runtime configuration back into the **original configuration file**, usually so changes made via `CONFIG SET` survive the next startup:

```redis
CONFIG REWRITE
```

Limitations to know:

1. The server must have been started with an appropriate configuration file to rewrite; if there is no original file, rewriting may fail.
2. The Redis process must have write permissions on the file/directory. With a Kubernetes ConfigMap or a `:ro` bind mount in a container, `CONFIG REWRITE` typically fails because the file is read-only.
3. `include` directives are not re-managed by Redis like regular parameters. If an included file is read afterward and contains duplicate declarations, it can still override the rewritten value on the next restart.
4. If service startup always passes overriding CLI flags, the rewritten file's values may **not be the final values after restart**. For instance, `--maxmemory 512mb` will still override the value written into `redis.conf`.
5. `CONFIG REWRITE` is not a backup of Redis data. It only handles **configuration**; it does not protect the dataset from loss.

In systems configured via Git, Docker Compose, Kubernetes, or automation, the sound management approach is to edit the **managed configuration source**, review changes, and perform a controlled restart/rollout. `CONFIG SET` is suitable for temporary tuning or planned hot changes; do not let runtime state drift far from the manifest managed by operations.

## 6. A Lab with `redis.conf` and Docker Compose

To practice without affecting any Redis already running on your machine, create a separate test directory containing two files `redis.conf` and `compose.yaml` as shown below. These are contents **for the learner to create in a lab directory**, not pre-existing files in the module repository.

`redis.conf`:

```conf
# Practice solely using docker compose exec inside the container
bind 127.0.0.1
protected-mode yes
port 6379
daemonize no
loglevel notice

dir /data
appendonly yes
appendfsync everysec

maxmemory 128mb
maxmemory-policy noeviction
```

`compose.yaml`:

```yaml
services:
  redis:
    image: redis:7.4
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    volumes:
      - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
      - redis-config-data:/data

volumes:
  redis-config-data:
```

Because `ports` is omitted, Redis is not published directly to the host. Since `bind 127.0.0.1` applies to loopback **inside the container**, this example accesses Redis via `docker compose exec` and is not meant for Java running on the host. In real environments with apps in other containers, configure networking, ACLs, authentication, and TLS according to topology; do not simply open `bind 0.0.0.0` to fix a connection error.

In the directory containing both files, run:

```bash
docker compose up -d
docker compose exec redis redis-cli PING
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose exec redis redis-cli CONFIG GET appendonly
docker compose exec redis redis-cli SET lab:setup:message hello
docker compose exec redis redis-cli GET lab:setup:message
```

Expected output:

- `PING` returns `PONG` once Redis is ready.
- `CONFIG GET maxmemory` returns `134217728` bytes and `CONFIG GET appendonly` returns `yes`.
- `GET lab:setup:message` returns `hello`.

To test that CLI arguments override the file, change `command` in `compose.yaml` to:

```yaml
command: ["redis-server", "/usr/local/etc/redis/redis.conf", "--maxmemory", "256mb"]
```

Then recreate the container to apply the new startup command:

```bash
docker compose up -d --force-recreate
docker compose exec redis redis-cli CONFIG GET maxmemory
```

The `maxmemory` result is expected to be `268435456` bytes. The file on the host still says `maxmemory 128mb`, yet `--maxmemory 256mb` was processed afterward. If you continue by running:

```bash
docker compose exec redis redis-cli CONFIG SET maxmemory 64mb
docker compose exec redis redis-cli CONFIG GET maxmemory
docker compose up -d --force-recreate
docker compose exec redis redis-cli CONFIG GET maxmemory
```

then the read before recreating the container is expected to be `67108864` bytes (64 MiB), while the read afterward is `268435456` bytes (256 MiB): the runtime change was not saved to the configuration source. `CONFIG REWRITE` is unsuitable for a `:ro`-mounted file and is not the way to update `compose.yaml`.

When stopping the lab, use `docker compose down`. The named volume `redis-config-data` remains so you can test AOF recovery. Only when you are certain you no longer need the lab data can you remove the volume with `docker compose down -v`; this operation deletes data stored in the Compose project's volumes.

## 7. Security, Persistence, and Memory Settings by Use Case

A Redis instance used solely for caching can select an explicit memory cap, eviction policy, and minimal persistence. A Redis instance holding session state or messages may need different policies. Configuration must match the consequences of key loss.

| Purpose | Parameters to Watch | Common Mistakes |
| --- | --- | --- |
| Rebuildable cache | `maxmemory`, `maxmemory-policy`, per-key TTL | Believing TTL guarantees Redis will never use too much RAM |
| Important data needing recovery | `appendonly`, `appendfsync`, `save`, `dir`, volume/backup | Enabling AOF and assuming zero data loss in every crash |
| Java connections from other services | `bind`, `port`, ACL, TLS, firewall, timeout | Opening the entire network to fix `Connection refused` |
| Replica/HA | `replicaof`, inter-node auth, Sentinel/Cluster | Assuming asynchronous replication guarantees retaining every write |
| Monitoring and troubleshooting | `loglevel`, `INFO`, `SLOWLOG`, latency monitoring | Leaving `debug` logging on long-term without accounting for overhead |

Specifically, `maxmemory-policy allkeys-lru` allows Redis to evict existing keys to free memory when reaching the limit, even if they still have TTL remaining. Conversely, `noeviction` causes write commands needing additional memory to return errors when the limit is hit. Do not mix easily evictable cache data and durable data in a single Redis instance with an incompatible memory policy.

Similarly, `appendonly yes` with `appendfsync everysec` provides better recovery than no persistence for many workloads, yet writes right before a crash may still not have been fully synced to disk. Backups, restore testing, and understanding storage system limits remain essential.

For Redis exposed to a production network, define access boundaries with network policies/firewalls, use least-privilege ACLs, and enable TLS when transit encryption is needed. Never put sample passwords or weak `requirepass` values in a repository. `CONFIG SET` and `CONFIG REWRITE` are administrative operations, not privileges normally granted to a Java application user.

## 8. Checking Which Configuration Is Actually Active

When a configuration "has no effect," investigate systematically rather than editing multiple places by trial and error:

1. **Confirm the right Redis instance.** Check host, port, container/pod, and primary vs. replica role; do not confuse another server on the same machine.
2. **Check the actual startup command.** For Docker check `docker compose config`, `docker inspect`, or the manifest; for OS services check the service unit configuration. The file path and CLI flags here determine what the server reads.
3. **Read runtime values.** Run `CONFIG GET parameter-name` on the exact instance to see what is currently active; for ports you can check `CONFIG GET port`.
4. **Trace override sources.** Check duplicate lines in `redis.conf`, `include` placement, flags after the file, and changes made via `CONFIG SET`.
5. **Check permissions and restarts.** Simply editing the file does not update a running server; a read-only file will block `CONFIG REWRITE`.
6. **Verify behavior.** For `maxmemory`, measure memory, eviction, and write errors; for persistence, perform a clean restart test and separately evaluate backup and real crash recovery plans.

Useful inspection commands once connected to Redis:

```redis
PING
CONFIG GET port
CONFIG GET bind
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET appendonly
INFO server
INFO memory
INFO persistence
INFO clients
```

`INFO server` can provide startup/process details, including the config file path when available. `INFO memory` and `INFO persistence` help inspect operational impact, but they **do not replace** checking the startup command and `CONFIG GET` values.

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Startup fails, cannot open file | Wrong `redis.conf` path or missing read permissions | Check path in service/Compose, mounts, and logs |
| Edited `redis.conf` but `CONFIG GET` unchanged | Redis not restarted or runtime still differs from file | Check process and configuration source precedence |
| After restart, value differs from expected | CLI flags or `include` overrode it; `CONFIG SET` not persisted | Compare flags, files, and effective values |
| `CONFIG SET` returns an error | Parameter cannot be changed dynamically, invalid value, or insufficient user permissions | Read the error message, check parameter docs and ACLs |
| `CONFIG REWRITE` returns an error | Not started from a file, no write permission, or read-only mount | Check configuration source and file permissions |
| Java app cannot connect | Redis not listening on required IP/port or blocked by firewall/ACL/TLS | Check `bind`, `port`, network diagram, logs, and client settings |
| Redis returns write errors when full | `maxmemory` with `noeviction` or oversized data | Check `INFO memory`, `maxmemory-policy`, key growth |
| Data lost after restart | Persistence disabled/not writing reliably or ephemeral volume | Check `INFO persistence`, `appendonly`, `save`, and storage location |

When there are multiple Redis nodes, cross-check configurations **node by node**. A `CONFIG SET` change on one node does not automatically apply uniformly across the entire deployment. When deploying Redis Cluster or Sentinel, manage distributed configuration and rollout order consistently.

## 9. Practice Exercises

**Exercise 1 — Predict configuration precedence.** Given `redis.conf`:

```conf
port 6379
maxmemory 64mb
include /etc/redis/extra.conf
maxmemory 128mb
```

The file `extra.conf` contains `maxmemory 256mb`. Redis is started with:

```bash
redis-server ./redis.conf --maxmemory 512mb --port 6380
```

After startup, the administrator executes `CONFIG SET maxmemory 96mb`. Answer: what are the values of `port` and `maxmemory` immediately after startup, immediately after `CONFIG SET`, and after restarting with the same CLI command without running `CONFIG REWRITE`? Explain according to **processing order**, not by rote memorization.

**Exercise 2 — Configure a Redis cache.** You are building a Java API with PostgreSQL as the primary data store, and Redis only caches product JSON for 5 minutes. Choose `maxmemory`, `maxmemory-policy`, and TTL; describe how to handle cache misses, eviction, Redis outages, and many concurrent requests populating the same key.

**Exercise 3 — Configure Redis holding data needing recovery.** Data written to Redis cannot be fully reconstructed from the database. Compare enabling RDB, AOF, replication, and backups; propose a restore-testing mechanism. Explain why enabling AOF or having a replica still does not guarantee zero write loss.

**Exercise 4 — Diagnose a misconfiguration.** A Java client gets `Connection refused` after a team changed the port from 6379 to 6380 in a file, yet `CONFIG GET port` still returns 6379. List the inspection steps: right server, which file was edited, whether it was restarted, whether service/Compose flags override it, and whether the client uses the correct host/port.

**Remember:** Effective Redis configuration is formed from **defaults → lines in the file (including `include` in place) → startup arguments → runtime changes**. `CONFIG GET` inspects currently running values; `CONFIG SET` updates supported parameters; `CONFIG REWRITE` can save back to the original file but does not automatically edit configuration sources managed by Docker Compose/Kubernetes/automation. To keep a Redis system secure, stable, and recoverable, you must understand both **override precedence** and **configuration lifecycle across restarts**.
