# Data Directory, Log Files, and Operating System Permissions

## 1. Why Paths and OS Permissions Determine Redis Stability

Redis is a key–value data store that normally processes data in memory, yet **still must interact with the filesystem** to write RDB snapshots, store AOF files, read configuration, and write logs. In real deployments, many incidents that look like data errors stem from Redis lacking permission to create files, a full disk, a read-only mounted directory, or the process writing data to a different path than expected.

In the *Installation and Configuration* section for Redis, three concepts must be kept distinct:

1. **Data directory:** where Redis writes durable data such as RDB and AOF per configuration.
2. **Logging destination:** either a specific log file or the process output stream collected by systemd/container runtime.
3. **Operating system permissions:** determine whether the Redis process may read configs, traverse directories, create/rename/delete files, and write logs.

Redis can respond to `PING` successfully yet **fail to write snapshots**; it can also serve cache normally yet lose expected data after a restart. Therefore, checking whether Redis is "running" and checking whether it is "persisting to the right place with the right permissions" are two separate tasks.

### Learning Outcomes After This Lesson

- Identify the actual data and log paths of a Redis instance.
- Explain the roles of `dir`, `dbfilename`, `appendonly`, `appendfilename`, `appenddirname`, and `logfile`.
- Organize least-privilege permissions for the service account running Redis on Linux/systemd or in a container.
- Read signs of permission errors, disk-space errors, and mount errors; verify that Redis can actually create persistent files.
- Understand constraints around changing paths, backups, log rotation, and running multiple instances.

## 2. Distinguishing Paths Used by Redis

A deployment layout on Linux might look like this:

~~~text
/etc/redis/
  redis.conf                   # Configuration file (where Redis options live)

/var/lib/redis/                # Example data directory: dir
  dump.rdb                     # RDB if snapshot saving is configured
  appendonlydir/               # Redis 7+ example when multi-part AOF is enabled
    appendonly.aof.manifest
    ...                        # Base/incremental AOF files

/var/log/redis/                # Needed only if logging to a file
  redis-server.log
~~~

This is an **illustrative layout**, not the default path across all installations. OS packages, Docker images, cloud providers, and Redis versions may use different paths.

| Component | Role | Common Paths | Related Options |
|---|---|---|---|
| Configuration file | Stores options read when Redis starts | `/etc/redis/redis.conf` | Path passed to `redis-server` |
| Data directory | Base directory where Redis stores RDB/AOF | `/var/lib/redis` or `/data` | `dir` |
| Snapshot file | Point-in-time data snapshot | `dump.rdb` inside `dir` | `dbfilename`, `save` rules |
| AOF data | Log of write operations for recovery | AOF file(s)/folder under `dir` | `appendonly`, `appendfilename`, `appenddirname` |
| Operational log file | Startup notices, warnings, errors | `/var/log/redis/redis-server.log` if configured | `logfile`, `loglevel` |
| OS-collected logs | stdout/stderr or syslog depending on deployment | systemd journal or Docker logging | `logfile ""`, service settings |

Two kinds of "logs" are very easy to confuse:

- **AOF (Append Only File)** is data used for **recovering Redis state**. Never use AOF as an operational log.
- **Logfile** contains **diagnostic messages from Redis**. Never use operational logs to recover key–value data.

RDB/AOF and operational logs have separate goals, retention policies, access permissions, and backup methods.

## 3. `dir` and `dbfilename`: Where Does Redis Write RDB?

Example in `redis.conf`:

~~~conf
dir /var/lib/redis
dbfilename dump.rdb
~~~

With these two settings, the expected snapshot file is:

~~~text
/var/lib/redis/dump.rdb
~~~

`dir` sets the **working directory for Redis persistence**. `dbfilename` sets the RDB filename, not a directory name. Thus you must check **both** values together to know where the snapshot lives.

Key points to remember:

