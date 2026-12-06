# Diagnosing Lingering Processes, Lost Signals, and Abnormal Exit Codes

## Learning Objectives

After this lesson, you will be able to:

- Explain the relationship among the **main process (PID 1)**, child processes, *orphan* processes, and zombie processes inside a Linux container.
- Analyze why `docker stop` sometimes waits for the full timeout and forces termination, even when the application seemingly handles `SIGTERM`.
- Use `docker ps`, `docker top`, `docker inspect`, `docker logs`, and `docker events` to gather evidence in the proper order.
- Distinguish Docker CLI exit codes from in-container process exit codes; reasonably interpret codes 0, 1, 125, 126, 127, 137, 139, and 143.
- Fix broken signal forwarding, child reaping, and unclean shutdowns using `exec`, handlers, `--init`, Dockerfiles, and Docker Compose where appropriate.
- Design a controlled diagnostic and recovery workflow that preserves evidence before restarting or deleting containers.

## 1. Context: Is the Container "Stopped" or Are Processes "Still There"?

In Docker, a container's lifecycle is tied to the **main process** launched by the runtime. Normally on Linux, that process holds **PID 1 inside the container's PID namespace**. The main application can spawn child processes and threads; Docker does not treat each child process as an independent container.

A common scenario: deploying a new API via Compose and running `docker compose down` or `docker stop`, yet the stop takes a very long time and the container ends with exit code 137. Another scenario: a container appears normal, yet `docker top` reveals many `<defunct>` processes; or `docker logs` prints "terminated" while the container remains `running`.

Distinguish three categories of issues:

1. **Lingering processes:** unmanaged child processes, unreaped zombies, or a process running somewhere outside where you expect.
2. **Signals not reaching the intended app:** Docker delivers the signal to PID 1, yet a shell/wrapper fails to forward it to the child; the app lacks a handler; or the process is blocked and unresponsive.
3. **Abnormal exit codes:** the program exited with an error, died from a signal, ran out of memory, failed to launch the command, or was rejected by Docker CLI/daemon before container creation.

The diagnostic goal is to identify **which process**, **what event occurred**, **when it happened**, and **what evidence confirms the root cause** before modifying restart policies or resource limits.

## 2. PID 1, the Process Tree, and Init Responsibilities

### 2.1. The Main Process Determines Container Status

Consider a container whose main process is a shell that starts the application:

~~~text
Container PID namespace

