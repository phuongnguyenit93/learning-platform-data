# Service Dependencies, Parallel Startup, and Readiness State

When a computer boots, the operating system must bring many components into operation: filesystems, networking, identity services, databases, message queues, and applications. One service may require another service before it can work. For example, an orders API needs a database; a worker needs a message broker; an application fetching configuration over the network needs a configured network interface. If started in the wrong order, a service may fail even though every program exists on the machine.

A modern service manager models these relationships as a dependency graph. Services without ordering constraints can be started in parallel, shortening boot time. However, "the process has been created" does not mean "the application is ready to accept requests." Proper design requires distinguishing activation dependencies, startup ordering, readiness, resilience, and runtime dependencies.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects firmware, bootloaders, the kernel, the init system, processes, networking, filesystems, and distributed systems. We will model dependency graphs, understand the critical path, read systemd directives, build sample units, and diagnose why a service starts slowly or reports active too early.

## 1. System boot stages

A computer goes through multiple stages before users can use services:

1. **Firmware:** BIOS or UEFI initializes basic hardware, performs required checks, and selects the boot device.
2. **Bootloader:** loads the kernel and usually initramfs/initrd, then transfers control to the kernel.
3. **Kernel:** initializes the CPU, memory, platform drivers, scheduler, and subsystems; mounts the root filesystem or prepares to mount it.
4. **Initramfs:** if used, runs a minimal user-space environment to find and mount the real root filesystem, decrypt volumes, or prepare storage.
5. **Init/system manager:** process PID 1 initializes services, mounts, sockets, targets, and system tasks according to the dependency graph.
6. **Application services:** databases, network services, agents, APIs, and workers are activated as needed and in the required order.
7. **Readiness:** services complete internal initialization, open required resources, and signal they can accept work.

```mermaid
flowchart TD
    A["Firmware BIOS/UEFI"] --> B["Bootloader"]
    B --> C["Kernel + initramfs"]
    C --> D["Mount root filesystem"]
    D --> E["Init / service manager"]
    E --> F["Mounts, sockets, targets"]
    F --> G["System services"]
    G --> H["Application services"]
    H --> I["Readiness / system serving"]
```

The exact sequence depends on the operating system and configuration. Linux commonly uses systemd as the init system, though there are systems using SysV init, OpenRC, runit, or other mechanisms. The principles of dependencies, ordering, and readiness apply even when configuration syntax differs.

## 2. Service dependencies and startup ordering are two distinct relationships

When service A needs service B, we must answer two questions:

- **Activation dependency:** when A is requested to start, does B also need to be activated?
- **Ordering dependency:** if both A and B are starting, which service must start first?

These two relationships are not identical. In systemd, `Wants=` or `Requires=` expresses activation dependency; `After=` or `Before=` expresses ordering. Declaring `After=` alone does not automatically activate the other service. Conversely, `Requires=` does not automatically guarantee ordering if an appropriate ordering relationship is missing.

For example, an API needing a database:

```ini
[Unit]
Requires=database.service
After=database.service
```

`Requires=` instructs systemd to pull `database.service` in when activating the API and creates a stronger dependency than `Wants=`. `After=` instructs the API startup job to be ordered after the database startup job if both are included in the transaction. This configuration still does not prove the database is ready to accept queries; that depends on the service type and the database's readiness signal.

### Distinguishing examples

| Configuration | What it expresses | What it does not guarantee |
|---|---|---|
| `After=database.service` | If both start together, this service's job is ordered after the database | Does not pull the database in; does not prove the database accepts queries |
| `Requires=database.service` | Activates the database alongside this service; strong dependency | Does not determine startup order without `After=` |
| `Wants=database.service` | Attempts to activate the database as a weak dependency | Database failure does not necessarily cause this service to fail |
| `Requires=` combined with `After=` | Pulls the dependency in and sets startup ordering | Does not replace application-level readiness protocols |

A service can depend on multiple components. For example, an orders API needs a database and network configuration; a worker needs a broker and a data directory. Describe exact required conditions rather than mechanically adding every service to the dependency list.

## 3. Dependency graphs and topological order

Services can be modeled as a directed graph. Each node is a unit; edges represent a dependency or ordering relationship. In the diagram below, arrows go from a prerequisite (component needed first) to the service that depends on it. If the graph has no cycles, it is a DAG (Directed Acyclic Graph). A valid startup order can be produced by a topological sort: every prerequisite node must be processed before the node that requires it according to the declared relationships.

