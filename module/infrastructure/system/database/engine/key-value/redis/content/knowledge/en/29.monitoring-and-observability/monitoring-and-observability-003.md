# Server Logs, Startup Events, and Configuration Errors in Redis

## 1. Goals and Real-World Scenario

A Java service uses Redis as a cache and short-lived state store. After deploying a new Redis configuration, dashboards report `Connection refused`, API requests time out, and pods restart repeatedly. Operators run `redis-cli PING` and cannot connect. Did Redis run out of RAM, hit a network port issue, have an invalid ACL config, fail reading a corrupted AOF, or is the application calling the wrong endpoint?

When Redis **has not yet started up successfully**, many routine commands such as `INFO`, `CONFIG GET`, and `SLOWLOG GET` are **unavailable**. At that stage, the **Redis process logs** and the process manager/container logs are your primary diagnostic source.

This lesson belongs to the **Monitoring and Observability** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The module covers Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, Java clients, and performance diagnostics. This topic focuses on **server logs, startup events, configuration errors**, and how to correlate them with other operational signals.

After this lesson, you can:

1. Distinguish **Redis server logs**, **Redis command streams**, **SLOWLOG**, **ACL LOG**, and Java application logs.
2. Identify whether Redis sends logs to **stdout/stderr, files, syslog, systemd journal, or container logging systems**.
3. Explain `loglevel`, `logfile`, `daemonize`, and `supervised` to avoid configurations that lose logs.
4. Read the typical startup sequence from **process start -> config parsing -> port binding -> RDB/AOF loading -> ready**.
5. Distinguish **pre-listen errors** from **runtime serving errors**.
6. Diagnose configuration file errors, directory permissions, port conflicts, bind/TLS issues, ACL errors, RDB/AOF issues, memory/fork failures, and network issues.
7. Correlate Redis logs with `INFO server`, `INFO persistence`, `INFO replication`, `CONFIG GET`, and health checks.
8. Collect timely evidence on **systemd, Docker, and Kubernetes**, including logs from recently crashed containers.
9. Design event structure, alerts, retention, and access controls so logs remain useful without exposing sensitive data.
10. Write a Java/Jedis probe and an error-classification runbook handling safe retries after restarts or failovers.

> **Safety rule:** log-viewing and `INFO` commands are for observation. Never modify production configs, delete AOF/RDB files, alter ACLs, lower security levels, open network ports, or trigger failovers just to clear error messages. All examples that start Redis, edit config files, or inject errors must be executed only in an **isolated lab**.

## 2. What Redis Server Logs Are—and Are Not

**Server logs** are messages emitted by the Redis process during startup and runtime: opening listening sockets, loading data, synchronizing replicas, saving RDBs, rewriting AOFs, accepting clients, configuration errors, and critical warnings.

Observation diagram:

```text
                  Java application
                   |            |
                GET/SET       App log
                   |            |
                   v            v
               Redis node     Log platform
                   |
          +--------+---------+
          |                  |
      Server log         Runtime metrics
      startup / I/O      INFO / LATENCY /
      persistence        SLOWLOG / ACL LOG
          |                  |
          +--------+---------+
                   |
              Correlation:
          timestamp + node + role
           + deployment + event
```

Different observation sources answer different questions:

| Source | Question Answered | Limitation |
| --- | --- | --- |
| **Redis server log** | How did Redis start, load data, persist, or hit socket/replication errors? | Does not log every individual application command by default |
| `INFO server` | What version, mode, uptime, and process ID is Redis currently running? | Unavailable if the process is not ready/reachable |
| `INFO persistence` | Are RDB/AOF running/failing, and when was the last save? | Does not explain all OS/filesystem causes |
| `INFO replication` | Are primary/replica and links healthy? | Does not replace a chronological log timeline |
| `INFO clients`/`stats` | Client counts, traffic, errors, commands, cache behavior? | Many values are cumulative counters/aggregates |
| `SLOWLOG GET` | Commands taking long execution time inside Redis | Does not measure network RTT, queuing, or full startup |
| `ACL LOG` | ACL/auth violation events recorded by Redis | Not a log of every successful login |
| `MONITOR` | Near-real-time observation of the command stream | Adds overhead and can expose data; not a server log |
| **Application log/tracing** | Which requests hit timeouts, retries, or Redis errors? | Does not directly reveal internal Redis root causes |

### 2.1. Do Not Confuse Redis Server Logs with the AOF

The Redis **AOF (Append Only File)** is also referred to as a log in persistence documentation, but it is a **write-operation log for data recovery**, not operational log messages like `Ready to accept connections`.

```text
logfile /var/log/redis/redis-server.log
    -> operational messages, warnings, startup, errors

appendonly yes
    -> persisted write data replayed by Redis after restart
```

Do not `tail` the AOF to infer server startup events, and do not use the operational log file to recover a dataset.

### 2.2. Not Every Redis Command Appears in the Log

Normally, Redis does not print every `GET`, `SET`, and response to the server log. If the application reports `WRONGTYPE` or `NOPERM`, it may appear only in client logs or counters/`ACL LOG`, with no corresponding server log line.

Therefore, **seeing no errors in the server log does not prove requests succeeded**. You must combine client sources, metrics, and Redis diagnostics.

### 2.3. Observe Before Fixing

When a Redis process crashes repeatedly:
1. Capture the **startup log from the most recent failure**.
2. Collect the status/exit reason from the process manager.
3. Record the Redis version, config path, deploy timestamp, and endpoint.
4. Classify whether the failure is parser, bind, persistence, ACL/TLS, or OS-related.
5. Only then decide on configuration changes or a rollback.

Repeated restarts or deleting data files can destroy context and worsen data loss.

## 3. Where Does Redis Write Logs? File, stdout, syslog, and journal

Redis uses basic logging parameters in `redis.conf`:

```conf
loglevel notice
logfile ""
# syslog-enabled no
# syslog-ident redis
# syslog-facility local0
```

These are **example settings**, not a guarantee that every Redis package or managed service uses identical defaults; verify your actual binary, package, and deployment.

### 3.1. logfile ""

`logfile ""` instructs Redis to write log messages to **standard output**. When Redis runs in the foreground inside a container with `daemonize no`, this is usually the right choice so Docker/Kubernetes captures stdout/stderr.

### 3.2. logfile as a File Path

```conf
logfile "/var/log/redis/redis-server.log"
```

Redis needs write permissions on the target directory and file. Common failures include:
- The service account lacks permissions.
- The directory does not exist.
- The filesystem is read-only or the volume is full.
- Misconfigured log rotation leaves the log file growing unchecked.
- The configured log path differs from the path engineers are checking.

When startup fails **at the step of opening the log file itself**, check stderr or the process manager's journal rather than waiting for output inside that log file.

### 3.3. daemonize no/yes

```conf
daemonize no
```

In foreground mode, the process manager owns the main Redis process and captures stdout/stderr. With `daemonize yes`, Redis background-daemonizes in suitable environments. If combined with `logfile ""`, daemon stdout may be redirected to `/dev/null`, causing messages **not to appear where you expect**.

In Docker/Kubernetes, **do not enable `daemonize yes`** because containers generally require the main PID to stay in the foreground. Under systemd, match the unit configuration and `supervised` setting rather than copying an old init-style config file verbatim.

### 3.4. syslog-enabled

On Linux systems using syslog:

```conf
syslog-enabled yes
syslog-ident redis
syslog-facility local0
```

Options must match the OS, journald/rsyslog configuration, and actual log routing. Do not turn on syslog and assume all logs land in a fixed path like `/var/log/syslog` on every Linux distribution.

### 3.5. Not Every Redis Deployment Allows Changing Log Paths at Runtime

`CONFIG GET` inspects active parameters while Redis is running; some parameters can be modified via `CONFIG SET`, while others are restricted or disallowed on managed services.

Do not assume `CONFIG REWRITE` updates a Kubernetes ConfigMap or edits a service unit. The source configuration pipeline and startup command remain the authoritative source to manage.

## 4. loglevel: Capturing Enough Detail Without Creating a Log Storm

Common Redis log levels:

| Level | Description | When Appropriate |
| --- | --- | --- |
| `debug` | Detailed diagnostic/development information | Lab, time-boxed investigation |
| `verbose` | More detail than notice | Approved troubleshooting |
| `notice` | Moderate operational messages | Usually suitable as production baseline |
| `warning` | Only critical/important warnings | When reducing log volume while ensuring other signals exist |
| `nothing` | Supported in some newer Redis versions to suppress most logging | Do not use by default; verify version first |

Exact ordering and supported levels can vary by version. For typical Redis OSS deployments, `notice` is a sensible operational baseline; do not switch the entire cluster to `debug` during peak traffic just to catch one bug.

### 4.1. A Quiet Log Level Does Not Mean No Incidents Occurred

Under `loglevel warning`, normal startup or state-transition messages may be omitted; that does not prove Redis never restarted or failed over.

Always correlate:
- Process uptime.
- Container restart counts.
- `INFO server`.
- Redis metrics.
- Sentinel/Cluster logs.
- Application error timelines.

### 4.2. Increasing Log Verbosity Has a Cost

`debug` and `verbose` increase message volume, CPU/I/O, storage usage, and the risk of exposing hostnames, network addresses, or contextual data. Unnecessary verbosity can fill a volume shared with RDB/AOF files, triggering a secondary outage.

Production procedure:
1. Target a specific instance with a fixed time window.
2. Confirm the log sink and verify sufficient disk/quota.
3. Raise the level only when needed and approved.
4. Restore the baseline after investigation.
5. Never treat server logs as a full packet capture channel.

## 5. Anatomy of a Redis Log Line

The traditional Redis server log format looks like:

```text
1234:M 29 Nov 2026 09:00:01.234 * Ready to accept connections
```

Key elements:

| Component | Meaning | Note |
| --- | --- | --- |
| `1234` | PID of the process writing the log | Changes on restart or fork |
| `M` | Redis process role (`M` master/primary, `S` replica, `C` child...) | Symbol varies by log emitter |
| Timestamp | Time the message was emitted | Timezone/format depends on environment |
| `*` / `#` / `.` / `-` | Traditional log-level/priority symbol | Do not rely on one symbol to classify severity across all versions |
| Message | Server event description | Read the full line and surrounding context |

This line is **constructed for illustration**, not captured from a specific machine. Container platforms may prepend timestamps, pod names, or a JSON envelope.

### 5.1. The Role Letter Does Not Prove Cluster-Wide Primary Status

A line containing `M` reflects the process role at **the moment the line was logged**; after Sentinel failover or Cluster promotion, a node's role can change. Never use an old startup message to conclude an endpoint is currently primary.

### 5.2. PIDs Are Not Guaranteed to Be Distinct Across Restarts

Restarting a Redis process usually assigns a new PID on a VM, whereas inside a container Redis often runs as PID 1 every time. Thus, seeing the same PID across pod recreations **does not prove no restart occurred**. Check container ID/restart count, `run_id`, and uptime.

### 5.3. Distinguish Event Time from Collection Time

Collectors may receive logs late due to network or queue delays. When building an incident timeline, record:
- Timestamp emitted by Redis.
- Timestamp ingested by the collector.
- Timezone and host clock synchronization.
- Container/pod/node identity.
- Deployment/config revision.

Never compare two unsynchronized clocks and conclude "clients errored before the server crashed" based on a few seconds of skew.

## 6. Redis Startup Sequence: Phases to Observe

A Redis startup generally passes through these stages, though **exact order and log wording depend on version, mode, persistence, and deployment**:

```text
Process manager launches Redis
          |
          v
Read arguments / config file
          |
          v
Initialize Redis server
          |
          v
Bind port / TLS / Unix socket
          |
          v
Load or recover dataset (RDB / AOF)
          |
          v
Initialize replication / Cluster / Sentinel (if enabled)
          |
          v
Ready to accept connections
          |
          v
Runtime: client traffic, persistence, failover...
```

Seeing `Server initialized` does not mean the dataset has finished loading. Log messages like "Listening on port" only confirm the socket is open; **data-serving readiness** depends on the ready event and actual health checks.

### 6.1. Config Is Parsed Before Any Redis Socket Opens

If `redis.conf` has syntax errors, unsupported directives, or unreadable `include` files, Redis can exit **before** `redis-cli PING` can connect.

In that scenario:
- `INFO` and `CONFIG GET` **cannot be queried**.
- Read stderr from the launch command or the journal/container logs.
- Verify the exact config file passed by the service manager.
- Diff config changes and Redis version after the deployment.

### 6.2. Server Initialized Does Not Mean Ready

Redis may print messages such as:

```text
* Server initialized
* Loading RDB produced by version ...
* DB loaded from disk: ...
* Ready to accept connections
```

This is a **logical pattern**; not every mode prints all four lines or in the exact order. Focus on confirming **data loaded successfully** and the server **actually serves valid responses**.

### 6.3. Ready Does Not Prove an HA System Is Healthy

A Redis node may be ready to accept clients while:
- The Cluster remains in `cluster_state:fail`.
- A replica has lost its link to the primary.
- `BGSAVE` fails repeatedly.
- AOF fsync errors occur.
- Redis is in protected mode blocking remote clients.
- Applications use wrong credentials or TLS settings.

Therefore, process startup readiness and **business-level Redis dependency readiness** must be checked separately.

## 7. Clean Startup Events and Persistence Recovery

During normal startup, Redis loads from RDB, AOF, or starts empty depending on configuration.

### 7.1. RDB

Illustrative **sample log**:

```text
* Loading RDB produced by version ...
* RDB age 43 seconds
* RDB memory usage when created ...
* Done loading RDB, keys loaded: 104201, keys expired: 15
* DB loaded from disk: 0.742 seconds
* Ready to accept connections
```

Exact messages and counters vary by version. Verify:

- Which file Redis actually loaded.
- Whether key counts and data types match expectations.
- Whether corruption, truncation, or unsupported format warnings appeared.
- Whether load duration is abnormal relative to baseline.
- Whether a ready message followed loading.

### 7.2. AOF

When `appendonly yes` is set, Redis typically prioritizes AOF for dataset recovery in standard configurations when both AOF and RDB exist. Redis 7+ introduces **multi-part AOF** (base/increment files and a manifest), logging messages about loading the RDB preamble, reading incremental AOF files, and managing the manifest.

Sample pattern:

```text
* Reading RDB preamble from AOF file ...
* Reading the remaining AOF tail ...
* DB loaded from disk: ...
* Ready to accept connections
```

Never assume the newest `dump.rdb` was loaded if AOF is enabled; inspect the active configuration and actual startup logs.

### 7.3. Truncated AOF After a Crash

Redis may log warnings such as:

```text
# !!! Warning: short read while loading the AOF file !!!
# !!! Truncating the AOF at offset ... !!!
# AOF loaded anyway because aof-load-truncated is enabled
```

When configured to tolerate tail truncation, Redis can **truncate the corrupted tail of the AOF** to start up, losing some trailing write commands. This is not "a normal zero-loss startup" merely because the server eventually answers `PONG`.

Required actions:
- Preserve logs and file/backup states.
- Identify the window of potentially lost changes.
- Reconcile business data after startup.
- Never edit or delete the original AOF before preserving evidence.

### 7.4. Mid-File AOF Corruption

When AOF format corruption prevents loading, Redis may abort startup with an error like `Bad file format reading the append only file`.

Do not run `redis-check-aof --fix` directly on the sole production copy just to turn the pod green. Operators should **back up the original file**, inspect the diagnostic output, and follow recovery procedures suited to the active Redis version and manifest format.

### 7.5. Corrupted or Incompatible RDB

If an RDB file is corrupted, fails checksum validation, or uses an unsupported format/version, Redis may halt startup or fail to load the dataset per policy. Running `mv dump.rdb` and restarting can bring Redis up with an empty database and destroy recovery options.

During an incident, prioritize:
- Preserving the corrupted file for analysis.
- Checking trusted checkpoints/backups.
- Verifying Redis version and file format.
- Testing restoration in an isolated environment.
- Reconciling data and executing an approved cutover.

## 8. Restart Events: Distinguishing Fresh Start, Config Reload, and Failover

Different signals carry very different meanings:

| Signal | Suggested Meaning | What It Cannot Prove Alone |
| --- | --- | --- |
| Banner / `Server initialized` | A Redis process started | Dataset finished loading |
| `Ready to accept connections` | Process passed startup far enough to serve connections | Cluster/replication/persistence are all healthy |
| `INFO server` `uptime_in_seconds` drops sharply | Redis process recently restarted | Reason for the restart |
| `INFO server` `run_id` changed | New process run identity | Dataset survived intact |
| Container restart count rose | Container restarted | Whether Redis caused it or host/OOM did |
| `ROLE` flipped master<->replica | Role changed due to replication/failover | Whether the Redis process restarted |
| Sentinel `+switch-master` | Sentinel updated primary configuration | All clients switched and data was preserved |
| `CLUSTER NODES` epoch/slot map changed | Cluster failover/reshard/reconfig | Whether an actual process restart occurred |

### 8.1. INFO server When Redis Is Running

```redis
INFO server
```

Useful fields:

- `redis_version`.
- `redis_mode`: `standalone`/`sentinel`/`cluster` depending on mode.
- `process_id`.
- `run_id`.
- `uptime_in_seconds`.
- `tcp_port`.
- `config_file` when provided by the server.
- `executable` on some versions.
- `server_time_usec` when supported.

This is a **current snapshot** of the server. To see events before the current process started, read logs of the **previous** process/container from your platform.

### 8.2. Do Not Use a Single PONG to Deny a Restart Happened

An application might lose Redis for only 3 seconds while a pod restarts before an engineer checks. `PING` returning `PONG` afterward can still coexist with timed-out writes and a cold cache.

Cross-check:
- Java error timeline.
- Pod restart events.
- `run_id` and uptime.
- Redis logs from the prior run.
- Memory/load/persistence metrics.
- Key counts and dataset state after restart.

## 9. Reading Logs with systemd and journalctl

On Linux systems using systemd, Redis may be managed by a unit such as `redis-server.service` or `redis.service`, depending on distro and package.

**Read-only** command examples:

```bash
systemctl status redis-server.service --no-pager
journalctl -u redis-server.service --since "1 hour ago" --no-pager
journalctl -u redis-server.service -b --no-pager
journalctl -u redis-server.service -n 200 --no-pager
systemctl show -p ExecStart redis-server.service
```

These are examples only; run them on authorized hosts with the exact unit name.

### 9.1. What Appears in the Journal?

Depending on unit and configuration:
- Redis stdout/stderr if logged there.
- Systemd process states: starting, failed, stopped, restart counters, exit codes.
- Kernel/OS may record OOM kills or cgroup-related failures elsewhere.

**Note:** if Redis logs to a file via `logfile "/path"`, `journalctl -u` may show only service manager messages and omit Redis's own log lines. Check the actual sink before concluding "there are no errors."

### 9.2. Unit ExecStart Differs from the File You Edited

A common mistake:

```text
Developer edits /etc/redis/redis.conf
Actual running service:
  /usr/bin/redis-server /etc/redis/redis-prod.conf ...
```

Restarting the service does not pick up your edits. Inspect `ExecStart`, unit drop-in overrides, and CLI flags. Never assume from the package name that the active config is `/etc/redis/redis.conf`.

### 9.3. The Journal May Not Retain Distant History

Journal retention depends on storage limits and rotation policies. To investigate crashes from the previous day, use **centralized logging** or adequate log file retention. Never assume `journalctl` stores infinite history.

## 10. Reading Logs in Docker

When Redis runs in the foreground, the runtime normally captures logs from stdout/stderr:

```bash
docker logs --timestamps redis-lab
docker logs --since 30m --timestamps redis-lab
docker inspect redis-lab
```

`redis-lab` is an illustrative container name; no pre-existing container is assumed.

### 10.1. docker logs Does Not Automatically Capture Every Redis Log

If Redis is configured with:

```conf
daemonize yes
logfile "/var/log/redis/redis-server.log"
```

then `docker logs` may miss the expected Redis lines. Inspect the running process and actual log sink. Inside containers, prefer:

```conf
daemonize no
logfile ""
```

so the container runtime collects logs cleanly.

### 10.2. Restart Policies Can Hide Crash Reasons

Container restart policies can relaunch Redis multiple times. Seeing `docker ps` report "Up" later does not prove earlier attempts succeeded.

Collect:
- Restart count.
- Exit code and `OOMKilled` flag if provided by the runtime.
- Logs from recent runs.
- Config and image digest/version.
- Volume, network, and deployment events.

### 10.3. Do Not Store Persistence Data in an Ephemeral Writable Layer Unknowingly

If Redis writes `dump.rdb`/AOF to the container's ephemeral filesystem without a persistent volume, container recreation loses the data even if earlier logs reported saves succeeded.

Investigations must verify **volume mappings and persistence contracts**, not just "DB saved" log lines.

## 11. Reading Logs and Restart Events in Kubernetes

In Kubernetes, common inspection commands include:

```bash
kubectl logs -n demo redis-0 -c redis --timestamps
kubectl logs -n demo redis-0 -c redis --previous --timestamps
kubectl describe pod -n demo redis-0
kubectl get pod -n demo redis-0 -o wide
```

`demo`, `redis-0`, and `redis` are **illustrative** namespace, pod, and container names.

### 11.1. --previous Is Crucial for CrashLoopBackOff

If the Redis container crashes within seconds of startup, `kubectl logs` shows the current (newly starting) container, while the error message sits in the **previous container**.

`kubectl logs --previous` reads logs from the container prior to restart, provided the runtime still retains them. Clusters do not retain unlimited prior incarnations; forward logs to a centralized collector.

### 11.2. Pending and ImagePullBackOff Differ from Redis Startup Errors

If a Pod is `Pending` or `ImagePullBackOff`, the Redis process **may never have started**, so no Redis startup log exists. Inspect Kubernetes events, scheduling, image pull credentials, PVCs, and node health.

A classic mistake:
- `kubectl logs` returns "container waiting to start."
- Operators try tuning Redis `loglevel`.
- The real root cause is an unpullable image or an unmounted volume.

Read `kubectl describe pod` and platform events before touching Redis config.

### 11.3. Probe Failures Do Not Mean Redis Is Dead

Liveness, readiness, and startup probes serve distinct roles:
- **Startup probe** gives Redis time to load a large dataset.
- **Readiness probe** determines whether the service should receive traffic.
- **Liveness probe** detects a stuck process needing restart.

A Redis instance loading multi-GiB AOF/RDB files can take substantial time to become ready. An overly aggressive liveness probe can kill Redis mid-load, creating a restart loop and prolonging recovery.

Check Redis logs, probe failure events, and dataset load duration together rather than blindly raising timeouts indefinitely.

### 11.4. StatefulSets, Addresses, and Volumes

A Redis StatefulSet relies on PVCs, stable identity, and network endpoints. When startup fails after a rollout:
- Does the new image/version support existing persistence files?
- Is the PVC mounted read-only or out of disk space?
- Does the container UID/GID have write permissions on `dir`/AOF?
- Does the headless Service/DNS cause Redis Cluster to announce a wrong IP?
- Are TLS cert Secrets mounted at the right path?
- Does the new pod have enough RAM for the dataset and fork/CoW?

Answer these using **log evidence + Kubernetes events + Redis metrics**, never guessing from pod phase alone.

## 12. Before INFO Exists: A Three-Layer "Redis Won't Start" Procedure

When `redis-cli PING` returns `Connection refused` or times out, investigate in order:

```text
                    Cannot connect to Redis
                              |
               +--------------+--------------+
               |              |              |
       Process not running? Socket not open? Client wrong path?
               |              |              |
       service/container    bind/port/TLS      DNS/NAT/ACL/
       exit reason          Unix socket        endpoint
               |              |              |
       startup stderr       server logs        client logs
               +--------------+--------------+
                              |
                       Build timeline
                              |
                      Fix real root cause
```

### 12.1. Layer 1 — Is the Redis Process Running?

Check status via systemd or container runtime. If it exited immediately after launch, read **logs before exit**; `INFO server` is unavailable.

### 12.2. Layer 2 — Did Redis Open the Right Socket?

Inspect actual configuration for:
- `port` and `bind`.
- `tls-port` and TLS settings.
- `unixsocket` if used.
- Host interfaces and address availability.
- Port already occupied by another process.
- Socket path permissions and network policies.

A Redis instance bound only to loopback may look healthy from `localhost` while remaining unreachable from other hosts.

### 12.3. Layer 3 — Is the Client Using the Right Protocol and Credentials?

An open TCP port does not prove clients have the right TLS, username/password, or key ACLs:
- `NOAUTH`/`WRONGPASS` indicate authentication failures.
- `NOPERM` indicates command/key/channel permission denials.
- TLS handshake failures differ from Redis TCP startup failures.
- `MOVED`/`ASK` are Redis Cluster routing redirects, not config file syntax errors.
- `READONLY` after failover means writing to a replica, not necessarily a startup error.

## 13. Redis Configuration Errors: Classified by When They Surface

Config errors can surface **before the process becomes ready** or **after the server is already running**.

| Category | Example | Typical Timing | Observation Source |
| --- | --- | --- | --- |
| Syntax / invalid option | Unknown directive, wrong arg count | Startup parsing | stderr / journal / container logs |
| Invalid value type | Port out of range, invalid timeout | Parse / validation | Startup log |
| Missing include file | `include` points to unreadable file | Startup parsing | Startup stderr / file log |
| Log path error | `logfile` cannot be opened | Very early startup | Process manager stderr |
| Port / bind error | Address in use, cannot bind | Socket initialization | Startup logs / OS |
| TLS cert/key error | Missing file, permissions, invalid cert | TLS initialization | Startup logs |
| ACL file error | `aclfile` unreadable, invalid rule | Config / ACL load | Startup logs |
| Persistence file error | Corrupted AOF/RDB, permissions | Dataset loading | Startup logs |
| Runtime write failure | BGSAVE / AOF disk full | After ready | Server log + `INFO persistence` |
| Replica / Cluster failure | Link down, node FAIL, uncovered slots | After ready or joining topology | Server / Cluster / Sentinel logs |
| Client auth error | `NOAUTH`, `WRONGPASS`, `NOPERM` | Request handling | Client errors + `ACL LOG` |
| Policy error | `MISCONF`, `NOREPLICAS`, `OOM` | Runtime | Client reply + INFO/logs |

**Never try to fix a startup error with `CONFIG SET`**: when the server is not running, there is no API to call.

## 14. redis.conf Syntax and Version Compatibility Errors

Launching Redis from a config file:

```bash
redis-server /path/to/redis-lab.conf
```

Run this only in a lab; it **starts a real Redis process** that can bind ports and write files, so never run it in production without understanding its impact.

A minimal config file:

```conf
port 6380
bind 127.0.0.1
daemonize no
loglevel notice
logfile ""
save 300 100
appendonly no
```

If you add a directive unsupported by your Redis binary, startup fails with **line number + offending directive**. Note that Redis 7/8 and managed/module builds support different option sets.

### 14.1. The Trap of Copying Configs from Newer Versions

Never copy an entire `redis.conf` from the latest source branch onto an older Redis binary. Directives introduced in newer versions cause older binaries to abort parsing.

Procedure:
1. Check the exact Redis binary version being deployed.
2. Start from the config template matching that version.
3. Change only options with a clear requirement.
4. Test startup in an isolated environment with test data volumes.
5. Inspect logs/exit code and verify each service mode.
6. Store changes in version-controlled configuration management.

### 14.2. CLI Flags Override Config Files

Example:

```bash
redis-server /path/to/redis-lab.conf --port 6381
```

Effective runtime configuration can differ from the file if command-line flags override it. When the server is running, verify with:

```redis
CONFIG GET port
CONFIG GET logfile
CONFIG GET loglevel
```

When it is not running, inspect systemd `ExecStart`, container `command`/`args`, or Helm manifests rather than reading only the source config file.

### 14.3. Watch Out for include Directives

A config file may `include` other files, and precedence depends on directive order and config sources. **Never read just one file** and assume all effective settings are known; verify the actual launch path and `include` chain.

During an incident, avoid ad-hoc edits to host files managed by IaC/ConfigMaps that will be overwritten on the next deploy.

## 15. Port/Bind Errors: Why Won't Redis Open Its Port?

Startup network failures include:

- Another process already holds the port.
- Redis tries to bind an IP not present on the host/container.
- The Unix socket path cannot be created.
- Network namespace or port mapping mismatch.
- TLS port mistakenly used with plaintext TCP.
- Host firewall blocking client traffic even after Redis binds cleanly.

Illustrative **meaning-level messages** (not guaranteed verbatim across every Redis release):

```text
# Could not create server TCP listening socket ...
# Address already in use
# Cannot assign requested address
```

### 15.1. "Address already in use"

A process has already bound the port. Do not blindly kill whatever is listening—it could be the live production Redis. Identify the PID and service owner, and compare systemd units/containers and deployment plans before changing ports or stopping anything.

### 15.2. bind 127.0.0.1 Is Not Public Networking

```conf
bind 127.0.0.1
```

This accepts connections only on the loopback interface. A Java service on another host cannot connect merely by opening firewall rules.

**Never switch to `bind 0.0.0.0` and disable `protected-mode`** to work around `Connection refused` without network controls, ACLs, and TLS. Exposing Redis to the internet is unsafe.

### 15.3. Protected Mode: Server Runs While Clients Are Rejected