PID 1  /bin/sh -c "node server.js"  (container's main process)
└── PID 7  node server.js             (child process actually serving HTTP)
    └── PID 19  worker                 (another child process)
~~~

Docker monitors PID 1 launched by the runtime. When PID 1 exits, the container is considered exited; seeing earlier application logs or host processes does not make Docker treat the service as still running.

Inside a typical isolated Linux PID namespace, when **the namespace init process (PID 1) exits**, the kernel terminates all remaining processes in that namespace. Therefore, never rely on backgrounding a process with `&` and letting PID 1 exit to "keep the service alive." If you genuinely observe a process still existing outside the container, verify the PID namespace, host, Docker Engine, and resource-sharing settings before assuming it is a "process from a stopped container."

### 2.2. How Does PID 1 Differ from Ordinary Linux Processes?

On Linux, the PID namespace init process has special signal semantics. If an application running as PID 1 **does not install an appropriate handler**, do not assume signals whose default action is "terminate process" will behave like they do for ordinary processes. This is a frequent reason `docker stop` waits longer than expected.

In addition, PID 1 (or a process registered as a *child subreaper*) is responsible for **reaping the exit status of terminated child processes** via appropriate `wait()` calls. Failing to do so allows zombies to accumulate in the process table.

### 2.3. Orphans and Zombies Are Two Different States

| Phenomenon | Definition | Consequences and handling |
| --- | --- | --- |
| **Orphan process** | A process **still alive** whose original parent has exited; it is adopted by init or a suitable subreaper. | Not automatically an error. Investigate why the parent exited, who manages the child, and whether it should stay alive. |
| **Zombie process** | A process that **has terminated**, yet its parent has not called `wait()` to collect its exit status; on Linux it shows state `Z` or `<defunct>`. | Does not keep consuming CPU like a running program, yet holds a process-table entry; many zombies can affect PID limits. |
| **Hung process** | Still exists and may be blocked on I/O, deadlocked, or waiting on resources. | Not the same as a zombie. Check states `S`, `D`, `R`, plus relevant stacks/logs. |
| **Container exited** | The container's main process terminated; Docker recorded its exit code. | Investigate why PID 1 exited, not just child counts. |

An already-dead zombie **cannot be "fixed" by sending `SIGKILL` to the zombie's own PID**. Its parent must reap it via `wait()`, or the parent must be handled so the zombie gets adopted and reaped by a functioning init/subreaper. Never arbitrarily kill parent processes in production, as that can take down the entire service.

Process tree example:

~~~mermaid
flowchart TD
    A["PID 1 / init or main app"] --> B["Worker manager"]
    B --> C["Child A: running"]
    B --> D["Child B: exited, not waited()<br/>Z / defunct"]
    B -. "If manager exits" .-> E["Living child is reparented<br/>to suitable init/subreaper"]
~~~

**Operational rule:** Clearly separate "still running," "dead but unreaped," and "container exited." Each has different causes and fixes.

## 3. Inspecting Processes with Docker CLI

Before inspecting inside a container, verify the **exact Docker Engine** and **exact container**:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Version={{.ServerVersion}}'
docker ps -a --no-trunc
~~~

Across multiple environments, specify the context explicitly for diagnostic commands:

~~~bash
docker --context team-staging ps -a
docker --context team-staging top container-name
~~~

`team-staging` and `container-name` are placeholders; substitute real context/container names. In production, start with **read-only** commands.

### 3.1. Main Process Status and Metadata

~~~bash
docker inspect --format \
  'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} PID={{.State.Pid}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Error={{.State.Error}}' \
  container-name
~~~

Key fields to inspect:

- `State.Status`: typically `created`, `running`, `paused`, `exited`, or `restarting`.
- `State.Pid`: PID of the main process as seen from the Linux host/VM running the daemon; not necessarily identical to the PID inside the namespace.
- `State.ExitCode`: exit code stored by the daemon when the container stops; while running, it does not reflect a new termination.
- `State.OOMKilled`: whether the daemon recorded an out-of-memory kill for the container; this is **one piece of evidence**, not a classifier for every SIGKILL.
- `State.Error`, `State.StartedAt`, `State.FinishedAt`: help identify launch failures and event ordering.

Note that Docker Desktop runs the Linux daemon inside a virtualized Linux environment. The host/VM PID returned by Docker does not necessarily correspond directly to a PID on Windows/macOS.

### 3.2. Viewing the Process Tree

~~~bash
docker top container-name
~~~

On **Linux Docker Engine**, you can pass columns supported by the host's `ps` utility:

~~~bash
docker top container-name -eo pid,ppid,stat,comm
~~~

Depending on the installation, syntax and available columns may vary. `PID`/`PPID` in `docker top` output are typically reported from the Docker Engine/host perspective, differing from the container's internal PID namespace. The `STAT` column helps identify states:

| Common Linux state | General meaning |
| --- | --- |
| `R` | Running or runnable (ready to be scheduled). |
| `S` | Interruptible sleep waiting for an event. |
| `D` | Uninterruptible sleep (commonly kernel I/O). |
| `T` or `t` | Stopped / traced per inspection tool semantics. |
| `Z` | Zombie: terminated, awaiting parent reap. |

A process stuck in state `D` may not terminate immediately even after a kill request, because the kernel is waiting on an uninterruptible operation. Inspect I/O, storage, network filesystems, and kernel health; **do not conclude Docker itself is broken from a single `ps` snapshot**.

If the container includes a shell and standard utilities:

~~~bash
docker exec container-name sh -c 'ps -o pid,ppid,stat,args'
docker exec container-name sh -c 'cat /proc/1/status'
~~~

These `exec` commands work only on running, unpaused containers. Minimal or distroless images may lack `sh`/`ps`; in that case use `docker top`, `docker inspect`, and authorized host observation tools instead of altering production images solely to add utilities.

## 4. Linux Signals Relevant to Docker

Signals are a Linux mechanism for notifying a process of an event or action request. A signal can be handled by a handler, blocked where supported, or trigger a default action; certain signals cannot be caught or ignored.

| Signal | Common Linux number | Role in container operations |
| --- | --- | --- |
| `SIGTERM` | 15 | Controlled stop request; app should stop taking new work, finish active work, and exit. |
| `SIGINT` | 2 | Terminal interrupt such as Ctrl+C in appropriate contexts; not always identical to the container stop signal. |
| `SIGHUP` | 1 | Many apps use it to reload config; program-specific behavior, not a Docker guarantee. |
| `SIGQUIT` | 3 | Some runtimes use it to dump diagnostics or quit; verify application-specific semantics. |
| `SIGKILL` | 9 | Kernel terminates process; cannot be caught, delayed by a handler, or ignored. |
| `SIGSTOP` / `SIGCONT` | 19 / 18 on many Linux architectures | Pause and resume a process via signals; distinct from `docker pause`'s cgroup freezer. |
| `SIGSEGV` | 11 | Invalid memory access fault, typically linked to native code crashes. |
| `SIGABRT` | 6 | Program explicitly aborted or runtime detected a fatal error. |

Signal numbers can differ across Unix/Linux architectures; prefer **signal names** in Docker commands for readability.

### 4.1. `docker stop`: Request Exit First, Force Only After Timeout

~~~bash
docker stop --timeout 20 container-name
~~~

By default, Docker sends the **stop signal** to the container's main process. Unless the image or container specifies another signal, the stop signal is usually `SIGTERM`. Docker waits for the process to exit within the grace period; if it expires, the daemon sends `SIGKILL`.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant D as Docker Engine
    participant P as PID 1 / app
    O->>D: docker stop --timeout 20
    D->>P: stop signal (default SIGTERM)
    alt App shuts down within deadline
        P-->>D: exit
        D-->>O: Container stopped
    else Timeout expires
        D->>P: SIGKILL
        D-->>O: Container forcibly stopped
    end
~~~

Default timeouts are typically **10 seconds for Linux containers** and **30 seconds for Windows containers**, though they can be changed via Docker daemon, container config, or command options. Do not rely on a single default when designing system shutdown times.

### 4.2. `docker kill`: Sends a Signal Immediately Without the Stop Sequence

~~~bash
# Explicitly send SIGTERM
docker kill --signal=SIGTERM container-name

# Without a signal specified, docker kill defaults to SIGKILL
docker kill container-name
~~~

In the SIGTERM case, if the process ignores it and does not exit, `docker kill --signal=SIGTERM` **does not automatically wait and follow up with SIGKILL** like `docker stop`. When using default SIGKILL, the application gets no chance to run shutdown handlers.

Avoid sending `SIGKILL` immediately upon seeing a slow shutdown if the system can still collect logs/metrics and flush state. Evaluate deadlines, in-flight data, and the impact of forced termination.

### 4.3. Customizing the Stop Signal

In a Dockerfile:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

When creating a container:

~~~bash
docker run -d --name container-name --stop-signal SIGTERM image-name:tag
~~~

Verify configuration:

~~~bash
docker inspect --format 'StopSignal={{.Config.StopSignal}} StopTimeout={{.HostConfig.StopTimeout}}' container-name
~~~

`STOPSIGNAL` or `--stop-signal` changes the signal Docker uses when **stopping the container**; it does not ensure the application receives or handles the signal properly, nor does it fix a non-forwarding shell wrapper.

## 5. Why Do Signals "Fail to Reach" the Application?

Separate **Docker sent the signal to PID 1** from **the target application handled the signal**. They are not synonymous.

### 5.1. Shell as PID 1 Fails to Forward Signals to Child

Consider a shell-form Dockerfile:

~~~dockerfile
FROM alpine:3.21
COPY server /usr/local/bin/server
ENTRYPOINT /usr/local/bin/server
~~~

With shell form, Docker launches a shell to run the command; the process tree can be:

~~~text
PID 1  /bin/sh -c "/usr/local/bin/server"
└── PID 7  /usr/local/bin/server
~~~

When Docker sends the stop signal to **PID 1**, the shell does not automatically forward every signal to its child. If the shell neither handles nor forwards it, the server application may never be told to flush, close connections, or persist state.

Fix using **exec form**:

~~~dockerfile
FROM alpine:3.21
COPY server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Now the server process becomes the container's main process and can handle signals directly.

If a shell script is needed to prepare the environment, end it with `exec`:

~~~sh
#!/bin/sh
set -e

# Perform precondition checks and one-time initialization.
echo "Starting server"

# Replace the shell with the app, preserving signal delivery to the main app.
exec /usr/local/bin/server "$@"
~~~

Using `exec` for the main application alone **does not automatically manage all child processes**. The application must still handle shutdown and reap children it spawns.

### 5.2. PID 1 Lacks a Handler or Ignores Signals

A program originally written to run under a conventional init system might not install a `SIGTERM` handler. When placed at PID 1 of a PID namespace, it encounters different signal semantics than expected.

The right fix is updating the application to catch stop signals, testing before baking the image, and deploying with a grace period adequate for shutdown.

### 5.3. Handler Exists, Yet the Application Fails to Exit on Time

Even after receiving `SIGTERM`, an application may be:

- Waiting on a request/transaction lacking a proper timeout.
- Waiting on child workers or queues that fail to finish.
- Holding a lock causing deadlock.
- Blocked in I/O or a malfunctioning filesystem.
- Flushing data longer than Docker's wait timeout.

In such cases, gather timelines, permitted dumps/metrics, and application-level logs to distinguish **"never received signal"** from **"received signal, failed to complete shutdown."**

### 5.4. Signal Sent to the Wrong Target

In a `paused` container, processes cannot execute handlers until `unpause`d. If the CLI points to the wrong Docker context, the signal may go to another daemon or fail with container-not-found.

Moreover, child processes spawned via `docker exec -d` **do not replace PID 1**; sending a stop signal to the container does not automatically signal every exec'd background process independently. Structure workflows under a proper process supervisor and monitor the main application instead of relying on backgrounded exec commands.

## 6. Reaping Zombies with `--init`, Tini, and Subreapers

When an application spawns children without calling `wait()` properly, zombies can accumulate. A tiny init inside the container helps **forward signals** and **reap adopted children**.

Docker provides `--init`:

~~~bash
docker run --rm --init alpine:3.21 sh -c 'echo "main process"; sleep 2'
~~~

On supported Linux Docker Engines, `--init` places a tiny init (typically Tini-based `docker-init`) at PID 1. Init then launches the main program, forwards eligible signals, and reaps children it is responsible for reaping.

~~~text
PID 1  docker-init / tini
└── PID 7  main application or script
    ├── PID 11  active child
    └── PID 12  another child
~~~

**Limitations of `--init`:** It does not fix a deadlocked application; it does not make living child processes disappear; and it does not guarantee that children still parented by an application that fails to call `wait()` will immediately be reaped by init. A zombie's parent must still fulfill its reaping duty, or the child must be properly reparented.

If an application must supervise multiple complex services, consider **splitting services into separate containers** or using a supervisor built for that use case. Never run multiple independent daemons and keep PID 1 alive with `tail -f /dev/null`: that setup hides failures of the processes actually doing the work.

## 7. Decoding Exit Codes: 0, 125, 126, 127, 137, 139, 143

On Unix/Linux, exit codes explicitly returned by programs typically fall in the range 0–255 when reported to shells. By **common convention**, shells represent a process terminated by signal `N` as **128 + N**. This is a helpful diagnostic convention, yet **not a rule that proves root cause from a single number alone**.

| Code | Common interpretation | Verification step |
| --- | --- | --- |
| **0** | App reported success / normal exit by convention. | Cross-check logs and task completion, especially if a service shouldn't exit on its own. |
| **1** | General error reported by program or shell. | Read logs, configuration, and application error messages. |
| **2** | Often used by shells/tools for syntax, flag, or usage errors; app-dependent. | Look up meaning in that command's documentation/definition. |
| **125** | With `docker run`, usually a Docker/CLI/daemon startup error before the container command runs as intended. | Check Docker command stderr; verify whether container was created. |
| **126** | With `docker run`, command was found but could not be executed (e.g., not executable). | Check permissions, binary architecture/format, and image contents. |
| **127** | With `docker run` or shell, executable/command was not found. | Inspect `ENTRYPOINT`, `CMD`, paths, and image contents. |
| **134** | Commonly `SIGABRT` (128 + 6), or program explicitly returned 134. | Check crash dumps/runtime logs and signals if available. |
| **137** | Commonly `SIGKILL` (128 + 9). | Distinguish OOM, grace period expiration, kill commands, and infrastructure events. |
| **139** | Commonly `SIGSEGV` (128 + 11). | Inspect stack traces/core dumps, native libraries, memory faults. |
| **143** | Commonly `SIGTERM` (128 + 15); may be an intentional stop. | Correlate with stop commands, deploy schedule, and shutdown logs. |

### 7.1. Distinguishing CLI Exit Codes from Container Exit Codes

`docker run` can return **125, 126, 127** due to launch issues. A program inside a container **can also explicitly call `exit 125`**; therefore, when investigating, track where the number came from:

- **Exit status of the CLI command** in the terminal/CI, such as `$?` after `docker run`.
- **`State.ExitCode` of the created container** recorded by the Docker daemon.
- **Exit code of a command run via `docker exec`**, which is not necessarily PID 1's exit code.

A `docker run` that fails before creating a container may leave no object for `docker inspect`. Do not interpret that as a container that ran and crashed.

### 7.2. 137 Does Not Definitely Mean OOM

Causes that can produce 137 include:

1. Container exceeded memory limits and the kernel killed the process.
2. `docker stop` sent SIGTERM, the app failed to exit on time, and Docker sent SIGKILL.
3. An operator or external component sent SIGKILL.
4. Infrastructure/runtime terminated the process in a way producing the same result.

To verify, read all three together:

~~~bash
docker inspect --format \
  'Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}}' \
  container-name

docker logs --timestamps --tail 100 container-name
docker events --since 15m --filter type=container --filter container=container-name
~~~

`docker events` streams continuously; press **Ctrl+C** once you have seen enough. If `OOMKilled=true`, Docker recorded an OOM kill. If `OOMKilled=false`, code 137 can still result from a stop timeout or direct SIGKILL; cross-check kernel logs, runtime events, and monitoring systems. Never blindly raise RAM merely upon seeing 137.

### 7.3. 143 Can Be an Expected Shutdown

An application that does not catch SIGTERM itself may terminate from the signal's default action and leave code 143 under shell/runtime conventions. This can happen **during an intentional rollout**, and is not automatically an error.

Conversely, an application that catches SIGTERM, flushes state cleanly, and calls `exit(0)` can report code 0. Thus, **never enforce a blanket rule that "every container must exit 0 on stop"** without considering workload type and the application's shutdown contract.

## 8. Evidence-Based Diagnostic Workflow

When facing "container won't stop" or "service exited on its own," follow this sequence:

~~~mermaid
flowchart TD
    A["Verify context and container"] --> B["docker inspect: status, exit, OOM, PID"]
    B --> C{"Is container still running?"}
    C -->|Yes| D["docker top + logs<br/>PID 1, children, zombies, handler"]
    C -->|No| E["logs + events + start config<br/>distinguish exit code / CLI failure"]
    D --> F{"Received SIGTERM?"}
    F -->|Unclear| G["Check shell wrapper, PID 1,<br/>stop signal, and paused state"]
    F -->|Yes but won't exit| H["Check workers, timers, I/O,<br/>deadlines, and grace period"]
    E --> I["Classify OOM, signal, command,<br/>or app error"]
    G --> J["Fix one cause<br/>and test on staging"]
    H --> J
    I --> J
~~~

### Step 1 — Identify the Event and Scope

Record the container name/ID, Docker context, Docker Engine hostname, start/finish timestamps, and most recent deploy/healthcheck activity. When running multiple instances, pinpoint which instance failed and which are still serving traffic.

### Step 2 — Collect State Before Changing Anything

~~~bash
docker ps -a --no-trunc --filter name=container-name
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} PID={{.State.Pid}}' container-name
docker inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} StopSignal={{.Config.StopSignal}}' container-name
docker logs --timestamps --tail 200 container-name
~~~

