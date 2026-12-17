# ENTRYPOINT, CMD, and Main Process Signal Handling

## Learning Objectives and Context

Within the **Secure Dockerfiles** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson examines how **`ENTRYPOINT`, `CMD`, `exec`/`shell` forms, and the PID 1 process** govern how containers start, receive signals, and terminate. Writing a proper Dockerfile does more than launch the app: it prevents `docker stop`, rolling updates, scale-downs, and Kubernetes Pod terminations from abruptly severing active requests, corrupting data, stranding child processes, hanging stale connections, or forcing operational pipelines to lean on `SIGKILL`/`--force` by default.

The module frames container security across the full lifecycle: **image design → build, vulnerability scanning, and SBOM → registry/release → Linux privileges and secrets → Pod/Kubernetes policies → runtime monitoring and incident response**. Here, the focus is the **main process lifecycle**: who holds PID 1, whether signals reach the application, whether the application shuts down within its time budget, and what evidence proves the lifecycle introduces no new availability, data integrity, or control risks.

Upon completion, learners can:

1. Distinguish `ENTRYPOINT`, `CMD`, `RUN`, `SHELL`, and `STOPSIGNAL`; explain exec/shell forms and command override behavior.
2. Identify PID 1 inside a container and explain why **signal forwarding**, **child reaping**, and **foreground execution** matter.
3. Write clean exec-form Dockerfiles, shell entrypoint wrappers using `exec "$@"` properly, and select minimal init tools when apps spawn child processes.
4. Design `SIGTERM`/`SIGINT` handlers and **graceful shutdown** for HTTP servers, queue workers, and stateful operations.
5. Distinguish `docker stop`/`docker kill`, Docker Compose stop settings, and Kubernetes' `preStop` → stop signal → grace period → `SIGKILL` sequence.
6. Design positive/negative tests confirming signals reach the target process, in-flight work finishes, child processes are reaped, shutdowns stay bounded, and restarts/rollbacks preserve integrity.
7. Connect lifecycle controls with non-root execution, seccomp/LSM, secret handling, resource limits, runtime monitoring, and incident response without mistaking shutdown handlers for absolute security boundaries.

> **Principle:** Standard containers should run **one main foreground process**, acting as PID 1 or supervised by a **deliberately chosen init/supervisor**. On termination, the platform must deliver stop signals to the target process, and the app must provide a **bounded, observable, recoverable** exit path. Never append `sleep` or `tail -f /dev/null` to keep a container alive after the app dies.

## 1. Container Process Model and Start–Stop Lifecycle

### 1.1. Containers Are Not Virtual Machines Running `systemd` by Default

On Linux, containers are process groups constrained by namespaces, cgroups, filesystems, and runtime policies. An isolated **PID namespace** presents a distinct process tree from the host. The first process in that namespace normally gets **container PID 1**, even though the host sees a different host PID. When that main process exits, the runtime normally considers the container stopped and tears down remaining processes per container lifecycle rules.

```mermaid
flowchart LR
    IMAGE[Image Config: Entrypoint / Cmd / StopSignal] --> RUNTIME[Docker / container runtime]
    RUNTIME --> MAIN[Main process: PID 1 in PID namespace]
    MAIN --> WORKER[Child process if any]
    STOP[Docker stop / kubelet Pod termination] -->|Stop signal + grace budget| MAIN
    MAIN -->|Stop new work, flush, drain work, exit| RUNTIME
    RUNTIME -->|Grace expires before exit| KILL[SIGKILL / forced termination]
```

This diagram shows the **desired flow**, without guaranteeing every child receives signals when PID 1 receives `SIGTERM`. Notifying, waiting on (`wait`), and cleaning up children is the responsibility of the **application, parent process, or init**. If PID 1 is a shell wrapper failing to forward signals, the app may never learn a stop was requested.

### 1.2. Three Distinct Phases

| Phase | Purpose | What to Observe |
| --- | --- | --- |
| **Startup** | Runtime launches main process with expected executable/args/env and privileges | Exact binary, UID/GID, cwd, PID 1, logs, readiness |
| **Steady state** | App serves requests/jobs and supervises child processes | No unintended daemonizing, no accumulating zombies, resource limits and health metrics |
| **Shutdown** | Runtime requests stop; app rejects new work, completes in-flight work, frees resources, exits | Signal recipient, total duration, clean commits/acks, exit code, whether `SIGKILL` occurred |

**Security perspective:** an app failing to exit cleanly risks `SIGKILL`, leaving half-finished transactions, duplicate message processing, truncated file writes, unreleased locks/leases, or stalled rollouts. This is primarily an **availability/integrity** risk, not automatically a container escape. Scope threat models accurately rather than treating every termination failure as a kernel breach.

### 1.3. `RUN` vs. `ENTRYPOINT` and `CMD`

- `RUN` executes **at image build time**, producing layers/artifacts rather than defining the container's runtime process.
- `ENTRYPOINT` defines the **primary executable** launched by runtime, suited for images acting as a dedicated executable/service.
- `CMD` supplies the **default command** when `ENTRYPOINT` is omitted, or **default arguments** appended to exec-form `ENTRYPOINT`, easily overridden at launch.
- `SHELL` sets the shell used by **shell-form** instructions per platform; it does not make exec-form interpolate shell variables.
- `STOPSIGNAL` sets the **default stop signal** in Docker image config where supported; it is not an app handler and adds no grace time.

Always review Dockerfiles against **final image config** after all `FROM` instructions, rather than scanning `ENTRYPOINT` lines alone. Base images may already set `ENTRYPOINT`/`CMD`, user, and working directory; redefining `ENTRYPOINT` can reset inherited `CMD` per Dockerfile semantics.

## 2. `ENTRYPOINT` and `CMD`: Separating Executable from Default Arguments

### 2.1. Recommended Exec-Form Pattern

```dockerfile
# Sample image assuming binary /opt/app/server exists.
WORKDIR /opt/app
USER 10001:10001
ENTRYPOINT ["/opt/app/server"]
CMD ["--listen", ":8080", "--log-format", "json"]
```

Launched with no extra args, the process receives **argv**:

```text
argv[0] = /opt/app/server
argv[1] = --listen
argv[2] = :8080
argv[3] = --log-format
argv[4] = json
```

Running `docker run image --listen :9090` **replaces default `CMD`** with the new arguments, keeping `/opt/app/server` as the executable while switching port to `9090` if supported. Changing the executable itself requires authorized runtime/CLI entrypoint overrides. Operators holding full Docker daemon access can override `ENTRYPOINT`, `CMD`, or `USER`: image config is a **default**, not authorization enforcement. Restrict deploy/API privileges and admission policies at the infrastructure layer.

### 2.2. Typical Interaction Table

| Final Dockerfile | Program Without Override | Running `docker run image EXTRA` | Notes |
| --- | --- | --- | --- |
| `CMD ["/app/server", "--listen", ":8080"]` | `/app/server --listen :8080` | Replaces **entire `CMD`** with `EXTRA` | Fits images allowing arbitrary main commands |
| `ENTRYPOINT ["/app/server"]` and `CMD ["--listen", ":8080"]` | `/app/server --listen :8080` | Keeps executable; `EXTRA` replaces `CMD` args | Standard service/executable with default args |
| `ENTRYPOINT ["/app/server", "--listen"]` and `CMD [":8080"]` | `/app/server --listen :8080` | `EXTRA` replaces `:8080` | Each arg must be a **JSON array element** |
| `ENTRYPOINT /app/server` (shell form) | Shell runs command per shell rules | `CMD`/CLI args **do not append like exec-form** | Prone to broken signal forwarding and overrides |
| `CMD /app/server --listen :8080` (shell form) | Shell runs command per shell rules | CLI command replaces `CMD` | Interposes a shell that may swallow `TERM` |

**Design rule:** use `ENTRYPOINT` for the **stable executable** and `CMD` for **overridable default arguments**. If an image serves as a multi-subcommand CLI tool, `CMD` can name the default command while still testing runtime signal handling.

### 2.3. `ENTRYPOINT` Is Not a Sequential Startup Script

`ENTRYPOINT` is not a process manager. Do not stuff database migrations, cron daemons, HTTP servers, and infinite sleep loops into `ENTRYPOINT` without clear process supervision. Short prep steps fit an **`exec`-ending entrypoint wrapper**; long-running or independent tasks belong in separate Jobs/containers/services with scoped budgets and privileges.

### 2.4. Why Inspect Inherited Base Images Too?

```dockerfile
# Review sample: base image might already define ENTRYPOINT or CMD.
FROM vendor/runtime:approved-tag
COPY ./server /opt/app/server
ENTRYPOINT ["/opt/app/server"]
# If default args are needed, declare CMD explicitly in this image.
CMD ["--listen", ":8080"]
```

Verify **final `Config.Entrypoint` and `Config.Cmd`** post-build. Setting `ENTRYPOINT` in a derived image resets inherited base `CMD` per Dockerfile rules; never assume base `CMD` remains intact or passes into your app. Swapping base images in the supply chain can silently alter user, binary paths, stop signals, and runtime behavior even if your Dockerfile stayed untouched.

## 3. Exec Form vs. Shell Form: Differences Impacting Signals

### 3.1. Exec Form (JSON Array)

```dockerfile
ENTRYPOINT ["/opt/app/server", "--foreground"]
CMD ["--listen", ":8080"]
```

Exec form specifies the executable and **each argument explicitly**. Runtime avoids wrapping in `/bin/sh -c`. Absent an init shim, the application can run directly as **container PID 1** and receive runtime stop signals directly.

Exec form **does not perform shell expansion** for `$PORT`, `${HOME}`, wildcards `*`, pipes `|`, `&&`, or redirects `>`. For instance:

```dockerfile
# WRONG if expecting shell to expand $PORT into a port number.
CMD ["--listen", "$PORT"]
```

The app receives literal string `$PORT`, unless **the app itself** parses environment variable references. Prefer reading env vars directly in app code, or use a minimal shell wrapper ending in `exec` with careful quoting and arg boundaries.

### 3.2. Shell Form

```dockerfile
# NEEDS REVIEW: normally executes via /bin/sh -c on Linux.
ENTRYPOINT /opt/app/server --foreground
```

Shell form invokes the platform's default shell, typically `/bin/sh -c` on Linux. Commonly, **the shell becomes PID 1 while the app runs as a child**. Shells do not reliably forward stop signals to children by default; the app misses `SIGTERM`, Docker waits out the grace period, and `SIGKILL` kills the container without cleanup. Some shells optimize simple single commands via `exec`, so never assert `sh -c` always leaves a parent process in every shell—**inspect the live process tree**.

```mermaid
flowchart TD
    A[Docker stop sends SIGTERM to PID 1] --> B{Who is PID 1?}
    B -->|App directly, with handler| C[App drains / flushes / exits]
    B -->|Shell wrapper without exec| D[Shell may fail to forward TERM]
    D --> E[Child app keeps running / unaware of stop]
    E --> F[Grace expires: SIGKILL]
    B -->|Proper init/supervisor| G[Forwards signal + reaps children]
    G --> C
```

**Important:** using exec-form `ENTRYPOINT ["sh", "-c", "..."]` **still launches a shell**; changing JSON syntax does not solve PID 1 if the shell fails to `exec` or manage children. When shell variable logic is unavoidable, end with **`exec <program>`**.