Example of an application server:

```mermaid
flowchart TD
    K["Kernel and root filesystem"] --> N["Network configuration"]
    K --> D["Database storage / mount"]
    D --> DB["Database service"]
    N --> API["Orders API"]
    DB --> API
    N --> MQ["Message broker"]
    MQ --> W["Background worker"]
    DB --> W
    API --> R["Application readiness"]
    W --> R
```

In this graph, the API must wait for the database and networking per deployment requirements; the worker needs the broker and database. The API and broker can start in parallel if there is no ordering relationship between them. Database storage/mount must be ready before the database process.

### Dependency cycles

A graph like the following has no valid startup order:

```mermaid
flowchart LR
    A["Service A"] --> B["Service B"]
    B --> C["Service C"]
    C --> A
```

If A is a prerequisite of B, B is a prerequisite of C, and C is a prerequisite of A, no node can satisfy its initial condition. The system manager may detect a dependency cycle and report an error or drop some jobs from the transaction. You must fix the dependency model, split initialization steps, or turn one relationship into a runtime dependency with retries.

Do not use startup relationships to represent a dependency only needed when handling a rare type of request. Doing so enlarges the boot graph and can introduce unnecessary cycles.

## 4. Parallel startup and the critical path

If two services have no ordering constraints, the system manager can start them concurrently. This reduces total boot time compared to starting all services sequentially.

Suppose:

- Network configuration takes 4 seconds.
- Database takes 8 seconds.
- Message broker takes 5 seconds.
- API takes 3 seconds after network and database are ready.
- Worker takes 2 seconds after database and broker are ready.

Network, database, and broker can start in parallel. The API starts after network and database; the worker starts after database and broker. Total time until both API and worker are ready is about 11 seconds in this simple model: database takes 8 seconds, then API needs 3 seconds; worker can be ready 2 seconds after database's 8 seconds since the broker already finished at second 5, so the API branch is the critical path.

```mermaid
gantt
    title Parallel startup example (unit: seconds)
    dateFormat X
    axisFormat %s
    section Infrastructure
    Network          :n1, 0, 4
    Database         :d1, 0, 8
    Message broker   :m1, 0, 5
    section Applications
    Orders API       :a1, 8, 3
    Worker           :w1, 8, 2
```

The **critical path** is the dependency chain with the longest total duration that determines when the final goal can complete. Optimizing a service not on the critical path may not reduce total boot time. Conversely, reducing database initialization time or allowing the database to become ready sooner can shorten the time until the API serves requests.

Parallel startup does not mean more concurrent processes is always better. If dozens of services read disk, use CPU, or decompress data simultaneously, they can contend for I/O and CPU, increasing individual service times. The scheduler, resource limits, and device capabilities also affect actual timing.

### Trade-offs when increasing parallelism

- **Benefits:** utilizes multi-core CPUs, overlaps I/O, reduces sequential waiting time.
- **Costs:** CPU, storage, lock, and network contention; higher peak memory; logs harder to read chronologically.
- **Risks:** race conditions in initialization scripts, multiple services modifying shared state, or undeclared ordering assumptions.
- **Solutions:** declare real dependencies, use transactions/locks for shared state, set resource limits, and measure the critical path.

## 5. Common dependency types in systemd

systemd provides many directives to describe relationships between units. Common ones in `[Unit]` include:

| Directive | General Meaning | Use Case |
|---|---|---|
| `Wants=` | Activates listed units as weak dependencies | Useful but optional components |
| `Requires=` | Activates required units; startup failure can prevent the current unit from starting if ordered appropriately | Mandatory dependencies during startup |
| `Requisite=` | Checks that listed units are already active; does not activate them automatically | Start only if the dependency was already brought up beforehand |
| `BindsTo=` | Stronger dependency than `Requires`; the current unit is stopped if the bound unit disappears or stops | Lifecycle tightly coupled to a device or another unit |
| `PartOf=` | Propagates stop/restart operations from listed units to the current unit | Grouping the lifecycle of related units |
| `After=` | Orders the current unit after listed units | Controlling startup and shutdown order |
| `Before=` | Orders the current unit before listed units | Defining ordering in the opposite direction |
| `Conflicts=` | Two units should not be active simultaneously; activating one may stop the conflicting unit | Choosing one among mutually exclusive modes/services |

