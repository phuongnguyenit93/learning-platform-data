# Container PID 1 and signal forwarding

An application runs smoothly when launched directly on a developer machine yet fails to exit cleanly when Docker or Kubernetes asks it to stop. The scheduler waits until the grace period expires and forcibly kills the container; in-flight connections are severed, data goes unflushed, and requests are cut off mid-flight. In another scenario, the main process exits while helper programs it launched are left unmanaged, leading to zombie processes, unclosed pipes, or logs claiming shutdown succeeded while work remains unfinished.

The root cause can lie in **the first process inside the container's PID namespace**, how `ENTRYPOINT` launches the program, the difference between **signal delivery** and **signal forwarding**, or the responsibility to **wait/reap child processes**. "PID 1" comes up constantly in Docker discussions, yet it does not mean everything inside a container automatically receives `SIGTERM` on container stop.

This lesson belongs to the **Remote Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — exploring shells, paths, quoting, environment variables, pipelines, exit codes, processes, and program execution in a language-independent manner. Here we focus on Linux containers while distinguishing Docker, Docker Compose, Kubernetes, Windows containers, and application APIs.

> **Safety:** inspect only containers or processes you own. Container stop commands in this lesson are syntax/experiments strictly for **demo containers**. Never send `kill` to host PID 1, and never run `docker stop`, `kubectl delete`, or `taskkill` against live services just to learn about signals. None of these exercises require root privileges.

## 1. Three responsibilities often lumped into one

An application container can hold a process tree:

```mermaid
flowchart TD
    H["Container runtime / orchestrator"] --> I["PID 1 in PID namespace"]
    I --> A["Main application"]
    A --> B["Worker child"]
    A --> C["Helper / subprocess"]
    C --> D["Grandchild process"]
```

When an orchestrator needs to stop a container, at least three distinct concerns arise:

1. **Receiving the stop request:** who receives the initial shutdown signal or notification?
2. **Forwarding the request:** does that process ask underlying applications/workers to stop?
3. **Reaping and finalizing:** does the main process wait for children, close resources, return exit status, and leave no unfinished work?

**Receiving a signal** is not **forwarding a signal**. **Forwarding a signal** is not **waiting for the entire process tree to finish**. **PID 1** does not automatically perform all three.

### 1.1. Essential vocabulary

| Term | Meaning | Note |
| --- | --- | --- |
| **PID** | Identifier of a process within a PID namespace. | PIDs can differ between container and host. |
| **PID namespace** | Linux mechanism isolating how processes see IDs/process relationships. | Distinct from filesystem namespaces or cgroups. |
| **PID 1** | First process in a PID namespace, holding special semantics. | Not necessarily business logic; may be a shell/init. |
| **Direct child** | Process spawned directly by a parent. | Does not include grandchildren. |
| **Descendant** | Multi-level child/grandchild process. | PPID can change due to reparenting. |
| **Signal delivery** | Kernel sends a signal to a specified target per OS rules. | Does not propagate down the tree by default. |
| **Signal forwarding** | A process receives a signal and explicitly sends a matching request to other processes. | Requires explicit design and target checks. |
| **Reaping** | Collecting status of exited children via wait mechanisms. | Prevents zombies on POSIX. |
| **Subreaper** | A process adopting orphaned descendants per Linux mechanism. | Does not automatically mean tree-kill. |
| **Grace period** | Window given for a process to exit before runtime forces termination per policy. | Not guaranteed sufficient to finish work. |

## 2. Container PID 1 is not the host's PID 1

On Linux with PID namespaces, a process can carry **different PIDs depending on which namespace views it**. A program acting as PID 1 inside a container has a different PID when observed from the host.

```text
Host PID namespace                Container PID namespace
--------------------------------------------------------
PID 1: host init/system manager   (not visible as PID 1 here)
PID 4801: container's main app    PID 1: container's main app
PID 4820: worker child            PID 7: worker child
```

Numbers are illustrative. In another container or when sharing the host PID namespace, observations differ.

### 2.1. Why does "PID 1" matter?

Linux treats a **namespace init process** differently from ordinary processes in several signal and lifecycle contexts:

- It is the root of the process hierarchy inside the PID namespace.
- It inherits responsibility for reaping reparented children per namespace rules.
- It follows special rules for **signals with default termination actions**.
- When namespace init exits, remaining processes in that PID namespace cannot continue as an active namespace; the kernel terminates them.

This does not mean "PID 1 is a full process manager". A simple application launched directly as PID 1 might **install no handlers** and **never call `wait`** for children.

### 2.2. One container is not always one process

A container typically has **one main process** tracked by the runtime, yet the main app may spawn multiple children, pipelines, worker pools, or helpers.

Auxiliary processes may have:

- Inherited working directory and environment from their parent.
- File descriptors (stdin/stdout/stderr, sockets, pipes).
- Distinct PID/PPID/PGID/SID relationships.
- Different signal handling than the main process.
- Different permissions and user IDs if configured.

Thus `ENTRYPOINT` decides both **which program the runtime tracks** and **who receives and relays signals**.

## 3. POSIX signals: sending to a PID does not cascade down the tree

On Linux/Unix-like systems, signals commonly involved in shutdown:

| Signal | Common meaning | Catchable / controllable? |
| --- | --- | --- |
| `SIGTERM` | Polite termination request the app can handle. | Can install handler, process, or ignore depending on conditions. |
| `SIGINT` | Usually raised by a terminal interrupt request (Ctrl+C). | Can be handled per signal rules. |
| `SIGHUP` | Historically tied to terminal hangup; apps sometimes use it for reload. | Application-dependent, not a universal reload signal. |
| `SIGCHLD` | Notification that a child process changed state. | Can trigger reaping; still requires proper wait calls. |
| `SIGKILL` | Unconditional kernel-enforced termination. | Cannot be caught, ignored, or blocked by user handlers. |
| `SIGSTOP` | Kernel-enforced scheduling pause. | Cannot be caught or ignored. |

Model example:

```text
PID 1   shell wrapper
  |
  +-- PID 8   web server
        |
        +-- PID 21  worker
```

If the runtime sends **`SIGTERM` solely to PID 1**, the kernel does not hunt down and send `SIGTERM` to PID 8 and PID 21 just because they are descendants.

Forwarding requires one of: shell/init explicitly forwarding, the app handling and signaling its children, targeting an owned **process group**, or a supervisor/orchestrator managing the whole job under OS policy.

## 4. PID 1 quirk: never assume default `SIGTERM` suffices

For ordinary Linux processes, `SIGTERM` without a handler defaults to terminating the process. However, **namespace init (PID 1)** has special signal protection: certain signals whose default action is termination may be ignored for PID 1 unless PID 1 explicitly installs a handler for them.

**Practical impact:** an application running as PID 1 without handling `SIGTERM` may ignore the polite stop request, forcing the runtime to wait out the entire grace period before killing it forcibly.