### 3.3. `SHELL` and Shell Availability

```dockerfile
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN some-build-command | another-build-command
```

`SHELL` helps **build-time shell `RUN` instructions**, yet never enables shell expansion on exec-form entrypoints or fixes shell-form shutdown behavior. On **distroless/scratch** images lacking `/bin/sh`, shell-form `ENTRYPOINT` or `/bin/sh`-shebang scripts fail to start; invoke the binary directly or bundle an approved init binary if required.

### 3.4. Comparing Three Configurations Running an HTTP Service

| Configuration | Expected Main Process | Signal Handling | Assessment |
| --- | --- | --- | --- |
| `ENTRYPOINT ["/app/server"]` | Server is PID 1 | Receives runtime signals directly; app needs handler | **Preferred** for single-process servers |
| `ENTRYPOINT ["/entrypoint.sh"]` ending in `exec /app/server "$@"` | Shell replaced by server | App receives signals directly after `exec` | **Good** if short prep needed and shell exists |
| `ENTRYPOINT ["/entrypoint.sh"]` running `/app/server & wait` without traps/supervision | Shell is PID 1, app is child | May fail to forward signals or reap children | **Fix** or adopt a real init |

**Never mark PASS from code review alone:** verify live PID 1, signal delivery, exit timing, and child processes inside the **final built container**.

## 4. PID 1 in Linux PID Namespaces: Signals and Orphan Processes

### 4.1. How Is PID 1 Special?

In a Linux PID namespace, PID 1 acts like that namespace's init process: it anchors the namespace lifecycle, bears responsibility for **reaping terminated child processes** (`wait`), and follows **special kernel signal-disposition rules**. For signals whose default action is termination, the kernel suppresses that default termination on namespace PID 1 unless PID 1 explicitly installs a signal handler. Consequently, a binary that “exits cleanly on TERM” as a normal process **must not be assumed** to behave identically as PID 1.

An application running directly as PID 1 must:

- **Register explicit handlers** for the runtime stop signal (commonly `SIGTERM`) or verify PID 1 shutdown behavior.
- **Stop accepting new work**, close or transition connections cleanly, finish in-flight work within budget, and exit with a clear code.
- **Manage spawned child processes** by reaping them or running under a dedicated init/supervisor.
- **Never daemonize/fork into background and exit PID 1**, or container runtimes treat the container as stopped while workers are still busy.

`SIGKILL` **cannot be caught, ignored, or delayed by app handlers**. Neither can `SIGSTOP`. Never build shutdown logic relying on catching `SIGKILL`; design crash-safe rollback/recovery for abrupt kills.

### 4.2. Zombie and Orphan Processes

When a child exits, its parent must `wait` to collect its exit status; un-reaped children remain as **zombies** (consuming zero CPU while holding process-table entries). When a parent exits first, orphaned descendants reparent to the namespace init/subreaper. If container PID 1 never reaps, zombies accumulate and can exhaust PID limits under load.

```mermaid
flowchart TD
    PID1[PID 1: entrypoint / app / init] --> P[Child worker]
    P --> GC[Grandchild converter]
    GC -->|exits| Z[Zombie awaiting parent wait]
    P -->|exits without reaping child| ORPHAN[Grandchild/orphan reparented]
    ORPHAN --> PID1
    PID1 -->|proper wait/reap| CLEAN[Reclaims exit status, frees PID table]
```

This illustrates common cases; whether a child lives long enough to orphan depends on timing and app supervision. **Reaping differs from signal forwarding:** an init can handle both; an app might forward TERM while forgetting `wait`, or `wait` properly without forwarding TERM to workers.

### 4.3. Foreground Processes and Exit Codes

Run container servers in the **foreground** (e.g., Nginx `daemon off;`). Never use legacy init scripts that fork a background daemon and exit `0`: runtimes terminate the container immediately once PID 1 exits.

Exit codes provide operational signals: `0` usually denotes clean shutdown, while non-zero signals failure per app contract. Values **137** (`128+9`) or **143** (`128+15`) often reflect `SIGKILL`/`SIGTERM` in shell/runtime conventions, yet **are not sole proof of cause**. `OOMKilled` requires inspecting container state, kernel/cgroup logs, and runtime events; apps can also exit with those numbers themselves. Correlate **multiple evidence sources** before attributing signal senders.

### 4.4. When Is the Server Actually PID 1?

Do not guess solely from `ENTRYPOINT ["/app/server"]`: runtimes inject init shims under `docker run --init`, shebang wrappers spawn interpreters, supervisors may take PID 1, or Pod specs may override commands. Inspect **image configs, container creation flags, live process trees, and process logs**.

## 5. Common Signals and How Docker Stops Containers

### 5.1. Distinguishing Related Signals

| Signal / Mechanism | Common Meaning | Behavior to Design | What Not to Infer |
| --- | --- | --- | --- |
| `SIGTERM` | Polite termination request; Docker Linux default | Catch signal, reject new work, drain/flush, exit within budget | Does not reach all child processes automatically |
| `SIGINT` | Interrupt signal from terminal/Ctrl+C | Share graceful shutdown path with TERM where appropriate | Not every orchestrator uses SIGINT to stop |
| `SIGQUIT` | Program-specific; some servers gracefully shut down, others core-dump | Select only if verified by app docs and tests | Never swap TERM for QUIT arbitrarily on Go/Python apps |
| `SIGHUP` | Used by some daemons to reload configuration | Handle only if app defines reload semantics | Not a universal container restart signal |
| `SIGKILL` | Kernel-forced kill with zero userspace cleanup | Design data/recovery to survive abrupt kills | Cannot be trapped or handled |
| `SIGCHLD` | Child state change/exit notification | Parent/init uses it to trigger `wait`/reap | Receiving SIGCHLD does not reap zombies automatically |

**Windows containers** use distinct termination mechanisms and process APIs; SIGTERM/PID namespace behavior in this lesson applies specifically to **Linux containers**. Never extrapolate verbatim to Windows hosts or runtimes lacking Linux PID namespaces.

### 5.2. `docker stop` Flow

On Docker Engine Linux, `docker stop` sends the **configured stop signal** to the main process, waits the **grace timeout**, then sends `SIGKILL` if still alive. Without `STOPSIGNAL` or runtime overrides, `SIGTERM` is typical. Docker's documented default timeout is commonly **10 seconds for Linux containers** unless configured otherwise via runtime/CLI. Never assume that number applies to Kubernetes, Compose, or custom daemons.

```mermaid
sequenceDiagram
    participant O as Operator / orchestrator
    participant D as Docker daemon/runtime
    participant P as Container PID 1
    O->>D: docker stop / stop request
    D->>P: StopSignal (typically SIGTERM)
    Note over D,P: Grace timeout countdown begins
    alt App handles signal and exits in time
      P->>P: Stop new work, drain, flush, reap
      P-->>D: Exit code / process exited
      D-->>O: Stop complete
    else App still alive at deadline
      D->>P: SIGKILL (uncatchable)
      D-->>O: Forced stop
    end
```

`docker kill --signal=TERM` or `docker kill --signal=KILL` **differs** from graceful stopping with a timeout; `docker kill` defaults to `SIGKILL` unless flagged otherwise. Never test graceful shutdown using default `docker kill`.

### 5.3. `STOPSIGNAL` Is Default Metadata, Not a Forwarding Mechanism

```dockerfile
FROM example/runtime:approved-tag
COPY ./server /opt/app/server
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["/opt/app/server"]
```

`STOPSIGNAL` specifies which signal Docker sends on stop; runtimes permit overrides via `--stop-signal` or orchestrator config. **Adding `STOPSIGNAL SIGTERM` never fixes a shell wrapper** acting as PID 1 without signal forwarding. The app still needs signal handlers and shutdown logic.

For servers like Nginx documenting `SIGQUIT` for graceful shutdown, set `STOPSIGNAL SIGQUIT` only after verifying **binary, config, runtime, and endpoint behavior**. Never swap away from TERM merely to mask a broken shell entrypoint.

### 5.4. Timeouts Must Exceed the Real Shutdown Budget

Suppose an HTTP service needs up to 3s for traffic drain, 20s for in-flight requests, and 4s to flush telemetry/close connections. Theoretical total is **27 seconds**, excluding runtime lag, `preStop` hooks, or CPU scheduling jitter. With a 10s Docker stop timeout, the service hits `SIGKILL` mid-cleanup.

Example inside an **authorized lab container**:

```bash
# Replace secureapp:lab with your lab-built image.
# Assign dedicated stop budget at container creation.
docker run -d --name secureapp-signal-lab \
  --stop-timeout 40 \
  -p 127.0.0.1:18080:8080 \
  secureapp:lab

# Send stop signal and wait up to configured timeout.
docker stop --timeout 40 secureapp-signal-lab

# Read post-stop state before removing container.
docker inspect secureapp-signal-lab \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'
docker logs secureapp-signal-lab

# Remove only this lab's test container.
docker rm secureapp-signal-lab
```

Docker CLI `--timeout` is the **wait limit before forced termination**, not an ironclad execution guarantee under all host conditions. **Never run `docker stop` on production containers outside change windows** merely to observe signals. Compose and Kubernetes configure budgets and signals separately; test on real target deployments.

### 5.5. Forced Shutdowns from OOM and Node Failures

Apps can die without receiving `SIGTERM` during **OOM kills**, node power loss, kernel crashes, runtime failures, or forced deletions. Under those failures, `finally`, `defer`, signal handlers, and `preStop` **never run**. Build systems with atomic transactions, idempotency, properly ordered message acknowledgments, WAL/backups/restores, and safe retries. Graceful shutdown **reduces routine disruption**; it never replaces crash recovery.

## 6. Shell Entrypoint Scripts: Use `exec` to Keep the Signal Path Direct

### 6.1. Correct Wrapper Pattern for a Foreground App

Suppose an image ships `/opt/app/server` supporting `--listen` and `--log-format`, needing `APP_PORT` from the environment while the binary lacks direct env var parsing. A **minimal** shell wrapper:

```sh
#!/bin/sh
set -eu

# Variable supplied by controlled runtime config.
# Permit only policy-compliant ports; default shown as example.
port="${APP_PORT:-8080}"

# exec REPLACES shell with server; "$@" preserves CMD argument boundaries.
exec /opt/app/server --listen ":${port}" "$@"
```

Matching Dockerfile:

```dockerfile
FROM example/runtime-with-sh:approved-tag
WORKDIR /opt/app
COPY --chown=0:0 --chmod=0555 ./server /opt/app/server
COPY --chown=0:0 --chmod=0555 ./entrypoint.sh /usr/local/bin/entrypoint.sh
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--log-format", "json"]
```

Once `exec` runs, **the shell disappears as an intermediate parent**; the app takes over the namespace PID and receives `SIGTERM` directly from runtime. `"$@"` preserves every argument verbatim across whitespace—unlike unquoted `$@`, `$*`, or `"$*"`, which mangle argument splitting.

**Preconditions:** `/bin/sh` must exist matching the shebang, the script needs execute bits without `CRLF` line endings breaking Linux shebangs, and the binary must accept those flags. If the binary reads `APP_PORT` natively, **prefer `ENTRYPOINT ["/opt/app/server"]` directly** and drop the wrapper.