If `docker logs` returns little data, check the logging driver and where the application actually writes logs. It mainly displays stdout/stderr captured by Docker per supported logging drivers; logs written solely to files inside the container may not appear.

### Step 3 — Inspect the Process Tree While Still Running

~~~bash
docker top container-name
~~~

Look for a shell as PID 1, unexpected child processes outside a supervisor, zombies, steadily growing worker counts, `D` state processes, or abnormal parent/child chains.

### Step 4 — Correlate Timeline with Events

~~~bash
docker events --since 30m --filter type=container --filter container=container-name
~~~

Look for events such as `start`, `die`, `kill`, `oom`, and `restart` where present. Whether events appear depends on the time window and daemon retention; absence of an event does not disprove an incident.

### Step 5 — Narrow Down Root Cause and Apply Controlled Fixes

- If **PID 1 is a shell wrapper**: inspect launch syntax; prefer `exec` or proper forwarding handlers.
- If **many zombies exist**: identify which parent failed to reap, use init/subreaper where suitable, and fix process-management logic.
- If **137 + OOM evidence**: inspect memory limits, memory metrics, and causes of increased usage.
- If **137 + stop timeout**: optimize shutdown handlers, inspect dependency timeouts, and calibrate the grace period with evidence.
- If **127 or 126**: verify binary, permissions, working directory, and image platform/architecture.
- If **139/134**: gather crash dumps/stack traces per policy and inspect native code or runtime.