- Redis only creates an RDB file when snapshot mechanisms trigger: via `save` rules, when an administrator runs `BGSAVE`/`SAVE`, or in other persistence-management events.
- Having the right `dir` **does not mean** Redis has an up-to-date RDB; verify the save status and timestamp of the last successful snapshot.
- Redis typically needs **write permission on the directory**, not just write permission on an existing `dump.rdb` file. Safe save procedures may create a temporary file and then rename it.
- Do not allow two uncoordinated Redis instances to write to the same directory with the same persistence filenames; this can cause data overwrites, errors, or corrupted recovery.

When launched manually, Redis is also affected by the process's working directory if relative paths are used. To avoid ambiguity about where data lives, specify an **absolute path** for `dir` in deployed environments.

## 4. `appendonly` and AOF Files

Redis can use AOF to record data-modifying operations for recovery. Example:

~~~conf
dir /var/lib/redis
appendonly yes
appendfilename appendonly.aof
appendfsync everysec
~~~

`appendonly yes` enables AOF. `appendfsync everysec` is a common balance between performance and crash data-loss window; it **does not strictly guarantee zero loss of the most recent writes**. Exact durability depends on configuration, operating system, storage, and failure scenario.

### Redis 7 and Later: Multi-Part AOF

With the multi-part AOF architecture, Redis uses base, incremental, and manifest files. The `appenddirname` option specifies the subdirectory holding them, for example:

~~~conf
dir /var/lib/redis
appendonly yes
appendfilename appendonly.aof
appenddirname appendonlydir
~~~

Illustrative diagram:

~~~text
/var/lib/redis/
  dump.rdb
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.<sequence>.base.rdb
    appendonly.aof.<sequence>.incr.aof
~~~

Actual filenames depend on version, rewrite cycles, and configuration. `<sequence>` in the diagram is an illustrative placeholder, **not a literal filename**. Older Redis versions may use a single AOF file and do not have `appenddirname`.

Do not manually delete "old" AOF files just because you see a new base file: the manifest and related AOF parts are managed by Redis to form a consistent recovery state. Changing the AOF path must also be paired with a data migration plan, version checks, and restore testing.

### Can AOF and RDB Coexist?

Yes. When both are enabled, Redis can maintain both RDB and AOF. Both consume disk space and have different recovery characteristics. At startup, in typical configurations with valid AOF enabled, Redis prioritizes AOF to recover data. Test recovery procedures for your **exact version and persistence policy**, rather than relying solely on files being present on disk.

## 5. `logfile`: Log File or stdout?

Redis supports writing operational messages to a file. Example:

~~~conf
logfile /var/log/redis/redis-server.log
loglevel notice
~~~

Redis must be able to create/open the log file, and the parent directory must allow write operations. Prefer an absolute path. `/var/log/redis` is **separate** from `dir`; setting `dir /var/lib/redis` does not move logs into `/var/lib/redis`.

Another option:

~~~conf
daemonize no
logfile ""
loglevel notice
~~~

`logfile ""` means Redis logs to **standard output**. With systemd configured to capture stdout/stderr, logs are usually viewed with `journalctl`. With Docker, logs are usually viewed via `docker logs`. If running Redis manually in the foreground, logs appear directly in the terminal. Exact collection depends on how Redis is launched.

Do not configure a dedicated log file and simultaneously expect to see all messages in `docker logs` or `journalctl`. Always know where the process's logs are actually being sent.

### Log Verbosity Levels

Redis supports `debug`, `verbose`, `notice`, and `warning`. `notice` is usually appropriate for baseline monitoring; raising to `verbose`/`debug` for diagnostics can generate large log volumes.

Redis operational logs can contain operational info, connection addresses, key names in some error messages, or other diagnostic data. Therefore, control **read permissions and retention**, and prevent logs from filling up the data partition.

### Log Rotation and Retention

- When using the systemd journal, configure retention/size limits in the journal configuration.
- When writing directly to a file, use a log rotation policy compatible with Redis and your distribution. Verify how the process reopens the file after rotation so Redis does not keep writing to a renamed file.
- Do not arbitrarily delete open files or truncate them as a routine log-management strategy. Doing so complicates diagnostics and may not immediately free disk space while the process holds the file descriptor.