`Wants=`, `Requires=`, `BindsTo=`, and `PartOf=` describe dependency types with different lifecycle behaviors. `After=` and `Before=` only control ordering. Consult `man systemd.unit` for your running version because interactions between dependencies, ordering, job transactions, and unit states have specific details.

### Dependency and ordering do not replace each other

A configuration like:

```ini
[Unit]
Wants=cache.service
After=cache.service
```

means systemd tries to activate cache alongside the current service and orders the current service to start after cache. If cache fails to start, the current service can still start because `Wants=` is a weak dependency.

Meanwhile:

```ini
[Unit]
Requires=database.service
After=database.service
```

expresses that the database is a mandatory dependency in the startup transaction. If the database fails to start successfully and the API is ordered after the database, the API will not start successfully under this relationship. Even so, when the database service is considered started still depends on `Type=` and that unit's own readiness.

## 6. Startup and shutdown ordering in systemd

`After=` specifies start order: the current unit is started after the listed unit. When stopping, the order is reversed so the current unit typically stops before the dependency it requires. `Before=` establishes the reverse relationship.

Example:

```ini
[Unit]
Requires=database.service
After=database.service
```

During startup, the database is processed before the API. During shutdown within an appropriate transaction, the API is stopped before the database so no internal client continues using the database while the dependency is being stopped.

Without `After=`, systemd does not infer ordering from `Requires=`. If two units are activated together with no ordering relation, they can be started in parallel.

### Targets and WantedBy

A target is a unit used to group or create a synchronization milestone for a set of units. For example, `multi-user.target` typically represents the system entering multi-user mode with required background services.

A service unit may contain:

```ini
[Install]
WantedBy=multi-user.target
```

`WantedBy=` is metadata used when enabling the unit. `systemctl enable` creates a symlink so the target pulls the service in when the target is activated; this directive does not automatically start the service at the moment the command is run. Use `systemctl enable --now example.service` if you want to both enable and start immediately.

`Wants=` and `Requires=` are dependencies applied when a unit is activated. `WantedBy=` typically creates the reverse relationship via a symlink in the target's `.wants/` directory.

## 7. Started state does not equal readiness

A common issue when starting services is confusing three milestones:

1. **Process created:** the process has been spawned.
2. **Service started:** the system manager considers the unit to have passed its start condition according to `Type=`.
3. **Application ready:** the application has completed initialization and can serve the required kind of work.

These three milestones can be separated by significant time. A server may already have an open process while still reading configuration, recovering a database, running migrations, loading models, or creating connection pools. If a client connects immediately while the socket is not listening yet or the backend is not ready, requests may fail.

### systemd Type= options

| `Type=` | When systemd considers the service started | Notes |
|---|---|---|
| `simple` | After the main process is spawned per systemd's simple mechanism | Does not wait for app initialization; `execve()` failures may be harder to detect early than with `exec` |
| `exec` | After the main program has completed `execve()` successfully | Proves the program was executed, not that the application is ready |
| `forking` | After the initial process forks and the parent exits in daemon style | Often needs `PIDFile=` so systemd identifies the main process unambiguously |
| `oneshot` | After the `ExecStart=` command finishes successfully | Suits short init tasks; `RemainAfterExit=yes` can keep the unit active after the command exits |
| `notify` | After the application sends the `READY=1` readiness notification via sd_notify | Suits applications that know exactly when they are ready |
| `dbus` | After the service acquires the configured D-Bus bus name | Used for services registering a name on D-Bus |

`Type=notify` allows an application to report readiness after completing necessary steps. The application can send notifications via the `sd_notify()` library or a suitable tool. Only when the application sends `READY=1` does systemd consider startup complete under this type.

Conceptual initialization flow:

```text
load_configuration()
connect_required_database()
run_required_initialization()
open_listening_socket()
sd_notify(0, "READY=1")
```

The application sends `READY=1` only after mandatory conditions have been met. If `WatchdogSec=` is used, the application must also send `WATCHDOG=1` periodically during operation; watchdog heartbeats and readiness are two notifications with different purposes.

`Type=exec` is useful for catching binary execution errors earlier than `simple`, but it is still not a health check. `Type=oneshot` suits migrations or directory creation; it should not be used to simulate a long-running daemon once the command exits.