### 4.1. Conditional rules, not "all signals ignored"

- `SIGKILL` and kernel/runtime termination follow different semantics from `SIGTERM`.
- Linux applies special rules to namespace init; signals sent from an **ancestor PID namespace** and kernel events have specific nuances.
- Signal disposition also depends on language runtime, thread masks, handlers, and libraries.
- If a handler is registered for `SIGTERM`, PID 1 can run graceful shutdown as designed.

Never make blanket claims like "PID 1 never receives signals" or "PID 1 always ignores SIGTERM". Observe the behavior of the **exact program and runtime**.

### 4.2. An application as PID 1 must still manage its children

Even if an app handles `SIGTERM` and exits cleanly, it may fail to `wait` on children it spawned. While alive, exited unwaited children remain **zombies**.

Adding a signal handler alone **does not solve** zombie reaping.

## 5. `ENTRYPOINT` and `CMD`: real executable or intermediate shell?

Dockerfiles support **exec form** (JSON array) and **shell form** (command string). They differ in parser and process tree.

### 5.1. Exec form: executable launched directly

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py

ENTRYPOINT ["python", "-u", "/app/app.py"]
```

This is an **illustrative** Dockerfile; `app.py` must be supplied. Exec form runs the executable with the argument list without inserting `/bin/sh -c` to parse the line.

In a standard Linux container without a runtime init wrapper, the Python process becomes **namespace PID 1**. Python must handle signals and reap any children it creates.

**Exec form does not magically make Python handle `SIGTERM` properly**; it merely removes an unnecessary intermediate shell.

### 5.2. Shell form: usually puts a shell in the middle

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py

ENTRYPOINT python -u /app/app.py
```

In common Linux Dockerfile behavior, shell form runs via the image's default shell, equivalent to:

```text
/bin/sh -c 'python -u /app/app.py'
```

Diagram:

```mermaid
flowchart TD
    R["Runtime / stop request"] -->|"SIGTERM"| S["PID 1: /bin/sh -c ..."]
    S -->|"spawn"| P["Python application, different PID"]
    P --> W["Worker if any"]
```

The shell **may not** forward `SIGTERM` as the app expects. Some shells/versions/optimizations alter topology (such as optimizing into `exec` on the last command); **never rely on implicit exceptions** in your design.

### 5.3. `CMD` and `ENTRYPOINT` commonly work together

Example:

```dockerfile
ENTRYPOINT ["/usr/local/bin/report-worker"]
CMD ["--config", "/etc/report/config.yml"]
```

With two exec-form declarations, `CMD` arguments append to `ENTRYPOINT` and can be overridden per runtime rules.

Yet with **shell-form `ENTRYPOINT`**, `CMD` handling no longer equates to simply joining two argv arrays. Check format documentation and test real `argv` in the image.

### 5.4. Quoting and expansion also differ

JSON exec form does not run a shell to expand variables:

```dockerfile
ENTRYPOINT ["echo", "$HOME"]
```

Usually `$HOME` passes as **literal argument data** to the executable rather than expanding. If you need runtime env variables, have the app read them directly or use an intentional wrapper.

Shell form interprets `$HOME`, pipes, redirections, and quoting via `/bin/sh` or whatever shell `SHELL` sets in the Dockerfile. That increases **parser boundaries** and risk if strings include untrusted input.

## 6. Well-behaved shell wrappers: prefer `exec` when supervision is unneeded

When you only need to set a few variables, validate config, and launch a single binary, a shell wrapper can hand off the main-process role using the `exec` builtin.

Example `/usr/local/bin/entrypoint.sh`:

```sh
#!/bin/sh
set -eu

# Perform only lightweight, trusted config setup before launching app.
# Never write secrets to stdout or run non-idempotent side effects.

if [ "$#" -eq 0 ]; then
  printf 'Missing command\n' >&2
  exit 64
fi

exec "$@"
```

Illustrative Dockerfile:

```dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/local/bin/report-worker", "--config", "/etc/report/config.yml"]
```

### 6.1. What does `exec "$@"` do?

- `"$@"` preserves **each argument** from the wrapper command line, including spaces or empty strings within shell rules.
- `exec` replaces the current shell process with the specified executable, rather than keeping the shell alive as a waiting parent.
- The PID of the replaced process is preserved in the namespace per exec semantics.
- Signals aimed at PID 1 now reach the **real application**, not an intermediate shell.

This is a major win for containers running **one main application**.

### 6.2. `exec` is not a supervisor

`exec` does not:

- Automatically forward `SIGTERM` to child workers of the app.
- Automatically wait on grandchildren.
- Create a new process group.
- Provide retries, health checks, or timeouts.
- Make the app support `SIGTERM` if it lacked signal handling.
- Fix output buffering or pipe deadlocks.

If the application spawns multiple processes and does not reap children itself, consider an **appropriate init/supervisor** or fix the app's lifecycle.

### 6.3. Distinguish `exec "$@"` from unquoted `$@`

Wrong:

```sh
# Easily splits arguments or triggers unintended globbing:
# exec $@
```

Right in POSIX shells for forwarding each argument intact:

```sh
exec "$@"
```

Never build a command string and run `eval` just to invoke a tool; that adds another shell parse pass that can corrupt data and cause command injection.

## 7. Why does `sh -c` still break signal forwarding?

A frequent entrypoint:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "python /app/app.py"]
```

still **spawns a shell process**. Switching from shell form to a JSON array while still running `sh -c` **does not remove** the intermediate shell.

If a shell is genuinely needed to set variables or run brief logic:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "exec python /app/app.py"]
```

Here `exec` removes the shell once it finishes parsing the command string. Even so, `-c` forms still demand careful quoting and avoiding dynamic untrusted data.

**Preference:** move setup logic into the application or a simple wrapper script ending in `exec "$@"`. That is easier to audit than multi-layer command strings inside Dockerfiles.

## 8. Docker's container stop flow

Conceptually, stopping a container follows:

```mermaid
flowchart TD
    A["docker stop / runtime stop"] --> B["Send stop signal to main container process"]
    B --> C{"Did main process handle and exit?"}
    C -->|"Yes"| D["Runtime records container exit"]
    C -->|"Not yet, grace expired"| E["Runtime forces termination per policy"]
    E --> D
```

In standard Linux Docker, `docker stop` sends the configured stop signal (defaulting to `SIGTERM`) to the **main container process**, waits a configured grace period, and forcibly kills it if it has not exited.

### 8.1. Stop signal does not mean signals reach every descendant

The runtime targets the main process to drive container lifecycle; it does not promise every child of the app receives the **same `SIGTERM`** cleanly for app-level cleanup.

If PID 1 is a non-forwarding shell, the app never gets the polite stop prompt. When grace expires and the runtime kills the container, processes vanish—yet that is **not a graceful shutdown**.

### 8.2. `STOPSIGNAL` in Dockerfiles

You can declare the stop signal appropriate for the program:

```dockerfile
STOPSIGNAL SIGTERM
```

`STOPSIGNAL` does not install a signal handler. It only dictates which signal the runtime sends when requesting stop per supported mechanics.

Never change `STOPSIGNAL` to an arbitrary signal to "fix" an app that handles none. The app must explicitly support a stop protocol.

### 8.3. Configurable grace periods

Docker CLI offers a timeout flag when stopping containers, e.g.:

```bash
# ONLY illustrative on demo containers you created yourself.
# docker stop --time 10 pid1-lab-own
```

Never run against production containers. **Increasing the timeout will not fix an app that never receives the stop signal**, and overly long grace periods can push rollouts or job cleanup past SLAs.

### 8.4. `docker kill` differs from `docker stop`

Docker `kill` sends a specific signal or defaults to forced termination per CLI rules. Never treat `docker kill` as synonymous with graceful stop.

On real systems, run stop commands only after confirming container name/ID, ownership, data state, and runtime policy.

## 9. Compose and selecting init

Docker Compose offers a service setting to inject an init process where supported by the runtime, e.g.:

```yaml
services:
  report-worker:
    image: example.invalid/report:placeholder
    init: true
```

This is a **structural example**, not a runnable deployment file: placeholder image and missing operational fields.

In supporting environments, `init: true` places an **init process** as PID 1 to forward signals and reap orphaned children per implementation.

### 9.1. `init: true` does not make every app shut down cleanly

- Standard init helpers mainly forward signals to the **direct child** or group per config.
- The app must still stop accepting work, close sockets, flush data, and wait on workers.
- Descendants may detach groups or ignore signals.
- When grace expires, runtime still force-kills.
- A process stuck on I/O does not automatically exit just from receiving `SIGTERM`.

**An init helper partially solves signal forwarding and reaping, not business transaction management.**

## 10. Tiny init, reaping, and tools like Tini

A common topology looks like:

```text
PID 1: tiny init
    |
    +-- PID N: application
           |
           +-- subprocesses
```

A tiny init typically handles two core tasks:

1. **Signal forwarding:** catches signals at PID 1 and forwards them to its child or appropriate group.
2. **Child reaping:** reaps status from reparented descendants/children as designed.

Descriptive example (paths and flags depend on image/tool):

```dockerfile
# Must explicitly supply a trusted tini binary in the image.
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/report-worker"]
```

**Do not copy without checking:** `/usr/bin/tini` is not built into every image, and different versions/implementations vary on process-group forwarding.

### 10.1. Where does Tini apply?

Running as PID 1 of the matching namespace, init reaps children reparented to it and forwards stop signals to the main app. Outside PID 1, some init tools require subreaper mechanisms or hit limitations.

### 10.2. Forwarding to direct child vs. process group

An init may signal only its **direct child**, or optionally target a **process group**. Those two behaviors are not identical:

- Direct-child forwarding: simple, relies on the app telling its workers to stop.
- Process-group forwarding: can reach multiple processes sharing a PGID.
- A group is **not a descendant tree**: grandchildren can switch groups/sessions.
- Targeting the wrong group can signal unrelated processes.

Read docs and test your actual app topology. Never see `--init` and assume "the whole tree receives `SIGTERM`".

### 10.3. Init is not systemd

A Linux host's PID 1 may be systemd or another init managing many services, dependencies, and cgroups. Tiny init inside a container **is not meant to provide full service-manager features**.

Each container should have one clear job lifecycle; never cram unrelated daemons into one container simply because a tiny init is present.

## 11. Zombies and why PID 1 must reap exit status

On POSIX, a child that exited yet has not had its exit status collected by its parent via `wait`/`waitpid` lingers temporarily as a **zombie**.

```text
PID 1: shell/init
   |
   +-- PID 12: app
         |
         +-- PID 25: helper (exited)
```

If the app stays alive without waiting on PID 25, the helper becomes a zombie. If the app exits and the helper gets reparented under namespace/subreaper rules, another process becomes responsible for reaping.

### 11.1. Zombies vs. orphans

- A **zombie** has already exited, consumes no CPU as a running process, yet holds process-table metadata until waited upon.
- An **orphan** is a process whose original parent exited; it can **still be running**.
- A zombie **cannot be fixed by sending `SIGKILL` to it**.
- A long-lived orphan can keep holding pipes, sockets, or files open even after its parent wrapper exits.

### 11.2. Programs spawning direct children must manage them

If an application spawns workers, it should:

1. Track process handles/PIDs throughout their lifecycle.
2. Wait for and collect return codes of direct children.
3. Avoid neglecting stdout/stderr when using pipes.
4. Handle cancellation or timeouts.
5. Close descriptors/handles promptly.
6. Where needed, rely on a supervisor/init to reap orphaned grandchildren.

Adding a `SIGCHLD` handler alone does not reap properly. If an app uses `SIGCHLD`/`waitpid(-1, ...)`, understand interactions with event loops, thread models, and libraries.

## 12. Having the app process as PID 1 is not always wrong

There is no rule saying "every container must use Tini".

A **single-process application** can run cleanly as PID 1 if it:

- Registers handlers for appropriate stop signals.
- Spawns no children, or properly waits/reaps any it creates.
- Implements graceful shutdown within bounded deadlines.
- Separates stdout/stderr cleanly and returns accurate exit codes.
- Does not leak inherited handles that cause hangs.
- Has been tested in the exact runtime/container topology.

Init helpers shine when an app or wrapper spawns multiple children and cannot reliably handle reaping/forwarding itself. Still, having init will never rescue an app that only dies on `SIGKILL` and fails to flush transactions.

## 13. How should an application respond to `SIGTERM`?

For a web server or worker, a graceful shutdown normally follows these phases:

```mermaid
flowchart TD
    A["Receive SIGTERM / stop request"] --> B["Mark shutting down"]
    B --> C["Stop accepting new work"]
    C --> D["Ask workers to stop or finish"]
    D --> E{"Finished within deadline?"}
    E -->|"Yes"| F["Flush, close resources, wait/reap"]
    E -->|"No"| G["Rollback / checkpoint / escalation decision"]
    G --> F
    F --> H["Exit with explicit status"]
```

### 13.1. Application-specific sequences

- HTTP: stop accepting new connections/requests; let in-flight requests finish within deadline.
- Queue worker: stop pulling new messages; ack/nack per contract, returning unfinished messages to the queue if appropriate.
- Database writer: commit or roll back transactions without leaving partial writes.
- File writer: flush/sync/atomic rename as appropriate; verify artifacts.
- Child process manager: send stop to direct children, wait, and manage grandchildren if spawned.

No single generic signal handler works properly for every resource type.

### 13.2. Handlers should be brief and safe

In many runtimes, OS signal handlers restrict which operations are safe. A common design: the handler merely **sets a flag/cancellation token** or wakes an event loop; complex cleanup executes on normal threads.

Never run unbounded network I/O inside a low-level signal handler expecting `SIGTERM` to finish safely.