## 6. Service Account and Least-Privilege Principle

On Linux, Redis should run under a **dedicated, non-privileged service account**, often named `redis`. However, the actual name depends on the installation; verify before granting permissions.

~~~bash
systemctl show redis-server -p User -p Group -p ExecStart
systemctl cat redis-server
~~~

This example uses a package with service `redis-server`; some systems use `redis` or another unit name. `User=`/`Group=` in the unit file indicates which identity the process executes under, though drop-in overrides must also be checked.

Do not run Redis as `root` just to avoid `Permission denied` errors. Running with excessive privileges allows a Redis security incident to affect a much larger portion of the filesystem than necessary.

### Read, Write, and Directory Traverse Permissions

A process needs different permissions for each target:

| Target | Permissions Redis Usually Needs | Reason |
|---|---|---|
| Configuration file | Read | Read startup options |
| Data directory | Traverse (`x`), create and delete files (`w` with `x`) | RDB, AOF, temp files, and renames |
| Existing RDB/AOF files | Read; plus permissions required for write/rewrite operations | Load data, append writes, recover |
| Log directory (if logging to file) | Traverse, create/open files for writing | Create and update log file |
| Log file | Write; admins/collectors need read per policy | Write operational messages |
| Parent directories in the path | At least traverse (`x`) | Permissions on a child folder fail if parent traversal is blocked |

For instance, `/var/lib/redis` owned by `redis:redis` with mode `0750` allows the owner to read, write, and traverse; the group to read/traverse; and others no access. Not every system needs group read permission: `0700` can be used when appropriate.

The config file may be owned by `root` while readable by the service group, e.g., `root:redis` with `0640`. In that case Redis cannot write directly to the config file; `CONFIG REWRITE` will fail. This is often intentional in environments managed via deployment tools.

**OS permissions do not replace Redis network access controls.** Redis still requires bind/network policies, authentication/ACLs, and TLS where appropriate. Conversely, enabling ACLs cannot fix an OS-level permission error preventing `dump.rdb` writes.

## 7. Example Directory Setup on Linux

Suppose the service genuinely runs as `redis:redis`, and you want data stored in `/var/lib/redis` and file logs in `/var/log/redis`.

First inspect the current state:

~~~bash
systemctl show redis-server -p User -p Group -p StateDirectory -p LogsDirectory
ls -ld /var/lib/redis /var/log/redis
namei -l /var/lib/redis
~~~

If the directories do not yet exist, you can create them illustratively with:

~~~bash
sudo install -d -o redis -g redis -m 0750 /var/lib/redis
sudo install -d -o redis -g redis -m 0750 /var/log/redis
~~~

If the distro already created the directories with different ownership, **check the service configuration before changing them**. Never run `chown -R` across an entire data tree without confirming which instance owns the files or whether production data is inside.

Test permissions as the service account itself:

~~~bash
sudo -u redis test -w /var/lib/redis && echo "Data directory writable"
sudo -u redis test -w /var/log/redis && echo "Log directory writable"
stat -c '%A %a %U:%G %n' /var/lib/redis /var/log/redis
~~~

`test -w` only checks permissions from the test process's perspective; it does not fully verify write capability under systemd sandboxing, SELinux/AppArmor, quotas, read-only mounts, or disk health. For real verification, also confirm Redis creates files and persists successfully.

**Never use `chmod 777`** as a "quick fix" for a permission error. That grants every user access to read and modify data, while the root cause may be the wrong account, wrong path, or a security policy.

### When Using systemd

Some Redis units are configured with file-restriction settings:

~~~bash
systemctl show redis-server -p ProtectSystem -p ReadWritePaths -p StateDirectory -p LogsDirectory -p WorkingDirectory
systemctl cat redis-server
~~~

Directives such as `ProtectSystem=`, `ReadWritePaths=`, `StateDirectory=`, and `LogsDirectory=` can restrict which paths the service may write to or let systemd manage directory creation. Therefore, moving `dir` from `/var/lib/redis` to `/srv/redis-data` may require adjusting **both the Redis config and the systemd unit/override**. Having correct `chmod` permissions while systemd still blocks writes is completely possible.