Redis protected mode blocks remote access under unsafe configurations while still starting and answering locally.

This is a **protective accessibility policy error**, not a startup parser error. Fix the underlying bind/ACL/TLS/firewall design rather than disabling protections.

### 15.4. TLS Mismatch

A plaintext `redis://` client connecting to a TLS port—or a `rediss://` TLS client connecting to a plaintext port—triggers protocol/handshake errors. Redis can also abort startup if certificate or private key files fail to load.

Investigate:
- `port` vs. `tls-port`.
- Certificate chain and CA validity.
- Private key file permissions.
- TLS build support in the Redis binary.
- Java SSL/truststore and credentials.
- Never log keys, certs, or passwords.

## 16. File Permissions, Volumes, and Persistence Paths

Redis needs permissions to:
- Open or create the log file if file logging is configured.
- Create/persist RDB files in `dir`.
- Write AOF files and manifests per `appendonly`/`appenddirname`.
- Read existing RDB/AOF files at startup.
- Create Unix sockets or PID files if configured.
- Read ACL files or TLS certificates when enabled.

Errors such as `Permission denied`, `Read-only file system`, or `No space left on device` point to **OS/storage root causes**; locate the **exact path** mentioned in the log line.

### 16.1. Do Not Assume Every Permission Denied Is the Log File

If Redis is running yet `BGSAVE` fails, the log file may be fine while Redis fails to create the **temporary RDB file** inside `dir`.

Conversely, if no server log exists because `logfile` could not be opened, that failure happens before persistence. Distinguish paths for logs, RDB, AOF, ACLs, and certificates.

### 16.2. Do Not Share a Log Volume with Redis Data Without Quotas

If Redis writes heavy logs to the same filesystem holding AOF/RDB files, a log storm can fill the disk and break AOF fsync or `BGSAVE`.

Design safeguards:
- Log rotation and retention.
- Disk quotas and alerts.
- Separate volumes where appropriate.
- Centralized logging.
- Never leave `debug` enabled indefinitely.
- Monitor both log and persistence disk usage.

### 16.3. Container UID/GID Mismatch with Volume Ownership

After an image or security-context update, Redis may run under a different UID and fail reading ACL/cert files or writing persistence data.

Do not rush to run `chmod -R 777` on the data directory. Check file ownership, ACLs, SELinux/AppArmor, mount policies, and the Redis user; grant least-privilege access.

## 17. RDB Errors in Logs: Did the Snapshot Start and Finish?

Once Redis is serving requests, **RDB snapshot** log lines distinguish healthy durability from failures.

Illustrative **timeline example**:

```text
09:00:00  Background saving started by pid 123
09:00:05  DB saved on disk
09:00:05  Background saving terminated with success
```

Another example:

```text
09:10:00  Background saving started by pid 456
09:10:04  Failed opening the temp RDB file ... Permission denied
09:10:04  Background saving terminated with error
```

Exact log text varies by version, platform, and state. Do not rely on these strings as the sole regex to decide `BGSAVE` success or failure.

### 17.1. BGSAVE Started Does Not Mean Completed

`BGSAVE` only confirms a background task **was initiated**. Afterward:
- The child process may write the RDB successfully.
- It may hit disk/permission errors or be killed by the OS.
- `fork()` itself may fail before creating the child.
- Writing or renaming the file may take a long time.

Always verify the final outcome:

```redis
INFO persistence
LASTSAVE
```

Key fields:
- `rdb_bgsave_in_progress`.
- `rdb_last_bgsave_status`.
- `rdb_last_save_time`.
- `rdb_last_bgsave_time_sec`.
- `rdb_last_cow_size`.

### 17.2. Why Do Writes Return MISCONF?

If Redis is configured for RDB snapshots with `stop-writes-on-bgsave-error yes`, an RDB failure causes the server to reject dataset-modifying writes:

```text
MISCONF Redis is configured to save RDB snapshots,
but it's currently unable to persist to disk ...
```

To investigate:

```redis
INFO persistence
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET dir
CONFIG GET dbfilename
```

When `rdb_last_bgsave_status:err`, the logs usually reveal the actual cause: full disk, permissions, read-only filesystem, insufficient memory, or `fork()` failure.

### 17.3. Do Not Disable Protections Before Finding the Root Cause

`CONFIG SET stop-writes-on-bgsave-error no` may allow Redis to keep accepting writes despite RDB errors, but it **does not fix persistence** and hides data-loss risk after a crash.

Assess durability requirements with the data owner, restore safe persistence, and verify `BGSAVE` succeeds. Never treat the disappearance of `MISCONF` errors in the API as proof that data is durably stored.

### 17.4. Fork Errors Must Be Correlated with Memory

If logs report failure to create a background child process, check:
- `INFO memory` and `INFO persistence`.
- RSS and container/cgroup memory limits.
- OS memory overcommit settings on Linux.
- CoW peak during previous snapshots.
- Current write traffic.

Do not reflexively tweak kernel settings or add RAM without knowing whether the limit is at the host, pod, or process layer.

## 18. AOF Errors at Startup and Runtime

AOF records write operations to rebuild the dataset after restart. AOF log events generally fall into three categories:

1. **Startup loading:** reading AOF/base/manifest/tail to reconstruct the dataset.
2. **Runtime append/fsync:** ongoing writes reporting I/O, permission, or disk errors.
3. **Rewrite:** compacting the AOF in the background, which may require `fork()` and temporary disk space.

### 18.1. At Startup, AOF Can Take Precedence

When both RDB and AOF are enabled and Redis recovers from AOF under standard behavior, do not assume Redis holds the contents of `dump.rdb`. Check startup logs for AOF loading and manifest details before swapping files.

### 18.2. AOF Tail Truncation Signals a Need for Reconciliation

Example messages when the end of an AOF file is truncated:

```text
!!! Warning: short read while loading the AOF file !!!
Truncating the AOF at offset ...
AOF loaded anyway because aof-load-truncated is enabled
```

Redis can continue starting up when configured to allow tail truncation, but the truncated commands may represent writes previously accepted from clients. Treat this as a **data-safety event**, not just a benign warning.

### 18.3. AOF Bad Format Can Block Startup

If an AOF is corrupted mid-file or the manifest/files are inconsistent, Redis may abort startup. Before modifying anything:
- Preserve the original AOF files and manifest.
- Confirm Redis version and file format.
- Capture the logged offset/position.
- Evaluate healthier backups or replicas.
- Test validation and recovery on a **copy** in an isolated environment.
- Never delete the AOF just to "get Redis up" if the data cannot be reconstructed.

### 18.4. AOF Write Errors Differ from BGSAVE Errors

`INFO persistence` exposes fields such as:

```redis
INFO persistence
```

- `aof_enabled`.
- `aof_rewrite_in_progress`.
- `aof_last_write_status`.
- `aof_last_bgrewrite_status`.
- `rdb_last_bgsave_status`.

If `aof_last_write_status:err`, do not disable `stop-writes-on-bgsave-error` expecting AOF errors to disappear; that setting primarily governs **RDB snapshot failures**.

### 18.5. Rewrite Scheduled Is Not Completed

While an RDB `BGSAVE` is running, an AOF rewrite may be queued. Logs or metrics showing a rewrite was scheduled **do not prove** the new AOF file is valid yet.

Monitor `aof_rewrite_in_progress`, `aof_rewrite_scheduled`, `aof_last_bgrewrite_status`, and logs through completion.

## 19. ACL and Authentication Errors: Startup or Client Errors?

Redis ACLs govern users, command permissions, key patterns, and channels, often managed via `aclfile` or inline config.

Separate two situations:

- **Startup config error:** Redis cannot read or parse the ACL file and may abort startup.
- **Runtime client error:** Redis is ready, but a client sends invalid credentials or lacks permissions, receiving `NOAUTH`/`WRONGPASS`/`NOPERM`.

### 19.1. When Redis Cannot Load the ACL File

Investigate:
- Exact `aclfile` path used at startup.
- UID/GID and permissions on the file and parent directories.
- Changes in ACL rules or syntax compared to the Redis version.
- Missing or delayed secret mounts.
- Malformed config files introduced during deployment.

Never resolve this in production by deleting the ACL file or enabling an unauthenticated default user.

### 19.2. How Does ACL LOG Help?

While Redis is running and the caller has permission:

```redis
ACL LOG 10
```

This returns recent ACL events, such as:
- Authentication failed.
- Command not permitted.
- Key/channel not permitted.

Entry count, client details, and returned structure vary by version. It is **not** a log of every command or every successful login, and it has a bounded internal buffer.

### 19.3. Client Errors May Lack a Matching Server Log Line

Java exceptions like `WRONGPASS` or `NOPERM` can appear in the application without per-request lines in a `notice`-level server log. Compare:
- Application logs showing exception classes and Redis error types (never logging passwords).
- `ACL LOG` when authorized.
- Deployed credential/secret versions.
- Actual connected endpoint and Redis role.

### 19.4. Never Capture Secrets in Logs

Avoid logging:
- Literal `redis://user:password@host` URIs.
- ACL passwords, tokens, private keys, or certificate key material.
- Redis `AUTH` command arguments.
- Full commands from `MONITOR` or dumped serialized sessions.

Log only sanitized host/port endpoints, error classes, non-sensitive request IDs, and config versions/hashes.

## 20. Cluster and Sentinel Errors: One Node's Log Does Not Tell the Whole Story

In Redis Cluster or Redis Sentinel deployments, collect **control-plane logs** and topology state alongside Redis server logs.

### 20.1. Redis Cluster

Important events:
- Nodes marked `PFAIL`, then `FAIL`.
- Replica elections and failovers.
- Cluster state transitions (`ok`/`fail`).
- Slot ownership and config epoch changes.
- Replicas disconnecting or resynchronizing.
- Unreachable Cluster bus connections.