## 14. Python: self-contained example of graceful signals

This Python example runs a bounded dummy loop (at most three seconds) with a stop-request handler. Needs only Python 3; uses no network and writes no files.

```python
import signal
import time

shutdown_requested = False

def ask_to_stop(signum, frame):
    global shutdown_requested
    shutdown_requested = True

signal.signal(signal.SIGTERM, ask_to_stop)
signal.signal(signal.SIGINT, ask_to_stop)

deadline = time.monotonic() + 3.0

while time.monotonic() < deadline:
    if shutdown_requested:
        print("Shutdown requested; finishing cleanup")
        break

    # Dummy work; replace with app cancellation checks.
    time.sleep(0.1)

print("Application stopped")
```

### 14.1. What does this demo show?

- The app registers handlers instead of relying purely on default disposition.
- The handler flips a flag; the main loop checks that flag.
- Bounded duration, spawning no children or files.
- The app follows a clean termination path when stop is requested.

### 14.2. Limitations

- Python signal handlers normally run in the **main Python thread** between bytecode steps, and will not interrupt an indefinitely blocked native call.
- Real apps must stop listeners, worker pools, connections, and transactions.
- Printing a log line does not prove all data flushed durably.
- Runtime shutdown on Windows uses mechanisms other than `SIGTERM`.
- This snippet does not reap grandchildren since it spawns none.

When running Python as PID 1, test exit status and behavior inside the real container runtime.

## 15. Node.js: register signals and close the server

In Node.js on platforms supporting those signals:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  res.end("ok\n");
});

let shuttingDown = false;

process.on("SIGTERM", () => {
  if (shuttingDown) return;
  shuttingDown = true;

  console.log("SIGTERM received: stop accepting new connections");
  server.close((err) => {
    if (err) {
      console.error("Shutdown error:", err);
      process.exitCode = 1;
    }
  });
});

server.listen(8080);
```

### 15.1. Key points

- Registering a `SIGTERM` listener alters default exit behavior: the event loop must **actually drain** once resources close.
- `server.close()` stops accepting new connections, yet worker threads, timers, child processes, and active keep-alive connections may need extra handling.
- `process.exitCode` sets the code when the process exits naturally, unlike calling `process.exit()` immediately.
- A callback may not finish before the runtime force-kills the container if grace expires.
- Never copy this verbatim as a complete service without health/readiness, deadlines, and in-flight error handling.

### 15.2. `process.kill(pid, signal)` does not tree-kill

When Node spawns subprocesses with `child_process.spawn`, signaling the direct child **does not cascade to descendants**. Use process groups/supervisors or have the child forward shutdown to its workers.

`child.unref()` is also not shutdown: it changes event-loop reference tracking where applicable, without sending `SIGTERM`.

## 16. Go: `signal.NotifyContext` for controlled cancellation

Go supports building cancellation contexts from signals on supporting platforms.

**Bounded** example:

```go
package main

import (
    "context"
    "fmt"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    ctx, stop := signal.NotifyContext(
        context.Background(),
        syscall.SIGTERM,
        syscall.SIGINT,
    )
    defer stop()

    select {
    case <-ctx.Done():
        fmt.Println("Shutdown requested")
    case <-time.After(3 * time.Second):
        fmt.Println("Demo work completed")
    }

    fmt.Println("Cleanup path completed")
}
```

This solely illustrates signal → context cancellation. Real apps must propagate context to HTTP servers, I/O, and workers; wait for them within deadlines; and manage any child processes.

### 16.1. Context is not tree-kill

When Go uses `exec.CommandContext` for a child, default cancellation targets only the **direct process**. Descendants may keep running, and stdout pipes may withhold EOF while grandchildren hold handles.

To manage an entire job, configure process groups/sessions/cgroups or a dedicated supervisor. **`NotifyContext` is not a container process-tree manager.**

## 17. Bash entrypoint: anti-pattern and lessons on `wait`

A shell script might start an app in the background:

```sh
#!/bin/sh
# Illustrates flawed init design.
myapp &
wait
```

Problems:

- `wait` only tracks children/jobs of that shell, not arbitrary descendants.
- Shell PID 1 may fail to forward stop signals to `myapp`.
- `wait` can be interrupted by signals/traps requiring careful status handling.
- If the app runs long, shell PID 1 sits waiting without clear stop policy.
- Shells do not automatically reap all orphaned children like a dedicated init across all scenarios.

### 17.1. If multiple children are unneeded, do not background

Replace:

```sh
myapp &
wait
```

with:

```sh
exec myapp
```

when conditions hold: trusted binary, app handles stops itself, and no shell supervision is needed.

### 17.2. If you must supervise from a shell

A genuine supervisor needs to:

1. Register handlers/traps for runtime stop signals.
2. Track PIDs/handles of children it spawns.
3. Send stop requests to the **exact owned scope**.
4. Wait on children, distinguishing interrupted `wait` from child exits.
5. Capture accurate exit statuses.
6. Enforce grace limits and policy-based escalation.
7. Manage grandchildren if children spawn any.
8. Avoid leaking FDs/pipes to children unexpectedly.
9. Reap orphans reparented by OS rules.

For multi-process workloads, writing a truly safe POSIX shell supervisor is **far harder** than adding one `trap`. Use a proper init/service manager and still test the app.

## 18. Why `trap` is not always enough

A common pattern:

```sh
trap 'kill -TERM "$child"' TERM
myapp &
child=$!
wait "$child"
```

This illustrates forwarding ideas, **not a safe production implementation**:

- `trap` can fire while `wait` is interrupted; the script might exit before the child actually finishes stopping.
- `child` might still be unassigned when a signal arrives early.
- `kill "$child"` targets only the direct PID, not a process group.
- The PID might already have exited; reusing stale/unverified PIDs is dangerous.
- `SIGKILL` cannot be trapped.
- If `myapp` spawns grandchildren, separate policy is required.
- If the app ignores `SIGTERM`, the wrapper needs managed deadlines/escalation.

**Do not recommend copying this pattern into production believing PID 1 is solved.**

## 19. Bash/POSIX process groups do not equal process trees

A process belongs to a **process group (PGID)** used for job control and group signaling.

On POSIX, signaling a process group differs from signaling a single PID. However:

- Children/grandchildren can switch groups/sessions when permitted.
- A group can contain processes no longer directly parent–child related.
- A process starting a new session misses signals sent to the original group.
- Picking the wrong PGID can terminate the shell or unrelated programs.

**Illustrative only—do not execute:**

```bash
# ONLY WHEN THE APP ITSELF CREATED ITS OWN GROUP AND VERIFIED OWNERSHIP.
# kill -TERM -- "-$pgid"
```

Never parse PGIDs crudely from `ps` output and run `kill -TERM -- -...` on real hosts. When a dedicated group is needed, create it at spawn time and track ownership/lifecycle cleanly.

## 20. Limits of init forwarding to a process group

Suppose:

```text
Tiny init PID 1
  |
  +-- App PID 9 (PGID 9)
        |
        +-- Worker PID 14 (PGID 9)
        +-- Daemon PID 20 (PGID 20)