Do not edit package-managed units directly when a drop-in override or deployment definition is appropriate. After applying changes, verify Redis runs under the right unit, right account, and right paths.

## 8. Verifiable Redis Configuration Example

This is an **illustrative example for Redis 7+ on Linux using systemd collecting stdout logs**, not a file to copy blindly onto every machine:

~~~conf
# Storage paths:
dir /var/lib/redis
dbfilename dump.rdb

# Persistence: evaluate based on durability requirements:
appendonly yes
appendfilename appendonly.aof
appenddirname appendonlydir
appendfsync everysec

# Logs collected from stdout by systemd:
daemonize no
logfile ""
loglevel notice
~~~

For Redis versions that do not support `appenddirname`, omit that setting and use the AOF syntax for your version. Docker setups typically use `/data` instead of `/var/lib/redis`.

If you want to log to a file instead of stdout, change:

~~~conf
logfile /var/log/redis/redis-server.log
~~~

In that case, ensure the parent directory exists and the process has write permissions. Permissions on log files and data should be managed independently. **Do not configure both destinations or assume logs appear in both.**

Before changing settings on a running instance, identify the actual config file path used by the startup unit, the installation's reload/restart method, and the data preservation plan. Some persistence options apply via `CONFIG SET`, while others require a restart or migration step; runtime changes may also not survive a restart unless saved into deployment-managed configuration.

## 9. Inspecting the Configuration Redis Is Actually Using

Reading the configuration file on disk only shows **intended values**. To inspect the runtime options an instance is applying, use an appropriately privileged admin connection:

~~~redis
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET appendfsync
CONFIG GET logfile
CONFIG GET loglevel
~~~

This can be run from the command line:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dir
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 INFO server
~~~

These examples assume local Redis on port `6379` requiring no credentials. In production, administrative connections must authenticate and respect ACLs. Some managed Redis environments restrict or disable `CONFIG GET`; in that case, use the provider's configuration tools.

Distinguish:

| Question | How to Check | Meaning |
|---|---|---|
| Which data directory is Redis using? | `CONFIG GET dir` | Runtime value; avoids guessing from package defaults |
| Are RDB snapshots succeeding? | `INFO persistence`, `LASTSAVE`, check files | Verifies actual persistence activity |
| Is AOF enabled and working? | `CONFIG GET appendonly`, `INFO persistence` | Verifies configuration and write health |
| Where are logs going? | `CONFIG GET logfile`, systemd/container unit | `""` usually means stdout; another path means a file |
| Which user does Redis run as? | `systemctl show` and OS process info | Needed to grant permissions to the right account |
| Is the error at the filesystem or Redis layer? | Journal/log file, `df`, `namei`, mounts, security policy | Isolates root cause |

`INFO persistence` exposes useful fields such as `rdb_last_bgsave_status`, `aof_enabled`, or AOF write status depending on version. `LASTSAVE` returns the timestamp of the last successful RDB save; by itself it does not prove AOF has synced to storage.

## 10. Docker and Container Scenarios: Focusing on `/data` and Volumes

With the official Redis image, `/data` is the standard data location. You can run a lab example using a Docker volume:

~~~bash
docker volume create redis-lab-data
docker run -d --name redis-lab \
  -p 127.0.0.1:6379:6379 \
  -v redis-lab-data:/data \
  redis:7 redis-server --dir /data --appendonly yes --logfile ""
~~~

This is a **test-environment** example with an illustrative image tag; production environments require controlled versions/digests, network port security, and proper authentication. Using a volume keeps data outside the container's ephemeral filesystem.

Inspection commands:

~~~bash
docker logs redis-lab
docker exec redis-lab redis-cli CONFIG GET dir
docker exec redis-lab redis-cli INFO persistence
docker volume inspect redis-lab-data
~~~

Do not start a new container without mounting the volume and expect to recover earlier data. If using a **bind mount** from the host instead of a named volume, the UID/GID of the process inside the container must match the host directory permissions; usernames on the host and inside the container may differ, as the OS enforces permissions by numeric UID/GID.