## 8. Application-level readiness

Readiness should describe the ability to perform the work a service commits to, not merely that the process still exists.

For example, an API may only be ready when it has:

- Read required configuration and secrets.
- Connected to the database and verified schema compatibility.
- Finished initializing connection pools.
- Loaded data or models required for requests.
- Opened listening sockets and registered necessary endpoints.
- Completed migrations or version checks per deployment procedures.

A service can have multiple levels of readiness. It might be ready to serve a health endpoint yet unready to process orders because a downstream payment gateway is unreachable. Define readiness according to the service contract and the types of requests accepted.

### Readiness, liveness, and startup probes

In application orchestration platforms, three probes are commonly distinguished:

- **Startup probe:** confirms the application has finished initial startup; while startup has not succeeded, the system can delay other probes.
- **Readiness probe:** determines whether the application should receive new traffic.
- **Liveness probe:** determines whether the application is still functioning as needed or should be restarted.

Failing readiness does not necessarily mean the process is dead. For instance, an API may still be running while the database is temporarily unreachable; the system can stop sending new requests to the API during recovery. An overly sensitive liveness probe can cause a restart loop when a dependency is slow, making the situation worse.

## 9. Example systemd unit for a database-dependent API

The example below illustrates an API that needs a database and wants to wait for the network-online milestone before starting. Unit names and binary paths are examples only; adjust them to your deployment system.

```ini
[Unit]
Description=Orders API
Requires=database.service
After=database.service network-online.target
Wants=network-online.target

[Service]
Type=notify
User=orders
Group=orders
ExecStart=/usr/local/bin/orders-api
NotifyAccess=main
TimeoutStartSec=60s
Restart=on-failure
RestartSec=3s
WatchdogSec=30s

[Install]
WantedBy=multi-user.target
```

Explanation:

- `Requires=database.service` requires the database to be activated alongside the API.
- `After=database.service` orders the API to start after the database.
- `Wants=network-online.target` pulls this target in as a weak dependency.
- `After=network-online.target` orders the API after the online milestone if the target is included in the transaction.
- `Type=notify` requires the application to signal `READY=1` when truly ready.
- `TimeoutStartSec=60s` limits how long to wait for the startup notification.
- `Restart=on-failure` instructs systemd to attempt restarting when the service fails as defined by the restart policy.
- `WatchdogSec=30s` enables watchdog supervision for a service supporting heartbeats; the application must send periodic watchdog notifications.

This unit is illustrative only. If the API does not support sd_notify, use `Type=exec` or an appropriate mechanism and implement readiness via health checks at the orchestration layer. Do not declare `Type=notify` if the program does not send a readiness notification, because the service may wait until `TimeoutStartSec` and fail.

## 10. Network target and network-online.target

These two targets are often misunderstood:

- `network.target` is primarily an ordering milestone for network-related services. It does not mean an IP address has been configured or Internet connectivity is working.
- `network-online.target` is a synchronization milestone for services that truly need to wait until network configuration finishes. For this milestone to be meaningful, an appropriate wait-online service for the active network manager must exist and be properly configured/enabled.

Even when `network-online.target` is active, it does not guarantee external DNS, remote databases, or partner APIs are reachable. It only reflects an online condition as defined by the network manager. A service depending on a specific endpoint still needs timeouts, retries, and application-level health/readiness checks.

Do not force every service to wait for `network-online.target`. Waiting can slow down boot; many services can start without networking and connect when needed. Use it only when the service's contract strictly requires networking to be configured before startup.

## 11. Startup dependencies and runtime dependencies

A system manager's dependency graph primarily addresses activation, ordering, and unit lifecycles. It does not guarantee that a dependency stays healthy throughout the application's runtime.

For example, the database might start cleanly and then hit a disk error 20 minutes later. The API cannot rely on `After=database.service` to guarantee future queries succeed. Applications must handle runtime failures:

- Set connection timeouts and query timeouts.
- Use bounded retries and backoff for transient failures.
- Reconnect pools when connections close.
- Use circuit breakers or concurrency limits when a dependency is overloaded.
- Reject or queue work when it cannot be processed safely.
- Expose readiness/health signals to stop receiving traffic when conditions are unmet.