### 6.2. Faulty Wrapper Patterns to Spot

```sh
#!/bin/sh
# ANTI-PATTERN: shell omits exec, likely swallowing TERM.
/opt/app/server --listen :8080
```

```sh
#!/bin/sh
# ANTI-PATTERN: app backgrounds, shell waits without proven signal forwarding
# or child lifecycle handling.
/opt/app/server &
wait
```

```sh
#!/bin/sh
# ANTI-PATTERN: shell backgrounds child then stays alive after child crashes.
/opt/app/server &
tail -f /dev/null
```

Notably, `ENTRYPOINT ["/bin/sh", "-c", "/opt/app/server"]` **is not equivalent** to `ENTRYPOINT ["/opt/app/server"]`. If a shell must run a command string before `exec`, check **how `CMD`/CLI arguments bind into `sh -c`**: the first argument after the command string populates `$0`, rather than appending like direct exec. Dedicated wrapper scripts using `"$@"` are clearer and easier to test.

### 6.3. Avoid Long Migrations Inside PID 1 Wrappers

Patterns like `migrate-database && exec app` risk long-running startup delays, incompatible schema shifts across scaling replicas, missing secret scoping, prolonged locks, painful rollbacks, and absent signal handling during migration. On Kubernetes, extract schema migrations into dedicated **Jobs or locked/idempotent release steps** rather than letting every app replica migrate schemas.

If brief initialization before `exec` is unavoidable, keep it **fast, bounded by timeouts, idempotent, logged, and signal-tested**. Never enable `sudo`, rootful sockets, or `privileged` mode just for init commands unneeded at runtime.

### 6.4. When Scripts Must Supervise Children, `exec` Alone Fails

If multiple processes genuinely coexist (e.g., app + converter + cron), `exec` into one leaves the rest unsupervised. Writing POSIX shell `trap` handlers to forward signals and `wait` cleanly is notoriously race-prone (signal arrival races, background jobs, interrupted `wait`, process groups, exit codes). In production, **split into separate containers/workloads** or use a tested init/supervisor.

## 7. When Is a Minimal Init Like Tini or `--init` Needed?

### 7.1. Three Lifecycle Architectures

| Architecture | Who Is PID 1? | When Appropriate | Common Pitfalls |
| --- | --- | --- | --- |
| **Direct app** | Main HTTP server/worker | App handles signals and manages its own children | Spawning unmanaged/grandchildren risks zombies or orphans |
| **Minimal init + app** | Init like Tini; app is child | App/SDK spawns processes needing signal forwarding and zombie reaping | Init does not implement app graceful drain or data commits |
| **Multi-service supervisor** | Full init/supervisor | Image strictly must couple multiple interdependent daemons | Complex; hides per-service health/restarts; avoid replacing orchestration |

Tini, `dumb-init`, or suitable inits perform **signal forwarding, child reaping, and exit-status propagation** per documented flags. On Docker Engine, `docker run --init` injects an init at runtime where supported; that is a **runtime flag**, not a Dockerfile instruction. When baking an init into an image, fetch from trusted sources, verify version/architecture/digest, and run least-privileged.

```bash
# LAB example; requires Docker daemon supporting --init.
# Avoid testing in production solely to inspect process trees.
docker run -d --name lifecycle-init-lab \
  --init --stop-timeout 40 \
  secureapp:lab

# Inspect container process tree via Docker where runtime/OS supports it.
docker top lifecycle-init-lab

docker stop --timeout 40 lifecycle-init-lab
docker rm lifecycle-init-lab
```

Illustrative pattern when bundling a vetted init binary:

```dockerfile
# Illustrative only after /sbin/tini is sourced from trusted provenance.
ENTRYPOINT ["/sbin/tini", "--", "/opt/app/server"]
CMD ["--listen", ":8080"]
```

With Tini, **`-g`** forwards signals to the entire **process group** per Tini docs, yet think carefully before enabling: helpers/children receive simultaneous signals, potentially disrupting app-coordinated teardown. Never enable flags blindly as “best practice” without inspecting your process tree. *Subreaper* behavior also carries hierarchy conditions—verify against your exact version's documentation.

### 7.2. An Init Does Not Guarantee Graceful Shutdown

An init forwards `SIGTERM` cleanly, yet if the app **ignores closing connections or committing transactions**, runtime still kills it at deadline. Prove graceful shutdown with **application-level evidence**: readiness transitions false, new jobs stop arriving, active requests finish, zero unintended data loss/duplication occurs, and container exits cleanly inside budget.

### 7.3. In-Image Init vs. Kubernetes `initContainers`

Standard Kubernetes **`initContainers`** run setup tasks **before** main containers start; they **do not** remain running as PID 1 forwarding signals during main container lifecycles. Nor does Kubernetes provide a universal PodSpec equivalent to Docker `--init` across runtimes. For an init inside a Linux Kubernetes container, bundle an init binary in the image or let the app manage its own children; validate against cluster OCI/CRI/runtime policies.

Kubernetes native sidecars implemented as **restartable init containers** (`restartPolicy: Always`) have dedicated lifecycle ordering rules; never confuse them with PID 1 init shims like Tini. Similar naming does not imply shared signal-forwarding roles.

### 7.4. One Primary Process Is a Goal, Not a Ban on All Subprocesses

“One process per container” simplifies **lifecycle, health, scaling, and privileges**, rather than banning threads or worker subprocesses (e.g., `ffmpeg`, headless Chromium, worker pools). Whenever children exist, clarify:

1. Does the foreground main process **know immediately when the platform requests stop**?
2. Which children stop immediately vs. finishing within budget?
3. Who signals/kills children and calls `wait` to free PIDs?
4. If a child hangs past deadline, who force-terminates and logs it?
5. If the parent crashes, how does recovery avoid duplicate jobs or orphaned workers?

## 8. Graceful Shutdown Is an Application Protocol, Not Just `signal.Notify`

### 8.1. Deliberate Teardown Sequence

A stateful/DB-backed HTTP API should follow:

1. **Receive stop signal**, logging **start timestamp** and reason if known.
2. **Flip readiness to unready** so orchestration stops routing fresh traffic. Note that readiness/EndpointSlice updates are **not instantaneous across every dataplane**.
3. **Drain connections / stop accepting new work**; include a measured short transition window rather than arbitrary huge sleeps.
4. **Await in-flight work** within a hard budget. Cancel/roll back unfinished work per app semantics.
5. **Commit/roll back transactions**, flush bounded logs/telemetry, close DB/network/consumers, release locks/leases cleanly.
6. **Reap children and exit** before Docker/kubelet grace expires; emit duration and unfinished-work metrics.

```mermaid
sequenceDiagram
    participant C as Client / queue
    participant O as Orchestrator
    participant A as App PID 1
    participant DB as Database / state store
    O->>A: SIGTERM / stop signal
    A->>A: readiness=false, record shutdown start
    Note over O,A: Async routing updates; grace ticking down
    A->>C: Stop taking new work / drain connections
    A->>DB: Finish or roll back active work
    DB-->>A: Commit / rollback result
    A->>A: Close, wait children, flush bounded telemetry
    A-->>O: Exit before deadline
```

No single `sleep 5` fits all clusters. Measure **EndpointSlice/load-balancer propagation delay**, connection types (HTTP/1.1 keep-alive, HTTP/2, WebSocket/gRPC, long-lived TCP), request latencies, and stop budgets. `preStop sleep` is merely a transition buffer consuming grace budget—never a replacement for **app signal handlers**.

### 8.2. Budget Shutdowns Before Configuring Timeouts

**Hypothetical** budget for an API:

| Item | Illustrative Max Budget | What to Measure |
| --- | --- | --- |
| Routing/readiness transition | 3 seconds | Actual EndpointSlice / load balancer propagation |
| Completing in-flight requests/DB work | 22 seconds | P99 latency and longest accepted job |
| Closing connections, flushing logs, reaping | 4 seconds | Shutdown callbacks, log/event delivery |
| Runtime/network overhead + margin | 6 seconds | Scheduling jitter and observability |
| **Planned total** | **35 seconds** | Set grace ≥ 35s matching test conditions |

With Kubernetes `terminationGracePeriodSeconds: 40` or Docker 40s timeout, **internal deadlines must stay strictly smaller** to preserve margin. If `preStop` sleeps 15s, that time **comes out of the grace period** rather than adding on top. For legitimate 5-minute batch jobs, avoid endless grace periods: adopt **job queues/checkpoints** and clean requeuing instead of holding Pods terminating indefinitely.

### 8.3. Readiness vs. Liveness and Startup

| Mechanism | Purpose | Shutdown Evaluation |
| --- | --- | --- |
| **Readiness** | Tells Service/router whether Pod should accept new traffic | App flips readiness false while draining, accounting for propagation lag |
| **Liveness** | Tells kubelet whether app wedged and needs restart | Never treat normal draining as liveness failure |
| **Startup probe** | Gives slow-booting apps initialization time | Unrelated to post-startup `SIGTERM` handling |
| **Docker `HEALTHCHECK`** | Reports container health via image command | Not a signal handler and does not signal child processes |

In Kubernetes, **Pod Terminating/EndpointSlice `ready=false`** and the **app readiness endpoint** interact asynchronously. During rolling deploys with long-lived connections, verify both in-flight completion and whether residual traffic hits the Pod briefly while endpoints converge.

### 8.4. Queue Workers: Commit and Acknowledge in the Right Order

Message-consuming workers receiving TERM must **stop polling new messages** and finish or checkpoint active items within budget. **Acknowledge** only after results persist durably per queue/DB contract; if time runs out, allow broker redelivery or explicit requeue/retry. Since redelivery also happens during crashes, handlers must be **idempotent** or use deduplication keys.

| Scenario | Risk on Improper Stop | Proper Design |
| --- | --- | --- |
| Ack before DB commit | Message lost without persisted data | Durable commit first, then ack per broker semantics |
| Killed between DB commit and ack | Redelivery causes duplicate side effects | Idempotency keys, dedupe, or transactional outbox |
| Worker keeps polling after TERM | Overruns grace, misses clean exit | Stop consumer/polling; drain bounded in-flight items |
| File export interrupted mid-write | Readers consume truncated files | Write temp file, fsync/atomic rename if FS supports, checksum/commit marker |
| Child converter still running | Orphan/zombie, missing output | Parent signals/cancels process group + waits, or uses proper init |

**Do not treat `SIGTERM` as automatic database rollback.** Signal handlers should avoid mutating complex resources directly in unsafe contexts; notify the main loop or framework lifecycle hook to coordinate transactions, contexts, and deadlines consistently.

### 8.5. Protecting Data and Secrets During Shutdown

Never dump JWTs, passwords, client private keys, or SQL bind parameters in shutdown logs. Prevent “debug flushes” from writing sensitive env/heap dumps to disk by default. For rotating secrets, shutdown handlers must handle revoked credentials cleanly rather than assuming tokens outlive all draining requests. For stateful services, test crash consistency even without TERM.

## 9. Hands-On Example: Go HTTP Server Handling `SIGTERM` with Bounded Shutdown

### 9.1. Purpose of the Example