Inspection commands:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO replication
```

`CLUSTER SHARDS` requires Redis 7.0+; on older versions, use `CLUSTER SLOTS`.

A `CLUSTERDOWN` error can stem from uncovered slots, a `FAIL` primary, or loss of majority. A `Ready to accept connections` line on a single node **does not prove** the Cluster has recovered.

### 20.2. Redis Sentinel

Common events include:

```text
+sdown
+odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
+failover-end
```

Exact event names and timing depend on version. Read the **full timeline** across all participating Sentinels rather than a single `+switch-master` line.

### 20.3. Redis Server Restart Differs from Failover

A replica can be promoted to primary **without restarting**; its Redis role changes while `run_id` stays the same. Conversely, a restarted primary rejoining as a replica emits fresh startup logs.

When asking "Did Redis restart or just fail over?", combine:

```redis
INFO server
ROLE
INFO replication
```

with Sentinel/Cluster events and process/container restart counts.

### 20.4. Replication Sync Is Not Necessarily an Error

Messages such as "Connecting to MASTER", "Full resync from master", or "MASTER <-> REPLICA sync started/finished" occur normally when a new replica joins.

However, repeated full syncs point to:
- Flapping network links.
- Insufficient replication backlog.
- Frequent replica restarts.
- Disk/memory/RDB transfer bottlenecks.
- Wrong replication config, ACLs, or TLS settings.

Do not open an incident solely for a single full sync after a planned deployment; evaluate **frequency**, duration, and SLO impact.

## 21. Runtime Configuration Differing from Startup Configuration

An operational trap: Redis runs fine after `CONFIG SET`, yet a restart reverts to the old config file.

Theoretical timeline:

```text
T0: Redis starts from redis.conf
T1: Operator runs CONFIG SET maxmemory ...
T2: Runtime uses new maxmemory
T3: Pod/VM restarts
T4: Redis reads old redis.conf -> maxmemory reverts to old value
```

While Redis is running:

```redis
CONFIG GET logfile
CONFIG GET loglevel
CONFIG GET save
CONFIG GET appendonly
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET bind
CONFIG GET port
```

`CONFIG GET` may be restricted by ACLs or managed services; not all options are readable or mutable at runtime.

### 21.1. Limitations of CONFIG REWRITE

`CONFIG REWRITE` can persist runtime parameters back to the config file when Redis supports it and has write access. However, it **does not replace** your Git/IaC/Helm/ConfigMap workflow.

In immutable container environments:
- Config files may be mounted read-only.
- Runtime `CONFIG SET` changes are lost when pods are recreated.
- The source of truth is your manifests, secrets, and configuration management.

### 21.2. Config Diffs Must Exclude Secrets

When auditing configurations across versions:
- Export only an **allowlist of non-secret options** into reports.
- Redact `requirepass`, ACL passwords, and TLS private keys.
- Record config revision, image digest, and startup timestamp.
- Distinguish source config from effective runtime config.

Never paste raw Redis config files containing internal addresses or secrets into public chats or tickets.

### 21.3. Post-Reload Errors Are Not Always Parser Errors

When changing runtime config, Redis may accept options immediately while consequences appear later:
- New RDB saves fail due to path/permissions.
- Enabling AOF triggers rewrite and I/O load.
- Lowering `maxmemory` causes eviction or OOM.
- Changing client timeout closes connections.
- Changing TLS/ACLs breaks new client authentication.

Correlate **config change timestamps** with logs, counters, and application telemetry.

## 22. Matrix of Common Configuration Errors

| Symptom | Indicative Evidence | Causes to Check | What Not to Do |
| --- | --- | --- | --- |
| Service exits immediately on start | Fatal config parse log, exit code | Unknown directive, invalid value, include | Replace entire `redis.conf` unverified |
| No server log visible | Journal shows logfile open error | Log path, permissions, `daemonize`/stdout | Conclude Redis never ran |
| Port fails to open | TCP bind error | Port clash, bind IP, TLS port | Kill another process without checking |
| Only local connections work | Remote `Connection refused` / protected mode | `bind`, ACL, firewall, `protected-mode` | Open `0.0.0.0` publicly and disable protection |
| TLS handshake failure | Cert/private key/handshake error | TLS mode, CA, expiry, file permissions | Disable TLS to silence errors |
| Redis starts with empty dataset | No loading event or wrong mount | AOF/RDB path, volume, mode | Accept empty data without reconciliation |
| Startup aborts loading AOF | Truncated/bad format/manifest error | AOF corruption, crash, storage | Delete original AOF/manifest |
| RDB `BGSAVE` fails | `rdb_last_bgsave_status:err` | Disk, permissions, fork, CoW | Disable `stop-writes` unapproved |
| AOF write failure | `aof_last_write_status:err` | Disk full, I/O, fsync | Mistake it for an RDB error |
| Replica `MASTERDOWN` | Link down, stale policy | Network/auth/topology | Write directly to replica |
| `CLUSTERDOWN` | `cluster_state:fail` | Slot coverage, FAIL, majority | Force slot ownership blindly |
| Client `WRONGPASS` | App logs / `ACL LOG` | Secret rollout, ACL user | Print passwords into logs |
| Client `READONLY` after failover | `ROLE` shows replica | Stale primary endpoint | Enable writes on replica |
| Container `OOMKilled` | Kubernetes/OS event | RSS/CoW/cgroup limit | Only raise `maxmemory` |
| Redis reboots repeatedly | `CrashLoopBackOff`, startup logs | Overly tight probes, slow data load | Restart endlessly without reading logs |

### 22.1. Same Error Message, Different Root Cause by Context

`Permission denied` opening an ACL file is completely different from `Permission denied` creating a temporary RDB file. Always capture **path, operation, and phase** during investigation rather than just grepping for "permission."

### 22.2. Log Severity Is Not Automatically Incident Priority

A memory overcommit warning has long-term implications without immediately taking down service; conversely, client-side `WRONGPASS` can block 100% of traffic even while server logs remain quiet.

Alerting must reflect **service impact, rate, and environment conditions**, not simply matching every log line containing `#`.

## 23. Building a Verifiable Incident Timeline

Do not cut 3 lines from a Redis log and declare a root cause. Assemble a timeline backed by evidence from multiple components.

Simulated example:

| Time | Source | Event | Valid Conclusion |
| --- | --- | --- | --- |
| 09:00:00 | Deployment | Config revision B rolled out to pod | Change occurred right before failure |
| 09:00:02 | Kubernetes | Redis container starts | Process created |
| 09:00:03 | Redis stderr | Error loading ACL file | Redis may abort before ready |
| 09:00:03 | Kubernetes | Container exit code != 0 | Startup failed |
| 09:00:05 | Application | `Connection refused` | Clients cannot use endpoint |
| 09:00:15 | Kubernetes | Restart #2, same error | Crash loop |
| 09:10:00 | Deployment | Approved config rollback | Mitigates risk if B caused failure |
| 09:10:05 | Redis | `Ready to accept connections` | Process started |
| 09:10:06 | Health | `PING`/`INFO` and key contract checks OK | Further recovery evidence |

### 23.1. Useful Correlation Identifiers

In unified telemetry:
- `service` and `environment`.
- Redis node ID / hostname / port.
- Pod UID / container ID.
- Process `run_id`, PID.
- Deployment / config / image version.
- Event timestamp and time zone.
- Redis role and topology epoch (if Cluster).
- Non-PII trace/request IDs.
- Redacted error class/message.

Redis server logs do not carry per-request trace IDs by default, so correlate **by time, node, and context** rather than fabricating span IDs Redis never emitted.

### 23.2. Defining "Root Cause" Precisely

If the application gets `Connection refused` because a pod is not ready:
- **Symptom:** Java connection failures.
- **Proximate cause:** Redis process did not open its listening socket.
- **Root cause:** Newly mounted ACL file had incorrect permissions.
- **Contributing factor:** Deployment lacked startup testing under production UID/GID.
- **Action items:** Fix secret mount permissions, validate config, add pre-deploy checks and alerts.

Using these levels prevents vague postmortems that conclude simply "Redis crashed."

## 24. Minimum Evidence Collection for an Incident

Required evidence differs depending on whether Redis is currently running.

### 24.1. When Redis Is Running

```redis
PING
INFO server
INFO persistence
INFO replication
INFO clients
INFO memory
INFO stats
CONFIG GET loglevel
CONFIG GET logfile
CONFIG GET appendonly
CONFIG GET dir
CONFIG GET save
ROLE
```

**Run only what user/ACL permissions allow**; do not give every service admin rights. Not every health check needs all commands—gather what fits the incident.

If Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
```

If Sentinel:

```redis
SENTINEL MASTER mymaster
SENTINEL CKQUORUM mymaster
```

### 24.2. When Redis Is Not Running

Do not run `CONFIG GET`/`INFO` and report "no data"; gather:
- stdout/stderr logs from the failed launch.
- systemd journal or container `--previous` logs.
- Exit code / OOM kill reason.
- `ExecStart` / container args + config revision.
- Permissions and mounts for config, ACL, TLS, logs, and RDB/AOF files.
- OS/kernel events, disk space, and memory stats.
- Redis binary/image version.

### 24.3. Do Not Use MONITOR as a Startup Debugger

`MONITOR` requires Redis to be running and adds overhead while exposing command data. It cannot recover messages from a process that died before becoming ready.

Likewise, `SLOWLOG` measures command execution time, not config parsing or RDB loading logs.

## 25. Security and Reliability of Logs

Logs are sensitive operational data that can contain:
- Internal hostnames and IPs.
- Volume and certificate paths.
- Key/namespace names, tenants, or user IDs if logged by apps.
- ACL usernames.
- Database/endpoint names in errors.
- Restart and failover timing.
- Java stack traces containing full connection URIs (risking password leaks).

### 25.1. Safe Logging Policy

- Segregate logs by environment/service/team with least-privilege read access.
- Mask/redact credentials and tokens before shipping to collectors.
- Restrict access to pod shells, journals, and log platforms.
- Enable TLS between log collectors and backends.
- Enforce retention/rotation policies rather than keeping logs forever "just in case."
- Audit access/exports of logs containing sensitive metadata.
- Never write raw Redis command arguments into Redis server logs.

### 25.2. Diagnostic Artifacts That Can Leak Data

Never attach to public tickets:
- Raw `MONITOR` output with full commands.
- Unredacted `ACL LIST`.
- Full container environment variables.
- Redis config files containing passwords or secrets.
- Redis key names containing session tokens or emails.
- Production coredumps, heap dumps, or RDB/AOF files.

Enforce separate authorization workflows for forensic artifacts.

### 25.3. Log Injection and Untrusted Input

Applications may log user-supplied values; writing raw input into unstructured logs allows newlines or control characters to forge or corrupt log lines.

Prefer structured logging, escape untrusted fields, and never inject raw payloads unvalidated into message strings.

### 25.4. Logs Are Not Backups

Server logs can show a save succeeded, yet:
- Do not prove the backup was copied off-host.
- Do not prove the backup is restorable.
- Do not hold the actual recoverable data.
- Do not guarantee every write was fsynced before client ACK.

Verify durability through restore tests and persistence metrics, not just a `DB saved on disk` log line.

## 26. Designing Alerts: Beyond Grepping for ERROR

An actionable alert must provide **context and next steps**.

| Alert | Suggested Signal | Meaning | Response |
| --- | --- | --- | --- |
| Redis startup failed | Container exit + no ready event | Process not serving | Collect previous logs, config, volume state |
| `CrashLoopBackOff` | Restart count rising + startup errors | Service crashing repeatedly | Stop blind restart loops, find root cause |
| Unexpected restart | Uptime drop / `run_id` change unscheduled | Process lost, cold cache | Correlate OOM, deploys, exit codes |
| RDB save failed | Log + `rdb_last_bgsave_status:err` | Snapshot not durable | Inspect disk/fork/permissions |
| AOF write error | Log + `aof_last_write_status:err` | AOF protection impaired | Check I/O/fsync, data at risk |
| ACL failures spike | `ACL LOG` / Java `WRONGPASS` | Secret rollout / attack / misconfig | Check identity and source |
| Replication link down | Log + `INFO replication` | Replica lag / HA degraded | Investigate network/auth/sync |
| Cluster state fail | `cluster_state:fail` + client `CLUSTERDOWN` | Slot/quorum failure | `CLUSTER INFO`/`NODES`, safe runbook |
| Sentinel failover | `+switch-master` + role change | Primary changed | Verify client discovery and data |
| Disk near full | OS metrics, RDB/AOF/log | Risk of persistence failure | Controlled capacity/rotation action |
| TLS cert expiry | Cert telemetry, handshake errors | Clients unable to connect | Renew and roll out before expiry |
| High log volume | Bytes/s spike, disk quota | Potential log storm | Adjust level/sampling safely |

### 26.1. A Single Log Event Is Not Always an Incident

For instance, a single `BGSAVE` success is routine, not pager-worthy. A single replica full sync after an approved deploy may be normal, whereas 100 full syncs per hour is abnormal.

Alerts should evaluate:
- Rate/count within a time window.
- Impact on requests and SLOs.
- Corroborating metric states.
- Config/deploy revisions.
- Whether transient retries recovered.
- Number of affected primaries/replicas.

### 26.2. When the Server Dies Before Ready, Missing Metrics Are a Signal

If Redis fails to start, metric exporters cannot scrape it. Never rely solely on alerts like `rdb_last_bgsave_status:err`; also monitor:
- `up` / scrape success.
- Process/container exits and restarts.
- "No data" detectors aware of maintenance windows.
- Central logs and control-plane events.

### 26.3. Alerts Must Never Contain Passwords

An alert payload should look like:

```text
service=checkout
redis_node=redis-prod-02
error_class=WRONGPASS
count_last_5m=120
deployment_revision=abc123
action=verify_acl_secret_and_rollout
```

Never include `redis://user:real-password@redis-prod-02:6379` in email or Slack alerts.

## 27. Java/Jedis: Health Probes Can Confirm Restarts

When Redis is running, a Java program can collect `INFO server` and `INFO persistence` to complement logs.

Example using Jedis against a lab Redis **without auth/TLS**. In production, configure credentials, TLS, timeouts, and pooling per project standards.

```java
import java.util.HashMap;
import java.util.Map;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisConnectionException;
import redis.clients.jedis.exceptions.JedisDataException;

public final class RedisStartupObservabilityProbe {
    private static Map<String, String> parseInfo(String raw) {
        Map<String, String> info = new HashMap<>();
        for (String line : raw.split("\\r?\\n")) {
            if (line.isBlank() || line.charAt(0) == '#') {
                continue;
            }
            int idx = line.indexOf(':');
            if (idx > 0) {
                info.put(line.substring(0, idx),
                    line.substring(idx + 1));
            }
        }
        return info;
    }

    public static void main(String[] args) {
        try (Jedis redis = new Jedis("127.0.0.1", 6379)) {
            String ping = redis.ping();

            Map<String, String> server =
                parseInfo(redis.info("server"));
            Map<String, String> persistence =
                parseInfo(redis.info("persistence"));
            Map<String, String> repl =
                parseInfo(redis.info("replication"));

            System.out.println("ping=" + ping);
            System.out.println("redis_version=" +
                server.getOrDefault("redis_version", "unknown"));
            System.out.println("redis_mode=" +
                server.getOrDefault("redis_mode", "unknown"));
            System.out.println("run_id=" +
                server.getOrDefault("run_id", "unknown"));
            System.out.println("uptime=" +
                server.getOrDefault("uptime_in_seconds", "unknown"));
            System.out.println("role=" +
                repl.getOrDefault("role", "unknown"));
            System.out.println("rdb_status=" +
                persistence.getOrDefault(
                    "rdb_last_bgsave_status", "unknown"));
            System.out.println("aof_status=" +
                persistence.getOrDefault(
                    "aof_last_write_status", "unknown"));

        } catch (JedisConnectionException e) {
            // Redis may not have started yet; not an empty INFO result.
            System.err.println(
                "redis_unreachable; inspect service/container startup logs");
        } catch (JedisDataException e) {
            // Redis replied with a command/auth/ACL error.
            System.err.println(
                "redis_command_rejected; verify ACL and server state");
        }
    }
}
```

### 27.1. Why Not Print the Raw Exception Message?

Some exceptions or connection URLs can contain hosts, usernames, or sensitive details depending on client configuration. The example prints **generic error labels**; production should use masked structured logging with controlled request IDs and endpoints.

### 27.2. Probes Cannot Replace Platform Logs When Redis Is Down

If Redis aborts before opening its socket:
- `JedisConnectionException` only tells you Redis is unreachable.
- Java **does not receive** config-parse or AOF-loading logs.
- You must inspect systemd/Docker/Kubernetes logs on the server side.

Never turn a connection error into "Redis OK, no metrics available."

### 27.3. Compare run_id Across Multiple Samples

A `run_id` is only meaningful when compared against previous samples from the **same node/instance identity**. If traffic is load-balanced across two different Redis nodes, a changing `run_id` does not necessarily mean a restart—it may just be a different backend.

### 27.4. Probing on Every Request Is Unnecessary

Collect metrics periodically via an exporter/agent rather than running three `INFO` commands on every HTTP request. Raising probe frequency during incidents must balance Redis overhead against diagnostic value.

## 28. Java: Classifying Client Errors to Correlate with Server Logs

A service should distinguish:
- **Connection error:** Redis endpoint unreachable or network/TLS failure.
- **Authentication/ACL error:** Redis rejected credentials or permissions.
- **Read-only replica:** After failover, client wrote to the wrong node.
- **Cluster routing error:** `MOVED`, `ASK`, `CLUSTERDOWN`.
- **Persistence policy error:** `MISCONF` or OOM.
- **Write timeout:** outcome is **unknown**.

Policy pseudocode example (**not directly compilable Jedis code**):

```java
Result performWriteWithPolicy(Request request) {
    try {
        return redisClusterAwareClient.write(request);
    } catch (RedisAuthRejected error) {
        alert("redis_auth_error");
        throw new DependencyMisconfigured(error);
    } catch (RedisReadOnly error) {
        redisClusterAwareClient.refreshTopology();
        throw new RetryRequiresIdempotency(error);
    } catch (RedisClusterDown error) {
        alert("redis_cluster_down");
        throw new DependencyUnavailable(error);
    } catch (RedisTimeoutAfterSend error) {
        // Redis may have processed the write while the response was lost.
        return reconcileWithDurableRequestId(request);
    }
}
```

Notes:
- These exception classes have **descriptive placeholder names**, not actual types from a specific Jedis version.
- If `INCR` already executed before a client timeout, retrying blindly can increment twice.
- For payments or inventory, keep the source of truth and idempotency outside Redis when strict durability is required.
- Correlate the client exception window with Redis startup/role/persistence logs before concluding root cause.

## 29. Lab A — Reading Logs and Inspecting Normal Redis State

Run on an existing lab Redis without modifying configuration:

```redis
PING
INFO server
INFO persistence
INFO replication
CONFIG GET loglevel
CONFIG GET logfile
CONFIG GET daemonize
CONFIG GET supervised
CONFIG GET save
CONFIG GET appendonly
```

Answer:

1. Which version and mode does Redis report?
2. What are `run_id` and `uptime_in_seconds`?
3. What is the current `loglevel`?
4. Are logs expected to go to a file, stdout, or syslog?
5. Is `daemonize` appropriate for container/systemd execution?
6. Which persistence modes (RDB/AOF) are enabled?
7. Do server logs show startup/ready messages from the same run?
8. If logs are missing, did you verify the actual configured sink?
9. If the node is a replica, is `master_link_status:up`?
10. If Redis Cluster, is `cluster_state` `ok`?

Do not alter configuration just to answer these questions.