In Kubernetes, PersistentVolume, mount mode, `runAsUser`/`runAsGroup`/`fsGroup`, and security context policies can determine write permissions. `fsGroup` only takes effect when the storage driver and volume type actually support that permission mechanism; do not treat it as a universal fix for every permission error.

On Windows, you can learn Redis via Docker or WSL2; Linux paths inside containers/WSL2 do not map directly to `C:\`. Always verify which volume or directory holds data in the environment actually executing Redis.

## 11. Advanced OS Permissions: SELinux, AppArmor, Sandboxing, and Mounts

POSIX permissions from `ls -l` are only part of the picture:

### SELinux and AppArmor

Some distributions enable Mandatory Access Control (MAC) mechanisms such as SELinux or AppArmor. When moving data from a standard path to a custom path, the process may **pass chmod/chown checks yet still be blocked by MAC policy**.

Inspect kernel/audit logs accordingly, then apply the proper SELinux label or AppArmor profile per organizational policy. Do not disable SELinux/AppArmor completely just to get Redis to start.

### Read-Only Filesystems and Quotas

Other indicators:

- Data directory mounted `ro`: Redis cannot create RDB/AOF even with sufficient UNIX permissions.
- Disk space exhausted or inodes depleted: Redis cannot create new files.
- Account/container/volume quota reached: `df -h` may still show free space while writes fail.
- Permissions granted on the leaf directory while a parent directory lacks `x`: the process cannot traverse the full path.
- Paths in the systemd unit, Redis config, and volume mount disagree: data gets written elsewhere or the path does not exist.

Inspection commands on Linux:

~~~bash
df -h /var/lib/redis
df -i /var/lib/redis
findmnt /var/lib/redis
namei -l /var/lib/redis
stat -c '%A %a %U:%G %n' /var/lib/redis
~~~

These inspection commands do not modify data. For specialized mounts and policies, supplement with the corresponding OS tools.

## 12. Diagnosing Data/Log Errors by Symptom

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Redis fails to open log at startup | `logfile` points to nonexistent directory or lacks permissions | Read startup logs, check parent directory, service account, and log destination; create valid directory or switch to stdout |
| `BGSAVE` fails with `Permission denied` | Cannot create temp file, wrong owner, wrong `dir`, sandbox | Check `CONFIG GET dir`, `INFO persistence`, `namei -l`, systemd unit, SELinux/AppArmor |
| AOF reports write or rewrite errors | Disk full, out of inodes, `ro` mount, permissions, quota | Check `df`/`findmnt`, AOF status, and logs; restore space/permissions and re-verify |
| Data after restart not as expected | Persistence not enabled, wrong `dir`/volume, stale snapshot, failover | Cross-check config, volume, persistence state, startup sequence, and replica |
| Logs missing from `journalctl` | Redis writing to a file or service not capturing stdout | Check `CONFIG GET logfile`, `systemctl cat`, actual log destination |
| Logs or data on unexpected disk | Runtime config/working dir/mount differs from assumption | Check `CONFIG GET dir`, unit/container mounts, actual files on disk |
| `CONFIG REWRITE` cannot save | Config file not writable by Redis user; centrally managed config | Update deployment-managed config source; do not broaden file permissions carelessly |
| Redis returns `MISCONF` on writes | RDB snapshot failed under a config blocking writes when persistence fails | Read `INFO persistence` and logs, fix storage issue; do not disable the safeguard just to mask the symptom |

### Step-by-Step Root-Cause Order

1. **Confirm the right instance:** Redis address, port, service/container, and Redis version.
2. **Read runtime configuration:** `dir`, `logfile`, `appendonly` status, `dbfilename`.
3. **Read detailed errors:** logs from journal/file/container and `INFO persistence`.
4. **Check account and paths:** UID/GID, permissions on each parent directory, owner of existing files.
5. **Check storage:** free space, inodes, quotas, mount mode, systemd sandbox, MAC policy.
6. **Fix the root cause:** adjust required paths, ownership, or policy; verify persistence succeeds and controlled restart works.

If the system handles important data, do not delete RDB/AOF files or run `FLUSHALL`/`FLUSHDB` just to test. Those can destroy data and do not help diagnose permission errors.

## 13. Observing Logs and Persistence via Specific Commands

On Linux, when you know the unit name:

~~~bash
systemctl status redis-server
journalctl -u redis-server -b --no-pager -n 100
~~~

If Redis writes to a file, inspect permissions and contents with an authorized account:

~~~bash
ls -l /var/log/redis/redis-server.log
sudo tail -n 100 /var/log/redis/redis-server.log
~~~

With `redis-cli`:

~~~redis
PING
CONFIG GET dir
CONFIG GET logfile
INFO persistence
LASTSAVE
~~~

When evaluating RDB in a **test environment or approved maintenance window**, you can trigger a background snapshot and check its status:

~~~redis
BGSAVE
INFO persistence
LASTSAVE
~~~

`BGSAVE` typically initiates a background save, not an immediate guarantee that the file has finished writing successfully. Monitor until completion and confirm success status. Snapshotting can increase I/O, CPU, and temporary memory usage; therefore do not run it casually as a test on a heavily loaded production instance.

## 14. Backups, Recovery, and Data Migration: Copying Files Alone Is Not Enough

RDB/AOF exist to aid recovery, but a reliable system needs a **tested backup and restore procedure**:

- **RDB:** pick a successfully written snapshot, copy from a consistent state, and store independently of the source host/volume.
- **Multi-part AOF:** backups must capture all related files together with a consistent manifest. Avoid copying files one by one while Redis is rewriting and assuming they belong to the same point in time.
- **Backup file permissions:** restrict who can read backups because data may contain sensitive info; apply encryption and appropriate access controls.
- **Restore:** test on a separate Redis instance, verifying data, format version, and actual recovery time.
- **Migrating `dir`:** plan a data cutover point, copy all relevant persistence files, set ownership/permissions/mounts, update service config, and test startup before returning to service.

A backup is only trustworthy once **restoration has been verified**. Generating a `dump.rdb` file does not mean the system will recover all recent data accurately.

## 15. Minimizing Privileges and Isolating Resources by Redis Role

Redis can serve as a **cache**, **database**, or **message broker** (e.g., with Streams). Data role shapes file and durability needs:

| What Is Redis Used For? | Expectation if On-Disk Data Is Lost | Path/Permission Notes |
|---|---|---|
| Rebuildable cache | Can suffer cache misses and reload from primary source | May not need persistence, but still needs logging and proper working directory; watch eviction |
| Primary store for sessions/counters/rankings | May lose application state | Needs RDB/AOF plan, backups, recovery, disk monitoring, and strict write permissions |
| Redis Streams holding unprocessed jobs | May drop tasks or require event replay | Evaluate persistence, retention, ack/retry, and recovery; do not rely solely on streams remaining in RAM |

In Redis Cluster or replicated architectures, **each node has its own path and permission configuration on its host/container**. Replication synchronization does not replace local disk write permissions on each node, and failover does not automatically make writes on the primary strictly durable.

If cache workloads frequently trigger eviction while Streams or primary data must not be lost, consider isolating them in separate Redis deployments with tailored memory limits, persistence, and operational policies. Prefixes like `cache:`, `session:`, and `stream:` organize keys logically, not isolate disk resources or OS permissions.

## 16. Controlled Verification Exercises

Run the following exercises on a **local Redis instance or lab container**, never on data actively serving users.

### Exercise A: Identify Data Paths

Run:

~~~bash
redis-cli CONFIG GET dir
redis-cli CONFIG GET dbfilename
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appenddirname
redis-cli INFO persistence
~~~

Record the actual `dir`. If RDB is enabled, predict the snapshot path from `dir + dbfilename`. If using Redis 7+ with AOF, identify the AOF subdirectory from `appenddirname`. Check whether the paths exist and who owns them **without modifying files**.

**Question:** Why is seeing `dump.rdb` on disk insufficient to confirm Redis is currently saving snapshots successfully?

**Hint:** It could be an old file. Check the timestamp and status of the most recent snapshot, current save rules, and ability to write new files.

### Exercise B: Compare Log File vs. stdout

In a Redis lab container with `logfile ""`:

~~~bash
docker logs redis-lab
docker exec redis-lab redis-cli CONFIG GET logfile
~~~

Observe the empty `logfile` value. Compare with Redis running under systemd where `logfile` points to a file: messages appear at the configured destination, so reading logs differs accordingly.

**Question:** If `docker logs` is empty while Redis is still running, what should you check first?

**Hint:** The value of `logfile`, how the service/container collects stdout/stderr, the `loglevel`, and whether any new log events were generated.

### Exercise C: Analyze Permissions by Scenario

Suppose the Redis service account is `redis`, while the data directory has permissions:

~~~text
drwx------ root root /srv/redis-data
~~~

Redis will not be able to traverse or write into that directory without appropriate special permissions. In a lab environment, verify:

~~~bash
namei -l /srv/redis-data
sudo -u redis test -w /srv/redis-data && echo "Writable" || echo "Not writable"
~~~

Determine the intended owner, permissions needed at each level, and any systemd sandbox/SELinux/AppArmor rules involved. **Do not use `chmod 777`** as the answer.

### Exercise D: Verify Persistence Across Container Lifecycle

1. Start a Redis lab with a **named volume** and `appendonly yes`.
2. Add a test key: `SET lab:durable "hello"`.
3. Check AOF status via `INFO persistence`; verify no write errors.
4. Stop and restart **the same container with the volume**, then check `GET lab:durable`.
5. Explain why a volume preserves files across container lifecycles yet does not by itself protect against host/disk failure.

This exercises path and recovery mechanics in a controlled setting. Evaluating durability against power loss requires dedicated testing methods and risk tolerances.

## 17. Pre-Handover Checklist for a Redis Instance

- [ ] Confirmed exact version, service/container, OS service account, and active config file.
- [ ] `CONFIG GET dir`, `dbfilename`, `appendonly`, and `appenddirname` match storage design.
- [ ] Redis has required permissions on the data directory, persistence files, and all parent directories.
- [ ] Verified systemd sandbox, SELinux/AppArmor, and mounts/volumes if applicable.
- [ ] `logfile` is clear: file logging with rotation, or stdout collected by the system.
- [ ] Monitoring disk space, inodes, RDB/AOF health, and persistence/log errors.
- [ ] Persistence settings meet acceptable data-loss and recovery-time objectives.
- [ ] Complete backups exist with restricted read permissions and tested independent restores.
- [ ] Multiple instances prevented from overwriting the same data tree.
- [ ] Network access, authentication, and ACLs/TLS (if needed) managed separately from filesystem permissions.

### Misconceptions to Avoid

**"Redis runs in RAM, so it doesn't need disk."** False when RDB/AOF or log files are needed; even without persistence, you must understand log destinations and startup configuration.

**"`PING` returns `PONG`, so everything is safe."** False because connectivity checks do not prove snapshots work, AOF is healthy, or backups exist.

**"Just run as root or `chmod 777`."** False because it widens security risk and fails to fix mount, quota, or security policy issues.

**"AOF is the log file engineers read for errors."** False: AOF is recovery data; operational logs go to `logfile` or the log collector.

**"Having a replica means no backups are needed."** False: replication can propagate accidental deletions or bad state, and recent writes can still be lost during failover.

## 18. Summary

To operate Redis reliably, manage **data**, **logs**, and **OS permissions** as part of the architecture. `dir` and RDB/AOF options determine where Redis stores data; `logfile` determines where Redis writes diagnostic info; service accounts, directory permissions, systemd sandboxing, and volumes determine whether the process can actually operate on those paths.

Always verify **runtime** configuration, confirm durable writes, watch logs, and test recovery against business goals. These habits are especially critical when Redis serves as a primary store, cache, or queue/Streams engine, as well as with replication, clustering, and Java applications connecting to multiple Redis instances.