```

If init forwards signals to PGID 9, App and Worker receive them, whereas Daemon in PGID 20 does not. If init forwards only to App PID 9, App must tell Worker and Daemon to stop.

Choosing how to forward depends on **business ownership**:

- Is Worker part of the container/request that must stop with App?
- Has Daemon been handed off to another supervisor?
- Should any process avoid group kills?
- Do subprocesses handle `SIGTERM` and report completion?
- Is there a check for leftover jobs after the main process exits?

Never equate "all descendants" with "all members of the same process group".

## 21. Reaping and `SIGCHLD`: never build an init out of a naive trap

When children exit, the parent must **`wait`** to collect exit status per POSIX rules. `SIGCHLD` indicates when a child changes state, yet:

- One signal can correspond to **multiple exited children**.
- Signals can coalesce; never assume "one SIGCHLD = one child".
- Handlers and `waitpid` must satisfy async-signal-safety and avoid races.
- Language runtimes may already manage `SIGCHLD` and wait on library-spawned children.
- An init/subreaper must reap **reparented** children, not just initial direct children.

Established init helpers contain battle-tested forwarding/reaping code. Building a custom init demands testing exit storms, signal storms, grandchild crashes, reparenting, and shutdown races—a dedicated systems engineering task.

## 22. When PID 1 exits, is the container truly done?

On Linux with an isolated PID namespace, namespace init exiting causes **remaining processes in that namespace to be terminated** by the kernel. Runtime tracks container lifecycle around the main process per its rules.

Yet "container stopped" reflects **system lifecycle only**, never proving:

- Requests returned responses successfully.
- Transactions committed or rolled back cleanly.
- File output flushed.
- Queue messages acked/nacked per contract.
- External APIs will not be called twice on retry.
- Workers got a chance to run graceful cleanup.

A forcibly killed process can leave side effects needing recovery. **Exit status is only one signal**, not a certificate of data consistency.

## 23. Health checks do not replace signal forwarding

Readiness and liveness checks answer different questions:

| Mechanism | Question | What it never does automatically |
| --- | --- | --- |
| **Liveness** | Is the process/container still alive per condition? | Does not forward `SIGTERM` to workers. |
| **Readiness** | Should new traffic continue routing to this Pod/app? | Does not force old requests to finish. |
| **Startup check** | Has the app had enough time to boot? | Does not replace shutdown grace periods. |
| **Stop signal** | Was a stop request sent to the process? | Does not know whether transactions finished. |
| **`PreStop` hook** | Did kubelet run a pre-termination hook? | Does not replace app signal handlers and is not guaranteed on node crashes. |

An app can be **healthy** yet ignore `SIGTERM`; or handle `SIGTERM` cleanly while stale readiness lets a load balancer send traffic during transition.

## 24. Kubernetes: Pod termination has multiple steps

In standard Kubernetes, when a Pod is marked for graceful termination, kubelet coordinates container lifecycles within a **termination grace period**.

High-level flow:

1. API/control plane marks the Pod terminating; endpoints/routing update asynchronously per cluster mechanics.
2. Kubelet starts the grace-period clock.
3. If a container defines a `preStop` hook and budget remains, kubelet invokes the hook per lifecycle rules.
4. Container runtime is asked to send the appropriate stop signal to the main process.
5. Kubelet/runtime waits for the process to exit within the remaining period.
6. When grace expires, runtime/kubelet forcibly terminates remaining processes per policy.

**This is a conceptual model**, not a guaranteed second-by-second timeline. Networking, endpoint propagation, kubelet version, container runtime, image/platform, and Pod config all affect timing.

### 24.1. Termination grace includes hooks

A dangerous misconception: "we get 30s for `preStop` plus 30s for `SIGTERM`". In standard Kubernetes, `preStop` **consumes time from the total termination grace period**, rather than adding extra grace on top.

If a hook sleeps for nearly the full budget, the app receives the stop signal right before the deadline and gets forcibly killed mid-cleanup.

### 24.2. Illustrative manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: signal-demo-placeholder
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: application
      image: example.invalid/signal-demo:placeholder
      command: ["/usr/local/bin/app"]
      args: ["--mode", "worker"]
      lifecycle:
        preStop:
          exec:
            command: ["/usr/local/bin/prepare-shutdown"]
```

Both image and paths are **placeholders** with no intent to deploy. If `prepare-shutdown` exists, it must be bounded and respect deadlines. A hanging `preStop` steals time needed by the app to handle signals.

### 24.3. Pod termination is not one simultaneous signal to all containers

In a multi-container Pod, each container has its own main process/lifecycle. Kubelet coordinates them under active rules; ordering/behavior can be influenced by sidecar-container lifecycle features and Kubernetes version.

Never assume "container A always receives TERM before B" without relying on documented platform features and testing your exact version.

## 25. Readiness, draining, and in-flight requests

A service handling HTTP traffic typically needs to:

1. Mark internal state as shutting down.
2. Fail readiness to stop new traffic.
3. Give routing/load balancers propagation time per policy.
4. Stop accepting new connections.
5. Wait for or cancel in-flight requests within deadline.
6. Flush data and close connections.
7. Return exit status.

**Never equate the moment a Pod gets a deletion timestamp with the moment all clients stop sending requests.** Endpoint propagation, keep-alive connections, ingress, and external load balancers introduce lag.

Using a blind `preStop` sleep as a default fix eats into cleanup budget; for draining, rely on observability and deployment contracts rather than adding a huge sleep and assuming graceful shutdown is solved.

## 26. Grace periods must match real behavior

A shutdown window should suffice for safe completion without becoming unbounded.

| Component | What to budget |
| --- | --- |
| Stop receiving traffic | Propagation lag and stopping listener. |
| In-flight requests | Tail latency, deadlines, or cancellation. |
| Worker queues | Ack/nack/checkpoints. |
| Files and databases | Appropriate commit/rollback/flush. |
| Child processes | Signal forwarding, wait, status reaping. |
| Orchestrator | `preStop`, container stop, and eventual force kill. |
| Recovery | Idempotent retries if interrupted mid-flight. |

Grace periods **do not guarantee every second runs under every failure**. Node crashes, OOM kills, `SIGKILL`, or power loss cut processes immediately without handlers or `preStop`.

### 26.1. Never treat `SIGKILL` as graceful shutdown

`SIGKILL` denies apps any chance to run handlers. It can cause:

- Unflushed logs/output loss.
- Half-written files.
- Application-level locks left behind (though OS reclaims kernel resources).
- Children/grandchildren left unnotified by app logic.
- Interrupted transactions or external API calls.

Production systems still need forced termination when deadlines expire, paired with **recovery and idempotency** rather than treating forced kills as normal exits.