A dependency may also be stopped intentionally during updates. `BindsTo=` or `PartOf=` can model lifecycle coupling between units, but they do not replace application recovery logic when network links drop or remote endpoints stop responding.

## 12. Failure policies, restarts, and restart limits

If a service fails, the system manager must decide whether to restart it, how long to wait, and when to stop trying. Common systemd options include:

| Directive | Meaning |
|---|---|
| `Restart=no` | Do not restart automatically |
| `Restart=on-failure` | Restart when the service exits with an error, abnormal signal, or corresponding failure condition |
| `Restart=always` | Restart after the service stops, except for certain intentional stop cases per systemd rules |
| `RestartSec=` | Wait interval before the next restart attempt |
| `StartLimitIntervalSec=` | Time window used to count start attempts |
| `StartLimitBurst=` | Maximum start attempts within the window before rate limiting triggers |
| `TimeoutStartSec=` | Maximum time to wait for the unit to finish startup |
| `TimeoutStopSec=` | Maximum time to wait for the unit to stop before applying configured termination actions |

Unlimited restarts with an overly short delay can cause a crash loop, increasing CPU load and spamming logs. A service with a permanent configuration error will not recover through restarts alone. Rate-limit restarts, log the cause, and observe start-limited states.

For remote dependencies, applications should use retries with backoff and jitter to avoid many clients reconnecting simultaneously. Restarting a process is no substitute for request-level retries or handling incomplete state.

## 13. Socket activation and lazy startup

Not every service needs to start right at boot. systemd supports socket activation: a `.socket` unit opens a socket and listens; the corresponding service is activated only when a connection arrives.

```ini
# example.socket
[Unit]
Description=Example service socket

[Socket]
ListenStream=127.0.0.1:9000
Accept=no

[Install]
WantedBy=sockets.target
```

```ini
# example.service
[Unit]
Description=Example on-demand service

[Service]
ExecStart=/usr/local/bin/example-server
```

This is an illustrative configuration for `Accept=no`: the service with the same name is activated and the program receives the listening socket via file descriptors passed by systemd. The application must support the socket activation protocol, typically using `sd_listen_fds()` or reading the `LISTEN_PID` and `LISTEN_FDS` environment variables. With `Accept=yes`, systemd can spawn a service instance per connection; the service model and how sockets are received will differ.

Advantages:

- Defers startup cost until demand arrives.
- Can reduce the number of always-running daemons and RAM usage at boot.
- The socket can be opened early, buffering incoming requests within the backlog limit while the service starts.

Limitations:

- The first request may incur additional startup latency.
- The service still needs proper readiness and timeouts.
- Unsuitable for services that must perform continuous background work from the start.

Lazy startup shifts cost from boot time to first access. Decide based on boot-time goals and first-request latency requirements.

## 14. Mounts, filesystems, and storage-dependent services

A service may require a data directory on a separate filesystem, encrypted volume, or network mount. If the service starts before mounting completes, it may mistakenly write to an empty directory on the root filesystem or fail because the path does not exist.

systemd provides `.mount` and `.automount` unit types. Relationships between mounts and services can be generated automatically from paths or declared explicitly in the unit using `RequiresMountsFor=`:

```ini
[Unit]
Description=Data processing worker
RequiresMountsFor=/srv/worker-data

[Service]
ExecStart=/usr/local/bin/worker
```

`RequiresMountsFor=` adds the necessary dependencies so mounts covering the specified paths are activated. It is safer than guessing mount unit names from paths. If data resides over the network, mounts may also depend on networking and credentials; the application still needs to handle mount loss after the service is running.

## 15. Observing and diagnosing boot with systemd

When a machine boots slowly or a unit fails to become active, identify which unit lies on the critical path, which unit failed, and which dependencies were pulled in.

### Viewing overall boot time

```bash
systemd-analyze time
```

This command shows firmware, bootloader, kernel, and user-space timings if the platform provides those milestones. Not every firmware/bootloader reports complete metrics.

### Viewing time-consuming units at startup

```bash
systemd-analyze blame
```

`blame` sorts units by the startup duration recorded by systemd. This is a clue, not a direct ranking of what slows down total boot time: many units run in parallel, so a unit with a long individual duration may not lie on the critical path.

### Viewing the critical chain

```bash
systemd-analyze critical-chain
systemd-analyze critical-chain orders-api.service
```