This **single-process** HTTP server includes `/readyz`, a simulated `/work` task, `SIGTERM`/`SIGINT` handlers, a brief routing transition window, and a hard shutdown deadline. It demonstrates why `ENTRYPOINT ["/app/server"]` requires matching **application logic**, not just Dockerfile syntax.

This is a **lab example**: it omits TLS, authorization, DBs, queues, and production tracing—never expose it directly as a public API. Real services must tie readiness to critical dependencies and size timeouts to SLOs.

```go
package main

import (
    "context"
    "errors"
    "flag"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "sync/atomic"
    "syscall"
    "time"
)

func main() {
    listen := flag.String("listen", ":8080", "HTTP listen address")
    flag.Parse()

    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        // Process stays alive while draining; do not report liveness failure.
        _, _ = w.Write([]byte("alive"))
    })
    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        _, _ = w.Write([]byte("ready"))
    })
    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        // Simulated 3s task; cancels if client/request context cancels.
        select {
        case <-time.After(3 * time.Second):
            _, _ = w.Write([]byte("work complete"))
        case <-r.Context().Done():
            return
        }
    })

    server := &http.Server{
        Addr:              *listen,
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
        IdleTimeout:       30 * time.Second,
    }

    serveErr := make(chan error, 1)
    go func() { serveErr <- server.ListenAndServe() }()

    signalCtx, stopSignals := signal.NotifyContext(
        context.Background(), syscall.SIGTERM, syscall.SIGINT,
    )
    defer stopSignals()

    select {
    case err := <-serveErr:
        // Exit immediately on startup/listener error instead of hanging for SIGTERM.
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("http server error: %v", err)
        }
        return
    case <-signalCtx.Done():
        log.Print("stop signal received")
    }
    stopSignals() // Restore default signal behavior; avoid infinite signal trapping.

    // Give readiness probe time to observe draining state.
    ready.Store(false)
    time.Sleep(2 * time.Second) // Illustrative only; measure and tune in staging.

    shutdownCtx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
    defer cancel()

    if err := server.Shutdown(shutdownCtx); err != nil {
        log.Printf("graceful shutdown incomplete: %v", err)
        _ = server.Close() // Force-close remaining connections.
        os.Exit(1)
    }

    fmt.Println("graceful shutdown complete")
}
```

**Important nuances of this example:**

- `http.Server.Shutdown` closes listeners and waits for **active connections** to become idle per Go stdlib semantics within the context deadline. **Hijacked connections** (e.g., certain WebSocket implementations) and custom long-lived streams need dedicated teardown.
- `ready.Store(false)` switches `/readyz` to `503` without **immediately updating Kubernetes EndpointSlices**. The 2s pause is illustrative; measure real cluster propagation and reserve margin in grace budgets.
- `/work` simulates 3s of work respecting `r.Context()`; real apps must manage DB transactions, queue acks, and cleanup rather than `time.After`.
- `os.Exit(1)` exits immediately **skipping `defer`s**; on timeout, this sample intentionally exits non-zero after `server.Close()`. Real apps should emit bounded metrics/evidence before exiting.
- `SIGKILL`, OOM, or node crashes still bypass shutdown code entirely; design data integrity to withstand abrupt death.
- Because this code does not track child processes, any SDK/framework spawning subprocesses needs explicit process supervision.

### 9.2. Multi-Stage Dockerfile for the Go Server

```dockerfile
# syntax=docker/dockerfile:1
# Illustrative sample; production CI must pin approved base digests.
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build \
    -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
WORKDIR /opt/app
COPY --from=build --chown=0:0 --chmod=0555 /out/server /opt/app/server
USER 65532:65532
STOPSIGNAL SIGTERM
EXPOSE 8080
ENTRYPOINT ["/opt/app/server"]
CMD ["--listen", ":8080"]
```

Assumes repository contains `go.mod`, `go.sum`, and `./cmd/server`. The final image **lacks a shell**, making exec-form ideal. Production builds require exact target architecture, dependency pinning, SBOM/scanning/provenance, and base image digests per policy; tags here illustrate structure only. `STOPSIGNAL SIGTERM` picks the signal, while the **Go handler actually executes graceful shutdown**.

**Security ties:** runtime uses a non-zero UID and root-owned read-only binary. Even so, if the app suffers RCE it can still read mounted secrets or abuse over-privileged Kubernetes API tokens. Production clusters need seccomp, minimal capabilities, network policies, scoped ServiceAccounts/RBAC, and runtime monitoring.

### 9.3. Testing the App Against a Chosen Stop Budget

In an authorized lab with Docker daemon and the image built as `go-lifecycle:lab`:

```bash
# Start container without --rm so post-stop status remains inspectable.
docker run -d --name go-lifecycle-lab \
  --stop-timeout 40 \
  --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -p 127.0.0.1:18080:8080 \
  go-lifecycle:lab

# Confirm app readiness.
curl --fail http://127.0.0.1:18080/readyz

# From a second terminal, call /work while stop is triggered.
curl --fail http://127.0.0.1:18080/work

# Trigger stop with explicit grace period.
docker stop --timeout 40 go-lifecycle-lab

# Inspect logs, exit status, and runtime termination reason.
docker logs go-lifecycle-lab
docker inspect go-lifecycle-lab \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

# Clean up only this lab's container.
docker rm go-lifecycle-lab
```

This describes a **two-terminal scenario**, not a synchronized script running `/work` and `stop` concurrently; testing in-flight completion reliably requires timing coordination or an automated test harness. **Expected:** signal reaches app, logs record shutdown start, app exits within budget; active `/work` completes cleanly if client keeps connection open. Verify recorded timestamps, HTTP responses, and container events before marking `PASS`—never rely solely on seeing `graceful shutdown complete` if real requests were dropped.

## 10. Multi-Process Apps: Subprocesses, Cron, Converters, and Jobs

### 10.1. One Main Process Can Still Spawn Children

Services often spawn `ffmpeg`, headless browsers, PDF converters, `git`, native helpers, or worker pools. Exec-form in the Dockerfile only ensures **Docker didn't inject a wrapper shell**; it **does not guarantee** the app manages subprocesses spawned by SDKs or scripts.

Classify child processes when designing shutdown:

| Child Type | Shutdown Duty | Consequence If Missed |
| --- | --- | --- |
| Per-HTTP-request child | Finish if within budget; otherwise cancel and clean | Broken requests, partial files/outputs |
| Checkpointed/queued batch job | Stop fetching new work; checkpoint/ack against durable storage | Lost jobs or duplicate runs from premature ack |
| Long-lived helper (proxy/converter pool) | Signal in order and wait for exit | Orphans, zombies, dropped telemetry/connections |
| Frequent short-lived children | Reap upon exit; cap concurrency | Zombie buildup or PID exhaustion |
| Untrusted plugin/code child | Constrain privileges/cgroup/syscalls and process tree | Resource exhaustion, unexpected runtime actions |

### 10.2. Why `kill $(jobs -p)` Alone Usually Fails

Shell job control tracks only direct shell jobs; grandchildren can daemonize, change process groups, or reparent. Killing an entire group carelessly hits unintended processes or misses workers that started new sessions. PIDs also wrap/reuse in poorly written scripts. Production supervisors must handle **process hierarchies/groups/sessions**, scoped signals, `wait` reaping, and timeout fallbacks—never run broad `killall`/`pkill` patterns on hosts.

**Simpler path:** split independent services into **separate containers/Pods** with isolated health/resources/scaling, or adopt a tested init/supervisor. If subprocesses are core app logic, **manage lifecycles via language process APIs** (Go `exec.Cmd`, Python `subprocess.Popen`, Java `ProcessHandle`, etc.) bound to context deadlines.

### 10.3. Child Reaping and PID Resource Limits

PID/cgroup limits and resource quotas remain necessary even when reaping works cleanly, because bugs or RCE can fork rapidly during execution. In Kubernetes, CPU/memory `resources.limits` do not automatically cap PIDs across all clusters; verify node/kubelet PID limits per platform policy. Never grant `--privileged` or host PID visibility just to watch children; use platform-approved runtime observability tools.

### 10.4. When Children Process Sensitive Data

Stop signals do not guarantee children scrub temp files or credentials. Use **per-request temp directories** with tight owners/modes, keep secrets off command-line arguments (visible in process listings), and enforce cleanup timeouts. For exports, **write temp files on the same filesystem and atomically rename where supported** post-checksum/commit; if killed before rename, ensure readers ignore incomplete temp files and sweep them per policy.

## 11. Kubernetes Pod Termination: Coordinating App, Kubelet, and Traffic

### 11.1. Standard Graceful Termination Sequence

When a Pod undergoes graceful deletion, Kubernetes records the grace deadline and kubelet executes teardown on the node. Normally:

1. Pod enters **Terminating**; control plane and EndpointSlice propagate termination **asynchronously**. Terminating endpoints drop from normal ready endpoints, yet active connections or dataplane lag may keep delivering traffic briefly.
2. If the container specifies a **`preStop` hook** and grace period > 0, kubelet executes the hook **before** asking the container runtime to send the stop signal. **The grace clock starts before `preStop`**, not after it finishes.
3. Runtime delivers the stop signal to **each container's main process**, typically `SIGTERM`, though runtimes may honor image `STOPSIGNAL` and newer clusters may support `lifecycle.stopSignal` per feature flags.
4. Apps handle the stop signal, drain, finish work, and exit. Normal containers lack guaranteed inter-container stop ordering; Kubernetes **native sidecars** (`restartable init containers`) follow explicit stop ordering where supported.
5. Upon grace expiration, kubelet/runtime performs **forced termination** of surviving processes via `SIGKILL` per implementation; Pod deletion completes once termination is confirmed.

**Common default** `terminationGracePeriodSeconds` is **30 seconds** unless overridden by Pod/config/delete flags. Do not confuse this with Docker Engine Linux's ~10s default. Kubelet/CRI behavior varies by version and node state; measure on your actual cluster.

```mermaid
sequenceDiagram
    participant API as Kubernetes API / controller
    participant K as Node Kubelet
    participant H as preStop hook (if defined)
    participant C as Container PID 1
    participant E as EndpointSlice / traffic dataplane
    API->>K: Pod deletion with grace budget
    API->>E: Mark terminating / ready=false (async)
    opt Container defines preStop
      K->>H: Run hook while grace clock ticks
      H-->>K: Hook finishes
    end
    K->>C: Runtime sends stop signal
    C->>C: App readiness=false, drain, cleanup
    C-->>K: Exits within grace
    Note over K,C: If deadline expires with process alive: SIGKILL
```

Never assume `preStop` always finishes before EndpointSlice updates or vice versa at a fixed millisecond; both exhibit **independent latency and execution conditions**. **Forced deletion** and node failures carry far weaker guarantees than graceful termination; apps need crash recovery.

### 11.2. Kubernetes Manifest Matching the Go Example