## 27. Avoid holding pipes open after PID 1 or wrappers exit

A shell wrapper may start a worker:

```text
PID 1: wrapper
  +-- app
       +-- helper
```

If `helper` **inherits the write end of a stdout/stderr pipe**, a parent reading that pipe might never see EOF when `app` exits. That can leave log collectors/supervisors hanging.

Conversely, closing pipes prematurely can truncate helper logs.

### 27.1. Proper practice

- Clarify who owns child stdout/stderr.
- Prevent unrelated descendants from unintentionally inheriting pipes.
- If a worker should continue, isolate its logging and ownership.
- When a parent waits, wait for the **right scope of work**, not a single PID blindly.
- Enforce bounded buffers/streaming and deadlines.
- Never assume "waiting on PID 1 finished" means all output flushed.

In containers, runtime captures stdout/stderr for logs, yet apps still govern encoding, flushing, and log volume.

## 28. Exit codes: why PID 1 shapes container status

The main process normally determines the container's recorded exit status. A wrapper easily masks errors if written carelessly:

```sh
#!/bin/sh
myapp
echo "Done"
```

If `myapp` exits nonzero yet the shell runs `echo` cleanly and exits without preserving the error code, runtime may see status `0` (depending on settings and `set -e`).

### 28.1. Preserving exit status when a wrapper must stay

```sh
#!/bin/sh
myapp
status=$?
printf 'App exit status: %s\n' "$status"
exit "$status"
```

This illustrates a single foreground child; if `myapp` needs signal forwarding/reaping, the wrapper must do much more. For a single binary, **`exec myapp` is usually cleaner**.

### 28.2. `exec` lets status pass straight through

When a wrapper ends with:

```sh
exec myapp
```

the wrapper stops acting as an intermediary catching return codes; the app becomes the main process, so runtime observes its exit code directly under normal semantics.

Still, `exec` failures (missing binary, permission denied, missing loader) must be diagnosed. Finding a command on `PATH` does not prove native libraries or execute permissions are valid.

## 29. Does `docker logs` confirm graceful shutdown?

Logs might show the app **printed "Stopping"**, yet cannot prove:

- `SIGTERM` reached every worker.
- Workers actually stopped and were waited on.
- Databases committed.
- Zero descendants lingered at forced-kill time.
- All logs flushed before exit.
- External side effects avoided duplication on retry.

Well-structured shutdown logs record:

```text
signal_received
readiness_disabled
new_work_stopped
workers_cancelled
workers_reaped
transactions_finalized
shutdown_complete
exit_status
```

Each line must reflect real completed steps. Never log `shutdown_complete` at the **start of a handler** with real work still pending.

## 30. Observing process topology inside containers

Read-only commands run **inside a demo container** when utilities exist:

```sh
printf 'My PID: %s\n' "$$"
ps -o pid,ppid,pgid,sid,stat,args
```

`ps` availability and format flags depend on the image. Minimal images may lack `ps`, `pstree`, `bash`, `sh`, or debug utilities.

### 30.1. Observation tools on the Docker host

Syntax examples **for containers you own only**:

```bash
# READ-ONLY OBSERVATION; modifies no container state.
# docker inspect --format '{{.Config.Entrypoint}}' pid1-lab-own
# docker inspect --format '{{.Config.Cmd}}' pid1-lab-own
# docker top pid1-lab-own
```

`docker top` shows a process snapshot; `docker inspect` shows config/state. Neither proves the app registered signal handlers or reaped all children.

### 30.2. Host PIDs vs. container PIDs differ

When running `ps` from the host or another namespace, PID/PPID and visible processes differ. Never take container PID 1 and treat it as the **host's** PID 1. If sharing PID namespaces (`hostPID`), verify exact scope before sending any signals.

### 30.3. Never casually install debug tools into production images

Installing shells/process utilities alters attack surface and image size. Use approved debug images/ephemeral containers per operational policy. This lesson requires understanding observations, not deploying tools to production.

## 31. Distinguishing `docker run --init` from baking `tini` into an image

Two common approaches:

| Approach | Who supplies init? | What to verify |
| --- | --- | --- |
| `docker run --init ...` | Runtime/container launcher if supported. | Runtime version/config, forward/reap behavior. |
| `ENTRYPOINT ["/usr/bin/tini", "--", ...]` | Image carries init binary itself. | Binary exists, version, path, flags, supply-chain trust. |
| Compose `init: true` | Compose/runtime per engine and version. | Effective config and actual process tree. |
| App serves as PID 1 directly | The app itself. | Signal handlers, wait/reaping, graceful workflow. |

**Do not follow slogans like "always add init"**: a simple single-process app with proper handlers can run directly as PID 1. Conversely, when auxiliary processes exist, tiny init helps yet never replaces app-level worker management.

## 32. Scenario: shell form causes hard kills on stop

**Symptom:** Docker stop burns the entire grace period; the app logs no `SIGTERM`.

A Dockerfile has:

```dockerfile
ENTRYPOINT node /app/server.js
```

Diagnostic steps:

1. Check the image's **effective entrypoint**, not just the source Dockerfile.
2. Observe PID 1 inside a demo container.
3. Check whether PID 1 is `/bin/sh -c`.
4. Check whether Node registered a `SIGTERM` handler or relies on default behavior in the namespace.
5. If the shell intermediary is unneeded, switch to exec form or an `exec "$@"` wrapper.
6. Test stop requests and verify the app begins graceful shutdown within grace.
7. If Node spawns workers, check forwarding/reaping and completion duration.

**Never crank up `docker stop --time` before verifying who actually receives the signal.**

## 33. Scenario: zombies appear even with exec form

**Symptom:** PID 1 is now the real app, yet process listings show accumulating `Z` state entries.

Possible causes:

- The app spawns children without calling `wait` when they exit.
- A subprocess launcher spawns grandchildren and exits, reparenting orphans.
- The app handles `SIGTERM` yet ignores child lifecycles.
- Another supervisor was assumed to reap without actually owning them.

Fixes:

1. Verify whether the app truly spawns children.
2. Check PID/PPID inside the namespace vs. host view.
3. Check wait/reaping in the language runtime itself.
4. Where appropriate, add tiny init as PID 1 or fix child lifecycle handling in the app.
5. Stress-test with many short-lived children exiting rapidly.
6. Verify zombie count stays bounded during tests.

Never try `kill -9` on a zombie: it has **already exited** and needs reaping.

## 34. Scenario: Kubernetes stops a Pod while serving requests

**Symptom:** rollouts cause client errors during shutdown.

Diagnostics:

- Did readiness flip promptly?
- Is there endpoint/ingress/load-balancer propagation delay?
- Does `preStop` sleep through most of the grace period?
- Does the process receive `SIGTERM`, or does a shell wrapper block it?
- Does the app stop taking new requests and drain in-flight work?
- Is the grace period sized for tail latency?
- Are liveness/auto-restarts causing overlapping shutdowns?
- Do interrupted requests have safe retry/idempotency?