Restart or redeploy only once you know what needs fixing and have preserved enough evidence to address the root cause later.

## 9. Lab A: Signal Handled and Container Exits Cleanly

The lab below uses `alpine:3.21` on **Linux Docker Engine** and requires no external source code. Examples use Bash/Zsh syntax; in PowerShell you can enter each command on a single line as written. Run only in a lab environment you manage.

### Create a Container with a SIGTERM Trap

~~~bash
docker run -d --name sig-grace-lab --restart=no alpine:3.21 sh -c 'trap "echo received-TERM; exit 0" TERM; while :; do sleep 1 & wait $!; done'
~~~

Explanation:

- The shell is PID 1 and **registers a trap** for `SIGTERM`.
- The loop launches `sleep` in the background and calls `wait` to manage the child; this lets the shell process the trap immediately when the signal interrupts `wait`.
- Upon receiving SIGTERM, the shell prints `received-TERM` and exits with code 0.

Inspect and then stop:

~~~bash
docker top sig-grace-lab
docker stop --timeout 3 sig-grace-lab
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}' sig-grace-lab
docker logs --tail 20 sig-grace-lab
~~~

Typical result: logs contain `received-TERM`, container is `exited`, exit code 0, `OOMKilled=false`. Stop timing and process scheduling can cause minor log differences. To re-run the lab, remove the old container with `docker rm sig-grace-lab` before reusing the same name.