```yaml
# LAB manifest; replace placeholder image digest with real verified digest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lifecycle-api
  template:
    metadata:
      labels:
        app: lifecycle-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/security-lab/lifecycle-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
              name: http
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

This manifest **omits `preStop`** because the app already implements handlers and readiness. When connection draining requires extra coordination, operators can add a **lightweight, idempotent, least-privilege hook**, **count its runtime inside `terminationGracePeriodSeconds`**, and re-test. On shell-less distroless images, **never assume** `preStop.exec: ["sh", "-c", "sleep 5"]` works; use an existing executable or HTTP hook/app logic.

`REPLACE_WITH_REAL_DIGEST` is invalid; adapt namespace `security-lab`, probe paths, and resource budgets to real services. Kubernetes probes and process lifecycle **never replace** TLS, application authorization, NetworkPolicies, and image provenance. Test cluster compatibility/policies before deploying.

### 11.3. When `preStop` Helps and Where It Commonly Fails

**Helpful** when legacy apps need a “start draining” trigger they cannot handle internally, or need explicit state transitions prior to TERM. Avoid:

- `preStop` sleeping 30s inside a 30s Pod grace, starving the app of flush/close time.
- `preStop` calling flaky external services that hang until grace expires.
- `preStop.exec` invoking `bash`/`curl` missing from distroless images.
- Placing the hook on a sidecar instead of the app needing drain, or exposing unauthenticated public HTTP drain hooks vulnerable to external DoS.
- Assuming hooks **always execute** even during node power loss, crashed processes, or forced deletions.

Kubernetes docs specify `preStop` completes before TERM is sent in graceful paths, while Pod grace starts beforehand. While some implementations grant a tiny grace extension if a hook runs up to the limit, **never design around that extension**.

### 11.4. Readiness, EndpointSlice, and Connection Draining

During Pod termination, EndpointSlice may retain the endpoint as terminating with **`ready: false`** for new routing; `serving` may indicate whether existing connections remain served per version/implementation. EndpointSlice and load-balancer/CNI/kube-proxy propagation is **asynchronous**. Apps must tolerate brief residual requests arriving just after TERM or while routes drain.

Common strategy:

- TERM handler flips app **unready**, holds listener for a staging-measured drain window if needed, then stops accepting new connections and awaits in-flight work.
- Configure Service/proxy timeouts/keep-alives; verify client retries/idempotency on connection resets.
- Define protocol-specific teardown for gRPC streams, WebSockets, queue consumers, and large uploads—HTTP `Shutdown` alone is insufficient.
- Track **5xx/reset rates, in-flight request completion, P99 shutdown duration, and forced termination rates** during rollouts.

Never slap `sleep 10` on startup or shutdown and claim zero-downtime. Drain quality spans **app code, Service routing, load balancers, deployment strategy, and client behavior**.

### 11.5. Sidecars: Do Not Rely on Implicit Stop Ordering

For regular containers inside one Pod, never rely on an **implicit TERM order**; if the main app needs a proxy/telemetry sidecar alive until flush completes, design explicit lifecycle coordination and verify on target runtime. With Kubernetes **native sidecars** (`restartable init containers`) where supported, kubelet delays stopping sidecars until after main containers exit, in reverse declaration order. **Never assume this behavior applies to arbitrary containers merely named `sidecar`.**

If the main app burns the whole grace budget, sidecars still risk forced termination, dropping final telemetry or cleanup. Use bounded flushing, external logging, and crash-safe fallbacks.

### 11.6. Custom Stop Signals in Kubernetes Require Feature Verification

Image `STOPSIGNAL` may be honored by Kubernetes runtimes; never assume it is ignored. Kubernetes also documents `lifecycle.stopSignal` under the version/feature-gated **`ContainerStopSignals`** feature (e.g., alpha stages tied to Pod OS metadata). **Never ship this field in production manifests without confirming API version, feature gate, and OS/CRI support.** For new apps, handling `SIGTERM` consistently avoids feature-specific fragility.

### 11.7. Scenarios Lacking Full Graceful Termination

`kubectl delete pod --force --grace-period=0`, node power outages, OOM, storage disconnects, or runtime faults bypass normal TERM/`preStop` paths. Force-deleting Pods removes API objects before confirming old node processes terminated. For StatefulSets/databases/leader election, this is **especially hazardous** if stale workers still hold leases or write storage. Never use force-delete as a routine “fix” for servers ignoring TERM without a state/consistency runbook.

## 12. Docker Compose and Runtime Overrides: Common Sources of Lifecycle Drift

### 12.1. Docker Compose Has Dedicated Stop Settings

Compose services configure `stop_signal`, `stop_grace_period`, and `init` per version/implementation support. **Lab-only** example:

```yaml
services:
  lifecycle-api:
    image: secureapp:lab
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 40s
    user: "65532:65532"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    ports:
      - "127.0.0.1:18080:8080"
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=32m
```

`init: true` is not mandatory for all apps. If your server already traps TERM and reaps children cleanly, adding init adds little; if subprocesses need supervision, init helps. **Never let Dockerfile, Compose, and Kubernetes specify three conflicting stop signals without documentation.** Record commands, config sources, and test against real deployments.

Checking Compose configs:

```bash
# Run in lab project directory holding compose.yaml.
docker compose config

# Inspect running containers read-only without changing production.
docker compose ps
```

`docker compose config` prints resolved Compose config, without proving processes receive TERM or flush cleanly. Validate at runtime via `docker inspect`, `docker top`, logs, and stop tests. Never run `docker compose down -v` near important data, as `-v` deletes project volumes.

### 12.2. Intentional `ENTRYPOINT`, `CMD`, and Signal Overrides

| Override Source | What Changes | Risk |
| --- | --- | --- |
| `docker run image ARGS` | Default `CMD` args | App receives unexpected args, port, or config |
| `docker run --entrypoint ...` | Entrypoint executable | Bypasses app handler, swapping PID 1 to shell/debug command |
| `docker run --stop-signal` / `--stop-timeout` | Signal/deadline | App receives unhandled signal or inadequate budget |
| Compose `entrypoint`, `command`, `init`, `stop_*` | Service lifecycle | Effective config diverges from Dockerfile; verify post-merge |
| Kubernetes `command`, `args` | Correspond to image entrypoint/args per CRI | Accidental shell wrapper injection or app failure |
| Kubernetes `terminationGracePeriodSeconds` and lifecycle | Deadline/hooks/signal path | Inadequate app drain time or hook exhausting grace |

In Kubernetes, array `command` overrides image `ENTRYPOINT`, and `args` overrides image `CMD` per CRI semantics. **Never assume strings run through a shell to expand `$VAR`**; if env substitution is needed in commands, use supported syntax (such as Kubernetes `$(VAR_NAME)`, distinct from shell `$VAR`) and test. Reading config directly from env/files inside the app remains safest.

### 12.3. Never Mask Signal Bugs with Restart Policies

`restart: always`, Docker restart policies, or Kubernetes `restartPolicy` restart crashed containers yet **never fix** PID 1 ignoring TERM, zombie children, lost acks, or half-written transactions. Repeated restarts after SIGKILL/OOM trigger crash loops and hammer databases/queues. Release gates should require **graceful stop passing** before relying on restart policies.

## 13. Observing, Diagnosing, and Classifying Shutdown Failures

### 13.1. Correlating Multiple Evidence Sources

| Source | Example Observation | Limitation |
| --- | --- | --- |
| Final image config | `Entrypoint`, `Cmd`, `StopSignal`, `User` | Omits runtime overrides |
| Container metadata | `.Path`, `.Args`, `StopSignal`, `State.ExitCode`, `State.OOMKilled` | Exit code alone does not pinpoint cause |
| Process tree | PID/PPID, foreground process, children/zombies | Ephemeral view; does not prove graceful cleanup |
| App logs/metrics | `shutdown_started`, `inflight`, `drain_complete`, duration, errors | Lost on SIGKILL/node crash or early collector exit |
| Kubernetes events | Pod deletion, liveness fail, termination state, OOMKilled | Limited retention/ordering; does not replace app traces |
| Network/queue/DB | Request completion, 5xx/resets, duplicates/lag/acks, transactions | Needs correlation IDs and downstream instrumentation |
| Runtime/host/cgroup | PIDs, OOM kills, resource pressure, kernel/CRI logs | Needs read access; never grant apps `privileged` to debug |

### 13.2. Read-Only Inspection Commands

Examples on a **team-owned lab container**:

```bash
# Inspect image config defaults without running container.
docker image inspect secureapp:lab \
  --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} StopSignal={{.Config.StopSignal}}'

# Inspect live executable/args/state of existing container.
docker inspect secureapp-signal-lab \
  --format 'Path={{.Path}} Args={{json .Args}} Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

# List processes in container via Docker top.
docker top secureapp-signal-lab

# Read app logs; never paste credentials into public tickets.
docker logs --timestamps secureapp-signal-lab
```

Tool versions vary in exposed fields; check Docker version and Engine API docs if fields print blank or error. **Never require `docker exec sh`** on distroless or rootless images. Use platform-authorized observability agents when deep process inspection is needed.

On Kubernetes:

```bash
# Read-only in authorized lab namespace and workload.
kubectl -n security-lab get deployment lifecycle-api -o yaml
kubectl -n security-lab get pods -l app=lifecycle-api -o wide
kubectl -n security-lab get events --sort-by=.lastTimestamp