Solution combines **routing drain + signal handling + bounded shutdown + retry safety**, rather than merely bumping `terminationGracePeriodSeconds`.

## 35. Scenario: worker abandoned when supervisor exits

An app launches a background tool and exits before the tool finishes. In a Linux container with an isolated PID namespace, once PID 1 exits, remaining processes in that namespace are killed by kernel/runtime per namespace rules; they **are not guaranteed to keep running as standalone daemons**.

This differs from a host shell or launcher outside containers, where orphans can be reparented and survive.

When work must outlive a request/app:

- Never rely on orphans inside the same PID namespace.
- Use dedicated worker services, job queues, Kubernetes Jobs, or an independent process manager.
- Build explicit handoff, retry, and durable status protocols.
- Prevent descendants from holding the old app's pipes/locks.
- Distinguish "detaching a process" from "independently managed lifecycle".

## 36. Windows containers: never copy Linux PID 1 models verbatim

Windows containers use Windows processes, job objects, service/container lifecycles, and Windows shutdown notifications. Linux-specific PID namespace init rules, `SIGCHLD`, POSIX `waitpid`, and `SIGTERM` **do not apply directly** to Windows containers.

If an entrypoint uses PowerShell or CMD in a Windows container:

- Program invocation, quoting, and exit codes follow PowerShell/CMD/Windows APIs.
- `Stop-Process`/`TerminateProcess` targets a specific process and does not automatically terminate descendants.
- A PowerShell script waiting on a child may not handle Windows service/app shutdown notifications like POSIX `SIGTERM`.
- Native Windows services need proper shutdown protocols / Service Control Manager handling when used.
- Windows Job Objects can manage process-group lifecycles when configured.

**Never write a `trap SIGTERM` shell trap in a Windows Dockerfile expecting Linux Bash behavior.** Check your exact Windows container runtime, base image, process isolation mode, and shutdown mechanism.

## 37. Security and permissions when signaling

Inside containers, process accounts may be non-root. Signaling between processes on Linux obeys permission rules; Docker/rootless/user namespaces add identity mapping and constraints.

Principles:

- Run applications with least-privilege users whenever possible.
- Never add `--privileged` just to make `SIGTERM` work.
- Never set `--pid=host` or `hostPID: true` merely to inspect process trees easily.
- Never grant permission to signal arbitrary host PIDs just to stop app workers.
- Never pass a client-supplied API PID straight into `kill`.
- Keep credentials out of observable argv/logs.
- Track PID/process handles from spawn time rather than matching binary names.

Faulty signaling logic running with high privileges can kill **processes outside the application**. Enforce ownership and test scope prior to deployment.

## 38. Testing shutdown: demand observability, not just disappearance

A solid regression suite covers:

| Test | Expectation |
| --- | --- |
| PID 1 with `SIGTERM` handler | Receives stop request and starts shutdown. |
| Exec form without extra shell | App itself is the direct signal target when no init is used. |
| `exec "$@"` wrapper | Preserves arguments and PID lifecycle properly. |
| Shell background child | Detects when wrapper fails to forward/wait. |
| With tiny init | Init forwards and reaps per docs/config. |
| Rapid child/grandchild exits | Zero unbounded zombie growth. |
| Grandchild holding stdout pipe | Does not hang shutdown indefinitely. |
| App with in-flight requests | Drains, cancels, and obeys deadlines. |
| Pod with `preStop` | Hook does not exhaust app's shutdown budget. |
| Ignored `SIGTERM` | Runtime escalation and recovery work properly. |
| Forced kill/crash | Retries/transactions/idempotency preserve consistent state. |
| Windows container | Uses proper Windows shutdown protocol, not POSIX assumptions. |

### 38.1. Measurement criteria

- Delay from **stop request** to app receiving signal.
- Delay from signal receipt to **stopping new work**.
- Remaining in-flight requests over time.
- Time to close sockets/transactions and wait on children.
- Whether grace expired and forced kill occurred.
- Main process exit code.
- Zombie count, descendants, and pipe-close behavior.
- Duplicate side effects during retries.
- Rate of 5xx responses or dropped jobs during rollouts/drains.

Never test merely whether "the container disappeared after stop"—a `SIGKILL`ed container disappears too.

## 39. 10-step diagnostic workflow

1. **Identify the platform:** Linux or Windows container? Docker, Compose, or Kubernetes? Any PID namespace sharing?
2. **Read effective startup config:** `ENTRYPOINT`, `CMD`, wrappers, `SHELL`, init settings, and user.
3. **Observe actual PID 1** in a demo container, including argv and parent/child topology.
4. **Confirm target stop signal** and runtime grace period.
5. **Verify handlers:** does the main process implement graceful shutdown per runtime/language?
6. **Verify forwarding:** if PID 1 is a wrapper/init, does the signal reach the direct child or a group?
7. **Verify reaping:** are children/grandchildren waited on, or are zombies/orphans present?
8. **Verify stream/handle lifetimes:** are stdout/stderr pipes, sockets, or locks held open?
9. **Check orchestration:** readiness/drain, Kubernetes `preStop`, multi-container ordering, and deadlines.
10. **Test failure modes:** forced kills, node crashes, retries, idempotency, exit codes, and logs/metrics; fix the exact layer and re-measure.

If the workload is simply a single binary spawning no children, usually start with **exec-form `ENTRYPOINT` + proper `SIGTERM` handler**, avoiding heavyweight init layers.

## 40. Pre-production container checklist

- [ ] Know which binary actually runs as PID 1?
- [ ] `ENTRYPOINT` uses exec form when no shell is required?
- [ ] Wrapper scripts end with `exec "$@"` when supervision is unneeded?
- [ ] Avoided interpolating user input into `sh -c` or `eval`?
- [ ] Application registers and handles appropriate stop signals?
- [ ] Signal handler merely flags stop, with bounded cleanup?
- [ ] Stops accepting new requests/jobs during shutdown?
- [ ] Waits, flushes, and commits/rolls back active work?
- [ ] Checked whether the app spawns children or grandchildren?
- [ ] Direct child exit statuses are collected/reaped?
- [ ] Checked for orphans/zombies caused by wrappers or the app?
- [ ] Evaluated whether tiny init is needed for forwarding and reaping?
- [ ] If using init, know whether it signals direct children or process groups?
- [ ] Distinguished process groups from process trees?
- [ ] Prevented descendants from holding stdout/stderr pipes or handles unexpectedly?
- [ ] Aligned `STOPSIGNAL` and grace periods with app needs?
- [ ] In Kubernetes, kept `preStop` inside the grace budget?
- [ ] Configured readiness/draining to block new requests during shutdown?
- [ ] Implemented retries and idempotency for forced kills?
- [ ] Propagated accurate wrapper/app exit statuses?
- [ ] Tested PID namespaces and host vs. container PID differences?
- [ ] Avoided unnecessary `--privileged` or `hostPID`?
- [ ] Implemented platform-appropriate shutdown logic for Windows containers?
- [ ] Emitted logs/metrics for signal receipt, worker stop, and shutdown completion?
- [ ] Added regression tests for stop/grace/forced-kill on the exact target runtime?