Critical chain shows the dependency chain and timing intervals leading up to reaching a target/unit. This is a good starting point for finding the branch determining when a service becomes ready.

### Exporting a boot timeline plot

```bash
systemd-analyze plot > boot.svg
```

The SVG file lets you see units running in parallel, overlapping, and depending on each other over time. Open the file in an image viewer or browser on your machine to inspect it.

### Viewing unit dependencies

```bash
systemctl list-dependencies orders-api.service
systemctl list-dependencies --all multi-user.target
systemctl show orders-api.service -p Wants -p Requires -p BindsTo -p PartOf -p After -p Before
```

`list-dependencies` displays the dependency tree in the queried direction; `show` reports the unit properties loaded and merged by systemd. You can use `systemctl cat` to view the unit file along with overrides:

```bash
systemctl cat orders-api.service
```

### Checking status and logs

```bash
systemctl status orders-api.service
journalctl -b -u orders-api.service
journalctl -b -p warning
```

`-b` limits logs to the current boot; `-u` filters by unit; `-p warning` filters warning severity and higher. Check dependency logs prior to the timestamp when the API failed to find the root error.

### Verifying unit files before applying

```bash
systemd-analyze verify /etc/systemd/system/orders-api.service
systemctl daemon-reload
systemctl enable --now orders-api.service
```

`verify` checks certain syntax and dependency errors in a unit file. After editing a unit, `daemon-reload` instructs systemd to reload configuration. `enable --now` both enables autostart for the install target and starts the service immediately; run such state-changing commands only when you understand the unit's impact on the machine.

## 16. Dependency and readiness design workflow

When introducing a new service to a system, follow this sequence:

1. **List required resources:** filesystems, secrets, networking, database, broker, devices, or other services.
2. **Classify dependencies:** mandatory at startup, optional, runtime-only, or needed only for a single request type.
3. **Determine ordering:** which services must start first; which services can run in parallel.
4. **Define readiness:** which observable conditions prove the service can accept work.
5. **Choose notification mechanism:** `Type=notify`, socket activation, health endpoints, or an appropriate readiness protocol.
6. **Design failure policy:** timeouts, retries, restarts, start limits, and behavior when dependencies are absent.
7. **Handle runtime outages:** reconnects, backoff, circuit breakers, queues, or degraded modes.
8. **Measure the critical path:** see which units truly determine boot time and remove redundant dependencies.
9. **Test stopping and restarts:** ensure dependent services stop in the right order without losing in-flight data.
10. **Test failure modes:** slow dependency startup, non-starting dependency, post-startup connection loss, and recovery after restart.

## 17. Checklist for reviewing a service unit

- [ ] Does the unit have a clear `Description=` matching its role?
- [ ] Do dependencies in `Wants=` or `Requires=` actually need to be activated together?
- [ ] Are `After=`/`Before=` present to establish necessary ordering?
- [ ] Was any runtime-only dependency turned into a hard startup dependency?
- [ ] Does `Type=` accurately reflect how the program signals startup completion?
- [ ] Does the application report readiness after opening resources and completing mandatory steps?
- [ ] Is `TimeoutStartSec=` long enough for cold starts while still bounding hung startups?
- [ ] Does the restart policy have backoff/limits to avoid crash loops?
- [ ] Are `network.target` or `network-online.target` used for the right purpose?
- [ ] Are required mounts and secrets ready before the process reads them?
- [ ] Can the service run in parallel with unrelated units?
- [ ] Are logs, metrics, and diagnostic commands available for startup failures?
- [ ] Is behavior designed for when a dependency disappears after startup?

## 18. Connections to processes, networking, and reliability

System boot is a process coordinating multiple processes and resources. The init system creates tasks, activates units, orders execution, and monitors status. The dependency graph determines what needs to start together; ordering relations determine sequence; the scheduler and I/O subsystem determine actual timing; readiness protocols confirm the application has finished initializing.

Parallel startup leverages CPU and I/O, yet final boot time is still governed by the critical path and resource contention. Overly tight dependencies lose parallelism opportunities; overly loose dependencies let applications run before resources are ready. A service marked active by the system manager is also not guaranteed to serve requests properly. Therefore, design **activation conditions, ordering, readiness, and runtime recovery** separately. These four decision layers help systems boot quickly while keeping services healthy when dependencies are slow or fail.