# Replace <pod-name> with lab Pod; container logs vanish after Pod deletion,
# so export logs externally to preserve evidence.
kubectl -n security-lab logs <pod-name> -c api --timestamps=true
kubectl -n security-lab describe pod <pod-name>
```

`kubectl logs --previous` helps when a container restarted inside the **same Pod** and logs remain per runtime retention; it cannot recover logs from deleted Pods. Design observability to **ship logs/metrics outside container lifecycles**.

### 13.3. Common Failure Matrix

| Symptom | **Possible** Cause | How to Distinguish | Proper Layer Fix |
| --- | --- | --- | --- |
| `docker stop` always hits timeout | Shell PID 1 swallows TERM, app lacks handler, or child hangs | Process tree, stop signal, app logs, runtime events | Exec form/exec wrapper, handler, init if needed, bounded child teardown |
| App drops trailing requests on rollout | Closes listener instantly, slow EndpointSlice/LB sync, kills in-flight | Client/request traces, readiness transitions, 5xx/reset metrics | Measured drain window, client retries, graceful server shutdown |
| Frequent exit code 137 | SIGKILL from stop timeout, OOM, or external kill | `OOMKilled`, cgroup metrics, stop events/timestamps | Fix root cause instead of blindly inflating grace |
| Exit code 143 without `shutdown complete` | Process hit TERM without handler/cleanup | App logs, signal handler path, exit code origin | Register handler, flush bounded telemetry, test real stop |
| Growing zombies over time | Parent skips reap, SDK spawns grandchildren, wrong init | PID/PPID/process states, `wait` behavior | App reaping or proper init/supervisor, PID limits |
| Container exits immediately on start | Foreground parent exited, daemonized app; startup crash/missing binary | Effective Entrypoint/CMD, logs, exit reason | Foreground app, valid binary, clear startup errors |
| App misses `CMD` args | Shell-form ENTRYPOINT, bad override, or `sh -c` `$0`/`$@` | Inspect argv, test CLI args | Exec-form ENTRYPOINT and per-arg JSON `CMD` |
| `CMD ["$PORT"]` never expands | Exec form performs no shell expansion | Inspect argv, app logs | App reads env directly or properly quoted `exec` wrapper |
| Distroless `preStop.exec` fails missing `sh` | Image lacks interpreter | Pod events/hook failure, image filesystem | App signal handler or valid executable/HTTP hook |
| `preStop` burns nearly all grace | Blocking hook or overly long sleep | Hook duration, Pod grace, app logs | Shorten hook / size budget; avoid relying on extensions |
| Scaling down queue worker duplicates/loses jobs | Ack before commit, non-idempotent retries | Broker/DB audits and correlation IDs | Commit-then-ack order, idempotency, checkpoints |
| Shutdown hangs forever | App awaits infinite job, stuck DB close, hanging child | Lab thread/process dumps and deadline logs | Timeouts, cancellation, bounded force-close, retry recovery |
| Shutdown logs lost | Sidecar/collector stopped early, SIGKILL, slow stdout flush | Sidecar lifecycle, external logs, timestamps | Properly buffered logging, native sidecar policy, external audit |
| Healthcheck green while app is dead | `tail -f`/shell PID 1 stays up; flawed liveness probe | Process tree, actual service probe | Foreground app as main process; probe real service |
| Rollout drifts config | Compose/K8s override or `STOPSIGNAL` differs from image | Effective config, YAML, Docker inspect | Lock lifecycle contract and gate pre-release |

### 13.4. Distinguishing Functional Bugs, Config Drift, and Security Signals

An API timeout during Pod termination **may** simply be a drain or deadline bug rather than an attacker. Conversely, an image unexpectedly switching from exec-form app to a shell running unapproved commands, overridden `ENTRYPOINT`, anomalous child processes, and registry digest mismatches signal **security drift requiring investigation**. Steps:

1. Reconcile image digest, Dockerfile/OCI config, effective Pod/Compose specs, and deploy history.
2. Audit who edited deploy permissions, CI pipelines, registries, or environment variables.
3. Inspect process trees, mounts/UID/capabilities, and potentially exposed data/secrets.
4. Roll back to a verified safe state under change control; retain redacted evidence.
5. If compromise is confirmed, invoke container/node/credential IR rather than just editing `CMD` and restarting.

## 14. Testing Signals and Shutdown Properly in CI/Staging

### 14.1. Never Test Solely with `kill -9`

`SIGKILL` tests **crash recovery**, not `SIGTERM` handlers—handlers never execute under `SIGKILL`. CI needs **two separate test suites**:

- **Graceful path:** trigger stop via orchestrator (`docker stop`, Pod delete with grace); verify app receives TERM, stops accepting new work, completes in-flight items within budget, and exits cleanly.
- **Abrupt path:** simulate hard kills/disconnects in **lab** to verify idempotency, retries, and storage recovery without expecting cleanup handlers to run.

Never trigger OOMs/fork bombs or kill production nodes to prove recovery; use isolated lab VMs, dummy data, and bounded test harnesses with clear owners and test cleanup.

### 14.2. Positive/Negative Test Matrix

| Test ID | Positive Test (Expected Behavior) | Negative / Failure Scenario | Required Evidence |
| --- | --- | --- | --- |
| `SIG-01` | Exec-form app receives TERM and logs shutdown | Anti-pattern shell wrapper fails reference lab test | Process tree, signal timestamps, runtime events |
| `SIG-02` | `CMD` args pass intact when unoverridden | CLI args with spaces aren't split wrongly by shell wrapper | Effective argv and app output |
| `SIG-03` | App handles TERM when running as PID 1 | PID 1 lacking handler/forwarding caught and blocks release gate | Image config, runtime PID mapping, stop outcome |
| `SIG-04` | Spawned children signaled/reaped cleanly | Deliberately stalled lab child doesn't trap parent past deadline | PID counts, exit codes, resource metrics |
| `SIG-05` | In-flight HTTP request finishes within grace | Over-budget request cancels/rolls back per policy | Request IDs, client responses, logs, P99 duration |
| `SIG-06` | Worker stops polling and acks post-commit | Kill between commit and ack produces no unauthorized duplicates | Queue redelivery, DB records, dedupe keys |
| `SIG-07` | Readiness flips false while draining | Endpoint taking traffic abnormally long is flagged | Pod/EndpointSlice states, 5xx/reset rates |
| `SIG-08` | Kubelet/Compose stop budget covers app teardown | Short grace causing forced termination caught in lab | Actual stop duration, forced term reason |
| `SIG-09` | Rootless/non-root app stops without privileges | Test needing root to shut down rejected per policy | UID/GID/capabilities, no-new-privs, test output |
| `SIG-10` | Crash recovery preserves state without handlers | Forced kill causes zero unauthorized durable data loss | Backup/transaction/queue reconciliation |
| `SIG-11` | Proper init forwards TERM and reaps children | Missing init or wrong signal group triggers clear failure | Process tree, init version, child status |
| `SIG-12` | Final logs/metrics ship outside container | Abrupt app/sidecar stop preserves audit trail | Central logs, timestamps, collector status |

**Negative tests must confirm the exact failure reason.** Failing a request because the image is missing or port closed **does not prove** graceful drain; an app lacking a `SIGTERM` handler killed at timeout serves as a negative reference in lab without ever shipping broken images to production.

### 14.3. Static Dockerfile and Final Image Config Checks

Docker/BuildKit offers the **`JSONArgsRecommended`** build check flagging shell-form `ENTRYPOINT`/`CMD` prone to signal-forwarding bugs. Linters like Hadolint flag similar patterns. Yet static lint **cannot verify** whether app libraries handle TERM, reap children, or match deployment `preStop`/grace budgets.

```bash
# Inspect metadata of final image built in CI LAB.
docker image inspect secureapp:lab \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} StopSignal={{.Config.StopSignal}} User={{.Config.User}}'

# BuildKit build check (if active Docker/Buildx supports flag).
docker build --check -f Dockerfile .
```

**Limitation:** `--check` depends on Docker/BuildKit version and Dockerfile frontend. On alternate CI builders, pick compatible validators instead of mistaking “unknown flag” for an ENTRYPOINT violation. Dynamic runtime tests are mandatory to verify live signal delivery.

### 14.4. Shell-Free Acceptance Test Pattern

On distroless, observe via **process/HTTP APIs and Docker/Kubernetes control planes** instead of `docker exec sh`. Ordered scenario:

1. Build lab image and record **image digest + OCI config**.
2. Start under production-like user/capabilities/rootfs policies with an explicit stop budget.
3. Send an in-flight request `req-123` held open; check readiness.
4. Trigger `docker stop --timeout` or Pod termination in lab; record signal timestamp.
5. Track readiness, `req-123` response, rejection of new work, connection closes, exit duration, and exit code.
6. Reconcile data store/queue: did `req-123` commit exactly once per contract?
7. Confirm **zero lingering orphan/zombie processes** and final logs/metrics shipped externally.
8. Repeat under canary traffic, moderate load, and edge cases (long requests, queue backlogs, DB timeouts, credential rotations)—not just trivial health checks.

### 14.5. Sample Evidence Record

```yaml
# Illustrative test record; NOT a Kubernetes manifest.
verification_id: SIG-LIFECYCLE-EXAMPLE-01
environment: staging-lab
service: lifecycle-api
image_digest: REPLACE_WITH_APPROVED_IMAGE_DIGEST
container_runtime: REPLACE_WITH_RUNTIME_VERSION
entrypoint_config: '["/opt/app/server"]'
stop_signal: SIGTERM
stop_budget_seconds: 40
app_shutdown_budget_seconds: 27
expected_main_process: /opt/app/server
tests:
  - id: SIG-01
    expected: APP_RECEIVES_SIGTERM
    observed: NOT_RUN
  - id: SIG-05
    expected: INFLIGHT_COMPLETES_WITHIN_BUDGET
    observed: NOT_RUN
  - id: SIG-07
    expected: READINESS_FALSE_DURING_DRAIN
    observed: NOT_RUN
  - id: SIG-10
    expected: RECOVERY_WITHOUT_UNAUTHORIZED_DATA_LOSS
    observed: NOT_RUN