## 41. Practice exercises

### Exercise A — Whose PID 1?

In a Linux container with an isolated PID namespace, an app reports PID 1; on the host the same process is PID 4801. Explain why there is no contradiction. Which assumption changes if the container shares the host PID namespace?

### Exercise B — Three responsibilities

A Docker container's PID 1 receives `SIGTERM`, sends `SIGTERM` to its child, and exits. The child has a grandchild writing a file. Name three things still unguaranteed: full-scope signal forwarding, reaping, and side-effect completion.

### Exercise C — Signals do not cascade automatically

Draw the tree PID 1 shell → PID 8 web server → PID 21 worker. Runtime sends `SIGTERM` to PID 1. Who is the guaranteed direct target? What must be designed so PID 8 and 21 also start graceful shutdown?

### Exercise D — PID 1 and default `SIGTERM`

Why should a program running as namespace init not rely solely on default signal dispositions? Distinguish `SIGTERM` handlers, `SIGKILL`, and Linux namespace init specifics.

### Exercise E — Docker exec form

Compare:

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
ENTRYPOINT python -u /app/app.py
```

Which normally eliminates the intermediate shell? Why must you still write a signal handler in a real app?

### Exercise F — Shell via `-c` despite JSON syntax

A Dockerfile writes:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "python /app/app.py"]
```

Explain why JSON exec-form syntax here **still fails to eliminate** the shell. Propose fixes using a wrapper or explicit `exec`.

### Exercise G — `exec "$@"`

Why must `"$@"` be quoted instead of `$@` when forwarding arguments? How does `exec` alter PID/PPID relationships? What does it **not** do for grandchildren?

### Exercise H — `CMD` and arguments

With `ENTRYPOINT ["/usr/local/bin/worker"]` and `CMD ["--mode", "daily"]`, trace the expected application argument vector in exec form. What differs if `ENTRYPOINT` uses shell form?

### Exercise I — Docker stop signal

Trace the steps from a stop request to graceful exit or forced termination. Why does `STOPSIGNAL SIGTERM` not install a handler, and why will raising timeouts never fix a non-forwarding shell wrapper?

### Exercise J — Compose init

How can `init: true` help with signal forwarding and zombie reaping? Why can you not conclude every grandchild receives `SIGTERM` or every transaction finished?

### Exercise K — Tiny init vs. systemd

Compare a container tiny init with host `systemd`. Distinguish reaping/forwarding from managing a graph of interdependent services.

### Exercise L — Orphans and zombies

A helper exited yet stays in state `Z`; a worker still runs after its parent exited. Distinguish both states and their proper handling. Why does sending `SIGKILL` to a zombie fail to reap it?

### Exercise M — Python graceful stop

Read the Python example in section 14. Why does the handler only flip a flag? What happens if real work is blocked indefinitely inside a native call? Where should deadlines and cancellation live?

### Exercise N — Node.js server

A Node process registers `process.on("SIGTERM", ...)` and only logs without closing the HTTP server. Will it necessarily exit? Propose a proper shutdown sequence covering in-flight requests and worker children.

### Exercise O — Go cancellation

How does `signal.NotifyContext` translate signals into cancellation? Why does `exec.CommandContext` not guarantee stopping all grandchildren of the spawned process?

### Exercise P — Bash trap

Evaluate `trap 'kill "$child"' TERM; myapp &; wait`. List possible races and bugs involving PIDs, interrupted `wait`, process groups, and grandchildren. Why prefer tiny init/supervisors when things get complex?

### Exercise Q — Process group vs. process tree

An app has two descendants: one still in the app's PGID and another that created a new session. If init forwards a signal to the original PGID, will both descendants receive it? Should you kill a process group based on a guessed PID?

### Exercise R — PID 1 exiting

When a Linux container's namespace init exits, what happens to remaining processes in that namespace? Why should you not rely on orphans inside the same container to run independent long-lived workers?

### Exercise S — Wrapper exit status

A shell wrapper runs a failing `myapp`, then `echo Done`, and exits. What code might the runtime see? Write the right way to save `$?` and `exit`, then explain why `exec myapp` is simpler when no extra shell logic is needed.

### Exercise T — Pipes and EOF

A grandchild still holds the stdout write end open after the main process exited. Why might the pipe reader not yet receive EOF? How should FD inheritance/logging and waiting on the right target be managed?

### Exercise U — Kubernetes `preStop`

A Pod sets `terminationGracePeriodSeconds: 30`, and `preStop` takes 25 seconds. Should you assume the app still gets a full 30 seconds after `SIGTERM`? Explain the grace budget and forced-stop risk.

### Exercise V — Readiness and draining

Kubernetes marks a Pod terminating, yet a client keeps sending requests over a keep-alive connection. Which layers introduce lag? Design appropriate readiness, draining, deadlines, and idempotency.

### Exercise W — Multi-container Pod

A Pod runs an application container and a log-processing sidecar. Can you assume both receive stop signals at the exact same instant? Which platform/version and sidecar lifecycle details must be verified?

### Exercise X — Windows containers

Why do `SIGCHLD`, POSIX PID namespace init, and `trap SIGTERM` not translate verbatim to Windows containers? Compare Windows processes/Job Objects/shutdown protocols and PowerShell/CMD.

### Exercise Y — Synthesis case study

A Linux container runs a Python server via `sh -c`, the server spawns workers, and Kubernetes has a long `preStop` sleep. Rollouts routinely exhaust grace and get force-killed, with some messages processed twice.

Design a plan:

1. Check PID 1 and effective `ENTRYPOINT`.
2. Switch to exec form or an `exec "$@"` wrapper.
3. Register a `SIGTERM` handler in the server.
4. Stop pulling new messages and add readiness/draining.
5. Send cancellation to workers and wait/reap.
6. Consider tiny init if orphans/zombies occur.
7. Size the grace budget including `preStop`.
8. Fix message idempotency/ack semantics.
9. Measure stop timelines, exit codes, and forced-kill rates.
10. Test crash/kill failure modes without affecting production containers.

Explain why merely adding `init: true` or merely raising `terminationGracePeriodSeconds` is insufficient.

**Target outcome:** learners understand **Linux PID namespace PID 1**, the difference between exec/shell-form `ENTRYPOINT` and `exec "$@"` wrappers, why `SIGTERM` does not cascade automatically to descendants, signal forwarding vs. wait/reaping, why and within what limits tiny init is used; understand Docker stop, Compose init, Kubernetes `preStop`/grace/readiness, and Windows container specifics; and can inspect startup topology and manage shutdown/exit status/worker cancellation safely without losing data or signaling the wrong processes.