## 30. Lab B — Analyzing Three Simulated Log Excerpts

### 30.1. Case 1: Config Error Preventing Redis from Starting

```text
08:00:01 Service redis-server: starting
08:00:01 *** FATAL CONFIG FILE ERROR ***
08:00:01 Bad directive or wrong number of arguments
08:00:01 service exited with code 1
08:00:04 Java: Connection refused 127.0.0.1:6379
```

Determine:
- Did Redis fail before or after serving connections?
- Can you call `INFO server`?
- Which config revision and exact line should you inspect?
- Why will tuning the Java connection pool not fix the root cause?
- Should you roll back or fix the syntax for the running binary version?

### 30.2. Case 2: Redis Starts but BGSAVE Fails

```text
08:00:00 Ready to accept connections
08:10:00 Background saving started
08:10:03 Failed opening temp RDB: Permission denied
08:10:03 Background saving terminated with error
08:10:05 Java SET -> MISCONF
```

Determine:
- Why can `PING` still succeed?
- Is the permission error on the log file or the RDB directory?
- Which `INFO persistence` fields should you inspect?
- Should you disable `stop-writes-on-bgsave-error`?
- When can you confirm persistence has recovered?

### 30.3. Case 3: Redis Runs While Clients Fail TLS/Auth

```text
08:00:00 Ready to accept connections
08:00:02 App A: TLS handshake error
08:00:02 App B: WRONGPASS
08:00:02 App C: PONG
```

Determine:
- Is Redis actually ready?
- Which app is using the right protocol, certificate, and credentials?
- Are these client errors caused by a Redis server crash?
- What information must be redacted before sending logs to another team?
- Why does one app receiving `PONG` not prove all apps authenticate correctly?

## 31. Lab C — Designing a Safe Redis Startup Test

This exercise **does not require breaking a real system**. You can analyze on paper or use a dedicated Redis testbed with no production data.

### 31.1. Preparing the Lab

Use a Redis test instance with:
- A port that does not conflict with any running Redis.
- An independent config file.
- Separate persistence/log directories, user, and permissions.
- Reproducible demo data.
- Capture of stdout/stderr and exit codes.
- Clear teardown responsibility by the operator.

Example dedicated config:

```conf
port 6389
bind 127.0.0.1
daemonize no
loglevel notice
logfile ""
save ""
appendonly no
```

This is an **ephemeral cache lab config** intentionally disabling RDB/AOF to avoid touching real data. Never use this config for Redis holding irreplaceable state.

### 31.2. Verifying a Clean Startup

Only in the lab after verifying port and config:

```bash
redis-server /path/to/redis-lab.conf
```

In another terminal:

```bash
redis-cli -h 127.0.0.1 -p 6389 PING
redis-cli -h 127.0.0.1 -p 6389 INFO server
```

Expected:
- Redis emits startup and ready events to stdout.
- `PING` returns `PONG`.
- `INFO server` includes `redis_version`, `run_id`, and `uptime_in_seconds`.
- Logs show no bind, config, or persistence errors.

### 31.3. Config Error Lab on a Copy

To demonstrate parser failure:
1. **Copy** the isolated lab config file.
2. Replace one directive with an invalid name in **the copy**, never modifying a live config.
3. Launch a lab Redis process using that copy on an unused port.
4. Read the fatal message, offending directive/line, and exit code.
5. Restore or clean up the lab according to procedure.
6. Never carry the broken config into production deployment sources.

**Takeaway:** startup logs from a process that never became ready can be the only evidence pinpointing the invalid config line.

### 31.4. Never Simulate Disk Errors by Filling a Real Disk

To study `No space left on device` errors, use **simulated log samples** or an authorized fault-injection sandbox—never write unbounded files onto a volume shared with Redis or the OS.

## 32. Lab D — Reading Restart Events and Separating Ready from Healthy

Consider this timeline:

```text
09:00:00 Pod created
09:00:01 Redis loading AOF
09:00:10 Redis loading AOF
09:00:20 Kubernetes readiness failed
09:00:25 Redis loading AOF
09:00:40 Redis ready to accept connections
09:00:42 INFO server: uptime_in_seconds=42
09:00:45 Java GET success
```

Answer:

1. Did Redis necessarily crash before `09:00:40`?
2. When readiness failed, should you automatically raise Redis `maxmemory`?
3. If the liveness probe killed Redis at `09:00:20`, what would happen?
4. How should you measure AOF/RDB load time and size the startup probe?
5. After `ready`, do you still need to check replica/Cluster/persistence/namespace state?

**Guidance:** Redis may simply be performing a legitimate long dataset load. A readiness failure **does not equal a process crash**. Startup probes and load-time budgets must match real dataset size and SLAs.

## 33. Lab E — Classifying Errors from Three Observation Sources

Simulated table:

| Source | Evidence |
| --- | --- |
| Java application | `READONLY You can't write against a read only replica` |
| Sentinel log | `+switch-master mymaster old-ip old-port new-ip new-port` |
| Redis node | `ROLE` returns `slave` on the old endpoint |

### 33.1. Reasoning

- The old Redis endpoint **did not necessarily crash**.
- Sentinel updated the primary assignment.
- The Java app still held a connection/endpoint from before failover.
- Sending `SET` to the replica was rejected with `READONLY`.
- Refresh Sentinel discovery or upgrade/fix the pooling client version.

### 33.2. What Not to Do

Do not set `replica-read-only no` just to accept writes on the old node. Such writes do not replicate up to the new primary and can be overwritten during resync.

### 33.3. Operational Conclusion

Combine **Sentinel logs + `ROLE` + Java errors** to identify a routing issue rather than misreading `READONLY` as a startup config error.

## 34. Managing Log Rotation, Retention, and Centralized Storage

Even a crucial log line loses value if rotated away or lost with a deleted pod before an incident is analyzed.

### 34.1. Defining a Log Policy

A production Redis setup should define:
- Sink: stdout/journal/syslog/file.
- Collector owner and centralized storage target.
- Hot/cold log retention periods.
- Disk quotas/local retention so logs never starve RDB/AOF volumes.
- Sampling rates for high-frequency messages.
- Access controls, audit trails, and encryption at rest/in transit.
- How to retrieve logs from **previous containers**/processes after restarts.
- Clock sync and `service`/`environment`/`role` labels.

### 34.2. File-Based Rotation Has Specific Risks

If Redis logs to a file, rotation must align with how the server reopens file handles for your version and OS.

Approaches using copy/truncate or reopen/restart carry trade-offs:
- Losing lines written mid-rotation.
- High disk I/O copying large log files.
- Redis holding an open file descriptor to an unlinked file.
- Disk exhaustion if rotation misbehaves.

**Never copy-paste a logrotate config into production** without testing Redis's behavior and your organization's zero-loss logging requirements.

### 34.3. Collectors Must Not Crash Redis

If a log agent consumes excessive CPU/I/O:
- Enforce resource limits on the agent.
- Use asynchronous ingestion and bounded buffers.
- Degrade gracefully if the log backend is unavailable.
- Never perform synchronous remote logging in the execution path of Redis commands.
- Prevent debug log storms from creating disk pressure on persistence volumes.

### 34.4. Logs Cannot Guarantee Capturing Every Event

If the process receives `SIGKILL` or an immediate OOM kill, Redis may **not have time to emit a shutdown log**. Absence of a shutdown line does not prove no crash occurred; check kernel/container exit and OOM events.

## 35. Comprehensive Runbook: Redis Fails to Start After Deployment

### Step 1 — Stop Actions That Destroy Evidence

Do not:
- Delete AOF/RDB/manifest files to "fix startup."
- Recreate PVCs without preserving critical data.
- Restart in an endless loop without reading previous logs.
- Lower ACL/TLS/protected-mode protections for temporary access.
- Modify config files across all nodes simultaneously.

If transactional state is involved, verify snapshots, backups, replicas, and data-loss risks before any destructive action.

### Step 2 — Check Whether the Process Is Running

Inspect:
- systemd unit status and exit code.
- Docker container restart count.
- Kubernetes pod events / `CrashLoopBackOff` / `OOMKilled`.
- Whether Redis data/log processes are alive.
- Rollout timestamp and image tag/digest.

If Redis never ran (image pull failure or unmounted PVC), troubleshoot infrastructure rather than hunting nonexistent Redis logs.

### Step 3 — Read **Logs Right Before Exit**

- systemd: `journalctl` for the exact unit and boot.
- Docker: `docker logs` for the exact container instance.
- Kubernetes: `kubectl logs --previous` and `kubectl describe pod`.
- File logs: verify exact `logfile`, volume mount, and read permissions.

Capture enough lines **before and after the fatal message** to retain parser/I/O context.

### Step 4 — Classify the Failing Phase

```text
Redis not ready
    |
    +-- Failed config parsing -> offending option / value / include
    |
    +-- Failed bind / listen  -> port / IP / socket / TLS
    |
    +-- Failed loading ACL/TLS -> file / permissions / format / secret
    |
    +-- Failed loading RDB/AOF -> file health / format / manifest / version
    |
    +-- Failed resources      -> OOM / cgroup / disk / process limits
    |
    +-- Redis ready           -> check client / protected mode /
                                 Cluster / Sentinel / replication
```

### Step 5 — Verify Source Configuration and Permissions

- Exact `ExecStart` / container `command` / `args`?
- Right `redis.conf` and `include` files?
- Directives compatible with the Redis version?
- ACL/TLS/volume files present and readable?
- Port and `bind` valid inside the network namespace?
- Recent secret rotation or container UID/GID change?
- Sufficient disk quota for RDB/AOF/logs?

Do not merely update an environment variable without verifying whether the service manager passes it to Redis.

### Step 6 — Recover Using an Approved Plan

Depending on root cause:
- Roll back configuration or release.
- Fix file permissions or mounts.
- Correct port or port mappings after confirming ownership.
- Update TLS certificates and Java truststores.
- Restore persistence files from verified backups.
- Tune startup probes when Redis must load large datasets.
- Fix Sentinel/Cluster client routing after failover.