~~~bash
docker rm sig-grace-lab
~~~

**Lesson:** Having a handler and proper child management allows controlled exit. For real server programs, implement handlers in the application's language rather than wrapping every service permanently in shell traps.

## 10. Lab B: SIGTERM Ignored, Terminated on Timeout

To reproduce a stop timeout without waiting long, create a container that **intentionally ignores TERM**:

~~~bash
docker run -d --name sig-timeout-lab --restart=no alpine:3.21 sh -c 'trap "" TERM; while :; do sleep 1; done'
~~~

Try stopping with a short timeout:

~~~bash
docker stop --timeout 2 sig-timeout-lab
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}' sig-timeout-lab
docker logs --tail 20 sig-timeout-lab
~~~

Typical Linux result: `Status=exited`, `Exit=137`, and `OOM=false` because Docker had to send SIGKILL after waiting two seconds. This is a **deliberate example**, not proof that every container exiting 137 hit a stop timeout. Scheduling and host environment can affect observations.

~~~bash
docker rm sig-timeout-lab
~~~

**Reason it out:** Looking only at exit code 137 could mislead you into assuming OOM. Comparing `State.OOMKilled`, the `docker stop` timing, and Docker events distinguishes the two.

## 11. Lab C: Exit Code Decided by the Program Itself