decision: INCONCLUSIVE
owner: platform-sre
evidence_reference: REPLACE_WITH_SECURE_REPORT
```

**Never mark `PASS` before executing tests.** Record `expected`, `observed`, timestamps, environment, image/version, stop budget, runtime policy, and owner. Downstream request/DB/queue outcomes outweigh a bare `SIGTERM received` log line.

## 15. Threat Model: Risks Amplified by Broken Lifecycles

### 15.1. Assets, Actors, and Trust Boundaries

| Actor or Initial State | Lifecycle Impact Path | Potentially Affected Assets | Conditions to Verify |
| --- | --- | --- | --- |
| **Operator / rollout controller** | Issues valid stop/restart/scale-down | In-flight requests, DB state, queue jobs, SLOs | Signal delivery, deadlines, and app cleanup accurate? |
| **Contributor editing Dockerfile/CI** | Alters `ENTRYPOINT`/`CMD` to shell or unintended binary | Image provenance, startup behavior, telemetry, deploy integrity | Do reviews/CI gates and merge/release RBAC block tampering? |
| **Compromised app attacker** | Triggers long requests, forks children, tampers data, or exhausts resources | Availability, PIDs, granted volumes/secrets | Cgroups/limits, child supervision, timeouts, and app permissions |
| **Buggy valid client/job** | Retries requests/acks, sends non-idempotent commands | Transactions, funds/data, file exports, event streams | Idempotency, retries, rollbacks, ack ordering |
| **Actor able to modify Pod/Compose** | Changes `command`, stop timeouts, or privileged flags | Runtime privileges and control-plane integrity | RBAC/authorization/admission, auditing, baseline drift |
| **Kernel/node/storage failure** | SIGKILL/OOM/power loss bypassing graceful path | Durable data, recovery time, queue consistency | Crash-safe design and backup/restore drills |

### 15.2. Specific Security and Operational Scenarios

**T-LIFE-01 — Shell PID 1 Swallows TERM:** image uses shell-form `ENTRYPOINT`, making the app a child while shell drops stop signals. During rollouts, active requests die at grace expiration. **Do not assume data is definitely corrupted**; actual impact depends on transaction/file/queue semantics. Controls: exec-form, signal handler, stop budget, and positive in-flight request tests.

**T-LIFE-02 — Unreaped Child Processes:** app spawns a converter per request without calling `wait`; zombies or orphans accumulate until hitting PIDs limits/resource pressure, degrading service availability. Controls: lifecycle-managed subprocess APIs, init/reaping as needed, PID/cgroup limits, metrics, and soak tests.

**T-LIFE-03 — Worker Acks at Wrong Time:** to exit faster, worker acks queue before DB commit. Killed in between, the broker marks the job done while data never persisted. Conversely, committing before ack risks redelivery. Controls: ack only after durable commit, idempotency keys/transactional outbox, realistic deadlines, and crash recovery tests.

**T-LIFE-04 — Unauthorized Entrypoint Override:** an actor able to edit release manifests sets `command` to an arbitrary shell skipping handlers. Beyond Dockerfile hygiene, this is a **control-plane execution/privilege pivot** enabled by broad deploy permissions. Controls: RBAC, admission policies, image provenance/digests, change approvals, and runtime drift monitoring.

**T-LIFE-05 — Low Timeout Masks Bugs:** app needs 25s to flush while Docker stop timeout stays 10s. Restarts multiply duplicate jobs and complicate rollbacks. Controls: measure shutdown durations, align stop budgets across Docker/Compose/K8s, and bound max job durations.

**T-LIFE-06 — Abused Graceful Shutdown Endpoint:** team exposes `/drain` publicly for `preStop`; external actors call it to force denial of service. Controls: authorize internal hook/service-account callers only, use local channels or direct TERM handlers, never expose unauthenticated admin endpoints.

**T-LIFE-07 — Secrets Leaked in Shutdown Logs:** shutdown callback dumps entire env/process args for debugging, writing credentials to centralized logs/CI artifacts. Controls: redaction/secret lifecycles, scoped logging, keeping tokens out of argv/env where better paths exist, avoiding sensitive dumps.

**T-LIFE-08 — Forced Pod Deletion Causes Split-Brain:** slow-terminating stateful Pod gets `--force --grace-period=0`, removing the API object before old node processes stop. New replicas boot while old writers remain active. Controls: app-level leases/fencing, DB consistency, stateful runbooks, banning unapproved force-deletions.

### 15.3. Illustrative Risk Matrix

| Risk | Qualitative Likelihood | Plausible Impact | Boundary Control | Verification Evidence |
| --- | --- | --- | --- | --- |
| Missed TERM via shell PID 1 | Higher with shell-form/opaque wrappers | Grace timeout, dropped active work | Exec form, direct PID 1 or forwarding init | Process tree + signal receipt + stop duration |
| SIGKILL mid-write | Depends on grace, request length, platform | Inconsistent data/retries | Atomic commits, transactional logic, budgets | In-flight tests, crash recovery, DB/queue reconciliation |
| Zombies / PID exhaustion | Higher with frequent unmanaged forks | DoS/availability loss | Reaping, PID limits, child lifecycles | Child metrics, bounded process tests |
| Entrypoint altered post-release | Depends on RBAC/CI/registry trust | Unapproved commands, integrity loss | Image digests, signed provenance, admission/authz | Effective OCI config + audit events |
| Unauthenticated public `/drain` | When admin endpoints lack auth | DoS/traffic rejection | Non-public, authn/authz, internal hooks | Negative network/API access tests |
| Log sidecar stops early | Depends on Pod lifecycle and logging topology | Lost teardown telemetry/audit | Native sidecars where supported, central collectors, buffer limits | Signal ordering, log correlation, forced-stop tests |

Risk registers must distinguish **Confirmed**, **Assumed**, and **Unknown**. A slow `docker stop` alone does not prove shell PID 1; a `SIGTERM received` log does not prove safe queue commits. Never lower residual risk solely because a Dockerfile uses JSON syntax without **testing live runtime behavior**.

### 15.4. Connecting to Other DevSecOps Layers

- **Image design:** entrypoint files must be executable and non-writable by app when unneeded; non-root `USER`, valid `WORKDIR`, zero secrets in layers.
- **Build/SBOM/provenance:** verify final image digest, origin of `tini`/runtime libs, Dockerfile linters, and block unreviewed command overrides.
- **Registry security:** restrict pushes to release pipelines; block untrusted PRs from editing final image configs or signing production images.
- **Runtime privileges:** never enable `privileged` or `hostPID` just for process signals; normal processes handle TERM sent to **themselves**.
- **Secrets/RBAC:** shutdown must never emit credentials; scope ServiceAccounts minimally; restrict release identities editing PodSpecs/containers.
- **Kubernetes/monitoring:** assign owners to probes, EndpointSlice, grace, child/PID metrics, OOMs, exit reasons, and alerts.
- **Incident response:** when images/entrypoints show tampering or rogue processes, collect audits and scope IR; never treat every SIGKILL as a breach.

## 16. Capstone Practice: Fixing `billing-worker` Dockerfile and Lifecycle

### 16.1. Hypothetical Context

A payment system runs `billing-worker`, reading `invoice.created` events from a message broker, calling an internal service, writing a DB, and acking messages. A rarely used feature spawns a CLI converter writing PDFs in `/tmp`. CI builds, generates SBOMs, scans dependencies, signs, and publishes images. Runtime runs Linux containers on Kubernetes—one worker per Pod with resource limits and weekly rolling updates.

Legacy Dockerfile **intentionally embeds anti-patterns for analysis**:

```dockerfile
# DO NOT USE IN PRODUCTION — illustrates risky configuration.
FROM python:3.13-slim
WORKDIR /app
COPY . .

# Shell-form ENTRYPOINT backgrounds worker and keeps tail alive.
ENTRYPOINT python /app/worker.py & tail -f /dev/null

# Dev team expects args passed to worker, with zero guarantee.
CMD ["--queue", "billing"]
```

Pods configure `terminationGracePeriodSeconds: 30`. Recent deploys observed these symptoms without **confirmed root causes**:

| Code | Observation | Missing Evidence |
| --- | --- | --- |
| `F1` | Pods linger in Terminating ~30s | Who is PID 1? Does worker receive TERM? Any hooks running? |
| `F2` | Logs miss `shutdown started` | Does app have a handler? Did logger flush? Did sidecar/collector drop logs? |
| `F3` | Occasional duplicate invoices | Are messages acked before/after DB commit? Are idempotency keys used? |
| `F4` | Child converter appears at runtime | Who reaps/cancels it? Which temp paths/credentials does it touch? |
| `F5` | Engineer suggests `terminationGracePeriodSeconds: 300` | Why 5 minutes? Is work bounded/checkpointed? |
| `F6` | Another suggests `kubectl delete --force` on stuck Pods | Guaranteed old worker stopped and DB/leases safe? |
| `F7` | Image omits `USER`, retains shell | Can worker run non-root with init/shim and least-privilege filesystem permissions? |
| `F8` | Worker logs occasionally print message headers | Do headers hold sensitive/credential data needing redaction? |

**Learning assignment:** propose an **evidence-backed lifecycle design**, avoiding assumptions that every duplicate invoice stems from TERM bugs. Never touch real payments, force-delete production Pods, or exploit live systems.

### 16.2. Required Deliverables

1. **Draw the hypothetical process tree** from the old Dockerfile; separate syntax deductions from what requires `docker top`/logs. Explain why `tail -f /dev/null` misleads health/lifecycle checks.
2. **Fix the Dockerfile** to exec-form foreground `ENTRYPOINT`, `CMD` retaining default queue args, non-zero `USER`, and proper runtime `WORKDIR`/paths. Explain why Python workers must avoid shell PID 1.
3. Design `SIGTERM`/`SIGINT` handlers: stop polling, reject new work, finish/checkpoint active work, ack **only after durable commit**, close resources, and exit within budget.
4. Define policy for the **child converter**: UID, temp path/mode, timeout, signal/cancel, and `wait`. Decide if a minimal init is needed or app reaping suffices.
5. Justify a **shutdown budget** covering max message time, queue/DB commit, drain, flush, and margin—never inflating 30s to 300s just to mask a non-exiting worker.
6. Draft a Kubernetes Deployment with appropriate `terminationGracePeriodSeconds`, non-root securityContext, seccomp, dropped caps, resource limits, and logging. Account for any hook time inside grace.
7. Design **positive tests**: TERM received, polling stops, job finishes/acks cleanly, converter cleaned up, logs/events intact.
8. Design **negative lab tests**: hanging child, broker timeout, SIGKILL/runner crash between commit and ack, temp/volume errors, overridden image command; state expected behavior.
9. Define rollout/rollback criteria and alerts for forced terminations, duplicate invoices, queue lag, zombie PIDs, or 5xx spikes.
10. Draft a short playbook if a signed image suddenly alters `ENTRYPOINT` to an unreviewed shell command, linking registry, CI, and deploy audits.

### 16.3. Reference Dockerfile Remediation

Assuming Python app module `billing_worker` accepts `--queue`, uses controlled dependency locks, and mounts writable `/tmp`:

```dockerfile
# REFERENCE TEMPLATE — untested; pin real base digest in CI.
FROM python:3.13-slim
WORKDIR /opt/app

# Package dependencies and owners/modes per approved build process.
COPY --chown=0:0 --chmod=0644 requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=0:0 src/ /opt/app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-m", "billing_worker"]
CMD ["--queue", "billing"]
```

**Conditions:** `billing_worker` must exist under `/opt/app`, resolve on Python's path, parse CLI args cleanly, write state/cache/temps only to approved paths, assume no UID 0, and **register real signal handlers**. `USER 10001:10001` creates no user DB/home; libraries needing them require extra design. Check copied file/parent modes so the app cannot overwrite source. Production requires reviewed base digests and secret checks.

Intentional **pseudocode** for the Python handler (broker/DB APIs vary):

```python
# PSEUDOCODE: cannot run standalone without broker/db implementations.
import signal
import threading

stop_requested = threading.Event()

def request_shutdown(signum, frame):
    # Handler only signals shutdown; main loop executes business logic.
    stop_requested.set()

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

while not stop_requested.is_set():
    message = broker.poll(timeout_seconds=1)  # timeout lets loop notice TERM
    if message is None:
        continue

    # Transactions/retries must enforce bounded deadlines and idempotency keys.
    outcome = process_and_commit_idempotently(message)
    if outcome.durable:
        broker.ack(message)
    else:
        broker.release_or_retry(message)