These are **operational remediation steps**, not actions to auto-trigger from a health probe.

### Step 7 — Verify Both Server and Data

Once Redis is up, verify:

```redis
PING
INFO server
INFO persistence
INFO replication
ROLE
```

If Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
```

If Sentinel:

```redis
SENTINEL MASTER mymaster
```

Also verify:
- Valid test keys/namespaces.
- Healthy RDB/AOF state (if enabled).
- Java clients connecting, reading, and writing to the right role with TLS/ACLs.
- Key counts and dataset state after reload match expectations.
- No ongoing restart loops or elevated error rates.
- Operations with `UNKNOWN` outcomes reconciled by request ID.

### Step 8 — Complete the Postmortem

Document:
- Root cause and contributing factors.
- Timeline and redacted evidence.
- Why pre-deploy checks missed the issue.
- Detection time and recovery time.
- Whether data was lost or stale.
- Preventive actions: config compatibility tests, ACL/TLS mount checks, PV checks, probe tuning, log collection.
- Owners and due dates.

## 36. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| `PING=PONG` means Redis never had an error | Misses brief restarts | Check uptime, `run_id`, container events |
| Redis server logs record every `GET`/`SET` | Hunts for missing commands and misdiagnoses | Server log differs from `MONITOR`/`SLOWLOG` |
| Redis AOF is an operational log file | Reads the wrong source | AOF is persistence data |
| No errors in journal means Redis has no errors | Misses logs written to `logfile` or another stdout | Check log sink and `ExecStart` |
| `logfile ""` is always visible in `docker logs` | `daemonize` can discard stdout | Use foreground mode and runtime collector |
| `debug` speeds up every investigation | Adds overhead, fills disk, leaks data | Use temporarily with tight scope |
| No errors at `notice` means the server is healthy | Client auth failures occur elsewhere | Cross-check `ACL LOG` and app metrics |
| Redis "initialized" means dataset is loaded | Sends traffic too early | Watch load completion and readiness |
| `Ready to accept connections` means Cluster is healthy | Cluster can still be failing | Check `CLUSTER INFO`/`NODES` |
| Readiness failure means process crashed | Causes restart loops on slow loads | Distinguish startup, readiness, and liveness |
| If Redis won't start, run `CONFIG GET` | No socket exists to query | Read journal or container startup stderr |
| The `redis.conf` I edited is always the one used | `ExecStart`, overrides, or `include` may differ | Verify active config source |
| `CONFIG SET` persists across restarts | Config drifts on redeploy | Update authoritative config source |
| `Permission denied` always means AOF | Could be logfile, ACL, TLS, or RDB | Check exact operation and path |
| Disk full is a client error | Misses storage root cause | Correlate logs, OS disk, `INFO persistence` |
| `BGSAVE` started means snapshot is saved | Misreports durability | Wait for completion status |
| AOF loaded with truncation means no data loss | Trailing writes may be lost | Reconcile business data |
| Deleting AOF to start Redis is a safe fix | Destroys recovery data | Preserve files and restore from backup |
| `READONLY` is a startup error | Client is writing to a replica | Check `ROLE` and Sentinel discovery |
| `MOVED` is a Redis config syntax error | Edits wrong server settings | Cluster client routing redirect |
| `OOMKilled` always appears verbatim in Redis logs | Process is killed abruptly | Inspect platform and kernel events |
| `ACL LOG` logs every successful auth | Misjudges audit coverage | `ACL LOG` focuses on ACL violations/events |
| Pasting raw Redis URIs from exceptions into tickets | Leaks credentials | Redact first |
| Alerting on keyword "error" is enough | Causes noise and misses absent metrics | Combine state, counters, and SLOs |
| One `+switch-master` line means apps reconnected | Apps may keep hitting old primary | Monitor roles and Java errors |
| Current container logs suffice for prior crashes | Loses previous incarnation context | Use central logs / `--previous` |
| A restart can never lose data | Ignores AOF/RDB/replication gaps | Check persistence and reconcile |

## 37. Production Checklist for Redis Logging and Startup

1. **Log sink known?** Does Redis log to file, stdout, syslog, journal, or collector?
2. **Exact `ExecStart`/command known?** Which config file, flags, and overrides are active?
3. **Log level defined?** Baseline `notice`/`warning` as needed, never unbounded `debug`.
4. **Correct `daemonize`/`supervised` for deployment?** Foreground for containers where appropriate.
5. **Collector captures pre-ready startup failures?**
6. **Collector retains previous container/process logs?**
7. **Standardized timestamps and synchronized clocks?**
8. **Redis node/role/`run_id`/pod UID included in context?**
9. **Can distinguish start, restart, failover, and reconnect?**
10. **Alert exists when Redis never becomes ready?**
11. **Startup probe sized for large RDB/AOF loads?**
12. **RDB/AOF status and disk/fork/fsync errors monitored?**
13. **Disk capacity measured for both logs and persistence?**
14. **Log rotation/retention tested against server behavior?**
15. **Field allowlists and credential redaction enforced?**
16. **ACL files, TLS certs/private keys, and log artifacts protected?**
17. **Config syntax tested against the exact Redis version pre-deploy?**
18. **`include`/override/ConfigMap/Secret mounts verified?**
19. **Previous journal/logs checked during `CrashLoopBackOff`?**
20. **Bind/port/TLS/ACL/persistence classified before editing?**
21. **`INFO server` and process identity verified after recovery?**
22. **`INFO replication` and roles verified after failover?**
23. **`CLUSTER INFO` checked for Redis Cluster?**
24. **Sentinel events monitored when using Sentinel?**
25. **Client errors separated from server startup errors?**
26. **Idempotency/reconciliation in place for timed-out writes?**
27. **Backups/restore tested before touching corrupted AOF/RDB?**
28. **Logs and AOF separated in retention, permissions, and disk usage?**
29. **Recovery and deployment rollback runbooks documented?**
30. **Postmortems and preventive action items tracked?**

## 38. Self-Assessment Questions

1. How does the Redis server log differ from the Redis AOF?
2. Does `SLOWLOG GET` record every `GET`/`SET`?
3. What does `logfile ""` mean in foreground Redis?
4. Why can `daemonize yes` combined with stdout make logs hard to find?
5. What are the costs of Redis `loglevel debug`?
6. Does seeing `Ready to accept connections` prove a Cluster is healthy?
7. When Redis aborts due to config syntax, can you query `CONFIG GET`?
8. How does `INFO server` `run_id` help detect restarts?
9. Why does `PID=1` inside a container not prove the process never restarted?
10. Does `journalctl -u` always contain logs when Redis writes to its own `logfile`?
11. During `CrashLoopBackOff`, how does `kubectl logs --previous` help?
12. If Redis is stuck in `ImagePullBackOff`, do Redis startup logs exist?
13. How does `Address already in use` differ from `Connection refused`?
14. Should you immediately disable protected mode so Java can connect remotely?
15. Where do `WRONGPASS` and `NOPERM` show up in the observability pipeline?
16. How do RDB startup logs differ from AOF startup logs?
17. Does `BGSAVE` starting successfully mean the snapshot is finished?
18. Which `INFO persistence` fields should you compare against a `MISCONF` error?
19. If Redis truncates the AOF tail on load, is data reconciliation needed?
20. Why can `CONFIG SET` changes disappear after a pod restart?
21. When a node becomes `ROLE=slave` after Sentinel failover, what happens if an app writes to it?
22. Is a single Redis warning log line enough to declare a P1 incident?
23. If the host OOM-kills Redis, why might there be no shutdown log?
24. What details must log collectors redact?
25. Describe an 8-step workflow to investigate a Redis startup failure on Kubernetes.

## 39. Official References

- Redis — [Configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/): configuring Redis server, runtime values, and config updates.
- Redis — [redis.conf in source](https://github.com/redis/redis/blob/unstable/redis.conf): `loglevel`, `logfile`, `daemonize`, `supervised`, syslog, and persistence options. **Always match your running tag/version** rather than taking `unstable` as production defaults.
- Redis — [CONFIG GET](https://redis.io/docs/latest/commands/config-get/), [CONFIG SET](https://redis.io/docs/latest/commands/config-set/), and [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/): inspecting, modifying, and persisting runtime config.
- Redis — [INFO](https://redis.io/docs/latest/commands/info/): `server`, `persistence`, `replication`, `clients`, and `stats`.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF, startup loading, AOF tail truncation, and rewrites.
- Redis — [MISCONF error](https://redis.io/docs/latest/develop/reference/errors/common/misconf/): classifying snapshot/AOF errors and disk/permission/fork causes.
- Redis — [ACL LOG](https://redis.io/docs/latest/commands/acl-log/): ACL and authentication violation events.
- Redis — [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/): Redis-recorded command execution durations.
- Redis — [MONITOR](https://redis.io/docs/latest/commands/monitor/): real-time command stream observation and overhead/security warnings.
- Redis — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): monitoring state and failover events.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): cluster state, failure detection, and topology updates.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): connecting and handling Redis in Java.
- Kubernetes — [Debug running pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl describe`, events, and troubleshooting.
- Kubernetes — [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/): reading current and prior container logs via `--previous`.
- systemd — [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): filtering logs by unit, boot, and time.

**Conclusion:** Redis server logs are your most essential tool when the server **has not yet started far enough to serve `INFO`**; once ready, combining server logs with metrics, topology, `ACL LOG`, and Java errors enables thorough diagnosis. Always verify **the right sink, the right run, and the right phase**, distinguishing config/ACL/TLS/port failures from RDB/AOF loading errors and runtime issues. A `Ready to accept connections` line does not guarantee data, replication, or Cluster safety; a `PONG` after a restart does not erase prior errors. A reliable workflow always **collects evidence -> classifies -> applies controlled fixes -> verifies both readiness and data -> reconciles business impact**, while protecting secrets and bounding logging costs.