Run a command that intentionally exits with code 23, **omitting `--rm`** to keep metadata for inspection:

~~~bash
docker run --name sig-exit-lab alpine:3.21 sh -c 'echo leaving-with-23; exit 23'
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' sig-exit-lab
docker logs sig-exit-lab
docker rm sig-exit-lab
~~~

In Bash, check `docker run`'s exit status right after the command with `echo $?`; in PowerShell, check `$LASTEXITCODE`. Value 23 was returned explicitly by the program, so there is no reason to suspect SIGKILL, OOM, or a daemon issue.

To test a missing command without affecting running containers:

~~~bash
# Example expected to fail because the Alpine image lacks this command
docker run --rm alpine:3.21 khong-co-lenh-nay
~~~

With `docker run`, the result is usually code 127 and a command-not-found error. When investigating, capture **Docker CLI stderr** too, because some startup errors leave no container to inspect.

## 12. Dockerfile: Designing ENTRYPOINT So Signals Reach the Right Place

Compare the two declarations:

**Common pitfall — shell form:**

~~~dockerfile
FROM alpine:3.21
COPY app /usr/local/bin/app
ENTRYPOINT /usr/local/bin/app
~~~

The shell becomes an intermediate layer; without signal-forwarding logic, the application may never be asked to shut down cleanly.

**Recommendation — exec form:**

~~~dockerfile
FROM alpine:3.21
COPY app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
STOPSIGNAL SIGTERM
~~~

The `app` process is the main process and must install an appropriate SIGTERM/cleanup handler. `STOPSIGNAL` only specifies the stop signal; it does not write signal-handling logic for the app.

When an entrypoint script is required:

~~~dockerfile
FROM alpine:3.21
COPY app /usr/local/bin/app
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

Illustrative `entrypoint.sh`:

~~~sh
#!/bin/sh
set -e

echo "Preparing runtime..."
# Add genuinely necessary preparation steps here.

exec /usr/local/bin/app "$@"
~~~

`exec` replaces the shell with the application so no non-forwarding shell wrapper sits between Docker and the app. **The app and script files here are hypothetical**; ensure a valid binary, executable permissions, and matching architecture before building.

## 13. Docker Compose: Configuring Init, Stop Signal, and Grace Period

Compose lets you declare process-lifecycle options:

~~~yaml
services:
  worker:
    image: alpine:3.21
    init: true
    command:
      - sh
      - -c
      - |
        trap 'echo received-TERM; exit 0' TERM
        while :; do
          sleep 1 &
          wait $$!
        done
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: "no"
~~~

Explanation:

- `init: true` places a tiny init as the main process to forward signals and reap children it is responsible for reaping.
- `command` is an explicit argument list; the shell is invoked deliberately to run this example.
- `$$!` **escapes `$` in Compose**, so the in-container shell receives literal `$!` (PID of the most recent background job) after Compose variable interpolation.
- `stop_signal: SIGTERM` sets the stop signal when calling Compose stop/down per backend behavior.
- `stop_grace_period: 20s` tells Compose to wait up to about 20 seconds for the container to exit before forcing termination.
- `restart: "no"` prevents the lab container from auto-restarting, making exit status easier to observe.

With `compose.yaml` saved in a practice directory, run:

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml stop worker
docker compose -f compose.yaml logs --tail 30 worker
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml down
~~~

**Select the right project and context** before calling `stop` or `down`. If targeting staging, explicitly write `docker --context team-staging compose -f compose.yaml ...` for each command and run it only after verifying the target daemon.

### Restart Policies Can Mask Crashes

If `restart: always` or `restart: on-failure` is set, an exited container can be restarted automatically by the daemon per policy. Looking only at `docker ps`, you might see `running` and miss recent crashes.

Inspect further:

~~~bash
docker inspect --format 'RestartCount={{.RestartCount}} Status={{.State.Status}} Exit={{.State.ExitCode}}' container-name
docker logs --timestamps --tail 100 container-name
~~~

The exit code on a restarted container reflects **the current/last stored stop state**, not the full history of every restart. Use metrics, logs, and Docker events to reconstruct the timeline. A service whose `healthcheck` reports `unhealthy` is also not automatically restarted by standalone Docker Engine solely for being unhealthy, unless another orchestrator or policy triggers it.

## 14. Symptom-Based Decision Table

| Symptom | First hypothesis to test | Evidence | Root-cause fix |
| --- | --- | --- | --- |
| `docker stop` always hits timeout | PID 1 fails to handle/forward TERM or shutdown hangs. | `docker top`, `Entrypoint`/`Cmd`, `stop` duration, handler logs. | Use exec form, add handler and shutdown deadlines, review grace period. |
| Container has hundreds of `<defunct>` | Parent fails to call `wait()` to reap children. | `docker top ... stat` with many `Z`, PPID hierarchy. | Fix child management; use init/subreaper where suitable. |
| Server app still had children yet container exited | PID 1 exited; container depends on main process. | `State.Status`/`ExitCode`, pre-exit process tree, logs. | Keep server as main process; proper supervisor or split services. |
| Exit 137 with `OOMKilled=true` | Cgroup memory limit exceeded and kernel triggered OOM. | Memory events, memory usage/limit, kernel logs. | Fix memory leaks, cap concurrency, or right-size memory budget. |
| Exit 137 with `OOMKilled=false` after `docker stop` | SIGTERM shutdown incomplete; Docker sent SIGKILL on timeout. | Stop/event timeline, logs, PID 1 state. | Fix handler, I/O, timeouts; size grace period properly. |
| Exit 139 | Crash from SIGSEGV or program explicitly returned 139. | Core dump, stack trace, native code/runtime logs. | Debug crash, inspect binary and libraries. |
| Exit 143 after deploy | Process terminated by SIGTERM during valid stop. | Deploy schedule, events, shutdown logs. | Confirm whether termination is expected; avoid false alerts. |
| Exit 126 or 127 on startup | Cannot execute or command not found. | Docker stderr, Dockerfile `ENTRYPOINT`/`CMD`, file mode. | Fix path, shebang, execute permissions, image/architecture. |
| Container running yet API not serving | PID 1 alive, yet dependent app died or hung. | `docker top`, app metrics, healthcheck, ports/logs. | Design process supervision/healthchecks; fail fast or restart properly. |
| Cannot `docker exec` or send signals | Container exited/paused, wrong daemon, missing permissions. | Context, `docker ps -a`, `docker inspect`, CLI error. | Pick right daemon, verify state, permissions, and operation. |

Never blindly apply a "fix-all command" like `docker kill -9` or `docker restart` across the entire table. They may temporarily bring a service back while destroying incident evidence, causing fresh disruption, or increasing data-loss risk.

## 15. Real-World Scenario: A Worker Forcibly Stopped on Every Deploy