broker.close_with_deadline()
database.close_with_deadline()
```

**Pseudocode gaps:** signals arriving between `poll` and `process`, disconnects between commit and ack, or active child converters must be explicitly resolved via idempotency contracts and testing. Never ack inside signal handlers or make unbounded blocking network calls inside handlers.

### 16.4. Sample Team Decision Matrix

| Question | Evidence-Backed Answer | Initial Status |
| --- | --- | --- |
| Who is PID 1 in live container? | `docker top`/runtime process tree + final image config | `NOT_VERIFIED` |
| Do `CMD` args reach the worker? | App logs/CLI parser tests with overridden `--queue` | `NOT_VERIFIED` |
| Does worker catch TERM and stop polling? | Signal timestamp + broker polling/consumer state | `NOT_RUN` |
| Are durable commit and ack ordered properly? | DB/queue audits, mid-step kill tests | `NOT_RUN` |
| Is child converter stopped/reaped? | PID/PPID logs, bounded converter tests | `NOT_RUN` |
| Does kubelet grace cover max valid work? | Shutdown P99/p99.9, deadlines, overhead | `INCONCLUSIVE` |
| Did image changes pass supply-chain policy? | CI gates for digest/SBOM/signature/config | `NOT_VERIFIED` |
| Is there a data-safe rollback path? | Canary + replay/duplicate reconciliation plan | `NOT_VERIFIED` |

### 16.5. Guided Critique of Wrong Proposals

**Proposal `sleep 300`:** never delivers TERM to the worker. Without bounded job execution and idempotency, Pods just hang Terminating longer, tie up resources, and still risk forced kill. Fix **process tree/signal paths** first, then size grace to actual work.

**Proposal `--force --grace-period=0`:** risks severe corruption while old workers still hold leases or write DBs. Restrict to **runbooks evaluating state/leader election/idempotency/fencing**, never as a routine rollout tweak.

**Proposal `ENTRYPOINT ["sh","-c","python worker.py"]`:** merely wraps the **shell** in exec-form without making the worker PID 1. Use `ENTRYPOINT ["python","-m","billing_worker"]` directly or end wrappers with `exec ...`.

**Proposal `docker run --init` fixes all bugs:** init handles signal forwarding and reaping per config, without solving durable commits, duplicate invoices, readiness, or Python shutdown deadlines. Fix app logic and test business semantics.

### 16.6. Evaluation Rubric

| Criterion | Passing Standard |
| --- | --- |
| **Understands `ENTRYPOINT`/`CMD`** | Explains executables, args, overrides, and JSON vs. shell semantics accurately |
| **PID 1 and signals** | Distinguishes direct app/parent shell/init, handlers/reaping, and grace vs. `SIGKILL` |
| **Valid code** | Non-root exec-form Dockerfile, bounded worker handler, zero `tail` keepalives |
| **Data integrity** | Clear ack/commit/idempotency, crash recovery, and converter cleanup |
| **Kubernetes** | Cohesive grace/preStop/readiness/sidecars avoiding implicit ordering assumptions |
| **Testing** | Positive/negative tests, evidence requirements, initial `NOT_RUN` honesty |
| **Supply chain** | Image digest/provenance, command override authz, secret-free logs |
| **Operations** | Monitoring, canaries, alert owners, rollbacks, controlled incident response |

## 17. Common Misconceptions About `ENTRYPOINT`, `CMD`, and PID 1

| Misconception | Why Incorrect or Conditional | Fix / Check |
| --- | --- | --- |
| “`CMD` and `ENTRYPOINT` are interchangeable.” | One normally defines executable, the other default args or command | Check final OCI config; test `docker run image ARGS` |
| “JSON array guarantees the app receives `SIGTERM`.” | Exec-form might invoke a **shell** or supervisor; app still needs handlers | Check live PID 1, test signal delivery and handlers |
| “Shell-form `ENTRYPOINT` is fine if the script works.” | App runs as child; shell may drop signals or fail reaping | Use `exec` on final program or adopt proper init |
| “`ENTRYPOINT ["sh","-c","app"]` is exec-form for app.” | Exec-form runs **`sh`**, not the app directly | Use `ENTRYPOINT ["app"]` or wrapper ending in `exec` |
| “Cleanup commands after `exec` still run.” | `exec` replaces the process; lines after it **never run** on success | Place cleanup in app shutdown handlers or separate architecture |
| “`CMD ["--port", "$PORT"]` expands env vars in Docker.” | JSON exec form skips shell expansion | Read env in app or use properly quoted `exec` wrapper |
| “`$@` needs no quotes.” | Unquoted expands split args on whitespace/globbing | Always quote `"$@"` when forwarding args from shell wrappers |
| “`STOPSIGNAL SIGTERM` ensures handlers execute.” | Selects signal type; fixes neither PID 1/handlers nor deadlines | Test app catching signal and exiting within grace |
| “All child processes die when shell PID 1 gets TERM.” | Shells do not forward signals to all children/grandchildren by default | Manage children in app/parent or adopt init/supervisor |
| “PID 1 shares normal process signal semantics.” | Namespace PID 1 suppresses default termination for unhandled signals | Register handlers and test as live PID 1 |
| “Zombies eat CPU so add CPU limits.” | Zombies occupy process-table entries awaiting parent `wait` | Reap children, monitor/cap PIDs, run process-tree tests |
| “Tini guarantees safe DB commits.” | Init forwards/reaps; it cannot replace transaction logic | Implement commit/ack/idempotency and graceful worker code |
| “`docker kill` best tests graceful shutdown.” | Default kill sends `SIGKILL` with zero grace unlike `docker stop` | Test graceful with `docker stop --timeout`, crashes separately |
| “Seeing `SIGTERM` logged means zero dropped requests.” | Handler may close listeners/DB wrongly or overrun deadline | Track request IDs, in-flight completions, DB/queue state |
| “Exiting 0 proves graceful shutdown.” | Exit code is partial evidence; data may remain uncommitted | Verify integrity, DB/queue reconciliation, forced-term metrics |
| “`terminationGracePeriodSeconds: 30` means 30s after `preStop`.” | Grace begins **before** `preStop` | Fit hook + app + margin into one combined budget |
| “`preStop sleep` prevents all new traffic.” | Routing updates asynchronously while sleep burns grace | Use app readiness/drain + measure EndpointSlice/LB sync |
| “Kubernetes always sends `SIGTERM`, ignoring image `STOPSIGNAL`.” | CRI can honor image stop signals; feature-gated overrides may exist | Verify runtime/version and app support for chosen signal |
| “All sidecars stop after main containers.” | Native restartable init sidecars have explicit rules; normal containers lack ordering | Review PodSpec sidecar types and test teardown ordering |
| “Green healthcheck means business process is alive.” | Shell/tail PID 1 stays up after child app crashes | Probe real service, keep app main, inspect process tree |
| “Inflating grace forever is safe.” | Stalls rollouts without fixing deadlocks/acks | Bound shutdowns, adopt retries/checkpoints, align SLOs/rollbacks |
| “`SIGTERM` handlers always run during node OOM/power loss.” | `SIGKILL`/power failures skip userspace handlers | Use crash-safe data models, backups, and reconciliation |
| “Signed images carry zero entrypoint risk.” | Signed images can still misconfigure PID 1 or suffer deploy overrides | Run static + runtime tests, verify digests, enforce admission |
| “Apps must run root/privileged to catch signals.” | Normal unprivileged processes handle TERM sent to **themselves** | Run non-root, drop capabilities, test in target runtime |

## 18. Pre-Release Image and Workload Lifecycle Checklist

### 18.1. Dockerfile and Image Configuration

- [ ] Final image defines functionally accurate `ENTRYPOINT`/`CMD`; executable and default args verified.
- [ ] Prefer **JSON array exec form**; avoid shell-form for foreground servers absent proven justification.
- [ ] If using a shell wrapper, keep setup brief and **`exec` into the main process** with `"$@"`.
- [ ] Entrypoint scripts exist, are executable, hold valid shebangs, and match a shell present in runtime.
- [ ] Never use `tail -f /dev/null`, infinite shells, or daemonizing to hide app crashes.
- [ ] `STOPSIGNAL` aligned with app handlers; never set `SIGQUIT`/custom signals untested.
- [ ] Final image uses an appropriate non-root `USER`, non-writable code/entrypoints; evaluate rootless daemons separately.
- [ ] Image includes only needed dependencies/init binaries, scanned/SBOM'd/provenanced and digest-pinned per release policy.
- [ ] Zero secrets baked into `ENTRYPOINT`/`CMD`/layers; zero credentials logged on startup/shutdown.

### 18.2. PID 1, Child Processes, and App Shutdown

- [ ] Verified **live PID 1** at runtime rather than trusting Dockerfile text alone.
- [ ] App or init catches and processes the **actual stop signal** from Docker/Compose/Kubernetes in target environments.
- [ ] App enforces bounded shutdown handlers without hanging indefinitely on jobs, connections, or file locks.
- [ ] App flips readiness to draining and stops taking new requests/jobs per contract.
- [ ] In-flight work finishes or cancels/retries idempotently; commits/acks verified.
- [ ] Subprocesses have parent/supervisor policies for signal forwarding, cancellation, `wait`, and zombie/orphan cleanup.
- [ ] If using an init like Tini, verified version/source, signal-group flags, and exit codes without expecting init to replace business teardown.
- [ ] Cleanup/flushes/logs/connection closes finish within deadline leaving margin and emitting duration metrics.
- [ ] System withstands `SIGKILL`/OOM/node crashes via independent crash recovery without relying on handlers always running.

### 18.3. Docker/Compose/Kubernetes Lifecycle

- [ ] Docker stop timeout and signal aligned to measured budgets rather than blind defaults.
- [ ] Compose `entrypoint`, `command`, `init`, `stop_signal`, `stop_grace_period` do not inadvertently override image design.
- [ ] Kubernetes `command`/`args`, image stop signals, runtime/CRI, and feature support verified.
- [ ] Pod `terminationGracePeriodSeconds` covers **`preStop` + drain + in-flight + cleanup + margin**, verified by tests.
- [ ] Any `preStop` hook is brief, idempotent, matches available runtime executables/APIs, and exposes no unauthenticated public admin endpoints.
- [ ] Readiness/liveness/startup probes target true app health; readiness draining never triggers liveness kills.
- [ ] Tested EndpointSlice/Service/LB propagation, connection draining, and protocol-specific retries.
- [ ] Never rely on implicit TERM order across regular sidecars; verify native sidecar lifecycle per feature/version.
- [ ] Never force-delete StatefulSets/stateful Pods outside runbooks covering fencing, leases, and consistency.

### 18.4. CI, Testing, Observability, and Incident Response

- [ ] Static CI verifies final image `Entrypoint`/`Cmd`/`StopSignal`, runs compatible linters, and tracks reviewed exceptions.
- [ ] Positive `docker stop`/Kubernetes termination tests prove app receives TERM, finishes work cleanly, and exits on time.
- [ ] Separate negative/crash tests prove skipped handlers cause zero unauthorized durable data loss.
- [ ] Tested child process spawning/reaping, long requests, commit–ack gaps, DB timeouts, sidecar logs, and resource pressure.
- [ ] Test records capture image digest, runtime version, policy revision, expected/observed, timestamps, exit/reason, request IDs, and owners.
- [ ] Unauthorized rootful/privileged/`hostPID`/secret/shell overrides blocked by CI/deploy authz and admission.
- [ ] Monitoring tracks shutdown latency, forced termination rate, PID/zombie trends, OOMs, readiness flips, 5xx/resets, queue duplicates, and log coverage.
- [ ] Alert owners, canary guardrails, image/manifest rollbacks, and post-rollout data checks established.
- [ ] IR playbooks distinguish misconfiguration, outages, image tampering, credential leaks, and node compromises without treating every `SIGKILL` as an attack.
- [ ] Changes to base images, runtimes, stop signals, child processes, Pod lifecycles, or dependency/queue semantics trigger re-review and re-testing.

## Official References

Verify details against **your active Docker, Compose, Kubernetes, and CRI versions**. Specifications explain platform behavior without replacing tests in real environments:

1. [Dockerfile reference — ENTRYPOINT, CMD, SHELL, and STOPSIGNAL](https://docs.docker.com/reference/dockerfile/).
2. [Docker Build checks — JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/).
3. [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/).
4. [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/).
5. [Docker Compose container/service specification](https://docs.docker.com/reference/compose-file/container-spec/).
6. [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).
7. [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

## Conclusion

**`ENTRYPOINT`, `CMD`, and signal handling form a lifecycle contract across image, application, and container runtime.** `ENTRYPOINT` selects the executable; `CMD` supplies default args/command; **exec form** avoids needless intermediate shells without **writing signal handlers for you**. Linux PID 1 holds special signal and child responsibilities, so apps or inits must **catch stop signals, manage subprocesses, reject new work, finish or roll back active work, and exit within measured budgets**.

In `DEVSECOPS_CONTAINER_SECURITY`, safe shutdown goes beyond “the container stopped”: it ensures **requests, transactions, queue acks, and data stay consistent** while preserving **non-root execution, minimal Linux privileges, image provenance/SBOM, secrets, Pod policies, logging, and runtime monitoring**. Trustworthy designs require proof across **final image config, live process trees, real signal delivery, graceful and abrupt stop tests, readiness/traffic draining, and post-restart data integrity**—allowing Docker Compose and Kubernetes to orchestrate rollouts and recoveries predictably rather than leaning on `SIGKILL`, arbitrary `sleep`s, or forced deletions.