Suppose a containerized queue worker exhibits abrupt log cutoffs on every deployment, Docker records `Exit=137`, a new worker comes up, and some tasks get processed twice.

**Existing observations:**

1. Pipeline runs `docker compose stop worker` before updating the image.
2. `docker inspect` shows `OOMKilled=false`, and exit timing matches the deployment.
3. `docker top` before stopping shows PID 1 is a shell and the worker app is a child PID.
4. Worker logs lack "received SIGTERM" or "finish current job."
5. The stop command waits the exact grace period before the container terminates.

From this evidence, the primary hypothesis is **PID 1 shell is not forwarding the signal to the worker**, or the worker received it yet failed to complete shutdown in time. Inspect the Dockerfile/entrypoint and test in staging with a task of known duration.

**Testable remediation design:**

- Run the worker application directly via exec form or `exec` at the end of the entrypoint script.
- On SIGTERM, worker stops accepting new tasks, sets shutdown state, and waits for active tasks within a controlled deadline.
- Set `stop_grace_period` to match the maximum task deadline and orchestrator constraints.
- Make tasks idempotent so restarts do not cause duplicate writes after a crash or forced kill.
- Verify handler logs, stop latency, exit codes, and events after a test deployment.

**You cannot conclude** from code 137 alone that the host ran out of RAM or Docker Engine broke. Timelines and the process tree point toward a far more valuable verification path.

## 16. Self-Check Questions

**Question 1.** `docker stop` sent SIGTERM to PID 1, yet a Node.js app is a child of a shell. Why might Node.js miss SIGTERM?

*Suggested answer:* Docker targets the main process / PID 1. Shells do not automatically forward signals to children. Use exec form, `exec` in the entrypoint, or write proper forwarding logic.

**Question 2.** On Linux, many `Z` processes appear with near-zero CPU. Is that proof that programs are still running secretly in the background?

*Suggested answer:* No. `Z` means the process already terminated, yet its parent has not reaped its status. Locate the parent and fix `wait()`.

**Question 3.** `ExitCode=137` and `OOMKilled=false`. Can you conclude with certainty that the daemon sent SIGKILL after a stop timeout?

*Suggested answer:* Not yet. Cross-check stop commands, Docker events, and other actors capable of sending SIGKILL. `OOMKilled=false` only reduces the likelihood of Docker-recorded OOM variants.

**Question 4.** A container uses `--init`, yet the app still deadlocks on shutdown. Can `--init` fix that?

*Suggested answer:* No. A tiny init forwards signals and reaps eligible children; it cannot resolve application deadlocks or shutdown logic bugs.

**Question 5.** Why does `docker run ... missing-command` typically return 127, while `docker run ... sh -c 'exit 127'` can also return 127?

*Suggested answer:* The same code can stem from a launch error or a program explicitly exiting with that code. Check stderr, whether a container exists, and `State.ExitCode` rather than just the number.

**Question 6.** A worker restarts repeatedly, yet `docker ps` always shows `running`. What do you check next?

*Suggested answer:* Check restart policy, `RestartCount`, timestamped logs, Docker events, and available metrics; `running` is merely a snapshot at read time.

**Question 7.** Why is `docker pause` unsuitable for testing whether an app handles SIGTERM properly?

*Suggested answer:* Pause uses the cgroup freezer to suspend execution; the app cannot run handlers while frozen. To test shutdown, send the stop signal under controlled operational conditions.

## 17. Operational Summary

Whenever diagnosing a Docker process issue, separate three layers: **PID 1 and the process tree**, **signal delivery and receipt**, and **exit codes and event timelines**. Orphans differ from zombies; PID 1 does not automatically guarantee forwarding/reaping; `docker stop` differs from `docker kill`; and code 137 does not automatically prove OOM.

Proper design requires the application to handle SIGTERM, launch via exec form or an entrypoint with `exec`, use `--init` when child management calls for it, configure an evidence-backed grace period, and investigate issues via `inspect`, `top`, `logs`, and `events`. These principles make Dockerfile and Compose deployments more reliable, ground debugging in evidence, and reduce forced terminations in production.

## Official References

- [Docker Docs — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, timeout, and SIGKILL after grace period.
- [Docker Docs — docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/): sending signals to the container's main process.
- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/): main process duties, init, and child management.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): exit status 125/126/127, `--init`, and stop options.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): exec form, shell form, `ENTRYPOINT`, and `STOPSIGNAL`.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `init`, `stop_signal`, and `stop_grace_period`.
- [Docker Docs — docker container top](https://docs.docker.com/reference/cli/docker/container/top/) and [docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting container processes and state.
